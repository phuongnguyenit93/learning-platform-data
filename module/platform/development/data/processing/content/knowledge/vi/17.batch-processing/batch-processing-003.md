# Chia công việc thành bước và nhóm bản ghi

Trong một hệ thống **DATA_PROCESSING**, xử lý theo lô (*batch processing*) thường phải đọc một tập dữ liệu hữu hạn, chuẩn hóa, lọc, biến đổi, khử trùng lặp, join với dữ liệu tham chiếu, gom nhóm và tổng hợp trước khi công bố kết quả. Nếu viết tất cả trong một vòng lặp lớn, hệ thống có thể hoạt động với 100 bản ghi nhưng trở nên khó kiểm soát khi phải xử lý 100 triệu bản ghi, phục hồi sau lỗi hoặc phân phối công việc cho nhiều worker.

Hai kỹ thuật nền tảng là **chia công việc thành các bước có hợp đồng riêng** (*stages*) và **chia tập dữ liệu thành các nhóm bản ghi để xử lý theo phần** (*chunks*, *batches*, *partitions*). Chúng giải quyết hai câu hỏi khác nhau:

- **Chia thành bước:** Mỗi giai đoạn nhận gì, thực hiện phép xử lý nào, tạo đầu ra gì và khi nào được coi là hoàn tất?
- **Chia thành nhóm bản ghi:** Một đơn vị thực thi xử lý bao nhiêu bản ghi, nhóm theo tiêu chí nào, chia tải ra sao và phục hồi phần bị lỗi thế nào?

Bài thuộc chương **Xử lý theo lô** này thiết kế một batch pipeline có thể kiểm toán, minh họa bằng **Java Collections và Stream API**, rồi mở rộng sang lưu trữ trạng thái, cửa sổ thời gian, backpressure, retry, xử lý phân tán và kiểm chứng kết quả. Mục tiêu không chỉ tăng tốc độ mà còn giữ **đúng dữ liệu, đúng ngữ nghĩa, đúng phạm vi và đúng trạng thái commit**.

## 1. Phân biệt stage, task, chunk, partition và một lần chạy

Những thuật ngữ này thường được dùng lẫn nhau nhưng có ý nghĩa kỹ thuật khác nhau.

| Khái niệm | Đơn vị được chia | Ví dụ | Điều không nên suy ra |
|---|---|---|---|
| **Stage/bước** | Một chức năng hoặc ranh giới phụ thuộc dữ liệu | Validate, transform, join, aggregate | Một stage không nhất thiết chỉ có một worker |
| **Task/công việc thực thi** | Một đơn vị được scheduler giao cho worker | Xử lý chunk 07 ở stage validate | Một task không nhất thiết là một stage mới |
| **Chunk/nhóm bản ghi** | Một phần hữu hạn của tập dữ liệu | 10.000 dòng của file đầu vào | Một chunk không nhất thiết là nhóm nghiệp vụ theo khóa |
| **Partition/phân vùng** | Một phạm vi dữ liệu được phân theo quy tắc | `region=VN`, range ID, hash key | Một partition có thể chứa nhiều chunk |
| **Batch run/lần chạy** | Toàn bộ một lần xử lý với snapshot và cấu hình cụ thể | Run `daily-2026-11-29-v1` | Một run có thể gồm nhiều stage, task và chunk |
| **Micro-batch** | Đợt hữu hạn nhỏ được hình thành từ nguồn liên tục | Xử lý phần event nhận được trong 30 giây | Không tự đồng nghĩa event-time window |

Ví dụ một lần chạy có ba stage `VALIDATE → ENRICH → AGGREGATE`. Stage VALIDATE có thể phân chia thành 20 task, mỗi task đọc một chunk 50.000 dòng. Stage AGGREGATE có thể chạy 8 task theo key region. Như vậy một run gồm **nhiều bước**, và mỗi bước có thể gồm **nhiều đơn vị công việc**.

### Đầu vào hữu hạn không có nghĩa dữ liệu nguồn luôn bất biến

Batch chỉ có ý nghĩa rõ khi phạm vi đầu vào được xác định: một file đã chốt, một snapshot DB, một dải offset của broker hoặc một khoảng thời gian kèm cutoff. Nếu nguồn vẫn cập nhật trong lúc chia chunk, hai task có thể nhìn thấy hai phiên bản khác nhau của cùng dữ liệu. **Bước xác định snapshot là điều kiện nền tảng trước khi lập kế hoạch chia tải**.

## 2. Tại sao nên tách pipeline thành các bước?

Một pipeline nghiệp vụ minh họa xử lý các dòng giao dịch:

~~~mermaid
flowchart TD
    A[Chốt phạm vi snapshot và manifest] --> B[Đọc và parse nguồn]
    B --> C[Kiểm tra schema, định danh và thời gian]
    C -->|Bản ghi lỗi| Q[Quarantine và reason code]
    C --> D[Chuẩn hóa và lọc theo hợp đồng]
    D --> E[Khử trùng lặp theo event ID]
    E --> F[Join và làm giàu dữ liệu tham chiếu]
    F --> G[Nhóm theo region và cộng doanh thu]
    G --> H[Kiểm chứng count, checksum, chất lượng]
    H --> I[Commit kết quả và checkpoint]
    Q --> J[Commit nhánh lỗi]
    J --> H
~~~

Sơ đồ thể hiện **thứ tự logic**. Không nên hiểu rằng mỗi mũi tên đương nhiên tạo một file trung gian hoặc một lần đọc nguồn mới. Một số stage có thể được gộp thành một luồng xử lý liên tục; stage khác cần ranh giới vật lý vì shuffle, sort, lưu trung gian hoặc commit.

Việc chia stage có những lợi ích:

1. **Tách trách nhiệm:** validation không bị trộn với luật tính tiền; join không tự ý quyết định lỗi parse.
2. **Kiểm tra cục bộ:** mỗi stage có hợp đồng input/output, metric và bất biến riêng.
3. **Retry có giới hạn:** khi join lỗi do bảng tham chiếu, có thể không cần parse toàn bộ dữ liệu lại nếu đã có đầu ra chuẩn hóa bền vững.
4. **Phân bổ tài nguyên:** parse có thể thiên CPU, join thiên I/O hoặc RAM, aggregate thiên state và shuffle.
5. **Quan sát rõ ràng:** biết bản ghi bị loại ở bước nào thay vì chỉ thấy tổng đầu ra nhỏ hơn kỳ vọng.
6. **Thay đổi có kiểm soát:** schema và policy version của một stage được quản lý độc lập, nhưng vẫn phải kiểm tra tương thích toàn pipeline.

**Tách càng nhiều bước càng tốt** là một hiểu lầm. Mỗi ranh giới vật lý có thể phát sinh ghi/đọc file, serialization, network và chi phí điều phối. Chỉ tạo stage độc lập khi ranh giới đó giúp ích cho đúng đắn, song song hóa, lưu trạng thái, phục hồi hoặc khả năng vận hành.

## 3. Xác định hợp đồng cho từng bước

Một stage nên được mô tả như một phép biến đổi có **đầu vào, đầu ra, tiền điều kiện, hậu điều kiện và chính sách lỗi**.

| Stage | Đầu vào | Đầu ra | Bất biến/cần kiểm tra |
|---|---|---|---|
| `READ` | Snapshot có manifest | Record thô + source position | Đọc đúng phạm vi, không nhầm EOF với lỗi nguồn |
| `VALIDATE` | Record thô | Record hợp lệ + record lỗi | `received = valid + invalid` nếu mỗi record được phân loại một lần |
| `NORMALIZE` | Record hợp lệ | DTO chuẩn hóa | Đúng schema, đơn vị tiền/thời gian và timezone |
| `DEDUP` | DTO có event ID | Unique event + duplicate/conflict | Không xóa các sự kiện khác nhau chỉ vì cùng entity ID |
| `ENRICH` | Unique event + reference | Record làm giàu + unmatched/error | Cardinality theo join contract |
| `AGGREGATE` | Fact đúng grain | Accumulator theo nhóm | Tổng/count và handling null, zero chính xác |
| `PUBLISH` | Kết quả đã đối soát | Sink đã commit + metadata | Không đánh dấu hoàn tất trước khi ghi bền vững |

Một **hợp đồng stage** tốt cần ghi:

- **Schema và version**, trường required/optional, kiểu số, null và timestamp.
- **Độ hạt bản ghi** (*grain*): một đơn, một dòng đơn, một event hay một cặp join?
- **Thứ tự và cardinality:** một đầu vào tạo 0, 1 hay nhiều đầu ra; có cần giữ thứ tự không?
- **Phạm vi trạng thái:** dedup key có hiệu lực trong chunk, toàn run hay xuyên nhiều run?
- **Hành vi lỗi:** fail-fast, skip có ghi lý do, quarantine, retry có giới hạn hay dừng toàn run?
- **Tiêu chí commit:** lúc nào dữ liệu đã đủ an toàn để chuyển sang stage sau?
- **Lineage:** có giữ ID nguồn, chunk ID, policy version và thời điểm xử lý để truy vết không?

Ví dụ `VALIDATE` có thể có `1000 received = 980 valid + 20 invalid`. Nhưng `ENRICH` sau một phép join một-nhiều có thể tạo 1.200 bản ghi từ 980 bản ghi; không dùng công thức bảo toàn số hàng nếu không xét **nhân bản hợp lệ do join**.

## 4. Chia nhóm bản ghi là quyết định về phạm vi công việc

Một **chunk** là phần dữ liệu hữu hạn được trao cho một task. Có nhiều cách chia:

| Chiến lược | Ví dụ | Ưu điểm | Rủi ro |
|---|---|---|---|
| Theo **số lượng** | Mỗi chunk 10.000 dòng | Dễ điều tiết bộ nhớ khi bản ghi có kích thước gần nhau | Kích thước byte không đều, thiếu khóa phân chia ổn định |
| Theo **số byte** | Chia file khoảng 64 MiB | Phù hợp file và giới hạn I/O | Không cắt giữa record; CSV multiline/JSON lớn phức tạp |
| Theo **dải khóa** | `orderId ∈ [A,M)` | Có thể tái lập khi snapshot/key ổn định | Lệch phân bố, dữ liệu tập trung vào một dải |
| Theo **hash key** | `hash(orderId) mod P` | Cùng khóa tới một partition, thuận lợi dedup/aggregate | Skew và thay đổi P ảnh hưởng phân vùng |
| Theo **thời gian** | `[00:00,01:00)` | Thuận lợi báo cáo theo kỳ và dữ liệu có thời gian | Lệch tải theo giờ, late data, timezone/biên |
| Theo **partition nguồn** | Mỗi file/DB partition/broker partition | Khớp cấu trúc nguồn | Partition lớn nhỏ không đồng đều |
| Theo **khóa nghiệp vụ** | Tất cả dòng của một `orderId` cùng nhóm | Giữ ngữ cảnh cho phép tính theo đơn | Hot key, cần index hoặc repartition |

Không có chiến lược tối ưu cho mọi stage. Stage parse có thể chia theo **file block**; stage khử trùng lặp cần grouping theo **event ID**; stage tổng hợp có thể repartition theo **region** để đưa cùng nhóm về cùng accumulator.

### Chunk theo số lượng và partition theo khóa không tương đương

Nếu lấy mỗi 10.000 dòng liên tiếp làm một chunk, hai bản sao của cùng event có thể nằm ở **hai chunk khác nhau**. Một `HashSet` khởi tạo riêng trong từng chunk sẽ **không phát hiện trùng xuyên chunk**.

Nếu nghiệp vụ yêu cầu khử trùng lặp toàn run, phải:

- có một bước dedup toàn cục trước khi chia theo chunk; hoặc
- partition ổn định theo dedup key rồi dedup trong phạm vi owner state; hoặc
- kiểm tra khóa ở kho chia sẻ/unique constraint bền vững; hoặc
- xây dựng một bước merge/dedup sau các phần xử lý cục bộ, với idempotency tương ứng.

**Đơn vị điều tiết bộ nhớ không tự động là đơn vị đúng của phép toán nghiệp vụ**.

## 5. Chốt snapshot và manifest trước khi chia công việc

Giả sử dữ liệu có 2 triệu giao dịch. Nếu task 1 đọc đầu bảng khi có 2 triệu hàng, trong lúc task 2 đọc cuối bảng sau một đợt UPDATE/DELETE, kết quả có thể không phản ánh **bất kỳ snapshot nhất quán** nào.

Một manifest minh họa:

~~~yaml
runId: sales-2026-11-29-v1
sourceSnapshotId: object-version-2026-11-29-a
schemaVersion: sales-v3
policyVersion: aggregate-v2
expectedRecords: 2000000
chunking:
  method: file-record-range
  targetRecords: 10000
  expectedChunks: 200
status: INPUT_FINALIZED
~~~

Manifest trên chỉ là ví dụ về dữ liệu điều phối, **không phải một tệp được tạo trong nhiệm vụ này**. Trong production, cần thêm source locations, checksum, ranh giới/chỉ số của từng chunk, quyền truy cập và thông tin hoàn tất nguồn phù hợp.

Quy trình đề xuất:

1. Đảm bảo nguồn đã phát hành snapshot hợp lệ hoặc lấy snapshot isolation tương ứng.
2. Ghi version hoặc transaction/snapshot ID có thể xác minh.
3. Xác định phạm vi rõ: file list, range ID, thời gian `[start,end)` hoặc offset range.
4. Lập danh sách chunk và định danh chunk không đổi qua retry.
5. Cho phép scheduler chạy các chunk đã được chốt; không phân trang tùy tiện trên nguồn đang sửa nếu cần tái lập.
6. Ghi kết quả, đối soát số bản ghi và commit metadata cho toàn run.

**Một danh sách 200 chunk được tạo từ kết quả `SELECT ... LIMIT/OFFSET` trên bảng luôn thay đổi không tự tạo snapshot.** Cần khóa phạm vi nguồn hoặc dùng API/transaction đọc nhất quán, và thiết kế lại khi không thể giữ snapshot lâu.

## 6. Quy tắc ranh giới chunk: không trùng, không sót

Với tập hữu hạn đã xác định thứ tự gồm N bản ghi, có thể chia theo chỉ số **nửa mở**:

~~~text
Chunk 0: [0, 10000)
Chunk 1: [10000, 20000)
Chunk 2: [20000, 30000)
...
Chunk cuối: [start, N)
~~~

Vì `end` không được bao gồm, hai chunk kề nhau không cùng sở hữu một chỉ số. Với `N=25001` và `chunkSize=10000`:

| Chunk | Dải chỉ số | Số bản ghi |
|---|---|---:|
| 0 | `[0,10000)` | 10.000 |
| 1 | `[10000,20000)` | 10.000 |
| 2 | `[20000,25001)` | 5.001 |
| Tổng | `[0,25001)` | **25.001** |

Bất biến khi chia **không chồng lấn**:

~~~text
sum(chunk.inputCount) = inputCount
mỗi chỉ số nguồn thuộc đúng một chunk
~~~

Nếu nguồn được chia bằng thời gian, dùng chung quy ước `[start,end)`, timezone và độ chính xác. Với hệ phân tán, ranh giới còn cần **version**: thay đổi chiến lược phân chia giữa lúc retry có thể khiến một phần dữ liệu được xử lý lại hoặc bị bỏ sót nếu checkpoint cũ còn được sử dụng.

### Chunk ID cần ổn định

Một định danh tham khảo:

~~~text
chunkKey = (runId, sourceSnapshotId, partitionId, startOffset, endOffset)
~~~

Không được chỉ dùng số thứ tự “chunk thứ 7” nếu tập nguồn có thể được chia khác khi restart. Cùng một chunk ID nên tương ứng **cùng một tập record**, cùng schema/policy và cùng expected count/checksum.

## 7. Chọn kích thước chunk: RAM, overhead và thời gian retry

**Chunk nhỏ:**

- ít dữ liệu giữ trong bộ nhớ hơn;
- retry nhanh và cô lập lỗi tốt;
- scheduler có thể phân phối tải mịn hơn;
- nhưng tăng số task, request, commit, metadata và file nhỏ.

**Chunk lớn:**

- giảm chi phí điều phối và số lần commit;
- cho phép vectorized I/O hoặc ghi batch hiệu quả;
- nhưng tăng bộ nhớ đỉnh, thời gian giữ transaction và phạm vi phải chạy lại khi lỗi.

