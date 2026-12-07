# Ghi nhớ kết quả trung gian và lựa chọn điểm lưu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao graph runtime cần lưu hoặc ghi nhớ kết quả trung gian để tránh tính lại.
- Phân biệt memoization, cache, materialization và durable checkpoint.
- Nhận diện node phù hợp để lưu dựa trên chi phí tính toán, số consumer, kích thước output và tần suất thay đổi.
- Chọn điểm lưu trên DAG để tái sử dụng phần tính toán chung giữa nhiều nhánh.
- Ước lượng trade-off giữa chi phí tính lại, ghi/đọc dữ liệu, bộ nhớ và thời gian phục hồi.
- Thiết kế cache key, dependency version và invalidation để tránh dùng kết quả stale.
- Quản lý vòng đời dữ liệu trung gian bằng liveness, eviction, TTL, spill và storage tier.
- Chọn checkpoint boundary cho graph stateful và pipeline phân tán.
- Hiện thực một ví dụ Java 17 memoize node theo version của dependency.

Trong **Dataflow Programming**, một node thường tạo ra dữ liệu trung gian mà nhiều node phía sau có thể dùng lại. Nếu runtime bỏ kết quả ngay sau khi một consumer đọc xong, consumer khác có thể phải chạy lại toàn bộ phần tính toán upstream. Ngược lại, nếu giữ mọi kết quả vô thời hạn, bộ nhớ và storage sẽ tăng không kiểm soát.

Vì vậy, tối ưu đồ thị cần trả lời hai câu hỏi: **nên ghi nhớ kết quả nào để tái sử dụng, và nên đặt điểm lưu ở đâu để cân bằng chi phí tính lại với chi phí lưu trữ?** Câu trả lời phụ thuộc vào cấu trúc graph, số lần dùng lại, kích thước dữ liệu, độ ổn định của dependency và yêu cầu phục hồi sau lỗi.

Bài học phân biệt ba cơ chế có liên quan:

- **Memoization/cache:** giữ kết quả của phép tính để lần gọi sau có thể tái sử dụng.
- **Materialization:** chủ động tạo và lưu dữ liệu trung gian tại một node hoặc ranh giới của graph để downstream đọc lại.
- **Checkpoint:** lưu một trạng thái nhất quán, có thể khôi phục sau failure; thường bao gồm state, source position và có thể cả dữ liệu đang truyền.

Ba cơ chế có thể dùng chung storage hoặc kỹ thuật serialization, nhưng mục tiêu và điều kiện đúng đắn khác nhau. Cache có thể bị xóa rồi tính lại; checkpoint đã được công bố completed phải đáp ứng hợp đồng phục hồi của hệ thống.

## 1. Vì sao cần lưu kết quả trung gian?

Xét một pipeline phân tích đơn hàng:

```mermaid
flowchart TD
    RAW["Raw orders"] --> PARSE["Parse and validate"]
    PARSE --> NORMAL["Normalize records"]
    NORMAL --> ENRICH["Enrich with customer data"]
    ENRICH --> SALES["Sales by region"]
    ENRICH --> RISK["Risk score"]
    ENRICH --> EXPORT["Export detail"]
```

Node Normalize records và Enrich with customer data được dùng bởi ba nhánh downstream. Nếu mỗi nhánh tự chạy lại phần upstream, cùng một record có thể bị parse, chuẩn hóa và enrich nhiều lần.

Giả sử:

- Parse và validate tốn 8 ms cho một batch.
- Normalize tốn 20 ms.
- Enrich tốn 70 ms vì phải tra cứu dữ liệu khách hàng.
- Mỗi nhánh downstream tốn 10 ms.

Nếu ba nhánh tự tính lại toàn bộ prefix chung, chi phí gần đúng là:

\[
3\times(8+20+70+10)=324\text{ ms}
\]

Nếu tính prefix chung một lần rồi lưu kết quả Enrich cho ba consumer, chi phí gần đúng là:

\[
(8+20+70)+3\times10+C_{store/read}
\]

Nếu chi phí lưu và đọc thấp hơn phần tính toán được tiết kiệm, materialization có lợi. Nếu dữ liệu trung gian rất lớn hoặc chỉ có một consumer, ghi kết quả có thể đắt hơn chạy lại.

### 1.1. Shared subgraph

Một dependency graph có shared subgraph khi nhiều node downstream cùng phụ thuộc vào một node hoặc một phần graph upstream. Đây là ứng viên tự nhiên cho memoization/materialization.

Các dấu hiệu:

- Một node có nhiều consumer.
- Nhiều đường đi từ node đó đến các output.
- Phần tính toán upstream tốn CPU, I/O hoặc gọi dịch vụ ngoài.
- Kết quả ít thay đổi hơn tần suất đọc.
- Nhiều query hoặc nhiều lần chạy dùng cùng một input/version.

Tuy nhiên, fan-out cao không tự động có nghĩa phải lưu. Nếu output rất lớn, mỗi consumer chỉ đọc một phần nhỏ hoặc cache hit hiếm, chi phí materialization có thể vượt lợi ích.

### 1.2. Recompute hay reuse?

Với mỗi node, runtime có thể:

1. Tính lại khi consumer yêu cầu.
2. Tính một lần và giữ kết quả trong memory.
3. Ghi kết quả vào local disk hoặc shared storage.
4. Ghi state/checkpoint bền vững để phục hồi sau failure.

Lựa chọn này không nhất thiết cố định cho toàn graph. Một node rẻ có thể recompute; một node đắt và dùng chung có thể cache; một node stateful ở ranh giới phục hồi có thể cần checkpoint.

