# Lựa chọn chuyển đổi khi đọc hoặc chuyển đổi dữ liệu lưu sẵn

Khi format dữ liệu thay đổi, ứng dụng phải quyết định lúc nào chuyển record cũ sang format mới. Có thể chuyển ngay khi đọc (*read-time migration*), chuyển khi ghi lại (*write-time migration*), chạy một tiến trình chuyển đổi hàng loạt (*offline hoặc background migration*), hoặc kết hợp nhiều cách. Mỗi lựa chọn có chi phí và rủi ro khác nhau về độ trễ, tính tương thích, tải I/O, khả năng rollback và thời gian dữ liệu còn tồn tại ở format cũ.

Ví dụ, phiên bản đầu lưu hồ sơ người dùng bằng một trường fullName. Phiên bản sau tách thành givenName và familyName. Reader mới có thể đọc cả hai schema và tạo đối tượng hiện hành trong bộ nhớ. Khi record được cập nhật, writer có thể ghi format mới. Một job nền có thể chuyển các record còn lại. Nếu chỉ chuyển đổi khi đọc, những record ít được truy cập có thể ở format cũ vô thời hạn.

Quyết định đúng bắt đầu từ hợp đồng tương thích: phiên bản ứng dụng nào phải đọc/ghi được format nào, dữ liệu cũ có cần giữ nguyên để rollback không, và chuyển đổi có thể thực hiện an toàn khi nhiều process cùng truy cập hay không. Bài học này trình bày các chiến lược, cách kết hợp chúng và các giao thức Java để chuyển dữ liệu bền vững mà không làm mất cập nhật.

## 1. Vì sao phải version dữ liệu lưu trên đĩa?

Format lưu trữ thường tồn tại lâu hơn một phiên bản ứng dụng. Ứng dụng có thể được nâng cấp, rollback, chạy rolling deployment hoặc được thay bằng một chương trình khác. Dữ liệu trên đĩa vì thế cần mang thông tin cho biết cách diễn giải nó.

Một thay đổi schema có thể gồm:

- Thêm hoặc bỏ trường.
- Đổi tên trường hoặc đổi cấu trúc lồng nhau.
- Đổi kiểu dữ liệu, ví dụ số nguyên sang decimal.
- Đổi encoding hoặc byte order.
- Đổi ý nghĩa nghiệp vụ, ví dụ lưu tiền theo đơn vị đồng thay vì nghìn đồng.
- Tách/gộp record hoặc thay đổi khóa.
- Thêm index, checksum, encryption hoặc metadata generation.

Không phải mọi thay đổi đều là thay đổi cú pháp. Nếu amount từng biểu diễn nghìn đồng rồi chuyển sang đồng, cùng một kiểu long vẫn có thể mang ý nghĩa khác. Version phải xác định cả quy tắc diễn giải, không chỉ số trường.

## 2. Gắn version rõ ràng vào record hoặc file

Reader không nên đoán format dựa vào việc parser hiện tại có thành công hay không. Một record có thể chứa:

~~~text
+---------+---------+----------+----------+-------------------+
| magic   | version | flags    | length   | payload           |
+---------+---------+----------+----------+-------------------+
| CRC / MAC / signature / trailer ...                         |
+-------------------------------------------------------------+
~~~

Hoặc metadata có thể nằm trong header file/manifest nếu toàn bộ file chỉ chứa một schema version. Với append-only log có thể version theo từng record để hỗ trợ chuyển đổi dần.

Metadata version nên xác định:

- Format version: cách parse byte và framing.
- Schema version: cấu trúc dữ liệu sau khi parse.
- Codec/algorithm ID: encoding, compression hoặc encryption.
- Logical store ID và generation: record thuộc store và generation nào.
- Sequence/revision: thứ tự và phiên bản nội dung.

Không nhất thiết mọi hệ thống cần tất cả trường trên, nhưng cần phân biệt rõ các khái niệm. Phiên bản ứng dụng không thay thế schema version; một ứng dụng có thể đọc nhiều schema version và nhiều phiên bản ứng dụng có thể dùng cùng một schema.

## 3. Các chiến lược chuyển đổi chính

