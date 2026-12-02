# Tràn dữ liệu tạm ra đĩa khi vượt bộ nhớ (spill)

> **Chương:** Thuật toán và tài nguyên  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **spill** là việc chuyển dữ liệu/trạng thái trung gian từ RAM sang bộ nhớ ngoài, thường là đĩa, để công đoạn tiếp tục xử lý trong một ngân sách bộ nhớ đã xác định.
2. Phân biệt **dữ liệu đầu vào**, **bộ nhớ heap JVM**, **buffer điều phối**, **dữ liệu tạm trên đĩa** và **kết quả đã commit**; không xem spill là cách giải quyết mọi lỗi thiếu bộ nhớ.
3. Mô tả thuật toán **external merge sort**: tạo các run đã sắp, ghi run, hợp nhất k-way nhiều lượt và kiểm soát số file mở.
4. Triển khai Java 17 để đọc file theo dòng, sắp từng chunk nhỏ, tạo run tạm và hợp nhất có thứ tự mà không tải toàn bộ input vào `List`.
5. Lựa chọn cách spill cho `groupBy`/aggregate, hash join hoặc sort-merge join; biết khi nào top K bằng heap nhỏ không cần external sort.
6. Thiết kế hạn mức RAM/đĩa/I/O, dọn dẹp file tạm, backpressure, retry, bảo mật dữ liệu và các phép kiểm chứng tính đúng giữa xử lý trong RAM và xử lý có spill.

## 2. Spill xuất hiện ở đâu trong một pipeline?

Ví dụ một job `DATA_PROCESSING` đọc 50 triệu giao dịch, lọc `PAID`, nhóm theo `customerId` và sắp theo tổng doanh thu. Nếu sử dụng:

```java
List<Payment> all = sourceStream.toList();
List<Payment> sorted = all.stream()
    .sorted(comparator)
    .toList();
```

thì bộ nhớ có thể tăng theo số bản ghi nguồn, chưa kể đối tượng trung gian và bộ đệm của JVM. Nếu bộ nhớ không đủ, quá trình có thể bị GC kéo dài hoặc ném `OutOfMemoryError` trước khi tạo xong kết quả.

**Spill** chuyển một phần công việc lưu trữ trung gian sang đĩa, ví dụ:

- Sắp xếp từng chunk đủ nhỏ trong RAM, ghi thành **run** có thứ tự rồi merge các run.
- Khi map trạng thái `groupBy` quá lớn, ghi các phân vùng/bản tổng cục bộ ra đĩa để xử lý hoặc merge tiếp.
- Trong join, chia hai phía theo hash thành những phân vùng có thể xử lý lần lượt.
- Ở một engine streaming, một số dạng state được lưu qua state backend có khả năng dùng đĩa thay vì giữ mọi khóa trong heap.

```mermaid
flowchart LR
    I[(Input)] --> P["Parse / validate / filter"]
    P --> M{"Dữ liệu trung gian vừa ngân sách RAM?"}
    M -->|Có| A["Xử lý trong RAM"]
    M -->|Không| B["Chunk / partition / flush"]
    B --> T[(Temporary spill files)]
    T --> R["Merge / reduce / join"]
    A --> O["Finalize + đối soát"]
    R --> O
    O --> S[(Output đã commit)]
```

**File spill không phải kết quả cuối** và cũng không tự động là bản sao lưu phục hồi. Nó là dữ liệu trung gian có vòng đời, định dạng, ngân sách tài nguyên và chính sách dọn dẹp riêng.

## 3. Vì sao “vượt bộ nhớ” phải được hiểu đúng?

Một pipeline có nhiều dạng tiêu thụ bộ nhớ:

| Vùng tài nguyên | Ví dụ | Có được giải quyết chỉ bằng spill không? |
|---|---|---|
| Heap Java | `ArrayList`, `HashMap`, đối tượng bản ghi, chuỗi, `BigDecimal` | **Có thể giảm** nếu thay cấu trúc giữ toàn bộ bằng thuật toán external |
| Buffer đầu vào/đầu ra | `BufferedReader`, decoder, page/batch buffer | Cần đặt giới hạn phù hợp; bản ghi quá dài vẫn nguy hiểm |
| Trạng thái nhóm/join | `Map<Key, Stats>`, hash table build side | Có thể partition/spill; phụ thuộc tính chất thuật toán |
| Queue async/chờ I/O | Nhiều request/future, batch chờ ghi | Cần **backpressure và giới hạn queue**, không chỉ thêm spill |
| Native/off-heap memory | Direct buffer, thư viện native, thread stack | Spill heap không bảo đảm giải quyết |
| Dữ liệu tạm trên đĩa | Run file, hash partition, intermediate shuffle | Cần quota đĩa, IOPS và dọn dẹp |
| Cache hệ điều hành | Page cache khi đọc/ghi file | Có thể chịu tác động I/O; khác heap JVM |

Ví dụ đặt `-Xmx4g` không có nghĩa ứng dụng chỉ sử dụng 4 GB RAM vật lý. Bộ nhớ tổng của tiến trình còn có thread stack, direct buffer, metaspace và phần khác. Ngược lại, chỉ thêm `-Xmx` không sửa được một pipeline vốn cần `O(N)` trạng thái cho N bản ghi khi N liên tục tăng.

### Spill không nhất thiết chỉ chạy đúng lúc RAM đã đầy

Trong một thiết kế tốt, công đoạn thường **flush có kế hoạch trước khi chạm ngưỡng nguy hiểm**, ví dụ khi:

- Số byte ước lượng của buffer đạt `memoryBudgetBytes`.
- Số bản ghi đạt `maxBufferedRows` **và** mỗi bản ghi có giới hạn kích thước.
- Bộ đo cấp phát gần ngưỡng cao, có vùng dự phòng cho merge, GC và tác vụ khác.

Chờ đến khi xảy ra `OutOfMemoryError` rồi mới cố ghi file spill thường là quá muộn: việc tạo đối tượng, buffer hay thông báo lỗi cũng có thể cần cấp phát thêm bộ nhớ.

## 4. Chọn đúng thuật toán trước khi quyết định spill

