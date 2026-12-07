# Tái sử dụng mô hình đồ thị giữa batch và streaming

## 1. Một đồ thị xử lý có thể phục vụ cả dữ liệu lô và dữ liệu liên tục

Trong **Dataflow Programming**, chương trình được mô tả bằng một đồ thị gồm nguồn dữ liệu, các phép biến đổi và đích nhận kết quả. Đồ thị thể hiện dữ liệu đi qua những bước nào và bước nào phụ thuộc vào bước nào. Cùng một logic nghiệp vụ có thể cần chạy trên hai kiểu dữ liệu:

- **Batch processing (xử lý theo lô):** đầu vào là một tập dữ liệu hữu hạn đã có hoặc được xác định trong một lần chạy. Hệ thống xử lý tập đó rồi kết thúc.
- **Stream processing (xử lý luồng):** đầu vào là chuỗi sự kiện đến theo thời gian, có thể tiếp tục vô hạn. Hệ thống xử lý từng phần hoặc từng cửa sổ khi dữ liệu đến.

Ví dụ, một hệ thống bán hàng cần tính doanh thu theo khách hàng. Ban ngày, nó cập nhật tổng doanh thu khi đơn hàng mới xuất hiện. Cuối ngày, nó chạy lại toàn bộ dữ liệu để đối soát hoặc sửa kết quả của những sự kiện đến muộn. Hai công việc có thể dùng chung quy tắc xác thực, chuẩn hóa, trích xuất khóa và phép cộng doanh thu; nhưng cách tổ chức thời gian, trạng thái và hoàn tất sẽ khác nhau.

```mermaid
flowchart LR
    S1["Batch source<br/>tập hữu hạn"] --> G["Graph logic dùng chung"]
    S2["Stream source<br/>sự kiện liên tục"] --> G
    G --> B["Batch runner"]
    G --> R["Streaming runner"]
    B --> O1["Kết quả batch"]
    R --> O2["Kết quả cập nhật liên tục"]
```

Ý tưởng **tái sử dụng đồ thị** là giữ chung những quy tắc xử lý và quan hệ phụ thuộc có cùng ý nghĩa, rồi cung cấp cách thực thi phù hợp với đặc tính của từng nguồn. Nó không có nghĩa chỉ cần đổi tên một nguồn batch thành stream là toàn bộ hành vi tương đương.

Để tái sử dụng an toàn, phải xác định phần nào là logic dữ liệu thuần, phần nào phụ thuộc vào thời gian, state, trigger, checkpoint, retry và sink. Những khác biệt này quyết định liệu kết quả batch và streaming có thể so sánh trực tiếp hay không.

## 2. Bounded và unbounded data

Một cách phân biệt nền tảng là **tập dữ liệu có giới hạn** hay **không có điểm kết thúc được biết trước**.

| Đặc điểm | Batch / bounded | Streaming / unbounded |
| --- | --- | --- |
| Phạm vi đầu vào | Một tập hữu hạn, có thể biết kích thước hoặc điểm kết thúc. | Sự kiện tiếp tục đến; không thể chờ toàn bộ nguồn kết thúc. |
| Thời điểm chạy | Thường xử lý sau khi dữ liệu đã được thu thập hoặc theo lịch. | Xử lý khi dữ liệu đến, liên tục hoặc theo micro-batch. |
| Hoàn tất | Có thể kết thúc khi đọc hết tập đầu vào. | Thường chỉ kết thúc khi bị dừng, nguồn đóng hoặc job được drain. |
| Tổng hợp toàn cục | Có thể đợi hết input rồi tính một kết quả cuối. | Phải dùng state/window/trigger hoặc một điều kiện kết thúc nghiệp vụ. |
| Thời gian | Có thể dùng event timestamp để phân tích lịch sử. | Phải xử lý event time, processing time, watermark và dữ liệu đến trễ. |
| Phục hồi | Có thể chạy lại cả tập hoặc partition. | Thường cần checkpoint, offset, state recovery và replay. |
| Tài nguyên | Có thể lập kế hoạch theo tổng dữ liệu, nhưng vẫn cần giới hạn bộ nhớ. | Cần state hữu hạn, queue có giới hạn và chính sách retention. |

Một tập batch cũng có thể được đọc thành nhiều chunk hoặc nhiều partition; điều đó không biến nó thành một stream vô hạn. Ngược lại, một streaming engine có thể thực thi theo micro-batch, nhưng nguồn logic vẫn có thể là unbounded.

### 2.1. Batch có thể được xem như stream hữu hạn

Về mặt mô hình, một tập dữ liệu hữu hạn có thể được biểu diễn như một chuỗi phần tử kết thúc bằng tín hiệu hoàn tất. Điều này cho phép tái sử dụng các phép biến đổi theo từng phần tử như:

- Parse record.
- Validate schema.
- Chuẩn hóa trường.
- Enrich bằng dữ liệu tham chiếu.
- Trích xuất khóa.
- Tính giá trị dẫn xuất.

