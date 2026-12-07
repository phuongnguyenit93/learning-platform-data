# Khóa lệch tải, phân vùng nóng và phân phối lại công việc

> **Ý chính:** Trong hệ thống dataflow phân tán, chia dữ liệu thành nhiều partition không đồng nghĩa tải sẽ được chia đều. Một vài key có thể tạo ra phần lớn record, byte hoặc chi phí xử lý, khiến một subtask trở thành điểm nghẽn trong khi các worker khác còn rảnh. Muốn xử lý skew, cần đo tải theo key và partition, chọn cách phân vùng phù hợp, tách hoặc tổng hợp key nóng khi semantics cho phép, rồi phân phối lại công việc và state có kiểm soát.

Bài học thuộc chương **Thực thi phân tán** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối phân vùng nóng với đồ thị dataflow, pipeline, lập lịch, ghép luồng, backpressure và xử lý phân tán. Trọng tâm là nhận diện data skew, hiểu vì sao tăng parallelism đơn thuần thường không giải quyết được hot key, và chọn kỹ thuật như local pre-aggregation, key salting, adaptive partitioning, work stealing hoặc state migration.

## 1. Vì sao phân vùng có thể bị lệch tải?

Một operator có thể được chia thành nhiều subtask. Mỗi record được gửi tới một subtask theo partition key hoặc chiến lược exchange. Nếu key phân bố đều và chi phí xử lý tương đương, tải có thể tương đối cân bằng.

Nhưng dữ liệu thực tế thường có phân phối lệch:

- Một cửa hàng lớn tạo ra 40% đơn hàng.
- Một tài khoản có lượng giao dịch cao hơn hàng nghìn tài khoản khác.
- Một thiết bị IoT gửi telemetry liên tục trong khi nhiều thiết bị gần như im lặng.
- Một tenant chạy truy vấn nặng hoặc phát burst theo chu kỳ.
- Một key join xuất hiện hàng triệu lần ở cả hai input.

Ví dụ pipeline tổng hợp đơn hàng theo `storeId` có 4 partition:

~~~text
Partition 0:  15.000 records/s
Partition 1:  17.000 records/s
Partition 2:  18.000 records/s
Partition 3:  70.000 records/s  <- hot partition
~~~

Tổng tải là 120.000 records/s, nhưng partition 3 nhận gần 58% dữ liệu. Nếu mỗi subtask có năng lực 25.000 records/s, ba partition đầu xử lý được, còn partition 3 tạo backlog liên tục. Throughput toàn operator bị giới hạn bởi partition nóng.

~~~mermaid
flowchart LR
    I["Input stream"] --> H["Hash by storeId"]
    H --> P0["P0<br/>15k/s"]
    H --> P1["P1<br/>17k/s"]
    H --> P2["P2<br/>18k/s"]
    H --> P3["P3<br/>70k/s<br/>HOT"]
~~~

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt data skew, hot key, hot partition và bottleneck do tài nguyên.
2. Đo tải theo record, byte, service time, queue depth và state size.
3. Giải thích vì sao hash partitioning không chia nhỏ một key nóng.
4. Áp dụng local pre-aggregation, salting và tách heavy hitter khi phù hợp.
5. Chọn range partitioning, adaptive partitioning, consistent hashing hoặc work stealing theo loại workload.
6. Phân phối lại keyed state an toàn khi rescale, giữ ordering và tránh xử lý trùng.

## 2. Phân biệt skew, hot key và bottleneck

Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Dấu hiệu |
| --- | --- | --- |
| **Data skew** | Dữ liệu phân bố không đều giữa các partition | Một vài partition nhận nhiều record/byte hơn hẳn |
| **Hot key** | Một key có tần suất hoặc chi phí xử lý vượt trội | Một customer/store/device chiếm phần lớn tải |
| **Hot partition** | Partition nhận tải hoặc state lớn hơn các partition khác | Queue, CPU hoặc state của một subtask tăng cao |
| **Resource bottleneck** | Một tài nguyên giới hạn throughput | CPU, memory, disk, network hoặc connection bão hòa |
| **Slow task** | Một task xử lý chậm vì code, I/O hoặc lỗi | Service time cao dù input rate không quá lớn |

