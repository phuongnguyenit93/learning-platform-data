# Dùng mảng nguyên thủy để giảm gián tiếp và đóng hộp

## Mục tiêu bài học

Trong Java, hai cấu trúc chứa một triệu giá trị nguyên có thể trông gần giống nhau ở cấp API nhưng có cách biểu diễn và chi phí thực thi rất khác:

- `int[]` lưu các phần tử `int` nguyên thủy trực tiếp trong một vùng phần tử liên tiếp của một đối tượng mảng.
- `Integer[]` lưu **tham chiếu** đến các đối tượng `Integer`; giá trị nguyên nằm trong các đối tượng mà tham chiếu trỏ tới.
- `ArrayList<Integer>` quản lý một mảng tham chiếu nội bộ và các phần tử kiểu bao `Integer`, đồng thời cung cấp API linh hoạt để thêm/xóa.

Khi một thuật toán quét rất nhiều số, sự khác nhau này có thể làm thay đổi **số lần truy cập gián tiếp**, dung lượng làm việc trong cache, số đối tượng phải quản lý và công việc của bộ thu gom rác (GC). Việc Java tự động chuyển giữa `int` và `Integer` (*autoboxing/unboxing*) làm cú pháp trở nên gọn, nhưng không xóa đi mọi chi phí về mặt dữ liệu.

Chủ đề của chương **Java và JVM** này là sử dụng **mảng nguyên thủy có chủ đích** trong tư duy **Data Oriented Programming (DOP)**: dữ liệu có hợp đồng rõ, hàm xử lý tách khỏi cấu trúc chứa, trạng thái biến đổi được giới hạn theo quyền sở hữu, và tối ưu chỉ khi workload chứng minh là cần thiết.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa `int[]`, `Integer[]`, `List<Integer>` và mảng record/object về **boxing** và **indirection**.
2. Nhận biết lúc autoboxing/unboxing xảy ra, các lỗi `NullPointerException`, so sánh `==` và bẫy tràn số.
3. Ước lượng **payload bộ nhớ** của các mảng nguyên thủy; phân biệt ước lượng với kích thước heap thật trên JVM cụ thể.
4. Thiết kế **projection dạng cột** bằng `int[]`, `long[]`, `byte[]` từ danh sách bản ghi dễ hiểu ở biên.
5. Viết phép tính theo lô trên mảng nguyên thủy mà không để lộ buffer mutable hoặc bỏ qua bất biến dữ liệu.
6. Cân nhắc `IntStream`/`LongStream`, `BitSet`, dữ liệu thiếu, chỉ số ID, chia chunk và an toàn đồng thời.
7. Đặt benchmark công bằng với JMH, đo cả chi phí chuyển đổi, cấp phát và GC; không suy diễn tốc độ từ cú pháp.

> **Môi trường minh họa:** mã Java sử dụng các tính năng thông dụng từ **Java 17**, gồm `record`. Chi tiết layout object, compressed references, trình biên dịch JIT, vector hóa và tối ưu GC **phụ thuộc bản phân phối JVM, phiên bản, cờ chạy và phần cứng**. Các con số trong bài chỉ là payload lý thuyết hoặc ví dụ có ghi giả định; không phải kết quả đo thực tế.

## 1. Mảng nguyên thủy khác mảng đối tượng ở đâu?

Trong Java, các kiểu `byte`, `short`, `int`, `long`, `float`, `double`, `char` và `boolean` là **kiểu nguyên thủy** (*primitive types*). `Integer`, `Long`, `Double`... là các **lớp bao** (*wrapper classes*). Hai hệ kiểu có ngữ nghĩa khác nhau.

~~~java
int[] primitive = {10, 20, 30};
Integer[] boxed = {10, 20, 30};
List<Integer> list = new ArrayList<>();
list.add(10);
list.add(20);
list.add(30);
~~~

Ở cấp biểu diễn:

~~~text
int[] primitive
  ┌─────────────── một đối tượng mảng ───────────────┐
  │ header, length ... │ 10 │ 20 │ 30 │ ...          │
  └───────────────────────────────────────────────────┘
                         giá trị int nằm trực tiếp
                         trong vùng phần tử mảng

Integer[] boxed
  ┌──────────── một đối tượng mảng ──────────────────┐
  │ header, length ... │ ref │ ref │ ref │ ...       │
  └───────────────────────┬─────┬─────┬───────────────┘
                          │     │     │
                          ▼     ▼     ▼
                     Integer Integer Integer
                     value=10 value=20 value=30
                     (các đối tượng riêng hoặc được tái sử dụng)

ArrayList<Integer>
  ArrayList object ──► Object[] backing array ──► Integer objects
~~~

Mỗi mũi tên `ref` biểu thị một **tham chiếu** cần được sử dụng để lấy giá trị của đối tượng liên quan. Với `int[]`, phần tử số nằm trực tiếp tại vị trí tính được từ chỉ số trong vùng phần tử mảng; không phải lấy thêm đối tượng `Integer` cho từng giá trị.

**Không hiểu sơ đồ theo nghĩa JVM bắt buộc phát đúng hai lệnh load cho mọi phần tử `Integer[]`.** JIT, cache và các tối ưu có thể thay đổi chuỗi lệnh thực tế. Sơ đồ nói về **mô hình dữ liệu** mà chương trình phải duy trì, không phải kết quả disassembly cố định.

### Những điều chắc chắn và không chắc chắn

| Cấu trúc | Ngữ nghĩa Java bảo đảm | Không nên tự giả định |
| --- | --- | --- |
| `int[]` | Các phần tử `int`, giá trị mặc định `0`, không có phần tử `null` | Header mảng luôn đúng N byte trên mọi JVM |
| `long[]` | Mỗi phần tử là `long` 64 bit; truy cập bằng chỉ số | Mọi phép quét đều được auto-vectorize |
| `Integer[]` | Mỗi phần tử là tham chiếu `Integer` hoặc `null` | Mỗi phần tử chắc chắn là đối tượng mới riêng biệt |
| `List<Integer>` | API danh sách các `Integer`; generic không chấp nhận `int` làm type argument | Mọi implementation đều dùng cùng backing array |
| `ArrayList<Integer>` | Danh sách có thứ tự, thay đổi kích thước; dùng các tham chiếu đến phần tử | Capacity bằng size hoặc số byte bằng `int[]` |
| `int[][]` | Mảng mà mỗi phần tử là một tham chiếu đến một `int[]` hàng | Toàn bộ ma trận là một khối hai chiều liên tiếp |

**Đặc biệt:** `List<int>` không hợp lệ trong Java thông dụng: tham số kiểu generic là reference type, không phải primitive. Vì vậy nếu dùng collection chuẩn như `List<Integer>` để chứa nhiều số nguyên, sẽ xuất hiện ngữ nghĩa boxing ở ranh giới API, dù JVM đôi khi tối ưu được một số phép cấp phát.

## 2. Autoboxing và unboxing che giấu những bước nào?

Java có thể tự động chuyển `int` thành `Integer` (**boxing**) và chuyển `Integer` về `int` (**unboxing**) ở các ngữ cảnh cần thiết.

~~~java
List<Integer> values = new ArrayList<>();

int n = 42;
values.add(n);           // Boxing: tương đương về ngữ nghĩa với Integer.valueOf(n)
Integer object = values.get(0);
int copied = object;     // Unboxing: về ngữ nghĩa dùng intValue()
int total = copied + 5;  // Phép toán trên int
~~~

Cú pháp tiện dụng nhưng có ba vấn đề quan trọng.

