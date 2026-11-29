# Thiết kế việc nhập lại dữ liệu không tạo bản ghi trùng

Ingestion pipeline thường chạy nhiều lần trong suốt vòng đời của một kho tri thức: lần đầu nạp tài liệu, đồng bộ theo lịch, xử lý webhook báo nguồn thay đổi, retry sau lỗi hoặc khôi phục sau khi triển khai. Nếu mỗi lần chạy đều tạo ID mới cho từng chunk và gọi VectorStore.add mà không đối chiếu trạng thái cũ, cùng một tài liệu có thể sinh ra nhiều bản ghi vector. Các bản sao này chiếm bộ nhớ, làm kết quả tìm kiếm lặp lại, tăng chi phí embedding và khiến việc xóa hoặc cập nhật dữ liệu khó kiểm soát.

Thiết kế ingest idempotent giúp một lần nhập lại với cùng đầu vào tạo ra trạng thái cuối tương đương lần chạy trước. Khi nguồn thay đổi, pipeline chỉ cập nhật phần bị ảnh hưởng, tạo chunk mới và dọn chunk không còn tồn tại. Để làm được điều đó, cần quản lý định danh nguồn, fingerprint nội dung, phiên bản parser/chunker/model, manifest các chunk mong đợi và trạng thái từng bước ghi.

Trong Spring AI, Document kết hợp nội dung với metadata và VectorStore cung cấp các thao tác thêm, xóa, tìm kiếm. Tuy nhiên, hành vi khi add một Document có ID đã tồn tại phụ thuộc implementation của vector store. Vì vậy, tính idempotent phải được thiết kế ở cấp pipeline và được kiểm chứng với backend thực tế.

## 1. Vì sao ingest lặp tạo ra bản ghi trùng?

Một quy trình đơn giản thường thực hiện:

1. Đọc tài liệu nguồn.
2. Chia tài liệu thành chunk.
3. Tạo Document cho từng chunk.
4. Gọi EmbeddingModel và ghi vào VectorStore.

Nếu mỗi lần chạy tạo ID ngẫu nhiên hoặc để Document tự sinh ID mới, cùng một chunk có thể được lưu dưới nhiều định danh:

~~~text
Lần chạy 1:
id = 9f1a...
content = "Thời hạn bảo hành là mười hai tháng."

Lần chạy 2:
id = 4c82...
content = "Thời hạn bảo hành là mười hai tháng."
~~~

Vector store nhìn thấy hai Document khác ID, dù nội dung giống nhau. Tìm kiếm có thể trả cả hai đoạn; topK bị chiếm bởi bản sao và người dùng tưởng rằng có nhiều nguồn xác nhận cùng một thông tin.

Ngay cả khi ID ổn định, vẫn có thể phát sinh lỗi nếu backend không upsert ID trùng, pipeline ghi cùng lúc từ hai worker, hoặc chunk cũ không được xóa khi cấu trúc tài liệu thay đổi. Chỉ tạo ID xác định là chưa đủ để bảo đảm idempotency.

## 2. Định nghĩa trạng thái idempotent

Một thao tác ingest được xem là idempotent khi chạy lại cùng một đầu vào và cùng cấu hình xử lý sẽ không tạo thêm bản ghi ngoài trạng thái mong đợi. Nếu nguồn không đổi, lần chạy sau nên nhận ra dữ liệu đã được xử lý và bỏ qua những công việc không cần thiết.

Ví dụ:

| Tình huống | Kết quả mong đợi |
|---|---|
| Nạp cùng nguồn hai lần, không thay đổi | Số chunk hiện hành không tăng |
| Retry sau timeout khi ghi | Không tạo bản sao; xác minh ID trước khi ghi lại |
| Nội dung một section thay đổi | Cập nhật hoặc thay thế chunk liên quan |
| Một section bị xóa | Chunk cũ của section đó không còn được truy xuất |
| Parser hoặc chunker đổi phiên bản | Tạo lại tập chunk theo phiên bản mới và dọn dữ liệu cũ |
| Hai job cùng nhận một nguồn | Chỉ một job được quyền công bố phiên bản hiện hành |
| Job thất bại giữa chừng | Có thể tiếp tục hoặc chạy lại mà không nhân đôi dữ liệu |

Idempotency mô tả trạng thái cuối của quy trình, không yêu cầu mọi bước bên trong chỉ chạy một lần. Ví dụ, một request embedding có thể được gửi lại sau timeout; điều quan trọng là kết quả lưu trữ cuối không có bản sao và pipeline có thể xác định thao tác nào đã thành công.

