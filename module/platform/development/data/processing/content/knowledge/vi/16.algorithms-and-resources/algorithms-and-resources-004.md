# Xử lý tăng dần để tránh giữ toàn bộ đầu vào

> **Chương:** Thuật toán và tài nguyên  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán và quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi cùng kiểm chứng kết quả.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Giải thích vì sao **đọc theo từng bản ghi** và **tính tăng dần** giúp giảm bộ nhớ so với giữ toàn bộ dữ liệu trong `List`, nhưng **không mặc nhiên** khiến mọi phép tính dùng bộ nhớ hằng số.
2. Phân biệt **xử lý từng phần tử trong một lượt quét** với **cập nhật kết quả từ dữ liệu thay đổi giữa nhiều lần chạy**; xác định state cần giữ trong mỗi trường hợp.
3. Thiết kế các phép **count, sum, min, max, average** theo accumulator, lựa chọn kiểu số, phát hiện overflow và quản lý đầu vào không hợp lệ.
4. Nhận diện các thuật toán cần giữ thêm dữ liệu: **exact distinct, group-by nhiều khóa, sort, exact median, Top-K có đồng hạng, join và cửa sổ streaming**.
5. Dùng Java 17, `BufferedReader`, `Map`, `record` và Stream API để đọc/biến đổi/ghi kết quả theo từng phần, không `collect(toList())` cả tập nguồn.
6. Xử lý nhóm đã **sắp xếp theo khóa** với trạng thái nhỏ, hiểu điều kiện để chuyển sang **external sort, hash partition, spill hoặc state store** nếu đầu vào chưa sắp xếp.
7. Tính ngân sách **heap, off-heap, buffer, state, queue và checkpoint**, áp dụng backpressure và đo bộ nhớ ở điều kiện tải thực.
8. Thiết kế phép thử **đúng kết quả, dữ liệu lớn hơn heap, sai thứ tự, trùng dữ liệu, crash, replay và dữ liệu đến muộn**.

## 2. Bài toán: dữ liệu lớn hơn bộ nhớ có sẵn

Giả sử một job Java cần đọc tệp sự kiện thanh toán **80 GiB**, trong khi ứng dụng được cấp **heap 512 MiB**. Sau khi kiểm tra hợp đồng, yêu cầu là:

- Chỉ tính khoản thu hợp lệ (`CAPTURED` đã được xác nhận, đơn vị VND).
- Tính tổng tiền và số giao dịch theo **(accountId, phút theo UTC)**.
- Ghi kết quả thành các dòng tổng hợp để downstream đối soát.
- Không giữ toàn bộ sự kiện trong JVM.
- Nếu chương trình thất bại, không công bố tệp kết quả chưa hoàn chỉnh như bản cuối.

Một cách dễ viết nhưng không phù hợp:

~~~java
List<String> rows = Files.readAllLines(inputPath);
List<Payment> payments = rows.stream()
    .skip(1)
    .map(MyParser::parse)
    .toList();

Map<GroupKey, List<Payment>> groups = payments.stream()
    .collect(Collectors.groupingBy(MyParser::groupKey));
~~~

Ở ví dụ khái niệm trên, `MyParser` là parser ứng dụng chưa được định nghĩa. Vấn đề cốt lõi:

1. `Files.readAllLines` giữ mọi dòng nguồn trong bộ nhớ.
2. `toList` giữ thêm các object `Payment`.
3. `groupingBy` mặc định giữ một danh sách `Payment` trong mỗi nhóm.
4. Chuỗi, object, bảng băm, tham chiếu và buffer có overhead vượt xa **kích thước dữ liệu thô trên đĩa**.
5. Heap 512 MiB không thể chứa một dataset 80 GiB chỉ nhờ thay đổi mức song song.

Thiết kế thay thế phải nhìn vào **phép tính cần làm**:

- Nếu chỉ cần **một tổng chung**, có thể cập nhật một `long sum` trong mỗi lượt đọc.
- Nếu cần **một tổng cho mỗi nhóm**, có thể lưu accumulator theo từng nhóm, **không cần giữ mọi sự kiện**.
- Nhưng nếu số nhóm phân biệt quá lớn, chính **bảng trạng thái nhóm** cũng vượt heap.
- Nếu đầu vào đã **sắp theo khóa nhóm**, có thể hoàn thành và ghi **từng nhóm** rồi giải phóng trạng thái đó.
- Nếu chưa sắp, có thể cần **external sort hoặc phân hoạch trên đĩa**, thay vì giả vờ map sẽ luôn nhỏ.

Mục tiêu không phải “không cấp phát bộ nhớ”, mà là **giới hạn lượng dữ liệu cần còn sống cùng lúc**, trong khi vẫn giữ được kết quả chính xác theo hợp đồng.

## 3. “Tăng dần” có hai nghĩa cần phân biệt

### 3.1. Tích lũy tăng dần trong một lần quét

Đây là nghĩa trọng tâm của bài về **thuật toán và tài nguyên**. Với một dãy \(x_1,\ldots,x_N\), thay vì lưu cả dãy rồi tính tổng:

\[
S_N=\sum_{i=1}^{N}x_i,
\]

ta giữ trạng thái:

\[
S_0=0,\qquad S_i=S_{i-1}+x_i.
\]

Mỗi lần nhận một phần tử, ta **cập nhật và bỏ qua phần tử sau khi không còn cần**. Bộ nhớ bổ sung cho một tổng là \(O(1)\), không tính bộ đọc, record hiện tại và sink.

Ví dụ:

~~~text
Đọc 100000  -> sum=100000
Đọc 50000   -> sum=150000
Đọc 70000   -> sum=220000
Đọc 30000   -> sum=250000
Đọc 40000   -> sum=290000

Đầu ra: sum=290000
Không cần giữ danh sách [100000,50000,...].
~~~

Với nhiều nhóm, trạng thái thay bằng `Map<GroupKey,Accumulator>`. Bộ nhớ lúc đó phụ thuộc **số khóa còn phải giữ**, không chỉ số dòng đã đọc.

### 3.2. Incremental recomputation giữa nhiều lần chạy

Một hệ thống báo cáo đã tính kết quả trên snapshot S1. Khi S2 có thay đổi, nó có thể cập nhật kết quả cũ từ **INSERT/UPDATE/DELETE**, thay vì tính lại toàn S2.

~~~text
S1: P1=100000, P2=50000 -> sum=150000
UPDATE P2: 50000 -> 80000
S2: sum=150000 - 50000 + 80000 = 180000
~~~

Cách này cần thêm:

- Snapshot/cut nguồn và **trạng thái đã công bố**.
- Before/after image hoặc khả năng tìm **đóng góp cũ**.
- Change ID/sequence, checkpoint, replay/idempotency.
- Cơ chế ghi output theo version.

Nó có thể tiết kiệm CPU/I/O giữa các lần chạy, nhưng **có thể giữ nhiều state hơn** một phép full scan tuần tự. Không được suy ra “incremental giữa các lần chạy” luôn ít RAM hơn “full recompute”.

### 3.3. Ma trận quyết định

| Câu hỏi | Tích lũy một lượt quét | Cập nhật theo thay đổi |
| --- | --- | --- |
| Đầu vào | Một snapshot/luồng cần duyệt | Snapshot trước + delta mới |
| Lợi ích chính | Không giữ toàn bộ hàng trong RAM | Không đọc/tính lại mọi hàng không thay đổi |
| State | Accumulator, group key, buffer | State trước, before image, revision, offset |
| UPDATE/DELETE | Có thể quét snapshot cuối rồi tính lại | Phải rút đóng góp cũ/cập nhật state |
| Phụ thuộc order | Tùy phép tính và thứ tự nguồn | Phụ thuộc version và thứ tự thay đổi |
| Khả năng replay | Đọc lại snapshot và ghi kết quả | Restore state rồi replay delta |
| Kết luận về bộ nhớ | \(O(1)\) hoặc \(O(K)\) cho phép cụ thể | Phụ thuộc toàn bộ state để áp dụng delta |

