# Thiết kế cấu trúc thư mục theo tập dữ liệu và loại đối tượng

Khi lưu dữ liệu bằng tệp, cấu trúc thư mục là một phần của thiết kế lưu trữ. Cách chia thư mục quyết định ứng dụng tìm một bản ghi như thế nào, giới hạn số tệp trong một thư mục ra sao, phân quyền cho từng nhóm dữ liệu, xoay vòng và backup như thế nào, cũng như cách phục hồi khi một phần dữ liệu bị lỗi.

Một cấu trúc tốt bắt đầu từ cách ứng dụng truy cập dữ liệu và vòng đời của từng loại đối tượng. Dữ liệu theo tenant, loại bản ghi, ngày tạo hoặc trạng thái có thể cần các nhánh riêng. Cấu trúc quá phẳng khiến một thư mục chứa quá nhiều entry; cấu trúc quá sâu làm tăng số lần tra cứu đường dẫn và độ phức tạp vận hành. Không có một cây thư mục tối ưu cho mọi filesystem, vì vậy cần thiết kế có chủ đích và đo trên môi trường triển khai.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Các ví dụ dùng Java 11 trở lên. `Path` biểu diễn vị trí, `Files` thực hiện thao tác I/O; quy tắc tổ chức bên dưới là hợp đồng do ứng dụng định nghĩa.

## Mục tiêu

Sau bài học, bạn có thể:

- Thiết kế cây thư mục dựa trên tập dữ liệu, loại đối tượng và kiểu truy cập.
- Chọn cách phân vùng theo tenant, thời gian, loại dữ liệu hoặc hash.
- Đặt tên thư mục và tệp ổn định, tránh xung đột và path traversal.
- Tách dữ liệu đang hoạt động, staging, archive, quarantine, index và backup theo vòng đời.
- Tạo và duyệt thư mục bằng Java NIO.2.
- Quản lý số lượng entry, quyền truy cập, symbolic link, cleanup và phục hồi.
- Kiểm thử cấu trúc thư mục với nhiều tập dữ liệu và điều kiện vận hành.

## 1. Cấu trúc thư mục là một phần của mô hình lưu trữ

Một tệp không chỉ có nội dung. Trong ứng dụng, tệp còn thuộc về một tập dữ liệu, một loại đối tượng, một chủ sở hữu hoặc tenant, một generation và một trạng thái vòng đời. Nếu tất cả tệp được đặt chung trong một thư mục, ứng dụng phải tự suy luận những quan hệ này từ tên tệp hoặc nội dung. Khi số lượng tệp tăng, việc tìm kiếm, dọn dẹp và phân quyền trở nên khó khăn.

Ví dụ, hệ thống quản lý khách hàng có thể lưu:

- Hồ sơ khách hàng (customer records).
- Tệp đính kèm (attachments).
- Chỉ mục tra cứu (indexes).
- Tệp tạm trong khi ghi (staging files).
- Bản lưu trữ cũ (archives).
- Backup và dữ liệu cần cách ly để điều tra (quarantine).

Các nhóm này có kiểu truy cập và chính sách retention khác nhau. Hồ sơ có thể được đọc thường xuyên; tệp đính kèm có thể lớn; index có thể tái tạo; staging cần dọn khi tiến trình dừng giữa chừng; backup cần được bảo vệ khỏi thao tác xóa của tiến trình ứng dụng thông thường.

Vì vậy, hãy xem cây thư mục như một schema vật lý. Cần ghi lại ý nghĩa từng nhánh, quy tắc đặt tên, quyền sở hữu, định dạng nội dung, cách tạo, cách cập nhật, cách xóa và cách phục hồi.

## 2. Bắt đầu từ các chiều phân loại dữ liệu

Trước khi vẽ cây thư mục, liệt kê các chiều phân loại có ý nghĩa trong nghiệp vụ:

| Chiều phân loại | Ví dụ | Khi nào nên dùng làm nhánh thư mục? |
|---|---|---|
| Tập dữ liệu | `customers`, `orders`, `events` | Khi mỗi tập có schema, vòng đời hoặc chính sách truy cập khác nhau. |
| Loại đối tượng | `records`, `attachments`, `exports` | Khi loại dữ liệu có kích thước, quyền hoặc cách xử lý khác nhau. |
| Tenant/chủ sở hữu | `tenant-<id>` | Khi cần cô lập dữ liệu, backup, retention hoặc phân quyền theo tenant. |
| Thời gian | `year/month/day` | Khi dữ liệu append theo thời gian, truy vấn theo khoảng ngày hoặc retention theo tuổi. |
| Trạng thái | `staging`, `active`, `archive`, `quarantine` | Khi đối tượng chuyển qua các giai đoạn xử lý khác nhau. |
| Bucket/hash | `00` đến `ff` | Khi cần phân tán số lượng lớn đối tượng vào nhiều thư mục con. |
| Generation/version | `generation-000042` | Khi cần snapshot bất biến, rollback hoặc migration. |

