# Tối ưu bố trí bộ nhớ khi thuật toán vẫn là nút thắt chính

## 1. Tình huống thường gặp: dữ liệu đã liên tục nhưng chương trình vẫn chậm

Trong **Data Oriented Programming (DOP)**, chúng ta thường học cách chuyển từ nhiều object rời rạc sang các mảng liên tục, tách các trường nóng, gom xử lý thành batch, và tạo điều kiện cho CPU cache, prefetch hoặc SIMD hoạt động tốt hơn. Các kỹ thuật này có giá trị, nhưng có một lỗi tư duy phổ biến:

> Thấy chương trình chậm, lập tức đổi **AoS sang SoA** hoặc dùng mảng primitive, trong khi nguyên nhân chính là **thuật toán đang làm quá nhiều công việc**.

Giả sử hệ thống quản lý khóa học có 30.000 khóa học và cần xử lý 500.000 sự kiện ghi nhận tiến độ. Mỗi sự kiện chứa `courseId`. Để biết quy tắc tính điểm tương ứng, chương trình quét lần lượt danh sách 30.000 khóa học cho từng sự kiện. Nếu phần lớn sự kiện tìm thấy khóa ở vị trí ngẫu nhiên, trung bình mỗi lần tra cứu có thể phải xem khoảng nửa danh sách.

~~~text
500.000 sự kiện × ~15.000 khóa kiểm tra/sự kiện
            ≈ 7.500.000.000 phép kiểm tra ID

               ĐỔI BỐ TRÍ
Course[] objects --> int[] courseIds + int[] coursePoints
          vẫn quét cho từng sự kiện
                     |
          vẫn ~7,5 tỷ lần kiểm tra

               ĐỔI THUẬT TOÁN
Tạo index courseId -> coursePoints một lần
          rồi tra cứu mỗi sự kiện
                     |
         ~30.000 bước xây index
         + 500.000 tra cứu kỳ vọng
~~~

**Quan trọng:** các con số là ước lượng từ giả định phân bố tra cứu, không phải kết quả benchmark. Hash lookup không có bảo đảm thời gian hằng số trong trường hợp xấu và có chi phí bộ nhớ, allocation, locality riêng. Nhưng ví dụ minh họa thứ tự quyết định: **giảm số lần làm việc thừa trước; tối ưu cách CPU thực hiện công việc còn lại sau**.

Vấn đề này áp dụng rộng hơn lookup: join lồng nhau, sort lại mỗi lần truy vấn, tính lại aggregate trong vòng lặp, gọi database N+1 lần, duyệt toàn graph nhiều lượt, và vật hóa dữ liệu trung gian không cần thiết.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **độ phức tạp thuật toán**, **số lượng công việc thực tế** và **chi phí trên mỗi phần tử**.
2. Phát hiện khi đổi memory layout chỉ cải thiện hệ số nhưng vẫn giữ nguyên vòng lặp `O(NQ)` hoặc `O(N²)`.
3. Dùng profiling và phép đo theo nhiều kích thước để chọn **đúng nút thắt**.
4. Áp dụng lập chỉ mục, sắp xếp–gộp, hashing, tiền xử lý hoặc thay đổi truy vấn khi phù hợp.
5. Diễn giải Amdahl, mô hình chi phí và Roofline mà không dùng công thức thay dữ liệu thực nghiệm.
6. So sánh AoS/SoA, hash index và các phương án batch một cách **công bằng, cùng ngữ nghĩa**.
7. Kiểm tra tính đúng, dữ liệu thiếu/trùng, chi phí build index, bộ nhớ và cập nhật.
8. Biết khi nào tối ưu layout **thực sự là bước cần thiết** sau khi algorithmic bottleneck được xử lý.

## 2. Hai câu hỏi khác nhau: “làm bao nhiêu việc” và “mỗi việc đắt bao nhiêu?”

Một mô hình thô cho một kernel:

\[
T \approx W \times C + T_{\mathrm{setup}} + T_{\mathrm{sync}},
\]

trong đó:

- `W` là số thao tác logic (so sánh, tra cứu, phần tử duyệt, dữ liệu ghi...).
- `C` là chi phí trung bình mỗi thao tác trong điều kiện cache, CPU, nhánh, bố trí hiện tại.
- `T_setup` gồm xây index, sort, decode, chuyển layout và cấp phát.
- `T_sync` gồm giao tiếp giữa worker, lock, atomic, queue hoặc giao dịch nếu có.

Đây là mô hình giải thích, không phải đẳng thức tính được chính xác mọi chương trình. Chi phí mỗi thao tác không cố định: miss trong cache, branch misprediction, GC, memory contention và vectorization làm nó thay đổi theo kích thước và dữ liệu.

Tuy nhiên, mô hình giúp phân biệt hai loại tối ưu:

| Hướng tối ưu | Chủ yếu tác động vào | Ví dụ |
|---|---|---|
| **Thay thuật toán/truy vấn** | Giảm số công việc `W` | `N×Q` scan → build index + `Q` lookup |
| **Đổi biểu diễn dữ liệu** | Giảm chi phí `C`, đôi khi `T_setup` | AoS → SoA, object → primitive arrays |
| **Gom xử lý/batch** | Giảm overhead, tận dụng locality, đôi khi giảm `W` | Gom theo khóa để tránh lookup lặp |
| **SIMD/vectorization** | Xử lý nhiều phần tử với ít lệnh hơn | Cộng vector trên các cột số |
| **Caching/memoization** | Đổi chi phí tính lặp thành build + lookup | Cache kết quả hàm thuần |
| **Tối ưu I/O** | Giảm round trips/chờ và bytes đọc | Batch query thay N+1 queries |
| **Concurrency** | Phân phối công việc trên tài nguyên | Partition theo khóa với ownership rõ |

Các nhóm này **không loại trừ nhau**. Ví dụ chuyển sang sort-merge join vừa thay thuật toán vừa thay thứ tự truy cập; batch có thể tạo điều kiện xử lý `O(N+Q)` thay vì mỗi sự kiện tự tra cứu. Ta cần đo để biết lợi ích đến từ đâu.

### 2.1. Big-O không phải đồng hồ

Ký hiệu `O(N)`, `O(N log N)` hay `O(N²)` mô tả cách chi phí tăng theo input size trong một mô hình, không trực tiếp dự đoán thời gian trên CPU.

Một thuật toán `O(N)` có thể chậm hơn `O(N log N)` ở dữ liệu rất nhỏ nếu có overhead cao; một hash table kỳ vọng `O(1)` có thể kém quét mảng cho vài chục phần tử nằm trong L1 cache. Tuy nhiên, khi `N` lớn, chênh về số công việc có thể vượt xa mọi tối ưu hệ số nhỏ.

### 2.2. Không dùng Big-O để bỏ qua phân bố dữ liệu

Một vòng quét tìm khóa có:

- Best case: khóa nằm ngay đầu, `O(1)`.
- Tìm trúng ở vị trí phân bố đều: trung bình khoảng `N/2` phép so.
- Khóa không tồn tại: `N` phép so.
- Nếu khóa thường xuyên nằm trong vài vị trí đầu, hiệu năng khác hẳn kịch bản random.

Vì vậy, hãy ghi **kích thước N, số lần tra Q, hit/miss rate, phân bố key và thứ tự dữ liệu** trước khi chọn cấu trúc dữ liệu.

## 3. So sánh độ lớn công việc trước khi tối ưu cache

Giả sử `N` khóa học, `Q` sự kiện. Với cách scan tuyến tính cho từng sự kiện:

\[
W_{\mathrm{scan}} \in O(NQ).
\]

Nếu dữ liệu phân bố trúng đều và tất cả khóa tồn tại, số so sánh kỳ vọng khoảng:

\[
E[C_{\mathrm{scan}}] \approx \frac{Q(N+1)}{2}.
\]

Nếu dùng hash index build một lần:

\[
W_{\mathrm{hash}} \in O(N + Q)\quad
\text{trung bình/kỳ vọng với hashing tốt}.
\]

Nếu nhiều khóa trùng/hash collisions nặng hoặc các cấu trúc bị tấn công, lookup có thể chậm hơn; đó là lý do cần hiểu **giả định** của độ phức tạp kỳ vọng.

| `N` khóa | `Q` truy vấn | Scan trúng đều (ước lượng comparisons) | Index: build + lookups |
|---:|---:|---:|---:|
| 32 | 100 | 1.650 | 32 + 100 |
| 1.000 | 100.000 | 50.050.000 | 1.000 + 100.000 |
| 30.000 | 500.000 | 7.500.250.000 | 30.000 + 500.000 |
| 1.000.000 | 10.000.000 | 5.000.005.000.000 | 1.000.000 + 10.000.000 |

Số “build + lookups” là **đơn vị thao tác logic**, không phải số CPU instructions hoặc thời gian. Một hash lookup có thể cần hash calculation, probe, pointer chasing và cache misses, nên không được lấy tỷ số hai cột làm speedup dự báo.

### 3.1. Câu hỏi kinh tế của index

Index thường có lợi khi:

- Dữ liệu danh mục được tra nhiều lần.
- Index có thể dùng lại qua nhiều batch.
- Tốc độ cập nhật danh mục thấp so với tốc độ truy vấn.
- Memory overhead nằm trong ngân sách.

Index có thể không đáng khi:

- Danh mục cực nhỏ và truy vấn ít.
- Chỉ quét một lần.
- Cập nhật thường xuyên làm chi phí duy trì index lớn.
- Khóa không hash được theo hợp đồng hoặc có ràng buộc thứ tự/range cần cấu trúc khác.

Điều cần so không chỉ `scanTime` với `lookupTime`, mà còn:

\[
T_{\mathrm{scan}} \approx Q \cdot C_{\mathrm{scan}}(N),
\]
\[
T_{\mathrm{index}} \approx T_{\mathrm{build}}(N)
                         + Q\cdot C_{\mathrm{lookup}}.
\]

Nếu cùng index được tái sử dụng `R` lần, chi phí build phân bổ vào nhiều batch; nếu xây lại cho mọi truy vấn, lợi ích có thể bị xóa.

## 4. Dấu hiệu thuật toán đang là nút thắt chính

Một số dấu hiệu đáng điều tra:

1. Thời gian tăng **gần bậc hai** khi gấp đôi số phần tử trong khi workload/rate tương đương.
2. Profiling cho thấy cùng hàm lookup, sort, filter, aggregate bị gọi hàng triệu lần.
3. Database log có nhiều truy vấn lặp theo từng row (N+1 pattern).
4. Lặp nhiều lần trên toàn bộ mảng để tìm một trường/ID có thể được index.
5. Thay AoS sang SoA đem lại cải thiện nhỏ, nhưng thay cấu trúc truy vấn làm giảm số lần scan rất mạnh.
6. Chương trình có rất nhiều phép so/hash/serialize lại cùng input thay vì có cơ chế reuse có giới hạn.
7. Tổng thời gian tập trung ở loop depth hoặc algorithmic branch không phải memory stall chủ yếu.

Đây là **tín hiệu**, không phải bằng chứng cuối cùng. Một chương trình `O(N)` cũng có thể tệ vì memory latency; một chương trình `O(N²)` với dữ liệu nhỏ vẫn rất nhanh.

### 4.1. Đo theo dãy kích thước để kiểm độ tăng

Nếu thuật toán và phân bố không đổi, đo các kích thước `N, 2N, 4N`:

| Dạng công việc lý tưởng | Gấp đôi N (Q cố định) | Gấp đôi cả N và Q |
|---|---|---|
| Scan mỗi query `O(NQ)` | ~2× | ~4× |
| Tạo index + queries `O(N+Q)` | Tùy tỷ lệ N/Q, dưới 2× | ~2× |
| Sort `O(N log N)` | Hơn 2× một chút khi N đủ lớn | Còn phụ thuộc số lần sort |

