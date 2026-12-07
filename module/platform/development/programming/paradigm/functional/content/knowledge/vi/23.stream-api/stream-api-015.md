# Phạm vi phù hợp của Stream và trường hợp vòng lặp rõ ràng hơn

Java Stream API giúp viết các phép biến đổi dữ liệu theo phong cách hàm: **lọc**, **ánh xạ**, **tổng hợp**, **nhóm** và **chọn kết quả** bằng những toán tử có thể hợp thành. Tuy nhiên, không phải chương trình nào cũng rõ ràng hơn khi đổi `for` hoặc `while` thành một chuỗi `stream().map().filter().collect()` dài. Có những bài toán yêu cầu điều khiển từng bước, cập nhật một trạng thái cục bộ, thoát ở nhiều nhánh hoặc xử lý ngoại lệ có ngữ cảnh; khi đó vòng lặp tường minh có thể dễ đọc, dễ kiểm soát và dễ kiểm thử hơn.

Vấn đề thiết kế không phải «Stream tốt, vòng lặp xấu» hay ngược lại. Câu hỏi đúng là:

> **Mô hình nào diễn đạt ý định của thuật toán rõ nhất, giữ được các bất biến cần thiết và không che giấu tác dụng phụ?**

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Chúng ta vận dụng tư duy lập trình hàm ở mức mô hình ngôn ngữ — hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation và ranh giới hiệu ứng — để đưa ra quyết định thiết kế có cơ sở, thay vì chọn cú pháp theo sở thích.

> **Quy ước:** Mã ví dụ sử dụng Java 17 trở lên; `Stream.toList()` yêu cầu Java 16+. Mỗi đoạn có thể được xem là phạm vi minh họa riêng khi trùng tên biến. Những nhận định hiệu năng là **đánh đổi cần đo**, không phải bảo đảm rằng một cú pháp luôn nhanh hơn cú pháp khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định trường hợp **Stream phù hợp**: pipeline biến đổi dữ liệu, tổng hợp, chọn phần tử và gom nhóm với các callback thuần, không can thiệp nguồn.
2. Xác định trường hợp **vòng lặp phù hợp hơn**: thuật toán trạng thái, nhiều đường `break`/`continue`/`return`, phụ thuộc chỉ số, thao tác có thứ tự hoặc nhiều loại kết quả tích lũy.
3. So sánh **độ rõ ràng, tính đúng đắn, khả năng kiểm thử, tính lười, bộ nhớ, chi phí thực thi** và cách xử lý lỗi giữa hai cách viết.
4. Dự đoán các hiệu ứng của **short-circuit**, **single-use**, **stateful intermediate operations**, **parallel stream** và `peek`.
5. Phân biệt **mutation cục bộ được bao kín** với **mutable state chia sẻ**, từ đó không đồng nhất vòng lặp với vi phạm lập trình hàm.
6. Viết lại một bài toán từ vòng lặp sang Stream hoặc ngược lại mà **giữ nguyên hành vi** trên miền dữ liệu được xác định.
7. Áp dụng checklist để chọn thiết kế mà không biến Stream thành một DSL rối rắm hay vòng lặp thành nơi chứa quá nhiều trách nhiệm.

## 2. Hai cách diễn đạt cùng một phép tính

Giả sử cần lấy tên sản phẩm còn hàng, chuẩn hóa tên và sắp xếp:

~~~java
import java.util.List;

record Product(String name, int stock) {}

List<Product> products = List.of(
    new Product("  Sách  ", 5),
    new Product("Bút", 0),
    new Product("Vở", 8)
);

List<String> names = products.stream()
    .filter(product -> product.stock() > 0)
    .map(product -> product.name().trim())
    .sorted()
    .toList();

System.out.println(names); // [Sách, Vở]
~~~

Phép tính tương tự bằng vòng lặp:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> selected = new ArrayList<>();
for (Product product : products) {
    if (product.stock() <= 0) {
        continue;
    }
    selected.add(product.name().trim());
}
Collections.sort(selected);

List<String> result = List.copyOf(selected);
System.out.println(result); // [Sách, Vở]
~~~

Hai đoạn có thể cho cùng **giá trị đầu ra** trên dữ liệu mẫu, nhưng có những khác biệt:

- Stream mô tả pipeline ở mức **«lọc → chuyển đổi → sắp xếp → thu thập»**, bỏ nhiều chi tiết điều phối.
- Vòng lặp diễn tả rõ **«duyệt từng phần tử → bỏ qua → thêm vào → sắp xếp»**, giúp quan sát trạng thái tích lũy.
- `Stream.toList()` trả danh sách **không sửa được**; vòng lặp dùng `ArrayList` mutable rồi mới tạo một snapshot không sửa được bằng `List.copyOf`.
- Với các phần tử `null` hoặc callback ném lỗi, cần xem hợp đồng cụ thể trước khi tuyên bố hai phiên bản tương đương hoàn toàn.

**Đây là bài toán phù hợp với Stream**, bởi đường đi tuyến tính và mỗi phần tử được xử lý gần như độc lập, không cần điều khiển phức tạp.

## 3. Đừng nhầm phong cách hàm với một cú pháp cụ thể

Một hàm có thể **thuần** dù bên trong dùng biến cục bộ và vòng lặp:

~~~java
static long sumPositive(List<Integer> numbers) {
    long sum = 0L;
    for (int number : numbers) {
        if (number > 0) {
            sum += number;
        }
    }
    return sum;
}
~~~

Nếu `numbers` ổn định trong thời gian gọi, hàm này:

- Không ghi vào biến toàn cục.
- Không thay đổi đầu vào.
- Không thực hiện I/O.
- Cho cùng kết quả với cùng dữ liệu đầu vào, trừ những yếu tố ngoài hợp đồng đã loại trừ.

Biến `sum` được thay đổi **chỉ trong phạm vi nội bộ**, không phải trạng thái có thể quan sát từ bên ngoài. Vì vậy, tính thuần là tính chất **hành vi quan sát được** của phép tính, không phải luật cấm tuyệt đối ký tự `for`.

Cũng bài toán đó bằng Stream:

