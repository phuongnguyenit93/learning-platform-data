# Nhóm, phân hoạch và kết hợp bộ thu thập

Java Stream cho phép mô tả cách biến đổi một luồng phần tử thành kết quả. Khi kết quả cần được tổ chức theo nhóm, chia thành hai phía hoặc tổng hợp nhiều phép đo cùng lúc, ta thường dùng các collector trong lớp Collectors.

Ba thao tác quan trọng là:

- **Nhóm (grouping):** gom các phần tử có cùng khóa phân loại vào một nhóm.
- **Phân hoạch (partitioning):** chia phần tử thành hai nhóm theo một điều kiện đúng/sai.
- **Kết hợp bộ thu thập (downstream/composed collectors):** đặt một collector bên trong collector khác để mỗi nhóm được đếm, tính tổng, ánh xạ, lọc, lấy cực trị hoặc biến đổi thành một kết quả khác.

Ví dụ, từ danh sách nhân viên, ta có thể tạo bản đồ số nhân viên theo phòng ban, chia nhân viên đang hoạt động và không hoạt động, hoặc tính lương trung bình theo phòng ban. Các yêu cầu này mô tả hình dạng kết quả cần nhận; Stream runtime và collector phối hợp việc tích lũy dữ liệu.

## 1. Mô hình tư duy: nguồn, pipeline và collector

Một pipeline thường có nguồn dữ liệu, các phép biến đổi trung gian và một thao tác kết thúc. Khi thao tác kết thúc là collect, collector quy định cách gom các phần tử thành kết quả.

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Stream pipeline"]
    B --> C["Collector"]
    C --> D["Kết quả: Map, List, Set hoặc giá trị tổng hợp"]
    C --> E["Phân loại phần tử"]
    E --> F["Downstream collector"]
    F --> D
~~~

Ví dụ xuyên suốt dùng kiểu dữ liệu nhân viên:

~~~java
import java.util.List;

record Employee(
    String name,
    String department,
    String level,
    double salary,
    boolean active,
    List<String> skills
) {}
~~~

Các ví dụ dùng record để ngắn gọn, tương thích Java 16 trở lên. Với Java 8 đến Java 15, có thể thay record bằng lớp thông thường và dùng getter như getName(), getDepartment() hoặc getSalary(). List.of có từ Java 9; List.copyOf có từ Java 10; filtering và flatMapping có từ Java 9; teeing có từ Java 12. Nếu dùng Java 8, thay List.of bằng Arrays.asList, bỏ các collector chưa có ở phiên bản đó và dùng lớp thông thường thay record.

Một danh sách minh họa:

~~~java
List<Employee> employees = List.of(
    new Employee("An", "Engineering", "Senior", 4200, true,
        List.of("Java", "SQL")),
    new Employee("Bình", "Engineering", "Junior", 2600, true,
        List.of("Java")),
    new Employee("Chi", "Sales", "Senior", 3900, true,
        List.of("Negotiation", "CRM")),
    new Employee("Dũng", "Sales", "Junior", 2400, false,
        List.of("CRM")),
    new Employee("Hà", "People", "Senior", 3600, true,
        List.of("Recruiting", "Coaching"))
);
~~~

Các collector cơ bản nằm trong java.util.stream.Collectors. Có thể nhập tĩnh các phương thức để mã ví dụ gọn hơn:

~~~java
import java.util.Map;
import java.util.Set;
import java.util.Optional;
import java.util.DoubleSummaryStatistics;
import static java.util.stream.Collectors.*;
~~~

## 2. Nhóm bằng groupingBy

groupingBy nhận một hàm phân loại (classifier). Hàm này tạo khóa nhóm cho từng phần tử. Kết quả mặc định là một Map mà mỗi khóa ánh xạ đến danh sách phần tử mang khóa đó.

~~~java
Map<String, List<Employee>> byDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department));
~~~

Kết quả có dạng:

~~~text
Engineering -> [An, Bình]
Sales       -> [Chi, Dũng]
People      -> [Hà]
~~~

Đọc biểu thức theo từng phần:

1. employees.stream() tạo stream từ danh sách.
2. Employee::department lấy phòng ban làm khóa phân loại.
3. groupingBy gom các nhân viên có cùng phòng ban.
4. Collector mặc định bên trong là toList(), nên mỗi nhóm trở thành một List.

### 2.1. Nhóm theo biểu thức

Khóa nhóm không nhất thiết là một trường đơn giản. Có thể chuẩn hóa hoặc tính khóa từ phần tử:

~~~java
Map<String, List<Employee>> bySalaryBand =
    employees.stream()
        .collect(groupingBy(
            e -> e.salary() >= 4000 ? "HIGH" : "STANDARD"
        ));
~~~

