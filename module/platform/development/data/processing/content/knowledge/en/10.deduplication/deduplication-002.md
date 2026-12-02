# Chọn khóa khử trùng lặp và phạm vi duy nhất

> **Chương:** Khử trùng lặp  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Chọn khóa nhận diện sự kiện hoặc thực thể phù hợp với nghiệp vụ; xác định phạm vi duy nhất theo tenant, nguồn, đối tượng và thời gian; phân biệt bản gửi lại với bản cập nhật; thiết kế khử trùng lặp có kiểm chứng qua Java Collections, Stream API, batch, streaming và hệ xử lý phân tán.

Một hệ thống thanh toán có thể gửi cùng một thông điệp hai lần vì chưa nhận được xác nhận từ phía tiêu thụ. Một đơn hàng cũng có thể được cập nhật hai lần vì giá thay đổi hoặc bị hủy. Hai trường hợp này **không giống nhau**: bản gửi lại cần tránh tác động lặp, trong khi bản cập nhật hợp lệ phải được áp dụng theo chính sách phiên bản.

Nếu khử trùng lặp chỉ bằng **orderId**, một đơn có nhiều dòng hàng có thể mất dữ liệu. Nếu chỉ bằng **eventId** mà không xét tenant hoặc hệ thống phát sinh, hai sự kiện khác nhau có thể bị gộp nhầm. Nếu giữ **mọi eventId mãi mãi** trong HashSet của một luồng vô hạn, bộ nhớ sẽ tăng không kiểm soát.

Bài học tập trung vào câu hỏi quan trọng nhất trước khi chọn Set, Map hoặc state store: **Hai bản ghi được coi là trùng trong phạm vi nào, và tại sao?**

## 1. Đầu tiên, xác định đang muốn loại loại trùng nào

Trong DATA_PROCESSING, một pipeline có thể chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Khử trùng lặp có thể xảy ra ở nhiều cấp khác nhau:

| Loại trùng | Ví dụ | Mục tiêu | Khóa/cơ chế thường dùng |
| --- | --- | --- | --- |
| Bản phát lại sự kiện (*delivery replay*) | Hàng đợi chuyển lại cùng giao dịch vì timeout | Chỉ áp tác động sự kiện một lần | Event identity ổn định |
| Bản ghi nghiệp vụ bị nhập lặp | Một hóa đơn được import từ hai tệp | Không tạo hai hóa đơn | Business key và quy tắc nguồn |
| Dòng con bị nhân khi JOIN | Một order line xuất hiện 3 lần vì join với 3 note | Không tăng sai số item hoặc tổng tiền | Khóa dòng con, hoặc chỉnh cardinality JOIN |
| Thực thể có nhiều phiên bản | Cùng dòng hàng được sửa từ 40.00 thành 45.00 | Chọn/áp phiên bản đúng, không xóa mất cập nhật | Entity key + version/sequence |
| Bản đo trùng trong cửa sổ | Thiết bị gửi cùng measurement trong một phiên | Loại bản gửi lại thuộc phạm vi đã định | Device + measurement ID hoặc window key |
| Sự kiện trùng về ý nghĩa nhưng ID khác | Hai hệ thống ghi cùng một nghiệp vụ | Đối soát và hợp nhất có điều kiện | Business identity, source-of-truth, quy tắc xung đột |

**Khử trùng lặp** không đồng nghĩa với thao tác **distinct** trên tất cả cột, cũng không đồng nghĩa **chọn giá trị mới nhất**. Distinct dùng phép so sánh giá trị; chọn giá trị mới nhất là một dạng materialization/upsert. Chúng có thể hỗ trợ nhau, nhưng giải quyết các câu hỏi khác nhau.

### Ba định danh dễ nhầm

- **eventId / messageId:** Định danh một sự kiện logic; bản gửi lại cùng sự kiện phải giữ nguyên định danh theo hợp đồng nguồn.
- **entityId / business key:** Định danh thực thể, ví dụ orderId, shipmentId hoặc accountId; một thực thể có thể có nhiều sự kiện hợp lệ.
- **version / sequence:** Thứ tự thay đổi được nguồn đảm bảo trong một phạm vi, ví dụ số phiên bản của một order line; dùng để phân biệt bản cập nhật mới với bản cũ.

Nếu một đơn có các sự kiện Created, Paid và Refunded, việc dùng orderId để dedup cả ba sẽ loại mất các chuyển đổi trạng thái cần thiết.

## 2. Bộ dữ liệu xuyên suốt: cùng ID chưa chắc là cùng sự kiện

Xét một luồng thay đổi dòng hàng, với mỗi event là **full after-image** của dòng hàng tại phiên bản đó. Số tiền biểu diễn bằng USD có hai chữ số thập phân. Với DELETE, amount = 0.00 chỉ là giá trị placeholder; xóa phải được xác định qua trường kind.

| Dòng | tenant | source | eventId | orderId | lineId | kind | version | amount | Diễn giải |
| ---: | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | T1 | WEB | E01 | O01 | L01 | UPSERT | 1 | 40.00 | Tạo dòng hàng |
| 2 | T1 | WEB | E01 | O01 | L01 | UPSERT | 1 | 40.00 | Phát lại dòng 1 |
| 3 | T1 | WEB | E02 | O01 | L02 | UPSERT | 1 | 60.00 | Dòng hàng thứ hai |
| 4 | T1 | WEB | E03 | O01 | L01 | UPSERT | 2 | 45.00 | Cập nhật giá dòng L01 |
| 5 | T1 | WEB | E04 | O02 | L01 | UPSERT | 1 | 30.00 | Dòng L01 của đơn khác |
| 6 | T2 | WEB | E01 | O01 | L01 | UPSERT | 1 | 70.00 | E01 ở tenant khác |
| 7 | T1 | POS | E01 | O03 | L01 | UPSERT | 1 | 20.00 | E01 ở nguồn khác |
| 8 | T1 | WEB | E05 | O01 | L02 | DELETE | 2 | 0.00 | Xóa dòng L02 |
| 9 | T1 | WEB | E06 | O01 | L03 | UPSERT | 1 | 10.00 | Thêm dòng L03 |
| 10 | T1 | WEB | E07 | O02 | L01 | UPSERT | 2 | 32.00 | Cập nhật dòng O02/L01 |

**Giả định hợp đồng của fixture:** Một eventId chỉ duy nhất trong cặp **(tenant, source)**. Vì vậy các bản ghi mang E01 ở T2/WEB và T1/POS **không** phải bản phát lại của T1/WEB/E01. Trong khi đó dòng 2 là replay thật của dòng 1.

Kỳ vọng sau dedup và dựng trạng thái:

- **10 thông điệp đầu vào**, **9 event logic duy nhất**, **1 replay**.
- Dòng O01/L01 của tenant T1 có giá trị cuối 45.00, vì version 2 mới hơn version 1.
- Dòng O01/L02 của T1 đã bị xóa ở version 2; không còn đóng góp 60.00.
- Dòng O01/L03 của T1 có giá trị 10.00; tổng đơn **T1/O01 = 55.00**.
- Dòng T1/O02/L01 có giá trị cuối 32.00; **T1/O02 = 32.00**.
- Dòng T1/O03/L01 từ POS có giá trị 20.00; **T1/O03 = 20.00**.
- Dòng T2/O01/L01 có giá trị 70.00; **T2/O01 = 70.00**.
- Tổng các dòng hàng **hiện còn hiệu lực** là **177.00 USD**, không phải tổng các amount của mọi thông điệp.

Đây là ví dụ dựng **giá trị hiện tại từ full after-image**, không phải mô hình kế toán doanh thu đầy đủ. Trong thực tế, số tiền đã ghi sổ và khoản hoàn tiền có hợp đồng riêng.

~~~mermaid
flowchart TD
    A["10 thông điệp"] --> B["Kiểm tra + chuẩn hóa"]
    B --> C["Dedup theo tenant + source + eventId"]
    C -->|"Replay"| D["1 replay, không áp tác động"]
    C -->|"9 event logic"| E["Dựng state theo tenant + orderId + lineId"]
    E --> F["Chọn version hợp lệ mới nhất"]
    F --> G["Giữ tombstone DELETE"]
    G --> H["5 dòng còn hiệu lực"]
    H --> I["Group tổng theo tenant + orderId"]
~~~

## 3. “Duy nhất” luôn cần một phạm vi

Phát biểu “eventId là duy nhất” chưa đủ. Cần hỏi **duy nhất trong tập nào, trong bao lâu và do ai đảm bảo**.

| Phạm vi | Ví dụ khóa | Trường hợp hợp lý | Rủi ro nếu áp sai |
| --- | --- | --- | --- |
| Toàn hệ thống | globallyUniqueEventId | Nguồn thật sự sinh ID duy nhất toàn cục | Gộp nhầm sự kiện nếu ID chỉ duy nhất cục bộ |
| Theo tenant | (tenantId, eventId) | Mỗi tenant tự sinh eventId | Tenant A làm mất sự kiện của tenant B |
| Theo tenant và nguồn | (tenantId, sourceId, eventId) | Mỗi nguồn có không gian ID riêng | WEB/E01 bị gộp với POS/E01 |
| Theo thực thể | (tenantId, orderId, lineId) | Một dòng trạng thái hiện hành | Xóa mất nhiều phiên bản event hợp lệ |
| Theo thực thể và phiên bản | (tenantId, orderId, lineId, version) | Kiểm tra tính duy nhất version | Hai nội dung cùng version cần báo xung đột |
| Theo thao tác nghiệp vụ | (tenantId, operationType, requestId) | Idempotency của từng lệnh | Lệnh khác loại dùng cùng requestId bị nhầm |
| Theo khoảng thời gian | (deviceId, measurementId, windowId) | ID chỉ được tái sử dụng giữa các phiên đo | Loại nhầm sự kiện ở cửa sổ khác |
| Theo một file/lô | (batchId, rowId) | Nhận diện dòng vật lý để đối soát | Không nhận diện replay xuyên các lô |
| Theo partition và offset | (topic, partition, offset) | Nhận diện vị trí một bản ghi trong một log cụ thể | Không dedup được cùng event phát ở offset khác |

**Phạm vi duy nhất của event** có thể khác **phạm vi của entity**. Trong fixture, event key là tenant + source + eventId, còn dòng hàng hiện hành được định danh bởi tenant + orderId + lineId. Không nên ép cả hai mục đích vào một khóa duy nhất.

### Duy nhất theo không gian và theo thời gian

Có nguồn đảm bảo ID chỉ không lặp **trong 24 giờ**, có nguồn đảm bảo không lặp **trong vòng đời đối tượng**, và có hệ thống phát sinh ID duy nhất toàn cục. Chọn cửa sổ dedup phải dựa trên **thời gian tối đa nguồn có thể gửi lại** và yêu cầu nghiệp vụ, không dựa đơn thuần trên độ dài một cửa sổ tính metric.

Ví dụ một topic có retry/redelivery tối đa **72 giờ**. Nếu state eventId chỉ giữ 30 phút, replay sau một ngày có thể bị xem là sự kiện mới. Nếu dùng **TTL 72 giờ**, vẫn phải xét độ trễ thực tế, phục hồi từ backup và những sự kiện backfill cũ hơn; muốn replay lịch sử toàn bộ thì một TTL giới hạn có thể không đáp ứng được.

**Cùng khóa ở các thời điểm khác nhau** là vấn đề thiết kế danh tính: nếu cùng requestId được phép tái sử dụng sau một năm thì điều đó phải nằm trong hợp đồng, bao gồm cách tính ranh giới thời gian và cách xử lý replay xuyên ranh giới.

## 4. Quy trình chọn khóa khử trùng lặp

Dùng các câu hỏi theo thứ tự:

1. **Đang ngăn hành động nào bị lặp?** Ghi thanh toán, cộng tồn kho, gửi email, tạo đơn hay thêm measurement?
2. **Một lần thực hiện logic có danh tính ổn định nào?** eventId, paymentId, requestId hoặc operationId do nguồn cung cấp?
3. **Ai cấp khóa và bảo đảm gì?** Global, tenant, source, entity, phiên giao dịch hay chỉ theo kết nối?
4. **Một entity có bao nhiêu event hợp lệ?** Có tạo, cập nhật, hủy, xóa, hiệu chỉnh hay không?
5. **Cùng khóa nhưng khác payload có hợp lệ không?** Nếu là bản cập nhật, phiên bản ở đâu? Nếu không, cần fail/quarantine.
6. **Nguồn có gửi lại sau bao lâu?** TTL dedup có phù hợp với replay, backfill và vận hành phục hồi?
7. **Có nhiều nguồn hoặc tenant không?** Có phải mở rộng khóa bằng source/tenant/namespace?
8. **Khi khóa thiếu thì làm gì?** Reject, quarantine, dùng secondary key có căn cứ hay yêu cầu sửa upstream?
9. **Nếu phải chia partition, khóa nào giúp xử lý cùng identity nhất quán?**
10. **Kiểm chứng ra sao?** Có fixture độc lập chứa replay, collision, update và xung đột?

### Cây quyết định đơn giản

~~~mermaid
flowchart TD
    A["Muốn loại gì?"] --> B{"Cùng một event được phát lại?"}
    B -- "Có" --> C["Tìm event identity ổn định"]
    C --> D["Chốt phạm vi tenant/source/time"]
    D --> E["So nội dung canonical để phát hiện conflict"]
    B -- "Không" --> F{"Muốn lấy state mới nhất?"}
    F -- "Có" --> G["Entity key + version + quy tắc update/delete"]
    F -- "Không" --> H["Kiểm tra business key và ý nghĩa nhóm"]
    E --> I["Thiết kế TTL/replay và idempotent sink"]
    G --> I
    H --> I
~~~

