# Thay đổi kiểu và ý nghĩa của một trường

Một trường dữ liệu có thể giữ nguyên tên nhưng thay đổi **ý nghĩa nghiệp vụ**, hoặc đổi kiểu biểu diễn mà vẫn giữ nguyên ý nghĩa. Hai loại thay đổi này dễ bị nhầm lẫn khi hệ thống lưu nhiều phiên bản dữ liệu, có nhiều dịch vụ cùng đọc/ghi, hoặc phải khôi phục sự kiện lịch sử. Ví dụ, trường `amount` trước đây là chuỗi `"12.50"` mang nghĩa **12,50 USD**, còn phiên bản mới muốn lưu số nguyên `1250` mang nghĩa **1.250 cent**. Nếu chỉ đổi kiểu `String` sang `long` và giữ tên `amount`, hệ thống có thể âm thầm nhân hoặc chia tiền sai 100 lần.

Trong **Data-Oriented Programming (DOP)**, dữ liệu được xem như một hợp đồng rõ ràng giữa các bước xử lý. Việc thay đổi hợp đồng cần tách **dữ liệu lưu trữ / truyền tải**, **ý nghĩa miền nghiệp vụ** và **hàm chuyển đổi**. Ta không phải thay tất cả object bằng SoA, ECS hoặc SIMD để giải quyết sự tiến hóa lược đồ. Tuy nhiên, cùng tư duy về kiểu, đơn vị, trạng thái thiếu, quyền sở hữu và phép biến đổi thuần giúp bảo toàn tính đúng trong cả pipeline dữ liệu.

Bài thuộc chương **Tiến hóa lược đồ** của module `DATA_ORIENTED_PROGRAMMING`: khám phá lập trình lấy dữ liệu làm trung tâm, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi biểu diễn, đồng thời cân nhắc layout, locality, batch và hiệu năng trên bằng chứng thực tế. Chủ đề ở đây là **thay đổi kiểu và ý nghĩa của một trường** (*field type and semantic evolution*) một cách có thể triển khai, kiểm chứng và quay lui.

Sau bài học, bạn có thể:

1. Phân biệt thay đổi kiểu vật lý, miền giá trị, đơn vị, tính bắt buộc và thay đổi **ngữ nghĩa**.
2. Xác định khả năng tương thích giữa producer, consumer, bộ lưu trữ và dữ liệu lịch sử.
3. Thiết kế quá trình **expand → migrate → contract** không phá vỡ các phiên bản đang chạy.
4. Chuyển dữ liệu tiền từ chuỗi thập phân đơn vị lớn sang số nguyên đơn vị nhỏ bằng Java 17 và `BigDecimal`, không làm tròn ngầm.
5. Phân biệt chuyển đổi có thể xác định chính xác với dữ liệu mơ hồ hoặc không thể khôi phục.
6. Lập kế hoạch backfill, dual-read/dual-write, giám sát, kiểm thử và rollback phù hợp.

## 1. Kiểu dữ liệu không phải toàn bộ hợp đồng của một trường

Một trường chỉ thực sự có ý nghĩa khi nhiều thuộc tính được xác định cùng nhau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Tên và định danh** | Trường này nhận diện điều gì? Có dùng lại tên cũ không? | `amountUsd`, `amountMinor` |
| **Kiểu biểu diễn** | String, integer, decimal, enum, timestamp, object...? | `"12.50"`, `1250L` |
| **Đơn vị và thang đo** | USD hay cent? Giây hay mili giây? | `durationSeconds`, `durationMillis` |
| **Miền giá trị** | Số âm có hợp lệ không? Có giới hạn tối đa không? | Số tiền không âm, giới hạn `long` |
| **Trạng thái thiếu** | Trường vắng mặt, `null`, 0 và chuỗi rỗng khác nhau không? | Chưa đo khác phép đo 0 |
| **Mặc định** | Ai đặt và khi nào? | Mặc định `false` có thể biến trạng thái “chưa biết” thành “không” |
| **Ngữ nghĩa nghiệp vụ** | Giá hiện tại, giá tại thời điểm mua hay tổng đã hoàn tiền? | `currentPrice` khác `chargedPrice` |
| **Nguồn và thời điểm** | Giá trị lấy từ đâu, có hiệu lực từ khi nào? | `occurredAt` khác `processedAt` |
| **Quy tắc chuyển đổi** | Có ánh xạ hai chiều, bảo toàn thông tin không? | Decimal USD ↔ cent khi có ≤2 chữ số thập phân |
| **Phiên bản hợp đồng** | Producer/consumer nào hiểu cách diễn giải này? | `schemaVersion = 1` hoặc `2` |

**Thay đổi kiểu** có thể chỉ là đổi biểu diễn: `int` → `long` để tăng phạm vi, vẫn đo cùng một đơn vị. **Thay đổi ý nghĩa** có thể xảy ra mà kiểu không đổi: `active: boolean` trước đây là “được phép đăng nhập”, nay trở thành “đã trả phí”. Đây là hai khái niệm khác nhau dù cùng kiểu `boolean`.

### 1.1. Bốn cấp thay đổi cần phân biệt

1. **Biểu diễn:** JSON string `"1250"` sang JSON number `1250`, hoặc `int` sang `long`.
2. **Đơn vị / quy mô:** giây sang mili giây, USD sang cent; vẫn đo cùng đại lượng nhưng phải đổi scale.
3. **Miền / presence:** trường trước luôn có, nay có thể thiếu; hoặc thêm một enum state chưa từng xuất hiện.
4. **Ngữ nghĩa:** “trạng thái hiện tại” sang “trạng thái lúc phát sinh sự kiện”, “được kích hoạt” sang “đã thanh toán”.

Hai thay đổi có thể xảy ra cùng lúc. Khi đó cần **đánh dấu từng sự khác biệt** để tránh nhìn một chuyển đổi ép kiểu như giải pháp đầy đủ.

### 1.2. Ví dụ đổi kiểu nhưng giữ nguyên ý nghĩa

Giả sử `durationSeconds` trước đây là `int` nhưng thời lượng rất dài có thể vượt giới hạn `int`. Chuyển sang `long durationSeconds` vẫn giữ cùng đơn vị và cùng định nghĩa thời lượng. Nếu consumer cũ chỉ đọc `int`, việc mở rộng miền có thể gây lỗi cho nó khi số vượt phạm vi. Do đó, “kiểu rộng hơn” **không tự bảo đảm tương thích ngược trên dây**.

### 1.3. Ví dụ đổi đơn vị

Nếu `durationSeconds = 5`, muốn chuyển thành `durationMillis = 5000`, phép chuyển cần nhân `1000`. Trong Java có thể dùng `Math.multiplyExact((long) seconds, 1000L)` để phát hiện tràn khi miền đầu vào lớn. Không nên chỉ đổi tên trường và giữ nguyên giá trị `5`: khi đó dữ liệu hợp lệ về kiểu nhưng sai thời lượng 1000 lần.

### 1.4. Ví dụ đổi ý nghĩa dù kiểu giữ nguyên

Trường `isActive` được dùng để nói tài khoản **được phép đăng nhập**. Sau này một đội muốn dùng chính trường đó cho **còn hiệu lực gói trả phí**. Người dùng chưa trả phí vẫn có thể được đăng nhập chế độ miễn phí, nên hai khái niệm không tương đương.

Không thể viết bộ chuyển đổi đúng cho mọi tài khoản chỉ từ giá trị `isActive` cũ. Cần:

- Đặt hai trường có ý nghĩa riêng, ví dụ `canLogin` và `subscriptionPaid`.
- Lấy thông tin thanh toán từ nguồn đáng tin, không suy đoán từ quyền đăng nhập.
- Quy định giá trị **unknown/pending** nếu chưa xác minh được.
- Giữ dữ liệu lịch sử và provenance thay vì ghi đè bằng một giá trị có vẻ hợp lý.

