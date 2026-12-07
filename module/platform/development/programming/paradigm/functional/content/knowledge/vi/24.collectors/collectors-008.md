# `mapping`, `flatMapping`, `filtering` và `collectingAndThen`

Một báo cáo nhân sự cần nhóm nhân viên theo **phòng ban**, giữ các phòng ban có nhân viên dù không ai đang hoạt động, rồi lấy **danh sách kỹ năng không trùng**, sắp xếp và xuất kết quả không cho phép sửa. Trong Java Stream API, đây không chỉ là bài toán `map` hoặc `filter`: ta cần **biến đổi dữ liệu khi đang thu gom**, nghĩa là một collector có thể bao một collector khác.

~~~java
Map<String, List<String>> skillsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.flatMapping(
                e -> e.skills().stream(),
                Collectors.mapping(
                    String::strip,
                    Collectors.collectingAndThen(
                        Collectors.toCollection(TreeSet::new),
                        List::copyOf
                    )
                )
            )
        )
    ));
~~~

Đây là **ví dụ định hướng**: nó giả định `Employee` có các accessor `department`, `active`, `skills`, kỹ năng không null và đã có imports thích hợp. Một chương trình **đầy đủ và kiểm soát chuẩn hóa, khóa rỗng, tính bất biến của map** sẽ xuất hiện ở phần case study.

Hãy đọc pipeline theo các **tầng**:

~~~text
Employee
   |
   +-- groupingBy(Employee::department) ---> một nhóm/phòng ban
          |
          +-- filtering(Employee::active) -> chỉ nhân viên hoạt động
                 |
                 +-- flatMapping(skills.stream)
                        -> 0/nhiều String kỹ năng cho mỗi nhân viên
                       |
                       +-- mapping(String::strip)
                              -> làm sạch từng String
                             |
                             +-- toCollection(TreeSet::new)
                                    -> thu kỹ năng duy nhất, có thứ tự
                                   |
                                   +-- collectingAndThen(..., List::copyOf)
                                          -> kết quả List không cho sửa
~~~

Sơ đồ nhấn mạnh một tính chất đặc biệt: **`groupingBy` xác định khóa trước khi downstream `filtering` bỏ phần tử**. Vì thế, một phòng ban có nhân viên nhưng tất cả đều không đạt điều kiện vẫn có thể xuất hiện với **list rỗng**. Nếu dùng `Stream.filter` **trước** `groupingBy`, phòng ban ấy sẽ không xuất hiện.

Bài thuộc chương **Collector** trong module **FUNCTIONAL_PROGRAMMING**. Chủ đề kết nối các khái niệm hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, phép gom dữ liệu, sự khác nhau giữa phép tính thuần và tác dụng phụ, cùng đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm.

Sau bài học, bạn có thể:

- Giải thích `mapping`, `flatMapping`, `filtering`, `collectingAndThen` dưới dạng **collector adapter/downstream collector**.
- Viết đúng các tổ hợp `groupingBy`, `partitioningBy`, `toMap` khi phù hợp, `toSet`, `toList` và các collector khác.
- Phân biệt **biến đổi/lọc trước grouping** với **biến đổi/lọc bên trong từng nhóm**, đặc biệt khi kết quả rỗng có ý nghĩa.
- Phân biệt **một phần tử → một giá trị** (`mapping`) và **một phần tử → luồng 0..n giá trị** (`flatMapping`).
- Dùng `collectingAndThen` hoàn thiện kết quả, bảo đảm không có quyền sửa cấu trúc khi cần, và hiểu giới hạn của **bất biến nông**.
- Phân tích đặc tính collector, khả năng xử lý song song, tính đúng đắn, tài nguyên, thứ tự và chi phí.
- Thiết kế các phép kiểm thử thể hiện rõ **ngữ nghĩa nhóm rỗng**, tính độc lập của đầu vào và kết quả hoàn thiện.

Các ví dụ dùng Java 17; `mapping` và `collectingAndThen` có từ Java 8, còn `flatMapping` và `filtering` được giới thiệu từ Java 9.

## 1. Nền tảng: collector lồng nhau và phép biến đổi tại thời điểm thu gom

Trong Java, một Stream pipeline thường được viết:

~~~text
Source -> map/filter/flatMap (intermediate) -> collect (terminal)
~~~

Ví dụ:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("Lan", "An", "Bình");

List<Integer> lengths = names.stream()
    .map(String::length)
    .collect(Collectors.toList());

System.out.println(lengths); // [3, 2, 4] (độ dài UTF-16 của String)
~~~

Ở đây `map` là **stream intermediate operation**. Còn với **`Collectors.mapping`**:

~~~java
List<Integer> sameLengths = names.stream()
    .collect(Collectors.mapping(
        String::length,
        Collectors.toList()
    ));

System.out.println(sameLengths); // [3, 2, 4]
~~~

Hai kết quả giống nhau trong trường hợp đơn giản này. Nhưng `Collectors.mapping` đặc biệt hữu ích khi **đã có một phép gom ở tầng trên** như `groupingBy` và muốn chuyển đổi **bên trong mỗi nhóm**:

~~~java
record Person(String name, String team) {}

List<Person> people = List.of(
    new Person("Lan", "A"),
    new Person("An", "A"),
    new Person("Bình", "B")
);

java.util.Map<String, List<Integer>> lengthsByTeam =
    people.stream().collect(Collectors.groupingBy(
        Person::team,
        Collectors.mapping(
            p -> p.name().length(),
            Collectors.toList()
        )
    ));

System.out.println(lengthsByTeam.get("A")); // [3, 2]
~~~

`groupingBy` vẫn nhìn thấy **toàn bộ Person** để xác định `team`, nhưng **collector bên trong nhóm** nhận các độ dài đã biến đổi.

### 1.1. Collector như một giá trị biểu diễn cách thu gom

`Collector<T, A, R>` có ba tham số kiểu:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `T` | Kiểu phần tử mà collector nhận |
| `A` | Kiểu container tích lũy trung gian |
| `R` | Kiểu kết quả sau khi hoàn thiện |

Một collector có các thành phần khái niệm:

~~~text
supplier      () -> A
accumulator   (A, T) -> void
combiner      (A, A) -> A
finisher      A -> R
characteristics: đặc tính của cách thu gom
~~~

Nhờ vậy, Java có thể cấp container trung gian, gom từng nhánh của parallel stream và kết hợp chúng theo hợp đồng. **Downstream adapter** nhận một collector đã có và tạo **collector mới**, thay đổi kiểu phần tử mà nó nhận hoặc kiểu kết quả cuối.

### 1.2. Bốn adapter làm gì?

| Adapter | Tác động chính | Nhìn theo kiểu |
| --- | --- | --- |
| `mapping` | Chuyển mỗi `T` thành một `U` trước khi gom | `T → U → downstream(U)` |
| `flatMapping` | Mỗi `T` thành một `Stream<U>` và gom từng `U` | `T → Stream<U> → downstream(U)` |
| `filtering` | Chỉ chuyển những `T` đạt predicate cho downstream | `T → 0 hoặc 1 T` |
| `collectingAndThen` | Chạy một finisher sau collector bên trong | `Collector<T,A,R> → Collector<T,A,RR>` |

Không phải mọi adapter đều thay đổi kiểu phần tử: `filtering` giữ nguyên `T`, còn `collectingAndThen` thường giữ nguyên `T` nhưng thay **kiểu kết quả**.

## 2. Chữ ký generic: đọc kiểu để tránh ghép sai tầng

Những chữ ký rút gọn dưới đây biểu diễn ý nghĩa của các overload trong `java.util.stream.Collectors`:

~~~java
// T -> U rồi collector của U
static <T, U, A, R> Collector<T, ?, R> mapping(
    Function<? super T, ? extends U> mapper,
    Collector<? super U, A, R> downstream
);

// T -> Stream<U>, rồi gom từng U
static <T, U, A, R> Collector<T, ?, R> flatMapping(
    Function<? super T, ? extends Stream<? extends U>> mapper,
    Collector<? super U, A, R> downstream
);

// T -> T hoặc bỏ qua, downstream vẫn nhận T
static <T, A, R> Collector<T, ?, R> filtering(
    Predicate<? super T> predicate,
    Collector<? super T, A, R> downstream
);

// Tích lũy được R, rồi chuyển thành RR
static <T, A, R, RR> Collector<T, A, RR> collectingAndThen(
    Collector<T, A, R> downstream,
    Function<R, RR> finisher
);
~~~

Các chữ ký trình bày này dùng các kiểu `Collector`, `Function`, `Predicate`, `Stream` đã import tương ứng; riêng wildcard và inference có thể được công bố chi tiết hơn trong Java API. Mục tiêu là **hiểu đường đi của kiểu**, không phải copy những khai báo static vào code ứng dụng.

### 2.1. `mapping` chuyển đầu vào, `collectingAndThen` chuyển đầu ra

~~~text
mapping:
    T --mapper--> U --downstream--> R

collectingAndThen:
    T -----------downstream-------> R --finisher--> RR
~~~

Hai thao tác không hoán đổi tự do. `mapping` tác động **mỗi phần tử**, còn `collectingAndThen` tác động **một lần lên kết quả đã gom**, chẳng hạn đổi `List` sang `List.copyOf(...)` hoặc tạo một báo cáo.

### 2.2. Nhận diện lỗi kiểu thường gặp

~~~java
// Không hợp lý: downstream muốn String nhưng mapper trả Integer.
// Collectors.mapping(String::length, Collectors.joining(","))
~~~

`Collectors.joining()` nhận `CharSequence` để nối thành chuỗi, trong khi `String::length` trả `int` (boxed thành `Integer`). Nếu muốn nối độ dài thành chuỗi:

~~~java
String joinedLengths = names.stream()
    .collect(Collectors.mapping(
        name -> Integer.toString(name.length()),
        Collectors.joining(",")
    ));

System.out.println(joinedLengths); // 3,2,4
~~~

Thiết kế API dạng `Collector` giúp trình biên dịch kiểm tra tương thích kiểu của các tầng. Hãy để lỗi kiểu bộc lộ đúng nơi, thay vì ép `Object`/raw type làm mất khả năng kiểm tra.