Không nhất thiết đưa mọi chiều vào đường dẫn. Mỗi cấp thư mục làm tăng độ sâu và số thao tác tra cứu. Chỉ chọn chiều giúp cải thiện một nhu cầu cụ thể như định tuyến truy cập, cô lập quyền, retention hoặc giới hạn số entry. Những thuộc tính ít dùng để định tuyến có thể nằm trong manifest hoặc nội dung bản ghi.

## 3. Một cấu trúc tham khảo cho kho dữ liệu

Với ứng dụng có nhiều tập dữ liệu và nhiều loại đối tượng, có thể bắt đầu từ cấu trúc:

```text
app-data/
  datasets/
    customers/
      records/
      attachments/
      indexes/
    orders/
      records/
      indexes/
    events/
      partitions/
  staging/
  archive/
  quarantine/
  locks/
  manifests/
  backup/
```

Ý nghĩa từng nhánh:

- `datasets/`: dữ liệu nghiệp vụ đang được ứng dụng quản lý.
- `customers/`, `orders/`, `events/`: tách theo tập dữ liệu để áp dụng schema và quy tắc riêng.
- `records/`: bản ghi chính, có định dạng và quy tắc version rõ ràng.
- `attachments/`: tệp nhị phân lớn được tham chiếu từ bản ghi.
- `indexes/`: chỉ mục có thể tra cứu nhanh và có thể xây dựng lại từ dữ liệu gốc nếu thiết kế cho phép.
- `partitions/`: vùng phân chia theo thời gian, tenant hoặc bucket.
- `staging/`: dữ liệu chưa được công bố; chỉ reader có quy tắc rõ ràng mới được phép đọc.
- `archive/`: dữ liệu đã ngừng hoạt động nhưng vẫn phải giữ.
- `quarantine/`: dữ liệu lỗi hoặc không xác định được trạng thái, được cách ly để kiểm tra.
- `locks/`: tệp khóa ổn định dùng trong giao thức phối hợp liên tiến trình.
- `manifests/`: metadata mô tả generation, checksum, schema hoặc trạng thái tập dữ liệu.
- `backup/`: bản sao phục hồi có quyền và vòng đời riêng.

Đây là một mẫu khởi đầu, không phải cấu trúc bắt buộc. Với ứng dụng nhỏ, một số nhánh có thể không cần thiết. Với kho lớn, có thể tách backup sang filesystem hoặc thiết bị khác để giảm rủi ro sự cố cùng miền.

## 4. Chọn cách phân vùng thư mục

Phân vùng (partitioning) chia tập dữ liệu lớn thành các nhóm nhỏ hơn. Chọn khóa phân vùng theo truy vấn thường gặp và vòng đời dữ liệu.

### Phân vùng theo loại dữ liệu

```text
data/
  customers/
  orders/
  invoices/
  attachments/
```

Phù hợp khi từng loại đối tượng có schema, quyền truy cập hoặc retention khác nhau. Cách này đơn giản và dễ hiểu, nhưng không tự giải quyết số lượng lớn tệp trong một loại dữ liệu.

### Phân vùng theo tenant

```text
data/
  tenants/
    8b7c.../
      customers/
      orders/
      attachments/
    1a2d.../
      customers/
      orders/
      attachments/
```

Phù hợp khi thao tác phổ biến bắt đầu từ tenant: tải dữ liệu tenant, backup, xóa theo yêu cầu hoặc áp dụng quota. Cần cân nhắc số tenant rất lớn, tenant có dữ liệu quá ít hoặc quá nhiều, và chính sách cô lập quyền ở cấp thư mục.

Không dùng trực tiếp tên tenant do người dùng nhập làm tên thư mục. Dùng ID ổn định đã được xác thực, chẳng hạn UUID hoặc một khóa nội bộ được mã hóa theo quy tắc an toàn. Tên hiển thị có thể thay đổi và có thể chứa ký tự đặc biệt.

### Phân vùng theo thời gian

```text
events/
  2026/
    12/
      08/
        events-0001.log
      09/
        events-0001.log
```

