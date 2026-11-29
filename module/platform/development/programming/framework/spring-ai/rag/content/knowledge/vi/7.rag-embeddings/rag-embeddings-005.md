# Giới hạn độ dài đầu vào, batch và điều tiết tốc độ tạo embedding

Trong pipeline Retrieval-Augmented Generation (RAG), tạo embedding cho từng chunk là một bước có thể tiêu tốn thời gian và chi phí đáng kể. Khi nạp hàng nghìn hoặc hàng triệu chunk, ứng dụng phải xử lý giới hạn độ dài đầu vào của embedding model, giới hạn số lượng nội dung trong một request và hạn mức tốc độ của nhà cung cấp. Gửi từng chunk một làm tăng overhead; gửi một batch quá lớn có thể bị từ chối, timeout hoặc vượt quota.

Vì vậy, ứng dụng Spring AI cần kiểm soát đồng thời ba cấp độ: **kích thước từng input**, **kích thước mỗi batch** và **tốc độ gửi request**. Các giới hạn cụ thể phụ thuộc model, provider, tài khoản, region và cấu hình triển khai. Cần đọc tài liệu của model đang dùng, đo token theo tokenizer phù hợp và thiết kế cơ chế backpressure, retry cùng khả năng tiếp tục ingest sau lỗi.

Bài học thuộc chương **Embedding cho RAG** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt giới hạn token cho mỗi input với giới hạn số input và tổng token trong một request.
- Xây dựng batch có giới hạn theo số lượng phần tử và ngân sách token.
- Điều tiết request rate, token rate và số request đồng thời.
- Xử lý input quá dài, lỗi rate limit, timeout và retry an toàn.
- Tích hợp chiến lược batch với `EmbeddingModel` hoặc luồng `VectorStore` của Spring AI.
- Theo dõi throughput, độ trễ, token, chi phí và tỷ lệ lỗi để điều chỉnh cấu hình.

## 1. Ba nhóm giới hạn cần quản lý

Một embedding API có thể áp dụng nhiều loại giới hạn. Không nên gộp tất cả thành một con số “batch size”.

| Giới hạn | Phạm vi | Ví dụ tình huống | Cách kiểm soát |
|---|---|---|---|
| Độ dài mỗi input | Một văn bản được gửi để tạo một vector | Một chunk vượt số token tối đa của model | Đếm token theo tokenizer của model; chia lại chunk quá dài |
| Số input mỗi request | Số văn bản trong một lần gọi API | Request có quá nhiều phần tử | Giới hạn số phần tử trong batch |
| Tổng token mỗi request | Tổng token của tất cả input trong một request, nếu provider áp dụng | Mỗi input riêng lẻ hợp lệ nhưng tổng batch quá lớn | Dùng ngân sách token cho batch và chừa biên an toàn |
| Kích thước request | Kích thước payload hoặc giới hạn body | Metadata và nội dung khiến request quá lớn | Giới hạn payload, metadata và số phần tử |
| Request rate | Số request trong một khoảng thời gian | Gửi quá nhiều request trong một phút | Rate limiter theo request |
| Token rate | Số token được xử lý trong một khoảng thời gian | Một vài batch lớn làm vượt quota token | Rate limiter theo token hoặc ngân sách token |
| Concurrency | Số request đang xử lý cùng lúc | Nhiều worker đồng thời gây quá tải | Semaphore hoặc giới hạn worker |
| Quota theo kỳ | Tổng mức sử dụng theo ngày, tháng hoặc ngân sách tài khoản | Job ingest kéo dài làm hết quota | Theo dõi usage, đặt budget và lịch chạy |

Giới hạn có thể được tính theo model, project, organization, API key, region hoặc tài khoản. Một ứng dụng có nhiều instance cần phối hợp hạn mức ở phạm vi thực tế mà provider áp dụng; rate limiter cục bộ trên mỗi instance có thể khiến tổng tốc độ vượt quota.

