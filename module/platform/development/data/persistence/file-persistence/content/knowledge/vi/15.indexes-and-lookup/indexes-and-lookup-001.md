# Phân biệt dữ liệu nguồn và chỉ mục có thể tái tạo

Trong một kho lưu trữ dựa trên tệp, **dữ liệu nguồn** là phần dữ liệu có thẩm quyền quyết định trạng thái nghiệp vụ. **Chỉ mục** là cấu trúc phụ được tạo từ dữ liệu nguồn để tìm kiếm hoặc truy cập nhanh hơn. Nếu chỉ mục bị mất hoặc hỏng, ứng dụng có thể xây dựng lại nó từ dữ liệu nguồn mà không làm thay đổi ý nghĩa nghiệp vụ.

Ví dụ, các tệp hồ sơ khách hàng trong `records/` có thể là dữ liệu nguồn; tệp `indexes/customer-by-email.idx` ánh xạ email sang ID khách hàng là chỉ mục. Nếu index sai, ứng dụng phải có khả năng kiểm tra dữ liệu nguồn, dựng lại ánh xạ và tiếp tục hoạt động. Nếu chỉ còn index mà mất hồ sơ khách hàng, ứng dụng không thể khôi phục đầy đủ dữ liệu chỉ từ index.

Việc phân biệt này ảnh hưởng trực tiếp đến backup, durability, cập nhật đồng thời và phục hồi sau crash. Dữ liệu nguồn cần được bảo vệ theo yêu cầu mất dữ liệu của nghiệp vụ. Chỉ mục có thể được lưu để tăng tốc khởi động hoặc giảm thời gian rebuild, nhưng tính đúng đắn của nó phải được xác minh với phiên bản dữ liệu nguồn mà nó đại diện.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Các ví dụ dùng Java 11 trở lên; parser/codec của định dạng nghiệp vụ là thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định đâu là dữ liệu nguồn có thẩm quyền và đâu là dữ liệu dẫn xuất.
- Giải thích vì sao chỉ mục thường có thể tái tạo nhưng không thay thế dữ liệu nguồn.
- Thiết kế chỉ mục có version, source generation, watermark và checksum.
- Xây dựng lại index từ một snapshot nhất quán của dữ liệu nguồn.
- Công bố index mới an toàn bằng tệp tạm, validation và atomic move.
- Xử lý index cũ, index hỏng, rebuild bị gián đoạn và cập nhật đồng thời.
- Quyết định có cần backup index hay chỉ backup dữ liệu nguồn.
- Kiểm thử quá trình rebuild, lookup, fallback và phục hồi.

## 1. Dữ liệu nguồn là gì?

Dữ liệu nguồn (source of truth, authoritative data) là dữ liệu mà ứng dụng dùng để xác định trạng thái đúng của đối tượng nghiệp vụ. Nó chứa đủ thông tin cần thiết để khôi phục trạng thái đó theo hợp đồng lưu trữ.

Ví dụ với một kho đơn hàng:

```text
data/
  orders/
    records/
      order-1001.json
      order-1002.json
      order-1003.json
  indexes/
    order-by-customer.idx
    order-by-date.idx
```

Trong thiết kế này, các tệp trong `orders/records/` là dữ liệu nguồn. Chúng chứa trạng thái đơn hàng đầy đủ. Các index trong `indexes/` chỉ lưu ánh xạ để tìm đơn hàng theo customer hoặc ngày nhanh hơn.

Nếu `order-by-date.idx` bị xóa, ứng dụng có thể quét hồ sơ đơn hàng, đọc ngày tạo và dựng lại index. Nếu `order-1002.json` bị mất, index có thể vẫn chứa ID và đường dẫn của đơn hàng, nhưng không thể khôi phục nội dung đơn hàng đã mất.

### Tiêu chí nhận diện dữ liệu nguồn

- Chứa thông tin cần thiết để tái tạo trạng thái nghiệp vụ.
- Có quy tắc ghi, commit, version và retention được bảo vệ rõ ràng.
- Không phụ thuộc vào sự tồn tại của một index cụ thể để giữ ý nghĩa dữ liệu.
- Có thể kiểm tra tính toàn vẹn bằng schema, checksum hoặc bất biến nghiệp vụ.
- Được backup theo mục tiêu RPO/RTO của sản phẩm.

