# Cân bằng chờ dữ liệu đến trễ với độ trễ công bố kết quả

> **Chương:** Thời gian và cửa sổ  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Lựa chọn thời điểm công bố kết quả cửa sổ dựa trên event time, watermark, mức chấp nhận dữ liệu đến trễ và yêu cầu độ mới; thiết kế kết quả tạm thời, sửa đổi và chốt kết quả sao cho không mất sự kiện, không đếm lặp và có thể kiểm chứng trong batch, streaming và hệ xử lý phân tán.

Một hệ thống thương mại muốn hiển thị **doanh thu mỗi 5 phút**. Nếu đợi mọi giao dịch đến đầy đủ mới công bố, có thể phải đợi rất lâu hoặc không bao giờ biết chắc đã đủ. Nếu vừa hết phút thứ năm đã khóa báo cáo, một khoản thanh toán phát sinh trong cửa sổ nhưng đến muộn sẽ bị bỏ khỏi kết quả.

Đây là sự đánh đổi giữa:

- **Độ mới (freshness):** Người dùng được thấy kết quả sớm đến đâu?
- **Độ đầy đủ (completeness):** Có bao nhiêu sự kiện thuộc phạm vi nghiệp vụ đã được tính?
- **Tính ổn định (stability):** Kết quả đã công bố có cần sửa lại bao nhiêu lần?
- **Chi phí (cost):** Phải giữ cửa sổ, dedup state, buffer và các phiên bản output trong bao lâu?

Không có một giá trị thời gian chờ đúng cho mọi pipeline. Một dashboard vận hành có thể hiển thị số tạm thời rồi sửa, trong khi báo cáo thanh toán đối soát có thể chỉ công bố phiên bản chốt sau một ranh giới xác định. Cùng dữ liệu nguồn, hai ứng dụng có thể cần **chính sách công bố khác nhau**, nhưng phải cùng giữ nguyên hợp đồng dữ liệu và khả năng kiểm chứng.

## 1. Ba mốc thời gian và hai loại độ trễ

Với một sự kiện thanh toán, phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Lúc giao dịch thực sự xảy ra theo nguồn đáng tin | 09:04:30 UTC |
| **Ingestion/arrival time** | Lúc pipeline nhận được bản tin | 09:07:20 UTC |
| **Processing time** | Lúc worker xử lý bản tin hoặc phát kết quả | 09:07:21 UTC |
| **Window end** | Ranh giới kết thúc cửa sổ event time, thường không bao gồm end | 09:05:00 UTC |
| **Output publish time** | Lúc kết quả hiện ra tại sink/consumer | 09:07:25 UTC |

Sự kiện phát sinh **09:04:30** nhưng đến **09:07:20** vẫn thuộc cửa sổ event time **[09:00, 09:05)**, chứ không tự chuyển sang cửa sổ 09:05–09:10.

Có hai thước đo độ trễ cần tách riêng:

\[
\mathrm{arrivalLag}=
\mathrm{arrivalTime}-\mathrm{eventTime}
\]

\[
\mathrm{publicationLag}=
\mathrm{publishedAt}-\mathrm{windowEnd}.
\]

Chúng không đồng nghĩa: một nguồn có thể gửi sự kiện muộn 3 phút nhưng engine xuất cập nhật chỉ sau 1 giây từ khi nhận; khi đó thời gian xử lý nhanh, còn kết quả của cửa sổ cũ vẫn phải sửa.

**Không dùng một cột thời gian chung cho tất cả.** Khi thiếu timezone hoặc đồng hồ nguồn không đáng tin, cần validation/correction policy chứ không gán processing time ngầm cho event time mà không công bố. Trong ví dụ này mọi thời điểm đều là UTC.

## 2. Cửa sổ event time và cách đặt ranh giới

Một cửa sổ tumbling dài 5 phút theo UTC có thể biểu diễn:

\[
W_k=[t_k,t_k+5\text{ phút}).
\]

Dấu ngoặc **[start, end)** có nghĩa lấy start và không lấy end. Do đó:

- Event **09:04:59.999** thuộc W0 = [09:00,09:05).
- Event **09:05:00.000** thuộc W1 = [09:05,09:10).
- Event **09:10:00.000** thuộc W2 = [09:10,09:15).

~~~mermaid
flowchart LR
    A["09:00"] --> B["09:05"]
    B --> C["09:10"]
    C --> D["09:15"]
    A --- E["W0: [09:00,09:05)"]
    B --- F["W1: [09:05,09:10)"]
    C --- G["W2: [09:10,09:15)"]
~~~

**Phân bổ event vào window** có thể là một phép ánh xạ không trạng thái từ eventTime sang windowStart. Nhưng **tổng hợp nhiều event trong window** là stateful: phải giữ sum/count, identity đã thấy và các quyết định về khi nào xuất kết quả.

### Công thức ánh xạ cửa sổ cố định

Với eventTime biểu diễn bằng giây Unix và chu kỳ \(P=300\) giây:

\[
\mathrm{start}(t)=
\left\lfloor\frac{t}{300}\right\rfloor\cdot300.
\]

Dùng phép chia floor thay vì cắt về 0 nếu cần hỗ trợ thời điểm trước epoch. Với cửa sổ theo ngày dân sự của một địa phương, phải dùng ZoneId và quy tắc lịch, không mặc định một ngày luôn dài 86.400 giây.

### Các loại cửa sổ khác nhau cần chính sách chờ khác nhau

| Cửa sổ | Ví dụ | Điều cần tính đến khi đến trễ |
| --- | --- | --- |
| Tumbling | Mỗi 5 phút một cửa sổ | Một event thuộc một window cố định |
| Hopping/sliding | Dài 10 phút, trượt mỗi 2 phút | Một event có thể ảnh hưởng nhiều windows |
| Session | Đóng sau 30 phút không hoạt động | Late event có thể nối hai session trước đây tách rời |
| Global/unbounded | Một tổng liên tục không có end tự nhiên | Không có ranh giới “đóng” nếu không có snapshot/cutoff |
| Calendar day | Mỗi ngày theo ZoneId | Múi giờ, DST, ngày dài/ngắn khác nhau |

Bài tập trọng tâm dùng **tumbling 5 phút** để làm rõ sự đánh đổi. Nguyên tắc về watermark, finality và correction cũng áp dụng cho các cửa sổ khác, nhưng **session window có thể thay đổi cả khóa/ranh giới cửa sổ** khi sự kiện muộn nối hai session.

## 3. Watermark là tín hiệu tiến độ, không phải chứng nhận dữ liệu đã đủ

Một **watermark** có thể được hiểu là mức tiến độ event time mà bộ xử lý dự đoán những sự kiện có timestamp thấp hơn nó không còn đến thường xuyên theo chiến lược của nguồn/engine. Các engine khác nhau có semantics trigger khác nhau; ta phải nêu hợp đồng rõ.

Với bài này, quy ước:

- **WM ≥ windowEnd:** Có thể phát bản đầu tiên của window, gọi là *provisional/on-time result*.
- **WM ≥ windowEnd + L:** Coi window đã **final theo chính sách chờ L**; không cộng late events vào window này nữa.
- Sự kiện mới đến trước khi window final vẫn có thể sửa kết quả, kể cả eventTime đã **nhỏ hơn watermark**.
- Khi đã final, sự kiện mới tương ứng đi **late side output** hoặc luồng correction/backfill, không bị làm mất âm thầm.

Đây là **policy minh họa** dùng so sánh lớn hơn hoặc bằng tại biên. Framework thực có thể khác về điều kiện biên, cơ chế timer, allowed lateness và cập nhật; phải kiểm tra đúng phiên bản engine.

### Không dùng watermark như một phép chứng minh tuyệt đối

Watermark là dự đoán/tiến độ kỹ thuật, không chứng minh 100% sự kiện thuộc khoảng trước đó đã đến. Mạng có thể trễ bất thường, nguồn offline, một partition đình trệ hoặc dữ liệu lịch sử được backfill sau nhiều giờ.

Nếu nghiệp vụ đòi tính chính xác tuyệt đối, phải có **bằng chứng đầy đủ từ nguồn**, snapshot đóng, reconciliation hoặc quy trình correction, không chỉ tăng một tham số watermark rồi tuyên bố không còn dữ liệu đến muộn.

### Out-of-orderness bound khác allowed lateness

Giả sử một engine tạo watermark gần đúng:

\[
\mathrm{WM}=\max(\mathrm{eventTimeSeen})-D,
\]

với \(D\) là độ lệch thứ tự ước tính. Giá trị **D** ảnh hưởng **khi nào watermark tiến**, nên ảnh hưởng thời điểm trigger. Đây là một chiến lược mẫu, không phải công thức bắt buộc ở mọi engine.

**Allowed lateness L** trong chính sách bài này là phần cửa sổ vẫn mở **sau mốc windowEnd xét theo watermark**. Nó quyết định khi nào một update muộn còn được chấp nhận và state được giữ cho correction.

Hai tham số không đồng nhất:

- Tăng **D** có thể trì hoãn lần công bố đầu vì WM tiến chậm hơn.
- Tăng **L** có thể trì hoãn finality/cleanup, nhưng **không nhất thiết trì hoãn bản provisional** nếu vẫn phát ở WM ≥ end.
- Thời gian công bố ngoài đời còn phụ thuộc throughput, queue, backpressure, tốc độ nguồn và sink.

## 4. Bộ dữ liệu mẫu: một cửa sổ được sửa sau khi đã công bố

Để so sánh các lựa chọn, xem một luồng thanh toán có hai cửa sổ:

- **W0:** [09:00,09:05)
- **W1:** [09:05,09:10)

Mọi amount đều là USD và mỗi **eventId** định danh một thanh toán logic. Bản replay cùng eventId/cùng payload không được tính lần nữa. **Không** có dữ liệu bị invalid trong fixture này; trường hợp invalid được kiểm thử riêng.

### 4.1. Thứ tự nhận các sự kiện

| ID | eventTime UTC | arrivalTime UTC | productId | Amount | Diễn giải |
| --- | --- | --- | --- | ---: | --- |
| E01 | 09:01:00 | 09:01:05 | A | 100.00 | W0, đến bình thường |
| E02 | 09:03:00 | 09:03:04 | A | 50.00 | W0, đến bình thường |
| E03 | 09:06:00 | 09:06:10 | B | 40.00 | W1 |
| E04 | 09:04:30 | 09:07:20 | A | 20.00 | W0, đến sau khi đã xuất bản provisional |
| E05 | 09:08:00 | 09:08:05 | A | 30.00 | W1 |
| E02 replay | 09:03:00 | 09:08:30 | A | 50.00 | Gửi lại cùng thanh toán E02 |
| E07 | 09:09:10 | 09:09:20 | B | 60.00 | W1 |
| E06 | 09:04:50 | 09:10:20 | A | 10.00 | W0, đến sau khi W0 đã final theo L=2 phút |
| E08 | 09:07:10 | 09:11:20 | A | 20.00 | W1, đến sau provisional nhưng trước final |

**Tổng có 9 thông điệp nguồn:** 8 eventId khác nhau (E01–E08) và một bản replay E02. Với chính sách L=2 phút, E06 bị phân vào late side output; 7 event logic còn lại được cộng vào window đúng.

### 4.2. Watermark được cung cấp như tín hiệu trong mô phỏng

Trong ví dụ, watermark là **tín hiệu riêng** được cấp cho bộ xử lý tại các mốc sau, không suy từ arrivalTime hay một công thức tự động:

| Processing/arrival timeline | Thông điệp hệ thống | Trạng thái quan sát |
| --- | --- | --- |
| 09:01:05 | E01 | W0=100 |
| 09:03:04 | E02 | W0=150 |
| 09:06:10 | E03 | W1=40 |
| **09:07:00** | **WM=09:05:00** | Phát W0 provisional 150, revision 1 |
| 09:07:20 | E04 | Cập nhật W0=170, revision 2 |
| 09:08:05 | E05 | W1=70 |
| 09:08:30 | E02 replay | Không tăng tổng |
| 09:09:20 | E07 | W1=130 |
| **09:10:00** | **WM=09:07:00** | W0 final=170, revision 3 |
| 09:10:20 | E06 | Quá muộn so với final của W0; side output 10 |
| **09:11:00** | **WM=09:10:00** | Phát W1 provisional=130, revision 1 |
| 09:11:20 | E08 | Cập nhật W1=150, revision 2 |
| **09:13:00** | **WM=09:12:00** | W1 final=150, revision 3 |

**Với L=2 phút**, W0 chốt khi WM đạt **09:07**, W1 chốt khi WM đạt **09:12**. Đây là *thời điểm trong trục event time của watermark*, không đồng nghĩa cả hai cửa sổ đều chốt sau đúng hai phút đồng hồ thật.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant P as Window processor
    participant O as Sink revisions
    S->>P: E01 +100, E02 +50 (W0)
    S->>P: E03 +40 (W1)
    S->>P: WM = 09:05
    P->>O: W0 rev1 PROVISIONAL 150
    S->>P: E04 +20 (W0 late, accepted)
    P->>O: W0 rev2 CORRECTION 170
    S->>P: E02 replay (no change)
    S->>P: WM = 09:07
    P->>O: W0 rev3 FINAL 170
    S->>P: E06 +10 (W0 after final)
    P->>O: late side output E06
    S->>P: WM = 09:10
    P->>O: W1 rev1 PROVISIONAL 130
    S->>P: E08 +20 (W1 late, accepted)
    P->>O: W1 rev2 CORRECTION 150
    S->>P: WM = 09:12
    P->>O: W1 rev3 FINAL 150
~~~

### 4.3. Đối soát kết quả

| Cửa sổ | Sự kiện tính vào kết quả | Sum (USD) | Count | Sự kiện đến sau final |
| --- | --- | ---: | ---: | --- |
| W0 | E01, E02, E04 | 170.00 | 3 | E06 = 10.00 |
| W1 | E03, E05, E07, E08 | 150.00 | 4 | Không |
| **Tổng đã chấp nhận** | **7 event logic** | **320.00** | **7** | **1 event logic / 10.00 USD** |

Theo sản phẩm: **A = 220.00 USD** (W0: 170, W1: 50) và **B = 100.00 USD** (W1). Tổng accepted = 320.00 USD. Nếu backfill chấp nhận thêm E06 theo nguồn đầy đủ thì tổng logic của 8 eventIds là **330.00 USD**. Bản replay E02 không được cộng lần hai ở cả hai cách đối soát.

## 5. Chờ thêm bao lâu? Ba chiến lược trên cùng bộ dữ liệu

Đặt **L** là allowed lateness theo watermark sau window end, và giữ nguyên chuỗi watermark của phần 4.

| Chính sách | E04 sau WM 09:05 | E08 sau WM 09:10 | E06 sau WM 09:07 | Tổng accepted | Chi phí/đánh đổi |
| --- | --- | --- | --- | ---: | --- |
| **L=0 phút** | Too late | Too late | Too late | **280.00 USD** | Final sớm, ít sửa nhưng bỏ lỡ cả E04 và E08 |
| **L=2 phút** | Accepted/corrected | Accepted/corrected | Too late | **320.00 USD** | Hai correction, giữ state lâu hơn |
| **L=5 phút** | Accepted/corrected | Accepted/corrected | Accepted/corrected | **330.00 USD** | Nhận đủ fixture nhưng final muộn hơn, state giữ lâu hơn |

Với L=0, các khoản được tính là E01+E02=150 ở W0, và E03+E05+E07=130 ở W1: tổng 280. Với L=5, E06 được nhận vì khi nó tới watermark hiện có mới là 09:07, còn điều kiện final W0 là WM≥09:10; nhưng **điều đó không bảo đảm W1 đã final** tại cuối timeline (WM mới đạt 09:12, còn W1 cần WM≥09:15).

**Không gọi L=5 là “bảo đảm nhận đủ mọi dữ liệu”.** Nó chỉ đủ với mẫu quan sát này. Ngày khác có thể có event đến sau 30 phút, vài giờ hoặc nhiều ngày.

### So sánh theo mục tiêu đầu ra

| Yêu cầu | Gợi ý |
| --- | --- |
| Dashboard vận hành cần thấy số ngay | Early/provisional trigger; hiển thị nhãn có thể sửa |
| Báo cáo muốn ít cập nhật | Chọn grace đủ theo phân phối late data; final riêng |
| Tính toán có sink hỗ trợ upsert | Phát revision theo khóa window khi late event đến |
| Sink chỉ hỗ trợ append, consumer không xử lý correction | Chỉ xuất final hoặc chuyển sang bản ghi changelog có semantics rõ |
| Đối soát tài chính | Dùng snapshot/cutoff và quy trình correction/backfill; không dựa chỉ watermark |
| State/memory giới hạn | Giữ TTL hữu hạn, late side output có replay/rebuild |
| Độ trễ nguồn biến động theo ngày/partition | Quan sát lag distribution và đặt policy theo SLA, không chọn từ một ví dụ |

