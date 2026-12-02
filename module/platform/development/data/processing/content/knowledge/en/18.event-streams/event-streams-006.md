# Phép biến đổi không trạng thái trên luồng

> **Chương:** Luồng sự kiện  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu và xây dựng các phép biến đổi xử lý riêng từng sự kiện như map, filter, flatMap, chuẩn hóa và định tuyến; phân biệt tính không trạng thái với tính thuần khiết, tính xác định và bảo đảm truyền nhận; vận dụng Java Collections/Stream API để mô phỏng một pipeline hữu hạn, rồi suy rộng đúng sang batch, streaming và hệ phân tán.

Một luồng thanh toán có thể liên tục nhận các sự kiện mới. Mỗi khi một sự kiện đến, pipeline cần đọc thông tin, chuẩn hóa kiểu dữ liệu, kiểm tra hợp lệ, lọc những trạng thái chưa cần xử lý, tính một thuộc tính mới và định tuyến đến nhánh phù hợp.

Nhiều thao tác trên có thể được thực hiện **độc lập đối với từng sự kiện**, không cần nhớ sự kiện trước hay lưu kết quả của sự kiện sau. Đó là các **phép biến đổi không trạng thái** (*stateless transformations*).

Tuy nhiên, “không trạng thái” **không** có nghĩa hệ thống không cần offset, checkpoint, bộ đệm, retry hoặc bảo đảm ghi dữ liệu. Nó chỉ mô tả nhu cầu **trạng thái logic của phép biến đổi**: để tính kết quả cho sự kiện hiện tại, toán tử không cần lịch sử các sự kiện khác.

## 1. Định nghĩa và ranh giới của một toán tử không trạng thái

Một phép ánh xạ không trạng thái thường có dạng:

\[
f : E \longrightarrow R
\]

với **E** là bản ghi đầu vào và **R** là bản ghi kết quả. Kết quả cho E tại một phiên bản cấu hình xác định không phụ thuộc vào việc trước đó đã xử lý những sự kiện nào.

Các phép phổ biến:

- **map:** Một sự kiện đầu vào tạo một kết quả đầu ra; ví dụ chuẩn hóa amount thành BigDecimal.
- **filter:** Với mỗi sự kiện, quyết định giữ hay bỏ dựa trên chính thuộc tính của nó.
- **flatMap:** Một sự kiện có thể tạo 0, 1 hoặc nhiều bản ghi; ví dụ tách một sự kiện chứa danh sách mặt hàng thành các dòng con.
- **project/select:** Chọn, đổi tên hoặc tái cấu trúc các trường của một sự kiện.
- **derive/mapValues:** Tính một trường mới như tier theo amount hoặc amountMinorUnits từ amount.
- **route/branch:** Chọn một hoặc nhiều nhánh dựa trên thuộc tính hiện tại, chẳng hạn HIGH, STANDARD, INVALID.
- **assign key / timestamp:** Suy ra khóa định tuyến hoặc event time từ nội dung bản ghi hiện tại.

Nếu biến đổi cố định chỉ dựa vào input và cấu hình đã chốt, ta có thể biểu diễn:

\[
r_i=f(e_i,c_v)
\]

trong đó **c_v** là cấu hình phiên bản v. Không có phép cập nhật trạng thái kiểu:

\[
(s_{i+1},r_i)=g(s_i,e_i)
\]

như một toán tử đếm, dedup, join hai luồng hoặc tổng hợp cửa sổ.

**Tính không trạng thái là một thuộc tính về phụ thuộc dữ liệu, không phải việc trong code không có biến cục bộ.** Một hàm parse vẫn có biến tạm, đối tượng BigDecimal mới hoặc kết quả Optional, nhưng không giữ lịch sử cần cho lần gọi tiếp theo.

### Cần phân biệt ba khái niệm

| Khái niệm | Câu hỏi | Có được suy ra từ “không trạng thái”? |
| --- | --- | --- |
| Stateless | Xử lý sự kiện hiện tại có cần lịch sử của sự kiện khác không? | Chính là định nghĩa |
| Pure | Hàm có tránh thay đổi bên ngoài, phụ thuộc ẩn và side effect không? | Không bắt buộc; nên ưu tiên |
| Deterministic | Cùng input và cùng ngữ cảnh phiên bản có luôn ra kết quả tương đương không? | Không bắt buộc; nên có để replay |

Ví dụ gọi một API bên ngoài cho mỗi event có thể **không lưu state bên trong toán tử**, nhưng kết quả phụ thuộc trạng thái hiện tại của API và thời điểm gọi. Đó không phải một phép biến đổi thuần khiết, xác định và có thể tái lập chỉ từ event.

Một phép không trạng thái gọi Instant.now() để gắn thời gian xử lý cũng có thể ra kết quả khác khi retry. Phải xác định liệu thời gian ấy là metadata vận hành hay một giá trị nghiệp vụ cần tái lập.

## 2. Đâu là stateless và đâu là stateful?

| Thao tác | Thường là | Tại sao |
| --- | --- | --- |
| Trim trường ID theo hợp đồng | Stateless | Chỉ nhìn trường hiện tại |
| Parse số tiền, kiểm tra schema | Stateless | Không cần sự kiện trước |
| Chỉ giữ event có status PAID | Stateless | Predicate trên từng event |
| Tính tier HIGH nếu amount lớn hơn ngưỡng | Stateless | Điều kiện trên amount và config |
| Chuyển event chứa lines thành nhiều line events | Stateless nếu mọi line nằm trong event hiện tại | Không phải đọc dữ liệu của event khác |
| Gắn productId làm partition key | Stateless | Key lấy từ event hiện tại |
| Tính windowStart từ eventTime | Stateless | Chỉ tính khóa thời gian |
| Đếm số event trong một window | Stateful | Phải cộng dồn nhiều sự kiện |
| Sum(amount) theo productId | Stateful | Phải giữ hoặc gộp partial aggregate |
| Distinct/dedup theo eventId xuyên luồng | Stateful | Phải biết ID nào đã xuất hiện |
| Giữ sự kiện mới nhất theo orderId | Stateful | Phải so phiên bản với trạng thái trước |
| Temporal JOIN với bản tham chiếu động | Thường stateful hoặc phụ thuộc external state | Cần lịch sử/đối ứng và semantics thời gian |
| Sort toàn bộ luồng theo eventTime | Stateful và không khả thi vô hạn nếu không có ranh giới | Cần buffer và điều kiện chốt |
| Tính running average | Stateful | Cần count và sum từ sự kiện trước |

**Đừng đánh đồng cú pháp với tính chất.** Tên hàm map thường ám chỉ ánh xạ từng phần tử, nhưng nếu callback tự ghi vào Map chung rồi dùng dữ liệu đã ghi để quyết định event tiếp theo, logic đã phụ thuộc vào trạng thái dù được đặt bên trong một thao tác map.

Ngược lại, phép chọn **key** cho một window có thể stateless; nhưng phép tổng hợp theo key/window vẫn stateful. Hai toán tử có thể nằm cạnh nhau trong một pipeline.

## 3. Bộ dữ liệu mẫu cho một luồng thanh toán

Giả sử các sự kiện đến từ một nguồn duy nhất, có eventId được giữ nguyên qua retry. Pipeline chỉ quan tâm những thanh toán **PAID**, đơn vị **USD**. Tier được tính theo amount:

- HIGH nếu amount lớn hơn hoặc bằng **100.00 USD**.
- STANDARD nếu 0 < amount < 100.00 USD.

Bản ghi có amount không thể parse hoặc không dương là **INVALID_INPUT**. Trạng thái PENDING hợp lệ nhưng chưa thuộc metric thanh toán là **FILTER_STATUS**. Đơn vị EUR hợp lệ nhưng không thuộc nhánh USD là **FILTER_CURRENCY**. Đây là quy tắc định tuyến minh họa, không có ý nói mọi dữ liệu EUR đều lỗi.