~~~java
static long sumPositiveStream(List<Integer> numbers) {
    return numbers.stream()
        .filter(n -> n > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

Trong một miền đầu vào phù hợp, cả hai cách đều có thể thuần. Lựa chọn Stream thường giúp đọc ra **mục tiêu tổng hợp** nhanh hơn; vòng lặp có thể hợp lý khi cần thêm logic điều khiển cục bộ.

Ngược lại, một pipeline Stream có callback sửa biến ngoài **không tự động là hàm thuần**:

~~~java
long[] total = {0L};
numbers.stream().forEach(n -> total[0] += n);
~~~

`total` nằm bên ngoài callback và đang được sửa bởi hiệu ứng; nếu thay bằng `parallelStream()`, mã này còn có nguy cơ race condition. Không nên lấy chữ «stream» làm chứng nhận thiết kế functional.

## 4. Bảng quyết định nhanh: nên dùng gì?

| Dấu hiệu bài toán | Thường ưu tiên | Lý do |
|---|---|---|
| Lọc, ánh xạ, sắp xếp, thu danh sách | Stream | Ý định là pipeline dữ liệu |
| Tổng, min/max, đếm, kiểm tra tồn tại | Stream hoặc phép toán chuyên dụng | `sum`, `count`, `anyMatch` nói rõ mục tiêu |
| Nhóm phần tử theo khóa | Stream + collector | `groupingBy` biểu đạt trực tiếp |
| Tìm phần tử đầu theo điều kiện | Cả hai | `findFirst` và `return` trong loop đều rõ |
| Trạng thái thay đổi qua từng ký tự/bước | Vòng lặp | Chuyển trạng thái, điều kiện thoát được trình bày trực tiếp |
| Có nhiều nhánh `continue`/`break` và xử lý lỗi riêng | Vòng lặp | Điều khiển tường minh dễ theo dõi hơn |
| Phụ thuộc nhiều vào vị trí `i-1`, `i`, `i+1` | Thường vòng lặp | Chỉ số có vai trò trung tâm |
| Vừa thu kết quả hợp lệ vừa thu lỗi theo dòng | Vòng lặp hoặc collector chuyên biệt | Tránh state chia sẻ trong `forEach` |
| Nguồn I/O phải đóng đúng phạm vi | Cả hai nếu dùng `try-with-resources` | Vòng đời nguồn quan trọng hơn cú pháp |
| Nguồn vô hạn, chỉ cần tiền tố | Stream + short-circuit | `limit`/`takeWhile` mô tả nhu cầu rõ |
| Thuật toán tối ưu trong hot path | Đo cả hai | Cần benchmark thực tế, không dự đoán bằng phong cách |
| Muốn chạy song song dễ dàng | Stream có thể hỗ trợ | Chỉ khi callback và phép gộp tuân hợp đồng, chi phí đáng giá |

Không coi bảng là quy tắc cứng. Một vòng lặp 4 dòng có thể dễ đọc hơn một pipeline với collector khó hiểu; một Stream ngắn có thể loại bỏ cả trang lệnh mutation và biến trạng thái.

## 5. Stream phù hợp khi dữ liệu đi qua chuỗi biến đổi tuyến tính

Điểm mạnh của Stream là **gọi tên từng phép biến đổi** thay vì quản lý cách duyệt.

~~~java
import java.util.List;

record Employee(String name, String department, boolean active) {}

static List<String> activeEngineeringNames(List<Employee> employees) {
    return employees.stream()
        .filter(Employee::active)
        .filter(e -> "engineering".equals(e.department()))
        .map(Employee::name)
        .map(String::trim)
        .sorted()
        .toList();
}
~~~

Người đọc dễ trả lời: hàm này **chọn nhân viên đang hoạt động ở bộ phận engineering, lấy tên, chuẩn hóa và sắp xếp**. Không cần theo dõi một biến `result` được thêm vào ở nhánh nào.

### Hàm bậc cao khuyến khích tách logic

~~~java
import java.util.List;

final class MyRules {
    private MyRules() {}

    static boolean isEligible(Employee employee) {
        return employee.active()
            && "engineering".equals(employee.department());
    }

    static String normalizedName(Employee employee) {
        return employee.name().trim();
    }

    static List<String> eligibleNames(List<Employee> employees) {
        return employees.stream()
            .filter(MyRules::isEligible)
            .map(MyRules::normalizedName)
            .sorted()
            .toList();
    }
}
~~~

Trong ví dụ, `Employee` là record được khai báo ngay ở mục trước. Lớp `MyRules` chứa hai quy tắc thuần có tên rõ và một pipeline sử dụng chúng; có thể kiểm thử riêng `isEligible`, `normalizedName` hoặc cả pipeline mà không cần I/O.

### Đừng kéo pipeline dài vô hạn

Một chuỗi mười lăm `map`/`filter` với nhiều lambda lồng nhau có thể khó đọc hơn tên một số phương thức nghiệp vụ:

~~~java
static List<String> activeNames(List<Employee> employees) {
    return employees.stream()
        .filter(MyRules::isEligible)
        .map(MyRules::normalizedName)
        .sorted()
        .toList();
}
~~~

**Tiêu chí:** nếu người đọc cần giữ quá nhiều dữ liệu trung gian trong đầu để hiểu một lambda, hãy đặt tên biến hoặc tách hàm; không nhất thiết quay về vòng lặp ngay.

## 6. Stream phù hợp với các phép tổng hợp có tên rõ

~~~java
import java.util.List;

record Sale(String sku, long cents, boolean paid) {}

static long totalPaid(List<Sale> sales) {
    return sales.stream()
        .filter(Sale::paid)
        .mapToLong(Sale::cents)
        .sum();
}

static long countPaid(List<Sale> sales) {
    return sales.stream()
        .filter(Sale::paid)
        .count();
}

static boolean hasUnpaid(List<Sale> sales) {
    return sales.stream().anyMatch(sale -> !sale.paid());
}
~~~

`sum`, `count` và `anyMatch` giúp diễn đạt mục tiêu mà không cần tạo biến tích lũy ở tầng gọi.

**Độ chính xác số học:** cộng số nguyên `long` có thể tràn theo ngữ nghĩa Java; `LongStream.sum()` không tự báo tràn số. Nếu tài chính yêu cầu phát hiện tràn, có thể dùng một phép gộp kiểm tra bằng `Math.addExact`, `BigDecimal` hoặc một mô hình số phù hợp. Điều này là yêu cầu nghiệp vụ, không phụ thuộc ta chọn Stream hay loop.

### Tính thuần của các callback

Để luật hợp thành của Stream có thể suy luận dễ dàng, `filter` và `map` nên ưu tiên:

- Không sửa collection nguồn.
- Không ghi vào đối tượng chia sẻ.
- Không phụ thuộc thời gian, số lượt gọi hoặc thứ tự thực thi callback.
- Trả kết quả từ đầu vào và dữ liệu cấu hình ổn định.

Đó là **kỷ luật thiết kế**, không phải ràng buộc tự động của compiler.

## 7. Stream phù hợp khi nhóm và thu thập dữ liệu

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, long price) {}

static Map<String, List<Item>> groupByCategory(List<Item> items) {
    return items.stream()
        .collect(Collectors.groupingBy(Item::category));
}

static Map<String, Long> countByCategory(List<Item> items) {
    return items.stream()
        .collect(Collectors.groupingBy(
            Item::category,
            Collectors.counting()
        ));
}
~~~

Khi mục tiêu là **gom nhóm**, `groupingBy` nói thẳng ý định và giúp thư viện quản lý việc tạo các bucket. Bản loop tương đương phải tự quản lý `Map` và thêm vào từng danh sách:

~~~java
import java.util.ArrayList;
import java.util.HashMap;

Map<String, List<Item>> groups = new HashMap<>();
for (Item item : items) {
    groups.computeIfAbsent(
        item.category(),
        ignored -> new ArrayList<>()
    ).add(item);
}
~~~

Vòng lặp vẫn dễ hiểu, đặc biệt khi cần nhiều bước xử lý mỗi nhóm; Stream có lợi khi **collector chuẩn đã diễn tả chính xác kết quả cần tạo**.

**Nhắc lại về hợp đồng:** `Collectors.groupingBy` không mặc định bảo đảm thứ tự duyệt key của Map hay loại Map cụ thể. Nếu cần thứ tự ổn định, hãy chọn collector với map factory phù hợp hoặc sắp xếp rõ ràng.

## 8. Tìm phần tử đầu: hai cách đều rõ

Với `List` có encounter order, tìm đối tượng đầu tiên đáp ứng predicate:

~~~java
import java.util.Optional;

static Optional<Employee> findFirstActive(List<Employee> employees) {
    return employees.stream()
        .filter(Employee::active)
        .findFirst();
}
~~~

Vòng lặp tương đương:

~~~java
static Optional<Employee> findFirstActiveLoop(
    List<Employee> employees
) {
    for (Employee employee : employees) {
        if (employee.active()) {
            return Optional.of(employee);
        }
    }
    return Optional.empty();
}
~~~

Cả hai đều diễn đạt đúng «tìm phần tử đầu tiên» và có thể dừng sớm. Nếu thuật toán chỉ có một điều kiện ngắn, không có lý do phải ép toàn bộ codebase chỉ dùng một phong cách.

### Khi nào chọn cách nào?

- `stream().filter(...).findFirst()` phù hợp khi điều kiện là một **phép lọc thuần** và đầu ra có thể rỗng.
- Vòng lặp phù hợp khi mỗi ứng viên phải trải qua **nhiều bước có thể trả lỗi, thử lại, hoặc trả kết quả đặc biệt khác nhau**.

Một nguồn không có encounter order khiến `findFirst` không còn ý nghĩa «đầu theo thứ tự List»; nếu phải biết phần tử nào là đầu, hãy xác định thứ tự rõ ràng trong dữ liệu hoặc theo comparator.

## 9. Vòng lặp rõ ràng hơn khi có máy trạng thái

Xét việc đọc chuỗi chứa các đoạn được đặt trong dấu ngoặc vuông và trích các đoạn nội dung. Thuật toán phải nhớ **đang ở trong đoạn hay ngoài đoạn**, đồng thời thay đổi cách xử lý ký tự tiếp theo:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> extractSections(String input) {
    List<String> result = new ArrayList<>();
    StringBuilder current = new StringBuilder();
    boolean inside = false;

    for (int i = 0; i < input.length(); i++) {
        char ch = input.charAt(i);

        if (ch == '[') {
            if (inside) {
                throw new IllegalArgumentException(
                    "Nested '[' at index " + i
                );
            }
            inside = true;
            current.setLength(0);
        } else if (ch == ']') {
            if (!inside) {
                throw new IllegalArgumentException(
                    "Unexpected ']' at index " + i
                );
            }
            result.add(current.toString());
            inside = false;
        } else if (inside) {
            current.append(ch);
        }
    }

    if (inside) {
        throw new IllegalArgumentException("Unclosed section");
    }

    return List.copyOf(result);
}

// extractSections("a[x]b[yz]") -> ["x", "yz"]
~~~

Thuật toán có **trạng thái cục bộ thay đổi theo mỗi ký tự**. Có thể cố mô hình hóa nó bằng `IntStream.range(...).collect(...)` với một collector tùy biến, nhưng trong một hàm nhỏ, vòng lặp:

- Thể hiện rõ trạng thái `inside` và buffer `current`.
- Diễn tả trực tiếp vị trí lỗi `i`.
- Không phải đặt mutation vào callback `forEach`.
- Cho phép giải thích invariant tại mỗi bước.

Với yêu cầu ngữ pháp phức tạp hơn, có thể xây **parser thuần với trạng thái tường minh** hoặc dùng thư viện parser. Điểm mấu chốt vẫn là **mô hình bài toán**, không phải việc loại bỏ `for` bằng mọi giá.

## 10. Vòng lặp rõ ràng hơn khi có nhiều đường điều khiển

Giả sử quét một danh sách yêu cầu, phải bỏ qua phần tử không hợp lệ, dừng khi hết hạn và trả ngay khi tìm được kết quả:

~~~java
import java.util.List;
import java.util.Optional;

record Candidate(String id, boolean valid, boolean accepted) {}

static Optional<String> pickCandidate(
    List<Candidate> candidates,
    int maxInspected
) {
    if (maxInspected < 0) {
        throw new IllegalArgumentException("maxInspected < 0");
    }

    int inspected = 0;
    for (Candidate candidate : candidates) {
        if (inspected >= maxInspected) {
            break;
        }
        inspected++;

        if (!candidate.valid()) {
            continue;
        }
        if (candidate.accepted()) {
            return Optional.of(candidate.id());
        }
    }
    return Optional.empty();
}
~~~

Trong đoạn này, vòng lặp cho thấy rõ ba ý nghĩa:

1. `break` khi đạt giới hạn số phần tử được kiểm.
2. `continue` bỏ ứng viên không hợp lệ nhưng vẫn tính vào lượt kiểm.
3. `return` kết thúc ngay khi gặp ứng viên được chấp nhận.

Có thể diễn đạt một phần bằng `limit(maxInspected).filter(...).findFirst()` khi các điều kiện phù hợp, và bản Stream ngắn có thể **còn rõ hơn**:

~~~java
static Optional<String> pickCandidateStream(
    List<Candidate> candidates,
    long maxInspected
) {
    if (maxInspected < 0) {
        throw new IllegalArgumentException("maxInspected < 0");
    }
    return candidates.stream()
        .limit(maxInspected)
        .filter(Candidate::valid)
        .filter(Candidate::accepted)
        .map(Candidate::id)
        .findFirst();
}
~~~

**Bài học:** nhiều `break`/`continue` là tín hiệu cần xem xét, không phải bằng chứng tuyệt đối vòng lặp tốt hơn. Hãy so sánh **phiên bản Stream thật sự biểu đạt đúng semantics**, rồi chọn cách dễ giải thích nhất.

## 11. Vòng lặp rõ ràng hơn khi vị trí phần tử là trọng tâm

Một số bài toán yêu cầu xem phần tử hiện tại và **phần tử đứng trước**:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> differences(List<Integer> values) {
    List<Integer> result = new ArrayList<>();

    for (int i = 1; i < values.size(); i++) {
        int previous = values.get(i - 1);
        int current = values.get(i);
        result.add(current - previous);
    }
    return List.copyOf(result);
}

// differences([4, 10, 7]) -> [6, -3]
~~~

Có thể viết Stream:

~~~java
import java.util.stream.IntStream;

static List<Integer> differencesStream(List<Integer> values) {
    return IntStream.range(1, values.size())
        .mapToObj(i -> values.get(i) - values.get(i - 1))
        .toList();
}
~~~

Cả hai đều đúng với `List` hỗ trợ truy cập vị trí hiệu quả như `ArrayList` hoặc danh sách bất biến dựa trên mảng. Nhưng với `LinkedList`, lặp chỉ số rồi gọi `get(i)` có thể dẫn đến **chi phí bậc hai**; tốt hơn dùng iterator đi tuần tự.

Vì vậy, một câu «Stream luôn nhanh hơn vì không có index» hoặc «loop luôn nhanh hơn» đều thiếu căn cứ. Khi thuật toán phụ thuộc vị trí, hãy xét **đặc tính dữ liệu nguồn** và nhu cầu đọc cặp phần tử.

### Iterator giúp tránh truy cập theo chỉ số tốn kém

~~~java
import java.util.Iterator;

static List<Integer> differencesIterative(List<Integer> values) {
    Iterator<Integer> iterator = values.iterator();
    if (!iterator.hasNext()) {
        return List.of();
    }

    int previous = iterator.next();
    List<Integer> result = new ArrayList<>();

    while (iterator.hasNext()) {
        int current = iterator.next();
        result.add(current - previous);
        previous = current;
    }

    return List.copyOf(result);
}
~~~

Trong bài toán duyệt cặp liền kề trên cấu trúc có iterator tuyến tính, vòng lặp trên iterator thường diễn đạt **sự phụ thuộc trạng thái trước/sau** rất tự nhiên.

## 12. Nhiều kết quả và lỗi theo từng phần tử: đừng ép vào forEach

Một tác vụ import dữ liệu có thể cần hai đầu ra:

- Những dòng hợp lệ đã chuyển thành dữ liệu.
- Những lỗi có **số thứ tự dòng và nguyên nhân** để trả cho người dùng.

Nếu viết:

~~~java
List<String> good = new ArrayList<>();
List<String> errors = new ArrayList<>();

lines.stream().forEach(line -> {
    // Thêm vào good hoặc errors...
});
~~~

ta đang dùng Stream chủ yếu để **thực hiện side effect trên hai danh sách mutable**. Bản tuần tự có thể hoạt động, nhưng thêm `parallel()` dễ gây rủi ro, và ý định «phân loại mỗi dòng» không hiển thị như một phép biến đổi giá trị.

Một vòng lặp với state cục bộ rõ ràng hơn trong trường hợp này:

~~~java
import java.util.ArrayList;
import java.util.List;

record ParsedPrice(String sku, long cents) {}
record RowError(int lineNumber, String message) {}

record ImportReport(
    List<ParsedPrice> accepted,
    List<RowError> errors
) {
    ImportReport {
        accepted = List.copyOf(accepted);
        errors = List.copyOf(errors);
    }
}

static ImportReport importPrices(List<String> lines) {
    List<ParsedPrice> accepted = new ArrayList<>();
    List<RowError> errors = new ArrayList<>();

    for (int index = 0; index < lines.size(); index++) {
        String line = lines.get(index);
        if (line.isBlank()) {
            continue;
        }

        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            errors.add(new RowError(index + 1, "Sai định dạng"));
            continue;
        }

        try {
            long cents = Long.parseLong(parts[1].trim());
            if (cents < 0) {
                errors.add(new RowError(index + 1, "Giá âm"));
                continue;
            }
            accepted.add(new ParsedPrice(parts[0].trim(), cents));
        } catch (NumberFormatException exception) {
            errors.add(new RowError(index + 1, "Giá không phải số"));
        }
    }

    return new ImportReport(accepted, errors);
}
~~~

