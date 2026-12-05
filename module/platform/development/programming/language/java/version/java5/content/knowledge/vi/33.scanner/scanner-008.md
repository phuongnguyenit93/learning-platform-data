# Locale và hệ cơ số khi phân tích số

## 1. Hai cấu hình khác nhau khi đọc số

`Scanner` có thể phân tích số theo quy ước địa phương và theo hệ cơ số. Đây là hai khái niệm độc lập:

- **Locale** quyết định cách nhận diện dấu thập phân, dấu phân nhóm và một số quy ước số theo khu vực.
- **Radix** quyết định cách diễn giải chữ số của số nguyên, ví dụ hệ 2, 8, 10 hoặc 16.

Ví dụ, chuỗi số thập phân theo kiểu Đức có thể dùng dấu chấm để phân nhóm và dấu phẩy làm dấu thập phân: `1.234,56`. Một số nguyên hệ 16 có thể được viết là `7F`. Locale không biến số nguyên thành hệ 16; radix cũng không đổi dấu phẩy thập phân thành dấu chấm.

`Scanner` thuộc package `java.util`, được giới thiệu trong Java 5 và vẫn hữu ích để đọc token từ chuỗi, luồng ký tự hoặc input tương tác. Bài này tập trung vào những API phân tích số còn dùng được trong Java hiện đại.

Các đoạn mã ngắn tập trung vào thao tác đang minh họa. Khi ghép thành lớp Java hoàn chỉnh, thêm import cho các kiểu được dùng, thường gồm `java.util.Scanner`, `java.util.Locale`, `java.math.BigDecimal` và `java.math.BigInteger`.

## 2. Locale ảnh hưởng đến cách nhận diện số

Locale mô tả quy ước định dạng theo ngôn ngữ và khu vực. Với số, các khác biệt thường gặp là:

| Quy ước | Locale.US | Locale.GERMANY |
| --- | --- | --- |
| Dấu thập phân | ` . ` | ` , ` |
| Dấu phân nhóm | ` , ` | ` . ` |
| Ví dụ số | `1,234.56` | `1.234,56` |

Với một nguồn input có quy ước Đức, Scanner cần được cấu hình bằng `useLocale(Locale.GERMANY)` trước khi kiểm tra hoặc đọc token số.

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,56");
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
System.out.println(amount); // Giá trị thập phân 1234.56
~~~

Nếu bỏ qua locale, cùng chuỗi có thể không được nhận diện theo ý định của nguồn dữ liệu. Đừng tự thay dấu phẩy và dấu chấm bằng thao tác chuỗi nếu chưa biết chính xác quy ước đầu vào.

## 3. Cấu hình và kiểm tra locale hiện tại

Dùng `useLocale(Locale)` để đặt locale cho Scanner. Dùng `locale()` để đọc cấu hình hiện tại.

~~~java
Scanner scanner = new Scanner("12.345,67");
scanner.useLocale(Locale.GERMANY);

Locale current = scanner.locale();
BigDecimal value = scanner.nextBigDecimal();
~~~

Locale ban đầu của Scanner dựa trên locale mặc định về định dạng của môi trường JVM tại thời điểm khởi tạo. Mặc định này có thể khác giữa máy phát triển, máy chủ và môi trường production.

Với dữ liệu đến từ một nguồn có hợp đồng rõ ràng, nên đặt locale tường minh thay vì phụ thuộc default locale. Không thay đổi locale mặc định toàn JVM chỉ để phân tích một input riêng lẻ; việc đó có thể ảnh hưởng các phần khác của ứng dụng.

`useLocale` trả lại chính Scanner, vì vậy có thể cấu hình nối tiếp với các thao tác khác. Locale chỉ điều chỉnh cách phân tích số; nó không đổi delimiter hoặc cách Scanner chia token.

## 4. Phân tích số thập phân theo locale

Các phương thức như `nextDouble()`, `nextFloat()` và `nextBigDecimal()` sử dụng locale hiện tại để nhận diện dấu thập phân và dấu phân nhóm.

~~~java
String input = "1.234,50 0,125";
Scanner scanner = new Scanner(input);
scanner.useLocale(Locale.GERMANY);

double first = scanner.nextDouble();
BigDecimal second = scanner.nextBigDecimal();
~~~