## 3. Phân biệt nguồn, phiên bản và chunk

Không nên dùng một định danh cho tất cả các cấp. Pipeline cần ít nhất ba khái niệm:

- **sourceId:** định danh ổn định của tài liệu hoặc nguồn dữ liệu, ví dụ mã tài liệu trong hệ thống nghiệp vụ.
- **sourceRevision:** phiên bản, revision hoặc fingerprint của nội dung nguồn tại một thời điểm.
- **chunkId:** định danh của một đơn vị nội dung sau khi parser và chunker xử lý.

Có thể bổ sung ingestionRunId để nhận diện một lần chạy, nhưng không nên đưa run ID ngẫu nhiên vào chunkId nếu muốn lần chạy sau nhận diện cùng một chunk.

| Trường | Phạm vi | Dùng để |
|---|---|---|
| sourceId | Nguồn | Gom mọi chunk thuộc cùng tài liệu |
| sourceRevision | Phiên bản nguồn | Phát hiện nội dung nguồn thay đổi |
| contentHash | Nguồn hoặc chunk | So sánh nội dung đã chuẩn hóa |
| chunkerVersion | Quy tắc chia | Nhận biết thay đổi ranh giới chunk |
| embeddingModelVersion | Vector | Nhận biết thay đổi không gian embedding |
| chunkLogicalKey | Chunk | Nhận diện vị trí/ngữ nghĩa của chunk |
| chunkId | Chunk | Khóa lưu trữ được truyền cho Document |
| ingestionRunId | Lần chạy | Theo dõi log, retry và thống kê |

Ví dụ, một file Markdown có sourceId là policy-refund. Khi nội dung thay đổi, sourceRevision mới được tạo. Các chunk vẫn có thể giữ logical key theo section, nhưng contentHash thay đổi để pipeline biết cần tạo lại embedding.

## 4. Tính fingerprint để nhận biết thay đổi

Fingerprint là giá trị hash được tính từ dữ liệu đã chuẩn hóa. Nó giúp pipeline so sánh nguồn hiện tại với lần ingest trước mà không phải embedding lại mọi chunk.

Có thể tính contentHash cấp nguồn từ:

- Nội dung văn bản đã trích xuất và chuẩn hóa theo quy tắc ổn định.
- Các thuộc tính nguồn có ảnh hưởng đến nội dung tìm kiếm.
- Phiên bản parser nếu kết quả parse có thể thay đổi theo parser.

Ở cấp chunk, chunkHash nên phản ánh nội dung thực tế được gửi vào EmbeddingModel, bao gồm ngữ cảnh tiêu đề nếu pipeline ghép tiêu đề vào chunk. Nếu metadata ảnh hưởng đến nội dung embedding, nó cũng phải được phản ánh trong fingerprint tương ứng.

Ví dụ Java tính SHA-256:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Fingerprints {

    private Fingerprints() {
    }

    public static String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(
                value.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 is unavailable", exception
            );
        }
    }
}
~~~

Chuẩn hóa phải có quy tắc rõ ràng. Ví dụ, chuẩn hóa newline từ CRLF sang LF có thể tránh xem một thay đổi định dạng dòng là thay đổi nội dung. Nhưng không được xóa dấu câu, khoảng trắng trong code, số liệu hoặc ký tự có ý nghĩa nếu chúng làm thay đổi nội dung được embedding.

Không tính hash từ metadata thay đổi theo từng lần chạy như ingestedAt hoặc ingestionRunId. Nếu đưa timestamp vào fingerprint, cùng tài liệu sẽ luôn bị xem là mới và pipeline mất khả năng bỏ qua.

## 5. Chọn chiến lược định danh chunk

Có hai cách phổ biến để xây dựng ID, mỗi cách phục vụ một chiến lược cập nhật khác nhau.

### 5.1. ID ổn định theo vị trí logic

ID được tạo từ sourceId, tenant và khóa logic của chunk, không chứa contentHash:

~~~text
tenant-a | policy-refund | section:eligibility
tenant-a | policy-refund | section:processing-time
~~~

Khi nội dung section thay đổi, chunk giữ cùng ID. Pipeline cần cập nhật nội dung và embedding tại ID đó. Cách này thuận tiện khi backend hỗ trợ upsert hoặc ứng dụng có thao tác thay thế được kiểm soát.

Hạn chế: nếu backend không hỗ trợ upsert, pipeline phải thực hiện xóa/thêm hoặc dùng API cập nhật riêng. Cần quản lý tình huống thao tác xóa thành công nhưng thao tác thêm thất bại.

### 5.2. ID gắn với fingerprint nội dung