Đây là xu hướng số thao tác, không phải hệ số wall-clock bảo đảm. Khi vượt ngưỡng cache, thay GC/JIT tier hoặc chuyển sang paging, đồ thị thời gian có thể khác; cần giữ môi trường và phân bố nhất quán.

### 4.2. CPU time, wall time và I/O cần tách

Nếu endpoint mất 900 ms, trong đó 800 ms chờ 800 database calls, việc đổi layout của một vòng lặp Java 10 ms khó làm latency giảm đáng kể. Nếu CPU profiler cho thấy hash lookup hiện chiếm 60% thời gian sau khi đã xử lý N+1 queries, lúc đó mới cần điều tra chi phí lookup và locality.

**Hỏi trước:** phần thời gian chậm nằm trong CPU kernel, trong mạng/DB, trong GC, trong synchronization hay trong việc tính lại thừa?

## 5. Amdahl: tối ưu phần nhỏ không cứu được hệ thống

Giả sử tỷ lệ `f` của tổng thời gian có thể cải thiện với hệ số `s`; phần còn lại không đổi. Theo mô hình Amdahl lý tưởng:

\[
S_{\mathrm{total}} =
\frac{1}{(1-f)+f/s}.
\]

Nếu vòng lặp chuyển AoS → SoA chỉ chiếm 10% tổng thời gian, và ta làm nó nhanh gấp 4 lần:

\[
S_{\mathrm{total}} =
\frac{1}{0.9+0.1/4}
\approx 1.081.
\]

Toàn chương trình nhanh hơn khoảng **8,1%**, không phải 4 lần.

Ngược lại, nếu 80% thời gian nằm ở tra cứu tuyến tính và một thiết kế index giảm mạnh công việc tại phần đó, trần cải thiện lý thuyết sẽ cao hơn — **nhưng** phần build index, allocation, memory footprint và các thành phần mới phải được đưa vào phép đo thật.

### 5.1. Amdahl có những giả định nào?

- Phần công việc không tối ưu giữ nguyên chi phí.
- Thay đổi phần nóng không tạo bottleneck mới.
- Phân bố workload và đơn vị công việc không đổi.
- Thời gian các giai đoạn có thể quy thành các phần hợp lý, không overlap phức tạp.

Đổi thuật toán có thể làm thay đổi cấu trúc pipeline, cache behavior và allocation, nên phân chia `f` trước tối ưu chỉ là công cụ suy nghĩ ban đầu. **Không nhân hệ số Amdahl cơ học** để dự đoán số đo sau redesign.

## 6. Roofline và giới hạn băng thông: biết khi nào layout mới có ý nghĩa

Mô hình Roofline thường mô tả thông lượng tính toán có thể đạt theo **arithmetic intensity**:

\[
I = \frac{\text{phép toán tính toán}}
         {\text{byte dữ liệu truyền qua tầng nhớ được xét}},
\]
\[
P_{\mathrm{attainable}} \lesssim
\min(P_{\mathrm{peak}}, B_{\mathrm{effective}}\times I).
\]

Trong đó `P_peak` là giới hạn năng lực tính toán, `B_effective` là băng thông hiệu dụng. Mô hình giúp phân biệt workload có thể bị giới hạn bởi compute hay chuyển dữ liệu.

Nhưng thuật toán tra cứu hash/scan có nhiều so sánh, branch và truy cập bộ nhớ phụ thuộc nhau; nó không nhất thiết được mô tả đầy đủ bằng FLOP/s. Với chương trình xử lý bản ghi, các metric như `instructions/op`, `cache misses/op`, `branch misses`, `allocation bytes/op` và `rows/s` có thể hữu ích hơn một con số FLOPs.

### 6.1. Khi nào dấu hiệu memory-bound đáng tin?

- CPU đã xử lý gần giới hạn memory bandwidth quan sát được trên workload tương đương.
- Độ trễ tăng rõ khi working set vượt cache và truy cập có locality kém.
- Profiler/hardware counters phù hợp cho thấy nhiều memory stalls/cache misses.
- SoA giảm bytes đọc/indirection trong khi số phép xử lý logic giữ nguyên.

Những tín hiệu này cần được diễn giải cùng CPU/JVM/NUMA/GC; **cache misses cao không tự chứng minh layout là vấn đề chính**, nếu số lần truy cập sinh ra vì vòng lặp thừa.

### 6.2. Số lần chạm bộ nhớ cũng phụ thuộc thuật toán

Giả sử quét toàn bộ danh mục cho mỗi event. Dù mỗi entry chỉ có `int courseId` (4 byte), một luồng công việc vẫn có thể đọc qua cùng danh mục rất nhiều lần. Giảm header/reference overhead có ích, nhưng **bỏ hàng tỷ phép quét thừa** thường có tác động lớn hơn.

Kết luận của phần này: Roofline và profiling giúp xác định phần còn lại **có đang memory-bound không**, không phải lý do bỏ qua cải thiện độ phức tạp.

## 7. Thiết kế thử nghiệm: từ câu hỏi sang phép đo

Trước khi viết code tối ưu, chuẩn bị ma trận thí nghiệm:

| Nhánh | Thuật toán | Bố trí dữ liệu | Mục đích |
|---|---|---|---|
| A | Quét tuyến tính mỗi sự kiện | AoS objects | Baseline |
| B | Quét tuyến tính mỗi sự kiện | SoA arrays | Đo hiệu ứng layout khi thuật toán giữ nguyên |
| C | Hash index build một lần, tra cứu mỗi sự kiện | AoS + index | Đo hiệu ứng thuật toán/index |
| D | Hash/index hoặc mảng direct-address phù hợp | SoA/primitive | Đo hiệu ứng layout sau đổi thuật toán |

Nếu chỉ so A với D, chênh lệch có thể đến từ **hai thay đổi cùng lúc**. Hãy so A/B, A/C và C/D trong cùng môi trường; ghi chi phí setup từng phương án, kết quả và workload.

### 7.1. Các yếu tố cần khóa

- Số khóa `N`, số sự kiện `Q`, phân bố hit/miss.
- Quy tắc duplicate keys và missing keys.
- Dữ liệu event và giá trị trả ra **giống về ngữ nghĩa**.
- Thuật toán tạo seed/fixture và checksum/expected result.
- JDK/JVM build, heap/GC, CPU/NUMA và số threads.
- Warm-up, forks, measurement và thứ tự chạy.
- Có tính chi phí tạo index, sort, chuyển layout và reset không.

**Không lấy benchmark chỉ đo lookup** của indexed variant so trực tiếp với phép đo **scan + parse + serialize** của baseline. Phải cùng phạm vi công việc.

## 8. Ví dụ Java 17: cùng dữ liệu, ba phương án tra cứu

Ta thiết kế dữ liệu tiến độ học viên đơn giản:

- `Course(id, points)`: ID khóa học và số điểm cho mỗi đơn vị hoàn thành.
- `Event(courseId, quantity)`: một sự kiện cần cộng `quantity × points`.
- Tất cả ID khóa học là duy nhất; trong bộ dữ liệu thử, sự kiện luôn trỏ đến ID tồn tại.
- Kết quả là **tổng điểm kiểu `long`**, có quy tắc không được bỏ bất kỳ sự kiện hợp lệ nào.

Ba phương án:

1. **AoS + scan**: mảng `Course[]`, tìm bằng vòng lặp.
2. **SoA + scan**: `int[] ids` và `int[] points`, vẫn tìm bằng vòng lặp.
3. **AoS + hash index**: xây `Map<Integer,Integer>` một lần, tra theo ID.

Mục tiêu không phải khẳng định phương án 3 luôn nhanh nhất; mục tiêu là **cô lập cái gì đã thay đổi**.

### 8.1. Tệp Java đầy đủ có thể biên dịch

Đặt mã sau trong tệp `AlgorithmBeforeLayoutDemo.java`:

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.SplittableRandom;

public final class AlgorithmBeforeLayoutDemo {
    private AlgorithmBeforeLayoutDemo() {}

    record Course(int id, int points) {}
    record Event(int courseId, int quantity) {}

    record Fixture(
        Course[] courses,
        Event[] events,
        long expectedTotal
    ) {}

    record Columns(int[] ids, int[] points) {}

    static volatile long consumed;

    static Fixture generate(
        int courseCount, int eventCount, long seed
    ) {
        if (courseCount <= 0 || courseCount > 100_000
                || eventCount < 0) {
            throw new IllegalArgumentException("Invalid sizes");
        }

        SplittableRandom random = new SplittableRandom(seed);
        Course[] courses = new Course[courseCount];
        for (int i = 0; i < courseCount; i++) {
            // ID không trùng; không dựa vào index === ID.
            int id = 100_001 + 2 * i;
            int points = 1 + random.nextInt(100);
            courses[i] = new Course(id, points);
        }

        Event[] events = new Event[eventCount];
        long expected = 0;
        for (int i = 0; i < eventCount; i++) {
            int selected = random.nextInt(courseCount);
            int quantity = 1 + random.nextInt(5);
            int id = courses[selected].id();
            events[i] = new Event(id, quantity);
            // Oracle tạo từ chỉ số đã chọn, không tra cứu bằng code cần đo.
            expected += (long) courses[selected].points() * quantity;
        }
        return new Fixture(courses, events, expected);
    }

    static void requireUniqueCourses(Course[] courses) {
        Set<Integer> seen = new HashSet<>();
        for (Course course : courses) {
            if (!seen.add(course.id())) {
                throw new IllegalArgumentException(
                    "Duplicate course ID: " + course.id()
                );
            }
            if (course.points() <= 0) {
                throw new IllegalArgumentException("Invalid points");
            }
        }
    }

    static Columns convertToColumns(Course[] courses) {
        int[] ids = new int[courses.length];
        int[] points = new int[courses.length];
        for (int i = 0; i < courses.length; i++) {
            ids[i] = courses[i].id();
            points[i] = courses[i].points();
        }
        return new Columns(ids, points);
    }

