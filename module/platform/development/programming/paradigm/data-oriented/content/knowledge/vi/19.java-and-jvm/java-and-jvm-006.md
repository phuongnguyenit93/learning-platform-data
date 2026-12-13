# Đóng hộp, mở hộp và tác động đến cấp phát

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **kiểu nguyên thủy (primitive)** và **kiểu bao (wrapper)** trong Java, đặc biệt là **int** và **Integer**.
- Chỉ ra các điểm xảy ra **boxing**, **unboxing** và chuyển đổi ngầm trong phép gán, phép toán, collection, generic, stream và lambda.
- Nhận biết những lỗi tính đúng đắn thường gặp: **NullPointerException** khi unbox, so sánh **==** nhầm danh tính và tràn số.
- Phân biệt **thao tác boxing về mặt ngôn ngữ** với **số đối tượng thật được cấp phát trên heap**; hiểu cache của wrapper và tối ưu JIT như escape analysis.
- So sánh **int[]**, **Integer[]**, **List<Integer>** và **IntStream** theo biểu diễn dữ liệu, khả năng chứa null, chi phí lưu trữ và mẫu truy cập.
- Thiết kế dữ liệu nóng theo mảng primitive hoặc các cột SoA khi xử lý tập lớn, đồng thời giữ ID, hợp đồng và khả năng kiểm tra đúng đắn.
- Đề xuất phép đo hợp lệ về **allocation rate, GC, throughput, latency** trước khi kết luận một thay đổi giúp hiệu năng.

Bài thuộc chương **Java và JVM** của **DATA_ORIENTED_PROGRAMMING**. Module chú trọng thiết kế lấy dữ liệu làm trung tâm: biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi mô hình dữ liệu, rồi cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, batch và SIMD. Boxing/unboxing là một mắt xích quan trọng vì kiểu dữ liệu ta chọn có thể khiến một phép xử lý số đơn giản trở thành quá trình truy cập nhiều đối tượng và tham chiếu.

## 1. Primitive và wrapper: giá trị số không phải lúc nào cũng được biểu diễn như nhau

Java có các kiểu nguyên thủy như **boolean, byte, short, char, int, long, float, double**. Mỗi kiểu có lớp bao tương ứng, ví dụ **Boolean, Byte, Short, Character, Integer, Long, Float, Double**.

~~~java
int score = 85;             // Giá trị primitive.
Integer wrappedScore = 85;  // Integer là tham chiếu đến wrapper.

int next = score + 5;
int nextWrapped = wrappedScore + 5;
~~~

Hai phép cộng có thể trả cùng giá trị, nhưng dữ liệu và phép chuyển đổi khác nhau:

| Thuộc tính | **int** | **Integer** |
|---|---|---|
| Bản chất | Giá trị nguyên thủy | Tham chiếu đến đối tượng wrapper |
| Giá trị null | Không thể | Có thể |
| Lưu trong mảng | **int[]** chứa các giá trị nguyên thủy | **Integer[]** chứa các tham chiếu |
| Dùng trong generic **List<T>** | Không dùng trực tiếp **List<int>** | Dùng **List<Integer>** |
| Có phương thức đối tượng | Không | Có, ví dụ **intValue()**, **compareTo()** |
| So sánh bằng **==** giữa hai biến cùng kiểu | So sánh giá trị | So sánh danh tính tham chiếu |
| Nguy cơ cấp phát wrapper | Không cần wrapper để biểu diễn int | Có thể cần đối tượng, tùy cache và tối ưu |
| Nguy cơ unbox null | Không | Có |

Lưu ý: một biến primitive cục bộ không nhất thiết luôn nằm trên stack, và một giá trị có thể được giữ trong thanh ghi. JVM/JIT có quyền tối ưu cách lưu miễn là bảo đảm ngữ nghĩa chương trình. Vì vậy không nên học thuộc quy tắc tuyệt đối “primitive luôn ở stack, wrapper luôn ở heap” như mô hình chính xác của mọi lần thực thi.

### 1.1. Khi nào cần wrapper?

Wrapper có những vai trò hợp lệ:

- Là phần tử của **List<Integer>**, **Set<Long>** hoặc khóa/giá trị trong một **Map** dùng generic.
- Biểu diễn trạng thái **có thể thiếu** bằng null khi hợp đồng cho phép.
- Làm việc với API dùng tham chiếu, reflection, framework hoặc dữ liệu ORM.
- Dùng những tiện ích như **Integer.parseInt**, **Integer.compare** và hằng số kiểu.

Điểm quan trọng không phải loại bỏ tất cả wrapper. Mục tiêu là **đừng tạo hoặc giữ những wrapper không cần thiết trên hot path xử lý số lớn**.

## 2. Boxing và unboxing là gì?

**Boxing** là chuyển một giá trị primitive thành biểu diễn wrapper tương ứng. **Unboxing** là lấy giá trị primitive từ wrapper.

~~~java
int raw = 42;

Integer boxed = raw;    // Autoboxing.
int restored = boxed;   // Auto-unboxing.

Integer explicitBox = Integer.valueOf(raw);
int explicitValue = explicitBox.intValue();
~~~

Trong Java, **autoboxing/unboxing** thường được chèn tự động theo ngữ cảnh kiểu của phép gán hoặc biểu thức. Với **int** và **Integer**, mô hình tương đương để hiểu là:

~~~text
Integer boxed = raw;
    ~ Integer.valueOf(raw)

int restored = boxed;
    ~ boxed.intValue()
~~~

Dấu **~** ở đây chỉ quan hệ minh họa, không phải ký hiệu Java. Bytecode thực tế hoặc mã máy được JIT tạo ra có thể khác sau tối ưu.

### 2.1. Ngữ cảnh thường gây boxing

~~~java
int n = 1234;

Integer a = n;                 // Gán sang Integer.
Object b = n;                  // Boxing int rồi widening reference.
java.util.List<Integer> list = new java.util.ArrayList<>();
list.add(n);                   // List<Integer>.add yêu cầu Integer.
~~~

**List<Integer>** không thể chứa giá trị int trực tiếp theo mô hình generic của Java. Khi gọi **add(n)**, quá trình boxing được sử dụng để tạo hoặc lấy tham chiếu Integer phù hợp.

### 2.2. Ngữ cảnh thường gây unboxing

~~~java
Integer count = 10;

int next = count + 1;           // Cần int để cộng.
long widened = count;           // Unbox rồi đổi int sang long.
boolean enough = count > 5;    // Unbox để so sánh với int.
~~~

Trong ví dụ **count + 1**, Java thực hiện phép toán trên giá trị primitive. Nếu lưu kết quả trở lại biến Integer, lại xuất hiện bước boxing:

~~~java
Integer count = 10;
count++;  // Unbox -> tính toán int -> box trở lại.
~~~

Điều này **không** biến **count++** thành thao tác nguyên tử. Nếu nhiều luồng cùng thay đổi biến Integer dùng chung mà không đồng bộ, có thể xảy ra lost update hoặc data race.

### 2.3. Vòng lặp có thể unbox rất nhiều lần

~~~java
static long sumBoxed(java.util.List<Integer> values) {
    long total = 0;
    for (Integer value : values) {
        total += value;  // Unboxing tại mỗi phần tử.
    }
    return total;
}
~~~

Hàm này không nhất thiết **cấp phát một wrapper mới trong mỗi vòng**; wrapper có thể đã được tạo khi xây danh sách. Tuy nhiên, vòng lặp cần đọc tham chiếu, truy cập giá trị của từng Integer và phải có chính sách nếu phần tử null.

## 3. Bẫy tính đúng đắn: unboxing null

Một wrapper có thể chứa tham chiếu null, nhưng primitive thì không.

~~~java
Integer score = null;
int raw = score;  // Ném NullPointerException.
~~~

Đây không phải lỗi lúc biên dịch. Java cho phép chuyển đổi unboxing ở chỗ cần primitive; lỗi xuất hiện khi thực thi nếu tham chiếu là null.

### 3.1. Một tình huống rất dễ bỏ sót

~~~java
java.util.Map<String, Integer> scores =
    new java.util.HashMap<>();

int current = scores.get("student-99");
~~~

Nếu map chưa có khóa, **get** thường trả null. Phép gán vào int khiến null bị unbox và ném **NullPointerException**.

Một cách xử lý khi hợp đồng quy định khóa không có nghĩa là 0:

~~~java
int current = scores.getOrDefault("student-99", 0);
~~~

Nhưng **getOrDefault** chỉ là giải pháp khi **0 thực sự là giá trị mặc định hợp lệ**. Nếu map có thể chứa khóa ánh xạ đến null, **getOrDefault** không tự thay null đó bằng 0; việc unbox vẫn có thể lỗi.

Nếu cần phân biệt **không có bản ghi** với **giá trị bằng 0**, phải dùng hợp đồng khác:

~~~java
Integer maybe = scores.get("student-99");
if (maybe == null) {
    // Xử lý trường hợp thiếu bản ghi.
} else {
    int score = maybe.intValue();
    // Xử lý score.
}
~~~

Trong một map cho phép null value, **get() == null** có thể là “khóa không tồn tại” hoặc “khóa tồn tại với value null”. Khi cần phân biệt chính xác, kiểm tra **containsKey** hoặc thay đổi chính sách dữ liệu.

### 3.2. Unboxing có thể ẩn trong if và toán tử điều kiện

~~~java
Integer maybeLimit = null;

// if (maybeLimit > 0) { ... }  // NPE nếu chạy.

if (maybeLimit != null && maybeLimit > 0) {
    System.out.println("Có giới hạn dương");
}
~~~

Toán tử **&&** đánh giá từ trái sang phải và ngắn mạch: khi **maybeLimit != null** là false, vế sau không được đánh giá.

Khi trộn wrapper với primitive trong biểu thức **?:**, Java cũng có thể yêu cầu unboxing do quy tắc suy ra kiểu. Vì vậy cần đọc kỹ kiểu của cả hai nhánh thay vì cho rằng “một nhánh là Integer nên sẽ an toàn với null”.

### 3.3. Không dùng try/catch làm hợp đồng dữ liệu thiếu

Có thể bắt NullPointerException, nhưng đối với dữ liệu nghiệp vụ, điều đó thường che giấu trạng thái thiếu cần được biểu diễn rõ. Tốt hơn là:

1. Quy định null có nghĩa gì.
2. Xác thực tại ranh giới nhận dữ liệu.
3. Chuyển sang biểu diễn nội bộ phù hợp.
4. Để những vòng lặp nóng làm việc với dữ liệu đã thỏa bất biến.

## 4. Bẫy thứ hai: == so sánh tham chiếu của Integer

Khi so sánh hai giá trị int bằng **==**, Java so sánh giá trị số. Khi cả hai toán hạng là tham chiếu Integer, **==** so sánh xem chúng có phải cùng đối tượng hay không.

~~~java
int x = 1_000;
int y = 1_000;
System.out.println(x == y);  // true.

Integer a = Integer.valueOf(1_000);
Integer b = Integer.valueOf(1_000);
// a == b kiểm tra tham chiếu, không phải cách so sánh giá trị.
System.out.println(a.equals(b));  // true.
~~~

Không nên xây logic phụ thuộc kết quả **a == b** cho hai wrapper được tạo/lấy ở các chỗ khác nhau.

### 4.1. Vì sao thử với số nhỏ có thể gây hiểu nhầm?

**Integer.valueOf** sử dụng cache cho một khoảng giá trị nhỏ, trong JDK 17 bảo đảm ít nhất **-128 đến 127**. Vì vậy hai lần boxing cùng một số nhỏ có thể trả cùng tham chiếu:

~~~java
Integer a = Integer.valueOf(42);
Integer b = Integer.valueOf(42);

System.out.println(a == b);      // true trong tình huống này.
System.out.println(a.equals(b));  // true.
~~~

Ngoài khoảng cache được bảo đảm, chính sách có thể khác theo JVM/cấu hình. **Không dùng == để so giá trị wrapper ngay cả khi một phép thử nhỏ cho true**.

### 4.2. So sánh đúng theo hợp đồng

Nếu chắc chắn không null:

~~~java
boolean equalValues = a.intValue() == b.intValue();
~~~

Nếu có thể null và null-null được coi là bằng nhau:

~~~java
boolean equalNullable = java.util.Objects.equals(a, b);
~~~

Nếu cần thứ tự số học:

~~~java
int order = Integer.compare(a.intValue(), b.intValue());
~~~

Chọn phép so sánh dựa trên **ngữ nghĩa null**, không chỉ chọn cú pháp ngắn nhất.

### 4.3. Wrapper là đối tượng có ngữ nghĩa giá trị

Trong các JDK hiện đại, wrapper như Integer được xem là những lớp mang giá trị (value-based classes). Không nên dùng **danh tính đối tượng** hoặc khóa đồng bộ trên wrapper làm phần cốt lõi của mô hình nghiệp vụ.

Ví dụ **synchronized(integerValue)** không phải cách khóa tài nguyên theo ID số: cùng giá trị có thể có hoặc không có cùng đối tượng wrapper trong những hoàn cảnh khác nhau. Hãy dùng đối tượng khóa chuyên biệt hoặc cơ chế đồng bộ đúng phạm vi.

## 5. Boxing có đồng nghĩa mỗi lần đều cấp phát đối tượng mới?

**Không.** Đây là điểm quan trọng nhất khi đánh giá hiệu năng.

Một biểu thức boxing có thể được thực thi bằng:

1. **Lấy lại wrapper đã được cache** cho giá trị nằm trong phạm vi được hỗ trợ.
2. **Tạo wrapper mới** khi cần một đối tượng chưa có.
3. Được **JIT tối ưu** để giảm hoặc loại bỏ cấp phát nếu đối tượng không cần tồn tại hữu hình theo ngữ nghĩa quan sát.

Không thể xác định chính xác số đối tượng được cấp phát chỉ bằng cách đếm các chỗ viết **Integer.valueOf** hoặc autoboxing trong mã nguồn.

### 5.1. Cache của Integer

~~~java
Integer small1 = Integer.valueOf(12);
Integer small2 = Integer.valueOf(12);

Integer large1 = Integer.valueOf(123_456);
Integer large2 = Integer.valueOf(123_456);
~~~

Với **12**, cache của Integer trong JDK 17 được áp dụng. Với **123_456**, đừng dựa vào bất kỳ bảo đảm chung nào về việc tái sử dụng cùng một wrapper.

Ở một số JVM, phạm vi cache có thể được cấu hình mở rộng. Điều đó không thay đổi quy tắc thiết kế: **wrapper dùng để mang giá trị, không phải làm một nguồn danh tính đáng tin cậy**.

### 5.2. Escape analysis

JVM có thể dùng **escape analysis** để suy luận một đối tượng có thoát khỏi phạm vi phân tích hay không. Khi phù hợp, trình biên dịch JIT có thể:

- Loại bỏ cấp phát đối tượng không cần tồn tại.
- Thay đối tượng bằng các giá trị trường riêng (**scalar replacement**).
- Tối ưu các phép boxing/unboxing trung gian.

Ví dụ:

~~~java
static int increment(int value) {
    Integer box = Integer.valueOf(value);
    return box.intValue() + 1;
}
~~~

Về ngữ nghĩa có boxing và unboxing. Nhưng một JIT tối ưu có thể thấy wrapper không cần thoát ra ngoài rồi giữ phép toán dưới dạng primitive.

**Không được coi tối ưu này là bảo đảm của Java Language Specification.** Nó phụ thuộc JVM, độ nóng của phương thức, cách code được gọi và những điều kiện tối ưu cụ thể. Có thể có trường hợp JIT không tối ưu được.

### 5.3. Khi wrapper phải được giữ trong dữ liệu sống lâu

~~~java
java.util.List<Integer> values = new java.util.ArrayList<>();
for (int i = 1_000; i < 11_000; i++) {
    values.add(i);
}
~~~

Danh sách giữ các tham chiếu Integer để người dùng có thể đọc về sau. Những giá trị ngoài vùng cache được bảo đảm thường làm phát sinh wrapper có vòng đời vượt quá phép toán cục bộ.

Trong tình huống này, khó kỳ vọng mọi wrapper đều bị loại bỏ như một biến tạm không escape. Bộ nhớ giữ lâu và công việc GC có thể đáng kể nếu danh sách rất lớn, dù mức cụ thể vẫn phụ thuộc runtime, cache và cách xây dựng dữ liệu.

### 5.4. Cấp phát nhanh không có nghĩa miễn phí

