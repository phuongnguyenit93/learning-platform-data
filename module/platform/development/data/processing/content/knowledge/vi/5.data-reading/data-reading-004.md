# Giới hạn bộ nhớ khi đầu vào lớn hơn dung lượng khả dụng

> **Chương:** Đọc dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kích thước dữ liệu đầu vào**, **bộ nhớ heap**, **bộ nhớ ngoài heap** và **bộ nhớ thực tế của tiến trình**; giải thích tại sao đọc một tệp lớn không nhất thiết cần bộ nhớ tương đương kích thước tệp.
2. Nhận biết các thao tác Java khiến dữ liệu bị tích lũy trong bộ nhớ: `readAllLines`, `toList`, `sorted`, `distinct`, `groupingBy`, một số kiểu join và bộ đệm không giới hạn.
3. Thiết kế đọc tuần tự, xử lý theo khối, tổng hợp tăng dần và ghi kết quả ngay khi hoàn thành, với **giới hạn bộ nhớ có thể chứng minh**.
4. Xác định khi nào cần **sắp xếp ngoài bộ nhớ (external sort)**, **phân vùng/ghi tràn đĩa (partition/spill)** hoặc trạng thái bền vững thay vì chỉ tăng kích thước heap.
5. Giải thích cách **backpressure, cửa sổ thời gian, checkpoint, phân vùng** và **kiểm soát cardinality** tác động tới bộ nhớ khi xử lý luồng hoặc phân tán.
6. Kiểm chứng bằng dữ liệu vượt quá heap, số liệu GC/heap/RSS, số bản ghi, phép đối soát và các ca lỗi/khôi phục.

## 2. Bài toán: tệp lớn hơn RAM có đọc được không?

Giả sử hệ thống nhận dữ liệu giao dịch theo ngày. Tệp hoặc tập tệp đầu vào có dung lượng **80 GiB**, trong khi máy xử lý chỉ được cấp **4 GiB Java heap**. Nhiệm vụ là chuẩn hóa bản ghi, loại bản lỗi, nhóm theo tài khoản và phút phát sinh, sau đó ghi tổng tiền.

Điều này **vẫn có thể thực hiện được** nếu pipeline không phải giữ toàn bộ tập dữ liệu cùng lúc. Một tiến trình đọc từng đoạn nhỏ từ tệp, cập nhật trạng thái cần thiết, ghi phần kết quả đã hoàn tất rồi tiếp tục đọc.

Tuy vậy, không thể kết luận “đọc theo dòng sẽ luôn an toàn” vì các bước phía sau có thể giữ lại hàng triệu khóa, chờ toàn bộ dữ liệu để sort, nạp nguyên bảng join hoặc mở hàng nghìn luồng xử lý đồng thời.

### 2.1. Phân biệt dung lượng đầu vào và bộ nhớ đang giữ

| Đại lượng | Diễn giải | Lưu ý |
| --- | --- | --- |
| **Dung lượng tệp** | Số byte trên đĩa hoặc object storage | Tệp CSV nén có thể nhỏ hơn dữ liệu sau giải nén |
| **Kích thước dữ liệu sau giải mã** | Chuỗi, số, cấu trúc sau parse | JSON/text tạo nhiều đối tượng trung gian |
| **Heap** | Vùng quản lý đối tượng Java bởi GC, giới hạn qua `-Xmx` | `-Xmx4g` không có nghĩa toàn tiến trình chỉ dùng tối đa 4 GiB |
| **Ngoài heap (off-heap/native)** | Direct buffer, thread stack, metadata JVM, thư viện native | Vẫn góp vào bộ nhớ tiến trình |
| **RSS / bộ nhớ container** | Bộ nhớ thực tế mà tiến trình/container sử dụng theo môi trường | Có thể bị giới hạn thấp hơn tổng cấu hình mong muốn |
| **Trạng thái thuật toán** | Dữ liệu phải nhớ để giải bài toán | Map của tất cả khóa duy nhất có thể tăng mãi |
| **Bộ đệm thực thi** | Các hàng đang đọc, batch, queue, buffer ghi và phân vùng | Phải có dung lượng tối đa hoặc cơ chế điều tiết |

Một tệp 80 GiB được đọc bằng buffer cỡ vài chục KiB có thể đi qua pipeline dùng rất ít heap **nếu** phép tính chỉ cần trạng thái cố định. Ngược lại, một tệp chỉ vài trăm MiB vẫn có thể gây `OutOfMemoryError` nếu được chuyển thành rất nhiều Java object rồi giữ trong map hoặc các collector.

**Lý do:** kích thước đối tượng Java thường khác kích thước biểu diễn trên đĩa. Một số, timestamp, khóa chuỗi, object header, tham chiếu, bucket của `HashMap`, mảng và dữ liệu trung gian đều chiếm chỗ. Không lấy “kích thước file CSV” làm phép đo trực tiếp cho dung lượng heap cần cấp.

### 2.2. Nguyên lý “bộ nhớ phụ thuộc trạng thái giữ lại”

Gọi:

- \(N\): số bản ghi đầu vào.
- \(B\): số bản ghi tối đa được giữ trong một batch.
- \(K\): số khóa nhóm phân biệt đồng thời được giữ.
- \(W\): số cửa sổ thời gian hoặc phiên xử lý còn mở.
- \(Q\): số bản ghi đang đợi trong hàng đợi.
- \(C\): số worker thực thi đồng thời.

Một ước lượng khái niệm:

\[
M_{\text{heap}} \approx M_{\text{cố định}}+
M_{\text{batch}}(B,C)+M_{\text{trạng thái}}(K,W)+M_{\text{queue}}(Q)+M_{\text{trung gian}}.
\]

Đây **không phải công thức dự báo byte chính xác**; kích thước từng đối tượng và hành vi GC còn tùy JVM, dữ liệu và thiết kế. Nó chỉ nhấn mạnh rằng tổng bộ nhớ thường phụ thuộc vào **số phần tử còn được giữ**, không chỉ số bản ghi đã đọc từ đầu.

Ví dụ:

- Tính **tổng số bản ghi**: có thể cập nhật một bộ đếm, trạng thái \(O(1)\).
- Tính **tổng tiền toàn bộ**: một biến tích lũy, \(O(1)\), nếu không cần giữ bản ghi để kiểm tra lại.
- Tính **tổng theo 10 tài khoản cố định**: \(O(K)\), với \(K\le 10\).
- Tính **tổng theo tất cả mã khách hàng** mà không có giới hạn số khách: \(O(K)\), \(K\) có thể tăng tới \(N\).
- **Loại trùng chính xác tất cả `eventId`** trong một lịch sử bất kỳ: cần nhớ thông tin nhận diện đã gặp hoặc dựa vào kho/trạng thái ngoài bộ nhớ; không tự đạt \(O(1)\) chỉ bằng `forEach`.

## 3. Những API dễ làm đầy heap

### 3.1. Đọc hết tệp trước khi xử lý

Ví dụ không phù hợp với đầu vào có thể lớn hơn heap:

~~~java
List<String> lines = Files.readAllLines(path);
long count = lines.stream().filter(line -> !line.isBlank()).count();
~~~

`Files.readAllLines` đưa toàn bộ các dòng vào một `List`; đến lúc `count()` chạy, bộ nhớ đã phải chứa toàn bộ đầu vào dưới dạng chuỗi.

Đối với dữ liệu lớn, ưu tiên đọc **tăng dần**:

~~~java
try (var reader = Files.newBufferedReader(path)) {
    String line;
    long count = 0;
    while ((line = reader.readLine()) != null) {
        if (!line.isBlank()) {
            count = Math.addExact(count, 1L);
        }
    }
    System.out.println(count);
}
~~~

Ví dụ này giữ một dòng ở mỗi lần lặp, nên trạng thái nghiệp vụ gần \(O(1)\). Tuy nhiên, `readLine()` **đọc cả một dòng vào String**. Nếu nguồn có một dòng dài bất thường hoặc bị lỗi, dòng đó vẫn có thể quá lớn. Đối với dữ liệu không tin cậy, cần giới hạn kích thước record hoặc dùng parser có khả năng chặn record vượt ngưỡng.

### 3.2. `Files.lines` không bảo đảm cả pipeline dùng ít bộ nhớ

~~~java
// Thường xử lý tăng dần, nếu downstream không tích lũy mọi bản ghi:
try (var lines = Files.lines(path)) {
    long count = lines.filter(s -> !s.isBlank()).count();
}

// Các thao tác sau có thể giữ rất nhiều dữ liệu:
try (var lines = Files.lines(path)) {
    List<String> all = lines.toList(); // giữ toàn bộ đầu vào
}
~~~

`Files.lines` cung cấp `Stream<String>` từ tệp và phải đóng bằng `try-with-resources`. Nó giúp **đọc lười (lazy)**, nhưng **tính lười của nguồn không quyết định bộ nhớ của toàn pipeline**.

| Thao tác Stream API | Thường cần giữ bao nhiêu? | Điều kiện cần chú ý |
| --- | --- | --- |
| `filter`, `map`, `peek` | Thường xử lý từng phần tử | Hàm được gọi không nên tự tích lũy hoặc tạo cache vô hạn |
| `forEach`, `count`, `reduce` với accumulator nhỏ | Có thể gần \(O(1)\) | Phụ thuộc kiểu accumulator và tác dụng phụ |
| `limit(n)` | Giới hạn số phần tử đầu ra | Không giới hạn bộ nhớ của mọi thao tác đứng trước nó |
| `sorted()` | Có thể cần giữ tập phần tử để sắp xếp | Muốn sort dữ liệu lớn cần external sort |
| `distinct()` | Thường giữ tập giá trị đã thấy | Số giá trị phân biệt có thể gần bằng số đầu vào |
| `collect(toList())`, `toList()` | Giữ toàn bộ phần tử đầu ra | Đầu ra quá lớn vẫn làm đầy heap |
| `collect(groupingBy(...))` | Giữ cấu trúc theo các khóa nhóm | Tổng số khóa/nhóm và giá trị nhóm có thể rất lớn |
| `Collectors.joining` | Tích lũy chuỗi kết quả | Chuỗi cuối có thể khổng lồ |
| `parallel()` | Nhiều tác vụ, buffer và bản sao trung gian | Không tự giảm bộ nhớ; cần kiểm soát số worker và state |

Bản chất cần kiểm tra là **có giữ lại phần tử/khóa/buffer nào cho đến cuối không**. Chẳng hạn `Files.lines(path).sorted().limit(10)` vẫn có thể cần xử lý và sắp xếp rất nhiều phần tử; đừng kỳ vọng `limit(10)` ở sau `sorted` bảo vệ heap.

### 3.3. `flatMap`, join và dữ liệu nở ra

Giả sử một đơn hàng có 100 dòng sản phẩm. `flatMap(order -> order.items().stream())` có thể tạo 100 dòng từ một đơn. Nếu join mỗi dòng với 20 bản ghi tham chiếu vì thiếu điều kiện khóa/phiên bản, đầu ra có thể thành 2.000 dòng.

Tốc độ dữ liệu **sau biến đổi** mới là con số liên quan tới giới hạn bộ đệm ở các bước tiếp theo. Vì vậy hãy đo tỷ lệ:

\[
\text{amplification}=\frac{\text{số bản ghi đầu ra của bước}}{\text{số bản ghi đầu vào của bước}}
\]

Một pipeline đọc tuần tự vẫn có thể tích lũy hàng triệu bản ghi ở một bước downstream nếu join/explode làm tăng số lượng quá nhanh.

## 4. Chọn thuật toán theo giới hạn bộ nhớ

Một cách phân loại hữu ích là **streaming algorithm** (thuật toán cập nhật kết quả trên từng bản ghi) so với **blocking algorithm** (thuật toán cần có toàn bộ hoặc phần lớn dữ liệu trước khi đưa ra kết quả).