Những phép biến đổi này có thể có cùng ngữ nghĩa trên batch và stream nếu chúng là hàm xác định, không phụ thuộc thứ tự ngoài hợp đồng và không thay đổi state dùng chung.

### 2.2. Streaming không phải batch chạy mãi

Một stream có thể chứa dữ liệu đến trễ, trùng lặp, sai thứ tự hoặc thay đổi tốc độ. Nó cũng có thể không bao giờ hoàn tất. Vì vậy, phép tính như “tổng doanh thu của toàn bộ stream” không thể chờ tới cuối nguồn để trả kết quả nếu nguồn không có điểm kết thúc.

Streaming thường cần trả lời câu hỏi cụ thể hơn: “Tổng doanh thu của mỗi khách hàng trong từng giờ là bao nhiêu, tính theo event time, và chấp nhận dữ liệu đến trễ tối đa bao lâu?”. Câu hỏi này bổ sung cửa sổ thời gian, watermark và chính sách late event vào đồ thị.

## 3. Phần nào của graph nên được dùng chung?

Một graph có thể chia thành ba lớp logic:

1. **Domain transformations:** quy tắc nghiệp vụ độc lập với runtime, ví dụ parse, validate, normalize, tính thuế, chuyển đổi đơn vị.
2. **Execution semantics:** cách nhóm dữ liệu, xác định thời gian, quản lý state, window, trigger, ordering, retry và backpressure.
3. **I/O adapters:** đọc file hoặc broker, ghi database hoặc object storage, quản lý offset và checkpoint.

```mermaid
flowchart TB
    subgraph sources["Nguồn dữ liệu"]
        BF["File / table"]
        ST["Broker / event source"]
    end
    subgraph shared["Logic dùng chung"]
        P["Parse + validate"]
        N["Normalize + enrich"]
        K["Key selector"]
        A["Business aggregate function"]
    end
    subgraph runtime["Execution semantics"]
        BR["Batch grouping / finalization"]
        SR["Window / watermark / trigger / state"]
    end
    subgraph sinks["Đích"]
        BO["Batch table / file"]
        SO["Streaming sink / serving store"]
    end
    BF --> P
    ST --> P
    P --> N --> K --> A
    A --> BR --> BO
    A --> SR --> SO
```

**Có thể dùng chung:**

- Kiểu dữ liệu sự kiện và schema.
- Quy tắc parse/validate/normalize.
- Hàm tạo business key.
- Hàm cập nhật aggregate từ một sự kiện.
- Quy tắc kiểm tra tính hợp lệ và xử lý lỗi dữ liệu.
- Các phép tính thuần không phụ thuộc vào lịch chạy.

**Cần cấu hình hoặc triển khai theo runtime:**

- Cách đọc nguồn, partition và phân phối dữ liệu.
- Window, watermark, trigger và allowed lateness.
- State backend, checkpoint và recovery.
- Chính sách ordering, duplicate, retry và late data.
- Cách ghi kết quả: append, upsert, changelog hoặc snapshot.
- Giới hạn concurrency, queue và backpressure.

Nếu cố ép tất cả khác biệt vào một hàm xử lý duy nhất với nhiều nhánh `if (isStreaming)`, logic nghiệp vụ và logic runtime sẽ trộn lẫn. Nên dùng một hợp đồng transformation chung, rồi để runner quản lý semantics riêng.

## 4. Điều kiện để một phép biến đổi dùng chung an toàn

Một phép biến đổi dùng cho cả batch và streaming nên có các thuộc tính được xác định rõ.

### 4.1. Xác định và có thể lặp lại

Với cùng input và cùng tham số nghiệp vụ, phép biến đổi nên tạo cùng output. Ví dụ:

```java
static long lineTotalCents(int quantity, long unitPriceCents) {
    return Math.multiplyExact(quantity, unitPriceCents);
}
```

Hàm trên không đọc đồng hồ hệ thống, không truy cập biến toàn cục và không tạo side effect. Vì thế có thể chạy lại trong batch backfill hoặc stream replay mà không phụ thuộc thời điểm chạy.

Ngược lại, nếu phép biến đổi gọi `Instant.now()` bên trong, cùng một event được replay hôm sau có thể tạo output khác. Nếu cần thời gian, hãy đưa timestamp hoặc clock abstraction vào input để hợp đồng có thể kiểm soát.

### 4.2. Không sửa payload dùng chung

Một event có thể được fan-out sang nhánh lưu trữ và nhánh tổng hợp. Nếu một nhánh sửa đối tượng mutable, nhánh kia có thể quan sát dữ liệu đã thay đổi. Dùng immutable value object hoặc snapshot ở ranh giới fan-out giúp logic dùng chung dễ tái sử dụng hơn.

### 4.3. Tách phép cập nhật state khỏi nơi lưu state