Nhiều JVM có cơ chế cấp phát đối tượng nhỏ rất nhanh, chẳng hạn vùng cấp phát theo luồng. Nhưng khi nhiều wrapper thật được tạo và sống đủ lâu, vẫn có chi phí:

- Dung lượng của từng đối tượng và thông tin quản lý đối tượng.
- Tham chiếu từ collection tới wrapper.
- Tải dữ liệu từ nhiều vị trí bộ nhớ.
- Theo dõi đối tượng còn sống và công việc của garbage collector.
- Giữ một working set lớn hơn trong cache.

Mặt khác, một ít boxing ở đường xử lý lạnh thường không đáng đổi lấy API khó hiểu. Mục tiêu là **giảm chi phí thật sự nổi bật**, không phải cấm tuyệt đối mọi đối tượng.

## 6. So sánh biểu diễn: int[], Integer[] và List<Integer>

### 6.1. Mảng primitive

~~~java
int[] scores = {70, 85, 90, 100};
~~~

Mảng **int[]** chứa các giá trị int liên tiếp trong vùng dữ liệu mảng. Mỗi int có kích thước logic **32 bit = 4 byte**. Bản thân mảng vẫn là một đối tượng Java, có header và alignment; “không có wrapper trên mỗi phần tử” **không** nghĩa “mảng không cấp phát”.

~~~text
int[]:

  array header | 70 | 85 | 90 | 100 |
                 4B   4B   4B    4B
~~~

Khi vòng lặp chỉ tính tổng, chương trình có thể duyệt dữ liệu số mà không cần lần theo tham chiếu tới mỗi giá trị.

### 6.2. Mảng wrapper

~~~java
Integer[] scores = {70, 85, 90, 100};
~~~

Mảng **Integer[]** chứa các **tham chiếu**, không phải các trường int được nhúng trực tiếp ở mỗi ô.

~~~text
Integer[]:

  array header | ref0 | ref1 | ref2 | ref3 |
                  |      |      |      |
                  v      v      v      v
                [70]   [85]   [90]   [100]
                Integer objects (có thể được cache/tái sử dụng)
~~~

Sơ đồ chỉ thể hiện mô hình tham chiếu. Không được suy rằng mỗi ref luôn trỏ đến đối tượng riêng: một vài ref có thể trỏ đến cùng wrapper cache hoặc cùng đối tượng được giữ lại.

### 6.3. List<Integer>

~~~java
java.util.List<Integer> scores = new java.util.ArrayList<>();
scores.add(70);
scores.add(85);
scores.add(90);
scores.add(100);
~~~

**ArrayList<Integer>** thường quản lý một mảng tham chiếu có **size/capacity**. Khi thêm giá trị int, giá trị được boxing để phù hợp với kiểu tham chiếu Integer.

Điểm mạnh của List: API collection tiện dụng, có thể thêm/xóa, tích hợp generic và các thư viện. Điểm yếu có thể là thêm độ gián tiếp và không tận dụng được những phép quét mảng số thuần primitive như một int[].

### 6.4. So sánh ở cấp hợp đồng

| Phương án | Dữ liệu phần tử | Có thể có null? | Thêm/xóa giữa tập | Quét số lớn |
|---|---|---|---|---|
| **int[]** | Giá trị int liên tiếp | Không | Thường phải tạo mảng mới hoặc tự quản lý capacity | Thường là lựa chọn tốt để thử |
| **Integer[]** | Tham chiếu đến Integer | Có | Mảng có độ dài cố định | Thêm indirection/unboxing |
| **ArrayList<Integer>** | Mảng tham chiếu, wrapper bên ngoài | Có | API động thuận tiện | Có thể tốn bộ nhớ và truy cập rời rạc |
| **IntStream** | Pipeline chuyên cho int | Không có null-element int | Không phải collection lưu trữ | Có thể tránh boxing theo phần tử trong pipeline |
| **List<ScoreRecord>** với **record ScoreRecord(int value)** | Tham chiếu đến bản ghi chứa int | List có thể chứa null record | API miền dữ liệu rõ | Vẫn cần truy cập các đối tượng record |

Một **record** dùng trường int giúp tránh wrapper **cho trường đó**, nhưng danh sách record vẫn lưu tham chiếu tới các record. Record không tự biến một object graph thành mảng SoA liên tục.

## 7. Ước lượng bộ nhớ minh họa cho một triệu giá trị

Giả sử cần lưu **N = 1.000.000** điểm số nguyên, phần lớn có giá trị khác nhau và nằm ngoài vùng cache Integer nhỏ.

Với **int[]**:

\[
\text{payload số nguyên}\approx N\times 4
=4.000.000\text{ byte}\approx 4\text{ MB}.
\]

Vẫn còn header, alignment và metadata của mảng; phép tính trên chỉ tính phần payload.

Với một collection tham chiếu đến wrapper, mô hình bộ nhớ có thêm:

\[
\text{references}
+\text{Integer objects}
+\text{container overhead}.
\]

Ví dụ minh họa, **nếu** mỗi slot tham chiếu chiếm khoảng 4–8 byte tùy JVM/configuration và mỗi wrapper sống lâu chiếm thêm một vùng vài chục byte sau header/alignment, tổng bộ nhớ có thể lớn hơn nhiều so với mảng primitive.

**Không dùng các con số này như phép đo thực tế.** Dung lượng object phụ thuộc:

- Kiến trúc JVM 32/64 bit và chính sách compressed references.
- Object header, class pointer và alignment.
- Dung lượng dự trữ chưa dùng của ArrayList.
- Cache wrapper, giá trị lặp lại và chia sẻ tham chiếu.
- JVM, GC và tối ưu đường tạo dữ liệu.

Muốn xác định footprint thật, hãy đo trên **JDK, CPU, cấu hình JVM và tập dữ liệu mục tiêu**. Công cụ đo object layout (ví dụ JOL) có thể hỗ trợ quan sát kích thước đối tượng; profiler hoặc Java Flight Recorder giúp xem allocation và GC. Bài không mặc định một cấu hình JVM cho mọi máy.

### 7.1. Chi phí cache và truy cập

~~~text
int[]:
  đọc tuần tự -> nhiều int trong các cache line kế cận

List<Integer>:
  đọc ref -> tìm Integer -> đọc giá trị
                  |
                  +-> Integer có thể nằm ở vị trí heap khác
~~~

Khi xử lý lượng dữ liệu rất lớn, **pointer chasing** và byte metadata có thể làm tăng cache miss và lượng dữ liệu phải tải, bên cạnh chi phí cấp phát.

Điều này không có nghĩa List<Integer> luôn chậm. Với danh sách nhỏ nằm trong cache hoặc thao tác ít, khác biệt có thể không đáng kể. Nếu nghiệp vụ cần null và API generic, List<Integer> có thể là biểu diễn tự nhiên hơn.

## 8. Ví dụ Java 17 hoàn chỉnh: cùng kết quả, hai biểu diễn

Ví dụ sau minh họa vòng quét **int[]** và **List<Integer>** trên cùng dữ liệu. Nó **kiểm tra tính đúng đắn**, không tự được coi là benchmark.

Tệp **BoxingVsPrimitiveDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class BoxingVsPrimitiveDemo {
    static long sumPrimitive(int[] values) {
        long sum = 0L;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    static long sumBoxed(List<Integer> values) {
        long sum = 0L;
        for (Integer value : values) {
            if (value == null) {
                throw new IllegalArgumentException("Không chấp nhận null");
            }
            sum += value.intValue();
        }
        return sum;
    }

    static int[] increasePrimitive(int[] source, int delta) {
        int[] result = source.clone();
        for (int i = 0; i < result.length; i++) {
            result[i] = Math.addExact(result[i], delta);
        }
        return result;
    }

    public static void main(String[] args) {
        int n = 10_000;
        int[] values = new int[n];
        List<Integer> boxed = new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            int number = 1_000 + i;
            values[i] = number;
            boxed.add(number);  // Boxing để đưa vào List<Integer>.
        }

        long a = sumPrimitive(values);
        long b = sumBoxed(boxed);
        if (a != b) {
            throw new AssertionError("Tổng không khớp");
        }

        int[] increased = increasePrimitive(values, 5);
        if (values[0] != 1_000 || increased[0] != 1_005) {
            throw new AssertionError("Đã thay đổi dữ liệu nguồn");
        }

        long streamTotal = Arrays.stream(values)
            .asLongStream()
            .sum();
        if (a != streamTotal) {
            throw new AssertionError("Tổng stream không khớp");
        }

        System.out.println("Số phần tử = " + n);
        System.out.println("Tổng = " + a);
        System.out.println("Kiểm tra đúng đắn: PASS");
    }
}
~~~