| Nhiệm vụ | Cách làm có bộ nhớ giới hạn | Điều kiện / giới hạn |
| --- | --- | --- |
| Lọc, chuẩn hóa, đổi kiểu | Parse một record → validate → xuất record | Phải giới hạn kích thước record và số queue |
| Đếm/tính tổng toàn bộ | `long` hoặc accumulator có kiểm soát overflow | Không giữ mọi record |
| Trung bình | Giữ tổng và số lượng | Cần xử lý overflow, sai số hoặc kiểu số chính xác |
| Min/max | Giữ một vài giá trị | Nếu cần toàn bộ record đồng hạng, trạng thái có thể lớn |
| Tổng theo khóa trên dữ liệu **đã sắp xếp theo khóa** | Giữ nhóm hiện tại, ghi khi khóa đổi | Cần đảm bảo thứ tự và ngữ nghĩa dữ liệu |
| Tổng theo khóa **chưa sắp xếp** | Phân vùng/spill hoặc external sort | HashMap trong heap không tự có giới hạn |
| Exact distinct toàn bộ lịch sử | External sort, kho khóa có chỉ mục, hoặc trạng thái bền vững | Không thể chỉ lưu một counter mà vẫn biết mọi khóa đã gặp |
| Join bảng lớn với bảng nhỏ | Streaming probe + hash bảng nhỏ | Chỉ phù hợp nếu bảng nhỏ thực sự nằm trong budget |
| Join hai bảng lớn | Sort-merge join hoặc partitioned hash join | Cần đĩa và có thể cần nhiều lượt xử lý |
| Top-K | Heap ưu tiên kích thước K | Top-K exact cho một metric có thứ tự rõ; K cần được giới hạn |
| Median/quantile exact trên dữ liệu chưa sắp xếp | External sort/thuật toán ngoài bộ nhớ | Ước lượng streaming có sai số cần khai báo |
| Grouping theo cửa sổ thời gian | State cho cửa sổ còn mở, phát/evict theo chính sách | Window/key cardinality và late events quyết định kích thước |

**Thận trọng với kết quả “gần đúng”:** Bloom filter có thể giúp kiểm tra membership bằng bộ nhớ nhỏ hơn một tập khóa đầy đủ, nhưng thông thường tồn tại **false positive**; nếu dùng trực tiếp để bỏ giao dịch, có thể làm mất giao dịch hợp lệ. HyperLogLog ước lượng số khóa phân biệt nhưng không tạo danh sách khóa chính xác. Chỉ chọn approximation khi nghiệp vụ cho phép và có định lượng sai số.

## 5. Ví dụ Java 17: tổng hợp theo nhóm với bộ nhớ gần hằng số

### 5.1. Hợp đồng dữ liệu đầu vào

Ta cần tổng hợp tiền theo `accountId` và **phút xảy ra giao dịch (UTC)**. Tập tệp CSV có cấu trúc đơn giản:

~~~csv
accountId,occurredAt,amountVnd
A,2026-11-29T10:00:05Z,100000
A,2026-11-29T10:00:59Z,150000
A,2026-11-29T10:01:06Z,70000
B,2026-11-29T10:00:10Z,40000
~~~

Hợp đồng của ví dụ:

- Các dòng dữ liệu **đã sắp xếp tăng dần theo `(accountId, minuteStartUtc)`**; trong cùng nhóm, thứ tự giây có thể khác nhau.
- `accountId` không rỗng; `occurredAt` là timestamp ISO-8601 có offset và dùng `Instant`; `amountVnd` là số nguyên VND không âm. Tài liệu học minh họa khoản đã xác nhận và không có hoàn tiền.
- Mỗi dòng đại diện cho một đóng góp **đã loại trùng và đã chọn phiên bản hợp lệ từ upstream**. Chương trình không tự giải quyết trùng `eventId` hoặc dữ liệu bị sửa.
- Đây là CSV đơn giản, ba trường không chứa dấu phẩy trong dữ liệu, newline nằm ngoài trường; **không phải parser CSV đầy đủ**. Nếu nguồn hỗ trợ field đặt trong dấu ngoặc kép hoặc nhiều dòng, dùng thư viện CSV có parser streaming và giới hạn kích thước record.

### 5.2. Code đầy đủ

Chương trình đọc từng dòng bằng `BufferedReader` và chỉ giữ **khóa nhóm hiện tại + tổng nhóm hiện tại**. Khi khóa đổi, nó ghi nhóm cũ ra file ngay; nếu thấy thứ tự giảm, chương trình dừng để tránh cho ra kết quả sai.

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;

public class BoundedGroupBy {
    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Row(GroupKey key, long amountVnd) {}

    private static final Comparator<GroupKey> KEY_ORDER =
        Comparator.comparing(GroupKey::accountId)
                  .thenComparing(GroupKey::minuteStartUtc);

    static Row parse(String line, long lineNo) {
        String[] fields = line.split(",", -1);
        if (fields.length != 3 || fields[0].isBlank()
                || fields[1].isBlank() || fields[2].isBlank()) {
            throw new IllegalArgumentException(
                "Invalid row at line " + lineNo
            );
        }

        Instant occurredAt = Instant.parse(fields[1]);
        long amount = Long.parseLong(fields[2]);
        if (amount < 0) {
            throw new IllegalArgumentException(
                "Negative amount at line " + lineNo
            );
        }

        return new Row(
            new GroupKey(
                fields[0],
                occurredAt.truncatedTo(ChronoUnit.MINUTES)
            ),
            amount
        );
    }

    static void writeGroup(
        BufferedWriter writer, GroupKey key, long sum
    ) throws IOException {
        writer.write(key.accountId()
                     + "," + key.minuteStartUtc() + "," + sum);
        writer.newLine();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: BoundedGroupBy <input.csv> <output.csv>"
            );
        }

        // Tránh ghi đè chính tệp đầu vào khi mở writer.
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);
        if (input.toAbsolutePath().normalize()
                 .equals(output.toAbsolutePath().normalize())
                || (Files.exists(output) && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input and output must be different files"
            );
        }

        try (
            BufferedReader reader =
                Files.newBufferedReader(input, StandardCharsets.UTF_8);
            BufferedWriter writer =
                Files.newBufferedWriter(output, StandardCharsets.UTF_8)
        ) {
            String header = reader.readLine();
            if (!"accountId,occurredAt,amountVnd".equals(header)) {
                throw new IllegalArgumentException("Unexpected CSV header");
            }

            writer.write("accountId,minuteStartUtc,totalVnd");
            writer.newLine();

            GroupKey current = null;
            long sum = 0L;
            long lineNo = 1L;
            String line;

            while ((line = reader.readLine()) != null) {
                lineNo = Math.addExact(lineNo, 1L);
                Row row = parse(line, lineNo);

                if (current != null
                        && KEY_ORDER.compare(row.key(), current) < 0) {
                    throw new IllegalArgumentException(
                        "Input is not sorted at line " + lineNo
                    );
                }

                if (current != null && !current.equals(row.key())) {
                    writeGroup(writer, current, sum);
                    sum = 0L;
                }

                current = row.key();
                sum = Math.addExact(sum, row.amountVnd());
            }

            if (current != null) {
                writeGroup(writer, current, sum);
            }
        }
    }
}
~~~

