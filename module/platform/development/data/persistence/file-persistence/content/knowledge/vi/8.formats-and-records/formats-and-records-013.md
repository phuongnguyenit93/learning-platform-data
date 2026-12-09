# Tách bộ mã hóa dữ liệu khỏi cơ chế đọc ghi tệp

Một ứng dụng lưu đối tượng xuống tệp thường thực hiện hai công việc khác nhau: chuyển đối tượng thành byte theo một định dạng, rồi chuyển những byte đó đến nơi lưu trữ. Khi đọc, ứng dụng thực hiện chiều ngược lại: lấy byte từ tệp và giải mã thành đối tượng. Nếu hai công việc này nằm chung trong một lớp, mã nghiệp vụ sẽ phụ thuộc đồng thời vào đường dẫn, API I/O, charset, cấu trúc bản ghi và cách tuần tự hóa.

Tách **bộ mã hóa dữ liệu** (*codec* hoặc serializer/deserializer) khỏi **cơ chế đọc ghi tệp** giúp mỗi phần có một trách nhiệm rõ ràng. Codec quyết định dữ liệu được biểu diễn thế nào; lớp lưu trữ quyết định byte được đọc, ghi, đồng bộ, khóa và phục hồi ra sao. Nhờ ranh giới này, có thể đổi JSON sang nhị phân mà không viết lại quy trình lưu tệp, hoặc đổi nơi lưu trữ mà không thay đổi schema.

Trong Java, `Path`, `Files`, `InputStream`, `OutputStream` và `FileChannel` thuộc lớp truy cập lưu trữ. `ByteBuffer`, `DataInputStream`, `DataOutputStream`, charset và thư viện định dạng có thể được dùng bên trong codec. Bài học này trình bày cách thiết kế hai phần, hợp đồng API, quyền sở hữu stream, xử lý lỗi, ghi nguyên tử và kiểm thử độc lập.

## 1. Hai trách nhiệm khác nhau

Một lần lưu dữ liệu có thể chia thành hai giai đoạn:

1. **Mã hóa:** chuyển mô hình ứng dụng thành chuỗi byte theo schema đã chọn.
2. **Lưu trữ:** ghi chuỗi byte vào tệp theo chính sách về tạo tệp, thay thế, append, đồng bộ và phục hồi.

Khi tải dữ liệu, thứ tự đảo ngược:

1. **Đọc:** lấy byte từ tệp và kiểm tra giới hạn I/O.
2. **Giải mã:** phân tích byte theo phiên bản định dạng và tạo mô hình ứng dụng.

<escape>```text
          Mô hình ứng dụng
                 |
                 v
        +------------------+
        | Codec<T>         |
        | encode / decode  |
        +------------------+
                 |
              byte[]
                 |
                 v
        +------------------+
        | FileStore<T>     |
        | Path / Files     |
        | force / move     |
        +------------------+
                 |
                 v
              Tệp đĩa
```</escape>

Codec không cần biết dữ liệu được lưu trong `accounts.dat`, trong một thư mục tạm hay trên một loại storage khác. Lớp lưu trữ không cần biết `balance` được mã hóa thành JSON, CSV hay 8 byte số nguyên. Hai phần trao đổi với nhau qua một hợp đồng rõ ràng, thường là `byte[]` hoặc stream.

| Thành phần | Trách nhiệm | Không nên sở hữu |
|---|---|---|
| Codec | Schema, encoding, charset, byte order, framing, version, validation | `Path`, tên tệp, thư mục, quyền tệp, khóa liên tiến trình |
| File store | Mở/đóng tài nguyên, đọc/ghi byte, giới hạn kích thước, đồng bộ, thay thế tệp, khóa | Ý nghĩa trường nghiệp vụ và cách chuyển object thành JSON/byte |
| Service nghiệp vụ | Quy tắc nghiệp vụ, thời điểm lưu, xử lý trạng thái thiếu hoặc xung đột | Chi tiết mã hóa byte và thao tác hệ thống tệp |

Ranh giới này làm cho mỗi phần dễ hiểu và dễ kiểm thử. Nó cũng tránh việc codec âm thầm ghi tệp, tạo thư mục hoặc tự quyết định có nên ghi đè dữ liệu hiện tại hay không.