| Chiến lược | Thời điểm chuyển đổi | Ưu điểm | Chi phí/rủi ro chính |
|---|---|---|---|
| Read-time conversion | Khi đọc record cũ | Không cần quét toàn bộ store trước khi nâng cấp | Tăng latency đọc; record ít dùng vẫn cũ |
| Lazy rewrite on read | Đọc cũ, chuyển trong bộ nhớ rồi ghi lại | Dữ liệu được truy cập sẽ dần chuyển sang format mới | Cạnh tranh với writer; có thể tạo write amplification |
| Write-time conversion | Khi record được tạo/cập nhật | Mọi write mới dùng format mới; đơn giản cho đường ghi | Record không được cập nhật vẫn cũ |
| Background/batch migration | Job quét và chuyển record theo lô | Kiểm soát tốc độ, tiến độ và độ bao phủ | Tốn I/O, cần checkpoint và xử lý đồng thời |
| Offline migration | Dừng writer, chuyển toàn bộ rồi mở lại | Giao thức đơn giản, dễ tạo snapshot nhất quán | Downtime và cửa sổ bảo trì |
| Dual-read | Reader hiểu cả format cũ và mới | Hỗ trợ rolling upgrade và rollback có giới hạn | Tăng độ phức tạp, cần bỏ hỗ trợ format cũ đúng lúc |
| Dual-write | Ghi đồng thời hai representation | Có thể phục vụ reader cũ và mới trong giai đoạn chuyển tiếp | Rủi ro hai bản lệch nhau nếu không có transaction protocol |
| Expand-contract | Mở rộng tương thích, backfill, rồi thu hẹp | Phù hợp triển khai từng bước | Cần quản lý nhiều giai đoạn và ma trận tương thích |

Các chiến lược có thể kết hợp. Ví dụ: triển khai dual-read trước, write-time conversion cho mọi cập nhật mới, lazy rewrite khi record được đọc, rồi background migration để chuyển phần còn lại. Cuối cùng mới contract và bỏ reader cũ.

## 4. Read-time conversion

Read-time conversion giữ nguyên byte cũ trên đĩa nhưng chuyển dữ liệu sang model hiện hành khi đọc. Luồng xử lý:

1. Đọc header và lấy schema version.
2. Parse bằng decoder tương ứng version.
3. Chuyển model cũ sang model hiện hành trong bộ nhớ.
4. Kiểm tra invariant của model mới.
5. Trả model hiện hành cho phần nghiệp vụ.

~~~text
Stored v1: { "fullName": "An Nguyen" }
                 |
                 v
          decode v1 record
                 |
                 v
        convert to current model
                 |
                 v
Current model: { givenName: "An", familyName: "Nguyen" }
~~~

Ưu điểm:

- Không phải chạy migration job trước khi ứng dụng có thể đọc dữ liệu.
- Có thể rollback ứng dụng mà không cần rollback dữ liệu ngay, nếu phiên bản cũ vẫn hiểu format đang lưu.
- Chuyển đổi chỉ xảy ra với record được truy cập.
- Có thể triển khai theo từng bước và đo số record cũ còn lại.

Hạn chế:

- Mỗi lần đọc record cũ đều phải chuyển đổi.
- Record ít truy cập có thể ở schema cũ rất lâu.
- Reader phải giữ decoder và migration function cho mọi version còn tồn tại.
- Nếu chuyển đổi có chi phí lớn hoặc cần tham chiếu nhiều record, latency đọc có thể tăng mạnh.
- Không được ghi lại dữ liệu trong lúc đọc nếu chưa có concurrency protocol.

Read-time conversion phù hợp khi số lượng record cũ nhỏ, đọc thường xuyên, conversion nhẹ và hệ thống có thể duy trì compatibility lâu dài.

## 5. Lazy rewrite on read

Lazy rewrite mở rộng read-time conversion: sau khi đọc và chuyển model cũ trong bộ nhớ, ứng dụng có thể ghi lại record bằng schema mới. Những record được truy cập sẽ tự chuyển đổi.

Một lần đọc có thể thực hiện:

1. Đọc record cùng revision R và schema version V1.
2. Decode V1.
3. Convert thành model V2.
4. Encode V2.
5. Ghi thay thế chỉ khi record trên đĩa vẫn ở revision R.
6. Trả model V2 cho caller.

Điều kiện ở bước 5 rất quan trọng. Giả sử reader A đọc revision 5. Trong lúc A chuyển đổi, writer B ghi revision 6 với nội dung mới. Nếu A ghi đè V2 được tạo từ revision 5 mà không kiểm tra, cập nhật của B sẽ bị mất.

### Compare-and-replace