Thay vì để hàm nghiệp vụ tự đọc/ghi Redis hoặc database, có thể biểu diễn phép cập nhật như:

```text
newState = update(oldState, event)
```

Runner batch có thể group các event rồi fold thành state cuối. Runner stream có thể gọi cùng hàm khi event đến và lưu state vào state backend có checkpoint. Cùng một hàm cập nhật không đồng nghĩa hai runtime có cùng cơ chế commit hoặc recovery.

### 4.4. Quy định thứ tự và tính kết hợp của phép gộp

Một số aggregate như sum/count có thể được tính partial trên nhiều partition rồi merge, nếu phép gộp có tính kết hợp và phù hợp với kiểu dữ liệu. Một số phép tính nhạy với thứ tự, ví dụ lấy “giá trị cuối cùng” mà không có sequence/timestamp rõ ràng.

Với số thực dấu phẩy động, thứ tự cộng có thể làm sai khác kết quả do làm tròn. Với tiền tệ, thường nên dùng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` với quy tắc scale/rounding xác định.

## 5. Một graph nghiệp vụ dùng chung: xử lý đơn hàng

Xét graph:

```mermaid
flowchart LR
    S["OrderEvent"] --> P["Parse"]
    P --> V["Validate"]
    V --> N["Normalize"]
    N --> K["Key by customerId"]
    K --> A["Update revenue aggregate"]
    A --> O["Output"]
```

Graph mô tả các bước nghiệp vụ giống nhau cho hai chế độ:

- Batch: đọc toàn bộ đơn hàng trong ngày, xử lý, group theo `customerId`, tạo tổng doanh thu cuối ngày.
- Streaming: nhận từng `OrderEvent`, cập nhật aggregate theo `customerId` và cửa sổ thời gian, phát kết quả theo trigger.

Điều khác nhau không nằm ở phép tính `amount × quantity`, mà ở câu hỏi **khi nào aggregate được coi là hoàn chỉnh** và **kết quả có được phép thay đổi sau khi đã phát hay không**.

## 6. Window: chuyển stream vô hạn thành các tập hữu hạn

Để tổng hợp một stream không có điểm kết thúc, ta thường chia dữ liệu thành **cửa sổ (window)**. Mỗi window là một tập con hữu hạn theo một quy tắc thời gian hoặc số lượng.

### 6.1. Tumbling window

Các cửa sổ có kích thước cố định, không chồng lấn:

```mermaid
flowchart LR
    subgraph W1["10:00–10:05"]
        A["e1"] --- B["e2"]
    end
    subgraph W2["10:05–10:10"]
        C["e3"] --- D["e4"]
    end
    subgraph W3["10:10–10:15"]
        E["e5"]
    end
```

Ví dụ: tổng doanh thu mỗi 5 phút. Mỗi event thuộc một cửa sổ dựa trên timestamp được chọn. Tumbling window phù hợp cho báo cáo theo giờ/ngày và metric theo chu kỳ.

### 6.2. Sliding window

Cửa sổ có kích thước `W` và trượt theo bước `S`, với `S < W` nên các cửa sổ chồng lấn:

```text
Window size = 10 phút
Slide       =  5 phút

10:00–10:10
10:05–10:15
10:10–10:20
```

Một event có thể thuộc nhiều cửa sổ. Sliding window hữu ích cho “tổng 10 phút gần nhất, cập nhật mỗi 5 phút”, nhưng cần tính chi phí state và số lần một event được xử lý.

### 6.3. Session window

Session window nhóm các sự kiện của một khóa nếu khoảng cách giữa các sự kiện không vượt quá một khoảng inactivity gap. Nếu một người dùng ngừng hoạt động đủ lâu, session kết thúc; sự kiện mới sau đó bắt đầu session mới.

```mermaid
flowchart LR
    A["event"] --> B["event"]
    B --> C["gap nhỏ"]
    C --> D["event"]
    D --> E["gap lớn"]
    E --> F["session mới"]
```

Session window phù hợp cho phân tích phiên truy cập, phiên chơi game hoặc chuỗi thao tác người dùng. Một sự kiện đến trễ có thể nối hai session trước đó; runtime cần hỗ trợ merge window và cập nhật kết quả tương ứng nếu nghiệp vụ yêu cầu.

## 7. Event time và processing time

Batch và streaming có thể cùng đọc một trường timestamp, nhưng cần thống nhất timestamp đó mang ý nghĩa gì.

- **Event time:** thời điểm sự kiện xảy ra trong thế giới nghiệp vụ, được ghi trong event.
- **Processing time:** thời điểm hệ thống xử lý event.
- **Ingestion time:** thời điểm hệ thống tiếp nhận event tại nguồn hoặc broker.

Ví dụ một cảm biến ghi nhận nhiệt độ lúc 10:00 nhưng mất kết nối, tới 10:07 mới gửi dữ liệu. Event time là 10:00; processing time là 10:07. Nếu tính trung bình theo processing time, event rơi vào cửa sổ 10:05–10:10. Nếu tính theo event time, nó thuộc cửa sổ 10:00–10:05.

```mermaid
sequenceDiagram
    participant D as Device
    participant B as Broker
    participant P as Processor
    D->>B: Event timestamp=10:00
    Note over D,B: Mạng gián đoạn
    B->>P: Event arrives=10:07
    Note over P: Event time 10:00; processing time 10:07
