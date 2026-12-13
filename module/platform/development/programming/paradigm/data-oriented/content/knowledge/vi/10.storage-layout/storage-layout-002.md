# Mảng kiểu nguyên thủy và bộ sưu tập chứa kiểu bao

Trong **Data-Oriented Programming (DOP)**, cùng một dãy giá trị có thể được biểu diễn bằng nhiều cấu trúc nhưng mang đến chi phí rất khác nhau về bộ nhớ, cấp phát, truy cập và kiểm soát trạng thái. Trên Java, `int[]` chứa trực tiếp những phần tử kiểu nguyên thủy; `List<Integer>` chứa **tham chiếu đến các đối tượng kiểu bao** (*wrapper*) để cung cấp giao diện bộ sưu tập tổng quát. Hai cách đều có thể diễn đạt “danh sách số nguyên”, nhưng không tương đương về bố trí lưu trữ hay ngữ nghĩa.

Bài học thuộc chương **Cấu trúc lưu trữ** của module `DATA_ORIENTED_PROGRAMMING`. Chúng ta sẽ so sánh mảng nguyên thủy, mảng kiểu bao và các bộ sưu tập generic, phân tích cơ chế *boxing/unboxing*, xử lý dữ liệu thiếu và bảo vệ ranh giới bất biến. Từ đó, ta chọn cấu trúc dễ hiểu ở API và cấu trúc phù hợp với **tính cục bộ bộ nhớ, ECS, xử lý theo lô hoặc SIMD** ở các bước cần hiệu năng — nhưng chỉ sau khi đo đạc trên bài toán thực tế.

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa `int[]`, `Integer[]` và `ArrayList<Integer>`.
2. Phân tích vai trò của boxing, tham chiếu, cache CPU và garbage collector (GC).
3. Nhận diện lỗi `null`, `NullPointerException` khi unboxing, so sánh tham chiếu và lỗi khi chuyển đổi API.
4. Lựa chọn cách biểu diễn dữ liệu thiếu **không đánh đồng với giá trị 0**.
5. Thiết kế một lõi xử lý mảng nguyên thủy có hợp đồng rõ và không làm rò rỉ dữ liệu mutable.
6. Đánh giá khi nào chuyển đổi sang mảng liên tục hoặc SoA đáng giá và khi nào không.

## 1. Hai lớp quyết định: hợp đồng logic và bố trí vật lý

Trước khi tối ưu, phải xác định **giá trị nghiệp vụ có nghĩa gì**: số lượng hàng, mili giây, byte, nhiệt độ, tiền VND hay một định danh. Sau đó mới chọn cách biểu diễn nó trong bộ nhớ.

Ví dụ, một chuỗi đo tồn kho trong bốn lần kiểm tra:

```text
Thời điểm:      T1   T2   T3   T4
Số lượng:       12   ?    0    7
```

Ý nghĩa ở đây là:

- `12`: đã đo và có 12 sản phẩm.
- `?`: chưa có dữ liệu, **khác** giá trị 0.
- `0`: đã đo và xác nhận hết hàng.
- `7`: đã đo và có 7 sản phẩm.

Nếu chỉ dùng `int[]`, không thể đặt `null` vào một vị trí. Ta cần chọn **quy tắc dữ liệu thiếu**: không cho phép thiếu, dùng cấu trúc phụ đánh dấu hiện diện, hoặc thay biểu diễn. Nếu chọn `List<Integer>`, có thể dùng `null` cho trường hợp thiếu, nhưng phải kiểm soát nguy cơ tự động unboxing gây lỗi.

| Câu hỏi | Lớp logic / hợp đồng | Lớp vật lý |
| --- | --- | --- |
| Mỗi phần tử nghĩa là gì? | Số lượng tồn kho, đơn vị là sản phẩm | `int`, `Integer`, một phần của record |
| Có được thiếu không? | Có; phải phân biệt chưa đo và 0 | `null` hoặc bitset/validity bitmap |
| Dữ liệu được sửa ở đâu? | Chỉ khi tạo snapshot mới hay do bộ thu thập sở hữu độc quyền | Mảng mutable, list mutable, buffer độc quyền |
| Thao tác chính là gì? | Tính tổng, tìm min/max, lọc giá trị thiếu | Vòng lặp trên `int[]`, `IntStream`, iterator |
| Kích thước và tần suất? | Hàng triệu số, đọc lặp lại nhiều lần | Cần đo kích thước và cache locality |

**Nguyên tắc DOP:** dùng hợp đồng dữ liệu để giữ đúng nghĩa; cho phép phần xử lý nóng chọn kiểu lưu trữ khác nhưng không được làm mất đơn vị, tính hợp lệ hoặc trạng thái thiếu.

## 2. Mảng nguyên thủy, mảng kiểu bao và collection

Java có tám kiểu nguyên thủy: `boolean`, `byte`, `short`, `int`, `long`, `float`, `double` và `char`. Các kiểu bao tương ứng là `Boolean`, `Byte`, `Short`, `Integer`, `Long`, `Float`, `Double` và `Character`.