    static long sumByObjectScan(
        Course[] courses, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            boolean found = false;
            for (Course course : courses) {
                if (course.id() == event.courseId()) {
                    sum += (long) course.points() * event.quantity();
                    found = true;
                    break;
                }
            }
            if (!found) {
                throw new IllegalArgumentException("Unknown course");
            }
        }
        return sum;
    }

    static long sumByColumnScan(
        Columns columns, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            boolean found = false;
            for (int i = 0; i < columns.ids().length; i++) {
                if (columns.ids()[i] == event.courseId()) {
                    sum += (long) columns.points()[i]
                           * event.quantity();
                    found = true;
                    break;
                }
            }
            if (!found) {
                throw new IllegalArgumentException("Unknown course");
            }
        }
        return sum;
    }

    static Map<Integer, Integer> buildIndex(Course[] courses) {
        Map<Integer, Integer> index =
            new HashMap<>(Math.max(16, courses.length * 2));
        for (Course course : courses) {
            Integer old = index.putIfAbsent(
                course.id(), course.points()
            );
            if (old != null) {
                throw new IllegalArgumentException(
                    "Duplicate course ID"
                );
            }
        }
        return index;
    }

    static long sumByIndex(
        Map<Integer, Integer> index, Event[] events
    ) {
        long sum = 0;
        for (Event event : events) {
            Integer points = index.get(event.courseId());
            if (points == null) {
                throw new IllegalArgumentException("Unknown course");
            }
            sum += (long) points * event.quantity();
        }
        return sum;
    }

    static void requireEqual(long actual, long expected) {
        if (actual != expected) {
            throw new AssertionError(
                "Result mismatch: " + actual + " vs " + expected
            );
        }
    }

    public static void main(String[] args) {
        // Quy mô đủ thấy sự khác biệt logic,
        // nhưng không cố định thời gian kỳ vọng cho mọi CPU/JVM.
        int courseCount = 3_000;
        int eventCount = 20_000;
        Fixture f = generate(
            courseCount, eventCount, 20261213L
        );
        requireUniqueCourses(f.courses());

        // Chuẩn bị input ngoài vùng đo kernel.
        Columns columns = convertToColumns(f.courses());

        // Test kết quả trước; không chấp nhận "nhanh nhưng sai".
        requireEqual(
            sumByObjectScan(f.courses(), f.events()),
            f.expectedTotal()
        );
        requireEqual(
            sumByColumnScan(columns, f.events()),
            f.expectedTotal()
        );
        Map<Integer, Integer> index = buildIndex(f.courses());
        requireEqual(
            sumByIndex(index, f.events()),
            f.expectedTotal()
        );

        // Chạy mẫu để JVM có cơ hội warm-up; chưa phải JMH.
        for (int i = 0; i < 3; i++) {
            consumed = sumByObjectScan(f.courses(), f.events());
            consumed = sumByColumnScan(columns, f.events());
            consumed = sumByIndex(index, f.events());
        }

        long t0 = System.nanoTime();
        long scan = sumByObjectScan(f.courses(), f.events());
        long t1 = System.nanoTime();

        long soa = sumByColumnScan(columns, f.events());
        long t2 = System.nanoTime();

        long indexed = sumByIndex(index, f.events());
        long t3 = System.nanoTime();

        // Đo build index riêng để không đánh tráo cost model.
        long b0 = System.nanoTime();
        Map<Integer, Integer> newlyBuilt = buildIndex(f.courses());
        long b1 = System.nanoTime();
        requireEqual(
            sumByIndex(newlyBuilt, f.events()),
            f.expectedTotal()
        );

        requireEqual(scan, f.expectedTotal());
        requireEqual(soa, f.expectedTotal());
        requireEqual(indexed, f.expectedTotal());
        consumed = scan ^ soa ^ indexed;

        System.out.println("PASS; expected=" + f.expectedTotal());
        System.out.println("Object scan ms=" + (t1 - t0) / 1e6);
        System.out.println("Column scan ms=" + (t2 - t1) / 1e6);
        System.out.println("Indexed lookup ms=" + (t3 - t2) / 1e6);
        System.out.println("Index build ms=" + (b1 - b0) / 1e6);
        System.out.println("sink=" + consumed);
    }
}
~~~

Chạy bằng JDK 17 trở lên:

~~~bash
javac --release 17 AlgorithmBeforeLayoutDemo.java
java AlgorithmBeforeLayoutDemo
~~~

Đầu ra hợp lệ phải chứa `PASS` và bốn phép đo thời gian. **Không có số millisecond cố định**: CPU, JIT, GC, nền hệ thống và input distribution ảnh hưởng thực nghiệm. Đoạn này dùng `System.nanoTime()` đơn giản cho mục đích giảng dạy, **không đủ điều kiện làm bằng chứng benchmark production**.

### 8.2. Vì sao ví dụ là so sánh có ý nghĩa?

Ba biến thể đều:

- Nhận **cùng `Course[]` và `Event[]`** do generator tạo một lần.
- Tính chính xác `points × quantity` trên mọi sự kiện theo thứ tự input.
- Từ chối sự kiện có ID khóa học không tồn tại thay vì âm thầm bỏ qua.
- Dùng `long` cho tổng nhằm tránh tràn khi tổng tích lũy lớn hơn miền `int`.
- Có **oracle độc lập** từ lúc sinh dữ liệu để kiểm expected total.

Khác biệt đã được tách:

| Biến thể | Thay đổi gì? | Vẫn giữ gì? |
|---|---|---|
| Object scan | Baseline AoS | `O(NQ)` |
| Column scan | Bố trí IDs/points thành mảng liên tục | Vẫn `O(NQ)` |
| Hash lookup | Tạo cấu trúc chỉ mục | Kỳ vọng build `O(N)` + lookup `O(Q)` |

Kết luận đúng từ ví dụ là **đã xây được cách đo tách thuật toán khỏi bố trí**, không phải khẳng định một speedup cụ thể chưa được đo.

### 8.3. Những giới hạn cần sửa khi benchmark nghiêm túc

1. Chỉ có một khoảng thời gian cho mỗi phương án; độ nhiễu có thể lớn.
2. Thứ tự scan → SoA → index cố định, có bias từ JIT/cache/thermal.
3. Index được tạo một lần và lookup được đo riêng; cần thêm phép đo **build + lookup** cho một workload chỉ sử dụng một lần.
4. `Map<Integer,Integer>` có boxing và chi phí heap, có thể ảnh hưởng GC/footprint.
5. Với seed/danh mục nhỏ khác, kết quả có thể đảo chiều.
6. Không có forks, JMH harness, GC profiler hay hardware counters.
7. Mã mẫu chưa báo kích thước bytes của index và cache residency.
8. `Course[]`/`Event[]` trong Java chứa reference tới record objects; `Columns` tách riêng chỉ danh mục. Hai biểu diễn không “chỉ khác bố trí” theo nghĩa vật lý tuyệt đối vì GC/cấp phát cũng khác khi tạo dữ liệu.

Nếu muốn nghiên cứu sâu ảnh hưởng memory layout, hãy đưa cả `Event[]` sang SoA và kiểm **toàn bộ pipeline**, không tự so một phương án đọc ID qua object với phương án khác được quyền truy cập những cột đã chuẩn bị miễn phí.

## 9. Chi phí xây index, tính nhất quán và lỗi dữ liệu

Một hash index là dữ liệu dẫn xuất từ danh mục nguồn:

~~~text
Catalog authoritative:
  Course(id, points)
      |
      v
Derived index:
  courseId -> points
      |
      v
Many event lookups
~~~

Điều này có nghĩa `index` và `catalog` phải có **cùng phiên bản logic**. Nếu khóa học đổi điểm sau khi index được dựng, truy vấn từ index cũ có thể cho kết quả sai dù rất nhanh.

### 9.1. Hợp đồng khi ID trùng

Danh mục:

~~~text
Course(42, 10)
Course(42, 20)
~~~

Nếu nghiệp vụ quy định mỗi `courseId` chỉ được có một khóa học, đây là **dữ liệu sai**. Một vòng quét có thể lấy phần tử đầu, trong khi `Map.put` lấy phần tử cuối. Khi đó hai thuật toán không còn cùng nghĩa.

Hãy kiểm uniqueness tại boundary:

~~~java
Integer previous = map.putIfAbsent(courseId, points);
if (previous != null) {
    throw new IllegalArgumentException("Duplicate ID");
}
~~~

Trong code thật, `points` có thể bằng null nếu schema cho phép; khi đó dùng `putIfAbsent` và kiểm `old != null` có thể chưa đủ phân biệt tồn tại/không tồn tại. Ví dụ bài học quy định `points` là số nguyên dương nên phù hợp; với nullable values phải kiểm `containsKey` hoặc thiết kế type rõ.

### 9.2. Thiếu khóa không nên tự chuyển thành 0

Nếu event có `courseId` không tồn tại, tùy hợp đồng có thể:

- Từ chối toàn bộ batch.
- Ghi lỗi riêng cho event và xử lý per-row.
- Đưa vào quarantine/queue chờ catalog đồng bộ.
- Sử dụng một default có **ngữ nghĩa nghiệp vụ đã được phê duyệt**.

Không tự dùng `map.getOrDefault(id, 0)` nếu 0 làm sự kiện bị bỏ tính điểm mà không ai biết. Tối ưu thuật toán không được thay đổi chính sách dữ liệu lỗi.

### 9.3. Mỗi lần cập nhật catalog cần xử lý index

Nếu dữ liệu bất biến theo batch, xây index trước batch hoặc tái sử dụng snapshot index rất thuận lợi. Nếu catalog thay đổi liên tục, cần:

- Cập nhật index và source trong một giao dịch/handoff nhất quán.
- Tạo index mới theo copy-on-write rồi publish atomically.
- Dùng versioned snapshots cho reader.
- Hoặc dùng database index/transaction thích hợp thay vì tự duy trì hai nguồn sự thật trong RAM.

Index đã lỗi thời có thể nhanh hơn nhưng **không đúng**. Test correctness và snapshot consistency cần có trước benchmark.

### 9.4. Memory overhead có thể đổi bottleneck

Java `HashMap<Integer,Integer>` dùng nodes/references/boxing tùy implementation, có thể tăng heap/GC so với mảng primitive liên tục. Với vài triệu khóa, index có thể chiếm RAM lớn.

Những phương án khác có thể phù hợp:

- **Dense integer IDs:** direct-address array hoặc bitmap, nếu miền ID nhỏ, được kiểm chặt và độ thưa thấp.
- **Sparse integer IDs:** primitive-key hash map từ thư viện phù hợp, tránh boxing; đo collision/footprint.
- **Static sorted IDs:** binary search `O(log N)`, memory compact và đọc tuần tự tốt ở một số workload.
- **Two sorted streams:** merge join `O(N+Q)` nếu đã sort, tránh hash table.
- **Range filters:** tree/index theo range hoặc cấu trúc vùng dữ liệu, không dùng hash lookup đơn thuần.

Đừng biến `O(1)` kỳ vọng thành tín điều “mọi trường hợp phải dùng HashMap”.

## 10. Các lựa chọn thuật toán khác: sort, binary search và merge join

Hash index chỉ là một giải pháp. Khi dữ liệu lớn hoặc có thứ tự tự nhiên, một dạng truy cập khác có thể tốt hơn.

### 10.1. Danh mục được sort và binary search

Nếu `courseIds[]` đã được sắp tăng, ta có thể tìm vị trí bằng binary search:

\[
T_{\mathrm{binary}}(N,Q) \in O(Q\log N).
\]

Với danh mục ít cập nhật, một cặp `int[] ids, int[] points` theo cùng thứ tự có thể tiết kiệm overhead object/hash-map và hỗ trợ truy vấn nhanh hơn scan. Nhưng:

- Binary search nhảy giữa nhiều vị trí, có thể gặp cache misses.
- Thêm/xóa khóa trong sorted array có thể cần di chuyển dữ liệu `O(N)`.
- Nếu chưa sort, chi phí sort `O(N\log N)` phải tính vào phép đo.
- Các khóa trùng phải được phát hiện theo contract trước hoặc trong sort.
- Không được sort `ids[]` độc lập với `points[]` vì sẽ làm sai quan hệ giữa cột.

**Sai lầm layout quan trọng:** khi làm SoA, hai cột `ids` và `points` có cùng ý nghĩa theo row index. Nếu chỉ sort cột IDs, lookup có thể trả **điểm của khóa khác** dù binary search đúng vị trí.

### 10.2. Hai luồng đã sort: merge join

Nếu cả danh mục và danh sách sự kiện đã sort theo `courseId`, có thể merge join bằng hai con trỏ:

~~~text
Catalog: (10,A), (20,B), (30,C)
Events:  (10,x), (10,y), (20,z), (30,t)

cursorCatalog = 0
cursorEvents = 0

while cursorEvents < Q:
  advance catalog đến courseId tương ứng
  xử lý tất cả events có cùng courseId
  báo lỗi nếu courseId không tồn tại
~~~

Trong trường hợp danh mục có ID duy nhất và hai danh sách đã sắp, merge join có thể xử lý trong `O(N+Q)` bước duyệt, với tính cục bộ tốt do truy cập tuần tự. Nó cũng tránh overhead của hash table.