Trong cả hai trường hợp, câu hỏi cần trả lời vẫn là: **“Tôi phải giữ gì, bao lâu, tối đa bao nhiêu và lúc nào có thể giải phóng?”**

## 4. Lập ngân sách bộ nhớ trước khi chọn thuật toán

### 4.1. Không chỉ có Java heap

Một ứng dụng Java có các vùng tài nguyên:

| Thành phần | Ví dụ | Cách gây áp lực |
| --- | --- | --- |
| **Heap** | `String`, `HashMap`, `List`, accumulator | Object sống lâu, GC, OOM |
| **Direct/off-heap** | ByteBuffer, thư viện nén, state backend | RSS tăng dù heap còn trống |
| **Thread stacks** | Nhiều worker/thread | Bộ nhớ theo số thread |
| **I/O buffers** | Input/output stream, codec, parser | Buffer tăng theo số reader/record |
| **Queue & in-flight** | Bản ghi đang chờ giữa các công đoạn | Consumer chậm làm backlog tăng |
| **State/checkpoint** | Map theo khóa, snapshot, spill metadata | Số khóa/window/ID tích lũy |
| **Hệ điều hành/page cache** | Cache tệp và ghi đĩa | Cạnh tranh RAM với JVM/container |

**Heap 512 MiB không có nghĩa giới hạn RSS là 512 MiB**, và ngược lại giới hạn container có thể làm tiến trình bị kết thúc trước khi Java ném `OutOfMemoryError`. Cần theo dõi cả heap, RSS, GC và state ngoài heap.

### 4.2. Công thức ước lượng trạng thái

Gọi:

- \(B\): kích thước bộ đệm một lô/tệp đang đọc;
- \(K\): số khóa nhóm đang giữ;
- \(W\): số cửa sổ đang hoạt động;
- \(D\): số event ID lưu để dedup;
- \(Q\): số bản ghi trong hàng đợi;
- \(s_k,s_w,s_d,s_q\): chi phí trung bình cho mỗi mục tương ứng.

Ước lượng khái niệm:

\[
M_{\text{working}}\approx M_{\text{runtime}}+M_{\text{buffers}}(B)
 +K\,s_k+W\,s_w+D\,s_d+Q\,s_q.
\]

Đây **không phải phép dự báo byte chính xác**; Java object headers, kích thước chuỗi, cấu trúc hash, số partition, serialization và GC khác nhau tùy runtime. Công thức giúp phát hiện đại lượng nào **không có cận trên**.

Một batch 1.000 dòng có thể nhỏ, nhưng nếu qua 100.000 batch tạo ra 10 triệu khóa mới mà map không evict/spill, heap vẫn tăng tới khi lỗi. **Chunk size nhỏ không tự giới hạn state tích lũy**.

### 4.3. Lựa chọn cận trên có thể kiểm chứng

Một thiết kế thường cần:

- Cận trên cho **độ dài record**, batch size, số batch đang xử lý.
- Cận trên cho **queue capacity và số worker**; giới hạn byte nếu record có kích thước biến thiên lớn.
- Cơ chế **flush/evict/spill** khi số khóa hoặc dung lượng state vượt ngưỡng.
- Thời hạn giữ **dedup ID và window state** phù hợp replay/late-event horizon.
- Dự trù bộ nhớ dự phòng cho **GC, checkpoint, transient allocations và phục hồi**.

Không thể chỉ tuyên bố `O(1)` từ một vòng `while` nếu hàm xử lý bên trong âm thầm giữ mọi bản ghi hoặc cache vô hạn.

## 5. Các phép tính online và accumulator nhỏ

### 5.1. Count và sum

Một lượt đọc:

~~~java
long count = 0L;
long sum = 0L;

for (long amount : amounts) { // amounts: dữ liệu minh họa
    if (amount < 0) {
        throw new IllegalArgumentException("Negative amount");
    }
    count = Math.addExact(count, 1L);
    sum = Math.addExact(sum, amount);
}
~~~

Trong ví dụ này, `amounts` là một nguồn `Iterable<Long>` giả định; nếu nguồn thật được đọc tuần tự, loop không yêu cầu lưu toàn bộ giá trị.

Với tiền nguyên VND, `Math.addExact` giúp phát hiện **tràn `long`**. Nếu số tiền có phần thập phân, cân nhắc đơn vị nhỏ nhất hoặc `BigDecimal` cùng hợp đồng precision/scale. Đừng dùng `double` cho khoản tiền cần chính xác tuyệt đối.

### 5.2. Min, max và trung bình

Nếu chỉ cần min/max toàn tập, ta có thể giữ hai giá trị:

~~~text
min = giá trị đầu tiên hợp lệ
max = giá trị đầu tiên hợp lệ

với mỗi giá trị x tiếp theo:
    min = smaller(min, x)
    max = larger(max, x)
~~~

Cần phân biệt trường hợp **không có bản ghi hợp lệ**: min/max không được tự động là 0 nếu nghiệp vụ không định nghĩa thế. Có thể dùng `OptionalLong`, flag `hasValue` hoặc kết quả rỗng có kiểu.

Trung bình không cần giữ mọi giá trị nếu chỉ cần \( \bar{x}=sum/count \). Tuy nhiên, khi gộp nhiều partition, phải merge **sum và count**, không lấy trung bình không trọng số của các average cục bộ.

Ví dụ:

~~~text
Worker 1: sum=300, count=2 -> average=150
Worker 2: sum=100, count=1 -> average=100

Sai:  (150 + 100)/2 = 125
Đúng: (300 + 100)/(2 + 1) = 133.333...
~~~

### 5.3. Đếm theo nhóm

Nếu chỉ cần số giao dịch từng tài khoản:

~~~java
Map<String, Long> countByAccount = new HashMap<>();

for (Payment p : payments) {
    countByAccount.merge(
        p.accountId(), 1L, Math::addExact
    );
}
~~~

Đây là đoạn minh họa trong phạm vi có `Payment` và `payments`; nó giữ **một bộ đếm cho mỗi account** thay vì một danh sách mọi `Payment`. Nhưng bộ nhớ vẫn là \(O(K)\) với \(K\) account phân biệt, chưa tính overhead.

### 5.4. Thống kê online nâng cao: phương sai

Tính phương sai bằng cách lưu `sum(x*x)` và `sum(x)` có thể gặp **mất chính xác số học** khi các số lớn và gần nhau. Với dữ liệu đo lường `double`, thuật toán **Welford** giữ `count, mean, M2`:

~~~text
count = 0
mean = 0
M2 = 0

với mỗi số x:
    count = count + 1
    delta = x - mean
    mean = mean + delta/count
    delta2 = x - mean
    M2 = M2 + delta*delta2

nếu count > 1:
    sampleVariance = M2/(count-1)
~~~

Đây là ví dụ **thống kê số thực**, không phải cách lưu tiền VND. Nó cho thấy nhiều đại lượng có thuật toán **online với state hằng số**, nhưng vẫn cần xem xét sai số, overflow của count và việc có thể merge state giữa các partition.

## 6. Ví dụ Java 17: nhóm từng đoạn và ghi ngay khi khóa đổi