Ba cách biểu diễn dãy số nguyên:

```java
int[] primitive = {10, 20, 30};

Integer[] wrapperArray = {10, 20, 30};

List<Integer> boxedList = new ArrayList<>();
boxedList.add(10);
boxedList.add(20);
boxedList.add(30);
```

**`int[]`** là một object mảng trên Java heap, nhưng **các phần tử bên trong là những giá trị `int`**, không phải tham chiếu đến object `Integer`. Mỗi phần tử `int` chứa 32 bit có dấu và không thể là `null`.

**`Integer[]`** là object mảng có những *ô tham chiếu*. Từng ô có thể trỏ đến một đối tượng `Integer` hoặc chứa `null`.

**`ArrayList<Integer>`** chứa một bộ nhớ đệm cho các tham chiếu đến `Integer`, đồng thời quản lý số phần tử logic, sức chứa và các thao tác `add`, `remove`, `get`. `ArrayList` có thể còn chừa sức chứa dự phòng để tránh phải mở rộng mảng mỗi khi thêm phần tử.

```mermaid
flowchart TB
    subgraph A["int[]: các phần tử số nguyên cùng một mảng"]
      A0["10"] --- A1["20"] --- A2["30"]
    end
    subgraph B["Integer[] hoặc mảng tham chiếu của ArrayList"]
      R0["ref 0"] --- R1["ref 1"] --- R2["ref 2"]
    end
    R0 --> I0["Integer(10)"]
    R1 --> I1["Integer(20)"]
    R2 --> I2["Integer(30)"]
```

Sơ đồ thể hiện **quan hệ tham chiếu**, không phải một cam kết rằng tất cả wrapper đều là object riêng hoặc được cấp phát đúng vị trí vẽ. JVM có thể tái sử dụng wrapper đã cache, và JIT có thể loại bỏ một số cấp phát không quan sát được. Tuy nhiên, **một ô tham chiếu không chứa trực tiếp giá trị `int`** giống phần tử của `int[]`.

### Bảng so sánh

| Tiêu chí | `int[]` | `Integer[]` | `ArrayList<Integer>` |
| --- | --- | --- | --- |
| Phần tử lưu trực tiếp | `int` | Tham chiếu đến `Integer` | Tham chiếu đến `Integer` trong mảng đệm |
| Có `null` không? | Không | Có | Có, trừ API/chính sách cấm |
| Độ dài/sức chứa | Độ dài cố định | Độ dài cố định | Kích thước logic có thể tăng/giảm |
| Chi phí quản lý phần tử | Thấp, không boxing khi đọc/ghi `int` | Phải giải tham chiếu và có thể unbox | Ngoài giải tham chiếu, còn các thao tác container |
| Dễ dùng với Java generics | Không thể viết `List<int>` trong Java generics thông thường | Có thể dùng `Integer` với generics | `List<Integer>` là giao diện chuẩn |
| Thay đổi nội dung | Có, `array[i] = ...` | Có | Có nếu danh sách mutable |
| Bố trí giá trị số học | Liền kề trong mảng | Object số có thể rải trên heap | Tương tự mảng tham chiếu, thêm chi phí container |
| Phù hợp thường gặp | Vòng lặp số học và tập dữ liệu lớn | API cần mảng object/giá trị nullable | API nghiệp vụ, logic thêm/xóa, collection framework |

Java generics thông thường nhận kiểu tham chiếu, nên `List<int>` không hợp lệ; `List<Integer>` mới hợp lệ. Mảng nguyên thủy là một loại object mảng riêng, không tự trở thành `List<Integer>`.

## 3. Vì sao bố trí bộ nhớ có thể làm tốc độ khác nhau?

### 3.1. Chi phí mỗi phần tử

Với `int[]` có `N` phần tử, riêng vùng dữ liệu của phần tử cần khoảng **`4 × N` byte**. Object mảng còn có header, thông tin độ dài và phần đệm căn chỉnh do JVM quy định.

Với `Integer[]` hoặc `ArrayList<Integer>`, cần tính đến:

1. Vùng chứa **`N` tham chiếu** (kích thước tham chiếu phụ thuộc cấu hình JVM).
2. Các **object `Integer`** được tham chiếu, nếu không được chia sẻ hoặc tối ưu hóa khỏi heap.
3. Header mảng, header các object bao, căn chỉnh bộ nhớ và cấu trúc riêng của collection.
4. Sức chứa dự phòng của `ArrayList` nếu lớn hơn số phần tử thực tế.

Ví dụ để xây dựng trực giác, **không phải số đo bảo đảm**: với **1.000.000 phần tử**, payload của `int[]` là khoảng **4 MB** (xấp xỉ **3,81 MiB**). Trên một số cấu hình HotSpot 64-bit với compressed references, các tham chiếu có thể chiếm 4 byte/ô và một `Integer` thường có kích thước khoảng 16 byte sau căn chỉnh. Nếu gần như mỗi phần tử dùng một object bao riêng, bộ nhớ dành cho tham chiếu và wrapper đã vào khoảng **20 MB**, chưa kể header và sức chứa dự phòng. Nhưng con số thực tế còn phụ thuộc **JDK, JVM, alignment, cache boxing, tối ưu JIT, mật độ giá trị và cách đo**.

