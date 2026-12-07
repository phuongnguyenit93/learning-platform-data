# Nối trong, nối ngoài và xử lý bản ghi chưa có đối ứng trong Dataflow

Trong lập trình **dataflow**, nhiều luồng dữ liệu thường cần được kết hợp để tạo ra một kết quả có ý nghĩa hơn. Một luồng chứa thông tin đơn hàng, luồng khác chứa thanh toán; một luồng chứa giá sản phẩm, luồng khác chứa đánh giá rủi ro. Phép **join** ghép các bản ghi dựa trên khóa và điều kiện tương quan. Tuy nhiên, hai luồng không phải lúc nào cũng có đủ bản ghi tương ứng: dữ liệu có thể thiếu, đến trễ, bị trùng hoặc kết thúc ở những thời điểm khác nhau.

Bài thuộc chương **Kết hợp luồng** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào **inner join**, **outer join** và cách xử lý **unmatched records** (bản ghi chưa có đối ứng), từ dữ liệu hữu hạn đến stream liên tục. Các khái niệm này gắn với thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bất đồng bộ bằng `CompletableFuture` hoặc Reactive Streams.

## 1. Join là gì trong đồ thị dataflow?

Join là một phép biến đổi có nhiều đầu vào. Nó nhận bản ghi từ các luồng khác nhau, xác định bản ghi nào tương ứng với nhau theo một **join key** và có thể theo điều kiện thời gian, sau đó phát kết quả kết hợp.

Ví dụ, hai nguồn phát dữ liệu:

- `PriceEvent(orderId, amount, currency)`: kết quả tính giá cho một đơn.
- `RiskEvent(orderId, level, checkedAt)`: kết quả đánh giá rủi ro cho một đơn.

Ta muốn tạo `OrderDecision` có cả giá và mức rủi ro.

```mermaid
flowchart LR
    P["Price stream"] -->|"PriceEvent"| J["Join theo orderId"]
    R["Risk stream"] -->|"RiskEvent"| J
    J -->|"OrderDecision"| O["Downstream"]
    J -.->|"Unmatched / timeout"| U["Luồng xử lý thiếu đối ứng"]
```

Trong đồ thị, join là một node có nhiều cổng vào. Mỗi cổng có schema riêng; node cần quy định khóa, điều kiện tương quan, số lượng bản ghi có thể ghép, thời gian chờ và cách xử lý khi thiếu phía còn lại.

**Join không đơn giản là nối hai danh sách theo vị trí.** Bản ghi thứ nhất của luồng A không mặc nhiên tương ứng với bản ghi thứ nhất của luồng B. Cần một quan hệ tương quan có ý nghĩa, thường là khóa nghiệp vụ như `orderId`, `customerId` hoặc `deviceId`.

### Ví dụ

Luồng giá:

| orderId | amount |
| --- | ---: |
| A42 | 4500 |
| B51 | 12000 |
| C63 | 7000 |

Luồng rủi ro:

| orderId | level |
| --- | --- |
| A42 | LOW |
| C63 | HIGH |
| D77 | MEDIUM |

Bản ghi `B51` không có kết quả rủi ro; `D77` không có bản ghi giá. Inner join sẽ chỉ phát các cặp có khóa trùng. Outer join có thể giữ lại một hoặc cả hai loại bản ghi chưa có đối ứng.

## 2. Khóa join và điều kiện tương quan

### 2.1. Equality join theo khóa

Phổ biến nhất là nối khi khóa bằng nhau:

\[
P.orderId = R.orderId
\]

Trong ví dụ, `Price(A42)` chỉ có thể ghép với `Risk(A42)`. `Price(B51)` không thể ghép với `Risk(D77)` dù hai bản ghi đến gần nhau.

Một khóa tốt cần:

- **Ổn định:** không đổi giữa các bước của pipeline.
- **Có cùng ngữ nghĩa:** cả hai phía dùng cùng định dạng và quy ước.
- **Đủ phân biệt:** tránh ghép nhầm hai thực thể.
- **Không bị mất khi chuyển đổi:** adapter và serializer bảo toàn khóa.
- **Có chính sách null/thiếu:** khóa không có giá trị không nên bị coi như một khóa chung nếu chưa có quy tắc rõ.

Nếu join theo nhiều trường, có thể dùng khóa ghép, ví dụ `(customerId, accountId)`. Hãy chuẩn hóa kiểu, chữ hoa/thường, khoảng trắng và múi giờ trước khi join nếu các nguồn không đồng nhất.

### 2.2. Join theo khóa và điều kiện bổ sung

Không phải mọi bản ghi cùng khóa đều tương ứng. Ví dụ cần ghép giao dịch với tỷ giá có hiệu lực tại thời điểm giao dịch:

\[
transaction.currency = rate.currency
\]

và:

\[
rate.validFrom \le transaction.occurredAt < rate.validTo
\]

Đây là join theo khóa cộng điều kiện khoảng thời gian. Nếu có nhiều tỷ giá cùng khớp, phải xác định cách chọn bản ghi có hiệu lực chính xác; nếu không, một transaction có thể tạo nhiều kết quả ngoài dự kiến.

### 2.3. Cardinality: một-một, một-nhiều, nhiều-nhiều

Giả sử mỗi khóa có:

- `m` bản ghi bên trái.
- `n` bản ghi bên phải.

Nếu phép join phát mọi cặp thỏa điều kiện equality, một khóa có thể tạo tối đa:

\[
m \times n
\]

kết quả.