Classifier nên tạo khóa ổn định và có ý nghĩa nghiệp vụ. Nếu nhiều giá trị nguồn được gom vào cùng một nhóm, hãy chắc rằng quy tắc phân loại phản ánh đúng yêu cầu.

### 2.2. Nhóm theo nhiều cấp

Có thể lồng groupingBy để tạo nhóm nhiều tầng, ví dụ phòng ban rồi đến cấp bậc:

~~~java
Map<String, Map<String, List<Employee>>> byDepartmentAndLevel =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            groupingBy(Employee::level)
        ));
~~~

Hình dạng kết quả:

~~~text
Engineering
  Senior -> [An]
  Junior -> [Bình]
Sales
  Senior -> [Chi]
  Junior -> [Dũng]
People
  Senior -> [Hà]
~~~

Mỗi collector groupingBy bên ngoài tạo nhóm phòng ban; collector bên trong tiếp tục phân loại phần tử của từng nhóm theo level. Có thể lồng nhiều cấp, nhưng Map sâu nhiều tầng sẽ khó đọc và khó dùng. Nếu người tiêu thụ thường xuyên cần cấu trúc đó, cân nhắc tạo kiểu kết quả riêng hoặc record tổng hợp.

### 2.3. Chọn loại Map kết quả

Mặc định, groupingBy không cam kết một loại Map cụ thể, thứ tự duyệt khóa hay khả năng thay đổi của Map. Khi cần loại Map nhất định, dùng overload có mapFactory:

~~~java
Map<String, List<Employee>> sortedDepartments =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            java.util.TreeMap::new,
            toList()
        ));
~~~

TreeMap sắp xếp khóa theo thứ tự tự nhiên. Có thể truyền một nhà cung cấp khác như LinkedHashMap::new nếu cần giữ thứ tự chèn của các khóa được tạo ra từ stream có thứ tự. Thứ tự phần tử bên trong từng nhóm còn phụ thuộc collector downstream và đặc tính nguồn.

Ba overload thường dùng:

| Cách gọi | Ý nghĩa |
|---|---|
| groupingBy(classifier) | Nhóm thành Map<K, List<T>> |
| groupingBy(classifier, downstream) | Nhóm rồi dùng collector khác để tổng hợp từng nhóm |
| groupingBy(classifier, mapFactory, downstream) | Chọn loại Map và collector tổng hợp từng nhóm |

Nếu classifier trả về null, groupingBy chuẩn của JDK ném NullPointerException. Hãy chuẩn hóa giá trị thiếu thành một khóa rõ ràng, chẳng hạn "UNKNOWN", hoặc lọc chúng ra theo yêu cầu nghiệp vụ trước khi nhóm.

## 3. Phân hoạch bằng partitioningBy

partitioningBy chia phần tử thành đúng hai nhóm dựa trên một Predicate:

- true: phần tử thỏa điều kiện.
- false: phần tử không thỏa điều kiện.

~~~java
Map<Boolean, List<Employee>> byActive =
    employees.stream()
        .collect(partitioningBy(Employee::active));
~~~

Kết quả có hai khóa Boolean, true và false. Khác với groupingBy theo một khóa bất kỳ, partitioningBy luôn biểu diễn cả hai phía, kể cả khi một phía không có phần tử.

Có thể đọc dữ liệu dễ hiểu hơn bằng cách lấy hai nhóm:

~~~java
List<Employee> activeEmployees = byActive.get(true);
List<Employee> inactiveEmployees = byActive.get(false);
~~~

### 3.1. Phân hoạch với downstream collector

Overload thứ hai cho phép tổng hợp từng phía:

~~~java
Map<Boolean, Long> countByActive =
    employees.stream()
        .collect(partitioningBy(
            Employee::active,
            counting()
        ));
~~~

Kết quả là số nhân viên đang hoạt động và không hoạt động. Cũng có thể tính tổng lương theo hai phía:

~~~java
Map<Boolean, Double> salaryByActive =
    employees.stream()
        .collect(partitioningBy(
            Employee::active,
            summingDouble(Employee::salary)
        ));
~~~

### 3.2. Chọn groupingBy hay partitioningBy?

Nếu cần chia theo một điều kiện Boolean duy nhất, partitioningBy diễn đạt ý định trực tiếp. Nếu cần phân loại thành nhiều nhóm, groupingBy phù hợp hơn.

| Nhu cầu | Collector phù hợp |
|---|---|
| Chia nhân viên active và inactive | partitioningBy(Employee::active) |
| Chia theo phòng ban | groupingBy(Employee::department) |
| Chia theo bậc lương tự tính | groupingBy(classifier) |
| Chia true/false rồi đếm từng phía | partitioningBy(predicate, counting()) |
| Nhóm theo phòng ban rồi tính trung bình | groupingBy(classifier, averagingDouble(...)) |

