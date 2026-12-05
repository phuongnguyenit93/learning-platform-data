# So sánh hằng enum và thứ tự tự nhiên

Trong Java, `enum` biểu diễn một tập hợp hữu hạn các giá trị có tên và có kiểu rõ ràng. Từ Java 5, enum đã hỗ trợ **so sánh hằng** và **thứ tự tự nhiên (natural ordering)**. Đây vẫn là kiến thức thiết thực khi viết các hệ thống Java hiện đại: kiểm tra trạng thái, sắp xếp mức độ, quản lý tập hợp trạng thái và dùng `EnumSet`, `EnumMap`, `TreeSet`.

Điểm quan trọng nhất: **thứ tự tự nhiên của các hằng enum chính là thứ tự khai báo trong mã nguồn**. Thứ tự này không tự động phản ánh mức ưu tiên nghiệp vụ, thời gian, mức nguy hiểm hay các bước chuyển trạng thái. Khi cần trật tự nghiệp vụ, nên mô hình hóa và sử dụng `Comparator` riêng.

> Phạm vi bài học: tập trung vào tính năng enum xuất hiện từ Java 5 còn hữu ích ngày nay. Một số ví dụ sử dụng `List.of` hoặc `List.sort` của Java hiện đại để diễn đạt ngắn gọn; chúng không phải API được giới thiệu trong Java 5.

## 1. Enum là kiểu dữ liệu, hằng enum là giá trị duy nhất

Ví dụ:

```java
enum JobStatus {
    CREATED,
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED
}
```

Mỗi hằng `JobStatus.CREATED`, `JobStatus.QUEUED`... là một đối tượng duy nhất của kiểu `JobStatus` trong ngữ cảnh nạp lớp tương ứng. Chúng không phải chuỗi thông thường và không phải các số nguyên do lập trình viên tự gán.

Ta có thể kiểm tra **hai biến enum có cùng hằng hay không**:

```java
JobStatus a = JobStatus.CREATED;
JobStatus b = JobStatus.CREATED;
JobStatus c = JobStatus.QUEUED;

System.out.println(a == b);      // true
System.out.println(a.equals(b)); // true
System.out.println(a == c);      // false
```

Đối với các giá trị enum cùng kiểu:

- `==` so sánh danh tính hằng; cách này tự nhiên, rõ ràng và được ưu tiên khi muốn kiểm tra đúng một hằng.
- `equals(Object)` cũng kiểm tra cùng hằng; `Enum.equals` không cho phép override, nên kết quả tương đương `==`.
- `==` an toàn khi một biến enum là `null`, ví dụ `a == JobStatus.CREATED` chỉ trả về `false` nếu `a == null`. Gọi `a.equals(...)` khi `a == null` sẽ ném `NullPointerException`.

So sánh bằng nhau không cho biết hằng nào **đứng trước** hằng nào. Đó là việc của thứ tự tự nhiên hoặc `Comparator`.

## 2. Thứ tự tự nhiên được xác định như thế nào?

Các lớp enum trong Java kế thừa từ `java.lang.Enum<E>`; lớp này thực hiện `Comparable<E>`. Vì vậy, một giá trị enum có thể dùng `compareTo` để so sánh với giá trị **cùng kiểu enum**.

Với khai báo `JobStatus` ở trên, thứ tự tự nhiên là:

```text
CREATED  <  QUEUED  <  RUNNING  <  SUCCEEDED  <  FAILED
   0           1          2           3           4
               vị trí khai báo (ordinal)
```

Mỗi hằng có một giá trị `ordinal()`, bắt đầu từ `0` và tăng theo thứ tự khai báo. `compareTo` sử dụng thứ tự đó để xác định quan hệ:

```java
JobStatus x = JobStatus.CREATED;
JobStatus y = JobStatus.RUNNING;

System.out.println(x.compareTo(y) < 0);  // true: CREATED đứng trước RUNNING
System.out.println(y.compareTo(x) > 0);  // true: RUNNING đứng sau CREATED
System.out.println(x.compareTo(x) == 0); // true: cùng một hằng

System.out.println(JobStatus.FAILED.ordinal()); // 4
```

Hợp đồng `Comparable` chỉ yêu cầu quan sát **dấu** của kết quả:

| Kết quả `a.compareTo(b)` | Ý nghĩa |
| --- | --- |
| Nhỏ hơn `0` | `a` đứng trước `b` theo thứ tự tự nhiên |
| Bằng `0` | `a` và `b` là cùng một hằng enum |
| Lớn hơn `0` | `a` đứng sau `b` theo thứ tự tự nhiên |

Không nên giả định các giá trị trả về luôn là `-1`, `0`, `1`; khi viết điều kiện, hãy so sánh với `0`.

### Vì sao không thể thay đổi `compareTo` trong enum?

`Enum.compareTo` là phương thức `final`. Lập trình viên không thể override để biến thứ tự khai báo thành thứ tự ưu tiên khác. Đây là hành vi cố định của enum, giúp các API dùng natural ordering hoạt động nhất quán.

Chẳng hạn, không thể viết:

```java
// Ví dụ KHÔNG hợp lệ: phương thức compareTo của Enum là final.
// enum Priority {
//     HIGH, LOW;
//     @Override
//     public int compareTo(Priority other) { return 0; }
// }
```

Nếu cần thứ tự khác, tạo `Comparator<Priority>` bên ngoài định nghĩa thứ tự tự nhiên. Phần 5 trình bày cách thực hiện.

### Chỉ so sánh các hằng cùng kiểu

`JobStatus.CREATED.compareTo(JobStatus.FAILED)` hợp lệ; `JobStatus.CREATED.compareTo(AlertLevel.HIGH)` không hợp lệ về kiểu. Generics của `Comparable<JobStatus>` giúp trình biên dịch phát hiện lỗi này. Không nên ép kiểu thô để bỏ qua kiểm tra kiểu.

Ngoài ra, cả `compareTo(null)` và gọi `compareTo` trên biến `null` đều dẫn đến `NullPointerException`. Nếu dữ liệu cho phép `null`, hãy xử lý trường hợp đó rõ ràng hoặc dùng comparator hỗ trợ `null`.

## 3. Thứ tự khai báo xuất hiện trong các API nào?

Thứ tự tự nhiên của enum không chỉ hiện ra khi gọi `compareTo`; nhiều API tiêu chuẩn dựa vào nó.

| API hoặc thao tác | Thứ tự nhận được | Ghi chú |
| --- | --- | --- |
| `JobStatus.values()` | Thứ tự khai báo | Trả về mảng các hằng; không dựa vào thứ tự gọi hay tạo danh sách |
| `a.compareTo(b)` | Thứ tự khai báo | Chỉ nên dùng để xác định vị trí tương đối |
| `Arrays.sort(enumArray)` | Thứ tự tự nhiên | Sắp xếp lại mảng truyền vào |
| `list.sort(null)` hoặc `list.sort(Comparator.naturalOrder())` | Thứ tự tự nhiên | Danh sách phải hỗ trợ chỉnh sửa |
| `EnumSet` khi duyệt | Thứ tự khai báo | Không phụ thuộc vào thứ tự thêm phần tử |
| `EnumMap` khi duyệt các khóa | Thứ tự khai báo của khóa | Không phụ thuộc vào thứ tự `put` |
| `TreeSet` / `TreeMap` không truyền comparator | Thứ tự tự nhiên | Có thể truyền `Comparator` để sắp xếp theo quy tắc khác |
| `HashSet` / `HashMap` | Không có thứ tự duyệt được bảo đảm | Không dùng khi cần kết quả có thứ tự ổn định |