Không nên nói “`List<Integer>` luôn tốn đúng 5 lần `int[]`”. Các giá trị nhỏ có thể dùng object bao được cache và chia sẻ; trong các đoạn code tối ưu, JVM có thể giảm cấp phát. Mục tiêu của ví dụ là hiểu **các nguồn chi phí**, không khẳng định một tỉ lệ phổ quát.

### 3.2. CPU cache và truy cập liên tiếp

Khi duyệt `int[]`, các giá trị liên tiếp được đặt gần nhau. Một cache line 64 byte phổ biến ở nhiều CPU có thể chứa **16 phần tử `int` 4 byte** trong trường hợp căn chỉnh thuận lợi, bỏ qua phần nằm ở ranh giới line.

Với mảng wrapper, CPU có thể phải:

1. Đọc tham chiếu từ mảng đệm.
2. Đến vùng heap chứa object `Integer`.
3. Đọc giá trị nguyên từ object đó.

Các object bao không bắt buộc nằm cạnh nhau, nên có thể làm tăng số lần truy cập bộ nhớ không tuần tự, tạo **pointer chasing**, cache miss hoặc áp lực lên hệ thống quản lý bộ nhớ. Hiệu ứng lớn đến đâu phụ thuộc dữ liệu, thuật toán, trạng thái cache và JVM.

### 3.3. Cấp phát và garbage collector

Nếu một pipeline liên tục tạo hàng triệu `Integer` mới trong một bước map/filter/tổng hợp, điều đó có thể làm tăng:

- Số object phải cấp phát và theo dõi.
- Áp lực trên vùng heap và thế hệ trẻ của GC.
- Chi phí thu gom hoặc di chuyển object.
- Độ biến thiên độ trễ, đặc biệt khi nhiều request cùng xử lý.

Nhưng **không có nghĩa mọi phép boxing đều cấp phát object mới**. JVM có cache một số giá trị `Integer` và trình tối ưu có thể loại bỏ cấp phát trong ngữ cảnh phù hợp. Vì vậy, hãy dùng **allocation profiler, heap profiler và phép đo có warmup** thay vì suy đoán từ cú pháp.

## 4. Boxing và unboxing: tiện lợi nhưng phải hiểu rủi ro

**Boxing** là chuyển một giá trị nguyên thủy thành kiểu bao. **Unboxing** là lấy giá trị nguyên thủy từ object kiểu bao. Java có thể tự thực hiện hai bước này khi mã nguồn yêu cầu.

```java
int quantity = 7;
Integer boxed = quantity; // Autoboxing, tương tự Integer.valueOf(quantity).
int plain = boxed;        // Unboxing, tương tự boxed.intValue().

List<Integer> quantities = new ArrayList<>();
quantities.add(quantity); // Autoboxing khi đưa int vào List<Integer>.
int first = quantities.get(0); // Unboxing khi lấy Integer ra int.
```

### 4.1. `null` gây lỗi khi unboxing

```java
List<Integer> values = new ArrayList<>();
values.add(null);

Integer maybeValue = values.get(0); // null: vẫn hợp lệ với Integer.
// int value = values.get(0);       // Ném NullPointerException lúc unboxing.
```

Vì thế, nếu `null` mang nghĩa “chưa có số đo”, phải **xử lý nó như một nhánh dữ liệu** thay vì chờ đến lúc tính tổng mới phát hiện lỗi. Nếu `null` không được phép, hãy xác thực và từ chối ngay tại ranh giới.

### 4.2. So sánh giá trị, không dựa vào đồng nhất wrapper

```java
Integer a = 1000;
Integer b = 1000;

boolean equalValue = a.equals(b); // true: cùng giá trị.
boolean sameObject = (a == b);    // So sánh tham chiếu; không dùng để kiểm tra giá trị.

int x = a;
int y = b;
System.out.println(x == y);       // true: so sánh hai int.
```

`Integer.valueOf` phải cache ít nhất một dải giá trị nhỏ theo đặc tả Java, thường được nhắc đến là **-128 đến 127**; một JVM có thể cache thêm giá trị khác. Bởi vậy, phép `a == b` trên hai `Integer` đôi khi tình cờ đúng vì cùng object, đôi khi sai dù giá trị bằng nhau. Dùng `equals` sau khi xử lý `null`, hoặc unbox khi dữ liệu chắc chắn không `null`.

### 4.3. Giá trị mặc định và khả năng thiếu

```java
int[] readings = new int[3];
System.out.println(readings[0]); // 0.

Integer[] nullableReadings = new Integer[3];
System.out.println(nullableReadings[0]); // null.
```

