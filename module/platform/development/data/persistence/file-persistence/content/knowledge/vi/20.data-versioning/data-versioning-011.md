# Kiểm chứng dữ liệu trước và sau chuyển đổi

Chuyển đổi dữ liệu thường thay đổi cách lưu trữ: schema được nâng phiên bản, tên hoặc kiểu field thay đổi, record được tách/gộp, charset được chuẩn hóa, dữ liệu được nén hoặc chuyển sang cách tổ chức thư mục mới. Sau chuyển đổi, các file đích có thể mở được và checksum từng file đều đúng nhưng một số record vẫn bị mất, lặp, đổi giá trị hoặc không còn giữ đúng ý nghĩa nghiệp vụ.

Vì vậy, cần kiểm chứng ở cả hai phía của quá trình. Trước khi chuyển đổi, hệ thống phải xác nhận nguồn dữ liệu là snapshot hợp lệ và ghi lại số liệu nền. Sau chuyển đổi, hệ thống phải xác nhận dữ liệu đích có thể đọc, có cấu trúc đúng, giữ được các bất biến cần thiết và chỉ khác ở những điểm đã được quy định trong hợp đồng chuyển đổi.

**Kiểm chứng trước và sau chuyển đổi** không phải lúc nào cũng là so sánh byte trực tiếp. Nếu định dạng thay đổi, hai file hợp lệ có thể có digest khác nhau dù chúng biểu diễn cùng một dữ liệu logic. Cần phân biệt tính toàn vẹn byte, tương đương logic và thay đổi nghiệp vụ được cho phép.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Khi chuyển đổi kho file, cần xác định snapshot nguồn, phiên bản converter, quy tắc ánh xạ, summary kỳ vọng, cách xác minh dữ liệu đích, điểm công bố và phương án phục hồi. Mục tiêu là chứng minh dữ liệu sau chuyển đổi đáp ứng hợp đồng đã định nghĩa trước khi ứng dụng bắt đầu sử dụng generation mới.

## 1. Vì sao phải kiểm chứng cả trước và sau chuyển đổi?

Giả sử một ứng dụng đang lưu đơn hàng theo schema v1. Phiên bản mới chuyển sang schema v2:

- Trường customerName được thay bằng customerId.
- Giá trị tiền được chuẩn hóa thành decimal có scale cố định.
- Thời gian được lưu dưới dạng UTC instant.
- Các đơn hàng được chia thành nhiều file theo tháng.
- Manifest mới lưu count và SHA-256 cho từng partition.

Nếu chỉ kiểm tra sau chuyển đổi, ta có thể thấy tất cả file đích parse được nhưng không biết nguồn ban đầu đã thiếu record hay converter đã bỏ sót một phần dữ liệu. Nếu chỉ kiểm tra nguồn, ta không biết đích có được ghi đầy đủ hay không.

Cần có ít nhất ba mốc:

1. **Baseline nguồn:** snapshot nguồn đã được xác minh trước khi chạy converter.
2. **Kết quả chuyển đổi:** summary mà converter dự kiến tạo ra từ snapshot nguồn theo quy tắc ánh xạ.
3. **Kết quả đọc lại đích:** summary tính từ các file đích đã đóng, đồng bộ và mở lại bằng reader của schema đích.

So sánh mốc 2 với mốc 3 giúp phát hiện lỗi ghi, thiếu file, sai thứ tự hoặc hỏng dữ liệu sau khi converter tạo output. So sánh baseline với kết quả chuyển đổi giúp xác minh các bất biến và thay đổi được cho phép.

~~~text
Source snapshot đã commit
        |
        v
Kiểm tra nguồn + lưu baseline
        |
        v
Converter version V
        |
        v
Target staging generation
        |
        v
Đóng file, force và đọc lại
        |
        v
Tính summary thực tế của target
        |
        v
Đối chiếu count + digest + invariants
        |
        +---- PASS ----> Commit / publish target generation
        |
        +---- FAIL ----> Giữ nguồn, quarantine staging, điều tra
~~~

Không công bố target chỉ vì converter kết thúc mà không ném exception. Hoàn tất vòng lặp ghi không đồng nghĩa dữ liệu đã được xác minh.

## 2. Ba mức so sánh dữ liệu

Trước khi chọn phép kiểm tra, cần xác định loại chuyển đổi.

| Mức so sánh | So sánh gì? | Trường hợp phù hợp |
|---|---|---|
| Byte equality | Từng byte của file nguồn và đích | Copy nguyên trạng, đổi tên hoặc di chuyển file không đổi nội dung |
| Logical equivalence | Các record sau khi giải mã và chuẩn hóa | Đổi schema, charset, framing, compression hoặc cách chia file |
| Business equivalence | Các kết quả nghiệp vụ và bất biến đã định nghĩa | Gộp record, đổi mô hình dữ liệu, chuẩn hóa hoặc loại bỏ field có chủ đích |

### 2.1. Byte equality

Nếu chuyển đổi chỉ là sao chép nguyên trạng, digest SHA-256 của file nguồn và file đích phải giống nhau; kích thước cũng phải giống nhau.