## 3. `mapping`: đổi từng phần tử trước khi gửi xuống collector

Một bài toán tự nhiên là: gom nhân viên theo phòng ban, nhưng mỗi nhóm chỉ cần **mã nhân viên**, không phải toàn bộ object.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String id, String department, boolean active) {}

List<Employee> employees = List.of(
    new Employee("E1", "Tech", true),
    new Employee("E2", "Sales", true),
    new Employee("E3", "Tech", false)
);

Map<String, List<String>> idsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.toList()
        )
    ));

System.out.println(idsByDepartment.get("Tech")); // [E1, E3]
~~~

`Employee::department` hoạt động ở **tầng phân nhóm** và vẫn nhận `Employee`. `Employee::id` hoạt động ở **tầng downstream**, chuyển mỗi `Employee` thành `String`.

### 3.1. `mapping` có thể đưa vào một Set

~~~java
Map<String, java.util.Set<String>> uniqueIds = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toSet())
    ));
~~~

`toSet` dùng equality/hash của `String` để loại trùng. API `toSet` **không hứa thứ tự duyệt** hoặc implementation cụ thể của Set.

### 3.2. `mapping` không tự xử lý null

~~~java
// Nếu Employee::id trả null, mapper vẫn chuyển null cho downstream.
// Nhiều collector downstream không chấp nhận null.
~~~

Lỗi thường không nằm ở cú pháp `mapping` mà ở **hợp đồng của collector nhận kết quả**:

- `Collectors.toList()` không hứa một cách xử lý null như validation nghiệp vụ.
- `Collectors.toUnmodifiableList()` từ chối null.
- `Collectors.joining()` không tự mang ngữ nghĩa "bỏ giá trị thiếu" của nghiệp vụ.
- Với dữ liệu đầu vào có thể thiếu ID, hãy xác định **lọc**, **báo lỗi**, **gán nhãn** hay **biểu diễn bằng kiểu tùy chọn** trước khi gom.

### 3.3. `mapping` là hàm bậc cao

Thay vì tự duyệt `List` rồi sửa Map:

~~~java
Map<String, List<String>> result = new HashMap<>();
for (Employee e : employees) {
    result.computeIfAbsent(e.department(), key -> new ArrayList<>())
        .add(e.id());
}
~~~

Ta tách riêng ba ý tưởng:

~~~text
classifier: Employee -> String
mapper:     Employee -> String
collector:  String -> List<String>
~~~

Điều này giảm mã điều khiển vòng lặp và làm rõ ý nghĩa. **Không phải biến chương trình thành thuần bằng phép màu**: nếu `Employee::id` hay classifier đọc trạng thái thay đổi, pipeline vẫn có phụ thuộc ẩn.

## 4. `mapping` khác `Stream.map` trước khi `groupingBy` ở đâu?

Khi `map` chạy **trước grouping**, nó thay đổi kiểu phần tử mà classifier nhìn thấy.

~~~java
// Đã map thành String id, nên không còn department trong stream.
// employees.stream().map(Employee::id)
//     .collect(Collectors.groupingBy(Employee::department)); // Không hợp kiểu.
~~~

Có thể tạo một DTO trung gian chứa cả ID và department, nhưng đây là việc cần làm thêm:

~~~java
record IdInDepartment(String department, String id) {}

Map<String, List<String>> sameResult = employees.stream()
    .map(e -> new IdInDepartment(e.department(), e.id()))
    .collect(Collectors.groupingBy(
        IdInDepartment::department,
        Collectors.mapping(IdInDepartment::id, Collectors.toList())
    ));
~~~

Nếu dữ liệu nhóm và dữ liệu cần lưu có thể rút từ **cùng object gốc**, downstream `mapping` thường trực tiếp hơn.

### 4.1. Khi nào map trước grouping lại đúng?

Khi **toàn pipeline** thực sự muốn hoạt động với kiểu mới, hoặc việc chuẩn hóa trước nhóm làm **thay đổi khóa nhóm theo yêu cầu**:

~~~java
record RawItem(String department, String id) {}

List<RawItem> raw = List.of(
    new RawItem(" tech ", "E1"),
    new RawItem("Tech", "E2")
);

record CanonicalItem(String department, String id) {}

Map<String, List<String>> canonical = raw.stream()
    .map(x -> new CanonicalItem(
        x.department().strip().toLowerCase(java.util.Locale.ROOT),
        x.id()
    ))
    .collect(Collectors.groupingBy(
        CanonicalItem::department,
        Collectors.mapping(CanonicalItem::id, Collectors.toList())
    ));

System.out.println(canonical.get("tech")); // [E1, E2]
~~~

Chuẩn hóa **khóa** trước classifier là hợp lý nếu định nghĩa nghiệp vụ muốn `" tech "` và `"Tech"` cùng nhóm. Không nên chỉ map **giá trị downstream** rồi nghĩ khóa của `groupingBy` đã được chuẩn hóa.

## 5. `flatMapping`: một phần tử có thể tạo 0, 1 hoặc nhiều phần tử downstream

Khác `mapping`, hàm của `flatMapping` trả một **`Stream<U>`**. Downstream nhận **từng phần tử trong luồng con**, không nhận nguyên đối tượng `Stream`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Contributor(String team, String name, List<String> skills) {}

List<Contributor> contributors = List.of(
    new Contributor("Tech", "An", List.of("Java", "SQL")),
    new Contributor("Tech", "Lan", List.of("Java", "FP")),
    new Contributor("Sales", "Bình", List.of("CRM"))
);

Map<String, Set<String>> skillsByTeam = contributors.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.flatMapping(
            contributor -> contributor.skills().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(skillsByTeam.get("Tech")); // Tập {Java, SQL, FP}
~~~

Mỗi `Contributor` phát ra **0..n kỹ năng**. `toSet` gom chúng, nên `"Java"` trùng được loại. Vì Set không hứa iteration order, chú thích nêu **tập phần tử** chứ không tuyên bố thứ tự in ra.

### 5.1. `mapping` trên một List tạo kết quả khác

~~~java
Map<String, List<List<String>>> nested = contributors.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.mapping(
            Contributor::skills,
            Collectors.toList()
        )
    ));
~~~

Với Tech, `nested` có **hai list con**:

~~~text
[
  [Java, SQL],
  [Java, FP]
]
~~~

Trong khi `flatMapping(..., toList())` sẽ có **một list phẳng**:

~~~text
[Java, SQL, Java, FP]
~~~

Muốn loại kỹ năng trùng, phải dùng `toSet`, `toCollection(TreeSet::new)` hoặc một bước `distinct` có hợp đồng phù hợp.

### 5.2. Mỗi mapped Stream được tiêu thụ và đóng

`Collectors.flatMapping` tiêu thụ các phần tử của stream được tạo bởi mapper rồi **đóng stream đó sau khi dùng** theo hợp đồng API. Đây là khác biệt cần nhớ khi nguồn con chứa tài nguyên:

~~~java
// Dạng khái niệm: mỗi Contributor cung cấp một Stream<String>.
Collectors.flatMapping(
    contributor -> contributor.skills().stream(),
    Collectors.toList()
);
~~~

Với các `List.stream()` thông thường, việc đóng thường không có tài nguyên đặc biệt. Với stream bọc tệp/socket, **cơ chế quản lý tài nguyên, exception và vòng đời** phải được thiết kế rõ; không nên chỉ dựa vào vài dòng pipeline để suy ra mọi thao tác I/O an toàn hoặc được rollback.

Nếu mapper trả **`null` thay vì Stream**, `flatMapping` của Java xử lý như stream rỗng theo hợp đồng. Tuy nhiên, vẫn nên ưu tiên một hàm kiểu tường minh trả `Stream.empty()` khi không có phần tử, thay vì dùng null làm tín hiệu ngầm.

### 5.3. `flatMapping` không phải `flatMap` của Optional/Monad

Tư duy “một giá trị biến thành ngữ cảnh chứa các giá trị khác rồi được làm phẳng” có nét tương đồng với `flatMap`, `bind` ở FP. Nhưng cần phân biệt:

- `Stream.flatMap` là **intermediate operation** trên Stream.
- `Collectors.flatMapping` là **collector adapter** cho quá trình thu gom.
- `Optional.flatMap` nối các phép tính trong ngữ cảnh **0 hoặc 1 giá trị**, không có cùng API hay mọi tính chất với Stream.

Đừng kết luận rằng một collector bất kỳ là Monad chỉ vì tên phương thức có chữ `flatMapping`; tính đúng đắn phải dựa trên **hợp đồng Collector** và **dạng dữ liệu thực tế**.

## 6. `flatMapping` khác `Stream.flatMap` trước grouping như thế nào?

Ví dụ:

~~~java
// Flatten trước grouping: Stream giờ chỉ có các String skill,
// nên không còn department/team để phân nhóm theo nhân viên.
// contributors.stream()
//     .flatMap(c -> c.skills().stream())
//     .collect(Collectors.groupingBy(Contributor::team)); // Sai kiểu.
~~~

Nếu muốn flatten trước, cần mang theo thông tin nhóm:

~~~java
record SkillInTeam(String team, String skill) {}

Map<String, Set<String>> byFlatteningFirst = contributors.stream()
    .flatMap(c -> c.skills().stream()
        .map(skill -> new SkillInTeam(c.team(), skill)))
    .collect(Collectors.groupingBy(
        SkillInTeam::team,
        Collectors.mapping(SkillInTeam::skill, Collectors.toSet())
    ));
~~~

Kết quả của **những nhóm có ít nhất một kỹ năng** có thể giống với downstream `flatMapping`, nhưng trường hợp **list kỹ năng rỗng** thì khác.

### 6.1. Nhóm có 0 phần tử con: khác biệt quan trọng

~~~java
List<Contributor> sample = List.of(
    new Contributor("Tech", "An", List.of("Java")),
    new Contributor("Ops", "Mai", List.of())
);

Map<String, List<String>> afterGrouping = sample.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.flatMapping(
            c -> c.skills().stream(),
            Collectors.toList()
        )
    ));
// {Tech=[Java], Ops=[]} (thứ tự khóa Map không cam kết).
~~~