`int[]` mới cấp phát được điền **0**, nhưng đó không phải bằng chứng mỗi vị trí đã được đo. Trong nhiều nghiệp vụ, 0 là giá trị hợp lệ. Không nên dùng 0 làm sentinel nếu có thể đo được 0.

Các lựa chọn khi cần dữ liệu nullable:

- Giữ `List<Integer>` hoặc `Integer[]` ở ranh giới, kiểm tra `null` trước khi tính.
- Dùng `int[]` cùng `BitSet` hoặc validity bitmap để phân biệt vị trí hiện diện.
- Dùng cặp record gồm `value` và `present` cho tập nhỏ, ưu tiên dễ hiểu.
- Chọn một sentinel chỉ khi miền hợp lệ bảo đảm sentinel **không thể xuất hiện** và hợp đồng kiểm tra điều đó.

## 5. Những bẫy khi chuyển giữa array và collection

### 5.1. `Arrays.asList(int[])` không tạo `List<Integer>`

```java
int[] source = {3, 5, 7};

List<int[]> oneElement = Arrays.asList(source);
System.out.println(oneElement.size()); // 1.
System.out.println(oneElement.get(0) == source); // true.
```

`Arrays.asList` nhận các phần tử kiểu tham chiếu qua varargs generic. Một `int[]` là **một object mảng** chứ không phải nhiều object `Integer`, nên kết quả ở đây là danh sách **có một phần tử `int[]`**.

Nếu thật sự cần `List<Integer>`, phải chuyển từng phần tử:

```java
int[] source = {3, 5, 7};
List<Integer> boxed = Arrays.stream(source)
    .boxed()
    .toList(); // Java 16+, trả danh sách không hỗ trợ sửa.

int[] restored = boxed.stream()
    .mapToInt(Integer::intValue)
    .toArray();
```

Phép chuyển `boxed()` là thao tác từ primitive stream sang object stream; lúc khôi phục phải unbox. Nếu nguồn `List<Integer>` chứa `null`, `mapToInt(Integer::intValue)` có thể ném `NullPointerException`.

### 5.2. Phân biệt độ dài cố định, kích thước logic và tính bất biến

- `int[]` có độ dài cố định nhưng từng phần tử có thể đổi.
- `Arrays.asList(Integer...)` trả một list kích thước cố định được **back** bởi mảng được truyền vào; `set` có thể sửa phần tử mảng đó, nhưng `add/remove` thường không được hỗ trợ.
- `ArrayList<Integer>` có thể thêm/bớt phần tử, có thể chứa `null`.
- `List.of(...)` và `List.copyOf(...)` tạo các list không hỗ trợ sửa và **không chấp nhận phần tử `null`**. Chúng không tự biến toàn bộ object lồng nhau thành bất biến; với `Integer`, bản thân phần tử kiểu bao là bất biến.
- `Collections.unmodifiableList(list)` chỉ cung cấp **view không cho sửa qua giao diện đó**; nếu nơi khác còn tham chiếu tới list gốc, dữ liệu trong view vẫn có thể thay đổi.

Mảng `int[]` được truyền cho hàm qua tham chiếu. Người nhận có thể sửa nó; việc một phương thức khai báo `final int[] values` hoặc một tham số `final` **không** khóa phần tử của mảng.

### 5.3. Không giả định mọi `List` có truy cập chỉ số O(1)

`ArrayList.get(i)` thường có truy cập chỉ số hằng số thời gian, còn `LinkedList.get(i)` cần đi dọc danh sách. Một vòng lặp dùng `get(i)` trên một `LinkedList` lớn có thể gây độ phức tạp **O(N²)**. Khi chỉ cần duyệt các phần tử, dùng `for-each` hoặc iterator để không vô tình phụ thuộc vào cấu trúc lưu trữ cụ thể.

## 6. Ví dụ hoàn chỉnh: snapshot số lượng có dữ liệu thiếu

Ta nhận một `List<Integer>` từ adapter vì API có thể gửi `null` cho lần đo chưa hoàn tất. Ở phần lõi, muốn tính tổng nhanh bằng mảng `int[]` nhưng **không làm mất ý nghĩa của null**.

Hợp đồng:

1. Mỗi phần tử là số lượng sản phẩm, **đơn vị là một sản phẩm**; mọi giá trị được ghi nhận phải ≥ 0.
2. `null` nghĩa là “chưa có dữ liệu”, **không phải** số lượng 0.
3. Đầu vào là danh sách ổn định trong suốt lúc chuyển đổi; không sửa đồng thời từ nơi khác.
4. Sau chuyển đổi, một snapshot sở hữu riêng hai cấu trúc: `int[] values` và `BitSet present`.
5. Không đưa mảng gốc hoặc bitmap mutable ra ngoài; đầu ra đọc là một `OptionalInt` hoặc mảng sao chép.
6. Tính tổng chỉ trên các vị trí được đánh dấu hiện diện, bằng `long` để giảm nguy cơ tràn `int`.

### 6.1. Java 17 — lớp snapshot có thể chạy độc lập

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.BitSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalInt;

