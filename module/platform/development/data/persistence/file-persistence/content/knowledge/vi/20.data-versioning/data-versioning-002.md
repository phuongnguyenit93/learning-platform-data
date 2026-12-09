# Phân biệt tương thích khi đọc và tương thích khi ghi

Tương thích khi đọc và tương thích khi ghi là hai hợp đồng riêng. Reader cần hiểu đúng dữ liệu cũ; writer cần tạo dữ liệu mà mọi reader còn hoạt động có thể xử lý an toàn. Khi đọc-sửa-ghi, writer còn phải bảo toàn field mà nó chưa hiểu hoặc từ chối cập nhật.

## 1. Hai câu hỏi độc lập

Hãy tách hai tình huống:

- Reader mở một record đã tồn tại: nó có hiểu cấu trúc byte và ý nghĩa dữ liệu không?
- Writer tạo hoặc cập nhật record: những reader đang hoạt động có thể đọc đúng kết quả đó không?

Một parser có thể đọc được record mà không hiểu hết semantics. Ví dụ reader cũ bỏ qua field `taxMode` mới; nó vẫn parse thành công nhưng có thể tính tổng tiền sai nếu field đó làm thay đổi cách diễn giải `total`. Do đó, “không ném exception” không đồng nghĩa với “tương thích”.

Tương tự, writer có thể serialize một record hợp lệ theo schema mới nhưng phá vỡ khả năng rollback về ứng dụng cũ. Writer cần biết tập reader nào còn có thể đọc dữ liệu vừa ghi.

## 2. Ma trận reader và writer

Giả sử hệ thống có dữ liệu schema v1 và v2, cùng ứng dụng cũ và mới:

| Tình huống | Câu hỏi | Tên gọi thường dùng |
|---|---|---|
| Reader mới đọc dữ liệu cũ | Ứng dụng mới có hiểu record v1 không? | Backward read compatibility |
| Reader cũ đọc dữ liệu mới | Ứng dụng cũ có hiểu record v2 không? | Forward read compatibility |
| Writer mới ghi khi reader cũ vẫn chạy | Record mới có nằm trong khả năng của mọi reader đang hoạt động không? | Write compatibility với reader fleet |
| Writer cũ đọc-sửa-ghi record mới | Field chưa biết có được giữ nguyên không? | Unknown-field/write-back preservation |

Các thuật ngữ có thể khác nhau giữa tổ chức. Vì vậy, tài liệu giao thức nên mô tả cụ thể cặp writer/reader và hành vi mong đợi, thay vì chỉ ghi một nhãn “backward compatible”.

Ví dụ ma trận:

| Reader / dữ liệu | Record v1 | Record v2 |
|---|---:|---:|
| Reader v1 | Đọc được | Có thể đọc nếu v2 chỉ thêm field tùy chọn và reader bỏ qua an toàn |
| Reader v2 | Đọc được nếu hỗ trợ v1 | Đọc được |

Ma trận trên chỉ đúng nếu thay đổi v2 thực sự tương thích. Nếu v2 đổi đơn vị đo, thay đổi ý nghĩa field cũ hoặc thêm enum value mà reader v1 xử lý sai, parser vẫn có thể chạy nhưng kết quả nghiệp vụ không còn đúng.

## 3. Tương thích khi đọc

Reader compatibility là khả năng đọc và diễn giải dữ liệu theo một schema/format version xác định. Cần kiểm tra ít nhất ba lớp:

1. **Byte compatibility:** parser có hiểu framing, byte order, encoding và layout không?
2. **Schema compatibility:** field, type, required/optional, default và enum có được xử lý đúng không?
3. **Semantic compatibility:** reader có giữ đúng ý nghĩa nghiệp vụ của dữ liệu không?

Ví dụ, một field `amount` được lưu bằng số nguyên cents. Phiên bản mới đổi sang số thập phân theo đơn vị currency nhưng vẫn giữ tên field. Parser có thể đọc được số, nhưng diễn giải sai 100 lần. Đây là semantic incompatibility dù cấu trúc byte không thay đổi.

