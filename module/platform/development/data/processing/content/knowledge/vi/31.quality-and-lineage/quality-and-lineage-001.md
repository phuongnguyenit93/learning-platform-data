# Kiểm tra hợp đồng dữ liệu tại các ranh giới công đoạn

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích hợp đồng dữ liệu (*data contract*) và lý do phải kiểm tra ở các điểm bàn giao giữa những công đoạn của pipeline.
- Phân biệt kiểm tra cấu trúc, ý nghĩa nghiệp vụ, chất lượng dữ liệu và tính chất vận hành.
- Thiết kế điều kiện đầu vào/đầu ra, cách xử lý bản ghi sai và thông tin truy vết cho từng công đoạn chuẩn hóa, lọc, biến đổi, join, tổng hợp và xuất bản.
- Cài đặt một ranh giới kiểm tra bằng Java Collections, Stream API và các kiểu dữ liệu thích hợp.
- Kiểm chứng bằng test, chỉ số giám sát và bất biến (*invariant*) để lỗi dữ liệu được phát hiện tại đúng nơi phát sinh.

## 1. Hợp đồng dữ liệu tại ranh giới công đoạn là gì?

Trong một pipeline xử lý dữ liệu, mỗi công đoạn nhận đầu vào, áp dụng một phép biến đổi và trao kết quả cho công đoạn tiếp theo. **Hợp đồng dữ liệu** mô tả chính xác dữ liệu nào được chấp nhận tại điểm bàn giao đó. Hợp đồng không chỉ là danh sách tên cột hay kiểu Java; nó còn quy định ý nghĩa, giới hạn, độ tin cậy và cách xử lý khi dữ liệu không đạt yêu cầu.

Chẳng hạn, một pipeline đọc các đơn hàng ở dạng chuỗi, chuẩn hóa thành đối tượng Java, lọc đơn hợp lệ, nhóm theo khách hàng rồi tính tổng:

```text
Nguồn đơn hàng
    |
    v
[Đọc và giải mã] -- kiểm tra B0: cấu trúc và khả năng giải mã
    |
    v
[Chuẩn hóa] ------ kiểm tra B1: giá trị chuẩn hóa và quy tắc nghiệp vụ
    |
    v
[Lọc / khử trùng] -- kiểm tra B2: điều kiện lọc, khóa duy nhất, số lượng
    |
    v
[Nhóm / tổng hợp] - kiểm tra B3: khóa nhóm, tổng tiền, đối soát
    |
    v
[Xuất bản] ------- kiểm tra B4: schema đích, tính toàn vẹn, idempotency
    |
    v
Kho dữ liệu / API / hệ thống downstream
```

Các ký hiệu **B0–B4** là những ranh giới kiểm tra, không nhất thiết là năm service riêng. Một pipeline nhỏ có thể thực hiện nhiều kiểm tra trong một chương trình. Điểm quan trọng là **trước khi công đoạn kế tiếp giả định một tính chất là đúng, công đoạn trước phải tạo hoặc xác minh được tính chất ấy**.

Ví dụ: nếu bộ tổng hợp giả định `amount` là số tiền dương thì việc đọc chuỗi `"-15"` thành `BigDecimal` vẫn chưa đủ. Phải kiểm tra quy tắc `amount > 0` trước khi cộng tổng; nếu không, sai lệch sẽ âm thầm lan đến báo cáo.

## 2. Một hợp đồng đầy đủ gồm những lớp nào?