### 2.1. Một phần tử có thể là null

~~~java
Integer[] boxed = new Integer[3];
int[] primitive = new int[3];

System.out.println(boxed[0]);     // null
System.out.println(primitive[0]); // 0

// int first = boxed[0];
// Nếu bỏ comment: ném NullPointerException khi unbox null.
~~~

`0` và “không có dữ liệu” không đồng nghĩa. Đổi `Integer[]` thành `int[]` có thể làm **mất thông tin nullability** nếu không thiết kế hợp đồng mới.

### 2.2. So sánh wrapper là so sánh tham chiếu nếu dùng ==

~~~java
Integer a = Integer.valueOf(1_000);
Integer b = Integer.valueOf(1_000);

System.out.println(a.equals(b));  // true: cùng giá trị
// Không dựa vào (a == b) để so sánh giá trị Integer.
~~~

`==` trên hai tham chiếu kiểm tra **cùng đối tượng**. Java yêu cầu một số trường hợp boxing giá trị nhỏ được tái sử dụng, và JVM có thể mở rộng caching tùy cấu hình. Kết quả `==` giữa các wrapper do đó không phải một hợp đồng so sánh giá trị đáng tin. Dùng `equals` với wrapper nếu cần so sánh giá trị, và xử lý `null` rõ ràng.

Với hai giá trị nguyên thủy `int`, `==` so sánh **giá trị số**. Đừng chuyển qua lại giữa wrapper và primitive mà không để ý các chuyển đổi kiểu và nullability.

### 2.3. Boxing có thể tạo thêm đối tượng

~~~java
List<Integer> oneMillion = new ArrayList<>();

for (int i = 0; i < 1_000_000; i++) {
    oneMillion.add(i); // Đưa int vào List<Integer>, xảy ra boxing về ngữ nghĩa.
}
~~~

Nhiều giá trị ở ví dụ không nằm trong phạm vi wrapper cache thông thường, nên chương trình có thể phải tạo rất nhiều đối tượng. Điều này làm tăng lượng heap sống, số object mà GC phải theo dõi và khả năng phát sinh truy cập gián tiếp.

Nhưng câu “mỗi phép boxing luôn cấp phát một object mới” cũng **sai**:

- Một số giá trị wrapper có thể được cache/tái sử dụng.
- JIT có thể thực hiện **escape analysis** và loại bỏ hoặc gom một số cấp phát khi chúng không thoát khỏi phạm vi có thể chứng minh.
- Cách tối ưu phụ thuộc JVM, mã máy và việc đối tượng có thực sự phải sống để được truy cập sau đó hay không.

Với `ArrayList<Integer>` chứa một triệu phần tử sống qua nhiều lượt đọc, không được mặc định rằng JIT sẽ làm toàn bộ wrapper biến mất. Hãy đo allocation/GC thay vì kết luận từ một dòng mã nguồn.

## 3. Vì sao bố trí bộ nhớ và tính cục bộ thay đổi?

Khi CPU xử lý một vòng lặp trên `int[]`, địa chỉ phần tử tiếp theo thường được tính bằng địa chỉ phần tử đầu và bước nhảy theo kích thước kiểu `int`. Các giá trị nằm liên tiếp trong vùng phần tử. Điều này tạo điều kiện cho **spatial locality** và các mẫu truy cập tuần tự.

Với `Integer[]`, mảng chứa liên tiếp **tham chiếu**; những đối tượng wrapper mà chúng trỏ tới không có bảo đảm nằm liền nhau. Một vòng lặp có thể cần tải tham chiếu rồi lấy trường `value` của đối tượng tương ứng.

~~~java
static long sumIntArray(int[] data) {
    long result = 0;
    for (int i = 0; i < data.length; i++) {
        result += data[i];
    }
    return result;
}

static long sumIntegerArray(Integer[] data) {
    long result = 0;
    for (int i = 0; i < data.length; i++) {
        result += data[i]; // Unboxing; có thể NPE khi phần tử null.
    }
    return result;
}
~~~

Hai hàm có cùng mục tiêu tính tổng nếu `Integer[]` không chứa null và cùng giá trị số. Tuy nhiên, **đường đi dữ liệu** khác nhau:

| Vấn đề | `int[]` | `Integer[]` |
| --- | --- | --- |
| Vùng phần tử | Giá trị `int` | Tham chiếu |
| Phần tử `null` | Không thể | Có thể |
| Truy cập giá trị | Theo chỉ số vào mảng giá trị | Theo chỉ số rồi tới đối tượng wrapper |
| Số object sống | Chủ yếu là đối tượng mảng | Mảng cùng các wrapper đang được tham chiếu |
| GC phải theo dõi | Vùng mảng và tham chiếu tới nó | Mảng tham chiếu và các wrapper liên quan |
| Tính cục bộ | Các `int` liên tiếp | Tham chiếu liên tiếp, giá trị có thể phân tán |
| Mức độ thuận lợi cho một số vector hóa | Thường thuận lợi hơn | Thường khó hơn do gián tiếp/unboxing |

**Không phải mỗi lần `data[i]` là một lần đọc DRAM.** Dữ liệu có thể nằm trong thanh ghi hoặc cache, và JIT có thể loại bỏ một số kiểm tra chỉ số khi chứng minh hợp lệ. Sự khác biệt về locality càng có ý nghĩa khi tập dữ liệu lớn và đường xử lý quét nhiều lần; với tập rất nhỏ, nó có thể không đáng kể.

### Cache line và working set

Trên nhiều CPU, cache line thường là **64 byte**. Với giả định đó, phần tử `int` có payload 4 byte nên một line 64 byte có chỗ cho **16 giá trị `int`** liên tiếp nếu căn chỉnh thuận lợi. Một line chỉ chứa tham chiếu của `Integer[]` **không đồng thời đảm bảo** đã chứa các đối tượng wrapper ở nơi khác.

Khái niệm **working set** là lượng dữ liệu chương trình thực sự cần trong một giai đoạn. Với phép tính tổng trên triệu số, `int[]` tập trung phần tử số trong một vùng dễ quét; mảng boxed giữ thêm tham chiếu và các wrapper, có thể làm working set lớn hơn và tăng áp lực lên các mức cache.

Các chi tiết như TLB, prefetch, cache replacement, compressed object pointers và loại GC đều có thể ảnh hưởng; không thể suy trực tiếp rằng dùng mảng nguyên thủy sẽ nhanh hơn chính xác một tỷ lệ cố định.

## 4. Ước lượng dung lượng: payload khác tổng kích thước heap

Giả sử một triệu phần tử `int`:

\[
1{,}000{,}000 \times 4\ \text{byte}
= 4{,}000{,}000\ \text{byte}
\approx 3{,}81\ \text{MiB}.
\]

Đây là **payload số** của `int[]`. Đối tượng mảng còn có header, length, alignment và chi phí quản lý khác tùy JVM.

Với một triệu phần tử `long`:

\[
1{,}000{,}000 \times 8\ \text{byte}
= 8{,}000{,}000\ \text{byte}
\approx 7{,}63\ \text{MiB}.
\]

Với `Integer[]`, vùng phần tử là **một triệu tham chiếu**. Trên một cấu hình HotSpot có **compressed object references**, tham chiếu có thể chiếm 4 byte; trên cấu hình khác chúng có thể chiếm 8 byte. Như vậy, **riêng phần tử tham chiếu** có thể là khoảng 4 hoặc 8 triệu byte, **chưa tính** những đối tượng `Integer` được tham chiếu.

