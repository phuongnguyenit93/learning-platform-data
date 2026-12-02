# Kiểm thử lỗi mạng, hạn mức, lô thất bại một phần và khả năng tiếp tục

Pipeline ingestion dùng **EmbeddingModel** và **VectorStore** thường gọi nhiều dịch vụ bên ngoài: embedding provider, vector database, kho tài liệu và checkpoint repository. Mỗi dịch vụ có thể timeout, giới hạn tốc độ hoặc ngừng hoạt động trong một khoảng thời gian. Một request cũng có thể đã được backend xử lý nhưng phản hồi bị mất; một batch có thể ghi thành công một số Document rồi thất bại ở phần còn lại.

Vì vậy, kiểm thử đường đi thành công là chưa đủ. Hệ thống cần chứng minh rằng nó phân loại lỗi đúng, retry có giới hạn, không tạo dữ liệu trùng khi kết quả ghi chưa rõ ràng, không đánh dấu hoàn tất một batch bị ghi thiếu và có thể tiếp tục sau khi process restart.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, Spring AI cung cấp abstraction **EmbeddingModel** và **VectorStore**. Các abstraction này giúp ứng dụng gọi provider và backend theo một hợp đồng chung, nhưng không biến nhiều dịch vụ độc lập thành một transaction phân tán. Chiến lược kiểm thử cần kết hợp unit test, integration test với backend thật hoặc môi trường tương đương, fault injection và kiểm tra phục hồi dựa trên checkpoint.

## 1. Xác định các ranh giới lỗi trong pipeline

Một luồng ingestion điển hình:

~~~mermaid
flowchart TD
    A["Source / manifest"] --> B["Claim batch"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore.add"]
    D --> E["Vector database"]
    D --> F["Checkpoint: WRITTEN"]
    F --> G["Verify"]
    G --> H["Checkpoint: VERIFIED"]
~~~

Các ranh giới cần kiểm thử:

| Ranh giới | Lỗi có thể gặp | Rủi ro |
|---|---|---|
| Đọc nguồn | Timeout, file tạm thời không truy cập được | Không tạo đủ manifest |
| Embedding provider | 429, 5xx, timeout, connection reset | Tốn chi phí retry hoặc thiếu vector |
| Vector database | Unavailable, timeout, quota/resource exhausted | Batch không được ghi hoặc trạng thái không rõ |
| Mạng giữa client và backend | Request bị ngắt trước/sau khi server xử lý | Client không biết write đã commit chưa |
| Batch | Một phần record được chấp nhận, phần còn lại lỗi | Checkpoint tổng thể có thể sai |
| Checkpoint repository | DB timeout sau khi vector write thành công | Vector có nhưng trạng thái vẫn PROCESSING |
| Process | Pod/container restart, kill -9, node mất | Worker dừng giữa hai thao tác |
| Search/readback | Indexing hoặc consistency chưa hoàn tất | Ghi thành công nhưng chưa tìm thấy ngay |

Phân biệt **lỗi trước khi gửi request** với **lỗi không rõ kết quả sau khi gửi request**. Trường hợp thứ hai quan trọng hơn: client timeout không chứng minh backend chưa ghi dữ liệu. Retry chỉ an toàn khi thao tác có tính idempotent hoặc có bước đối soát trước khi ghi lại.

## 2. Phân loại lỗi và chính sách xử lý

Không nên retry mọi exception theo cùng một cách. Phân loại theo nguyên nhân và khả năng phục hồi:

| Nhóm lỗi | Ví dụ | Hành vi đề xuất |
|---|---|---|
| Network transient | Connection reset, DNS tạm thời lỗi, connect timeout | Retry có backoff và giới hạn |
| Ambiguous write | Read timeout sau khi gửi insert/upsert | Đối soát hoặc replay cùng ID ổn định |
| Rate limit | HTTP 429, RESOURCE_EXHAUSTED | Tôn trọng Retry-After/quota reset, giảm concurrency |
| Service unavailable | HTTP 503, gRPC UNAVAILABLE | Retry có backoff, circuit breaker khi lỗi kéo dài |
| Deadline exceeded | RPC deadline/timeout | Xem kết quả là chưa chắc chắn nếu request đã gửi |
| Authentication | 401/403, token hết hạn | Dừng retry nhanh, sửa credential/quyền |
| Validation/schema | Dimension sai, metadata không hợp lệ, collection không tồn tại | Không retry tự động; sửa dữ liệu/cấu hình |
| Payload limit | Batch quá lớn hoặc request vượt giới hạn | Chia nhỏ batch hoặc xử lý record lỗi |
| Quota exhausted | Hết quota theo ngày/tháng hoặc tài nguyên | Dừng hoặc chờ quota được cấp lại |
| Checkpoint failure | DB lưu trạng thái lỗi sau khi vector write thành công | Giữ trạng thái chưa xác nhận, lease hết hạn rồi replay idempotent |

Một lỗi 429 có thể là rate limit ngắn hạn hoặc quota đã cạn. Nếu provider trả thời gian reset hoặc Retry-After, ứng dụng nên tuân theo. Không retry liên tục một request chắc chắn sẽ tiếp tục bị từ chối.

## 3. Thiết kế retry có giới hạn

### 3.1. Exponential backoff và jitter

Retry ngay lập tức có thể tạo một đợt request dồn dập khi backend đang quá tải. Backoff tăng dần khoảng chờ giữa các lần thử:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n)
\]

