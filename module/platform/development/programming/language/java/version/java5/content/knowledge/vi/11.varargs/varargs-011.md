# Chi phí cấp phát và trường hợp nên dùng chữ ký cố định

## 1. Vì sao varargs có chi phí cần quan tâm?

**Varargs (variable arity)**, được giới thiệu từ Java 5, cho phép phương thức nhận số lượng đối số linh hoạt bằng cú pháp `Type...`. Đây vẫn là tính năng thiết thực trong Java hiện đại, đặc biệt với các API tổng hợp dữ liệu, định dạng thông điệp và những hàm nhận danh sách phần tử có độ dài thay đổi.

```java
static int sum(int... numbers) {
    int result = 0;
    for (int number : numbers) {
        result += number;
    }
    return result;
}

// Có thể gọi với 0, 1 hoặc nhiều đối số:
int a = sum();
int b = sum(10);
int c = sum(10, 20, 30);
```

Cú pháp bên ngoài gọn, nhưng bên trong phương thức, `numbers` thực chất có kiểu **`int[]`**. Khi lời gọi truyền các đối số rời rạc như `sum(10, 20, 30)`, Java tạo một mảng phù hợp để chứa những đối số đó, rồi chuyển mảng vào phương thức. Quá trình này có thể gây **cấp phát bộ nhớ và tạo thêm việc cho GC**, đặc biệt khi lời gọi nằm trên đường xử lý rất thường xuyên.

Tuy nhiên, không phải mọi lời gọi varargs đều tạo mảng mới ở thời điểm chạy: người gọi có thể truyền sẵn một mảng; trình biên dịch/JIT cũng có thể tối ưu một số trường hợp. Hiệu năng thực tế phụ thuộc vào hình thức lời gọi, khả năng tối ưu của JDK và cách phương thức sử dụng mảng.

**Mục tiêu bài học:**

1. Hiểu sự khác nhau giữa chữ ký `int...` và lời gọi với nhiều đối số rời rạc.
2. Nhận biết khi nào có mảng được tạo cho lời gọi varargs và khi nào mảng sẵn có được chuyển trực tiếp.
3. Phân tích chi phí cấp phát, boxing và ảnh hưởng đến thời gian chạy/GC mà không đưa ra kết luận tuyệt đối.
4. Quyết định dùng **chữ ký cố định**, **nhiều overload**, **varargs** hoặc **tham số mảng/collection** theo nhu cầu API.
5. Đo hiệu năng phù hợp bằng JMH trước khi tối ưu đường xử lý nóng.

## 2. Varargs thực chất là một tham số mảng

Trong khai báo phương thức, một tham số dạng `T...` tương ứng với một tham số kiểu mảng `T[]`. Tham số này bắt buộc đứng **cuối** danh sách tham số.

```java
static int sum(int... values) {
    System.out.println(values.length); // values là int[]
    int result = 0;
    for (int value : values) {
        result += value;
    }
    return result;
}
```

Khác biệt chủ yếu nằm ở **cú pháp lời gọi**: hàm có tham số varargs cho phép truyền nhiều phần tử tách rời. Các dạng sau minh họa cách trình biên dịch xử lý:

| Lời gọi | Ý nghĩa về mặt ngôn ngữ | Mảng mới cho varargs? |
| --- | --- | --- |
| `sum()` | Truyền một mảng `int[]` rỗng khi dùng variable arity | Về ngữ nghĩa có mảng rỗng; tối ưu runtime tùy JIT |
| `sum(5)` | Đóng `5` vào mảng một phần tử | Có mảng được hình thành theo ngữ nghĩa lời gọi |
| `sum(5, 7)` | Đóng `5, 7` vào mảng hai phần tử | Có mảng được hình thành theo ngữ nghĩa lời gọi |
| `sum(new int[]{5, 7})` | Truyền mảng được tạo tường minh | Không cần thêm mảng chuyển đổi varargs |
| `int[] data = {5, 7}; sum(data)` | Truyền trực tiếp mảng `data` hiện có | Không cần tạo mảng mới để gom các đối số |

Để hình dung, lời gọi:

```java
int total = sum(5, 7);
```

có ngữ nghĩa gần tương đương:

```java
int[] temporary = new int[] {5, 7};
int total = sum(temporary);
```

