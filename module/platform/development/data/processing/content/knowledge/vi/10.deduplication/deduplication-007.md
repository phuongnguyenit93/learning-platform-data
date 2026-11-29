# Xử lý xung đột khi cùng khóa nhưng dữ liệu khác nhau

> **Chương:** Khử trùng lặp  
> **Module:** DATA_PROCESSING — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; áp dụng cho batch, streaming và xử lý phân tán, bao gồm trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một hệ thống nhận hai thông điệp có cùng `eventId = "pay-42"`. Thông điệp thứ nhất ghi số tiền **100.00**, thông điệp thứ hai ghi **120.00**. Nếu chỉ dùng `distinct()` hoặc chọn thông điệp đến trước, hệ thống có thể im lặng bỏ đi một giá trị. Nếu cộng cả hai, hệ thống đếm hai lần cùng một nghiệp vụ. Nếu chọn bản ghi đến sau, kết quả có thể thay đổi khi mạng, retry hoặc thứ tự partition thay đổi.

**Hai bản ghi cùng khóa chưa chắc là hai bản sao giống nhau.** Có thể đó là lần phát lại nguyên vẹn, một bản chỉnh sửa có phiên bản, lỗi từ nguồn, hoặc hai thực thể khác nhau bị gán nhầm chung khóa. Khử trùng lặp đáng tin cậy phải có **chính sách phân xử xung đột**, dấu vết quyết định và giới hạn rõ ràng về độ trễ, lưu trạng thái và tính xác định.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt `exact duplicate`, `semantic duplicate`, `same-key conflict` và bản sửa đổi hợp lệ (*versioned update*).
2. Thiết kế khóa định danh và phạm vi khử trùng lặp trước khi chọn thuật toán hoặc bộ nhớ trạng thái.
3. Lựa chọn chính sách `reject/quarantine`, ưu tiên nguồn có thẩm quyền, ưu tiên revision, merge trường có căn cứ hoặc yêu cầu đối soát thủ công.
4. Dùng Java `record`, `Map`, `List`, `BigDecimal`, `Stream API` để gom nhóm, so sánh payload đã chuẩn hóa và tạo kết quả xác định.
5. Giải thích vì sao `last write wins` theo thời điểm nhận thường không tái lập được, cũng như giới hạn của TTL, watermark, checkpoint và xử lý phân tán.
6. Kiểm thử tính idempotent, độc lập thứ tự đầu vào, phân xử version và ảnh hưởng của chỉnh sửa đến join/group/aggregate.

## 2. Xác định “trùng” nghĩa là gì

Trước khi loại bản ghi, cần thống nhất **identity** (dữ liệu xác định cùng một thực thể hoặc một sự kiện) và **payload** (các trường mang nội dung nghiệp vụ). Với sự kiện thanh toán, `eventId` có thể là định danh duy nhất của một sự kiện; với trạng thái đơn hàng, `orderId` có thể biểu thị *một thực thể thay đổi theo nhiều revision*. Hai trường hợp cần chính sách khác nhau.

| Trường hợp | Ví dụ theo cùng `eventId` | Diễn giải | Quyết định thường phù hợp |
| --- | --- | --- | --- |
| Lặp nguyên vẹn | `rev=1, amount=100` xuất hiện hai lần, mọi trường liên quan bằng nhau | Retry hoặc phát lại đúng một phiên bản | Chỉ tính một lần, tăng metric duplicate |
| Lặp tương đương về ngữ nghĩa | `" 100.0 "` và `"100.00"` cùng tiền tệ và chính sách số thập phân | Biểu diễn thô khác nhau nhưng chuẩn hóa thành cùng payload | Có thể xem là duplicate **sau chuẩn hóa hợp lệ** |
| Xung đột cùng revision | `rev=1, amount=100` và `rev=1, amount=120` | Hai giá trị mâu thuẫn cho cùng khóa và cùng phiên bản | Quarantine/đối soát, hoặc chính sách nguồn tin cậy đã định |
| Sửa đổi có phiên bản | `rev=1, amount=100` và `rev=2, amount=120` | Sự kiện có phiên bản mới hơn theo hợp đồng | Nếu revision có ý nghĩa và đáng tin, rev 2 thay rev 1 |
| Trùng khóa giả | Hai tenant cùng có `eventId="42"` | Khóa thiết kế thiếu phạm vi | Dùng khóa tổng hợp (`tenantId`, `eventId`), không loại bản ghi |
| Bản ghi đến muộn | Rev 1 đến sau rev 2 | Thứ tự nhận không phản ánh thứ tự phiên bản | Không thay rev 2 bằng rev 1 vì đến muộn |

**Không nên định nghĩa khóa khử trùng lặp bằng tất cả các trường payload.** Nếu dùng khóa `(eventId, amount)`, hai bản ghi có cùng `eventId` nhưng amount khác sẽ biến thành hai khóa riêng và không bao giờ bị phát hiện là xung đột. Ngược lại, dùng mỗi `customerId` cho tất cả giao dịch của khách hàng sẽ loại nhầm những giao dịch hợp lệ.

### Khóa theo sự kiện hay khóa theo thực thể?

- **Sự kiện bất biến:** một `eventId` phải gắn với một payload duy nhất. Cùng ID nhưng payload khác là lỗi hoặc vi phạm hợp đồng; chỉ cho thay nếu có cơ chế sửa đổi tường minh.
- **Thực thể có phiên bản:** `orderId` có nhiều trạng thái `revision`. Cùng `(orderId, revision)` nhưng payload khác là xung đột; revision lớn hơn có thể thay trạng thái cũ khi nguồn bảo đảm version tăng.
- **Lệnh yêu cầu (command):** `idempotencyKey` giúp xử lý lặp thao tác gửi lệnh. Cùng key nhưng nội dung lệnh khác cần trả lỗi xung đột, thay vì âm thầm nhận như cùng yêu cầu.

