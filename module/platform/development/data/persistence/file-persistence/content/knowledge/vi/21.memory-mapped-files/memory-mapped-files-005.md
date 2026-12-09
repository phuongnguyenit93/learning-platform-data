# Chia cửa sổ ánh xạ cho tệp có kích thước lớn

Memory mapping cho phép ứng dụng truy cập nội dung tệp qua vùng nhớ ảo thay vì phải tự đọc từng khối bằng các lệnh I/O thông thường. Với tệp nhỏ, có thể ánh xạ cả tệp vào một buffer. Nhưng khi tệp lên tới nhiều gigabyte hoặc terabyte, ánh xạ toàn bộ bằng một MappedByteBuffer không phải lựa chọn phù hợp: buffer kiểu này dùng chỉ số int, một mapping đơn lẻ bị giới hạn kích thước, và giữ quá nhiều mapping cùng lúc có thể gây áp lực lên không gian địa chỉ, page cache và tài nguyên hệ điều hành.

**Chia cửa sổ ánh xạ (windowed memory mapping)** là kỹ thuật chỉ ánh xạ một vùng nhỏ của tệp tại một thời điểm. Ứng dụng dùng offset kiểu long để định vị vùng trên toàn tệp, còn chỉ số int chỉ dùng bên trong cửa sổ hiện tại. Sau khi xử lý xong, ứng dụng chuyển sang cửa sổ tiếp theo. Cách làm này giữ mức tài nguyên có giới hạn và vẫn cho phép xử lý tệp lớn hơn giới hạn của một buffer.

Bài học tập trung vào Java NIO FileChannel, MappedByteBuffer, cách chọn kích thước cửa sổ, xử lý record nằm qua ranh giới cửa sổ, quản lý vòng đời mapping và kiểm thử trên tệp lớn. Ví dụ MappedByteBuffer giả định Java 17 trở lên; phần MemorySegment sử dụng API Foreign Function & Memory đã được chuẩn hóa từ Java 22.

## 1. Vì sao cần chia cửa sổ?

Một memory mapping không có nghĩa là toàn bộ tệp được nạp ngay vào RAM. Hệ điều hành ánh xạ một vùng của tệp vào không gian địa chỉ ảo; các trang dữ liệu thường được nạp vào page cache khi ứng dụng truy cập. Mapping giúp hệ điều hành quản lý việc đưa trang vào/ra bộ nhớ, nhưng không loại bỏ chi phí page fault, I/O vật lý hoặc giới hạn không gian địa chỉ.

Có ba lý do chính để chia cửa sổ.

### Giới hạn của MappedByteBuffer

MappedByteBuffer kế thừa ByteBuffer, có capacity và các vị trí truy cập kiểu int. API FileChannel.map(MapMode, long, long) truyền offset và size dưới dạng long, nhưng vùng được trả về vẫn là một buffer có kích thước giới hạn bởi Integer.MAX_VALUE. Không thể dùng một MappedByteBuffer duy nhất để biểu diễn tùy ý một vùng lớn hơn giới hạn này.

Ngay cả khi tệp nhỏ hơn giới hạn, ánh xạ toàn bộ có thể không thích hợp nếu ứng dụng chỉ cần quét một phần hoặc muốn giới hạn working set. Chia tệp thành các vùng nhỏ giúp tái sử dụng cùng một thuật toán trên tệp rất lớn.

### Giới hạn tài nguyên hệ thống

Mỗi mapping chiếm một vùng không gian địa chỉ ảo và có chi phí quản lý. Tạo hàng nghìn mapping nhỏ có thể gây overhead; tạo một mapping cực lớn có thể làm tăng áp lực lên không gian địa chỉ và page cache. Kích thước cửa sổ cần cân bằng giữa số lần map, locality truy cập và tài nguyên sẵn có.

### Tách vị trí toàn tệp khỏi vị trí trong buffer

Một tệp lớn cần offset toàn cục kiểu long, trong khi một cửa sổ MappedByteBuffer chỉ cho phép truy cập bằng chỉ số int.

Ví dụ:

~~~text
Tệp: 9 GiB

Offset toàn cục (long)
0                256 MiB          512 MiB          768 MiB
|----------------|----------------|----------------|
|   cửa sổ 0     |   cửa sổ 1     |   cửa sổ 2     | ...

Cửa sổ 1:
  fileOffset = 268,435,456
  windowLength = 268,435,456
  local index = 0 .. 268,435,455
~~~

Khi chuyển cửa sổ, offset toàn cục tăng lên; chỉ số cục bộ của buffer lại bắt đầu từ 0. Không được ép offset toàn cục sang int.

## 2. Các khái niệm và công thức cơ bản

Một cửa sổ ánh xạ được xác định bởi ba giá trị:

| Giá trị | Kiểu nên dùng | Ý nghĩa |
|---|---|---|
| fileSize | long | Kích thước tệp tại thời điểm bắt đầu thao tác |
| windowOffset | long | Vị trí bắt đầu của cửa sổ trong tệp |
| windowLength | int với MappedByteBuffer | Số byte được ánh xạ trong cửa sổ |
| localIndex | int | Vị trí byte bên trong buffer |
| globalOffset | long | Vị trí byte trong toàn tệp |

Cửa sổ dùng khoảng nửa mở:

\[
[windowOffset,\ windowOffset + windowLength)
\]

Byte ở localIndex tương ứng với byte toàn cục:

\[
globalOffset = windowOffset + localIndex
\]

Với cửa sổ kích thước mục tiêu windowSize, offset hiện tại offset và kích thước tệp fileSize:

\[
windowLength = \min(windowSize,\ fileSize - offset)
\]

Sau khi xử lý xong:

\[
offset_{next} = offset + windowLength
\]

Dùng fileSize - offset sau khi đã kiểm tra offset nằm trong phạm vi là cách tránh phép cộng offset + windowSize có thể overflow. Trước mỗi lần map, xác minh 0 <= offset <= fileSize và windowLength > 0.

### Cửa sổ cuối thường nhỏ hơn

Nếu tệp không chia hết cho kích thước cửa sổ, cửa sổ cuối chỉ ánh xạ phần còn lại.

Ví dụ tệp 610 MiB, cửa sổ 256 MiB:

| Cửa sổ | Offset | Length |
|---|---:|---:|
| 0 | 0 MiB | 256 MiB |
| 1 | 256 MiB | 256 MiB |
| 2 | 512 MiB | 98 MiB |

Không cố ánh xạ 256 MiB từ offset 512 MiB vì vùng đó vượt quá EOF.

### Tệp rỗng