Thêm jitter để nhiều worker không retry đồng thời:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Ví dụ minh họa:

| Lần thử | Backoff tối đa trước jitter |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 | 8 s |

Các giá trị cần được chọn theo SLA, timeout của dịch vụ và chính sách provider. Tổng thời gian retry phải có giới hạn; không để một batch giữ worker vô thời hạn.

### 3.2. Tôn trọng Retry-After và quota reset

Khi response có Retry-After, nên dùng thời điểm được server chỉ định thay vì tự tính một khoảng ngắn hơn. Nếu response không có thông tin này, dùng backoff và jitter. Ghi nhận:

- Provider/backend nào trả rate limit.
- Loại quota bị chạm: request per minute, token per minute, concurrent request hay storage/write quota.
- Thời điểm được phép thử lại.
- Số lần retry và tổng thời gian chờ.
- Số request bị từ chối trước khi thành công.

Không log API key, access token hoặc toàn bộ request chứa nội dung tài liệu nhạy cảm.

### 3.3. Retry budget và circuit breaker

Giới hạn số lần retry cho từng batch và toàn job. Khi tỷ lệ lỗi tăng cao, circuit breaker có thể tạm ngừng gọi dịch vụ để tránh tiếp tục gây tải. Khi circuit chuyển sang half-open, chỉ cho một số request thăm dò.

Nếu dùng Spring Retry hoặc Resilience4j, cấu hình retry ở một tầng có chủ đích. Không để HTTP client, SDK, service wrapper và job scheduler đều retry độc lập mà không có tổng ngân sách; nhiều tầng retry có thể nhân số request lên rất lớn.

### 3.4. Phân biệt retry embedding và retry vector write

Embedding và ghi vector là hai thao tác có chi phí và semantics khác nhau:

- Nếu embedding provider timeout trước khi trả vector, có thể cần gọi lại model.
- Nếu vector đã được tạo và lưu bền vững ở staging, không cần tạo lại embedding khi chỉ vector store lỗi.
- Nếu vector store timeout sau khi đã nhận write, cần dùng ID ổn định và đối soát/replay theo contract backend.
- Nếu checkpoint database lỗi sau khi vector store thành công, không nên đánh dấu vector write thất bại; cần để lease hết hạn và phục hồi trạng thái bằng replay idempotent.

Tách hai bước giúp tránh gọi lại embedding không cần thiết và giảm chi phí khi chỉ backend lưu trữ gặp sự cố.

## 4. Kiểm thử lỗi mạng

### 4.1. Các tình huống cần mô phỏng

| Tình huống | Cách tạo lỗi | Điều cần xác minh |
|---|---|---|
| Không kết nối được | Chặn cổng hoặc trỏ endpoint sai | Timeout có giới hạn, lỗi được phân loại |
| Connect timeout | Làm chậm handshake/kết nối | Không giữ worker hoặc connection vô hạn |
| Request timeout trước khi server nhận | Ngắt mạng sớm | Retry theo policy |
| Response bị mất sau khi server ghi | Proxy cắt kết nối sau khi forward request | Replay không tạo duplicate |
| Connection reset giữa batch | Ngắt kết nối trong lúc ghi | Không đánh dấu toàn batch hoàn tất |
| Backend restart | Restart vector database trong lúc test | Client phục hồi connection và tiếp tục |
| Network latency cao | Thêm latency/jitter | Deadline và retry không chồng lấn vô hạn |
| DNS tạm thời lỗi | Làm resolver không trả kết quả | Có retry có giới hạn và cảnh báo |