Nếu file được nén lại, đổi line ending hoặc chuyển từ UTF-8 sang một encoding khác, digest byte sẽ khác dù nội dung sau giải mã có thể giống. Không dùng byte equality cho trường hợp này.

### 2.2. Logical equivalence

Nếu schema v1 và v2 khác nhau, hãy giải mã cả hai thành mô hình logic có thể so sánh. Ví dụ:

- v1 lưu ngày giờ dạng chuỗi có offset.
- v2 lưu Instant theo UTC.
- v1 lưu tiền dạng chuỗi.
- v2 lưu BigDecimal với scale đã quy định.

Có thể so sánh Instant sau khi parse và số tiền sau khi áp dụng quy tắc scale. Digest logic phải được tính trên canonical representation đã định nghĩa, không phải byte gốc của hai file.

### 2.3. Business equivalence

Một chuyển đổi có thể thay đổi số lượng record một cách hợp lệ. Ví dụ nhiều dòng chi tiết được gộp thành một summary record, hoặc event cũ được chuyển thành trạng thái hiện hành.

Trong trường hợp đó, count nguồn và count đích không nhất thiết bằng nhau. Hợp đồng chuyển đổi phải định nghĩa quan hệ mong đợi, chẳng hạn tổng số tiền, số đơn hàng duy nhất, số khách hàng tham chiếu hợp lệ hoặc số event đã được xử lý.

Không gọi chuyển đổi là thành công chỉ vì count khớp. Một tập dữ liệu có thể có cùng số lượng nhưng chứa sai ID hoặc sai giá trị.

## 3. Xác định hợp đồng chuyển đổi trước khi chạy

Mỗi lần migration nên có một contract có version. Contract là căn cứ để converter, validator và recovery cùng hiểu một lần chuyển đổi.

Thông tin cần có:

| Trường | Ý nghĩa |
|---|---|
| migrationId | ID duy nhất của lần chuyển đổi |
| sourceGeneration | Snapshot nguồn được chọn |
| sourceSchemaVersion | Phiên bản schema nguồn |
| targetSchemaVersion | Phiên bản schema đích |
| converterVersion | Phiên bản code chuyển đổi |
| mappingVersion | Phiên bản quy tắc ánh xạ |
| canonicalVersion | Quy tắc chuẩn hóa dùng để tính digest |
| sourceManifestDigest | Fingerprint của manifest nguồn |
| targetGeneration | Generation đích dự kiến |
| expectedChanges | Những thay đổi nghiệp vụ được cho phép |
| validationRules | Count, digest, uniqueness và invariants cần đạt |
| state | PLANNED, RUNNING, VALIDATED, COMMITTED hoặc FAILED |

Ví dụ contract:

~~~text
migrationId: MIG-2026-0084
sourceGeneration: 41
sourceSchemaVersion: 1
targetSchemaVersion: 2
converterVersion: 3.2.1
mappingVersion: orders-v1-to-v2-r4
canonicalVersion: order-canonical-v2
targetGeneration: 42
expectedChanges:
  - customerName được thay bằng customerId qua bảng ánh xạ
  - createdAt được chuẩn hóa thành UTC Instant
  - amount được lưu dưới dạng decimal scale 2
validationRules:
  - source order ID phải được giữ
  - không có duplicate order ID
  - mọi customerId phải tham chiếu tới customer hợp lệ
  - tổng amount theo currency phải được bảo toàn
~~~

Contract nên được lưu cùng metadata của migration và được bảo vệ bằng checksum hoặc digest. Không lấy converter version từ tên file hoặc suy đoán từ thư mục.

## 4. Chọn snapshot nguồn ổn định

Nếu writer vẫn tiếp tục thay đổi dữ liệu trong lúc converter đọc, baseline và output có thể thuộc những thời điểm khác nhau.

Ví dụ:

1. Converter đếm nguồn tại thời điểm T1.
2. Ứng dụng append thêm đơn hàng.
3. Converter tiếp tục đọc phần còn lại tại T2.
4. Target chứa một phần dữ liệu trước và sau T1.

Kết quả có thể tạo mismatch giả hoặc bỏ sót giao dịch mới.

Các cách chốt nguồn:

- Tạm dừng writer trong khoảng chốt snapshot.
- Dùng khóa đọc/ghi theo giao thức.
- Dùng manifest trỏ tới artifact bất biến của generation.
- Chốt high-water mark là sequence cuối đã commit.
- Dùng filesystem snapshot nếu nền tảng hỗ trợ và đã kiểm thử.

Với nhiều tiến trình, khóa trong JVM không đủ. Cần FileLock hoặc cơ chế phối hợp liên tiến trình mà mọi writer và migrator đều tuân thủ.

Tốt nhất là converter đọc một generation bất biến. Writer có thể tiếp tục tạo generation mới trong khi converter xử lý snapshot cũ, miễn là manifest và retention bảo vệ các file nguồn cho tới khi migration hoàn tất.

## 5. Kiểm chứng nguồn trước khi chuyển đổi

Trước khi chạy converter, hãy xác minh:

- Manifest nguồn đã commit và đúng generation.
- Mọi file được manifest tham chiếu đều tồn tại.
- File có đúng loại, kích thước và schema version.
- Reader nguồn parse hết các record.
- Frame checksum hoặc artifact digest khớp.
- Sequence không bị trùng hoặc thiếu theo quy tắc.
- ID duy nhất không bị duplicate.
- Các quan hệ giữa file và record thỏa bất biến.
- Journal không có trạng thái giao dịch chưa được giải quyết ảnh hưởng tới snapshot.

Không chạy migration trên nguồn đang ở trạng thái UNKNOWN hoặc CORRUPT. Trước hết cần recovery hoặc restore nguồn từ bản sao đã xác minh.

### 5.1. Ghi baseline nguồn

Baseline nên chứa count theo loại record và partition, sequence range, digest file, digest logic và các chỉ số nghiệp vụ cần bảo toàn.

~~~text
sourceGeneration: 41
schemaVersion: 1
orders:
  physicalFrameCount: 12520
  committedRecordCount: 12500
  uniqueOrderCount: 12500
  firstSequence: 90001
  lastSequence: 102500
  logicalDigestAlgorithm: SHA-256
  logicalDigest: 4a...
customers:
  committedRecordCount: 3200
  uniqueCustomerCount: 3200
  logicalDigest: 91...
totals:
  amountByCurrency:
    VND: 920000000
    USD: 125000.50
~~~

Baseline phải được lưu ngoài staging output hoặc trong manifest nguồn đã commit. Nếu chỉ lưu baseline trong thư mục target chưa commit, crash có thể làm mất cả output và bằng chứng để kiểm tra.

## 6. Xây dựng quy tắc ánh xạ rõ ràng

Converter cần quy định từng field nguồn được chuyển như thế nào:

| Field nguồn v1 | Field đích v2 | Quy tắc |
|---|---|---|
| orderId | orderId | Giữ nguyên, không được null |
| customerName | customerId | Tra bảng ánh xạ đã xác minh |
| amountText | amount | Parse decimal, scale 2 theo policy |
| createdAtText | createdAt | Parse offset rồi chuyển thành Instant |
| statusText | statusCode | Ánh xạ enum có bảng quy định |
| note | note | Giữ nguyên hoặc chuẩn hóa Unicode theo policy |

Với mỗi field, cần xác định:

- Có được phép bỏ field hay không.
- Có giá trị mặc định không.
- Null và empty có khác nhau không.
- Có chuyển kiểu hoặc làm tròn không.
- Có thể từ chối record không hợp lệ hay phải cách ly.
- Giá trị không nhận diện được xử lý như thế nào.
- Quy tắc ánh xạ có phụ thuộc thời gian, locale hoặc cấu hình môi trường không.

Không dùng giá trị mặc định ngầm của Java hoặc thư viện serialize làm hợp đồng. Một field bị thiếu có thể được hiểu khác với field có giá trị 0, chuỗi rỗng hoặc null.

## 7. Các lỗi chuyển đổi thường bị bỏ sót

### 7.1. Số thập phân và độ chính xác

Không chuyển tiền hoặc đại lượng cần độ chính xác qua double nếu schema yêu cầu decimal chính xác.

Ví dụ nguồn lưu chuỗi "12.345" và đích chỉ chấp nhận scale 2. Contract phải nói rõ:

- Từ chối vì không biểu diễn chính xác.
- Làm tròn HALF_EVEN.
- Làm tròn HALF_UP.
- Lưu scale lớn hơn.
- Lưu phần dư ở field riêng.

