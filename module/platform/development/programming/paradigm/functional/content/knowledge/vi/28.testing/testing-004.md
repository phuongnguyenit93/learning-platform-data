# Sinh dữ liệu hợp lệ và thu nhỏ trường hợp gây lỗi

Trong kiểm thử thông thường, ta chọn một vài ví dụ: giỏ hàng có hai sản phẩm, danh sách rỗng, số lượng bằng 1. Những ví dụ này hữu ích nhưng không thể tự bao quát mọi tổ hợp. Đối với **hàm thuần**, cùng dữ liệu đầu vào luôn dẫn tới cùng kết quả, nên ta có thể sinh nhiều dữ liệu, kiểm tra một **thuộc tính** (*property*) cho tất cả các mẫu và tìm **một trường hợp nhỏ hơn vẫn gây lỗi**.

Hai năng lực trọng tâm của *property-based testing* là **generation** (sinh dữ liệu) và **shrinking** (thu nhỏ phản ví dụ). Sinh dữ liệu ngẫu nhiên mà bỏ qua bất biến nghiệp vụ thường chỉ dẫn đến nhiều đầu vào bị loại. Thu nhỏ bằng cách đưa mọi số về 0 lại có thể làm dữ liệu hết hợp lệ, khiến lỗi được báo không còn là lỗi cần tìm. Generator và shrinker phải cùng hiểu **miền đầu vào thực sự**.

Bài thuộc chương **Kiểm thử** trong module **FUNCTIONAL_PROGRAMMING**, gắn với tư duy hàm thuần, bất biến, hàm bậc cao và các luật đại số. Ta sử dụng Java 17 trở lên, có ví dụ tự chạy chỉ dùng JDK và ví dụ dùng thư viện property-based testing bên ngoài. Nội dung tập trung vào cách thiết kế test đúng ý nghĩa, chứ không coi một số lượng mẫu hữu hạn là chứng minh chương trình đúng trong mọi trường hợp.

**Mục tiêu:** Sau bài, bạn có thể xác định miền dữ liệu hợp lệ, viết generator theo cấu trúc, chọn property đủ mạnh, shrink mà vẫn giữ bất biến, tái hiện lỗi bằng seed và phản ví dụ đã rút gọn, đồng thời phân biệt kiểm thử thuần với kiểm thử I/O và đồng thời.

> **Ghi nhớ từ đầu:** Một phản ví dụ có ích phải **vẫn thuộc miền mà property được định nghĩa** và **vẫn làm property ấy sai**. “Nhỏ hơn” không tự động đồng nghĩa “tốt hơn” nếu dữ liệu bị thu nhỏ thành trường hợp vô nghĩa.

## 1. Kiểm thử ví dụ và kiểm thử dựa trên thuộc tính

Một kiểm thử theo ví dụ cố định:

~~~java
import java.util.List;

static int sum(List<Integer> xs) {
    int total = 0;
    for (int x : xs) {
        total += x;
    }
    return total;
}

assert sum(List.of(2, 3, 5)) == 10;
~~~

Nó kiểm tra `[2,3,5]` nhưng chưa phát biểu một luật áp dụng cho toàn miền. Property-based testing hướng đến những mệnh đề như:

\[
\forall xs,\quad
\operatorname{sum}(xs\mathbin{+\!\!+}[0])=\operatorname{sum}(xs).
\]

Ký hiệu \(+\!\!+\) biểu thị **nối danh sách**. Với số nguyên trong miền không tràn, nối thêm số 0 phải giữ nguyên tổng.

Một bộ kiểm thử theo thuộc tính có thể:

1. Sinh hàng trăm hoặc hàng nghìn giá trị `xs` hợp lệ.
2. Áp dụng cùng property cho từng mẫu.
3. Dừng hoặc báo cáo khi tìm thấy một mẫu sai.
4. Thử thu nhỏ mẫu đó bằng cách bỏ phần tử, giảm trị số hoặc đơn giản hóa cấu trúc.
5. Ghi lại seed, dữ liệu thất bại và mẫu đã thu nhỏ để tái hiện.

Property-based testing **bổ sung**, không xóa bỏ unit test theo ví dụ. Các ca hồi quy đã biết, lỗi ở ranh giới tích hợp và những hợp đồng rất cụ thể vẫn nên có test cố định.

## 2. Ba thành phần của một lần kiểm thử

~~~text
Generator<ValidInput>
        |
        v
   Các mẫu hợp lệ
        |
        v
   Property(input)
      /     \
   đúng      sai
    |         |
   tiếp     Failing input
              |
              v
       Shrink candidates
              |
         kiểm tra lại
              |
              v
     Phản ví dụ rút gọn
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| **Generator** | Mô tả miền đầu vào và cách tạo ra các mẫu |
| **Property** | Mô tả điều phải đúng cho mọi giá trị trong miền |
| **Shrinker** | Đề xuất dữ liệu đơn giản hơn và giữ những ứng viên vẫn thất bại |

Trong nhiều framework, cơ chế generation và shrinking gắn chung với một kiểu `Arbitrary<T>`. Nhưng **sinh đúng** và **shrink đúng** là hai tính chất khác nhau. Một generator tạo dữ liệu hợp lệ vẫn có thể được gắn với một shrinker phá vỡ điều kiện liên trường.

Không nên đánh giá chất lượng test chỉ bằng con số số lần chạy. Property quá yếu hoặc generator quá thiên về một trường hợp đều có thể làm test vượt qua trong khi lỗi còn tồn tại.

## 3. Miền hợp lệ phụ thuộc hợp đồng hàm

Giả sử một dòng giỏ hàng phải có mã SKU không rỗng, số lượng dương và đơn giá không âm:

~~~java
import java.util.Objects;

record CartLine(String sku, int quantity, long unitCents) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU rỗng");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("Số lượng không dương");
        }
        if (unitCents < 0) {
            throw new IllegalArgumentException("Đơn giá âm");
        }
    }
}
~~~

Theo hợp đồng này:

- `new CartLine("A-1", 2, 10_000L)` hợp lệ.
- `new CartLine("", 2, 10_000L)` không hợp lệ.
- `new CartLine("A-1", 0, 10_000L)` không hợp lệ.
- `new CartLine("A-1", 2, -1L)` không hợp lệ.

Nếu property kiểm tra **công thức tính tiền cho CartLine hợp lệ**, generator phải tạo các đối tượng vượt qua constructor. Nếu property kiểm tra **validation từ chối quantity không dương**, generator lại phải sinh các đầu vào có quantity `<= 0`.

~~~text
Property A:
  Với mọi CartLine hợp lệ: total(line) có kết quả đúng.

Property B:
  Với mọi quantity <= 0: constructor từ chối tạo CartLine.
~~~

Hai property có **hai miền sinh đầu vào khác nhau**. Không nên để lỗi constructor từ đầu vào sai trở thành phản ví dụ giả cho property A.

### Smart constructor giúp thiết lập miền

Một `record` với compact constructor có thể bảo vệ một số bất biến ngay khi tạo. Những miền phức tạp còn có thể dùng factory trả `Result<T,E>` thay vì ném exception. Khi generator tạo thành công một kiểu miền như `PositiveQuantity`, những phép tính tiếp theo được phép dựa trên bất biến mà kiểu đã thực sự kiểm tra.