`"Ops"` có Contributor, nên `groupingBy` tạo nhóm, rồi `flatMapping` phát ra **0 kỹ năng**. Nhóm vẫn tồn tại với list rỗng.

~~~java
Map<String, List<String>> beforeGrouping = sample.stream()
    .flatMap(c -> c.skills().stream()
        .map(skill -> new SkillInTeam(c.team(), skill)))
    .collect(Collectors.groupingBy(
        SkillInTeam::team,
        Collectors.mapping(SkillInTeam::skill, Collectors.toList())
    ));
// Chỉ có Tech=[Java], không có khóa Ops.
~~~

Đây là sự khác biệt **ngữ nghĩa**, không chỉ về cú pháp hay hiệu năng. Nếu báo cáo cần hiển thị mọi nhóm đã xuất hiện ở nguồn, ngay cả khi nhóm không có phần tử con phù hợp, downstream `flatMapping` là lựa chọn phù hợp.

## 7. `filtering`: lọc khi đã đi vào một downstream collector

`Collectors.filtering(predicate, downstream)` chỉ gửi các phần tử đạt điều kiện đến downstream.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String name, String department, boolean active) {}

List<Employee> employees = List.of(
    new Employee("Lan", "Tech", true),
    new Employee("An", "Tech", false),
    new Employee("Mai", "Ops", false)
);

Map<String, List<Employee>> activeByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.toList()
        )
    ));

System.out.println(activeByDepartment.get("Tech").size()); // 1
System.out.println(activeByDepartment.get("Ops").size());  // 0
~~~

Trong ví dụ, **`"Ops"` vẫn là key** vì có nhân viên ở phòng Ops. Chỉ là không nhân viên Ops nào đi qua `filtering` để được tích lũy vào list.

### 7.1. Ngữ nghĩa khác `Stream.filter` trước grouping

~~~java
Map<String, List<Employee>> onlyActiveDepartments = employees.stream()
    .filter(Employee::active)
    .collect(Collectors.groupingBy(Employee::department));

System.out.println(onlyActiveDepartments.containsKey("Ops")); // false
~~~

`Stream.filter` **bỏ phần tử trước khi classifier chạy**, nên phòng ban Ops không còn cơ hội tạo key.

| Yêu cầu | Cách phù hợp |
| --- | --- |
| Chỉ hiển thị phòng ban **có ít nhất một người đang hoạt động** | `Stream.filter` trước `groupingBy` |
| Hiển thị **mọi phòng ban xuất hiện trong nguồn**, kể cả số người hoạt động bằng 0 | `groupingBy(..., filtering(..., downstream))` |
| Giữ mọi phòng ban trong **danh mục chính thức**, kể cả phòng ban không có nhân viên nào trong nguồn | Cần danh mục phòng ban riêng rồi ghép số liệu; chỉ `groupingBy` không thể tự sinh khóa chưa bao giờ thấy |

Phân biệt hàng cuối: `groupingBy` chỉ tạo key khi **ít nhất một phần tử từ nguồn** được classifier chuyển thành key. Nếu nguồn không chứa nhân viên phòng `"Finance"`, downstream `filtering` không thể tự bịa thêm khóa `"Finance"`.

### 7.2. Với `partitioningBy`, hai nhóm boolean vẫn tồn tại

~~~java
Map<Boolean, List<Employee>> partition = employees.stream()
    .collect(Collectors.partitioningBy(
        Employee::active,
        Collectors.filtering(
            e -> e.name().length() > 2,
            Collectors.toList()
        )
    ));
~~~

`partitioningBy` trả cả hai khóa `true` và `false` theo hợp đồng. Downstream `filtering` có thể làm list ở một nhánh rỗng. Đây là trường hợp khác với `groupingBy` tự tạo khóa dựa trên dữ liệu đã xuất hiện.

## 8. Đặt `filtering` trước hay sau `mapping`?

Thứ tự tầng quyết định **kiểu mà predicate nhận**:

~~~text
filtering(Employee::active,
    mapping(Employee::name, toList()))

Employee -> predicate trên Employee -> tên String -> List<String>
~~~

~~~text
mapping(Employee::name,
    filtering(name -> name.length() > 2, toList()))

Employee -> tên String -> predicate trên String -> List<String>
~~~

Cả hai đều hợp lệ nếu kiểu khớp nhưng kiểm tra **những điều kiện khác nhau**.

Ví dụ:

~~~java
Map<String, List<String>> namesOfActive = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.mapping(Employee::name, Collectors.toList())
        )
    ));
~~~

Nếu muốn lọc theo **độ dài tên** sau khi trích tên:

~~~java
Map<String, List<String>> namesLongerThanTwo = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::name,
            Collectors.filtering(
                name -> name.length() > 2,
                Collectors.toList()
            )
        )
    ));
~~~

Trong ví dụ, `"An"` không thỏa điều kiện độ dài. Việc **đưa predicate xuống sau mapper** có thể tránh phải viết `e -> e.name().length() > 2`, nhưng không nên tạo quá nhiều tầng chỉ để rút bớt một dòng.

### 8.1. Lọc trước để tiết kiệm chi phí, nhưng coi chừng thay đổi tập khóa

Nếu thao tác lấy dữ liệu con rất đắt, một `Stream.filter` trước `groupingBy` có thể giảm công việc. Nhưng nếu yêu cầu **giữ nhóm có tổng 0**, phép tối ưu đó thay đổi **cấu trúc kết quả**.

Sự đúng đắn có ưu tiên cao hơn một cải tiến hiệu năng chưa được đo. Hãy định nghĩa **các trường hợp nhóm rỗng** như một phần của hợp đồng API và viết kiểm thử cho chúng.

## 9. `collectingAndThen`: hoàn thiện kết quả sau khi collector chạy xong

`Collectors.collectingAndThen(downstream, finisher)` tạo collector mới: cho downstream thu gom trước, sau đó gọi một **hàm hoàn thiện** trên kết quả của downstream.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> immutableNames = List.of("An", "Lan").stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

System.out.println(immutableNames); // [An, Lan]
// immutableNames.add("Bình");       // UnsupportedOperationException
~~~

Khác với `mapping`, `List::copyOf` ở đây **không chạy cho từng String** mà nhận **toàn bộ List kết quả** một lần khi collector hoàn thiện.

### 9.1. Hoàn thiện thành DTO miền

~~~java
record PriceStats(long count, long totalCents) {}

record Sale(long cents) {}

record Box(long count, long sum) {}

PriceStats stats = List.of(
    new Sale(100),
    new Sale(200),
    new Sale(300)
).stream().collect(Collectors.collectingAndThen(
    Collectors.reducing(
        new Box(0, 0),
        sale -> new Box(1, sale.cents()),
        (a, b) -> new Box(
            Math.addExact(a.count(), b.count()),
            Math.addExact(a.sum(), b.sum())
        )
    ),
    box -> new PriceStats(box.count(), box.sum())
));

System.out.println(stats); // PriceStats[count=3, totalCents=600]
~~~

Phần `reducing` trên dùng **giá trị `Box` bất biến** và phép hợp nhất trả `Box` mới; không có mutable identity chia sẻ. Với dữ liệu thực tế, cần validate tổng tiền, giới hạn `long`, cùng chính sách lỗi và tiền tệ.

`collectingAndThen` chỉ **đổi hình dạng đầu ra**, không sửa lại những luật số học hay điều kiện của collector bên trong.

### 9.2. Không được khai `IDENTITY_FINISH` khi có finisher thực

Các collector có `Collector.Characteristics.IDENTITY_FINISH` cho phép framework coi kết quả tích lũy trung gian là kết quả cuối mà không thực hiện chuyển đổi có ý nghĩa.

Vì `collectingAndThen` **bổ sung finisher**, collector trả ra **không có** characteristic `IDENTITY_FINISH` ngay cả khi downstream ban đầu có. Nó không phải chỉ là nhãn hiệu năng: nếu bỏ qua `List::copyOf`, đầu ra có thể mutable, trái yêu cầu.

### 9.3. Không phải mọi finisher đều thuần

~~~java
// Không nên đưa I/O nghiệp vụ quan trọng vào finisher:
// Collectors.collectingAndThen(Collectors.toList(), result -> {
//     database.save(result);
//     return result;
// });
~~~

Finisher có thể ném exception; một bước thu gom **không tự rollback** dữ liệu đã ghi vào hệ ngoài. Hãy thu dữ liệu trước, sau đó ứng dụng quyết định commit ở một **ranh giới có xử lý lỗi/giao dịch**.

## 10. `collectingAndThen` có tạo bất biến sâu không?

Không. `List.copyOf`, `Set.copyOf`, `Map.copyOf` tạo collection **không cho sửa cấu trúc**, nhưng object phần tử còn có thể mutable nếu không được bảo vệ riêng.

~~~java
import java.util.List;
import java.util.stream.Collectors;

final class MutableScore {
    int value;
    MutableScore(int value) { this.value = value; }
}

MutableScore score = new MutableScore(10);
List<MutableScore> results = List.of(score).stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

// results.add(new MutableScore(20)); // UnsupportedOperationException
score.value = 99;
System.out.println(results.get(0).value); // 99
~~~

**Bất biến nông** bảo vệ cấu trúc collection, nhưng không ngăn thay đổi qua tham chiếu tới object con.

### 10.1. `List.copyOf` và dữ liệu null

~~~java
List<String> nullable = java.util.Arrays.asList("A", null, "B");

// List.copyOf từ chối null:
// nullable.stream().collect(Collectors.collectingAndThen(
//     Collectors.toList(), List::copyOf));
~~~

Nếu đầu vào có null, phải xác định **bỏ null**, **chuyển sang kiểu optional**, hay **báo lỗi validation**. Không được mặc định một finisher tạo immutable list sẽ âm thầm xóa phần tử null.

### 10.2. `Collections.unmodifiableList` chỉ tạo một view

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(backing);

backing.add("B");
System.out.println(view); // [A, B]
~~~

Nếu `backing` còn bị giữ và sửa, view thay đổi theo. Muốn snapshot độc lập:

~~~java
List<String> snapshot = List.copyOf(backing);
~~~

`List.copyOf` có thể tối ưu bằng cách trả lại một instance đã đủ điều kiện; điều quan trọng là **hợp đồng không cho sửa và cô lập khỏi một backing list mutable**, không phải nó bắt buộc phải cấp phát một object mới ở mọi lần.

