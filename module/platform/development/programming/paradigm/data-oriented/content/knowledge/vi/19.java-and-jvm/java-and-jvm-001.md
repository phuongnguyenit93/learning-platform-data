# Biểu diễn dữ liệu bằng class, record và sealed type

## 1. Vì sao cách biểu diễn dữ liệu trong Java lại quan trọng?

Trong **Data Oriented Programming (DOP)**, trọng tâm là dữ liệu có hình dạng và hợp đồng rõ ràng, trạng thái biến đổi được kiểm soát, và các phép xử lý có thể được hiểu, kiểm thử độc lập với cơ chế lưu trữ. Với Java và JVM, ba công cụ quan trọng để diễn đạt ý tưởng đó là **class**, **record** và **sealed type**.

Một hệ thống học tập có thể cần biểu diễn trạng thái tiến độ của học viên, các yêu cầu thay đổi trạng thái và phép biến đổi tạo ra trạng thái mới. Ba công cụ trên bổ sung cho nhau nhưng không làm cùng một việc:

- **Class** mô tả kiểu đối tượng có thể mang dữ liệu, danh tính, hành vi và chính sách che giấu trạng thái. Class có thể mutable hoặc immutable tùy cách thiết kế.
- **Record** mô tả một nhóm thành phần dữ liệu cố định, tự sinh phương thức theo giá trị của thành phần và phù hợp với DTO, snapshot, facts, composite key hay kết quả tính toán.
- **Sealed type** giới hạn tập kiểu được phép trực tiếp kế thừa/triển khai. Nó phù hợp khi dữ liệu có **nhiều biến thể hợp lệ**, mỗi biến thể mang những trường riêng.

**Điểm cốt lõi:** chọn kiểu không chỉ để code ngắn hơn. Cần xác định **ngữ nghĩa dữ liệu, khả năng thay đổi, quy tắc kiểm tra, danh tính, tập trường hợp hợp lệ và chi phí sử dụng trên JVM**.

Sau bài này, bạn có thể:

1. Phân biệt class, record, sealed class/interface và enum.
2. Tạo class và record có constructor bảo vệ invariant, phòng vệ trước alias mutable.
3. Biểu diễn nhóm giá trị và một tập biến thể đóng bằng sealed records.
4. Viết phép biến đổi dữ liệu thuần, tách logic khỏi lưu trữ và I/O.
5. Hiểu giới hạn của record về bộ nhớ, GC, tính cục bộ và xử lý theo lô.
6. Chọn biểu diễn theo hợp đồng nghiệp vụ và workload thay vì giả định cú pháp ngắn nhất cũng nhanh nhất.

Các ví dụ chính sử dụng **Java 17**: record và sealed types đều là tính năng chính thức ở Java 17. Một phần mở rộng riêng cho pattern matching trong `switch` dùng **Java 21** và sẽ được chú thích rõ.

## 2. Bắt đầu từ hợp đồng dữ liệu, không bắt đầu từ từ khóa

Giả sử trạng thái tiến độ học viên có cấu trúc:

~~~text
ProgressState
  courseId         : String, không rỗng
  learnerId        : String, không rỗng
  totalLessons     : int, >= 0
  completedIds     : Set<Integer>, mỗi ID trong [1..totalLessons]

Derived:
  completedCount   = số phần tử completedIds
  completionBps    = tỷ lệ hoàn thành từ 0 đến 10000
~~~

Lưu tập bài hoàn thành thay vì chỉ một counter giúp diễn đạt hành động “hoàn thành bài 3” theo cách **idempotent**: thêm cùng ID bài nhiều lần không làm tăng số bài hoàn thành quá một lần. Đây là ví dụ việc chọn cấu trúc dữ liệu có thể đơn giản hóa quy tắc nghiệp vụ và retry.

Các invariant cần bảo vệ:

- ID có ý nghĩa, không phải chuỗi trắng.
- Tổng số bài không âm, mỗi bài hoàn thành thuộc phạm vi khóa học.
- Không có hai phần tử trùng nhau trong tập.
- Caller không thể sửa snapshot qua alias mutable.
- Một phép tính chuyển trạng thái có thể tạo kết quả mới mà không phá trạng thái trước đó.

Những điều này **không tự được bảo đảm** khi đổi `class` thành `record`. Chúng phải được mã hóa bằng constructor, kiểu thành phần, ownership và phép biến đổi rõ ràng.

## 3. Class: linh hoạt nhưng cần xác định mutation

Một class Java thông thường:

~~~java
public class MutableProgress {
    private String learnerId;
    private int completedLessons;

    public MutableProgress(String learnerId, int completedLessons) {
        this.learnerId = learnerId;
        this.completedLessons = completedLessons;
    }

    public void increment() {
        completedLessons++;
    }

    public int completedLessons() {
        return completedLessons;
    }
}
~~~

Đây là class **mutable**. `increment()` thay đổi object đang tồn tại. Điều đó có thể phù hợp cho một entity với vòng đời và quyền sở hữu rõ, nhưng gây khó khăn nếu nhiều tác vụ cùng đọc hoặc retry một lệnh “tăng 1”.

Một cách thay thế là class bất biến:

~~~java
import java.util.Objects;

public final class ProgressCounts {
    private final String learnerId;
    private final int completedLessons;
    private final int totalLessons;

    public ProgressCounts(String learnerId,
                          int completedLessons,
                          int totalLessons) {
        this.learnerId = Objects.requireNonNull(
            learnerId, "learnerId"
        );
        if (learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is blank");
        }
        if (totalLessons < 0 ||
            completedLessons < 0 ||
            completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid counts");
        }
        this.completedLessons = completedLessons;
        this.totalLessons = totalLessons;
    }

    public String learnerId() { return learnerId; }
    public int completedLessons() { return completedLessons; }
    public int totalLessons() { return totalLessons; }

    public ProgressCounts withCompletedLessons(int next) {
        return new ProgressCounts(learnerId, next, totalLessons);
    }
}
~~~

- `final class` không cho subclass mở rộng cách triển khai.
- `private final` ngăn gán lại các field sau khi constructor hoàn tất.
- Constructor kiểm tra bất biến trước khi instance được sử dụng.
- Phương thức `withCompletedLessons` trả object mới thay vì sửa state cũ.

**Quan trọng:** `final` trên một tham chiếu không làm object mà tham chiếu đó trỏ tới bất biến sâu. Nếu field là `List`, `Map`, mảng hoặc object mutable, phải bảo vệ alias.

### 3.1. Khi nào class thường phù hợp?

Class hữu ích khi cần che giấu biểu diễn, constructor/factory phức tạp, vòng đời mutable có kiểm soát, identity semantics hoặc tương thích với framework yêu cầu constructor/proxy/getter/setter cụ thể.

Trong DOP, class **không bị cấm**. Vấn đề là có cần một object giữ trạng thái và hành vi thực sự, hay chỉ cần một giá trị dữ liệu rõ ràng để chuyển qua các phép xử lý?

## 4. Record: mô tả nhóm thành phần dữ liệu

Record là cách khai báo kiểu dữ liệu với một danh sách component cố định:

~~~java
public record ProgressCountsRecord(
    String learnerId,
    int completedLessons,
    int totalLessons
) {
    public ProgressCountsRecord {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("Invalid learnerId");
        }
        if (totalLessons < 0 ||
            completedLessons < 0 ||
            completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid counts");
        }
    }

    public int completionBps() {
        return totalLessons == 0 ? 0
            : (int) ((completedLessons * 10_000L +
                      totalLessons / 2) / totalLessons);
    }
}
~~~

Java tự tạo:

1. Field `private final` cho mỗi component.
2. Accessor tên đúng bằng component, ví dụ `completedLessons()`.
3. Canonical constructor tương ứng component nếu không tự khai báo.
4. `equals()`, `hashCode()` và `toString()` theo các component.