Khi không có eventId đủ tin cậy, đừng vội dùng Hash toàn bộ payload làm thay thế. Hai hoạt động hợp lệ **có thể có nội dung giống nhau**; ví dụ cùng khách hàng mua hai lần đúng một số tiền. Gộp vì giống payload sẽ làm mất giao dịch thật.

## 5. Canonicalization: chuẩn hóa đúng nhưng không làm mờ danh tính

Một nguồn có thể gửi **“  E01 ”** hoặc **“E01”**; một giá trị tiền có thể viết **40.0** hoặc **40.00**. Nếu hợp đồng cho phép, ta có thể chuẩn hóa trước khi so sánh.

Tuy nhiên:

- **Không tự lower-case mọi ID.** Trong một số nguồn, mã “ab” và “AB” là hai thực thể khác nhau.
- **Không trim toàn bộ payload tùy ý.** Khoảng trắng có thể có nghĩa trong nội dung văn bản hoặc một phần khóa.
- **Không đồng nhất null, rỗng và thiếu trường** khi nghiệp vụ phân biệt.
- **Không so sánh tiền khác currency** hoặc đơn vị đo khác nhau trước khi chuẩn hóa đúng đại lượng.
- **Không chỉ dựa vào BigDecimal.equals** nếu chưa chuẩn hóa scale: BigDecimal của “40.0” và “40.00” có thể khác nhau theo equals mặc dù so sánh giá trị bằng compareTo cho kết quả 0.
- **Không dùng phép nối chuỗi không phân tách** để tạo composite key. Ví dụ (“AB”, “C”) và (“A”, “BC”) đều thành “ABC”. Dùng record/tuple hoặc encoding có chiều dài rõ ràng.
- **Không xem hash là bằng chứng tuyệt đối không xung đột.** Hash dùng để tối ưu so sánh cần xem xét collision, thuật toán, phiên bản và việc xác minh khi yêu cầu chính xác tuyệt đối.

Có hai lớp kiểm tra nên tách:

**Kiểm tra cùng sự kiện (identity):** Cùng tenant + source + eventId thì có phải cùng một thay đổi logic không?

**Kiểm tra cùng nội dung (equivalence):** Nếu cùng identity, after-image hoặc các trường nghiệp vụ có tương đương theo canonicalization và phiên bản schema đã công bố không?

Nếu identity giống nhưng nội dung khác, cần báo **CONFLICT_EVENT_ID**, không tự chọn ngẫu nhiên một bản rồi gọi là replay.

### Dữ liệu trùng nhưng không nên bị loại

Ví dụ khách hàng gửi hai lệnh mua sản phẩm A, mỗi lệnh 40.00 USD, ở hai lần bấm khác nhau và có **hai operationId khác nhau**. Chúng có thể là hai giao dịch thật. Dùng (customerId, amount, productId) làm dedup key sẽ làm mất một giao dịch hợp lệ.

Ngược lại, người dùng bấm lại **cùng một lệnh** do timeout và client giữ nguyên idempotency key, server cần trả lại cùng kết quả thay vì tạo giao dịch mới.

**Idempotency key** thể hiện danh tính một **yêu cầu logic**, không phải bằng chứng rằng mọi yêu cầu có cùng giá trị tham số đều là một yêu cầu.

## 6. Replay, update, correction và conflict là bốn quyết định khác nhau

| Tình huống | Identity | Nội dung | Hành động đúng theo hợp đồng |
| --- | --- | --- | --- |
| Replay | Cùng event key | Cùng nội dung canonical | Bỏ tác động lặp |
| Conflict | Cùng event key | Khác nội dung canonical | Báo lỗi/quarantine hoặc áp cơ chế sửa nguồn được thẩm định |
| Update | Event key khác; cùng entity key | Version mới hơn | Áp cập nhật hợp lệ |
| Stale update | Event key khác; cùng entity key | Version cũ hơn state hiện hành | Không ghi đè bản mới; có thể ghi log đến muộn |
| Same-version collision | Event key khác; cùng entity key/version | Nhiều thay đổi cạnh tranh | Báo vi phạm thứ tự hoặc giải quyết theo hợp đồng |
| Delete | Event key mới; cùng entity key | Tombstone/version mới | Xóa projection nhưng giữ đủ dấu phiên bản |
| Business correction | Event mới hoặc bản điều chỉnh có quan hệ tới event cũ | Có thể sửa metric đã công bố | Recompute/retract hoặc bút toán điều chỉnh |

Với **full after-image**, một bản có version lớn nhất có thể xác định state mới nhất nếu version bảo đảm thứ tự và snapshot đủ trường. Với **delta** (“cộng thêm 5”, “trừ 2”), không được chỉ chọn bản version lớn nhất, vì phải áp các thay đổi cần thiết đúng một lần và theo thứ tự phù hợp.

### Bản xóa và nguy cơ hồi sinh

Giả sử dòng O01/L02 bị xóa tại version 2. Nếu bỏ hẳn dấu xóa khỏi state rồi nhận muộn version 1, dòng ấy có thể xuất hiện lại. Để tránh **resurrection**, có thể giữ tombstone với version 2 đủ lâu, hoặc dùng nguồn/sink có bảo đảm order/version tương đương. Cần thống nhất retention theo replay và thời gian sửa dữ liệu.

## 7. Java 17: hai khóa khác nhau cho dedup event và trạng thái dòng hàng

Ví dụ Java sau thể hiện rõ:

- **EventKey = (tenantId, sourceId, eventId)** để chặn bản gửi lại.
- **LineKey = (tenantId, orderId, lineId)** để dựng trạng thái hiện hành của dòng hàng.
- **version** để chọn full after-image mới nhất và ngăn ghi đè bằng bản cũ.
- **DELETE** để giữ tombstone và loại dòng đã xóa khỏi tổng.
- **BigDecimal** để tránh lỗi biểu diễn thập phân khi tính tiền.
- **Collections/Stream API** để xử lý nhóm và tổng.