Giả sử N = **1.000.000 record**, kích thước payload thô trung bình **512 byte**, mục tiêu **10.000 record/chunk**:

~~~text
Số chunk (lý tưởng): ceil(1.000.000 / 10.000) = 100
Dữ liệu thô mỗi chunk: 10.000 × 512 = 5.120.000 byte ≈ 5,12 MB
Dữ liệu thô toàn run: 512.000.000 byte ≈ 512 MB
~~~

5,12 MB **không phải** lượng heap mà worker cần. Object Java, chuỗi, index, Map, join fanout, buffer serializer, JDBC batch, queue, GC và state của stage có thể làm chi phí thực tế lớn hơn nhiều. Với 4 worker, không nên chỉ nhân 5,12 MB với 4 rồi coi đó là toàn bộ RAM của cluster.

Một mô hình ước lượng đơn giản:

~~~text
peakMemoryPerWorker
  ≈ inputBuffer
  + outputBuffer
  + perChunkWorkingState
  + sharedReferenceState
  + runtimeOverhead

totalChunks ≈ ceil(totalRecords / targetChunkRecords)
~~~

Nếu chunk có một vài payload cực lớn, giới hạn **theo byte** hoặc cả **theo số dòng và byte** an toàn hơn chỉ dùng số dòng.

### Tiêu chí thực nghiệm

Tối ưu chunk size dựa trên **p95/p99 task duration**, RAM đỉnh, throughput, tốc độ ghi sink, số lần retry, chi phí object storage và số file nhỏ. Không có con số “10.000 dòng luôn tối ưu”. Một batch 10.000 dòng JSON nhỏ và một batch 10.000 ảnh/log lớn là hai tải hoàn toàn khác.

## 8. Java 17: chia List thành chunk mà không lệch chỉ số

Java Collections có thể minh họa chunking bằng `List.subList(start,end)`. Mẫu này giả định input là một `List` đã ổn định và không bị thay đổi trong lúc chạy:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ListChunks {
    static <T> List<List<T>> split(List<T> input, int chunkSize) {
        if (input == null) {
            throw new IllegalArgumentException("input is null");
        }
        if (chunkSize <= 0) {
            throw new IllegalArgumentException(
                    "chunkSize must be greater than zero");
        }

        List<List<T>> result = new ArrayList<>();
        for (int start = 0; start < input.size();) {
            // Không cộng trực tiếp start + chunkSize khi có nguy cơ
            // tràn int ở miền cực lớn.
            int end = start + Math.min(
                    chunkSize, input.size() - start);

            // Tạo bản sao độc lập; subList đơn lẻ chỉ là view.
            result.add(new ArrayList<>(input.subList(start, end)));
            start = end;
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println(split(
                List.of("A", "B", "C", "D", "E", "F", "G"), 3));
        // [[A, B, C], [D, E, F], [G]]

        System.out.println(split(List.of(), 3)); // []
    }
}
~~~

Đặc điểm:

- `subList(start,end)` có **end exclusive**, cùng quy tắc chia khoảng nửa mở.
- `input.size()==0` tạo **0 chunk**; “không có chunk” chỉ hợp lệ khi snapshot đã được xác minh là rỗng.
- `new ArrayList<>(...)` tạo bản sao để không phụ thuộc vào việc thay đổi List gốc; đổi lại cần thêm bộ nhớ.
- Nếu chỉ cần xử lý tuần tự, **không nhất thiết tạo trước `List<List<T>>`**: có thể cắt và xử lý từng chunk rồi giải phóng buffer, giảm bộ nhớ giữ lại.
- Với `ArrayList.subList`, view có thể giữ tham chiếu tới toàn List gốc, khiến bộ nhớ không được giải phóng nếu các view sống lâu.
- `List.of(...)` không cho phần tử null; đây là hành vi của nguồn ví dụ, không phải ràng buộc chung của mọi List.
- Nếu dataset quá lớn không thể nằm trong RAM, không nên `loadToList` chỉ để dùng phương thức trên; đọc từ file/DB theo iterator hoặc page có giới hạn mới là phương án thực tế.

## 9. Ví dụ xuyên suốt: xử lý lô giao dịch theo chunk và tổng hợp vùng

Bài toán:

> Đọc một snapshot giao dịch đã chốt; mỗi dòng có `eventId`, `region`, `amountText`. Validate và chuẩn hóa, chia đầu vào thành chunk 3 dòng, cộng doanh thu theo vùng từ các dòng hợp lệ, đồng thời giữ reason cho dòng lỗi.

Hợp đồng minh họa:

- `eventId` bắt buộc, không null và không rỗng.
- `region` bắt buộc, được `strip()` rồi viết hoa với `Locale.ROOT` theo **quy tắc nguồn giả định**; không tự áp dụng quy tắc đó cho mọi ID nghiệp vụ.
- `amountText` được parse thành `BigDecimal`; tiền phải **không âm**. Giá trị `0` là hợp lệ.
- Mỗi record hợp lệ đóng góp vào **một** region. Một record lỗi đi vào nhánh reject, không được âm thầm biến thành số 0.
- **Đầu vào đã có event ID duy nhất** theo hợp đồng ví dụ; mã này chưa triển khai dedup xuyên chunk.
- Kết quả mỗi chunk là một **partial aggregate**; cuối run mới merge thành tổng.

Dữ liệu mẫu gồm chín dòng:

| eventId | region thô | amountText | Hành vi |
|---|---|---|---|
| E1 | VN | 100 | Chấp nhận |
| E2 | SG | 50 | Chấp nhận |
| E3 | VN | 40 | Chấp nhận |
| E4 | chuỗi trắng | 10 | Reject: region không hợp lệ |
| E5 | VN | -10 | Reject: amount âm |
| E6 | VN | 0 | Chấp nhận: số 0 thực |
| E7 | SG | 30.50 | Chấp nhận |
| E8 | VN | abc | Reject: amount không parse được |
| E9 | SG | 20 | Chấp nhận |

Kết quả kỳ vọng: **9 đầu vào, 6 chấp nhận, 3 reject**; tổng phần hợp lệ: **VN=140**, **SG=100.50**.

### Mã Java 17 hoàn chỉnh

Đặt chương trình sau trong `ChunkedSalesBatch.java`. Đây là ví dụ **in-memory tuần tự** để minh họa thuật toán, kiểm tra logic stage/chunk; ghi sink và checkpoint production sẽ được mô tả ở các mục sau.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class ChunkedSalesBatch {

    record RawSale(String eventId, String region, String amountText) {}

    record Reject(String eventId, String reason) {}

    record ChunkResult(
            int chunkIndex,
            int inputCount,
            int acceptedCount,
            List<Reject> rejects,
            Map<String, BigDecimal> revenueByRegion) {}

    static ChunkResult processChunk(
            List<RawSale> input,
            int chunkIndex) {

        int accepted = 0;
        List<Reject> rejects = new ArrayList<>();
        Map<String, BigDecimal> revenue = new HashMap<>();

        for (RawSale raw : input) {
            if (raw == null) {
                rejects.add(new Reject("<null-record>", "RECORD_NULL"));
                continue;
            }

            String id = raw.eventId();
            if (id == null || id.isBlank()) {
                rejects.add(new Reject("<unknown>", "EVENT_ID_MISSING"));
                continue;
            }

            if (raw.region() == null || raw.region().isBlank()) {
                rejects.add(new Reject(id, "REGION_MISSING"));
                continue;
            }
            String region = raw.region()
                    .strip().toUpperCase(Locale.ROOT);

            if (raw.amountText() == null
                    || raw.amountText().isBlank()) {
                rejects.add(new Reject(id, "AMOUNT_MISSING"));
                continue;
            }

            final BigDecimal amount;
            try {
                amount = new BigDecimal(raw.amountText().strip());
            } catch (NumberFormatException invalid) {
                rejects.add(new Reject(id, "AMOUNT_INVALID"));
                continue;
            }

            if (amount.signum() < 0) {
                rejects.add(new Reject(id, "AMOUNT_NEGATIVE"));
                continue;
            }

            revenue.merge(region, amount, BigDecimal::add);
            accepted++;
        }

        return new ChunkResult(
                chunkIndex,
                input.size(),
                accepted,
                List.copyOf(rejects),
                Map.copyOf(revenue));
    }

    public static void main(String[] args) {
        List<RawSale> input = List.of(
                new RawSale("E1", "VN", "100"),
                new RawSale("E2", "SG", "50"),
                new RawSale("E3", "VN", "40"),
                new RawSale("E4", "   ", "10"),
                new RawSale("E5", "VN", "-10"),
                new RawSale("E6", "VN", "0"),
                new RawSale("E7", "SG", "30.50"),
                new RawSale("E8", "VN", "abc"),
                new RawSale("E9", "SG", "20")
        );

        int chunkSize = 3;
        int totalInput = 0;
        int totalAccepted = 0;
        List<Reject> allRejects = new ArrayList<>();
        Map<String, BigDecimal> totals = new TreeMap<>();

        // Từng subList là một view ngắn hạn của snapshot in-memory.
        for (int start = 0, chunkIndex = 0;
                start < input.size(); chunkIndex++) {

            int end = start + Math.min(
                    chunkSize, input.size() - start);
            ChunkResult result = processChunk(
                    input.subList(start, end), chunkIndex);

            totalInput += result.inputCount();
            totalAccepted += result.acceptedCount();
            allRejects.addAll(result.rejects());

            result.revenueByRegion().forEach(
                    (region, amount) ->
                            totals.merge(
                                    region, amount, BigDecimal::add));

            System.out.printf(
                    "Chunk %d input=%d accepted=%d rejected=%d%n",
                    result.chunkIndex(),
                    result.inputCount(),
                    result.acceptedCount(),
                    result.rejects().size());

            start = end;
        }

        int totalRejected = allRejects.size();
        if (totalInput != totalAccepted + totalRejected) {
            throw new IllegalStateException(
                    "Reconciliation failed");
        }

        System.out.printf(
                "Batch input=%d accepted=%d rejected=%d%n",
                totalInput, totalAccepted, totalRejected);
        System.out.println("RevenueByRegion=" + totals);
        allRejects.forEach(System.out::println);
    }
}
~~~

Kết quả phần đếm và tổng:

~~~text
Chunk 0 input=3 accepted=3 rejected=0
Chunk 1 input=3 accepted=1 rejected=2
Chunk 2 input=3 accepted=2 rejected=1
Batch input=9 accepted=6 rejected=3
RevenueByRegion={SG=100.50, VN=140}
~~~

Ba dòng reject tiếp theo có reason cho E4, E5, E8. Nội dung `toString()` của record `Reject` được Java sinh tự động, vì vậy không cần phụ thuộc vào định dạng cụ thể của dòng in để kiểm tra bất biến.

### Những điểm cần đọc kỹ trong ví dụ

1. Mỗi chunk được xử lý **một lượt**; `processChunk` trả partial aggregate và danh sách lỗi.
2. Map theo `region` dùng `BigDecimal::add` để cộng chính xác số thập phân phù hợp miền ví dụ.
3. Bản ghi có số tiền `0` vẫn tăng `acceptedCount`, phân biệt với lỗi parse hoặc giá trị thiếu.
4. Bước merge tổng dùng phép cộng theo cùng khóa region; chunk nào rỗng không làm thay đổi tổng.
5. `TreeMap` của kết quả cuối cho thứ tự hiển thị theo khóa; nó không quyết định cách phân nhóm nghiệp vụ.
6. `totalInput = totalAccepted + totalRejected` chỉ đúng do mỗi đầu vào được phân loại vào **một** trong hai nhánh.
7. Mã chưa lưu kết quả ra hệ thống bền vững, chưa có checkpoint, chống replay hoặc xử lý ghi đồng thời. **Không được coi ví dụ là exactly-once production pipeline**.

Với dữ liệu thật, trước khi cộng doanh thu phải quyết định **grain** (một giao dịch hay một dòng đơn), event ID, dedup, tiền tệ, schema version và phép join có thể làm nhân số bản ghi hay không.

## 10. Dùng Java Stream API trong từng chunk

Nếu dữ liệu đã được validate và chuyển sang DTO bất biến, Stream API giúp biểu diễn các thao tác rõ ràng. Ví dụ record:

~~~java
import java.math.BigDecimal;

record Sale(String eventId, String region, BigDecimal amount) {}
~~~

Một chunk chỉ chứa `Sale` hợp lệ có thể được tổng hợp:

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, BigDecimal> partial = validSales.stream()
        .collect(Collectors.groupingBy(
                Sale::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Sale::amount,
                        BigDecimal::add)));