Record kế thừa `java.lang.Record`, **ngầm định final** và không thể kế thừa một superclass tùy ý. Record có thể `implements` interface và thêm method xử lý dữ liệu. Record vẫn là **reference object**; nó không tự động trở thành kiểu primitive hay “struct inline trong mảng” trên JVM.

### 4.1. Compact canonical constructor

~~~java
public record CourseKey(String courseId, String learnerId) {
    public CourseKey {
        if (courseId == null || courseId.isBlank() ||
            learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("Blank key");
        }
    }
}
~~~

Trong `public CourseKey { ... }`, ta có thể kiểm tra hoặc chuẩn hóa tham số component trước khi các field được gán ngầm ở cuối constructor. Không cần viết `this.courseId = courseId`. Constructor là nơi giữ bất biến, không phải chỗ ghi log hoặc tự gọi database.

### 4.2. Record cũng có phương thức dẫn xuất

~~~java
public record Range(int start, int endExclusive) {
    public Range {
        if (start < 0 || endExclusive < start) {
            throw new IllegalArgumentException("Invalid range");
        }
    }

    public int length() {
        return endExclusive - start;
    }

    public boolean contains(int index) {
        return index >= start && index < endExclusive;
    }
}
~~~

`length()` và `contains()` chỉ đọc giá trị đã có; record không cần chứa trạng thái cache mutable để thực hiện chúng.

## 5. Record bất biến nông, không tự động bất biến sâu

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeTags(List<String> tags) {}

List<String> source = new ArrayList<>();
source.add("java");
UnsafeTags value = new UnsafeTags(source);

source.add("simd");
// value.tags() bây giờ cũng có "simd".
~~~

Field `tags` là final, nhưng list được tham chiếu vẫn mutable. Với record lưu collection, cách xử lý phổ biến là **defensive copy**:

~~~java
import java.util.List;
import java.util.Objects;

