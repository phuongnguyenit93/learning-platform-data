# Tách dữ liệu đọc thường xuyên khỏi dữ liệu cập nhật hiếm

Một hệ thống học tập có thể đọc **số lượt ghi danh, tiến độ hoàn thành và số liệu tổng hợp** hàng nghìn lần mỗi giây, trong khi chỉ cập nhật **tên khóa học, danh mục, mô tả hoặc tác giả** vài lần mỗi ngày. Nếu mọi lượt tổng hợp tiến độ phải đi qua các object chứa hàng loạt trường văn bản và metadata không được dùng, chương trình có thể đọc dư dữ liệu, tăng cấp phát và đánh mất lợi thế về tính cục bộ bộ nhớ.

Trong **Data Oriented Programming (DOP)**, ta tổ chức dữ liệu theo **mẫu truy cập và vòng đời thay đổi**, không bắt buộc mọi trường thuộc cùng thực thể đều nằm trong một object có cùng chiến lược cập nhật. Một thiết kế thường gặp là giữ các cột được quét thường xuyên ở một **hot read model**, còn dữ liệu ít dùng hoặc ít cập nhật ở một **metadata model** khác, rồi nối chúng bằng định danh logic khi cần.

Tuy nhiên, **đọc thường xuyên** và **cập nhật hiếm** là hai tính chất độc lập. Một hệ số vật lý có thể được đọc mỗi khung hình nhưng chỉ thay đổi mỗi tháng; nó vẫn là dữ liệu *hot-read*. Bài này sẽ làm rõ cách phân loại, cách xây snapshot bất biến, quy tắc consistency và cách đo đạc để không biến một tối ưu có chủ đích thành cấu trúc phức tạp và chậm hơn.

Bài thuộc chương **Thiết kế theo dữ liệu** của module **DATA_ORIENTED_PROGRAMMING**. Ví dụ chính dùng Java 17; các nguyên tắc còn áp dụng cho SoA, ECS, hệ thống xử lý theo lô, read projections và những pipeline phù hợp SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân tích **tần suất đọc**, **tần suất cập nhật**, nhóm trường thường được dùng cùng nhau và độ mới cần thiết.
2. Phân biệt dữ liệu **hot-read**, **cold-read**, **hot-write** và **cold-write**, không đánh đồng các nhãn đó.
3. Thiết kế hot SoA chứa các cột số cần cho vòng quét và cold metadata được truy cập theo ID khi cần.
4. Giải thích sự khác biệt giữa **source of truth**, **read projection** và **cache**.
5. Sử dụng **immutable snapshot**, **copy-on-write** hoặc persistent/sharded structures theo tần suất thay đổi.
6. Hiểu cách versioning, consistency và invalidation ảnh hưởng đến kết quả khi nhiều consumer đọc ở những thời điểm khác nhau.
7. Triển khai Java 17 tách dữ liệu đọc nhiều khỏi metadata cập nhật hiếm, bảo toàn kết quả theo ID.
8. Đánh giá chi phí join, cấp phát, đồng bộ, cache, batch, ECS và lựa chọn layout bằng benchmark phù hợp.

## 2. Xuất phát từ workload, không chỉ từ lớp đối tượng

Giả sử một entity khóa học chứa:

```text
Course
  id
  title
  description
  category
  author
  enrolledLearners
  completedLearners
  active
  accessPolicy
  createdAt
```

Các consumer có hành vi khác nhau:

| Consumer | Trường thường đọc | Tần suất giả định |
| --- | --- | --- |
| Dashboard tổng hợp | `id`, `enrolledLearners`, `completedLearners`, `active` | Quét toàn bộ nhiều lần/giây |
| Trang chi tiết | `title`, `description`, `category`, số liệu của một ID | Theo request người dùng |
| Quản trị nội dung | `title`, `category`, `author`, `description` | Cập nhật vài lần/ngày |
| Kiểm tra quyền | `accessPolicy`, trạng thái hiện hành | Có thể phải kiểm tra thường xuyên |
| Hệ thống tìm kiếm | `title`, `category` và index tìm kiếm | Đọc nhiều, cập nhật theo nội dung |

Nếu tất cả consumer dùng một `Course` đầy đủ, logic vẫn có thể đúng, nhưng vòng quét số học có thể phải đi qua nhiều object và trường không liên quan. Với tập dữ liệu lớn, chi phí cấp phát, cache và lượng dữ liệu phải nạp có thể quan trọng.

Một mô hình tách:

```text
                            Course ID
                               |
               +---------------+--------------+
               |                              |
               v                              v
       Hot read store                   Metadata store
       ids[]                            Map<Id, CourseMeta>
       enrolled[]                       title / category
       completed[]                      author / description
       active[]                         ...
               |                              |
               v                              v
       Dashboard / batch               Trang chi tiết
               \                              /
                \------ Join theo ID --------/
                         khi cần
```

**Không cần mặc định tạo hai service, hai database hay hai bảng.** Cách tách có thể chỉ là hai cấu trúc có cùng một owner trong một tiến trình.

### 2.1. Phân loại theo consumer

`title` được đọc ít bởi dashboard, nhưng được đọc rất nhiều bởi dịch vụ tìm kiếm. Một read index của hệ tìm kiếm có thể tối ưu title riêng; hot SoA của dashboard không cần mang toàn bộ nội dung văn bản.

Vì vậy, **hot/cold là thuộc tính của workload**, không phải nhãn cố định của trường trong schema doanh nghiệp.

## 3. Tần suất đọc và ghi là hai chiều độc lập

| Đọc | Ghi | Ví dụ | Phương án nên cân nhắc |
| --- | --- | --- | --- |
| Nhiều | Hiếm | Feature flags, cấu hình công khai, hệ số ổn định | Snapshot bất biến, cache đọc, hot column nếu kernel quét |
| Nhiều | Nhiều | Số liệu realtime, vị trí entity | Single writer, SoA/batch, partition, versioned snapshots |
| Ít | Hiếm | Mô tả dài, tiểu sử tác giả | Lưu riêng, tải khi cần |
| Ít | Nhiều | Một luồng log hoặc staging data | Append/batch write, cấu trúc tối ưu ghi |

**Điều cần nhớ:** trường được **ghi hiếm** có thể vẫn được **đọc liên tục**. Một bảng cấu hình bất biến theo phiên bản có thể lý tưởng cho hot path vì nhiều reader cùng dùng một snapshot, nhưng đặt nó sau hàng loạt lookup ngẫu nhiên mỗi frame chưa chắc tốt.

