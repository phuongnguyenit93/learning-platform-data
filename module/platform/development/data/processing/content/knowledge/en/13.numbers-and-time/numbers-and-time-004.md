# Quy tắc làm tròn và thời điểm áp dụng

Giả sử hệ thống thu phí **2,5%** trên mỗi giao dịch thanh toán. Ba giao dịch, mỗi giao dịch **101 VND**, có phí chính xác trước khi làm tròn là **2,525 VND**. Nếu làm tròn từng giao dịch đến VND nguyên theo quy tắc `HALF_UP`, mỗi phí thành **3 VND** và tổng phí đã ghi là **9 VND**. Nếu cộng các khoản phí chưa làm tròn trước rồi mới làm tròn tổng nhóm, ta nhận **7,575 → 8 VND**. Cả hai phép tính đều dùng cùng tỷ lệ và cùng cách làm tròn, nhưng **khác thời điểm áp dụng**, dẫn đến **chênh lệch 1 VND**.

Vì vậy, câu hỏi trong pipeline dữ liệu không chỉ là **“làm tròn theo cách nào?”**, mà còn là **“làm tròn đại lượng nào, đến mức chính xác nào, tại bước nào, và kết quả nào có giá trị pháp lý/nghiệp vụ?”**. Nếu chọn sai thời điểm, phép chuẩn hóa, biến đổi, join, gom nhóm và tổng hợp có thể làm sai doanh thu, phí, thuế, tỷ giá hoặc thống kê dù chương trình không báo lỗi.

Bài thuộc chương **Số và thời gian** của module **DATA_PROCESSING**. Ta sẽ dùng Java 17, Java Collections và Stream API để thiết kế quy tắc làm tròn và đối soát trên batch; sau đó xem xét streaming, xử lý phân tán, cửa sổ thời gian, trạng thái, backpressure, lỗi và tính đúng khi phát lại dữ liệu.

## 1. Làm tròn là một quyết định nghiệp vụ, không chỉ là định dạng

**Làm tròn** (*rounding*) là ánh xạ một giá trị có độ chính xác cao sang một giá trị thuộc miền độ chính xác được phép, theo một quy tắc chọn phần giữ lại. Ví dụ:

```text
Giá trị chính xác:  2.525 VND
Đơn vị đầu ra:     1 VND
Quy tắc:           HALF_UP
Giá trị sau round: 3 VND
```

Ngược lại, hiển thị `2.525` thành chuỗi `"2,53"` trên giao diện **chỉ là phép định dạng** nếu giá trị dùng tính toán vẫn là `2.525`. Khi chuỗi hiển thị được ghi ngược vào dữ liệu hoặc dùng làm đầu vào của phép cộng tiếp theo, việc “chỉ để hiển thị” đã trở thành **một lần mất độ chính xác thật sự**.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Giá trị chính xác nội bộ** | `2.525` | Dùng tính toán theo công thức và độ chính xác đã xác định |
| **Đơn vị đo** | `VND`, `USD`, giây, mili giây | Xác định **đại lượng** trước khi áp quy tắc độ chính xác |
| **Scale** | Hai chữ số sau dấu thập phân: `12.34` | Số chữ số ở phần thập phân của `BigDecimal` |
| **Precision** | `123.45` có 5 chữ số có nghĩa | Tổng số chữ số có nghĩa của `BigDecimal` |
| **Rounding mode** | `HALF_UP`, `HALF_EVEN`, `DOWN` | Cách chọn giá trị ở hai phía của ngưỡng |
| **Rounding point** | Sau từng dòng phí hoặc sau tổng nhóm | **Thời điểm áp dụng** làm tròn trong pipeline |
| **Giá trị đã được chốt** | Phí trên hóa đơn 3 VND | Có thể là đầu vào ràng buộc cho các bước tiếp theo |

**Không có một cách làm tròn đúng cho mọi lĩnh vực.** Thuế, thanh toán, ngân hàng, kế toán, đối soát thanh toán, chỉ số phân tích và hiển thị có thể yêu cầu các quy tắc khác nhau. Quy tắc phải được định nghĩa trong hợp đồng và thống nhất với nghiệp vụ, không tự suy từ tên field hoặc mặc định của thư viện.

### 1.1. Làm tròn, cắt phần thập phân và làm tròn xuống không giống nhau

Trong Java:

- `RoundingMode.DOWN` là **hướng về 0**, không phải “xuống âm vô cùng”.
- `RoundingMode.FLOOR` là **hướng âm vô cùng**.
- `RoundingMode.CEILING` là **hướng dương vô cùng**.
- `RoundingMode.UP` là **ra xa 0**.

Sự khác biệt đặc biệt quan trọng đối với **giá trị âm** như hoàn tiền hoặc điều chỉnh số dư. Chẳng hạn `-2.9` làm tròn đến số nguyên cho kết quả `-2` với `DOWN`, nhưng `-3` với `FLOOR`.

### 1.2. Thời điểm làm tròn phải đi cùng đơn vị

`amountVnd=1500` là số tiền VND; `rate=0.025` là tỷ lệ 2,5%; `feeExact=37.500 VND` là đại lượng tiền sau nhân. Làm tròn `rate` về hai chữ số thập phân trước khi nhân (`0.025 → 0.03`) **khác** làm tròn `feeExact` về VND nguyên sau khi nhân.

Hợp đồng phải xác định:

1. Đơn vị và miền giá trị của **đầu vào**;
2. Công thức **trung gian** và độ chính xác được giữ;
3. Đơn vị/scale của **đầu ra có ràng buộc nghiệp vụ**;
4. Rounding mode;
5. Điểm làm tròn (dòng, nhóm, hóa đơn, ngày, lúc ghi sổ hay lúc hiển thị);
6. Quy tắc phân bổ chênh lệch sau làm tròn và cách đối soát.

## 2. Các chế độ làm tròn của `RoundingMode`

Java cung cấp `java.math.RoundingMode`. Bảng dưới minh họa **làm tròn về số nguyên**:

| Mode | Ý nghĩa | `+2.5` | `-2.5` | `+2.9` | `-2.9` |
| --- | --- | ---: | ---: | ---: | ---: |
| `UP` | Luôn ra xa 0 khi phải bỏ phần lẻ | 3 | -3 | 3 | -3 |
| `DOWN` | Luôn hướng về 0 | 2 | -2 | 2 | -2 |
| `CEILING` | Hướng dương vô cùng | 3 | -2 | 3 | -2 |
| `FLOOR` | Hướng âm vô cùng | 2 | -3 | 2 | -3 |
| `HALF_UP` | Gần nhất; khi đúng nửa, ra xa 0 | 3 | -3 | 3 | -3 |
| `HALF_DOWN` | Gần nhất; khi đúng nửa, hướng về 0 | 2 | -2 | 3 | -3 |
| `HALF_EVEN` | Gần nhất; đúng nửa, chọn chữ số giữ lại chẵn | 2 | -2 | 3 | -3 |
| `UNNECESSARY` | Cấm làm tròn nếu có phần phải bỏ khác 0 | Lỗi | Lỗi | Lỗi | Lỗi |

`HALF_EVEN` còn gọi là *banker's rounding*, nhưng tên gọi này **không có nghĩa mọi ngân hàng đều bắt buộc dùng nó**. Ví dụ `2.5 → 2` và `3.5 → 4` với `HALF_EVEN`, vì khi đúng nửa, nó chọn số nguyên chẵn gần nhất. `HALF_UP` cho `2.5 → 3` và `3.5 → 4`.

