# Lưu ảnh chụp trạng thái để phục vụ khôi phục

Một pipeline xử lý dữ liệu không phải lúc nào cũng có thể bắt đầu lại từ đầu sau sự cố. Hãy tưởng tượng một consumer đã đọc hàng triệu sự kiện bán hàng, chuẩn hóa mã danh mục, lọc bản ghi lỗi, khử trùng lặp và cộng doanh thu theo khách hàng. Nếu tiến trình bị dừng, các giá trị tổng hợp trong bộ nhớ biến mất. Khởi chạy lại mà **không có trạng thái đã lưu** có thể mất kết quả; đọc lại dữ liệu mà **không có ranh giới tiến độ phù hợp** có thể làm cộng doanh thu hai lần.

**Ảnh chụp trạng thái (state snapshot)** là bản biểu diễn trạng thái xử lý tại một thời điểm logic được xác định, dùng để khôi phục công việc thay vì tính lại mọi thứ từ đầu. Để hữu ích, snapshot phải **nhất quán**, **được lưu bền vững**, **có thể đọc lại**, và phải gắn được với **tiến độ nguồn** cùng các tác dụng phụ đã thực hiện ở đầu ra.

Bài học thuộc chương **Trạng thái xử lý** của module **DATA_PROCESSING**. Nội dung áp dụng cho các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời liên hệ batch, streaming, xử lý phân tán, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả. Trọng tâm không chỉ là cách ghi một file snapshot, mà là cách thiết kế **ranh giới khôi phục đúng nghiệp vụ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state đang chạy**, **snapshot**, **checkpoint**, **savepoint**, **changelog** và **backup**.
2. Xác định chính xác những gì cần lưu: accumulator, khóa đã dedup, state của join/window, timer, watermark và tiến độ từng nguồn.
3. Giải thích tại sao phải chụp **state và offset/position** trên cùng một ranh giới nhất quán.
4. Lưu và đọc snapshot trong Java bằng định dạng có phiên bản, checksum và cơ chế xuất bản file nguyên tử khi hệ thống hỗ trợ.
5. Thiết kế các bước khôi phục, replay, xử lý kết quả sink và chuyển đổi schema khi phiên bản phần mềm thay đổi.
6. So sánh snapshot toàn phần, incremental snapshot, changelog, checkpoint đồng bộ và bất đồng bộ.
7. Xây dựng bài kiểm thử crash/restart, hỏng snapshot, state quá lớn, sự kiện đến muộn và thay đổi số worker.

## 2. State nào cần được bảo vệ?

Trong một job DATA_PROCESSING, **trạng thái** là dữ liệu được giữ lại để ảnh hưởng đến việc xử lý các bản ghi tiếp theo. Không phải mọi biến cục bộ đều phải ghi xuống snapshot.

| Công đoạn | State có thể tồn tại | Hậu quả nếu mất khi khôi phục |
|---|---|---|
| Chuẩn hóa/biến đổi thuần | Thường không cần state cho mỗi bản ghi | Có thể tính lại nếu giữ đầu vào và phiên bản quy tắc |
| Khử trùng lặp | Tập `eventId` đã thấy theo khóa/cửa sổ/TTL | Bản gửi lại có thể được nhận như sự kiện mới |
| Tổng hợp | `count`, `sum`, `min`, `max`, trạng thái trung gian | Mất subtotal, cộng sai khi replay |
| Join hai luồng | Bản ghi đang chờ phía còn lại, chỉ mục theo khóa | Mất match hợp lệ hoặc phát lại match trùng |
| Cửa sổ thời gian | Accumulator theo cửa sổ, timer, trạng thái đã phát kết quả | Bỏ late event hoặc phát lại kết quả không đúng |
| Tra cứu reference có phiên bản | Snapshot/version mapping hoặc dấu vết phiên bản | Chạy lại dữ liệu cũ bằng mapping mới |
| Nguồn đọc | Offset/sequence/cursor/checkpoint position ở mỗi partition | Đọc lại quá ít hoặc quá nhiều |
| Đầu ra | Transaction ID, trạng thái commit, idempotency key nếu cần | Có thể ghi trùng hoặc bỏ mất kết quả |

Trong Java, `HashMap` và `HashSet` là những cách giữ state khi chương trình đang chạy, nhưng bản thân chúng **không phải checkpoint bền vững**. Cần serialization, nơi lưu phù hợp và quy tắc xác định phiên bản nhất quán để biến chúng thành dữ liệu có thể khôi phục.

### Ví dụ có tính nghiệp vụ

Một job cộng doanh thu theo mã danh mục:

```text
Đã đọc offset 0: PHONE +1.200
Đã đọc offset 1: PHONE + 800
Đã đọc offset 2: LAPTOP +2.500

State trong RAM:
  totals = {PHONE=2.000, LAPTOP=2.500}
  nextOffset = 3
```

Snapshot đúng tại ranh giới này chứa **cả** `totals` và `nextOffset = 3`. Khi khởi động lại, nguồn đọc từ offset 3, chứ không đọc lại offset 0 rồi cộng thêm vào tổng đã khôi phục.

Lưu mỗi `totals` nhưng không lưu offset sẽ làm mất quan hệ giữa dữ liệu và tiến độ. Ngược lại, lưu `nextOffset = 3` trong khi state mới chỉ cộng đến offset 1 sẽ làm bỏ sót doanh thu của offset 2.

## 3. Snapshot, checkpoint và những khái niệm liên quan