## 2. Thiết kế hợp đồng `Codec<T>`

Với dữ liệu vừa phải, một interface đơn giản có thể nhận và trả `byte[]`:

```java
import java.io.IOException;

public interface Codec<T> {
    byte[] encode(T value) throws IOException;

    T decode(byte[] encoded) throws IOException;
}
```

Hợp đồng này có một số đặc điểm:

- `encode` chỉ tạo biểu diễn byte; nó không tự mở hoặc ghi tệp.
- `decode` chỉ phân tích byte đã nhận; nó không tự đọc đường dẫn.
- Codec có thể báo lỗi định dạng bằng `IOException` hoặc một kiểu lỗi chuyên biệt kế thừa `IOException`.
- Codec không tự quyết định nơi lưu, tên tệp, thời điểm đồng bộ hoặc chính sách backup.
- Caller chịu trách nhiệm giới hạn kích thước byte trước khi cấp phát hoặc giải mã.

Với `byte[]`, ranh giới đầu vào và đầu ra rất rõ: một mảng là toàn bộ tài liệu hoặc bản ghi mà codec chịu trách nhiệm. Cách này thuận tiện cho snapshot nhỏ, cấu hình và bản ghi có kích thước giới hạn. Đổi lại, dữ liệu phải nằm trong RAM dưới dạng byte cùng lúc; không phù hợp với tệp rất lớn nếu phải nạp toàn bộ nội dung.

Một codec tốt cũng nên có các quy tắc ổn định:

- Mã hóa và giải mã dùng cùng schema và cùng quy tắc phiên bản.
- Không phụ thuộc locale, timezone hoặc charset mặc định của máy.
- Kiểm tra trường bắt buộc, miền giá trị và độ dài trước khi tạo đối tượng.
- Không bỏ qua byte dư hoặc dữ liệu không hợp lệ nếu định dạng yêu cầu đúng một tài liệu.
- Có thể xác định rõ liệu cùng một giá trị logic có tạo ra cùng byte hay không. Tính xác định này hữu ích cho checksum, cache và so sánh snapshot.

## 3. Ví dụ codec nhị phân độc lập với tệp

Giả sử ứng dụng lưu một tài khoản với mã định danh, số dư theo đơn vị nhỏ nhất và revision:

```java
public record Account(long id, long balanceMinorUnits, long revision) {}
```

Codec sau mã hóa đối tượng thành một bản ghi nhị phân có magic bytes và version. Nó chỉ làm việc với bộ nhớ:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;

public final class AccountBinaryCodec implements Codec<Account> {
    private static final int MAGIC = 0x41434354; // "ACCT"
    private static final int VERSION = 1;

    @Override
    public byte[] encode(Account account) throws IOException {
        validate(account);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);
            out.writeLong(account.id());
            out.writeLong(account.balanceMinorUnits());
            out.writeLong(account.revision());
        }
        return bytes.toByteArray();
    }

    @Override
    public Account decode(byte[] encoded) throws IOException {
        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(encoded))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("Invalid account file magic");
            }

            int version = in.readUnsignedShort();
            if (version != VERSION) {
                throw new IOException("Unsupported account format: " + version);
            }

            Account account = new Account(
                    in.readLong(),
                    in.readLong(),
                    in.readLong());

            if (in.read() != -1) {
                throw new IOException("Unexpected trailing bytes");
            }

            validate(account);
            return account;
        } catch (EOFException error) {
            throw new IOException("Truncated account record", error);
        }
    }

    private static void validate(Account account) throws IOException {
        if (account.id() <= 0 || account.balanceMinorUnits() < 0
                || account.revision() < 0) {
            throw new IOException("Account fields are outside valid ranges");
        }
    }
}
```

`DataOutputStream` ghi các giá trị primitive theo thứ tự byte big-endian được quy định bởi API. Codec đặt magic và version ở đầu để reader nhận biết loại dữ liệu và cách giải mã. `decode` kiểm tra byte dư nhằm tránh chấp nhận một tệp có nội dung không đúng định dạng mong đợi.

Điểm quan trọng là codec không nhận `Path`, không gọi `Files.readAllBytes` và không quyết định ghi đè tệp. Có thể dùng chính codec này trong kiểm thử bộ nhớ, trong file store, trong một công cụ import hoặc trong một dịch vụ truyền byte qua mạng.

Ví dụ dùng Java record, cần Java 16 trở lên. Với phiên bản Java cũ hơn, có thể thay `Account` bằng một lớp thông thường có constructor và getter.

## 4. Lớp lưu trữ chỉ làm việc với byte

Một file store tổng quát có thể nhận `Path` và `Codec<T>` qua constructor:

```java
import java.io.IOException;
import java.nio.file.Path;