## 2. Phân biệt memoization, cache, materialization và checkpoint

| Cơ chế | Mục tiêu chính | Phạm vi lưu | Có thể xóa rồi tính lại? | Yêu cầu nhất quán |
| --- | --- | --- | --- | --- |
| Memoization | Tránh gọi lại cùng phép tính với cùng input | Kết quả theo cache key | Có, nếu input còn truy cập được | Key phải đại diện đủ cho input |
| Cache | Tăng tốc đọc lại dữ liệu/kết quả | Memory, local disk hoặc distributed cache | Thường có | Invalidation/TTL/version phải đúng |
| Materialization | Tạo điểm dữ liệu trung gian để nhiều consumer đọc | Dataset/view/node output | Có thể, nếu nguồn và phép tính còn khả dụng | Consumer phải đọc đúng snapshot/version |
| Checkpoint | Khôi phục graph sau failure | Operator state, source position, channel state và metadata | Không nên tùy tiện bỏ checkpoint completed | Phải là consistent snapshot theo runtime contract |

### 2.1. Memoization

Memoization lưu kết quả của một phép tính dựa trên input của nó. Khi cùng phép tính được gọi lại với cùng input, runtime trả về kết quả đã lưu.

Ví dụ:

\[
f(x)=expensiveTransform(x)
\]

Nếu cùng giá trị x xuất hiện nhiều lần và f là hàm thuần, runtime có thể lưu cặp input/output. Lần sau với cùng x, nó dùng kết quả đã có.

Memoization hiệu quả khi:

- Hàm xác định: cùng input tạo cùng output.
- Input lặp lại đủ thường xuyên.
- Cache key không bỏ sót yếu tố ảnh hưởng kết quả.
- Kết quả có thể được lưu với chi phí hợp lý.

Nếu hàm đọc thời gian hiện tại, random, biến môi trường hoặc dữ liệu dịch vụ bên ngoài mà các yếu tố đó không có trong key, memoization có thể trả kết quả cũ sai.

### 2.2. Cache

Cache là lớp lưu tạm để giảm latency hoặc tải lên nguồn dữ liệu. Cache có thể lưu kết quả node, lookup table, metadata hoặc object đã deserialize.

Cache thường có policy:

- TTL: hết hạn theo thời gian.
- LRU: loại entry ít được dùng gần đây.
- LFU: loại entry ít được dùng thường xuyên.
- Size-aware: ưu tiên giữ entry có lợi ích trên mỗi byte cao.
- Explicit invalidation: xóa khi dependency thay đổi.

TTL và eviction là chính sách quản lý dung lượng, không phải bằng chứng rằng dữ liệu đã hết hiệu lực nghiệp vụ. Nếu correctness yêu cầu version chính xác, phải kiểm tra version/dependency ngay cả khi TTL chưa hết.

### 2.3. Materialization

Materialization chủ động tính node và lưu output tại một ranh giới. Các consumer downstream đọc từ kết quả đã materialize thay vì kéo toàn bộ computation upstream chạy lại.

Ví dụ:

- Lưu bảng đã chuẩn hóa sau bước parse và validate.
- Lưu aggregate theo ngày để nhiều dashboard đọc.
- Lưu embedding hoặc feature vector đắt để nhiều model dùng.
- Ghi intermediate dataset ra object storage giữa hai stage batch.

Materialization có thể nằm trong memory, local disk, distributed cache, database hoặc object storage. Chọn nơi lưu dựa trên kích thước, thời gian sống, số consumer, yêu cầu durability và khả năng truy cập.

### 2.4. Checkpoint

Checkpoint lưu một điểm phục hồi của computation. Với graph streaming/stateful, checkpoint có thể gồm:

- State của từng operator/subtask.
- Source offset/split/cursor.
- Channel state nếu checkpoint mode cần lưu dữ liệu in-flight.
- Sink transaction metadata.
- Metadata liên kết các state handle với cùng checkpoint ID.

Checkpoint không đơn giản là cache một output. Nó phải bảo đảm các thành phần được lưu tạo thành một trạng thái nhất quán để graph tiếp tục xử lý sau restore.

## 3. Đặt điểm materialization trên DAG

Điểm materialization là node mà runtime quyết định ghi output để consumer có thể đọc lại. Chọn vị trí này là bài toán tối ưu giữa phần computation tránh được và chi phí ghi/đọc.

### 3.1. Lưu tại shared expensive prefix

Trong graph ở phần đầu, Enrich là node có chi phí cao và nhiều consumer. Lưu output của Enrich có thể tránh ba lần gọi customer lookup.

```mermaid
flowchart TD
    RAW["Raw orders"] --> PARSE["Parse"]
    PARSE --> NORMAL["Normalize"]
    NORMAL --> ENRICH["Enrich"]
    ENRICH --> MAT[("Materialized result")]
    MAT --> SALES["Sales report"]
    MAT --> RISK["Risk score"]
    MAT --> EXPORT["Export"]
```

Điểm lưu tốt thường nằm sau phần computation chung, trước khi graph tách thành nhiều nhánh có thể tái sử dụng cùng output.

### 3.2. Lưu sau khi các nhánh hội tụ

Nếu nhiều nhánh cùng tạo một kết quả tổng hợp đắt, materialize sau điểm hội tụ có thể giúp nhiều consumer cuối đọc lại một kết quả chung.

Ví dụ hai nhánh enrich customer và enrich product được join, sau đó tạo dataset đã hợp nhất. Nếu nhiều báo cáo dùng cùng dataset sau join, đây có thể là điểm lưu phù hợp.

