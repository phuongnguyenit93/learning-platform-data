# Xây dựng điều kiện chọn bản ghi theo nghiệp vụ

> **Chương:** Lọc và định tuyến  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Chuyển phát biểu nghiệp vụ thành điều kiện lọc rõ nghĩa, có thể kiểm thử và đối soát; không đánh đồng bản ghi không thuộc phạm vi với bản ghi dữ liệu sai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kiểm tra tính hợp lệ (validation)** với **lựa chọn theo phạm vi nghiệp vụ (business selection)**, phát hiện trùng và định tuyến dữ liệu.
2. Viết điều kiện lọc dưới dạng **predicate**, kết hợp `AND`, `OR`, `NOT` và chỉ rõ mức ưu tiên, giới hạn, giá trị null, thời gian và đơn vị.
3. Chọn thứ tự các công đoạn chuẩn hóa, validate, deduplicate, filter, join, group và aggregate sao cho kết quả đúng.
4. Gắn **mã lý do cho bản ghi không được chọn**, phân biệt `SELECTED`, `OUT_OF_SCOPE`, `INVALID` và `DUPLICATE`, rồi đối soát các nhóm.
5. Cài đặt quy tắc bằng **Java 17, Collections và Stream API**, kiểm tra ví dụ biên và nhận biết yêu cầu bổ sung trong batch, streaming và xử lý phân tán.

## 1. Điều kiện chọn bản ghi là gì?

**Điều kiện chọn bản ghi theo nghiệp vụ** trả lời câu hỏi: *“Trong những bản ghi có ý nghĩa và hợp lệ, bản ghi nào thuộc phạm vi công việc hiện tại?”*

Ví dụ, bộ phận kinh doanh yêu cầu:

> Lập báo cáo tổng tiền của những giao dịch **đã thanh toán**, **không phải dữ liệu thử nghiệm**, phát sinh tại **Việt Nam**, qua kênh **WEB hoặc STORE**, có số tiền **từ 100.000 VND trở lên**, với thời điểm phát sinh thuộc **ngày 01/11/2026 tính theo UTC**.

Từ phát biểu này, ta xác định các điều kiện độc lập:

| Điều kiện | Trường | Phép kiểm tra | Ghi chú |
| --- | --- | --- | --- |
| Đã thanh toán | `status` | Bằng `PAID` | `PENDING` không được xem là giao dịch đã trả |
| Đúng quốc gia | `country` | Bằng `VN` | Chuẩn mã quốc gia theo hợp đồng |
| Kênh được hỗ trợ | `channel` | Thuộc `{WEB, STORE}` | Điều kiện `WEB OR STORE`, không phải cả hai |
| Không phải thử nghiệm | `testEvent` | Bằng `false` | Không suy từ tên ID hoặc chữ trong mô tả |
| Đủ giá trị | `amountVnd` | `>= 100_000` | Biên 100.000 **được chọn** |
| Đúng ngày | `occurredAt` | `>= start` và `< end` | Cửa sổ nửa kín `[start, end)` |

Một bản ghi hợp lệ nhưng `status=PENDING` vẫn là dữ liệu có ý nghĩa; chỉ là **không thuộc báo cáo này**. Ngược lại, một bản ghi có `amountVnd=-1` có thể **vi phạm hợp đồng đầu vào** chứ không đơn thuần bị loại vì dưới ngưỡng 100.000.

Tách hai trường hợp này giúp báo cáo **không đánh đồng giao dịch ngoài phạm vi với dữ liệu hỏng**, bảo vệ các bước tiếp theo như chuẩn hóa, join, gom nhóm và tổng hợp.

## 2. Điều kiện lọc nằm ở đâu trong pipeline?

Một pipeline được kiểm soát có thể đi theo trình tự:

~~~mermaid
flowchart LR
    A["Nguồn / decode / parse"] --> B["Chuẩn hóa"]
    B --> C{"Hợp lệ theo hợp đồng?"}
    C -->|Không| X["INVALID / cách ly"]
    C -->|Có| D{"Đã gặp eventId?"}
    D -->|Replay giống hệt| Y["DUPLICATE"]
    D -->|Trùng ID, xung đột| X
    D -->|Sự kiện mới| E{"Có thuộc phạm vi báo cáo?"}
    E -->|Không| F["OUT_OF_SCOPE + lý do"]
    E -->|Có| G["SELECTED"]
    G --> H["Join / group / aggregate"]
    H --> I["Sink + đối soát"]
~~~

Sơ đồ là một lựa chọn cho **hợp đồng của ví dụ**; thứ tự chính xác có thể khác khi nguồn, khóa loại trùng hoặc phụ thuộc nghiệp vụ thay đổi. Tuy nhiên, quy tắc cốt lõi là: **không để dữ liệu chưa kiểm tra lẫn vào phép tính chỉ vì một `filter()` trả `true`**.

### 2.1. Bốn trạng thái không chồng lấn

| Trạng thái | Ý nghĩa | Có tính vào doanh thu của báo cáo? |
| --- | --- | --- |
| `SELECTED` | Hợp lệ, duy nhất, nằm trong phạm vi | **Có** |
| `OUT_OF_SCOPE` | Hợp lệ, duy nhất nhưng không đạt quy tắc chọn | **Không**, nhưng không phải dữ liệu sai |
| `INVALID` | Vi phạm hợp đồng, trường bắt buộc hoặc có xung đột khóa | **Không**; cần xử lý dữ liệu riêng |
| `DUPLICATE` | Cùng sự kiện đã biết, có nội dung nghiệp vụ tương đương | **Không tính lại** |

Với một batch đã phân loại đầy đủ, mỗi **lần nhận bản ghi** chỉ có một trạng thái chính:

\[
N_{\text{input}} =
N_{\text{selected}} +
N_{\text{outOfScope}} +
N_{\text{invalid}} +
N_{\text{duplicate}}
\]

Trong streaming, còn có thể có `PENDING` khi cần chờ xác minh trạng thái hoặc dữ liệu tham chiếu. Khi ấy, phải mở rộng đẳng thức và xác định **phạm vi nguồn, thời điểm chốt, số lần nhận và trạng thái hiện tại**. Đừng cộng bộ đếm retry vào số bản ghi nguồn duy nhất rồi coi đó là đối soát hợp lệ.

### 2.2. Tại sao loại trùng trước lọc theo nghiệp vụ?

Ví dụ cùng sự kiện `E-01` được gửi hai lần. Nếu chỉ lọc các bản ghi đạt điều kiện rồi cộng, cả hai lần có thể đi tới `sum` và khiến doanh thu tăng gấp đôi. Bước **dedup** theo `eventId` và hợp đồng nghiệp vụ thường phải có trước tổng hợp.