| Thứ tự nhận | eventId | orderId | status | amountText | currency | Kết quả |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | E01 | O01 | PAID | 120.00 | USD | HIGH |
| 2 | E02 | O02 | PAID | 40.00 | USD | STANDARD |
| 3 | E03 | O03 | PENDING | 80.00 | USD | FILTER_STATUS |
| 4 | E04 | O04 | PAID | 30.00 | EUR | FILTER_CURRENCY |
| 5 | E05 | O05 | PAID | abc | USD | INVALID_INPUT |
| 6 | E06 | O06 | PAID | 200.00 | USD | HIGH |
| 7 | E07 | O07 | PAID | 75.50 | USD | STANDARD |
| 8 | E02 | O02 | PAID | 40.00 | USD | STANDARD — **bản phát lại** |
| 9 | E08 | O08 | PAID | 0.00 | USD | INVALID_INPUT |
| 10 | E09 | O09 | PAID | 110.00 | USD | HIGH |
| 11 | E10 | O10 | PAID | 10.25 | USD | STANDARD |

Mỗi bản ghi còn có eventTime theo UTC, được minh họa trong mã Java bên dưới.

**Lưu ý:** Vì pipeline này chỉ dùng phép biến đổi không trạng thái, hai bản E02 giống nhau vẫn tạo **hai output STANDARD**. Điều đó không nhất thiết là lỗi của map/filter/route. **Loại bản gửi lại cần toán tử dedup riêng** hoặc ràng buộc idempotency ở sink.

Kết quả nếu **đếm số lần nhận/delivery**:

| Nhánh kết quả | Số bản tin | Tổng amount của ACCEPT (USD) |
| --- | ---: | ---: |
| HIGH | 3 | 430.00 |
| STANDARD | 4 | 165.75 |
| FILTER_STATUS | 1 | Không cộng |
| FILTER_CURRENCY | 1 | Không cộng |
| INVALID_INPUT | 2 | Không cộng |
| **Tổng** | **11** | **595.75** |

Nếu **sau đó** một tầng dedup chính xác loại bản replay E02, thì còn **6 thanh toán logic** được chấp nhận, với tổng **555.75 USD**, tức 595.75 − 40.00. Kết quả này **không** do riêng pipeline không trạng thái tạo ra.

## 4. Thiết kế pipeline mà không làm rơi dữ liệu âm thầm

Một thiết kế dễ đối soát phân loại **mỗi bản tin đã nhận** vào đúng một kết quả chính:

~~~mermaid
flowchart TD
    A["Raw event"] --> B["Parse + validate + normalize"]
    B -->|"Sai dữ liệu"| X["INVALID_INPUT"]
    B -->|"Hợp lệ"| C{"status = PAID?"}
    C -->|"Không"| D["FILTER_STATUS"]
    C -->|"Có"| E{"currency = USD?"}
    E -->|"Không"| F["FILTER_CURRENCY"]
    E -->|"Có"| G{"amount >= 100.00?"}
    G -->|"Có"| H["ACCEPT HIGH"]
    G -->|"Không"| I["ACCEPT STANDARD"]
    H --> J["Downstream keyed/stateful processing"]
    I --> J
~~~

Có hai quyết định quan trọng:

1. **Validation đứng trước business filtering:** Một bản có amount = abc sẽ được phân loại INVALID_INPUT thay vì bị bỏ như một bản đã lọc, kể cả status là PENDING. Đây là **thứ tự ưu tiên được chọn cho ví dụ**, không phải mặc định của mọi hệ.
2. **Kết quả là một đối tượng quyết định, không phải side effect trong callback:** Từng event tạo Accepted hoặc Dropped có reason. Một downstream collector hoặc sink sẽ đưa nó tới nhánh thích hợp.

Bất biến cho fixture:

\[
N_{\mathrm{raw}}=
N_{\mathrm{high}}+N_{\mathrm{standard}}+
N_{\mathrm{filterStatus}}+N_{\mathrm{filterCurrency}}+
N_{\mathrm{invalid}}
\]

\[
11=3+4+1+1+2.
\]

Một bản tin chỉ được đếm một lần ở **reason chính**, kể cả nó có nhiều vấn đề. Có thể ghi nhận thêm các findings phụ nhưng không được cộng chúng vào mẫu số phân loại chính rồi gọi là số bản tin.

### Ghi nhớ sự khác biệt của filter và loại bỏ không dấu vết

Một Java Stream gọi filter(predicate) rồi bỏ các phần tử không qua được. Nếu cần đối soát production, thường nên **phân loại trước**, lưu lý do và chỉ sau đó lọc các đối tượng Accepted cho nhánh nghiệp vụ.

Một flow như:

~~~text
raw -> parse -> Decision(accepted / dropped with reason)
    -> metrics and quarantine / side output
    -> accepted events -> next operator
~~~

giúp đo tỷ lệ lọc, phát hiện drift schema và tránh nhầm một lỗi parse với một quyết định kinh doanh hợp lệ.

## 5. Thuộc tính quan trọng: Có thể lặp lại từ cùng dữ liệu

Đối với một biến đổi không trạng thái tốt, giá trị output phải là hàm của:

\[
\mathrm{output}=f(\mathrm{event},\mathrm{ruleVersion},\mathrm{schemaVersion}).
\]

Những hành vi nên tránh bên trong hàm:

- Gọi random không có seed ổn định để quyết định tier hoặc route.
- Lấy đồng hồ hệ thống để quyết định event thuộc ngày nào nếu nghiệp vụ cần eventTime.
- Đọc một biến cấu hình mutable được cập nhật giữa lúc xử lý mà không ghi phiên bản.
- Dùng Set/Map toàn cục để “nhớ sự kiện đã thấy” trong callback vốn được quảng bá stateless.
- Gọi một external service mutable rồi mặc định replay trả cùng kết quả.
- Sửa trực tiếp bản ghi input hoặc chia sẻ mutable accumulator giữa các worker.
- Ghi database, gửi email hoặc xác nhận offset trực tiếp từ hàm map mà không có giao thức idempotency.

**Tính xác định giúp replay an toàn hơn nhưng không đủ cho exactly-once effect.** Cùng sự kiện E02 được gửi lại hai lần vẫn tạo hai kết quả giống nhau; nếu downstream append cả hai thì tổng có thể tăng hai lần. Cần tách tính toán thuần khỏi chuyện đảm bảo delivery và ghi đích.

## 6. Chuẩn hóa từng event: Chính xác nhưng không làm mất danh tính

Các thao tác stateless có thể bao gồm:

| Trường | Quy tắc ví dụ | Rủi ro nếu tự đoán |
| --- | --- | --- |
| eventId | Trim khoảng trắng rìa theo hợp đồng | Lowercase có thể gộp hai ID khác nhau |
| orderId | Giữ case; kiểm tra không trống | Chuẩn hóa sai làm join nhầm thực thể |
| status | Uppercase bằng Locale.ROOT nếu nguồn tuyên bố không phân biệt case | “PAID” và “paid” có thể mang nghĩa khác nếu contract phân biệt |
| currency | Uppercase ISO code trong nguồn đã xác minh | Không được cộng USD và EUR |
| amount | Parse BigDecimal, bắt buộc 2 chữ số thập phân ở đầu ra | double gây sai biểu diễn tiền |
| eventTime | Parse ISO 8601 thành Instant | Timezone mơ hồ dẫn tới window sai |
| tier | Tính bằng so sánh BigDecimal với 100.00 | Dùng float hoặc làm tròn trước có thể sai ngưỡng |

**Validation stateless** có thể dùng schema, định dạng hoặc biểu thức chính quy đã công bố. Nhưng kiểm tra “eventId chưa xuất hiện” là một yêu cầu **stateful**, không giải quyết được chỉ với kiểm tra format.