| Bên trái | Bên phải | Số cặp equality join |
| ---: | ---: | ---: |
| 1 | 1 | 1 |
| 1 | 3 | 3 |
| 2 | 1 | 2 |
| 2 | 3 | 6 |
| 0 | 3 | 0 cặp inner; 3 unmatched bên phải nếu full outer |

Đây là nguyên nhân thường gặp khiến số bản ghi đầu ra tăng mạnh: dữ liệu bị trùng khóa ở cả hai luồng. Nếu nghiệp vụ yêu cầu một-một, hãy kiểm tra uniqueness hoặc xác định bản ghi nào là bản ghi chuẩn trước khi join. Không nên âm thầm chọn phần tử đầu tiên từ danh sách nếu không có quy tắc sắp xếp và ưu tiên.

## 3. Inner join: chỉ phát các cặp có đối ứng

**Inner join** chỉ phát kết quả khi có bản ghi phù hợp ở cả hai phía. Bản ghi không có đối ứng sẽ không xuất hiện trong output inner join.

```mermaid
flowchart LR
    P["Price: A42, B51, C63"] --> J["INNER JOIN"]
    R["Risk: A42, C63, D77"] --> J
    J --> O["Output: A42, C63"]
```

Kết quả:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| C63 | 7000 | HIGH |

`B51` bị loại khỏi output vì không có `Risk(B51)`; `D77` cũng không xuất hiện vì không có `Price(D77)`.

### 3.1. Khi nào inner join phù hợp?

- Một báo cáo chỉ cần các giao dịch đã có đủ dữ liệu từ hai hệ thống.
- Một bước tính toán chỉ có ý nghĩa khi cả hai kết quả đều tồn tại.
- Một pipeline xử lý dữ liệu đã được đồng bộ và hợp đồng đảm bảo mỗi khóa có đủ phía.
- Một phép đối chiếu cần tìm giao điểm giữa hai tập dữ liệu.

**Không có output** có thể là hành vi đúng của inner join, không nhất thiết là lỗi. Nhưng nếu nghiệp vụ cần biết bản ghi nào bị bỏ, phải có metric, anti-join hoặc luồng unmatched riêng.

### 3.2. Inner join không tự giải quyết dữ liệu trùng

Nếu `Price(A42)` xuất hiện hai lần và `Risk(A42)` xuất hiện ba lần, equality join tiêu chuẩn có thể phát sáu cặp. Muốn chỉ có một kết quả, phải xác định rõ:

- Chọn bản ghi mới nhất theo `version` hoặc `updatedAt`.
- Loại trùng theo `eventId`.
- Gom nhóm rồi tổng hợp trước khi join.
- Từ chối khóa không duy nhất như một vi phạm contract.

## 4. Outer join: giữ lại bản ghi chưa có đối ứng

Outer join mở rộng inner join bằng cách giữ các bản ghi không khớp ở một hoặc cả hai phía. Phần dữ liệu thiếu phía đối ứng thường được biểu diễn bằng giá trị vắng mặt (ví dụ SQL `NULL`), `Optional.empty()` hoặc một kiểu kết quả riêng.

### 4.1. Left outer join

**Left outer join** giữ tất cả bản ghi bên trái. Nếu có một hay nhiều bản ghi bên phải khớp, phát các cặp tương ứng; nếu không có, phát một kết quả với phần bên phải vắng mặt.

```mermaid
flowchart LR
    P["Left: Price"] --> J["LEFT OUTER JOIN"]
    R["Right: Risk"] --> J
    J --> O["A42 + LOW; B51 + absent; C63 + HIGH"]
```

Kết quả theo ví dụ:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| B51 | 12000 | Không có |
| C63 | 7000 | HIGH |

`D77` vẫn không xuất hiện vì left outer join không giữ bản ghi chỉ có ở phía phải.

Dùng left outer join khi luồng bên trái là tập bản ghi chính, còn dữ liệu bên phải là thông tin bổ sung có thể chưa có. Ví dụ: giữ tất cả đơn hàng, thêm thông tin vận chuyển nếu đã có.

### 4.2. Right outer join

**Right outer join** giữ tất cả bản ghi bên phải. Bản ghi không có bên trái vẫn xuất hiện, với phần bên trái vắng mặt.

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| C63 | 7000 | HIGH |
| D77 | Không có | MEDIUM |

Right outer join hữu ích khi luồng bên phải là tập dữ liệu chính. Trong nhiều thiết kế, có thể đổi vai trò hai đầu vào và dùng left outer join để dễ đọc.

### 4.3. Full outer join

**Full outer join** giữ mọi bản ghi từ cả hai phía:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| B51 | 12000 | Không có |
| C63 | 7000 | HIGH |
| D77 | Không có | MEDIUM |

`B51` là unmatched bên phải; `D77` là unmatched bên trái. Hai bản ghi vẫn được giữ trong output để có thể bổ sung sau, đối soát, cảnh báo hoặc xử lý bù.

### 4.4. Sơ đồ tổng hợp

```mermaid
flowchart TB
    subgraph L["Bản ghi bên trái"]
        L1["A42"]
        L2["B51"]
        L3["C63"]
    end
    subgraph R["Bản ghi bên phải"]
        R1["A42"]
        R2["C63"]
        R3["D77"]
    end
    L1 <-->|"match"| R1
    L3 <-->|"match"| R2
    L2 -.->|"unmatched left"| X["Giữ lại theo outer join"]
    R3 -.->|"unmatched right"| X
```

Có thể ghi nhớ:

| Kiểu join | Giữ bản ghi khớp | Giữ unmatched trái | Giữ unmatched phải |
| --- | --- | --- | --- |
| Inner | Có | Không | Không |
| Left outer | Có | Có | Không |
| Right outer | Có | Không | Có |
| Full outer | Có | Có | Có |