**Lưu ý:** Giới hạn context của chat model không phải giới hạn input của embedding model. Hai model có thể có tokenizer, giới hạn token và quota khác nhau. Hãy tra thông số đúng embedding model và endpoint đang gọi.

## 2. Đếm token thay vì ước lượng bằng ký tự

Giới hạn đầu vào của model thường được tính bằng token. Token không tương đương một ký tự, một từ hoặc một byte. Một từ tiếng Việt có dấu, một URL, một đoạn mã và một chuỗi ký hiệu có thể được tách thành số token rất khác nhau.

Ví dụ, hai đoạn văn có cùng độ dài ký tự nhưng có thể có số token khác nhau:

```text
"Tài liệu hướng dẫn sử dụng hệ thống."
"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
```

Do đó, quy tắc như “mỗi chunk tối đa 4.000 ký tự” không bảo đảm chunk nằm trong giới hạn token. Đếm token theo tokenizer tương ứng với model là cách đáng tin cậy hơn. Nếu provider cung cấp endpoint hoặc thư viện đếm token chính thức, hãy ưu tiên cách đó. Nếu không, dùng tokenizer tương thích và đặt giới hạn thấp hơn mức tối đa để có khoảng dự phòng.

Khi đếm token, cần xác định chính xác phần nội dung được gửi đến API. Nếu adapter thêm instruction, prefix, task marker hoặc nội dung khác, token thực tế có thể nhiều hơn số token của `Document.getText()`.

### 2.1. Giới hạn trên mỗi input

Giả sử embedding model cho phép tối đa `Tmax` token cho mỗi input. Mỗi chunk phải thỏa:

\[
\operatorname{tokens}(chunk_i) \leq T_{max} - margin
\]

Trong đó `margin` là phần dự phòng cho khác biệt tokenizer, prefix hoặc cách provider tính token. Không đặt `margin` bằng 0 nếu bộ đếm token của ứng dụng chỉ là ước lượng.

Nếu chunk vượt giới hạn:

1. Chia lại theo heading, đoạn văn, câu hoặc ranh giới ngữ nghĩa.
2. Giữ metadata nguồn và vị trí cho các chunk con.
3. Kiểm tra lại token count của từng chunk con.
4. Nếu một đơn vị không thể chia hợp lý, đưa vào hàng chờ xử lý thủ công hoặc chính sách ngoại lệ đã định nghĩa.

Không nên cắt chuỗi tại một vị trí ký tự cố định hoặc âm thầm truncate phần cuối. Cách đó có thể làm mất điều kiện, ngoại lệ hoặc phần kết luận quan trọng trong tài liệu.

### 2.2. Giới hạn tổng token trong batch

Nếu provider giới hạn tổng token của một request, một batch cần thỏa đồng thời:

\[
\sum_{i=1}^{n} \operatorname{tokens}(chunk_i) \leq T_{batch}
\]

và:

\[
n \leq N_{batch}
\]

Trong đó `Tbatch` là ngân sách token nội bộ cho mỗi request và `Nbatch` là số input tối đa trong một batch. Ngay cả khi provider chỉ công bố giới hạn số input, ứng dụng vẫn có thể đặt `Tbatch` thấp hơn để kiểm soát payload, độ trễ và chi phí.

## 3. Batch là gì và vì sao nên dùng?

Batch gom nhiều input vào một request embedding. Thay vì gọi API một lần cho mỗi chunk, ứng dụng gửi một nhóm chunk cùng lúc. Điều này thường giảm overhead mạng và tận dụng tốt hơn khả năng xử lý theo lô của provider.

Batch quá nhỏ có thể làm tăng số request và overhead. Batch quá lớn có thể vượt giới hạn request, tăng độ trễ, tăng bộ nhớ tạm và khiến một lỗi ảnh hưởng đến nhiều chunk hơn. Mục tiêu là chọn batch đủ lớn để có throughput tốt nhưng vẫn nằm trong giới hạn và có thể retry, ghi nhận tiến độ dễ dàng.