### 3.1. Sắp xếp danh sách bằng natural ordering

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class JobSortExample {
    enum JobStatus {
        CREATED, QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public static void main(String[] args) {
        List<JobStatus> statuses = new ArrayList<>(
                List.of(JobStatus.FAILED, JobStatus.RUNNING, JobStatus.CREATED)
        );

        statuses.sort(Comparator.naturalOrder());
        System.out.println(statuses);
        // [CREATED, RUNNING, FAILED]
    }
}
```

`List.of` tạo danh sách không thể chỉnh sửa; vì thế ví dụ tạo bản `ArrayList` trước khi `sort`. Gọi `sort` trực tiếp trên `List.of(...)` sẽ ném `UnsupportedOperationException`.

### 3.2. `EnumSet` và `EnumMap` luôn duyệt theo thứ tự khai báo

```java
import java.util.EnumMap;
import java.util.EnumSet;

class EnumCollectionsExample {
    enum JobStatus {
        CREATED, QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public static void main(String[] args) {
        EnumSet<JobStatus> selected = EnumSet.of(
                JobStatus.FAILED, JobStatus.CREATED, JobStatus.RUNNING
        );
        System.out.println(selected);
        // [CREATED, RUNNING, FAILED]

        EnumMap<JobStatus, Integer> counts = new EnumMap<>(JobStatus.class);
        counts.put(JobStatus.FAILED, 2);
        counts.put(JobStatus.CREATED, 5);
        counts.put(JobStatus.RUNNING, 3);
        System.out.println(counts);
        // {CREATED=5, RUNNING=3, FAILED=2}
    }
}
```

`EnumSet` và `EnumMap` là các collection chuyên dụng cho enum, thường gọn và hiệu quả. Thứ tự duyệt của chúng cố định theo khai báo enum; **không thể truyền một comparator tùy chỉnh vào hai cấu trúc này**. Muốn trình bày dữ liệu theo thứ tự khác, hãy tạo danh sách và sắp xếp bằng `Comparator`, hoặc dùng cấu trúc có hỗ trợ comparator như `TreeSet` / `TreeMap` khi phù hợp.

## 4. Phân biệt thứ tự tự nhiên và thứ tự nghiệp vụ

Trong ví dụ `JobStatus`:

```text
Thứ tự khai báo:
CREATED -> QUEUED -> RUNNING -> SUCCEEDED -> FAILED
```

Quan hệ `SUCCEEDED < FAILED` trong natural ordering **không có nghĩa** thất bại xảy ra sau thành công hoặc thất bại có mức ưu tiên cao hơn. Hai trạng thái đó có thể là hai kết quả cuối cùng thay thế nhau. Một đối tượng ở trạng thái `FAILED` cũng không nhất thiết được phép chuyển tiếp sang `SUCCEEDED`.

Tương tự:

- **Trạng thái quy trình:** enum có thể biểu diễn tập các trạng thái; quy tắc chuyển từ trạng thái nào sang trạng thái nào phải mô tả riêng.
- **Mức ưu tiên:** mức nào cần xử lý trước phải xác định từ quy tắc nghiệp vụ, không suy từ vị trí khai báo.
- **Thứ tự giao diện:** yêu cầu sắp xếp hoặc nhóm hiển thị có thể thay đổi mà không muốn đổi mã nguồn enum.
- **Dữ liệu lưu trữ và giao tiếp:** đổi vị trí khai báo sẽ làm đổi `ordinal`, do đó không nên lưu `ordinal()` vào database, gửi qua API hay dùng như mã định danh ổn định.

`ordinal()` phù hợp khi cần hiểu cách Java xác định natural ordering hoặc phục vụ logic nội bộ thực sự gắn với thứ tự khai báo. Nó không phải thuộc tính nghiệp vụ công khai.

## 5. Tạo thứ tự nghiệp vụ với `Comparator`

Giả sử hệ thống giám sát định nghĩa các mức cảnh báo theo tên:

```java
enum AlertLevel {
    LOW(40),
    CRITICAL(10),
    MEDIUM(30),
    HIGH(20);

    private final int handlingPriority;

    AlertLevel(int handlingPriority) {
        this.handlingPriority = handlingPriority;
    }

    public int handlingPriority() {
        return handlingPriority;
    }
}
```

Trong thiết kế này, số càng nhỏ nghĩa là cần xử lý càng sớm. Natural ordering của enum là `LOW, CRITICAL, MEDIUM, HIGH`, nhưng thứ tự xử lý cần là `CRITICAL, HIGH, MEDIUM, LOW`.

Ta không thay đổi `Enum.compareTo` mà tạo một `Comparator`:

```java
List<AlertLevel> levels = new ArrayList<>(
        List.of(AlertLevel.LOW, AlertLevel.HIGH,
                AlertLevel.CRITICAL, AlertLevel.MEDIUM)
);

Comparator<AlertLevel> byPriority =
        Comparator.comparingInt(AlertLevel::handlingPriority);

levels.sort(byPriority);
System.out.println(levels);
// [CRITICAL, HIGH, MEDIUM, LOW]
```

Trong đoạn này, `AlertLevel`, `List`, `ArrayList` và `Comparator` được dùng trong cùng phạm vi, với import tương ứng từ `java.util`. Các giá trị `handlingPriority` là thuộc tính nghiệp vụ độc lập với `ordinal()`; việc đổi thứ tự khai báo không đổi kết quả so sánh theo mức ưu tiên.

### 5.1. Khi có hai hằng cùng thứ hạng

`Comparator` được dùng làm tiêu chí phân biệt các phần tử trong `TreeSet` và khóa trong `TreeMap`. Nếu comparator trả về `0` cho **hai hằng khác nhau**, cấu trúc tập hợp/map có thứ tự sẽ coi chúng là tương đương cho mục đích lưu trữ: một phần tử có thể không được thêm hoặc một khóa có thể thay thế giá trị khóa kia.

Ví dụ, nếu hai hằng có cùng `handlingPriority`, comparator phía trên trả về `0`. Khi cần giữ riêng mọi hằng, thêm tiêu chí phụ:

```java
Comparator<AlertLevel> stableForSortedSet =
        Comparator.comparingInt(AlertLevel::handlingPriority)
                  .thenComparing(AlertLevel::name);

TreeSet<AlertLevel> levelsByPriority = new TreeSet<>(stableForSortedSet);
levelsByPriority.add(AlertLevel.LOW);
levelsByPriority.add(AlertLevel.HIGH);
levelsByPriority.add(AlertLevel.CRITICAL);
levelsByPriority.add(AlertLevel.MEDIUM);

System.out.println(levelsByPriority);
// [CRITICAL, HIGH, MEDIUM, LOW]
```

`name()` là duy nhất trong một enum, nên tiêu chí phụ tránh trường hợp hai hằng khác nhau bị so sánh bằng nhau. Nếu sự ổn định của thứ tự giữa các bản phát hành là yêu cầu nghiệp vụ, cần quy định thứ hạng và khóa phụ ổn định một cách tường minh; thay tên hằng cũng có thể ảnh hưởng đến sắp xếp dựa vào `name()`.

### 5.2. Thứ tự giảm dần và giá trị null

Các comparator thông dụng của Java vẫn áp dụng cho enum:

```java
Comparator<AlertLevel> lowUrgencyFirst =
        Comparator.comparingInt(AlertLevel::handlingPriority).reversed();

Comparator<AlertLevel> nullsLast =
        Comparator.nullsLast(
                Comparator.comparingInt(AlertLevel::handlingPriority)
        );
```

`reversed()` đảo chiều so sánh: trong ví dụ này, độ ưu tiên xử lý thấp sẽ đứng trước. `nullsLast` sắp xếp `null` sau các giá trị hợp lệ mà không gọi `compareTo` trên tham chiếu `null`. Chỉ cho phép `null` nếu đó là một trạng thái dữ liệu được hợp đồng chương trình định nghĩa rõ ràng.

## 6. Quyết định chọn kiểu so sánh

| Mục tiêu | Nên dùng | Lý do |
| --- | --- | --- |
| Kiểm tra trạng thái có phải `RUNNING` | `status == JobStatus.RUNNING` | So sánh hằng rõ ràng, không cần thứ tự |
| Biết hằng nào khai báo trước | `a.compareTo(b) < 0` | Thể hiện natural ordering |
| Liệt kê mọi hằng theo khai báo | `JobStatus.values()` | Mảng theo đúng thứ tự khai báo |
| Giữ tập enum gọn, duyệt theo khai báo | `EnumSet` | Thiết kế riêng cho enum |
| Ánh xạ khóa enum, duyệt theo khai báo | `EnumMap` | Thiết kế riêng cho enum |
| Xếp mức độ ưu tiên hoặc thứ tự hiển thị | `Comparator.comparingInt(...)` | Dựa vào thuộc tính nghiệp vụ |
| Duy trì thứ tự nghiệp vụ trong một sorted set/map | `TreeSet` / `TreeMap` cùng comparator hợp lệ | Cho phép thứ tự tùy chỉnh; lưu ý trường hợp comparator trả về `0` |
| Lưu giá trị enum qua API hoặc database | Mã ổn định được định nghĩa tường minh | Tránh phụ thuộc vào `ordinal()` và thứ tự khai báo |

Không có quy tắc nào buộc thứ tự nghiệp vụ phải trùng với thứ tự khai báo; hai thứ tự có thể trùng ngẫu nhiên rồi khác đi khi người khác thêm hằng mới.

## 7. Tình huống thực tế: thay đổi khai báo có thể làm thay đổi kết quả

Giả sử ứng dụng có:

```java
enum TaskStage {
    NEW, ASSIGNED, EXECUTING, DONE
}
```

Một đoạn mã dùng:

```java
boolean beyondAssigned = stage.compareTo(TaskStage.ASSIGNED) > 0;
```

Mã này chỉ đúng với một định nghĩa nghiệp vụ rất cụ thể: mọi hằng khai báo sau `ASSIGNED` đều phải được coi là “sau giai đoạn phân công”. Khi thêm `CANCELLED`, `ON_HOLD` hoặc thay đổi quy trình, nhận định có thể không còn đúng. Nếu `TaskStage` mô tả một workflow có nhánh, nên định nghĩa điều kiện và chuyển trạng thái riêng.

Ví dụ, nếu mục đích thật là xác định những trạng thái không được xử lý nữa, diễn đạt trực tiếp sẽ rõ hơn:

```java
boolean isTerminal(TaskStage stage) {
    return stage == TaskStage.DONE;
}
```

Khi quy trình bổ sung một trạng thái kết thúc khác, chỉ cần sửa quy tắc `isTerminal` theo nghiệp vụ; không phải suy đoán từ `compareTo`.

Tương tự, nếu một yêu cầu xuất hiện rằng trạng thái ưu tiên phải giữ nguyên thứ tự giữa các phiên bản của ứng dụng, hãy định nghĩa trường `priority` hoặc `displayOrder` riêng; không sử dụng `ordinal` làm định dạng lưu trữ.

## 8. Câu hỏi tự kiểm tra

1. Với `enum Flag { C, A, B }`, kết quả `Arrays.toString(Flag.values())` là gì? `Flag.C.compareTo(Flag.B)` âm hay dương?
2. Vì sao `JobStatus.CREATED == JobStatus.CREATED` là so sánh phù hợp? Khi biến `status` bằng `null`, `status == JobStatus.CREATED` có gây lỗi không?
3. Tại sao `EnumSet.of(JobStatus.FAILED, JobStatus.CREATED)` không duyệt theo thứ tự truyền vào `of(...)`?
4. Khi nào nên chọn `Comparator.comparingInt(AlertLevel::handlingPriority)` thay vì `compareTo`?
5. Điều gì có thể xảy ra khi `TreeSet` dùng comparator chỉ so sánh mức ưu tiên và hai hằng có cùng mức ưu tiên?
6. Vì sao việc thêm một hằng enum vào giữa danh sách khai báo có thể phá vỡ dữ liệu lưu bằng `ordinal()`?

**Gợi ý đáp án:**

1. `[C, A, B]` vì `values()` trả về thứ tự khai báo; `C.compareTo(B)` âm vì `C` khai báo trước `B`.
2. Enum có một hằng duy nhất ứng với mỗi tên; `==` so sánh trực tiếp danh tính. Với `status == null`, biểu thức `status == JobStatus.CREATED` trả về `false`.
3. `EnumSet` duyệt theo thứ tự khai báo enum, không theo thứ tự thêm phần tử.
4. Khi cần trật tự do nghiệp vụ xác định, độc lập với vị trí khai báo.
5. Hai hằng khác nhau có thể bị coi là cùng một phần tử theo comparator; cần khóa so sánh phụ đủ phân biệt.
6. `ordinal` của các hằng đứng sau có thể đổi, khiến giá trị số đã lưu không còn đại diện cho đúng hằng ban đầu.

## Ghi nhớ

- Dùng `==` để kiểm tra có đúng một hằng enum; `equals` mang cùng ý nghĩa nhưng cần chú ý `null` ở phía đối tượng nhận lời gọi.
- `Enum.compareTo` cho thứ tự tự nhiên dựa trên **vị trí khai báo**, không thể override; kiểm tra kết quả bằng cách so với `0`.
- `values()`, `EnumSet` và `EnumMap` phản ánh thứ tự khai báo; `TreeSet` và `TreeMap` có thể dùng comparator khác.
- Tách thứ tự nghiệp vụ ra một thuộc tính rõ ràng và sắp xếp bằng `Comparator`; tránh dùng `ordinal()` làm mã định danh bền vững.
- Khi dùng comparator với `TreeSet` hoặc `TreeMap`, bảo đảm các hằng cần phân biệt không vô tình bị so sánh bằng nhau.
