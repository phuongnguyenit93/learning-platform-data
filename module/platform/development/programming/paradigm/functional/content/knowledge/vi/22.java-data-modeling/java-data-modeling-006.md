# Biểu diễn cặp, nhiều thành phần và kết quả trung gian bằng kiểu có tên

Trong lập trình hàm, ta thường khuyên một hàm **nhận dữ liệu đầu vào tường minh và trả kết quả tường minh**, thay vì bí mật thay đổi các biến ngoài phạm vi. Nhưng kết quả của một phép tính hiếm khi chỉ là một con số. Một thao tác kiểm tra đơn hàng có thể tạo **mã hàng đã chuẩn hóa, số lượng và đơn giá**; một phép tính giá có thể trả **tạm tính, giảm giá và tổng phải trả**; một phép phân tích chuỗi có thể trả **giá trị và thông tin lỗi**. Java cho phép viết những kết quả này dưới dạng **kiểu có tên**, đặc biệt qua `record`.

Không ít chương trình lựa chọn những cách tạm thời: trả `Object[]`, `Map<String, Object>`, một `Pair<A, B>` với `first`/`second`, hoặc đặt kết quả vào một đối tượng mutable được truyền vào. Các cách này đôi lúc có ích ở phạm vi hẹp, nhưng khi dữ liệu chảy qua nhiều hàm, việc **mỗi thành phần có tên và kiểu gì** trở nên quyết định đối với khả năng đọc, kiểm tra và bảo trì.

Đây là bài thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ học cách thiết kế **product type** bằng record hoặc class bất biến, phân biệt nó với **sum type** dùng sealed interface, biểu diễn kết quả trung gian qua từng bước biến đổi, kiểm soát lỗi và tránh lạm dụng tuple chung chung. Chủ đề liên kết trực tiếp với tư duy **hàm thuần**, **dữ liệu bất biến**, **hợp thành hàm**, các kiểu `Option`/`Result` và ranh giới tác dụng phụ.

Các đoạn mã hướng tới **Java 17** hoặc mới hơn. Mỗi khối mã là một ví dụ theo ngữ cảnh được nêu; khi đặt chung trong dự án, hãy sắp xếp lớp, import và phạm vi khai báo phù hợp. Những tính năng của Java mới hơn sẽ được phân biệt rõ để không nhầm với Java 17.

Sau bài này, bạn có thể:

- Giải thích vì sao `Pair<...>`, tuple theo vị trí hoặc `Object[]` thường kém biểu đạt hơn một kiểu nghiệp vụ có tên.
- Sử dụng `record` để trả hai hoặc nhiều thành phần một cách có kiểu.
- Đưa các ràng buộc hợp lệ vào constructor và hiểu giới hạn của `record` về tính bất biến.
- Thiết kế kiểu trung gian phục vụ pipeline `map`, `filter` và `reduce` mà không làm lộ trạng thái mutable.
- Phân biệt **tích các thành phần** (*product type*) với **lựa chọn giữa các trường hợp** (*sum type*).
- Biểu diễn thành công/thất bại bằng kiểu tường minh, không dùng `null` hoặc vị trí mảng làm tín hiệu ngầm.
- Đánh giá đánh đổi giữa số lượng kiểu, mức độ trừu tượng, hiệu năng và độ rõ của mô hình.

## 1. Tại sao việc trả về nhiều giá trị lại là bài toán thiết kế?

Giả sử một hàm tính tiền hàng cần trả ba đại lượng:

\[
\operatorname{calculate}(\text{items})
\longrightarrow
(\text{subtotal},\text{discount},\text{total})
\]

Nếu chỉ có kiểu `long` làm kết quả:

~~~java
long calculateTotalCents(/* inputs */) {
    // Chỉ trả tổng, không còn thông tin tạm tính hoặc giảm giá.
    return 120_000L;
}
~~~

Hàm này đáp ứng nhu cầu **một** giá trị. Nhưng nếu UI cần hiển thị cả ba số, có người sẽ đổi sang mảng:

~~~java
long[] calculateAmounts() {
    return new long[] {150_000L, 30_000L, 120_000L};
}

void showAmounts() {
    long[] result = calculateAmounts();
    System.out.println(result[0]); // 0 là gì?
    System.out.println(result[1]); // 1 là gì?
    System.out.println(result[2]); // 2 là gì?
}
~~~

Người đọc buộc phải nhớ quy ước “0 là subtotal, 1 là discount, 2 là total”. Đổi thứ tự hai phần tử vẫn **biên dịch** nhưng có thể làm sai kết quả nghiệp vụ.

Thay vì một mảng không tên, ta có thể thiết kế một kiểu:

~~~java
record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long totalCents
) {}

PriceBreakdown amounts = new PriceBreakdown(
    150_000L, 30_000L, 120_000L
);

System.out.println(amounts.subtotalCents()); // 150000
System.out.println(amounts.discountCents()); // 30000
System.out.println(amounts.totalCents());    // 120000
~~~

Ba giá trị vẫn tồn tại, nhưng chúng có **tên trường** và **một khái niệm nghiệp vụ chung**. Tên `PriceBreakdown` cho biết “ba số này đi với nhau”, còn `subtotalCents()` và `totalCents()` giảm rủi ro nhầm vị trí khi sử dụng.

### Đặt câu hỏi đúng trước khi tạo kiểu

Đừng chỉ hỏi “hàm trả về mấy giá trị?”. Hãy hỏi:

1. Các giá trị có tạo thành **một kết quả có ý nghĩa chung** không?
2. Tên của từng thành phần có cần thiết để tránh nhầm thứ tự không?
3. Có **bất biến nghiệp vụ** nào cần đúng giữa các thành phần không?
4. Kết quả này được dùng **chỉ trong một hàm**, một pipeline, hay qua nhiều module?
5. Có trường hợp **không tạo được kết quả** cần mô hình hóa riêng không?

Từ những câu trả lời đó, ta chọn `record`, class bất biến, kiểu kết quả thành công/thất bại hoặc một cấu trúc tạm thời có phạm vi hẹp.

## 2. Cặp theo vị trí: khi nào Pair có ích, khi nào gây mơ hồ?

Trong toán học và nhiều ngôn ngữ chức năng, một cặp được viết là `(A, B)`. Trong Java, ta có thể tự định nghĩa một generic record:

~~~java
record Pair<A, B>(A first, B second) {}

Pair<String, Integer> entry = new Pair<>("lesson-42", 6);

System.out.println(entry.first());  // lesson-42
System.out.println(entry.second()); // 6
~~~

`Pair<A, B>` hữu ích khi muốn nói **“có đúng hai kết quả, thứ tự là một phần của hợp đồng”**. Ví dụ, một thuật toán nội bộ tạo cặp phần tử liên tiếp hoặc `zip` hai dãy có thể có ý nghĩa tự nhiên theo vị trí.

Nhưng hãy xét:

~~~java
Pair<Long, Long> price = new Pair<>(120_000L, 15_000L);
~~~

Hai phần tử đều là `Long`. `first` là giá trước giảm, giá sau giảm, hay thuế? `second` là giảm giá, phí vận chuyển hay số dư? Kiểu generic chỉ bảo đảm **số lượng và kiểu thành phần**, không cung cấp **ngữ nghĩa nghiệp vụ**.

Một kiểu có tên cụ thể thường rõ hơn:

~~~java
record DiscountedPrice(
    long originalCents,
    long discountCents
) {}

DiscountedPrice result = new DiscountedPrice(
    120_000L, 15_000L
);
~~~

**Nguyên tắc:** `Pair` phù hợp với cấu trúc **thuật toán theo vị trí** đã được giải thích rõ; kiểu có tên phù hợp khi hai thành phần mang **vai trò nghiệp vụ khác nhau**, nhất là nếu cùng kiểu primitive hoặc wrapper.

### Java không có một Pair tổng quát ở java.util

Java SE không cung cấp `java.util.Pair` làm kiểu cặp chuẩn dùng chung. Một số thư viện hoặc framework có `Pair` riêng; điều đó không có nghĩa các kiểu ấy mang cùng hợp đồng.

`Map.Entry<K, V>` có thể là một cặp trong ngữ cảnh **khóa–giá trị**:

~~~java
import java.util.Map;

Map.Entry<String, Integer> counted =
    Map.entry("chapter", 3);

System.out.println(counted.getKey());   // chapter
System.out.println(counted.getValue()); // 3
~~~

Nhưng `Map.Entry` chủ yếu diễn đạt **mối quan hệ key–value**. Không nên dùng `Map.Entry<Long, Long>` để biểu diễn “tạm tính và giảm giá” chỉ vì nó đã có hai ô. Ngoài ra, `Map.entry` không cho phép khóa hoặc giá trị `null`; đó là một hợp đồng riêng cần nhớ nếu dùng API này.

## 3. Record: một kiểu dữ liệu có tên, gọn và rõ các thành phần

`record` là cú pháp Java để khai báo **record class** với những thành phần (*components*) xác định. Trong Java 17, record là tính năng chính thức của ngôn ngữ.

~~~java
public record Coordinate(
    double latitude,
    double longitude
) {}
~~~

Biểu thức `new Coordinate(10.8, 106.7)` tạo một đối tượng có hai thành phần. Java cung cấp các phương thức truy cập:

~~~java
Coordinate point = new Coordinate(10.8, 106.7);

System.out.println(point.latitude());  // 10.8
System.out.println(point.longitude()); // 106.7
~~~

Các accessor của record có **tên giống component**, chẳng hạn `latitude()`, không phải mặc định `getLatitude()`. Java còn sinh một canonical constructor (nếu không tự khai báo), và các phương thức `equals`, `hashCode`, `toString` phù hợp với trạng thái component.

Một record có tên ngắn có thể dùng ngay trong một ví dụ:

~~~java
record ParsedAge(int years, boolean verified) {}

ParsedAge age = new ParsedAge(24, true);
System.out.println(age); // Dạng mô tả record có tên component.
~~~

### Record là kiểu dữ liệu; không phải tuple vô danh

Hai record có cùng hai kiểu component **không phải tự động là cùng kiểu**:

~~~java
record ScreenPoint(int x, int y) {}
record GridCell(int row, int column) {}

ScreenPoint p = new ScreenPoint(2, 3);
GridCell cell = new GridCell(2, 3);

// Không biên dịch: không có phép gán ngầm giữa hai kiểu.
// ScreenPoint wrong = cell;
~~~

Điều đó là lợi thế thiết kế: `x/y` và `row/column` có thể đều là `int` nhưng thuộc **hai khái niệm khác nhau**. Java giúp không trộn chúng chỉ vì cấu trúc bề mặt giống nhau.

### Record không giống một object literal của ngôn ngữ khác

`new Coordinate(...)` vẫn là lời gọi constructor của **một lớp Java có danh tính**, và thứ tự các tham số constructor vẫn quan trọng. Record **không biến Java thành ngôn ngữ có tuple vô danh hoặc named arguments**. Tên component giúp lúc đọc, kiểm tra và dùng dữ liệu; nó không làm cú pháp tạo record tự động gắn tên đối số.

Nếu hai tham số cùng kiểu và khó phân biệt, hãy cân nhắc factory có tên hoặc những kiểu con có nghĩa hơn.

## 4. Hàm trả về nhiều thành phần mà không cần output parameter

Trong một phong cách mệnh lệnh, một phương thức có thể nhận object mutable để ghi thêm kết quả:

~~~java
class MutableStats {
    long total;
    int count;
}

static void calculateInto(
    int[] data,
    MutableStats output
) {
    long total = 0;
    for (int n : data) total += n;
    output.total = total;
    output.count = data.length;
}
~~~

Người gọi cần tạo `MutableStats` trước và biết rằng phương thức sẽ **sửa nó**. Kết quả không nằm trong giá trị trả về, khiến luồng dữ liệu khó thấy hơn.

Với kiểu có tên:

~~~java
record CountAndTotal(int count, long total) {}

static CountAndTotal summarize(int[] data) {
    long total = 0L;
    for (int number : data) {
        total = Math.addExact(total, number);
    }
    return new CountAndTotal(data.length, total);
}

CountAndTotal stats = summarize(new int[] {2, 4, 6});
System.out.println(stats.count()); // 3
System.out.println(stats.total()); // 12
~~~

`summarize` trả **một giá trị có cấu trúc** thay vì sửa object mà người gọi đưa vào. Biến `total` thay đổi **cục bộ** trong phương thức; nếu input không bị sửa từ bên ngoài trong lúc tính và phép cộng không thất bại, hành vi được xác định bởi dữ liệu đầu vào.

Không nên hiểu “hàm thuần” là “trong thân hàm không có từ khóa `for` hoặc phép gán `=`”. **Đột biến cục bộ không bị quan sát từ bên ngoài** có thể là một cách cài đặt thuật toán thuần hợp lý.

### Tại sao không trả String hoặc JSON?

~~~java
// Khó kiểm tra tại compile time:
String summary = "3|12";
~~~

Chuỗi hay JSON có thể cần khi **tuần tự hóa qua ranh giới mạng/tệp**, nhưng không phải lựa chọn mặc định cho kết quả nội bộ. `CountAndTotal` cho compiler kiểm tra tên và kiểu, còn dữ liệu chuỗi cần bộ phân tích, quy tắc định dạng và xử lý lỗi.

## 5. Constructor là nơi bảo vệ bất biến của một product type

Một record không chỉ là hộp chứa tùy ý. Nó có thể biểu diễn **những trạng thái được phép tồn tại**. Ví dụ, giảm giá không thể âm và không thể vượt tạm tính:

~~~java
public record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long totalCents
) {
    public PriceBreakdown {
        if (subtotalCents < 0L) {
            throw new IllegalArgumentException(
                "subtotal cannot be negative"
            );
        }
        if (discountCents < 0L ||
            discountCents > subtotalCents) {
            throw new IllegalArgumentException(
                "discount must be within subtotal"
            );
        }

        long expected = Math.subtractExact(
            subtotalCents,
            discountCents
        );

        if (totalCents != expected) {
            throw new IllegalArgumentException(
                "total must equal subtotal - discount"
            );
        }
    }
}
~~~

Đây là **compact canonical constructor**. Không viết danh sách tham số trong tên constructor; Java sử dụng danh sách component của record. Ta có thể **kiểm tra** hoặc **chuẩn hóa** tham số trước khi những trường component được gán tự động.

~~~java
PriceBreakdown correct =
    new PriceBreakdown(100_000L, 20_000L, 80_000L);

// Ném IllegalArgumentException:
// new PriceBreakdown(100_000L, 20_000L, 90_000L);
~~~

