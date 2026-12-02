# Sắp xếp dữ liệu vượt bộ nhớ bằng phân đoạn và trộn

Giả sử pipeline phải sắp xếp **300 triệu sự kiện** theo thời điểm phát sinh trước khi xuất báo cáo hoặc nạp vào một bước xử lý tiếp theo. Nếu chương trình đọc tất cả bản ghi vào `List` rồi gọi `sort`, lượng RAM cần thiết có thể vượt xa khả năng một máy. Không nhất thiết phải mua thêm RAM: ta có thể **chia dữ liệu thành những phân đoạn vừa bộ nhớ, sắp xếp từng phân đoạn và trộn các phân đoạn đã sắp xếp**. Đây là ý tưởng cốt lõi của **external merge sort** (sắp xếp trộn ngoài bộ nhớ).

Bài thuộc chương **Sắp xếp và lựa chọn** của module **DATA_PROCESSING**. Trong những pipeline sử dụng chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, sắp xếp có thể hỗ trợ tạo đầu ra theo thứ tự, chọn bản ghi mới nhất, đối soát dữ liệu hoặc chuẩn bị cho **sort-merge join**. Ta sẽ xây dựng ví dụ Java 17 với Collections, `Comparator`, `PriorityQueue` và Stream API, rồi xem cách áp dụng trong batch, streaming và xử lý phân tán, bao gồm trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Vì sao sắp xếp trong RAM có giới hạn?

Trong Java, cách sắp xếp một danh sách hữu hạn thông thường là:

```java
List<Event> events = loadAllEvents(); // Giả sử nạp tất cả vào RAM.
events.sort(
    Comparator.comparing(Event::eventTime)
              .thenComparing(Event::eventId)
);
```

Đoạn này hợp lý **nếu toàn bộ dữ liệu và bộ nhớ phụ trợ của quá trình sort vừa RAM**. Nhưng với dữ liệu lớn:

- Mỗi bản ghi chiếm không chỉ số byte của file mà còn bộ nhớ của object Java, `String`, `BigDecimal`, danh sách, tham chiếu và metadata.
- Garbage collector phải quản lý nhiều object; bộ nhớ khả dụng thực tế còn dùng cho buffer, trạng thái join/group, runtime và các tác vụ khác.
- Nguồn có thể lớn hơn nhiều lần dung lượng RAM; thậm chí nếu vừa RAM, nạp toàn bộ khiến thời gian chờ đầu ra cao và khả năng phục hồi kém.

**Dữ liệu hữu hạn vẫn có thể rất lớn.** Ngược lại, dữ liệu liên tục dù tốc độ thấp cũng có thể không có điểm kết thúc tự nhiên; không thể đợi “đọc hết mọi sự kiện” để hoàn tất một thứ tự toàn cục.

Đặt:

- `N`: tổng số bản ghi cần sắp xếp trong một công việc hữu hạn;
- `B`: số bản ghi tối đa có thể chứa **an toàn** trong một phân đoạn ở RAM (ví dụ minh họa; trong sản xuất phải tính ngân sách theo byte);
- `R = ceil(N / B)`: số phân đoạn đã sắp xếp ban đầu (*sorted runs*);
- `F`: số run tối đa được trộn đồng thời (*merge fan-in*).

Khi `N > B`, ta không thể gom mọi bản ghi vào bộ nhớ. Nhưng có thể sắp xếp `B` bản ghi mỗi lần và lưu kết quả tạm ra đĩa.

## 2. Thuật toán external merge sort

Thuật toán gồm hai giai đoạn chính và có thể cần nhiều lượt trộn.

### Giai đoạn A — Tạo các phân đoạn đã sắp xếp (*run generation*)

1. Mở nguồn dữ liệu bằng luồng đọc tuần tự, không dùng `readAllLines()` cho file lớn.
2. Đọc tối đa một lượng dữ liệu phù hợp ngân sách RAM; parse và chuẩn hóa khóa sắp xếp theo hợp đồng.
3. Sắp xếp các bản ghi trong RAM bằng cùng một `Comparator`.
4. Ghi bản ghi đã sắp xếp ra một **file run tạm** và giải phóng bộ nhớ của phân đoạn.
5. Lặp lại cho đến hết đầu vào đã xác định.

Ví dụ `N=10`, bộ nhớ chỉ giữ tối đa `B=4` bản ghi:

```text
Đầu vào:       8  3  9  1 | 7  2  5  6 | 4  0
Phân đoạn 1:   8  3  9  1    -> run-1: 1  3  8  9
Phân đoạn 2:   7  2  5  6    -> run-2: 2  5  6  7
Phân đoạn 3:   4  0          -> run-3: 0  4
```

Mỗi run **đã được sắp xếp nội bộ**, nhưng nối các run lại chưa tạo ra thứ tự toàn cục. Run 3 vẫn chứa `0` dù nằm cuối theo thứ tự file.

### Giai đoạn B — Trộn các run đã sắp xếp (*k-way merge*)

Giữ một bản ghi đầu hiện tại từ mỗi run. Trong mỗi bước:

1. Chọn bản ghi nhỏ nhất theo `Comparator` trong số các bản ghi đầu.
2. Ghi bản ghi đó vào đầu ra.
3. Đọc bản ghi tiếp theo **từ đúng run vừa lấy**.
4. Lặp cho tới khi mọi run đều hết.

Ta thường dùng `PriorityQueue` (min-heap) để lấy bản ghi đầu nhỏ nhất trong `O(log F)` thao tác, thay vì quét tất cả `F` run mỗi bước.