public final class FileStore<T> {
    private static final int MAX_FILE_BYTES = 4 * 1024 * 1024;

    private final Path file;
    private final Codec<T> codec;

    public FileStore(Path file, Codec<T> codec) {
        this.file = file.toAbsolutePath().normalize();
        this.codec = codec;
    }

    public T load() throws IOException {
        byte[] encoded = readBounded(file, MAX_FILE_BYTES);
        return codec.decode(encoded);
    }

    public void save(T value) throws IOException {
        byte[] encoded = codec.encode(value);
        writeAtomically(file, encoded);
    }
}
```

Đây là khung để thể hiện ranh giới trách nhiệm. `readBounded` và `writeAtomically` là các helper thuộc adapter lưu trữ, được triển khai ở các phần sau; có thể đặt chúng trong lớp này hoặc một lớp I/O riêng. Giới hạn 4 MiB chỉ là ví dụ và cần được chọn theo schema thực tế.

`FileStore<T>` không biết magic, version hay tên trường. Nếu sau này đổi `AccountBinaryCodec` sang `AccountJsonCodec`, phần thao tác tệp có thể giữ nguyên. Nếu sau này chuyển từ tệp cục bộ sang một kho byte khác, codec vẫn có thể được dùng lại.

## 5. Giới hạn kích thước trước khi giải mã

`Files.readAllBytes` nạp toàn bộ tệp vào RAM. Với dữ liệu có kích thước không chắc chắn, nên đặt giới hạn rõ ràng và đọc theo khối:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static byte[] readBounded(Path path, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    try (InputStream in = Files.newInputStream(path);
         ByteArrayOutputStream out = new ByteArrayOutputStream()) {
        byte[] buffer = new byte[8192];
        int total = 0;
        int count;

        while ((count = in.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("File exceeds configured size limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }

        return out.toByteArray();
    }
}
```

Kiểm tra `count > maxBytes - total` trước khi cộng giúp tránh vượt giới hạn và tránh phụ thuộc riêng vào `Files.size`, vốn có thể thay đổi nếu một tiến trình khác sửa tệp giữa lúc kiểm tra và đọc. Trong kho dữ liệu có nhiều writer, vẫn cần khóa hoặc snapshot để bảo đảm nội dung không bị thay đổi trong lúc đọc.

File store có thể dùng hàm này:

```java
public T load() throws IOException {
    byte[] encoded = readBounded(file, 4 * 1024 * 1024);
    return codec.decode(encoded);
}
```

Giới hạn 4 MiB chỉ là ví dụ; giá trị thực tế phải dựa trên schema và yêu cầu của ứng dụng. Nếu tệp lớn hơn nhiều, hãy dùng streaming codec thay vì tăng giới hạn vô hạn.

## 6. Ghi nguyên tử thuộc về lớp lưu trữ

Codec tạo byte mới; file store quyết định cách thay thế tệp hiện tại. Với snapshot, một quy trình phổ biến là ghi tệp tạm trong cùng thư mục, đồng bộ nội dung rồi đổi tên sang tên chính thức:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] bytes) throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "store-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("File write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temp, absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

Tệp tạm được tạo trong thư mục cha của tệp đích để thao tác di chuyển có thể diễn ra trên cùng hệ thống tệp. `force(true)` yêu cầu đồng bộ nội dung và metadata của tệp tạm trước khi công bố. `ATOMIC_MOVE` chỉ được bảo đảm khi provider hỗ trợ; cách thay thế tệp đích đã tồn tại khi kết hợp `ATOMIC_MOVE` và `REPLACE_EXISTING` cần được kiểm thử trên hệ thống tệp triển khai.