Phù hợp với event log, dữ liệu telemetry hoặc dữ liệu có retention theo ngày/tháng. Khi truy vấn theo khoảng thời gian, ứng dụng chỉ cần duyệt những partition liên quan. Cần thống nhất timezone dùng để tạo partition, thường lưu timestamp theo UTC và quy định rõ ranh giới ngày.

Nếu đồng hồ hệ thống hoặc timezone thay đổi, dữ liệu vẫn phải được định tuyến nhất quán. Không dùng chuỗi thời gian do client gửi trực tiếp làm path segment nếu chưa parse và chuẩn hóa.

### Phân vùng theo hash/bucket

Nếu có rất nhiều đối tượng với ID ngẫu nhiên, có thể lấy một phần hash ổn định của ID để chọn thư mục:

```text
records/
  00/
  01/
  02/
  ...
  ff/
```

Ví dụ ID có SHA-256, hai ký tự hex đầu tiên chọn bucket. Cách này phân tán entry khi ID phân bố đủ tốt và tránh một thư mục chứa toàn bộ đối tượng. Cần dùng thuật toán hash ổn định qua các phiên bản; không dùng `Object.hashCode()` của Java làm định danh lưu trữ lâu dài vì nó không phải hợp đồng hash bền vững.

### Kết hợp nhiều chiều

Một đường dẫn có thể kết hợp tenant, loại dữ liệu và thời gian:

```text
data/tenants/<tenant-id>/events/2026/12/09/<event-id>.json
```

Mỗi cấp cần có lý do. Nếu một truy vấn chỉ biết event ID mà không biết tenant hoặc ngày, cấu trúc này buộc ứng dụng phải tìm kiếm rộng hoặc cần index toàn cục. Có thể chọn bucket theo event ID trước, hoặc lưu index ánh xạ ID sang đường dẫn.

## 5. Cân bằng độ sâu và số entry trong mỗi thư mục

Một thư mục có quá nhiều entry có thể làm thao tác liệt kê, backup, xóa hoặc đồng bộ chậm trên một số filesystem. Nhưng chia thành quá nhiều cấp cũng tăng độ phức tạp và số lần tra cứu đường dẫn. Hành vi phụ thuộc filesystem, hệ điều hành, cache và công cụ vận hành; không có một giới hạn số entry đúng cho mọi môi trường.

Hãy thiết kế theo các nguyên tắc:

- Ước lượng số đối tượng tối đa trong một nhánh theo tăng trưởng dự kiến.
- Dùng partition/bucket khi một thư mục có thể tích lũy quá nhiều entry.
- Tránh tạo một thư mục cho mỗi đối tượng nếu đối tượng không cần quyền hoặc vòng đời riêng.
- Tránh tạo cây thư mục sâu chỉ để mã hóa metadata có thể lưu trong manifest.
- Đo thời gian tạo, mở, liệt kê, rename, delete và backup với số lượng entry gần production.
- Theo dõi các thư mục tăng trưởng bất thường để điều chỉnh partition strategy.

Ví dụ, với vài nghìn tệp có thể dùng một thư mục theo loại dữ liệu. Với hàng triệu đối tượng, có thể cần bucket hoặc partition theo tenant/ngày. Con số cụ thể phải được xác nhận bằng benchmark trên filesystem mục tiêu.

## 6. Quy tắc đặt tên tệp và thư mục

Tên nên ổn định, có thể dự đoán và không phụ thuộc vào dữ liệu hiển thị có thể thay đổi. Một quy ước có thể gồm:

```text
<object-id>.<format-extension>
<dataset>-<date>-<sequence>.<extension>
generation-<zero-padded-number>/
```

Ví dụ:

```text
customers/records/550e8400-e29b-41d4-a716-446655440000.json
events/2026/12/09/events-000042.ndjson
generations/generation-000042/manifest.json
```

### Các nguyên tắc đặt tên

- Ưu tiên ID bất biến như UUID hoặc ID nội bộ hơn tên người, email hay tiêu đề do người dùng nhập.
- Chọn một kiểu chữ nhất quán, thường là chữ thường ASCII cho các thành phần cố định.
- Dùng phần mở rộng để gợi ý định dạng, nhưng vẫn kiểm tra nội dung/header khi đọc.
- Không nhúng quá nhiều metadata vào tên; manifest nên giữ thông tin có thể thay đổi.
- Quy định độ dài tối đa và ký tự hợp lệ cho từng thành phần.
- Xử lý xung đột do filesystem không phân biệt hoa thường hoặc chuẩn hóa Unicode khác nhau.
- Tên tạm phải phân biệt với tên đã công bố, ví dụ tiền tố `.tmp-` hoặc hậu tố `.pending`.