Không tự chọn cách làm tròn trong converter mà không có quy tắc nghiệp vụ.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal convertAmount(String sourceText) {
    BigDecimal source = new BigDecimal(sourceText);
    return source.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

UNNECESSARY khiến chuyển đổi thất bại nếu phải làm tròn. Nếu nghiệp vụ cho phép làm tròn, thay bằng policy đã được phê duyệt và kiểm tra tổng chênh lệch theo currency.

### 7.2. Ngày giờ và timezone

Một chuỗi ngày giờ có thể chứa timezone hoặc chỉ là local date-time. Không được tự gắn UTC cho dữ liệu vốn biểu diễn giờ địa phương nếu không có quy tắc.

Nếu nguồn có offset, parse thành OffsetDateTime hoặc Instant rồi lưu UTC. Khi so sánh, dùng cùng một instant; không so sánh chuỗi hiển thị vì cách biểu diễn timezone có thể khác.

### 7.3. Charset và Unicode

UTF-8 và UTF-16 có byte khác nhau. Unicode cũng có thể có nhiều chuỗi code point tương đương về mặt hiển thị, ví dụ ký tự dựng sẵn và ký tự tổ hợp.

Nếu cần chuẩn hóa NFC/NFD, ghi rõ trong mapping version. Chỉ chuẩn hóa khi hợp đồng cho phép; không tự ý thay đổi chuỗi định danh hoặc nội dung mà nghiệp vụ yêu cầu giữ nguyên.

### 7.4. Enum và giá trị chưa biết

Schema mới có thể không nhận một status cũ. Không map mọi giá trị lạ về UNKNOWN nếu điều đó làm mất ý nghĩa hoặc ảnh hưởng nghiệp vụ. Có thể cách ly record, giữ raw value trong field tương thích hoặc từ chối migration theo chính sách.

### 7.5. Quan hệ và tham chiếu

Khi đổi customerName thành customerId, cần xác minh bảng ánh xạ có duy nhất và đầy đủ. Nếu nhiều khách hàng có cùng tên, tra theo tên có thể gắn sai đơn hàng dù count và digest output đều được tính đúng.

Kiểm tra foreign key, uniqueness và quan hệ nhiều file sau khi target được đọc lại.

## 8. Không so digest byte khi schema đã thay đổi

Giả sử nguồn ghi JSON UTF-8, đích ghi binary frame. SHA-256 của hai file khác nhau là điều bình thường.

Có ba loại digest nên phân biệt:

- **Raw file digest:** hash byte nguyên trạng của từng file.
- **Canonical source digest:** hash record nguồn sau khi parse và canonicalize theo schema nguồn.
- **Canonical target digest:** hash record đích sau khi parse và canonicalize theo schema đích.

Canonical source và target digest chỉ có thể so trực tiếp nếu chúng dùng cùng canonical model. Nếu schema thay đổi, cần một phép chiếu hoặc mapping để chuyển dữ liệu nguồn sang cùng mô hình logic dùng để xác minh target.

Ví dụ, source order có customerName còn target order có customerId. Digest của hai object không thể bằng nhau nếu field khác nhau. Thay vào đó, validator phải kiểm tra customerId được ánh xạ đúng từ customerName theo bảng mapping đã xác minh, đồng thời so sánh các field cần giữ nguyên như orderId, currency, amount và createdAt.

## 9. Tính summary kỳ vọng và summary thực tế

Một cách hữu ích là tạo summary kỳ vọng từ snapshot nguồn theo mapping contract, rồi tính summary thực tế bằng cách đọc lại target sau khi ghi xong.

**Expected target summary** được tính từ source records đã xác minh và quy tắc chuyển đổi. **Observed target summary** được tính từ file đích bằng reader độc lập với writer.

Hai summary cần cùng:

- Target schema version.
- Mapping/canonical version.
- Generation và partition.
- Quy tắc chọn record.
- Thứ tự canonical.
- Các field được đưa vào digest.

Nếu converter vừa ghi file vừa cập nhật digest trong cùng vòng lặp, summary đó chỉ xác nhận dữ liệu đã đi qua code converter. Nó không phát hiện được lỗi ở bước flush, close, force, rename hoặc ghi file sau đó. Vì vậy, cần mở lại file đích và tính summary từ byte đã lưu.

Để phát hiện lỗi logic trong chính converter, nên có validator độc lập hoặc reference mapping cho các bất biến quan trọng. Dùng cùng một hàm chuyển đổi để vừa tạo expected vừa tạo target có thể lặp lại cùng một bug ở cả hai phía.

## 10. Kiểm tra count theo quy tắc chuyển đổi

Count nguồn và đích có thể:

- Bằng nhau nếu mỗi source record tạo đúng một target record.
- Tăng nếu một source record được tách thành nhiều record.
- Giảm nếu nhiều source record được gộp.
- Thay đổi do loại bỏ record trùng theo policy.
- Thay đổi do chỉ chuyển các record thuộc một trạng thái nhất định.

Contract cần mô tả công thức hoặc quan hệ mong đợi.

Ví dụ:

~~~text
sourceCommittedOrders = 12500
rejectedOrders = 3
splitExtraRecords = 12
mergedSourceRecordsRemoved = 5

expectedTargetOrders
  = sourceCommittedOrders
  - rejectedOrders
  + splitExtraRecords
  - mergedSourceRecordsRemoved
  = 12504
~~~

Công thức chỉ là ví dụ. splitExtraRecords là số record đích tăng thêm so với ánh xạ một-một; mergedSourceRecordsRemoved là số record nguồn không còn tạo thành record đích riêng sau khi gộp. Nếu một nhóm gộp gồm nhiều record, phải tính số record thực sự giảm khỏi output, không phải số nhóm. Dùng thuật ngữ count chính xác để không tính trừ hai lần.

Ngoài tổng count, cần đối chiếu theo partition và record type. Một partition thiếu 10 record và partition khác thừa 10 record có thể làm tổng count toàn kho vẫn khớp.

## 11. Kiểm tra record bị thiếu, thừa và trùng

Nếu mỗi record có stable ID, có thể đối chiếu tập ID nguồn sau mapping với tập ID đích:

- Missing IDs: có trong tập kỳ vọng nhưng không có ở target.
- Unexpected IDs: có ở target nhưng không được mapping tạo ra.
- Duplicate IDs: một ID xuất hiện nhiều lần ngoài quy tắc.
- Rejected IDs: record bị từ chối có lý do và được ghi nhận.
- Mapped IDs: record được ánh xạ sang ID mới theo bảng mapping.

Không chỉ so số lượng. Hai tập có cùng count nhưng một ID bị mất và một ID khác bị lặp vẫn có thể sai.

Với dữ liệu lớn, so sánh theo partition, external sort hoặc index tạm. Không cần nạp toàn bộ ID vào heap nếu kho có hàng triệu record.

## 12. Kiểm tra tổng và bất biến nghiệp vụ

Một số thuộc tính có thể so sánh giữa hai schema dù cấu trúc record khác nhau:

- Tổng amount theo currency.
- Số đơn hàng theo status.
- Số khách hàng duy nhất.
- Tổng quantity theo product.
- Khoảng thời gian min/max.
- Số record có field bắt buộc.
- Số tham chiếu hợp lệ và số tham chiếu mồ côi.
- Số record được reject và lý do reject.

Với số tiền, tính tổng theo từng currency. Không cộng VND và USD thành một con số. Nếu conversion làm tròn từng record, so sánh cả tổng nguồn, tổng đích và tổng sai lệch theo policy.

Một số invariant có thể thay đổi có chủ đích. Ví dụ trường fullName bị tách thành firstName/lastName; không thể so sánh chuỗi trực tiếp nếu mapping có quy tắc chuẩn hóa. Hãy kiểm tra các thành phần và điều kiện khôi phục được giá trị gốc nếu contract yêu cầu lossless.

## 13. Digest canonical cho target

Digest logic nên bao gồm những field định danh và nghiệp vụ cần bảo vệ:

- Domain tag hoặc record type.
- Canonical format version.
- Stable ID.
- Version/sequence nếu có.
- Field nghiệp vụ theo thứ tự cố định.
- Length prefix cho chuỗi và byte array.
- Null marker tách biệt với empty.
- Count hoặc record boundary ở cấp summary.

Thứ tự record phải ổn định. Không dùng thứ tự liệt kê file từ filesystem. Có thể dùng sequence trong log hoặc sort theo stable ID đã định nghĩa.

Không đưa metadata thay đổi theo môi trường như đường dẫn tuyệt đối, thời điểm chạy converter hoặc hostname vào digest logic. Những thông tin đó có thể được ghi trong migration report riêng.

## 14. Ví dụ tính SHA-256 cho một file đích

Đoạn mã dưới đây tính digest raw file theo stream, không nạp toàn bộ file vào heap:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 không khả dụng", ex);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return digest.digest();
}

