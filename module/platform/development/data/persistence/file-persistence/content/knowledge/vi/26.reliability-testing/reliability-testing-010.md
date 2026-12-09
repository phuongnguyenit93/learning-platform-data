# Kiểm thử di chuyển phiên bản và dữ liệu của phiên bản cũ

## 1. Vì sao migration cần được kiểm thử như một thay đổi dữ liệu?

Một bản phát hành mới có thể đọc được dữ liệu do chính nó tạo ra nhưng thất bại khi gặp file được ghi từ nhiều năm trước. Nguyên nhân thường nằm ở định dạng record, schema, cách diễn giải trường, encoding, thứ tự byte, checksum, compression hoặc giả định nghiệp vụ đã thay đổi.

Ví dụ, phiên bản cũ lưu số tiền dưới dạng số nguyên theo đơn vị cent nhưng phiên bản mới hiểu trường đó là đơn vị dollar. File vẫn parse được và checksum vẫn hợp lệ, nhưng giá trị nghiệp vụ sai gấp một trăm lần. Đây là lỗi tương thích ngữ nghĩa mà kiểm tra cú pháp không phát hiện.

Kiểm thử migration phải trả lời được:

- Phiên bản mới có đọc đúng mọi định dạng dữ liệu cũ còn được hỗ trợ không?
- Việc chuyển đổi có bảo toàn thông tin và invariant nghiệp vụ không?
- Migration có chạy lại an toàn sau timeout hoặc crash không?
- Reader/writer của các phiên bản khác nhau có tương thích trong giai đoạn rolling deployment không?
- Có thể rollback ứng dụng hoặc phục hồi generation cũ không?
- Khi dữ liệu hỏng hoặc format không được hỗ trợ, hệ thống có dừng an toàn không?

Mục tiêu là chứng minh dữ liệu cũ được hiểu đúng, dữ liệu mới được công bố có kiểm soát và quá trình chuyển đổi có thể phục hồi.

## 2. Phân biệt phiên bản ứng dụng và phiên bản dữ liệu

Không dùng một version duy nhất để đại diện cho mọi thứ.

| Phiên bản | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Application version | Bản phát hành của chương trình | 5.2.0 |
| File format version | Cấu trúc byte của file hoặc segment | format 3 |
| Record schema version | Cấu trúc một loại record | order schema 2 |
| Semantic policy version | Cách diễn giải dữ liệu | currency policy 4 |
| Migration ID | Một bước chuyển đổi có định danh ổn định | order-v1-to-v2 |
| Generation ID | Một tập dữ liệu được publish cùng nhau | gen-000042 |

Một phiên bản ứng dụng có thể đọc nhiều file format. Một migration có thể chuyển nhiều schema record trong cùng một generation. Ngược lại, cùng file format có thể chứa record schema khác nhau nếu header record có version riêng.

Hãy lưu các version cần thiết trong header, manifest hoặc record metadata. Không suy đoán format từ tên file, thời gian sửa hoặc phiên bản JAR đang chạy.

## 3. Đặt chính sách tương thích trước khi viết migration

Trước khi triển khai, xác định các cặp reader/writer phải hoạt động:

| Reader | Writer | Câu hỏi cần trả lời |
| --- | --- | --- |
| Ứng dụng cũ | Dữ liệu cũ | Hành vi nền đã biết có còn đúng? |
| Ứng dụng mới | Dữ liệu cũ | Reader mới có hỗ trợ format cũ? |
| Ứng dụng mới | Dữ liệu mới | Format đích được đọc đúng? |
| Ứng dụng cũ | Dữ liệu mới | Có được hỗ trợ trong rolling deployment không? |
| Nhiều phiên bản | Cùng data root | Có writer nào tạo format mà reader khác không hiểu? |
| Tool phục hồi | Dữ liệu lịch sử | Có thể đọc dữ liệu mà không cần release production cũ? |

Không phải hệ thống nào cũng cần hỗ trợ ứng dụng cũ đọc dữ liệu mới. Nhưng nếu rolling deployment có thời gian chạy song song, điều kiện này phải được xử lý rõ.

