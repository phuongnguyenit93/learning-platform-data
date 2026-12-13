# Giảm đối tượng tạm trong chuỗi chuyển đổi

## 1. Vấn đề: dữ liệu đi qua quá nhiều lớp trung gian

Trong **Data Oriented Programming (DOP)**, dữ liệu nên có hợp đồng rõ ràng, phép xử lý nên được tách khỏi lưu trữ và trạng thái biến đổi nên có quyền sở hữu dễ theo dõi. Khi triển khai một chuỗi chuyển đổi dữ liệu, ta dễ tạo ra nhiều **đối tượng tạm (temporary objects)**: một danh sách sau mỗi bước lọc, một DTO cho mỗi bước chuẩn hóa, một record trung gian sau khi tính, rồi cuối cùng lại tạo object để ghi kết quả.

Ví dụ, một dịch vụ học tập nhận hàng trăm nghìn tiến độ học viên và cần xuất trạng thái hoàn thành. Một pipeline có thể được viết:

~~~text
Input rows
   |
   +-- filter(active) ---------> List<RawProgress>
   |
   +-- validate/map -----------> List<VerifiedProgress>
   |
   +-- compute/map ------------> List<ScoredProgress>
   |
   +-- output/map -------------> List<ProgressProjection>
   |
   v
Write / serialize
~~~

Nếu mỗi bước **materialize** (biến thành cấu trúc lưu sẵn) toàn bộ kết quả, hệ thống có thể giữ nhiều mảng tham chiếu và nhiều object sống cùng lúc. Hậu quả có thể là:

- Tốc độ cấp phát cao, gây áp lực lên bộ nhớ cấp phát và **garbage collector (GC)**.
- Đỉnh sử dụng heap lớn, nhất là khi các danh sách trung gian cùng còn sống.
- Nhiều lần quét dữ liệu, đọc/ghi bộ nhớ và cache line không cần thiết.
- Tham chiếu tản mác tới object khiến CPU khó tận dụng tính cục bộ.
- Dễ quên ranh giới kiểm tra dữ liệu, ownership và thời điểm có thể giải phóng buffer.

Nhưng **không nên xóa mọi object trung gian bằng mọi giá**. Một số bản sao cần thiết để bảo vệ bất biến, ngăn alias, cách ly transaction hoặc lưu snapshot phục vụ rollback. Bài toán đúng là:

> Giảm những đối tượng và lần materialize **không tạo giá trị cho hợp đồng dữ liệu hoặc workload**, trong khi vẫn giữ nguyên ngữ nghĩa và tính an toàn.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **object tạm**, collection trung gian, buffer kết quả và dữ liệu cần tồn tại lâu dài.
2. Nhận diện cấp phát ẩn trong `map`, `filter`, `flatMap`, `collect`, boxing, DTO mapping và serialization.
3. Hiểu khác biệt giữa **lazy pipeline** và chuỗi pipeline liên tục materialize.
4. Viết một phép biến đổi có **một lượt duyệt** mà vẫn giữ đúng thứ tự lọc, validation, công thức và output.
5. Chọn preallocation, scratch buffer, stream theo batch, zero-copy view hoặc object pooling khi có căn cứ.
6. Giải thích chi phí GC, peak heap, escape analysis, cache locality và memory bandwidth.
7. Thiết kế benchmark trên JVM, kiểm tra kết quả trước khi kết luận phiên bản nào nhanh.

Ví dụ chính dùng **Java 17** và một mô hình tiến độ học viên. Những nguyên tắc cũng áp dụng cho TypeScript/JavaScript, Go, C++ và pipeline dữ liệu có bố trí theo cột, nhưng cơ chế GC/JIT cụ thể thay đổi theo runtime.

## 2. Đối tượng tạm là gì và chi phí nào thực sự tồn tại?

Một object tạm là giá trị được tạo để hỗ trợ một bước xử lý nhưng thường không cần sống sau bước đó. Ví dụ:

~~~java
record VerifiedProgress(String learnerId, int completed, int total) {}

VerifiedProgress verified =
    new VerifiedProgress("learner-7", 6, 8);
~~~

Nếu chỉ cần tính tỷ lệ ngay sau khi kiểm tra rồi không dùng `verified` nữa, object này có thể là một trung gian không cần thiết. Tuy nhiên, object không phải “lỗi” tự thân: nó có thể giúp phân biệt dữ liệu **đã xác thực** với dữ liệu thô, giúp debug hoặc bảo vệ một ranh giới bất biến.

### 2.1. Ba loại chi phí cần tách

| Chi phí | Xảy ra khi nào? | Cách nhận biết |
|---|---|---|
| **Allocation** | Tạo object, array, collection, wrapper hoặc buffer mới | Allocation rate, bytes allocated/op, allocation profiler |
| **Retention** | Object/buffer vẫn còn được tham chiếu nên GC chưa thu hồi | Live heap, heap dump, retained size, peak RSS |
| **Data movement** | Copy trường, array, bytes, serialize, thay đổi bố trí | CPU time, memory bandwidth, cache misses |

Giảm số object `new` không bảo đảm giảm tổng thời gian. Nếu thay một object nhỏ bằng phép copy mảng lớn hoặc một bản đồ tra cứu đắt hơn, tổng chi phí vẫn có thể tăng.

### 2.2. Đối tượng tạm, object kết quả và “allocation hữu ích”

~~~text
Input object ---------------------> tồn tại để nhận dữ liệu
  |
  +-- VerifiedDTO (tạm) ---------> có thể loại bỏ nếu không cần lưu
  |
  +-- ScoredDTO (tạm) -----------> có thể tính trực tiếp vào output
  |
  '-- Projection (kết quả) -------> cần giữ để ghi hoặc xuất API
~~~

Nếu API phải trả một projection độc lập cho từng học viên, tạo output có thể là **yêu cầu hợp đồng**, không phải allocation thừa. Điều nên tối ưu trước là những đối tượng bị tạo rồi bỏ đi giữa input và output.

Đặc biệt, **immutable snapshot** đôi khi phải copy dữ liệu để ngăn caller thay đổi backing buffer. Đừng thay defensive copy bằng một view mutable chỉ để giảm allocation nếu điều đó phá tính nhất quán.

## 3. Phân biệt chuỗi Stream lười và chuỗi danh sách được materialize

Trong Java, biểu thức:

~~~java
List<String> names = rows.stream()
    .filter(Row::active)
    .map(Row::learnerId)
    .toList();
~~~

không tự tạo một `List` ở mỗi `filter` và `map`. Những phép biến đổi trung gian của Stream thường **lazy**, được thực thi khi terminal operation như `toList()` chạy.

Ngược lại:

~~~java
List<Row> active = rows.stream()
    .filter(Row::active)
    .toList();

List<String> ids = active.stream()
    .map(Row::learnerId)
    .toList();
~~~

thực sự **materialize hai danh sách** và đi qua dữ liệu ở hai chuỗi terminal operations riêng biệt.

### 3.1. Các trường hợp thường tạo trung gian

- Gọi `toList()`, `collect(toList())`, `toArray()` sau nhiều bước.
- `map` tạo `new VerifiedDto(...)`, `new ScoredDto(...)` ở mỗi phần tử.
- `flatMap` xây một collection/Stream con cho mỗi hàng trong một số cách triển khai.
- `groupingBy`, `toMap` hoặc `distinct` cần lưu trạng thái hỗ trợ theo ngữ nghĩa.
- `sorted` thường cần thu thập/sắp xếp trước khi phát dữ liệu tiếp.
- `Optional`, stream wrappers hoặc lambda/capture có thể tạo object, tùy runtime và JIT.
- Chuyển `int` thành `Integer`/`List<Integer>` có thể tạo boxing và cấu trúc tham chiếu thay vì lưu số nguyên liên tục.

**Không khẳng định mọi `Stream.map` đều cấp phát một object cho mỗi hàng.** Điều đó phụ thuộc hàm mapping: trả một field đã tồn tại khác với tạo một record mới. JVM còn có thể tối ưu một số allocation.

### 3.2. Một Stream liên tục có phải giải pháp tối ưu luôn không?

Không. Stream có thể giúp code diễn đạt rõ dữ liệu đầu vào/đầu ra, nhưng cũng có overhead pipeline, iterator/spliterator, call, lambda hoặc các operation stateful. Một vòng `for` trực tiếp có thể đơn giản hơn cho kernel nóng, nhưng compiler/JIT có thể tối ưu Stream rất tốt trong một số trường hợp.

Hãy so **cùng một công việc** và đo trên JDK/CPU thật. Mục tiêu không phải chọn phe “Stream xấu, for tốt”; mục tiêu là biết **đâu là nơi bắt buộc materialize và đâu là nơi có thể xử lý theo dòng**.

## 4. Ví dụ xuyên suốt: tính projection tiến độ học viên

Nguồn dữ liệu có:

~~~text
RawProgress
  courseId         : String
  learnerId        : String
  completedLessons : int
  totalLessons     : int
  active           : boolean
  sourceVersion    : int

Output: ProgressProjection
  courseId, learnerId, completionBps, state, sourceVersion
~~~

Đặt hợp đồng cụ thể:

