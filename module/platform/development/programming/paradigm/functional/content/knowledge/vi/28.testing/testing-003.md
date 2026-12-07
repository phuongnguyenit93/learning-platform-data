# Kiểm thử dựa trên thuộc tính (property-based testing)

Trong kiểm thử truyền thống, chúng ta thường chọn một vài đầu vào và viết kết quả mong đợi: `sum(2, 3) == 5`, `reverse([1, 2]) == [2, 1]`. Những ví dụ ấy hữu ích, nhưng không thể đại diện cho mọi danh sách rỗng, giá trị biên, chuỗi Unicode, tập phần tử trùng hoặc những cách tổ hợp đầu vào mà người viết test chưa nghĩ đến.

**Property-based testing (PBT) — kiểm thử dựa trên thuộc tính** thay đổi câu hỏi. Thay vì chỉ hỏi «với dữ liệu A thì đáp án là B?», ta phát biểu **quy luật phải đúng với cả một miền đầu vào**, sau đó sinh nhiều trường hợp để tìm **phản ví dụ**. Khi có phản ví dụ, công cụ phù hợp còn có thể **thu nhỏ đầu vào gây lỗi** (*shrinking*) để việc sửa lỗi dễ hơn.

Tư duy này đặc biệt thích hợp với **lập trình hàm**: hàm thuần dễ gọi lặp lại với đầu vào được sinh, dữ liệu bất biến giúp test không ảnh hưởng lẫn nhau, còn các luật như **phần tử đơn vị, tính kết hợp, hợp thành, Functor và Monad** cung cấp những thuộc tính mang ý nghĩa sâu hơn một vài ví dụ cụ thể.

Bài thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**, kết nối PBT với việc suy luận về tác dụng phụ, bất biến dữ liệu, hàm bậc cao, phép hợp thành và các đánh đổi khi thiết kế phần mềm bằng Java.

> **Ngôn ngữ:** Ví dụ dùng Java 17 trở lên. Một số đoạn minh họa dùng thư viện PBT **jqwik** bên cạnh JUnit; chúng là ví dụ về cú pháp và cách thiết kế kiểm thử, không yêu cầu chạy công cụ bên ngoài trong bài học này. Những phiên bản và cấu hình cụ thể nên theo bộ công cụ của dự án. Các đoạn có tên lớp trùng nhau được hiểu là ví dụ độc lập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kiểm thử ví dụ** (*example-based testing*) với **property-based testing**, và biết khi nào cần phối hợp cả hai.
2. Biến một quy tắc thành thuộc tính định lượng «với mọi đầu vào hợp lệ» và chỉ ra **tiền điều kiện, bất biến, hậu điều kiện**.
3. Nhận biết các dạng thuộc tính: **round-trip**, **idempotence**, **involution**, **metamorphic**, **quan hệ giữa hai cách thực hiện** và **luật đại số**.
4. Thiết kế **generator** bao phủ giá trị thường, giá trị biên, cấu trúc lồng nhau và dữ liệu không hợp lệ theo chủ đích.
5. Hiểu **seed/replay**, **shrinking**, số lần thử, phân phối dữ liệu, trường hợp bị loại và các giới hạn của test ngẫu nhiên.
6. Viết PBT cho Java bằng một harness sinh dữ liệu đơn giản và một ví dụ dựa trên **jqwik**.
7. Kiểm các luật của phép gộp, `map`, `flatMap`, những mô hình bất biến và hàm thuần.
8. Tránh **thuộc tính yếu**, **kiểm thử lặp lại đúng thuật toán đang test**, **giả định sai về tràn số**, **test có side effect** và **flakiness do concurrency**.

## 2. Bản chất của một thuộc tính

Một property thường có dạng:

\[
\forall x \in D,\quad P(x)
\]

với:

- \(D\): **miền đầu vào hợp lệ** được đặc tả.
- \(P(x)\): một mệnh đề về kết quả và hành vi của chương trình.
- Bộ sinh dữ liệu cố gắng tạo ra nhiều \(x\in D\) để **bác bỏ** mệnh đề bằng phản ví dụ.

Ví dụ, với phép đảo danh sách `reverse`:

\[
\forall xs \in \operatorname{List}(T),\quad
\operatorname{reverse}(\operatorname{reverse}(xs))=xs.
\]

Ta không cần biết danh sách ngẫu nhiên ban đầu gồm những số nào; chỉ cần biết **đảo hai lần** phải khôi phục thứ tự ban đầu.

### PBT làm được gì và không làm được gì?

| Khả năng | Giới hạn |
|---|---|
| Thử nhiều đầu vào và tổ hợp ngoài những ví dụ đã viết tay | Không tự duyệt vô hạn đầu vào |
| Tìm phản ví dụ cho một property sai | Không chứng minh property đúng với mọi giá trị chỉ bằng test hữu hạn |
| Thu nhỏ nhiều phản ví dụ thành đầu vào dễ đọc | Không bảo đảm phản ví dụ nhỏ nhất theo mọi tiêu chí |
| Dùng seed giúp tái lập nhiều trường hợp lỗi | Không tái lập chắc chắn lịch chạy đa luồng hoặc môi trường bên ngoài |
| Phát hiện sai lệch giữa đặc tả và implementation | Không có tác dụng nếu property phát biểu sai hoặc quá yếu |

**PBT không thay thế chứng minh.** Nó là cách tìm phản ví dụ có hệ thống hơn, và rất hiệu quả khi đi cùng lập luận toán học, kiểm thử ví dụ, kiểm thử tích hợp và code review.

## 3. Từ kiểm thử ví dụ đến kiểm thử thuộc tính

Giả sử có một hàm đảo danh sách:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static <T> List<T> reversed(List<T> source) {
    List<T> result = new ArrayList<>(source);
    Collections.reverse(result);
    return result;
}
~~~

**Kiểm thử ví dụ**:

~~~java
assert reversed(List.of(1, 2, 3))
    .equals(List.of(3, 2, 1));

assert reversed(List.of()).isEmpty();
~~~

**Thuộc tính tổng quát**:

~~~java
static <T> void verifyDoubleReverse(List<T> input) {
    List<T> actual = reversed(reversed(input));
    assert actual.equals(input);
}
~~~

Hàm `verifyDoubleReverse` chưa phải bộ PBT hoàn chỉnh: nó là **một mệnh đề có thể gọi với bất kỳ danh sách nào**. Khi kết hợp với generator, test runner sẽ gọi nó trên nhiều danh sách khác nhau.

Với hàm `reversed` ở trên, ta còn có thể kiểm:

~~~java
static <T> void verifyReverseProperties(List<T> input) {
    List<T> result = reversed(input);

    assert result.size() == input.size();
    assert reversed(result).equals(input);
    assert input.isEmpty()
        || java.util.Objects.equals(
            result.get(0),
            input.get(input.size() - 1)
        );
}
~~~

Mỗi câu khẳng định bảo vệ một đặc tính khác nhau: **độ dài**, **phép đảo là nghịch đảo của chính nó**, và **đảo vị trí đầu/cuối**.

## 4. Từ yêu cầu nghiệp vụ thành thuộc tính kiểm tra được

Đầu tiên, đừng viết generator. Hãy viết rõ:

1. **Hàm cần kiểm:** nhận gì, trả gì, có thay đổi state nào?
2. **Miền hợp lệ:** giá trị nào phải được chấp nhận, giá trị nào phải bị từ chối?
3. **Bất biến:** điều gì không đổi sau thao tác?
4. **Quan hệ đầu vào–đầu ra:** thuộc tính nào đúng mà không cần biết kết quả chính xác từng lần?
5. **Những quan sát quan trọng:** giá trị, thứ tự, ngoại lệ, tác dụng phụ, thời gian, hay tài nguyên?

Ví dụ đặc tả của một hàm `normalizeName`:

~~~java
static String normalizeName(String input) {
    return input.trim().toLowerCase(java.util.Locale.ROOT);
}
~~~

Các property có thể kiểm:

- **Idempotence:** chuẩn hóa hai lần giống một lần.
- **Không có khoảng trắng đầu/cuối theo `trim`:** kết quả bằng chính phiên bản đã `trim`.
- **Không null:** nếu input không null, output không null.
- **Determinism theo môi trường đã cố định:** với cùng input, kết quả như nhau.

~~~java
static void verifyNormalize(String s) {
    String once = normalizeName(s);
    String twice = normalizeName(once);

    assert once.equals(twice);
    assert once.equals(once.trim());
}
~~~

**Cẩn trọng:** `String.trim()` không định nghĩa cùng tập ký tự trắng với `strip()`. Đừng viết property «mọi ký tự Unicode whitespace đều biến mất» nếu implementation chỉ dùng `trim`.

## 5. Một thuộc tính yếu có thể cho test xanh giả

Xét một hàm sắp xếp danh sách số:

~~~java
static List<Integer> sortAscending(List<Integer> source) {
    List<Integer> result = new ArrayList<>(source);
    result.sort(Integer::compareTo);
    return result;
}
~~~

Thuộc tính **kết quả đã được sắp tăng** là cần thiết:

~~~java
static boolean isNonDecreasing(List<Integer> values) {
    for (int i = 1; i < values.size(); i++) {
        if (values.get(i - 1) > values.get(i)) {
            return false;
        }
    }
    return true;
}
~~~

Nhưng property chỉ kiểm `isNonDecreasing(sortAscending(xs))` **không đủ**. Một implementation sai luôn trả danh sách rỗng cũng thỏa điều kiện «danh sách đã được sắp».

Cần thêm luật **bảo toàn đa tập phần tử** (*multiset*), tức là cùng giá trị phải xuất hiện cùng số lần:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static Map<Integer, Long> frequencies(List<Integer> values) {
    Map<Integer, Long> result = new HashMap<>();
    for (int value : values) {
        result.merge(value, 1L, Long::sum);
    }
    return result;
}

static void verifySort(List<Integer> input) {
    List<Integer> output = sortAscending(input);

    assert isNonDecreasing(output);
    assert frequencies(output).equals(frequencies(input));
}
~~~

Kết hợp hai luật sẽ bắt được nhiều lỗi hơn:

- «Chỉ sắp mà làm mất phần tử» vi phạm tần suất.
- «Giữ đủ phần tử nhưng chưa sắp» vi phạm thứ tự.
- «Làm mất bản ghi trùng» vi phạm tần suất dù đầu ra vẫn tăng.

### Bài học quan trọng

Một property có vẻ hợp lý nhưng **không đủ mạnh để phân biệt implementation đúng với implementation sai**. Hãy thử tự nghĩ ra một hàm sai cố tình vượt qua test; nếu làm được, bổ sung luật độc lập.

## 6. Các họ property thường dùng

| Loại thuộc tính | Dạng khái quát | Ví dụ |
|---|---|---|
| **Invariant** | \(I(f(x))\) | Danh sách sau sort luôn có thứ tự |
| **Round-trip** | \(decode(encode(x))=x\) | Mã hóa rồi giải mã |
| **Idempotence** | \(f(f(x))=f(x)\) | Chuẩn hóa dữ liệu |
| **Involution** | \(f(f(x))=x\) | Đảo danh sách hai lần |
| **Metamorphic** | \(f(g(x))=h(f(x))\) | Thêm phần tử thay đổi tổng theo quy luật |
| **Model/reference** | \(impl(x)=model(x)\) | Bản tối ưu so với bản đơn giản tin cậy |
| **Đại số** | Luật identity/associativity | Phép gộp trong Collector |
| **Không làm thay đổi input** | \(input_{after}=input_{before}\) | Hàm nhận collection chỉ đọc |
| **Điều kiện lỗi** | Input vi phạm invariant phải bị từ chối | Constructor của value object |

Không phải hàm nào cũng có một luật đẹp. Với chức năng chứa quy tắc nghiệp vụ phức tạp, có thể cần kết hợp **thuộc tính yếu vừa đủ**, **bảng quyết định**, **test ví dụ** và một **model độc lập**.

## 7. Generator là một phần của đặc tả

Một property thường phát biểu:

\[
\forall x\in D:\ P(x).
\]

Nhưng trong thực tế, framework chỉ thử một **mẫu hữu hạn** do generator tạo. Vì vậy chất lượng test phụ thuộc mạnh vào **phân phối của generator**.

Một generator tốt cần:

- Chỉ sinh **đầu vào hợp lệ** khi đang kiểm luật chỉ đúng trên miền hợp lệ.
- Có generator riêng cho **đầu vào không hợp lệ** khi kiểm validation.
- Có cơ hội cao tạo **giá trị biên**: rỗng, một phần tử, trùng giá trị, số cực trị.
- Bao phủ **hình dạng dữ liệu**: danh sách dài/ngắn, nested list, chuỗi Unicode, giá trị đặc biệt.
- Cho phép **replay** bằng seed hoặc thông tin mẫu đã lưu.
- Hỗ trợ **shrinking** hoặc thiết kế cấu trúc dễ thu nhỏ.

### Generator không chỉ là «lấy số random»

Nếu test logic phân loại mức giá, generator chỉ sinh số từ `100` tới `200` sẽ hiếm khi phát hiện bug tại `0`, số âm hoặc `Long.MAX_VALUE`. Nếu một validation yêu cầu danh sách không rỗng, generator toàn danh sách rỗng cũng không thử được logic bên trong.

**Nêu rõ miền và phân phối trước khi chọn số lần thử.** Mười nghìn ví dụ từ một miền quá hẹp có thể kém giá trị hơn vài trăm ví dụ được thiết kế tốt.

## 8. Giá trị biên phải được sinh có chủ đích

Với số nguyên Java, các trường hợp đáng quan tâm gồm:

- `0`, `1`, `-1`.
- `Integer.MIN_VALUE` và `Integer.MAX_VALUE`.
- Hai giá trị nằm hai bên ngưỡng nghiệp vụ.
- Các giá trị làm phép cộng/nhân **tràn số**.

Ví dụ một property dễ viết sai:

~~~java
static void wrongProperty(int x) {
    assert Math.abs(x) >= 0;
}
~~~

Với `x == Integer.MIN_VALUE`, `Math.abs(x)` vẫn là `Integer.MIN_VALUE` do không có số nguyên dương `int` tương ứng. Thuộc tính trên **sai trên toàn miền `int`**.

Có hai cách xử lý đúng:

**A. Đổi miền:** chỉ phát biểu property cho \(x \ne \text{Integer.MIN_VALUE}\).

~~~java
static void propertyForRestrictedDomain(int x) {
    if (x == Integer.MIN_VALUE) {
        return; // Chỉ là ví dụ giới hạn miền.
    }
    assert Math.abs(x) >= 0;
}
~~~

**B. Đổi kiểu số hoặc hợp đồng:** chuyển sang `long` trước khi lấy trị tuyệt đối của một `int`.

~~~java
static void propertyUsingLong(int x) {
    long magnitude = Math.abs((long) x);
    assert magnitude >= 0L;
}
~~~

Khi test bằng framework, nên tạo **generator đúng miền** thay vì `return` từ hàng nghìn trường hợp bị loại. Thuộc tính phải khớp **ngữ nghĩa ngôn ngữ**, không chỉ phép tính trên số nguyên toán học.

## 9. Harness sinh dữ liệu tối thiểu bằng Java thuần

Ta có thể tự viết một vòng lặp sinh đầu vào có seed để hiểu cơ chế PBT:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

public class PropertyHarness {
    static List<Integer> reversed(List<Integer> input) {
        List<Integer> copy = new ArrayList<>(input);
        java.util.Collections.reverse(copy);
        return copy;
    }