Đoạn mã là ví dụ về ranh giới giữa codec và I/O, chưa bao gồm khóa liên tiến trình hoặc đồng bộ metadata thư mục. `force` trên tệp không tự đồng bộ mục thư mục sau đổi tên; Java NIO không cung cấp một cách đồng bộ thư mục di động và đồng nhất trên mọi hệ điều hành. Mức độ bền vững cuối cùng phụ thuộc hệ điều hành, hệ thống tệp và thiết bị lưu trữ.

## 7. Kết hợp codec và file store

Khi ghép hai phần, lớp lưu trữ chỉ gọi codec ở đúng hai điểm:

```java
import java.io.IOException;
import java.nio.file.Path;

public final class AccountRepository {
    private final FileStore<Account> store;

    public AccountRepository(Path path) {
        this.store = new FileStore<>(path, new AccountBinaryCodec());
    }

    public Account load() throws IOException {
        return store.load();
    }

    public void save(Account account) throws IOException {
        store.save(account);
    }
}
```

Service nghiệp vụ có thể làm việc với `AccountRepository` hoặc một interface repository. Nó không cần biết dữ liệu đang được lưu bằng JSON hay binary. `AccountRepository` chọn codec và đường dẫn; `FileStore` thực hiện I/O; `AccountBinaryCodec` hiểu schema tài khoản.

Trong ứng dụng lớn hơn, có thể tách interface repository khỏi adapter file:

```java
public interface AccountRepositoryPort {
    Account load() throws IOException;
    void save(Account account) throws IOException;
}
```

Adapter file triển khai interface này. Adapter in-memory có thể dùng `Map` cho kiểm thử service. Các thành phần nghiệp vụ chỉ phụ thuộc hợp đồng repository, còn codec và file I/O được thay thế độc lập.

## 8. Codec văn bản và codec nhị phân dùng cùng một file store

Một lợi ích của việc tách lớp là có thể thay cách biểu diễn mà không đổi quy trình lưu byte. Ví dụ, một codec JSON có thể dùng thư viện JSON để chuyển `Account` thành UTF-8; codec nhị phân có thể dùng `DataOutputStream`. Cả hai cùng triển khai `Codec<Account>`:

```java
Codec<Account> binaryCodec = new AccountBinaryCodec();
Codec<Account> jsonCodec = new AccountJsonCodec(); // dùng thư viện JSON đã chọn

FileStore<Account> binaryStore = new FileStore<>(binaryPath, binaryCodec);
FileStore<Account> jsonStore = new FileStore<>(jsonPath, jsonCodec);
```

`AccountJsonCodec` ở đây đại diện cho implementation dùng thư viện JSON của dự án; chi tiết thư viện không thuộc trách nhiệm của file store. Khi đổi codec, cần thay đường dẫn hoặc metadata định dạng tương ứng để tránh đọc một tệp JSON bằng binary codec.

Không nên tự đoán định dạng bằng cách thử nhiều codec cho đến khi một codec parse thành công. Một số byte lỗi vẫn có thể tình cờ parse thành dữ liệu có vẻ hợp lệ. Hãy dùng magic bytes, extension được quản lý, manifest hoặc `formatVersion` rõ ràng để chọn codec chính xác.

## 9. Versioning và migration thuộc về tầng định dạng

Codec chịu trách nhiệm diễn giải version của dữ liệu. File store chỉ chuyển byte; nó không nên chứa các nhánh như “nếu version 1 thì đọc trường A, nếu version 2 thì đọc trường B”.

Một codec có thể đọc header rồi chọn parser theo phiên bản:

```java
int magic = in.readInt();
if (magic != MAGIC) {
    throw new IOException("Unknown file type");
}

int version = in.readUnsignedShort();
return switch (version) {
    case 1 -> decodeV1(in);
    case 2 -> decodeV2(in);
    default -> throw new IOException("Unsupported format version: " + version);
};
```

Đoạn mã minh họa cách phân luồng theo version; các hàm `decodeV1` và `decodeV2` phải kiểm tra độ dài, trường bắt buộc và dữ liệu dư theo đặc tả từng phiên bản. Sau khi giải mã phiên bản cũ, codec hoặc một lớp migration có thể chuyển sang mô hình hiện tại.