1. Bỏ qua các hàng `active=false`; hàng inactive không tham gia validation nghiệp vụ của phép projection này.
2. **Không** bỏ qua phần tử `null` trong danh sách nguồn; gặp `null` thì báo lỗi.
3. Với hàng active, cả hai ID không được `null` hoặc toàn ký tự trắng; độ dài ID tối đa 128 ký tự Java (UTF-16 code units trong phép kiểm `length()`).
4. `totalLessons >= 0`, `0 <= completedLessons <= totalLessons` và `sourceVersion >= 0`.
5. `totalLessons=0` có `completionBps=0` và trạng thái `NOT_STARTED`.
6. Tỷ lệ được làm tròn thành **basis points**: 10.000 tương đương 100%.
7. Chỉ tạo output cho hàng active, giữ **thứ tự tương đối theo danh sách nguồn**.
8. Output được trả về qua `List` không cho phép thay đổi; mỗi `ProgressProjection` là record có thành phần bất biến.

Ví dụ:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "active": true,
  "sourceVersion": 4
}
~~~

Kết quả:

~~~text
ProgressProjection(
    courseId = "course-42",
    learnerId = "learner-7",
    completionBps = 7500,
    state = IN_PROGRESS,
    sourceVersion = 4
)
~~~

**Không tự chuẩn hóa ID** bằng cách trim/lowercase khi chưa có quy tắc nghiệp vụ. Hai mã định danh khác nhau có thể bị gộp nhầm nếu việc “chuẩn hóa” làm mất thông tin.

## 5. Phiên bản nhiều lượt: an toàn nhưng dễ tạo nhiều trung gian

Giả sử dùng ba kiểu record để biểu diễn các bước:

~~~text
Input list
    |
    v
activeList:    List<RawProgress>
    |
    v
verifiedList:  List<VerifiedProgress>
    |
    v
scoredList:    List<ScoredProgress>
    |
    v
resultList:    List<ProgressProjection>
~~~

Mỗi `toList()` tạo một collection kết quả riêng về mặt ngữ nghĩa; `VerifiedProgress` và `ScoredProgress` là các giá trị được khởi tạo cho hàng active. Có thể có:

- Thêm **ba cấu trúc danh sách trung gian** ngoài output (active, verified, scored).
- Thêm **hai kiểu object trung gian trên mỗi hàng active**.
- Nhiều lần quét những tham chiếu đã materialize.

Đó là **chi phí tiềm năng**, không phải khẳng định chính xác số allocation runtime: JIT có thể loại một số object, và implementation của `toList()` không bị buộc phải dùng một kiểu collection hay số lần copy cụ thể.

### 5.1. Tại sao vẫn có thể dùng dạng này?

Từng stage có output type riêng giúp:

- Ghi test độc lập cho validation/normalization.
- Tạm giữ dữ liệu đã kiểm tra để chia cho nhiều consumer.
- Dễ quan sát dữ liệu đầu ra của mỗi bước khi debugging.
- Có checkpoint/snapshot đúng ranh giới khi nhiệm vụ có thể retry.

Nếu cùng `VerifiedProgress` được dùng bởi ba pipeline khác nhau, vật liệu hóa nó một lần có thể **giảm** tổng công việc, không phải tăng. Vấn đề cần giải quyết là **có cần giữ toàn bộ intermediate cho workload này không**.

## 6. Phiên bản một lượt: kiểm tra, tính và tạo output đúng nơi

Thay vì dựng các danh sách trung gian, ta có thể đi qua nguồn **một lần**:

~~~text
input row
   |
   +-- kiểm tra null
   +-- kiểm tra active
   +-- validate các trường của hàng active
   +-- tính completionBps và state
   '-- thêm đúng một ProgressProjection vào output
~~~

Lợi ích kỳ vọng:

- Không cần collection active/verified/scored tồn tại cùng lúc.
- Không cần tạo `VerifiedProgress` và `ScoredProgress` chỉ để chuyển ngay sang record khác.
- Hạn chế số lần đi qua bộ nhớ và giữ trạng thái cục bộ trong biến scalar.
- Dễ xác định thời điểm tạo output và phạm vi sống của dữ liệu tạm.

Tuy nhiên **gộp vòng lặp (loop fusion) phải giữ thứ tự ngữ nghĩa**. Nếu phiên bản đầu kiểm tra tất cả hàng trước rồi mới ghi, còn phiên bản mới ghi từng hàng ngay khi thấy, một lỗi ở cuối có thể để lại **partial side effects**. Vì vậy ví dụ chỉ xây output trong bộ nhớ, không ghi database/email ngay trong loop. Nếu validation all-or-nothing là hợp đồng bắt buộc ở mức toàn batch, hãy validate toàn bộ trước khi publish, hoặc giữ staging result chưa công bố.

### 6.1. Một lượt xử lý không đồng nghĩa cần một hàm khổng lồ

Giảm object trung gian không bắt buộc nhồi toàn bộ business logic vào cùng một phương thức. Có thể giữ:

- Hàm `validateIds(...)`, `validateCounts(...)` trả `void`/kết quả lỗi có kiểu.
- Hàm `toBasisPoints(...)` nhận các giá trị nguyên và trả nguyên.
- Hàm `deriveStatus(...)` trả enum.
- Hàm `processOne(...)` tạo đúng **output record** nếu cần.

Những helper đó có thể được JIT inline. Đích đến là **ranh giới trách nhiệm rõ và ít allocation thừa**, không phải loại bỏ tên hàm, type safety hay testability.

## 7. Ví dụ Java 17 đầy đủ: so hai pipeline tương đương

Đoạn code này minh họa hai cách biểu diễn **cùng một phép xử lý**. Nó là phép kiểm tra correctness, chưa phải benchmark JMH.

### 7.1. Mã nguồn

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class TransformChainDemo {
    enum State { NOT_STARTED, IN_PROGRESS, COMPLETED }

    record RawProgress(
        String courseId,
        String learnerId,
        int completedLessons,
        int totalLessons,
        boolean active,
        int sourceVersion
    ) {}

    record VerifiedProgress(
        String courseId, String learnerId,
        int completed, int total, int version
    ) {}

    record ScoredProgress(
        String courseId, String learnerId,
        int bps, State state, int version
    ) {}

    record ProgressProjection(
        String courseId, String learnerId,
        int completionBps, State state, int sourceVersion
    ) {}

    static boolean active(RawProgress row) {
        return Objects.requireNonNull(row, "row").active();
    }

    static String checkedId(String id, String field) {
        if (id == null || id.isBlank() || id.length() > 128) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return id; // Không đổi danh tính.
    }

    static void validateCounts(int completed, int total, int version) {
        if (total < 0 || completed < 0 ||
            completed > total || version < 0) {
            throw new IllegalArgumentException("Invalid counts/version");
        }
    }

    static VerifiedProgress verify(RawProgress row) {
        String course = checkedId(row.courseId(), "courseId");
        String learner = checkedId(row.learnerId(), "learnerId");
        validateCounts(row.completedLessons(), row.totalLessons(),
                       row.sourceVersion());
        return new VerifiedProgress(
            course, learner, row.completedLessons(),
            row.totalLessons(), row.sourceVersion()
        );
    }

    static int basisPoints(int completed, int total) {
        if (total == 0) return 0;
        // Dùng long trước khi nhân để tránh tràn int.
        return (int) ((completed * 10_000L + total / 2L) / total);
    }

    static State stateOf(int completed, int total) {
        if (completed == 0) return State.NOT_STARTED;
        return completed == total ? State.COMPLETED : State.IN_PROGRESS;
    }

    static ScoredProgress score(VerifiedProgress row) {
        return new ScoredProgress(
            row.courseId(), row.learnerId(),
            basisPoints(row.completed(), row.total()),
            stateOf(row.completed(), row.total()),
            row.version()
        );
    }

    // Phiên bản 1: materialize ở ranh giới từng bước.
    static List<ProgressProjection> materialized(
            List<RawProgress> input) {
        List<RawProgress> activeRows = input.stream()
            .filter(TransformChainDemo::active)
            .toList();
        List<VerifiedProgress> verified = activeRows.stream()
            .map(TransformChainDemo::verify)
            .toList();
        List<ScoredProgress> scored = verified.stream()
            .map(TransformChainDemo::score)
            .toList();
        return scored.stream()
            .map(r -> new ProgressProjection(
                r.courseId(), r.learnerId(),
                r.bps(), r.state(), r.version()))
            .toList();
    }

    // Phiên bản 2: chỉ tạo projection, không giữ DTO trung gian.
    static List<ProgressProjection> fused(
            List<RawProgress> input) {
        ArrayList<ProgressProjection> output = new ArrayList<>();
        for (RawProgress raw : input) {
            RawProgress row = Objects.requireNonNull(raw, "row");
            if (!row.active()) continue;

            String course = checkedId(row.courseId(), "courseId");
            String learner = checkedId(row.learnerId(), "learnerId");
            int completed = row.completedLessons();
            int total = row.totalLessons();
            int version = row.sourceVersion();
            validateCounts(completed, total, version);

            output.add(new ProgressProjection(
                course, learner,
                basisPoints(completed, total),
                stateOf(completed, total),
                version
            ));
        }
        // Trả danh sách không sửa được và không lộ builder.
        return List.copyOf(output);
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<RawProgress> input = List.of(
            new RawProgress("C", "L1", 0, 8, true, 1),
            new RawProgress("C", "L2", 3, 8, false, 2),
            new RawProgress("C", "L3", 6, 8, true, 3),
            new RawProgress("C", "L4", 8, 8, true, 4),
            new RawProgress("C", "L5", 0, 0, true, 5)
        );

        List<ProgressProjection> a = materialized(input);
        List<ProgressProjection> b = fused(input);
        check(a.equals(b), "Different output");
        check(a.size() == 4, "Unexpected row count");
        check(a.get(1).completionBps() == 7500, "Wrong BPS");
        check(a.get(3).state() == State.NOT_STARTED, "Wrong zero-total");

        try {
            fused(List.of(new RawProgress(
                "C", "L6", 9, 8, true, 0
            )));
            throw new AssertionError("Invalid row accepted");
        } catch (IllegalArgumentException expected) {
            // Kỳ vọng dữ liệu active sai bị từ chối.
        }

        System.out.println("PASS; projections=" + b.size());
    }
}
~~~