Batch cần được giới hạn theo ít nhất hai chiều:

- **Số lượng input:** ví dụ tối đa `Nbatch` văn bản trong một request.
- **Tổng token ước tính:** ví dụ tối đa `Tbatch` token cho tất cả văn bản trong request.

Kích thước byte của payload cũng có thể là một giới hạn riêng. Nếu metadata lớn hoặc nội dung chứa nhiều ký tự đa byte, số byte không thể suy ra chính xác từ số token.

## 4. Xây dựng batch theo số input và token

Giả sử pipeline đã có danh sách `Chunk` với ID, text và metadata. Batcher sẽ thêm chunk vào batch hiện tại cho đến khi thêm phần tử tiếp theo làm vượt một trong hai ngưỡng.

Ví dụ mô hình dữ liệu:

```java
record Chunk(String id, String text, Map<String, Object> metadata) {}
```

Ví dụ batcher đơn giản:

```java
static List<List<Chunk>> createBatches(
        List<Chunk> chunks,
        int maxItems,
        int maxTokens,
        ToIntFunction<String> tokenCounter) {

    List<List<Chunk>> batches = new ArrayList<>();
    List<Chunk> current = new ArrayList<>();
    int currentTokens = 0;

    for (Chunk chunk : chunks) {
        int tokens = tokenCounter.applyAsInt(chunk.text());

        if (tokens > maxTokens) {
            throw new IllegalArgumentException(
                "Chunk vượt ngân sách batch: " + chunk.id());
        }

        boolean itemLimitReached = current.size() >= maxItems;
        boolean tokenLimitReached = currentTokens + tokens > maxTokens;

        if (!current.isEmpty() && (itemLimitReached || tokenLimitReached)) {
            batches.add(List.copyOf(current));
            current.clear();
            currentTokens = 0;
        }

        current.add(chunk);
        currentTokens += tokens;
    }

    if (!current.isEmpty()) {
        batches.add(List.copyOf(current));
    }

    return batches;
}
```

`tokenCounter` phải sử dụng tokenizer phù hợp với embedding model. `maxTokens` trong ví dụ là ngân sách batch do ứng dụng đặt; trong hệ thống thực tế cần bảo đảm từng chunk cũng thỏa giới hạn input riêng của model. Batcher cũng cần kiểm tra `maxItems` và `maxTokens` là số dương, đồng thời xử lý chunk rỗng theo chính sách ingest.

Ví dụ minh họa:

| Chunk | Token ước tính | Batch |
|---|---:|---|
| A | 300 | 1 |
| B | 450 | 1 |
| C | 200 | 1 |
| D | 500 | 2 |
| E | 350 | 2 |

Nếu `maxTokens=1.000` và `maxItems=3`, batch 1 chứa A, B, C với tổng 950 token; batch 2 chứa D, E với tổng 850 token. Các số chỉ dùng để minh họa cách đóng batch.

Một batcher production có thể bổ sung giới hạn byte, thời gian chờ gom batch, ưu tiên job và khả năng tách batch khi provider trả lỗi do kích thước. Nếu một chunk đơn lẻ đã vượt `maxTokens`, cần xử lý chunk đó trước khi đưa vào batch.

## 5. Tích hợp batch với Spring AI

Spring AI cung cấp abstraction `EmbeddingModel` để ứng dụng tạo embedding và `VectorStore` để lưu, tìm kiếm các `Document`. Cần phân biệt hai cách sử dụng:

1. Gọi `EmbeddingModel` trực tiếp khi ứng dụng muốn điều khiển rõ batch input, nhận vector và điều phối bước lưu trữ của riêng mình.
2. Gọi `VectorStore.add(List<Document>)` khi vector store được cấu hình để tự tạo embedding cho các document. Khi đó việc batching có thể nằm trong vector store hoặc embedding provider adapter; không nên giả định một lần gọi `add` tương ứng chính xác một request API.