| Nhu cầu xử lý | Cách trong RAM | Cách dùng bộ nhớ ngoài/giới hạn state |
|---|---|---|
| Sắp xếp toàn bộ N bản ghi | `List.sort` hoặc `Stream.sorted` | **External merge sort** |
| Chọn top K, với K nhỏ | Heap `PriorityQueue` kích thước K | Thường chưa cần spill nếu K và mỗi phần tử đều nhỏ |
| Nhóm theo khóa | `HashMap<Key, Stats>` | Partial aggregation, hash partition spill hoặc sort-based aggregation |
| Join hai tập | Hash join với build-side trong RAM | Partitioned hash join, sort-merge join, lookup theo batch |
| Loại trùng exact | `HashSet`/`LinkedHashMap` theo các khóa đã thấy | Phân vùng theo hash, sắp theo khóa, state store/đĩa |
| Stream vô hạn, state tăng | Map trong heap | State backend có hạn mức, TTL, window; có thể dùng disk-backed state |

Không dùng external sort chỉ vì dữ liệu lớn nếu kết quả chỉ là **top 10** và có một comparator ổn định: heap top K có thể giữ `O(K)` ứng viên, dù vẫn phải đọc qua N bản ghi. Ngược lại, nếu báo cáo cần **thứ tự của toàn bộ N bản ghi**, heap K không đủ.

**Spill không làm sai lệch định nghĩa nghiệp vụ:** `filter`, `dedup`, `groupBy`, `join`, tổng hợp và sort phải giữ cùng tập đầu vào, comparator, tie-break và trạng thái, bất kể các bản ghi được lưu trong RAM hay file tạm.

## 5. External merge sort: ba giai đoạn cốt lõi

Một thuật toán sắp xếp ngoài bộ nhớ thông dụng có ba giai đoạn:

1. **Run generation:** đọc tối đa B phần tử phù hợp RAM, sắp chúng và ghi thành một run có thứ tự.
2. **Multi-way merge:** mở tối đa F run cùng lúc, dùng một min-heap chứa phần tử đầu mỗi run, liên tục lấy phần tử nhỏ nhất và bổ sung phần tử kế tiếp từ đúng run đó.
3. **Multi-pass merge:** nếu số run ban đầu lớn hơn F, hợp nhất qua nhiều lượt cho tới khi còn một run cuối, rồi công bố kết quả.

```mermaid
flowchart TD
    A[(Input tuần tự)] --> B["Chunk 1: sort trong RAM"]
    A --> C["Chunk 2: sort trong RAM"]
    A --> D["Chunk 3: sort trong RAM"]
    B --> R1[(Run 1)]
    C --> R2[(Run 2)]
    D --> R3[(Run 3)]
    R1 --> M["Merge tối đa F run"]
    R2 --> M
    M --> R12[(Run 1+2)]
    R12 --> M2["Merge tiếp với Run 3"]
    R3 --> M2
    M2 --> O[(Output đã sắp)]
```

**Bất biến quan trọng:** mỗi run phải được sắp theo **cùng comparator**; việc merge chọn phần tử nhỏ nhất giữa các đầu run sẽ sinh ra dãy đầu ra có thứ tự. Nếu so theo điểm và nhiều phần tử bằng nhau, hãy có **tie-break ổn định** để thứ tự cuối không phụ thuộc việc chia chunk.

### Độ phức tạp ở mức thuật toán

Gọi:

- `N`: số bản ghi;
- `B`: số bản ghi tối đa trong một chunk, với giới hạn kích thước bản ghi đi kèm;
- `R = ceil(N/B)`: số run ban đầu;
- `F`: số run được mở đồng thời khi merge (`F ≥ 2`).

Thời gian so sánh để tạo run vào khoảng `O(N log B)`. Mỗi lượt merge tốn `O(N log F)` phép so sánh; số lượt merge khoảng `ceil(log_F R)` khi R lớn hơn 1 và các nhóm được hợp nhất đầy đủ. Đĩa phải đọc/ghi dữ liệu trung gian qua nhiều lượt nên chi phí **I/O** thường chi phối khi N rất lớn.

Bộ nhớ cho bộ chọn merge khoảng `O(F)` phần tử đầu run cộng buffer I/O, còn chunk sort cần khoảng `O(B)` bản ghi **theo số phần tử**. Đây chưa phải là giới hạn byte cứng nếu độ dài bản ghi có thể tăng không giới hạn.

## 6. Ví dụ tính tay với nhiều run

Nguồn có bảy bản ghi thanh toán theo thứ tự:

```text
p-01|c-02|11.00
p-02|c-01|20.00
p-03|c-02|15.00
p-04|c-03|7.00
p-05|c-01|9.00
p-06|c-02|2.00
p-07|c-01|5.00
```

Yêu cầu: **sắp theo `customerId` tăng dần; các payment cùng khách giữ thứ tự xuất hiện trong nguồn**. Để bảo toàn thứ tự xuyên nhiều chunk, mỗi bản ghi được gắn `ordinal` là vị trí nguồn bắt đầu từ 0. Comparator thực tế là:

```text
ORDER BY customerId ASC, ordinal ASC
```

Với chunk tối đa **3 bản ghi**, ta tạo ba run:

| Run | Dữ liệu sau khi sort trong chunk |
|---|---|
| 1 (ordinal 0–2) | `p-02@1(c-01)`, `p-01@0(c-02)`, `p-03@2(c-02)` |
| 2 (ordinal 3–5) | `p-05@4(c-01)`, `p-06@5(c-02)`, `p-04@3(c-03)` |
| 3 (ordinal 6) | `p-07@6(c-01)` |

Nếu chỉ cho phép **F = 2 run được merge đồng thời**, lượt đầu merge run 1 và 2, mang run 3 sang lượt kế; lượt hai merge chúng thành kết quả:

```text
p-02@1(c-01), p-05@4(c-01), p-07@6(c-01),
p-01@0(c-02), p-03@2(c-02), p-06@5(c-02),
p-04@3(c-03)
```

Lưu ý trong mỗi nhóm khách, thứ tự là `ordinal ASC` **toàn nguồn**, không phải thứ tự mỗi chunk hay thứ tự các thread ghi file. Nếu chỉ sắp theo `customerId` và tùy ý lấy run nào trước khi bằng khóa, output có thể khác giữa các lần chia và merge.

## 7. Java 17 hoàn chỉnh: chia run và k-way merge có giới hạn

Chương trình sau minh họa **external merge sort** trên file UTF-8 định dạng đơn giản `paymentId|customerId|amountUsd`. Nó không đọc toàn bộ file nguồn vào `List`: chỉ giữ tối đa `maxRows` bản ghi trong chunk và tối đa `fanIn` đầu run trong min-heap của mỗi lượt merge.