Một lựa chọn an toàn là giữ format ghi tương thích ngược cho đến khi toàn bộ reader cũ đã rời hệ thống. Sau đó mới chuyển sang format mới hoặc loại bỏ đường đọc cũ.

## 4. Chiến lược expand-migrate-contract

Mẫu expand-migrate-contract giảm rủi ro khi ứng dụng và dữ liệu được nâng cấp theo nhiều bước.

~~~text
Giai đoạn 1: EXPAND
  - Reader mới hiểu format cũ và mới
  - Thêm field/metadata theo cách tương thích
  - Chưa xóa field cũ

Giai đoạn 2: MIGRATE
  - Chuyển dữ liệu cũ sang generation/schema mới
  - Kiểm tra checksum và invariant
  - Theo dõi phần dữ liệu còn ở format cũ

Giai đoạn 3: CUT OVER
  - Publish generation mới
  - Reader mới dùng format đích
  - Giữ generation cũ trong rollback window

Giai đoạn 4: CONTRACT
  - Ngừng ghi format cũ
  - Xóa đường đọc cũ khi không còn consumer
  - Thu hồi dữ liệu cũ theo retention policy
~~~

Không xóa field cũ ngay khi phát hành reader mới. Một process cũ có thể vẫn đọc file hoặc manifest đó. Chỉ contract sau khi đã chứng minh không còn reader, backup tool hay recovery utility cần format cũ.

## 5. Viết migration specification trước khi code

Mỗi migration cần có tài liệu ngắn, có thể review:

- Migration ID bất biến.
- Source format/schema version.
- Target format/schema version.
- Điều kiện đầu vào và giới hạn dữ liệu.
- Quy tắc chuyển đổi từng field.
- Giá trị mặc định và nguồn chứng minh mặc định đó hợp lệ.
- Quy tắc xử lý null, field thiếu và giá trị không hợp lệ.
- Invariant phải giữ trước và sau.
- Cách tính checksum và manifest.
- Tính idempotent và điểm commit.
- Kế hoạch rollback hoặc forward recovery.
- Phiên bản ứng dụng có thể đọc target format.

Không đặt mặc định nghiệp vụ tùy ý chỉ để migration chạy qua. Nếu dữ liệu cũ thiếu currency, timezone hoặc unit, phải lấy từ provenance/config có thẩm quyền; nếu không xác định được thì quarantine hoặc đánh dấu BLOCKED để xử lý.

## 6. Dùng fixture thật từ các phiên bản cũ

Bộ fixture lịch sử là nền tảng của kiểm thử tương thích.

Nên lưu các file nhỏ đại diện cho từng format đã phát hành:

~~~text
test-fixtures/
  format-v1/
    empty-store.bin
    one-record.bin
    boundary-values.bin
    unicode-values.bin
    legacy-index.bin
  format-v2/
    ...
  format-v3/
    ...
~~~

Mỗi fixture cần metadata:

- Phiên bản ứng dụng tạo ra nó.
- Format/schema version.
- Nền tảng hoặc byte order nếu có liên quan.
- Mục đích của fixture.
- Expected record count và invariant.
- Digest để phát hiện fixture bị sửa.
- Nguồn tạo: release thực, generator đã version hóa hay fixture tổng hợp.

Không tạo fixture bằng code mới rồi giả định nó đại diện chính xác cho writer cũ. Khi có thể, lấy một bản sao đã khử dữ liệu nhạy cảm từ release cũ hoặc dùng generator tương ứng với source code cũ.

## 7. Bao phủ dữ liệu biên và dữ liệu bất thường

Một fixture chỉ có record đơn giản thường không đủ. Cần bao phủ:

- Store rỗng và file chỉ có header.
- Record đầu/cuối của segment.
- Field thiếu, null hoặc giá trị mặc định lịch sử.
- Chuỗi UTF-8 có dấu, emoji và ký tự nhiều byte.
- Giá trị số âm, zero, cực đại và cực tiểu hợp lệ.
- Length field sát giới hạn.
- Record bị cắt ở header, payload hoặc checksum.
- Unknown field hoặc unknown enum value.
- Duplicate ID và sequence không liên tục.
- File được tạo bởi nhiều phiên bản runtime hoặc OS nếu format phụ thuộc nền tảng.