**Quy tắc:** Không tái sử dụng tên trường để mô tả một sự thật khác nếu consumer cũ có thể diễn giải sai mà không báo lỗi.

## 2. Ví dụ xuyên suốt: hóa đơn từ USD dạng chuỗi sang đơn vị cent

Giả định hệ thống hóa đơn phiên bản 1 có hợp đồng được tài liệu hóa rõ:

- `invoiceId` là định danh hóa đơn ổn định.
- `amountUsd` là chuỗi thập phân không âm, đơn vị **USD**, biểu diễn tối đa hai chữ số sau dấu chấm.
- Dấu thập phân là `.`, không chấp nhận dấu phẩy hoặc dấu tách hàng nghìn.
- Không được vắng trường, không chấp nhận `null`, NaN hoặc ký hiệu tiền tệ lẫn trong chuỗi.

Ví dụ wire payload V1:

```json
{
  "schemaVersion": 1,
  "invoiceId": "INV-001",
  "amountUsd": "12.50"
}
```

Phiên bản 2 muốn biểu diễn rõ đơn vị nhỏ nhất và mã tiền:

```json
{
  "schemaVersion": 2,
  "invoiceId": "INV-001",
  "amountMinor": 1250,
  "currencyCode": "USD"
}
```

`amountMinor = 1250` nghĩa là 1.250 **cent**, tương đương **12,50 USD**. Chúng ta **không** gọi trường mới là `amount` để tránh việc cùng tên nhưng hai cách hiểu. Mã tiền được ghi tường minh vì thiết kế mới có thể hỗ trợ nhiều đồng tiền về sau.

**Điều kiện lịch sử quan trọng:** chỉ chuyển V1 thành USD nếu hợp đồng và dữ liệu lịch sử chứng minh tất cả bản ghi V1 thực sự dùng USD. Nếu trước đây `amountUsd` chỉ là cái tên nhưng chứa cả USD và EUR, không thể gán `USD` cho tất cả bằng một default mà vẫn bảo toàn ý nghĩa.

### 2.1. Vì sao chọn `long` cho đơn vị nhỏ?

`long` chứa một số nguyên 64-bit có dấu. Với tiền, biểu diễn theo đơn vị nhỏ có thể loại bỏ một lớp sai số của `double`/`float` trong nhiều phép đếm và cộng, nhưng:

- Vẫn có thể **tràn số nguyên** khi cộng/nhân lượng rất lớn.
- Không phải tiền tệ nào cũng dùng hai chữ số thập phân.
- Tỷ giá, thuế, phân bổ và quy tắc làm tròn phải được định nghĩa riêng.
- `currencyCode` là một phần của hợp đồng: không cộng trực tiếp USD với EUR.

Với phép tính cần độ chính xác và độ rộng khác, `BigDecimal` hoặc một kiểu tiền miền nghiệp vụ vẫn có thể phù hợp. Mục tiêu là **rõ đơn vị và bảo toàn phép biến đổi**, không mặc định mọi ứng dụng tiền đều phải dùng `long`.

### 2.2. Chuyển đổi và điều kiện chính xác

Với V1 dùng USD và tối đa hai chữ số sau dấu chấm:

\[
\text{amountMinor}=\text{amountUsdDecimal}\times 100
\]

Ví dụ: `"12.50" → 1250`; `"0" → 0`; `"0.01" → 1`. Nhưng `"12.345"` là **không hợp lệ theo hợp đồng V1**, không được làm tròn thành `1235` mà không có yêu cầu nghiệp vụ riêng.

Một phép chuyển đổi phải nêu rõ hành vi với giá trị sai:

| Input V1 | Kết quả | Lý do |
| --- | --- | --- |
| `"12.50"` | `1250` | Hợp lệ, chuyển chính xác. |
| `"0"` hoặc `"0.00"` | `0` | Số 0 là giá trị hợp lệ. |
| `"12.3"` | `1230` | Một chữ số sau dấu chấm được chấp nhận. |
| `"12.345"` | Từ chối | Vượt độ chính xác được khai báo. |
| `"-1.00"` | Từ chối | Ngoài miền không âm của ví dụ. |
| `"1,50"` | Từ chối | Sai định dạng; không đoán locale. |
| `null` / vắng trường | Từ chối | Không được biến thiếu thành 0. |
| Giá trị làm tràn `long` sau nhân 100 | Từ chối | Không truncation/wraparound. |

## 3. Tính tương thích cấu trúc khác với tương thích ngữ nghĩa

**Tương thích cấu trúc** (*structural/schema compatibility*) hỏi liệu reader có thể giải mã giá trị và nhận được các trường nó cần. **Tương thích ngữ nghĩa** hỏi liệu kết quả giải mã có còn được hiểu đúng theo hợp đồng nghiệp vụ.

Ví dụ, một reader cũ có thể bỏ qua trường mới `currencyCode` mà vẫn parse JSON; nếu nó tiếp tục hiểu `amountMinor` là USD đơn vị lớn, kết quả sai. Ngược lại, một parser có thể từ chối V2 vì không còn `amountUsd`; lỗi này ít nguy hiểm hơn so với **giải mã thành công nhưng hiểu sai tiền**.

### 3.1. Ma trận producer–consumer

| Producer | Consumer | Kết quả nếu không có adapter |
| --- | --- | --- |
| V1 | V1 | Hiểu `amountUsd` theo hợp đồng cũ. |
| V1 | V2-only | Có thể thiếu `amountMinor`; parser/validation phải phát hiện. |
| V2 | V1-only | Có thể thiếu `amountUsd` hoặc không hiểu `schemaVersion=2`. |
| V2 | V2 | Hiểu `amountMinor` với `currencyCode` đã được validate. |

Một consumer **V2-capable** nên có adapter đọc V1 **và** V2 nếu hệ thống vẫn tồn tại dữ liệu cũ; nhưng đó là quyết định triển khai, không có nghĩa mọi producer V2 phải gửi cả hai dạng trong một thông điệp.

### 3.2. Backward và forward compatibility

Khi nói “backward-compatible”, phải chỉ rõ **hướng đọc**:

- **Reader mới đọc dữ liệu cũ:** thường gọi là backward compatibility trong các hệ thống schema registry.
- **Reader cũ đọc dữ liệu mới:** thường gọi là forward compatibility.
- **Cả hai chiều:** full compatibility nếu định nghĩa của giao thức hỗ trợ.

Ý nghĩa chính xác của các nhãn còn phụ thuộc công nghệ (JSON Schema, Avro, Protobuf, database, REST). Không nên suy rằng đổi `string` sang `long` trong cùng tên trường sẽ tự tương thích chỉ vì bộ đăng ký schema chấp nhận một thay đổi khác.

### 3.3. Bảng định hướng thay đổi

| Thay đổi | Nguy cơ | Cách tiếp cận |
| --- | --- | --- |
| Thêm trường tùy chọn | Reader cũ có thể bỏ qua; reader mới cần default hợp lệ | Kiểm tra semantics của default và reader. |
| Đổi `int` thành `long` | Parser cũ có thể không nhận giá trị lớn; giới hạn giao thức khác nhau | Dùng trường mới hoặc versioned representation khi cần. |
| Đổi `string` thập phân thành số nguyên cent | Đơn vị, parser và overflow đều thay đổi | Tên mới, converter có kiểm tra, rollout theo phiên bản. |
| Đổi `null` thành 0 | Mất thông tin “chưa biết” | Giữ presence bit / optional state. |
| Thêm enum value | Consumer cũ có thể lỗi hoặc hiểu sai | Chính sách unknown, adapter, kiểm thử fallback. |
| Đổi ngữ nghĩa `isActive` | Parser vẫn chạy nhưng kết quả sai nghiệp vụ | Trường mới có tên riêng và nguồn chứng cứ. |
| Đổi timestamp local sang UTC instant | Có thể mơ hồ múi giờ/DST | Chỉ đổi khi biết timezone/offset và quy tắc lịch sử. |