### 3.1. Tần suất thay đổi và phạm vi thay đổi

Có những khác biệt:

- Cập nhật một entry metadata trong một triệu entry.
- Cập nhật toàn bộ cấu hình cùng lúc.
- Cập nhật một hot counter liên tục.
- Thay schema của cả nhóm component.

Cùng có tần suất hiếm, nhưng **số lượng giá trị bị thay** có thể khác nhau rất lớn. Copy-on-write cho một bảng cấu hình nhỏ có thể hợp lý; sao chép một triệu record mỗi lần sửa tên của một course có thể rất đắt.

### 3.2. Độ mới quan trọng hơn nhãn cold

`accessPolicy` có thể chỉ thay vài lần/tháng, nhưng khi thu hồi quyền thì những request tiếp theo có thể phải chịu hiệu lực ngay. Không nên cache quyền vô thời hạn chỉ vì tần suất ghi thấp.

Hãy xác định:

1. Reader được phép thấy bản cũ trong bao lâu?
2. Một kết quả đọc có ảnh hưởng đến quyết định quan trọng hay chỉ để hiển thị?
3. Những trường nào phải được đọc **cùng một phiên bản**?
4. Khi update thất bại, hệ thống phải trả bản cũ, từ chối hay retry?

## 4. Vì sao hot SoA có thể tăng tính cục bộ?

Giả sử có một triệu khóa học và dashboard chỉ cộng hai trường số nguyên:

```java
long totalEnrolled = 0L;
for (int i = 0; i < size; i++) {
    totalEnrolled += enrolled[i];
}
```

Với **Structure of Arrays (SoA)**, `enrolled[]` là một mảng primitive được quét liên tục. Vòng lặp này không cần đi qua tên, mô tả hoặc metadata của từng course.

Ước tính dữ liệu nguyên thủy:

```text
ids[]       : 1_000_000 long -> khoảng 8 MB
enrolled[]  : 1_000_000 int  -> khoảng 4 MB
completed[] : 1_000_000 int  -> khoảng 4 MB

Ba cột: khoảng 16 MB dữ liệu giá trị
```

Đây là tính toán kích thước phần tử, **chưa tính header mảng, căn chỉnh, index map hay overhead JVM**. Khi chỉ đọc hai cột `int`, dữ liệu logic cần xử lý khoảng 8 MB, không phải toàn bộ các trường văn bản.

Các lợi ích có thể có:

- Ít trường không liên quan được truy cập trong hot loop.
- Mẫu đọc liên tiếp có thể thân thiện hơn với CPU cache và prefetch.
- Giảm số object/DTO phải tạo nếu chỉ cần thống kê.
- Dễ thiết kế kernel đồng dạng để cân nhắc SIMD.

Nhưng **không có bảo đảm SoA luôn nhanh hơn AoS**. Trong Java, `List<Course>` có thể chứa mảng tham chiếu tới object; bố trí vật lý do JVM quyết định. Độ lớn tập làm việc, cache, JIT, số lần lookup và tần suất cập nhật đều ảnh hưởng hiệu năng.

### 4.1. Giá của phép nối khi cần chi tiết

Một API cần cả số liệu và metadata:

```text
courseId
   -> idToIndex[courseId]
        -> enrolled[index], completed[index]
   -> metadataById[courseId]
        -> title, category, description
```

Thêm một hoặc hai phép tra map có thể chấp nhận được nếu API chi tiết hiếm so với dashboard. Nếu **hầu hết** request đều cần đầy đủ thông tin, việc tách có thể khiến nhiều lần indirection và cấp phát hơn một mô hình đọc đã kết hợp sẵn.

## 5. Source of truth, read model và cache

Ba khái niệm liên quan nhưng không tương đương:

**Source of truth:** nguồn có quyền xác lập trạng thái nghiệp vụ, ví dụ database chứa bản ghi ghi danh đã commit.

**Read model/materialized projection:** biểu diễn được tính từ nguồn sự thật, tối ưu cho một kiểu truy vấn. Ví dụ số học viên đang học theo khóa.

**Cache:** lưu một giá trị hoặc snapshot đã tính/tải để không phải làm lại; cần chính sách làm mới.

```text
Command đăng ký khóa học
            |
            v
Transaction ở source of truth
            |
            v
Tín hiệu sự kiện/commit
            |
            v
Cập nhật read projection
            |
            v
Dashboard đọc nhanh
```

Đây là **một kiến trúc tùy chọn**, không phải bắt buộc để làm DOP. Trong ứng dụng nhỏ, write model và read model có thể cùng một transaction, thậm chí cùng một cấu trúc.

### 5.1. Projection có thể chậm hơn source

Ví dụ:

```text
12:00:00   Nguồn dữ liệu xác nhận ghi danh
12:00:01   Dashboard vẫn hiển thị tổng cũ
12:00:02   Projection cập nhật từ event
```

Đó là một dạng **eventual consistency**. Dashboard có thể chấp nhận một độ trễ đã công bố. Nhưng việc quyết định còn chỗ trong lớp học cần kiểm tra từ nguồn có thẩm quyền hoặc transaction có bảo đảm phù hợp. Không được dùng một read projection trễ làm cơ sở duy nhất cho quyết định ghi quan trọng.

## 6. Bất biến giữa hot store và cold metadata

Một mô hình tách:

```text
HOT:
  ids[0..size)
  enrolled[0..size)
  completed[0..size)
  idToIndex: ID -> slot

COLD:
  metadataById: Map<ID, CourseMeta>
```

Các bất biến:

1. `0 <= size <= capacity` và mọi mảng hot có ít nhất `size` phần tử.
2. Trong `ids[0..size)`, ID duy nhất nếu hợp đồng là một course ứng với một row.
3. Với mọi `i` active: `idToIndex.get(ids[i]) == i`.
4. Với mọi ID trong map, slot được tra phải chứa đúng ID ấy.
5. Nếu mọi course còn hoạt động đều phải có metadata, mỗi hot ID phải tồn tại trong `metadataById`.
6. Các cột `enrolled[i]` và `completed[i]` cùng mô tả entity `ids[i]`.
7. Một thay đổi metadata thông thường không tự làm đổi slot hot.
8. Khi xuất read snapshot, version và quyền sở hữu phải ngăn reader nhìn thấy trạng thái bị cập nhật dở.