Dữ liệu đầu ra:

~~~csv
accountId,minuteStartUtc,totalVnd
A,2026-11-29T10:00:00Z,250000
A,2026-11-29T10:01:00Z,70000
B,2026-11-29T10:00:00Z,40000
~~~

Với cách thực hiện này, chương trình chỉ giữ:

- Một buffer đọc và một buffer ghi; kích thước do thư viện và cấu hình quản lý.
- Chuỗi và mảng nhỏ của **dòng đang parse**.
- Một `GroupKey` và biến `sum` cho **nhóm hiện tại**.

Bộ nhớ nghiệp vụ gần \(O(1)\) theo số record đầu vào, **với điều kiện kích thước từng record được giới hạn**. Thời gian thực thi gần \(O(N)\), chưa tính chi phí tạo đầu vào đã sắp xếp. Đọc 100 triệu dòng không làm biến `current` tăng thành 100 triệu đối tượng.

**Quan trọng:** bộ đọc không tự sắp xếp được input. Nếu dữ liệu đang có thứ tự khác, dùng external sort hoặc phân vùng trước. Không được xóa kiểm tra thứ tự rồi xem kết quả là đúng; một nhóm xuất hiện lại sau khi đã ghi sẽ tạo nhiều dòng kết quả cho cùng khóa.

### 5.3. Điểm cần bổ sung khi dùng trong production

Ví dụ được thiết kế để thấy rõ thuật toán, nên cần các bảo vệ sau khi đưa vào pipeline thật:

1. **Giới hạn độ dài bản ghi:** `readLine()` có thể cấp phát một chuỗi rất lớn cho dòng bất thường. Dùng bounded record reader/parser có giới hạn byte hoặc ký tự.
2. **Ghi đầu ra nguyên tử:** code mẫu có thể để lại file đầu ra chưa hoàn chỉnh nếu lỗi parse xảy ra giữa chừng. Nên ghi ra file tạm trong cùng filesystem, đóng/kiểm tra, sau đó publish bằng thao tác rename/move phù hợp; xử lý trường hợp không hỗ trợ atomic move.
3. **Báo lỗi có ngữ cảnh:** tùy hợp đồng, record hỏng nên được cách ly kèm dòng, nguồn và lý do, thay vì dừng toàn bộ job. Nếu bỏ record hỏng, phải đếm và đối soát.
4. **Số tiền và overflow:** `Math.addExact` phát hiện tràn `long`; với nghiệp vụ khác có thể cần `BigDecimal`/`BigInteger` hoặc chia đơn vị theo hợp đồng. Không dùng `double` để cộng tiền mà không kiểm soát sai số.
5. **Nguồn đã dedup:** cộng cùng một `eventId` hai lần sẽ tính trùng. Thuật toán trên giải quyết **tổng theo khóa đã sắp xếp**, không giải quyết **tính duy nhất xuyên toàn lịch sử**.
6. **Tập tệp nhiều phân vùng:** cần đảm bảo mỗi khóa chỉ thuộc một luồng đã sắp xếp, hoặc có bước hợp nhất kết quả cục bộ theo khóa. Không thể nối tùy tiện các file đã sort riêng rồi mặc nhiên có thứ tự toàn cục.
7. **Bảo mật và tài nguyên:** hạn chế đường dẫn truy cập, quyền ghi, thời gian lưu bản tạm và dung lượng đĩa. Kích thước heap thấp chưa đồng nghĩa tiến trình không thể gây đầy đĩa.

## 6. Nếu dữ liệu không sắp xếp: chunk, spill và external sort

Một tập dữ liệu “giao dịch đến theo thời gian” hiếm khi sắp xếp đúng thứ tự `(accountId, minuteStartUtc)`. Khi đó, chỉ gom từng nhóm bằng `HashMap` không đảm bảo giới hạn bộ nhớ vì **số khóa phân biệt có thể tăng mãi**.

### 6.1. Xử lý theo khối (chunking)

Có thể đặt giới hạn cho một batch, ví dụ **tối đa 10.000 record**, sau đó đọc từng phần:

~~~text
đọc <= 10.000 record
    -> chuẩn hóa, lọc, biến đổi trong batch
    -> ghi kết quả trung gian / cập nhật trạng thái bền vững
    -> giải phóng tham chiếu tới batch
    -> đọc batch kế tiếp
~~~

Bộ nhớ xấp xỉ \(O(B \cdot \text{recordSize})\) **nếu các bước khác không giữ record lại**. Nhưng nếu mỗi batch tạo `Map<accountId, total>` rồi ghi kết quả cuối ngay, cùng tài khoản có thể xuất hiện ở nhiều batch → **mỗi batch sẽ có một phần tổng riêng**.

Muốn kết quả cuối chính xác, phải có **pha hợp nhất theo khóa**, kho trạng thái có thể cập nhật, hoặc dữ liệu đã nhóm/sắp xếp như mục 5.

Một số hệ thống dùng batch theo **byte** thay vì số bản ghi vì record có kích thước không đồng đều. Dù chọn đơn vị nào, cần giới hạn kích thước tối đa một record và số batch xử lý đồng thời.

### 6.2. External merge sort

Đối với yêu cầu sort toàn bộ tập dữ liệu lớn hơn RAM, một thuật toán tiêu chuẩn là **external merge sort**:

1. Đọc tối đa một lượng dữ liệu vừa budget (ví dụ một chunk vài chục MiB sau parse).
2. Sắp xếp chunk trong bộ nhớ theo `(accountId, minuteStartUtc)`, ghi thành **run** đã sort trên đĩa.
3. Lặp đến hết đầu vào; có thể tạo hàng trăm hoặc hàng nghìn run.
4. **K-way merge:** mở một số run trong giới hạn cho phép, giữ phần tử đứng đầu của mỗi run trong một priority queue, liên tục xuất phần tử nhỏ nhất.
5. Có thể **vừa merge vừa group-by**: khi khóa đổi, ghi tổng của nhóm đã hoàn tất.

~~~mermaid
flowchart LR
    I["Input lớn"] --> C["Chia chunk theo budget"]
    C --> S["Sort từng chunk"]
    S --> R["Các run đã sort trên đĩa"]
    R --> M["K-way merge\nbuffer và heap có giới hạn"]
    M --> A["Tổng hợp theo khóa"]
    A --> O["Output"]
~~~

Bộ nhớ merge xấp xỉ phụ thuộc **kích thước chunk, số run được mở đồng thời và buffer**; không phải toàn bộ \(N\). Nếu có quá nhiều run, merge theo nhiều vòng; cần giới hạn số file descriptor và dự trù dung lượng I/O tạm.

**Đánh đổi:** tiêu tốn thêm đĩa và lượt đọc/ghi, nhưng tránh tích lũy mọi record trong heap. Sắp xếp chỉ là cách tạo thứ tự cho thuật toán; dữ liệu tạm cần được dọn sau khi job kết thúc an toàn.

### 6.3. Phân vùng theo hash và ghi tràn đĩa

Nếu muốn tổng theo `accountId`, ta có thể phân vùng đầu vào bằng hàm hash ổn định của khóa:

~~~text
partition = stableHash(accountId) mod P

input -> P file phân vùng trên đĩa
      -> đọc một phân vùng
      -> nhóm theo accountId và phút
      -> ghi kết quả phân vùng
      -> hợp nhất / công bố
~~~

Vì cùng một `accountId` được đưa đến cùng phân vùng (với cùng phiên bản hash và P), có thể giới hạn phạm vi cần nhóm trong một lần xử lý. Tuy nhiên, **chọn P=64 không bảo đảm mỗi phân vùng vừa RAM**. Nếu một phân vùng vẫn quá lớn hoặc có quá nhiều khóa, cần phân vùng đệ quy, sort ngoài bộ nhớ hoặc dùng state store có khả năng spill.

Các yếu tố phải kiểm tra:

- **Skew/hot key:** một khóa có tần suất cực cao có thể làm một phân vùng xử lý lâu, dù số khóa ít.
- **Số file và buffer:** không nên mở vô hạn output stream; dùng số handle có giới hạn hoặc nhiều lượt ghi.
- **Hash ổn định:** thay đổi hàm hash/số phân vùng qua các lần chạy có thể thay đổi vị trí dữ liệu; cần manifest phiên bản để backfill nhất quán.
- **Đĩa tạm:** lượng dữ liệu sau chuẩn hóa có thể lớn hơn tệp nén ban đầu; phải kiểm tra quota và không gian dự phòng.
- **Bản ghi quá lớn:** dù phân vùng được, một record đơn lẻ vượt budget vẫn cần xử lý riêng.

### 6.4. Khi nào dùng kho trạng thái ngoài bộ nhớ?

Nếu pipeline phải theo dõi **hàng chục triệu `eventId`**, dùng một `HashSet<String>` trong heap có thể vượt ngân sách. Giải pháp có thể là:

- Một **database có chỉ mục unique key** hoặc thao tác idempotent.
- Một **embedded key-value store** có hỗ trợ dữ liệu lớn trên đĩa và checkpoint, nếu nền tảng cho phép.
- Phân vùng + sort rồi loại trùng trên thứ tự khóa.
- **TTL/dedup horizon** nếu hợp đồng cho phép giới hạn khoảng thời gian phải chống trùng.

TTL chỉ hợp lệ khi chấp nhận rằng sự kiện phát lại sau thời gian giữ có thể xuất hiện như mới hoặc đã có cơ chế khác phát hiện. Không tự biến yêu cầu “loại trùng chính xác toàn lịch sử” thành “nhớ 24 giờ” vì giới hạn RAM.

## 7. Join dữ liệu lớn mà không nạp cả hai phía

Join là một trong các bước làm phát sinh đỉnh bộ nhớ cao, đặc biệt khi **bên build** của hash join có quá nhiều khóa hoặc join nhiều-nhiều gây bùng nổ kết quả.

### 7.1. Hash join khi một bên nhỏ

Giả sử có **bảng mapping 50.000 sản phẩm** đủ nhỏ để nạp vào map, còn tệp giao dịch có 500 triệu dòng. Có thể đọc bảng mapping vào bộ nhớ, sau đó quét tệp giao dịch một lần để tra cứu theo `sku`.

Bộ nhớ gần \(O(M)\), với \(M\) là số dòng mapping, **cộng các buffer của quá trình xử lý**. Nhưng phải đo kích thước thật sau parse và kiểm soát bản ghi trùng khóa mapping; “50.000 dòng” không tự bảo đảm vừa heap nếu mỗi dòng chứa payload lớn.

### 7.2. Khi cả hai phía đều lớn

Có hai họ cách làm phổ biến:

- **Sort-merge join:** cả hai tập dữ liệu được sắp xếp theo khóa, sau đó duyệt đồng bộ theo thứ tự; có thể dùng external sort trước.
- **Partitioned hash join:** phân vùng cả hai phía theo cùng khóa, rồi join từng cặp phân vùng; khi phân vùng lớn vẫn cần spill hoặc xử lý đệ quy.

Nếu một khóa bên trái có 1 triệu dòng và bên phải có 2 triệu dòng, join nhiều-nhiều đầy đủ có thể tạo **2 nghìn tỷ cặp** cho riêng khóa đó. Không có mẹo đọc tuần tự nào khiến chi phí ghi toàn bộ đầu ra biến mất. Phải kiểm tra **cardinality** và liệu nghiệp vụ thực sự cần tạo mọi cặp hay chỉ cần phép tổng hợp.

### 7.3. Streaming join và trạng thái theo thời gian