```mermaid
flowchart TB
    I["File đầu vào rất lớn"] --> S["Đọc từng phân đoạn vừa RAM"]
    S --> A["Sort trong RAM, ghi run A"]
    S --> B["Sort trong RAM, ghi run B"]
    S --> C["Sort trong RAM, ghi run C"]
    A --> Q["PriorityQueue giữ đầu mỗi run"]
    B --> Q
    C --> Q
    Q --> M["Đọc nhỏ nhất, bổ sung phần tử từ run tương ứng"]
    M --> O["File đầu ra được sắp xếp toàn cục"]
```

Với ba run trong ví dụ, tiến trình merge lần lượt tạo:

```text
run-1: 1 3 8 9
run-2: 2 5 6 7
run-3: 0 4

Đầu ra: 0 1 2 3 4 5 6 7 8 9
```

**Chỉ giữ một phần đầu của mỗi run trong RAM**, không đọc toàn bộ nội dung run. Nếu `F` nhỏ hơn số run `R`, cần trộn theo nhóm nhiều lượt.

## 3. Khi số phân đoạn nhiều hơn số file có thể mở

Một máy không thể mở tùy ý hàng nghìn hoặc hàng triệu file đồng thời: có giới hạn **file descriptor/handle**, buffer, bandwidth và số thao tác I/O. Vì vậy, chọn `F` để giới hạn số run trộn trong một lượt.

Giả sử `R=9`, `F=3`:

```text
Lượt 0 (run đã sort):
   r1 r2 r3 | r4 r5 r6 | r7 r8 r9

Lượt 1:
   merge(r1,r2,r3) -> m1
   merge(r4,r5,r6) -> m2
   merge(r7,r8,r9) -> m3

Lượt 2:
   merge(m1,m2,m3) -> sorted-output
```

Với `R > 1`, số lượt trộn ở trường hợp cân đối xấp xỉ:

\[
P = \left\lceil \log_F(R) \right\rceil, \qquad F \ge 2.
\]

Trong mỗi lượt trộn, dữ liệu thường phải được **đọc một lần và ghi một lần**; bước tạo run ban đầu cũng đọc nguồn và ghi run. Với kích thước bản ghi trung bình tương đương nhau, tổng lượng dữ liệu chuyển qua lưu trữ xấp xỉ `2N(1+P)` lượt bản ghi (không tính metadata, caching, nén và việc di chuyển/đổi tên file cuối). Nếu một số nhóm chỉ có một run, số lần ghi thực tế có thể thấp hơn.

| Yếu tố | Ảnh hưởng |
| --- | --- |
| **Kích thước phân đoạn `B`** | Tăng `B` giảm số run; nhưng tăng nhu cầu RAM |
| **Fan-in `F`** | Tăng `F` giảm lượt trộn; nhưng cần thêm file mở, buffer và phần tử trong heap |
| **Đọc/ghi tuần tự** | Thường tận dụng đĩa tốt hơn truy cập ngẫu nhiên trên lượng dữ liệu lớn |
| **Định dạng run** | Nén có thể giảm I/O nhưng tăng CPU; format nhị phân có thể giảm chi phí parse |
| **Kích thước bản ghi** | Bản ghi lớn làm ngân sách “tối đa X bản ghi” không ổn định |
| **Bộ nhớ còn trống** | Phải chừa RAM cho JVM, GC, page cache, heap và state của pipeline |

**Lưu ý:** `B` theo số bản ghi chỉ giúp giảng giải. Ở production, một bản ghi có thể lớn gấp hàng nghìn lần bản khác; hãy chọn kích thước phân đoạn theo **byte thực tế hoặc ước lượng an toàn**, có giới hạn kích thước một bản ghi và buffer.

### Độ phức tạp

- **Tạo run:** `R` phép sort trong RAM, tổng khoảng `O(N log B)` lần so sánh nếu mỗi run có tối đa `B` bản ghi.
- **Trộn:** mỗi lượt là `O(N log F)` lần so sánh qua heap; toàn quá trình `O(P N log F)`.
- **RAM:** khoảng `O(B + F)` bản ghi cộng các buffer đọc/ghi, heap, object và metadata, **không phụ thuộc tuyến tính vào `N`** nếu đã giới hạn kích thước phân đoạn.
- **Lưu trữ tạm:** cần nơi chứa run và kết quả trung gian; trong triển khai nhiều lượt, có giai đoạn cần khoảng tổng dung lượng các run đầu vào **cộng** các run đầu ra. Không giả định đĩa tạm chỉ cần bằng một phần nhỏ của dữ liệu.

Điểm tối ưu thực tế thường nằm ở **số lượt đọc/ghi đĩa và bố trí bộ nhớ**, không chỉ số phép so sánh.

## 4. Định nghĩa thứ tự trước khi viết code

Sắp xếp đúng về thuật toán nhưng **sai khóa** sẽ tạo dữ liệu sai về nghiệp vụ. Với sự kiện thanh toán, có thể yêu cầu:

```text
ORDER BY eventTime ASC, eventId ASC, originalSequence ASC
```

Trong đó:

- `eventTime` là `Instant` đã parse từ thời gian có offset. Nếu sort theo chuỗi timestamp gốc, `2026-11-29T00:05:00+07:00` có thể không được xếp đúng so với biểu diễn UTC của cùng thời điểm.
- `eventId` làm khóa phụ để tạo thứ tự toàn phần ổn định theo quy ước mã.
- `originalSequence` là vị trí của bản ghi trong **snapshot đầu vào đã chốt**, giúp giữ thứ tự gốc khi hai khóa trước giống nhau.