Dù vậy, `record` chỉ cho bất biến nông với tham chiếu `final`. Nếu một record chứa `List<MutableItem>`, phần tử vẫn có thể bị sửa qua tham chiếu khác; hãy sử dụng snapshot phòng vệ khi điều đó ảnh hưởng tính xác định của property.

## 4. Property phải đủ mạnh và độc lập với implementation

Một hàm thuần tính tiền dòng hàng:

~~~java
static long lineTotal(CartLine line) {
    return Math.multiplyExact(
            line.unitCents(), (long) line.quantity()
    );
}
~~~

Có thể kiểm tra:

\[
\operatorname{lineTotal}(line)\ge 0
\]

trên miền hợp lệ không tràn, nhưng **property này rất yếu**: hàm lỗi luôn trả `0` cũng thỏa.

Một oracle độc lập về cách triển khai:

~~~java
static long referenceTotal(CartLine line) {
    long result = 0L;
    for (int i = 0; i < line.quantity(); i++) {
        result += line.unitCents();
    }
    return result;
}
~~~

Nếu generator giới hạn `quantity <= 50` và `unitCents <= 1_000_000L`, cả hai cách tính đều nằm trong miền `long` an toàn:

~~~java
CartLine line = new CartLine("A-1", 3, 12_000L);
assert lineTotal(line) == referenceTotal(line);
~~~

Những thuộc tính khác:

\[
\operatorname{lineTotal}(p,q_1+q_2)
=\operatorname{lineTotal}(p,q_1)+\operatorname{lineTotal}(p,q_2)
\]

với số lượng và tổng không vượt miền cho phép.

**Oracle có thể mắc cùng lỗi với implementation** nếu chỉ chép lại cùng công thức. Nên kết hợp nhiều cách kiểm tra độc lập: thuộc tính đại số, kết quả từ một thuật toán tham chiếu khác, giá trị biên cố định và các bất biến miền.

## 5. Sinh hợp lệ chưa đủ: phải phủ cả biên

Một generator luôn tạo `new CartLine("SKU", 1, 0L)` là hợp lệ nhưng gần như không kiểm thử được phép nhân thực sự.

| Thành phần | Mẫu thường gặp | Biên cần thử |
| --- | --- | --- |
| Số lượng | 2–20 | 1, mức tối đa cho phép |
| Đơn giá cents | Giá trị dương phổ biến | 0, giá trị cao trong miền |
| SKU | Chuỗi vài ký tự | Một ký tự, độ dài tối đa hợp lệ |
| Số dòng | 2–10 | Rỗng nếu cho phép, một dòng, nhiều dòng |
| Khoảng thời gian | Hai mốc cách nhau vài ngày | Hai mốc bằng nhau, sát giới hạn |
| Chuỗi lệnh | Nhiều bước bình thường | Rỗng, một bước, hành động lặp |

Có thể cố ý phân phối một phần mẫu tới **giá trị thường**, một phần tới **giá trị gần biên** và một phần tới **các cấu trúc hiếm nhưng hợp lệ**. Không có tỷ lệ cố định tối ưu cho mọi miền.

Nếu chỉ sinh giá rất nhỏ, bạn sẽ không tìm ra lỗi overflow. Ngược lại, nếu yêu cầu tính tiền không định nghĩa hành vi khi overflow mà generator sinh `Long.MAX_VALUE`, lỗi được báo có thể do **đầu vào vượt hợp đồng**, không phải bug của phần đang kiểm tra.

Để kiểm tra overflow, hãy viết property riêng có miền và kỳ vọng rõ ràng: ví dụ phép tính phải ném `ArithmeticException` hoặc trả `Err(AMOUNT_OVERFLOW)` thay vì âm thầm tràn.

## 6. Sinh theo cấu trúc với jqwik

Một thư viện Java dùng cho property-based testing là **jqwik**. Các ví dụ sau sử dụng những API phổ biến của dòng jqwik 1.x; để chạy cần cấu hình thư viện và JUnit Platform phù hợp trong dự án. Chúng không phải API tích hợp trong JDK.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class CartLineProperties {

    record Line(int quantity, long unitCents) {
        Line {
            if (quantity < 1 || unitCents < 0) {
                throw new IllegalArgumentException("Line sai miền");
            }
        }
    }

    static long actualTotal(Line line) {
        return Math.multiplyExact(
                (long) line.quantity(), line.unitCents()
        );
    }

    @Provide
    Arbitrary<Line> validLines() {
        Arbitrary<Integer> quantities =
                Arbitraries.integers().between(1, 50);

        Arbitrary<Long> prices =
                Arbitraries.longs().between(0L, 1_000_000L);

        return Combinators.combine(quantities, prices)
                .as(Line::new);
    }

    @Property(tries = 200)
    void totalMatchesReference(@ForAll("validLines") Line line) {
        long expected = 0L;
        for (int i = 0; i < line.quantity(); i++) {
            expected += line.unitCents();
        }

        if (expected != actualTotal(line)) {
            throw new AssertionError("Tính tiền không khớp");
        }
    }
}
~~~

`@Provide` khai báo generator, `@ForAll("validLines")` lấy dữ liệu từ generator ấy, còn `@Property` chạy nhiều mẫu.

**Điểm mấu chốt:** `Combinators.combine` dựng `Line` từ hai thành phần đã có miền rõ. Nó không phải ngẫu nhiên tạo một `Line` sai rồi loại bỏ sau. Cách này giúp generator và nhiều chiến lược shrink làm việc với các thành phần hợp lệ ngay từ đầu.

Một thư viện có thể shrink số nguyên, danh sách, chuỗi và những giá trị cấu thành một Arbitrary; thứ tự và khả năng thu nhỏ phụ thuộc framework, phiên bản và cách tổ hợp generator. Không nên khẳng định nó luôn tìm ra phản ví dụ nhỏ nhất tuyệt đối.

## 7. Sinh dữ liệu có quan hệ giữa các trường

Một khoảng thời gian logic cần:

\[
0\le \mathrm{start}\le\mathrm{end}.
\]

~~~java
record Window(long start, long end) {
    Window {
        if (start < 0 || end < start) {
            throw new IllegalArgumentException("Khoảng không hợp lệ");
        }
    }
}
~~~

Nếu sinh `start` và `end` độc lập, nhiều mẫu có thể sai miền. Nên chọn **start** và **duration không âm**, rồi tính `end`:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;

static Arbitrary<Window> validWindows() {
    Arbitrary<Long> starts =
            Arbitraries.longs().between(0L, 10_000L);

    Arbitrary<Long> durations =
            Arbitraries.longs().between(0L, 1_000L);

    return Combinators.combine(starts, durations)
            .as((start, duration) ->
                    new Window(start, start + duration));
}
~~~

Giới hạn ở đây loại bỏ khả năng cộng tràn `long`, đồng thời bảo đảm `start <= end`.

Trong miền khác, có thể sinh `start` trước, rồi sinh `end` phụ thuộc `start` bằng `flatMap` trên Arbitrary. Cách sinh theo hai tham số độc lập thường dễ nghĩ về shrink hơn, vì shrink từng tham số vẫn dựng ra một `Window` hợp lệ.

**Một generator đúng phải tôn trọng cả quan hệ liên trường**, không chỉ miền riêng lẻ của từng trường.

## 8. Sinh danh sách có bất biến về tính duy nhất