Một API storage có thể diễn đạt điều kiện này. Các ví dụ Java bên dưới dùng cú pháp record và switch expression, phù hợp với JDK 17 trở lên:

~~~java
record StoredRecord(int schemaVersion, long revision, byte[] bytes) {}

interface RecordStore {
    StoredRecord read(String key) throws java.io.IOException;

    // Chỉ thay nếu revision hiện tại vẫn bằng expectedRevision.
    boolean compareAndReplace(
            String key, long expectedRevision, StoredRecord replacement)
            throws java.io.IOException;
}
~~~

Ví dụ orchestration:

~~~java
CurrentModel readAndUpgradeIfNeeded(String key, RecordStore store)
        throws java.io.IOException {
    StoredRecord stored = store.read(key);
    if (stored.schemaVersion() == CURRENT_SCHEMA) {
        return decodeCurrent(stored.bytes());
    }
    if (stored.schemaVersion() > CURRENT_SCHEMA) {
        throw new java.io.IOException("Unsupported future schema version");
    }

    CurrentModel model = decodeAndConvert(stored);
    byte[] newBytes = encodeCurrent(model);
    StoredRecord upgraded = new StoredRecord(
            CURRENT_SCHEMA, stored.revision() + 1, newBytes);

    boolean replaced = store.compareAndReplace(
            key, stored.revision(), upgraded);

    if (replaced) {
        return model;
    }

    // Một writer khác đã cập nhật. Đọc lại; không ghi đè phiên bản mới.
    StoredRecord latest = store.read(key);
    return decodeAndValidateCurrentView(latest);
}
~~~

Đây là pseudocode: decodeCurrent, decodeAndConvert, encodeCurrent và decodeAndValidateCurrentView đại diện cho codec của ứng dụng. compareAndReplace phải được triển khai nguyên tử dưới lock hoặc bằng revision check trong cùng critical section; đọc revision rồi ghi trong hai thao tác tách rời không tạo compare-and-swap. Nếu revision đang dùng cho optimistic concurrency nghiệp vụ, hãy cân nhắc tách storageRevision dùng cho rewrite khỏi businessRevision để một lần đổi encoding không bị hiểu nhầm là thay đổi nghiệp vụ.

Lazy rewrite cần idempotent. Nếu crash sau khi ghi record mới nhưng trước khi job đánh dấu đã nâng cấp, lần đọc sau sẽ thấy version mới và không chuyển lại. Nếu migration tạo side effect bên ngoài file, cần transaction/outbox hoặc deduplication riêng.

## 6. Write-time conversion

Write-time conversion yêu cầu mọi record mới hoặc được cập nhật phải được encode theo schema hiện hành. Reader vẫn có thể gặp record cũ chưa được truy cập hoặc chưa được batch migration.

~~~text
Record cũ:
  read v1 -> convert in memory -> business update
  write v2

Record mới:
  business create -> write v2
~~~

Ưu điểm:

- Không tạo thêm bước conversion cho mọi lần đọc sau khi record đã được cập nhật.
- Dữ liệu mới dần tuân theo schema hiện hành.
- Không cần quét toàn bộ store ngay.
- Thích hợp khi record thường xuyên được cập nhật.

Hạn chế:

- Record không bao giờ được ghi lại vẫn ở schema cũ.
- Mọi writer đang chạy phải biết cách tạo format mới.
- Nếu phiên bản ứng dụng cũ vẫn chạy trong rolling deployment, nó có thể tiếp tục ghi format cũ sau khi phiên bản mới đã bắt đầu ghi format mới.
- Rollback ứng dụng có thể thất bại nếu binary cũ không đọc được record mới.

Vì vậy, trước khi bật write-time conversion, hãy xác nhận tất cả reader/writer còn hoạt động hiểu format mới hoặc có protocol tương thích. Trong triển khai nhiều instance, có thể cần giai đoạn expand để nâng cấp reader trước, sau đó mới cho writer phát hành schema mới.

## 7. Background hoặc batch migration

Background migration dùng job riêng để quét dữ liệu cũ và chuyển từng record hoặc từng segment. Job có thể chạy khi ứng dụng vẫn phục vụ đọc/ghi.

Một batch migration cần:

- Chọn tập record thuộc version cũ.
- Đọc và xác minh record trước khi chuyển.
- Chuyển đổi bằng function có version rõ ràng.
- Ghi kết quả theo atomic replace hoặc append generation mới.
- Không ghi đè cập nhật đồng thời.
- Lưu checkpoint để tiếp tục sau crash.
- Giới hạn tốc độ để không làm nghẽn workload chính.
- Đếm record thành công, lỗi, conflict và còn tồn đọng.