ID được tạo từ sourceId, logical key và chunkHash:

~~~text
policy-refund | section:eligibility | hash:ab12...
~~~

Khi nội dung thay đổi, ID mới được tạo. Pipeline ghi chunk mới, xác minh thành công rồi xóa chunk cũ. Cách này phù hợp với chiến lược thay thế theo phiên bản hoặc blue/green, nhưng cần manifest để biết ID cũ nào phải dọn.

### 5.3. So sánh hai chiến lược

| Tiêu chí | ID ổn định theo logical key | ID gắn với content hash |
|---|---|---|
| Nội dung không đổi | Giữ ID và có thể bỏ qua | Giữ ID nếu hash không đổi |
| Nội dung thay đổi | Cập nhật cùng ID | Tạo ID mới |
| Yêu cầu backend | Cần upsert hoặc cơ chế thay thế | Cần add mới và dọn ID cũ |
| Rollback | Cần bản sao hoặc lịch sử riêng | Có thể giữ bản cũ tới khi kích hoạt xong |
| Dọn chunk biến mất | Cần so sánh manifest | Cần so sánh manifest |
| Phù hợp | Nguồn cần một bản hiện hành và backend có cập nhật đáng tin cậy | Cần triển khai phiên bản mới an toàn |

Không ghép sourceRevision vào ID một cách máy móc nếu không có chính sách dọn phiên bản cũ. Làm vậy sẽ tạo ID mới ở mọi lần nguồn đổi và có thể để lại toàn bộ vector cũ.

## 6. Tạo ID xác định trong Java

Nếu cần một ID chuỗi ổn định từ khóa logic, có thể sử dụng UUID xác định:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class ChunkIds {

    private ChunkIds() {
    }

    public static String stableId(
            String tenantId,
            String sourceId,
            String chunkerVersion,
            String logicalKey) {

        String key = String.join(
            "|",
            tenantId,
            sourceId,
            chunkerVersion,
            logicalKey
        );

        return UUID.nameUUIDFromBytes(
            key.getBytes(StandardCharsets.UTF_8)
        ).toString();
    }
}
~~~

UUID được tạo từ cùng chuỗi đầu vào sẽ có cùng giá trị. Cần chuẩn hóa cách viết tenantId, sourceId và logicalKey trước khi ghép để tránh hai cách biểu diễn của cùng một thực thể tạo ra hai ID khác nhau.

Không dùng riêng chunkIndex làm khóa logic nếu chunker có thể thay đổi ranh giới. Khi thêm một đoạn ở đầu tài liệu, mọi chunk phía sau có thể đổi index dù nội dung của chúng không đổi. Với tài liệu có cấu trúc, logicalKey có thể dựa trên section ID, heading path đã chuẩn hóa hoặc ID nghiệp vụ. Với dữ liệu không có cấu trúc ổn định, content hash kết hợp vị trí nguồn có thể phù hợp hơn, nhưng cần chấp nhận rằng chỉnh sửa nhỏ có thể tạo ID mới.

## 7. Manifest là nguồn sự thật về các chunk hiện hành

Pipeline cần biết nguồn hiện có những chunk nào và phiên bản nào đang được công bố. Manifest lưu trạng thái mong đợi để so sánh với dữ liệu đã ghi.

Một manifest cấp nguồn có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| sourceId | Định danh nguồn |
| sourceRevision | Phiên bản nguồn hiện tại |
| sourceHash | Fingerprint nội dung nguồn |
| parserVersion | Phiên bản parser |
| chunkerVersion | Phiên bản quy tắc chia |
| embeddingModel | Model tạo vector |
| activeGeneration | Thế hệ dữ liệu đang được truy vấn |
| expectedChunkCount | Số chunk mong đợi |
| completedChunkCount | Số chunk đã xác minh ghi thành công |
| ingestionStatus | PENDING, PROCESSING, READY, FAILED hoặc trạng thái tương đương |
| updatedAt | Thời điểm cập nhật manifest |

Manifest chunk có thể lưu:

- chunkId và chunkLogicalKey.
- chunkHash.
- chunkIndex hoặc vị trí nguồn.
- sourceId và generation.
- trạng thái embedding/ghi.
- thời điểm xác minh thành công.

Manifest có thể nằm trong một database quan hệ hoặc kho trạng thái bền vững. Không nên chỉ giữ manifest trong RAM của worker vì tiến trình có thể dừng giữa chừng và mất thông tin về những chunk đã ghi.

## 8. Quy trình so sánh trước khi tạo embedding

Khi một nguồn được nhận lại, pipeline nên kiểm tra theo thứ tự:

1. Xác định sourceId và tenant từ nguồn tin cậy.
2. Đọc nguồn và tính sourceHash.
3. So sánh sourceHash với manifest hiện hành.
4. Nếu nội dung và các phiên bản parser/chunker/model đều không đổi, đánh dấu nguồn không cần xử lý.
5. Nếu có thay đổi, parse và chunk theo cấu hình đã chọn.
6. Tính chunkHash và logical key cho từng chunk.
7. So sánh tập chunk mới với manifest cũ để phân loại giữ nguyên, thay đổi, thêm mới và bị loại bỏ.
8. Chỉ tạo embedding cho chunk cần thiết.
9. Ghi và xác minh dữ liệu mới.
10. Công bố manifest mới, sau đó dọn dữ liệu cũ theo chiến lược đã chọn.

Điểm quan trọng là bỏ qua embedding khi dữ liệu không đổi. Việc này giảm request tới provider, chi phí token và thời gian ingest. Nếu chỉ so sánh sourceHash mà bỏ qua phiên bản chunker hoặc embedding model, pipeline có thể giữ vector không còn phù hợp với cấu hình mới.

## 9. Phân loại chunk qua hai lần ingest

Giả sử manifest cũ chứa tập ID A và manifest mới sau khi chunking chứa tập ID B:

- **Unchanged:** ID và chunkHash giống nhau.
- **Changed:** logical key giống nhau nhưng chunkHash khác.
- **Added:** có trong B nhưng chưa có trong A.
- **Removed:** có trong A nhưng không còn trong B.

Ví dụ:

| Logical key | Manifest cũ | Manifest mới | Hành động |
|---|---|---|---|
| section:intro | hash-a | hash-a | Giữ nguyên, bỏ qua embedding |
| section:eligibility | hash-b | hash-c | Cập nhật hoặc thay thế |
| section:fees | Không có | hash-d | Tạo mới |
| section:old-process | hash-e | Không có | Xóa hoặc đánh dấu inactive |

Nếu không có logical key ổn định, có thể so sánh theo chunkId hoặc hash. Tuy nhiên, việc đổi chunker có thể làm nhiều chunk bị phân loại thành added/removed dù nội dung tương tự. Cần xem chunkerVersion là một phần của cấu hình generation và chủ động tái tạo tập chunk khi phiên bản thay đổi.

## 10. Ghi Document với ID và metadata rõ ràng trong Spring AI

Sau khi xác định chunk cần ghi, tạo Document với ID ổn định và metadata phục vụ truy vết:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("sourceId", sourceId);
metadata.put("sourceRevision", sourceRevision);
metadata.put("chunkId", chunkId);
metadata.put("chunkHash", chunkHash);
metadata.put("chunkIndex", chunkIndex);
metadata.put("generation", generation);
metadata.put("tenantId", tenantId);

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();
~~~

Sau đó có thể gửi Document tới VectorStore:

~~~java
vectorStore.add(List.of(document));
~~~

ID được gán rõ giúp pipeline có thể đối chiếu và xác minh bản ghi. Tuy nhiên, không suy ra rằng gọi add với ID đã tồn tại luôn cập nhật bản ghi cũ. Một backend có thể upsert, backend khác có thể từ chối duplicate hoặc xử lý theo quy tắc riêng. Phải kiểm tra implementation và thử nghiệm hành vi ghi lặp trước khi dựa vào ID ổn định.

Nếu backend không hỗ trợ upsert theo cách cần thiết, có thể xây dựng adapter riêng thực hiện thao tác thay thế hoặc dùng chiến lược generation mới. Không cập nhật metadata hoặc nội dung trực tiếp ở backend mà bỏ qua bước tạo lại embedding khi văn bản đã thay đổi.

## 11. Hai cách thay thế dữ liệu khi chunk thay đổi

### 11.1. Xóa rồi thêm lại

Với nguồn nhỏ và backend có thao tác xóa theo ID đáng tin cậy, pipeline có thể:

1. Xác định ID cũ cần thay.
2. Xóa ID cũ.
3. Tạo embedding và ghi Document mới.
4. Xác minh bản ghi mới.
5. Cập nhật manifest.

Ưu điểm là dễ hiểu và không giữ hai bản cùng logical key sau khi hoàn tất. Nhược điểm là nếu xóa thành công nhưng tạo mới thất bại, dữ liệu có thể tạm thời biến mất. Nếu xóa cả nguồn trước khi nạp lại, một lỗi giữa chừng có thể làm mất toàn bộ khả năng truy xuất của tài liệu.