Từng wrapper có header, trường giá trị và alignment. Kích thước chính xác thay đổi theo runtime và có thể có caching/tái sử dụng; không nên khẳng định “mỗi Integer luôn là 16 byte” như một quy tắc ngôn ngữ. Một phép đo heap đúng cần công cụ và cấu hình JVM cụ thể.

`ArrayList<Integer>` còn có:

- Bản thân đối tượng `ArrayList`.
- Một backing array `Object[]` với **capacity** có thể lớn hơn `size`.
- Các tham chiếu và đối tượng wrapper của các phần tử còn sống.
- Các object/array trung gian nếu chương trình thường xuyên sao chép hoặc biến đổi danh sách.

### Bảng số học payload

| Cấu trúc / trường | Giả định | Payload phần tử, 1 triệu giá trị |
| --- | --- | ---: |
| `int[]` | 4 byte/giá trị | 4.000.000 byte |
| `long[]` | 8 byte/giá trị | 8.000.000 byte |
| `double[]` | 8 byte/giá trị | 8.000.000 byte |
| `byte[]` | 1 byte/giá trị | 1.000.000 byte |
| `Integer[]` | 4 byte/tham chiếu khi compressed | 4.000.000 byte **chỉ riêng tham chiếu** |
| `Integer[]` | 8 byte/tham chiếu khi không compressed | 8.000.000 byte **chỉ riêng tham chiếu** |

Bảng **không cộng** object headers và wrapper; đây không phải phép so sánh dung lượng heap đo được. Dù dùng `int[]`, nếu mỗi giá trị còn được bọc trong một object khác hoặc được sao chép thêm vào nhiều vùng, tổng bộ nhớ ứng dụng vẫn có thể lớn.

## 5. Bài toán thực tế: doanh thu từ giao dịch đã thanh toán

Ta thiết kế một chức năng tính giá trị giao dịch đã thanh toán. Mỗi giao dịch có:

- `purchaseId`: ID ổn định.
- `sku`: mã sản phẩm, được dùng trong màn hình chi tiết, không cần khi tính tổng.
- `quantity`: số lượng nguyên dương.
- `unitPriceVnd`: giá theo đơn vị VND, dùng kiểu `long`.
- `paid`: đã thanh toán hay chưa.

Quy tắc của ví dụ:

\[
\text{paidValueVnd}
=
\sum_{\text{giao dịch paid}}
\text{quantity}\times\text{unitPriceVnd}.
\]

Giá trị này là **chỉ số tổng đơn giản** trong ví dụ; không bao gồm giảm giá, thuế, hoàn tiền hay các điều kiện ghi nhận doanh thu thực tế.

Chúng ta giữ một bản ghi dễ hiểu cho ranh giới nghiệp vụ và thêm **projection dạng cột** cho đường quét nhiều dữ liệu:

~~~mermaid
flowchart LR
    A["Dữ liệu vào / List<Purchase>"] --> V["Kiểm tra hợp đồng"]
    V --> B["Purchase record bất biến"]
    B --> C["Chiếu thành PurchaseColumns"]
    C --> D["int[] quantity"]
    C --> E["long[] unitPrice"]
    C --> F["byte[] paid"]
    C --> G["long[] purchaseId"]
    D --> H["Hàm tính tổng theo batch"]
    E --> H
    F --> H
    B --> I["Truy vấn chi tiết dùng sku/metadata"]
~~~

Một `Purchase` dưới dạng record Java không đồng nghĩa wrapper `Integer`: các trường `int`, `long`, `boolean` trong record vẫn là kiểu nguyên thủy. **Tuy vậy**, một `List<Purchase>` chứa các **tham chiếu đến object record**. Nó có thể có truy cập gián tiếp và nhiều object hơn projection cột. Chúng ta phải phân biệt **object/record indirection** với **wrapper boxing**; đó là hai vấn đề liên quan nhưng không giống nhau.

### Chương trình Java 17 hoàn chỉnh

Ví dụ sau độc lập, có thể lưu thành `PrimitivePurchaseExample.java` và chạy trên môi trường Java 17+ đã được cấu hình:

~~~java
import java.util.List;
import java.util.Objects;

public final class PrimitivePurchaseExample {

    // Bên trong projection, 1 byte biểu diễn cờ paid.
    private static final byte NOT_PAID = 0;
    private static final byte PAID = 1;

    // Record là mô hình đọc/ghi miền nghiệp vụ; không dùng wrapper số.
    record Purchase(
        long purchaseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        boolean paid
    ) {
        Purchase {
            if (purchaseId <= 0) {
                throw new IllegalArgumentException("purchaseId không hợp lệ");
            }
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("SKU không hợp lệ");
            }
            if (quantity <= 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException("Số lượng/giá không hợp lệ");
            }
        }
    }

    static long sumPaidRows(List<Purchase> purchases) {
        long total = 0L;

        for (Purchase purchase : purchases) {
            Objects.requireNonNull(purchase, "purchase");
            if (!purchase.paid()) continue;

            long lineTotal = Math.multiplyExact(
                (long) purchase.quantity(),
                purchase.unitPriceVnd()
            );
            total = Math.addExact(total, lineTotal);
        }
        return total;
    }

    // Projection có owner rõ: tự cấp các mảng, không trả tham chiếu mutable.
    static final class PurchaseColumns {
        private final long[] ids;
        private final int[] quantities;
        private final long[] pricesVnd;
        private final byte[] paidFlags;

        private PurchaseColumns(
            long[] ids,
            int[] quantities,
            long[] pricesVnd,
            byte[] paidFlags
        ) {
            this.ids = ids;
            this.quantities = quantities;
            this.pricesVnd = pricesVnd;
            this.paidFlags = paidFlags;
        }

        static PurchaseColumns from(List<Purchase> purchases) {
            Objects.requireNonNull(purchases, "purchases");

            int n = purchases.size();
            long[] ids = new long[n];
            int[] quantities = new int[n];
            long[] pricesVnd = new long[n];
            byte[] paidFlags = new byte[n];

            for (int i = 0; i < n; i++) {
                Purchase p = Objects.requireNonNull(
                    purchases.get(i), "purchase"
                );

                ids[i] = p.purchaseId();
                quantities[i] = p.quantity();
                pricesVnd[i] = p.unitPriceVnd();
                paidFlags[i] = p.paid() ? PAID : NOT_PAID;
            }

            return new PurchaseColumns(ids, quantities, pricesVnd, paidFlags);
        }

        int size() {
            return quantities.length;
        }

        long sumPaidVnd() {
            long total = 0L;

            for (int i = 0; i < quantities.length; i++) {
                if (paidFlags[i] != PAID) continue;

                long lineTotal = Math.multiplyExact(
                    (long) quantities[i], pricesVnd[i]
                );
                total = Math.addExact(total, lineTotal);
            }

            return total;
        }

        // Nếu cần cung cấp ID cho bên ngoài: trả bản sao.
        long[] copyPurchaseIds() {
            return ids.clone();
        }
    }

    public static void main(String[] args) {
        List<Purchase> source = List.of(
            new Purchase(101, "P-01", 2, 150_000L, true),
            new Purchase(102, "P-02", 1, 80_000L, false),
            new Purchase(103, "P-03", 3, 100_000L, true),
            new Purchase(104, "P-04", 1, 50_000L, true)
        );

        long fromRows = sumPaidRows(source);
        PurchaseColumns columns = PurchaseColumns.from(source);
        long fromColumns = columns.sumPaidVnd();

        System.out.println(fromRows);     // 650000
        System.out.println(fromColumns);  // 650000
        System.out.println(columns.size()); // 4

        if (fromRows != fromColumns) {
            throw new AssertionError("Hai biểu diễn cho kết quả khác nhau");
        }
    }
}
~~~