Tệp có kích thước 0 không có vùng byte để xử lý. Bỏ qua vòng lặp mapping khi fileSize == 0; không cần tạo mapping rỗng chỉ để nhận một buffer không chứa dữ liệu.

## 3. Chọn kích thước cửa sổ

Kích thước cửa sổ không có một giá trị tối ưu cho mọi ứng dụng. Nó phụ thuộc vào loại workload, dung lượng RAM, không gian địa chỉ, filesystem, nền tảng, số thread và kích thước record.

Một số mức khởi đầu để benchmark:

| Kích thước cửa sổ | Đặc điểm |
|---|---|
| 4–16 MiB | Mapping nhỏ, chuyển cửa sổ thường xuyên |
| 32–64 MiB | Mức khởi đầu thận trọng cho nhiều workload |
| 128–256 MiB | Ít lần map hơn, phù hợp quét tuần tự nếu working set cho phép |
| 512 MiB trở lên | Cần đo thực tế; có thể tăng áp lực bộ nhớ và mapping |

Các con số trên là điểm bắt đầu thử nghiệm, không phải giới hạn hay khuyến nghị cố định. Với MappedByteBuffer, mỗi cửa sổ phải nhỏ hơn hoặc bằng Integer.MAX_VALUE; trong thực tế nên thấp hơn đáng kể để tránh tạo buffer khổng lồ và giữ khả năng điều chỉnh.

### Các yếu tố ảnh hưởng

- **Truy cập tuần tự:** cửa sổ lớn hơn có thể giảm số lần map/unmap, nhưng lợi ích phụ thuộc page cache và prefetch của hệ điều hành.
- **Truy cập ngẫu nhiên:** ánh xạ cả vùng lớn không có nghĩa tất cả trang sẽ được đọc; cần thiết kế index và locality để tránh page fault rải rác.
- **Kích thước record:** với record fixed-size, cửa sổ nên là bội số của record size để tránh record bị cắt giữa hai cửa sổ.
- **Số thread:** nhiều thread có thể cùng giữ mapping, làm tăng tổng số vùng được ánh xạ.
- **Tài nguyên hệ thống:** giới hạn address space, page table, file descriptor và chính sách cache của hệ điều hành đều có thể ảnh hưởng.
- **Thời gian sống mapping:** buffer cũ còn được tham chiếu thì mapping có thể vẫn tồn tại; không chỉ dựa vào việc vòng lặp đã chuyển sang cửa sổ mới.

### Đo thay vì đoán

Benchmark nhiều kích thước cửa sổ với cùng dữ liệu và workload. Ghi lại throughput, latency, page faults nếu có thể đo, số mapping đồng thời, bộ nhớ resident và thời gian mở/đóng cửa sổ. So sánh với FileChannel.read dùng ByteBuffer thông thường; memory mapping không phải lúc nào cũng nhanh hơn buffered I/O.

## 4. Ánh xạ từng cửa sổ bằng FileChannel

Với MappedByteBuffer, mỗi cửa sổ cần có kích thước kiểu int, còn offset tệp vẫn là long.

Ví dụ helper tạo mapping:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;

static MappedByteBuffer mapReadOnlyWindow(
        FileChannel channel,
        long fileSize,
        long offset,
        int windowSize) throws IOException {

    if (offset < 0 || offset > fileSize) {
        throw new IllegalArgumentException("offset ngoài phạm vi tệp");
    }
    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize phải lớn hơn 0");
    }
    if (offset == fileSize) {
        throw new IllegalArgumentException("không có byte để ánh xạ");
    }

    long remaining = fileSize - offset;
    int length = (int) Math.min((long) windowSize, remaining);

    return channel.map(
        FileChannel.MapMode.READ_ONLY,
        offset,
        length
    );
}
~~~

Helper giả định fileSize là kích thước đã được chụp tại thời điểm bắt đầu và tệp không bị truncate hoặc thay đổi cấu trúc trong lúc xử lý. Với tệp đang được writer cập nhật, cần một giao thức đồng bộ riêng; xem phần consistency phía sau.

### Quét tuần tự toàn bộ tệp

Ví dụ sau mở từng cửa sổ, xử lý byte trong cửa sổ rồi tiến tới vùng kế tiếp. processWindow là nơi ứng dụng thực hiện parse hoặc tính toán.

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanFile(Path path, int windowSize) throws IOException {
    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize phải lớn hơn 0");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            MappedByteBuffer window = mapReadOnlyWindow(
                channel,
                fileSize,
                offset,
                windowSize
            );

            processWindow(window, offset);

            offset += window.capacity();
        }
    }
}

static void processWindow(
        MappedByteBuffer window,
        long fileOffset) {

    for (int i = 0; i < window.limit(); i++) {
        byte value = window.get(i);
        consumeByte(fileOffset + i, value);
    }
}

static void consumeByte(long absoluteOffset, byte value) {
    // Thay bằng logic ứng dụng.
}
~~~

Trong ví dụ, window.capacity() là int nhưng được cộng vào offset kiểu long. window.get(i) dùng truy cập tuyệt đối, không làm thay đổi position của buffer. Nếu cần đọc theo position, hãy quản lý position/limit rõ ràng và không chia sẻ một cursor mutable giữa nhiều thread.

### Không giữ mọi cửa sổ trong danh sách

Tránh tích lũy tất cả MappedByteBuffer trong một List. Điều đó giữ tham chiếu tới mapping cũ và có thể làm tăng tài nguyên mapping cho tới khi toàn bộ danh sách được giải phóng. Xử lý xong cửa sổ thì bỏ tham chiếu và chuyển tiếp; phần quản lý unmap có khác biệt giữa API cũ và mới, sẽ trình bày sau.

## 5. Ánh xạ tệp có header và dữ liệu bắt đầu tại offset khác 0

Nhiều định dạng tệp có header chứa magic, version, record size hoặc index offset. Nếu record bắt đầu tại dataStart, không nên giả định offset record đầu tiên là 0.

Ví dụ:

~~~text
0                 64
|-----------------|
| header (64 B)   | record 0 | record 1 | ...
                  ^
                  dataStart
~~~

Nếu mỗi record dài 24 byte, vị trí bắt đầu record thứ n là:

\[
recordOffset(n) = dataStart + n \times recordSize
\]

Cần kiểm tra phép nhân/cộng không overflow và nằm trong fileSize. Có thể dùng Math.multiplyExact và Math.addExact khi tính offset từ số record.

### Kiểm tra header trước khi map dữ liệu

Trình tự an toàn:

1. Đọc header nhỏ bằng FileChannel.read hoặc map một vùng header riêng.
2. Xác minh magic bytes và version.
3. Kiểm tra record size, dataStart và các offset trong header.
4. Xác minh các giá trị không âm và nằm trong file.
5. Sau đó mới map các cửa sổ dữ liệu.