```

Nếu batch và stream dùng timestamp khác nhau, cùng một dữ liệu có thể rơi vào các window khác nhau và tạo kết quả khác. Để đối soát, cần thống nhất:

- Trường timestamp nguồn được dùng.
- Timezone và cách chuẩn hóa UTC.
- Cách xử lý timestamp thiếu hoặc sai.
- Quy tắc cửa sổ, boundary và độ chính xác.
- Chính sách sự kiện đến trễ.

## 8. Watermark, trigger và dữ liệu đến trễ

Một stream không thể biết chắc rằng “không còn event nào thuộc cửa sổ 10:00–10:05” chỉ bằng đồng hồ hiện tại. Event cũ có thể đến muộn. **Watermark** là ước lượng tiến độ event time mà hệ thống tin rằng các event sớm hơn mốc đó sẽ không còn đến, theo giả định và chính sách của nguồn/runtime.

Ví dụ, watermark tại 10:06 có thể cho phép hệ thống xem cửa sổ 10:00–10:05 đã đủ điều kiện phát kết quả chính. Watermark không phải cam kết tuyệt đối rằng không có event cũ hơn; late event vẫn có thể xuất hiện.

### 8.1. Trigger

**Trigger** quyết định khi nào phát kết quả của window:

- Trigger theo watermark: phát khi watermark vượt cuối cửa sổ.
- Early trigger: phát kết quả tạm thời trước khi cửa sổ được xem là hoàn tất.
- Late trigger: phát cập nhật khi event đến sau watermark nhưng còn trong allowed lateness.
- Trigger theo số phần tử hoặc thời gian processing time: phát định kỳ khi có đủ dữ liệu hoặc đến mốc thời gian.

### 8.2. Allowed lateness

**Allowed lateness** quy định một cửa sổ tiếp tục giữ state bao lâu sau khi watermark vượt cuối cửa sổ để nhận event trễ. Hết thời hạn, event quá muộn có thể bị drop, gửi side output hoặc xử lý theo một nhánh sửa sai riêng.

```mermaid
flowchart LR
    E["Event time trong window"] --> W["Watermark vượt end"]
    W --> T["Phát kết quả chính"]
    T --> L["Giữ state trong allowed lateness"]
    L -->|"Late event đến"| U["Cập nhật / phát kết quả sửa"]
    L -->|"Hết hạn"| C["Đóng và thu hồi state"]
```

Batch thường có thể đọc hết tập dữ liệu lịch sử trước khi tính kết quả cuối. Streaming cần watermark/trigger để quyết định khi nào phát kết quả tạm và khi nào thu hồi state. Nếu batch dùng event time, cùng quy tắc window và aggregation, nó có thể tái tính kết quả cuối sau khi đã có đủ dữ liệu đến trễ.

## 9. State: batch fold và streaming keyed state

Nhiều phép tính không chỉ xử lý một event mà cần nhớ kết quả trước đó. Ví dụ tổng doanh thu theo khách hàng cần state:

```text
state[customerId] = {
  orderCount,
  totalRevenueCents
}
```

Batch có thể group dữ liệu theo khóa rồi fold từ state ban đầu đến state cuối. Streaming có thể giữ state cho từng key, cập nhật mỗi khi event đến.

| Khía cạnh | Batch | Streaming |
| --- | --- | --- |
| Vòng đời state | Thường trong một job hoặc partition; kết thúc khi job hoàn thành. | Tồn tại qua nhiều event và có thể qua nhiều lần checkpoint/restart. |
| Cập nhật | Fold/reduce trên tập dữ liệu hữu hạn. | Incremental update theo event hoặc micro-batch. |
| Dọn state | Có thể giải phóng sau khi job kết thúc. | Cần TTL, window expiration hoặc quy tắc cleanup. |
| Phục hồi | Chạy lại partition/job từ input. | Khôi phục state và source offset nhất quán. |
| Trùng lặp | Có thể deduplicate trong tập dữ liệu. | Cần event ID, idempotency hoặc semantics của source/runtime. |

### 9.1. Cùng một hàm cập nhật state

Có thể tách logic thành hàm:

```java
record RevenueState(long orderCount, long totalCents) {}
record OrderEvent(String eventId, String customerId, long amountCents) {}