### 6.1. Hợp đồng đầu vào của ví dụ

Ta muốn tổng tiền theo `(accountId, minuteStartUtc)` từ tệp CSV nhỏ hoặc lớn. Để tránh giữ `Map` của mọi nhóm, ví dụ **yêu cầu đầu vào đã sắp xếp** theo:

~~~text
(accountId ASC, minuteStartUtc ASC)
~~~

Mọi dòng trong cùng nhóm vì vậy phải **nằm liền nhau**.

Đầu vào mẫu `payments.csv`:

~~~csv
eventId,accountId,eventTime,amountVnd
P1,A,2026-11-29T10:00:05Z,100000
P2,A,2026-11-29T10:00:40Z,50000
P4,A,2026-11-29T10:01:30Z,30000
P3,B,2026-11-29T10:00:20Z,70000
P5,B,2026-11-29T10:01:10Z,40000
~~~

**Giả định quan trọng:**

1. Input chỉ gồm các **khoản CAPTURED đã xác thực**; phạm vi demo không gồm FAILED/REFUNDED hoặc đa tiền tệ.
2. Một dòng là **một khoản thu hiện hành** và `eventId` đã được dedup ở upstream; ví dụ **không tự phát hiện bản trùng ID trên toàn file**.
3. `accountId` và `eventId` chỉ gồm `[A-Za-z0-9_-]`; đây là CSV giản lược **không có dấu phẩy hoặc dấu nháy trong trường**.
4. `eventTime` là ISO-8601 instant UTC có `Z`; nhóm theo `Instant.truncatedTo(MINUTES)`.
5. `amountVnd` là số nguyên `long` **dương**, mỗi bản ghi theo đúng một khoản thu.
6. Nếu input chưa được sắp theo **cặp khóa**, phải có bước **external sort** hoặc thuật toán khác. Đừng chỉ dùng `sorted()` trong heap với file 80 GiB.

### 6.2. Thuật toán

~~~text
currentKey  = none
currentCount = 0
currentSum   = 0

đọc từng dòng:
    validate, parse, tạo GroupKey(account, UTC minute)
    nếu key < currentKey: FAIL (input không đúng thứ tự)
    nếu key khác currentKey:
        ghi kết quả nhóm cũ
        reset count/sum
        currentKey = key
    cộng giá trị của dòng hiện tại vào nhóm

hết file:
    ghi nhóm cuối, nếu có

chỉ công bố output sau khi đọc/ghi thành công.
~~~

Bộ nhớ trạng thái nghiệp vụ lúc duyệt chỉ gồm **một khóa và một accumulator**, tức gần \(O(1)\) theo số dòng; bộ nhớ thực còn gồm reader/writer buffer và bản ghi đang parse. Nếu mỗi dòng dài không giới hạn, `readLine` vẫn có thể cấp phát chuỗi rất lớn: production phải kiểm soát **giới hạn byte/dòng**.

### 6.3. Chương trình Java 17 đầy đủ

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.regex.Pattern;

public class SortedStreamingAggregation {

    // Phạm vi CSV demo: ID không có dấu phẩy/quote/newline.
    private static final Pattern ID = Pattern.compile(
        "[A-Za-z0-9_-]+"
    );

