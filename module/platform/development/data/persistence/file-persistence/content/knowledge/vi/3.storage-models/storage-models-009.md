# Xác định mức tăng trưởng, kích thước tệp và số lượng tệp

## 1. Vì sao phải dự báo quy mô trước khi chọn cách lưu?

Một mô hình lưu trữ có thể hoạt động tốt với vài trăm bản ghi nhưng trở nên khó vận hành khi có hàng triệu bản ghi, tệp lớn dần hoặc nhật ký kéo dài nhiều năm. Số lượng và kích thước tệp ảnh hưởng trực tiếp đến thời gian đọc/ghi, chi phí bộ nhớ, thời gian khởi động, backup, phục hồi và khả năng bảo trì dữ liệu.

Trong Java, `Path` và `Files` cung cấp các thao tác trên đường dẫn và nội dung tệp. Chúng không tự quyết định dữ liệu nên được chia thành bao nhiêu tệp, mỗi tệp nên lớn đến đâu hoặc khi nào cần phân vùng. Những quyết định đó thuộc về thiết kế mô hình lưu trữ.

Trước khi triển khai, cần trả lời:

- Dữ liệu mới phát sinh với tốc độ bao nhiêu mỗi giờ, ngày hoặc tháng?
- Một bản ghi có kích thước trung bình và kích thước cực đại bao nhiêu?
- Dữ liệu được giữ trong bao lâu? Có xóa, lưu trữ lạnh hoặc compact không?
- Số lượng tệp tối đa dự kiến là bao nhiêu?
- Một thư mục có thể chứa bao nhiêu mục?
- Ứng dụng đọc toàn bộ dữ liệu, truy cập theo khóa hay quét theo thời gian?
- Khi backup hoặc thay thế snapshot, cần bao nhiêu dung lượng tạm thời?
- Thời gian khởi động, tìm kiếm, backup và phục hồi được phép kéo dài bao lâu?

Không có một con số cố định phù hợp cho mọi hệ thống tệp và mọi workload. Mục tiêu là xây dựng dự báo dựa trên dữ liệu thực tế, đặt giới hạn vận hành và đo lại khi hệ thống tăng trưởng.

## 2. Mô tả workload bằng số lượng, tốc độ và thời gian lưu

Hãy bắt đầu bằng các đại lượng đơn giản:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(N_0\) | Số đơn vị dữ liệu hiện có |
| \(\lambda\) | Số đơn vị mới phát sinh trong một đơn vị thời gian |
| \(T\) | Thời gian giữ dữ liệu |
| \(S_{avg}\) | Kích thước trung bình của một đơn vị |
| \(S_{max}\) | Kích thước lớn nhất dự kiến của một đơn vị |
| \(R\) | Số lần cập nhật trung bình trên mỗi đơn vị trong một khoảng thời gian |
| \(B\) | Số bản sao lưu hoặc thế hệ snapshot cần giữ |

Nếu dữ liệu chỉ tăng và không xóa, số đơn vị sau thời gian \(t\) có thể ước lượng:

\[
N(t) = N_0 + \lambda t
\]

Nếu chỉ giữ dữ liệu trong cửa sổ \(T\), số đơn vị ổn định gần đúng khi tốc độ phát sinh tương đối đều là:

\[
N \approx \lambda T
\]

Đây là ước lượng dung lượng logic. Nó chưa tính bản ghi bị xóa nhưng còn trong backup, bản ghi tạm, chỉ mục, log, metadata của hệ thống tệp hoặc khoảng trống dự phòng.

### Ví dụ ước lượng ban đầu

Một ứng dụng lưu trung bình 2.000 sự kiện mỗi ngày, giữ dữ liệu 365 ngày và kích thước trung bình mỗi sự kiện là 1,8 KiB:

\[
N = 2.000 	imes 365 = 730.000 	ext{ sự kiện}
\]

Dung lượng nội dung ước lượng:

\[
730.000 	imes 1,8 	ext{ KiB}
\approx 1,25 	ext{ GiB}
\]

Nếu ứng dụng giữ hai bản backup đầy đủ và cần thêm không gian cho tệp tạm khi compact hoặc thay thế snapshot, dung lượng đĩa cần chuẩn bị sẽ lớn hơn đáng kể so với 1,25 GiB. Phải tính riêng từng loại bản sao và khoảng trống cần thiết trong lúc thao tác.

