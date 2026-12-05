# Đánh giá hiệu quả làm nóng bằng tỷ lệ sử dụng dữ liệu đã nạp

> **Chương:** Làm mới dữ liệu  
> **Module:** `DATA_CACHING`

## 1. Làm nóng nhiều không có nghĩa là làm nóng hiệu quả

Một hệ thống thương mại điện tử vừa triển khai phiên bản mới. Để tránh cache lạnh (cold cache), nhóm vận hành chạy **cache warm-up**: lấy thông tin nhiều sản phẩm từ database và ghi sẵn vào Redis hoặc Caffeine trước khi traffic tăng. Dashboard cho thấy 80.000 entry đã được nạp thành công, cache hit rate sau triển khai cũng khá cao.

Nhưng trong 30 phút đầu, khách hàng chỉ thực sự truy cập 23.000 trong số 80.000 entry ấy. Hàng chục nghìn entry còn lại vẫn chiếm bộ nhớ, có thể làm các key nóng bị eviction. Công việc nạp trước cũng đã tạo tải lên database và network. **Đếm số entry preload thành công không đủ để biết warm-up có đáng làm hay không.**

Một chỉ số quan trọng là **tỷ lệ sử dụng dữ liệu đã nạp** (*warm-up utilization rate*): trong tập entry được làm nóng thành công, có bao nhiêu entry thực sự được request phục vụ, hoặc bao nhiêu dung lượng được sử dụng, trong một cửa sổ đo xác định?

Tuy nhiên, chỉ số này không nên đứng một mình. Một key nóng được dùng hàng nghìn lần có thể mang giá trị lớn hơn hàng nghìn key chỉ được đọc một lần; ngược lại, nạp 100.000 key để đổi lấy 10.000 hit cũng có thể không kinh tế nếu nguồn phải xử lý 100.000 truy vấn warm-up. Bài học này hướng dẫn cách định nghĩa, đo và **diễn giải đúng** tỷ lệ sử dụng bên cạnh độ trễ, tải nguồn, độ mới và dung lượng.

Trong module **DATA_CACHING**, mục tiêu là thiết kế cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; thực hành với **Caffeine, Redis và Spring Cache** để giảm độ trễ/tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Warm-up là một phần của vận hành làm mới dữ liệu, không phải cách bỏ qua các giới hạn đó.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số key dự kiến nạp**, **số entry nạp thành công**, **số entry được sử dụng** và **số lượt hit thực tế**.
2. Tính **key utilization**, **byte-weighted utilization** và các chỉ số về lượt đọc từ cohort warm-up.
3. Chọn cửa sổ đánh giá, gắn cohort/campaign và phân biệt preload hit với cache hit do traffic tự làm đầy.
4. Đánh giá lợi ích của warm-up theo p95/p99, số lần đọc nguồn được tránh, CPU/memory và chi phí khởi tạo.
5. Thiết kế cách đo phù hợp với Redis L2, Caffeine L1, Spring Cache và nhiều JVM mà không tạo metric cardinality quá lớn.
6. Chọn tập key ưu tiên nạp, giới hạn concurrency/độ mới và kiểm thử bằng canary/holdout.
7. Nhận diện những cách làm tăng tỷ lệ sử dụng trên báo cáo nhưng lại làm hiệu năng hoặc tính đúng đắn xấu đi.

## 2. Warm-up là gì, và “đã sử dụng” có nghĩa là gì?

**Cache warm-up / preloading / prewarming** là chủ động đưa giá trị vào cache **trước khi request người dùng đầu tiên cần giá trị đó**, thường khi triển khai mới, restart, failover, scale-out, mở chiến dịch hoặc sau khi invalidation diện rộng.

Ví dụ:

```text
Trước khi traffic tăng:
  Chọn danh sách ID dự đoán được đọc nhiều
  → Đọc nguồn theo ngân sách tải
  → Ghi cache với TTL và version phù hợp
  → Bắt đầu phục vụ traffic

Trong cửa sổ đánh giá:
  Người dùng đọc key
  → Nếu hit đúng entry preload còn hợp lệ:
       ghi nhận "entry preload đã được sử dụng"
  → Nếu miss hoặc đã bị ghi đè bằng entry khác:
       không tự quy công lao cho preload cũ
```

### 2.1. Từ khóa cần thống nhất

| Thuật ngữ | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| `Candidate` | Key dự kiến sẽ làm nóng | Key đã thật sự được nạp |
| `Attempted` | Một lần thử preload một key | Entry đã được ghi và còn dùng được |
| `Successfully warmed` | Entry đã được ghi vào đúng cache/tầng, có version và chính sách hợp lệ | Entry chắc chắn còn tồn tại đến cuối cửa sổ |
| `Used warmed key` | Một key trong cohort preload có ít nhất một request thật **hit đúng entry được preload**, trong cửa sổ đo | Số lượt hit hoặc số key bất kỳ từng được đọc |
| `Warm-served hit` | Một lượt request được phục vụ bằng entry thuộc cohort preload | Mọi cache hit, kể cả do request trước tự nạp |
| `Evicted/expired before use` | Entry preload bị loại hoặc hết hạn trước khi có request dùng | Bằng chứng value không bao giờ hữu ích trong tương lai |
| `Cohort / warm run` | Tập entry của một chiến dịch warm-up với ID và thời gian cụ thể | Một namespace sống qua nhiều lần cập nhật |

**Dùng thật** phải được xác định theo hành vi **request nghiệp vụ**, không phải việc warm-up worker vừa ghi xong tự `GET` để kiểm tra, tác vụ health-check, metric crawler hay worker đọc để tự refresh. Nếu các lượt đọc nội bộ cũng có giá trị, hãy đo thành **nhóm riêng** để không thổi phồng mức sử dụng của người dùng.

### 2.2. Dữ liệu “được sử dụng” nhưng đã cũ có được tính không?

Một entry preload có thể được đọc, nhưng payload đã cũ so với database. Vì vậy nên có hai biến thể:

- **Utilization thô:** request thực sự hit entry preload dù chưa kiểm tra sâu tính đúng đắn.
- **Utilization hợp lệ:** request hit entry preload **đáp ứng hợp đồng phiên bản, freshness, tenant và quyền truy cập**.

Chỉ biến thể thứ hai có thể dùng làm bằng chứng warm-up mang lại lợi ích hợp lệ. Một tỷ lệ sử dụng cao nhưng hệ thống trả giá sản phẩm cũ không phải thành công của `DATA_CACHING`.

## 3. Ba tỷ lệ nên tính tách biệt

Giả sử một chiến dịch warm-up có định danh `runId` và cửa sổ quan sát `W = [t_start, t_end)`. Tập `S` gồm **những entry/key được preload thành công** trong phạm vi cache đã định; `U` là các key trong `S` có ít nhất một request thật hit **entry preload** trong `W`.

### 3.1. Key utilization: tỷ lệ key nạp trước thực sự được dùng

```text
Key utilization (%) =
    số key preload thành công có ít nhất 1 lần được dùng trong W
    ----------------------------------------------------------- × 100
             số key preload thành công thuộc cohort S
```

Ví dụ `|S| = 80.000`, `|U| = 23.000`:

```text
Key utilization = 23.000 / 80.000 × 100 = 28,75%
```

**Mẫu số phải rõ:** 80.000 là số **key khác nhau đã warm thành công**, không phải 80.000 lần gọi preload nếu worker retry cùng một key. Nếu dùng cả những key dự kiến nhưng preload thất bại làm mẫu số, chỉ số sẽ trộn hiệu quả **chọn tập** với hiệu quả **thực thi**.

Vì vậy đo thêm:

```text
Warm-up completion rate =
    số key preload thành công
    ------------------------ × 100
    số key dự kiến nạp
```

