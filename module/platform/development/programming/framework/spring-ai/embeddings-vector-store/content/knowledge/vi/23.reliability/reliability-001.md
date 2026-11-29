# Phân loại lỗi từ mô hình embeddings, mạng, dữ liệu và kho vector

Một hệ thống Spring AI dùng embedding và VectorStore đi qua nhiều thành phần: đọc tài liệu, chuẩn hóa và chia chunk, gọi EmbeddingModel, truyền dữ liệu qua mạng, ghi vào kho vector rồi truy vấn để lấy ngữ cảnh cho RAG. Khi một request thất bại, thông báo lỗi cuối cùng đôi khi chỉ cho biết thao tác tổng thể không thành công. Nếu không xác định được lỗi bắt đầu ở thành phần nào, đội phát triển dễ retry sai chỗ, che giấu sự cố hoặc làm dữ liệu trong kho vector không nhất quán.

Phân loại lỗi theo bốn ranh giới **EmbeddingModel, mạng, dữ liệu và VectorStore** giúp xác định nguyên nhân, mức độ ảnh hưởng và hành động phù hợp. Lỗi quota của provider cần xử lý khác lỗi timeout mạng; dữ liệu sai định dạng cần đưa vào vùng cách ly thay vì retry vô hạn; lỗi schema hoặc sai số chiều vector cần sửa cấu hình trước khi ghi tiếp. Việc phân loại tốt cũng giúp theo dõi độ tin cậy của ingestion và retrieval bằng các chỉ số có ý nghĩa.

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, các thành phần EmbeddingModel, Document và VectorStore là những ranh giới chính để quan sát và xử lý lỗi. Mỗi backend và provider có exception cụ thể khác nhau, vì vậy ứng dụng nên chuẩn hóa lỗi tại ranh giới tích hợp thay vì để logic nghiệp vụ phụ thuộc vào tên exception của một nhà cung cấp.

## 1. Nhìn lỗi theo các giai đoạn của pipeline

Một pipeline điển hình có thể chia thành các giai đoạn:

1. **Đọc nguồn:** lấy file, URL, bản ghi hoặc nội dung từ hệ thống nghiệp vụ.
2. **Xử lý dữ liệu:** giải mã, chuẩn hóa, trích xuất văn bản, chia chunk và tạo metadata.
3. **Tạo embedding:** gửi văn bản tới EmbeddingModel để nhận vector.
4. **Ghi vector:** lưu ID, nội dung, embedding và metadata vào VectorStore.
5. **Truy vấn:** tạo embedding cho câu hỏi, thực hiện similarity search và lọc kết quả.
6. **Dùng ngữ cảnh:** kiểm tra tài liệu, tạo prompt và gọi mô hình sinh câu trả lời.

Phạm vi bài này tập trung vào bốn nhóm lỗi của mô hình embedding, mạng, dữ liệu và kho vector. Lỗi ở mô hình sinh câu trả lời hoặc logic nghiệp vụ phía trên có thể được phân loại riêng, nhưng cần giữ trace liên kết để biết nó xuất hiện sau retrieval.

| Giai đoạn | Thành phần chính | Nhóm lỗi thường gặp |
|---|---|---|
| Đọc và xử lý nguồn | Parser, loader, chunker | Dữ liệu |
| Tạo embedding | EmbeddingModel và provider | Mô hình embeddings, mạng |
| Ghi vector | VectorStore, driver, database | VectorStore, mạng, dữ liệu |
| Tìm kiếm | SearchRequest, index, filter | VectorStore, dữ liệu, mạng |
| Truyền giữa các thành phần | HTTP, DNS, TLS, connection pool | Mạng |

Nên ghi nhận stage ngay khi bắt đầu và kết thúc thao tác. Nếu chỉ ghi một log chung như “ingestion failed”, rất khó biết cần kiểm tra parser, provider hay database trước.

## 2. Phân loại theo nguyên nhân và khả năng phục hồi

Ngoài nhóm thành phần gây lỗi, cần phân loại theo khả năng phục hồi:

- **Transient:** lỗi tạm thời, có khả năng thành công khi thử lại sau một khoảng chờ, ví dụ timeout ngắn hoặc dịch vụ tạm quá tải.
- **Permanent:** lỗi không thể khắc phục bằng retry cùng đầu vào, ví dụ API key sai, request không hợp lệ, metadata sai kiểu hoặc vector sai số chiều.
- **Configuration:** cấu hình endpoint, model, index, quyền truy cập hoặc schema không đúng; cần sửa cấu hình trước khi chạy lại.
- **Data-dependent:** chỉ một nguồn hoặc một chunk gây lỗi; cần cách ly, sửa dữ liệu hoặc xử lý lại riêng.
- **Unknown:** chưa đủ bằng chứng để kết luận; cần giữ nguyên thông tin gốc, correlation ID và phân tích thêm.