    record Payment(
        String eventId,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byAccount = accountId.compareTo(other.accountId);
            if (byAccount != 0) {
                return byAccount;
            }
            return minuteStartUtc.compareTo(other.minuteStartUtc);
        }
    }

    static Payment parse(String line, long lineNumber) {
        // CSV giản lược, KHÔNG hỗ trợ quoted fields.
        String[] parts = line.split(",", -1);
        if (parts.length != 4
                || !ID.matcher(parts[0]).matches()
                || !ID.matcher(parts[1]).matches()) {
            throw new IllegalArgumentException(
                "Invalid columns/IDs at line " + lineNumber
            );
        }

        try {
            Instant time = Instant.parse(parts[2]);
            // Chỉ chấp nhận định dạng UTC có Z trong ví dụ.
            if (!parts[2].endsWith("Z")) {
                throw new IllegalArgumentException(
                    "Time must use UTC Z"
                );
            }
            long amount = Long.parseLong(parts[3]);
            if (amount <= 0) {
                throw new IllegalArgumentException(
                    "Amount must be positive"
                );
            }
            return new Payment(
                parts[0], parts[1], time, amount
            );
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Invalid record at line " + lineNumber, ex
            );
        }
    }

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.eventTime().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    static void writeGroup(
        BufferedWriter writer, GroupKey key,
        long count, long sum
    ) throws IOException {
        writer.write(
            key.accountId() + ","
            + key.minuteStartUtc() + ","
            + count + "," + sum
        );
        writer.newLine();
    }

    static void aggregate(
        Path input, Path temporaryOutput
    ) throws IOException {
        try (
            BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8
            );
            BufferedWriter writer = Files.newBufferedWriter(
                temporaryOutput, StandardCharsets.UTF_8
            )
        ) {
            String header = reader.readLine();
            if (!"eventId,accountId,eventTime,amountVnd".equals(header)) {
                throw new IllegalArgumentException(
                    "Unsupported CSV header"
                );
            }

            writer.write(
                "accountId,minuteStartUtc,count,totalVnd"
            );
            writer.newLine();

            GroupKey currentKey = null;
            long count = 0L;
            long sum = 0L;
            long lineNumber = 1L;
            String line;

            while ((line = reader.readLine()) != null) {
                lineNumber = Math.addExact(lineNumber, 1L);
                Payment p = parse(line, lineNumber);
                GroupKey key = keyOf(p);

                if (currentKey != null) {
                    int comparison = key.compareTo(currentKey);
                    if (comparison < 0) {
                        throw new IllegalArgumentException(
                            "Input not sorted at line " + lineNumber
                        );
                    }
                    if (comparison > 0) {
                        writeGroup(writer, currentKey, count, sum);
                        count = 0L;
                        sum = 0L;
                    }
                }

                currentKey = key;
                count = Math.addExact(count, 1L);
                sum = Math.addExact(sum, p.amountVnd());
            }

            if (currentKey != null) {
                writeGroup(writer, currentKey, count, sum);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: java SortedStreamingAggregation"
                + " <input.csv> <output.csv>"
            );
        }

        Path input = Path.of(args[0])
            .toAbsolutePath().normalize();
        Path output = Path.of(args[1])
            .toAbsolutePath().normalize();

        if (!Files.isRegularFile(input)
                || input.equals(output)
                || (Files.exists(output)
                    && Files.isSameFile(input, output))) {
            throw new IllegalArgumentException(
                "Input must be a file distinct from output"
            );
        }

        Path directory = output.getParent();
        if (!Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                "Output directory does not exist"
            );
        }

        // Staging cùng thư mục để có thể publish bằng rename.
        Path temp = Files.createTempFile(
            directory, "aggregate-", ".tmp"
        );
        try {
            aggregate(input, temp);

            // Nếu filesystem không hỗ trợ atomic move, FAIL;
            // không âm thầm công bố file đã ghi dở.
            Files.move(
                temp, output,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            throw new IOException(
                "Atomic publish is unavailable", ex
            );
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Chạy ví dụ sau khi tạo `payments.csv`:

~~~text
javac SortedStreamingAggregation.java
java SortedStreamingAggregation payments.csv totals.csv
~~~

Kết quả tệp `totals.csv`:

~~~csv
accountId,minuteStartUtc,count,totalVnd
A,2026-11-29T10:00:00Z,2,150000
A,2026-11-29T10:01:00Z,1,30000
B,2026-11-29T10:00:00Z,1,70000
B,2026-11-29T10:01:00Z,1,40000
~~~

Kiểm tra: `count=2+1+1+1=5` khoản thu và `total=150000+30000+70000+40000=290000 VND`.

### 6.4. Vì sao bộ nhớ của ví dụ có giới hạn?

- `BufferedReader` đọc tuần tự, không nạp cả file thành `List<String>`.
- `parse` tạo một object `Payment` cho dòng hiện tại.
- Chỉ giữ **một `currentKey`, `count` và `sum`**; gặp khóa mới thì ghi nhóm cũ.
- `BufferedWriter` ghi từng dòng tổng ra tệp tạm; không giữ toàn bộ kết quả.
- Khi gặp khóa **nhỏ hơn khóa trước**, báo lỗi thay vì im lặng tạo nhiều nhóm sai thứ tự.
- Output tạm chỉ được đổi sang tên cuối sau khi toàn bộ input xử lý thành công.
- Không cần một `Map` theo mọi tài khoản/cửa sổ, vì **đầu vào đã được sắp theo khóa**.

**Giới hạn của chương trình minh họa:** `BufferedReader.readLine` vẫn có thể giữ một dòng rất lớn; parser chỉ hỗ trợ CSV đơn giản; input phải đã dedup; không có checkpoint để tiếp tục giữa file; thao tác rename atomic phụ thuộc filesystem, và output ở môi trường production có thể cần manifest, fsync, kiểm tra digest và bảo đảm không có hai writer cùng công bố. `ATOMIC_MOVE` không thay thế chính sách **versioning/transaction** giữa nhiều tệp hoặc nhiều sink.

### 6.5. Trường hợp dữ liệu chưa sắp xếp

Nếu bản ghi tới theo thứ tự:

~~~text
A@10:00 -> 100000
B@10:00 -> 70000
A@10:00 -> 50000
~~~

Thuật toán ghi nhóm khi khóa đổi sẽ tạo **hai dòng riêng cho A@10:00** nếu bỏ kiểm tra thứ tự. Code ở trên **từ chối** dữ liệu này; nó không tự sort.

Các lựa chọn thay thế:

1. **Hash aggregate trong RAM** nếu số khóa phân biệt đủ nhỏ.
2. **External merge sort** theo khóa, rồi quét nhóm một lần như ví dụ.
3. **Hash partition** ra các tệp trung gian theo khóa, aggregate từng partition với giới hạn bộ nhớ và hợp nhất khi cần.
4. **State store** bên ngoài heap cho keyed aggregation liên tục.
5. **Hai giai đoạn local combine → shuffle/merge** khi xử lý phân tán.

Nếu một partition vẫn quá lớn, cần **chia tiếp, spill hoặc external sort**; không được coi hash partition là cam kết rằng mỗi partition chắc chắn vừa bộ nhớ.

## 7. Hash aggregation, external sort và phân hoạch

### 7.1. Hash aggregate: state tăng theo số khóa

Một pipeline có thể đọc từng sự kiện rồi cập nhật:

~~~text
for each payment p:
    key = (p.accountId, minute(p.eventTime))
    state[key].count += 1
    state[key].sum += p.amountVnd
~~~

Bộ nhớ gần \(O(K)\) nếu mỗi khóa chỉ giữ count và sum, với \(K\) là **số khóa phân biệt đang mở**. Nếu có 1.000 tài khoản và 60 cửa sổ/phút, \(K\) có thể tới 60.000; nếu mỗi sự kiện tạo khóa mới thì \(K\) có thể tiến gần \(N\).

Đây vẫn là **xử lý tăng dần** theo từng record, nhưng không phải **bộ nhớ hằng số**. Khi số khóa không giới hạn, cần giới hạn phạm vi, window retention, spill hoặc state store.

### 7.2. External merge sort

Khi input không được sắp:

1. Đọc **chunk** vừa ngân sách bộ nhớ.
2. Parse/validate và sort chunk theo khóa.
3. Ghi chunk đã sort thành một **run** trên đĩa.
4. Lặp tới hết input.
5. **K-way merge** các run với heap chỉ giữ bản ghi hiện tại từ mỗi run.
6. Ghi nhóm đã hoàn thành bằng thuật toán ở mục 6.

Thông thường, sort toàn tập có chi phí thời gian \(O(N\log N)\) xét theo số phép so sánh, thêm chi phí I/O đĩa; bộ nhớ có thể giới hạn theo **chunk và số run mở cùng lúc**. Nếu số run vượt giới hạn file descriptor/buffer, dùng **merge nhiều pha**.

**Chú ý:** việc tạo tệp trung gian và xóa sau hoàn thành cần kế hoạch dung lượng đĩa, retry và publish an toàn. Dữ liệu thô nhạy cảm trong spill cũng cần quyền truy cập/mã hóa/thời hạn lưu phù hợp.

### 7.3. Hash partition và partial aggregation

Một cách khác là tính `partition = stableHash(key) mod P` và đưa mọi bản ghi cùng khóa vào **cùng partition**. Sau đó aggregate từng partition, có thể dùng map nếu số khóa partition đủ nhỏ hoặc external sort nếu không.

Với xử lý phân tán, có thể gộp cục bộ trước:

~~~text
Worker 1:
    A@10:00 -> (count=2, sum=150000)

Worker 2:
    A@10:00 -> (count=1, sum=30000)

Merge theo khóa:
    A@10:00 -> (count=3, sum=180000)
~~~

Không công bố **hai tổng bộ phận** như hai tổng cuối cùng của cùng khóa. Phép merge của `count/sum` có thể kết hợp được khi cùng đơn vị và không có đóng góp bị lặp. Với **average**, merge `(sum,count)` rồi mới chia.

### 7.4. Nhóm nóng và lệch tải

Một tài khoản tạo 80% sự kiện có thể khiến một partition xử lý chậm, dù số partition còn lại nhàn rỗi. Thay đổi số partition không tự giải quyết một khóa nóng nếu tất cả dòng của khóa đó vẫn tập trung ở một worker.

Có thể dùng **local combine**, hai tầng aggregate hoặc chia theo subkey rồi merge cuối, nhưng phải giữ đúng **grain, ordering, idempotency và window semantics**. Ví dụ nếu trạng thái dedup theo eventId được tách không nhất quán, cùng sự kiện có thể bị cộng ở nhiều nhánh.

## 8. Không phải phép nào cũng giảm xuống một accumulator nhỏ

| Phép xử lý | Có thể xử lý tuần tự không? | State/tài nguyên cần chú ý |
| --- | --- | --- |
| Filter/normalize từng dòng | Có | Record hiện tại, parser/buffer |
| Count/sum toàn tập | Có | \(O(1)\) accumulator |
| Min/max toàn tập, append-only | Có | \(O(1)\) ngoài dữ liệu đầu vào |
| Average | Có | `sum + count` hoặc thuật toán online phù hợp |
| Group-by, một khóa | Có | \(O(K)\) nếu chưa sort; có thể quét từng nhóm khi đã sort |
| Group-by khóa ghép/window | Có | Cardinality của `(key, window)` |
| Exact distinct | Có thể nhận dần | Thường cần giữ tập giá trị/ID phân biệt, hoặc xử lý ngoài RAM |
| Bloom filter/approx distinct | Có, nếu được phép xấp xỉ | Sai số/false positive, phạm vi reset |
| Sort toàn tập | Không xuất được thứ tự cuối tùy ý ngay | Buffer, external sort, merge |
| Exact median/percentile | Có kỹ thuật online/stateful | Không mặc nhiên \(O(1)\) chính xác trên miền bất kỳ |
| Top-K đúng K phần tử append-only | Có | Min-heap \(O(K)\) |
| Top-K gồm tất cả hòa ranh giới | Có điều kiện | Output và ứng viên bằng ngưỡng có thể lớn hơn K nhiều |
| Hash join với bảng tham chiếu nhỏ | Có thể quét phía fact | Giữ/index phía dimension |
| Join hai stream | Có | State chờ hai phía, window/TTL |
| Dedup chính xác toàn lịch sử | Có thể nhận dần | Phải nhớ ID đã xử lý hoặc có kho bền vững |
| Cập nhật/xóa trong state | Có | Before image, revision, khả năng rút đóng góp |

**Phát biểu quan trọng:** “online” hay “streaming” **không đồng nghĩa** “bộ nhớ không đổi”. Một thuật toán có thể xử lý input từng phần tử nhưng vẫn tích lũy một tập `HashSet` lớn theo thời gian.

### 8.1. Top-K không cần sort mọi bản ghi

Nếu chỉ cần **đúng K bản ghi có giá trị lớn nhất** và có comparator tổng xác định, min-heap kích thước K có thể duyệt N dòng, thường với \(O(N\log K)\) thời gian và \(O(K)\) bộ nhớ cho heap.

Nhưng nếu yêu cầu **trả tất cả bản ghi bằng giá trị của người ở vị trí K**, output có thể lớn hơn K rất nhiều. Khi nguồn cho phép đọc lại, có thể tính ngưỡng K ở lượt một rồi quét lượt hai để **phát mọi bản ghi đạt ngưỡng**, không giữ tất cả trong heap.

Nếu điểm/các bản ghi **có thể bị cập nhật hoặc xóa**, min-heap chỉ chứa K mục hiện tại không đủ để tìm mục thay thế tốt nhất khi một mục bị xóa; cần state hỗ trợ nhiều ứng viên hoặc tái tính phạm vi.

### 8.2. Distinct chính xác và xấp xỉ

Đếm số `customerId` khác nhau bằng `HashSet` có bộ nhớ tăng theo số ID phân biệt. Nếu chỉ cần ước lượng cardinality, các cấu trúc như **HyperLogLog** có thể dùng bộ nhớ giới hạn với **sai số thống kê**, nhưng không trả lại danh sách ID và không được dùng như đếm chính xác khi hợp đồng yêu cầu tuyệt đối.

**Bloom filter** trả lời câu hỏi “có thể đã thấy ID này hay chưa” với khả năng **false positive** (khẳng định có thể đã thấy dù thực tế chưa), nên **không nên thay thế dedup chính xác cho khoản thu tài chính** nếu false positive khiến bỏ mất sự kiện hợp lệ.

Chọn xấp xỉ phải ghi rõ **sai số, tỷ lệ false positive, kích thước, cách hợp nhất và điều kiện reset**, đồng thời xác nhận nghiệp vụ chấp nhận được.

## 9. Java Stream API: lazy không có nghĩa memory-bounded

### 9.1. Những phép thường dùng ít trạng thái liên phần tử

Các phép như `map`, `filter`, `peek` (khi dùng quan sát đúng cách) và một số `flatMap` có thể chạy từng phần tử. `Files.lines(path)` cũng cung cấp nguồn dòng **lười**; bản thân nó không có nghĩa nạp toàn file.

~~~java
try (var lines = java.nio.file.Files.lines(path)) {
    long validLines = lines
        .filter(line -> !line.isBlank())
        .count();
}
~~~

Đây là đoạn minh họa có `path`, không phải chương trình độc lập. `count` là terminal reduction với bộ đếm, không cần `toList`. Cần **đóng stream** như trong try-with-resources.

### 9.2. Những phép có thể tích lũy nhiều dữ liệu

~~~java
// Có thể giữ toàn bộ kết quả.
var all = lines.toList();

// Sắp xếp toàn tập thường cần giữ nhiều dữ liệu.
var sorted = lines.sorted().toList();

// Distinct thường giữ set giá trị đã thấy.
var unique = lines.distinct().count();

// groupingBy mặc định tạo list cho mỗi khóa.
var groups = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));
~~~