Quyền ưu tiên của nguồn phát, khả năng tái sử dụng ID, phạm vi tenant, thứ tự sequence và thời hạn lưu trạng thái là **một phần của hợp đồng dữ liệu**, không phải chi tiết triển khai tùy ý.

## 3. Chuẩn hóa trước khi so sánh, nhưng không làm mất ý nghĩa

So sánh chuỗi thô thường tạo xung đột giả:

```text
Raw A: eventId=" pay-42 ", region=" hcm ", amount="100.0"
Raw B: eventId="pay-42",   region="HCM",   amount="100.00"

Nếu hợp đồng cho phép:
  eventId -> strip
  region  -> trim, uppercase, ánh xạ alias theo bảng chuẩn
  amount  -> BigDecimal với scale=2, cùng đơn vị tiền

Canonical A == Canonical B
=> Hai bản phát cùng nội dung nghiệp vụ, có thể xử lý như duplicate.
```

Việc chuẩn hóa phải dựa trên metadata nguồn. Các trường hợp sau **không tự suy đoán**:

- `"00123"` và `"123"` có thể là hai ID khác nhau; parse thành số sẽ xóa số 0 đầu.
- `"1,250"` có thể là 1.250 hoặc 1250 tùy locale; cần định nghĩa nguồn rõ ràng.
- `100 USD` và `100 VND` không tương đương; nếu quy đổi tiền, phải cố định tỷ giá/thời điểm/quy tắc làm tròn.
- `null` và `0` khác nhau; một trường thiếu không thể biến thành 0 để khiến hai payload bằng nhau.
- Timestamp cùng thời điểm có thể biểu diễn bằng hai offset khác nhau; so sánh theo `Instant` nếu hợp đồng trường là thời điểm tuyệt đối, nhưng cần giữ thông tin địa phương khi nghiệp vụ dựa vào giờ địa phương.
- Việc đổi chữ hoa/chữ thường của mã chỉ an toàn khi namespace định nghĩa chúng tương đương.

Khi có nguồn tham chiếu, phải cố định `schemaVersion`, `normalizationRuleVersion` và dữ liệu đối chiếu. Nếu hai node dùng hai bảng alias khác nhau, một cặp bản ghi có thể bị coi là duplicate ở node này và conflict ở node kia.

### So sánh payload và so sánh byte

So sánh JSON/text theo byte có thể coi hai object tương đương là khác vì thứ tự trường, khoảng trắng hoặc cách biểu diễn số. Dùng `record` với các trường đã parse/chuẩn hóa giúp tạo **equality có ngữ nghĩa**; nhưng cần chú ý `BigDecimal.equals` phân biệt scale (`100.0` khác `100.00`). Nếu miền nghiệp vụ cho phép hai biểu diễn ấy tương đương, chuẩn hóa scale hoặc xác định chính sách so sánh bằng `compareTo` nhất quán.

Hash hoặc fingerprint payload có thể tăng tốc phát hiện bản sao, nhưng **cùng hash không phải bằng chứng tuyệt đối hai payload bằng nhau** vì va chạm có thể xảy ra. Nếu tính đúng đắn quan trọng, kiểm tra nội dung canonical hoặc dùng cơ chế có chính sách xử lý va chạm và rủi ro được chấp thuận.

## 4. Các chính sách xử lý xung đột

Không có một chính sách tốt cho mọi cột và nguồn dữ liệu.

| Chính sách | Khi nên dùng | Rủi ro hoặc điều kiện |
| --- | --- | --- |
| **Quarantine** toàn bộ khóa mâu thuẫn | Cần độ chính xác cao; chưa biết bản nào đúng | Giảm độ phủ dữ liệu, cần quy trình đối soát và backfill |
| **Reject** bản cập nhật mâu thuẫn | Một key/revision đã được ghi nhận không được thay nội dung | Cần phản hồi lỗi đến nguồn, giữ audit |
| **Revision lớn nhất thắng** | Revision do nguồn có thẩm quyền cấp, tăng đơn điệu trên từng key | Rev không đáng tin hoặc nhiều writer độc lập khiến “max” sai |
| **Ưu tiên nguồn** (*source precedence*) | Có bảng phân cấp nguồn authoritative theo loại trường | Cần giải quyết khi hai bản cùng cấp và ghi version quy tắc |
| **Event time / sequence** | Có quy tắc “sự kiện mới nhất” rõ và khóa tie-break nhất quán | Clock skew, cùng timestamp, eventTime không nhất thiết là revision |
| **Merge theo từng trường** | Các nguồn là chủ sở hữu hợp pháp của những trường khác nhau | Không được merge một cách tùy tiện làm ra trạng thái chưa từng tồn tại |
| **Chọn đại diện cố định** | Hệ thống chấp nhận một luật tie-break (ví dụ ID nguồn) theo hợp đồng | Tính xác định **không chứng minh** đại diện được chọn là đúng |
| **Last write wins theo processing time** | Chỉ khi nghiệp vụ thực sự chọn bản được hệ thống ghi gần nhất và chấp nhận biến động | Retry, backlog và lịch chạy khác nhau có thể đổi kết quả |

**Cảnh báo về “newest”:** `eventTime`, `ingestedAt`, `processedAt`, `updatedAt` và `revision` không đồng nghĩa. Rev 2 có thể đến sau hoặc trước rev 1; event time có thể không thay đổi khi sửa lỗi. Nếu yêu cầu “bản sửa đổi cuối cùng”, hãy dựa trên **revision/sequence có hợp đồng**, không dựa vào “thông điệp nào đến cuối”.

### Một chính sách cụ thể để học và kiểm chứng

Bài này sử dụng quy tắc:

1. Khóa nghiệp vụ là `eventId` (giả định duy nhất trong phạm vi dữ liệu minh họa).
2. Mỗi `revision` là một phiên bản trạng thái, tăng đơn điệu do nguồn cấp.
3. Với cùng `(eventId, revision)`, payload canonical bằng nhau là duplicate.
4. Với cùng `(eventId, revision)` nhưng payload canonical khác nhau, đánh dấu conflict và **quarantine toàn bộ key**. Không chọn ngẫu nhiên.
5. Nếu mọi revision của key không xung đột, chọn revision lớn nhất.
6. Kết quả ghi nhận duplicate, conflict, trạng thái accepted và phiên bản quy tắc để có thể replay.

Đây là lựa chọn **bảo thủ**: một mâu thuẫn ở revision cũ cũng khiến key bị cô lập, dù đã có revision mới. Trong hệ thống thực tế có thể cho phép nguồn có thẩm quyền giải quyết lịch sử hoặc cách ly riêng một revision, nhưng phải viết lại quy tắc đó trước khi triển khai.

## 5. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận bản ghi + nguồn + version"] --> B["Parse và normalize key/payload"]
    B --> C{"Key và payload hợp lệ?"}
    C -->|Không| Q["INVALID -> quarantine / reject"]
    C -->|Có| D["Tra trạng thái theo key + revision"]
    D --> E{"Đã có cùng revision?"}
    E -->|Chưa| F["Thêm candidate revision"]
    E -->|Rồi| G{"Payload canonical bằng nhau?"}
    G -->|Có| H["DUPLICATE -> tăng metric"]
    G -->|Không| I["CONFLICT -> lưu các bản khác nhau"]
    F --> J{"Toàn key có conflict?"}
    H --> J
    I --> K["Quarantine key + audit"]
    J -->|Có| K
    J -->|Không| L["Chọn revision lớn nhất"]
    L --> M["Xuất snapshot accepted"]
    K --> N["Đối soát / sửa nguồn / backfill"]
```

Điểm cần lưu ý: sơ đồ trên diễn tả **quyết định logic trên dữ liệu đã thu thập**. Với streaming, trạng thái có thể thay đổi khi nhận thêm bản ghi. Không thể coi đầu ra đã công bố là vĩnh viễn chính xác nếu sau đó một bản ghi cùng revision nhưng khác payload xuất hiện. Khi đó cần hợp đồng thu hồi, hiệu chỉnh hoặc đánh dấu bản ghi đã công bố là xung đột.

## 6. Java 17: phát hiện xung đột mà không phụ thuộc thứ tự đầu vào

Ví dụ sau xử lý một batch chứa sự kiện giao dịch có `eventId`, `revision`, `region`, `amount` và `eventTime`. Giả định:

- `eventId` chỉ duy nhất một sự kiện trong batch; `revision >= 1`.
- `region` chỉ nhận `HCM` hoặc `HN` sau quy tắc chuẩn hóa minh họa.
- `amount` dùng dấu chấm thập phân, không âm, tối đa hai chữ số thập phân có ý nghĩa; không tự đổi đơn vị hoặc locale.
- `eventTime` là timestamp ISO-8601 biểu thị `Instant`; dùng như một phần payload, **không** dùng làm revision.
- Dữ liệu sai định dạng làm ví dụ **fail-fast**. Trong pipeline sản xuất có thể chuyển từng bản ghi sai sang luồng lỗi và tiếp tục xử lý bản hợp lệ.

Đoạn mã dưới đây có thể đặt vào `DedupConflictDemo.java` và chạy với Java 17+.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public class DedupConflictDemo {
    record Raw(
        String eventId,
        long revision,
        String region,
        String amount,
        String eventTime
    ) {}

    // Payload là giá trị canonical; không chứa các biến phụ thuộc lần nhận.
    record Payload(String region, BigDecimal amount, Instant eventTime) {}

    record Event(String eventId, long revision, Payload payload) {}

    record Conflict(String eventId, long revision, List<Payload> variants) {
        Conflict {
            variants = List.copyOf(variants);
        }
    }

    record Result(
        Map<String, Event> accepted,
        List<Conflict> conflicts,
        int duplicateCount
    ) {
        Result {
            accepted = Map.copyOf(accepted);
            conflicts = List.copyOf(conflicts);
        }
    }

    static Event canonicalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.revision() < 1) {
            throw new IllegalArgumentException("revision must be >= 1");
        }

        String id = Objects.requireNonNull(
            raw.eventId(), "eventId").strip();
        String region = Objects.requireNonNull(
            raw.region(), "region").strip().toUpperCase(Locale.ROOT);

        if (id.isBlank() || !Set.of("HCM", "HN").contains(region)) {
            throw new IllegalArgumentException("Invalid eventId/region");
        }

        String amountText = Objects.requireNonNull(
            raw.amount(), "amount").strip();
        if (!amountText.matches("[0-9]+(\\.[0-9]+)?")) {
            throw new IllegalArgumentException("Invalid decimal format");
        }

        // Từ chối chữ số vượt độ chính xác cent có ý nghĩa.
        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        Instant time = Instant.parse(Objects.requireNonNull(
            raw.eventTime(), "eventTime").strip());

        return new Event(
            id, raw.revision(), new Payload(region, amount, time)
        );
    }

    static Result resolve(List<Raw> rawEvents) {
        Objects.requireNonNull(rawEvents, "rawEvents");

        // TreeMap giúp duyệt key/revision có thứ tự xác định;
        // mọi revision của một key vẫn được kiểm tra, không chỉ revision mới.
        Map<String, NavigableMap<Long, List<Event>>> byKey =
            new TreeMap<>();

        for (Raw raw : rawEvents) {
            Event event = canonicalize(raw);
            byKey.computeIfAbsent(
                    event.eventId(), ignored -> new TreeMap<>())
                .computeIfAbsent(
                    event.revision(), ignored -> new ArrayList<>())
                .add(event);
        }

        Comparator<Payload> payloadOrder = Comparator
            .comparing(Payload::region)
            .thenComparing(Payload::amount)
            .thenComparing(Payload::eventTime);

        Map<String, Event> accepted = new TreeMap<>();
        List<Conflict> conflicts = new ArrayList<>();
        int duplicateCount = 0;

        for (var keyEntry : byKey.entrySet()) {
            String key = keyEntry.getKey();
            NavigableMap<Long, List<Event>> versions = keyEntry.getValue();
            boolean hasConflict = false;

            for (var revisionEntry : versions.entrySet()) {
                List<Event> occurrences = revisionEntry.getValue();

                // Record equality ở Payload dựa trên dữ liệu đã chuẩn hóa.
                List<Payload> variants = occurrences.stream()
                    .map(Event::payload)
                    .distinct()
                    .sorted(payloadOrder)
                    .toList();

                // Mỗi lần lặp chính xác thêm vượt quá một bản cho
                // mỗi payload canonical được tính là duplicate.
                duplicateCount += occurrences.size() - variants.size();

                if (variants.size() > 1) {
                    conflicts.add(new Conflict(
                        key, revisionEntry.getKey(), variants
                    ));
                    hasConflict = true;
                }
            }

            // Chính sách bảo thủ: có conflict ở bất kỳ revision
            // nào thì không xuất bản winner cho key này.
            if (!hasConflict) {
                var latestRevision = versions.lastEntry();
                accepted.put(key, latestRevision.getValue().get(0));
            }
        }

        return new Result(accepted, conflicts, duplicateCount);
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            new Raw(" pay-42 ", 1, " hcm ", "100.0",
                    "2026-11-29T01:00:00Z"),
            new Raw("pay-42", 1, "HCM", "100.00",
                    "2026-11-29T01:00:00Z"), // canonical duplicate
            new Raw("pay-42", 2, "HCM", "120.00",
                    "2026-11-29T01:00:00Z"), // revision mới
            new Raw("pay-99", 1, "HN", "20.00",
                    "2026-11-29T01:05:00Z"),
            new Raw("pay-99", 1, "HN", "25.00",
                    "2026-11-29T01:05:00Z"), // conflict cùng revision
            new Raw("pay-07", 1, "HN", "0",
                    "2026-11-29T01:10:00Z") // 0 là giá trị thật
        );

        Result first = resolve(input);
        if (first.duplicateCount() != 1 ||
            first.conflicts().size() != 1 ||
            first.accepted().size() != 2 ||
            first.accepted().get("pay-42").revision() != 2 ||
            first.accepted().containsKey("pay-99")) {
            throw new AssertionError("Wrong conflict resolution: " + first);
        }

        // Đảo thứ tự đầu vào không thay đổi kết quả cùng chính sách.
        List<Raw> reversed = new ArrayList<>(input);
        Collections.reverse(reversed);
        Result second = resolve(reversed);

        if (!first.equals(second)) {
            throw new AssertionError("Order-dependent result");
        }

        System.out.println("Accepted: " + first.accepted().keySet());
        System.out.println("Conflicts: " + first.conflicts().size());
        System.out.println("Duplicates: " + first.duplicateCount());
    }
}
```