Không tin offset hoặc length từ header trước khi kiểm tra; file hỏng có thể chứa giá trị khiến ứng dụng map vùng ngoài phạm vi hoặc cấp phát buffer quá lớn.

## 6. Record fixed-size và ranh giới cửa sổ

Với record có kích thước cố định, cách đơn giản nhất là chọn kích thước cửa sổ là bội số của recordSize. Khi đó mỗi cửa sổ, trừ trường hợp dữ liệu cuối không đầy record, sẽ kết thúc đúng ở ranh giới record.

Ví dụ record 16 byte và cửa sổ mục tiêu 64 MiB:

\[
windowSize = \left\lfloor \frac{targetSize}{recordSize} \right\rfloor \times recordSize
\]

Nếu targetSize đã chia hết cho recordSize thì không cần làm tròn. Với header, tính alignment từ dataStart; cửa sổ đầu tiên phải bắt đầu ở đúng đầu record, không phải luôn ở offset 0.

### Ví dụ đọc record 16 byte

Giả sử mỗi record chứa long id và long value, theo byte order big-endian:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanFixedRecords(
        Path path,
        int targetWindowSize) throws IOException {

    final int recordSize = 16;

    if (targetWindowSize < recordSize) {
        throw new IllegalArgumentException(
            "window phải chứa ít nhất một record"
        );
    }

    int windowSize =
        (targetWindowSize / recordSize) * recordSize;

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();

        if (fileSize % recordSize != 0) {
            throw new IOException("Tệp kết thúc bằng record không đầy đủ");
        }

        long offset = 0;

        while (offset < fileSize) {
            long remaining = fileSize - offset;
            int length = (int) Math.min(
                (long) windowSize,
                remaining
            );

            MappedByteBuffer window = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length
            );
            window.order(ByteOrder.BIG_ENDIAN);

            for (int local = 0;
                    local < length;
                    local += recordSize) {

                long id = window.getLong(local);
                long value = window.getLong(local + Long.BYTES);

                processRecord(offset + local, id, value);
            }

            offset += length;
        }
    }
}

static void processRecord(
        long absoluteOffset,
        long id,
        long value) {
    // Thay bằng logic nghiệp vụ.
}
~~~

Do fileSize phải chia hết cho recordSize và các cửa sổ trước cửa sổ cuối đều có length là bội số của record size, cửa sổ cuối cũng kết thúc tại ranh giới record. Ví dụ không bao gồm header; nếu có header, hãy kiểm tra fileSize - dataStart chia hết cho record size và bắt đầu mapping tại dataStart.

### Khi record không chia hết cửa sổ

Nếu dùng cửa sổ 64 MiB cho record 20 byte, phần dư có thể khiến record cuối cửa sổ bị chia đôi. Không được parse phần đầu ở cửa sổ hiện tại rồi coi phần còn lại ở cửa sổ kế tiếp là một record mới.

Có hai chiến lược:

- Điều chỉnh cửa sổ thành bội số của record size.
- Giữ lại phần byte cuối chưa đủ record, ghép với byte đầu của cửa sổ tiếp theo rồi mới parse.

Với record fixed-size, chiến lược thứ nhất thường đơn giản và ít lỗi hơn.

## 7. Record variable-length và dữ liệu qua ranh giới cửa sổ

Record variable-length thường có header chứa độ dài rồi tới payload:

~~~text
[length: 4 bytes][payload: length bytes]
[length: 4 bytes][payload: length bytes]
...
~~~

Một record có thể bắt đầu ở cuối cửa sổ hiện tại nhưng kết thúc ở cửa sổ tiếp theo. Parser cần biết record bắt đầu ở offset nào và có đủ toàn bộ byte chưa; không được giả định mỗi cửa sổ là một đơn vị dữ liệu độc lập.

### Chiến lược carry-over

Giữ phần byte cuối chưa tạo thành record hoàn chỉnh, rồi ghép phần đó với đầu cửa sổ tiếp theo:

1. Đưa carry từ vòng trước vào đầu buffer tạm.
2. Nối byte của cửa sổ hiện tại.
3. Parse các record hoàn chỉnh theo framing.
4. Giữ lại phần byte cuối chưa đủ header hoặc payload.
5. Chuyển carry sang vòng tiếp theo.
6. Sau cửa sổ cuối, nếu carry còn dữ liệu thì báo record bị cắt hoặc xử lý theo quy tắc format.

Ví dụ logic:

~~~text
carry = empty

for each mapped window:
    input = carry + bytes(window)
    cursor = start(input)

    while input contains complete header:
        length = readLength(input, cursor)
        validate 0 <= length <= MAX_RECORD_SIZE

        if input does not contain the whole payload:
            break

        parseRecord(input, cursor, length)
        cursor = cursor + headerSize + length

    carry = input[cursor .. end]

after last window:
    if carry is not empty:
        report incomplete trailing record
~~~

Cần giới hạn MAX_RECORD_SIZE trước khi cấp phát hoặc giữ carry. Nếu format không có giới hạn record, một record có thể lớn gần bằng tệp; khi đó nên thiết kế parser streaming hoặc dùng vùng tạm trên đĩa thay vì giữ payload vô hạn trong RAM.

### Không xử lý lặp phần overlap

Một biến thể là map các cửa sổ có phần overlap. Nếu cửa sổ kế tiếp đọc lại byte cuối của cửa sổ trước, parser phải chỉ xử lý record có start offset nằm trong vùng mới của cửa sổ hiện tại. Nếu không, record trong vùng overlap sẽ bị xử lý hai lần.

Carry-over thường dễ kiểm soát hơn khi parser đọc tuần tự. Overlap có thể hữu ích cho thuật toán tìm kiếm pattern cần nhìn trước một số byte xác định.

## 8. Offset alignment và granularity của hệ điều hành

Một số API native của hệ điều hành yêu cầu offset mapping phải căn theo allocation granularity. Windows và các hệ POSIX có các quy tắc granularity khác nhau. Khi gọi trực tiếp native mapping API qua JNI hoặc lời gọi native tự viết bằng FFM, ứng dụng có thể phải làm tròn offset xuống boundary phù hợp rồi cộng phần delta để xác định vị trí dữ liệu thực.

Với Java FileChannel.map, hãy truyền offset logic của tệp; implementation của JDK xử lý chi tiết căn chỉnh cần thiết ở tầng hệ điều hành. Không tự làm tròn offset trong ứng dụng rồi quên cộng lại delta, vì điều đó có thể khiến parser đọc sai byte đầu tiên. Chỉ tự căn chỉnh khi dùng API native có hợp đồng yêu cầu rõ ràng.