### 10.3. Tạo Map ngoài không cho sửa, Map trong còn mutable?

~~~java
Map<String, List<String>> groups = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::name, Collectors.toList())
    ));

Map<String, List<String>> readonlyMap = Map.copyOf(groups);
~~~

`Map.copyOf` bảo vệ **các entry của map**; những `List<String>` mutable từ `toList()` vẫn có thể được sửa qua tham chiếu tới chúng nếu chúng còn được truy cập.

Muốn bảo vệ cả hai tầng **cấu trúc collection**, dùng `collectingAndThen` ở downstream tạo list snapshot, rồi hoàn thiện map ngoài. Phần case study sẽ trình bày thiết kế đầy đủ.

## 11. Thứ tự adapter là một phần của ngữ nghĩa

Xem ba chuỗi logic:

~~~text
filtering(P,
    mapping(f,
        flatMapping(g, downstream)))

mapping(f,
    filtering(Q,
        flatMapping(g, downstream)))

flatMapping(g,
    filtering(Q,
        mapping(f, downstream)))
~~~

**Chúng không tương đương nói chung.** Predicate và mapper nhận **kiểu dữ liệu ở đúng tầng của nó**. Chẳng hạn:

- `filtering(P, mapping(...))` chạy `P` trên **T gốc**.
- `mapping(f, filtering(Q,...))` chạy `Q` trên **U = f(T)**.
- `flatMapping(g, filtering(Q,...))` chạy `Q` trên **mỗi phần tử U của stream con**, không phải trên bản ghi T gốc.

### 11.1. Ví dụ biến đổi chuỗi kỹ năng

Giả sử một nhân viên có:

~~~text
[" Java ", " ", "SQL", "Java"]
~~~

Muốn chuẩn hóa và bỏ chuỗi rỗng:

~~~java
Collectors.flatMapping(
    employee -> employee.skills().stream(),
    Collectors.mapping(
        skill -> skill.strip(),
        Collectors.filtering(
            skill -> !skill.isEmpty(),
            Collectors.toCollection(java.util.TreeSet::new)
        )
    )
)
~~~

Ở đây:

1. `flatMapping` tách List thành các String.
2. `mapping(String::strip)` chuẩn hóa.
3. `filtering(!isEmpty)` bỏ String rỗng **sau chuẩn hóa**.
4. `TreeSet` loại chuỗi trùng và sắp theo thứ tự tự nhiên của `String`.

Nếu lọc **trước** chuẩn hóa bằng `!skill.isEmpty()`, chuỗi `" "` vẫn qua lọc vì nó không rỗng trước `strip`. Đó là lỗi ngữ nghĩa rất dễ gặp.

### 11.2. Kiểu đầu vào thay đổi theo tầng

Trong biểu thức trên:

~~~text
Employee
  -> Stream<String>
  -> String đã strip
  -> String khác rỗng
  -> TreeSet<String>
~~~

Do đó, nếu viết `Collectors.filtering(Employee::active, ...)` **sau** `flatMapping`, sẽ sai kiểu: downstream ở đó đang nhận `String`, không phải `Employee`.

Để lọc nhân viên đang hoạt động, phải đặt:

~~~java
Collectors.filtering(
    Employee::active,
    Collectors.flatMapping(
        employee -> employee.skills().stream(),
        Collectors.toList()
    )
)
~~~

## 12. Gom nhóm rỗng: bảng so sánh bốn tình huống

Giả sử nguồn chứa:

~~~text
Team A: một nhân viên active có ["Java"]
Team B: một nhân viên inactive có ["SQL"]
Team C: một nhân viên active có []
Team D: không có nhân viên nào trong nguồn
~~~

So những pipeline sau:

| Pipeline | A | B | C | D |
| --- | --- | --- | --- | --- |
| `stream.filter(active)` rồi `groupingBy(team, mapping(...))` | Có | **Không có key** | Có, nếu nhân viên C vẫn ở nguồn | Không có |
| `groupingBy(team, filtering(active, mapping(...)))` | Có | **Key với kết quả rỗng** | Có | Không có |
| `stream.flatMap(skills)` rồi group theo team mang kèm từ trước | Có | Có nếu không lọc inactive | **Không có key** | Không có |
| `groupingBy(team, flatMapping(skills.stream, ...))` | Có | Có nếu không lọc inactive | **Key với kết quả rỗng** | Không có |

**Lưu ý về C:** nếu downstream chỉ `mapping(Employee::skills, toList())`, C chứa một **list kỹ năng rỗng** như một phần tử: kết quả có thể là `[[]]`. Nếu dùng `flatMapping` để trải các kỹ năng, C mới có kết quả `[]`. Chỉ cần đổi `mapping` thành `flatMapping` là ý nghĩa dữ liệu đã khác.

### 12.1. Vì sao các nhóm rỗng có giá trị?

Ví dụ quản trị:

- Báo cáo cần hiển thị **0 nhân viên đang hoạt động** cho phòng ban có nhân viên nhưng mọi người inactive.
- Báo cáo kỹ năng cần biết rằng **phòng ban đang tồn tại nhưng chưa khai báo kỹ năng**.
- Kiểm thử/API có thể phân biệt **không có dữ liệu nguồn cho nhóm** với **có nhóm nhưng dữ liệu lọc ra rỗng**.

Tuy vậy, nếu nguồn không có bất kỳ phần tử nào thuộc nhóm D, `groupingBy` tự nó **không thể phát sinh D**. Muốn mọi phòng ban theo danh mục, phải **join với danh mục đã biết** hoặc cung cấp dữ liệu đầu vào tương ứng.

## 13. Ví dụ hợp thành với `partitioningBy`

`partitioningBy` tách thành hai nhóm **true/false** và có thể nhận một downstream collector.

~~~java
record Ticket(String id, boolean urgent, List<String> labels) {}

List<Ticket> tickets = List.of(
    new Ticket("T1", true, List.of("backend", "api")),
    new Ticket("T2", false, List.of("docs")),
    new Ticket("T3", true, List.of("api", "security"))
);

Map<Boolean, java.util.Set<String>> labelsByUrgency =
    tickets.stream().collect(Collectors.partitioningBy(
        Ticket::urgent,
        Collectors.flatMapping(
            ticket -> ticket.labels().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(labelsByUrgency.get(true));
// Set chứa {backend, api, security}; không cam kết thứ tự duyệt.
~~~

`partitioningBy` luôn tạo hai khóa boolean theo hợp đồng, dù một phía không có phần tử. Với `groupingBy` các khóa xuất hiện theo classifier trên **phần tử nguồn**, nên hai API khác nhau về tập khóa kết quả.

### 13.1. Chuẩn hóa label theo tầng downstream

~~~java
Map<Boolean, java.util.Set<String>> normalized = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::urgent,
        Collectors.flatMapping(
            ticket -> ticket.labels().stream(),
            Collectors.mapping(
                label -> label.strip().toLowerCase(java.util.Locale.ROOT),
                Collectors.toSet()
            )
        )
    ));
~~~

**Không nên dùng cùng mẫu cho mọi dữ liệu văn bản**: `Locale.ROOT` và `toLowerCase` phù hợp cho một số tag kỹ thuật; chuẩn hóa định danh, tên người hoặc chuỗi theo ngôn ngữ tự nhiên cần chính sách miền riêng.

## 14. Finisher, kiểu kết quả và `Collector.Characteristics`

Các adapter tác động lên hợp đồng thực thi Collector:

| Adapter | Tác động lên characteristic theo API |
| --- | --- |
| `mapping` | Giữ characteristics của downstream |
| `flatMapping` | Giữ characteristics của downstream |
| `filtering` | Giữ characteristics của downstream |
| `collectingAndThen` | Giữ characteristics của downstream **trừ `IDENTITY_FINISH`** |

Ba characteristic thường gặp:

- **`CONCURRENT`:** downstream accumulator có thể được gọi đồng thời với cùng container theo hợp đồng.
- **`UNORDERED`:** collector không cam kết giữ encounter order của đầu vào.
- **`IDENTITY_FINISH`:** kết quả tích lũy có thể dùng trực tiếp như kết quả hoàn thiện, không cần chuyển đổi có ý nghĩa.

**Giữ characteristic không có nghĩa các lambda mà bạn cung cấp được làm thread-safe một cách tự động.** Nếu dùng mapper/predicate truy cập trạng thái chung có thể sửa, toàn pipeline vẫn có thể có data race hoặc kết quả không ổn định.

### 14.1. Ví dụ vì sao không thể tùy tiện tự gắn CONCURRENT

~~~java
// Tưởng tượng collector tự viết dùng ArrayList làm container
// nhưng lại đánh dấu Collector.Characteristics.CONCURRENT.
// Framework có thể gọi accumulator đồng thời lên cùng ArrayList:
// không an toàn, dù nguồn stream tự được chia nhánh.
~~~

Với các collector chuẩn, API chọn characteristics thích hợp. Khi dùng `Collector.of` tự viết, người phát triển phải chứng minh tính đúng đắn theo luật supplier/accumulator/combiner/finisher và khả năng concurrent accumulation trước khi khai báo nhãn đặc biệt.

### 14.2. `collectingAndThen` có thể được gọi trong từng nhóm

~~~java
Map<String, List<String>> frozenGroups = people.stream()
    .collect(Collectors.groupingBy(
        Person::team,
        Collectors.mapping(
            Person::name,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        )
    ));
~~~

Trong trường hợp này, `List.copyOf` hoàn thiện **list của từng nhóm**, không phải một lần trên toàn map. Nếu bọc `collectingAndThen` **ngoài** `groupingBy`, finisher nhận **Map hoàn chỉnh**:

~~~java
Map<String, List<String>> frozenOuter = people.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.groupingBy(
            Person::team,
            Collectors.mapping(Person::name, Collectors.toList())
        ),
        Map::copyOf
    ));
~~~

`frozenOuter` là map không cho sửa cấu trúc, nhưng các list bên trong không được bảo đảm bất biến. **Vị trí finisher là một quyết định thiết kế**, không chỉ là chi tiết cú pháp.