Checkpoint có thể là key cuối đã xử lý, segment ID + offset, hoặc watermark theo partition. Nếu dùng key cursor, thứ tự key phải ổn định và job cần xử lý record mới được thêm sau cursor. Vì vậy, checkpoint thường cần đi cùng một high-water mark hoặc generation snapshot.

### Chọn snapshot hay quét dữ liệu đang thay đổi

| Cách quét | Mô tả | Điều cần bảo vệ |
|---|---|---|
| Snapshot scan | Quét generation cố định hoặc dữ liệu tại watermark S | Ghi nhận delta phát sinh sau S |
| Live scan | Quét storage hiện tại trong lúc writer tiếp tục hoạt động | Cursor ổn định, revision check và xử lý record mới |

Snapshot scan dễ tái lập và kiểm chứng hơn, nhưng cần giữ input generation và replay/catch-up thay đổi mới nếu migration tạo generation mới. Live scan tránh pin snapshot lớn nhưng cần đảm bảo record không bị bỏ qua khi key/order thay đổi.

## 8. Offline migration

Offline migration dừng mọi writer và thường dừng cả reader, tạo snapshot/backup, chuyển đổi toàn bộ dữ liệu rồi mới mở ứng dụng.

Trình tự:

1. Thông báo maintenance window và ngừng nhận write.
2. Chờ transaction đang chạy kết thúc.
3. Force dữ liệu và ghi checkpoint cuối.
4. Tạo backup nhất quán.
5. Chạy migration trên dữ liệu hoặc generation mới.
6. Kiểm tra số lượng record, checksum, schema và invariant.
7. Publish manifest mới.
8. Khởi động ứng dụng tương thích schema mới.
9. Giữ backup cũ trong thời gian rollback cho phép.

Ưu điểm là không có writer cạnh tranh trong lúc chuyển đổi, nên protocol đơn giản hơn. Nhược điểm là downtime tăng theo kích thước dữ liệu và chi phí I/O. Offline migration phù hợp với store nhỏ, thay đổi lớn hoặc migration không thể thực hiện an toàn khi có truy cập đồng thời.

Nếu chuyển đổi trực tiếp trên file gốc, một crash có thể để lại trạng thái nửa cũ nửa mới. Tạo generation mới hoặc backup có thể restore thường an toàn hơn việc sửa tại chỗ.

## 9. Dual-read: đọc được cả format cũ và mới

Dual-read là bước thường cần có trong rolling upgrade. Reader nhận version từ header rồi chọn decoder:

~~~java
CurrentModel decode(StoredRecord record) throws IOException {
    return switch (record.schemaVersion()) {
        case 1 -> migrateV1ToCurrent(decodeV1(record.bytes()));
        case 2 -> migrateV2ToCurrent(decodeV2(record.bytes()));
        case 3 -> decodeV3(record.bytes());
        default -> throw new IOException(
                "Unsupported schema version: " + record.schemaVersion());
    };
}
~~~

Không dùng catch Exception để thử lần lượt decoder V1, V2, V3. Một record V3 bị hỏng có thể làm parser V3 thất bại rồi bị hiểu nhầm là V1. Version marker rõ ràng giúp phân biệt format không được hỗ trợ với corruption.

Dual-read cần định nghĩa:

- Các version nào được hỗ trợ.
- Version nào có thể chuyển trực tiếp sang current model.
- Conversion có mất dữ liệu không.
- Field mới thiếu ở version cũ nhận default nào.
- Field cũ không còn dùng được xử lý ra sao.
- Unknown version phải fail closed hay có thể giữ opaque bytes.

Nếu reader không hiểu version mới, không được parse theo version gần nhất rồi bỏ qua field. Cần báo unsupported version để tránh ghi lại dữ liệu với nội dung bị mất.

## 10. Dual-write và nguy cơ hai bản lệch nhau

Dual-write thường được đề xuất để phiên bản ứng dụng cũ đọc file cũ trong khi phiên bản mới đọc file mới. Ví dụ mỗi update ghi cả record-v1 và record-v2.

Nếu ghi hai file độc lập:

1. Ghi V1 thành công.
2. Crash trước khi ghi V2.
3. Reader cũ và mới nhìn thấy hai trạng thái khác nhau.