| Khái niệm | Vai trò | Điều cần lưu ý |
|---|---|---|
| **State** | Dữ liệu đang giữ để tiếp tục xử lý | Có thể nằm trong RAM, local disk hoặc state backend |
| **Snapshot** | Bản sao trạng thái tại một thời điểm logic | Không tự bảo đảm liên kết với source/sink |
| **Checkpoint** | Mốc khôi phục nhất quán của job, thường bao gồm state và vị trí nguồn | Có thể do framework điều phối nhiều operator/worker |
| **Savepoint** | Mốc lưu được điều khiển/chủ động, thường dùng nâng cấp hoặc di chuyển job tùy framework | Quy tắc tương thích và vòng đời khác checkpoint tự động |
| **Changelog/WAL** | Nhật ký các cập nhật trạng thái, có thể replay từ mốc đã biết | Cần thứ tự, khả năng phát lại và chính sách giữ log |
| **Backup** | Bản sao dữ liệu phục vụ khôi phục dài hạn/thảm họa | Không mặc định là một checkpoint xử lý nhất quán |

Không nên gọi bất kỳ file được ghi từ `HashMap` là “đảm bảo exactly-once”. Tính đúng đầu cuối phụ thuộc **state, nguồn, sink, giao dịch và cơ chế xác nhận tiến độ**, không chỉ snapshot.

### Ranh giới nhất quán là gì?

Nếu job xử lý một partition theo thứ tự, trạng thái sau bản ghi `n` tương ứng với “đã tiêu thụ hết các bản ghi trước `nextOffset = n + 1`”. Một ảnh chụp nhất quán phải đại diện **cùng một prefix dữ liệu**:

```text
Đầu vào:   e0 ---> e1 ---> e2 ---> e3 ---> e4
                          |
                     SNAPSHOT C1

Snapshot C1:
  state đã tính xong e0, e1, e2
  nextOffset = 3
```

Khi worker có nhiều thread hoặc nhiều nguồn, không thể chỉ chụp map rồi chụp offset ở hai thời điểm ngẫu nhiên. Ví dụ: thread A đang cập nhật tổng khi thread B đọc offset và ghi file; snapshot có thể chứa tổng của e3 nhưng offset vẫn 3. Sau khôi phục, e3 được xử lý lại và cộng hai lần.

## 4. Dữ liệu cần có trong một snapshot có thể khôi phục

Một schema snapshot hữu ích nên mô tả:

| Trường hoặc nhóm thông tin | Ví dụ | Mục đích |
|---|---|---|
| `formatVersion` | 1 | Biết cách giải mã và nâng cấp định dạng |
| `jobId` / `operatorId` | `sales-aggregate / category-sum` | Không khôi phục nhầm trạng thái của job khác |
| `checkpointId` / `epoch` | 42 | Phân biệt các thế hệ snapshot |
| `sourcePositions` | `{partition-0: 1001, partition-1: 882}` | Bắt đầu đọc tiếp ở từng nguồn/partition |
| `state` | Tổng tiền theo danh mục; ID dedup; pending join | Phục hồi kết quả đã tích lũy |
| `eventTimeProgress` | Watermark/timer cần thiết | Phục hồi xử lý cửa sổ và late event đúng |
| `schemaVersion` / `ruleVersion` | `aggregate-v2 / mapping-v5` | Tái lập và hỗ trợ migration |
| `integrity` | Checksum/hash; kích thước payload | Phát hiện một số trường hợp file hỏng/ghi thiếu |
| `createdAt` | Thời điểm hệ thống ghi | Quan sát; **không** dùng thay offset logic |

Không phải mỗi hệ thống đều cần lưu một bản đầy đủ tất cả trường trong **một file**. Framework streaming có thể chia state theo operator và partition, rồi lưu manifest checkpoint ở một nơi chung. Điều quan trọng là mọi phần thuộc **cùng một mốc khôi phục có ý nghĩa logic**.

### State cửa sổ và khử trùng lặp

Một cửa sổ có thể cần lưu:

```text
(windowStart, categoryCode) -> {sumCents, count}
(windowStart, sourceSystem, eventId) -> alreadySeen
window timers / expiration schedule
watermark hoặc tiến độ thời gian mà framework yêu cầu
```

Nếu chỉ lưu `sumCents` nhưng bỏ tập khóa đã dedup, replay có thể cộng một sự kiện trùng vào tổng. Nếu chỉ lưu state cửa sổ nhưng quên timer, các cửa sổ có thể không được chốt/dọn đúng thời điểm. Nếu làm sạch state đã hết hạn, cần đảm bảo điểm hết hạn được tính lại nhất quán từ event time, watermark và chính sách lateness.

## 5. Những bảo đảm mong muốn trước khi ghi snapshot

Một ảnh chụp có thể được thiết kế theo các mức bảo đảm khác nhau:

1. **Nhất quán logic:** state và tiến độ nguồn cùng một mốc xử lý; không có một phần record được áp dụng nửa chừng.
2. **Bền vững:** dữ liệu snapshot không chỉ nằm trong bộ đệm RAM; đáp ứng chính sách lưu trữ và xác nhận ghi đã cam kết.
3. **Nguyên tử ở điểm công bố:** người khôi phục nhìn thấy snapshot cũ hoặc snapshot mới hoàn chỉnh, không đọc file đang viết dở.
4. **Kiểm tra lỗi:** nhận ra phiên bản không hỗ trợ, dữ liệu bị cắt, giá trị trạng thái không hợp lệ hoặc checksum sai.
5. **Có thể quay lui:** giữ checkpoint hợp lệ trước đó nếu snapshot mới lỗi, với điều kiện nguồn và sink vẫn còn khả năng khôi phục từ checkpoint ấy.
6. **Tương thích khi mở lại:** xác nhận schema/serializer, phiên bản quy tắc và cách phân vùng state có thể được khôi phục.