public record CourseTags(String courseId, List<String> tags) {
    public CourseTags {
        Objects.requireNonNull(courseId, "courseId");
        if (courseId.isBlank()) {
            throw new IllegalArgumentException("Blank courseId");
        }
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

`List.copyOf` tạo một danh sách không thể sửa qua API của nó và bảo vệ snapshot khỏi những thay đổi của list nguồn mutable. Nó từ chối phần tử null. Nó không bảo đảm **deep copy** của các phần tử: với `List<MutableAddress>`, mỗi address vẫn có thể bị sửa qua alias. Với `List<String>`, phần tử `String` bất biến nên phù hợp.

### 5.1. Wrapper chỉ đọc và snapshot khác nhau

~~~java
List<String> mutable = new ArrayList<>(List.of("a"));
List<String> view = java.util.Collections.unmodifiableList(mutable);
List<String> snapshot = List.copyOf(mutable);

mutable.add("b");
// view có ["a", "b"]: wrapper còn nhìn thấy nguồn.
// snapshot có ["a"]: cấu trúc đã tách khỏi mutable source.
~~~

`List.copyOf` có thể tái sử dụng input khi nó là một danh sách bất biến phù hợp; không cam kết luôn phải cấp phát object mới. Điều cần bảo đảm là **không có writer làm thay đổi dữ liệu được quan sát**.

### 5.2. Cẩn thận với array

~~~java
record UnsafeBytes(byte[] payload) {}

byte[] bytes = {1, 2, 3};
UnsafeBytes b = new UnsafeBytes(bytes);
bytes[0] = 99;
// b.payload()[0] cũng đã thay đổi.
~~~

Một record chứa mảng còn có vấn đề về equality: `equals` mặc định của array so **tham chiếu**, không so nội dung từng phần tử. Hai mảng khác nhau có cùng bytes không tự được coi là bằng nhau khi nằm trong component record.

Khi cần “byte sequence theo giá trị”, nên dùng class/wrapper quản lý bản sao vào/ra và định nghĩa `equals/hashCode` theo nội dung (`Arrays.equals`, `Arrays.hashCode`), hoặc custom record có hợp đồng rõ. Không chỉ thêm `byte[]` vào record và cho rằng đã có value semantics.

## 6. Danh tính và bình đẳng: value object khác entity

~~~java
record Score(String learnerId, int points) {}

Score a = new Score("L7", 100);
Score b = new Score("L7", 100);
System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

Record có equality theo component. Trong class thông thường nếu không override `equals`, hai instance khác nhau không bằng nhau dù các field giống nhau.

| Câu hỏi | Value object | Entity |
|---|---|---|
| Tiêu chí bằng nhau | Các thành phần giá trị | ID/identity theo nghiệp vụ |
| Ví dụ | Tọa độ, khoảng thời gian, composite key | Học viên, khóa học, giao dịch |
| Cách dùng thường gặp | Record hoặc immutable class | Class quản lý vòng đời; record có thể biểu diễn snapshot |

Ví dụ `record LearnerSnapshot(String learnerId, String name)`: tên đổi thì snapshot mới không bằng snapshot cũ dù cùng ID học viên. Nếu nghiệp vụ cần biết “cùng học viên”, hãy so `learnerId` theo hợp đồng, không mặc định dùng equality của toàn snapshot.

### 6.1. Record làm composite key

~~~java
record ProgressKey(String courseId, String learnerId) {}

java.util.Map<ProgressKey, Integer> bpsByLearner =
    new java.util.HashMap<>();
bpsByLearner.put(new ProgressKey("C", "L"), 5000);
int bps = bpsByLearner.get(new ProgressKey("C", "L"));
// bps == 5000
~~~

Record có component bất biến là một lựa chọn tốt cho key của `Map`. Không dùng key có `hashCode` thay đổi sau khi đưa vào `HashMap`, vì lookup có thể không tìm thấy entry trước đó.

## 7. Sealed type: mô tả một tập biến thể hữu hạn

Một yêu cầu thay đổi tiến độ có thể thuộc đúng một trong ba kiểu:

~~~text
ProgressAction =
    CompleteLesson(lessonNumber: int)
  | ResetProgress()
  | ReplaceCompleted(lessonIds: Set<int>)
~~~

Đây là **sum type**: dữ liệu mang một trong các biến thể, mỗi biến thể có payload riêng. Java 17 có thể diễn đạt:

~~~java
import java.util.Set;

sealed interface ProgressAction
    permits CompleteLesson, ResetProgress, ReplaceCompleted {}

record CompleteLesson(int lessonNumber) implements ProgressAction {
    public CompleteLesson {
        if (lessonNumber <= 0) {
            throw new IllegalArgumentException("Invalid lesson number");
        }
    }
}

record ResetProgress() implements ProgressAction {}

record ReplaceCompleted(Set<Integer> lessonIds)
        implements ProgressAction {
    public ReplaceCompleted {
        lessonIds = Set.copyOf(lessonIds);
    }
}
~~~

Chỉ ba kiểu được phép **trực tiếp** triển khai `ProgressAction`. Không cần một kiểu chung chứa nhiều field nullable:

~~~java
record BadAction(
    String type, Integer lessonNumber, Set<Integer> lessonIds
) {}
~~~

Với `BadAction`, ta có thể vô tình tạo `type="reset"` nhưng vẫn có `lessonNumber=5`. Với sealed records, Reset không có payload, Complete có số bài, Replace có tập bài. Compiler bảo vệ **hình dạng** dữ liệu; constructor bảo vệ **miền giá trị**.

### 7.1. Các nhánh kế thừa phải công bố tiếp như thế nào?

Một class trực tiếp kế thừa/triển khai sealed type phải là:

- `final`: không cho subclass tiếp.
- `sealed`: cho phép một tập subclass tiếp theo được nêu rõ.
- `non-sealed`: mở lại khả năng được kế thừa tự do.

Record ngầm định final, nên phù hợp làm các nhánh cuối. Sealed interface có thể được class hoặc record triển khai. Một sealed class dùng `extends`; không cần mọi lựa chọn sealed đều phải là interface.

Với named module, permitted direct subclass phải ở **cùng module**. Với unnamed module, chúng phải ở **cùng package**. Sealed làm rõ **hợp đồng mở rộng**; không dùng nó nếu hệ thống thực sự cần plugin tùy ý định nghĩa subtype ở nơi khác.

## 8. Enum, record, class, sealed: bốn vai trò khác nhau

| Tình huống | Biểu diễn nên cân nhắc | Lý do |
|---|---|---|
| Trạng thái chỉ có một tên, không có payload riêng | `enum` | `NEW`, `RUNNING`, `DONE` |
| Nhóm field luôn xuất hiện cùng nhau | `record` | `ProgressKey(courseId, learnerId)` |
| Snapshot giá trị cần validation | Record + defensive copy hoặc immutable class | Hợp đồng dữ liệu tường minh |
| Entity có identity và vòng đời mutable rõ | Class | Che giấu mutation và invariant |
| Nhiều biến thể với payload khác nhau | Sealed interface + records | Complete/Reset/Replace |
| Kiểu được bên ngoài tùy ý mở rộng | Interface mở | Tránh giới hạn plugin bởi sealed |
| Một tập biến thể đóng, xử lý hết mọi nhánh | Sealed + pattern switch Java 21 | Compiler có thể kiểm tra exhaustiveness |

Enum cũng có thể chứa field/method, nhưng các enum constants là những instance cố định. Khi mỗi yêu cầu cần payload khác nhau, sealed records diễn đạt rõ hơn việc nhồi tất cả payload vào một kiểu có tag và field tùy chọn.

### 8.1. Product type và sum type

- **Product type:** một giá trị gồm đồng thời nhiều component, ví dụ `CourseKey(courseId, learnerId)`.
- **Sum type:** một trong nhiều trường hợp, ví dụ `CompleteLesson | ResetProgress | ReplaceCompleted`.

Sealed record hierarchy là **tổng của các kiểu tích**. Nó giúp hạn chế những trạng thái sai do tổ hợp field tùy chọn, nhưng không thay thế kiểm tra bounds, null, uniqueness và logic nghiệp vụ.

## 9. Xử lý từng biến thể trong Java 17 và Java 21

Java 17 có **pattern matching cho `instanceof`** chính thức:

~~~java
static String describe(ProgressAction action) {
    if (action instanceof CompleteLesson done) {
        return "Complete lesson " + done.lessonNumber();
    }
    if (action instanceof ResetProgress) {
        return "Reset";
    }
    if (action instanceof ReplaceCompleted replacement) {
        return "Replace " + replacement.lessonIds().size() + " IDs";
    }
    throw new IllegalStateException("Unhandled action");
}
~~~

`instanceof` giúp kiểm tra kiểu và lấy biến đã ép kiểu. Nhưng chuỗi `if/else` trong Java 17 **không được compiler tự chứng minh đầy đủ** như pattern `switch` ở Java 21; nhánh báo lỗi cuối vẫn hữu ích.

### 9.1. Pattern matching switch trong Java 21

~~~java
static String describe21(ProgressAction action) {
    return switch (action) {
        case CompleteLesson done ->
            "Complete lesson " + done.lessonNumber();
        case ResetProgress ignored ->
            "Reset";
        case ReplaceCompleted replacement ->
            "Replace " + replacement.lessonIds().size() + " IDs";
    };
}
~~~

Với sealed hierarchy ba nhánh cuối, compiler Java 21 có thể kiểm tra **exhaustiveness** của `switch`. Thêm một subtype mới mà không cập nhật switch sẽ gây lỗi biên dịch ở nơi đòi hỏi đủ trường hợp. Không thêm `default` chỉ để che thông báo nếu mục tiêu là phát hiện nhánh mới.

**Phiên bản:** Java 17 có phiên bản preview của pattern switch; code `describe21` trên dùng tính năng Java 21 chính thức, **không tương thích `javac --release 17`**. Đừng trộn các đoạn Java 17 và Java 21 vào cùng một file nếu target dự án là Java 17.

### 9.2. Compile-time exhaustive không thay thế schema evolution

Client/API có thể gửi dữ liệu discriminator từ phiên bản mới hơn. Sealed hierarchy chỉ giới hạn kiểu Java được biên dịch, không tự biết cách parse JSON lạ. Khi thay đổi tập biến thể, cần version hóa protocol và kiểm thử khả năng tương thích khi các dịch vụ/binary có version khác nhau.

## 10. Kết hợp record và sealed type trong phép biến đổi

~~~text
                    ProgressState (record)
                  / ID, total, completed \
                             |
                  apply(state, action)
                             |
    ProgressAction (sealed interface, biến thể record)
               /           |             \
    CompleteLesson    ResetProgress   ReplaceCompleted
               \           |             /
                             v
                ProgressState mới (record)
~~~

**Luồng dữ liệu:** đầu vào gồm state và action; đầu ra là **state mới**. Phép `apply` không tự đọc database, không gửi email và không sửa state ban đầu.

Ưu điểm:

- Test chỉ cần tạo đầu vào và so đầu ra.
- Replay action với phiên bản quy tắc đã biết.
- Chia sẻ state ổn định cho nhiều reader.
- Thay đổi storage/transport mà không sửa phép tính nghiệp vụ.
- Khi batch nhiều entity, có thể tách phần compute và phần write.

**Giới hạn:** pure transition không tự giải quyết hai writer cùng cập nhật một learner. Ghi DB vẫn cần version, transaction hoặc cơ chế tuần tự hóa theo khóa.

## 11. Ví dụ Java 17 tự chứa: chuyển trạng thái tiến độ

Ví dụ sau dùng một top-level class tên `ProgressDemo`, trong đó chứa các nested record và sealed interface. Đây là cách gói ví dụ vào một tệp; dự án thật có thể tách kiểu ra những tệp khác nhau miễn tuân theo quy tắc package/module của sealed.

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ProgressDemo {

    public sealed interface Action
        permits CompleteLesson, ResetProgress, ReplaceCompleted {}

    public record CompleteLesson(int lessonNumber) implements Action {
        public CompleteLesson {
            if (lessonNumber <= 0) {
                throw new IllegalArgumentException("lessonNumber <= 0");
            }
        }
    }

    public record ResetProgress() implements Action {}

    public record ReplaceCompleted(Set<Integer> lessonIds)
        implements Action {
        public ReplaceCompleted {
            lessonIds = Set.copyOf(
                Objects.requireNonNull(lessonIds, "lessonIds")
            );
        }
    }

    // State theo giá trị, component Set được copy ở biên.
    public record State(
        String courseId,
        String learnerId,
        int totalLessons,
        Set<Integer> completedIds
    ) {
        public State {
            Objects.requireNonNull(courseId, "courseId");
            Objects.requireNonNull(learnerId, "learnerId");
            if (courseId.isBlank() || learnerId.isBlank()) {
                throw new IllegalArgumentException("Blank ID");
            }
            if (totalLessons < 0) {
                throw new IllegalArgumentException("Negative total");
            }
            completedIds = Set.copyOf(
                Objects.requireNonNull(completedIds, "completedIds")
            );
            for (int id : completedIds) {
                if (id < 1 || id > totalLessons) {
                    throw new IllegalArgumentException("Out-of-range lesson");
                }
            }
        }

        public int completedCount() {
            return completedIds.size();
        }

        public int completionBps() {
            if (totalLessons == 0) return 0;
            return (int) (
                (completedCount() * 10_000L + totalLessons / 2)
                / totalLessons
            );
        }
    }

    // Phép biến đổi thuần: không thay đổi State/Action đầu vào.
    public static State apply(State current, Action action) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(action, "action");

        if (action instanceof CompleteLesson done) {
            if (done.lessonNumber() > current.totalLessons()) {
                throw new IllegalArgumentException("Lesson not in course");
            }
            if (current.completedIds().contains(done.lessonNumber())) {
                return current; // Replay không cộng trùng.
            }
            Set<Integer> next = new HashSet<>(current.completedIds());
            next.add(done.lessonNumber());
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), next
            );
        }