| Dữ liệu | `eventTime` chuẩn UTC | `eventId` | Khóa cuối cùng |
| --- | --- | --- | --- |
| `2026-11-29T00:01:00+07:00` | `2026-11-28T17:01:00Z` | `E2` | `seq=2` |
| `2026-11-28T17:01:00Z` | `2026-11-28T17:01:00Z` | `E1` | `seq=4` |
| `2026-11-29T00:01:00+07:00` | `2026-11-28T17:01:00Z` | `E2` | `seq=9` |

Khi sort theo `Instant` rồi `eventId`, thứ tự là **`E1(seq=4)`, `E2(seq=2)`, `E2(seq=9)`**. Trường `seq` giúp lần nhận sau vẫn đứng sau lần nhận trước khi hai khóa nghiệp vụ bằng nhau.

### Comparator phải nhất quán trong cả hai giai đoạn

Một yêu cầu quan trọng:

> Mỗi run và mọi lượt merge phải dùng **cùng một thứ tự so sánh**, bao gồm chính sách về `null`, chữ hoa/thường, locale, kiểu số, múi giờ và tie-break.

Nếu sort run theo timestamp nhưng merge theo `eventId`, tiền đề “mỗi run đã sorted theo cùng comparator” không còn đúng và kết quả merge **không bảo đảm được sắp xếp**.

Comparator nên có tính bắc cầu và nhất quán theo dữ liệu. Đừng dùng phép trừ như `a.timestamp - b.timestamp` trên `long` vì có thể tràn số; dùng `Long.compare`, `Instant.compareTo` hoặc chuỗi so sánh kiểu an toàn. Đừng dựa vào thứ tự lặp của `HashMap` hoặc tiến độ thread để quyết định thứ tự nghiệp vụ.

### Sắp xếp ổn định và bản ghi trùng

**Stable sort** giữ thứ tự tương đối của những bản ghi có khóa so sánh bằng nhau. Nếu run được sort ổn định nhưng merge tự chọn run theo cách tùy ý khi bằng khóa, toàn pipeline vẫn có thể mất ổn định. Một cách đơn giản trong batch là bổ sung **`originalSequence`** vào comparator, tạo thứ tự tất định ngay cả khi có nhiều run.

**Sắp xếp không phải khử trùng.** Hai lần nhận cùng `eventId` có thể vẫn cùng tồn tại sau sort. Nếu muốn dedup theo `eventId`, cần một hợp đồng riêng về phạm vi ID, xung đột cùng ID, phiên bản bản ghi và cách chọn sự kiện được giữ. Nếu khóa chính của sort là thời gian, **hai bản ghi cùng `eventId` nhưng khác thời gian có thể không đứng cạnh nhau**; chỉ kiểm tra bản ghi liền trước sẽ không đủ để khử trùng an toàn.

## 5. Java 17: chương trình external merge sort có nhiều lượt trộn

Ví dụ độc lập sau:

1. Tạo một file TSV mẫu chứa **9 bản ghi** chưa sắp xếp.
2. Đọc file theo dòng, mỗi lần chỉ giữ tối đa **3 bản ghi** để tạo một run.
3. Ghi các run đã sort ra file tạm bằng UTF-8.
4. Trộn tối đa **2 run cùng lúc** bằng `PriorityQueue`, nên có nhiều lượt merge.
5. In đầu ra đã sắp xếp; dọn những file demo sinh ra.

Ở đây, file đầu vào có đúng ba cột, cách nhau bằng tab:

```text
eventId<TAB>eventTimeISOWithOffset<TAB>amountVnd
```

Đây là định dạng minh họa **không cho phép tab/newline bên trong trường** và yêu cầu `eventId` là mã chữ/số/dấu gạch ngang. Với CSV/JSON/Avro/Parquet thực tế, hãy dùng parser tương ứng; không tự tách chuỗi theo dấu phẩy nếu trường có quoting. Run tạm lưu thêm số thứ tự nguồn để giữ thứ tự toàn phần:

```text
sequence<TAB>eventId<TAB>canonicalInstant<TAB>amountVnd
```

### Mã nguồn hoàn chỉnh

Lưu ví dụ thành `ExternalMergeSortDemo.java` khi muốn chạy thử:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.stream.Stream;

public class ExternalMergeSortDemo {
    record Event(long sequence, String eventId,
                 Instant eventTime, BigDecimal amountVnd) {}
    record Head(Event event, int readerIndex) {}

    static final Comparator<Event> ORDER =
        Comparator.comparing(Event::eventTime)
            .thenComparing(Event::eventId)
            .thenComparingLong(Event::sequence);

    static Event parseInput(String line, long sequence) {
        String[] fields = line.split("\t", -1);
        if (fields.length != 3
                || !fields[0].matches("[A-Za-z0-9-]+")
                || !fields[2].matches("[0-9]+")) {
            throw new IllegalArgumentException(
                "INVALID_INPUT at line " + sequence);
        }
        try {
            return new Event(
                sequence,
                fields[0],
                OffsetDateTime.parse(fields[1]).toInstant(),
                new BigDecimal(fields[2])
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "INVALID_TIMESTAMP_OR_AMOUNT at line " + sequence, ex);
        }
    }

    // Run giữ timestamp UTC và sequence để không phải suy thứ tự từ tên file.
    static String encode(Event event) {
        return event.sequence() + "\t" + event.eventId() + "\t"
            + event.eventTime() + "\t" + event.amountVnd().toPlainString();
    }