Chạy với JDK 17 trở lên:

~~~bash
javac --release 17 TransformChainDemo.java
java TransformChainDemo
~~~

Đầu ra mong đợi:

~~~text
PASS; projections=4
~~~

### 7.2. Điều gì thực sự thay đổi?

| Đặc điểm | `materialized` | `fused` |
|---|---|---|
| Hợp đồng lọc/validation | Chỉ validate hàng active | Giữ nguyên |
| Thứ tự output | Theo thứ tự hàng active | Giữ nguyên |
| Intermediate lists có ý nghĩa chương trình | `activeRows`, `verified`, `scored` | Không |
| Record trung gian theo hàng | `VerifiedProgress`, `ScoredProgress` | Không |
| Record output | Có, mỗi hàng active một `ProgressProjection` | Có, tương tự |
| Danh sách kết quả có thể sửa qua API? | Không (`Stream.toList()`) | Không (`List.copyOf`) |
| Quyền ghi DB/network | Không có | Không có |

`fused` vẫn tạo một `ArrayList` builder và một kết quả `List.copyOf`. Đây là chủ ý bảo vệ output khỏi việc lộ builder mutable; trong đường nóng, có thể cân nhắc giao ownership của list nội bộ theo hợp đồng khác, nhưng không được thay đổi tính bất biến API một cách tùy tiện.

### 7.3. Những điều không nên suy ra từ ví dụ

- Không biết chính xác mỗi bản sẽ tạo bao nhiêu **heap allocation** sau JIT tối ưu. Source có `new` không có nghĩa object luôn escape và còn sống trên heap.
- Không biết bên nào nhanh hơn nếu chưa dùng benchmark đúng cách.
- Không bảo đảm chênh lệch lớn nếu dataset nhỏ vừa cache.
- Không tính JSON decode, DB write hoặc serializer trong ví dụ.
- Việc gộp loop không tự động tạo SIMD, đặc biệt khi output là record object có nhiều thao tác cấp phát.

**Đừng tối ưu để đẹp bảng số object trong mã nguồn mà bỏ qua tính đúng đắn và chi phí end-to-end.**

## 8. Giữ ranh giới logic mà không giữ toàn bộ giá trị trung gian

Không phải mọi phép chuyển đổi cần có collection kết quả riêng:

~~~text
Các trách nhiệm:
  validate(row)
  normalize(row)
  compute(facts)
  makeProjection(result)

Cách thực thi:
  for each row:
      facts = validated scalar values
      result = computed scalar values
      output.add(projection)
~~~

Ở đây ta tách **trách nhiệm** bằng helper hoặc interface, nhưng không bắt buộc mọi stage tạo một object mới. Một trong những ý tưởng quan trọng của DOP là **hợp đồng dữ liệu tồn tại độc lập với số lượt materialize**.

### 8.1. Khi một kiểu trung gian vẫn có giá trị

Hãy giữ `VerifiedProgress` (hoặc một dạng facts có kiểu tương đương) khi:

- Nhiều phép xử lý khác nhau tái dùng dữ liệu đã validate.
- Cần bàn giao sang thread/process với hợp đồng bất biến rõ.
- Cần lưu snapshot/checkpoint của giai đoạn đó.
- Cần phân tích lỗi và đối soát dữ liệu đầu vào.
- Việc thêm type làm giảm nguy cơ sử dụng dữ liệu chưa kiểm tra trong nhiều code path.

Tối ưu hợp lý có thể là **materialize một lần ở ranh giới quan trọng**, rồi xử lý các phép tính nội bộ theo batch, chứ không gộp tất cả về một vòng lặp không thể kiểm thử.

## 9. Fusion không được đổi thứ tự validation hoặc side effect

Giả sử yêu cầu là **mọi hàng active phải hợp lệ trước khi ghi một hàng nào**. Nếu một pipeline:

~~~text
load batch -> validate all -> compute all -> transaction write
~~~

được đổi thành:

~~~text
for each row:
   validate row
   compute row
   write row immediately
~~~

thì khi hàng thứ 999 sai, 998 hàng trước có thể đã được ghi. Đây là **thay đổi tính nguyên tử**, không chỉ là tối ưu allocation.

Để tối ưu nhưng giữ đúng hợp đồng, có thể:

1. **Validate pass** toàn batch, sau đó compute+write vào staging; ranh giới publish là transaction/manifest.
2. **Fusion vào output staging** nhưng không publish output đến khi tất cả validation và compute thành công.
3. Dùng **quarantine** có ID ổn định nếu được phép bỏ qua hàng lỗi, và commit trạng thái quarantine cùng checkpoint.
4. Giữ chunk đủ nhỏ để hoàn tất một transaction rồi mới xử lý chunk tiếp theo.

Fusion còn có thể thay đổi thứ tự exceptions, logging hoặc thời điểm resource được đóng. Khi những quan sát này là một phần của hợp đồng, cần kiểm tra trước khi gộp.

### 9.1. Kết quả có phụ thuộc thứ tự không?

Các phép toán kiểu `map` độc lập theo hàng thường phù hợp xử lý một lượt. Nhưng:

- `sort` cần biết nhiều phần tử và có thể buộc materialize.
- `groupBy` cần giữ state theo key.
- `topK` cần giữ ít nhất một tập ứng viên.
- `distinct` cần bộ nhớ hỗ trợ phát hiện trùng, trừ khi input đã có tính chất đặc biệt.
- `prefixSum` cần giá trị tích lũy và thứ tự.
- `window` cần dữ liệu từ nhiều hàng lân cận.

Đừng gọi mọi bộ nhớ lưu trạng thái của phép toán là “đối tượng tạm không cần thiết”. Đó đôi khi là **chi phí thiết yếu của ngữ nghĩa**.

## 10. Preallocation: giảm mở rộng mảng và copy lại

`ArrayList` dùng một mảng bên trong có capacity. Khi thêm vượt capacity, implementation có thể phải cấp một mảng lớn hơn và copy các tham chiếu đã có. Nếu biết kích thước output, có thể pre-size:

~~~java
ArrayList<ProgressProjection> output =
    new ArrayList<>(expectedOutputCount);
~~~

Nhưng có hai trường hợp khác nhau:

| Dữ liệu đầu vào | Có thể biết output size? | Phương án |
|---|---|---|
| Không lọc, mỗi input sinh đúng một output | Có: bằng `N` | Đặt capacity khoảng `N` |
| Lọc theo active nhưng tỷ lệ chưa biết | Không biết chắc | Dùng capacity ước lượng hoặc grow |
| Đã có bitmap/count active | Có thể tính trước | Đếm trước rồi pre-size, **tính chi phí pass đếm** |
| Input không có giới hạn byte/row | Không | Bounded batches thay vì cấp phát khổng lồ |

Preallocation giảm số lần grow/copy trong một số workload, nhưng **overallocate** khiến peak heap và GC tăng, đặc biệt khi 95% hàng bị lọc. Tính tổng thời gian và peak memory; đừng dùng `new ArrayList<>(input.size())` máy móc khi output thường chỉ chiếm 1%.

### 10.1. Reserve capacity không giống tạo phần tử

Trong Java, `new ArrayList<>(capacity)` dành capacity để thêm phần tử. Nó không tự tạo `capacity` output records, và `size()` ban đầu vẫn bằng 0.

Ngược lại, `Collections.nCopies` tạo một list có số phần tử logic định sẵn, không phải API thay thế capacity cho builder. Khi lập trình thêm output bằng `add`, cần hiểu sự khác biệt này.

## 11. Boxing, unboxing và wrapper objects trong đường xử lý nóng

Java generic collection thường lưu **tham chiếu đến object**, không lưu trực tiếp giá trị primitive. Khi biến một triệu `int` thành `List<Integer>`, ta phải xét:

- Một cấu trúc lưu nhiều tham chiếu.
- Các wrapper `Integer` hoặc cache wrapper tùy giá trị và cách boxing.
- Các lần dereference thay vì một mảng `int[]` liên tục.
- Khả năng JIT tối ưu một số bước boxing/unboxing trong phạm vi cụ thể.

Ví dụ:

~~~java
// Biểu diễn có thể tạo boxing và dùng nhiều tham chiếu.
java.util.List<Integer> scores = new java.util.ArrayList<>();
for (int i = 0; i < n; i++) {
    scores.add(i);
}

