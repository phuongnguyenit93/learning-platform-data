# Đánh giá chi phí tài nguyên theo khối lượng dữ liệu thực tế

## 1. Bài toán: xử lý được dữ liệu chưa đồng nghĩa với vận hành hiệu quả

Trong **DATA_PROCESSING**, pipeline có thể thực hiện chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API; hoặc chạy dưới dạng batch, streaming, xử lý phân tán. Khi dữ liệu tăng, chi phí không chỉ đến từ CPU. Hệ thống còn dùng RAM, hàng đợi, ổ đĩa, lưu trữ trạng thái, băng thông mạng, dịch vụ nguồn/đích, checkpoint và hạ tầng giám sát.

Hai pipeline cùng đọc 100 GB mỗi ngày có thể có chi phí rất khác nhau. Pipeline A lọc sớm 90% bản ghi rồi tổng hợp theo vài chục khóa; pipeline B phải join nhiều-nhiều, giữ hàng triệu nhóm trong state và gửi dữ liệu sang một vùng mạng khác. Dù cùng số byte đầu vào, chi phí CPU, bộ nhớ, I/O và truyền dữ liệu của B có thể lớn hơn nhiều lần.

Bài học thuộc chương **Quan sát và vận hành** nhằm trả lời ba câu hỏi:

1. **Dữ liệu thực tế lớn và phức tạp đến mức nào?** Phân biệt byte đầu vào, bản ghi, cardinality khóa, hệ số nở sau join, kích thước state và lượng dữ liệu cần truyền.
2. **Mỗi đơn vị dữ liệu tiêu tốn bao nhiêu tài nguyên và tiền vận hành?** Đo CPU, RAM, storage, I/O, network, dịch vụ phụ thuộc; chuẩn hóa thành chi phí trên GB hoặc triệu bản ghi.
3. **Chi phí thay đổi ra sao khi tải, SLA và cách triển khai thay đổi?** Kiểm tra batch/streaming, autoscaling, peak, retry, replay, retention và độ trễ.

Mục tiêu không phải tìm con số “giá mỗi GB” chung cho mọi hệ thống. Mục tiêu là tạo được **mô hình có đơn vị đúng, số liệu đo được, giả định minh bạch và khả năng kiểm chứng** trước khi tối ưu hoặc mở rộng.

## 2. Đặt ranh giới tính chi phí trước khi đo

Một đơn vị công việc đi qua nhiều bước:

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Read / Decode"]
    B --> C["Normalize / Filter"]
    C --> D["Transform / Join"]
    D --> E["Group / Aggregate"]
    E --> F["Write / Commit"]
    F --> G["Kết quả khả dụng"]
    D --> H["Intermediate / Shuffle"]
    H --> E
    E --> I["State / Checkpoint"]
    I --> E