**Hợp đồng đơn giản để tập trung vào spill:** mỗi dòng tối đa 128 ký tự UTF-16, không có dấu `|` hoặc newline trong trường; `paymentId` dạng `p-NN`, `customerId` dạng `c-NN`; amount thập phân không âm đúng hai chữ số sau dấu chấm. Đây **không** phải CSV có quote/escape. Bản ghi vi phạm sẽ làm công đoạn thất bại thay vì bị bỏ im lặng. `ordinal` chỉ là metadata dùng bảo toàn thứ tự.

Lưu thành `SpillMergeSortExample.java` và chạy bằng Java 17. `main` tự tạo một nguồn mẫu nhỏ; trong triển khai thực, thay file mẫu bằng đường dẫn nguồn thực và cấp ngân sách rõ ràng.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class SpillMergeSortExample {
    record Row(
        long ordinal,
        String paymentId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Head(int readerIndex, Row row) {}

    private static final Comparator<Row> ORDER =
        Comparator.comparing(Row::customerId)
            .thenComparingLong(Row::ordinal);

    private static final Comparator<Head> HEAD_ORDER =
        Comparator.comparing(Head::row, ORDER)
            .thenComparingInt(Head::readerIndex);

    // Đọc tối đa maxChars ký tự/dòng để không giữ một dòng vô hạn.
    static String boundedLine(BufferedReader reader, int maxChars)
            throws IOException {
        StringBuilder text = new StringBuilder();
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                break;
            }
            if (text.length() >= maxChars) {
                throw new IOException("LINE_TOO_LONG");
            }
            text.append((char) ch);
        }
        if (ch == -1 && text.length() == 0) {
            return null;
        }
        if (text.length() > 0
                && text.charAt(text.length() - 1) == '\r') {
            text.setLength(text.length() - 1);
        }
        return text.toString();
    }

    static Row sourceRow(String line, long ordinal) {
        String[] fields = line.split("\\|", -1);
        if (fields.length != 3
                || !fields[0].matches("p-[0-9]{2}")
                || !fields[1].matches("c-[0-9]{2}")
                || !fields[2].matches(
                    "(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}")) {
            throw new IllegalArgumentException(
                "BAD_PAYMENT_AT_ORDINAL_" + ordinal
            );
        }
        return new Row(
            ordinal, fields[0], fields[1],
            new BigDecimal(fields[2])
        );
    }

    // Run tạm lưu cả ordinal để không mất tie-break xuyên chunk.
    static String encode(Row row) {
        return row.ordinal() + "|"
            + row.paymentId() + "|"
            + row.customerId() + "|"
            + row.amountUsd().toPlainString();
    }

    static Row decodeRun(String encoded) {
        int firstPipe = encoded.indexOf('|');
        if (firstPipe <= 0) {
            throw new IllegalArgumentException("INVALID_RUN_ROW");
        }
        long ordinal = Long.parseLong(
            encoded.substring(0, firstPipe)
        );
        return sourceRow(encoded.substring(firstPipe + 1), ordinal);
    }

    static Path flushRun(Path tempDir, List<Row> buffer)
            throws IOException {
        buffer.sort(ORDER);
        Path run = Files.createTempFile(
            tempDir, "run-", ".txt"
        );
        try (BufferedWriter writer = Files.newBufferedWriter(
                run, StandardCharsets.UTF_8)) {
            for (Row row : buffer) {
                writer.write(encode(row));
                writer.newLine();
            }
        }
        return run;
    }

    static void mergeRuns(List<Path> inputs, Path destination)
            throws IOException {
        List<BufferedReader> readers = new ArrayList<>();
        PriorityQueue<Head> heap =
            new PriorityQueue<>(HEAD_ORDER);
        try {
            for (Path input : inputs) {
                readers.add(Files.newBufferedReader(
                    input, StandardCharsets.UTF_8));
            }
            for (int i = 0; i < readers.size(); i++) {
                String line = boundedLine(readers.get(i), 128);
                if (line != null) {
                    heap.offer(new Head(i, decodeRun(line)));
                }
            }
            try (BufferedWriter writer = Files.newBufferedWriter(
                    destination, StandardCharsets.UTF_8)) {
                while (!heap.isEmpty()) {
                    Head head = heap.poll();
                    writer.write(encode(head.row()));
                    writer.newLine();
                    String nextLine = boundedLine(
                        readers.get(head.readerIndex()), 128);
                    if (nextLine != null) {
                        heap.offer(new Head(
                            head.readerIndex(), decodeRun(nextLine)
                        ));
                    }
                }
            }
        } finally {
            // Từng reader được mở trong vòng lặp nên đóng trong finally.
            for (BufferedReader reader : readers) {
                reader.close();
            }
        }
    }

    static void externalSort(
            Path input, Path output, int maxRows, int fanIn)
            throws IOException {
        if (maxRows < 1 || fanIn < 2) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        if (Files.exists(output)) {
            throw new IOException("OUTPUT_ALREADY_EXISTS");
        }
        Path tempDir = Files.createTempDirectory(
            output.toAbsolutePath().getParent(), "spill-"
        );
        try {
            List<Path> runs = new ArrayList<>();
            List<Row> buffer = new ArrayList<>(maxRows);
            try (BufferedReader reader = Files.newBufferedReader(
                    input, StandardCharsets.UTF_8)) {
                long ordinal = 0;
                String line;
                while ((line = boundedLine(reader, 128)) != null) {
                    buffer.add(sourceRow(line, ordinal));
                    ordinal = Math.incrementExact(ordinal);
                    if (buffer.size() == maxRows) {
                        runs.add(flushRun(tempDir, buffer));
                        buffer.clear();
                    }
                }
                if (!buffer.isEmpty()) {
                    runs.add(flushRun(tempDir, buffer));
                }
            }

            // Không mở quá fanIn run ở bất kỳ lượt merge nào.
            while (runs.size() > 1) {
                List<Path> next = new ArrayList<>();
                for (int i = 0; i < runs.size(); i += fanIn) {
                    List<Path> group = runs.subList(
                        i, Math.min(i + fanIn, runs.size()));
                    if (group.size() == 1) {
                        next.add(group.get(0));
                        continue;
                    }
                    Path merged = Files.createTempFile(
                        tempDir, "merged-", ".txt");
                    mergeRuns(group, merged);
                    next.add(merged);
                    for (Path oldRun : group) {
                        Files.delete(oldRun);
                    }
                }
                runs = next;
            }

            Path finalRun = runs.isEmpty()
                ? Files.createTempFile(tempDir, "empty-", ".txt")
                : runs.get(0);
            Files.move(finalRun, output); // Output mới, chưa tồn tại.
        } finally {
            // Chỉ dọn thư mục spill riêng do lần gọi này tạo.
            try (DirectoryStream<Path> entries =
                    Files.newDirectoryStream(tempDir)) {
                for (Path entry : entries) {
                    Files.deleteIfExists(entry);
                }
            }
            Files.deleteIfExists(tempDir);
        }
    }

    public static void main(String[] args) throws IOException {
        Path demoDir = Files.createTempDirectory("spill-demo-");
        Path input = demoDir.resolve("input.txt");
        Path output = demoDir.resolve("sorted.txt");
        try {
            // Chỉ main dùng List nhỏ để tạo dữ liệu minh họa.
            Files.write(input, List.of(
                "p-01|c-02|11.00",
                "p-02|c-01|20.00",
                "p-03|c-02|15.00",
                "p-04|c-03|7.00",
                "p-05|c-01|9.00",
                "p-06|c-02|2.00",
                "p-07|c-01|5.00"
            ), StandardCharsets.UTF_8);

            externalSort(input, output, 3, 2);
            try (BufferedReader reader = Files.newBufferedReader(
                    output, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(input);
            Files.deleteIfExists(demoDir);
        }
    }
}
```

Đầu ra dự kiến (cột đầu là ordinal từ 0):

```text
1|p-02|c-01|20.00
4|p-05|c-01|9.00
6|p-07|c-01|5.00
0|p-01|c-02|11.00
2|p-03|c-02|15.00
5|p-06|c-02|2.00
3|p-04|c-03|7.00
```

### Giới hạn và ý nghĩa đúng của ví dụ

- `boundedLine` giới hạn độ dài dòng trước khi tạo một chuỗi khổng lồ; `maxRows` giới hạn số đối tượng `Row` trong chunk. Trong ứng dụng thật, vẫn cần **ngân sách byte** tính cả kích thước object, string, buffer, heap merge và overhead JVM, không chỉ đếm bản ghi.
- `ordinal` là một tie-break chung cho toàn nguồn. Nhờ đó hai bản ghi có cùng `customerId` giữ đúng encounter order sau nhiều lượt merge.
- Mỗi lượt mở tối đa `fanIn` file đầu vào và một file đầu ra. `PriorityQueue` chỉ giữ tối đa một `Head` trên mỗi run đang mở, không giữ toàn bộ nội dung run.
- Các file run trung gian có định dạng riêng `ordinal|paymentId|customerId|amount`, nên decoder không được đọc chúng như định dạng ba cột của nguồn.
- Kết quả đầu ra chỉ được di chuyển về đường dẫn đích **sau khi** merge xong. `Files.move` trong demo không cam kết publish nguyên tử trên mọi filesystem; hệ thống cần atomic move/commit protocol hoặc đường dẫn output theo version khi yêu cầu tính nhất quán.
- Nếu gặp `LINE_TOO_LONG`, bản ghi sai định dạng hoặc lỗi đĩa, ví dụ **dừng job** và dọn file tạm. Hệ thực có thể quarantine theo dòng và ghi mã lỗi, nhưng phải bảo toàn phép đối soát; không được tự bỏ dòng lỗi rồi báo thành công.
- Danh sách đường dẫn run (`List<Path>`) vẫn tăng theo số run, dù không giữ các **bản ghi** trong RAM. Ở quy mô cực lớn có thể cần manifest trên đĩa hoặc chiến lược tạo/merge run theo tầng để giới hạn metadata.
- Đây là ví dụ đơn luồng để thấy rõ tính đúng, không phải mã thư viện production có đủ recovery journal, checksum, quota đĩa, mã hóa và xử lý mọi lỗi đóng tài nguyên.

## 8. Bất biến giúp chứng minh external sort đúng

External sort có thể làm thay đổi **vị trí lưu trữ** bản ghi, nhưng không được đổi nội dung hoặc số lần xuất hiện.

| Bất biến | Cách kiểm tra |
|---|---|
| **Không mất bản ghi** | `recordsRead == recordsWritten` nếu mọi bản ghi hợp lệ |
| **Không nhân bản** | Mỗi ordinal xuất đúng một lần trong output |
| **Thứ tự đúng** | Mọi cặp output liền kề thỏa `ORDER.compare(a,b) <= 0` |
| **Tie-break ổn định** | Với cùng customerId, ordinal tăng dần |
| **Giá trị không bị đổi** | ID, amount và các trường nguồn được serialize/parse nhất quán |
| **Không phụ thuộc chunk** | Đổi `maxRows` và `fanIn` vẫn cho cùng canonical output |
| **Không mất dữ liệu khi lỗi** | Output mới chỉ được công bố sau khi thành công, còn file tạm được thu hồi |

Trên tập test nhỏ, dùng `List.sort(ORDER)` làm **oracle** rồi so toàn bộ hàng và thứ tự với file external sort. Cũng cần thử tập có nhiều khóa bằng nhau, dữ liệu rỗng, chunk cuối chưa đủ B phần tử, một run duy nhất và nhiều lượt merge.

**Không chỉ so checksum của tổng số tiền**: mất một payment `+10` nhưng nhân đôi payment khác `+10` có thể giữ tổng chung không đổi. Phải so số hàng, ID/ordinal, các nhóm và giá trị từng bản ghi.

## 9. Spill cho groupBy và aggregate: phân vùng theo khóa

Hash aggregation thông thường giữ một `Map<Key, Stats>` trong RAM. Nếu số khóa duy nhất `U` rất lớn, trạng thái tăng khoảng `O(U)`, dù mỗi bản ghi được đọc theo dòng.

Một phương án spill là **partitioned aggregation**:

1. Chọn số phân vùng P và hàm hash ổn định trên **khóa đã chuẩn hóa**.
2. Duyệt nguồn, đưa mỗi bản ghi vào file tạm có partition `hash(key) mod P` (hoặc cập nhật partial rồi flush theo ngưỡng).
3. Xử lý từng partition riêng trong RAM: mọi bản ghi của **một khóa** phải được đưa về cùng partition.
4. Tổng hợp `(sum,count)` từng partition, xuất các nhóm đã hoàn chỉnh hoặc partial để merge cấp cao hơn.
5. Đối soát toàn bộ bản ghi và xóa spill file khi kết quả đã được commit.

```mermaid
flowchart LR
    S[(Nguồn)] --> H["Hash partition theo customerId"]
    H --> P0[(Spill partition 0)]
    H --> P1[(Spill partition 1)]
    H --> P2[(Spill partition 2)]
    P0 --> A0["groupBy + sum"]
    P1 --> A1["groupBy + sum"]
    P2 --> A2["groupBy + sum"]
    A0 --> O[(Kết quả theo khóa)]
    A1 --> O
    A2 --> O
```

Giả sử `customerId=c-01` xuất hiện 10 triệu lần. Nếu hash partition theo chính `customerId`, cả 10 triệu bản ghi đi vào **cùng một partition**; phương pháp này bảo đảm cùng khóa được gộp đúng, nhưng **không tự giải quyết skew**. Có thể áp dụng partial aggregation trước khi spill, hoặc chia đóng góp theo shard phụ rồi merge nếu phép tổng có tính kết hợp.

### Khi một partition vẫn không vừa RAM

Không được âm thầm nạp cả partition đó lên heap. Các lựa chọn:

- **Recursive partitioning:** chia nhỏ partition bằng hash khác hoặc thêm cấp; phải bảo đảm cùng khóa cuối cùng được gộp đúng.
- **Sort-based aggregation:** sắp bản ghi theo khóa qua external sort, rồi quét một lần để cộng các hàng có cùng khóa.
- **Disk-backed state:** dùng cấu trúc/key-value store có kiểm soát bộ nhớ và cơ chế lưu ra đĩa.
- **Combiner:** giảm nhiều bản ghi cùng khóa thành partial `(sum,count)` từ sớm nếu toán tử cho phép.

Với `AVG`, mỗi partial phải giữ `sum` và `count`, không chỉ giữ `avg` đã làm tròn. Với `COUNT(DISTINCT id)`, không thể cộng số lượng distinct của từng partition nếu ID có thể xuất hiện ở nhiều partition; cần phân vùng theo ID, hợp tập hoặc trạng thái có đủ thông tin.

## 10. Sort-based aggregation: vì sao một run đã sắp giúp giảm state?

Nếu file lớn đã được external sort theo `customerId`, mọi bản ghi cùng khách nằm **liền nhau**. Khi đó một phép tổng hợp tuần tự chỉ cần giữ trạng thái của **nhóm hiện tại**:

```text
currentCustomer = null
sum = 0; count = 0

for each row in sortedFile:
    if row.customerId != currentCustomer:
        emit(previousGroup) nếu tồn tại
        currentCustomer = row.customerId
        sum = 0; count = 0
    sum += row.amount
    count += 1

emit(lastGroup) nếu tồn tại
```

Với `SUM/COUNT`, state tính toán chỉ cần một khóa, một tổng và một bộ đếm, cộng với buffer đọc/ghi. Tuy nhiên, **chi phí sắp xếp ra đĩa vẫn tồn tại**, và một phép aggregate như `COUNT(DISTINCT otherField)` có thể cần nhiều trạng thái hơn tùy thứ tự sort và yêu cầu kết quả.

Đừng nhầm **sort theo customerId** với **sort theo amount**. Chỉ khi tất cả bản ghi cùng khóa nhóm ở gần nhau, phép quét mới có thể finalize nhóm và giải phóng state khi chuyển sang khóa mới.

Nếu yêu cầu **doanh thu theo ngày và khách**, comparator phải chứa **ngày đã chuẩn hóa** cùng `customerId`; sau khi sort, phép quét group theo cặp khóa này. Không sort theo chuỗi ngày locale dễ làm thứ tự sai.

## 11. Spill khi join: phân vùng hoặc sort-merge

Đối với `orders JOIN customers` trên `customerId`, hash join có thể dựng một `HashMap` từ phía nhỏ hơn. Nếu phía build quá lớn:

- **Partitioned hash join (grace hash join):** phân vùng **cả hai phía** theo cùng hash của khóa, rồi join từng cặp partition tương ứng. Nếu một cặp vẫn quá lớn, phân vùng thêm hoặc dùng thuật toán khác.
- **Sort-merge join:** external sort cả hai phía theo cùng khóa, sau đó duyệt hai dòng đã sắp để tìm khóa trùng.
- **Batch/index lookup:** khi phía tham chiếu có index hoặc API hỗ trợ batch, giảm số request và buffer thay vì luôn dựng hash join trong heap.

```mermaid
flowchart LR
    O[(Orders)] --> HO["Partition theo customerId"]
    C[(Customers)] --> HC["Partition theo customerId"]
    HO --> O0[(Orders P0)]
    HC --> C0[(Customers P0)]
    O0 --> J["Join P0 trong RAM hoặc spill tiếp"]
    C0 --> J
    J --> R[(Kết quả join)]
```

**Cardinality của join rất quan trọng:** nếu một khách hàng có 1.000 đơn và nguồn tham chiếu có 10 hồ sơ cùng khóa, inner join có thể sinh 10.000 hàng. Spill giải quyết kích thước dữ liệu trung gian, **không sửa lỗi join một-nhiều ngoài ý muốn**. Đầu ra join có thể lớn hơn nhiều lần đầu vào; cần quy tắc matching và giới hạn tài nguyên ở bước sau.

**Sort-merge join cũng có thể cần buffer lớn** khi hai phía cùng chứa nhiều bản ghi của một khóa (*duplicate-key group*). Nếu không thể giữ nhóm này trong RAM, cần spill chính nhóm đang join hoặc chọn kỹ thuật khác. Không khẳng định “đã external sort thì join luôn dùng O(1) RAM”.

Đối với `LEFT JOIN`, thứ tự và cách phát hàng không khớp phải giữ đúng ngữ nghĩa `NULL`; không được dùng phép lọc quá sớm khiến những hàng trái không khớp biến mất.

## 12. Top K và khử trùng lặp có cần spill?

### Top K

Nếu chỉ cần **K phần tử lớn nhất** và K rất nhỏ so với N, có thể giữ một min-heap `PriorityQueue` kích thước K:

```java
// Ý tưởng: heap luôn giữ tối đa K ứng viên tốt nhất.
// peek() là ứng viên kém nhất trong top K hiện tại.
if (heap.size() < k) {
    heap.offer(item);
} else if (betterThan(item, heap.peek())) {
    heap.poll();
    heap.offer(item);
}
```

Đây là pseudocode Java với `heap`, `k` và `betterThan` do ứng dụng định nghĩa. Nếu yêu cầu đúng K hàng, memory theo K thường nhỏ hơn nhiều external sort. Nhưng nếu cần **toàn bộ thứ tự**, **top K cho hàng triệu nhóm** hoặc **top K của sliding window khi ứng viên hết hạn**, state có thể lại rất lớn và cần giải pháp lưu trữ bổ sung.

### Dedup exact

Để loại trùng chính xác theo `eventId`, một `HashSet` giữ mọi ID đã thấy có thể vượt RAM. Có thể dùng:

- Hash partition theo ID rồi dedup từng partition.
- External sort theo `eventId`, giữ một đại diện mỗi nhóm trùng khi quét.
- Disk-backed key-value state có TTL/checkpoint.

Nếu nghiệp vụ đòi **giữ bản ghi đầu tiên theo encounter order**, file tạm phải mang `ordinal` hoặc sequence đủ để chọn đúng đại diện. Sort theo ID rồi output trực tiếp không tự giữ được thứ tự **các ID lần đầu xuất hiện**; cần sắp lại đại diện theo ordinal hoặc thiết kế state đảm bảo thứ tự.

## 13. Bộ nhớ tạm, quota đĩa và chiến lược I/O

Chọn thuật toán spill chưa đủ; cần một **ngân sách tài nguyên** có thể thực thi:

| Tài nguyên | Cần giới hạn/đo | Vì sao |
|---|---|---|
| Chunk RAM | Byte ước tính và max records | Tránh OOM trước lúc flush |
| Reader/writer buffers | Kích thước buffer cho mỗi file | F reader đồng thời có thể nhân tổng buffer |
| File descriptors | `fanIn` + output + file khác | OS có giới hạn file mở |
| Dung lượng đĩa tạm | Peak spill bytes, cả dữ liệu cũ và run mới khi merge | Có thể cần nhiều hơn kích thước một bản sao input |
| Throughput/IOPS | Disk write/read bytes/s, thời gian đợi | Spill có thể làm job rất chậm |
| Số task đồng thời | Tổng quota của nhiều job trên một node | Nhiều task spill cùng lúc có thể làm đầy ổ |
| Queue và retry | Pending chunks, số request ghi đang chờ | Nếu producer nhanh hơn disk, queue RAM lại tăng |
| Vòng đời tệp | Đường dẫn, version, TTL, cleanup | Tránh file mồ côi sau crash |

### Dự trù dung lượng đĩa

Trong một lượt merge, có thể cùng tồn tại **run đầu vào** và **run kết quả** cho đến khi merge thành công. Do đó peak dung lượng đĩa không chỉ bằng `size(input)`; nó phụ thuộc số lượt, thời điểm xóa run cũ, format trung gian, mức nén và bản output.

Ví dụ, nếu các run đầu vào tổng cộng 100 GB và đang tạo file merge gần 100 GB mà chưa xóa được run cũ, peak có thể xấp xỉ **200 GB chỉ cho các run của lượt đó**, chưa tính nguồn, output cuối và overhead. Đây là **mô hình dự trù**, không phải hạn mức cố định mọi engine.

Chọn thư mục tạm trên filesystem có quota và giám sát. Đĩa nhanh giúp giảm latency nhưng không biến disk I/O thành miễn phí; nhiều lượt merge có thể đọc/ghi cùng bản ghi nhiều lần.

### Compression và binary format

Định dạng text UTF-8 dễ kiểm tra nhưng có overhead parse và có thể lặp nhiều tên trường. File tạm dạng binary hoặc nén có thể giảm byte ghi nhưng tăng CPU; phải thiết kế schema/version, checksum và khả năng đọc khi retry. Không thay đổi cách serialize giữa các lượt mà không kiểm tra round-trip.

**Không dùng `ObjectOutputStream`/Java serialization tùy tiện** làm định dạng dữ liệu tạm lâu dài hoặc nhận file không đáng tin: định dạng có ràng buộc phiên bản/lớp và rủi ro xử lý dữ liệu không tin cậy. Với engine sản xuất, dùng codec nội bộ hoặc định dạng đã được kiểm soát.

## 14. Lỗi đĩa đầy, crash và dọn dẹp file tạm

Các tình huống thực tế:

| Lỗi | Hệ quả | Phản ứng phù hợp |
|---|---|---|
| `No space left on device` | Không ghi hết run hoặc output | Fail job an toàn, giữ bản output đã commit, giải phóng tệp không còn dùng |
| File tạm bị cắt | Merge đọc thiếu bản ghi | Kiểm tra length/checksum/count, không xuất báo cáo thành công |
| Permission denied | Không thể tạo/run/đọc file | Báo lỗi cấu hình, không “fallback” vào bộ nhớ không giới hạn |
| Tiến trình chết giữa merge | Run đầu vào và run kết quả chưa hoàn chỉnh | Xóa tệp tạm mồ côi hoặc khôi phục theo manifest/commit protocol |
| Reader/writer không được đóng | Hết file descriptor, file còn lock | `try-with-resources`, `finally`, metric file mở |
| Một task retry tạo run trùng | Hai bản sao dữ liệu bị merge | Định danh task attempt, chỉ dùng run đã commit một lần |
| Disk chậm hoặc nhiều job cùng spill | Backlog tăng, timeout | Giới hạn concurrency, backpressure, I/O quota |

**Một file tạm “đã ghi xong” chưa đồng nghĩa “đã commit an toàn”** khi tính tới crash hoặc mất điện. Tùy độ bền cần thiết, có thể phải flush, fsync, ghi manifest theo trạng thái, dùng rename nguyên tử trong cùng filesystem và xác định recovery protocol. Ví dụ Java phía trên chỉ minh họa ghi/đọc trong một lần chạy thành công.

### Quy tắc đặt tên và xóa file

- Tạo thư mục spill riêng cho `jobId/taskId/attemptId`, hạn chế quyền truy cập.
- Không xóa một thư mục tạm chung đang được task khác sử dụng.
- Chỉ xóa run cũ sau khi run mới đã được ghi và được xác thực theo chính sách.
- Với crash không đi qua `finally`, cần cleanup theo manifest/TTL và chỉ dọn những attempt đã chắc chắn không còn sở hữu file.
- Nếu job cần resume từ checkpoint, đừng xóa file đã được checkpoint còn phụ thuộc; ngược lại, nếu spill chỉ là scratch có thể tính lại, xóa và dựng lại thường đơn giản hơn.

## 15. Bảo mật và quyền riêng tư của dữ liệu spill

Nội dung tạm có thể gồm `customerId`, số tiền, bản ghi tham chiếu hoặc thông tin nhạy cảm. Việc đưa dữ liệu ra ổ đĩa có thể mở rộng phạm vi lưu giữ so với khi chỉ có dữ liệu trên RAM.

Các yêu cầu nên cân nhắc:

1. Dùng thư mục có quyền truy cập giới hạn cho đúng tài khoản chạy job.
2. Áp dụng mã hóa ổ đĩa hoặc mã hóa file theo chính sách tổ chức nếu dữ liệu yêu cầu.
3. Không ghi khóa bí mật, token API hoặc payload không cần thiết vào run file.
4. Đặt thời hạn lưu và cơ chế dọn file khi thành công, thất bại và sau crash.
5. Không đưa nội dung đầy đủ của bản ghi có dữ liệu cá nhân vào log lỗi nếu không cần thiết.
6. Khi file spill nằm trên volume dùng chung hoặc object storage, xác định rõ kiểm soát truy cập, region, backup và retention.

Đừng dùng một file spill còn sót như nguồn dữ liệu đáng tin nếu không có schema/version/checksum và quyền sử dụng phù hợp.

## 16. Batch, streaming và xử lý phân tán: spill vận hành khác nhau

| Môi trường | Dạng dữ liệu tạm | Điều cần quản lý |
|---|---|---|
| **Batch hữu hạn** | Run sort, hash partition, join buffer, shuffle intermediate | Dung lượng đĩa đỉnh, nhiều lượt merge, checkpoint và dọn file |
| **Streaming** | Keyed/window state, hàng đợi, lưu bền vững hoặc disk-backed state | Backpressure, watermark, TTL, latency, kích thước state và phục hồi |
| **Phân tán** | File spill từng executor/task, shuffle spill, partial results | Skew, nhiều job dùng chung disk, task retry, locality và quota toàn cụm |

### Streaming không thể chỉ “sort hết rồi merge”

Một luồng không kết thúc không có thời điểm “đọc hết” để xuất toàn bộ kết quả. Các phép sắp xếp trong streaming cần **phạm vi hữu hạn** như cửa sổ, một ngưỡng watermark, hoặc thứ tự trên một lô có giới hạn.

Nếu state theo `(customerId, windowId)` quá lớn, có thể dùng state store có khả năng lưu trên đĩa và TTL theo chính sách. Nhưng spill state không tự giải quyết lỗi đóng cửa sổ quá sớm, sự kiện đến muộn hoặc số lượng khóa tăng vô hạn.

### Backpressure trước khi hết bộ nhớ

Giả sử nguồn nạp 100.000 bản ghi/giây, còn bước ghi spill chỉ đáp ứng 60.000 bản ghi/giây. Nếu giữ phần chênh 40.000 bản ghi/giây trong queue không giới hạn, bộ nhớ sẽ tăng dần cho tới khi hết. Cần giới hạn queue và làm chậm/tạm dừng upstream, chia tải hoặc nâng năng lực I/O; **không** dùng spill như lý do cho phép mọi queue vô hạn.

### Skew và retry trong cụm

Một task nhận khóa nóng có thể spill nhiều hơn các task khác, kéo dài toàn job dù số task lớn. Theo dõi `spillBytes` theo task/partition và số lần merge. Khi task lỗi và chạy lại, chỉ nhận một tập kết quả/partial **đã commit**, không ghép cả kết quả attempt cũ và mới. Với aggregate `SUM`, làm vậy sẽ double-count ngay cả khi mỗi file run tự nó đúng.

## 17. Kiểm chứng tính đúng và phép đo hiệu năng

### Bộ bất biến tối thiểu

1. `recordsInput = recordsRejected + recordsAccepted` theo phạm vi parse/validation.
2. Với external sort trên bản ghi hợp lệ, `recordsAccepted = recordsOutput`; không mất, nhân đôi hay tự tạo bản ghi.
3. Output được sắp theo **cùng comparator** của kế hoạch trong RAM, gồm cả tie-break.
4. Cùng input và cùng hợp đồng, chạy với `maxRows = 2, 3, 10...` và `fanIn = 2, 3...` phải tạo cùng canonical output.
5. Một nhóm aggregate được external sort hoặc spill-hash phải có `sum/count` bằng một phép tổng hợp trực tiếp trên dữ liệu test nhỏ.
6. Lỗi disk/full/codec/chunk giữa chừng không được tạo một báo cáo kết quả **được coi là hoàn chỉnh**.
7. Sau khi commit thành công, file spill không còn được dùng phải được dọn; sau crash phải có chính sách xử lý file mồ côi.

### Ma trận kiểm thử

| Ca thử | Kỳ vọng |
|---|---|
| File input rỗng | Tạo output rỗng, không có run sai hoặc exception bất ngờ |
| Số hàng nhỏ hơn chunk | Một run duy nhất, đúng thứ tự |
| Số hàng đúng bội của chunk | Không tạo run rỗng thừa |
| Chunk cuối có 1 hàng | Hàng đó vẫn xuất đúng một lần |
| Nhiều khóa bằng nhau nằm ở nhiều run | `ordinal` bảo toàn thứ tự nguồn |
| Nhiều run hơn `fanIn` | Thực hiện nhiều lượt merge, không mở quá hạn file |
| Một dòng quá dài hoặc amount lỗi | Bị từ chối theo hợp đồng; không xuất kết quả được công bố |
| Chỉ còn rất ít dung lượng disk | Fail có kiểm soát, bản output trước đó không bị ghi đè |
| File run bị cắt/trộn thứ tự | Phát hiện qua parser/count/checksum/verify |
| Task retry sau khi đã ghi partial | Không nhân đôi kết quả aggregate |
| Hash partition có khóa cực nóng | Không OOM, chuyển sang phương án xử lý skew |
| Join có nhiều bản ghi trùng khóa hai phía | Đối soát cardinality; spill không làm mất hàng |
| Spill có dữ liệu nhạy cảm | Permission/retention/encryption được áp dụng |

### Metric cần thu thập

| Metric | Điều nó cho biết |
|---|---|
| `inputRows`, `outputRows`, `rejectedRows` | Tính đầy đủ và chất lượng dữ liệu |
| `spillBytesWritten`, `spillBytesRead` | Khối lượng I/O ngoài RAM |
| `spillFileCount`, `mergePassCount` | Số run/lượt merge và pressure lên file descriptor |
| `peakChunkBytes`, `heapUsed`, `gcPause` | Ngân sách RAM có được giữ không |
| `spillLatency`, `diskThroughput`, `diskFreeBytes` | Disk có thành nút thắt không |
| `openFileCount`, `taskConcurrency` | Rủi ro vượt giới hạn OS/toàn node |
| `queueDepth`, `upstreamLag`, `backpressureTime` | Nguồn có vượt khả năng xử lý không |
| `retries`, `orphanFiles`, `cleanupFailures` | Khả năng phục hồi và vòng đời file |
| `resultChecksum`/`groupMismatchCount` | So kết quả với mốc đúng |

Đo cả **thời gian từ đầu đến output cuối** chứ không chỉ memory. Một thuật toán không còn OOM nhưng mất 24 giờ để ghi/đọc đĩa có thể không đáp ứng SLA. Với source nhỏ, cách làm trong RAM thường đơn giản và nhanh hơn; spill là công cụ đổi **chi phí bộ nhớ** lấy **I/O/độ phức tạp vận hành** khi cần.

## 18. Quy trình thiết kế spill an toàn

1. **Chốt kết quả cần tính:** toàn bộ thứ tự, top K, groupBy, exact distinct hay join; xác định comparator, khóa và quy tắc lỗi.
2. **Đo hiện trạng:** heap, GC, số khóa, kích thước trung gian, skew, disk I/O và độ dài bản ghi.
3. **Chọn thuật toán phù hợp:** external merge sort, partitioned aggregation/join, top K heap hoặc disk-backed state; không spill theo thói quen.
4. **Đặt ngân sách:** RAM byte/row, buffer merge, `fanIn`, max file mở, quota disk tạm và số task đồng thời.
5. **Định nghĩa định dạng trung gian:** schema/version, encoding, thứ tự/ordinal, kiểm tra CRC/checksum/count và quyền truy cập.
6. **Thiết kế phát hiện lỗi:** disk full, file bị cắt, codec sai, crash, retry và cleanup; không xuất output chưa hoàn chỉnh như thành công.
7. **Bảo toàn ngữ nghĩa:** input hợp lệ, không mất/nhân bản hàng, order/tie-break, group keys, sum/count và cardinality join.
8. **Triển khai publish/khôi phục:** output theo version, manifest/checkpoint, atomic commit khi được hỗ trợ, TTL của file tạm.
9. **Kiểm chứng:** so với oracle trong RAM trên tập nhỏ; đổi chunk/fan-in, chèn lỗi và quan sát metric.
10. **Đo để tối ưu:** mức sử dụng RAM ổn định, bytes spill, số lượt merge, throughput và latency; điều chỉnh fan-in/chunk theo điều kiện thực tế.

Một thiết kế hoàn chỉnh phải trả lời được **“dữ liệu nào được spill, lúc nào spill, một lúc giữ tối đa bao nhiêu, làm sao merge mà vẫn đúng, và sau lỗi có còn phát được kết quả đã commit hay không?”**

## 19. Bài tập vận dụng

**Bài 1 — Mô phỏng external sort.** Với 11 bản ghi có `customerId` lặp lại, chunk tối đa 4 hàng và `fanIn = 2`, hãy liệt kê số run ban đầu, các lượt merge và số file được mở mỗi lần. Giải thích tie-break cần lưu khi yêu cầu giữ thứ tự nguồn trong cùng khách hàng.

**Bài 2 — Kiểm chứng Java 17.** Mở rộng `SpillMergeSortExample` để chạy với cùng nguồn theo các cặp cấu hình `(maxRows, fanIn) = (2,2), (3,2), (4,3)`. So toàn bộ output với `List.sort(ORDER)` trên tập test nhỏ và xác nhận từng ordinal xuất đúng một lần. Thêm input rỗng và input dài quá giới hạn.

**Bài 3 — Spill cho groupBy.** Một nguồn 20 triệu giao dịch có 4 triệu customerId khác nhau, trong khi map aggregate chỉ đủ chỗ cho khoảng 200.000 khóa. Thiết kế hash partition và cơ chế xử lý khi một partition vẫn quá lớn. Nêu vì sao chỉ tăng chunk đọc không giải quyết bộ nhớ của `groupBy`.

**Bài 4 — Hash join và sort-merge join.** Bảng `orders` 100 GB và `customers` 30 GB; bộ nhớ worker nhỏ hơn kích thước phía build. So sánh cách partitioned hash join với external sort-merge join, chú ý fan-out khi khách hàng có nhiều phiên bản profile, dung lượng tạm và cách đối soát số hàng.

**Bài 5 — Lỗi disk full và retry.** Trong lượt merge thứ hai, disk hết dung lượng trước khi ghi xong run mới. Mô tả những file nào được giữ, file nào phải xóa và lúc nào được phép công bố output. Làm sao để retry không ghép cả run cũ lẫn run mới của một task?

**Bài 6 — Streaming/backpressure.** Nguồn 100.000 event/giây, sink spill ghi được 60.000 event/giây. Tính tốc độ queue tăng nếu không giới hạn, thiết kế bounded queue và backpressure. Nếu pipeline dùng keyed state với TTL, vì sao xóa state theo TTL có thể thay đổi kết quả dedup?

**Bài 7 — Bảo mật.** Thiết kế thư mục spill cho pipeline chứa customerId và dữ liệu thanh toán: quyền truy cập, mã hóa, dung lượng tối đa, cleanup khi thành công/crash và metric cảnh báo file mồ côi. Giải thích vì sao không dùng file spill làm bản dữ liệu nguồn lâu dài.

### Ghi nhớ

**Spill là cách xử lý dữ liệu trung gian vượt ngân sách RAM bằng bộ nhớ ngoài, không phải lời giải cho mọi tình huống quá tải.** External merge sort tạo run vừa bộ nhớ rồi merge nhiều lượt với giới hạn file mở; groupBy/join có thể partition hoặc dùng state trên đĩa; top K nhỏ đôi khi chỉ cần heap. Luôn đặt hạn mức RAM/đĩa, giữ đúng khóa và thứ tự, kiểm tra bản ghi qua mỗi lượt, bảo vệ file tạm và thiết kế publish/khôi phục để kết quả của pipeline vẫn chính xác, đối soát được.