Kết quả có ý nghĩa:

- `pay-42`: một bản trùng canonical ở revision 1 được đếm một lần; revision 2 hợp lệ trở thành trạng thái hiện hành với amount 120.00.
- `pay-99`: hai payload khác nhau trong **cùng revision 1**, được lưu vào danh sách conflict; không xuất bản winner.
- `pay-07`: amount bằng 0 là giá trị hợp lệ, không bị coi là thiếu hay duplicate.
- `resolve(input)` và `resolve(reversed)` tương đương theo `Result.equals`. Danh sách conflict được duyệt theo khóa/revision và các biến thể payload cũng được sắp theo thứ tự xác định.

**Chú ý:** `Map.copyOf` tạo map không sửa được nhưng **không cam kết thứ tự duyệt**. Ví dụ kiểm tra bằng khóa và equality, không dựa vào thứ tự khi in `keySet()`. Nếu sink yêu cầu đầu ra có thứ tự, hãy tạo/sắp danh sách theo khóa riêng tại ranh giới xuất.

### Vì sao cách viết này an toàn hơn “ghi đè trong Map”?

Một cách dễ viết nhưng nguy hiểm:

```java
Map<String, Event> latest = new HashMap<>();
for (Event event : events) {
    latest.put(event.eventId(), event); // last arrival wins
}
```

Nếu cùng `pay-42` có amount 100 và 120, vòng lặp chọn bản cuối theo thứ tự đọc. Khi đảo thứ tự batch, kết quả khác. Cách dùng `Map.put` còn khiến xung đột biến mất khỏi báo cáo nếu không có audit. Ở ví dụ chính, tất cả phiên bản/candidate được so sánh trước khi đưa ra quyết định và thứ tự lặp không làm thay đổi winner.

`distinct()` trên `Event` cũng không thay thế quy tắc phân xử: một record khác amount sẽ không bằng nhau và cả hai có thể còn trong tập kết quả; nếu chỉ dùng `eventId` để tạo key set thì một bản ghi sẽ bị bỏ mà không biết nội dung bị bỏ có mâu thuẫn hay không.

## 7. Thiết kế đầu ra: quyết định phải truy vết được