Tuy nhiên, nếu consumer cần dữ liệu riêng của từng nhánh, lưu sau join có thể buộc hệ thống tính cả nhánh mà consumer không cần. Khi đó lưu từng nhánh hoặc lưu tại shared prefix phù hợp hơn.

### 3.3. Tránh lưu quá sớm

Lưu output ngay sau mỗi operator có thể tạo nhiều bản sao trung gian:

- Tốn storage và serialization.
- Tăng write amplification.
- Tạo nhiều cache entry cần invalidation.
- Làm pipeline khó điều phối và phục hồi.
- Giữ dữ liệu không được consumer đọc lại.

Chỉ materialize khi có lợi ích đo được hoặc có yêu cầu ranh giới vận hành rõ ràng như tách stage, audit, replay hay recovery.

### 3.4. Fan-out và số lần dùng lại

Số consumer là một yếu tố quan trọng. Với node có fan-out lớn, một lần tính và một lần lưu có thể phục vụ nhiều nhánh. Nhưng cần xét số consumer thực sự đọc node, không chỉ số cạnh trong graph.

Ví dụ:

| Node | Consumer dự kiến | Chi phí tính | Kích thước output | Nhận định |
| --- | ---: | ---: | ---: | --- |
| Parse small header | 2 | Thấp | Rất nhỏ | Có thể recompute |
| Normalize full dataset | 4 | Trung bình | Lớn | Benchmark memory/disk |
| Enrich customer profile | 3 | Cao | Trung bình | Ứng viên materialization |
| Format final CSV | 1 | Thấp | Lớn | Thường ghi thẳng sink |

### 3.5. Chia theo partition

Không nhất thiết materialize toàn bộ output của node. Có thể lưu theo partition, key range, time window hoặc shard để consumer chỉ đọc phần cần thiết.

Lợi ích:

- Giảm lượng dữ liệu đọc lại.
- Có thể recompute riêng partition thay đổi.
- Hạn chế cache entry lớn.
- Cho phép xử lý song song theo partition.

Đổi lại, runtime cần metadata để theo dõi partition nào đã materialize, version của từng partition và cách ghép chúng thành một snapshot logic.

## 4. Mô hình chi phí: lưu hay tính lại?

Gọi:

- C_compute: chi phí tính node từ đầu.
- C_write: chi phí serialize và ghi output.
- C_read: chi phí đọc/deserialize output cho một consumer.
- N: số consumer hoặc số lần reuse trong khoảng thời gian xét.
- C_invalidate: chi phí kiểm tra version, invalidation và duy trì cache.
- C_storage: chi phí lưu giữ dữ liệu trong thời gian cần thiết.

Nếu không lưu, chi phí gần đúng:

\[
C_{recompute}=N\times C_{compute}
\]

Nếu materialize một lần và đọc lại:

\[
C_{materialize}=C_{compute}+C_{write}+N\times C_{read}+C_{invalidate}+C_{storage}
\]

Materialization có lợi khi:

\[
C_{materialize}<C_{recompute}
\]

Hay tương đương, phần computation tiết kiệm phải lớn hơn tổng overhead ghi, đọc, invalidation và lưu giữ.

### 4.1. Ví dụ định lượng

Giả sử một node enrich mất 80 giây, output ghi mất 5 giây, mỗi lần đọc mất 2 giây, chi phí metadata/invalidation là 1 giây và có 4 consumer:

\[
C_{recompute}=4\times80=320\text{ s}
\]

\[
C_{materialize}=80+5+4\times2+1=94\text{ s}
\]

Trong giả định này, materialization tiết kiệm khoảng 226 giây computation.

Nếu chỉ có một consumer:

\[
C_{materialize}=80+5+2+1=88\text{ s}
\]

Chạy trực tiếp chỉ tốn 80 giây nên ghi output không có lợi nếu không cần reuse hoặc durability.

### 4.2. Expected reuse

Consumer có thể không đọc kết quả trong mọi lần chạy. Gọi p là xác suất một lần tính được reuse và N là số consumer kỳ vọng. Có thể dùng expected cost thay vì giả định mọi consumer đều đọc.

Nếu cache hit rate thấp, node có thể không đáng lưu dù chi phí compute cao. Theo dõi hit rate, bytes read, compute time avoided và eviction giúp xác định lợi ích thực tế.

### 4.3. Kích thước output và tốc độ I/O

Node tính rất đắt nhưng tạo output cực lớn có thể không phù hợp với local memory cache. Cần tính:

- Bytes tạo ra và bytes thực sự được consumer đọc.
- Compression ratio và CPU compression/decompression.
- Serialization format và schema evolution.
- Storage throughput và latency.
- Số bản sao cần giữ.
- Chi phí network nếu consumer ở worker khác.

Nếu consumer chỉ cần một aggregate nhỏ, có thể lưu aggregate thay vì toàn bộ dataset trung gian.

## 5. Lựa chọn node dựa trên cấu trúc graph

Một heuristic hữu ích là ưu tiên node có computation đắt, được nhiều consumer dùng và có output vừa phải.

Có thể xếp hạng candidate bằng các yếu tố:

1. **Recompute cost:** thời gian/CPU/I/O để tính lại.
2. **Reuse count:** số consumer và số lần đọc kỳ vọng.
3. **Fan-out/reconvergence:** node nằm trước nhiều nhánh hay trước điểm hội tụ.
4. **Output size:** số byte cần giữ và truyền.
5. **Dependency volatility:** input có thay đổi thường xuyên không?
6. **Invalidation radius:** khi input đổi, bao nhiêu node hoặc partition phải làm mới?
7. **Recovery value:** lưu node có giảm đáng kể thời gian phục hồi không?
8. **Durability need:** kết quả chỉ cần trong một lần chạy hay phải tồn tại qua restart?