```

Chi phí phát sinh ở cả đường chính lẫn các nhánh lưu tạm, trao đổi dữ liệu và phục hồi. Có thể chia ranh giới:

| Phạm vi | Thành phần | Khi nào cần tính? |
| --- | --- | --- |
| **Chỉ xử lý** | CPU và RAM của worker, runtime JVM, tài nguyên container | So sánh thuật toán hoặc cấu hình thực thi. |
| **Pipeline hoàn chỉnh** | Worker, queue/broker, storage trung gian, state, checkpoint, network, sink | Đánh giá chi phí thật để tạo kết quả dữ liệu. |
| **Toàn vòng đời dữ liệu** | Pipeline, lưu trữ lâu dài, truy vấn downstream, logging, backup, retention, vận hành | Xây dựng ngân sách và quyết định kiến trúc. |

Nếu chỉ đo worker CPU mà bỏ phí database, Kafka, object storage, egress hoặc kho log, kết quả chỉ là **chi phí tính toán cục bộ**. Hãy ghi tên ranh giới trong báo cáo, ví dụ `compute_cost_per_GB` khác với `end_to_end_cost_per_GB`.

Cũng cần thống nhất giai đoạn tính chi phí: theo lần chạy batch, theo giờ streaming, theo ngày, theo tháng hoặc theo một đợt backfill. Một job batch 20 phút và một dịch vụ streaming chạy 24 giờ có mô hình thanh toán khác nhau dù xử lý số GB tương đương.

## 3. Định nghĩa khối lượng dữ liệu cho nhất quán

“Xử lý 1 GB” có thể mang ít nhất năm nghĩa:

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Raw input bytes** | Số byte thực tế đọc từ nguồn, có thể đang nén | File 1 GB truyền từ object storage. |
| **Decoded/logical bytes** | Kích thước dữ liệu sau giải nén hoặc chuyển format | 1 GB Parquet có thể thành nhiều GB đối tượng trung gian trong JVM. |
| **Processed bytes** | Tổng byte đi qua các công đoạn, có thể tính nhiều lần do join/retry | Một bản ghi được quét ba lượt có thể làm I/O tăng. |
| **Output bytes** | Dữ liệu kết quả ghi vào sink | Sau lọc và tổng hợp có thể chỉ còn vài MB. |
| **Stored bytes** | Dung lượng lưu giữ theo thời gian, gồm state, index, bản sao, checkpoint, retention | Snapshot, partition replica và metadata phát sinh thêm. |

Dùng đơn vị rõ ràng:

- **GB** (decimal) = 1.000.000.000 byte; **TB** = 1.000 GB.
- **GiB** (binary) = 1.073.741.824 byte; **TiB** = 1.024 GiB.
- **GB-tháng** là dung lượng lưu trung bình theo thời gian; khác với GB đọc hoặc GB ghi.
- **Record/s** và **MB/s** là tốc độ; không thay thế được nhau khi kích thước record biến động.

Nếu giá nhà cung cấp ghi theo GB còn bộ đo dùng GiB, phải chuyển đổi trước khi nhân giá. Ví dụ 100 GiB ≈ 107,37 GB. Tỷ lệ nén cũng cần nói theo hướng nào: nếu đầu vào 100 GB, đầu ra 25 GB thì `output/input = 0,25`; không gọi đó là “giảm 25%” vì thực tế giảm 75%.

### Định nghĩa mẫu số cho cost/GB

Một pipeline có lọc và tổng hợp nên dùng `raw_source_GB` hoặc `accepted_logical_GB` làm mẫu số theo câu hỏi kinh doanh. Không đổi mẫu số giữa hai phiên bản chỉ để con số đẹp hơn.

```text
cost_per_input_GB  = total_attributed_cost / source_input_GB
cost_per_million   = total_attributed_cost / (accepted_records / 1_000_000)
storage_GB_month   = trung bình dung lượng lưu trong tháng (GB)
```

Nếu batch không nhận được bản ghi nào, `cost_per_GB` là **không xác định** chứ không phải 0; vẫn phải báo chi phí cố định của job hoặc cluster và tình trạng không có dữ liệu.

## 4. Profiling dữ liệu thực tế trước khi dự toán

Cần thu thập phân bố, không chỉ tổng số byte. Với bước `normalize`, `filter`, `transform`, `groupingBy`, `join` và `aggregate`, những chỉ số sau ảnh hưởng lớn tới tài nguyên:

| Thuộc tính đầu vào | Vì sao ảnh hưởng tới chi phí? |
| --- | --- |
| Số byte và số record | Tạo khối lượng đọc, parse, ghi và thông lượng cần phục vụ. |
| Trung bình, p95, p99 kích thước record | Payload cực lớn làm tăng heap, batch memory và network tail. |
| Tỷ lệ lọc/reject/null/sai schema | Quyết định số bản ghi đi tiếp; dữ liệu lỗi vẫn tiêu tốn parse, log, DLQ. |
| Số khóa phân biệt | `groupingBy` và stateful aggregation cần lưu map/state theo cardinality. |
| Phân bố khóa/hot key | Một partition quá tải dù CPU trung bình toàn cụm còn thấp. |
| Cardinality và fan-out của join | Join 1:N hoặc N:M có thể nhân số dòng trung gian. |
| Cửa sổ thời gian và retention | Window lớn, late-event allowance và TTL làm tăng state/checkpoint. |
| Tỷ lệ retry, replay và duplicate | Làm tăng tổng byte/record phải xử lý dù sản lượng hữu ích không tăng. |
| Tỷ lệ nén, format, encoding | Gây khác biệt giữa I/O, CPU giải nén và dung lượng lưu. |
| Burst, đỉnh theo giờ/ngày | Quyết định công suất phải dự phòng để giữ SLA hoặc chịu tải N-1. |

Một bộ mẫu đo cần bao gồm giờ thấp điểm, giờ cao điểm, ngày có backfill, payload lớn, sự kiện trễ, khóa nóng và tỷ lệ lỗi thực tế. Nếu chỉ lấy 100 dòng đầu tiên của một file đã sắp xếp, rất dễ đánh giá sai phân bố khóa hoặc record size.

Cần gắn profile dữ liệu với `dataset_version`, `schema_version`, khoảng thời gian lấy mẫu, số record, số byte, nguồn, vị trí lưu, thời gian chạy và commit build. Giữ dữ liệu nhạy cảm ở dạng tổng hợp hoặc đã ẩn danh; không thu thập payload người dùng chỉ để tối ưu chi phí.

## 5. Định lượng tài nguyên theo từng công đoạn

Mỗi công đoạn có chi phí đặc trưng:

| Công đoạn | Metric tài nguyên quan trọng | Trường hợp làm chi phí tăng |
| --- | --- | --- |
| **Read/decode** | Byte đọc, request I/O, CPU parse/decompress, lỗi format | Nhiều file nhỏ, codec chậm, mở kết nối liên tục. |
| **Normalize** | CPU-seconds, allocation bytes, record/s | Regex nặng, biến đổi chuỗi nhiều lần, tạo object không cần thiết. |
| **Filter** | Tỷ lệ bản ghi giữ lại, CPU/record, output bytes | Lọc muộn sau khi đã join hoặc chuyển mạng. |
| **Transform/map** | CPU/record, cấp phát, serialized size | Object graph lớn, reflection, parse lặp. |
| **Join** | Fan-out, shuffle/network bytes, DB lookup, cache hit, state size | Thiếu index, join 1:N, cross-partition shuffle. |
| **Group/aggregate** | Số nhóm, heap/state, spill bytes, CPU-seconds | High cardinality, state không TTL, key nóng. |
| **Sink/commit** | Write bytes, request/transaction, batch size, retry, replication | Ghi từng dòng, index cập nhật nhiều, quota/429. |
| **State/checkpoint** | Snapshot bytes, checkpoint interval/duration, restore I/O | Full snapshot dày, nhiều phiên bản, retention dài. |
| **Observability** | Log/trace/metric ingestion bytes, lưu trữ, cardinality | Log từng event, nhãn chứa eventId/customerId. |

**Cẩn thận cộng dồn:** Nếu `stage_read_bytes` và `stage_join_bytes` đều tính cùng một byte đã đi qua hai bước, không được cộng lại rồi gọi là “source input bytes”. Có thể cộng để đo **tổng byte công đoạn xử lý/di chuyển**, nhưng phải dùng tên riêng và giải thích rõ cơ chế đếm.

Giá trị `CPU utilization = 50%` chưa đủ tính CPU-hours nếu không biết số core được cấp và khoảng thời gian. Bộ nhớ cũng vậy: heap hiện tại 2 GB không trực tiếp cho biết hóa đơn nếu nhà cung cấp tính theo container 4 GiB được cấp trong 24 giờ.

## 6. Xây dựng mô hình chi phí có đơn vị đúng

Một mô hình ước lượng chi phí trong một khoảng `T`:

```text
C_total = C_compute
        + C_memory
        + C_storage
        + C_io
        + C_network
        + C_broker_or_database
        + C_observability
        + C_other