### Tốc độ tăng có thể thay đổi

Không nên chỉ lấy số liệu trung bình của một ngày nếu workload có mùa vụ hoặc đột biến. Ví dụ, một hệ thống bán hàng có thể tăng mạnh vào dịp khuyến mãi; nhật ký có thể tăng nhanh khi bật chế độ debug; một lần import có thể tạo hàng trăm nghìn bản ghi trong vài phút.

Nên ước lượng ít nhất ba kịch bản:

- **Thông thường:** tốc độ và kích thước quan sát trong giai đoạn hoạt động bình thường.
- **Cao điểm:** ngày hoặc tuần có tải lớn, import hàng loạt hoặc nhiều người dùng đồng thời.
- **Tăng trưởng dự kiến:** quy mô người dùng, tính năng và thời gian lưu dữ liệu trong tương lai.

Dùng kịch bản cao điểm để kiểm tra giới hạn và dùng kịch bản tăng trưởng để lập kế hoạch mở rộng. Nếu dữ liệu có phân bố lệch, hãy quan sát cả p95, p99 và kích thước lớn nhất, không chỉ giá trị trung bình.

## 3. Ước lượng kích thước thật của dữ liệu

### 3.1. Kích thước payload và chi phí bao quanh

Kích thước nội dung nghiệp vụ không bằng tổng dung lượng lưu trữ. Một tệp JSON có thể có thêm tên trường, dấu ngoặc, dấu phân cách, ký tự Unicode và khoảng trắng. Một định dạng nhị phân có thể thêm header, độ dài, phiên bản và checksum. Hệ thống tệp còn quản lý metadata và cấp phát không gian theo đơn vị riêng.

Có thể chia kích thước logic của một đơn vị thành:

\[
S_{unit} = S_{payload} + S_{envelope} + S_{integrity}
\]

Trong đó:

- \(S_{payload}\): dữ liệu nghiệp vụ.
- \(S_{envelope}\): ID, schema version, timestamp, header và thông tin định dạng.
- \(S_{integrity}\): checksum, chữ ký hoặc metadata kiểm tra toàn vẹn.

Ví dụ, một sự kiện có payload 1.500 byte, header 80 byte và checksum 32 byte thì kích thước ghi xấp xỉ 1.612 byte trước khi tính thêm overhead của hệ thống tệp.

### 3.2. Không dùng kích thước trung bình để thay thế giới hạn cực đại

Nếu phần lớn bản ghi chỉ 1 KiB nhưng một số bản ghi có thể chứa tệp đính kèm 100 MiB, việc tính trung bình sẽ che khuất rủi ro. Cần quyết định rõ:

- Bản ghi có kích thước tối đa bao nhiêu?
- Nội dung lớn có được tách thành blob hoặc tệp riêng không?
- Có giới hạn độ dài chuỗi, số phần tử trong collection hoặc kích thước metadata không?
- Khi vượt giới hạn, ứng dụng từ chối, chia nhỏ hay lưu vào vùng riêng?

Đặt giới hạn trước khi đọc toàn bộ nội dung vào bộ nhớ giúp tránh việc một tệp bất thường gây cạn heap.

### 3.3. Đo kích thước tệp hiện có

Java có thể lấy kích thước một tệp bằng `Files.size(path)`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long fileSize(Path path) throws IOException {
    if (!Files.isRegularFile(path)) {
        throw new IOException("Đường dẫn không phải tệp thường: " + path);
    }
    return Files.size(path);
}
```

Kích thước trả về là số byte của tệp. Nó không nhất thiết bằng số byte thực tế mà thiết bị đã cấp phát, vì hệ thống tệp có thể dùng sparse file, compression, block allocation hoặc cơ chế riêng.

Nếu cần đo tổng kích thước logic của cây thư mục, có thể duyệt bằng `Files.walkFileTree`:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class StorageStats {
    final long fileCount;
    final long byteCount;

    StorageStats(long fileCount, long byteCount) {
        this.fileCount = fileCount;
        this.byteCount = byteCount;
    }
}

static StorageStats scanStorage(Path root) throws IOException {
    long[] totals = new long[2]; // [0] = số tệp, [1] = số byte

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) {
            if (attrs.isRegularFile()) {
                totals[0]++;
                totals[1] = Math.addExact(totals[1], attrs.size());
            }
            return FileVisitResult.CONTINUE;
        }
    });

    return new StorageStats(totals[0], totals[1]);
}
```