### 5.1. Một điểm lưu trước nhánh fan-out

Nếu một node đắt được dùng bởi nhiều nhánh độc lập, lưu sau node đó thường giảm trùng lặp computation.

### 5.2. Một điểm lưu trước bước đắt

Nếu một bước downstream rất đắt và có thể thất bại/retry độc lập, lưu input đã chuẩn bị của bước đó có thể giúp retry mà không chạy lại toàn bộ upstream.

### 5.3. Một điểm lưu sau bước đắt

Nếu bước đắt đã hoàn thành và output được nhiều consumer dùng, lưu output có thể tránh chạy lại bước đó. Với batch pipeline, đây thường là ranh giới stage hữu ích.

### 5.4. Điểm lưu theo failure domain

Nếu một stage chạy trên worker có nguy cơ mất local disk hoặc ephemeral memory, cache cục bộ không giúp phục hồi sau khi worker mất. Muốn vượt qua failure domain đó, phải ghi output vào storage có durability phù hợp hoặc có thể tái tạo từ nguồn bền.

Không cần biến mọi cache thành checkpoint. Chọn durability theo hậu quả nếu dữ liệu mất:

- Cache memory: mất thì tính lại.
- Local disk cache: có thể mất khi worker/container thay thế.
- Shared durable materialization: consumer/worker khác có thể đọc lại.
- Checkpoint: khôi phục state computation theo một recovery point nhất quán.

## 6. Cache key, dependency version và invalidation

Cache chỉ đúng nếu key đại diện cho tất cả yếu tố ảnh hưởng kết quả.

### 6.1. Cache key

Một cache key có thể gồm:

- Node/operator identity và phiên bản logic.
- Input identity hoặc content hash.
- Dependency version.
- Schema version.
- Tenant/partition/window nếu kết quả phụ thuộc phạm vi đó.
- Cấu hình ảnh hưởng phép tính.
- Runtime options có thể thay đổi output.

Ví dụ:

```text
cacheKey = hash(
  operatorVersion,
  inputPartitionId,
  inputContentHash,
  schemaVersion,
  normalizationConfigVersion
)
```

Nếu bỏ normalizationConfigVersion, thay đổi quy tắc chuẩn hóa có thể khiến cache cũ được dùng cho logic mới.

### 6.2. Dependency version

Với DAG, derived node có thể lưu version của các dependency trực tiếp tại thời điểm tính:

```text
Subtotal = f(UnitPrice@v8, Quantity@v4)
Tax      = g(Taxable@v12, TaxRate@v2)
```

Khi một dependency đổi version, cache của node phụ thuộc trở nên stale. Runtime có thể:

- Chủ động invalidation tất cả descendants.
- Kiểm tra dependency version khi consumer đọc (lazy validation).
- Kết hợp cả hai để giảm metadata traversal và tránh trả kết quả stale.

### 6.3. Invalidation theo graph

Khi source thay đổi, runtime lần theo reverse dependencies để đánh dấu các node bị ảnh hưởng. Chỉ xóa hoặc tính lại những entry có đường phụ thuộc từ source đó.

Nếu nhiều source thay đổi cùng transaction, hợp affected set để mỗi node chỉ được xử lý một lần trên snapshot cuối.

### 6.4. Hidden dependencies

Hàm dẫn xuất có thể đọc biến môi trường, thời gian hiện tại, random, file hoặc dịch vụ ngoài mà không khai báo dependency. Cache key không chứa các yếu tố đó sẽ không phản ánh input thật.

Để tránh stale cache:

- Đưa mọi cấu hình ảnh hưởng kết quả thành dependency có version.
- Ghi nhận external dataset snapshot/version.
- Với computation không xác định, không memoize hoặc cung cấp seed/version rõ ràng.
- Không dùng TTL như cách duy nhất để bảo đảm correctness.

### 6.5. Schema và code version

Cache được tạo bởi phiên bản operator cũ có thể không tương thích với schema hoặc semantics mới. Cache key nên chứa operator/schema version hoặc có migration rõ ràng. Nếu không thể chứng minh tương thích, invalidate cache cũ và tính lại.

## 7. Quản lý bộ nhớ và vòng đời intermediate data

Giữ kết quả trung gian có thể giảm computation nhưng làm tăng memory pressure. Runtime cần biết dữ liệu nào còn được consumer sử dụng và thời điểm có thể giải phóng.

### 7.1. Liveness và last use

Một intermediate value còn sống từ lúc được tạo đến lần consumer cuối cùng đọc nó. Sau last use, runtime có thể giải phóng memory nếu không cần cache cho lần reuse tương lai.

```mermaid
flowchart TD
    CREATE["Create intermediate value"] --> USE1["Consumer A reads"]
    USE1 --> USE2["Consumer B reads"]
    USE2 --> LAST["Last planned consumer"]
    LAST --> RELEASE["Release memory"]
```

Liveness analysis giúp compiler/runtime giảm peak memory bằng cách không giữ giá trị sau khi hết consumer đã biết. Nếu muốn cache cho query tương lai, runtime phải xem cache là một consumer dài hạn và áp dụng budget/eviction riêng.

### 7.2. Peak memory

Peak memory không chỉ bằng tổng kích thước cache. Nhiều intermediate có thể cùng sống trong một khoảng thời gian do nhánh song song:

\[
M_{peak}\approx\max_t\sum_{v\in Live(t)}size(v)
\]