Đây là **mô hình giải thích ngữ nghĩa**, không phải cam kết máy ảo bắt buộc tạo đối tượng mảng vật lý sau tối ưu JIT. Việc dùng biến `temporary` chỉ để người học nhìn rõ phần gom đối số.

Ngược lại, phương thức khai báo:

```java
static int sumArray(int[] values) { /* ... */ return 0; }
```

không nhận cú pháp `sumArray(5, 7)`; người gọi phải đưa vào một `int[]`. Hai phương thức `sum(int...)` và `sumArray(int[])` có cùng kiểu tham số cấp JVM nếu tên phương thức giống nhau, nên **không thể cùng khai báo `sum(int...)` và `sum(int[])` trong một lớp** như hai overload riêng.

### 2.1. Lời gọi varargs có thể đi qua hai chế độ

Java xem xét lời gọi phương thức với **số tham số cố định** trước, sau đó mới đến chế độ **variable arity** nếu cần. Với một phương thức `sum(int... values)`, các cách gọi có sự khác biệt:

```java
int[] existing = {1, 2, 3};

sum(existing);   // Chấp nhận như lời gọi truyền 1 tham số int[].
sum(1, 2, 3);    // Variable arity: gom 3 int vào int[].
sum();           // Variable arity: mảng rỗng.
```

Đừng áp dụng nguyên tắc “hễ gặp `...` thì luôn cấp phát mảng mới”. Chi phí cấp phát mảng ngầm xuất hiện từ **cách gọi** và có thể được JIT loại bỏ trong tình huống phù hợp.

### 2.2. Mảng truyền vào có thể bị thay đổi

`T...` không tự sao chép mảng có sẵn; do đó phương thức có thể tác động trực tiếp lên mảng mà người gọi truyền vào:

```java
static void overwriteFirst(int... values) {
    if (values.length > 0) {
        values[0] = 999;
    }
}

int[] numbers = {1, 2};
overwriteFirst(numbers);
System.out.println(numbers[0]); // 999
```

Nếu phương thức không cần sửa dữ liệu, hãy coi mảng varargs là **chỉ đọc theo quy ước API**. Nếu cần sửa và không muốn tác động đến mảng của caller, hãy sao chép tường minh:

```java
static int[] sortedCopy(int... values) {
    int[] copy = values.clone();
    java.util.Arrays.sort(copy);
    return copy;
}
```

Việc sao chép này lại có **chi phí cấp phát riêng**, không thể nhầm với chi phí gom đối số varargs tại caller. Một API bảo toàn dữ liệu đầu vào đôi khi cần chi phí đó để đảm bảo hợp đồng đúng.

## 3. Chi phí gồm những gì?

### 3.1. Mảng đối số tạm thời

Khi cần tạo mảng, JVM phải có chỗ lưu header mảng và các phần tử. Kích thước gần đúng phụ thuộc vào:

- Loại phần tử: `int[]` lưu giá trị `int`, `Object[]` lưu các tham chiếu.
- Số phần tử: nhiều đối số thường cần mảng lớn hơn.
- Chi tiết triển khai JVM, alignment và cơ chế nén tham chiếu.

Không nên cố định một con số byte cho “một lần gọi varargs” vì kích thước đối tượng và tối ưu có thể khác giữa môi trường. Mảng có kích thước 0 vẫn là đối tượng mảng về mặt ngữ nghĩa Java, nhưng có thể được JVM tối ưu trong những điều kiện cụ thể.

Khi các mảng thực sự được cấp phát ở tốc độ cao, chúng làm tăng lưu lượng allocation và có thể tăng hoạt động thu gom rác. Điều này thường đáng quan tâm trong **hot path** như xử lý từng thông điệp, mỗi sự kiện hoặc mỗi bản ghi của một lô dữ liệu lớn.

### 3.2. Chi phí gói dữ liệu, boxing và unboxing

Varargs của kiểu nguyên thủy và varargs của kiểu tham chiếu có đặc điểm khác nhau:

```java
static long sumPrimitive(int... values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}

static int countObjects(Object... values) {
    return values.length;
}
```

```java
long total = sumPrimitive(10, 20, 30); // Mảng int[].
int count = countObjects(10, 20, 30);  // Mảng Object[]; int được boxing.
```