## 15. Case study hoàn chỉnh: báo cáo kỹ năng theo phòng ban

### 15.1. Yêu cầu và bất biến đầu vào

Xây dựng một phương thức nhận danh sách nhân viên và trả:

~~~text
Map<Department, List<CanonicalSkill>>
~~~

Quy tắc:

1. **Mọi phòng ban có nhân viên trong nguồn** phải xuất hiện dưới dạng một khóa.
2. Chỉ kỹ năng của **nhân viên đang hoạt động** mới được tính.
3. Mỗi nhân viên có **0 hoặc nhiều** kỹ năng dạng String.
4. Kỹ năng được **strip**, chuyển thành chữ thường theo `Locale.ROOT`, sau đó loại chuỗi rỗng.
5. Trong mỗi phòng ban, kỹ năng **không trùng** và **tăng dần** theo thứ tự tự nhiên của `String`.
6. Các list và map trả về **không cho sửa cấu trúc**, và không chia sẻ mutable container nội bộ ra ngoài.
7. Không sửa list đầu vào, không đọc database, clock hay biến toàn cục khi tính báo cáo.

Đây là chính sách **minh họa cho tag kỹ thuật**, không phải quy tắc chuẩn hóa tên người hay văn bản đa ngôn ngữ. Các đầu vào `null`, mã phòng ban rỗng và mã nhân viên rỗng bị từ chối tại constructor.

### 15.2. Chương trình Java 17 độc lập

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class SkillReport {

    record Employee(
        String id,
        String department,
        boolean active,
        List<String> skills
    ) {
        Employee {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(department, "department");
            Objects.requireNonNull(skills, "skills");

            if (id.isBlank() || department.isBlank()) {
                throw new IllegalArgumentException("Blank id/department");
            }
            // String là immutable; List.copyOf bảo vệ cấu trúc list.
            // Phần tử null trong skills sẽ bị từ chối.
            skills = List.copyOf(skills);
        }
    }

    static Collector<Employee, ?, Map<String, List<String>>>
    reportCollector() {
        return Collectors.collectingAndThen(
            Collectors.groupingBy(
                Employee::department,
                LinkedHashMap::new,
                Collectors.filtering(
                    Employee::active,
                    Collectors.flatMapping(
                        employee -> employee.skills().stream(),
                        Collectors.mapping(
                            skill -> skill.strip()
                                          .toLowerCase(Locale.ROOT),
                            Collectors.filtering(
                                skill -> !skill.isEmpty(),
                                Collectors.collectingAndThen(
                                    Collectors.toCollection(TreeSet::new),
                                    List::copyOf
                                )
                            )
                        )
                    )
                )
            ),
            groups -> Collections.unmodifiableMap(
                new LinkedHashMap<>(groups)
            )
        );
    }

    static Map<String, List<String>> report(List<Employee> input) {
        Objects.requireNonNull(input, "input");
        return input.stream().collect(reportCollector());
    }

    public static void main(String[] args) {
        List<Employee> employees = List.of(
            new Employee(
                "E01", "Tech", true,
                List.of("Java", " FP ", "Java")
            ),
            new Employee(
                "E02", "Sales", false,
                List.of("CRM")
            ),
            new Employee(
                "E03", "Tech", true,
                List.of("Streams", "FP")
            ),
            new Employee(
                "E04", "Ops", false,
                List.of("Observability")
            ),
            new Employee(
                "E05", "Sales", true,
                List.of("SQL", "   ")
            )
        );

        Map<String, List<String>> result = report(employees);
        System.out.println(result);
        // {Tech=[fp, java, streams], Sales=[sql], Ops=[]}

        System.out.println(result.get("Ops").isEmpty()); // true
        System.out.println(result.containsKey("Ops"));    // true

        // Không cho sửa cấu trúc kết quả:
        // result.put("HR", List.of());           // Exception
        // result.get("Tech").add("spring");      // Exception

        System.out.println(employees.size()); // 5, nguồn không đổi
    }
}
~~~

Chương trình dùng tất cả bốn adapter:

- `filtering(Employee::active)` chọn nhân viên **sau khi phòng ban đã được ghi nhận**.
- `flatMapping(employee -> employee.skills().stream())` trải danh sách kỹ năng thành từng `String`.
- `mapping(skill -> skill.strip().toLowerCase(Locale.ROOT))` chuẩn hóa từng kỹ năng.
- `collectingAndThen(toCollection(TreeSet::new), List::copyOf)` hoàn thiện **list từng nhóm**, còn `collectingAndThen(groupingBy(...), ...)` hoàn thiện **map ngoài**.

Một `TreeSet` được dùng để **loại trùng và sort** theo natural ordering. Với đầu vào mẫu là các chuỗi sau khi chuẩn hóa, thứ tự Tech là `"fp"`, `"java"`, `"streams"`.

### 15.3. Vì sao phòng Ops vẫn có kết quả rỗng?

Luồng dữ liệu cho Ops:

~~~text
Employee(E04, Ops, inactive, [Observability])
     |
     v
groupingBy department => tạo khóa "Ops"
     |
     v
filtering(active) => từ chối E04
     |
     v
downstream collector => không nhận kỹ năng nào
     |
     v
TreeSet rỗng -> List.copyOf -> []
     |
     v
Map chứa "Ops" -> []
~~~

Nếu thay bằng `employees.stream().filter(Employee::active).collect(groupingBy(...))`, **Ops sẽ không có key**. Hai kết quả không tương đương: **“phòng ban tồn tại và hiện không có kỹ năng đang hoạt động”** khác **“không có phòng ban trong kết quả”**.

### 15.4. Vì sao phải lọc chuỗi rỗng sau mapping?

Nhân viên Sales hoạt động có kỹ năng `"SQL"` và `"   "`. Nếu kiểm tra `!skill.isEmpty()` **trước** `strip`, chuỗi chỉ chứa khoảng trắng vẫn vượt qua vì length lớn hơn 0. Pipeline hoàn chỉnh **strip trước**, rồi mới kiểm tra `!skill.isEmpty()`; vì vậy đầu ra Sales chỉ có `"sql"`.

Trong một phiên bản khác, có thể dùng `skill.isBlank()` trước khi chuẩn hóa, nhưng phải hiểu chính sách xử lý Unicode/whitespace của `isBlank` và `strip` để không vô tình đổi ngữ nghĩa.

### 15.5. Hai tầng bất biến

~~~text
Collector trung gian:
  LinkedHashMap<String, TreeSet<String>>  (mutable nội bộ)
          |
          | finisher từng nhóm
          v
  LinkedHashMap<String, List<String>>     (List không cho sửa)
          |
          | finisher ngoài
          v
  unmodifiableMap<String, List<String>>   (Map không cho sửa)
~~~

`new LinkedHashMap<>(groups)` tạo **bản sao map** rồi `Collections.unmodifiableMap` bọc bản sao đó. Không có đường sửa map backing qua biến khác từ bên ngoài phương thức. Các value list do `List.copyOf` hoàn thiện; chúng chứa `String` bất biến.

Điều này khác **chỉ** dùng `Map.copyOf(groups)` nếu các list vẫn mutable: bảo vệ map ngoài thôi không bảo vệ cấu trúc list ở trong. `Map.copyOf` còn không hứa iteration order; trong ví dụ cần hiển thị theo **thứ tự phòng ban xuất hiện đầu tiên**, nên dùng `LinkedHashMap` rồi bọc view có backing private.

### 15.6. Hành vi thuần và các điều kiện

Với đầu vào được tạo qua constructor có validation và không bị sửa trong khi thu gom, `report` có hành vi giống **hàm thuần**:

- Cùng danh sách giá trị cho cùng map giá trị.
- Không sửa nguồn, không gửi email hoặc truy cập database.
- Mutation tạm thời của collector được **cô lập**.
- Dữ liệu được trả ra không thể sửa qua API collection thông thường.

Điều này **không có nghĩa toàn bộ Stream API mặc nhiên thuần**. Nếu mapper đọc clock hoặc object mutable chia sẻ, logic sẽ phụ thuộc ngoại cảnh; nếu finisher gọi hệ thống ngoài, nó có side effect.

## 16. `collectingAndThen` so với `Stream.toList` và `toUnmodifiableList`

Khi chỉ muốn tạo list không cho sửa, nhiều lựa chọn có vẻ tương đương:

~~~java
List<String> a = names.stream().toList();

List<String> b = names.stream()
    .collect(Collectors.toUnmodifiableList());

List<String> c = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
~~~

| Biểu thức | Ý nghĩa nổi bật |
| --- | --- |
| `Stream.toList()` | Terminal operation trả List không cho sửa cấu trúc; có thể chấp nhận phần tử null |
| `Collectors.toUnmodifiableList()` | Collector tạo List không cho sửa và **từ chối null** |
| `collectingAndThen(toList(), List::copyOf)` | Cho phép **gắn finisher** rõ ràng; `List.copyOf` từ chối null |

Nếu chỉ cần đầu ra list không sửa và không có collector lồng, `Stream.toList()` thường đơn giản nhất. **`collectingAndThen` đáng dùng** khi cần:

- Hoàn thiện **kết quả của từng nhóm**.
- Chuyển kết quả sang kiểu miền/DTO khác.
- Áp dụng một bước tính toán **sau khi downstream đã gom xong**.
- Bọc map hoặc tập hợp bằng chính sách lưu trữ/bất biến cụ thể.

Không nên tạo nhiều tầng `collectingAndThen` chỉ vì muốn mọi dòng đều có tên `Collector`. Giữ code đủ rõ theo bài toán.

### 16.1. Finisher có thể tính thống kê từ list

~~~java
record NamesSummary(int count, List<String> names) {}

NamesSummary summary = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        values -> new NamesSummary(values.size(), List.copyOf(values))
    ));
~~~

Finisher nhìn toàn bộ list trung gian. Với nguồn dữ liệu rất lớn, cách này có thể tốn bộ nhớ; nếu chỉ cần **đếm**, dùng `Collectors.counting()` hoặc custom collector không giữ từng phần tử sẽ hiệu quả hơn.

## 17. Phân biệt `mapping` và `flatMapping` khi dữ liệu thiếu