static RevenueState addOrder(
        RevenueState oldState, OrderEvent event) {
    return new RevenueState(
            Math.addExact(oldState.orderCount(), 1),
            Math.addExact(oldState.totalCents(), event.amountCents()));
}
```

Batch có thể gọi hàm này trong vòng `reduce`/`fold`. Streaming gọi cùng hàm khi event hợp lệ tới state owner của `customerId`. Hàm cập nhật giống nhau, nhưng runner phải bảo đảm mỗi event được áp dụng đúng số lần theo semantics của nguồn và checkpoint.

### 9.2. TTL và state không được tăng vô hạn

Nếu mỗi khách hàng từng xuất hiện đều được giữ state mãi mãi, số key có thể tăng không giới hạn. Streaming cần quy tắc xóa state: TTL theo thời gian không hoạt động, window kết thúc, retention theo nghiệp vụ hoặc snapshot xuống storage. Việc xóa state phải cân nhắc event đến trễ và khả năng replay.

## 10. Output semantics: append, upsert và changelog

Batch thường tạo một kết quả cuối cho mỗi khóa hoặc window. Streaming có thể phát nhiều lần cập nhật cho cùng một khóa/window.

Ví dụ tổng doanh thu một cửa sổ:

```text
10:00: event +100  -> total=100
10:01: event +50   -> total=150
10:03: late event +20 -> total=170
```

Nếu sink chỉ append mọi kết quả, downstream có thể thấy ba dòng `100`, `150`, `170` và phải biết dòng nào là phiên bản mới nhất. Nếu sink dùng upsert theo `(customerId, windowStart)`, kết quả mới có thể ghi đè snapshot cũ. Nếu cần audit, có thể dùng changelog với version/sequence.

| Output mode | Ý nghĩa | Phù hợp |
| --- | --- | --- |
| **Append** | Chỉ thêm bản ghi mới; không sửa kết quả đã phát. | Event không cần cập nhật hoặc window chỉ phát sau khi đóng. |
| **Upsert** | Ghi mới hoặc thay thế theo khóa định danh. | Bảng trạng thái hiện tại, aggregate có late update. |
| **Changelog** | Phát các thay đổi thêm/sửa/xóa có thứ tự/version. | Hệ thống downstream cần đồng bộ trạng thái liên tục. |
| **Snapshot** | Ghi toàn bộ trạng thái tại một thời điểm. | Đối soát, checkpoint hoặc phục vụ đọc. |

Muốn batch và stream cho kết quả tương đương, phải so sánh cùng **khóa output, window, event-time policy, deduplication và quy tắc chọn phiên bản**. Chỉ so sánh số dòng hoặc tổng toàn cục có thể che giấu khác biệt.

## 11. Replay, backfill và đối soát batch/stream

Một lợi ích lớn của việc dùng chung logic là khả năng chạy lại dữ liệu lịch sử:

- **Replay:** phát lại event từ offset hoặc log để khôi phục hoặc kiểm tra pipeline.
- **Backfill:** xử lý dữ liệu lịch sử để tạo kết quả cho một khoảng thời gian hoặc một tập partition.
- **Reconciliation:** so sánh kết quả streaming với phép tính batch chuẩn để tìm sai lệch.

```mermaid
flowchart TB
    log["Event log / immutable source"] --> live["Streaming graph"]
    log --> backfill["Batch graph"]
    live --> current["Serving state"]
    backfill --> expected["Recomputed result"]
    current --> compare["Reconciliation"]
    expected --> compare
    compare --> repair["Repair / alert"]