Dữ liệu bất thường cần expected outcome rõ: chấp nhận, bỏ qua theo policy, quarantine hay từ chối toàn bộ generation. Không để mỗi implementation tự diễn giải.

## 8. Golden test cho dữ liệu lịch sử

Golden test so sánh kết quả đọc hoặc chuyển đổi với kết quả đã được xác nhận.

Ví dụ:

~~~text
Fixture format-v1/order-001.bin
  |
  v
Reader mới
  |
  v
Canonical Order
  |
  v
So sánh với expected-order-001.json
~~~

Expected output phải được review độc lập và lưu cùng fixture. Nếu test chỉ tạo expected value bằng chính hàm migration đang kiểm tra, test có thể lặp lại cùng một lỗi.

Golden test hữu ích cho:

- Record đã biết từ production đã khử dữ liệu.
- Quy tắc chuyển đổi số, timestamp, encoding.
- Thứ tự record và sequence.
- Nội dung sau migration.
- Hành vi reader với unknown optional fields.
- Manifest và index được tạo lại.

Khi thay đổi expected output, yêu cầu review lý do thay đổi và nguồn chứng minh ngữ nghĩa mới đúng.

## 9. Tách parse, validate và transform

Migration nên có ba bước độc lập:

1. **Parse:** đọc byte theo source format và tạo mô hình dữ liệu cũ.
2. **Validate:** kiểm tra length, checksum, version, field range và invariant của dữ liệu cũ.
3. **Transform:** chuyển sang mô hình đích theo quy tắc được version hóa.

Không gộp cả ba vào một vòng lặp ghi tệp khó kiểm tra. Tách bước giúp xác định lỗi đến từ dữ liệu đầu vào, parser hay quy tắc chuyển đổi.

Với file lớn, có thể streaming từng record. Với mỗi record, chỉ publish output khi record đã parse và validate hoàn chỉnh. Một record lỗi không được âm thầm chuyển thành record rỗng hoặc giá trị mặc định.

## 10. Ví dụ chuyển đổi record cũ sang schema mới

Giả sử format cũ lưu amountMinor nhưng không lưu currency. Dataset lịch sử có metadata đáng tin cậy cho biết currency áp dụng. Schema mới lưu thêm currency và source schema version. Ví dụ dùng record của Java 17.

~~~java
import java.util.Currency;
import java.util.Objects;

record LegacyOrderV1(String id, long amountMinor) {
}

record OrderV2(
        String id,
        long amountMinor,
        String currencyCode,
        int sourceSchemaVersion) {
}

final class OrderMigration {
    static OrderV2 migrateV1(
            LegacyOrderV1 source,
            String legacyCurrencyCode) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(legacyCurrencyCode, "legacyCurrencyCode");

        if (source.id() == null || source.id().isBlank()) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
        if (source.amountMinor() < 0) {
            throw new IllegalArgumentException("Amount âm không được hỗ trợ");
        }

        String currency = Currency.getInstance(legacyCurrencyCode).getCurrencyCode();

        return new OrderV2(
                source.id(),
                source.amountMinor(),
                currency,
                1);
    }
}
~~~

Hàm này thuần: cùng input và currency provenance sẽ tạo cùng output, không đọc clock, filesystem hoặc biến môi trường.

Trong hệ thống thực tế, cần xác minh amountMinor thực sự dùng minor unit của currency tương ứng. Không phải mọi currency đều có hai chữ số thập phân. Nếu dữ liệu lịch sử dùng một quy ước khác, migration phải chuyển đổi theo quy tắc của source version, không dựa vào giả định phổ biến.

Ví dụ test JUnit 5 cho hàm chuyển đổi thuần:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class OrderMigrationTest {
    @Test
    void preservesMinorAmountAndUsesTrustedCurrency() {
        LegacyOrderV1 source = new LegacyOrderV1("order-7", 1250);

        OrderV2 first = OrderMigration.migrateV1(source, "USD");
        OrderV2 second = OrderMigration.migrateV1(source, "USD");

        assertEquals(new OrderV2("order-7", 1250, "USD", 1), first);
        assertEquals(first, second);
    }

    @Test
    void rejectsUnknownCurrencyInsteadOfGuessing() {
        LegacyOrderV1 source = new LegacyOrderV1("order-7", 1250);

        assertThrows(IllegalArgumentException.class,
                () -> OrderMigration.migrateV1(source, "UNKNOWN"));
    }
}
~~~