**Không được dùng index của mảng hot để truy cập metadata store độc lập** trừ khi chính store đó cam kết cùng thứ tự. Join theo ID là phương án dễ bảo toàn hợp đồng hơn.

## 7. Java 17 hoàn chỉnh: hot columns và metadata bất biến

Chương trình sau minh họa:

- `long[] ids`, `int[] enrolled`, `int[] completed` làm hot read columns.
- `Map<Long,Integer> idToIndex` tìm slot theo ID.
- `Map<Long,CourseMeta> metadataById` chứa record metadata bất biến.
- `renameCourse` xây phiên bản map metadata mới khi cập nhật hiếm.
- `overview` kết hợp dữ liệu nóng và lạnh chỉ khi cần.
- `statsSnapshot` và `metadataSnapshot` cho phép giữ giá trị đã chụp.

**Lưu ý:** lớp dưới đây chủ động có **một owner/luồng** đọc và ghi. Đây không phải ví dụ truy cập đa luồng an toàn; `Map.copyOf` không tự bảo vệ các mảng số mutable.

Lưu thành `HotColdCourseDemo.java`, chạy với Java 17 trở lên:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class HotColdCourseDemo {
    private HotColdCourseDemo() {}

    public record CourseMeta(
            long id, String title, String category
    ) {
        public CourseMeta {
            if (id <= 0) {
                throw new IllegalArgumentException("ID phải dương");
            }
            title = requireText(title, "title");
            category = requireText(category, "category");
        }
    }

    public record HotStats(
            long id, int enrolled, int completed
    ) {}

    public record CourseOverview(
            CourseMeta metadata, int enrolled, int completed
    ) {}

    private static String requireText(
            String input, String field
    ) {
        String value = Objects.requireNonNull(
                input, field
        ).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    field + " không được rỗng"
            );
        }
        return value;
    }

    public static final class CourseStore {
        private final long[] ids;
        private final int[] enrolled;
        private final int[] completed;
        private final Map<Long, Integer> idToIndex;
        private Map<Long, CourseMeta> metadataById;

        public CourseStore(List<CourseMeta> courses) {
            Objects.requireNonNull(courses, "courses");
            int size = courses.size();

            ids = new long[size];
            enrolled = new int[size];
            completed = new int[size];

            Map<Long, Integer> nextIndex = new HashMap<>();
            Map<Long, CourseMeta> nextMetadata = new HashMap<>();

            for (int i = 0; i < size; i++) {
                CourseMeta course = Objects.requireNonNull(
                        courses.get(i), "course"
                );

                if (nextIndex.putIfAbsent(
                        course.id(), i
                ) != null) {
                    throw new IllegalArgumentException(
                            "ID trùng: " + course.id()
                    );
                }

                ids[i] = course.id();
                nextMetadata.put(course.id(), course);
            }

            idToIndex = Map.copyOf(nextIndex);
            metadataById = Map.copyOf(nextMetadata);
        }

        public int courseCount() {
            return ids.length;
        }

        // Đường nóng chỉ quét một cột primitive.
        public long totalEnrolled() {
            long total = 0L;
            for (int value : enrolled) {
                total += value;
            }
            return total;
        }

        // Không cần tra metadata để lọc các số liệu.
        public List<Long> halfCompletedCourses() {
            List<Long> result = new ArrayList<>();
            for (int i = 0; i < ids.length; i++) {
                if (enrolled[i] > 0
                        && 2L * completed[i] >= enrolled[i]) {
                    result.add(ids[i]);
                }
            }
            return List.copyOf(result);
        }

        public Optional<HotStats> stats(long id) {
            Integer slot = idToIndex.get(id);
            if (slot == null) return Optional.empty();

            int i = slot;
            return Optional.of(new HotStats(
                    ids[i], enrolled[i], completed[i]
            ));
        }

        // Chỉ owner duy nhất được cập nhật các mảng.
        public boolean updateStats(
                long id, int nextEnrolled, int nextCompleted
        ) {
            if (nextEnrolled < 0 || nextCompleted < 0
                    || nextCompleted > nextEnrolled) {
                throw new IllegalArgumentException(
                        "Yêu cầu 0 <= completed <= enrolled"
                );
            }

            Integer slot = idToIndex.get(id);
            if (slot == null) return false;

            enrolled[slot] = nextEnrolled;
            completed[slot] = nextCompleted;
            return true;
        }

        // Tạo version metadata mới; không copy hot arrays.
        public boolean renameCourse(
                long id, String nextTitle
        ) {
            String title = requireText(
                    nextTitle, "title"
            );
            CourseMeta old = metadataById.get(id);
            if (old == null) return false;

            Map<Long, CourseMeta> next =
                    new HashMap<>(metadataById);
            next.put(
                    id,
                    new CourseMeta(
                            old.id(), title, old.category()
                    )
            );

            metadataById = Map.copyOf(next);
            return true;
        }

        public Map<Long, CourseMeta> metadataSnapshot() {
            return metadataById;
        }

        // Chỉ join khi bên gọi cần đầy đủ dữ liệu.
        public Optional<CourseOverview> overview(long id) {
            Integer slot = idToIndex.get(id);
            CourseMeta meta = metadataById.get(id);
            if (slot == null || meta == null) {
                return Optional.empty();
            }

            return Optional.of(new CourseOverview(
                    meta, enrolled[slot], completed[slot]
            ));
        }

        public List<HotStats> statsSnapshot() {
            List<HotStats> out = new ArrayList<>();
            for (int i = 0; i < ids.length; i++) {
                out.add(new HotStats(
                        ids[i], enrolled[i], completed[i]
                ));
            }
            return List.copyOf(out);
        }

        public void assertConsistent() {
            if (idToIndex.size() != ids.length
                    || metadataById.size() != ids.length) {
                throw new IllegalStateException(
                        "Hot/cold không cùng tập ID"
                );
            }

            for (int i = 0; i < ids.length; i++) {
                Integer mapped = idToIndex.get(ids[i]);
                if (mapped == null || mapped != i
                        || !metadataById.containsKey(ids[i])) {
                    throw new IllegalStateException(
                            "Sai ánh xạ tại slot " + i
                    );
                }
                if (enrolled[i] < 0 || completed[i] < 0
                        || completed[i] > enrolled[i]) {
                    throw new IllegalStateException(
                            "Tiến độ không hợp lệ"
                    );
                }
            }
        }
    }

    public static void main(String[] args) {
        CourseStore store = new CourseStore(
                List.of(
                        new CourseMeta(
                                101, "Java nhập môn", "Java"
                        ),
                        new CourseMeta(
                                202, "DOP cơ bản", "Design"
                        ),
                        new CourseMeta(
                                303, "SQL nhập môn", "Database"
                        )
                )
        );

        store.updateStats(101, 120, 80);
        store.updateStats(202, 75, 40);
        store.updateStats(303, 0, 0);

        System.out.println(
                store.totalEnrolled()
        ); // 195
        System.out.println(
                store.halfCompletedCourses()
        ); // [101, 202]

        Map<Long, CourseMeta> oldMetadata =
                store.metadataSnapshot();
        List<HotStats> oldStats = store.statsSnapshot();

        store.renameCourse(202, "Thiết kế dữ liệu");
        store.updateStats(202, 80, 42);
        store.assertConsistent();

        System.out.println(
                oldMetadata.get(202L).title()
        ); // DOP cơ bản

        System.out.println(
                store.metadataSnapshot().get(202L).title()
        ); // Thiết kế dữ liệu

        System.out.println(
                store.overview(202).orElseThrow()
        );

        System.out.println(
                oldStats.get(1).enrolled()
        ); // 75: snapshot cũ không đổi
    }
}
```

### 7.1. Ranh giới được tối ưu

`totalEnrolled()` và `halfCompletedCourses()` không phải tạo `CourseOverview` cho mỗi entity và không tra metadata trong hot loop. Khi trang chi tiết cần tên/danh mục, `overview(id)` thực hiện lookup chỉ cho ID ấy.

`renameCourse` sao chép metadata map để tạo một phiên bản mới. Vì `CourseMeta` chứa `long` và `String` bất biến, những record trong phiên bản cũ không bị sửa sau lần rename.

### 7.2. Chi phí và giới hạn

**Không được hiểu copy-on-write là miễn phí.** `new HashMap<>(metadataById)` duyệt/copy cấu trúc map theo số entry: mỗi lần rename có chi phí khoảng `O(n)` và cấp phát thêm. Với tập nhỏ và update hiếm, có thể chấp nhận được; với hàng triệu course và nhiều update, phải dùng phương án khác.

`updateStats` ghi hai cột số liên tiếp. Nếu nhiều luồng tự ý đọc/ghi đồng thời, một reader có thể thấy `enrolled` mới và `completed` cũ; đây là ví dụ đơn luồng, không phải snapshot multi-thread an toàn.

Ví dụ cũng giả định tập course cố định. Khi thêm/xóa course, cần cập nhật hot store, ID map và metadata như **một thay đổi logic nhất quán**.

## 8. Dữ liệu đọc rất nhiều nhưng ghi hiếm: immutable snapshot

Một trường hợp tiêu biểu là bảng feature flags hoặc cấu hình, được đọc trong hầu hết request nhưng ít khi cập nhật.

```text
Reader A --> Snapshot v7
Reader B --> Snapshot v7