Vì vậy, không nên xóa toàn bộ generation đang hoạt động trước khi generation mới đã sẵn sàng, trừ khi nghiệp vụ chấp nhận khoảng thời gian không có dữ liệu.

### 11.2. Ghi generation mới rồi chuyển active

Với tài liệu quan trọng, tạo generation mới độc lập:

1. Sinh generationId mới.
2. Ghi toàn bộ chunk vào generation mới với metadata generationId.
3. Xác minh số lượng, ID, nội dung và khả năng tìm kiếm.
4. Cập nhật manifest để generation mới trở thành active.
5. Truy vấn chỉ lấy generation active.
6. Xóa generation cũ sau thời gian giữ lại hoặc khi rollback không còn cần.

Cách này giảm rủi ro công bố một tập dữ liệu chỉ được ghi một phần. Việc chuyển active thường được quản lý ở database manifest hoặc cấu hình truy vấn; không mặc định thao tác ghi vector và đổi manifest nằm trong cùng transaction.

Filter generation phải được tạo ở phía máy chủ. Nếu truy vấn quên lọc generation, người dùng có thể nhận cả nội dung cũ và mới. Hãy kiểm tra mọi đường tìm kiếm, kể cả API truy vấn theo ID.

## 12. Xử lý chunk bị xóa khỏi nguồn

Một lỗi thường gặp là chỉ thêm hoặc cập nhật chunk mới nhưng không xóa chunk đã biến mất. Ví dụ tài liệu cũ có năm section, tài liệu mới chỉ còn bốn section. Nếu pipeline chỉ ghi bốn chunk mới, chunk của section thứ năm có thể vẫn được tìm thấy.

Manifest mới là cơ sở để xác định chunk đã bị loại:

~~~text
oldChunkIds = {A, B, C, D, E}
newChunkIds = {A, B, D, F}

unchanged = {A, D}
removed   = {C, E}
added     = {F}
~~~

Chỉ xóa ID thuộc đúng sourceId và generation cần xử lý. Không xóa dựa trên chunkIndex đơn lẻ vì nhiều nguồn có thể có cùng chỉ số. Nếu backend không hỗ trợ filter delete an toàn, lấy danh sách ID từ manifest rồi xóa theo batch.

Khi nguồn bị xóa hoàn toàn, tạo tombstone trong manifest để pipeline biết đây là yêu cầu xóa chứ không phải lỗi đọc nguồn. Sau đó xóa hoặc vô hiệu hóa toàn bộ chunk của sourceId, xác minh không còn kết quả và ghi nhận thời điểm hoàn tất.

## 13. Quản lý trạng thái job và retry

Một ingestion job nên có trạng thái đủ rõ để tiếp tục sau lỗi:

| Trạng thái | Ý nghĩa |
|---|---|
| DISCOVERED | Đã phát hiện nguồn cần xử lý |
| CLAIMED | Worker đã nhận quyền xử lý nguồn |
| EXTRACTING | Đang đọc và trích xuất nội dung |
| CHUNKING | Đang tạo chunk và fingerprint |
| EMBEDDING | Đang gọi EmbeddingModel |
| WRITING | Đang ghi vào VectorStore |
| VERIFYING | Đang kiểm tra dữ liệu đã ghi |
| READY | Generation mới đã được xác minh và công bố |
| FAILED | Lỗi cần xử lý hoặc retry |
| SUPERSEDED | Job bị thay thế bởi revision mới hơn |

Khi retry, không nhất thiết phải chạy lại tất cả bước. Pipeline có thể đọc manifest và trạng thái từng chunk để bỏ qua phần đã xác minh thành công. Tuy nhiên, không được chỉ dựa vào trạng thái worker ghi trước khi gọi backend; timeout có thể xảy ra sau khi Redis hoặc database đã ghi thành công nhưng trước khi ứng dụng nhận phản hồi.

Trong tình huống không rõ thao tác ghi đã thành công hay chưa, truy vấn kiểm tra theo ID hoặc dùng API idempotent của backend trước khi gửi lại. Nếu backend không thể xác minh theo ID qua abstraction chung, cần adapter hoặc truy vấn quản trị riêng.

## 14. Tránh hai worker xử lý cùng một nguồn

Hai job đồng thời có thể cùng đọc revision cũ, tạo generation mới và ghi đè manifest của nhau. Cần cơ chế claim hoặc khóa theo sourceId:

- Dùng unique constraint hoặc lease trong bảng job.
- Dùng optimistic locking với revision của manifest.
- Dùng distributed lock có TTL nếu phù hợp với hạ tầng.
- Kiểm tra job vẫn sở hữu lease trước khi công bố generation.
- Dùng sourceRevision để ngăn job cũ ghi đè kết quả của revision mới.