    static List<Integer> randomList(
        SplittableRandom random
    ) {
        int size = random.nextInt(0, 51);
        List<Integer> result = new ArrayList<>();
        for (int i = 0; i < size; i++) {
            result.add(random.nextInt(-100, 101));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        SplittableRandom random = new SplittableRandom(seed);

        for (int trial = 0; trial < 1_000; trial++) {
            List<Integer> input = randomList(random);
            List<Integer> result = reversed(reversed(input));

            if (!result.equals(input)) {
                throw new AssertionError(
                    "seed=" + seed
                    + ", trial=" + trial
                    + ", input=" + input
                );
            }
        }
    }
}
~~~

Điểm quan trọng:

1. `SplittableRandom(seed)` tạo chuỗi pseudo-random có thể tái lập khi giữ nguyên mã và điều kiện chạy thích hợp.
2. Test lặp **nhiều dữ liệu khác nhau**, không chỉ một trường hợp được chọn tay.
3. Khi lỗi, ghi **seed, thứ tự thử và đầu vào gây lỗi** để có đường tái hiện.
4. Mẫu này **chưa có shrinking**, phân phối dữ liệu còn đơn giản và thiếu báo cáo coverage.

Đây là cách học cơ chế. Với dự án thực tế, dùng một framework PBT có generator composition, shrinking và báo cáo phản ví dụ sẽ tiết kiệm công sức hơn.

## 10. Ví dụ với jqwik: một thuộc tính có thể chạy lặp lại

**jqwik** là một thư viện property-based testing cho JVM, tích hợp với hệ sinh thái JUnit Platform. Ví dụ cú pháp điển hình:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

import static org.junit.jupiter.api.Assertions.assertTrue;

class AbsProperties {
    @Property(tries = 300)
    void magnitudeOfSmallIntIsNonNegative(
        @ForAll @IntRange(min = -10_000, max = 10_000) int value
    ) {
        assertTrue(Math.abs(value) >= 0);
    }
}
~~~

Generator ở đây **giới hạn miền** để không có `Integer.MIN_VALUE`; property đúng với miền đã khai báo. `@Property(tries = 300)` yêu cầu chạy nhiều lần thử theo cơ chế framework, không có nghĩa 300 giá trị chắc chắn khác nhau.

### Thử toàn miền bằng một thuộc tính đúng hơn

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class FullIntMagnitudeProperties {
    @Property(tries = 500)
    void magnitudeInLongIsNonNegative(@ForAll int value) {
        assertTrue(Math.abs((long) value) >= 0L);
    }
}
~~~

Để thực sự **nhắm vào** `Integer.MIN_VALUE`, hãy bổ sung một test biên cụ thể hoặc generator có trọng số; không chờ nó xuất hiện tình cờ từ một phân phối đều khổng lồ.

**Cấu hình:** Dự án cần đưa jqwik và các thành phần JUnit cần thiết vào cấu hình test, rồi chạy qua JUnit Platform. Chữ ký và annotation phải khớp phiên bản thư viện đã chọn; không cần tự viết runner ngẫu nhiên để thay thế framework.

## 11. Sinh danh sách và kiểm luật đảo

Với jqwik, có thể khai báo generator trả `List<Integer>`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReverseProperties {
    static List<Integer> reverse(List<Integer> input) {
        List<Integer> copy = new ArrayList<>(input);
        Collections.reverse(copy);
        return copy;
    }

    @Property(tries = 500)
    void reverseTwiceRestoresInput(@ForAll List<Integer> input) {
        assertEquals(input, reverse(reverse(input)));
    }
}
~~~

Đây là property **involution**. Bởi test chỉ cần quan hệ sau hai lần đảo, generator có thể sinh nhiều kích thước và nội dung.

Tuy nhiên, luật đảo hai lần **chưa đủ để chứng minh phép đảo đúng**: một hàm **không đổi gì cả** cũng thỏa `f(f(xs))=xs`. Hãy kiểm thêm quan hệ vị trí:

~~~java
static void verifyPositionLaw(List<Integer> input) {
    List<Integer> result = ReverseProperties.reverse(input);
    int size = input.size();

    for (int i = 0; i < size; i++) {
        assert java.util.Objects.equals(
            input.get(i),
            result.get(size - 1 - i)
        );
    }
}
~~~

**Không chỉ dựa vào một luật đẹp.** Kết hợp các luật độc lập giúp giảm nguy cơ một implementation sai tình cờ thỏa property.

## 12. Generator có tên và miền dữ liệu rõ

Thay vì để framework tự suy mọi dữ liệu, ta có thể định nghĩa một generator được đặt tên:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PositiveEvenProperties {
    @Provide
    Arbitrary<Integer> positiveEvens() {
        return Arbitraries.integers()
            .between(1, 10_000)
            .filter(n -> n % 2 == 0);
    }

    @Property
    void generatedValuesSatisfyDomain(
        @ForAll("positiveEvens") int value
    ) {
        assertTrue(value > 0);
        assertTrue(value % 2 == 0);
    }
}
~~~

Ví dụ này diễn đạt miền rõ, nhưng dùng `filter` trong generator có thể tạo ra **nhiều mẫu bị loại** nếu điều kiện hiếm. Với số chẵn, thường tốt hơn là sinh \(k\) rồi ánh xạ \(2k\):

~~~java
@Provide
Arbitrary<Integer> positiveEvensWithoutRejecting() {
    return Arbitraries.integers()
        .between(1, 5_000)
        .map(k -> k * 2);
}
~~~

Vì `k` được giới hạn, phép nhân `2` không tràn. Generator kiểu **xây đúng dữ liệu ngay từ đầu** thường có tỷ lệ mẫu hợp lệ cao và shrinking dễ dự đoán hơn generator phải bỏ rất nhiều mẫu.

## 13. Tiền điều kiện: đừng loại bỏ gần hết dữ liệu

Giả sử property chỉ có ý nghĩa với danh sách không rỗng:

\[
\forall xs,\quad |xs|>0\Rightarrow \min(xs)\le\max(xs).
\]

Một cách kiểm thử là **giới hạn miền generator** để chỉ sinh danh sách có ít nhất một phần tử. Với jqwik:

~~~java
import java.util.List;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class MinMaxProperties {
    @Provide
    Arbitrary<List<Integer>> nonEmptyLists() {
        return Arbitraries.integers()
            .between(-100, 100)
            .list()
            .ofMinSize(1)
            .ofMaxSize(50);
    }

    @Property
    void minDoesNotExceedMax(
        @ForAll("nonEmptyLists") List<Integer> xs
    ) {
        int min = xs.stream().mapToInt(Integer::intValue)
            .min().orElseThrow();
        int max = xs.stream().mapToInt(Integer::intValue)
            .max().orElseThrow();

        assertTrue(min <= max);
    }
}
~~~

Nếu dùng generator toàn danh sách rỗng rồi kiểm `if (xs.isEmpty()) return;`, số lượt thử hữu ích có thể rất thấp. Một test báo **300 lần gọi** chưa chắc đã kiểm 300 dữ liệu thật sự thuộc miền.

**Đếm dữ liệu thực sự được kiểm.** Framework PBT thường có cơ chế báo trường hợp bị loại, thống kê hoặc làm rõ tiền điều kiện; hãy dùng chúng thay vì che bộ lọc trong test body.

## 14. Shrinking: từ lỗi phức tạp về phản ví dụ nhỏ

Giả sử một implementation sai làm mất các phần tử trùng:

~~~java
static List<Integer> wrongSort(List<Integer> values) {
    return values.stream()
        .distinct()   // BUG: sắp xếp không được tự xóa phần tử trùng.
        .sorted()
        .toList();
}
~~~

Một generator có thể tìm lỗi ở đầu vào dài:

~~~text
[7, -2, 7, 0, 9, -2, 3, 9, 5, 1, ...]
~~~

Nếu property yêu cầu bảo toàn đa tập phần tử, ta chỉ cần phản ví dụ nhỏ:

~~~text
[1, 1]
~~~

`wrongSort([1,1]) == [1]`: phần tử bị mất ngay lập tức rõ ràng.

**Shrinking** là quá trình tìm đầu vào đơn giản hơn nhưng **vẫn làm property thất bại**:

- Giảm độ dài list.
- Giảm độ lớn các số.
- Loại bỏ thành phần không cần thiết.
- Thu gọn cây, chuỗi hoặc cấu trúc lồng nhau.

Không phải công cụ nào cũng dùng cùng chiến lược shrink, và phản ví dụ cuối cùng không nhất thiết là nhỏ nhất theo toán học. Điều quan trọng là nó **dễ hiểu, tái lập và còn giữ lỗi**.

### Không phá điều kiện miền khi shrink

Nếu property yêu cầu ngày kết thúc không sớm hơn ngày bắt đầu, shrinker phải giữ miền hoặc công cụ phải lọc các candidate không hợp lệ. Phản ví dụ vi phạm **tiền điều kiện** không chứng minh implementation sai trong miền đã hứa.

Generator và shrinker nên được thiết kế **cùng với invariant miền**, nhất là với kiểu phức tạp.

## 15. Seed, replay và hồ sơ phản ví dụ

Một lần PBT thất bại cần tạo được thông tin để tái hiện:

~~~text
Property: sortedResultPreservesFrequency
Seed: 20261207
Case: 184
Input: [1, 1]
Expected law: same multiset as input
Actual: [1]
~~~

Seed có ích khi:

- Generator là pseudo-random có thể tái lập.
- Cấu hình kích thước/phân phối, test code và môi trường phù hợp.
- Không có side effect ngoài hoặc lịch đa luồng chưa được kiểm soát làm thay đổi kết quả.

Nếu test chỉ lưu seed mà không lưu **đầu vào đã shrink** hoặc phiên bản generator, việc tái hiện về sau có thể khó khi generator thay đổi. Với lỗi quan trọng, nên giữ cả **phản ví dụ tối giản thành regression test ví dụ**.

### Replay không đồng nghĩa chứng minh lỗi đã hết

Sửa để `[1,1]` pass là cần thiết, nhưng không đủ. Sau sửa, chạy lại property trên nhiều dữ liệu khác để tìm lỗi mới. Một sửa đổi chỉ xử lý đúng phản ví dụ được lưu có thể vẫn sai trên các trường hợp gần đó.

## 16. Tính thuần khiến PBT đáng tin cậy hơn

Một **pure function** với đầu vào bất biến:

- Không phụ thuộc thứ tự chạy các ca kiểm thử.
- Không cần dọn database hoặc rollback để test tiếp.
- Có thể gọi nhiều lần bằng cùng dữ liệu để kiểm sự ổn định.
- Dễ sinh đầu vào và thu nhỏ phản ví dụ.

~~~java
record DiscountPolicy(int percent) {
    DiscountPolicy {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid percent");
        }
    }
}