C_compute = billable_vCPU_hours × price_per_vCPU_hour
C_memory  = billable_GB_hours × price_per_GB_hour
C_storage = average_stored_GB × price_per_GB_month × (T / 1 tháng)
C_network = billable_egress_GB × price_per_egress_GB
```

Đây là biểu thức tổng quát. **Không phải nhà cung cấp nào cũng có mọi dòng phí độc lập.** Một VM có giá trọn gói đã gồm CPU và RAM; nếu đã tính phí VM-hours thì không cộng riêng vCPU-hours và RAM-hours lần nữa. Có dịch vụ tính theo worker-hour, task-hour, request, read/write unit, shard-hour, throughput tier, provisioned capacity, minimum billable duration hoặc phí cố định.

Phân loại các khoản:

- **Chi phí cố định trong khoảng đo:** cluster chạy rảnh, license, base instance, khả năng dự phòng.
- **Chi phí biến đổi theo tải:** I/O request, bytes scan, egress, read/write units, lượng log, compute tự scale theo workload.
- **Chi phí lưu giữ theo thời gian:** state, checkpoint, backup, object, index và nhiều bản sao dữ liệu.
- **Chi phí vận hành gián tiếp:** quan sát, cảnh báo, hỗ trợ, quản trị, phát triển và sự cố nếu phạm vi phân tích yêu cầu.

Dùng **đơn giá thực tại khu vực, hạng dịch vụ và kỳ thanh toán đang áp dụng** khi tính ngân sách thật. Quy đổi tiền tệ, mức miễn phí, commit discount, reserved capacity, autoscale billing, thuế và chiết khấu phải được ghi rõ trong mô hình, tránh nhầm ước tính với invoice.

### Chi phí cấp phát so với mức tiêu thụ thực

```text
Allocated/billable resources != measured resource usage
```

Ví dụ một container được cấp 4 vCPU và 8 GiB RAM trong 2 giờ nhưng CPU thực dùng trung bình 20%. Dịch vụ tính theo resource allocation có thể tính 8 vCPU-giờ và 16 GiB-giờ dù CPU dùng thực tương đương khoảng 1,6 core-hour. Metric CPU thật giúp chỉ ra dư địa tối ưu, nhưng không tự làm giảm hóa đơn nếu không giảm tài nguyên được cấp.

## 7. Ví dụ tính ngân sách theo GB/tháng

**Tình huống giả định**, không phải đơn giá thị trường: mỗi ngày pipeline xử lý **200 GB đầu vào**, tạo **60 GB kết quả**. Hệ thống hoạt động 30 ngày/tháng; vùng staging giữ dữ liệu đầu vào 7 ngày; vùng kết quả giữ 30 ngày. Dịch vụ compute tính theo worker-hour; chỉ 30% output được gửi qua tuyến mạng có tính phí egress.

| Dữ liệu/giả định | Giá trị |
| --- | ---: |
| Input | 200 GB/ngày × 30 = **6.000 GB/tháng** |
| Output | 60 GB/ngày × 30 = 1.800 GB/tháng |
| Compute | 4 worker × 3 giờ/ngày × 30 ngày |
| Giá compute giả định | 0,15 USD/worker-giờ |
| Storage staging ổn định | 200 GB/ngày × 7 ngày = 1.400 GB |
| Storage output ổn định | 60 GB/ngày × 30 ngày = 1.800 GB |
| Giá lưu trữ giả định | 0,02 USD/GB-tháng |
| Egress tính phí | 60 GB/ngày × 30 × 30% = 540 GB |
| Giá egress giả định | 0,09 USD/GB |
| Observability | 12 USD/tháng |

Giả sử hệ thống đã ở trạng thái **ổn định với đủ dữ liệu trong retention**, không có bản sao khác, tiering, read/write request, database/broker, thuế hoặc phí tối thiểu. Tính:

```text
Compute       = 4 × 3 × 30 × 0,15 = 54,00 USD
Storage       = (1.400 + 1.800) × 0,02 = 64,00 USD
Egress        = 540 × 0,09 = 48,60 USD
Observability = 12,00 USD
---------------------------------------
Tổng          = 178,60 USD / tháng

Chi phí / GB input = 178,60 / 6.000
                    ≈ 0,02977 USD/GB
Chi phí / TB input = 178,60 / 6
                    ≈ 29,77 USD/TB  (TB hệ decimal)