Một `Optional<String>` có thể mô tả một giá trị có hoặc không. Giả sử nhân viên có **email tùy chọn**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

record Contact(String team, Optional<String> email) {}

List<Contact> contacts = List.of(
    new Contact("Tech", Optional.of("a@example.test")),
    new Contact("Tech", Optional.empty()),
    new Contact("Ops", Optional.empty())
);
~~~

Nếu dùng `mapping(Contact::email, toList())`, trong Tech ta nhận một list chứa các **Optional**, bao gồm cả `Optional.empty()`.

~~~java
Map<String, List<Optional<String>>> optionals = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.mapping(Contact::email, Collectors.toList())
    ));
~~~

Nếu chỉ muốn các email **thực sự hiện diện**, `Optional.stream()` (Java 9+) có thể biến một Optional thành Stream chứa **0 hoặc 1 phần tử**:

~~~java
Map<String, Set<String>> emails = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.flatMapping(
            contact -> contact.email().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(emails.get("Tech").size()); // 1
System.out.println(emails.get("Ops").isEmpty()); // true
~~~

`"Ops"` vẫn tồn tại với Set rỗng vì có một Contact Ops trong nguồn. **`flatMapping` bảo toàn sự hiện diện của key đã nhóm**, dù mapped stream không tạo phần tử.

### 17.1. Có thể dùng `filtering` thay `flatMapping` không?

~~~java
Map<String, List<String>> emailsOtherWay = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.filtering(
            contact -> contact.email().isPresent(),
            Collectors.mapping(
                contact -> contact.email().orElseThrow(),
                Collectors.toList()
            )
        )
    ));
~~~

Đây cũng là một cách đúng nếu predicate và mapper nhất quán, nhưng phải kiểm tra Optional hai lần. `flatMapping(Optional::stream)` diễn đạt trực tiếp **0 hoặc 1 giá trị đầu ra**, thuận tiện hơn khi Optional là dữ liệu miền đã được xác nhận.

## 18. Tác dụng phụ và các luật của phép thu gom

Một collector lồng nhau vẫn phải thỏa hợp đồng của `Collector`: **supplier** tạo container hợp lệ; **accumulator** thêm phần tử; **combiner** hợp nhất các container mà không mất dữ liệu; **finisher** trả kết quả đúng.

Các phép hợp thành cần duy trì:

1. **Identity:** gộp một container tích lũy với container rỗng mới phải có kết quả tương đương.
2. **Associativity:** chia stream thành các phần rồi tích lũy/kết hợp phải có kết quả tương đương với tích lũy theo thứ tự được yêu cầu.
3. **Không có shared interference:** mapper/predicate không tùy tiện sửa nguồn hoặc biến ngoài đang được dùng bởi các luồng khác.

### 18.1. Ví dụ sai: mapper ghi vào list dùng chung

~~~java
List<String> audit = new java.util.ArrayList<>();

// Không an toàn khi chuyển sang parallel stream:
Map<String, List<String>> result = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(e -> {
            audit.add(e.id()); // shared mutation bên ngoài collector
            return e.id();
        }, Collectors.toList())
    ));
~~~

Ở đây, `Collectors.mapping` **không quản lý** `audit`. Nó chỉ quản lý container của downstream collector. Nếu parallel stream chạy callback đồng thời, `ArrayList` dùng chung có thể bị data race; ngay cả tuần tự, hiệu ứng ghi audit còn phụ thuộc thứ tự/tần suất xử lý.

### 18.2. Ví dụ đúng hơn: đưa audit thành dữ liệu đầu ra

Nếu mục tiêu chỉ là nhận danh sách ID:

~~~java
Map<String, List<String>> ids = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));
~~~

Nếu cần **audit log bền vững**, ứng dụng nên thực hiện nghiệp vụ xác nhận/commit ở ranh giới, hoặc lưu **sự kiện/ý định ghi** như dữ liệu sau đó đưa cho thành phần I/O xử lý. `Collector` không tự cung cấp transaction hoặc cơ chế exactly-once cho email/log.

### 18.3. Lưu ý về nguồn Stream

Không sửa cấu trúc nguồn đang được duyệt:

~~~java
List<String> source = new java.util.ArrayList<>(List.of("A", "B"));

// Sai: sửa nguồn trong quá trình traversal.
// source.stream().collect(Collectors.mapping(s -> {
//     source.add(s + "!");
//     return s;
// }, Collectors.toList()));
~~~

Điều này vi phạm nguyên tắc **non-interference** của các callback Stream và có thể gây `ConcurrentModificationException`, dữ liệu sai hoặc hành vi không xác định theo cách sử dụng API.

### 18.4. Không nhầm mutation nội bộ của downstream với side effect ngoài

~~~java
List<String> values = employees.stream()
    .collect(Collectors.mapping(
        Employee::id,
        Collectors.toList()
    ));
~~~

`toList` có thể dùng một container mutable **do framework quản lý** rồi trả kết quả. Sự mutation ấy là chi tiết của phép reduction. Nó không giống một callback tự gọi `sharedList.add(...)` trên object được tạo từ bên ngoài.

Theo tư duy FP, **cô lập mutation** có thể là chiến lược thực tế để tạo kết quả có hành vi thuần, không phải cấm mọi cấu trúc mutable trong runtime.

## 19. Parallel stream: thứ tự, tính nhất quán và chi phí

Các collector chuẩn được thiết kế để phối hợp với cơ chế reduction của Stream, nhưng vẫn cần:

- Mapper và predicate **stateless, non-interfering**.
- Giá trị đầu vào và key classifier không thay đổi **trong khi collect**.
- Downstream có đặc tính **đúng** nếu sử dụng custom collector.
- Chính sách **encounter order** rõ ràng khi kết quả là list/chuỗi.
- Phép gộp số học có **luật phù hợp** và xử lý giới hạn của kiểu số.

### 19.1. So nhóm tuần tự và song song

~~~java
Map<String, List<String>> sequential = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));

Map<String, List<String>> parallel = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));

System.out.println(sequential.equals(parallel)); // true cho dữ liệu ổn định mẫu
~~~

Một phép so bằng Map kiểm tra **key và value equality**, không phụ thuộc iteration order của Map. Khi downstream tạo List và stream nguồn có encounter order, ý nghĩa thứ tự của list được giữ theo hợp đồng reduction phù hợp. Nhưng **một test thành công với vài phần tử không chứng minh custom collector bất kỳ an toàn khi parallel**.

### 19.2. `groupingByConcurrent` và kết quả rỗng

~~~java
java.util.concurrent.ConcurrentMap<String, List<String>> concurrent =
    employees.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Employee::department,
            Collectors.filtering(
                Employee::active,
                Collectors.mapping(Employee::id, Collectors.toList())
            )
        ));
~~~

`groupingByConcurrent` là collector concurrent và unordered; các List ở nhóm **không tự được bảo đảm thread-safe cho thao tác chỉnh sửa tùy ý sau collect**. Còn key của một phòng ban có nhân viên bị lọc hết vẫn có thể tồn tại, theo quy tắc **nhóm trước, downstream lọc sau**.

Nếu báo cáo cần đúng thứ tự encounter trong mỗi list, **không** được thay grouping thường thành `groupingByConcurrent` rồi ngầm đòi giữ thứ tự cũ.

### 19.3. Sắp xếp trước hay dùng TreeSet?

Hai cách:

~~~java
List<String> sorted = employees.stream()
    .map(Employee::id)
    .sorted()
    .toList();
~~~

và:

~~~java
java.util.Set<String> sortedSet = employees.stream()
    .map(Employee::id)
    .collect(Collectors.toCollection(java.util.TreeSet::new));
~~~

**Khác nhau**: list đã sort **giữ giá trị trùng**, TreeSet **loại trùng theo comparator**. Trong case study, yêu cầu là “kỹ năng duy nhất và sắp xếp”, nên TreeSet phù hợp; nếu cần giữ mọi lần xuất hiện để đếm tần suất, TreeSet sẽ làm mất thông tin.

### 19.4. Khi nào một chuỗi collector lồng là quá phức tạp?

Nhiều tầng có thể khiến generic inference, debug và việc đọc code khó hơn. Khi đó:

- Đặt tên cho **classifier, predicate, mapper**.
- Tách downstream collector thành **hàm trả `Collector`** có kiểu rõ.
- Nếu cần nhiều thống kê độc lập, cân nhắc `teeing` hoặc một **custom collector**.
- Nếu hiệu năng quan trọng, đo chi phí của `TreeSet`, cấp phát stream con và finisher.
- Với yêu cầu bất biến phức tạp, tách bước validate/normalize thành hàm thuần rồi chỉ collect dữ liệu đã có kiểu miền.

**Không phải cứ nhiều `Collectors` lồng nhau là kiến trúc tốt.** Hãy ưu tiên mô hình có kiểu chính xác và đọc được quy tắc nghiệp vụ.

## 20. Hiệu năng và tài nguyên

| Lựa chọn | Lợi ích | Đánh đổi cần biết |
| --- | --- | --- |
| `mapping` downstream | Không cần tạo DTO trung gian nếu classifier vẫn dùng T gốc | Mapper có thể chạy nhiều lần nếu pipeline được tạo/chạy lại |
| `flatMapping` | Trải nhiều giá trị con mà vẫn giữ nhóm từ phần tử cha | Tạo/tiêu thụ luồng con, cần quản lý tài nguyên |
| `filtering` downstream | Giữ key nhóm sau khi từ chối phần tử | Có thể tạo nhóm kết quả rỗng, tốn chút bộ nhớ |
| `collectingAndThen(..., List::copyOf)` | Kết quả list không sửa, cắt quyền sửa container trung gian | Có thể cấp phát/copy sau khi gom; từ chối null |
| `toCollection(TreeSet::new)` | Kết quả duy nhất, có thứ tự | Thao tác thêm thường có chi phí logarit; phụ thuộc comparator |
| `groupingBy` với nhiều khóa | Mô tả nhóm rõ ràng | Nhiều map/list/set trung gian, chi phí merge khi parallel |

### 20.1. Số lượng phần tử con có thể rất lớn