Test này chứng minh transform giữ nguyên minor-unit và không tự đoán currency. Golden fixture test ở cấp file vẫn cần kiểm tra parser, encoding, header và kết quả của toàn bộ record; unit test hàm transform không thay thế được integration test đó.

## 11. Kiểm tra invariant trước và sau migration

Migration đúng phải bảo toàn các thuộc tính nghiệp vụ được định nghĩa trước.

Ví dụ với order store:

| Invariant | Trước migration | Sau migration |
| --- | --- | --- |
| Số order hợp lệ | N | N |
| Tập order ID | IDs nguồn | IDs đích bằng nhau |
| Tổng amount theo currency | Tổng nguồn | Tổng đích tương đương |
| Sequence | Không trùng, đúng thứ tự | Giữ quy tắc sequence |
| Trạng thái order | Theo source semantics | Không tự thay đổi |
| Tham chiếu khách hàng | Không orphan | Không orphan |
| Checksum record | Hợp lệ theo format cũ | Hợp lệ theo format mới |

Không so sánh tổng amount giữa nhiều currency như một con số duy nhất. Phải nhóm theo currency hoặc chuyển đổi theo một tỷ giá có provenance nếu nghiệp vụ yêu cầu.

Với dữ liệu thời gian, cần kiểm tra Instant và timezone semantics. Với số đo, kiểm tra unit và precision. Với ID, kiểm tra uniqueness và quan hệ tham chiếu.

## 12. Kiểm thử migration theo tính idempotent

Migration idempotent có thể được chạy lại sau retry mà không tạo kết quả sai hoặc nhân đôi dữ liệu.

Có hai cách thường dùng:

- Transform thuần tạo target mới từ source bất biến.
- Migration runner lưu trạng thái/checkpoint và nhận diện output đã commit.

Không dựa vào tên file tạm để suy ra migration đã hoàn tất. Phải xác minh generation, manifest, input digest và migration ID.

Test idempotence:

1. Chạy migration lần đầu từ fixture.
2. Lưu digest và inventory của output.
3. Chạy lại theo cùng migration ID và source generation.
4. Xác minh runner nhận ra kết quả đã commit hoặc tạo output tương đương theo contract.
5. Đảm bảo không có record duplicate, sequence nhảy hoặc generation bị publish hai lần.

Nếu migration không idempotent, runner phải có transaction boundary và trạng thái tiến độ đủ để resume chính xác.

## 13. Migration chain và nâng cấp nhiều phiên bản

Một hệ thống có thể hỗ trợ nhiều đường nâng cấp:

~~~text
format v1 -> format v2 -> format v3 -> format v4
                 |
                 +----> v3 -> v4

schema v1 -> schema v2 -> schema v3
~~~

Có thể chỉ hỗ trợ nâng cấp tuần tự, hoặc có direct migration từ một số phiên bản cũ. Chính sách cần rõ:

- Phiên bản cũ nhất còn được hỗ trợ.
- Có bắt buộc chạy từng bước không.
- Có thể bỏ qua version trung gian không.
- Migration nào irreversible.
- Có cần ứng dụng trung gian để đọc format cũ không.
- Khi một bước thất bại, giữ lại generation nào.

Không tự chọn đường migration ngắn nhất chỉ vì có hàm chuyển đổi trực tiếp. Đường đó phải có fixture, invariant và recovery test riêng.

## 14. Kiểm thử reader/writer compatibility

Kiểm thử riêng parser mới chưa đủ. Cần chạy matrix reader/writer:

| Writer tạo dữ liệu | Reader kiểm tra | Kỳ vọng |
| --- | --- | --- |
| v1 | v1 | Đọc đúng dữ liệu gốc |
| v1 | v2 | Reader mới hỗ trợ dữ liệu cũ |
| v2 | v2 | Đọc đúng dữ liệu mới |
| v2 | v1 | Chỉ pass nếu contract cho phép backward reader |
| v3 | v2 | Chỉ pass nếu format vẫn tương thích |
| Unknown future | v2 | Từ chối có kiểm soát, không parse đoán |