Đảo thứ tự ghi chỉ thay đổi phía nào bị thiếu. Retry cũng có thể tạo duplicate nếu không có operation ID và deduplication.

Dual-write chỉ an toàn khi có một giao thức commit chung, ví dụ:

- Ghi một event/record duy nhất vào journal có transaction ID.
- Tạo hai projection từ cùng event và có watermark riêng.
- Dùng intent/commit marker để recovery xác định operation đã commit hay chưa.
- Dùng transaction engine có thể commit cả hai representation.

Với file store, thường nên giữ một nguồn sự thật duy nhất rồi tạo index/projection cho format cần thiết. Nếu buộc phải dual-write, phải mô tả rõ crash matrix, idempotency và cách repair khi một phía đi trước.

## 11. Expand-contract cho rolling deployment

Expand-contract tách migration thành hai pha lớn để các phiên bản ứng dụng cùng tồn tại an toàn.

### Expand

1. Thêm field hoặc representation mới theo cách không phá reader cũ.
2. Deploy reader có thể hiểu cả schema cũ và mới.
3. Đảm bảo mọi instance hỗ trợ schema mới trước khi bật writer mới.
4. Bắt đầu ghi field mới hoặc schema mới theo rollout policy.
5. Backfill dữ liệu cũ.
6. Xác minh độ bao phủ và tính tương đương.

### Contract

1. Xác nhận không còn reader/writer cần field hoặc format cũ.
2. Ngừng ghi representation cũ.
3. Xác minh dữ liệu cũ đã được chuyển hoặc có policy giữ lại.
4. Bỏ decoder cũ trong phiên bản ứng dụng sau.
5. Chỉ xóa field/file cũ khi backup và rollback window cho phép.

Ví dụ đổi fullName thành givenName và familyName:

~~~text
Phase 0: V1
  read fullName
  write fullName

Phase 1: Expand readers
  read fullName OR givenName/familyName
  write fullName + new fields (with a defined consistency rule)

Phase 2: Backfill
  convert old records and verify

Phase 3: New writes
  read new fields
  write new fields

Phase 4: Contract
  remove fullName after all consumers and rollback windows expire
~~~

Nếu hai representation được ghi đồng thời trong pha expand, phải xác định field nào là canonical và xử lý conflict nếu chúng không khớp. Không để hai field cùng có thể được sửa độc lập mà không có quy tắc ưu tiên.

## 12. Ma trận tương thích reader/writer

Trước rollout, lập ma trận giữa binary và schema:

| Application | Đọc V1 | Đọc V2 | Ghi V1 | Ghi V2 |
|---|---:|---:|---:|---:|
| App A cũ | Có | Không | Có | Không |
| App B mở rộng | Có | Có | Có | Theo feature flag |
| App C mới | Có | Có | Không | Có |

Ma trận chỉ là ví dụ; cần điền theo khả năng thực tế của từng phiên bản. Một rollout an toàn thường:

1. Deploy B hỗ trợ đọc V1/V2 nhưng vẫn ghi V1.
2. Chờ toàn bộ instance cũ A rời hệ thống.
3. Xác minh không còn writer chỉ biết V1.
4. Bật feature flag cho B ghi V2.
5. Deploy C nếu cần.
6. Backfill và verify dữ liệu.
7. Chỉ bỏ V1 sau khi rollback window và consumer compatibility kết thúc.

Không phát hành V2 chỉ vì một instance mới đã deploy. Một process cũ còn chạy có thể không đọc được record mới hoặc ghi lại V1 làm migration không bao giờ kết thúc.

## 13. Thiết kế migration function

Migration function nên có các đặc tính:

- **Deterministic:** cùng input và migration version tạo cùng output.
- **Explicit:** khai báo nguồn và đích schema version.
- **Bounded:** giới hạn input size, field length và tài nguyên.
- **Validated:** kiểm tra invariant sau chuyển đổi.
- **Idempotent:** retry không nhân đôi side effect hoặc tạo trạng thái khác.
- **Observable:** ghi nhận record ID, source version, target version và kết quả.

Tách decode, convert và encode:

~~~text
bytes on disk
    |
    v
decoder(sourceVersion)
    |
    v
source model
    |
    v
migration(sourceVersion -> targetVersion)
    |
    v
current model
    |
    v
encoder(targetVersion)
    |
    v
new bytes
~~~

Không gộp tất cả vào một parser khó kiểm thử. Decoder chỉ chuyển byte thành model theo schema đã biết; migration thay đổi cấu trúc/ý nghĩa; encoder ghi model theo schema đích.