**Kết quả tính tay:**

- Giao dịch 101: `2 × 150.000 = 300.000 VND`.
- Giao dịch 102: chưa thanh toán, không tính.
- Giao dịch 103: `3 × 100.000 = 300.000 VND`.
- Giao dịch 104: `1 × 50.000 = 50.000 VND`.
- **Tổng: 650.000 VND.**

### Những hợp đồng được thể hiện trong mã

1. `Purchase` có các trường `int`, `long`, `boolean`; không cần tạo riêng `Integer` hay `Long` cho mỗi thuộc tính.
2. `PurchaseColumns.from` tạo buffer mới, không mượn một mảng mutable từ caller. Không trả raw array qua getter.
3. Các cột `ids[i]`, `quantities[i]`, `pricesVnd[i]`, `paidFlags[i]` thuộc **cùng một giao dịch**. Sắp xếp riêng một cột sẽ phá ngữ nghĩa.
4. Vòng lặp tính tổng **không cần đọc `ids` hoặc `sku`**. Cột ID giữ để truy vết nếu có nhu cầu, còn SKU ở biểu diễn nguồn phục vụ truy vấn chi tiết.
5. `Math.multiplyExact` và `Math.addExact` kiểm tra **tràn `long`**. Kết quả tràn không bị âm thầm vòng về số âm như phép cộng/nhân `long` thông thường.
6. Projection là **dữ liệu dẫn xuất** từ danh sách nguồn: nếu trạng thái thanh toán hoặc số lượng thay đổi, phải cập nhật projection theo phiên bản hoặc tạo lại từ snapshot đúng.

Đoạn demo dùng dữ liệu tự tạo đáng tin cậy. Ở API thực, parser phải kiểm tra định dạng, ID trùng, quyền truy cập, kiểu số và phiên bản trước khi tạo record hoặc ghi database. Bảo đảm tính hợp lệ của từng `Purchase` không tự đảm bảo rằng **mọi `purchaseId` trong một danh sách là duy nhất**.

## 6. AoS và SoA: tách bố trí dữ liệu khỏi ngữ nghĩa miền

Bài toán trên thể hiện hai cách biểu diễn:

- **Array of Structures (AoS) ở cấp logic:** `List<Purchase>`, mỗi phần tử mô tả đầy đủ một giao dịch với mọi thuộc tính.
- **Structure of Arrays (SoA):** các cột `int[]`, `long[]` và `byte[]` của `PurchaseColumns`, mỗi cột gom cùng một trường của các giao dịch.

~~~text
Bản ghi logic:
  Purchase(101, "P-01", qty=2, price=150000, paid=true)
  Purchase(102, "P-02", qty=1, price=80000, paid=false)
  Purchase(103, "P-03", qty=3, price=100000, paid=true)

Biểu diễn cột:
  id:        [101, 102, 103]
  quantity:  [  2,   1,   3]
  price:     [150000, 80000, 100000]
  paidFlag:  [  1,   0,   1]
~~~

Lợi ích có thể xuất hiện khi một tác vụ chỉ cần quét `quantity`, `unitPriceVnd` và `paid` trên lượng lớn giao dịch. Không cần đi qua tham chiếu object để đọc từng trường số; các phần tử cùng cột ở gần nhau.

Nhưng SoA cũng có **chi phí và rủi ro**:

| Khía cạnh | Dạng record/List | Dạng cột nguyên thủy |
| --- | --- | --- |
| Đọc đầy đủ một giao dịch | Trực tiếp theo object | Phải lấy nhiều cột cùng chỉ số, có thể cần nối metadata |
| Quét một vài trường | Có thể đi qua nhiều tham chiếu | Thường thuận lợi cho quét tuần tự |
| Thêm/xóa hàng | API collection thuận tiện hơn | Phải cập nhật nhiều cột và mapping |
| Dữ liệu nguồn thay đổi | Có thể tạo record mới | Phải xây lại/cập nhật projection |
| Quyền sở hữu | Record bất biến nông; List có thể mutable | Mảng mặc định mutable; cần owner rõ |
| Bộ nhớ | Object và references; tùy JVM | Payload phần tử có kích thước cố định và liên tiếp |
| Tự động vector hóa | Không thể suy chỉ từ dạng mã | Dữ liệu số đồng nhất thường thuận lợi hơn, không bảo đảm |

Trong Java, **mảng record/object không phải một mảng C struct liên tiếp**. `Purchase[]` là mảng các tham chiếu đến object `Purchase`. Bản thân các trường primitive của một record được lưu trong object đó theo cách JVM quyết định; khác với việc boxing từng trường thành `Integer`. Đây là phân biệt quan trọng để không đánh đồng **AoS object**, **boxed values** và **SoA primitive arrays**.

### Payload của projection mẫu

Với một triệu giao dịch và bốn cột trong ví dụ:

\[
\begin{aligned}
\text{ids: } &1{,}000{,}000\times8 = 8{,}000{,}000\ \text{B}\\
\text{quantities: } &1{,}000{,}000\times4 = 4{,}000{,}000\ \text{B}\\
\text{prices: } &1{,}000{,}000\times8 = 8{,}000{,}000\ \text{B}\\
\text{paidFlags: } &1{,}000{,}000\times1 = 1{,}000{,}000\ \text{B}
\end{aligned}
\]

Tổng payload là **21.000.000 byte**, khoảng **20,03 MiB**. Chưa tính array headers, metadata ở nguồn, đối tượng `Purchase`, GC hay các bản sao. Khi tính tổng, hàm `sumPaidVnd` **không quét cột ID**, nên payload được giữ trong projection không đồng nghĩa mọi byte đều phải được đọc trong mỗi lượt.

Đừng tự suy ra tốc độ tăng `S/H` lần từ việc giảm kích thước bản ghi. JVM JIT, cache, băng thông, số phép tính và chi phí dựng projection đều ảnh hưởng.

## 7. Khi nào mảng nguyên thủy thực sự tránh boxing?

Dùng mảng nguyên thủy nghĩa là **các phần tử trong mảng** không bị boxing. Nhưng một pipeline có thể boxing ở những lớp khác.

~~~java
int[] values = {10, 20, 30};

// Không boxing từng phần tử khi truy cập trực tiếp:
long total = 0;
for (int value : values) {
    total += value;
}

// Khi đưa giá trị qua API generic:
// List<Integer> list = Arrays.stream(values).boxed().toList();
// boxed() tạo luồng Integer về mặt ngữ nghĩa.
~~~

Một vài dấu hiệu cần kiểm tra:

- `Map<Integer, Something>`, `Set<Long>` hoặc `List<Double>` dùng **wrapper làm phần tử hoặc khóa**; có thể boxing khi thêm/tra cứu.
- `Stream<Integer>` là stream đối tượng; `IntStream`, `LongStream`, `DoubleStream` chuyên cho các primitive tương ứng.
- `Comparator<Integer>`, `Function<Integer,...>` và các API generic có thể yêu cầu wrapper; các giao diện primitive-specialized như `IntPredicate`, `IntUnaryOperator` hoặc `ToLongFunction<T>` có thể giảm boxing trong một số đường xử lý.
- `Object[]` không thể chứa trực tiếp các giá trị `int` dưới dạng phần tử primitive; nếu thêm một số nguyên thì phải có object tương ứng.
- `Map` hoặc tập ID dùng wrapper ở **bước validation hiếm** có thể chấp nhận được, ngay cả khi vòng lặp nóng dùng mảng nguyên thủy.