```

Đây là **ước lượng từng phần**, hữu ích để học cách gắn đơn vị và so sánh kịch bản. Nếu kho kết quả giữ 30 ngày và dữ liệu vừa mới bắt đầu phát sinh, dung lượng trung bình tháng đầu thấp hơn trạng thái ổn định. Nếu input hoặc output bị sao lưu thêm hai bản, phí lưu trữ có thể cao hơn. Nếu broker, DB hoặc object storage tính phí request, số này chưa đủ phản ánh toàn bộ chi phí.

Điều quan trọng nhất: báo cáo phải nói rõ **đã tính những gì, chưa tính những gì, đơn giá nào và retention ở trạng thái nào**.

## 8. Ví dụ thay đổi tải: chi phí không luôn tăng tuyến tính

Dữ liệu đầu vào tăng gấp đôi từ 200 lên 400 GB/ngày không có nghĩa tất cả dòng phí sẽ tăng chính xác gấp đôi.

| Khoản phí | Khả năng thay đổi | Vì sao? |
| --- | --- | --- |
| Input read / requests | Có thể gần gấp đôi hoặc tăng khác tỷ lệ | File nhỏ nhiều hơn, request overhead và codec. |
| CPU xử lý | Phụ thuộc bản ghi, schema, thuật toán và cache | Parse tuyến tính, sort/join/group có thể tăng nhanh hơn. |
| State/heap | Có thể tăng không tuyến tính | Cardinality khóa, window và hot key thay đổi. |
| Compute đã cấp phát | Có thể giữ nguyên rồi nhảy bậc | Worker tier/autoscaling thường tăng theo nấc. |
| Storage staging | Gần tỷ lệ input × retention nếu chính sách giữ nguyên | Nén, dedup và sao chép có thể thay đổi. |
| Output/egress | Phụ thuộc tỷ lệ lọc và aggregation | Input tăng nhưng output có thể gần như giữ nguyên. |
| Database/broker | Có thể chạm quota, cần tăng tier | Connection, IOPS, partition, read/write unit. |
| Logging/observability | Tăng theo số event/trace được ghi | Sampling và retention quyết định nhiều. |

Giả sử dữ liệu mới có 90% record trùng khóa, phép aggregation có thể nén thành ít nhóm nhưng lại xuất hiện **hot key** làm một partition nghẽn. Ngược lại, dữ liệu mới có 10 lần số khóa phân biệt có thể làm memory/state và checkpoint tăng mạnh mặc dù byte input chỉ tăng 20%.

Do đó phải đo **nhiều mức tải và nhiều phân bố dữ liệu**, không ngoại suy một con số `USD/GB` từ một file nhỏ cho mọi mức tải.

## 9. Batch và streaming có cấu trúc chi phí khác nhau

Batch có thể chạy tập trung vào một khoảng thời gian rồi tắt worker. Streaming thường giữ worker và state chạy liên tục để đạt độ trễ thấp.

Ví dụ giả định cùng giá 0,15 USD/worker-giờ:

| Cấu hình minh họa | Thời gian được tính tiền | Chi phí compute 30 ngày |
| --- | --- | ---: |
| Batch: 4 worker × 3 giờ/ngày | 360 worker-giờ | 54 USD |
| Streaming: 2 worker × 24 giờ/ngày | 1.440 worker-giờ | 216 USD |

**Không kết luận batch luôn rẻ hơn bốn lần:** bảng mới tính compute, chưa chứng minh hai hệ thống cùng xử lý đủ dữ liệu, cùng SLA, cùng lượng state, cùng lỗi/retry hoặc cùng mức tải đỉnh. Streaming có thể tránh quét lại toàn bộ dữ liệu, phát kết quả nhanh, giảm batch staging và tận dụng cập nhật tăng dần. Batch có thể thêm chi phí scheduler, startup, checkpoint, cold cache hoặc trì hoãn kết quả.

Cần so sánh với **cùng tập dữ liệu hữu ích và cùng tiêu chuẩn chất lượng**:

- Thời gian dữ liệu được phép cũ (data freshness/SLO) và deadline batch.
- Kết quả sau chuẩn hóa, lọc, join, group và tổng hợp có tương đương không.
- Tài nguyên nền khi hệ thống rảnh, khối lượng tính toán lặp, số lần quét và kích thước state.
- Chi phí xử lý replay, late event, schema evolution và khôi phục khi lỗi.
- Phí broker, database, checkpoint, object storage, egress và giám sát.

Nếu yêu cầu trả kết quả trong 2 giây, giải pháp batch chạy mỗi đêm không đáp ứng mục tiêu dù có `cost_per_GB` thấp. Tối ưu chi phí chỉ có giá trị trong **tập phương án đáp ứng ràng buộc nghiệp vụ**.

## 10. Bộ nhớ, Java Collections, Stream API và state

Đối với Java, kích thước file không tương đương với bộ nhớ cần thiết. Một bản ghi nén 100 byte có thể chuyển thành nhiều đối tượng gồm `String`, `List`, `Map.Entry` và metadata. `Collectors.groupingBy` có thể giữ rất nhiều nhóm; `Collectors.toList()` có thể giữ toàn bộ intermediate result.

Các lỗi thiết kế thường làm chi phí tăng:

1. Đọc toàn bộ file thành `List`, lọc sau đó mới join, khiến RAM dùng theo kích thước input.
2. Join bằng vòng lặp lồng nhau dẫn tới nhiều phép so sánh khi dữ liệu lớn; phù hợp hơn có thể là xây index/hash map cho phía nhỏ hoặc đẩy join tới engine/storage có thuật toán thích hợp.
3. `parallelStream()` tạo nhiều tác vụ và cấp phát, tranh chấp memory/CPU, nhưng không chắc nhanh hơn khi join có I/O chặn, dữ liệu nhỏ hoặc collector không thích hợp.
4. Tạo nhiều intermediate collections từ `map().toList()`, `filter().toList()`, `groupingBy()`; có thể tăng peak heap và GC pause.
5. Giữ state streaming không TTL hoặc checkpoint quá dày, khiến lưu trữ và thời gian restore tăng theo số khóa.

Ví dụ xử lý chuỗi lớn:

```java
// Mỗi lần toList() tạo một collection trung gian.
var normalized = records.stream().map(this::normalize).toList();
var valid = normalized.stream().filter(this::isValid).toList();
var totals = valid.stream()
        .collect(Collectors.groupingBy(
                Record::region,
                Collectors.summingLong(Record::amountCents)));
```

Tùy định nghĩa phép biến đổi và tính an toàn side effect, có thể gộp các thao tác:

```java
var totals = records.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
                Record::region,
                Collectors.summingLong(Record::amountCents)));
