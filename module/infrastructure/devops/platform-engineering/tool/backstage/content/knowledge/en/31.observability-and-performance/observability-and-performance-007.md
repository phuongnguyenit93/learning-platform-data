# Điều chỉnh batch, lịch đồng bộ và giới hạn song song theo điểm nghẽn

## 1. Mục tiêu và bối cảnh

Backstage tập hợp dữ liệu từ nhiều nguồn để tạo Software Catalog, tài liệu TechDocs, kết quả tìm kiếm và trải nghiệm plugin. Một portal có thể đồng bộ hàng nghìn repository, service, team và tài liệu. Khi số lượng entity hoặc nguồn tích hợp tăng, việc đồng bộ quá thường xuyên, xử lý batch quá lớn hoặc chạy quá nhiều tác vụ cùng lúc có thể làm database, API bên ngoài và backend Backstage quá tải.

Bài học này thuộc module **DEVOPS_BACKSTAGE**. Module hướng dẫn xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

Sau bài học, bạn có thể:

- Thu thập metric về thời gian đồng bộ, backlog, tỷ lệ lỗi và tài nguyên để xác định điểm nghẽn.
- Chọn batch size theo kích thước dữ liệu, thời gian xử lý và giới hạn bộ nhớ.
- Điều chỉnh tần suất, timeout và thời điểm chạy của các tác vụ đồng bộ.
- Giới hạn concurrency theo sức chịu tải của API, database và worker.
- Dùng backpressure, checkpoint, retry có backoff và idempotency để xử lý tải ổn định.
- Tách bottleneck của provider ingestion, Catalog processing, TechDocs và search indexing.
- Kiểm chứng thay đổi bằng SLO, dashboard và thử nghiệm tải có kiểm soát.

Nguyên tắc xuyên suốt: **đo trước, thay đổi một giới hạn mỗi lần, rồi xác minh bằng số liệu**. Tăng batch size hoặc concurrency không mặc nhiên làm hệ thống nhanh hơn; nếu tài nguyên phía sau đã bão hòa, nó chỉ làm hàng đợi và độ trễ tăng.

## 2. Hiểu các luồng công việc trong Backstage

Trước khi tối ưu, cần biết tác vụ nào đang tiêu thụ tài nguyên. Các workload thường gặp gồm:

| Workload | Công việc | Điểm nghẽn có thể gặp |
|---|---|---|
| Entity provider / source sync | Lấy component, API, User, Group từ Git, SCM hoặc directory service | API quota, pagination, network, provider worker |
| Catalog processing | Validate entity, chạy processor, tạo relation và stitch entity | CPU, database, processor chậm, số lượng entity |
| TechDocs | Đọc source, build tài liệu, lưu output | CPU/RAM, build tool, storage, Git fetch |
| Search indexing | Thu thập dữ liệu và cập nhật search index | Backend search, bulk indexing, queue |
| Plugin background task | Đồng bộ dữ liệu từ CI, cloud, observability hoặc ticket system | API rate limit, database pool, task concurrency |
| Portal request | Catalog API, search và plugin API phục vụ người dùng | Request burst, query chậm, connection pool |

Provider ingestion và Catalog processing là hai giai đoạn khác nhau. Provider lấy dữ liệu từ nguồn và đưa entity mutation vào Catalog; Catalog tiếp tục xử lý entity, kiểm tra và cập nhật quan hệ. Provider chạy nhanh hơn không có nghĩa entity sẽ xuất hiện ngay nếu Catalog processing đang tồn backlog.

Tương tự, TechDocs build không nên được tính chung với Catalog refresh. Một lần đồng bộ metadata có thể không cần build lại toàn bộ tài liệu. Search indexing cũng là workload downstream riêng, có thể chậm hơn dữ liệu Catalog.

### 2.1. Vẽ luồng trước khi điều chỉnh

~~~mermaid
flowchart LR
    A[Git / SCM / Org API] --> B[Entity Providers]
    B --> C[Provider queue / mutations]
    C --> D[Catalog processing]
    D --> E[Catalog database]
    E --> F[Search indexing]
    G[Docs source] --> H[TechDocs build workers]
    H --> I[Docs storage]
    E --> J[Backstage API]
    I --> J
    F --> J
~~~

Sơ đồ là mô hình khái niệm. Kiến trúc triển khai cụ thể có thể dùng scheduler, worker, queue và storage khác nhau tùy plugin, phiên bản Backstage và cách tổ chức hạ tầng.

## 3. Xác định điểm nghẽn bằng số liệu

Không bắt đầu bằng cách tăng concurrency hoặc giảm frequency. Trước tiên, ghi nhận trạng thái hệ thống trong một khoảng thời gian đại diện, gồm cả giờ cao điểm và thời gian sync.

### 3.1. Nhóm metric cần quan sát

| Nhóm | Metric | Dấu hiệu cần chú ý |
|---|---|---|
| Sync | Duration, last success, records scanned/changed | Một nguồn chạy lâu hoặc không hoàn tất trước lần kế tiếp |
| Queue | Queue depth, oldest item age, enqueue/dequeue rate | Backlog tăng liên tục, tuổi item tăng |
| Provider | HTTP latency, 429, 5xx, retry count, pages fetched | Bị rate limit hoặc API phản hồi chậm |
| Catalog | Entity processing latency, processing failures, refresh backlog | Provider đã xong nhưng entity cập nhật chậm |
| Database | Query p95/p99, lock wait, connection pool wait, CPU/I/O | Query chậm, pool cạn, lock kéo dài |
| Worker | Active jobs, concurrency, job duration, memory | Worker bão hòa hoặc có nhiều job chờ |
| TechDocs | Build duration, queue age, build failure, storage latency | Tài liệu chờ lâu hoặc build tiêu thụ CPU/RAM cao |
| Portal | API p95/p99, error rate, request rate | Tác vụ nền ảnh hưởng trải nghiệm người dùng |