Không chỉ trả một danh sách “sau khử trùng lặp”. Mỗi quyết định nên có metadata phù hợp:

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `identityKey` | `(tenantA, pay-42)` | Xác định phạm vi nghiệp vụ |
| `revision` / `sourceSequence` | `2` | Phân biệt bản cập nhật và bản cũ |
| `decision` | `ACCEPTED`, `DUPLICATE`, `CONFLICT`, `SUPERSEDED`, `INVALID` | Giải thích số lượng bản ghi bị giữ/loại |
| `canonicalPayload` hoặc fingerprint | `HCM/120.00/time` | Đối chiếu payload mà không phụ thuộc chuỗi thô |
| `sourceId` và vị trí nguồn | topic, partition, offset, file và dòng | Truy nguyên thông điệp gây tranh chấp |
| `ruleVersion` | `dedup-revision-v1` | Tái tạo quyết định sau khi thay logic |
| `firstSeenAt` / `lastSeenAt` | Timestamp tiếp nhận | Phân tích độ trễ và retry; không mặc định dùng để chọn winner |
| `resolutionReason` | `same-revision-different-payload` | Phục vụ điều tra và quarantine |
| `resolvedBy` / nguồn có thẩm quyền | `customer-ledger-v3` | Chứng cứ khi một conflict được giải quyết |

Trong các hệ thống nhạy cảm, không nhất thiết log toàn bộ payload thô. Có thể lưu phiên bản đã kiểm soát truy cập, fingerprint và con trỏ đến bản gốc; việc ghi log phải phù hợp thời hạn lưu và chính sách bảo vệ dữ liệu.

### Không tạo dữ liệu “lai” bằng cách merge tùy tiện

Ví dụ một thông điệp ghi `status = PAID, amount = 100`, thông điệp khác cùng revision ghi `status = CANCELLED, amount = 120`. Lấy `status` từ bản thứ nhất và `amount` từ bản thứ hai sẽ tạo ra trạng thái mà **không nguồn nào xác nhận**.

Merge theo trường chỉ hợp lệ khi có hợp đồng rõ ai là chủ sở hữu từng field, thứ tự cập nhật, tính nguyên tử giữa các field và cách giải quyết thông tin chưa có. Nếu các trường có ràng buộc cùng thay đổi (ví dụ `amount` phải đi với `currency` hoặc `invoiceVersion`), phải giữ chúng như một đơn vị.

## 8. Batch: giải quyết xung đột khi đọc từ nhiều file/nguồn

Trong batch, có thể thu thập toàn bộ candidate theo khóa trước khi xác định winner. Với tập dữ liệu hữu hạn:

```text
read files / DB
  -> validate schema
  -> canonicalize identity & payload
  -> group by (business key, revision)
  -> classify duplicate / conflict
  -> resolve revisions theo chính sách
  -> accepted + quarantine + metrics
  -> join / group / aggregate
```

**Không cần sắp xếp toàn bộ batch chỉ để lấy “bản cuối được đọc”**. Thứ tự file, thứ tự SQL không có `ORDER BY` và lịch thực thi nhiều worker có thể thay đổi. Nếu dùng `max(revision)`, yêu cầu revision có quan hệ thứ tự nghiệp vụ thực sự. Nếu có hai nguồn khác nhau cập nhật cùng một entity, phải biết nguồn nào có thẩm quyền hoặc cách so sánh phiên bản liên nguồn.

Một chiến lược kiểm chứng batch:

1. Cố định tập input và phiên bản quy tắc.
2. Chạy chính sách resolve.
3. Hoán vị input, chia thành nhiều phần rồi ghép lại theo các thứ tự khác nhau.
4. So sánh tập accepted, tập conflict và metric theo **khóa/ngữ nghĩa**, không theo thứ tự duyệt map.
5. Đối soát những key conflict với dữ liệu gốc và nguyên nhân.

Với batch rất lớn, gom tất cả vào `Map<String, List<Event>>` có thể vượt bộ nhớ. Khi đó phân vùng theo khóa, sort ngoại bộ hoặc dùng cơ sở dữ liệu lưu trung gian. Nhưng cơ chế phân vùng vẫn phải đưa **mọi candidate có thể xung đột của cùng key** đến cùng quy trình phân xử, hoặc có bước merge state nhất quán.

## 9. Streaming: trạng thái, đến trễ và TTL

Trong streaming, không thể đợi “toàn bộ dữ liệu” vì luồng có thể vô hạn. Một keyed operator thường giữ state:

```text
Key = (tenantId, eventId)
State:
  seen revisions + canonical payload(s)
  highest accepted revision (nếu không conflict)
  conflict status + reason
  expiry / last-event metadata
  source offset / checkpoint reference

New event
  -> canonicalize
  -> tra state theo key/revision
  -> duplicate? conflict? revision mới?
  -> cập nhật state/checkpoint
  -> phát decision hoặc correction tới sink
```

Đây là một mô hình khái niệm; không bắt buộc lưu toàn bộ lịch sử mãi mãi. Việc rút gọn state phải được định nghĩa cẩn thận để tránh xem một bản cũ là “chưa từng thấy”.

### 9.1. Mất lịch sử gây bỏ sót xung đột

Nếu state chỉ giữ revision cao nhất, sau khi nhận rev 2 hệ thống có thể quên payload rev 1. Khi một bản khác có **cùng rev 1 nhưng khác payload** đến trễ, operator có thể coi nó là “stale” và bỏ đi, không phát hiện conflict lịch sử.

Có hai lựa chọn chính: lưu dấu vết theo revision trong khoảng thời gian chịu trách nhiệm, hoặc định nghĩa rõ rằng sau thời hạn đó hệ thống không còn phát hiện conflict quá khứ và phải đưa bất thường vào tuyến đối soát khác. **Thời hạn phát hiện xung đột phải là một điều khoản của hợp đồng**, nhất là với giao dịch tài chính.

### 9.2. TTL và cửa sổ không tương đương khóa toàn cục

`TTL` giới hạn số key/revision được giữ để giảm state và hỗ trợ backpressure. Nếu sự kiện lặp xuất hiện sau TTL, nó có thể được xem là mới và đi qua lần nữa. TTL chỉ bảo đảm chống trùng **trong khoảng lưu trạng thái đã quy định**, không bảo đảm toàn thời gian.