Completion rate phản ánh worker hoàn thành nhiệm vụ nạp. **Key utilization** phản ánh chọn tập nạp có bám sát nhu cầu thật hay không. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

### 3.2. Byte-weighted utilization: phần dung lượng preload được dùng

Nếu entry recommendation 40 KiB cạnh tranh với entry sản phẩm 2 KiB, mỗi entry tính “1 key” sẽ che giấu sự lãng phí RAM. Cần đo **trọng số bộ nhớ**:

```text
Byte-weighted utilization (%) =
     tổng residentBytes/estimatedWeight của entry preload đã dùng
     ---------------------------------------------------------- × 100
     tổng residentBytes/estimatedWeight của entry preload thành công
```

Giữ cách ước lượng **cùng đơn vị tại thời điểm preload**, và chỉ cộng trọng số của mỗi entry một lần trong tử số. Với Caffeine, `weigher` có thể dùng trọng số do ứng dụng ước lượng chứ không phản ánh đúng mọi byte heap. Với Redis, `MEMORY USAGE` là phép đo/ước lượng trên key và còn có overhead allocator, replication và bộ nhớ tiến trình. Cần nêu rõ **đây là tỷ lệ theo ước lượng/trọng số**, không mặc định là phần trăm RAM vật lý đã được tiết kiệm.

Nếu một entry được thay thế trong khi cửa sổ đang chạy, phải quy định cohort theo **thế hệ entry** thay vì chỉ theo key. Chỉ phiên bản đã preload mới được cộng vào khối lượng “đã dùng”; không lấy lần đọc một bản mới do demand load thay thế để chứng minh bản preload cũ hữu ích.

### 3.3. Warm-hit contribution: đóng góp lượt đọc từ entry đã làm nóng

Ngoài số key duy nhất, có thể đo:

```text
Warm-hit contribution (%) =
    số request hợp lệ hit entry thuộc warm-up cohort trong W
    ------------------------------------------------------ × 100
              tổng request cache-eligible trong W
```

Chỉ số này cho thấy lượng **traffic thực tế** đã dùng entry được nạp trước. Một số nhóm thích tính tỷ lệ warm hit **trong toàn bộ cache hits**; đó là chỉ số khác:

```text
Share of cache hits from warm cohort (%) =
    warm-served cache hits / total valid cache hits × 100
```

**Không được gọi hai tỷ lệ trên là “key utilization”**. Một key nóng được 10.000 request đọc vẫn chỉ đóng góp **một key** vào `U` nhưng **10.000 lượt** vào tử số của warm-hit contribution.

### 3.4. Bảng so sánh mẫu số và tác dụng

| Chỉ số | Tử số | Mẫu số | Trả lời câu hỏi |
| --- | --- | --- | --- |
| Completion | Key preload thành công | Key dự kiến preload | Worker có hoàn tất chiến dịch không? |
| Key utilization | Key preload được request dùng ≥ 1 lần | Key preload thành công | Chọn tập key có đúng nhu cầu không? |
| Byte-weighted utilization | Tổng trọng số entry preload đã được dùng | Tổng trọng số entry preload thành công | Dung lượng nạp trước có đang được khai thác không? |
| Warm-hit contribution | Lượt hit hợp lệ từ entry preload | Tổng request hợp lệ cho cache | Warm-up phục vụ bao nhiêu traffic? |
| Warm-share of hits | Lượt hit hợp lệ từ entry preload | Tổng cache hit hợp lệ | Đóng góp vào tổng hit đến từ đâu? |
| Unused-before-expiry | Entry preload hết hạn/evict trước khi được dùng | Entry preload thành công | Có đang nạp quá nhiều dữ liệu vô ích không? |

**Không có một tỷ lệ duy nhất đủ kết luận warm-up hiệu quả.** Muốn đánh giá chi phí/lợi ích, phải thêm tốc độ nạp, tác động nguồn và độ trễ.

## 4. Ví dụ tính toán đầy đủ: 80.000 entry preload

Giả sử một chiến dịch vừa triển khai làm nóng hai nhóm:

| Nhóm | Key preload thành công | Dung lượng ước tính lúc preload | Key được sử dụng trong 30 phút đầu | Dung lượng của key đã dùng |
| --- | ---: | ---: | ---: | ---: |
| Danh mục sản phẩm | 50.000 | 100 MiB (≈ 2,048 KiB/key) | 20.000 | 40 MiB |
| Gợi ý sản phẩm | 30.000 | 240 MiB (≈ 8,192 KiB/key) | 3.000 | 24 MiB |
| **Tổng** | **80.000** | **340 MiB** | **23.000** | **64 MiB** |

Các kích thước là giả định để học công thức, không phải số đo của một hệ thống thật.

```text
Key utilization của catalog = 20.000 / 50.000 = 40,00%
Key utilization của gợi ý =  3.000 / 30.000 = 10,00%

Key utilization toàn chiến dịch = 23.000 / 80.000 = 28,75%

Byte-weighted utilization = 64 MiB / 340 MiB × 100 ≈ 18,82%
```

**Diễn giải:** một phần lớn bộ nhớ preload thuộc nhóm gợi ý nhưng rất ít key ở nhóm đó được truy cập. Tỷ lệ theo byte thấp hơn tỷ lệ theo key vì các entry gợi ý lớn hơn. Đây là dấu hiệu cần cân nhắc **giảm quota/admission preload cho gợi ý** hoặc chọn tập nóng chính xác hơn, chứ không tự động tăng cache memory để giữ tất cả.

Giả sử thêm rằng trong 30 phút này API nhận **1.200.000 request cache-eligible**, trong đó **500.000 lượt là cache hit hợp lệ** và **320.000 lượt hit đúng entry thuộc cohort preload**:

```text
Warm-hit contribution = 320.000 / 1.200.000 = 26,67%

Warm-share of cache hits = 320.000 / 500.000 = 64,00%
```

Ba kết luận **cùng đúng**:

1. Chỉ **28,75% key** preload được sử dụng.
2. Chỉ **18,82% dung lượng ước tính** của các entry preload được sử dụng.
3. Các entry được sử dụng đó vẫn phục vụ **320.000 lượt hit**, tức **26,67% traffic** trong cửa sổ.

Do đó không thể chỉ nhìn key utilization thấp mà lập tức kết luận warm-up vô giá trị. Một tập nhỏ hot key có thể đem lại phần lớn lợi ích. Nhưng cũng không thể chỉ nhìn 320.000 hit mà khẳng định warm-up đã **tránh được 320.000 lần đọc database**; cần xét đường đối chứng.

## 5. Hit của preload không đồng nghĩa tất cả đều do preload tạo ra

Đây là sai lầm quan trọng khi đánh giá làm nóng.

**Không warm-up:** request đầu tiên tới `P42` có thể miss, tải DB rồi ghi cache. 999 request tiếp theo vào cùng `P42` đều hit.  
**Có warm-up:** cả 1.000 request vào `P42` có thể hit.

```text
Không preload, trong giả định đơn giản:
  Request đầu tiên: 1 cache miss, 1 nguồn load
  999 request sau: 999 cache hit

Có preload:
  Warm-up: 1 nguồn load trước traffic
  1.000 request sau: 1.000 cache hit
```

Kết quả warm-up giảm độ trễ **request đầu tiên**, có thể tránh burst khi nhiều request cùng đến, nhưng tổng số lần đọc nguồn trong ví dụ đơn giản vẫn là **1** (chỉ chuyển thời điểm tải từ request sang job warm-up). Lấy cả 1.000 warm hit rồi gọi là “1.000 DB queries saved” là **over-attribution**.

### 5.1. Tính chi phí preload cùng với lợi ích

Các biến cần theo dõi:

- `WarmOriginCalls`: số lời gọi nguồn do worker warm-up thực hiện, kèm fan-out/batch và chi phí.
- `DemandOriginCalls`: số lời gọi nguồn từ request người dùng sau warm-up.
- `OriginCallsControl`: số lời gọi nguồn của nhóm đối chứng không warm-up dưới traffic tương đương.
- `ColdMissLatencySaved`: độ trễ request đầu tiên được giảm hoặc chuyển khỏi đường request.
- `WarmResourceCost`: CPU, DB connections, Redis network, RAM, retries, job duration.

Một phép so sánh đơn giản:

```text
Nguồn tổng của nhóm thử = WarmOriginCalls + DemandOriginCalls

Chênh lệch tải nguồn ≈ OriginCallsControl
                      − (WarmOriginCalls + DemandOriginCalls)
```

Chênh lệch có thể **âm**: warm-up nạp nhiều entry không bao giờ được dùng khiến tổng truy vấn nguồn tăng, dù p99 request tại thời điểm triển khai tốt hơn. Đó không nhất thiết là thất bại nếu mục tiêu chính là **giảm lỗi/độ trễ lúc cold start** và nguồn có thể chịu tải preload ngoài giờ cao điểm; cần ghi rõ trade-off.

### 5.2. Chi phí mỗi key được sử dụng

Một chỉ số phụ hữu ích:

```text
Warm-load cost per used key =
    tổng chi phí warm-up (hoặc origin calls)
    ---------------------------------------
           số key preload được dùng
```

Trong ví dụ 80.000 key preload thành công, 23.000 key được dùng, giả sử đúng một DB call cho mỗi key:

```text
80.000 / 23.000 ≈ 3,48 DB calls preload / used key
```

Đây không phải tỷ lệ truy vấn “tiết kiệm”, mà chỉ cho thấy **chi phí để đạt một key thực sự hữu ích** theo mô hình đã giả định. Preload bằng truy vấn batch hoặc snapshot có chi phí khác một query online; khi đó phải tính CPU/I/O/network/latency thực thay vì chỉ đếm số call.

## 6. Cửa sổ đo quyết định cách diễn giải

Một entry có thể có ích trong 5 phút đầu rồi hết hạn; một entry khác chỉ được dùng ở phút thứ 40. Nếu báo cáo chỉ chọn cửa sổ 10 phút hoặc 60 phút, tỷ lệ sử dụng sẽ khác nhau dù tập preload giống hệt.

### 6.1. Định nghĩa cohort, epoch và thời điểm bắt đầu

Mỗi warm-up run nên có:

```text
runId: warm-catalog-2026-12-05-a
cacheTier: Redis-L2
selectionPolicy: top-viewed-products
startAt: t0
endLoadingAt: t1
observationWindow: [t1, t1 + 30 phút)
loadStatus: SUCCESS | FAILED | SKIPPED
valueVersion: phiên bản nguồn đã nạp
entryGeneration: thế hệ preload
estimatedWeight: byte/trọng số theo định nghĩa nhất quán
```

Đây là các **trường minh họa**, không phải cấu trúc do Caffeine/Redis tự tạo. Nếu warm-up kéo dài 20 phút mà quan sát tính từ lúc khởi chạy, key nạp sớm có nhiều thời gian được dùng hơn key nạp cuối. Có hai cách báo cáo:

1. **Cửa sổ theo chiến dịch:** quan sát sau lúc tất cả preload quan trọng đã hoàn thành, phù hợp đánh giá triển khai.
2. **Cửa sổ theo entry:** mỗi entry có khoảng quan sát bằng nhau kể từ lúc nạp xong, phù hợp so sánh công bằng độ hữu ích của nhóm key.

Nên nêu rõ lựa chọn. Không so trực tiếp tỷ lệ của hai chiến dịch có traffic, TTL hoặc cửa sổ quan sát rất khác nhau.

### 6.2. Đừng coi “chưa dùng” là “sẽ không bao giờ dùng”

```mermaid
flowchart LR
    A[Chọn cohort warm-up] --> B[Nạp entry có runId/version]
    B --> C[Entry sẵn sàng cho request]
    C --> D{Có request thật hit entry?}
    D -- Có --> E[Used: đếm một key duy nhất]
    D -- Chưa --> F{Entry còn sống trong cửa sổ?}
    F -- Có --> G[Chưa được dùng, tiếp tục quan sát]
    F -- Không --> H[Hết hạn/evicted trước khi dùng]
    E --> I[Đo hit count, trọng số, latency]
```

Một key không được đọc trong 10 phút vẫn có thể được đọc ở phút 20 nếu TTL cho phép. Vì vậy nên hiển thị **đường cong utilization tích lũy theo tuổi entry**:

| Thời gian sau preload | Key utilization tích lũy (ví dụ) |
| --- | ---: |
| 5 phút | 11% |
| 15 phút | 22% |
| 30 phút | 28,75% |
| 60 phút | 31% |

Nếu tỷ lệ tăng rất ít sau phút 30, có thể chọn cửa sổ ngắn hơn hoặc loại các key chưa được dùng sau thời gian đó. Nhưng phải xét TTL, traffic theo giờ, campaign và chu kỳ kinh doanh; đây chỉ là **ví dụ**, không phải chuẩn.

### 6.3. Xử lý TTL, eviction và invalidation

Một entry preload có thể không được dùng vì:

- TTL quá ngắn so với thời gian từ preload tới request.
- Eviction do `maximumSize`, `maximumWeight` hay Redis `maxmemory`.
- Invalidation hợp lệ vì dữ liệu nguồn đã thay đổi.
- Một lần refresh/demand write thay thế entry preload trước khi người dùng đọc.
- Khách hàng thực sự không cần key đó.

Năm trường hợp trên dẫn đến **những hành động tối ưu khác nhau**. Nếu entry bị eviction sớm, vấn đề có thể là **dung lượng hoặc thứ tự nạp** chứ không phải chính sách chọn key sai. Nếu bản nạp bị invalidation thường xuyên, cần làm nóng sát thời điểm sử dụng hoặc tránh nạp dữ liệu thay đổi quá nhanh.

## 7. Ghi nhận sử dụng thật: attribution không được theo mỗi key name

Giả sử warm-up đã preload `product:P42` với version `v7`, nhưng sau đó một request khác nạp lại `v8` và thay thế cùng key trước khi có lượt sử dụng. Nếu chỉ nhìn “P42 thuộc danh sách preload và có cache hit”, báo cáo sẽ **nhận công lao sai cho bản preload v7**.

Nên phân biệt:

- **Cohort membership của key:** P42 từng được chọn.
- **Lineage của entry:** giá trị đang phục vụ có thực sự đến từ lần preload `runId` với version/generation đó không?
- **Kết quả hit hợp lệ:** entry có đáp ứng hợp đồng freshness và quyền truy cập ở thời điểm phục vụ không?

### 7.1. Gắn metadata vào giá trị cache

Một cấu trúc envelope tham khảo:

```text
CachedValue {
    payload,
    sourceVersion,
    loadedAt,
    loadedBy: WARMUP | DEMAND | REFRESH,
    warmRunId: optional,
    entryGeneration,
    estimatedWeight
}
```

Trên cache hit, nếu `loadedBy = WARMUP` và `warmRunId` khớp campaign, service có thể ghi nhận **một lượt warm hit**. Lần đầu một **entry generation** được request thật sử dụng sẽ đánh dấu **unique used**.

Nếu một entry đã bị ghi đè, thông tin `warmRunId` không còn gắn với giá trị mới (trừ khi chính giá trị mới cũng được nạp bằng một run khác). Điều này ngăn báo cáo cộng các lượt hit của entry mới vào cohort cũ.

