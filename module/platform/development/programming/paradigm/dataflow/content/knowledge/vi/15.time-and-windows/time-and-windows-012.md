# Ghép luồng theo khoảng thời gian và quản lý dữ liệu chờ

## 1. Vì sao ghép hai luồng cần khái niệm thời gian?

Trong **Dataflow Programming**, một graph có thể nhận dữ liệu từ nhiều nguồn rồi kết hợp chúng thành một kết quả. Khi hai nguồn phát dữ liệu độc lập, các phần tử liên quan không nhất thiết đến cùng lúc hoặc theo cùng thứ tự. Một sự kiện từ nguồn thứ nhất có thể đến trước, còn phần tử tương ứng từ nguồn thứ hai chỉ xuất hiện sau vài giây, vài phút hoặc lâu hơn.

Ví dụ, hệ thống giám sát máy móc nhận hai luồng:

- `MachineStatus`: trạng thái máy bắt đầu chạy, dừng hoặc chuyển chế độ.
- `SensorReading`: số đo nhiệt độ, áp suất hoặc độ rung.

Ta muốn ghép một lần chuyển trạng thái với các số đo xảy ra gần thời điểm đó. Nếu chỉ ghép theo `machineId`, hệ thống có thể lấy nhầm số đo từ nhiều giờ trước. Nếu chỉ ghép các phần tử đến cùng thời điểm xử lý, một sự kiện bị trễ mạng có thể không được ghép dù timestamp nghiệp vụ của nó hoàn toàn phù hợp.

**Ghép luồng theo khoảng thời gian (temporal stream join)** kết hợp các phần tử khi chúng thỏa mãn cả điều kiện khóa và điều kiện thời gian. Vì hai phía có thể đến lệch nhau, operator phải giữ các phần tử chưa ghép trong state/buffer, chờ đối tác phù hợp và chỉ thu hồi chúng khi biết rằng không còn cơ hội ghép theo hợp đồng.

```mermaid
sequenceDiagram
    participant A as MachineStatus
    participant J as Temporal Join
    participant B as SensorReading
    participant O as Output
    A->>J: machine-7, eventTime=10:00:00
    Note over J: Giữ event A trong pending state
    B->>J: machine-7, eventTime=10:00:03
    J->>J: Kiểm tra key và time interval
    J-->>O: Phát kết quả ghép A với B
```

Khó khăn chính không chỉ là tìm phần tử phù hợp. Hệ thống còn phải quyết định:

- Chờ tối đa bao lâu?
- Dùng event time hay processing time?
- Khi nào một phần tử được xem là không còn đối tác?
- Sự kiện đến trễ được cập nhật kết quả, chuyển sang nhánh lỗi hay loại bỏ?
- Buffer tối đa bao nhiêu phần tử và bao nhiêu byte?
- Nếu có nhiều đối tác phù hợp, phát một kết quả hay nhiều kết quả?

## 2. Điều kiện ghép: key và time predicate

Giả sử có hai luồng:

- Luồng trái `L` chứa sự kiện `l` với khóa `key(l)` và timestamp `t_l`.
- Luồng phải `R` chứa sự kiện `r` với khóa `key(r)` và timestamp `t_r`.

Một cặp được ghép khi thỏa mãn:

\[
key(l)=key(r)
\]

và điều kiện thời gian được khai báo. Với interval join bất đối xứng:

\[
\boxed{t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}}
\]

Trong đó:

- `\Delta_{before}` là khoảng thời gian cho phép sự kiện bên phải xảy ra trước sự kiện bên trái.
- `\Delta_{after}` là khoảng thời gian cho phép sự kiện bên phải xảy ra sau sự kiện bên trái.
- Hai giới hạn trong ví dụ này là **bao gồm biên**; hệ thống khác có thể dùng khoảng nửa mở và phải ghi rõ.

Ví dụ, nếu `MachineStatus` xảy ra lúc 10:00:00, ta có thể ghép `SensorReading` của cùng máy trong khoảng từ 09:59:55 đến 10:00:10. Một reading lúc 10:00:08 phù hợp; reading lúc 10:00:20 thì không.

### 2.1. Chọn đúng timestamp

Timestamp dùng để ghép thường là **event time**: thời điểm sự kiện xảy ra theo nghiệp vụ hoặc được nguồn ghi nhận. Cần phân biệt:

| Loại thời gian | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra. | Ghép theo quan hệ nghiệp vụ và xử lý dữ liệu đến trễ. |
| **Ingestion time** | Thời điểm hệ thống nhận sự kiện. | Đo độ trễ tiếp nhận hoặc khi nguồn không có timestamp đáng tin cậy. |
| **Processing time** | Thời điểm operator thực thi. | Timeout vận hành, giới hạn thời gian chờ trong runtime. |

Nếu status xảy ra lúc 10:00 nhưng tới broker lúc 10:05, còn reading tới broker ngay lúc 10:01, ghép theo processing/ingestion time có thể cho kết quả khác ghép theo event time. Phải thống nhất timestamp, timezone, độ chính xác và cách xử lý timestamp sai trước khi xây dựng join.

### 2.2. Khóa ghép phải thể hiện đúng phạm vi nghiệp vụ

Không phải lúc nào `machineId` hoặc `customerId` cũng đủ làm join key. Nếu dữ liệu được chia theo tenant, khóa có thể là `(tenantId, machineId)`. Nếu cùng một máy có nhiều cảm biến, có thể cần `(machineId, sensorType)`.