Cũng cần xem lại **phạm vi duy nhất của `eventId`**: một ID có thể duy nhất toàn hệ thống hoặc chỉ duy nhất trong từng nguồn. Khi ID chỉ duy nhất theo nguồn, khóa dedup cần mang thêm nguồn, chẳng hạn `(source, eventId)`. Nếu cùng khóa nhưng payload khác, **không tự chọn bản đến sau**; cần chính sách sửa đổi/version hoặc phân loại xung đột.

## 3. Từ câu chữ nghiệp vụ đến biểu thức điều kiện

### 3.1. Biểu thức logic chính xác

Với dữ liệu **đã hợp lệ và chuẩn hóa**, quy tắc trong mục 1 là:

\[
\begin{aligned}
\text{select}(e) ={}&
 (e.status = \mathrm{PAID}) \\
& \land (e.country = \mathrm{VN}) \\
& \land (e.channel = \mathrm{WEB} \lor e.channel = \mathrm{STORE}) \\
& \land \neg e.testEvent \\
& \land (e.amountVnd \ge 100000) \\
& \land (start \le e.occurredAt < end)
\end{aligned}
\]

Trong đó:

- `start = 2026-11-01T00:00:00Z`;
- `end = 2026-11-02T00:00:00Z`;
- dữ liệu thời gian dùng `Instant` UTC;
- đơn vị tiền là **VND nguyên** và đã được kiểm tra hợp đồng.

**Đừng hiểu `WEB OR STORE` là `WEB AND STORE`.** Một giao dịch thường có một kênh, không thể đồng thời có `channel=WEB` và `channel=STORE`. Dùng `Set.contains()` là cách diễn đạt rõ hơn chuỗi dài các toán tử `||`.

### 3.2. AND, OR, NOT và dấu ngoặc

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `&&` (AND) | Tất cả điều kiện phải đúng | `paid && isVietnam` |
| `||` (OR) | Ít nhất một điều kiện đúng | `web || store` |
| `!` (NOT) | Phủ định một điều kiện boolean | `!testEvent` |
| `>=`, `<` | So sánh ngưỡng và biên | `amountVnd >= 100_000` |
| `Set.contains(x)` | Thuộc một tập giá trị được duyệt | `allowedChannels.contains(channel)` |

Trong Java, `&&` có độ ưu tiên cao hơn `||`, nhưng **nên dùng dấu ngoặc** để biểu đạt nghiệp vụ:

~~~java
boolean selected = paid && isVietnam && (isWeb || isStore) && !testEvent;
~~~

Nếu bỏ ngoặc và viết `paid && isVietnam && isWeb || isStore && !testEvent`, một giao dịch STORE chưa thanh toán có thể lọt vào vì nhánh OR không còn ràng buộc với toàn bộ điều kiện ban đầu.

### 3.3. Điều kiện có tính *short-circuit*

Java đánh giá `&&` và `||` từ trái sang phải, dừng khi đã biết kết quả. Chẳng hạn:

~~~java
boolean eligible = event != null
    && event.status() != null
    && event.status().equals("PAID");
~~~

`event.status()` không được gọi khi `event == null`. Nhưng **không nên dùng short-circuit làm phương án validation duy nhất**: nếu đầu vào sai hoặc thiếu trường, hãy trả về **mã lỗi có thể truy vết**, thay vì âm thầm coi null là một giao dịch không thuộc báo cáo.

### 3.4. Cấu hình là một phần của quy tắc

Những giá trị như danh sách kênh, quốc gia, ngưỡng và khoảng ngày không nên bị chôn trong nhiều đoạn code khác nhau. Có thể biểu diễn chúng bằng một cấu hình được kiểm tra:

~~~text
ruleId: high_value_paid_sales_v1
country: VN
allowedChannels: [WEB, STORE]
minAmountVndInclusive: 100000
fromInclusive: 2026-11-01T00:00:00Z
toExclusive: 2026-11-02T00:00:00Z
excludeTestEvents: true
~~~

Đây là **mẫu thiết kế**, không phải YAML của bài học hay định dạng cấu hình bắt buộc. Trong môi trường thực, nên gắn `ruleId`, phiên bản, chủ sở hữu, ngày hiệu lực và lịch sử thay đổi để chạy lại kết quả đúng với quy tắc tại thời điểm đó.

## 4. Những ranh giới phải xác định trước khi viết `filter()`

### 4.1. Dữ liệu thiếu khác dữ liệu không thuộc phạm vi

| Giá trị | Hướng xử lý với hợp đồng ví dụ |
| --- | --- |
| `status=PAID` | Có thể được xét tiếp |
| `status=PENDING` | Hợp lệ nhưng **OUT_OF_SCOPE** |
| `status=null` | **INVALID**, thiếu thông tin bắt buộc |
| `status=UNKNOWN_VALUE` | **INVALID** nếu nằm ngoài tập status được hỗ trợ |
| `amountVnd=90_000` | Hợp lệ nhưng **OUT_OF_SCOPE** |
| `amountVnd=-1` | **INVALID** nếu hợp đồng yêu cầu số tiền dương |
| `occurredAt=null` | **INVALID**, không thể quyết định kỳ báo cáo |

Nếu hợp đồng coi một trạng thái mới là hợp lệ nhưng chưa được chọn, cần **cập nhật tập trạng thái hợp lệ** trước; không nên mặc định mọi giá trị chưa biết là `PENDING` hay `CANCELLED`.

### 4.2. Chuẩn hóa khóa trước khi so sánh

Có thể chuẩn hóa `" web "` thành `WEB`, mã quốc gia `"vn"` thành `VN` nếu hợp đồng cho phép. Dùng `Locale.ROOT` để tránh phụ thuộc locale của máy:

~~~java
static String canonicalCode(String raw) {
    return raw == null ? null : raw.trim().toUpperCase(Locale.ROOT);
}
~~~

Tuy nhiên, **không được chuẩn hóa tất cả ID bằng cách chuyển hoa** nếu `eventId` phân biệt hoa/thường: `"a1"` và `"A1"` có thể là hai ID khác nhau. Quy tắc chuẩn hóa **phải theo từng trường**, không áp đặt một phương thức chung lên mọi dữ liệu.

### 4.3. Biên số và đơn vị

“Giá trị từ 100.000 VND trở lên” là `>= 100_000`, không phải `> 100_000`.

- 99.999 VND: không chọn;
- 100.000 VND: **chọn**;
- 100.001 VND: chọn nếu các điều kiện còn lại đúng.

