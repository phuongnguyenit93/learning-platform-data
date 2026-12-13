# So sánh mảng đối tượng với các mảng nguyên thủy theo cột

Trong **DATA_ORIENTED_PROGRAMMING**, chọn hình dạng dữ liệu cần xuất phát từ **phép xử lý thường chạy**, không phải từ khẳng định “mảng luôn nhanh hơn object”. Một danh sách bản ghi dạng đối tượng dễ đọc, dễ biểu đạt hợp đồng và phù hợp với nghiệp vụ; một nhóm mảng nguyên thủy theo cột có thể giúp quét đúng những trường cần dùng với ít lần theo tham chiếu hơn. Tuy nhiên, bố trí theo cột đòi hỏi duy trì sự căn chỉnh giữa các mảng, trả chi phí chuyển đổi và kiểm soát quyền sở hữu bộ nhớ.

**Bài thực hành** này cho bạn tự xây **hai biểu diễn của cùng một tập sự kiện học tập** trong Java 17:

- **Mảng đối tượng (array of objects):** `StudyEvent[]`, mỗi phần tử là tham chiếu tới một record chứa `courseCode`, `durationMs` và `accepted`.
- **Các mảng nguyên thủy theo cột:** `int[] courseCodes`, `long[] durationsMs` và `byte[] acceptedFlags`, trong đó **mọi cột cùng hàng** biểu diễn **chính cùng một sự kiện**.

Ta thực hiện đúng một phép tổng hợp: **đếm và cộng thời lượng của các sự kiện được chấp nhận, theo mã khóa học**. Hai đường xử lý phải cho cùng kết quả ở từng khóa, không sửa input, rồi mới được so hiệu năng. Phần đo bao gồm **chi phí dựng cột**, **chi phí quét một lần** và **tổng chi phí khi quét cùng dữ liệu K lần**. Mọi chênh lệch phải được giải thích theo workload và giới hạn phép đo.

Bài gắn với mục tiêu của module **DATA_ORIENTED_PROGRAMMING**: làm rõ hợp đồng, giảm trạng thái mutable ngoài ý muốn, tách biểu diễn khỏi phép tính và cân bằng giữa tính dễ hiểu với locality, ECS, batch và SIMD. Không cần giả định rằng một bố trí luôn thắng trong mọi tình huống.

## 1. Kết quả cần nộp và tiêu chí hoàn thành

Sau khi làm xong, người học nên có:

1. Chương trình `ObjectVsColumnsLab.java` chạy trên JDK 17, không cần thư viện bên ngoài để kiểm tra kết quả và quan sát thời gian thăm dò.
2. Hai hàm tổng hợp trên **cùng dữ liệu logic**, một hàm quét `StudyEvent[]`, một hàm quét các cột nguyên thủy.
3. Bộ dữ liệu nhỏ có **kết quả tính tay**, bao gồm cả bản ghi bị loại, thời lượng bằng 0 và hai bản ghi cùng khóa.
4. Cơ chế kiểm chứng **từng ô count/sum của từng khóa**, không chỉ so một checksum cuối.
5. Bảng thực nghiệm phân biệt **projection/build**, **kernel** và **end-to-end theo K**.
6. Giải thích bộ nhớ gồm mảng tham chiếu, object record, mảng primitive, GC và thời gian sống snapshot.
7. Kết luận có phạm vi: **trên máy và dữ liệu đã thử**, phương án nào phù hợp, vì sao, và khi nào **chưa đủ bằng chứng** để chọn.
8. Một đề xuất cải tiến tiếp theo, chẳng hạn dictionary, batch, nhiều nhóm hơn, cột tùy chọn hoặc SIMD, nhưng **không trộn vào phép so đầu tiên**.

**Tiêu chí bắt buộc:** tính đúng trước tốc độ; không làm dữ liệu nguồn thay đổi; giữ cùng đơn vị thời gian, khóa, điều kiện lọc và chính sách overflow. Bài được hoàn thành ngay cả khi kết quả đo cho thấy **không có cải thiện rõ ràng**.

## 2. Kiến thức và công cụ cần chuẩn bị

Bạn cần biết vòng lặp, mảng và class/record Java, `long`, cách dùng `Map` ở mức cơ bản và khái niệm thời gian thực thi. Môi trường:

| Công cụ | Vai trò | Bắt buộc? |
| --- | --- | --- |
| JDK 17 hoặc tương thích | Biên dịch, chạy record, mảng primitive | Có |
| Terminal/IDE Java | Chạy lệnh và quan sát kết quả | Có |
| JMH (Java Microbenchmark Harness) | Đo microbenchmark tốt hơn `nanoTime` thủ công | Tùy chọn, phần mở rộng |
| JFR/JDK Mission Control | Quan sát allocation, CPU, GC | Tùy chọn, phần chẩn đoán |
| Git hoặc ghi chép bảng đo | Lưu mã, cấu hình, kết quả và kết luận | Khuyến nghị |

Kiểm tra JDK:

```text
java -version
javac -version
```

Các hướng dẫn dưới đây là **mã và bước thực hành để tự chạy**; bài không tuyên bố đã thực thi chương trình hoặc đo được kết quả hiệu năng cụ thể.

## 3. Đề bài: tính tổng theo khóa học

Một sự kiện có ba trường:

| Trường | Kiểu | Ý nghĩa và miền hợp lệ |
| --- | --- | --- |
| `courseCode` | `int` | Mã khóa học trong `[0, 64)` |
| `durationMs` | `long` | Thời lượng không âm, đơn vị mili giây |
| `accepted` | `boolean` ở mô hình object | Có tính sự kiện vào báo cáo hay không |

Phép tính:

```text
for each event e:
    if e.accepted:
        count[e.courseCode] += 1
        sumMs[e.courseCode] += e.durationMs
```

Hai accumulator đều là `long[64]` và phép tăng dùng `Math.addExact`. Nếu tràn `long`, chương trình phải báo lỗi; **không âm thầm wraparound**. Các sự kiện chưa được chấp nhận bị bỏ qua hoàn toàn.

Một tập nhỏ:

| Sự kiện | `courseCode` | `durationMs` | `accepted` |
| --- | ---: | ---: | --- |
| E1 | 1 | 5 | true |
| E2 | 1 | 0 | true |
| E3 | 3 | 17 | false |
| E4 | 2 | 7 | true |
| E5 | 1 | 11 | true |

Kết quả đúng:

| Khóa học | `count` | `sumMs` |
| --- | ---: | ---: |
| 1 | 3 | 16 |
| 2 | 1 | 7 |
| 3 | 0 | 0 |
| Tất cả | **4** | **23** |

Không cần duy trì thứ tự kết quả theo thứ tự xuất hiện của sự kiện; kết quả được truy cập bằng `courseCode`. Dữ liệu đã được coi là **một snapshot hợp lệ**: bài chưa giải quyết dedup `eventId`, parse JSON, dữ liệu đến muộn, sửa thời lượng theo giao dịch hay ghi database. Nếu hệ thống thật cần các quy tắc đó, **cả hai nhánh phải nhận cùng dữ liệu đã chuẩn hóa**.

## 4. Hai biểu diễn của cùng một tập dữ liệu

### 4.1. Mảng đối tượng

```text
StudyEvent[] rows:
  [0] ──> StudyEvent(course=1, duration=5,  accepted=true)
  [1] ──> StudyEvent(course=1, duration=0,  accepted=true)
  [2] ──> StudyEvent(course=3, duration=17, accepted=false)
  [3] ──> StudyEvent(course=2, duration=7,  accepted=true)
  [4] ──> StudyEvent(course=1, duration=11, accepted=true)
```