Đây là bài tập trên **một batch hữu hạn**. Nó không giả định Java Stream API cung cấp checkpoint hoặc exactly-once cho hệ streaming ngoài đời.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class DedupScopeDemo {
    enum Kind { UPSERT, DELETE }

    record RawChange(
        String tenantId, String sourceId, String eventId,
        String orderId, String lineId, long version,
        Kind kind, String amountText
    ) {}

    record EventKey(
        String tenantId, String sourceId, String eventId
    ) {}

    record LineKey(
        String tenantId, String orderId, String lineId
    ) {}

    record OrderKey(String tenantId, String orderId) {}

    record Change(
        EventKey eventKey, LineKey lineKey, long version,
        Kind kind, BigDecimal amount
    ) {}

    record DedupResult(List<Change> uniqueEvents, int replayCount) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value.trim();
    }

    static Change normalize(RawChange raw) {
        Objects.requireNonNull(raw, "raw");
        String tenant = required(raw.tenantId(), "tenantId");
        String source = required(raw.sourceId(), "sourceId");
        String eventId = required(raw.eventId(), "eventId");
        String orderId = required(raw.orderId(), "orderId");
        String lineId = required(raw.lineId(), "lineId");

        if (raw.version() < 1 || raw.kind() == null) {
            throw new IllegalArgumentException(
                "Invalid version or kind"
            );
        }

        // Scale chung giúp so payload canonical bằng record.equals.
        BigDecimal amount = new BigDecimal(
            required(raw.amountText(), "amountText")
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (raw.kind() == Kind.UPSERT && amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "UPSERT requires positive amount"
            );
        }
        if (raw.kind() == Kind.DELETE && amount.signum() != 0) {
            throw new IllegalArgumentException(
                "DELETE requires placeholder amount 0.00"
            );
        }

        return new Change(
            new EventKey(tenant, source, eventId),
            new LineKey(tenant, orderId, lineId),
            raw.version(), raw.kind(), amount
        );
    }

    static DedupResult dedupEvents(List<RawChange> rows) {
        Map<EventKey, Change> seen = new LinkedHashMap<>();
        int replay = 0;

        for (RawChange row : rows) {
            Change change = normalize(row);
            Change first = seen.putIfAbsent(
                change.eventKey(), change
            );
            if (first == null) {
                continue;
            }
            if (first.equals(change)) {
                replay++;
            } else {
                // Fail entire batch: không publish bản đầu tùy ý.
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + change.eventKey()
                );
            }
        }
        return new DedupResult(
            List.copyOf(seen.values()), replay
        );
    }

    static Map<LineKey, Change> materialize(
            List<Change> events) {
        Map<LineKey, Change> latest = new HashMap<>();

        for (Change event : events) {
            LineKey key = event.lineKey();
            Change previous = latest.get(key);

            if (previous == null ||
                    event.version() > previous.version()) {
                latest.put(key, event);
            } else if (event.version() == previous.version()) {
                // Hợp đồng yêu cầu một change logic cho mỗi version.
                throw new IllegalStateException(
                    "CONFLICT_LINE_VERSION: " + key
                );
            }
            // Event version nhỏ hơn là trạng thái cũ,
            // không được ghi đè state có version cao hơn.
        }
        return latest;
    }

    static Map<OrderKey, BigDecimal> totalsByOrder(
            Map<LineKey, Change> latest) {
        return latest.values().stream()
            .filter(event -> event.kind() == Kind.UPSERT)
            .collect(Collectors.groupingBy(
                event -> new OrderKey(
                    event.lineKey().tenantId(),
                    event.lineKey().orderId()
                ),
                Collectors.reducing(
                    BigDecimal.ZERO, Change::amount, BigDecimal::add
                )
            ));
    }

    static RawChange upsert(
        String tenant, String source, String eventId,
        String order, String line, long version, String amount
    ) {
        return new RawChange(
            tenant, source, eventId, order, line, version,
            Kind.UPSERT, amount
        );
    }

    static RawChange delete(
        String tenant, String source, String eventId,
        String order, String line, long version
    ) {
        return new RawChange(
            tenant, source, eventId, order, line, version,
            Kind.DELETE, "0.00"
        );
    }

    public static void main(String[] args) {
        List<RawChange> raw = List.of(
            upsert("T1", "WEB", "E01", "O01", "L01", 1, "40.00"),
            upsert("T1", "WEB", "E01", "O01", "L01", 1, "40.00"),
            upsert("T1", "WEB", "E02", "O01", "L02", 1, "60.00"),
            upsert("T1", "WEB", "E03", "O01", "L01", 2, "45.00"),
            upsert("T1", "WEB", "E04", "O02", "L01", 1, "30.00"),
            upsert("T2", "WEB", "E01", "O01", "L01", 1, "70.00"),
            upsert("T1", "POS", "E01", "O03", "L01", 1, "20.00"),
            delete("T1", "WEB", "E05", "O01", "L02", 2),
            upsert("T1", "WEB", "E06", "O01", "L03", 1, "10.00"),
            upsert("T1", "WEB", "E07", "O02", "L01", 2, "32.00")
        );

        DedupResult result = dedupEvents(raw);
        Map<LineKey, Change> latest =
            materialize(result.uniqueEvents());

        Map<OrderKey, BigDecimal> totals = totalsByOrder(latest);
        BigDecimal grandTotal = totals.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long activeLines = latest.values().stream()
            .filter(event -> event.kind() == Kind.UPSERT)
            .count();

        System.out.println("raw=" + raw.size());
        System.out.println(
            "uniqueEvents=" + result.uniqueEvents().size()
            + ", replays=" + result.replayCount()
        );
        System.out.println("activeLines=" + activeLines);
        totals.entrySet().stream()
            .sorted(Comparator.comparing(
                entry -> entry.getKey().tenantId() + "/"
                    + entry.getKey().orderId()
            ))
            .forEach(entry -> System.out.println(
                entry.getKey() + "=" + entry.getValue()
            ));
        System.out.println("total=" + grandTotal);
    }
}
~~~

Kết quả trọng tâm:

~~~text
raw=10
uniqueEvents=9, replays=1
activeLines=5
OrderKey[tenantId=T1, orderId=O01]=55.00
OrderKey[tenantId=T1, orderId=O02]=32.00
OrderKey[tenantId=T1, orderId=O03]=20.00
OrderKey[tenantId=T2, orderId=O01]=70.00
total=177.00
~~~

**Giải thích:** E01 của T1/WEB bị phát lại nên chỉ giữ một event. E01 của T2/WEB và T1/POS vẫn là hai sự kiện hợp lệ, vì chúng nằm ở phạm vi ID khác. E03 nâng giá O01/L01 từ 40.00 lên 45.00. E05 xóa O01/L02; phần materialize vẫn giữ bản DELETE version 2, nhưng bước tổng hợp chỉ chọn các dòng UPSERT còn hiệu lực.

### Vì sao ví dụ không chỉ dùng distinct hoặc Set?

Dùng Set của **mọi RawChange** chỉ phát hiện các record giống hệt nhau; nó không chứng minh được hai bản có cùng eventId nhưng nội dung mâu thuẫn. Dùng Set của **eventId** đơn lẻ sẽ bỏ nhầm các bản E01 thuộc tenant hoặc nguồn khác. Dùng Set của **LineKey** sẽ bỏ mất E03, E05 và E07 dù đó là cập nhật hợp lệ.

Trong code:

1. **LinkedHashMap theo EventKey** khử trùng lặp sự kiện, phát hiện xung đột payload và giữ một thứ tự ổn định để kiểm tra.
2. **HashMap theo LineKey** tạo trạng thái từ full after-image đã dedup.
3. **Version** ngăn bản cũ ghi đè state mới, nhưng không thay thế nhu cầu kiểm tra eventId.
4. **Stream API** dùng filter, groupingBy và reducing khi tính tổng từ state có khóa đúng.
5. **BigDecimal** và scale chuẩn giúp so giá trị và cộng tiền nhất quán theo hợp đồng decimal.