Với migration ghi lại tệp, nên thực hiện trong một quy trình riêng:

1. Đọc byte cũ bằng codec tương ứng.
2. Giải mã và kiểm tra mô hình cũ.
3. Chuyển đổi sang mô hình hiện tại.
4. Mã hóa bằng codec mới.
5. Ghi ra tệp tạm và xác minh có thể đọc lại bằng codec mới.
6. Công bố tệp mới theo chính sách ghi nguyên tử.
7. Chỉ dọn bản cũ sau khi đã xác nhận migration và backup theo chính sách.

Không nên để codec tự ghi đè tệp gốc trong lúc giải mã hoặc migration. Codec chỉ tạo và đọc biểu diễn; file store hoặc migration service quyết định thời điểm công bố.

## 10. Streaming codec cho tệp lớn

Với tệp lớn, `byte[]` có thể buộc ứng dụng giữ toàn bộ nội dung trong RAM. Có thể định nghĩa một hợp đồng streaming:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public interface StreamCodec<T> {
    void encode(T value, OutputStream output) throws IOException;

    T decode(InputStream input) throws IOException;
}
```

Trong hợp đồng này, codec ghi hoặc đọc trực tiếp qua stream. Cần quy định rõ quyền sở hữu tài nguyên:

- Codec không đóng stream do caller truyền vào.
- Caller chịu trách nhiệm mở, flush khi cần và đóng stream.
- Nếu codec tự tạo một lớp buffer bên trên stream, codec phải đẩy hết dữ liệu trong buffer đó trước khi trả về; caller vẫn sở hữu stream gốc và thực hiện flush/close cuối cùng.
- Codec không giữ stream để dùng sau khi phương thức trả về.
- Codec phải ghi đủ dữ liệu của một tài liệu theo schema.
- `decode` cần biết ranh giới dữ liệu mà nó được phép đọc; không đọc lấn sang bản ghi tiếp theo.
- Nếu codec dùng buffer nội bộ, phải xử lý phần dữ liệu cuối và không đóng stream gốc.

Với một tệp chứa đúng một tài liệu, stream mở cho tệp đó tạo ranh giới tự nhiên. Với một stream chứa nhiều bản ghi nối tiếp, cần framing ở tầng container, chẳng hạn length-prefix, để codec chỉ nhận một vùng giới hạn. Nếu parser tự buffer và đọc trước qua ranh giới, việc dùng chung một stream cho nhiều codec có thể làm mất byte của bản ghi kế tiếp.

### Ví dụ gọi streaming codec

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static <T> void writeStream(
        Path path, T value, StreamCodec<T> codec) throws IOException {
    try (BufferedOutputStream out = new BufferedOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING))) {
        codec.encode(value, out);
        out.flush();
    }
}

static <T> T readStream(
        Path path, StreamCodec<T> codec) throws IOException {
    try (BufferedInputStream in = new BufferedInputStream(
            Files.newInputStream(path))) {
        return codec.decode(in);
    }
}
```

Đây là ví dụ luồng trực tiếp để minh họa trách nhiệm, chưa có ghi tệp tạm hoặc `force`. Trong triển khai lưu trữ bền vững, caller có thể mở `FileChannel` cho tệp tạm, tạo stream phù hợp trên channel hoặc dùng một lớp output chuyên biệt, gọi codec, flush bộ đệm, rồi gọi `force` trước khi công bố tệp. Thứ tự flush trước đồng bộ là quan trọng vì dữ liệu còn nằm trong buffer ứng dụng chưa được chuyển xuống kênh.

## 11. Quyền sở hữu stream và lỗi tài nguyên

Một hợp đồng codec mơ hồ về việc đóng stream có thể gây lỗi khó tìm. Nếu codec tự đóng stream mà caller vẫn cần ghi footer, checksum hoặc commit marker, dữ liệu sau đó sẽ không thể ghi. Nếu codec không flush buffer nội bộ của nó, byte cuối có thể chưa được chuyển xuống stream bên dưới.

Hãy quy định rõ:

| Vấn đề | Quy ước khuyến nghị |
|---|---|
| Ai mở stream? | Lớp storage hoặc caller |
| Ai đóng stream? | Bên đã mở stream |
| Codec có được đóng stream? | Không |
| Ai quyết định flush? | Codec flush buffer nội bộ do nó tạo; caller quyết định flush/đồng bộ cuối cùng theo ranh giới commit |
| Codec có giữ stream sau lời gọi? | Không |
| Ai xử lý `IOException`? | Codec báo lỗi parse/encode; storage báo lỗi đọc/ghi; tầng gọi quyết định retry hoặc fail |

Khi dùng try-with-resources, lỗi xảy ra lúc đóng tài nguyên có thể được ghi nhận dưới dạng suppressed exception nếu trước đó đã có lỗi chính. Không nên nuốt lỗi đóng stream vì nó có thể phản ánh việc flush cuối cùng thất bại.

Nếu dùng `PrintWriter`, lưu ý nhiều lỗi ghi được giữ bên trong thay vì ném trực tiếp `IOException`; cần gọi `checkError()` để phát hiện lỗi. Với dữ liệu bền vững, các API báo lỗi rõ ràng như `OutputStream` hoặc `FileChannel` thường dễ kiểm soát hơn.

## 12. Phân loại lỗi giữa codec và file store

Hai tầng có thể cùng báo `IOException`, nhưng nguyên nhân khác nhau:

| Nơi phát sinh | Ví dụ | Cách xử lý |
|---|---|---|
| Codec encode | Giá trị không hợp lệ, vượt giới hạn schema | Báo lỗi định dạng hoặc validation trước khi ghi |
| Codec decode | Magic sai, version không hỗ trợ, thiếu trường, byte dư | Từ chối dữ liệu; không coi là trạng thái mặc định |
| File store read | Không có quyền, tệp không tồn tại, lỗi thiết bị | Báo lỗi I/O và giữ nguyên ngữ cảnh đường dẫn |
| File store write | Hết dung lượng, lỗi quyền, ghi dở | Không xác nhận thành công; dọn tệp tạm theo khả năng |
| Công bố tệp | Atomic move không được hỗ trợ hoặc thất bại | Giữ trạng thái cũ theo chính sách và báo lỗi |
| Đồng bộ | `force` thất bại | Không xác nhận dữ liệu đã bền vững |

Có thể tạo kiểu lỗi riêng cho định dạng:

```java
import java.io.IOException;

public final class InvalidFormatException extends IOException {
    public InvalidFormatException(String message) {
        super(message);
    }

    public InvalidFormatException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Kiểu lỗi riêng giúp tầng gọi phân biệt dữ liệu hỏng hoặc không tương thích với lỗi thiết bị. Tuy nhiên, không nên bắt mọi lỗi decode rồi tự tạo dữ liệu rỗng; làm vậy có thể che giấu hỏng dữ liệu và khiến ứng dụng ghi đè trạng thái cần phục hồi.

## 13. Kiểm thử codec độc lập

Vì codec không cần tệp, có thể kiểm thử nhanh bằng bộ nhớ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class AccountBinaryCodecTest {
    private final AccountBinaryCodec codec = new AccountBinaryCodec();

    @Test
    void roundTripsAccount() throws Exception {
        Account original = new Account(42, 125050, 7);

        byte[] encoded = codec.encode(original);
        Account decoded = codec.decode(encoded);

        assertEquals(original, decoded);
    }

    @Test
    void rejectsTruncatedRecord() {
        byte[] truncated = new byte[] { 0x41, 0x43 };

        assertThrows(IOException.class, () -> codec.decode(truncated));
    }
}
```

Kiểm thử codec nên bao gồm:

- Round-trip cho các giá trị hợp lệ và giá trị biên.
- Magic bytes hoặc version sai.
- Byte bị cắt ở từng vị trí quan trọng.
- Byte dư sau bản ghi nếu định dạng không cho phép.
- Trường có giá trị ngoài miền hợp lệ.
- Unicode, chuỗi rỗng, null và số lớn nếu schema hỗ trợ.
- Fixture được tạo bởi phiên bản cũ để kiểm tra tương thích.