| Lớp hợp đồng | Câu hỏi cần trả lời | Ví dụ đối với đơn hàng |
| --- | --- | --- |
| **Cấu trúc / schema** | Có đủ trường, đúng kiểu, đúng định dạng không? | `eventId`, `customerId`, `amount`, `occurredAt` tồn tại; thời gian theo ISO 8601 với offset múi giờ rõ ràng. |
| **Ngữ nghĩa** | Giá trị mang ý nghĩa gì, đơn vị nào, điều kiện nghiệp vụ nào? | `amount` là số tiền đơn hàng, không phải số lượng sản phẩm; số tiền phải lớn hơn 0. |
| **Chất lượng** | Có thiếu, trùng, bất thường hoặc mâu thuẫn với dữ liệu khác không? | `eventId` không trống; mã sự kiện không bị xử lý hai lần trong phạm vi bảo đảm đã chọn. |
| **Quan hệ giữa bản ghi** | Các bản ghi có tương quan đúng không? | Một đơn hàng không được nhân nhiều lần do join 1–n ngoài ý muốn. |
| **Thời gian và thứ tự** | Dữ liệu có đúng cửa sổ, độ trễ và thứ tự mong đợi không? | Sự kiện trễ được tính theo chính sách watermark/cửa sổ, không ngầm coi là đúng hạn. |
| **Vận hành** | Khi kiểm tra thất bại, hệ thống làm gì? | Từ chối, đưa vào khu vực cách ly, thử lại lỗi tạm thời hoặc dừng lô theo ngưỡng đã công bố. |
| **Truy vết và phiên bản** | Có thể giải thích nguồn gốc và quy tắc đã áp dụng không? | Ghi `sourceOffset`, `pipelineRunId`, `contractVersion`, mã lỗi và đích ghi. |

**Schema hợp lệ không đồng nghĩa dữ liệu hợp lệ.** Chuỗi `"999999999.99"` có thể chuyển được thành `BigDecimal` nhưng không nằm trong giới hạn giao dịch; timestamp hợp lệ về cú pháp vẫn có thể ở sai cửa sổ xử lý.

Một hợp đồng nên ghi rõ: **đầu vào được phép → kết quả bảo đảm → lỗi và hành động → bằng chứng kiểm chứng**. Tránh quy định mơ hồ như “dữ liệu sạch” hoặc “ngày tháng hợp lệ” khi chưa nêu định dạng, múi giờ và chính sách xử lý.

## 3. Xác định kiểm tra ở từng ranh giới

### 3.1. Từ nguồn sang công đoạn đọc

Tại ranh giới này, các byte hoặc bản ghi thô chưa đáng tin cậy. Cần xác minh khả năng giải mã, định dạng (JSON/CSV/Avro...), phiên bản schema, trường bắt buộc, kích thước cho phép và mã định danh nguồn. Lỗi JSON bị cắt dở thường khác bản chất với dữ liệu nghiệp vụ sai: lỗi truyền tải tạm thời có thể được thử lại, còn bản ghi có cấu trúc sai nhưng nguồn đã xác nhận thì cần cách ly kèm nguyên nhân.

Đầu ra của bước đọc nên là kiểu **dữ liệu thô có cấu trúc** (ví dụ `RawOrder`), kèm metadata về nguồn. Không mặc định `null`, chuỗi rỗng và trường vắng mặt là tương đương nếu hợp đồng không quy định như vậy.

### 3.2. Sau chuẩn hóa, trước biến đổi nghiệp vụ

Chuẩn hóa có thể cắt khoảng trắng, đổi tên trường, phân tích số và thời gian, thống nhất đơn vị. Hợp đồng ở đây cần chỉ rõ những thay đổi **được phép** và những thay đổi **không được tự suy diễn**:

- `"  C-01  "` được chuẩn hóa thành `"C-01"` nếu mã khách hàng cho phép bỏ khoảng trắng đầu/cuối.
- `"10.50"` được phân tích thành `BigDecimal("10.50")`; không dùng `double` để tính tiền vì sai số dấu phẩy động.
- `"invalid"` không thể đổi thành số; không âm thầm gán thành `0`.
- Thời gian phải được phân tích theo quy định múi giờ, không tự gắn múi giờ máy chủ cho chuỗi không có múi giờ.

Sau chuẩn hóa, cần kiểm tra tính đầy đủ, khoảng giá trị, số chữ số thập phân, mã danh mục và các bất biến nghiệp vụ. Nếu dữ liệu không đạt, một nhánh lỗi có cấu trúc sẽ tốt hơn việc trả `null` cho downstream tự đoán.

### 3.3. Sau lọc, khử trùng, join và tổng hợp

Mỗi loại biến đổi cần một hợp đồng thích hợp:

| Công đoạn | Điều cần kiểm chứng tại đầu ra | Lỗi điển hình |
| --- | --- | --- |
| Lọc | Mọi bản ghi giữ lại thỏa predicate; số lượng đầu vào = giữ lại + loại ra (nếu mỗi bản ghi đi đúng một nhánh). | Bản ghi bị mất vì exception hoặc bỏ qua âm thầm. |
| Khử trùng | Khóa định danh và phạm vi trùng lặp được định nghĩa; chính sách giữ bản ghi rõ ràng. | Hai bản ghi cùng khóa nhưng giá trị khác nhau; retry làm xử lý hai lần. |
| Join | Kiểu khóa, tính duy nhất hoặc lực lượng quan hệ (*cardinality*) phù hợp. | Join 1–n làm tổng tiền tăng gấp nhiều lần. |
| Gom nhóm | Khóa nhóm không thiếu, nhóm sử dụng cùng định nghĩa nghiệp vụ. | Nhóm `"c-01"` và `"C-01"` thành hai khách hàng do chuẩn hóa không nhất quán. |
| Tổng hợp | Phép cộng, đơn vị, điều kiện làm tròn và đối soát số liệu rõ ràng. | Cộng tiền khác đơn vị tiền tệ hoặc làm tròn từng bản ghi không đúng quy tắc. |
| Xuất bản | Đúng schema/phiên bản, khóa idempotency, độ đầy đủ và chính sách ghi. | Đã ghi một phần nhưng retry tạo thêm bản sao. |

Với phép biến đổi nhiều-đầu-vào như join, **không thể chỉ kiểm tra từng bản ghi riêng lẻ**. Cần có phép kiểm tra ở mức tập dữ liệu, chẳng hạn đếm số bản ghi trước/sau, kiểm tra khóa trùng hoặc áp dụng quy tắc quan hệ 1–1/1–n.

## 4. Ví dụ hợp đồng cụ thể

Giả sử module xử lý đơn hàng để tổng hợp doanh thu theo khách hàng. Đầu vào đã được giải mã và biểu diễn thành bốn chuỗi:

| Trường | Quy tắc tại ranh giới B1 | Khi vi phạm |
| --- | --- | --- |
| `eventId` | Không `null`/rỗng sau `trim`; được dùng làm khóa sự kiện. | Từ chối và ghi `MISSING_EVENT_ID`. |
| `customerId` | Không rỗng sau `trim`; đầu ra sử dụng mã đã chuẩn hóa. | Từ chối và ghi `MISSING_CUSTOMER_ID`. |
| `amount` | Chuỗi số thập phân phân tích được bằng `BigDecimal`; `0 < amount <= 1_000_000`; tối đa 2 chữ số thập phân. | Từ chối với mã `INVALID_AMOUNT` hoặc `AMOUNT_OUT_OF_RANGE`. |
| `occurredAt` | Timestamp ISO 8601 có offset múi giờ, ví dụ `2026-01-01T08:00:00Z`, phân tích được thành `Instant` và quy về mốc thời gian UTC. | Từ chối và ghi `INVALID_OCCURRED_AT`. |

Đây là **hợp đồng minh họa**, không phải quy tắc tài chính dùng chung. Trong hệ thống thật phải bổ sung mã tiền tệ, giới hạn nghiệp vụ thực, chuẩn hóa mã định danh, phạm vi trùng lặp và chính sách thời gian.

### 4.1. Cài đặt bằng Java 17

Ví dụ sau tách rõ **bản ghi thô**, **bản ghi đã qua kiểm tra** và **quyết định chấp nhận/từ chối**. Nó không làm mất bản ghi sai mà trả về danh sách vi phạm có thể kiểm tra và thống kê.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

public class DataContractBoundaryDemo {
    record RawOrder(
            String eventId, String customerId, String amount, String occurredAt
    ) {}

    // Chỉ tạo Order khi kiểm tra ở ranh giới đã thành công.
    record Order(
            String eventId, String customerId, BigDecimal amount, Instant occurredAt
    ) {}

    record Violation(String field, String code) {}

    record Decision(Optional<Order> accepted, List<Violation> violations) {
        Decision {
            violations = List.copyOf(violations);
        }

        boolean isAccepted() {
            return accepted.isPresent() && violations.isEmpty();
        }
    }

    private static String clean(String value) {
        return value == null ? "" : value.trim();
    }