Không phải mọi metric đều có sẵn dưới cùng tên trong mọi Backstage release. Dùng telemetry của backend, database, scheduler và plugin; bổ sung custom metric cho provider hoặc worker nếu chưa được instrument.

### 3.2. Dùng p95/p99 thay vì chỉ nhìn trung bình

Thời gian trung bình có thể che giấu một nhóm tác vụ rất chậm. Ví dụ 95% trang API trả về trong 200 ms nhưng 5% trang cuối có payload lớn mất 8 giây. Với batch sync, các trang chậm đó có thể giữ worker và connection lâu hơn dự kiến.

Theo dõi tối thiểu:
- p50: hành vi thông thường.
- p95: ngưỡng mà 95% request hoàn tất trong khoảng thời gian bằng hoặc thấp hơn.
- p99: ngưỡng mà 99% request hoàn tất trong khoảng thời gian bằng hoặc thấp hơn; phần 1% chậm nhất vẫn cần được theo dõi.

### 3.3. Phân biệt throughput và latency

- **Throughput** là số record hoặc job hoàn thành trong một đơn vị thời gian.
- **Latency** là thời gian một record/job đi từ lúc được nhận đến lúc hoàn tất.
- **Backlog** là công việc đã được nhận nhưng chưa xử lý xong.

Nếu throughput thấp nhưng CPU và database còn dư, có thể concurrency hoặc batch size đang quá thấp. Nếu throughput giảm trong lúc CPU, DB connection hoặc API quota đã bão hòa, tăng concurrency thường làm tình hình xấu hơn.

### 3.4. Dùng Little's Law để hiểu backlog

Với hệ thống ổn định, quan hệ gần đúng là:

\[
L = \lambda \times W
\]

Trong đó:
- \(L\): số công việc trung bình đang nằm trong hệ thống.
- \(\lambda\): tốc độ công việc đi vào/đi ra, tính theo item mỗi giây.
- \(W\): thời gian trung bình một item ở trong hệ thống.

Ví dụ, nếu 5 item/giây được đưa vào và một item mất trung bình 20 giây để hoàn tất, backlog trung bình xấp xỉ 100 item. Nếu tốc độ đến cao hơn tốc độ xử lý trong thời gian dài, backlog sẽ tiếp tục tăng. Tăng queue size chỉ chứa thêm công việc, không tăng năng lực xử lý.

## 4. Tìm đúng tầng đang chậm

Dùng timestamp hoặc correlation ID để nối một lần đồng bộ qua các giai đoạn.

1. **Source API:** thời gian lấy từng page, số page, HTTP status và retry.
2. **Provider:** thời gian transform dữ liệu và phát entity mutation.
3. **Catalog:** thời gian entity được xử lý, processor lỗi, relation/stitching.
4. **Database:** query, lock, pool wait và transaction.
5. **Downstream:** thời gian cập nhật search index hoặc tài liệu.
6. **Portal:** thời gian API và giao diện nhận dữ liệu mới.

Ví dụ:
- Provider hoàn tất sau 2 phút nhưng Catalog backlog tăng: tập trung vào Catalog processing/database.
- Provider mất 25 phút và nhận nhiều HTTP 429: giảm tốc độ gọi nguồn, điều chỉnh page/batch và retry.
- Catalog ổn định nhưng TechDocs queue tăng: tối ưu build worker và lịch build.
- Sync hoàn tất nhưng portal API p99 tăng: điều tra query/index/DB pool; không tiếp tục tăng concurrency của sync.

Đặt metric last-success timestamp cho từng nguồn để biết dữ liệu có đang stale hay không. Đừng chỉ nhìn trạng thái job running hoặc completed.

## 5. Điều chỉnh batch size

Batch size là số record được lấy hoặc xử lý trong một lượt. Batch quá nhỏ làm tăng overhead request, transaction và scheduling. Batch quá lớn làm tăng RAM, thời gian giữ transaction, retry cost và nguy cơ một batch lỗi khiến nhiều record phải chạy lại.

### 5.1. Chọn batch size ban đầu

Bắt đầu với batch nhỏ đã biết là an toàn, sau đó tăng từng bước trong môi trường staging có dữ liệu gần thực tế. Chọn kích thước theo:
- Kích thước trung bình và p95 của payload.
- RAM của worker.
- Thời gian xử lý mỗi record.
- Thời gian transaction và lock ở database.
- Giới hạn page size của API nguồn.
- Khả năng retry một batch khi lỗi.
- Độ trễ mà người dùng chấp nhận cho dữ liệu mới.

Không có một con số batch size phù hợp cho mọi provider. Một page 500 entity nhỏ có thể nhẹ hơn 50 entity chứa metadata lớn hoặc nhiều relation.

### 5.2. Ước lượng bộ nhớ

Ước lượng thô:

\[
Memory_{batch} \approx BatchSize \times AveragePayloadSize \times ProcessingFactor
\]

ProcessingFactor phản ánh bộ nhớ tăng thêm khi parse YAML/JSON, tạo object, validate và giữ dữ liệu trung gian. Đây chỉ là ước lượng để lập kế hoạch; phải đo RSS/heap thực tế vì object graph và runtime có overhead riêng.