Một bản ghi có hàng triệu kỹ năng (hoặc một mapped stream vô hạn) sẽ làm downstream `toList`/`toSet` phải xử lý rất nhiều dữ liệu. `flatMapping` **không tự đặt giới hạn**. Nếu mỗi bản ghi có thể sinh luồng vô hạn, phép collect có thể không kết thúc.

Phải xác định giới hạn ở nguồn, `limit` có chủ đích, batch processing hoặc một collector có **bộ nhớ hữu hạn** khi thích hợp.

### 20.2. `collectingAndThen` không luôn copy miễn phí

`List.copyOf` có thể tạo một snapshot mới. `Collections.unmodifiableList` tạo view, nhưng nếu backing list còn đường sửa từ bên ngoài thì view không độc lập. Sự khác nhau về **quyền sở hữu** quan trọng hơn vài byte bộ nhớ trong các API có yêu cầu bất biến.

### 20.3. Khi chỉ cần tổng hoặc đếm

Không nên dùng:

~~~java
long count = employees.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> (long) list.size()
    ));
~~~

nếu chỉ muốn đếm toàn bộ phần tử. `employees.stream().count()` hoặc `Collectors.counting()` (khi lồng trong grouping) rõ ràng và tiết kiệm bộ nhớ hơn.

~~~java
Map<String, Long> activeCountByDept = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.counting()
        )
    ));
~~~

Phòng ban có người nhưng không ai active vẫn có **giá trị 0L**; đây là ưu thế ngữ nghĩa của downstream `filtering`.

### 20.4. Đừng nhầm phép gộp số học với tính kết hợp lý tưởng

Nếu downstream dùng `summingDouble`, cách nhóm phép cộng số thực máy có thể ảnh hưởng chữ số cuối khi song song vì floating-point không kết hợp chính xác. Với tiền, dùng số nguyên theo đơn vị nhỏ nhất, `BigDecimal`/`BigInteger` hoặc luật làm tròn rõ, và tính tới overflow.

Một collector có interface gọn vẫn có thể làm sai nghiệp vụ nếu loại số, kiểu dữ liệu hoặc thuật toán tổng hợp không phù hợp.

## 21. Kiểm thử: xác minh đúng sự khác biệt về ngữ nghĩa

### 21.1. JUnit với chương trình SkillReport

Ví dụ sau giả định đặt cùng package với class `SkillReport` ở mục 15 và có dependency JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SkillReportTest {

    private static List<SkillReport.Employee> data() {
        return List.of(
            new SkillReport.Employee(
                "E1", "Tech", true, List.of(" Java ", "FP")
            ),
            new SkillReport.Employee(
                "E2", "Ops", false, List.of("CRM")
            ),
            new SkillReport.Employee(
                "E3", "Tech", true, List.of("fp", " ")
            )
        );
    }

    @Test
    void retainsGroupsWithNoAcceptedElements() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertTrue(result.containsKey("Ops"));
        assertEquals(List.of(), result.get("Ops"));
    }

    @Test
    void normalizesAndDeduplicatesBeforeFinishing() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertEquals(List.of("fp", "java"), result.get("Tech"));
    }

    @Test
    void exposesUnmodifiableStructures() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.put("Other", List.of())
        );
        assertThrows(
            UnsupportedOperationException.class,
            () -> result.get("Tech").add("new")
        );
    }

    @Test
    void parallelAndSequentialAgreeOnValues() {
        List<SkillReport.Employee> employees = data();

        Map<String, List<String>> sequential =
            employees.stream().collect(SkillReport.reportCollector());
        Map<String, List<String>> parallel =
            employees.parallelStream().collect(SkillReport.reportCollector());

        assertEquals(sequential, parallel);
    }
}
~~~

Các test này kiểm tra **giá trị đầu ra**, **trường hợp nhóm rỗng**, **chuẩn hóa trước lọc**, **khả năng sửa cấu trúc** và **tương đương tuần tự/song song**. Chúng không kiểm tra chi tiết lớp container nội bộ của JDK.

### 21.2. Kiểm thử phân biệt lọc trước và sau grouping

~~~java
List<SkillReport.Employee> onlyInactive = List.of(
    new SkillReport.Employee("E1", "Ops", false, List.of("CRM"))
);

Map<String, List<String>> withDownstreamFiltering =
    onlyInactive.stream().collect(SkillReport.reportCollector());

System.out.println(withDownstreamFiltering.containsKey("Ops")); // true

Map<String, List<SkillReport.Employee>> withStreamFiltering =
    onlyInactive.stream()
        .filter(SkillReport.Employee::active)
        .collect(Collectors.groupingBy(
            SkillReport.Employee::department
        ));

System.out.println(withStreamFiltering.containsKey("Ops")); // false
~~~

**Lưu ý:** đây là mã minh họa đặt trong cùng package và có các imports `List`, `Map`, `Collectors`. Điều cần kiểm là **tập khóa**, không chỉ tổng số kỹ năng.

### 21.3. Kiểm thử không có phần tử con

Cho một người active nhưng `skills = []`, `flatMapping` phải tạo **nhóm với list rỗng**, không tạo `[[]]`. Đây là property riêng biệt với “nhân viên inactive”.

~~~java
Map<String, List<String>> result = SkillReport.report(List.of(
    new SkillReport.Employee("E1", "Tech", true, List.of())
));

System.out.println(result.containsKey("Tech")); // true
System.out.println(result.get("Tech"));          // []
~~~

### 21.4. Thuộc tính tổng quát

Với input hợp lệ:

- Mỗi key trong kết quả phải tương ứng với ít nhất một `department` của nhân viên nguồn.
- Mỗi `department` của nguồn phải xuất hiện trong kết quả, ngay cả khi downstream lọc hết.
- Mọi skill trong kết quả phải đến từ **nhân viên active** của đúng department.
- Mỗi skill đã được `strip` và chuẩn hóa theo chính sách; không còn chuỗi rỗng.
- Trong từng list, skill không trùng và đã sắp tăng theo comparator đã chọn.
- Không có method nào sửa danh sách input hoặc object đầu vào.
- Kết quả không cho phép sửa collection structure.
- Thu gom tuần tự và song song phải tương đương **về nội dung** khi các hàm con thuần và dữ liệu ổn định.

Kiểm thử bằng bộ sinh dữ liệu nên tạo các trường hợp **empty skills**, **inactive-only group**, **duplicate skills**, **blank strings**, **key khác nhau**, và **nhiều nhân viên cùng nhóm**. Một vài test cố định giúp minh họa nhưng không chứng minh đúng cho mọi dữ liệu có thể có.

## 22. Các nhầm lẫn dễ mắc

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`Collectors.mapping` là tên dài của `Stream.map`.” | Nó là **downstream collector adapter**, đặc biệt khác khi đặt bên trong grouping. |
| “`Collectors.flatMapping` trả List lồng nhau.” | Nó trải mapped Stream và gửi **từng phần tử** cho downstream. |
| “`mapping` và `flatMapping` giống nhau nếu mapper trả List.” | `mapping` đưa **nguyên List** xuống; `flatMapping` đòi mapper trả Stream và trải nó. |
| “Lọc ở ngoài hay trong grouping đều cho cùng Map.” | Nhóm có toàn phần tử bị lọc sẽ **vắng key** hoặc **giữ key với kết quả rỗng**. |
| “Downstream filtering tự sinh mọi key phòng ban.” | Chỉ những key **đã xuất hiện từ classifier** mới có thể được giữ. |
| “Sau flatMapping predicate vẫn nhận bản ghi cha.” | Predicate downstream nhận **phần tử của mapped Stream**. |
| “`collectingAndThen` chạy cho từng phần tử.” | Nó chạy **sau khi downstream hoàn thành**, trên kết quả R. |
| “`collectingAndThen(toList(), List::copyOf)` làm mọi object con bất biến.” | Nó chỉ bảo vệ **cấu trúc List**, không deep-copy object mutable. |
| “`Map.copyOf` làm các List value immutable.” | Map ngoài không sửa được, nhưng list trong có thể vẫn mutable. |
| “Gắn thêm finisher vẫn có IDENTITY_FINISH.” | `collectingAndThen` loại characteristic **`IDENTITY_FINISH`**. |
| “`flatMapping` không đóng mapped stream.” | API đóng mỗi mapped stream sau khi tiêu thụ; vẫn cần quản lý nguồn I/O đúng. |
| “`groupingByConcurrent` luôn giữ thứ tự danh sách.” | Đây là collector concurrent/unordered; không thay cho yêu cầu encounter order. |
| “Mapper trong collector được phép sửa list audit dùng chung.” | Đây là **side effect ngoài collector**, có nguy cơ race trong parallel stream. |
| “Mỗi lần gom group, finisher chỉ chạy một lần cho toàn Map.” | Finisher nằm **ở tầng downstream** thì xử lý từng nhóm; nằm ngoài grouping thì xử lý toàn Map. |
| “List kết quả không sửa đồng nghĩa mọi lúc cho cùng đầu ra.” | Nếu mapper đọc state thay đổi/I/O, kết quả vẫn có thể khác theo lần gọi. |
| “Collector lồng sâu chắc chắn nhanh hơn vòng for.” | Cần đo chi phí cấp phát, mapper, hợp nhất, sort và bộ nhớ. |
| “Thứ tự `mapping` và `filtering` không quan trọng.” | Lọc trước/sau chuẩn hóa hoặc chuyển kiểu có thể thay đổi cả kết quả. |

## 23. Bài tập thực hành có lời giải

### Bài 1 — `mapping` tạo kiểu gì?

Cho:

~~~java
record Book(String category, String title) {}

List<Book> books = List.of(
    new Book("FP", "Haskell"),
    new Book("FP", "Java Streams"),
    new Book("DB", "SQL")
);
~~~

Viết collector tạo `Map<String,List<String>>` theo category, chỉ giữ title.

**Lời giải:**

~~~java
Map<String, List<String>> titles = books.stream()
    .collect(Collectors.groupingBy(
        Book::category,
        Collectors.mapping(Book::title, Collectors.toList())
    ));
~~~

Classifier dùng `Book`; mapper downstream đổi `Book` thành `String`.

### Bài 2 — `flatMapping` khác `mapping`

Mỗi `Book` có `List<String> tags`. Kết quả nhóm theo category cần một list **phẳng** các tag. Dùng adapter nào?