Một partition có thể nóng vì chứa nhiều key bình thường, hoặc vì chỉ một key rất nóng. Cũng có trường hợp record phân bố đều nhưng một số record có payload lớn hoặc xử lý đắt hơn nhiều, khiến tải theo CPU không đều dù record count gần bằng nhau.

### 2.1. Đừng chỉ đo số lượng record

Một phép đo tốt nên quan sát đồng thời:

- Records/s: tốc độ số record đi vào và ra.
- Bytes/s: kích thước dữ liệu thực tế.
- Service time: thời gian xử lý mỗi record hoặc mỗi batch.
- Queue depth và queue wait time.
- CPU busy, memory và garbage collection.
- State size và số key đang sở hữu.
- Retry/error rate và số lần gọi downstream.
- Backpressure time của từng subtask.

Nếu một partition nhận 20% record nhưng 70% byte, vấn đề có thể nằm ở payload skew. Nếu record/byte đều nhưng service time cao, cần tìm key có logic xử lý tốn kém hoặc phụ thuộc downstream chậm.

## 3. Đo mức độ lệch tải

Gọi \(L_i\) là tải của partition \(i\), có thể tính bằng records/s, bytes/s hoặc CPU-seconds/s. Một số phép so sánh đơn giản:

**Tải trung bình:**

\[
L_{\text{avg}} = \frac{1}{P}\sum_{i=1}^{P} L_i
\]

**Skew ratio:**

\[
R_{\text{skew}} = \frac{\max(L_i)}{L_{\text{avg}}}
\]

Nếu có 8 partition, tải trung bình 10.000 records/s nhưng partition lớn nhất là 35.000 records/s thì skew ratio bằng 3,5. Partition lớn nhất đang nhận tải gấp 3,5 lần mức trung bình.

**Coefficient of variation (CV):**

\[
CV = \frac{\sigma_L}{L_{\text{avg}}}
\]

CV cao cho thấy độ phân tán giữa các partition lớn. Không có ngưỡng chung cho mọi workload; hãy so sánh theo thời gian và theo loại metric.

### 3.1. Theo dõi phân phối key

Ngoài metric theo partition, cần biết top key theo số record, byte hoặc chi phí xử lý:

| Key | Records/s | Tỷ trọng |
| --- | ---: | ---: |
| store-A | 42.000 | 35% |
| store-B | 8.000 | 6,7% |
| store-C | 5.000 | 4,2% |
| Các store còn lại | 65.000 | 54,1% |

Top-key metrics có thể tạo cardinality cao. Không nên gắn mọi key vào metric label vô hạn vì chính hệ thống monitoring sẽ bị quá tải. Có thể dùng top-K sampling, heavy-hitter sketch, log có sampling hoặc dashboard truy vấn từ telemetry riêng.

## 4. Vì sao hash partitioning không giải quyết hot key?

Hash partitioning thường dùng:

\[
partition = hash(key) \bmod P
\]

Cùng một key luôn được ánh xạ tới cùng partition khi mapping và số partition không đổi. Điều này rất hữu ích để giữ state theo key và bảo đảm mọi event của một entity tới cùng owner.

Nhưng nếu `store-A` chiếm 35% input, tất cả event của store-A vẫn đi về một partition. Tăng \(P\) từ 8 lên 32 không chia một key thành bốn phần; key đó vẫn có một owner.

~~~mermaid
flowchart LR
    A["store-A event 1"] --> H["hash(store-A)"]
    B["store-A event 2"] --> H
    C["store-A event 3"] --> H
    H --> P["Một partition duy nhất"]
~~~

Hash partitioning phân tán **nhiều key**. Nó không tự chia nhỏ tải của **một key**. Muốn tách key nóng, phải thay đổi đơn vị phân vùng hoặc cách tổ chức phép tính và state.

## 5. Local pre-aggregation: gộp trước khi shuffle

Nếu phép tổng hợp có thể kết hợp từ các partial result, worker có thể gộp dữ liệu cục bộ trước khi gửi qua network.

Ví dụ thay vì gửi 100.000 giao dịch của một cửa hàng tới một partition, mỗi source subtask tính tổng cục bộ rồi chỉ gửi một partial sum:

~~~mermaid
flowchart LR
    I["Order events"] --> A["Local aggregate 0"]
    I --> B["Local aggregate 1"]
    I --> C["Local aggregate 2"]
    A --> M["Merge by storeId"]
    B --> M
    C --> M
    M --> O["Final total"]
~~~

Nếu mỗi source subtask nhận 10.000 event của store-A, nó có thể gửi một partial sum thay vì 10.000 record. Network traffic và tải ở partition cuối giảm đáng kể.

Kỹ thuật này phù hợp với phép tổng hợp có tính kết hợp:

- Sum.
- Count.
- Min/max.
- Một số dạng average nếu giữ cả sum và count.
- Histogram hoặc sketch có phép merge được định nghĩa.

**Average không nên lấy trung bình của các average một cách tùy tiện.** Cần giữ tổng và số lượng:

\[
avg = \frac{\sum partialSum}{\sum partialCount}
\]

Các phép như exact distinct count, top-K hoặc percentile cần cấu trúc dữ liệu và quy tắc merge riêng; không thể mặc định gộp một con số partial đơn giản.

### 5.1. Khi nào pre-aggregation không phù hợp?

Không nên gộp nếu downstream cần từng event riêng, thứ tự chính xác hoặc side effect trên từng record. Ví dụ gửi một email cho mỗi giao dịch không thể thay bằng một partial count.

Cũng cần cẩn thận khi phép tính phụ thuộc vào state trước đó theo thứ tự, như chuyển trạng thái đơn hàng hoặc trừ tồn kho. Gộp trước có thể làm mất ngữ nghĩa event-by-event.

## 6. Key salting: chia key nóng thành shard phụ

**Salting** thêm một thành phần phụ vào partition key để một hot key được phân tán thành nhiều shard.

Thay vì:

~~~text
partitionKey = storeId
~~~

Dùng:

~~~text
partitionKey = (storeId, salt)
~~~

Ví dụ store-A được chia thành 8 salt bucket:

~~~mermaid
flowchart LR
    I["store-A events"] --> S["Assign salt 0..7"]
    S --> P0["store-A#0"]
    S --> P1["store-A#1"]
    S --> P2["store-A#2"]
    S --> P3["..."]
    S --> P7["store-A#7"]
    P0 --> M["Second-stage merge"]
    P1 --> M
    P2 --> M
    P3 --> M
    P7 --> M
    M --> O["store-A total"]
~~~

Mỗi shard xử lý một phần event. Sau đó một bước merge loại bỏ salt và tổng hợp theo storeId ban đầu.

### 6.1. Chọn salt

Có thể chọn salt bằng:

- Hash của event ID: kết quả ổn định khi replay.
- Hash của transaction ID hoặc một trường phân tán tốt.
- Round-robin counter ở producer.
- Random salt nếu không yêu cầu tái tạo chính xác assignment và có cơ chế chống trùng phù hợp.

Hash theo event ID thường dễ replay hơn vì cùng event luôn vào cùng shard. Không nên dùng một trường có phân phối lệch như `storeId` để tạo salt, vì nó không làm giảm skew.

Nếu chọn 8 salt bucket nhưng một phần lớn event có cùng event ID hoặc cùng giá trị hash bất thường, phân phối vẫn có thể lệch. Cần đo lại tải sau khi salting.

### 6.2. Chọn số shard

Nếu hot key có arrival rate \(\lambda_h\) và một shard có năng lực xử lý mục tiêu \(\mu_s\), số shard tối thiểu lý tưởng:

\[
S \geq \left\lceil \frac{\lambda_h}{\mu_s} \right\rceil
\]

Ví dụ store-A phát 48.000 event/s, mục tiêu mỗi shard không quá 8.000 event/s:

\[
S \geq \left\lceil \frac{48000}{8000} \right\rceil = 6
\]

Có thể chọn 8 shard để có dư địa, nhưng cần xét chi phí merge, state và network. Công thức là ước lượng ban đầu; phải benchmark với chi phí thực tế.

### 6.3. Salting có đánh đổi