static boolean matchesFile(
        Path file, long expectedSize, byte[] expectedDigest)
        throws IOException {
    if (Files.size(file) != expectedSize) {
        return false;
    }

    return MessageDigest.isEqual(expectedDigest, sha256(file));
}
~~~

Đoạn này xác minh byte của một file. Nó không xác minh schema, count logic hoặc quan hệ nhiều file. Những kiểm tra đó cần reader đích và validator riêng.

Nếu file có thể bị thay đổi trong lúc hash, hãy dùng snapshot bất biến hoặc khóa writer. Kiểm tra size trước khi đọc không tự tạo snapshot.

## 15. Đọc lại target bằng reader của schema đích

Sau khi converter đóng file, validator cần mở target bằng reader mà ứng dụng mới sẽ sử dụng. Điều này phát hiện lỗi mà converter không nhìn thấy:

- Header hoặc version không đúng.
- File bị cắt.
- Record cuối thiếu byte.
- Checksum frame không khớp.
- Encoding không đọc lại được.
- Manifest trỏ sai đường dẫn.
- Index không khớp data file.
- Reader mới diễn giải field khác với converter.

Không chỉ gọi Files.exists hoặc Files.size. Phải parse hết dữ liệu và xác minh tới EOF hợp lệ. Với append log, phân biệt EOF đúng ranh giới frame với tail chưa hoàn chỉnh.

## 16. Tổ chức staging và publish generation mới

Không ghi đè trực tiếp dữ liệu đang được ứng dụng sử dụng. Ghi target vào staging riêng:

~~~text
store/
  generations/
    g41/
      manifest
      orders.dat
      customers.dat
    staging/
      MIG-2026-0084/
        orders.dat
        customers.dat
        manifest.tmp
  CURRENT
  migration-journal.log
~~~

Quy trình gợi ý:

1. Chốt source generation.
2. Tạo staging directory với migration ID duy nhất.
3. Ghi target artifacts vào staging.
4. Force từng file theo yêu cầu.
5. Đóng và đọc lại target.
6. Tính observed summary và so với expected summary.
7. Ghi manifest target hoàn chỉnh, force và xác minh.
8. Công bố generation đích bằng commit record hoặc manifest commit theo giao thức.
9. Cập nhật CURRENT bằng atomic replace nếu provider hỗ trợ.
10. Chỉ trả thành công sau khi đạt mức durability đã cam kết.
11. Giữ source generation cũ theo retention và rollback policy.

Atomic move của CURRENT chỉ thay một file pointer. Nó không tự biến nhiều file target thành giao dịch nguyên tử. Tất cả artifact phải được ghi và xác minh trước khi pointer công bố generation mới. Nếu cam kết phải chịu mất điện ngay sau khi tạo hoặc rename, cần xác định cách đồng bộ metadata thư mục phù hợp với filesystem và hệ điều hành đích; Java NIO không cung cấp một cách portable hoạt động giống nhau trên mọi provider.

Nếu filesystem không hỗ trợ ATOMIC_MOVE, phải dùng giao thức fallback có commit marker và recovery rõ ràng; không giả định move luôn nguyên tử trên mọi provider.

## 17. Journal và trạng thái migration

Migration nhiều file nên có trạng thái rõ ràng:

| Trạng thái | Ý nghĩa | Xử lý khi restart |
|---|---|---|
| PLANNED | Contract đã được lưu | Có thể bắt đầu |
| RUNNING | Converter đang tạo staging | Kiểm tra checkpoint và staging |
| PREPARED | Target artifacts và manifest đã ghi, force, xác minh | Chưa công bố |
| VALIDATED | Các kiểm tra trước/sau đều đạt | Có thể commit theo policy |
| COMMITTED | Điểm commit đã bền vững | Roll-forward publish nếu CURRENT chưa cập nhật |
| FAILED | Migration bị lỗi trước commit | Giữ nguồn, quarantine hoặc dọn staging an toàn |

Ghi journal theo framing có version, length, sequence và checksum. Chỉ coi record trạng thái là hợp lệ nếu frame hoàn chỉnh và checksum đúng.

Nếu crash sau COMMITTED nhưng trước khi cập nhật CURRENT, recovery cần hoàn tất công bố generation đã commit. Không tự rollback về source chỉ vì pointer chưa đổi.

Nếu crash khi mới PREPARED hoặc VALIDATED mà chưa có COMMIT, migration chưa được công bố. Có thể tiếp tục kiểm tra hoặc abort theo chính sách, nhưng không để reader tự nhìn thấy staging.

## 18. Idempotency và chạy lại migration

Migration có thể bị gián đoạn rồi chạy lại. Cần xác định hành vi của cùng migration ID:

- Nếu source generation, converter version và mapping version không đổi, có thể resume từ checkpoint đã xác minh.
- Nếu contract thay đổi, tạo migration ID mới.
- Không append duplicate target record khi resume.
- Mỗi artifact staging phải gắn với generation và partition rõ ràng.
- Checkpoint phải lưu sequence cuối đã xử lý và checksum của phần output tương ứng.
- Khi resume, xác minh checkpoint và output trước khi tiếp tục.
- Không dùng timestamp file làm checkpoint duy nhất.

Nếu converter không thể resume an toàn, có thể xóa hoặc quarantine staging chưa commit rồi chạy lại từ đầu, nhưng phải giữ source generation nguyên vẹn.

## 19. Rollback và bảo toàn dữ liệu nguồn

Trước khi commit target, source generation phải còn nguyên. Không xóa source sau khi converter chạy xong hoặc chỉ vì target count khớp.

Rollback có hai ý nghĩa cần tách:

- **Abort staging:** migration chưa commit; bỏ hoặc quarantine output tạm.
- **Revert application pointer:** target đã commit nhưng cần quay lại generation cũ theo một thao tác có kiểm soát.

Nếu chuyển đổi mất thông tin, không thể khôi phục source bằng cách chạy converter ngược. Khi đó cần giữ source backup hoặc snapshot bất biến theo retention đã định.

Sau COMMITTED, không xóa target rồi tuyên bố migration chưa từng xảy ra. Hãy ghi một giao dịch revert mới trỏ CURRENT về generation cũ nếu policy cho phép, và lưu audit trail.

## 20. Báo cáo kiểm chứng trước và sau chuyển đổi

Một migration report cần đủ thông tin để người vận hành xác định kết quả:

~~~text
migrationId: MIG-2026-0084
sourceGeneration: 41
targetGeneration: 42
sourceSchemaVersion: 1
targetSchemaVersion: 2
converterVersion: 3.2.1
mappingVersion: orders-v1-to-v2-r4
sourceCommittedOrders: 12500
expectedTargetOrders: 12504
observedTargetOrders: 12504
missingIds: 0
unexpectedIds: 0
duplicateIds: 0
rejectedRecords: 3
amountTotalsByCurrency: MATCH
referenceIntegrity: PASS
targetFileReadback: PASS
targetDigest: MATCH
decision: VALIDATED
~~~

Báo cáo cần phân biệt:

- PASS: kiểm tra đã chạy và đạt.
- FAIL: kiểm tra đã chạy và phát hiện sai lệch.
- UNKNOWN: không đủ bằng chứng do I/O, quyền truy cập hoặc lỗi parser.
- NOT_APPLICABLE: kiểm tra không áp dụng theo contract.
- WAIVED: ngoại lệ đã được phê duyệt và có lý do.

Không coi UNKNOWN là PASS. Không bỏ qua record bị reject; phải có ID, lý do và tổng hợp số lượng theo từng nguyên nhân. Không ghi payload nhạy cảm vào report.

## 21. Ví dụ đối chiếu summary nguồn và đích

Một summary so sánh nên giữ cả version và phạm vi:

~~~java
import java.security.MessageDigest;

final class MigrationSummary {
    private final long generation;
    private final String schemaVersion;
    private final String mappingVersion;
    private final long recordCount;
    private final long rejectedCount;
    private final byte[] logicalDigest;

    MigrationSummary(
            long generation,
            String schemaVersion,
            String mappingVersion,
            long recordCount,
            long rejectedCount,
            byte[] logicalDigest) {
        this.generation = generation;
        this.schemaVersion = schemaVersion;
        this.mappingVersion = mappingVersion;
        this.recordCount = recordCount;
        this.rejectedCount = rejectedCount;
        this.logicalDigest = logicalDigest.clone();
    }

    byte[] logicalDigest() {
        return logicalDigest.clone();
    }

