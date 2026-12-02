# Hành vi khi ghi lại cùng định danh và cách kiểm tra theo từng kho

Một ingestion job có thể chạy lại vì lịch đồng bộ, retry sau lỗi hoặc tài liệu nguồn được cập nhật. Khi chạy lại, pipeline có thể gửi một Document mang cùng định danh với bản ghi đã tồn tại trong VectorStore. Kết quả của thao tác này ảnh hưởng trực tiếp đến số lượng vector, nội dung được truy xuất, metadata nguồn và khả năng chống ghi trùng.

Trong Spring AI, VectorStore cung cấp các thao tác chung như thêm Document, xóa theo định danh và tìm kiếm tương đồng. Tuy nhiên, abstraction này không bảo đảm mọi backend xử lý cùng một ID theo một cách giống nhau. Một kho có thể thực hiện upsert, kho khác có thể từ chối ID trùng, bỏ qua bản ghi hoặc tạo bản ghi mới nếu ứng dụng cấp ID khác. Vì vậy, cần xác định hành vi thực tế của từng implementation và kiểm tra sau khi ghi.

Bài học này trình bày cách thiết kế định danh ổn định, phân biệt ghi lặp với cập nhật, chọn chiến lược thay thế dữ liệu, và kiểm tra kết quả trên từng vector store, đặc biệt trong ứng dụng Spring AI có thể dùng PGvector.

## 1. Lệnh add không đồng nghĩa với một hành vi lưu trữ duy nhất

Spring AI cung cấp abstraction **VectorStore** để ứng dụng thao tác với nhiều hệ lưu trữ. Các thao tác thường dùng gồm:

- **add(documents):** thêm các Document vào kho; implementation chịu trách nhiệm tạo embedding nếu cần và lưu dữ liệu.
- **delete(ids):** xóa các bản ghi theo danh sách định danh.
- **similaritySearch(request):** tìm các Document gần với truy vấn theo cấu hình tìm kiếm.

Tên thao tác add mô tả mục đích ở mức abstraction. Nó không đủ để kết luận backend sẽ thực hiện INSERT, UPDATE hay UPSERT. Hành vi khi ID đã tồn tại phụ thuộc implementation, phiên bản thư viện, schema và cấu hình của kho.

Các hành vi có thể gặp:

| Hành vi | Kết quả khi ghi lại cùng ID | Hệ quả |
|---|---|---|
| Upsert | Bản ghi cũ được thay bằng nội dung và vector mới | Có thể cập nhật tại cùng ID; cần kiểm tra metadata có được thay toàn bộ hay không |
| Reject duplicate | Backend trả lỗi vì ID đã tồn tại | Pipeline phải xử lý xung đột hoặc chọn thao tác cập nhật riêng |
| Ignore existing | Bản ghi cũ được giữ nguyên | Dữ liệu mới không được áp dụng |
| Insert with generated ID | Bản ghi mới có ID khác được tạo | Có thể phát sinh bản sao khi ingest lặp |
| Backend-specific merge | Một phần trường được cập nhật, phần khác được giữ | Cần xác minh chính xác trường nào được thay đổi |

Không được suy ra hành vi từ tên phương thức hoặc chỉ từ một lần chạy thành công. Cần kiểm tra tài liệu của backend đang dùng và thực hiện thử nghiệm với cùng một ID.

## 2. Vì sao định danh ổn định quan trọng?

Nếu mỗi lần ingest đều tạo ID ngẫu nhiên, cùng một chunk có thể trở thành nhiều bản ghi:

~~~text
Lần ingest thứ nhất:
id = 7f...a1
content = "Chính sách hoàn tiền áp dụng trong bảy ngày."

Lần ingest thứ hai:
id = 2c...d9
content = "Chính sách hoàn tiền áp dụng trong bảy ngày."
~~~

Hai bản ghi có nội dung giống nhau nhưng ID khác nhau. Nếu vector store lưu cả hai, truy vấn có thể trả về các kết quả trùng lặp, chiếm chỗ trong top-k và làm tăng chi phí lưu trữ.

Một ID ổn định giúp pipeline nhận diện cùng một đơn vị dữ liệu qua các lần chạy. Tuy nhiên, ID ổn định chỉ là một phần của tính idempotent. Backend cũng phải có hành vi phù hợp khi gặp lại ID, và pipeline phải bảo đảm nội dung, metadata, model cùng quy tắc chunking được quản lý nhất quán.