Nếu v2 writer thêm field optional, v1 reader chỉ có thể bỏ qua khi parser cũ được thiết kế tolerant. Nếu header version đổi và reader cũ không hiểu, rolling deployment phải chờ reader cũ rời hệ thống trước khi ghi format mới.

## 15. Rolling deployment và mixed-version process

Trong rolling deployment, có thể đồng thời tồn tại process phiên bản cũ và mới. Chúng có thể cùng đọc hoặc ghi data root.

Một trình tự an toàn:

1. Kiểm tra tất cả reader cũ có hiểu format mở rộng hay không.
2. Deploy phiên bản mới ở chế độ đọc cả format cũ và mới.
3. Giữ writer ở format tương thích trong khi process cũ còn hoạt động.
4. Chuyển traffic và xác minh không còn reader cũ.
5. Chạy migration hoặc chuyển writer sang format mới.
6. Theo dõi lỗi đọc, số record còn format cũ và write compatibility.
7. Chỉ loại bỏ reader cũ sau khi dữ liệu và backup đã được xử lý.

Không chạy hai migration writer đồng thời nếu chưa có lock/lease và protocol điều phối. Một process mới không được publish format mà process cũ đang chạy không thể đọc.

## 16. Dual-read và dual-write cần kiểm soát

**Dual-read:** reader hỗ trợ format cũ và mới trong giai đoạn chuyển đổi. Cần metric để biết còn bao nhiêu dữ liệu cũ và test cả hai đường.

**Dual-write:** writer ghi đồng thời representation cũ và mới. Cách này giúp tương thích tạm thời nhưng tạo nguy cơ hai bản không đồng bộ nếu crash giữa hai lần ghi.

Nếu cần dual-write, dùng một commit protocol chung, transaction log hoặc outbox/manifest để cả hai representation có cùng commit identity. Không thực hiện hai write độc lập rồi giả định chúng luôn cùng thành công.

Khi đã chuyển xong, cần một điều kiện kết thúc rõ ràng để tắt đường ghi cũ; nếu không, hệ thống sẽ duy trì hai format vô thời hạn.

## 17. Migration runner và migration ledger

Migration runner nên quản lý trạng thái theo migration ID và source generation.

Một ledger có thể lưu:

| Trường | Mục đích |
| --- | --- |
| migrationId | Định danh migration bất biến |
| fromVersion/toVersion | Version nguồn và đích |
| sourceGeneration | Generation đầu vào |
| targetGeneration | Generation staging/đích |
| inputDigest | Xác định input đã xử lý |
| outputDigest | Xác định kết quả |
| status | STARTED, VALIDATED, PUBLISHED, FAILED |
| checkpoint | Tiến độ record/segment |
| startedAt/completedAt | Audit và đo thời gian |
| runnerVersion | Phiên bản code migration |

Ledger phải được bảo vệ và nhất quán với publish protocol. Nếu ledger báo PUBLISHED nhưng manifest chưa trỏ tới target, recovery phải reconcile thay vì tin một field đơn lẻ.

Manifest/current pointer là nguồn sự thật về generation đang hoạt động; ledger giải thích migration đã diễn ra như thế nào.

## 18. Khóa migration giữa nhiều process

Hai instance cùng chạy migration có thể tạo hai generation hoặc ghi đè trạng thái nhau.

Cần:

- Lock file ổn định hoặc lease store dùng chung.
- FileLock nếu mọi process trên filesystem hỗ trợ và tuân thủ protocol.
- Lock timeout và owner identity.
- Lease expiry/fencing token nếu dùng distributed lease.
- Kiểm tra generation nguồn chưa đổi trước publish.
- Một writer publish duy nhất cho mỗi store.

Không chỉ dùng synchronized hoặc ReentrantLock vì chúng chỉ điều phối thread trong một JVM. FileLock là advisory và hành vi phụ thuộc filesystem; trên network filesystem cần kiểm tra semantics thực tế.