Writer tạo Snapshot v8
          |
          v
Publish một tham chiếu v8

Reader C --> Snapshot v8
```

Mỗi reader có thể giữ một snapshot trong suốt thao tác. Chỉ khi cấu hình đổi mới cần tạo phiên bản mới.

### 8.1. Ví dụ Java 17 với AtomicReference

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class ReadMostlyFlags {
    private final AtomicReference<Map<String, Boolean>> current =
            new AtomicReference<>(Map.of());

    public boolean enabled(String key) {
        Objects.requireNonNull(key, "key");
        Map<String, Boolean> snapshot = current.get();
        return snapshot.getOrDefault(key, false);
    }

    public void update(String key, boolean value) {
        Objects.requireNonNull(key, "key");

        current.updateAndGet(old -> {
            Map<String, Boolean> next = new HashMap<>(old);
            next.put(key, value);
            return Map.copyOf(next);
        });
    }

    public Map<String, Boolean> snapshot() {
        return current.get();
    }
}
```

`AtomicReference.get()` cung cấp một tham chiếu đến map snapshot hiện tại. `updateAndGet` có thể gọi lại lambda khi có cạnh tranh ghi, nên hàm tạo phiên bản mới phải **không có tác động phụ bên ngoài**: đừng gửi thông báo, ghi log nghiệp vụ hay làm I/O không thể lặp bên trong lambda.

`Map.copyOf` tạo map không thể mutate qua API map. Các giá trị `Boolean` cũng bất biến, nên từng snapshot giữ dữ liệu ổn định. **Nếu value là object mutable, `Map.copyOf` không sao chép sâu object ấy.**

Ví dụ quy định rằng khóa không tồn tại được coi là `false`. Với cờ có ý nghĩa bảo mật, cách xử lý khóa thiếu phải được xác định bằng chính sách an toàn riêng, không suy ra từ ví dụ.

### 8.2. Một request, một phiên bản cấu hình

Nếu một quyết định cần đọc nhiều cờ từ **cùng một phiên bản**:

```java
Map<String, Boolean> flags = store.snapshot();

boolean featureA =
        flags.getOrDefault("featureA", false);
boolean featureB =
        flags.getOrDefault("featureB", false);
```

Hai lần tra trên `flags` dùng cùng map. Nếu thay bằng hai lần gọi `store.enabled(...)`, writer có thể công bố phiên bản mới xen giữa, khiến request nhìn thấy hai phiên bản.

## 9. Đọc hot/cold từ những phiên bản khác nhau

Một API chi tiết có thể xảy ra:

```text
Đọc hotStats version 12
Writer cập nhật metadata 7 -> 8
Đọc metadata version 8

Response = Hot v12 + Meta v8
```

Có thể đây là dữ liệu đủ tốt để hiển thị, nhưng nó **không phải snapshot giao dịch tại một thời điểm duy nhất**.

Ba mức hợp đồng thường gặp:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Best effort | Chấp nhận các trường có thể đến từ các thời điểm khác nhau | Dashboard thông tin |
| Version-aware | Response kèm `version`/`asOf`, biết độ mới mỗi phần | API thống kê cần đối soát |
| Consistent snapshot | Tất cả phần được lấy theo ranh giới dữ liệu nhất quán | Quyết định có invariant mạnh |

Không thể gắn tùy ý hai bộ đếm version rồi tuyên bố chúng đã nhất quán. Nếu hot và metadata đến từ hai nguồn transaction khác nhau, cần một định nghĩa **epoch/commit chung**, transaction hoặc giao thức đồng bộ phù hợp.