Nhưng cần tính:

- **Sort events** nếu chúng không có sẵn thứ tự: `O(Q\log Q)`.
- **Sort catalog** nếu chưa sort: `O(N\log N)`.
- Bộ nhớ để sort/buffer hoặc external sort khi dữ liệu vượt RAM.
- Semantics thứ tự output: nếu API yêu cầu giữ thứ tự sự kiện gốc, phải lưu index ban đầu hoặc tạo lại kết quả theo thứ tự đó.
- Duplicate keys và nhiều sự kiện trùng khóa; join phải trả đúng multiplicity.

**Nguyên tắc:** đừng chuyển từ scan sang sort-merge chỉ vì có công thức đẹp; hãy so tổng chi phí trong **bối cảnh dữ liệu đã sort hay chưa, số lần reuse và ràng buộc thứ tự**.

### 10.3. Direct-address table và dữ liệu ID dày đặc

Giả sử `courseId` đã được quy đổi thành index nguyên trong `[0, N)` và mọi slot hợp lệ. Một mảng `int[] pointsById` cho phép đọc `pointsById[id]` có thời gian `O(1)` và locality tốt.

Tuy nhiên, nếu ID là số ngẫu nhiên 64-bit, tạo mảng có index bằng ID lớn nhất là không khả thi. Muốn dùng direct-address table phải chứng minh:

- Miền ID đủ nhỏ để cấp phát.
- Dữ liệu thưa được biểu diễn bằng validity bitmap/sentinel không mơ hồ.
- Không có ID âm, out-of-range hoặc collision khi nén ID.
- Mapping giữa external ID và index ổn định theo version.

Không đổi ID bên ngoài thành số thứ tự nội bộ mà không kiểm invariants, vì sẽ tạo lỗi tham chiếu hoặc security boundary.

## 11. Trường hợp N+1 truy vấn: tối ưu layout không giải quyết round trips

Trong một service, thuật toán thiếu hiệu quả có thể nằm ở **cách gọi database**, không nằm trong vòng lặp CPU.

Ví dụ endpoint lấy 500 học viên, rồi gọi riêng database cho từng người để lấy khóa học của họ:

~~~text
query learners           -> 1 round trip
for each learner:
    query enrolledCourse  -> 500 round trips
~~~

Nếu độ trễ một round trip là `L`, phần độ trễ do truy vấn tuần tự có thể xấp xỉ `(N+1)L`, chưa tính xử lý DB. Không cần giả định con số `L` cụ thể để thấy nguồn gốc vấn đề.

Chuyển bản ghi Java từ object sang mảng có thể giảm GC của bước sau, nhưng không làm biến mất 500 round trips.

### 11.1. Dùng query phù hợp với tính đa trị

Một cách có thể là batch query:

~~~sql
-- Minh họa SQL; driver cần binding danh sách IDs an toàn.
SELECT learner_id, course_id
FROM enrollments
WHERE learner_id IN (:learnerIds);
~~~

Hoặc dùng `JOIN` theo nhu cầu và index của database. Nhưng:

- Một query có tập IDs cực lớn cũng có giới hạn parameter/plan.
- Join có thể nhân bản row nếu quan hệ một–nhiều; không được lặng lẽ đổi semantics.
- Cần kiểm query plan, index, row count, cardinality estimates và transaction isolation.
- Paginated data cần xác định thứ tự, nhất quán và batch size.
- Batch queries có thể cần chunk theo giới hạn của driver/DB.

Mục tiêu là **giảm round trips mà vẫn giữ dữ liệu đúng**, không phải tuyên bố “một query luôn nhanh hơn mọi trường hợp”.

### 11.2. Dấu hiệu và phép đo nên dùng

| Metric | Scan/lookup CPU | N+1 database |
|---|---|---|
| CPU profiler | Nhiều vòng duyệt, comparisons | Có thể thấp vì thread đang chờ |
| DB query count | Ít hoặc không liên quan | Tăng theo số rows |
| Tracing spans | Một span compute dài | Hàng trăm spans truy vấn |
| Rows/bytes transferred | Phụ thuộc layout | Nhiều chuyến/round trips |
| Bottleneck ưu tiên | Data structure / algorithm | Query plan, batching, DB indexes |

Một báo cáo chỉ nói “CPU usage thấp” không chứng minh code hiệu quả. Nếu thread chờ I/O, chậm có thể do số lần gọi hoặc latency ở tầng khác.

## 12. Lặp lại phép tính dẫn xuất: tiền xử lý trước khi chỉnh vật lý

Một kiểu lỗi khác:

~~~typescript
// Ví dụ có danh sách học viên và danh sách điểm tất cả khóa.
for (const learner of learners) {
  const total = scores
    .filter(s => s.learnerId === learner.id)
    .reduce((sum, s) => sum + s.value, 0);
  result.push({ learnerId: learner.id, total });
}
~~~

Với `L` học viên và `S` bản ghi điểm, lọc toàn bộ danh sách cho từng learner có chi phí `O(L\times S)`. Chỉ chuyển `scores` từ array object sang hai cột primitive nhưng vẫn quét `S` lần cho mỗi learner thì **vẫn còn nhiều công việc thừa**.

### 12.1. Gộp một lượt theo khóa

~~~typescript
type Score = Readonly<{
  learnerId: string;
  value: number;
}>;

function totalByLearner(
  scores: readonly Score[]
): ReadonlyMap<string, number> {
  const totals = new Map<string, number>();
  for (const score of scores) {
    // Ở production, dữ liệu đã được validate theo domain:
    // ID không rỗng, value finite và miền tính tổng phù hợp.
    const old = totals.get(score.learnerId) ?? 0;
    totals.set(score.learnerId, old + score.value);
  }
  return totals;
}

function resultForLearners(
  learners: readonly { id: string }[],
  totals: ReadonlyMap<string, number>
): ReadonlyArray<{ learnerId: string; total: number }> {
  return learners.map(learner => ({
    learnerId: learner.id,
    total: totals.get(learner.id) ?? 0
  }));
}
~~~

Chi phí kỳ vọng là một lượt gộp `O(S)` và một lượt lấy kết quả `O(L)`, thay cho `O(LS)`, với giả định hash/map trung bình phù hợp.

### 12.2. Ngữ nghĩa của default 0 cần được công bố

Trong ví dụ, giả định nghiệp vụ quy định **học viên không có score record có tổng bằng 0**. Nếu “không có bản ghi” phải được phân biệt với “có điểm 0”, không được dùng `?? 0`; cần một biểu diễn như:

~~~typescript
type TotalState =
  | Readonly<{ kind: "missing" }>
  | Readonly<{ kind: "present"; value: number }>;
~~~

Đây là ví dụ cho nguyên tắc DOP: **đổi thuật toán vẫn phải bảo toàn hợp đồng dữ liệu**. Không làm nhẹ computation bằng cách xóa đi ý nghĩa của missing, null, duplicate hoặc thứ tự.

### 12.3. Tích lũy số thực có thể thay đổi kết quả ở mức bit

Nếu `value` là floating-point, phép gộp một lượt có thể thay thứ tự cộng so với phép lọc theo từng learner, nhất là khi trước đó dữ liệu được sắp xếp khác. Phép cộng IEEE 754 không kết hợp hoàn toàn do làm tròn:

\[
(a+b)+c \neq a+(b+c)
\]

trong một số trường hợp. Nếu domain là tiền, dùng fixed-point/decimal theo hợp đồng; nếu là thống kê, định nghĩa tolerance và kiểm numeric stability. Đừng báo “hai thuật toán tương đương” chỉ vì vài test với số nhỏ trùng nhau.

## 13. Graph và quan hệ: chọn cách lưu để phục vụ phép duyệt thực tế

Một đồ thị có `V` đỉnh, `E` cạnh. Muốn lấy hàng xóm của một đỉnh mà mỗi lần phải quét **toàn bộ E cạnh**, chi phí duyệt nhiều đỉnh có thể trở thành rất lớn.

~~~text
Edge list:
  (u1,v1), (u2,v2), ...

Lấy hàng xóm của u:
  scan toàn bộ E cạnh,
  lọc source == u
~~~

Chuyển edge list từ object thành hai mảng `src[]`, `dst[]` giúp tính cục bộ khi quét, nhưng **nếu mỗi đỉnh vẫn quét toàn E**, số công việc logic vẫn lớn.

### 13.1. Adjacency lists hoặc CSR

Có thể xây adjacency index, hoặc biểu diễn **Compressed Sparse Row (CSR)**:

~~~text
offsets: [0, 2, 3, 5]
targets: [1, 2, 0, 0, 1]

neighbors(0) = targets[0:2]
neighbors(1) = targets[2:3]
neighbors(2) = targets[3:5]
~~~

Tìm hàng xóm đỉnh `u` bằng slice `targets[offsets[u] .. offsets[u+1])`, chi phí tỷ lệ bậc của đỉnh, thay vì scan toàn E cho mọi truy vấn.

Đây là ví dụ đặc biệt hay: **cách biểu diễn vật lý** và **cấu trúc thuật toán** kết hợp rất chặt. CSR vừa làm dữ liệu liên tục vừa cho phép **truy cập đúng vùng cần**, giảm cả chi phí mỗi lần truy cập lẫn tổng số công việc.

### 13.2. CSR không tốt cho mọi loại workload

- Với đồ thị tĩnh hoặc cập nhật theo batch, CSR có thể hiệu quả.
- Với đồ thị liên tục thêm/xóa cạnh, cập nhật CSR trực tiếp có thể đắt.
- Nếu cần truy vấn cạnh ngược, có thể cần thêm transpose/index riêng.
- Đồ thị có multi-edges, self-loops và thứ tự neighbors phải được đặc tả.
- Các offsets phải monotonic, nằm trong bounds và khớp targets length.

Một thiết kế DOP tốt chọn **mô hình truy cập và cấu trúc quan hệ** trước khi tinh chỉnh alignment/SIMD, nhưng không tách hai vấn đề đến mức bỏ qua sự tương tác giữa thuật toán và layout.

## 14. Khi nào tối ưu memory layout lại là lựa chọn đúng?

Không nên hiểu bài này thành “không tối ưu AoS/SoA”. Có nhiều trường hợp thuật toán đã đủ hợp lý và **chi phí phần cứng trên mỗi phần tử** mới là nút thắt.

| Workload | Tình huống | Tối ưu layout có thể phù hợp |
|---|---|---|
| Quét một triệu số để tính tổng | `O(N)` gần mức tối thiểu vì phải đọc mọi số | Primitive arrays, vectorization, alignment |
| Tính vị trí cho một triệu particles | Mỗi particle cần cập nhật một lần | SoA cho các cột nóng x/y/vx/vy |
| Lọc số lượng lớn rows theo một trường | Mỗi row phải được xét | Columnar scan, bitmap, SIMD compare |
| Xử lý ECS theo component | Chỉ cần một nhóm component | Archetype/chunk, dense component arrays |
| Join hai streams đã sắp | Merge join `O(N+Q)` | Sequential layout để tối ưu bandwidth |
| Index lookup đã giải bài toán truy cập | Lookup count không còn thừa | Primitive hash tables, compact nodes, cache locality |

### 14.1. Bằng chứng nên có

Trước khi đổi layout:

1. Thu profile hoặc đo cho thấy phần nóng là kernel đang cân nhắc.
2. Kiểm số thao tác đã hợp lý theo bài toán.
3. Ước lượng working set và bytes accessed.
4. Xác định bố trí hiện tại có pointer indirection/boxing/đọc field lạnh không.
5. Đặt giả thuyết measurable: SoA sẽ giảm bytes/op hoặc cache misses/op.
6. So với same algorithm + different layout, không so hai workload khác.
7. Đo thêm conversion, reset, GC, serialization và chi phí bảo trì.