**Trade-off:** metadata tăng payload/memory và chi phí serialize. Với hệ thống lớn, có thể instrument một phần traffic hoặc dùng sidecar event đo có kiểm soát thay vì gắn nhiều trường vào mọi cached value. Cần đánh đổi độ chính xác của phép đo với chi phí quan sát.

### 7.2. Không tự tạo lượt dùng bằng kiểm thử warm-up

Các lệnh kiểm tra từ worker như `GET`/`getIfPresent` sau khi nạp có thể xác minh dữ liệu đã ghi được, nhưng **không được tính** vào tử số key utilization. Tương tự:

- Health check và admin preview nên gắn traffic type riêng.
- Refresh-ahead worker đọc lại entry không phải request người dùng.
- Warm-up loader có thể kiểm tra cache trước khi nạp; lượt kiểm tra này không phải một user hit.
- Probe kiểm tra SLO cần tách khỏi lưu lượng khách hàng khi đánh giá nhu cầu thực.

Nếu cần tính lượt sử dụng bởi các job nội bộ, hãy cung cấp metric thứ hai, rõ tên và phạm vi.

### 7.3. Đếm distinct keys mà không làm nổ cardinality

Không gắn `cacheKey` hoặc `userId` vào label Prometheus để đếm unique: số series có thể tăng tới hàng triệu, gây tốn tài nguyên và rò thông tin.

Các cách đo:

| Cách | Đặc điểm | Giới hạn |
| --- | --- | --- |
| Set chính xác theo cohort | Đếm đúng số key đã được dùng nếu dữ liệu đầy đủ | Bộ nhớ/lưu trữ tăng theo số key |
| Bitmap theo ID đã ánh xạ ổn định | Tiết kiệm khi ID liên tục, biết kích thước tập | Cần mapping và xử lý generation/cohort |
| HyperLogLog (`PFADD`/`PFCOUNT` trên Redis) | Ước lượng cardinality dùng ít bộ nhớ | Có sai số; cần scope run/tier và dedupe ID đúng |
| Sampled tracing | Ít overhead ở lưu lượng lớn | Cần ước lượng thống kê; sai số cao với key ít truy cập |
| Client counters theo cohort | Đếm lượt hit dễ triển khai | Không suy ra **số key duy nhất** nếu thiếu bộ đếm distinct |

Để báo cáo U_key, cần đếm **unique entry identities** (ví dụ `runId + key + entryGeneration`). Nếu một key được preload hai lần vào hai campaign, chỉ đánh dấu sử dụng cho campaign có **entry thực sự phục vụ**; không cộng một lượt đọc cho cả hai.

## 8. Triển khai đo với Caffeine local

Caffeine là cache nằm trong **mỗi JVM**. Có thể ghi metadata cohort vào value và đo tại **đường đọc thực sự của API**, thay vì chỉ nhìn `cache.stats()`.

### 8.1. Phác thảo Java có tách warm load và demand read

```java
record CacheEnvelope<V>(
    V value,
    long sourceVersion,
    String loadedBy,
    String warmRunId,
    long entryGeneration,
    int estimatedWeight
) {}

// Ví dụ cache local; ProductView, repository và metrics do ứng dụng định nghĩa.
Cache<String, CacheEnvelope<ProductView>> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void prewarm(String id, String runId) {
    ProductSnapshot snapshot = repository.loadSnapshot(id);
    if (snapshot == null) return;
    CacheEnvelope<ProductView> envelope = new CacheEnvelope<>(
        snapshot.view(), snapshot.version(), "WARMUP", runId,
        nextEntryGeneration(id), estimateWeight(snapshot.view())
    );
    products.put(id, envelope);
    warmMetrics.recordLoaded(runId, id, envelope.estimatedWeight());
}

ProductView readFromApi(String id) {
    CacheEnvelope<ProductView> cached = products.getIfPresent(id);
    if (cached != null && satisfiesReadContract(cached, id)) {
        if ("WARMUP".equals(cached.loadedBy())) {
            warmMetrics.recordUserHit(
                cached.warmRunId(), id, cached.entryGeneration()
            );
        }
        return cached.value();
    }
    // Phải có load/invalidation/version guard phù hợp cho miss hoặc stale.
    return loadWithCoalescingAndDeadline(id);
}
```

Đây là **phác thảo**, không phải lớp Java hoàn chỉnh; cần imports, repository, policy, metrics và xử lý concurrency thực tế. `recordUserHit` phải ghi increment hit và **distinct used một lần theo entry**, hoặc dùng bộ đếm distinct có thể dedupe. Nó không được biến bản stale thành dữ liệu hợp lệ chỉ vì có `warmRunId`.

Một lưu ý concurrency: nếu cache entry bị eviction giữa `getIfPresent` và phép đo, lần `getIfPresent` vừa trả giá trị vẫn có thể là một **hit hợp lệ tại thời điểm đọc**. Nhưng phải chọn định nghĩa attribution nhất quán, đặc biệt khi có invalidation đồng thời.

### 8.2. Đọc `cache.stats()` đúng phạm vi

Khi dùng `recordStats()`, Caffeine cung cấp thống kê hit/miss/load/eviction trong phạm vi instance/caching implementation. Nó **không tự biết key nào được preload** hay request nào là người dùng. Muốn có warm-up utilization phải thêm instrumentation ở nơi biết **runId và lineage của entry**.

Không lấy `cache.stats().hitRate()` của một JVM làm U_key của chiến dịch toàn cụm. Cache local trên nhiều JVM có các tập entry, TTL và tình trạng cold start khác nhau.

## 9. Đo với Redis và Spring Cache

### 9.1. Redis L2: làm nóng thành công không đồng nghĩa đã có user hit

Một worker nạp trước có thể ghi:

```redis
SET catalog:product:P42 "{\"version\":8,\"loadedBy\":\"WARMUP\",\"runId\":\"run-01\",\"data\":{...}}" EX 300
TTL catalog:product:P42
```

Lệnh `SET` với TTL chỉ chứng minh Redis đã nhận thao tác ghi nếu nhận ACK hợp lệ. Sau đó entry có thể bị xóa, thay thế, hết hạn hoặc eviction. `TTL` xác nhận thời hạn còn lại ở thời điểm kiểm tra, **không chứng minh người dùng đã sử dụng entry**.

Đường đọc phải giải mã value và phát metric khi **trả kết quả từ entry WARMUP hợp lệ**. Nếu ứng dụng dùng serialization khác hoặc chuyển sang Redis Hash, chiến lược metadata cũng phải tương thích. Không ghi payload nhạy cảm vào log chỉ để đánh giá utilization.

### 9.2. Đếm distinct key đã được dùng bằng Redis HyperLogLog

Giả mã metric (chỉ chạy sau khi biết một user request hit entry preload hợp lệ):

```redis
PFADD metrics:warm:run-01:redis:used-keys "catalog:product:P42"
PFCOUNT metrics:warm:run-01:redis:used-keys
```

`PFCOUNT` là **ước lượng** số phần tử khác nhau, không phải count tuyệt đối. Tập khóa phải có namespace và thời gian giữ phù hợp; key metric **không** nên chứa raw user identifiers nhạy cảm. Với nhiều campaign, group/tier, phải phân biệt `runId` để không đếm trùng giữa các đợt.

Một request hit đã được instrument có thể gửi metric bất đồng bộ hoặc batch để giảm overhead; nhưng metric có thể mất khi pipeline lỗi. Báo cáo cần ghi nhận mức độ tin cậy/sampling và không coi công cụ đo là miễn phí. Đặc biệt, thêm một round trip Redis `PFADD` vào **mọi cache hit** có thể phá mục tiêu latency; cân nhắc sampling/buffering hoặc cách đo phù hợp năng lực vận hành.

### 9.3. Spring Cache là abstraction, không tự báo warm-up utilization

`@Cacheable` giúp thực thi method khi miss theo CacheManager. Nó **không mặc định gắn warmRunId** và cũng không định nghĩa “warm hit”.