Ghép bằng khóa quá rộng có thể tạo ra cặp sai dù timestamp nằm trong khoảng. Ghép bằng khóa quá hẹp có thể làm mất những cặp hợp lệ. Chuẩn hóa key ở cả hai nguồn phải giống nhau, bao gồm chữ hoa/thường, khoảng trắng, null và version.

## 3. Các kiểu temporal join thường gặp

### 3.1. Window join

Window join đưa sự kiện của hai luồng vào cùng một cửa sổ rồi ghép theo key. Với tumbling window 5 phút, hai sự kiện chỉ có thể ghép nếu thuộc cùng một cửa sổ 5 phút.

```mermaid
flowchart LR
    subgraph W1["Window 10:00–10:05"]
        L1["L: key=A"] --- R1["R: key=A"]
    end
    subgraph W2["Window 10:05–10:10"]
        L2["L: key=A"] --- R2["R: key=A"]
    end
```

Window join dễ hiểu và dễ giới hạn state. Tuy nhiên, hai sự kiện cách nhau chỉ một giây vẫn không ghép nếu nằm ở hai phía của ranh giới cửa sổ. Ví dụ event lúc 10:04:59 và event lúc 10:05:00 thuộc hai tumbling window khác nhau.

### 3.2. Interval join

Interval join xác định khoảng tương đối giữa timestamp của hai sự kiện, ví dụ:

```text
L.ts - 5 seconds <= R.ts <= L.ts + 10 seconds
```

Hai sự kiện có thể ghép dù nằm ở hai tumbling window khác nhau, miễn là thỏa predicate. Đây là lựa chọn phù hợp khi quan hệ nghiệp vụ được mô tả bằng khoảng trước/sau một sự kiện.

### 3.3. Temporal/as-of join

Temporal join có thể ghép một sự kiện với **phiên bản gần nhất có hiệu lực tại thời điểm sự kiện**. Ví dụ, một đơn hàng cần lấy mức thuế hoặc bảng giá có hiệu lực khi đơn được tạo.

Điều kiện khái niệm:

\[
version.validFrom\le event.eventTime
\]

và chọn phiên bản có `validFrom` lớn nhất nhưng không vượt quá `eventTime`, đồng thời phải xét `validTo` nếu mô hình có thời điểm kết thúc hiệu lực.

Đây không phải phép ghép “mọi bản ghi trong vòng ±N giây”. Temporal/as-of join thường cần lưu lịch sử phiên bản theo key và thời gian hiệu lực.

### 3.4. So sánh

| Kiểu join | Điều kiện thời gian | Trường hợp phù hợp | Rủi ro chính |
| --- | --- | --- | --- |
| Tumbling window join | Cùng cửa sổ cố định, không chồng lấn. | Báo cáo theo phút/giờ. | Mất cặp ở ranh giới window. |
| Sliding window join | Cùng một hoặc nhiều cửa sổ chồng lấn. | Tổng hợp nhiều khoảng nhìn lại. | Một event có thể xuất hiện trong nhiều kết quả. |
| Session join | Cùng session theo inactivity gap. | Chuỗi tương tác người dùng. | Late event có thể nối/gộp session. |
| Interval join | Timestamp tương đối nằm trong giới hạn trước/sau. | Status ghép sensor, click ghép impression. | Phải giữ state tới khi hết khả năng ghép. |
| Temporal/as-of join | Chọn phiên bản có hiệu lực tại event time. | Giá, cấu hình hoặc tỷ giá lịch sử. | Cần version history và quy tắc hiệu lực. |

Không nên chọn window join chỉ vì framework có sẵn operator tiện dụng. Hãy bắt đầu từ quan hệ nghiệp vụ giữa hai sự kiện rồi chọn loại join biểu diễn chính xác quan hệ đó.

## 4. Cardinality: một sự kiện có thể ghép với bao nhiêu sự kiện?

Một join có thể tạo:

- **One-to-one:** mỗi sự kiện bên trái ghép tối đa một sự kiện bên phải.
- **One-to-many:** một sự kiện trái ghép với nhiều sự kiện phải.
- **Many-to-many:** nhiều sự kiện ở cả hai phía cùng thỏa điều kiện.
- **As-of/nearest:** chọn một phiên bản hoặc sự kiện gần nhất theo quy tắc tie-break.

Ví dụ một trạng thái máy có thể ghép với 20 sensor reading trong 10 giây. Nếu operator phát một kết quả cho mỗi cặp, một status tạo 20 output. Nếu chỉ muốn reading gần nhất, cần quy tắc chọn nearest và cách xử lý khi hai reading có cùng khoảng cách.

Cardinality ảnh hưởng trực tiếp tới bộ nhớ và output volume. Không được mặc định rằng mỗi event chỉ có một đối tác nếu dữ liệu thực tế cho phép nhiều bản ghi cùng key trong khoảng thời gian.

### 4.1. Duplicate có thể nhân số kết quả

Nếu một event bên trái bị phát lặp hai lần và phía phải có ba event phù hợp, many-to-many join có thể tạo sáu cặp. Nếu duplicate không có ý nghĩa nghiệp vụ, cần deduplicate trước join hoặc giữ event ID đã xử lý.

### 4.2. Ordering của output

Hai luồng có thể đến không theo event time. Output thường được phát theo thời điểm operator nhận đủ hai phía, không nhất thiết theo timestamp tăng dần. Nếu downstream cần thứ tự, phải có reorder buffer hoặc sort theo key/time sau join; việc đó lại tạo thêm state và latency.

## 5. Vì sao phải giữ dữ liệu chờ?

Một sự kiện chỉ từ một phía chưa đủ để tạo kết quả join. Operator giữ nó trong **pending state** cho tới khi:

1. Một sự kiện phù hợp từ phía kia đến và tạo ra output; hoặc
2. Watermark cho biết thời điểm cuối cùng có thể xuất hiện đối tác đã đi qua; hoặc
3. Timeout/retention policy kết thúc thời gian chờ; hoặc
4. Workflow bị hủy hoặc nguồn kết thúc theo semantics đã định nghĩa.

Ví dụ interval join:

\[
t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}
\]

Với một sự kiện trái tại `t_l`, sự kiện phải mới nhất còn có thể ghép có timestamp `t_l+\Delta_{after}`. Vì vậy, không thể xóa sự kiện trái ngay sau khi nó đến; phải giữ cho tới khi tiến độ event time của luồng phải vượt giới hạn này.

```mermaid
flowchart TB
    L["Left event arrives"] --> S["Store in pending state by key/time"]
    S --> Q{"Matching right event arrives?"}
    Q -->|"Yes"| M["Emit joined pair"]
    Q -->|"No"| W{"Right watermark past match bound?"}
    W -->|"No"| S
    W -->|"Yes"| X["Close pending record / unmatched policy"]
```

Đây là lý do temporal join tiêu thụ state ngay cả khi mỗi event chỉ tạo một output. Số lượng dữ liệu chờ phụ thuộc tốc độ đến, độ lệch thời gian, watermark lag, cardinality và chính sách late data.

## 6. Tính thời điểm có thể thu hồi state

Với interval join bất đối xứng:

\[
t_l-\Delta_{before}\le t_r\le t_l+\Delta_{after}
\]

ta có hai mốc quan trọng:

- Một sự kiện trái tại `t_l` còn có thể ghép với sự kiện phải tới `t_l+\Delta_{after}`. Có thể thu hồi nó khi **watermark của luồng phải vượt** mốc này.
- Một sự kiện phải tại `t_r` còn có thể ghép với sự kiện trái tới `t_r+\Delta_{before}`. Có thể thu hồi nó khi **watermark của luồng trái vượt** mốc này.

| State đang giữ | Timestamp cuối cùng còn có thể ghép | Watermark dùng để đóng state |
| --- | --- | --- |
| Left event tại `t_l` | Right event tại `t_l + \Delta_{after}` | Watermark của Right |
| Right event tại `t_r` | Left event tại `t_r + \Delta_{before}` | Watermark của Left |

Nếu khoảng thời gian dùng biên đóng `<=`, cần watermark **lớn hơn** giới hạn cuối mới chứng minh không còn event hợp lệ theo quy ước watermark. Nếu operator dùng khoảng nửa mở, điều kiện cleanup có thể khác. Hãy thống nhất boundary trong predicate và cleanup để tránh mất cặp đúng tại biên.

### 6.1. Watermark là tiến độ event time, không phải đồng hồ xử lý

Watermark thể hiện mức tiến độ event time mà runtime/source cho rằng dữ liệu cũ hơn khó còn xuất hiện. Nó không bảo đảm tuyệt đối rằng sẽ không có event cũ hơn. Một event có timestamp nhỏ hơn watermark được xem là late theo chính sách runtime.

Với hai input, thường có watermark riêng cho từng phía. Một watermark tổng hợp như minimum của hai phía có thể dùng để biểu diễn tiến độ toàn join, nhưng cleanup state phải dựa trên **watermark của phía đối diện** như bảng trên. Nếu dùng nhầm watermark của chính phía đang giữ record, có thể xóa state trước khi đối tác kịp đến.

### 6.2. Input idle có thể làm watermark đứng yên

Nếu một partition hoặc một input tạm thời không phát event, watermark tổng hợp có thể không tiến lên. Khi đó pending state không được cleanup dù thực tế không còn dữ liệu mới. Runtime cần cơ chế idle detection hoặc watermark policy phù hợp; đánh dấu idle quá sớm có thể khiến event đến muộn bị xem là late.

## 7. Watermark, allowed lateness và late event

Watermark giúp biết khi nào một khoảng thời gian có thể đóng theo giả định về độ trễ. **Allowed lateness** quy định hệ thống còn giữ state hoặc cho phép sửa kết quả trong bao lâu sau khi watermark đã đi qua ranh giới.

Ví dụ:

- Interval join cho phép ghép trong khoảng tới 10:00:10.
- Watermark phía phải vượt 10:00:10.
- Join phát kết quả cuối hoặc đánh dấu không có đối tác.
- Nếu allowed lateness là 30 giây, state có thể tiếp tục được giữ thêm theo chính sách để nhận event trễ.

Không phải runtime nào cũng áp dụng allowed lateness giống nhau cho interval join. Có hệ thống tính lateness vào watermark, có hệ thống giữ state thêm sau thời điểm cleanup cơ bản. Cần đọc đúng semantics của framework để tránh cộng thời gian hai lần hoặc xóa state quá sớm.

### 7.1. Các chính sách late event

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Drop | Bỏ event đến sau ngưỡng. | Dữ liệu trễ không có giá trị nghiệp vụ. |
| Side output / dead-letter | Chuyển event sang nhánh xử lý riêng. | Cần audit, điều tra hoặc backfill. |
| Update/correction | Ghép lại và phát kết quả sửa. | Sink hỗ trợ upsert/changelog. |
| Reopen state | Mở lại window/state nếu runtime cho phép. | Cần kết quả chính xác hơn và chấp nhận state lớn hơn. |
| Reject upstream | Trả lỗi để nguồn retry hoặc điều chỉnh. | Nguồn có thể nhận phản hồi và replay. |