Như vậy, các hàm nhận `PriceBreakdown` có thể dựa vào bất biến **nếu tất cả instance đều được tạo qua các đường hợp lệ và không giữ component mutable làm thay đổi ý nghĩa**.

### Tạo factory có tên để tránh nhập sai cùng kiểu

~~~java
record DiscountedTotal(long subtotal, long discount, long total) {
    DiscountedTotal {
        if (subtotal < 0 || discount < 0 || discount > subtotal) {
            throw new IllegalArgumentException("invalid amount");
        }
        if (total != subtotal - discount) {
            throw new IllegalArgumentException("invalid total");
        }
    }

    static DiscountedTotal from(long subtotal, long discount) {
        return new DiscountedTotal(
            subtotal,
            discount,
            Math.subtractExact(subtotal, discount)
        );
    }
}

DiscountedTotal value =
    DiscountedTotal.from(100_000L, 20_000L);
~~~

Factory `from` nhận **hai thông tin độc lập** và tự tính thành phần thứ ba. Nó giảm nguy cơ truyền ba số theo sai thứ tự hoặc tự tính sai `total` tại nơi gọi.

Với số tiền lớn, hãy quy định đơn vị (ví dụ **xu**) và dùng `Math.addExact`/`Math.subtractExact` hoặc kiểu số thích hợp. Việc có record không tự bảo vệ khỏi tràn số học ở bước tính toán trước constructor.

## 6. Bất biến của record là nông: chú ý List, mảng và đối tượng con

Các trường thành phần của record là `private final`, nhưng điều đó chỉ khiến **tham chiếu của component không được gán lại**. Nếu tham chiếu trỏ tới object mutable, trạng thái bên trong object **vẫn có thể thay đổi**:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeTags(List<String> tags) {}

List<String> original = new ArrayList<>();
original.add("java");

UnsafeTags tags = new UnsafeTags(original);
original.add("functional");

System.out.println(tags.tags());
// [java, functional]: record đã bị ảnh hưởng gián tiếp.
~~~

Một record không cung cấp **deep immutability** tự động. Để bảo vệ danh sách thành phần:

~~~java
import java.util.List;
import java.util.Objects;

record TagGroup(List<String> tags) {
    TagGroup {
        Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}

List<String> originalTags =
    new java.util.ArrayList<>(List.of("java"));

TagGroup group = new TagGroup(originalTags);
originalTags.add("streams");

System.out.println(group.tags()); // [java]
~~~

`List.copyOf` cung cấp danh sách không thể sửa qua các thao tác thay đổi `List`; nó cũng **từ chối phần tử `null`**. Đối với danh sách đã không thể sửa, Java có thể dùng lại instance thay vì sao chép mới. Khi cần bảo vệ khỏi việc thay đổi các phần tử bên trong, **copy danh sách vẫn chưa đủ** nếu từng phần tử là object mutable.

### Mảng cần phòng vệ cả ở constructor lẫn accessor

~~~java
import java.util.Arrays;

record Samples(int[] values) {
    Samples {
        values = values.clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }

    @Override
    public String toString() {
        return "Samples" + Arrays.toString(values);
    }
}
~~~

Nếu chỉ clone mảng khi tạo object nhưng accessor `values()` trả thẳng mảng nội bộ, người gọi vẫn có thể sửa dữ liệu bên trong. **Hai hướng bảo vệ** là cần thiết khi public API phải giữ dữ liệu bất biến.

Tuy nhiên, record có component kiểu mảng còn có vấn đề sâu hơn: phương thức `equals`/`hashCode` được sinh theo **so sánh tham chiếu** của component mảng, không tự so sánh từng phần tử như `Arrays.equals`. Nếu bình đẳng theo nội dung mảng là bất biến quan trọng của kiểu, có thể cần tự triển khai `equals`/`hashCode` nhất quán hoặc chọn cấu trúc dữ liệu khác. Tránh mặc định rằng “record + mảng” đã có **value semantics sâu**.

## 7. Record không hoàn toàn là “value object” không danh tính

Hai record có component giống nhau thường được xem là **bằng giá trị qua `equals`**:

~~~java
record Size(int width, int height) {}

Size a = new Size(8, 5);
Size b = new Size(8, 5);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false với hai instance được tạo riêng.
~~~

`equals` và `hashCode` được sinh dựa trên các component. Nhưng record vẫn là **một class của Java**, được tạo thành các object thông thường; nó **không phải primitive** và không có quy tắc xóa danh tính như các kiểu giá trị chuyên biệt trong những mô hình ngôn ngữ khác.

Không nên dùng `==` để so nội dung của hai record, hoặc dựa trên việc một runtime có thể cache, inline hay tối ưu cấp phát object làm một hợp đồng nghiệp vụ.

### Đừng đưa trạng thái mutable vào equality mà không có chủ ý

~~~java
record Membership(
    String memberId,
    java.util.List<String> roles
) {}
~~~

Nếu một bên vẫn giữ `List` mutable rồi sửa `roles` sau khi record được dùng làm khóa của `HashMap`, `hashCode` có thể thay đổi theo nội dung danh sách. Điều này phá giả định ổn định của cấu trúc hash.

Thiết kế dữ liệu đầu vào bất biến và copy ở ranh giới giúp việc dùng record trong `Set`/`Map` an toàn hơn. Mặt khác, với những entity có **định danh và vòng đời riêng** (chẳng hạn một đối tượng JPA có ID và trạng thái mutable), một class/entity rõ ràng có thể phù hợp hơn record chỉ có value semantics.

## 8. Nhiều thành phần nên được đặt tên theo nghiệp vụ, không theo vị trí

Xét ba cách trả về kết quả từ một phép phân tích dữ liệu:

~~~java
// 1. Quy ước vị trí: khó hiểu nếu không có tài liệu riêng.
Object[] raw = {"SKU-7", 3, 12_000L};

// 2. Cặp lồng cặp: giữ kiểu nhưng khó đọc khi đi sâu.
Pair<String, Pair<Integer, Long>> nested =
    new Pair<>("SKU-7", new Pair<>(3, 12_000L));

// 3. Kiểu có tên: diễn đạt vai trò mỗi thành phần.
record AcceptedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

AcceptedLine line =
    new AcceptedLine("SKU-7", 3, 12_000L);
~~~

Ở phương án 1, người đọc phải cast từ `Object` và nhớ chỉ số. Ở phương án 2, các generic thể hiện kiểu nhưng truy cập kiểu `nested.second().second()` khó làm rõ ý nghĩa “đơn giá”. Ở phương án 3, `line.unitPriceCents()` trực tiếp phản ánh khái niệm.

### Càng nhiều thành phần, tên càng quan trọng

Một result có bốn hoặc năm thành phần không nhất thiết là “quá lớn”. Vấn đề là **chúng có thuộc cùng một khái niệm không**. Ví dụ, một kết quả thống kê:

~~~java
import java.util.OptionalDouble;

record NumericSummary(
    long count,
    long total,
    int minimum,
    int maximum,
    OptionalDouble average
) {}
~~~

Những trường này tạo nên **một báo cáo thống kê** nên có thể đi cùng nhau. Nhưng không nên nhét vào cùng record cả thống kê, kết nối database, logger, callback retry và cấu hình UI chỉ vì chúng được tính hoặc sử dụng gần nhau.

Một kiểu có tên tốt mang **một trách nhiệm dữ liệu rõ ràng**. Tên không phải lớp trang trí; nó giúp hạn chế cách hiểu sai khi dữ liệu đi qua các module.

## 9. Kiểu trung gian: đặt tên cho mỗi giai đoạn của pipeline

Ta xây dựng pipeline tính giá cho một dòng hàng. Dữ liệu nhập từ bên ngoài chưa chắc hợp lệ, dữ liệu đã xác thực có thể dùng để tính toán, và dữ liệu đã tính có thể đưa cho phần hiển thị.

~~~text
RawLine (chuỗi từ đầu vào)
          │
          ▼
  parse và validate
          │
          ▼
AcceptedLine (giá trị có kiểu, đã xác thực)
          │
          ▼
   tính số tiền
          │
          ▼
PricedLine (giữ cả nguồn gốc và số tiền)
          │
          ▼
  tổng hợp các dòng
          │
          ▼
PriceBreakdown / Quote
~~~

Ví dụ với hai record:

~~~java
import java.util.Objects;

record AcceptedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    AcceptedLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku is blank");
        }
        if (quantity <= 0 || unitPriceCents < 0) {
            throw new IllegalArgumentException(
                "invalid quantity or price"
            );
        }
    }
}