## 14. Chuỗi migration hay chuyển trực tiếp?

Giả sử có V1, V2, V3 và current là V3:

| Cách | Đường chuyển | Ưu điểm | Hạn chế |
|---|---|---|---|
| Chuỗi migration | V1 → V2 → V3 | Tái sử dụng logic từng bước, dễ audit lịch sử | Nhiều bước khi record rất cũ |
| Direct migration | V1 → V3, V2 → V3 | Ít lần chuyển, nhanh khi đọc | Nhiều nhánh, dễ lệch semantics |
| Canonical intermediate model | V1/V2/V3 → canonical model → V3 | Tách format khỏi model nghiệp vụ | Cần giữ mapping và quy tắc tương thích |

Chọn theo số lượng version và mức thay đổi. Với ít version, chain migration rõ ràng. Với nhiều version và record cũ hiếm gặp, direct migration có thể giảm latency nhưng cần golden test cho từng source version. Dù chọn cách nào, output phải có semantics tương đương với chuỗi migration chuẩn.

## 15. Chuyển đổi có mất dữ liệu

Một số migration không thể đảo ngược:

- Tách một trường tự do thành hai trường có cấu trúc.
- Làm tròn decimal.
- Chuyển timezone hoặc đơn vị.
- Loại bỏ field không còn dùng.
- Gộp nhiều record thành một.

Trước khi chuyển, xác định:

- Có thể giữ raw source bytes hoặc original value không?
- Có cần lưu migration provenance/version?
- Có thể khôi phục bằng backup không?
- Rollback ứng dụng có cần dữ liệu cũ hay chỉ cần reader tương thích?
- Có được phép mất thông tin không, và ai phê duyệt?

Nếu conversion không thể đảo ngược, không gọi nó là rollbackable chỉ vì có thể deploy binary cũ. Binary cũ có thể không đọc được dữ liệu mới. Cần giữ bản sao cũ, chạy reverse migration đã được định nghĩa, hoặc cam kết forward-only recovery.

## 16. Checkpoint và trạng thái migration

Job batch nên lưu trạng thái có thể phục hồi:

~~~text
migrationId = full-name-to-name-v2
sourceSchema = 1
targetSchema = 2
sourceGeneration = 18
snapshotSequence = 92000
lastProcessedKey = user-008500
processedCount = 8500
failedCount = 3
state = RUNNING
~~~

Trạng thái có thể gồm:

- PLANNED: đã xác định source/target và phạm vi.
- RUNNING: đang xử lý batch.
- PAUSED: tạm dừng do backpressure hoặc vận hành.
- VERIFYING: kiểm tra kết quả.
- READY_TO_CUTOVER: dữ liệu đã chuyển và kiểm chứng.
- COMPLETED: generation mới đã publish.
- FAILED: dừng vì lỗi cần xử lý.

Checkpoint phải được ghi bền vững sau khi batch output đã commit. Nếu checkpoint đi trước output, restart có thể bỏ qua record chưa chuyển. Nếu output commit trước checkpoint, record có thể được xử lý lại; vì vậy thao tác phải idempotent hoặc compare-and-replace theo revision.

## 17. Migration state machine

~~~text
PLANNED
   |
   v
RUNNING -----> PAUSED
   |             |
   +<------------+
   |
   v
VERIFYING
   |
   v
READY_TO_CUTOVER
   |
   v
COMPLETED

Any state with unrecoverable error -> FAILED
~~~

State machine ngăn job tự tuyên bố hoàn tất chỉ vì đã đọc hết cursor. Cần phân biệt “đã xử lý hết record trong snapshot”, “đã bắt kịp write mới” và “đã publish generation mới”.

Nếu migration chỉ lazy rewrite từng record và không có cutover toàn store, state có thể theo từng record/partition thay vì một trạng thái toàn cục.

## 18. Migration đồng thời với writer

Writer có thể cập nhật record đúng lúc migration đang chuyển nó. Các cách xử lý:

- **Per-record compare-and-replace:** chỉ ghi bản chuyển đổi nếu revision hiện tại vẫn bằng revision đã đọc.
- **Per-key lock:** giữ lock trong lúc đọc, convert và thay record; phù hợp với record nhỏ nhưng có thể tăng contention.
- **Snapshot + delta:** chuyển baseline tại sequence S rồi replay/catch-up thay đổi sau S.
- **Pause writer:** dừng ghi trong thời gian ngắn hoặc toàn bộ migration nếu downtime chấp nhận được.