**Tối ưu có chọn lọc:** không nhất thiết thay mọi `List<Integer>` thành `int[]`. Hãy tìm những đoạn chạy thường xuyên, nhiều phần tử, có allocation/GC hoặc gián tiếp đáng kể, và chỉ thay ở nơi lợi ích đo được xứng đáng.

## 8. Streams nguyên thủy: IntStream, LongStream và boxing trở lại

Java Stream API có những lớp chuyên cho dữ liệu nguyên thủy:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;

int[] values = {1, 2, 3, 4};

long sumLoop = 0;
for (int value : values) {
    sumLoop += value;
}

long sumPrimitiveStream = Arrays.stream(values)
    .asLongStream()
    .sum();

long sumIndexed = IntStream.range(0, values.length)
    .mapToLong(i -> values[i])
    .sum();

List<Integer> boxed = Arrays.stream(values)
    .boxed()
    .toList(); // Java 16+

System.out.println(sumLoop);            // 10
System.out.println(sumPrimitiveStream); // 10
System.out.println(sumIndexed);         // 10
System.out.println(boxed);              // [1, 2, 3, 4]
~~~

`IntStream`/`LongStream` thể hiện các phần tử nguyên thủy trong pipeline theo hợp đồng, thay vì buộc mọi phần tử trở thành `Integer`/`Long`. Nhưng:

- `.boxed()` **chuyển sang stream wrapper**.
- `Stream<Integer>.map(...)` có thể tạo hoặc dùng lại wrapper tùy biến đổi.
- Sử dụng lambda, pipeline và iterator có overhead riêng; không nên mặc định `IntStream` luôn nhanh hơn một vòng `for` đã tối ưu.
- `IntStream.sum()` trả `int` và có thể **tràn số nguyên**. Nếu tổng có thể vượt miền `int`, dùng `.asLongStream().sum()` hoặc `.mapToLong(...)`; nếu có thể vượt `long` thì phải chọn cách biểu diễn khác.
- `parallel()` không phải “tăng tốc miễn phí”: cần phân vùng hợp lý, phép giảm hợp lệ, đo overhead và hiểu môi trường thread pool.

Các method `sum()` trên số nguyên và phép giảm song song cũng cần hợp đồng tràn số. Với số thực, đổi thứ tự giảm có thể làm khác kết quả vì phép cộng IEEE 754 không kết hợp tuyệt đối.

**Khuyến nghị kỹ thuật:** dùng vòng `for` rõ ràng làm baseline đáng tin, sau đó so sánh với primitive stream nếu API thuận tiện hoặc đặc tính workload cho thấy lợi ích.

## 9. Tránh mất ngữ nghĩa khi thay wrapper bằng primitive

Một sai lầm nghiêm trọng là coi việc chuyển từ `Integer[]` sang `int[]` chỉ là vấn đề đổi kiểu.

### 9.1. Null và giá trị mặc định

Trong nhiều hệ thống, `Integer null` nghĩa là “chưa có dữ liệu”, còn `0` là một giá trị thật. Không được thay toàn bộ `null` bằng `0` nếu hợp đồng chưa cho phép.

Có thể tách **giá trị** và **sự hiện diện**:

~~~java
import java.util.BitSet;

int[] temperatureTenths = {235, 0, 241, 0};
BitSet present = new BitSet(temperatureTenths.length);

present.set(0);
present.set(2);

for (int i = 0; i < temperatureTenths.length; i++) {
    if (!present.get(i)) {
        System.out.println("missing");
    } else {
        System.out.println(temperatureTenths[i] / 10.0);
    }
}
// 23.5, missing, 24.1, missing
~~~

`BitSet` có thể mã hóa trạng thái hiện diện hiệu quả khi nhiều cờ được quản lý; nhưng nó cũng có object và chi phí thao tác riêng. `boolean[]` hoặc `byte[]` là những lựa chọn khác tùy mẫu truy cập. Không giả định `boolean[]` trong mọi JVM luôn chiếm chính xác một byte phần tử, vì biểu diễn vật lý của nó phụ thuộc implementation.

### 9.2. Giới hạn miền và tràn số

Ví dụ mã sản phẩm có thể lớn hơn `Integer.MAX_VALUE`: nếu đưa vào `int[]` sẽ không còn hợp lệ. Giá tiền có thể vượt `int` nhưng nằm trong `long`. Lựa chọn kiểu phải dựa trên **đơn vị và miền giá trị**, không chỉ khả năng tiết kiệm byte.

~~~java
int a = 2_000_000_000;
int b = 2;

// int overflowed = a * b; // Tràn int, không tự ném exception.
long correct = (long) a * b;
System.out.println(correct); // 4000000000

long checked = Math.multiplyExact((long) a, b);
System.out.println(checked); // 4000000000
~~~

Ép sang `long` **trước phép nhân**. Câu lệnh `(long) (a * b)` là quá muộn vì phép nhân `int` có thể đã tràn.

### 9.3. Mã ID, thứ tự và cột phải thẳng hàng

Với SoA, `ids[i]`, `quantities[i]` và `prices[i]` phải thuộc **cùng giao dịch**. Nếu lọc một cột rồi giữ nguyên các cột còn lại, phép tính có thể cho tổng số hợp lệ nhưng gán nhầm cho khách hàng khác.

Nếu danh tính là chuỗi, có thể vẫn giữ `String[] ids` hoặc một bảng từ ID sang chỉ số, còn đường quét nóng chỉ dùng các cột nguyên thủy. Khi có `Map<String, Integer>`, phần chỉ số lưu dạng `Integer` có boxing ở **đường tra ID**; điều đó có thể hoàn toàn hợp lý nếu phần nóng là quét số liên tục, không phải tra ID từng phần tử.

## 10. Quyền sở hữu mảng: final không có nghĩa phần tử bất biến

Trong Java:

~~~java
final int[] numbers = {1, 2, 3};
numbers[0] = 99; // Hợp lệ: final ngăn đổi tham chiếu, không khóa phần tử.
~~~

`private final int[] data` cũng không tự bảo đảm bất biến nếu có một method trả raw array hoặc constructor giữ mảng mutable từ caller.

~~~java
final class UnsafeSeries {
    private final int[] values;

    UnsafeSeries(int[] values) {
        this.values = values; // Giữ alias đến mảng của caller.
    }

    int[] values() {
        return values;        // Rò rỉ alias mutable.
    }
}
~~~

Caller có thể thay phần tử trước hoặc sau khi trao cho class này, làm hỏng một snapshot mà reader tưởng là bất biến.

Một ranh giới an toàn hơn:

~~~java
final class IntSeries {
    private final int[] values;

    IntSeries(int[] source) {
        this.values = source.clone(); // Không giữ alias đầu vào.
    }

    int size() {
        return values.length;
    }

    int get(int index) {
        return values[index];
    }

    int[] copyValues() {
        return values.clone(); // Không trả buffer nội bộ.
    }