### 9.1. Khi nào eventual consistency không phù hợp?

Đường đọc có thể dùng số liệu trễ cho biểu đồ nhưng **không nên** dựa vào projection trễ để quyết định:

- Course còn chỗ trống để ghi danh hay không.
- User còn quyền truy cập tài nguyên hay không.
- Tài khoản còn hoạt động hay đã bị khóa.
- Trạng thái tồn kho, hạn mức hoặc số dư có đủ để giao dịch hay không.

Nguồn có thẩm quyền phải bảo vệ invariant tại thời điểm commit, bằng transaction hoặc cơ chế đồng thời phù hợp.

## 10. Cache invalidation và xử lý event

Khi có dữ liệu được nhân bản để đọc nhanh, phải quy định cách nó trở nên mới.

```text
CourseMeta(id=202, version=7, title="DOP cơ bản")
CourseMeta(id=202, version=8, title="Thiết kế dữ liệu")
```

Những trường hợp cần xử lý:

1. Update thành công nhưng cache chưa nhận tín hiệu.
2. Event đến trễ.
3. Event bị gửi lại nhiều lần.
4. Event version 7 đến sau version 8.
5. Projection mất một event rồi cần rebuild.
6. Source đã rollback hoặc hủy một yêu cầu.
7. Reader đang giữ snapshot cũ trong lúc writer cập nhật.

Một số chiến lược:

- **Invalidate on write:** xóa/đánh dấu cache dirty khi nguồn ghi thành công.
- **Event-based refresh:** cập nhật projection theo event có version, idempotency.
- **TTL:** làm mới theo thời gian, chấp nhận một mức cũ tương ứng chính sách.
- **Batch rebuild:** dựng lại snapshot theo chu kỳ/epoch.
- **Read-through:** cache miss thì tải từ nguồn có thẩm quyền.

**TTL không thay thế transaction hoặc bảo đảm freshness mạnh.** Giảm thời gian hết hạn chỉ thay đổi xác suất và thời lượng dữ liệu cũ tồn tại trong những điều kiện thông thường.

## 11. Giá của copy-on-write: cập nhật hiếm nhưng tập lớn

Copy toàn bộ `Map` khi thay một entry có chi phí tỷ lệ số entry.

Đặt:

- `N`: số entry metadata.
- `Q`: số lần đọc trong một khoảng.
- `U`: số lần update trong cùng khoảng.
- `Tcopy(N)`: thời gian dựng snapshot map mới.
- `Tread`: thời gian lookup snapshot.

Một mô hình chi phí định hướng:

```text
SnapshotCost ~ Q * Tread + U * Tcopy(N)
```

Khi `Q` rất lớn và `U` nhỏ, có thể trả giá ở đường ghi để đường đọc đơn giản. Nhưng khi `N` hoặc `U` lớn, nên cân nhắc phương án khác:

| Phương án | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Copy cả map | Dễ hiểu; mỗi bản là snapshot | `O(N)` một update |
| Persistent map | Chia sẻ cấu trúc bất biến | Thêm indirection/object, tùy thuật toán |
| Sharded snapshot | Copy shard thay vì cả bảng | Quản lý shard và consistency xuyên shard |
| Database có index | Update row theo khóa | I/O/transaction, thêm độ trễ |
| Mutable map có lock | Không copy cả bảng | Tranh chấp khóa và quy tắc đồng thời |
| Batch updates | Một lần dựng cho nhiều thay đổi | Độ trễ công bố và xử lý batch |

**Structural sharing** nghĩa là phiên bản cũ/mới chia sẻ các node **bất biến**, không phải cùng giữ tham chiếu đến một object mutable sẽ tiếp tục bị sửa.

### 11.1. Khi dùng phân vùng

Ví dụ một triệu entry chia thành 100 shard gần bằng nhau. Thay vì copy một triệu entry mỗi update, chỉ copy khoảng 10.000 entry trong shard liên quan, nếu phân bố và cách triển khai cho phép.

Nhưng nếu một request cần snapshot nhất quán trên nhiều shard, không thể chỉ lấy từng shard ở những thời điểm bất kỳ rồi mặc định đã có cùng phiên bản toàn hệ.

## 12. Dữ liệu ghi hiếm vẫn có thể là hot-read column

Ví dụ một physics system cần `weight` mỗi frame:

```java
for (int i = 0; i < size; i++) {
    result[i] = input[i] * weights[i];
}
```

`weights[]` có thể được cập nhật chỉ vài lần mỗi năm, nhưng là **hot read data**. Đặt weight vào một `Map<EntityId,Double>` rồi lookup từng entity trong loop có thể làm giảm locality.

Một cách kết hợp:

- Giữ `weights[]` hoặc một bảng số được truy cập tuần tự trong hot path.
- Giữ `description`, `authoringNotes`, thông tin chỉnh sửa ở metadata lạnh.
- Cập nhật `weights[]` ở ranh giới batch/phiên bản, có quy tắc xuất bản rõ nếu có reader đồng thời.
- Nếu nhiều entity dùng cùng config, cân nhắc nhóm theo `configId` để giảm lookup.

**Tách theo những trường được dùng cùng nhau, không theo một nhãn ghi-hiếm đơn lẻ.**

## 13. AoS, SoA và chi phí indirection

**Array of Structures (AoS):**

```text
Course(id, enrolled, completed, title, category)
Course(id, enrolled, completed, title, category)
...
```

**SoA + metadata:**

```text
ids       [101, 202, 303, ...]
enrolled  [120,  75,   0, ...]
completed [ 80,  40,   0, ...]

metadataById:
  101 -> CourseMeta(...)
  202 -> CourseMeta(...)
  303 -> CourseMeta(...)
```

SoA có thể đọc nhanh một vài cột số, nhưng API chi tiết phải tra metadata qua ID. Lựa chọn phù hợp phụ thuộc tỷ lệ các loại truy vấn.

Trong Java, `List<Course>` thường có mảng tham chiếu đến object, không đảm bảo các field primitive của record liên tiếp như struct ở C. Mảng primitive có cách bố trí rõ ràng hơn về tính liên tiếp của phần tử, nhưng vị trí vật lý và tối ưu JIT vẫn do JVM quản lý.

### 13.1. Một hệ có nhiều consumer