## 5. Unmatched record: bản ghi chưa có đối ứng

Một bản ghi chưa có đối ứng không nhất thiết là bản ghi lỗi. Nó có thể là:

- Dữ liệu hợp lệ nhưng phía còn lại chưa phát.
- Bản ghi bị thiếu ở hệ thống nguồn.
- Sự kiện đến trễ hoặc sai thứ tự.
- Khóa không thống nhất giữa hai nguồn.
- Bản ghi bị loại ở bước lọc upstream.
- Bản ghi trùng, đã được ghép với một phiên bản khác theo quy tắc deduplication.
- Một thực thể chỉ tồn tại trong một hệ thống.

Vì vậy, cần phân biệt **unmatched tạm thời** với **unmatched đã được xác định cuối cùng**. Trong batch hữu hạn đã đọc hết cả hai tập, ta có thể biết một khóa không có đối ứng. Trong stream vô hạn, chưa thấy đối ứng ở thời điểm hiện tại không chứng minh rằng nó sẽ không xuất hiện trong tương lai.

### 5.1. Ba cách xử lý thường gặp

1. **Giữ lại và phát ngay theo chính sách:** phù hợp nếu contract cho phép phía kia vắng mặt ngay khi xử lý.
2. **Chờ trong một khoảng thời gian hoặc cửa sổ:** phù hợp với dữ liệu đến không đồng bộ; khi hết hạn, phát unmatched.
3. **Cách ly hoặc cảnh báo:** dùng khi thiếu đối ứng là bất thường và cần đối soát.

Không nên gán một giá trị mặc định nghiệp vụ như `risk=LOW` chỉ vì không có `RiskEvent`. “Không có kết quả đánh giá” khác với “đã đánh giá và rủi ro thấp”.

### 5.2. Biểu diễn dữ liệu thiếu

Có thể biểu diễn output bằng:

```json
{
  "orderId": "B51",
  "price": {
    "amountMinor": 12000,
    "currency": "VND"
  },
  "risk": null,
  "matchStatus": "UNMATCHED_RIGHT"
}
```

`risk: null` chỉ là một cách biểu diễn. Cần phân biệt:

- Không có bản ghi risk đối ứng.
- Có bản ghi risk nhưng field bên trong là null.
- Có bản ghi risk với giá trị "UNKNOWN".
- Không thể xác định vì join đã timeout.
- Bản ghi bị từ chối do schema sai.

Nếu các trạng thái này khác nhau về nghiệp vụ, hãy dùng `matchStatus` hoặc kiểu kết quả tường minh thay vì dồn tất cả vào một giá trị null.

## 6. Anti-join và semi-join: tìm bản ghi thiếu hoặc có đối ứng

Hai phép biến đổi liên quan giúp xử lý unmatched mà không nhất thiết ghép toàn bộ payload:

- **Left anti-join:** phát các bản ghi bên trái không có đối ứng bên phải.
- **Right anti-join:** phát các bản ghi bên phải không có đối ứng bên trái.
- **Semi-join:** phát bản ghi bên trái nếu tồn tại ít nhất một đối ứng bên phải, nhưng không nhân bản bản ghi trái theo số lượng đối ứng.

Với ví dụ:

| Phép biến đổi | Output orderId |
| --- | --- |
| Left semi-join (Price có Risk) | A42, C63 |
| Left anti-join (Price chưa có Risk) | B51 |
| Right anti-join (Risk chưa có Price) | D77 |

Anti-join rất hữu ích cho đối soát: tìm đơn chưa có thanh toán, khách hàng không có hồ sơ, hoặc sự kiện không có phản hồi tương ứng. Semi-join hữu ích khi chỉ cần kiểm tra sự tồn tại, không cần ghép toàn bộ cột của hai phía.

### 6.1. Phân biệt anti-join với filter

Filter đánh giá từng bản ghi độc lập theo điều kiện có sẵn. Anti-join cần biết **có hay không có bản ghi ở một luồng khác**; nó cần trạng thái hoặc một tập khóa để tra cứu. Với stream liên tục, kết luận “không có đối ứng” cần thời điểm hoặc cửa sổ kết thúc.

## 7. Batch join và stream-stream join khác nhau thế nào?

### 7.1. Batch join trên dữ liệu hữu hạn

Với batch, cả hai tập dữ liệu đều hữu hạn và có thể đọc hết. Sau khi xây chỉ mục theo khóa, hệ thống có thể xác định chắc chắn khóa nào unmatched trong phạm vi hai tập đã đọc.

Ví dụ:
- Nạp toàn bộ bảng Price.
- Nạp toàn bộ bảng Risk.
- Join theo `orderId`.
- Phát unmatched sau khi biết phía kia không có khóa tương ứng.

Batch có thể sắp xếp hai tập rồi merge, hoặc hash join. Chọn cách nào phụ thuộc kích thước dữ liệu, bộ nhớ và phân bố khóa.

### 7.2. Stream-stream join

Trong stream, hai nguồn phát sự kiện theo thời gian. Có thể một event tới trước, event đối ứng tới sau vài giây hoặc vài phút. Một join liên tục cần giữ state để ghi nhớ các event đang chờ.

```mermaid
sequenceDiagram
    participant P as Price stream
    participant J as Join state
    participant R as Risk stream
    participant O as Output
    P->>J: Price(A42, 10:00:02)
    Note over J: Lưu Price(A42), chưa phát unmatched
    R->>J: Risk(A42, 10:00:08)
    J->>J: Ghép theo orderId và điều kiện thời gian
    J-->>O: Joined(A42)
```