Đoạn mã trên đếm tệp thường và cộng kích thước logic. Trong ứng dụng thực tế, cần xác định rõ có tính symbolic link, tệp tạm, backup và thư mục con đặc biệt hay không. Nếu cây thư mục thay đổi trong lúc quét, kết quả chỉ là ảnh chụp gần đúng tại thời điểm duyệt, không phải thống kê nhất quán như một giao dịch.

## 4. Ước lượng tổng dung lượng và khoảng trống đỉnh

Với mô hình một tệp cho mỗi bản ghi, dung lượng nội dung chính có thể ước lượng:

\[
D_{primary} \approx N 	imes S_{avg}
\]

Nếu có chỉ mục, nhật ký, manifest và metadata do ứng dụng tạo:

\[
D_{logical} \approx D_{primary} + D_{index} + D_{log} + D_{metadata}
\]

Dung lượng dự phòng cần xét cả các bản sao:

\[
D_{planned} \approx D_{logical} 	imes (1 + B) + D_{temporary} + D_{headroom}
\]

Công thức cuối chỉ là mô hình lập kế hoạch. Nếu backup là incremental, nén hoặc nằm trên thiết bị khác, phải tính theo chính sách thực tế thay vì nhân bản đơn giản.

### Dung lượng đỉnh trong lúc cập nhật

Một thao tác thay thế snapshot thường tạo tệp mới trước khi đổi tên. Trong lúc đó, bản cũ và bản tạm cùng tồn tại. Nếu ứng dụng đồng thời tạo backup hoặc compact log, dung lượng đỉnh có thể cao hơn dung lượng ổn định nhiều lần.

Ví dụ:

- Snapshot hiện tại: 4 GiB.
- Snapshot mới đang ghi: 4 GiB.
- Một bản backup tạm: 4 GiB.
- Chỉ mục và log: 1 GiB.

Tại thời điểm cao nhất, ứng dụng có thể cần khoảng 13 GiB cộng với headroom và các dữ liệu khác. Nếu chỉ chuẩn bị đúng 9 GiB theo trạng thái sau khi hoàn tất, thao tác cập nhật có thể thất bại vì hết dung lượng trước khi có thể xóa bản cũ.

Vì vậy, hãy lập kế hoạch theo **dung lượng đỉnh trong quy trình**, không chỉ dung lượng sau khi mọi thao tác kết thúc.

### Kiểm tra dung lượng còn trống