static long discountedCents(long cents, DiscountPolicy policy) {
    if (cents < 0) {
        throw new IllegalArgumentException("negative cents");
    }
    long saved = Math.multiplyExact(cents, policy.percent()) / 100;
    return cents - saved;
}
~~~

Với miền `cents >= 0` không gây tràn `Math.multiplyExact`, ta có:

\[
0\le\operatorname{discounted}(c,p)\le c.
\]

~~~java
static void verifyDiscount(long cents, DiscountPolicy policy) {
    long result = discountedCents(cents, policy);
    assert result >= 0L;
    assert result <= cents;
}
~~~

**Phải giới hạn miền hoặc dùng kiểu số khác.** Nếu generator sinh `Long.MAX_VALUE` và `percent=100`, phép nhân tràn và hàm ném `ArithmeticException`. Ta phải quyết định đây là **lỗi hợp đồng**, **trường hợp cần xử lý** hay **dữ liệu ngoài miền cho phép** trước khi viết property.

PBT làm lộ những câu hỏi thiết kế thật, không phải chỉ tăng số lần gọi một hàm.

## 17. Bất biến dữ liệu và property «không sửa đầu vào»

Một API biến đổi dữ liệu theo phong cách hàm thường hứa **không mutate tham số**:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> positiveSorted(List<Integer> input) {
    List<Integer> copy = new ArrayList<>(input);
    copy.removeIf(value -> value <= 0);
    copy.sort(Integer::compareTo);
    return List.copyOf(copy);
}
~~~

Để kiểm lời hứa:

~~~java
static void verifyDoesNotMutate(List<Integer> input) {
    List<Integer> before = new ArrayList<>(input);

    positiveSorted(input);

    assert input.equals(before);
}
~~~

Tuy nhiên, nếu input chứa **object mutable lồng nhau**, `new ArrayList<>(input)` chỉ sao chép tham chiếu phần tử. Một hàm thay đổi property của từng element có thể làm danh sách vẫn có «cùng phần tử» nhưng **trạng thái của phần tử đã thay đổi**.

**Bất biến nông khác bất biến sâu.** Generator các object lồng nhau và phép so snapshot phù hợp sẽ giúp kiểm đúng mức hợp đồng.

## 18. Luật của phép gộp: phần tử đơn vị và tính kết hợp

Đối với một cấu trúc gộp được, thường cần:

\[
\forall a,\quad e\otimes a=a\otimes e=a
\]

\[
\forall a,b,c,\quad
(a\otimes b)\otimes c=a\otimes(b\otimes c).
\]

Ví dụ cộng `BigInteger`:

~~~java
import java.math.BigInteger;

static void verifyBigIntegerMonoid(
    BigInteger a,
    BigInteger b,
    BigInteger c
) {
    BigInteger zero = BigInteger.ZERO;

    assert zero.add(a).equals(a);
    assert a.add(zero).equals(a);
    assert a.add(b).add(c).equals(a.add(b.add(c)));
}
~~~

Đây là luật thường dùng để chứng minh một `reduce` hoặc `Collector` có thể gộp các nhánh song song.

### Đừng dùng phép trừ như phép kết hợp

~~~java
int a = 10, b = 3, c = 2;

assert (a - b) - c != a - (b - c);
~~~

Với `reduce(identity, accumulator)` trong parallel Stream, phép gộp không kết hợp có thể tạo kết quả phụ thuộc cây gộp. PBT có thể phát hiện bất đồng giữa các phân hoạch, nhưng **lý do lỗi** cần được giải thích bằng luật đại số.

### Với số thực phải nêu sai số

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

Phép cộng `double` không kết hợp chính xác do làm tròn. Nếu property yêu cầu bit-for-bit equality trên mọi bộ ba `double`, **property sai**, không phải Java sai. Cần thiết kế sai số chấp nhận, mô hình số chính xác hơn hoặc giới hạn miền.

## 19. Luật Functor của map

Trong lập trình hàm, một phép `map` tuân luật Functor có hai property chính:

**Identity:**

\[
\operatorname{map}(\operatorname{id},xs)=xs.
\]

**Composition:**

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Với Java `List`:

~~~java
import java.util.List;
import java.util.function.Function;

static void verifyMapLaws(List<Integer> xs) {
    Function<Integer, Integer> f = x -> x + 1;
    Function<Integer, String> g = x -> "N=" + x;

    List<Integer> mappedIdentity = xs.stream()
        .map(Function.identity())
        .toList();
    assert mappedIdentity.equals(xs);

    List<String> twoMaps = xs.stream()
        .map(f)
        .map(g)
        .toList();

    List<String> composed = xs.stream()
        .map(f.andThen(g))
        .toList();

    assert twoMaps.equals(composed);
}
~~~

Với đầu vào ổn định và các hàm thuần, hai pipeline cho cùng giá trị/thứ tự. Đừng đưa `System.out.println` hay mutation vào `f`/`g` rồi tuyên bố luật vẫn giữ mọi **hiệu ứng quan sát**: luật Functor nói về phép ánh xạ phù hợp, không về thứ tự side effect tùy ý.

**Thêm lưu ý:** trong `f`, phép cộng `int` có thể tràn nhưng vẫn là phép biến đổi xác định theo ngữ nghĩa Java, và hai cách viết đang thực hiện cùng phép biến đổi theo từng phần tử.

## 20. Luật Monad của Optional.flatMap

Java `Optional<T>` có thể dùng để minh họa phép nối các tính toán có thể vắng mặt. Với hàm không trả null và các giá trị hợp lệ, kiểm ba luật:

**Left identity:**

\[
\operatorname{Optional.of}(x).\operatorname{flatMap}(f)=f(x).
\]

**Right identity:**

\[
m.\operatorname{flatMap}(\operatorname{Optional::of})=m.
\]

**Associativity:**