Một khóa logic thường kết hợp:

- Phạm vi tenant nếu hệ thống đa tenant.
- Định danh nguồn.
- Phiên bản chunker hoặc cấu trúc chunk.
- Khóa nhận diện đoạn như chunkIndex, sectionId hoặc vị trí nguồn.
- Phiên bản nguồn nếu chiến lược lưu giữ nhiều phiên bản.

Không dùng riêng chunkIndex làm ID toàn cục vì nhiều tài liệu đều có chunk số 0. Không dùng sourceUri làm ID duy nhất nếu cùng một URL có thể thay nội dung theo thời gian hoặc được lưu ở nhiều tenant.

## 3. Tạo ID ổn định trong Spring AI

Document cho phép ứng dụng chỉ định ID. Hãy tạo ID trước khi gọi VectorStore và dùng lại ID đó khi retry cùng một thao tác.

Ví dụ dùng UUID xác định từ một khóa logic:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String identityKey = String.join(
    "|",
    tenantId,
    sourceId,
    chunkerVersion,
    chunkIndex.toString()
);

String chunkId = UUID.nameUUIDFromBytes(
    identityKey.getBytes(StandardCharsets.UTF_8)
).toString();
~~~

UUID được tạo từ cùng một chuỗi đầu vào sẽ ổn định giữa các lần chạy. Đây là cách tạo ID minh họa; ứng dụng có thể dùng khóa ghép, UUID xác định hoặc hash tùy giới hạn ID của backend. Cần chuẩn hóa các thành phần đầu vào để tránh hai cách biểu diễn khác nhau cho cùng một thực thể.

Sau đó gắn ID vào Document:

~~~java
Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
~~~

Đoạn mã minh họa cách truyền ID rõ ràng. Nếu không cấp ID ổn định, cách Document được khởi tạo có thể tạo ID mới cho mỗi lần tạo đối tượng. Khi đó, việc chạy lại ingest có thể tạo bản ghi mới thay vì nhận diện bản ghi cũ.

Không đưa bí mật hoặc dữ liệu cá nhân vào identityKey. ID có thể xuất hiện trong log, URL hoặc hệ thống giám sát; chỉ dùng các định danh kỹ thuật cần thiết.

## 4. Chọn chiến lược ID: cập nhật tại chỗ hay lưu theo phiên bản

Có hai chiến lược phổ biến. Mỗi chiến lược phù hợp với một cách quản lý vòng đời dữ liệu.

### 4.1. ID ổn định cho cùng một vị trí logic

Trong chiến lược này, ID được tạo từ tenant, sourceId, chunkerVersion và khóa chunk; không đưa sourceVersion vào ID. Khi nội dung của chunk thay đổi, pipeline gửi lại cùng ID để backend cập nhật bản ghi.

~~~text
ID logic:
tenant-a | policy-01 | chunker-v2 | section-refund

Lần đầu:
id = stable-id
sourceVersion = v1
content = "Thời hạn yêu cầu hoàn tiền là bảy ngày."

Sau cập nhật:
id = stable-id
sourceVersion = v2
content = "Thời hạn yêu cầu hoàn tiền là mười ngày."
~~~

Ưu điểm là mỗi vị trí logic chỉ có một bản ghi hiện hành nếu backend hỗ trợ upsert đúng cách. Hạn chế là nội dung cũ bị thay thế, việc rollback cần có bản sao hoặc nguồn lịch sử riêng. Nếu backend không hỗ trợ upsert, ứng dụng phải thực hiện thao tác thay thế theo cách backend cho phép.

### 4.2. ID gắn với phiên bản nguồn

Trong chiến lược này, ID có thêm sourceVersion hoặc contentHash. Mỗi phiên bản tạo ra một tập ID riêng:

~~~text
policy-01:v1:chunker-v2:section-refund
policy-01:v2:chunker-v2:section-refund
~~~

Ưu điểm là có thể lưu phiên bản mới trước khi chuyển truy vấn sang phiên bản đó, đồng thời giữ phiên bản cũ để rollback hoặc đối chiếu. Hạn chế là cần quản lý trạng thái phiên bản và dọn dữ liệu cũ; nếu không, truy vấn có thể trả cả đoạn cũ lẫn đoạn mới.