    static Decision normalizeAndValidate(RawOrder raw) {
        if (raw == null) {
            return new Decision(
                    Optional.empty(),
                    List.of(new Violation("record", "MISSING_RECORD"))
            );
        }

        List<Violation> errors = new ArrayList<>();
        String eventId = clean(raw.eventId());
        String customerId = clean(raw.customerId());

        if (eventId.isEmpty()) {
            errors.add(new Violation("eventId", "MISSING_EVENT_ID"));
        }
        if (customerId.isEmpty()) {
            errors.add(new Violation("customerId", "MISSING_CUSTOMER_ID"));
        }

        BigDecimal amount = null;
        try {
            amount = new BigDecimal(clean(raw.amount()));
            if (amount.signum() <= 0
                    || amount.compareTo(new BigDecimal("1000000")) > 0) {
                errors.add(new Violation("amount", "AMOUNT_OUT_OF_RANGE"));
            }
            if (amount.scale() > 2) {
                errors.add(new Violation("amount", "INVALID_AMOUNT_SCALE"));
            }
        } catch (NumberFormatException e) {
            errors.add(new Violation("amount", "INVALID_AMOUNT"));
        }

        Instant occurredAt = null;
        try {
            occurredAt = Instant.parse(clean(raw.occurredAt()));
        } catch (DateTimeParseException e) {
            errors.add(new Violation("occurredAt", "INVALID_OCCURRED_AT"));
        }

        if (!errors.isEmpty()) {
            return new Decision(Optional.empty(), errors);
        }
        return new Decision(
                Optional.of(new Order(eventId, customerId, amount, occurredAt)),
                List.of()
        );
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
                new RawOrder("e-1", " C-01 ", "10.50", "2026-01-01T08:00:00Z"),
                new RawOrder("e-2", "C-02", "-5.00", "2026-01-01T08:01:00Z"),
                new RawOrder("e-3", "C-01", "20.00", "2026-01-01T08:02:00Z")
        );

        List<Decision> decisions = input.stream()
                .map(DataContractBoundaryDemo::normalizeAndValidate)
                .toList();

        List<Order> accepted = decisions.stream()
                .flatMap(d -> d.accepted().stream())
                .toList();

        List<Decision> rejected = decisions.stream()
                .filter(d -> !d.isAccepted())
                .toList();