Trên Java/JVM, `StudyEvent[]` là **mảng các tham chiếu** tới record object. Ngôn ngữ Java không bảo đảm các record object nằm liền nhau trong heap. CPU có thể cần đọc tham chiếu rồi truy cập field; cách bố trí thực tế còn phụ thuộc JVM, JIT, GC và kiểu cấp phát.

### 4.2. Các mảng nguyên thủy theo cột (SoA)

```text
row                  0     1     2     3     4
courseCodes : int[]  1     1     3     2     1
durationsMs : long[] 5     0     17    7     11
flags       : byte[] 1     1     0     1     1
```

Mỗi cột lưu **giá trị nguyên thủy**, không phải một object bọc từng phần tử. Ở đây `flags[i] = 1` tương ứng `accepted=true`; `0` tương ứng false. Điều kiện quan trọng:

```text
courseCodes.length == durationsMs.length == flags.length
courseCodes[i], durationsMs[i], flags[i]
  cùng biểu diễn sự kiện thứ i của snapshot nguồn
```

**Chiều dài bằng nhau chưa đủ** nếu bạn sort một cột hoặc xóa một hàng ở hai chỉ số khác nhau. Trong bài, projection được tạo một lần từ cùng `StudyEvent[]` và chỉ đọc trong lúc tổng hợp, tránh lỗi lệch hàng do structural change.

### 4.3. Giả thuyết để kiểm chứng

> “Với cùng các bản ghi logic và cùng phép tổng hợp, quét các mảng nguyên thủy theo cột có thể thay đổi thời gian kernel và allocation so với quét `StudyEvent[]`. Nhưng lợi ích end-to-end phụ thuộc chi phí dựng projection, kích thước, tỷ lệ accepted và số lần tái sử dụng dữ liệu.”

Đây là **giả thuyết**, không phải kết luận.

## 5. Các bất biến phải giữ trước khi so thời gian

| Bất biến | Cách kiểm chứng |
| --- | --- |
| Cùng dữ liệu logic | Projection lấy từ **chính mảng object đã tạo**, không sinh random lại |
| Cùng số hàng | `columns.size() == rows.length` |
| Cùng khóa | Với mọi `i`, cột khóa chứa đúng `rows[i].courseCode()` |
| Cùng thời lượng | Với mọi `i`, cột thời lượng bằng `rows[i].durationMs()` |
| Cùng điều kiện lọc | Flag `1` nếu và chỉ nếu `rows[i].accepted()` |
| Cùng phép toán | `count++` và `sumMs += durationMs` khi accepted |
| Cùng miền số | Accumulator `long`, kiểm tra tràn bằng `Math.addExact` |
| Không sửa input | Hai hàm aggregate chỉ đọc source |
| Cùng kết quả | So từng bucket count/sum, kể cả nhóm không có sự kiện |
| Không lộ raw cột mutable | `Columns` không công bố mảng nội bộ cho caller |

Trong production, `sourceRevision` hoặc ID snapshot còn phải gắn với projection. Một projection được tạo từ revision cũ **không được coi như** dữ liệu hiện tại khi nguồn đã thay đổi.

## 6. Bước thực hành 1 — Cài đặt chương trình Java 17 đầy đủ

Lưu toàn bộ mã bên dưới vào `ObjectVsColumnsLab.java`. Tệp sử dụng package `lab` để thuận tiện mở rộng sang JMH. Các kiểu record, cột và kết quả đều nằm trong **một chương trình**; phần đo thăm dò có đầu ra nhưng **không được xem là benchmark chuẩn hóa**.