    static Event decode(String line) {
        String[] fields = line.split("\t", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("CORRUPT_RUN_RECORD");
        }
        return new Event(
            Long.parseLong(fields[0]), fields[1],
            Instant.parse(fields[2]), new BigDecimal(fields[3])
        );
    }

    // B1: sort tối đa maxRecordsPerRun bản ghi một lần rồi ghi ra đĩa.
    static Path writeSortedRun(List<Event> chunk, Path tempDir)
            throws IOException {
        chunk.sort(ORDER);
        Path run = Files.createTempFile(tempDir, "run-", ".tsv");
        try (BufferedWriter out =
                Files.newBufferedWriter(run, StandardCharsets.UTF_8)) {
            for (Event event : chunk) {
                out.write(encode(event));
                out.newLine();
            }
        }
        return run;
    }

    static List<Path> createRuns(
            Path input, Path tempDir, int maxRecordsPerRun)
            throws IOException {
        List<Path> runs = new ArrayList<>();
        List<Event> chunk = new ArrayList<>(maxRecordsPerRun);
        long sequence = 0;

        try (BufferedReader in =
                Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = in.readLine()) != null) {
                sequence++;
                chunk.add(parseInput(line, sequence));
                if (chunk.size() >= maxRecordsPerRun) {
                    runs.add(writeSortedRun(chunk, tempDir));
                    chunk.clear();
                }
            }
        }

        if (!chunk.isEmpty()) {
            runs.add(writeSortedRun(chunk, tempDir));
        }
        return runs;
    }

    // B2: giữ đầu mỗi run trong min-heap, không tải toàn bộ run vào RAM.
    static Path mergeRuns(List<Path> group, Path tempDir)
            throws IOException {
        Path merged = Files.createTempFile(tempDir, "merged-", ".tsv");
        List<BufferedReader> readers = new ArrayList<>();
        PriorityQueue<Head> heap = new PriorityQueue<>(
            Comparator.comparing(Head::event, ORDER)
                      .thenComparingInt(Head::readerIndex)
        );

        try (BufferedWriter out =
                Files.newBufferedWriter(merged, StandardCharsets.UTF_8)) {
            for (int index = 0; index < group.size(); index++) {
                BufferedReader reader = Files.newBufferedReader(
                    group.get(index), StandardCharsets.UTF_8);
                readers.add(reader);
                String first = reader.readLine();
                if (first != null) {
                    heap.add(new Head(decode(first), index));
                }
            }

            while (!heap.isEmpty()) {
                Head smallest = heap.remove();
                out.write(encode(smallest.event()));
                out.newLine();

                BufferedReader source = readers.get(smallest.readerIndex());
                String next = source.readLine();
                if (next != null) {
                    heap.add(new Head(
                        decode(next), smallest.readerIndex()));
                }
            }
        } finally {
            for (BufferedReader reader : readers) {
                reader.close();
            }
        }
        return merged;
    }

    static void externalSort(Path input, Path output, Path tempDir,
                             int maxRecordsPerRun, int fanIn)
            throws IOException {
        if (maxRecordsPerRun < 1 || fanIn < 2) {
            throw new IllegalArgumentException("INVALID_LIMITS");
        }
        List<Path> runs = createRuns(input, tempDir, maxRecordsPerRun);

        if (runs.isEmpty()) {
            try (BufferedWriter out =
                    Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {
                // Nguồn rỗng -> đầu ra rỗng.
            }
            return;
        }

        while (runs.size() > 1) {
            List<Path> nextPass = new ArrayList<>();
            for (int start = 0; start < runs.size(); start += fanIn) {
                int end = Math.min(start + fanIn, runs.size());
                List<Path> group = runs.subList(start, end);
                if (group.size() == 1) {
                    nextPass.add(group.get(0)); // Không cần chép lại.
                } else {
                    Path merged = mergeRuns(group, tempDir);
                    nextPass.add(merged);
                    for (Path oldRun : group) {
                        Files.delete(oldRun); // Chỉ sau khi merge thành công.
                    }
                }
            }
            runs = nextPass;
        }
        Files.move(runs.get(0), output,
            StandardCopyOption.REPLACE_EXISTING);
    }

    public static void main(String[] args) throws IOException {
        Path tempDir = Files.createTempDirectory("sort-demo-");
        try {
            Path input = tempDir.resolve("input.tsv");
            Path output = tempDir.resolve("sorted.tsv");
            Files.write(input, List.of(
                "E7\t2026-11-28T17:09:00Z\t70000",
                "E2\t2026-11-29T00:01:00+07:00\t20000",
                "E4\t2026-11-28T17:05:00Z\t40000",
                "E1\t2026-11-29T00:01:00+07:00\t10000",
                "E6\t2026-11-28T16:59:00Z\t60000",
                "E3\t2026-11-28T17:05:00Z\t30000",
                "E5\t2026-11-28T17:07:00Z\t50000",
                "E8\t2026-11-28T17:09:00Z\t80000",
                "E2\t2026-11-29T00:01:00+07:00\t20000"
            ), StandardCharsets.UTF_8);

            // 9 bản ghi, mỗi run <= 3; chỉ merge hai run mỗi lần.
            externalSort(input, output, tempDir, 3, 2);
            try (BufferedReader in =
                    Files.newBufferedReader(output, StandardCharsets.UTF_8)) {
                String line;
                while ((line = in.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            // Chỉ xóa file trong thư mục riêng của demo.
            try (Stream<Path> files = Files.list(tempDir)) {
                for (Path file : files.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(tempDir);
        }
    }
}
```

Chạy thử với Java 17:

```text
javac ExternalMergeSortDemo.java
java ExternalMergeSortDemo
```

Kết quả dự kiến; cột đầu là `originalSequence`, các timestamp đều đã chuẩn hóa về UTC:

```text
5	E6	2026-11-28T16:59:00Z	60000
4	E1	2026-11-28T17:01:00Z	10000
2	E2	2026-11-28T17:01:00Z	20000
9	E2	2026-11-28T17:01:00Z	20000
6	E3	2026-11-28T17:05:00Z	30000
3	E4	2026-11-28T17:05:00Z	40000
7	E5	2026-11-28T17:07:00Z	50000
1	E7	2026-11-28T17:09:00Z	70000
8	E8	2026-11-28T17:09:00Z	80000
```

Vì `maxRecordsPerRun=3`, chương trình tạo ba run ban đầu; vì `fanIn=2`, lượt trộn đầu tạo hai run, lượt tiếp theo tạo một file cuối. **Bất kể dữ liệu đầu vào lớn đến đâu**, vòng đọc không cố giữ toàn bộ nguồn trong RAM. Tuy nhiên, đây vẫn là ví dụ đơn giản: giới hạn theo **số bản ghi**, không phải byte, và file TSV tạm được parse thành object mỗi lần merge.

### Giới hạn của chương trình minh họa

- **Dữ liệu lỗi:** ví dụ dừng khi gặp input sai schema/timestamp/số tiền. Production có thể định tuyến bản ghi lỗi sang quarantine với `sourceRef`/reason code, nhưng phải đối soát bản ghi đã loại; không được lặng lẽ `continue`.
- **Ghi bền vững:** ví dụ không triển khai checkpoint, manifest run, `fsync`, checksum, atomic publish hay phục hồi sau crash. Nếu job lỗi, các run chỉ là dữ liệu tạm cần được xử lý theo cơ chế điều phối.
- **Đầu ra:** `Files.move(..., REPLACE_EXISTING)` **không mặc nhiên là một giao dịch atomic trên mọi hệ thống file**. Production nên ghi vào staging, xác nhận đầy đủ và công bố qua atomic rename hoặc manifest/transaction được hỗ trợ, rồi mới đánh dấu job hoàn tất.
- **Quản lý RAM:** `new ArrayList<>(maxRecordsPerRun)` có thể cấp phát quá nhiều nếu cấu hình sai; cần giới hạn byte, kích thước dòng, số record và ngân sách heap trong ứng dụng thực.
- **Quản lý tài nguyên:** cơ chế đóng nhiều reader và xóa file trong ví dụ phục vụ học thuật; triển khai thực tế cần xử lý lỗi khi đóng reader, chính sách dọn tệp tạm, giới hạn tổng dung lượng đĩa, lựa chọn `fanIn` theo số handle còn trống và quan sát I/O.
- **Định dạng và encoding:** ví dụ chỉ chấp nhận TSV đơn giản, không xử lý nội dung trích dẫn/escape, schema version, nén hoặc dữ liệu nhiều trường. `originalSequence` dùng trên một snapshot duy nhất; với nhiều phân vùng phải thiết kế khóa thứ tự tất định theo nguồn/partition/offset nếu cần.

## 6. Kiểm chứng đúng thứ tự và bảo toàn dữ liệu

Kết quả “không ném exception” chưa chứng minh external sort đúng. Một phép sort phải bảo toàn **tập bản ghi (có cả bội số)** và đáp ứng thứ tự.

### Bất biến khi tạo run

Với mỗi phân đoạn được ghi, các bản ghi phải không giảm theo `Comparator`:

```text
for every adjacent pair (run[i-1], run[i]):
    comparator(run[i-1], run[i]) <= 0
```

Số bản ghi trong mọi run cộng lại phải bằng số bản ghi đầu vào đã được **chấp nhận**:

```text
inputReceived = accepted + rejected + duplicateDelivery
sum(count(run)) = accepted
```

Phương trình trên chỉ áp dụng nếu pipeline có bước chống trùng trước sort và ba nhánh loại trừ nhau. **Đối với mã ví dụ**, không có bước khử trùng và không có quarantine, nên `sum(count(run)) = inputReceived = 9`; hai lần nhận `E2` cùng tồn tại trong đầu ra.

### Bất biến khi trộn

Mỗi lần trộn `F` run phải:

- Giữ **đúng số bản ghi và giá trị** của các run đầu vào; không làm mất hoặc tạo thêm.
- Đảm bảo thứ tự không giảm theo **cùng `Comparator`** dùng ở bước tạo run.
- Không lấy phần tử thứ hai của một run trước phần tử đầu của run đó.
- Không dùng giá trị tương đương để **loại bản ghi** nếu hợp đồng không có thao tác distinct/dedup.

Đối với đầu ra cuối, có thể kiểm tra:

```text
count(sortedOutput) = count(acceptedInput)
isNonDecreasing(sortedOutput, comparator) = true
multiset(sortedOutput) = multiset(acceptedInput)
```

Trong đó *multiset* là tập có tính **số lần xuất hiện**, khác `Set` thông thường. So số lượng và thứ tự thôi vẫn chưa đủ: thuật toán bị lỗi có thể bỏ một bản ghi và lặp một bản ghi khác mà tổng số lượng không đổi. Có thể kiểm tra checksum/tổng kiểm theo từng tập hoặc đối chiếu multiset trong các bộ kiểm thử hữu hạn, với nhận thức rằng hash không phải bằng chứng tuyệt đối chống mọi dạng sai hoặc sửa đổi.

### Bài kiểm tra biên nên có

| Tình huống | Điều phải đúng |
| --- | --- |
| Input rỗng | Đầu ra rỗng, không lỗi do không có run |
| Một bản ghi | Đầu ra bằng bản ghi đầu vào theo quy tắc serialize |
| Số bản ghi đúng bằng `B`, `B+1`, `F*B+1` | Không mất dòng cuối, có trộn đúng số run |
| Mọi bản ghi có cùng timestamp | Tie-break giúp kết quả tất định |
| Các timestamp có offset khác nhau nhưng cùng `Instant` | So theo thời điểm đã chuẩn hóa, không so chuỗi gốc |
| Bản ghi trùng hoàn toàn | Giữ cả hai nếu chưa có hợp đồng dedup |
| Sự kiện trùng ID nhưng timestamp khác | Không suy rằng hai bản ghi đứng cạnh nhau |
| File tạm bị cắt cụt hoặc hỏng | Phát hiện qua parse/checksum/count; không công bố đầu ra thiếu |
| Hết dung lượng đĩa, lỗi ghi hoặc mất điện | Không đánh dấu job thành công trước khi output được xác nhận |
| Cấu hình `fanIn=1` hoặc `B=0` | Từ chối cấu hình thay vì lặp không dừng |

## 7. Đặt external sort vào pipeline xử lý dữ liệu

External sort hiếm khi tồn tại độc lập. Nhiều hệ thống kết hợp nó với các bước khác:

```mermaid
flowchart LR
    A["Raw input hữu hạn"] --> B["Chuẩn hóa và kiểm tra"]
    B -->|Hợp lệ| C["Lọc / map / join theo hợp đồng"]
    B -->|Lỗi| Q["Quarantine + audit"]
    C --> D["Tạo sorted runs trên đĩa"]
    D --> E["K-way merge"]
    E --> F["Nhóm, chọn, đối soát hoặc xuất dữ liệu"]
```

### 7.1. Lọc trước hay sau khi sort?

Nếu bộ lọc đơn giản không làm thay đổi khóa và có thể thực hiện đúng trước sort (ví dụ chỉ lấy giao dịch `PAID`), **lọc trước** giúp giảm số bản ghi phải ghi ra đĩa. Nhưng cần tách:

- **Bản ghi lỗi:** sai schema hoặc không parse được thời gian, cần reason code và đường cách ly.
- **Bản ghi hợp lệ bị loại theo nghiệp vụ:** ví dụ `CANCELLED`, được ghi nhận riêng.
- **Bản ghi được tính:** đi vào run và merge.

Không dùng `filter` bỏ âm thầm mọi dữ liệu khó parse rồi coi run còn lại là “toàn bộ nguồn”. Phải có đối soát:

```text
received = includedByRule + excludedByRule + rejected + duplicateDeliveries
```

Chỉ đúng khi các nhánh là **loại trừ nhau ở cùng phạm vi** và dedup được tính đúng. Nếu có nhánh `PENDING`, bổ sung vào công thức.

### 7.2. Sort trước phép join hoặc group có thể có lợi

Một số thuật toán có thể tận dụng dữ liệu đã sort:

- **Sort-merge join:** sắp xếp hai đầu vào theo cùng **khóa join**, sau đó duyệt có điều kiện để ghép. Nếu khóa không duy nhất, phải xử lý **bội số** đúng; join có thể tạo nhiều kết quả cho mỗi bản ghi.
- **Streaming aggregation trên đầu vào đã sort theo khóa nhóm:** khi khóa nhóm thay đổi, ta có thể hoàn tất nhóm trước đó và ghi kết quả mà không cần giữ `Map` cho mọi nhóm, miễn là input hữu hạn và thứ tự nhóm được bảo đảm.
- **Dedup theo khóa:** khi sort theo khóa chống trùng, các bản ghi cùng khóa liền nhau; khi sort theo một khóa khác, không thể dựa vào tính liền kề.
- **Top-K:** nếu chỉ cần K bản ghi lớn nhất theo một metric, một heap kích thước K có thể tiết kiệm hơn sort toàn bộ, với bộ nhớ `O(K)` và thời gian `O(N log K)` khi `K` nhỏ. Top-K không thay thế yêu cầu xuất **tất cả** bản ghi theo thứ tự.

Ví dụ Stream API sau chỉ phù hợp nếu dữ liệu đã nhỏ hoặc ở phạm vi đã chốt:

```java
List<String> ids = List.of("E3", "E1", "E2");
List<String> sortedIds = ids.stream()
    .sorted()
    .toList();
// ["E1", "E2", "E3"]
```

`Stream.sorted()` là **phép toán có trạng thái (stateful)**; với input lớn, nó thường cần buffer đáng kể để quyết định toàn bộ thứ tự. `parallelStream().sorted()` cũng **không tự tạo external sort trên đĩa** hoặc một engine phân tán. Muốn sắp xếp vượt RAM, phải tổ chức lưu run và merge bằng cơ chế ngoài bộ nhớ hoặc dùng hệ thống xử lý dữ liệu hỗ trợ.

## 8. Batch, streaming và phân tán khác nhau ra sao?

### Batch: phù hợp với sort toàn cục trên tập hữu hạn

Batch có ranh giới đầu vào như file đã chốt, phiên bản snapshot hoặc đoạn offset xác định. Có thể external sort toàn tập, xác nhận đủ dữ liệu rồi công bố file đã sort. Nếu task lỗi, có thể dùng manifest đầu vào và metadata run để phục hồi hoặc khởi chạy lại.

Cần ghi `inputSnapshot`, comparator/ruleVersion, số bản ghi vào/ra, hash hoặc checksum, danh sách run và trạng thái commit. Nếu thay đổi phiên bản của phép chuẩn hóa múi giờ hoặc comparator, **các run cũ không nhất thiết còn dùng được**, vì chúng có thể không sorted theo quy tắc mới.

### Streaming: không có sort toàn cục hoàn chỉnh cho dòng vô hạn

Một dòng sự kiện không có điểm kết thúc sẽ không cho ta biết liệu bản ghi có timestamp nhỏ hơn mọi sự kiện đã thấy còn đến trong tương lai hay không. Do đó, ta **không thể vừa xuất liên tục vừa cam kết một danh sách sorted toàn cục hoàn chỉnh cho toàn bộ nguồn vô hạn** nếu không có giả định và giới hạn bổ sung.

Các phương án khả thi:

1. **Sort theo cửa sổ hữu hạn:** dùng cửa sổ tumbling, ví dụ `[10:00, 10:05)` theo event time, rồi sort các sự kiện thuộc cửa sổ.
2. **Dùng watermark và allowed lateness:** engine xác định khi nào cửa sổ có thể được phát, sửa hoặc đóng; watermark là ước lượng tiến độ theo hợp đồng, không chứng minh tuyệt đối hết sự kiện cũ.
3. **Giữ thứ tự cục bộ:** một số broker có thứ tự trong một partition, nhưng không tự bảo đảm thứ tự theo event time giữa nhiều partition.
4. **Micro-batch:** chốt các đoạn offset hoặc thời gian nhận, external sort từng đoạn; các đoạn đã sorted **không tự đảm bảo** thứ tự toàn cục khi nối lại.

Sự kiện đến muộn phải có chính sách: cập nhật cửa sổ cũ, phát bản sửa có version hoặc cách ly nếu quá thời hạn. Không được xóa state cửa sổ trước khi thời hạn xử lý muộn phù hợp đã kết thúc. Nếu cần file xuất sorted theo ngày sau khi dữ liệu đã chốt, có thể dùng **batch backfill/reconciliation** để tái tạo đầu ra đáng tin.

### Phân tán: sort cục bộ chưa phải sort toàn cục

Nếu mỗi worker xử lý một partition và gọi `sort` cục bộ, đầu ra của các worker **chỉ sorted trong từng partition**. Để có thứ tự toàn cục, thường cần:

1. Lấy mẫu hoặc ước lượng phân bố khóa, xác định **dải khóa (range partition)**.
2. Chuyển bản ghi sang partition theo dải khóa, sao cho dải trước chứa các khóa nhỏ hơn dải sau.
3. External sort cục bộ trong từng partition nếu dữ liệu vượt RAM.
4. Kiểm tra ranh giới dải và xuất các partition theo đúng thứ tự, hoặc merge phần đầu các partition nếu cần.

```mermaid
flowchart TB
    S["Dữ liệu rất lớn"] --> P["Phân phối theo dải khóa"]
    P --> A["Worker A: dải nhỏ -> external sort"]
    P --> B["Worker B: dải giữa -> external sort"]
    P --> C["Worker C: dải lớn -> external sort"]
    A --> O["Ghép các dải đúng thứ tự + kiểm chứng"]
    B --> O
    C --> O
```

Nếu chia theo hash của `eventId`, các bản ghi có timestamp nhỏ/lớn có thể xuất hiện ở mọi partition; chỉ nối các file đã sort theo partition là **sai thứ tự toàn cục**. Nếu chia theo range, phân bố dữ liệu lệch có thể gây *skew*: một worker nhận phần lớn sự kiện. Cần tính lại điểm chia, chọn số partition, theo dõi dung lượng từng run và cân bằng tài nguyên.

### Backpressure và lỗi I/O

External sort tạo lượng I/O đáng kể. Nếu nguồn nhập nhanh hơn tốc độ tạo run hoặc merge, phải giới hạn số buffer, áp dụng backpressure, tạm ngừng nhận hoặc dùng hàng đợi bền vững. **Không được dùng bộ nhớ không giới hạn để chứa các bản ghi “chờ sort”**.

Lỗi thường gặp gồm thiếu dung lượng tạm, file run hỏng, mất quyền truy cập, mất kết nối storage, worker crash và output chưa commit. Nếu một run hỏng, không được lặng lẽ bỏ run đó rồi công bố kết quả. Cần xác thực input/run, khởi chạy lại phần thất bại và chỉ publish khi **mọi partition cần thiết đã hoàn tất**.

## 9. Thiết kế production: checkpoint, manifest và công bố an toàn

Một triển khai có thể ghi manifest cho mỗi giai đoạn:

```yaml
jobId: sort-payments-20261129
inputSnapshot: payments-2026-11-28-v3
comparatorVersion: event-time-id-sequence-v1
schemaVersion: payments.v2
phase: RUN_GENERATION
completedRuns:
  - path: run-0001.bin
    count: 100000
    minKey: "2026-11-28T00:00:00Z"
    maxKey: "2026-11-28T02:59:59Z"
  - path: run-0002.bin
    count: 100000
    minKey: "2026-11-28T00:00:01Z"
    maxKey: "2026-11-28T04:59:59Z"
acceptedCount: 200000
rejectedCount: 0
```

Đây là **đặc tả ví dụ**, không phải file do bài học tự tạo. Trong hệ thật, `minKey/maxKey` phải dùng đúng cấu trúc comparator (cả tie-break nếu cần) và manifest phải có tính nhất quán với run đã commit. `acceptedCount=200000` trong ví dụ chỉ là số đếm của hai run minh họa, **không có nghĩa toàn bộ input đã xử lý** khi `phase` còn là `RUN_GENERATION`.

Một vòng đời có thể là:

- **Input frozen:** chốt nguồn, version, schema và comparator.
- **Runs created:** chỉ ghi manifest của run sau khi file đã ghi và xác nhận đủ.
- **Merge pass committed:** mỗi file merge đã được kiểm tra, ghi metadata và chỉ sau đó mới có thể dọn input run không cần nữa.
- **Output verified:** kiểm tra count, thứ tự, checksum/multiset hoặc đối soát phù hợp.
- **Published:** công bố đường dẫn/manifest phiên bản kết quả để consumer không đọc file đang ghi dở.

Đối với batch có thể chạy lại từ snapshot; đối với streaming có thể cần checkpoint theo offset/window. Quy tắc retry phải **idempotent**, tránh tạo hai phiên bản “chính thức” vì task attempt được chạy lại. Các run tạm cần TTL/dọn theo trạng thái công việc, nhưng không xóa dữ liệu còn cần để phục hồi.

## 10. Bài tập tự thực hành

**Bài 1 — Chia run và trộn.** Cho đầu vào `[11, 4, 8, 2, 9, 1, 7, 5, 6, 3, 10, 0]`, RAM chỉ chứa `B=4` phần tử, fan-in `F=2`. Viết từng run ban đầu, các nhóm trộn ở từng lượt và đầu ra cuối cùng. Có bao nhiêu run ban đầu và tối đa mấy lượt merge?

**Bài 2 — Ước lượng I/O.** Một tập dữ liệu có `N=1.000.000` bản ghi, `B=100.000` bản ghi/run, `F=4`. Ước lượng `R`, số lượt trộn `P` và số lần truyền bản ghi đọc+ghi trong mô hình lý tưởng đã trình bày. Nêu ít nhất hai lý do số I/O thực tế khác ước lượng.

**Bài 3 — Comparator và timestamp.** Hai bản ghi có `eventTime` lần lượt `2026-11-28T17:10:00Z` và `2026-11-29T00:05:00+07:00`. Bản ghi nào đứng trước khi sort tăng dần theo `Instant`? Vì sao sort theo chuỗi gốc là nguy hiểm?

**Bài 4 — Sắp xếp hay chọn Top-K?** Một dashboard chỉ cần 100 đơn có số tiền lớn nhất trong ngày, từ vài trăm triệu đơn. Nên dùng full external sort hay có thể duy trì một heap kích thước 100? Điều gì thay đổi nếu yêu cầu xuất **toàn bộ đơn** theo số tiền giảm dần?

**Bài 5 — Streaming đến muộn.** Cửa sổ event-time `[10:00,10:05)` đã được sort và công bố lúc 10:08; sự kiện có `eventTime=10:03` đến lúc 10:12. Hãy đề xuất cách cập nhật/công bố lại cửa sổ mà consumer không coi phiên bản cũ và mới là hai tập dữ liệu độc lập để cộng chồng.

**Bài 6 — Phân tán.** Hai worker cùng sort theo `eventTime`, nhưng dữ liệu được chia bằng hash của `eventId`. Tại sao nối file A rồi B có thể không sorted toàn cục? Hãy đề xuất một cách phân vùng lại và kiểm chứng ranh giới.

**Gợi ý tự đối chiếu:** Bài 1 tạo ba run ban đầu và cần hai lượt trộn khi `F=2`; Bài 2 có `R=10`, `P=ceil(log_4(10))=2`, ước lượng gần `2N(1+P)=6.000.000` lượt bản ghi đọc/ghi; Bài 3 `00:05+07` tương ứng `17:05Z` nên đứng trước `17:10Z`; Bài 4 heap `O(K)` hợp với Top-K nhỏ, nhưng không cung cấp full sort; Bài 5 cần policy late event và upsert/version; Bài 6 cần range partition hoặc một lượt merge toàn cục.

### Ghi nhớ

- **External merge sort** sắp xếp dữ liệu vượt RAM bằng cách tạo các **run có giới hạn bộ nhớ**, rồi **trộn run đã sort** qua `PriorityQueue` và nhiều lượt nếu cần.
- **Comparator là hợp đồng dữ liệu:** phải thống nhất khóa, múi giờ, tie-break, phiên bản và xử lý `null` trong mọi run và lần merge.
- **Sort không đồng nghĩa dedup, group hay join.** Các thao tác này có thể tận dụng thứ tự, nhưng vẫn cần khóa nghiệp vụ, kiểm tra bội số, trạng thái và đối soát riêng.
- **Đầu vào hữu hạn** có thể được external sort toàn cục; **dòng liên tục** cần cửa sổ, watermark hoặc ranh giới tạm chốt. Sắp xếp cục bộ theo partition không tự đảm bảo thứ tự toàn cục.
- **Điều tiết tải, lưu run bền vững, checkpoint, retry, quản lý file tạm và công bố output theo phiên bản** là phần thiết yếu khi chuyển từ ví dụ Java Collections/Stream API sang pipeline batch hoặc phân tán đáng tin cậy.