- Thêm một stage merge cuối.
- Tăng số state shard và metadata.
- Có thể làm mất thứ tự toàn cục của key.
- Join hoặc update theo key cần xử lý nhiều shard.
- Nếu state cần đọc ngay theo key gốc, phải merge hoặc truy vấn nhiều shard.
- Tăng shard count về sau có thể cần migration state.

Salting đặc biệt hiệu quả với aggregate có thể merge. Nó không phải giải pháp mặc định cho mọi stateful operator.

## 7. Heavy hitter: tách riêng những key chiếm tải lớn

Nếu chỉ một số ít key nóng, có thể nhận diện chúng và xử lý bằng một nhánh riêng:

~~~mermaid
flowchart TD
    I["Input stream"] --> D{"Key thuộc heavy-hitter set?"}
    D -->|Không| N["Normal keyed partition"]
    D -->|Có| H["Hot-key sharding"]
    H --> M["Merge hot-key partials"]
    N --> O["Output"]
    M --> O
~~~

Quy trình:

1. Đo top key theo records/s, bytes/s hoặc processing cost.
2. Xác định ngưỡng để xem key là heavy hitter.
3. Đưa key nóng sang nhánh có salting/pre-aggregation hoặc tài nguyên riêng.
4. Giữ đường xử lý bình thường cho các key còn lại.
5. Merge kết quả theo key gốc.
6. Cập nhật danh sách heavy hitter khi workload thay đổi.

Danh sách hot key có thể được tạo offline từ thống kê lịch sử hoặc cập nhật online. Nếu thay đổi liên tục, cần tránh việc key chuyển nhánh qua lại làm state bị phân tán hoặc kết quả bị ghi trùng. Nên có version của routing table và thời điểm hiệu lực.

## 8. Range partitioning và partition theo tải

Hash partitioning phân phối key dựa trên hash. Range partitioning chia miền key thành các khoảng:

~~~text
Partition 0: key A ... key F
Partition 1: key G ... key M
Partition 2: key N ... key T
Partition 3: key U ... key Z
~~~

Range partitioning phù hợp khi cần sắp xếp, truy vấn range hoặc dữ liệu có thứ tự. Tuy nhiên, nếu key phổ biến tập trung trong một range, partition vẫn bị nóng.

Có thể chọn boundary dựa trên histogram hoặc sample để mỗi range nhận lượng dữ liệu gần nhau hơn. Khi phân phối thay đổi, boundary cần được điều chỉnh và dữ liệu/state có thể phải chuyển.

Một số chiến lược khác:

- **Weighted partitioning:** phân vùng theo trọng số tải ước tính thay vì số key.
- **Adaptive partitioning:** runtime quan sát tải và thay đổi mapping.
- **Virtual partitions:** tạo nhiều partition logic nhỏ hơn số worker vật lý để dễ phân phối lại.
- **Consistent hashing:** giảm lượng key phải remap khi số node thay đổi.
- **Work stealing:** worker rảnh lấy task độc lập từ queue của worker bận.

Không có chiến lược nào thay thế việc đo tải thực tế. Range đẹp theo số key vẫn có thể lệch nếu chi phí xử lý từng key khác nhau.

## 9. Consistent hashing và virtual nodes

Với phép modulo thông thường, thay đổi số worker từ \(P\) sang \(P+1\) có thể làm rất nhiều key đổi partition:

\[
partition = hash(key) \bmod P
\]

Consistent hashing đặt worker và key lên một vòng hash. Key được gán cho node kế tiếp theo chiều vòng. Khi thêm hoặc bỏ node, thường chỉ một phần key cần chuyển thay vì toàn bộ key.

**Virtual nodes** cho mỗi worker nhiều vị trí trên vòng hash. Điều này giúp phân phối key đều hơn khi số worker ít hoặc capacity khác nhau.

~~~mermaid
flowchart LR
    N["Hash ring"] --> V1["Worker A<br/>virtual nodes"]
    N --> V2["Worker B<br/>virtual nodes"]
    N --> V3["Worker C<br/>virtual nodes"]
    K["Key hash"] --> O["Next virtual node clockwise"]
~~~

Consistent hashing hữu ích khi node membership thay đổi thường xuyên, nhưng có giới hạn:

- Không tự giải quyết một hot key; cùng key vẫn thuộc một owner.
- Không bảo đảm cân bằng theo processing cost nếu key có tải khác nhau.
- Khi state lớn, phần key remap vẫn cần di chuyển state.
- Cần quản lý version của ring/mapping để producer và consumer không định tuyến khác nhau.
- Virtual node count và weight cần được cấu hình/đo lường.

Vì vậy, consistent hashing chủ yếu giảm chi phí remapping khi thay đổi membership; hot-key salting hoặc pre-aggregation mới giải quyết một key chiếm tải quá lớn.

## 10. Work stealing và queue-based scheduling

Với task độc lập, worker rảnh có thể lấy việc từ queue của worker bận. Đây là **work stealing**.

~~~mermaid
flowchart LR
    A["Worker A<br/>Queue: 100 tasks"] --> S["Shared/steal queue"]
    B["Worker B<br/>Queue: 2 tasks"] --> S
    C["Worker C<br/>Idle"] --> S
    S --> C
~~~

Work stealing hữu ích khi:

- Task có thể chạy độc lập.
- Chi phí task thay đổi nhiều.
- Không cần giữ một key state ở một worker cố định.
- Có thể chuyển task mà không phá vỡ ordering.

Không nên dùng work stealing tùy tiện với stateful keyed operator. Nếu task cho key-A bị lấy sang worker khác trong khi state vẫn nằm ở worker cũ, runtime cần chuyển quyền sở hữu và state hoặc gửi yêu cầu về owner. Nếu không, có thể tạo race và cập nhật sai.

Một cách an toàn là steal **partition/task unit** có ranh giới rõ, không steal từng event của cùng một state key.

## 11. Adaptive repartitioning

Adaptive repartitioning thay đổi cách chia tải dựa trên metric runtime thay vì dùng mapping cố định.

Một chu trình điển hình:

1. Thu thập tải theo partition/key trong cửa sổ đo.
2. Phát hiện skew vượt ngưỡng.
3. Xác định key nóng, range nóng hoặc task đắt.
4. Tính mapping mới hoặc số shard mới.
5. Tạo checkpoint/điểm nhất quán.
6. Chuyển state hoặc tạo shard mới.
7. Cập nhật routing và tiếp tục xử lý.
8. Đo lại để xác nhận skew giảm.

Không nên repartition liên tục theo từng dao động ngắn. Hysteresis giúp tránh scale in/out hoặc đổi mapping liên tục:

- Chỉ scale khi skew vượt ngưỡng trong nhiều chu kỳ.
- Chỉ scale down khi tải thấp ổn định đủ lâu.
- Đặt cooldown giữa hai lần thay đổi.
- Giới hạn lượng state di chuyển trong mỗi đợt.
- Có rollback nếu mapping mới làm throughput hoặc error rate xấu hơn.

Adaptive partitioning cần phối hợp scheduler, routing table, state store và checkpoint. Nó phức tạp hơn việc tăng số worker và chỉ nên dùng khi lợi ích vận hành đủ lớn.

## 12. Phân phối lại keyed state khi rescale

Với keyed state, partition key quyết định state owner. Khi đổi parallelism hoặc routing, một số key chuyển sang subtask khác.

Ví dụ:

~~~text
Trước:
Subtask 0: key-group 0..31
Subtask 1: key-group 32..63
Subtask 2: key-group 64..95
Subtask 3: key-group 96..127

Sau khi scale lên 8:
Mỗi subtask mới nhận khoảng 16 key-group
~~~

Runtime cần chuyển state tương ứng với key-group, không chỉ đổi số worker.

### 12.1. Quy trình migration state

1. Chốt một checkpoint nhất quán của state và source offsets.
2. Xác định mapping key-group cũ sang subtask mới.
3. Serialize và chuyển state tới owner mới.
4. Cập nhật routing/ownership version.
5. Khôi phục source position tương ứng.
6. Tiếp tục xử lý và xác nhận không mất hoặc áp dụng trùng event ngoài semantics.
7. Dọn state cũ sau khi migration được xác nhận.

Nếu state migration thất bại giữa chừng, runtime cần biết owner nào có quyền ghi. Tránh để cả worker cũ và mới cùng xử lý một key trong cùng thời điểm nếu không có fencing/version.

### 12.2. Ordering và in-flight messages