Nếu dữ liệu có đơn vị USD, số tiền có phần thập phân hoặc được lưu bằng **xu**, không được so trực tiếp với ngưỡng VND nguyên. Cần hợp đồng về currency, thời điểm tỷ giá và quy tắc làm tròn; với tiền có phần lẻ thường nên dùng `BigDecimal` cùng đơn vị rõ ràng.

### 4.4. Khoảng thời gian nửa kín

Với báo cáo ngày **01/11/2026 UTC**:

\[
[2026\text{-}11\text{-}01T00{:}00{:}00Z,\;
 2026\text{-}11\text{-}02T00{:}00{:}00Z)
\]

Trong Java:

~~~java
boolean inWindow =
    !event.occurredAt().isBefore(fromInclusive)
    && event.occurredAt().isBefore(toExclusive);
~~~

| `occurredAt` | Có nằm trong ngày UTC yêu cầu? |
| --- | --- |
| `2026-10-31T23:59:59Z` | Không |
| `2026-11-01T00:00:00Z` | **Có** |
| `2026-11-01T23:59:59Z` | **Có** |
| `2026-11-02T00:00:00Z` | Không |

Khoảng `[start, end)` giúp hai kỳ liên tiếp không đếm trùng sự kiện ở đúng mốc giao nhau. Nếu nghiệp vụ nói “ngày theo Việt Nam”, phải xác định rõ vùng giờ như `Asia/Ho_Chi_Minh` và **chuyển biên ngày địa phương sang Instant**; không được tự đồng nhất ngày UTC với ngày địa phương.

### 4.5. Thời điểm sự kiện khác thời điểm nhận

Nếu sự kiện xảy ra lúc 23:59 ngày 01/11 nhưng đến hệ thống lúc 00:05 ngày 02/11, nó **thuộc ngày nào**?

- Lọc theo `occurredAt` (**event time**): thuộc ngày 01/11.
- Lọc theo thời điểm nhận (**ingestion time**): thuộc ngày 02/11.

Đây là khác biệt nghiệp vụ, không chỉ là chi tiết triển khai. Khi dùng **streaming**, cần thêm chính sách watermark, allowed lateness, kết quả tạm/chốt và điều chỉnh sự kiện đến muộn. Không được tự đánh dấu bản ghi đến muộn là **INVALID** nếu nó vẫn đáp ứng hợp đồng.

## 5. Predicate trong Java Collections và Stream API

Trong Java, `java.util.function.Predicate<T>` biểu diễn hàm nhận một `T` và trả `boolean`. Một predicate tốt nên **không có tác dụng phụ**, rõ ngữ nghĩa và có thể kiểm thử độc lập.

Ví dụ các điều kiện đã được cấu hình:

~~~java
Predicate<OrderEvent> paid =
    e -> e.status().equals("PAID");
Predicate<OrderEvent> inVietnam =
    e -> e.country().equals("VN");
Predicate<OrderEvent> supportedChannel =
    e -> Set.of("WEB", "STORE").contains(e.channel());
Predicate<OrderEvent> notTest =
    e -> !e.testEvent();
Predicate<OrderEvent> highValue =
    e -> e.amountVnd() >= 100_000;

Predicate<OrderEvent> selectedRule =
    paid.and(inVietnam)
        .and(supportedChannel)
        .and(notTest)
        .and(highValue);
~~~

**Đoạn mã minh họa**: `OrderEvent` là kiểu bản ghi nghiệp vụ đã được kiểm tra, thời gian chưa được thêm vào ví dụ ngắn này. Trong chương trình đầy đủ dưới đây sẽ có điều kiện thời gian và đường phân loại lý do.

Các phép tổ hợp hữu ích:

- `a.and(b)`: yêu cầu cả hai điều kiện đúng.
- `a.or(b)`: yêu cầu một trong hai điều kiện đúng.
- `a.negate()`: phủ định điều kiện.
- `.filter(predicate)`: giữ các phần tử `true` trong một Stream.
- `Collectors.partitioningBy(predicate)`: chia tập dữ liệu thành nhóm `true/false`.

### 5.1. Lọc bản ghi và định tuyến bản ghi khác nhau

~~~java
List<OrderEvent> selected = validated.stream()
    .filter(selectedRule)
    .toList();
~~~

Chỉ dùng `filter()` như trên **không cho biết bản ghi không được chọn đi đâu**. Nếu cần báo cáo đầy đủ và lý do, nên phân loại bằng một hàm trả về **quyết định có cấu trúc**, sau đó mới lấy các phần tử ở nhóm `SELECTED`.

~~~java
record SelectionResult(OrderEvent event, boolean selected, String reason) {}

List<SelectionResult> decisions = validated.stream()
    .map(e -> new SelectionResult(
        e,
        selectedRule.test(e),
        selectedRule.test(e) ? "SELECTED" : "OUT_OF_SCOPE"
    ))
    .toList();
~~~

Ví dụ này minh họa việc **giữ lại quyết định**, nhưng gọi `selectedRule.test(e)` hai lần. Trong code thực nên **đánh giá một lần** và lưu kết quả; hơn nữa một lý do chung `OUT_OF_SCOPE` chưa đủ để người vận hành hiểu điều kiện nào không đạt. Chương trình phía dưới dùng một hàm phân loại duy nhất, trả về lý do đầu tiên theo thứ tự có chủ đích.

### 5.2. Ưu tiên quy tắc và lý do loại

Nếu một sự kiện vừa `PENDING` vừa ngoài quốc gia `VN`, nó vi phạm nhiều điều kiện. Để có lý do chính nhất quán, có thể chọn:

- **First-match exclusion:** kiểm tra theo danh sách ưu tiên; trả về lý do đầu tiên.
- **Collect-all reasons:** giữ tất cả lý do vi phạm khi cần phân tích đa chiều.

Cả hai cách đều hợp lệ nếu quy tắc được ghi rõ. **Không để thứ tự duyệt `HashMap` hoặc thứ tự worker song song quyết định reasonCode**. Nếu cần nhiều lý do, hãy dùng một tập có cấu trúc và phân biệt **số bản ghi bị loại** với **số lượt vi phạm**; tổng lượt lý do có thể lớn hơn số bản ghi.

## 6. Ví dụ dữ liệu: xây dựng bộ kiểm thử nghiệp vụ

**Bối cảnh:** lọc các sự kiện của báo cáo giao dịch đã thanh toán có giá trị từ 100.000 VND trở lên trong ngày 01/11/2026 UTC. Bản ghi được giả định đã qua giai đoạn decode/parse; bước validation vẫn kiểm tra tính hợp lệ của từng trường.