Một giỏ hàng không cho phép hai dòng cùng SKU. Chỉ gọi `uniqueElements()` trên danh sách `CartLine` chưa chắc đạt yêu cầu: hai record có cùng SKU nhưng quantity khác nhau **không bằng nhau** theo `equals` của record.

Sinh các ID phân biệt trước rồi ánh xạ chúng thành SKU:

~~~java
import java.util.List;

@Provide
Arbitrary<List<CartLine>> simpleCarts() {
    return Arbitraries.integers()
            .between(1, 30)
            .list()
            .uniqueElements()
            .ofMinSize(0)
            .ofMaxSize(8)
            .map(ids -> ids.stream()
                    .map(id -> new CartLine(
                            "SKU-" + id, 1, 100L
                    ))
                    .toList());
}
~~~

Ví dụ này được đặt trong một test class đã có import jqwik tương ứng và có thể truy cập record `CartLine`.

Nếu nghiệp vụ không cho phép giỏ rỗng, đổi `ofMinSize(0)` thành `ofMinSize(1)`. Khi shrink danh sách, phải tiếp tục giữ tính duy nhất và mức kích thước tối thiểu đó.

## 9. Hạn chế của generate rồi assume/filter

Một cách thường thấy khi mới học property-based testing:

~~~text
Sinh start ngẫu nhiên
Sinh end ngẫu nhiên
Nếu start > end thì bỏ mẫu
Nếu hợp lệ thì mới chạy property
~~~

Đó là cách *discard* các mẫu sai tiền điều kiện. Khi một tỷ lệ lớn mẫu bị loại:

- Thời gian sinh bị lãng phí.
- Có ít dữ liệu thực sự đi vào property.
- Các nhánh dữ liệu hiếm có thể không được kiểm tra đủ.
- Shrinking phải xử lý nhiều ứng viên bị loại.
- Framework có thể cảnh báo số lần discard quá cao.

`assume` hoặc bộ lọc vẫn hữu ích nếu tiền điều kiện khó diễn đạt bằng generator hoặc chỉ loại ít mẫu. Nhưng với ràng buộc rõ như `quantity >= 1`, `start <= end` hoặc SKU duy nhất, **sinh hợp lệ ngay từ đầu** thường dễ kiểm soát hơn.

Một bộ sinh mật khẩu có bốn nhóm ký tự bắt buộc nên chủ động ghép tối thiểu một ký tự từ mỗi nhóm thay vì sinh mọi chuỗi rồi loại gần hết những chuỗi không đạt.

## 10. Shrinking biến đầu vào phức tạp thành phản ví dụ dễ đọc

Xét một hàm cố ý lỗi: nó bỏ phần tử đầu của danh sách trước khi cộng.

~~~java
import java.util.List;

static int buggySum(List<Integer> values) {
    return values.stream()
            .skip(1) // BUG: bỏ phần tử đầu.
            .mapToInt(Integer::intValue)
            .sum();
}
~~~

Với danh sách `[7, 0, -9, 2]`:

~~~text
Tổng đúng: 7 + 0 - 9 + 2 = 0
Tổng lỗi:      0 - 9 + 2 = -7
~~~

Một shrinker có thể thử:

~~~text
[7, 0, -9, 2]  -> vẫn sai
[7, 0]         -> vẫn sai
[7]            -> vẫn sai
[1]            -> vẫn sai

[]             -> đúng, không giữ
[0]            -> đúng, không giữ
~~~

Phản ví dụ `[1]` rất rõ: tổng phải bằng 1, nhưng implementation trả 0.

Đây chỉ là một **chuỗi thu nhỏ minh họa**, không phải lời hứa jqwik hay bất kỳ framework nào sẽ đi qua đúng thứ tự đó.

Shrinker thường thử **xóa khối**, **xóa phần tử**, **đơn giản giá trị** hoặc **thay cấu trúc phức tạp bằng cấu trúc con**. Mỗi ứng viên phải được **chạy lại property**. Ứng viên nhỏ hơn nhưng **không còn gây lỗi** không phải phản ví dụ hữu ích.

## 11. Ví dụ Java 17 tự chạy: generator và shrinker tối giản

Để hiểu nguyên lý, ta viết một harness hoàn chỉnh chỉ dùng JDK. Nó tạo những danh sách độ dài 0–8 chứa số trong khoảng `[-10,10]`, tìm lỗi của `buggySum` và shrink bằng cách bỏ phần tử hoặc giảm trị tuyệt đối.

Đặt đoạn sau trong tệp `SimpleShrinkDemo.java` khi muốn tự chạy:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class SimpleShrinkDemo {

    static int buggySum(List<Integer> xs) {
        return xs.stream()
                .skip(1)
                .mapToInt(Integer::intValue)
                .sum();
    }

    static int referenceSum(List<Integer> xs) {
        int result = 0;
        for (int x : xs) {
            result += x;
        }
        return result;
    }

    static boolean property(List<Integer> xs) {
        return buggySum(xs) == referenceSum(xs);
    }

    static List<Integer> generate(Random random) {
        int count = random.nextInt(9);
        ArrayList<Integer> values = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            values.add(random.nextInt(21) - 10);
        }

        return List.copyOf(values);
    }

    static List<List<Integer>> candidates(List<Integer> xs) {
        ArrayList<List<Integer>> all = new ArrayList<>();

        // 1. Xóa một phần tử.
        for (int i = 0; i < xs.size(); i++) {
            ArrayList<Integer> next = new ArrayList<>(xs);
            next.remove(i);
            all.add(List.copyOf(next));
        }

        // 2. Giảm trị tuyệt đối của từng phần tử.
        for (int i = 0; i < xs.size(); i++) {
            int value = xs.get(i);
            if (value == 0) {
                continue;
            }

            ArrayList<Integer> next = new ArrayList<>(xs);
            next.set(i, value / 2);
            all.add(List.copyOf(next));

            next = new ArrayList<>(xs);
            next.set(i, Integer.signum(value));
            all.add(List.copyOf(next));
        }

        return all;
    }

    static long complexity(List<Integer> xs) {
        long result = 0L;
        for (int value : xs) {
            result += Math.abs((long) value);
        }
        return result;
    }

    static boolean simpler(
            List<Integer> candidate,
            List<Integer> current
    ) {
        if (candidate.size() != current.size()) {
            return candidate.size() < current.size();
        }
        return complexity(candidate) < complexity(current);
    }

    static List<Integer> shrink(List<Integer> failing) {
        if (property(failing)) {
            throw new IllegalArgumentException(
                    "Đầu vào ban đầu không gây lỗi");
        }

        List<Integer> current = failing;

        while (true) {
            List<Integer> nextFailing = null;

            for (List<Integer> candidate : candidates(current)) {
                if (simpler(candidate, current)
                        && !property(candidate)) {
                    nextFailing = candidate;
                    break;
                }
            }

            if (nextFailing == null) {
                return current;
            }

            current = nextFailing;
        }
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        Random random = new Random(seed);

        for (int trial = 0; trial < 10_000; trial++) {
            List<Integer> input = generate(random);

            if (!property(input)) {
                List<Integer> reduced = shrink(input);

                System.out.println("seed=" + seed);
                System.out.println("trial=" + trial);
                System.out.println("original=" + input);
                System.out.println("reduced=" + reduced);
                System.out.println(
                        "expected=" + referenceSum(reduced)
                                + ", actual=" + buggySum(reduced)
                );
                return;
            }
        }

        System.out.println("Chưa tìm thấy lỗi");
    }
}
~~~