Ví dụ: 200 record, payload trung bình 40 KB, hệ số xử lý 3 lần thì vùng dữ liệu ước tính khoảng 24 MB. Nhiều batch đồng thời có thể nhân mức sử dụng này lên theo concurrency.

### 5.3. Batch có checkpoint và idempotency

Với nguồn dữ liệu phân trang, lưu cursor/checkpoint sau khi batch đã xử lý thành công. Nếu job dừng giữa batch, lần chạy tiếp theo có thể tiếp tục mà không bỏ qua dữ liệu.

~~~ts
// Pseudocode: API và storage thực tế tùy provider.
for await (const page of source.readPages({ pageSize: batchSize })) {
  await processAll(page.items);
  await checkpoint.save(page.nextCursor);
}
~~~

Yêu cầu:
- processAll chỉ trả thành công khi mọi item trong batch đã được xử lý hoặc đã được ghi nhận lỗi có thể phục hồi.
- Checkpoint chỉ tiến sau khi commit thành công.
- Xử lý lại cùng một item không tạo duplicate hoặc làm sai trạng thái.
- Ghi nhận failed item để retry riêng nếu nghiệp vụ cho phép.
- Có thể pause/resume mà không mất cursor.

Nếu chỉ lưu checkpoint sau khi xử lý một phần batch, có thể bỏ sót record. Nếu checkpoint không tiến sau khi commit, retry phải an toàn nhờ idempotency.

### 5.4. Tránh transaction quá lớn

Không giữ một transaction database mở trong suốt một đợt sync hàng chục nghìn record. Chia công việc thành đơn vị commit có giới hạn, tránh lock kéo dài và cho phép hệ thống phục hồi từng phần.

### 5.5. Khi nào tăng hoặc giảm batch?

| Quan sát | Điều chỉnh thử nghiệm |
|---|---|
| Worker nhàn rỗi, mỗi batch rất nhanh, overhead request cao | Tăng batch nhẹ |
| Heap/RSS tăng mạnh hoặc GC liên tục | Giảm batch |
| DB lock wait hoặc transaction duration tăng | Giảm batch và chia commit |
| API trả payload lớn hoặc timeout | Giảm page size |
| Retry một batch gây mất nhiều thời gian | Giảm batch, ghi lỗi theo item |
| Throughput tăng mà p95 và error rate vẫn ổn định | Có thể giữ hoặc thử tăng thêm trong staging |

Đánh giá sau mỗi thay đổi bằng throughput, p95/p99, memory, DB pool và lỗi; không chọn batch size chỉ dựa trên tốc độ hoàn thành một lần chạy.

## 6. Điều chỉnh batch theo tải thực tế

Không phải mọi nguồn đều có cùng đặc tính. API SCM thường phân trang và giới hạn request; database có thể chịu batch ghi lớn nhưng không thích transaction kéo dài; TechDocs build lại tiêu thụ CPU/RAM nhiều hơn đọc metadata.

### 6.1. Tách batch fetch, transform và write

Một pipeline có thể có ba batch size khác nhau:

- **Fetch page size:** số record lấy từ nguồn trong một API request.
- **Transform batch size:** số record xử lý cùng lúc trong memory.
- **Write batch size:** số thay đổi ghi vào database hoặc queue trong một lần commit.

Không nhất thiết ba giá trị này phải bằng nhau. Ví dụ, nguồn trả về 200 record mỗi page, worker transform 40 record mỗi nhóm và ghi mutation theo lô nhỏ để tránh transaction lớn.

### 6.2. Dùng batch thích ứng có giới hạn

Nếu workload thay đổi mạnh theo kích thước payload, có thể điều chỉnh batch theo tín hiệu quan sát:
- Tăng nhẹ khi CPU, heap, DB pool và API latency còn headroom.
- Giảm khi p95 duration, lock wait, heap hoặc retry tăng.
- Đặt min/max để batch không tụt quá thấp hoặc tăng vô hạn.
- Giữ thay đổi trong phạm vi một provider trước khi áp dụng cho toàn portal.

Không điều chỉnh batch liên tục theo từng request. Dùng cửa sổ quan sát đủ dài để tránh dao động do một spike ngắn.

### 6.3. Batch không thay thế pagination

Nếu API nguồn có page token hoặc cursor, tuân thủ cơ chế pagination của API. Không tự tăng page size vượt giới hạn server. Lưu cursor ổn định và xử lý trường hợp dữ liệu nguồn thay đổi trong lúc phân trang.

## 7. Điều chỉnh lịch đồng bộ

Tần suất đồng bộ quyết định độ mới của dữ liệu và lượng tải định kỳ. Chạy quá thường xuyên gây request thừa, trong khi chạy quá thưa làm Catalog và thông tin ownership bị stale.

### 7.1. Chọn frequency theo yêu cầu freshness

Phân loại nguồn theo mức độ cần cập nhật:

| Loại dữ liệu | Ví dụ | Cách chọn lịch |
|---|---|---|
| Thay đổi thường xuyên, ảnh hưởng vận hành | Service metadata quan trọng, ownership thay đổi | Chu kỳ ngắn hơn, nhưng phải theo quota và SLA |
| Thay đổi vừa phải | Repository metadata, team membership | Chu kỳ trung bình hoặc incremental sync |
| Ít thay đổi | Tài liệu tham khảo, danh mục ổn định | Chu kỳ dài hơn |
| Tác vụ nặng | Full reconciliation, rebuild index, bulk TechDocs | Chạy ngoài giờ cao điểm hoặc theo nhu cầu |