Trong `countObjects(10, 20, 30)`, các đối số `int` được chuyển sang `Integer` để đưa vào `Object[]`. Quá trình **boxing** có thể tạo thêm đối tượng hoặc đi qua cơ chế cache của wrapper; JIT cũng có thể tối ưu. Vì vậy, nếu API chỉ xử lý một kiểu số xác định, `int...` hoặc `long...` có ưu điểm tránh boxing mà `Object...` cần trong trường hợp này.

Đừng suy ra varargs luôn là nguyên nhân của boxing: `sumPrimitive(10, 20, 30)` tạo mảng `int[]` theo ngữ nghĩa, **không cần boxing mỗi phần tử**.

### 3.3. Chi phí thực thi phương thức và thao tác dữ liệu

Ngoài cấp phát mảng, hiệu năng còn phụ thuộc vào việc phương thức:

- Duyệt mảng bao nhiêu phần tử.
- Thực hiện format/parse, cấp phát chuỗi, truy cập I/O hoặc khóa đồng bộ.
- Có được JIT inline hay không.
- Có giữ mảng lại sau lời gọi, trả mảng ra ngoài hoặc đưa vào một đối tượng khác.

Nếu phương thức làm I/O hoặc xử lý nặng, chi phí mảng ngắn có thể rất nhỏ so với toàn bộ công việc. Với một phương thức đơn giản được gọi hàng triệu lần, chi phí gom mảng có thể trở nên đáng kể nếu JIT không loại bỏ được.

**Kết luận kỹ thuật chính xác:** varargs **có nguy cơ** gây cấp phát mảng cho lời gọi variable arity; không thể khẳng định từ mã nguồn rằng **mỗi lời gọi chắc chắn tạo ra allocation trong heap ở runtime**.

## 4. JIT, escape analysis và giới hạn của tối ưu tự động

Các JVM hiện đại có thể inline phương thức và dùng các phân tích như **escape analysis** để xác định liệu một mảng tạm có thể được loại bỏ hoặc thay bằng thao tác trực tiếp trên giá trị thành phần hay không.

Ví dụ:

```java
static int sum(int... xs) {
    int result = 0;
    for (int x : xs) {
        result += x;
    }
    return result;
}

static int calculate(int a, int b) {
    return sum(a, b);
}
```

Nếu `calculate` và `sum` được inline và trình tối ưu chứng minh mảng không cần tồn tại như đối tượng bên ngoài, việc tạo `int[]` ở runtime **có thể** bị loại bỏ. Nhưng khả năng này phụ thuộc vào:

- Phiên bản và cấu hình JVM, thời gian warm-up, ngưỡng biên dịch.
- Mã thực tế có được inline hay không.
- Mảng có thoát khỏi phạm vi (escape), ví dụ được trả về, lưu vào trường, hoặc chuyển cho code mà trình tối ưu không phân tích được.
- Cấu trúc nhánh, gọi ảo, độ lớn phương thức và đặc trưng workload.

Ví dụ làm mảng có thể phải tồn tại ở runtime:

```java
static int[] keep(int... values) {
    return values; // Trả tham chiếu mảng ra bên ngoài.
}

int[] saved = keep(1, 2, 3);
System.out.println(saved.length); // 3
```

Trong ví dụ này, code gọi cần quan sát đối tượng mảng sau lời gọi; việc loại bỏ hoàn toàn đối tượng sẽ khó hơn hoặc không phù hợp với cách thực thi. Đừng viết một API bắt buộc giữ mảng chỉ vì muốn có cú pháp varargs nếu mục tiêu duy nhất là giảm allocation.

Không dựa vào một giả định tối ưu duy nhất để quyết định API. Các tối ưu nội bộ không phải bảo đảm của đặc tả ngôn ngữ và có thể thay đổi theo môi trường chạy. Đo trên JDK, cấu hình và workload mục tiêu mới xác định được lợi ích thực tế của chữ ký cố định.

## 5. Chữ ký cố định loại bỏ điều gì?

**Chữ ký cố định** là phương thức có số tham số xác định:

```java
static int sumTwo(int a, int b) {
    return a + b;
}
```

Lời gọi:

```java
int value = sumTwo(10, 20);
```