### 5.1. Gọi `EmbeddingModel` với danh sách input

API của Spring AI cho phép tạo embedding cho văn bản; các overload cụ thể có thể thay đổi theo release. Với phiên bản cung cấp overload danh sách, một batch có thể được gửi như sau:

```java
List<String> texts = batch.stream()
    .map(Chunk::text)
    .toList();

List<float[]> vectors = embeddingModel.embed(texts);

if (vectors.size() != batch.size()) {
    throw new IllegalStateException("Số vector không khớp số input");
}
```

Sau khi nhận vector, ứng dụng cần ghép mỗi vector với đúng chunk ID, kiểm tra chiều vector và ghi vào kho lưu trữ hỗ trợ lưu vector đã tính sẵn. Nếu provider trả kết quả có chỉ số input, hãy dùng chỉ số đó để ghép thay vì dựa vào giả định thứ tự khi API không bảo đảm.

Không gọi `embeddingModel.embed(...)` rồi đưa lại các `Document` nguyên bản vào `VectorStore.add(...)` nếu adapter của vector store sẽ tự tạo embedding lần nữa. Làm vậy có thể tạo embedding trùng và phát sinh chi phí gấp đôi. Hãy chọn một đường đi: vector store tự embed, hoặc ứng dụng tự embed và dùng cơ chế lưu vector đã có sẵn mà hạ tầng hỗ trợ.

### 5.2. Để `VectorStore` quản lý embedding

Với luồng đơn giản, ứng dụng có thể tạo batch `Document` rồi gọi:

```java
vectorStore.add(batchDocuments);
```

Phương thức này thường nhận các `Document` và vector store sử dụng embedding model được cấu hình để tạo vector trước khi lưu. Cần xem tài liệu của implementation cụ thể để biết giới hạn batch, cơ chế chia request, retry và hỗ trợ metadata filter. Nếu muốn kiểm soát chặt rate limit hoặc batch size, có thể đặt một service ingest bao quanh lời gọi này hoặc dùng luồng embedding trực tiếp.

Không phải mọi vector store hoặc provider adapter đều có cùng cách xử lý batch. Kiểm tra phiên bản Spring AI, implementation được chọn và cấu hình provider trước khi dựa vào hành vi nội bộ.

## 6. Điều tiết tốc độ: request rate, token rate và concurrency

Batching kiểm soát lượng dữ liệu trong một request. Rate limiting kiểm soát tốc độ gửi request theo thời gian. Hai cơ chế bổ sung cho nhau.

Ví dụ provider có thể áp dụng:

- tối đa `R` request trong một phút;
- tối đa `T` token trong một phút;
- tối đa `C` request đang chạy đồng thời.

Một worker gửi batch 500 token có thể tuân thủ request rate nhưng vẫn tiêu thụ token rate nhanh nếu batch được gửi liên tục. Ngược lại, batch rất nhỏ có thể không vượt token rate nhưng vượt request rate do số lần gọi quá nhiều.

### 6.1. Token bucket

Token bucket là thuật toán phổ biến để giới hạn tốc độ. Một bucket có dung lượng tối đa và được nạp lại theo tốc độ xác định. Mỗi request tiêu thụ một số token quota tương ứng; nếu bucket không đủ, request phải chờ hoặc bị từ chối.

Có thể sử dụng hai bộ giới hạn độc lập:

- Một bucket tính theo số request.
- Một bucket tính theo số token ước tính của batch.

Trước khi gửi batch, ứng dụng xin quyền từ cả hai limiter. Chỉ khi cả hai cho phép mới gửi request. Với nhiều instance, limiter nên được chia sẻ hoặc phối hợp qua một hệ thống phân tán để tổng tốc độ của tất cả instance không vượt quota chung.

### 6.2. Giới hạn concurrency