## 4. Vì sao version và tên trường phải minh bạch?

Schema version giúp reader chọn đúng quy tắc giải mã. Nhưng version **không thay thế** tên trường mô tả đơn vị và ngữ nghĩa.

Có ba lớp version thường cần xem xét:

1. **Wire/event version:** định dạng payload của một sự kiện hoặc API.
2. **Storage schema version:** cấu trúc bảng hoặc document đang lưu trên đĩa.
3. **Domain contract version:** ý nghĩa nghiệp vụ, quy tắc rounding, phạm vi giá trị.

Chúng có thể thay đổi theo nhịp khác nhau. Một bảng database có thể tạm chứa cả cột V1 và V2 trong khi API V1 vẫn phục vụ khách cũ và API V2 đã phát hành. Không được xem một con số `schemaVersion` duy nhất là thay thế cho toàn bộ kế hoạch tương thích.

### 4.1. Tránh âm thầm dùng lại tên trường

Một thiết kế nguy hiểm:

```json
{"amount": 1250}
```

Nếu không có version, unit và currency, một consumer không thể biết `1250` là USD, cent, VND hay đơn vị kế toán khác. Với một trường đã có nhiều năm lịch sử, đổi ngầm ý nghĩa còn nguy hiểm hơn.

Thiết kế rõ hơn:

```json
{"schemaVersion": 2, "amountMinor": 1250, "currencyCode": "USD"}
```

Đổi tên trường không phải lúc nào cũng bắt buộc, nhưng đặc biệt hữu ích khi **cùng tên cũ có thể tạo ra cách diễn giải hợp lệ về kiểu nhưng sai nghiệp vụ**.

### 4.2. Không phải mọi đổi tên đều là đổi ý nghĩa

`userId` → `accountId` có thể chỉ là đổi tên nếu hai khóa thật sự cùng nhận diện một thực thể. Nhưng nếu user và account có quan hệ một-nhiều, đó là thay đổi mô hình quan hệ, không thể đổi tên tùy tiện. Cần kiểm tra tính duy nhất, foreign key, lịch sử và cách các consumer dùng khóa.

## 5. Thiết kế phiên bản đọc và biểu diễn miền nghiệp vụ

Một cách giữ xử lý nhất quán là chuyển mọi phiên bản wire/storage về **một biểu diễn miền đã chuẩn hóa** (*canonical domain representation*), sau đó mới thực hiện nghiệp vụ.

```mermaid
flowchart LR
    V1["Wire V1: amountUsd string"] --> A1["Adapter V1: parse + validate + ×100"]
    V2["Wire V2: amountMinor + currency"] --> A2["Adapter V2: validate"]
    A1 --> C["Canonical Invoice: minor + currency"]
    A2 --> C
    C --> P["Domain processing"]
    P --> O["Versioned writer / serializer"]
```

Các adapter có thể là **hàm thuần theo input**, không truy vấn database và không phụ thuộc vào trạng thái mutable toàn cục. Điều đó giúp kiểm thử, replay và batch conversion dễ hơn.

### 5.1. Vì sao không đưa mọi version vào mọi hàm nghiệp vụ?

Một thiết kế khó duy trì:

```java
// Mọi nơi đều phải nhớ hai định dạng:
if (schemaVersion == 1) {
    // parse string USD
} else {
    // read minor + currency
}
```

Nếu các nhánh này xuất hiện trong 30 hàm tính toán, một lỗi parse hoặc rounding có thể xảy ra ở bất kỳ nơi nào. Tốt hơn là giới hạn version-specific logic ở **ingestion/egress boundary**. Lõi nghiệp vụ chỉ nhận một kiểu đã được xác thực với đơn vị tường minh.

### 5.2. Thiếu giá trị và kiểu primitive

Đối với JSON decoder, trường V2 `amountMinor` nếu dùng trực tiếp `long` có thể bị một số thư viện gán mặc định `0` khi trường không xuất hiện (tùy cấu hình). Như vậy bản ghi thiếu tiền có thể bị hiểu là hóa đơn 0 cent.

Ở ranh giới giải mã, nên dùng cách **nhận biết presence** (ví dụ wrapper `Long`, validation schema, hoặc API decoder trả trạng thái hiện diện), rồi chỉ chuyển sang primitive `long` sau khi xác thực không thiếu. Đừng phó mặc cho giá trị mặc định của runtime.

## 6. Java 17: adapter V1/V2 chuyển tiền chính xác

Ví dụ sau có thể được lưu thành `InvoiceEvolutionDemo.java` trong một dự án học tập và chạy với JDK 17. Nó không dùng thư viện JSON: ta mô phỏng DTO sau bước decode bằng các `record` riêng và biểu diễn miền `Invoice`. Ứng dụng thật cần parser xác minh kiểu JSON, trường bắt buộc và schema version **trước** khi tạo DTO.

Hợp đồng:

- V1 chỉ có USD và `amountUsd` luôn là chuỗi thập phân không âm có tối đa hai chữ số sau dấu chấm.
- V2 dùng `amountMinor` theo cent và `currencyCode`; ví dụ **chỉ hỗ trợ USD** để không áp quy tắc hai chữ số cho tiền tệ khác.
- `invoiceId` không rỗng. Giá trị thiếu hoặc sai format bị từ chối, không gán về 0.
- Mọi phép đổi decimal → cent phải chính xác và nằm trong `long`.
- Dữ liệu chuẩn hóa không giữ tham chiếu mutable từ DTO đầu vào.