Có thể dùng groupingBy với classifier trả về Boolean, nhưng partitioningBy làm rõ rằng chỉ có hai nhóm và bảo đảm cả hai khóa đều có mặt.

## 4. Downstream collector: tổng hợp bên trong mỗi nhóm

Collector downstream là collector được truyền vào groupingBy hoặc partitioningBy. Collector bên ngoài xác định nhóm; collector bên trong xác định kết quả được tích lũy cho từng nhóm.

~~~java
Map<String, Long> employeeCount =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            counting()
        ));
~~~

Kết quả:

~~~text
Engineering -> 2
Sales       -> 2
People      -> 1
~~~

Thay toList() mặc định bằng counting() làm kiểu giá trị của Map chuyển từ List<Employee> sang Long.

### 4.1. Đếm, tổng, trung bình và thống kê

Các downstream collector thường dùng:

~~~java
Map<String, Long> countByDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department, counting()));

Map<String, Double> totalSalaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            summingDouble(Employee::salary)
        ));

Map<String, Double> averageSalaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            averagingDouble(Employee::salary)
        ));

Map<String, DoubleSummaryStatistics> salaryStatsByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            summarizingDouble(Employee::salary)
        ));
~~~

DoubleSummaryStatistics cung cấp count, sum, min, max và average. Đây là cách thuận tiện khi cần nhiều phép đo trên cùng một thuộc tính mà không muốn duyệt lại danh sách nhiều lần.

### 4.2. Chuyển đổi phần tử trong từng nhóm bằng mapping

Nếu chỉ cần tên nhân viên thay vì toàn bộ Employee:

~~~java
Map<String, List<String>> namesByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(Employee::name, toList())
        ));
~~~

mapping nhận một mapper và collector downstream. Mỗi phần tử trong nhóm được chuyển thành giá trị mới trước khi collector bên trong tích lũy.

Có thể dùng toSet() để thu tên duy nhất:

~~~java
Map<String, java.util.Set<String>> uniqueNamesByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(Employee::name, toSet())
        ));
~~~

toSet() không cam kết thứ tự duyệt. Nếu thứ tự quan trọng, hãy chọn một collector hoặc cấu trúc dữ liệu có bảo đảm thứ tự rõ ràng.

### 4.3. Lọc bên trong nhóm bằng filtering

Có hai cách đặt filter và chúng có thể tạo ra Map khác nhau.

**Lọc trước khi nhóm:**

~~~java
Map<String, List<Employee>> activeByDepartment =
    employees.stream()
        .filter(Employee::active)
        .collect(groupingBy(Employee::department));
~~~

Phòng ban chỉ có nhân viên inactive sẽ không xuất hiện trong Map.

**Lọc trong downstream collector:**

~~~java
Map<String, List<Employee>> activeByDepartmentWithEmptyGroups =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            filtering(Employee::active, toList())
        ));
~~~

Ở cách thứ hai, phòng ban đã được tạo bởi classifier vẫn có thể xuất hiện với danh sách rỗng nếu tất cả nhân viên của phòng ban đó không qua điều kiện downstream. Collector filtering được bổ sung từ Java 9.

Chọn cách đặt filter theo ý nghĩa kết quả: nếu muốn loại hẳn nhóm không có phần tử phù hợp, lọc trước khi nhóm; nếu muốn giữ nhóm đã quan sát được và biểu diễn nhóm rỗng sau lọc, dùng filtering bên trong.

### 4.4. Làm phẳng dữ liệu lồng nhau bằng flatMapping

Mỗi nhân viên có thể có nhiều kỹ năng. Muốn lấy tập kỹ năng theo phòng ban:

~~~java
Map<String, java.util.Set<String>> skillsByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            flatMapping(
                e -> e.skills().stream(),
                toSet()
            )
        ));
~~~

flatMapping chuyển mỗi nhân viên thành một Stream kỹ năng, sau đó làm phẳng các stream con để collector downstream nhận từng kỹ năng. Collector flatMapping được bổ sung từ Java 9.

Nếu dùng mapping(Employee::skills, toList()), kết quả sẽ là danh sách các danh sách kỹ năng. flatMapping phù hợp khi muốn gom các phần tử bên trong collection con vào cùng một nhóm.

### 4.5. Lấy phần tử lớn nhất hoặc nhỏ nhất

Collectors cung cấp maxBy và minBy, nhận Comparator và trả về Optional của phần tử được chọn:

~~~java
Map<String, java.util.Optional<Employee>> highestPaidByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            maxBy(java.util.Comparator.comparingDouble(Employee::salary))
        ));
~~~