Khi chuyển key, message đang trên đường truyền có thể đến owner cũ hoặc mới. Cần có cơ chế drain, barrier, epoch/fencing token hoặc sequence để bảo đảm thứ tự và tránh hai owner cùng cập nhật state.

Đối với hệ thống yêu cầu strict ordering, migration phải định nghĩa điểm cắt rõ: event nào thuộc epoch cũ, event nào thuộc epoch mới. Không thể chỉ cập nhật routing table trên producer rồi giả định mọi message đang bay đã tự chuyển đúng.

## 13. Skew trong join

Join có thể khuếch đại skew mạnh hơn aggregate. Nếu một key xuất hiện \(m\) lần ở stream A và \(n\) lần ở stream B, join theo key có thể tạo tới:

\[
m \times n
\]

cặp kết quả cho key đó, tùy semantics join.

Ví dụ một `campaignId` xuất hiện 100.000 lần ở A và 50.000 lần ở B; join có thể tạo lượng kết quả cực lớn cho key đó. Chia input thành nhiều partition không làm biến mất bản chất số cặp cần tạo.

Các hướng xử lý:

- Pre-filter và project chỉ giữ field cần thiết trước shuffle.
- Pre-aggregate nếu join semantics cho phép.
- Salting hot key ở một hoặc hai phía, đồng thời replicate phần input nhỏ hơn sang các salt bucket.
- Tách heavy hitter ra nhánh riêng.
- Dùng broadcast join khi một phía đủ nhỏ để broadcast an toàn.
- Đặt quota/guardrail cho key có join expansion bất thường.

Salting join cần thiết kế cẩn thận để mọi cặp hợp lệ vẫn gặp nhau đúng một lần. Nếu chỉ thêm salt độc lập ở hai phía mà không replicate hoặc phối hợp mapping, các record cùng key có thể rơi vào shard khác nhau và bị bỏ sót.

## 14. Java: local pre-aggregation kết hợp salting

Ví dụ Java 17 dưới đây mô phỏng hai giai đoạn tổng hợp doanh thu theo store. Giai đoạn đầu chia mỗi store thành nhiều salt shard; giai đoạn hai merge partial sum về store gốc.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SaltedAggregation {
    record Order(String storeId, long eventId, long amountCents) {}
    record ShardKey(String storeId, int salt) {}

    static int saltFor(long eventId, int shardCount) {
        return Math.floorMod(Long.hashCode(eventId), shardCount);
    }

    static Map<ShardKey, Long> aggregateLocally(
            List<Order> orders, int shardCount) {
        Map<ShardKey, Long> partials = new HashMap<>();

        for (Order order : orders) {
            int salt = saltFor(order.eventId(), shardCount);
            ShardKey key = new ShardKey(order.storeId(), salt);

            partials.merge(key, order.amountCents(), Long::sum);
        }

        return partials;
    }

    static Map<String, Long> mergeByStore(
            Map<ShardKey, Long> partials) {
        Map<String, Long> totals = new HashMap<>();

        for (var entry : partials.entrySet()) {
            totals.merge(
                entry.getKey().storeId(),
                entry.getValue(),
                Long::sum
            );
        }

        return totals;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("store-A", 101, 1200),
            new Order("store-A", 102, 800),
            new Order("store-A", 103, 1500),
            new Order("store-B", 104, 500)
        );

        Map<ShardKey, Long> partials =
            aggregateLocally(orders, 8);

        Map<String, Long> totals = mergeByStore(partials);
        System.out.println(totals);
    }
}
~~~

Ví dụ giả định mỗi `eventId` là duy nhất và phân phối tốt. Trong cluster, giai đoạn `aggregateLocally` chạy trên từng source partition; các partial được shuffle theo `(storeId, salt)`, rồi giai đoạn merge shuffle theo `storeId`.

Lưu ý:

- `amountCents` dùng số nguyên để tránh sai số dấu phẩy động khi cộng tiền.
- Tổng có thể tràn `long` nếu miền dữ liệu quá lớn; production code cần kiểm tra giới hạn hoặc dùng kiểu số phù hợp.
- Cùng event ID luôn tạo cùng salt, giúp replay phân phối ổn định.
- Nếu cần xử lý từng order hoặc giữ thứ tự, không thể thay event stream bằng partial sum.
- Giai đoạn merge vẫn cần đủ parallelism và có thể trở thành bottleneck nếu số shard quá nhỏ.