~~~java
ImportReport report = importPrices(List.of(
    "book,12000",
    "pen,abc",
    " bag ,9000"
));

System.out.println(report.accepted().size()); // 2
System.out.println(report.errors().get(0).lineNumber()); // 2
~~~

Điểm tốt của phiên bản vòng lặp:

- **Thứ tự lỗi theo dòng** rõ ràng.
- Mỗi dòng có thể đi qua nhiều nhánh `continue`.
- Trạng thái mutable `accepted` và `errors` chỉ tồn tại **bên trong hàm**, cuối cùng được đóng gói thành record với danh sách không sửa được.
- Nếu đầu vào ổn định và không có I/O bên trong, hàm là phép biến đổi dữ liệu có thể kiểm thử lặp lại.

**Không có nghĩa Stream không làm được.** Có thể `map` mỗi dòng thành một `Result<ParsedPrice,RowError>` rồi dùng collector phân nhóm các nhánh. Khi kiểu kết quả đã là một phần của kiến trúc và dùng lại nhiều nơi, cách đó có thể sáng sủa hơn. Nhưng tạo hai mutable side effect trực tiếp trong `forEach` thường không phải lựa chọn đầu tiên.

## 13. Mutation cục bộ và shared mutation không giống nhau

Hãy phân biệt:

~~~java
static List<Integer> squares(List<Integer> input) {
    List<Integer> output = new ArrayList<>();
    for (int value : input) {
        output.add(value * value);
    }
    return List.copyOf(output);
}
~~~

với:

~~~java
private static final List<Integer> GLOBAL_OUTPUT =
    new ArrayList<>();

static void addSquaresGlobally(List<Integer> input) {
    for (int value : input) {
        GLOBAL_OUTPUT.add(value * value);
    }
}
~~~

Trong cách thứ nhất, danh sách mutable có **quyền sở hữu cục bộ** và không thoát ra dưới dạng có thể sửa qua API trả về. Trong cách thứ hai, mỗi lần gọi làm thay đổi trạng thái toàn cục.

Lập trình hàm ưu tiên **tách tác dụng phụ khỏi lõi tính toán**; nó không buộc mọi thuật toán phải tránh hoàn toàn cấu trúc tạm mutable trong implementation. Một builder cục bộ có thể tiết kiệm chi phí và dễ đọc mà vẫn cung cấp **giá trị đầu ra bất biến**.

Tuy nhiên, `List.copyOf` chỉ sao chép cấu trúc list; nếu phần tử là đối tượng mutable, cần kiểm soát alias đến các phần tử để bảo đảm bất biến sâu khi cần.

## 14. I/O và checked exception: vòng lặp có thể dễ hiểu hơn

Phần lớn functional interface chuẩn của Stream như `Function<T,R>` không khai báo checked exception. Nếu mapper gọi một hàm ném `IOException`, lambda không thể tự động truyền checked exception qua `Function.apply`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static List<String> loadFiles(List<Path> paths) throws IOException {
    List<String> contents = new ArrayList<>();

    for (Path path : paths) {
        contents.add(Files.readString(path));
    }
    return List.copyOf(contents);
}
~~~

Đoạn vòng lặp diễn đạt rõ:

- Đọc tệp **tuần tự** theo danh sách.
- Khi một lời gọi `Files.readString` ném `IOException`, hàm thoát với exception ấy.
- Những tệp trước đó có thể đã được đọc; không có «rollback» cho tác dụng phụ.

Phiên bản Stream cần xử lý checked exception theo hợp đồng khác:

~~~java
// Không biên dịch trực tiếp:
// paths.stream().map(Files::readString).toList();
// vì Files.readString có thể ném IOException.
~~~

Các lựa chọn hợp lệ gồm:

1. **Giữ vòng lặp** nếu checked exception và ngữ cảnh xử lý lỗi là trọng tâm.
2. Viết hàm adapter chuyển ngoại lệ thành **kết quả có lỗi** (`Result`/`Either` theo kiểu dự án).
3. Chuyển exception thành unchecked exception một cách **có chủ đích**, đồng thời giữ thông tin nguyên nhân và tài liệu hóa hợp đồng; không làm thế chỉ để «được dùng Stream».

Khi logic I/O gồm nhiều bước acquire–use–release, có thể tách **lớp biên hiệu ứng** khỏi **lõi thuần** và sử dụng Stream ở phần biến đổi dữ liệu sau khi đã đọc:

~~~java
static List<String> normalizedLines(Path path) throws IOException {
    List<String> lines = Files.readAllLines(path);
    return lines.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
}
~~~

Chọn cách này khi dữ liệu **vừa với bộ nhớ**; `readAllLines` materialize toàn bộ tệp và không phù hợp với tệp rất lớn.

## 15. Nguồn I/O lười: cả Stream và vòng lặp đều cần đóng

Với tệp lớn, Stream từ `Files.lines` có thể tiết kiệm bộ nhớ:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmpty(Path path) throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .count();
    }
}
~~~

Vòng lặp qua `BufferedReader` cũng xử lý dần mà không cần giữ toàn bộ tệp:

~~~java
import java.io.BufferedReader;

static long countNonEmptyLoop(Path path) throws IOException {
    long count = 0L;
    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (!line.trim().isEmpty()) {
                count++;
            }
        }
    }
    return count;
}
~~~

**Cả hai đều đúng** khi nguồn được đóng bằng `try-with-resources` và hợp đồng lỗi phù hợp.

- Stream có lợi khi xử lý mỗi dòng là **một chuỗi biến đổi dữ liệu**.
- Vòng lặp có thể rõ hơn khi phải gắn **số dòng, vị trí byte, trạng thái parser hoặc xử lý riêng lỗi từng dòng**.
- Stream terminal operation **không tự động đóng** mọi nguồn; tài nguyên I/O vẫn cần được giải phóng.

### Lỗi thường gặp: để phép tính lười thoát khỏi phạm vi tài nguyên

~~~java
// KHÔNG NÊN LÀM:
static Stream<String> invalid(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank());
    }
}
~~~

Hàm trả một pipeline chưa tiêu thụ, nhưng khối `try` đã đóng nguồn. Người gọi không còn quyền đọc. Nếu muốn trả stream còn mở, phải **chuyển trách nhiệm close cho người gọi** bằng hợp đồng rõ; hoặc tốt hơn, tiêu thụ bên trong callback/bracket để vòng đời tài nguyên được kiểm soát.

## 16. Lazy evaluation: Stream có thể dừng sớm mà không cần break

Stream có thể tốt hơn vòng lặp khi người đọc nhìn thấy một phép chọn hữu hạn trên nguồn lười:

~~~java
import java.util.stream.Stream;

List<Integer> firstFiveOdd = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 != 0)
    .limit(5)
    .toList();

System.out.println(firstFiveOdd); // [1, 3, 5, 7, 9]
~~~

Nguồn có thể sinh vô hạn, nhưng `limit(5)` cho đường dừng hữu hạn. Bản vòng lặp:

~~~java
List<Integer> odds = new ArrayList<>();
for (int n = 1; odds.size() < 5; n++) {
    if (n % 2 != 0) {
        odds.add(n);
    }
}
~~~

Hai cách đều dễ hiểu. Stream diễn đạt **pipeline dữ liệu sinh theo nhu cầu**; vòng lặp diễn đạt **điều kiện dừng của thuật toán**.

**Cảnh báo:** nếu nguồn vô hạn nhưng pipeline dùng `sorted()` rồi `findFirst()` hoặc dùng `toList()` mà không có đường dừng phù hợp, chương trình có thể không kết thúc hoặc cạn tài nguyên. Tính lười không tự giải quyết bài toán vô hạn.

## 17. Side effect trong Stream: khi biểu đạt bị sai mục đích

~~~java
List<Integer> output = new ArrayList<>();

numbers.stream()
    .map(n -> {
        output.add(n * 2);
        return n * 2;
    })
    .count();
~~~

Đoạn này có ý định **thu kết quả bằng mutation**, nhưng terminal operation lại là `count`. Một implementation Stream có thể tính được kích thước nguồn mà không thực thi mapper nếu kết quả đếm không đổi; `output` có thể vẫn rỗng.

Đây không phải chỉ là «tối ưu hóa bất ngờ»: API không bảo đảm một callback trung gian được chạy để tạo ra **hiệu ứng nằm ngoài kết quả pipeline**.

### Viết đúng ý định dưới dạng dữ liệu

~~~java
List<Integer> output = numbers.stream()
    .map(n -> n * 2)
    .toList();
~~~

Hoặc nếu cần ghi dữ liệu **thật sự là hành động chính**, có thể dùng vòng lặp:

~~~java
for (int number : numbers) {
    auditService.record(number);
}
~~~

Vòng lặp làm rõ đây là một **chuỗi hành động có hiệu ứng**, không phải một biến đổi dữ liệu. Nếu mỗi bước có lỗi, retry hoặc rollback bù trừ, nên đặt logic ấy trong một đơn vị nghiệp vụ có hợp đồng rõ hơn là giấu trong `peek`/`map`.

### peek chủ yếu để quan sát, không làm nghiệp vụ

`peek` là intermediate operation. Với một số pipeline như `stream().peek(log).count()` trên nguồn biết sẵn kích thước, callback `peek` **có thể không chạy**. Không gửi thông báo, ghi DB, trừ tiền hoặc phát sự kiện bắt buộc trong `peek`.

## 18. `forEach` không phải phép thay thế vòng lặp tổng quát

Nhiều người viết:

~~~java
items.stream().forEach(item -> {
    process(item);
});
~~~

Khi chỉ cần lặp và gọi một hành động, mã đó có thể hợp lệ. Nhưng hãy xem vòng lặp:

~~~java
for (Item item : items) {
    process(item);
}
~~~

Nó ngắn hơn, không cần pipeline trung gian và biểu thị trực tiếp **thực hiện hành động**. Vòng lặp còn hỗ trợ `break`, `continue` và `return` của phương thức bao ngoài theo cú pháp thông thường.

Trong callback lambda của `forEach`, `return` chỉ trả về **từ lời gọi lambda hiện tại**, không phải từ phương thức bao ngoài; không thể viết `break`/`continue` như trong thân vòng lặp.

~~~java
for (Item item : items) {
    if (shouldStop(item)) {
        break;
    }
    if (shouldSkip(item)) {
        continue;
    }
    process(item);
}
~~~

Đừng cố dùng exception làm «break giả» để ép một đoạn điều khiển rõ ràng thành `forEach`. Nếu một tác vụ đơn giản cần chạy tuần tự với nhiều nhánh điều khiển, vòng lặp thường là lựa chọn hợp lý.

## 19. Chạy song song: không phải lý do tự động chọn Stream

Stream hỗ trợ `parallelStream()` hoặc `parallel()`, nhưng chỉ có lợi nếu:

1. Công việc đủ lớn hoặc đủ nặng để bù chi phí chia/gộp.
2. Nguồn được phân chia hiệu quả.
3. Mapper và predicate **stateless, non-interfering**.
4. Phép tổng hợp tuân hợp đồng **associative** và identity phù hợp.
5. Yêu cầu thứ tự kết quả không khiến phần lớn lợi ích bị mất.
6. Tài nguyên CPU/I/O và hoạt động đồng thời với các tác vụ khác được xem xét.

~~~java
long total = numbers.parallelStream()
    .mapToLong(n -> (long) n * n)
    .sum();
~~~

Với phép tính độc lập theo phần tử, chạy song song có thể phù hợp. Nhưng:

~~~java
List<Integer> shared = new ArrayList<>();
numbers.parallelStream().forEach(shared::add);
~~~

không an toàn vì `ArrayList` không hỗ trợ mutation đồng thời không đồng bộ. Nếu muốn kết quả danh sách:

~~~java
List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .toList();
~~~

Với nguồn có encounter order như `List`, `toList()` giữ thứ tự kết quả, nhưng điều đó **không bảo đảm callback thực thi theo thứ tự encounter**.

**Lưu ý về hiệu năng:** parallel stream có thể tương tác không mong muốn với các tác vụ khác sử dụng common fork-join pool, dữ liệu nhỏ, blocking I/O hoặc stateful operations. Không nên bật parallel chỉ vì tên nghe nhanh hơn; cần benchmark và xem giới hạn tài nguyên thực tế.

## 20. Độ phức tạp và bộ nhớ: đếm công việc thực sự

Giả sử cần tìm phần tử nhỏ nhất và chỉ trả một giá trị:

~~~java
import java.util.Comparator;

int min = numbers.stream()
    .min(Comparator.naturalOrder())
    .orElseThrow();
~~~

Vòng lặp một lượt:

~~~java
if (numbers.isEmpty()) {
    throw new IllegalArgumentException("empty");
}
int minValue = numbers.get(0);
for (int index = 1; index < numbers.size(); index++) {
    minValue = Math.min(minValue, numbers.get(index));
}
~~~

Trên danh sách truy cập vị trí hiệu quả, cả hai phiên bản đều có thể cần \(O(n)\) phép so sánh và \(O(1)\) bộ nhớ phụ cho phép tìm min. **Khác cú pháp không tự đổi bậc độ phức tạp**.

Nhưng nếu muốn lấy 10 phần tử nhỏ nhất:

~~~java
List<Integer> smallest = numbers.stream()
    .sorted()
    .limit(10)
    .toList();
~~~

`sorted()` là stateful operation có thể phải giữ dữ liệu để sắp toàn nguồn; không nên coi `limit(10)` làm thao tác sắp xếp chỉ tốn \(O(10)\) bộ nhớ. Khi dữ liệu lớn và yêu cầu top-k, một **priority queue kích thước k** có thể thích hợp hơn sắp toàn bộ:

~~~java
import java.util.Collections;
import java.util.PriorityQueue;

static List<Integer> smallestK(List<Integer> values, int k) {
    if (k < 0) {
        throw new IllegalArgumentException("k < 0");
    }
    if (k == 0) {
        return List.of();
    }

    PriorityQueue<Integer> maxHeap =
        new PriorityQueue<>(Collections.reverseOrder());

    for (int value : values) {
        if (maxHeap.size() < k) {
            maxHeap.add(value);
        } else if (value < maxHeap.peek()) {
            maxHeap.poll();
            maxHeap.add(value);
        }
    }

    return maxHeap.stream().sorted().toList();
}
~~~