### Biến đổi trường tiền

Với amountText = 75.50 và currency = USD:

- BigDecimal biểu diễn chính xác giá trị thập phân.
- Nếu contract bắt buộc cent, có thể dùng setScale(2, UNNECESSARY) để từ chối số có phần lẻ không thể biểu diễn trong 2 chữ số; 75.5 có thể chuẩn hóa thành 75.50.
- Một giá trị 75.505 không được tự động cắt thành 75.50 nếu hợp đồng không cho làm tròn ở bước parse.
- Không dùng tỷ giá trực tuyến ở hiện tại để “tự động” chuyển EUR sang USD nếu báo cáo yêu cầu tỷ giá tại eventTime.

Một phép chuẩn hóa có thể stateless ngay cả khi tạo object mới cho mỗi event. Điều quan trọng là kết quả không cần đọc/cập nhật trạng thái của các event khác.

## 7. Java 17: Biểu diễn quyết định bằng dữ liệu bất biến

Để tránh nhầm giữa “đã quyết định” và “đã gửi ra sink”, ta dùng:

- **RawEvent:** thông điệp nguồn.
- **Payment:** bản ghi thanh toán canonical sau parse/validate.
- **Decision:** kiểu kết quả được phân loại thành Accepted hoặc Dropped.
- **Tier:** nhánh HIGH hoặc STANDARD cho bản được chấp nhận.
- **DropReason:** lý do chính với bộ nhãn hữu hạn.

Hàm decide(RawEvent) **không giữ state xuyên lần gọi**, không sửa input và không ghi sink. Java Stream API được dùng trên một **List hữu hạn** để mô phỏng kết quả của phép biến đổi theo từng sự kiện. Phần sau sẽ phân biệt rõ Stream API với engine xử lý luồng vô hạn.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class StatelessEventTransformDemo {
    enum Tier { HIGH, STANDARD }

    enum DropReason {
        FILTER_STATUS,
        FILTER_CURRENCY,
        INVALID_INPUT
    }

    record RawEvent(
        String eventId,
        String orderId,
        String statusText,
        String amountText,
        String currencyText,
        String eventTimeText
    ) {}

    record Payment(
        String eventId,
        String orderId,
        Instant eventTime,
        BigDecimal amount,
        Tier tier
    ) {}

    sealed interface Decision permits Accepted, Dropped {
        String eventId();
    }

    record Accepted(Payment payment) implements Decision {
        public String eventId() {
            return payment.eventId();
        }
    }

    record Dropped(String eventId, DropReason reason)
            implements Decision {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value.trim();
    }

    static Decision decide(RawEvent raw) {
        Objects.requireNonNull(raw, "raw");

        // ID dùng để truy vết cả khi validate thất bại.
        String traceId =
            raw.eventId() == null ? "<missing>" : raw.eventId();

        try {
            String eventId = required(raw.eventId(), "eventId");
            String orderId = required(raw.orderId(), "orderId");
            String status = required(raw.statusText(), "status")
                .toUpperCase(Locale.ROOT);
            String currency =
                required(raw.currencyText(), "currency")
                    .toUpperCase(Locale.ROOT);

            Instant eventTime = Instant.parse(
                required(raw.eventTimeText(), "eventTime")
            );
            BigDecimal amount = new BigDecimal(
                required(raw.amountText(), "amount")
            ).setScale(2, RoundingMode.UNNECESSARY);

            if (amount.signum() <= 0 ||
                    !Set.of("PAID", "PENDING").contains(status)) {
                throw new IllegalArgumentException(
                    "Invalid amount or status"
                );
            }

            if (!status.equals("PAID")) {
                return new Dropped(
                    eventId, DropReason.FILTER_STATUS
                );
            }
            if (!currency.equals("USD")) {
                return new Dropped(
                    eventId, DropReason.FILTER_CURRENCY
                );
            }

            Tier tier = amount.compareTo(
                new BigDecimal("100.00")
            ) >= 0 ? Tier.HIGH : Tier.STANDARD;

            Payment value = new Payment(
                eventId, orderId, eventTime, amount, tier
            );
            return new Accepted(value);
        } catch (IllegalArgumentException |
                 ArithmeticException |
                 DateTimeException ex) {
            // Trong production: log/quarantine reason có cấu trúc.
            return new Dropped(
                traceId, DropReason.INVALID_INPUT
            );
        }
    }

    static RawEvent e(
        String id, String order, String status,
        String amount, String currency, String time
    ) {
        return new RawEvent(
            id, order, status, amount, currency,
            "2026-11-29T" + time + ":00Z"
        );
    }

    public static void main(String[] args) {
        List<RawEvent> raw = List.of(
            e("E01","O01","PAID","120.00","USD","09:00"),
            e("E02","O02","PAID","40.00","USD","09:01"),
            e("E03","O03","PENDING","80.00","USD","09:02"),
            e("E04","O04","PAID","30.00","EUR","09:03"),
            e("E05","O05","PAID","abc","USD","09:04"),
            e("E06","O06","PAID","200.00","USD","09:05"),
            e("E07","O07","PAID","75.50","USD","09:06"),
            e("E02","O02","PAID","40.00","USD","09:01"),
            e("E08","O08","PAID","0.00","USD","09:08"),
            e("E09","O09","PAID","110.00","USD","09:09"),
            e("E10","O10","PAID","10.25","USD","09:10")
        );

        // Mỗi input tạo một Decision không phụ thuộc lịch sử.
        List<Decision> decisions = raw.stream()
            .map(StatelessEventTransformDemo::decide)
            .toList();

        List<Payment> accepted = decisions.stream()
            .filter(d -> d instanceof Accepted)
            .map(d -> ((Accepted) d).payment())
            .toList();

        List<Dropped> dropped = decisions.stream()
            .filter(d -> d instanceof Dropped)
            .map(d -> (Dropped) d)
            .toList();

        Map<Tier, Long> countsByTier = accepted.stream()
            .collect(Collectors.groupingBy(
                Payment::tier,
                () -> new EnumMap<Tier, Long>(Tier.class),
                Collectors.counting()
            ));

        Map<Tier, BigDecimal> totalsByTier =
            accepted.stream().collect(Collectors.groupingBy(
                Payment::tier,
                () -> new EnumMap<Tier, BigDecimal>(Tier.class),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));

        Map<DropReason, Long> dropCounts = dropped.stream()
            .collect(Collectors.groupingBy(
                Dropped::reason,
                () -> new EnumMap<DropReason, Long>(
                    DropReason.class
                ),
                Collectors.counting()
            ));

        BigDecimal acceptedSum = accepted.stream()
            .map(Payment::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long classified = countsByTier.values().stream()
            .mapToLong(Long::longValue).sum()
            + dropCounts.values().stream()
                .mapToLong(Long::longValue).sum();

        if (classified != raw.size()
                || accepted.size() != 7
                || dropped.size() != 4
                || acceptedSum.compareTo(
                    new BigDecimal("595.75")
                ) != 0) {
            throw new AssertionError("Decision invariant failed");
        }

        System.out.println("raw=" + raw.size());
        System.out.println(
            "accepted=" + accepted.size()
            + ", dropped=" + dropped.size()
        );
        System.out.println("countsByTier=" + countsByTier);
        System.out.println("totalsByTier=" + totalsByTier);
        System.out.println("dropCounts=" + dropCounts);
        System.out.println("acceptedSum=" + acceptedSum);
    }
}
~~~

Kết quả trọng tâm dự kiến:

~~~text
raw=11
accepted=7, dropped=4
countsByTier={HIGH=3, STANDARD=4}
totalsByTier={HIGH=430.00, STANDARD=165.75}
dropCounts={FILTER_STATUS=1, FILTER_CURRENCY=1, INVALID_INPUT=2}
acceptedSum=595.75
~~~

**Diễn giải:**

- E01, E06 và E09 thuộc nhánh HIGH; tổng 430.00.
- E02 hai lần, E07 và E10 thuộc nhánh STANDARD; tổng 165.75.
- E03 bị lọc do PENDING; E04 bị lọc vì EUR nằm ngoài nhánh USD.
- E05 không parse được amount; E08 có amount 0.00; cả hai thuộc INVALID_INPUT.
- Số bản tin được phân loại là 11; số **event logic duy nhất** không được quyết định bởi phép map này.

### Ranh giới của ví dụ Java

Java Stream API xử lý một **collection hữu hạn** và không tự thực hiện việc kết nối broker, theo dõi offset, checkpoint, watermark hay exactly-once effect. Các phép groupingBy/reducing cuối ví dụ chỉ dùng cho **thống kê kiểm chứng batch**, là thao tác cần tổng hợp nhiều bản ghi và vì thế **không phải biến đổi stateless trên luồng vô hạn**.

Hàm decide cố tình không lưu E02 đã gặp. Nếu yêu cầu doanh thu chính xác theo event logic, phải thêm tầng dedup trước aggregate hoặc cơ chế idempotent ở nơi nhận. Không sửa decide bằng cách thêm một HashSet static rồi tuyên bố toàn bộ pipeline vẫn stateless.
## 8. flatMap: Một sự kiện có thể sinh nhiều bản ghi mà vẫn stateless

Không trạng thái **không có nghĩa luôn một-vào-một**. Nếu một sự kiện đã chứa đủ thông tin để tạo nhiều bản ghi con, toán tử flatMap có thể xử lý độc lập mà không phải nhìn các sự kiện trước.

Giả sử event OrderPlaced chứa hai order lines:

~~~text
OrderPlaced:
  eventId = OEV01
  lines:
    - lineId = L01, quantity = 2, unitPrice = 10.00
    - lineId = L02, quantity = 1, unitPrice = 25.00
~~~

Một phép flatMap có thể tạo:

~~~text
LineEvent(OEV01, L01, lineTotal=20.00)
LineEvent(OEV01, L02, lineTotal=25.00)
~~~

Java 17 minh họa trên collection:

~~~java
import java.math.BigDecimal;
import java.util.List;

record OrderLine(
    String lineId, int quantity, BigDecimal unitPrice
) {}

record OrderPlaced(
    String eventId, List<OrderLine> lines
) {}

record LineEvent(
    String parentEventId, String lineId, BigDecimal lineTotal
) {}

List<OrderPlaced> source = List.of(
    new OrderPlaced("OEV01", List.of(
        new OrderLine("L01", 2, new BigDecimal("10.00")),
        new OrderLine("L02", 1, new BigDecimal("25.00"))
    ))
);

List<LineEvent> result = source.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineEvent(
            order.eventId(),
            line.lineId(),
            line.unitPrice().multiply(
                BigDecimal.valueOf(line.quantity())
            )
        ))
    )
    .toList();