```java
package lab;

import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class ObjectVsColumnsLab {
    private static final int GROUPS = 64;
    private static volatile long sink;

    public record StudyEvent(
        int courseCode, long durationMs, boolean accepted
    ) {
        public StudyEvent {
            if (courseCode < 0 || courseCode >= GROUPS ||
                durationMs < 0L) {
                throw new IllegalArgumentException("Event sai miền");
            }
        }
    }

    public static final class Columns {
        private final int[] courseCodes;
        private final long[] durationsMs;
        private final byte[] acceptedFlags;

        private Columns(
            int[] courseCodes, long[] durationsMs, byte[] acceptedFlags
        ) {
            if (courseCodes.length != durationsMs.length ||
                courseCodes.length != acceptedFlags.length) {
                throw new IllegalArgumentException("Lệch số hàng");
            }
            this.courseCodes = courseCodes;
            this.durationsMs = durationsMs;
            this.acceptedFlags = acceptedFlags;
        }

        public int size() {
            return courseCodes.length;
        }
    }

    public static final class Totals {
        private final long[] counts = new long[GROUPS];
        private final long[] sumsMs = new long[GROUPS];

        private void add(int courseCode, long durationMs) {
            counts[courseCode] =
                Math.addExact(counts[courseCode], 1L);
            sumsMs[courseCode] =
                Math.addExact(sumsMs[courseCode], durationMs);
        }

        public long countAt(int courseCode) {
            return counts[courseCode];
        }

        public long sumAt(int courseCode) {
            return sumsMs[courseCode];
        }

        public boolean sameValues(Totals other) {
            return other != null &&
                Arrays.equals(counts, other.counts) &&
                Arrays.equals(sumsMs, other.sumsMs);
        }

        public long totalCount() {
            long result = 0L;
            for (long value : counts) {
                result = Math.addExact(result, value);
            }
            return result;
        }

        public long totalMs() {
            long result = 0L;
            for (long value : sumsMs) {
                result = Math.addExact(result, value);
            }
            return result;
        }
    }

    // Một bộ dữ liệu nguồn, một seed; SoA sẽ copy từ chính nguồn đó.
    public static StudyEvent[] generate(int n, long seed) {
        if (n < 0 || n > 1_000_000) {
            throw new IllegalArgumentException("n ngoài 0..1000000");
        }
        Random random = new Random(seed);
        StudyEvent[] rows = new StudyEvent[n];
        for (int i = 0; i < n; i++) {
            int course = random.nextInt(GROUPS);
            long duration = random.nextInt(10_001);
            boolean accepted = random.nextInt(100) < 75;
            rows[i] = new StudyEvent(course, duration, accepted);
        }
        return rows;
    }

    // Projection: chi phí này cần đo RIÊNG với kernel đã có cột.
    public static Columns project(StudyEvent[] rows) {
        Objects.requireNonNull(rows, "rows");
        int n = rows.length;
        int[] codes = new int[n];
        long[] durations = new long[n];
        byte[] flags = new byte[n];

        for (int i = 0; i < n; i++) {
            StudyEvent row = Objects.requireNonNull(
                rows[i], "rows[" + i + "]"
            );
            codes[i] = row.courseCode();
            durations[i] = row.durationMs();
            flags[i] = (byte) (row.accepted() ? 1 : 0);
        }
        return new Columns(codes, durations, flags);
    }

    // Baseline: quét mảng tham chiếu tới record.
    public static Totals aggregateObjects(StudyEvent[] rows) {
        Objects.requireNonNull(rows, "rows");
        Totals result = new Totals();
        for (int i = 0; i < rows.length; i++) {
            StudyEvent row = rows[i];
            if (row.accepted()) {
                result.add(row.courseCode(), row.durationMs());
            }
        }
        return result;
    }

    // Candidate: quét 3 cột primitive với CHÍNH CÙNG row index.
    public static Totals aggregateColumns(Columns columns) {
        Objects.requireNonNull(columns, "columns");
        Totals result = new Totals();
        for (int i = 0; i < columns.size(); i++) {
            if (columns.acceptedFlags[i] == 1) {
                result.add(
                    columns.courseCodes[i],
                    columns.durationsMs[i]
                );
            }
        }
        return result;
    }

    public static void verifyEquivalence(
        StudyEvent[] rows, Columns columns
    ) {
        if (rows.length != columns.size()) {
            throw new AssertionError("Số hàng khác");
        }
        for (int i = 0; i < rows.length; i++) {
            StudyEvent event = rows[i];
            if (columns.courseCodes[i] != event.courseCode() ||
                columns.durationsMs[i] != event.durationMs() ||
                columns.acceptedFlags[i] !=
                    (byte) (event.accepted() ? 1 : 0)) {
                throw new AssertionError("Lệch field tại row " + i);
            }
        }
        Totals a = aggregateObjects(rows);
        Totals b = aggregateColumns(columns);
        if (!a.sameValues(b)) {
            throw new AssertionError(
                "Khác count/sum theo từng courseCode"
            );
        }
        long accepted = 0L;
        for (StudyEvent event : rows) {
            if (event.accepted()) accepted++;
        }
        if (a.totalCount() != accepted) {
            throw new AssertionError("Mất/đếm thừa sự kiện");
        }
    }

    private static void verifySmallFixtures() {
        StudyEvent[] small = {
            new StudyEvent(1, 5L, true),
            new StudyEvent(1, 0L, true),
            new StudyEvent(3, 17L, false),
            new StudyEvent(2, 7L, true),
            new StudyEvent(1, 11L, true)
        };
        Columns columns = project(small);
        verifyEquivalence(small, columns);
        Totals got = aggregateObjects(small);
        if (got.countAt(1) != 3L || got.sumAt(1) != 16L ||
            got.countAt(2) != 1L || got.sumAt(2) != 7L ||
            got.countAt(3) != 0L || got.sumAt(3) != 0L ||
            got.totalCount() != 4L || got.totalMs() != 23L) {
            throw new AssertionError("Sai fixture tính tay");
        }
        StudyEvent[] empty = new StudyEvent[0];
        verifyEquivalence(empty, project(empty));
        if (aggregateObjects(empty).totalCount() != 0L) {
            throw new AssertionError("Dataset rỗng sai");
        }
    }

    // Chỉ mang tính thăm dò; KHÔNG thay thế JMH.
    private static long measureObjects(
        StudyEvent[] rows, int repeats
    ) {
        long checksum = 0L;
        long start = System.nanoTime();
        for (int i = 0; i < repeats; i++) {
            Totals result = aggregateObjects(rows);
            checksum += result.totalCount();
            checksum += result.totalMs();
        }
        sink = checksum;
        return System.nanoTime() - start;
    }

    private static long measureColumns(
        Columns columns, int repeats
    ) {
        long checksum = 0L;
        long start = System.nanoTime();
        for (int i = 0; i < repeats; i++) {
            Totals result = aggregateColumns(columns);
            checksum += result.totalCount();
            checksum += result.totalMs();
        }
        sink = checksum;
        return System.nanoTime() - start;
    }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Cách dùng: lab.ObjectVsColumnsLab n repeats"
            );
        }
        int n = Integer.parseInt(args[0]);
        int repeats = Integer.parseInt(args[1]);
        if (repeats < 1 || repeats > 100) {
            throw new IllegalArgumentException(
                "repeats phải trong 1..100"
            );
        }

        verifySmallFixtures();
        StudyEvent[] rows = generate(n, 2026L);
        long startBuild = System.nanoTime();
        Columns columns = project(rows);
        long buildNanos = System.nanoTime() - startBuild;
        verifyEquivalence(rows, columns);

        for (int i = 0; i < 5; i++) {
            aggregateObjects(rows);
            aggregateColumns(columns);
        }

        // Đổi thứ tự một lần để minh họa order bias.
        long objects1 = measureObjects(rows, repeats);
        long columns1 = measureColumns(columns, repeats);
        long columns2 = measureColumns(columns, repeats);
        long objects2 = measureObjects(rows, repeats);
        Totals result = aggregateObjects(rows);

        System.out.printf(
            "rows=%d accepted=%d totalMs=%d equivalent=true%n",
            n, result.totalCount(), result.totalMs()
        );
        System.out.printf(
            "projection build: %.3f ms%n", millis(buildNanos)
        );
        System.out.printf(
            "exploratory A->B: objects=%.3f, columns=%.3f ms%n",
            millis(objects1), millis(columns1)
        );
        System.out.printf(
            "exploratory B->A: columns=%.3f, objects=%.3f ms%n",
            millis(columns2), millis(objects2)
        );
        System.out.println(
            "Do not publish these exploratory timings as JMH results."
        );
    }
}
```

### Vì sao dùng `long[]` và `byte[]`?

`long` giữ tổng thời lượng mili giây dưới chính sách số nguyên chính xác; việc thay bằng `float` để có nhiều lane SIMD hơn sẽ **thay đổi hợp đồng**. `byte[]` mã hóa rõ hai giá trị `0` và `1` cho cờ, thay vì cấp một object wrapper cho mỗi hàng. Trong ứng dụng thật, có thể dùng bitset để giảm kích thước, nhưng như vậy sẽ thay cách giải mã cờ trong vòng nóng; đó là **thí nghiệm khác**.

### Những biến giống nhau trong hai đường tính

Cả hai cùng gọi `Totals.add`, cùng số bucket, cùng `Math.addExact`, cùng điều kiện được chấp nhận và duyệt đúng `n` hàng. Chi phí cấp phát `Totals` và hai accumulator `long[64]` tồn tại ở **cả hai nhánh**. Ta chưa đổi thuật toán thành hash aggregation, sort, SIMD, parallel stream hay bất kỳ cơ chế nào khác.

## 7. Bước thực hành 2 — Biên dịch và kiểm tra kết quả

Giả sử đang đứng ở thư mục chứa `ObjectVsColumnsLab.java`, chạy:

```text
javac -d out ObjectVsColumnsLab.java
java -cp out lab.ObjectVsColumnsLab 5 3
java -cp out lab.ObjectVsColumnsLab 100000 10
```

Với `n=5`, kết quả **không giống** bảng tính tay ở mục 3, vì `generate` tạo năm sự kiện bằng bộ sinh có seed; bảng tính tay được dùng **riêng trong `verifySmallFixtures`**. Điều phải quan sát là dòng thông báo `equivalent=true` chỉ được in **sau** khi tất cả kiểm tra kết quả đều đạt. Khi phép kiểm sai, chương trình ném `AssertionError` và không được dùng số đo của lần đó.

Mẫu hình dạng đầu ra, không điền số hiệu năng chưa đo:

```text
rows=... accepted=... totalMs=... equivalent=true
projection build: [số đo tại máy của bạn] ms
exploratory A->B: objects=..., columns=... ms
exploratory B->A: columns=..., objects=... ms
Do not publish these exploratory timings as JMH results.
```

Đối với `n=0`, cả hai phải trả tổng rỗng, không phát sinh truy cập phần tử. Hãy chạy thêm:

```text
java -cp out lab.ObjectVsColumnsLab 0 3
java -cp out lab.ObjectVsColumnsLab 1 3
java -cp out lab.ObjectVsColumnsLab 64 5
java -cp out lab.ObjectVsColumnsLab 65537 10
```

**Điểm kiểm tra:** tất cả trường hợp hợp lệ báo `equivalent=true`; chưa có kết luận thời gian. `65537` cũng giúp kiểm tra vòng lặp xử lý số phần tử không trùng ranh giới lũy thừa của hai.

## 8. Bước thực hành 3 — Dự đoán điều gì sẽ xảy ra

Trước khi nhìn thời gian, điền dự đoán bằng lời:

| Kịch bản | Dự đoán có thể đưa ra | Điều phải đo để xác nhận |
| --- | --- | --- |
| `n=0` hoặc rất nhỏ | Overhead gọi hàm/cấp phát result có thể chi phối | `ns/op`, tránh thời gian gần độ nhiễu đồng hồ |
| `n` vừa, dữ liệu nhiều lần quét | Cột có thể giảm dereference và tăng locality | Kernel-only và cache behavior |
| `n` lớn hơn cache | Chi phí đọc bộ nhớ và bandwidth có thể chi phối | Throughput theo kích thước, hardware counters nếu có |
| Chỉ quét một lần | Chi phí projection có thể không hoàn vốn | Build + 1 kernel so với baseline |
| Quét `K` lần trên cùng snapshot | Chi phí build có thể được amortize | Tổng thời gian theo K |
| Số khóa nhóm ít | Accumulator dễ nằm trong cache | CPU/cache và các bước còn lại |
| Số khóa nhóm nhiều | Truy cập accumulator có thể thành nút thắt | Cardinality, skew, cache miss |

Không ghi một kết quả như “SoA luôn nhanh gấp 3 lần” trước khi thử. Chênh lệch còn phụ thuộc JVM có inline accessor, chất lượng allocation, compressed references, cache, CPU, GC và phương thức đo.

## 9. Bước thực hành 4 — Phân biệt ba loại thời gian

So sánh một phép quét các mảng **đã sẵn sàng** là một câu hỏi khác với việc nhận event từ network rồi chuyển chúng sang cột.

```mermaid
flowchart LR
    A["StudyEvent[] hiện có"] --> B["Aggregate trên object (A)"]
    A --> C["Project sang int[]/long[]/byte[]"]
    C --> D["Aggregate trên cột (B)"]
    B --> E["So kết quả theo khóa"]
    D --> E
```

**Phạm vi 1 — Build/projection:** đo `project(rows)`, bao gồm cấp phát ba mảng và copy các field. Đây là khoản chỉ phương án cột phải trả khi dữ liệu gốc là object.

**Phạm vi 2 — Kernel-only:** khi đã có hai biểu diễn, đo `aggregateObjects(rows)` và `aggregateColumns(columns)`. Trong phạm vi này, thời gian tạo source, `generate` và `project` không nằm trong đồng hồ.

**Phạm vi 3 — End-to-end theo số lượt dùng K:** phương án object làm `K` phép quét; phương án cột **xây projection một lần rồi quét K lượt**. Nếu production còn parse, validate, batch, ghi database, serialization và I/O, cần đưa các bước đó vào **cả hai** phiên bản end-to-end theo cùng hợp đồng.

| Phép đo | Object | Column | Có thể kết luận |
| --- | --- | --- | --- |
| Build cost | Không cần thêm bước nếu nguồn là object | `project(rows)` | Cột tốn bao nhiêu chi phí chuẩn bị |
| Kernel-only | `aggregateObjects(rows)` | `aggregateColumns(columns)` | Chi phí xử lý một snapshot đã có |
| K-lượt | `K × aggregateObjects` | `project + K × aggregateColumns` | Có hoàn vốn cho K lượt không |
| Pipeline đầy đủ | Parse→object→aggregate→commit | Parse→object→project→aggregate→commit | Lợi ích toàn hệ thống trong đường hiện tại |

**Không** được so `aggregateColumns(columns)` (bỏ cost convert) với `parse + aggregateObjects` và gọi đó là một phép so công bằng.

## 10. Bước thực hành 5 — Vì sao phép đo `nanoTime` chỉ là thăm dò?

Trong mã ở mục 6, một số biện pháp đã giúp thao tác rõ hơn:

- Có **warm-up ngắn** cho cả hai đường.
- Đảo thứ tự `A→B` rồi `B→A` để thấy một phần order bias.
- Kết quả count/sum được tiêu thụ thành `sink`, tránh việc kết quả hoàn toàn không có tác dụng quan sát được.
- Thời gian build được in **riêng**.

Nhưng đây **chưa phải benchmark đủ chặt**:

1. Năm lần warm-up có thể chưa đủ cho JIT và GC ổn định.
2. Các lần chạy đều nằm trong **một JVM**, có lịch sử tối ưu/cache chung.
3. Không có nhiều fork độc lập để quan sát biến thiên giữa tiến trình.
4. CPU scheduling, xung nhịp, nhiệt độ, OS noise có thể làm thời gian đảo chiều.
5. Chỉ có hai lần đo cho mỗi đường; không thể suy thống kê đáng tin.
6. Compiler có thể inline hoặc hoist một phần thao tác; `sink` không phải bằng chứng đã đo đúng mọi lệnh máy.
7. Mã đo nhiều lần trên cùng dữ liệu sẽ tạo **hot-cache condition** khác một request chỉ chạm dữ liệu một lần.
8. `Totals` cấp phát cho mỗi lượt; cấp phát và GC có thể ảnh hưởng cả hai kết quả.

**Cách dùng đúng:** chạy chương trình để nắm quy trình, xác nhận tính đúng và xem những con số thực tế có nhiễu đến mức nào. Khi cần tuyên bố một tối ưu nhanh hơn, dùng **JMH** và phép đo pipeline đại diện.

## 11. Bước thực hành 6 — Mẫu JMH cho so sánh kernel

Phần này **tùy chọn**, cần một dự án đã tích hợp JMH và annotation processor phù hợp. Mã bên dưới là lớp benchmark riêng tên `LayoutBenchmark.java`, cùng package `lab`. Hàm của lab đã được khai báo `public` để benchmark gọi lại.

```java
package lab;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class LayoutBenchmark {
    @Param({"1024", "65536", "1000000"})
    public int n;

    private ObjectVsColumnsLab.StudyEvent[] rows;
    private ObjectVsColumnsLab.Columns columns;

    @Setup(Level.Trial)
    public void prepare() {
        // Sinh một lần trong mỗi trial và dùng cùng dữ liệu
        // cho cả hai benchmark methods.
        rows = ObjectVsColumnsLab.generate(n, 2026L);
        columns = ObjectVsColumnsLab.project(rows);
        ObjectVsColumnsLab.verifyEquivalence(rows, columns);
    }

    @Benchmark
    public ObjectVsColumnsLab.Totals objectKernel() {
        return ObjectVsColumnsLab.aggregateObjects(rows);
    }

    @Benchmark
    public ObjectVsColumnsLab.Totals columnKernel() {
        return ObjectVsColumnsLab.aggregateColumns(columns);
    }

    // Thí nghiệm RIÊNG: thời gian dựng cột từ input object.
    @Benchmark
    public ObjectVsColumnsLab.Columns projectionCost() {
        return ObjectVsColumnsLab.project(rows);
    }
}
```

JMH xử lý giá trị trả về để giảm khả năng công việc bị loại bỏ. Tuy vậy, **không dùng số đo từ JMH khi code không được biên dịch/chạy đúng bằng harness**, và không coi sampling/optimization của JVM giống nhau trên mọi nền tảng.

Gợi ý cấu hình:

- Sử dụng **một phiên bản JMH được khai báo rõ trong dự án**; không cố định một phiên bản bất kỳ mà chưa xác minh phù hợp với JDK.
- Chạy nhiều fork, ghi JDK build, CPU, heap, collector, kích thước `n` và cờ JVM.
- Có thể đo allocation bằng JMH GC profiler nếu môi trường và runner hỗ trợ.
- Tách **`projectionCost`** khỏi kernel; không tính nó như một lời gọi thực hiện cùng công việc nghiệp vụ với `objectKernel`.
- Chỉ so `objectKernel` và `columnKernel` **trong cùng bộ tham số**. `projectionCost` là một thành phần của mô hình end-to-end.

Với benchmark jar đã được cấu hình và tạo trong dự án, một lệnh ví dụ:

```text
java -jar benchmarks.jar LayoutBenchmark -prof gc
```

Tên `benchmarks.jar` là **tên tệp giả định do dự án đóng gói**, không phải thứ JDK tự tạo. Cách build và các loại profiler hỗ trợ tùy phiên bản/cấu hình; bài không giả định đã có sẵn JMH hoặc đã chạy benchmark.

## 12. Bước thực hành 7 — Bảng phép đo có thể tái lập

Ghi mỗi dòng kết quả cùng ngữ cảnh; **không chỉ chép một con số nhanh nhất**:

| Cấu hình | `N` | Kiểu đo | Mean time/op | Độ biến thiên | Allocation/op | Ghi chú |
| --- | ---: | --- | --- | --- | --- | --- |
| A | 1.024 | Object kernel | [chưa đo] | [chưa đo] | [chưa đo] | Source cố định |
| B | 1.024 | Column kernel | [chưa đo] | [chưa đo] | [chưa đo] | Cùng source |
| C | 1.024 | Build projection | [chưa đo] | [chưa đo] | [chưa đo] | Không tính trong B |
| A | 65.536 | Object kernel | [chưa đo] | [chưa đo] | [chưa đo] | Source cố định |
| B | 65.536 | Column kernel | [chưa đo] | [chưa đo] | [chưa đo] | Cùng source |
| C | 65.536 | Build projection | [chưa đo] | [chưa đo] | [chưa đo] | Xây mảng mới |
| A | 1.000.000 | Object kernel | [chưa đo] | [chưa đo] | [chưa đo] | Working set lớn |
| B | 1.000.000 | Column kernel | [chưa đo] | [chưa đo] | [chưa đo] | Working set lớn |
| C | 1.000.000 | Build projection | [chưa đo] | [chưa đo] | [chưa đo] | Copy và cấp phát |

Mỗi lần ghi nhận:

```text
JDK vendor/build: _________________________________
CPU / core / OS / container limit: _________________
GC / heap flags: __________________________________
Dataset source: generate(N, seed=2026), accepted=~75%
N: ______  GROUPS: 64  repetitions/forks: __________
Harness: JMH version, warm-up, mode, time: _________
Correctness: fixture PASS / output equality PASS
Input unchanged: PASS / FAIL
Allocation profiler / recording settings: __________
Kết quả + đơn vị + độ biến thiên: [chưa đo]
Giới hạn kết luận: _________________________________
```

**Nên thử cả kích thước nhỏ** thay vì chỉ thử một triệu sự kiện. Một phương án có overhead chuẩn bị cao có thể không phù hợp với request nhỏ, dù hiệu quả với batch lớn. Đừng trộn nhiều `N` vào một trung bình không có ý nghĩa nghiệp vụ.

## 13. Bố trí bộ nhớ: giải thích nhưng không đoán số byte chính xác

Trong phiên bản object:

```text
StudyEvent[]:
  array header
  N references → N record objects
                      object header + primitive fields + alignment
```

Với các cột:

```text
int[]  courseCodes    ~ N × 4 bytes payload
long[] durationsMs    ~ N × 8 bytes payload
byte[] acceptedFlags  ~ N × 1 byte payload
                        ---------------------
                        ~ N × 13 bytes payload
```

Đây chỉ là **tổng payload phần tử nguyên thủy**, chưa cộng header và alignment của ba mảng, metadata của object `Columns`, bộ nhớ runtime, GC hay source object còn giữ. Với `N = 1.000.000`, payload ba cột xấp xỉ **13.000.000 byte** (khoảng **12,4 MiB**), **không phải** tổng bộ nhớ cả pipeline.

Mảng `StudyEvent[]` giữ các tham chiếu; kích thước tham chiếu và overhead object tùy JVM, compressed oops, alignment và tối ưu JIT. Không được lấy một “kích thước record Java cố định” từ suy đoán rồi trình bày như luật cho mọi JVM.

### Vì sao có thể tăng bộ nhớ sau chuyển đổi?

Trong mã lab, **`rows` và `columns` cùng tồn tại** để hai đường có thể so với nhau. Vì vậy peak memory của process có thể **tăng**, dù **payload riêng của các cột** tương đối gọn. Nếu production có thể bỏ source sau chuyển đổi và không có consumer khác cần nó, profile live set sẽ khác.

Nhưng không được bỏ source chỉ để làm đẹp biểu đồ nếu audit, replay, chi tiết hoặc các truy vấn khác **cần toàn bộ bản ghi**. Một projection tối ưu hot path thường là **bản sao chuyên biệt**, không mặc nhiên là dữ liệu nguồn chân lý.

## 14. Vì sao SoA có thể giúp cache locality?

Một phép quét chỉ cần `durationMs` và flag. Trong object array, mỗi row phải theo tham chiếu tới object để lấy các field. Với SoA, các phần tử trong `durationsMs[]` có payload liên tiếp, còn `acceptedFlags[]` được quét tuần tự. CPU thường nạp các cache line, nên nhiều phần tử kế tiếp có thể được mang tới gần lõi CPU trong một lần truy cập.

Tuy vậy, **tổng hợp theo khóa** còn làm truy cập ngẫu nhiên vào accumulator `counts[course]` và `sumsMs[course]`. Với `GROUPS = 64`, accumulator tương đối nhỏ; nếu số group trở thành hàng triệu, truy cập accumulator có thể là nút thắt hơn cả đọc source.

### Khác biệt giữa layout và thuật toán

| Biến so sánh | Đã cố định trong lab? | Nếu thay đổi thì sao? |
| --- | --- | --- |
| Phép toán lọc và cộng | Có | Không còn phép so riêng layout |
| Số khóa nhóm | Có, 64 | Thay workload bộ đệm/nhánh |
| Miền số và chính sách tràn | Có | Có thể thay tính đúng |
| Trật tự hàng logic | Có | Có thể thay locality/nhánh |
| Nguồn random | Có, cùng một lần sinh | Khác input sẽ gây nhiễu |
| Số thread | Có, đơn luồng | Phải làm thí nghiệm concurrency riêng |
| Dữ liệu theo cột | **Đây là biến quan tâm** | Cần đo projection và kernel riêng |

Nếu chuyển cả `StudyEvent[]` sang `Map<courseCode,List<Event>>` hoặc sắp xếp lại theo khóa trước khi tổng hợp, bạn đang nghiên cứu **layout + thuật toán + thứ tự**; thí nghiệm đó có thể hữu ích, nhưng phải đặt câu hỏi và baseline khác.

## 15. Chi phí khởi tạo, allocation và GC

Trong chương trình, `generate` tạo `N` record object và mảng tham chiếu, còn `project` cấp phát ba mảng primitive. Việc đếm chữ `new` trong source **không bảo đảm** số object thực sự cấp phát trong mã máy: HotSpot có thể inline và thực hiện escape analysis ở một số đường thực thi.

Những gì nên đo:

- **Allocation bytes/op** khi tạo source và khi project.
- **Allocation bytes/op** của hai kernel; cả hai đều tạo `Totals` và hai mảng accumulator.
- **GC pause, GC CPU, live heap** qua thời gian chạy workload.
- **Peak RSS/heap**, nhất là khi giữ cả object và column projection.
- **Retention** nếu projection/cache được giữ sau khi dataset hết nhu cầu.

JFR và JDK Mission Control có thể giúp tìm stack allocation, execution samples và GC; nhưng **allocation sample không phải đếm chính xác từng object**, và allocation nhiều không tự chứng minh memory leak. Khi nghi retention, xem thêm vòng đời snapshot/cache và công cụ phân tích heap phù hợp.

### Câu hỏi quan trọng