    long generation() { return generation; }
    String schemaVersion() { return schemaVersion; }
    String mappingVersion() { return mappingVersion; }
    long recordCount() { return recordCount; }
    long rejectedCount() { return rejectedCount; }
}

final class MigrationSummaryVerifier {
    static void verifyTargetSummary(
            MigrationSummary expected,
            MigrationSummary observed) {

        if (expected.generation() != observed.generation()) {
            throw new IllegalStateException("Sai target generation");
        }
        if (!expected.schemaVersion().equals(observed.schemaVersion())) {
            throw new IllegalStateException("Sai target schema version");
        }
        if (!expected.mappingVersion().equals(observed.mappingVersion())) {
            throw new IllegalStateException("Sai mapping version");
        }
        if (expected.recordCount() != observed.recordCount()) {
            throw new IllegalStateException("Record count không khớp");
        }
        if (expected.rejectedCount() != observed.rejectedCount()) {
            throw new IllegalStateException("Rejected count không khớp");
        }
        if (!MessageDigest.isEqual(
                expected.logicalDigest(), observed.logicalDigest())) {
            throw new IllegalStateException("Logical digest không khớp");
        }
    }
}
~~~

Đây là lớp kiểm tra summary đích. Nó giả định expected và observed đều được tính trên cùng canonical target model. Nếu source và target có schema khác nhau, không so raw digest của chúng trực tiếp.

Trong mã thực tế, nên trả về một report chứa tất cả mismatch thay vì dừng ở lỗi đầu tiên. Cũng cần sao chép digest khi trả về từ getter để caller không thể sửa mảng sau khi tạo summary.

## 22. Kiểm tra chuyển đổi có mất thông tin không

Không phải migration nào cũng lossless. Nếu contract yêu cầu bảo toàn, hãy kiểm tra khả năng khôi phục hoặc so sánh projection:

- Mọi source ID có target ID tương ứng.
- Mọi field được yêu cầu giữ nguyên đều bằng nhau sau chuẩn hóa.
- Mọi field bị tách có thể ghép lại theo quy tắc.
- Mọi field bị gộp có mapping xác định.
- Mọi field bị loại có lý do và danh sách được phê duyệt.
- Không có overflow, truncation hoặc rounding ngoài policy.
- Không có collision khi chuẩn hóa key hoặc Unicode.
- Không có giá trị enum không được ánh xạ.

Có thể dùng round-trip validator: chuyển source sang target, rồi chuyển target về mô hình so sánh nguồn và kiểm tra các field được cam kết lossless. Round-trip không chứng minh mọi nghiệp vụ đúng, nhưng có thể phát hiện mất thông tin ở các field được chọn.

Nếu chuyển đổi có chủ đích làm mất dữ liệu, cần lưu danh sách field và record bị ảnh hưởng trong report. Không gọi migration là lossless.

## 23. Kiểm thử chuyển đổi

Kiểm thử phải bao phủ dữ liệu bình thường, dữ liệu biên và các cửa sổ crash.

| Kịch bản | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Snapshot nguồn hợp lệ | Parse và đối chiếu baseline | Source preflight PASS |
| File nguồn hỏng | Thay byte hoặc cắt frame trong bản test | Migration dừng trước khi publish |
| Tập rỗng | Chuyển store không có record | Count 0 và digest empty ổn định |
| Unicode | Dùng ký tự tổ hợp, emoji và nhiều ngôn ngữ | Encoding và normalization đúng policy |
| Null/empty | Kiểm tra field null, thiếu và chuỗi rỗng | Phân biệt đúng theo contract |
| Decimal biên | Số lớn, scale vượt giới hạn, giá trị âm | Không overflow hoặc rounding ngoài policy |
| Timestamp | Offset khác nhau nhưng cùng instant | Kết quả logic tương đương |
| Enum mới/lạ | Gặp status không có trong mapping | Reject/quarantine theo policy |
| Duplicate ID | Hai source record cùng khóa | Phát hiện trước khi commit |
| Missing reference | customerId không có trong target customer set | Reference validation FAIL |
| Split/merge | Một record thành nhiều record hoặc ngược lại | Count formula và aggregate đúng |
| Target write bị cắt | Dừng giữa frame target | Readback phát hiện incomplete output |
| Crash trước PREPARED | Dừng khi đang ghi staging | Không công bố target |
| Crash sau VALIDATED | Dừng trước COMMIT | Target chưa được reader sử dụng |
| Crash sau COMMIT | Dừng trước CURRENT update | Recovery roll-forward |
| Resume | Chạy lại cùng migration ID | Không duplicate output |
| Converter version đổi | Dùng mapping version khác | Không resume nhầm staging cũ |
| Rollback pointer | Chuyển CURRENT về generation cũ theo policy | Source generation cũ vẫn đọc được |
| Digest mismatch | Sửa target sau khi converter hoàn tất | Readback phát hiện sai lệch |
| Performance | Chạy với volume gần giới hạn | Memory/I/O trong ngân sách |

Dùng thư mục test riêng. Không thử migration, truncate hoặc rollback trên kho dữ liệu production khi chưa có bản backup đã xác minh và quy trình vận hành phù hợp.

## 24. Hiệu năng và khả năng quan sát