**Phạm vi của code:** Một batch có dữ liệu hữu hạn, phiên bản tăng đáng tin cậy và event payload chứa toàn bộ trạng thái cần dựng. Không có join đa tiền tệ, hoàn tiền, state ngoài bộ nhớ, offset, checkpoint, watermark hay transactional sink. Đây là mô hình giảng dạy để phân biệt **dedup event** với **materialize entity state**.

### Thử một xung đột thực tế

Thêm vào cuối danh sách một bản:

~~~java
upsert("T1", "WEB", "E03", "O01", "L01", 2, "46.00")
~~~

Nó có cùng **EventKey = (T1, WEB, E03)** với bản 45.00 nhưng nội dung khác. Hàm dedupEvents phải ném **CONFLICT_EVENT_ID** và không publish một kết quả dựa trên bản “gặp đầu tiên”. Nếu cùng dòng hàng có một thay đổi giá thật từ 45.00 sang 46.00, nguồn phải gửi **eventId mới và version mới** (hoặc một cơ chế correction được mô tả rõ).

## 8. Thứ tự xử lý có ảnh hưởng khi nào?

Không phải mọi phép dedup đều bất biến theo thứ tự.

**Trường hợp payload giống nhau:** Bản replay ở đầu hay cuối không đổi tập event logic nếu cùng event key và cùng canonical payload.

**Trường hợp payload mâu thuẫn:** Nếu policy là “first wins”, đổi thứ tự đầu vào có thể đổi kết quả. Vì vậy, với dữ liệu tài chính hoặc trạng thái quan trọng, cần phát hiện và xử lý conflict thay vì chọn ngầm bản đầu/cuối.

**Trường hợp event khác nhau cùng entity:** Chọn latest state dựa trên **version đáng tin cậy**, không dựa vào thứ tự một worker nhận thông điệp. Điều này đặc biệt quan trọng khi xử lý phân tán hoặc replay.

**Trường hợp delta:** Cộng +5 và -2 chỉ có thể cho tổng đúng nếu cả hai được áp đúng một lần và có trạng thái nền phù hợp; nhiều phép cập nhật khác còn phụ thuộc thứ tự. Một state store chỉ giữ “version lớn nhất đã thấy” và bỏ qua mọi version nhỏ hơn có thể làm mất **delta còn thiếu**.

### Bản ghi trễ không tự là bản trùng

Một event xảy ra lúc 09:04 nhưng đến lúc 09:10 có thể là **sự kiện hợp lệ đến muộn**, không phải duplicate. Hãy đánh giá hai trục khác nhau:

- **Identity:** Event đã được xử lý trước đó chưa?
- **Timeliness:** Event thuộc cửa sổ nghiệp vụ nào và còn được phép sửa kết quả không?

Sự kiện **vừa trùng vừa đến muộn** có thể được phân loại theo một reason chính và nhiều findings phụ, nhưng quy tắc ưu tiên phải minh bạch để số đếm theo nhánh đối soát được.

## 9. Batch: chọn một phạm vi snapshot có thể tái tạo

Trong batch, một tập đầu vào hữu hạn giúp kiểm chứng dedup bằng số đếm và bảng đối chiếu. Quy trình:

1. **Chốt input:** Snapshot nguồn, file checksum, batchId, ranh giới offset/transaction và phiên bản schema.
2. **Chuẩn hóa:** Mã định danh, kiểu dữ liệu, đơn vị, timezone, phiên bản quy tắc.
3. **Xác định identity:** Composite key theo hợp đồng, không dựa vào vị trí của dòng trong file trừ khi mục tiêu là nhận diện dòng vật lý.
4. **Phân loại:** Unique, replay, conflicting-key, invalid; phân biệt filtered hợp lệ ở bước nghiệp vụ.
5. **Dựng state/aggregate:** Nếu cần latest state, áp version hoặc event sourcing theo đúng loại sự kiện.
6. **Đối soát:** Số dòng, số khóa duy nhất, tổng kết quả và số lý do loại.
7. **Ghi đích:** Merge/upsert hoặc replace snapshot/partition có khả năng chạy lại an toàn.
8. **Reprocess:** Dùng cùng input và ruleVersion cho kết quả tương đương; chỉ công bố khi batch đủ điều kiện.

### SQL minh họa cho kiểm tra khóa và xung đột

Giả sử một bảng raw chứa tenant_id, source_id, event_id, payload_hash và batch_id. Bước đầu có thể nhóm để phát hiện khóa xuất hiện nhiều lần:

~~~sql
SELECT
    tenant_id,
    source_id,
    event_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT payload_hash) AS distinct_payload_hashes
FROM raw_events
WHERE batch_id = :batch_id
GROUP BY tenant_id, source_id, event_id
HAVING COUNT(*) > 1;
~~~

**Diễn giải:** Nếu distinct_payload_hashes > 1, các payload có khả năng mâu thuẫn và cần kiểm tra theo canonicalization. Nếu bằng 1, **chưa đủ để khẳng định hoàn toàn giống nhau** khi có hash collision hoặc khi hashing không bao phủ hết trường nghiệp vụ. Với dữ liệu quan trọng, so sánh nội dung canonical và các trường identity/version theo hợp đồng.

Trong nhiều engine, có thể dùng ROW_NUMBER() OVER (PARTITION BY tenant_id, source_id, event_id ORDER BY ...) để giữ một bản cho mỗi key. Nhưng **ORDER BY phải có ý nghĩa và ổn định**, không dùng thứ tự nhập ngẫu nhiên để giải quyết xung đột thật. Phân loại conflict trước khi lựa chọn bản giữ lại.

**Cảnh báo về batchId:** Nếu một event được nhận trong hai batch khác nhau, dùng (batchId, eventId) làm identity sẽ coi hai bản là hai sự kiện khác nhau. batchId thích hợp để nhận diện **lần ingest**, không phải lúc nào cũng là một phần của khóa sự kiện nghiệp vụ.

## 10. Streaming: cửa sổ dedup khác cửa sổ tính metric

Một hệ thống streaming có thể có:

- **Cửa sổ metric:** Ví dụ 5 phút theo event time để đếm số đơn được thanh toán.
- **Khoảng dedup:** Ví dụ 72 giờ để chặn một event có thể được gửi lại.
- **Allowed lateness:** Ví dụ 10 phút cho phép cập nhật kết quả của cửa sổ metric đã phát.
- **TTL state:** Thời gian lưu eventId và state dòng hàng; phải đủ để hỗ trợ replay/correction theo hợp đồng.

Bốn giá trị đó **không buộc phải bằng nhau**. Việc dùng TTL 5 phút chỉ vì window metric 5 phút có thể khiến một replay sau 6 phút được tính thành một sự kiện mới.

