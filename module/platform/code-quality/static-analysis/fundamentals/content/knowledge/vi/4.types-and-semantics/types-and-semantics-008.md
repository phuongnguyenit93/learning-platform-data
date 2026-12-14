# Ngữ nghĩa số nguyên Java khác với số nguyên toán học

## Mục tiêu học tập

Trong toán học, tập số nguyên `ℤ` không có giới hạn trên hoặc dưới. Với Java, những kiểu nguyên như `int` và `long` có **số bit hữu hạn**, nên một phép tính hợp lệ về cú pháp không nhất thiết cho kết quả như khi tính trên `ℤ`. Tràn số, phép chia lấy phần nguyên, quy tắc dấu của phép dư, chuyển kiểu và phép dịch bit đều có ngữ nghĩa riêng.

Sự khác biệt đặc biệt quan trọng trong phân tích tĩnh mã nguồn và bytecode: để phát hiện lỗi, chứng minh bất biến hoặc kiểm tra nguy cơ bảo mật, analyzer phải suy luận đúng về **giá trị mà Java thật sự tính**, thay vì dùng các quy tắc số học toán học một cách máy móc.

Sau bài học, bạn có thể:

1. Nêu miền giá trị và quy tắc biểu diễn của các kiểu nguyên Java.
2. Tính được kết quả của phép cộng/trừ/nhân tràn số, phép chia và phép dư với số âm.
3. Phân biệt mở rộng kiểu trước phép toán với ép kiểu sau phép toán; nhận diện lỗi ở cast, toán tử gán kết hợp và literal.
4. Giải thích vì sao một số suy luận đại số và so sánh đúng trên `ℤ` lại sai đối với `int`/`long`.
5. Đọc đúng cảnh báo của công cụ phân tích tĩnh và chọn cách kiểm tra tràn số có căn cứ trong Java.

## 1. Miền giá trị: `ℤ` và các kiểu số nguyên Java

| Kiểu Java | Số bit | Miền giá trị | Ghi chú |
| --- | ---: | --- | --- |
| `byte` | 8 | -128 đến 127 | Có dấu |
| `short` | 16 | -32.768 đến 32.767 | Có dấu |
| `char` | 16 | 0 đến 65.535 | Không dấu; biểu diễn một đơn vị mã UTF-16, không nhất thiết là cả ký tự Unicode |
| `int` | 32 | -2.147.483.648 đến 2.147.483.647 | Có dấu, dùng nhiều trong phép toán thông thường |
| `long` | 64 | -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 | Có dấu, hậu tố literal `L` khi cần |