```

Để replay an toàn:

1. Event có ID ổn định hoặc có cách deduplicate.
2. Schema/version được quản lý để event cũ vẫn đọc được.
3. Logic nghiệp vụ có phiên bản hoặc tham số rõ ràng.
4. Side effect có idempotency hoặc được cô lập khỏi bước tính toán.
5. Offset/checkpoint và state được khôi phục nhất quán.
6. Output có khóa và version để tránh kết quả cũ ghi đè kết quả mới.

### 11.1. Batch là nguồn đối soát, không mặc nhiên là chân lý

Batch chỉ là kết quả chuẩn khi nó sử dụng đúng dữ liệu, schema, timestamp, quy tắc loại trùng và phiên bản logic được chọn. Nếu batch bỏ qua late event hoặc dùng timezone khác, kết quả batch cũng có thể sai so với yêu cầu.

Nên lưu metadata cho mỗi lần chạy: thời điểm cắt dữ liệu, source offsets hoặc snapshot ID, schema version, code/config version, event-time range và quy tắc deduplication. Điều này giúp giải thích vì sao hai lần backfill cho cùng khoảng thời gian có thể khác nhau.

## 12. Exactly-once và side effect

Một graph có thể có cùng phép biến đổi nhưng cách thực thi và ghi kết quả khác nhau:

- Batch job có thể chạy lại partition sau lỗi.
- Streaming job có thể replay event từ checkpoint gần nhất.
- Sink có thể nhận lại một bản ghi nếu lỗi xảy ra sau khi ghi nhưng trước khi checkpoint được commit.

**Exactly-once processing** là một cam kết của runtime trong phạm vi source, state và sink mà nó hỗ trợ. Nó không tự biến mọi lời gọi HTTP, gửi email hoặc thanh toán thành exactly-once.

Các biện pháp thường dùng:

- Dùng event ID và idempotency key ổn định.
- Dùng upsert theo business key và event version.
- Ghi output cùng checkpoint/offset trong transaction nếu nền tảng hỗ trợ.
- Tách phép tính thuần khỏi side effect.
- Có cơ chế outbox/inbox hoặc deduplication tại sink khi cần.

Nếu một event được áp dụng hai lần vào phép cộng doanh thu, tổng sẽ tăng gấp đôi. Có thể dùng event ID đã xử lý để loại trùng hoặc dùng transaction/semantics đảm bảo event chỉ được áp dụng một lần trong phạm vi đã xác định.

## 13. Ví dụ Java 17: dùng chung logic cho batch và stream

Ví dụ sau tách **hàm nghiệp vụ** khỏi cách chạy. Cùng một `normalize` và `addOrder` được gọi trong batch fold và trong một hàm cập nhật state cho từng event streaming.

Mã Java 17+, lưu thành `SharedBatchStreamLogic.java`:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class SharedBatchStreamLogic {
    record RawOrder(
            String eventId, String customerId, long amountCents) {}

    record OrderEvent(
            String eventId, String customerId, long amountCents) {}

    record RevenueState(long orderCount, long totalCents) {
        static RevenueState empty() {
            return new RevenueState(0, 0);
        }
    }

    // Transformation thuần: batch và stream dùng chung.
    static OrderEvent normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");
        Objects.requireNonNull(raw.eventId(), "eventId");
        Objects.requireNonNull(raw.customerId(), "customerId");
        if (raw.eventId().isBlank() || raw.customerId().isBlank()
                || raw.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        return new OrderEvent(
                raw.eventId(), raw.customerId(), raw.amountCents());
    }

    // Aggregate update thuần: không truy cập storage hay clock.
    static RevenueState addOrder(
            RevenueState oldState, OrderEvent event) {
        return new RevenueState(
                Math.addExact(oldState.orderCount(), 1),
                Math.addExact(oldState.totalCents(), event.amountCents()));
    }

    // Runner batch: xử lý tập hữu hạn rồi trả snapshot cuối theo key.
    static Map<String, RevenueState> runBatch(List<RawOrder> input) {
        Map<String, RevenueState> state = new HashMap<>();
        for (RawOrder raw : input) {
            OrderEvent event = normalize(raw);
            state.compute(
                    event.customerId(),
                    (key, old) -> addOrder(
                            old == null ? RevenueState.empty() : old, event));
        }
        return Map.copyOf(state);
    }

    // Runner stream: cập nhật state của một key cho mỗi event đến.
    // Runtime thực tế phải bảo đảm key ownership, ordering, checkpoint
    // và deduplication theo eventId.
    static RevenueState applyStreamingEvent(
            RevenueState oldState, RawOrder raw) {
        return addOrder(oldState, normalize(raw));
    }

    public static void main(String[] args) {
        List<RawOrder> orders = List.of(
                new RawOrder("e1", "C-1", 1000),
                new RawOrder("e2", "C-2", 2500),
                new RawOrder("e3", "C-1", 500));

        Map<String, RevenueState> batch = runBatch(orders);
        System.out.println("batch=" + new TreeMap<>(batch));

        RevenueState streamState = RevenueState.empty();
        streamState = applyStreamingEvent(streamState, orders.get(0));
        streamState = applyStreamingEvent(streamState, orders.get(2));
        System.out.println("stream C-1=" + streamState);
    }
}
```

Kết quả minh họa:

```text
batch={C-1=RevenueState[orderCount=2, totalCents=1500], C-2=RevenueState[orderCount=1, totalCents=2500]}
stream C-1=RevenueState[orderCount=2, totalCents=1500]
```

Ở đây, batch xử lý cả ba đơn và tạo snapshot cho hai khách hàng. Phần streaming minh họa hai event của khách hàng C-1 đến theo thời gian và cập nhật state dần. Hai cách chạy dùng chung quy tắc chuẩn hóa và cập nhật aggregate.

**Giới hạn của ví dụ:** `applyStreamingEvent` chỉ là hàm cập nhật state, không phải một streaming engine. Nó chưa xử lý event trùng, window, watermark, state backend, concurrent update hay checkpoint. Trong production, runtime phải định tuyến cùng `customerId` tới state owner, xác định thứ tự event, và bảo đảm event replay không làm cộng trùng.

## 14. Ví dụ operator trên một stream framework

Một thư viện như Apache Beam, Flink hoặc Kafka Streams cung cấp API để định nghĩa graph và execution semantics. Tên API và cấu hình khác nhau, nhưng cách tổ chức thường gồm:

```text
source
  -> parse
  -> validate
  -> normalize
  -> keyBy(customerId)
  -> window(eventTime)
  -> aggregate(addOrder)
  -> sink
```

Một graph có thể được cấu hình với nguồn bounded cho batch hoặc nguồn unbounded cho streaming. Các bước parse/validate/normalize/aggregate có thể dùng chung nếu framework cho phép cùng kiểu transformation. Phần window và trigger thường được cấu hình theo chế độ chạy.

Ví dụ giả mã mang tính khái niệm:

```java
// Pseudocode: tên API cụ thể phụ thuộc framework.
PipelineGraph graph = source
    .map(this::parse)
    .filter(this::isValid)
    .map(this::normalize)
    .keyBy(OrderEvent::customerId)
    .aggregate(this::addOrder);

// Batch runner: input bounded, finalize sau khi đọc hết.
runBatch(graph, boundedSource, batchSink);

// Streaming runner: input unbounded, thêm window/time/trigger.
runStream(
    graph,
    unboundedSource,
    eventTimeWindows,
    watermarkPolicy,
    lateDataPolicy,
    streamingSink);
```

Đây là **giả mã kiến trúc**, không phải API Java có thể biên dịch trực tiếp. Khi dùng framework cụ thể, cần kiểm tra liệu graph/transform có thể tái sử dụng nguyên trạng hay phải tạo hai pipeline graph có cùng function object nhưng cấu hình window/source/sink khác nhau.

## 15. Các khác biệt cần kiểm soát khi chuyển batch sang streaming

| Khía cạnh | Câu hỏi cần trả lời |
| --- | --- |
| Schema | Batch và stream dùng cùng schema/version hay cần migration? |
| Ordering | Có cần thứ tự theo key, sequence hoặc event time không? |
| Time semantics | Dùng event time, processing time hay ingestion time? |
| Window | Tổng hợp toàn tập hay theo tumbling/sliding/session window? |
| Late data | Event đến trễ được cập nhật, gửi side output hay loại bỏ? |
| State | Key state tồn tại bao lâu và được phục hồi thế nào? |
| Deduplication | Event ID nào xác định bản ghi trùng? |
| Trigger | Khi nào phát kết quả tạm và kết quả cuối? |
| Sink | Append, upsert, changelog hay snapshot? |
| Delivery | At-most-once, at-least-once hay exactly-once trong phạm vi nào? |
| Backpressure | Khi nguồn nhanh hơn sink, demand/queue/overflow được xử lý ra sao? |
| Replay | Có thể chạy lại cùng dữ liệu và cùng logic version không? |

Không nên mặc định rằng batch và stream phải cho output giống nhau ở mọi thời điểm. Một stream có thể phát kết quả tạm trước khi event đến trễ; batch chạy sau khi đã có toàn bộ dữ liệu có thể tính ra kết quả cuối khác. Điều cần so sánh là kết quả sau khi áp dụng cùng event-time window, late-data policy và điểm cắt dữ liệu.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng cùng graph nhưng không định nghĩa window cho stream | Aggregate toàn cục giữ state vô hạn hoặc không bao giờ hoàn tất. | Định nghĩa window, trigger hoặc state retention. |
| Dùng processing time trong stream nhưng event time trong batch | Cùng event rơi vào các khoảng khác nhau. | Thống nhất timestamp và semantics. |
| Coi watermark là cam kết không có late event | Event cũ đến sau bị xử lý sai hoặc bị bỏ ngoài dự kiến. | Định nghĩa allowed lateness và late-data path. |
| Hàm dùng chung đọc đồng hồ hoặc state global | Replay tạo kết quả khác hoặc các activation tranh chấp. | Đưa thời gian/state thành input tường minh. |
| Batch và stream dùng quy tắc dedup khác nhau | Tổng hợp lệch nhau do duplicate. | Dùng event ID và chính sách dedup chung. |
| Stream phát update nhưng sink chỉ append mà không có version | Downstream không biết snapshot nào mới nhất. | Dùng upsert/changelog hoặc phát final-only. |
| Giả định checkpoint làm side effect bên ngoài exactly-once | API ngoài có thể nhận lệnh lặp khi retry. | Idempotency key, transaction hoặc outbox/inbox. |
| Không giới hạn keyed state | State tăng theo số key và thời gian. | TTL, window expiration, cleanup và capacity limit. |
| Chỉ kiểm tra batch output | Không phát hiện late event, trigger và recovery sai trong stream. | Kiểm thử streaming với clock, watermark và restart giả lập. |

## 17. Quy trình tái sử dụng graph

### Bước 1 — Viết hợp đồng dữ liệu chung

Định nghĩa schema event, key, timestamp, event ID, version và validation. Bảo đảm batch và stream hiểu cùng ý nghĩa trường dữ liệu.

### Bước 2 — Tách domain transformation