Nếu event trễ đến sau khi đối tác đã bị cleanup, operator không thể ghép lại từ state đã xóa. Muốn hỗ trợ sửa muộn, phải giữ state lâu hơn, truy vấn storage lịch sử hoặc chạy một nhánh backfill/correction.

## 8. Inner join và outer join khi không tìm thấy đối tác

### 8.1. Inner join

Chỉ phát output khi tìm được cặp phù hợp. Nếu không có đối tác, record chờ được cleanup khi watermark đi qua giới hạn; không phát kết quả.

### 8.2. Left outer join

Phát cặp nếu tìm thấy đối tác; nếu không tìm thấy, phát `(left, null)` khi đã biết chắc không còn right event hợp lệ có thể đến theo policy.

Không được phát unmatched ngay khi left event vừa đến. Một right event phù hợp có thể tới sau vài giây. Chỉ sau khi watermark Right vượt mốc `left.ts + after` (cộng phần lateness riêng nếu hợp đồng yêu cầu) mới có thể kết luận không còn đối tác trong khoảng.

### 8.3. Full outer join

Giữ state cho cả hai phía. Khi hết khả năng ghép, phát unmatched cho những record chưa có đối tác ở mỗi phía. Cần theo dõi `matched` hoặc tập ID đã ghép để không phát unmatched cho một record đã có cặp.

### 8.4. One-to-one cần thêm quy tắc tiêu thụ

Trong many-to-many, một event có thể ghép với nhiều event đối diện. Nếu muốn one-to-one, phải xác định sau khi ghép một record có được loại khỏi pending state ngay hay không, cách chọn đối tác tốt nhất và xử lý khi đối tác gần hơn đến muộn. “Ghép với event đầu tiên đến” và “ghép với event gần timestamp nhất” là hai semantics khác nhau.

## 9. Cấu trúc state để tìm đối tác hiệu quả

Một cách đơn giản là map từ key sang danh sách pending event:

```text
pendingLeft[key]  -> events sorted by eventTime
pendingRight[key] -> events sorted by eventTime
```

Khi event mới đến:

1. Tìm các event cùng key ở phía đối diện.
2. Lọc theo time predicate.
3. Phát output cho các cặp phù hợp.
4. Lưu event mới nếu vẫn còn khả năng ghép với dữ liệu tương lai.
5. Khi watermark tiến, xóa record đã hết khả năng ghép.

Với dữ liệu ít, danh sách tuyến tính dễ triển khai. Với lưu lượng lớn, có thể dùng ordered index theo timestamp, interval tree, bucket theo time slice hoặc state store có range query. Lựa chọn phải hỗ trợ cả insert, range scan và cleanup.

### 9.1. Phân vùng theo key trước khi join

Hai luồng phải được co-partition theo cùng join key hoặc được exchange tới cùng partition owner. Nếu hai event cùng key đi tới hai worker khác nhau mà không có bước trao đổi, chúng không thể nhìn thấy pending state của nhau.

### 9.2. Giữ dữ liệu tối thiểu cần thiết

Không nhất thiết phải giữ toàn bộ payload lớn. Có thể giữ:

- Join key.
- Event ID.
- Event timestamp.
- Các trường cần tạo output.
- Metadata để deduplicate, trace và xử lý late event.

Nếu payload gốc cần thiết cho output, có thể giữ reference tới immutable object hoặc lưu payload ở storage ngoài, nhưng phải quản lý vòng đời reference và tính sẵn sàng của dữ liệu.

## 10. Giới hạn buffer và chính sách overflow

Nếu input trái đến 10.000 event/giây và input phải ngừng phát trong một phút, join có thể tích lũy tới 600.000 event chờ, chưa tính các key khác. Nếu không giới hạn, một partition mất cân bằng hoặc một nguồn bị ngắt có thể làm heap tăng liên tục.

Nên đặt nhiều lớp giới hạn:

- **Per-key limit:** số event chờ tối đa cho một key.
- **Per-partition limit:** tổng event hoặc byte chờ trên một partition.
- **Global limit:** tổng state/buffer của operator.
- **Age limit:** tuổi tối đa của một record chờ theo processing time hoặc event-time policy.
- **Payload limit:** kích thước tối đa của event được giữ.

Khi vượt capacity, các lựa chọn:

| Chính sách | Hành vi | Hạn chế |
| --- | --- | --- |
| Backpressure | Giảm demand hoặc pause upstream. | Chỉ hiệu quả nếu nguồn hỗ trợ. |
| Reject | Từ chối event mới hoặc activation. | Caller cần retry hoặc xử lý lỗi. |
| Spill to disk/state backend | Đưa pending state ra storage bền vững. | Tăng latency và I/O. |
| Drop oldest/newest | Bỏ record theo quy tắc. | Có thể mất cặp join hợp lệ. |
| Fail partition/job | Dừng xử lý để tránh sai dữ liệu. | Cần alert và phục hồi. |

Không nên chọn drop mặc định cho giao dịch hoặc sự kiện kiểm toán. Với telemetry, có thể sample hoặc bỏ dữ liệu theo policy nếu chất lượng đầu ra cho phép.

### 10.1. Timeout theo processing time khác với watermark

Watermark trả lời câu hỏi về tiến độ event time: còn event hợp lệ nào có thể đến không? Processing-time timeout trả lời câu hỏi vận hành: record đã nằm trong buffer quá lâu theo đồng hồ hệ thống chưa?

Một record có thể chưa hết event-time interval nhưng đã vượt processing-time timeout vì nguồn đối diện bị ngừng. Timeout có thể giúp giải phóng tài nguyên, nhưng nếu phát unmatched do timeout thì kết quả mang nghĩa **hết thời gian chờ vận hành**, không nhất thiết là không có đối tác theo event time.