        if (action instanceof ResetProgress) {
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), Set.of()
            );
        }

        if (action instanceof ReplaceCompleted replacement) {
            return new State(
                current.courseId(), current.learnerId(),
                current.totalLessons(), replacement.lessonIds()
            );
        }

        throw new IllegalStateException("Unhandled Action");
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Set<Integer> external = new HashSet<>();
        external.add(1);
        State s0 = new State("course-42", "learner-7", 4, external);

        // Alias mutable ngoài không sửa được State.
        external.add(2);
        check(s0.completedCount() == 1, "Defensive copy failed");

        State s1 = apply(s0, new CompleteLesson(3));
        check(s0.completedCount() == 1, "Old snapshot changed");
        check(s1.completedCount() == 2, "Wrong count");
        check(s1.completionBps() == 5000, "Wrong BPS");

        State replay = apply(s1, new CompleteLesson(3));
        check(replay.equals(s1), "Replay not idempotent");

        State reset = apply(s1, new ResetProgress());
        check(reset.completedCount() == 0, "Reset failed");

        State replaced = apply(
            reset, new ReplaceCompleted(Set.of(1, 2, 3, 4))
        );
        check(replaced.completionBps() == 10000, "Replace failed");

        System.out.println("PASS; completionBps=" +
                           replaced.completionBps());
    }
}
~~~

Biên dịch bằng JDK 17 hoặc bản cao hơn có hỗ trợ target 17:

~~~bash
javac --release 17 ProgressDemo.java
java ProgressDemo
~~~

Kết quả mong đợi:

~~~text
PASS; completionBps=10000
~~~

### 11.1. Vì sao ví dụ này gắn với DOP?

- `State` và các `Action` là **dữ liệu có kiểu**. Chúng không tự gọi repository, mạng, file hay clock.
- `Set.copyOf` tại constructor bảo vệ snapshot khỏi các thay đổi trong set mutable do caller giữ. Vì phần tử là `Integer` bất biến, đường công khai này không lộ một mutable element.
- `apply` sử dụng một `HashSet` mutable **cục bộ** khi thêm bài rồi đưa kết quả vào `State` mới; mutation có phạm vi rõ, không rò ra ngoài.
- Cùng action `CompleteLesson(3)` chạy lại trên state đã có bài 3 không cộng trùng. Nhưng action **không giao hoán** tùy ý: `ResetProgress` trước hay sau `CompleteLesson` cho kết quả khác.
- `State.completedIds()` không có thứ tự duyệt được hứa. Khi cần JSON/log/checksum xác định, hãy tạo danh sách sorted IDs trước khi serialize.

### 11.2. Invariant được kiểm ở lớp nào?

`CompleteLesson` biết `lessonNumber > 0` ngay tại lúc tạo action, nhưng chưa biết `totalLessons` của course. Vì vậy:

- **Constructor action:** kiểm các invariant chỉ cần payload của action.
- **Constructor state:** kiểm invariant chỉ cần các component của state.
- **Transition:** kiểm những ràng buộc liên quan cả state và action, ví dụ bài yêu cầu phải nằm trong khóa học.
- **Boundary/service:** kiểm phân quyền, tenant, nguồn state đúng phiên bản và quyền cập nhật.

Không ép một constructor phải gọi database chỉ để xác nhận khóa học tồn tại. Làm vậy khiến việc xây data object phụ thuộc I/O và khó tái lập trong test.

### 11.3. Ranh giới đồng thời chưa được giải quyết

Nếu hai request đọc cùng state `version 7` rồi tạo hai state mới, một bản có thể ghi đè bản kia khi lưu. Tính thuần của `apply` **không tự cung cấp isolation**. Layer ghi cần optimistic locking, CAS theo phiên bản, transaction hoặc serialize action theo `(courseId, learnerId)`.

Khi muốn audit/replay, action có thể cần `actionId`, `actorId`, `expectedVersion` và `occurredAt` như **dữ liệu đầu vào** có quy tắc rõ. Không gọi `Instant.now()` bên trong phép chuyển trạng thái nếu mục tiêu là replay có thể tái lập.

## 12. Biên I/O: DTO không tự trở thành dữ liệu domain hợp lệ

Một API nhận JSON, file hoặc hàng database cần xử lý nguồn **không tin cậy**:

~~~text
HTTP / JSON / Database
          |
          v
  Raw DTO / input record
          |
          v
 Validate schema + normalize + authorization
          |
          v
 Domain record / sealed action
          |
          v
 Pure transition / batch compute
          |
          v
 Result snapshot
          |
          v
 Repository / event / external API
~~~

Ví dụ:

~~~java
public record CompleteLessonRequest(
    String courseId,
    String learnerId,
    int lessonNumber
) {}
~~~

Record này biểu diễn hình dạng request. Nhưng service vẫn phải kiểm tra:

1. Caller có quyền sửa tiến độ learner/course đó không?
2. Learner và course có tồn tại và thuộc tenant được phép không?
3. `lessonNumber` có nằm trong chương trình học không?
4. State được đọc là phiên bản nào? Ghi có điều kiện ra sao?
5. Khi retry cùng request, làm sao tránh tác dụng phụ trùng?

Record làm rõ **hình dạng dữ liệu** chứ không thay thế phân quyền, ràng buộc database hoặc transaction.

### 12.1. Dữ liệu sealed qua JSON cần discriminator

Ví dụ:

~~~json
{ "type": "completeLesson", "lessonNumber": 3 }
~~~

~~~json
{ "type": "resetProgress" }
~~~

Khi decode JSON thành sealed type, parser cần giới hạn giá trị `type`, kiểm tra trường bắt buộc và xử lý các field/biến thể không hiểu theo chính sách version. Sealed trong Java **không tự tạo discriminator** và không tự làm JSON parser an toàn.

Nhiều thư viện serialization hỗ trợ record và polymorphism theo phiên bản/cấu hình cụ thể; không mặc định mọi framework biết serialize/deserialize sealed hierarchy với đúng schema. Hãy kiểm chứng thư viện và phiên bản thực tế.

## 13. Tại sao một class nhiều field tùy chọn dễ sai?

Một thiết kế thường thấy:

~~~java
class ActionWithFlags {
    String type;
    Integer lessonNumber;
    Set<Integer> replacement;
    boolean reset;
    String error;
}
~~~

Nó chấp nhận nhiều tổ hợp không có nghĩa: `reset=true` nhưng `replacement!=null`, `type="complete"` nhưng `lessonNumber=null`, hoặc cùng lúc mang hai hành động.

Sealed records biểu diễn:

~~~text
CompleteLesson(lessonNumber)
ResetProgress()
ReplaceCompleted(lessonIds)
~~~

Mỗi biến thể chỉ mang các component phù hợp. Compiler ngăn `replacement.lessonNumber()` vì kiểu `ReplaceCompleted` không hề có accessor đó. Tuy nhiên, **constructor vẫn phải kiểm tra giá trị** để từ chối số âm, null hoặc tập ID không hợp lệ.

### 13.1. Hành vi trong object hay biến đổi trên data?

Một thiết kế truyền thống có thể để action gọi:

~~~text
action.execute(repository, clock, mutableState, network)
~~~

Một thiết kế thiên về dữ liệu có thể dùng:

~~~text
nextState = apply(currentState, action)
~~~

Ưu điểm của cách thứ hai là action chỉ chứa facts, còn phép xử lý có đầu vào/đầu ra rõ và không cần mocking database để test. Nhưng không nên đánh đồng “hàm nằm ngoài record” với hiệu năng tự động cao hơn: JVM có inlining, devirtualization và tối ưu khác. Đây trước hết là quyết định về **hợp đồng và khả năng suy luận**.