Trong ví dụ:

- Token đầu được đọc thành số double theo quy ước Đức.
- Token thứ hai được đọc thành BigDecimal với giá trị thập phân tương ứng.
- Scanner không tự đổi locale sau mỗi token; mọi thao tác số tiếp theo dùng locale đã cấu hình cho đến khi đổi lại.

Với tiền hoặc dữ liệu cần giữ chính xác thập phân, ưu tiên `nextBigDecimal()` thay vì `nextDouble()`. Double dùng biểu diễn dấu phẩy động nhị phân, nên nhiều phân số thập phân không biểu diễn chính xác.

## 5. Dấu phân nhóm và dấu thập phân phải khớp nguồn dữ liệu

Ví dụ cùng biểu diễn một giá trị nhưng khác locale:

~~~java
Scanner us = new Scanner("1,234.56");
us.useLocale(Locale.US);
BigDecimal usValue = us.nextBigDecimal();

Scanner germany = new Scanner("1.234,56");
germany.useLocale(Locale.GERMANY);
BigDecimal germanValue = germany.nextBigDecimal();
~~~

Cả hai giá trị có cùng giá trị số học sau khi phân tích, dù chuỗi nguồn khác nhau.

Không nên dùng một locale cho dữ liệu có quy ước khác. Ví dụ, chuỗi `1,234.56` được viết theo kiểu Mỹ; nếu đọc như kiểu Đức, dấu chấm/phẩy có ý nghĩa khác và token có thể không hợp lệ.

Cần thống nhất locale giữa hệ thống tạo dữ liệu và hệ thống đọc dữ liệu. Với file do người dùng nhập, locale nên được chọn theo ngữ cảnh người dùng hoặc định dạng file được công bố.

## 6. Locale và radix là hai cấu hình độc lập

Scanner cung cấp `useLocale(Locale)` và `useRadix(int)`. Có thể cấu hình cả hai trên cùng một Scanner:

~~~java
Scanner scanner = new Scanner("1.234,56 7f");
scanner.useLocale(Locale.GERMANY);
scanner.useRadix(16);

BigDecimal decimal = scanner.nextBigDecimal();
int integer = scanner.nextInt();
~~~

Token đầu được đọc như số thập phân theo locale Đức. Token thứ hai được đọc như số nguyên hệ 16 theo radix hiện tại.

Radix chỉ áp dụng cho các phương thức phân tích số nguyên dùng radix mặc định, như `nextInt()`, `nextLong()` và `nextBigInteger()`. Nó không biến `nextDouble()` hoặc `nextBigDecimal()` thành phép phân tích số thực theo hệ 16.

Ngược lại, locale không thay đổi cơ số số nguyên. Hãy cấu hình đúng cả hai khi nguồn dữ liệu chứa nhiều loại số.

## 7. Radix mặc định và miền giá trị hợp lệ

Radix là cơ số của biểu diễn số nguyên. Scanner mặc định dùng hệ thập phân 10. Có thể thay đổi bằng `useRadix(int)`.

Radix hợp lệ nằm trong khoảng từ `Character.MIN_RADIX` đến `Character.MAX_RADIX`, tức từ 2 đến 36:

| Radix | Tên hệ | Chữ số thường dùng |
| --- | --- | --- |
| 2 | Nhị phân | 0–1 |
| 8 | Bát phân | 0–7 |
| 10 | Thập phân | 0–9 |
| 16 | Thập lục phân | 0–9, A–F |
| 36 | Hệ 36 | 0–9, A–Z |

~~~java
Scanner scanner = new Scanner("1010 17 2A");
scanner.useRadix(16);

int first = scanner.nextInt();  // 0x1010
int second = scanner.nextInt(); // 0x17
int third = scanner.nextInt();  // 0x2A
~~~

Nếu truyền radix nhỏ hơn 2 hoặc lớn hơn 36 cho `useRadix`, Scanner ném `IllegalArgumentException`. Có thể gọi `radix()` để kiểm tra radix mặc định hiện tại.

## 8. useRadix và overload nhận radix tường minh

Có hai cách chỉ định cơ số:

- `useRadix(radix)`: đặt radix mặc định cho các lần phân tích số nguyên tiếp theo.
- `nextInt(radix)`, `nextLong(radix)`, `nextBigInteger(radix)`: chỉ định radix cho một lần đọc cụ thể.