```java
@Cacheable(cacheNames = "catalogProducts", key = "#productId")
public ProductView getProduct(String productId) {
    return repository.loadView(productId);
}
```

Để đo:

1. Xác định `CacheManager` thực: Caffeine, Redis hay nhiều tầng tự triển khai.
2. Gắn cohort metadata hoặc instrument một cache wrapper/adaptor phân biệt `WARMUP` và `DEMAND`.
3. Ghi nhận ở **hit path thực** thay vì chỉ đếm method call bị cache miss.
4. Kiểm tra thứ tự interceptor/proxy, self-invocation và cách serialization khi chuyển provider.

Trong chế độ proxy thông thường, self-invocation từ cùng bean có thể bỏ qua `@Cacheable`, khiến kết quả instrumentation sai. Không đặt riêng một `@Cacheable` để “đếm warm hits” nếu nó chỉ chạy khi miss.

## 10. Nhiều tầng L1 Caffeine và L2 Redis: mẫu số nào?

Giả sử 4 JVM mỗi JVM có Caffeine L1, tất cả cùng dùng Redis L2:

```text
Client → Caffeine L1 (mỗi JVM) → Redis L2 → Database
```

Có ít nhất ba bài toán:

1. **Warm Redis L2:** nạp một bản Redis dùng chung. Lần đầu client miss L1 nhưng hit L2 và phục vụ từ entry Redis preload, có thể tính là **Redis warm hit**.
2. **Warm Caffeine L1:** phải nạp vào từng JVM; số entry preload và RAM nhân theo instance. Nếu chỉ nạp JVM A, request đến B vẫn có thể cold miss.
3. **Warm cả L1 và L2:** một request hit L1 thì không đi L2; không được đếm cùng request là một hit Redis. Có thể L1 chứa bản preload từ Redis theo chính sách lineage riêng, nhưng phải nói rõ **đang đo cấp tầng nào**.

### 10.1. Ví dụ denominator hai tầng

Nếu 1.000 request:

```text
L1 hit 70% tổng request          → 700 L1 hits
L1 miss                           → 300 request đi L2
L2 hit 80% trong số L1 miss       → 240 L2 hits
Nguồn nhận                        → 60 request (6%)
```

**80% L2 hit rate** có mẫu số 300 lượt vào L2, không phải 1.000 request đầu cuối. Vì vậy khi báo cáo warm-hit contribution của Redis L2, phải chọn liệu mẫu số là **request đi đến L2** hay **request đầu cuối** và ghi rõ.

Nếu một chiến dịch Redis warm-up có U_key cao nhưng một JVM mở rộng mới có tỷ lệ L1 miss lớn, thành công có thể đến từ traffic của JVM mới; điều này không bảo đảm chiến dịch warm L1 trên các JVM còn lại được sử dụng.

### 10.2. Không cộng unique key giữa JVM một cách ngây thơ

Nếu cùng `P42` được preload vào 4 cache Caffeine và được đọc ở cả 4 instance:

- Theo **entry instance**: có 4 bản preload, 4 bản có thể đã được dùng.
- Theo **unique business key toàn cụm**: chỉ có 1 ID `P42`.

Hai cách đếm đều có thể hữu ích nhưng có **mẫu số khác nhau**. Không cộng 4 bộ đếm unique local rồi tuyên bố số unique business keys của toàn hệ thống. Nếu muốn ước lượng unique toàn cụm, cần gộp theo identifier + run hợp lệ, với công cụ cardinality/merge thích hợp.

## 11. Chọn tập preload để tăng hiệu quả

Tập preload nên phản ánh **xác suất được đọc trong cửa sổ hữu ích, chi phí miss và ngân sách bộ nhớ**, chứ không đơn thuần là “mọi bản ghi”.

### 11.1. Những tín hiệu ưu tiên

| Tín hiệu | Vì sao hữu ích | Cạm bẫy |
| --- | --- | --- |
| Key được đọc nhiều gần đây | Hot key thường có cơ hội dùng lại | Flash sale cũ có thể không còn hot |
| Dự báo traffic theo giờ/sự kiện | Preload trước đỉnh tải đúng thời điểm | Forecast sai hoặc độ trễ job khiến preload quá sớm |
| Chi phí miss và p99 nguồn | Một cold miss đắt đáng được ưu tiên | Dữ liệu thay đổi nhanh sẽ mất freshness |
| Kích thước resident mỗi entry | Chọn được nhiều key hữu ích trong memory budget | Ước lượng byte sai; object lớn bất thường |
| TTL và thời gian sử dụng dự kiến | Preload chỉ có ích nếu request đến trước expiry | TTL quá ngắn so với thời gian chờ traffic |
| Tần suất cập nhật/invalidation | Nhóm ít biến động dễ giữ bản preload hữu ích | Giá/quyền/tồn kho cần bảo đảm nguồn đáng tin |
| Key hot theo tenant/region | Giảm cold miss đúng phân vùng cần phục vụ | Key thiếu tenant có thể gây lẫn dữ liệu |

Một chiến lược hợp lý là **xếp hạng theo lợi ích ước tính trên chi phí** trong một cửa sổ:

```text
Estimated warm benefit per key ≈
    P(first request before expiry) × cold-miss penalty avoided
    − cost of preload, memory, invalidation and extra load
```

Đây là mô hình định hướng, không phải công thức chính xác cho mọi cache. `P(first request before expiry)` phải được ước tính từ access logs/sample và phân bố thời gian; cold-miss penalty khác nhau giữa DB, network và request timeout.

### 11.2. Chọn top-N hoặc giới hạn theo byte

Nếu `catalog` có entry 2 KiB còn `recommendation` có entry 40 KiB, preload top 10.000 key của mỗi nhóm sẽ tiêu thụ ngân sách rất khác nhau. Hãy chọn theo **tổng resident weight** và mức ưu tiên, không chỉ số key.

Một thiết kế:

```text
1. Dành headroom cho cache hoạt động bình thường.
2. Chọn hot keys dự báo cao, đủ freshness và thuộc tenant hợp lệ.
3. Loại kết quả quá lớn/one-hit hoặc nhóm đổi liên tục.
4. Xếp hạng theo lợi ích kỳ vọng / byte hoặc / chi phí preload.
5. Dừng khi đạt budget key/byte/time/QPS.
6. Đo key utilization và warm-hit contribution thực tế.
7. Điều chỉnh danh sách cho lần warm-up sau.
```

Không cho một nhóm recommendation ít tái sử dụng **đuổi** các key danh mục có tần suất đọc cao ra khỏi Redis; nếu cần bảo vệ nhóm ưu tiên, dùng budget/admission hoặc tách cache phù hợp. Redis prefix khác nhau **không tự cấp quota bộ nhớ riêng** cho từng nhóm trong một instance.

## 12. Khi nào warm-up nên dừng?

Warm-up có thể làm giảm latency ở request đầu nhưng cũng gây tải nguồn, network và cache eviction. Cần có **điều kiện dừng**:

- Đã đạt số key hoặc byte budget.
- Hết thời gian còn lại trước traffic peak.
- Database/Redis CPU, connection pool hoặc query latency vượt ngưỡng.
- Tỷ lệ preload lỗi/timeout vượt ngưỡng.
- Key đã nạp bị invalidation/eviction liên tục khiến giá trị warm nhanh chóng mất đi.
- Lợi ích biên của nhóm key tiếp theo thấp hơn chi phí nạp.

### 12.1. Giới hạn tốc độ warm-up

```text
Warm-up plan → rate limiter / batcher → source → cache
                      │
                      ├─ giới hạn QPS
                      ├─ giới hạn concurrent loaders
                      ├─ timeout/deadline
                      └─ dừng khi nguồn tăng tải
```