## 14. Chọn class, record, sealed theo trách nhiệm

| Câu hỏi thiết kế | Lựa chọn phù hợp để bắt đầu |
|---|---|
| Chỉ cần nhóm vài giá trị có cùng hình dạng? | Record |
| Cần composite key cho Map? | Record với component bất biến |
| Cần snapshot immutable và method dẫn xuất? | Record có defensive copy hoặc immutable class |
| Cần che giấu biểu diễn nội bộ/constructor phức tạp? | Final class, factory/builder khi cần |
| Cần entity mutable có vòng đời và identity? | Class với phương thức mutation có kiểm soát |
| Cần ba loại action có payload khác nhau? | Sealed interface + records |
| Chỉ có vài trạng thái không có payload? | Enum |
| Cần third-party triển khai subtype không hạn chế? | Interface không sealed |
| Cần exhaustive handling trong pattern switch? | Sealed + Java 21 switch |
| Cần xử lý hàng triệu số nguyên liên tục? | Primitive arrays/columnar data; không mặc định List<Record> |

**Chúng không loại trừ nhau:** API input có thể là record; nghiệp vụ dùng sealed action; application service là class; kernel xử lý số liệu nóng dùng `int[]`/`float[]`; writer kết quả là repository tách riêng.

## 15. Class và record không quyết định bố trí bộ nhớ JVM

Một hiểu nhầm dễ gặp: “record giống struct C, nên `List<ParticleRecord>` chắc chắn là một mảng byte liền nhau”. Điều đó **không được bảo đảm**.

~~~java
record Particle(float x, float y, float vx, float vy) {}

java.util.List<Particle> particles =
    new java.util.ArrayList<>();

particles.add(new Particle(1.0f, 2.0f, 0.5f, 1.0f));
particles.add(new Particle(3.0f, 4.0f, 0.5f, 2.0f));
~~~

Một `ArrayList<Particle>` lưu **tham chiếu đến object**, không lưu inline tất cả các component float dưới dạng mảng struct primitive liên tục do ngôn ngữ hứa hẹn. Những object có thể được JVM bố trí khác nhau tùy GC, kích thước heap và lịch cấp phát.

~~~text
ArrayList<Particle>:
  element refs: [ref A, ref B, ref C]
                    |      |      |
                    v      v      v
                 ObjectA ObjectB ObjectC
                 x,y,vx,vy ...

Primitive SoA:
  x:  [x0, x1, x2, x3, ...]
  y:  [y0, y1, y2, y3, ...]
  vx: [v0, v1, v2, v3, ...]
  vy: [v0, v1, v2, v3, ...]
~~~

### 15.1. Tham chiếu, header và GC

Khi có hàng triệu instance nhỏ:

- Mỗi object có thể mang header, alignment/padding và chi phí quản lý heap.
- Một mảng object chứa tham chiếu, và dữ liệu thực có thể đòi thêm lần theo tham chiếu.
- Cấp phát/chết đi nhiều object có thể tăng GC work.
- Tính cục bộ bộ nhớ phụ thuộc cách object nằm trong heap và mẫu truy cập.

Không thể suy ra chính xác số byte hoặc tốc độ từ khai báo record; chúng phụ thuộc JVM, GC, compressed oops, layout thực tế, JIT và kích thước dữ liệu.

### 15.2. JVM có thể tối ưu allocation

HotSpot và các JVM khác có thể dùng **escape analysis**, inlining, scalar replacement hoặc tối ưu khác để loại bỏ một số allocation. Không nên tuyên bố “mỗi `new Record` luôn phải tạo một object heap còn sống đến GC”. Nhưng cũng **không được dựa vào** việc JIT chắc chắn loại hết allocation ở đường code thực tế.

Muốn kết luận về footprint/throughput, hãy dùng profiler, allocation metrics, GC logs và benchmark trên JVM mục tiêu.

## 16. Khi cần quét nhiều phần tử: AoS và SoA trong Java

Giả sử kernel cần cập nhật `x[i] += vx[i] * dt` cho hàng triệu particle. Có hai kiểu tổ chức:

### 16.1. Dạng object theo hàng

~~~java
record Particle(float x, float y, float vx, float vy) {}

static java.util.List<Particle> updateRows(
        java.util.List<Particle> source, float dt) {
    java.util.ArrayList<Particle> next =
        new java.util.ArrayList<>(source.size());

    for (Particle p : source) {
        next.add(new Particle(
            p.x() + p.vx() * dt,
            p.y() + p.vy() * dt,
            p.vx(),
            p.vy()
        ));
    }
    return java.util.List.copyOf(next);
}
~~~

Cách này trả một snapshot object mới theo từng hàng, dễ hiểu khi dữ liệu ít hoặc API xử lý trọn record. Nhưng với hàng triệu particle, nó có thể cấp phát nhiều instance mới và tăng GC; cần đo trên JVM thật.

### 16.2. Dạng cột primitive

~~~java
public final class ParticleColumns {
    private final float[] x;
    private final float[] y;
    private final float[] vx;
    private final float[] vy;

    public ParticleColumns(float[] x, float[] y,
                           float[] vx, float[] vy) {
        if (x == null || y == null || vx == null || vy == null ||
            x.length != y.length ||
            x.length != vx.length ||
            x.length != vy.length) {
            throw new IllegalArgumentException("Invalid columns");
        }
        this.x = x.clone();
        this.y = y.clone();
        this.vx = vx.clone();
        this.vy = vy.clone();
    }

    public int size() { return x.length; }

    // Mutation có chủ đích bên trong một owner.
    public void advanceInPlace(float dt) {
        if (!Float.isFinite(dt)) {
            throw new IllegalArgumentException("Invalid dt");
        }
        for (int i = 0; i < x.length; i++) {
            x[i] += vx[i] * dt;
            y[i] += vy[i] * dt;
        }
    }

    // Không lộ backing array mutable cho caller.
    public float[] snapshotX() {
        return x.clone();
    }
}
~~~

Ở đây bốn `float[]` lưu các giá trị cùng trường liên tiếp. Kernel có thể hưởng lợi từ locality và auto-vectorization khi điều kiện phù hợp.

**Nhưng `ParticleColumns` là class mutable có chủ đích**, không phải snapshot immutable. Không dùng cùng instance này cho nhiều writer không đồng bộ. Việc clone input giúp ngăn caller sửa data bên dưới class, còn `snapshotX()` clone để không lộ quyền ghi ra ngoài.

### 16.3. Nếu cần snapshot bất biến, không nhất thiết bỏ layout theo cột

Có thể tách:

~~~text
Raw incoming rows
      |
      v
Mutable batch builder (owned by one stage)
      |
      v
Column buffers finalized (read-only by contract)
      |
      +--> parallel read-only compute
      |
      v
New output buffers / immutable result snapshot
~~~

Tách **quyền sở hữu trong giai đoạn tạo** và **quyền đọc sau publish** là ý tưởng DOP, độc lập việc component record hay primitive arrays. Nếu xử lý nóng cần mutation tại chỗ và chỉ một worker sở hữu, mutable buffers có kiểm soát cũng là lựa chọn đúng.

### 16.4. AoS và SoA không có người thắng tuyệt đối

| Workload | Dự đoán cần kiểm chứng |
|---|---|
| Hiển thị toàn bộ thông tin của một học viên | Object/record theo hàng có thể thuận tiện |
| Quét 10 triệu `completionBps` | `int[]` liên tục thường phù hợp hơn object-per-value |
| Cập nhật mọi field của một particle | AoS và SoA đều là ứng viên |
| Lọc theo cờ rồi chỉ tính hai cột | SoA có thể giảm tải trường không dùng |
| Tra cứu ID ngẫu nhiên | Chi phí hash/index và cache miss có thể chi phối |
| Chuyển JSON → SoA → JSON chỉ một lần | Conversion có thể lớn hơn lợi ích kernel |