Biên dịch/chạy trong môi trường JDK 17 thông thường:

~~~text
javac BoxingVsPrimitiveDemo.java
java BoxingVsPrimitiveDemo
~~~

Không cần module incubator hoặc cờ JVM đặc biệt cho ví dụ này.

### 8.1. Điểm cần đọc kỹ trong ví dụ

**boxed.add(number)** yêu cầu boxing để đưa int vào API generic. Với các giá trị lớn và khác nhau trong ví dụ, wrapper có thể trở thành một phần đáng kể của cấu trúc dữ liệu sống lâu.

**sumBoxed** kiểm tra null rồi gọi **intValue()**. Đó là hợp đồng đầu vào rõ ràng: trong collection không được có phần tử null.

**long sum** cho phép tính tổng lớn hơn phạm vi int. Dùng **int sum** để cộng nhiều giá trị có thể tràn số và làm cả hai phiên bản “đúng như nhau” theo một kết quả sai so với nghiệp vụ.

**increasePrimitive** sao chép nguồn để bảo đảm không sửa đầu vào; đây là chi phí cấp phát có chủ ý nhằm giữ hợp đồng. Nếu xử lý dữ liệu lớn trong buffer được sở hữu riêng, cập nhật tại chỗ có thể hợp lý hơn.

**Arrays.stream(values).asLongStream().sum()** dùng pipeline nguyên thủy **IntStream → LongStream**, không yêu cầu boxing từng int vào Integer. Tuy nhiên Stream vẫn có overhead pipeline; cần đo so với vòng for.

### 8.2. Tại sao không đo bằng System.nanoTime một lần?

Một lần chạy có thể chịu ảnh hưởng của khởi động JVM, JIT, bộ nhớ cache và GC. Thậm chí JIT có thể loại bỏ việc tính nếu kết quả không được sử dụng.

Mã trên chỉ chứng minh hai cách biểu diễn cho cùng kết quả trên tập mẫu. Để kết luận về hiệu năng cần benchmark có warmup, lặp lại và kiểm soát đầu vào, ví dụ với **JMH**.

## 9. Boxing trong Stream, lambda và functional interface

Java cung cấp các API stream chuyên biệt cho primitive:

- **IntStream** thay cho **Stream<Integer>** nếu các phần tử logic là int.
- **LongStream** thay cho **Stream<Long>** khi phù hợp.
- **DoubleStream** thay cho **Stream<Double>** khi phù hợp.

### 9.1. Dòng xử lý có boxing

~~~java
List<Integer> results =
    java.util.stream.IntStream.range(0, 1_000)
        .boxed() // Biến int stream thành Stream<Integer>.
        .toList();
~~~

**boxed()** chuyển primitive stream sang stream wrapper. Phương thức **toList()** có trong JDK 17; danh sách kết quả giữ các tham chiếu Integer, dù JVM có thể tận dụng cache hoặc tối ưu một số giá trị.

Không nên dùng **boxed()** trên hot path chỉ vì muốn gọi một toán tử mà primitive stream đã hỗ trợ.

### 9.2. Dòng xử lý primitive

~~~java
long total =
    java.util.stream.IntStream.range(0, 1_000_000)
        .filter(value -> (value & 1) == 0)
        .asLongStream()
        .sum();
~~~

Pipeline làm việc với giá trị primitive trong các stage chuyên biệt; nó không có yêu cầu giữ **một Integer wrapper cho mỗi phần tử** của dòng xử lý.

**Lưu ý:** biểu thức vẫn tạo/điều phối pipeline, lambda và các cấu trúc runtime theo cách JVM triển khai. “Không boxing trên từng giá trị” không đồng nghĩa “không có cấp phát nào”.

### 9.3. Primitive functional interfaces

So sánh:

~~~java
java.util.function.Function<Integer, Integer> boxedDouble =
    value -> value * 2;

java.util.function.IntUnaryOperator primitiveDouble =
    value -> value * 2;

int result = primitiveDouble.applyAsInt(21);
~~~

**Function<Integer,Integer>** nhận/trả wrapper theo chữ ký generic; có thể xảy ra boxing/unboxing ở ranh giới gọi.

**IntUnaryOperator** nhận và trả **int** trực tiếp. Với bộ xử lý số lặp lại nhiều lần, dùng functional interface chuyên biệt có thể giảm boxing trung gian.

Các giao diện khác gồm **IntPredicate**, **IntConsumer**, **IntSupplier**, **ToIntFunction<T>**. Chọn giao diện phù hợp loại dữ liệu và hợp đồng.

### 9.4. Stream không tự động nhanh hơn vòng lặp

Stream có thể làm logic lọc/ánh xạ/tổng hợp dễ đọc; primitive stream giúp tránh wrapper per-element. Nhưng độ nhanh còn phụ thuộc JIT, độ phức tạp pipeline, kích thước tập, chi phí lambda và dữ liệu nguồn.

**IntStream.parallel()** cũng không mặc định nhanh hơn: nó có overhead chia tác vụ, đồng bộ, merge và các ràng buộc thứ tự. Chỉ song song hóa khi đủ việc độc lập và đo trên workload thực.

## 10. Generics và collection: vì sao không viết List<int>?

Java generic như **List<T>** không cho phép dùng kiểu nguyên thủy trực tiếp làm type argument. Vì vậy:

~~~java
// List<int> scores;   // Không hợp lệ trong Java 17.
List<Integer> scores;  // Hợp lệ.
~~~

Với API cần thao tác động trên collection, **List<Integer>** là lựa chọn thông dụng. Nhưng nếu bài toán là quét hàng triệu giá trị số trong một vòng lặp nóng, có thể cân nhắc:

- **int[]** với size/capacity quản lý ở một lớp sở hữu.
- **IntStream** cho phép xử lý tuần tự kiểu primitive.
- Một thư viện collection chuyên cho primitive nếu dự án đã chấp nhận phụ thuộc đó.
- Mảng SoA hoặc chunk có các cột primitive.

Không có quy tắc bắt buộc phải thay mọi List<Integer> bằng int[]. Nếu số phần tử nhỏ, API đòi hỏi list và tính linh hoạt quan trọng hơn vài byte, sử dụng wrapper hoàn toàn hợp lý.

### 10.1. Map<Integer, Integer> có thể boxing ở cả khóa và giá trị

~~~java
java.util.Map<Integer, Integer> counters =
    new java.util.HashMap<>();

int key = 10_000;
counters.put(key, 1);   // Boxing key và value cho API Map.
~~~

Không chỉ tham chiếu tới wrapper, **HashMap** còn có node/bucket và cấu trúc băm riêng. Với hàng triệu khóa số, chi phí có thể cao hơn một bảng mảng được đánh chỉ số trực tiếp.

Nhưng một mảng trực tiếp theo ID chỉ hợp lý khi ID có **dải đủ nhỏ và đặc**, hoặc có ánh xạ ID → chỉ số gọn. Nếu ID rất thưa hoặc ngẫu nhiên, cấp một mảng từ 0 đến max ID có thể lãng phí bộ nhớ hơn map.

### 10.2. Không tối ưu bằng cách làm mất nghĩa của ID

Giả sử các student ID là chuỗi bất kỳ. Chuyển từ **Map<String,Integer>** sang **int[]** không tự giải quyết cách tìm phần tử theo ID.

Một thiết kế trung gian:

~~~text
ID của học viên -> indexByStudentId
                            |
                            v
                     scores[index]
~~~

Một số thao tác tra cứu vẫn cần Map, nhưng vòng quét tính tổng hoặc cập nhật theo batch có thể làm việc trực tiếp trên **int[]**.

Đây là tư duy DOP: **chỉ mục phục vụ tra cứu**, còn **cột primitive phục vụ xử lý nóng**. Cần giữ chỉ mục và cột đồng bộ, không tạo hai nguồn sự thật có thể sửa độc lập.

## 11. Một ví dụ DOP: dữ liệu học viên theo cột

Giả sử mỗi học viên có ID, tên hiển thị, điểm số và trạng thái đang học. Hệ thống cần thường xuyên tính tổng điểm của hàng trăm nghìn học viên, nhưng chỉ đôi khi hiển thị hồ sơ đầy đủ.