Không nên ánh xạ mọi exception thành một trong hai trạng thái thành công/thất bại rồi retry toàn bộ. Một lỗi có thể vừa thuộc nhóm mạng vừa là transient; lỗi kết nối TLS do chứng thư hết hạn lại là lỗi cấu hình cần sửa, không phải transient.

## 3. Nhóm lỗi từ EmbeddingModel

EmbeddingModel nhận văn bản và trả về vector. Lỗi ở ranh giới này có thể xuất hiện trước khi VectorStore được gọi, vì vậy cần phân biệt rõ lỗi tạo embedding với lỗi ghi dữ liệu.

### 3.1. Xác thực và quyền truy cập provider

Dấu hiệu thường gặp:

- API key không hợp lệ hoặc đã bị thu hồi.
- Tài khoản không có quyền dùng model được yêu cầu.
- Endpoint hoặc deployment name không tồn tại.
- Provider từ chối model hoặc tính năng không được bật.

Đây thường là lỗi permanent hoặc configuration. Retry liên tục không làm API key hợp lệ hơn và còn có thể làm tăng số request thất bại. Kiểm tra secret, tên model/deployment, quyền tài khoản và endpoint theo tài liệu provider.

Không ghi API key, Authorization header hoặc URL chứa token vào log. Log mã lỗi, provider, model, operation và request ID đã được làm sạch.

### 3.2. Quota, rate limit và giới hạn sử dụng

Provider có thể từ chối request khi:

- Vượt số request mỗi phút.
- Vượt token hoặc ký tự cho phép trong một khoảng thời gian.
- Hết quota hoặc số dư.
- Vượt giới hạn đồng thời.
- Gửi batch quá lớn.

Rate limit có thể là transient nếu quota được làm mới theo thời gian; quota cạn hoặc billing bị khóa có thể cần hành động quản trị. Nếu provider trả thời gian chờ như Retry-After, hãy tôn trọng giá trị đó và giới hạn retry. Nếu provider không đưa ra thời gian, dùng exponential backoff có jitter.

Giảm kích thước batch hoặc concurrency có thể giúp xử lý giới hạn thông lượng. Tuy nhiên, không chia một request quá lớn thành hàng nghìn request nhỏ mà không kiểm soát tổng request rate.

### 3.3. Request không hợp lệ

Các nguyên nhân:

- Nội dung rỗng hoặc chỉ có khoảng trắng.
- Đầu vào vượt giới hạn token hoặc kích thước.
- Encoding hoặc ký tự không được hỗ trợ.
- Cấu hình tham số không hợp lệ.
- Model không hỗ trợ kiểu input hoặc tùy chọn được gửi.

Đây thường là lỗi dữ liệu hoặc validation. Kiểm tra đầu vào trước khi gọi provider, ghi nhận sourceId/chunkId và lý do validation, sau đó cách ly chunk lỗi. Không retry cùng payload không hợp lệ.

### 3.4. Lỗi phản hồi và chất lượng vector

Provider có thể trả lỗi nội bộ, phản hồi thiếu dữ liệu hoặc số chiều không đúng với cấu hình mong đợi. Một số lỗi chỉ xuất hiện khi đọc response hoặc chuyển đổi sang kiểu vector mà ứng dụng sử dụng.

Kiểm tra:

- Response có số embedding đúng với số input hay không.
- Mỗi vector có số chiều như model đã cấu hình hay không.
- Các phần tử có giá trị hữu hạn, không phải NaN hoặc Infinity hay không.
- Model và phiên bản model có đúng với manifest của dữ liệu hay không.
- Vector truy vấn có cùng không gian embedding với vector đã lưu hay không.

Không chỉ kiểm tra số chiều. Hai model khác nhau có thể cùng tạo vector 1.536 chiều nhưng không có nghĩa vector của chúng tương thích để so sánh trực tiếp.

## 4. Nhóm lỗi mạng

Lỗi mạng có thể xảy ra khi ứng dụng gọi embedding provider hoặc kết nối tới Redis, PostgreSQL/PGvector và các vector database khác.

### 4.1. DNS và kết nối TCP

Dấu hiệu:

- Hostname không phân giải được.
- Connection refused.
- Connection timeout.
- Route hoặc firewall chặn kết nối.
- Dịch vụ đích chưa khởi động hoặc đang failover.

Kiểm tra hostname, port, DNS, network policy, security group, firewall và trạng thái dịch vụ. Connection refused thường cho thấy host có thể tới được nhưng không có dịch vụ lắng nghe ở port đó hoặc kết nối bị từ chối. Timeout có thể do route, firewall drop packet, server quá tải hoặc timeout client không phù hợp.

Không coi mọi lỗi kết nối là lỗi ứng dụng. Ghi rõ endpoint logic, thời gian kết nối, stage và loại lỗi, nhưng không log thông tin xác thực.

### 4.2. TLS và chứng thư