Ví dụ chỉ cho worker tiêu thụ tối đa **50 QPS từ nguồn** trong giờ cao điểm, tăng dần khi nguồn có headroom. Con số này là minh họa, phải được đo trên hạ tầng thực. Nếu preload một triệu key bằng request riêng lẻ, cần tính thời gian chạy, fan-out và chi phí I/O; batch/snapshot có thể phù hợp hơn nếu dữ liệu và consistency cho phép.

### 12.2. Single-flight khi warm-up va chạm request thật

Trong lúc worker preload `P42`, một request thật có thể miss chính key này và tự load lại. Cần cân nhắc phối hợp warm-up và demand load:

- Dùng loader coalescing trong phạm vi instance nếu phù hợp.
- Thử cache hit lại sau khi giành quyền load ở mô hình phân tán.
- Đặt deadline; không bắt request chờ warm-up quá lâu chỉ để giữ completion rate đẹp.
- Mọi publish phải xét version/invalidation để worker preload **không ghi đè bản mới**.

**Warm-up không được có quyền ưu tiên cao hơn truy vấn người dùng** khi cùng cạnh tranh DB connections hoặc cache memory; trừ khi có hợp đồng khác được phê duyệt.

## 13. Đúng đắn dữ liệu: preload một bản cũ có thể tệ hơn cache lạnh

Một bản preload có thể cũ ngay khi worker vừa ghi:

```text
T1  Warm worker đọc price P42 v7 từ replica
T2  Writer commit price P42 v8 ở primary
T3  API invalidation P42 trên cache
T4  Warm worker hoàn tất muộn, SET P42 v7
T5  Người dùng hit v7 từ bản preload
```

Trong ví dụ, key utilization tăng vì người dùng có hit, nhưng **là hit sai phiên bản**. Vì vậy việc đánh giá warm-up phải kiểm tra freshness/consistency, không thưởng cho việc phục vụ stale.

Các biện pháp:

1. Nạp từ nguồn có thẩm quyền hoặc read replica đáp ứng phiên bản tối thiểu cần thiết.
2. Gắn `sourceVersion` vào envelope; tránh publish snapshot cũ bằng conditional update hoặc generation/fencing phù hợp.
3. Khi có invalidation trong lúc preload, loại công việc cũ hoặc kiểm tra lại trước khi công bố.
4. Chỉ đánh dấu **used valid** nếu entry đáp ứng contract; không cộng phản hồi sai vào lợi ích.
5. Với tác vụ đặt hàng, quyền hoặc chuyển tiền, kiểm tra nguồn có thẩm quyền tại **điểm quyết định**, không coi warm-up là bảo đảm strong consistency.

### 13.1. TTL, stale-while-revalidate và nguồn đọc trễ

TTL hữu hạn giúp giới hạn tuổi entry theo policy, nhưng **không tự bảo đảm bản preload đang là bản mới nhất**. TTL 60 giây không có nghĩa mọi thay đổi được nhìn thấy trong 60 giây nếu loader liên tục lấy dữ liệu từ replica trễ hoặc một tầng cache khác giữ bản cũ.

Nếu dùng stale-while-revalidate hoặc refresh-ahead, phải phân biệt:

- Entry nạp lần đầu từ warm-up.
- Entry được refresh từ nguồn sau đó.
- Request phục vụ bản cũ theo hợp đồng stale.

Không giữ `warmRunId` cũ cho giá trị đã refresh rồi đếm hit tiếp theo như thể warm-up ban đầu vẫn đang phục vụ. Nếu muốn ghi nhận đóng góp của **chiến lược refresh**, hãy tạo cohort/metric riêng.

## 14. Đánh giá bằng thử nghiệm A/B hoặc canary

Một dashboard trước–sau dễ bị nhiễu bởi giờ cao điểm, thay đổi traffic, deployment, hot key mới, TTL và số instance. Cách chắc chắn hơn là so sánh **có/không warm-up trong điều kiện tương đương**.

### 14.1. Thiết kế thử nghiệm

- **Nhóm thử:** được prewarm một tập key theo policy đang đánh giá.
- **Nhóm đối chứng:** không prewarm, nhưng cùng cấu hình cache, code, capacity/TTL và cách tính metric.
- Nếu chia theo **instance**, phải tránh một Redis L2 chung được nhóm thử warm rồi vô tình phục vụ luôn nhóm đối chứng.
- Nếu chia theo **key/tenant**, phải giữ phân vùng key, quyền truy cập và lưu lượng tương đương; không tách tenant bằng cách xóa thành phần tenant khỏi cache key.
- So sánh **cùng loại request và thời gian tương ứng** trong ít nhất các pha cold start, warm steady state và peak.
- Không cho người dùng thật chịu rủi ro freshness/correctness chỉ để đo. Thử nghiệm nên bắt đầu ở môi trường test/canary đủ an toàn.

```mermaid
flowchart TD
    A[Traffic tương đương, cache bắt đầu lạnh] --> B[Nhóm thử: prewarm theo policy]
    A --> C[Nhóm đối chứng: không prewarm]
    B --> D[Đo first-hit, p95/p99, warm utilization]
    C --> E[Đo cold miss, p95/p99, origin calls]
    D --> F[So sánh với ngân sách nguồn và bộ nhớ]
    E --> F
    F --> G{Độ mới, latency và cost cùng đạt?}
    G -- Có --> H[Mở rộng dần warm-up]
    G -- Không --> I[Giảm tập preload / đổi thời điểm / rollback]
```

### 14.2. Những chỉ số phải so

| Nhóm | Nhóm thử prewarm | Nhóm đối chứng | Ý nghĩa |
| --- | --- | --- | --- |
| Cold request latency p95/p99 | Đo ở giai đoạn cache lạnh | Đo cùng giai đoạn | Warm-up có làm giảm tail latency ban đầu không? |
| Demand origin QPS | Số nguồn load do traffic thật | Số nguồn load do traffic thật | Có giảm burst/cold misses không? |
| **Total** origin QPS/calls | Demand + preload + refresh | Demand + refresh | Có làm nguồn tốn tổng tài nguyên hơn không? |
| Redis/Caffeine memory | Theo tầng/instance | Theo tầng/instance | Dữ liệu không dùng có gây áp lực memory không? |
| Eviction & hit rate theo nhóm | Chú ý nhóm bị ô nhiễm cache | So với đối chứng | Nhóm nào hưởng lợi, nhóm nào bị ảnh hưởng? |
| Freshness/stale | `servedVersion` vs `sourceVersion` | Tương tự | Không cải thiện latency bằng cách trả sai |
| Error/timeout | Trong peak và load test | Tương tự | Warm-up có làm nguồn quá tải không? |

Nếu không thể chạy A/B thật, có thể dùng trace replay hoặc load test với traffic đã ẩn dữ liệu nhạy cảm, ghi rõ các giả định. Không coi replay với cache ấm sẵn và độ trễ nguồn giả lập là bằng chứng đầy đủ cho môi trường production.

## 15. Phân tích các kết quả trái trực giác

### 15.1. U_key thấp nhưng p99 tốt hơn đáng kể

Chỉ 10% key preload được dùng, nhưng chúng là 10% **hot keys** chiếm phần lớn traffic trong giờ peak. Warm-up có thể vẫn đem lại lợi ích, nhất là khi một cold miss vào hot key gây stampede. Hãy xem **warm-hit contribution, origin QPS tại peak và p99**, không chỉ số key.

### 15.2. U_key cao nhưng chi phí preload quá lớn

90% key preload được đọc một lần trong cả giờ, nhưng worker nạp qua nhiều truy vấn đắt, còn request đầu tiên nếu không preload vẫn có thể nhanh và không gây tải cao. Completion/key utilization cao chưa chứng minh có ROI. So **tổng chi phí nguồn, memory và độ trễ** với đối chứng.