Mỗi nhóm được tạo từ ít nhất một phần tử nên Optional trong kết quả thường có giá trị. Kiểu Optional vẫn được giữ trong chữ ký collector để thể hiện đúng khả năng không có phần tử khi dùng collector độc lập.

Nếu muốn lấy trực tiếp Employee và chấp nhận quy ước nhóm luôn có ít nhất một phần tử:

~~~java
Map<String, Employee> highestPaidByDepartmentDirect =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            collectingAndThen(
                maxBy(java.util.Comparator.comparingDouble(Employee::salary)),
                optional -> optional.orElseThrow(
                    () -> new IllegalStateException("Empty group")
                )
            )
        ));
~~~

collectingAndThen áp dụng một hàm kết thúc lên kết quả của collector downstream. Hãy dùng cách này khi điều kiện không rỗng được bảo đảm bởi cách nhóm và muốn kiểu kết quả đơn giản hơn.

### 4.6. Ghép chuỗi bằng joining

Muốn tạo chuỗi tên nhân viên trong từng phòng ban:

~~~java
Map<String, String> namesJoinedByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(
                Employee::name,
                joining(", ")
            )
        ));
~~~

joining có thể nhận delimiter, prefix và suffix. Nó phù hợp để tạo chuỗi hiển thị hoặc nhãn; không nên dùng chuỗi ghép làm định dạng trao đổi dữ liệu nếu các giá trị có thể chứa dấu phân cách mà không có quy tắc escape.

## 5. Kết hợp nhiều phép tổng hợp với teeing

Đôi khi một nhóm cần hai phép tổng hợp độc lập rồi kết hợp kết quả. teeing nhận hai downstream collector và một hàm merger. Nó gửi cùng dữ liệu đầu vào đến cả hai collector, sau đó kết hợp hai kết quả.

Ví dụ, tính trung bình lương từ tổng và số lượng:

~~~java
Map<String, Double> averageSalaryUsingTeeing =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                summingDouble(Employee::salary),
                counting(),
                (sum, count) -> count == 0 ? 0.0 : sum / count
            )
        ));
~~~

Trong mỗi nhóm:

1. summingDouble tính tổng lương.
2. counting đếm số nhân viên.
3. Hàm merger chia tổng cho số lượng.

Với ví dụ này, averagingDouble ngắn hơn và nên được ưu tiên nếu chỉ cần trung bình. teeing hữu ích khi cần phối hợp hai kết quả khác nhau mà không muốn tự tạo một accumulator phức tạp. teeing được bổ sung từ Java 12.

Có thể tạo kết quả thống kê riêng:

~~~java
record SalaryRange(double minimum, double maximum) {}

Map<String, SalaryRange> salaryRangeByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                minBy(java.util.Comparator.comparingDouble(Employee::salary)),
                maxBy(java.util.Comparator.comparingDouble(Employee::salary)),
                (min, max) -> new SalaryRange(
                    min.orElseThrow().salary(),
                    max.orElseThrow().salary()
                )
            )
        ));
~~~

Ví dụ này giả định mỗi nhóm có ít nhất một nhân viên, điều đúng với các nhóm do groupingBy tạo ra từ phần tử nguồn. Nếu dữ liệu đầu vào rỗng, Map kết quả rỗng và hàm merger không được gọi cho nhóm nào.

## 6. reducing và collectingAndThen

### 6.1. reducing

reducing cho phép kết hợp các phần tử trong nhóm thành một giá trị bằng phép gộp. Ví dụ, tổng lương có thể được mô tả bằng reducing:

~~~java
Map<String, Double> salaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            reducing(
                0.0,
                Employee::salary,
                Double::sum
            )
        ));
~~~

Tuy nhiên, với các phép tổng hợp phổ biến, summingDouble, counting, averagingDouble hoặc summarizingDouble thường dễ đọc và thể hiện ý định rõ hơn.

Phép gộp dùng cho stream song song cần có tính kết hợp (associative). Ví dụ, phép cộng số học là kết hợp về mặt toán học, nhưng số thực dấu phẩy động có thể có sai khác làm tròn khi thứ tự cộng thay đổi. Không nên viết phép gộp phụ thuộc vào thứ tự hoặc trạng thái bên ngoài.

### 6.2. collectingAndThen

collectingAndThen nhận một collector rồi áp dụng hàm kết thúc lên kết quả:

~~~java
Map<String, List<Employee>> immutableGroups =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            collectingAndThen(toList(), List::copyOf)
        ));
~~~

Các danh sách nhóm được sao chép thành danh sách không sửa đổi. Map bên ngoài vẫn có thể thay đổi; nếu cần cả Map bất biến, cần bọc hoặc chuyển đổi Map sau khi collect.

collectingAndThen hữu ích để chuẩn hóa kết quả cuối, chuyển kiểu, tạo DTO hoặc đóng gói dữ liệu. Hàm finisher nên thuần và không thay đổi trạng thái bên ngoài.