Nếu phát unmatched ngay khi nhận `Price(A42)` mà chưa thấy `Risk(A42)`, ta có thể phát sai kết luận vì risk chỉ đến sau sáu giây. Do đó stream outer join thường cần **window**, **timeout**, **watermark** hoặc một điều kiện hoàn tất khác.

## 8. Event time, processing time, window và watermark

### 8.1. Hai loại thời gian

- **Event time:** thời điểm sự kiện thực sự xảy ra hoặc được nguồn ghi vào payload.
- **Processing time:** thời điểm hệ thống xử lý/nhận sự kiện.

Hai thời điểm có thể khác nhau vì mạng chậm, buffer, retry, đồng hồ lệch hoặc batch gửi muộn.

Ví dụ, một giao dịch xảy ra lúc 10:00:02 nhưng tới hệ thống lúc 10:00:40. Nếu join dùng processing time, nó có thể không ghép với risk event được xử lý lúc 10:00:10 dù hai sự kiện thuộc cùng khoảng nghiệp vụ. Nếu dùng event time, cần có quy tắc đồng hồ, watermark và late event.

### 8.2. Windowed join

Với hai luồng Price và Risk, có thể yêu cầu cùng `orderId` và thời điểm không cách nhau quá một khoảng:

\[
key(P)=key(R)\quad \land\quad |t_P-t_R|\leq \Delta
\]

Ví dụ `\Delta=5 phút`. Một Price event lúc 10:00 có thể ghép Risk event trong khoảng thời gian được định nghĩa quanh mốc đó. Khoảng này phải phản ánh quy tắc nghiệp vụ và không nên chọn tùy tiện.

Các loại window phổ biến:

| Window | Cách hoạt động | Ví dụ |
| --- | --- | --- |
| Tumbling | Các khoảng cố định, không chồng lấn | Mỗi 1 phút |
| Sliding | Các khoảng cố định có thể chồng lấn | 5 phút, cập nhật mỗi 1 phút |
| Session | Gom sự kiện theo khoảng không hoạt động | Kết thúc session sau 10 phút không có event |

Với join theo interval, cần quy định chính xác cận mở/đóng, ví dụ `t_R ∈ [t_P - 2m, t_P + 5m]`, thay vì chỉ nói “trong khoảng 5 phút”.

### 8.3. Watermark giúp biết khi nào có thể kết luận unmatched

Watermark là ước lượng tiến độ event time của một luồng: runtime coi rằng các sự kiện có thời gian trước mốc đó đã phần lớn đến, theo giả định và chính sách lateness của hệ thống. Watermark **không phải bằng chứng tuyệt đối** rằng sẽ không bao giờ có event cũ hơn.

Giả sử một Price event có `t_P` và điều kiện ghép cho phép Risk đến muộn tối đa `5 phút`. Hệ thống có thể chỉ kết luận Price unmatched khi watermark phía Risk đã vượt qua cận cuối có thể ghép (cộng chính sách allowed lateness nếu framework quy định như vậy). Nếu watermark còn trước mốc đó, Risk đối ứng vẫn có thể đến hợp lệ.

Với full outer join, cần tiến độ của **cả hai phía** để xác định unmatched trái và unmatched phải. Watermark đầu ra của nhiều engine thường bị chi phối bởi phía chậm hơn; quy tắc cụ thể phụ thuộc engine.

### 8.4. Late event và kết quả đã phát

Nếu event đến sau khi join đã phát unmatched:

- Bỏ event muộn theo chính sách.
- Gửi vào late-event channel để đối soát.
- Phát bản cập nhật/retraction nếu sink hỗ trợ kết quả có thể sửa.
- Giữ state lâu hơn để chờ muộn, đổi lại tăng bộ nhớ và độ trễ.

Nếu downstream chỉ chấp nhận append-only, việc phát unmatched rồi sau đó phát một cặp matched có thể khiến dữ liệu bị đếm hai lần. Hãy định nghĩa rõ output là **kết quả cuối cùng**, **bản cập nhật có version**, hay **event bù trừ/retraction**.

## 9. Ví dụ Java 17: full outer join trên hai tập hữu hạn