Rate limiter không tự giới hạn số request đang chờ phản hồi. Nếu request có độ trễ cao, nhiều worker có thể đồng thời giữ payload và bộ nhớ tạm. Dùng semaphore, bounded executor hoặc giới hạn số worker để kiểm soát concurrency.

Khi hàng đợi đầy, hệ thống cần backpressure: tạm dừng nhận thêm công việc, ghi trạng thái chờ hoặc giảm tốc độ producer. Tránh dùng hàng đợi không giới hạn khiến ứng dụng hết bộ nhớ khi provider chậm.

### 6.3. Cấu hình theo hạn mức thực tế

Không đặt limiter bằng đúng quota công bố mà không có dự phòng. Các job khác, retry, người dùng online hoặc instance khác có thể cùng sử dụng quota. Bắt đầu với mức thấp hơn, quan sát 429, độ trễ và throughput, sau đó tăng dần khi có số liệu.

Nếu provider áp dụng quota theo model, mỗi model có thể cần limiter riêng. Nếu quota áp dụng theo project hoặc organization, các model dùng chung quota phải được tính vào một limiter chung theo đúng phạm vi.

## 7. Retry khi gặp rate limit và lỗi tạm thời

Provider có thể trả lỗi `429 Too Many Requests` khi vượt rate limit hoặc quota tạm thời. Một số lỗi `5xx`, timeout hoặc lỗi kết nối cũng có thể tạm thời. Không nên retry mọi lỗi theo cùng một cách.

| Loại lỗi | Cách xử lý gợi ý |
|---|---|
| HTTP 429 | Đọc `Retry-After` nếu có; chờ và giảm tốc độ hoặc giảm concurrency |
| HTTP 5xx | Retry có giới hạn với exponential backoff và jitter |
| Timeout hoặc lỗi mạng | Retry có giới hạn; kiểm tra request có thể đã được provider xử lý hay chưa |
| Input vượt giới hạn | Chia lại chunk hoặc đưa vào hàng chờ xử lý; không retry nguyên request |
| Request sai cấu trúc hoặc tham số không hợp lệ | Sửa dữ liệu hoặc cấu hình; retry nguyên trạng thường không có ích |
| Authentication hoặc permission error | Kiểm tra credential và quyền; không lặp request liên tục |
| Quota hết theo kỳ | Tạm dừng job, cảnh báo hoặc chờ kỳ quota tiếp theo; backoff ngắn không giải quyết được |

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại. Jitter thêm độ ngẫu nhiên để nhiều worker không đồng loạt gửi lại cùng lúc.

```text
delay = min(maxDelay, baseDelay * 2^attempt)
wait  = random(0, delay)
```

Nếu response có `Retry-After`, hãy tôn trọng giá trị đó theo hợp đồng của provider và kết hợp giới hạn retry nội bộ. Đặt số lần retry tối đa, tổng thời gian retry tối đa và trạng thái lỗi cuối cùng. Không giữ một thread HTTP của người dùng trong thời gian chờ retry dài; ingest nên chạy dưới dạng job nền có thể tiếp tục.

### 7.1. Không retry lỗi dữ liệu

Input quá dài, chuỗi không hợp lệ, model không hỗ trợ hoặc request sai cấu trúc là lỗi cần sửa đầu vào hoặc cấu hình. Retry cùng payload không giải quyết được vấn đề và còn tiêu tốn quota.

### 7.2. Xử lý timeout và kết quả không chắc chắn

Nếu client timeout sau khi gửi request, không phải lúc nào cũng biết provider đã xử lý request hay chưa. Tạo embedding thường không làm thay đổi trạng thái nghiệp vụ của provider, nhưng bước lưu vector của ứng dụng có thể bị lặp. Dùng ID chunk ổn định và thao tác upsert hoặc ghi idempotent để retry không tạo bản ghi trùng.

## 8. Chia nhỏ batch khi request thất bại