    long sum() {
        long total = 0;
        for (int value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }
}
~~~

Đối tượng `IntSeries` quản lý một mảng mutable bên trong nhưng **không công bố quyền ghi** qua API. Với điều kiện không có đường ghi khác, reader có thể dùng nó như một giá trị ổn định. Đó là **bất biến theo hợp đồng**, không phải Java biến mảng thành kiểu immutable.

Các lựa chọn hợp lệ khác:

- **Owner độc quyền** được phép sửa `int[]` tại chỗ trong một pha xử lý, sau đó công bố kết quả.
- **Copy-on-write** khi cần giữ snapshot cũ.
- **Double buffering** với một mảng đọc và một mảng ghi, hoán đổi sau barrier.
- **View chỉ đọc qua API** mà không cung cấp raw array.

Sao chép mảng có chi phí `O(n)`, nên không phải getter nào cũng cần trả bản sao nếu module có thể bảo vệ owner bằng kiến trúc rõ ràng. Nhưng nếu qua ranh giới không tin cậy, không được đánh đổi hợp đồng snapshot chỉ để tránh clone.

## 11. Chuyển đổi từ List sang mảng: chi phí không biến mất

Nếu dữ liệu ban đầu đến từ ORM, JSON hoặc API dưới dạng `List<Purchase>`, tạo cột nguyên thủy cần:

1. Duyệt các object ở nguồn.
2. Kiểm tra điều kiện nghiệp vụ và kiểu số.
3. Cấp phát các mảng.
4. Sao chép các trường cần dùng.
5. Thiết lập quan hệ `ID ↔ slot` nếu cần.
6. Quản lý vòng đời dữ liệu nguồn và projection.

Mô hình chi phí sơ bộ:

\[
T_{\text{record}}
\approx K \times T_{\text{scan-records}}
\]

\[
T_{\text{columns}}
\approx T_{\text{convert}}
+ K \times T_{\text{scan-columns}}
+ T_{\text{refresh}}.
\]

Trong đó `K` là số lượt quét **cùng một snapshot**, còn `T_refresh` là chi phí làm mới nếu nguồn thay đổi. Hai biểu thức chỉ là mô hình lập giả thuyết: các chi phí còn phụ thuộc GC, cache, độ rộng bản ghi và số truy vấn cold.

Nếu `K = 1`, việc dựng SoA có thể tốn hơn chạy thẳng một vòng lặp trên `List<Purchase>`. Nếu `K` rất lớn và mỗi lượt chỉ đọc vài trường, mảng nguyên thủy có cơ hội hoàn vốn. Nếu nguồn vốn đã có dạng cột hoặc được sinh trực tiếp vào `long[]`/`int[]`, chi phí chuyển đổi có thể không xuất hiện.

### Đếm số lượt là chưa đủ

Hai phép quét đều có độ phức tạp `O(n)`, nhưng:

- Một phép quét có thể phải đi qua nhiều object và tham chiếu.
- Một phép quét khác đọc hai hoặc ba cột số liên tiếp.
- Các phép kiểm tra null, virtual call, bound check hoặc phân nhánh có thể thay đổi đường xử lý.
- JIT có thể inline, loại bỏ bound check hoặc vector hóa trong một số trường hợp.
- Bộ đệm có thể vừa cache hoặc vượt cache.

Vì vậy cần đo **toàn bộ pipeline**, không chỉ số vòng lặp nguồn.

## 12. Mảng một chiều, nhiều chiều và bố trí phẳng

Trong Java, `int[][]` là **mảng các tham chiếu đến mảng con**, không phải một ma trận chữ nhật luôn nằm trong một khối số nguyên liên tiếp.

~~~java
int[][] matrix = new int[3][4];

matrix[0][0] = 7;
// Các hàng matrix[0], matrix[1], matrix[2]
// là các đối tượng int[] riêng.
~~~

Nếu tác vụ cần quét mọi phần tử theo thứ tự và shape không thay đổi, có thể lưu dạng phẳng:

~~~java
final class FlatIntGrid {
    private final int rows;
    private final int cols;
    private final int[] values;

    FlatIntGrid(int rows, int cols) {
        if (rows <= 0 || cols <= 0) {
            throw new IllegalArgumentException("Kích thước không hợp lệ");
        }
        this.rows = rows;
        this.cols = cols;
        this.values = new int[Math.multiplyExact(rows, cols)];
    }

    private int index(int row, int col) {
        if (row < 0 || row >= rows || col < 0 || col >= cols) {
            throw new IndexOutOfBoundsException();
        }
        return row * cols + col;
    }

    void set(int row, int col, int value) {
        values[index(row, col)] = value;
    }