        Map<String, BigDecimal> revenueByCustomer = accepted.stream()
                .collect(Collectors.groupingBy(
                        Order::customerId,
                        Collectors.mapping(
                                Order::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        System.out.println("Accepted: " + accepted.size()); // 2
        System.out.println("Rejected: " + rejected.size()); // 1
        System.out.println(revenueByCustomer);              // {C-01=30.50}
        System.out.println(rejected.get(0).violations());
        // [Violation[field=amount, code=AMOUNT_OUT_OF_RANGE]]
    }
}
```

**Điểm cần quan sát:**

1. `RawOrder` chứa biểu diễn có thể sai; `Order` chỉ xuất hiện sau khi thỏa các điều kiện B1. Điều này giúp công đoạn tổng hợp không phải phân tích lại số tiền.
2. `Decision` ghi rõ thành công hoặc danh sách lỗi, vì vậy số lượng đầu vào có thể đối chiếu với số chấp nhận và số cách ly.
3. `BigDecimal` giữ phép cộng thập phân cho tiền; hợp đồng quy định thêm độ chính xác, đơn vị và cách làm tròn trong ứng dụng thực tế.
4. Dòng `e-2` bị từ chối do giá trị âm, thay vì bị lặng lẽ đưa vào tổng. Tổng của `C-01` là `30.50`.

Đây là ví dụ kiểm tra **ở mức bản ghi**. Chưa có xác minh tính duy nhất của `eventId` qua các lô, đối chiếu khách hàng với bảng tham chiếu hoặc giao dịch xuất bản. Các tính chất đó cần công đoạn trạng thái/join/ghi đích tương ứng cùng hợp đồng riêng; không nên tuyên bố pipeline bảo đảm chống trùng chỉ vì đã kiểm tra chuỗi `eventId` không rỗng.

## 5. Chọn hành động khi hợp đồng bị vi phạm

Phát hiện lỗi chỉ có ích khi pipeline có quyết định rõ ràng. Mỗi loại vi phạm cần được gắn một **chính sách xử lý**, không áp dụng retry cho mọi lỗi.

| Chính sách | Phù hợp khi | Điều cần giữ lại |
| --- | --- | --- |
| **Fail fast / dừng lô** | Sai schema hàng loạt, thiếu trường bắt buộc mang tính hệ thống, sai phiên bản hợp đồng. | Nguyên nhân, số lô, checkpoint, trạng thái đã ghi. |
| **Cách ly / quarantine** | Một số bản ghi không phân tích được hoặc vi phạm quy tắc nghiệp vụ. | Bản ghi gốc theo chính sách bảo mật, mã lỗi, nguồn, thời điểm, phiên bản hợp đồng. |
| **Loại có kiểm soát** | Predicate lọc được khai báo rõ là hành vi nghiệp vụ bình thường. | Số bản ghi và lý do loại để đối soát. |
| **Retry có giới hạn** | Lỗi tạm thời như mạng, timeout, dịch vụ tham chiếu gián đoạn. | Số lần thử, backoff, idempotency key, đích cách ly sau khi hết lượt. |
| **Chuyển hướng / fallback** | Có quy tắc dự phòng được nghiệp vụ phê duyệt trước. | Quy tắc đã kích hoạt và nguồn giá trị thay thế. |

**Không tự động sửa bản ghi sai thành giá trị mặc định** nếu hành động đó làm thay đổi ý nghĩa dữ liệu. Ví dụ, đổi một số tiền không phân tích được thành `0` sẽ làm sai tổng doanh thu nhưng rất khó phát hiện sau khi xuất bản.

Với batch, có thể đặt ngưỡng chất lượng theo số lượng hoặc tỷ lệ lỗi: ví dụ một lô phải dừng nếu tỷ lệ bản ghi sai vượt ngưỡng do nhóm dữ liệu thiết lập. Với stream, cần bổ sung chính sách duy trì tiến độ, xử lý bản ghi trễ và kênh lỗi riêng. **Ngưỡng minh họa không thay thế yêu cầu chất lượng do chủ dữ liệu và bên nhận thống nhất.**

## 6. Kiểm tra bất biến xuyên qua các công đoạn

Hợp đồng tại từng ranh giới phát hiện lỗi cục bộ; **bất biến toàn pipeline** giúp tìm mất dữ liệu hoặc nhân bản dữ liệu khi nhiều công đoạn kết hợp.

Ví dụ, một pipeline định tuyến mỗi bản ghi vào đúng một trong hai nhánh `accepted` hoặc `rejected` cần có:

\[
N_{\text{input}} = N_{\text{accepted}} + N_{\text{rejected}}
\]

Trong ví dụ Java ở trên: `3 = 2 + 1`. Đây là kiểm tra số lượng, **chưa** chứng minh tính đúng đắn của từng giá trị.

Với tổng hợp doanh thu, nếu các khoản tiền đã được kiểm tra cùng đơn vị và mỗi bản ghi được đếm một lần, có thể đối soát:

\[
\sum_{o \in \text{accepted}} o.amount
= \sum_{c \in \text{customers}} revenue(c)
\]

Khi có join, cần xác định trước quan hệ 1–1, 1–n hay n–n. Nếu kỳ vọng mỗi đơn hàng khớp tối đa một khách hàng nhưng dữ liệu tham chiếu có hai dòng cùng mã, phép join có thể nhân đôi đơn và phá bất biến tổng. Hợp đồng phải kiểm tra tính duy nhất của khóa tham chiếu **trước join**, đồng thời kiểm tra sự thay đổi số lượng **sau join**.

Khi có cửa sổ thời gian hoặc dữ liệu đến muộn, bất biến cần định nghĩa theo **cùng phạm vi thời gian, watermark, tập khóa và trạng thái hoàn tất**. Không thể so sánh tổng số sự kiện đã nhận với tổng trong một cửa sổ chưa đóng rồi kết luận dữ liệu bị mất.

Trong xử lý phân tán, các chỉ số kiểm tra phải tương ứng với trạng thái commit/checkpoint. Nếu xử lý lại do retry, đếm số lần gọi hàm có thể lớn hơn số bản ghi được xuất bản thành công; cần tách `processed_attempts`, `unique_accepted` và `committed_outputs`.

## 7. Gắn kiểm tra với truy vết dữ liệu

Khi kết quả sai, câu hỏi tiếp theo luôn là: “Bản ghi này đến từ đâu, đã đi qua quy tắc nào và bị thay đổi ở bước nào?”. Vì vậy, một sự kiện kiểm tra nên mang theo metadata đủ để theo dõi **lineage**, chẳng hạn:

```text
sourceSystem: order-events
sourcePartition: 3
sourceOffset: 12840
pipelineRunId: daily-2026-01-02
stage: normalize-and-validate
contractVersion: order-v2
outcome: REJECTED
violationCodes: [AMOUNT_OUT_OF_RANGE]
observedAt: 2026-01-02T01:00:00Z
```

Đây là minh họa metadata của một lần kiểm tra, không phải schema bắt buộc. Đối với batch, khóa truy vết có thể là file, dòng, batch ID. Đối với stream, có thể là topic, partition, offset, event ID. Trong đầu ra, lưu quan hệ từ khóa đích về các khóa nguồn hoặc ID lô đã đóng góp vào tổng để có thể đối soát.

Cần phân biệt **lineage** (nguồn gốc, đường đi và phép biến đổi của dữ liệu) với **log lỗi** (sự kiện vận hành tại một thời điểm). Chỉ ghi `Invalid amount` vào log không đủ để biết hợp đồng phiên bản nào đã kiểm tra và bản ghi gốc nào cần tái xử lý.

Khi ghi log hoặc lưu vào vùng cách ly, áp dụng phân quyền, giới hạn thời gian lưu và che dữ liệu nhạy cảm; không mặc định đưa toàn bộ payload, thông tin cá nhân hoặc bí mật vào log.

## 8. Kiểm thử và giám sát hợp đồng

### 8.1. Ma trận kiểm thử tối thiểu

| Ca kiểm thử | Dữ liệu / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Thành công | `" C-01 "`, `"10.50"`, timestamp UTC hợp lệ. | Nhận, mã khách hàng chuẩn hóa, số tiền chính xác. |
| Thiếu bắt buộc | `eventId = null` hoặc chỉ chứa khoảng trắng. | Từ chối với `MISSING_EVENT_ID`. |
| Không phân tích được | `amount = "abc"`. | Từ chối với `INVALID_AMOUNT`, không phát sinh giá trị `0`. |
| Ngoài miền hợp lệ | `amount = "-5.00"` hoặc vượt giới hạn. | Từ chối với `AMOUNT_OUT_OF_RANGE`. |
| Sai độ chính xác | `amount = "1.234"`. | Từ chối với `INVALID_AMOUNT_SCALE`. |
| Sai thời gian | `occurredAt = "01/02/2026"`. | Từ chối với `INVALID_OCCURRED_AT`. |
| Trùng khóa | Hai sự kiện có cùng `eventId` trong cùng phạm vi chống trùng. | Công đoạn khử trùng xử lý đúng chính sách, không xuất bản hai lần. |
| Sai cardinality | Bảng tra cứu có hai dòng trên một khóa kỳ vọng duy nhất. | Join báo vi phạm, không âm thầm nhân đôi doanh thu. |
| Retry / phát lại | Xử lý lại một lô đã commit. | Đầu ra đáp ứng chính sách idempotency đã công bố. |
| Biên cửa sổ | Sự kiện tới muộn hoặc đúng ranh giới thời gian. | Phân loại theo quy tắc watermark và cửa sổ đã định. |

Ngoài kiểm thử đơn vị, nên có **contract test giữa bên tạo và bên nhận**: bên nhận công bố mẫu dữ liệu và quy tắc chấp nhận; bên tạo xác nhận phiên bản đang xuất bản tương thích. Khi thay đổi tên trường, kiểu hoặc ý nghĩa, cần kiểm tra tính tương thích có chủ đích thay vì chỉ chạy lại chương trình.

### 8.2. Chỉ số cần theo dõi

- `input_records_total`, `accepted_records_total`, `rejected_records_total`, tách theo nguồn, công đoạn và phiên bản hợp đồng.
- `contract_violations_total{code, stage, version}` để nhận biết lỗi nào đang tăng; không đặt giá trị ID từng bản ghi làm nhãn metric vì gây bùng nổ cardinality.
- Tỷ lệ lỗi, tỷ lệ thiếu trường, tỷ lệ trùng, độ trễ sự kiện và số bản ghi đang cách ly.
- Chênh lệch đối soát về số lượng và giá trị giữa các ranh giới; độ trễ cập nhật và số lần phát lại.

Chỉ số nên được phát ra **sau khi quyết định xử lý đã rõ**. Với hệ thống có retry, cần phân biệt số lượt kiểm tra với số bản ghi logic duy nhất; nếu không tỷ lệ lỗi sẽ biến động chỉ vì một bản ghi được thử nhiều lần.

## 9. Quy trình áp dụng vào pipeline thực tế

1. **Liệt kê các ranh giới.** Ghi công đoạn trước, công đoạn sau và kiểu dữ liệu tại mỗi điểm bàn giao.
2. **Xác định giả định downstream.** Nếu bước tổng hợp cần `amount > 0`, `customerId` đã chuẩn hóa và không trùng, biến các giả định đó thành điều kiện kiểm tra có thể đo.
3. **Phân loại kiểm tra.** Điều kiện nào thuộc từng bản ghi, điều kiện nào cần đối chiếu với tập dữ liệu, trạng thái, thời gian hoặc nguồn tham chiếu.
4. **Định nghĩa kết quả và chính sách lỗi.** Trả về kiểu thành công có ý nghĩa, mã lỗi ổn định và đường đi rõ ràng cho trường hợp thất bại.
5. **Cài đặt kiểm tra ngay tại ranh giới.** Tránh chỉ kiểm tra ở bước xuất bản vì lúc đó khó truy ra công đoạn gây lỗi.
6. **Thêm đối soát và truy vết.** Kiểm tra số lượng, tổng hợp, tính duy nhất, phiên bản hợp đồng và khả năng tìm về bản ghi nguồn.
7. **Kiểm thử các trường hợp biên và thay đổi phiên bản.** Bao gồm dữ liệu sai, trùng, đến muộn, retry, join lệch cardinality và tương thích producer–consumer.
8. **Giám sát trong vận hành.** Cảnh báo theo ngưỡng phù hợp, điều tra các mã vi phạm tăng đột biến và có quy trình sửa nguồn/tái xử lý dữ liệu đã cách ly.

### Những sai lầm cần tránh

- Chỉ dựa vào kiểu Java hoặc schema JSON mà bỏ qua quy tắc nghiệp vụ.
- Chỉ kiểm tra đầu vào của toàn pipeline, để công đoạn trung gian âm thầm tạo dữ liệu sai.
- Gọi `filter` để bỏ bản ghi lỗi mà không đếm hoặc ghi lại lý do loại.
- Dùng phép tính tiền dựa trên `double`, hoặc cộng số tiền không cùng đơn vị.
- Quên kiểm tra cardinality của join và tính duy nhất của khóa ở công đoạn có trạng thái.
- Dùng một bộ đếm cho cả retry, lỗi bản ghi và số kết quả đã commit.
- Thay đổi quy tắc kiểm tra mà không phiên bản hóa hợp đồng và kiểm tra khả năng tương thích của bên nhận.

## Kết luận

Kiểm tra hợp đồng dữ liệu tại ranh giới công đoạn giúp mỗi bước trong pipeline công bố và xác minh điều kiện mà bước sau được quyền tin tưởng. Trong module **DATA_PROCESSING**, cách thiết kế này đặc biệt quan trọng khi kết hợp chuẩn hóa, lọc, biến đổi, join và tổng hợp bằng Java Collections/Stream API, rồi mở rộng sang batch, streaming hoặc xử lý phân tán. Một hợp đồng tốt luôn đi cùng **điều kiện kiểm tra cụ thể, đường xử lý lỗi rõ ràng, bất biến đối soát và dấu vết đủ để giải thích kết quả**.