Có thể thêm metadata như activeVersion, sourceVersion hoặc ingestionStatus. Khi tìm kiếm, filter chỉ cho phép phiên bản đã được kích hoạt. Cần xác nhận backend hỗ trợ filter phù hợp và luôn xây dựng điều kiện lọc từ phía máy chủ.

### 4.3. So sánh lựa chọn

| Tiêu chí | ID ổn định theo vị trí | ID theo phiên bản |
|---|---|---|
| Bản ghi cũ | Thường được thay tại cùng ID | Tiếp tục tồn tại tới khi dọn |
| Rollback | Cần lưu bản sao hoặc tái tạo | Có thể chuyển lại phiên bản cũ |
| Dung lượng | Thường thấp hơn | Cao hơn khi giữ nhiều phiên bản |
| Triển khai cập nhật | Phụ thuộc upsert hoặc delete/add | Có thể nạp mới trước rồi kích hoạt |
| Truy vấn | Không cần lọc phiên bản nếu chỉ có một bản hiện hành | Phải lọc phiên bản active |
| Phù hợp | Dữ liệu đơn giản, cần trạng thái mới nhất | Cần triển khai an toàn, rollback hoặc audit phiên bản |

Không nên trộn hai chiến lược trong cùng một nguồn mà không có quy tắc rõ ràng. Nếu đổi cách tạo ID, cần lập kế hoạch xử lý các bản ghi đã lưu theo quy ước cũ.

## 5. Điều gì cần được thay đổi khi ghi lại cùng ID?

Khi cùng ID được gửi lần nữa, cần xác minh từng thành phần:

| Thành phần | Câu hỏi kiểm tra |
|---|---|
| Nội dung | Bản ghi mới có thay nội dung cũ không? |
| Embedding | Vector có được tạo lại từ nội dung mới không? |
| Metadata | Metadata cũ được thay toàn bộ, được merge hay giữ nguyên? |
| Model | Vector được tạo bằng model và cấu hình nào? |
| Timestamp | Có cập nhật thời điểm ingest hoặc thời điểm sửa không? |
| ID | ID giữ nguyên hay backend tạo ID khác? |

Không giả định metadata tự merge. Nếu backend upsert thay toàn bộ metadata, trường cũ không có trong Document mới có thể biến mất. Nếu backend chỉ cập nhật một số trường, metadata cũ có thể tồn tại ngoài ý muốn. Hãy gửi đầy đủ metadata cần giữ trong mỗi lần ghi và kiểm tra bản ghi sau thao tác.

Nếu nội dung thay đổi, embedding cần được tạo lại bằng cùng mô hình và cấu hình không gian vector đang dùng. Nếu chỉ metadata thay đổi, thao tác add thông thường có thể vẫn tạo embedding và phát sinh chi phí; kiểm tra implementation trước khi chọn cách cập nhật metadata riêng. Không cập nhật nội dung mà giữ vector cũ, vì vector khi đó không còn đại diện cho nội dung đang lưu.

## 6. Thử nghiệm hành vi ghi lặp theo từng backend

Mỗi vector store cần một bộ kiểm thử hành vi tối thiểu. Dùng dữ liệu thử nghiệm riêng và ID có thể kiểm soát.

### 6.1. Bộ tình huống kiểm tra

| Lần thử | Thao tác | Điều cần quan sát |
|---|---|---|
| A | Thêm ID mới với nội dung A | Bản ghi có được tạo không? |
| B | Thêm lại cùng ID và cùng nội dung A | Có bản sao, bị từ chối hay được giữ nguyên? |
| C | Thêm cùng ID nhưng nội dung B | Nội dung và vector có được cập nhật không? |
| D | Thêm cùng ID, giữ nội dung nhưng đổi metadata | Metadata được thay, merge hay bỏ qua? |
| E | Thêm ID mới rồi xóa ID đó | Bản ghi có thực sự biến mất không? |
| F | Ghi batch nhiều chunk và cố ý tạo một lỗi | Các chunk thành công và thất bại được xử lý thế nào? |
| G | Chạy lại toàn bộ cùng nguồn | Số bản ghi có ổn định không? |