Số nguyên toán học có thể tiếp tục tăng mãi; `int` chỉ có **2³² mẫu bit**. Java diễn giải mẫu bit của `int` theo biểu diễn bù hai (*two's complement*): bit cao nhất tham gia biểu thị dấu. Tương tự, `long` có 2⁶⁴ mẫu bit và miền số nguyên có dấu 64-bit.

Một số ranh giới dễ nhớ:

```java
int max = Integer.MAX_VALUE; //  2_147_483_647
int min = Integer.MIN_VALUE; // -2_147_483_648
long big = 3_000_000_000L;  // Vượt miền int nhưng còn trong miền long
```

Một `int` **không trở thành `long` chỉ vì kết quả toán học quá lớn**. Kiểu của biểu thức được xác định bởi quy tắc kiểu và chuyển đổi số học của Java trước khi đánh giá biểu thức.

### Nhìn `int` như mẫu bit 32-bit

Khi thực hiện cộng/trừ/nhân nguyên bằng các opcode tương ứng, kết quả được giữ trong 32 bit cuối và diễn giải lại thành giá trị có dấu. Ta có thể mô tả phần mẫu bit bằng số học modulo:

```text
Mẫu bit kết quả int = (kết quả nguyên toán học) mod 2^32
```

Ví dụ:

```text
2_147_483_647 + 1 = 2_147_483_648     (trên ℤ)
Mẫu bit 32-bit = 0x80000000
Giá trị Java int = -2_147_483_648
```

**Chú ý:** Mô hình modulo này mô tả thích hợp cho cộng/trừ/nhân và biểu diễn bit. Nó **không có nghĩa tất cả phép toán Java đều là phép toán modulo**, đặc biệt phép chia, phép dư, so sánh có dấu và ném ngoại lệ có các quy tắc khác.

## 2. Tràn số nguyên: kết quả được xác định, không tự ném ngoại lệ

Xét:

```java
int a = Integer.MAX_VALUE;
int b = a + 1;
System.out.println(b); // -2147483648

int c = Integer.MIN_VALUE;
int d = c - 1;
System.out.println(d); // 2147483647

int e = 1_500_000_000 + 1_500_000_000;
System.out.println(e); // -1294967296
```

Với `int` và `long`, cộng/trừ/nhân thường **quay vòng theo bề rộng bit** khi tràn, không tự phát `ArithmeticException`. Điều này là ngữ nghĩa được Java xác định; không được coi đó là hành vi không xác định rồi tùy tiện suy diễn theo quy tắc khác.

Điều này phá vỡ nhiều mệnh đề đúng trên số nguyên toán học:

```java
int x = Integer.MAX_VALUE;
System.out.println(x + 1 > x); // false

int left  = 1_500_000_000;
int right = 1_500_000_000;
System.out.println(left + right >= 0); // false
```

Mệnh đề “`x + 1 > x` với mọi `x`” đúng trên `ℤ` nhưng **không đúng với mọi `int`**. Tương tự, “hai số không âm có tổng không âm” không phải bất biến của phép cộng `int` khi có thể tràn.

### Phân biệt phép toán `int` và lưu vào `long`

```java
int a = 1_500_000_000;
int b = 1_500_000_000;

long wrong = a + b;         // -1294967296: phép cộng int đã tràn
long correct = (long) a + b; // 3000000000: mở rộng a trước khi cộng
long alsoWrong = (long) (a + b); // -1294967296
```

Java **đánh giá phép cộng theo kiểu toán hạng trước**, sau đó mới gán hoặc ép kết quả sang `long`. Ép kiểu sau một phép toán đã tràn không thể khôi phục những bit đã mất.

Với hai toán hạng `long`, mở rộng sang `long` cũng không giúp tránh tràn khi kết quả vượt miền 64-bit; khi đó cần kiểm tra giới hạn hoặc dùng biểu diễn số lớn hơn.

## 3. Phép chia và phép dư: không dùng quy tắc chia làm tròn xuống

Với số nguyên có dấu trong Java, phép chia `/` **lấy phần nguyên bằng cách cắt về 0** (*truncate toward zero*). Phép dư `%` được xác định sao cho, khi phép chia có nghĩa:

```text
a = (a / b) * b + (a % b)       với b != 0
```

Ngoài trường hợp tràn đặc biệt `MIN_VALUE / -1`, công thức cũng phù hợp với các kết quả số nguyên toán học thông thường; trong Java, đồng nhất thức được bảo toàn theo ngữ nghĩa kiểu nguyên. Dấu của phần dư khác 0 theo dấu **số bị chia** (`a`).

| Biểu thức Java | Kết quả | Phân biệt với cách hiểu toán học |
| --- | ---: | --- |
| `7 / 3` | `2` | Bỏ phần lẻ |
| `-7 / 3` | `-2` | Cắt về 0, không làm tròn xuống `-3` |
| `7 / -3` | `-2` | Cắt về 0 |
| `-7 / -3` | `2` | Thương dương |
| `7 % 3` | `1` | Dư cùng dấu với số bị chia |
| `-7 % 3` | `-1` | Không phải `2` |
| `7 % -3` | `1` | Dấu số chia không quyết định dấu phần dư |
| `-7 % -3` | `-1` | Dư âm |

Ví dụ một lỗi chọn vị trí trong mảng:

```java
int index = -1;
int size = 5;
int slot = index % size; // -1, không nằm trong [0, 4]
```

Nếu muốn tính phần dư không âm theo một số chia dương, có thể dùng:

```java
int slot = Math.floorMod(index, size); // 4, khi index = -1, size = 5
```

`Math.floorDiv(a, b)` cho thương **làm tròn xuống** (*floor*) và `Math.floorMod(a, b)` cho phần dư tương ứng, ví dụ:

```java
System.out.println(-7 / 3);            // -2
System.out.println(-7 % 3);            // -1
System.out.println(Math.floorDiv(-7, 3)); // -3
System.out.println(Math.floorMod(-7, 3)); //  2
```

Đừng thay `%` bằng `floorMod` một cách vô thức: chúng phục vụ các hợp đồng khác nhau, nhất là khi số chia âm.

### Hai trường hợp biên bắt buộc nhớ

**Chia cho 0:** toán tử chia và dư số nguyên ném `ArithmeticException` khi mẫu số bằng 0.

```java
int n = 42;
// int q = n / 0; // Ném ArithmeticException nếu biểu thức được thực thi
// int r = n % 0; // Cũng ném ArithmeticException
```

**Giá trị nhỏ nhất chia cho -1:** trị tuyệt đối của `Integer.MIN_VALUE` không biểu diễn được dưới dạng `int` dương:

```java
int min = Integer.MIN_VALUE;
System.out.println(min / -1); // -2147483648 (tràn), không ném ngoại lệ
System.out.println(min % -1); // 0
System.out.println(-min);     // -2147483648
System.out.println(Math.abs(min)); // -2147483648
```

Tương tự với `Long.MIN_VALUE`. Khi tính trị tuyệt đối hoặc đổi dấu, **`Math.abs` không bảo đảm kết quả không âm cho mọi giá trị nguyên có dấu**.

## 4. Thăng kiểu, ép kiểu và toán tử gán kết hợp

### 4.1. Binary numeric promotion

Trong phần lớn phép toán số học nhị phân, `byte`, `short` và `char` được **thăng thành `int`**; nếu có `long` thì phép toán nguyên diễn ra theo `long`. Sự kiện xảy ra trước khi gán kết quả:

```java
byte a = 100;
byte b = 100;
int sum = a + b;      // 200: a và b được thăng thành int
byte narrowed = (byte) (a + b); // -56: ép về 8-bit sau phép cộng
```

Việc `sum` bằng 200 không có nghĩa `byte` lưu được 200. Cast từ kiểu nguyên rộng sang kiểu hẹp giữ lại các bit thấp tương ứng (và diễn giải theo miền giá trị của kiểu đích); kết quả có thể đổi dấu.

### 4.2. Toán tử gán kết hợp có phép ép ngầm

```java
byte count = 127;
count += 1;
System.out.println(count); // -128
```

Về mặt kiểu, dạng `E1 op= E2` thường tương đương việc tính phép toán rồi **ép về kiểu của `E1`**, với quy tắc `E1` chỉ được đánh giá một lần. Bởi vậy:

```java
byte count = 127;
// count = count + 1; // Không biên dịch: biểu thức count + 1 là int
count = (byte) (count + 1); // -128, tương tự hiệu ứng giá trị của +=
```

`++` và `--` trên biến kiểu nguyên hẹp cũng có thể quay vòng. Một analyzer cần biết cả kiểu của biểu thức lẫn kiểu lưu trữ để không kết luận sai.

### 4.3. Hằng số và literal

```java
int a = 2_147_483_647;    // Hợp lệ: Integer.MAX_VALUE
long b = 3_000_000_000L;  // Hậu tố L xác định literal kiểu long
// long c = 3_000_000_000; // Không hợp lệ: literal thập phân vượt miền int
```

Java có những quy tắc đặc biệt cho hằng số nguyên ở lúc biên dịch, bao gồm trường hợp literal đại diện trị tuyệt đối của giá trị nhỏ nhất khi đứng sau dấu trừ. Không nên đoán miền số chỉ từ biến nhận kết quả: **literal và phép tính trung gian vẫn tuân theo kiểu riêng**.

## 5. Phép dịch bit và so sánh có dấu

Java có ba toán tử dịch bit cho kiểu nguyên:

- `<<`: dịch trái, các bit dịch ra ngoài bị bỏ; các bit thấp mới điền 0.
- `>>`: dịch phải có dấu, điền bit dấu ở phía trái.
- `>>>`: dịch phải không dấu (*logical right shift*), điền bit 0 ở phía trái.

```java
System.out.println(-8 >> 1);  // -4
System.out.println(-8 >>> 1); // 2147483644
System.out.println(1 << 31);  // -2147483648
```

Một chi tiết dễ gây lỗi: số bit dịch **không được dùng nguyên vẹn**. Với `int`, Java dùng 5 bit thấp của số dịch (tương đương lấy modulo 32); với `long`, dùng 6 bit thấp (modulo 64).

```java
System.out.println(1 << 32);   // 1, vì 32 & 0x1f = 0
System.out.println(1L << 64);  // 1, vì 64 & 0x3f = 0
System.out.println(1 << 33);   // 2, như dịch 1 bit
```

Trên số nguyên toán học, “dịch trái 32 bit” có thể được hiểu là nhân với 2³²; Java `1 << 32` lại trả 1. Với `int`, các phép toán dịch còn chịu giới hạn 32-bit, nên không thể diễn giải mọi phép dịch bằng cách nhân/chia số nguyên toán học.

### Có những API xử lý `int` như số không dấu

`int` vẫn là giá trị có dấu khi dùng so sánh thông thường như `<` hoặc `>`. Khi cần so sánh theo **mẫu bit không dấu**, Java cung cấp API như:

```java
int bits = -1; // Mẫu bit 0xffffffff
System.out.println(bits < 1); // true: so sánh có dấu
System.out.println(Integer.compareUnsigned(bits, 1) > 0); // true
```

Hai kết quả `true` ở đây trả lời **hai câu hỏi khác nhau**: `-1 < 1` đúng theo signed int; còn mẫu bit `0xffffffff` được xem là 4.294.967.295 nên lớn hơn 1 theo unsigned. Việc theo dõi signedness rất quan trọng trong kiểm tra giới hạn, giao thức nhị phân và mã xử lý bit.

## 6. Vì sao phép biến đổi đại số có thể làm sai chương trình?

Một bộ phân tích tĩnh hoặc bộ tối ưu hóa phải dùng phép biến đổi **bảo toàn ngữ nghĩa Java**, bao gồm tràn số, dấu và ngoại lệ. Không thể dùng toàn bộ định luật trên `ℤ` để suy ra bất biến cho chương trình Java.

| Phép suy luận hoặc biến đổi | Trên số nguyên toán học | Khi áp dụng cho Java |
| --- | --- | --- |
| Nếu `x >= 0` thì `x + 1 > x` | Đúng | Sai với `x = Integer.MAX_VALUE` |
| Nếu `a >= 0`, `b >= 0` thì `a + b >= 0` | Đúng | Sai khi cộng tràn |
| Nếu `x != 0` thì `abs(x) > 0` | Đúng | Sai với `x = Integer.MIN_VALUE` và `Math.abs(int)` |
| `a / b` giống phép chia thực rồi làm tròn xuống | Có thể là định nghĩa của floor division | Sai cho số âm với `/` của Java |
| `(a + b) / 2` luôn là trung bình nguyên gần nhất theo cách cắt về 0 | Đúng nếu `a+b` được tính trên `ℤ` | Có thể sai do `a+b` tràn trước |
| `(long) (a + b)` tránh tràn `int` | Phép ép không có trong biểu thức toán học | Sai; cần mở rộng **trước** phép cộng |

Ví dụ trung bình của hai số lớn:

```java
int a = 1_500_000_000;
int b = 1_500_000_000;

int wrongAverage = (a + b) / 2; // -647483648
int safeAverage = (int) (((long) a + b) / 2); // 1500000000
```

Với **mọi hai giá trị `int`**, tổng của chúng còn nằm trong miền `long`, nên cách tính trung bình ở trên không tràn. Phép chia `/ 2` vẫn cắt về 0; nếu nghiệp vụ muốn làm tròn kiểu khác, cần quy định riêng.

Không phải mọi định luật đại số đều sai. Ví dụ, cộng và nhân `int` vẫn có tính kết hợp nếu chỉ xét kết quả mẫu bit theo modulo 2³², nhưng **so sánh có dấu, chia, dư, chuyển kiểu, ngoại lệ và việc chen các phép khác vào biểu thức** có thể phá vỡ những biến đổi tưởng như hiển nhiên. Phải chứng minh theo đúng toán tử và kiểu Java cụ thể.

## 7. Đọc đúng các opcode và quy tắc của phân tích tĩnh

Khi phân tích class file, analyzer gặp những opcode như `iadd`, `isub`, `imul`, `idiv`, `irem`, `ladd` và `ishl`. Tên opcode giúp xác định **bề rộng và loại phép toán**:

| Opcode ví dụ | Mô hình phù hợp | Cảnh báo/kiểm tra cần xem |
| --- | --- | --- |
| `iadd`, `imul` | Cộng/nhân `int` 32-bit, có thể quay vòng | Integer overflow, sai kiểm tra giới hạn |
| `ladd`, `lmul` | Cộng/nhân `long` 64-bit, có thể quay vòng | Long overflow, lỗi tính toán lớn |
| `idiv`, `ldiv` | Chia nguyên cắt về 0; mẫu số 0 gây ngoại lệ | Division by zero, tình huống `MIN_VALUE / -1` |
| `irem`, `lrem` | Phần dư theo ngữ nghĩa Java | Mẫu số 0, chỉ số âm nếu dùng `% size` |
| `i2b`, `i2s`, `i2c` | Thu hẹp từ `int` về `byte`, `short`, `char` | Narrowing conversion, mất bit/đổi dấu |
| `ishl`, `ishr`, `iushr` | Dịch bit `int`; mask số bit dịch | Sai giả định về dịch quá 31 bit hoặc dấu |

**Một analyzer chỉ dùng khoảng số nguyên toán học** có thể kết luận sai rằng một biến không âm vẫn không âm sau cộng. Phân tích sound cho Java phải mô hình hóa được wraparound, hoặc chứng minh phép toán đang xét không tràn trong những đường đi liên quan.

### 7.1. Ví dụ trừu tượng hóa khoảng giá trị

Giả sử dữ liệu đầu vào có ràng buộc:

```java
static int addOne(int x) {
    if (x < 0) {
        throw new IllegalArgumentException();
    }
    return x + 1;
}
```

Sau nhánh `if`, một **interval analysis** có thể biết `x ∈ [0, Integer.MAX_VALUE]`. Nhưng điều đó chưa đủ để suy ra `x + 1 ∈ [1, Integer.MAX_VALUE]`, vì trường hợp `x == Integer.MAX_VALUE` cho kết quả `Integer.MIN_VALUE`.

Một phép phân tích đúng có thể:

- Giữ mô hình **bit-vector** đúng bề rộng, qua đó thấy trường hợp wraparound.
- Tách đường `x == Integer.MAX_VALUE` khỏi đường `x < Integer.MAX_VALUE`.
- Dùng một miền trừu tượng có khả năng biểu diễn kết quả `[-2147483648] ∪ [1, 2147483647]` hoặc nới rộng về tập giá trị bao phủ an toàn.
- Thêm hợp đồng/kiểm tra đầu vào để loại trừ tràn nếu đó là điều nghiệp vụ yêu cầu.

Mô hình xấp xỉ quá rộng có thể báo **false positive**, nhưng một mô hình dùng `ℤ` và quên wrap có thể tạo **false negative** đối với các lỗi chỉ xuất hiện khi tràn. Chất lượng kết luận phụ thuộc ngữ nghĩa và giả định của rule, không chỉ vào việc analyzer chạy trên source hay bytecode.

### 7.2. Một đường lỗi bảo mật từ số nguyên tràn

Xét một bước kiểm tra kích thước dữ liệu:

```java
static boolean withinLimit(int records, int bytesPerRecord, int limit) {
    if (records < 0 || bytesPerRecord < 0 || limit < 0) {
        return false;
    }
    int total = records * bytesPerRecord;
    return total <= limit;
}
```

Nếu bên gọi dùng `withinLimit` để quyết định chấp nhận một kích thước, phép nhân `int` có thể làm điều kiện kiểm tra sai:

```java
System.out.println(withinLimit(65_536, 65_537, 1_000_000));
// true: tích toán học = 4_295_032_832
// Kết quả int sau wrap = 65_536, nên vượt qua kiểm tra giới hạn
```

Về nghiệp vụ, kích thước thực vượt một triệu rất xa; điều kiện đã bị **bypass do overflow**. Đây là nguy cơ đối với quota, phân bổ bộ nhớ, tính giá, độ dài thông điệp hoặc kích thước payload, tùy cách hệ thống dùng kết quả. Nó không tự chứng minh hệ thống có lỗ hổng khai thác được: cần xem nguồn đầu vào, ràng buộc và luồng sử dụng giá trị.

Một cách sửa cho các tham số có kiểu `int` không âm:

```java
static boolean withinLimit(int records, int bytesPerRecord, int limit) {
    if (records < 0 || bytesPerRecord < 0 || limit < 0) {
        return false;
    }
    long total = (long) records * bytesPerRecord;
    return total <= limit;
}
```

Tích lớn nhất của hai `int` không âm vẫn nằm trong miền `long`, vì vậy bước chuyển kiểu **trước phép nhân** làm phép kiểm tra này chính xác trong phạm vi tham số đã nêu. Nếu đầu vào đã là `long` hoặc phép nhân có thêm thừa số, cần chứng minh miền kết quả hoặc dùng phép tính có kiểm tra tràn.

## 8. Các cách xử lý tràn số trong Java

### 8.1. Dùng `Math.*Exact` khi tràn phải bị từ chối

```java
int sum = Math.addExact(a, b);          // ArithmeticException nếu tràn int
int difference = Math.subtractExact(a, b);
int product = Math.multiplyExact(a, b);
int negated = Math.negateExact(a);      // Bắt trường hợp MIN_VALUE
long widened = Math.multiplyExact(xLong, yLong); // Kiểm tra tràn long
```

Những API này chuyển tình huống tràn từ **quay vòng âm thầm** thành ngoại lệ có thể xử lý. Chúng hữu ích với tiền, giới hạn truy cập, tính toán kích thước và các phép tính mà hệ thống không chấp nhận mất chính xác do overflow. Không dùng chúng nếu hợp đồng thực sự cần số học modulo, ví dụ các thao tác bit cụ thể.

Một dạng khác là **kiểm tra trước phép tính**, đặc biệt khi miền đầu vào đã được giới hạn:

```java
static int addNonNegative(int a, int b) {
    if (a < 0 || b < 0) {
        throw new IllegalArgumentException("Require nonnegative values");
    }
    if (a > Integer.MAX_VALUE - b) {
        throw new ArithmeticException("int overflow");
    }
    return a + b;
}
```

Kiểm tra trên đúng vì `b >= 0`, nên `Integer.MAX_VALUE - b` không tràn. Không nên dùng cùng công thức nguyên xi cho mọi trường hợp số âm/dương mà chưa chứng minh tiền điều kiện.

### 8.2. Mở rộng kiểu trước phép toán

Khi kết quả chắc chắn vừa trong `long`:

```java
long sum = (long) a + b;   // a, b là int
long product = (long) a * b; // a, b là int
```

Đây là lựa chọn đơn giản, nhanh và giúp analyzer dễ theo dõi miền giá trị. Nếu sau đó phải trả về `int`, dùng kiểm tra miền:

```java
int result = Math.toIntExact(product);
```

`Math.toIntExact` ném `ArithmeticException` nếu `long` không nằm trong miền `int`; cast `(int) product` sẽ cắt bit và có thể đổi dấu.

### 8.3. Dùng `BigInteger` nếu cần số nguyên lớn chính xác

```java
java.math.BigInteger exactSum = java.math.BigInteger.valueOf(a)
        .add(java.math.BigInteger.valueOf(b));
```

`BigInteger` hỗ trợ số nguyên có độ chính xác tùy ý trong giới hạn tài nguyên hệ thống, không có wraparound kiểu `int`/`long`. Đổi lại, phép tính và cấp phát có chi phí cao hơn; khi đưa kết quả trở về primitive type, vẫn cần chọn cách chuyển có kiểm tra như `intValueExact()`.

### 8.4. Chọn quy tắc theo hợp đồng nghiệp vụ

| Nhu cầu | Lựa chọn thường phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Tổng, tích bắt buộc vừa trong `int` | `Math.addExact`/`multiplyExact` | Xử lý ngoại lệ ở đâu |
| Hai `int` có thể tạo giá trị lớn hơn `int` | Ép một toán hạng thành `long` trước phép toán | Kết quả có vừa `long` không |
| Kết quả cần lớn hơn `long` | `BigInteger` | Giới hạn tài nguyên và chuyển đổi dữ liệu |
| Vị trí vòng tròn với chỉ số có thể âm | `Math.floorMod(index, positiveSize)` | `size > 0` |
| Mã thao tác bit/cấu trúc modulo | Phép nguyên thông thường với mô tả rõ wraparound | So sánh signed/unsigned và số bit dịch |
| Bảo mật: giới hạn kích thước, quota, số lượng | Kiểm tra miền và dùng phép tính không mất chính xác | Dữ liệu có đến từ nguồn không tin cậy, giá trị có được dùng tiếp đúng cách |

Không thể có một quy tắc chung “mọi overflow đều là lỗi”. Ví dụ một số thuật toán băm chủ ý sử dụng phép toán modulo 2³². Chất lượng cảnh báo nằm ở chỗ công cụ hiểu **hợp đồng ứng dụng** và phân biệt wraparound được thiết kế với wraparound ngoài ý muốn.

## 9. Cách đọc cảnh báo phân tích tĩnh về số nguyên

Khi công cụ báo `Integer overflow`, `Possible negative array size`, `Incorrect bounds check` hoặc `Division by zero`, hãy làm theo trình tự:

1. **Xác định kiểu thật của biểu thức:** `int`, `long`, kiểu hẹp đã thăng thành `int`, hay cast về kiểu hẹp? Đọc cả toán hạng và các kết quả trung gian, không chỉ biến nhận.
2. **Xác định ngữ nghĩa phép toán:** cộng/nhân wraparound, chia cắt về 0, dư có dấu số bị chia, dịch bit có mask hoặc API `*Exact` ném ngoại lệ.
3. **Truy ngược miền đầu vào:** dữ liệu từ người dùng, network, database, file, cấu hình, trường của đối tượng hay hằng số? Điều kiện bảo vệ có thực sự bao phủ mọi entry point không?
4. **Xây dựng phản ví dụ khả thi:** thử giá trị biên như `0`, `-1`, `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, `Long.MAX_VALUE` và cặp số mà tổng/tích vượt miền kiểu.
5. **Kiểm tra cả đường đi và nơi sử dụng:** kết quả âm/nhỏ do tràn có làm qua mặt quota, định vị sai chỉ số hoặc cấp phát bộ nhớ sai không?
6. **Đối chiếu mô hình công cụ:** analyzer có biết quy tắc bit-vector, phép ép kiểu và hợp đồng thư viện không? Một cảnh báo có thể là false positive nếu ràng buộc loại trừ tràn; ngược lại, báo cáo sạch chưa bảo đảm không có lỗi.
7. **Chọn sửa lỗi theo hợp đồng:** chuyển kiểu trước phép toán, dùng API exact, kiểm tra trước, hoặc giữ wraparound có chủ đích kèm test giải thích hành vi.

### Ví dụ test biên ngắn

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class IntegerSemanticsTest {
    @Test
    void integerOverflowWraps() {
        assertEquals(Integer.MIN_VALUE, Integer.MAX_VALUE + 1);
    }

    @Test
    void exactAdditionRejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Math.addExact(Integer.MAX_VALUE, 1));
    }

    @Test
    void negativeDivisionTruncatesTowardZero() {
        assertEquals(-2, -7 / 3);
        assertEquals(-1, -7 % 3);
        assertEquals(2, Math.floorMod(-7, 3));
    }

    @Test
    void wideningMustHappenBeforeAddition() {
        int a = 1_500_000_000;
        int b = 1_500_000_000;
        assertEquals(3_000_000_000L, (long) a + b);
        assertEquals(-1_294_967_296L, (long) (a + b));
    }
}
```

Trong IDE, build hoặc CI, những test này bổ sung **bằng chứng về trường hợp cụ thể**; chúng không thay thế phân tích tĩnh với miền đầu vào lớn. Kết hợp chúng với công cụ đọc source/bytecode giúp kiểm tra giả định về kiểu, đường dữ liệu và việc xử lý tràn số trong các đường gọi dài.

## 10. Tự kiểm tra

**Câu 1.** Vì sao `long result = Integer.MAX_VALUE + 1;` không trả về `2147483648L`?

**Trả lời:** Hai toán hạng của phép cộng là `int`; phép cộng được tính theo `int` và đã tràn thành `Integer.MIN_VALUE` trước khi chuyển kết quả sang `long`.

**Câu 2.** `-7 % 3` và `Math.floorMod(-7, 3)` lần lượt bằng bao nhiêu?

**Trả lời:** `-1` và `2`. Phép `%` gắn với chia cắt về 0, còn `floorMod` gắn với chia làm tròn xuống khi số chia dương.

**Câu 3.** `Math.abs(Integer.MIN_VALUE) >= 0` có đúng không?

**Trả lời:** Không. `Math.abs(Integer.MIN_VALUE)` vẫn là `Integer.MIN_VALUE` âm vì trị tuyệt đối toán học vượt miền `int`.

**Câu 4.** Vì sao `1 << 32` trả 1 mà không phải 0?

**Trả lời:** Với dịch bit `int`, chỉ 5 bit thấp của số dịch được dùng; `32 & 31 = 0`, nên đây là dịch 0 bit.

**Câu 5.** Analyzer biết `x >= 0` ở trước `return x + 1;`. Có thể kết luận giá trị trả về luôn dương không?

**Trả lời:** Không. Nếu `x = Integer.MAX_VALUE`, `x + 1` tràn thành `Integer.MIN_VALUE`. Cần thêm tiền điều kiện `x < Integer.MAX_VALUE`, dùng phép toán exact hoặc tính với kiểu đủ rộng.

**Câu 6.** Nếu phép nhân số lượng và kích thước có thể tràn `int`, dùng `(long) (count * size)` đã đủ chưa?

**Trả lời:** Chưa. Ép kiểu xảy ra **sau** phép nhân. Khi `count` và `size` là `int`, dùng `(long) count * size` để phép nhân được thực hiện theo `long`; sau đó kiểm tra miền giá trị mà ứng dụng cho phép.

## Ghi nhớ

- `int` và `long` có miền hữu hạn; cộng/trừ/nhân tràn theo mẫu bit, thường không tự ném ngoại lệ.
- Phép chia nguyên Java **cắt về 0**, phần dư theo dấu số bị chia; `/ 0` và `% 0` ném `ArithmeticException`.
- Ép kiểu sau khi phép toán đã tràn **không khôi phục được kết quả**. Hãy mở rộng toán hạng trước phép toán hoặc kiểm tra bằng `Math.*Exact`.
- `Math.abs(MIN_VALUE)`, chuyển kiểu hẹp, dịch bit quá bề rộng và so sánh signed/unsigned là những điểm dễ làm sai suy luận.
- Phân tích tĩnh đúng cần mô hình hóa **ngữ nghĩa Java thật** trên source hoặc bytecode và kết hợp điều kiện thực thi để phân biệt cảnh báo lỗi với wraparound có chủ đích.