### 6.1. Mã Java 17 độc lập

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class InvoiceEvolutionDemo {
    sealed interface WireInvoice permits WireV1, WireV2 {
        int schemaVersion();
        String invoiceId();
    }

    record WireV1(
        int schemaVersion,
        String invoiceId,
        String amountUsd
    ) implements WireInvoice {}

    // Dùng Long để phát hiện trường JSON thiếu/null tại boundary.
    record WireV2(
        int schemaVersion,
        String invoiceId,
        Long amountMinor,
        String currencyCode
    ) implements WireInvoice {}

    record Invoice(String invoiceId, long amountMinor,
                   String currencyCode) {
        Invoice {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("ID hóa đơn rỗng");
            }
            if (amountMinor < 0) {
                throw new IllegalArgumentException("Số tiền âm");
            }
            // Ví dụ chỉ có USD; tiền tệ khác cần quy tắc riêng.
            if (!"USD".equals(currencyCode)) {
                throw new IllegalArgumentException("Tiền tệ không hỗ trợ");
            }
        }
    }

    static long parseUsdToMinor(String raw) {
        if (raw == null ||
            !raw.matches("(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException(
                "Sai format USD decimal: " + raw);
        }
        try {
            // Không đi qua double; không làm tròn khi đổi sang cent.
            return new BigDecimal(raw)
                .movePointRight(2)
                .longValueExact();
        } catch (ArithmeticException failure) {
            throw new IllegalArgumentException(
                "Giá trị vượt miền long hoặc có phần lẻ cent",
                failure);
        }
    }

    static Invoice normalize(WireInvoice wire) {
        Objects.requireNonNull(wire, "wire");

        if (wire instanceof WireV1 v1) {
            if (v1.schemaVersion() != 1) {
                throw new IllegalArgumentException("V1 sai schemaVersion");
            }
            return new Invoice(
                v1.invoiceId(),
                parseUsdToMinor(v1.amountUsd()),
                "USD");
        }

        if (wire instanceof WireV2 v2) {
            if (v2.schemaVersion() != 2) {
                throw new IllegalArgumentException("V2 sai schemaVersion");
            }
            if (v2.amountMinor() == null) {
                throw new IllegalArgumentException(
                    "Thiếu amountMinor");
            }
            return new Invoice(
                v2.invoiceId(),
                v2.amountMinor(),
                v2.currencyCode());
        }
        throw new IllegalArgumentException("Wire version không hỗ trợ");
    }

    static WireV2 toV2(Invoice invoice) {
        Objects.requireNonNull(invoice, "invoice");
        return new WireV2(
            2, invoice.invoiceId(),
            invoice.amountMinor(), invoice.currencyCode());
    }

    static void expectInvalid(WireInvoice wire) {
        try {
            normalize(wire);
            throw new AssertionError("Lẽ ra phải từ chối: " + wire);
        } catch (IllegalArgumentException expected) {
            // Đã nhận đúng chính sách báo lỗi thay vì đoán giá trị.
        }
    }

    public static void main(String[] args) {
        Invoice fromOld = normalize(
            new WireV1(1, "INV-001", "12.50"));
        Invoice fromNew = normalize(
            new WireV2(2, "INV-001", 1250L, "USD"));

        if (!fromOld.equals(fromNew) ||
            fromOld.amountMinor() != 1250L) {
            throw new AssertionError("V1/V2 không cùng ngữ nghĩa");
        }
        if (!toV2(fromOld).equals(
            new WireV2(2, "INV-001", 1250L, "USD"))) {
            throw new AssertionError("Serialize V2 sai");
        }

        expectInvalid(new WireV1(1, "X-01", "12.345"));
        expectInvalid(new WireV1(1, "X-02", "-1.00"));
        expectInvalid(new WireV1(1, "X-03", "1,50"));
        expectInvalid(new WireV1(1, "X-04", null));
        expectInvalid(new WireV1(
            1, "X-05", "92233720368547758.08"));
        expectInvalid(new WireV2(2, "X-06", null, "USD"));
        expectInvalid(new WireV2(2, "X-07", 1250L, "EUR"));
        expectInvalid(new WireV2(3, "X-08", 1250L, "USD"));

        System.out.println(fromOld);
        // Invoice[invoiceId=INV-001, amountMinor=1250,
        //         currencyCode=USD]
    }
}
```

### 6.2. Những quyết định quan trọng trong code

**Dùng `BigDecimal(String)`, không dùng `new BigDecimal(double)`.** Nếu chuyển chuỗi qua `double`, một số thập phân có thể không được biểu diễn chính xác ở dạng nhị phân. Trong ví dụ, `movePointRight(2)` nhân chính xác với 100 dưới dạng số thập phân, còn `longValueExact()` từ chối khi tràn.

**Không làm tròn ngầm.** Một bản ghi `"12.345"` bị từ chối theo định dạng V1. Nếu sản phẩm quyết định cho phép làm tròn theo một chính sách mới, phải định nghĩa `RoundingMode`, cách tính và phiên bản hợp đồng; không thay bộ chuyển đổi âm thầm.

**Không mặc định thiếu bằng 0.** `Long amountMinor` tại DTO V2 giữ được khác biệt giữa `null` và `0L`. Sau khi validate, kiểu chuẩn `Invoice` dùng primitive `long`, vì bản ghi hợp lệ chắc chắn có tiền.

**Không tự hỗ trợ tiền tệ chưa định nghĩa.** V2 có `currencyCode`, nhưng demo chỉ nhận USD. Nếu mở rộng sang JPY, KWD hoặc loại tiền khác, số chữ số đơn vị nhỏ và quy tắc chia/phân bổ phải theo hợp đồng từng tiền tệ chứ không lấy `2` cố định.

**Cùng input → cùng output hoặc lỗi xác định.** Hàm `normalize` không có I/O hay mutable state chia sẻ. Điều này giúp chạy lại backfill, replay event, test với dữ liệu biên và so sánh kết quả giữa các phiên bản.

### 6.3. Giới hạn của ví dụ

Các DTO được tạo trong Java, không phải kết quả của parser JSON thật; một decoder có thể ép kiểu hoặc sử dụng default không mong muốn. Trong sản phẩm thực, cần cấu hình strict decode và test cả JSON number, string, `null`, trường thiếu, trường thừa, phiên bản không hỗ trợ và payload cực lớn.

Demo cũng không chứa transaction hoặc database. Nó chỉ chứng minh **chuyển đổi giá trị và validation** có thể tách khỏi I/O. Các vấn đề đồng thời và rollout cần giải quyết ở tầng lưu trữ/điều phối.

## 7. Những thay đổi ngữ nghĩa không thể chuyển bằng cast

Không phải mọi trường đều có một phép biến đổi đơn giản như USD → cent.

### 7.1. Trạng thái hiện tại vs trạng thái lịch sử

V1 `status = "ACTIVE"` thể hiện **trạng thái tài khoản hiện tại**. V2 muốn lưu trạng thái **tại thời điểm khách đặt hàng**. Cùng kiểu `String`, cùng enum value, nhưng khác thời điểm quan sát.

Không thể tạo trạng thái lịch sử chỉ từ trạng thái hiện tại khi đã có thay đổi sau sự kiện. Cần audit log, event lịch sử hoặc một nguồn khác ghi được trạng thái tại thời điểm cần thiết. Nếu nguồn không tồn tại, phải đánh dấu `unknown` hay từ chối migration tùy nghiệp vụ, không ghi bừa `ACTIVE`.

### 7.2. Thời điểm local vs UTC instant

V1 `createdAt = "2026-03-29 02:30"` không ghi timezone. V2 muốn `Instant` UTC. Một số múi giờ có khoảng thời gian bị bỏ qua hoặc lặp do DST; chỉ từ chuỗi local không xác định được một instant duy nhất.

Phải tìm nguồn timezone/offset ban đầu, chính sách DST và thời điểm dữ liệu phát sinh. Không thêm ký tự `Z` rồi gọi đó là UTC nếu chưa có bằng chứng.

### 7.3. Đổi thang điểm

V1 `score` là số nguyên 0–100; V2 `riskScore` là số thực 0–1. Nếu chỉ có phép chia `100` nhưng V2 còn **đảo chiều ý nghĩa** (1 là rủi ro cao thay vì 1 là chất lượng cao), đổi scale thôi sẽ cho kết quả sai. Phải mô tả cả hướng, miền, ngưỡng và quy tắc xếp loại.

### 7.4. Một trường mới cần nhiều nguồn dữ liệu

V1 `customerName` không có ID; V2 `customerId` cần định danh ổn định. Không thể tạo ID chuẩn chỉ bằng cách hash tên vì nhiều khách có thể trùng tên, và một khách có thể đổi tên. Cần quy trình đối soát thực thể với nguồn đáng tin; những trường hợp không khớp phải được xử lý riêng.

**Dấu hiệu cần dừng tự động chuyển đổi:** nếu một phép gán cần “đoán”, cần xem lại dữ liệu ngoài hoặc có nhiều kết quả hợp lệ, đó không còn là cast kiểu. Nó là **bài toán khôi phục ngữ nghĩa và nguồn sự thật**.

## 8. Triển khai an toàn bằng expand → migrate → contract

Một hệ thống đang chạy không thể giả định mọi producer/consumer và mọi hàng dữ liệu được nâng cấp cùng một lúc. **Expand–migrate–contract** là chiến lược triển khai theo pha để các phiên bản tạm thời cùng tồn tại.

```mermaid
flowchart TD
    A["Baseline: chỉ có trường V1"] --> B["Expand: thêm trường V2, reader mới hiểu cả hai"]
    B --> C["Write path: ghi dữ liệu mới có kiểm soát"]
    C --> D["Backfill V1 lịch sử theo batch + đối soát"]
    D --> E["Cutover: consumer dùng V2, giám sát"]
    E --> F{"Đủ điều kiện contract?"}
    F -->|"Chưa"| G["Giữ V1, sửa lỗi / chạy lại backfill"]
    G --> D
    F -->|"Có"| H["Contract: ngừng ghi và bỏ trường V1 sau khi an toàn"]