Không phải mọi tệp nằm trong thư mục `records/` đều tự động là dữ liệu nguồn. Một bản cache, bản export hoặc bản sao tạm có thể trông giống record nhưng không có thẩm quyền. Vai trò phải được định nghĩa trong kiến trúc và manifest của kho dữ liệu.

## 2. Chỉ mục có thể tái tạo là gì?

Chỉ mục (index) là cấu trúc phụ giúp tìm vị trí hoặc tập bản ghi phù hợp mà không phải quét toàn bộ dữ liệu nguồn. Nó thường chứa một phần thông tin đã được trích xuất hoặc sắp xếp lại từ nguồn.

Ví dụ:

- `customerId -> relativePath`: tìm tệp hồ sơ khách hàng.
- `email -> customerId`: tìm khách hàng theo email.
- `createdDate -> recordOffset`: nhảy đến vùng dữ liệu theo ngày.
- `tag -> list of record IDs`: tìm các bản ghi có tag.
- `normalizedName -> record IDs`: hỗ trợ tìm kiếm không phân biệt hoa thường.

Index có thể được tạo lại nếu dữ liệu nguồn vẫn còn đầy đủ và thuật toán rebuild biết cách diễn giải đúng phiên bản schema. “Có thể tái tạo” không có nghĩa rebuild miễn phí hoặc tức thời. Với hàng triệu tệp, quá trình quét và parse có thể tốn nhiều giờ; index vẫn là dữ liệu dẫn xuất về mặt ngữ nghĩa nhưng có thể đáng được backup để đáp ứng RTO.

### Index không phải bản backup của source

Index thường bỏ qua payload, trường không dùng để tra cứu, lịch sử thay đổi hoặc thông tin cần cho nghiệp vụ. Nó có thể chứa ID và offset nhưng không chứa nội dung record. Nếu chỉ backup index, ứng dụng có thể biết một đối tượng từng tồn tại mà không khôi phục được đối tượng đó.

Ngược lại, nếu dữ liệu nguồn còn nguyên vẹn và index bị mất, ứng dụng có thể rebuild index. Đây là lý do source và index cần chính sách bảo vệ khác nhau.

## 3. Phân loại các loại dữ liệu trong kho

| Thành phần | Vai trò thường gặp | Có thể tái tạo từ đâu? | Cách bảo vệ |
|---|---|---|---|
| Record gốc | Dữ liệu nguồn | Không nên phụ thuộc vào index; có thể phụ thuộc journal/snapshot theo thiết kế | Backup, checksum, durability và retention nghiêm ngặt. |
| Append-only journal | Nguồn hoặc lịch sử có thẩm quyền | Có thể dựng snapshot từ journal nếu giữ đủ sự kiện | Đồng bộ commit, record framing, recovery và backup. |
| Snapshot | Bản trạng thái nguồn tại một generation | Có thể dựng lại từ journal đầy đủ | Công bố nguyên tử, version, checksum và giữ generation trước. |
| Index theo ID | Dữ liệu dẫn xuất | Quét record/snapshot | Có thể rebuild; lưu source generation và index version. |
| Index theo thuộc tính | Dữ liệu dẫn xuất | Parse trường từ record nguồn | Kiểm tra freshness và rebuild khi sai. |
| Cache | Dữ liệu tạm để tăng tốc | Từ source hoặc service khác | Có thể xóa; đặt giới hạn dung lượng và thời gian sống. |
| Manifest | Metadata mô tả generation, schema, checksum hoặc tập tệp | Có thể tạo lại một phần, nhưng thường tham gia giao thức commit | Công bố và backup cùng generation; không coi như cache tùy tiện. |
| Temporary/staging file | Kết quả chưa công bố | Có thể bỏ hoặc tiếp tục theo operation marker | Không cho reader thường dùng; cleanup/recovery có kiểm soát. |

Một số thành phần như journal, snapshot và manifest có thể cùng tham gia mô hình dữ liệu có thẩm quyền. Không nên mặc định mọi file phụ đều có thể xóa. Hãy xác định rõ nguồn chuẩn và quy tắc tái tạo cho từng loại.

## 4. Vì sao tách source và index?

Tách biệt giúp hệ thống có một ranh giới rõ giữa tính đúng đắn và hiệu năng:

- **Tính đúng đắn**: record nguồn quyết định nội dung nghiệp vụ.
- **Hiệu năng**: index giúp định vị record nhanh hơn.
- **Phục hồi**: index lỗi có thể được dựng lại mà không khôi phục lại toàn bộ nghiệp vụ từ backup.
- **Migration**: có thể thay cấu trúc index hoặc thuật toán tra cứu mà không thay đổi định dạng nguồn.
- **Vận hành**: có thể đo freshness, thời gian rebuild và dung lượng index riêng.