record PricedLine(
    String sku,
    int quantity,
    long lineTotalCents
) {}
~~~

Hàm biến đổi:

~~~java
static PricedLine price(AcceptedLine line) {
    long total = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );
    return new PricedLine(
        line.sku(),
        line.quantity(),
        total
    );
}
~~~

Ở đây kết quả trung gian `PricedLine` giữ lại **SKU**, **số lượng** và **tổng tiền**. Điều này có ích nếu bước sau cần hiển thị hoặc kiểm toán theo dòng hàng, không chỉ lấy một tổng cuối cùng.

~~~java
import java.util.List;

List<AcceptedLine> lines = List.of(
    new AcceptedLine("A", 2, 10_000L),
    new AcceptedLine("B", 3, 7_000L)
);

List<PricedLine> priced = lines.stream()
    .map(line -> price(line))
    .toList();

long subtotal = priced.stream()
    .mapToLong(PricedLine::lineTotalCents)
    .reduce(0L, Math::addExact);

System.out.println(subtotal); // 41000
~~~

Lambda `line -> price(line)` gọi phương thức `static price` đã định nghĩa trong cùng phạm vi minh họa; khi chuyển các đoạn vào dự án, đặt nó trong lớp/hàm phù hợp. `Math.multiplyExact` và `Math.addExact` giúp không âm thầm tràn `long` khi tính tiền; cần quyết định cách chuyển `ArithmeticException` thành lỗi miền nghiệp vụ phù hợp tại ranh giới.

### Kiểu trung gian không đồng nghĩa phải lưu ở mọi giai đoạn

Nếu không cần giữ `List<PricedLine>`, có thể biến đổi rồi tổng hợp trong một pipeline:

~~~java
long subtotal = lines.stream()
    .map(line -> price(line))
    .mapToLong(PricedLine::lineTotalCents)
    .reduce(0L, Math::addExact);
~~~

Đây là một ví dụ của **hợp thành hàm**: `AcceptedLine → PricedLine → long → tổng`. Kiểu `PricedLine` vẫn hữu ích vì đặt tên và giữ cấu trúc cho **một bước biến đổi có ý nghĩa**, ngay cả khi không nhất thiết lưu toàn bộ danh sách kết quả trung gian.

## 10. Record cục bộ và nested record: giới hạn phạm vi khi kiểu chỉ phục vụ một bước

Không phải mọi kiểu trung gian đều cần trở thành **API công khai**. Java cho phép khai báo record ở phạm vi cục bộ:

~~~java
import java.util.List;

class AverageLength {
    static double averageLength(List<String> names) {
        record SumCount(long sum, int count) {}

        SumCount result = names.stream()
            .map(name -> new SumCount(name.length(), 1))
            .reduce(
                new SumCount(0L, 0),
                (left, right) -> new SumCount(
                    Math.addExact(left.sum(), right.sum()),
                    Math.addExact(left.count(), right.count())
                )
            );

        return result.count() == 0
            ? 0.0
            : (double) result.sum() / result.count();
    }
}
~~~

`SumCount` chỉ cần cho `averageLength`; đặt nó ngay trong phương thức giúp **tránh lộ một abstraction không cần thiết** ra ngoài. Phép `reduce` cộng hai `SumCount` và dùng đơn vị `(0,0)`; hai thành phần được gộp nhất quán, phù hợp suy luận theo **Monoid** cho phép cộng số nguyên trong miền mà phép tính không thất bại.

Lưu ý: ở ví dụ này, `Math.addExact` có thể ném lỗi nếu vượt giới hạn kiểu số. Nếu yêu cầu xử lý dữ liệu có khả năng vượt miền, cần một chiến lược kiểu số và lỗi rõ ràng.

### Nested record để gom các kiểu thuộc cùng miền

~~~java
final class CheckoutModels {
    private CheckoutModels() {}

    record CartLine(String sku, int quantity) {}
    record Shipping(long costCents, String method) {}
    record Quote(long subtotalCents, long shippingCents) {}
}
~~~

Một record được khai báo như member class là **static ngầm định**. Bạn có thể nhóm các kiểu nhỏ theo một miền mà không bắt chúng mang tham chiếu ẩn tới instance lớp ngoài.

Nhưng không nhất thiết gom mọi record vào một lớp `Models` khổng lồ. Hãy tổ chức theo **ý nghĩa và phạm vi sử dụng thực**, để người đọc không phải mở hàng trăm kiểu chỉ để hiểu một kết quả.

## 11. Product type khác sum type: “có cả” và “chọn một”

Một record với hai component thể hiện dạng **product type**:

\[
A \times B
\]

Nghĩa là kết quả chứa **một giá trị kiểu A và một giá trị kiểu B** cùng lúc.

~~~java
record ParseSuccess(int quantity, long priceCents) {}
~~~

Ngược lại, một phép phân tích đầu vào có thể **thành công hoặc thất bại**. Nó không phải “có cả kết quả thành công lẫn lỗi”, mà là **một trong hai khả năng**:

\[
\operatorname{Result<A,E>} \simeq A + E
\]

Đây là trực giác của **sum type**. Java 17 có thể biểu diễn một tập biến thể đóng bằng `sealed interface` và record:

~~~java
import java.util.List;

sealed interface ParseOutcome
    permits ParseOutcome.Success, ParseOutcome.Failure {

    record Success(ParseSuccess value) implements ParseOutcome {}

    record Failure(List<String> errors) implements ParseOutcome {
        public Failure {
            errors = List.copyOf(errors);
            if (errors.isEmpty()) {
                throw new IllegalArgumentException(
                    "failure must contain an error"
                );
            }
        }
    }
}
~~~

Mỗi biến thể là một **record có tên**. `Success` chứa giá trị phân tích hợp lệ; `Failure` chứa danh sách lỗi không rỗng. `sealed interface` giới hạn những kiểu có thể triển khai trong hệ phân cấp được khai báo; ở ví dụ này chỉ có hai trường hợp.

### Sử dụng trong Java 17