Hãy phân biệt hai trạng thái trong output/metric:

- `NO_MATCH_AFTER_WATERMARK`: đã qua ranh giới event time theo hợp đồng.
- `EXPIRED_BY_PROCESSING_TIMEOUT`: hết thời gian chờ vận hành; có thể còn đối tác đến muộn.

### 10.2. Hot key và skew

Một key có số event lớn bất thường có thể chiếm phần lớn pending state và làm range scan chậm. Cần theo dõi top key theo số record, byte và queue age. Không thể tùy tiện salting join key vì hai phía phải gặp cùng shard; nếu chia key, cần một chiến lược replicate hoặc repartition có kiểm soát để không bỏ cặp.

## 11. Ví dụ tính thời gian chờ và cleanup

Giả sử:

- Left event `L1` có event time 10:00:00.
- Join predicate là `L.ts - 5s <= R.ts <= L.ts + 10s`.
- Right watermark hiện tại là 10:00:06.

`L1` vẫn phải được giữ vì Right có thể còn phát event với timestamp tới 10:00:10. Khi Right watermark vượt 10:00:10, không còn right event đúng thời gian nào được kỳ vọng theo watermark policy; state của `L1` có thể đóng.

Với right event `R1` lúc 10:00:08, các left event có thể ghép nằm trong:

\[
R.ts-10s\le L.ts\le R.ts+5s
\]

Do đó right event cần được giữ cho tới khi **Left watermark vượt 10:00:13**.

```mermaid
flowchart LR
    L["L1 at 10:00:00"] --> I["Allowed R interval"]
    I --> R1["09:59:55"]
    I --> R2["10:00:10"]
    W["Right watermark"] -. "Must pass upper bound" .-> R2
```

Ví dụ này cho thấy mỗi phía được cleanup theo watermark của **phía còn lại**. Nếu dùng watermark tổng hợp nhỏ nhất để cleanup cả hai phía mà không xét hướng, có thể giữ state lâu hơn cần thiết hoặc xóa state sai thời điểm.

## 12. Ví dụ Java 17: interval join có pending state và watermark

Ví dụ dưới đây minh họa inner interval join hai luồng theo:

\[
left.ts-before\le right.ts\le left.ts+after
\]

Mỗi phía có pending state theo key. Event mới được so với các event đang chờ ở phía đối diện; record chỉ được giữ nếu watermark đối diện chưa vượt mốc cuối cùng còn có thể ghép. Buffer được giới hạn theo số event chờ trên mỗi key.

Mã **Java 17+**, lưu thành `EventTimeIntervalJoin.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventTimeIntervalJoin {
    public record Event(
            String key, long eventTimeMillis, String id, String value) {}

    public record Match(Event left, Event right) {}

    private final long beforeMillis;
    private final long afterMillis;
    private final int maxPendingPerKey;

    private final Map<String, List<Event>> pendingLeft = new HashMap<>();
    private final Map<String, List<Event>> pendingRight = new HashMap<>();

    // Watermark: event có timestamp < watermark được xem là late.
    private long leftWatermark = Long.MIN_VALUE;
    private long rightWatermark = Long.MIN_VALUE;

    public EventTimeIntervalJoin(
            long beforeMillis, long afterMillis, int maxPendingPerKey) {
        if (beforeMillis < 0 || afterMillis < 0 || maxPendingPerKey <= 0) {
            throw new IllegalArgumentException("Invalid join bounds/capacity");
        }
        this.beforeMillis = beforeMillis;
        this.afterMillis = afterMillis;
        this.maxPendingPerKey = maxPendingPerKey;
    }

    public synchronized List<Match> onLeft(Event left) {
        validate(left);
        if (left.eventTimeMillis() < leftWatermark) {
            throw new IllegalArgumentException("Late left event: " + left.id());
        }

        long latestRightTime =
                Math.addExact(left.eventTimeMillis(), afterMillis);
        boolean mustKeep = rightWatermark <= latestRightTime;
        if (mustKeep) {
            ensureCapacity(pendingLeft, left.key());
        }

        List<Match> matches = new ArrayList<>();
        for (Event right : pendingRight.getOrDefault(left.key(), List.of())) {
            if (matches(left, right)) {
                matches.add(new Match(left, right));
            }
        }

        if (mustKeep) {
            pendingLeft.computeIfAbsent(left.key(), ignored -> new ArrayList<>())
                    .add(left);
        }
        return List.copyOf(matches);
    }

    public synchronized List<Match> onRight(Event right) {
        validate(right);
        if (right.eventTimeMillis() < rightWatermark) {
            throw new IllegalArgumentException("Late right event: " + right.id());
        }

        long latestLeftTime =
                Math.addExact(right.eventTimeMillis(), beforeMillis);
        boolean mustKeep = leftWatermark <= latestLeftTime;
        if (mustKeep) {
            ensureCapacity(pendingRight, right.key());
        }

        List<Match> matches = new ArrayList<>();
        for (Event left : pendingLeft.getOrDefault(right.key(), List.of())) {
            if (matches(left, right)) {
                matches.add(new Match(left, right));
            }
        }

        if (mustKeep) {
            pendingRight.computeIfAbsent(right.key(), ignored -> new ArrayList<>())
                    .add(right);
        }
        return List.copyOf(matches);
    }

    public synchronized void advanceLeftWatermark(long watermark) {
        if (watermark < leftWatermark) {
            throw new IllegalArgumentException("Left watermark moved backwards");
        }
        leftWatermark = watermark;
        // Right records chỉ còn có thể ghép với left tới R.ts + before.
        evict(pendingRight, watermark, beforeMillis);
    }

    public synchronized void advanceRightWatermark(long watermark) {
        if (watermark < rightWatermark) {
            throw new IllegalArgumentException("Right watermark moved backwards");
        }
        rightWatermark = watermark;
        // Left records chỉ còn có thể ghép với right tới L.ts + after.
        evict(pendingLeft, watermark, afterMillis);
    }

    private boolean matches(Event left, Event right) {
        if (!left.key().equals(right.key())) {
            return false;
        }
        long lower = Math.subtractExact(
                left.eventTimeMillis(), beforeMillis);
        long upper = Math.addExact(
                left.eventTimeMillis(), afterMillis);
        return right.eventTimeMillis() >= lower
                && right.eventTimeMillis() <= upper;
    }

    private void ensureCapacity(
            Map<String, List<Event>> state, String key) {
        List<Event> events = state.get(key);
        if (events != null && events.size() >= maxPendingPerKey) {
            throw new IllegalStateException(
                    "Pending capacity exceeded for key: " + key);
        }
    }

    private void evict(
            Map<String, List<Event>> state, long watermark, long horizon) {
        Iterator<Map.Entry<String, List<Event>>> iterator =
                state.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<String, List<Event>> entry = iterator.next();
            entry.getValue().removeIf(event ->
                    watermark > Math.addExact(
                            event.eventTimeMillis(), horizon));
            if (entry.getValue().isEmpty()) {
                iterator.remove();
            }
        }
    }

    private static void validate(Event event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.key(), "key");
        Objects.requireNonNull(event.id(), "id");
        if (event.key().isBlank() || event.id().isBlank()) {
            throw new IllegalArgumentException("Blank key or event id");
        }
    }

    public synchronized int pendingLeftCount() {
        return pendingLeft.values().stream().mapToInt(List::size).sum();
    }

    public synchronized int pendingRightCount() {
        return pendingRight.values().stream().mapToInt(List::size).sum();
    }

    public static void main(String[] args) {
        EventTimeIntervalJoin join =
                new EventTimeIntervalJoin(2_000, 3_000, 100);

        Event left = new Event(
                "machine-7", 10_000, "status-1", "RUNNING");
        Event right = new Event(
                "machine-7", 12_000, "reading-9", "temperature=72");

        System.out.println("left matches = " + join.onLeft(left));
        System.out.println("right matches = " + join.onRight(right));

        // Right record hết khả năng ghép khi Left watermark > 12_000 + 2_000.
        join.advanceLeftWatermark(14_001);
        // Left record hết khả năng ghép khi Right watermark > 10_000 + 3_000.
        join.advanceRightWatermark(13_001);

        System.out.println("pending left = " + join.pendingLeftCount());
        System.out.println("pending right = " + join.pendingRightCount());
    }
}
```