Trong đó Live(t) là tập intermediate còn cần tại thời điểm t. Scheduling có thể ảnh hưởng peak memory: chạy nhiều nhánh đồng thời làm tăng số output sống cùng lúc; chạy tuần tự một số nhánh có thể giảm memory nhưng tăng latency.

### 7.3. Eviction

Khi vượt memory budget, cache cần loại entry:

- LRU phù hợp khi locality theo thời gian gần đây phản ánh khả năng reuse.
- LFU phù hợp khi một số entry được đọc thường xuyên.
- Size-aware policy xét lợi ích trên mỗi byte.
- Cost-aware policy ưu tiên giữ node tốn nhiều thời gian để tính lại.
- TTL phù hợp với dữ liệu có freshness window, nhưng cần version để bảo đảm đúng.

Không nên chỉ dùng LRU cho mọi workload. Một entry lớn, hiếm khi đọc nhưng rất đắt để tính lại có thể đáng giữ hơn entry nhỏ, dễ tái tạo.

### 7.4. Spill và storage tier

Khi memory không đủ, runtime có thể spill intermediate xuống local disk hoặc remote storage:

| Tier | Đặc điểm | Dùng khi |
| --- | --- | --- |
| Memory | Đọc nhanh, dung lượng hạn chế, mất khi process chết | Reuse ngắn hạn, hot intermediate |
| Local SSD | Dung lượng lớn hơn memory, phụ thuộc vòng đời worker | Spill, cache cục bộ có thể tái tạo |
| Shared cache/storage | Nhiều worker đọc được, có network overhead | Reuse cross-worker |
| Durable object/database storage | Bền hơn, latency/chi phí ghi đọc cao hơn | Materialization dài hạn, recovery artifact |

Nếu worker bị thay thế, local disk có thể biến mất. Không được xem local spill/cache là durable checkpoint nếu storage không có bảo đảm đó.

## 8. Chọn điểm checkpoint trong graph stateful

Memoization/materialization chủ yếu tối ưu việc tái sử dụng output. Checkpoint có thêm mục tiêu phục hồi computation sau lỗi.

### 8.1. Checkpoint ở đâu?

Các vị trí thường đáng cân nhắc:

- Sau source hoặc ingestion boundary khi source position cần khôi phục.
- Sau stage có computation đắt mà output có thể dùng làm recovery input.
- Sau operator stateful giữ state lớn hoặc khó dựng lại.
- Trước stage downstream rất đắt để retry không phải chạy lại toàn bộ upstream.
- Tại ranh giới stage/batch có thể commit output và bắt đầu một phase độc lập.

Checkpoint đặt quá thường xuyên tăng chi phí snapshot và storage. Đặt quá thưa làm tăng lượng computation phải replay sau failure.

### 8.2. Chi phí kỳ vọng khi failure

Gọi:

- C_cp: chi phí tạo và lưu một checkpoint.
- R: khoảng thời gian giữa hai checkpoint.
- lambda: failure rate trung bình (số failure kỳ vọng trên một đơn vị thời gian).
- C_replay(R): chi phí công việc phải chạy lại khi failure xảy ra.

Checkpoint có lợi khi chi phí checkpoint cộng chi phí replay kỳ vọng thấp hơn chi phí vận hành không có recovery point tương đương.

Trong mô hình đơn giản, failure xảy ra ngẫu nhiên, checkpoint cost cố định là C, failure rate là lambda và công việc phát sinh đều, thời gian checkpoint interval gần tối ưu thường được ước lượng:

\[
R_{opt}\approx\sqrt{\frac{2C}{\lambda}}
\]

Đây là công thức xấp xỉ theo các giả định của mô hình, không phải cấu hình mặc định cho mọi stream processor. Thời gian phục hồi, chi phí restart, checkpoint overlap, storage throughput và failure distribution có thể làm điểm tối ưu thay đổi.

### 8.3. Checkpoint tại stage boundary

Trong batch graph, stage boundary là nơi output của một phase được materialize bền vững. Nếu stage sau lỗi, có thể chạy lại từ boundary gần nhất thay vì chạy lại toàn pipeline.

Ví dụ:

```mermaid
flowchart LR
    INPUT["Raw input"] --> S1["Parse + normalize"]
    S1 --> CP[("Checkpoint / materialized stage")]
    CP --> S2["Join + aggregate"]
    S2 --> OUT["Final output"]
```

Điểm lưu sau Parse + Normalize có lợi nếu stage này đắt và output ổn định. Nếu output dễ tạo lại trong vài mili giây, chi phí durable write có thể không đáng.

### 8.4. Checkpoint stateful operator

Với streaming operator, checkpoint không chỉ lưu output cuối. Nó cần lưu state đang tích lũy, source offsets và channel state theo mode. Ví dụ window aggregate cần lưu accumulator, timer/window metadata và vị trí input tương ứng.

Nếu chỉ materialize output của một window nhưng không lưu state và source position nhất quán, runtime có thể không tiếp tục đúng khi event đến trễ hoặc khi khôi phục giữa window.

## 9. Checkpoint và cache có thể phối hợp thế nào?

Cache có thể được tái tạo sau restore; checkpoint cung cấp recovery point bền. Có một số cách phối hợp:

### 9.1. Cache không durable

Checkpoint lưu state chuẩn. Sau restore, cache memory rỗng và được warm lại khi node được đọc. Cách này đơn giản nếu cache chỉ là tối ưu hiệu năng.

### 9.2. Materialized intermediate bền vững