Lỗi TLS có thể do:

- Dùng sai port TLS.
- CA chưa được tin cậy.
- Chứng thư hết hạn.
- Hostname không khớp Subject Alternative Name.
- Thiếu client certificate khi dịch vụ yêu cầu mutual TLS.
- Phiên bản TLS hoặc cipher không tương thích.

Đây thường là lỗi cấu hình hoặc hạ tầng. Không tắt certificate verification để “làm cho kết nối chạy được”. Sửa trust store, CA, hostname, client certificate hoặc endpoint theo hướng dẫn của hệ thống.

### 4.3. Timeout và kết nối bị ngắt

Timeout có thể xảy ra ở các pha khác nhau:

| Pha | Ví dụ | Cách phân tích |
|---|---|---|
| Connect timeout | Không thiết lập được kết nối | Kiểm tra DNS, route, firewall và pool |
| TLS handshake timeout | Bắt tay TLS không hoàn tất | Kiểm tra TLS endpoint và tải mạng |
| Read/response timeout | Đã gửi request nhưng không nhận response kịp | Kiểm tra tải provider/backend, batch và timeout |
| Pool acquisition timeout | Không lấy được connection trong thời gian chờ | Kiểm tra pool size, connection leak và concurrency |
| Idle connection reset | Kết nối bị đóng sau thời gian nhàn rỗi | Kiểm tra keepalive, idle timeout và cơ chế tái kết nối |

Đặt timeout riêng theo mục đích nếu client hỗ trợ: connect, read/response và pool acquisition. Một timeout tổng thể quá dài có thể giữ thread và request quá lâu; timeout quá ngắn có thể làm hỏng các truy vấn hợp lệ khi backend đang bận.

### 4.4. Mạng chập chờn và retry

Khi request timeout, ứng dụng không luôn biết server đã thực hiện thao tác hay chưa. Với thao tác ghi vector, server có thể đã lưu dữ liệu trước khi response bị mất. Gửi lại mù có thể tạo bản sao nếu backend không xử lý ID trùng theo cách idempotent.

Trước khi retry thao tác ghi:

1. Dùng ID ổn định cho Document.
2. Kiểm tra hành vi duplicate/upsert của backend.
3. Nếu kết quả lần ghi trước không rõ, xác minh theo ID hoặc trạng thái manifest.
4. Chỉ gửi lại phần chưa được xác nhận thành công.

Với request embedding, retry thường không ghi trực tiếp vào VectorStore, nhưng vẫn có thể tốn quota và chi phí. Dùng giới hạn retry và cache kết quả embedding theo content hash khi chính sách dữ liệu cho phép.

## 5. Nhóm lỗi dữ liệu

Lỗi dữ liệu xuất hiện khi nguồn, parser, chunker, metadata hoặc trạng thái ingest không đáp ứng hợp đồng mà pipeline yêu cầu.

### 5.1. Lỗi đọc và giải mã nguồn

Ví dụ:

- File không tồn tại hoặc không có quyền đọc.
- File rỗng hoặc bị hỏng.
- Charset không được nhận diện đúng.
- PDF/Office document không trích xuất được văn bản.
- URL trả nội dung lỗi hoặc trang đăng nhập thay vì tài liệu.
- Nguồn bị thay đổi trong khi đang đọc.

Ghi lại sourceId, source type, parser và mã lỗi; không nhất thiết lưu toàn bộ nội dung nguồn trong log. Nếu lỗi chỉ xảy ra với một tài liệu, cách ly tài liệu đó để xử lý riêng thay vì dừng cả batch nếu chính sách nghiệp vụ cho phép.

### 5.2. Lỗi chuẩn hóa và chunking

Chunk có thể không hợp lệ khi:

- Nội dung sau chuẩn hóa trở thành rỗng.
- Chunk vượt giới hạn input của embedding model.
- Chunk bị cắt giữa cấu trúc quan trọng.
- Tiêu đề hoặc ngữ cảnh nguồn không được gắn vào chunk như dự kiến.
- Chunker tạo ID không ổn định qua các lần chạy.
- Chunk trùng do parser hoặc pipeline chạy lặp.

Nên kiểm tra chunk trước khi gọi EmbeddingModel: nội dung có chữ, kích thước nằm trong giới hạn, metadata bắt buộc tồn tại, sourceId và chunkId hợp lệ. Nếu một chunk lỗi, ghi nhận riêng chunk đó và giữ lại các chunk khác đã qua kiểm tra.

### 5.3. Lỗi metadata

Metadata có thể sai kiểu, thiếu trường bắt buộc hoặc dùng tên field không khớp schema của vector store. Ví dụ year lúc lưu số nguyên, lúc lưu chuỗi; tenantId bị null; sourceVersion không có trong Document dù manifest yêu cầu.

Phân loại:

- **Missing field:** thiếu sourceId, tenantId, chunkId hoặc revision bắt buộc.
- **Invalid type:** giá trị không khớp kiểu schema.
- **Invalid value:** status không thuộc tập cho phép hoặc timestamp sai đơn vị.
- **Schema mismatch:** field có trong Document nhưng chưa được khai báo trong index.
- **Security metadata error:** tenant hoặc access scope không được lấy từ danh tính đã xác thực.

Các lỗi metadata thường cần sửa dữ liệu hoặc schema, không retry nguyên payload. Với trường phân quyền, fail closed: nếu không xác định được tenant/access scope, không truy vấn hoặc trả dữ liệu không giới hạn.

### 5.4. Lỗi trùng lặp và dữ liệu cũ

Một nguồn có thể tạo nhiều vector trùng khi mỗi lần ingest sinh ID ngẫu nhiên. Ngược lại, nếu nội dung nguồn thay đổi nhưng pipeline giữ vector cũ, metadata và nội dung có thể không còn nhất quán.

Kiểm tra:

- ID có ổn định theo source và logical chunk hay không.
- contentHash có phản ánh nội dung đã embedding hay không.
- sourceRevision và chunkerVersion có khớp manifest hay không.
- Chunk đã bị xóa khỏi nguồn có còn được truy xuất không.
- Retry có tạo thêm bản ghi hay không.

Đây là lỗi vòng đời dữ liệu. Cần dùng manifest, fingerprint, ID ổn định và thao tác dọn chunk cũ; không chỉ xóa kết quả trùng trong response sau tìm kiếm.

## 6. Nhóm lỗi từ VectorStore

VectorStore nhận Document hoặc SearchRequest, giao tiếp với backend và trả kết quả. Lỗi có thể đến từ kết nối, xác thực, schema, index, dữ liệu hoặc tài nguyên của backend.

### 6.1. Xác thực và quyền truy cập

Dấu hiệu:

- Redis trả NOAUTH, WRONGPASS hoặc NOPERM.
- PostgreSQL báo authentication failed hoặc permission denied.
- Vector database từ chối API key, project hoặc namespace.
- Tài khoản có quyền query nhưng không có quyền tạo index hoặc ghi dữ liệu.

Phân biệt lỗi xác thực với lỗi quyền. Nếu credentials sai, kiểm tra secret và username. Nếu đã xác thực nhưng thiếu quyền, xác định command, key, table hoặc index bị từ chối và cấp quyền tối thiểu cần thiết.

Không xử lý lỗi NOPERM bằng cách cấp quyền quản trị không giới hạn. Trong production, có thể tách tài khoản migration/schema khỏi tài khoản runtime để ứng dụng thường ngày không cần quyền thay đổi schema.

### 6.2. Lỗi schema và index

Các trường hợp:

- Index chưa được tạo hoặc sai index name.
- Field vector không tồn tại.
- Metadata field chưa được khai báo.
- Số chiều vector không khớp schema.
- Distance metric hoặc algorithm không tương thích.
- Bảng hoặc extension PGvector chưa được chuẩn bị.
- Schema thay đổi nhưng ứng dụng vẫn dùng index cũ.

Đây thường là lỗi configuration hoặc deployment. Kiểm tra trạng thái schema/index và cấu hình vector store. Không retry liên tục thao tác add khi schema sai; sửa schema hoặc chạy migration trước.

### 6.3. Lỗi ghi dữ liệu và batch một phần

Một batch có thể thất bại do một Document không hợp lệ, giới hạn payload, backend hết tài nguyên hoặc kết nối bị ngắt giữa chừng. Tùy backend, batch có thể nguyên tử hoặc một phần bản ghi đã được ghi trước khi lỗi được trả về.

Không giả định VectorStore.add(List<Document>) luôn atomic trên mọi implementation. Khi có lỗi không rõ kết quả:

1. Lưu danh sách ID dự kiến của batch.
2. Xác minh ID nào đã tồn tại và nội dung/metadata có đúng không.
3. Đánh dấu chunk đã xác minh thành công.
4. Retry chỉ các chunk còn thiếu hoặc sai.
5. Cập nhật manifest sau khi trạng thái cuối được xác nhận.

Nếu backend hỗ trợ upsert theo ID, kiểm tra chính xác cột nào được thay thế và metadata có được merge hay không. Nếu không, dùng chiến lược delete/add hoặc generation mới được kiểm soát.

### 6.4. Lỗi truy vấn và giới hạn tài nguyên

Tìm kiếm có thể thất bại hoặc chậm vì:

- Query vector sai số chiều.
- Filter expression sai cú pháp hoặc field chưa được lập chỉ mục.
- topK vượt giới hạn backend.
- Index lớn, thiếu RAM hoặc CPU.
- Database connection pool cạn.
- Query timeout hoặc backend đang compact/rebuild index.
- ANN index chưa được cấu hình phù hợp.