// Biểu diễn primitive liên tục.
int[] primitiveScores = new int[n];
for (int i = 0; i < n; i++) {
    primitiveScores[i] = i;
}
~~~

Đừng cố ước lượng “một wrapper mỗi giá trị” chỉ từ mã nguồn: `Integer.valueOf` có cache cho một số giá trị, và escape analysis/JIT có thể tối ưu một số object. Nhưng khi dữ liệu phải **sống lâu trong một List**, wrapper và tham chiếu có thể là gánh nặng đáng kể.

### 11.1. Primitive streams và specialized collections

~~~java
long total = java.util.Arrays.stream(primitiveScores)
    .asLongStream()
    .sum();
~~~

`IntStream`, `LongStream` và `DoubleStream` giúp diễn đạt các phép toán số mà không cần map từng phần tử sang object wrapper theo kiểu `Stream<Integer>`. Với tổng lớn, chuyển sang `long` trước khi cộng có thể tránh tràn `int` nếu miền dữ liệu phù hợp.

Với dữ liệu dày có hàng triệu số, `int[]`, `long[]`, `float[]` hoặc các buffer kiểu cột là những ứng viên để benchmark. Đừng chuyển toàn bộ API sang primitive arrays chỉ vì một kernel nóng: cần tách hợp đồng nghiệp vụ khỏi bố trí xử lý.

### 11.2. Optional và Result: giữ ý nghĩa, tránh wrapper không cần thiết

`Optional<T>` hữu ích khi một API trả về giá trị có thể vắng mặt. Nhưng tạo `Optional` quanh từng số trong một vòng xử lý lớn có thể tăng đường đi object, đặc biệt khi `T` là wrapper của primitive.

Một số API có `OptionalInt`, `OptionalLong` và `OptionalDouble` để thể hiện vắng mặt cho primitive. Ở kernel nội bộ đã validate:

~~~java
// Dữ liệu có validity bitmap, không cần Optional<Integer> mỗi hàng:
boolean present = (validity[i >> 3] &
    (1 << (i & 7))) != 0;
if (present) {
    sum += values[i];
}
~~~

Code này giả định `validity` là `byte[]`, `values` là `int[]`, bitmap dùng bit thấp trước, các mảng đủ độ dài và đã được kiểm tra. Việc dùng validity riêng có thể giảm object, nhưng phải bảo vệ **phân biệt null với giá trị 0** và mọi bất biến index. Không được loại `Optional` nếu kết quả có thể vắng mặt nhưng không còn cách diễn đạt tính vắng mặt đó.

## 12. Tái sử dụng buffer: giảm cấp phát nhưng tăng yêu cầu ownership

Một số phép biến đổi cần vùng tạm để:

- Giải mã dữ liệu theo chunk.
- Chuẩn bị batch trước khi gửi database.
- Sắp xếp/gom chỉ số trung gian.
- Tính histogram hoặc partial aggregate.

Nếu mỗi batch đều cấp phát một `int[] scratch = new int[capacity]` rồi bỏ, có thể cân nhắc **tái sử dụng buffer**.

~~~text
Một worker:
  allocate scratch[capacity] một lần
       |
       +-> batch 1: ghi, dùng, hoàn tất
       +-> reset phần cần thiết
       +-> batch 2: ghi, dùng, hoàn tất
       +-> reset phần cần thiết
       '-- batch 3: ...
~~~

### 12.1. Ví dụ scratch có phạm vi riêng

~~~java
public final class IndexScratch {
    private int[] positions;

    public IndexScratch(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
        positions = new int[initialCapacity];
    }

    public int[] ensureCapacity(int required) {
        if (required < 0) {
            throw new IllegalArgumentException("Negative required");
        }
        if (required > positions.length) {
            positions = new int[required];
        }
        return positions;
    }
}
~~~

**Giới hạn của API này:** `ensureCapacity` trả về một mảng **mutable nội bộ**. Nó chỉ an toàn khi owner duy nhất sử dụng buffer trong một giai đoạn và không giữ lại view/alias sau khi chuyển batch. Đây **không phải public API an toàn** để đưa cho caller không tin cậy hoặc nhiều worker cùng lúc.

Trong production, nên đóng gói scratch trong một task/worker, giới hạn kích thước, và chỉ trả một `usedLength` cùng dữ liệu thuộc quyền sở hữu rõ ràng. Không tiếp tục tham chiếu vào scratch sau khi nó được tái sử dụng.

### 12.2. Những lỗi thường gặp khi reuse

- Đọc dữ liệu từ batch trước vì không reset phần đã dùng.
- Trả một `subList` hoặc `ByteBuffer.slice()` rồi tái sử dụng backing buffer.
- Đưa scratch vào nhiều worker trong khi vẫn ghi.
- Giữ buffer quá lớn trong pool sau một request bất thường, làm peak heap luôn cao.
- Không tính chi phí clear, compaction hoặc contention khi benchmark.

**Một pool không mặc định tốt hơn GC.** Với nhiều object nhỏ, ngắn sống, JVM hiện đại có thể cấp phát nhanh; pooling sai có thể gây rò bộ nhớ, tranh chấp lock và giữ lại object không còn cần. Pool thường đáng cân nhắc hơn cho buffer lớn, native resource đắt, hoặc object có chi phí thiết lập đáng kể đã được profiling xác nhận.

## 13. Lazy iteration và streaming: tránh giữ toàn bộ dataset

Khi input đến từ file, database hoặc queue, tối ưu lớn hơn đôi khi không phải giảm từng record mà là **không nạp toàn bộ tập vào RAM**.

~~~text
Cách giữ toàn bộ:
  load 5 triệu hàng
    -> materialize 5 triệu RawRow
    -> materialize 5 triệu Output
    -> write

Cách bounded batch:
  load tối đa B hàng
    -> validate + compute B hàng
    -> write/commit B hàng
    -> giải phóng batch cũ
    -> tải batch kế
~~~

### 13.1. Driver Java cho chuỗi lô có giới hạn

Đoạn mã giả Java sau tái sử dụng hàm `fused` ở mục 7. Nó cho thấy ý tưởng về giao diện, **không thay thế transaction của database**:

~~~java
record Page(
    List<TransformChainDemo.RawProgress> rows,
    long lastSequence
) {}

interface PageSource {
    Page loadAfter(String snapshotId, long cursor, int limit);
}

interface PageSink {
    // Phải ghi kết quả + checkpoint nguyên tử hoặc có giao thức
    // phục hồi tương đương. Khi lỗi không được xác nhận commit.
    void commit(
        String snapshotId,
        long expectedSequence,
        long nextSequence,
        List<TransformChainDemo.ProgressProjection> projections
    );
}

static void runBatches(
    String snapshotId, PageSource source, PageSink sink,
    long initialCursor, int batchSize
) {
    if (batchSize < 1 || batchSize > 10_000) {
        throw new IllegalArgumentException("Invalid batch size");
    }
    long cursor = initialCursor;
    while (true) {
        Page page = source.loadAfter(snapshotId, cursor, batchSize);
        if (page.rows().isEmpty()) return;
        if (page.rows().size() > batchSize ||
            page.lastSequence() <= cursor) {
            throw new IllegalStateException("Invalid page");
        }
        var output = TransformChainDemo.fused(page.rows());
        sink.commit(snapshotId, cursor, page.lastSequence(), output);
        cursor = page.lastSequence(); // Chỉ tiến sau commit xác nhận.
    }
}
~~~

Đoạn này **phụ thuộc hợp đồng nguồn**: mọi hàng trong một snapshot bất biến có thứ tự cursor ổn định, không bỏ sót/trùng bản ghi và `lastSequence` đúng hàng cuối. Driver kiểm tra điều kiện tối thiểu, không thay thế validation ở PageSource.

Khi một trang có toàn hàng inactive, `output` có thể rỗng nhưng **checkpoint vẫn phải được commit** vì những hàng nguồn đó đã được xem xét. Nếu bỏ cập nhật cursor vì không tạo output, job có thể đọc lặp mãi cùng trang.

Nếu một page chứa hàng sai, `fused` ném lỗi **trước khi sink.commit được gọi**. Nếu đã commit nhưng mất phản hồi, worker phải đọc checkpoint bền vững khi khởi động lại; không đoán rằng commit chưa xảy ra. Với nguồn biến đổi trong khi đọc, keyset cursor đơn lẻ không tự tạo snapshot nhất quán.

### 13.2. Backpressure ngăn chuỗi đệm tăng vô hạn

Nếu loader nhanh hơn writer, queue không giới hạn sẽ tích lũy batch và tăng memory:

~~~text
Producer (đọc) : 100 batch/giây
Consumer (ghi) :  10 batch/giây
Backlog         : +90 batch/giây nếu không giới hạn
~~~

Hãy dùng queue theo **số byte/số batch tối đa**, semaphore cho số task inflight hoặc pipeline tuần tự một trang rồi commit. Việc giới hạn bộ nhớ là một phần của thiết kế, không phải một hậu quả để GC tự xử lý.

## 14. Zero-copy view và slice: không copy chưa chắc an toàn

Một số API cho phép đọc một phần dữ liệu mà không cấp phát bản sao payload:

- `List.subList(from, to)` tạo **view** lên danh sách nguồn theo hợp đồng Java.
- `ByteBuffer.slice()` tạo buffer view chia sẻ nội dung với buffer nguồn.
- `ByteBuffer.asReadOnlyBuffer()` tạo view không cho phép ghi qua **view đó**, nhưng backing data vẫn có thể bị sửa qua alias khác.
- `Arrays.copyOfRange` lại **copy payload** sang mảng mới.

### 14.1. Ví dụ với ByteBuffer

~~~java
import java.nio.ByteBuffer;

ByteBuffer parent = ByteBuffer.wrap(new byte[]{10, 20, 30, 40});
parent.position(1);
parent.limit(3);

ByteBuffer view = parent.slice().asReadOnlyBuffer();
// view có hai byte: 20, 30.

parent.put(1, (byte) 99);
// view.get(0) nay quan sát 99 dù chính view là read-only.
~~~

**Read-only view không đồng nghĩa immutable snapshot.** Nếu contract yêu cầu dữ liệu không đổi trong quá trình xử lý, cần bảo đảm không writer nào có thể sửa backing buffer, hoặc tạo bản copy ở ranh giới.

### 14.2. View có thể giữ cả buffer lớn sống lâu

Một slice rất nhỏ từ một byte buffer lớn có thể giữ tham chiếu đến backing storage, khiến vùng lớn không được giải phóng khi view còn sống. Do đó, giảm một lần copy ở request hiện tại có thể **tăng retained memory** về lâu dài.

Trong xử lý off-heap hoặc native memory, ngoài ownership còn cần quản lý vòng đời đóng/release theo API cụ thể. Không để view trỏ vào vùng đã được giải phóng hoặc được pool cấp lại cho tác vụ khác.

### 14.3. Khi nào zero-copy hợp lý?

| Điều kiện | Gợi ý |
|---|---|
| Consumer xử lý ngay, trong phạm vi sống của backing buffer | View/slice có thể phù hợp |
| Consumer giữ dữ liệu lâu hơn producer | Copy hoặc chuyển ownership |
| Có writer khác sửa backing buffer | Không xem view readonly là snapshot |
| Payload lớn, ít thay đổi, nhiều reader ngắn hạn | Immutable shared buffer có ownership rõ |
| Buffer được tái sử dụng qua pool | Không để view/alias tồn tại qua thời điểm trả pool |

Không đo hiệu năng theo “số copy bằng 0” nếu retention, synchronization hoặc cache miss lại tăng.

## 15. Khi nào nên dùng bố trí theo cột hoặc primitive buffer?

Giảm DTO trung gian là một cấp tối ưu. Khi kernel xử lý **hàng triệu giá trị cùng loại**, lựa chọn bố trí dữ liệu có thể còn quan trọng hơn:

~~~text
Object rows (AoS ở mức logic):
  [RawRowRef0, RawRowRef1, RawRowRef2, ...]
   |           |           |
   v           v           v
  các object rời nhau trên heap

Primitive columns (SoA):
  completed: [2, 6, 5, ...]
  total:     [8, 8, 8, ...]
  active:    [1, 1, 0, ...]
~~~

Với một vòng lặp tính `completionBps`, các cột primitive có thể giúp:

- Giảm số object per-row của khu vực tính toán nóng.
- Đọc trường cần dùng liên tục hơn, ít pointer chasing hơn.
- Kiểm soát buffer output và hạn chế boxing.
- Tạo cơ hội vectorization/batch, tùy tính toán và JVM.

Nhưng chuyển dữ liệu từ object rows sang SoA cũng **cấp phát buffer và copy**. Nếu API chỉ xử lý một lần rồi trả JSON theo hàng, conversion có thể làm tổng chi phí tăng. Nếu dữ liệu đã ở SoA hoặc được tính lặp lại nhiều lần trước khi xuất, việc chuyển đổi có thể đáng giá.

### 15.1. Bố trí logic khác bố trí vật lý

`record Progress(int completed, int total)` giúp khai báo schema và equality. `List<Progress>` vẫn là một collection chứa **tham chiếu** đến record objects, không tự biến thành một mảng struct primitive inline.

Một ứng dụng có thể dùng record ở API, nhưng dùng `int[]`/`float[]` ở kernel. Đó không phải mâu thuẫn: record cung cấp **hợp đồng**, cột cung cấp **bố trí xử lý**.

### 15.2. Đánh đổi fusion và vectorization

Nếu loop fused vừa parse chuỗi, kiểm tra ID, tạo object kết quả và tính toán số, compiler có thể khó vectorize phần số học. Đôi khi **loop fission** (tách lại pass) tạo một kernel số học đồng nhất trên typed/primitive arrays, giúp SIMD và cache tốt hơn.

Vì thế, “gộp mọi vòng lặp để giảm allocation” cũng có giới hạn. Lựa chọn thực tế có thể là:

1. Parse + validate vào các cột được sử dụng nhiều lần.
2. Compute bằng kernel trên cột (không tạo DTO mỗi phần tử).
3. Tạo DTO kết quả đúng lúc cần xuất API.

Đây là việc **materialize có chủ đích ở ranh giới có giá trị**, chứ không phủ nhận quy tắc giảm trung gian thừa.

## 16. TypeScript/JavaScript: Array.map và filter khác Java Stream

Trong JavaScript, các phương thức `Array.prototype.filter` và `map` thường **tạo mảng kết quả mới** theo hợp đồng của chúng:

~~~typescript
type Row = Readonly<{
  id: string;
  completed: number;
  total: number;
  active: boolean;
}>;

const rows: readonly Row[] = [
  { id: "L1", completed: 2, total: 8, active: true },
  { id: "L2", completed: 0, total: 8, active: false }
];

const ids = rows
  .filter(row => row.active)
  .map(row => ({ ...row, ratio: row.total === 0
    ? 0 : row.completed / row.total }))
  .map(row => row.id);
~~~

Đây là một chuỗi xây nhiều mảng, và phép spread trong `map` còn tạo object mới theo từng phần tử active. Nó **khác với intermediate operations lazy** trong Java Stream.

Với một kernel nóng, có thể viết một lượt:

~~~typescript
function activeIds(rows: readonly Row[]): string[] {
  const result: string[] = [];
  for (const row of rows) {
    if (!row.active) continue;
    // Nếu hợp đồng yêu cầu tính ratio, thực hiện tại đây;
    // ví dụ này chỉ cần ID nên không tính/khởi tạo ratio.
    result.push(row.id);
  }
  return result;
}
~~~

**Lưu ý về tính tương đương:** ví dụ `activeIds` chỉ trả ID, nên nó tương đương với chuỗi trên **khi ratio không có tác dụng phụ và không có yêu cầu kiểm tra ratio**. Nếu phép mapping có validation, exception hoặc logging bắt buộc, bỏ nó sẽ thay đổi ngữ nghĩa.

Trong TypeScript, `readonly Row[]` là giới hạn **tại thời điểm type-check**, không đóng băng mảng ở runtime. Nếu cần snapshot chia sẻ không thể bị sửa bởi caller, phải thiết kế copy/ownership phù hợp. `Object.freeze` thường chỉ bảo vệ một cấp, và không phải cơ chế đồng bộ cho `SharedArrayBuffer`.

### 16.1. TextEncoder, parse và serialize

Chuỗi chuyển đổi có thể tạo nhiều object/byte buffer khi liên tục:

~~~text
JSON text -> object -> normalized object -> string
          -> UTF-8 buffer -> copied network buffer
~~~

Một số cơ hội tối ưu:

- Parse JSON **một lần** ở ranh giới; không stringify/parse lại giữa các hàm nội bộ.
- Không tạo nhiều object spread chỉ để đổi một field nếu có thể xây output cuối.
- Dùng streaming parser/serializer khi tài nguyên và thư viện cho phép.
- Hạn chế encode/decode UTF-8 lặp lại cho cùng nội dung trong một batch.
- Không trả thẳng buffer mutable dùng chung cho nhiều request.

Đừng hứa “zero-copy network write” chỉ vì API nhận `Uint8Array`; runtime, TLS, transport và thư viện có thể vẫn copy.

## 17. Xử lý nhiều worker: scratch riêng và kết quả không chồng lấn

Khi nhiều worker cùng xử lý các partition của một dataset, giảm đối tượng tạm vẫn phải tôn trọng **quyền sở hữu**:

~~~text
         Shared input snapshot (read-only)
                    |
           +--------+--------+
           |                 |
        Worker 0          Worker 1
      rows [0, B)       rows [B, 2B)
           |                 |
       scratch0           scratch1
           |                 |
       output0            output1
           |                 |
           +--------+--------+
                    |
              Join / validate
                    |
               Write / publish
~~~

Nhiều worker có thể **đọc cùng snapshot** nhưng chỉ được ghi vào:

- Scratch thuộc worker đó.
- Output partition không chồng lấn.
- Hoặc một shared state được đồng bộ bằng mutex/atomic/transaction thích hợp.

### 17.1. Không dùng một scratch pool không có ownership

Nếu cả hai worker cùng nhận một `int[] scratch` rồi ghi vào nó, kết quả có thể bị phá hỏng và phát sinh data race. Pool chung phải có giao thức **mượn → sở hữu độc quyền → trả lại**. Không đưa buffer về pool khi một worker vẫn giữ view.