## 15. Quy trình xử lý một hot partition

Khi phát hiện một partition nóng, nên làm theo thứ tự:

1. **Xác nhận:** so sánh records/s, bytes/s, service time, queue và state theo từng subtask.
2. **Tìm nguyên nhân:** top key, payload size, expensive operation, downstream call hoặc partition mapping.
3. **Phân loại semantics:** phép tính có thể merge không, event có cần giữ thứ tự không, state có cần một owner không?
4. **Chọn kỹ thuật:** pre-aggregation, salting, heavy-hitter branch, range/adaptive partitioning hoặc work stealing.
5. **Tính chi phí:** network shuffle, state shard, merge stage, memory và migration.
6. **Lập kế hoạch thay đổi:** checkpoint, version routing, drain in-flight data và rollback.
7. **Triển khai có kiểm soát:** canary một nhóm key/partition trước khi mở rộng.
8. **Đo lại:** xác nhận skew ratio, queue, latency, throughput và correctness.
9. **Dọn đường cũ:** bỏ routing hoặc shard cũ sau khi không còn state/message liên quan.

Đừng tối ưu theo một metric duy nhất. Giảm record count của hot partition nhưng tăng network bytes hoặc merge CPU có thể chỉ chuyển bottleneck sang bước khác.

## 16. Quan sát và cảnh báo skew

Các metric nên có nhãn operator/subtask/partition, nhưng tránh tạo label cho mọi key có cardinality không giới hạn.

| Metric | Phát hiện |
| --- | --- |
| Records/s theo subtask | Lệch số lượng input |
| Bytes/s theo subtask | Lệch kích thước payload |
| Service time p50/p95/p99 | Key hoặc record xử lý đắt |
| Queue depth / wait time | Backlog tích lũy ở partition |
| Busy/idle/backpressure time | Worker bận hay đang chờ downstream |
| State size theo key-group | State concentration |
| Top-K key traffic | Heavy hitter |
| Join output/input ratio | Join explosion |
| Checkpoint size/duration | State lớn hoặc migration nặng |
| Rebalance/migration bytes | Chi phí phân phối lại |
| Retry/conflict/duplicate rate | Rủi ro khi đổi ownership |

Có thể cảnh báo khi skew ratio vượt ngưỡng trong nhiều chu kỳ, queue tăng liên tục hoặc một subtask bận cao trong khi các subtask khác rảnh. Ngưỡng cần dựa trên SLA và capacity thực tế.

## 17. Bài thực hành: xử lý cửa hàng có lưu lượng đột biến

Một hệ thống nhận 160.000 order/s và tổng hợp doanh thu theo `storeId` trên 8 subtask. Đo được:

| Subtask | Input rate |
| --- | ---: |
| P0 | 14.000/s |
| P1 | 15.000/s |
| P2 | 16.000/s |
| P3 | 13.000/s |
| P4 | 15.000/s |
| P5 | 14.000/s |
| P6 | 13.000/s |
| P7 | 60.000/s |

Phân tích top key cho thấy `store-A` tạo 48.000 order/s. Mỗi subtask xử lý an toàn khoảng 25.000 order/s. Phép tổng hợp là sum doanh thu và count đơn hàng; dashboard cần cập nhật mỗi giây.

Hãy trả lời:

1. Skew ratio của P7 so với tải trung bình là bao nhiêu?
2. Vì sao tăng parallelism từ 8 lên 16 chưa chắc chia được `store-A`?
3. Có thể dùng local pre-aggregation và key salting như thế nào?
4. Nếu chọn 8 salt shard, mỗi shard nhận trung bình bao nhiêu order/s của store-A?
5. Cần merge sum và count thế nào để tính average order value đúng?
6. Nếu `store-A` chuyển sang nhánh hot-key riêng, làm sao tránh kết quả bị ghi hai lần khi routing table đổi?
7. Khi rescale, state và in-flight messages cần được xử lý thế nào?

<details>
<summary>Gợi ý lời giải</summary>