Định nghĩa freshness objective trước khi chọn frequency. Ví dụ, nếu yêu cầu dữ liệu ownership cập nhật trong vòng một giờ, lịch sync 15 phút tạo dư địa cho một lần retry; lịch 2 giờ không đáp ứng yêu cầu đó.

### 7.2. Frequency, timeout và initial delay

Provider hoặc scheduler của Backstage thường cho phép cấu hình lịch chạy như tần suất, timeout và độ trễ khởi động. Cấu trúc chính xác tùy provider/module và phiên bản Backstage; kiểm tra schema tài liệu của provider đang dùng.

Ví dụ cấu hình minh họa cho provider có hỗ trợ schedule options dạng duration:

~~~yaml
catalog:
  providers:
    exampleOrg:
      production:
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 10
          initialDelay:
            seconds: 45
~~~

Ý nghĩa:
- **frequency:** khoảng cách giữa các lần chạy theo scheduler của provider.
- **timeout:** thời gian tối đa được cấu hình cho tác vụ theo semantics của scheduler.
- **initialDelay:** tránh nhiều tác vụ bắt đầu đồng loạt ngay khi backend khởi động.

Đây là mẫu minh họa, không phải block cấu hình dùng chung cho mọi provider. Giữ các trường provider hiện có và xác minh schema của module cụ thể trước khi áp dụng. Timeout của scheduler cũng không thay thế timeout cho từng HTTP request hoặc database operation.

### 7.3. Tránh đồng bộ đồng loạt

Nếu 20 provider cùng có lịch chạy mỗi giờ đúng phút 00, backend và các API nguồn có thể nhận một đợt tải lớn. Dùng initial delay hoặc staggered schedule để phân tán thời điểm bắt đầu.

Ví dụ:

| Provider | Chu kỳ | Độ lệch bắt đầu |
|---|---:|---:|
| SCM repositories | 30 phút | 0 phút |
| Organization groups | 60 phút | 7 phút |
| Cloud inventory | 60 phút | 17 phút |
| Ticket metadata | 30 phút | 23 phút |

Độ lệch phải được chọn theo mức độ quan trọng và quota của từng nguồn. Với nhiều replica hoặc nhiều backend instance, xác minh scheduler có đảm bảo singleton execution hay không; nếu custom job có thể chạy trên nhiều replica, cần distributed lock/lease hoặc cơ chế leader election phù hợp.

### 7.4. Không để lần chạy mới chồng lên lần chạy cũ

Nếu một lần sync thường mất 18 phút nhưng lịch mới kích hoạt mỗi 10 phút, cần xác định semantics thực tế của scheduler và task runner. Tùy implementation, tác vụ có thể được xếp hàng, bỏ qua, chạy chồng hoặc timeout.

Đối với custom worker:
- Dùng lock theo provider/source để chỉ có một full sync chạy tại một thời điểm nếu không hỗ trợ concurrent run.
- Lưu trạng thái lần chạy và cursor.
- Nếu đang chạy, coalesce trigger thành một lần chạy tiếp theo thay vì xếp vô hạn.
- Có timeout, cancellation và quy trình giải phóng lock khi worker chết.
- Phân biệt full sync với incremental sync.

Không dùng lock trong bộ nhớ của một process nếu worker chạy trên nhiều replica.

### 7.5. Incremental sync và full reconciliation

Ưu tiên incremental sync nếu nguồn hỗ trợ change token, updated timestamp hoặc webhook đáng tin cậy. Chạy full reconciliation theo lịch thưa hơn để phát hiện drift, record bị xóa hoặc event bị bỏ lỡ.

Incremental sync cần xử lý:
- Event đến trễ hoặc trùng lặp.
- Cursor hết hạn.
- Thay đổi trong khi pagination đang chạy.
- Delete/tombstone.
- Mất event và cơ chế full resync.

Webhook giảm độ trễ nhưng không thay thế reconciliation nếu webhook có thể bị mất.

## 8. Giới hạn concurrency

Concurrency là số tác vụ được phép chạy cùng lúc. Concurrency quá thấp gây worker nhàn rỗi và backlog; quá cao làm tăng memory, DB connections, API requests và context switching.

### 8.1. Giới hạn ở nhiều tầng

Không chỉ có một con số concurrency toàn hệ thống. Cần cân nhắc:

| Tầng | Ví dụ giới hạn |
|---|---|
| Global worker pool | Tổng số job nền chạy đồng thời |
| Per provider | Số request đồng thời tới GitHub, Microsoft Graph hoặc cloud API |
| Per tenant/organization | Ngăn một tenant chiếm hết quota |
| Per operation | Giới hạn TechDocs build, bulk import hoặc full reconciliation |
| Database writes | Số transaction/write task cùng lúc |
| Search indexing | Số bulk indexing request đồng thời |

Tách pool cho workload nặng và nhẹ giúp một đợt TechDocs build không chiếm hết worker của tác vụ cập nhật ownership quan trọng.

### 8.2. Bounded queue và backpressure

Queue cần giới hạn dung lượng hoặc tốc độ nhận việc. Khi worker không theo kịp:
- Tạm dừng fetch page mới.
- Giảm tốc độ producer.
- Giữ cursor để tiếp tục sau.
- Ưu tiên công việc có freshness/SLO cao.
- Từ chối hoặc trì hoãn công việc không khẩn cấp khi queue vượt ngưỡng.

Backpressure truyền tín hiệu quá tải ngược về producer. Nếu chỉ tăng queue mà không giảm tốc độ nhận việc, hệ thống sẽ tích tụ backlog và tăng thời gian hoàn tất.