public final class PrimitiveBatchDemo {
    public static final class QuantityBatch {
        private final int[] values;
        private final BitSet present;

        // Chỉ gọi từ factory khi values và present mới tạo,
        // chưa được chuyển cho bên ngoài.
        private QuantityBatch(int[] values, BitSet present) {
            this.values = values;
            this.present = present;
        }

        public static QuantityBatch fromNullable(List<Integer> input) {
            Objects.requireNonNull(input, "input");
            int[] values = new int[input.size()];
            BitSet present = new BitSet(input.size());

            int index = 0;
            for (Integer boxed : input) {
                if (boxed != null) {
                    int number = boxed; // Unbox sau khi đã kiểm tra null.
                    if (number < 0) {
                        throw new IllegalArgumentException(
                            "Số lượng âm ở vị trí " + index);
                    }
                    values[index] = number;
                    present.set(index);
                }
                index++;
            }
            // Adapter bảo đảm input không bị sửa trong lúc đọc.
            return new QuantityBatch(values, present);
        }

        public int size() {
            return values.length;
        }

        public OptionalInt valueAt(int index) {
            Objects.checkIndex(index, values.length);
            return present.get(index)
                ? OptionalInt.of(values[index])
                : OptionalInt.empty();
        }

        public int presentCount() {
            return present.cardinality();
        }

        public int missingCount() {
            return size() - presentCount();
        }

        public long sumPresent() {
            long total = 0L;
            for (int i = 0; i < values.length; i++) {
                if (present.get(i)) {
                    total += values[i];
                }
            }
            return total;
        }

        // Nếu cần xuất mảng số, trả bản sao thay vì làm rò rỉ buffer.
        // Bên nhận vẫn cần present để biết số 0 nào là "thiếu".
        public int[] valuesCopy() {
            return values.clone();
        }
    }

    public static void main(String[] args) {
        List<Integer> incoming = new ArrayList<>(
            Arrays.asList(12, null, 0, 7));
        QuantityBatch batch = QuantityBatch.fromNullable(incoming);

        // Nguồn bị đổi sau khi chụp snapshot.
        incoming.set(0, 999);

        System.out.println(batch.size());          // 4.
        System.out.println(batch.presentCount());  // 3.
        System.out.println(batch.missingCount());  // 1.
        System.out.println(batch.sumPresent());     // 19.
        System.out.println(batch.valueAt(0));      // OptionalInt[12].
        System.out.println(batch.valueAt(1));      // OptionalInt.empty.
        System.out.println(batch.valueAt(2));      // OptionalInt[0].

        int[] exported = batch.valuesCopy();
        exported[0] = 777;
        System.out.println(batch.valueAt(0));      // Vẫn OptionalInt[12].
    }
}
```

**Diễn giải:** bản ghi `QuantityBatch` giữ các mảng mutable **bên trong phạm vi sở hữu độc quyền**. Bên ngoài chỉ quan sát kết quả qua phương thức không sửa trạng thái hoặc nhận bản sao. Vì constructor là private và các mảng được tạo ngay trong factory, không có tham chiếu tới hai buffer mới đi ra ngoài trước khi constructor giữ chúng. Không nên mở thêm getter `int[] values()` trả thẳng mảng gốc: điều đó sẽ phá vỡ hợp đồng snapshot.

`OptionalInt` thể hiện “có số nguyên hoặc không” mà không cần tạo `Integer` để trả mỗi giá trị. Nó không đồng nghĩa bộ xử lý đã có vectorization; đó là một lựa chọn API để không đánh mất ngữ nghĩa dữ liệu thiếu.

### 6.2. Vì sao không dùng mảng với sentinel âm?

Có thể chọn `-1` để báo thiếu nếu hợp đồng chắc chắn `quantity ≥ 0`. Nhưng nếu hệ thống sau này cho phép số lượng điều chỉnh âm (ví dụ chênh lệch tồn kho), sentinel đó xung đột với giá trị hợp lệ. `BitSet` tách **trạng thái hiện diện** khỏi **giá trị số**, giúp thay đổi đơn vị và miền giá trị ít gây lỗi ngầm.

Một validity bitmap dùng xấp xỉ **một bit cho mỗi phần tử** ở phần dữ liệu bitmap, cộng overhead object/cấu trúc. So với để tất cả phần tử thành wrapper, cách này thường tiết kiệm hơn cho các tập số lớn, nhưng phải đo khi batch nhỏ hoặc thao tác chủ yếu là tra cứu rời rạc.

### 6.3. Khi dữ liệu thiếu bị cấm

Nếu hợp đồng quy định mọi số đo phải đầy đủ, adapter nên từ chối `null` và chuyển sang `int[]` đơn giản:

```java
static int[] toRequiredIntArray(List<Integer> input) {
    Objects.requireNonNull(input, "input");
    int[] result = new int[input.size()];
    int i = 0;
    for (Integer boxed : input) {
        if (boxed == null) {
            throw new IllegalArgumentException("Thiếu dữ liệu ở vị trí " + i);
        }
        result[i++] = boxed; // Unboxing an toàn sau kiểm tra.
    }
    return result;
}
```

Phép chuyển này vẫn cấp phát mảng mới: đó là chi phí cần tính nếu gọi rất thường xuyên. Nếu dữ liệu gốc đã có dạng `int[]` và có chủ sở hữu rõ, không nhất thiết chuyển qua list rồi chuyển ngược về array.

## 7. Tính toán trên dữ liệu nguyên thủy: đúng trước, nhanh sau

Một lỗi điển hình là dùng tổng `int` và gặp tràn số:

```java
int[] numbers = {1_500_000_000, 1_500_000_000};