Nếu khử trùng lặp trong cửa sổ 5 phút, khóa nên chứa phạm vi cửa sổ khi yêu cầu “mỗi key duy nhất trong mỗi cửa sổ” là chính xác; nhưng cùng `eventId` rơi vào hai cửa sổ vì timestamp sai hoặc cập nhật muộn có thể tạo double count. Với khóa định danh sự kiện toàn cục, đặt window vào khóa dedup một cách tùy ý thường **làm yếu** khả năng chống trùng.

Watermark giúp điều phối thời điểm đóng cửa sổ dựa trên event time, nhưng **không tự loại bỏ mọi late event**. Nếu sau khi đã công bố rev 2 mà phát hiện xung đột cùng revision, hệ thống phải biết phát một quyết định hiệu chỉnh/thu hồi, hoặc đánh dấu kết quả đã xuất là cần rà soát.

### 9.3. Retry, checkpoint và sink

Nếu operator đánh dấu `seen` rồi crash **trước khi sink ghi nhận kết quả**, bản ghi được phát lại có thể bị bỏ qua và kết quả mất. Nếu sink ghi thành công rồi operator crash **trước khi checkpoint state**, retry có thể khiến sink ghi hai lần.

Do đó, dedup chỉ là một phần của idempotency end-to-end. Cần phối hợp state, checkpoint, source offset và sink theo ngữ nghĩa giao hàng của hệ thống. Những cách thường dùng là:

- Sink dùng `upsert` theo khóa phiên bản có ý nghĩa, tránh cộng thêm mỗi lần retry.
- Transaction hoặc commit protocol liên kết tiến độ nguồn với ghi kết quả khi nền tảng hỗ trợ.
- Changelog quyết định theo key/revision để sink có thể áp dụng hiệu chỉnh hoặc bỏ bản lặp.
- Thiết kế phép aggregate nhận delta/retraction hợp lệ khi revision mới thay bản cũ.

Không nên gọi riêng việc “đã có `Set<String> seen`” là **exactly-once**. Phải kiểm chứng cả vòng đời nguồn → operator state → sink → retry/recovery.

## 10. Phân tán: mọi candidate của một khóa cần chung nơi phân xử

Khi nhiều partition hoặc nhiều worker xử lý đồng thời, một `ConcurrentHashMap` chia sẻ **trong một JVM** không tự tạo tính nhất quán giữa các node. Nếu hai node cùng chấp nhận một key trước khi nhìn thấy nhau, cả hai có thể phát tác động phụ.

Các lựa chọn kiến trúc tùy nền tảng:

- **Partition by business key:** gửi mọi bản ghi của cùng `(tenantId, eventId)` đến cùng keyed operator. Cần quy định rebalancing và checkpoint state.
- **Lưu quyết định vào kho có tính nguyên tử:** unique constraint, compare-and-set, transaction hoặc cơ chế phối hợp phù hợp để nhiều consumer không cùng thắng.
- **Chuyển candidate qua giai đoạn hợp nhất:** trong batch phân tán, phân vùng theo key, phân xử các revision, sau đó merge kết quả dưới cùng quy tắc.
- **Quy tắc merge có tính xác định:** nếu hợp nhất state từ nhiều node, phải truyền **thông tin về cả conflict**, không chỉ một winner tùy ý.

Một merge có thể chọn `max(revision)` khi không có conflict, nhưng không được bỏ dấu vết hai payload trái ngược của cùng `(key, revision)`. Với đồng thời đa nguồn và không có revision tổng thể, có thể cần vector clock, causal metadata hoặc sự phân xử nghiệp vụ; chỉ so timestamp cục bộ không đủ đảm bảo quan hệ nhân quả.

**Backpressure** có thể làm tăng độ trễ, tăng thời gian state còn sống và khiến phiên bản cũ đến sau bản mới. Thiết kế tài nguyên phải đo kích thước state theo key, số revision đang giữ, tốc độ conflict, độ trễ xử lý và chi phí cập nhật sink.

## 11. Tác động của conflict đến join, group và aggregate

Xử lý xung đột phải diễn ra trước những phép tính không thể dễ dàng đảo ngược. Ví dụ cùng `pay-42` có amount 100 ở rev 1 và 120 ở rev 2.

| Cách xử lý | Doanh thu được cộng cho `pay-42` | Hệ quả |
| --- | ---: | --- |
| Cộng cả rev 1 và rev 2 | 220 | Đếm đôi một giao dịch |
| Chỉ chọn rev 1 vì đến trước | 100 | Bỏ mất chỉnh sửa hợp lệ |
| Chỉ chọn bản đến sau | 100 hoặc 120 | Kết quả phụ thuộc lịch nhận/replay |
| Chọn revision cao nhất theo hợp đồng | 120 | Đúng nếu revision được đảm bảo tăng và không có conflict |
| Nếu hai payload khác nhau ở cùng revision | Chưa chấp nhận | Quarantine hoặc phân xử bằng nguồn có thẩm quyền |

Nếu một sự kiện đã đóng góp 100 vào tổng và rev 2 sửa thành 120, **không được cộng thêm 120**. Có thể phát delta `+20`, hoặc dùng upsert và tính lại aggregate từ trạng thái chính xác. Nếu sửa cả `region`, phải trừ 100 khỏi nhóm cũ và cộng 120 vào nhóm mới; nếu sửa `eventTime`, kết quả có thể chuyển sang cửa sổ khác.

Ví dụ:

```text
Rev 1: pay-42 -> (HCM, window 01:00, amount 100)
Rev 2: pay-42 -> (HN,  window 01:05, amount 120)

Khi correction hợp lệ:
  (HCM, 01:00) -> -100
  (HN,  01:05) -> +120
```

