# Phân chia thư mục theo khóa băm để tránh tập trung quá nhiều tệp

Khi một ứng dụng lưu mỗi đối tượng thành một tệp riêng, thư mục dữ liệu có thể tăng lên hàng trăm nghìn hoặc hàng triệu mục. Một thư mục quá đông tệp khiến việc liệt kê, sao lưu, dọn dẹp, đồng bộ và vận hành trở nên khó khăn; một số hệ thống tệp hoặc công cụ còn có giới hạn thực tế về số mục trong một thư mục. Một cách tổ chức phổ biến là **phân chia thư mục theo khóa băm** (*hash-based directory sharding*): ứng dụng tính hàm băm ổn định từ khóa của bản ghi, dùng một phần kết quả để chọn thư mục con rồi lưu tệp trong thư mục đó.

Thay vì đặt mọi tệp trong một thư mục phẳng, ứng dụng có thể tạo cấu trúc như `data/3a/7f/<file>`. Các khóa khác nhau được phân tán qua nhiều thư mục dựa trên các byte đầu của digest. Khi cần đọc một đối tượng đã biết khóa, ứng dụng tính lại cùng digest và dựng lại đường dẫn mà không phải quét toàn bộ cây thư mục.

Phân chia theo khóa băm giải quyết vấn đề tập trung số lượng mục trong một thư mục. Nó không tự cung cấp chỉ mục truy vấn, giao dịch, khóa liên tiến trình hoặc cơ chế khôi phục; những phần đó vẫn cần được thiết kế riêng trong hệ thống lưu trữ bền vững.

## Vì sao không nên đặt tất cả tệp trong một thư mục?

Một cấu trúc phẳng ban đầu rất dễ hiểu:

```text
data/
  customer-001.json
  customer-002.json
  customer-003.json
  ...
```

Khi dữ liệu tăng, thư mục có thể chứa quá nhiều entry. Tùy hệ thống tệp và hệ điều hành, việc tra cứu một tên có thể vẫn được hỗ trợ bằng cấu trúc chỉ mục nội bộ, nhưng các thao tác liệt kê toàn bộ thư mục, tạo bản sao, đồng bộ, xóa hoặc kiểm tra metadata vẫn phải xử lý một tập entry lớn. Các công cụ backup, antivirus, đồng bộ đám mây và tiện ích quản trị cũng có thể bị ảnh hưởng.

Một số vấn đề thường gặp:

- **Liệt kê và quản trị chậm:** các tác vụ cần duyệt toàn bộ thư mục phải xử lý rất nhiều mục.
- **Khó giới hạn phạm vi:** dọn dẹp, di chuyển hoặc sao lưu một nhóm dữ liệu thường phải lọc qua toàn bộ danh sách.
- **Khó vận hành:** một thư mục lớn có thể khó quan sát, phục hồi hoặc xử lý thủ công.
- **Khác biệt nền tảng:** giới hạn và hiệu năng thư mục không giống nhau giữa các hệ thống tệp; không có một ngưỡng số tệp phổ quát phù hợp mọi môi trường.
- **Tăng tải đồng thời:** nhiều thao tác tạo, xóa và tra cứu cùng tập trung vào một thư mục có thể làm tăng cạnh tranh metadata.

Không nên chọn số lượng tệp tối đa dựa trên một con số cố định lấy từ nền tảng khác. Hãy đo trên hệ thống tệp triển khai thực tế, loại workload, kích thước metadata và công cụ vận hành đang sử dụng.

## Ý tưởng phân chia theo khóa băm

Hash sharding dùng một hàm băm xác định để biến khóa của bản ghi thành một dãy byte có phân bố tương đối đều. Một số byte đầu được chuyển thành tên thư mục; phần digest còn lại hoặc toàn bộ digest được dùng để tạo tên tệp.

```text
data/
  3a/
    7f/
      3a7f...c912.json
      3a7f...a4d0.json
    b2/
      3ab2...810e.json
  91/
    04/
      9104...1f33.json
```