### Căn chỉnh theo record khác với căn chỉnh OS

Hai loại alignment giải quyết hai vấn đề khác nhau:

- **OS mapping alignment:** điều kiện để native mapping bắt đầu ở offset được hỗ trợ.
- **Record alignment:** bảo đảm cửa sổ bắt đầu/kết thúc tại ranh giới record của định dạng dữ liệu.

Java FileChannel xử lý alignment của OS; ứng dụng vẫn cần xử lý record alignment. Với record fixed-size, chọn dataStart và windowSize sao cho các cửa sổ nằm trên ranh giới record.

### Ví dụ tính offset có kiểm tra overflow

Khi tính vị trí record theo index:

~~~java
static long recordOffset(
        long dataStart,
        long recordNumber,
        long recordSize) {

    if (dataStart < 0 || recordNumber < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("tham số offset không hợp lệ");
    }

    long relative = Math.multiplyExact(recordNumber, recordSize);
    return Math.addExact(dataStart, relative);
}
~~~

Math.multiplyExact và Math.addExact ném ArithmeticException nếu phép tính vượt giới hạn long. Có thể chuyển lỗi này thành IOException hoặc lỗi định dạng tùy tầng ứng dụng.

## 9. Truy cập ngẫu nhiên bằng cửa sổ

Với truy cập ngẫu nhiên, ứng dụng có thể tính cửa sổ chứa một offset toàn cục:

\[
windowIndex = \left\lfloor \frac{absoluteOffset}{windowSize} \right\rfloor
\]

\[
windowStart = windowIndex \times windowSize
\]

\[
localIndex = absoluteOffset - windowStart
\]

Ví dụ:

~~~text
windowSize = 64 MiB
absoluteOffset = 150 MiB

windowIndex = 2
windowStart = 128 MiB
localIndex = 22 MiB
~~~

Chỉ số localIndex nằm trong khoảng int vì nó nhỏ hơn windowSize. Tuy nhiên, phải kiểm tra absoluteOffset nằm trong [0, fileSize) trước khi tính.

### Cache cửa sổ

Nếu truy cập lặp lại cùng các vùng, có thể giữ một cache giới hạn số cửa sổ đang dùng. Cache cần có chính sách eviction và quản lý vòng đời mapping:

- Giới hạn số cửa sổ hoặc tổng dung lượng mapping.
- Không evict cửa sổ đang được thread khác sử dụng.
- Không giữ tham chiếu tới mapping đã bị loại khỏi cache nếu muốn mapping được giải phóng.
- Tránh map cùng một vùng nhiều lần do race; dùng khóa hoặc atomic cache population.
- Với truy cập ngẫu nhiên, benchmark cache hit rate và page faults, không chỉ đo số lần gọi map.

Không tạo một map cho mỗi record. Việc map/unmap quá thường xuyên có thể tốn hơn lợi ích của memory mapping. Nên map theo vùng đủ lớn quanh dữ liệu có locality.

### Primitive nằm qua ranh giới cửa sổ

Một số giá trị như long hoặc header nhiều byte có thể bắt đầu ở những byte cuối của cửa sổ. Trước khi gọi getLong(localIndex), cần chắc rằng localIndex + Long.BYTES không vượt quá limit. Nếu vượt, đọc phần còn lại từ cửa sổ hiện tại và phần tiếp theo từ cửa sổ kế tiếp, hoặc dùng một buffer nhỏ để ghép byte.

Không giả định mọi offset trong tệp đều đã căn theo kích thước primitive. ByteBuffer có thể đọc primitive tại offset bất kỳ nếu đủ byte, nhưng ứng dụng phải tôn trọng format và kiểm tra bounds.

## 10. Byte order và cách đọc dữ liệu

ByteBuffer mặc định dùng BIG_ENDIAN. Định dạng tệp phải quy định rõ byte order; không dựa vào kiến trúc CPU của máy chạy ứng dụng.

~~~java
window.order(ByteOrder.LITTLE_ENDIAN);
long id = window.getLong(localOffset);
int flags = window.getInt(localOffset + Long.BYTES);
~~~

Nếu mỗi cửa sổ được tạo mới, thiết lập byte order trên từng buffer. Nếu dùng duplicate hoặc slice, kiểm tra quy tắc byte order của view và đặt order rõ ràng sau khi tạo view thay vì giả định cấu hình sẽ được giữ như mong muốn.

Các phép đọc tuyệt đối như getInt(index) và getLong(index) không thay đổi position. Điều này hữu ích khi nhiều đoạn code cùng đọc một cửa sổ. Ngược lại, get() theo position làm thay đổi trạng thái cursor; không dùng chung cursor mutable giữa các thread nếu không đồng bộ.

### Kiểm tra bounds trước khi parse

Với một primitive có kích thước n byte:

~~~java
static void requireRange(
        int index,
        int length,
        int capacity) {

    if (index < 0 || length < 0 || index > capacity - length) {
        throw new IndexOutOfBoundsException("vùng đọc vượt cửa sổ");
    }
}
~~~

Công thức index > capacity - length tránh phép cộng index + length có thể overflow. Chỉ sau khi kiểm tra mới đọc dữ liệu. Nếu thiếu byte ở cuối cửa sổ, parser phải chuyển sang logic cross-window thay vì cố đọc vượt bounds.

## 11. Chọn MapMode và hiểu ngữ nghĩa ghi

FileChannel hỗ trợ ba chế độ mapping phổ biến:

| MapMode | Ý nghĩa | Ghi qua buffer |
|---|---|---|
| READ_ONLY | Mapping chỉ đọc | Không được ghi |
| READ_WRITE | Mapping chia sẻ với tệp | Thay đổi có thể được ghi về tệp |
| PRIVATE | Copy-on-write | Thay đổi không ghi về tệp gốc và không chia sẻ như READ_WRITE |

Để chỉ scan dữ liệu, ưu tiên READ_ONLY. Để cập nhật tệp qua mapping, mở FileChannel với quyền READ và WRITE phù hợp, map READ_WRITE, sau đó dùng force theo durability protocol.

### force không phải transaction

MappedByteBuffer.force() yêu cầu ghi các thay đổi của mapping về thiết bị lưu trữ theo hợp đồng API. Tuy nhiên:

- force không biến nhiều vùng ghi thành một transaction nguyên tử.
- force không bảo đảm các file liên quan khác đã được commit.
- force không thay thế WAL, checksum hoặc commit marker.
- Thứ tự force data, manifest và directory metadata vẫn cần được thiết kế.
- Hành vi độ bền cuối cùng còn phụ thuộc filesystem, thiết bị và nền tảng.