### 15.3. U_key cao do kiểm thử nội bộ tự tạo traffic

Worker ghi rồi đọc lại tất cả key để xác minh → dashboard báo “100% used”. Nhưng không có người dùng nào dùng. Phải lọc hoạt động internal và đo đúng request production/traffic có mục đích.

### 15.4. U_key thấp vì nạp quá sớm

Preload hoàn thành lúc 8:00, dữ liệu TTL 15 phút, khách bắt đầu đến lúc 9:00. Nhiều entry hết hạn trước khi được đọc; thay đổi thời điểm warm-up có thể hữu ích hơn thay thuật toán chọn key. Không tăng TTL vô hạn nếu dữ liệu có giới hạn freshness.

### 15.5. U_key thấp do eviction, không phải nhu cầu thấp

Worker nạp một triệu key vào Redis `maxmemory` gần đầy. Entry nóng nạp trước bị eviction khi các entry nạp cuối liên tục vào cache; đến lúc người dùng đọc thì key nóng đã biến mất. Báo cáo “không used” nhưng lỗi chính là **capacity/admission/order**, không phải hot-key forecast.

### 15.6. U_key cao nhưng stale rate tăng

Warm-up nạp dữ liệu từ replica chậm, một số cache hit không đạt version cần thiết. Tỷ lệ hit cao và U_key cao không thể biện hộ cho tính đúng đắn bị vi phạm. Phải ưu tiên **valid warm utilization**.

## 16. Dashboard và alert nên xây dựng

| Metric | Kiểu/nhóm tag gợi ý | Mục đích |
| --- | --- | --- |
| `cache_warm_candidates_total` | run, cache, group | Quy mô kế hoạch |
| `cache_warm_loaded_unique` | run, cache, group | Số key preload thực sự thành công |
| `cache_warm_failed_total` | run, outcome | Lỗi nạp, không trộn vào utilization |
| `cache_warm_used_unique` | run, tier, group | Key/entry preload có request hit ≥1 lần |
| `cache_warm_loaded_weight` | run, tier, group | Tổng trọng số entry preload |
| `cache_warm_used_weight` | run, tier, group | Tổng trọng số entry preload đã được dùng |
| `cache_warm_served_hits_total` | run, tier, group | Số lượt hit hợp lệ từ preload |
| `cache_warm_invalidated_before_use_total` | run, reason | Biết vì sao chưa dùng |
| `cache_warm_duration_seconds` | run/group | Job có kịp trước peak không |
| `cache_warm_origin_calls_total` | run, source | Chi phí tải trước |
| `origin_requests_total` và `source_latency` | endpoint/source | Xác minh tải nguồn thực |
| `cache_hit/miss`, `evictions` | tier/cache/group | Tác động ngoài cohort |
| `api_latency_p95/p99` và `stale_response_rate` | endpoint/group | Giá trị cuối cùng và đúng đắn |

Trong ví dụ, `run` là campaign ID có số lượng được quản lý, **không phải ID tùy ý cho mọi request**. Không đưa raw cache key/user ID hoặc tenant vô hạn vào Prometheus labels. Nếu metric unique dùng HLL/sampling, đặt tên/ghi chú cho thấy đây là **estimate** chứ không phải count tuyệt đối.

### 16.1. Khi nào nên cảnh báo?

Các ngưỡng cần học từ baseline, không có một chuẩn đúng cho mọi hệ thống:

- Completion thấp bất thường trước thời gian triển khai.
- Key utilization giảm mạnh sau khi thay chính sách chọn key.
- `ExpiredBeforeUse` hoặc `EvictedBeforeUse` tăng, đặc biệt ở nhóm quan trọng.
- Origin QPS và p99 tăng trong lúc warm-up chạy.
- Memory/GC hoặc Redis eviction tăng làm các request khác chậm hơn.
- Stale rate hoặc version regression tăng dù warm hit cao.

Một dashboard nên vẽ **utilization theo thời gian kể từ preload** cạnh **hit/miss, tải nguồn, bộ nhớ và độ mới**. Một số đo rời rạc khó giải thích nguyên nhân.

## 17. Bài thực hành: đánh giá warm-up cho ba chiến lược

### 17.1. Bối cảnh

API danh mục có tập 200.000 sản phẩm và nhận traffic có phân bố lệch: một số key nóng, rất nhiều key hiếm đọc. Redis có một ngân sách cho danh mục; nếu dùng Caffeine L1, có ít nhất hai instance để kiểm tra per-JVM. Chạy ba chiến lược trên môi trường test có cùng dữ liệu/traffic:

1. **Full warm-up:** thử preload toàn bộ 200.000 key.
2. **Top-N warm-up:** preload 20.000 key được dự báo nóng nhất.
3. **Adaptive warm-up:** preload theo ước lượng lợi ích trên byte, có stop condition khi memory/DB latency vượt ngân sách.

Đặt TTL, cache key, version guard và khoảng đánh giá nhất quán. Không dùng giá trị mặc định chưa được đo để tuyên bố một chiến lược tốt hơn.

### 17.2. Các bước

1. Xác định `runId`, tập candidate, số key unique, kích thước ước tính và cửa sổ `W = 30 phút` sau khi preload kết thúc.
2. Reset đúng **namespace test**, không flush cache production. Dùng cùng một workload replay có cả cold/warm/peak.
3. Chạy warm-up với giới hạn QPS/concurrency và ghi `loadedUnique`, `loadedWeight`, `originCalls`, `duration`, `loadFailures`.
4. Trong lúc phục vụ request, ghi `warmServedHits` và unique entry đã sử dụng. **Không** tính validation GET/health-check.
5. Chạy đối chứng **không preload** với cache cùng cấu hình, đo first request latency và origin calls.
6. Đếm entry expired/evicted/invalidated trước lượt sử dụng đầu tiên.
7. So U_key, U_byte, warm-hit contribution, total origin calls, p95/p99 và stale rate.
8. Tạo burst đồng thời vào hot key ngay sau khi hết TTL; xác nhận single-flight/bulkhead hoạt động độc lập với chiến lược warm-up.
9. Scale thêm JVM hoặc làm lạnh L1; so bộ đếm theo instance và Redis L2, tránh cộng trùng unique keys.
10. Đổi một version trong DB khi preload đang chạy; xác nhận worker không ghi lùi và request không trả dữ liệu sai.

### 17.3. Mẫu bảng kết quả

| Chiến lược | Key loaded | Key used (30 phút) | U_key | Tổng origin calls | p99 cold phase | Độ mới đạt? |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Full warm-up | 200.000 | 25.000 | 12,5% | Đo thực | Đo thực | Kiểm thử |
| Top-N | 20.000 | 15.000 | 75% | Đo thực | Đo thực | Kiểm thử |
| Adaptive | 30.000 | 19.500 | 65% | Đo thực | Đo thực | Kiểm thử |

Các con số key là **giả định minh họa** và chưa bao gồm byte utilization, nên chưa xác định chiến lược nào tối ưu. Top-N có U_key cao nhưng có thể bỏ lỡ một số key miss rất đắt; adaptive có thể dùng nhiều RAM hơn nhưng giảm p99 tốt hơn. Phải chọn dựa trên **toàn bộ tiêu chí nghiệm thu**.

### 17.4. Tiêu chí nghiệm thu đề xuất

- Completion đạt mục tiêu trước khi traffic quan trọng bắt đầu.
- Key và byte utilization được đo theo đúng cohort/tầng/cửa sổ, không nhầm với hit rate.
- Có cải thiện đo được về cold-phase p95/p99 hoặc giảm origin burst so với đối chứng.
- Tổng tải nguồn và memory/eviction nằm trong ngân sách được duyệt.
- Không có phản hồi sai phiên bản, sai tenant hoặc vượt ngân sách freshness.
- Không gây stampede/connection pool exhaustion khi warm-up đồng thời với người dùng thật.
- Có giới hạn thời gian chạy, rate limit, điều kiện dừng và rollback.