| Dòng | ID | Status | Kênh | Quốc gia | Tiền (VND) | Test? | Thời điểm / kết quả |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| R-01 | E-01 | PAID | WEB | VN | 150.000 | Không | 01/11 01:00Z → **SELECTED** |
| R-02 | E-02 | PAID | STORE | VN | 120.000 | Không | 01/11 10:00Z → **SELECTED** |
| R-03 | E-03 | PENDING | WEB | VN | 250.000 | Không | 01/11 11:00Z → `NOT_PAID` |
| R-04 | E-04 | PAID | APP | VN | 250.000 | Không | 01/11 12:00Z → `CHANNEL_NOT_ALLOWED` |
| R-05 | E-05 | PAID | WEB | TH | 180.000 | Không | 01/11 13:00Z → `OUTSIDE_COUNTRY` |
| R-06 | E-06 | PAID | WEB | VN | 90.000 | Không | 01/11 14:00Z → `BELOW_MIN_AMOUNT` |
| R-07 | E-07 | PAID | WEB | VN | 200.000 | Có | 01/11 15:00Z → `TEST_EVENT` |
| R-08 | E-08 | PAID | STORE | VN | 400.000 | Không | 02/11 00:00Z → `OUTSIDE_TIME_WINDOW` |
| R-09 | E-09 | PAID | WEB | VN | 100.000 | Không | 01/11 23:59:59Z → **SELECTED** |
| R-10 | E-10 | PAID | WEB | VN | **-1** | Không | 01/11 16:00Z → **INVALID** |
| R-11 | E-01 | PAID | WEB | VN | 150.000 | Không | Giống R-01 → **DUPLICATE** |

Với các dòng không có ghi chú đặc biệt, trường `occurredAt` là chuỗi ISO-8601 hợp lệ đã được chuyển thành `Instant`.

**Kết quả kỳ vọng:**

| Trạng thái | Số lần nhận |
| --- | ---: |
| `SELECTED` | **3** |
| `OUT_OF_SCOPE` | **6** |
| `INVALID` | **1** |
| `DUPLICATE` | **1** |
| **Tổng đầu vào** | **11** |

Giá trị các giao dịch được chọn:

\[
150000+120000+100000=\boxed{370000\ \text{VND}}
\]

**11 = 3 + 6 + 1 + 1**. Nếu chỉ đếm `selected=3` mà không biết tám bản ghi còn lại đi đâu, ta không thể phân biệt **báo cáo đúng phạm vi** với **pipeline làm thất lạc dữ liệu**.

## 7. Chương trình Java 17 hoàn chỉnh: một nơi quyết định điều kiện và lý do

Mã dưới đây dùng `record`, `List`, `Map`, `Set`, `Stream`, `Collectors` và `Instant`. Nó:

1. Chuẩn hóa các trường mã đã được hợp đồng cho phép.
2. Kiểm tra tính hợp lệ của dữ liệu.
3. Loại trùng theo `eventId`, phát hiện xung đột.
4. Xét điều kiện nghiệp vụ với thứ tự ưu tiên lý do cố định.
5. Chỉ tổng hợp những sự kiện `SELECTED`.
6. Đối soát số bản ghi của tất cả nhánh.