Các dòng trên chỉ **minh họa độc lập**, không dùng cùng một stream `lines` đã bị tiêu thụ: Java Stream là nguồn một-lần, gọi hai terminal operation trên cùng instance sẽ lỗi. Vấn đề cần rút ra là **nguồn lazy không vô hiệu hóa bộ nhớ của thao tác downstream**.

`Collectors.groupingBy(key, counting())` hoặc `toMap(key, value, merge)` giảm bộ nhớ so với `groupingBy(key)` giữ list, nhưng vẫn giữ một mục cho mỗi khóa phân biệt. `sorted` trên file rất lớn phải được thay bằng **external sort** hoặc công cụ có spill/state backend rõ ràng.

### 9.3. Parallel stream và trạng thái chia sẻ

Không viết `parallelStream().forEach(x -> sharedHashMap.put(...))` rồi kỳ vọng kết quả đúng khi nhiều thread cập nhật cùng map. Bộ tổng hợp song song cần **collector với đặc tính phù hợp**, phép combine hợp lệ và trạng thái được phân chia/an toàn; với join/stateful streaming, chọn engine hỗ trợ keyed state và checkpoint.

Ngay cả khi parallelism cải thiện throughput, **nhiều buffer/task đồng thời có thể tăng peak memory**. Cần benchmark heap/RSS và số worker thực tế thay vì tăng thread không giới hạn.

## 10. Batch, micro-batch và streaming liên tục

### 10.1. Batch theo tệp lớn

Với batch, ta thường có **tập dữ liệu hữu hạn** và mốc kết thúc rõ. Có thể:

- Quét tuần tự rồi aggregate nhỏ.
- Sort ngoài bộ nhớ để gộp nhóm chính xác.
- Partition tệp rồi xử lý từng phần với merge.
- Ghi output tạm, kiểm tra manifest/count/sum rồi publish.
- Khi thất bại, chạy lại từ immutable snapshot theo run ID.

Nếu batch đã ghi một nửa output rồi chết, không được coi file đó là kết quả cuối. Thiết kế **staging → validation → publish** giúp tránh công bố dữ liệu chưa hoàn thành; với nhiều file/partition cần một **manifest/commit marker** nhất quán, không chỉ rename một tệp.

### 10.2. Micro-batch

Với micro-batch, dữ liệu của một nhóm có thể rải trên nhiều lô:

~~~text
batch-001: A@10:00 += 100000
batch-002: A@10:00 += 50000
batch-003: replay batch-002
~~~

Không thể coi tổng mỗi micro-batch là tổng cuối của nhóm mà không **merge state xuyên batch**. Khi batch bị replay, phải có batch ID/offset/idempotency để không cộng thêm một lần.

Giới hạn batch size giúp hạn chế lượng bản ghi **đang xử lý**, nhưng state xuyên batch và số batch **đang đợi ghi** vẫn phải có cận hoặc backend phù hợp.

### 10.3. Streaming: không biết khi nào input kết thúc

Trong một stream chạy liên tục, state theo `(accountId, minuteStartUtc)` có thể tăng theo:

- Số tài khoản đang hoạt động.
- Số cửa sổ còn được giữ.
- Sự kiện đến muộn.
- ID dedup còn trong retention.
- Bản ghi hai phía đang chờ join.

Cần định nghĩa **event time, window, watermark, allowed lateness, state retention/TTL và output correction**. Nếu chỉ dùng `processedAt` thay vì `eventTime`, sự kiện đến muộn có thể bị gán vào phút sai.