Kết quả minh họa:

```text
left matches = []
right matches = [Match[left=Event[key=machine-7, eventTimeMillis=10000, id=status-1, value=RUNNING], right=Event[key=machine-7, eventTimeMillis=12000, id=reading-9, value=temperature=72]]]
pending left = 0
pending right = 0
```

### 12.1. Cách ví dụ xử lý dữ liệu chờ

- `onLeft` so sánh sự kiện mới với `pendingRight` cùng key.
- `onRight` so sánh sự kiện mới với `pendingLeft` cùng key.
- Một sự kiện chỉ được lưu nếu watermark phía đối diện chưa vượt timestamp cuối cùng có thể ghép.
- `advanceLeftWatermark` cleanup `pendingRight`; `advanceRightWatermark` cleanup `pendingLeft`.
- Nếu số event chờ của một key đã đạt giới hạn, operator từ chối event mới thay vì tăng bộ nhớ vô hạn.

### 12.2. Giới hạn của ví dụ

Đây là minh họa inner join many-to-many đơn giản, không phải production streaming engine:

- Mỗi instance dùng `synchronized`, nên toàn instance chỉ xử lý một lời gọi tại một thời điểm. Production nên đặt state theo partition/key owner để mở rộng song song.
- Buffer giới hạn theo số event trên mỗi key; production còn cần giới hạn tổng byte, tổng partition và số key.
- Dùng danh sách tuyến tính nên chi phí tìm kiếm tăng theo số event pending của key; production cần index theo timestamp hoặc state store có range query.
- Event có timestamp `< watermark` bị từ chối; ví dụ không cài đặt allowed lateness, side output hoặc correction.
- Ví dụ chỉ phát inner matches; outer join cần thêm trạng thái matched và chỉ phát unmatched sau khi watermark đóng vùng ghép.
- Ví dụ không xử lý duplicate event ID, checkpoint, recovery, distributed routing hoặc source idleness.

## 13. Quản lý unmatched record và outer join

Đối với left outer join, khi một left event đến mà chưa có right event, không được lập tức phát `(left, null)`. Nó vẫn có thể có đối tác trong tương lai.

Quy trình:

1. Lưu left event và trạng thái `matched=false`.
2. Khi right event phù hợp đến, phát cặp và cập nhật `matched=true`.
3. Khi Right watermark vượt `left.ts + after` (cùng policy lateness), vùng tìm kiếm đã đóng.
4. Nếu vẫn `matched=false`, phát `(left, null)` đúng một lần.
5. Cleanup state và metadata dedup sau khi output được commit.

Với full outer join, áp dụng đối xứng cho right event. Nếu một record ghép với nhiều record, cần định nghĩa outer result là unmatched chỉ khi **không có cặp nào** sau khi vùng ghép đóng.