Phân biệt lỗi request với lỗi tài nguyên. Filter sai cần sửa expression/schema; timeout do tải cần đo latency, concurrency, pool và backend metrics. Không tăng timeout vô hạn hoặc tăng pool mà không xác định bottleneck.

### 6.5. Kết quả rỗng không phải lỗi backend

Similarity search có thể trả danh sách rỗng vì không có tài liệu vượt threshold, filter quá hẹp hoặc kho chưa có dữ liệu. Đây là kết quả hợp lệ nếu truy vấn đã thực thi thành công.

Ngược lại, timeout, connection failure, authentication failure hoặc index error là lỗi kỹ thuật. Không biến exception thành danh sách rỗng rồi thông báo người dùng rằng không có tài liệu. Điều đó che giấu sự cố và làm giảm độ tin cậy của RAG.

## 7. Bảng phân loại lỗi và hành động đầu tiên

| Nhóm | Ví dụ lỗi | Retry? | Hành động đầu tiên |
|---|---|---|---|
| EmbeddingModel | API key sai | Không | Kiểm tra secret và quyền provider |
| EmbeddingModel | Rate limit | Có điều kiện | Tôn trọng Retry-After, giảm concurrency |
| EmbeddingModel | Input vượt giới hạn | Không với payload cũ | Chia chunk hoặc giảm input |
| EmbeddingModel | Response sai số chiều | Không | Kiểm tra model, dimensions và response |
| Mạng | DNS tạm thời | Có giới hạn | Kiểm tra DNS, retry có backoff |
| Mạng | TLS certificate invalid | Không cho tới khi sửa | Kiểm tra CA, hostname và chứng thư |
| Mạng | Response timeout | Có điều kiện | Xác minh thao tác trước đã thực hiện chưa |
| Dữ liệu | File hỏng | Không với cùng file | Cách ly nguồn, sửa hoặc lấy lại |
| Dữ liệu | Metadata thiếu | Không với payload cũ | Sửa validation/mapping |
| Dữ liệu | Chunk trùng | Không retry mù | Đối chiếu ID và manifest |
| VectorStore | Index chưa tồn tại | Không liên tục | Tạo schema/migration |
| VectorStore | Sai credentials | Không | Sửa username/password/secret |
| VectorStore | NOPERM | Không | Cấp quyền tối thiểu cần thiết |
| VectorStore | Backend quá tải | Có điều kiện | Giảm concurrency, kiểm tra tài nguyên |
| VectorStore | Batch kết quả không rõ | Chỉ sau xác minh | Đối chiếu ID trước khi retry |
| Retrieval | Không có kết quả vượt threshold | Không cần retry kỹ thuật | Trả no-result hoặc fallback có kiểm soát |

Quy tắc quan trọng: retry chỉ áp dụng khi lỗi có khả năng tự phục hồi và thao tác có thể lặp an toàn. Permanent/configuration/data errors phải được sửa nguyên nhân trước.

## 8. Chuẩn hóa lỗi tại ranh giới tích hợp

Không để toàn bộ ứng dụng phụ thuộc vào exception cụ thể của OpenAI, Ollama, Redis, PostgreSQL hoặc một vector database. Hãy chuyển lỗi tại adapter thành một mô hình lỗi nội bộ có thông tin stage, category, retryability và mã nguyên nhân.

Ví dụ enum:

~~~java
public enum FailureCategory {
    EMBEDDING_AUTH,
    EMBEDDING_RATE_LIMIT,
    EMBEDDING_INVALID_INPUT,
    EMBEDDING_PROVIDER,
    NETWORK_DNS,
    NETWORK_CONNECT,
    NETWORK_TIMEOUT,
    NETWORK_TLS,
    DATA_VALIDATION,
    DATA_PARSING,
    DATA_DUPLICATE,
    VECTORSTORE_AUTH,
    VECTORSTORE_PERMISSION,
    VECTORSTORE_SCHEMA,
    VECTORSTORE_DIMENSION,
    VECTORSTORE_CAPACITY,
    VECTORSTORE_QUERY,
    UNKNOWN
}
~~~

Có thể biểu diễn lỗi đã chuẩn hóa:

~~~java
import java.time.Duration;

public record PipelineFailure(
    String operationId,
    String sourceId,
    String chunkId,
    String stage,
    FailureCategory category,
    boolean retryable,
    Duration retryAfter,
    String safeMessage,
    Throwable cause
) {
}
~~~

safeMessage không nên chứa token, password, nội dung tài liệu nhạy cảm hoặc request body đầy đủ. cause được giữ trong phạm vi xử lý nội bộ để phục vụ chẩn đoán; không serialize nguyên exception ra API công khai.

Classifier nên dựa trên loại lỗi và thông tin của provider/client tại adapter. Không nên chỉ so sánh chuỗi message vì nội dung message có thể thay đổi theo phiên bản hoặc ngôn ngữ.