```

Cách sau có thể giảm intermediate list, nhưng **không xóa bỏ nhu cầu lưu nhóm** trong collector. `records` vẫn đang là collection có sẵn trong RAM; nếu nguồn rất lớn, nên xem xét đọc theo lô, streaming reader, aggregation tăng dần hoặc engine phân tán. Không coi gộp stream là tối ưu mặc định trước khi đo.

Khi ước lượng memory cần theo dõi peak resident set (RSS), heap used, GC, off-heap/direct buffer, retained state và giới hạn container. Giá RAM có thể tính theo **memory được cấp × thời gian**, nên giảm peak đủ để hạ size container mới có thể giảm hóa đơn.

## 11. Ví dụ Java 17: đo input bytes, CPU và kết quả xử lý

Chương trình minh họa sau đọc một file UTF-8 dạng `region,amountCents`; mỗi dòng dữ liệu hợp lệ có vùng và số tiền không âm. Nó nhóm tổng tiền theo vùng bằng `HashMap`, đếm input/accepted/rejected, đo wall time và CPU time của **thread hiện tại** (nếu JVM cho phép), đồng thời lấy hai snapshot heap.

Mã được thiết kế để **quan sát một lần chạy**, không tự tính giá tiền. Các giá trị giá thuê CPU, RAM hoặc instance chỉ có thể ghép sau khi biết billing thực tế.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class ResourceCostProbe {
    private static long usedHeap() {
        Runtime runtime = Runtime.getRuntime();
        return runtime.totalMemory() - runtime.freeMemory();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java ResourceCostProbe <csv-file>");
        }

        Path input = Path.of(args[0]);
        long sourceBytes = Files.size(input);
        long inputRows = 0;
        long acceptedRows = 0;
        long rejectedRows = 0;
        Map<String, Long> totals = new HashMap<>();

        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        boolean canMeasureCpu = mx.isCurrentThreadCpuTimeSupported()
                && mx.isThreadCpuTimeEnabled();
        long startCpu = canMeasureCpu ? mx.getCurrentThreadCpuTime() : -1;
        long heapBefore = usedHeap();
        long startWall = System.nanoTime();

        try (BufferedReader reader =
                     Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                inputRows++;
                String[] cells = line.split(",", -1);
                if (cells.length != 2 || cells[0].isBlank()) {
                    rejectedRows++;
                    continue;
                }

                try {
                    String region = cells[0].strip();
                    long cents = Long.parseLong(cells[1].strip());
                    if (cents < 0) {
                        rejectedRows++;
                        continue;
                    }
                    totals.merge(region, cents, Math::addExact);
                    acceptedRows++;
                } catch (NumberFormatException ex) {
                    rejectedRows++;
                }
            }
        }

        long elapsedNanos = System.nanoTime() - startWall;
        long elapsedCpu = canMeasureCpu
                ? mx.getCurrentThreadCpuTime() - startCpu : -1;
        long heapAfter = usedHeap();
        double wallSeconds = elapsedNanos / 1_000_000_000.0;

        System.out.printf(Locale.ROOT,
                "input_bytes=%d input_rows=%d accepted=%d rejected=%d%n",
                sourceBytes, inputRows, acceptedRows, rejectedRows);
        System.out.printf(Locale.ROOT,
                "groups=%d elapsed_seconds=%.6f throughput_rows_per_sec=%.2f%n",
                totals.size(), wallSeconds,
                wallSeconds > 0 ? inputRows / wallSeconds : Double.NaN);
        System.out.printf(Locale.ROOT,
                "cpu_seconds=%s heap_before_bytes=%d heap_after_bytes=%d%n",
                elapsedCpu >= 0
                        ? String.format(Locale.ROOT, "%.6f",
                                elapsedCpu / 1_000_000_000.0) : "unsupported",
                heapBefore, heapAfter);

        // Đối soát có ý nghĩa hơn in timing đơn lẻ.
        if (inputRows != acceptedRows + rejectedRows) {
            throw new IllegalStateException("Input accounting mismatch");
        }
        System.out.println("Aggregated regions: " + totals);
    }
}
```

Ví dụ file `sample.csv`:

```csv
NORTH,100
SOUTH,200
NORTH,50
UNKNOWN,not-a-number
```

Kết quả nghiệp vụ là `NORTH=150`, `SOUTH=200`, 4 dòng đọc, 3 dòng được nhận và 1 dòng bị loại. Thời gian CPU và bộ nhớ thay đổi theo JDK, OS, máy và cách JVM tối ưu; **không** cần khớp một con số cố định.

Đoạn mã cố ý giới hạn:

- `Files.size` là dung lượng file vật lý, không phải tổng byte đối tượng sau parse; nếu file nén, quy đổi khác nữa.
- `BufferedReader.readLine` và phép cộng `totals.merge` là một lần xử lý đơn luồng; timestamp CPU chỉ đo **thread đang chạy**, không cộng CPU của các thread/worker khác. JVM có thể không bật thread CPU time.
- `heapAfter - heapBefore` là **chênh lệch hai snapshot**, không phải peak heap, allocation rate hay phí memory. Để đo peak/GC/allocations cần công cụ JVM và hạ tầng phù hợp.
- Không tính thời gian khởi động JVM, `Files.size`, output sink, logging, network, lưu trữ, broker, checkpoint hoặc chi phí hạ tầng dùng chung.
- Bộ phân tích CSV chỉ minh họa hai cột đơn giản; CSV thực tế có trường trích dẫn, delimiter đặc biệt hoặc schema phức tạp cần parser đáng tin cậy.
- `Math.addExact` cố ý báo lỗi khi tổng tiền bị overflow; không được tối ưu bằng cách bỏ kiểm tra và làm sai kết quả.

Để quy đổi sang billing thật, lấy số đo CPU/heap và **allocated resource-hours** từ process/container metrics, metadata của job và hóa đơn/resource pricing. Không nhân trực tiếp `elapsed_seconds` với giá vCPU-hour rồi giả định đó là tiền, vì số core cấp phát và mô hình thanh toán quyết định chi phí.

## 12. Chuẩn hóa kết quả đo thành chỉ số so sánh

Sau khi đã biết đúng ranh giới và mẫu dữ liệu, mỗi lần benchmark nên xuất một biên bản tương tự:

| Metric | Công thức hoặc nguồn | Ý nghĩa |
| --- | --- | --- |
| Input GB | Raw bytes đọc / 10^9 | Mẫu số cố định cho dữ liệu đầu vào. |
| Accepted records | Đếm sau validation/filter | Sản lượng hữu ích, tùy hợp đồng. |
| CPU-seconds/GB | Tổng CPU-seconds của công việc / input GB | Cường độ tính toán; không trực tiếp là phí billed. |
| Allocated vCPU-hours/GB | vCPU × giờ cấp phát / input GB | Có ích nếu dịch vụ tính tiền theo tài nguyên cấp phát. |
| Allocated GB-hours/GB | RAM cấp phát × giờ / input GB | Cường độ bộ nhớ billable. |
| Read + write GB/GB input | I/O hoặc byte ghi đọc có phân loại / input GB | Mức khuếch đại I/O; tránh trộn byte nguồn và byte trung gian. |
| Shuffle/network GB/GB | Byte thực sự truyền / input GB | Chi phí phân tán, cross-zone hoặc egress. |
| State size GB | Tổng dữ liệu state/checkpoint | Retention và khả năng restore. |
| Retry amplification | Tổng attempts công việc / attempts hữu ích | Chi phí retry; phải thống nhất đơn vị công việc. |
| Cost/GB input | Tổng chi phí gán cho job/kỳ / input GB | Unit economics theo dữ liệu. |
| Cost/million accepted | Tổng chi phí / (accepted records / 10^6) | Unit economics theo sản lượng nghiệp vụ. |
| p95/p99 latency, errors | Histogram và outcome | Ràng buộc hiệu năng và chất lượng phải đạt. |