Nếu output có thể được phát lại sau recovery, việc đánh dấu `matched` và phát output phải có checkpoint/transaction hoặc idempotency key để không phát unmatched trùng với cặp đã commit.

## 14. State retention và công thức ước lượng bộ nhớ

Một cách ước lượng sơ bộ số record chờ là:

\[
N_{pending}\approx \lambda\times T_{retention}
\]

Trong đó `\lambda` là tốc độ event/giây của phía đang được giữ và `T_{retention}` là thời gian trung bình record phải nằm trong state. Đây chỉ là ước lượng tải trung bình; burst, skew, watermark stall và late event có thể làm peak cao hơn nhiều.

Nếu mỗi record chiếm trung bình `S` byte trong state:

\[
Memory\approx N_{pending}\times S
\]

Phải cộng thêm overhead của object, index, map/list, serialization, timer, metadata và allocator. Với JVM, kích thước object trong heap thường lớn hơn payload byte trên wire.

### 14.1. Các yếu tố làm state tăng

- Khoảng interval càng rộng, thời gian giữ record có thể càng dài.
- Watermark của phía đối diện càng chậm, cleanup càng chậm.
- Allowed lateness càng lớn, state cần giữ lâu hơn.
- Một key có lưu lượng cao làm pending list của key đó lớn.
- Many-to-many làm số cặp output tăng, dù số input không đổi.
- Input idle hoặc partition skew có thể làm watermark tổng hợp bị giữ lại.

### 14.2. TTL không thay thế event-time cleanup

TTL theo processing time có thể bảo vệ tài nguyên khi nguồn bị treo, nhưng không chứng minh rằng đã hết khả năng có event hợp lệ. Nếu TTL ngắn hơn interval và độ trễ được cho phép, join sẽ mất cặp hợp lệ.

Nên dùng event-time watermark để xác định ngữ nghĩa đóng vùng ghép, và processing-time TTL như một lớp bảo vệ vận hành có trạng thái riêng (timeout, spill, alert hoặc failure).

## 15. Backpressure, checkpoint và phục hồi

Temporal join có thể tạo output nhanh hơn input nếu một event ghép với nhiều event phía đối diện. Downstream chậm có thể làm output queue đầy trong khi pending state vẫn tiếp tục tăng.

Một runtime cần phối hợp:

- Demand/backpressure để hạn chế input khi downstream không nhận kịp.
- Bounded pending state để giới hạn dữ liệu chờ ghép.
- Bounded output queue để không tích lũy kết quả chưa tiêu thụ.
- Checkpoint state của cả hai phía cùng watermark và source offsets.
- Khôi phục nhất quán để event replay không tạo output trùng.

Checkpoint của join cần bao gồm pending left/right, watermark từng input, timer/cleanup metadata, dedup state và output progress theo semantics của engine. Chỉ lưu hai danh sách pending mà bỏ watermark có thể khiến state được cleanup sai sau restart.

Nếu state nằm ở external store, cần xác định commit output và checkpoint/offset có atomic không. Nếu không, output có thể được ghi nhưng offset chưa commit, dẫn tới phát lại; hoặc offset commit trước khi output bền vững, dẫn tới mất kết quả.

## 16. Các chỉ số vận hành cần theo dõi

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Pending left/right count | Số record đang chờ ở mỗi phía. | Tăng liên tục hoặc lệch lớn giữa hai phía. |
| Pending bytes | Dung lượng state/buffer. | Gần giới hạn memory. |
| Oldest pending age | Tuổi record chờ lâu nhất. | Input phía đối diện chậm hoặc watermark đứng yên. |
| Watermark lag per input | Độ trễ watermark so với event time hiện tại. | Một input làm chậm cleanup. |
| Match rate | Tỷ lệ event tạo được ít nhất một cặp. | Giảm bất thường có thể do key/time mismatch. |
| Fan-out per event | Số cặp trung bình tạo ra từ một event. | Output volume tăng mạnh. |
| Late event count | Số event đến sau watermark. | Nguồn out-of-order hoặc watermark quá gắt. |
| Unmatched count | Số record đóng mà không có đối tác. | Có thể do thiếu dữ liệu hoặc interval sai. |
| Overflow/reject/drop count | Số event không được giữ khi buffer đầy. | Cần scale hoặc thay policy. |
| Cleanup lag | Độ trễ từ watermark đủ điều kiện tới lúc state bị xóa. | Timer/cleanup backlog. |

Theo dõi theo partition và top key để phát hiện skew. Tránh gắn raw business key có cardinality rất lớn vào metric label; dùng sampling hoặc log có kiểm soát.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Ghép chỉ theo key, bỏ qua timestamp | Ghép nhầm sự kiện từ các thời điểm không liên quan. | Định nghĩa time predicate rõ ràng. |
| Dùng processing time thay event time mà không chủ ý | Event đến trễ bị ghép sai cửa sổ. | Chọn timestamp và semantics thống nhất. |
| Xóa pending ngay sau khi không thấy đối tác | Đối tác đến sau không còn state để ghép. | Chờ watermark phía đối diện vượt match bound. |
| Cleanup bằng watermark cùng phía | Có thể xóa record trước khi input đối diện hoàn tất vùng tìm kiếm. | Cleanup theo watermark của phía đối diện. |
| Coi watermark là bảo đảm tuyệt đối | Late event bị xử lý ngoài dự kiến. | Định nghĩa allowed lateness và late-data policy. |
| Dùng TTL ngắn hơn interval hợp lệ | Mất cặp có timestamp hợp lệ nhưng đến chậm. | Tách event-time cleanup và processing-time timeout. |
| Không giới hạn pending state | Memory tăng vô hạn khi một input ngừng phát. | Per-key/partition/global/byte limits. |
| Giả định join là one-to-one | Output bị nhân lên do many-to-many. | Khai báo cardinality và tie-break. |
| Phát unmatched ngay khi event đến | Sau đó đối tác hợp lệ xuất hiện và tạo kết quả mâu thuẫn. | Chờ watermark đóng vùng ghép. |
| Không deduplicate trước/sau join | Duplicate ở hai phía nhân số cặp. | Event ID và idempotent output. |
| Không checkpoint watermark cùng pending state | Restart có thể cleanup sai hoặc giữ state quá lâu. | Snapshot state, watermark, timer và offset nhất quán. |