## 9. Ví dụ phân loại và quyết định retry

Ứng dụng có thể định nghĩa một kết quả quyết định retry riêng:

~~~java
import java.time.Duration;

public record RetryDecision(
    boolean retry,
    Duration delay,
    String reason
) {
}

public class RetryPolicy {

    public RetryDecision decide(PipelineFailure failure) {
        if (!failure.retryable()) {
            return new RetryDecision(
                false,
                Duration.ZERO,
                "Failure is permanent or requires configuration/data repair"
            );
        }

        if (failure.retryAfter() != null) {
            return new RetryDecision(
                true,
                failure.retryAfter(),
                "Respect provider or backend retry-after hint"
            );
        }

        return new RetryDecision(
            true,
            Duration.ofSeconds(2),
            "Retry with bounded exponential backoff and jitter"
        );
    }
}
~~~

Đây là ví dụ mô hình hóa chính sách; trong production cần tính delay theo số lần thử, giới hạn tối đa và jitter ngẫu nhiên. Không dùng một delay cố định cho mọi lần retry.

Một chính sách backoff có thể mô tả:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

Trong đó d0 là thời gian chờ ban đầu, n là số lần retry và dmax là mức trần. Jitter giúp nhiều worker không cùng retry vào một thời điểm. Nếu provider trả Retry-After, ưu tiên hướng dẫn đó trong giới hạn chính sách của ứng dụng.

Đặt giới hạn số lần retry và tổng thời gian retry. Sau khi vượt giới hạn, chuyển job sang FAILED hoặc trạng thái chờ xử lý, ghi nhận nguyên nhân và đưa vào dead-letter queue/quarantine nếu phù hợp.

## 10. Retry an toàn với thao tác embedding và ghi vector

Hai thao tác có rủi ro lặp khác nhau:

### 10.1. Gọi EmbeddingModel

Nếu request embedding timeout, có thể provider đã xử lý request nhưng response chưa về. Gửi lại có thể phát sinh chi phí lần nữa. Để giảm việc tạo vector lặp:

- Tính contentHash trước khi gọi provider.
- Lưu model name, model version và tùy chọn số chiều.
- Cache kết quả embedding theo hash + model configuration khi chính sách dữ liệu cho phép.
- Giới hạn concurrency và batch size.
- Ghi nhận request ID của provider nếu có.

Cache phải phân biệt model, phiên bản và cấu hình. Không dùng chung embedding cache cho hai model chỉ vì cùng nội dung đầu vào.

### 10.2. Ghi vào VectorStore

Nếu add timeout, kết quả ghi có thể không rõ. Trước khi retry:

- Dùng ID ổn định cho Document.
- Kiểm tra backend có upsert hay từ chối duplicate.
- Đọc trạng thái theo ID qua adapter/backend nếu cần.
- So sánh contentHash và metadata.
- Chỉ ghi lại phần chưa xác minh.

Không giả định VectorStore.add() có semantics idempotent giống nhau ở mọi backend. Kiểm thử riêng khi nâng phiên bản Spring AI hoặc thay vector store.

## 11. Xử lý lỗi một phần trong batch ingestion

Một batch có 100 chunk và 3 chunk lỗi không nhất thiết phải khiến 97 chunk hợp lệ bị tạo lại. Có thể theo dõi kết quả ở cấp chunk:

| chunkId | Giai đoạn | Kết quả | Hành động |
|---|---|---|---|
| c-001 | Embedding | Thành công | Lưu vector |
| c-002 | Embedding | Rate limit | Retry theo backoff |
| c-003 | Validation | Thiếu sourceId | Cách ly và sửa metadata |
| c-004 | VectorStore | Đã ghi, response timeout | Xác minh theo ID trước retry |
| c-005 | VectorStore | NOPERM | Dừng ghi và sửa ACL |

Manifest hoặc bảng trạng thái ingestion nên ghi chunkId, contentHash, model version, trạng thái embedding, trạng thái write và số lần retry. Nhờ đó job có thể tiếp tục từ phần chưa hoàn tất.

Không công bố generation mới nếu số chunk bắt buộc chưa được xác minh. Nếu nghiệp vụ cho phép dữ liệu một phần, phải biểu diễn rõ trạng thái partial và bảo đảm truy vấn chỉ dùng những chunk được phép.

## 12. Cô lập lỗi và ngăn lỗi lan rộng

Khi provider hoặc vector store đang lỗi, tiếp tục gửi request với tốc độ cao có thể làm tình trạng nặng hơn. Các cơ chế sau giúp giới hạn ảnh hưởng:

- **Circuit breaker:** tạm ngừng gọi dịch vụ khi tỷ lệ lỗi vượt ngưỡng, sau đó thử lại có kiểm soát.
- **Bulkhead:** giới hạn số request đồng thời cho từng provider hoặc backend để lỗi ở một nhóm không chiếm hết thread.
- **Rate limiter:** giữ request rate trong giới hạn của provider và backend.
- **Bounded queue:** giới hạn số job chờ; khi đầy, từ chối hoặc trì hoãn ingest theo chính sách.
- **Dead-letter queue:** giữ job lỗi không thể retry tự động để xử lý sau.
- **Quarantine:** tách nguồn hoặc chunk dữ liệu lỗi khỏi batch bình thường.
- **Fallback:** dùng backend/provider dự phòng nếu đã kiểm tra tính tương thích của model và dữ liệu.

Fallback embedding không thể tùy tiện đổi sang model khác rồi tiếp tục ghi vào cùng index. Model khác có thể tạo không gian vector khác; cần index/generation riêng hoặc quy trình tái embedding đầy đủ.

## 13. Log, trace và metrics để xác định điểm lỗi

Mỗi lần ingest hoặc truy vấn nên có correlation ID để liên kết các bước. Những trường hữu ích:

- operationId hoặc traceId.
- sourceId, chunkId và generationId nếu có.
- stage: parse, chunk, embed, write hoặc search.
- provider, model, vector store và index name.
- thời gian xử lý của từng stage.
- batch size, số chunk thành công/thất bại.
- category, error code, retryable và retry count.
- backend request ID nếu được cung cấp.
- trạng thái cuối: READY, PARTIAL, FAILED hoặc NO_RESULT.

Metrics có thể theo dõi:

| Metric | Mục đích |
|---|---|
| embedding_requests_total | Tổng request embedding theo provider/model |
| embedding_failures_total | Lỗi embedding theo category |
| embedding_latency | Độ trễ tạo embedding |
| vector_write_failures_total | Lỗi ghi vector |
| vector_search_failures_total | Lỗi truy vấn vector |
| vector_search_latency | Độ trễ tìm kiếm |
| ingestion_chunks_total | Số chunk theo trạng thái |
| ingestion_retry_total | Số lần retry |
| ingestion_quarantine_total | Số nguồn/chunk bị cách ly |
| vector_indexing_failures | Lỗi lập chỉ mục được backend báo cáo |

Tránh dùng sourceId, chunkId hoặc userId làm nhãn metric có cardinality cao. Đưa định danh chi tiết vào log/trace; metrics chỉ dùng nhãn có tập giá trị hữu hạn như provider, stage, category và outcome.

Không ghi toàn bộ văn bản, prompt, vector, API key hoặc metadata nhạy cảm vào log. Dùng ID, hash hoặc bản rút gọn đã được làm sạch để điều tra.

## 14. Phân biệt lỗi retrieval với không có kết quả phù hợp

Ở bước tìm kiếm, có ba trạng thái cần tách biệt:

1. **SUCCESS_WITH_RESULTS:** truy vấn chạy thành công và có Document phù hợp.
2. **SUCCESS_NO_RESULTS:** truy vấn chạy thành công nhưng không có Document đạt filter/threshold.
3. **SEARCH_FAILURE:** truy vấn không hoàn tất do mạng, xác thực, schema, tài nguyên hoặc lỗi backend.

Không chuyển SEARCH_FAILURE thành SUCCESS_NO_RESULTS. Trong RAG, nếu search failure bị coi như kho tri thức không có dữ liệu, ứng dụng có thể tạo câu trả lời không có căn cứ hoặc báo sai rằng tài liệu không tồn tại.

Ví dụ mô hình kết quả:

~~~java
public enum SearchOutcome {
    SUCCESS_WITH_RESULTS,
    SUCCESS_NO_RESULTS,
    SEARCH_FAILURE
}
~~~

Khi SUCCESS_NO_RESULTS, có thể yêu cầu người dùng làm rõ, thử fallback có giới hạn hoặc thông báo kho chưa có tài liệu đủ liên quan. Khi SEARCH_FAILURE, trả lỗi dịch vụ phù hợp, ghi trace và áp dụng retry/fallback theo chính sách kỹ thuật.

## 15. Ví dụ xử lý lỗi tại service boundary

Service có thể bọc lỗi ở từng stage để gắn thêm ngữ cảnh:

~~~java
public List<Document> createEmbeddingsAndStore(
        List<Document> documents,
        EmbeddingModel embeddingModel,
        VectorStore vectorStore) {

    List<Document> validated = validateDocuments(documents);

    try {
        // Depending on the implementation, add may create embeddings internally.
        vectorStore.add(validated);
        return validated;
    } catch (RuntimeException exception) {
        throw failureMapper.toApplicationException(
            "VECTOR_WRITE",
            exception
        );
    }
}
~~~

Ví dụ này nhấn mạnh ranh giới bắt lỗi; trong nhiều Spring AI VectorStore, add tự gọi EmbeddingModel để tạo vector, vì vậy không nhất thiết phải gọi embeddingModel riêng trước đó. Nếu ứng dụng tạo embedding riêng, cần xác định rõ stage nào gọi provider để không phân loại nhầm lỗi embedding thành lỗi VectorStore.