Sau mỗi lần thử, ghi nhận số lượng bản ghi, ID, nội dung, metadata và kết quả tìm kiếm. Thực hiện lại khi đổi phiên bản Spring AI, driver, extension hoặc cấu hình backend.

### 6.2. Không chỉ kiểm tra số lượng kết quả tìm kiếm

similaritySearch xếp hạng theo độ tương đồng. Một bản ghi tồn tại nhưng không nằm trong top-k vẫn có thể bị bỏ sót trong kết quả. Ngược lại, một kết quả tương tự không chứng minh ID cần kiểm tra đã được cập nhật.

Vì vậy, nên kiểm tra hai lớp:

1. **Kiểm tra lưu trữ theo ID:** dùng API quản trị hoặc truy vấn native của backend để xác nhận bản ghi, nội dung và metadata.
2. **Kiểm tra truy xuất:** chạy câu hỏi mẫu để xác nhận vector mới tham gia tìm kiếm và kết quả phù hợp xuất hiện trong top-k.

Spring AI VectorStore abstraction không cung cấp một phương thức đọc trực tiếp Document theo ID dùng chung cho mọi backend. Cách kiểm tra tồn tại và nội dung theo ID thường cần adapter hoặc công cụ riêng của từng kho.

## 7. Kiểm tra cụ thể với PGvector

Với PostgreSQL và PGvector, có thể kiểm tra trực tiếp bảng lưu trữ mà PGvectorStore được cấu hình sử dụng. Tên bảng, tên schema và cấu trúc cột phụ thuộc cấu hình của ứng dụng và phiên bản Spring AI.

Ví dụ truy vấn kiểm tra:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE id = 'stable-id';
~~~

Hãy thay vector_store bằng tên bảng thực tế. Truy vấn này giúp xác nhận ID có tồn tại, nội dung nào đang được lưu và metadata hiện tại. Có thể kiểm tra số bản ghi theo nguồn:

~~~sql
SELECT
    metadata ->> 'sourceId' AS source_id,
    COUNT(*) AS chunk_count
FROM vector_store
WHERE metadata ->> 'sourceId' = 'policy-01'
GROUP BY metadata ->> 'sourceId';
~~~

Tên cột metadata và kiểu JSON cần khớp schema thực tế. Dùng truy vấn chỉ đọc trong bước xác minh; tránh sửa trực tiếp bảng vector store để cập nhật nội dung nếu điều đó bỏ qua quy trình embedding và quy tắc quản lý của ứng dụng.

Để xác định hành vi khi trùng ID, kiểm tra implementation PGvectorStore của đúng phiên bản Spring AI đang dùng và thực hiện bộ thử nghiệm ở phần trước. Nếu implementation sử dụng câu lệnh upsert, xác minh phần ON CONFLICT cập nhật những cột nào. Không dựa vào hành vi của một phiên bản để kết luận cho phiên bản khác.

Sau khi kiểm tra bản ghi, chạy truy vấn ngữ nghĩa đại diện và xác nhận nội dung mới có thể được tìm thấy. Nếu schema có cột embedding, có thể kiểm tra số chiều và giá trị vector theo công cụ quản trị, nhưng không dùng việc vector khác giá trị cũ làm thước đo duy nhất cho chất lượng truy xuất.

## 8. Xử lý chunk cũ khi tài liệu thay đổi cấu trúc

Một thay đổi nguồn có thể làm số lượng chunk thay đổi. Ví dụ, phiên bản đầu có bốn chunk; sau khi chỉnh sửa và chia lại, tài liệu chỉ còn ba chunk. Việc chỉ ghi ba chunk mới không tự động bảo đảm chunk thứ tư cũ đã bị xóa.

~~~text
Phiên bản cũ:
chunk-0
chunk-1
chunk-2
chunk-3

Phiên bản mới:
chunk-0
chunk-1
chunk-2
~~~

Nếu backend upsert các ID chunk-0 đến chunk-2, chunk-3 có thể vẫn tồn tại. Truy vấn vẫn có thể trả về nội dung đã bị xóa khỏi tài liệu nguồn.

Pipeline cần so sánh tập ID mong đợi với tập ID hiện có của phiên bản nguồn. Các ID cũ không còn trong tập mới phải được xóa hoặc đánh dấu inactive theo chiến lược phiên bản.

Với API chung, có thể xóa theo danh sách ID:

~~~java
vectorStore.delete(List.of("policy-01-chunk-3"));
~~~

Chỉ xóa những ID đã được xác định chắc chắn thuộc nguồn và phiên bản cần dọn. Không xóa dựa trên chunkIndex đơn lẻ vì các nguồn khác cũng có thể dùng cùng chỉ số.

## 9. Cập nhật an toàn với chiến lược phiên bản

Với nguồn quan trọng, có thể nạp phiên bản mới vào kho trước khi chuyển trạng thái active:

1. Tạo sourceVersion mới và tập chunk ID mới.
2. Tạo embedding và ghi toàn bộ chunk mới.
3. Kiểm tra số chunk, ID, nội dung, metadata và khả năng truy xuất.
4. Chuyển activeVersion của nguồn sang phiên bản mới.
5. Đảm bảo truy vấn chỉ lọc phiên bản active.
6. Sau khoảng thời gian giữ lại hoặc theo chính sách rollback, xóa các phiên bản cũ.

Luồng này giảm nguy cơ người dùng thấy một tài liệu chỉ được cập nhật một phần. Tuy nhiên, việc chuyển active và ghi vector không mặc nhiên nằm trong cùng một transaction. Embedding có thể được gọi qua dịch vụ bên ngoài; batch ghi cũng có thể thất bại một phần. Cần thiết kế trạng thái ingest và cơ chế kích hoạt phù hợp với backend.

Nếu dùng bảng quản lý nguồn trong PostgreSQL, có thể lưu trạng thái phiên bản ở bảng nghiệp vụ riêng và chỉ chuyển active sau khi đã xác minh đủ chunk. Khi truy vấn vector, điều kiện active phải được áp dụng ở phía máy chủ. Không để client tự chọn một phiên bản chưa được phép truy cập.

## 10. Tính idempotent cần nhiều hơn một ID ổn định

Một thao tác ingest có tính idempotent khi thực hiện lại cùng đầu vào không làm thay đổi kết quả cuối cùng ngoài những thay đổi đã được định nghĩa. Để đạt được điều đó, cần kết hợp:

- ID ổn định theo quy tắc đã chọn.
- Backend có hành vi upsert hoặc xử lý trùng ID đã được xác minh.
- Nội dung chunk và metadata được chuẩn hóa nhất quán.
- Cấu hình embedding model và số chiều được quản lý theo phiên bản.
- Pipeline kiểm tra hash để tránh tạo embedding lại khi nội dung không đổi.
- Cơ chế dọn chunk đã biến mất khỏi nguồn.
- Cơ chế ghi nhận trạng thái từng chunk để retry có kiểm soát.

Nếu cùng ID nhưng nội dung khác nhau, đó là cập nhật hoặc xung đột, không phải một lần retry giống hệt. Pipeline cần so sánh contentHash và xác định thay đổi có được phép hay không.

Nếu hai worker cùng ghi một ID với hai phiên bản khác nhau, backend có thể áp dụng quy tắc ghi sau cùng thắng hoặc hành vi riêng khác. Dùng khóa theo sourceId, optimistic version hoặc cơ chế điều phối để tránh hai lần ingest cạnh tranh khi nghiệp vụ yêu cầu thứ tự nhất quán.

## 11. Quản lý thay đổi embedding model và chunker

Định danh và nội dung không phải yếu tố duy nhất ảnh hưởng đến vector. Vector còn phụ thuộc embedding model, phiên bản model, cấu hình số chiều, cách chuẩn hóa văn bản và chiến lược chunking.

Khi thay model:

- Không so sánh vector cũ và mới như cùng một không gian chỉ vì cùng số chiều.
- Lập kế hoạch tạo lại embedding cho dữ liệu cần chuyển đổi.
- Ghi model và cấu hình vào metadata hoặc hệ thống quản lý ingest.
- Nếu dùng ID ổn định, xác định rõ thời điểm vector cũ được thay thế.
- Nếu dùng ID theo phiên bản, kích hoạt phiên bản vector mới sau khi kiểm tra đầy đủ.

Khi thay chunker, ranh giới và số lượng chunk có thể thay đổi. Phải xác định các chunk cũ không còn tương ứng và dọn chúng sau khi phiên bản mới được xác nhận.

## 12. Bộ kiểm tra sau khi ghi đề xuất