Ví dụ logic claim:

~~~text
claim(sourceId, requestedRevision):
    đọc manifest và lock hiện tại
    nếu worker khác đang giữ lease còn hiệu lực:
        trả BUSY
    nếu requestedRevision cũ hơn revision mới nhất:
        trả SUPERSEDED
    tạo lease với ownerId và expiresAt
    trả CLAIMED
~~~

Lease cần có thời hạn và cơ chế gia hạn khi job chạy lâu. Khi worker chết, lease hết hạn để job khác có thể tiếp tục. Khi worker cũ quay lại sau khi lease hết hạn, nó phải kiểm tra owner token hoặc revision trước khi ghi manifest; không được tiếp tục công bố dữ liệu dựa trên quyền đã hết hiệu lực.

Không dùng khóa trong bộ nhớ JVM để điều phối nhiều instance. Khóa cục bộ chỉ bảo vệ các thread trong cùng tiến trình và không ngăn một replica khác xử lý cùng nguồn.

## 15. Xử lý thay đổi parser, chunker và embedding model

Ngay cả khi file nguồn không đổi, kết quả vector vẫn có thể cần tạo lại khi cấu hình pipeline thay đổi:

| Thay đổi | Có cần xử lý lại? | Lý do |
|---|---|---|
| Parser đổi cách trích xuất | Thường có | Văn bản đầu vào có thể thay đổi |
| Chunker đổi kích thước hoặc ranh giới | Có | Tập chunk và ID có thể thay đổi |
| Quy tắc ghép heading/metadata vào text đổi | Có | Nội dung embedding thay đổi |
| Embedding model hoặc model version đổi | Có | Vector thuộc không gian embedding khác |
| Số chiều embedding đổi | Có | Index/schema vector không còn tương thích |
| Chỉ thay thông tin mô tả không tham gia embedding | Tùy chính sách | Có thể chỉ cần cập nhật metadata |
| Chỉ thay ingestedAt | Không cần tạo embedding | Đây là thông tin vận hành, không phải nội dung |

Nên lưu parserVersion, chunkerVersion, embeddingModel và cấu hình liên quan trong manifest. Fingerprint của pipeline có thể được tính từ các phiên bản này để xác định generation hiện tại có còn hợp lệ hay không.

Khi đổi embedding model, không trộn vector cũ và mới trong cùng index nếu chúng không cùng không gian biểu diễn. Tạo generation hoặc index mới, embedding lại tài liệu, kiểm thử truy xuất rồi chuyển traffic.

## 16. Ví dụ bộ điều phối ingest ở cấp ứng dụng

Ví dụ dưới đây mô tả cấu trúc điều phối, không phải một API có sẵn của Spring AI. Các thành phần repository, manifest và vector store adapter do ứng dụng triển khai:

~~~java
public IngestionOutcome ingest(Source source) {
    SourceManifest current = manifestRepository.find(source.id());

    String sourceHash = fingerprintService.hashSource(source);
    String pipelineVersion = pipelineConfig.fingerprint();

    if (current != null
            && current.sourceHash().equals(sourceHash)
            && current.pipelineVersion().equals(pipelineVersion)
            && current.status() == IngestionStatus.READY) {
        return IngestionOutcome.unchanged(source.id());
    }

    Lease lease = ingestionLock.claim(
        source.id(),
        source.revision()
    );

    if (!lease.acquired()) {
        return IngestionOutcome.busy(source.id());
    }

    try {
        List<PreparedChunk> desiredChunks =
            chunkPipeline.prepare(source);

        ChunkPlan plan = chunkPlanner.compare(
            current,
            desiredChunks
        );

        Generation generation =
            generationService.prepare(source, plan);

        generationService.writeChangedChunks(generation, plan);
        generationService.verify(generation, plan);
        generationService.activate(generation);
        generationService.cleanupSuperseded(source.id(), generation);

        return IngestionOutcome.completed(
            source.id(),
            generation.id()
        );
    } finally {
        ingestionLock.release(lease);
    }
}
~~~

Trong triển khai thực tế, cần xử lý việc lease hết hạn, exception, retry, ghi manifest và xác minh từng chunk. Phần finally chỉ minh họa việc giải phóng khóa; nếu worker không còn sở hữu lease thì thao tác release phải kiểm tra owner token để không xóa lease của worker mới.