Lưu thành **BusinessFilteringDemo.java** và chạy trên **Java 17 trở lên**:

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class BusinessFilteringDemo {
    enum Outcome { SELECTED, OUT_OF_SCOPE, INVALID, DUPLICATE }

    record OrderEvent(
        String eventId,
        String status,
        String channel,
        String country,
        long amountVnd,
        Instant occurredAt,
        boolean testEvent
    ) {}

    record RuleConfig(
        String country,
        Set<String> channels,
        long minAmountInclusive,
        Instant fromInclusive,
        Instant toExclusive
    ) {}

    record Decision(
        OrderEvent event,
        Outcome outcome,
        String reason
    ) {}

    static String canonicalCode(String value) {
        return value == null ? null :
            value.trim().toUpperCase(Locale.ROOT);
    }

    // Chuan hoa co kiem soat; ID chi trim, khong doi chu hoa.
    static OrderEvent normalize(OrderEvent e) {
        if (e == null) {
            return null;
        }
        return new OrderEvent(
            e.eventId() == null ? null : e.eventId().trim(),
            canonicalCode(e.status()),
            canonicalCode(e.channel()),
            canonicalCode(e.country()),
            e.amountVnd(),
            e.occurredAt(),
            e.testEvent()
        );
    }

    // Bao loi hop dong, KHONG gan thanh OUT_OF_SCOPE.
    static String validationError(OrderEvent e) {
        if (e == null) return "NULL_EVENT";
        if (e.eventId() == null || e.eventId().isBlank()) {
            return "MISSING_EVENT_ID";
        }
        if (e.status() == null ||
                !Set.of("PAID", "PENDING", "CANCELLED")
                    .contains(e.status())) {
            return "INVALID_STATUS";
        }
        if (e.channel() == null || e.channel().isBlank()) {
            return "MISSING_CHANNEL";
        }
        if (e.country() == null || e.country().isBlank()) {
            return "MISSING_COUNTRY";
        }
        if (e.amountVnd() <= 0) return "INVALID_AMOUNT";
        if (e.occurredAt() == null) return "MISSING_EVENT_TIME";
        return null;
    }

    // Mot nguon chan ly cho dieu kien chon va reasonCode.
    // null nghia la tat ca dieu kien deu dat.
    static String exclusionReason(OrderEvent e, RuleConfig rule) {
        if (!e.status().equals("PAID")) return "NOT_PAID";
        if (!e.country().equals(rule.country())) {
            return "OUTSIDE_COUNTRY";
        }
        if (!rule.channels().contains(e.channel())) {
            return "CHANNEL_NOT_ALLOWED";
        }
        if (e.testEvent()) return "TEST_EVENT";
        if (e.amountVnd() < rule.minAmountInclusive()) {
            return "BELOW_MIN_AMOUNT";
        }
        if (e.occurredAt().isBefore(rule.fromInclusive())
                || !e.occurredAt().isBefore(rule.toExclusive())) {
            return "OUTSIDE_TIME_WINDOW";
        }
        return null;
    }

    static OrderEvent e(
        String id, String status, String channel, String country,
        long amountVnd, String when, boolean testEvent
    ) {
        return new OrderEvent(
            id, status, channel, country, amountVnd,
            Instant.parse(when), testEvent
        );
    }

    public static void main(String[] args) {
        RuleConfig rule = new RuleConfig(
            "VN",
            Set.of("WEB", "STORE"),
            100_000L,
            Instant.parse("2026-11-01T00:00:00Z"),
            Instant.parse("2026-11-02T00:00:00Z")
        );

        List<OrderEvent> input = List.of(
            e("E-01", "PAID", "WEB", "VN",
                150_000, "2026-11-01T01:00:00Z", false),
            e("E-02", "PAID", "STORE", "VN",
                120_000, "2026-11-01T10:00:00Z", false),
            e("E-03", "PENDING", "WEB", "VN",
                250_000, "2026-11-01T11:00:00Z", false),
            e("E-04", "PAID", "APP", "VN",
                250_000, "2026-11-01T12:00:00Z", false),
            e("E-05", "PAID", "WEB", "TH",
                180_000, "2026-11-01T13:00:00Z", false),
            e("E-06", "PAID", "WEB", "VN",
                90_000, "2026-11-01T14:00:00Z", false),
            e("E-07", "PAID", "WEB", "VN",
                200_000, "2026-11-01T15:00:00Z", true),
            e("E-08", "PAID", "STORE", "VN",
                400_000, "2026-11-02T00:00:00Z", false),
            e("E-09", "PAID", "WEB", "VN",
                100_000, "2026-11-01T23:59:59Z", false),
            e("E-10", "PAID", "WEB", "VN",
                -1, "2026-11-01T16:00:00Z", false),
            e("E-01", "PAID", "WEB", "VN",
                150_000, "2026-11-01T01:00:00Z", false)
        );

        Map<String, OrderEvent> firstById = new LinkedHashMap<>();
        List<Decision> decisions = new ArrayList<>();

        for (OrderEvent raw : input) {
            OrderEvent event = normalize(raw);
            String invalid = validationError(event);
            if (invalid != null) {
                decisions.add(new Decision(event, Outcome.INVALID, invalid));
                continue;
            }

            OrderEvent first = firstById.putIfAbsent(
                event.eventId(), event);
            if (first != null) {
                if (first.equals(event)) {
                    decisions.add(new Decision(
                        event, Outcome.DUPLICATE, "EXACT_REPLAY"));
                } else {
                    decisions.add(new Decision(
                        event, Outcome.INVALID, "EVENT_ID_CONFLICT"));
                }
                continue;
            }

            String reason = exclusionReason(event, rule);
            decisions.add(reason == null
                ? new Decision(event, Outcome.SELECTED, "SELECTED")
                : new Decision(event, Outcome.OUT_OF_SCOPE, reason));
        }

        List<OrderEvent> selected = decisions.stream()
            .filter(d -> d.outcome() == Outcome.SELECTED)
            .map(Decision::event)
            .toList();

        long outOfScope = decisions.stream()
            .filter(d -> d.outcome() == Outcome.OUT_OF_SCOPE)
            .count();
        long invalid = decisions.stream()
            .filter(d -> d.outcome() == Outcome.INVALID)
            .count();
        long duplicates = decisions.stream()
            .filter(d -> d.outcome() == Outcome.DUPLICATE)
            .count();

        long totalVnd = selected.stream()
            .mapToLong(OrderEvent::amountVnd)
            .reduce(0L, Math::addExact);

        Map<String, Long> excludedReasons = decisions.stream()
            .filter(d -> d.outcome() == Outcome.OUT_OF_SCOPE)
            .collect(Collectors.groupingBy(
                Decision::reason,
                TreeMap::new,
                Collectors.counting()
            ));

        // Bat bien phan loai va ket qua duoc biet cua bo du lieu.
        if (input.size() !=
                selected.size() + outOfScope + invalid + duplicates
            || selected.size() != 3 || outOfScope != 6
            || invalid != 1 || duplicates != 1
            || totalVnd != 370_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        System.out.println("selectedIds=" +
            selected.stream().map(OrderEvent::eventId).toList());
        System.out.printf(
            "input=%d selected=%d outOfScope=%d invalid=%d duplicate=%d%n",
            input.size(), selected.size(), outOfScope, invalid, duplicates);
        System.out.println("totalSelectedVnd=" + totalVnd);
        excludedReasons.forEach((reason, count) ->
            System.out.printf("excluded.%s=%d%n", reason, count));
    }
}
~~~

Chạy:

~~~bash
javac BusinessFilteringDemo.java
java BusinessFilteringDemo
~~~

Đầu ra mong đợi:

~~~text
selectedIds=[E-01, E-02, E-09]
input=11 selected=3 outOfScope=6 invalid=1 duplicate=1
totalSelectedVnd=370000
excluded.BELOW_MIN_AMOUNT=1
excluded.CHANNEL_NOT_ALLOWED=1
excluded.NOT_PAID=1
excluded.OUTSIDE_COUNTRY=1
excluded.OUTSIDE_TIME_WINDOW=1
excluded.TEST_EVENT=1
~~~

### 7.1. Các ranh giới của chương trình

| Thành phần | Trách nhiệm | Điều không được ngầm suy diễn |
| --- | --- | --- |
| `normalize` | Cắt khoảng trắng, chuẩn mã code theo hợp đồng | Không đổi hoa/thường của eventId |
| `validationError` | Chặn bản ghi không đáp ứng schema và miền dữ liệu | Không biến số tiền âm thành OUT_OF_SCOPE |
| `firstById` | Loại replay và nhận diện xung đột ID | Không tự dùng `distinct()` khi chưa rõ khóa |
| `exclusionReason` | Quy tắc chọn và lý do loại nhất quán | Không tự sửa lỗi hoặc gọi dịch vụ bên ngoài |
| `Decision` | Ghi lại đường đi của mỗi lần nhận | Không tự đồng nhất số lần nhận với số sự kiện duy nhất |
| `selected` | Đầu vào duy nhất của phép tổng hợp | Không đưa INVALID/OUT_OF_SCOPE vào doanh thu |
| `excludedReasons` | Thống kê lý do không đạt điều kiện | Không cộng nhiều lý do rồi coi là số bản ghi khi dùng collect-all |

Điểm đáng chú ý là **chỉ có một hàm `exclusionReason()` làm nguồn quy tắc chọn**: nếu hàm trả `null`, bản ghi được chọn; nếu trả mã lỗi, bản ghi hợp lệ nhưng ngoài phạm vi. Nhờ đó, nhánh lưu lý do và nhánh chọn không bị lệch nhau khi thay đổi ngưỡng.

### 7.2. Giới hạn của ví dụ

Chương trình trên minh họa **batch có dữ liệu typed trong bộ nhớ**:

- `OrderEvent` đã có `long` và `Instant`. Bản ghi thô chứa chuỗi số hoặc timestamp sai cú pháp phải đi qua **decode/parse/validation** trước khi tạo kiểu này.
- `eventId` được giả định duy nhất toàn nguồn; ứng dụng nhiều nguồn cần khóa dedup theo namespace thích hợp.
- `firstById` chỉ bảo vệ trong phạm vi một lần chạy, **không đủ chống replay qua restart** hoặc giữa các worker.
- Hàm `validationError` cố ý áp dụng tập trạng thái mẫu `{PAID, PENDING, CANCELLED}`; hệ thống thật cần xác nhận với producer các trạng thái hợp lệ, ví dụ trường hợp `REFUNDED`.
- Vì chương trình chỉ tổng hợp **tổng tiền của các sự kiện PAID độc lập**, nó không mô hình hóa hoàn tiền, cập nhật trạng thái đơn hàng hay việc sửa giao dịch đã ghi. Các bài toán đó cần hợp đồng trạng thái và hiệu chỉnh riêng.
- Các trường hợp sai parse, null toàn bản ghi, timestamp ngoài chính sách, cấu hình sai hoặc `long` overflow cần kiểm thử và cơ chế báo lỗi cụ thể trong hệ thống thật.
- `selectedIds` là thứ tự xuất hiện trong batch; không phải cam kết **thứ tự toàn cục** cho streaming hoặc xử lý song song.

## 8. Những lỗi logic thường gặp khi viết điều kiện

| Cách làm dễ sai | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng `status == "PAID"` | So sánh tham chiếu của `String`, không phải nội dung | `"PAID".equals(status)` hoặc `status.equals(...)` sau validate |
| Dùng `paid && web || store` mà không nhóm điều kiện | STORE có thể lọt vào dù chưa PAID | `paid && (web || store)` |
| Dùng `>` thay vì `>=` | Loại nhầm bản ghi đúng ngưỡng | Chốt điều kiện bao gồm/không bao gồm biên |
| Dùng `end <= eventTime` sai chiều | Sai biên thời gian | `!time.isBefore(start) && time.isBefore(end)` |
| Dùng thời gian nhận thay event time không có chủ đích | Chọn sai kỳ đối với sự kiện đến muộn | Ghi rõ cơ sở thời gian |
| Dùng timezone mặc định của máy | Ngày báo cáo khác giữa môi trường | Chọn vùng giờ và chuyển sang `Instant` |
| Coi null là `false` và bỏ im lặng | Che giấu lỗi dữ liệu | Validation và mã lỗi riêng |
| Gộp các currency khác nhau bằng ngưỡng VND | Kết quả lọc vô nghĩa | Đổi đơn vị theo hợp đồng hoặc tách currency |
| Gọi DB/API trong predicate của từng bản ghi | Kết quả phụ thuộc hệ thống ngoài, tăng độ trễ | Join hoặc lấy snapshot tham chiếu đã kiểm tra |
| Predicate có side effect | Retry/song song có thể nhân đôi tác động | Predicate thuần, side effect ở sink có kiểm soát |
| Lọc trước rồi cộng, chưa loại trùng | Giao dịch replay bị đếm hai lần | Dedup theo khóa có bảo đảm thích hợp |
| Thay đổi rule trong khi batch đang chạy | Một batch có nhiều ngữ nghĩa lọc | Gắn version/config snapshot cho lần chạy |
| Chỉ báo tổng số selected | Không biết bản ghi còn lại đi đâu | Đối soát từng trạng thái với reasonCode |

### 8.1. Điều kiện thuần túy và khả năng lặp lại

Một predicate nên trả cùng kết quả cho **cùng bản ghi và cùng cấu hình**. Tránh viết:

~~~java
// Mau thiet ke kho kiem soat: thoi diem thay doi theo tung lan goi.
boolean eligible = event.occurredAt().isAfter(Instant.now().minusSeconds(3600));
~~~

Quy tắc này dịch chuyển khi thời gian trôi qua. Nếu nghiệp vụ thật sự cần “trong 60 phút gần nhất”, hãy **lấy `referenceTime` một lần cho một lần đánh giá hoặc một cửa sổ rõ ràng** rồi truyền nó vào hàm. Trong streaming cần định nghĩa thời điểm tham chiếu là processing time hay event time, cùng chính sách window.

## 9. Lọc theo nghiệp vụ trong batch, streaming và xử lý phân tán

### 9.1. Batch

Với batch hữu hạn, có thể kiểm tra toàn bộ bản ghi, tạo các tập con, đối soát rồi tính kết quả:

- Xác định `batchId`, phạm vi dữ liệu, `ruleVersion` và snapshot danh mục.
- Đọc đủ số bản ghi, phân loại `INVALID`, `DUPLICATE`, `OUT_OF_SCOPE`, `SELECTED`.
- Lưu số lượng theo lý do; nếu có lỗi nghiêm trọng thì quyết định có **công bố báo cáo một phần** hay dừng theo hợp đồng.
- Khi chạy lại, dùng cùng bản dữ liệu và cùng phiên bản điều kiện để tái lập kết quả; sink phải có cơ chế không nhân đôi tác động.

Nên tối ưu bằng cách giảm dữ liệu trước những bước join/tổng hợp đắt tiền **chỉ khi việc lọc sớm không làm thay đổi ngữ nghĩa**. Ví dụ, nếu join được dùng để xác định bản ghi có hợp lệ hay không, không thể bỏ join rồi cho rằng bản ghi lọt qua là hợp lệ.

### 9.2. Streaming

Trong streaming, một bản ghi có thể được đánh giá ngay khi đến, nhưng cần đặc biệt chú ý:

| Vấn đề | Hợp đồng cần nói rõ |
| --- | --- |
| **Rule version** | Quy tắc thay đổi lúc nào, bản ghi đang chờ dùng phiên bản nào? |
| **Event time** | Lọc theo lúc sự kiện xảy ra hay lúc hệ thống nhận? |
| **Watermark/window** | Kỳ dữ liệu nào đã tương đối hoàn tất, sự kiện muộn điều chỉnh thế nào? |
| **Duplicate/state** | ID được giữ bao lâu để chống replay muộn? |
| **Thứ tự trạng thái** | Sự kiện `PAID` sau `CANCELLED` có cần sequence hợp lệ không? |
| **Backpressure** | Nếu nhánh cách ly hoặc downstream chậm, buffer và nguồn xử lý ra sao? |
| **Retry** | Cùng sự kiện có thể được đánh giá lại; sink xử lý idempotent thế nào? |

**Điểm quan trọng:** Nếu nghiệp vụ chọn “đơn hàng **hiện đang** PAID” thay vì “sự kiện thanh toán PAID”, pipeline cần **xây dựng trạng thái đơn hàng đúng thứ tự** trước khi lọc trạng thái cuối. Lọc từng event độc lập không thay thế được việc xử lý các chuyển trạng thái như `PENDING → PAID → REFUNDED`.

### 9.3. Phân tán

Khi nhiều worker thực hiện lọc:

- Mọi worker phải dùng **cùng phiên bản quy tắc, schema, timezone và tham chiếu** tương thích.
- Chuẩn hóa khóa trước khi phân vùng nếu khóa ảnh hưởng dedup/join.
- Không giả định `distinct()` trên dữ liệu cục bộ bảo đảm loại trùng toàn hệ thống.
- Kết hợp số đếm theo partition và batch/window có **định danh rõ** để tránh tổng hợp cùng một lần nhận nhiều lần.
- Kiểm tra độ lệch tải giữa các khóa, chi phí join, CPU/RAM, hàng đợi và sink.
- Với phép tổng hợp liên quan tiền, bảo đảm cùng đơn vị và xử lý overflow/precision nhất quán.

Một pipeline chạy nhanh hơn không được coi là tốt hơn nếu kết quả bị sai vì **một worker áp dụng phiên bản rule khác** hoặc các bản ghi trùng bị tính ở hai phân vùng.

## 10. Thiết kế bộ kiểm thử cho điều kiện chọn

Mỗi điều kiện cần thử **đúng**, **sai**, **ở biên** và **dữ liệu lỗi**. Bộ test không nên chỉ gồm những giao dịch chắc chắn được chọn.

| Nhóm kiểm thử | Dữ liệu mẫu | Kết quả mong đợi |
| --- | --- | --- |
| Trạng thái hợp lệ | `PAID` | Tiếp tục xét các điều kiện khác |
| Trạng thái ngoài phạm vi | `PENDING` | `NOT_PAID` |
| Trạng thái thiếu/không hỗ trợ | `null`/mã lạ | `INVALID_STATUS` |
| OR kênh | `WEB`, `STORE` | Hai kênh đều được xét tiếp |
| Kênh khác | `APP` | `CHANNEL_NOT_ALLOWED` |
| Quốc gia khác | `TH` | `OUTSIDE_COUNTRY` |
| Test flag | `true` | `TEST_EVENT` |
| Số tiền dưới ngưỡng | 99.999 VND | `BELOW_MIN_AMOUNT` |
| Số tiền đúng ngưỡng | 100.000 VND | Được chọn nếu điều kiện khác đúng |
| Số tiền âm | -1 VND | `INVALID_AMOUNT` |
| Đúng đầu kỳ | 01/11 00:00:00Z | Thuộc cửa sổ |
| Trước đầu kỳ | 31/10 23:59:59Z | `OUTSIDE_TIME_WINDOW` |
| Cuối kỳ không bao gồm | 02/11 00:00:00Z | `OUTSIDE_TIME_WINDOW` |
| `eventId` được gửi lại | Cùng nội dung | `DUPLICATE`, tổng không đổi |
| Cùng ID nhưng payload khác | Amount hoặc status khác | `EVENT_ID_CONFLICT` |
| Quy tắc thay đổi | Ngưỡng tăng lên 200.000 VND | Có version mới, đối chiếu kết quả trước/sau |
| Nguồn không có sự kiện | Dataset rỗng | `selected=0`; đối soát không lỗi |

### 10.1. Những bất biến có thể kiểm tra tự động

1. **Phân loại đầy đủ:** mỗi lần nhận có đúng một trạng thái chính.
2. **Không tính trùng:** chèn thêm một replay nguyên vẹn không thay đổi `totalSelectedVnd`.
3. **Không đưa dữ liệu lỗi vào báo cáo:** thêm một bản ghi âm tiền chỉ tăng `INVALID`.
4. **Biên chính xác:** bản ghi 100.000 VND được chọn; 99.999 VND bị loại.
5. **Khoảng thời gian không chồng lấn:** sự kiện đúng đầu ngày thuộc một ngày và không thuộc ngày trước.
6. **Không phụ thuộc thứ tự đối với giao dịch độc lập:** đảo thứ tự các sự kiện duy nhất không làm thay đổi tổng nếu quy tắc đã xác định rõ.
7. **Đổi rule có chủ đích:** cùng dữ liệu và rule version cho cùng kết quả; thay đổi rule phải truy vết được tác động.

Với dedup kiểu giữ **bản ghi đầu tiên** khi xung đột ID, thứ tự nhận có thể ảnh hưởng dữ liệu được giữ. Vì vậy bất biến số 6 cần được giới hạn ở các sự kiện **độc lập, không xung đột**; đối với xung đột cần chính sách lựa chọn có thẩm quyền hoặc dừng đối soát chứ không phụ thuộc thứ tự ngẫu nhiên.

### 10.2. Chỉ số nên có trên dashboard

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `input_count` | Đã nhận bao nhiêu bản ghi trong phạm vi báo cáo? |
| `selected_count` | Bao nhiêu sự kiện hợp lệ, duy nhất được chọn? |
| `out_of_scope_count_by_reason` | Nguyên nhân nào khiến nhiều bản ghi không được chọn? |
| `invalid_count_by_reason` | Chất lượng dữ liệu và hợp đồng có bất thường không? |
| `duplicate_count`, `conflict_count` | Replay và xung đột ID xảy ra bao nhiêu? |
| `selected_amount_vnd` | Tổng số tiền được chọn theo đúng đơn vị |
| `rule_version`, `contract_version` | Mọi worker đang dùng cùng quy tắc chứ? |
| `event_to_publish_latency`, `consumer_lag` | Kết quả có còn mới và theo kịp nguồn không? |
| `cpu`, `heap`, `backlog`, `quarantine_storage` | Lọc và nhánh lỗi có vượt tài nguyên không? |

**Không lấy tỷ lệ `selected/input` thấp làm bằng chứng nguồn dữ liệu xấu**: bộ lọc có thể được thiết kế rất hẹp. Cần xem tỷ lệ `INVALID`, `DUPLICATE`, dữ liệu thiếu và lịch sử thay đổi rule để đánh giá chất lượng.

## 11. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Bản ghi không qua filter là bản ghi lỗi.” | Có thể hợp lệ nhưng ngoài phạm vi nghiệp vụ. |
| “Predicate trả false thì có thể bỏ bản ghi mà không đếm.” | Cần lưu lý do/đối soát nếu hệ thống yêu cầu giải thích kết quả. |
| “`WEB || STORE` không cần dấu ngoặc trong mọi biểu thức.” | Phải nhóm logic đúng với các điều kiện AND còn lại. |
| “Dữ liệu null có thể tự mặc định là `PENDING`.” | Chỉ khi hợp đồng nói rõ cách xử lý null. |
| “Ngưỡng 100.000 đồng loại cả giao dịch đúng 100.000.” | “Từ ... trở lên” bao gồm biên bằng nhau. |
| “Ngày 01/11 luôn giống nhau ở mọi timezone.” | Biên UTC và ngày địa phương có thể khác. |
| “Sự kiện đến sau ngày báo cáo là dữ liệu sai.” | Cần event time và chính sách late event. |
| “Hai source trùng ID chắc chắn là cùng sự kiện.” | Cần phạm vi duy nhất hoặc khóa ghép theo nguồn. |
| “Tăng parallel stream luôn làm bộ lọc nhanh hơn.” | Có overhead, tranh chấp, trạng thái và giới hạn downstream. |
| “Một `filter()` có gọi API vẫn là thuần túy.” | Kết quả phụ thuộc API/timeout; cần snapshot, cache/version hoặc xử lý phụ thuộc riêng. |
| “Java Stream API chính là streaming phân tán.” | Là API xử lý dữ liệu trong Java; không tự cung cấp checkpoint, watermark, backpressure. |

## 12. Tự kiểm tra

### Câu hỏi

1. Với quy tắc “PAID, WEB hoặc STORE, ở VN”, vì sao `paid && web || store && vn` không tương đương với `paid && (web || store) && vn`?
2. Giao dịch `amountVnd=100_000` và tất cả điều kiện còn lại đúng. Nó có được chọn không? Còn 99.999 VND?
3. `status=PENDING` và `status=null` có cùng ý nghĩa khi bị loại khỏi báo cáo thanh toán không?
4. Trong cửa sổ `[2026-11-01T00:00:00Z, 2026-11-02T00:00:00Z)`, sự kiện ở đúng `2026-11-02T00:00:00Z` có được chọn không?
5. Một sự kiện WEB `E-01` được gửi lại nguyên vẹn hai lần. Tại sao việc chỉ dùng `.filter()` không bảo đảm kết quả tổng đúng?
6. Cùng `eventId` nhưng hai bản ghi có số tiền khác nhau. Có thể mặc nhiên lấy bản ghi đến sau và coi bản trước là replay không?
7. Batch có 11 bản ghi: 3 selected, 6 out-of-scope, 1 invalid, 1 duplicate. Nếu hệ thống báo selected=3, out-of-scope=5, invalid=1, duplicate=1, cần làm gì?
8. Dashboard báo số bản ghi được chọn giảm khi đổi ngưỡng từ 100.000 lên 200.000 VND. Vì sao chưa thể kết luận dữ liệu nguồn bị lỗi?
9. Nếu báo cáo dùng ngày theo Việt Nam thay vì ngày UTC, phải thay đổi gì trong điều kiện thời gian?
10. Nếu một luồng giao dịch có các sự kiện `PENDING → PAID → REFUNDED` của cùng đơn hàng, khi nào lọc từng sự kiện `PAID` riêng lẻ không đủ để biết trạng thái hiện tại?

### Gợi ý trả lời

1. Do `&&` được ưu tiên hơn `||`; thiếu ngoặc có thể khiến một nhánh OR không chịu các ràng buộc chung. Cần nhóm rõ **(WEB hoặc STORE)**.
2. **100.000 VND được chọn** vì `>=`; 99.999 VND không đạt `BELOW_MIN_AMOUNT`.
3. **Không.** `PENDING` có thể hợp lệ nhưng ngoài phạm vi, còn `null` vi phạm trường bắt buộc nếu hợp đồng yêu cầu.
4. **Không.** Biên kết thúc `toExclusive` không thuộc cửa sổ.
5. Vì `filter()` chỉ đánh giá điều kiện; cần **dedup/idempotency** để replay không đóng góp lần thứ hai.
6. **Không.** Đó là xung đột cần quy tắc sửa đổi/version hoặc điều tra; không chọn tùy tiện theo thứ tự đến.
7. **Đối soát không đạt** vì 3 + 5 + 1 + 1 = 10, thiếu một bản ghi; phải truy vết trước khi công bố báo cáo đầy đủ.
8. Đổi rule làm **thay phạm vi được chọn**. Cần so theo phiên bản quy tắc và đo độc lập tỷ lệ dữ liệu sai.
9. Xác định mốc đầu/cuối theo **`Asia/Ho_Chi_Minh`**, đổi thành `Instant` tương ứng; không dùng biên UTC của ngày trước đó như mặc định.
10. Khi cần biết **trạng thái cuối cùng của đơn** chứ không phải chỉ đếm sự kiện đã từng PAID; phải áp dụng thứ tự/phiên bản và chính sách hoàn tiền trước.

## Ghi nhớ

- **Điều kiện chọn là hợp đồng nghiệp vụ:** mô tả rõ phạm vi, toán tử logic, giá trị được phép, biên số và mốc thời gian.
- **Validation, deduplication và business selection có trách nhiệm khác nhau**; dữ liệu hợp lệ nhưng ngoài phạm vi không phải dữ liệu hỏng.
- **Predicate nên thuần túy, có cấu hình/version cố định, không phụ thuộc thời điểm hay nguồn ngoài không kiểm soát**.
- **Không chỉ `filter()` rồi quên bản ghi:** cần đối soát `SELECTED`, `OUT_OF_SCOPE`, `INVALID`, `DUPLICATE` và lý do tương ứng.
- **Java Collections và Stream API** thích hợp để biểu diễn lọc và gom nhóm trên dữ liệu đã kiểm tra, nhưng không thay thế công cụ quản lý state, window, backpressure, retry hay xử lý phân tán.
- Trong **batch, streaming và xử lý phân tán**, giữ nhất quán **rule version, thời gian, thứ tự, khóa loại trùng, trạng thái và tính đúng đắn của đầu ra**.

Trong **DATA_PROCESSING**, một bộ lọc đúng không chỉ chọn ra những bản ghi mong muốn, mà còn giúp giải thích rõ **vì sao mỗi bản ghi được chọn hoặc không được chọn**. Khi điều kiện được diễn đạt nhất quán và kiểm chứng được, các công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** phía sau mới có thể tạo ra kết quả đáng tin cậy.