Nếu không lấy được lock, runner phải dừng trước khi ghi target generation hoặc đánh dấu migration đang được process khác sở hữu.

## 19. Publish generation mới theo kiểu copy-on-write

Đối với file store, chiến lược an toàn là giữ source generation bất biến và ghi target generation riêng.

~~~text
generation-41/  <- source bất biến
      |
      v
migration runner
      |
      v
generation-42.tmp/
  segments/
  indexes/
  manifest.tmp
      |
      v
validate + force
      |
      v
publish manifest/current pointer
      |
      v
generation-42/  <- active
~~~

Quy trình tổng quát:

1. Pin source generation.
2. Tạo target staging generation mới.
3. Đọc, validate và transform từng record.
4. Ghi segment/index đích.
5. Force file theo durability policy.
6. Kiểm tra count, sequence, checksum và invariant.
7. Ghi manifest đích và force.
8. Publish current pointer/manifest bằng atomic move khi provider hỗ trợ.
9. Xác minh generation mới có thể mở.
10. Giữ source generation trong rollback window.

Atomic move của manifest không tự force nội dung các file target. Cần force data trước khi publish. Durability của directory entry và atomic move phụ thuộc filesystem/provider; kiểm thử trên nền tảng triển khai và dùng cơ chế đồng bộ phù hợp.

## 20. Kiểm thử crash tại từng điểm migration

Không chỉ test happy path. Cần tiêm lỗi tại từng ranh giới:

| Điểm lỗi | Trạng thái mong đợi sau restart |
| --- | --- |
| Trước khi tạo staging | Source generation vẫn active |
| Đang transform record | Source vẫn active; staging có thể dọn hoặc resume |
| Sau khi ghi một segment | Segment dở không được manifest active tham chiếu |
| Sau force data, trước manifest | Target là orphan staging, source vẫn active |
| Sau force manifest, trước publish | Source vẫn active; target có thể xác minh lại |
| Trong atomic publish | Recovery chọn một manifest hợp lệ theo filesystem contract |
| Sau publish, trước cập nhật ledger | Reconcile ledger với current manifest |
| Sau publish, trước ACK | Retry nhận ra target đã commit, không publish trùng |
| Trong cleanup source cũ | Target vẫn active; source còn hoặc đã hết retention theo policy |

Fault injection có thể dừng process, ném IOException, giả lập hết dung lượng hoặc làm KMS/volume tạm thời không khả dụng. Power-loss semantics cần test trên filesystem và thiết bị phù hợp; kill -9 chỉ mô phỏng process crash.

## 21. Kiểm thử rollback và forward recovery

Rollback ứng dụng không đồng nghĩa rollback dữ liệu.

Các trường hợp:

- Chưa publish generation mới: bỏ staging và chạy lại migration.
- Đã publish nhưng chưa có write mới: có thể chuyển pointer về source nếu protocol cho phép.
- Đã có write mới trên generation đích: source cũ đã stale; rollback pointer có thể làm mất write.
- Migration irreversible: cần forward fix hoặc restore từ backup, không giả định có reverse transform chính xác.

Ưu tiên giữ source generation bất biến trong rollback window. Nếu ứng dụng mới đã nhận write, cần đảm bảo writer vẫn ghi một representation cũ tương thích hoặc có log đủ để replay các write đó vào generation rollback.

Mỗi migration specification phải ghi rõ rollback condition, data-loss risk và cách forward recovery.

## 22. Kiểm thử dữ liệu bị lỗi hoặc không đầy đủ

Migration phải xử lý dữ liệu cũ không hoàn hảo:

- Header thiếu hoặc sai magic.
- Format version không hỗ trợ.
- Record length lớn hơn giới hạn.
- Checksum mismatch.
- Payload bị cắt.
- Encoding sai.
- Duplicate primary key.
- Reference tới record không tồn tại.
- Enum value mới mà code cũ không hiểu.
- Field bắt buộc bị thiếu.

Không allocate buffer theo length chưa kiểm tra. Giới hạn record size, total object count, nesting depth và decompressed size để tránh memory exhaustion.