Đoạn mã sau minh họa batch full outer join theo `orderId`. Mỗi phía có thể có nhiều bản ghi cùng khóa; khi có `m` bản ghi giá và `n` bản ghi rủi ro, code phát mọi cặp phù hợp (`m × n`). Bản ghi chỉ có ở một phía được giữ với `Optional.empty()` ở phía kia.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public class FullOuterJoinExample {
    record Price(String orderId, long amountMinor, String currency) {}
    record Risk(String orderId, String level) {}

    record JoinedOrder(
        String orderId,
        Optional<Price> price,
        Optional<Risk> risk
    ) {}

    record IndexedRisk(int index, Risk value) {}

    static List<JoinedOrder> fullOuterJoin(
            List<Price> prices, List<Risk> risks) {
        Map<String, List<IndexedRisk>> risksByOrder = new HashMap<>();

        for (int i = 0; i < risks.size(); i++) {
            Risk risk = risks.get(i);
            risksByOrder
                .computeIfAbsent(risk.orderId(), ignored -> new ArrayList<>())
                .add(new IndexedRisk(i, risk));
        }

        Set<Integer> matchedRiskIndexes = new HashSet<>();
        List<JoinedOrder> result = new ArrayList<>();

        for (Price price : prices) {
            List<IndexedRisk> matches =
                risksByOrder.getOrDefault(price.orderId(), List.of());

            if (matches.isEmpty()) {
                result.add(new JoinedOrder(
                    price.orderId(), Optional.of(price), Optional.empty()
                ));
                continue;
            }

            for (IndexedRisk match : matches) {
                matchedRiskIndexes.add(match.index());
                result.add(new JoinedOrder(
                    price.orderId(),
                    Optional.of(price),
                    Optional.of(match.value())
                ));
            }
        }

        // Giữ các Risk không có bất kỳ Price nào tương ứng.
        for (int i = 0; i < risks.size(); i++) {
            if (!matchedRiskIndexes.contains(i)) {
                Risk risk = risks.get(i);
                result.add(new JoinedOrder(
                    risk.orderId(), Optional.empty(), Optional.of(risk)
                ));
            }
        }

        return result;
    }

    public static void main(String[] args) {
        List<Price> prices = List.of(
            new Price("A42", 4500, "VND"),
            new Price("B51", 12000, "VND"),
            new Price("C63", 7000, "VND")
        );

        List<Risk> risks = List.of(
            new Risk("A42", "LOW"),
            new Risk("C63", "HIGH"),
            new Risk("D77", "MEDIUM")
        );

        fullOuterJoin(prices, risks).forEach(System.out::println);
    }
}
```

Kết quả gồm bốn dòng logic:

```text
JoinedOrder[orderId=A42, price=Optional[Price[orderId=A42, amountMinor=4500, currency=VND]], risk=Optional[Risk[orderId=A42, level=LOW]]]
JoinedOrder[orderId=B51, price=Optional[Price[orderId=B51, amountMinor=12000, currency=VND]], risk=Optional.empty]
JoinedOrder[orderId=C63, price=Optional[Price[orderId=C63, amountMinor=7000, currency=VND]], risk=Optional[Risk[orderId=C63, level=HIGH]]]
JoinedOrder[orderId=D77, price=Optional.empty, risk=Optional[Risk[orderId=D77, level=MEDIUM]]]
```

Các dòng trên là cách `record` và `Optional` của Java hiển thị giá trị trong ví dụ.

**Đặc điểm và giới hạn:**

- Đây là join trên hai tập hữu hạn đã có đầy đủ trong bộ nhớ; nó không giải quyết event đến muộn trong stream.
- Độ phức tạp trung bình gần `O(P + R + J)` với hash map, trong đó `P` và `R` là số bản ghi hai phía, `J` là số kết quả được phát. Nếu nhiều bản ghi trùng khóa, `J` có thể lớn tới tích số lượng theo từng khóa.
- Mã giữ bản ghi risk unmatched theo index để không vô tình loại bỏ hai bản ghi trùng nội dung nhưng là hai record khác nhau.
- Ví dụ giả định `orderId` hợp lệ và không null. Production code cần validate key, giới hạn kích thước, schema, xử lý null và sort output nếu thứ tự ổn định là yêu cầu.
- `Optional.empty()` biểu diễn phía không có đối ứng; nó không nên bị nhầm với một bản ghi tồn tại nhưng có field nullable.

## 10. Ví dụ bất đồng bộ một-một với CompletableFuture

Khi mỗi phía cung cấp một kết quả cho một khóa đã biết, `CompletableFuture` có thể biểu diễn việc chờ và ghép hai nguồn. Ví dụ left outer join: đơn giá luôn tồn tại, kết quả rủi ro có thể vắng mặt.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class AsyncLeftJoinExample {
    record Price(String orderId, long amountMinor) {}
    record Risk(String orderId, String level) {}
    record Joined(String orderId, Price price, Optional<Risk> risk) {}

    static CompletableFuture<Price> fetchPrice(String orderId) {
        return CompletableFuture.supplyAsync(
            () -> new Price(orderId, 4500)
        );
    }

    static CompletableFuture<Optional<Risk>> fetchRisk(String orderId) {
        return CompletableFuture.supplyAsync(() -> {
            // Minh họa: không có bản ghi rủi ro cho đơn này.
            return Optional.empty();
        });
    }

    public static void main(String[] args) {
        String orderId = "B51";

        CompletableFuture<Price> priceFuture = fetchPrice(orderId);
        CompletableFuture<Optional<Risk>> riskFuture =
            fetchRisk(orderId);

        CompletableFuture<Joined> joinedFuture =
            priceFuture.thenCombine(
                riskFuture,
                (price, risk) -> {
                    if (risk.isPresent()
                            && !price.orderId().equals(
                                risk.get().orderId())) {
                        throw new IllegalArgumentException(
                            "Mismatched orderId"
                        );
                    }
                    return new Joined(orderId, price, risk);
                }
            );

        System.out.println(
            joinedFuture.orTimeout(5, TimeUnit.SECONDS).join()
        );
    }
}
```

Ví dụ thể hiện left outer join một-một: `Price` là phía trái bắt buộc, `Optional<Risk>` cho biết phía phải có hay không. `thenCombine` chỉ chạy khi **cả hai future hoàn thành thành công**. Nếu gọi dịch vụ risk thất bại, đó là lỗi chứ không phải unmatched; muốn coi lỗi tạm thời như không có dữ liệu phải có chính sách fallback được nghiệp vụ chấp thuận và quan sát riêng.

Nếu cả hai phía đều có thể không có dữ liệu, có thể dùng `CompletableFuture<Optional<Price>>` và `CompletableFuture<Optional<Risk>>` rồi ghép hai Optional. Trường hợp cả hai rỗng có thể được bỏ qua hoặc phát thành kết quả riêng tùy contract. `CompletableFuture` không tự quản lý một cửa sổ stream vô hạn, watermark hay state retention; nó phù hợp với kết quả bất đồng bộ hữu hạn.

## 11. Stream-stream join với Reactive Streams