Nếu dashboard dùng hot SoA, tìm kiếm dùng inverted index, UI dùng CourseOverview đầy đủ, thì hệ có thể giữ **nhiều read representations** từ một source of truth.

Đó là một đánh đổi có chủ đích: đọc nhanh hơn cho mỗi consumer, nhưng tăng chi phí cập nhật, versioning, reconcile và vận hành. Không nên nhân bản dữ liệu nếu chưa có nhu cầu thực sự.

## 14. Thêm, xóa và đổi layout

Ví dụ Java có số course cố định. Khi cho phép thêm/xóa, hai model phải đồng bộ:

**Thêm course:**

1. Validate ID và metadata.
2. Đảm bảo ID chưa tồn tại.
3. Cấp hot slot, thêm các cột số.
4. Cập nhật `idToIndex`.
5. Thêm metadata.
6. Chỉ công bố trạng thái hoàn chỉnh theo giao thức được chọn.

**Xóa course:**

1. Quyết định xóa mềm, archive hay xóa vật lý.
2. Xóa/đánh dấu hot row.
3. Xử lý metadata và quan hệ.
4. Nếu hot store dùng swap-remove, sửa `idToIndex` của entity cuối được chuyển.
5. Invalidate cache và cập nhật read projection.

Không được chỉ xóa một phía rồi để ID mất metadata dù hợp đồng yêu cầu đầy đủ. Nếu có trạng thái trung gian hợp lệ, cần biểu diễn nó rõ ràng.

### 14.1. Version của slot và ID

ID logic được dùng để xác định entity. Dense slot có thể thay đổi khi sort, compact hoặc swap-remove. Nếu consumer giữ slot lâu dài, sau đổi layout nó có thể đọc nhầm dữ liệu.

Các giải pháp gồm lưu ID rồi tra lại, dùng `layoutVersion`, hoặc thiết kế stable handle/generation. Tuy nhiên, version check **không tự cung cấp đồng bộ** nếu writer có thể đổi layout ngay giữa bước kiểm tra và bước đọc.

## 15. Nhiều luồng: phải công bố trạng thái nhất quán

Một writer thay:

```text
ids = newIds
enrolled = newEnrolled
completed = newCompleted
metadata = newMetadata
```

không tạo một phép đổi **nguyên tử cho cả bốn cấu trúc**. Reader thiếu đồng bộ có thể thấy mảng số phiên bản mới với metadata phiên bản cũ.

Các cách tổ chức hợp lệ:

**Single writer/phase boundaries:** một owner cập nhật, các reader chỉ truy cập ở pha được phép.

**Lock bao toàn state:** bảo vệ cả map, mảng và các ràng buộc liên quan.

**Immutable aggregate snapshot:** đóng gói các thành phần thuộc cùng phiên bản vào một object, rồi publish **một tham chiếu snapshot** bằng cơ chế đồng bộ như `AtomicReference<Snapshot>`.

```text
Snapshot v7 = {ids, numbers, metadata, index}
                      |
          Build version mới riêng
                      |
                      v
Snapshot v8 = {newIds, newNumbers, newMeta, newIndex}
                      |
               Publish một reference
```

Các mảng/map thuộc snapshot **phải không bị sửa sau publish**. Nếu writer tái sử dụng buffer cũ khi reader vẫn giữ, đó không phải snapshot bất biến. Double buffering chỉ an toàn khi có quy tắc ownership và vòng đời buffer phù hợp.

Một `ConcurrentHashMap` cho metadata cũng không làm hai mảng `enrolled`/`completed` tự nhiên nhất quán.

## 16. Batch processing và SIMD

Một vòng cập nhật nóng:

```java
for (int i = 0; i < size; i++) {
    completed[i] = Math.min(
            enrolled[i],
            completed[i] + increments[i]
    );
}
```

có mảng primitive và phép toán đồng dạng, có thể phù hợp với một số tối ưu cache/SIMD. Nhưng đoạn này **chưa có đủ ràng buộc**: `increments[i]` có thể âm; phép cộng `int` có thể tràn và tạo số sai.

Nếu hợp đồng yêu cầu `0 <= completed <= enrolled`, hãy tính ứng viên an toàn hơn:

```java
long candidate =
        (long) completed[i] + increments[i];

if (candidate < 0 || candidate > enrolled[i]) {
    throw new IllegalArgumentException(
            "Giá trị tiến độ không hợp lệ"
    );
}
```

Nếu cả batch phải **all-or-nothing**, cần chuẩn bị tất cả ứng viên trong workspace, validate xong rồi commit; không nên ném exception giữa vòng sau khi đã sửa một nửa dữ liệu.

### 16.1. Batch snapshot

Một pipeline có thể:

```text
Nhận batch commands
          |
          v
Validate và tính toán trong workspace
          |
          v
Kiểm tra invariant toàn batch
          |
          v
Xuất bản một read snapshot
```

Giới hạn mutation trong workspace và công bố một phiên bản giúp nhiều consumer đọc dữ liệu nhất quán hơn; đổi lại có độ trễ làm mới theo batch.

**Không có bảo đảm** rằng mảng primitive sẽ tự vector hóa trên mọi JVM/CPU. Muốn kết luận SIMD giúp, cần đo mã và hiệu năng thật.

## 17. ECS: dữ liệu thường xử lý và metadata ít dùng

Trong **Entity–Component–System (ECS)**, physics system có thể cần:

```text
Position
Velocity
CollisionFlags
Mass
```

UI inspector có thể cần:

```text
DisplayName
Description
AuthoringMetadata
```

Nếu đặt metadata UI dài trong mọi chunk mà physics system phải duyệt, vùng dữ liệu nóng có thể lớn hơn cần thiết. Có thể tách metadata và lookup theo entity ID khi người dùng mở inspector.

Nhưng `Mass` thường ít thay đổi mà physics vẫn đọc mỗi frame: nên cân nhắc giữ nó trên hot path hoặc tổ chức dữ liệu để truy cập hệ số nhanh.

### 17.1. Config dùng chung

Nếu nhiều entity cùng một loại cấu hình:

```text
entityId -> configId
configId -> immutable Config(weight, maxSpeed)
```

Dùng chung config giúp tránh nhân bản bản ghi. Nhưng nếu mỗi frame phải lookup một map ngẫu nhiên theo `configId`, hiệu năng có thể kém. Có thể nhóm entity theo config ID, dùng bảng nhỏ truy cập theo index hoặc copy những **hệ số thật sự nóng** vào cột số.