int wrong = 0;
for (int n : numbers) wrong += n; // Tràn số int.

long correct = 0L;
for (int n : numbers) correct += n;
System.out.println(correct); // 3000000000.
```

Chọn `long` không làm mọi phép tính trở nên an toàn vô điều kiện: khi có phép nhân lớn, số liệu không bị giới hạn hoặc dùng nhiều loại đơn vị, vẫn phải xác định miền kết quả và kiểm tra bằng `Math.addExact`, `Math.multiplyExact` hay `BigInteger` tùy yêu cầu.

Với loại dữ liệu như tiền tệ, không thay đổi sang `float[]` chỉ vì mỗi phần tử nhỏ hơn `int` về bộ nhớ. `float` có biểu diễn dấu phẩy động nhị phân và có thể làm mất tính chính xác cần thiết khi đối soát; chọn đơn vị nhỏ nhất dạng số nguyên, decimal hoặc một hợp đồng phù hợp.

### 7.1. Vòng lặp và primitive stream

```java
int[] quantities = {2, 4, 6};

long byLoop = 0;
for (int q : quantities) byLoop += q;

long byStream = Arrays.stream(quantities)
    .asLongStream()
    .sum();
```

`IntStream` và `LongStream` cho phép biểu đạt phép xử lý số học mà không yêu cầu từng phần tử phải chuyển thành `Integer` hay `Long` ở API stream. Tuy nhiên, stream không **tự động** nhanh hơn vòng lặp: overhead dựng pipeline, khả năng JIT tối ưu, kích thước tập và cách xử lý branch vẫn ảnh hưởng. `IntStream.sum()` trả `int` và có thể tràn; `asLongStream().sum()` cho kết quả `long` trong ví dụ.

## 8. Khi nào collection chứa wrapper vẫn là lựa chọn tốt?

Không nên xem `List<Integer>` là một thiết kế sai. Nhiều API của Java và các framework được xây quanh collection generic vì nó đem lại tính biểu đạt và tương thích.

| Tình huống | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Bước đọc HTTP/JSON có số nullable | `List<Integer>` hoặc record đầu vào có trường tùy chọn | Dễ thể hiện trạng thái thiếu và kiểm tra. |
| Danh sách nhỏ thay đổi kích thước liên tục | `ArrayList<Integer>` | API đơn giản, dễ thêm/xóa, overhead thường không đáng kể. |
| Tính toán số học lặp lại trên hàng triệu giá trị | `int[]`, `long[]`, `double[]` theo hợp đồng | Giảm pointer chasing và boxing trong đường nóng. |
| Dữ liệu nullable số lượng lớn | Mảng primitive + bitmap hoặc định dạng cột có validity | Tách giá trị khỏi trạng thái thiếu, bố trí gọn hơn. |
| Giao tiếp với API chỉ nhận `Collection<Integer>` | `List<Integer>` ở adapter | Tuân thủ giao diện; kiểm soát chi phí chuyển đổi tại biên. |
| Dữ liệu chứa nhiều thuộc tính và xử lý theo từng bản ghi | Object/record (AoS) | Dễ đọc và bảo toàn quan hệ các trường. |
| Tính cùng phép toán trên một vài cột của hàng triệu bản ghi | Mảng primitive theo cột (SoA) | Tăng locality, có thể dễ vector hóa hơn trên một số nền tảng. |

**Quy tắc thực dụng:** ưu tiên biểu diễn đơn giản nhất còn đáp ứng hợp đồng. Nếu profiler chỉ ra rằng boxing, object churn hoặc cache miss chiếm phần đáng kể, hãy chuyển cấu trúc **ngay tại phần có tải cao**, không cần thay toàn bộ hệ thống.

## 9. Liên hệ AoS, SoA, ECS, batch và SIMD

### 9.1. Từ bản ghi nghiệp vụ sang mảng theo cột

Giả sử mỗi sản phẩm tồn kho có ID, số lượng và giá:

```java
record Item(int productId, int quantity, long priceVnd) {}

List<Item> items = List.of(
    new Item(101, 2, 12_000L),
    new Item(102, 4, 5_000L));
```

Đây là cách đọc dễ hiểu theo từng record, thường gọi là **Array of Structures (AoS)** ở mức mô hình logic. Nếu một vòng lặp chỉ cần xử lý các số lượng, có thể chuyển sang **Structure of Arrays (SoA)**:

```java
int[] productIds = {101, 102};
int[] quantities = {2, 4};
long[] pricesVnd = {12_000L, 5_000L};