### 8.3. Ước lượng concurrency

Little's Law có thể giúp ước lượng số tác vụ đang chạy:

\[
Concurrency \approx Throughput \times AverageServiceTime
\]

Ví dụ, mục tiêu 4 job/giây và mỗi job mất trung bình 2 giây tương ứng khoảng 8 job đang hoạt động trong trạng thái ổn định. Đây là ước lượng tải, không phải khuyến nghị đặt concurrency cố định bằng 8. Giới hạn thực tế còn phụ thuộc CPU, memory, database pool và API quota.

Một giới hạn an toàn phải thỏa mãn đồng thời:
- Số worker không vượt quá memory budget.
- DB connections còn chỗ cho request tương tác của người dùng.
- Request rate nằm trong quota nguồn.
- p95/p99 không vượt SLO.
- Backlog không tăng kéo dài.

### 8.4. Ví dụ semaphore cho custom worker

Đây là pseudocode TypeScript mô tả nguyên tắc giới hạn số tác vụ; dùng thư viện queue/semaphore đã được dự án chuẩn hóa hoặc implementation nội bộ đã kiểm thử:

~~~ts
const limit = createSemaphore(4);

const results = await Promise.all(
  items.map(item =>
    limit.run(async () => {
      await processOne(item);
    }),
  ),
);
~~~

Giới hạn bằng semaphore giúp không khởi chạy toàn bộ item cùng lúc. Với danh sách rất lớn, nên kết hợp queue/iterator để không tạo hàng trăm nghìn Promise chờ trong memory. Đừng chỉ giới hạn số worker sau khi đã tải toàn bộ dataset vào RAM.

### 8.5. Cô lập tác vụ có mức ưu tiên khác nhau

Có thể chia hàng đợi:
- Critical freshness: ownership, service metadata hoặc dữ liệu ảnh hưởng routing/on-call.
- Normal sync: repository metadata và team details.
- Heavy/maintenance: full reconciliation, bulk indexing và TechDocs rebuild.

Đặt quota tối thiểu cho workload quan trọng, nhưng vẫn giới hạn tổng concurrency. Không để một queue ưu tiên thấp chạy liên tục khiến queue khác bị starvation.

## 9. Rate limit, retry và backoff

API bên ngoài thường giới hạn request theo token, tenant hoặc thời gian. Tăng concurrency có thể khiến nhiều request cùng nhận 429.

### 9.1. Tôn trọng quota của nguồn

Theo dõi:
- HTTP 429 và header Retry-After.
- Rate limit remaining/reset nếu API cung cấp.
- 401/403 do credential hoặc quyền.
- 5xx và timeout.
- Số request theo provider, tenant và token.

Giới hạn request theo quota thực tế của từng API. Không suy ra một quota chung cho mọi tenant hoặc mọi endpoint.

### 9.2. Exponential backoff có jitter

Khi gặp lỗi tạm thời, tăng thời gian chờ theo cấp số nhân và thêm jitter để các worker không retry đồng loạt.

~~~ts
const delayMs = Math.min(maxDelayMs, baseDelayMs * 2 ** attempt);
const jitteredDelay = randomBetween(delayMs * 0.5, delayMs);
await sleep(jitteredDelay);
~~~

Đây là pseudocode. Với HTTP 429, ưu tiên tôn trọng Retry-After nếu có. Giới hạn số lần retry và tổng thời gian retry; sau đó ghi failed item để xử lý lại theo chính sách.

Không retry vô hạn lỗi 400, schema invalid hoặc 401 do credential hết hạn. Phân loại lỗi:
- Transient: timeout, connection reset, một số 5xx, 429.
- Permanent/configuration: 400, sai payload, thiếu quyền, credential invalid.
- Data-specific: một entity không parse được hoặc thiếu field bắt buộc.

### 9.3. Tránh retry storm

Khi nhiều job cùng thất bại, retry đồng loạt có thể làm nguồn tiếp tục quá tải. Dùng exponential backoff, jitter, giới hạn concurrency và circuit breaker nếu phù hợp. Circuit breaker cần có trạng thái half-open để thử phục hồi có kiểm soát.

### 9.4. Không retry làm mất tính nhất quán

Tác vụ ghi dữ liệu phải idempotent hoặc có idempotency key. Nếu request đã commit ở server nhưng client timeout trước khi nhận response, retry có thể tạo duplicate. Dùng stable key, upsert hoặc reconciliation để đảm bảo kết quả đúng khi request được gửi nhiều lần.

## 10. Tối ưu đồng bộ Software Catalog

Software Catalog nhận entity từ nhiều location và entity provider, sau đó xử lý chúng thành các entity có quan hệ và metadata chuẩn hóa. Khi tối ưu, cần phân biệt:
- Số lượng location/provider đang theo dõi.
- Tần suất provider fetch dữ liệu nguồn.
- Số entity mutation được gửi vào Catalog.
- Thời gian Catalog xử lý và stitch entity.
- Tần suất refresh hoặc xử lý lại entity.
- Tải database phát sinh từ query và transaction.

### 10.1. Đồng bộ nguồn có trách nhiệm rõ ràng

Mỗi provider cần có phạm vi sở hữu dữ liệu rõ ràng. Tránh để hai provider cùng quản lý một tập entity mà không có quy tắc ownership, vì có thể tạo cập nhật lặp hoặc xung đột. Chuẩn hóa entity reference và nguồn dữ liệu chuẩn để dễ đối soát.

### 10.2. Không tạo quá nhiều location trùng lặp