Nếu JMH cho thấy `aggregateColumns` ít CPU hơn nhưng toàn bộ request chậm vì phải `project` từng lần, tối ưu kernel **không cải thiện kết quả sản phẩm**. Đừng chỉ trình bày microbenchmark thuận lợi rồi bỏ qua GC, peak memory và công sức đồng bộ dữ liệu.

## 16. Điểm hòa vốn khi dùng lại projection K lần

Đặt:

- `P` = chi phí dựng projection từ source object.
- `C_A` = thời gian một lần tổng hợp trực tiếp trên object.
- `C_B` = thời gian một lần tổng hợp trên cột đã có.
- `K` = số lần dùng **cùng snapshot** trước khi nguồn thay đổi hoặc bị hủy.

Mô hình đơn giản:

```text
T_object(K) = K × C_A
T_column(K) = P + K × C_B
```

Nếu `C_B < C_A` và `P > 0`, column có lợi về thời gian khi:

```text
P + K × C_B < K × C_A
K > P / (C_A - C_B)
```

Ví dụ **toán học minh họa, không phải số đo**: nếu `P=24 ms`, `C_A=7 ms` và `C_B=3 ms`, thì `K > 24 / 4 = 6`. Tức cần **ít nhất bảy lượt quét** để column nhanh hơn trong mô hình lý tưởng.

### Bảng thí nghiệm K

| `K` | Phép đo cần thực hiện | Câu hỏi |
| ---: | --- | --- |
| 1 | Build một lần + 1 kernel so với 1 object kernel | Có đáng chuyển nếu chỉ dùng một lần? |
| 2 | Build + 2 kernel so với 2 lần object | Chi phí chuẩn bị còn chi phối? |
| 5 | Build + 5 kernel so với 5 lần object | Gần hòa vốn chưa? |
| 10 | Build + 10 kernel so với 10 lần object | Có cải thiện ổn định không? |
| 50 | Build + 50 kernel so với 50 lần object | GC/cache/retention có thay đổi kết luận? |

Mô hình bỏ qua heap pressure, GC, cache, JIT và việc data được sửa giữa các lượt. Với workload thật, thay đổi dữ liệu có thể khiến projection phải rebuild, giảm `K` hiệu dụng. **Không dùng công thức làm chứng minh speedup**; dùng nó để đặt thiết kế phép đo.

## 17. Những ca kiểm thử khó cần bổ sung

Đo thời gian trước khi kiểm chứng biên rất nguy hiểm. Hãy mở rộng `verifySmallFixtures` hoặc tạo test riêng:

| Ca | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Rỗng | `StudyEvent[0]` | Tất cả count/sum bằng 0 |
| Một sự kiện accepted | Khóa 0, duration 10 | Count 1, sum 10 |
| Một sự kiện rejected | Khóa 63, duration 99 | Count/sum 0 |
| Duration 0 | accepted true | Count 1 nhưng sum 0 |
| Nhiều sự kiện cùng khóa | 3 giá trị 2, 4, 6 | Count 3, sum 12 |
| Nhiều khóa xen kẽ | 1,2,1,2 | Không trộn bucket |
| Tràn `long` | Cùng khóa có `Long.MAX_VALUE` rồi `1` | Cả hai cùng ném `ArithmeticException` |
| Course âm/vượt miền | -1 hoặc 64 | Từ chối lúc tạo record |
| Duration âm | -1 | Từ chối lúc tạo record |
| Hàng null | `rows[i] = null` | Projection từ chối; baseline hiện cần thêm validation tương ứng nếu API cho phép input này |
| Projection lệch một cột | Đảo chỗ hai duration | Kiểm chứng per-row phát hiện |
| N nguồn thay đổi sau projection | Thay reference `rows[i]` | Projection cũ vẫn là snapshot cũ theo hợp đồng |

**Lưu ý về null:** constructor `StudyEvent` từ chối giá trị field sai miền, nhưng `StudyEvent[]` vẫn là một mảng có thể chứa `null`. Mã lab giả định **mảng nguồn đã được chuẩn hóa và không có phần tử null**. `project` có kiểm null; `aggregateObjects` hiện sẽ ném `NullPointerException` nếu gặp null. Nếu mở rộng API để nhận dữ liệu không tin cậy, phải định nghĩa và đồng bộ **cùng chính sách lỗi** cho cả hai nhánh thay vì lấy một bên “ném lỗi khác” làm tương đương hoàn toàn.

### Kiểm thử tràn chính xác

Thử trực tiếp:

```java
ObjectVsColumnsLab.StudyEvent[] overflow = {
    new ObjectVsColumnsLab.StudyEvent(1, Long.MAX_VALUE, true),
    new ObjectVsColumnsLab.StudyEvent(1, 1L, true)
};
// Cả hai phép aggregate được kỳ vọng ném ArithmeticException:
// aggregateObjects(overflow)
// aggregateColumns(project(overflow))
```

Đừng thay `Math.addExact` bằng phép cộng `+` ở chỉ một nhánh vì “nhanh hơn”. Khi đó, kết quả và hợp đồng tràn không còn giống nhau.

## 18. Bài thực hành mở rộng: phát hiện lỗi lệch hàng

SoA có một bất biến không có sẵn trong kiểu dữ liệu Java: **cùng chỉ số phải biểu diễn cùng bản ghi**. Hãy cố tình tạo bản projection sai:

```text
rows:
  (course=1, ms=5,  accepted=true)
  (course=2, ms=7,  accepted=true)

projection sai:
  courseCodes:  [1, 2]
  durationsMs:  [7, 5]   ← bị đảo nhưng độ dài đúng
  flags:        [1, 1]
```

Cả hai cột đều dài hai phần tử; nếu chỉ so **tổng thời lượng của mọi khóa**, tổng vẫn là 12. Nhưng phép tổng theo từng khóa **sai**: khóa 1 nhận 7 thay vì 5. `verifyEquivalence` kiểm tra **từng field theo row**, còn `Totals.sameValues` kiểm từng bucket và sẽ phát hiện lỗi.

Đây là lý do API `Columns` giữ raw arrays ở phạm vi private. Nếu hệ thống hỗ trợ thêm/xóa hoặc sort sau khi tạo projection, phải thao tác **đồng bộ mọi cột**, cập nhật ánh xạ ID→row và xử lý snapshot/generation. Mảng theo cột có thể nhanh, nhưng cũng tạo một **trách nhiệm kiểm thử mới**.

## 19. Dữ liệu bất biến và quyền sở hữu

Mã lab sử dụng `StudyEvent` record chỉ chứa primitive; field không thể bị gán lại sau khi tạo record. Nhưng **`StudyEvent[]` vẫn mutable**: caller có thể đổi `rows[i]` thành record khác. `Columns` là một bản sao các primitive từ source tại thời điểm `project`.

Do đó:

1. Sau `project(rows)`, sửa `rows[i]` **không tự làm cột đổi**. Đây là copy-in.
2. `Columns` không có getter trả raw arrays, tránh consumer sửa cột bên ngoài.
3. Có thể giữ `rows` và `columns` song song để kiểm thử, nhưng điều này làm tăng thời gian sống của cả hai.
4. Nếu cập nhật source ở production, cần cập nhật/invalidate projection theo `sourceRevision`; không âm thầm coi projection cũ là kết quả mới.
5. Nếu chuyển quyền sở hữu một `ByteBuffer`/`ArrayBuffer` hoặc dùng pooled buffer, snapshot cũ phải không bị ghi đè khi buffer được tái sử dụng.

**Mutable nội bộ có một owner** thường phù hợp cho vòng tính hiệu năng cao. Không cần freeze từng lần tăng accumulator, nhưng phải công bố kết quả đúng ở ranh giới và không để caller sửa các cột nội bộ qua alias ngoài ý muốn.