Điểm quan trọng là tạo được lỗi **sau khi backend đã xử lý request nhưng trước khi client nhận response**. Đây là tình huống chứng minh idempotency tốt hơn một test chỉ làm server từ chối kết nối ngay từ đầu.

### 4.2. Fault injection bằng proxy

Trong môi trường kiểm thử, có thể đặt một proxy như Toxiproxy giữa ứng dụng và backend để:

- Tạo latency.
- Giới hạn băng thông.
- Ngắt kết nối một chiều hoặc hai chiều.
- Reset connection.
- Tắt proxy trong một khoảng thời gian rồi bật lại.

Với embedding provider dùng HTTP, có thể dùng mock HTTP server để trả 429, 500, 503, response chậm hoặc ngắt response. Với vector store dùng gRPC, proxy TCP có thể mô phỏng lỗi mạng ở tầng kết nối.

Không chạy fault injection trên môi trường production hoặc dữ liệu dùng chung. Mỗi test cần có timeout tổng và bước cleanup để khôi phục proxy/backend sau khi hoàn tất.

### 4.3. Kiểm thử request thành công nhưng response thất lạc

Kịch bản:

1. Worker gửi batch gồm các chunk có ID ổn định.
2. Backend ghi batch hoặc một phần batch.
3. Proxy làm mất response trước khi client nhận được.
4. Client ghi nhận timeout và checkpoint không chuyển sang WRITTEN.
5. Lease hết hạn hoặc worker claim lại chunk.
6. Worker replay cùng Document ID.
7. Kiểm tra số lượng bản ghi và nội dung cuối cùng.

Kỳ vọng: mỗi logical chunk chỉ có một bản ghi theo ID trong phạm vi collection/namespace, hoặc backend có cơ chế dedup/upsert tương đương. Nếu adapter không bảo đảm điều đó, cần dùng native upsert hoặc quy trình reconcile riêng.

## 5. Kiểm thử rate limit và hạn mức

### 5.1. Tách quota của embedding provider và vector database

Một pipeline có thể bị giới hạn ở hai nơi:

| Thành phần | Loại hạn mức thường gặp | Tín hiệu cần theo dõi |
|---|---|---|
| Embedding provider | Requests/minute, tokens/minute, concurrency, daily quota | 429, Retry-After, token usage |
| Vector database | Write units, insert rate, RPC concurrency, storage quota | Resource exhausted, quota error, write latency |
| Checkpoint database | Connection pool, transaction rate, lock contention | Pool timeout, deadlock, query latency |

Không dùng chung một retry counter cho tất cả dịch vụ nếu cần phân tích nguyên nhân. Một batch có thể tạo embedding thành công nhưng chưa ghi được vector; khi retry vector write, không nên tính thêm một lần embedding request.

### 5.2. Test 429 từ embedding provider

Mock provider để trả một chuỗi response có kiểm soát, ví dụ:

~~~text
Lần 1: HTTP 429, Retry-After: 2
Lần 2: HTTP 429, Retry-After: 4
Lần 3: HTTP 200, trả embedding
~~~

Kiểm tra:

- Số lần gọi bằng ba, không có vòng lặp vô hạn.
- Khoảng chờ tuân theo Retry-After hoặc policy đã định.
- Không gửi thêm request khi job đã bị hủy.
- Batch chỉ được đánh dấu embedding-ready sau khi nhận đủ vector.
- Token/request usage được ghi nhận đúng để theo dõi chi phí.

Test không nên dùng sleep thật dài. Tiêm Clock/Sleeper hoặc scheduler giả để kiểm soát thời gian và xác minh thời điểm retry một cách xác định.

### 5.3. Test quota vector database

Mock hoặc cấu hình backend test để từ chối insert khi vượt giới hạn:

- Lỗi quota tạm thời: worker chờ reset rồi thử lại.
- Quota đã cạn: job chuyển sang trạng thái chờ vận hành, không retry liên tục.
- Batch vượt giới hạn payload: giảm batch size hoặc chia nhỏ.
- Quá tải đồng thời: giảm concurrency và quan sát queue lag.

Đảm bảo rate limiter áp dụng trước khi gọi backend. Khi nhiều replica cùng chạy, limiter cục bộ có thể không phản ánh quota chung của tài khoản; cần limiter phân tán hoặc cơ chế điều phối ở tầng job nếu quota được tính trên toàn tài khoản.