~~~

`validSales` trong đoạn minh họa là List/Collection đã validate; các field `region` và `amount` được giả định không null. `Collectors.groupingBy` **không chấp nhận khóa phân nhóm null** và việc cộng `BigDecimal` với null cũng không an toàn. Đừng đặt logic validation quan trọng vào một chuỗi `filter` làm bản ghi lỗi biến mất không có reason.

### Mỗi chunk có Stream riêng

~~~java
for (List<Sale> chunk : chunks) {
    long count = chunk.stream().count();
    BigDecimal sum = chunk.stream()
            .map(Sale::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
}
~~~

Đây là hai traversal logic từ một Collection có thể đọc lại. Một **đối tượng `Stream` đã được tiêu thụ** thì không dùng lại:

~~~java
var s = chunk.stream();
long count = s.count();

// Không làm:
// s.map(Sale::amount).reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Nếu cần nhiều thống kê trong một lượt, có thể dùng custom collector/accumulator hoặc vòng lặp tường minh như ví dụ trước. Với file/database lớn, cần chú ý rằng `sorted()` và `groupingBy(...,toList())` có thể giữ rất nhiều dữ liệu dù chunk đang được chia nhỏ.

### Không dùng `parallelStream()` để thay thế điều phối chunk

`parallelStream()` không tự tạo checkpoint, retry độc lập, giới hạn I/O hay exactly-once. Side effect như `seen.add(...)` trên `HashSet` dùng chung, ghi file hoặc cập nhật `HashMap` mutable từ nhiều thread có thể sai do tranh chấp. Nếu xử lý song song, nên dùng accumulator cục bộ/collector an toàn rồi combine theo quy tắc có tính kết hợp và kết quả xác định.

## 11. Chia theo chunk ảnh hưởng đến phép toán nào?

Không phải phép toán nào cũng có thể tính độc lập theo chunk rồi ghép dễ dàng.

| Phép toán | Có thể làm cục bộ theo chunk? | Cách ghép/giới hạn |
|---|---|---|
| `count` | Có | Cộng count |
| `sum` | Có | Cộng partial sum theo khóa |
| `min/max` | Có | Giữ cờ có giá trị, lấy min/max các partial hợp lệ |
| `average` | Có | Ghép `sum + count`, **không** trung bình của averages |
| Histogram bậc cố định | Có | Cộng từng bucket |
| Top-K chính xác | Có trong điều kiện cùng total order | Thu top-K từng chunk rồi chọn K lần nữa; xử lý tie riêng |
| `distinct` toàn run | Có thể tạo tập khóa cục bộ | Phải union/dedup khóa toàn cục, không chỉ cộng distinctCount |
| Global sort | Có thể sort từng chunk | Cần merge toàn cục, không nối danh sách tùy tiện |
| Join 1–N | Có thể index/partition từng phía | Cần bảo đảm đối tác cùng scope, kiểm soát fanout |
| Sliding window | Có thể tạo partial | Một sự kiện có thể thuộc nhiều window theo chủ đích |
| Median/percentile chính xác | Không thể chỉ ghép các median cục bộ | Cần dữ liệu hoặc cấu trúc/thuật toán tổng hợp phù hợp |
| Phép tính phụ thuộc bản ghi trước | Không tùy tiện | Cần state truyền giữa chunk hoặc partition theo khóa |

### Ví dụ sai về trung bình

~~~text
Chunk A: [10,20]    -> average = 15, count = 2
Chunk B: [100]      -> average = 100, count = 1

Sai:  (15 + 100) / 2 = 57.5
Đúng: (10+20+100) / 3 = 43.333...
~~~

Với xử lý tiền hoặc điểm số yêu cầu chính xác, giữ `sum/count` với kiểu số phù hợp và làm tròn cuối theo chính sách. Không làm tròn từng partial average rồi đem cộng.

### Phụ thuộc thứ tự

Ví dụ cần tính số phiên đăng nhập theo sự kiện và gap 30 phút. Nếu cắt tập sự kiện theo từng 10.000 dòng mà không truyền **timestamp cuối của chunk trước**, một phiên kéo dài qua biên chunk có thể bị tách thành hai. Giải pháp là partition theo user/session và xử lý theo thứ tự, hoặc trao đổi state/merge session đúng ở ranh giới.

**Không có gì trong số thứ tự chunk bảo đảm các record cùng một khóa nghiệp vụ nằm cùng chunk.**

## 12. Khi cần shuffle, sort hoặc repartition giữa các bước

Một pipeline phân tán có thể bắt đầu bằng chia chunk theo vị trí file để đọc nhanh, nhưng stage tổng hợp theo `customerId` lại yêu cầu mọi đóng góp cùng khách hàng được gom về cùng khóa.

~~~text
File chunks:                 Repartition theo customerId:

Chunk 0: A, B, A   ───┐        Key A: A, A, A, ...
Chunk 1: C, A, B   ───┼───>    Key B: B, B, ...
Chunk 2: D, D, C   ───┘        Key C: C, C, ...
                               Key D: D, D, ...
~~~

Nếu phép tổng hợp kết hợp được, có thể chạy **local pre-aggregation** trước shuffle:

~~~text
Chunk 0: A=2, B=1
Chunk 1: A=1, B=1, C=1
Chunk 2: C=1, D=2
                 |
                 v
Shuffle theo key → merge: A=3, B=2, C=2, D=2
~~~

Cách này thường giảm dữ liệu truyền mạng so với gửi mọi record thô. Nhưng nếu phép toán cần **tất cả các sự kiện theo thứ tự**, một partial aggregate không đủ. Phải xác định phép toán có tính kết hợp, có cần thông tin thứ tự hoặc dùng dữ liệu gốc để xử lý đúng không.

### Sort-merge và global ordering

Mỗi chunk đã sort **không đồng nghĩa toàn dataset đã sort**. Có thể cần:

1. Sort từng chunk tạo run có thứ tự.
2. Ghi run vào storage trung gian.
3. Merge các run bằng cùng comparator và null policy.
4. Kiểm tra tổng số bản ghi và thứ tự cuối.

Đó là ví dụ một stage vật lý có nhiều lượt I/O trên storage trung gian, dù nguồn gốc chỉ được đọc một lần. Phải tính chi phí spill/merge trong kế hoạch tài nguyên.

## 13. Batch manifest, trạng thái task và tái thực thi

Một scheduler cần quản lý trạng thái của từng chunk. Một mô hình minh họa:

~~~text
PENDING -> RUNNING -> PREPARED -> COMMITTED
               \        \
                \        -> FAILED / RETRY
                 -> FAILED / RETRY
~~~

Ý nghĩa:

- **PENDING:** chunk được định nghĩa, chưa giao worker.
- **RUNNING:** worker đang xử lý một attempt, chưa có đầu ra commit.
- **PREPARED:** dữ liệu tạm đã được tạo và kiểm tra, chưa được công bố.
- **COMMITTED:** kết quả chunk đã được ghi bền vững theo giao thức hệ thống.
- **FAILED:** attempt không thành công; chunk có thể được retry theo policy.

Một task có thể chạy nhiều attempt, ví dụ `chunk-007/attempt-1` và `chunk-007/attempt-2`. **Attempt ID** phục vụ theo dõi lịch sử chạy; **chunk ID** phục vụ nhận diện một phạm vi dữ liệu đã chốt. Nếu hai attempt cùng ghi đầu ra, không được coi chúng là hai chunk khác nhau.

### Ranh giới commit cần dựa vào dữ liệu bền vững

Quy trình khái niệm:

1. Worker đọc chunk từ snapshot và kiểm tra range/checksum.
2. Parse, validate, transform; tạo phần đầu ra và side output.
3. Ghi kết quả vào **staging** có định danh attempt.
4. Xác minh expected count, checksum và schema.
5. Thông qua coordinator/transaction/atomic promotion để **chọn một attempt** làm kết quả chính thức cho chunk.
6. Ghi manifest `COMMITTED` và thông tin output theo cơ chế nhất quán.
7. Chỉ khi **tất cả chunk cần thiết** và các stage phụ thuộc đã commit thì công bố toàn run hoàn tất.

Đây là **một mô hình giao thức**, không phải bảo đảm mà bất kỳ lệnh ghi file/DB đơn lẻ nào cũng tự cung cấp. Nếu metadata và sink nằm ở hai hệ thống khác nhau, cần thiết kế transaction, conditional write hoặc chiến lược retry/idempotency để tránh đánh dấu `COMMITTED` nhưng output chưa tồn tại, hay ngược lại.

## 14. Retry và idempotency: chạy lại chunk không được nhân kết quả

Giả sử chunk 07 có 10.000 giao dịch; worker ghi xong partial sum rồi crash trước khi lưu checkpoint:

~~~text
Worker 1: process chunk 07 -> write sum +5000 -> crash
Scheduler: retry chunk 07 -> write sum +5000
Kết quả bị cộng +10000 dù dữ liệu chỉ có +5000
~~~

Đây là lỗi phổ biến khi dùng thao tác `total = total + partialSum` trên một sink không có cơ chế idempotency.

### Các lựa chọn an toàn hơn

| Cách ghi | Ý tưởng | Điều kiện |
|---|---|---|
| **Upsert theo chunk key** | Lưu `(runId,chunkId) -> partial result` | Sink có khóa duy nhất và quy tắc update phù hợp |
| **Staging + atomic publish** | Mỗi attempt ghi riêng, coordinator chọn một | Có cơ chế commit/manifest nhất quán |
| **Transactional sink** | Ghi dữ liệu và đánh dấu checkpoint cùng giao dịch | Hỗ trợ transaction hoặc protocol phối hợp |
| **Event ID dedup** | Ghi mỗi event theo khóa bền vững | Duy trì version/tombstone và xử lý conflict |
| **Recompute toàn bộ partition** | Thay kết quả partition thay vì cộng lại | Cùng snapshot, có khóa đích ổn định và atomic swap/upsert |

**Không** chỉ dựa vào một `HashSet` trong RAM để ngăn ghi trùng: restart hoặc worker khác không có lịch sử trong bộ nhớ đó. Cũng không chỉ lưu `chunkIndex=7` nếu chunk 7 trong hai run có nội dung khác nhau; khóa nên bao gồm **run/snapshot/policy** theo thiết kế.

### Kết quả đã commit nhưng checkpoint thất bại

Có thể xảy ra:

~~~text
Ghi sink thành công
      |
      v
Lưu checkpoint lỗi
      |
      v
Worker restart và xử lý lại chunk
~~~

Thiết kế phải an toàn khi chạy lại. Một sink **upsert với khóa ổn định** có thể cho kết quả cuối không nhân đôi. Nếu dùng phép cập nhật cộng dồn không có idempotency, retry gây lỗi dù code xử lý chunk đúng số học.

### Checkpoint thành công trước khi sink commit

Ngược lại, nếu scheduler đánh dấu chunk hoàn tất **trước** khi ghi đầu ra thành công, restart có thể bỏ qua chunk dù sink chưa có dữ liệu. Vì vậy checkpoint và commit phải được phối hợp bằng một giao thức có khả năng phục hồi; không tuyên bố an toàn chỉ vì gọi hai API liên tiếp theo đúng thứ tự trong code.

## 15. Khi chunk lỗi: fail, quarantine hay skip?

Không phải mọi lỗi đều có cùng phản ứng:

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| **Lỗi dữ liệu của một record** | `amount="abc"` | Quarantine record và giữ reason; có thể tiếp tục chunk |
| **Lỗi thiếu khóa bắt buộc** | `eventId=null` | Quarantine, không dedup vào khóa null |
| **Lỗi parse toàn file** | Encoding sai, header hỏng | Fail chunk/nguồn, không cố coi như file rỗng |
| **Lỗi nguồn tạm thời** | DB timeout, HTTP 503 | Retry có giới hạn và backoff, không phân loại “không có dữ liệu” |
| **Lỗi sink** | Không ghi được bảng kết quả | Không commit chunk trước khi xử lý an toàn |
| **Sai checksum/snapshot** | Chunk đọc khác manifest | Fail, điều tra nguồn hoặc snapshot |
| **Vượt RAM/dung lượng state** | Chunk quá lớn, join fanout | Backpressure, chia lại phù hợp hoặc fail có báo cáo |
| **Lỗi nghiệp vụ nghiêm trọng** | Nhiều dòng cùng event ID nhưng amount mâu thuẫn | Quarantine conflict hoặc dừng toàn run theo hợp đồng |

Khi bỏ qua một record lỗi để tiếp tục xử lý, phải bảo đảm đầu ra cuối **không bị hiểu là tổng đầy đủ** nếu giá trị lỗi thuộc nhóm cần tính doanh thu. Có thể công bố `PARTIAL` kèm `invalidCount`, hoặc fail toàn run nếu yêu cầu báo cáo chính xác tuyệt đối.

Retry vô hạn trên lỗi parse **không có khả năng tự hồi phục** gây tốn tài nguyên và chặn các chunk khác. Nên phân biệt lỗi transient/retryable với lỗi dữ liệu/deterministic, có số lần retry, dead-letter/quarantine và ngưỡng chất lượng.

## 16. Đối soát dữ liệu qua các bước và chunk

Một pipeline xử lý đúng cần có **bất biến kiểm chứng** tương ứng với ngữ nghĩa từng bước.

### Stage chỉ phân loại đúng một nhánh

~~~text
received_count = accepted_count + rejected_count

Ví dụ: 9 = 6 + 3
~~~

Công thức đúng khi mỗi input nhận đúng một outcome. Nếu tách thêm `QUARANTINE`, `DUPLICATE` hoặc `CONFLICT`, phải đưa chúng vào đẳng thức.

### Stage có thể nhân dữ liệu

Một đơn hàng có 3 line item có thể tạo 3 record sau `flatMap`:

~~~text
input_parent_count = 1
output_line_count  = 3
~~~

Không được dùng bất biến bảo toàn số hàng cho phép biến đổi 1–N. Thay vào đó giữ `parentId`, `lineId`, `parentCount` và `childCount`, cùng chính sách khi một cha không có con.

### Join có thể nhân hoặc làm mất hàng

`INNER JOIN` với dữ liệu tham chiếu 1–N có thể tạo nhiều cặp. `LEFT JOIN` có thể giữ một hàng unmatched với cột phải null. Cần đo `matched_left_count`, `unmatched_left_count`, `join_pair_count`, số đối tác mỗi bản ghi và độ hạt của phép tổng hợp downstream.

### Tổng hợp giữ giá trị nhưng giảm số hàng

Một triệu dòng giao dịch có thể trở thành 63 dòng tổng vùng. Khi đó `inputCount != outputCount` là **đúng**. Bất biến cần kiểm tra là tổng các đóng góp hợp lệ tương đương với tổng từ accumulator, có đối chiếu null, trùng lặp và bản ghi lỗi.

### Đối soát theo chunk và toàn run

~~~text
sum(chunk.inputCount) == run.inputCount
sum(chunk.acceptedCount) == run.acceptedCount
sum(chunk.rejectedCount) == run.rejectedCount

run.inputCount
    == run.acceptedCount + run.rejectedCount

sum(chunk.regionRevenue[region])
    == run.regionRevenue[region]
~~~

Các đẳng thức này giả định chunk không chồng lấn và mỗi chunk được commit đúng một lần **theo ngữ nghĩa của kết quả**. Nếu retry tạo hai attempt, không được cộng cả hai attempt vào tổng chính thức. Nếu dùng `double` hoặc tính song song theo thứ tự khác, cần xử lý sai số làm tròn; với `BigDecimal` phải thống nhất scale/policy tiền tệ và hành vi khi giá trị thiếu.

## 17. Song song hóa chunk: giới hạn đồng thời và backpressure

Giả sử một run có 200 chunk, 8 worker và mỗi worker xử lý tối đa một chunk tại một thời điểm. Scheduler có thể giao khoảng 8 chunk đồng thời, sau khi worker hoàn tất mới giao chunk tiếp theo.

~~~text
Queue: C0 C1 C2 C3 ... C199
        |  |  |  |
        v  v  v  v
        W1 W2 W3 W4 ... W8
        |  |  |  |
        +-- ghi partial result / commit ----+
                                           |
                                           v
                                  Merge sau đủ chunk
~~~

Tăng số worker không bảo đảm throughput tăng tuyến tính. Có thể bị giới hạn bởi băng thông đọc nguồn, số connection DB, tốc độ sink, lock, state store, serialization hoặc shuffle.

### Giới hạn đồng thời nên có ở cả đầu vào và đầu ra

- **Input concurrency:** bao nhiêu chunk đang tải dữ liệu từ DB/object storage?
- **Processing concurrency:** bao nhiêu chunk cùng giữ object, buffer và state trong RAM?
- **Output concurrency:** bao nhiêu writer/transaction đang ghi sink?
- **Retry concurrency:** bao nhiêu task lỗi được phép retry cùng lúc?
- **Quarantine concurrency:** nhánh lỗi có đủ sức ghi khi dữ liệu sai tăng đột biến?

Nếu đọc nhanh hơn khả năng ghi, hàng đợi chunk/result tăng và có thể vượt bộ nhớ. Cần **bounded queues**, batch sizes có hạn, throttling, giới hạn connection và backpressure từ sink tới source. Không tự tăng kích thước chunk để chữa mọi vấn đề throughput.

### Tránh hot chunk

Một chunk chứa toàn bộ giao dịch của khách hàng cực lớn có thể lâu hơn các chunk khác nhiều lần. Scheduler nên theo dõi **tail latency** và skew, có khả năng chia nhỏ công việc khi phép toán cho phép. Nhưng không được cắt một nhóm cần state liên tục (ví dụ sessionization) mà không truyền/ghép state đúng.

## 18. Chia chunk trong hệ phân tán: local combine và global merge

Một chiến lược thường dùng:

1. **Map/parse/filter cục bộ** trên chunk.
2. **Aggregate cục bộ** trên chunk với accumulator nhỏ.
3. **Shuffle** các partial theo khóa nếu cần global grouping.
4. **Merge accumulator** cùng khóa bằng hàm kết hợp đúng.
5. **Validate** và ghi đầu ra final theo run/snapshot.

~~~mermaid
flowchart LR
    C1[Chunk 1] --> A1[Local aggregate]
    C2[Chunk 2] --> A2[Local aggregate]
    C3[Chunk 3] --> A3[Local aggregate]
    A1 --> S[Shuffle theo key]
    A2 --> S
    A3 --> S
    S --> M[Merge partials]
    M --> V[Validate & commit]
~~~

Phép merge phải đúng với toán học và ngữ nghĩa dữ liệu:

- **Sum/count:** kết hợp được theo phép cộng, khi dữ liệu hợp lệ và không tính trùng.
- **Average:** kết hợp `sum/count`, không kết hợp average đơn lẻ.
- **Min/max:** cần cờ có giá trị vì tập rỗng không có min/max nghiệp vụ.
- **Median exact:** không thể chỉ ghép median từng chunk.
- **Distinct exact:** cần union khóa hoặc cơ chế toàn cục phù hợp, không cộng số distinct cục bộ.
- **Stateful join:** phải có mọi ứng viên theo khóa và thời gian, không chỉ một partial count.

### Hash partition cần nhất quán

Nếu một event ID được hash vào worker A khi chạy đầu, sau đó đổi số partition mà không di chuyển/khôi phục state, event phát lại có thể được xem là mới ở worker B. Với checkpoint/rebalance, cần phiên bản partitioner và protocol chuyển state.

### Lưu ý tính xác định

Khi các chunk xử lý song song, thứ tự commit có thể là C3, C1, C2. Nếu yêu cầu chọn “bản đến đầu tiên”, kết quả có thể phụ thuộc timing scheduler. Cần thứ tự ổn định theo **source position, event time + tie-breaker hoặc version** thay vì thứ tự hoàn thành task.

## 19. Batch và micro-batch trong streaming: điểm giống và khác

Micro-batch nhận một phần dữ liệu hữu hạn từ luồng liên tục rồi xử lý như một batch nhỏ. Ví dụ mỗi đợt lấy offset `[1000,1500)` từ partition nguồn.

Điểm giống batch:

- mỗi micro-batch có một phạm vi dữ liệu đầu vào;
- có thể chia thành stage và task;
- có thể tính partial aggregate và commit theo phạm vi;
- cần retry/idempotency nếu task hoặc sink lỗi.

Điểm khác:

- **Nguồn liên tục chưa hoàn tất:** “đợt này không có record” không đồng nghĩa không còn event.
- **Event time có thể khác processing time:** một micro-batch lúc 10:05 có thể chứa event phát sinh lúc 09:58.
- **Watermark/allowed lateness:** cửa sổ 10:00–10:05 có thể được cập nhật từ nhiều micro-batch.
- **State sống qua nhiều đợt:** dedup/join/windowed aggregation không thể khởi tạo state rỗng sau mỗi micro-batch nếu hợp đồng cần ghi nhớ sự kiện cũ.
- **Latency SLA:** đợt quá lớn tăng độ trễ từ lúc nhận tới lúc phát kết quả.

Ví dụ một sự kiện ở event time 10:04:59 được đọc trong micro-batch processing time 10:10 vẫn thuộc cửa sổ event time `[10:00,10:05)` theo quy tắc membership, nhưng có thể bị xử lý như late event tùy watermark/policy. Không tự xếp nó vào cửa sổ 10:10 chỉ vì đợt nhận diễn ra lúc 10:10.

**Batch chunk và event-time window không phải một:** chunk giới hạn công việc tính toán; window mô tả phạm vi nghiệp vụ của sự kiện. Một cửa sổ có thể trải qua nhiều chunk/micro-batch, và một chunk có thể chứa nhiều cửa sổ.

## 20. Khi có xử lý tăng dần, chunk phải có checkpoint theo phạm vi nguồn

Batch chạy lại toàn snapshot và batch incremental là hai bài toán khác nhau.

### Snapshot batch

Cùng `snapshotId` và cùng chunk range có thể được xử lý lại với đầu ra bất biến nếu policy giống nhau. Có thể ghi kết quả bằng khóa `(snapshotId,chunkId,policyVersion)`.

### Incremental batch

Nguồn có thể liên tục thay đổi. Nếu dùng `updated_at` làm cursor, chunking theo timestamp phải xử lý:

- nhiều hàng có cùng timestamp;
- transaction commit muộn nhưng timestamp cũ;
- đồng hồ nguồn lệch;
- hard delete không còn hàng để quét;
- snapshot/cutoff và tính ổn định trong lúc phân trang.

Một composite cursor `(updated_at,id)` giúp phân trang trong snapshot ổn định, nhưng **không bảo đảm phát hiện mọi thay đổi đã commit**. Nếu yêu cầu bắt đủ INSERT/UPDATE/DELETE, cần nguồn change log/CDC hoặc một hợp đồng nguồn đủ mạnh; chunk phải dựa trên vị trí log/snapshot và checkpoint phù hợp.

Ví dụ chia nguồn log theo offset:

~~~text
Partition P0:
Chunk A = [0, 1000)
Chunk B = [1000, 2000)
Chunk C = [2000, 3000)
~~~

Mỗi chunk theo offset có phạm vi nửa mở, nhưng offset chỉ có ý nghĩa trong **partition nguồn tương ứng**. Không ghép offset của hai partition thành một thứ tự toàn cục nếu nguồn không bảo đảm. Khi commit, cần lưu offset/position đã xử lý của từng partition, không chỉ `lastTimestamp`.

## 21. Thiết kế đầu ra có thể kiểm toán và tái lập

Một output/manifest của chunk có thể lưu:

~~~json
{
  "runId": "sales-2026-11-29-v1",
  "snapshotId": "object-version-2026-11-29-a",
  "stage": "VALIDATE_AND_AGGREGATE",
  "chunkId": "part-0007",
  "attempt": 2,
  "status": "COMMITTED",
  "inputCount": 10000,
  "acceptedCount": 9920,
  "rejectedCount": 80,
  "outputChecksum": "example-sha256",
  "schemaVersion": "sales-v3",
  "policyVersion": "aggregate-v2"
}
~~~

Đây là mẫu mô tả, không phải một định dạng bắt buộc. Chuỗi checksum chỉ là placeholder: hệ thống thật cần thuật toán, nội dung và quy tắc canonicalization rõ ràng. Khi cùng chunk có nhiều attempt, manifest chính thức chỉ chọn output được commit.

Nên lưu đầy đủ:

- ID và version của nguồn/snapshot.
- Mã stage, chunk và attempt; phạm vi offset/range.
- Input count, accepted, rejected, duplicate và cardinality sau transform/join nếu cần.
- Checksum hoặc dấu vết xác nhận phiên bản dữ liệu; path đầu ra chính và side output.
- Thời điểm bắt đầu, kết thúc, trạng thái retry và lỗi.
- Phiên bản schema, normalization, join/aggregation và các ngưỡng chất lượng.
- Tình trạng commit/quyền sở hữu chunk để hỗ trợ chạy lại và điều tra.

### “Hoàn tất chunk” khác “hoàn tất run”

Run có thể chứa 200 chunk; 199 chunk COMMITTED và một chunk FAILED. Không được công bố báo cáo final bằng cách chỉ cộng 199 partial mà không ghi tình trạng thiếu. Có thể giữ kết quả sơ bộ `PARTIAL` và chính sách hiển thị, nhưng không gắn nhãn `COMPLETED` nếu yêu cầu đầy đủ.

## 22. Metric và cảnh báo vận hành

| Metric | Ý nghĩa |
|---|---|
| `batch_runs_total{status}` | Số run theo trạng thái |
| `batch_chunks_total{status}` | Số chunk đang chờ/chạy/commit/lỗi |
| `batch_chunk_attempts_total` | Số attempt, gồm retry |
| `batch_chunk_duration_seconds` | Độ trễ theo chunk, p50/p95/p99 |
| `batch_chunk_input_records_total` | Tổng record được đọc |
| `batch_chunk_accepted_records_total` | Record được xử lý hợp lệ |
| `batch_chunk_rejected_records_total{reason}` | Record lỗi theo reason |
| `batch_input_bytes_total` | Dữ liệu đọc từ nguồn |
| `batch_intermediate_bytes_written_total` | Dữ liệu staging/shuffle/spill |
| `batch_worker_memory_bytes` | RAM đang sử dụng |
| `batch_backpressure_seconds_total` | Thời gian đợi do downstream chậm |
| `batch_sink_write_latency_seconds` | Độ trễ commit output |
| `batch_checkpoint_failures_total` | Lỗi checkpoint |
| `batch_reconciliation_failures_total` | Lần kiểm tra bất biến không đạt |
| `batch_chunk_skew_ratio` | Tỷ lệ thời gian/tải lớn nhất so với mức tham chiếu |
| `batch_quarantine_backlog` | Số bản ghi lỗi chưa xử lý |

Nhãn metric phải có cardinality giới hạn, chẳng hạn stage, status, reason code và policy version. Không gắn từng `eventId`, `orderId`, ID khách hàng hoặc raw payload vào labels. Dữ liệu chi tiết dùng log/trace/audit có giới hạn truy cập.

Một cảnh báo “job vẫn RUNNING sau SLA” cần đủ thông tin để biết **chunk nào đang nghẽn**, có đang retry không, worker có quá RAM không và sink có quá tải không. Chỉ đếm số chunk còn lại không phản ánh khối lượng còn lại nếu phân bố dữ liệu lệch.

## 23. Kiểm thử chia bước và chia chunk

| Trường hợp | Đầu vào hoặc tình huống | Kỳ vọng |
|---|---|---|
| Tập nguồn rỗng đã xác minh | Snapshot `N=0` | 0 chunk, kết quả rỗng/0 theo hợp đồng; hoàn tất nguồn được ghi rõ |
| Chunk size = 1 | 7 record | 7 chunk, mỗi chunk 1 record |
| Chunk size lớn hơn N | N=7, chunkSize=10 | Một chunk 7 record |
| Chunk size bằng 0 hoặc âm | `chunkSize<=0` | Reject cấu hình, không lặp vô hạn |
| N chia hết cho chunkSize | N=6, chunkSize=3 | Hai chunk đúng 3 record; không tạo chunk rỗng |
| Chunk cuối không đầy | N=7, chunkSize=3 | 3+3+1 |
| Biên chỉ số | Record ở vị trí 3 | Thuộc đúng chunk thứ hai nếu `[0,3),[3,6)` |
| File UTF-8 có newline trong field | CSV quoted multiline | Không cắt giữa record |
| Null/amount sai | `amount=null`, `"abc"` | Reject có reason, không tính như 0 |
| Giá trị 0 hợp lệ | `amount="0"` | Accepted và góp tổng 0 |
| Duplicate qua hai chunk | Cùng event ID ở chunk 0 và 3 | Dedup toàn run theo policy, không chỉ local |
| Một cha nhiều con | `flatMap` 1 order thành 3 lines | Cardinality hợp lệ, không báo sai input=output |
| Join một-nhiều | Một fact ghép 3 dimension rows | Kiểm soát nhân bản và grain trước sum |
| Average giữa chunk | [10,20] và [100] | Ghép sum/count, không trung bình averages |
| Global sort | Hai chunk đã sort | Merge cho thứ tự toàn cục |
| Retry sau sink commit | Attempt 1 ghi xong rồi crash | Attempt 2 không làm nhân đôi |
| Checkpoint trước sink | Crash giữa hai thao tác | Thiết kế không báo COMPLETED nếu output thiếu |
| Hai worker cùng một chunk | Race/retry/speculative execution | Chỉ một attempt chính thức được commit |
| Source snapshot đổi | Chunk đọc version khác manifest | Fail/restart theo chính sách |
| Hot chunk | Một chunk 10× độ lớn trung bình | Không vượt ngân sách; xử lý skew |
| Parallel aggregation | Thay thứ tự task hoàn thành | Cùng kết quả theo chính sách số học |
| Chunk thất bại vĩnh viễn | 199/200 chunk commit | Run không được gắn FINAL hoàn chỉnh |
| Micro-batch đến muộn | Event time cũ trong đợt xử lý mới | Gán đúng event-time window |
| Worker rebalance | Key chuyển owner | State/checkpoint được phục hồi đúng |
| Sink quarantine lỗi | Record sai đang cần ghi side output | Không đánh dấu chunk an toàn khi chưa commit đúng yêu cầu |

### Property-based test cho phạm vi chunk

Với mọi `N>=0` và `chunkSize>0`:

~~~text
allChunkRanges là các khoảng [start,end) hợp lệ
start_0 = 0 nếu N>0
end_i = start_(i+1)
end_last = N nếu N>0
mọi chỉ số k thuộc [0,N) xuất hiện đúng một lần
sum(end_i - start_i) = N
~~~

Nếu một file có **record ID** ổn định, có thể tạo snapshot thử rồi so tập ID nguồn với hợp tập ID của các chunk; phải so **multiset** nếu source có hai record khác nhau mang ID trùng và nhiệm vụ chưa dedup, để tránh một phép so tập vô tình che lỗi.

## 24. Các lỗi thiết kế thường gặp

1. **Chia mọi việc thành những chunk N dòng mà bỏ qua khóa nghiệp vụ.** Dedup, join/session state có thể bị tách sai.
2. **Dùng chunk size theo số record rồi coi RAM luôn có giới hạn.** Payload và fanout có thể rất khác nhau.
3. **Tạo chunk trên bảng dữ liệu đang thay đổi mà không có snapshot.** Hai task có thể đọc chồng hoặc sót.
4. **Phân trang bằng OFFSET trên nguồn bị insert/delete liên tục.** Thứ tự hàng dịch chuyển gây lỗi.
5. **Dùng `subList` mà giữ view sống lâu.** Có thể giữ cả List gốc trong RAM.
6. **Gộp stage validation và aggregate mà không giữ nhánh lỗi.** Tổng có thể thiếu dữ liệu không rõ lý do.
7. **Cho rằng output count phải luôn bằng input count.** `flatMap`, join và aggregate thay đổi cardinality có chủ đích.
8. **Cộng các trung bình cục bộ.** Sai khi số phần tử mỗi chunk khác nhau.
9. **Cộng distinct count từng chunk.** Một key có thể xuất hiện ở nhiều chunk.
10. **Cho rằng task chạy song song có thứ tự ổn định.** Kết quả “first wins” có thể khác theo race.
11. **Đánh dấu chunk COMPLETED ngay khi xử lý trong RAM xong.** Sink có thể chưa commit.
12. **Retry bằng thao tác `total += partial` không có idempotency.** Nhân đôi kết quả sau crash.
13. **Không lưu snapshot/chunk/policy version.** Khó tái lập và so sánh các lần chạy.
14. **Không đặt giới hạn retry hoặc concurrency.** Lỗi tạm thời gây nghẽn nguồn và sink.
15. **Chỉ dùng `parallelStream()` thay cho scheduler.** Không có checkpoint, theo dõi chunk hoặc kiểm soát lỗi độc lập.
16. **Nhầm micro-batch với event-time window.** Bản ghi đến muộn bị gán sai kỳ.
17. **Tăng worker vô hạn khi sink là nút thắt.** Chỉ làm backlog và lỗi tài nguyên tăng.
18. **Bỏ sót chunk lỗi rồi vẫn công bố run FINAL.** Báo cáo không đầy đủ.
19. **Không phân biệt record lỗi deterministic với lỗi transient.** Retry vô hạn hoặc âm thầm drop.
20. **Không kiểm tra cả dữ liệu đầu ra lẫn metadata commit.** Task có thể “thành công” trên log nhưng sink thực tế chưa đầy đủ.

## 25. Checklist trước khi vận hành batch theo bước và nhóm bản ghi

- [ ] Đã xác định phạm vi batch hữu hạn, source snapshot/version và điều kiện EOF/completion.
- [ ] Có sơ đồ stage/DAG với schema input/output, grain, cardinality và chính sách lỗi.
- [ ] Đã phân biệt stage, task, chunk, partition, run và micro-batch.
- [ ] Chọn tiêu chí chia chunk phù hợp: số bản ghi, byte, range, hash, time hoặc source partition.
- [ ] Ranh giới chunk không chồng lấn ngoài ý muốn; dùng `[start,end)` và chunk ID ổn định.
- [ ] Đã xem xét các phép cần cùng khóa hoặc state xuyên chunk như dedup, join, session và running aggregate.
- [ ] Đã dự toán RAM, CPU, I/O, network/shuffle, spill, file nhỏ và độ trễ retry theo kích thước chunk.
- [ ] Có giới hạn worker/task đồng thời, queue, retry và backpressure từ sink.
- [ ] Java Stream/Collections được dùng đúng vòng đời, không chia sẻ mutable state thiếu đồng bộ.
- [ ] Partial aggregate dùng phép merge đúng; average giữ sum/count và không cộng distinct count cục bộ.
- [ ] Đã kiểm tra source snapshot nhất quán giữa các task, kể cả khi nguồn đổi trong lúc chạy.
- [ ] Có manifest/staging/checkpoint/commit theo run, chunk và attempt; retry idempotent.
- [ ] Có side output cho dữ liệu lỗi và quy tắc fail/quarantine minh bạch.
- [ ] Có số liệu đối soát từng stage, từng chunk và toàn run, điều chỉnh theo cardinality.
- [ ] Nếu xử lý incremental hoặc streaming micro-batch, đã phân biệt source position, event time, watermark và state retention.
- [ ] Có test trường hợp rỗng, chunk biên, duplicate xuyên chunk, crash giữa commit/checkpoint, hot key, worker rebalance và sai số aggregate.
- [ ] Chỉ công bố `COMPLETED/FINAL` khi tất cả kết quả cần thiết và metadata đã commit bền vững.

**Ghi nhớ:** **Chia thành bước** giúp xác định trách nhiệm, phụ thuộc, kiểm chứng và phục hồi; **chia thành nhóm bản ghi** giúp giới hạn tài nguyên và phân phối tải. Hai cách chia phải được phối hợp với cùng một **snapshot, grain, định danh, quy tắc merge, chính sách commit và bất biến đối soát**. Trong **DATA_PROCESSING**, một batch pipeline tốt không đơn thuần xử lý nhanh nhiều dòng, mà phải giữ được **tính đúng đắn qua retry, lỗi và chạy phân tán**, đồng thời có thể giải thích chính xác mỗi bản ghi đã đi qua những bước và chunk nào.