**Điểm mấu chốt:** Thay vì bắt buộc “nhanh hoặc đúng”, có thể công bố **hai lớp kết quả**: provisional sớm cho quan sát vận hành và final theo policy cho báo cáo chốt; kèm revision để mọi lần sửa có thể kiểm toán.

## 6. Provisional, correction và final phải có hợp đồng sink

Một window aggregate nên được nhận diện bằng khóa logic ổn định, ví dụ:

~~~text
(windowSpecVersion, windowStart, windowEnd, productId, currency)
~~~

Nếu aggregate ở mức toàn cửa sổ như fixture, không cần productId trong khóa, nhưng không được trộn hai loại output có phạm vi khác nhau.

Mỗi kết quả đã phát cần chứa ít nhất:

~~~text
windowKey
revision
sum
count
finality: PROVISIONAL | CORRECTION | FINAL
computedFromInputCutoff / referenceVersion / ruleVersion
publishedAt
~~~

**PROVISIONAL** cho biết dữ liệu còn có thể thay đổi. **CORRECTION** thay thế kết quả của chính windowKey ở revision trước (hoặc là một delta có hợp đồng rõ). **FINAL** cho biết cửa sổ đóng theo policy đã công bố, không có nghĩa bất kỳ nguồn nào cũng không thể phát hiện correction lịch sử về sau.

### Upsert toàn trạng thái và delta là hai mô hình khác

Ví dụ W0 đã công bố 150, nhận E04=20, rồi công bố W0=170:

**Upsert:** Sink lưu bản mới **sum=170, revision=2** theo khóa W0; bản rev1 bị thay thế về mặt view hiện hành.

**Delta:** Sink nhận **+20** ứng với E04, có operationId/revision để apply đúng một lần; snapshot W0 sẽ đạt 170 sau khi nhận delta thành công.

**Không được làm cả hai đồng thời** rồi cộng 170 thêm vào 150. Một sink append thuần không hỗ trợ diễn giải revision có thể hiển thị hai dòng và người đọc SUM nhầm thành 320.

### Khi một correction di chuyển đóng góp giữa nhóm

Nếu một event ban đầu được gán category A nhưng dimension hồi tố thay category sang B, cần **rút -amount từ A và thêm +amount vào B**, hoặc rebuild/upsert hai nhóm bị ảnh hưởng.

Watermark và allowed lateness là ranh giới thời gian; chúng **không tự xử lý** sự kiện update/delete hoặc dimension correction. Chính sách retraction, idempotency và version phải được thiết kế riêng.

## 7. Latency budget: Chờ dữ liệu trễ không phải yếu tố duy nhất

Thời điểm công bố thực tế có thể xấp xỉ:

\[
t_{\mathrm{publish}}
=
t_{\mathrm{trigger}}
+
t_{\mathrm{queue}}
+
t_{\mathrm{compute}}
+
t_{\mathrm{sink}}.
\]

Trong đó:

- **Trigger latency:** Khi nào watermark/timer cho phép emit.
- **Queue delay:** Thời gian bị giữ vì backlog hoặc backpressure.
- **Compute delay:** Thời gian gộp, serialize và kiểm tra output.
- **Sink delay:** Thời gian ghi và xác nhận dữ liệu đầu ra.

Một chính sách watermark tốt vẫn có thể tạo công bố chậm nếu sink mất 30 giây hoặc worker thiếu CPU. Ngược lại, tăng worker có thể giảm compute lag nhưng **không bù** cho một partition nguồn không gửi watermark hoặc một policy chờ quá dài.

### Công thức ước lượng độ đầy đủ theo độ trễ nguồn

Gọi \(D_a\) là độ trễ sự kiện từ event time tới arrival time. Nếu quan sát được phân phối của \(D_a\), phần đến trước một ngưỡng \(x\) có thể ước lượng bằng:

\[
F(x)=P(D_a\leq x).
\]

Chẳng hạn p95 arrival lag = 30 giây, p99 = 3 phút và p99,9 = 25 phút. Những số này chỉ là **ví dụ đo lường giả định**; cần đo thực tế theo nguồn/tenant/khu vực/giờ cao điểm.

**Không suy rằng allowed lateness L=3 phút sẽ luôn nhận đúng 99% sự kiện.** L được đo theo tiến độ watermark sau end, không trực tiếp theo arrivalLag; cả watermark strategy D, trigger time, idle partitions và throughput đều tham gia. Phân phối arrivalLag giúp chọn policy nhưng phải kiểm thử **trên event trace cùng watermark và trạng thái engine**.

### Ba mức SLA khác nhau

- **First-result SLA:** Ví dụ p95 window đầu tiên được hiển thị không quá 30 giây sau end.
- **Final-result SLA:** Ví dụ p99 window được chốt không quá 10 phút sau end.
- **Correction coverage:** Ví dụ các event ngoài grace được lưu side output để backfill trong ngày.

Không thể chỉ ghi một chỉ tiêu “latency < 2 phút” rồi cho rằng cả độ mới, độ đầy đủ và finality đều đạt.
## 8. Java 17: Mô phỏng công bố sớm, sửa kết quả và chốt cửa sổ

Ví dụ sau là **mô phỏng hữu hạn** bằng Java Collections và Stream API. Nó không kết nối Kafka/Flink hay triển khai watermark generator; lời gọi **onWatermark** được cấp thủ công đúng timeline phần 4.

Mô hình gồm:

- **WindowState:** sum, count, revision và trạng thái đã phát provisional/final của mỗi cửa sổ.
- **Seen eventIds:** Nhận diện replay để không tính lặp một thanh toán.
- **Accepted events:** Các event đã vào state, dùng đối soát ở cuối.
- **Late side output:** Các event đến sau final theo policy, chưa được cộng vào aggregate.
- **WindowOutput:** Thông điệp có key, revision và stage để consumer có thể upsert đúng.

Chính sách minh họa:

\[
\mathrm{firstPublish}\iff\mathrm{WM}\geq end
\]

\[
\mathrm{final}\iff\mathrm{WM}\geq end+2\mathrm{\ phút}.
\]