Record và sealed là công cụ **hợp đồng logic**. AoS/SoA là quyết định **bố trí vật lý**. Không nhầm hai tầng này.

## 17. Tính bất biến và xử lý đồng thời trên JVM

Một record có các component bất biến thực sự, được khởi tạo xong và **công bố an toàn**, thường thích hợp để nhiều thread cùng đọc. Nhưng:

- `private final` không bảo đảm toàn bộ object graph bất biến nếu field trỏ đến collection/array mutable.
- An toàn chia sẻ phải xét cả **publication** và vòng đời object theo Java Memory Model.
- Writer không được tiếp tục sửa object lồng sau khi publish dưới danh nghĩa “snapshot”.
- Hai reader cùng dùng `State` có thể không cần khóa từng field, nhưng nếu cập nhật state phải dùng version, lock/CAS hoặc single-owner phù hợp.

### 17.1. Ví dụ mất cập nhật dù mọi record đều immutable

~~~text
Shared State version 4: completed = {1}

Worker A đọc v4 -> nextA = {1, 2}
Worker B đọc v4 -> nextB = {1, 3}

Nếu chỉ ghi "last writer wins":
  ghi nextA rồi ghi nextB -> mất bài 2.
~~~

Đây là **lost update** ở mức nghiệp vụ, không phải lỗi vì record mutable. Cần cơ chế ghi có điều kiện:

~~~text
UPDATE ... WHERE key = ? AND version = 4
  SET new_state = ..., version = 5

Nếu affectedRows = 0:
  đọc state mới, đánh giá lại action, thử theo chính sách.
~~~

Các thao tác read-modify-write lên một state cũng có thể được chuyển tới worker sở hữu khóa đó (key ownership), hoặc thực thi trong transaction thích hợp.

### 17.2. Snapshot version phải đồng bộ với index

Nếu ứng dụng giữ `List<State>` cùng một `Map<ProgressKey, rowIndex>`, việc compact/sort list thay đổi chỉ số vật lý. Publish list version mới nhưng để map version cũ sẽ dẫn đến lookup sai, dù từng State là record bất biến. Hãy publish **dữ liệu và index cùng phiên bản** hoặc xây index mới trước khi phát hành snapshot.

## 18. Sealed type trong batch processing và xử lý theo dữ liệu

Một batch có thể chứa nhiều action khác nhau:

~~~text
actions:
  CompleteLesson(1)
  CompleteLesson(2)
  ResetProgress()
  CompleteLesson(3)
~~~

Với các action có **cùng learner**, thứ tự thường có ý nghĩa. Ví dụ Reset trước hay sau Complete cho state khác nhau. Vì vậy không thể chỉ chia tất cả action ra nhiều worker mà vẫn giữ ngữ nghĩa.

### 18.1. Chia theo khóa thay vì chia tùy ý theo vị trí

Khi mỗi learner/course có state riêng:

1. Nhóm action theo `ProgressKey(courseId, learnerId)`.
2. Trong mỗi nhóm, xử lý theo thứ tự sự kiện đã xác định.
3. Các nhóm **khác khóa và độc lập** có thể chạy song song.
4. Mỗi worker tạo result cho các khóa mình sở hữu.
5. Writer dùng version và idempotency để commit kết quả bền vững.

Điều này kết hợp **record key**, **sealed action**, **pure transition** và **data ownership** thành một pipeline tường minh.

### 18.2. Sealed dispatch có chi phí, nhưng cần đo đúng việc

Một kernel đọc hàng triệu số thực liên tiếp không nên tạo `CompleteLesson` record cho **từng phép cộng số học** nếu điều đó chỉ tạo object trung gian. Nhưng trong domain pipeline nhận action từ API, record action có thể giúp validation và audit.

JIT có thể inline hoặc devirtualize các đường dispatch nhưng phụ thuộc profile thực tế. Nếu performance quan trọng, tách:

- Layer nhận/kiểm tra action có kiểu.
- Layer chuyển dữ liệu cần tính thành cột/buffer phù hợp.
- Kernel quét dữ liệu liên tục theo lô.
- Layer đóng gói/ghi kết quả.

Đừng loại bỏ một hợp đồng rõ ràng để tối ưu một đường code chưa được profiler xác nhận là bottleneck.

## 19. Tương thích framework, serialization và version hóa schema

### 19.1. ORM/JPA

Một số quy tắc/thư viện ORM yêu cầu entity có constructor không tham số, cho phép proxy/subclass, và quản lý field mutable theo vòng đời persistence. Record (`final`, component field final) thường **không phải kiểu entity JPA truyền thống thay thế trực tiếp**.

Một thiết kế thực dụng:

~~~text
Persistence entity (class, theo contract ORM)
                  |
          validate / map
                  |
Domain record / sealed action
                  |
          pure processing
                  |
Result DTO / repository update
~~~

Không cần để mọi tầng dùng một kiểu Java duy nhất. Tách DTO, domain data và ORM entity có thể giảm sự phụ thuộc vào persistence mechanism.

### 19.2. JSON/serialization

Record có các component và canonical constructor nên được nhiều thư viện hiện đại hỗ trợ, **nhưng hỗ trợ cụ thể phụ thuộc phiên bản và cấu hình**. Những vấn đề cần xác định:

- Tên field trong JSON có khớp tên component không?
- Missing field khác null hay được đổi về cùng một giá trị?
- Record constructor có được gọi để bảo vệ invariant không?
- Khi thêm/xóa/đổi tên component, client cũ sẽ đọc ra sao?
- Sealed subtype được phân biệt qua discriminator nào và cách từ chối loại lạ?

Nếu record triển khai Java Serializable, quy tắc serialization/deserialization còn có cơ chế riêng của record; không tự suy rằng binary Java serialization là giao thức lâu dài thích hợp để gửi dữ liệu giữa các service.

### 19.3. Version hóa một record

Thay:

~~~java
record ProgressV1(String learnerId, int completedCount) {}
~~~

bằng:

~~~java
record ProgressV2(
    String learnerId, int completedCount, int totalLessons
) {}
~~~

có thể yêu cầu cập nhật constructor call, mapper, serializer, event schema, dữ liệu lưu và test. Record không tạo default parameter như một số ngôn ngữ khác.

Khi module có nhiều consumer, hãy dùng versioned DTO, converter hoặc schema evolution rõ ràng. Không đổi public record component một cách tùy tiện rồi hy vọng mọi binary và JSON payload cũ đều tự tương thích.

## 20. Bảo vệ bất biến giữa kiểu dữ liệu và dịch vụ

Một lỗi phổ biến là “record đã được validate” nhưng dữ liệu vẫn sai ở bối cảnh mới. Ví dụ `CompleteLesson(9)` hợp lệ về payload (`9 > 0`) nhưng **không hợp lệ** với course chỉ có tám bài. Vì thế kiểm tra cần nhiều lớp:

| Lớp | Điều kiểm tra | Ví dụ |
|---|---|---|
| Java type/compiler | Kiểu thành phần và nhánh hợp lệ | `Action` chỉ có 3 direct subtype |
| Record/class constructor | Invariant nội tại của một giá trị | ID không blank, total không âm |
| Pure transition | Invariant liên hệ state–action | Lesson ID trong course |
| Application service | Quy tắc sử dụng/identity/permission | Learner thuộc đúng tenant |
| Database writer | Đồng thời, uniqueness và phiên bản | CAS version, unique key |
| Serializer/schema | Tương thích khi qua hệ thống khác | Discriminator, null/missing |

### 20.1. Không nên tin dữ liệu chỉ vì có kiểu record