```

### 8.1. Pha 0 — Lập danh mục phụ thuộc

Trước khi sửa schema, liệt kê:

- Mọi writer: API, batch job, import, scheduled task, admin tool, CDC, event consumer.
- Mọi reader: service khác, báo cáo, data warehouse, mobile app, ETL, model ML.
- Vị trí dữ liệu lịch sử: bảng, log sự kiện, bản sao, backup, dữ liệu cache.
- Phiên bản phần mềm đang chạy và thời điểm nâng cấp được phép.
- Nhu cầu replay và retention: dữ liệu cũ có thể bị đọc lại sau nhiều năm không?

Nếu bỏ sót một writer cũ, nó có thể tiếp tục ghi V1 sau khi backfill hoàn tất. Nếu bỏ sót một consumer cũ, việc xóa trường V1 sẽ gây lỗi khi triển khai.

### 8.2. Pha 1 — Expand

Giữ trường cũ, bổ sung trường mới ở trạng thái chưa bắt buộc:

```text
Lưu trữ trong giai đoạn chuyển tiếp:
invoice_id | amount_usd (V1) | amount_minor (V2) | currency_code
INV-001    | "12.50"         | 1250              | "USD"
INV-002    | "3.00"          | null              | null
```

Các reader mới phải phân biệt hai tình huống: bản ghi V2 đã có đủ trường mới và bản ghi V1 chỉ có trường cũ. Không dùng một giá trị mặc định “0 cent” khi cột mới `NULL`.

Đừng ngay lập tức đặt `NOT NULL` cho cột mới trong khi nhiều hàng cũ chưa có giá trị và writer cũ chưa thể cung cấp.

### 8.3. Pha 2 — Chọn một nguồn sự thật và thứ tự rollout

Cần quyết định trường nào là **nguồn sự thật** theo từng giai đoạn.

- Giai đoạn còn writer V1: nếu cả hai trường tồn tại, phải xác định cách đối soát và từ chối mâu thuẫn.
- Khi chuyển writer: một code path có thể chuẩn hóa về canonical invoice, rồi ghi cả cột V1 và V2 trong **cùng transaction** tạm thời nếu phải phục vụ reader cũ.
- Khi tất cả writer đã chuyển: V2 trở thành nguồn chính; chỉ duy trì V1 cho đến khi không còn consumer phụ thuộc.

Không nên để hai code path độc lập ghi hai trường mà không có quy tắc đồng bộ, vì chúng có thể lệch giá trị sau một lần cập nhật.

### 8.4. Pha 3 — Migrate/backfill dữ liệu cũ

Backfill đọc các hàng chưa có V2, parse V1 bằng converter đã kiểm thử, cập nhật V2 theo batch và ghi lại lỗi riêng. Cần:

- **Idempotency:** chạy lại cùng batch không làm đổi kết quả hay tạo dữ liệu trùng.
- **Checkpoint:** biết hàng nào đã chuyển, bao nhiêu hàng bị lỗi.
- **Concurrency control:** tránh ghi đè cập nhật mới của writer đang chạy.
- **Rate limit/batch size:** tránh lock dài, áp lực transaction log hoặc peak heap quá cao.
- **Đối soát:** so sánh số bản ghi, tổng hợp theo đơn vị tiền và giá trị chuyển đổi.
- **Audit:** giữ metadata, phiên bản converter và nguyên nhân các bản ghi không chuyển được.

Không phải “backfill hoàn tất” chỉ vì một script đã chạy xong; cần chứng minh mọi hàng cần chuyển đã được chuyển **đúng**.

### 8.5. Pha 4 — Cutover reader rồi contract

Sau khi không còn writer V1 và kiểm chứng V2 đầy đủ:

1. Reader chuyển sang dùng V2 hoặc canonical representation.
2. Theo dõi lỗi parse, chênh lệch, latency và dữ liệu V1 mới phát sinh.
3. Bảo đảm consumer cũ đã nâng cấp hoặc chuyển sang endpoint/topic V1 riêng.
4. Giữ cơ chế rollback đủ lâu theo chính sách.
5. Chỉ xóa cột, trường API hoặc event cũ khi toàn bộ phụ thuộc đã rời đi.

Contract là **bước cuối**, không phải bước đầu. Xóa trường cũ là thao tác có thể không đảo ngược nếu chưa có backup và dữ liệu chuyển đổi bị mất thông tin.

## 9. Minh họa migration trong database quan hệ

Giả sử bảng `invoices` ban đầu có `invoice_id`, `amount_usd` dạng chuỗi và `row_version` để kiểm soát ghi đồng thời. Các câu SQL sau minh họa ý tưởng với **PostgreSQL**; cần điều chỉnh cho DBMS, dữ liệu và công cụ migration thực tế.

### 9.1. Expand schema

```sql
ALTER TABLE invoices
  ADD COLUMN amount_minor BIGINT,
  ADD COLUMN currency_code VARCHAR(3);

-- Chưa SET NOT NULL vì các hàng V1 chưa được backfill.
ALTER TABLE invoices
  ADD CONSTRAINT chk_amount_minor_nonnegative
  CHECK (amount_minor >= 0) NOT VALID;
```

Giá trị `NULL` không vi phạm `CHECK (amount_minor >= 0)` của PostgreSQL vì biểu thức trả unknown; đây là lý do vẫn phải có bước kiểm tra đầy đủ dữ liệu trước khi đặt `NOT NULL`. Lệnh `NOT VALID` là cú pháp phụ thuộc PostgreSQL, không portable cho mọi DBMS.

### 9.2. Backfill bằng conversion có kiểm tra

Một worker đọc `invoice_id, amount_usd, row_version`, chuyển `amount_usd` bằng hàm `parseUsdToMinor` của Java, sau đó ghi theo điều kiện:

```sql
-- Cú pháp :parameter biểu thị binding của client, không phải SQL literal.
UPDATE invoices
SET amount_minor = :calculated_minor,
    currency_code = 'USD',
    row_version = row_version + 1
WHERE invoice_id = :invoice_id
  AND row_version = :expected_row_version
  AND amount_minor IS NULL
  AND currency_code IS NULL;
```

Worker phải kiểm tra **số hàng được cập nhật**:

- `1`: hàng đã được backfill trong điều kiện mong đợi.
- `0`: hàng có thể đã thay đổi, đã được xử lý hoặc thiếu; đọc lại để phân biệt trước khi retry.

`row_version` chỉ có ích nếu **tất cả writer liên quan** đều tuân thủ quy tắc cập nhật phiên bản; nếu writer cũ sửa `amount_usd` mà không tăng version, điều kiện trên không bảo vệ khỏi lost update. Trong hệ thống như vậy cần thay đổi write path, transaction/locking hoặc kỹ thuật kiểm soát nhất quán khác trước khi chạy backfill.

Không dùng SQL cast qua kiểu floating point rồi nhân `100` để xử lý mọi chuỗi một cách tùy tiện. Chuyển đổi kiểu, scale, locale, overflow và giá trị không hợp lệ phải theo **một quy tắc đã thử nghiệm**; có thể thực hiện tại application job hoặc trong DB với hàm decimal exact tương ứng nếu được kiểm chứng.

### 9.3. Writer chuyển tiếp có cả hai trường

Nếu writer mới cần phục vụ consumer V1, nó có thể ghi hai biểu diễn trong **một transaction**:

```sql
UPDATE invoices
SET amount_usd = :canonical_formatted_usd,
    amount_minor = :amount_minor,
    currency_code = 'USD',
    row_version = row_version + 1