Một phương án thực dụng là `ThreadLocal<Scratch>`, nhưng cũng có đánh đổi:

- Thread pool giữ thread sống lâu có thể khiến scratch lớn tồn tại lâu.
- Nếu task chuyển sang thread khác, thread-local không phải task-local về nghĩa nghiệp vụ.
- Virtual thread và cách lập lịch có thể làm mô hình lưu scratch theo thread không phù hợp cho từng workload.
- Cần kiểm soát khả năng giải phóng và upper bound bộ nhớ.

Đối với pipeline theo batch, **ownership gắn với task/chunk** thường là mô hình dễ giải thích và kiểm soát hơn.

### 17.2. False sharing khác data race

Hai worker ghi hai vị trí khác nhau nhưng cùng cache line thường không có data race, nhưng có thể gây **false sharing**: cache-coherence traffic do hai core liên tục tranh quyền sở hữu cùng line.

Tách buffer hoặc partition theo chunk/cache line có thể giảm hiện tượng này. Tuy nhiên, không thêm padding cho mọi cấu trúc một cách máy móc vì padding tăng footprint, có thể giảm locality. **Profile trước khi tối ưu**.

### 17.3. Ghi bền vững cần chiến lược riêng

Giả sử output tính xong trong RAM, sau đó writer lưu database. Nếu crash sau khi DB commit nhưng trước khi phản hồi về, retry có thể lặp lại thao tác. Tách scratch theo worker không giải quyết điều này:

- Dùng upsert idempotent theo khóa và version khi phù hợp.
- Ghi checkpoint cùng transaction kết quả, hoặc dùng giao thức phục hồi tương đương.
- Tránh phép `counter += 1` ngoài transaction/dedup khi job có thể replay.
- Với output cần công bố nguyên snapshot, dùng staging và manifest/version publish khi mọi chunk hoàn tất.

**Tính đúng đắn và quản lý bộ nhớ đi cùng nhau:** tối ưu allocation không được làm mờ ranh giới transaction hay trạng thái đang dở dang.

## 18. GC, JIT và escape analysis: đừng suy từ `new` ra heap thực tế

JVM có thể cấp phát nhanh các object ngắn sống trong vùng cấp phát theo thread, nhưng khi có nhiều object sống đồng thời hoặc nhiều lần cấp phát, GC vẫn có thể trở thành chi phí đáng kể.

Các cơ chế cần biết:

- **Young generation GC:** thu hồi phần lớn object ngắn sống trong các collector có mô hình thế hệ; số đợt dọn, throughput và pause phụ thuộc collector/JDK.
- **Allocation rate:** số byte được cấp phát theo thời gian hoặc theo thao tác. Có thể cao dù live heap thấp.
- **Retained heap:** object được giữ qua reference nên chưa thể thu hồi; khác với tổng allocation đã từng diễn ra.
- **Escape analysis:** JIT suy luận object có thoát ra khỏi một phạm vi hay không, tạo cơ hội cho các tối ưu như scalar replacement.
- **Scalar replacement:** thay một object dùng trong phạm vi hẹp bằng các giá trị thành phần thay vì giữ toàn bộ object khi tối ưu cho phép.
- **Inlining:** có thể giúp compiler nhìn xuyên qua các helper và nhận ra object tạm không cần tồn tại.

### 18.1. Khi JIT có thể tối ưu object tạm

Ví dụ:

~~~java
record Pair(int a, int b) {}

static int sumPair(int x, int y) {
    Pair p = new Pair(x, y);
    return p.a() + p.b();
}
~~~

Trong điều kiện phù hợp, JIT có thể thay `p` bằng hai scalar, không cần một object heap thực tế. Nhưng:

- Việc tối ưu **không được bảo đảm bởi ngôn ngữ Java**.
- Nếu reference thoát ra ngoài, lưu vào collection hoặc được dùng qua một API JIT khó phân tích, object có thể vẫn phải tồn tại.
- Các đường code khác nhau có thể được JIT tối ưu khác nhau theo profile.
- Record không có “đặc quyền” được scalar replace mọi lúc; class thông thường cũng có thể được tối ưu.

Do đó, việc xóa một `new Pair` trong mã nguồn có thể **không đem lại thay đổi allocation** trên máy đã được tối ưu, hoặc có thể rất có lợi ở đường code khác. Cần đo.

### 18.2. Allocation pressure, GC pause và latency p95

Một phép biến đổi có thể đạt throughput trung bình tốt nhưng tạo đợt GC khiến latency request tăng:

~~~text
Nhiều request nhỏ:
  allocate -> allocate -> allocate -> GC pause -> ...

Chỉ báo cần xét:
  bytes allocated / operation
  allocation rate
  GC pauses (phân bố, không chỉ tổng)
  live heap / peak heap
  latency p50 / p95 / p99
  throughput toàn pipeline
~~~

Không thể suy rằng giảm 30% allocation sẽ chắc chắn giảm 30% latency. GC hoạt động theo ngưỡng, live set, heap size, collector, CPU và tải nền; quan hệ có thể phi tuyến.

### 18.3. Object pooling có thể phản tác dụng

Một pool giữ hàng nghìn DTO có thể:

- Làm object sống qua nhiều GC cycle và tăng live heap.
- Cần reset nhiều field, dễ quên làm sạch dữ liệu nhạy cảm.
- Tăng contention nếu nhiều worker mượn/trả.
- Cho phép giữ reference quá hạn, gây lỗi alias hoặc dùng state cũ.

Hãy ưu tiên giảm materialization, giữ scalar hoặc dùng buffer cục bộ trước khi tự xây pool. Nếu pooling được cân nhắc, phải so nó với cấp phát bình thường trên cùng JDK và workload.

## 19. Mô hình bộ nhớ và ngưỡng hòa vốn để đặt giả thuyết

Giả sử mỗi hàng active qua hai loại DTO tạm, một output record và vài danh sách tham chiếu. Không biết chính xác kích thước runtime, nhưng ta có thể biểu diễn sơ bộ:

\[
M_{\mathrm{extra}}
\approx
A\times(S_{\mathrm{verified}}+S_{\mathrm{scored}})
+ A\times R_{\mathrm{list\ refs}}
+ M_{\mathrm{list\ metadata}},
\]

trong đó:

- `A` là số hàng active.
- `S_verified` và `S_scored` là footprint hữu hiệu của record trung gian.
- `R_list refs` là footprint các tham chiếu trong các danh sách trung gian.
- `M_list metadata` là overhead các cấu trúc danh sách, capacity dư và alignment.

Đây là mô hình **ước lượng**, không phải số byte thực tế trong HotSpot. Object headers, compressed references, padding, GC, escape analysis và implementation collection đều làm kết quả khác.

### 19.1. Tính số lượng object theo semantics trước, đo byte sau

Giả sử `N = 1.000.000`, tỷ lệ active 60%, `A=600.000`:

- Phiên bản nhiều lượt **biểu diễn bằng source** 600.000 `VerifiedProgress` và 600.000 `ScoredProgress`, ngoài 600.000 output record.
- Phiên bản fused chỉ biểu diễn 600.000 output record cùng builder danh sách kết quả.
- Số bản ghi tạm có thể tránh được theo source là **1.200.000**.

Những số trên là **số instance được yêu cầu theo đường thực thi ở cấp ngôn ngữ**, không phải kết quả đo số heap allocation sau JIT. Không tự nhân với một kích thước object cố định khi chưa đo runtime.

### 19.2. Giảm intermediate nhưng thêm conversion

Một mô hình thời gian end-to-end:

\[
T_{\mathrm{total}}
=
T_{\mathrm{load}}
+T_{\mathrm{transform}}
+T_{\mathrm{compute}}
+T_{\mathrm{write}}
+T_{\mathrm{GC/overhead}}.
\]

Đây là mô hình gần đúng cho pipeline tuần tự; khi các giai đoạn overlap, wall-clock tổng không đơn giản bằng tổng các stage.

Nếu chuyển sang SoA tốn thêm `T_convert` nhưng giảm chi phí kernel từ `K_old` xuống `K_new` trong `R` lượt dùng, điều kiện hòa vốn lý tưởng:

\[
R(K_{\mathrm{old}}-K_{\mathrm{new}})
> T_{\mathrm{convert}}
\]

(khi `K_old > K_new` và chi phí khác ngang nhau).

Ví dụ minh họa thuần toán học: tốn 15 ms để chuyển layout, tiết kiệm 0,25 ms mỗi lượt kernel. Cần **hơn 60 lượt** để thời gian tổng thật sự giảm theo mô hình này. Đây không phải benchmark đã đo.

### 19.3. Peak memory không chỉ là tổng object còn sống ở cuối

Một pipeline có thể tạo output 100 MB nhưng peak RAM lớn hơn nhiều vì input, intermediate, scratch, serializer buffers và bộ nhớ do GC chưa thu hồi vẫn cùng tồn tại tại một thời điểm.

Vì thế cần so:

- Tổng allocated bytes (công việc cấp phát).
- Live heap sau GC hoặc ở những mốc định nghĩa.
- Peak heap / RSS của process.
- Buffer direct/off-heap nếu có.
- Kích thước queue/inflight batches.
- Độ trễ GC và throughput thực tế.