~~~java
static String describe(ParseOutcome outcome) {
    if (outcome instanceof ParseOutcome.Success success) {
        ParseSuccess value = success.value();
        return "qty=" + value.quantity();
    }

    if (outcome instanceof ParseOutcome.Failure failure) {
        return "errors=" + failure.errors().size();
    }

    throw new IllegalStateException("unknown outcome");
}
~~~

`instanceof` pattern matching cho kiểu được dùng ở Java 17. Ví dụ không cần dựa vào **record pattern** trong `switch` của các phiên bản Java mới hơn.

**Phân biệt:** một record ba component là **“ba giá trị đi cùng nhau”**. Một sealed hierarchy là **“chọn một trường hợp hợp lệ trong số những biến thể được xác định”**. Trộn hai ý nghĩa sẽ tạo dữ liệu có nhiều tổ hợp trạng thái vô nghĩa.

## 12. Tránh cặp “giá trị hoặc lỗi” với null ở hai phía

Một thiết kế dễ gặp:

~~~java
record MaybeResult<T>(
    T value,
    String error
) {}
~~~

Kiểu này cho phép tạo:

~~~java
MaybeResult<Integer> both =
    new MaybeResult<>(12, "failed");

MaybeResult<Integer> neither =
    new MaybeResult<>(null, null);
~~~

Hai đối tượng đều **biên dịch**, nhưng chúng có ý nghĩa gì? “Vừa thành công vừa lỗi” và “không có cả giá trị lẫn lỗi” thường là những trạng thái không mong muốn.

Với một kiểu lựa chọn tường minh:

~~~java
sealed interface Outcome<T, E>
    permits Outcome.Ok, Outcome.Err {

    record Ok<T, E>(T value) implements Outcome<T, E> {}
    record Err<T, E>(E error) implements Outcome<T, E> {}

    static <T, E> Outcome<T, E> ok(T value) {
        return new Ok<>(value);
    }

    static <T, E> Outcome<T, E> err(E error) {
        return new Err<>(error);
    }
}
~~~

Ta buộc chương trình chọn **biến thể `Ok` hoặc `Err`** khi tạo kết quả:

~~~java
Outcome<Integer, String> success = Outcome.ok(12);
Outcome<Integer, String> failure = Outcome.err("not found");
~~~

Đây là một cách biểu diễn miền trạng thái tốt hơn, nhưng **generic record ở trên vẫn có thể chứa `null`** nếu người gọi truyền vào. Nếu hợp đồng yêu cầu giá trị/lỗi không null, hãy dùng `Objects.requireNonNull` trong constructor từng biến thể hoặc một factory xác thực.

Trong một thư viện chức năng, `Result`/`Either` thường cung cấp thêm `map`, `flatMap`, `fold` để xử lý từng biến thể mà không phải dùng `instanceof` liên tục. Nhưng ngay cả khi tự định nghĩa rất ít phương thức, **mô hình đúng kiểu** vẫn mang lại lợi ích rõ ràng.

## 13. Kiểu có tên giúp pipeline lỗi và dữ liệu thiếu rõ hơn

Giả sử người dùng nhập số lượng dưới dạng chuỗi. Ta muốn trả **một số nguyên hợp lệ hoặc một lỗi có tên**, không dùng `-1` làm tín hiệu:

~~~java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record InputIssue(String field, String code, String message) {}

sealed interface QuantityParse
    permits QuantityParse.Valid, QuantityParse.Invalid {

    record Valid(Quantity quantity) implements QuantityParse {}
    record Invalid(InputIssue issue) implements QuantityParse {}
}
~~~

Một parser giữ lỗi dự kiến thành dữ liệu:

~~~java
static QuantityParse parseQuantity(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return new QuantityParse.Invalid(
            new InputIssue(
                "quantity",
                "INVALID_FORMAT",
                "Quantity must be a positive integer"
            )
        );
    }

    try {
        return new QuantityParse.Valid(
            new Quantity(Integer.parseInt(raw))
        );
    } catch (NumberFormatException ex) {
        return new QuantityParse.Invalid(
            new InputIssue(
                "quantity",
                "OUT_OF_RANGE",
                "Quantity is outside the int range"
            )
        );
    }
}
~~~

Sau `parseQuantity("3")`, nếu nhận `QuantityParse.Valid`, phần nghiệp vụ có thể sử dụng `Quantity` mà không cần kiểm tra lại chuỗi. Nếu nhận `Invalid`, caller có `field` và `code` để hiển thị hoặc tổng hợp lỗi.

### Tại sao bọc một primitive vào kiểu có tên?

`int quantity` và `int percentage` đều là `int`, nhưng không hoán đổi được về ý nghĩa. Một `record Quantity(int value)` làm tên miền rõ hơn và có thể ràng buộc **lớn hơn 0**.

Tuy nhiên, Java record vẫn là object; với vòng lặp số cực nóng, việc bọc nhiều primitive có thể có chi phí. **Quyết định cần dựa trên ranh giới miền, số lượng dữ liệu và phép đo**, thay vì bao mọi số vào record hoặc cấm wrapper tuyệt đối.

### Option khác lỗi

Không tìm thấy một bản ghi **không luôn là lỗi**. Nếu hành vi “có hoặc không” đã đủ, `Optional<T>` có thể phù hợp:

~~~java
import java.util.Optional;

record UserView(String id, String displayName) {}

static Optional<UserView> findUser(String id) {
    if ("u-1".equals(id)) {
        return Optional.of(new UserView("u-1", "An"));
    }
    return Optional.empty();
}
~~~

`Optional<UserView>` nói “có hoặc không”, còn `Outcome<UserView, LookupError>` có thể phân biệt **lỗi truy cập hệ thống** với **không tìm thấy** khi cần. Chúng không phải những kiểu thay thế hoàn toàn cho nhau.

## 14. Kết quả trung gian giúp tránh trạng thái chung và callback có hiệu ứng

Một cách kém rõ là truyền một đối tượng mutable qua nhiều bước rồi sửa từng trường:

~~~java
class MutableQuote {
    long subtotalCents;
    long discountCents;
    long totalCents;
}

static void applyDiscount(
    MutableQuote quote,
    long discount
) {
    quote.discountCents = discount;
    quote.totalCents = quote.subtotalCents - discount;
}
~~~

Người gọi phải biết trường nào đã được điền, trường nào chưa. Một object có thể tồn tại ở trạng thái **nửa chừng hợp lệ**, chẳng hạn `subtotalCents` đã được đặt nhưng `totalCents` chưa được tính.

Ta có thể dùng hai kiểu biểu diễn hai giai đoạn:

~~~java
record Subtotal(long cents) {}

record Quote(
    long subtotalCents,
    long discountCents,
    long totalCents
) {}

static Quote applyDiscount(Subtotal subtotal, long discount) {
    if (subtotal.cents() < 0 ||
        discount < 0 ||
        discount > subtotal.cents()) {
        throw new IllegalArgumentException("invalid discount");
    }

    return new Quote(
        subtotal.cents(),
        discount,
        Math.subtractExact(subtotal.cents(), discount)
    );
}
~~~

Luồng dữ liệu có dạng:

~~~text
đầu vào → Subtotal → Quote
            │          │
            │          └── đủ ba thành phần cần cho UI
            └── chỉ khẳng định đã có tạm tính
~~~