WHERE invoice_id = :invoice_id
  AND row_version = :expected_row_version;
```

`canonical_formatted_usd` phải được tạo từ số minor bằng phép chia thập phân chính xác với định dạng V1 đã tài liệu hóa; đừng gọi `Double.toString(minor / 100.0)` rồi mong chuỗi luôn đúng format nghiệp vụ. Trong ví dụ chỉ có USD; nếu hệ thống mở thêm EUR/JPY, không thể tiếp tục ghi một trường tên `amount_usd` như thể mọi hóa đơn đều bằng USD.

Dual-write làm tăng yêu cầu về đồng bộ: nếu ghi cột cũ thành công và cột mới thất bại ở các transaction khác nhau, dữ liệu có thể lệch. Cần transaction trên cùng database, hoặc một chiến lược eventual consistency có đối soát rõ ràng nếu hai nguồn khác nhau.

### 9.4. Đối soát trước khi cắt bỏ cột cũ

```sql
SELECT COUNT(*) AS missing_v2
FROM invoices
WHERE amount_minor IS NULL OR currency_code IS NULL;

SELECT COUNT(*) AS invalid_v2
FROM invoices
WHERE amount_minor < 0 OR currency_code <> 'USD';
```

Hai truy vấn chỉ phát hiện một số lớp lỗi; chúng **không chứng minh** `amount_minor` bằng `amount_usd × 100`. Cần đối soát giá trị qua converter chính xác, so sánh trên từng ID hoặc mẫu kiểm thử đầy đủ, kiểm tra tổng tiền/đơn vị tiền, và xử lý dữ liệu lỗi theo chính sách. Nếu hệ thống thật hỗ trợ nhiều tiền tệ, truy vấn hạn chế `USD` phải được thay bằng validation đúng tập currency và scale.

Khi mọi hàng đã hợp lệ và writer cũ đã ngừng, có thể cân nhắc `VALIDATE CONSTRAINT`, bổ sung `NOT NULL`, cập nhật index, rồi cuối cùng xóa `amount_usd` trong một đợt triển khai độc lập. Mỗi bước có thể gây lock/scan bảng hoặc ảnh hưởng kế hoạch truy vấn; cần thử nghiệm trong môi trường gần sản xuất.

## 10. Schema evolution cho API và luồng sự kiện

Đổi cột trong database chưa giải quyết xong hợp đồng API/event.

### 10.1. API versioning

Nếu client V1 yêu cầu `amountUsd` dạng chuỗi, API mới không nên tự thay bằng `amountMinor` dưới cùng một endpoint mà không kiểm tra tương thích.

Một số phương án:

- Endpoint/representation V1 vẫn trả `amountUsd` cho client cũ.
- Endpoint/representation V2 trả `amountMinor` và `currencyCode`.
- Tầng domain bên trong chỉ dùng `Invoice` canonical; các serializer V1/V2 là adapter khác nhau.

V1 serializer chỉ hợp lệ khi có phép đổi ngược không mất nghĩa. Nếu dữ liệu mới có loại tiền khác USD hoặc scale khác, không thể tùy tiện xuất V1; phải từ chối phiên bản không hỗ trợ hoặc quy định hành vi riêng.

### 10.2. Event versioning và replay

Event cũ có thể còn trong log lâu hơn một vòng deploy. Một consumer mới có thể gặp cả V1 và V2 khi replay:

```text
2025: InvoiceCreatedV1(invoiceId, amountUsd)
2026: InvoiceCreatedV2(invoiceId, amountMinor, currencyCode)

Replay adapter:
  V1 -> validate + normalize
  V2 -> validate + normalize
  unknown version -> reject/quarantine/route, không đoán