## 18. Những sai lầm thường gặp

**Sai lầm 1: “Đã nạp 100.000 key nghĩa là 100.000 key có ích.”** Cần đếm số key thực sự được request dùng trong cửa sổ, không chỉ completion.

**Sai lầm 2: “Warm-up utilization chính là cache hit rate.”** U_key có mẫu số là **key preload thành công**; hit rate có mẫu số là số lượt lookup. Hai chỉ số không thể dùng thay nhau.

**Sai lầm 3: “320.000 warm hits nghĩa là đã tránh 320.000 DB queries.”** Nếu không preload, các request sau lần miss đầu vẫn có thể hit do cache tự làm đầy. Cần nhóm đối chứng và tính cả chi phí warm load.

**Sai lầm 4: “Mọi hit sau chiến dịch đều do preload.”** Một entry có thể đã bị invalidation hoặc được demand loader thay bằng bản khác. Phải theo entry lineage/epoch, không chỉ key name.

**Sai lầm 5: “Đọc key để xác minh preload cũng tính là used.”** Probe nội bộ không phải nhu cầu request người dùng; phải tách traffic type.

**Sai lầm 6: “U_key cao nghĩa là sử dụng RAM hiệu quả.”** Entry có kích thước khác nhau; cần byte-weighted utilization và đo provider memory.

**Sai lầm 7: “U_key thấp chắc chắn do chọn key sai.”** TTL hết trước traffic, eviction hoặc invalidation sớm cũng khiến preload không được dùng.

**Sai lầm 8: “Chỉ cần warm Redis thì mọi Caffeine L1 cũng ấm.”** Các JVM có local cache riêng và miss/hit riêng; một user hit L1 không phải một Redis hit.

**Sai lầm 9: “Warm-up càng nhanh càng tốt.”** Nạp quá nhanh có thể làm nguồn quá tải, cache eviction và tail latency tăng; cần rate limit, headroom, stop conditions.

**Sai lầm 10: “Nạp từ replica chậm vẫn là thành công.”** Version cũ có thể được preload sau invalidation và trả sai; phải đo valid utilization và có version guard.

**Sai lầm 11: “Cộng unique keys từ bốn JVM cho ra unique toàn cụm.”** Một business key có thể tồn tại trên nhiều instance; định nghĩa scope rồi mới tổng hợp.

**Sai lầm 12: “Chỉ cần gắn từng key vào metric label để đếm distinct.”** Cardinality lớn làm hệ thống monitoring quá tải; dùng aggregation, HLL, bitmap hoặc sampling phù hợp.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Một chiến dịch dự kiến nạp 100.000 key, nạp thành công 80.000 key và 20.000 key trong số đó được request thật dùng. Completion và key utilization bằng bao nhiêu?

*Gợi ý:* Completion = 80.000/100.000 = 80%; U_key = 20.000/80.000 = 25%.

**Câu 2.** Tại sao key utilization 28,75% có thể đi cùng warm-hit contribution 26,67% và tỷ lệ sử dụng dung lượng 18,82%?

*Gợi ý:* Ba mẫu số và đơn vị khác nhau: unique keys, requests và trọng số byte. Entry lớn có thể ít được dùng, còn hot key nhỏ có nhiều hit.

**Câu 3.** Một key đã được preload v7 nhưng request sau đó hit v8 do demand load thay thế. Có nên cộng request này vào `warmServedHits` của chiến dịch v7?

*Gợi ý:* Không; cần phân biệt entry lineage/generation.

**Câu 4.** Vì sao không thể coi số warm hits là số DB queries tránh được?

*Gợi ý:* Khi không prewarm, sau lần miss đầu, cache có thể tự điền và các request sau vẫn hit; cần đối chứng/counterfactual.

**Câu 5.** Cache warm-up hoàn thành trước một giờ, nhưng TTL chỉ 10 phút và khách chưa đến. U_key thấp có nói gì về thời điểm nạp?

*Gợi ý:* Nạp quá sớm; entry hết hạn trước khi được dùng. Cân nhắc đổi lịch thay vì chỉ tăng TTL.

**Câu 6.** Redis L2 đã preload nhưng Caffeine L1 trên 4 JVM vẫn lạnh. Một user hit L1 ở JVM A có được đếm là Redis warm hit không?

*Gợi ý:* Không; request hit L1 không đi Redis. Mọi metric cần scope theo tầng.

**Câu 7.** Một warm-up run nạp nhiều key recommendation rất lớn, U_key 50% nhưng U_byte chỉ 10%. Có thể suy ra điều gì?

*Gợi ý:* Nhiều byte thuộc những entry chưa được dùng; cần xem phân bố kích thước và chọn key theo byte/chi phí, không chỉ số lượng.

**Câu 8.** Vì sao nên đo `expired/evicted before use` riêng thay vì chỉ nhìn U_key thấp?

*Gợi ý:* Để phân biệt key không có nhu cầu thật với key có nhu cầu nhưng bị TTL/capacity loại trước khi traffic tới.

**Câu 9.** Worker preload chạy 500 QPS vào DB trong khi nguồn gần ngưỡng tải. Hệ thống nên ưu tiên metric và kiểm soát nào?

*Gợi ý:* Giới hạn rate/concurrency, quan sát DB latency/connection pool và API p99, có stop condition; không tối đa hóa số entry nạp bằng mọi giá.

**Câu 10.** Cách nào đo số **key duy nhất đã sử dụng** mà không tạo một label Prometheus cho mỗi key?

*Gợi ý:* Dùng một tập distinct có giới hạn, bitmap ánh xạ hoặc HyperLogLog theo run/tier; công bố sai số/overhead.

**Câu 11.** Sau khi warm-up, p99 giảm nhưng tổng origin calls tăng. Đây có nhất thiết là thất bại không?

*Gợi ý:* Không nhất thiết. Nếu mục tiêu là giảm cold-start latency và nguồn có headroom, đây có thể là trade-off được chấp nhận; phải so với SLO và chi phí đã định.

**Câu 12.** Một entry preload được người dùng hit nhưng sourceVersion đã cũ và không đáp ứng hợp đồng. Có nên tính vào tỷ lệ sử dụng hợp lệ?

*Gợi ý:* Không. Chỉ hit đáp ứng freshness, tenant và correctness mới là lợi ích đúng nghĩa.

## Ghi nhớ

**Tỷ lệ sử dụng dữ liệu đã nạp** cho biết phần nào của cache warm-up thật sự được khai thác. Hãy đo ít nhất **key utilization** (unique entry preload được dùng / entry preload thành công), **byte-weighted utilization** (trọng số entry được dùng / trọng số đã preload) và **warm-hit contribution** (lượt request được phục vụ từ entry preload / tổng request phù hợp), với **cohort, tầng cache, cửa sổ và quy tắc attribution rõ ràng**.

Trong **DATA_CACHING**, warm-up chỉ có ích khi **độ trễ đầu cuối, origin QPS, p95/p99, độ mới, tính đúng đắn và dung lượng** cùng đạt ngân sách. Đừng nhầm lượt hit với số truy vấn nguồn tránh được; tính cả chi phí preload, so với nhóm đối chứng, tránh đếm probe nội bộ và nhận công lao của entry đã bị ghi đè. Với Caffeine, Redis và Spring Cache, cần instrument đúng read path và phạm vi từng instance/tầng; chọn tập preload theo nhu cầu thực, kích thước, TTL và chi phí miss, rồi điều chỉnh bằng phép đo thay vì chạy warm-up càng nhiều càng tốt.