Nếu một event đến khi watermark đã đạt mốc final của cửa sổ thì nó được ghi nhận TOO_LATE. Nếu đã có provisional nhưng chưa final, event sẽ tăng state và phát CORRECTION. Replay được kiểm tra trước khi cập nhật, không sinh revision mới.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class WindowLatenessPolicyDemo {
    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration GRACE = Duration.ofMinutes(2);

    record Event(
        String eventId,
        String productId,
        Instant eventTime,
        BigDecimal amount
    ) {
        Event {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record WindowOutput(
        Instant windowStart,
        long revision,
        String stage,
        BigDecimal sum,
        long count
    ) {}

    static final class WindowState {
        BigDecimal sum = new BigDecimal("0.00");
        long count;
        long revision;
        boolean provisionalPublished;
        boolean finalPublished;
    }

    static final class Engine {
        // Đơn giản hóa: mọi nguồn cùng một watermark đã gộp.
        private Instant watermark =
            Instant.parse("2026-11-29T00:00:00Z");

        private final NavigableMap<Instant, WindowState> windows =
            new TreeMap<>();

        private final Map<String, Event> seen = new HashMap<>();
        private final List<Event> acceptedEvents = new ArrayList<>();
        private final List<Event> lateEvents = new ArrayList<>();
        private final List<WindowOutput> published = new ArrayList<>();

        private long received;
        private long replays;
        private long correctedLateEvents;

        static Instant startFor(Instant eventTime) {
            long startEpoch = Math.multiplyExact(
                Math.floorDiv(eventTime.getEpochSecond(), 300L),
                300L
            );
            return Instant.ofEpochSecond(startEpoch);
        }

        private void emit(
                Instant start, WindowState state, String stage) {
            state.revision++;
            WindowOutput output = new WindowOutput(
                start, state.revision,
                stage, state.sum, state.count
            );
            published.add(output);

            System.out.println(
                stage + " window=" + start
                + " rev=" + output.revision()
                + " sum=" + output.sum()
                + " count=" + output.count()
            );
        }

        void onEvent(Event event) {
            Objects.requireNonNull(event);
            received++;

            Event previous = seen.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                replays++;
                return;
            }

            Instant start = startFor(event.eventTime());
            Instant end = start.plus(WINDOW);
            Instant finalBoundary = end.plus(GRACE);

            // Không tạo state mới cho cửa sổ đã final.
            if (!watermark.isBefore(finalBoundary)) {
                lateEvents.add(event);
                System.out.println(
                    "TOO_LATE eventId=" + event.eventId()
                );
                return;
            }

            WindowState state = windows.computeIfAbsent(
                start, ignored -> new WindowState()
            );
            seen.put(event.eventId(), event);
            acceptedEvents.add(event);

            state.sum = state.sum.add(event.amount());
            state.count = Math.addExact(state.count, 1L);

            // Event đến sau on-time trigger nhưng trước final.
            if (state.provisionalPublished) {
                correctedLateEvents++;
                emit(start, state, "CORRECTION");
            }
        }

        void onWatermark(Instant nextWatermark) {
            Objects.requireNonNull(nextWatermark);
            if (nextWatermark.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "Watermark must not decrease"
                );
            }
            watermark = nextWatermark;

            for (Map.Entry<Instant, WindowState> entry
                    : windows.entrySet()) {
                Instant start = entry.getKey();
                Instant end = start.plus(WINDOW);
                WindowState state = entry.getValue();

                if (!state.provisionalPublished
                        && !watermark.isBefore(end)) {
                    state.provisionalPublished = true;
                    emit(start, state, "PROVISIONAL");
                }

                if (!state.finalPublished
                        && !watermark.isBefore(end.plus(GRACE))) {
                    state.finalPublished = true;
                    emit(start, state, "FINAL");
                }
            }
        }

        void printSummary() {
            long accepted = acceptedEvents.size();
            long late = lateEvents.size();

            BigDecimal total = windows.values().stream()
                .map(state -> state.sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            Map<String, BigDecimal> byProduct =
                acceptedEvents.stream().collect(
                    Collectors.groupingBy(
                        Event::productId,
                        TreeMap::new,
                        Collectors.reducing(
                            BigDecimal.ZERO,
                            Event::amount,
                            BigDecimal::add
                        )
                    )
                );

            long finalWindows = windows.values().stream()
                .filter(state -> state.finalPublished)
                .count();

            if (received != accepted + replays + late
                    || accepted != 7
                    || replays != 1
                    || late != 1
                    || correctedLateEvents != 2
                    || finalWindows != 2
                    || published.size() != 6
                    || total.compareTo(
                        new BigDecimal("320.00")
                    ) != 0
                    || byProduct.get("A").compareTo(
                        new BigDecimal("220.00")
                    ) != 0
                    || byProduct.get("B").compareTo(
                        new BigDecimal("100.00")
                    ) != 0) {
                throw new AssertionError(
                    "Window accounting mismatch"
                );
            }

            System.out.println(
                "received=" + received
                + ", accepted=" + accepted
                + ", replay=" + replays
                + ", tooLate=" + late
            );
            System.out.println("byProduct=" + byProduct);
            System.out.println("acceptedTotal=" + total);
            System.out.println(
                "finalWindows=" + finalWindows
                + ", outputRevisions=" + published.size()
            );
        }
    }

    static Instant at(String time) {
        return Instant.parse(
            "2026-11-29T" + time + "Z"
        );
    }

    static Event e(
            String id, String product,
            String eventTime, String amount) {
        return new Event(
            id, product, at(eventTime), new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // Arrival sequence; watermark là tín hiệu riêng.
        engine.onEvent(e("E01","A","09:01:00","100.00"));
        engine.onEvent(e("E02","A","09:03:00","50.00"));
        engine.onEvent(e("E03","B","09:06:00","40.00"));

        // W0 first result = 150.00.
        engine.onWatermark(at("09:05:00"));

        // E04 late relative to watermark, còn trong grace.
        engine.onEvent(e("E04","A","09:04:30","20.00"));

        engine.onEvent(e("E05","A","09:08:00","30.00"));
        engine.onEvent(e("E02","A","09:03:00","50.00"));
        engine.onEvent(e("E07","B","09:09:10","60.00"));

        // W0 end + 2 minutes: chốt 170.00.
        engine.onWatermark(at("09:07:00"));

        // E06 thuộc W0 nhưng đến sau khi W0 final.
        engine.onEvent(e("E06","A","09:04:50","10.00"));

        // W1 first result = 130.00.
        engine.onWatermark(at("09:10:00"));

        // E08 sửa W1 thành 150.00 trước final.
        engine.onEvent(e("E08","A","09:07:10","20.00"));

        engine.onWatermark(at("09:12:00"));
        engine.printSummary();
    }
}
~~~

Các dòng đầu ra quan trọng:

~~~text
PROVISIONAL window=2026-11-29T09:00:00Z rev=1 sum=150.00 count=2
CORRECTION window=2026-11-29T09:00:00Z rev=2 sum=170.00 count=3
FINAL window=2026-11-29T09:00:00Z rev=3 sum=170.00 count=3
TOO_LATE eventId=E06
PROVISIONAL window=2026-11-29T09:05:00Z rev=1 sum=130.00 count=3
CORRECTION window=2026-11-29T09:05:00Z rev=2 sum=150.00 count=4
FINAL window=2026-11-29T09:05:00Z rev=3 sum=150.00 count=4
received=9, accepted=7, replay=1, tooLate=1
byProduct={A=220.00, B=100.00}
acceptedTotal=320.00
finalWindows=2, outputRevisions=6
~~~

### Học được gì từ chương trình?

1. **Window key lấy từ eventTime, không phải thời điểm nhận:** E04 vẫn cập nhật W0 dù được xử lý sau 09:07.
2. **Có hai ranh giới watermark:** WM≥end kích hoạt provisional; WM≥end+grace kích hoạt final.
3. **Đổi state sau khi công bố phải sinh revision:** E04 và E08 tạo correction, không được chỉ sửa Map nội bộ rồi để sink cũ sai.
4. **Replay không làm tăng sum/count:** E02 xuất hiện hai lần với cùng eventId/payload, nhưng chỉ được tính một lần.
5. **E06 không tự biến mất:** Được đưa vào late side output để có cơ sở backfill hoặc điều tra.
6. **Stream API trong printSummary là thao tác trên tập hữu hạn:** groupingBy/reducing dùng để đối soát sản phẩm; engine giả lập cửa sổ bằng Map và các lời gọi theo trình tự.
7. **Output revisions không phải số event:** Có 6 lần công bố trạng thái cửa sổ nhưng chỉ 7 event được chấp nhận; không dùng số revisions để tính số giao dịch.
8. **Final theo policy chứ không phải tuyệt đối:** 330.00 USD trên toàn bộ 8 eventIds khác với 320.00 USD đã chốt theo L=2 phút.

### Giới hạn quan trọng

- Đây là chương trình minh họa; **không có broker, watermark generator, network, checkpoint bền vững hoặc sink giao dịch**.
- Mã giữ state của mọi cửa sổ đã final để dễ đọc và kiểm chứng. Production phải có retention/cleanup và chính sách khôi phục.
- Mã dùng một watermark tổng hợp. Hệ phân tán thường phải xử lý **nhiều input partitions** và watermark/idle status riêng.
- Bản E06 được ghi trong List bộ nhớ; production phải ghi late side output bền vững trước khi xác nhận source progress.
- Bài học không yêu cầu chạy vòng kiểm thử/QA Java production ở bước viết tài liệu; mã phải được kiểm tra lại trong bước QA chuyên môn.

## 9. Kết quả sớm có thể đáp ứng latency mà vẫn giữ khả năng sửa

Có nhiều chiến lược phát kết quả:

| Chiến lược | Thời điểm | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Chỉ phát final | WM≥end+L | Consumer đơn giản, ít revisions | Freshness thấp, khó đáp ứng dashboard |
| Phát ở WM≥end rồi final | Hai giai đoạn | Người xem có số sớm, vẫn hỗ trợ correction | Sink phải ghi đè/update |
| Early trigger theo processing time | Ví dụ mỗi 30 giây trong window | Gần thời gian thực | Nhiều revisions, kết quả tạm đổi liên tục |
| Count trigger | Ví dụ mỗi 1.000 event | Giảm số lần phát theo lượng event | Nguồn ít event thì kết quả chậm |
| Hybrid trigger | Theo thời gian hoặc số event | Phù hợp tải biến động | Chính sách phức tạp, dễ tăng áp lực sink |
| Final rồi backfill revision lịch sử | Ngoài grace | Giữ latency ổn định, vẫn có đường sửa | Cần workflow audit và nhất quán revision |

**Provisional không phải một lỗi tính toán.** Nó là một cam kết sản phẩm: “Kết quả hiện tại dựa trên dữ liệu đã nhận và có thể được cập nhật.” Khi UI/consumer hiểu hợp đồng đó, có thể giảm độ trễ hiển thị mà không phải loại bỏ toàn bộ late events.

### Gắn nhãn trong dashboard

Một widget doanh thu có thể hiển thị:

~~~text
09:00–09:05 (UTC)
Doanh thu hiện tại: 170.00 USD
Trạng thái: PROVISIONAL
Đã sửa: 1 lần
Watermark quan sát: 09:05:00 UTC
Revision: 2
~~~

Khi final, trạng thái đổi thành FINAL với revision mới. Đừng ẩn trạng thái provisional hoặc dùng từ “đã chốt” khi cửa sổ còn nhận correction.

### Không phát hai loại kết quả tới một sink mà không có version

Nếu một API chỉ chấp nhận append, phát provisional=150 rồi correction=170 thành hai dòng độc lập có thể khiến báo cáo SUM thành 320. Giải pháp là:

- Upsert theo windowKey, chỉ giữ revision mới nhất.
- Changelog có before/after hoặc delta có operationId.
- Append-only log chứa đủ revision metadata, downstream materialize “latest per key” trước khi SUM.
- Chỉ phát final cho nơi không hỗ trợ cập nhật.

**Revision phải tăng đơn điệu theo khóa logic** hoặc có một cơ chế version/ordering tương đương. Trong phân tán, không chỉ dựa vào processing timestamp để quyết định phiên bản nào là mới nhất khi clock giữa các máy có thể lệch.

## 10. Event-time lateness khác việc áp dụng correction nghiệp vụ

Dữ liệu đến trễ có thể là:

- **Sự kiện mới chưa từng xử lý:** Ví dụ E04 đến sau watermark nhưng trước final.
- **Bản replay:** Ví dụ E02 đến lại; không làm tăng sum/count.
- **Update/delete một fact đã thấy:** Cần rút đóng góp cũ hoặc thay phiên bản hiện hành.
- **Dimension/reference correction:** Một JOIN làm nhóm của fact quá khứ thay đổi.
- **Bản ghi lỗi được sửa:** Sự kiện từng vào quarantine, nay có bản canonical hợp lệ.

Độ trễ và tính hợp lệ là hai trục độc lập. Một event đến sớm vẫn có thể sai schema. Một replay đến rất muộn vẫn là cùng sự kiện logic; không được cộng một lần nữa chỉ vì dedup state đã hết hạn.

### Ví dụ sửa amount sau khi đã chốt

Giả sử E01 ban đầu amount=100, sau đó có sự kiện correction hợp lệ đưa amount về 90. Nếu báo cáo W0 đã final 170 thì số đúng sau correction là **160**.

Không thể chỉ cộng 90 lên tổng thành 260. Hệ thống cần:

\[
\Delta=90-100=-10.
\]

Cách thực hiện tùy policy: reopen window, phát revision mới của W0, ghi một adjustment riêng, hoặc chạy batch rebuild và thay output theo cutoff. **Finality của streaming là cam kết theo quy tắc vận hành**, không tự cấm hoặc tự giải quyết mọi điều chỉnh nghiệp vụ lịch sử.

### Sửa khóa window hoặc grouping dimension

Nếu sửa eventTime của một giao dịch từ 09:04:50 thành 09:05:10, bản ghi đổi từ W0 sang W1. Cần **rút đóng góp khỏi W0** và **thêm vào W1** rồi công bố cả hai nhóm bị ảnh hưởng; không chỉ ghi thêm vào W1.

Nếu productId/currency/category đổi theo nguồn authoritative, cần xử lý tương tự trên khóa nhóm cũ và mới. Đây là lý do trạng thái phiên bản và lineage quan trọng khi late correction vượt quá window TTL.

## 11. Chọn mức chờ dựa trên đo lường, không đoán cảm tính

Dữ liệu quan sát cần phân biệt các loại lag:

- **Arrival lag theo event time:** Độ trễ nguồn gửi sự kiện.
- **Watermark lag:** Mức event time mà pipeline chưa coi là đã tiến tới.
- **First publish lag:** Thời gian thật từ windowEnd đến bản đầu tiên.
- **Final publish lag:** Thời gian thật từ windowEnd đến bản final.
- **Correction count:** Số lần một window cần sửa sau bản đầu.
- **Late rejected count:** Số event bị loại khỏi window theo policy.
- **Backfill delay:** Thời gian từ phát hiện bản late tới khi correction/rebuild có hiệu lực.

Một kế hoạch điều chỉnh L nên:

1. Thu thập histogram/quantiles arrival lag theo nguồn, partition, tenant hoặc loại sự kiện nếu có ý nghĩa.
2. Chạy replay các event trace thật theo **watermark strategy** đang dự định, thử nhiều giá trị D và L.
3. Đo tỷ lệ giá trị tiền/count bị mất khỏi bản final, **không chỉ tỷ lệ số event**: một giao dịch muộn lớn có thể quan trọng hơn hàng nghìn giao dịch nhỏ.
4. Đo số revisions/cửa sổ, write amplification và chi phí state.
5. Đo p95/p99 publication lag của cả provisional và final.
6. Thử nguồn bị idle, một partition chậm, traffic burst và backpressure.
7. Chọn chính sách đáp ứng SLA và có tuyến correction ngoài grace.
8. Ghi phiên bản policy để báo cáo lịch sử có thể giải thích được.

### Khác biệt giữa tỷ lệ late events và độ lệch tiền

Trong fixture L=2 phút, chỉ **1/8 eventIds** đến sau final (12,5%), nhưng amount của nó là **10/330 USD ≈ 3,03%** tổng giá trị sự kiện logic của fixture. Không được kết luận “mất 12,5% doanh thu” từ tỷ lệ đếm.

Một workload thật có thể ngược lại: chỉ 0,1% events đến muộn nhưng chiếm 30% giá trị. Nên theo dõi **count completeness** và **value completeness** riêng, trên cùng snapshot/cutoff có cơ sở đối soát.

### Không so p99 với L như một phép đảm bảo

Nếu p99 arrival lag là 3 phút, L=3 phút **không suy ra** final nhận đúng 99% sự kiện. Một bản tin có arrival lag 4 phút vẫn có thể tới trước WM đạt end+L nếu nguồn chậm; một bản có arrival lag 2 phút vẫn có thể trễ so với watermark khi watermark được đẩy nhanh bởi partition khác hoặc timestamp nguồn bị lệch.

Lấy kết luận từ **mô phỏng chính sách trên trace** và các giả định nguồn, không từ một con số quantile đứng riêng lẻ.
## 12. Phân tán: Watermark của nhiều partition và tình trạng idle

Trong hệ phân tán, dữ liệu có thể đến qua nhiều source partitions hoặc nhiều luồng đầu vào. Mỗi partition có tốc độ tiến, sự kiện đến muộn và thời điểm tạm ngưng khác nhau.

Một cách kết hợp watermark phổ biến là:

\[
\mathrm{WM}_{\mathrm{operator}}
=
\min(\mathrm{WM}_1,\mathrm{WM}_2,\ldots,\mathrm{WM}_n)
\]

trên **những đầu vào còn hoạt động**, theo semantics của engine. Điều này giúp không chốt một cửa sổ quá sớm khi một input còn có khả năng gửi sự kiện cũ.

Ví dụ:

| Input | Watermark | Trạng thái | Tác động |
| --- | --- | --- | --- |
| Partition 0 | 09:12 | Active | Đã tiến xa |
| Partition 1 | 09:06 | Active | Còn có thể nhận sự kiện cũ |
| Partition 2 | 09:11 | Active | Đã tiến xa |
| **Operator** | **09:06** | | W0 chưa đạt mốc final 09:07 nếu L=2 |

Dù hai partition đã đi xa, partition 1 vẫn giữ operator watermark ở 09:06 và trì hoãn final W0. Đây có thể là **đúng để bảo toàn dữ liệu**, không nhất thiết là lỗi thuật toán.

### Khi partition ngừng gửi dữ liệu

Nếu partition 1 không có bản tin trong nhiều giờ, watermark min có thể đứng yên mãi. Một số engine có **idle detection** cho phép tạm loại một nguồn được xác định idle khỏi phép lấy min. Khi partition hoạt động trở lại, engine cần xử lý đúng eventTime cũ theo late policy.

**Đánh dấu idle quá sớm có thể làm cửa sổ chốt quá sớm.** Đánh dấu quá muộn làm tăng publication latency và state retention. Vì vậy idle timeout cũng là một tham số trong đánh đổi độ mới–độ đầy đủ.

### Repartition và scale out

Khi tăng hoặc giảm số worker:

- Keyed state của (product,window) phải chuyển tới owner mới hoặc được khôi phục đúng.
- Source positions, watermark state và pending timers phải nhất quán với checkpoint.
- Không được phát hai revision khác nhau cùng số thứ tự từ hai worker còn tranh chấp ownership.
- Source partitions có thể được đọc bởi worker khác, nhưng việc chốt window phải dựa trên tiến độ phù hợp.
- Tính kết hợp của sum/count cho phép local aggregation, song **finality và revision ordering** vẫn cần điều phối.

Một phép gộp partial sums chính xác chưa bảo đảm kết quả cuối đúng nếu một partition bị bỏ qua do idle/fencing sai hoặc phát late events sau khi cleanup quá sớm.

## 13. State TTL, dedup retention và chi phí chờ

Khi cho phép cập nhật một cửa sổ thêm L phút theo watermark, processor có thể cần giữ:

1. **Aggregate state:** sum/count và revision hiện hành của window.
2. **Dedup state:** Những eventId đã thấy, để replay không nhân kết quả.
3. **Pending timer state:** Điều kiện phát provisional và final.
4. **Sink coordination:** Thông tin revision nào đã ghi thành công.
5. **Lineage/correction metadata:** Khả năng dựng lại kết quả khi dữ liệu thay đổi ngoài grace.

Các phần này có **vòng đời khác nhau**. Không đặt TTL của mọi thứ bằng L mà không phân tích.

### Ước lượng bộ nhớ

Giả sử có:

- **2.000 khóa nhóm mới/phút** thuộc những cửa sổ chưa chốt.
- Một trạng thái tổng hợp tạm chiếm **200 byte/khóa**, chỉ là giả định minh họa.
- Tính khoảng giữ bổ sung theo wall-clock tương đương **10 phút** trong tải ổn định.

Số state keys tạm khoảng:

\[
K \approx 2.000 \times 10=20.000.
\]

Bộ nhớ riêng state value vào khoảng:

\[
20.000\times200=4.000.000\ \mathrm{bytes}
\approx3,81\ \mathrm{MiB}.
\]

Con số này chưa tính key objects, index, RocksDB/storage overhead, timer, checkpoint, phiên bản output, serialization hay **dedup IDs**. Nếu window hopping làm một event thuộc nhiều cửa sổ, tổng số state keys có thể cao hơn đáng kể.

**Không hiểu công thức là mọi hệ giữ đúng 10 phút thực:** watermark có thể đình trệ; một window có thể tồn tại lâu hơn nhiều theo đồng hồ thật. Vì vậy cần đo cả **active windows**, **oldest pending window age** và **state bytes**, không chỉ độ dài L.

### TTL của dedup là một bài toán khác

Nếu E02 có thể được replay sau 24 giờ, nhưng seenEventIds bị xóa sau 2 phút, bộ lọc dedup trong demo sẽ không thể nhận diện bản gửi lại đó nếu window còn mở hoặc bị reopen.

Có thể dùng:

- State dedup giữ theo replay horizon đã cam kết.
- Idempotent key bền vững ở sink, kết hợp retention hợp lý.
- Snapshot/changelog để phục hồi đúng sau TTL.
- Một tuyến backfill có kiểm tra event identity trên dữ liệu lịch sử.

**Window finality không đồng nghĩa dedup state có thể bị xóa ngay lập tức trong mọi pipeline.** Việc dọn state phải xét những tác động còn có thể đến các đầu ra khác.

### Nếu late side output cũng đầy

Một event đã bị loại khỏi window nhưng chưa được ghi thành công vào late/quarantine sink không nên được coi là “xử lý xong” chỉ vì aggregate không nhận nó. Đường ghi quyết định quá muộn cần được theo dõi, retry hoặc fail an toàn theo hợp đồng.

## 14. Batch đối soát và streaming provisional có thể cùng tồn tại

Một kiến trúc thực tế có thể tách hai đường tính toán trên **cùng dữ liệu logic**:

~~~mermaid
flowchart TD
    A["Event log + immutable snapshots"] --> B["Streaming processor"]
    A --> C["Batch reconciliation"]
    B --> D["Provisional windows"]
    C --> E["Validated historical totals"]
    D --> F["Serving / dashboard"]
    E --> F
    E --> G["Corrections + audit"]
~~~

**Streaming path:** Cập nhật nhanh các cửa sổ chưa final, dùng watermark, allowed lateness, revision và state store. Kết quả phục vụ dashboard hoặc cảnh báo vận hành.

**Batch path:** Đọc snapshot/cutoff đã xác định, dedup theo eventId, xử lý correction và join reference theo phiên bản; dựng lại tổng chính xác theo hợp đồng. Sau validation, có thể xuất bản một revision đối soát cho các window cũ.

### So sánh cùng một fixture

Với dữ liệu phần 4:

- Streaming L=2: tổng các window đã chốt theo policy là **320.00 USD**.
- Batch trên toàn bộ **8 eventIds duy nhất** (và chấp nhận E06) có tổng **330.00 USD**.
- Khác biệt **10.00 USD** được giải thích bằng late side event E06, không phải “lỗi bí ẩn” hay khoản thanh toán thiếu danh tính.
- Nếu batch dùng **cùng cutoff/late policy** với streaming thì oracle so sánh phải áp chính sách giống nhau; không được đòi hai tập đầu vào khác nhau cho cùng một tổng.

Cần ghi rõ **as-of input snapshot**, **ruleVersion**, **referenceVersion**, **event-time cutoff** và **watermark/allowed lateness policy** khi báo cáo kết quả. Nếu không, con số 320 và 330 có thể đều hợp lệ trong hai phạm vi khác nhau nhưng bị hiểu lầm thành mâu thuẫn.

### Backfill không phải thao tác lùi offset của consumer chính

Một job correction nên có source snapshot/range và output revision riêng. Không tự đưa committed offsets của pipeline trực tiếp về đầu nguồn để tính lại lịch sử nếu không có giao thức để tránh trùng lặp hoặc gián đoạn dữ liệu mới.

## 15. Backpressure ảnh hưởng cả freshness và finality

Tốc độ nguồn, toán tử và sink có thể khác nhau. Khi nguồn gửi nhanh hơn downstream, queue tăng, làm sự kiện đến processor chậm hơn và kéo dài publication latency, dù watermark policy vốn cho phép công bố sớm.

Giả sử:

- Nguồn đưa tới **10.000 event/s**.
- Pipeline và sink chỉ xử lý/commit **8.000 event/s**.
- Không có cơ chế điều tiết, phân phối tải hay bỏ event có hợp đồng.

Backlog tăng xấp xỉ:

\[
10.000-8.000=2.000\ \mathrm{event/s}.
\]

Sau 5 phút:

\[
Q\approx2.000\times300=600.000\ \mathrm{events}.
\]

Một backlog như vậy có thể khiến các sự kiện đến muộn đối với **thời điểm xử lý**, dù nguồn đã phát chúng sớm. Tăng L để che việc hệ thống quá tải có thể tiếp tục làm state phình to và không giải quyết nút nghẽn.

### Biện pháp vận hành

| Biện pháp | Tác dụng | Lưu ý |
| --- | --- | --- |
| Bounded queues | Giới hạn RAM của event inflight | Cần backpressure hoặc lưu bền vững khi đầy |
| Backpressure về nguồn | Giảm nhịp nhận cho phù hợp downstream | Tăng source lag; theo dõi sự kiện còn trong broker |
| Local combine | Giảm shuffle với aggregate có phép merge đúng | Không thay semantics window/correction |
| Repartition theo khóa | Phân phối việc gộp theo group | Hot key có thể vẫn gây nghẽn |
| Batching sink | Giảm overhead lần ghi | Giới hạn transaction/latency |
| Retry with backoff | Chống retry storm khi sink lỗi | Phải idempotent |
| Tách late side output | Không chặn nhánh chính nếu có cơ chế durable riêng | Không được bỏ dữ liệu khi side output đầy |
| Alert trên lag/watermark stall | Phát hiện độ trễ trước SLA | Phân biệt vấn đề nguồn với policy chờ |

**Không tăng watermark giả để làm dashboard có vẻ nhanh hơn.** Điều đó có thể chốt sai các cửa sổ và chuyển sự kiện hợp lệ vào late side output. Cần xử lý tận gốc throughput, idle partitions, event-time quality hoặc sink lag.

## 16. Phục hồi, checkpoint và exactly-once effect

Một window W0 đã công bố sum=150, sau đó nhận E04=20 và chuẩn bị revision 2 = 170. Worker crash có thể xảy ra:

1. Trước khi cập nhật state.
2. Sau khi cập nhật state nhưng trước checkpoint.
3. Sau khi sink nhận revision 2 nhưng trước khi xác nhận source offset.
4. Sau checkpoint nhưng sink chưa ghi revision 2.
5. Sau final output nhưng trước khi dọn state.

Nếu không phối hợp đúng, có thể gặp:

- **Đếm lặp:** Replay E04 làm sum từ 170 lên 190.
- **Mất update:** Source position tiến qua E04 nhưng state/sink vẫn 150.
- **Thứ tự revision sai:** Sink đang 170 bị ghi đè bởi bản 150 từ worker cũ.
- **Đóng cửa sổ sai:** Sau restore, engine phát lại FINAL nhưng consumer append thêm một bản tổng.
- **Mất late event:** E06 bị tính quá muộn nhưng side output chưa commit.

### Giao thức tối thiểu cần nêu

- **Source identity/position:** Dữ liệu nào đã được đọc, partition/offset hoặc file/cursor nào.
- **State checkpoint:** Sum, count, seen eventIds, window timers, watermark và revision đã được gắn với cùng ranh giới.
- **Sink operation:** Upsert (windowKey, revision) có version check hoặc một giao dịch/append-log có protocol phù hợp.
- **Side output:** Dữ liệu late/invalid được commit theo cơ chế có thể retry.
- **Recovery:** Đọc lại từ checkpoint tương ứng, không ghi đè revision mới bằng bản cũ.
- **Fencing/lease:** Worker mất quyền không được publish tiếp từ state cũ.

**Tính kết hợp của phép sum không tự mang lại exactly-once effect.** Cùng E04 cộng hai lần vẫn cho tổng toán học đúng của tập **sai**. Dedup event identity và sink idempotency là những yêu cầu riêng.

### Các lựa chọn sink

| Kiểu sink | Cách ghi hợp lý | Bẫy |
| --- | --- | --- |
| Key-value/database | Upsert theo windowKey, revision tăng | Ghi đè revision mới bằng bản cũ |
| Changelog log | Key + before/after hoặc delta + operationId | Consumer áp delta hai lần |
| Append-only data lake | Partition/revision + materialized latest view | SUM mọi revision như giao dịch |
| Dashboard API | PUT/replace giá trị theo key, status provisional/final | Một retry gửi hai lần làm tăng số liệu |
| Alerting | Event trigger riêng với dedup/rule | Phát cảnh báo lặp khi correction |

Với hệ tài chính, **revision chỉ dùng để sửa output đã tính**, không có nghĩa được thay đổi tiền gốc tùy ý. Cần truy lại eventIds, source snapshot và luật nghiệp vụ đứng sau từng revision.

## 17. Metrics để điều chỉnh chính sách chờ

Tách **event metrics**, **window metrics** và **hệ thống vận hành**:

| Metric | Đơn vị / ý nghĩa | Lưu ý |
| --- | --- | --- |
| events_received_total | Số message nhận | Bao gồm retry/replay |
| events_unique_accepted_total | Số event logic được cộng vào state | Sau dedup |
| events_replay_total | Số bản phát lại | Không phải doanh thu |
| events_too_late_total | Số event ngoài grace | Cần side output |
| events_too_late_value | Giá trị của late event theo currency | Không cộng lẫn tiền tệ |
| windows_provisional_published_total | Số lần phát provisional | Không phải số window unique |
| windows_corrections_total | Số revision sửa | Có thể nhiều lần/cửa sổ |
| windows_finalized_total | Số window chốt theo policy | Không chứng minh dữ liệu nguồn hoàn toàn đầy đủ |
| window_first_publish_lag_seconds | Latency thật của bản đầu | So p95/p99 với SLA |
| window_final_publish_lag_seconds | Latency thật của final | Chịu ảnh hưởng WM và sink |
| window_state_bytes | Bộ nhớ/trạng thái đang giữ | Cần theo key/window |
| watermark_lag_seconds | Độ trễ event time của WM theo định nghĩa engine | Không đồng nghĩa source offset lag |
| oldest_open_window_age_seconds | Tuổi cửa sổ chưa chốt | Phát hiện WM stall |
| backfill_correction_total | Số sửa lịch sử ngoài grace | Theo policy |
| checkpoint_failures_total | Số checkpoint lỗi | Theo runtime |
| sink_retry_total | Lần thử ghi lại | Có thể > số output logic |

**Không dùng eventId, productId có cardinality cao làm nhãn metric tùy tiện.** Chi tiết cần nằm trong log/lineage hoặc bảng kiểm toán có phân quyền. Cần nhóm theo nguồn/partition, window policy version và currency khi phù hợp để không làm metric tăng kích thước vô hạn.

### Báo cáo đánh giá một chính sách

Một bảng tóm tắt thử nghiệm có thể có:

~~~text
policyVersion: window-5m-grace-2m-r1
eventTimeZone: UTC
windowType: tumbling
windowSize: PT5M
firstTrigger: watermark >= windowEnd
finalTrigger: watermark >= windowEnd + PT2M
rawMessages: 9
uniqueEventIds: 8
acceptedEvents: 7
replayMessages: 1
tooLateEvents: 1
acceptedValueUSD: 320.00
tooLateValueUSD: 10.00
finalWindowCount: 2
publishedWindowRevisions: 6
oracleAllUniqueValueUSD: 330.00
~~~

Đây là **fixture minh họa**. Báo cáo production cần thêm nguồn dữ liệu, snapshot/cutoff, số liệu latency được đo, phân phối lateness, version của watermark generator và bằng chứng validation.

## 18. Bộ kiểm thử boundary, lateness, replay và recovery

| Kiểm thử | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Cửa sổ bắt đầu | eventTime=09:00:00 | Thuộc W0 |
| Ngay trước end | eventTime=09:04:59.999 | Thuộc W0 |
| Đúng end | eventTime=09:05:00 | Thuộc W1 |
| On-time trigger | WM đạt 09:05 | Phát W0 provisional |
| E04 tới sau provisional | 09:04:30 ở WM=09:05, L=2 | Nhận và sửa W0 150→170 |
| L=0 | WM=09:05 đã final W0 | E04 đi late side |
| L=2: final W0 | WM=09:07 | W0 FINAL=170 |
| E06 sau final W0 | EventTime 09:04:50, WM=09:07 | TOO_LATE, không cộng 10 |
| E08 sau provisional W1 | EventTime 09:07:10, WM=09:10 | Nhận và sửa W1 130→150 |
| Final W1 | WM=09:12 | W1 FINAL=150 |
| Replay E02 | Cùng eventId + payload | Không tăng sum/count, không sinh revision |
| Conflict cùng eventId | Payload khác | Báo conflict, không tự chọn |
| No-event window | Không có sự kiện thuộc window | Không tự có output nếu engine không tạo window rỗng; contract phải rõ |
| WM không tiến | Một partition chậm/idle | Delay final, quan sát lag |
| WM nhảy qua end+grace | Không thấy WM trung gian | Engine phát/đóng theo semantics xác định; không bỏ cửa sổ đang có |
| WM giảm | Watermark mới nhỏ hơn cũ | Không được làm thời gian logic chạy ngược tùy tiện |
| Side output ghi lỗi | TOO_LATE E06, sink side lỗi | Không xác nhận hoàn tất khi chưa có quyết định bền vững |
| Two workers cùng key | Rebalance/fencing race | Một revision latest có hiệu lực |
| Crash sau sink write trước ACK | Replay output/event | Không cộng lần hai |
| Sink nhận revision 1 sau revision 2 | Out-of-order output | Latest revision vẫn là 2 |
| Correction amount sau final | E01 100→90 | Revision/backfill W0 170→160 |
| EventTime correction đổi window | 09:04:50→09:05:10 | Rút W0, thêm W1 |
| Thay timezone | Ngày/cửa sổ calendar | Áp ZoneId và boundary đúng |
| Đổi L | 0→2→5 phút | Tổng accepted trên trace 280→320→330 |
| Phân tán nhiều partitions | WM = min active inputs theo engine | Không final khi một active partition chưa qua boundary |
| Backpressure | Sink 8k/s, nguồn 10k/s | Lag/queue được giám sát, không “nhảy” WM |
| Batch reconciliation | Toàn bộ 8 eventIds duy nhất | Tổng 330 USD, giải thích chênh 10 |

### Invariant 1: Bảo toàn thông điệp theo quyết định

Với fixture và chính sách L=2 phút:

\[
N_{\mathrm{received}}
=
N_{\mathrm{accepted}}+
N_{\mathrm{replays}}+
N_{\mathrm{tooLate}}
=7+1+1=9.
\]

Không được cộng bản replay vào accepted, cũng không được xóa một event too-late khỏi số bản tin được ghi nhận.

### Invariant 2: Tổng theo cửa sổ và sản phẩm

\[
\mathrm{sum}(W0)+\mathrm{sum}(W1)
=170+150=320.
\]

\[
\mathrm{sum}(A)+\mathrm{sum}(B)
=220+100=320.
\]

### Invariant 3: Provisional và final là các revision của cùng khóa

Với W0, có rev1=150, rev2=170, rev3=170 FINAL. Giá trị cuối là **170**, không phải 150+170+170. Cùng kiểu đối soát cho W1: 130→150→150 FINAL.

### Invariant 4: So sánh với oracle cùng tập đầu vào

Một batch oracle từ 8 eventIds duy nhất trả **330**. Streaming L=2 trả **320** và late side output giữ E06=10. Khi ghép kết quả accepted với late side (không tính replay):

\[
320+10=330.
\]

Công thức này chỉ đúng trong fixture với một currency và không có correction khác. Nó chứng minh **không mất dấu vết dữ liệu** dù chính sách không cho sửa window trong streaming sau final.

## 19. Bài thực hành từ khái niệm đến vận hành

### Bài 1 — Tách ba loại thời gian

Với E04 eventTime=09:04:30 và arrivalTime=09:07:20, xác định event window và arrival lag. Đặt tên đúng cho first publish lag của W0 tại 09:07:00.

**Đạt khi:** E04 thuộc W0, arrival lag=2 phút 50 giây; W0 first publish lag=2 phút theo đồng hồ mô phỏng.

### Bài 2 — So sánh L=0, 2 và 5

Dùng đúng chuỗi watermark và arrival của phần 4, tính tập event accepted, replay và too-late cho mỗi L; chỉ ra cửa sổ nào đã final tại WM=09:12.

**Đạt khi:** Accepted totals lần lượt 280, 320, 330 USD; L=5 vẫn chưa final W1 tại WM=09:12.

### Bài 3 — Chạy ví dụ Java 17

Biên dịch và chạy WindowLatenessPolicyDemo. Thêm một event thuộc W0 ngay trước WM final, rồi thêm một event khác sau WM final; kiểm tra số revision.

**Đạt khi:** Event trước final làm tăng state và tạo correction khi đã provisional; event sau final đi side output.

### Bài 4 — Hiển thị provisional trong dashboard

Thiết kế view của W0 có windowKey, revision, sum và trạng thái. Cho sink nhận rev2 trước rev1 do mạng.

**Đạt khi:** Consumer vẫn giữ sum=170, không ghi đè bằng rev1 và không cộng các snapshot vào nhau.

### Bài 5 — Watermark nhiều partitions

Cho WM0=09:12, WM1=09:06, WM2=09:11. Tính WM operator khi cả ba active. Sau đó giả lập partition 1 idle, thảo luận ảnh hưởng nếu nó gửi sự kiện cũ trở lại.

**Đạt khi:** WM operator ban đầu là 09:06; idle detection chỉ được dùng theo policy và late handling rõ.

### Bài 6 — State TTL và dedup

Cho replay E02 xuất hiện sau 24 giờ, khi window state đã cleanup. Thiết kế cách sink hoặc backfill xác nhận đây là sự kiện logic cũ, không phải doanh thu mới.

**Đạt khi:** Không đồng nhất window retention với identity/replay retention.

### Bài 7 — Micro-batch, late data và backpressure

Giả sử nguồn 10k event/s nhưng sink 8k event/s, đồng thời một partition tạm dừng watermark. Chọn row/byte/time caps và mô tả cách queue/backpressure tác động first/final publish lag.

**Đạt khi:** Không thay chunk boundary để “sửa” event-time window, không tự đẩy watermark qua dữ liệu chưa tới.

### Bài 8 — Reconciliation sau final

Dùng fixture 8 unique events, batch oracle 330. Thiết kế correction job xử lý E06=10 sau khi streaming W0 đã final=170 và xuất một revision lịch sử mới của W0=180.

**Đạt khi:** Có snapshot/cutoff, ruleVersion, revision và sink idempotency; tổng W0+W1 sau correction là 330, không cộng E06 hai lần.

## 20. Checklist cân bằng dữ liệu trễ và độ trễ công bố

- [ ] Xác định event time, ingestion time và processing time; kiểm tra nguồn timestamp và timezone.
- [ ] Định nghĩa window [start,end), loại tumbling/hopping/session và quy tắc ranh giới.
- [ ] Định nghĩa watermark strategy cùng ngữ nghĩa của các input partitions.
- [ ] Phân biệt watermark out-of-orderness bound D với allowed lateness L.
- [ ] Chốt first-result trigger, correction policy và finality trigger.
- [ ] Có SLA riêng cho first publish và final publish latency.
- [ ] Có số đo completeness theo count **và giá trị nghiệp vụ**, không chỉ một phần trăm.
- [ ] Đo arrival lag, watermark lag, source lag, sink lag và queue delay riêng.
- [ ] Không coi watermark hoặc TTL là chứng nhận dữ liệu nguồn đã tuyệt đối đầy đủ.
- [ ] Provisional có nhãn, revision và khóa output ổn định.
- [ ] Sink xử lý upsert/retraction/delta đúng ngữ nghĩa, không cộng các snapshot như event mới.
- [ ] EventId dedup và retention được xác định theo replay horizon.
- [ ] Side output lưu event quá muộn bền vững, có thể backfill/correction.
- [ ] Business update/delete và thay đổi JOIN/reference có đường sửa ngoài grace.
- [ ] Các bản sửa eventTime/group có thể rút đóng góp ở nhóm cũ và thêm nhóm mới.
- [ ] State TTL, pending windows, timers và checkpoint có giới hạn tài nguyên rõ.
- [ ] Multi-partition watermark, idle detection và rebalance được kiểm thử.
- [ ] Backpressure, bounded queues và sink retry không làm mất bản tin.
- [ ] Checkpoint chứa state/progress/watermark nhất quán; sink có idempotency/transaction phù hợp.
- [ ] Có crash tests trước/sau output, checkpoint, ACK và finalization.
- [ ] Batch oracle so được với streaming trên **cùng input scope và policy**.
- [ ] Truy vết ruleVersion, referenceVersion, input cutoff, windowKey và output revision.
- [ ] Khi thay L hoặc watermark strategy, đã đánh giá tác động lịch sử và cách giải thích báo cáo.
- [ ] Không tuyên bố “final tuyệt đối” khi vẫn cần reconciliation hoặc correction nghiệp vụ.

**Điểm cốt lõi:** **Chờ lâu hơn** thường giúp cửa sổ nhận thêm sự kiện trễ nhưng tốn state và trì hoãn finality; **chốt sớm hơn** giúp giảm độ trễ công bố nhưng tăng số sự kiện cần side output hoặc correction. Thay vì coi đây là lựa chọn chỉ có một đáp án, pipeline DATA_PROCESSING có thể phát **provisional sớm**, lưu **revision có thể cập nhật**, rồi **final theo policy** và có **batch reconciliation** cho dữ liệu ngoài grace. Kết quả đáng tin không chỉ đến từ việc chọn vài phút chờ, mà từ việc phân biệt event time với processing time, watermark với bằng chứng đầy đủ, dữ liệu đến muộn với replay, và phối hợp state, checkpoint, sink, backpressure cùng các bất biến kiểm chứng.