`FileStore` cung cấp thông tin dung lượng của nơi lưu trữ:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static long usableBytes(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);
    return store.getUsableSpace();
}
```

`getUsableSpace()` là thông tin tại thời điểm gọi và có thể thay đổi ngay sau đó do tiến trình khác ghi dữ liệu. Nó không phải cam kết rằng một lần ghi trong tương lai sẽ thành công. Ứng dụng vẫn phải xử lý `IOException`, đặc biệt các lỗi hết dung lượng và quota.

## 5. Số lượng tệp ảnh hưởng đến thiết kế như thế nào?

Mỗi tệp là một mục được hệ thống tệp quản lý. Ngoài nội dung, hệ thống còn phải quản lý tên, metadata, quyền truy cập, thời gian, cấu trúc thư mục và các chỉ mục nội bộ. Hàng triệu tệp nhỏ có thể gây ra vấn đề khác với một tệp lớn có cùng tổng dung lượng.

Một số tác động thường gặp:

- Liệt kê thư mục lớn có thể chậm và tạo nhiều đối tượng `Path` hoặc metadata trong bộ nhớ.
- Backup phải xử lý rất nhiều mục riêng lẻ, làm tăng chi phí mở/đóng và kiểm tra.
- Khởi động ứng dụng có thể lâu nếu phải quét toàn bộ cây dữ liệu.
- Xóa hoặc di chuyển hàng loạt có thể tạo tải I/O lớn.
- Công cụ đồng bộ, antivirus, indexer hoặc dịch vụ cloud sync có thể phải xử lý từng mục.
- Một số hệ thống tệp hoặc môi trường triển khai có giới hạn riêng về số mục, tên, độ sâu thư mục và kích thước tệp.

Không nên suy ra một giới hạn chung cho mọi hệ điều hành. Cần xác định loại hệ thống tệp, cấu hình mount, nền tảng triển khai và hành vi của công cụ backup thực tế.

### Nhiều tệp nhỏ hay ít tệp lớn?

| Tiêu chí | Một tệp cho mỗi bản ghi | Gom nhiều bản ghi vào một tệp |
| --- | --- | --- |
| Đọc một bản ghi | Dễ truy cập theo khóa | Có thể cần chỉ mục hoặc quét |
| Cập nhật độc lập | Có thể thay thế riêng từng tệp | Có thể phải ghi lại segment hoặc container |
| Số lượng mục hệ thống tệp | Tăng theo số bản ghi | Ít hơn |
| Cô lập cập nhật | Khóa theo đơn vị tương đối rõ | Nhiều bản ghi có thể tranh chấp cùng container |
| Backup/restore | Có thể chọn từng đơn vị, nhưng nhiều thao tác | Ít mục hơn, nhưng phục hồi từng bản ghi phức tạp hơn |
| Xóa và retention | Dễ xóa theo đơn vị | Có thể cần compaction để thu hồi chỗ trống |

Một tệp cho mỗi bản ghi phù hợp khi bản ghi nhỏ, truy cập theo ID và cần cập nhật độc lập. Gom bản ghi phù hợp khi có rất nhiều bản ghi nhỏ, thường được đọc theo nhóm hoặc theo khoảng thời gian. Không có mô hình nào tốt nhất trong mọi trường hợp.

## 6. Phân vùng thư mục để kiểm soát số mục mỗi thư mục

Khi số lượng tệp tăng lớn, có thể chia dữ liệu thành các thư mục con theo khóa. Mục tiêu là giới hạn số mục cần liệt kê trong một thư mục và giúp backup, dọn dẹp hoặc phân phối tải theo từng vùng.

### 6.1. Phân vùng theo tiền tố khóa

Với UUID hoặc digest hex, có thể dùng một hoặc hai ký tự đầu làm thư mục:

```text
data/
  records/
    00/
    01/
    ...
    fe/
    ff/
```

Nếu dùng hai ký tự hex, số bucket lý thuyết là:

\[
16^2 = 256
\]

Nếu dùng bốn ký tự hex, số bucket là:

\[
16^4 = 65.536
\]

Với \(N\) bản ghi phân bố tương đối đều trên \(K\) bucket, số bản ghi trung bình mỗi bucket xấp xỉ:

\[
N_{bucket} \approx rac{N}{K}
\]

Ví dụ 1.000.000 bản ghi chia đều vào 256 bucket sẽ có khoảng 3.907 bản ghi mỗi bucket. Thực tế có thể lệch do phân bố khóa, nên cần đo số mục lớn nhất ở bucket nóng nhất.

### 6.2. Phân vùng theo thời gian hoặc tenant

Với nhật ký hoặc dữ liệu có retention theo thời gian, phân vùng theo năm/tháng/ngày giúp xóa hoặc lưu trữ một khoảng dữ liệu thuận tiện:

```text
data/
  events/
    2026/
      11/
      12/
    2027/
      01/
```

Với hệ thống nhiều tenant, có thể phân vùng theo tenant hoặc kết hợp tenant với thời gian. Tuy nhiên, nếu một tenant lớn hơn hẳn các tenant khác, phân vùng chỉ theo tenant có thể tạo một thư mục nóng. Có thể kết hợp thêm hash hoặc chia segment trong từng tenant.

### 6.3. Hàm ánh xạ phải ổn định

Một khóa phải luôn ánh xạ đến cùng một vị trí theo phiên bản quy tắc đã công bố. Nếu đổi số ký tự tiền tố hoặc thuật toán băm mà không có migration, ứng dụng có thể không tìm thấy tệp cũ.

Ví dụ với UUID:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.UUID;

static Path recordPath(Path root, UUID id) throws IOException {
    String key = id.toString();
    String shard = key.substring(0, 2);

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path result = normalizedRoot.resolve("records")
            .resolve(shard)
            .resolve(key + ".json")
            .normalize();

    if (!result.startsWith(normalizedRoot)) {
        throw new IOException("Đường dẫn nằm ngoài vùng dữ liệu");
    }
    return result;
}
```