## 20. Liên hệ với ECS: nhiều cột, nhiều system

Trong Entity Component System, thay vì các sự kiện học tập, ta có thể lưu:

```text
entityId[]  : E1,  E2,  E3 ...
posX[]      : 1,   2,   3  ...
posY[]      : 4,   5,   6  ...
velX[]      : 0.1, 0.2, 0.3...
velY[]      : 0,   0,   0  ...
```

Một system Movement quét Position + Velocity rất thường xuyên có thể hưởng lợi từ các cột primitive, nhưng chỉ nếu **mọi cột trong cùng archetype/chunk căn chỉnh theo entity**.

Nếu lưu Position và Velocity trong **hai sparse set độc lập**, chỉ số `i` của hai store **không bảo đảm là cùng entity**. Khi đó cần join theo entity ID hoặc tạo batch đã ghép chính xác trước khi quét. Chi phí join/copy phải được tính vào end-to-end, không chỉ so đoạn kernel sau khi đã căn chỉnh.

Khi xóa bằng `swap-remove`, phải chuyển **toàn bộ** các cột của hàng cuối, cập nhật `rowById` và vô hiệu row cache cũ. Mọi quyết định về layout và hiệu năng đều phụ thuộc **tỷ lệ thêm/xóa component** so với số lần system duyệt dữ liệu.

## 21. Xử lý theo lô và SIMD không tự làm đúng dữ liệu

### Batch processing

Nếu xử lý `N` sự kiện thành các batch kích thước `B`, phải xử lý **batch cuối ngắn**, không bỏ sót phần tử hoặc đếm lại các hàng đã commit. Một bản projection theo cột được tạo cho mỗi batch có chi phí build khác việc tạo một projection lớn rồi tái sử dụng.

Đơn vị đo phải ghi rõ:

```text
time/batch = thời gian xử lý cả batch
ns/row     = thời gian / số hàng thực sự hoàn tất
rows/s     = tổng hàng hoàn tất / thời gian thực
```

Không so một operation là **một record** với một operation là **một batch 1.000 record** rồi tuyên bố batch nhanh hơn chỉ bằng `ns/op`.

### SIMD

Mảng primitive có thể thuận lợi cho vectorization, nhưng **bài lab hiện tại không chứng minh HotSpot đã phát sinh lệnh SIMD**. Phép cập nhật accumulator theo khóa là một truy cập gián tiếp, không giống vòng cộng hai mảng liên tiếp đơn giản. Nếu muốn thử SIMD, nên tách thí nghiệm:

```text
for i = 0 .. N-1:
    newX[i] = x[i] + vx[i] * dt
```

Giữ cùng dữ liệu và công thức, kiểm tra tail khi `N=0,1,W-1,W,W+1`; nếu dùng floating-point, có thể có khác biệt làm tròn/FMA. Không chuyển `long durationMs` thành `float` nếu bài toán yêu cầu kết quả số nguyên chính xác.

**SIMD không sửa lỗi lệch hàng**: nếu `x[i]` thuộc entity A nhưng `vx[i]` thuộc B, đường vector chỉ áp dụng sai vận tốc nhanh hơn.

## 22. Song song hóa là một biến thử khác

Hai phiên bản trong lab chạy **một thread**. Chỉ sau khi hiểu hành vi một thread mới nên thử chia `N` hàng cho nhiều worker.

Một phương án parallel aggregation có thể:

1. Mỗi worker chỉ đọc một khoảng hàng hoặc snapshot bất biến.
2. Mỗi worker có `count[64]` và `sum[64]` **riêng**.
3. Sau barrier, reducer gộp các partial bằng `Math.addExact`.
4. Chỉ công bố kết quả cuối khi tất cả partial hợp lệ và không có worker còn sửa shared data.

Không để nhiều worker cập nhật cùng `long[]` thông thường mà không có synchronization. Nếu hai worker ghi những phần tử khác nhau nhưng chung cache line, **false sharing** vẫn có thể giảm throughput dù không có data race ở từng ô. Kết quả của phép đo multithread phải báo số worker, cores, phân vùng, overhead merge và memory bandwidth; không gán mọi cải thiện cho SoA.

## 23. Diễn giải kết quả: kịch bản và kết luận hợp lệ

| Nếu quan sát | Điều có thể kết luận | Điều chưa được kết luận |
| --- | --- | --- |
| Column kernel thấp hơn Object kernel trên một dataset | Trên cấu hình đó, kernel cột có số đo thấp hơn | SoA luôn tốt hơn mọi workload |
| Column kernel tốt nhưng build rất tốn | Chi phí chuyển đổi có thể làm end-to-end xấu đi | Chỉ nhìn kernel là đủ để đổi kiến trúc |
| Hai kernel gần nhau, dao động giữa fork | Chưa đủ bằng chứng khác biệt | Hai triển khai chắc chắn bằng nhau ở mọi máy |
| Column dùng ít memory cho riêng payload | Các mảng nguyên thủy có footprint phần tử gọn hơn | Tổng RSS thấp hơn khi còn giữ source |
| Allocation/op của kernel hai nhánh giống nhau | Có thể accumulator chi phối allocation trong đường đo | Source object không có chi phí cấp phát |
| Khi `K` tăng, tổng cost của column có lợi hơn | Projection có thể được amortize trên snapshot dùng lặp | Snapshot luôn được dùng lại K lần ở production |
| Khi tăng `GROUPS`, performance đổi | Accumulator/cardinality ảnh hưởng workload | Chênh lệch chỉ do layout nguồn |

**Nếu không quan sát được cải thiện vượt nhiễu**, nên ghi “chưa đủ bằng chứng để chuyển đổi” và giữ thiết kế dễ hiểu hơn, trừ khi có lý do khác như memory budget hoặc hợp đồng vận hành.

## 24. Những sai lầm thường gặp khi làm bài

1. **Sinh ngẫu nhiên hai dataset riêng** rồi so thời gian.
2. So `StudyEvent[]` với `long[]` nhưng một bên lọc accepted, bên kia không lọc.
3. Dùng `int` tổng duration ở một bên, `long` ở bên kia.
4. Chuyển `durationMs` sang `float` rồi cho khác biệt làm tròn là vô hại.
5. Để một nhánh tính lỗi/validate đầy đủ, nhánh kia bỏ qua.
6. Đo `project + aggregateColumns` so với chỉ `aggregateObjects` rồi gọi đó là “kernel comparison”.
7. Ngược lại, bỏ `project` khỏi phép đo end-to-end và chỉ công bố kernel cột.
8. Dùng hai kiểu kết quả khác nhau, hoặc một bên chỉ tính tổng chung thay vì group.
9. Chỉ so tổng count/sum toàn bộ, để lỗi tráo khóa học lọt qua.
10. Chỉ kiểm độ dài các cột mà quên kiểm giá trị theo row.
11. Sort hoặc xóa một cột riêng làm lệch row mapping.
12. Tái sử dụng `rows[]` mutable trong lúc đo khiến A và B đọc hai revision.
13. Benchmark vòng chạy đầu, không warm-up, không fork.
14. Chọn con số tốt nhất trong nhiều lần chạy, bỏ mọi kết quả khác.
15. So `ns/op` của một batch với `ns/op` của một record.
16. Quên tính memory của **source lẫn projection** cùng còn sống.
17. Nhầm allocation nhiều với memory leak; không xét live set và retention.
18. Suy rằng JIT chắc chắn đã vectorize vì dữ liệu được lưu trong mảng.
19. Tăng số worker đồng thời với đổi layout, không thể tách nguyên nhân.
20. Bỏ chi phí parse, I/O, queue, commit và GC khi ứng dụng thật bị chi phối bởi các bước đó.
21. Ép mọi đường nghiệp vụ dùng SoA dù phần lớn chỉ tra một object chi tiết theo ID.
22. Dùng một benchmark nhỏ để quyết định bỏ mô hình nguồn cần cho audit/replay.
23. Không có khả năng rollback khi projection stale hoặc vi phạm schema.
24. Kết luận “cột nhanh hơn” chỉ từ độ dài source code hoặc kích thước payload lý thuyết.