Một phép `Files.move(..., ATOMIC_MOVE)` trên cùng hệ thống file là **công cụ công bố file**, nhưng không tự giải quyết việc ghi đúng offset, đồng bộ nhiều worker hay transaction với sink. Ngoài ra, độ bền vững sau mất điện có thể cần `fsync` file **và metadata thư mục** theo khả năng của hệ điều hành/hệ thống file.

## 6. Quy trình chụp ảnh trạng thái

```mermaid
flowchart TD
    A[Đang tiêu thụ sự kiện] --> B[Chọn ranh giới checkpoint C]
    B --> C[Ổn định view state và source positions]
    C --> D[Serialization + version + integrity]
    D --> E[Ghi dữ liệu vào nơi tạm / backend]
    E --> F[Flush + xác nhận lưu bền vững]
    F --> G[Kiểm tra và publish checkpoint C]
    G --> H[Đánh dấu C là mốc khôi phục hợp lệ]
    H --> I[Tiếp tục / dọn snapshot cũ theo retention]
    E -->|Lỗi ghi| J[Bỏ checkpoint chưa hoàn thành]
    F -->|Lỗi xác nhận| J
    G -->|Lỗi publish| J
    J --> K[Giữ checkpoint hợp lệ trước đó]
```

Thứ tự này là luồng khái niệm. Trong hệ thống thật, một operator có thể tiếp tục xử lý **trong khi** snapshot bất đồng bộ ghi một view bất biến. Khi ấy framework phải bảo đảm các cập nhật sau mốc C không làm thay đổi dữ liệu đang được serialization.

### Đồng bộ và bất đồng bộ

**Chụp đồng bộ:** dừng hoặc tạm hoãn cập nhật trong thời gian sao chép state; dễ xác định ranh giới nhưng có thể tăng độ trễ.

**Chụp bất đồng bộ:** tạo snapshot view nhất quán bằng copy-on-write, MVCC hoặc state backend hỗ trợ, sau đó serialization và ghi xuống storage ở nền trong cùng tiến trình/framework. Cần giới hạn RAM, số checkpoint đang chạy và tải I/O; không được lấy reference của một `HashMap` mutable rồi giả định nó sẽ đứng yên khi ghi.

**Checkpoint incremental:** chỉ lưu những phần state thay đổi kể từ checkpoint nền, giúp giảm byte ghi nhưng khôi phục có thể cần snapshot nền cùng chuỗi delta. Phải quản lý phụ thuộc và retention: xóa nền khi delta còn cần nó sẽ khiến checkpoint không dùng được.

## 7. Java 17: ví dụ snapshot state và offset nhất quán trong một tiến trình

Ví dụ minh họa một worker **tuần tự**, đọc các sự kiện có offset tăng liên tiếp, cộng tiền theo danh mục và lưu **cùng lúc** map tổng hợp với `nextOffset`. Khi khởi động lại, worker đọc snapshot rồi xử lý tiếp từ offset đó.

Để tập trung vào cơ chế khôi phục, ví dụ viết một file nhị phân nhỏ, giới hạn payload 8 MiB, có số hiệu định dạng và CRC32 kiểm tra hỏng dữ liệu thông thường. File tạm được ghi hoàn chỉnh trước, sau đó yêu cầu **atomic move** vào vị trí checkpoint chính thức. Nếu hệ thống file không hỗ trợ thao tác công bố nguyên tử, chương trình **báo lỗi** thay vì âm thầm thay bằng một lệnh copy/replace không nguyên tử.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.CRC32;

public class StateSnapshotDemo {
    private static final int MAGIC = 0x44505331; // "DPS1"
    private static final int VERSION = 1;
    private static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    private static final int MAX_KEYS = 100_000;

    record Event(long offset, String category, long amountCents) {}

    record Snapshot(long nextOffset, Map<String, Long> totalsCents) {
        Snapshot {
            if (nextOffset < 0) {
                throw new IllegalArgumentException("Offset âm");
            }
            totalsCents = Map.copyOf(totalsCents);
        }
    }

    static Snapshot applyBatch(Snapshot old, List<Event> events) {
        Map<String, Long> totals = new HashMap<>(old.totalsCents());
        long next = old.nextOffset();

        for (Event event : events) {
            // Ví dụ chỉ nhận một partition, offset liên tiếp.
            if (event.offset() != next) {
                throw new IllegalArgumentException(
                        "Offset không liên tiếp; expected=" + next);
            }
            if (event.category() == null || event.category().isBlank()) {
                throw new IllegalArgumentException("Thiếu category");
            }

            totals.merge(event.category(), event.amountCents(),
                    Math::addExact);
            next = Math.addExact(next, 1L);
        }
        return new Snapshot(next, totals);
    }

    static byte[] encode(Snapshot snapshot) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(MAGIC);
            out.writeInt(VERSION);
            out.writeLong(snapshot.nextOffset());
            out.writeInt(snapshot.totalsCents().size());