Nếu cùng một repository được đăng ký nhiều lần qua các URL hoặc location khác nhau, Catalog có thể phải fetch và xử lý lặp. Dọn các location trùng, chuẩn hóa URL và kiểm tra ingestion source trước khi tăng worker.

### 10.3. Giảm tải bằng incremental change

Nếu provider hỗ trợ webhook, change token hoặc cập nhật theo timestamp, dùng chúng để giảm số lần quét toàn bộ nguồn. Vẫn giữ full reconciliation theo chu kỳ dài hơn để phát hiện thay đổi bị bỏ lỡ, entity đã xóa hoặc drift.

### 10.4. Đừng nhầm provider schedule với Catalog processing

Điều chỉnh schedule provider chỉ thay đổi lúc provider lấy dữ liệu. Nó không tự tăng tốc processor hoặc database. Nếu provider đã hoàn tất nhưng entity vẫn pending, kiểm tra Catalog processing latency, processor chậm, relation/stitching và database trước khi thay lịch.

### 10.5. Theo dõi độ mới của entity

Gắn source, last sync time và provider run ID vào log/metric. Theo dõi entity processing failure và tuổi của dữ liệu. Với nguồn quan trọng, cảnh báo khi last successful sync vượt freshness objective, thay vì cảnh báo chỉ dựa vào việc task đã thất bại.

## 11. Tối ưu TechDocs và các workload nặng

TechDocs build có profile tài nguyên khác với Catalog sync. Build tài liệu có thể chạy command-line generator, cài dependency, clone repository và ghi output lên storage.

### 11.1. Tách build queue khỏi metadata sync

Không chạy build toàn bộ TechDocs sau mỗi lần Catalog refresh nếu nội dung tài liệu không đổi. Dùng thay đổi source, webhook hoặc lịch build riêng để chỉ tạo lại tài liệu cần thiết.

### 11.2. Giới hạn build concurrency

Đặt giới hạn riêng cho TechDocs worker dựa trên:
- CPU và memory peak của một build.
- Số build chạy đồng thời.
- Thời gian clone source và cài dependency.
- I/O và throughput của storage.
- Số repository có thể thay đổi cùng lúc.

Ví dụ, nếu một build thường cần 1.5 GiB RAM khi peak và worker có 6 GiB memory budget dành cho build, không thể suy ra nên chạy 4 build cùng lúc mà không có headroom. Cần tính thêm Node process, sidecar, cache và dao động của payload.

### 11.3. Cache và tái sử dụng kết quả

Tái sử dụng dependency cache và build output khi công cụ hỗ trợ, nhưng cache key phải phản ánh phiên bản generator, cấu hình, dependency và source revision. Cache stale có thể khiến tài liệu không khớp source mới.

### 11.4. Ưu tiên và xử lý build lỗi

Tách build theo mức ưu tiên hoặc nhóm repository. Một tài liệu lỗi không nên chặn toàn bộ queue. Ghi failed build với source revision và log; retry khi lỗi transient, nhưng không retry vô hạn lỗi cấu hình hoặc nội dung không hợp lệ.

### 11.5. Tối ưu search indexing

Search indexing có thể chạy theo batch và có quota riêng của search backend. Dùng bulk indexing theo giới hạn của engine, theo dõi rejected request, refresh/merge overhead và indexing lag. Nếu Catalog đã cập nhật nhưng kết quả tìm kiếm stale, điều tra indexer thay vì chạy lại toàn bộ Catalog sync.

## 12. Điều chỉnh database và tài nguyên worker

Database thường là tài nguyên dùng chung giữa Catalog, plugin API và portal request. Một tác vụ sync nặng không được chiếm hết connection pool hoặc tạo lock làm chậm người dùng.

### 12.1. Chia connection budget

Tổng connection từ tất cả backend replica, worker và migration phải nằm trong giới hạn database. Dành headroom cho API request và thao tác quản trị. Nếu mỗi replica có pool riêng, số connection tối đa tăng theo số replica; scale backend có thể làm database cạn connection dù mỗi instance nhìn riêng vẫn bình thường.

### 12.2. Kiểm tra query và transaction

Theo dõi:
- Query p95/p99 và số query/giây.
- Connection pool active/idle/waiting.
- Lock wait, deadlock và transaction duration.
- CPU, I/O, disk và replication lag.
- Query plan của các truy vấn chậm.

Giảm batch hoặc write concurrency nếu lock và pool wait tăng. Tối ưu query/index theo execution plan và workload thật; không thêm index hàng loạt mà chưa đánh giá chi phí ghi.

### 12.3. Resource request và limit trên Kubernetes

Đặt CPU/memory requests dựa trên workload đo được để scheduler xếp Pod phù hợp. Đặt limits theo giới hạn vận hành đã kiểm thử. Memory limit quá thấp có thể khiến worker bị OOMKilled; CPU limit quá chặt có thể gây throttling và kéo dài job.

Quan sát:
- CPU usage và throttling.
- Working set, heap và OOMKilled.
- Pod restart và readiness.
- Queue depth so với số worker Ready.
- Node pressure và eviction.
- Database connection count từ tất cả replica.

### 12.4. Autoscaling không thay thế concurrency control

HPA có thể tăng số Pod khi CPU hoặc custom metric tăng, nhưng mỗi Pod mới có thể tạo thêm scheduler, connection pool và request tới API nguồn. Nếu provider không hỗ trợ singleton scheduling hoặc distributed coordination, scale ngang có thể làm cùng một sync chạy nhiều lần.