Reader nên từ chối rõ ràng format version không hỗ trợ. Nếu schema version mới hơn nhưng được thiết kế để mở rộng an toàn, reader có thể bỏ qua field tùy chọn chưa biết; tuy nhiên, phải giữ nguyên unknown field nếu record có thể được ghi lại.

## 4. Tương thích khi ghi

Writer compatibility có hai khía cạnh cần đánh giá riêng.

**Khả năng phát ra dữ liệu được reader chấp nhận:** writer mới không được ghi schema hoặc feature mà một reader đang hoạt động không hiểu, trừ khi reader đó đã được loại khỏi traffic và không còn đọc kho dữ liệu.

**Khả năng bảo toàn dữ liệu khi cập nhật:** writer cũ không được làm mất field mới chỉ vì parser của nó không hiểu field đó. Nếu không thể bảo toàn unknown field, writer phải từ chối cập nhật record đó hoặc dùng một cơ chế lưu phần mở rộng riêng.

Ví dụ: reader v1 có thể đọc record v2 vì v2 thêm field tùy chọn `displayLabel`. Nhưng nếu reader v1 thay đổi `email` rồi serialize lại chỉ các field mà nó biết, `displayLabel` sẽ biến mất. Việc đọc ban đầu thành công không chứng minh thao tác ghi lại an toàn.

Một hệ thống có thể cho phép reader cũ truy vấn record mới nhưng cấm reader cũ cập nhật record mới. Đây là policy hợp lệ nếu được triển khai rõ ràng ở write path.

## 5. Phân biệt các loại version

Không dùng một số version duy nhất cho mọi mục đích. Một kho dữ liệu có thể cần:

| Version | Phạm vi | Dùng để |
|---|---|---|
| Envelope/format version | Cách byte được đóng khung | Chọn parser header và record framing |
| Schema version | Cấu trúc và semantics của payload | Chọn decoder/migration schema |
| Writer version | Phiên bản chương trình đã tạo record | Chẩn đoán và audit nguồn tạo |
| Minimum reader version | Mức reader tối thiểu cần có để hiểu record | Chặn reader quá cũ |
| Record revision | Phiên bản cập nhật của một entity | Optimistic concurrency và phát hiện lost update |
| Store generation | Phiên bản snapshot/index toàn kho | Snapshot, publish và recovery |

`writerVersion` không thay thế `schemaVersion`. Một binary mới có thể tiếp tục ghi schema cũ để tương thích với reader đang chạy. Ngược lại, một binary cũ có thể được cấu hình đọc record schema mới nếu nó có decoder phù hợp.

`recordRevision` cũng không phải schema version. Khi nội dung một khách hàng đổi email, record revision tăng nhưng schema version có thể vẫn giữ nguyên.

Không so sánh version bằng phép lớn/nhỏ một cách máy móc nếu schema có các nhánh hoặc feature set khác nhau. `minimumReaderVersion` chỉ có ý nghĩa khi tổ chức định nghĩa một thứ tự version đơn điệu; với schema phân nhánh, capability/feature set hoặc danh sách schema ID được hỗ trợ chính xác sẽ an toàn hơn.

## 6. Đặt version trong record envelope

Một record có thể bắt đầu bằng header cố định:

| Trường | Ví dụ kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện định dạng |
| Envelope version | 2 byte | Phiên bản framing/header |
| Flags | 2 byte | Cờ định dạng |
| Schema version | 4 byte | Phiên bản payload |
| Minimum reader version | 4 byte | Reader version tối thiểu theo policy |
| Payload length | 4 byte | Độ dài payload theo byte |
| Record revision | 8 byte | Revision của entity |
| Payload | Biến đổi | Dữ liệu nghiệp vụ |
| Checksum | 4 byte hoặc lớn hơn | Phát hiện lỗi byte |

Header phải có byte order được quy định rõ. Reader kiểm tra magic, envelope version và payload length trước khi cấp phát buffer. Sau đó nó dùng schema version để chọn decoder tương ứng.

Không đặt schema version chỉ trong tên file. Segment có thể chứa nhiều record được ghi ở các thời điểm khác nhau; version cần được gắn với từng record hoặc một manifest có ràng buộc rõ rằng mọi record trong segment cùng schema.