### 14.2. Độ phức tạp thấp nhưng constant factors vẫn quan trọng

Ngay cả khi cả hai đều `O(N)`, chênh lệch giữa quét:

~~~text
AoS: Particle object references -> object header + fields
SoA: contiguous float[] x, y, vx, vy
~~~

có thể đáng kể với working set lớn. Nhưng JVM optimizer, escape analysis, object layout, CPU cache và việc kernel thực sự dùng trường nào quyết định kết quả. Không có speedup cố định chung cho mọi dự án.

### 14.3. Không ép mọi domain object thành SoA

Một cấu trúc dễ hiểu, ít dùng và không nằm trên đường nóng đôi khi nên giữ dạng record/object, vì chi phí viết mã chuyên biệt, migration, serialization và debugging có thể vượt lợi ích đo được.

Chọn layout theo **workload và ownership**: dữ liệu nghiệp vụ rõ hợp đồng là điều cốt lõi của DOP; bố trí vật lý chỉ là một quyết định triển khai.

## 15. Tiêu chí ưu tiên: profile trước, cải thiện bottleneck trước

Một lộ trình tối ưu có căn cứ thường bắt đầu bằng việc chia tổng latency/CPU-time theo giai đoạn:

~~~text
Request / Batch
  |
  +-- decode / validate
  +-- data access / lookup / join
  +-- business calculations
  +-- sorting / grouping
  +-- serialization / write
  '-- other: GC, lock, I/O wait
~~~

Ví dụ một báo cáo **giả định** cho job 1.000 ms:

| Giai đoạn | Thời gian giả định | Tỷ trọng |
|---|---:|---:|
| Lookup lồng nhau | 680 ms | 68% |
| Parse/validate | 90 ms | 9% |
| Tính điểm | 70 ms | 7% |
| Serialize/write | 110 ms | 11% |
| Khác | 50 ms | 5% |

Nếu nhóm chỉ tối ưu phép tính điểm 70 ms bằng SoA/SIMD và làm nó nhanh gấp đôi, tổng thời gian lý tưởng chỉ giảm khoảng 35 ms: từ 1.000 xuống ~965 ms, tức ~3,6% speedup về tổng. Ngược lại, lookup lồng nhau 680 ms là ứng viên ưu tiên nghiên cứu.

**Các số liệu trong bảng là ví dụ**, không phải profile thực tế. Tỷ lệ có thể đổi khi thay thuật toán, vì phần tiếp theo sẽ chiếm tỷ trọng lớn hơn.

### 15.1. Profile cho biết “ở đâu”, không tự nói “sửa thế nào”

Một CPU profiler có thể cho thấy `sumByObjectScan` chiếm phần lớn CPU samples. Từ đó có ít nhất hai giả thuyết:

- Mỗi so sánh quá đắt vì object layout/cache.
- Chương trình thực hiện **quá nhiều so sánh** vì mỗi event đều quét danh mục.

Thí nghiệm phân biệt là:

1. Giữ thuật toán quét, đổi layout AoS → SoA.
2. Giữ dữ liệu domain AoS, đổi sang index.
3. Nếu cần, đổi cả thuật toán và layout sau khi đã xác minh hiệu ứng riêng.

Nếu profiling chỉ cung cấp **thời gian tổng theo hàm**, hãy kết hợp đếm số lần gọi và số comparisons trên dataset thử. Một hot function do bị gọi sai hàng triệu lần không nên được “sửa” chỉ bằng inline hay SIMD.

### 15.2. Wall-clock latency có thể bị I/O/GC/lock che

Nếu thread chờ database, CPU profiler không luôn phản ánh đầy đủ nguồn gốc latency. Với service, dùng tracing spans, DB query counters, GC logs/JFR và metric queue/lock. Với kernel thuần, nhìn CPU profile, allocations và working set.

**Không dùng một số tổng hợp duy nhất** như “CPU 95%” hoặc “cache miss 20%” để tự động chọn một giải pháp. CPU cao có thể đến từ làm quá nhiều thao tác logic, memory stalls, GC hoặc spin locks.

## 16. Hiệu ứng bottleneck di chuyển sau mỗi cải thiện

Trước tối ưu:

~~~text
Total 1000 ms
  - lookup      700 ms
  - other       300 ms
~~~

Giả sử thay index làm lookup chỉ còn 70 ms, nhưng thêm build index 30 ms:

~~~text
Total 400 ms
  - index build  30 ms
  - lookup       70 ms
  - other       300 ms
~~~

Các con số là **tình huống giả định**. Phần “other” giờ chiếm 75% tổng thời gian. Một tối ưu layout tại bước scan cũ không còn quan trọng bằng tối ưu giai đoạn hiện tại.

### 16.1. Cải thiện lớn ở một phase không đảm bảo tuyến tính

Khi lookup nhanh hơn:

- CPU có thể bắt đầu chờ I/O hoặc lock nhiều hơn theo tỷ lệ.
- Batch có thể tạo output nhanh hơn khả năng ghi.
- Memory footprint của index có thể đẩy dữ liệu khác khỏi cache.
- GC có thể tăng nếu index được xây mới cho mỗi request.
- Nhiều worker cùng chia sẻ index có thể chịu contention nếu index bị mutate.

Do đó, **mỗi lần thay kiến trúc dữ liệu lớn phải profile lại**. Không theo đuổi vô hạn cùng một hotspot đã được loại bỏ.

### 16.2. Đổi algorithm làm giảm cache misses theo hai cơ chế

Nếu indexed lookup làm tổng thời gian giảm, profiler có thể cũng thấy **ít cache misses tổng cộng**. Điều đó không nhất thiết nghĩa mỗi lookup có locality tốt hơn: có thể đơn giản vì chương trình **không còn đọc tỷ tỷ entry**.

Nên tách:

- `cacheMissesPerOperation`: số misses mỗi request/batch.
- `cacheMissesPerLogicalAccess`: khi có thể xác định/đếm logical accesses.
- `instructionsPerOperation` và số lần lookup.
- `bytesAllocatedPerOperation` và working-set footprint.

Không lấy “cache misses giảm” làm bằng chứng độc nhất rằng **bố trí bộ nhớ** là nguyên nhân; đây có thể là kết quả thứ cấp của thay thuật toán.

## 17. Benchmark công bằng với JMH: cùng workload, khác biến cần kiểm

Đoạn `main` ở mục 8 minh họa tính đúng và cách bấm giờ cơ bản. Để đo nghiêm túc trên JVM, có thể dùng **Java Microbenchmark Harness (JMH)** hoặc framework tương đương, nhiều forks, warm-up và bộ dữ liệu xác định.

Mục tiêu:

- Cùng `N, Q, seed` cho tất cả các phương án.
- Tạo data fixture một lần ở `Level.Trial`.
- Đo lookup-only và build+lookup **ở hai benchmark khác nhau**.
- Trả kết quả cho harness sử dụng để tránh dead-code elimination.
- Kiểm tính đúng bằng oracle **trước khi** chấp nhận số timing.

### 17.1. Ví dụ cấu trúc JMH

Khung sau tham chiếu tới `AlgorithmBeforeLayoutDemo` ở mục 8, nên hai class phải nằm cùng package (hoặc sửa visibility/namespace tương ứng). Cần dependency/build JMH; không chạy độc lập bằng `javac` trần.

~~~java
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 4, time = 1)
@Measurement(iterations = 6, time = 1)
@Threads(1)
public class CourseLookupBench {

    @State(Scope.Thread)
    public static class Data {
        @Param({"100", "3000", "10000"})
        public int n;

        @Param({"1000", "20000"})
        public int q;

        @Param({"11", "42"})
        public long seed;

        AlgorithmBeforeLayoutDemo.Fixture fixture;
        AlgorithmBeforeLayoutDemo.Columns columns;
        Map<Integer, Integer> index;

        @Setup(Level.Trial)
        public void setup() {
            fixture = AlgorithmBeforeLayoutDemo.generate(
                n, q, seed
            );
            AlgorithmBeforeLayoutDemo.requireUniqueCourses(
                fixture.courses()
            );
            columns =
                AlgorithmBeforeLayoutDemo.convertToColumns(
                    fixture.courses()
                );
            index = AlgorithmBeforeLayoutDemo.buildIndex(
                fixture.courses()
            );

            long expected = fixture.expectedTotal();
            if (AlgorithmBeforeLayoutDemo.sumByObjectScan(
                    fixture.courses(), fixture.events()
                ) != expected ||
                AlgorithmBeforeLayoutDemo.sumByColumnScan(
                    columns, fixture.events()
                ) != expected ||
                AlgorithmBeforeLayoutDemo.sumByIndex(
                    index, fixture.events()
                ) != expected) {
                throw new IllegalStateException(
                    "Algorithms differ in result"
                );
            }
        }
    }

    @Benchmark
    public long scanObjects(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByObjectScan(
            d.fixture.courses(), d.fixture.events()
        );
    }

    @Benchmark
    public long scanColumns(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByColumnScan(
            d.columns, d.fixture.events()
        );
    }

    @Benchmark
    public long indexedLookup(Data d) {
        return AlgorithmBeforeLayoutDemo.sumByIndex(
            d.index, d.fixture.events()
        );
    }

    @Benchmark
    public long buildAndLookup(Data d) {
        Map<Integer, Integer> fresh =
            AlgorithmBeforeLayoutDemo.buildIndex(
                d.fixture.courses()
            );
        return AlgorithmBeforeLayoutDemo.sumByIndex(
            fresh, d.fixture.events()
        );
    }
}
~~~

Trong đó:

| JMH method | Trong vùng đo | Ngoài vùng đo |
|---|---|---|
| `scanObjects` | Quét `Course[]` mỗi event | Sinh fixture |
| `scanColumns` | Quét `ids[]` mỗi event | Chuyển AoS → SoA |
| `indexedLookup` | Tra `HashMap` mỗi event | Xây index |
| `buildAndLookup` | Xây index rồi tra events | Sinh fixture |

**Lưu ý:** `scanColumns` được quyền sử dụng layout đã chuẩn bị; muốn đánh giá pipeline từ AoS input thực, cần thêm method **convertToColumns + scan**. Đừng dùng `scanColumns` làm bằng chứng SoA có thể nhận input AoS miễn phí.

### 17.2. Vì sao có cả `indexedLookup` và `buildAndLookup`?

Trong service có catalog dùng lại hàng giờ, **lookup-only** có thể là con số gần với mỗi request sau khi index đã được dựng. Trong batch job chỉ tra một lần rồi giải phóng catalog, **build+lookup** mới gần tổng chi phí.

Thí nghiệm thiếu một trong hai dễ dẫn đến kết luận sai:

~~~text
Index reuse dài hạn:
  build once -> thousands of batches

One-shot processing:
  build -> one batch -> discard
~~~

Với catalog cập nhật thường xuyên, còn có chi phí incremental maintenance/invalidation. Phải đưa vào mô hình nếu đó là đường nóng thực tế.

### 17.3. Cách đọc số đo JMH

Nếu output là `us/op`, một operation của ví dụ xử lý **Q sự kiện**. `q=1000` và `q=20000` không thể so trực tiếp như cùng lượng việc. Có thể báo thêm:

\[
\mathrm{events/s} =
\frac{Q}{T_{\mathrm{op}}\text{ (giây)}}.
\]

Khi thao tác có cả build index, report nên ghi rõ **N và Q**. Không trích `ns/op` khỏi context rồi gọi nó là chi phí một event.

### 17.4. Giới hạn của ví dụ JMH