Nếu ứng dụng ghi trực tiếp vào cả source và index mà không có giao thức commit, crash có thể để lại một bên mới và bên kia cũ. Tách vai trò không tự giải quyết consistency; nó giúp xác định bên nào có quyền quyết định và bên nào cần được sửa lại khi lệch.

## 5. Ví dụ: hồ sơ là source, email index là dữ liệu dẫn xuất

Giả sử mỗi khách hàng có một tệp JSON:

```text
customers/records/<customer-id>.json
```

Nội dung record có thể là:

```json
{
  "id": "C-1001",
  "email": "an@example.test",
  "displayName": "Nguyen An",
  "status": "ACTIVE",
  "schemaVersion": 2
}
```

Index phụ có thể ánh xạ:

```text
an@example.test -> C-1001
binh@example.test -> C-1002
chi@example.test -> C-1003
```

Khi email của `C-1001` thay đổi, record JSON là nơi lưu trạng thái mới. Index cần được cập nhật hoặc đánh dấu stale. Nếu index bị mất, ứng dụng đọc từng record, trích xuất email và dựng lại ánh xạ.

Nếu index có hai ID cho cùng một email trong khi nghiệp vụ yêu cầu email duy nhất, rebuild phải phát hiện xung đột và báo lỗi dữ liệu. Không được âm thầm chọn record cuối cùng rồi tuyên bố index hợp lệ.

## 6. Điều kiện để một index thực sự có thể tái tạo

Một index chỉ thực sự rebuildable nếu dữ liệu nguồn còn đủ thông tin và thuật toán rebuild có thể tạo lại cùng kết quả theo quy tắc đã định.

Kiểm tra các điều kiện:

1. **Nguồn đầy đủ**: mọi record cần lập chỉ mục vẫn tồn tại hoặc có thể được tái dựng từ journal/snapshot.
2. **Schema có thể đọc**: ứng dụng có parser cho tất cả version nguồn còn được giữ.
3. **Khóa định danh ổn định**: record ID không phụ thuộc vị trí tạm hoặc thứ tự duyệt thư mục.
4. **Quy tắc trích xuất rõ ràng**: chuẩn hóa email, ngày, tên hoặc tag phải xác định và có version.
5. **Xóa được biểu diễn**: tombstone hoặc trạng thái xóa phải còn trong nguồn nếu cần ngăn record cũ quay lại khi rebuild.
6. **Nguồn ngoài được bảo vệ**: nếu record tham chiếu attachment hoặc blob, nội dung đó cũng phải còn hoặc có chính sách phục hồi.
7. **Không mất thông tin do index là nơi duy nhất lưu**: nếu một thuộc tính chỉ có trong index, nó không thể được tái tạo từ source.
8. **Quy trình snapshot nhất quán**: rebuild phải đọc một generation ổn định hoặc phối hợp với writer.

Ví dụ, nếu index lưu `normalizedEmail` nhưng source chỉ lưu email gốc, việc tái tạo được vẫn có thể đúng nếu quy tắc normalize được version hóa. Nếu index lưu một thứ tự xếp hạng thủ công mà source không lưu điểm hoặc lịch sử quyết định, phần dữ liệu đó không thể tái tạo chỉ từ source.

## 7. Chỉ mục phải gắn với phiên bản dữ liệu nguồn

Một index có thể hợp lệ về cấu trúc nhưng vẫn sai vì được tạo từ phiên bản source cũ. Vì vậy, index cần metadata mô tả nguồn mà nó đại diện.

Ví dụ header/manifest index:

```text
indexFormatVersion=3
sourceGeneration=000042
sourceWatermark=91827
sourceManifestHash=sha256:...
recordCount=120000
buildAlgorithmVersion=2
createdAt=2026-12-09T03:15:00Z
```

Ý nghĩa:

- `indexFormatVersion`: phiên bản layout của chính index.
- `sourceGeneration`: generation của dữ liệu nguồn đã dùng để build.
- `sourceWatermark`: sequence/event ID cuối cùng được index xử lý.
- `sourceManifestHash`: digest của manifest nguồn để phát hiện index gắn nhầm snapshot.
- `recordCount`: số record được index xử lý, phục vụ đối chiếu.
- `buildAlgorithmVersion`: phiên bản quy tắc trích xuất/normalize.
- `createdAt`: thông tin chẩn đoán, không phải bằng chứng freshness duy nhất.