Nếu batch bị từ chối do vượt giới hạn kích thước, có thể chia batch thành hai phần và thử lại từng phần, nhưng chỉ khi lỗi xác định là do batch size hoặc payload. Không dùng chiến lược chia đôi cho lỗi authentication hoặc quota hết theo kỳ.

```text
process(batch):
    try:
        embed(batch)
    catch BatchTooLarge:
        if batch contains one item:
            mark item as oversized
        else:
            split batch into left and right
            process(left)
            process(right)
```

Với một input đơn lẻ vượt giới hạn, cần chia nội dung thành chunk con theo cấu trúc. Chia batch chỉ giải quyết số lượng hoặc tổng payload; nó không làm một input quá dài trở nên hợp lệ.

Khi chia batch, giữ ID và metadata của từng chunk để có thể ghép vector đúng nguồn. Ghi nhận batch cha, batch con, số lần thử và nguyên nhân chia để điều tra các tài liệu thường xuyên gây lỗi.

## 9. Xử lý lỗi từng phần và lưu tiến độ ingest

Một batch có thể thất bại toàn bộ, hoặc API có thể trả kết quả từng phần tùy provider. Ứng dụng cần hiểu rõ hợp đồng response và không giả định mọi phần tử luôn thành công cùng lúc.

Quy trình an toàn:

1. Gán ID ổn định cho từng chunk dựa trên tài liệu, phiên bản và vị trí.
2. Ghi trạng thái chờ embedding cho các chunk.
3. Gửi batch và kiểm tra số vector, thứ tự hoặc index của từng kết quả.
4. Chỉ đánh dấu chunk thành công sau khi vector đã được ghi bền vững vào vector store.
5. Ghi riêng chunk thất bại cùng mã lỗi và số lần thử.
6. Khi job chạy lại, chỉ xử lý chunk chưa hoàn thành hoặc cần tái tạo.

Nếu ghi vector thành công nhưng cập nhật trạng thái job thất bại, lần chạy lại có thể ghi trùng. Dùng ID ổn định và upsert theo ID nếu vector store hỗ trợ; nếu không, cần cơ chế đối soát trước khi insert.

Không đánh dấu toàn bộ tài liệu là hoàn thành chỉ vì một batch đầu tiên thành công. Trạng thái tài liệu cần phản ánh tất cả chunk bắt buộc đã được xử lý, kiểm tra và lưu thành công.

## 10. Chọn batch size và throughput

Batch size tối ưu phụ thuộc độ dài trung bình của chunk, giới hạn provider, độ trễ mạng, concurrency, kích thước payload và khả năng của vector store.

Một quy trình điều chỉnh thực tế:

1. Bắt đầu với batch nhỏ và concurrency thấp.
2. Đo thời gian xử lý mỗi batch, token sử dụng, số input thành công và số lỗi.
3. Tăng số input hoặc token budget từng bước, giữ trong giới hạn được công bố.
4. Quan sát tỷ lệ 429, timeout, 5xx và độ trễ p95/p99.
5. Điều chỉnh concurrency để tăng throughput mà không làm hàng đợi hoặc bộ nhớ tăng mất kiểm soát.
6. Chạy thử trên dữ liệu đại diện gồm chunk ngắn, chunk dài, tiếng Việt, bảng và nội dung có cấu trúc.

Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Chunks per second | Số chunk hoàn tất mỗi giây |
| Tokens per second / minute | Tốc độ xử lý token thực tế |
| Requests per minute | Số request gửi đến provider |
| Batch utilization | Mức sử dụng trung bình so với giới hạn batch |
| p50 / p95 / p99 latency | Phân bố độ trễ của request hoặc batch |
| 429 rate | Tỷ lệ request bị rate limit |
| Retry rate | Tỷ lệ request phải gửi lại |
| Failure rate | Tỷ lệ chunk không được embedding thành công |
| Cost per 1,000 chunks | Chi phí tương đối để xử lý một lượng chunk |
| Queue depth and age | Số job chờ và thời gian chờ lâu nhất |