Một sink chỉ hỗ trợ `append` cần sự kiện hiệu chỉnh tường minh và consumer hiểu cách áp dụng; một bảng trạng thái dùng `upsert` có thể thay dòng theo key, nhưng tổng hợp downstream cũng cần xử lý đúng sự thay đổi. Sắp xếp lại thứ tự các stage để aggregate trước dedup thường làm mất dữ liệu cần biết để chống double count.

### Join với dữ liệu tham chiếu

Nếu một key xung đột được phép đi vào join, nó có thể nhân số dòng và gây gán sai thuộc tính. Nên chỉ join các bản đã được quyết định `ACCEPTED` hoặc các bản được xử lý theo quy tắc rõ ràng. Nếu kết quả cần kiểm toán, ghi nhận `resolutionVersion` và `sourceVersion` để giải thích vì sao sự kiện được join vào bảng tham chiếu cụ thể.

## 12. Đo lường chất lượng quyết định

Ngoài tổng số bản ghi, nên theo dõi:

| Metric | Định nghĩa gợi ý | Mục đích |
| --- | --- | --- |
| `duplicate_occurrences` | Số lần xuất hiện canonical lặp vượt quá một bản cho mỗi key/revision/payload | Đo retry và phát lại |
| `conflicting_key_count` | Số khóa nghiệp vụ chứa ít nhất một revision có nhiều payload khác nhau | Đo độ tin cậy nguồn |
| `conflicting_revision_count` | Số cặp `(key, revision)` mâu thuẫn | Phát hiện nơi xung đột tập trung |
| `superseded_revision_count` | Số revision hợp lệ thấp hơn winner | Đo cập nhật phiên bản |
| `invalid_row_count` | Bản ghi không đạt parse/schema/khóa | Phân biệt chất lượng dữ liệu với conflict |
| `quarantine_age` | Thời gian conflict chưa được phân xử | Quản lý nợ đối soát |
| `late_duplicate_after_ttl` | Bản lặp đến sau thời hạn ghi nhớ, nếu còn nguồn đối chiếu | Đánh giá độ dài TTL |
| `aggregate_correction_count` | Số lần aggregate cần trừ/cộng vì version đổi | Đánh giá tác động downstream |

Phải công bố **mẫu số** mỗi tỷ lệ: theo số raw events, số key duy nhất, hay số `(key, revision)`; không so sánh hai nguồn có mẫu số khác nhau. Một bản ghi có thể là duplicate theo revision nhưng vẫn thuộc key đang conflict, vì vậy các metric không nhất thiết cộng lại thành tổng input nếu chưa định nghĩa bộ phân loại loại trừ nhau.

Tại ranh giới sink, ghi quyết định theo `key`, `revision`, `ruleVersion` và `sourcePosition` để truy ra nguyên nhân. Khi phải che dữ liệu nhạy cảm, giữ metadata hoặc dấu vết có thể điều tra thay cho việc log payload nhạy cảm công khai.

## 13. Kiểm thử đúng lỗi xung đột

Một test chỉ kiểm tra “số dòng giảm sau dedup” là chưa đủ. Cần có bản ghi chung khóa nhưng khác payload và kiểm tra quyết định.

| Tình huống | Input | Kết quả kỳ vọng |
| --- | --- | --- |
| Duplicate nguyên vẹn | Cùng key/revision/payload xuất hiện hai lần | Một nội dung được xét, tăng duplicate |
| Duplicate sau chuẩn hóa | `" 100.0 "` và `"100.00"` theo đơn vị/thang đo đã định | Không tạo conflict giả |
| Conflict cùng revision | `(e1, rev1, 100)` và `(e1, rev1, 120)` | Quarantine; lưu hai biến thể |
| Revision mới hợp lệ | `(e1, rev1, 100)` và `(e1, rev2, 120)` | Chọn rev 2 |
| Rev cũ đến sau | Rev 2 đến trước rev 1 | Vẫn chọn rev 2 |
| Conflict tại rev cũ | Rev 2 đã có; nhận hai payload khác nhau ở rev 1 | Cảnh báo/quarantine theo chính sách bảo thủ của bài |
| Khóa trùng giữa hai tenant | Hai tenant, cùng eventId | Không bị gộp nếu khóa gồm tenant |
| Giá trị thiếu và số 0 | `amount=null` so với `amount=0` | Không coi là tương đương |
| Đảo thứ tự input | Nhiều hoán vị cùng tập bản ghi | Cùng accepted/conflicts và metric |
| Dữ liệu đến sau TTL | Replay sau khi state hết hạn | Hành vi theo hợp đồng TTL, không hứa chống trùng vĩnh viễn |
| Correction đổi region/window | Một rev mới thay cả amount và time | Trừ ở nhóm cũ, cộng ở nhóm mới một lần |
| Crash giữa state/sink | Replay sau sự cố | Không mất hoặc nhân đôi tác động trong mô hình giao hàng đã chọn |

### Các bất biến có thể kiểm tra bằng property-based testing

1. **Order invariance của batch:** với cùng multiset input và cùng chính sách, hoán vị không được đổi tập winner và conflict.
2. **Duplicate idempotency:** thêm bản copy của một candidate canonical không được đổi accepted/conflicts; chỉ metric số lần duplicate thay đổi.
3. **Revision monotonicity:** nếu không có conflict và nguồn đảm bảo thứ tự revision, winner có revision lớn nhất của key.
4. **No silent conflict:** hai payload canonical khác nhau ở cùng key/revision luôn dẫn đến conflict hoặc quyết định phân xử có chứng cứ theo policy.
5. **No double counting:** tính tổng trên trạng thái cuối tương đương áp dụng đúng delta/retraction từng revision, kể cả replay.
6. **Deterministic serialization:** nếu cần hash kết quả, phải sắp theo khóa tổng thể, chuẩn hóa số/ngày, và dùng schema/version cố định trước khi serialize.

Có thể mở rộng `main` trong ví dụ Java bằng test như sau:

```java
List<DedupConflictDemo.Raw> sameRevisionConflict = List.of(
    new DedupConflictDemo.Raw(
        "e-1", 7, "HCM", "100", "2026-11-29T01:00:00Z"),
    new DedupConflictDemo.Raw(
        "e-1", 7, "HCM", "120", "2026-11-29T01:00:00Z")
);

DedupConflictDemo.Result result =
    DedupConflictDemo.resolve(sameRevisionConflict);

if (!result.accepted().isEmpty() ||
    result.conflicts().size() != 1 ||
    result.duplicateCount() != 0) {
    throw new AssertionError("Conflict was silently resolved");
}
```

## 14. Những sai lầm cần tránh

| Sai lầm | Điều có thể xảy ra | Hướng sửa |
| --- | --- | --- |
| Dùng `Map.put(key, value)` và gọi đó là dedup | Bản cuối theo thứ tự nhận âm thầm thắng | So sánh canonical payload, revision, policy trước khi ghi |
| Dùng `distinct` trên toàn bộ object rồi nghĩ đã dedup theo eventId | Hai payload khác nhau vẫn tồn tại | Group theo khóa nghiệp vụ, phân loại theo revision |
| Dùng hash làm bằng chứng duy nhất | Có nguy cơ gộp nhầm khi hash va chạm | Lưu canonical payload hoặc kiểm tra bổ sung |
| Chọn `Instant.now()` / processing time làm version | Replay cho winner khác | Dùng revision/sequence authoritative |
| Gộp hai tenant theo một ID trùng chuỗi | Loại nhầm sự kiện hợp lệ | Định nghĩa khóa gồm namespace/tenant |
| Thay `null` bằng `0` trước so sánh | Xung đột thực bị che | Giữ trạng thái thiếu và sai rõ ràng |
| Giữ chỉ revision hiện tại, hứa phát hiện mọi xung đột quá khứ | Bản mâu thuẫn đến muộn bị bỏ sót | Lưu lịch sử theo phạm vi hợp đồng hoặc công bố giới hạn |
| Đặt TTL ngắn rồi hứa exactly-once toàn thời gian | Replay muộn được cộng lần nữa | Thiết kế nguồn-state-sink và retention theo yêu cầu |
| Chọn một bản mà không lưu reason | Không thể đối soát | Log decision, rule version, source position |
| Cộng từng thông điệp vào aggregate trước khi phân xử | Double count hoặc correction không đúng | Dedup/resolve trước, hoặc hỗ trợ retraction/update chuẩn xác |

## 15. Bài tập vận dụng

Một nền tảng thanh toán nhận sự kiện từ nguồn chính và nguồn dự phòng. Mỗi bản ghi có `tenantId`, `paymentId`, `revision`, `status`, `amount`, `currency`, `eventTime`, `sourceId` và `sourceOffset`. Dữ liệu có thể được gửi lại nhiều lần; revision đôi khi đến đảo thứ tự; hai nguồn có thể phát payload khác nhau cho cùng payment và revision.

Đề bài:

1. Chỉ rõ **khóa nghiệp vụ** và khóa **phiên bản**, nêu vì sao không thể dedup chỉ theo `amount` hoặc chỉ theo `paymentId` khi có nhiều tenant.
2. Định nghĩa một số trường payload cần so sánh sau canonicalization; nêu trường nào không được tùy tiện chuẩn hóa vì có thể đổi nghĩa.
3. Thiết kế bảng quyết định cho duplicate, conflict cùng revision, correction revision mới, bản stale và bản payload sai schema.
4. Chọn chính sách phân xử giữa nguồn chính/dự phòng và giải thích xử lý khi hai bản cùng mức độ tin cậy nhưng trái nhau.
5. Viết Java 17 tạo `Conflict` và `ResolutionDecision` có `ruleVersion` và nguồn truy vết; đảm bảo việc đảo thứ tự input không thay đổi kết quả.
6. Đề xuất streaming keyed state với TTL, checkpoint, retry và sink upsert/retraction; nêu chính xác phạm vi được cam kết chống duplicate.
7. Với rev 1 ở HCM amount 100 và rev 2 sửa thành HN amount 120, mô tả update cho hai aggregate cửa sổ. Xử lý thế nào nếu có bản thứ ba cùng rev 2 nhưng amount 130?
8. Lập bộ test ít nhất tám ca, gồm duplicate canonical, concurrent partitions, conflict đến muộn, replay sau checkpoint và sửa đổi chuyển cửa sổ.

**Tiêu chí hoàn thành:** một reviewer có thể truy được vì sao mỗi khóa được chấp nhận, bị thay thế hay bị cô lập, bản nào được coi là nguồn tin cậy, liệu kết quả có tái lập qua replay và liệu các bước join/aggregate có tránh được tác động kép hay không.

## Ghi nhớ

**Cùng khóa không đồng nghĩa cùng dữ liệu, và bản ghi đến sau không nhất thiết là bản đúng.** Trong DATA_PROCESSING, khử trùng lặp cần phân biệt lặp nguyên vẹn, tương đương sau chuẩn hóa, revision hợp lệ và xung đột payload; mỗi loại phải có quyết định cùng dấu vết phù hợp. Java Collections và Stream API giúp gom và so sánh dữ liệu, nhưng chính hợp đồng identity, revision, nguồn có thẩm quyền, TTL và sink quyết định kết quả có chính xác hay không.

Khi chuyển từ batch sang streaming hoặc phân tán, hãy giữ quy tắc phân xử có thể tái lập, đồng bộ state với kết quả công bố, và kiểm chứng rằng sửa một bản ghi sẽ **thay thế hoặc hiệu chỉnh** đóng góp cũ trong aggregate. Đó là điều kiện để chống trùng lặp mà không làm mất dữ liệu đúng hoặc âm thầm che giấu dữ liệu mâu thuẫn.