Policy cần xác định lỗi nào làm hủy toàn generation, lỗi nào có thể quarantine từng record và cách báo cáo record bị bỏ qua. Không âm thầm bỏ record rồi báo migration thành công.

## 23. Kiểm thử migration lặp lại và phục hồi checkpoint

Với store lớn, migration có thể chạy hàng giờ. Cần checkpoint có thể phục hồi:

- Source generation và digest.
- Migration ID và code version.
- Segment/record sequence cuối đã xử lý.
- Target segment đã force.
- Output digest theo batch.
- Trạng thái publish.

Khi resume, xác minh checkpoint và output đã ghi. Không chỉ tin offset cuối trong file tạm vì crash có thể xảy ra trước khi dữ liệu được force.

Test các tình huống: crash trước checkpoint, sau checkpoint, checkpoint bị truncate, output bị sửa và retry cùng migration ID nhưng source generation khác.

Nếu source generation đổi, runner phải từ chối resume trên source mới bằng checkpoint cũ.

## 24. Kiểm thử hiệu năng và quy mô migration

Migration có thể đọc/ghi toàn bộ data root và cạnh tranh với workload bình thường.

Đo:

- Record/second và byte/second.
- CPU parse/transform/encode.
- Heap, allocation và GC pause.
- I/O throughput và latency.
- Số file/segment được tạo.
- Thời gian checksum và index rebuild.
- Lock wait và writer pause.
- Kích thước staging cần thiết.
- Thời gian rollback/restore.

Dùng fixture có kích thước gần production và phân bố record thực tế. Dataset nhỏ có thể không bộc lộ vấn đề về heap, file descriptor, inode, fragmentation hoặc thời gian publish.

Đặt giới hạn batch size và backpressure. Không để migration chiếm hết I/O khiến ứng dụng đang phục vụ bị timeout.

## 25. Kiểm thử tương thích backup và restore qua migration

Backup cũ có thể được khôi phục vào phiên bản mới, nhưng cũng cần biết có thể phục hồi về phiên bản cũ hay không.

Các test cần có:

1. Restore backup format cũ bằng reader mới.
2. Chạy migration trên bản restore cô lập.
3. Xác minh generation đích và invariant.
4. Restore backup cũ vào release cũ nếu rollback yêu cầu.
5. Xác minh key version và encryption metadata còn dùng được.
6. Kiểm tra backup tạo trước migration vẫn giữ nguyên.
7. Kiểm tra backup tạo sau migration chứa manifest và format version mới.
8. Kiểm tra WAL replay có thể tiếp tục qua ranh giới migration nếu thiết kế hỗ trợ.

Không cập nhật hoặc ghi đè backup gốc trong lúc thử migration. Giữ bản backup bất biến để test có thể chạy lặp lại.

## 26. Kiểm thử tự động trong CI/CD

Một pipeline có thể chạy các lớp test:

~~~text
Compile
  |
  v
Unit tests cho transform
  |
  v
Golden fixtures của format cũ
  |
  v
Reader/writer compatibility matrix
  |
  v
Migration integration tests
  |
  v
Crash/fault injection
  |
  v
Backup + restore compatibility
  |
  v
Performance smoke test
  |
  v
Release gate
~~~

Mỗi release cần chạy fixture của tất cả format còn được hỗ trợ. Không xóa fixture lịch sử chỉ vì code parser cũ đã bị loại bỏ; fixture là bằng chứng tương thích.

Các test tốn thời gian có thể chạy theo lịch hoặc trước release lớn, nhưng migration release gate phải có tối thiểu golden, invariant, idempotence và crash boundary phù hợp với mức rủi ro.

## 27. Quan sát migration trong môi trường thật

Migration cần metrics và audit để biết dữ liệu đang ở trạng thái nào:

| Metric | Ý nghĩa |
| --- | --- |
| migration_runs_total | Số lần chạy theo migration ID |
| migration_records_scanned | Số record đã đọc |
| migration_records_written | Số record đã chuyển đổi |
| migration_records_quarantined | Số record bị cách ly |
| migration_bytes_read/written | Lưu lượng I/O |
| migration_duration_seconds | Thời gian chạy |
| migration_source_generation | Generation nguồn |
| migration_target_generation | Generation đích |
| migration_last_sequence | Tiến độ đã xác minh |
| migration_validation_failures | Lỗi invariant/checksum |
| migration_lock_wait_seconds | Thời gian chờ lock |
| migration_publish_total | Số lần publish |
| migration_rollback_total | Số lần rollback |