```

Nếu ghi một topic chung, cần envelope có version và schema rõ, hoặc sử dụng một schema registry với quy tắc tương thích phù hợp. Nếu phát hai bản sự kiện V1/V2 cho hai nhóm consumer, chú ý **idempotency và duplicate processing**: consumer không được tính hai lần cùng một hóa đơn chỉ vì nhận hai biểu diễn.

### 10.3. Outbox và tính nhất quán giữa DB với event

Ghi DB và publish message trực tiếp là hai hành động khác hệ thống. Nếu transaction DB thành công nhưng publish thất bại, dữ liệu lưu có thể khác event đã phát. **Transactional outbox** lưu sự kiện/outbox record cùng transaction DB, rồi worker publish sau; consumer vẫn phải idempotent vì delivery có thể lặp.

Outbox không làm một schema migration tự động tương thích. Sự kiện trong outbox vẫn cần version, converter và chính sách ngữ nghĩa rõ ràng.

### 10.4. Schema registry kiểm tra được đến đâu?

Schema registry có thể kiểm tra một số quy tắc tương thích **cấu trúc** của wire format. Nó thường không thể tự suy ra `amountMinor` là cent, `amountUsd` là dollar, hoặc `status` đã đổi từ “can login” sang “paid”.

Hãy lưu quy tắc semantic trong tài liệu hợp đồng, test fixture, code converter và kiểm thử consumer-driven contract. Không đánh đồng “schema registry cho phép publish” với “consumer sẽ hiểu đúng”.

## 11. Null, default, enum và những thay đổi dễ gây mất dữ liệu

### 11.1. Missing khác null khác zero

Một field có thể ở ba trạng thái khác nhau:

1. **Absent:** trường không xuất hiện trong payload, có thể vì producer cũ chưa hỗ trợ.
2. **Explicit null:** producer biết trường nhưng tuyên bố chưa có giá trị.
3. **Concrete value:** ví dụ `0`, là một giá trị thật.

Nếu domain phân biệt ba trạng thái, phải giữ đủ thông tin qua decoder và migration. Một `long` primitive không giữ được `null`; một default `0` có thể phá tính đúng khi đọc dữ liệu lịch sử.

Trong dữ liệu theo cột, có thể dùng `boolean[] present` hoặc bitmap song song với `long[] amountMinor`. Khi compact, filter hoặc reorder, validity mask phải đi cùng hàng. Đây là liên hệ giữa schema evolution và tính đúng của SoA.

### 11.2. Đổi enum và trạng thái không nhận diện được

Giả sử V1 chỉ có `NEW`, `PAID`, `CANCELLED`. V2 thêm `REFUNDED`. Reader cũ có thể:

- Lỗi khi parse enum chưa biết.
- Rơi vào default `NEW` nếu code sai.
- Bỏ qua bản ghi.
- Ghi lại trạng thái “UNKNOWN” theo một chính sách đã định.

Nếu `REFUNDED` có ý nghĩa tiền bạc, ánh xạ nó sang `CANCELLED` hoặc `NEW` không phải lựa chọn tương đương. Cần quyết định và kiểm thử fallback ở cấp nghiệp vụ, không chỉ làm parser hết lỗi.

### 11.3. Dữ liệu lịch sử bẩn không được biến thành hợp lệ âm thầm

Nếu thực tế có `amountUsd = ""`, `" 12.50 "`, `"12,50"` hoặc `"12.345"` trái hợp đồng, backfill có thể gặp lỗi. Có ba đường:

- **Reject/quarantine** để xử lý thủ công.
- **Repair có nguồn** nếu xác minh được ý nghĩa từ chứng từ hoặc nguồn khác.
- **Migration policy mới** được phê duyệt, có version và audit, nếu nghiệp vụ cho phép làm sạch theo quy tắc minh bạch.

Không trim, tự đoán locale hay làm tròn ngầm rồi nói dữ liệu đã được bảo toàn; đó có thể là hành động sửa nghiệp vụ, không còn là chuyển kiểu đơn thuần.

## 12. Kiểm thử như thế nào để chứng minh thay đổi đúng?

Một migration cần kiểm thử **giá trị, ngữ nghĩa, độ bền lịch sử và khả năng triển khai**, không chỉ rằng script không báo lỗi.

### 12.1. Unit tests cho converter

| Nhóm | Test | Mong đợi |
| --- | --- | --- |
| Giá trị thường | `"12.50"`, `"12.3"`, `"0"` | `1250`, `1230`, `0` |
| Biên định dạng | `"12.345"`, `"1,50"`, `"1e3"` | Từ chối theo format V1 đã chọn. |
| Miền giá trị | `"-0.01"`, chuỗi rất lớn | Từ chối, không âm thầm wraparound. |
| Presence | `null`, trường thiếu, chuỗi rỗng | Từ chối, không biến thành zero. |
| Phiên bản | V1 gắn version 2, V2 gắn version 3 | Từ chối. |
| Tiền tệ | V2 USD hợp lệ, EUR chưa hỗ trợ | Hợp lệ/từ chối theo ví dụ. |
| Vòng chuyển đổi | V1 → canonical → V2 | Cùng ID, currency và minor unit. |
| Chênh lệch ngữ nghĩa | trạng thái current → historical | Không đoán nếu thiếu nguồn lịch sử. |

### 12.2. Property-based và metamorphic tests

Với mọi `minor` không âm trong miền hợp lệ, tạo chuỗi USD có đúng hai chữ số thập phân bằng phép chia thập phân chính xác, rồi kiểm tra:

\[
\operatorname{parseUsdToMinor}(\operatorname{formatUsd}(minor))=minor.
\]

Điều kiện này chỉ áp dụng cho tiền V1 có currency USD và scale 2. Đừng mở rộng thành “mọi kiểu tiền đều nhân/chia 100”. Thử thêm những số sát giới hạn `long` để phát hiện overflow.

Một test hữu ích khác: hai DTO V1 và V2 cùng nói về một hóa đơn và cùng tiền phải normalize thành hai `Invoice` bằng nhau. Đó là kiểm thử **tương đương ngữ nghĩa**, không chỉ parse thành công.

### 12.3. Integration tests và kiểm thử phiên bản

Nên có ma trận:

- Writer cũ + reader cũ.
- Writer cũ + reader mới.
- Writer mới + reader mới.
- Reader cũ + writer mới trong giai đoạn còn hỗ trợ V1.
- Hàng cũ trước backfill, hàng đang backfill, hàng mới sau cutover.
- Event V1 và V2 khi replay theo thứ tự lẫn lộn.
- Hai writer tranh cập nhật cùng `invoiceId`; version/lock ngăn lost update.
- Retry batch backfill, crash giữa chừng và tiếp tục từ checkpoint.

Kiểm thử ở mức database cần xác minh **số hàng bị cập nhật**, foreign key/ID ổn định, và trạng thái sau crash. Đừng chỉ kiểm tra số hàng `amount_minor IS NOT NULL`.

### 12.4. Golden data và đối soát

Tạo tập dữ liệu đại diện gồm trường hợp bình thường, sai format, giới hạn, dữ liệu lịch sử và các lỗi từng xuất hiện. Lưu đầu vào V1 cùng kết quả V2 **được nghiệp vụ phê duyệt**. Nếu converter thay đổi, so sánh đầu ra để nhận biết sự khác biệt.

Trong rollout, đo các chỉ số:

- Phần trăm bản ghi V1/V2 và số hàng chưa backfill.
- Số lỗi parse theo nguyên nhân (missing, malformed, overflow, unsupported currency).
- Số bản ghi có biểu diễn V1/V2 không nhất quán.
- Tổng tiền theo currency và kỳ báo cáo trước/sau migration.
- Tốc độ backfill, retry count, transaction conflicts và thời gian lock.
- Tỉ lệ consumer cũ còn hoạt động và số sự kiện V1 mới phát sinh.
- p95/p99 và CPU/GC nếu chuyển đổi bổ sung gây tải.

**Tổng bằng nhau chưa đủ:** hai hàng sai ngược chiều có thể khiến tổng vẫn khớp. Cần kiểm tra theo ID, theo nhóm và theo mẫu dữ liệu đủ bao phủ.

## 13. Rollback: có gì có thể đảo ngược?

Rollback code không đồng nghĩa rollback dữ liệu.

### 13.1. Khi chuyển đổi là một-một

Với dữ liệu USD có tối đa 2 chữ số thập phân và `long` đủ miền, có thể chuyển:

`"12.50" ↔ 1250 cent`

theo quy tắc format chuẩn hóa. Tuy nhiên, cách ghi chuỗi ban đầu như `"12.5"` hay `"012.50"` không nhất thiết khôi phục chính xác từng byte. **Đảo ngược giá trị nghiệp vụ** khác với **đảo ngược biểu diễn gốc**.

Nếu phải giữ nguyên payload phục vụ audit hoặc chữ ký số, lưu payload gốc/metadata thay vì giả định round-trip thành chuỗi giống hệt.

### 13.2. Khi chuyển đổi làm mất thông tin

Ví dụ bỏ timezone, làm tròn số, gộp nhiều enum thành một giá trị, hoặc đổi `isActive` sang khái niệm khác. Những thao tác này có thể là **many-to-one** và không thể khôi phục V1 chỉ từ V2.

Trước khi contract:

- Giữ cột/field cũ hoặc bản sao theo retention.
- Xác định cửa sổ rollback và người quyết định.
- Đảm bảo writer mới vẫn có thể phục vụ reader cũ nếu phải quay về.
- Ghi log converter version, nguồn và quy tắc sửa dữ liệu.
- Có kế hoạch restore hoặc tái dựng dữ liệu nếu không thể đổi ngược.

### 13.3. Rollback theo pha

| Pha | Khả năng quay lui | Hạn chế |
| --- | --- | --- |
| Expand | Thường có thể ngừng dùng trường V2 | Không xóa tùy tiện dữ liệu đã ghi vào V2. |
| Dual-read | Có thể quay reader về V1 nếu writer còn xuất V1 đầy đủ | Phải xác minh dữ liệu V2 mới có bản V1 tương đương. |
| Backfill | Thường có thể dừng và tiếp tục | Không gỡ kết quả tốt nếu không cần; xử lý checkpoint. |
| Cutover writer | Cần chiến lược hỗ trợ ghi lại V1 | Khó nếu V2 bắt đầu có currency/semantics mà V1 không diễn đạt được. |
| Contract/xóa cột | Khó đảo ngược hơn nhiều | Phụ thuộc backup, retention và khả năng tái dựng. |

**Nguyên tắc:** thời điểm xóa biểu diễn cũ phải đến sau thời điểm chắc chắn rằng hệ thống không cần hiểu hoặc tái tạo nó nữa.

## 14. Data-Oriented Design, batch, SoA và chi phí của migration

Tiến hóa lược đồ không nhất thiết phải viết lại bố trí bộ nhớ, nhưng tư duy DOP giúp tách những công việc:

1. **Ingest/decode:** biết version, đọc dữ liệu đúng kiểu và giữ presence.
2. **Validate/normalize:** một phép biến đổi có quy tắc rõ, tạo domain value chuẩn.
3. **Process:** tính toán trên dữ liệu chuẩn, không chứa nhánh V1/V2 ở mọi vòng.
4. **Store/publish:** adapter xuất phiên bản đúng hợp đồng của từng consumer.

```mermaid
flowchart LR
    A["V1/V2 storage hoặc events"] --> B["Version-aware decode"]
    B --> C["Exact normalization"]
    C --> D["Canonical immutable data"]
    D --> E["Batch / SoA / ECS / transforms"]
    E --> F["Version-aware output"]