~~~

Output có hai phần tử, tương ứng hai line của input. Phép biến đổi vẫn stateless **đối với các sự kiện khác**, vì danh sách line nằm bên trong chính event hiện tại.

### Định danh đầu ra sau fan-out

Nếu retry lại OEV01, flatMap sẽ sinh lại cả L01 và L02. Để sink ghi idempotent, logical key có thể là:

~~~text
(parentEventId, lineId)
~~~

Điều kiện: lineId duy nhất và ổn định trong mỗi OrderPlaced; nếu upstream cho phép cùng lineId xuất hiện nhiều lần với ý nghĩa khác nhau, cần một thành phần identity khác được bảo đảm.

Không tự dùng chỉ số ngẫu nhiên hoặc UUID sinh mới cho từng output trong mỗi lần retry. Một child key không ổn định khiến sink khó nhận biết hai lần phát là cùng một tác động logic.

### Kiểm chứng thay đổi số lượng bản ghi

Với map một-vào-một, có thể dùng:

\[
N_{\mathrm{output}}=N_{\mathrm{input}}.
\]

Với flatMap, bất biến phù hợp hơn là:

\[
N_{\mathrm{output}}
=
\sum_{e\in\mathrm{input}}N_{\mathrm{children}}(e).
\]

Không áp một công thức đối soát một-vào-một cho mọi phép flatMap. Một phép filter có thể tạo **0 đầu ra** cho một event, nhưng cần ghi nhận reason nếu nghiệp vụ yêu cầu đối soát mọi bản tin.

### Khi nào flatMap trở thành stateful?

Nếu sự kiện đầu vào chỉ có orderId, còn danh sách lines phải ghép từ **những sự kiện OrderLine khác** hoặc tra cứu bảng có phiên bản, toán tử cần state hoặc dependency ngoài. Đó không còn là một flatMap độc lập hoàn toàn theo từng event.

## 9. Routing: Một kết quả chính, nhiều nhánh kỹ thuật

Một event có thể đi tới nhiều nhánh để phục vụ các mục đích khác nhau:

- Nhánh thanh toán đã chấp nhận để tiếp tục xử lý.
- Nhánh dữ liệu không đúng phạm vi nghiệp vụ nhưng hợp lệ.
- Nhánh invalid/quarantine để sửa nguồn.
- Nhánh monitoring/audit theo chính sách.

Tuy nhiên, **một bản tin được gửi tới hai sink khác nhau** không nên tự được đếm là hai bản tin nguồn. Hãy phân biệt:

- **Input decision count:** Một reason chính cho mỗi event đã phân loại.
- **Output delivery count:** Số lần gửi thực tế sang từng sink, có thể lớn hơn 1 và bao gồm retry.
- **Logical business effect:** Số tác động nghiệp vụ đã cam kết sau dedup/idempotency.

Ví dụ một event HIGH đồng thời được gửi tới payment processor và hệ thống cảnh báo. Nó có **một quyết định ACCEPT_HIGH**, nhưng **hai delivery targets**. Nếu một target gửi lỗi và retry, số delivery attempts tăng mà số input decision không đổi.

### Sự khác biệt giữa filter và reject

**FILTER_STATUS** trong fixture là một bản PENDING hợp lệ nhưng không thuộc metric PAID; nó không phải dữ liệu lỗi.

**FILTER_CURRENCY** là bản EUR hợp lệ nhưng nằm ngoài nhánh USD. Có thể có nhánh EUR riêng, hoặc giữ trong side output cho báo cáo toàn cục.

**INVALID_INPUT** là bản không đáp ứng hợp đồng schema/amount. Nó cần điều tra hoặc quarantine.

Không ghi cả ba loại vào một bộ đếm dropped_total rồi kết luận nguồn đã bị mất dữ liệu sai định dạng. Ngược lại, không coi mọi bản bị loại là hành vi đúng và bỏ toàn bộ lý do.

### Kiểm soát thứ tự ưu tiên reason

Một bản vừa có amount = abc, vừa currency = EUR được ghi INVALID_INPUT vì ví dụ **validate trước, filter sau**. Nếu nhu cầu nghiệp vụ đòi kiểm tra currency trước parse amount, có thể định nghĩa policy khác, nhưng khi đổi policy cần version hóa và kiểm tra số lượng từng reason.

Quy tắc ưu tiên là một phần của **processing contract**: kết quả và thống kê có thể thay đổi khi đổi thứ tự validate/filter, ngay cả khi số dòng Accepted không đổi.

## 10. Event time: Trích xuất timestamp có thể stateless

Mỗi event có thể chứa eventTime. Việc parse timestamp, chuyển sang Instant và tính **khóa cửa sổ** từ eventTime là phép biến đổi từng phần tử.

Ví dụ cửa sổ cố định 5 phút theo UTC:

\[
\mathrm{windowStart}(t)
=
\left\lfloor\frac{\mathrm{epochSecond}(t)}{300}\right\rfloor\times300.
\]