Trong streaming, hai phía join có thể đến ở thời điểm khác nhau. Để ghép sự kiện tương ứng, engine cần **state chờ** của một hoặc hai phía. Nếu không định nghĩa giới hạn cửa sổ join, TTL hoặc chính sách dữ liệu muộn, số sự kiện đang chờ có thể tăng vô hạn.

Ví dụ ghép `OrderCreated` với `PaymentCaptured` theo `orderId` trong vòng 30 phút từ thời điểm đơn: phải xác định thời gian theo **event time**, cách xử lý thanh toán đến muộn, việc huỷ/điều chỉnh và lúc có thể loại trạng thái. Watermark giúp xác định tiến triển thời gian theo chính sách, **không chứng minh tuyệt đối rằng sự kiện cũ không tới nữa**.

## 8. Backpressure: ngăn hàng đợi tăng vô hạn

Bộ nhớ có thể cạn dù từng record rất nhỏ nếu **nguồn sản xuất nhanh hơn bộ xử lý** và ta lưu toàn bộ record chờ trong RAM.

Giả sử nguồn đưa đến **10.000 record/giây**, nhưng downstream chỉ xử lý **7.000 record/giây**. Nếu một queue không giới hạn giữ mọi record, backlog tăng khoảng **3.000 record/giây**. Sau một phút có thêm khoảng **180.000 record** đang chờ, chưa kể trạng thái xử lý.

**Backpressure** là cơ chế truyền tín hiệu ngược hoặc giới hạn tốc độ để nguồn không đẩy dữ liệu nhanh hơn năng lực downstream trong thời gian dài.

### 8.1. Hàng đợi có giới hạn trong Java

Ví dụ khái niệm cho pipeline producer-consumer:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

// Mỗi worker dùng cùng queue đã đặt dung lượng tối đa.
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2_000);

// Producer: put() sẽ chờ nếu queue đầy.
// Chỉ phù hợp nếu nguồn có thể tạm dừng/được làm chậm.
queue.put(record);

// Consumer: lấy khi có dữ liệu.
String nextRecord = queue.take();
process(nextRecord);
~~~

Đây là **đoạn mã minh họa**, không phải chương trình hoàn chỉnh: phương thức `process`, xử lý lỗi, dừng worker và `InterruptedException` chưa được định nghĩa.

Một queue dung lượng 2.000 chỉ **giới hạn số phần tử**, không đảm bảo số byte thấp nếu từng phần tử có thể dài hàng trăm MiB. Cần giới hạn record size và tính tổng số queue/worker; nhiều queue nhỏ vẫn có thể vượt budget khi nhân số lượng.

Khi queue đầy, chọn hành vi theo ngữ nghĩa nguồn: chờ producer, giảm tốc đọc/`poll`, tạm dừng phân vùng, ghi bền vững ra đĩa, hoặc từ chối theo hợp đồng. **Không âm thầm bỏ sự kiện tài chính** chỉ để tránh áp lực bộ nhớ.

### 8.2. Micro-batch không tự giải quyết nghẽn tải

Micro-batch đặt ngưỡng số bản ghi hoặc thời gian gom lô. Nó chỉ giới hạn **kích thước một lần thực thi** nếu cấu hình đúng. Nếu mỗi lô mất 10 giây xử lý nhưng 5 giây đã gom đủ dữ liệu tiếp theo, backlog vẫn tăng.

Với **batch**, cần giới hạn số job và phân vùng chạy đồng thời. Với **streaming**, cần kết hợp bounded buffers, checkpoint/state backend, khả năng tạm dừng nguồn và quan sát consumer lag. Với **hệ phân tán**, một node có thể bị cạn heap vì skew dù cluster còn tài nguyên nhàn rỗi.

### 8.3. Cửa sổ thời gian và trạng thái cần dọn

Tổng hợp theo `(accountId, minuteWindow)` giữ trạng thái cho các cửa sổ đang hoạt động. Nếu có hàng triệu tài khoản và cửa sổ cũ không được dọn, trạng thái tăng mãi.

Một chính sách cần mô tả rõ:

1. Dùng **event time** hay processing time để gán cửa sổ.
2. Khi nào có thể phát kết quả tạm thời và kết quả đã chốt.
3. Chấp nhận dữ liệu muộn trong bao lâu; dùng watermark hoặc điều kiện nào để evict.
4. Cách xử lý bản cập nhật sau khi đã evict: hiệu chỉnh, backfill, cách ly hay bỏ theo hợp đồng.
5. Giới hạn số khóa, số cửa sổ, kích thước state và cách đo lường.

**Evict quá sớm** làm sai kết quả; **giữ vô hạn** làm cạn tài nguyên. Quy tắc phải dựa trên yêu cầu nghiệp vụ và phân bố độ trễ thực tế.

## 9. Bộ nhớ trong pipeline phân tán

Khi dữ liệu vượt tài nguyên của một máy, có thể phân vùng trên nhiều worker. Tuy nhiên, “có 20 worker, mỗi worker 4 GiB” không có nghĩa mọi phép tính được cấp ngay 80 GiB bộ nhớ hợp nhất.

Mỗi worker có heap, buffer, dữ liệu trung gian, cache, mạng và state riêng. Một worker có thể xử lý phần lớn khóa nóng, trong khi các worker khác gần như rảnh.

### 9.1. Các kiểu trao đổi dữ liệu gây áp lực

| Bước | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| **Shuffle theo khóa** | Buffer mạng lớn, dữ liệu lệch phân vùng | Phân vùng ổn định, spill, giảm skew |
| **Group-by nhiều khóa** | Số nhóm tăng theo cardinality | Kết hợp cục bộ, partition, state backend |
| **Join hai tập lớn** | Bản sao của bảng build hoặc nổ số kết quả | Kiểm tra cardinality, partitioned/sort-merge join |
| **Window aggregation** | Nhiều cửa sổ hoạt động và dữ liệu đến muộn | Watermark, TTL và correction policy |
| **Checkpoint** | Snapshot trạng thái lớn, áp lực I/O/bộ nhớ | Incremental checkpoint nếu có, điều chỉnh tần suất |
| **Parallelism cao** | Mỗi task có buffer, parser, queue riêng | Budget tổng theo node thay vì từng task |