## 7. Reader dispatch theo schema version

Không nên parse mọi payload bằng class mới nhất rồi hy vọng field cũ tự khớp. Hãy dispatch theo version và chuyển về một mô hình domain chuẩn:

```java
import java.io.IOException;

record Customer(String id, String email, String displayName) {}

final class CustomerDecoder {
    static Customer decode(int schemaVersion, byte[] payload)
            throws IOException {
        return switch (schemaVersion) {
            case 1 -> decodeV1(payload);
            case 2 -> decodeV2(payload);
            default -> throw new IOException(
                "Unsupported customer schema version: " + schemaVersion);
        };
    }

    private static Customer decodeV1(byte[] payload) throws IOException {
        CustomerV1 old = CustomerV1Codec.decode(payload);
        return new Customer(old.id(), old.email(), old.id());
    }

    private static Customer decodeV2(byte[] payload) throws IOException {
        CustomerV2 current = CustomerV2Codec.decode(payload);
        return new Customer(
            current.id(), current.email(), current.displayName());
    }
}
```

`CustomerV1Codec` và `CustomerV2Codec` là codec cụ thể của ứng dụng. Điểm quan trọng là reader có một nhánh giải mã rõ cho từng version được hỗ trợ, sau đó chuyển thành domain model dùng trong logic nghiệp vụ.

Default value khi đọc v1 phải phản ánh đúng semantics. Ví dụ dùng ID làm display name chỉ phù hợp nếu đó là fallback được nghiệp vụ chấp nhận. Không tự tạo giá trị mặc định tùy tiện chỉ để decoder không lỗi.

## 8. Kiểm tra khả năng ghi với tập reader đang hoạt động

Trước khi writer phát hành record có schema/feature mới, cần biết những reader nào có thể truy cập dữ liệu đó. Có thể biểu diễn capability của reader và yêu cầu của writer:

```java
import java.io.IOException;
import java.util.Collection;
import java.util.Set;

record ReaderCapabilities(
        String readerId,
        Set<Integer> readableSchemas,
        Set<String> supportedFeatures) {}

record WriteProfile(
        int schemaVersion,
        Set<String> requiredFeatures) {}

static void ensureWritableForAllReaders(
        WriteProfile write,
        Collection<ReaderCapabilities> readers) throws IOException {
    if (readers.isEmpty()) {
        throw new IOException("Reader capability set is unknown or empty");
    }
    for (ReaderCapabilities reader : readers) {
        if (!reader.readableSchemas().contains(write.schemaVersion())) {
            throw new IOException(
                "Reader " + reader.readerId()
                    + " cannot read schema " + write.schemaVersion());
        }
        if (!reader.supportedFeatures().containsAll(write.requiredFeatures())) {
            throw new IOException(
                "Reader " + reader.readerId()
                    + " lacks required write features");
        }
    }
}
```

Đây là ví dụ policy đơn giản. Trong hệ thống thực tế, reader fleet có thể được xác định qua deployment registry, lease, shard ownership hoặc cấu hình phát hành. Không nên chỉ dựa vào heartbeat gần nhất nếu một tiến trình cũ vẫn có quyền mở kho dữ liệu.

Tập reader phải bao gồm worker nền, tác vụ batch, công cụ restore và tiến trình quản trị còn quyền đọc kho. Nếu một process cũ đã ngừng heartbeat nhưng vẫn có thể khởi động lại với quyền truy cập dữ liệu, phải thu hồi quyền hoặc chờ lease hết hạn trước khi loại nó khỏi capability set.

Nếu không thể xác định đầy đủ reader có thể truy cập dữ liệu, hãy dùng schema tương thích với reader cũ nhất còn được phép chạy hoặc tạm chặn write feature mới. Không thể chứng minh tương thích với một tập reader chưa biết.

## 9. Feature bắt buộc và field tùy chọn

Không phải mọi field mới đều yêu cầu reader mới:

- **Field tùy chọn, chỉ phục vụ hiển thị:** reader cũ có thể bỏ qua nếu điều đó không đổi logic nghiệp vụ.
- **Field bắt buộc để tính toán:** reader không hỗ trợ phải từ chối record hoặc không được nhận traffic cho dữ liệu đó.
- **Enum value mới:** reader cũ cần có nhánh unknown value an toàn; nếu không, phải nâng reader trước khi writer phát value mới.
- **Feature thay đổi semantics field cũ:** cần version/feature flag riêng; thêm field mới không tự làm thay đổi semantics cũ an toàn.

Manifest hoặc record header có thể chứa danh sách required feature. Reader chỉ xử lý record nếu hỗ trợ mọi feature bắt buộc. Feature tùy chọn có thể được bỏ qua nhưng vẫn phải được bảo toàn khi ghi lại nếu writer không hiểu nó.

## 10. Unknown-field preservation khi đọc-sửa-ghi

Một codec có khả năng forward read thường bỏ qua field không biết. Điều đó phù hợp với đọc chỉ xem, nhưng nguy hiểm với read-modify-write.

Có ba cách xử lý:

1. **Giữ raw unknown fields:** parser lưu byte/field chưa biết và serializer ghi chúng lại không đổi.
2. **Từ chối write:** nếu record có field không biết và codec không bảo toàn được, cho phép read-only nhưng không cho update.
3. **Dùng extension area riêng:** giữ phần mở rộng dưới dạng blob hoặc TLV mà phiên bản cũ không diễn giải nhưng vẫn sao chép nguyên vẹn.

Ví dụ record TLV (type-length-value):

```text
| Type | Length | Value |
|------|--------|-------|
| 01   | 04     | customer id |
| 02   | 12     | email bytes |
| 21   | 08     | field mới mà reader cũ chưa biết |
```

Reader cũ có thể bỏ qua type 21 khi hiển thị. Nếu cập nhật email, nó phải giữ nguyên toàn bộ TLV type 21. Nếu serializer chỉ phát lại type 01 và 02, dữ liệu mở rộng bị mất dù thao tác đọc và ghi đều không báo lỗi.

Đối với JSON, một cách làm tương tự là giữ cây object hoặc map field chưa biết và merge lại khi serialize. Chỉ giữ những field cần thiết để round-trip; không sao chép unknown field một cách mù quáng nếu field đó có thể chứa dữ liệu độc hại hoặc vi phạm policy.

## 11. Những thay đổi schema thường gặp

| Thay đổi | Rủi ro tương thích | Hướng xử lý |
|---|---|---|
| Thêm field optional có default an toàn | Thường dễ tương thích | Reader cũ bỏ qua; writer cũ không xóa field khi rewrite |
| Thêm field required | Reader cũ không có giá trị | Nâng reader trước hoặc dùng feature gate |
| Xóa field | Reader mới có thể không cần; reader cũ vẫn kỳ vọng | Ngừng đọc/ghi field qua các giai đoạn, giữ dữ liệu trong thời gian rollback |
| Đổi tên field | Có thể giống xóa + thêm | Hỗ trợ alias/migration, không đổi tên đột ngột |
| Đổi type | Có thể parse sai hoặc mất độ chính xác | Thêm field mới, chuyển đổi có version |
| Đổi đơn vị/semantics | Parser có thể vẫn thành công nhưng dữ liệu sai | Đổi tên/version semantics, migrate và validate |
| Thêm enum value | Reader cũ có thể throw hoặc chọn nhánh sai | Unknown enum handling hoặc nâng reader trước |
| Đổi key normalization | Index và uniqueness có thể thay đổi | Version hóa canonicalization và rebuild index có kiểm soát |
| Đổi charset/byte order | Reader có thể đọc sai byte | Tăng envelope/format version và có decoder riêng |

Một thay đổi “additive” chỉ an toàn nếu field mới thực sự optional đối với reader cũ và không làm thay đổi cách diễn giải field đã tồn tại.

## 12. Default value không phải lúc nào cũng an toàn

Khi reader cũ gặp field mới không có trong record, nó có thể gán default. Default cần được chọn theo semantics:

- `0` có thể có nghĩa là không có tiền, nhưng cũng có thể là số tiền bằng không.
- `false` có thể có nghĩa là chưa bật, nhưng cũng có thể làm thay đổi quyền truy cập.
- `null` có thể biểu thị không biết, không áp dụng hoặc chưa được thiết lập.
- Chuỗi rỗng có thể khác với field bị thiếu.