**Watermark không chứng minh tuyệt đối mọi sự kiện cũ đã tới.** Khi evict state, phải có chính sách đối với dữ liệu đến sau: sửa output, đưa vào backfill/quarantine hay loại theo hợp đồng đã công bố. Tránh mô tả TTL như một bảo đảm nghiệp vụ tự động.

### 10.4. Xử lý phân tán

Trong hệ phân tán, mỗi worker có thể aggregate **cục bộ**, sau đó shuffle/merge trạng thái theo khóa. Cần bảo đảm:

1. Cùng một khóa logic có **một kết quả cuối nhất quán**, dù có nhiều partial aggregates.
2. Phép merge phù hợp với **kiểu state**; average cần `(sum,count)`.
3. Một thay đổi UPDATE chuyển khóa cần **rút đóng góp cũ và thêm vào nhóm mới**.
4. **Checkpoint và source progress** được khôi phục nhất quán khi worker fail/rebalance.
5. **Hot key/skew** không làm một worker hoặc sink quá tải không kiểm soát.
6. Bộ nhớ được theo dõi trên **từng worker**, không chỉ tổng cluster.

Không nên gọi một `java.util.stream.Stream` trên `List` là “distributed streaming”: nó không cung cấp watermark, state backend, transactional sink hay rescaling.

## 11. Backpressure: giới hạn dữ liệu đang bay

Ngay cả khi mỗi phép biến đổi chỉ dùng state nhỏ, pipeline vẫn có thể đầy RAM nếu **producer nhanh hơn consumer**.

Giả sử nguồn tạo 12.000 bản ghi/giây, sink chỉ ghi được 9.000 bản ghi/giây. Backlog tăng khoảng:

\[
12000-9000=3000\ \text{bản ghi/giây}.
\]

Sau một phút là **180.000 bản ghi chờ** nếu không có điều tiết. Nếu mỗi bản ghi chiếm trung bình 1 KiB payload, riêng payload chờ đã xấp xỉ **176 MiB**; object overhead và các buffer còn chưa tính.

### 11.1. Bộ đệm có giới hạn

Một ví dụ queue giữa hai stage:

~~~java
java.util.concurrent.BlockingQueue<Payment> queue =
    new java.util.concurrent.ArrayBlockingQueue<>(2000);

// Producer: có thể bị chặn khi queue đầy.
queue.put(payment);

// Consumer: chờ đến khi có phần tử.
Payment next = queue.take();
~~~

Đoạn mã này chỉ minh họa khi đã có `Payment`, xử lý interruption, shutdown, retry, nhiều thread và record size vẫn cần thiết kế riêng. Queue giới hạn **số phần tử**, không giới hạn byte khi một bản ghi có thể cực lớn.

### 11.2. Phương án điều tiết

- **Pull-based:** chỉ đọc nguồn tiếp khi downstream có khả năng xử lý.
- **Bounded queue:** chặn hoặc chậm producer thay vì tích lũy vô hạn trong heap.
- **Batch size và in-flight limit:** giới hạn đồng thời, số request lookup, số writer.
- **Durable broker/spool:** giữ backlog trên đĩa/hạ tầng phù hợp khi nguồn không thể pause.
- **Scale-out có kiểm chứng:** thêm consumer khi partition/state cho phép, vẫn chú ý hot key và sink bottleneck.
- **Admission control/dead-letter theo hợp đồng:** bản ghi sai có thể cách ly; không được im lặng bỏ bản ghi tài chính hợp lệ chỉ vì đầy hàng đợi.

Chỉ đo `average throughput` là chưa đủ; cần **p95/p99 latency, queue depth, lag, state size, RSS, GC, lỗi retry và thời gian phục hồi**.

## 12. Dedup, UPDATE/DELETE và lưu trạng thái ít nhưng đủ

### 12.1. Xử lý một lượt không tự chống phát lại

Trong ví dụ tệp mục 6, mỗi dòng được cộng một lần **theo vị trí vật lý trong file**. Nếu `P2` xuất hiện hai lần do retry, kết quả sẽ cộng hai lần. Thuật toán dùng một accumulator không có khả năng phát hiện điều đó.

Cần quyết định:

- Dữ liệu nguồn là **snapshot đã dedup** hay event log có thể phát lại?
- Khóa sự kiện là `eventId`, còn khóa trạng thái nghiệp vụ có thể là `paymentId + revision`?
- Trong bao lâu một ID phải được nhớ để ngăn duplicate?
- Nếu cần dedup chính xác qua hàng tỷ ID, có kho/partition/sort nào ngoài RAM?
- Nếu cùng ID nhưng payload mâu thuẫn, có báo lỗi thay vì lặng lẽ bỏ?

Không nên thay dedup chính xác bằng Bloom filter rồi coi false positive là chấp nhận được nếu có thể làm rơi khoản thu hợp lệ.

### 12.2. Cập nhật thay thế cần rút đóng góp cũ

Nếu một khoản thu P2 ban đầu là 50000 VND, sau sửa thành 80000 VND, có hai lựa chọn:

- Quét **snapshot mới** đã chốt rồi tính lại, không giữ lịch sử ở bước tổng.
- Duy trì **state theo paymentId**; khi nhận revision mới, rút 50000 rồi cộng 80000, cùng cơ chế dedup/version/transaction.

Tính sai:

~~~text
old sum = 150000
UPDATE P2 afterAmount = 80000
Sai: new sum = 150000 + 80000 = 230000
Đúng: new sum = 150000 - 50000 + 80000 = 180000
~~~

Nếu UPDATE đổi `accountId` hoặc `eventTime`, cần rút khỏi **khóa cũ** và thêm vào **khóa mới**. Nếu hệ thống chỉ giữ aggregate theo khóa mà không giữ đóng góp theo paymentId hoặc before image, không thể luôn sửa chính xác mà không đọc lại nguồn.

### 12.3. Trạng thái nhỏ có thể không đủ cho phép không đảo ngược

Với `MIN`, nếu đã giữ min=3 trong nhóm [3,5,8] rồi DELETE bản ghi 3, không thể suy ra min mới là 5 chỉ từ min cũ và thao tác DELETE. Cần multiset/index, ứng viên còn lại hoặc **recompute nhóm**.

Tương tự, Top-K thay đổi/xóa hoặc exact distinct có thể cần trạng thái lớn hơn accumulator count/sum. Khi giới hạn RAM, một chiến lược hợp lý là **tính tăng dần những phần dễ cập nhật**, còn **recompute các nhóm/partition khó** theo nguồn có thẩm quyền.

## 13. Checkpoint, replay và công bố đầu ra

### 13.1. Khi nào có thể đọc lại từ đầu?

Nếu job batch đọc một immutable snapshot và chỉ xuất một tệp versioned, cách phục hồi đơn giản có thể là **xóa staging file chưa công bố và chạy lại cả snapshot**. Không nhất thiết phải checkpoint sau mỗi dòng.

Với tệp 80 GiB và thời gian xử lý dài, có thể cần checkpoint để tiết kiệm thời gian retry. Nhưng checkpoint một chương trình chỉ giữ một accumulator **không đơn giản chỉ lưu sum**:

- Cần vị trí đọc **đáng tin cậy** (offset, file fingerprint/version, decoder state).
- Cần khóa nhóm hiện tại, count và sum, phiên bản code/rule.
- Cần vị trí output đã ghi và cách **truncate/rollback hoặc ghi idempotent**.
- Nếu nguồn đổi giữa chừng, vị trí đọc cũ có thể không còn đúng.