**Phân tán không thay cho thuật toán phù hợp.** Một phép `collect(toList())` trên toàn bộ đầu ra trước khi trả về driver vẫn có thể làm driver hết heap dù các worker xử lý tốt.

### 9.2. Đúng dữ liệu khi spill, retry và checkpoint

Chuyển state ra đĩa chỉ giải quyết một phần tài nguyên; pipeline vẫn phải đảm bảo:

- **Không mất bản ghi** khi chuyển giữa RAM, file tạm và sink.
- **Không cộng trùng** khi retry hoặc phát lại từ offset/checkpoint cũ.
- **Không ghi đè trái quy tắc** khi các batch/partition xuất kết quả chồng lấn.
- **Khôi phục được trạng thái** trước khi coi offset là đã xử lý.
- **Dọn file tạm có kiểm soát** khi job hoàn thành hoặc bị lỗi.

Cụ thể, nếu ghi đầu ra thành công nhưng checkpoint chưa commit, lô có thể bị xử lý lại. Sink cần thao tác **idempotent** hoặc giao dịch nhất quán với checkpoint để kết quả cuối không cộng đôi. Chỉ vì engine xử lý “exactly once” ở state nội bộ không đồng nghĩa mọi API ngoài đều nhận đúng một lần.

## 10. Thiết lập ngân sách bộ nhớ thực tế

Một thiết kế đủ tin cậy cần **budget** cho toàn bộ tiến trình, thay vì cấp `-Xmx` bằng toàn bộ memory limit của container.

Giả sử *minh họa* container có giới hạn **6 GiB**. Không thể suy ra ngay cấu hình tối ưu; một kế hoạch ban đầu có thể dành chỗ cho:

| Hạng mục | Ví dụ ngân sách | Lý do |
| --- | ---: | --- |
| Java heap | 3 GiB | Đối tượng, state, collection, GC |
| Native/direct buffer, metaspace, thread stack | 1 GiB | Hoạt động của JVM và thư viện |
| Cache, bộ đệm, tăng đột biến và sai lệch ước tính | 1 GiB | Khả năng hấp thụ biến động |
| Dư địa vận hành còn lại | 1 GiB | Tránh tiến sát giới hạn cứng |
| **Tổng** | **6 GiB** | Ví dụ để lập ngân sách, **không phải công thức áp dụng mọi hệ thống** |

**Lưu ý:** Các số trên chỉ để minh họa cách chừa dư địa; không phải cấu hình cần dùng nguyên xi. Bộ nhớ hệ điều hành, cơ chế tính page cache, container memory, JVM và workload khác nhau theo môi trường. Đĩa tạm, số file mở và giới hạn I/O cũng phải được dự trù riêng.

Đặt một budget cho mỗi thành phần:

~~~text
heapBudget
  = parserBuffers
  + batchBuffersPerWorker * activeWorkers
  + queueBuffers
  + keyedState
  + joinState
  + outputBuffers
  + GC/temporary headroom
~~~

Cần đo bằng các phương thức phù hợp: heap usage, GC log/JFR, RSS/container memory, kích thước state, số record đang đợi, kích thước spill, độ trễ. Không nên chỉ nhìn dung lượng tệp đầu vào hoặc mỗi chỉ số “free memory” của JVM.

### 10.1. Ước lượng trường hợp xấu

Giả sử một bản ghi trong bộ đệm chiếm trung bình **600 byte** sau parse, tối đa **10.000 bản ghi/batch**, chạy **8 batch đồng thời**. Chỉ riêng các object mà các batch giữ đã có thể dùng xấp xỉ:

\[
600 \times 10{,}000 \times 8 = 48{,}000{,}000\ \text{byte}
\]

Tức khoảng **45,8 MiB**, *chưa tính* cấu trúc list/queue, đối tượng trung gian, state map, chuỗi chia sẻ và chi phí GC. Nếu kích thước record có đuôi phân bố rất dài, giá trị trung bình này không đủ để chứng minh an toàn; cần đo **p95/p99, cực đại được phép** và kiểm thử tình huống bất lợi.

Nếu từ tám worker tăng lên sáu mươi bốn mà vẫn giữ cấu hình batch, chỉ riêng phần này có thể tăng xấp xỉ tám lần. Vì vậy **tăng parallelism đôi khi làm tình trạng thiếu bộ nhớ nặng hơn**.

## 11. Kiểm thử và xác minh giới hạn bộ nhớ

Không nên nghiệm thu chỉ bằng một file nhỏ chạy thành công. Cần chứng minh cả **tính đúng đắn** và **giới hạn tài nguyên** trong điều kiện gần thực tế.

| Tình huống | Kiểm tra đúng dữ liệu | Kiểm tra tài nguyên |
| --- | --- | --- |
| Input lớn hơn `-Xmx` nhiều lần, đã sắp xếp đúng | Nhóm/tổng chính xác | Heap không tăng tỷ lệ với số dòng |
| Nhiều dòng thuộc cùng một khóa | Tổng dồn chính xác | Không tích lũy các dòng của một khóa |
| Hàng triệu khóa khác nhau, không sắp xếp | Partition/sort ngoài bộ nhớ cho kết quả đúng | State/heap trong budget; không đầy đĩa |
| Dòng bất thường dài hàng trăm MiB | Reject/quarantine theo hợp đồng | Parser không cấp phát không giới hạn |
| `amountVnd` sai, thiếu cột, timestamp sai | Có lỗi rõ ràng, không âm thầm tính sai | Không tích lũy vô hạn trong error queue |
| Trùng `eventId` hoặc cập nhật phiên bản | Chính sách dedup/correction chính xác | State có thời hạn hoặc kho ngoài heap |
| Join nhiều-một hợp lệ và nhiều-nhiều ngoài ý muốn | Không nhân sai tổng khi join | Đo amplification và buffer |
| Consumer chết sau ghi sink, trước checkpoint | Replay không cộng trùng | State phục hồi, file tạm được xử lý |
| Tốc độ nguồn vượt tốc độ xử lý | Không mất dữ liệu ngoài chính sách | Queue bounded, lag tăng được giám sát |
| Khóa nóng, một phân vùng lớn bất thường | Kết quả đầy đủ | Skew được phát hiện và xử lý |
| Dữ liệu đến muộn sau thời điểm đóng cửa sổ | Correction/quarantine theo chính sách | State không giữ vô hạn |