long revenueVnd = 0L;
for (int i = 0; i < quantities.length; i++) {
    revenueVnd = Math.addExact(
        revenueVnd,
        Math.multiplyExact((long) quantities[i], pricesVnd[i]));
}
System.out.println(revenueVnd); // 44000.
```

Trong SoA, **mọi cột phải cùng quy ước chỉ số**. Lọc, sắp xếp, xóa hoặc di chuyển một cột nhưng quên những cột còn lại sẽ làm dữ liệu của hai sản phẩm bị ghép sai. Nếu dùng ECS, sự thay đổi của entity/component và bảng `entityId → rowIndex` cũng phải được cập nhật đồng bộ; chỉ số mảng không đương nhiên là định danh lâu dài.

### 9.2. Batch và SIMD

Khi xử lý nhiều phần tử với cùng công thức, mảng primitive có thể giảm overhead so với lặp qua một danh sách gồm nhiều object. JVM/JIT đôi khi có thể **vector hóa** một số vòng lặp đơn giản; API Vector của Java ở những phiên bản JDK nhất định có trạng thái và yêu cầu riêng. Không nên hứa rằng cứ dùng `int[]` là CPU sẽ tự động chạy SIMD.

Điều kiện hiệu quả còn phụ thuộc:

- Dữ liệu có liên tục và được truy cập tuần tự không?
- Có nhánh kiểm tra `null`, thiếu dữ liệu hoặc lỗi làm gián đoạn vòng lặp không?
- Có nhiều phép tra cứu ngẫu nhiên, boxing hoặc gọi phương thức khó inline không?
- Có phải chuyển qua lại giữa AoS và SoA ở mỗi request không?
- Kích thước batch có đủ lớn để bù chi phí điều phối không?
- Kiểu số có bảo toàn độ chính xác và quy tắc nghiệp vụ không?

Tối ưu đúng thường là **giữ dữ liệu nguyên thủy trong suốt phần lõi tính toán**, chỉ boxing khi đi qua một API cần wrapper; hoặc xây dữ liệu theo cột ngay từ khi đọc nguồn. Nhưng nếu phần lớn thời gian nằm ở I/O hoặc một truy vấn database, thay collection có thể không tạo cải thiện đáng kể.

### 9.3. Buffer và bộ nhớ ngoài heap

`IntBuffer` hoặc `ByteBuffer` có thể phù hợp khi làm việc với file, giao thức nhị phân và I/O; có buffer nằm trên heap và có buffer trực tiếp (*direct buffer*) dùng vùng nhớ ngoài heap Java thông thường. Cần quản lý vòng đời, byte order khi mã hóa byte và quyền sở hữu vùng nhớ. **Không mặc định direct buffer nhanh hơn `int[]`** cho mọi vòng lặp; chi phí cấp phát, truy cập và sao chép giữa các vùng nhớ có thể làm kết quả khác nhau.

## 10. Đo hiệu năng sao cho có ý nghĩa

Muốn so sánh `int[]` với `List<Integer>`, nên trả lời hai câu hỏi riêng:

1. **Chi phí lưu trữ:** bộ nhớ cho dữ liệu tồn tại lâu, số object, kích thước heap và áp lực GC.
2. **Chi phí tính toán:** throughput/latency khi đọc tuần tự, cập nhật, tổng hợp, chuyển đổi và xuất kết quả.

Một benchmark dễ sai là chạy một vòng lặp vài lần bằng `System.nanoTime()` rồi công bố “mảng nhanh hơn X lần”. JVM cần warmup; JIT có thể tối ưu bỏ phép tính nếu kết quả không được dùng; điều kiện GC, CPU scaling và dữ liệu cache nóng/lạnh cũng gây nhiễu.

Hướng làm đáng tin hơn:

- Sử dụng **JMH** hoặc công cụ microbenchmark JVM có warmup và nhiều iteration để đo phần tính toán. Đặt kết quả ở nơi bộ tối ưu không loại bỏ được.
- Dùng dữ liệu đủ lớn và **cùng phân bố giá trị**; tránh vô tình so sánh mảng một triệu số với list có nhiều giá trị được cache.
- Tách benchmark **truy cập nóng** khỏi benchmark **chi phí tạo/boxing/chuyển đổi**.
- Đo cả **allocation rate, GC pauses, peak heap, throughput và p95/p99 latency** ở workload thực.
- Kiểm tra hiệu năng sau khi bật các chế độ JVM/JDK dự định triển khai; không suy ra từ một máy.
- Đối chiếu với tính đúng: giá trị 0, `null`, dữ liệu âm, tràn số và trật tự phần tử phải cho kết quả theo hợp đồng.

Một pipeline có thể nhanh hơn khi dữ liệu nằm trong `int[]` nhưng **chậm hơn toàn hệ thống** nếu cứ mỗi request phải tạo hàng triệu wrapper để chuyển về `List<Integer>`. Đánh giá tổng chi phí qua các ranh giới, không chỉ mỗi vòng lặp.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng `List<Integer>` nhưng coi phần tử luôn khác `null` | `NullPointerException` khi unboxing | Xác thực trước, hoặc dùng mô hình có/không rõ ràng. |
| Dùng 0 để biểu thị số đo chưa có | Không phân biệt “không có hàng” với “chưa đo” | Nullable tại biên hoặc primitive array + validity bitmap. |
| Giả định `Arrays.asList(int[])` tạo nhiều `Integer` | List chỉ có một phần tử là cả `int[]` | Chuyển bằng `IntStream.boxed()` hoặc vòng lặp. |
| Dùng `==` để so sánh hai `Integer` | Có thể so sánh tham chiếu, kết quả phụ thuộc caching | Dùng `equals` sau khi xử lý `null` hoặc so sánh `int`. |
| Trả thẳng `int[]` nội bộ từ getter | Caller sửa dữ liệu mà không đi qua hợp đồng | Defensive copy, ownership hoặc API chỉ đọc. |
| Dùng `Collections.unmodifiableList` để “đóng băng” nguồn | Nơi khác vẫn thay list gốc, view thay theo | Tạo snapshot theo hợp đồng. |
| Dùng `List.get(i)` với cấu trúc truy cập tuần tự không tối ưu | Có thể thành O(N²) | Iterator/for-each, hoặc chọn ArrayList. |
| Đo `int[]` và `List<Integer>` không cùng workload | Kết luận benchmark sai | Dùng cùng dữ liệu, warmup, profiler, tách các chi phí. |
| Thay mảng số nguyên bằng `float[]` để tối ưu tiền | Mất độ chính xác nghiệp vụ | Giữ đơn vị tiền nhỏ nhất hoặc decimal đúng yêu cầu. |
| Tách SoA nhưng sắp xếp một cột riêng | Mất quan hệ giữa các trường | Áp dụng cùng phép hoán vị và giữ khóa dòng. |
| Giả định array primitive tự động có SIMD | Kỳ vọng hiệu năng không được kiểm chứng | Kiểm tra JIT, cấu trúc loop và đo thực tế. |

## 12. Checklist lựa chọn cấu trúc lưu trữ

```text
Ý nghĩa từng phần tử, miền hợp lệ và đơn vị đo:
Có cho phép null/thiếu không? 0 có phải giá trị hợp lệ không?
Kích thước dữ liệu trung bình, cực đại, tốc độ tăng:
Thao tác chính: đọc tuần tự, ngẫu nhiên, thêm/xóa, tính tổng:
Độ dài có cố định không? Có yêu cầu collection generic không?
Ai sở hữu dữ liệu? Có thể sửa qua bí danh hay không?
Có cần snapshot hay lớp chuyển đổi ở ranh giới I/O?
Chi phí boxing/unboxing và chuyển đổi dự kiến:
Bố trí memory: AoS, SoA, typed/binary buffer, ECS:
Kích thước working set so với cache, độ trễ và throughput:
Có cần tính chính xác tiền tệ hoặc giới hạn tràn số không?
Tập ca thử: null, zero, âm, overflow, đổi đầu vào sau snapshot:
Công cụ đo: JMH, allocation/heap profiler, GC logs, latency:
Quyết định dựa trên đo đạc và điều kiện phải đo lại:
```

**Bài tập thực hành.** Một dịch vụ nhận một triệu số đo tồn kho mỗi phút. Khoảng 5% vị trí có giá trị thiếu, còn `0` là trạng thái hợp lệ. Hãy thiết kế hai bản: (1) `List<Integer>` có `null`; (2) `int[]` kết hợp `BitSet`. Đặt hợp đồng cho số lượng không âm, tạo snapshot không lộ buffer, so sánh phép tính tổng/số phần tử có dữ liệu và cách xuất API. Sau đó lập kế hoạch benchmark riêng **bộ nhớ, thời gian chuyển đổi, throughput của phép tổng và thời gian GC**. Nếu dữ liệu thêm `productId` và `priceVnd`, hãy đề xuất cách chuyển sang SoA, bảo toàn chỉ số dòng và giải thích khi nào áp dụng batch hoặc SIMD có khả năng hữu ích.

**Kết luận:** Mảng kiểu nguyên thủy và bộ sưu tập chứa kiểu bao là **hai lựa chọn biểu diễn với đặc tính khác nhau**, không phải hai cú pháp hoàn toàn tương đương. `List<Integer>` thuận tiện cho nhiều API và trạng thái nullable, trong khi `int[]` phù hợp cho tập số lớn, truy cập tuần tự và lõi tính toán cần giảm boxing/pointer chasing. Thiết kế DOP tốt giữ rõ **đơn vị, dữ liệu thiếu, quyền sở hữu và hợp đồng biến đổi** trước khi tối ưu bộ nhớ; kết quả đo thực tế mới quyết định nên dùng array, collection, SoA hay batch.