- `@State(Scope.Thread)` dùng một fixture/working state riêng cho mỗi JMH worker. Điều này phù hợp với xử lý độc lập, không mô phỏng shared mutable index có cập nhật đồng thời.
- `HashMap` chỉ đọc sau setup; điều đó an toàn với cấu trúc được publish theo cơ chế JMH, nhưng không kiểm vấn đề cập nhật index thời gian thực.
- Nếu `N=10000, Q=20000`, scan có thể tốn nhiều thời gian; chọn measurement window hợp lý cho từng workload.
- Các flags JIT/GC, CPU/NUMA, seed và parameter combinations phải được ghi vào report.
- Output trả về để harness quan sát; correctness kiểm riêng ở setup, tránh assertions/console I/O trong timed method.

### 17.5. Cách thu thêm bằng chứng ngoài wall-clock

Với JVM, cân nhắc:

- JFR/GC logs để phân tích allocation, pause, thread states và compilation.
- Profiler CPU sampling để tìm thời gian thực sự nằm ở đâu.
- Hardware counters qua công cụ phù hợp để đánh giá instructions/cache/branches.
- Heap profile hoặc `-prof gc` trong JMH (khi hỗ trợ) để quan sát allocations.
- End-to-end load test để xem latency p95/p99, throughput và database round trips.

**Không bật mọi instrumentation cho một run rồi coi thời gian tương đương không profile**. Instrumentation có overhead; giữ baseline riêng và gắn trace với đúng process/fork.

## 18. Ngưỡng hòa vốn: thuật toán tốt còn phụ thuộc quy mô và khả năng tái sử dụng

Một index được xây từ danh mục phải trả chi phí khởi tạo. Với những phép đo **được tạo từ cùng workload** và có thể so về ngữ nghĩa:

\[
T_{\mathrm{scan}}(Q) = Qc_s,\quad
T_{\mathrm{index}}(Q) = B + Qc_i,
\]

trong đó:

- `c_s`: chi phí scan trung bình cho một query trên catalog kích thước cố định `N`.
- `c_i`: chi phí lookup trung bình khi index đã tồn tại.
- `B`: chi phí xây index một lần cho catalog hiện tại.

Nếu `c_s > c_i`, số query hòa vốn gần đúng:

\[
Q^* = \frac{B}{c_s-c_i}.
\]

### 18.1. Ví dụ giả định có đơn vị rõ

Giả sử một thí nghiệm thật trong tương lai có thể cho các **giá trị minh họa** sau (chưa đo ở bài này):

~~~text
Build index:      B   = 2.0 ms
Scan one query:   c_s = 15.0 µs
Index one query:  c_i = 0.4 µs
~~~

Khi đó:

\[
Q^* \approx \frac{2000\ \mu s}{15.0-0.4\ \mu s}
       \approx 137\text{ queries}.
\]

Nếu số truy vấn ít hơn khoảng này và chỉ dùng index một lần, quét tuyến tính có thể thắng về tổng thời gian theo mô hình giả định. Nếu có hàng chục nghìn truy vấn, index nhiều khả năng có lợi. **Đây không phải ngưỡng cố định**: `c_s` phụ thuộc `N` và phân bố key, còn `c_i`/`B` phụ thuộc hash, JVM, cache và GC.

### 18.2. Tính đến reuse count và cập nhật

Với `R` batches, mỗi batch có `Q` queries và catalog không đổi:

\[
T_{\mathrm{index},R} \approx B + RQ c_i,
\]
\[
T_{\mathrm{scan},R} \approx RQ c_s.
\]

Nếu catalog được cập nhật sau mỗi batch, thêm chi phí duy trì:

\[
T_{\mathrm{index},R} \approx B + RQ c_i
                          + \sum_{j=1}^{R} M_j,
\]

với `M_j` là chi phí update/invalidation/snapshot publish. Một index có nhiều readers và writer riêng cũng cần protocol nhất quán; không giả định `M_j=0`.

### 18.3. Memory budget cũng là một ngưỡng

Giả sử index tăng peak heap thêm 400 MB trên container giới hạn RAM. Dù lookup nhanh, hệ thống có thể GC thường xuyên, paging hoặc bị OOM. Một lựa chọn O(log N) dùng mảng đã sort nhưng gọn có thể **tốt hơn end-to-end**.

Vì vậy, quyết định phải cân bằng:

~~~text
Total latency / throughput
  + index build + updates
  + memory footprint / GC
  + data consistency / implementation complexity
  + workload size and reuse count
~~~

Không có cấu trúc dữ liệu “tốt nhất” nếu chưa nêu workload và tài nguyên.

## 19. Kiểm tính đúng khi thay thuật toán và layout

Khi tối ưu giảm số công việc, nguy cơ lớn nhất là **bỏ qua một trường hợp nghiệp vụ**. “Cùng time complexity” hay “cùng output hash” không đủ để chứng minh tương đương.

### 19.1. Các bất biến trong ví dụ khóa học

Đặt một contract cụ thể:

1. Mỗi `courseId` chỉ có một bản ghi catalog; duplicate là lỗi.
2. `points` là số nguyên dương trong miền công bố.
3. `Event.quantity` là số nguyên dương và không quá giới hạn định trước.
4. Mỗi `courseId` trong sự kiện phải tồn tại, nếu không phải trả lỗi rõ.
5. Mọi event hợp lệ được xử lý đúng **một lần**, kể cả khi nhiều event trỏ cùng khóa.
6. Tổng điểm tích lũy không được overflow miền kết quả theo chính sách; ví dụ dùng `long`.
7. Nếu output là một danh sách theo thứ tự sự kiện, không được tự reorder mà không phục hồi thứ tự đầu ra.
8. Catalog/index được dùng phải thuộc cùng snapshot/version.

Bất biến số 4 và 5 giải thích vì sao không được thay `get(id)` thành `getOrDefault(id,0)` hoặc dùng `distinct()` cho sự kiện trùng khóa: hai cách đều có thể làm kết quả sai.

### 19.2. Bảng test cần có

| Input | Kết quả mong đợi | Lỗi dễ gặp khi tối ưu |
|---|---|---|
| Catalog một khóa, một event | Đúng `points×quantity` | Sai index offset |
| Một khóa, nhiều event | Cộng đủ từng event | Dedup sự kiện ngoài contract |
| Key không tồn tại | Reject/route theo policy | Mặc định 0 rồi bỏ sự kiện |
| Catalog duplicate ID | Reject | Scan lấy first, map lấy last |
| Empty events | Tổng 0 | Crash vì assumption non-empty |
| Catalog lớn, IDs thưa | Kết quả đúng, không OOM | Direct-address quá rộng |
| Khóa đầu và cuối catalog | Cùng nghĩa | Off-by-one, tail loop SIMD |
| Totals vượt miền `int` | Dùng `long`/BigInt theo contract | Silent overflow |
| Cập nhật catalog khi query đang chạy | Snapshot nhất quán | Index cũ/đọc pha trộn |
| Chuỗi ID khác hoa/thường | Giữ identity theo schema | Normalization làm gộp khóa |

### 19.3. Reference implementation độc lập

Trong một dự án thực tế, nên giữ một implementation tham chiếu đơn giản, dù chậm, để kiểm trên dataset nhỏ:

~~~text
Small fixture có thể tính bằng tay:

Catalog:
  (course 10, points 2)
  (course 20, points 5)

Events:
  (course 20, quantity 3) => 15
  (course 10, quantity 2) => 4
  (course 20, quantity 1) => 5

Expected total = 24
~~~

Sau đó kiểm các phương án AoS scan, SoA scan, HashMap và sorted merge đều cho cùng giá trị 24. Với event trùng khóa, không được chỉ cộng một lần.

### 19.4. Property và metamorphic tests

Có thể nêu các tính chất:

- **Permutation catalog:** khi ID duy nhất, hoán vị thứ tự catalog không làm đổi tổng điểm.
- **Split events:** nếu tổng trên số nguyên không overflow, xử lý hai batch riêng rồi cộng kết quả bằng xử lý một batch ghép.
- **Duplicate event:** thêm cùng một event hợp lệ lần nữa làm tổng tăng đúng lượng `points×quantity`, không phải 0.
- **SoA conversion:** chuyển AoS → SoA không đổi cặp `(id,points)` tương ứng.
- **Index rebuild:** với cùng immutable catalog, index tạo lại cho kết quả lookup tương đương.
- **Versioned snapshot:** update catalog và rebuild index phải publish đồng bộ, không trộn phiên bản.

Các property chỉ đúng khi hợp đồng cho phép. Ví dụ tổng số thực có thể đổi bit khi reorder, hoặc việc xử lý event có side effect không lũy đẳng nên không thể tự chia/ghép tùy ý.

### 19.5. Dữ liệu cũ hoặc chưa được xác thực

Trước khi đưa ID/points từ JSON, DB hoặc message queue vào primitive arrays, phải kiểm:

- Kiểu số, safe integer, miền giá trị.
- Missing/null và default theo contract.
- Duplicate IDs và referential integrity.
- Schema version/units.
- Khả năng chuyển sang `Int32Array`/`int[]` mà không cắt/tràn.

Một mảng typed có thể **làm dữ liệu trông hợp lệ** sau khi đã cắt giá trị lỗi. Điều này khiến phép tối ưu layout che lỗi nguồn, đặc biệt nguy hiểm khi result của benchmark vẫn “hợp lệ” trên một vài fixture đơn giản.

## 20. Refactor theo thứ tự: không thay ba thứ cùng lúc

Một cách tiếp cận an toàn:

~~~text
Baseline đúng và đã đo
        |
   1. Tìm bottleneck
        |
   2. Giảm công việc thừa
      - index, grouping, query plan
      - tránh N+1 và tính lặp
        |
   3. Kiểm correctness + profile lại
        |
   4. Nếu memory/GC vẫn nóng:
      - SoA, compact columns
      - chunks, SIMD, reuse buffers
        |
   5. Kiểm lại end-to-end và chi phí duy trì
~~~

### Bước 1 — Viết lại câu hỏi thành giả thuyết

Ví dụ: “Trong một batch 20.000 event, hơn 50% CPU nằm ở vòng tìm `courseId` trong 3.000 catalog entries. Có thể giảm số comparisons từ `O(NQ)` xuống một lượt build + `Q` lookup bằng index.”

Câu này có đơn vị dữ liệu và một giả thuyết kiểm được. “Dùng SoA để nhanh hơn” chưa chỉ rõ bottleneck nào.

### Bước 2 — Tạo fixtures và oracle

Lưu seed, `N`, `Q`, hit ratio, duplicate policy, expected values và code version. Test cả nhỏ/lớn, vài sự kiện missing/trùng như negative cases.

### Bước 3 — Đo baseline đủ chi tiết

Tách parse/build/lookup/compute/write. Đo wall-clock, CPU samples, allocation, GC và DB round trips tùy ứng dụng. Nếu đầu vào có nhiều phiên bản schema, tất cả phải đi qua cùng logic normalize trước khi benchmark kernel.

### Bước 4 — Thay **một** yếu tố

Giữ AoS và chuyển scan sang index. Không đồng thời đổi toàn bộ domain schema, chuyển SoA, đổi JDK và tăng thread count. Nếu phải thiết kế lại rộng hơn, ghi riêng từng cấu hình để biết điều gì tạo lợi ích.

### Bước 5 — Kiểm correctness và tính nhất quán

Test duplicate/missing, boundaries, long total, snapshot version, ordering, aliasing. Với DB, kiểm transaction/conditional updates và query semantics.

### Bước 6 — Profile lại sau thay đổi

Nếu lookup không còn nóng, xem GC, memory bandwidth, serialization hoặc I/O. Khi layout vẫn chiếm phần lớn, mở thí nghiệm thứ hai chỉ thay physical layout.