Những event vào các mốc 09:00:00, 09:04:59 thuộc cửa sổ **[09:00,09:05)**; event lúc 09:05:00 thuộc **[09:05,09:10)**.

Java 17:

~~~java
import java.time.Instant;

static Instant windowStartUtc(Instant eventTime) {
    long startEpochSeconds = Math.multiplyExact(
        Math.floorDiv(eventTime.getEpochSecond(), 300L),
        300L
    );
    return Instant.ofEpochSecond(startEpochSeconds);
}
~~~

**Math.floorDiv** giữ semantics floor cả với epochSeconds âm (trước 1970) và **Math.multiplyExact** giúp phát hiện tràn số; việc chọn epoch-based fixed window là một hợp đồng thời gian cụ thể. Với cửa sổ theo ngày địa phương, phải dùng ZoneId và quy tắc daylight saving phù hợp, không tự chia epochSeconds cho 86.400 rồi gọi là ngày ở mọi múi giờ.

### Gắn window key không giống aggregate window

Ánh xạ một event thành:

~~~text
(eventId=E01, productId=A, windowStart=09:00)
~~~

có thể stateless vì chỉ dựa vào event hiện tại.

Nhưng phép:

~~~text
windowTotals[(productId=A, windowStart=09:00)] += amount
~~~

là **stateful**, vì phải nhớ tổng các event đã xử lý. Việc kết thúc cửa sổ còn phụ thuộc watermark, allowed lateness, retention, late correction và chính sách publish.

### Event time và processing time khác nhau

Một sự kiện phát sinh 09:04 có thể đến lúc 09:12. Nếu nghiệp vụ tính cửa sổ theo event time, nó vẫn thuộc cửa sổ 09:00–09:05. Dùng Instant.now() trong map sẽ đưa nó vào khoảng hiện tại và có thể đổi nhóm khi replay.

Watermark **không cần thiết** để trích xuất eventTime trên từng event; nó là một cơ chế tiến độ của runtime/windowing logic. Việc hỗ trợ sự kiện đến muộn nằm ở downstream stateful operator, không tự xuất hiện từ hàm map.

## 11. Tách rõ stateless stage và stateful stage

Một pipeline thực tế có thể kết hợp hai loại toán tử:

~~~mermaid
flowchart LR
    A["Source events"] --> B["Stateless: decode + normalize"]
    B --> C["Stateless: validate + route"]
    C --> D["Stateful: dedup eventId"]
    D --> E["Stateless: map business fields"]
    E --> F["Stateful: join/window aggregate"]
    F --> G["Sink: upsert/revision"]
~~~

Điều này giúp thiết kế rõ ràng:

- **Stateless stage:** Có thể tái chạy từ từng event, dễ test độc lập, thường dễ phân phối và mở rộng ngang.
- **Stateful dedup:** Phải giữ identity đã gặp trong phạm vi replay/TTL.
- **Stateful join:** Có thể phải lưu hoặc tra version của dữ liệu đối ứng và pending events.
- **Stateful aggregate:** Giữ sum/count hoặc các trạng thái cửa sổ.
- **Sink:** Cần idempotency/transaction hoặc upsert để xử lý retry.

### Đừng dùng productId làm thay eventId khi dedup

Trong fixture, nhiều thanh toán có thể thuộc cùng sản phẩm hoặc order; việc group/route theo sản phẩm không chứng minh chúng trùng nhau. Dedup phải dựa trên danh tính sự kiện logic do nguồn bảo đảm.

Tương tự, một phép biến đổi stateless có thể tạo khóa:

~~~text
(source, eventId)
~~~

nhưng thao tác **kiểm tra khóa đó đã thấy chưa** vẫn yêu cầu state hoặc unique index ngoài.

### Stateful downstream có thể thay đổi kết quả khi dữ liệu đến muộn

Nếu window aggregate đã phát tổng 100.00, sau đó có thêm một thanh toán hợp lệ thuộc cùng event-time window, cần cộng/trừ theo chính sách revision. Stateless mapper chỉ tạo cùng bản ghi canonical; nó không quyết định liệu cửa sổ đã final hay có thể sửa.

## 12. Batch Java Stream API không phải một streaming engine

Java **Stream API** làm việc trên nguồn như Collection, array hoặc generator; các phép lazy intermediate operation chỉ thực thi khi có terminal operation. Nó là một công cụ xử lý dữ liệu theo pipeline trong JVM.

Một **streaming engine** sản xuất thường còn có:

- Kết nối nguồn phát liên tục như broker/CDC.
- Theo dõi partition, cursor, source offset và consumer ownership.
- Serialization/deserialization và schema evolution.
- Keyed state, state store và checkpoint.
- Event-time windows, watermark và allowed lateness.
- Điều tiết tải, backpressure, batching và retry.
- Cơ chế phục hồi sau crash, rebalance và failover.
- Semantics của sink và khả năng ghi/commit.

Vì vậy:

~~~java
List<Decision> decisions =
    rawEvents.stream().map(StatelessEventTransformDemo::decide).toList();
~~~

là một mô phỏng hợp lý cho **tập hữu hạn**. Nhưng nó không biến List thành topic Kafka, không hỗ trợ watermark tự động và không giữ progress qua restart.

### Lazy evaluation và side effect

Trong Java Stream API, intermediate operations như map/filter có thể lazy và không chạy nếu không có terminal operation. Việc nhét ghi database hoặc gửi email vào map/peek dẫn đến hành vi khó suy luận khi pipeline đổi hoặc tối ưu, đặc biệt trong xử lý song song.

**Cách phù hợp:** Biến đổi dữ liệu thành Decision/command mô tả tác động cần thực hiện, rồi giao nó cho một tầng sink có cơ chế ghi và retry rõ. Tách **định nghĩa kết quả** khỏi **thực thi side effect**.

### Collectors là các phép tích lũy

Collectors.groupingBy, counting và reducing trong ví dụ **cần xây trạng thái trung gian** để tạo bảng thống kê. Chúng thuộc phần kiểm chứng batch, không chứng minh chuỗi xử lý thuần map/filter là stateful. Một hàm riêng có thể stateless dù pipeline bao quanh nó có stateful collectors.

## 13. Phân tán: Stateless dễ mở rộng, không phải không có ràng buộc

Khi không cần chia sẻ lịch sử các event, một processor có thể áp hàm map/filter độc lập trên nhiều partition:

~~~mermaid
flowchart TB
    S["Source partitions"] --> W1["Worker 1: same pure transform"]
    S --> W2["Worker 2: same pure transform"]
    S --> W3["Worker 3: same pure transform"]
    W1 --> O["Outputs / sinks"]
    W2 --> O
    W3 --> O
~~~

Nhưng vẫn có các yêu cầu:

1. **Cùng ruleVersion/schemaVersion:** Nếu worker 1 dùng threshold 100 còn worker 2 dùng threshold 200, kết quả khác dù cả hai hàm đều stateless.
2. **Thread safety:** Không chia sẻ formatter hoặc mutable cache không an toàn giữa nhiều thread.
3. **Order semantics:** Worker có thể hoàn tất các event theo thứ tự khác nguồn, kể cả mỗi hàm đều độc lập.
4. **Stable routing key:** Nếu downstream aggregate theo productId, mọi đóng góp cần được hợp nhất đúng khóa sau shuffle.
5. **Idempotent output:** Bản tin có thể được xử lý lại khi một worker lỗi hoặc bị rebalance.
6. **Bounded queue/buffer:** Không lưu state nghiệp vụ không có nghĩa runtime không dùng RAM cho dữ liệu đang inflight.
7. **Nhất quán cấu hình:** Khi deploy phiên bản mới, cần kế hoạch chuyển đổi hoặc manifest xác định event nào được tính theo version nào.

### Thứ tự hoàn thành không còn là thứ tự nhận