Khi config được cập nhật hiếm, cần xác định phiên bản nào áp dụng cho physics frame hiện tại; không để một frame nhìn thấy một nửa thông số cũ, một nửa thông số mới nếu hợp đồng đòi một cấu hình đồng nhất.

### 17.2. Chuyển archetype

Thêm/xóa component có thể làm entity chuyển giữa archetype/chunk. Khi đó phải di chuyển các cột liên quan, sửa ánh xạ entity ID đến vị trí và vô hiệu hóa cached slot. Hai component store ECS độc lập **không mặc nhiên có cùng dense index**.

## 18. Có cần CQRS hay event sourcing không?

**CQRS** (*Command Query Responsibility Segregation*) phân biệt model phục vụ **lệnh ghi** và model phục vụ **truy vấn đọc**. Một read projection có thể được thiết kế dạng SoA hoặc bảng tổng hợp để trả lời nhanh.

Tuy nhiên:

- Tách hot arrays khỏi metadata trong một class **không nhất thiết là CQRS**.
- CQRS **không bắt buộc** dùng event sourcing.
- CQRS **không bắt buộc** tách thành hai service hoặc hai database.
- Nếu read/write model cùng transaction, không nhất thiết có eventual consistency.
- Event sourcing lưu sự kiện như nguồn dữ liệu có thẩm quyền, khác với việc chỉ có một cache/read projection.

Hãy dùng thiết kế đơn giản nhất đáp ứng yêu cầu. Mỗi cấu trúc nhân bản bổ sung đều cần quản lý schema, cập nhật, rebuild, kiểm chứng và khôi phục.

## 19. Phân tích tổng chi phí và điểm hòa vốn

Một mô hình hướng quyết định:

```text
CostSplit =
    HotScan
  + DetailJoin
  + ColdUpdate
  + ProjectionRefresh
  + Synchronization
  + AllocationAndGC

CostTogether =
    FullRecordRead
  + Update
  + Synchronization
  + AllocationAndGC
```

Giả sử một lần xây read model tốn 20 ms, nhưng giảm được 0,5 ms mỗi lượt dashboard:

```text
20 ms < k * 0,5 ms
=> k > 40
```

Cần **ít nhất 41 lượt** trước lần rebuild mới để lợi ích vượt chi phí chuẩn bị, nếu chỉ tính hai đại lượng ấy. Nếu còn một API chi tiết phải chịu thêm chi phí join, điểm hòa vốn sẽ thay đổi.

### 19.1. Đo những gì?

| Nhóm | Thông số |
| --- | --- |
| Hot path | Throughput, P50/P95/P99, số byte đọc, cache misses nếu đo được |
| Cold update | Thời gian copy/rebuild, số cấp phát và GC |
| Detail API | Tần suất join, latency map/database lookup |
| Memory | Live set và peak khi xây snapshot |
| Consistency | Projection lag, cache age, lỗi phiên bản |
| Correctness | ID alignment, invariant và snapshot consistency |
| Operations | Khả năng rebuild, xử lý event trùng hoặc trễ |
| Toàn hệ | Chi phí của tất cả consumer, không chỉ một vòng lặp |

Đối với Java, dùng benchmark có warmup JIT và nhiều lần chạy; JMH hữu ích khi đo microbenchmark. Không suy tốc độ từ một lần `System.nanoTime()` trong `main`.

## 20. Các lỗi thiết kế thường gặp

**Lỗi 1 — Coi ít cập nhật là ít đọc.** Hệ số đọc mỗi frame vẫn thuộc hot path dù cập nhật hiếm.

**Lỗi 2 — Tách mọi trường thành map riêng.** Thêm lookup và khó bảo trì khi chưa có bằng chứng cần thiết.

**Lỗi 3 — Copy toàn bộ map lớn cho mỗi lần sửa một entry.** Chi phí `O(N)` có thể lớn hơn lợi ích đọc.

**Lỗi 4 — Coi `Map.copyOf` là deep copy.** Object mutable bên trong vẫn có thể đổi.

**Lỗi 5 — Gọi hai phép đọc thuộc hai phiên bản khác nhau là snapshot nhất quán.** Cần aggregate snapshot hoặc transaction thích hợp.

**Lỗi 6 — Dùng projection chậm cho quyết định ghi mạnh.** Có thể làm sai sức chứa, quyền hoặc hạn mức.

**Lỗi 7 — Quên invalidation/cache version.** Dữ liệu cũ sống quá lâu hoặc event cũ ghi đè bản mới.

**Lỗi 8 — Nhầm entity ID với dense slot.** Hai store độc lập có bố trí riêng; join theo ID.

**Lỗi 9 — Thêm/xóa chỉ ở hot hoặc cold.** Tập ID lệch và lookup trả kết quả thiếu.

**Lỗi 10 — Dùng map thread-safe nhưng bỏ qua hai mảng mutable.** Reader vẫn có thể đọc dữ liệu cập nhật dở.

**Lỗi 11 — Gọi một buffer mutable là snapshot.** Nếu writer tiếp tục sửa nó, reader không có snapshot ổn định.

**Lỗi 12 — Chỉ đo tốc độ scan, bỏ qua chi phí cập nhật model.** Tổng pipeline có thể chậm hơn.

**Lỗi 13 — Test chỉ đếm số record.** Cần kiểm tra ID và toàn bộ giá trị liên quan.

**Lỗi 14 — Cache quyền truy cập thiếu consistency.** Có thể gây vấn đề bảo mật dù update hiếm.

## 21. Bài tập thực hành

### 21.1. Bài 1 — Phân loại trường theo tần suất

Một course có:

```text
id, title, category, description,
enrolled, completed, active,
accessPolicy, authorBio
```

Giả định:

- Dashboard quét mọi course 20 lần/giây và chỉ cần `id/enrolled/completed/active`.
- Trang chi tiết mở 50 lần/phút và cần các trường mô tả.
- Quản trị sửa `title/category` 5 lần/ngày.
- Quyền truy cập được kiểm tra trên mọi request liên quan.

Hãy lập bảng **đọc/ghi/freshness** từng trường. Đề xuất hot read model, cold metadata và xử lý riêng cho `accessPolicy`.

### 21.2. Bài 2 — Truy vết snapshot

```text
Meta v1: title="DOP cơ bản"
Hot  v9: enrolled=75, completed=40

Sau cập nhật:
Meta v2: title="Thiết kế dữ liệu"
Hot  v10: enrolled=80, completed=42
```