### 11.1. Mô hình hướng bản ghi

~~~java
record StudentRecord(
    String studentId,
    String displayName,
    Integer score,
    boolean active
) {}

List<StudentRecord> students = ...;
~~~

Mô hình này có lợi cho API hiển thị một học viên. Nhưng trong vòng quét score, chương trình phải lần qua tham chiếu record và có thể unbox **Integer score**, đồng thời phải quyết định null có hợp lệ không.

Nếu điểm là bắt buộc và luôn có giá trị, có thể dùng **int** thay cho Integer trong record:

~~~java
record StudentRecord(
    String studentId,
    String displayName,
    int score,
    boolean active
) {}
~~~

Tuy vậy, danh sách **StudentRecord** vẫn là một danh sách tham chiếu đến đối tượng record. Đổi một trường thành primitive giảm một nguồn boxing nhưng chưa tạo SoA.

### 11.2. Mô hình cột cho hot path

~~~text
studentIds[]      [id0 id1 id2 ...]      (dữ liệu định danh)
scores[]          [s0  s1  s2  ...]      (int[])
activeFlags[]     [a0  a1  a2  ...]      (boolean[])
displayNames[]    [n0  n1  n2  ...]      (dữ liệu lạnh)
indexByStudentId  {id -> index}          (chỉ mục dẫn xuất)
~~~

Vòng quét tính tổng điểm chỉ cần **scores[]** và **activeFlags[]**, không cần chạm tới tên hiển thị hoặc Integer wrapper cho từng điểm.

### 11.3. Ví dụ lớp sở hữu dữ liệu

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record StudentInput(String id, String name, int score, boolean active) {}

final class StudentScoreColumns {
    private final String[] ids;
    private final String[] names;
    private final int[] scores;
    private final boolean[] active;
    private final Map<String, Integer> indexById;

    StudentScoreColumns(List<StudentInput> source) {
        Objects.requireNonNull(source, "source");
        int n = source.size();
        ids = new String[n];
        names = new String[n];
        scores = new int[n];
        active = new boolean[n];
        indexById = new HashMap<>();

        for (int i = 0; i < n; i++) {
            StudentInput s = Objects.requireNonNull(
                source.get(i), "student"
            );
            String id = Objects.requireNonNull(s.id(), "id");
            if (indexById.putIfAbsent(id, i) != null) {
                throw new IllegalArgumentException("Trùng student ID");
            }
            ids[i] = id;
            names[i] = s.name();
            scores[i] = s.score();
            active[i] = s.active();
        }
    }

    long totalActiveScores() {
        long result = 0L;
        for (int i = 0; i < scores.length; i++) {
            if (active[i]) {
                result += scores[i];
            }
        }
        return result;
    }

    int scoreOf(String studentId) {
        Integer index = indexById.get(studentId);
        if (index == null) {
            throw new IllegalArgumentException("Không tìm thấy học viên");
        }
        return scores[index.intValue()];
    }

    void addPoints(String studentId, int delta) {
        Integer index = indexById.get(studentId);
        if (index == null) {
            throw new IllegalArgumentException("Không tìm thấy học viên");
        }
        int i = index.intValue();
        scores[i] = Math.addExact(scores[i], delta);
    }
}
~~~

Trong ví dụ:

- **int[] scores** giữ dữ liệu số nóng, không cần Integer wrapper cho mỗi điểm.
- **indexById** dùng Integer để biểu diễn **chỉ số** trong Map generic; đây là điểm boxing có mục đích, không phải lúc nào cũng đáng loại bỏ.
- **totalActiveScores** quét các cột primitive liên tiếp; việc tra cứu Map không nằm trong vòng quét.
- **addPoints** cập nhật score có kiểm soát và dùng **Math.addExact** để phát hiện tràn số nguyên.
- Nếu thiếu ID, API ném lỗi thay vì âm thầm trả 0.

**Giới hạn của ví dụ:** lớp không hỗ trợ thêm/xóa/sắp xếp học viên sau khi xây dựng, và không tự thread-safe. Việc thay đổi cấu trúc dữ liệu hoặc cho phép nhiều luồng cập nhật đồng thời phải có thiết kế ownership, đồng bộ và cập nhật chỉ mục riêng.

### 11.4. Tại sao không loại bỏ hoàn toàn mọi Integer?

Với chỉ mục theo ID chuỗi, Map<String,Integer> có thể là lựa chọn rõ ràng, dễ bảo trì. Nếu một triệu phần tử được quét mỗi frame nhưng ID chỉ được tra cứu vài lần mỗi giây, tối ưu một số thao tác Map có thể đem lại ít lợi ích hơn việc chuyển hot data sang int[].

**Tối ưu theo tần suất truy cập và lượng dữ liệu được quét**, không tối ưu theo việc nhìn thấy chữ Integer trong mã nguồn.

## 12. Khi nào cần null và khi nào không?

**Integer** thường được chọn vì có thể null, nhưng null phải mang nghĩa nghiệp vụ cụ thể:

- “Chưa có điểm.”
- “Không áp dụng.”
- “Dữ liệu chưa được đồng bộ.”
- “Người dùng đã ẩn giá trị.”

Những trạng thái ấy không nhất thiết đồng nghĩa. Nếu gom tất cả thành null, downstream khó phân biệt.

### 12.1. Không dùng 0 làm mã “thiếu” khi 0 hợp lệ

Nếu điểm 0 là một điểm hợp lệ, dùng int[] và quy ước **0 = chưa có điểm** sẽ làm mất thông tin. Có thể dùng:

~~~text
scores[]       int[]
hasScore[]     boolean[]
~~~

hoặc một **BitSet** đánh dấu phần tử có dữ liệu:

~~~java
int[] scores = new int[1000];
java.util.BitSet hasScore = new java.util.BitSet(1000);

scores[5] = 0;
hasScore.set(5);

boolean present = hasScore.get(5);  // true: có điểm bằng 0.
~~~

**BitSet** cũng là một đối tượng và có chi phí quản lý; nó không có nghĩa không cấp phát. Lợi ích là có thể mã hóa trạng thái có/không một cách tách biệt và gọn hơn danh sách wrapper trong những tập lớn.

### 12.2. OptionalInt và Optional<Integer>

Java có **OptionalInt** cho trường hợp một giá trị int có thể có hoặc không:

~~~java
java.util.OptionalInt findScore(int studentId) {
    if (studentId < 0) {
        return java.util.OptionalInt.empty();
    }
    return java.util.OptionalInt.of(85);
}
~~~

OptionalInt tránh phải biểu diễn **giá trị int bên trong** như Integer wrapper, nhưng **OptionalInt bản thân là một đối tượng** trong mô hình API. Đừng tuyên bố dùng OptionalInt là hoàn toàn không cấp phát trong mọi đường chạy.

Đối với một tập hàng triệu giá trị có thể thiếu, cặp **int[] + bitmap** có thể phù hợp để quét; đối với API trả một kết quả, **OptionalInt** có thể dễ đọc hơn.

### 12.3. Chuyển đổi ở ranh giới

Một thiết kế thường hữu ích:

~~~text
JSON / database / UI
    |
    v
DTO cho phép null khi hợp đồng có trạng thái thiếu
    |
    v
Validate & normalize
    |
    v
Hot data: primitive arrays + validity flags
    |
    v
Batch/SIMD/ECS kernels
~~~

Như vậy, mô hình ngoại vi vẫn có thể linh hoạt còn vòng xử lý nóng dùng dữ liệu đã được kiểm tra và bố trí theo mục đích tính toán.

## 13. GC và allocation pressure: điều cần quan sát

### 13.1. Vòng tạo nhiều wrapper trung gian

~~~java
static java.util.List<Integer> incrementAll(
    java.util.List<Integer> source
) {
    java.util.List<Integer> result =
        new java.util.ArrayList<>(source.size());
    for (Integer value : source) {
        if (value == null) {
            throw new IllegalArgumentException("null không hợp lệ");
        }
        result.add(value + 1);
    }
    return result;
}
~~~

Trong mỗi vòng có unboxing để cộng, rồi boxing khi đưa kết quả vào List<Integer>. Nếu kết quả giữ lâu và chứa nhiều giá trị ngoài vùng cache, có thể tăng số wrapper sống trên heap.