## 7. Nhóm thành Map giá trị thay vì List

groupingBy mặc định tạo Map<K, List<T>>. Downstream collector cho phép thay List bằng giá trị tổng hợp:

| Mục tiêu | Collector |
|---|---|
| Danh sách phần tử | groupingBy(key) |
| Số phần tử mỗi nhóm | groupingBy(key, counting()) |
| Tổng một thuộc tính | groupingBy(key, summingDouble(...)) |
| Trung bình một thuộc tính | groupingBy(key, averagingDouble(...)) |
| Bộ thống kê | groupingBy(key, summarizingDouble(...)) |
| Tập giá trị duy nhất | groupingBy(key, mapping(mapper, toSet())) |
| Giá trị lớn nhất | groupingBy(key, maxBy(comparator)) |
| Chuỗi ghép | groupingBy(key, mapping(mapper, joining(...))) |

Ví dụ, số nhân viên active theo phòng ban:

~~~java
Map<String, Long> activeCountByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            filtering(Employee::active, counting())
        ));
~~~

Nếu dùng Java 8, filtering downstream chưa có. Có thể lọc trước rồi groupingBy, nhưng cần nhớ rằng những phòng ban không còn phần tử sau lọc sẽ biến mất khỏi kết quả. Nếu cần giữ tất cả phòng ban kể cả nhóm có số đếm bằng 0, phải khởi tạo danh sách khóa hoặc dùng một chiến lược tổng hợp khác.

## 8. Phân biệt groupingBy, toMap và reduce

Ba cách này có thể cùng tạo ra một Map hoặc giá trị tổng hợp, nhưng ý định khác nhau.

### 8.1. groupingBy: một khóa có nhiều phần tử

~~~java
Map<String, List<Employee>> employeesByDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department));
~~~

Đây là lựa chọn tự nhiên khi mỗi khóa có thể có nhiều phần tử và ta muốn giữ hoặc tổng hợp toàn bộ phần tử trong nhóm.

### 8.2. toMap: ánh xạ mỗi phần tử thành cặp khóa-giá trị

~~~java
Map<String, Employee> employeeByName =
    employees.stream()
        .collect(toMap(Employee::name, e -> e));
~~~

toMap mặc định ném IllegalStateException nếu hai phần tử tạo cùng một khóa. Khi khóa có thể trùng, cần cung cấp hàm merge:

~~~java
Map<String, Employee> highestPaidByName =
    employees.stream()
        .collect(toMap(
            Employee::name,
            e -> e,
            (left, right) -> left.salary() >= right.salary() ? left : right
        ));
~~~

Hàm merge phải xử lý xung đột theo quy tắc nghiệp vụ. Nếu stream có thể chạy song song, phép merge cần có tính kết hợp và không phụ thuộc trạng thái bên ngoài. Không nên chọn phần tử đầu hoặc cuối một cách tùy tiện nếu dữ liệu trùng khóa có ý nghĩa quan trọng.

### 8.3. toMap với hàm tổng hợp

Nếu chỉ cần tổng lương theo phòng ban, có thể dùng:

~~~java
Map<String, Double> salaryTotals =
    employees.stream()
        .collect(toMap(
            Employee::department,
            Employee::salary,
            Double::sum
        ));
~~~

Kết quả tương đương về ý định với groupingBy kết hợp summingDouble. groupingBy thường biểu đạt rõ hơn mô hình “phân nhóm rồi tổng hợp”, còn toMap hữu ích khi muốn kiểm soát trực tiếp cách hợp nhất giá trị của các khóa trùng.

### 8.4. reduce: gộp toàn bộ stream thành một kết quả

reduce phù hợp khi kết quả là một giá trị được tạo bằng phép kết hợp có tính kết hợp và không cần một container tích lũy khả biến. Ví dụ:

~~~java
double totalSalary =
    employees.stream()
        .mapToDouble(Employee::salary)
        .sum();
~~~

Với các phép tổng hợp số học, các terminal operation chuyên dụng như sum, average hoặc summaryStatistics thường dễ hiểu hơn. collect phù hợp hơn khi kết quả cần là Map, List, Set hoặc một container có thể thay đổi trong quá trình tích lũy.

Không dùng reduce để sửa một ArrayList hay Map dùng chung. Việc dùng mutable identity và accumulator có tác dụng phụ trong reduce có thể sai, đặc biệt khi stream chạy song song. Hãy dùng collector được thiết kế cho mutable reduction.

## 9. Cách một Collector hoạt động

Một Collector mô tả cách tích lũy phần tử thành kết quả. Về khái niệm, nó có bốn thành phần chính:

| Thành phần | Vai trò |
|---|---|
| supplier | Tạo container tích lũy mới |
| accumulator | Thêm một phần tử vào container |
| combiner | Kết hợp hai container từng được tích lũy độc lập |
| finisher | Chuyển container tích lũy thành kết quả cuối |

Với một collector tích lũy vào List, có thể hình dung một cách triển khai phổ biến:

1. supplier tạo một container List mới, thường có thể là ArrayList.
2. accumulator thêm từng phần tử vào danh sách.
3. combiner gộp danh sách ở các nhánh xử lý song song.
4. finisher trả về danh sách kết quả hoặc được bỏ qua nếu collector có đặc tính identity finish. Hợp đồng của Collectors.toList() không bảo đảm lớp cụ thể, khả năng sửa đổi hay tính an toàn luồng của List trả về.

Các collector như groupingBy cũng hoạt động theo mô hình này nhưng container là Map chứa các container nhóm con.

### 9.1. Characteristics

Collector có thể khai báo một số đặc tính:

- **IDENTITY_FINISH:** container tích lũy cũng chính là kiểu kết quả cuối, không cần chuyển đổi finisher.
- **UNORDERED:** collector không cam kết bảo toàn thứ tự gặp phần tử của nguồn.
- **CONCURRENT:** accumulator có thể được gọi đồng thời trên cùng container tích lũy theo hợp đồng của collector.

Không nên tự gắn các đặc tính này nếu collector không thực sự đáp ứng hợp đồng. Ví dụ, một collector dùng ArrayList có thể phụ thuộc thứ tự và không an toàn khi nhiều luồng cùng sửa một container.

### 9.2. Vì sao combiner quan trọng?

Khi stream song song, runtime có thể chia nguồn thành nhiều phần. Mỗi phần được tích lũy vào container riêng, sau đó combiner gộp các container. Nếu combiner không tương đương với việc xử lý tuần tự, kết quả có thể sai.

Phép gộp cần bảo đảm tính nhất quán với accumulator và identity. Với các phép tổng hợp số học, hãy ưu tiên collector chuẩn thay vì tự viết collector nếu không có nhu cầu đặc biệt.

## 10. Song song và grouping

Có thể dùng parallelStream() với collector:

~~~java
Map<String, Long> counts =
    employees.parallelStream()
        .collect(groupingBy(Employee::department, counting()));
~~~

Điều đó không tự động làm truy vấn nhanh hơn. groupingBy thông thường có thể tạo các Map cục bộ rồi kết hợp chúng, và chi phí merge có thể lớn với nhiều nhóm hoặc dữ liệu nhỏ.

### 10.1. groupingByConcurrent

Khi không cần giữ thứ tự gặp phần tử, có thể cân nhắc groupingByConcurrent:

~~~java
Map<String, Long> concurrentCounts =
    employees.parallelStream()
        .collect(groupingByConcurrent(
            Employee::department,
            counting()
        ));
~~~

Collector này dùng Map đồng thời và có đặc tính concurrent, unordered. Nó có thể giảm chi phí hợp nhất các Map trung gian trong một số workload. Kết quả không bảo đảm thứ tự khóa hay thứ tự phần tử. Không nên giả định collection bên trong kết quả là cấu trúc an toàn để nhiều luồng tiếp tục sửa sau khi collect hoàn tất.

### 10.2. Khi nào nên chạy song song?

Song song có thể hữu ích khi:

- Nguồn dữ liệu đủ lớn để bù chi phí chia và hợp nhất.
- Công việc trên mỗi phần tử tương đối nặng.
- Các hàm xử lý không có tác dụng phụ và có thể chạy độc lập.
- Phép tổng hợp có thể kết hợp đúng giữa các phần dữ liệu.
- Hệ thống có tài nguyên CPU phù hợp và không bị nghẽn bởi tác vụ khác.

Song song thường không phù hợp khi nguồn nhỏ, công việc quá nhẹ, kết quả cần thứ tự cụ thể hoặc lambda truy cập trạng thái dùng chung. Hãy đo trên dữ liệu đại diện cho workload thật.

## 11. Các lỗi thường gặp khi nhóm và tổng hợp

### 11.1. Dùng khóa nhóm không ổn định

Nếu classifier trả về giá trị thay đổi theo thời gian hoặc phụ thuộc trạng thái bên ngoài, cùng một phần tử có thể rơi vào nhóm khác nhau giữa các lần chạy. Khóa nhóm nên được tính từ dữ liệu của phần tử và quy tắc nghiệp vụ rõ ràng.

### 11.2. Bỏ mất nhóm rỗng

Lọc trước khi nhóm sẽ làm biến mất những khóa không còn phần tử. Nếu báo cáo cần mọi phòng ban kể cả khi không có nhân viên active, hãy dùng filtering downstream hoặc khởi tạo kết quả từ danh mục phòng ban đầy đủ rồi bổ sung số liệu.