Trước khi scale:
- Xác định task nào được chạy một lần toàn cụm và task nào có thể chạy trên mọi replica.
- Dùng lease/leader election cho singleton task nếu cần.
- Đặt global rate limit hoặc per-tenant quota dùng chung.
- Tính connection pool tổng sau khi scale.
- Đảm bảo queue có thể phân phối công việc giữa worker.

## 13. Cấu hình minh họa và nơi đặt giới hạn

Backstage không có một khóa cấu hình chung để đặt batch size và concurrency cho mọi plugin. Provider, task scheduler, TechDocs builder và plugin tích hợp có cấu hình riêng. Một số giới hạn cần được triển khai trong custom worker hoặc queue layer.

Ví dụ dưới đây minh họa cách tổ chức các tham số vận hành trong cấu hình riêng của một custom sync service; đây không phải schema mặc định của Backstage:

~~~yaml
sync:
  sources:
    scm:
      frequencyMinutes: 30
      initialDelaySeconds: 10
      pageSize: 100
      batchSize: 50
      maxConcurrency: 3
      requestRatePerSecond: 2
      timeoutSeconds: 600
    organization:
      frequencyMinutes: 60
      initialDelaySeconds: 25
      pageSize: 200
      batchSize: 100
      maxConcurrency: 2
      requestRatePerSecond: 1
      timeoutSeconds: 900
  worker:
    globalMaxConcurrency: 5
    maxQueuedJobs: 500
    retry:
      maxAttempts: 5
      baseDelaySeconds: 2
      maxDelaySeconds: 120
~~~

Cách đọc:
- Provider có quota thấp được đặt concurrency và request rate thấp hơn.
- Batch size khác page size để tách fetch khỏi xử lý/ghi.
- Global max concurrency ngăn tổng tải vượt budget.
- Queue có giới hạn để tạo backpressure.
- Retry có giới hạn và backoff để không tạo retry storm.

Khi chuyển các giá trị này vào hệ thống thật, validate chúng bằng schema config của custom plugin. Không thêm nguyên block vào app-config.yaml nếu plugin không khai báo các key đó.

## 14. Quy trình tuning có kiểm soát

Dùng vòng lặp sau thay vì chỉnh nhiều tham số cùng lúc:

1. **Đặt mục tiêu:** freshness, thời gian hoàn thành sync, p95/p99, error rate và giới hạn tài nguyên.
2. **Đo baseline:** chạy ít nhất một chu kỳ đầy đủ trong tải đại diện.
3. **Xác định tầng nghẽn:** source API, provider, Catalog, DB, TechDocs hay search.
4. **Chọn một tham số:** batch size, frequency, initial delay hoặc concurrency.
5. **Thử trên staging:** dùng dataset và quota gần production.
6. **Canary thay đổi:** áp dụng cho một provider hoặc một nhóm workload nhỏ.
7. **Quan sát:** so sánh throughput, backlog, p95/p99, memory, DB pool và lỗi với baseline.
8. **Giữ hoặc rollback:** chỉ mở rộng khi guardrail đạt.
9. **Ghi lại:** lưu giá trị trước/sau, lý do, kết quả và người chịu trách nhiệm.

### 14.1. Guardrail khi tăng tải

Dừng tăng hoặc quay lại giá trị trước nếu:
- HTTP 429 hoặc 5xx tăng rõ rệt.
- p95/p99 vượt SLO.
- DB connection pool wait, lock hoặc deadlock tăng.
- CPU throttling, heap hoặc OOM tăng.
- Queue age/backlog tiếp tục tăng qua nhiều chu kỳ.
- Freshness của nguồn quan trọng xấu đi.
- Portal API bị ảnh hưởng.

### 14.2. Tăng concurrency không phải lúc nào cũng tăng throughput

Khi CPU-bound, thêm worker có thể tăng throughput đến khi CPU bão hòa. Khi I/O-bound, một mức concurrency cao hơn có thể giúp tận dụng thời gian chờ. Nhưng khi API rate-limited hoặc database đã hết connection, thêm worker chỉ làm nhiều request chờ hoặc bị từ chối hơn.

Tìm điểm throughput bắt đầu chững lại trong khi latency và lỗi tăng. Mức concurrency ngay trước điểm đó thường là điểm bắt đầu hợp lý hơn cho production, sau khi trừ headroom và tính đến spike.

## 15. Tình huống thực hành: đồng bộ Catalog tăng backlog

Một Backstage portal có ba nguồn dữ liệu:
- SCM provider đọc 12.000 repository.
- Organization provider đọc 5.000 User và Group.
- TechDocs build cho khoảng 900 repository có tài liệu.

Sau một đợt onboarding lớn, dashboard cho thấy:
- SCM sync tăng từ 8 lên 24 phút và xuất hiện HTTP 429.
- Organization sync hoàn tất trong 6 phút, database CPU tăng trong lúc ghi.
- Catalog entity processing backlog tăng dù provider đã kết thúc.
- TechDocs queue age tăng lên 45 phút.
- Portal API p95 vẫn ổn định, nhưng DB connection pool wait tăng vào thời gian sync.

Các con số trên là dữ liệu giả lập để thực hành, không phải ngưỡng chuẩn cho mọi hệ thống.

### 15.1. Chẩn đoán

Không tăng global concurrency ngay vì có nhiều bottleneck khác nhau:
- SCM đang bị quota giới hạn; tăng request song song có thể làm 429 tăng.
- Organization sync tạo nhiều write, trong khi DB CPU và pool wait tăng.
- Catalog processing backlog cho thấy provider throughput không phải toàn bộ câu chuyện.
- TechDocs queue cần worker pool và lịch riêng.
- Portal p95 còn ổn định nhưng DB pool wait là tín hiệu cần bảo vệ headroom trước khi API bị ảnh hưởng.