## 18. Quy trình thiết kế temporal join

### Bước 1 — Xác định hai nguồn và ý nghĩa sự kiện

Ghi rõ event type, schema, event ID, business key và timestamp của mỗi nguồn. Xác định nguồn có thể pause/replay hay không.

### Bước 2 — Viết join predicate

Nêu điều kiện key và khoảng thời gian bằng công thức. Quy định biên đóng/mở, timezone, đơn vị timestamp và hành vi khi timestamp thiếu.

### Bước 3 — Chọn cardinality

Xác định one-to-one, one-to-many, many-to-many hay as-of/nearest. Định nghĩa tie-break, duplicate và output ordering nếu cần.

### Bước 4 — Chọn event-time policy

Xác định watermark từng input, out-of-order bound, allowed lateness, idle detection và late event policy.

### Bước 5 — Tính retention cho từng phía

Với interval join, tính timestamp cuối cùng có thể ghép của mỗi loại record và dùng watermark phía đối diện để cleanup. Nếu có lateness riêng, cộng đúng một lần theo semantics runtime.

### Bước 6 — Đặt giới hạn state và overflow

Đặt per-key, per-partition, global và byte limits. Chọn backpressure, reject, spill, drop hoặc fail; quy định timeout vận hành tách biệt với event-time closure.

### Bước 7 — Chọn output semantics

Inner, left outer hay full outer; append, upsert hoặc correction. Đảm bảo output idempotent nếu có replay.

### Bước 8 — Thiết kế recovery

Checkpoint pending state, watermark, timer, dedup và source offset. Kiểm thử restart giữa lúc một phía đã đến nhưng phía kia chưa đến.

### Bước 9 — Kiểm thử biên và đo tải

Kiểm tra event đúng biên, đến sai thứ tự, duplicate, late, thiếu đối tác, nhiều đối tác, input idle, hot key, buffer full và output chậm.

## 19. Bài tập tự đánh giá

**Bài A — Tính khoảng ghép.** Left event có timestamp 12:00:00. Predicate là `L.ts - 4s <= R.ts <= L.ts + 7s`. Right event lúc 11:59:57 và 12:00:08 có ghép được không?

**Gợi ý:** khoảng hợp lệ là 11:59:56 đến 12:00:07. Event 11:59:57 phù hợp; event 12:00:08 nằm ngoài.

**Bài B — Cleanup watermark.** Left event ở 10:00:00, after bound là 10 giây. Watermark nào quyết định khi có thể cleanup left event?

**Gợi ý:** Right watermark; khi nó vượt 10:00:10 theo boundary inclusive đã chọn.

**Bài C — Right pending.** Right event ở 10:00:08, before bound là 5 giây. Watermark nào đóng vùng tìm kiếm cho right event và mốc là bao nhiêu?

**Gợi ý:** Left watermark phải vượt 10:00:13.

**Bài D — Outer join.** Một left event vừa đến và chưa có right event. Có thể phát `(left, null)` ngay không?

**Gợi ý:** Không. Phải chờ Right watermark vượt giới hạn cuối của vùng ghép (cộng lateness theo policy) mới biết không còn đối tác hợp lệ.

**Bài E — Buffer.** Một input ngừng phát 90 giây, phía kia phát 4.000 event/giây. Nếu không có cleanup/backpressure, pending state tăng khoảng bao nhiêu event?

**Gợi ý:** khoảng 360.000 event, chưa tính overhead và các key khác.

**Bài F — Many-to-many.** Một left event khớp 4 right event; hai right event bị duplicate và không deduplicate. Có thể tạo bao nhiêu output?

**Gợi ý:** nếu cả bốn bản ghi được xem là riêng biệt thì tạo 4 cặp cho left event đó; nếu mỗi right event bị phát lặp thêm một lần thì số output có thể tăng tương ứng. Cần event ID và quy tắc dedup.

**Bài G — Timeout.** Processing-time timeout hết nhưng watermark chưa vượt match bound. Có thể kết luận không có đối tác theo event time không?

**Gợi ý:** Không. Chỉ biết đã hết thời gian chờ vận hành. Cần phân biệt timeout với watermark closure trong trạng thái/output.

## 20. Ghi nhớ

**Temporal join ghép sự kiện theo khóa và quan hệ timestamp; pending state giữ những record chưa có đối tác.** Với interval join `L.ts - before <= R.ts <= L.ts + after`, left record được đóng theo Right watermark vượt `L.ts + after`, còn right record được đóng theo Left watermark vượt `R.ts + before` (với boundary inclusive như bài này).

Muốn join đúng và không làm bộ nhớ tăng vô hạn, cần xác định event-time semantics, cardinality, watermark, allowed lateness, unmatched policy, buffer limits và checkpoint. Processing-time timeout chỉ là bảo vệ vận hành; nó không thay thế watermark trong việc kết luận vùng ghép event time đã đóng.