Constructor record có thể được gọi với dữ liệu đã parse nhưng sai miền giá trị; nếu constructor không validate thì record vẫn được tạo. Thậm chí record đã hợp lệ ban đầu nhưng có component mutable không được copy, nó có thể bị thay đổi sau.

Do đó, **một record tốt không chỉ có tên component đúng; nó còn cần bất biến và ownership rõ**, và một service tốt không được nhầm kiểu Java với xác thực quyền truy cập.

## 21. Đo hiệu năng class, record và columnar data cho công bằng

Một so sánh kiểu biểu diễn cần bắt đầu từ **cùng workload và cùng kết quả**. Nếu phiên bản record tạo một snapshot mới ở mọi bước, còn phiên bản class sửa tại chỗ, phép đo đang so cả **ngữ nghĩa tạo bản mới và mutation**, không chỉ từ khóa `record` và `class`.

### 21.1. Ba workload tiêu biểu

| Workload | Mục đích | Điều phải giữ giống nhau |
|---|---|---|
| **W1:** tạo và kiểm tra N trạng thái | Chi phí allocation, constructor và validation | Cùng dữ liệu/độ dài, cùng invariant |
| **W2:** quét N phần tử để tính tổng điểm | Locality, cache, GC, throughput | Cùng số hàng, trường được đọc, kết quả |
| **W3:** tra cứu tiến độ theo ID | Hash/lookup, indirection, object footprint | Cùng ID, tỷ lệ hit/miss, khóa và index |

Đặt ít nhất ba phương án:

1. `List<ProgressCountsRecord>` với record.
2. `List<ProgressCounts>` với immutable class tương đương, nếu muốn so tác động của cách biểu diễn object.
3. Cột primitive `int[] completed`, `int[] total` và một index ID phù hợp, nếu muốn so **layout dữ liệu**.

Đừng lấy W2 của primitive columns nhưng bỏ thời gian tạo columns, rồi so với W1 của record và kết luận phương án nào nhanh hơn end-to-end. Hãy đo riêng **xây dữ liệu**, **kernel**, **index**, **chuyển đổi đầu ra** và **toàn pipeline**.

### 21.2. Đo trên JVM cần lưu ý JIT và GC

JVM có thể warm-up, biên dịch JIT, inline, loại allocation qua escape analysis, thu gom rác và tối ưu vòng lặp. Một phép đo một lần bằng `System.nanoTime()` quanh 100 phần tử rất dễ đo sai.

Thực hành nên:

- Dùng benchmark harness được thiết kế cho JVM, ví dụ **JMH**, khi cần so kernel nhỏ.
- Warm-up đủ và chạy nhiều lần đo độc lập.
- Sử dụng kết quả để ngăn JIT loại bỏ công việc.
- Ghi phiên bản JDK/JVM, GC, heap flags, CPU, kích thước dữ liệu và số thread.
- Đo throughput/latency cùng allocation rate, GC pauses và peak heap.
- Thử working set vừa cache và vượt LLC; thử nhiều kích thước `N`.
- Đọc profiler hoặc allocation report trước khi kết luận chi phí của record/class.

JMH có cơ chế giúp giảm sai số microbenchmark, nhưng nó cũng không thay thế **end-to-end benchmark** trong ứng dụng có I/O, serialization và đồng bộ.

### 21.3. Kết quả không được suy đoán trước

| Chỉ số | Immutable class | Record | Primitive columns |
|---|---|---|---|
| Thời gian xây N hàng | Đo thực tế | Đo thực tế | Đo thực tế |
| Thời gian quét W2 | Đo thực tế | Đo thực tế | Đo thực tế |
| Latency lookup W3 | Đo thực tế | Đo thực tế | Đo thực tế |
| Tổng byte cấp phát | Đo thực tế | Đo thực tế | Đo thực tế |
| GC pressure | Đo thực tế | Đo thực tế | Đo thực tế |
| Chi phí chuyển về API DTO | Đo thực tế | Đo thực tế | Đo thực tế |
| Tính đúng kết quả | PASS/FAIL | PASS/FAIL | PASS/FAIL |

**Không tự tuyên bố record nhẹ hơn class hoặc SoA nhanh hơn mọi kiểu object.** Record giúp giảm boilerplate và làm rõ dữ liệu; hiệu năng phụ thuộc bố trí, mẫu truy cập và JVM.

## 22. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng record rồi gọi nó là immutable sâu | Collection/mảng lồng vẫn đổi | Defensive copy và kiểm soát element mutability |
| Nghĩ `final List` nghĩa là list không đổi | Chỉ ngăn gán lại reference | `List.copyOf` hoặc wrapper/ownership phù hợp |
| Dùng `Collections.unmodifiableList` làm snapshot | Mutable source vẫn làm view đổi | Tách khỏi mutable source |
| Record chứa `byte[]` làm Map key | Array equality/hash dựa tham chiếu; dữ liệu bị sửa | Wrapper với content equality và defensive copy |
| Class entity không override equality nhưng cần value semantics | Hai instance giá trị giống nhau được coi khác | Chọn record hoặc định nghĩa equals/hash rõ |
| Dùng record snapshot để so “cùng entity” | Một field đổi khiến snapshot khác | So identity ID theo nghiệp vụ |
| Sealed branch không có constructor validation | Trạng thái ngoài miền vẫn được tạo | Validate tại constructor và transition |
| Dùng class có tag và hàng loạt payload nullable | Nhiều trạng thái vô nghĩa | Sealed hierarchy với payload theo biến thể |
| Cố dùng sealed cho API plugin mở | Bên ngoài không thêm implementor trực tiếp | Giữ interface mở hoặc đặt ranh giới extension rõ |
| Trộn Java 21 pattern switch vào build Java 17 | Không biên dịch theo target | Dùng `instanceof` Java 17 hoặc nâng target |
| Dùng `default` trong exhaustive switch khắp nơi | Che việc thiếu case mới | Để compiler báo các nhánh chưa xử lý khi phù hợp |
| Cho action tự gọi DB/clock/network | Khó kiểm thử, replay và retry | Đưa phụ thuộc thành input; tách I/O |
| Dùng `List<Record>` rồi coi như mảng struct liên tục | Dự đoán sai cache/locality | Profile object graph hoặc dùng primitive arrays |
| Cho rằng mỗi record bắt buộc tồn tại riêng trên heap | Bỏ qua tối ưu JIT | Đo allocation/JIT trên runtime mục tiêu |
| Dùng primitive array nhưng trả trực tiếp accessor mutable | Rò quyền ghi, snapshot không ổn định | Clone/view có ownership hoặc đóng gói |
| Hai writer đọc cùng state rồi cùng ghi | Lost update dù record immutable | CAS version, transaction, key ownership |
| Serializer nhận type string bất kỳ | Unknown variant/schema lỗi hoặc không an toàn | Discriminator allowlist và version policy |
| Đổi public record component không quản lý version | Client/binary/JSON cũ không tương thích | DTO versioned và converter |
| Chỉ đo tốc độ compute, không đo conversion/GC | Chọn layout tối ưu sai | So cùng workload và end-to-end |

## 23. Quy trình thiết kế biểu diễn dữ liệu cho một chức năng Java

**Bước 1 — Viết dữ liệu logic.** Những field nào luôn xuất hiện cùng nhau, ID nào xác định danh tính, giá trị nào được phép null, miền số và quan hệ giữa các field?

**Bước 2 — Xác định vòng đời.** Đây là input DTO, domain snapshot, entity mutable, action/event hay buffer xử lý nóng? Có cần nhiều reader dùng chung không?

**Bước 3 — Chọn công cụ biểu diễn.** Record cho nhóm giá trị có hình dạng ổn định; class khi cần che giấu/kiểm soát lifecycle; sealed khi tập biến thể được đóng và payload khác nhau.

**Bước 4 — Bảo vệ bất biến.** Constructor kiểm kiểu/miền và copy mutable components; transition kiểm invariant liên hệ state–action.