## 6. Kiểm thử batch thất bại một phần

### 6.1. Vì sao một batch có thể không nguyên tử?

VectorStore cung cấp API chung như add(List<Document>), nhưng không có hợp đồng portable bảo đảm mọi backend ghi toàn bộ batch theo một transaction nguyên tử. Một adapter có thể gửi nhiều request, chia batch hoặc backend có thể chấp nhận một phần trước khi lỗi.

Vì vậy, không được suy luận rằng:

- add(...) ném exception nghĩa là không có Document nào được ghi.
- add(...) trả về bình thường nghĩa là dữ liệu đã searchable ngay lập tức.
- Retry cả batch luôn an toàn khi ID được tạo ngẫu nhiên.

Ứng dụng cần biết adapter/backend đang dùng có semantics insert, upsert, duplicate ID và partial error như thế nào. Nếu API chỉ trả lỗi tổng thể, trạng thái của từng record có thể là chưa chắc chắn và cần reconcile.

### 6.2. Chia batch ở tầng ứng dụng

Chia manifest thành các batch có kích thước giới hạn giúp khoanh vùng lỗi. Khi backend có thể trả trạng thái từng record, cập nhật checkpoint theo từng record. Nếu backend chỉ trả kết quả tổng thể, xem cả batch bị lỗi là UNKNOWN cho đến khi có bước đối soát.

Một chiến lược:

1. Tạo manifest với ID ổn định cho từng chunk.
2. Claim một batch bằng lease.
3. Ghi batch vào VectorStore.
4. Nếu thành công, đánh dấu các chunk trong batch là WRITTEN.
5. Nếu lỗi không rõ kết quả, giữ trạng thái chưa xác nhận và reconcile/replay.
6. Nếu backend báo lỗi theo record, chỉ retry record thất bại.

Không đánh dấu các chunk thành công chỉ dựa vào việc một phần của batch đã được ghi.

### 6.3. Kiểm thử partial success

Tạo fake vector store có hành vi:

- Lần gọi đầu ghi hai Document đầu rồi ném timeout.
- Lần gọi tiếp theo nhận lại các Document với cùng ID.
- Fake backend mô phỏng upsert theo ID.

Kết quả mong đợi:

- Checkpoint chưa đánh dấu toàn bộ batch WRITTEN sau lần đầu.
- Lần retry dùng lại đúng ID và content hash.
- Số logical record cuối cùng bằng số chunk trong manifest.
- Không có chunk bị mất hoặc bị tạo duplicate.
- Batch chỉ chuyển trạng thái sau khi write được xác nhận.

### 6.4. Kiểm thử payload lỗi vĩnh viễn

Không retry vô hạn một Document có metadata sai kiểu hoặc nội dung vượt giới hạn backend. Hãy kiểm thử:

- Lỗi được phân loại là permanent hoặc validation failure.
- Chunk lỗi được đưa vào trạng thái cần can thiệp/dead-letter.
- Các chunk hợp lệ khác vẫn có thể tiếp tục nếu chính sách job cho phép.
- Job không báo COMPLETED khi còn chunk bắt buộc bị lỗi.
- Log chứa chunk ID và mã lỗi, không chứa secret hoặc nội dung nhạy cảm.

## 7. Checkpoint và khả năng tiếp tục sau restart

### 7.1. Trạng thái cần lưu

Một checkpoint theo chunk nên có ít nhất:

| Trường | Mục đích |
|---|---|
| job_id | Đợt ingestion |
| chunk_id | ID ổn định của logical chunk |
| content_hash | Xác nhận payload không thay đổi |
| status | PENDING, PROCESSING, RETRYABLE_FAILED, WRITTEN, VERIFIED hoặc PERMANENT_FAILED |
| attempt_count | Số lần thử |
| lease_owner / lease_until | Worker đang giữ chunk và thời hạn |
| lease_token | Chặn worker cũ cập nhật trạng thái mới |
| next_attempt_at | Thời điểm sớm nhất được retry |
| last_error | Mã lỗi gần nhất |
| written_at / verified_at | Mốc write và verification |

Manifest và payload cần có thể tái tạo sau restart. Không giữ chunk duy nhất trong RAM của worker.

### 7.2. Thứ tự ghi đúng

Trình tự:

1. Claim chunk và commit trạng thái PROCESSING.
2. Tạo hoặc lấy embedding.
3. Ghi Document vào VectorStore.
4. Sau khi backend xác nhận write, cập nhật WRITTEN.
5. Readback hoặc kiểm tra consistency theo contract backend.
6. Cập nhật VERIFIED.