Đoạn mã giả định ID là UUID đã được parse thành kiểu `UUID`, không nhận trực tiếp chuỗi đường dẫn từ người dùng. Trong thực tế, cần tạo thư mục shard khi ghi và áp dụng giao thức ghi nguyên tử, khóa và kiểm tra toàn vẹn tương ứng.

### 6.4. Tránh phân vùng quá sâu hoặc quá nhỏ

Quá ít bucket làm thư mục vẫn lớn. Quá nhiều bucket tạo nhiều thư mục rỗng, tăng chi phí duyệt và backup. Chọn số bucket dựa trên:

- Tổng số bản ghi dự kiến trong vòng đời hệ thống.
- Phân bố khóa và khả năng có bucket nóng.
- Số lượng mục mà công cụ backup và hệ thống tệp xử lý hiệu quả.
- Mức độ song song khi đọc/ghi và cách vận hành dọn dẹp.

Không nên chọn số bucket chỉ dựa trên tổng số bản ghi mà bỏ qua phân bố dữ liệu và workload truy vấn.

## 7. Giới hạn kích thước tệp và cách xử lý tệp lớn

Tệp lớn có thể làm tăng thời gian đọc, ghi, checksum, backup và phục hồi. Nếu ứng dụng dùng `Files.readAllBytes(path)`, toàn bộ nội dung sẽ được nạp vào bộ nhớ. Cách này chỉ phù hợp khi kích thước tệp đã được giới hạn và nằm trong ngân sách heap.

Trước khi đọc một tệp có kích thước không chắc chắn, có thể kiểm tra:

```java
static byte[] readBounded(Path path, long maxBytes) throws IOException {
    long size = Files.size(path);
    if (size > maxBytes) {
        throw new IOException("Tệp vượt giới hạn cho phép: " + size);
    }
    return Files.readAllBytes(path);
}
```

Ví dụ này giúp từ chối tệp đã lớn hơn giới hạn tại thời điểm kiểm tra. Trong môi trường có tiến trình khác cùng sửa tệp, kích thước có thể thay đổi giữa bước kiểm tra và bước đọc. Khi cần bảo đảm mạnh hơn, dùng một luồng đọc có giới hạn byte và kiểm tra số byte thực tế trong lúc đọc.

Với dữ liệu lớn, nên dùng streaming:

- `InputStream` hoặc `BufferedInputStream` để đọc theo buffer.
- `OutputStream` hoặc `FileChannel` để ghi theo từng phần.
- Tính checksum theo luồng thay vì nạp toàn bộ tệp.
- Xử lý từng bản ghi hoặc từng chunk.
- Đặt giới hạn cho kích thước một bản ghi riêng lẻ.

Nếu một đơn vị dữ liệu có thể tăng không giới hạn, hãy cân nhắc tách phần nội dung lớn thành các blob/chunk riêng và lưu metadata tham chiếu. Khi tách, phải có quy tắc commit và dọn blob mồ côi để tránh tham chiếu đến dữ liệu chưa được công bố hoặc xóa dữ liệu vẫn còn được tham chiếu.

## 8. Rotation cho nhật ký và segment dữ liệu

Một tệp log duy nhất tăng mãi sẽ làm việc đọc lại, backup, copy và phục hồi ngày càng nặng. Rotation chia log thành các segment có kích thước hoặc khoảng thời gian giới hạn.

Ví dụ:

```text
data/
  logs/
    events-000001.log
    events-000002.log
    events-000003.log
    events-current.log
```

Có hai chiến lược phổ biến:

- **Theo kích thước:** bắt đầu segment mới khi segment hiện tại đạt ngưỡng byte đã cấu hình.
- **Theo thời gian:** bắt đầu segment mới theo ngày, tuần hoặc tháng.

Có thể kết hợp hai điều kiện: rotation khi đạt giới hạn kích thước hoặc khi đến kỳ mới, tùy điều kiện nào đến trước. Cách này tránh một ngày có lưu lượng lớn tạo ra một tệp quá lớn.