Ví dụ Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("2.5");
System.out.println(x.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(x.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(new BigDecimal("3.5")
    .setScale(0, RoundingMode.HALF_EVEN));                  // 4
System.out.println(new BigDecimal("-2.9")
    .setScale(0, RoundingMode.DOWN));                       // -2
System.out.println(new BigDecimal("-2.9")
    .setScale(0, RoundingMode.FLOOR));                      // -3
```

Đúng nửa là khái niệm **theo đơn vị của chữ số cần giữ lại**, không chỉ khi phần thập phân bằng `.5`. Làm tròn đến **hai chữ số sau dấu thập phân**:

```text
Giá trị  Mode        Kết quả
1.005    HALF_UP     1.01
1.005    HALF_EVEN   1.00
1.015    HALF_EVEN   1.02
-1.005   HALF_UP    -1.01
-1.005   HALF_EVEN  -1.00  (giá trị số bằng -1)
```

Chọn mode là một phần của hợp đồng; tránh những lệnh không chỉ định mode khi phép chia không có biểu diễn thập phân hữu hạn.

## 3. Số trong Java: `double`, `long` và `BigDecimal`

### 3.1. `double` không biểu diễn chính xác hầu hết số thập phân

Số dấu phẩy động nhị phân như `double` thường không biểu diễn chính xác `0.1` hay `0.2`:

```java
System.out.println(0.1 + 0.2); // 0.30000000000000004
```

Đây là tính chất biểu diễn của chuẩn dấu phẩy động, **không phải lỗi Java**. `double` phù hợp với nhiều thống kê khoa học, đo lường và tính toán chấp nhận sai số, nhưng không nên mặc định dùng cho tiền có yêu cầu đối soát chính xác từng đơn vị.

Đối với dữ liệu thập phân từ nguồn, ưu tiên:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal exact = a.add(b);
System.out.println(exact); // 0.3
```

**Không dùng `new BigDecimal(0.1)` để diễn đạt chính xác 0,1 thập phân:** constructor từ `double` nhận đúng giá trị nhị phân đã xấp xỉ. `BigDecimal.valueOf(0.1)` thường cho biểu diễn thập phân quen thuộc dựa trên `Double.toString`, nhưng tốt nhất vẫn **parse chuỗi gốc theo hợp đồng** để không đánh mất thông tin từ trước.

### 3.2. Số nguyên của đơn vị nhỏ nhất

Nếu hệ thống chỉ chấp nhận VND nguyên, `long amountVnd` có thể đơn giản và chính xác **trong phạm vi không tràn**. Nếu quản lý USD với hai chữ số thập phân, có thể dùng số nguyên cent. Tuy nhiên:

- Phép nhân tỷ lệ phí, thuế hoặc đổi tiền có thể sinh ra **phần nhỏ hơn một đơn vị**.
- `long` có giới hạn; cộng/tích lớn có thể tràn. Java có `Math.addExact`, `Math.multiplyExact` để phát hiện tràn.
- Nếu cần các đại lượng trung gian thập phân lớn hoặc tỷ lệ chính xác, dùng `BigDecimal` và chính sách scale/rounding.

**Không trộn các đơn vị**: 100 cent và 100 USD không thể cộng trực tiếp chỉ vì đều là số nguyên. Cần giữ `currency` và `unit` trong model, group key hoặc schema.

### 3.3. `scale` khác `precision`

```java
BigDecimal n = new BigDecimal("123.4500");
System.out.println(n.scale());     // 4: bốn chữ số sau dấu chấm
System.out.println(n.precision()); // 7: bảy chữ số có nghĩa
```

`setScale(2, mode)` quy định **số chữ số thập phân**. `MathContext(4, mode)` quy định **tối đa bốn chữ số có nghĩa** cho phép toán dùng context, không phải “giữ bốn chữ số sau dấu chấm”. Hai cách này giải quyết những yêu cầu khác nhau.

```java
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("123.456");
System.out.println(x.setScale(2, RoundingMode.HALF_UP)); // 123.46
System.out.println(x.round(
    new MathContext(4, RoundingMode.HALF_UP)));            // 123.5
```

`BigDecimal.equals` xét cả scale: `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` là `false`, trong khi `compareTo(...) == 0` là `true`. Khi so giá trị tiền ở hai scale tương đương, hãy cân nhắc `compareTo`; khi so **biểu diễn dữ liệu** hoặc kiểm tra schema scale cố định, `equals` có thể là điều cần thiết.

## 4. Làm tròn lúc nào trong pipeline?

Xét một pipeline có nguồn thanh toán, bảng tỷ lệ phí, phép join và báo cáo ngày:

```mermaid
flowchart LR
    A["Raw amount, rate, eventTime"] --> B["Parse + validate, không đoán số"]
    B --> C["Chuẩn hóa đơn vị, timestamp"]
    C --> D["Join tỷ lệ và định nghĩa nghiệp vụ"]
    D --> E["Tính giá trị chính xác"]
    E --> F{"Hợp đồng chốt ở mức nào?"}
    F -->|"Theo dòng"| G["Round line; lưu khoản đã chốt"]
    F -->|"Theo nhóm"| H["Giữ precision; group/sum; round group"]
    G --> I["Đối soát + ghi kết quả"]
    H --> I
    I --> J["Định dạng hiển thị riêng"]
```

| Điểm xử lý | Có nên làm tròn? | Ví dụ/quyết định |
| --- | --- | --- |
| **Đọc dữ liệu nguồn** | Không tự ý | `"2.525"` không được âm thầm đổi `"3"` trước khi validation |
| **Parse và chuẩn hóa kiểu** | Chỉ theo schema/hợp đồng nguồn | Đơn vị VND nguyên: `"12.5"` có thể bị từ chối thay vì ép số |
| **Đổi đơn vị** | Thường giữ chính xác trung gian | `kg → g`, `USD → VND`: cần giữ tỷ giá và phiên bản |
| **Nhân tỷ lệ** | Giữ độ chính xác theo công thức | `101 × 0.025 = 2.525 VND` |
| **Ghi khoản thu trên từng giao dịch/hóa đơn** | Có, nếu nghiệp vụ chốt theo dòng | Mỗi khoản phí là số VND nguyên, `2.525 → 3` |
| **Gom nhóm và tổng hợp** | Tùy đại lượng đã chốt ở trước đó | Cộng các khoản đã chốt hoặc cộng raw phí rồi chốt nhóm |
| **Tính trung bình** | Thường sau khi tổng `sum/count` | Không lấy trung bình các trung bình đã làm tròn |
| **Ghi báo cáo/dữ liệu xuất** | Theo chuẩn đầu ra đã thỏa thuận | Lưu cả giá trị exact và rounded nếu có yêu cầu đối soát |
| **Hiển thị** | Theo định dạng UI; không ghi ngược làm nguồn tính | `1,234.567` có thể hiển thị `1,234.57` nhưng vẫn tính từ bản exact |

**Hai hợp đồng khác nhau:**

**Hợp đồng A — thu phí theo giao dịch.** Từng khoản phí phải là VND nguyên tại lúc ghi sổ. Khi đã chốt:

```text
feePosted_i = round(amount_i * rate_i)
dailyPostedFee = sum(feePosted_i)
```

Đây là cách đúng nếu từng **phí đã thu** là nguồn số liệu có giá trị ràng buộc. Không được thay tổng đã ghi sổ bằng `round(sum(amount_i * rate_i))` nếu khác.

**Hợp đồng B — phí tính một lần trên tổng nhóm.** Không thu từng phí riêng lẻ; hệ thống xác định phí theo tổng cơ sở:

```text
groupExactFee = sum(amount_i * rate_i)
groupFee = round(groupExactFee)
```

Đây là cách đúng nếu phí được chốt ở **cấp nhóm/kỳ**, không phải từng giao dịch.

Cùng dữ liệu, cùng `HALF_UP`, hai chỉ số **không bắt buộc bằng nhau**. Chênh lệch không luôn là “lỗi thuật toán”; nó có thể phản ánh hai hợp đồng khác nhau. Sai lầm là **không nói rõ hợp đồng nào đang được sử dụng**, hoặc đổi thời điểm làm tròn mà không đổi phiên bản chỉ số.

## 5. Ví dụ chênh lệch do làm tròn sớm

Giả sử ba sự kiện hợp lệ, độc lập đều có số tiền `101 VND`, phí `2.5%`.

| Sự kiện | Tiền gốc | Phí chưa round | Phí round tại dòng `HALF_UP` |
| --- | ---: | ---: | ---: |
| E1 | 101 | 2.525 | 3 |
| E2 | 101 | 2.525 | 3 |
| E3 | 101 | 2.525 | 3 |
| **Tổng** | **303** | **7.575** | **9** |

Nếu làm tròn **sau tổng nhóm**:

```text
round(2.525 + 2.525 + 2.525) = round(7.575) = 8 VND
```

Nếu làm tròn **từng dòng trước tổng**:

```text
round(2.525) + round(2.525) + round(2.525)
= 3 + 3 + 3 = 9 VND
```

Sự khác biệt có thể biểu diễn bằng:

\[
\sum_{i=1}^n Q(x_i) \ne Q\left(\sum_{i=1}^n x_i\right)
\]

trong đó `Q` là thao tác làm tròn. Dấu `≠` có nghĩa **có thể không bằng**, không khẳng định luôn khác. Làm tròn **không phải phép biến đổi phân phối qua phép cộng**.

### 5.1. Làm tròn kép (*double rounding*)

Ngay cả khi chỉ làm việc với **một giá trị**, làm tròn qua nhiều scale cũng có thể khác làm tròn trực tiếp:

```text
Giá trị gốc: 2.45

Trực tiếp đến số nguyên HALF_UP:
    2.45 -> 2

Qua một chữ số rồi đến số nguyên HALF_UP:
    2.45 -> 2.5 -> 3
```

Vì vậy, nếu kết quả bắt buộc là VND nguyên, **không tự làm tròn về một chữ số thập phân ở bước trung gian** trừ khi hợp đồng quy định chính xác bước đó. Với `BigDecimal`, các giá trị thực hiện được thao tác số học chính xác trong phạm vi thập phân hữu hạn của chúng, nhưng phép chia có thể buộc phải chọn mức chính xác.

### 5.2. Tổng các nhóm đã round có thể khác round tổng toàn cục

Giả sử hai nhóm có giá trị phí exact lần lượt `0.6` và `0.6` VND, làm tròn từng nhóm bằng `HALF_UP`:

```text
sum(round(groupFee)) = round(0.6) + round(0.6) = 1 + 1 = 2
round(sum(groupFee)) = round(0.6 + 0.6) = round(1.2) = 1
```

Nếu dashboard cần tổng bằng **tổng các khoản đã ghi sổ**, thì phải cộng các khoản đã chốt. Nếu dashboard trình bày phí được chốt toàn hệ thống một lần, thì phải tính phí ở cấp toàn hệ thống. Không thể kỳ vọng cả hai bằng nhau khi không có cơ chế **phân bổ phần chênh**.

## 6. Java 17: so sánh làm tròn theo giao dịch và theo nhóm

Ví dụ hoàn chỉnh minh họa:

1. Kiểm tra và chuẩn hóa `eventId`, `customerId`, `status`, `amountVnd`, `eventTime`.
2. Chống trùng cùng sự kiện trên một nguồn. Cùng `eventId` khác nội dung chuẩn hóa bị cách ly.
3. Join với snapshot `customerId → segment`, tính ngày ở `Asia/Ho_Chi_Minh`.
4. Chỉ nhận trạng thái `PAID`; `CANCELLED` là dữ liệu hợp lệ nhưng không thuộc chỉ số.
5. Tính phí **exact** `amountVnd × 0.025`, tổng phí **đã round từng dòng**, và phí **round sau khi gom nhóm**.
6. Đối soát lượt nhận, số nhóm, tiền gốc, phí exact và phần chênh giữa hai hợp đồng.

Trong ví dụ, **VND đầu vào là số nguyên**, nhưng **phí trung gian có thể có phần lẻ VND**. Đây là điểm phân biệt giữa dữ liệu nguồn hợp lệ và kết quả phép nhân cần làm tròn trước khi ghi vào một đơn vị thanh toán nguyên.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class RoundingPointDemo {
    record RawEvent(String sourceRef, String eventId, String customerId,
                    String status, String amountVnd, String eventTime) {}

    record Event(String eventId, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime,
                 LocalDate businessDay, String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0 ? d : segment.compareTo(other.segment);
        }
    }

    record Audit(String sourceRef, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    // Chính sách minh họa: tỷ lệ 2.5%, tiền thu chốt đến VND nguyên.
    static final BigDecimal FEE_RATE = new BigDecimal("0.025");
    static final RoundingMode MODE = RoundingMode.HALF_UP;
    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) throw new DataProblem(code);
        return text.trim();
    }

    static Event normalize(RawEvent raw, Map<String, String> segments) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String amountText = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_TIMESTAMP")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIMESTAMP");
        }

        String segment = segments.get(customer);
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        return new Event(id, customer, status, amount, when,
                when.atZone(REPORT_ZONE).toLocalDate(), segment);
    }

    static BigDecimal exactFee(Event event) {
        // Nhân BigDecimal không buộc làm tròn trước khi cộng.
        return event.amountVnd().multiply(FEE_RATE);
    }

    static BigDecimal feeRoundedPerLine(Event event) {
        return exactFee(event).setScale(0, MODE);
    }

    static final class FeeStats {
        long count;
        BigDecimal baseAmount = BigDecimal.ZERO;
        BigDecimal exactTotalFee = BigDecimal.ZERO;
        BigDecimal roundedLineTotal = BigDecimal.ZERO;

        void add(Event event) {
            count++;
            baseAmount = baseAmount.add(event.amountVnd());
            exactTotalFee = exactTotalFee.add(exactFee(event));
            roundedLineTotal = roundedLineTotal.add(
                feeRoundedPerLine(event));
        }

        FeeStats merge(FeeStats other) {
            count += other.count;
            baseAmount = baseAmount.add(other.baseAmount);
            exactTotalFee = exactTotalFee.add(other.exactTotalFee);
            roundedLineTotal = roundedLineTotal.add(other.roundedLineTotal);
            return this;
        }

        BigDecimal roundedAfterGroup() {
            return exactTotalFee.setScale(0, MODE);
        }

        BigDecimal difference() {
            return roundedLineTotal.subtract(roundedAfterGroup());
        }
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders#1", "E1", "C1", "PAID", "101",
                    "2026-11-28T17:05:00Z"),
            new RawEvent("orders#2", "E2", "C1", " paid ", "101",
                    "2026-11-29T00:10:00+07:00"),
            new RawEvent("orders#3", "E3", "C1", "PAID", "101",
                    "2026-11-29T00:15:00+07:00"),
            new RawEvent("orders#4", "E4", "C2", "PAID", "199",
                    "2026-11-28T16:30:00Z"),
            new RawEvent("orders#5", "E5", "C1", "CANCELLED", "500",
                    "2026-11-29T00:30:00+07:00"),
            new RawEvent("orders#6", "E2", "C1", "PAID", "101",
                    "2026-11-28T17:10:00Z"), // duplicate
            new RawEvent("orders#7", "E6", "C2", "PAID", "12.5",
                    "2026-11-29T00:40:00+07:00"), // input sai
            new RawEvent("orders#8", "E7", "C9", "PAID", "30",
                    "2026-11-29T00:45:00+07:00"), // thiếu reference
            new RawEvent("orders#9", "E4", "C2", "PAID", "299",
                    "2026-11-28T16:30:00Z") // cùng ID, khác tiền
        );

        Map<String, Event> uniqueById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Audit(raw.sourceRef(),
                        "REJECTED", ex.getMessage()));
                continue;
            }

            Event old = uniqueById.putIfAbsent(event.eventId(), event);
            if (old == null) {
                audit.add(new Audit(raw.sourceRef(),
                        "ACCEPTED", "VALID_UNIQUE"));
            } else if (old.equals(event)) {
                audit.add(new Audit(raw.sourceRef(),
                        "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(raw.sourceRef(),
                        "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        long excluded = uniqueById.size() - included.size();

        Map<GroupKey, FeeStats> feesByGroup = included.stream()
            .collect(Collectors.groupingBy(
                e -> new GroupKey(e.businessDay(), e.segment()),
                TreeMap::new,
                Collector.of(FeeStats::new, FeeStats::add, FeeStats::merge)
            ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();

        BigDecimal sourceBase = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sourceExactFee = included.stream()
            .map(RoundingPointDemo::exactFee)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sourceRoundedLines = included.stream()
            .map(RoundingPointDemo::feeRoundedPerLine)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long groupedCount = feesByGroup.values().stream()
            .mapToLong(s -> s.count).sum();
        BigDecimal groupedBase = feesByGroup.values().stream()
            .map(s -> s.baseAmount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal groupedExactFee = feesByGroup.values().stream()
            .map(s -> s.exactTotalFee)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal groupedRoundedLines = feesByGroup.values().stream()
            .map(s -> s.roundedLineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal roundedAfterGroups = feesByGroup.values().stream()
            .map(FeeStats::roundedAfterGroup)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (received.size() != audit.size()
                || received.size() != accepted + duplicate + rejected
                || accepted != uniqueById.size()
                || accepted != included.size() + excluded
                || groupedCount != included.size()
                || groupedBase.compareTo(sourceBase) != 0
                || groupedExactFee.compareTo(sourceExactFee) != 0
                || groupedRoundedLines.compareTo(sourceRoundedLines) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        feesByGroup.forEach((key, stat) -> System.out.printf(
            "%s | %s | count=%d base=%s feeExact=%s "
            + "feeAtLine=%s feeAtGroup=%s delta=%s%n",
            key.day(), key.segment(), stat.count,
            stat.baseAmount.toPlainString(),
            stat.exactTotalFee.toPlainString(),
            stat.roundedLineTotal.toPlainString(),
            stat.roundedAfterGroup().toPlainString(),
            stat.difference().toPlainString()
        ));
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d base=%s "
            + "feeExact=%s lineTotal=%s groupRoundedTotal=%s%n",
            received.size(), accepted, duplicate, rejected,
            included.size(), excluded,
            groupedBase.toPlainString(),
            groupedExactFee.toPlainString(),
            groupedRoundedLines.toPlainString(),
            roundedAfterGroups.toPlainString()
        );
    }
}
```

**Kết quả dự kiến:**

```text
2026-11-28 | NEW | count=1 base=199 feeExact=4.975 feeAtLine=5 feeAtGroup=5 delta=0
2026-11-29 | VIP | count=3 base=303 feeExact=7.575 feeAtLine=9 feeAtGroup=8 delta=1
received=9 accepted=5 duplicate=1 rejected=3 included=4 excluded=1 base=502 feeExact=12.550 lineTotal=14 groupRoundedTotal=13
```

**Giải thích:**

- `E1`, `E2`, `E3` thuộc nhóm `2026-11-29/VIP`: cùng phí exact `2.525`. Cộng phí đã round từng dòng cho **9 VND**; cộng exact rồi round nhóm cho **8 VND**.
- `E4` thuộc `2026-11-28/NEW`: tiền gốc 199 VND, phí exact `4.975`, round cả dòng và nhóm đều thành 5 VND.
- `E5` hợp lệ nhưng `CANCELLED` nên không nằm trong chỉ số phí. `E2` gửi lại ở UTC tương đương thời điểm cũ nên là một lần `DUPLICATE`, không tăng tiền.
- `E6` bị từ chối vì amount đầu vào có phần lẻ trái schema VND nguyên; `E7` không có khách trong snapshot; lần nhận thứ hai của `E4` xung đột ID và số tiền nên bị từ chối.
- Có **9 lượt nhận = 5 sự kiện duy nhất + 1 lần nhận trùng + 3 lần từ chối**. Trong 5 sự kiện hợp lệ, **4 PAID + 1 CANCELLED**. Tổng tiền gốc của PAID là **502 VND**, phí exact **12.550 VND**, phí đã round theo dòng **14 VND**, tổng phí round theo hai nhóm **13 VND**.

**Điểm quan trọng:** Chương trình **không khẳng định 14 sai và 13 đúng**. Nếu hệ thống đã ghi phí 3, 3, 3, 5 VND trên từng giao dịch thì 14 VND là tổng các khoản thu đã chốt. Nếu hợp đồng tính phí một lần trên mỗi `GroupKey`, 13 VND là kết quả theo nhóm. Bên tiêu thụ phải chọn đúng chỉ số, kèm `roundingPolicyVersion` và thời điểm chốt.

### 6.1. Vì sao dùng `Collector` tùy biến?

`FeeStats` giữ **ba loại thông tin**: tiền gốc, phí exact và tổng phí đã round từng dòng. Phương thức `add` cập nhật một sự kiện, còn `merge` kết hợp những kết quả từng phần. Từ `exactTotalFee`, ta có thể round ở cấp nhóm bất kỳ lúc nào.

Nếu chỉ giữ `roundedLineTotal`, **không thể khôi phục chính xác `exactTotalFee`** để tính lại chính sách round nhóm. Nếu chỉ giữ `exactTotalFee`, **không thể tính đúng tổng các khoản đã chốt theo dòng** mà không có từng khoản phí đã round hoặc trạng thái tương đương. Vì vậy, state phải được thiết kế theo **hợp đồng số liệu cần xuất**, không chỉ chọn một kiểu số và một phép cộng.

Trong bài, `Collector` dùng object mutable theo từng nhóm. Nó có thể được hợp nhất khi xử lý từng phần, nhưng không nên đặt side effect ghi sổ tiền thật ngay trong `add` hoặc `merge`: retry, parallelism và lỗi giữa chừng có thể khiến tác dụng phụ lặp lại.

## 7. Làm tròn khi chia, nhân, phân bổ và tính trung bình

### 7.1. Phép chia có thể không kết thúc ở hệ thập phân

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three) sẽ ném ArithmeticException
// vì 1/3 không có biểu diễn thập phân hữu hạn chính xác.
BigDecimal third = one.divide(
    three, 6, RoundingMode.HALF_EVEN
); // 0.333333
```

Độ chính xác 6 chữ số sau dấu chấm ở đây là một **giả định tính toán**, không phải tự động phù hợp với mọi bài toán. Nếu phép chia cung cấp một **tỷ lệ trung gian**, việc round đến 6 chữ số rồi nhân với doanh thu lớn có thể phát sinh sai lệch đáng kể. Phải xác định độ chính xác trung gian bằng cách phân tích hợp đồng và mức sai số chấp nhận.

Nếu chính sách là “làm tròn đầu ra tiền nguyên”, nên tránh round tỷ lệ trung gian tùy tiện trước khi tính, đặc biệt khi có phương án sử dụng phép toán hữu tỉ/đơn vị nhỏ nhất hoặc `BigDecimal` đủ precision.

### 7.2. Trung bình phải tính từ tổng và số lượng

Giả sử nhóm A có `count=2, sum=100 VND` và nhóm B có `count=8, sum=800 VND`. Trung bình toàn bộ là:

```text
correctAvg = (100 + 800) / (2 + 8) = 90 VND
wrongAvg   = (round(100/2) + round(800/8)) / 2 = 75 VND
```

Phải giữ `(sum, count)` khi xử lý song song hoặc phân tán, rồi chia và round `average` **một lần ở ranh giới xuất chỉ số**. Nếu có mẫu số bằng 0, average là không xác định; đừng tự đưa `0` nếu nghiệp vụ chưa quy định.

### 7.3. Phân bổ tiền cần bảo toàn tổng đã chốt

Một tổng **100 VND** cần chia đều cho ba đối tượng. Chia thật cho mỗi bên là `33.333... VND`, không thể ghi một phần ba VND nếu sổ chỉ nhận VND nguyên. Nếu round `HALF_UP` từng phần độc lập, mỗi bên được 33 VND, tổng **99 VND** và **mất 1 VND**.

Một cách phân bổ hợp đồng có thể dùng là **chia phần nguyên trước, phân phần dư theo thứ tự ổn định**:

```text
total = 100 VND, people = 3
base  = 100 / 3 = 33 VND
remainder = 100 % 3 = 1 VND

allocation = [34, 33, 33] VND
sum(allocation) = 100 VND
```

Với tỷ trọng khác nhau, có thể dùng phương pháp *largest remainder*: tính phần đóng góp exact, lấy phần nguyên theo chính sách, sau đó phân bổ các đơn vị dư theo **phần lẻ lớn nhất** với tie-break có thể tái lập. Phải xác định xử lý giá trị âm, tỷ trọng, chính sách đồng hạng và đơn vị tiền.

**Không tự dùng thuật toán phân bổ này để sửa hóa đơn hoặc khoản phí đã chốt độc lập** nếu quy định nghiệp vụ yêu cầu cách khác. Phân bổ là một phần riêng của hợp đồng, không phải mẹo để mọi phép làm tròn đều “khớp”.

## 8. Dữ liệu thời gian cũng có “độ chính xác và thời điểm áp dụng”

Múi giờ và làm tròn thời gian liên quan nhưng **không phải một phép toán**. `2026-11-28T17:05:00Z` và `2026-11-29T00:05:00+07:00` là **cùng `Instant`**; đổi offset về UTC không làm tròn hoặc làm thay đổi thời điểm.

Tuy nhiên, khi chuẩn hóa độ chính xác timestamp, cần phân biệt:

| Thao tác | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Parse timestamp có offset | Xác định `Instant` | Thiếu offset/zone có thể khiến dữ liệu mơ hồ |
| `truncatedTo(SECONDS)` | Bỏ phần nhỏ hơn giây | Gộp các thời điểm khác nhau vào cùng một giây |
| Làm tròn đến giây gần nhất | Đẩy về giây trước/sau theo quy tắc | Có thể chuyển qua ranh giới cửa sổ hoặc ngày |
| Tạo `businessDay` theo `ZoneId` | Chọn ngày lịch nghiệp vụ | Nếu lấy ngày từ UTC thay vì zone quy định, nhóm bị sai |
| Tạo `windowStart` bằng phép floor | Xác định cửa sổ theo biên half-open | Dùng nearest-round có thể đưa sự kiện qua cửa sổ kế tiếp |

Ví dụ: cửa sổ 5 phút `[10:00, 10:05)` theo **event time**. Sự kiện lúc `10:04:59.800` thuộc cửa sổ này. Nếu trước đó **làm tròn timestamp lên giây gần nhất**, nó thành `10:05:00` và có thể bị đưa sang `[10:05,10:10)` — làm sai nhóm dù chỉ chênh 200 mili giây.

Thay vì làm tròn timestamp trước, hãy tạo khóa cửa sổ trực tiếp từ `Instant` gốc:

```java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant when) {
    long seconds = when.getEpochSecond();
    long widthSeconds = 5L * 60;
    long windowStart = Math.floorDiv(seconds, widthSeconds)
        * widthSeconds;
    return Instant.ofEpochSecond(windowStart);
}
```

Đoạn này dùng `floorDiv` để xử lý cả timestamp trước epoch 1970; không làm tròn đến cửa sổ gần nhất. Cửa sổ có dạng **`[start, end)`**, bao gồm `start`, loại trừ `end`. Với cửa sổ theo **ngày địa phương**, phải dùng `LocalDate` và `ZoneId` theo nghiệp vụ: ngày ở nơi có DST đôi khi không dài đúng 24 giờ thực.

Nếu đầu vào là epoch milli giây hoặc nano giây, cần ghi đơn vị/độ chính xác rõ ràng; **cắt bớt độ chính xác** trước khi tính window phải có chính sách và kiểm thử các thời điểm sát biên.

## 9. Rounding trong batch, streaming và phân tán

### 9.1. Batch: chốt tập dữ liệu và phiên bản công thức

Batch hữu hạn có thể tính toán trên snapshot đầu vào đã chốt. Mỗi báo cáo cần gắn:

- `inputSnapshot` hoặc phạm vi file/offset;
- `schemaVersion`, đơn vị tiền, `rateVersion`, `roundingPolicyVersion`;
- `roundingMode`, `scale` hoặc bước lượng tử hóa, cấp làm tròn (dòng/nhóm/toàn tập);
- `referenceSnapshot` nếu tỷ lệ phí hoặc phân khúc lấy từ bảng tham chiếu;
- `businessZone` và quy tắc chọn ngày/cửa sổ;
- `outputVersion`, trạng thái công bố và kết quả đối soát.

Nếu thay tỷ lệ từ `0.025` sang `0.030`, hoặc từ `HALF_UP` sang `HALF_EVEN`, **không âm thầm ghi đè kết quả lịch sử**: cần quy tắc tính lại, phiên bản mới, so sánh chênh lệch và sự chấp thuận theo nghiệp vụ.

Một đợt chạy lại phải phân biệt **số liệu đã chốt** với **số liệu phân tích giả định theo chính sách mới**, đặc biệt khi mỗi dòng tiền là giao dịch thực đã ghi sổ.

### 9.2. Phân tán: round sau khi merge nếu hợp đồng round theo nhóm

Giả sử hai worker tính cùng một `GroupKey` và mỗi worker có phí exact `1.6 VND`. Nếu mỗi worker round `HALF_UP` trước khi gửi partial result:

```text
round(1.6) + round(1.6) = 2 + 2 = 4 VND
```

Nhưng nếu hợp đồng round **một lần trên nhóm toàn cục**:

```text
round(1.6 + 1.6) = round(3.2) = 3 VND
```

Vì vậy, khi phân tán:

1. Chuẩn hóa đơn vị và định danh theo cùng một hợp đồng.
2. Worker giữ **`BigDecimal exactSum`** hoặc trạng thái đủ để merge, thay vì chỉ gửi số đã round theo worker.
3. Shuffle/merge theo khóa nhóm để có **tổng toàn cục**.
4. Round **một lần tại điểm đã định** rồi ghi kết quả có phiên bản.

Nếu hợp đồng quy định phí đã chốt **theo từng giao dịch**, worker được cộng các khoản `lineRoundedFee` của từng giao dịch đã được ghi sổ; không được đổi sang round nhóm vì “giảm sai số”.

```mermaid
flowchart LR
    S["Sự kiện hợp lệ, chống trùng"] --> A["Worker A: exact partial sum"]
    S --> B["Worker B: exact partial sum"]
    A --> C["Merge theo GroupKey"]
    B --> C
    C --> D["Round đúng cấp group"]
    D --> E["Ghi output + đối soát"]
```

Với `double`, thứ tự cộng khác nhau giữa các worker có thể thay đổi kết quả ở những chữ số cuối; ở gần ranh giới làm tròn, sai số nhỏ vẫn có thể đổi kết quả sau round. Dùng `BigDecimal`/số nguyên theo đơn vị phù hợp và tránh làm tròn ở partial aggregation để tăng tính tái lập. Phải thống nhất scale, precision, mode và phiên bản tỷ lệ trên tất cả worker.

### 9.3. Streaming: state và cập nhật kết quả đã round

Với stream liên tục, tổng theo nhóm/cửa sổ được cập nhật dần. Nếu phí được round ở cấp **window 5 phút**, hãy giữ state **phí exact theo khóa window**, cộng khi có sự kiện đủ điều kiện và chỉ round khi phát snapshot kết quả. Sau sự kiện đến muộn, giá trị exact có thể thay đổi; cần **tính lại rounded result** rồi upsert theo `windowKey`.

Ví dụ:

```text
Window [10:00, 10:05), exactFee trước = 7.575, rounded = 8
Sự kiện đến muộn:                    exactFee thêm = 2.525
Window exactFee sau = 10.100, rounded = 10
```

Đây là **thay thế kết quả 8 bằng 10**, không phải “cộng khoản tăng sau round” một cách tùy tiện. Nếu người dùng cộng cả snapshot cũ 8 và snapshot mới 10, số liệu bị nhân đôi. Sink cần khóa và phiên bản cập nhật; consumer cần hiểu kết quả là **giá trị hiện hành** hay **sự kiện thay đổi (delta)**.

Nếu nguồn gửi correction/revision hoặc lệnh hủy, phải **rút đúng đóng góp cũ** và thêm giá trị mới. Với hợp đồng round theo dòng đã chốt, sửa một giao dịch có thể cần bút toán điều chỉnh thay vì ghi đè lịch sử; không thể áp dụng cùng cách của phép tổng analytics nếu chính sách sổ cái không cho phép.

**Watermark** là tín hiệu tiến độ theo event time, không chứng minh chắc chắn không còn dữ liệu cũ. Allowed lateness, retention state, thời điểm công bố `PRELIMINARY/FINAL` và chính sách tính lại phải rõ. Nếu event đến sau khi dọn state, cần batch backfill hoặc đường cách ly có kiểm soát.

### 9.4. Checkpoint, backpressure và lỗi hạ tầng

Nếu worker cập nhật tổng phí rồi crash trước khi commit offset, cùng `eventId` có thể được phát lại; phải phối hợp định danh ổn định, state/checkpoint và sink idempotent/transactional để không cộng hai lần. Lỗi parse số và tỷ lệ không hợp lệ cần được cách ly với reason code; lỗi kết nối dữ liệu tham chiếu hoặc sink là lỗi hạ tầng, cần retry/dừng chứ không gán thành lỗi một giao dịch.

Tốc độ dữ liệu đến nhanh hơn khả năng xử lý làm tăng backlog. Dùng **backpressure**, buffer có giới hạn, spill/state store và mở rộng worker; **không cắt giảm độ chính xác hay bỏ sự kiện tài chính để tăng throughput** nếu không có sự đồng ý rõ ràng của hợp đồng.

## 10. Đối soát, dấu vết và các bất biến số học

Một pipeline có thể sử dụng `BigDecimal` đúng kiểu nhưng vẫn sai số liệu nếu mất bản ghi, join nhân đôi hoặc làm tròn sai bước. Cần kiểm tra:

| Bất biến | Cách kiểm chứng |
| --- | --- |
| **Số lượt nhận** | `received = acceptedUnique + duplicateDeliveries + rejected` nếu các nhánh loại trừ nhau |
| **Điều kiện nghiệp vụ** | `acceptedUnique = includedByRule + excludedByRule` |
| **Không nhân bản bởi join** | Mỗi event thuộc chỉ số khớp đúng bội số theo hợp đồng |
| **Bảo toàn tiền gốc** | `sum(group.base) = sum(included.amount)` |
| **Phí exact** | `sum(group.exactFee) = sum(included.amount × rate)` khi rate/version nhất quán |
| **Phí chốt theo dòng** | `sum(group.lineRoundedFee) = sum(round(each line fee))` |
| **Phí chốt theo nhóm** | `groupRoundedFee[g] = round(groupExactFee[g])` |
| **Phần chênh có thể giải thích** | `roundingDelta[g] = lineRoundedFee[g] - groupRoundedFee[g]` |
| **Không làm tròn hai lần ngoài hợp đồng** | Kiểm tra thứ tự scale/precision và version phép tính |
| **Kết quả sau retry** | Cùng event ID không làm thay đổi số lần đóng góp sau replay |

**Không đặt một bất biến sai như** `sum(round(group exact)) = round(sum(all group exact))` nếu hợp đồng không có bước phân bổ/chỉnh tổng. Hai biểu thức có thể khác nhau một cách hợp lệ.

Đối với tiền, `BigDecimal.compareTo(...) == 0` giúp so giá trị tại những scale có thể khác nhau; kiểm tra **scale chính thức** là điều riêng (ví dụ khoản đã chốt VND nguyên phải có scale 0 theo hợp đồng). Với tỷ giá/phí, lưu `sourceRef`, `formulaVersion`, `rateVersion`, `roundingMode`, cấp làm tròn, các giá trị exact/posted được phép lưu và `outputVersion` để truy ra khoản chênh.

### Metric hữu ích khi vận hành

| Metric | Ý nghĩa |
| --- | --- |
| `rounding_delta_by_group` | Chênh lệch giữa hai cách round để theo dõi hoặc phân bổ theo hợp đồng |
| `rounding_boundary_count` | Số phép tính nằm sát ngưỡng làm tròn, có thể nhạy với precision |
| `invalid_amount_count` | Số bản ghi sai đơn vị/scale/số tiền |
| `rate_version_mismatch_count` | Số sự kiện áp tỷ lệ phí không khớp phiên bản quy tắc |
| `duplicate_count` | Số lần nhận lại, ngăn tổng phí tăng do retry |
| `late_event_count` | Số sự kiện đến muộn làm thay đổi nhóm/window đã phát |
| `checkpoint_lag`, `backlog` | Theo dõi độ trễ và trạng thái chưa hoàn tất, tránh công bố `FINAL` quá sớm |

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Parse tiền bằng `double` rồi round theo dấu phẩy động nhị phân | Sai lệch gần ranh giới 0,5 đơn vị | Dùng `BigDecimal` parse từ chuỗi và mode tường minh |
| Dùng `new BigDecimal(0.1)` | Mang sai số nhị phân vào model thập phân | `new BigDecimal("0.1")` hoặc parse từ nguồn |
| Round tỷ lệ trước khi nhân | Mất chính xác tỷ lệ, sai số tăng theo số tiền lớn | Giữ rate với precision đã được phê duyệt |
| Round mỗi partial worker dù hợp đồng round theo nhóm | Tổng phân tán phụ thuộc partition/worker | Merge exact rồi round tại group |
| Round từng dòng khi phí chỉ chốt một lần trên hóa đơn | Tổng phí lệch hợp đồng hóa đơn | Chốt ở cấp hóa đơn hoặc phân bổ theo quy tắc |
| Round tổng nhóm khi phí đã thu trên từng giao dịch | Không khớp sổ đã ghi | Cộng các khoản posted đã chốt theo dòng |
| `MathContext` bị hiểu là số chữ số sau dấu chấm | Scale đầu ra không như dự kiến | Phân biệt significant digits và decimal places |
| Lấy trung bình các trung bình đã round | Trung bình chung bị sai trọng số | Merge `sum/count`, chia/round cuối |
| Đổi `HALF_UP` sang `HALF_EVEN` mà không version | Báo cáo lịch sử thay đổi không có dấu vết | Version hóa chính sách và tính lại có kiểm soát |
| Round timestamp trước khi tạo window | Sự kiện sát biên rơi vào sai cửa sổ | Tạo khóa window từ event time gốc, dùng floor/ranh giới đúng |
| Cộng bản cập nhật streaming như một giao dịch mới | Đếm trùng tổng đã phát | Upsert theo khóa kết quả hoặc phát delta rõ nghĩa |
| Chuyển số tiền thiếu thành 0 | Che mất lỗi dữ liệu | Quarantine có reason, không tự bịa giá trị |

## 12. Bài tập vận dụng

**Bài 1 — Mode và dấu âm.** Làm tròn `2.5`, `3.5`, `-2.5`, `-2.9` đến số nguyên theo `HALF_UP`, `HALF_EVEN`, `DOWN` và `FLOOR`. Giải thích sự khác nhau giữa hướng về 0 và hướng âm vô cùng.

**Bài 2 — Chọn cấp làm tròn.** Ba giao dịch 101 VND chịu phí 2,5%, dùng `HALF_UP` đến VND nguyên. Hãy tính phí của từng giao dịch, tổng phí đã chốt theo dòng và phí nếu chỉ chốt một lần trên tổng ba giao dịch. Trường hợp nào đúng cho hóa đơn ghi ba khoản phí riêng?

**Bài 3 — Tránh làm tròn kép.** Với số `2.45`, hãy áp `HALF_UP` trực tiếp về số nguyên và so với `HALF_UP` đến một chữ số sau dấu chấm rồi mới về số nguyên. Làm sao tránh sai lệch này trong pipeline nhiều bước?

**Bài 4 — Bình quân qua hai worker.** Worker A có `count=2, sum=100`, worker B `count=8, sum=800`. Tính trung bình chung chính xác trước khi làm tròn, rồi giải thích vì sao không được lấy trung bình của `avgA` và `avgB`.

**Bài 5 — Phân bổ.** Một tổng phí đã chốt 100 VND được chia đều cho ba nhóm. Hãy đưa ra phân bổ theo VND nguyên sao cho tổng đúng 100, đồng thời nêu quy tắc ổn định khi nhiều nhóm có phần dư bằng nhau.

**Bài 6 — Cửa sổ thời gian.** Sự kiện xảy ra `10:04:59.800` trong cửa sổ 5 phút `[10:00,10:05)`. Nếu làm tròn thời gian đến giây gần nhất trước khi nhóm, sự kiện có thể bị chuyển sang cửa sổ nào? Làm sao xác định khóa window đúng?

**Bài 7 — Streaming và sửa phí.** Một cửa sổ có phí exact `7.575` VND, phí công bố `8` VND theo `HALF_UP`. Sự kiện đến muộn bổ sung exact `2.525`. Tính phí mới, xác định giá trị nên upsert, và giải thích vì sao không cộng snapshot cũ và mới.

**Gợi ý tự đối chiếu:** Bài 1 `HALF_UP(2.5)=3`, `HALF_EVEN(2.5)=2`, `HALF_EVEN(3.5)=4`, `DOWN(-2.9)=-2`, `FLOOR(-2.9)=-3`. Bài 2 tổng theo dòng **9 VND**, chốt nhóm **8 VND**; theo dòng là nguồn đúng nếu từng khoản đã thu/ghi riêng. Bài 3 trực tiếp **2**, qua một chữ số thành **3**. Bài 4 `900/10=90`, không phải 75. Bài 5 có thể là `[34,33,33]` với tie-break ổn định. Bài 6 làm tròn lên sẽ chuyển sang `[10:05,10:10)`, nhưng window đúng là `[10:00,10:05)`. Bài 7 exact mới `10.100`, phí upsert mới **10 VND**, thay cho 8 VND.

### Ghi nhớ

- **Rounding mode, scale, precision, đơn vị và thời điểm chốt** là những thành phần **độc lập** của hợp đồng; chỉ nói “làm tròn hai chữ số” chưa đủ.
- **Làm tròn theo dòng** và **làm tròn sau tổng nhóm** có thể khác nhau. Chọn theo nghĩa nghiệp vụ của khoản đã chốt, không dựa trên cách nào cho số đẹp hơn.
- Giữ giá trị **exact trung gian** khi hợp đồng yêu cầu round ở cấp nhóm; giữ **khoản đã round theo giao dịch** khi đó là số đã ghi sổ. Không đánh mất thông tin cần cho đối soát.
- Java `BigDecimal` và `RoundingMode` giúp tính toán thập phân có kiểm soát; `MathContext.precision` không đồng nghĩa `scale`. `double` cần đánh giá sai số khi dùng cho nghiệp vụ tiền.
- Với **thời gian**, tạo khóa ngày/cửa sổ từ `Instant` và `ZoneId` đúng quy tắc; đừng round timestamp tùy tiện rồi mới nhóm.
- Trong batch, streaming và phân tán, cần phối hợp **phiên bản quy tắc, trạng thái, watermark, checkpoint, idempotency, backpressure và các bất biến đối soát** để những khác biệt do làm tròn được giải thích và không biến thành sai số tích lũy không kiểm soát.