Reader nên kiểm tra index format có hỗ trợ và generation/watermark có khớp với source hiện hành không. Không chỉ dựa vào timestamp vì đồng hồ có thể lệch và index có thể được copy từ môi trường khác.

### Generation khác với index format version

Hai khái niệm cần tách biệt:

- `indexFormatVersion` thay đổi khi cấu trúc byte hoặc cách diễn giải index thay đổi.
- `sourceGeneration` thay đổi khi tập dữ liệu nguồn được công bố phiên bản mới.

Một index format version 3 có thể được build lại nhiều lần từ source generation 42, 43 và 44. Ngược lại, source generation 42 có thể được index bằng format version 2 hoặc 3 trong quá trình migration.

## 8. Watermark và độ mới của index

Với dữ liệu append-only hoặc event log, watermark cho biết index đã xử lý đến sự kiện nào. Ví dụ source có sequence từ 1 đến 1000, index watermark là 950 nghĩa là index chưa phản ánh 50 sự kiện cuối.

| Trạng thái | Ý nghĩa | Hành vi lookup |
|---|---|---|
| Watermark khớp source | Index đã xử lý đến điểm commit hiện tại | Có thể dùng index sau khi validation. |
| Watermark thấp hơn source | Index stale nhưng có thể catch up | Rebuild hoặc replay phần sự kiện còn thiếu. |
| Watermark cao hơn source | Index có thể thuộc generation khác hoặc source bị rollback | Không tin index; điều tra generation/restore. |
| Watermark không xác định | Metadata index thiếu hoặc hỏng | Quét source hoặc rebuild index. |

Nếu index được cập nhật bất đồng bộ, ứng dụng cần công bố consistency model: lookup có thể trễ tối đa bao lâu, thao tác nào cần đọc-after-write nhất quán và khi nào phải bỏ qua index để đọc source trực tiếp.

Không dùng một watermark số nguyên nếu nguồn có thể phân nhánh hoặc nhiều partition độc lập mà không xác định cách tổng hợp. Với nhiều partition, có thể cần watermark theo từng partition hoặc một manifest checkpoint.

## 9. Quy trình rebuild index từ source

Không nên xóa index đang hoạt động rồi build trực tiếp vào đúng tên đó. Nếu rebuild thất bại giữa chừng, ứng dụng mất cả index cũ lẫn index mới. Hãy tạo index mới ở staging, xác minh rồi công bố.

Quy trình tổng quát:

1. Chọn source generation/snapshot nhất quán.
2. Quét record nguồn và trích xuất khóa tra cứu.
3. Phát hiện ID trùng, dữ liệu sai schema, tham chiếu thiếu hoặc vi phạm uniqueness.
4. Tạo index mới trong tệp tạm hoặc thư mục generation riêng.
5. Ghi metadata: index format version, source generation, watermark, count và checksum.
6. Flush/force theo durability contract và đóng tài nguyên.
7. Đọc/kiểm tra lại cấu trúc index và đối chiếu số lượng/checksum.
8. Công bố index mới bằng atomic move hoặc cập nhật pointer generation.
9. Chỉ sau khi công bố thành công mới xem index mới là active.
10. Giữ index cũ trong thời gian rollback/reader cũ còn sử dụng rồi mới cleanup.

### Sơ đồ rebuild

```text
Source generation G
       |
       v
Quét và xác thực record
       |
       v
Tạo index tạm G
       |
       v
Kiểm tra count / checksum / version
       |
       v
Force và đóng index
       |
       v
Atomic publish / cập nhật CURRENT
       |
       v
Reader dùng index G
```

Nếu bất kỳ bước nào trước publication thất bại, index active cũ vẫn được giữ. Tệp tạm có thể được dọn sau khi xác nhận không còn tiến trình rebuild đang sở hữu nó.

## 10. Ví dụ Java: dựng ánh xạ từ các record nguồn

Ví dụ sau giả định mỗi khách hàng là một tệp JSON riêng trong `sourceRoot`. `RecordCodec` trích xuất ID từ record; `IndexCodec` ghi một định dạng index đã được version hóa. Hai codec là thành phần do ứng dụng cung cấp, vì Java SE không có JSON parser/format index nghiệp vụ tổng quát.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