Throughput cao nhưng 429 tăng liên tục không phải cấu hình ổn định. Cần tối ưu thông lượng hoàn tất thành công, độ trễ và chi phí trong điều kiện quota thực tế.

## 11. Ví dụ điều phối batch trong một job ingest

Giả sử ứng dụng nhận 20.000 chunk từ một đợt cập nhật tài liệu. Job có thể hoạt động theo luồng:

```mermaid
flowchart TD
    A[Danh sách chunk chờ xử lý] --> B[Đếm token từng chunk]
    B --> C{Chunk có vượt giới hạn input?}
    C -->|Có| D[Chia chunk theo cấu trúc]
    D --> B
    C -->|Không| E[Đưa vào batch theo item và token budget]
    E --> F[Rate limiter request và token]
    F --> G[Giới hạn concurrency]
    G --> H[Embedding provider]
    H --> I{Kết quả}
    I -->|Thành công| J[Kiểm tra vector và lưu theo ID]
    I -->|429 hoặc lỗi tạm thời| K[Backoff, jitter, retry có giới hạn]
    K --> F
    I -->|Lỗi input| L[Đánh dấu lỗi dữ liệu]
    J --> M[Cập nhật tiến độ ingest]
    L --> M
```

Một job thực tế nên lưu trạng thái ở nơi bền vững thay vì chỉ giữ trong bộ nhớ. Nếu ứng dụng restart, job có thể tiếp tục từ các chunk chưa hoàn tất. Trạng thái cần phân biệt `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `RETRY_WAIT` và `FAILED_PERMANENT` hoặc các trạng thái tương đương của hệ thống.

## 12. Tối ưu chi phí và tránh tạo embedding lặp

Chi phí embedding thường liên quan đến tổng token được gửi và số lần xử lý. Một số chiến lược giúp giảm chi phí:

- Chỉ tạo embedding cho tài liệu mới hoặc phần nội dung thay đổi.
- Dùng hash nội dung đã chuẩn hóa cùng ID tài liệu, phiên bản, chunker và embedding model để nhận diện chunk không đổi.
- Cache embedding theo khóa gồm model/version, cấu hình embedding, normalization và nội dung; không dùng cache chung giữa model có vector space khác nhau.
- Loại nội dung rỗng, header/footer lặp và bản sao trùng lặp trước khi tạo embedding.
- Chọn chunk size phù hợp để tránh tạo quá nhiều chunk rất nhỏ hoặc chunk dài bị từ chối.
- Gom batch để giảm overhead request nhưng vẫn tuân thủ token budget.
- Theo dõi chi phí theo tenant, nguồn tài liệu và job để nhận biết bất thường.

Không tái sử dụng embedding chỉ dựa trên text nếu model hoặc cấu hình embedding đã thay đổi. Vector từ hai model khác nhau thường không nằm trong cùng không gian biểu diễn. Nếu đổi embedding model hoặc dimension, cần lập kế hoạch re-embedding và re-index, thường trong một collection hoặc namespace riêng rồi chuyển truy xuất sau khi kiểm tra.

## 13. Quan sát pipeline và bảo vệ dữ liệu

Để điều tra vấn đề batch và quota, mỗi job nên có `ingestionJobId`, `batchId`, model identifier, số input, tổng token ước tính, thời điểm bắt đầu/kết thúc, attempt và kết quả. Có thể gắn trace ID xuyên suốt bước parse, chunk, embedding và ghi vector.

Các thông tin nên quan sát:

- Token count lớn nhất, trung bình và phân vị của từng chunk.
- Kích thước batch theo số input, token và byte.
- Số request chờ limiter, thời gian chờ quota và concurrency hiện tại.
- Mã lỗi provider, retry-after, số lần retry và thời gian backoff.
- Số chunk đã embed, đã lưu, đang chờ và thất bại.
- Thời gian và chi phí theo model, tenant hoặc loại nguồn.

Không cần ghi toàn bộ văn bản tài liệu vào log để theo dõi batch. Dùng ID, kích thước, hash và metadata vận hành cần thiết. Nội dung tài liệu có thể chứa dữ liệu cá nhân hoặc bí mật; log và trace cần có chính sách truy cập, thời hạn lưu và che giấu phù hợp.

Nếu nhiều tenant dùng chung quota, cần phân bổ ngân sách công bằng để một job ingest lớn không chiếm hết tài nguyên của các yêu cầu trực tuyến. Có thể dùng queue theo tenant, weighted fair scheduling hoặc quota riêng theo workload. Tách traffic ingest và query cũng giúp kiểm soát độ trễ của ứng dụng khi có đợt nạp dữ liệu lớn.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chunk dưới một số ký tự cố định luôn hợp lệ | Giới hạn model tính theo token; cần tokenizer phù hợp và khoảng dự phòng |
| Batch càng lớn càng nhanh | Batch lớn có thể vượt giới hạn, tăng độ trễ và làm retry tốn kém |
| Giới hạn input và batch là một | Một input có thể quá dài dù batch chỉ có một phần tử; batch có thể quá lớn dù từng input đều hợp lệ |
| Chỉ cần giới hạn số request mỗi phút | Provider có thể giới hạn đồng thời request rate, token rate, concurrency và quota theo kỳ |
| Mọi lỗi đều có thể retry | Lỗi input, auth hoặc cấu hình cần sửa nguyên nhân; retry chỉ phù hợp với lỗi tạm thời |
| `VectorStore.add` luôn gửi một request embedding duy nhất | Cách batch phụ thuộc vector store và provider adapter; cần kiểm tra implementation cụ thể |
| Có thể embed thủ công rồi gọi `VectorStore.add` như bình thường | Vector store có thể embed lại; cần chọn đường lưu vector đã tính sẵn nếu muốn tự embed |
| Đổi embedding model chỉ cần cập nhật cấu hình | Cần xem xét dimension và không gian vector; thường phải re-embed và re-index dữ liệu |

## 15. Checklist triển khai

- [ ] Đã xác định giới hạn token trên mỗi input của embedding model.
- [ ] Đã xác định giới hạn số input, tổng token và kích thước payload mỗi request.
- [ ] Đã xác định request rate, token rate, concurrency và quota theo kỳ.
- [ ] Đã dùng tokenizer phù hợp để đếm token; có margin an toàn.
- [ ] Batcher giới hạn đồng thời số input và tổng token.
- [ ] Chunk quá dài được chia theo cấu trúc và giữ metadata nguồn.
- [ ] Có rate limiter, bounded concurrency và backpressure.
- [ ] Retry có giới hạn, exponential backoff, jitter và tôn trọng `Retry-After`.
- [ ] Lỗi input và lỗi cấu hình không bị retry vô hạn.
- [ ] ID chunk ổn định và bước ghi vector có thể chạy lại an toàn.
- [ ] Đã kiểm tra cách batch thực tế của Spring AI provider adapter hoặc `VectorStore` đang dùng.
- [ ] Đã theo dõi throughput, latency, 429, retry, token và chi phí.
- [ ] Log và trace không làm lộ nội dung tài liệu nhạy cảm.

Giới hạn input, batch và tốc độ là ba lớp kiểm soát khác nhau trong pipeline embedding. Với Spring AI, hãy xác định rõ đang để `EmbeddingModel` hay `VectorStore` quản lý việc tạo vector, sau đó đặt giới hạn token và số input, điều tiết request cùng concurrency, và lưu tiến độ theo ID ổn định. Cấu hình tốt giúp ingest có throughput ổn định, kiểm soát chi phí và có thể phục hồi khi provider giới hạn tốc độ hoặc gặp lỗi tạm thời.