### Quy trình rotation

Một giao thức rotation cần xác định:

1. Cách đồng bộ các writer để chỉ một segment được chuyển trạng thái tại một thời điểm.
2. Cách hoàn tất và đóng segment hiện tại.
3. Cách đặt tên segment mới sao cho duy nhất và có thứ tự.
4. Cách ghi manifest hoặc metadata để xác định segment hợp lệ.
5. Cách phục hồi nếu tiến trình dừng giữa các bước.
6. Cách retention và backup các segment đã đóng.

Segment đã đóng có thể trở thành dữ liệu chỉ đọc, thuận tiện cho checksum, nén, backup và lưu trữ lạnh. Không xóa segment cũ chỉ vì đã tạo segment mới; phải xét retention, backup và khả năng phát lại.

### Kích thước segment không phải giới hạn cứng nếu không có khóa

Nếu nhiều luồng cùng kiểm tra kích thước rồi append, cả hai có thể thấy còn chỗ và cùng ghi, làm segment vượt ngưỡng. Nếu ngưỡng là giới hạn bắt buộc, thao tác kiểm tra – chọn segment – ghi cần được đồng bộ bằng khóa hoặc một writer duy nhất. Có thể chấp nhận vượt ngưỡng nhỏ nếu hợp đồng cho phép và kích thước được kiểm tra lại sau mỗi lần append.

## 9. Compact, retention và xóa dữ liệu cũ

Một hệ thống chỉ thêm dữ liệu mà không có chính sách dọn dẹp sẽ tăng trưởng không giới hạn. Cần xác định vòng đời cho từng loại dữ liệu:

- Dữ liệu nghiệp vụ đang hoạt động.
- Nhật ký vận hành và sự kiện.
- Snapshot và backup.
- Chỉ mục có thể tái tạo.
- Tệp tạm và dữ liệu phục hồi.
- Tệp đã xóa logic nhưng còn được giữ để đồng bộ.

**Retention** quy định dữ liệu được giữ trong bao lâu hoặc giữ bao nhiêu thế hệ. Ví dụ chỉ giữ log chi tiết trong 90 ngày, snapshot hàng ngày trong 30 ngày và snapshot hàng tháng trong 12 tháng. Các mốc cụ thể phụ thuộc yêu cầu nghiệp vụ và chính sách tổ chức.

**Compaction** gom hoặc viết lại dữ liệu để loại bỏ bản ghi đã hết hiệu lực, sự kiện cũ đã được snapshot bao phủ hoặc vùng trống trong container. Compact có thể cần đồng thời tồn tại dữ liệu cũ và dữ liệu mới, vì vậy phải tính dung lượng đỉnh.

Một quy trình compact an toàn thường gồm:

1. Chọn một tập dữ liệu hoặc các segment đã đóng.
2. Đọc và xác minh dữ liệu nguồn.
3. Tạo snapshot/segment mới ở vị trí tạm.
4. Đồng bộ và xác minh dữ liệu mới.
5. Công bố phiên bản mới bằng manifest hoặc thao tác thay thế nguyên tử phù hợp.
6. Chỉ xóa dữ liệu cũ sau khi phiên bản mới được xác nhận và chính sách backup cho phép.

Không xóa tệp đang được tiến trình khác đọc hoặc tham chiếu nếu giao thức chưa xác định rõ hành vi. Với dữ liệu cần đồng bộ nhiều máy, có thể cần tombstone và một khoảng thời gian giữ dấu xóa trước khi thu hồi vật lý.

## 10. Đặt ngân sách và ngưỡng vận hành

Ước lượng chỉ hữu ích khi chuyển thành giới hạn có thể kiểm tra. Mỗi loại dữ liệu nên có một ngân sách:

| Ngưỡng | Ví dụ chính sách | Hành động khi vượt |
| --- | --- | --- |
| Kích thước một bản ghi | Giới hạn byte cho payload sau tuần tự hóa | Từ chối, chia nhỏ hoặc chuyển sang blob |
| Kích thước một tệp | Giới hạn snapshot hoặc segment | Rotation hoặc compact |
| Số tệp mỗi thư mục | Mục tiêu số mục tối đa theo workload | Tạo shard hoặc chuyển partition |
| Tổng dung lượng | Ngân sách dung lượng cho vùng dữ liệu | Cảnh báo, retention hoặc mở rộng |
| Dung lượng trống | Headroom tối thiểu cho update/backup | Tạm dừng tác vụ không thiết yếu và cảnh báo |
| Thời gian backup/restore | Mục tiêu thời gian vận hành | Điều chỉnh partition, snapshot hoặc công cụ backup |
| Tuổi dữ liệu | Thời gian giữ theo loại dữ liệu | Archive hoặc xóa theo chính sách |

Các con số phải được chọn sau khi đo trên môi trường mục tiêu. Một hệ thống tệp cục bộ, volume mạng và ổ đĩa mã hóa có thể có hiệu năng rất khác nhau. Đặt ngưỡng theo khả năng chịu đựng thực tế của ứng dụng, sau đó kiểm thử tải và phục hồi.

### Dự báo theo kịch bản

Có thể lập bảng đơn giản để so sánh:

| Kịch bản | Bản ghi/ngày | Kích thước trung bình | Thời gian giữ | Số bản ghi ước tính |
| --- | ---: | ---: | ---: | ---: |
| Thấp | 500 | 1 KiB | 365 ngày | 182.500 |
| Cơ sở | 2.000 | 1,8 KiB | 365 ngày | 730.000 |
| Cao điểm | 8.000 | 2,5 KiB | 365 ngày | 2.920.000 |

Bảng này chưa tính overhead, chỉ mục, backup và dữ liệu tạm. Nó giúp thấy mức nhạy của dung lượng trước khi triển khai. Khi đã có dữ liệu production, thay các giả định bằng số đo thực tế.

## 11. Quan sát và đo lường sau khi triển khai

Không nên đợi đến khi ổ đĩa đầy mới phát hiện mô hình không còn phù hợp. Hãy theo dõi những chỉ số phản ánh cả dung lượng và chi phí thao tác:

- Tổng số tệp, số thư mục và tổng byte theo loại dữ liệu.
- Kích thước trung bình, p95, p99 và lớn nhất của tệp.
- Số mục lớn nhất trong một thư mục hoặc shard.
- Tốc độ tạo, cập nhật và xóa tệp theo thời gian.
- Dung lượng trống và tốc độ tiêu thụ dung lượng.
- Thời gian quét, mở, đọc, ghi, checksum và backup.
- Số tệp tạm còn sót sau lỗi.
- Thời gian phục hồi từ snapshot và từ backup.
- Tỷ lệ lỗi do hết dung lượng, quota, quyền truy cập hoặc tệp quá lớn.

Nên gắn nhãn metric theo loại dữ liệu hoặc partition thay vì ghi một metric riêng cho từng ID, vì số lượng nhãn có độ phân biệt quá cao cũng làm hệ thống giám sát tăng trưởng nhanh.