interface RecordCodec {
    String readCustomerId(Path recordFile) throws IOException;
}

interface IndexCodec {
    void write(Path target, long sourceGeneration,
               Map<String, Path> entries) throws IOException;
}

Map<String, Path> scanCustomerRecords(Path sourceRoot, RecordCodec codec)
        throws IOException {
    Path root = sourceRoot.toRealPath();
    Map<String, Path> entries = new TreeMap<>();

    try (Stream<Path> paths = Files.walk(root)) {
        var iterator = paths.iterator();
        while (iterator.hasNext()) {
            Path file = iterator.next();
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)
                    || !file.getFileName().toString().endsWith(".json")) {
                continue;
            }

            String id = codec.readCustomerId(file);
            if (id == null || id.isBlank()) {
                throw new IOException("Record has no customer ID: " + file);
            }

            Path relativePath = root.relativize(file);
            Path previous = entries.putIfAbsent(id, relativePath);
            if (previous != null) {
                throw new IOException("Duplicate customer ID: " + id);
            }
        }
    }

    return entries;
}
```

`TreeMap` giúp thứ tự entry ổn định giữa các lần rebuild khi key giống nhau. Đoạn mã bỏ qua symbolic link bằng `NOFOLLOW_LINKS`; nếu mô hình lưu trữ có chủ đích dùng link, cần quy tắc xử lý riêng. Ví dụ giữ toàn bộ entry trong heap nên chỉ phù hợp với tập dữ liệu vừa phải. Với kho lớn, dùng partitioned build, sorted runs hoặc external merge thay vì giữ toàn bộ map trong bộ nhớ.

Quan trọng: `Files.walk` không tạo snapshot bất biến. Trong lúc quét, writer có thể thêm, sửa hoặc xóa record. Caller phải bảo đảm `sourceRoot` đại diện một generation ổn định, giữ read lock phù hợp hoặc dùng giao thức snapshot/watermark. Nếu không, index có thể kết hợp dữ liệu từ nhiều thời điểm.

## 11. Công bố index mới an toàn

Sau khi dựng index tạm và validation, có thể force rồi atomic move sang vị trí active. Ví dụ sau chỉ minh họa publication của một tệp index duy nhất:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishIndex(Path temporary, Path activeIndex) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary, StandardOpenOption.WRITE)) {
        channel.force(true);
    }

    validateIndex(temporary);

    Files.move(temporary, activeIndex,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

`validateIndex` phải kiểm tra index format version, source generation, số entry, checksum, offset/path và các ràng buộc uniqueness. Với `ATOMIC_MOVE`, hành vi khi đích đã tồn tại phụ thuộc provider; không giả định `REPLACE_EXISTING` có cùng semantics trên mọi filesystem. Nếu atomic move không được hỗ trợ mà tính nguyên tử là yêu cầu, giữ index cũ và báo lỗi hoặc dùng thiết kế generation/pointer đã được kiểm thử.

Không cập nhật index và manifest bằng hai move độc lập rồi giả định chúng được công bố như một giao dịch. Có thể nhúng source generation và checksum vào header của index, hoặc ghi cả index vào thư mục generation bất biến rồi công bố một pointer/manifest duy nhất.

## 12. Rebuild nhất quán khi source vẫn đang thay đổi

Đây là phần khó nhất của index có thể tái tạo. Nếu writer vẫn cập nhật source trong lúc rebuild, index mới có thể bỏ sót record mới hoặc chứa đường dẫn đến record đã bị xóa.

Có ba chiến lược phổ biến:

### Chiến lược A: dừng writer trong thời gian rebuild

1. Lấy khóa ghi cấp dataset.
2. Chụp snapshot hoặc quét source trong khi writer bị chặn.
3. Build và publish index.
4. Nhả khóa.

Ưu điểm là dễ hiểu và dễ kiểm chứng. Nhược điểm là thời gian rebuild có thể làm hệ thống không ghi được trong thời gian dài.

### Chiến lược B: rebuild từ generation bất biến

Writer tạo generation mới thay vì sửa trực tiếp generation đang được reader dùng. Rebuilder đọc một generation bất biến, build index gắn với generation đó rồi publish index tương ứng. Reader chọn đúng cặp source/index có cùng generation.

Ưu điểm là reader và writer ít chặn nhau. Nhược điểm là cần quản lý generation, pointer và retention.

### Chiến lược C: snapshot cộng catch-up theo journal

1. Ghi nhận watermark `W` của source.
2. Build index từ snapshot đến `W`.
3. Trong khi build, writer tiếp tục append journal.
4. Sau build, replay các sự kiện từ `W+1` đến watermark mới `N` vào index tạm.
5. Đồng bộ và publish index tại watermark `N`.

Chiến lược này giảm thời gian chặn writer nhưng cần journal đầy đủ, sequence không mơ hồ và replay idempotent. Nếu bỏ sót hoặc phát lại trùng sự kiện, index sẽ sai.

### Không dual-write thiếu giao thức

Ghi source rồi ghi index trong hai thao tác riêng có thể crash ở giữa. Ghi index trước rồi source cũng có thể để lại ánh xạ đến record chưa tồn tại. Nếu không có transaction, journal hoặc outbox/replay protocol, dual-write không đảm bảo hai bên nhất quán.

## 13. Lookup: kiểm tra index rồi xác minh source

Index nên được xem là một gợi ý định vị đã được xác minh theo generation. Khi lookup:

1. Đọc metadata index và kiểm tra format version.
2. Kiểm tra source generation/watermark có khớp với trạng thái hiện hành.
3. Tìm ID trong index.
4. Resolve relative path bên dưới root đã cấu hình.
5. Xác minh record nguồn tồn tại và ID trong nội dung khớp với key.
6. Nếu entry không hợp lệ, đánh dấu index stale/corrupt và chuyển sang fallback hoặc rebuild.

Không tin tuyệt đối đường dẫn hoặc offset từ index. Index có thể cũ, hỏng hoặc bị sửa. Cần kiểm tra nó không thoát khỏi root dữ liệu, không trỏ đến symbolic link ngoài chính sách và record được đọc thực sự có ID mong đợi.

### Fallback khi index không dùng được

Tùy yêu cầu latency, ứng dụng có thể:

- Quét source trực tiếp cho một lookup đơn lẻ.
- Đưa index vào trạng thái stale và schedule rebuild.
- Từ chối lookup nếu tính đúng đắn không thể xác nhận.
- Dùng index backup đã kiểm tra rồi catch-up từ journal.

Không âm thầm trả về “không tìm thấy” khi index bị lỗi. Kết quả không tìm thấy và không thể tra cứu là hai trạng thái khác nhau. API nên phân biệt `NOT_FOUND` với `INDEX_UNAVAILABLE` hoặc lỗi storage.

## 14. Xóa record và tombstone

Xóa dữ liệu cũng là một sự kiện cần được phản ánh trong index. Nếu ứng dụng chỉ xóa tệp nguồn nhưng index vẫn giữ entry, lookup sẽ trỏ đến một record không còn tồn tại.

Với journal hoặc hệ thống có rebuild bất đồng bộ, tombstone biểu diễn việc xóa như một sự kiện có thẩm quyền:

```text
sequence=105, operation=UPSERT, id=C-1001
sequence=118, operation=DELETE, id=C-1001
```

Khi rebuild từ snapshot/journal, tombstone mới nhất ngăn record cũ xuất hiện trở lại. Nếu xóa vật lý ngay và không giữ tombstone hoặc lịch sử tương đương, một snapshot cũ hoặc backup index có thể đưa entry đã xóa trở lại.

Retention tombstone phải dài ít nhất bằng cửa sổ cần rebuild/replication/backup theo chính sách. Sau khi mọi generation cũ và backup có thể phục hồi đã hết hiệu lực, có thể compact tombstone theo giao thức an toàn.

## 15. Index có thể tái tạo nhưng vẫn có thể cần backup

“Có thể rebuild” là thuộc tính về tính đầy đủ của source, không phải kết luận rằng index không cần backup.

Hãy cân nhắc:

- Thời gian rebuild từ đầu có đáp ứng RTO không?
- Rebuild có làm tăng tải I/O đến mức ảnh hưởng reader/writer không?
- Index có cần nhiều giờ hoặc nhiều ngày để xây dựng không?
- Thuật toán rebuild có phụ thuộc phiên bản code hoặc dữ liệu tham chiếu bên ngoài không?
- Có đủ dung lượng staging để giữ index cũ và index mới cùng lúc không?
- Có thể khôi phục index backup rồi catch-up từ journal không?

Nếu index tốn nhiều thời gian để tạo, backup index có thể rút ngắn thời gian phục hồi. Nhưng khi restore, vẫn phải xác minh source generation/watermark. Một index backup từ generation cũ không thể được coi là hiện hành chỉ vì file checksum đúng.

Backup source là yêu cầu bảo vệ dữ liệu nghiệp vụ. Backup index là quyết định tối ưu RTO và tải rebuild.

## 16. Crash và phục hồi trong quá trình rebuild

| Điểm crash | Source | Index active | Tệp index tạm | Hành động recovery |
|---|---|---|---|---|
| Trước khi build | Không đổi | Cũ | Không có | Tiếp tục dùng index cũ nếu generation còn khớp. |
| Trong lúc quét source | Không đổi hoặc có writer theo chiến lược | Cũ | Chưa hoàn chỉnh | Bỏ tệp tạm; không publish. |
| Sau khi ghi tạm, trước force | Không đổi | Cũ | Có thể chưa bền vững | Xác minh hoặc xóa temp; build lại nếu cần. |
| Sau force, trước validation | Không đổi | Cũ | Đã ghi theo yêu cầu | Chạy validation lại hoặc xóa và rebuild. |
| Sau validation, trước move | Không đổi | Cũ | Hợp lệ nhưng chưa active | Có thể tiếp tục publish nếu metadata operation xác nhận source generation vẫn phù hợp. |
| Sau move | Không đổi | Mới | Tên temp không còn | Kiểm tra generation/checksum; reader dùng index mới nếu hợp lệ. |

Startup recovery không nên chọn index có timestamp mới nhất. Hãy chọn index có format version được hỗ trợ, source generation khớp và checksum/validation đạt yêu cầu. Nếu không có index hợp lệ, rebuild từ source hoặc chuyển sang fallback.

## 17. Nhiều index trên cùng một nguồn

Một tập dữ liệu có thể có nhiều index phục vụ các truy vấn khác nhau:

```text
indexes/customers/
  by-id.idx
  by-email.idx
  by-status.idx
  by-normalized-name.idx