Giả sử E01 mất 20 ms để parse, E02 mất 2 ms. Trong môi trường song song, E02 có thể ra trước E01. Điều đó không làm kết quả của từng event sai, nhưng nếu sink hoặc doanh nghiệp yêu cầu thứ tự, phải có **điều kiện thứ tự riêng**.

Phép nối chuỗi, first/last hay các cập nhật trạng thái phụ thuộc thứ tự không thể tự được bảo đảm bởi một nhóm map worker không trạng thái chạy tự do.

### Tái phân vùng theo khóa

Việc tính productId từ event có thể stateless; việc chuyển những event cùng productId về một keyed operator có thể gây **shuffle mạng** và tạo hot key. Phải tính throughput, phân phối khóa và khả năng stateful downstream chịu tải; không gọi toàn bộ pipeline là stateless chỉ vì giai đoạn đầu là map.

## 14. Replay, checkpoint và sink: Runtime vẫn có trạng thái

Khi worker crash, source có thể gửi lại bản tin chưa được ack. Hàm decide vẫn trả cùng kết quả cho cùng event, nhưng nếu sink ghi append vô điều kiện, kết quả nghiệp vụ có thể bị nhân đôi.

Tình huống:

~~~text
E02 at source position 101
  -> decide(E02) = ACCEPT STANDARD 40.00
  -> append 40.00 at sink
  -> crash before acknowledging position 101
  -> replay E02
  -> decide(E02) = ACCEPT STANDARD 40.00 again
  -> append 40.00 again
~~~

Cả hai lần decide đều **đúng và stateless**, nhưng tổng sink bị sai nếu không có idempotency hoặc dedup.

### Các chiến lược xử lý

| Chiến lược | Tác dụng | Ranh giới cần chú ý |
| --- | --- | --- |
| Dedup theo eventId | Chặn xử lý lặp logic | Phải giữ state/TTL/namespace đúng |
| Unique constraint ở sink | Một logical key chỉ có một bản hiện hành | Cần xử lý conflict payload và migration |
| Upsert theo eventId + version | Replay ghi lại cùng kết quả | Không phù hợp mọi dạng side effect append |
| Transactional output | Liên kết output với tiến độ khi nền tảng hỗ trợ | Phải xác nhận sink thực sự tham gia |
| Outbox/inbox | Ghi business effect và dấu giao tiếp trong transaction DB | Delivery attempts có thể vẫn trùng |
| Atomic batch replacement | Chạy lại cùng snapshot không cộng dồn | Cần publish gate và revision |

**Không trạng thái ở toán tử không loại bỏ nhu cầu checkpoint** của engine. Nguồn vẫn cần biết partition, offset hoặc cursor đã được xử lý an toàn. Downstream có thể có keyed state, window và join history. Sink vẫn cần biết thao tác nào được thực hiện bền vững.

### Ack và trạng thái thực sự đã ghi

Nếu nguồn được ack trước khi sink commit, crash có thể làm mất tác động. Nếu sink commit trước khi ack, crash có thể dẫn tới replay; cần idempotency. Thiết kế chính xác phải quy định thứ tự, transaction scope và trạng thái retry, không suy từ tên “map” hay “stateless”.

**Exactly-once effect** là thuộc tính của đường dữ liệu từ nguồn qua state đến sink trong một phạm vi đã xác định, không phải thuộc tính tự thân của một hàm biến đổi không trạng thái.
## 15. Lỗi dữ liệu: Phân loại đúng trước khi retry hoặc quarantine

Một phép biến đổi stateless vẫn có thể thất bại vì input không hợp lệ hoặc dependency bên ngoài gặp lỗi. Quan trọng là **phân biệt lỗi có thể sửa bằng dữ liệu mới** với lỗi hệ thống có thể phục hồi bằng retry.

| Tình huống | Loại lỗi | Hành động đề xuất |
| --- | --- | --- |
| amount = abc | Dữ liệu không đúng schema | INVALID_INPUT, quarantine có reason |
| amount = 0 khi policy yêu cầu > 0 | Vi phạm hợp đồng nghiệp vụ | INVALID_INPUT hoặc business rejection rõ ràng |
| eventTime sai ISO format | Lỗi parse | Ghi row/event identity để sửa |
| currency EUR ngoài nhánh USD | Bản ghi hợp lệ ngoài phạm vi | FILTER_CURRENCY/route riêng, không quarantine như lỗi |
| status PENDING | Không thuộc metric PAID | FILTER_STATUS, không coi là mất dữ liệu |
| eventId thiếu | Không thể định danh logic | INVALID_INPUT và truy vết source position |
| Chưa kết nối được broker | Lỗi hạ tầng | Retry/reconnect theo backoff |
| Sink timeout | Không rõ tác động đã commit hay chưa | Tra idempotency key hoặc retry an toàn |
| Config rule chưa tải được | Lỗi phụ thuộc triển khai | Không tự áp một rule ngẫu nhiên |
| JSON/schema mới chưa hỗ trợ | Có thể là schema evolution | Side output/blocked; cập nhật parser có version |

Trong Java demo, decide biến lỗi parse thành Dropped(INVALID_INPUT). Đây là cách **tách quyết định dữ liệu khỏi lỗi hạ tầng**: mã không nuốt mọi RuntimeException như thể mọi thứ đều là input lỗi.

### Đừng retry vô hạn một poison message

Một bản amount = abc sẽ không trở thành số hợp lệ sau 1.000 lần retry với cùng parser và input. Nên có policy về quarantine/dead-letter, lưu:

~~~text
source name + partition/offset or file/row
eventId (nếu đọc được)
schemaVersion / ruleVersion
reasonCode
receivedAt or attempt metadata
raw payload reference with controlled access
~~~

Khi ghi quarantine là yêu cầu bắt buộc, không được ack source trước khi **quyết định loại/quarantine** được lưu bền vững. Nếu quarantine sink bị lỗi, việc coi input là đã xử lý thành công có thể làm mất bằng chứng.

### Không lộ thông tin nhạy cảm trong thông báo lỗi

Thông điệp có thể chứa định danh khách hàng hoặc dữ liệu nhạy cảm. Với log/metrics, ghi reasonCode, eventId phù hợp chính sách và traceId; payload đầy đủ nên lưu ở nơi có quyền truy cập, mã hóa và retention cụ thể. Không lấy toàn bộ raw payload làm nhãn metric.

## 16. Backpressure: Không có state nghiệp vụ vẫn có hàng đợi

Một lỗi suy luận phổ biến là: “Phép map/filter không giữ state, vậy luồng có thể chạy vô hạn mà không dùng bộ nhớ.” Thực tế hệ thống có:

- Buffer nhận từ broker/network.
- Batch đầu vào chưa parse.
- Hàng đợi chờ worker CPU.
- Buffer đang chờ ghi sink.
- Inflight requests, retry và thông tin theo dõi progress.
- Bộ nhớ tạm cho đối tượng canonical được tạo.

Nếu tốc độ nguồn \(\lambda\) lớn hơn khả năng xử lý cuối đường ống \(\mu\), backlog có thể tăng xấp xỉ:

\[
\frac{dQ}{dt}=\lambda-\mu,\quad\text{khi }\lambda>\mu.
\]

Giả sử nguồn gửi **15.000 event/s**, sink chỉ commit **12.000 event/s**. Nếu không có điều tiết, backlog tăng **3.000 event/s**. Sau 60 giây:

\[
Q(60)\approx 3.000\times60=180.000\ \text{events}.
\]

Nếu mỗi message trung bình **1 KiB raw**, chỉ phần payload đã xấp xỉ **175,8 MiB**, chưa tính object overhead, queue nodes, decoder và các bản copy. Đây là **ước lượng minh họa**, không phải giới hạn bộ nhớ thật.

### Các biện pháp điều tiết