### 13.2. Một phiên bản dùng primitive

~~~java
static int[] incrementAll(int[] source) {
    int[] result = source.clone();
    for (int i = 0; i < result.length; i++) {
        result[i] = Math.addExact(result[i], 1);
    }
    return result;
}
~~~

Phiên bản này **vẫn cấp phát một mảng kết quả**, nhưng không cần lưu một đối tượng Integer riêng cho mỗi phần tử. Nó giúp giữ giá trị số nằm liên tiếp và làm rõ ownership: nguồn không bị sửa, người gọi sở hữu kết quả.

**So sánh cần công bằng:** hai phiên bản phải có cùng chính sách null và overflow. Ví dụ đầu dùng phép **value + 1** có thể tràn int theo ngữ nghĩa Java, còn phiên bản primitive dùng **Math.addExact** sẽ ném lỗi. Nếu cần so sánh hai kernel thật sự tương đương, hãy dùng cùng quy tắc cộng có kiểm tra hoặc cùng quy tắc cho phép tràn; không coi khác biệt hợp đồng là “đo hiệu năng”.

### 13.3. Tối ưu cấp phát không đồng nghĩa tối ưu tổng thời gian

Một chương trình có thể giảm allocation nhưng tăng thời gian tính do đổi sang cấu trúc khó truy cập. Ngược lại, một số object ngắn hạn có thể được GC xử lý hiệu quả và không phải nút thắt của hệ thống.

Các chỉ số cần xem:

- Số byte cấp phát/giây.
- Số lượng và thời gian GC pause.
- Dung lượng heap còn sống sau GC.
- Throughput của thao tác nghiệp vụ.
- p95/p99 latency.
- Cache miss, memory bandwidth và CPU profile nếu có công cụ phù hợp.

Đừng tối ưu một wrapper trong hàm chạy mỗi ngày một lần trong khi đường xử lý nóng của dịch vụ là truy vấn cơ sở dữ liệu.

## 14. Batching, SIMD và sự khác nhau với boxing

Trong Data-Oriented Programming, một hệ thống thường cần xử lý nhiều phần tử bằng cùng phép toán. Mảng primitive cung cấp một biểu diễn dễ dùng để quét liên tiếp:

~~~text
int[] scores:
  [70 85 90 100 60 75 ...]

Batch A -> scores[0..B)
Batch B -> scores[B..2B)
...
~~~

### 14.1. Batching giảm overhead khác boxing

- **Batching** gom nhiều phần tử thành một đơn vị API hoặc task, giúp khấu hao setup, request và lập lịch.
- **Giảm boxing** hạn chế việc chuyển giá trị số qua wrapper, có thể giảm indirection/cấp phát.
- **SoA** gom từng trường dữ liệu thành cột, có thể giảm byte thừa được truy cập.
- **SIMD** thực hiện cùng phép tính trên nhiều lane, nếu dữ liệu và runtime phù hợp.

Bốn khái niệm có thể phối hợp nhưng **không đồng nghĩa**. Một batch List<Integer> vẫn có thể có wrapper; một int[] vẫn có thể được xử lý từng phần tử; một vòng lặp số có thể được JIT tự vector hóa mà không cần API vector tường minh.

### 14.2. Cơ hội vector hóa

Vòng:

~~~java
for (int i = 0; i < scores.length; i++) {
    scores[i] = scores[i] + delta;
}
~~~

trên int[] có dữ liệu liên tục, một phép toán đồng nhất và ít indirection. JIT có thể tối ưu, kể cả auto-vectorization trong những điều kiện phù hợp; đây không phải bảo đảm ở mọi JDK hoặc CPU.

Trong ví dụ:

~~~java
for (Integer score : scoresList) {
    // Xử lý trên tham chiếu và unboxing của từng Integer.
}
~~~

layout của List<Integer> không trực tiếp cung cấp một vùng các int nguyên thủy liên tiếp cho vector load. Vì vậy có thể khó tận dụng SIMD hiệu quả theo cách tương đương.

### 14.3. Băng thông có thể là giới hạn

Nếu một kernel chỉ đọc/ghi nhiều triệu giá trị int nhưng thực hiện rất ít phép toán, băng thông RAM hoặc cache có thể là nút thắt. Việc giảm wrapper và sử dụng primitive array có thể giảm byte không hữu ích; tuy nhiên tăng số luồng hoặc dùng Vector API không nhất thiết tăng tốc khi memory bandwidth đã bão hòa.

**Cần đo đúng nút thắt.** Một thiết kế tối ưu cho mảng nhỏ trong cache có thể khác thiết kế tối ưu cho mảng hàng gigabyte.

## 15. ECS và layout dữ liệu số trong Java

Trong **Entity-Component-System (ECS)**:

- Entity đại diện một ID.
- Component chứa dữ liệu như Health, Position, Velocity.
- System áp dụng phép biến đổi lên các entity có tập component phù hợp.

Một hệ thống lưu:

~~~java
class Health {
    Integer currentHp;
}
~~~

cho một triệu entity có thể cần một triệu tham chiếu component, cùng các wrapper và object metadata tùy cách xây dựng. Nếu mỗi frame DamageSystem chỉ giảm một điểm HP trên rất nhiều thực thể, có thể thử mô hình:

~~~java
int[] health;
int[] entityIds;
boolean[] active;
~~~

hoặc lưu các cột đó theo **chunk/archetype**. System chỉ quét các cột nóng cần dùng. Điều này có thể giảm các lần theo con trỏ và tạo cơ hội xử lý theo lô.

### 15.1. Những bất biến phải giữ

- Phần tử thứ i của health và entityIds phải thuộc cùng thực thể.
- Khi thêm/xóa/chuyển chunk, phải cập nhật mapping entity ID sang vị trí.
- Phải xử lý trường hợp không có component Health bằng hợp đồng riêng, thay vì âm thầm dùng 0 nếu 0 là giá trị hợp lệ.
- Nếu có nhiều system ghi Health, cần thứ tự pha, vùng sở hữu hoặc cơ chế kết hợp thay đổi để tránh data race.

### 15.2. Boxing chỉ là một phần của bức tranh

Ngay cả khi đổi sang int[], một ECS vẫn có thể chậm nếu phải tra cứu từng ID bằng hash map trong mỗi vòng, liên tục di chuyển component hoặc ghi chung vào một chỉ mục.

Hiệu năng còn phụ thuộc vào **layout, thuật toán, chỉ mục, vòng đời, scheduling và số byte thực sự được truy cập**.

## 16. Khi nào không nên thay Integer bằng int?

Có những trường hợp wrapper diễn đạt đúng hợp đồng hơn:

1. **Giá trị có thể thiếu:** Integer có thể null; int cần một cờ hoặc encoding bổ sung.
2. **Tích hợp API:** framework, reflection hoặc collection generic yêu cầu reference type.
3. **Một lượng dữ liệu nhỏ:** dễ đọc và duy trì có thể quan trọng hơn hiệu năng micro.
4. **Dữ liệu không phải hot path:** ít khi được truy cập, wrapper ít ảnh hưởng.
5. **Mô hình bản ghi ngoại vi:** DTO đại diện payload có tính nullable, trước khi được kiểm tra và chuyển vào vùng xử lý nóng.

Ngược lại, những dấu hiệu đáng cân nhắc đổi sang primitive:

- Hàng trăm nghìn hoặc hàng triệu số được đọc/ghi thường xuyên.
- Allocation profile chỉ ra nhiều **Integer** hoặc wrapper khác trên đường xử lý.
- GC/heap footprint tăng vì collection wrapper sống lâu.
- Vòng lặp tính toán đang chịu nhiều cache miss/indirection.
- Mục tiêu là SoA, ECS chunk hoặc một kernel số được đo là hot.

Không nên sửa hàng loạt kiểu dữ liệu mà không biết wrapper đó có cần biểu diễn **null**, **API contract** hoặc **identity khác** hay không.

## 17. Benchmark boxing/unboxing đúng cách

### 17.1. Chọn câu hỏi trước

Có thể đặt ba câu hỏi độc lập:

1. **Bộ nhớ:** Lưu một triệu số bằng int[] hay List<Integer> tốn bao nhiêu heap sống?
2. **Cấp phát:** Xây hoặc biến đổi dữ liệu tạo bao nhiêu byte mới trên mỗi lần gọi?
3. **Tốc độ:** Đường xử lý đầu-cuối và vòng tính toán của mỗi phương án mất bao lâu?