Không bắt Exception rồi bỏ qua hoặc trả danh sách rỗng. Chuyển exception sang kiểu lỗi nội bộ có category và giữ nguyên cause để chẩn đoán.

## 16. Quy trình chẩn đoán theo dấu hiệu

Khi ingestion hoặc retrieval thất bại, có thể đi theo cây quyết định:

~~~mermaid
flowchart TD
    A["Nhận lỗi tại pipeline"] --> B{"Lỗi xuất hiện ở stage nào?"}
    B -->|Parse / Chunk| C["Kiểm tra nguồn, encoding, parser và metadata"]
    B -->|Embedding| D["Kiểm tra model, input, credentials và quota"]
    B -->|Write / Search| E["Kiểm tra VectorStore, index, schema và quyền"]
    B -->|Kết nối bất kỳ stage| F["Kiểm tra DNS, TCP, TLS, timeout và pool"]
    C --> G{"Dữ liệu có thể sửa tự động?"}
    D --> H{"Lỗi transient?"}
    E --> I{"Lỗi schema/quyền hay tài nguyên?"}
    F --> H
    G -->|Có| J["Chuẩn hóa rồi chạy lại phần lỗi"]
    G -->|Không| K["Quarantine và yêu cầu xử lý"]
    H -->|Có| L["Retry giới hạn với backoff và jitter"]
    H -->|Không| M["Sửa cấu hình hoặc credentials"]
    I -->|Schema / quyền| M
    I -->|Tài nguyên| N["Giảm tải và kiểm tra backend"]
    J --> O["Xác minh trạng thái cuối"]
    K --> O
    L --> O
    M --> O
    N --> O
~~~

Luôn xác minh trạng thái sau hành động phục hồi. Một retry thành công không chứng minh batch đã đầy đủ; cần đối chiếu ID và manifest. Một lần ping thành công không chứng minh Redis Search index hoặc PostgreSQL vector query hoạt động.

## 17. Checklist thiết kế xử lý lỗi

Trước khi đưa ingestion và retrieval vào vận hành, xác nhận:

1. Mỗi stage có tên và log bắt đầu/kết thúc rõ ràng.
2. Lỗi provider, mạng, dữ liệu và VectorStore có category riêng.
3. Lỗi xác thực, quyền, quota, input, schema và dimension không bị retry mù.
4. Retry có giới hạn, backoff, jitter và tôn trọng Retry-After.
5. Thao tác ghi có ID ổn định và quy tắc kiểm tra sau timeout.
6. Batch có thể theo dõi thành công/thất bại ở cấp chunk.
7. Manifest lưu trạng thái để tiếp tục sau lỗi.
8. Nguồn hoặc chunk không hợp lệ được quarantine.
9. Circuit breaker, rate limiter và bulkhead được đặt ở ranh giới phù hợp.
10. Không công bố generation thiếu chunk bắt buộc.
11. SEARCH_FAILURE khác SUCCESS_NO_RESULTS.
12. Log/trace không chứa credentials hoặc dữ liệu nhạy cảm.
13. Metrics có cardinality kiểm soát được.
14. Có kịch bản kiểm thử lỗi provider, mạng, dữ liệu và backend.

## 18. Nguyên tắc áp dụng với Spring AI

Khi phân loại và xử lý lỗi trong hệ thống embeddings/vector store, hãy nhớ:

1. Xác định stage trước khi chọn cách xử lý.
2. Phân biệt lỗi EmbeddingModel với lỗi mạng khi gọi provider.
3. Phân biệt lỗi dữ liệu đầu vào với lỗi schema hoặc index của VectorStore.
4. Phân loại transient, permanent, configuration và data-dependent.
5. Chỉ retry lỗi có khả năng phục hồi và thao tác có thể lặp an toàn.
6. Dùng content hash, ID ổn định và manifest để xử lý timeout/partial write.
7. Không giả định batch add atomic hoặc add luôn upsert trên mọi backend.
8. Không biến lỗi truy vấn thành kết quả rỗng.
9. Cô lập nguồn/chunk lỗi và giới hạn ảnh hưởng của provider/backend đang gặp sự cố.
10. Theo dõi stage, category, latency, retry và trạng thái cuối bằng log, trace và metrics.

Độ tin cậy của một hệ thống Spring AI không chỉ phụ thuộc vào việc các thành phần hoạt động bình thường. Hệ thống cần nhận biết đúng nơi xảy ra lỗi, giữ trạng thái dữ liệu có thể phục hồi và chọn hành động phù hợp với nguyên nhân. Khi lỗi được phân loại tại ranh giới EmbeddingModel, mạng, dữ liệu và VectorStore, pipeline có thể retry an toàn, cô lập dữ liệu hỏng và duy trì khả năng truy xuất nhất quán.