Đây là **harness giáo dục**, không phải bộ kiểm thử thay thế jqwik. Nó có một số hạn chế cố ý:

- Chỉ hỗ trợ `List<Integer>` với miền nhỏ.
- Chỉ tạo ứng viên bằng xóa từng phần tử và shrink từng số.
- Chọn ứng viên vẫn lỗi đầu tiên (*greedy shrinking*).
- Không tự đo độ bao phủ hoặc phân loại trường hợp.
- Không có khả năng tự shrink record, cây, chuỗi lệnh có trạng thái.
- Có thể dừng ở **cực tiểu cục bộ** theo bộ ứng viên; không chứng minh đã tìm nhỏ nhất toàn cục.

Tuy nhiên, nó làm rõ điểm quan trọng: **generator đưa đầu vào hợp lệ, property quyết định đúng/sai, shrinker chỉ nhận những đầu vào đơn giản hơn mà vẫn sai**.

## 12. Cách định nghĩa “đơn giản hơn” để shrink kết thúc

Trong ví dụ, hàm `simpler` ưu tiên:

1. Danh sách có **ít phần tử hơn**.
2. Nếu cùng độ dài, tổng trị tuyệt đối các số **nhỏ hơn**.

Đó là một thứ tự giảm chặt trong miền hữu hạn. Khi chỉ chấp nhận ứng viên đơn giản hơn, vòng lặp shrink không quay qua lại giữa hai mẫu có độ phức tạp ngang nhau.

Nhưng “nhỏ hơn” không có nghĩa duy nhất:

- Danh sách ngắn hơn nhưng các số lớn hơn.
- Danh sách dài hơn nhưng mọi số gần 0.
- Chuỗi ít ký tự hơn nhưng chứa ký tự Unicode phức tạp.
- Cây ít nút hơn nhưng độ sâu lớn hơn.
- Chuỗi lệnh ít bước hơn nhưng khó hiểu hơn.

Một framework có thể dùng **thứ tự ưu tiên theo kiểu dữ liệu** hoặc heuristic khác. Trong báo cáo, nên gọi đó là “phản ví dụ đã được rút gọn” thay vì khẳng định “đầu vào nhỏ nhất tuyệt đối”.

## 13. Shrinker cho dữ liệu hợp lệ phải giữ bất biến

Nếu quantity của `CartLine` phải dương, shrink `20` về `10`, `5`, `1` là hợp lệ; đưa về `0` sẽ làm constructor thất bại ngay, thay vì kiểm tra property tính tiền.

~~~java
import java.util.List;
import java.util.stream.Stream;

static List<CartLine> shrinkQuantity(CartLine line) {
    int quantity = line.quantity();

    if (quantity == 1) {
        return List.of();
    }

    return Stream.of(1, Math.max(1, quantity / 2))
            .distinct()
            .filter(candidate -> candidate < quantity)
            .map(candidate -> new CartLine(
                    line.sku(), candidate, line.unitCents()
            ))
            .toList();
}
~~~

Với `Window(start,end)`, shrink hai trường độc lập có thể tạo `start > end`. Một cách đề xuất ứng viên hợp lệ là:

~~~java
import java.util.List;
import java.util.stream.Stream;

static List<Window> shrinkWindow(Window window) {
    long duration = window.end() - window.start();

    return Stream.of(
            new Window(window.start(), window.start()),
            new Window(0, duration),
            new Window(0, 0)
    )
            .filter(candidate -> !candidate.equals(window))
            .distinct()
            .toList();
}
~~~

Những ứng viên trên đều giữ `0 <= start <= end` với miền số đã giới hạn. **Bộ shrink thực tế còn phải thử property** và chỉ giữ ứng viên vẫn làm lỗi xảy ra.

Nếu một giỏ hàng yêu cầu SKU duy nhất, phép **bỏ bớt dòng** thường giữ luật duy nhất; nhưng sửa SKU ngẫu nhiên có thể tạo trùng mã. Nếu một mật khẩu cần bốn nhóm ký tự, chỉ xóa mọi ký tự đặc biệt để làm chuỗi ngắn hơn có thể phá hợp đồng của mật khẩu.

## 14. Thu nhỏ danh sách, chuỗi, cây và kiểu tổng

Với dữ liệu có cấu trúc, shrink thường nên làm **đơn giản cấu trúc trước**, rồi mới làm đơn giản giá trị bên trong. Chẳng hạn:

~~~text
[100, 0, 20, 0, -5, 1]
      |
      +-- xóa nửa   -> [100, 0, 20]
      +-- xóa khối  -> [100, -5, 1]
      +-- xóa phần tử -> [100, 20, 0, -5, 1]
      '-- giảm số    -> [50, 0, 20, 0, -5, 1]
~~~

**Mỗi ứng viên phải được kiểm tra lại.** Nếu xóa nửa đầu khiến property đúng, ứng viên này không còn là phản ví dụ. Một bộ shrink tốt có thể thử nhiều kích thước khối, sắp xếp ưu tiên cho những ứng viên đơn giản nhất và thu nhỏ tiếp các phần tử còn lại.

| Kiểu | Thao tác shrink thường hữu ích | Cần giữ |
| --- | --- | --- |
| Số dương | Tiến về 1 | Không thành 0 hoặc âm |
| Số không âm | Tiến về 0 | Không âm |
| Chuỗi không rỗng | Xóa đoạn, đơn giản ký tự | Độ dài và alphabet được phép |
| Chuỗi email hợp lệ | Rút gọn local part và domain | Vẫn đúng định dạng mục tiêu |
| Danh sách | Xóa đoạn, bỏ phần tử, shrink item | Kích thước, thứ tự và duy nhất nếu cần |
| Map | Bỏ entry, shrink giá trị | Tính duy nhất key, quan hệ key–value |
| Cây | Thay bằng cây con, rút độ sâu | Tính hợp lệ cấu trúc |
| Sealed ADT | Shrink payload của biến thể | Nhãn biến thể và hợp đồng miền |
| Chuỗi lệnh | Xóa đoạn, shrink tham số | Tiền điều kiện chuyển trạng thái |

Nếu property kiểm tra thứ tự phần tử, **không tự sắp xếp danh sách để shrink**: thao tác đó có thể thay đổi ý nghĩa. Nếu property kiểm tra một tập hợp, thứ tự có thể không quan trọng, nhưng vẫn phải giữ quan hệ bằng nhau của dữ liệu.

### Unicode có thể khiến shrink chuỗi khó hơn tưởng tượng

Trong Java, `String.length()` đếm **UTF-16 code units**, không phải số *grapheme clusters* nhìn thấy trên màn hình. Xóa một nửa chuỗi tại chỉ số tùy ý có thể cắt đôi surrogate pair. Một property kiểm tra Unicode normalization cần generator/shrinker tôn trọng đơn vị ký tự và chuẩn hóa đã quy định; không được coi mọi đoạn con Java String là một chuỗi văn bản hợp lệ theo miền.

### Kiểu tổng với sealed interface

~~~java
sealed interface PaymentMethod
        permits CardPayment, BankTransfer {}