~~~java
Scanner scanner = new Scanner("FF 100 101");

int hex = scanner.nextInt(16);
int decimal = scanner.nextInt(); // Dùng radix mặc định 10
int binary = scanner.nextInt(2);
~~~

Overload `nextInt(16)` không thay đổi radix mặc định của Scanner. Vì vậy, token kế tiếp vẫn được đọc theo radix mặc định nếu gọi `nextInt()` không tham số.

Dùng overload tường minh khi mỗi trường có hệ cơ số riêng. Dùng `useRadix` khi toàn bộ một luồng token số nguyên tuân theo cùng cơ số.

## 9. Kiểm tra radix hiện tại và token kế tiếp

`radix()` trả về radix mặc định hiện tại. Các phương thức `hasNextInt()` và `hasNextLong()` kiểm tra token kế tiếp theo radix hiện tại.

~~~java
Scanner scanner = new Scanner("7F 80");
scanner.useRadix(16);

System.out.println(scanner.radix());       // 16
System.out.println(scanner.hasNextInt());  // true
int value = scanner.nextInt();             // 127
~~~

Có thể truyền radix riêng vào các phương thức kiểm tra:

~~~java
Scanner scanner = new Scanner("1010");

boolean binary = scanner.hasNextInt(2);
int value = scanner.nextInt(2); // 10
~~~

Các phương thức `hasNext...` chỉ kiểm tra token kế tiếp, không tiêu thụ token. Nếu trả về false, token vẫn còn trong input. Dùng điều này để chọn nhánh xử lý hoặc đọc token lỗi theo cách có kiểm soát.

## 10. Đọc BigInteger theo hệ cơ số

Với số nguyên lớn hơn phạm vi long, dùng `nextBigInteger()` hoặc overload nhận radix:

~~~java
import java.math.BigInteger;
import java.util.Scanner;

Scanner scanner = new Scanner("FFFFFFFFFFFFFFFF");
BigInteger value = scanner.nextBigInteger(16);
~~~

`BigInteger` không bị giới hạn 32 hoặc 64 bit như int và long. Đây là lựa chọn phù hợp khi đọc số nguyên lớn từ file, giao thức hoặc dữ liệu tính toán.

Nếu cần radix mặc định cho nhiều token, gọi `useRadix(16)` rồi dùng `nextBigInteger()`. Nếu mỗi token có radix khác nhau, truyền radix trực tiếp cho từng lần đọc.

Không nhầm số nguyên hệ 16 với chuỗi có tiền tố `0x`. Nếu định dạng nguồn có prefix, hãy xác định hợp đồng token và loại bỏ/kiểm tra prefix rõ ràng trước khi gọi phương thức phân tích phù hợp; không giả định mọi định dạng prefix đều được Scanner chấp nhận.

## 11. Radix không áp dụng cho BigDecimal và số dấu phẩy động

`BigDecimal` biểu diễn số thập phân, không có tham số radix trong API Scanner. `nextBigDecimal()` dùng quy tắc số thập phân theo locale hiện tại.

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,50");
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
~~~

Ngay cả khi Scanner đang có radix 16, `nextBigDecimal()` vẫn phân tích số thập phân. Không diễn giải token `FF` thành một BigDecimal hệ 16 bằng cách gọi `nextBigDecimal()`.

Nếu cần chuyển một số nguyên hệ 16 sang BigDecimal, đọc nó thành BigInteger theo radix 16 trước rồi chuyển đổi theo yêu cầu nghiệp vụ:

~~~java
BigInteger integer = new BigInteger("FF", 16);
BigDecimal decimal = new BigDecimal(integer);
~~~

Đây là hai bước khác nhau: phân tích số nguyên theo radix, sau đó chuyển giá trị số học sang BigDecimal.

## 12. Kết hợp Locale và radix trong một luồng input

Một input có thể chứa các trường tuân theo quy tắc khác nhau. Ví dụ, file cấu hình có một số tiền theo locale và một mã bitmask theo hệ 16.

~~~java
String input = "1.234,50 FF 1010";
Scanner scanner = new Scanner(input);
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
int flags = scanner.nextInt(16);
int binaryValue = scanner.nextInt(2);
~~~