Ví dụ trên dùng hai cấp thư mục. Cấp thứ nhất lấy byte đầu của digest, cấp thứ hai lấy byte tiếp theo. Mỗi byte có 256 giá trị, do đó số bucket lý thuyết ở hai cấp là:

\[
256 \times 256 = 65\,536
\]

Ứng dụng chỉ cần tạo những thư mục thực sự có dữ liệu; không cần tạo sẵn toàn bộ 65.536 thư mục. Với khóa được băm bằng thuật toán có phân bố tốt, số bản ghi thường được chia tương đối đều giữa các bucket.

### Đường dẫn được tính như thế nào?

Giả sử khóa bản ghi là `customer-42` và hàm băm trả về digest:

```text
3a 7f 2c 91 ... c9 12
```

Ứng dụng lấy byte thứ nhất làm thư mục `3a`, byte thứ hai làm thư mục `7f`, rồi dùng toàn bộ digest làm tên tệp:

```text
data/3a/7f/3a7f2c91...c912.json
```

Khi đọc lại `customer-42`, ứng dụng tính cùng digest và tạo lại cùng đường dẫn. Không cần lưu thêm một bảng ánh xạ khóa sang đường dẫn nếu thuật toán, cách chuẩn hóa khóa và phiên bản layout không thay đổi.

## Chọn khóa và chuẩn hóa dữ liệu đầu vào

Chất lượng phân chia phụ thuộc trực tiếp vào dữ liệu được đưa vào hàm băm. Khóa nên có ý nghĩa định danh ổn định, chẳng hạn UUID, mã khách hàng hoặc ID bản ghi.

Trước khi băm, cần xác định chính xác biểu diễn byte của khóa:

- Với ID dạng chuỗi, dùng charset cố định như UTF-8; không dùng charset mặc định của máy.
- Nếu nghiệp vụ coi `ABC` và `abc` là cùng một ID, chuẩn hóa hoa/thường theo quy tắc được định nghĩa rõ trước khi băm. Nếu chúng là hai ID khác nhau, giữ nguyên phân biệt.
- Với Unicode, chỉ chuẩn hóa NFC/NFKC nếu nghiệp vụ định nghĩa các dạng biểu diễn đó là tương đương. Không tự ý bỏ dấu hoặc chuyển locale.
- Với khóa ghép, mã hóa từng thành phần theo định dạng không nhập nhằng, ví dụ có tiền tố độ dài, thay vì nối chuỗi tùy tiện.
- Nếu khóa phụ thuộc tenant hoặc namespace, đưa cả namespace vào đầu vào băm để các ID trùng nhau ở hai tenant không tạo cùng địa chỉ lưu trữ.

Không dùng `Object.hashCode()` làm địa chỉ bền vững. Giá trị mặc định có thể phụ thuộc identity của đối tượng và không được thiết kế để tồn tại qua lần chạy. `String.hashCode()` được Java định nghĩa ổn định cho cùng chuỗi, nhưng chỉ có 32 bit và có thể có nhiều va chạm; nó cũng không chống được việc chủ động chọn khóa để dồn vào một bucket. Với layout tệp tồn tại lâu dài, nên chọn thuật toán cụ thể, ổn định và được ghi thành đặc tả, ví dụ SHA-256.

Không dùng `HashMap.hashCode()` hoặc hash nội bộ của collection làm định dạng lưu trữ. Cấu trúc hash trong bộ nhớ được tối ưu cho collection, không phải hợp đồng địa chỉ trên đĩa.

## Chọn số cấp thư mục và fan-out

**Fan-out** là số bucket con có thể có ở mỗi cấp. Với digest SHA-256, mỗi byte có 256 giá trị. Nếu mỗi cấp dùng một byte, fan-out mỗi cấp là 256. Hai cấp tạo tối đa 65.536 leaf bucket; ba cấp tạo tối đa 16.777.216 leaf bucket.