~~~mermaid
flowchart LR
    A["Event stream"] --> B["Validate + normalize"]
    B --> C["Dedup keyed state theo EventKey"]
    C -->|"Replay"| R["Counter duplicate"]
    C -->|"Unique event"| D["Materialize theo LineKey/version"]
    D --> E["Event-time window / aggregate"]
    E --> F["Upsert result + revision"]
    B --> X["Quarantine invalid/conflict"]
    C --> S["Checkpoint state/offset"]
~~~

### 10.1. Chọn TTL bằng mô hình rủi ro

Giả sử bên gửi có thể retry đến 24 giờ, nhưng tổ vận hành đôi khi replay topic sau sự cố 5 ngày. Một TTL dedup 24 giờ **chỉ** bảo vệ phạm vi gửi lại bình thường; không bảo vệ replay vận hành 5 ngày. Có thể:

- Tăng TTL và chấp nhận chi phí state.
- Dùng idempotency ở sink với khóa bền vững theo thời gian nghiệp vụ.
- Rebuild từ snapshot và log theo phiên bản, không cộng dồn một cách không kiểm soát.
- Giới hạn rõ hỗ trợ replay/backfill; nếu chạy lại quá phạm vi, dùng quy trình rebuild/replace thay vì tiếp tục append.

Không có TTL tối ưu chung. Chọn dựa trên bảo đảm thực tế của nguồn, thời gian lưu log, allowed lateness, chi phí lưu state và nguy cơ sai khi phát lại.

### 10.2. Khóa trùng trong một cửa sổ có thể là hai sự kiện hợp lệ

Một thiết bị gửi measurementId = 17 lúc 09:01 và tái sử dụng số 17 lúc 10:01 vì bộ đếm reset sau mỗi giờ. Nếu hợp đồng nói measurementId chỉ duy nhất trong **phiên hoạt động**, khóa cần bao gồm sessionId hoặc scope equivalent. Dùng (deviceId, measurementId) mà bỏ sessionId sẽ gộp nhầm hai lần đo.

Ngược lại, nếu một event được gửi lại sau khi sang cửa sổ metric khác, đưa windowId vào event key có thể làm cùng event trở thành **hai danh tính** và bị tính hai lần. Vì vậy phải hỏi: windowId là một phần **danh tính do nguồn xác lập** hay chỉ là thuộc tính do hệ xử lý gán tại thời điểm tính toán?

### 10.3. Watermark không thay thế định danh

Watermark ước lượng tiến độ event time để quyết định khi nào kích hoạt hoặc chốt cửa sổ theo policy. Nó không khẳng định một bản ghi chưa xuất hiện trước đây hay nguồn đã gửi đủ tất cả sự kiện. Dedup vẫn cần event identity và state thích hợp; xử lý late event cần policy riêng.

## 11. Phân tán: khóa ảnh hưởng vị trí state

Nếu hai bản của cùng một EventKey được phân tán tới hai worker không chia sẻ state, mỗi worker có thể coi bản mình nhận là unique. Kết quả là tác động bị nhân đôi.

Một chiến lược phổ biến:

1. Phân vùng hoặc repartition theo **EventKey** để dedup sự kiện.
2. Sau dedup, có thể repartition theo **LineKey** để dựng trạng thái mới nhất của dòng hàng.
3. Sau materialize, có thể group hoặc shuffle theo **OrderKey** để tính tổng đơn.

~~~mermaid
flowchart LR
    A["Source partitions"] --> B["Shuffle theo EventKey"]
    B --> C["Dedup event state"]
    C --> D["Shuffle theo LineKey"]
    D --> E["Current line state"]
    E --> F["Group theo OrderKey"]
    F --> G["Aggregate và sink"]
~~~

Mỗi lần repartition có chi phí shuffle mạng, phân phối key và checkpoint. Nếu khóa bị lệch (hot key), một worker có thể trở thành nút nghẽn. Không đổi EventKey thành một khóa rộng hoặc hẹp tùy tiện chỉ để phân tải nếu làm mất bảo đảm dedup.

**Source offset không phải mặc nhiên là event identity.** Một sự kiện phát lại có thể nằm ở offset mới trong cùng topic; offset định danh vị trí log, không đồng nhất một giao dịch logic. Nó vẫn hữu ích để theo dõi tiến độ đọc và đối soát dữ liệu đã tiêu thụ.

## 12. Đếm bản trùng, kết quả hợp lệ và trạng thái công bố

Một hệ thống nên theo dõi ít nhất ba nhóm số liệu:

| Nhóm | Ví dụ metric | Câu hỏi |
| --- | --- | --- |
| Dòng nguồn / xử lý | received_rows, processing_attempts | Có bao nhiêu thông điệp được nhận/xử lý? |
| Quyết định dedup | unique_events, replay_events, conflicting_keys | Bao nhiêu identity logic và trường hợp xung đột? |
| Trạng thái và đích | active_entities, output_upserts, sink_failures | Kết quả sau materialize và sau ghi ra ngoài thế nào? |

Trên fixture không có invalid hoặc conflict:

\[
N_{\text{raw}} =
N_{\text{unique events}} + N_{\text{replay}}
= 9 + 1 = 10
\]

Nhưng:

\[
N_{\text{unique events}} = 9 \neq N_{\text{active lines}} = 4
\]

vì event cập nhật, xóa và nhiều event trong các nguồn khác nhau không tương đương số dòng trạng thái còn hiệu lực.

### Một sự kiện có thể được xử lý nhiều lần nhưng chỉ có hiệu lực một lần

Khi worker crash sau ghi sink nhưng trước khi xác nhận offset, sự kiện có thể bị xử lý lại. Cần phân biệt **attempt counter** với **logical committed effect**.

Các cơ chế phối hợp có thể gồm:

- Checkpoint state và offset nhất quán.
- Sink upsert/transactional theo khóa phù hợp và version.
- Một bảng idempotency có ràng buộc duy nhất cho operationId.
- Replay theo batch snapshot rồi replace kết quả, thay vì cộng tăng vô điều kiện.
- Đối soát đầu ra với tập event logic từ nguồn chuẩn.

Bật một tùy chọn “exactly-once” trong framework không bảo đảm end-to-end nếu sink ngoài framework không tham gia giao dịch hoặc không có idempotency phù hợp.

## 13. Đừng dùng kỹ thuật xấp xỉ để xóa sự kiện quan trọng

Một số cấu trúc dữ liệu như **Bloom filter** có thể kiểm tra khả năng một khóa đã thấy với bộ nhớ nhỏ. Tuy nhiên Bloom filter thường có **false positive**: có thể báo “đã thấy” dù khóa mới thực sự chưa từng xuất hiện.

Nếu dùng Bloom filter như **nguồn quyết định duy nhất** để loại giao dịch thanh toán, false positive có thể làm mất giao dịch hợp lệ. Cách an toàn hơn khi cần exact:

1. Dùng Bloom filter làm bộ lọc sơ bộ để giảm truy vấn.
2. Khi filter báo “có thể đã tồn tại”, xác nhận bằng **state store hoặc unique index chính xác**.
3. Chỉ loại khi nguồn xác thực exact kết luận cùng identity đã được xử lý.
4. Vẫn phải xử lý conflict payload, TTL và nguồn gửi lại ngoài phạm vi retention.