Log cần có migration ID, source/target generation, segment và sequence để điều tra. Không log payload nhạy cảm hoặc khóa mã hóa.

Metric số record còn ở format cũ giúp biết khi nào có thể contract và loại bỏ reader cũ.

## 28. Quy trình triển khai migration có kiểm soát

Một quy trình release:

1. Liệt kê format/schema version còn tồn tại.
2. Chọn source generation và backup recovery point.
3. Kiểm tra compatibility matrix với tất cả reader/writer đang chạy.
4. Chạy migration thử trên bản copy của dữ liệu lịch sử.
5. So sánh golden output, record count và invariant.
6. Đo thời gian, dung lượng staging và RPO/RTO.
7. Deploy reader tương thích trước.
8. Lấy migration lock và pin source generation.
9. Chạy migration vào target generation riêng.
10. Validate, force và publish.
11. Mở store bằng phiên bản ứng dụng đích.
12. Theo dõi lỗi đọc/ghi và record còn format cũ.
13. Giữ source generation và backup trong rollback window.
14. Chỉ contract sau khi hết consumer cũ và restore path đã được kiểm chứng.

Nếu validation thất bại, không publish target generation. Ghi lại failure report và giữ source làm trạng thái active.

## 29. Runbook khi migration thất bại

Runbook nên chỉ rõ:

- Cách xác định migration ID và source generation.
- Cách kiểm tra process owner/lock.
- Cách phân biệt staging, validated và published generation.
- Cách kiểm tra manifest/current pointer.
- Cách xác minh input/output digest.
- Cách resume từ checkpoint.
- Khi nào phải bỏ staging và chạy lại.
- Khi nào được phép rollback pointer.
- Khi nào bắt buộc forward recovery.
- Cách giữ nguyên backup và bằng chứng.
- Cách khởi động lại reader tương thích.

Không xóa staging hoặc source generation theo phỏng đoán. Trước cleanup phải xác minh manifest và migration ledger để tránh xóa target đã publish nhưng ledger chưa cập nhật.

## 30. Checklist trước khi phát hành migration

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| App version và data format version đã tách chưa? | Header/manifest có version rõ |
| Phiên bản cũ nhất được hỗ trợ là gì? | Compatibility policy |
| Có fixture từ release cũ không? | Golden test đã review |
| Transform có xác định và idempotent không? | Unit và retry test |
| Invariant có được định nghĩa không? | Validator trước/sau |
| Reader/writer matrix đã chạy chưa? | Kết quả từng cặp version |
| Rolling deployment có mixed process không? | Compatibility test |
| Migration có lock và checkpoint không? | Concurrent/crash test |
| Target generation có tách biệt không? | Copy-on-write staging |
| Publish có commit protocol không? | Force, manifest và atomic publish |
| Crash ở từng ranh giới đã thử chưa? | Fault-injection report |
| Rollback và forward recovery đã rõ chưa? | Runbook và recovery test |
| Backup cũ có restore được không? | Restore drill |
| Có đo hiệu năng trên dữ liệu lớn không? | Benchmark và resource budget |
| Có metrics và audit không? | Dashboard/log evidence |
| Đã xác định điều kiện contract chưa? | Không còn consumer format cũ |

Kiểm thử migration phải chứng minh phiên bản mới hiểu đúng dữ liệu lịch sử và quá trình chuyển đổi bảo toàn ý nghĩa nghiệp vụ. Fixture từ release cũ, compatibility matrix, invariant, idempotence, crash injection và restore test tạo bằng chứng ở nhiều lớp. Khi migration ghi vào generation riêng, publish sau khi xác minh và giữ source trong rollback window, ứng dụng có thể nâng cấp dữ liệu có kiểm soát mà vẫn có đường phục hồi khi phiên bản mới gặp lỗi.