Trong pipeline nhiều stage, nên có thêm `stage_cpu_seconds`, `stage_input_bytes`, `stage_output_bytes`, `stage_error_total`, `stage_latency_seconds`, `join_fanout_ratio` và `state_keys`. Khi so hai lần chạy, phải lưu cả profile dữ liệu: record size, tỷ lệ filter, số khóa, skew, join cardinality, late-event rate.

Một kết quả “CPU-seconds/GB thấp hơn” có thể do filter nhầm và bỏ mất dữ liệu. Luôn kiểm tra dữ liệu vàng, tổng, count, key set, duplicate, rejected, window output và reconciliation.

## 13. Retry, replay, backfill và chi phí khuếch đại

Chi phí có thể tăng mà số bản ghi hữu ích không tăng.

Ví dụ nguồn có 1.000 GB dữ liệu duy nhất, nhưng lỗi downstream khiến tổng lượng byte phải xử lý lại thành 1.200 GB trong kỳ. Nếu đo trên cùng ranh giới:

```text
Processing amplification = 1.200 / 1.000 = 1,20
Overhead xử lý thêm so với dữ liệu hữu ích = 20%
```

Tỷ lệ 20% này **chưa có nghĩa hóa đơn tăng đúng 20%**: retry có thể dùng cache, ghi log thêm, tạo kết nối mới, kích hoạt request billing, giữ worker lâu hoặc chặn phần việc khác. Cần đo riêng CPU, I/O, network, số attempt, hàng đợi và chi phí billable.

Trong streaming có trạng thái:

- Duplicate message có thể bị dedup và không ghi ra sink nhưng vẫn tốn nhận/deserialize/lookup state.
- Checkpoint thường xuyên có thể giảm lượng replay sau lỗi nhưng tăng I/O, storage, CPU và latency trong điều kiện nhất định.
- Checkpoint thưa có thể giảm overhead bình thường nhưng khiến phục hồi tốn nhiều thời gian và xử lý lại.
- Late event có thể cập nhật lại window, sinh thêm ghi sink và giữ state lâu hơn.
- Backfill có thể chạy chung cluster với realtime, gây ảnh hưởng SLO và phải tính theo ngân sách/cấp phát riêng.

Một quyết định checkpoint interval/TTL chỉ nên đưa ra sau khi đo **chi phí vận hành thường ngày + chi phí phục hồi kỳ vọng + rủi ro mất/đếm trùng dữ liệu**. Không hy sinh bảo đảm đúng dữ liệu chỉ để giảm một khoản I/O nhỏ.

## 14. Tải đỉnh và tài nguyên dự phòng làm thay đổi đơn giá hiệu dụng

Công suất phải đủ cho peak và các tình huống suy giảm được yêu cầu. Một pipeline trung bình 2 GB/giờ nhưng có đợt dồn 50 GB trong 10 phút cần xử lý khác pipeline đều 2 GB/giờ.

Có thể đo:

```text
Capacity utilization = offered_load / sustainable_capacity

Headroom (theo capacity)
    = (sustainable_capacity - expected_peak_load)
      / sustainable_capacity
```

Các giá trị phải cùng đơn vị như GB/giờ hoặc records/s, và `sustainable_capacity` phải đạt **SLO, error budget và correctness**. Nếu chỉ đạt throughput cao bằng cách bỏ record, capacity ấy không hợp lệ.

Dự phòng N-1: với 3 worker cùng năng lực chạy đều ở 60%, khi mất một worker và dồn tải hoàn hảo lên 2 worker còn lại, mỗi worker sẽ chạy gần 90%. Thực tế còn thời gian rebalance, restore state, warm-up và giới hạn sink. Do đó chi phí “worker nhàn rỗi” có thể là khoản cần thiết để giữ SLA, không mặc định là lãng phí.

Đối với autoscaling, theo dõi:

- Thời gian đo tải → quyết định scale → worker mới thật sự xử lý.
- Chi phí do instance/pod khởi động, CPU/memory trong thời gian warm-up và resource minimum.
- Năng lực mở rộng thực tế khi number of partitions hoặc hot key giới hạn parallelism.
- Hóa đơn tăng do node mới, và có chuyển bottleneck sang database/broker không.
- Giá trị của backlog/queue và thời gian phục hồi p95/p99.

Nên đánh giá **chi phí/GB trong từng mức tải**, cùng p99, tỷ lệ lỗi và backlog, thay vì chỉ so đơn giá lúc cluster không tải.

## 15. Logging, metrics và tracing cũng có chi phí

Quan sát vận hành giúp tìm bottleneck và sự cố dữ liệu, nhưng chính hệ thống đo có thể tiêu thụ đáng kể tài nguyên.

Một bộ chỉ số minh họa:

| Metric | Loại | Mục đích |
| --- | --- | --- |
| `data_processing_input_bytes_total` | Counter | Byte nguồn vào theo pipeline và source type. |
| `data_processing_output_bytes_total` | Counter | Byte đã ghi ra sau xử lý. |
| `data_processing_records_total` | Counter | Số record theo stage và outcome hữu hạn. |
| `data_processing_stage_duration_seconds` | Histogram | Độ trễ công đoạn để tìm bottleneck. |
| `data_processing_state_bytes` | Gauge | Dung lượng state hiện có. |
| `data_processing_checkpoint_bytes_total` | Counter | Byte checkpoint ghi qua thời gian. |
| `data_processing_queue_depth` | Gauge | Backpressure/tồn đọng. |
| `data_processing_billed_resource_hours` | Counter hoặc dữ liệu billing | Resource-hours có thể đối chiếu hóa đơn. |
| `data_processing_cost_estimate_usd` | Metric/bảng ước tính tách biệt | Chi phí ước lượng theo bảng giá và phân bổ. |