truyền trực tiếp hai giá trị `int` mà không cần bước gom chúng thành mảng varargs. Phương thức vẫn có các chi phí khác liên quan đến phép toán, gọi hàm, hoặc cấp phát nếu phần thân tạo đối tượng; chữ ký cố định chỉ giúp **tránh phần mảng gom đối số do varargs**.

So sánh:

```java
static int add(int a, int b) {
    return a + b;
}

static int addAll(int... values) {
    int sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
```

```java
int x = add(3, 4);    // Chữ ký cố định.
int y = addAll(3, 4); // Chế độ varargs, có mảng ngầm theo ngữ nghĩa.
```

Kết quả đều là `7`, nhưng hợp đồng khác nhau: `add` nói rõ bài toán là **cộng đúng hai số**, còn `addAll` cho phép **từ 0 đến nhiều số**. Chọn chữ ký phù hợp trước hết là chọn hợp đồng API; hiệu năng là yếu tố bổ sung khi có dữ liệu đo.

### 5.1. Khi nào chữ ký cố định có lợi?

Ưu tiên chữ ký cố định khi:

1. **Số lượng đối số luôn cố định theo nghiệp vụ**, ví dụ `distance(x1, y1, x2, y2)`, `clamp(value, min, max)`.
2. **Phương thức rất ngắn và được gọi cực thường xuyên**, đặc biệt trong vòng lặp tính toán, đường xử lý độ trễ thấp, nơi chi phí phân phối đối số có thể nhìn thấy qua benchmark.
3. **Ý nghĩa từng tham số khác nhau**, ví dụ `openConnection(host, port, timeout)`: mảng `Object...` sẽ làm mất tên/kiểu của từng tham số.
4. **Kiểu của từng tham số phải rõ**, giúp trình biên dịch bắt lỗi thay vì chỉ kiểm tra số lượng đối số chung.
5. **Không muốn người gọi truyền 0 hoặc rất nhiều phần tử**, vì những số lượng đó không hợp lệ với hợp đồng.

Trong các trường hợp trên, varargs có thể khiến API kém rõ nghĩa, chưa cần bàn đến hiệu năng.

### 5.2. Không nên đổi varargs thành quá nhiều tham số cố định chỉ vì sợ mảng

Ví dụ `formatMessage(String template, Object... args)` mô tả tập đối số có độ dài tự nhiên biến đổi. Việc tạo các phương thức `formatMessage(template, arg1, ..., arg20)` thường gây phình API và chi phí bảo trì, trong khi việc định dạng chuỗi có thể tốn nhiều hơn việc gom mảng.

Hãy đánh giá tần suất gọi, đường chạy nóng, kích thước dữ liệu và kết quả đo. **Tối ưu allocation chỉ đáng làm khi vẫn giữ được hợp đồng rõ ràng và có lợi ích quan sát được**.

## 6. Overload cố định kết hợp varargs

Nếu phần lớn lời gọi dùng số đối số nhỏ ổn định nhưng đôi lúc cần nhiều hơn, có thể cung cấp **overload cố định cho trường hợp thường gặp** và một overload varargs làm dự phòng:

```java
public final class Scores {
    private Scores() {}

    public static int total(int a) {
        return a;
    }

    public static int total(int a, int b) {
        return a + b;
    }

    public static int total(int... values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }
}
```

```java
System.out.println(Scores.total(10));          // 10: overload cố định.
System.out.println(Scores.total(10, 20));      // 30: overload cố định.
System.out.println(Scores.total());            // 0: overload varargs.
System.out.println(Scores.total(10, 20, 30));  // 60: overload varargs.
```

Theo quy tắc phân giải overload, Java ưu tiên xét các phương thức có thể áp dụng bằng lời gọi **fixed arity** trước khi xét **variable arity**. Do đó `total(10, 20)` dùng phiên bản `total(int, int)`, còn `total(10, 20, 30)` dùng varargs.

**Điểm quyết định về hiệu năng:** overload cố định cần có triển khai thực sự xử lý tham số trực tiếp. Nếu overload cố định chỉ tạo mảng và gọi lại varargs:

```java
static int totalTwo(int a, int b) {
    return Scores.total(new int[] {a, b});
}
```

thì mảng vẫn được tạo tường minh (dù JIT có thể tối ưu). Mục tiêu giảm phần cấp phát do gom đối số chưa đạt được ở mức mã nguồn. Lựa chọn overload chỉ có ý nghĩa khi code triển khai và số lượng lời gọi thực tế phù hợp.