Ví dụ, nếu có một triệu tệp và phân bố tương đối đều:

| Số byte dùng để chia | Số bucket lý thuyết | Số tệp trung bình mỗi bucket |
|---:|---:|---:|
| 1 byte | 256 | khoảng 3.907 |
| 2 byte | 65.536 | khoảng 15,3 |
| 3 byte | 16.777.216 | khoảng 0,06 |

Các con số chỉ là trung bình lý thuyết. Phân bố thực tế có dao động; số lượng thư mục được tạo còn phụ thuộc số bucket thực sự được sử dụng. Ba cấp có thể làm phát sinh quá nhiều thư mục rỗng hoặc thư mục chứa rất ít tệp, tăng chi phí metadata và backup.

Không nhất thiết mỗi cấp phải dùng đúng một byte. Có thể dùng hai ký tự hex mỗi cấp, tương đương một byte. Cấu trúc `ab/cd/` dễ đọc và thuận tiện khi chẩn đoán thủ công.

### Ước lượng số tệp trong mỗi bucket

Nếu có `N` bản ghi và `B` bucket, số tệp trung bình là:

\[
\lambda = \frac{N}{B}
\]

Với hash phân bố đều, số tệp trong từng bucket sẽ dao động quanh trung bình. Nếu muốn giới hạn xác suất một bucket vượt ngưỡng `C`, nên mô phỏng hoặc đo phân bố thực tế thay vì chỉ dựa vào trung bình. Khi khóa có cấu trúc lệch hoặc hàm băm kém, một số bucket có thể lớn hơn nhiều so với dự kiến.

### Chọn fan-out theo workload

Hãy cân nhắc:

- Số lượng tệp hiện tại và dự báo tăng trưởng.
- Số mục mà hệ thống tệp và công cụ backup xử lý hiệu quả trong một thư mục.
- Chi phí tạo và duyệt nhiều thư mục.
- Tần suất đọc một khóa đã biết so với quét toàn bộ dữ liệu.
- Mức độ phân bố đều của khóa và khả năng có đầu vào do người dùng kiểm soát.
- Khả năng mở rộng layout trong tương lai.

Một cấu trúc hai cấp với fan-out 256 mỗi cấp thường là điểm khởi đầu dễ hiểu cho tập dữ liệu lớn, nhưng cần đo tải thực tế trước khi chốt.

## Chọn thuật toán băm ổn định

Hàm băm dùng để xác định đường dẫn phải có kết quả giống nhau ở mọi tiến trình, mọi lần khởi động và mọi máy cùng truy cập một kho dữ liệu.

| Thuật toán/cách làm | Đặc điểm | Nhận xét khi dùng làm shard key |
|---|---|---|
| `Object.hashCode()` | Có thể dựa trên identity của đối tượng | Không phù hợp cho địa chỉ bền vững |
| `String.hashCode()` | 32 bit, được Java định nghĩa ổn định cho cùng chuỗi | Dễ dùng nhưng phân bố và chống va chạm hạn chế |
| CRC32 | Nhanh, chủ yếu để phát hiện lỗi | Không phải lựa chọn tốt cho phân bố chống đối kháng |
| SHA-256 | Digest 256 bit, ổn định và phân bố tốt | Lựa chọn đơn giản cho layout dài hạn |
| HMAC-SHA-256 | Digest phụ thuộc khóa bí mật | Hữu ích khi cần làm khó việc cố ý dồn khóa vào bucket; cần quản lý khóa và phiên bản |

SHA-256 thường đủ cho việc phân bố ID thành các thư mục. Nếu người dùng có thể chủ động tạo hàng triệu ID và gây quá tải một số bucket là rủi ro thực tế, HMAC với khóa bí mật có thể làm việc dự đoán bucket khó hơn. Khi đó cần lưu version của thuật toán và định danh khóa HMAC để có thể đọc lại dữ liệu sau khi xoay khóa.