### Bước 7 — Đo end-to-end và quyết định

Đưa lại build index, conversion, reset, allocation, GC và write cost vào thước đo. Kết luận chỉ áp dụng cho workload, môi trường và reuse count đã kiểm.

## 21. Case study: tối ưu nhầm chỗ trong hệ thống báo cáo học tập

Giả sử một nhóm xây tính năng báo cáo điểm cho một triệu sự kiện học viên. Dữ liệu được biểu diễn:

~~~typescript
type LearningEvent = Readonly<{
  learnerId: string;
  courseId: string;
  quantity: number;
}>;

type CourseRule = Readonly<{
  id: string;
  pointsPerUnit: number;
}>;
~~~

Đối với mỗi event, code dùng `rules.find(r => r.id === event.courseId)` để lấy quy tắc, tính `quantity × pointsPerUnit`, rồi cộng theo learner. Danh mục có nhiều chục nghìn course rules.

### 21.1. Phương án ban đầu

~~~typescript
function reportSlow(
  rules: readonly CourseRule[],
  events: readonly LearningEvent[]
): Map<string, number> {
  const total = new Map<string, number>();
  for (const e of events) {
    const rule = rules.find(r => r.id === e.courseId);
    if (rule === undefined) {
      throw new Error("UNKNOWN_COURSE");
    }
    total.set(
      e.learnerId,
      (total.get(e.learnerId) ?? 0) +
        e.quantity * rule.pointsPerUnit
    );
  }
  return total;
}
~~~

Với `R` rules và `E` events, phần tra cứu có chi phí `O(RE)`. Các vòng xử lý score theo learner dùng `Map` nhưng **lookup catalog vẫn lặp tuyến tính**.

### 21.2. Sai lầm đầu tiên: “chuyển rule thành SoA là đủ”

Nhóm chuyển:

~~~text
rules:
  [{id, pointsPerUnit}, ...]

thành:
  ruleIds[]
  pointsPerUnit[]
~~~

rồi viết vòng `for (i=0; i<ruleIds.length; i++)` cho **mỗi event**. Số object dereference có thể giảm và CPU có thể dùng cache tốt hơn, nhưng **độ phức tạp vẫn O(RE)**. Khi quy mô tăng, vấn đề chính còn nguyên.

### 21.3. Phương án sửa thuật toán

~~~typescript
function buildCourseRules(
  rules: readonly CourseRule[]
): ReadonlyMap<string, number> {
  const index = new Map<string, number>();
  for (const rule of rules) {
    if (index.has(rule.id)) {
      throw new Error("DUPLICATE_COURSE");
    }
    index.set(rule.id, rule.pointsPerUnit);
  }
  // Ownership của index cần thuộc reader pipeline trong suốt snapshot.
  return index;
}

function reportIndexed(
  ruleIndex: ReadonlyMap<string, number>,
  events: readonly LearningEvent[]
): Map<string, number> {
  const total = new Map<string, number>();
  for (const e of events) {
    const points = ruleIndex.get(e.courseId);
    if (points === undefined) {
      throw new Error("UNKNOWN_COURSE");
    }
    total.set(
      e.learnerId,
      (total.get(e.learnerId) ?? 0) +
        e.quantity * points
    );
  }
  return total;
}
~~~

Với hashing hợp lý, tổng chi phí kỳ vọng là build `O(R)` + xử lý `O(E)`. Nhưng Map có memory overhead; khi chạy nhiều batch, nên tính việc **tái sử dụng index** và chính sách refresh khi rules đổi.

Đây là ví dụ về **tách xử lý khỏi biểu diễn**:

- `CourseRule[]` và `LearningEvent[]` là các hợp đồng dữ liệu logic.
- `buildCourseRules` dựng **dữ liệu dẫn xuất**.
- `reportIndexed` là phép biến đổi dữ liệu theo batch, không tự gọi DB.
- Repository/stream layer phụ trách version/snapshot và side effects.

### 21.4. Rủi ro thứ hai: Map cũ hoặc dữ liệu không hợp lệ

Giả sử course points thay đổi nhưng index được giữ mãi. Báo cáo có thể nhanh, song sai.

Thiết kế đáng tin cần:

~~~text
catalogSnapshotV10
    |
    +-- rules v10
    +-- index v10

apply events against catalogSnapshotV10
~~~

Không dùng rules v11 với index v10. Nếu rules có thể thay trong lúc batch xử lý, chọn quy tắc snapshot nhất quán hoặc giao dịch/version gate.

**Lưu ý:** TypeScript `ReadonlyMap` chỉ ngăn mutation methods qua type ở nơi được type-check. Nó không “đóng băng” backing Map ở runtime; bên còn giữ tham chiếu `Map` mutable vẫn có thể sửa dữ liệu. Ownership/atomic snapshot handoff phải được kiểm soát thực tế.

### 21.5. Bảng kết quả quyết định cần có

| Kịch bản | Metric | Câu hỏi |
|---|---|---|
| Scan AoS | Time/event và total | Baseline có bao nhiêu lần quét? |
| Scan SoA | Time/event và conversion cost | Layout giảm hệ số bao nhiêu? |
| Index build | Time, allocated bytes, peak memory | Build có đáng với số batch không? |
| Indexed processing | Time/event, misses, correctness | Giảm số công việc bao nhiêu? |
| Index + processing | End-to-end time | One-shot workload có thực sự tốt? |
| Cache refresh | Consistency, latency, allocation | Giá phải trả khi rules thay đổi? |
| Mixed real traffic | p95 latency, throughput, GC | Lợi ích có giữ trong service không? |

### 21.6. Khi nào mới chuyển index sang dạng primitive?

Sau khi `reportIndexed` đã giải nút thắt quét lặp, profiler có thể cho thấy string hash/map lookups vẫn tốn chi phí lớn. Khi đó có thể:

- Map external IDs thành dense integer IDs tại boundary.
- Dùng primitive index hoặc dictionary encoding có hợp đồng rõ.
- Gom events theo course key nếu làm nhiều phép tính trên mỗi nhóm.
- Chuyển amounts/flags sang arrays để xử lý các phép aggregate còn lại.
- Đo lại chi phí dictionary build, lookup và snapshot memory.

**Đây mới là giai đoạn tối ưu layout sau khi đã giảm công việc thừa.**

## 22. Ma trận lỗi thường gặp

| Lỗi tư duy/triển khai | Vì sao sai | Hướng khắc phục |
|---|---|---|
| “Ứng dụng chậm vì object” mà chưa profile | Có thể là `O(NQ)` hoặc DB wait | Đo phase/hotspot/call count |
| AoS → SoA nhưng giữ vòng quét lồng | Giảm hệ số, không giảm số lần scan | Xem index/join/grouping |
| Đặt `@Benchmark` quanh code path khác nghiệp vụ | So hai workload không tương đương | Viết operation contract và oracle |
| Chỉ tính lookup, không tính build index | One-shot workload bị đánh giá lạc quan | Đo lookup-only và build+lookup |
| Dùng HashMap cho mọi kích thước | Overhead có thể lớn với N nhỏ | Thử scan, binary search, direct array |
| Không xét phân bố hit/miss | Scan best-case khác worst-case | Sinh fixtures theo tỷ lệ production |
| Nhìn Big-O rồi suy speedup cụ thể | Big-O không phải thời gian | Benchmark nhiều size/seed |
| Cùng lúc đổi JDK, layout và thuật toán | Không biết cái gì có tác dụng | Thử từng biến hoặc factorial design |
| Chạy benchmark khi output sai | Tối ưu có thể bỏ việc | Golden fixtures, property tests |
| Đếm cache misses, không đếm logic accesses | Nhầm kết quả phụ với nguyên nhân | Xem instructions/lookup count |
| Dùng fixture không có duplicate khi production có | Che lỗi semantics của index | Test duplicates và policy |
| Dùng `map.getOrDefault(id,0)` | Missing bị biến thành score 0 | Từ chối/biểu diễn unknown rõ |
| Dùng `put` cho catalog ID trùng | Last-wins lặng lẽ | Validate uniqueness |
| Sort IDs riêng khỏi giá trị SoA | Mất ghép cặp cột | Reorder toàn row/columns đồng bộ |
| Sort events mà không giữ ordering contract | Output order có thể đổi | Giữ row indices hoặc restore |
| Trộn catalog/index khác phiên bản | Dữ liệu nhanh nhưng sai | Versioned immutable snapshots |
| Hash index tạo lại mỗi query | Setup phí lớn | Reuse theo lifetime phù hợp |
| Cache vô hạn không invalidation | Sai kết quả, memory leak | Bounded cache/versioning |
| Thay O(N²) CPU bằng N+1 database requests | Chậm vì network/DB | Batch query, join/index |
| Quên GC, boxing và heap của HashMap | RAM/latency p99 tăng | Đo allocation/peak memory |
| Tràn `int` khi tổng sự kiện lớn | Kết quả sai, test nhỏ không thấy | `long`/decimal và boundary tests |
| Gộp float làm đổi thứ tự cộng | Kết quả bit-level khác | Domain-defined numerical policy |
| Chọn SoA mọi nơi kể cả code lạnh | Độ phức tạp bảo trì tăng | Tối ưu hot paths theo bằng chứng |
| Thấy cải thiện ở microbenchmark rồi suy toàn hệ thống | Bỏ parse, conversion, I/O và GC | End-to-end cùng workload |
| Không profile lại sau khi sửa lookup | Bottleneck đã chuyển chỗ | Đo lại pipeline và ưu tiên mới |
| Tăng thread thay đổi ownership/ordering | Race, false sharing, semantic drift | Phân hoạch, đồng bộ và kiểm correctness |
| “SIMD tự động giúp nhanh số lane lần” | Memory bandwidth, tails, dependency | Kiểm vectorization và số đo |

### 22.1. Câu hỏi phản biện khi review tối ưu layout

Khi review một pull request “optimize layout”, hãy hỏi:

> Có thể giảm **số phần tử phải xét hoặc số lần phải xét** trước khi giảm chi phí xét từng phần tử không?

Nếu câu trả lời là có, yêu cầu ít nhất một phương án thay algorithm/plan để so. Nếu không, đừng phủ nhận tối ưu layout: hãy chuyển sang đo cache/GC/vectorization.

## 23. Cây quyết định chọn hướng tối ưu

~~~text
Chương trình chậm
      |
      v
Output và workload đã xác minh đúng?
      | không
      +---> Sửa correctness / fixture trước
      |
      | có
      v
Thời gian chủ yếu ở I/O/DB/network/lock?
      | có
      +---> Query plan, batching, giảm round trips,
      |     synchronization và ownership
      |
      | không hoặc đã xử lý
      v
Có vòng lặp tính lại cùng việc, scan lồng nhau?
      | có
      +---> Index, grouping, merge, memoization,
      |     chọn thuật toán phù hợp
      |
      | không hoặc đã xử lý
      v
Kernel đã gần số thao tác tối thiểu?
      | chưa
      +---> Tìm pruning, early exit, sparse algorithm
      |
      | đã gần
      v
Profiler chỉ ra memory/GC/cache/SIMD bottleneck?
      | có
      +---> SoA, primitive arrays, chunking, SIMD,
      |     buffer reuse; đo cùng workload
      |
      | chưa rõ
      +---> Thu bằng chứng bổ sung; chưa tối ưu mù
~~~

Cây này là **quy trình gợi ý**, không phải máy chẩn đoán tuyệt đối. Một pipeline có thể đồng thời bị giới hạn bởi cả algorithmic work và memory bandwidth; đôi khi giải pháp tốt nhất kết hợp **giảm số lần truy cập** với **bố trí truy cập liên tục**.