### 11.3. Giả định Map có thứ tự

Không dựa vào thứ tự duyệt của Map do groupingBy mặc định trả về. Nếu thứ tự là yêu cầu, chọn mapFactory phù hợp hoặc sắp xếp kết quả sau khi collect.

### 11.4. Quên xử lý khóa trùng trong toMap

toMap không có merge function sẽ báo lỗi nếu nhiều phần tử tạo cùng khóa. Hãy quyết định rõ cách xử lý: từ chối dữ liệu trùng, chọn bản ghi theo tiêu chí hoặc tổng hợp các giá trị.

### 11.5. Dùng collector sai mục tiêu

Nếu cần tổng số nhân viên, dùng counting thay vì tạo List rồi gọi size. Nếu chỉ cần tên, dùng mapping để tránh giữ toàn bộ object. Nếu cần tập kỹ năng duy nhất, dùng flatMapping kết hợp toSet.

### 11.6. Tác dụng phụ trong mapper hoặc accumulator

Không sửa biến bên ngoài, ghi vào Map dùng chung hoặc gọi dịch vụ từ lambda chỉ để tích lũy kết quả. Các tác dụng phụ làm pipeline khó dự đoán, khó kiểm thử và dễ sai khi chuyển sang parallel stream.

### 11.7. Không xác định chính xác kiểu kết quả

Downstream collector thay đổi kiểu giá trị của Map. Ví dụ:

~~~java
Map<String, List<Employee>> a = ...;
Map<String, Long> b = ...;
Map<String, Double> c = ...;
Map<String, java.util.Set<String>> d = ...;
~~~

Hãy xác định kiểu kết quả mong muốn trước, sau đó chọn collector downstream phù hợp.

## 12. Ví dụ tổng hợp: báo cáo nhân sự theo phòng ban

Yêu cầu: với mỗi phòng ban, cần biết số nhân viên, số nhân viên active, tổng lương, lương trung bình, nhân viên lương cao nhất và tập kỹ năng.

Có thể xây dựng một record kết quả:

~~~java
record SalarySummary(double total, long employeeCount) {}

Map<String, SalarySummary> salarySummaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                summingDouble(Employee::salary),
                counting(),
                SalarySummary::new
            )
        ));
~~~

Ở đây teeing phối hợp hai collector có kiểu kết quả rõ ràng: một collector trả về tổng lương, collector còn lại trả về số nhân viên. Hàm merger tạo SalarySummary từ hai kết quả. Với ví dụ này, averagingDouble vẫn ngắn hơn nếu chỉ cần trung bình; teeing phù hợp khi cần giữ đồng thời nhiều phép đo.

Một cách đơn giản, dễ kiểm tra hơn là tạo các báo cáo riêng theo từng phép đo:

~~~java
Map<String, Long> employeeCount =
    employees.stream()
        .collect(groupingBy(Employee::department, counting()));

Map<String, Long> activeCount =
    employees.stream()
        .filter(Employee::active)
        .collect(groupingBy(Employee::department, counting()));

Map<String, Double> averageSalary =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            averagingDouble(Employee::salary)
        ));

Map<String, java.util.Optional<Employee>> highestPaid =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            maxBy(java.util.Comparator.comparingDouble(Employee::salary))
        ));
~~~

Có thể bổ sung các Map riêng cho activeCount, highestPaid và skillsByDepartment bằng filtering, maxBy và flatMapping như các ví dụ ở trên. Cách này duyệt nguồn nhiều lần. Với danh sách trong bộ nhớ nhỏ, sự rõ ràng có thể quan trọng hơn việc giảm một lượt duyệt. Với dữ liệu lớn hoặc nguồn không thể đọc lại, hãy thiết kế một collector hoặc accumulator có kiểu riêng để thu thập nhiều thống kê trong một lượt. Đo hiệu năng trước khi tối ưu.

## 13. Lộ trình lựa chọn collector

Khi gặp một yêu cầu tổng hợp, có thể đi theo trình tự:

1. **Có cần chia thành các nhóm theo khóa không?** Nếu có, bắt đầu với groupingBy.
2. **Chỉ chia theo đúng/sai?** Dùng partitioningBy.
3. **Mỗi nhóm cần giữ phần tử hay một kết quả tổng hợp?** Dùng toList mặc định hoặc chọn downstream.
4. **Cần đổi kiểu phần tử trước khi tích lũy?** Dùng mapping.
5. **Cần lọc hoặc làm phẳng dữ liệu bên trong nhóm?** Cân nhắc filtering hoặc flatMapping.
6. **Cần nhiều phép tổng hợp độc lập?** Cân nhắc teeing hoặc một accumulator có kiểu rõ ràng.
7. **Khóa có thể trùng nhưng chỉ cần một giá trị?** Dùng toMap với merge function được định nghĩa rõ.
8. **Có yêu cầu thứ tự hoặc Map cụ thể?** Chọn mapFactory hoặc sắp xếp kết quả.
9. **Có cần chạy song song?** Xác định tính kết hợp, tác dụng phụ, kích thước dữ liệu và đo hiệu năng.