Đừng thay thuật toán băm hoặc cách chuẩn hóa khóa âm thầm. Thay đổi một trong hai sẽ làm đường dẫn tính ra khác, khiến ứng dụng tưởng dữ liệu không tồn tại. Hãy coi thuật toán băm và quy tắc mã hóa khóa là một phần của định dạng lưu trữ.

## Ví dụ tạo đường dẫn shard trong Java

Ví dụ sau dùng SHA-256, lấy hai byte đầu làm hai cấp thư mục và dùng toàn bộ digest làm tên tệp. `HexFormat` có từ Java 17.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ShardPaths {
    private static final HexFormat HEX = HexFormat.of();

    private ShardPaths() {}

    public static Path forKey(Path root, String key)
            throws NoSuchAlgorithmException {
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(keyBytes);

        String firstLevel = HEX.formatHex(digest, 0, 1);
        String secondLevel = HEX.formatHex(digest, 1, 2);
        String fileName = HEX.formatHex(digest) + ".json";

        return root.resolve("v1")
            .resolve(firstLevel)
            .resolve(secondLevel)
            .resolve(fileName);
    }
}
```

Đường dẫn được đặt dưới `v1` để phân biệt layout. Ví dụ không dùng trực tiếp `key` làm thành phần đường dẫn, vì vậy các ký tự như `../`, dấu phân cách hoặc ký tự đặc biệt trong ID không thể thay đổi cấu trúc thư mục. Trong ứng dụng thực tế, vẫn cần kiểm tra `key` không null, không rỗng và đã được chuẩn hóa theo quy tắc nghiệp vụ.

Nếu dùng Java 8 hoặc Java 11, có thể thay `HexFormat` bằng hàm chuyển từng byte thành hai ký tự hex:

```java
static String hexByte(byte value) {
    return String.format(Locale.ROOT, "%02x", value & 0xff);
}
```

`MessageDigest` là đối tượng có trạng thái; ví dụ tạo một instance cho mỗi lần tính digest để tránh chia sẻ một instance giữa các luồng. Trong ứng dụng có tải cao, có thể dùng `ThreadLocal<MessageDigest>` hoặc cơ chế pool được thiết kế cẩn thận, nhưng kết quả digest phải giống hệt.

### Tạo thư mục và ghi dữ liệu

Sau khi tính đường dẫn, tạo các thư mục cha:

```java
Path target = ShardPaths.forKey(dataRoot, key);
Files.createDirectories(target.getParent());