Không dùng chuỗi tùy ý từ request để tạo path. Dữ liệu như `../../secrets`, `C:\\Windows` hoặc tên có dấu phân cách có thể khiến đường dẫn thoát khỏi thư mục gốc dự kiến. Kể cả khi loại bỏ `..`, vẫn phải xét symbolic link và thay đổi đồng thời.

## 7. Xây dựng đường dẫn an toàn bằng Path

Nên giữ một root dữ liệu đã cấu hình và tạo đường dẫn con từ root đó. Không nối chuỗi bằng dấu `/` hoặc `\\`; dùng `resolve` để provider xử lý quy tắc đường dẫn.

Ví dụ dùng UUID làm thành phần đường dẫn:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

final class CustomerStoreLayout {
    private final Path root;

    CustomerStoreLayout(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        this.root = configuredRoot.toRealPath();
    }

    Path customerDirectory(UUID tenantId) {
        return root.resolve("tenants")
                .resolve(tenantId.toString())
                .resolve("customers");
    }

    Path customerRecord(UUID tenantId, UUID customerId) {
        return customerDirectory(tenantId)
                .resolve(customerId.toString() + ".json");
    }

    void ensureTenant(UUID tenantId) throws IOException {
        Files.createDirectories(customerDirectory(tenantId));
    }
}
```

`toRealPath()` ở constructor yêu cầu root tồn tại và phân giải đường dẫn theo provider. UUID giúp loại bỏ phần lớn nguy cơ path traversal từ tên do người dùng nhập. Nếu dùng ID dạng chuỗi, hãy xác thực theo grammar chặt chẽ trước khi đưa vào `resolve`.

### Kiểm tra thành phần đường dẫn từ chuỗi

Khi một thành phần không thể biểu diễn bằng kiểu dữ liệu như UUID, hãy kiểm tra nó là đúng một tên đơn, không phải đường dẫn tuyệt đối hoặc đường dẫn có nhiều thành phần:

```java
import java.nio.file.Path;

String validateSegment(String value) {
    if (value == null || !value.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")) {
        throw new IllegalArgumentException("Invalid path segment");
    }
    return value;
}

Path child(Path root, String rawSegment) {
    String segment = validateSegment(rawSegment);
    Path candidate = root.resolve(segment).normalize();
    if (!candidate.startsWith(root.normalize())) {
        throw new IllegalArgumentException("Path escapes data root");
    }
    return candidate;
}
```

Grammar giới hạn ký tự giúp loại bỏ dấu phân cách và các thành phần `.`/`..`. Ví dụ vẫn cần được bổ sung quy tắc dành riêng cho nền tảng nếu tên có thể là tên thiết bị đặc biệt trên Windows; tốt nhất dùng ID nội bộ được sinh bởi ứng dụng.

`normalize()` và `startsWith()` chỉ kiểm tra đường dẫn theo cú pháp. Chúng không ngăn một thư mục con là symbolic link trỏ ra ngoài root. Nếu thư mục dữ liệu có thể bị người dùng hoặc tiến trình không tin cậy thay đổi, cần kiểm soát quyền ghi trên cây thư mục, xử lý symbolic link rõ ràng và cân nhắc API thao tác tương đối an toàn mà provider hỗ trợ. `toRealPath()` cũng không loại bỏ race condition nếu cây thư mục có thể bị thay đổi sau khi kiểm tra.

## 8. Tạo cấu trúc thư mục bằng Files

`Files.createDirectories` tạo thư mục cùng các thư mục cha còn thiếu. Đây thường là lựa chọn phù hợp khi khởi tạo root hoặc nhánh theo tenant:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path records = dataRoot.resolve("tenants")
        .resolve(tenantId.toString())
        .resolve("customers");

Files.createDirectories(records);
```

Nếu đường dẫn đã tồn tại là thư mục, phương thức không báo lỗi chỉ vì nó đã có. Nếu một thành phần trên đường dẫn là tệp thường thay vì thư mục, thao tác sẽ thất bại. Luôn xử lý `IOException` vì thiếu quyền, filesystem read-only hoặc lỗi thiết bị vẫn có thể xảy ra.

`Files.createDirectory(path)` chỉ tạo một thư mục tại vị trí được chỉ định và yêu cầu thư mục cha đã tồn tại. Nó hữu ích khi ứng dụng muốn phát hiện tên đã tồn tại thay vì chấp nhận thư mục hiện có.

### Khởi tạo nhiều nhánh