Đưa parse/normalize/business calculation vào các hàm xác định, không side effect. Dùng immutable input/output để các nhánh có thể chia sẻ dữ liệu an toàn.

### Bước 3 — Xác định state và aggregate

Viết hàm cập nhật state riêng khỏi storage. Kiểm tra phép gộp có kết hợp, giao hoán hoặc nhạy thứ tự; chọn kiểu số và quy tắc rounding phù hợp.

### Bước 4 — Chọn semantics batch

Xác định snapshot đầu vào, partition, cách xử lý lỗi, group/reduce và thời điểm finalize. Nếu cần so sánh với stream, chọn event-time windows giống nhau.

### Bước 5 — Chọn semantics streaming

Xác định key ownership, window, watermark, trigger, allowed lateness, TTL, checkpoint, backpressure và sink output mode.

### Bước 6 — Định nghĩa replay và đối soát

Giữ event ID, schema version, logic version và nguồn dữ liệu có thể replay. Chọn khóa output và idempotency để backfill không ghi đè kết quả mới hơn.

### Bước 7 — Kiểm thử hai runner trên cùng dữ liệu

Chạy batch và stream trên cùng tập event, bao gồm dữ liệu đúng thứ tự, sai thứ tự, trùng lặp, đến trễ và dữ liệu biên. So sánh kết quả cuối theo cùng window và policy.

### Bước 8 — Đo lường và vận hành

Theo dõi throughput, latency, watermark lag, late event count, state size, checkpoint duration, queue depth, retry và output correction. Đảm bảo streaming không tích lũy state hoặc backlog vô hạn.

## 18. Bài tập tự đánh giá

**Bài A — Phần dùng chung.** Một graph gồm parse, validate, chuẩn hóa mã sản phẩm, tính thuế và ghi kết quả. Phần nào có thể dùng chung giữa batch và stream? Phần nào phụ thuộc runner?

**Gợi ý:** parse/validate/normalize/tính thuế có thể dùng chung nếu là transformation xác định. Source/sink, window, watermark, trigger, checkpoint, state và backpressure phụ thuộc chế độ thực thi.

**Bài B — Event time.** Event xảy ra lúc 09:58 nhưng tới hệ thống lúc 10:04. Cửa sổ 5 phút từ 09:55 đến 10:00 được tính theo event time hay processing time?

**Gợi ý:** event time đặt nó vào 09:55–10:00; processing time có thể đặt nó vào 10:00–10:05. Phải thống nhất timestamp trong batch và stream.

**Bài C — Late event.** Watermark đã vượt cuối window nhưng event vẫn đến trong allowed lateness. Hệ thống có thể làm gì?

**Gợi ý:** cập nhật state và phát correction/upsert/changelog; hoặc gửi side output theo policy. Khi hết allowed lateness, state có thể được đóng và event quá muộn được xử lý riêng.

**Bài D — Kết quả batch/stream khác nhau.** Streaming đã phát tổng 1.000, sau đó event đến trễ trị giá 50. Batch chạy lại trên toàn bộ dữ liệu cho tổng 1.050. Có nhất thiết graph dùng chung bị sai không?

**Gợi ý:** không. Streaming có thể đã phát kết quả tạm; nếu late-data policy cho phép cập nhật, kết quả cuối phải hội tụ về 1.050. Cần kiểm tra sink hỗ trợ upsert/changelog.

**Bài E — Replay.** Một event doanh thu bị phát lại sau checkpoint. Nếu hàm aggregate chỉ cộng amount, điều gì xảy ra và cần thêm cơ chế gì?

**Gợi ý:** doanh thu bị cộng trùng. Cần dedup theo event ID, transaction/checkpoint semantics hoặc sink/state idempotent.

**Bài F — Chọn window.** Bạn cần tổng doanh thu mỗi 15 phút, cập nhật mỗi 5 phút. Tumbling hay sliding window phù hợp?

**Gợi ý:** sliding window 15 phút, slide 5 phút. Một event có thể thuộc nhiều window, nên phải tính state và chi phí xử lý tăng tương ứng.

## 19. Ghi nhớ

**Tái sử dụng graph giữa batch và streaming** là tái sử dụng schema, quy tắc biến đổi và phép tính nghiệp vụ có cùng ý nghĩa. Batch làm việc với dữ liệu bounded và thường có thể finalize khi đọc hết input. Streaming xử lý dữ liệu unbounded, cần window, event time, watermark, trigger, state retention, checkpoint và backpressure.

Muốn hai chế độ cho kết quả có thể đối soát, hãy thống nhất **key, timestamp, window, deduplication, business logic và version**. Kết quả streaming có thể là snapshot tạm được cập nhật bởi late event; batch backfill có thể tính lại kết quả cuối từ nguồn lịch sử. Tách domain transformation khỏi execution semantics giúp graph được dùng lại mà vẫn giữ rõ những khác biệt thực tế của từng runtime.