Tải trung bình là 160.000 / 8 = 20.000 order/s. P7 nhận 60.000/s, nên skew ratio là 3.0. Tăng parallelism đơn thuần không tách `store-A` vì hash của cùng key vẫn trỏ tới một partition.

Có thể pre-aggregate cục bộ theo `(storeId, salt)` rồi merge về `storeId`. Với 8 shard, tải trung bình của store-A khoảng 48.000 / 8 = 6.000 order/s mỗi shard nếu phân phối đều. Average order value phải tính từ tổng doanh thu chia tổng số đơn, không lấy trung bình các average shard.

Khi đổi routing, cần version mapping và điểm cắt nhất quán; deduplicate theo event ID hoặc sequence, drain/fence owner cũ, chuyển state cần thiết và bảo đảm sink upsert theo window/store key. Đo lại throughput, queue, skew và độ đúng của tổng hợp sau khi chuyển.

</details>

### Câu hỏi tự kiểm tra

1. **Hash partitioning có tự chia nhỏ một hot key không?** Không; cùng key vẫn được ánh xạ tới một owner theo mapping hiện tại.
2. **Khi nào local pre-aggregation hiệu quả?** Khi phép tổng hợp có thể merge và downstream không cần từng event riêng.
3. **Salting thay đổi điều gì?** Tách một key thành nhiều shard phụ rồi cần bước merge về key gốc.
4. **Average nên merge thế nào?** Cộng partial sum và partial count rồi chia tổng sum cho tổng count.
5. **Consistent hashing có giải quyết hot key không?** Không; chủ yếu giảm lượng key remap khi membership thay đổi.
6. **Work stealing phù hợp với task nào?** Task độc lập, có thể chuyển owner mà không phá vỡ state/order.
7. **Rescale stateful operator cần gì?** Checkpoint, mapping mới, state migration, ownership/fencing và xử lý in-flight messages.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Data skew** | Phân phối dữ liệu hoặc chi phí xử lý không đều |
| **Hot key** | Key tạo tải vượt trội |
| **Hot partition** | Partition nhận tải/state lớn hơn các partition khác |
| **Heavy hitter** | Key hoặc nhóm key chiếm tỷ trọng lớn |
| **Skew ratio** | Tỷ lệ tải lớn nhất so với tải trung bình |
| **Local pre-aggregation** | Gộp dữ liệu cục bộ trước khi shuffle |
| **Key salting** | Thêm shard phụ vào key để phân tán một hot key |
| **Two-stage aggregation** | Tổng hợp theo shard rồi merge về key gốc |
| **Adaptive repartitioning** | Điều chỉnh mapping dựa trên tải quan sát được |
| **Consistent hashing** | Mapping key-node giảm remap khi membership đổi |
| **Virtual node** | Nhiều vị trí logic đại diện cho một worker trên hash ring |
| **Work stealing** | Worker rảnh lấy task độc lập từ queue của worker khác |
| **State migration** | Chuyển state tới owner mới khi rescale |
| **Fencing token** | Version/epoch ngăn owner cũ tiếp tục ghi sau khi chuyển quyền |

## 19. Kết luận

Skew xảy ra khi dữ liệu hoặc chi phí xử lý không phân bố đều. Hash partitioning giữ cùng key ở một owner nên bảo vệ semantics của keyed state, nhưng cũng khiến hot key trở thành hot partition. Tăng worker không tự chia nhỏ key nóng; cần hiểu phép tính và chọn kỹ thuật phù hợp.

Local pre-aggregation và two-stage aggregation giảm lượng dữ liệu phải shuffle khi phép tổng hợp có thể merge. Salting và heavy-hitter branch phân tán một số key nóng; range/adaptive partitioning phù hợp với phân phối thay đổi; consistent hashing giảm remapping khi node membership đổi; work stealing giúp cân bằng task độc lập. Với stateful operator, mọi thay đổi mapping phải phối hợp checkpoint, state migration, ownership, ordering và in-flight messages.

Hãy đo theo từng subtask, partition và nhóm key; xác nhận correctness sau mỗi thay đổi và theo dõi bottleneck mới. Mục tiêu là phân phối công việc theo tải thực tế trong khi giữ đúng semantics của state và kết quả.