Các tên trên chỉ là ví dụ, cần điều chỉnh theo quy ước metric thực tế. Với Prometheus hay hệ tương tự, **không** dùng `eventId`, `orderId`, `customerId`, timestamp chính xác hoặc payload làm metric labels: cardinality tăng theo số record, gây tốn RAM, network và storage của hệ quan sát. Có thể gắn `job_type`, `stage`, `outcome`, `environment` với tập giá trị hữu hạn.

Báo cáo cost nên tách:

1. **Phí ứng dụng xử lý**: compute/resource allocation.
2. **Phí dữ liệu**: lưu, request, băng thông, sao lưu, state.
3. **Phí quan sát**: metric/log/trace ingestion, retention và query.
4. **Phần hạ tầng dùng chung**: cần nguyên tắc phân bổ minh bạch theo tenant/team/job.

Không giả định mỗi GB dữ liệu nguồn dẫn tới một số GB log cố định: thay đổi log level, sampling, stack trace lỗi hoặc dữ liệu trùng có thể làm số log tăng mạnh.

## 16. Phân bổ chi phí theo job, pipeline và nhóm sử dụng

Để ra quyết định vận hành, cần gắn chi phí với **chủ sở hữu** và **đơn vị công việc**. Gợi ý xây dựng bảng thống kê theo ngày/giờ:

| Trường | Ý nghĩa |
| --- | --- |
| `pipelineId`, `jobId`, `runId` | Định danh công việc để nối kết với metric và kết quả. |
| `environment`, `ownerTeam`, `serviceTier` | Phân bổ chi phí và ràng buộc SLA. |
| `startAt`, `endAt` | Khoảng thời gian cấp phát và xử lý. |
| `sourceInputBytes`, `acceptedRecords`, `outputBytes` | Khối lượng thực và sản lượng hữu ích. |
| `allocatedCpuHours`, `allocatedMemoryGBHours` | Resource-hours nếu mô hình billing dùng tài nguyên cấp. |
| `cpuTimeSeconds`, `peakRssBytes` | Đo hiệu suất thực, chỉ để phân tích khi không phải billing basis. |
| `storageGBMonth`, `ioRequests`, `egressGB` | Các dòng phí liên quan đến dữ liệu. |
| `retries`, `errors`, `backfillBytes` | Overhead và phân loại bất thường. |
| `pricingVersion`, `currency` | Giá nào được dùng cho ước tính; dễ đối soát. |
| `estimatedCost`, `actualAllocatedCost` | Chênh lệch mô hình và chi phí đã phân bổ từ billing. |

Khi nhiều pipeline chung một cluster, không thể nhân thời gian chạy mỗi job với toàn bộ hóa đơn cluster rồi cộng lại: sẽ đếm trùng. Cần cơ chế **allocation** dựa trên resource usage, reservation, thời gian cấp phát, hoặc quy tắc phân bổ có sự đồng thuận. Phần shared idle/baseline cần xuất hiện rõ và được phân bổ theo chính sách, thay vì biến mất khỏi báo cáo.

Thực hiện đối soát định kỳ:

```text
Hóa đơn thực tế
  ≈ chi phí đã phân bổ cho các pipeline
    + chi phí dùng chung chưa phân bổ
    + phí khác/tax/adjustments
```

Sai lệch lớn có thể đến từ giá vùng, reservation, thời gian tối thiểu, truy cập liên vùng, bản sao storage, egress, query, log retention hoặc metric thiếu dữ liệu. Luôn hiển thị chênh lệch để cải thiện mô hình.

## 17. Thiết kế thí nghiệm tối ưu chi phí có kiểm chứng

Quy trình nên có những bước có thể lặp lại:

1. **Chụp baseline:** cùng commit, JDK, framework/connector, cấu hình JVM/GC, instance/container, resource requests/limits, khối lượng và cấu trúc dữ liệu.
2. **Chốt kỳ đo:** ví dụ một ngày bình thường + một cửa sổ peak + một lần backfill. Ghi giai đoạn warm-up, trạng thái cache và thời gian chạy.
3. **Đo dữ liệu đầu vào:** GB, records, schema, cardinality, skew, join fan-out, late event, duplicate và tỷ lệ filter.
4. **Đo tài nguyên và hóa đơn:** allocated/billable worker-hours, CPU time, peak RSS, state/checkpoint, storage, I/O, network, broker/DB, observability.
5. **Đối soát kết quả:** count, tổng, key set, phiên bản, window, replay và số record reject theo hợp đồng.
6. **Thử một thay đổi có kiểm soát:** lọc sớm, giảm intermediate list, tăng batch size, sửa join index, đổi partitioning, tối ưu serializer hoặc retention.
7. **Chạy lại cùng dataset và profile:** so cost/GB, p95/p99, throughput, error và freshness; thêm tải đỉnh khi thay đổi concurrency/state.
8. **Dự đoán tác động tài chính:** quy đổi tiết kiệm theo khối lượng tháng, kiểm tra tier và chi phí cố định; rồi đối soát invoice sau khi áp dụng.

### Ví dụ giả định về tối ưu lọc sớm

Hai biến thể đều đọc 100 GB dữ liệu. Biến thể A chuyển toàn bộ dữ liệu sang remote join rồi mới lọc; biến thể B lọc 80% record **trước** khi chuyển mạng, nếu phép lọc có thể thực hiện an toàn theo hợp đồng.