Nếu vector write thành công nhưng checkpoint update thất bại, chunk sẽ được reclaim sau khi lease hết hạn. Worker mới phải replay cùng ID theo semantics idempotent của backend. Không có transaction local nào tự động rollback được một vector write đã commit ở dịch vụ khác.

### 7.3. Kiểm thử restart

Test restart cần tạo ranh giới process thật hoặc mô phỏng bằng cách tạo một worker mới đọc cùng checkpoint repository:

- Worker A claim batch.
- Worker A ghi một phần hoặc ghi xong nhưng dừng trước khi cập nhật checkpoint.
- Hết lease hoặc giả lập lease hết hạn.
- Worker B claim lại chunk.
- Worker B replay và hoàn tất checkpoint.
- Kiểm tra trạng thái cuối và số logical record.

Để kiểm tra process restart thực tế, có thể chạy worker trong container riêng, dừng container ở điểm đã xác định rồi khởi động lại với cùng checkpoint database và vector database. Không dùng in-memory repository cho test này vì dữ liệu checkpoint mất khi process dừng.

## 8. Unit test cho retry và batch failure

Các unit test nên dùng mock/fake để kiểm soát lỗi và không phụ thuộc thời gian mạng thật. Ví dụ dưới đây minh họa cách kiểm tra một batch chỉ được đánh dấu WRITTEN sau khi VectorStore.add hoàn tất:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class BatchWriteFailureTest {

    @Test
    void doesNotMarkBatchWrittenWhenVectorStoreThrows() {
        VectorStore vectorStore = mock(VectorStore.class);
        CheckpointRepository checkpoints = mock(CheckpointRepository.class);

        List<Document> documents = List.of(
                new Document("chunk-1", "Nội dung một", java.util.Map.of()),
                new Document("chunk-2", "Nội dung hai", java.util.Map.of())
        );
        UUID jobId = UUID.randomUUID();
        UUID leaseToken = UUID.randomUUID();

        doThrow(new RuntimeException("simulated timeout"))
                .when(vectorStore).add(anyList());

        BatchWriter writer = new BatchWriter(vectorStore, checkpoints);

        assertThrows(RuntimeException.class,
                () -> writer.write(jobId, documents, leaseToken));

        verify(checkpoints, never())
                .markWritten(jobId, List.of("chunk-1", "chunk-2"), leaseToken);
        verify(checkpoints)
                .markRetryableFailure(jobId, List.of("chunk-1", "chunk-2"), leaseToken);
    }
}
~~~

Ví dụ giả định ứng dụng có BatchWriter và CheckpointRepository riêng. Đây là lớp ứng dụng, không phải class có sẵn của Spring AI. Trong test thực tế, cần đồng bộ kiểu ID và chữ ký method với implementation của dự án.

### 8.1. Test retry có giới hạn

Với retry policy, kiểm tra:

- Thành công ngay lần đầu: chỉ gọi một lần.
- Lỗi transient rồi thành công: retry đúng số lần.
- Vượt max attempts: trả lỗi và không tiếp tục gọi.
- Lỗi validation/authentication: không retry.
- Retry-After dài hơn deadline: job dừng hoặc chuyển sang trạng thái chờ.
- Job bị cancel: không khởi tạo lần thử tiếp theo.
- Circuit breaker open: không gọi backend.

Tiêm Clock và Sleeper giả để test backoff không phải chờ thực. Kiểm tra tổng thời gian dự kiến không vượt deadline của job.

### 8.2. Test không retry lỗi vĩnh viễn

Mock embedding provider hoặc VectorStore trả lỗi dimension mismatch, invalid metadata hoặc permission denied. Xác minh:

- Số lần gọi bằng một.
- Checkpoint chuyển sang trạng thái permanent failure hoặc job cần can thiệp.
- Không tiêu tốn thêm request từ retry loop.
- Metric lỗi được gắn nhãn đúng nhóm.

## 9. Integration test với backend thật hoặc tương đương

Unit test không chứng minh được adapter và backend có cùng semantics về partial write, duplicate ID hoặc consistency. Cần có integration test cho từng backend mà ứng dụng hỗ trợ.

### 9.1. Kiểm tra contract của VectorStore

Với collection/database tạm thời, kiểm tra:

- Add Document và tìm lại theo nội dung tương ứng.
- Add lại cùng ID theo contract backend.
- Delete theo ID và xác nhận không còn kết quả.
- Filter theo metadata và tenant.
- Dimension không khớp bị từ chối.
- Batch có kích thước lớn được chia theo policy.
- Backend unavailable rồi phục hồi.
- Search sau write theo consistency contract.

Không dùng cùng collection với dữ liệu developer hoặc production. Mỗi test nên tạo collection/namespace riêng, dọn dữ liệu sau khi chạy và có timeout tổng.

### 9.2. Testcontainers và môi trường tích hợp

Có thể dùng Testcontainers cho backend có image/module phù hợp, hoặc một service container được quản lý riêng trong CI. Ví dụ:

- PostgreSQL với pgvector extension cho adapter PGvector.
- Milvus/Qdrant/Redis vector service cho adapter tương ứng nếu môi trường test hỗ trợ.
- Mock HTTP server cho embedding provider.
- Toxiproxy để tạo lỗi mạng giữa ứng dụng và backend.

Không giả định mọi vector database có cùng image, startup time hoặc consistency behavior. Kiểm tra tài liệu backend cụ thể và readiness trước khi chạy test. Nếu CI không thể khởi chạy backend, tách nhóm integration test thành profile riêng và chạy ở pipeline có hạ tầng phù hợp.

### 9.3. Không chỉ kiểm tra health endpoint

Một backend có thể trả lời health check nhưng collection chưa load hoặc index chưa sẵn sàng. Integration test cần thực hiện thao tác thật: ghi Document, đợi điều kiện consistency cần thiết và tìm lại Document đó.

## 10. Kiểm thử partial failure và idempotency với ID ổn định

### 10.1. ID phải ổn định qua lần chạy

ID nên được tạo từ source ID, source version, chunker version, chunk index và content hash. Cùng một logical chunk trong cùng generation phải tạo cùng ID.

Ví dụ:

~~~java
String chunkId = sourceId + ":" + sourceVersion
        + ":" + chunkerVersion + ":" + chunkIndex
        + ":" + contentHash;

Document document = new Document(
        chunkId,
        chunkText,
        java.util.Map.of(
                "source_id", sourceId,
                "source_version", sourceVersion,
                "chunk_index", chunkIndex,
                "content_hash", contentHash
        )
);
~~~

Trong production, có thể hash các thành phần để ID gọn hơn và tránh lộ thông tin nội bộ. Không dùng ID ngẫu nhiên mới mỗi lần retry.

### 10.2. Xác minh semantics của backend

Các backend có thể khác nhau khi gặp ID trùng:

- Upsert thay thế bản ghi cùng ID.
- Insert báo duplicate key.
- Adapter tạo ID mới nếu không truyền ID.
- Một số thao tác chỉ cập nhật vector nhưng không thay metadata theo cách mong muốn.

Viết contract test để xác minh hành vi thực tế. Nếu backend không upsert theo ID, implement một thao tác native upsert hoặc kiểm tra tồn tại và reconcile trước khi retry. Kiểm tra cả metadata và content hash, không chỉ số lượng record.

### 10.3. Kiểm thử lần ghi thành công nhưng checkpoint chưa cập nhật

Mô phỏng:

1. Fake hoặc backend thật chấp nhận batch.
2. Checkpoint repository ném lỗi khi markWritten.
3. Worker kết thúc với trạng thái chưa xác nhận.
4. Worker mới reclaim sau lease expiry.
5. Worker mới gửi lại cùng ID.
6. Kiểm tra không có duplicate và checkpoint cuối cùng VERIFIED.

Đây là test bắt buộc cho pipeline có hai kho dữ liệu độc lập.

## 11. Kiểm thử khả năng tiếp tục sau khi process bị dừng

Một bài test resume hoàn chỉnh cần kiểm tra cả dữ liệu và trạng thái:

| Thời điểm dừng | Trạng thái trước restart | Kết quả mong đợi |
|---|---|---|
| Trước khi claim | PENDING | Worker mới claim bình thường |
| Sau claim, trước embedding | PROCESSING | Lease hết hạn rồi reclaim |
| Sau embedding, trước vector write | PROCESSING hoặc embedding staged | Dùng lại vector staged nếu có, sau đó ghi |
| Trong batch write | Kết quả không chắc chắn | Replay cùng ID hoặc reconcile từng record |
| Sau vector write, trước checkpoint | Vector có thể đã tồn tại, checkpoint chưa WRITTEN | Replay idempotent rồi cập nhật trạng thái |
| Sau WRITTEN, trước verification | WRITTEN | Chỉ chạy verification |
| Sau VERIFIED, trước job complete | Chunk đã xong | Tính lại trạng thái tổng và hoàn tất job |