```

### 14.1. Batch chuyển đổi

Một backfill thường xử lý theo batch để giới hạn bộ nhớ và số transaction. Nếu có hàng triệu hóa đơn, có thể:

- Đọc một page dữ liệu với checkpoint ổn định.
- Chuyển `amountUsd` sang `amountMinor` theo hợp đồng, ghi lỗi riêng.
- Ghi những hàng hợp lệ theo batch có kiểm soát version.
- Commit và cập nhật checkpoint sau khi kết quả đã bền vững.

Không nên giữ toàn bộ dữ liệu trong heap rồi mới ghi. Nhưng batch quá nhỏ cũng làm tăng số lần roundtrip tới DB; chọn kích thước theo phép đo, transaction limits và khả năng rollback.

### 14.2. SoA và giá trị thiếu

Nếu pipeline analytics dùng `long[] amountMinor` và `String[] currencyCode`, hai mảng phải cùng thứ tự hóa đơn. Nếu V1 chưa được normalize, có thể cần `boolean[] present` hoặc trạng thái lỗi riêng để không gán 0 cho các hàng thiếu.

Khi sort/compact, mọi cột và validity mask phải cùng permutation. Khi chỉ một số hóa đơn có currency khác, thuật toán tổng hợp cần nhóm theo currency thay vì cộng trộn. SoA cải thiện locality trong vòng nóng, nhưng **không tự bảo đảm schema compatibility hay semantic correctness**.

### 14.3. ECS và SIMD không chữa sai schema

Trong ECS, component có thể được lưu theo cột; đổi `HealthPercent` sang `HealthPoints` có thể yêu cầu scale hoặc nguồn dữ liệu khác. Không thể chỉ thay kiểu component rồi cập nhật hàng triệu entity bằng SIMD nếu ngữ nghĩa mới chưa xác định.

SIMD có thể hữu ích với phép chuyển đơn vị số học trên mảng primitive, nhưng các bước parse chuỗi, validate format và xử lý giá trị lỗi thường ít phù hợp hơn. Trước khi tối ưu, đo chi phí chuyển đổi, cache/bandwidth, GC và thời gian end-to-end; ưu tiên **đúng hợp đồng trước, tối ưu sau**.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Đổi `amount` từ string USD sang integer cent nhưng giữ tên và không version | Reader có thể hiểu sai 100 lần mà không lỗi parse | Tên mang đơn vị và representation version rõ. |
| Dùng `double` để parse tiền | Có thể mất chính xác thập phân | `BigDecimal(String)` hoặc kiểu decimal exact. |
| Làm tròn `12.345` thành `1235` mà không có chính sách | Đã thay đổi nghiệp vụ chứ không chỉ kiểu | Từ chối hoặc định nghĩa và version hóa rounding. |
| Coi thiếu bằng 0 | Tạo dữ liệu tài chính sai | Presence-aware decoding, validation. |
| Tưởng thêm field luôn backward-compatible | Default/required/enum semantics có thể phá reader | Ma trận producer–consumer và contract tests. |
| Đổi `isActive` thành “đã trả phí” | Cùng bool nhưng không cùng sự thật | Tạo trường mới và lấy nguồn thanh toán. |
| Migrate timestamp local bằng cách thêm `Z` | Có thể tạo instant sai timezone/DST | Tìm timezone/offset và chính sách lịch sử. |
| Backfill không kiểm soát writer đồng thời | Có thể ghi đè cập nhật mới | Version/CAS hoặc lock và kiểm tra affected rows. |
| Dual-write ở hai transaction không đối soát | Hai representation lệch nhau | Transaction hoặc cơ chế đồng bộ rõ. |
| Đếm số hàng không null rồi tuyên bố migration đúng | Có thể sai giá trị nhưng đủ cột | Đối soát theo ID/đơn vị/giá trị. |
| Xóa V1 ngay khi writer mới deploy | Reader cũ và replay có thể hỏng | Contract sau khi xác minh mọi phụ thuộc. |
| Replay cả V1 và V2 mà không idempotency | Ghi/tính đôi cùng sự kiện | Deduplicate bằng event ID và version policy. |
| Chạy converter chỉ trong một hot loop | Logic version lặp lại khắp code | Normalize tại boundary rồi xử lý canonical. |
| Coi registry check là đủ | Registry không hiểu ngữ nghĩa business | Contract docs + semantic regression tests. |

## 16. Checklist lập kế hoạch thay đổi một trường

```text
Tên trường V1/V2, chủ sở hữu và nguồn sự thật:
Kiểu biểu diễn, đơn vị, scale, domain và nullable/default:
Ngữ nghĩa cũ và mới có tương đương không:
Có thể chuyển đổi chính xác hay cần nguồn bên ngoài:
Trường bị đổi tên hay bắt buộc dùng version:
Data samples có invalid/missing/trùng/overflow:
Các producer/consumer/ETL/backup/replay có liên quan:
Adapter V1/V2 và canonical representation:
Test conversion, semantic equivalence và golden cases:
Expand schema/API trước khi writer mới gửi dữ liệu:
Chính sách dual-read/dual-write, source of truth và consistency:
Backfill theo batch, checkpoint, idempotency và CAS/locking:
Đối soát theo ID, currency, giá trị, tổng và bản ghi lỗi:
Metrics: missing, conflicts, parse errors, drift, throughput:
Cửa sổ rollout/cutover và tiêu chí contract:
Khả năng rollback dữ liệu và chính sách retention:
Kiểm thử performance/GC nếu dữ liệu và layout thay đổi:
```

**Bài tập thực hành.** Một nền tảng telemetry lưu 3 triệu bản ghi V1 gồm `{deviceId, measuredAtLocal, durationSeconds, temperatureText}`. V2 muốn chuyển thành `{deviceId, measuredAtUtcMillis, durationMillis, temperatureCelsius}`. V1 không ghi timezone; `temperatureText` đôi lúc là `""`, `"0"` hoặc `"N/A"`.

1. Tạo bảng hợp đồng V1/V2 cho từng trường: kiểu, đơn vị, thời điểm, miền giá trị và trạng thái thiếu. Nêu phần nào là đổi kiểu, phần nào là đổi ý nghĩa.
2. Viết converter `durationSeconds → durationMillis` với kiểm tra tràn. Phân biệt số 0 hợp lệ với duration thiếu.
3. Giải thích vì sao không thể xác định `measuredAtUtcMillis` cho mọi hàng chỉ từ `measuredAtLocal`. Đề xuất nguồn timezone và cách xử lý các hàng không đủ chứng cứ.
4. Định nghĩa semantics cho `temperatureText = ""`, `"N/A"` và `"0"`; không làm tròn hoặc đánh đồng thiếu với 0.
5. Thiết kế mô hình canonical record và hai versioned adapters; viết golden tests cho boundary, overflow, null/missing và input sai format.
6. Lập kế hoạch expand–migrate–contract, cách kiểm soát writer song song và backfill theo batch.
7. Nếu dữ liệu đưa vào SoA, thiết kế `long[] measuredAtUtcMillis`, `long[] durationMillis`, `double[] temperatureCelsius` và validity bitmap; mô tả cách giữ cùng hàng khi sort/filter.
8. Nêu tiêu chí không được contract V1 và cách rollback nếu phát hiện 2% dữ liệu thiếu timezone nguồn.

**Kết luận:** Thay đổi kiểu của một trường chỉ an toàn khi **ý nghĩa nghiệp vụ, đơn vị, miền giá trị, trạng thái thiếu và mọi phép chuyển đổi** được xác định rõ. Một thay đổi có vẻ đơn giản như `"12.50"` → `1250` có thể phá dữ liệu nếu reader không biết USD đã đổi thành cent. Hãy dùng adapter theo phiên bản, chuẩn hóa dữ liệu tại ranh giới, triển khai expand–migrate–contract, đối soát lịch sử và bảo đảm rollback trước khi xóa biểu diễn cũ. Trong DOP, tính đúng của hợp đồng dữ liệu là nền tảng để áp dụng layout, locality, ECS, batch và SIMD một cách đáng tin cậy.