Một phép đo chỉ tính thời gian **sum** trên danh sách đã tạo không cho biết chi phí **tạo danh sách**. Ngược lại, đo cả tạo cấu trúc trong khi thực tế tạo một lần rồi quét hàng nghìn lần có thể làm sai tỷ trọng.

### 17.2. Phác thảo JMH

**JMH (Java Microbenchmark Harness)** giúp kiểm soát warmup, fork và việc sử dụng kết quả trên JVM. Mẫu sau chỉ minh họa phương pháp; để chạy cần thêm dependency/configuration JMH phù hợp vào một dự án benchmark riêng.

~~~java
// Phác thảo benchmark: các import/annotation JMH được lược bỏ.
@State(Scope.Thread)
public class ScoreBenchmark {
    @Param({"1000", "1000000"})
    public int size;

    private int[] primitives;
    private List<Integer> boxed;

    @Setup(Level.Trial)
    public void setup() {
        primitives = new int[size];
        boxed = new ArrayList<>(size);
        for (int i = 0; i < size; ++i) {
            int v = 1_000 + i;
            primitives[i] = v;
            boxed.add(v);
        }
    }

    @Benchmark
    public long sumPrimitive() {
        return BoxingVsPrimitiveDemo.sumPrimitive(primitives);
    }

    @Benchmark
    public long sumBoxed() {
        return BoxingVsPrimitiveDemo.sumBoxed(boxed);
    }
}
~~~

Mẫu này đo **quét** trên dữ liệu đã có, không đo tạo dữ liệu. Nếu muốn đo allocation khi **xây List<Integer>**, cần benchmark riêng cho bước xây dựng; không trộn nó với hai phép quét rồi kết luận về kernel.

### 17.3. Điều kiện kiểm soát

- Dùng cùng JDK, JVM arguments, CPU và cấu hình heap.
- Chạy đủ warmup và nhiều fork/repetition.
- Dùng các kích thước tập nhỏ, trung bình và vượt cache.
- Dùng các giá trị ngoài khoảng wrapper cache khi cần đánh giá tình huống wrapper tồn tại thật.
- Đảm bảo kết quả được sử dụng để tránh dead-code elimination.
- Tách phép đo **allocation**, **GC**, **kernel time** và **end-to-end time**.
- So sánh cùng chính sách null, tràn số và dữ liệu đầu vào.
- Không giả định JIT luôn loại bỏ boxing hoặc luôn tạo wrapper mới.

### 17.4. Báo cáo kết quả

| Chỉ số | int[] | List<Integer> | Ý nghĩa |
|---|---:|---:|---|
| Heap sống sau dựng dữ liệu | Đo | Đo | Footprint lưu trữ |
| Byte cấp phát trong bước dựng | Đo | Đo | Chi phí tạo cấu trúc |
| Thời gian quét | Đo | Đo | Hot path |
| GC pause / GC count | Đo | Đo | Áp lực GC |
| Cache miss / bandwidth nếu có | Đo | Đo | Chi phí truy cập |
| Tổng thời gian ứng dụng | Đo | Đo | Quyết định triển khai |

Không tự điền số giả như thể là kết quả đo trên máy thực. Nếu int[] nhanh hơn trong microbenchmark mà ứng dụng không có hot path tương ứng, khác biệt có thể không có ý nghĩa.

## 18. Sai lầm phổ biến

### 18.1. “Mỗi phép boxing chắc chắn tạo một object mới”

Không đúng: **Integer.valueOf** có cache và JIT có thể loại bỏ đối tượng tạm ở một số đường chạy. Phải phân biệt ngữ nghĩa boxing với allocation thật.

### 18.2. “Integer luôn nằm ở stack”

Sai khi coi là quy tắc tuyệt đối; một wrapper có thể là đối tượng heap được tham chiếu từ collection. JVM/JIT có thể tối ưu nhưng không có cam kết một vị trí lưu cụ thể cho mọi biến.

### 18.3. “Integer a == Integer b so sánh giá trị”

Khi cả hai toán hạng là tham chiếu, **==** so sánh danh tính. Cache số nhỏ làm bẫy này khó phát hiện. Dùng equals/Objects.equals hoặc so primitive đã kiểm tra null.

### 18.4. “Unboxing null tự chuyển thành 0”

Không. Nó ném **NullPointerException**. Cần định nghĩa thiếu dữ liệu theo hợp đồng, không tự thay null bằng 0 nếu 0 có nghĩa nghiệp vụ.

### 18.5. “Đổi mọi Integer thành int là cách tối ưu tốt nhất”

Chưa chắc. Có thể làm mất trạng thái thiếu, phá API generic, tăng chi phí chuyển đổi hoặc không tác động tới nút thắt chính.

### 18.6. “List<Integer> là một mảng int”

Không. ArrayList<Integer> giữ tham chiếu, còn int[] chứa các phần tử int nguyên thủy. Dung lượng và tính cục bộ có thể rất khác.

### 18.7. “IntStream luôn nhanh hơn vòng for”

Không. Primitive stream tránh boxing từng giá trị nhưng vẫn có overhead pipeline và phụ thuộc JIT. Cần benchmark.

### 18.8. “Record làm wrapper biến mất”

Không. **record Student(Integer score)** vẫn chứa trường kiểu Integer. Đổi thành **record Student(int score)** tránh wrapper cho trường nhưng danh sách record vẫn giữ các tham chiếu tới record.

### 18.9. “Ít allocation hơn luôn nhanh hơn”

Không. Một mảng lớn sao chép mỗi lần có thể tốn băng thông hơn vài object tạm. Cần đo thời gian, bộ nhớ sống, GC và tính cục bộ.

### 18.10. “Mảng primitive tự giải quyết đồng thời”

Không. Nếu nhiều luồng ghi cùng ô hoặc người đọc thấy mảng đang thay đổi, vẫn có thể xảy ra data race hoặc snapshot không nhất quán. Phân vùng ghi và công bố phiên bản phải được thiết kế riêng.

## 19. Quy trình chuyển đổi một hot path

1. **Chọn đúng đoạn nóng:** profiler cho thấy allocation, GC hoặc truy cập wrapper là vấn đề đáng kể.
2. **Ghi hợp đồng dữ liệu:** null có nghĩa gì, giá trị hợp lệ, thứ tự, ID, tràn số và quyền sửa.
3. **Giữ baseline có kiểm thử:** List<Integer> hoặc DTO cũ cho cùng kết quả trên dữ liệu chuẩn.
4. **Tách ranh giới chuyển đổi:** dùng wrapper ở API ngoại vi nếu cần, chuyển sang primitive ở lõi xử lý.
5. **Chọn layout:** int[] cho dãy số, hoặc SoA/chunk khi chỉ một vài trường được truy cập thường xuyên.
6. **Đóng gói thay đổi cấu trúc:** thêm/xóa/sắp xếp dữ liệu và mapping ID phải nhất quán.
7. **Chọn chiến lược null:** không có null, validity bitmap, OptionalInt ở API, hoặc giá trị trạng thái riêng có định nghĩa.
8. **Giảm boxing trung gian:** kiểm tra collection, Stream.boxed, generic lambda và các bước map/reduce.
9. **Kiểm thử đúng đắn:** null, overflow, cùng ID, kích thước lớn, giá trị âm, thứ tự và concurrency khi liên quan.
10. **Đo toàn bộ pipeline:** chuẩn bị dữ liệu, hot kernel, cấp phát, GC, chuyển layout và công bố kết quả.
11. **So sánh độ phức tạp thiết kế:** không giữ tối ưu chỉ giúp vài microsecond nếu làm API khó hiểu và dễ lỗi.
12. **Ghi lại giả định:** JDK/JVM, dataset, đặc điểm CPU, kết quả đo và điều kiện cần benchmark lại.

Điều quan trọng của DOP không phải “mã không có Integer”. Đó là **các biểu diễn dữ liệu phù hợp với cách xử lý và có hợp đồng dễ kiểm chứng**.

## 20. Bài tập tự kiểm tra

### Bài 1. Phát hiện boxing/unboxing

~~~java
int a = 7;
Integer b = a;
int c = b + 2;
b = c;
~~~

**Câu hỏi:** Chỉ ra từng chuyển đổi boxing/unboxing.