Không dùng một biến lastProcessedIndex duy nhất nếu xử lý song song. Chunk 1 và 3 có thể hoàn thành trong khi chunk 2 lỗi; chỉ lưu chỉ số lớn nhất sẽ làm mất dấu khoảng trống. Lưu trạng thái theo chunk hoặc chỉ dùng watermark khi bảo đảm xử lý tuần tự và watermark chỉ tiến qua chuỗi liên tục đã hoàn tất.

## 12. Kiểm thử đồng thời và lease

Khi nhiều worker cùng xử lý một job, test cần xác minh:

- Một chunk chỉ có một lease hợp lệ tại một thời điểm.
- Worker A hết lease thì worker B có thể reclaim.
- Worker A quay lại muộn không thể ghi đè checkpoint của B.
- Lease token được kiểm tra khi complete/fail.
- Worker không thể cập nhật chunk bằng token cũ.
- Batch đang xử lý không bị claim trùng do race condition.

Có thể dùng hai thread và checkpoint database thật để tạo cạnh tranh. Với PostgreSQL, cơ chế claim có thể dựa trên row lock và SKIP LOCKED. Không chỉ test bằng mock vì mock không kiểm chứng transaction isolation và locking của database.

## 13. Kiểm thử tính đúng đắn của job tổng thể

Job chỉ được đánh dấu COMPLETED khi:

- Tất cả chunk bắt buộc trong manifest đã được ghi.
- Không còn chunk PENDING, PROCESSING hết hạn hoặc RETRYABLE_FAILED.
- Không còn PERMANENT_FAILED chưa được chấp nhận theo policy.
- Tất cả chunk đã đạt trạng thái verification mà job yêu cầu.
- Generation/corpus target đã sẵn sàng phục vụ.

Test các trường hợp:

- Một chunk lỗi vĩnh viễn: job không được báo hoàn tất.
- Một chunk đang được worker khác giữ lease: job chưa hoàn tất.
- Tất cả chunk WRITTEN nhưng chưa VERIFIED: job ở VERIFYING.
- Có chunk không còn trong source version mới: manifest/generation xử lý tombstone đúng.
- Job bị cancel: không nhận batch mới và không xóa dữ liệu đã commit ngoài policy.

## 14. Bảng test case đề xuất

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| NET-01 | Connect timeout tới embedding provider | Retry có giới hạn, ghi metric |
| NET-02 | Mất kết nối tới vector database | Batch không bị đánh dấu WRITTEN |
| NET-03 | Response bị mất sau khi backend ghi | Replay cùng ID không tạo duplicate |
| NET-04 | Backend restart giữa ingestion | Worker phục hồi và tiếp tục |
| RATE-01 | Embedding provider trả 429 | Tôn trọng Retry-After |
| RATE-02 | Vector backend resource exhausted | Giảm concurrency hoặc chờ quota |
| RATE-03 | Hết quota dài hạn | Dừng retry và báo vận hành |
| BATCH-01 | Một phần batch được ghi rồi timeout | Reconcile/replay, không mất chunk |
| BATCH-02 | Một record có metadata không hợp lệ | Cô lập record lỗi theo policy |
| BATCH-03 | Batch vượt payload limit | Chia nhỏ hoặc đánh dấu lỗi vĩnh viễn |
| RESUME-01 | Process chết sau claim | Lease hết hạn rồi reclaim |
| RESUME-02 | Process chết sau vector write | Replay idempotent và cập nhật checkpoint |
| RESUME-03 | Process chết sau WRITTEN | Chỉ chạy verification |
| RESUME-04 | Process chết sau VERIFIED | Hoàn tất job từ checkpoint |
| IDEM-01 | Ghi lại cùng chunk ID | Không tạo logical duplicate |
| IDEM-02 | Cùng ID nhưng content hash khác | Phát hiện version/payload conflict |
| CONC-01 | Hai worker claim đồng thời | Không cùng sở hữu một lease |
| CONC-02 | Worker cũ complete bằng lease token cũ | Update bị từ chối |
| JOB-01 | Còn chunk permanent failure | Job không COMPLETED nếu policy yêu cầu đủ chunk |

## 15. Kiểm thử quan sát và cảnh báo