Một thiết kế giữ ít object lâu nhưng cấp phát nhiều tạm có đặc điểm khác một thiết kế cấp phát ít nhưng giữ một buffer quá lớn trong cache/pool.

## 20. Cách benchmark việc giảm đối tượng tạm trên JVM

Đầu tiên, **kiểm tra hai phương án tạo đúng output**. Chỉ khi correctness PASS mới so thời gian, bytes allocated và GC.

### 20.1. Hai lớp phép đo

**Microbenchmark**: cùng danh sách đầu vào đã dựng sẵn, đo `materialized(input)` so với `fused(input)`, giữ kết quả được quan sát. Mục tiêu là xác định chi phí riêng của chuyển đổi và materialization.

**End-to-end benchmark**: từ đọc dữ liệu, parse/validate, chuyển đổi, tính toán đến ghi kết quả và serialize. Mục tiêu là xem người dùng hoặc job thật có hưởng lợi sau khi tính hết mọi công đoạn hay không.

Chỉ số nên ghi:

| Chỉ số | Đơn vị | Ý nghĩa |
|---|---|---|
| Throughput | rows/s hoặc operations/s | Khối lượng công việc hoàn tất |
| Latency median/p95 | ms | Thời gian xử lý một request/batch |
| Allocation | bytes/op hoặc bytes/row | Lượng cấp phát do phép biến đổi |
| GC | pause time, event count | Chi phí thu gom và phân bố gián đoạn |
| Peak heap/RSS | MB hoặc GiB | Ngân sách bộ nhớ và nguy cơ OOM |
| CPU samples | % hoặc sample count | Nơi CPU dành thời gian |
| Output checksum/equality | PASS/FAIL | Bằng chứng tính đúng |

### 20.2. Thử trên nhiều quy mô và phân bố

| Biến | Các mức nên thử |
|---|---|
| Số hàng `N` | Nhỏ, vừa cache, lớn hơn LLC, hàng triệu |
| Active ratio | 1%, 50%, 99%, 100% |
| Độ dài ID/string | Ngắn, dài, phân bố không đều |
| Tỷ lệ dữ liệu lỗi | 0% và những tập test lỗi riêng |
| Kích thước batch | 100, 1.000, 10.000 hoặc theo giới hạn byte |
| Tỷ lệ tái dùng facts | Một consumer, nhiều consumer |
| Kiểu output | List record, primitive columns, streaming writer |
| Concurrency | 1 và nhiều worker, với ownership đúng |

Nếu chỉ dùng dataset gồm 100 hàng active và mọi ID ngắn, ta có thể đánh giá sai chi phí của hệ thống có hàng triệu hàng và dữ liệu biến độ dài. Cần seed cố định cho dữ liệu tổng hợp, nhưng nên thử thêm nhiều seed/phân bố đại diện.

### 20.3. Dùng JMH thay vì một `nanoTime` đơn giản cho microbenchmark

Với Java, **Java Microbenchmark Harness (JMH)** là lựa chọn phổ biến để đo microbenchmark JVM. Một khung ví dụ:

~~~java
// Đoạn khung minh họa, yêu cầu thêm dependency JMH phù hợp.
// Tên class/method tham chiếu từ mục 7.
@org.openjdk.jmh.annotations.State(
    org.openjdk.jmh.annotations.Scope.Thread
)
public class TransformBenchmark {
    java.util.List<TransformChainDemo.RawProgress> input;

    @org.openjdk.jmh.annotations.Setup(
        org.openjdk.jmh.annotations.Level.Trial
    )
    public void setup() {
        // Sinh input một lần; thay N/active ratio bằng @Param
        // trong benchmark thực tế. Không đo phần sinh input ở đây.
        input = java.util.List.of(
            new TransformChainDemo.RawProgress(
                "C", "L1", 3, 8, true, 1
            )
        );
    }

    @org.openjdk.jmh.annotations.Benchmark
    public void materialized(
        org.openjdk.jmh.infra.Blackhole bh) {
        bh.consume(TransformChainDemo.materialized(input));
    }

    @org.openjdk.jmh.annotations.Benchmark
    public void fused(
        org.openjdk.jmh.infra.Blackhole bh) {
        bh.consume(TransformChainDemo.fused(input));
    }
}
~~~

Đây là **sườn benchmark có dependency JMH**, không phải file Java độc lập chạy chỉ bằng `javac --release 17`. Dữ liệu `List.of` một hàng quá nhỏ cho kết luận performance, nên khi dùng thực tế phải thêm kích thước `N`, active ratio và các tình huống lớn hơn cache. Nếu dùng profiler `gc` của JMH, có thể so bytes allocated/op với cấu hình runtime thích hợp.

### 20.4. Flight Recorder, GC logs và heap profiling

Ngoài JMH, các công cụ JVM thường hữu ích gồm:

- **Java Flight Recorder (JFR):** ghi nhận các sự kiện runtime, allocation samples và GC theo cấu hình.
- **JDK Mission Control (JMC):** phân tích bản ghi JFR.
- **GC logs:** quan sát allocation pressure/collector pauses; trên HotSpot JDK 17 có thể cấu hình logging qua các tùy chọn `-Xlog:gc*` phù hợp.
- **Heap profiler / allocation profiler:** phân tích loại object được tạo nhiều hoặc bị giữ lâu.
- **Async-profiler hoặc công cụ tương đương:** kiểm tra CPU/allocations theo mức hỗ trợ của môi trường.

Khi đọc allocation samples, nhớ rằng **sampling không đồng nghĩa thống kê chính xác mọi object được tạo**. Chọn công cụ và cấu hình theo câu hỏi cần trả lời.

### 20.5. Giảm thiên lệch đo

- Warm-up JVM và chạy nhiều lượt độc lập, không kết luận từ lần đầu.
- Dùng cùng JDK/GC/heap flags/CPU/dataset giữa các phương án.
- Ghi thời gian wall-clock, bytes allocated, GC và kết quả đầu ra.
- Không đo sinh input nếu đang so riêng kernel.
- **Có đo sinh/convert input** trong benchmark end-to-end.
- Dùng kết quả để tránh dead-code elimination; đừng benchmark một phép tính bị JIT loại bỏ.
- Với pipeline có ghi, reset đầu vào hoặc dùng snapshot giống nhau trước mỗi lượt.
- Thử lặp các cấu hình theo thứ tự luân phiên hoặc random hóa.
- Không bật/tắt một tùy chọn JIT/GC chỉ cho phương án muốn quảng bá.

**Không có speedup cố định** cho việc bỏ một record trung gian. Chỉ số thay đổi theo JIT, GC, tỷ lệ active, kích thước object và workload.

## 21. Lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Gọi `toList()` sau mọi `map` chỉ để truyền ngay sang bước kế | Nhiều collection trung gian, giữ nhiều reference | Dùng một pipeline lazy hoặc một loop phù hợp |
| Khẳng định mọi Java Stream `map` đều tạo list | Hiểu sai lazy Stream | Phân biệt intermediate operation và terminal |
| Xóa validation để giảm object | Output sai hoặc mất phát hiện dữ liệu lỗi | Giữ kiểm tra, loại object thừa chứ không bỏ invariant |
| Gộp compute và DB write theo từng hàng | Lỗi ở cuối tạo partial side effects | Staging/transaction và checkpoint rõ |
| Thay `List.copyOf` bằng view chung không bảo vệ | Caller hoặc writer khác sửa snapshot | Xác định ownership/defensive copy |
| Dùng `new ArrayList<>(N)` khi chỉ 1% hàng được giữ | Overallocate và tăng peak memory | Ước lượng/selectivity hoặc grow |
| Pool tất cả DTO nhỏ | Live heap lớn, reset khó, lock contention | Đo GC trước; ưu tiên loại trung gian |
| Reuse scratch nhưng không clear/không quản lý usedLength | Đọc dữ liệu cũ, rò thông tin | Reset có kiểm soát và giới hạn phạm vi |
| Trả slice rồi trả backing buffer vào pool | View đọc dữ liệu mới hoặc bị ghi đè | Copy hoặc chuyển ownership |
| Coi read-only ByteBuffer là dữ liệu không thể đổi | Alias khác vẫn sửa backing bytes | Không writer hoặc copy snapshot |
| Dùng `List<Integer>` trong kernel dày đặc mà không cân nhắc boxing | Thêm wrapper/reference và locality kém | Đo primitive array/IntStream |
| Fusion vòng lặp chứa `sort`/`groupBy` như map độc lập | Thay đổi ngữ nghĩa | Giữ state cần thiết cho phép toán |
| Dùng SoA nhưng bỏ chi phí chuyển đổi trong benchmark | Chọn phương án sai cho request ngắn | Đo kernel và end-to-end |
| Chỉ đếm `new` trong source | Bỏ qua JIT scalar replacement và GC | Đo actual allocated bytes/op |
| Chỉ đo allocated bytes mà bỏ peak memory | Không thấy buffer bị giữ quá lâu | Đo cả retention/RSS |
| Đo mỗi bản trên dataset khác | Kết luận không công bằng | Cùng input, order, active ratio, output |
| Xem output List immutable đồng nghĩa record graph deep immutable | Element có thể chứa mutable reference | Kiểm soát component và alias |
| Bỏ qua backpressure | Queue tăng vô hạn dù mỗi batch nhỏ | Bounded queue/inflight bytes |
| Tối ưu allocation nhưng phá khả năng retry | Ghi trùng hoặc bỏ qua trang | Giữ idempotency/transaction/checkpoint |