**HyperLogLog** dùng để ước lượng số phần tử distinct, không cho biết chính xác **phần tử nào** đã xuất hiện. Nó hữu ích cho dashboard cardinality, không phải một cơ chế authoritative dedup để quyết định có bỏ từng event hay không.

### Hash payload không phải khóa nghiệp vụ

Một hash trên (customerId, amount, productId) có thể giống nhau cho hai giao dịch khác nhau. Một hash trên toàn payload cũng có thể thay đổi khi timestamp ingest hoặc trường metadata không quan trọng thay đổi. Chọn identity bằng **quy tắc nghiệp vụ**, chỉ dùng hash như công cụ tối ưu so nội dung khi có ràng buộc rõ ràng.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Chỉ dùng eventId dù ID duy nhất theo nguồn | Gộp nhầm event giữa WEB/POS | Thêm source namespace |
| Bỏ tenantId | Gộp dữ liệu các tenant | Dùng khóa ghép tenant + identity |
| Dùng orderId để dedup event | Mất các cập nhật hợp lệ | Dùng event identity; orderId dành cho state |
| Dùng lineId không có orderId | Trộn dòng hàng của nhiều đơn | Dùng parent key + child key |
| Dùng toàn payload để dedup | Gộp lệnh khác nhau nhưng giống giá trị | Dùng request/event ID nghiệp vụ |
| Coi same key + changed payload là duplicate | Che conflict | Xác minh và quarantine xung đột |
| Chọn bản đến sau là mới nhất | Sai khi sự kiện đến không theo thứ tự | Dùng version/sequence đáng tin |
| Xóa state cùng tombstone ngay lập tức | Bản cũ có thể làm hồi sinh thực thể | Giữ delete marker và version |
| TTL dựa bằng độ dài window metric | Replay muộn bị tính lại | Chọn TTL theo retry/backfill policy |
| Dùng offset làm event identity | Replay ở offset khác bị tính hai lần | Event key ổn định của nguồn |
| Dùng Bloom filter để drop exact | False positive mất event hợp lệ | Xác nhận bằng exact state/index |
| Cập nhật tổng rồi mới kiểm tra replay | Double count | Dedup trước khi áp delta/aggregate |
| Dùng parallelStream với Set không an toàn | Race condition, kết quả khó tái tạo | State có đồng bộ hoặc xử lý keyed |
| Không version hóa quy tắc normalize | Replay mới ra khóa khác | Pin ruleVersion và có chiến lược migration |
| Không phân biệt attempt vs committed count | Metrics không khớp nguồn | Định nghĩa mẫu số và ranh giới commit |

## 15. Kiểm thử đúng phạm vi khóa và đúng kết quả

Một bộ kiểm thử tốt phải có **trùng thực, trùng giả, thay đổi hợp lệ và xung đột**.

| Kiểm thử | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Replay cùng scope | T1/WEB/E01 xuất hiện hai lần giống | Một event unique, một replay |
| Cùng eventId khác tenant | T1/WEB/E01 và T2/WEB/E01 | Hai event unique |
| Cùng eventId khác source | T1/WEB/E01 và T1/POS/E01 | Hai event unique |
| Một order nhiều line | O01/L01 và O01/L02 | Hai dòng trạng thái trước xóa |
| Nhiều order cùng lineId | O01/L01 và O02/L01 | Không gộp thành một dòng |
| Event mới cùng line, version mới | E03 v2 sau E01 v1 | L01 giữ 45.00 |
| Event mới version cũ đến muộn | v1 sau v2 | Không ghi đè state v2 |
| DELETE v2 | O01/L02 bị xóa | L02 không đóng góp tổng |
| Replay bản DELETE | Cùng EventKey và payload DELETE | Không xóa hai lần; tombstone giữ version |
| Conflict event key | E03 cùng scope, giá 45 và 46 | Báo conflict, không publish tùy ý |
| Conflict entity/version | Hai event khác cùng LineKey/version | Báo vi phạm hợp đồng |
| Canonical decimal | 40.0 và 40.00 theo quy tắc scale | So tương đương nếu cùng event |
| Khóa thiếu | eventId trống | Invalid/quarantine, không đoán ID |
| Sai timezone hoặc ký hiệu ID | Các biến thể nguồn | Theo chính sách canonicalization cụ thể |
| TTL hết hạn | Replay sau thời hạn giữ state | Hành vi đúng theo policy hoặc rebuild |
| Crash trước ack | Event được gửi lại | Không nhân đôi tác động sink |
| Repartition | Hai bản cùng EventKey sang worker mới | Dedup nhất quán |
| Dữ liệu khác currency | USD và VND | Không cộng trực tiếp |
| Đổi thứ tự input sau khi chuẩn hóa | Full after-image, version đúng | Cùng state cuối |
| Delta thiếu version | Mất thay đổi trung gian | Không khẳng định state đúng |

### Bất biến đối soát cho fixture

Từ 10 dòng nguồn:

~~~text
rawRows = 10
uniqueEventKeys = 9
replays = 1
conflicts = 0
currentLineStateKeys = 6
activeLineKeys = 5
deletedLineKeys = 1
orderTotals:
  T1/O01 = 55.00 USD
  T1/O02 = 32.00 USD
  T1/O03 = 20.00 USD
  T2/O01 = 70.00 USD
grandTotal = 177.00 USD
~~~

Nếu có **conflict**, không tự coi một trong hai nội dung là bản hợp lệ. Bất biến đếm dòng vẫn có thể được giữ bằng cách phân loại mỗi dòng theo quy tắc ưu tiên, nhưng **kết quả nghiệp vụ của một khóa đang xung đột** cần được cô lập hoặc gắn trạng thái chưa chốt.

### Test tính bất biến theo thứ tự

Tạo nhiều hoán vị của fixture mà không thay danh tính/payload. Trên dữ liệu không xung đột và event là full after-image với version đáng tin, sau dedup và materialization phải thu được cùng tập line state. Thứ tự in có thể khác nếu dùng HashMap; hãy so Map theo khóa hoặc sort đầu ra.

Với delta/patch có phụ thuộc thứ tự, test phải kiểm tra chính sách buffer/replay đầy đủ, không đòi phép chọn version lớn nhất mang lại kết quả đúng.

## 16. Cân nhắc chi phí, backpressure và quan sát

Một khóa dedup càng rộng phạm vi thời gian thì state có thể càng lớn. Với nguồn 1 triệu event unique mỗi giờ và retention 72 giờ, cần khả năng giữ và truy vấn cỡ **72 triệu khóa** (giả định tốc độ đều, chưa tính replay/cleanup), điều này không phù hợp với một HashSet đơn giản trong RAM của một worker.

Những lựa chọn vận hành:

- **In-memory Set/Map:** Phù hợp dữ liệu batch nhỏ hoặc state giới hạn; đơn giản và nhanh, nhưng không tự bền vững qua restart.
- **Database unique index:** Phù hợp ràng buộc chính xác và idempotency ở sink; cần tính latency và tải ghi/tranh chấp.
- **State store phân tán:** Phù hợp luồng dài, khóa phân vùng và checkpoint; cần chính sách TTL/compaction/recovery.
- **Snapshot + changelog:** Phù hợp materialization và replay có kiểm soát; phải phối hợp ranh giới snapshot/log.
- **Batch external sort/grouping:** Phù hợp tập lớn vượt RAM; đổi chi phí I/O lấy khả năng xử lý.

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| input_events_total | Số lần nhận/đọc nguồn trong phạm vi metric |
| unique_events_total | Số quyết định event mới |
| replay_events_total | Số bản gửi lại với cùng identity và payload |
| conflicting_event_keys_total | Số xung đột theo event identity |
| stale_updates_total | Số bản cập nhật có version cũ |
| dedup_state_entries | Số khóa dedup đang giữ |
| dedup_lookup_latency | Độ trễ truy vấn state |
| dedup_ttl_evictions_total | Số khóa hết hạn theo policy |
| source_to_publish_lag | Độ trễ từ nguồn tới kết quả chốt |
| checkpoint_failure_total | Lỗi checkpoint |
| sink_retry_total | Số lần thử lại ghi sink |

Không sử dụng eventId, orderId hoặc payload làm nhãn metrics có cardinality cao. Lưu chi tiết theo event ở bảng/log có retention và quyền truy cập phù hợp.

Khi sink chậm, **backpressure** giúp giảm nhịp xử lý, nhưng làm tăng lag và có thể kéo dài khoảng replay thực tế. Nếu TTL chỉ tính theo giả định hệ thống luôn có độ trễ thấp, sự cố kéo dài có thể khiến state hết hạn trước khi bản gửi lại được xử lý. Cần đưa khả năng quá tải/phục hồi vào thiết kế phạm vi dedup.

## 17. Bài thực hành từ đơn giản đến phân tán

### Bài 1 — Phân biệt danh tính

Từ fixture, xác định những dòng có cùng eventId nhưng **không** là replay; giải thích vì sao. Viết EventKey và LineKey đúng phạm vi.

**Đạt khi:** Tính được 9 event unique và 1 replay, không loại nhầm E01 của T2 hoặc POS.

### Bài 2 — Java Collections và Stream API

Cài chương trình phần 7; bổ sung bộ đếm xung đột và danh sách khóa bị loại. Thử normalize giá “40.0” thành “40.00” theo quy tắc scale. Thêm case cùng khóa, payload khác.

**Đạt khi:** Có hành vi rõ cho canonical equivalence và conflict; không phát hành kết quả của khóa mâu thuẫn.

### Bài 3 — State theo entity/version

Thêm UPSERT version 3 cho O01/L01, rồi thử nhận lại version 2 sau đó. Thêm DELETE version 4 và thử replay bản version 1. Xác minh tombstone chặn hồi sinh.

**Đạt khi:** State luôn tuân theo version và event identity, không phụ thuộc thứ tự nhận với full after-image.

### Bài 4 — Batch SQL và đối soát

Nạp fixture vào bảng raw, nhóm theo tenant/source/eventId để tìm replay và conflict, dựng latest state theo (tenant, orderId, lineId, version). So kết quả Java và SQL trên cùng snapshot.

**Đạt khi:** Cùng tập khóa trạng thái cuối, 5 dòng hoạt động, tổng 177.00 USD; các trường hợp xung đột không bị chọn ngầm bởi ROW_NUMBER.

### Bài 5 — Streaming với hai cửa sổ khác nhau

Thiết kế metric 5 phút event time, dedup state 48 giờ và allowed lateness 10 phút. Cho một sự kiện được gửi lại sau 20 phút và một sự kiện mới đến muộn. Định nghĩa cách phân loại.

**Đạt khi:** Không coi sự kiện mới đến muộn là replay và không coi bản replay sau cửa sổ metric là sự kiện mới.

### Bài 6 — Retry, phân tán và TTL

Partition theo EventKey để dedup, repartition theo LineKey để dựng state. Gây crash sau khi ghi sink nhưng trước khi xác nhận offset; mô phỏng TTL hết hạn và thử replay một lô lịch sử.

**Đạt khi:** Có bằng chứng từ checkpoint/state/sink rằng kết quả không tăng sai; nếu replay vượt phạm vi bảo đảm, hệ thống chuyển sang quy trình rebuild thay vì âm thầm cộng thêm.

## 18. Checklist trước khi vận hành

- [ ] Đã xác định chính xác **loại bản trùng** cần loại.
- [ ] Khóa sự kiện khác khóa thực thể và khác khóa phiên bản.
- [ ] Phạm vi duy nhất theo tenant, source, operation, entity và thời gian được ghi trong hợp đồng.
- [ ] Key do nguồn nào cấp và có ổn định qua retry/replay không.
- [ ] Có canonicalization có phiên bản, không làm mất ý nghĩa khóa.
- [ ] Cùng key khác payload được nhận diện là conflict, không tự coi là replay.
- [ ] Cập nhật, delete và late event được phân biệt với duplicate.
- [ ] Với delta, có bảo đảm xử lý các thay đổi cần thiết đúng thứ tự và đúng một lần.
- [ ] Batch có snapshot/cutoff, chính sách đối soát và khả năng chạy lại.
- [ ] Streaming có dedup TTL độc lập với metric window và allowed lateness.
- [ ] Watermark không được dùng thay thế event identity.
- [ ] Repartition phân tán bảo đảm các bản cùng khóa gặp state nhất quán.
- [ ] Checkpoint, offset, idempotent/transactional sink phối hợp khi retry/crash.
- [ ] Không dùng Bloom filter hoặc HyperLogLog làm quyết định authoritative drop event.
- [ ] Có metrics unique/replay/conflict/stale/state size và cảnh báo drift.
- [ ] Có fixture chứa replay thật, trùng giả khác tenant/source, update hợp lệ và conflict.
- [ ] Đã chốt policy cho replay/backfill vượt thời gian giữ state và cho source thiếu khóa.

**Điểm cốt lõi:** Khử trùng lặp đúng bắt đầu từ **danh tính của một hành động logic và phạm vi mà danh tính ấy được bảo đảm duy nhất**. Trong DATA_PROCESSING, Java Collections và Stream API giúp thực hiện dedup, lọc, biến đổi, gom nhóm và tổng hợp trên batch hữu hạn; khi chuyển sang streaming và phân tán, cần thêm state, TTL, version, watermark, checkpoint, backpressure và cách ghi sink có kiểm soát. Chỉ khi phân biệt được replay với update, xung đột và dữ liệu đến muộn, pipeline mới bảo vệ được cả **độ chính xác kết quả** lẫn **tính đầy đủ của dữ liệu nghiệp vụ**.