Fault test cần xác minh không chỉ hành vi mà cả khả năng chẩn đoán:

- Retry count theo provider và backend.
- HTTP/gRPC status hoặc mã lỗi đã phân loại.
- Số batch đang chờ và độ trễ queue.
- Số chunk ở từng checkpoint state.
- Số lease hết hạn và số lần reclaim.
- Tỷ lệ batch partial/unknown outcome.
- Thời gian embedding, vector write và checkpoint update.
- Tỷ lệ job resume thành công.
- Số logical duplicate được phát hiện.

Log nên có job_id, source_id, chunk_id, batch_id, worker_id và attempt_count. Không log API key, access token hoặc payload tài liệu nhạy cảm.

Một cảnh báo hữu ích cần chỉ ra dịch vụ nào đang bị giới hạn, số job bị ảnh hưởng và thời gian gần nhất có tiến triển. Không phát cảnh báo cho từng lần retry thông thường nếu retry vẫn nằm trong policy; thay vào đó cảnh báo khi retry budget cạn, queue lag tăng hoặc job không tiến triển.

## 16. Quy trình chạy test trong CI

Có thể chia test thành các nhóm:

1. **Unit:** phân loại lỗi, retry policy, batch state transition, ID ổn định.
2. **Component:** mock EmbeddingModel/VectorStore để kiểm tra orchestration và checkpoint.
3. **Integration:** kết nối backend thật, kiểm tra add/search/delete/filter và duplicate ID.
4. **Fault injection:** network reset, latency, response loss, backend restart.
5. **Recovery:** dừng worker, khởi động lại và xác minh resume.
6. **Concurrency:** nhiều worker claim và hoàn tất cùng một job.

Unit và component test có thể chạy ở mọi pull request. Integration test chạy với backend container hoặc service test riêng. Fault injection và restart test có thể chạy theo lịch hoặc trước release nếu chi phí môi trường cao.

Mỗi test cần:

- Tạo dữ liệu riêng theo test ID.
- Có timeout cho test và cleanup.
- Không phụ thuộc thứ tự chạy.
- Ghi lại backend/version/index configuration.
- Dùng clock giả cho retry timing.
- Không gọi provider thật có tính phí trong unit test.
- Có test riêng xác minh adapter semantics cho từng vector backend.

## 17. Tiêu chí chấp nhận

Một pipeline chỉ được xem là đủ khả năng phục hồi khi:

- Lỗi transient được retry có giới hạn và có backoff/jitter.
- Lỗi auth/schema/validation không bị retry vô hạn.
- Rate limit được tôn trọng và không làm vượt quota thêm.
- Write có kết quả không rõ ràng được xử lý bằng reconcile hoặc replay idempotent.
- Batch partial không làm checkpoint đánh dấu sai.
- Process restart không làm mất manifest hoặc bỏ qua chunk.
- Hai worker không thể cùng hoàn tất một chunk bằng lease token cũ.
- Job không COMPLETED khi còn chunk bắt buộc chưa được ghi/xác minh.
- Có metric và log đủ để tìm ra provider/backend gây lỗi.
- Test chạy lại nhiều lần cho cùng kết quả và không để dữ liệu test sót lại.

## 18. Kết luận

Kiểm thử lỗi mạng, hạn mức, batch thất bại một phần và khả năng tiếp tục phải tập trung vào các cửa sổ lỗi giữa nhiều dịch vụ độc lập. Timeout không đồng nghĩa request chưa được xử lý; batch ném exception không đồng nghĩa mọi record đều chưa được ghi; và vector write thành công không đồng nghĩa checkpoint đã được cập nhật.

Với Spring AI, nên kiểm thử orchestration quanh EmbeddingModel và VectorStore bằng unit test có lỗi giả lập, integration test xác nhận semantics của backend, fault injection để tạo network failure và restart test dựa trên checkpoint bền vững. Retry phải có giới hạn, backoff, jitter và phân loại lỗi. Batch cần ID ổn định, cơ chế reconcile và checkpoint theo từng chunk để xử lý partial success.

Khi các test chứng minh được rằng pipeline không bỏ sót dữ liệu, không tạo logical duplicate, không đánh dấu job hoàn tất quá sớm và có thể resume sau restart, nhóm phát triển mới có cơ sở tin cậy để vận hành ingestion trong môi trường có lỗi mạng và quota thực tế.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring Framework – Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Toxiproxy](https://github.com/Shopify/toxiproxy)
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j – CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