**Gợi ý:** **b = a** boxing; **b + 2** unboxing; **b = c** boxing. Không suy ra chắc chắn số đối tượng mới từ số lần chuyển đổi.

### Bài 2. So sánh == có an toàn không?

~~~java
Integer x = 42;
Integer y = 42;
Integer z = 10_000;
Integer w = 10_000;
~~~

**Câu hỏi:** Vì sao dùng **x == y** hoặc **z == w** trong nghiệp vụ để so giá trị đều là cách thiết kế sai?

**Gợi ý:** Cả hai phép so dùng identity; cache số nhỏ có thể làm trường hợp đầu true, còn trường hợp khác phụ thuộc triển khai. So giá trị bằng **equals** hoặc primitive với null đã kiểm tra.

### Bài 3. Unboxing từ Map

~~~java
Map<String, Integer> points = new HashMap<>();
int value = points.get("unknown");
~~~

**Câu hỏi:** Điều gì xảy ra? Nếu 0 là điểm hợp lệ, bạn sẽ mô hình hóa “chưa có điểm” như thế nào?

**Đáp án:** Có thể ném **NullPointerException** do unboxing null. Không nên mặc định 0 là thiếu; dùng Integer với kiểm tra null hoặc int[] kèm validity flag/bitmap.

### Bài 4. So sánh cấu trúc

Một tập có một triệu số nguyên ngoài khoảng cache wrapper. Hãy mô tả ít nhất ba loại chi phí mà **List<Integer>** có thể có so với **int[]**.

**Gợi ý:** Vùng tham chiếu, các Integer object sống lâu, nhiều lần đọc gián tiếp/cache miss, chi phí cấp phát và GC.

### Bài 5. Khi nào Integer phù hợp hơn?

Một API cần trả “chưa có điểm” khác với “điểm bằng 0”, và chỉ xử lý một học viên cho mỗi request. Chọn **Integer**, **OptionalInt** hay int kèm flag? Giải thích.

**Gợi ý:** Cả ba đều có thể có hợp đồng hợp lệ; Integer/OptionalInt dễ biểu đạt kết quả đơn lẻ, int + flag phù hợp hơn khi lưu tập lớn. Đánh giá API và semantics trước hiệu năng.

### Bài 6. Tìm boxing trong Stream

~~~java
List<Integer> list =
    IntStream.range(0, 1000).boxed().toList();
~~~

**Câu hỏi:** Bước nào chuyển primitive sang wrapper? Làm thế nào tính tổng từ 0 đến 999 mà không giữ List<Integer>?

**Gợi ý:** **boxed()**. Có thể dùng **IntStream.range(0,1000).asLongStream().sum()**.

### Bài 7. Functional interface chuyên biệt

Một pipeline sử dụng **Function<Integer,Integer>** để nhân đôi một triệu số. Hãy đề xuất giao diện tránh yêu cầu boxing ở ranh giới tham số/kết quả primitive.

**Đáp án:** **IntUnaryOperator** với **applyAsInt(int)**, kết hợp đầu vào kiểu primitive khi có thể.

### Bài 8. JVM tối ưu boxing

~~~java
static int add(int n) {
    Integer temp = Integer.valueOf(n);
    return temp.intValue() + 1;
}
~~~

**Câu hỏi:** Có thể khẳng định hàm này chắc chắn cấp phát một Integer trên heap mỗi lần gọi không?

**Đáp án:** Không. Wrapper có thể được cache hoặc JIT có thể loại bỏ cấp phát qua escape analysis/scalar replacement. Cần đo trên runtime thực.

### Bài 9. Bài toán điểm số theo cột

Một hệ thống có các trường studentId, displayName, score, active. Mỗi giây quét toàn bộ score, nhưng hiếm khi dùng displayName.

**Câu hỏi:** Hãy đề xuất một bố trí DOP và nêu ít nhất ba bất biến cần giữ.

**Gợi ý:** int[] scores, boolean[] active, mảng/Map ID và bảng tên lạnh; các cột phải khớp index/ID, không có score null khi đã normalize và thay đổi cấu trúc phải cập nhật chỉ mục.

### Bài 10. Tràn số trong phép tổng

Có một triệu điểm, mỗi điểm khoảng 10.000. Nếu cộng vào biến **int total**, điều gì có thể xảy ra?

**Đáp án:** Tổng khoảng 10.000.000.000 vượt phạm vi int 32 bit; có thể tràn theo số học int của Java. Dùng **long total** nếu phạm vi tổng thỏa long.

### Bài 11. Đo số object thực tế

Một profiler cho thấy **Integer.valueOf** xuất hiện trong nhiều stack trace. Có thể suy ra số lần cấp phát Integer bằng đúng số lần gọi **valueOf** không?

**Gợi ý:** Không. Có cache, JIT và các tối ưu runtime. Đo allocation rate, object sống, GC và đường tạo dữ liệu.

### Bài 12. Khi microbenchmark đánh lừa

Một nhóm benchmark int[] và List<Integer> bằng cách tạo cả hai cấu trúc **bên trong** hàm được đo, dù ứng dụng thật tạo chúng một lần rồi quét 10.000 lần.

**Câu hỏi:** Vì sao kết luận có thể thiếu công bằng? Thiết kế phép đo tốt hơn.

**Gợi ý:** Tách **setup/creation** và **scan**, đo cả hai theo tỷ trọng vận hành thật. Dùng warmup, cùng dữ liệu và kiểm tra kết quả.

### Bài 13. Null trong generic collection

Một **List<Integer>** có phần tử null, còn vòng tính tổng dùng **total += value**.

**Câu hỏi:** Đề xuất hai hợp đồng khác nhau và cách thực thi.

**Gợi ý:** (1) Cấm null và ném lỗi tại ranh giới; (2) cho phép thiếu dữ liệu và quy định bỏ qua, báo lỗi hoặc ghi nhận riêng số lượng thiếu. Không tự coi null là 0 nếu nghiệp vụ không cho phép.

### Bài 14. Boxing và đồng thời

Hai luồng cùng thực hiện **counter++** trên một biến **Integer counter** dùng chung.

**Câu hỏi:** Dùng Integer có làm thao tác tăng nguyên tử không? Nếu không, nêu hai hướng xử lý.

**Gợi ý:** Không. Cần owner/partition theo dữ liệu, khóa, atomic counter phù hợp hoặc local aggregation rồi merge tùy yêu cầu. Cũng cần xử lý publication/visibility.

### Bài 15. Quyết định tối ưu

Một ứng dụng dùng **List<Integer>** chứa 200 phần tử, đọc vài lần mỗi phút. Tải CPU chủ yếu ở truy vấn database. Có nên thay List bằng một bộ lưu primitive tự viết rất phức tạp?

**Gợi ý:** Thường chưa có căn cứ. Tối ưu nút thắt đã đo, cân nhắc chi phí bảo trì và lợi ích thực tế. Dữ liệu nhỏ có thể dùng List<Integer> một cách hợp lý.

## Tổng kết

**Boxing** chuyển primitive sang wrapper, **unboxing** lấy primitive từ wrapper. Trong Java, chúng có thể diễn ra ngầm khi gán biến, tính toán, dùng generic collection hoặc chuyển giữa Stream<Integer> và IntStream. Wrapper cho phép biểu diễn null và làm việc với API tham chiếu, nhưng trong dữ liệu số lớn có thể kéo theo **tham chiếu, cấp phát, metadata, indirection và chi phí GC**.

Không được kết luận rằng **mỗi boxing luôn cấp phát một Integer mới**: cache của wrapper và tối ưu JIT có thể thay đổi số cấp phát thực tế. Cũng không nên bỏ qua lỗi ngữ nghĩa như **unboxing null**, dùng **==** nhầm identity hoặc thay null bằng 0 khi 0 có nghĩa hợp lệ.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy ưu tiên hợp đồng và mẫu truy cập: dùng wrapper khi cần nullable/generic API; dùng **int[]**, **IntStream**, **SoA/chunk** khi phép xử lý số lớn thực sự hưởng lợi. Tách biểu diễn ngoại vi khỏi hot path, giữ ownership và các chỉ mục nhất quán, rồi đo allocation, GC, locality và thời gian đầu-cuối. **Đúng dữ liệu trước, giảm boxing có mục tiêu sau, và chỉ kết luận tối ưu khi phép đo trên JVM thực tế xác nhận lợi ích.**