Output của một stage được ghi vào shared storage kèm version/snapshot ID. Nhiều job hoặc nhiều nhánh có thể đọc lại. Cần quản lý retention và invalidation khi upstream snapshot thay đổi.

### 9.3. Checkpoint metadata tham chiếu materialization

Checkpoint có thể lưu reference đến materialized artifact thay vì copy toàn bộ dữ liệu nếu artifact đã bền, immutable và được quản lý vòng đời phù hợp. Metadata phải gắn đúng version và bảo đảm artifact còn tồn tại khi restore.

### 9.4. Không trộn cache entry và recovery state

Một cache entry có thể bị eviction bất kỳ lúc nào theo budget. Một state handle mà completed checkpoint tham chiếu không thể bị eviction như cache thường. Phải phân biệt ownership, retention và cleanup policy.

## 10. Java 17: memoize node theo dependency version

Ví dụ sau mô phỏng một DAG nhỏ tính tổng tiền. Node SUBTOTAL phụ thuộc UNIT_PRICE và QUANTITY; node TOTAL phụ thuộc SUBTOTAL và SHIPPING. Mỗi cache entry lưu version của dependency trực tiếp. Khi source đổi, node downstream chỉ được tính lại khi consumer yêu cầu và phát hiện dependency version không còn khớp.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

public class IntermediateMemoizationDemo {
    record Node(List<String> dependencies, Function<List<Long>, Long> compute) {}
    record CacheEntry(long value, List<Long> dependencyVersions) {}

    private final Map<String, Long> sourceValues = new HashMap<>();
    private final Map<String, Long> sourceVersions = new HashMap<>();
    private final Map<String, Node> nodes = new HashMap<>();
    private final Map<String, CacheEntry> cache = new HashMap<>();
    private final Map<String, Long> nodeVersions = new HashMap<>();
    private final Map<String, Integer> computeCounts = new HashMap<>();
    private long nextVersion = 1;

    public void setSource(String id, long value) {
        Long previous = sourceValues.put(id, value);
        if (previous == null || previous.longValue() != value) {
            sourceVersions.put(id, nextVersion++);
        }
    }

    public void addNode(
        String id,
        List<String> dependencies,
        Function<List<Long>, Long> compute
    ) {
        nodes.put(id, new Node(List.copyOf(dependencies), compute));
    }

    public long evaluate(String id) {
        if (sourceValues.containsKey(id)) {
            return sourceValues.get(id);
        }

        Node node = nodes.get(id);
        if (node == null) {
            throw new IllegalArgumentException("Unknown node: " + id);
        }

        List<Long> inputValues = new ArrayList<>();
        List<Long> inputVersions = new ArrayList<>();
        for (String dependency : node.dependencies()) {
            inputValues.add(evaluate(dependency));
            inputVersions.add(versionOf(dependency));
        }

        CacheEntry cached = cache.get(id);
        if (cached != null && cached.dependencyVersions().equals(inputVersions)) {
            return cached.value();
        }

        long result = node.compute().apply(List.copyOf(inputValues));
        cache.put(id, new CacheEntry(result, List.copyOf(inputVersions)));
        nodeVersions.put(id, nextVersion++);
        computeCounts.merge(id, 1, Integer::sum);
        return result;
    }

    private long versionOf(String id) {
        Long sourceVersion = sourceVersions.get(id);
        if (sourceVersion != null) {
            return sourceVersion;
        }
        Long derivedVersion = nodeVersions.get(id);
        if (derivedVersion == null) {
            throw new IllegalStateException("Dependency has no computed version: " + id);
        }
        return derivedVersion;
    }

    public Map<String, Integer> computeCounts() {
        return Map.copyOf(computeCounts);
    }