Một lần ghi chỉ được xem là hoàn tất khi pipeline xác nhận được các điều kiện cần thiết:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| ID | ID lưu trữ khớp ID dự kiến |
| Số lượng | Số chunk hiện hành bằng số chunk hợp lệ cần ghi |
| Nội dung | Nội dung lưu trữ khớp nội dung chunk đã chuẩn hóa |
| Metadata | Có sourceId, version, chunkIndex và vị trí cần thiết |
| Embedding | Có vector đúng số chiều và cùng model space |
| Trùng lặp | Không có bản ghi dư do ingest lặp |
| Chunk cũ | Chunk đã bị loại khỏi phiên bản mới không còn được truy xuất |
| Search | Các truy vấn mẫu tìm được nội dung mới trong top-k |
| Phân quyền | Filter tenant và access scope giới hạn đúng phạm vi |

Nên lưu báo cáo theo sourceId và sourceVersion, gồm expectedChunkCount, writtenChunkCount, failedChunkCount, staleChunkCount và trạng thái xác minh. Nếu backend không hỗ trợ đọc theo ID qua abstraction, dùng adapter kiểm tra riêng; đừng thay kiểm tra tồn tại bằng một lần similarity search đơn lẻ.

## 13. Quy trình thử nghiệm và triển khai

Sơ đồ dưới đây mô tả cách kiểm tra trước khi xác nhận một lần ingest:

~~~mermaid
flowchart TD
    A["Tạo chunk và ID ổn định"] --> B["Kiểm tra hash và phiên bản"]
    B --> C{"Nội dung có thay đổi?"}
    C -->|Không| D["Bỏ qua embedding nếu bản ghi đã được xác minh"]
    C -->|Có| E["Tạo embedding và ghi VectorStore"]
    E --> F["Đọc lại theo ID bằng công cụ backend"]
    F --> G{"Nội dung và metadata đúng?"}
    G -->|Không| H["Đánh dấu lỗi và xử lý lại"]
    G -->|Có| I["Chạy truy vấn kiểm thử"]
    I --> J{"Kết quả đạt?"}
    J -->|Không| H
    J -->|Có| K["Dọn chunk cũ và xác nhận hoàn tất"]
    D --> K
~~~

Trước khi đưa một vector store vào production, hãy chạy bộ thử nghiệm cùng ID, nội dung thay đổi, metadata thay đổi, batch lỗi và ingest lặp trên đúng phiên bản backend. Lưu lại hành vi quan sát được để làm tiêu chí nâng cấp.

## 14. Nguyên tắc áp dụng với Spring AI VectorStore

Khi ghi lại Document có cùng định danh, hãy áp dụng các nguyên tắc sau:

1. Xem hành vi trùng ID là đặc điểm của từng backend; kiểm tra tài liệu và implementation đúng phiên bản.
2. Tạo ID ổn định từ tenant, nguồn và khóa chunk; chọn rõ có gắn sourceVersion vào ID hay không.
3. Không giả định lệnh add luôn upsert hoặc luôn tạo bản ghi mới.
4. Khi nội dung thay đổi, tạo embedding mới; không giữ vector cũ cho văn bản mới.
5. Kiểm tra riêng hành vi cập nhật metadata, vì backend có thể thay thế hoặc merge theo cách khác nhau.
6. So sánh tập ID mong đợi với dữ liệu hiện có để phát hiện chunk cũ cần dọn.
7. Dùng kiểm tra native theo ID cùng kiểm tra truy xuất ngữ nghĩa; không chỉ dựa vào top-k.
8. Với dữ liệu quan trọng, cân nhắc nạp phiên bản mới, xác minh rồi mới kích hoạt.
9. Quản lý retry, batch failure và ghi đồng thời theo source để tránh cập nhật cạnh tranh.
10. Khi thay model hoặc chunker, lập kế hoạch tái tạo vector và xử lý các bản ghi cũ.

Spring AI cung cấp cách làm việc thống nhất qua VectorStore, nhưng hành vi lưu trữ cuối cùng vẫn phụ thuộc backend. Định danh ổn định, kiểm tra theo từng kho và quản lý phiên bản giúp ingestion chạy lặp có kiểm soát, tránh bản ghi trùng và bảo đảm kết quả tìm kiếm phản ánh đúng tài liệu hiện hành.