Điểm quan trọng của bộ điều phối là so sánh sourceHash và pipelineVersion trước khi gọi embedding. Khi không thay đổi, pipeline kết thúc sớm. Khi có thay đổi, nó lập kế hoạch tập chunk mong đợi, ghi và xác minh generation mới rồi mới công bố.

## 17. Chọn điểm kiểm tra sau khi ghi

Một lệnh add hoàn tất không đồng nghĩa toàn bộ pipeline đã hoàn tất. Cần xác minh:

- Mỗi chunk mong đợi có ID đúng.
- Nội dung lưu trữ khớp chunkText đã chuẩn hóa.
- Metadata có sourceId, sourceRevision, generation và chunkHash đúng.
- Vector đã được lập chỉ mục với đúng số chiều.
- Không có ID ngoài manifest hiện hành.
- Chunk bị xóa không còn được truy xuất.
- Truy vấn mẫu tìm được nội dung mới và không trả phiên bản cũ.

Với PGvector, có thể dùng truy vấn chỉ đọc theo ID hoặc source metadata để đối chiếu. Với Redis, có thể dùng Search index hoặc API quản trị theo ID phù hợp. Với mỗi backend, giữ adapter xác minh riêng vì VectorStore abstraction không bảo đảm một API đọc Document theo ID dùng chung.

Nếu ghi theo batch, backend có thể xử lý một phần thành công trước khi batch báo lỗi. Lưu kết quả theo từng chunk hoặc xác minh lại toàn bộ ID mong đợi trước khi retry. Không giả định batch add luôn nguyên tử trên mọi vector store.

## 18. Đo hiệu quả và phát hiện bản ghi trùng

Theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| sourceIngestCount | Số nguồn được nhận xử lý |
| unchangedSourceCount | Số nguồn được bỏ qua do không đổi |
| chunkExpectedCount | Số chunk mong đợi |
| chunkUnchangedCount | Số chunk được tái sử dụng |
| chunkAddedCount | Số chunk mới |
| chunkUpdatedCount | Số chunk thay đổi |
| chunkRemovedCount | Số chunk cần dọn |
| embeddingRequestCount | Số request tạo embedding |
| vectorWriteCount | Số thao tác ghi |
| retryCount | Số lần retry |
| duplicateDetectedCount | Số bản ghi trùng được phát hiện |
| generationVerifyFailureCount | Số generation không qua xác minh |

Một nguồn không đổi nên có embeddingRequestCount gần bằng không sau lần ingest đầu, trừ trường hợp cache hoặc model yêu cầu xử lý lại. Nếu cùng sourceHash và pipelineVersion nhưng số chunk trong kho vẫn tăng sau mỗi lần chạy, có thể ID không ổn định hoặc backend không xử lý ID trùng như mong đợi.

Có thể phát hiện trùng theo tổ hợp sourceId, generation, chunkHash hoặc logicalKey. Không dùng nội dung giống nhau trên toàn kho làm tiêu chí xóa tự động, vì hai tài liệu độc lập có thể hợp lệ khi chứa cùng một đoạn văn.

## 19. Kiểm thử tính idempotent

Nên kiểm thử các trường hợp sau với backend thật hoặc test container tương thích:

1. Ingest một nguồn lần đầu và ghi lại số chunk.
2. Ingest lại nguyên nguồn; số chunk hiện hành không tăng.
3. Giả lập timeout sau khi backend đã ghi; retry không tạo bản sao.
4. Thay đổi một đoạn; chỉ chunk liên quan được tạo lại hoặc thay thế.
5. Xóa một section; chunk cũ không còn được tìm thấy.
6. Thay chunkerVersion; generation mới được tạo và generation cũ được dọn theo chính sách.
7. Thay embeddingModel; vector được tạo lại trong không gian mới.
8. Hai worker cùng nhận một sourceId; chỉ một worker công bố phiên bản hiện hành.
9. Job thất bại sau khi ghi một phần; lần chạy tiếp tục và hội tụ về manifest mong đợi.
10. Xóa nguồn; tombstone dẫn tới xóa toàn bộ chunk thuộc nguồn đó.

Không chỉ so sánh số lượng bản ghi. Cần so sánh tập ID, hash, metadata, generation và kết quả tìm kiếm. Hai kho có cùng số lượng bản ghi vẫn có thể chứa sai nội dung hoặc còn sót chunk cũ.