Nếu ứng dụng sửa nhiều cửa sổ hoặc nhiều tệp, cần một protocol transaction riêng. Ví dụ ghi WAL trước, force WAL theo write-ahead rule, áp dụng data mapping, force data, rồi mới công bố commit/checkpoint theo đúng thiết kế. Không dùng một lệnh force đơn lẻ để tuyên bố toàn bộ thao tác đã atomic.

### Tránh ghi qua mapping khi cấu trúc tệp đang thay đổi

Mapped file phù hợp nhất khi kích thước và layout của vùng đang xử lý ổn định. Không truncate tệp khi còn mapping đang được sử dụng. Nếu một process khác truncate hoặc thay đổi file phía dưới mapping, hành vi truy cập vùng đã bị cắt có thể không xác định hoặc gây lỗi phụ thuộc hệ điều hành.

Với dữ liệu thay đổi thường xuyên, immutable generation hoặc file mới rồi atomic publish thường dễ kiểm soát hơn sửa cấu trúc của tệp đang được map.

## 12. MemorySegment và mapping có kích thước long từ Java 22

Từ Java 22, FileChannel có overload map nhận Arena và trả về MemorySegment. MemorySegment hỗ trợ kích thước và offset kiểu long, vì vậy không bị giới hạn chỉ số int như MappedByteBuffer. Điều này cho phép biểu diễn một vùng mapping lớn hơn 2 GiB nếu hệ điều hành, JVM và không gian địa chỉ cho phép.

Tuy nhiên, vẫn có lý do để chia cửa sổ ngay cả khi dùng MemorySegment:

- Giữ working set và thời gian sống mapping có giới hạn.
- Giải phóng mapping xác định bằng cách đóng Arena.
- Hạn chế số trang được truy cập trong một giai đoạn.
- Phù hợp với xử lý tuần tự, checkpoint và retry theo từng vùng.
- Tránh phụ thuộc vào khả năng ánh xạ một vùng rất lớn trên mọi nền tảng.

### Ví dụ quét từng cửa sổ bằng MemorySegment

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanWithMemorySegment(
        Path path,
        long windowSize) throws IOException {

    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize phải lớn hơn 0");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            long length = Math.min(windowSize, fileSize - offset);

            try (Arena arena = Arena.ofConfined()) {
                MemorySegment window = channel.map(
                    FileChannel.MapMode.READ_ONLY,
                    offset,
                    length,
                    arena
                );

                for (long local = 0;
                        local < window.byteSize();
                        local++) {

                    byte value = window.get(
                        ValueLayout.JAVA_BYTE,
                        local
                    );

                    consumeByte(offset + local, value);
                }
            }

            offset += length;
        }
    }
}
~~~

Mỗi cửa sổ có một Arena riêng. Khi rời khỏi khối try-with-resources, Arena được đóng và MemorySegment không còn được phép truy cập; vòng lặp sau tạo mapping mới. Cách này giúp quản lý lifetime rõ ràng hơn so với MappedByteBuffer truyền thống.

Đây vẫn là ví dụ quét byte đơn giản. Với record, hãy dùng cùng nguyên tắc fixed-size alignment hoặc carry-over đã trình bày ở trên. MemorySegment có chỉ số long, nhưng không loại bỏ việc kiểm tra bounds, record framing, byte order hay tính nhất quán của dữ liệu.

### Khi nào dùng API nào?

| Tiêu chí | MappedByteBuffer | MemorySegment với Arena |
|---|---|---|
| Phiên bản Java | Có từ lâu | Java 22 trở lên |
| Chỉ số truy cập | int | long |
| Kích thước một vùng | Bị giới hạn bởi Integer.MAX_VALUE | Có thể lớn hơn 2 GiB nếu nền tảng cho phép |
| Quản lý lifetime | Mapping thường được giải phóng khi buffer không còn reachable và GC xử lý | Đóng Arena để kết thúc lifetime xác định |
| Hệ sinh thái cũ | Tương thích rộng | Cần runtime mới hơn |
| Chia cửa sổ | Cần thiết với tệp lớn hơn giới hạn buffer | Vẫn hữu ích để giới hạn working set và lifetime |

Không nâng cấp API chỉ để tránh chia cửa sổ. Nếu yêu cầu là giới hạn tài nguyên và xử lý từng vùng có thể retry, windowing vẫn là thiết kế phù hợp trên cả hai API.

## 13. Quản lý vòng đời mapping

Vòng đời mapping khác với vòng đời FileChannel. Đóng FileChannel không có nghĩa các MappedByteBuffer đã được tạo từ channel đó lập tức bị unmap; mapping có thể tiếp tục hợp lệ trong khi buffer còn được giữ.

### MappedByteBuffer và giải phóng mapping

Với MappedByteBuffer truyền thống:

- Giữ tham chiếu tới buffer đồng nghĩa mapping có thể còn tồn tại.
- Bỏ tham chiếu không bảo đảm unmap xảy ra ngay lập tức; thời điểm phụ thuộc garbage collector.
- Java không cung cấp một API public phổ quát để unmap MappedByteBuffer ngay lập tức.
- Không dựa vào System.gc() để giải phóng mapping theo thời hạn.
- Tránh dùng reflection, Unsafe hoặc API nội bộ của JDK để ép unmap; chúng không phải hợp đồng portable và có thể hỏng khi đổi phiên bản Java.

Vì vậy, hãy thiết kế sao cho số mapping sống đồng thời luôn nhỏ. Dùng một cửa sổ, xử lý xong thì bỏ tham chiếu và không lưu buffer cũ trong cache không giới hạn.

Nếu cần giải phóng mapping có thời điểm xác định, cân nhắc FileChannel.map với Arena và MemorySegment từ Java 22.

### Đóng channel không thay thế lifetime mapping

Có thể đóng FileChannel sau khi map nhưng mapping đã tạo vẫn có thể được truy cập theo hợp đồng của MappedByteBuffer. Điều đó không có nghĩa nên đóng channel tùy tiện; channel vẫn cần mở để tạo cửa sổ tiếp theo và thực hiện các thao tác I/O khác.

Quy trình thông thường:

1. Mở FileChannel.
2. Đọc kích thước hoặc metadata cần thiết.
3. Map một cửa sổ.
4. Xử lý cửa sổ.
5. Bỏ tham chiếu đến cửa sổ nếu không còn dùng.
6. Map cửa sổ tiếp theo.
7. Đóng channel khi không còn thao tác I/O.
8. Với Arena, đóng Arena sau khi mọi truy cập tới segment kết thúc.

Không để một thread tiếp tục đọc buffer sau khi thread quản lý đã đóng Arena của MemorySegment.