Ở đây:

- `amount` dùng dấu phẩy thập phân theo locale Đức.
- `flags` được đọc theo radix 16 tường minh.
- `binaryValue` được đọc theo radix 2 tường minh.

Không cần đổi locale khi chuyển từ decimal sang integer radix. Tuy nhiên, delimiter và thứ tự trường phải được định nghĩa rõ. Nếu input có cấu trúc phức tạp, hãy đọc từng dòng rồi phân tích từng trường theo schema thay vì dựa vào một chuỗi token không có hợp đồng.

## 13. Kiểm tra trước bằng hasNext và xử lý token không hợp lệ

Nếu gọi `nextInt()` khi token không thể phân tích theo radix hiện tại, Scanner ném `InputMismatchException`. Token không hợp lệ vẫn còn ở đầu input; nếu lặp lại `nextInt()` mà không tiêu thụ token, chương trình có thể lặp vô hạn.

~~~java
Scanner scanner = new Scanner("10 xyz 20");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        process(value);
    } else {
        String invalidToken = scanner.next();
        reportInvalid(invalidToken);
    }
}
~~~

Với radix cụ thể:

~~~java
if (scanner.hasNextInt(16)) {
    int value = scanner.nextInt(16);
} else {
    String invalid = scanner.next();
}
~~~

Kiểm tra bằng `hasNextInt(radix)` và đọc bằng `nextInt(radix)` với cùng radix. Không kiểm tra theo hệ 10 rồi đọc theo hệ 16 vì kết quả kiểm tra không còn phù hợp với thao tác tiêu thụ.

## 14. Locale mismatch và lỗi phân tích

Khi token không tuân theo locale hiện tại, `hasNextDouble()` hoặc `hasNextBigDecimal()` có thể trả false; phương thức `next...` tương ứng có thể ném `InputMismatchException`.

~~~java
Scanner scanner = new Scanner("1,234.56");
scanner.useLocale(Locale.GERMANY);

if (scanner.hasNextBigDecimal()) {
    BigDecimal value = scanner.nextBigDecimal();
} else {
    String invalid = scanner.next();
    System.out.println("Token không đúng locale: " + invalid);
}
~~~

Không tự động thử lần lượt nhiều locale rồi nhận locale đầu tiên parse được nếu dữ liệu không mang metadata. Một chuỗi có thể hợp lệ theo nhiều quy ước nhưng biểu diễn các giá trị khác nhau.

Nguồn dữ liệu nên công bố locale hoặc schema. Nếu không có thông tin đó, hãy yêu cầu người dùng chọn định dạng hoặc từ chối token mơ hồ thay vì đoán.

## 15. Delimiter và ranh giới token

Locale và radix không thay đổi cách Scanner tách token. Mặc định Scanner dùng whitespace làm delimiter; có thể thay bằng `useDelimiter(Pattern)` khi định dạng input cần dấu phân cách khác.

~~~java
Scanner scanner = new Scanner("10;20;30");
scanner.useDelimiter(";");

while (scanner.hasNextInt()) {
    int value = scanner.nextInt();
    process(value);
}
~~~

Khi đọc số theo locale, delimiter không nên vô tình xung đột với dấu phân nhóm hoặc dấu thập phân. Ví dụ, nếu dấu phẩy là dấu thập phân của locale, không nên dùng dấu phẩy vừa làm delimiter vừa là một phần của token số.

Một lỗi thường gặp khi kết hợp `nextInt()` và `nextLine()` là `nextInt()` chỉ tiêu thụ token số, còn phần còn lại của dòng (bao gồm newline) vẫn nằm trong input. Lần gọi `nextLine()` tiếp theo có thể chỉ đọc phần còn lại rỗng của dòng đó. Nếu cần đọc cả dòng, hãy tiêu thụ phần còn lại có chủ đích hoặc đọc dòng trước rồi tạo Scanner cho từng dòng.

## 16. Locale tường minh cho dữ liệu ổn định

Với input từ người dùng, locale nên khớp khu vực hoặc lựa chọn định dạng của người dùng. Với file hoặc giao thức máy đọc, quy ước nên ổn định và được mô tả rõ.

Các nguyên tắc:

- Không phụ thuộc default locale của máy chủ cho dữ liệu trao đổi giữa hệ thống.
- Đặt locale tường minh khi định dạng nguồn dùng quy ước cụ thể.
- Không tự thay dấu phân nhóm/dấu thập phân nếu chưa parse theo schema.
- Không chấp nhận token mơ hồ bằng cách thử locale tùy tiện.
- Với giao thức thập phân canonical, xác định rõ dấu thập phân, grouping có được phép hay không và cách xử lý khoảng trắng.

Nếu giao thức yêu cầu decimal có dấu chấm và không có grouping, có thể đọc token rồi xác thực grammar canonical trước khi tạo BigDecimal từ chuỗi. Scanner là công cụ tokenization và parsing tiện dụng; nó không thay thế validator cho một giao thức có cú pháp chặt chẽ.

## 17. Charset và vòng đời nguồn input

Scanner có thể đọc từ String, Readable, InputStream, File hoặc Path. Khi đọc byte từ file/network, cần xác định charset để giải mã văn bản nhất quán. Với mã mới, có thể tạo Reader với charset tường minh rồi truyền vào Scanner.

~~~java
import java.io.BufferedReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Scanner;

Path path = Path.of("numbers.txt");

try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8);
     Scanner scanner = new Scanner(reader)) {
    scanner.useLocale(Locale.GERMANY);

    while (scanner.hasNextBigDecimal()) {
        BigDecimal value = scanner.nextBigDecimal();
        process(value);
    }
}
~~~

Ví dụ dùng `Path.of` cần Java 11+. Nếu module cần chạy trên JDK cũ hơn, nhận Path từ caller hoặc dùng API tạo Path tương ứng của phiên bản đó; phần đọc bằng Scanner vẫn giữ nguyên. Với dữ liệu byte, tránh phụ thuộc charset mặc định của nền tảng.

Đóng Scanner sẽ đóng nguồn underlying nếu nguồn đó có thể đóng. Dùng try-with-resources cho file/reader do phương thức sở hữu. Với `System.in` dùng chung toàn ứng dụng, không đóng Scanner quá sớm nếu các phần khác còn cần đọc console.

## 18. Scanner không tự an toàn khi chia sẻ nhiều thread

Scanner không được thiết kế để nhiều thread cùng sử dụng mà không có external synchronization. Nếu hai luồng cùng gọi `nextInt()`, `next()` hoặc đổi locale/radix trên cùng instance, chúng có thể tranh nhau tiêu thụ token hoặc quan sát cấu hình không như mong đợi.

Nên:

- Dùng một Scanner cho một luồng đọc input.
- Không chia sẻ cùng Scanner giữa nhiều worker.
- Nếu buộc phải chia sẻ, đồng bộ toàn bộ chuỗi thao tác đọc và đổi cấu hình bằng cùng một lock.
- Tách input thành dữ liệu độc lập rồi gửi cho worker qua queue nếu cần xử lý song song.

Locale và radix là cấu hình mutable của Scanner. Không đổi chúng giữa các lần đọc trong khi một thread khác đang sử dụng cùng instance.

## 19. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng default locale cho file có định dạng cố định | Cùng file parse khác nhau giữa môi trường | Gọi useLocale với locale đã được quy định |
| Nhầm locale với radix | Đọc sai dấu thập phân hoặc hệ số nguyên | Cấu hình locale và radix độc lập |
| Dùng radix 16 cho nextBigDecimal | Hiểu sai API; BigDecimal vẫn là số thập phân | Đọc BigInteger theo radix rồi chuyển đổi |
| Gọi nextInt() trên token sai radix | InputMismatchException | Dùng hasNextInt(radix) hoặc nextInt(radix) đúng |
| Kiểm tra radix này rồi đọc radix khác | Kiểm tra không còn tương ứng với thao tác đọc | Dùng cùng radix cho hasNext và next |
| Không tiêu thụ token lỗi sau hasNext false | Vòng lặp có thể mắc kẹt ở cùng token | Đọc next() để báo lỗi hoặc bỏ token |
| Tự thay dấu phẩy thành dấu chấm | Có thể đổi nghĩa grouping/decimal | Parse theo locale/schema nguồn |
| Nghĩ useRadix ảnh hưởng floating point | Phân tích số thực sai kỳ vọng | Radix chỉ áp dụng cho integer parsing |
| Dùng double cho tiền cần chính xác | Sai số biểu diễn nhị phân | Dùng nextBigDecimal |
| Dùng Scanner chung cho nhiều thread | Token bị tiêu thụ cạnh tranh, cấu hình thay đổi bất ngờ | Một Scanner cho một reader hoặc khóa ngoài |
| Đóng Scanner bọc System.in quá sớm | Đóng luôn nguồn console dùng chung | Quản lý vòng đời nguồn ở cấp ứng dụng |
| Dùng dấu phân cách xung đột decimal/grouping | Token bị tách sai | Chọn delimiter phù hợp schema |