Reactive Streams mô tả cách publisher phát phần tử theo demand, nhưng giao diện Java `Flow` **không cung cấp sẵn toán tử inner/outer join**. Một join hai nguồn cần một thành phần có hai phía nhận độc lập, state theo khóa/cửa sổ và một publisher đầu ra. Trong thực tế, các thư viện như Reactor hoặc RxJava, hoặc stream processing engine, cung cấp operator join/window với ngữ nghĩa cụ thể.

### 11.1. Kiến trúc một join operator

```mermaid
flowchart LR
    P["Publisher<Price>"] --> LP["Left subscriber"]
    R["Publisher<Risk>"] --> RP["Right subscriber"]
    LP --> S["Join state: key + time + matches"]
    RP --> S
    S --> O["Publisher<Joined>"]
    O --> D["Downstream subscriber"]
```

Thành phần join cần xử lý:

1. Nhận `onSubscribe` từ cả hai phía và quản lý demand riêng.
2. Xác thực schema, khóa và timestamp.
3. Lưu bản ghi đang chờ đối ứng theo key/window.
4. Khi có bản ghi khớp, phát kết quả theo cardinality của join.
5. Khi watermark/timeout đủ điều kiện, phát unmatched cho outer join.
6. Dọn state đã hết hạn và giải phóng bộ nhớ.
7. Khi downstream demand thấp, điều tiết hai upstream theo giới hạn buffer.
8. Xử lý cancel, error và completion độc lập từ từng phía.

Một interface `Flow.Processor<T,R>` chỉ mô tả một subscription upstream; nó không tự thể hiện hai input publisher. Muốn nối hai stream, có thể xây một component có **hai Subscriber nội bộ** dùng chung state và một publisher downstream, hoặc dùng thư viện cung cấp join operator. Không nên giả định một `Processor` đơn giản có thể thay thế đầy đủ stream-stream join.

### 11.2. Pseudocode cho interval join

Đoạn dưới đây mô tả thuật toán logic, **không phải API Java có thể biên dịch**:

```text
onPrice(price):
    validate(price)
    candidates = riskState[price.orderId]
                 where abs(risk.eventTime - price.eventTime) <= 5 minutes

    if candidates not empty:
        for each risk in candidates:
            emit Joined(price, risk)
            mark both records matched
    else:
        store price in pendingPriceState[price.orderId]

onRisk(risk):
    validate(risk)
    candidates = priceState[risk.orderId]
                 where abs(price.eventTime - risk.eventTime) <= 5 minutes

    if candidates not empty:
        for each price in candidates:
            emit Joined(price, risk)
            mark both records matched
    else:
        store risk in pendingRiskState[risk.orderId]

onWatermarkAdvance():
    expire records whose matching time interval is closed
    emit unmatched records for LEFT/RIGHT/FULL OUTER policy
    remove expired state
```

Để tránh ghép một bản ghi nhiều lần ngoài ý muốn, thuật toán phải xác định cardinality: mỗi record có thể ghép với **mọi** record thỏa điều kiện, hay chỉ ghép một lần. Ví dụ trên minh họa many-to-many theo điều kiện thời gian; triển khai thực tế cần kiểm soát duplicate, state và output.

### 11.3. Backpressure của join hai nguồn

Nếu phía Price phát nhanh và phía Risk chậm, join phải giữ nhiều Price đang chờ. Nếu tiếp tục nhận không giới hạn, state tăng liên tục. Một thiết kế tốt cần:

- Giới hạn số bản ghi chờ theo key/window.
- Điều tiết demand độc lập từ hai nguồn nếu protocol hỗ trợ.
- Có giới hạn thời gian chờ và chính sách unmatched.
- Theo dõi key nóng (hot key) gây state lớn.
- Xử lý một phía hoàn tất sớm trong khi phía còn lại tiếp tục.
- Tránh upstream nhanh chiếm hết bộ nhớ và làm phía kia không thể tiến triển.

Với outer join, backpressure và thời điểm phát unmatched có liên hệ trực tiếp: chờ lâu hơn để nhận đối ứng làm tăng state; phát sớm giảm state nhưng tăng nguy cơ phải sửa kết quả nếu dữ liệu đến muộn.

## 12. Kết thúc luồng và unmatched records

Kết thúc một phía là tình huống quan trọng. Giả sử Price stream hoàn tất nhưng Risk stream vẫn tiếp tục.

- Inner join không còn phát kết quả mới cần Price từ phía đã hoàn tất.
- Left outer join (Price là trái) có thể kết luận các Price còn chờ không có Risk nếu contract bảo đảm không còn Price mới và chính sách lateness phía Risk đã đủ.
- Right outer join vẫn phải chờ Price nếu Risk tiếp tục phát.
- Full outer join phải giữ những Risk chưa ghép để xử lý khi có Price về sau, và chỉ kết luận unmatched khi phía đối ứng đã hoàn tất hoặc watermark/timeout cho phép.

**Completion signal** và **watermark** không đồng nghĩa. Completion cho biết nguồn sẽ không phát thêm dữ liệu theo subscription đó; watermark cho biết tiến độ event time và có thể vẫn cho phép event muộn theo chính sách.

Nếu nguồn không bao giờ hoàn tất, outer join streaming cần window/TTL/timeout hoặc một cơ chế dọn state khác. Không thể giữ mọi unmatched record vô thời hạn trong bộ nhớ.

### 12.1. Phân loại trạng thái unmatched