## 14. Thread safety và khóa liên tiến trình

MappedByteBuffer là buffer có trạng thái position, limit và mark. Những trạng thái này có thể bị thay đổi bởi các thao tác tương đối như get(), put() hoặc position(). Không nên cho nhiều thread cùng dùng một cursor mutable nếu không đồng bộ.

Các lựa chọn:

- Dùng absolute get(index)/put(index) để không thay đổi position chung.
- Tạo duplicate hoặc slice cho từng thread để có position/limit riêng; nội dung vẫn tham chiếu cùng vùng mapping.
- Phân chia các vùng byte không chồng lấn giữa các writer.
- Đồng bộ bằng lock hoặc transaction manager nếu nhiều thread cập nhật cùng record.
- Không giả định FileLock tự động khóa mọi truy cập memory-mapped; các process phải tuân thủ cùng giao thức khóa.

### FileLock không phải khóa bộ nhớ tự động

FileLock phối hợp truy cập file giữa các process theo cơ chế của hệ điều hành. Tính chất advisory hay mandatory phụ thuộc nền tảng; nên thiết kế theo hướng advisory để portable. Một process không lấy lock vẫn có thể truy cập mapping nếu nó bỏ qua giao thức. Khóa chỉ có tác dụng khi mọi bên cùng tuân thủ.

FileLock cũng không thay thế khóa thread trong cùng JVM: khóa file được giữ thay mặt cho JVM, không phải primitive để serialize các thread. Dùng ReentrantLock, ReadWriteLock hoặc transaction manager cho đồng bộ nội bộ; dùng FileLock như một phần của protocol liên tiến trình khi cần.

Nếu ứng dụng cần ghi đồng thời:

1. Xác định vùng byte hoặc record được bảo vệ.
2. Lấy khóa theo thứ tự ổn định để tránh deadlock.
3. Kiểm tra version/sequence trước khi sửa.
4. Ghi dữ liệu và metadata theo transaction protocol.
5. Force khi cần durability.
6. Nhả khóa sau khi trạng thái được công bố.

Nếu nhiều process cùng ghi, cần thêm kiểm thử tích hợp liên tiến trình. Đồng bộ thread trong một JVM không bảo vệ được process khác.

## 15. Tệp bị thay đổi trong lúc mapping

Windowed mapping cần một giả định rõ về tính ổn định của tệp. Cách đơn giản và an toàn nhất là map một immutable generation: writer tạo file/generation mới, force và publish metadata mới; reader tiếp tục đọc generation cũ cho tới khi hoàn tất.

Nếu buộc phải đọc tệp đang thay đổi, cần xác định protocol:

- Kích thước tệp được cố định trong thời gian reader xử lý hay có thể tăng?
- Writer chỉ append hay được phép sửa byte cũ?
- Reader có thể nhìn thấy record đang ghi dở không?
- Khi nào record được coi là committed?
- Có sequence/version/checksum để phát hiện record đang thay đổi không?
- Khi nào writer được phép truncate hoặc thay thế file?

### Không truncate vùng đang được map

Truncate một tệp trong khi có mapping đang hoạt động có thể khiến truy cập vùng đã bị cắt có hành vi không xác định hoặc gây lỗi phụ thuộc nền tảng. Không dùng truncate như cách giải phóng dung lượng trong khi reader còn giữ mapping.

Nếu cần thay thế dữ liệu:

1. Tạo file mới trong cùng store.
2. Ghi đầy đủ nội dung và metadata.
3. Force file theo durability protocol.
4. Publish pointer/generation mới bằng atomic protocol phù hợp.
5. Chờ reader cũ kết thúc.
6. Sau đó mới cleanup file/generation cũ theo retention.

### Snapshot fileSize một lần hay đọc lại?

Với scan trên immutable file, đọc channel.size() một lần rồi xử lý đúng phạm vi đó. Nếu file có thể append trong khi scan, phải định nghĩa rõ muốn xử lý tới kích thước tại thời điểm bắt đầu hay theo đuổi dữ liệu mới. Không tự ý tăng giới hạn trong vòng lặp mà không có quy tắc commit record.

## 16. Lỗi và điều kiện biên cần xử lý

Mapping có thể thất bại vì tham số không hợp lệ, channel không có quyền, filesystem không hỗ trợ hoặc tài nguyên hệ thống không đủ. Không map vùng vượt quá fileSize đã xác minh: với một số mode/quyền mở, vùng vượt EOF có thể làm tệp được mở rộng với nội dung mới không xác định thay vì chỉ báo lỗi.

| Trường hợp | Cách xử lý |
|---|---|
| Tệp rỗng | Không tạo mapping |
| Offset âm hoặc vượt fileSize | Từ chối trước khi gọi map |
| Window size bằng 0 hoặc âm | Từ chối |
| Cửa sổ cuối ngắn hơn mục tiêu | Map đúng số byte còn lại |
| File size thay đổi bất ngờ | Dừng hoặc xử lý theo protocol tăng trưởng đã định nghĩa |
| Tệp bị truncate khi đang map | Xem là vi phạm giả định; không tiếp tục truy cập vùng bị cắt |
| Channel không có quyền đọc/ghi | Mở channel đúng option hoặc báo lỗi |
| Vùng map vượt EOF | Không gọi map; tính length từ fileSize - offset để tránh mở rộng tệp ngoài ý muốn |
| Hết không gian địa chỉ/tài nguyên mapping | Giảm cửa sổ, giảm mapping đồng thời hoặc dùng I/O thông thường |
| Record cuối không đầy đủ | Báo corruption/truncation hoặc xử lý theo format |
| Offset arithmetic overflow | Dùng Math.addExact/multiplyExact và báo lỗi |
| Checksum record sai | Không tiêu thụ record như dữ liệu hợp lệ |

Không nên bắt mọi RuntimeException hoặc OutOfMemoryError rồi âm thầm giảm kích thước cửa sổ. Chọn window size có giới hạn từ đầu, bắt các lỗi I/O có thể phục hồi và báo lỗi tài nguyên nghiêm trọng rõ ràng. Nếu một mapping thất bại, không được tiếp tục từ offset kế tiếp vì có thể bỏ qua dữ liệu.

## 17. Kiểm thử windowed mapping

Kiểm thử cần tập trung vào phép tính offset, ranh giới cửa sổ, dữ liệu cuối tệp và lifetime mapping. Một file nhỏ có thể kiểm tra logic cơ bản, nhưng không chứng minh ứng dụng xử lý đúng offset vượt 2 GiB. Nên có test dùng sparse file lớn để tránh phải ghi hàng gigabyte dữ liệu thật.

### Ma trận test