\[
m.\operatorname{flatMap}(f).\operatorname{flatMap}(g)
=m.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

~~~java
import java.util.Optional;
import java.util.function.Function;

static void verifyOptionalLaws(int value, boolean present) {
    Function<Integer, Optional<Integer>> positive =
        x -> x > 0 ? Optional.of(x) : Optional.empty();

    Function<Integer, Optional<String>> label =
        x -> Optional.of("N=" + x);

    Optional<Integer> m = present
        ? Optional.of(value)
        : Optional.empty();

    assert Optional.of(value).flatMap(positive)
        .equals(positive.apply(value));

    assert m.flatMap(Optional::of).equals(m);

    Optional<String> left = m.flatMap(positive).flatMap(label);
    Optional<String> right = m.flatMap(
        x -> positive.apply(x).flatMap(label)
    );

    assert left.equals(right);
}
~~~

Hãy sinh cả **`present=true`**, **`present=false`**, **số dương** và **số không dương**. Nếu generator luôn tạo `Optional.empty()`, test associativity sẽ đi qua rất ít nhánh quan trọng. Đây là ví dụ rõ ràng của việc **phân phối generator ảnh hưởng chất lượng luật kiểm thử**.

## 21. Collector: kiểm thử bằng nhiều phân hoạch

Một collector đúng phải cho kết quả có ý nghĩa tương đương khi:

- Accumulate toàn nguồn một lượt.
- Chia thành hai phần, accumulate riêng rồi combine.
- Chia thành ba phần, gộp theo các cây khác nhau.

Ví dụ đơn giản một accumulator đếm và tổng số nguyên:

~~~java
import java.math.BigInteger;

record Stats(long count, BigInteger sum) {}

final class StatsBox {
    long count;
    BigInteger sum = BigInteger.ZERO;

    void add(long value) {
        count = Math.addExact(count, 1L);
        sum = sum.add(BigInteger.valueOf(value));
    }

    StatsBox combine(StatsBox other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}
~~~

Một property có thể so từng điểm cắt:

~~~java
import java.util.List;

static StatsBox fold(List<Long> values) {
    StatsBox box = new StatsBox();
    for (long value : values) {
        box.add(value);
    }
    return box;
}

static void verifySplits(List<Long> xs) {
    Stats expected = fold(xs).finish();

    for (int cut = 0; cut <= xs.size(); cut++) {
        Stats actual = fold(xs.subList(0, cut))
            .combine(fold(xs.subList(cut, xs.size())))
            .finish();

        assert actual.equals(expected);
    }
}
~~~

Chạy trên dữ liệu rỗng, một phần tử, trùng lặp, giá trị âm và `Long.MIN_VALUE`/`Long.MAX_VALUE`. Vì tổng dùng `BigInteger`, kết quả không bị tràn do các nhóm cộng khác nhau.

**Cực kỳ quan trọng:** `combine` **mutate container bên trái**. Mỗi lần kiểm cần `fold(...)` tạo **container độc lập**; tái sử dụng accumulator từ phép thử trước làm nhiễm dữ liệu và có thể khiến test kết luận sai.

### Phản ví dụ collector sai

~~~java
// SAI: bỏ qua toàn bộ phần bên phải.
StatsBox wrongCombine(StatsBox left, StatsBox right) {
    return left;
}
~~~

Một pipeline tuần tự có thể vẫn cho kết quả đúng vì combiner chưa được dùng. Property **chia nguồn rồi gộp** sẽ tìm ra lỗi ngay cả khi `parallelStream()` tình cờ không chia theo cách làm lộ sai lệch.

## 22. Metamorphic testing: khi không biết đáp án tuyệt đối

Không phải lúc nào ta cũng có một **oracle** biết kết quả chính xác cho từng đầu vào ngẫu nhiên. Metamorphic testing kiểm **quan hệ giữa hai lần chạy có liên quan**.

Ví dụ hàm đếm số phần tử đạt predicate `p`:

\[
\operatorname{count}_p(xs\mathbin{+\!\!+}ys)
=\operatorname{count}_p(xs)+\operatorname{count}_p(ys).
\]

~~~java
import java.util.ArrayList;
import java.util.List;

static long countEven(List<Integer> xs) {
    return xs.stream()
        .filter(x -> x % 2 == 0)
        .count();
}

static void verifyConcatenation(
    List<Integer> first,
    List<Integer> second
) {
    List<Integer> joined = new ArrayList<>(first);
    joined.addAll(second);

    assert countEven(joined)
        == countEven(first) + countEven(second);
}
~~~

Không cần biết chính xác có bao nhiêu số chẵn trong hai danh sách được sinh — chỉ cần tính chất **phân rã và cộng** đúng theo miền.

Một quan hệ khác: **thêm một số chẵn** làm số lượng phần tử chẵn tăng đúng một:

~~~java
static void verifyAppendingEven(List<Integer> xs, int n) {
    int even = n * 2; // Luôn chẵn trong ngữ nghĩa int Java.
    List<Integer> joined = new ArrayList<>(xs);
    joined.add(even);

    assert countEven(joined) == countEven(xs) + 1;
}
~~~

**Metamorphic property cần được chứng minh từ đặc tả**, không được đoán từ vài ví dụ. Khi bài toán có số học dấu phẩy động, thứ tự hoặc side effect, việc đổi input có thể thay đổi những quan sát mà quan hệ trên chưa bao quát.

## 23. Round-trip: encode/decode và các trường hợp không thể đảo

Với một cặp hàm serialize/parse có hợp đồng phù hợp:

\[
decode(encode(x)) = x.
\]

~~~java
record Pair(int left, int right) {}

static String encode(Pair value) {
    return value.left() + ":" + value.right();
}

static Pair decode(String encoded) {
    String[] parts = encoded.split(":", -1);
    if (parts.length != 2) {
        throw new IllegalArgumentException("invalid pair");
    }
    return new Pair(
        Integer.parseInt(parts[0]),
        Integer.parseInt(parts[1])
    );
}

static void verifyRoundTrip(Pair input) {
    assert decode(encode(input)).equals(input);
}
~~~

Generator cần tạo `Pair` với hai số `int` tùy ý; mã hóa trên dùng dấu phân cách không có trong biểu diễn số nguyên, nên không có ambiguity từ component.

**Chiều ngược lại** `encode(decode(text)) == text` **không đúng với mọi chuỗi hợp lệ theo parser** nếu parser cho phép nhiều cách biểu diễn cùng số:

~~~text
decode("01:2") = Pair(1,2)
encode(Pair(1,2)) = "1:2"
~~~

Lúc này, property đúng hơn là **canonicalization**:

\[
encode(decode(encode(x)))=encode(x).
\]

**Đừng yêu cầu round-trip ngược ở mức văn bản** khi hai biểu diễn có thể cùng ý nghĩa. Chỉ rõ đang so **giá trị miền** hay **chuỗi byte ban đầu**.

## 24. Model-based testing cho máy trạng thái

Một bộ xử lý có trạng thái như hàng đợi, stack hay phiên giao dịch khó diễn đạt chỉ bằng một thuộc tính đầu vào–đầu ra.

Ta có thể xây **mô hình tham chiếu đơn giản** rồi sinh cả một chuỗi thao tác:

~~~java
sealed interface QueueCommand permits Put, Take {}
record Put(int value) implements QueueCommand {}
record Take() implements QueueCommand {}
~~~

Với một danh sách lệnh được sinh, mô hình tham chiếu có thể dùng `ArrayList`:

- `Put(x)` thêm `x` vào cuối.
- `Take()` bỏ và trả đầu danh sách nếu còn phần tử.
- Luôn kiểm **phần tử trả về**, **số lượng** và **thứ tự còn lại**.

Implementation thật có thể dùng `ArrayDeque`. Với mỗi lệnh, so trạng thái quan sát được của implementation với model.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

static void verifyQueueCommands(List<QueueCommand> commands) {
    ArrayDeque<Integer> actual = new ArrayDeque<>();
    List<Integer> reference = new ArrayList<>();

    for (QueueCommand command : commands) {
        if (command instanceof Put put) {
            actual.addLast(put.value());
            reference.add(put.value());
        } else if (command instanceof Take) {
            Integer expected = reference.isEmpty()
                ? null
                : reference.remove(0);
            Integer observed = actual.pollFirst();
            assert java.util.Objects.equals(expected, observed);
        }

        assert actual.size() == reference.size();
        assert new ArrayList<>(actual).equals(reference);
    }
}
~~~

Trong ví dụ, tất cả thao tác chạy **tuần tự**; đây là model-based test cho **trạng thái logic**, chưa phải kiểm chứng tuyến tính hóa (*linearizability*) của một queue concurrent. Với cấu trúc đa luồng, cần mô hình lịch các thao tác chồng lấp và công cụ phân tích phù hợp.

### Shrink chuỗi thao tác

Một phản ví dụ có 100 lệnh thường khó đọc. Shrinker có thể thử:

- Xóa các lệnh không ảnh hưởng lỗi.
- Giảm giá trị trong `Put`.
- Rút ngắn chuỗi đến tình huống nhỏ nhất còn làm implementation sai.

Nhờ vậy, lỗi ở lệnh thứ 73 có thể biến thành chuỗi như `Put(1), Take(), Take()` với ý nghĩa rõ ràng.

## 25. Trạng thái bất hợp lệ và kiểm thử validation

Property không chỉ dành cho đầu vào hợp lệ. Hãy có **miền bất hợp lệ riêng** để kiểm hàm phải từ chối đúng.

~~~java
record Percentage(int value) {
    Percentage {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException(
                "percent outside [0,100]"
            );
        }
    }
}
~~~

Các property:

~~~java
static void verifyPercentage(int raw) {
    if (raw >= 0 && raw <= 100) {
        assert new Percentage(raw).value() == raw;
    } else {
        boolean rejected = false;
        try {
            new Percentage(raw);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        assert rejected;
    }
}
~~~

Để tăng hiệu quả:

- Một generator **validPercent** tạo `0..100`.
- Một generator **invalidPercent** tạo `Integer.MIN_VALUE..-1` và `101..Integer.MAX_VALUE`.
- Thử riêng các giá trị biên **-1, 0, 100, 101**.

Không cần ép một property xử lý tất cả tình huống nếu chia test theo **hai miền có hợp đồng rõ** giúp dễ đọc và shrink hơn.

## 26. Không tạo property bằng chính implementation đang kiểm

Một test có thể trông rất mạnh nhưng thực chất là **tautology**:

~~~java
static void badProperty(List<Integer> input) {
    assert sortAscending(input).equals(sortAscending(input));
}
~~~

Hai bên gọi cùng hàm với cùng đầu vào; nếu hàm luôn trả kết quả sai nhưng xác định, test vẫn xanh.

Một bẫy gần hơn: viết «oracle độc lập» nhưng sao chép chính thuật toán sai của implementation, chỉ đổi tên biến. Khi ấy cả hai có thể mắc **cùng lỗi**.

Hãy ưu tiên:

- Luật xuất phát từ **đặc tả** hoặc toán học.
- Một **model đơn giản, dễ kiểm** hơn implementation.
- Nhiều thuộc tính độc lập cùng bảo vệ một kết quả.
- **Mutation testing** để xem các lỗi cố tình đưa vào có làm test thất bại hay không.
- Regression test cho những phản ví dụ đã xảy ra.

**Câu hỏi kiểm tra độ mạnh:** «Tôi có thể cố tình viết một implementation sai nào mà test vẫn xanh?»

## 27. Mutation testing: đo độ nhạy của bộ property

Mutation testing thay đổi implementation theo những sai lệch nhỏ có chủ đích, chẳng hạn:

- Thay `>` bằng `>=` ở điều kiện lọc.
- Bỏ cập nhật một field trong accumulator.
- Dùng `limit(n-1)` thay `limit(n)`.
- Thay `+` bằng `-` trong phép gộp.
- Bỏ phần tử trùng bằng `distinct` trước `sorted`.

Nếu những thay đổi ấy vẫn qua toàn bộ bộ test, có thể:

1. Thuộc tính còn quá yếu.
2. Generator chưa chạm đúng điều kiện lỗi.
3. Vòng lặp test ngầm bỏ nhiều trường hợp quan trọng.
4. Mutation tương đương về ngữ nghĩa trong phạm vi đã đặc tả.

Không nên chỉ nhìn tỷ lệ mutation bị bắt để kết luận chất lượng tuyệt đối; một số mutation là **tương đương**, và nhiều lỗi hệ thống quan trọng liên quan I/O, concurrency hoặc invariants không được sinh bằng các phép biến đổi nhỏ.

## 28. Concurrency và tính xác định của test

PBT đặc biệt dễ áp dụng với hàm thuần, nhưng **đồng thời** thêm một chiều biến thiên: **lịch chạy**.

Một hàm thread-safe có thể cho cùng kết quả cuối nhưng thứ tự log khác nhau:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

assert result.equals(List.of(2, 4, 6, 8));
~~~

Ta có thể kiểm **giá trị đầu ra**. Không nên phát biểu «mapper luôn chạy theo thứ tự 1,2,3,4» trong parallel pipeline; API không cam kết điều đó.

### Seed không kiểm soát scheduler

Ghi seed có thể tái hiện **dữ liệu được sinh**, nhưng không nhất thiết tái hiện:

- Luồng nào chạy trước.
- Kết quả của race condition.
- Thứ tự completion của request I/O.
- Trạng thái tài nguyên chia sẻ bên ngoài.

Với cấu trúc concurrent, cần thêm stress test, kiểm invariants, barrier/latch hoặc công cụ kiểm tra nhiều lịch thực thi. Một số thuật toán có tính xác định về **giá trị** nhưng không xác định về **thứ tự tác dụng phụ**.

### Không dùng sleep để «sửa» flakiness

`Thread.sleep(...)` không tự tạo quan hệ happens-before cần thiết. Thay vì «ngủ cho worker chắc chạy xong», dùng các primitive đồng bộ và hợp đồng hoàn tất như `join`, `Future.get` hoặc latch khi phù hợp.

## 29. Tác dụng phụ: cách làm PBT bền vững

Nếu mỗi lần sinh dữ liệu test lại ghi database, gửi email hoặc gọi API thật, PBT có thể:

- Tạo nhiều hiệu ứng không mong muốn.
- Gặp rate limit, timeout và flakiness.
- Khó shrink vì mỗi phép thử lại thay đổi thế giới bên ngoài.
- Phụ thuộc thứ tự test trước đó.

Một thiết kế tốt theo **functional core / imperative shell**:

~~~java
record Order(long cents, boolean approved) {}
record PaymentCommand(long cents) {}

static java.util.Optional<PaymentCommand> planPayment(
    Order order
) {
    return order.approved() && order.cents() >= 0
        ? java.util.Optional.of(
            new PaymentCommand(order.cents())
        )
        : java.util.Optional.empty();
}
~~~

Kiểm thử thuộc tính của **lõi thuần**:

- Không có `PaymentCommand` khi `approved=false`.
- Có lệnh thanh toán khi `approved=true` và `cents>=0`.
- Nếu có lệnh, số tiền trong lệnh bằng số tiền trong order.

Sau đó kiểm riêng adapter thật **thực thi lệnh** qua integration test có môi trường cô lập.

Không dùng PBT với hàng nghìn lần gửi tiền thật chỉ để kiểm một điều kiện Boolean. **Tách hiệu ứng khỏi tính toán giúp thử nhiều hơn mà an toàn hơn.**

## 30. Phân phối đầu vào, nhãn và mức bao phủ

Một property có thể pass hàng nghìn lần mà không thử nhánh quan trọng. Ví dụ, bộ sinh chuỗi nếu chỉ có chữ ASCII sẽ không kiểm được behavior Unicode. Bộ sinh danh sách nếu toàn độ dài 10–20 sẽ không tìm lỗi trên danh sách rỗng.

Hãy thiết kế các nhóm:

| Nhóm | Ví dụ |
|---|---|
| Rỗng | `List.of()`, `""`, `Optional.empty()` |
| Cực nhỏ | Một phần tử, hai phần tử trùng |
| Giá trị biên | `0`, `-1`, min/max, ngay dưới/trên ngưỡng |
| Trùng lặp | `[1,1]`, khóa Map trùng |
| Kích thước lớn | Danh sách dài, chuỗi rất dài |
| Nested | List trong record, cây sâu/nông |
| Quốc tế hóa | Unicode, dấu tiếng Việt, ký tự nhiều code unit |
| Nhánh nghiệp vụ | Hợp lệ, từ chối, thiếu dữ liệu, lỗi dịch vụ |

Các framework thường hỗ trợ gắn nhãn/thống kê hoặc tổ hợp generator để quan sát **phân phối mẫu đã thử**. Cần đọc báo cáo thay vì chỉ xem «Property passed».

### Số lần thử không phải số lượng trường hợp độc lập

Nếu generator thường xuyên sinh `0`, 500 lần thử có thể chỉ bao phủ vài đầu vào khác biệt. Tăng số lượt không thay thế được việc đổi **generator và luật kiểm**.

## 31. Khi property mâu thuẫn với đặc tả

Một thất bại có thể có ba nguyên nhân:

1. **Implementation sai.**
2. **Property phát biểu sai** hoặc thiếu tiền điều kiện.
3. **Generator sinh dữ liệu ngoài miền** hoặc shrink ra dữ liệu không hợp lệ.

Ví dụ dễ mắc với toán học:

~~~java
// "x + y luôn lớn hơn hoặc bằng x" là SAI
// nếu y âm, và cũng có thể SAI do tràn int.
~~~

Trước khi sửa code sản phẩm, hỏi:

- Property có đúng trên miền `int` của Java chứ không chỉ trên \(\mathbb N\) không?
- Có ngoại lệ hợp lệ hoặc kiểu lỗi dự kiến không?
- Có trạng thái từ môi trường chưa đưa vào tham số không?
- Có thứ tự encounter, comparator, rounding hoặc locale chưa được đặc tả không?

**Một phản ví dụ tốt là công cụ làm rõ đặc tả.** Nó không luôn có nghĩa phải sửa implementation theo property đang viết.

## 32. Quy trình từ yêu cầu đến bộ PBT có thể bảo trì

~~~mermaid
flowchart TD
    A["Đọc yêu cầu và miền dữ liệu"] --> B["Viết invariant/luật bằng lời"]
    B --> C["Xác định tiền điều kiện và giá trị biên"]
    C --> D["Chọn generator đúng miền"]
    D --> E["Viết property + ví dụ minh họa"]
    E --> F["Chạy nhiều trường hợp và lưu seed"]
    F --> G{"Có phản ví dụ?"}
    G -- "Có" --> H["Shrink, kiểm đặc tả, sửa lỗi"]
    H --> I["Lưu regression test"]
    I --> F
    G -- "Không" --> J["Đánh giá coverage và luật yếu"]
    J --> K["Thêm nhóm biên/metamorphic/model"]
    K --> L["Giữ property trong bộ regression"]
~~~

Một chu trình hiệu quả:

1. Viết **ít nhất một test ví dụ** để giải thích ý nghĩa chức năng.
2. Viết **luật tổng quát** độc lập nhất có thể với implementation.
3. Sinh cả **giá trị biên và phân phối thông thường**.
4. Xem **phản ví dụ đã shrink**, không chỉ stack trace.
5. Nếu lỗi là do đặc tả sai, **sửa đặc tả** và generator trước.
6. Nếu lỗi là do code, **sửa nguyên nhân gốc**, lưu regression test.
7. Chạy lại và xem property còn bắt được các bug giả lập hay không.

## 33. Các ngộ nhận và phản mẫu

| Ngộ nhận | Thực tế |
|---|---|
| «PBT sinh ngẫu nhiên nên không tái lập được» | Seed và phản ví dụ đã shrink giúp replay khi môi trường phù hợp |
| «Property xanh nghĩa là đúng với mọi input» | Test hữu hạn chỉ cung cấp bằng chứng, không phải chứng minh tổng quát |
| «Chạy 10.000 mẫu chắc hơn mọi generator» | Miền/phân phối và luật mạnh quan trọng không kém số lần |
| «Một luật đảo hai lần chứng minh reverse đúng» | Hàm identity cũng qua; cần thêm luật vị trí |
| «Sorted output là đủ để test sort» | Hàm luôn trả list rỗng vẫn qua; cần bảo toàn đa tập |
| «Thuộc tính nào cũng phải có giá trị kỳ vọng cụ thể» | Metamorphic/round-trip/đại số kiểm quan hệ giữa các lần chạy |
| «Có thể test mọi Java int như số nguyên toán học» | Overflow, `MIN_VALUE` và làm tròn cần được đặc tả |
| «Shrinker luôn tìm phản ví dụ nhỏ nhất» | Nó tìm đầu vào đơn giản hơn theo chiến lược, không bảo đảm tối ưu toàn cục |
| «Không cần lưu ca lỗi vì seed đủ rồi» | Generator/thư viện có thể đổi; nên lưu phản ví dụ cụ thể |
| «PBT chỉ dùng cho hàm không trạng thái» | Model-based PBT có thể sinh chuỗi lệnh cho stateful system |
| «Đọc/ghi service thật hàng nghìn lần thì test mạnh hơn» | Side effect gây nguy hiểm và flakiness; nên tách core thuần |
| «Seed random giúp replay race condition» | Scheduler và I/O không bị kiểm soát chỉ bởi seed |
| «Filter bỏ phần lớn input vẫn là coverage cao» | Nhiều lần thử có thể không kiểm trường hợp có ý nghĩa |
| «Dùng chính implementation làm expected là độc lập» | Có thể chỉ kiểm tautology hoặc lặp lại cùng bug |
| «Một property cho mọi quy tắc là đủ» | Nhiều thuộc tính độc lập bảo vệ các khía cạnh khác nhau |

## 34. Bài tập vận dụng

**Bài 1 — Nhận diện property.** Phân biệt hai test: `sum(2,3)==5` và `sum(xs ++ ys)==sum(xs)+sum(ys)`. Vì sao test thứ hai cần nêu rõ miền số học?

**Bài 2 — Đảo danh sách.** Viết hai property cho `reverse`. Tạo một implementation sai nhưng vẫn qua được `reverse(reverse(xs))==xs`.

**Bài 3 — Sắp xếp.** Vì sao `isSorted(sort(xs))` chưa đủ? Viết thuộc tính khác bảo toàn số lần xuất hiện của từng giá trị.

**Bài 4 — Integer.MIN_VALUE.** Với `Math.abs(x)>=0`, tìm phản ví dụ. Sửa thuộc tính để hợp lệ trên toàn miền Java `int`.

**Bài 5 — Idempotence.** Viết property cho một hàm chuẩn hóa tên `normalize`. Cần quyết định gì về Unicode, locale và whitespace?

**Bài 6 — Sinh danh sách.** Thiết kế generator cho danh sách số nguyên bao phủ rỗng, một phần tử, trùng lặp, số âm, biên và danh sách dài. Vì sao random đều trên độ dài 20 không đủ?

**Bài 7 — Tiền điều kiện.** Bạn cần kiểm `min(xs)<=max(xs)`. Viết generator chỉ sinh list không rỗng thay vì bỏ qua hàng loạt test.

**Bài 8 — Seed.** Một PBT thất bại với seed cố định. Nên lưu thêm những thông tin gì để người khác tái hiện khi generator đã thay đổi?

**Bài 9 — Shrinking.** Với implementation sort làm mất phần tử trùng, đề xuất phản ví dụ nhỏ và giải thích vì sao nó tốt hơn một list dài 100 phần tử.

**Bài 10 — Hàm thuần.** Viết property kiểm một hàm biến đổi danh sách **không sửa input**. Vì sao shallow snapshot chưa đủ với object phần tử mutable?

**Bài 11 — Monoid.** Viết các luật identity/associativity của cộng `BigInteger`. Chỉ ra vì sao phép trừ không phù hợp cho `reduce` song song.

**Bài 12 — Functor.** Viết hai luật `map` của `List`. Hàm `f`/`g` nên có đặc tính gì để có thể suy luận về kết quả?

**Bài 13 — Optional Monad.** Kiểm left/right identity và associativity của `Optional.flatMap`. Generator phải sinh những nhánh nào để test không quá yếu?

**Bài 14 — Collector.** Vì sao một collector đếm có combiner `(left,right)->left` vẫn có thể pass tuần tự? Viết property chia danh sách tại mọi điểm cắt.

**Bài 15 — Metamorphic.** Viết quan hệ cho phép đếm số chẵn khi nối hai danh sách, không cần tính expected count bằng thuật toán độc lập.

**Bài 16 — Round-trip.** Với encode/decode cặp số nguyên, vì sao `encode(decode("01:2"))=="01:2"` có thể sai dù parser hoạt động đúng?

**Bài 17 — Model-based.** Thiết kế generator chuỗi lệnh `Push(x)`/`Pop()` cho stack; mô tả model và các thuộc tính cần so sau mỗi lệnh.

**Bài 18 — Validation.** Sinh dữ liệu cho `Percentage(0..100)`: tách miền hợp lệ và không hợp lệ, thêm test biên `-1,0,100,101`.

**Bài 19 — Property yếu.** Nêu một implementation sai vẫn qua test `f(f(x))==x`. Hãy bổ sung property độc lập làm lộ lỗi.

**Bài 20 — Concurrency.** Vì sao một seed ngẫu nhiên không bảo đảm tái tạo cùng data race? Cần những cơ chế nào ngoài PBT?

### Gợi ý đáp án

1. Test đầu là ví dụ đơn lẻ; test sau là luật phân rã trên hai danh sách. Với số `int` có overflow theo hợp đồng Java; với `double` có rounding, nên cần nói rõ kiểu và ngữ nghĩa.
2. `reverse(reverse(xs))==xs` và quan hệ `reverse(xs)[i]==xs[size-1-i]`. Hàm `identity(xs)` qua luật thứ nhất nhưng sai luật vị trí khi danh sách không đối xứng.
3. Hàm luôn trả `[]` vẫn «sorted». Kiểm `frequency(sort(xs))==frequency(xs)`.
4. `Integer.MIN_VALUE`. Dùng `Math.abs((long)x)>=0L`, hoặc giới hạn miền loại trừ `MIN_VALUE`.
5. `normalize(normalize(s))==normalize(s)`. Cần định nghĩa `trim`/`strip`, locale, Unicode normalization và trường hợp null theo hợp đồng.
6. Tổ hợp generator có list rỗng, singleton, nhiều bản sao, số cực trị và kích thước khác nhau. Phân phối chỉ quanh kích thước 20 bỏ lỡ bug ở biên kích thước.
7. Dùng `Arbitraries.integers().list().ofMinSize(1)` với max size phù hợp, hoặc generator một head và tail.
8. Seed, input tối giản, phiên bản test/generator, cấu hình kích thước, môi trường/JDK khi có ảnh hưởng và mô tả property thất bại.
9. `[1,1]` bị đổi thành `[1]`. Nó minh họa chính xác lỗi mất một bản sao và có ít thông tin không liên quan.
10. Sao chép input trước khi gọi rồi so sau; với mutable elements cần snapshot thuộc tính nested, không chỉ bản sao list các reference.
11. `0+a=a+0=a` và `(a+b)+c=a+(b+c)`. Trừ không kết hợp và `0-a!=a`.
12. Identity và composition. Các hàm nên thuần, không can thiệp nguồn, không phụ thuộc mutable state hoặc số lượt callback.
13. `Optional.of(x).flatMap(f)==f(x)`, `m.flatMap(Optional::of)==m`, hai cách nhóm `flatMap` bằng nhau. Sinh `Some/None`, dữ liệu cho mapper trả Some và None.
14. Stream tuần tự có thể không gọi combiner. Thử `fold(left).combine(fold(right))` so với `fold(full)` trên mọi cut, dùng accumulator mới cho mỗi nửa.
15. `countEven(xs++ys)==countEven(xs)+countEven(ys)`, cộng trên miền độ dài hợp lý để không vượt kiểu đếm.
16. Parser có thể chấp nhận nhiều biểu diễn của cùng giá trị; encoder chuẩn hóa thành `"1:2"`. Kiểm round-trip ở **giá trị** hoặc luật canonicalization.
17. Sinh chuỗi Push/Pop, model bằng List; sau mỗi bước so giá trị Pop, size và thứ tự. Shrink chuỗi lệnh để tìm trình tự gây sai nhỏ.
18. Sinh `0..100` và miền `<0` hoặc `>100` riêng; property hợp lệ tạo thành công, bất hợp lệ phải ném `IllegalArgumentException`.
19. Hàm identity qua involution. Thêm quan hệ vị trí cho reverse, hoặc luật về output phù hợp nghiệp vụ.
20. Seed chỉ kiểm soát generator, không kiểm soát lịch CPU/I/O. Cần stress, barrier/latch, kiểm invariant, công cụ concurrency testing và đồng bộ đúng.

## 35. Checklist xây một bộ property-based testing đáng tin

1. **Đặc tả:** Property được suy từ yêu cầu hay vô tình lặp lại code implementation?
2. **Miền:** Đã định nghĩa input hợp lệ, không hợp lệ, null, rỗng và giá trị biên chưa?
3. **Độc lập:** Có nhiều luật kiểm kết quả từ những góc nhìn khác nhau không?
4. **Độ mạnh:** Một implementation sai hiển nhiên có thể qua property không?
5. **Generator:** Có bao phủ nhiều kích thước và hình dạng cấu trúc không?
6. **Phân phối:** Có sinh giá trị biên theo chủ đích hay chỉ hy vọng random chạm trúng?
7. **Tiền điều kiện:** Có bị loại quá nhiều mẫu hoặc shrink ra dữ liệu ngoài miền không?
8. **Shrinking:** Phản ví dụ có được thu nhỏ và giữ nguyên invariant không?
9. **Tái lập:** Có seed, input cụ thể và regression test cho lỗi đã phát hiện không?
10. **Số học:** Có tràn `int/long`, rounding `double`, precision và comparator cần định nghĩa không?
11. **Tính thuần:** Test có phụ thuộc global state, thời gian, random ngoài seed hoặc I/O thật không?
12. **Bất biến sâu:** Input snapshot có đủ để phát hiện mutation nested object không?
13. **Luật đại số:** Identity, associativity, compatibility, map/flatMap có được kiểm đúng ngữ nghĩa không?
14. **Model:** Có bản tham chiếu đơn giản hoặc metamorphic relation khi expected result khó tính không?
15. **Trạng thái:** Với stateful system, có sinh cả chuỗi thao tác và shrink chúng không?
16. **Concurrency:** Có tách giá trị xác định khỏi lịch chạy và test race bằng công cụ bổ sung không?
17. **Hành vi lỗi:** Test có kiểm ngoại lệ/Result thích hợp thay vì coi mọi lỗi là không có dữ liệu không?
18. **Coverage:** Có nhìn vào phân phối các trường hợp thử, không chỉ số lần thử và trạng thái xanh không?
19. **Bảo trì:** Property có ngắn gọn, nêu đúng hợp đồng và không phụ thuộc chi tiết implementation không?
20. **Giới hạn:** Có hiểu PBT là phương pháp tìm phản ví dụ, không phải phép chứng minh tuyệt đối không?

**Tổng kết:** Property-based testing bắt đầu từ một **luật có ý nghĩa** rồi dùng generator để tìm đầu vào phá luật, seed để tái lập và shrinking để thu nhỏ phản ví dụ. Hiệu quả của phương pháp phụ thuộc vào **đặc tả đúng, miền dữ liệu rõ, phân phối hợp lý và những thuộc tính đủ mạnh** — không chỉ số lần chạy. Với lập trình hàm, các luật của dữ liệu bất biến, `map`, `flatMap`, phép gộp và tính thuần tạo nền tảng tự nhiên cho PBT. Kết hợp PBT với kiểm thử ví dụ, kiểm thử tích hợp, chứng minh đại số và kiểm thử đồng thời chuyên biệt sẽ giúp phát hiện lỗi sâu mà vẫn giữ bộ test dễ giải thích và bảo trì.