Java hiện đại cũng dùng cách thiết kế API có cả overload cố định và varargs. Ví dụ `List.of` có các overload dành cho số lượng phần tử thường gặp và dạng varargs để nhận nhiều phần tử hơn. Đây là một ví dụ tốt về việc cân bằng **khả năng sử dụng API** với các cơ hội tối ưu triển khai; không nên tự suy diễn thời gian chạy của nó nếu chưa đo.

### 6.1. Cẩn thận với overload gây nhập nhằng

Varargs tham gia phân giải overload cùng các phương thức cố định. Một số thiết kế có thể gây lỗi biên dịch vì không có lựa chọn rõ ràng:

```java
static void record(int... codes) { }
static void record(String... labels) { }

// record(); // Lỗi biên dịch: cả hai varargs đều nhận 0 đối số,
//           // không có phương thức cụ thể hơn.
```

Nếu API cần cách gọi không đối số, hãy định nghĩa ý nghĩa cụ thể của nó hoặc tránh các overload varargs có thể chồng lấn. Trong API công khai, khả năng biên dịch ổn định và dễ hiểu thường quan trọng hơn nỗ lực tiết kiệm một mảng nhỏ.

## 7. Khi nào dùng varargs, mảng hay collection?

| Nhu cầu thực tế | Chữ ký gợi ý | Lý do |
| --- | --- | --- |
| Luôn đúng hai tọa độ | `distance(double x, double y)` | Ý nghĩa và số tham số cố định |
| Luôn đúng một cặp giá trị | `combine(int a, int b)` | Không cần tạo mảng đối số |
| Nhận từ 0 đến nhiều phần tử nhỏ, cú pháp gọi tiện | `sum(int... values)` | Varargs làm API dễ dùng |
| Nhận một mảng đã có sẵn trong code xử lý dữ liệu | `process(int[] values)` hoặc `process(int... values)` và gọi bằng mảng | Truyền được mảng sẵn có, không cần gom thêm |
| Nhận tập dữ liệu có lifecycle, nhiều thao tác collection | `process(Collection<Item> items)` | Diễn đạt dữ liệu là collection, cung cấp API collection |
| Thao tác hiệu năng cao với dữ liệu nguyên thủy | `process(int[] values)` hoặc `process(int... values)` tùy cách gọi | Tránh boxing khi cần |
| Số đối số thường 1–2 nhưng đôi lúc nhiều | Overload cố định + varargs dự phòng | Tối ưu trường hợp thường gặp mà vẫn linh hoạt |
| Mỗi tham số có vai trò riêng | `connect(host, port, timeout)` | Đảm bảo ý nghĩa, kiểm tra kiểu và tránh ambiguity |

`Collection<T>` hoặc `List<T>` có ý nghĩa khi người gọi đang giữ dữ liệu dạng collection. Đừng giả định đổi từ varargs sang `List<T>` luôn ít cấp phát hơn: việc tạo `List.of(a, b, c)` ở caller cũng có thể tạo đối tượng, và collection có đặc tính khác mảng. Hãy xét toàn bộ đường truyền dữ liệu, không chỉ một chữ ký.

Khi sử dụng mảng tái sử dụng nhằm giảm allocation, hãy nhớ API có thể quan sát hoặc sửa nội dung mảng. Cần hợp đồng ownership, khả năng sửa, tính đồng thời và vòng đời rõ ràng; không nên chia sẻ một mảng mutable giữa các luồng chỉ để giảm cấp phát.

## 8. Hai trường hợp ứng dụng hay gặp

### 8.1. Ghi log nhiều lần trong một yêu cầu

Giả sử một hàm định dạng sử dụng varargs:

```java
static String render(String pattern, Object... args) {
    return String.format(java.util.Locale.ROOT, pattern, args);
}
```

Với lời gọi `render("order=%d", orderId)`, đối số `orderId` kiểu nguyên thủy được boxing để đưa vào `Object[]`; bên trong `String.format` còn thực hiện nhiều công việc khác. Nếu được gọi thường xuyên, cần đo để biết phần nào tốn chi phí.

Khi một framework logging cung cấp overload cố định và overload varargs, nên dùng API theo đúng hợp đồng của framework. Với log có thể tắt bằng mức độ, nên tránh tạo trước các đối tượng/chuỗi tốn kém khi log sẽ bị bỏ qua:

```java
// Minh họa nguyên tắc, tên API phụ thuộc thư viện logging.
//
// if (logger.isDebugEnabled()) {
//     logger.debug("result={}", expensiveDescription());
// }
```

Kiểm tra mức log giúp tránh **tính toán đối số tốn kém** khi không cần thiết. Nó không phải bằng chứng rằng varargs luôn có allocation hoặc rằng mọi framework đều bắt buộc người dùng tự kiểm tra log level; nhiều API logging hiện đại có cơ chế deferred/lazy riêng. Hãy xem đặc tả logger cụ thể.

### 8.2. Tính toán trong vòng lặp dữ liệu lớn

Giả sử mỗi bản ghi chỉ cần tổng của hai số:

```java
static int score(int base, int bonus) {
    return base + bonus;
}

static int scoreMany(int... values) {
    int sum = 0;
    for (int x : values) {
        sum += x;
    }
    return sum;
}

static int process(int[] bases, int[] bonuses) {
    int sum = 0;
    for (int i = 0; i < bases.length; i++) {
        sum += score(bases[i], bonuses[i]);
    }
    return sum;
}
```

Chữ ký `score(int, int)` mô tả rõ hợp đồng “đúng hai số”, không cần gom mảng. Nếu thay bằng `scoreMany(bases[i], bonuses[i])`, mã nguồn có thao tác gom mảng tại mỗi lần lặp. JIT có thể tối ưu mảng đó; muốn biết điều này có ảnh hưởng đến latency hoặc GC của ứng dụng không, cần đo.

Nếu nghiệp vụ thật sự yêu cầu một số lượng phần tử linh hoạt, varargs vẫn có thể là lựa chọn tốt. Không nên thay đổi semantics của API chỉ vì một ví dụ synthetic benchmark cho thấy khác biệt nhỏ.

## 9. Đo đúng trước khi quyết định tối ưu

### 9.1. Vì sao dùng `System.nanoTime()` trong vòng lặp là chưa đủ?

Microbenchmark trên JVM có thể bị sai lệch do:

- JIT chưa warm-up và tối ưu sau một số lần chạy.
- Inlining, constant folding, dead code elimination hoặc escape analysis.
- GC, thay đổi heap, hệ điều hành và tải nền.
- Mã đo không giống dữ liệu hay nhánh thực tế.
- Đối số hằng và kết quả không được tiêu thụ khiến phép tính bị tối ưu mất.

Không nên kết luận “varargs chậm gấp N lần” từ một phép đo đơn giản tự viết. **JMH (Java Microbenchmark Harness)** cung cấp cơ chế warm-up, fork và đo lường nhằm giảm các sai lệch phổ biến.

### 9.2. Mẫu benchmark có thể đặt trong một dự án JMH