| Kịch bản | Điều cần xác minh |
|---|---|
| Tệp rỗng | Không gọi map và scan kết thúc bình thường |
| Tệp nhỏ hơn một cửa sổ | Chỉ một mapping có đúng length |
| Kích thước đúng một cửa sổ | Không tạo cửa sổ rỗng ở cuối |
| Kích thước lớn hơn cửa sổ một byte | Cửa sổ cuối có length 1 |
| Nhiều cửa sổ và cửa sổ cuối ngắn | Không bỏ sót hoặc đọc lặp byte |
| Offset vượt Integer.MAX_VALUE | Offset toàn cục vẫn dùng long chính xác |
| Record fixed-size chia hết cửa sổ | Mỗi record được parse đúng một lần |
| Record variable-length băng qua cửa sổ | Carry/overlap xử lý đúng, không lặp record |
| Record cuối bị cắt | Báo lỗi định dạng hoặc incomplete tail |
| Header chứa offset không hợp lệ | Từ chối trước khi map dữ liệu |
| Byte order khác mặc định | Giá trị parse đúng theo format |
| File thay đổi hoặc truncate khi map | Phát hiện/tuân thủ policy, không âm thầm bỏ dữ liệu |
| READ_WRITE và force | Thay đổi đọc lại được theo durability contract |
| Nhiều thread truy cập | Không dùng chung cursor mutable không đồng bộ |
| MemorySegment và Arena | Không truy cập segment sau khi Arena đóng |

### Tạo sparse file để kiểm tra offset lớn

Trên filesystem hỗ trợ sparse file, có thể đặt vị trí channel tới offset lớn rồi ghi một byte. Hệ thống file có thể tạo khoảng trống logic mà không cần ghi mọi byte ở giữa. Hành vi và dung lượng thực tế phụ thuộc filesystem.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createSparseTestFile(
        Path path,
        long finalOffset) throws IOException {

    if (finalOffset < 0) {
        throw new IllegalArgumentException("finalOffset âm");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        channel.position(finalOffset);
        channel.write(ByteBuffer.wrap(new byte[] { 0x5A }));
        channel.force(true);
    }
}
~~~

Sau đó kiểm tra kích thước file là finalOffset + 1, scan các cửa sổ và xác minh byte ở cuối được đọc đúng. Với tệp lớn hơn 2 GiB, bài test phải xác nhận offset cuối vẫn là long và không bị ép về int.

### Test cửa sổ cuối và không đọc lặp

Tạo một file nhỏ có nội dung byte dễ nhận diện, chọn window size không chia hết kích thước file, rồi quét và ghi nhận mọi absoluteOffset đã đọc. Kết quả mong đợi:

- Mỗi offset từ 0 tới fileSize - 1 xuất hiện đúng một lần.
- Không có offset âm hoặc lớn hơn fileSize - 1.
- Tổng số byte được xử lý bằng fileSize.
- Cửa sổ cuối không đọc quá EOF.

### Test force với mapping ghi được

Dùng tệp tạm và FileChannel mở READ, WRITE. Map READ_WRITE một vùng nhỏ, ghi giá trị, gọi force(), đóng tài nguyên rồi mở lại file bằng FileChannel.read để xác minh nội dung. Test này xác minh hành vi trên môi trường chạy; nó không chứng minh mọi thiết bị/filesystem có cùng bảo đảm khi mất điện.

### Test trên nhiều hệ điều hành

Chạy test mapping, thay thế file, locking và cleanup trên Windows và Linux/macOS nếu ứng dụng hỗ trợ các nền tảng đó. Hành vi xóa/rename file còn mapping, giới hạn tài nguyên và thời điểm unmap có thể khác nhau giữa hệ điều hành. Không dựa vào hành vi quan sát được trên một nền tảng như hợp đồng portable.

## 18. Hiệu năng và khi nào không nên dùng memory mapping

Memory mapping có thể hữu ích cho truy cập ngẫu nhiên, cấu trúc dữ liệu lớn và file được đọc lặp lại. Nhưng nó không tự động nhanh hơn FileChannel.read.

### Khi windowed mapping phù hợp

- Đọc ngẫu nhiên nhiều vị trí trong file có cấu trúc ổn định.
- Scan tuần tự các vùng lớn mà muốn tránh sao chép dữ liệu qua nhiều tầng buffer.
- File lớn hơn giới hạn của một MappedByteBuffer.
- Dữ liệu có thể chia thành partition hoặc record theo offset.
- Có thể kiểm soát lifetime mapping và consistency của file.

### Khi FileChannel.read có thể phù hợp hơn

- Tác vụ chỉ đọc một lần, tuần tự, không cần random access.
- Ứng dụng cần kiểm soát rõ số byte đọc vào buffer.
- File bị ghi/truncate thường xuyên.
- Cần pipeline streaming với backpressure.
- Mapping tạo page fault hoặc resource overhead lớn hơn lợi ích.
- Muốn xử lý dữ liệu qua network/filesystem mà mapping không được hỗ trợ hiệu quả.

### Các phép đo nên theo dõi

- Tổng thời gian scan và throughput.
- P50/P95/P99 latency cho truy cập ngẫu nhiên.
- Số lần tạo mapping và số mapping đang sống.
- Page faults và resident set size nếu nền tảng cung cấp.
- CPU time trong parser và thời gian chờ I/O.
- Tỷ lệ cache hit nếu dùng window cache.
- Thời gian force và độ trễ publish nếu có ghi.
- Sự khác biệt giữa cold-cache và warm-cache.

Không tối ưu chỉ dựa vào throughput trung bình. Một cửa sổ lớn có thể cải thiện scan tuần tự nhưng làm tăng latency hoặc memory pressure khi nhiều worker chạy đồng thời.

## 19. Checklist triển khai

Trước khi map:

- Chụp fileSize hoặc xác định rõ policy nếu file có thể tăng.
- Xác minh file header, format version và dataStart.
- Xác định record size, byte order và giới hạn record.
- Chọn window size nhỏ hơn Integer.MAX_VALUE nếu dùng MappedByteBuffer.
- Kiểm tra offset, length và phép tính long không overflow.
- Không map vùng vượt quá fileSize đã xác minh.

Trong lúc xử lý:

- Dùng long cho offset toàn tệp.
- Dùng int chỉ cho chỉ số trong MappedByteBuffer.
- Tính length của cửa sổ cuối bằng số byte còn lại.
- Xử lý record cắt qua ranh giới bằng alignment, carry hoặc overlap có kiểm soát.
- Không parse record trước khi đủ header và payload.
- Không giữ mapping cũ trong cache không giới hạn.
- Thiết lập byte order rõ ràng.
- Không chia sẻ position/limit mutable giữa các thread.
- Đồng bộ các writer và không truncate file đang được map.