record CardPayment(String token)
        implements PaymentMethod {}

record BankTransfer(String account)
        implements PaymentMethod {}
~~~

Nếu bug chỉ xuất hiện với `CardPayment`, việc shrink token về một chuỗi ngắn **vẫn hợp lệ** thường hữu ích. Việc đổi sang `BankTransfer` không chắc còn kiểm tra cùng trường hợp nghiệp vụ. Kiểu biến thể là **một phần dữ liệu đầu vào**, không chỉ là nhãn trang trí.

## 15. Shrinking chuỗi thao tác có trạng thái

Một reducer thuần có thể nhận chuỗi lệnh:

~~~text
InitialCart
  -> Add("A", 2)
  -> Add("B", 1)
  -> ChangeQuantity("A", 3)
  -> Remove("B")
  -> Checkout
~~~

Ta có thể sinh và kiểm tra các thuộc tính:

- Tổng số lượng không âm.
- Mỗi SKU có tối đa một dòng.
- Lệnh bị từ chối không làm thay đổi snapshot.
- Replay cùng chuỗi lệnh trên cùng trạng thái ban đầu cho kết quả tương đương.
- Các phép cập nhật không sửa dữ liệu cũ.

Nhưng một phép shrink **xóa `Add("A",2)`** có thể làm `ChangeQuantity("A",3)` sai tiền điều kiện nếu chỉ được phép thay đổi sản phẩm đã có. Ta không thể tiếp tục gọi chuỗi đã shrink là “chuỗi hợp lệ” mà không kiểm tra lại.

Có hai chiến lược:

**Chỉ sinh chuỗi hợp lệ.** Generator theo dõi trạng thái đang xây, chỉ chọn những lệnh thỏa tiền điều kiện. Shrinker thử xóa hoặc rút ngắn rồi **replay để kiểm tra hợp lệ**; chỉ chấp nhận ứng viên thuộc miền.

**Chủ đích sinh lệnh sai.** Property yêu cầu reducer trả `Result` hoặc `Rejected` đúng và không phá trạng thái. Khi đó một chuỗi chỉ gồm lệnh sai **có thể chính là phản ví dụ cần giữ**, vì bài test đang kiểm tra xử lý lỗi.

Đừng trộn hai chiến lược. Test kiểm tra chuyển trạng thái trên **chuỗi hợp lệ** và test kiểm tra **khả năng chịu dữ liệu sai** có miền đầu vào khác nhau.

### Thu nhỏ phải giữ phụ thuộc nhân–quả

Ngoài điều kiện hợp lệ, một số lệnh còn phụ thuộc ID được sinh trước đó, quyền truy cập, số dư hoặc phiên bản snapshot. Shrinker có thể:

1. Xóa một đoạn.
2. Replay từ trạng thái đầu.
3. Nếu một bước mất tiền điều kiện, **loại ứng viên** hoặc xây lại phần sau bằng một generator tôn trọng trạng thái mới.
4. Chỉ giữ ứng viên còn làm property sai.

Cơ chế này thường khó hơn shrink danh sách số, nhưng phản ví dụ thu được rất đáng giá: có thể rút một kịch bản 200 lệnh về vài lệnh gây lỗi thực sự.

## 16. Các luật đại số là nguồn property tốt cho hàm thuần

Phong cách lập trình hàm có nhiều luật phù hợp với property-based testing.

### 16.1. Luật đồng nhất của map

Với danh sách `xs`:

\[
\operatorname{map}(\mathrm{id}, xs)=xs.
\]

~~~java
import java.util.List;

List<Integer> mapped = values.stream()
        .map(x -> x)
        .toList();

assert mapped.equals(values);
~~~

`values` ở đây được cung cấp bởi generator danh sách hợp lệ. Nếu nguồn bị sửa đồng thời trong khi kiểm tra, phép so sánh không còn có cùng đầu vào thực tế.

### 16.2. Luật hợp thành

Với hai hàm thuần `f`, `g`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=
\operatorname{map}(g\circ f,xs).
\]

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 1;
Function<Integer, Integer> g = n -> n * 2;

var left = values.stream()
        .map(f)
        .map(g)
        .toList();

var right = values.stream()
        .map(f.andThen(g))
        .toList();

assert left.equals(right);
~~~

Vì hai pipeline dùng **Stream mới từ cùng List**, việc so sánh không vi phạm quy tắc one-shot. Nếu các hàm làm I/O hoặc đọc đồng hồ, kết quả có thể phụ thuộc thứ tự/tần suất gọi thay vì giá trị.

### 16.3. Luật với Optional

~~~java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> x = Optional.of(3);
Function<Integer, Integer> f = n -> n + 1;
Function<Integer, Integer> g = n -> n * 2;

assert x.map(Function.identity()).equals(x);

assert x.map(f)
        .map(g)
        .equals(x.map(f.andThen(g)));
~~~

Một bộ sinh `Optional<Integer>` nên tạo **cả Optional rỗng và Optional có giá trị**. Nếu luôn chỉ sinh `Optional.of(1)`, property không kiểm tra đường rỗng.

### 16.4. Luật của phép gấp

Với một phép gộp có **đơn vị** và **tính kết hợp**, các cách phân nhóm phần tử cho cùng kết quả. Ví dụ cộng `long` trên miền không tràn:

\[
(a+b)+c=a+(b+c).
\]

Nhưng phép trừ và chia không phải phép gộp kết hợp với đơn vị hai phía phù hợp cho `reduce` song song. Với `double`, cộng **không luôn kết hợp chính xác do làm tròn**. Property cần dựa trên đúng mô hình số học của Java, không mang luật toán học lý tưởng sang mọi kiểu số một cách máy móc.

Các định luật Functor/Monad cũng có thể trở thành property khi đã định nghĩa cụ thể `map`, `flatMap` và cách so sánh kết quả. Đừng chỉ thấy kiểu sealed `Result<T>` rồi mặc định implementation của nó tuân thủ luật.

## 17. Metamorphic testing: kiểm tra quan hệ khi không có oracle đơn giản

Đôi khi việc tính đáp án chính xác khó hoặc tốn công, nhưng ta biết **một quan hệ phải đúng giữa hai lần chạy**. Đây là *metamorphic testing*.

Ví dụ một hàm chuẩn hóa danh sách:

~~~java
import java.util.List;

static List<Integer> distinctSorted(List<Integer> values) {
    return values.stream()
            .distinct()
            .sorted()
            .toList();
}
~~~

Những property:

**Idempotence:**

\[
f(f(xs))=f(xs).
\]

**Nhân đôi đầu vào không đổi tập kết quả:**

\[
f(xs\mathbin{+\!\!+}xs)=f(xs).
\]

**Kết quả được sắp tăng và không có giá trị trùng.**

Một property chỉ kiểm tra idempotence là quá yếu: hàm lỗi **luôn trả danh sách rỗng** vẫn đạt. Vì vậy cần kết hợp nhiều thuộc tính độc lập, những ví dụ mong đợi, và cả việc kết quả phản ánh phần tử trong input.

Metamorphic testing đặc biệt hữu ích với tối ưu hóa: có thể so sánh một phép tính trước/sau refactor, pipeline tuần tự/song song hoặc một bộ lọc theo hai cách biến đổi đầu vào **khi chúng có ngữ nghĩa tương đương**.