### 15.2. Thay đổi thử nghiệm

Một kế hoạch staging có thể bắt đầu như sau:

| Workload | Điều chỉnh thử | Guardrail |
|---|---|---|
| SCM provider | Giảm request concurrency, tôn trọng Retry-After; giữ page size trong giới hạn API | 429 giảm, sync duration không vượt freshness objective |
| Organization provider | Giảm write batch và giãn lịch sau SCM | DB CPU, lock wait và pool wait giảm |
| Catalog processing | Đo processor chậm và entity failure; không tăng provider frequency | Backlog giảm qua các chu kỳ, không tăng error |
| TechDocs | Chạy build queue riêng, giới hạn số build đồng thời | Queue age giảm mà không OOM hoặc làm chậm Catalog |
| Portal API | Dành connection headroom cho request tương tác | p95/p99 và error rate giữ trong SLO |

Thử từng thay đổi riêng, ghi baseline và kết quả. Nếu cần thay nhiều tầng, triển khai theo từng đợt để biết thay đổi nào tạo tác động.

### 15.3. Đánh giá kết quả

Sau ít nhất một chu kỳ sync đầy đủ và giai đoạn tải cao, so sánh:
- Thời gian hoàn tất từng provider.
- Số page/record xử lý và tỷ lệ record thay đổi.
- HTTP 429/5xx và retry count.
- Catalog processing backlog và entity failure.
- TechDocs queue age/build duration.
- Database CPU, pool wait, lock và query p95/p99.
- Portal API p95/p99 và error rate.
- Freshness thực tế so với mục tiêu.

Chỉ giữ cấu hình mới nếu throughput hoặc freshness tốt hơn mà không vi phạm guardrail.

## 16. Runbook khi backlog tăng đột biến

Khi backlog tăng, thực hiện theo thứ tự:

1. Xác định queue/provider nào tăng và oldest item age.
2. Kiểm tra nguồn có trả 429, 5xx, timeout hoặc lỗi credential không.
3. Kiểm tra worker active, CPU, memory và database pool.
4. Xác định producer đang enqueue nhanh hơn consumer xử lý hay không.
5. Giảm tốc độ fetch hoặc tạm pause nguồn ít ưu tiên.
6. Giữ cursor/checkpoint để tiếp tục sau khi hệ thống phục hồi.
7. Không xóa queue hoặc reset checkpoint để làm dashboard trông sạch hơn.
8. Khi downstream ổn định, mở lại tải theo từng bước và theo dõi backlog drain rate.
9. Xác minh entity mới nhất đã đến Catalog/search/TechDocs theo yêu cầu.

Nếu queue chứa event có thể bị duplicate, bảo đảm consumer idempotent trước khi replay. Nếu phải bỏ event, ghi lại phạm vi, lý do và quy trình reconciliation để khôi phục dữ liệu.

## 17. Checklist trước khi đưa tuning vào production

### Trước khi thay đổi

- [ ] Có baseline về duration, throughput, backlog, p95/p99 và error rate.
- [ ] Xác định bottleneck ở source, provider, Catalog, database, TechDocs hay search.
- [ ] Biết quota và giới hạn của API nguồn.
- [ ] Xác định batch size, concurrency và frequency hiện tại.
- [ ] Có staging dataset đủ đại diện và người chịu trách nhiệm.

### Khi triển khai

- [ ] Chỉ thay một nhóm tham số có liên quan trong mỗi đợt.
- [ ] Có min/max và bounded queue.
- [ ] Có checkpoint, idempotency và retry có giới hạn.
- [ ] Tôn trọng Retry-After và dùng backoff có jitter.
- [ ] Tránh các tác vụ full sync hoặc build bắt đầu đồng loạt.
- [ ] Có cơ chế tránh singleton job chạy trên nhiều replica.
- [ ] Bảo vệ DB connection budget cho portal API.

### Sau khi triển khai

- [ ] Throughput và freshness đạt mục tiêu.
- [ ] Queue depth và oldest item age ổn định hoặc giảm.
- [ ] HTTP 429/5xx và retry không tăng bất thường.
- [ ] DB pool wait, lock, CPU và I/O nằm trong ngưỡng.
- [ ] Worker không bị OOMKilled hoặc CPU throttling kéo dài.
- [ ] Portal API p95/p99 và error rate không xấu đi.
- [ ] Có dashboard, alert và runbook cho cấu hình mới.

## 18. Nguyên tắc vận hành

Batch size quyết định lượng dữ liệu được gom trong một lượt; frequency quyết định độ thường xuyên của công việc; concurrency quyết định số tác vụ chạy đồng thời. Ba tham số này liên quan nhưng không thể thay thế nhau. Điều chỉnh một tham số có thể chuyển bottleneck sang tầng khác.

Với Backstage, cần tách provider ingestion, Catalog processing, TechDocs build và search indexing để xác định đúng nơi cần tối ưu. Dùng batch có giới hạn, checkpoint và idempotency; lập lịch có stagger và freshness objective; giới hạn concurrency theo quota API, DB connection, CPU và memory; áp dụng backpressure và retry có kiểm soát.

Không tối ưu theo một con số cố định hoặc chỉ dựa trên thời gian hoàn tất một lần chạy. Cấu hình tốt là cấu hình duy trì dữ liệu đủ mới, queue ổn định, tài nguyên còn headroom và trải nghiệm portal đáp ứng SLO trong điều kiện tải thực tế.