**Bước 5 — Viết phép xử lý tường minh.** Ưu tiên hàm nhận state/action và trả result; không trộn I/O hoặc ambient state vào constructor hay kernel.

**Bước 6 — Đặt ranh giới I/O.** Validate JSON/DB trước khi tạo domain data; xử lý authorization, version, transaction và idempotency ở tầng phù hợp.

**Bước 7 — Kiểm tra concurrency.** Ai sở hữu data, ai được ghi, snapshot được publish thế nào, có stale index hoặc lost update không?

**Bước 8 — Xác định đường nóng.** Nếu phải quét nhiều triệu phần tử, hãy đo khả năng dùng primitive arrays/SoA/batch thay vì mặc định dùng object-per-record trong kernel.

**Bước 9 — Kiểm thử và benchmark.** Test null, rỗng, giá trị biên, alias, mọi sealed variant, JSON version, concurrency, conversion và heap/GC với workload đại diện.

**Bước 10 — Chọn theo mục tiêu thật.** Dễ hiểu, tính đúng, tương thích API, memory và throughput là các tiêu chí đồng thời; không có một từ khóa Java nào tối ưu mọi thứ.

## 24. Bài tập thực hành

### Bài tập A — Chuyển một class DTO thành record

Cho class có ba field `courseId`, `learnerId`, `completedLessons`, constructor, getter, `equals`, `hashCode` và `toString`. Chuyển sang record tương đương và bổ sung validation cho ID, counter.

**Tiêu chí đạt:** record công bố đúng ba component; ID rỗng, count âm bị từ chối; biết sự khác biệt getter `getX()` và record accessor `x()` có thể ảnh hưởng framework/client.

### Bài tập B — Defensive copy và aliasing

Tạo `record LessonTags(List<String> tags)`. Truyền vào một `ArrayList`, tạo record, rồi sửa list gốc. Viết bản record an toàn với `List.copyOf` và test `UnsupportedOperationException` khi thử sửa list từ accessor.

**Tiêu chí đạt:** record không đổi khi list nguồn bị thêm phần tử; giải thích vì sao `List.copyOf` chưa bảo vệ `List<MutableObject>` sâu.

### Bài tập C — Array equality

Tạo hai `record Data(byte[] bytes)` từ hai mảng khác nhau nhưng cùng nội dung. So `equals/hashCode`. Sau đó thiết kế wrapper có content equality và defensive copy ở cả constructor/accessor.

**Tiêu chí đạt:** không dùng default array equality như content equality; hash giữ ổn định khi caller sửa mảng ban đầu.

### Bài tập D — Sealed action có thêm biến thể

Bổ sung action `UncompleteLesson(int lessonNumber)` vào ví dụ `ProgressDemo`. Cập nhật `permits` và `apply`. Yêu cầu action đã hoàn thành nhưng bị bỏ đánh dấu tạo state mới; action chưa có trong tập trả state không đổi.

**Tiêu chí đạt:** không dùng field nullable chung; constructor từ chối ID âm/0; state cũ không bị sửa; xử lý được replay.

### Bài tập E — Java 17 và Java 21

Viết `describe` cho tất cả biến thể action bằng `instanceof` của Java 17. Nếu có JDK 21, viết lại bằng pattern matching `switch` exhaustive, thêm một subtype và quan sát phản hồi biên dịch khi thiếu case.

**Tiêu chí đạt:** phân biệt tính năng chính thức theo phiên bản; không dùng Java 21 switch trong project target Java 17 mà không nâng cấu hình.

### Bài tập F — Snapshot và ghi có điều kiện

Hai worker cùng đọc tiến độ version 7. Worker A đánh dấu bài 2, worker B đánh dấu bài 3. Thiết kế cách cập nhật database có `WHERE version = 7`, cách xử lý khi một worker ghi trước và cách replay an toàn.

**Tiêu chí đạt:** không có lost update; record immutable không bị hiểu nhầm là thay thế transaction.

### Bài tập G — So class, record và SoA

Tạo một triệu cặp `completedLessons` và `totalLessons`. Biểu diễn lần lượt bằng immutable class, record và hai mảng `int[]`. Tính tổng bài hoàn thành, rồi đo thời gian xây, thời gian quét, cấp phát bộ nhớ, GC và chi phí xuất JSON (nếu có).

**Tiêu chí đạt:** ba phương án tính đúng cùng kết quả; số đo có JDK/CPU/heap config, nhiều lượt và phân biệt kernel với end-to-end; không bịa speedup.

### Bài tập H — Thiết kế hợp đồng API có phiên bản

Hệ thống đang nhận `{"type":"completeLesson","lessonNumber":3}`. Phiên bản mới thêm `"markModuleComplete"` và trường `moduleId`. Hãy thiết kế sealed variant, phiên bản DTO, chính sách từ chối client lạ và test compatibility.

**Tiêu chí đạt:** chỉ biến thể được phép mới được decode; không bỏ qua unknown type thành hành động mặc định; công bố cách nâng phiên bản.

## 25. Checklist tự đánh giá

- [ ] Phân biệt class mutable, immutable class, record, sealed interface/class và enum.
- [ ] Biết record là reference object, không mặc định là struct inline trong mảng.
- [ ] Biết record sinh accessor, canonical constructor, equals, hashCode và toString.
- [ ] Dùng compact constructor để bảo vệ invariant của component.
- [ ] Không nhầm final field với deep immutability.
- [ ] Dùng `List.copyOf` hoặc defensive copy phù hợp khi có mutable collection.
- [ ] Nhận diện mảng làm component có thể rò alias và dùng reference equality.
- [ ] Phân biệt equality của value snapshot và identity của entity.
- [ ] Dùng record composite key với component có hash ổn định.
- [ ] Hiểu sealed giới hạn **direct** subclasses và lựa chọn final/sealed/non-sealed.
- [ ] Dùng sealed records để mô tả các biến thể có payload khác nhau.
- [ ] Biết Java 17 `instanceof` khác Java 21 exhaustive pattern switch.
- [ ] Không cho rằng sealed type tự bảo đảm validation hoặc JSON discriminator.
- [ ] Tách action dữ liệu khỏi phép xử lý và tác dụng phụ lưu trữ.
- [ ] Biết nơi kiểm invariant payload, state, transition, quyền và transaction.
- [ ] Hiểu immutable snapshot không tự giải quyết hai writer cùng lúc.
- [ ] Biết khác biệt giữa `List<Record>` và primitive arrays/SoA về bố trí.
- [ ] Đo JVM GC/allocation và conversion trước khi tuyên bố layout nhanh.
- [ ] Có test null/biên/alias/biến thể/phiên bản/đồng thời.
- [ ] Chọn thiết kế theo hợp đồng và workload, không theo khẩu hiệu “record luôn tốt hơn class”.

## Kết luận

**Class, record và sealed type** trả lời ba nhóm câu hỏi khác nhau. Class cung cấp cơ chế che giấu biểu diễn, identity và vòng đời; record làm rõ một nhóm thành phần giá trị; sealed type làm rõ tập biến thể hợp lệ của dữ liệu. Kết hợp chúng, ta có thể biểu diễn **snapshot bất biến, action có kiểu và phép biến đổi thuần** mà vẫn giữ tầng I/O, giao dịch và cập nhật đồng thời ở ranh giới riêng.

Trên JVM, **biểu diễn logic không đồng nghĩa với bố trí vật lý**. Record không tự biến `List<Record>` thành một mảng struct liên tục, và class cũng không ngăn sử dụng primitive arrays, cache-friendly SoA hay xử lý theo lô. Hãy bảo vệ bất biến và quyền sở hữu trước, kiểm tra kết quả, đo trên workload thực, rồi chọn cấu trúc vừa dễ hiểu vừa đáp ứng mục tiêu bộ nhớ và hiệu năng.