Các bài kiểm thử này không cần tạo thư mục hay thao tác đĩa. Khi thất bại, lỗi thường nằm trong schema hoặc logic encode/decode, dễ khoanh vùng hơn.

## 14. Kiểm thử file store độc lập

File store có thể được kiểm thử với thư mục tạm và codec giả hoặc codec đã có:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileStoreTest {
    @TempDir
    Path tempDir;

    @Test
    void savesAndLoadsThroughCodec() throws Exception {
        Path file = tempDir.resolve("account.dat");
        FileStore<Account> store = new FileStore<>(
                file, new AccountBinaryCodec());
        Account expected = new Account(42, 125050, 7);

        store.save(expected);

        assertEquals(expected, store.load());
        assertTrue(Files.size(file) > 0);
    }
}
```

Kiểm thử file store tập trung vào hành vi tệp: tệp được tạo đúng, nội dung được thay thế theo chính sách, lỗi I/O được truyền lên, tệp tạm được dọn khi thất bại và tệp cũ còn đọc được nếu thao tác công bố không thành công theo giao thức. Có thể tiêm một abstraction nhỏ cho thao tác di chuyển hoặc đồng bộ để mô phỏng lỗi tại các điểm cụ thể.

Không cần kiểm thử lại mọi trường hợp schema ở tầng file store; đó là trách nhiệm của codec. Ngược lại, codec test không chứng minh `force`, atomic move hoặc cleanup hoạt động đúng. Mỗi tầng cần bộ kiểm thử phù hợp.

## 15. Tránh để codec phụ thuộc vào `Path` hoặc mô hình persistence

Một thiết kế khó thay thế thường có dạng:

```java
public Account loadAccount(Path path) throws IOException {
    byte[] bytes = Files.readAllBytes(path);
    // parse byte, kiểm tra version, tạo Account...
}