Với file store, nếu record nằm trong append-only log, thường không sửa byte cũ tại chỗ. Có thể append record mới mang schema version mới và revision cao hơn; index trỏ đến phiên bản mới sau commit. Compaction sau đó loại bỏ phiên bản cũ theo retention policy.

Không cho migration đọc revision R rồi ghi V2 dựa trên R sau khi writer đã commit R+1. Kiểm tra revision và publish phải nằm trong cùng synchronization protocol.

## 19. Tổ chức file cho version mới

Với snapshot hoặc generation, không nên ghi đè toàn bộ file cũ từng phần. Tạo generation mới:

~~~text
store/
  generations/
    gen-17/
      data.seg
      index.idx
      manifest
    gen-18/
      data.seg
      index.idx
      manifest
  CURRENT
  migration/
    full-name-to-name-v2.state
~~~

Quy trình:

1. Đọc generation cũ và chuyển sang generation tạm.
2. Ghi data, index và metadata schema mới.
3. Force các file theo durability policy.
4. Xác minh checksum/MAC, số lượng record và invariant.
5. Ghi manifest generation mới.
6. Publish CURRENT bằng atomic replacement nếu provider hỗ trợ.
7. Giữ generation cũ trong rollback/reader retention window.
8. Chỉ cleanup sau khi không còn reader hoặc backup cần generation cũ.

Reader đọc CURRENT một lần và pin generation tương ứng. Không trộn data V2 với index V1.

## 20. Chuyển đổi index và dữ liệu dẫn xuất

Index thường có thể rebuild từ data source-of-truth. Khi schema data thay đổi:

- Xác định index nào phụ thuộc field đã đổi.
- Gắn schema/generation của index.
- Rebuild index từ data đã xác minh.
- Lưu watermark cho biết index áp dụng đến sequence nào.
- Chỉ publish index khi data và index cùng generation/contract.

Nếu index có thể rebuild dễ dàng, thường không cần migration phức tạp riêng cho từng entry; tạo index mới từ generation mới có thể an toàn hơn. Nếu index là nguồn dữ liệu duy nhất cho một phần thông tin, cần backup và migration như dữ liệu chuẩn.

## 21. Rollback ứng dụng và rollback dữ liệu

Hai khái niệm này khác nhau:

- **Rollback ứng dụng:** deploy lại binary cũ.
- **Rollback dữ liệu:** khôi phục generation hoặc schema cũ.
- **Forward recovery:** giữ binary mới và sửa/tiếp tục migration để dữ liệu đạt trạng thái hợp lệ.

Một binary cũ chỉ rollback an toàn nếu nó có thể đọc dữ liệu mà binary mới đã ghi. Nếu không, cần:

- Chưa bật write schema mới cho đến khi rollback window kết thúc.
- Duy trì dual-read/compatibility layer trong binary cũ (nếu có thể phát hành trước).
- Giữ generation cũ và chuyển CURRENT về generation đó theo protocol.
- Hoặc chỉ hỗ trợ forward recovery, không hứa rollback dữ liệu.

Chuyển CURRENT về generation cũ có thể làm mất những write phát sinh sau generation đó. Nếu cần giữ write, phải replay delta hoặc merge các thay đổi sau snapshot vào generation rollback. Không chỉ đổi manifest rồi coi rollback đã hoàn tất.

## 22. Chọn chiến lược theo workload

| Điều kiện | Chiến lược thường phù hợp |
|---|---|
| Store nhỏ, downtime chấp nhận được | Offline migration |
| Store lớn, write liên tục | Background migration + snapshot/delta |
| Record cũ được đọc thường xuyên, conversion nhẹ | Read-time hoặc lazy rewrite |
| Record thường xuyên được cập nhật | Write-time conversion |
| Rolling deployment nhiều phiên bản | Dual-read + expand-contract |
| Cần giữ reader cũ trong thời gian ngắn | Projection/compatibility layer có protocol rõ |
| Chuyển đổi không thể đảo ngược | Generation mới + backup + forward recovery plan |
| Index dẫn xuất có thể rebuild | Rebuild index từ data generation mới |

Đừng chọn lazy migration chỉ vì dễ viết nếu dữ liệu cũ có thể nằm yên nhiều năm. Đừng chọn batch migration nếu mỗi lần đọc đều cần dữ liệu mới và không có compatibility layer. Hãy chọn theo yêu cầu thời gian hoàn tất, latency đọc, write rate, dung lượng và khả năng phục hồi.