Khi viết API, nên đưa các ràng buộc quan trọng vào chính record/constructor hoặc factory, không chỉ ở một hàm tiện ích bên ngoài. Ví dụ `Quote` phía trên là bản minh họa đơn giản; nếu mọi `Quote` trong hệ thống phải có `subtotal - discount = total`, hãy chuyển kiểm tra đó vào constructor của `Quote` tương tự mục 5.

### Kiểu trung gian có tên không phải “càng nhiều càng tốt”

Nếu một bước chỉ đổi `String` thành chữ hoa, việc tạo `UppercaseStringResult` riêng có thể làm thiết kế nặng nề. Một kiểu trung gian đáng tạo khi nó:

- Tập hợp nhiều giá trị **cùng một ý nghĩa**.
- Giữ một **bất biến** mới sau khi đã kiểm tra.
- Được dùng qua **một ranh giới API** hoặc nhiều bước.
- Giúp loại bỏ tham số theo vị trí khó nhớ, cast hoặc trạng thái nửa chừng.

Với giá trị đơn giản và phạm vi chỉ vài dòng, một biến `var total = ...` với tên tốt có thể rõ hơn cả một record mới.

## 15. Hợp thành hàm qua những kiểu có tên

Tư duy hàm quan tâm tới những bước có chữ ký rõ:

\[
\begin{aligned}
\operatorname{validate} &: RawLine \rightarrow Result<AcceptedLine,Error>\\
\operatorname{price} &: AcceptedLine \rightarrow PricedLine\\
\operatorname{summarize} &: List<PricedLine> \rightarrow PriceBreakdown
\end{aligned}
\]

Nếu chỉ nhìn vào kiểu, ta có thể biết **bước nào có thể lỗi**, **bước nào chỉ biến đổi giá trị** và **dữ liệu nào được giữ lại**.

Ví dụ với một danh sách đã được xác thực:

~~~java
import java.util.List;
import java.util.function.Function;

Function<AcceptedLine, PricedLine> pricing =
    line -> new PricedLine(
        line.sku(),
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        )
    );

Function<PricedLine, String> label =
    line -> line.sku() + ": " + line.lineTotalCents();

Function<AcceptedLine, String> display =
    pricing.andThen(label);

String text = display.apply(
    new AcceptedLine("SKU-1", 2, 5_000L)
);

System.out.println(text); // SKU-1: 10000
~~~

Hàm `pricing` trả `PricedLine`, `label` nhận `PricedLine`; kiểu của chúng **khớp nhau** để hợp thành bằng `andThen`.

Nếu `validate` trả một kiểu `Result<AcceptedLine, E>` thì `Function.andThen` thông thường **không tự làm phẳng ngữ cảnh lỗi**. Ta cần `map` trên Result khi bước sau trả giá trị thuần, hoặc `flatMap` khi bước sau cũng có thể thất bại. Đây là lý do việc **đặt kiểu kết quả rõ ràng** giúp liên kết tư duy thiết kế dữ liệu với Functor/Monad.

Không nên biến một callback `Function<AcceptedLine,PricedLine>` thành hàm có tác dụng phụ ngầm như gửi mạng hoặc sửa dữ liệu lưu trữ chỉ để tránh viết thêm bước điều phối. Khi một phép tính cần I/O, hãy đặt ranh giới hiệu ứng riêng.

## 16. Record, class bất biến hay builder?

`record` là lựa chọn tốt cho nhiều **giá trị dữ liệu có component cố định**, nhưng không phải cấu trúc luôn phù hợp.

| Tiêu chí | Record | Class bất biến thông thường | Builder/DTO mutable |
| --- | --- | --- | --- |
| Khai báo dữ liệu có tên | Rất gọn | Rõ nhưng nhiều mã hơn | Thường gọn ở nơi lắp ráp |
| Accessor/equality | Sinh theo component | Phải thiết kế/cài đặt | Tùy framework và hợp đồng |
| Ràng buộc bất biến | Constructor/factory | Constructor/factory, kiểm soát linh hoạt | Dễ có trạng thái chưa hoàn chỉnh khi xây dựng |
| Kế thừa class | Không được extends class khác | Có thể theo giới hạn Java | Tùy loại |
| Trạng thái bổ sung ngoài component | Không có instance field mới | Có thể | Có thể |
| API JavaBeans/setter | Không có setter mặc định | Có thể tự thiết kế | Dễ tương thích framework dựa trên setter |
| Mục tiêu điển hình | Giá trị trung gian, DTO bất biến, value-like model | Entity/abstraction có vòng đời, logic và biểu diễn phức tạp | Tương tác framework hoặc quá trình lắp ráp nhiều bước |

Một record:

- Có thể **implement interface**.
- Không thể extends một class tự chọn vì record mở rộng `java.lang.Record`.
- Không được khai báo thêm **instance field** ngoài các component.
- Có thể có **static field**, phương thức, constructor hợp lệ và factory.
- Không có setter cho component vì trường component là final.
- Không tự bảo vệ các đối tượng mutable nằm bên trong component.

**Ví dụ dùng class thay record:** một đối tượng miền cần ẩn cấu trúc lưu trữ, lazy cache nội bộ, lifecycle identity, hoặc phải tương tác với một framework yêu cầu constructor/setter theo quy tắc riêng. Không nên buộc tất cả object trong ứng dụng thành record chỉ để theo phong cách hàm.

### Tên không thay thế thiết kế trạng thái

Một class tên `OrderResult` chứa mười trường có thể null không tự tốt hơn một `Pair`. **Chất lượng mô hình đến từ những trạng thái nó cho phép, những bất biến nó giữ và cách người gọi sử dụng**, không chỉ từ việc có một tên lớp.

## 17. Hiệu năng: kiểu có tên giúp hiểu mã, nhưng vẫn có chi phí

Record là object Java, vì vậy tạo record có thể cần cấp phát như tạo object thông thường. Với những pipeline tần suất cao:

- JVM có thể inline constructor/accessor hoặc loại bỏ một số cấp phát không thoát khỏi phạm vi tính toán.
- Một record nhỏ có thể cải thiện **độ rõ của kiểu và khả năng tối ưu** so với `Object[]`, nhưng không có bảo đảm nó luôn nhanh hơn.
- Một `int[]` chứa nhiều số có bố cục khác với `List<SomeRecord>` chứa nhiều tham chiếu tới object.
- Record làm từ `List<T>` không tự biến các phần tử thành primitive.
- Thay đổi từ một mảng primitive sang hàng triệu object record có thể tăng áp lực bộ nhớ, tùy workload và khả năng tối ưu.

Hãy đo **đường xử lý thực tế**. Nếu một bước chỉ cần tính tổng số và không cần lưu metadata theo từng phần tử, dùng `mapToLong(...).sum()` hoặc `reduce` có thể đơn giản và ít bộ nhớ hơn việc tạo hàng triệu `PricedLine`.

Ngược lại, nếu cần hiển thị từng dòng, giải thích giá hoặc kiểm toán, giữ kiểu `PricedLine` có thể là lựa chọn đúng **về nghiệp vụ**, bất kể có thêm chi phí.

### Tránh tối ưu khi chưa xác định yêu cầu

Một câu hỏi tốt không phải “record hay array nhanh hơn bao nhiêu?”, mà là “**có cần giữ nhiều giá trị này cùng nhau qua những bước nào?**”. Khi cần đo microbenchmark, hãy dùng công cụ như JMH, warmup và dữ liệu đại diện; đừng kết luận chỉ từ một vòng lặp ngắn bị ảnh hưởng bởi JIT hoặc GC.