### 11.1. Bộ số liệu mẫu để tự đối soát

Với bốn dòng CSV ở mục 5:

~~~text
Đầu vào: 4 dòng dữ liệu, tất cả hợp lệ
A phút 10:00: 100000 + 150000 = 250000 VND
A phút 10:01: 70000 VND
B phút 10:00: 40000 VND

Tổng đầu vào  = 360000 VND
Tổng đầu ra   = 250000 + 70000 + 40000 = 360000 VND
Số nhóm đầu ra = 3
~~~

Một bất biến quan trọng:

\[
\sum_{\text{records hợp lệ sau dedup}}\text{amountVnd}
=
\sum_{\text{groups}}\text{totalVnd},
\]

với điều kiện **đầu vào và đầu ra dùng cùng đơn vị, cùng tập sự kiện, không có phép lọc/điều chỉnh nghiệp vụ khác**. Nếu có hoàn tiền hoặc delta, cần viết lại bất biến theo định nghĩa KPI cụ thể.

### 11.2. Các bước đo hiệu năng có ý nghĩa

1. Đo **heap/RSS trước, trong và sau job**, bao gồm lúc gặp dữ liệu có cardinality cao.
2. Đo số record/giây, thời gian đọc/parse/transform/write, độ trễ giữa các bước và **GC pause**.
3. Đo số khóa/nhóm/cửa sổ trong state, kích thước từng queue, số file tạm và dung lượng spill.
4. Lặp phép thử với kích thước đầu vào tăng mạnh **trong khi giữ nguyên cấu hình batch/queue/parallelism**, để xem bộ nhớ có thực sự gần hằng số theo \(N\) hay không.
5. Kiểm tra dữ liệu đầu ra khi job thành công và khi bị lỗi giữa chừng; không công bố một file dở dang như kết quả hoàn tất.

Nếu bài toán cần exact sort/join/group-by toàn bộ dữ liệu nhưng không có nơi lưu tạm hoặc state ngoài heap, **chỉ tăng buffer không giải quyết căn nguyên**. Phải thay thuật toán, hạn chế phạm vi nghiệp vụ hoặc cấp thêm tài nguyên phù hợp.

## 12. Bài tập tự kiểm tra

**Câu 1.** File CSV 40 GiB, heap 512 MiB. Chương trình dùng `Files.lines` rồi `collect(toList())`. Có bảo đảm không hết heap không?

**Đáp án:** Không. `Files.lines` đọc từng dòng, nhưng collector giữ mọi dòng trong danh sách. Muốn bộ nhớ giới hạn, cần xử lý tăng dần và không tích lũy toàn bộ dữ liệu, hoặc dùng lưu trữ ngoài bộ nhớ.

**Câu 2.** Chương trình đọc theo batch 1.000 dòng, sau mỗi batch tính `Map<String, Long>` tổng theo khách rồi append map ra file kết quả. Khách A có dữ liệu trong 20 batch. File đó đã là kết quả tổng cuối chưa?

**Đáp án:** Chưa chắc. Có thể tồn tại 20 dòng của A, mỗi dòng chỉ là tổng một phần. Cần thêm bước hợp nhất theo khóa, upsert vào state store hoặc tiền sắp xếp để hoàn tất từng khóa.

**Câu 3.** Vì sao `distinct()` trên một `Stream` dài vô hạn không đồng nghĩa với thuật toán bộ nhớ giới hạn?

**Đáp án:** Để loại trùng chính xác, thường cần nhớ tập khóa đã thấy. Nếu số khóa phân biệt không bị giới hạn, state có thể tăng liên tục. Có thể dùng store ngoài bộ nhớ, xác định dedup horizon hoặc chấp nhận approximation khi nghiệp vụ cho phép.

**Câu 4.** Đặt queue capacity 2.000 nhưng producer có thể đưa vào chuỗi dài 50 MiB. Queue có thể giữ tối đa bao nhiêu dữ liệu payload theo giới hạn lý thuyết?

**Đáp án:** Có thể tới khoảng **100.000 MiB** payload nếu mỗi phần tử đều dài 50 MiB, vượt xa heap thông thường; thực tế có thể lỗi trước khi đầy queue. Giới hạn số phần tử chưa đủ, cần giới hạn byte/record và số queue.

**Câu 5.** Một stream processor phải giữ cả `OrderCreated` lẫn `PaymentCaptured` để join theo `orderId`. Cần quyết định gì để state không tăng mãi?

**Gợi ý:** Khóa join, giới hạn thời gian chờ, event time, watermark, late event policy, TTL/eviction, checkpoint, xử lý bản ghi không ghép được và kích thước tối đa state.

**Câu 6.** Bạn đã external-sort tệp thành các run nhỏ. Có thể mở đồng thời 5.000 run để merge trong một tiến trình có rất ít file descriptor và RAM không?

**Đáp án:** Không nên giả định được. Mỗi run cần handle/buffer và priority queue có kích thước tương ứng. Có thể cần **multi-pass merge** với số run mở đồng thời được giới hạn.

**Câu 7.** Một bộ xử lý phân tán có tổng RAM toàn cụm rất lớn, nhưng một partition nhận 80% sự kiện. Vì sao node đó vẫn có thể hết bộ nhớ?

**Đáp án:** Tài nguyên không tự được chia sẻ như một heap chung. Partition nóng có thể giữ state/queue lớn trên một worker; cần phát hiện skew và thay chiến lược phân vùng hoặc tổng hợp.

---

**Ghi nhớ:** Đầu vào lớn hơn RAM **không phải** rào cản nếu bài toán được triển khai bằng **đọc tăng dần, trạng thái có giới hạn, phân vùng hoặc ghi tràn ra đĩa khi cần**. Hãy đánh giá **toàn bộ pipeline** từ đọc → chuẩn hóa → lọc → join → gom nhóm → tổng hợp → ghi kết quả; một collector, queue hay cửa sổ không giới hạn có thể khiến mọi lợi ích từ việc đọc tuần tự biến mất. Kết quả chỉ đáng tin khi đồng thời kiểm chứng **bộ nhớ, tính đúng của dữ liệu và khả năng khôi phục**.