Khi kết thúc:

- Force mapping ghi được theo durability protocol nếu cần.
- Đóng FileChannel và các Arena đúng vòng đời.
- Không dựa vào System.gc để unmap MappedByteBuffer.
- Chỉ cleanup/replace file cũ khi không còn reader sử dụng.
- Kiểm tra lại checksum, length hoặc version nếu protocol yêu cầu.
- Ghi nhận lỗi mapping và offset thất bại để có thể điều tra.

## 20. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Map toàn bộ file nhiều gigabyte vào một MappedByteBuffer | Vượt giới hạn buffer hoặc cạn tài nguyên mapping | Chia thành cửa sổ có kích thước giới hạn |
| Dùng int cho offset toàn file | Overflow khi file vượt 2 GiB | Dùng long cho offset toàn cục |
| Ép length long sang int trước khi giới hạn | Tràn số hoặc length âm | Min với windowSize rồi mới cast |
| Map cửa sổ cuối đủ kích thước mục tiêu dù vượt EOF | Lỗi mapping hoặc truy cập vùng không hợp lệ | Dùng min(windowSize, fileSize - offset) |
| Không xử lý file rỗng | Tạo mapping không cần thiết hoặc đi vào vòng lặp sai | Bỏ qua mapping khi fileSize bằng 0 |
| Giả định record không qua ranh giới | Parse sai hoặc bỏ byte | Căn chỉnh theo record hoặc carry dữ liệu |
| Dùng byte order mặc định | Đọc sai giá trị trên format khác endian | Đặt ByteOrder theo format |
| Cộng offset bằng phép tính không kiểm tra | Overflow ở file rất lớn | Dùng Math.addExact/multiplyExact |
| Giữ mọi MappedByteBuffer trong List | Mapping tồn tại lâu và tiêu thụ tài nguyên | Giới hạn mapping đồng thời |
| Nghĩ đóng FileChannel sẽ unmap buffer | Mapping cũ vẫn có thể tồn tại | Quản lý reference; cân nhắc Arena/MemorySegment |
| Gọi System.gc để unmap | Không xác định và phụ thuộc GC | Thiết kế lifetime; dùng Arena nếu cần deterministic close |
| Truncate file khi mapping còn hoạt động | Truy cập vùng bị cắt có thể lỗi hoặc không xác định | Immutable generation và cleanup sau khi reader kết thúc |
| Dùng force như commit nguyên tử | Nhiều file/record vẫn có thể ở trạng thái dở | Dùng WAL và transaction protocol |
| Cho nhiều thread dùng chung position | Cursor race và đọc sai byte | Absolute access hoặc duplicate/slice riêng |
| Nghĩ FileLock tự bảo vệ mọi mapping | Process không tuân thủ lock vẫn có thể ghi | Giao thức khóa liên tiến trình thống nhất |
| Chọn cửa sổ chỉ theo RAM | Có thể tăng page fault hoặc số lần map | Benchmark theo workload và hệ điều hành |

## 21. Nguyên tắc cần nhớ

- Windowed mapping ánh xạ từng vùng của file thay vì tạo một buffer cho toàn bộ file.
- Offset toàn cục phải dùng long; chỉ số trong MappedByteBuffer dùng int.
- Kích thước mỗi MappedByteBuffer không vượt Integer.MAX_VALUE; nên chọn nhỏ hơn đáng kể.
- Cửa sổ cuối chỉ map số byte còn lại.
- Tệp rỗng không cần mapping.
- Căn chỉnh cửa sổ theo record format; FileChannel xử lý chi tiết OS mapping alignment.
- Record variable-length cần carry hoặc overlap có kiểm soát.
- Đặt byte order rõ ràng và kiểm tra bounds trước khi parse.
- MappedByteBuffer không có public deterministic unmap; Java 22+ có thể dùng MemorySegment và Arena.
- FileChannel đóng không đồng nghĩa mapping cũ lập tức bị giải phóng.
- Không truncate file khi còn mapping đang được sử dụng.
- force hỗ trợ ghi dữ liệu mapping nhưng không thay thế transaction/WAL.
- FileLock chỉ hiệu quả khi mọi process tuân thủ cùng giao thức.
- Benchmark với FileChannel.read và nhiều window size trước khi quyết định.
- Kiểm thử sparse file vượt 2 GiB, cửa sổ cuối, record băng qua boundary và thay đổi file đồng thời.

## Bài tập tự kiểm tra

1. Vì sao MappedByteBuffer không thích hợp để biểu diễn toàn bộ tệp có kích thước nhiều gigabyte?
2. Vì sao offset toàn tệp cần kiểu long nhưng local index trong buffer dùng int?
3. Cách tính length của cửa sổ cuối để tránh map vượt EOF là gì?
4. Vì sao không nên gọi map khi fileSize bằng 0?
5. Kích thước cửa sổ ảnh hưởng thế nào tới số lần mapping và working set?
6. Vì sao cửa sổ cho record fixed-size nên là bội số của recordSize?
7. Nếu một record variable-length băng qua hai cửa sổ, parser cần làm gì?
8. Java FileChannel.map xử lý OS mapping alignment như thế nào?
9. Vì sao cần thiết lập ByteOrder rõ ràng?
10. Vì sao không được ép absoluteOffset sang int?
11. MemorySegment với Arena từ Java 22 khác MappedByteBuffer ở điểm nào?
12. Vì sao đóng FileChannel không bảo đảm MappedByteBuffer được unmap ngay?
13. Tại sao System.gc không phải giải pháp quản lý mapping lifetime?
14. force của MappedByteBuffer không bảo đảm điều gì?
15. Vì sao truncate file khi mapping còn hoạt động là nguy hiểm?
16. FileLock có tự động ngăn process khác ghi vào mapping không?
17. Những test nào cần có để xác minh offset lớn hơn Integer.MAX_VALUE?
18. Khi nào FileChannel.read có thể phù hợp hơn memory mapping?

Chia cửa sổ giúp xử lý tệp lớn bằng cách tách offset toàn cục khỏi chỉ số cục bộ và giới hạn vùng được ánh xạ tại một thời điểm. Thiết kế đúng không chỉ là chọn một con số window size; còn phải bảo đảm ranh giới record, byte order, lifetime mapping, đồng bộ writer và durability protocol. Khi các điều kiện này được xác định rõ và kiểm thử trên tệp lớn thực tế, windowed mapping trở thành một kỹ thuật hữu ích mà không biến giới hạn bộ nhớ hay hành vi hệ điều hành thành nguồn lỗi khó đoán.