**Đúng kiểu và đúng ngữ nghĩa trước; tối ưu theo dữ liệu đo sau.**

## 18. Java 17 và tính năng hiện đại: không nhầm record với record pattern

Java 17 hỗ trợ:

- Khai báo `record`.
- Khai báo `sealed interface` và `sealed class`.
- `instanceof` pattern matching cho kiểu.
- `Stream.toList()` cùng những API stream tiêu chuẩn tương ứng.

Tuy nhiên, trong Java 17 **chưa có record pattern chính thức** để phân rã một record trực tiếp trong `instanceof` như:

~~~java
// Ví dụ cú pháp KHÔNG thuộc Java 17:
// if (obj instanceof Coordinate(double lat, double lon)) {
//     ...
// }
~~~

**Record patterns** được chuẩn hóa ở Java 21. Việc thấy một `record Coordinate(...)` không có nghĩa Java 17 tự cung cấp cú pháp destructuring như tuple trong những ngôn ngữ khác.

Trong Java 17, ta dùng accessor:

~~~java
record Coordinate(double latitude, double longitude) {}

static String show(Coordinate point) {
    return point.latitude() + ", " + point.longitude();
}
~~~

Khi viết thư viện dùng nhiều JDK, hãy xác định **phiên bản Java mục tiêu** trong build và sử dụng đúng tính năng sẵn có. Không tự thêm cú pháp Java 21 vào ví dụ Java 17 nếu chưa cập nhật yêu cầu dự án.

## 19. Kiểm thử kiểu có tên và kết quả trung gian

Một mô hình dữ liệu có thể có lỗi ở **constructor**, **biến đổi giá trị** hoặc **cách xử lý nhánh**. Kiểm thử nên bao quát cả ba.

### 19.1. Constructor giữ bất biến

~~~java
PriceBreakdown correct =
    new PriceBreakdown(50_000L, 5_000L, 45_000L);

assert correct.totalCents() == 45_000L;

boolean rejected = false;
try {
    new PriceBreakdown(50_000L, 5_000L, 49_000L);
} catch (IllegalArgumentException ex) {
    rejected = true;
}
assert rejected;
~~~

Từ khóa `assert` của Java chỉ thực thi kiểm tra khi **assertions được bật** (chẳng hạn `-ea`). Với kiểm thử tự động, nên dùng assertion của framework kiểm thử (ví dụ JUnit) hoặc một cơ chế chạy kiểm tra phù hợp, thay vì dựa vào Java `assert` trong môi trường có thể tắt.

### 19.2. Dữ liệu đầu vào không bị sửa

~~~java
List<String> original = new java.util.ArrayList<>(
    List.of("fp")
);

TagGroup group = new TagGroup(original);
original.add("java");

if (!group.tags().equals(List.of("fp"))) {
    throw new AssertionError("defensive copy failed");
}
~~~

### 19.3. Kết quả trung gian đúng từng bước

~~~java
AcceptedLine line =
    new AcceptedLine("SKU-9", 3, 8_000L);

PricedLine priced = price(line);

if (priced.lineTotalCents() != 24_000L ||
    priced.quantity() != 3 ||
    !priced.sku().equals("SKU-9")) {
    throw new AssertionError("pricing step failed");
}
~~~

Kiểm tra từng bước giúp biết **lỗi nằm ở phân tích dữ liệu, xác thực hay tính số tiền**. Nếu chỉ so tổng cuối, có thể bỏ sót tình huống tổng đúng nhưng nhãn hoặc số lượng ở dòng bị hoán đổi.

### 19.4. Kiểm tra mọi biến thể thành công/thất bại

Với `QuantityParse` ở mục 13, thử:

- Chuỗi hợp lệ `"3"`.
- Chuỗi trống `""`.
- Chuỗi `"0"` hoặc số âm.
- Chuỗi không phải số nguyên `"1.5"`.
- Chuỗi toàn chữ số nhưng quá lớn cho `int`.

Từ đó kiểm tra rằng mọi đầu vào hoặc tạo `Valid(Quantity)` hợp lệ, hoặc tạo `Invalid(InputIssue)` có mã lỗi xác định, **không lộ một ngoại lệ bất ngờ cho lỗi định dạng dự kiến**.

### 19.5. Kiểm tra trạng thái dùng chung và equality

Với record có component là `List`, hãy kiểm tra thay đổi danh sách gốc sau constructor không làm thay đổi record nếu hợp đồng yêu cầu bất biến. Với record có `int[]`, hãy kiểm tra copy ở cả hai hướng.

Đồng thời, đừng so hai record khác instance bằng `==` để kết luận chúng có cùng dữ liệu hay không; dùng `equals`, và hiểu giới hạn của equality trên component mutable hoặc mảng.

## 20. Những sai lầm thường gặp

| Dấu hiệu | Rủi ro | Cách thiết kế rõ hơn |
| --- | --- | --- |
| `Object[]` với nhiều cast và chỉ số | Sai vị trí vẫn biên dịch, dễ lỗi runtime | Record có component và tên rõ |
| `Pair<Long, Long>` trong nghiệp vụ | `first`/`second` che ý nghĩa | Kiểu cụ thể như `DiscountedPrice` |
| Cặp lồng nhiều cấp | Truy cập bằng `second().first()` khó đọc | Record nhiều component hoặc tách miền hợp lý |
| `Map<String,Object>` làm kết quả nội bộ | Mất kiểm tra kiểu ở compile time | Kiểu có tên; chỉ dùng Map khi cấu trúc thật sự động |
| `Result(value, error)` cho phép cả hai null | Cho phép trạng thái không hợp lệ | Sealed variants: thành công **hoặc** lỗi |
| Record chứa `List` mutable | Giá trị bên trong có thể đổi | Defensive copy và chính sách phần tử bất biến |
| Record chứa mảng và so bằng `equals` | So tham chiếu mảng, không so nội dung | Dùng cấu trúc khác hoặc định nghĩa equality nhất quán |
| Constructor nhận nhiều `long` cùng vai trò mơ hồ | Dễ đảo thứ tự tham số | Factory có tên, component rõ hoặc kiểu miền |
| Trả object mutable rồi điền từng trường | Trạng thái nửa chừng, hiệu ứng ngầm | Trả giá trị trung gian có tên theo giai đoạn |
| Tạo record cho mọi phép cộng nhỏ | Bùng nổ abstraction, nhiều mã không cần thiết | Dùng primitive/biến cục bộ khi phù hợp |
| Tin record là “immutable sâu” | Tham chiếu con vẫn mutable | Xác định quyền sở hữu, copy và ranh giới dữ liệu |
| Đưa record vào API rồi bỏ kiểm tra lỗi | Bất biến không đúng ở mọi constructor | Kiểm tra ở constructor/factory hoặc trả Result |
| Giả định Java 17 có record destructuring | Mã không biên dịch | Accessor ở Java 17; record patterns ở Java 21 |
| Tin loại có tên giải quyết xung đột đồng thời | Lưu trạng thái vẫn có thể lost update | Revision, giao dịch và điều phối I/O |

## 21. Bài tập thực hành

### Bài 1 — Thay Object[] bằng record