Đoạn mã sau là **mẫu bài tập đo**. Nó không chạy trong bước soạn nội dung này; người học có thể đưa vào dự án đã cấu hình JMH (thư viện `org.openjdk.jmh`):

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class VarargsCostBenchmark {
    private int a = 17;
    private int b = 23;

    static int fixed(int x, int y) {
        return x + y;
    }

    static int variable(int... values) {
        int sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public int fixedCall() {
        return fixed(a, b);
    }

    @Benchmark
    public int varargsCall() {
        return variable(a, b);
    }
}
```

Dùng dữ liệu từ state và **trả kết quả cho JMH** giúp tránh một số trường hợp trình biên dịch xóa bỏ phép tính. Chạy ở nhiều lần fork và có warm-up theo hướng dẫn JMH. Có thể sử dụng profiler cấp phát, ví dụ `-prof gc`, để quan sát `gc.alloc.rate.norm` (byte cấp phát trên mỗi operation) và các chỉ số GC.

Khi diễn giải kết quả:

1. Nếu `varargsCall` có allocation gần 0, có thể JIT đã loại bỏ mảng tạm ở workload này; đó **không** là bảo đảm cho mọi call site.
2. Nếu có allocation, kiểm tra liệu phương thức có bị ngăn inline hoặc dữ liệu có escape không.
3. So sánh throughput/latency cùng chỉ số cấp phát; allocation thấp hơn không tự động đồng nghĩa nhanh hơn trong mọi trường hợp.
4. Thử với kích thước đối số khác nhau và JDK/cấu hình thực tế.
5. Trước khi đưa ra thay đổi API công khai, đo thêm **benchmark ở mức ứng dụng** để biết lợi ích có đáng kể không.

Đừng dùng benchmark giả định như bằng chứng rằng mọi JDK luôn cấp phát mảng varargs hoặc rằng mọi overload cố định luôn nhanh hơn.

## 10. Các lỗi thiết kế và hiểu lầm thường gặp

| Nhận định | Thực tế |
| --- | --- |
| “Mỗi lần gọi varargs chắc chắn tạo mảng trên heap.” | Ở variable arity có mảng về mặt ngữ nghĩa, nhưng JIT có thể tối ưu allocation. |
| “Truyền mảng sẵn có vào varargs vẫn bị đóng gói thành mảng khác.” | `sum(existingIntArray)` truyền trực tiếp mảng phù hợp; không cần thêm mảng gom đối số. |
| “Varargs tự sao chép mảng đầu vào nên an toàn khi sửa.” | Khi truyền mảng sẵn có, callee nhận tham chiếu tới mảng đó. |
| “`int...` luôn boxing từng phần tử.” | `int...` sử dụng `int[]`; boxing xảy ra trong các trường hợp như truyền `int` cho `Object...`. |
| “Đổi `int...` thành `int[]` làm JVM lập tức nhanh hơn.” | Cùng kiểu tham số mảng; ảnh hưởng phụ thuộc **cách caller truyền dữ liệu**, không riêng cách viết chữ ký. |
| “Overload cố định luôn tránh allocation dù nó tự gọi varargs.” | Nếu overload tự tạo mảng, chi phí có thể vẫn tồn tại ở runtime. |
| “Varargs không nên dùng trong code production.” | Varargs vẫn thích hợp cho các API nhận số phần tử linh hoạt và ở đường chạy không nhạy allocation. |
| “Benchmark nhanh bằng `nanoTime` là đủ.” | Cần xét warm-up, JIT, GC, dead-code elimination và dữ liệu thực tế. |
| “Cứ đổi sang `List` sẽ giảm cấp phát.” | Chi phí tạo collection và boxing có thể xuất hiện ở caller; cần đo toàn đường dữ liệu. |

### Bẫy ngôn ngữ: một giá trị `null` có thể được hiểu là mảng `null`

Với phương thức:

```java
static void printAll(String... items) {
    System.out.println(items == null ? "array is null" : items.length);
}
```

Hai cách gọi có ý nghĩa khác nhau:

```java
printAll((String[]) null); // Truyền chính mảng null.
printAll((String) null);   // Mảng một phần tử, phần tử đó là null.
```

Lời gọi `printAll(null)` có thể được hiểu ở chế độ fixed arity như truyền `String[]` `null` và thường có cảnh báo compiler về khả năng gây nhầm lẫn. Nếu muốn “một phần tử là null”, hãy ép rõ `(String) null`; nếu muốn “mảng null”, hãy ép `(String[]) null`. Việc nhập nhằng này là thêm một lý do để cân nhắc chữ ký cố định khi tập tham số có ý nghĩa nghiệp vụ rõ ràng.

## 11. Hướng dẫn quyết định theo tình huống

Khi review một chữ ký varargs, hãy lần lượt tự hỏi:

1. **Số lượng giá trị có thật sự biến đổi không?** Nếu luôn là 2 hoặc 3 phần tử với vai trò rõ ràng, dùng chữ ký cố định.
2. **Caller đã có mảng hoặc collection chưa?** Nếu có, cân nhắc truyền trực tiếp dạng dữ liệu đó để không phải tạo đối tượng chỉ nhằm gọi hàm.
3. **Phương thức có nằm ở hot path không?** Nếu không, ưu tiên sự rõ ràng của API. Nếu có, benchmark allocation và latency.
4. **Đối số có kiểu nguyên thủy không?** Tránh chuyển sang `Object...` khi không cần vì boxing và kiểm tra kiểu có thể tăng chi phí.
5. **Có cần giữ lại/sửa mảng không?** Hãy định nghĩa ownership và copy khi cần, tránh hiệu ứng ngoài ý muốn.
6. **Có thể kết hợp overload cố định và varargs không?** Chỉ làm nếu trường hợp thường gặp có ích thực tế và không gây ambiguity.
7. **Chi phí tạo mảng đã được JIT loại bỏ chưa?** Dùng dữ liệu đo thay cho suy đoán.
8. **API có dễ sử dụng và khó dùng sai không?** Đừng đánh đổi sự rõ nghĩa để tiết kiệm chi phí chưa thấy rõ.

Quy tắc thực dụng: **chọn chữ ký cố định khi số lượng và vai trò đối số cố định; chọn varargs khi số lượng phần tử linh hoạt là bản chất API; chỉ tối ưu allocation sau khi xác định hot path và đo được lợi ích**.

## 12. Bài tập tự đánh giá

Xét chương trình:

```java
public final class VarargsReview {
    static int add(int a, int b) {
        return a + b;
    }

    static int sum(int... values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    public static void main(String[] args) {
        int[] data = {2, 3, 4};

        System.out.println(add(2, 3)); // A
        System.out.println(sum(2, 3)); // B
        System.out.println(sum(data)); // C
        System.out.println(sum());     // D
    }
}
```

Hãy trả lời:

1. A, B, C và D in ra giá trị nào?
2. Lời gọi nào cần gom các đối số rời rạc thành một mảng theo ngữ nghĩa varargs?
3. Nếu `sum` sửa `values[0]` khi mảng không rỗng, lời gọi nào có thể sửa `data` ở `main`?
4. Nếu hàng triệu bản ghi đều cần cộng đúng hai số, chữ ký nào mô tả đúng hơn? Có thể kết luận chắc chắn chữ ký đó chạy nhanh hơn bao nhiêu không?
5. Khi gọi `sum(1, 2, 3)`, có xảy ra boxing không?
6. Vì sao `sum(int...)` và `sum(int[])` không thể cùng tồn tại như hai overload trong một lớp?
7. Nếu viết overload cố định nhưng bên trong gọi `sum(new int[]{a, b})`, có bảo đảm hết allocation không?

**Đáp án tham khảo:**

1. A = `5`, B = `5`, C = `9`, D = `0`.
2. B và D có mảng gom đối số theo ngữ nghĩa variable arity; C truyền sẵn mảng, A là chữ ký cố định. Với D là mảng rỗng, vẫn không được khẳng định bắt buộc có allocation thực tế sau JIT.
3. C: `data` được truyền trực tiếp vào `sum`.
4. `add(int, int)` rõ nghĩa và không cần bước gom mảng; chênh lệch thời gian chạy phải đo trên hệ thống thực tế.
5. Không: `int...` là `int[]`; boxing xảy ra khi sử dụng kiểu tham chiếu tương ứng, ví dụ `Object...`.
6. Vì `int...` là tham số mảng `int[]` ở chữ ký phương thức; khai báo trùng chữ ký.
7. Không. Mảng vẫn được tạo tường minh ở mã nguồn; JIT có thể loại bỏ trong một số trường hợp nhưng không bảo đảm.

## 13. Tài liệu tham khảo

- [Java Language Specification `8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): cú pháp và bản chất tham số variable arity.
- [Java Language Specification `15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2): phân giải overload, các giai đoạn fixed arity và variable arity.
- [Java Language Specification `15.12.4.2 — Evaluate Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.2): việc tạo mảng cho lời gọi variable arity theo ngữ nghĩa Java.
- [OpenJDK JMH](https://github.com/openjdk/jmh): bộ công cụ chuẩn để xây dựng microbenchmark Java, hướng dẫn warm-up, fork và profiler.
- [Java SE 25 API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of()): minh họa API có overload số tham số cố định và overload nhận số phần tử biến đổi.

**Ghi nhớ:** Chi phí quan trọng nhất cần nhận diện là **mảng gom đối số tạm thời tại lời gọi varargs với các phần tử rời rạc**; nó có thể đi cùng boxing trong một số chữ ký tham chiếu. Truyền sẵn mảng không cần thêm bước gom. JIT có thể loại bỏ allocation nhưng đây là tối ưu triển khai, không phải hợp đồng của Java. Chọn chữ ký cố định khi bài toán có số tham số ổn định và ý nghĩa cụ thể, và dùng benchmark để xác định chi phí còn tồn tại trên hệ thống thực tế.