## 14. Kiểm thử kết quả nhóm và phân hoạch

Kiểm thử collector nên tập trung vào quy tắc phân loại, tính đầy đủ của phần tử và phép tổng hợp:

| Trường hợp | Điều cần xác minh |
|---|---|
| Stream rỗng | groupingBy trả Map rỗng; partitioningBy có hai nhóm Boolean rỗng |
| Một nhóm duy nhất | Tất cả phần tử được gom đúng khóa |
| Nhiều nhóm | Không phần tử nào rơi vào sai nhóm |
| Khóa phân loại null | Hành vi được xử lý rõ trước groupingBy |
| Predicate luôn true hoặc false | partitioningBy vẫn có hai khóa, một nhóm có thể rỗng |
| Nhóm sau filtering rỗng | Phân biệt lọc trước và lọc downstream |
| Khóa trùng trong toMap | Merge function được áp dụng đúng hoặc dữ liệu trùng bị từ chối |
| Nhiều phần tử bằng nhau | Phân biệt List giữ trùng với Set loại trùng |
| Parallel stream | Kết quả logic tương đương, không phụ thuộc trạng thái dùng chung |

Với một bộ dữ liệu nhỏ, hãy tính kết quả mong đợi bằng tay rồi so sánh Map theo khóa và giá trị. Nếu collector tạo Set hoặc Map không có thứ tự, so sánh nội dung thay vì dựa vào thứ tự duyệt.

Đối với tổng tiền hoặc số đo chính xác, cân nhắc BigDecimal và quy tắc làm tròn thay vì double. Ví dụ dùng double ở trên nhằm tập trung vào cấu trúc collector, không phải hướng dẫn lưu trữ tiền tệ.

## 15. Bài tập tự kiểm tra

### Bài 1: Nhóm theo phòng ban

Từ danh sách Employee, tạo Map phòng ban đến danh sách tên nhân viên. Sau đó tạo Map phòng ban đến số lượng nhân viên. So sánh kiểu kết quả của hai Map.

### Bài 2: Phân hoạch theo trạng thái

Dùng partitioningBy để chia nhân viên active và inactive. Tạo thêm một kết quả đếm số phần tử ở mỗi phía. Thử với danh sách không có nhân viên inactive.

### Bài 3: Nhóm nhiều cấp

Tạo Map phòng ban đến Map level đến số nhân viên. Giải thích collector nào tạo tầng ngoài và collector nào tạo tầng trong.

### Bài 4: Kỹ năng duy nhất

Dùng groupingBy và flatMapping để tạo tập kỹ năng duy nhất theo phòng ban. Thử một nhân viên có kỹ năng trùng với nhân viên khác.

### Bài 5: Phân biệt filtering

So sánh lọc nhân viên active trước groupingBy với dùng filtering bên trong groupingBy. Tạo một phòng ban chỉ có nhân viên inactive và quan sát khóa đó trong hai kết quả.

### Bài 6: Xử lý khóa trùng

Tạo Map từ mã phòng ban đến một Employee bằng toMap. Khi có nhiều nhân viên cùng phòng ban, định nghĩa merge function chọn người có lương cao nhất. Sau đó so sánh với groupingBy và maxBy.

### Bài 7: Tổng hợp nhiều phép đo

Dùng teeing để tính tổng và số lượng, rồi kết hợp thành trung bình. So sánh với averagingDouble và giải thích khi nào teeing giúp diễn đạt rõ hơn.

## 16. Ghi nhớ

groupingBy phân loại phần tử theo khóa; partitioningBy chia phần tử theo một điều kiện Boolean; downstream collector xác định cách tổng hợp các phần tử bên trong mỗi nhóm. Các collector như counting, summingDouble, mapping, filtering, flatMapping, maxBy, collectingAndThen và teeing cho phép kết hợp nhiều bước mà vẫn giữ pipeline ở dạng khai báo.

Khi chọn collector, hãy bắt đầu từ hình dạng kết quả và ý nghĩa của từng nhóm. Xác định rõ khóa phân loại, cách xử lý nhóm rỗng, trùng lặp, thứ tự, NULL và khả năng chạy song song. Một pipeline tốt vừa cho kết quả đúng, vừa thể hiện được ý định tổng hợp để người đọc có thể kiểm tra và bảo trì.