    int get(int row, int col) {
        return values[index(row, col)];
    }
}
~~~

Dạng phẳng làm rõ thứ tự hàng (*row-major*) và vị trí số liên tiếp, nhưng phải tự quản lý công thức chỉ số, biên mảng và kiểu dữ liệu. Với ma trận rất thưa (sparse), cấp `rows × cols` phần tử có thể lãng phí; hãy cân nhắc cấu trúc sparse thay vì ép mọi thứ thành mảng dày.

**Không biến “mảng phẳng tốt cho locality” thành quy luật cho mọi phép tính.** Một thuật toán đọc theo cột trên dữ liệu row-major có bước nhảy lớn; cần chọn layout theo mẫu truy cập thực tế.

## 13. Xử lý đồng thời: cục bộ trước, giảm tổng sau

Mảng nguyên thủy có thể phục vụ xử lý theo chunk. Một cách an toàn về quyền sở hữu:

- Chia dữ liệu thành các khoảng chỉ số **không chồng lấn** hoặc chỉ cho worker **đọc** chung một snapshot ổn định.
- Mỗi worker dùng **biến tổng cục bộ**.
- Sau khi worker hoàn tất, thread điều phối thu kết quả và tổng hợp.
- Không cho nhiều worker sửa cùng một ô tích lũy nếu chưa có cơ chế đồng bộ đúng.

Ví dụ minh họa với `ExecutorService`; các `Future<Long>` có thể boxing **một kết quả mỗi chunk**, khác với boxing từng phần tử trong một triệu giá trị:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

static long parallelSum(
    int[] values,
    int workerCount,
    ExecutorService executor
) throws InterruptedException, ExecutionException {
    if (workerCount <= 0) {
        throw new IllegalArgumentException("workerCount phải dương");
    }

    // Làm tròn lên mà không dùng (n + workerCount - 1)
    // để tránh overflow khi n rất lớn.
    int n = values.length;
    int chunkSize = Math.max(
        1, n / workerCount + (n % workerCount == 0 ? 0 : 1)
    );

    List<Future<Long>> tasks = new ArrayList<>();

    for (int from = 0; from < n;) {
        final int begin = from;
        final int end = (int) Math.min((long) n, (long) begin + chunkSize);
        tasks.add(executor.submit(() -> {
            long subtotal = 0L;
            for (int i = begin; i < end; i++) {
                subtotal += values[i];
            }
            return subtotal;
        }));
        from = end;
    }

    long total = 0L;
    for (Future<Long> task : tasks) {
        total = Math.addExact(total, task.get());
    }
    return total;
}
~~~

Đoạn code là **method để đặt trong một class Java**, không phải chương trình độc lập. `ExecutorService` do caller tạo và đóng sau khi dùng; không tạo pool mới cho mỗi phép cộng. Vì các `Future` hoàn tất trước khi được `get`, thread điều phối có ranh giới đồng bộ/visibility phù hợp. Nhưng **nguồn `values` phải không bị sửa đồng thời** trong lúc các tác vụ đọc; mảng `final` hoặc chỉ đọc theo ý định mà vẫn bị alias khác ghi sẽ phá giả định.

Với mảng nhỏ, overhead submit/khởi động task, tạo `Future` và giảm tổng có thể lớn hơn lợi ích. Với mảng rất lớn, chương trình có thể bị giới hạn bởi băng thông bộ nhớ, nên số worker lớn chưa chắc làm nhanh hơn. Thêm một tầng song song còn phải tuân thủ kích thước chunk, fairness và số lõi/worker pool thực.

### Nếu nhiều worker cùng ghi mảng

Chỉ số không chồng lấn là một điều kiện hữu ích, nhưng cần xét cả tài nguyên dùng chung, thứ tự công bố và Java Memory Model. Không nên cho các worker viết `position[i]` và đọc cùng vị trí từ worker khác trong lúc chưa có quan hệ **happens-before** rõ ràng. Kết quả cục bộ rồi merge ở một owner thường dễ kiểm tra hơn.

Nếu nhiều worker đồng thời cập nhật cùng bộ đếm hoặc cùng một ô mảng, cần cơ chế phù hợp như lock, atomic, reduction theo thread hoặc phân chia quyền ghi. `volatile` ở tham chiếu mảng không làm từng phần tử `int[]` tự động thành atomic counter.

## 14. JIT, GC, SIMD: cơ hội và giới hạn của Java

### JIT có thể giúp gì?

JVM hiện đại thường dùng biên dịch JIT để tối ưu những phương thức được gọi nhiều:

- **Inlining:** giảm chi phí lời gọi ở các phương thức nhỏ trong những trường hợp phù hợp.
- **Escape analysis / scalar replacement:** đôi khi loại bỏ allocation của object không cần tồn tại độc lập.
- **Bounds-check elimination:** loại bỏ một số kiểm tra chỉ số nếu có đủ điều kiện chứng minh.
- **Loop optimization / unrolling:** thay hình thức vòng lặp.
- **Auto-vectorization:** trên một số JVM/kiến trúc và mẫu truy cập, có thể dùng phép toán vector, nhưng không được bảo đảm.

Mảng nguyên thủy tạo ra một biểu diễn dễ đoán cho phép quét số, nhưng **chỉ đổi `Integer[]` thành `int[]` không tự tạo ra lệnh SIMD**. Trình biên dịch còn phải tôn trọng phụ thuộc dữ liệu, khả năng tràn số, ngữ nghĩa floating-point và nhánh.

### GC có thể giúp hoặc làm sai phép đo

Nếu cách cũ tạo nhiều wrapper có tuổi đời ngắn, GC có thể xử lý chúng hiệu quả trong một số tình huống; nếu wrapper còn sống và nhiều tham chiếu, heap và tracing overhead có thể lớn hơn.

Mảng primitive không bị GC quét **từng phần tử như tham chiếu object** vì phần tử không phải tham chiếu. Nhưng **đối tượng mảng vẫn được cấp phát trên heap và quản lý bởi GC**. Nếu chương trình liên tục tạo những mảng rất lớn rồi bỏ, allocation/GC vẫn có thể trở thành vấn đề.

Không nên khẳng định “mảng nguyên thủy không bị GC” hoặc “JVM lúc nào cũng cấp phát wrapper” như kết luận phổ quát.

### Dữ liệu gần CPU và mô hình ECS

Trong **Entity–Component–System (ECS)**, một `MovementSystem` có thể lưu `x[]`, `y[]`, `vx[]`, `vy[]` là các mảng `float[]` hoặc `double[]`, rồi quét liên tiếp các phần tử. Điều này giúp tách dữ liệu cần cho movement khỏi metadata hoặc hành vi của từng entity.

**Batch processing** dùng cùng nguyên tắc: nhóm phần tử có kiểu và phép toán giống nhau để xử lý trong một vòng lặp, tránh tra cứu object không cần thiết. Nếu runtime hỗ trợ vector hóa phù hợp, mô hình có thể tận dụng **SIMD**, nhưng phải đo. **SoA không thay thế** quản lý entity ID, mapping slot, quyền sở hữu và tính nhất quán khi thay đổi cấu trúc.

## 15. Benchmark: đo công bằng với JMH

Một microbenchmark naïve như gọi `System.nanoTime()` quanh một vòng lặp duy nhất dễ bị nhiễu vì:

- JIT chưa warm-up hoặc vừa thay đổi cách tối ưu.
- GC, class loading, CPU frequency và các tác vụ khác.
- Compiler có thể loại bỏ phép tính nếu kết quả không được sử dụng.
- Dữ liệu quá nhỏ, luôn nằm trong cache hoặc số vòng quá ít.
- Hai cách thử không thực hiện **cùng công việc**.
- Thời gian tạo dữ liệu bị tính cho một bên nhưng bỏ qua cho bên kia.

Đối với Java, **JMH (Java Microbenchmark Harness)** là một công cụ chuyên dùng để đo microbenchmark. Phải có dependency JMH và cấu hình chạy phù hợp; đoạn mã dưới đây chỉ minh họa cấu trúc benchmark, **không phải kết quả đã chạy trong bài**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class PrimitiveVsBoxedBenchmark {

    @Param({"1024", "65536", "1048576"})
    public int size;

    private int[] primitive;
    private Integer[] boxedArray;
    private List<Integer> boxedList;

    @Setup(Level.Trial)
    public void setup() {
        primitive = new int[size];
        boxedArray = new Integer[size];
        boxedList = new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            int value = i + 1_000; // Tránh mẫu chỉ gồm giá trị rất nhỏ.
            primitive[i] = value;
            boxedArray[i] = Integer.valueOf(value);
            boxedList.add(Integer.valueOf(value));
        }
    }