```

Các index có thể được rebuild độc lập nếu cùng gắn với source generation. Tuy nhiên, nếu reader cần dùng nhiều index trong cùng một thao tác, nên công bố một manifest chỉ ra chính xác phiên bản của từng index:

```text
sourceGeneration=42
byId=indexes/g42/by-id.idx
byEmail=indexes/g42/by-email.idx
byStatus=indexes/g42/by-status.idx
```

Manifest giúp reader tránh dùng `by-id` generation 42 cùng `by-email` generation 41. Công bố manifest sau khi mọi index thành phần đã được tạo và kiểm tra. Reader đọc manifest một lần rồi giữ generation đó trong suốt thao tác.

Nếu một index có thể rebuild độc lập và không cần nhất quán với các index khác trong một query, có thể quản lý generation riêng. Hãy ghi rõ consistency requirement để không tạo phức tạp không cần thiết.

## 18. Những lỗi thường gặp

### Xem index là dữ liệu nguồn

Index thường bỏ payload và lịch sử. Mất index có thể rebuild; mất source không thể khôi phục đầy đủ chỉ từ index.

### Không lưu source generation trong index

Index cũ có thể trông hợp lệ về cấu trúc nhưng trả kết quả sai. Gắn index với generation/watermark và kiểm tra trước khi dùng.

### Rebuild trực tiếp vào index active

Crash giữa rebuild làm mất index cũ và để lại index dở dang. Build vào temp/generation mới rồi publish sau validation.

### Rebuild trong khi source thay đổi mà không có snapshot

Index có thể kết hợp record từ nhiều thời điểm, bỏ sót update hoặc giữ entry đã xóa. Dùng read lock, immutable generation hoặc snapshot + catch-up.

### Không giữ tombstone

Rebuild từ snapshot cũ có thể làm record đã xóa xuất hiện lại. Lưu sự kiện xóa hoặc trạng thái tương đương trong nguồn có thẩm quyền.

### Tin đường dẫn/offset trong index

Index có thể hỏng hoặc bị sửa. Xác thực path nằm trong root và xác minh ID/version của record sau khi đọc.

### Xóa mọi index backup vì “có thể rebuild”

Rebuild có thể không đáp ứng RTO hoặc gây tải lớn. Quyết định backup dựa trên chi phí phục hồi, nhưng luôn xác minh generation khi restore.

### Cập nhật source và index bằng dual-write không có recovery

Crash có thể để hai bên lệch nhau. Dùng journal, outbox, generation hoặc replay idempotent để khôi phục.

## 19. Chỉ số vận hành cần theo dõi

Để biết index có đáng tin và có thể phục hồi, theo dõi riêng các chỉ số:

- Source generation hiện hành.
- Index format version và build algorithm version.
- Index source generation/watermark.
- Độ trễ index so với source.
- Số record nguồn và số entry index.
- Số ID trùng, record sai schema hoặc tham chiếu thiếu trong rebuild.
- Thời gian rebuild, tốc độ scan và dung lượng staging cần thiết.
- Số lookup phải fallback sang scan source.
- Số lần phát hiện index corrupt/stale.
- Lần restore index/source gần nhất và thời gian hoàn tất.

Không dùng riêng `createdAt` làm freshness metric. So sánh generation/watermark và kiểm tra dữ liệu thực tế.

## 20. Kiểm thử source/index

Các ca kiểm thử nên bao gồm:

1. Xóa index rồi rebuild; kết quả lookup phải giống trước khi xóa.
2. Làm hỏng một phần index; validation phải từ chối và giữ source nguyên vẹn.
3. Index có generation cũ; reader phải phát hiện stale.
4. Source có record mới trong lúc rebuild; kiểm tra chiến lược lock/snapshot/catch-up.
5. Xóa record và rebuild; tombstone phải ngăn record quay lại.
6. Hai record có cùng unique key; rebuild phải báo conflict theo quy tắc nghiệp vụ.
7. Crash trước và sau force/move; index active phải là bản cũ hoặc bản mới hợp lệ.
8. Index trỏ đến path ngoài root hoặc record có ID không khớp; lookup phải từ chối.
9. Restore index backup từ generation cũ; hệ thống phải catch-up hoặc rebuild.
10. Nhiều index cùng source; manifest phải ngăn trộn generation.
11. Rebuild với dataset lớn; đo heap, I/O, throughput và thời gian hoàn tất.
12. Source thiếu attachment/blob được tham chiếu; rebuild phải báo dữ liệu nguồn không đầy đủ.

Kiểm thử dùng thư mục tạm và dữ liệu có thể tái tạo. Không phá hủy index hoặc source production để thử recovery.

## 21. Quy trình thiết kế

1. Liệt kê từng file và phân loại: source, journal, snapshot, index, cache, manifest hay staging.
2. Chỉ định rõ thành phần nào là nguồn có thẩm quyền cho từng thuộc tính nghiệp vụ.
3. Xác nhận dữ liệu nguồn giữ đủ thông tin để rebuild index, bao gồm tombstone và dữ liệu tham chiếu.
4. Định nghĩa index format version, build algorithm version, source generation và watermark.
5. Chọn chiến lược snapshot nhất quán: writer lock, immutable generation hoặc snapshot + catch-up.
6. Build index vào tệp tạm/generation mới; kiểm tra uniqueness, count và checksum.
7. Công bố index bằng atomic move hoặc manifest/pointer duy nhất.
8. Khi lookup, xác minh generation và record đích; fallback rõ ràng nếu index không dùng được.
9. Quyết định backup index theo RTO và chi phí rebuild; backup source theo yêu cầu bảo vệ nghiệp vụ.
10. Kiểm thử stale, corruption, crash, concurrent update, deletion và restore.

## Bài tập thực hành

Thiết kế kho khách hàng trong đó mỗi hồ sơ JSON là dữ liệu nguồn và `by-email.idx` là chỉ mục dẫn xuất. Viết `RecordCodec` để trích xuất ID/email và `IndexCodec` để lưu ánh xạ. Xây dựng index từ thư mục record, phát hiện ID hoặc email trùng, ghi index tạm, force, kiểm tra checksum rồi công bố bằng atomic move.

Tiếp theo, thêm `sourceGeneration`, `indexFormatVersion` và watermark vào header. Cố ý cập nhật source trong lúc rebuild để tái hiện index stale; triển khai một trong ba chiến lược: khóa writer, generation bất biến hoặc snapshot cộng catch-up từ journal. Xác minh reader không dùng index gắn với generation khác.

Cuối cùng, xóa index, làm hỏng index, restore index backup cũ và xóa một record có tombstone. Chạy recovery và so sánh kết quả lookup với việc quét trực tiếp dữ liệu nguồn. Viết chính sách backup riêng cho source và index, giải thích thời gian rebuild có đáp ứng RTO hay không.