**Lời giải:** dùng `flatMapping(book -> book.tags().stream(), Collectors.toList())`. Nếu dùng `mapping(Book::tags, toList())`, mỗi category nhận `List<List<String>>` chứ không phải `List<String>`.

### Bài 3 — Một nhóm không có kỹ năng

Một nhân viên phòng `"Ops"` có `skills = []`. Sau `groupingBy(department, flatMapping(skills.stream, toList()))`, map có chứa key `"Ops"` không?

**Lời giải:** **Có**, với value `[]`. `groupingBy` đã tạo key từ nhân viên, downstream không nhận skill nào.

### Bài 4 — Khác biệt giữa hai kiểu lọc

Chỉ có một nhân viên phòng `"Sales"` và nhân viên ấy `active=false`. So:

~~~java
employees.stream().filter(Employee::active)
    .collect(Collectors.groupingBy(Employee::department));
~~~

và:

~~~java
employees.stream().collect(Collectors.groupingBy(
    Employee::department,
    Collectors.filtering(Employee::active, Collectors.counting())
));
~~~

**Lời giải:** cách đầu **không có khóa Sales**; cách sau có **Sales → 0L**. Nhớ rằng downstream filtering chạy **sau khi classifier xác định nhóm**.

### Bài 5 — Có thể tự tạo nhóm Finance không?

Nguồn không chứa nhân viên Finance, nhưng yêu cầu báo cáo phải hiển thị `"Finance" → []`. Chỉ dùng `groupingBy(..., filtering(...))` có đủ không?

**Lời giải:** Không. Cần **danh mục phòng ban** ngoài nguồn hoặc bước ghép dữ liệu để bổ sung key. Downstream không thể tạo key khi không phần tử nguồn nào được classifier phân vào đó.

### Bài 6 — Lọc trước hay sau `strip`?

Input là `"   "`. Hai cách:

~~~text
filtering(s -> !s.isEmpty(), mapping(String::strip, ...))

mapping(String::strip, filtering(s -> !s.isEmpty(), ...))
~~~

Cách nào loại chuỗi chỉ có khoảng trắng?

**Lời giải:** **Cách thứ hai**, vì `strip` biến chuỗi thành `""` rồi predicate mới xét `isEmpty()`. Ở cách đầu, chuỗi trước strip vẫn không rỗng.

### Bài 7 — `collectingAndThen` chạy mấy lần?

Với `groupingBy(team, collectingAndThen(toList(), List::copyOf))`, nếu có ba key nhóm, finisher `List.copyOf` áp dụng tại đâu?

**Lời giải:** Nó hoàn thiện **kết quả của từng nhóm**; khi cả ba nhóm được tạo, mỗi nhóm được hoàn thiện. Không nên dùng số lần gọi finisher để thực hiện side effect bắt buộc, vì số lần và thời điểm ở những trường hợp khác tùy hợp đồng/collector.

### Bài 8 — Map ngoài và list trong

Cho `Map<String,List<String>>` do `groupingBy(..., toList())` tạo. Sau `Map.copyOf(map)`, có thể khẳng định các list trong map bất biến không?

**Lời giải:** **Không**. `Map.copyOf` chỉ tạo Map không cho sửa; list value vẫn có thể mutable. Dùng downstream `collectingAndThen(toList(), List::copyOf)` để bảo vệ cấu trúc list, rồi hoàn thiện map ngoài.

### Bài 9 — Optional email

Một `Contact` có `Optional<String> email`. Muốn loại giá trị vắng mặt **bên trong từng nhóm team** nhưng vẫn giữ team chỉ có Optional.empty, dùng gì?

**Lời giải:**

~~~java
Collectors.groupingBy(
    Contact::team,
    Collectors.flatMapping(
        c -> c.email().stream(),
        Collectors.toList()
    )
)
~~~

`Optional.stream` sinh 0 hoặc 1 `String`; grouping tạo key từ Contact trước khi downstream trải email.

### Bài 10 — Custom characteristic

Vì sao `collectingAndThen(toList(), List::copyOf)` không được giữ `IDENTITY_FINISH`?

**Lời giải:** Finisher **thay đổi ý nghĩa đầu ra**: từ container tích lũy có thể mutable thành list không cho sửa. Bỏ qua finisher sẽ vi phạm hợp đồng; collector mới vì vậy loại characteristic `IDENTITY_FINISH`.

### Bài 11 — Trường hợp Song song

Trong `mapping(e -> { audit.add(e.id()); return e.id(); }, toList())`, `audit` là `ArrayList` được tạo ngoài stream. Điều gì nguy hiểm khi chuyển sang parallel?

**Lời giải:** Nhiều mapper có thể thêm vào cùng `ArrayList` không đồng bộ, tạo race và kết quả không ổn định. Collector chỉ quản lý **container downstream của nó**, không bảo vệ `audit`. Thay bằng thu ID như dữ liệu; xử lý audit ở lớp biên có hợp đồng riêng.

### Bài 12 — Case study: dự đoán đầu ra

Cho:

~~~text
E1: Tech, active,   ["Java", " FP "]
E2: Tech, active,   ["java", "SQL"]
E3: Sales, inactive,["CRM"]
~~~

Quy tắc: grouping theo department, lọc active, trải skills, strip + lowercase, loại trùng, sort tăng, hoàn thiện thành list. Kết quả là gì?

**Lời giải:** `"Tech" → ["fp","java","sql"]` và `"Sales" → []`. Team Sales vẫn có khóa vì `groupingBy` nhìn thấy nhân viên E3 trước khi downstream từ chối.

### Bài 13 — Vì sao TreeSet không phải List sort?

Nếu input kỹ năng có `"Java"` hai lần, dùng `TreeSet` làm collector downstream khác gì `toList` rồi `sorted()`?

**Lời giải:** `TreeSet` **loại trùng theo comparator** và sort theo thứ tự; `List` sắp xếp thông thường **giữ nguyên các phần tử trùng**. Chọn theo yêu cầu: tập duy nhất hay danh sách có tần suất.

### Bài 14 — Đặt finisher đúng tầng

Cần tạo `Map<String,List<String>>` không cho sửa cả cấu trúc map lẫn list nhóm. Phải đặt những finisher ở đâu?

**Lời giải:** finisher **trong downstream** để chuyển từng list nhóm thành `List.copyOf(...)`; finisher **ngoài `groupingBy`** để chuyển map thành một map không cho sửa (ví dụ `Map.copyOf` khi không cần thứ tự duyệt, hoặc bản sao `LinkedHashMap` được bọc `Collections.unmodifiableMap` khi cần giữ thứ tự chèn).

### Bài 15 — Nhận biết chi phí bộ nhớ

Một report chỉ cần số nhân viên đang hoạt động theo department. Nên dùng `groupingBy(..., filtering(active, toList()))` rồi `.size()` từng list hay downstream `counting()`?

**Lời giải:** `groupingBy(department, filtering(active, counting()))` biểu diễn đúng yêu cầu và **không cần giữ từng Employee trong list**. Các phòng ban có nhân viên nhưng không active vẫn được thể hiện với `0L`.

## 24. Checklist thiết kế downstream collector

Trước khi chọn cách viết, hãy tự hỏi:

1. **Đầu ra là gì?** `List`, `Set`, `Map`, số thống kê, DTO hay giá trị miền?
2. **Classifier cần nhìn thấy kiểu nào?** Có mất thông tin nhóm nếu `map`/`flatMap` quá sớm không?
3. **Muốn giữ key có nhóm rỗng không?** Dùng downstream `filtering`/`flatMapping` khi cần bảo toàn key đã tạo.
4. **Nhóm vắng trong nguồn có cần xuất hiện không?** Nếu có, cần danh mục key hoặc bước ghép riêng.
5. **Một phần tử ra một hay nhiều giá trị?** `mapping` cho một giá trị; `flatMapping` cho 0..n.
6. **Thứ tự các bước chuẩn hóa và lọc có đúng không?** Predicate chạy trên kiểu và giá trị ở tầng nào?
7. **Mapped Stream có thể vô hạn hoặc cần đóng tài nguyên không?** Có cơ chế giới hạn và quản lý I/O?
8. **Finisher nằm ở cấp nào?** Theo từng nhóm hay toàn Map?
9. **Output có cần bất biến không?** Phân biệt cấu trúc collection với object phần tử mutable.
10. **Có null không?** `List.copyOf`, `Map.copyOf`, `toUnmodifiableList` có chính sách riêng.
11. **Có yêu cầu thứ tự không?** `TreeSet`, `LinkedHashMap`, `toSet`, `groupingByConcurrent` khác nhau.
12. **Các callback có thuần, stateless và non-interfering không?** Có đụng state ngoài hoặc sửa nguồn không?
13. **Collector characteristics có đúng không?** Đặc biệt `CONCURRENT` và `IDENTITY_FINISH`.
14. **Parallel có mang lại lợi ích không?** Đã đo overhead phân nhóm, merge, sort và cấp phát luồng con?
15. **Có cần lưu từng phần tử không?** Nếu chỉ đếm/tổng, chọn downstream `counting`, `summing...` hoặc collector phù hợp.
16. **Đã kiểm thử nhóm rỗng, duplicate, null, sort, sequential/parallel và bất biến chưa?**

**Điểm cốt lõi:** `mapping`, `flatMapping`, `filtering` và `collectingAndThen` là các **khối hợp thành collector** giúp tách quyết định *nhóm dữ liệu ở đâu*, *chuyển/lọc dữ liệu gì trong mỗi nhóm* và *hoàn thiện kết quả theo hợp đồng nào*. `mapping` đổi từng phần tử, `flatMapping` trải nhiều phần tử con, `filtering` loại phần tử **sau khi nhóm được xác định**, còn `collectingAndThen` thay hình dạng hoặc quyền sửa **của kết quả cuối**. Chọn đúng tầng có thể quyết định sự khác nhau giữa **“không có nhóm”** và **“có nhóm nhưng kết quả rỗng”**. Trong tư duy Functional Programming, kiến trúc tốt là **hàm con dễ suy luận, dữ liệu đầu ra được bảo vệ, mutation nội bộ do collector quản lý và tác dụng phụ được đặt tại biên hệ thống**.