## 18. Kiểm thử dữ liệu sai miền là một bài toán riêng

Generator cho dữ liệu hợp lệ và generator cho dữ liệu **cố ý không hợp lệ** đều quan trọng.

Ví dụ muốn xác minh mọi quantity không dương bị từ chối:

~~~java
static boolean rejectsNonPositiveQuantity(int quantity) {
    if (quantity > 0) {
        throw new IllegalArgumentException(
                "Chỉ thử quantity không dương"
        );
    }

    try {
        new CartLine("SKU", quantity, 100L);
        return false;
    } catch (IllegalArgumentException expected) {
        return true;
    }
}
~~~

Property này nên được gọi với generator sinh **`quantity <= 0`**, bao gồm 0, -1 và các số âm xa biên. Nó kiểm tra hợp đồng constructor, **không** kiểm tra kết quả tính tiền trên một `CartLine` hợp lệ.

Các loại dữ liệu sai nên được phân loại rõ:

- Thiếu trường bắt buộc.
- `null` ở trường không cho phép.
- Chuỗi sai định dạng.
- Số nằm ngoài khoảng.
- Quan hệ giữa trường bị phá.
- Dữ liệu đúng cấu trúc nhưng bị từ chối theo chính sách nghiệp vụ.
- Tình trạng phụ thuộc thời gian/quyền truy cập không còn hợp lệ.

Khi shrink dữ liệu sai, cũng cần giữ **điều kiện sai đang kiểm tra**. Nếu property nhắm tới lỗi “một ký tự escape sai”, thu nhỏ toàn bộ chuỗi về rỗng có thể chuyển sang một nhánh validation khác và làm phản ví dụ kém giá trị.

## 19. Seed, replay và regression test

Khi framework tìm ra một lỗi, báo cáo hữu ích có thể gồm:

~~~text
Property : sumMatchesReference
Seed     : 20261207
Trial    : 184
Original : [7, 0, -9, 2]
Shrunk   : [1]
Expected : 1
Actual   : 0
~~~

Đây là **bản ghi minh họa**, không phải kết quả đã đo của một lần chạy công cụ trong bài.

Nên lưu:

1. Tên property và nơi định nghĩa.
2. Seed hoặc cơ chế replay mà framework hỗ trợ.
3. Đầu vào gây lỗi ban đầu và bản đã shrink.
4. Giới hạn/distribution của generator.
5. Phiên bản JDK, framework và cấu hình liên quan khi cần.
6. Đồng hồ giả, cấu hình, locale hoặc time zone nếu làm thay đổi kết quả.
7. Assertion, expected/actual và stack trace có ý nghĩa.

**Seed không bảo đảm tái hiện y hệt giữa mọi phiên bản thư viện.** Nếu generator, chiến lược shrink hoặc lịch chạy thay đổi, cùng seed có thể tạo chuỗi mẫu khác. Sau khi sửa bug, hãy **thêm regression test cố định với chính đầu vào đã shrink**:

~~~java
// Hồi quy: lỗi bỏ phần tử đầu đã từng xảy ra.
assert fixedSum(List.of(1)) == 1;
~~~

Trong đoạn trên `fixedSum` là hàm đã sửa phải được định nghĩa trong codebase. Regression test cố định hữu ích ngay cả khi generator được cải tiến về sau.

## 20. Phân biệt property sai với lỗi môi trường hoặc dữ liệu sai miền

Một bộ shrink ngây thơ có thể thấy bất kỳ exception nào cũng là “property thất bại”. Điều này nguy hiểm.

~~~text
PASS             : Property đúng trên đầu vào hợp lệ.
PROPERTY_FAILURE : Đầu vào hợp lệ, assertion sai.
INVALID_INPUT    : Đầu vào vi phạm precondition.
INFRA_FAILURE    : Test runner, I/O, timeout hoặc môi trường lỗi.
~~~

Giả sử property kiểm tra “tổng tiền không âm” trên `CartLine` hợp lệ. Nếu shrink quantity từ 1 về 0 và constructor ném `IllegalArgumentException`, đó **không phải cùng phản ví dụ**. Đừng giữ ứng viên này rồi báo “lỗi nhỏ nhất là quantity=0”.

Cần giữ:

- Miền dữ liệu mà property được định nghĩa.
- Cùng loại lỗi hoặc điều kiện thất bại có ý nghĩa.
- Khả năng chạy lại lỗi trên cùng đầu vào.
- Các điều kiện môi trường ổn định hoặc được kiểm soát.

Đôi khi property có chủ đích kiểm tra constructor **phải** ném lỗi khi quantity=0. Khi đó exception là **hành vi mong đợi**, không phải lỗi khung test. Bối cảnh quyết định cách phân loại.

### Nếu lỗi biến mất khi chạy lại?

Hãy rà soát:

- Đồng hồ thực hoặc random ngoài generator.
- Static mutable state và cache dùng chung.
- Test chạy song song gây can thiệp.
- Thứ tự duyệt Map/Set không bảo đảm.
- Timeout mạng hoặc kết nối database.
- Thứ tự gộp của số thực.
- Sự phụ thuộc vào số luồng hoặc lịch trình.

Shrinking một lỗi không ổn định có thể khiến framework thử cùng ứng viên mà lúc đúng lúc sai. **Tính thuần và đầu vào xác định** làm giảm đáng kể loại khó khăn này.

## 21. Không dùng property thuần để thay kiểm thử tác dụng phụ

Hàm thuần thường có thể chạy đi chạy lại hàng nghìn lần. Nhưng nếu property gửi email thật hoặc gọi cổng thanh toán thật, mỗi lần chạy là **một tác dụng phụ mới**:

~~~java
// Phản ví dụ, không dùng để chạy trên dịch vụ thật:
//
// @Property
// void paymentProperty(@ForAll Payment request) {
//     paymentGateway.charge(request);
// }
~~~

Rủi ro gồm gửi lặp, mất tiền, rate limit, ảnh hưởng trạng thái dùng chung và không thể reset để shrink chính xác.

Một chiến lược tốt:

~~~text
Generator<ValidRequest>
           |
           v
Pure decide(snapshot, request)
           |
           v
Property về Decision / Plan / bất biến
           |
           v
Unit test orchestrator với fake ports
           |
           v
Integration test có kiểm soát cho I/O thật
~~~

Property-based testing của lõi thuần **không tự chứng minh** transaction chống mất cập nhật, xử lý retry đúng hoặc email chỉ gửi một lần. Với concurrency cần test riêng: nhiều tác vụ, các lịch xen kẽ, conflict, isolation và trạng thái bền vững.

Các phương pháp nâng cao có thể sinh **chuỗi thao tác song song** rồi kiểm tra tính tuyến tính (*linearizability*) hoặc bất biến cuối. Shrink các lịch này phải giữ quan hệ nhân–quả và tiền điều kiện, khó hơn thu nhỏ danh sách số.

## 22. Coverage quan trọng hơn số `tries` đơn thuần

Giả sử một generator chạy 10.000 lần nhưng 99,9% đầu vào là giỏ hàng một dòng. Nó vẫn có thể bỏ qua lỗi liên quan nhiều SKU hoặc kết hợp chiết khấu và phí vận chuyển.

Nên theo dõi ít nhất:

- Số mẫu thật sự đã kiểm tra, không chỉ số lần sinh.
- Tỷ lệ các mẫu bị loại (*discard*).
- Phân bố độ dài list hoặc chiều sâu tree.
- Tần suất các giá trị biên.
- Tần suất các nhánh nghiệp vụ được kích hoạt.
- Số mẫu có `Optional.empty` và có giá trị.
- Chi phí chạy property và shrink.

Ví dụ nhóm để quan sát:

~~~text
size = 0
size = 1
size = 2..5
size = 6..20
size > 20

quantity = 1
quantity = 2..10
quantity = 11..maximum
~~~

Nhiều thư viện hỗ trợ phân loại và thống kê dữ liệu sinh. Dùng chúng để phát hiện generator quá lệch, rồi điều chỉnh trọng số hoặc tạo những property chuyên biệt theo nhánh.

**Một số lượng lần thử hữu hạn không phải phép chứng minh hình thức** cho toàn miền vô hạn. Nó là phương pháp tự động tìm phản ví dụ, bổ sung cho test ví dụ, phân tích tĩnh và chứng minh luật khi cần.

## 23. Shrink và những lỗi không thể đưa về dữ liệu nhỏ

Không phải bug nào cũng có phản ví dụ nhỏ về kích thước.

| Loại lỗi | Vì sao shrink có thể khó |
| --- | --- |
| Overflow | Giá trị quá nhỏ không còn tràn |
| Lỗi hiệu năng | Chỉ xảy ra với hàng triệu phần tử |
| Race condition | Xóa một thao tác có thể làm mất lịch tranh chấp |
| Unicode normalization | Xóa một ký tự có thể phá chuỗi gây lỗi |
| Parser giao thức | Rút payload có thể khiến parser từ chối ở bước sớm |
| Chuỗi lệnh miền | Bỏ bước khởi tạo làm các lệnh sau mất tiền điều kiện |
| Ngưỡng cache/buffer | Chỉ lỗi khi kích thước vượt một ranh giới cụ thể |

Giải pháp không phải luôn ép về `[]` hay `0`; đôi khi cần **giữ một miền đặc biệt** như `quantity > 10_000`, một ngưỡng overflow hoặc hai thao tác xảy ra đồng thời. Shrinker có thể nhắm tới **mốc biên nhỏ nhất vẫn gây lỗi** thay vì giá trị nhỏ nhất tuyệt đối.

Chẳng hạn nếu lỗi xuất hiện khi `n >= 1024`, phản ví dụ `1024` có thể hữu ích hơn `1` dù không phải số nhỏ nhất.

## 24. Những đánh đổi khi thiết kế property

| Quyết định | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Sinh hợp lệ bằng constructor | Ít mẫu bị loại, rõ miền | Generator phức tạp với quan hệ nhiều tầng |
| Tăng số lượng `tries` | Tăng cơ hội gặp dữ liệu hiếm | Tốn CPU/thời gian, không bù property yếu |
| Sinh nhiều mẫu biên | Dễ bắt overflow, off-by-one | Có thể giảm tỷ lệ mẫu thường |
| Shrink tích cực | Phản ví dụ dễ đọc | Nhiều lần chạy lại property |
| Shrink giữ bất biến | Lỗi vẫn có ý nghĩa nghiệp vụ | Phải thiết kế logic riêng cho cấu trúc phức tạp |
| Lưu seed | Replay thuận tiện trong cấu hình phù hợp | Không ổn định tuyệt đối khi framework đổi |
| Lưu input đã shrink | Regression bền vững, dễ hiểu | Cần cập nhật nếu hợp đồng miền thay đổi |
| Dùng oracle độc lập | Ít khả năng cùng mắc một bug | Phải duy trì cách tính tham chiếu |
| Kiểm tra luật đại số | Bao quát nhiều input, không cần đáp án cụ thể | Luật sai miền có thể tạo báo lỗi giả |
| Tách I/O khỏi core | Test chạy nhanh, không tác dụng phụ | Vẫn cần integration/concurrency tests |

Một property tốt thường có generator, oracle và shrink **vừa đủ** cho miền, không nhất thiết cần một ngôn ngữ DSL hoặc framework nội bộ phức tạp.

## 25. Quy trình áp dụng trong dự án Java

1. **Ghi rõ hợp đồng** của hàm: giá trị hợp lệ, tiền điều kiện, quan hệ liên trường và các trường hợp lỗi.
2. **Chọn một property mạnh**, có thể là luật đại số, bất biến hoặc oracle độc lập.
3. **Thiết kế generator từ kiểu cơ bản**, giới hạn dữ liệu để tránh tràn hoặc timeout ngoài ý muốn.
4. **Tổ hợp generator theo cấu trúc** của record, list, map, ADT hoặc chuỗi lệnh.
5. **Cố ý đưa biên vào phân bố**, không chỉ sinh giá trị trung bình.
6. **Đảm bảo shrink giữ hợp đồng**, đặc biệt với số dương, SKU duy nhất, thời gian và chuỗi trạng thái.
7. **Phân loại thất bại**: property sai, dữ liệu sai miền, ngoại lệ mong đợi hay lỗi hạ tầng.
8. **Lưu seed, phản ví dụ sau shrink và môi trường** đủ để tái hiện.
9. **Viết regression test cố định** từ lỗi thực tế đã tìm được.
10. **Theo dõi coverage và discard**, chỉnh generator nếu mất cân bằng.
11. **Giữ hàm nghiệp vụ thuần trong vòng sinh dữ liệu**, thử I/O ở ranh giới có kiểm soát.
12. **Đo chi phí kiểm thử** trong CI: nhóm smoke nhanh, nhóm PBT sâu hơn và kiểm thử tải/tích hợp riêng khi cần.

Quy trình này giúp mở rộng số trường hợp được kiểm tra mà không hy sinh khả năng giải thích khi một test thất bại.

## 26. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
| --- | --- |
| “PBT chỉ là sinh số ngẫu nhiên.” | Cần generator theo miền, property rõ và shrinking. |
| “Generator hợp lệ chỉ cần chạy nhiều lần.” | Phải tôn trọng bất biến và có phân bố đa dạng. |
| “Dùng `assume` loại gần hết mẫu vẫn ổn.” | Lãng phí và có thể cản trở shrink/coverage. |
| “Shrink luôn đưa số về 0.” | Có thể sai miền; số dương nên tiến về 1. |
| “Shrinker luôn tìm phản ví dụ nhỏ nhất toàn cục.” | Thường dùng heuristic, có thể dừng ở cực tiểu cục bộ. |
| “Exception constructor là cùng lỗi với phép tính sai.” | Có thể là shrink phá precondition, không phải property ban đầu. |
| “10.000 mẫu chứng minh code đúng.” | Không, chỉ kiểm tra tập hữu hạn được sinh. |
| “Seed tái hiện y hệt qua mọi phiên bản.” | Cần lưu cả input và cấu hình generator/framework. |
| “Một property kết quả không âm là đủ kiểm thử tổng tiền.” | Hàm luôn trả 0 vẫn vượt qua; cần property mạnh. |
| “Unique record tự bảo đảm SKU duy nhất.” | Record equality có thể xét nhiều trường, khác luật SKU. |
| “Optional rỗng có nghĩa lỗi.” | Nó có thể là vắng mặt hợp lệ; lỗi cần biểu diễn riêng. |
| “Hai mốc thời gian shrink độc lập luôn hợp lệ.” | Có thể phá `start <= end`. |
| “Property thuần tự tìm race database.” | Không; cần kiểm thử concurrency và transaction. |
| “Shrinker sửa được bug.” | Nó chỉ giảm đầu vào; người phát triển vẫn phải sửa implementation. |
| “Có thể gửi tiền/email thật hàng nghìn lần trong property.” | Phải tách side effect khỏi kiểm thử thuần. |