## 20. Bài tập thực hành

**Bài tập 1 — Locale Mỹ và Đức.** Tạo hai Scanner đọc `1,234.56` và `1.234,56`. Đặt Locale.US và Locale.GERMANY tương ứng, đọc bằng nextBigDecimal và so sánh kết quả số học.

**Bài tập 2 — Locale mismatch.** Đọc token theo locale không khớp. Dùng hasNextBigDecimal để phát hiện, tiêu thụ token lỗi bằng next và giải thích vì sao không nên thử locale ngẫu nhiên.

**Bài tập 3 — Radix mặc định.** Đặt useRadix(16), đọc nhiều token số nguyên và kiểm tra radix(). Sau đó đọc một token bằng nextInt(2) để chứng minh overload tường minh không thay đổi radix mặc định.

**Bài tập 4 — Các hệ cơ số.** Đọc chuỗi `1010` lần lượt theo radix 2, 8, 10 và 16. Ghi lại giá trị số học và giải thích vì sao cùng token có kết quả khác nhau.

**Bài tập 5 — BigInteger.** Đọc một số nguyên rất lớn hệ 16 bằng nextBigInteger(16), chuyển sang BigDecimal và xác minh giá trị không mất chữ số.

**Bài tập 6 — hasNext và token lỗi.** Viết vòng lặp xử lý input có cả số hợp lệ và token chữ. Bảo đảm token lỗi được tiêu thụ để vòng lặp không lặp vô hạn.

**Bài tập 7 — Decimal canonical.** Định nghĩa grammar cho decimal dùng dấu chấm và không grouping. Đọc từng token, xác thực grammar rồi tạo BigDecimal từ chuỗi. So sánh với việc phụ thuộc locale mặc định.

**Bài tập 8 — Vòng đời input.** Đọc file UTF-8 bằng BufferedReader và Scanner trong try-with-resources. Giải thích vì sao không đóng Scanner dùng chung bọc System.in ở một phương thức tiện ích.

## 21. Ghi nhớ

- Locale quy định dấu thập phân, dấu phân nhóm và cách nhận diện số theo khu vực; radix quy định hệ cơ số cho số nguyên.
- Dùng `useLocale(Locale)` để đặt locale và `locale()` để quan sát cấu hình; tránh phụ thuộc default locale cho dữ liệu có hợp đồng cố định.
- Dùng `useRadix(int)` để đặt radix mặc định; miền hợp lệ từ 2 đến 36 và mặc định là 10.
- `nextInt(radix)`, `nextLong(radix)` và `nextBigInteger(radix)` cho phép chọn cơ số riêng từng lần đọc.
- `hasNextInt(radix)` phải dùng cùng radix với thao tác đọc tương ứng; token không hợp lệ vẫn còn trong input cho đến khi được tiêu thụ.
- Radix không áp dụng cho `nextDouble()` hoặc `nextBigDecimal()`; BigDecimal vẫn là số thập phân theo locale.
- Dùng BigDecimal khi cần giữ giá trị thập phân chính xác; tách bước parsing khỏi quy tắc tính toán và làm tròn nghiệp vụ.
- Locale và radix không thay đổi delimiter; thiết kế ranh giới token sao cho không xung đột với dấu thập phân/phân nhóm.
- Scanner không an toàn khi nhiều thread dùng chung mà không đồng bộ; ưu tiên một Scanner cho một luồng đọc.
- Chọn charset tường minh cho nguồn byte và quản lý vòng đời Scanner/Reader đúng quyền sở hữu; không đóng System.in dùng chung quá sớm.