Nếu giá trị byte giảm tương ứng, dữ liệu đi qua join/network có thể giảm từ 100 GB xuống khoảng 20 GB. Nhưng **không mặc định tổng chi phí giảm 80%**: vẫn phải đọc 100 GB nguồn; CPU filter còn tồn tại; fixed worker, DB tier và storage có thể chưa giảm. Cần đo thực tế network bytes, join requests, CPU, kết quả nghiệp vụ và billable charges trước khi kết luận.

## 18. Phép thử tình huống: phân bổ và chọn tối ưu

Một pipeline batch xử lý **500 GB input/ngày** trong 30 ngày. Sau lọc còn 200 GB/ngày; một phép join làm trung gian tăng lên 300 GB/ngày; kết quả aggregate 20 GB/ngày. Có hai phương án:

- **Phương án A:** 8 worker × 2 giờ/ngày, giá giả định 0,20 USD/worker-hour; lưu kết quả 30 ngày với giá 0,025 USD/GB-tháng.
- **Phương án B:** 4 worker × 3 giờ/ngày, cùng giá; các phần khác như nhau. Theo benchmark, cả hai đều tạo output đúng và đạt deadline batch.

Bỏ qua phí chung và phí đầu vào, và giả định kho kết quả đã ở trạng thái ổn định 30 ngày:

```text
Input/tháng = 500 × 30 = 15.000 GB = 15 TB
Output stored = 20 × 30 = 600 GB

Compute A = 8 × 2 × 30 × 0,20 = 96 USD/tháng
Compute B = 4 × 3 × 30 × 0,20 = 72 USD/tháng
Storage output = 600 × 0,025 = 15 USD/tháng

Partial cost A = 111 USD/tháng
Partial cost B =  87 USD/tháng

Partial cost/input TB A = 111 / 15 = 7,40 USD/TB
Partial cost/input TB B =  87 / 15 = 5,80 USD/TB
```

Nếu các tài nguyên và phí khác tương đương, B tiết kiệm 24 USD/tháng trong phạm vi phép tính. Nhưng nếu B không thể hoàn thành job trước deadline khi tải gấp đôi hoặc khi một worker bị lỗi, quyết định cần xem lại.

**Câu hỏi thực hành:**

1. Vì sao không được lấy 300 GB sau join làm input mẫu số của `cost_per_input_GB`?
2. Nếu kết quả lưu thêm 2 bản sao, chi phí storage trong mô hình đổi thế nào?
3. Nếu phương án B tạo thêm 100 GB/ngày egress do remote join, giá giả định 0,09 USD/GB, chi phí tăng thêm theo tháng là bao nhiêu?
4. Nếu 10% record phải retry, chi phí compute chắc chắn tăng 10% không?
5. Khi chạy streaming thay batch, những khoản phí và SLO nào phải đo lại?
6. Nếu p99 sink tăng, duplicate không bị phát hiện và output tổng hợp sai, có được chấp nhận B do phí thấp hơn không?

**Đối chiếu:** Sau join, 300 GB là dữ liệu trung gian, không phải source input. Nếu lưu 3 bản tổng cộng (bản chính + 2 bản sao) và giá/retention ngang nhau, chi phí lưu output trong ví dụ tăng từ 15 lên 45 USD/tháng. Egress tăng thêm 100 × 30 × 0,09 = **270 USD/tháng**, lớn hơn phần tiết kiệm compute. Retry tăng số attempt nhưng tác động tiền phụ thuộc tài nguyên cấp phát, thời gian, tier và I/O. Việc làm sai dữ liệu hoặc vi phạm deadline khiến phương án không đáp ứng yêu cầu bất kể giá thấp.

## 19. Checklist dành cho vận hành và báo cáo ngân sách

Trước khi dùng một phép đo để ra quyết định triển khai, xác minh:

- [ ] Ranh giới cost đầy đủ: compute, RAM, storage, I/O, network, broker/DB, log/metric/trace và phí dùng chung được ghi rõ.
- [ ] Đã thống nhất GB/TB với GiB/TiB, thời gian tính phí, retention và kỳ đối soát.
- [ ] Input GB, decoded bytes, stage bytes, output bytes, stored GB không bị trộn hoặc cộng trùng.
- [ ] Workload có tỷ lệ filter, kích thước record, distinct keys, skew, fan-out join, state và late/duplicate.
- [ ] Đã đo cả mức tải thường, peak, burst, backfill/replay và trường hợp N-1 khi có yêu cầu.
- [ ] Resource allocation/billing basis khác usage metrics được thể hiện minh bạch.
- [ ] Có metric về CPU, GC, heap, off-heap, state, checkpoint, network, storage, queue và sink.
- [ ] Có `jobId`/`pipelineId` cùng `pricingVersion`, owner, currency và quy tắc phân bổ chi phí dùng chung.
- [ ] Đã đối soát correctness: số record, tổng, khóa, join/window/duplicate, rejected, output commit.
- [ ] Đã so cost/GB và cost/million với p95/p99, throughput, error, freshness cùng điều kiện chạy.
- [ ] Đã phân biệt ước lượng giá với invoice và ghi rõ các dòng phí chưa đo được.
- [ ] Có kế hoạch giám sát biến động chi phí sau triển khai và phương án rollback khi chất lượng giảm.

## 20. Ghi nhớ

**Đánh giá chi phí tài nguyên theo khối lượng dữ liệu thực tế** là nối ba nguồn thông tin: **profile dữ liệu thật**, **tài nguyên và phí phát sinh trên toàn pipeline**, **kết quả nghiệp vụ cùng SLO cần đạt**. Với **DATA_PROCESSING**, cùng một GB input có thể dẫn đến lượng CPU, heap, state, shuffle, storage và egress khác nhau do cách chuẩn hóa, lọc, join, grouping, window và retry. Đo đúng ranh giới, đơn vị và kỳ tính phí; chuẩn hóa về cost/GB hoặc cost/triệu bản ghi; xác minh dữ liệu không bị bỏ hoặc tính sai; rồi mới đánh giá liệu thay đổi thực sự tiết kiệm được tiền ở hóa đơn và vẫn đủ năng lực khi tải tăng.