- **Bounded queue:** Giới hạn số event/byte đang chờ; có chính sách đầy queue.
- **Backpressure đến nguồn:** Ngừng/tạm giảm đọc khi downstream không bắt kịp, nếu nguồn hỗ trợ.
- **Bounded concurrency:** Giới hạn số worker và số ghi sink đồng thời.
- **Batching vừa đủ:** Gộp các lần ghi theo số dòng/byte/time để giảm overhead nhưng không làm transaction quá lớn.
- **Rate limiting:** Đảm bảo không vượt quota hoặc gây quá tải reference API/sink.
- **Retry with backoff:** Giảm retry storm khi hệ thống ngoài lỗi.
- **Load shedding có hợp đồng:** Chỉ bỏ dữ liệu khi có chính sách rõ; thanh toán không thể âm thầm bỏ để tăng throughput.

**Backpressure không phải phép biến đổi stateful của từng event.** Nó là cơ chế vận hành điều chỉnh tốc độ và số lượng công việc inflight. Kết quả quyết định từ hàm map vẫn nên giữ nguyên khi tốc độ xử lý thay đổi.

### Kết quả có thể đúng nhưng SLA vẫn không đạt

Một pipeline xử lý đúng từng event nhưng chậm 15 phút so với nguồn vẫn không đáp ứng báo cáo thời gian thực. Hãy theo dõi throughput cuối đường, source-to-sink lag, queue depth, p95/p99 latency, lỗi sink và thời gian khôi phục, không chỉ số lần hàm decide chạy thành công.

## 17. Kiểm thử thuộc tính của phép biến đổi không trạng thái

Bên cạnh fixture cố định, nên kiểm tra những thuộc tính phù hợp với ý nghĩa stateless.

### 17.1. Cùng input, cùng rule, cùng kết quả

Với event E01:

\[
f(E01,c_v)=f(E01,c_v).
\]

Trên hai lần chạy cùng dữ liệu và cấu hình, kết quả Accepted(HIGH, 120.00) phải tương đương. Nếu kết quả khác nhau, kiểm tra phụ thuộc ẩn như clock, random, locale, external lookup hoặc config mutable.

**Không hiểu công thức này thành khẳng định sink được ghi một lần.** Hàm được gọi hai lần có thể tạo **hai output giống nhau**; việc loại tác động trùng là trách nhiệm ở tầng khác.

### 17.2. Kết quả từng event không phụ thuộc thứ tự nhận

Với hàm thật sự độc lập, đổi thứ tự input có thể thay **thứ tự output**, nhưng **đa tập (multiset) các Decision** phải tương đương khi có cùng phiên bản cấu hình.

Ví dụ raw = [E01, E02, E03] và raw = [E03, E01, E02] có cùng các Decision sau khi so bằng khóa/giá trị, dù output list được sắp khác. Đây là một phép kiểm thử mạnh khi chuyển từ xử lý tuần tự sang nhiều worker.

**Không dùng Set để so nếu fixture có replay** vì Set sẽ tự loại bản lặp và che lỗi. Phải so multiset hoặc Map theo decision fingerprint kèm multiplicity.

### 17.3. Cardinality của map, filter và flatMap

| Loại | Bất biến đúng | Ví dụ |
| --- | --- | --- |
| map một-vào-một | Một Decision cho mỗi input | 11 raw → 11 Decisions |
| filter | Accepted + Dropped = input sau phân loại | 7 accepted + 4 dropped = 11 |
| flatMap | Output = tổng số children mỗi input | Một order 2 lines → 2 LineEvents |
| route fan-out nhiều sink | Tổng delivery có thể lớn hơn số input | Một HIGH phát tới payment + alert |
| dedup riêng | Số logical unique có thể ít hơn số deliveries | E02 replay xuất hiện hai lần |

Đừng áp công thức “raw = accepted + invalid” nếu còn những nhánh lọc hợp lệ, duplicate và các tuyến nghiệp vụ khác.

### 17.4. Tính thành phần và phiên bản hóa

Nếu có hai phép stateless \(f\) và \(g\), composition \(g(f(e))\) cũng có thể stateless, miễn cả hai không dùng hidden cross-event state. Nhưng **đổi thứ tự** \(g(f(e))\) thành \(f(g(e))\) thường không hợp lệ vì kiểu dữ liệu và ngữ nghĩa khác.

Một thay đổi nhỏ như đưa filter trước validation có thể đổi reason chính. Vì vậy cần pin ruleVersion và thử regression khi cấu trúc pipeline thay đổi.

### 17.5. Idempotent transform không đồng nghĩa stateless transform

Một phép chuẩn hóa như trim có thể **idempotent**:

\[
trim(trim(s))=trim(s).
\]

Nhưng nhiều phép map thông thường không idempotent. Ví dụ tăng giá trị amount thêm 10 ở mỗi lần gọi thì \(f(f(x))\ne f(x)\), dù mỗi lần chỉ nhìn input hiện tại. Không yêu cầu mọi phép stateless phải idempotent theo nghĩa \(f(f(x))=f(x)\).

Trong streaming, điều cần thiết khi replay là **cùng event logic tạo output tương đương**, còn sink/dedup đảm bảo **tác động cuối** không nhân bản.

## 18. Bộ kiểm thử đầy đủ cho fixture và các tình huống lỗi

| Kiểm thử | Đầu vào/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| HIGH ở ngưỡng | amount=100.00, PAID, USD | HIGH |
| STANDARD sát ngưỡng | amount=99.99 | STANDARD |
| Amount rất nhỏ hợp lệ | amount=0.01 | STANDARD |
| Amount bằng 0 | amount=0.00 | INVALID_INPUT |
| Amount âm | amount=-1.00 | INVALID_INPUT theo contract ví dụ |
| Amount thừa phần lẻ có nghĩa | 75.505 | INVALID_INPUT, không âm thầm làm tròn |
| Amount sai format | abc | INVALID_INPUT |
| Status PENDING | Dữ liệu hợp lệ | FILTER_STATUS |
| Currency EUR | Status PAID, amount hợp lệ | FILTER_CURRENCY |
| Currency viết thường | usd | USD sau normalize nếu hợp đồng cho phép |
| eventId thiếu | null hoặc chỉ khoảng trắng | INVALID_INPUT |
| timestamp sai | Chuỗi không parse được thành Instant | INVALID_INPUT |
| E02 gửi lại y hệt | Hai thông điệp | Hai Decision STANDARD, không tự dedup |
| EventId trùng nhưng payload khác | Hai thông điệp khác nhau | Stateless mapping tạo hai Decisions; conflict phải được phát hiện ở tầng dedup |
| Đảo thứ tự input | Cùng multiset events | Cùng multiset Decisions |
| Chạy parallel | Cùng input/rule | Giá trị từng Decision tương đương; output order theo contract |
| Thay rule threshold | 100.00 → 200.00 | Kết quả đổi theo ruleVersion được ghi nhận |
| flatMap order hai dòng | L01, L02 | Hai child events có identity ổn định |
| flatMap empty list | Không có line | Không có child event, vẫn có quyết định input nếu cần audit |
| Worker crash trước ack | Event xử lý lại | Hàm cho cùng Decision, sink bảo vệ hiệu lực |
| Sink tạm lỗi | Timeout | Retry/backoff, không gán INVALID_INPUT |
| Quarantine sink lỗi | Không ghi được rejected decision | Không ack như đã xử lý thành công nếu contract yêu cầu lưu reject |
| EventTime đến không theo thứ tự | 09:04 đến sau 09:06 | windowStart từ eventTime không đổi |
| Window aggregate | Nhiều event cùng khóa | Cần state ở downstream, không coi map là đủ |
| Backpressure | Sink chậm hơn nguồn | Buffer có giới hạn, lag được giám sát |
| Partition/rebalance | Event chuyển worker | Cùng quyết định theo ruleVersion |
| Đổi locale máy | Chạy trên node khác | Parse/canonicalization ổn định |
| Input null | Null RawEvent | Lỗi/hành vi theo contract, không che lỗi hệ thống |
| Output schema evolution | Thêm trường mới | Mapping version và consumer compatibility rõ ràng |