## 24. Bài tập thực hành

### Bài tập A — Đếm công việc trước khi đổi layout

Một service có 20.000 course rules và 200.000 events, mỗi event tra khóa bằng quét tuyến tính. Giả sử phần lớn lookup tìm trúng ở vị trí phân bố đều. Hãy ước lượng số phép so sánh và giải thích vì sao chuyển các rule sang `int[] ids` không thay bậc độ phức tạp.

**Tiêu chí đạt:** ước lượng khoảng `200.000 × 10.000 = 2 tỷ` so sánh; hiểu số thật phụ thuộc phân bố và early exit; mô tả một phương án index.

### Bài tập B — Biên dịch và kiểm tính đúng ví dụ Java 17

Dùng `AlgorithmBeforeLayoutDemo.java` ở mục 8. Chạy ba cách xử lý cùng fixture và kiểm `PASS`. Thay `N` lần lượt bằng 100, 3.000 và 10.000; giữ `Q` cố định, ghi kết quả thời gian nhưng **không kết luận từ một lượt đo**.

**Tiêu chí đạt:** mọi variant tính cùng expected total, không tạo lại events riêng cho mỗi phương án, phân biệt thời gian build index và thời gian lookup.

### Bài tập C — Hòa vốn index

Cho giả định `B=3 ms`, `c_s=25 µs/query` và `c_i=1 µs/query`. Tính ngưỡng `Q*` và chọn giải pháp sơ bộ cho các batch có 10, 100, 1.000 queries khi index không được dùng lại.

**Tiêu chí đạt:** đổi đơn vị cho thống nhất, tính `Q*=3000/(25−1)=125` queries; nhận ra ngưỡng là kết quả của **số liệu giả định**, phải đo trên máy thật và tính memory.

### Bài tập D — Amdahl không cho phép phóng đại speedup

Một bước chỉ chiếm 15% tổng thời gian, được tối ưu nhanh hơn gấp 5 lần nhờ SoA. Tính speedup toàn pipeline theo Amdahl và phần trăm giảm thời gian. Sau đó phân tích trường hợp bước đang tối ưu thực ra bị gọi nhiều lần không cần thiết.

**Tiêu chí đạt:** `S≈1/(0.85+0.15/5)=1/0.88≈1.136` lần; tổng thời gian giảm lý tưởng 12%; đề xuất đo lại khi thay thuật toán để giảm số lần gọi.

### Bài tập E — N+1 database query

Endpoint trả 1.000 học viên, gọi một query riêng để lấy danh sách khóa học của từng người. Giải thích tại sao chuyển response sang columnar data không giải quyết vấn đề chính. Đề xuất batch query hoặc join, đồng thời xét nhiều khóa học trên mỗi học viên và pagination.

**Tiêu chí đạt:** phân biệt số round trips với chi phí decode Java, biết giữ cardinality/thứ tự, kiểm query plan và giới hạn tham số.

### Bài tập F — Sort hai cột cùng nhau

Cho dữ liệu:

~~~text
ids    = [30, 10, 20]
points = [ 3,  1,  2]
~~~

Hãy sort theo ID mà không làm sai cặp giá trị. Sau đó viết binary search lookup cho ID 20. Mô tả test cần có khi duplicate IDs hoặc ID không tồn tại.

**Tiêu chí đạt:** `ids=[10,20,30]` và `points=[1,2,3]`; không sort từng mảng độc lập; báo đúng kết quả missing/duplicate theo contract.

### Bài tập G — Kết quả có cùng nghĩa hay không?

Danh mục có hai row cùng `courseId=42` nhưng `points` lần lượt bằng 5 và 10. Baseline scan trả row đầu; HashMap với `put` trả row cuối. Cả hai xử lý 10.000 event nhưng tổng khác nhau.

**Yêu cầu:** giải thích nguyên nhân, chọn một chính sách có ý nghĩa cho dữ liệu trùng và viết negative test.

**Tiêu chí đạt:** không ép kết quả tương đương bằng cách chọn first/last tùy ý; xác thực uniqueness hoặc định nghĩa rõ nghiệp vụ đa trị.

### Bài tập H — Từ edge list sang CSR

Cho:

~~~text
V = 4
Edges = (0,1), (0,2), (1,2), (3,0), (3,1)
~~~

Tự xây `offsets[]` và `targets[]`, rồi lấy hàng xóm của đỉnh 3. So độ phức tạp khi hỏi hàng xóm của mọi đỉnh bằng edge-list scan và bằng CSR.

**Tiêu chí đạt:** một CSR hợp lệ có `offsets=[0,2,3,3,5]`, `targets=[1,2,2,0,1]`; thấy tổng số lần duyệt cạnh của full neighborhood enumeration giảm từ khoảng `O(VE)` xuống `O(V+E)`, với giả định các IDs đã chuẩn hóa.

### Bài tập I — JMH so thuật toán và layout

Viết bốn benchmark theo khung mục 17: object scan, column scan, indexed lookup, build-and-lookup. Chạy nhiều forks/seed/kích thước. Ghi rõ `N`, `Q`, đơn vị `op`, JDK, GC, heap và chi phí conversion.

**Tiêu chí đạt:** tách rõ overhead build/index; không dùng con số lookup-only để kết luận one-shot pipeline; có correctness và độ phân tán.

### Bài tập J — Sau khi loại scan, nút thắt nào còn?

Giả định job ban đầu 1.000 ms có lookup 700 ms và phần còn lại 300 ms. Sau khi dùng index, build=30 ms và lookup=70 ms. Tính total mới, speedup, rồi đề xuất metric để xác định bottleneck kế tiếp.

**Tiêu chí đạt:** total mới 400 ms, speedup 2,5 lần trên ví dụ; không tiếp tục tự tối ưu vòng scan đã biến mất, mà profile lại GC, serialization, I/O và phần tính điểm.

### Bài tập K — Nhận diện khi SoA đúng là bước tiếp theo

Một kernel cập nhật tọa độ 10 triệu particles, mỗi particle chỉ cần `x, y, vx, vy`. Độ phức tạp xử lý một lượt là `O(N)` và không có tính toán lặp dư. Hãy đề xuất AoS và SoA layout, phép đo cache/GC, xử lý SIMD và test kết quả.

**Tiêu chí đạt:** nhận ra không thể bỏ qua phần tử nếu mọi particle cần update; thử SoA theo workload, đo conversion/reset/heap, kiểm sai số floating-point và tail path.

### Bài tập L — Index có phiên bản và nhiều worker

Catalog v12 đã được build index v12. Trong lúc worker A đọc 100.000 events, worker B cập nhật rule và publish v13. Thiết kế cách đảm bảo A không đọc lẫn rules v12 và index v13. Mô tả khi nào cần copy-on-write, snapshot ownership hoặc transaction.

**Tiêu chí đạt:** mỗi batch dùng một snapshot nhất quán; không mutate index đang được readers truy cập; có kiểm thử concurrency và memory budget của việc giữ hai versions.

## 25. Checklist tự đánh giá

- [ ] Phân biệt số thao tác logic với chi phí xử lý một thao tác.
- [ ] Không mặc định mọi vấn đề hiệu năng của DOP là do memory layout.
- [ ] Tính/ước lượng `N, Q` và số truy cập khi thấy vòng lặp lồng.
- [ ] Biết `O(NQ)` khác `O(N+Q)` trong các điều kiện nào.
- [ ] Hiểu Big-O không suy ra trực tiếp millisecond hay speedup.
- [ ] Xét hit/miss rate, key skew, early exit và kích thước input.
- [ ] Không thay AoS → SoA mà bỏ qua thuật toán quét lặp.
- [ ] Hiểu Amdahl giới hạn lợi ích tối ưu một phần nhỏ của pipeline.
- [ ] Hiểu Roofline là mô hình về compute/memory, không thay CPU profile.
- [ ] Dùng profiling, tracing, query counts và allocations đúng nguồn bottleneck.
- [ ] So “cùng algorithm, khác layout” tách khỏi “khác algorithm”.
- [ ] Biết khi nào build hash index có lợi và khi nào overhead quá lớn.
- [ ] Ghi cả build cost, lookup cost, update/invalidation và reuse count.
- [ ] Không coi hash lookup là `O(1)` tuyệt đối trong mọi trường hợp.
- [ ] Cân nhắc sorted array, binary search, merge join hoặc direct addressing.
- [ ] Không sort một cột SoA độc lập làm sai quan hệ giữa các cột.
- [ ] Cân nhắc memory footprint, GC và boxing của cấu trúc index.
- [ ] Nhận ra N+1 database queries là vấn đề round trips/query plan.
- [ ] Không đổi cardinality, order hay null/missing semantics khi batch/join.
- [ ] Biết gộp kết quả theo khóa để tránh filter/quét lại nhiều lượt.
- [ ] Hiểu việc gộp floating-point có thể thay thứ tự làm tròn.
- [ ] Có ví dụ graph: edge list scan so với adjacency/CSR.
- [ ] Không cho dữ liệu duplicate IDs âm thầm đổi từ first-wins sang last-wins.
- [ ] Quy định rõ hành vi unknown key và kiểm negative cases.
- [ ] Không dùng cache/index cũ với catalog snapshot mới.
- [ ] Xác minh oracle độc lập và invariants trước khi so tốc độ.
- [ ] Test giới hạn `int`/`long`, ID thưa, empty input, duplicate và missing.
- [ ] Không so kernel-only của B với end-to-end của A.
- [ ] Ghi JDK/JVM, seed, N/Q, warm-up, forks, threads và GC.
- [ ] Nhận biết benchmark bị ảnh hưởng JIT, cache, NUMA và background load.
- [ ] Đo nhiều kích thước và hạt giống thay vì chọn một dataset thuận lợi.
- [ ] Đo lại sau mỗi lần thay thuật toán vì bottleneck có thể dịch chuyển.
- [ ] Chỉ chuyển SoA/chunk/SIMD khi hot kernel và dữ liệu thực sự phù hợp.
- [ ] Đưa conversion, reset, serialization, I/O và peak memory trở lại end-to-end.
- [ ] Chấp nhận giữ object/record ở code lạnh nếu không có lợi ích được đo.
- [ ] Có thể giải thích quyết định bằng dữ liệu, không bằng một khẩu hiệu kiến trúc.

## Kết luận

**Tối ưu bố trí bộ nhớ khi thuật toán vẫn là nút thắt chính** là một lỗi thường gặp trong lập trình hướng dữ liệu: chúng ta làm CPU đọc từng phần tử nhanh hơn, nhưng vẫn yêu cầu nó đọc **quá nhiều phần tử, quá nhiều lần**. AoS → SoA, chunking, batching hay SIMD có thể giảm chi phí mỗi lần thao tác, song không mặc nhiên biến một vòng scan `O(NQ)` thành một phép truy cập trực tiếp có chi phí nhỏ hơn về số lượng công việc.

Giải pháp không phải là bỏ qua bố trí bộ nhớ, mà là **đặt đúng thứ tự suy luận**: mô tả workload và invariants, đo tìm bottleneck, thay thuật toán hoặc truy vấn để loại công việc thừa, xác minh kết quả, rồi profile lại. Khi phần còn lại đã gần số công việc tối thiểu và profiler chỉ ra memory/cache/GC là giới hạn thực, hãy tối ưu layout bằng dữ liệu đo khách quan. Theo tinh thần DOP, hiệu năng tốt nhất thường đến từ **hợp đồng dữ liệu rõ ràng, cấu trúc truy cập phù hợp, quyền sở hữu nhất quán và phép đo công bằng**, không phải từ việc dùng mảng cột cho mọi bài toán.