## 20. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo UUID ngẫu nhiên mỗi lần ingest | Cùng chunk tạo nhiều bản ghi | Dùng ID xác định từ khóa logic |
| Cho rằng VectorStore.add luôn upsert | Retry có thể bị từ chối hoặc tạo bản sao | Kiểm tra semantics theo backend |
| Chỉ so sánh sourceHash | Bỏ sót thay đổi parser, chunker hoặc model | So sánh cả pipelineVersion |
| Dùng chunkIndex làm ID duy nhất | Chỉnh sửa đầu tài liệu làm ID lệch | Dùng logical key ổn định hơn |
| Không lưu manifest | Không biết chunk cũ cần xóa | Lưu tập ID và hash đã công bố |
| Chỉ thêm chunk mới | Chunk đã bị xóa vẫn được truy xuất | So sánh old set và desired set |
| Xóa dữ liệu cũ trước khi ghi mới | Job lỗi có thể làm tài liệu biến mất | Dùng generation và kích hoạt sau xác minh |
| Retry mù sau timeout | Không biết thao tác trước đã thành công chưa | Kiểm tra theo ID trước khi retry |
| Khóa chỉ trong JVM | Worker ở replica khác vẫn chạy đồng thời | Dùng lease/lock dùng chung |
| Công bố manifest trước khi ghi xong | Truy vấn thấy generation thiếu dữ liệu | Chỉ activate sau verify |
| Không có tombstone | Nguồn bị xóa nhưng vector vẫn còn | Biểu diễn xóa như một sự kiện vòng đời |

## 21. Quy trình ingest lặp an toàn

~~~mermaid
flowchart TD
    A["Nhận sự kiện nguồn"] --> B["Claim lease theo sourceId"]
    B --> C["Đọc nguồn và tính sourceHash"]
    C --> D{"Hash và pipelineVersion không đổi?"}
    D -->|Có| E["Đánh dấu unchanged và kết thúc"]
    D -->|Không| F["Parse và tạo chunk mong đợi"]
    F --> G["Tính chunkId và chunkHash"]
    G --> H["So sánh manifest cũ/mới"]
    H --> I["Tạo embedding cho chunk thay đổi"]
    I --> J["Ghi generation mới"]
    J --> K["Xác minh ID, nội dung, metadata và search"]
    K --> L{"Generation hợp lệ?"}
    L -->|Không| M["Ghi lỗi và retry có kiểm soát"]
    L -->|Có| N["Activate manifest mới"]
    N --> O["Dọn chunk/generation cũ"]
    O --> P["Ghi nhận READY và release lease"]
    M --> Q["Giữ generation cũ đang hoạt động"]
~~~

Quy trình này bảo đảm dữ liệu cũ vẫn có thể phục vụ tìm kiếm trong khi generation mới được chuẩn bị. Nếu nguồn không đổi, pipeline không cần tạo embedding hoặc ghi lại vector. Nếu có thay đổi, chỉ những chunk cần thiết được xử lý và dữ liệu cũ chỉ được dọn sau khi bản mới đã được xác minh.

## 22. Nguyên tắc áp dụng trong Spring AI

Khi thiết kế việc nhập lại dữ liệu không tạo bản ghi trùng, hãy áp dụng:

1. Tạo sourceId ổn định và phân biệt sourceRevision với ingestionRunId.
2. Tính sourceHash và chunkHash từ nội dung chuẩn hóa có quy tắc.
3. Theo dõi parserVersion, chunkerVersion và embeddingModel trong manifest.
4. Dùng logical key hoặc content hash để tạo ID xác định cho chunk.
5. So sánh manifest cũ với tập chunk mong đợi để nhận diện unchanged, changed, added và removed.
6. Chỉ tạo embedding cho nội dung hoặc cấu hình thực sự thay đổi.
7. Không giả định VectorStore.add có semantics upsert giống nhau ở mọi backend.
8. Xác minh ID, nội dung, metadata và khả năng truy xuất trước khi công bố generation.
9. Dọn chunk cũ và xử lý tombstone khi nguồn hoặc section bị xóa.
10. Dùng lease, optimistic locking hoặc cơ chế điều phối dùng chung để ngăn ingest cạnh tranh.
11. Retry dựa trên trạng thái đã xác minh, không gửi lại mù sau timeout.
12. Theo dõi số chunk, request embedding, bản ghi trùng và lỗi xác minh.

Một ingestion pipeline idempotent không chỉ tránh gọi add hai lần. Nó quản lý trạng thái mong đợi của từng nguồn, biết dữ liệu nào đã có, dữ liệu nào thay đổi và dữ liệu nào phải bị loại bỏ. Khi kết hợp fingerprint, manifest, ID ổn định, xác minh backend và công bố generation có kiểm soát, ứng dụng Spring AI có thể đồng bộ tài liệu lặp lại mà không làm kho vector phình to bởi các bản ghi trùng.