Nếu lưu state nhưng đã ghi kết quả nhóm ra output mà checkpoint chưa xác nhận, replay có thể **ghi trùng nhóm**. Cần checkpoint/commit và cơ chế publish nhất quán.

### 13.2. Exactly-once là thuộc tính toàn chuỗi

Một bộ xử lý có state backend và checkpoint chưa chắc bảo đảm API hoặc database sink nhận kết quả **đúng một lần**. Phải làm rõ:

~~~text
Source position / snapshot version
    + processing state
    + dedup/change IDs
    + output version / commit
    = ranh giới có thể khôi phục nhất quán
~~~

Một lựa chọn là ghi kết quả dưới **khóa đầu ra ổn định**, ví dụ `(accountId, minuteStartUtc, reportVersion)` và dùng upsert/snapshot replacement thay vì append vô điều kiện. Khi engine gửi lại cùng kết quả sau crash, sink không tạo hai bản tổng độc lập.

Nếu output là **delta** cần cộng, idempotency phải ở cấp **change/delta ID**; consumer không được cộng lại một delta do retry. Nếu output là **giá trị tổng mới**, consumer phải **thay thế**, không cộng tổng mới vào tổng cũ.

### 13.3. Dữ liệu đến muộn và revision

Với window theo event time, một bản ghi xảy ra lúc 10:00 có thể tới lúc 10:03. Nếu window 10:00 đã công bố, cần:

1. Kiểm tra chính sách allowed lateness hoặc correction.
2. Khôi phục/tìm state đủ để cập nhật nhóm cũ.
3. Phát **output revision** hoặc adjustment rõ ngữ nghĩa.
4. Giữ lineage, version và dấu vết để downstream biết bản cũ đã bị thay thế.
5. Đối soát tổng theo khóa, không chỉ tổng tất cả thời gian.

Không nên lặng lẽ phân sự kiện muộn vào phút xử lý để tránh phải lưu state: cách đó **đổi ý nghĩa báo cáo**.

## 14. Chọn chiến lược theo bài toán

| Yêu cầu | Thuật toán/kiến trúc gợi ý | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Tổng mọi số tiền trên file lớn | Quét một lần, `long`/`BigDecimal` accumulator | Count, total, overflow, currency |
| Tổng theo khóa, K nhỏ | Hash aggregate map trạng thái nhỏ | Cardinality, memory budget, count/sum |
| Tổng theo khóa, input đã sort | Quét theo nhóm, flush khi khóa đổi | Thứ tự khóa, nhóm cuối, record dài |
| Tổng theo khóa, input chưa sort và K lớn | External sort hoặc partition/spill | Disk budget, merge, mất/nhân hàng |
| Top-K đúng K append-only | Min-heap kích thước K | Comparator ổn định, tie policy |
| Distinct exact với ID rất nhiều | External sort, partition hoặc state store | Dedup horizon, ID conflict |
| Join fact lớn, dimension nhỏ | Giữ dimension map, quét fact | Uniqueness, reference version |
| Join hai bảng lớn | Sort-merge/partitioned hash join | Cardinality, skew, memory/I/O |
| Window streaming | Keyed/window state có TTL/checkpoint | Event time, late/correction |
| Incremental UPDATE/DELETE | Before/after, state theo business key | Revision, retract, replay |
| Độ chính xác không cần tuyệt đối | Sketch xấp xỉ đã được phê duyệt | Sai số, bias, false positive |
| Nguồn không thể tạm dừng, sink chậm | Broker bền vững, in-flight limit | Backpressure, lag, disk capacity |

**Không có “một thuật toán incremental” phù hợp mọi phép toán.** Cần chọn thiết kế dựa trên **grain, thứ tự đầu vào, tính chính xác, loại thay đổi, kích thước state và khả năng phát lại**.

## 15. Kiểm thử và đối soát

### 15.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Năm khoản thu mẫu đã sort | 4 nhóm, count=5, total=290000 | Sai khóa hoặc mất bản ghi |
| Nhóm cuối chỉ có một dòng | Nhóm vẫn được flush khi EOF | Quên ghi nhóm cuối |
| Hai bản ghi cùng account và phút | Sum/count được gộp | Viết một dòng output mỗi input |
| A@10:00 xuất hiện sau B@10:00 | Báo input không sort | Xuất hai tổng A@10:00 sai |
| Timestamp cùng phút nhưng khác giây | Cùng minuteStartUtc | Group theo toàn timestamp |
| Cùng instant có offset khác nhau | Cùng nhóm UTC nếu hợp đồng cho phép | So chuỗi thời gian thay vì Instant |
| CSV có quoted commas | Parser đơn giản phải từ chối/đổi parser | Chia sai cột |
| Dòng rất dài | Bị giới hạn theo chính sách | `readLine` cấp phát vô hạn |
| Số tiền âm/0 ngoài hợp đồng | Báo lỗi, không mặc định | Tổng sai hoặc âm |
| Tổng vượt `Long.MAX_VALUE` | Báo overflow | Wrap số nguyên |
| Input rất lớn hơn heap | Peak memory nằm trong budget | `toList` hoặc map state tăng mãi |
| K gần N | Spill/partition/state store | Tin rằng groupingBy luôn nhỏ |
| Duplicate eventId | Loại trùng ở upstream hoặc phát hiện theo thiết kế | Cộng hai lần |
| UPDATE/DELETE | Rút cũ, thêm mới hoặc full recompute | Cộng after image như INSERT |
| Producer nhanh hơn consumer | Queue giới hạn, backpressure hoạt động | Tích lũy RAM vô hạn |
| Crash trước publish | Output cũ nguyên vẹn, staging dọn/khôi phục | Công bố file dở |
| Replay từ checkpoint | Không mất/nhân bản nhóm | Offset/state/output lệch |
| Window nhận sự kiện muộn | Correction/late policy đúng | Gán theo giờ xử lý |
| Parallelism tăng | Kết quả đúng và memory peak được đo | Race, nhiều buffer vượt budget |

### 15.2. Bất biến chính

**Bất biến 1 — Bảo toàn count.** Với đầu vào là **năm khoản thu hợp lệ, đã dedup**, tổng count nhóm phải bằng 5.

**Bất biến 2 — Bảo toàn sum.** Với cùng đơn vị, không có filter hoặc chỉnh sửa khác:

\[
\sum_{\text{input}} amountVnd
=\sum_{\text{groups}} totalVnd
=290000.
\]

**Bất biến 3 — Một kết quả mỗi khóa.** Với thuật toán sorted scan, mỗi `(accountId, minuteStartUtc)` chỉ được phát **một kết quả cuối** trong một output version; dữ liệu không sort phải bị phát hiện.

**Bất biến 4 — Kết quả không phụ thuộc kích thước chunk.** Với cùng snapshot, hợp đồng và cách merge đúng, dùng buffer 100 dòng hay 10.000 dòng phải cho cùng count/sum, dù hiệu năng thay đổi.

**Bất biến 5 — Không cộng trùng khi replay.** Một event đã có hiệu ứng không được đóng góp lần hai, nếu hợp đồng nguồn cho phép phát lại; cần dedup hoặc sink idempotent phù hợp.

**Bất biến 6 — Đúng grain và thời gian.** Nhóm A/10:00 khác A/10:01; timestamp được chuẩn hóa đúng UTC trước khi tạo khóa.

**Bất biến 7 — Cận tài nguyên được đo.** Kiểm thử với input lớn hơn heap phải xác nhận **RSS/heap/queue/state/disk** nằm trong giới hạn đã thiết kế. Một bài test chỉ có 100 dòng không chứng minh memory-bounded behavior.