## 27. Bài tập vận dụng

**Bài 1 — từ ví dụ đến luật.** Cho test `sum([2,3,5]) == 10`. Hãy đề xuất hai property cho phép tính tổng và giới hạn generator để không tạo overflow ngoài phạm vi kiểm tra.

**Bài 2 — miền hợp lệ.** Tạo `CartLine(sku, quantity, unitCents)` với SKU không rỗng, quantity dương, giá không âm. Viết generator theo cấu trúc mà không loại bỏ phần lớn mẫu.

**Bài 3 — sức mạnh của oracle.** Vì sao property `lineTotal(line) >= 0` chưa đủ? Hãy viết một oracle độc lập hoặc quan hệ tuyến tính theo quantity.

**Bài 4 — thời gian.** Thiết kế generator của `Window(start,end)` thỏa `0 <= start <= end` bằng `start` và `duration`, không tràn khi cộng.

**Bài 5 — duy nhất theo SKU.** Vì sao `uniqueElements()` trên `CartLine` không đảm bảo các SKU khác nhau? Thiết kế generator từ danh sách ID phân biệt.

**Bài 6 — shrink số dương.** Với `quantity=20`, nêu các ứng viên shrink giữ quantity dương. Vì sao `0` không hợp lệ cho property tính tổng trên Line đã được kiểm tra?

**Bài 7 — phản ví dụ tối giản.** Hàm `buggySum` bỏ phần tử đầu. Từ `[7,0,-9,2]` hãy tìm một phản ví dụ một phần tử và giải thích nguyên nhân.

**Bài 8 — shrink sai miền.** Một shrinker tạo `new CartLine("SKU",0,100)` rồi constructor ném exception. Vì sao không được tự nhận đó là phản ví dụ của property tính tiền?

**Bài 9 — danh sách lệnh.** Reducer chỉ cho phép `ChangeQuantity` sau `AddItem`. Khi shrink, xóa `AddItem` ở đầu gây vấn đề gì? Đề xuất kiểm tra hợp lệ sau mỗi lần rút gọn.

**Bài 10 — map identity.** Viết property `map(identity, xs)=xs` và luật hợp thành với hai hàm thuần trên danh sách sinh ngẫu nhiên.

**Bài 11 — metamorphic property.** Với `distinctSorted`, đề xuất hai luật kiểm tra không cần biết chính xác danh sách đầu ra. Vì sao một hàm luôn trả rỗng vẫn có thể lọt qua một số luật yếu?

**Bài 12 — seed.** Sau khi property phát hiện lỗi và ghi seed, vì sao vẫn nên tạo regression test cố định từ phản ví dụ đã shrink?

**Bài 13 — đầu vào sai.** Sinh quantity `<= 0` để kiểm thử constructor. Property mong đợi là gì? Tại sao generator này không dùng cho kiểm thử tính tổng của Line hợp lệ?

**Bài 14 — coverage.** Một generator 99% tạo giỏ một dòng. Những lỗi nào có thể còn bỏ sót? Đề xuất các nhãn phân loại theo số dòng.

**Bài 15 — dấu phẩy động.** Vì sao không nên kiểm tra bit-for-bit luật kết hợp của cộng `double` trên mọi giá trị? Đề xuất cách hạn chế miền hoặc tiêu chí so sánh phù hợp.

**Bài 16 — side effect.** Nếu property chạy `paymentGateway.charge` thật 1.000 lần, rủi ro nào xuất hiện? Hãy tách kiểm tra quyết định thuần và kiểm thử hạ tầng.

**Bài 17 — nhỏ theo thước đo nào?** So sánh phản ví dụ `[100]` và `[1,1,1]`. Mẫu nào nhỏ hơn theo độ dài? Mẫu nào đơn giản hơn theo trị tuyệt đối? Tại sao shrink cần xác định thứ tự ưu tiên?

**Bài 18 — thiết kế đầy đủ.** Chọn một hàm thuần trong dự án, xác định miền, viết generator, nêu hai property độc lập, thiết kế shrink giữ bất biến và mô tả cách ghi regression test.

### Gợi ý đối chiếu

1. `sum(xs ++ [0]) = sum(xs)`, `sum(xs ++ ys)=sum(xs)+sum(ys)` trên miền không tràn.
2. Sinh quantity từ 1 tới ngưỡng, giá không âm, SKU từ tập ký tự được phép rồi dựng bằng constructor.
3. Hàm luôn trả 0 vẫn không âm; dùng oracle cộng lặp hoặc luật tuyến tính.
4. Sinh `start >= 0`, `duration >= 0`, giới hạn tổng không tràn rồi đặt `end=start+duration`.
5. Record bằng nhau theo toàn bộ trường; SKU duy nhất cần được áp ngay khi sinh ID.
6. Ví dụ 10, 5, 1; không dùng 0 vì sai miền.
7. `[1]` hoặc `[-1]` đều làm lỗi `skip(1)` rõ ràng.
8. Lỗi validation khác lỗi tính tiền; shrink đã phá precondition.
9. Replay chuỗi sau khi xóa hoặc tái sinh các lệnh sau theo trạng thái mới.
10. Dùng `Function.identity()` và `f.andThen(g)`; giữ callback thuần.
11. Idempotence và nhân đôi input; luật quá yếu chưa loại được implementation luôn trả rỗng.
12. Seed có thể đổi ý nghĩa khi generator/framework thay đổi; lưu dữ liệu lỗi cố định.
13. Constructor phải từ chối quantity không dương; khác miền của phép tính hợp lệ.
14. Lỗi nhiều SKU, thứ tự, chiết khấu hoặc mối quan hệ giữa dòng dễ bị bỏ sót.
15. Cộng floating-point làm tròn theo nhóm; giới hạn miền hoặc chọn chính sách so sánh số phù hợp.
16. Chọn fake/sandbox và thuần hóa quyết định; kiểm thử tích hợp với số lần và trạng thái được kiểm soát.
17. `[100]` nhỏ hơn theo chiều dài; `[1,1,1]` có các phần tử nhỏ hơn về độ lớn, tùy thước đo tổng.
18. Nêu rõ generator, oracle, bất biến shrink, seed và input rút gọn làm regression.

---

**Ghi nhớ:** **Sinh dữ liệu hợp lệ** là tạo nhiều mẫu thuộc đúng miền hợp đồng, bao gồm các cấu trúc và giá trị biên có khả năng phát hiện lỗi. **Shrinking** là tìm những đầu vào đơn giản hơn nhưng **vẫn hợp lệ và vẫn làm cùng thuộc tính thất bại**. Với hàm thuần, quá trình này dễ tái hiện và rất hiệu quả khi kết hợp các luật đại số, oracle độc lập, seed và regression test cố định. Tuy nhiên, nhiều mẫu không thay thế chứng minh hình thức; property test của lõi thuần cũng không thay cho kiểm thử I/O, giao dịch hay đồng thời.