Một hàm đang trả `new Object[] {name, age, active}`. Hãy định nghĩa record có tên thể hiện **tên hiển thị, tuổi và trạng thái hoạt động**, viết lại hàm trả record và xóa các cast ở phía người gọi. Chỉ ra một lỗi đảo vị trí mà compiler có thể ngăn khi các thành phần có kiểu khác nhau.

### Bài 2 — Pair hay kiểu nghiệp vụ?

Phân loại trường hợp sau: nên dùng `Pair<A,B>`, `Map.Entry<K,V>` hay record có tên?

1. Thuật toán `zip` ghép phần tử ở cùng vị trí của hai danh sách bất kỳ.
2. Một bảng thống kê trả `totalCents` và `taxCents`.
3. Một thao tác duyệt `Map` tạo `key` và `value`.
4. Một phép tính hình học trả `latitude` và `longitude`.

Giải thích dựa trên **ý nghĩa dữ liệu**, không chỉ số lượng thành phần.

### Bài 3 — Constructor bảo vệ bất biến

Viết `record Percentage(int value)` chỉ nhận `0..100`. Thêm factory hoặc phương thức tạo `DiscountedPrice` từ `subtotalCents` và phần trăm giảm giá. Quy định rõ cách làm tròn khi tính tiền từ phần trăm và cách xử lý số học vượt phạm vi.

### Bài 4 — Kiểu trung gian cho pipeline

Cho một danh sách dòng hàng thô gồm `sku`, số lượng dưới dạng chuỗi và đơn giá dưới dạng chuỗi. Hãy thiết kế `RawLine`, `AcceptedLine`, `PricedLine` và kiểu lỗi. Nêu chữ ký hàm cho ba bước **parse/validate**, **price**, **summarize**, rồi viết ít nhất một bước bằng `Stream.map`.

### Bài 5 — Bảo vệ component List

Viết `record Group(List<String> members)` có constructor tạo bản sao không thể sửa. Thử sửa danh sách truyền vào sau khi tạo record và thử gọi `group.members().add(...)`. Giải thích sự khác biệt giữa danh sách không thể sửa và **từng phần tử bên trong** có bất biến hay không.

### Bài 6 — Vì sao record với int[] khó có value semantics?

Tạo hai record `Samples(int[] values)` từ hai mảng khác instance nhưng chứa cùng các số. Dự đoán kết quả `equals` và nêu cách cải thiện nếu cần so nội dung. Giải thích vì sao cần giữ `equals` và `hashCode` nhất quán khi định nghĩa lại.

### Bài 7 — Product type và sum type

Thiết kế phép tra một sản phẩm có ba trường hợp: `Found(Product)`, `NotFound(sku)` và `Unavailable(reason)`. Sử dụng `sealed interface` và các record triển khai. Viết một hàm xử lý từng nhánh bằng `instanceof` phù hợp Java 17; giải thích vì sao `record ProductOrError(Product, String)` với hai trường nullable là mô hình yếu hơn.

### Bài 8 — Hợp thành hàm qua kiểu có tên

Viết `Function<AcceptedLine,PricedLine>` và `Function<PricedLine,String>`, hợp thành qua `andThen`. Sau đó thêm bước parse có thể thất bại trả `Outcome<AcceptedLine,Issue>`. Giải thích vì sao lúc này cần `map`/`flatMap` của kiểu kết quả, thay vì gọi `andThen` trên một `Function` thông thường và bỏ qua trường hợp lỗi.

### Bài 9 — Kiểu cục bộ hay kiểu public?

Giả sử một phép tính trung bình dùng cặp `sum/count` chỉ trong một hàm; trong khi một báo giá được trao đổi giữa controller, service và UI. Hãy quyết định kiểu nào nên là local record, kiểu nào nên là public record hoặc class miền. Nêu tác động của quyết định đến việc đổi API sau này.

### Bài 10 — Tối ưu và đo lường

Thiết kế hai cách tính tổng tiền từ hàng triệu dòng: (a) tạo `PricedLine` cho từng dòng rồi tổng hợp; (b) dùng phép `mapToLong` trực tiếp mà không giữ record trung gian. Xác định khi nào cần giữ metadata theo dòng, khi nào không, và đề xuất cách đo allocation/GC/throughput trước khi chọn một cách cho production.

## 22. Quy trình ra quyết định khi cần nhiều giá trị

Trước khi trả một cặp hoặc tạo record mới, hãy tự hỏi:

1. **Kết quả có mấy thành phần và mỗi phần có nghĩa gì?** Đặt tên theo nghiệp vụ thay vì theo vị trí nếu chúng mang vai trò khác nhau.
2. **Đó là “có tất cả” hay “một trong nhiều trường hợp”?** Dùng product type cho nhiều component cùng tồn tại, dùng sum type cho thành công/thất bại hoặc biến thể miền.
3. **Có bất biến cần bảo vệ không?** Đưa kiểm tra vào constructor/factory hoặc loại kết quả có lỗi tường minh.
4. **Có component mutable không?** Xác định ownership, defensive copy và equality.
5. **Kiểu chỉ phục vụ một bước hay đi qua ranh giới module?** Local record, nested record hoặc public type theo phạm vi thực.
6. **Đã có tên miền rõ chưa?** `Pair<A,B>` có thể đủ cho thuật toán zip, nhưng `PriceBreakdown` rõ hơn `Pair<Long,Long>`.
7. **Có cần giữ kết quả trung gian không?** Nếu chỉ cần một tổng và không dùng metadata từng dòng, tránh lưu danh sách chỉ để rồi bỏ đi.
8. **Bước nào có thể thất bại?** Chữ ký nên diễn đạt rõ `Result`/`Optional` thay vì dấu hiệu ngầm.
9. **Ranh giới I/O nằm ở đâu?** Kết quả record trong bộ nhớ không tự ghi database hay bảo đảm tính nhất quán.
10. **Đánh đổi đã đo chưa?** Kiểm tra khả năng đọc/kiểm thử trước, sau đó đo chi phí thực ở đường xử lý nóng.

## Ghi nhớ

**Một kiểu có tên giúp biến “hai hoặc nhiều giá trị trả về” thành “một kết quả có ý nghĩa”.** `Pair<A,B>` và cấu trúc theo vị trí phù hợp với một số thuật toán ngắn, nhưng trong nghiệp vụ, `record` với các component có tên thường diễn đạt hợp đồng tốt hơn, giảm cast, giảm nhầm thứ tự và tạo chỗ đặt bất biến.

Khi kết quả là **nhiều thành phần cùng tồn tại**, hãy nghĩ đến **product type** như record. Khi kết quả là **thành công hoặc một dạng thất bại**, hãy nghĩ đến **sum type** với sealed variants hoặc một `Result` được thiết kế tốt. Các **kiểu trung gian** như `AcceptedLine` và `PricedLine` giúp pipeline dễ suy luận, giữ các bước `map`/`flatMap` đúng ngữ nghĩa, và tách việc tính toán thuần khỏi tác dụng phụ.

Record không tự làm dữ liệu bất biến sâu, không loại bỏ mọi cấp phát, không bảo vệ khỏi lỗi số học và không giải quyết xung đột lưu trữ. Hãy chọn kiểu theo **ý nghĩa, bất biến và phạm vi sử dụng**, rồi đo hiệu năng khi cần. Đó là cách dùng mô hình dữ liệu Java để hỗ trợ tư duy lập trình hàm mà vẫn giữ phần mềm thực tế dễ hiểu và dễ bảo trì.