            // Thứ tự khóa cố định giúp dễ đối soát.
            for (var entry :
                    new TreeMap<>(snapshot.totalsCents()).entrySet()) {
                out.writeUTF(entry.getKey());
                out.writeLong(entry.getValue());
            }
        }
        return buffer.toByteArray();
    }

    static void save(Path target, Snapshot snapshot) throws IOException {
        Path absolute = target.toAbsolutePath();
        Path directory = absolute.getParent();
        byte[] payload = encode(snapshot);
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("State vượt giới hạn ví dụ");
        }

        CRC32 crc = new CRC32();
        crc.update(payload);
        Path temp = Files.createTempFile(
                directory, "checkpoint-", ".tmp");
        try {
            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(Files.newOutputStream(temp)))) {
                out.writeInt(payload.length);
                out.write(payload);
                out.writeLong(crc.getValue());
            }

            // Cố gắng đẩy dữ liệu và metadata file xuống storage.
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            // Cần atomic replacement đúng nghĩa; nếu không hỗ trợ,
            // báo lỗi, giữ checkpoint đã công bố trước đó.
            Files.move(temp, absolute,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    static Snapshot load(Path file) throws IOException {
        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(Files.newInputStream(file)))) {
            int length = in.readInt();
            if (length <= 0 || length > MAX_PAYLOAD_BYTES) {
                throw new IOException("Độ dài snapshot không hợp lệ");
            }

            byte[] payload = in.readNBytes(length);
            if (payload.length != length) {
                throw new EOFException("Snapshot bị cắt");
            }
            long expectedCrc = in.readLong();
            if (in.read() != -1) {
                throw new IOException("Có dữ liệu thừa cuối snapshot");
            }

            CRC32 crc = new CRC32();
            crc.update(payload);
            if (crc.getValue() != expectedCrc) {
                throw new IOException("Checksum snapshot sai");
            }

            try (DataInputStream data = new DataInputStream(
                    new ByteArrayInputStream(payload))) {
                if (data.readInt() != MAGIC || data.readInt() != VERSION) {
                    throw new IOException("Định dạng/version không hỗ trợ");
                }
                long nextOffset = data.readLong();
                int count = data.readInt();
                if (count < 0 || count > MAX_KEYS) {
                    throw new IOException("Số khóa không hợp lệ");
                }

                Map<String, Long> totals = new HashMap<>();
                for (int i = 0; i < count; i++) {
                    String key = data.readUTF();
                    long value = data.readLong();
                    if (totals.putIfAbsent(key, value) != null) {
                        throw new IOException("Khóa trùng trong snapshot");
                    }
                }
                if (data.read() != -1) {
                    throw new IOException("Payload chứa dữ liệu thừa");
                }
                return new Snapshot(nextOffset, totals);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path checkpoint = Path.of("sales-checkpoint.bin");
        Snapshot initial = Files.exists(checkpoint)
                ? load(checkpoint)
                : new Snapshot(0L, Map.of());

        // Ví dụ nguồn có thể đọc lại từ offset đã lưu.
        List<Event> source = List.of(
                new Event(0L, "PHONE", 1200L),
                new Event(1L, "PHONE", 800L),
                new Event(2L, "LAPTOP", 2500L)
        );

        List<Event> pending = source.stream()
                .filter(e -> e.offset() >= initial.nextOffset())
                .toList();
        Snapshot updated = applyBatch(initial, pending);
        save(checkpoint, updated);

        Snapshot restored = load(checkpoint);
        System.out.println(restored.nextOffset()); // 3
        System.out.println(new TreeMap<>(restored.totalsCents()));
        // {LAPTOP=2500, PHONE=2000}
    }
}
```

Khi chạy lần đầu, snapshot có `nextOffset = 3`, `PHONE = 2000` và `LAPTOP = 2500`. Nếu ví dụ được chạy lại và nguồn chỉ có cùng ba bản ghi, không còn offset nào cần đọc; tổng vẫn không tăng. Nếu file snapshot bị cắt hoặc checksum không đúng, `load()` thất bại rõ ràng, không âm thầm giả định state rỗng.

### Giới hạn kỹ thuật của ví dụ

Ví dụ **không phải một hệ checkpoint production hoàn chỉnh**:

- Chỉ có **một partition** với offset tuần tự 0, 1, 2...; nguồn thực tế có thể có offset không liên tiếp, nhiều partition và nhiều loại position. Cần dùng semantics của nguồn tương ứng.
- Chỉ có **một tiến trình cập nhật state** theo thứ tự, không có thread khác sửa map trong lúc snapshot. Với nhiều thread, phải chốt state và offset cùng một ranh giới nhất quán.
- Mỗi lần encode tạo một payload `byte[]` trong RAM; giới hạn 8 MiB chỉ dùng cho minh họa. State lớn cần streaming serialization, backend hỗ trợ snapshot hoặc incremental checkpoint.
- `DataOutputStream.writeUTF()` dùng **modified UTF-8** có giới hạn 65.535 byte được mã hóa cho mỗi chuỗi. Không phù hợp khóa rất dài; production cần định dạng và giới hạn độ dài rõ ràng.
- CRC32 giúp phát hiện hỏng **ngẫu nhiên**, không bảo vệ chống sửa đổi có chủ ý. Dữ liệu nhạy cảm cần kiểm soát quyền truy cập, mã hóa và cơ chế xác thực phù hợp.
- `FileChannel.force(true)` và `ATOMIC_MOVE` không bảo đảm giống nhau trên mọi hệ thống file. Độ bền vững thư mục, atomic replacement và hoạt động khi mất điện cần được thử trên môi trường thật.
- Ví dụ **không ghi sink ngoài**. Snapshot và offset nhất quán chỉ bảo vệ state nội bộ. Nếu còn ghi database hoặc message sink, cần cơ chế đồng bộ giao dịch hoặc idempotency để đạt bảo đảm end-to-end.
- Chỉ giữ **một file checkpoint** để minh họa. Production nên có nhiều thế hệ, manifest và retention an toàn để có mốc khôi phục khi file mới lỗi.

Nếu chương trình bị dừng trong lúc `applyBatch()` trước khi lưu snapshot, những cập nhật chỉ nằm trong RAM sẽ mất. Khi mở lại, snapshot trước đó vẫn trỏ về offset cũ và dữ liệu tương ứng phải còn đọc lại được. Đây là hành vi phù hợp với khôi phục **state nội bộ**; đầu ra bên ngoài vẫn cần được thiết kế riêng.

## 8. Khôi phục từ snapshot: thứ tự quan trọng hơn tốc độ

Một quy trình khôi phục điển hình:

1. Xác định **checkpoint hoàn chỉnh mới nhất** tương thích với job và operator; không lấy một file tạm hoặc checkpoint đang ghi dở.
2. Đọc manifest/version, xác thực độ dài, checksum, schema và các vị trí nguồn.
3. Tạo state/backend và nạp lại map, keyed state, timer, watermark hoặc metadata cần thiết.
4. Xác nhận dữ liệu tham chiếu và phiên bản quy tắc chuyển đổi thích hợp để replay không đổi ý nghĩa.
5. Đặt lại **từng nguồn** ở vị trí đã ghi trong checkpoint, theo đúng ngữ nghĩa offset/sequence của nguồn.
6. Khôi phục và phối hợp với sink: xác định giao dịch nào đã commit, lần ghi nào cần retry hoặc dedup.
7. Bắt đầu tiêu thụ mới, quan sát độ trễ, số replay, state size và kết quả đối soát.

```mermaid
flowchart TD
    A[Job khởi động lại] --> B[Tìm checkpoint hoàn chỉnh mới nhất]
    B --> C{Version + checksum + manifest hợp lệ?}
    C -->|Không| D[Thử checkpoint cũ còn hợp lệ hoặc dừng có báo lỗi]
    C -->|Có| E[Khôi phục state, timers, metadata]
    E --> F[Seek nguồn tới positions trong checkpoint]
    F --> G[Khôi phục/đối soát trạng thái sink]
    G --> H[Tiếp tục tiêu thụ và xử lý]
    H --> I[Metrics, invariant và đối soát]