| Trạng thái | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| Pending | Chưa có đối ứng nhưng cửa sổ còn mở | Tiếp tục chờ |
| Final unmatched | Cửa sổ đóng hoặc phía kia hoàn tất | Phát unmatched theo contract |
| Late match | Đối ứng tới sau khi kết luận | Late channel, update/retraction hoặc bỏ theo chính sách |
| Invalid key | Không thể xác định quan hệ tương quan | Error/quarantine |
| Duplicate | Bản ghi lặp theo event identity | Deduplicate hoặc xử lý idempotent |
| Timed out | Quá hạn chờ đối ứng | Phát trạng thái timeout riêng, không giả thành match |

Một event bị timeout không nhất thiết giống event “không tồn tại”. Nếu cần đối soát, hãy giữ mã nguyên nhân và thời gian chờ.

## 13. Join phân tán: partition, state và khôi phục

Trong hệ thống nhiều worker, hai luồng phải được đưa tới nơi có thể tìm thấy đối ứng của nhau. Nếu Price(A42) vào worker 1 nhưng Risk(A42) vào worker 4, một join cục bộ sẽ không ghép được.

### 13.1. Repartition theo khóa

Một chiến lược phổ biến là partition cả hai phía theo cùng `orderId`:

```mermaid
flowchart LR
    P["Price events"] --> HP["Partition by orderId"]
    R["Risk events"] --> HR["Partition by orderId"]
    HP --> W1["Join worker 1"]
    HR --> W1
    HP --> W2["Join worker 2"]
    HR --> W2
```

Cả hai luồng phải dùng **cùng hàm partition, cùng số partition và cùng quy ước chuẩn hóa key** trong một giai đoạn vận hành tương thích. Thay đổi số partition có thể chuyển key sang worker khác; cần chiến lược migration hoặc rebalancing có khôi phục state.

### 13.2. Hot key và state growth

Một `customerId` có lượng event lớn bất thường có thể tập trung tải vào một partition. Khi đó một worker giữ quá nhiều state và xử lý chậm dù tổng cluster còn tài nguyên.

Biện pháp:
- Theo dõi phân bố key và kích thước state.
- Chọn key có cardinality phù hợp với mục tiêu join.
- Dùng sub-key hoặc salting khi nghiệp vụ cho phép, sau đó tổng hợp lại.
- Giới hạn cửa sổ, TTL và số record chờ theo key.
- Cân nhắc xử lý riêng các key nóng.

Không được chia một key thành nhiều partition nếu việc đó phá vỡ yêu cầu ghép đúng hoặc thứ tự của key.

### 13.3. Checkpoint, replay và exactly-once

Worker có thể crash sau khi lưu một phía nhưng trước khi phát kết quả. Khi khôi phục, hệ thống cần phục hồi state join và offset/position của nguồn một cách nhất quán.

Cần xem xét:
- Checkpoint state của cả hai phía.
- Offset/ack đã xử lý và event đang chờ.
- Sink có transaction hoặc idempotency key không.
- Replay có phát trùng kết quả đã phát trước crash không.
- Event late có được phép sửa output đã commit không.

Một phép join đúng logic không tự bảo đảm exactly-once. Bảo đảm đó phụ thuộc protocol nguồn, checkpoint, state backend, sink và transaction boundary của engine.

## 14. Kiểm thử join và unmatched

### 14.1. Bộ trường hợp tối thiểu

| Trường hợp | Input | Inner | Left | Full |
| --- | --- | --- | --- | --- |
| Cùng một key hai phía | L(A), R(A) | A | A | A |
| Chỉ có bên trái | L(B) | Không output | B + absent | B + absent |
| Chỉ có bên phải | R(C) | Không output | Không output | absent + C |
| Nhiều bên phải cùng key | L(D), R(D1), R(D2) | 2 cặp | 2 cặp | 2 cặp |
| Nhiều cả hai phía | L(E1,E2), R(E1,E2,E3) cùng key E | 6 cặp | 6 cặp | 6 cặp |
| Key null/thiếu | L(null), R(null) | Theo contract | Theo contract | Theo contract |
| Đến trễ trong cửa sổ | L trước R | Match nếu còn state | Match nếu còn state | Match nếu còn state |
| Đến sau khi window đóng | L trước, R quá muộn | Không match | Late/unmatched policy | Late/unmatched policy |

Bảng trên giả định equality join, mọi cặp cùng key được ghép, và window chưa đóng với trường hợp đến trễ. Với `null`, nhiều hệ thống không coi null bằng null; cần xác định semantics cụ thể thay vì mặc định.

### 14.2. Các bất biến nên kiểm tra

- Inner join chỉ phát khi hai phía có cặp thỏa điều kiện.
- Left outer join giữ mọi bản ghi trái đúng số lần theo cardinality.
- Right outer join giữ mọi bản ghi phải.
- Full outer join giữ bản ghi ở cả hai phía, kể cả unmatched.
- Unmatched chỉ được phát khi quy tắc chờ/hoàn tất cho phép kết luận.
- Bản ghi trùng được xử lý đúng theo quy tắc uniqueness hoặc many-to-many.
- Không ghép chéo khóa.
- Late event, retry và replay không tạo output sai hoặc trùng ngoài hợp đồng.
- Buffer/state có giới hạn và được giải phóng khi window/TTL đóng.

### 14.3. Quan sát trong vận hành

Theo dõi:
- Số record nhận từ mỗi input.
- Số cặp matched và số record unmatched trái/phải.
- Số record đang pending theo key/window.
- Join latency và thời gian chờ unmatched.
- Số late event, duplicate, invalid key và timeout.
- Kích thước state, queue depth, watermark lag và backpressure.
- Số kết quả được cập nhật/retracted nếu hỗ trợ late correction.