    @Benchmark
    public long sumPrimitive() {
        long sum = 0L;
        for (int x : primitive) {
            sum += x;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedArray() {
        long sum = 0L;
        for (Integer x : boxedArray) {
            sum += x;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedList() {
        long sum = 0L;
        for (Integer x : boxedList) {
            sum += x;
        }
        return sum;
    }
}
~~~

### Đọc kết quả đúng cách

Benchmark này đo **quét dữ liệu đã được dựng sẵn**. `@Setup` cấp phát và boxing trước lúc đo vòng lặp; vì thế **không thể dùng riêng kết quả của nó để kết luận chi phí xây mảng hoặc tạo `Integer`**. Muốn so sánh toàn bộ pipeline, cần phép đo riêng về việc chuyển nguồn sang representation, số byte heap sống, allocation rate và hoạt động GC.

Một thí nghiệm nên báo cáo:

| Chiều đo | Gợi ý |
| --- | --- |
| Kích thước tập | 1.024; 65.536; 1.048.576 và kích thước đại diện ứng dụng |
| Công việc | Cùng phép tính tổng `long`, cùng giá trị dữ liệu |
| Biểu diễn | `int[]`, `Integer[]`, `ArrayList<Integer>`, record projection nếu cần |
| Chi phí tạo | Thời gian và allocation khi dựng hoặc chuyển dữ liệu |
| Chi phí quét | Latency/throughput với warm-up, nhiều lần đo |
| GC | Allocation, GC pause, số đối tượng và heap sống |
| Môi trường | JVM vendor/version, GC, CPU, memory, cờ chạy |
| Tính đúng | Mọi phương án trả cùng tổng |
| Độ ổn định | Median, độ lệch/phân vị và thử lại nhiều fork |
| Pipeline thực | Tổng thời gian xử lý từ nguồn tới kết quả/response |

Có thể xem thêm JFR hoặc profiler cấp phát, CPU và cache (nếu môi trường hỗ trợ phần cứng/công cụ tương ứng). Một vòng lặp nhanh hơn nhưng yêu cầu xây projection tốn kém ở mỗi request có thể làm **end-to-end latency tăng**.

**Bài học đo lường:** chọn baseline dễ hiểu và đúng trước. Đừng xem số đo của một microbenchmark là bằng chứng cấu trúc tương tự sẽ nhanh hơn trong mọi JVM hay mọi ứng dụng.

## 16. Những tình huống không nên ép dùng mảng nguyên thủy

Mảng nguyên thủy là công cụ tốt nhưng có chi phí thiết kế:

1. **Tập dữ liệu rất nhỏ:** chi phí object thường không đáng kể so với khả năng đọc và bảo trì mã.
2. **Truy vấn gần như mọi trường của một entity:** record/class có thể thuận tiện và có locality phù hợp hơn một phép nối nhiều cột.
3. **Dữ liệu thiếu/null:** cần thêm bitmap/flag hoặc hợp đồng giá trị rỗng; không được thay `null` bằng `0` vô điều kiện.
4. **ID cực kỳ thưa hoặc biến động:** dùng array theo ID trực tiếp có thể lãng phí bộ nhớ, cần ánh xạ hoặc cấu trúc khác.
5. **Thường xuyên thêm/xóa/sắp xếp phần tử:** phải thay đổi nhiều cột và cập nhật `id → slot`; việc duy trì invariant có thể quá đắt.
6. **Dữ liệu từ API chỉ xử lý một lần:** tạo SoA rồi quét một lượt có thể tăng tổng công việc.
7. **Các thao tác bất đồng bộ hoặc I/O là nút thắt:** tối ưu vòng lặp CPU chưa chắc cải thiện latency.
8. **Cần một API collection giàu chức năng:** có thể giữ danh sách ở biên và tạo projection cho các công việc số học quan trọng.
9. **Quyền sở hữu dữ liệu không rõ:** lộ mảng mutable ra nhiều nơi có thể gây lỗi nghiêm trọng hơn lợi ích tiết kiệm allocation.
10. **Không có benchmark đại diện:** trực giác về cache không đủ để biện minh cho việc viết lại một mô hình dữ liệu phức tạp.

Một kết hợp hữu ích là giữ `List<Purchase>`/record làm **mô hình nghiệp vụ**, sau đó dựng `PurchaseColumns` **chỉ cho báo cáo hoặc xử lý nhiều phần tử**. Đường đi này tạo một ranh giới rõ: dữ liệu có thể kiểm thử, projection không thay đổi ngữ nghĩa, lớp tính toán tự chọn bố trí phù hợp.

## 17. Bài tập vận dụng

**Bài 1 — Phân biệt boxing và indirection.** Cho `int[]`, `Integer[]`, `ArrayList<Integer>` và `Purchase[]` (record có trường `int quantity`). Hãy chỉ ra cấu trúc nào cần wrapper `Integer` và cấu trúc nào có **tham chiếu đến object** nhưng vẫn giữ trường nguyên thủy. Vì sao `Purchase[]` không tương đương `int[]`?

**Bài 2 — Nullability.** Một API cũ dùng `Integer[]` để lưu các nhiệt độ đã nhân 10, `null` nghĩa là “không có mẫu”. Hãy chuyển sang `int[]` kết hợp `BitSet` hoặc một mảng flag và giữ phân biệt `0` với missing. Thiết kế kiểm thử cho trường hợp tất cả phần tử thiếu.

**Bài 3 — Tính payload.** Với một triệu phần tử, tính số byte phần tử của `int[]`, `long[]` và `byte[]`. Nếu `Integer[]` dùng tham chiếu 4 byte thì bao nhiêu byte **chỉ riêng mảng tham chiếu**? Vì sao không thể dùng số đó làm tổng dung lượng heap?

**Bài 4 — Tổng tiền không tràn.** Cho `quantity = 2_000_000_000` và `unitPriceVnd = 2`. So sánh `(long) (quantity * 2)` với `(long) quantity * 2`. Viết phiên bản dùng `Math.multiplyExact` và thử dữ liệu vượt phạm vi `long`.

**Bài 5 — Bảo vệ biểu diễn cột.** Từ bốn giao dịch ở mục 5, dựng các mảng `ids[]`, `quantities[]`, `pricesVnd[]`, `paidFlags[]`. Kiểm tra tổng chỉ gồm giao dịch paid là **650.000 VND**. Sau đó thử đảo thứ tự một cột nhưng không đảo các cột khác, giải thích vì sao kết quả có thể sai hoặc gắn nhầm danh tính.

**Bài 6 — Truy vết autoboxing.** Viết hai phiên bản tính tổng một triệu số: một dùng `int[]`, một dùng `List<Integer>`. Chỉ ra nơi chuyển kiểu có thể xảy ra khi thêm và đọc phần tử. Dùng JMH đo phần quét, sau đó đo riêng chi phí tạo dữ liệu.

**Bài 7 — Sở hữu mảng.** Một constructor nhận `int[]` và một getter trả trực tiếp mảng nội bộ. Viết hai test chứng minh caller có thể làm sai dữ liệu trước/sau khi tạo object. Sau đó refactor bằng clone hoặc API không làm lộ mảng; phân tích chi phí sao chép.

**Bài 8 — Biểu diễn 2D.** Với ma trận `int[][]` và `int[]` phẳng có cùng kích thước, viết hàm tính tổng theo hàng và theo cột. Giải thích vì sao thứ tự truy cập và cấu trúc bộ nhớ cần được xem xét; không kết luận một cấu trúc luôn nhanh hơn nếu chưa đo.

**Bài 9 — Đồng thời.** Chia `int[]` một triệu phần tử thành bốn khoảng. Mỗi worker trả `long subtotal`, thread điều phối gộp lại. So sánh với việc các worker cùng cập nhật một biến `total` không đồng bộ. Tại sao thêm nhiều worker không tự giải quyết giới hạn băng thông bộ nhớ?

**Bài 10 — Khi nào không dùng projection.** Một hệ thống nhận mỗi request 100 record, tính tổng một lần và bỏ dữ liệu. Hãy lập bảng chi phí cho `List<Purchase>` và `PurchaseColumns`. Đề xuất phép đo làm cơ sở quyết định, kể cả khả năng giữ nguyên thiết kế ban đầu.

## Ghi nhớ

**Mảng nguyên thủy giúp Java biểu diễn các phần tử số trực tiếp và liên tiếp trong vùng phần tử mảng, từ đó tránh nhu cầu giữ wrapper cho từng phần tử và giảm mức truy cập gián tiếp trên nhiều đường xử lý.** `Integer[]` và `ArrayList<Integer>` có ngữ nghĩa tham chiếu, boxing và nullability khác `int[]`. Tuy nhiên, JIT có thể tối ưu một số allocation; GC, object layout và hiệu năng thực tế phụ thuộc JVM cùng workload.

Hãy bắt đầu bằng **hợp đồng dữ liệu**: đơn vị đo, miền giá trị, nullability, ID, thứ tự, phiên bản và quyền ghi. Dùng record/list khi chúng làm API nghiệp vụ rõ ràng; dùng `int[]`, `long[]`, `double[]` hoặc các cột SoA khi xử lý nhiều phần tử thật sự cần tính cục bộ, batch hoặc có cơ hội SIMD. **Đo cả chi phí xây projection, quét, đồng bộ và GC** trước khi thay đổi kiến trúc. Đây là cách dùng Data Oriented Programming để cân bằng **tính đúng, độ dễ hiểu và hiệu năng**, thay vì chạy theo một kiểu dữ liệu duy nhất.