```

**Không tự động fallback về state rỗng** khi snapshot lỗi nhưng vẫn tiếp tục từ offset mới. Tình huống ấy có thể làm mất toàn bộ tổng hợp lịch sử. Nếu phải chạy lại từ đầu, cần biết dữ liệu nguồn vẫn còn, và phải xác định cách xử lý đầu ra đã ghi trước đó.

### Khi source không còn dữ liệu cũ

Ví dụ message broker đã xóa các offset trước ranh giới cần replay vì hết thời gian retention. Snapshot có thể đọc được nhưng **không đủ để hoàn thành khôi phục** nếu trạng thái bị thiếu cập nhật và dữ liệu gốc không còn. Cần phối hợp retention nguồn, chu kỳ checkpoint và thời gian khôi phục mục tiêu. Không hứa có thể replay vô hạn từ một nguồn chỉ giữ dữ liệu trong thời gian giới hạn.

## 9. Cập nhật state, commit offset và ghi sink

Xét công đoạn tính doanh thu và ghi ra database:

```text
1. Đọc event E-100.
2. Cập nhật tổng trong RAM.
3. Ghi tổng mới vào database.
4. Lưu checkpoint state + offset.
5. Xác nhận/commit tiến độ nguồn.
```

Nếu tiến trình chết giữa bước 3 và 4, database có thể đã ghi doanh thu nhưng snapshot chưa tính E-100. Sau khôi phục, E-100 được đọc lại và có nguy cơ ghi/cộng thêm lần nữa. Nếu đổi thứ tự commit offset trước khi lưu state bền vững, một sự cố lại có thể làm **mất đóng góp** của E-100.

Vì vậy, thiết kế cần xác định rõ:

| Phương án | Cơ chế | Mức bảo đảm có thể đạt |
|---|---|---|
| **At-least-once + sink idempotent** | Replay được phép, sink dùng khóa sự kiện/phiên bản để không ghi lặp | Tránh tác dụng phụ trùng nếu idempotency được thực hiện đúng |
| **Giao dịch đồng bộ source/state/sink** | Transaction hoặc protocol thích hợp trên các thành phần hỗ trợ | Có thể đạt exactly-once end-to-end trong phạm vi bảo đảm của hệ thống |
| **Checkpoint + transactional sink** | Framework phối hợp checkpoint với commit của sink | Phụ thuộc khả năng framework và sink |
| **Chỉ ghi snapshot state** | Phục hồi phép tính bên trong operator | **Không đủ** để khẳng định exactly-once ở đầu ra |

Không phải mọi đầu ra đều hỗ trợ transaction hoặc upsert idempotent. Với một số sink như email hoặc HTTP tạo side effect không hoàn tác, phải thiết kế outbox hoặc cơ chế chống trùng phù hợp với nghiệp vụ. Một hàm xử lý thuần có thể chạy lại an toàn về **giá trị**, nhưng side effect vẫn có thể xảy ra nhiều lần.

### “Checkpoint thành công” phải có phạm vi rõ ràng

Một worker ghi xong file riêng của nó chưa có nghĩa cả job đã checkpoint thành công. Với nhiều operator/worker, coordinator thường chỉ công bố checkpoint khi mọi phần bắt buộc đã được lưu nhất quán. Một bản ghi từ nguồn này có thể đang nằm trong queue/network buffer của operator khác; cần cơ chế xử lý các bản ghi *in-flight* hoặc barrier đúng theo framework để tránh mất dữ liệu tại ranh giới.

## 10. Snapshot trong batch, streaming và xử lý phân tán

### 10.1. Batch hữu hạn

Batch có thể checkpoint sau mỗi phân vùng hoặc một số lượng bản ghi nhất định:

```text
Đọc 100.000 record -> aggregate -> checkpoint C1
Đọc 100.000 record -> aggregate -> checkpoint C2
...
Kết thúc batch -> xác nhận kết quả và dọn state
```

Khi batch xử lý nhiều file, không chỉ lưu một “offset” chung nếu mỗi file có vị trí riêng. Có thể cần danh sách file/partition, checksum hoặc version của input, số record đã xử lý và ranh giới đã hoàn tất. Nếu file nguồn thay đổi giữa hai lần chạy, cùng số dòng chưa chắc đại diện cho cùng dữ liệu; nên xác nhận identity/version của input.

Snapshot có thể hữu ích với pipeline aggregate có state lớn hoặc job kéo dài nhiều giờ. Tuy nhiên, nếu dữ liệu dễ tính lại và thời gian chạy ngắn, chi phí checkpoint có thể lớn hơn lợi ích; cần cân nhắc chi phí thực tế.

### 10.2. Streaming liên tục

Trong streaming, checkpoint thường phải lưu **keyed state**, **operator state**, state cửa sổ, timer và vị trí/tiến độ nguồn. Chụp quá thường xuyên có thể gây CPU, I/O, network và backpressure; quá thưa khiến khi lỗi phải replay nhiều và thời gian phục hồi dài.

Watermark và allowed lateness ảnh hưởng đến việc giữ state:

- Cửa sổ `[10:00, 10:05)` có thể còn mở để nhận sự kiện đến muộn; snapshot phải giữ state tương ứng.
- Khi một cửa sổ đã được dọn theo chính sách, snapshot mới không cần chứa state đã hết hạn, nhưng phải lưu đủ tiến độ để replay không tái tạo nó một cách không kiểm soát.
- Timer và chính sách TTL phải được khôi phục phù hợp: không để thời gian đồng hồ máy thay đổi làm state bị dọn sớm nếu hợp đồng dùng event time.
- Nếu reference mapping hoặc rule version thay đổi khi job chạy, checkpoint cần ghi nhận được phiên bản đã áp trong phần state hoặc metadata cần thiết.

Một số framework hỗ trợ *unaligned checkpoint* hoặc kỹ thuật chụp state kèm dữ liệu đang nằm trong các buffer để tránh chờ barrier quá lâu khi có backpressure. Cách hoạt động và bảo đảm cụ thể phụ thuộc framework; không nên giả định phương pháp nào luôn nhanh hơn hoặc phù hợp cho mọi nguồn.

### 10.3. Xử lý phân tán và nhiều partition

Giả sử hai worker xử lý cùng một công việc:

```text
Worker A: partition 0, nextOffset 105, state theo key hash range A
Worker B: partition 1, nextOffset  83, state theo key hash range B
Checkpoint C8: {A-state, B-state, sourcePositions, metadata}
```

Một checkpoint nhất quán không được chứa state mới của worker A cùng offset cũ của worker B theo một cách làm mất hoặc nhân đôi dữ liệu trao đổi giữa các worker. Coordinator, barrier và state backend phải phối hợp ranh giới chung.

Nếu tăng số worker từ 2 lên 4, state có thể phải **phân phối lại theo khóa**. Snapshot phụ thuộc trực tiếp vào ID worker cũ có thể không tái sử dụng được nếu không có metadata về key groups, partition ranges hoặc cơ chế rescaling của framework.

**Không nên** tự chép toàn bộ `HashMap` của worker A và B vào mọi worker mới: các khóa giống nhau có thể bị xử lý ở nhiều nơi. Cần ánh xạ mỗi khóa đến đúng owner theo hợp đồng partitioning và bảo toàn state của nó.

## 11. Chọn chu kỳ checkpoint và chiến lược lưu trữ

Không tồn tại khoảng thời gian checkpoint tối ưu cho mọi job. Quyết định dựa trên:

- **Chi phí chụp:** lượng state, byte phải ghi, thời gian giữ lock/copy, lượng thay đổi.
- **Tốc độ dữ liệu mới:** nhiều bản ghi mỗi giây đồng nghĩa replay sau lỗi tốn công hơn.
- **Mục tiêu phục hồi:** RPO (phần tiến độ có thể cần xử lý lại hoặc có nguy cơ mất) và RTO (thời gian khôi phục mục tiêu).
- **Năng lực lưu trữ:** độ trễ, băng thông, độ bền vững, quota, dung lượng checkpoint giữ lại.
- **Khả năng replay nguồn:** message/file còn đọc lại được đến đâu, nguồn có cung cấp offset ổn định không.
- **Tác dụng phụ:** sink có thể chạy lại idempotent hay cần commit coordination.

| Chiến lược | Lợi ích | Hạn chế |
|---|---|---|
| Snapshot đầy đủ định kỳ | Khôi phục từ một bản tương đối đơn giản | Ghi nhiều byte khi state lớn |
| Incremental snapshot | Chỉ ghi phần thay đổi, tiết kiệm I/O khi cập nhật ít | Cần quản lý dependency và compaction |
| Changelog + snapshot nền | Có thể phục hồi đến mốc gần hơn bằng replay delta | Khôi phục dài nếu delta quá nhiều hoặc log không còn |
| Snapshot bất đồng bộ | Giảm thời gian dừng xử lý | Áp lực RAM/copy-on-write và I/O chạy song song |
| Snapshot cục bộ trên máy | Thường nhanh | Máy hỏng có thể mất luôn snapshot |
| Snapshot vào storage bền vững dùng chung | Khôi phục sau khi mất worker/node | Chi phí network, latency, lưu trữ và bảo mật |

### Giữ lại checkpoint cũ một cách an toàn

Một kế hoạch production thường có **nhiều thế hệ** và manifest:

```text
checkpoints/
  C41/part-A, part-B, manifest
  C42/part-A, part-B, manifest
  LATEST -> C42  (chỉ cập nhật sau khi C42 hoàn chỉnh)