Dùng `eventId`, `orderId`, `windowStart` và trace ID để truy vết. Tránh dùng `orderId` làm label metric có cardinality cao; có thể đưa vào structured log hoặc trace.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Join theo vị trí phần tử | Ghép nhầm khi hai luồng lệch thứ tự | Join theo key hoặc điều kiện tương quan |
| Nghĩ inner join giữ mọi bản ghi | Bỏ unmatched mà không nhận biết | Chọn outer/anti join hoặc metric |
| Phát unmatched ngay khi chưa thấy đối ứng | Kết luận sai với stream đến trễ | Window, timeout hoặc watermark |
| Dùng null cho mọi kiểu thiếu | Mất khác biệt absent, null, invalid, timeout | Kiểu trạng thái hoặc matchStatus riêng |
| Giả định key luôn duy nhất | Output tăng theo tích m×n | Kiểm tra uniqueness/dedup hoặc chấp nhận many-to-many |
| Dùng zip để ghép hai luồng theo khóa | Ghép theo vị trí thay vì key | Keyed join hoặc index theo khóa |
| Giữ state vô thời hạn | Bộ nhớ tăng không giới hạn | Window/TTL/completion và cleanup |
| Coi watermark là cam kết tuyệt đối | Bỏ sót late event | Allowed lateness và chính sách correction |
| Nghĩ Flow có sẵn toán tử join | Thiết kế sai abstraction | Dùng operator library hoặc hai subscriber + state |
| Ack ngay khi đã nhận event | Crash có thể làm mất hoặc lặp dữ liệu | Ack theo ranh giới xử lý/commit |
| Partition hai nguồn khác nhau | Đối ứng ở worker khác nhau | Repartition cả hai phía cùng key |
| Coi timeout là không có bản ghi | Che giấu nguyên nhân chậm/hỏng nguồn | Phân biệt timeout với final unmatched |

## 16. Bài tập tự luyện

**Bài 1 — Chọn kiểu join.** Một báo cáo cần hiển thị mọi đơn hàng, kể cả đơn chưa có thông tin vận chuyển. Luồng đơn hàng là phía chính; luồng vận chuyển có thể thiếu. Nên chọn join nào?

*Gợi ý:* Left outer join với đơn hàng ở phía trái. Mọi đơn vẫn xuất hiện; trường vận chuyển vắng mặt được biểu diễn rõ.

**Bài 2 — Tìm unmatched.** Luồng A có khóa `A, `B, `C`; luồng B có khóa `A, `C, `D`. Left anti-join A với B trả về gì? Right anti-join B với A trả về gì?

*Gợi ý:* Left anti-join trả `B`; right anti-join trả `D`.

**Bài 3 — Cardinality.** Với khóa `X` có 3 bản ghi bên trái và 4 bản ghi bên phải, equality join phát tối đa bao nhiêu cặp nếu mọi cặp đều thỏa điều kiện?

*Gợi ý:* `3 × 4 = 12` cặp. Nếu nghiệp vụ mong một kết quả, phải xác định cách chọn hoặc tổng hợp trước join.

**Bài 4 — Unmatched trong stream.** Price(A42) xảy ra lúc 10:00, Risk(A42) có thể đến muộn trong vòng 5 phút. Vì sao không phát unmatched ngay lúc 10:00?

*Gợi ý:* Vì Risk(A42) có thể đến hợp lệ sau đó. Cần chờ cửa sổ/ watermark/timeout đóng theo quy tắc event time.

**Bài 5 — CompletableFuture.** Một đơn giá luôn có, risk lookup trả `CompletableFuture<Optional<Risk>>`. Vì sao `thenCombine` với future giá phù hợp cho left outer join một-một?

*Gợi ý:* Vì cần cả hai tác vụ tra cứu hoàn thành, nhưng giá là bắt buộc còn risk có thể vắng mặt qua `Optional.empty()`. Lỗi future vẫn phải phân biệt với absence.

**Bài 6 — Flow.** Tại sao không nên dùng một `Flow.Processor<Price, Joined>` đơn giản để nhận cả Price và Risk?

*Gợi ý:* `Processor` chuẩn hóa một subscription upstream. Join hai nguồn cần hai subscriber đầu vào dùng chung state hoặc operator chuyên biệt.

**Bài 7 — Late event.** Full outer join đã phát Price(A42) là unmatched; 30 giây sau Risk(A42) mới đến. Hãy nêu hai chính sách khả thi.

*Gợi ý:* Gửi late event vào kênh đối soát và giữ output unmatched; hoặc phát bản cập nhật/retraction nếu downstream hỗ trợ. Chính sách nào cũng phải tránh đếm trùng và ghi rõ thời hạn lateness.

## Kết luận

**Inner join** chỉ phát các cặp có đối ứng; **left/right outer join** giữ mọi bản ghi của một phía; **full outer join** giữ bản ghi của cả hai phía, kể cả khi chưa tìm thấy đối ứng. Anti-join giúp xác định bản ghi thiếu, còn semi-join chỉ kiểm tra sự tồn tại mà không nhân bản payload.

Trong dữ liệu hữu hạn, có thể xác định unmatched sau khi đọc đủ hai tập. Trong stream liên tục, “chưa thấy đối ứng” chỉ là trạng thái tạm thời cho tới khi cửa sổ, watermark, timeout hoặc completion cho phép kết luận. Khi xây dựng pipeline bằng `CompletableFuture` hay Reactive Streams, hãy xác định rõ khóa, cardinality, event time, state retention, late event, backpressure, ack và khả năng replay. Những hợp đồng đó giúp phép ghép luồng giữ đúng quan hệ dữ liệu ngay cả khi hai nguồn đến lệch thời gian hoặc có lỗi.