Files.writeString(
    target,
    json,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
```

`Files.createDirectories()` tạo các thư mục còn thiếu và không lỗi chỉ vì thư mục đã tồn tại. Nếu một thành phần tồn tại nhưng không phải thư mục hoặc quyền không đủ, thao tác sẽ thất bại. `CREATE_NEW` yêu cầu tạo tệp mới và thất bại nếu đường dẫn đích đã tồn tại, tránh ghi đè âm thầm một bản ghi khác có cùng địa chỉ.

Nếu cùng một khóa có thể được ghi lại, cần định nghĩa rõ semantics cập nhật: ghi tệp tạm rồi công bố, khóa theo khóa dữ liệu hoặc dùng generation/manifest. Không đổi `CREATE_NEW` thành `TRUNCATE_EXISTING` mà không có giao thức đồng thời và khôi phục.

## Va chạm hash và tên tệp

Có hai loại va chạm cần phân biệt:

1. **Va chạm shard prefix:** hai khóa có cùng một hoặc hai byte đầu digest nên nằm trong cùng thư mục. Đây là điều bình thường và được thiết kế để xảy ra. Nếu tên tệp dùng toàn bộ digest, hai khóa vẫn thường có tên khác nhau.
2. **Va chạm toàn bộ digest:** hai khóa khác nhau tạo cùng digest đầy đủ. Với SHA-256, xác suất va chạm ngẫu nhiên cực thấp nhưng không thể nói là bằng không.

Đừng chỉ dựa vào tên tệp để xác nhận bản ghi đúng khóa. Hãy lưu khóa gốc trong nội dung hoặc metadata và kiểm tra nó sau khi đọc. Nếu tên digest đã tồn tại nhưng khóa trong bản ghi không khớp, phải xử lý như va chạm hoặc lỗi toàn vẹn; không ghi đè bản ghi hiện có.

Nếu cần xử lý va chạm toàn digest một cách tường minh, có thể dùng một bucket chứa nhiều entry được phân biệt bằng khóa gốc, hoặc thêm hậu tố collision index được cấp phát dưới khóa. Cơ chế đó làm tăng độ phức tạp; nhiều ứng dụng thực tế dùng SHA-256 và xác minh khóa gốc để phát hiện tình huống bất thường.

## Phân phối có đều không?

Hash sharding chỉ hiệu quả nếu đầu vào băm có phân bố đủ tốt. Nếu dùng byte đầu của một ID tuần tự như `000001`, `000002`, `000003`, nhiều ID có thể rơi vào cùng một vùng nếu byte được chọn không thay đổi sớm. Băm toàn bộ ID bằng SHA-256 giúp khuếch tán khác biệt giữa các bit đầu vào ra toàn digest.

Hãy tránh:

- Chia thư mục theo vài ký tự đầu của ID tuần tự hoặc timestamp nếu chúng có phân bố lệch.
- Chỉ dùng một phần hash yếu hoặc có nhiều bit cố định.
- Dùng hàm hash phụ thuộc seed ngẫu nhiên mỗi lần chạy.
- Băm chuỗi đã chuẩn hóa khác nhau giữa writer và reader.
- Bỏ namespace/tenant khỏi khóa khi ID chỉ duy nhất trong từng tenant.

Có thể kiểm tra phân bố bằng cách tạo tập ID đại diện, tính shard key rồi thống kê số bản ghi từng bucket. Nếu một số bucket lớn bất thường, kiểm tra cách chuẩn hóa, thuật toán và dữ liệu đầu vào trước khi tăng số cấp thư mục.

## Truy vấn và duyệt dữ liệu

Hash sharding đặc biệt hiệu quả với truy vấn theo khóa đã biết:

1. Chuẩn hóa khóa theo quy tắc cố định.
2. Tính digest.
3. Tạo đường dẫn shard.
4. Mở tệp và xác minh khóa bên trong.

Không cần quét các thư mục khác. Tuy nhiên, nếu muốn tìm tất cả bản ghi theo thời gian, trạng thái hoặc một thuộc tính không nằm trong khóa, ứng dụng vẫn phải duyệt nhiều hoặc toàn bộ shard nếu không có chỉ mục phụ.

Ví dụ duyệt cây thư mục:

```java
try (Stream<Path> paths = Files.walk(dataRoot.resolve("v1"))) {
    paths.filter(path -> Files.isRegularFile(
            path, LinkOption.NOFOLLOW_LINKS))
         .filter(path -> path.toString().endsWith(".json"))
         .forEach(this::processRecord);
}
```

`Files.walk()` mặc định không đi theo symbolic link. Phải đóng stream để giải phóng tài nguyên thư mục. Với kho dữ liệu rất lớn, không nên mặc định duyệt toàn bộ cây cho các tác vụ thường xuyên; có thể duy trì chỉ mục, manifest phân vùng hoặc danh sách công việc để giới hạn phạm vi.

Nếu cần truy vấn theo khoảng thời gian, hash shard thuần túy có thể khiến mọi khoảng thời gian phân tán trên tất cả bucket. Có thể kết hợp phân vùng theo thời gian rồi hash bên trong mỗi phân vùng:

```text
data/
  2026-12/
    3a/7f/<digest>.json
    91/04/<digest>.json
  2027-01/
    0b/2d/<digest>.json
```

Thiết kế nhiều chiều giúp thu hẹp phạm vi truy vấn, nhưng tăng số thư mục và độ phức tạp quản trị. Chỉ thêm chiều phân vùng khi truy vấn thực tế cần đến.

## Tạo thư mục đồng thời

Nhiều tiến trình có thể cùng lúc tính ra một shard mới và gọi `Files.createDirectories()` cho cùng đường dẫn. Đây là thao tác phù hợp hơn với mẫu `exists()` rồi `createDirectory()`, vì không tạo khoảng trống kiểm tra trước khi tạo. Tuy nhiên, vẫn cần xử lý lỗi quyền, thành phần không phải thư mục, symbolic link ngoài chính sách và thay đổi đồng thời trong cây thư mục.

Không nên làm như sau:

```java
if (!Files.exists(shardDirectory)) {
    Files.createDirectory(shardDirectory);
}
```

Hai tiến trình có thể cùng thấy thư mục chưa tồn tại; một tiến trình tạo thành công, tiến trình kia nhận `FileAlreadyExistsException`. Hãy gọi trực tiếp `createDirectories()` và xử lý ngoại lệ còn lại theo trạng thái thực tế.

```java
try {
    Files.createDirectories(shardDirectory);
} catch (FileAlreadyExistsException e) {
    if (!Files.isDirectory(shardDirectory, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Shard path tồn tại nhưng không phải thư mục", e);
    }
}
```

Kiểm tra sau lỗi chỉ là ví dụ xử lý trạng thái đã tồn tại; nếu một tác nhân không tin cậy có thể thay thư mục bằng symbolic link giữa kiểm tra và sử dụng, cần kiểm soát quyền thư mục hoặc thao tác tương đối an toàn hơn. Các thư mục shard nên được tạo và sở hữu bởi tài khoản dịch vụ tin cậy.

## Atomic write trong từng shard

Phân chia thư mục không thay đổi nguyên tắc ghi an toàn. Để tránh người đọc thấy tệp JSON bị ghi một phần, ứng dụng có thể ghi tệp tạm trong cùng thư mục leaf, đồng bộ nội dung rồi di chuyển sang tên đích.

```java
static void writeAtomically(Path target, byte[] bytes) throws IOException {
    Files.createDirectories(target.getParent());
    Path temp = Files.createTempFile(
        target.getParent(), ".record-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Ví dụ là mẫu khái niệm cho cập nhật một tệp. `ATOMIC_MOVE` có thể không được hỗ trợ; hành vi khi đích đã tồn tại phụ thuộc provider. Nếu yêu cầu không được mất bản ghi khi có writer đồng thời, cần khóa hoặc generation/manifest. `force(true)` yêu cầu đồng bộ dữ liệu và metadata của tệp; độ bền của rename và metadata thư mục sau mất điện phụ thuộc nền tảng. Không coi phân chia thư mục hoặc atomic move là giao dịch cho nhiều tệp.

## Backup và phục hồi

Hash sharding tạo ra nhiều thư mục và nhiều tệp nhỏ. Quy trình backup cần giữ được cấu trúc đường dẫn hoặc có manifest đủ để khôi phục đúng khóa về đúng shard.

Những điểm cần xác định:

- Backup có giữ nguyên cấu trúc `v1/<shard1>/<shard2>/...` không?
- Snapshot có nhất quán với các writer đang hoạt động không?
- Có bao gồm tệp tạm, lock file và metadata vận hành không?
- Khi restore sang máy khác, thuật toán băm, canonicalization và layout version có được giữ nguyên không?
- Làm thế nào phát hiện tệp thiếu, tệp hỏng hoặc bản ghi có khóa không khớp digest?
- Có thể khôi phục từng shard hoặc từng bản ghi mà không quét toàn bộ kho không?

Một backup chỉ sao chép những tệp nhìn thấy trong khi writer đang thay đổi dữ liệu có thể chứa trạng thái trộn giữa các thời điểm. Hãy dùng snapshot nhất quán của hệ thống lưu trữ, khóa writer trong lúc backup hoặc giao thức manifest/generation để xác định tập dữ liệu đã commit.

Khi restore, không nên chỉ tin vào tên thư mục. Hãy đọc metadata bản ghi, tính lại digest từ khóa gốc và xác minh đường dẫn hiện tại phù hợp với thuật toán layout. Điều này giúp phát hiện file bị đặt nhầm shard hoặc bị đổi tên.

## Thay đổi thuật toán hoặc số cấp shard

Một khi đã lưu dữ liệu, đường dẫn shard trở thành một phần của định dạng lưu trữ. Nếu chuyển từ SHA-256 sang HMAC, thay cách chuẩn hóa khóa hoặc đổi số byte dùng để chia thư mục, ứng dụng sẽ tính ra đường dẫn mới. Nếu không có migration, dữ liệu cũ có thể bị coi là mất.

Một cách quản lý là đưa phiên bản layout vào đường dẫn:

```text
data/
  v1/    # SHA-256, hai byte đầu, hai cấp
  v2/    # HMAC-SHA-256, ba byte đầu, ba cấp
```

Quy trình chuyển đổi có thể gồm:

1. Giữ reader hỗ trợ layout cũ.
2. Tạo writer cho layout mới.
3. Quét hoặc đọc dữ liệu cũ, xác thực khóa và nội dung.
4. Tính đường dẫn mới và ghi bản ghi vào layout mới.
5. Xác minh bản ghi mới trước khi đánh dấu đã chuyển.
6. Dùng manifest hoặc trạng thái migration để có thể tiếp tục sau crash.
7. Chuyển reader mặc định sang layout mới khi đủ dữ liệu đã chuyển.
8. Chỉ xóa layout cũ sau khi backup và kiểm tra phục hồi đạt yêu cầu.

Với kho dữ liệu lớn, không cần chuyển tất cả trong một lần dừng hệ thống. Có thể chuyển theo lô hoặc lazy migration khi bản ghi được truy cập, nhưng phải có quy tắc tránh đọc nhầm và tránh hai bản sao mâu thuẫn.

## Bảo mật và độ tin cậy của đường dẫn

Hash shard giúp tránh dùng trực tiếp ID do người dùng cung cấp làm tên thư mục, nhưng không thay thế kiểm soát đường dẫn.

- Chỉ tạo thành phần shard từ digest được mã hóa thành ký tự hex cố định.
- Giới hạn root dữ liệu và quyền ghi trên toàn bộ cây thư mục.
- Không cho tiến trình không tin cậy tạo hoặc thay symbolic link trong cây dữ liệu.
- Khi mở tệp, xác minh khóa bên trong khớp khóa yêu cầu.
- Dùng `CREATE_NEW` khi cần tạo bản ghi mới không ghi đè.
- Dùng khóa hoặc giao thức ghi để phối hợp nhiều writer.
- Không tin tên tệp hoặc phần mở rộng là bằng chứng nội dung hợp lệ.
- Xác thực dữ liệu và checksum trước khi dùng.

Nếu cần chống việc người dùng chủ động chọn ID để tập trung tải vào một shard, dùng HMAC với khóa bí mật hoặc giới hạn tốc độ tạo ID. HMAC làm cho vị trí shard khó dự đoán hơn với người không có khóa, nhưng không loại bỏ nhu cầu giám sát phân bố và bảo vệ tài nguyên.

## Theo dõi và vận hành shard

Sau khi triển khai, cần đo số lượng tệp và dung lượng theo shard. Chỉ số hữu ích gồm:

- Số tệp mỗi leaf directory và phân vị p50/p95/p99.
- Dung lượng byte mỗi shard.
- Tốc độ tạo, đọc, cập nhật và xóa theo shard.
- Số lần lỗi tạo thư mục, lỗi quyền và lỗi I/O.
- Số tệp tạm còn sót sau crash.
- Tỷ lệ checksum sai, khóa bên trong không khớp digest hoặc file nằm sai shard.
- Thời gian backup, restore và duyệt cây.

Nếu phân bố lệch, kiểm tra lại đầu vào băm và quy tắc canonicalization trước khi tăng fan-out. Nếu mọi shard đều lớn dần theo tốc độ tương tự, đó có thể là dấu hiệu cần thêm cấp phân vùng hoặc chuyển sang mô hình lưu trữ khác.

## Kiểm thử thiết kế phân chia

Một bộ kiểm thử nên bao gồm:

1. Cùng khóa luôn tạo cùng đường dẫn qua nhiều lần chạy và nhiều instance ứng dụng.
2. Khóa khác nhau thường phân bố qua nhiều bucket; kiểm tra thống kê trên tập dữ liệu đại diện.
3. Khóa có Unicode, hoa/thường, dấu phân cách, chuỗi dài và ký tự đặc biệt được chuẩn hóa hoặc từ chối đúng quy tắc.
4. Hai khóa có cùng shard prefix vẫn tạo tên tệp khác nhau khi full digest khác nhau.
5. Tệp đã tồn tại nhưng metadata chứa khóa khác phải được phát hiện, không bị ghi đè.
6. Nhiều tiến trình cùng tạo một shard và cùng ghi một khóa tuân thủ giao thức khóa.
7. Dừng tiến trình giữa lúc tạo thư mục, ghi tệp tạm và move; xác minh dọn dẹp/phục hồi.
8. Backup/restore giữ nguyên layout version và xác minh lại digest của từng bản ghi.
9. Migration từ layout cũ sang mới có thể tiếp tục sau crash và không làm mất bản ghi.
10. Thử workload thực tế để đo listing, lookup, backup, restore và dung lượng metadata.

## Quy trình chọn layout

Trước khi chốt cấu trúc thư mục, hãy trả lời:

1. **Khóa nào định danh một bản ghi?** Khóa phải ổn định và duy nhất theo phạm vi nghiệp vụ.
2. **Biểu diễn byte nào được băm?** Quy định encoding, canonicalization và namespace.
3. **Thuật toán băm nào được dùng?** Ghi tên thuật toán và phiên bản vào đặc tả; không dựa vào hash nội bộ của Java collection.
4. **Mỗi cấp dùng bao nhiêu bit?** Ước lượng số bucket và số tệp trung bình theo dự báo tăng trưởng.
5. **Tên tệp được tạo thế nào?** Dùng digest đầy đủ hoặc ID đã mã hóa an toàn; xác minh khóa gốc khi đọc.
6. **Truy vấn nào là chủ yếu?** Hash sharding tốt cho tra cứu theo khóa, nhưng không tốt cho truy vấn khoảng nếu không có phân vùng bổ sung.
7. **Writer phối hợp ra sao?** Xác định `CREATE_NEW`, atomic replace, lock và cách xử lý va chạm.
8. **Backup và migration hoạt động thế nào?** Version hóa layout và kiểm tra restore thực tế.
9. **Đo lường điều gì sau triển khai?** Theo dõi phân bố bucket, số tệp, dung lượng và thời gian vận hành.

## Kết luận

Phân chia thư mục theo khóa băm giúp phân tán số lượng tệp qua nhiều leaf directory và cho phép dựng lại đường dẫn trực tiếp từ khóa. Để layout bền vững, hãy dùng khóa đã chuẩn hóa theo quy tắc nghiệp vụ, thuật toán băm ổn định như SHA-256, fan-out được tính theo quy mô và một phiên bản layout rõ ràng. Dùng digest đầy đủ hoặc tên khóa được mã hóa an toàn, xác minh khóa gốc để phát hiện va chạm, tạo thư mục bằng `Files.createDirectories()` và thiết kế riêng việc ghi nguyên tử, khóa, backup, restore cùng migration. Hash sharding giúp tổ chức namespace; tính đúng đắn và độ bền của dữ liệu vẫn phụ thuộc vào toàn bộ giao thức đọc ghi và vận hành.