**Bất biến 8 — Chỉ publish kết quả đã xác minh.** Khi parse lỗi, thiếu đĩa hoặc crash, consumer không được coi staging file là output đã hoàn tất.

### 15.3. Số liệu đối soát ví dụ

~~~text
Input hợp lệ:
    P1 A@10:00 100000
    P2 A@10:00  50000
    P4 A@10:01  30000
    P3 B@10:00  70000
    P5 B@10:01  40000

Output:
    A@10:00 -> count 2, sum 150000
    A@10:01 -> count 1, sum  30000
    B@10:00 -> count 1, sum  70000
    B@10:01 -> count 1, sum  40000

Total:
    count = 2+1+1+1 = 5
    sum   = 150000+30000+70000+40000
          = 290000 VND

Trạng thái chính của sorted scan:
    currentKey, currentCount, currentSum
    không có List chứa mọi event
    không có Map chứa mọi group
~~~

### 15.4. Các metric vận hành

Nên theo dõi:

- **Input:** records/bytes đọc, records sai schema, độ dài record cực đại, tốc độ đọc.
- **Thuật toán:** số nhóm, cardinality hiện hành, spill bytes/runs, thời gian sort/merge, lệch tải khóa.
- **Bộ nhớ:** heap live/peak, RSS, GC pause, direct memory, state size, checkpoint bytes.
- **Điều tiết:** input/output rate, queue depth, in-flight count, consumer lag, p95/p99 latency.
- **Đúng đắn:** duplicate IDs, late events, sum/count trước–sau, mismatch theo khóa, retry/replay.
- **Công bố:** run ID, source snapshot/checksum, rule/schema version, staging/final status, publish latency.

Dữ liệu tài chính hoặc thông tin cá nhân trong staging/spill/log phải được bảo vệ theo quyền truy cập và chính sách lưu giữ; **không cần ghi nguyên payload** để chứng minh accumulator đã chạy đúng.

## 16. Bài tập vận dụng

**Bài 1 — Bộ nhớ hằng số.** Bạn chỉ cần tổng của 200 triệu số nguyên. Có cần đọc tất cả vào `List<Long>` không?

**Đáp án:** Không. Duyệt nguồn tuần tự, giữ một accumulator phù hợp và kiểm tra overflow; bộ nhớ cho tổng là gần \(O(1)\) ngoài buffer và bản ghi hiện tại.

**Bài 2 — Nhiều khóa.** Nguồn có 200 triệu dòng nhưng mỗi dòng dùng một khóa khác nhau. `groupingBy(key, counting())` có bảo đảm heap nhỏ không?

**Đáp án:** Không. Nó có thể giữ khoảng 200 triệu mục state. Cần external sort, partition/spill, state backend hoặc thay đổi phạm vi bài toán.

**Bài 3 — Thứ tự nguồn.** Tệp có khóa [A, B, A]. Vì sao thuật toán flush nhóm khi khóa đổi không đủ nếu bỏ kiểm tra?

**Đáp án:** Nó xuất hai nhóm A riêng biệt, khiến output không còn một dòng cuối cho mỗi khóa. Cần sort đúng khóa trước, hoặc dùng hash aggregate/merge các kết quả bộ phận.

**Bài 4 — UPDATE.** Tổng cũ 150000, một payment thay đổi 50000 → 80000. Nếu dùng incremental recomputation, tổng đúng là bao nhiêu?

**Đáp án:** \(150000-50000+80000=180000\). Phải có before image hoặc trạng thái cũ đáng tin, không cộng after image như sự kiện mới.

**Bài 5 — Trung bình phân tán.** Worker 1 có `sum=300,count=2`, worker 2 có `sum=100,count=1`. Trung bình cuối là bao nhiêu?

**Đáp án:** \((300+100)/(2+1)=133{,}333\ldots\), không phải trung bình hai average của worker.

**Bài 6 — Distinct.** Dùng Bloom filter để bỏ bản ghi có vẻ trùng trong một báo cáo tiền thu chính xác có rủi ro gì?

**Đáp án:** False positive có thể khiến bỏ bản ghi **chưa từng thấy**, dẫn đến thiếu khoản thu. Dùng dedup chính xác hoặc cơ chế bền vững khác nếu nghiệp vụ không chấp nhận sai số.

**Bài 7 — Streaming window.** Event phát sinh 10:00 nhưng nhận 10:03. Vì sao không được tự gắn vào phút 10:03 khi báo cáo theo event time?

**Đáp án:** Vì làm đổi grain thời gian và sai kết quả phút 10:00. Cần chính sách late event/correction và state hoặc backfill phù hợp.

**Bài 8 — Backpressure.** Producer tạo 12.000 record/giây, consumer chỉ xử lý 9.000. Sau 60 giây backlog tăng khoảng bao nhiêu nếu không điều tiết?

**Đáp án:** Khoảng \(3000\times60=180000\) record. Cần queue có giới hạn, giảm tốc nguồn hoặc broker bền vững và theo dõi byte/record.

**Bài 9 — Top-K có đồng hạng.** Yêu cầu Top 10 nhưng tất cả 50.000 người có cùng điểm ở vị trí thứ 10. Heap K=10 có đủ để xuất toàn bộ người đồng hạng không?

**Đáp án:** Không. Có thể cần xác định ngưỡng ở lượt đầu và quét lại nguồn để ghi mọi người đạt ngưỡng, hoặc giữ ứng viên trong state/đĩa.

**Bài 10 — Crash khi ghi file.** Job đã ghi 80% output rồi parser gặp record sai. Vì sao staging file không nên được coi là báo cáo hoàn tất?

**Đáp án:** Vì 20% còn lại chưa xử lý và các nhóm cuối chưa chắc đã flush. Chỉ publish sau khi xử lý, đóng file, kiểm tra đối soát và commit thành công.

**Bài 11 — Lựa chọn chiến lược.** Dữ liệu chưa sort, có vài triệu khóa và chỉ 256 MiB heap. Nên gọi `Files.lines(...).collect(groupingBy(...))` không?

**Đáp án:** Không nên nếu cardinality vượt budget. Cân nhắc external sort + group scan, hash partition/spill hoặc state store phù hợp; kiểm tra disk, file descriptors, memory và các nhóm nóng.

**Bài 12 — Khởi động lại.** Sau checkpoint, nguồn gửi lại một đoạn đã xử lý và sink có kết quả cũ. Điều gì phải nhất quán để tránh cộng trùng?

**Đáp án:** Source position/snapshot version, accumulator/keyed state, dedup/replay progress và output commit hoặc idempotent key. Checkpoint chỉ lưu `sum` trong RAM không đủ bảo đảm end-to-end.

---

**Ghi nhớ:** **Xử lý tăng dần để tránh giữ toàn bộ đầu vào** là thay việc tích trữ bản ghi bằng **duyệt tuần tự + trạng thái tối thiểu + xuất kết quả đúng lúc**. Với count/sum toàn tập có thể gần \(O(1)\) bộ nhớ; với group-by chưa sắp là \(O(K)\) state; với exact distinct, sort, join, Top-K có đồng hạng hoặc streaming window, cần thêm **sort ngoài bộ nhớ, phân hoạch, state store hoặc cơ chế phát lại**. Thiết kế đúng phải xét **ngữ nghĩa đầu vào, khóa, độ chính xác, bộ nhớ/RSS, backpressure, checkpoint và đối soát**, không chỉ việc code có sử dụng `Stream` hay đọc từng dòng.