```

Hình thức lưu trên chỉ minh họa. Khi checkpoint mới bị hỏng hoặc triển khai serializer mới không tương thích, có thể khôi phục C41 nếu input còn replay được và sink chưa vượt quá một ranh giới không thể quay lui. Không xóa `C41` trước khi `C42` được **kiểm chứng hoàn chỉnh và công bố**.

## 12. Schema evolution, phiên bản logic và bảo mật

Snapshot thường có vòng đời dài hơn một phiên bản code. Ví dụ, state cũ là:

```text
Map<String, Long> amountCentsByCategory
```

Sau khi thay đổi nghiệp vụ, state mới có thể là:

```text
Map<CategoryKey, Summary(count, amountCents, currency)>
```

Không thể luôn chuyển đổi dữ liệu nhị phân cũ sang kiểu mới bằng ép kiểu. Phải có một trong các chiến lược:

1. Giữ **serializer tương thích ngược**, có version và giá trị mặc định hợp lệ.
2. Viết **migration** biến state cũ sang schema mới, có kiểm chứng số lượng và tổng tiền.
3. Dùng savepoint/khả năng upgrade theo quy trình framework.
4. Nếu cần reset và backfill, chứng minh nguồn còn đủ dữ liệu và sink hỗ trợ xử lý lại.

Một snapshot có thể chứa khóa khách hàng, token định danh hoặc dữ liệu nhạy cảm. Cần áp quyền truy cập tối thiểu, mã hóa khi lưu và truyền nếu chính sách yêu cầu, quản lý khóa mã hóa, hạn chế log payload và có chính sách retention/xóa phù hợp. Checksum như CRC32 **không** thay thế xác thực nguồn gốc hoặc mã hóa.

## 13. Kiểm chứng snapshot và khôi phục

### 13.1. Bất biến với ví dụ doanh thu

```text
Sau xử lý offset 0,1,2:
  nextOffset = 3
  PHONE = 2.000
  LAPTOP = 2.500
  totalAmount = 4.500