    public static void main(String[] args) {
        var graph = new IntermediateMemoizationDemo();
        graph.setSource("UNIT_PRICE", 1_200);
        graph.setSource("QUANTITY", 3);
        graph.setSource("SHIPPING", 500);

        graph.addNode("SUBTOTAL", List.of("UNIT_PRICE", "QUANTITY"),
            values -> Math.multiplyExact(values.get(0), values.get(1)));
        graph.addNode("TOTAL", List.of("SUBTOTAL", "SHIPPING"),
            values -> Math.addExact(values.get(0), values.get(1)));

        System.out.println("Initial total = " + graph.evaluate("TOTAL"));
        System.out.println("Repeated read = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());

        graph.setSource("SHIPPING", 700);
        System.out.println("After shipping update = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());

        graph.setSource("UNIT_PRICE", 1_500);
        System.out.println("After price update = " + graph.evaluate("TOTAL"));
        System.out.println("Counts = " + graph.computeCounts());
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac IntermediateMemoizationDemo.java
java IntermediateMemoizationDemo
```

Kết quả chính:

```text
Initial total = 4100
Repeated read = 4100
Counts = {SUBTOTAL=1, TOTAL=1}
After shipping update = 4300
Counts = {SUBTOTAL=1, TOTAL=2}
After price update = 5200
Counts = {SUBTOTAL=2, TOTAL=3}
```

Khi SHIPPING đổi, SUBTOTAL vẫn cache hit và chỉ TOTAL tính lại. Khi UNIT_PRICE đổi, SUBTOTAL có version mới; TOTAL phát hiện dependency version thay đổi và tính lại.

**Giới hạn:** ví dụ dùng một JVM, graph tĩnh, source version trong memory và computation thuần. Nó chưa có concurrent evaluation, distributed cache, eviction, TTL, durable storage, transaction hoặc checkpoint. Một runtime production cần bảo đảm việc cập nhật source/version và publish cache entry là thread-safe hoặc được điều phối theo snapshot.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cache kết quả nhưng key thiếu config version | Dùng output từ cấu hình cũ | Đưa config/schema/operator version vào key |
| Lưu mọi node trung gian | Tăng memory, storage và write amplification | Chỉ lưu node có reuse hoặc recovery value |
| Không lưu shared expensive prefix | Nhiều nhánh tính lại cùng công việc | Xem xét materialize trước fan-out |
| Lưu dataset quá lớn cho consumer nhỏ | I/O lớn hơn computation tiết kiệm | Lưu partition hoặc aggregate cần thiết |
| Dùng TTL thay cho invalidation | Có thể trả dữ liệu stale trong TTL | Kiểm tra dependency version/snapshot |
| Cache hàm có side effect hoặc nondeterministic | Kết quả reuse không tương đương lần chạy mới | Tách side effect, khai báo input/seed hoặc không cache |
| Evict state mà checkpoint đang tham chiếu | Checkpoint không restore được | Tách cache eviction khỏi checkpoint retention |
| Coi local disk cache là durable | Mất dữ liệu khi worker bị thay thế | Dùng shared durable storage hoặc tái tạo |
| Checkpoint quá thường xuyên | Tốn I/O, CPU và metadata | Đo checkpoint cost và failure/recovery objective |
| Checkpoint quá thưa | Replay nhiều công việc sau failure | Điều chỉnh interval theo cost và failure rate |
| Không theo dõi cache hit và bytes | Không biết materialization có lợi không | Đo hit rate, avoided compute, read/write bytes |

## 12. Quan sát và tối ưu vận hành

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| cache_hit_total / cache_miss_total | Tần suất tái sử dụng kết quả |
| cache_hit_ratio | Tỷ lệ truy cập có thể dùng cache |
| cache_bytes | Dung lượng cache hiện tại |
| cache_evictions_total | Số entry bị loại |
| cache_stale_rejections_total | Số entry bị từ chối do dependency version |
| materialization_write_bytes | Dữ liệu ghi tại materialization point |
| materialization_read_bytes | Dữ liệu downstream đọc lại |
| compute_time_avoided | Thời gian tính toán ước tính đã tiết kiệm |
| intermediate_lifetime | Thời gian intermediate còn được giữ |
| spill_bytes | Dung lượng spill xuống disk/storage |
| checkpoint_bytes | Dung lượng checkpoint |
| checkpoint_duration | Thời gian tạo checkpoint |
| recovery_replay_records | Số record/công việc phải replay sau restore |

Đây là tên metric gợi ý; tên thực tế tùy runtime. Không gắn mọi cache key hoặc entity ID vào metric label nếu cardinality cao; dùng log/trace để điều tra entry cụ thể.

### 12.1. Benchmark cần có

- Không cache so với cache memory.
- Cache local so với shared storage.
- Một consumer so với nhiều consumer.
- Output nhỏ so với output lớn.
- Hit rate cao so với thấp.
- Dependency thay đổi thường xuyên so với ổn định.
- Cache warm so với cold start.
- Worker restart làm mất local cache.
- Checkpoint interval khác nhau và failure/replay mô phỏng.
- Materialize toàn bộ dataset so với theo partition.

Đo cả computation time, serialization, write/read, network, memory peak, eviction và restore. Chỉ đo latency của cache hit có thể bỏ qua chi phí tạo cache và invalidation.

## 13. Quy trình lựa chọn điểm lưu

1. **Vẽ dependency graph:** xác định shared subgraph, fan-out, điểm hội tụ và stateful operator.
2. **Đo chi phí node:** CPU, I/O, external calls, latency và kích thước output.
3. **Ước lượng reuse:** consumer thực tế, tần suất đọc và hit rate dự kiến.
4. **Xác định freshness:** input/config/schema thay đổi thường xuyên đến mức nào?
5. **Chọn cơ chế:** memoization cho phép tính thuần; cache cho reuse tạm; materialization cho ranh giới dữ liệu; checkpoint cho recovery.
6. **Chọn vị trí:** trước fan-out, sau computation đắt, trước stage dễ retry hoặc tại stateful boundary.
7. **Chọn granularity:** toàn graph, node, partition, key range hay window.
8. **Chọn storage tier:** memory, local disk, shared cache hoặc durable storage.
9. **Thiết kế invalidation:** dependency version, content hash, schema/config version và hidden inputs.
10. **Đặt budget/retention:** liveness, eviction, spill, TTL và checkpoint retention.
11. **Đo lợi ích:** cache hit, compute avoided, bytes, peak memory và recovery time.
12. **Kiểm chứng correctness:** so sánh output cache/materialized với full recomputation trên cùng snapshot và thử restore sau failure.

## 14. Bài tập thực hành

### Bài 1: chọn node để materialize

Một graph có:

```text
Raw -> Parse -> Normalize -> Enrich
                                  |-> Sales report
                                  |-> Risk model
                                  |-> Export
```

Enrich tốn 70 giây, mỗi nhánh downstream tốn 10 giây và có ba consumer.

1. Node nào là ứng viên materialization tốt nhất?
2. Vì sao lưu trước Enrich có thể không tiết kiệm bằng lưu sau Enrich?
3. Nêu hai trường hợp khiến lưu sau Enrich không còn có lợi.

### Bài 2: tính chi phí

Một node tốn 60 giây để tính. Ghi output tốn 4 giây, mỗi consumer đọc tốn 1 giây, invalidation/metadata tốn 2 giây. Có 5 consumer.

1. Tính chi phí nếu recompute cho từng consumer.
2. Tính chi phí nếu materialize một lần.
3. Materialization tiết kiệm bao nhiêu giây theo giả định?

### Bài 3: cache key và hidden dependency

Một node normalize dữ liệu dựa trên input records và một file cấu hình mapping. Cache key hiện chỉ chứa input content hash.

1. Điều gì xảy ra nếu mapping file thay đổi?
2. Cần bổ sung gì vào cache key?
3. Vì sao TTL dài không giải quyết đúng vấn đề?

### Bài 4: memory liveness

Một intermediate 2 GB được hai consumer dùng ở thời điểm 1 và 3. Consumer đầu hoàn tất ở thời điểm 2.

1. Khi nào runtime có thể giải phóng intermediate nếu biết trước cả hai consumer?
2. Nếu cache muốn giữ kết quả cho query tương lai, cần policy nào?
3. Vì sao chạy hai nhánh song song có thể làm peak memory tăng?

### Bài 5: chọn storage tier

Chọn tier phù hợp:

1. Kết quả nhỏ, được đọc lại liên tục trong vài giây.
2. Dataset trung gian cần chia sẻ giữa worker và có thể tái tạo.
3. Artifact batch phải tồn tại qua lần deploy và được job khác đọc.
4. State của streaming operator cần khôi phục cùng source offset sau failure.

### Bài 6: checkpoint interval

Một checkpoint tốn 20 giây để tạo. Failure rate trung bình là 1 lần mỗi 10 giờ. Dùng mô hình đơn giản:

\[
R_{opt}\approx\sqrt{\frac{2C}{\lambda}}
\]

1. Đổi đơn vị và ước lượng interval gần tối ưu.
2. Nêu hai giả định làm công thức chỉ là ước lượng.
3. Nếu checkpoint storage chậm hơn gấp đôi, interval tối ưu theo mô hình thay đổi thế nào?

### Bài 7: cache hay checkpoint?

Một node tính feature vector từ dữ liệu chuẩn hóa. Feature vector được dùng bởi ba model trong cùng job. Sau đó worker có thể bị restart.

1. Cơ chế nào giúp ba model không phải tính lại feature vector?
2. Cơ chế nào giúp phục hồi state của job sau restart?
3. Có thể lưu feature vector ở shared durable storage và checkpoint chỉ giữ reference trong trường hợp nào?

### Đáp án tham khảo

- **Bài 1:** Enrich là ứng viên tốt vì chi phí cao và có ba consumer. Lưu trước Enrich vẫn phải chạy Enrich ở mỗi nhánh nếu nhánh cần output enrich. Lưu sau Enrich tránh ba lần chạy. Không có lợi nếu chỉ một consumer thực sự đọc, output quá lớn, dependency thay đổi liên tục hoặc write/read đắt hơn compute tiết kiệm.
- **Bài 2:** Recompute = 5 × 60 = 300 giây. Materialize = 60 + 4 + 5 × 1 + 2 = 71 giây. Tiết kiệm khoảng 229 giây.
- **Bài 3:** Cache cũ vẫn được xem là hit dù mapping đã thay đổi, tạo output sai. Thêm mapping content hash/version và có thể schema/operator version. TTL chỉ giới hạn thời gian stale tối đa theo cấu hình, không bảo đảm cache đúng ngay sau thay đổi.
- **Bài 4:** Nếu biết cả hai consumer, có thể giải phóng sau lần đọc cuối ở thời điểm 3. Nếu muốn reuse ngoài graph hiện tại, cần cache budget và eviction như LRU/LFU/cost-aware. Chạy hai nhánh song song có thể khiến nhiều intermediate lớn cùng sống trong memory.
- **Bài 5:** (1) Memory cache; (2) Shared cache/storage có thể tái tạo; (3) Durable object/database storage; (4) Checkpoint storage có source position và operator state nhất quán.
- **Bài 6:** C = 20 giây; lambda = 1/36000 lần/giây. R ≈ sqrt(40 × 36000) = sqrt(1.440.000) ≈ 1.200 giây, tức khoảng 20 phút. Công thức giả định failure ngẫu nhiên với rate ổn định và checkpoint cost cố định; bỏ qua hoặc đơn giản hóa recovery/restart và checkpoint overlap. Nếu C tăng gấp đôi, interval theo công thức tăng theo căn bậc hai, thành khoảng 20 × sqrt(2) ≈ 28,3 phút.
- **Bài 7:** Memoization/materialization feature vector giúp ba model dùng chung kết quả trong job. Checkpoint lưu state job, source position và metadata phục hồi. Shared durable artifact có thể được tham chiếu nếu immutable, đã commit bền vững, version/snapshot ID được gắn vào checkpoint và retention bảo đảm artifact còn tồn tại khi restore.

## Tổng kết

Ghi nhớ kết quả trung gian giúp graph tránh tính lại shared subgraph, nhưng mỗi điểm lưu tiêu tốn bộ nhớ, I/O và chi phí invalidation. Memoization phù hợp với phép tính thuần và cache key đầy đủ; materialization phù hợp với output đắt được nhiều consumer dùng; checkpoint bảo vệ recovery point nhất quán cho graph stateful. Nên ưu tiên node có recompute cost cao, reuse thực tế lớn và output có kích thước hợp lý, thường ở sau phần computation chung hoặc tại ranh giới stage. Cache phải gắn với dependency version, schema và cấu hình; liveness/eviction quản lý memory; checkpoint retention phải tách khỏi cache eviction. Đo compute avoided, hit rate, bytes, peak memory và recovery time để xác nhận điểm lưu thực sự cải thiện hệ thống.