### Các bất biến số học

Trên 11 thông điệp đã phân loại:

\[
11=7\ \mathrm{Accepted}+4\ \mathrm{Dropped}.
\]

\[
7=3\ \mathrm{HIGH}+4\ \mathrm{STANDARD}.
\]

\[
4=1\ \mathrm{FILTER\_STATUS}
+1\ \mathrm{FILTER\_CURRENCY}
+2\ \mathrm{INVALID\_INPUT}.
\]

Tổng amount ở nhánh Accepted **theo lần nhận**:

\[
430{,}00+165{,}75=595{,}75\ \mathrm{USD}.
\]

Sau dedup thật sự E02 ở downstream:

\[
595{,}75-40{,}00=555{,}75\ \mathrm{USD}.
\]

Đây là **hai thước đo khác nhau**: tổng theo deliveries đã qua stateless transform và tổng theo unique logical events. Phải đặt tên rõ ràng cho metric để tránh công bố 595.75 như doanh thu thực.

### Kiểm tra bằng full batch và các mini-batch

Chia cùng 11 dòng thành các đoạn [1–3], [4–7], [8–11], rồi chạy decide độc lập trên từng đoạn. Ghép các Decision và so với một lần map trên cả 11 dòng.

Nếu ruleVersion và input giữ nguyên, giá trị các Decision phải tương đương. Nhưng nếu dùng một Set eventId **chỉ sống trong từng mini-batch**, E02 ở hai đoạn khác nhau vẫn bị cộng hai lần: đó là bằng chứng **không thể** triển khai dedup xuyên luồng bằng một hàm local stateless.

## 19. Bài thực hành tăng dần

### Bài 1 — Phân loại stateless/stateful

Đánh dấu từng thao tác là stateless hoặc stateful: parse Instant, filter PAID, tính tier, dedup eventId, tính windowStart, sum theo product/window, chọn latest version, flatMap danh sách line trong cùng event.

**Đạt khi:** Giải thích được vì sao tính windowStart có thể stateless còn sum của cửa sổ phải giữ state.

### Bài 2 — Chạy ví dụ Java 17

Chạy StatelessEventTransformDemo với 11 dòng fixture. Thêm E11=PAID, 99.99 USD và E12=PAID, 100.00 USD. Kiểm tra kết quả ở hai phía ngưỡng.

**Đạt khi:** Đối soát raw = accepted + dropped, có quy tắc phân loại reason xác định và không làm tròn tiền ngoài policy.

### Bài 3 — Viết flatMap một-vào-nhiều

Tạo OrderPlaced chứa 3 order lines; flatMap thành các LineEvent với parentEventId + lineId ổn định. Thử replay cùng OrderPlaced.

**Đạt khi:** Tính đúng child count, chỉ rõ vì sao replay sinh lại child events và nơi nào cần idempotency.

### Bài 4 — Đổi thứ tự và chạy song song

Hoán vị một tập events và chạy các phép map/filter ở chế độ tuần tự lẫn parallelStream. So kết quả theo multiset, không so thứ tự tùy tiện khi hệ thống cho phép reorder.

**Đạt khi:** Cùng input và ruleVersion tạo Decision tương đương, không dùng mutable Map chia sẻ để làm nhiệm vụ map.

### Bài 5 — Tính khóa cửa sổ mà không gộp

Viết hàm windowStartUtc cho fixed windows 5 phút. Cho hai sự kiện có eventTime 09:04:59 và 09:05:00, cùng processingTime 09:10.

**Đạt khi:** Event thứ nhất ở cửa sổ 09:00, thứ hai ở 09:05; không nhầm processing time với event time.

### Bài 6 — Bổ sung tầng stateful cần thiết

Sau stateless decide, thêm một tầng dedup theo eventId trên một batch hữu hạn bằng Java Collections. Đối soát tổng 595.75 trước dedup và 555.75 sau dedup, đồng thời báo conflict khi cùng eventId nhưng nội dung khác.

**Đạt khi:** Phân biệt hai tầng theo semantics, và không đặt bộ Set dùng xuyên các event vào trong hàm decide.

### Bài 7 — Mô phỏng crash và sink idempotent

Giả sử E02 được gửi tới sink nhưng worker crash trước ack source. Cho event được xử lý lại, thiết kế một khóa idempotency cho bản thanh toán và lưu output bằng upsert hoặc unique constraint.

**Đạt khi:** Hai attempts tạo một logical effect; bộ đếm attempts tách khỏi số thanh toán duy nhất.

### Bài 8 — Backpressure và fault injection

Nguồn 15.000 event/s, sink 12.000 event/s. Tính backlog sau 60 giây, đề xuất bounded queue và concurrency limit, sau đó gây sink timeout hoặc quarantine failure.

**Đạt khi:** Giải thích được vì sao stateless mapper không tự giải quyết bộ nhớ/lag, và khi nào tiến source offset được xem là an toàn.

## 20. Checklist trước khi triển khai phép biến đổi không trạng thái

- [ ] Xác định chính xác thao tác cần xử lý độc lập trên từng event.
- [ ] Phân biệt stateless với pure, deterministic và idempotent.
- [ ] Có schema/contract cho ID, status, currency, amount và eventTime.
- [ ] Chuẩn hóa đúng kiểu, đơn vị, timezone, decimal và case theo hợp đồng.
- [ ] Không dùng mutable state xuyên event trong map/filter mà vẫn gọi là stateless.
- [ ] Không dùng đồng hồ hiện tại hoặc config mutable cho output nghiệp vụ cần replay.
- [ ] Trả Decision/command rõ ràng thay vì ghi sink ngay trong callback.
- [ ] Phân loại accepted, filtered và invalid với reason có ưu tiên rõ.
- [ ] Có đường xử lý/quarantine cho input lỗi, không bỏ âm thầm.
- [ ] FlatMap có cardinality và child identity ổn định khi retry.
- [ ] Hiểu key/windowStart mapping khác keyed/window aggregation.
- [ ] Phân biệt Java Stream API hữu hạn với runtime streaming có broker/checkpoint.
- [ ] Dedup, join, count, sum, latest state được giao đúng tầng stateful.
- [ ] Không coi bản replay là unique event chỉ vì map tạo cùng output.
- [ ] Sink và source progress có chiến lược retry/ack/idempotency thích hợp.
- [ ] Có quy tắc ordering và partitioning khi chạy nhiều worker.
- [ ] Đồng bộ schemaVersion/ruleVersion giữa các worker khi rollout.
- [ ] Có bounded buffers, rate limit, backpressure và metric latency.
- [ ] Test determinism, đảo thứ tự và so multiset các Decision.
- [ ] Test invalid input, retry, DLQ failure, late event và sink timeout.
- [ ] Đối soát riêng số input deliveries, logical unique events và committed effects.
- [ ] Không tuyên bố exactly-once end-to-end chỉ vì hàm biến đổi không có state.

**Điểm cốt lõi:** Phép biến đổi không trạng thái biến mỗi event thành kết quả dựa trên **chính nội dung event và quy tắc đã chốt**. Nó rất phù hợp với chuẩn hóa, map, filter, flatMap, định tuyến và tính khóa thời gian, giúp pipeline DATA_PROCESSING dễ kiểm thử, tái lập và mở rộng ngang. Nhưng **không trạng thái ở phép biến đổi không đồng nghĩa không có trạng thái ở toàn hệ thống**: dedup, join, grouping, cửa sổ, checkpoint, nguồn và sink vẫn cần hợp đồng tiến độ, backpressure, idempotency và phục hồi. Thiết kế đúng là tách rõ trách nhiệm từng tầng, bảo toàn dữ liệu và kiểm chứng kết quả cả khi luồng đến muộn, sai thứ tự hoặc được phát lại.