Đừng dùng một default duy nhất cho cả field vắng mặt và field được ghi rõ là null. Nếu hai trạng thái có ý nghĩa khác nhau, format phải giữ được sự phân biệt đó.

Với field có ảnh hưởng đến bảo mật, quyền, trạng thái thanh toán hoặc dữ liệu pháp lý, không dùng default permissive. Reader không hiểu field cần fail closed hoặc từ chối xử lý record.

## 13. Thay đổi enum và giá trị chưa biết

Reader cũ thường xử lý enum bằng switch:

```java
enum PaymentState {
    PENDING,
    PAID,
    CANCELLED
}

static PaymentState parseState(String raw) {
    try {
        return PaymentState.valueOf(raw);
    } catch (IllegalArgumentException unknown) {
        throw new IllegalArgumentException(
            "Unsupported payment state: " + raw, unknown);
    }
}
```

Khi writer mới thêm `REFUNDED`, parser trên sẽ thất bại. Đây có thể là hành vi đúng nếu reader cũ không thể xử lý trạng thái đó an toàn. Nếu reader cũ chỉ cần hiển thị hoặc giữ nguyên giá trị, mô hình có thể giữ raw string:

```java
record StoredPaymentState(String rawValue) {
    boolean isKnown() {
        return switch (rawValue) {
            case "PENDING", "PAID", "CANCELLED", "REFUNDED" -> true;
            default -> false;
        };
    }
}
```

Không tự ánh xạ mọi enum lạ thành một trạng thái quen thuộc như `PENDING`; làm vậy có thể biến một trạng thái đã hoàn tất thành trạng thái có thể xử lý lại. Với nghiệp vụ cần hành động theo enum, unknown value phải được cách ly hoặc trả lỗi rõ ràng.

## 14. Thay đổi type, đơn vị và semantics

Đổi type tại chỗ thường khó tương thích:

- `int` sang `long`: reader cũ có thể overflow.
- `long` sang decimal: scale/rounding có thể khác.
- Timestamp local sang UTC: cùng giá trị số có thể mang nghĩa khác.
- Byte string sang UTF-8: length và offset thay đổi.
- ID số sang ID chuỗi: index ordering và canonicalization có thể đổi.

Chiến lược an toàn thường là thêm field mới, ghi rõ conversion rule và giữ field cũ trong giai đoạn chuyển đổi:

```text
schema v1: amountCents = 1250
schema v2: amount = 12.50, currency = "USD"
```

Migration chuyển đổi theo currency và scale được xác định; không chỉ đổi tên `amountCents` thành `amount`. Khi giá trị đã được chuyển, kiểm tra round-trip và invariant tổng tiền trước khi ngừng hỗ trợ schema cũ.

## 15. Rolling deployment: reader trước, writer sau

Trong triển khai nhiều instance, không thể giả định mọi tiến trình được nâng cấp cùng lúc. Một quy trình expand-migrate-contract giảm rủi ro:

```mermaid
flowchart TD
    A[Schema v1 đang hoạt động] --> B[Expand: thêm khả năng đọc v1 và v2]
    B --> C[Deploy reader mới tới toàn bộ instance]
    C --> D[Xác nhận không còn reader cũ]
    D --> E[Enable writer v2 sau feature gate]
    E --> F[Backfill/migrate dữ liệu v1 sang v2]
    F --> G[Verify counts, checksum và semantics]
    G --> H[Chuyển read path sang v2]
    H --> I[Contract: ngừng ghi v1 và loại decoder cũ khi hết retention]
```

Thứ tự quan trọng:

1. Reader mới phải đọc được cả schema cũ lẫn schema mới.
2. Triển khai reader mới đến tất cả process có thể truy cập kho.
3. Xác nhận không còn reader cũ, kể cả worker nền hoặc công cụ batch.
4. Bật writer mới bằng feature flag hoặc capability gate.
5. Backfill dữ liệu cũ theo batch có checkpoint.
6. Kiểm tra dữ liệu sau migration.
7. Chuyển read path sang schema mới.
8. Chỉ bỏ schema cũ sau khi hết nhu cầu rollback, backup retention và reader cũ.