public void saveAccount(Path path, Account account) throws IOException {
    // serialize Account, tạo thư mục, ghi file, force, move...
}
```

Nếu cả hai phương thức nằm trong cùng một lớp, mỗi lần đổi định dạng sẽ chạm đến logic tệp; mỗi lần đổi chính sách lưu trữ cũng có nguy cơ làm thay đổi cách giải mã. Khi tách lớp, codec chỉ nhận `Account` và byte; storage chỉ nhận `Path` và byte.

Không đưa những chi tiết như tên tệp, thư mục backup, lock file, retry, `FileChannel.force` hoặc `ATOMIC_MOVE` vào codec. Cũng không đưa quy tắc như balance không âm, revision tăng đơn điệu hoặc trạng thái tài khoản được phép vào file store. Quy tắc nghiệp vụ thuộc service/model; codec có thể kiểm tra điều kiện cần thiết để biểu diễn dữ liệu hợp lệ.

## 16. Khi nào dùng `byte[]`, khi nào dùng stream?

| Tình huống | Hợp đồng phù hợp | Lý do |
|---|---|---|
| Cấu hình hoặc snapshot nhỏ | `Codec<T>` với `byte[]` | Đơn giản, ranh giới dữ liệu rõ |
| Bản ghi nhỏ có giới hạn kích thước | `Codec<T>` với `byte[]` | Dễ kiểm tra, hash và test |
| Tệp lớn hoặc payload dài | `StreamCodec<T>` | Tránh nạp toàn bộ nội dung vào RAM |
| Nhật ký nhiều bản ghi | Codec bản ghi + lớp framing/record reader | Mỗi record có ranh giới và giới hạn riêng |
| Đọc/ghi theo offset | Codec cho một record + `FileChannel` | Storage quyết định offset, codec giải mã byte record |
| Trao đổi dữ liệu qua mạng | Codec dùng byte hoặc stream | Có thể tái sử dụng mà không phụ thuộc tệp |

Nếu dùng `byte[]`, đặt giới hạn kích thước tối đa. Nếu dùng stream, quy định rõ ranh giới một tài liệu và quyền sở hữu stream. Với nhật ký nhiều bản ghi, không truyền toàn bộ stream chung cho codec nếu codec có thể đọc lấn sang bản ghi tiếp theo; hãy giới hạn vùng bằng length-prefix hoặc cung cấp một stream chỉ đọc trong phạm vi record.

## 17. Đưa checksum và framing vào đúng tầng

Codec có thể mã hóa một payload theo schema. Lớp container hoặc record writer có thể thêm framing, sequence và checksum. Có hai cách tổ chức hợp lệ, nhưng phải chọn rõ:

1. **Codec bao gồm toàn bộ record:** codec ghi cả header, version, payload và checksum. Storage chỉ chuyển byte.
2. **Codec chỉ mã hóa payload:** một lớp record envelope thêm length, sequence, checksum và commit marker xung quanh payload.

Không để cả hai tầng cùng thêm header hoặc checksum mà không có đặc tả, nếu không reader có thể giải mã hai lần hoặc tính checksum trên các byte khác nhau. Dù chọn cách nào, file store vẫn chịu trách nhiệm ghi và đồng bộ; codec/envelope chịu trách nhiệm diễn giải cấu trúc byte.

Ví dụ một envelope có thể gồm:

```text
+----------+---------+---------+-------------+----------+
| magic    | version | length  | payload     | checksum |
+----------+---------+---------+-------------+----------+
```

Reader kiểm tra magic và version, giới hạn `length`, đọc đủ payload, xác minh checksum rồi mới chuyển payload cho codec. Nếu checksum sai hoặc bản ghi thiếu, không chuyển dữ liệu chưa hợp lệ lên mô hình nghiệp vụ.

## 18. Các nguyên tắc thiết kế nên giữ

- **Một chiều phụ thuộc rõ ràng:** service gọi repository; repository gọi codec và storage; codec không gọi ngược storage.
- **Không chia sẻ trách nhiệm đóng tài nguyên:** bên mở stream/channel phải đóng nó.
- **Không che giấu lỗi:** lỗi encode, decode, đọc, ghi và đồng bộ phải được phân biệt hoặc giữ nguyên nguyên nhân.
- **Định dạng có version:** byte đã lưu có thể tồn tại lâu hơn phiên bản chương trình.
- **Giới hạn đầu vào:** kiểm tra kích thước và trường trước khi cấp phát hoặc tạo object.
- **Ghi có thể phục hồi:** storage chịu trách nhiệm temp file, force, move, lock và cleanup theo chính sách.
- **Kiểm thử theo tầng:** codec test bằng bộ nhớ; storage test bằng thư mục tạm; integration test xác nhận round-trip hoàn chỉnh.
- **Không phụ thuộc môi trường ngầm định:** charset, locale, timezone và byte order phải được chỉ định.

## 19. Checklist triển khai

Trước khi hoàn tất một thiết kế codec và file store, hãy kiểm tra:

- Interface codec chỉ nhận/trả dữ liệu, không nhận `Path` hay tự mở tệp.
- File store chỉ thao tác byte và tài nguyên I/O, không hiểu trường nghiệp vụ.
- Có quy định charset hoặc byte order, framing và version.
- Codec từ chối dữ liệu sai định dạng, thiếu hoặc có byte dư ngoài dự kiến.
- Kích thước tệp và payload được giới hạn trước khi cấp phát.
- Quyền sở hữu stream, flush và close được ghi rõ.
- File store ghi tệp tạm và công bố theo chính sách an toàn.
- `force` và atomic move được đặt ở tầng storage, với giới hạn nền tảng được hiểu rõ.
- Codec có kiểm thử round-trip, dữ liệu lỗi và fixture phiên bản cũ.
- Storage có kiểm thử lỗi I/O, cleanup và phục hồi sau thao tác dở.

Tách codec khỏi file I/O giúp định dạng dữ liệu và cách lưu trữ tiến hóa độc lập. Codec chịu trách nhiệm biến mô hình thành byte và kiểm tra byte khi đọc; file store chịu trách nhiệm đưa byte đến tệp theo chính sách an toàn; service nghiệp vụ quyết định khi nào cần lưu và dữ liệu nào hợp lệ. Khi mỗi tầng giữ đúng ranh giới này, ứng dụng dễ đổi định dạng, kiểm thử, phục hồi và mở rộng mà không làm mọi thay đổi lan qua toàn bộ hệ thống.