## 22. Quy trình thực hành tối ưu có kiểm soát

**Bước 1 — Vẽ chuỗi chuyển đổi hiện tại.** Liệt kê từng input/output type, nơi gọi `toList`, `new DTO`, clone, serialize và nơi dữ liệu được giữ lại.

**Bước 2 — Chốt hợp đồng.** Hàng nào được lọc, validation thực hiện trước/sau filter, thứ tự đầu ra, lỗi có dừng toàn batch không và state có được publish một phần không?

**Bước 3 — Đo baseline.** Throughput, latency, allocated bytes/op, GC, peak heap và correctness của pipeline hiện tại.

**Bước 4 — Tìm intermediate không có consumer khác.** Ưu tiên loại các collection/DTO được tạo chỉ để chuyển ngay sang bước tiếp theo, không có yêu cầu checkpoint/snapshot.

**Bước 5 — Thử lazy chain hoặc loop fusion.** Giữ helper validation/compute có tên rõ, tránh side effects trong hot loop; xây output cuối trực tiếp.

**Bước 6 — Kiểm thử equivalence.** Cùng input → cùng output và lỗi; kiểm tra thứ tự, null, total=0, dữ liệu sai, alias, nhiều kích thước batch.

**Bước 7 — Tối ưu builder/buffer.** Preallocation theo selectivity, scratch theo owner, bounded batches; không lộ backing buffer mutable.

**Bước 8 — Đo end-to-end.** Tính cả conversion, GC, serializer, DB write và memory footprint. Nếu throughput tăng nhưng p95/peak heap xấu đi, xem lại tiêu chí sản phẩm.

**Bước 9 — Chỉ chuyển layout khi workload xứng đáng.** Primitive arrays/SoA/AoSoA có thể tăng locality và giúp SIMD, nhưng phải đo chi phí chuyển đổi và đồng bộ cột.

**Bước 10 — Chốt quyết định và giữ regression tests.** Ghi cấu hình JVM, dữ liệu, benchmark, tradeoff correctness/memory/latency; tạo điều kiện đo lại sau nâng JDK hoặc đổi GC.

## 23. Bài tập thực hành

### Bài tập A — Phân loại intermediate trong một pipeline

Cho pipeline: `filter(...).toList()`, `map(Verified::new).toList()`, `map(Scored::new).toList()`, `map(Projection::new).toList()`. Hãy chỉ ra những collection/record trung gian nào không có consumer khác và có thể bỏ đi.

**Tiêu chí đạt:** phân biệt list do terminal tạo với object do hàm `map` tạo; không tuyên bố Stream intermediate luôn materialize.

### Bài tập B — Hai phiên bản cùng output

Chạy ví dụ `TransformChainDemo` với 1.000 hàng, tỷ lệ active 1%, 50%, 99%. Kiểm tra `materialized(input).equals(fused(input))` và thứ tự output. Thử hàng active sai count, hàng inactive sai count, null element và `totalLessons=0`.

**Tiêu chí đạt:** hai phương án cho cùng kết quả/loại lỗi theo hợp đồng; không bỏ validation chỉ để tăng tốc.

### Bài tập C — Preallocation và selectivity

Với `N=1.000.000` và tỷ lệ active 2%, hãy so builder `new ArrayList<>()`, `new ArrayList<>(N)` và builder có capacity ước lượng. Đo bytes allocated, peak memory, thời gian và số output.

**Tiêu chí đạt:** thấy preallocation quá lớn có thể tăng memory; không coi ít lần grow là mục tiêu duy nhất.

### Bài tập D — Buffer reuse và alias

Viết một worker dùng `int[] scratch` để chứa các vị trí được lọc trong hai batch liên tiếp. Cố ý giữ một reference sang batch 1 rồi tái sử dụng scratch cho batch 2. Giải thích lỗi và sửa bằng copy hoặc chuyển quyền sở hữu.

**Tiêu chí đạt:** không cho consumer dùng dữ liệu sau khi backing buffer bị tái sử dụng; kiểm soát `usedLength` và reset.

### Bài tập E — Streaming với checkpoint

Nguồn có 2.500 hàng và giới hạn 1.000 hàng mỗi batch. Vẽ cách nạp ba trang, tính projection và commit checkpoint. Một trang chỉ có hàng inactive; mô tả tại sao checkpoint vẫn phải tiến. Thêm tình huống crash sau commit nhưng trước phản hồi.

**Tiêu chí đạt:** không nạp toàn bộ dataset, không đọc lặp trang inactive, không suy rằng timeout nghĩa là chưa commit.

### Bài tập F — Java vs TypeScript

Viết một chương trình TypeScript dùng `rows.filter().map().map()` và bản `for...of` tạo output trực tiếp. So cùng input/output, phân tích số mảng trung gian. Giải thích tại sao không áp dụng máy móc kết luận đó cho **một** chuỗi Java Stream có terminal cuối cùng.

**Tiêu chí đạt:** phân biệt eager array operations trong JavaScript và lazy intermediate operations của Java Stream.

### Bài tập G — So `List<Integer>` và `int[]`

Cho một triệu số nguyên, đo tổng và số byte cấp phát của `List<Integer>`, `int[]` và `IntStream`. Trình bày giới hạn của benchmark, bao gồm boxing cache, warm-up và việc JIT có thể tối ưu khác nhau.

**Tiêu chí đạt:** cùng kết quả, cùng dữ liệu và phép tính; không bịa một con số speedup cố định.

### Bài tập H — Đề xuất phương án theo workload

Một dịch vụ parse 500.000 hàng, chuẩn hóa 4 trường, chạy một phép tính số, rồi trả JSON ngay. Một hệ thống khác giữ cùng dữ liệu trong RAM và chạy phép tính 1.000 lần trước khi xuất. Hãy chọn giữa fused rows, staged facts, SoA và zero-copy view.

**Tiêu chí đạt:** so chi phí build/conversion, số lần tái sử dụng, lifetime, ownership, GC và tính đúng đắn; có kế hoạch benchmark cho cả hai trường hợp.

## 24. Checklist tự đánh giá

- [ ] Phân biệt temporary object, collection trung gian và output cần tồn tại.
- [ ] Biết allocation, retained heap và data movement là các loại chi phí khác nhau.
- [ ] Hiểu Java Stream intermediate thường lazy, khác `Array.map/filter` trong JavaScript.
- [ ] Nhận diện những `toList/collect/toArray` tạo ranh giới materialization.
- [ ] Không khẳng định mọi object `new` đều escape thành heap allocation sau JIT.
- [ ] Xác định kiểu dữ liệu/hợp đồng trước khi gộp các bước chuyển đổi.
- [ ] Gộp validate/compute/create output mà không bỏ kiểm tra cần thiết.
- [ ] Không làm thay đổi thứ tự lỗi, lọc hoặc nguyên tử của transaction.
- [ ] Biết khi nào `sort/groupBy/distinct/window` thật sự cần state.
- [ ] Preallocation dựa trên tỷ lệ output thực, không luôn dùng kích thước input.
- [ ] Hiểu boxing/unboxing và lợi ích tiềm năng của primitive arrays.
- [ ] Có chính sách owner, lifetime và usedLength khi dùng scratch.
- [ ] Không để buffer view sống lâu hơn backing data hoặc sau khi trả pool.
- [ ] Phân biệt read-only view với immutable snapshot.
- [ ] Có backpressure/bounded batches khi dữ liệu nguồn lớn.
- [ ] Biết SoA có thể hỗ trợ locality/SIMD nhưng phải tính chi phí conversion.
- [ ] Biết GC/escape analysis/allocator có thể làm kết quả khác nhau theo JDK.
- [ ] Đo allocated bytes/op, latency, throughput, GC và peak memory.
- [ ] Kiểm thử cùng output, thứ tự và lỗi trước khi benchmark.
- [ ] Ghi rõ giới hạn benchmark, tránh bịa kết quả hiệu năng.

## Kết luận

**Giảm đối tượng tạm trong chuỗi chuyển đổi** không đồng nghĩa loại bỏ mọi record, DTO hay bộ đệm. Điều quan trọng là nhận ra nơi một bước tạo collection hoặc object mà bước sau tiêu thụ ngay rồi bỏ đi, và xem liệu có thể xử lý theo một lượt, giữ dữ liệu ở scalar hoặc dùng buffer có quyền sở hữu rõ ràng hay không.

Trong lập trình lấy dữ liệu làm trung tâm, một pipeline tốt phải giữ **hợp đồng đầu vào/đầu ra, bất biến, tính nhất quán và khả năng phục hồi**, đồng thời hạn chế allocation, peak heap và chuyển dữ liệu không cần thiết. Hãy xác minh kết quả trước, dùng profiler đo GC và memory trên workload thật, rồi chọn fusion, streaming, preallocation, reuse hay bố trí theo cột khi lợi ích toàn bộ hệ thống lớn hơn chi phí và độ phức tạp chúng mang lại.