## 25. Bài tập nâng cao

### Nhóm A — Kiểm chứng tính đúng

1. Thay bộ dữ liệu sinh ngẫu nhiên bằng năm sự kiện E1–E5 ở mục 3. So từng bucket với bảng tính tay.
2. Tạo input rỗng, một sự kiện và hàng loạt sự kiện cùng một khóa. Giữ `accepted=false` không đóng góp vào count/sum.
3. Thêm test overflow `Long.MAX_VALUE + 1` trên cùng khóa; cả hai đường phải ném `ArithmeticException`.
4. Cố tình đảo `durationsMs[0]` và `durationsMs[1]` mà không đổi `courseCodes`. Giải thích vì sao tổng toàn bộ có thể không phát hiện lỗi nhưng kết quả theo khóa thì có.
5. Thêm trường `eventId` phục vụ dedup. Mô tả vì sao phải dedup trong **cùng một bước chuẩn hóa** trước khi so hai layout, hoặc phải viết cùng thuật toán dedup cho hai đường.

### Nhóm B — Phép đo và thống kê

6. Chạy bốn giá trị `N=0,1,65536,1000000`, ghi đầu ra, JDK/CPU và nhận xét khi đồng hồ gần độ nhiễu.
7. Tích hợp JMH, chạy hai kernel và projection trên cùng seed; ghi mean, error/variation, allocation/op. Không dùng `projectionCost` như một phép tính cùng output với hai kernel.
8. So cùng dữ liệu với `accepted` luôn true, luôn false, rồi xen kẽ 50%. Giải thích nhánh, công việc accumulator và locality.
9. Tăng `GROUPS` lên 4096 và 65536 trong **một phiên bản mới của bài lab**, thay đồng bộ mọi chỗ. So tác động của kích thước accumulator/cardin­ality mà không lẫn với chuyển layout.
10. Đo end-to-end theo `K=1,2,5,10,50`. Ước lượng hòa vốn và kiểm tra liệu kết quả thật có phù hợp mô hình `P + K×C` hay không.
11. Thử nhiều seed cố định trên cả hai đường; ghi biến thiên giữa dataset thay vì lấy seed có lợi nhất cho một phiên bản.
12. Quan sát JFR allocation/GC và giải thích vì sao hai kernel cùng cấp phát `Totals` nhưng source preparation khác nhau.

### Nhóm C — Thiết kế dữ liệu

13. Giữ một bản copy dữ liệu nguồn để kiểm thử nhưng đo peak memory khi `rows` và `columns` cùng sống. Mô tả lúc nào có thể bỏ source và lúc nào không thể.
14. Thử `boolean[]` hoặc bitset thay `byte[] acceptedFlags`. Xác định rằng thay representation của flag cũng là **biến thử khác**, cần kiểm tra lại phép lọc và chi phí giải mã.
15. Thêm cột tùy chọn `deviceCode` với membership mask. Phân biệt `0` là giá trị hợp lệ với việc trường không tồn tại.
16. Dùng dictionary `courseCode ↔ courseId` trong một batch; giải thích vì sao code `7` của hai batch có dictionary khác nhau không mặc định đại diện cùng khóa học.
17. Viết API `append`/`remove` cho cột cùng một owner. Bảo đảm **mọi cột căn chỉnh**, xóa bằng swap-remove cập nhật ID→row và không để consumer đọc snapshot dở.
18. So nhóm tác vụ truy cập cả ba trường với một tác vụ chỉ đọc `durationMs`; nêu tại sao layout tối ưu có thể khác nhau.

### Nhóm D — Tích hợp và ra quyết định

19. Thiết kế một pipeline `JSON → validate → StudyEvent[] → projection → aggregate → commit` và đường baseline không có projection. Xác định các điểm bắt/kết thúc đồng hồ để đo **end-to-end cùng hợp đồng**.
20. Cho cùng snapshot được dùng bởi dashboard, audit và công cụ báo cáo. Quyết định projection nào cần cache, thời gian sống và invalidation theo sourceRevision.
21. Thiết kế một system ECS di chuyển Position bằng Velocity trong cột primitive, kiểm tra cùng entity ở mỗi row và không có structural change khi vòng system chạy.
22. Thiết kế benchmark scalar/SIMD riêng trên phép cộng hai cột số đồng nhất, kiểm tra tail/mask và sai số float; không dùng phép group-by của lab này để tuyên bố SIMD.
23. Đặt điều kiện dừng tối ưu: ngưỡng SLO, chênh lệch tối thiểu có ý nghĩa, ngân sách bộ nhớ, tính đúng và khả năng rollback.
24. Viết một decision record chọn **giữ object**, **dùng projection theo cột cho hot path**, hoặc **chuyển toàn bộ hệ thống**. Nêu bằng chứng cụ thể và ghi “chưa đo” nếu thiếu số liệu.

## 26. Phiếu tự đánh giá và kết luận

| Câu hỏi | Đạt khi |
| --- | --- |
| Cùng dữ liệu? | SoA được tạo từ đúng một `StudyEvent[]` và cùng snapshot |
| Cùng hợp đồng? | Cùng khóa, accepted, durationMs, overflow, output |
| Đúng theo từng khóa? | Count và sum ở đủ 64 bucket bằng nhau |
| Không lệch hàng? | Mọi field cột ứng với đúng nguồn `rows[i]` |
| Có đối chứng dữ liệu nhỏ? | Fixture 5 sự kiện cho count 4, total 23 |
| Có phân biệt build và kernel? | Bảng đo ghi thời gian riêng và cùng đơn vị |
| Có đo lại lặp/fork? | Không kết luận từ hai lượt `nanoTime` thăm dò |
| Có tính chi phí K lượt? | So `K×C_A` với `P+K×C_B` |
| Có xét bộ nhớ và GC? | Không nhầm payload 13N byte với tổng RSS |
| Có quyết định hợp lý? | Không thay mô hình chỉ vì microbenchmark đẹp |

**Tự kiểm tra:** nếu `aggregateColumns` nhanh hơn nhưng `project` phải chạy cho từng request và chiếm nhiều thời gian, liệu ứng dụng thật có nhanh hơn không? Nếu hai cột cùng độ dài nhưng đã bị sort lệch nhau, phép tổng có còn đúng cho từng khóa không? Nếu source object còn được giữ để audit, tổng bộ nhớ hệ thống có thật giảm khi tạo thêm ba cột không? Nếu chưa trả lời bằng hợp đồng và phép đo, đừng tuyên bố một biểu diễn là tốt nhất.

**Ghi nhớ:** so sánh **mảng đối tượng với các mảng nguyên thủy theo cột** là thí nghiệm về **biểu diễn và cách truy cập dữ liệu**, không phải cuộc thi giữa hai đoạn mã bất kỳ. Hãy dùng **cùng dataset logic và thuật toán**, kiểm chứng từng kết quả theo khóa, đo riêng **conversion, kernel và end-to-end theo số lần tái sử dụng**, rồi xem memory/GC và độ biến thiên. SoA có thể hỗ trợ locality, batching, ECS và một số kernel SIMD, nhưng không tự giải quyết tính đúng, aliasing hay chi phí dựng dữ liệu. **Chỉ chọn độ phức tạp mới khi lợi ích được chứng minh trên workload cần phục vụ.**