```java
void initializeLayout(Path root) throws IOException {
    Files.createDirectories(root.resolve("datasets/customers/records"));
    Files.createDirectories(root.resolve("datasets/customers/attachments"));
    Files.createDirectories(root.resolve("datasets/customers/indexes"));
    Files.createDirectories(root.resolve("staging"));
    Files.createDirectories(root.resolve("archive"));
    Files.createDirectories(root.resolve("quarantine"));
    Files.createDirectories(root.resolve("locks"));
    Files.createDirectories(root.resolve("manifests"));
}
```

Hãy gọi khởi tạo ở một nơi có quyền sở hữu rõ ràng, ví dụ startup của dịch vụ hoặc bước provision dữ liệu. Nhiều thread có thể cùng gọi `createDirectories`, nhưng các thao tác tạo/xóa và áp dụng quyền vẫn cần được thiết kế nhất quán. Không dùng việc tạo thư mục như cơ chế khóa hoặc commit.

## 9. Tách staging, active, archive và quarantine

Một đối tượng thường đi qua nhiều trạng thái. Đặt trạng thái vào cấu trúc thư mục giúp vận hành và cleanup dễ hiểu hơn:

```text
datasets/customers/
  staging/
    .tmp-<operation-id>/
  active/
    <customer-id>.json
  archive/
    <year>/<month>/<customer-id>-<revision>.json
  quarantine/
    <customer-id>-<failure-id>.bin
```

- `staging`: dữ liệu đang được tạo, chưa được reader bình thường sử dụng.
- `active`: dữ liệu đã qua validation và được công bố.
- `archive`: phiên bản cũ được giữ theo retention hoặc yêu cầu audit.
- `quarantine`: dữ liệu lỗi, sai schema hoặc không xác định được trạng thái; cần quyền truy cập hạn chế và quy trình xử lý riêng.

Không nên chỉ dựa vào việc tệp nằm trong `active` để tin nội dung hợp lệ. Reader vẫn cần kiểm tra version, length, checksum và các bất biến cần thiết. Thư mục là một phần của trạng thái vận hành, còn manifest hoặc header mô tả trạng thái dữ liệu.

### Ghi tệp tạm cùng filesystem với đích