load(save(snapshot)) phải bảo toàn:
  nextOffset, toàn bộ khóa và giá trị accumulator.
```

Nếu khôi phục C1 rồi xử lý lại đúng **các offset chưa thuộc C1**, kết quả cuối phải tương đương với xử lý toàn bộ dữ liệu một lần theo thứ tự/hợp đồng đã xác định.

Với dedup, cần thêm bất biến **mỗi khóa hợp lệ chỉ được chấp nhận một lần trong horizon đã định nghĩa**. Với join, cần kiểm tra số cặp match và state đang chờ; với cửa sổ, kiểm tra tổng và thời điểm đóng/cập nhật lại kết quả.

### 13.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
|---|---|
| Snapshot với state rỗng | Đọc lại được version và nextOffset; không tạo giá trị giả |
| Snapshot có nhiều khóa, Unicode hợp lệ | Bảo toàn khóa/giá trị theo định dạng đã cam kết |
| Process chết trước khi ghi snapshot | Checkpoint trước đó vẫn sử dụng được |
| Process chết khi đang ghi file tạm | Không công bố file tạm; lần khôi phục không đọc file đang viết dở |
| Process chết sau khi publish snapshot | Có thể đọc state và tiến độ mới nhất đã cam kết |
| File bị cắt hoặc byte hỏng | Báo lỗi checksum/EOF; không coi là state rỗng |
| Định dạng snapshot version không hỗ trợ | Từ chối hoặc chạy migration được kiểm soát |
| Snapshot thiếu dữ liệu partition | Không đánh dấu checkpoint toàn job hoàn chỉnh |
| Source offset được lưu không khớp state | Bài test phát hiện cộng trùng hoặc bỏ sót khi replay |
| Sink đã ghi nhưng checkpoint chưa commit | Tái chạy không tạo tác dụng phụ trùng theo hợp đồng idempotency |
| Cửa sổ mở và có late event | Khôi phục state/timer đủ để nhận hoặc phân loại late event |
| Watermark tiến và state hết hạn | Không tái tạo state đã dọn sai hợp đồng |
| Thay đổi số worker/partition | State được phân phối lại và tổng hợp không mất/nhân đôi |
| Serializer nâng version | Khôi phục đúng hoặc báo lỗi/migration rõ ràng |
| State tăng vượt ngưỡng RAM/disk | Backpressure/cảnh báo hoặc fail-safe, không ghi snapshot thiếu dữ liệu |

### 13.3. Các chỉ số vận hành quan trọng

| Metric | Ý nghĩa khi điều tra |
|---|---|
| `checkpoint_duration` / p95, p99 | Chi phí chụp/công bố checkpoint |
| `checkpoint_bytes` / `state_bytes` | Tốc độ tăng state, nhu cầu lưu trữ |
| `checkpoint_success_count` / `failure_count` | Độ tin cậy của cơ chế snapshot |
| `last_completed_checkpoint_age` | Bao lâu chưa có mốc khôi phục hợp lệ |
| `restore_duration` | Thời gian để job đọc và dựng lại state |
| `replayed_records` / `replay_lag` | Chi phí tái xử lý sau lỗi |
| `source_position_lag` | Khoảng cách giữa vị trí nguồn và checkpoint mới nhất |
| `state_entry_count` / `open_windows` | Khóa/cửa sổ nào tạo state lớn |
| `sink_duplicate_rejections` | Tác dụng phụ trùng khi retry/replay |
| `checkpoint_storage_errors` | Lỗi disk/network/quota/permission |

Nếu `checkpoint_duration` tăng mạnh khi lưu lượng dữ liệu ổn định, cần kiểm tra state bị giữ không được dọn, độ lệch khóa, throughput storage, snapshot nền và backpressure. Nếu checkpoint liên tục thất bại, không nên tiếp tục mãi mà không có chính sách cảnh báo/dừng: mốc khôi phục hợp lệ ngày càng cũ và lượng replay sau sự cố ngày càng lớn.

## 14. Những sai lầm thường gặp

1. **Chỉ lưu map tổng hợp, không lưu offset nguồn.** Khôi phục có nguy cơ tính lại hoặc bỏ sót.
2. **Đọc map và offset ở hai thời điểm khác nhau.** Snapshot không đại diện cho một prefix dữ liệu nhất quán.
3. **Ghi trực tiếp vào file checkpoint chính và overwrite khi đang serialize.** Crash giữa chừng có thể phá hỏng mốc trước đó.
4. **Tin rằng atomic rename tự bảo đảm exactly-once.** Nó không phối hợp trạng thái sink với source.
5. **Lấy file checkpoint mới nhất theo timestamp mà không kiểm tra manifest hoàn chỉnh.** Có thể nhận phải một phần checkpoint chưa thành công.
6. **Không lưu version của serializer hoặc mapping.** Khi code thay đổi, state cũ không còn giải nghĩa đúng.
7. **Dùng snapshot cục bộ trên worker làm bản khôi phục duy nhất.** Mất node đồng nghĩa mất cả dữ liệu cần phục hồi.
8. **Dọn state cửa sổ hoặc ID dedup nhưng không khôi phục timer/watermark tương thích.** Late event và TTL bị xử lý sai.
9. **Giữ snapshot nền và delta không có kế hoạch retention.** Có thể mất thành phần cần thiết để khôi phục incremental checkpoint.
10. **Quên nhiều partition và dữ liệu đang in-flight.** State từng worker riêng lẻ không đủ tạo checkpoint toàn job.
11. **Fallback về state rỗng khi checksum sai.** Tiếp tục từ offset mới làm mất kết quả lịch sử.
12. **Không kiểm thử crash thật giữa các bước ghi state, snapshot, sink và commit.** Chạy thành công trên dữ liệu mẫu chưa chứng minh khôi phục chính xác.

## 15. Bài tập vận dụng

**Bài 1 — State và offset.** Sau khi xử lý offset 0 đến 99, state `sum = 12.000`. Một snapshot ghi `nextOffset = 100` nhưng `sum = 11.800` do cập nhật cuối chưa kịp vào bản sao. Hãy giải thích vì sao đây là snapshot không nhất quán và lỗi nào có thể xuất hiện sau khi replay.

**Bài 2 — Chọn trường snapshot.** Pipeline thực hiện dedup theo `(source, eventId)`, join order với payment trong cửa sổ 30 phút, rồi tổng hợp doanh thu theo danh mục 5 phút. Liệt kê state và tiến độ cần lưu để khôi phục đúng; nêu vai trò của watermark và timer.

**Bài 3 — Atomic publication.** Vì sao nên ghi file tạm, xác nhận đủ dữ liệu rồi mới chuyển sang tên chính? Nếu hệ thống file không hỗ trợ atomic move thì chương trình nên phản ứng thế nào để không báo thành công giả?

**Bài 4 — Sink và exactly-once.** Một job ghi kết quả E-101 vào database rồi chết trước khi snapshot/commit offset. Sau khởi động lại, E-101 được đọc lần nữa. Hãy nêu hai cách tránh ghi doanh thu hai lần và giới hạn của từng cách.

**Bài 5 — Schema migration.** Version 1 của state chỉ lưu `sumCents`, version 2 cần cả `sumCents` và `eventCount`. Khi nào có thể đặt count mặc định, khi nào phải replay/backfill hoặc migration từ nguồn? Vì sao không được tự đặt 0 rồi cho rằng số đếm lịch sử là đúng?

**Bài 6 — Phân tán.** Job có 3 partition nguồn và 4 worker; muốn scale lên 8 worker. Hãy mô tả metadata và keyed state cần bảo toàn để không mất hoặc nhân đôi nhóm tổng hợp.

**Bài 7 — Kiểm chứng.** Viết một bộ test dùng `save/load` của ví dụ: state rỗng, nhiều khóa, file bị cắt, checksum sai, version không hỗ trợ và retry sau checkpoint. Các test này chứng minh được gì, và vì sao vẫn cần test tích hợp với sink?

**Bài 8 — Dung lượng và vận hành.** State tăng từ 1 GiB lên 30 GiB, checkpoint đầy đủ kéo dài từ 10 giây lên vài phút. Đề xuất cách đo nguyên nhân và cân nhắc incremental snapshot, state TTL, quota, backpressure, retention, mà không thay đổi ngữ nghĩa khử trùng lặp.

## 16. Ghi nhớ

**Snapshot để khôi phục không chỉ là lưu một đối tượng Java ra file.** Nó phải chứa state đủ dùng, phản ánh **cùng một ranh giới logic với tiến độ nguồn**, có định dạng/version và cơ chế lưu bền vững, có thể kiểm tra và khôi phục. Chỉ một snapshot đầy đủ của operator vẫn chưa bảo đảm kết quả đầu cuối khi pipeline còn ghi database hoặc phát thông báo.

Trong DATA_PROCESSING, hãy xem snapshot/checkpoint là một phần của **hợp đồng xử lý dữ liệu**: chuẩn hóa và biến đổi cần đúng version, dedup và join cần state chưa hết hạn, cửa sổ cần timer/watermark phù hợp, aggregate cần accumulator chính xác, và sink cần idempotency hoặc transaction khi retry. Chọn chu kỳ lưu, chiến lược full/incremental và retention theo khả năng replay và giới hạn tài nguyên; cuối cùng, kiểm chứng bằng các tình huống **crash → restore → replay → đối soát** để biết pipeline thực sự có thể phục hồi mà không mất hoặc cộng trùng dữ liệu.