Nếu writer v2 được bật trước bước 2, một instance v1 có thể đọc record v2 sai hoặc ghi đè làm mất field mới.

## 16. Rollback ứng dụng và rollback dữ liệu

Rollback binary không tự rollback schema đã ghi. Nếu writer mới đã phát record v2, ứng dụng cũ có thể không đọc được dù deployment rollback thành công.

Trước khi phát hành writer mới, xác định:

- Binary cũ có đọc được schema mới không?
- Nếu không, có thể tạm dừng writer mới và giữ dữ liệu mới cho reader mới không?
- Có cần dual format hoặc giữ field cũ trong một khoảng thời gian?
- Có backup/snapshot trước migration để phục hồi không?
- Rollback cần phục hồi dữ liệu hay chỉ rollback code?
- Giao dịch mới phát sinh sau snapshot có thể replay lại không?

Không xóa field cũ hoặc đổi semantics tại chỗ khi chưa qua giai đoạn rollback. Có thể duy trì schema v2 nhưng tiếp tục ghi subset tương thích v1 cho tới khi toàn bộ reader cũ được loại bỏ.

## 17. Các chiến lược migration

| Chiến lược | Cách làm | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| Read-time conversion | Đọc v1 rồi chuyển thành domain model mới trong RAM | Không cần rewrite toàn kho ngay | Reader phải giữ nhiều decoder lâu dài |
| Lazy migration | Chuyển record khi record được cập nhật | Phân tán chi phí | Record ít truy cập có thể mãi ở schema cũ |
| Eager backfill | Quét và rewrite toàn bộ record sang schema mới | Kết quả đồng nhất, dễ bỏ decoder cũ hơn | I/O lớn, cần checkpoint và rollback |
| New-generation rewrite | Tạo snapshot generation mới với schema mới rồi publish | Có điểm chuyển đổi rõ và giữ generation cũ | Tốn dung lượng tạm và cần publish protocol |
| Dual write | Ghi cả format cũ và mới trong giai đoạn chuyển đổi | Hỗ trợ reader cũ | Hai lần ghi phải có transaction protocol; dễ lệch dữ liệu |

Đối với kho file có manifest/generation, new-generation rewrite thường dễ audit: tạo snapshot mới, validate, rồi chuyển active pointer. Không rewrite tại chỗ nếu crash có thể để lại record nửa cũ nửa mới mà không có journal đủ mạnh để recovery.

## 18. Thiết kế migration idempotent

Migration có thể bị dừng giữa chừng và chạy lại. Mỗi batch nên có:

- Migration ID và version nguồn/đích.
- Cursor/checkpoint theo key hoặc segment/offset.
- Số record đã đọc, chuyển đổi, bỏ qua và lỗi.
- Checksum hoặc digest của output.
- Quy tắc xử lý record đã ở schema đích.
- Cơ chế compare-and-set theo record revision để tránh ghi đè update mới.

Quy trình cho một record:

1. Đọc record và schema version.
2. Nếu đã ở version đích, bỏ qua theo quy tắc idempotent.
3. Kiểm tra record revision và dữ liệu nguồn.
4. Chuyển đổi bằng hàm deterministic.
5. Encode schema mới và validate lại.
6. Ghi bằng safe replace hoặc append generation mới.
7. Force theo durability contract.
8. Cập nhật checkpoint sau khi output đã bền vững.

Không tăng checkpoint trước khi output tương ứng đã được ghi và xác minh. Nếu crash sau khi output được ghi nhưng trước checkpoint, lần chạy lại cần nhận diện record đã chuyển đổi và không nhân đôi.

## 19. Ví dụ migration có kiểm tra revision

Đoạn code sau minh họa policy; `RecordStore` là adapter của kho dữ liệu:

```java
import java.io.IOException;

record StoredCustomer(
        String id,
        int schemaVersion,
        long revision,
        byte[] payload) {}

interface RecordStore {
    StoredCustomer read(String id) throws IOException;
    boolean replaceIfRevisionMatches(
        String id,
        long expectedRevision,
        StoredCustomer replacement) throws IOException;
}

static void migrateCustomer(
        RecordStore store,
        String customerId) throws IOException {
    StoredCustomer source = store.read(customerId);
    if (source.schemaVersion() == 2) {
        return;
    }
    if (source.schemaVersion() != 1) {
        throw new IOException("Unsupported source schema");
    }

    CustomerV1 oldValue = CustomerV1Codec.decode(source.payload());
    CustomerV2 newValue = new CustomerV2(
        oldValue.id(),
        oldValue.email(),
        oldValue.id());
    byte[] encoded = CustomerV2Codec.encode(newValue);

    StoredCustomer replacement = new StoredCustomer(
        source.id(),
        2,
        Math.addExact(source.revision(), 1),
        encoded);

    boolean updated = store.replaceIfRevisionMatches(
        customerId, source.revision(), replacement);
    if (!updated) {
        throw new IOException(
            "Customer changed during migration; retry from current revision");
    }
}
```

`replaceIfRevisionMatches` phải thực hiện kiểm tra revision và thay record dưới cùng một lock hoặc primitive atomic tương đương. Nếu chỉ đọc revision, rồi ghi sau đó mà không kiểm tra lại, một update nghiệp vụ có thể bị migration ghi đè.

Migration cần được chạy theo batch và cập nhật checkpoint sau khi mỗi batch đã bền vững. Ví dụ trên chỉ minh họa một record, chưa bao gồm journal, audit log và retry policy.

## 20. Dual read và dual write

Dual read thường có nghĩa reader hiểu cả schema cũ và mới, sau đó chuẩn hóa về cùng domain model. Đây là cách hữu ích trong giai đoạn migration.

Dual write là ghi hai biểu diễn cho cùng một thay đổi. Nó có thể hỗ trợ rollback, nhưng tạo ra hai bản dữ liệu phải nhất quán:

- Nếu ghi v1 thành công nhưng v2 thất bại, trạng thái nào là chuẩn?
- Nếu ghi v2 thành công nhưng process crash trước v1, retry sẽ làm gì?
- Hai lần ghi có cùng transaction ID không?
- Recovery làm sao biết một phía đã commit?
- Khi một format bị retire, ai được phép xóa?

Nếu hai biểu diễn nằm ở hai file, không dựa vào thứ tự gọi `Files.write` để tạo transaction. Dùng journal PREPARE/COMMIT, immutable generation hoặc một transaction coordinator có recovery protocol. Nếu không có cơ chế atomicity, dual write có thể tạo ra hai nguồn sự thật mâu thuẫn.

## 21. Ảnh hưởng tới index và key

Schema migration có thể thay đổi key hoặc field được index:

- Thêm field không ảnh hưởng index có thể chỉ cần cập nhật decoder.
- Đổi canonicalization có thể làm hai key cũ trở thành cùng một key.
- Đổi kiểu ID có thể thay đổi thứ tự sort hoặc hash partition.
- Đổi encoding làm byte length thay đổi, ảnh hưởng offset nếu record được rewrite.
- Đổi field được index yêu cầu build index mới hoặc migration index generation.

Không cập nhật index trước khi record mới đã bền vững. Nếu index là cấu trúc dẫn xuất, có thể rebuild từ segment mới sau khi xác minh record. Khi publish schema mới, manifest phải chỉ ra schema version và index generation tương ứng.

## 22. Giữ khả năng đọc backup và snapshot cũ

Backup có thể chứa schema cũ trong thời gian dài. Trước khi bỏ decoder cũ, xác định:

- Retention tối đa của backup.
- Có cần restore backup cũ vào phiên bản ứng dụng mới không?
- Có migration tool offline để nâng backup không?
- Snapshot cũ có được dùng cho audit hoặc legal hold không?
- Rollback có cần mở lại generation cũ không?

Không xóa decoder schema cũ chỉ vì active store đã được migrate. Có thể giữ decoder read-only trong một utility restore/migration riêng để không làm phức tạp write path chính.

## 23. Kiểm thử ma trận reader/writer

Test nên kiểm tra cặp producer/consumer cụ thể:

| Writer | Reader | Kiểm thử |
|---|---|---|
| Writer v1 | Reader v1 | Baseline cũ |
| Writer v1 | Reader v2 | Reader mới đọc dữ liệu cũ |
| Writer v2 additive | Reader v1 | Reader cũ đọc hoặc từ chối có kiểm soát |
| Writer v2 semantic change | Reader v1 | Phải bị chặn nếu reader cũ không hiểu semantics |
| Writer v2 | Reader v2 | Baseline mới |
| Reader v1 read-modify-write v2 | Reader v2 | Unknown field có được giữ nguyên không? |
| Migration v1→v2 chạy hai lần | Reader v2 | Kết quả idempotent, không nhân đôi |
| Rollback binary sau khi đã ghi v2 | Reader cũ | Có đọc được không, hoặc có policy chặn rollback? |

Các ca cần có:

- Field thiếu, null, default và unknown field.
- Unknown enum value.
- Field đổi type, scale, timezone hoặc encoding.
- Record bị truncate hoặc checksum sai.
- Schema version không hỗ trợ.
- Record revision thay đổi giữa lúc migration.
- Crash sau khi ghi output nhưng trước checkpoint.
- Dual write chỉ hoàn tất một phía.
- Backup cũ được restore rồi replay journal.

Nên giữ fixture record được tạo bởi các phiên bản writer trước đây. Test chỉ serialize rồi deserialize bằng cùng một phiên bản hiện tại không chứng minh tương thích ngược.

## 24. Theo dõi tương thích trong vận hành

Theo dõi:

- Số record theo schema version và format version.
- Tỷ lệ đọc thành công/thất bại theo reader version.
- Số unknown field và unknown enum value.
- Số write bị chặn do reader fleet chưa hỗ trợ.
- Số record chưa migrate và tốc độ backfill.
- Số migration conflict do revision thay đổi.
- Số lần fallback từ reader mới sang decoder cũ.
- Thời gian giữ decoder cũ và backup còn chứa schema cũ.
- Số record bị rewrite nhưng checksum/semantic validation thất bại.

Metric nên phân nhóm theo schema và reader version, không gắn raw customer ID hoặc payload vào label. Log lỗi dùng record ID đã mask, segment ID, offset, schema version và migration ID để điều tra.

## 25. Checklist trước khi thay đổi schema

- Đã tách envelope version, schema version, writer version, record revision và store generation?
- Reader mới có đọc được mọi schema cũ còn trong retention?
- Reader cũ có thể gặp record mới trong rolling deployment không?
- Field mới có thực sự optional và có default đúng semantics?
- Unknown enum value có được xử lý an toàn?
- Read-modify-write có bảo toàn unknown field hoặc từ chối write?
- Writer mới có kiểm tra capability của toàn bộ reader còn hoạt động?
- Có feature gate để trì hoãn write schema mới?
- Có kế hoạch expand-migrate-contract và rollback?
- Migration có idempotent, checkpoint và revision check?
- Dual write có transaction/recovery protocol?
- Index và manifest có được cập nhật cùng generation?
- Backup cũ có thể được đọc hoặc migrate sau restore?
- Có fixture từ writer version trước và test ma trận reader/writer?
- Có tiêu chí cụ thể để ngừng hỗ trợ schema cũ?

## Kết luận

Tương thích khi đọc và tương thích khi ghi là hai hợp đồng khác nhau. Reader mới cần giải mã và hiểu đúng dữ liệu cũ; writer mới cần phát ra dữ liệu mà mọi reader còn hoạt động có thể xử lý an toàn. Khi đọc-sửa-ghi, writer còn phải bảo toàn unknown field hoặc từ chối cập nhật nếu không thể giữ chúng. Hãy version hóa framing và schema riêng, dùng capability/feature gate trước khi ghi format mới, triển khai reader trước writer trong rolling upgrade, rồi migrate theo batch có revision check và checkpoint. Chỉ loại bỏ schema cũ khi reader, backup, rollback và retention không còn phụ thuộc. Parser đọc được byte là điều kiện cần; dữ liệu chỉ tương thích khi semantics và khả năng bảo toàn cũng được giữ đúng.