Khi tạo tệp mới, hãy tạo staging trong cùng filesystem với đích nếu dự định di chuyển nguyên tử. Sau khi ghi và kiểm tra xong, dùng `Files.move` với `ATOMIC_MOVE` nếu provider hỗ trợ.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishFile(Path target, byte[] content) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException | Error failure) {
        // Nếu publish thất bại, thử dọn tệp tạm nhưng giữ nguyên lỗi chính.
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
```

Ví dụ minh họa việc ghi vào tệp tạm cùng thư mục đích. Trong ứng dụng thực tế, cần kiểm tra `target` thuộc root dữ liệu dự kiến, kiểm tra nội dung trước khi publish và xác định chính sách khi đích đã tồn tại. Với `ATOMIC_MOVE`, hành vi khi đích đã tồn tại phụ thuộc implementation; `REPLACE_EXISTING` không tạo bảo đảm thay thế giống nhau trên mọi provider. Nếu không thể atomic move mà nghiệp vụ yêu cầu nguyên tử, hãy báo lỗi và phục hồi theo chính sách thay vì tự động fallback.

`force(true)` yêu cầu đồng bộ nội dung và metadata của tệp theo hợp đồng Java/provider; nó không đảm bảo đồng bộ entry của thư mục sau move trên mọi nền tảng. Atomic move cũng không tạo giao dịch cho nhiều tệp. Nếu payload và manifest ở hai vị trí khác nhau, hãy dùng generation/manifest để công bố cả bộ dữ liệu nhất quán.

## 10. Đặt index và metadata ở đâu?

Metadata có thể nằm trong header của tệp, trong manifest, trong sidecar hoặc trong một kho metadata riêng. Vị trí phù hợp phụ thuộc số lượng tệp, kiểu truy vấn và cách cập nhật.

| Cách lưu | Ưu điểm | Điều cần quản lý |
|---|---|---|
| Header trong payload | Metadata gắn trực tiếp với nội dung | Cần parser version và kiểm tra header trước khi đọc payload. |
| Sidecar cạnh payload | Dễ kiểm tra và thay đổi metadata độc lập | Hai tệp có thể lệch trạng thái nếu cập nhật không nguyên tử. |
| Manifest cho generation | Mô tả cả nhóm tệp và checksum | Phải công bố manifest sau khi các tệp thành phần hoàn tất. |
| Index tập trung | Tra cứu nhanh theo ID hoặc thuộc tính | Index phải đồng bộ với dữ liệu gốc và có thể cần rebuild. |
| Thư mục partition | Định tuyến truy cập trực quan | Tên partition và quy tắc phân vùng phải ổn định qua phiên bản. |

Ví dụ một generation:

```text
datasets/events/generations/
  generation-000042/
    events.dat
    index.dat
    manifest.json
  generation-000043/
    events.dat
    index.dat
    manifest.json
datasets/events/CURRENT
```

`CURRENT` trỏ đến generation đã được công bố. Reader đọc pointer một lần rồi sử dụng các tệp trong cùng generation. Writer tạo generation mới, kiểm chứng payload/index/manifest rồi mới cập nhật pointer. Retention chỉ xóa generation cũ khi không còn reader sử dụng và vẫn giữ đủ bản phục hồi.

Không đặt index tái tạo được trong cùng thư mục với dữ liệu gốc nếu cleanup có thể xóa nhầm cả hai. Hãy ghi rõ thành phần nào là nguồn dữ liệu chuẩn (source of truth) và thành phần nào có thể rebuild.

## 11. Phân quyền và cô lập dữ liệu

Cấu trúc thư mục có thể hỗ trợ phân quyền theo dataset hoặc tenant, nhưng việc tạo thư mục con không tự động tạo ranh giới bảo mật. Cần thiết lập quyền ở root và các nhánh, giới hạn tài khoản dịch vụ, và kiểm tra quyền thực tế trên filesystem.

Một số nguyên tắc:

- Chỉ cấp quyền đọc/ghi cho tài khoản dịch vụ và người vận hành cần thiết.
- Tách backup khỏi quyền xóa thông thường của tiến trình ứng dụng.
- Hạn chế quyền ghi vào thư mục cha để người dùng không tin cậy không thể thay symbolic link hoặc đổi tên entry.
- Không cho phép tenant A truy cập đường dẫn tenant B chỉ bằng cách thay ID trong request; kiểm tra quyền nghiệp vụ trước khi tạo path.
- Cách ly thư mục `quarantine` để parser hoặc job bình thường không tự động nạp lại dữ liệu lỗi.
- Bảo vệ tệp khóa, manifest và pointer vì chúng có thể ảnh hưởng đến trạng thái toàn kho.

`PosixFilePermissions` và `AclFileAttributeView` không được hỗ trợ đồng nhất trên mọi hệ điều hành/provider. Có thể kiểm tra attribute view được hỗ trợ trước khi áp dụng quyền đặc thù. Không giả định một lời gọi đặt quyền có cùng ý nghĩa trên Windows, Linux, macOS, filesystem mạng và container volume.

### Symbolic link và đường dẫn thoát root

Một thư mục con có thể là symbolic link trỏ đến vị trí bên ngoài root. Việc `normalize()` rồi kiểm tra `startsWith(root)` không phát hiện được mọi trường hợp này. Nếu cây dữ liệu có thể bị sửa bởi tác nhân không tin cậy, hãy giới hạn quyền ghi lên thư mục cha, kiểm tra link theo chính sách và tránh khoảng thời gian giữa kiểm tra với sử dụng.

Java có `SecureDirectoryStream` cho các thao tác tương đối với thư mục đang mở và có thể cung cấp khả năng chống một số kiểu thay đổi đường dẫn cạnh tranh. Tuy nhiên, hỗ trợ này là tùy chọn của provider; kiểm tra provider có trả về `SecureDirectoryStream` hay không trước khi dựa vào nó. Đây là kỹ thuật nâng cao, không thay thế quyền filesystem và kiểm soát đầu vào.

## 12. Duyệt và tìm kiếm trong cây thư mục

`Files.list` duyệt một cấp con; `Files.walk` duyệt cây thư mục; `Files.find` cho phép lọc dựa trên đường dẫn và thuộc tính. Các phương thức trả về `Stream` cần được đóng.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

void listRecordFiles(Path recordsDirectory) throws IOException {
    try (var paths = Files.list(recordsDirectory)) {
        paths.filter(Files::isRegularFile)
             .forEach(System.out::println);
    }
}

void findOldFiles(Path root) throws IOException {
    try (var paths = Files.find(root, Integer.MAX_VALUE,
            (path, attrs) -> attrs.isRegularFile()
                    && path.getFileName().toString().endsWith(".tmp"))) {
        paths.forEach(System.out::println);
    }
}
```

Ví dụ thứ hai tìm tệp `.tmp` trong toàn cây. `Files.find` và `Files.walk` không theo symbolic link mặc định; nếu bật `FOLLOW_LINKS`, cần giới hạn độ sâu và xử lý vòng lặp link. Với cây lớn, không thu thập toàn bộ kết quả vào một danh sách nếu có thể xử lý theo luồng.

Khi cần xử lý lỗi từng thư mục, dùng `Files.walkFileTree` với `FileVisitor`. Cách này cho phép quyết định tiếp tục, bỏ qua hoặc dừng khi gặp `IOException`, phù hợp với backup, kiểm kê và cleanup có kiểm soát.

## 13. Cleanup, retention và phục hồi

Thư mục staging có thể chứa tệp mồ côi sau khi tiến trình bị dừng. Archive có thể tích lũy theo thời gian. Index có thể cũ hơn payload. Nếu không có chính sách cleanup, dung lượng sẽ tăng không giới hạn; nếu cleanup quá mạnh, dữ liệu còn được reader dùng hoặc bản backup cuối cùng có thể bị xóa.

### Quy tắc cleanup

- Chỉ xóa staging cũ sau khi xác nhận không còn writer hoặc tiến trình nào sở hữu operation đó.
- Dùng tuổi tệp như một tín hiệu, không phải bằng chứng duy nhất rằng tệp không còn được sử dụng.
- Không xóa tệp khóa ổn định trong khi các tiến trình có thể đang mở hoặc khóa nó.
- Chỉ xóa archive theo retention đã phê duyệt và sau khi kiểm tra yêu cầu audit/rollback.
- Giữ quarantine cho đến khi có quyết định xử lý; không tự động đưa tệp lỗi trở lại active.
- Có log/audit về số tệp, dung lượng, lý do và thời điểm cleanup.

### Backup giữ nguyên cấu trúc có ý nghĩa

Backup nên giữ các quan hệ giữa payload, manifest, index và pointer cần thiết để khôi phục. Nếu backup chỉ sao chép payload nhưng bỏ manifest/version, ứng dụng có thể không biết cách diễn giải dữ liệu. Nếu index không được sao chép, cần xác định khả năng rebuild và thời gian cần thiết.

Khi có thể, tạo snapshot nhất quán hoặc backup một generation bất biến. Không sao chép cây dữ liệu đang thay đổi mà không có snapshot/lock hoặc giao thức xác định tập tệp thuộc cùng một thời điểm. Định kỳ restore vào một thư mục riêng và chạy cùng bộ kiểm chứng như dữ liệu đang hoạt động.

### Khôi phục sau crash

Khi khởi động:

1. Đọc manifest hoặc pointer hiện hành.
2. Bỏ qua thư mục staging chưa được công bố.
3. Xác minh generation/payload theo version, kích thước, checksum và quy tắc nghiệp vụ.
4. Nếu bản hiện hành không hợp lệ, thử generation trước hoặc backup theo thứ tự chính sách.
5. Ghi nhận quyết định phục hồi và cách ly dữ liệu lỗi.
6. Chỉ tiếp tục ghi sau khi trạng thái hiện hành đã được xác định và writer lock được lấy thành công.

Không chọn thư mục có tên generation lớn nhất một cách mù quáng. Generation mới nhất có thể là bản ghi dở dang. Pointer/manifest là cơ chế công bố; validation là cơ chế xác nhận dữ liệu.

## 14. Những lỗi thiết kế thường gặp

### Một thư mục chứa mọi loại dữ liệu

Khó áp dụng retention, phân quyền và backup khác nhau. Tách theo tập dữ liệu hoặc loại đối tượng khi có khác biệt thực sự về vòng đời.

### Tạo thư mục quá sâu

Đường dẫn dài, thao tác phức tạp và khó vận hành. Chỉ thêm cấp khi nó giúp định tuyến, cô lập hoặc quản lý dữ liệu.

### Dùng tên hiển thị làm tên tệp

Tên có thể đổi, chứa dấu phân cách, ký tự cấm hoặc tạo xung đột. Dùng ID ổn định và giữ tên hiển thị trong nội dung/metadata.

### Dùng `hashCode()` làm bucket bền vững

`hashCode()` không phải hợp đồng hash lưu trữ lâu dài. Dùng thuật toán hash được chỉ định rõ và giữ ổn định qua các phiên bản.

### Coi `normalize()` là biện pháp bảo mật đầy đủ

Symbolic link và race condition vẫn có thể đưa thao tác ra ngoài root. Kiểm soát quyền trên cây thư mục và kiểm tra link theo mô hình đe dọa.

### Đặt staging trên filesystem khác với đích

Move giữa filesystem có thể không atomic hoặc không được hỗ trợ. Tạo tệp tạm cùng filesystem với tệp đích nếu cần atomic move.

### Xóa tệp khóa sau mỗi lần sử dụng

Tiến trình khác có thể đang giữ handle đến đối tượng cũ trong khi tiến trình mới tạo tệp khóa mới cùng tên. Giữ lock file ổn định và chỉ giải phóng khóa, không xóa file theo từng lượt.

### Cleanup dựa duy nhất vào timestamp

Một tệp cũ có thể vẫn đang được sử dụng hoặc cần phục hồi. Kết hợp lock/lease, trạng thái manifest, tuổi tệp và chính sách retention.

## 15. Quy trình thiết kế cấu trúc thư mục

1. **Liệt kê dataset và object type**: xác định nguồn dữ liệu chuẩn, tệp phụ, index, manifest và backup.
2. **Mô tả workload**: truy vấn thường gặp, append, random access, số lượng entry và tần suất cập nhật.
3. **Chọn khóa partition**: tenant, thời gian, loại dữ liệu, hash hoặc kết hợp một số chiều.
4. **Đặt quy tắc tên**: ID ổn định, ký tự cho phép, độ dài và xử lý collision.
5. **Định nghĩa lifecycle**: staging, active, archive, quarantine và thời điểm chuyển trạng thái.
6. **Xác định quyền**: tài khoản nào đọc/ghi/xóa từng nhánh; kiểm soát symbolic link và thư mục cha.
7. **Thiết kế commit**: vị trí tệp tạm, manifest, pointer, atomic move và force theo yêu cầu.
8. **Định nghĩa cleanup/backup**: retention, reader đang dùng, khôi phục và kiểm chứng backup.
9. **Đo và kiểm thử**: số entry lớn, độ sâu, tốc độ liệt kê, backup, restore và lỗi giữa chừng.

## 16. Kiểm thử cấu trúc thư mục

Hãy kiểm thử trên một thư mục tạm riêng và tạo dữ liệu có quy mô gần với dự kiến production. Các trường hợp nên có:

- Tạo mới root, thư mục cha thiếu và thư mục đã tồn tại.
- Một tenant có ít dữ liệu và tenant có số lượng đối tượng rất lớn.
- Partition theo ngày ở ranh giới timezone/ngày mới.
- Bucket hash với phân bố ID lệch hoặc dữ liệu đầu vào bất thường.
- Tên ID không hợp lệ, trùng tên, khác hoa thường và ký tự Unicode.
- Đường dẫn chứa `..`, đường dẫn tuyệt đối và symbolic link trỏ ra ngoài root.
- Nhiều tiến trình cùng tạo thư mục hoặc công bố cùng một đối tượng.
- Crash khi tệp còn ở staging và khi pointer đang được cập nhật.
- Cleanup khi reader còn dùng generation cũ.
- Backup/restore giữ nguyên manifest, index, version và checksum.
- Filesystem thiếu hỗ trợ POSIX permission, atomic move hoặc attribute view dự kiến.

Đo thời gian tạo, mở, liệt kê, tìm kiếm, rename, delete và backup. Ghi nhận hệ điều hành, Java runtime, filesystem, số lượng entry và độ sâu cây thư mục. Kết quả trên ổ SSD cục bộ không tự đại diện cho ổ mạng, container volume hoặc filesystem khác.

## Bài tập thực hành

Thiết kế cây thư mục cho một hệ thống quản lý đơn hàng có nhiều tenant. Mỗi đơn hàng có bản ghi JSON, tệp đính kèm và index tra cứu theo ID. Đưa ra hai phương án: phân vùng theo tenant và phân vùng theo ngày; giải thích ưu/nhược điểm theo kiểu truy vấn, backup và retention.

Tiếp theo, viết lớp Java nhận `Path dataRoot`, tạo các nhánh `records`, `attachments`, `indexes`, `staging`, `archive` và `quarantine`. Dùng UUID cho tenant ID và record ID, kiểm tra tên đầu vào, rồi viết một bản ghi vào staging trước khi publish sang active bằng atomic move khi provider hỗ trợ.

Cuối cùng, tạo nhiều bản ghi mẫu trong nhiều bucket, duyệt cây bằng `Files.walk`, kiểm tra số lượng và kích thước từng nhánh. Mô phỏng tệp staging mồ côi, generation lỗi và backup thiếu manifest; viết quy trình cleanup và phục hồi để không xóa dữ liệu đang được sử dụng.