Một lần migration có thể đọc và ghi toàn bộ kho. Theo dõi:

- Số file nguồn và đích.
- Count theo record type và partition.
- Byte đã đọc và ghi.
- Thời gian parse, convert, write, force và readback.
- Số record được chuyển, reject, split và merge.
- Số ID thiếu, thừa hoặc duplicate.
- Digest theo partition.
- Số lần retry/resume.
- Dung lượng staging.
- Thời gian giữ khóa.
- Kết quả cuối và generation được publish.

Với kho lớn, có thể chạy theo partition để giới hạn bộ nhớ và retry. Mỗi partition cần summary riêng và manifest tổng chỉ được commit khi tất cả partition bắt buộc đã validated.

Không publish từng partition cho reader nếu ứng dụng cần snapshot nhất quán toàn kho. Hãy dùng manifest generation làm điểm công bố chung.

## 25. Quy trình migration đề xuất

Một quy trình tổng thể:

1. Đọc migration contract và kiểm tra converter/mapping version.
2. Lấy khóa hoặc chốt source generation bất biến.
3. Quét và xác minh source.
4. Lưu baseline count, digest, sequence và business totals.
5. Tạo staging generation mới.
6. Chuyển đổi theo partition hoặc segment.
7. Ghi checkpoint để hỗ trợ resume.
8. Đóng, force và xác minh các artifact target.
9. Đọc lại target bằng reader schema mới.
10. Tính observed count, digest và business invariants.
11. So sánh expected và observed; phân loại PASS/FAIL/UNKNOWN.
12. Nếu bất kỳ kiểm tra bắt buộc nào FAIL hoặc UNKNOWN, giữ source và không publish.
13. Nếu tất cả kiểm tra bắt buộc PASS, ghi manifest và PREPARED/VALIDATED.
14. Commit generation target theo giao thức.
15. Cập nhật CURRENT và mở reader mới.
16. Giữ source generation cũ theo retention/rollback policy.
17. Lưu migration report và audit trail.

Nếu ứng dụng hỗ trợ chạy song song hai schema, cần định nghĩa rõ writer nào được phép ghi vào generation nào trong giai đoạn chuyển tiếp. Không để dữ liệu mới phát sinh sau source high-water mark bị bỏ quên.

## 26. Checklist trước khi công bố generation đích

- Source generation đã được chốt và xác minh.
- Source manifest và baseline được bảo vệ.
- Converter version và mapping version được ghi lại.
- Mọi field có quy tắc chuyển đổi rõ.
- Null, empty, default, decimal, timestamp, charset và enum đã được xử lý.
- Expected count được tính theo quy tắc split/merge/reject.
- Target được ghi vào staging riêng.
- File target đã force theo yêu cầu và đóng hoàn chỉnh.
- Target được mở lại bằng reader của schema đích.
- Count, digest và business totals được tính từ dữ liệu đã đọc lại.
- ID missing, unexpected và duplicate đã được kiểm tra.
- Cross-file references và invariants đều đạt.
- UNKNOWN không bị xem là PASS.
- Manifest target và commit state được ghi theo giao thức.
- CURRENT chỉ được cập nhật sau khi target đã validated và committed.
- Source generation cũ vẫn còn để phục hồi theo policy.
- Migration report và audit trail đã được lưu.

## 27. Những nguyên tắc cần giữ trong mã nguồn

- Xác minh nguồn trước khi chuyển đổi và đích sau khi ghi.
- Chọn snapshot nguồn nhất quán bằng generation, lock hoặc high-water mark.
- Phân biệt byte equality, logical equivalence và business equivalence.
- Không so raw digest giữa hai schema khác nhau nếu chưa có canonical mapping.
- Version hóa converter, mapping và canonical format.
- Định nghĩa rõ null, empty, default, decimal, timezone, charset và enum.
- Kiểm tra count theo record type và partition, không chỉ tổng toàn kho.
- Kiểm tra stable ID, missing, unexpected, duplicate và foreign key.
- Tính observed summary bằng cách đọc lại target đã lưu.
- Dùng validator độc lập cho các bất biến quan trọng để phát hiện bug converter.
- Ghi target vào staging và chỉ publish sau khi tất cả kiểm tra bắt buộc PASS.
- Giữ source generation cũ và phân biệt abort staging với revert sau commit.
- Làm migration có thể resume hoặc restart mà không tạo duplicate.
- Lưu report với migration ID, source/target generation, version và mismatch.
- Không biến UNKNOWN thành PASS hoặc cập nhật expected summary để che mismatch.
- Kiểm thử crash ở mọi ranh giới ghi, force, validation và commit.

Kiểm chứng dữ liệu trước và sau chuyển đổi giúp xác định dữ liệu nguồn nào đã được chọn, converter đã áp dụng quy tắc nào và target thực tế có giữ đúng các thuộc tính đã cam kết hay không. Khi snapshot, baseline, mapping version, summary và điểm commit được định nghĩa rõ, migration có thể được kiểm tra và phục hồi theo bằng chứng. Generation mới chỉ nên được công bố sau khi file đích đã được đọc lại, đối chiếu count/digest và vượt qua các bất biến nghiệp vụ bắt buộc.