### Ví dụ lấy thông tin dung lượng và đo thư mục

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportStore(Path dataDirectory) throws IOException {
    FileStore store = Files.getFileStore(dataDirectory);

    System.out.println("Tổng dung lượng: " + store.getTotalSpace());
    System.out.println("Chưa cấp phát: " + store.getUnallocatedSpace());
    System.out.println("Có thể sử dụng: " + store.getUsableSpace());
}
```

Các giá trị này là số byte và chỉ phản ánh trạng thái tại thời điểm truy vấn. `getUnallocatedSpace()` và `getUsableSpace()` có ý nghĩa khác nhau trên một số nền tảng do quota hoặc quyền người dùng. Không nên dùng chúng thay cho kiểm tra lỗi khi ghi thực tế.

## 12. Chọn mô hình theo hình dạng tăng trưởng

| Hình dạng dữ liệu | Mô hình nên cân nhắc | Lý do |
| --- | --- | --- |
| Ít tài liệu, kích thước nhỏ và ổn định | Một tệp cho mỗi tài liệu hoặc một snapshot | Đơn giản, dễ backup và thay thế |
| Nhiều bản ghi nhỏ, truy cập theo ID | Tệp theo bản ghi kết hợp shard | Tránh một thư mục quá lớn và cập nhật độc lập |
| Nhiều sự kiện theo thời gian | Log chia segment và rotation | Giới hạn kích thước tệp và hỗ trợ retention theo thời gian |
| Nhiều bản ghi nhỏ thường đọc theo nhóm | Container/partition chứa nhiều bản ghi | Giảm số lượng mục hệ thống tệp |
| Dữ liệu lịch sử lớn, ít truy cập | Segment bất biến, nén và archive | Giảm chi phí lưu trữ và backup |
| Snapshot lớn được thay thế định kỳ | Snapshot theo thế hệ và manifest | Có thể xác minh bản mới trước khi công bố |

Nếu tăng trưởng vượt xa dự báo, không nhất thiết phải tiếp tục thêm shard hoặc tăng kích thước ổ đĩa. Hãy xem lại yêu cầu truy vấn, mức đồng thời và nhu cầu giao dịch. Khi cần tìm kiếm phức tạp, nhiều writer, cập nhật nhiều bản ghi cùng lúc hoặc quản lý hàng triệu mục với chỉ mục đa chiều, cơ sở dữ liệu có thể phù hợp hơn việc tự xây dựng tầng lưu trữ tệp.

## 13. Quy trình thiết kế và rà soát quy mô

Khi thiết kế một loại dữ liệu mới, có thể thực hiện theo thứ tự:

1. **Đo workload hiện tại:** số bản ghi, kích thước tệp, tần suất đọc/ghi và phân bố kích thước.
2. **Dự báo tăng trưởng:** dùng tốc độ phát sinh, retention và các kịch bản thấp/cơ sở/cao.
3. **Tính dung lượng logic:** nội dung, metadata ứng dụng, chỉ mục, log và snapshot.
4. **Tính dung lượng đỉnh:** bản cũ, bản mới, backup, compact và headroom cùng tồn tại.
5. **Ước lượng số lượng mục:** số tệp, thư mục, shard và segment theo thời gian.
6. **Chọn cách phân vùng:** theo khóa, tenant hoặc thời gian dựa trên truy vấn và retention.
7. **Đặt giới hạn:** kích thước bản ghi, tệp, segment, số mục mỗi shard và tổng dung lượng.
8. **Thiết kế rotation/compact:** xác định điểm commit, khóa, phục hồi và thứ tự xóa dữ liệu cũ.
9. **Kiểm thử tải:** tạo dữ liệu với phân bố gần thực tế, bao gồm bản ghi cực lớn và bucket nóng.
10. **Diễn tập backup/restore:** đo thời gian và dung lượng đỉnh trong điều kiện gần production.
11. **Theo dõi và điều chỉnh:** so sánh số đo thực tế với dự báo, cập nhật ngưỡng trước khi chạm giới hạn.

## 14. Checklist trước khi đưa lưu trữ vào vận hành

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Tốc độ phát sinh dữ liệu đã được đo chưa? | Có số liệu theo ngày/tuần và cao điểm |
| Kích thước bản ghi có phân bố rõ không? | Có trung bình, p95, p99 và giới hạn cực đại |
| Retention đã được xác định chưa? | Có thời hạn hoặc số thế hệ cho từng loại dữ liệu |
| Dung lượng đỉnh đã tính chưa? | Có tính tệp tạm, backup và compact |
| Số tệp và số mục mỗi thư mục đã ước lượng chưa? | Có kế hoạch shard/partition khi tăng trưởng |
| Tệp lớn có được đọc theo streaming không? | Có giới hạn bộ nhớ và giới hạn byte |
| Log có rotation không? | Có kích thước/thời gian segment và retention |
| Dữ liệu cũ được compact hoặc archive thế nào? | Có quy trình commit và phục hồi |
| Có metric và cảnh báo không? | Theo dõi số tệp, byte, tốc độ tăng và thời gian thao tác |
| Đã thử tải và restore chưa? | Có kết quả đo trên hệ thống tệp mục tiêu |

Việc xác định mức tăng trưởng, kích thước tệp và số lượng tệp giúp mô hình lưu trữ có thể vận hành lâu dài. Khi dự báo được workload, tính cả dung lượng đỉnh, chọn cách phân vùng phù hợp và đặt ngưỡng có thể quan sát, ứng dụng Java có thể sử dụng `Path` và `Files` một cách có kiểm soát hơn khi dữ liệu tiếp tục tăng.