Với số phần tử \(n\) và \(k\le n\), thuật toán heap có thể đạt \(O(n\log k)\) thời gian cộng bước sắp \(O(k\log k)\), và \(O(k)\) bộ nhớ cho heap. Điều này thường có lợi khi \(k\ll n\). Nhưng không nên suy rằng Stream **không thể** hiện thực top-k; ta có thể viết collector/thuật toán riêng. Câu hỏi là **mô hình thuật toán nào rõ và phù hợp với chi phí**.

## 21. Primitive stream và boxing: một cân nhắc hiệu năng

~~~java
int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

`IntStream` dùng số nguyên primitive để thực hiện các phép tính số chuyên dụng; có thể giảm boxing/unboxing so với việc giữ toàn bộ xử lý dưới dạng `Stream<Integer>`. Vòng lặp trên `int[]`:

~~~java
static long sumArray(int[] values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

Nếu muốn một Stream tránh boxing cho dữ liệu `int[]`:

~~~java
import java.util.Arrays;

static long sumArrayStream(int[] values) {
    return Arrays.stream(values)
        .asLongStream()
        .sum();
}
~~~

Hai hàm dùng `long` để tích lũy; vẫn cần xem yêu cầu xử lý tràn nếu số lượng/giá trị rất lớn. Không nên phát biểu rằng vòng lặp **luôn nhanh hơn** Stream primitive hoặc ngược lại: JIT, phiên bản JDK, kích thước dữ liệu, CPU, độ nóng của code và kiểu cấu trúc dữ liệu đều có ảnh hưởng.

### Đo lường thay vì tranh luận cảm tính

Khi quyết định vì hiệu năng:

- Xây benchmark có warm-up và đo ổn định; trong Java thường dùng **JMH**.
- Tránh đo bằng một lần `System.nanoTime()` rồi kết luận.
- Kiểm tra hai implementation thực sự **cùng công việc và kết quả**.
- Phân biệt throughput, latency, số object được cấp phát, GC và độ sử dụng CPU.
- Đo ở kích thước và phân phối dữ liệu gần thực tế, không chỉ danh sách 10 phần tử.

**Độ rõ ràng** thường quan trọng hơn chênh lệch rất nhỏ khi không có bằng chứng đây là hot path.

## 22. Refactor vòng lặp sang Stream đúng lúc

Xem một vòng lặp thuần dạng **lọc rồi biến đổi**:

~~~java
static List<String> normalizePositiveLabels(
    List<Label> labels
) {
    List<String> result = new ArrayList<>();
    for (Label label : labels) {
        if (label.count() > 0) {
            result.add(label.name().trim().toUpperCase());
        }
    }
    return List.copyOf(result);
}

record Label(String name, int count) {}
~~~

Các bước refactor có cơ sở:

1. Xác định **nguồn**: `labels`.
2. Xác định phép **lọc**: `count > 0`.
3. Xác định phép **ánh xạ**: chuẩn hóa tên.
4. Xác định **kết quả cuối**: danh sách không sửa được, giữ thứ tự encounter.

~~~java
static List<String> normalizePositiveLabelsStream(
    List<Label> labels
) {
    return labels.stream()
        .filter(label -> label.count() > 0)
        .map(label -> label.name().trim().toUpperCase())
        .toList();
}
~~~

Hai phiên bản có kết quả tương ứng trên dữ liệu hợp lệ trong hợp đồng. Nhưng để đảm bảo **tương đương quan sát được**, cần xét:

- `toUpperCase()` dùng locale mặc định theo Java; nếu cần chuẩn hóa bất biến theo môi trường, hãy chọn `toUpperCase(Locale.ROOT)` hoặc locale nghiệp vụ rõ ràng.
- Nếu `name()` có thể `null`, cả hai có thể ném `NullPointerException`; có nên validate hoặc coi null là dữ liệu thiếu?
- Nếu nguồn mutable bị thay đổi đồng thời, cả hai cần hợp đồng đồng thời rõ.
- `Stream.toList()` có thể chứa null, còn `List.copyOf` từ chối phần tử null; ví dụ này gọi `trim` trên tên nên mapper không tạo null, nhưng refactor tổng quát cần kiểm.

**Quy trình refactor tốt:** xác định giá trị, thứ tự, ngoại lệ, side effects và tính không sửa được của kết quả; sau đó test trên các trường hợp biên.

## 23. Refactor Stream sang vòng lặp khi ý định bị che khuất

Giả sử một pipeline có nhiều `Optional` lồng nhau, bắt lỗi và phát thông báo:

~~~java
// Dấu hiệu thiết kế cần xem lại:
// input.stream()
//     .map(this::parseMayFail)
//     .peek(this::log)
//     .filter(...)
//     .flatMap(...)
//     .collect(...)
~~~

Vấn đề không phải có nhiều toán tử, mà là **người đọc không biết nhánh nào biểu diễn lỗi, nhánh nào bỏ qua dữ liệu và khi nào tác dụng phụ xảy ra**.

Một hướng cải thiện:

- Nếu có thể, tách `parseMayFail` thành **hàm thuần trả kiểu kết quả** như `Result`.
- Đưa `log` hoặc ghi dữ liệu ra **biên điều phối rõ ràng**.
- Nếu logic có nhiều trạng thái trung gian hoặc nhiều loại lỗi cần tích lũy, dùng vòng lặp có tên biến và nhánh tường minh.
- Nếu sau khi tách logic, phần còn lại chỉ là `filter/map/toList`, giữ Stream ở đoạn đó.

Không cần «chọn một phong cách cho toàn bộ phương thức». Có thể dùng vòng lặp để xử lý phần điều khiển phức tạp, rồi Stream để tổng hợp trên kết quả đã được chuẩn hóa.

## 24. Trường hợp điển hình: ghép hai phong cách

Một luồng nhập liệu có hai giai đoạn:

1. **Đọc và xác thực từng dòng**, ghi nhận lỗi với số dòng.
2. **Tổng hợp các bản ghi hợp lệ** theo mã sản phẩm.

Giai đoạn 1 dùng vòng lặp (như `importPrices` ở mục 12); giai đoạn 2 có thể dùng Stream:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

static Map<String, Long> totalBySku(ImportReport report) {
    return report.accepted().stream()
        .collect(Collectors.groupingBy(
            ParsedPrice::sku,
            Collectors.summingLong(ParsedPrice::cents)
        ));
}
~~~

Vậy cùng một thiết kế có:

- **Vòng lặp** thể hiện kiểm soát luồng nhập, nhánh lỗi và vị trí.
- **Stream** thể hiện phép tổng hợp từ dữ liệu đã chuẩn hóa.
- **Record** thể hiện kết quả, danh sách được sao chép ở biên.

Không có mâu thuẫn với lập trình hàm. Chính **ranh giới rõ ràng giữa tính toán và hiệu ứng** mới tạo ra khả năng suy luận và tái sử dụng.

## 25. Một sơ đồ quyết định thực dụng

~~~mermaid
flowchart TD
    A["Cần xử lý tập/chuỗi dữ liệu"] --> B{"Ý định chính là biến đổi/tổng hợp?"}
    B -- "Có" --> C{"Callback có thể thuần, không can thiệp nguồn?"}
    C -- "Có" --> D["Cân nhắc Stream: filter/map/collect/reduce"]
    C -- "Không" --> E["Tách hiệu ứng ra biên hoặc dùng vòng lặp rõ"]
    B -- "Không" --> F{"Có máy trạng thái, nhiều nhánh hoặc vị trí?"}
    F -- "Có" --> G["Ưu tiên vòng lặp hoặc parser/state machine"]
    F -- "Không" --> H["So sánh hai phiên bản nhỏ"]
    D --> I{"Nguồn I/O / xử lý rất lớn?"}
    I -- "Có" --> J["Kiểm close, laziness, bộ nhớ và benchmark"]
    I -- "Không" --> K["Chọn phiên bản dễ đọc/test"]
    E --> K
    G --> K
    H --> K
    J --> K
~~~

Sơ đồ không định nghĩa một luật bất biến của Java; nó là **quy trình ra quyết định**. Bất cứ khi nào code Stream bắt đầu yêu cầu mutable state chia sẻ, biến đếm ngoài callback hoặc exception đặc biệt chỉ để nhảy khỏi `forEach`, đó là tín hiệu nên xem lại mức trừu tượng.

## 26. Các phản mẫu dễ gặp

| Phản mẫu | Vấn đề | Hướng thay thế |
|---|---|---|
| `stream().forEach(...)` chỉ để lặp một hành động đơn giản | Không có lợi ích biến đổi dữ liệu; khó dùng `break` | Vòng lặp trực tiếp |
| `peek` dùng để cập nhật nghiệp vụ | Callback có thể không được gọi như mong đợi | Tác vụ hiệu ứng tại biên có hợp đồng |
| `map` sửa danh sách ngoài rồi `count` | Tối ưu có thể bỏ qua mapper | Thu kết quả bằng `toList`/collector |
| Dùng chung `ArrayList` trong parallel `forEach` | Data race và mất dữ liệu | Collector hoặc vòng lặp tuần tự |
| `sorted().limit(k)` trên nguồn quá lớn dù chỉ cần top-k | Có thể materialize/sắp nhiều phần tử | Heap kích thước k nếu phù hợp |
| Dùng `List.get(i)` với `LinkedList` trong loop hoặc IntStream | Truy cập chỉ số tốn kém | Iterator tuần tự |
| Đổi mọi `IOException` thành `RuntimeException` chỉ để dùng `map` | Mất ý nghĩa hợp đồng checked exception | Loop hoặc kiểu Result/adapter có chủ đích |
| Trả Stream I/O sau khi `try` đã đóng | Phép tính lười dùng tài nguyên đã hết vòng đời | Tiêu thụ trong scope hoặc chuyển ownership |
| Giả định Stream luôn nhanh hơn vòng lặp | Hiệu năng phụ thuộc workload/JVM | Đo bằng JMH và profiling |
| Giả định vòng lặp luôn không thuần | Mutation cục bộ có thể không quan sát được | Đánh giá hợp đồng đầu vào/đầu ra |
| Pipeline khó đọc với nhiều lambda lồng sâu | Ý định nghiệp vụ bị che | Tách hàm có tên hoặc chọn loop |
| Dùng vòng lặp thủ công cho phép nhóm rất phổ biến | Boilerplate lấn át ý định | `groupingBy` hoặc collector có tên |

## 27. Kiểm thử hai implementation cho cùng hợp đồng

Nếu đang thay vòng lặp bằng Stream hoặc ngược lại, hãy dùng **kiểm thử đối chiếu** để đảm bảo không đổi kết quả:

~~~java
import java.util.List;

static void verifyEquivalent() {
    List<List<Integer>> cases = List.of(
        List.of(),
        List.of(-1, 0, 2),
        List.of(1, 2, 3, 4),
        List.of(9, 9, -9)
    );

    for (List<Integer> input : cases) {
        long loopResult = sumPositive(input);
        long streamResult = sumPositiveStream(input);
        assert loopResult == streamResult;
    }
}
~~~

Kiểm trên một số ví dụ không chứng minh hai hàm tương đương trên **mọi** đầu vào, nhưng giúp phát hiện lỗi refactor. Với bài toán giới hạn/đếm/phân nhóm cần thêm:

- Danh sách rỗng, một phần tử, trùng giá trị.
- Nhiều phần tử cùng khóa và thứ tự tie-break.
- Số âm, `0`, giá trị biên, tràn số nguyên.
- Input chứa `null` khi hợp đồng cho phép.
- Bất biến dữ liệu đầu vào và danh sách kết quả.
- Điều kiện short-circuit, không vô tình chạy thêm I/O.
- Resource được đóng khi thành công, ngoại lệ và dừng sớm.
- Với parallel stream, test đặc tính kết quả thay vì lịch gọi callback.

### Test cấu trúc giúp chọn cách diễn đạt

Một bài review mã hữu ích là hỏi người khác:

1. «Hàm này trả giá trị gì nếu không có phần tử phù hợp?»
2. «Trong tình huống lỗi, phần nào đã thực hiện tác dụng phụ?»
3. «Nếu nguồn có một triệu phần tử, có giữ toàn bộ trong bộ nhớ không?»
4. «Có thể dừng ngay khi đủ kết quả không?»
5. «Thêm một nhánh nghiệp vụ mới, code nào sẽ dễ bảo trì hơn?»

Nếu chỉ nhìn tên các phép toán mà trả lời được, Stream đang giúp. Nếu phải lần theo nhiều callback chứa state ẩn, có lẽ cần chia lại bài toán hoặc dùng vòng lặp.

## 28. Bài tập vận dụng

**Bài 1 — Chọn cú pháp.** Cần lấy danh sách email hợp lệ, chuẩn hóa chữ thường và sắp xếp. Bạn ưu tiên Stream hay loop? Nêu điều kiện để hàm xử lý có thể thuần.

**Bài 2 — Vòng lặp có thuần không?** Hàm dùng một biến `sum` và `for` để tính tổng số dương nhưng không thay đổi input hay trạng thái ngoài. Đây có thể là pure function không? Vì sao?

**Bài 3 — Lỗi forEach.** Một phương thức phải dừng hoàn toàn khi gặp giá trị `STOP`. Có nên dùng `stream().forEach(...)` rồi viết `return` trong lambda không? Nêu cách đúng.

**Bài 4 — Tìm phần tử đầu.** Viết hai cách lấy số chẵn đầu tiên trong một `List<Integer>`: một dùng vòng lặp, một dùng `filter(...).findFirst()`. Hai cách tương đương trong những điều kiện nào?

**Bài 5 — State machine.** Cần đếm các chuỗi nằm giữa dấu `[` và `]` đồng thời báo lỗi tại vị trí ngoặc sai. Vì sao vòng lặp theo chỉ số thường dễ hiểu hơn `stream().filter().map()`?

**Bài 6 — Nhiều kết quả.** Import các dòng `sku,price` thành hai tập: hợp lệ và lỗi kèm số dòng. Hãy nêu lợi ích của vòng lặp, và cách dùng `Result` nếu muốn tổ chức lại thành pipeline.

**Bài 7 — Peek và laziness.** Vì sao không được dùng `peek` để phát sự kiện bắt buộc trước `count()`? Nêu cách thiết kế thay thế.

**Bài 8 — Top-k.** Với \(n\) bản ghi và \(k\ll n\), hãy so sánh `sorted().limit(k)` với thuật toán dùng heap k phần tử. Bậc thời gian/bộ nhớ dự kiến khác nhau thế nào?

**Bài 9 — Checked exception.** Một bước `Files.readString(path)` có thể ném `IOException`. Vì sao `paths.stream().map(Files::readString)` không dùng trực tiếp với `Function` chuẩn? Khi nào vòng lặp là lựa chọn tốt?

**Bài 10 — Nguồn tài nguyên.** Vì sao trả `Stream<String>` được tạo từ `Files.lines` ở bên trong `try-with-resources` có thể sai? Nên thiết kế API thế nào?

**Bài 11 — Parallel.** `numbers.parallelStream().forEach(sharedList::add)` có an toàn không nếu `sharedList` là `ArrayList`? Hãy viết lại để thu được danh sách kết quả theo encounter order.

**Bài 12 — So sánh số học.** `Stream<Integer>`, `IntStream` và vòng lặp `int[]` có thể khác nhau về boxing và cấp phát. Có thể kết luận cách nào luôn nhanh nhất không? Nêu phương pháp kiểm chứng.

**Bài 13 — Refactor có chủ đích.** Viết một Stream tương đương vòng lặp lọc `Label.count() > 0` rồi chuẩn hóa tên `Label.name()`. Bạn phải kiểm tra những hợp đồng nào ngoài kết quả ví dụ?

**Bài 14 — Phối hợp hai phong cách.** Một workflow vừa parse CSV nhiều lỗi vừa cần nhóm các bản ghi hợp lệ theo `sku`. Hãy chia trách nhiệm giữa vòng lặp, record và Stream.

**Bài 15 — Kiểm thử tính đúng.** Hãy thiết kế ít nhất năm trường hợp kiểm thử khi đổi một vòng lặp thành Stream có `distinct()`, `sorted()` và `limit(3)`.

### Gợi ý đáp án

1. Thường ưu tiên Stream khi đó là pipeline **lọc → chuẩn hóa → sắp xếp → thu danh sách**. Hàm thuần nếu dữ liệu và quy tắc không thay đổi, không I/O hay ghi state ngoài; kiểm quy tắc email/locale rõ.
2. **Có thể.** Mutation của `sum` chỉ là trạng thái cục bộ không quan sát từ ngoài; với đầu vào ổn định và cùng miền dữ liệu, kết quả xác định.
3. **Không nên.** `return` trong lambda chỉ rời lần gọi lambda. Dùng vòng lặp `break`/`return`, hoặc dùng Stream với `takeWhile`/`findFirst` nếu diễn đạt chính xác ý định.
4. Loop duyệt rồi `return Optional.of(n)`, không có thì `Optional.empty()`; Stream `filter(n -> n % 2 == 0).findFirst()`. Tương đương với nguồn có thứ tự, phần tử hợp lệ và predicate thuần.
5. Thuật toán cần nhớ trạng thái vào/ra, vị trí hiện tại và xử lý ngoặc không hợp lệ. Vòng lặp thể hiện chuyển trạng thái và ngoại lệ trực tiếp, thay vì giấu mutable state vào callback.
6. Vòng lặp quản lý `lineNumber`, nhiều `continue` và hai danh sách local rõ. Có thể parse mỗi dòng thành `Result<ParsedPrice, RowError>` rồi dùng collector phân loại, miễn tránh state mutable chia sẻ.
7. `peek` là intermediate và có thể không chạy khi terminal được tối ưu. Đặt tác vụ hiệu ứng tại biên riêng với số lượt gọi rõ; dùng pipeline thu dữ liệu rồi thực hiện nghiệp vụ một cách có kiểm soát.
8. `sorted().limit(k)` thường sắp dữ liệu tổng thể \(O(n\log n)\), giữ nhiều phần tử. Heap kích thước `k` có thể đạt \(O(n\log k + k\log k)\), bộ nhớ `O(k)`.
9. `Function.apply` không khai báo checked `IOException`. Vòng lặp với `throws IOException` giúp thấy rõ lỗi; hoặc viết adapter kiểu Result nếu cần thống nhất pipeline.
10. Pipeline lười chưa tiêu thụ nhưng file đã đóng khi thoát `try`. Tiêu thụ trong scope, trả dữ liệu đã materialize hoặc chuyển ownership nguồn còn mở cùng trách nhiệm `close`.
11. **Không an toàn** do race condition. Dùng `numbers.parallelStream().map(f).toList()` với mapper thuần; trên nguồn List có encounter order, kết quả `toList` giữ thứ tự ấy.
12. Không. Cần benchmark gần workload thực (JMH), xem JIT, boxing, allocations, GC, kích thước dữ liệu và kiểu nguồn.
13. `labels.stream().filter(l -> l.count() > 0).map(l -> l.name().trim().toUpperCase()).toList()`. Kiểm thứ tự, null, locale, kiểu danh sách đầu ra, ngoại lệ, tác dụng phụ và dữ liệu mutable.
14. Vòng lặp xử lý kiểm tra/đường lỗi có số dòng; record chứa snapshot `accepted/errors`; Stream thu nhóm `accepted.stream().collect(groupingBy(...))`.
15. Ví dụ: nguồn rỗng; nhiều trùng lặp; ít hơn 3 giá trị duy nhất; dữ liệu chưa sắp với giá trị biên âm/dương; nhiều giá trị bằng nhau; trường hợp `limit(3)` đặt trước/sau `sorted` để xác nhận ý nghĩa. Bảo đảm test đúng thứ tự và không sửa input.

## 29. Checklist chọn Stream hay vòng lặp

1. **Ý định cốt lõi:** Đây là phép biến đổi/tổng hợp hay thuật toán điều khiển nhiều bước?
2. **Đầu vào:** Collection có encounter order, source I/O, generator vô hạn, iterator một lượt hay cấu trúc cần truy cập chỉ số?
3. **Tính thuần:** Callback có stateless và non-interfering không; có hiệu ứng nằm ngoài kết quả pipeline không?
4. **Đường thoát:** Cần `break`, `continue`, nhiều `return`, short-circuit hay kiểu lỗi phân biệt?
5. **Trạng thái:** Có state machine, previous/current, nhiều bộ tích lũy hay chỉ đơn thuần `filter/map/reduce`?
6. **Ngoại lệ:** Có checked exception cần giữ nguyên hoặc gắn ngữ cảnh từng phần tử không?
7. **Vòng đời tài nguyên:** Ai mở/đóng; có nguy cơ trả stream lười sau khi nguồn đóng không?
8. **Độ rõ:** Một người khác có đọc được mục đích trong 30 giây mà không cần lần theo callback ẩn state không?
9. **Thứ tự:** Encounter order, comparator, tie-break và thứ tự hành động có quan trọng không?
10. **Bộ nhớ:** Có `sorted`/`distinct`/`toList` làm tăng lượng dữ liệu lưu so với xử lý từng dòng không?
11. **Hiệu năng:** Có bằng chứng đây là hot path; đã dùng primitive stream khi phù hợp và benchmark công bằng chưa?
12. **Đồng thời:** Có mutable state dùng chung trong parallel stream hoặc source bị mutate lúc duyệt không?
13. **Đầu ra:** Cần mutable collection, snapshot unmodifiable, Map có merge policy hay hai loại kết quả?
14. **Kiểm thử:** Đã đối chiếu giá trị, thứ tự, lỗi, null, source rỗng, dừng sớm và side effect chưa?
15. **Bảo trì:** Nếu thêm một yêu cầu nghiệp vụ mới, thiết kế nào có khả năng mở rộng mà ít rủi ro nhất?

**Kết luận:** Chọn **Stream** khi vấn đề chủ yếu là **một pipeline biến đổi và tổng hợp dữ liệu**, các callback có thể được hiểu như những hàm độc lập và terminal operation biểu đạt rõ kết quả cần lấy. Chọn **vòng lặp** khi việc **điều khiển trạng thái, xử lý lỗi theo bước, phụ thuộc vị trí, vòng đời tài nguyên hoặc nhiều đường thoát** là phần quan trọng của thuật toán. Hai phong cách có thể phối hợp trong cùng hệ thống: **vòng lặp với mutation cục bộ được bao kín vẫn có thể là một phần của hàm thuần**, còn Stream chứa side effect ẩn chưa chắc là thiết kế functional tốt. Tiêu chuẩn cuối cùng là **tính đúng đắn, ranh giới hiệu ứng rõ ràng, khả năng suy luận, độ dễ đọc và bằng chứng hiệu năng thực tế**.