## 23. Đo tiến độ và tác động

Metric hữu ích:

- Số record theo từng schema version.
- Số record được chuyển thành công.
- Số record lỗi, conflict và retry.
- Migration throughput (record/giây, byte/giây).
- Delta lag hoặc sequence watermark.
- Read latency theo source version.
- Write amplification và dung lượng tạm.
- Thời gian dự kiến đến khi hết record cũ.
- Số reader/writer còn chạy binary cũ.
- Generation hiện hành và generation đang được pin.

Nếu tỷ lệ record cũ không giảm, có thể record không được truy cập hoặc writer cũ vẫn ghi format cũ. Nếu retry tăng, kiểm tra compare-and-replace conflict, parser hoặc data quality trước khi tăng concurrency.

## 24. Kiểm thử migration

### Golden fixtures

Giữ file mẫu thực tế cho từng schema version. Test phải xác minh:

- Decoder đọc đúng field và semantics.
- Migration tạo model hiện hành đúng.
- Encoder ghi format đích hợp lệ.
- Reader mới đọc được cả fixture cũ và mới.
- Reader cũ có hành vi đã dự kiến khi gặp version mới.

### Property và invariant tests

- Convert không làm mất field cần giữ.
- Giá trị số, đơn vị, timezone và null được chuyển đúng.
- Migration lặp lại không đổi kết quả.
- Mọi record đích qua business validation.
- Số lượng record và quan hệ tham chiếu giữ đúng.
- Decode(encode(model)) tương đương model theo contract.

### Concurrency và crash tests

- Writer update giữa lúc lazy migration đọc và ghi.
- Crash sau khi ghi output nhưng trước checkpoint.
- Crash sau checkpoint nhưng trước publish (checkpoint protocol phải ngăn trạng thái này).
- Retry cùng batch.
- Writer cũ tiếp tục chạy trong rollout.
- Delta phát sinh sau snapshot baseline.
- Crash khi publish manifest.
- Restore generation cũ và replay các write cần giữ.

Test crash cần kiểm tra file thật trên filesystem mục tiêu. Kill process không mô phỏng đầy đủ OS crash hoặc mất nguồn; nếu durability là yêu cầu, cần failure test ở môi trường tương ứng.

## 25. Checklist trước khi chọn phương án

- Schema/format version được lưu rõ trong record hoặc manifest.
- Đã xác định reader và writer nào cần tương thích trong rollout.
- Đã chọn read-time, lazy, write-time, batch, offline hay hybrid migration.
- Migration function có source/target version và deterministic behavior.
- Conversion có mất dữ liệu không và có thể đảo ngược không?
- Có backup/generation cũ trước khi migration không?
- Lazy rewrite dùng revision check hoặc lock để tránh lost update.
- Batch migration có checkpoint, retry và idempotency.
- Snapshot scan có xử lý delta phát sinh sau watermark không?
- Dual-write có transaction protocol và recovery matrix không?
- Manifest/data/index có cùng generation và schema contract không?
- Reader pin một generation trong suốt thao tác.
- Rollback ứng dụng và rollback dữ liệu được phân biệt.
- Có plan forward recovery nếu migration không thể đảo ngược.
- Có metric để biết còn bao nhiêu record ở version cũ.
- Chỉ bỏ decoder/field cũ sau khi compatibility window kết thúc.
- Có golden fixture, concurrency test và crash test.

Lựa chọn chuyển đổi khi đọc hay chuyển đổi dữ liệu lưu sẵn phụ thuộc vào quy mô store, tần suất truy cập, write rate, downtime cho phép và yêu cầu rollback. Read-time conversion giúp ứng dụng tiếp tục đọc dữ liệu cũ ngay; lazy rewrite và write-time conversion chuyển dần record được sử dụng; background/offline migration giúp đạt độ bao phủ rõ ràng; dual-read và expand-contract hỗ trợ rolling upgrade. Dù chọn cách nào, version phải rõ ràng, migration phải idempotent và có checkpoint, cập nhật đồng thời phải được bảo vệ bằng revision/lock, còn publish generation phải có validation và recovery protocol. Một migration chỉ hoàn tất khi dữ liệu mới đã được xác minh, reader/writer tương thích và đường rollback hoặc forward recovery đã được xác định.