Một request đọc Hot v9 rồi Meta v2. Hãy giải thích:

1. Kết quả có bắt buộc sai không?
2. Nó có phải snapshot cùng thời điểm không?
3. Dashboard có thể chấp nhận không?
4. Nếu quyết định ghi danh, cần dữ liệu từ đâu?
5. Có thể thiết kế `asOf`/version như thế nào?

### 21.3. Bài 3 — So sánh copy-on-write và sharding

Có 1 triệu entry metadata, 100 update/phút. Một phương án copy cả map mỗi update; phương án khác chia thành 100 shard gần bằng nhau.

Tính sơ bộ số entry được xét trong một phút, rồi nêu tác động của:

- Phân bố shard không đều.
- Truy vấn nhất quán xuyên shard.
- Đỉnh bộ nhớ và GC.
- Lookup theo ID.
- Phiên bản cũ đang được reader giữ.

**Gợi ý:** copy toàn map xét khoảng 100 triệu entry qua 100 update; copy một shard 10.000 entry mỗi lần xét khoảng 1 triệu entry theo giả định đều, chưa tính các overhead khác.

### 21.4. Bài 4 — Kiểm thử Java 17

Viết test cho `HotColdCourseDemo`:

1. ID trùng bị từ chối.
2. Title/category rỗng bị từ chối.
3. `updateStats` không đổi metadata.
4. Rename không đổi `totalEnrolled`.
5. Metadata snapshot cũ giữ tên cũ.
6. Stats snapshot cũ giữ số cũ.
7. `overview(id)` ghép đúng metadata và stats.
8. ID không tồn tại trả empty/false đúng hợp đồng.
9. `completed > enrolled` bị từ chối.
10. Nếu thêm/xóa course, cần đồng bộ những cấu trúc nào?

### 21.5. Bài 5 — Chọn layout cho hai workload

**Workload A:** quét 500.000 course thường xuyên để tổng hợp; API chi tiết hiếm.

**Workload B:** hầu hết request tải đầy đủ course theo ID; dashboard tổng hợp một lần/ngày.

Hãy so sánh SoA + cold metadata, record đầy đủ, read projection materialized và cache. Phân tích lookup, scan, bộ nhớ và chi phí làm mới. Có chắc cùng một thiết kế tốt nhất cho cả A và B không?

### 21.6. Bài 6 — ECS và shared config

Một hệ mô phỏng có Position, Velocity, ModelConfig và Description. Physics đọc `weight/maxSpeed` mỗi frame; UI chỉ mở Description thỉnh thoảng; ModelConfig đổi mỗi tuần.

Thiết kế:

- Hot components/cột.
- Cold metadata tra theo ID.
- Cách chia sẻ config giữa các entity cùng model.
- Khi nào nên copy hệ số vào SoA thay vì lookup map.
- Cách đảm bảo frame dùng một phiên bản config.

### 21.7. Bài 7 — Điểm hòa vốn

Tạo read model tốn 20 ms, giảm 0,5 ms mỗi lượt scan.

1. Cần bao nhiêu lượt trước khi phải rebuild để có lợi?
2. Nếu cứ 10 lượt phải rebuild, kết quả ra sao?
3. Nếu API chi tiết chậm thêm tổng 10 ms, điểm hòa vốn thay đổi thế nào?
4. Cần đo thêm những gì để xác nhận lợi ích thực tế?

**Gợi ý:** với chi phí chuẩn bị 20 ms, cần `k >= 41`. Nếu tăng thêm 10 ms chi phí khác, cần ít nhất 61 lượt.

## 22. Câu hỏi tự kiểm tra

1. Tại sao tần suất đọc và tần suất ghi là hai chiều độc lập?
2. Dữ liệu hiếm cập nhật nhưng đọc mỗi frame nên được lưu thế nào?
3. SoA giúp vòng quét số tránh dữ liệu không liên quan ra sao?
4. Tại sao tách metadata có thể làm chậm API chi tiết?
5. Source of truth khác read projection và cache thế nào?
6. Khi nào eventual consistency chấp nhận được?
7. `Map.copyOf` bảo đảm điều gì và không bảo đảm điều gì?
8. Vì sao immutable snapshot phù hợp với read-many/write-rare?
9. Tại sao hàm truyền vào `AtomicReference.updateAndGet` phải không có side effect?
10. Nếu gọi `current.get()` hai lần, có nhất thiết được cùng version không?
11. Khi nào copy toàn map mỗi update trở thành bottleneck?
12. Sharding và structural sharing giúp cập nhật một entry như thế nào?
13. Vì sao hot SoA và cold metadata phải join theo ID?
14. Tại sao một method cập nhật hai mảng không tự atomic với reader đa luồng?
15. Khi nào nên publish snapshot theo batch?
16. ECS nên tách metadata ít dùng khỏi hot component như thế nào?
17. Những chi phí nào phải đo ngoài thời gian hot loop?
18. Test nào xác minh rename không làm thay đổi số liệu progress?

## 23. Tổng kết

**Tách dữ liệu đọc thường xuyên khỏi dữ liệu cập nhật hiếm** là một quyết định dựa trên **consumer, tần suất truy cập, vòng đời cập nhật và yêu cầu nhất quán**, không phải quy tắc “mọi thứ ít thay đổi phải đặt xa đường nóng”. Một field có thể được đọc rất nhiều mà vẫn hiếm khi được ghi; khi đó immutable snapshot hoặc một cột hot read được tối ưu cho scan có thể đặc biệt phù hợp.

Khi workload quét số lượng lớn, **SoA với những cột thật sự cần thiết** có thể giảm dữ liệu không liên quan. Metadata ít dùng có thể nằm riêng, được nối theo ID khi consumer cần, và được cập nhật bằng bản ghi bất biến, copy-on-write hoặc phương án khác phù hợp kích thước/tần suất ghi. Mỗi ranh giới mới phải có hợp đồng ID, version, cache invalidation và consistency rõ ràng.

Theo tư duy **Data Oriented Programming**, hãy giữ quyền sở hữu mutation minh bạch, tách xử lý khỏi hình dạng dữ liệu và đo **tổng workload**. Một đường đọc nhanh hơn chỉ đáng giữ khi lợi ích của nó vượt chi phí join, cập nhật, đồng bộ, quản lý phiên bản và phức tạp hóa cấu trúc.
