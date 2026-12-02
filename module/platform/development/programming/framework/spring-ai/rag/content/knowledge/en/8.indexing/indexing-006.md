# Xóa đoạn cũ trước hoặc trong quá trình thay phiên bản tài liệu

Trong ứng dụng **SPRING_AI_RAG**, một tài liệu thường được chia thành nhiều chunk, tạo embedding và lưu trong vector store. Khi tài liệu nguồn được sửa, thay phiên bản hoặc bị thu hồi, các chunk cũ cũng cần được xử lý. Nếu chỉ nạp chunk mới mà không xóa hoặc vô hiệu hóa chunk cũ, hệ thống có thể truy xuất đồng thời nội dung đã hết hiệu lực và nội dung hiện hành. Nếu xóa chunk cũ quá sớm rồi việc lập chỉ mục phiên bản mới thất bại, ứng dụng có thể mất toàn bộ bằng chứng cho tài liệu đó.

Vì vậy, thay phiên bản tài liệu là một quy trình cập nhật dữ liệu có nhiều bước: xác định các chunk thuộc phiên bản cũ, tạo và lập chỉ mục phiên bản mới, kiểm tra kết quả, chuyển trạng thái phiên bản đang được phục vụ, rồi dọn dẹp dữ liệu cũ. Thứ tự thực hiện cần bảo đảm hệ thống luôn có một phiên bản hợp lệ để truy xuất hoặc có trạng thái rõ ràng rằng tài liệu đang được cập nhật.

Bài học này trình bày cách quản lý vòng đời chunk, lựa chọn thời điểm xóa, thiết kế cập nhật an toàn, xử lý lỗi và đồng bộ giữa kho metadata với vector store trong pipeline Spring AI.

## 1. Vì sao phải xử lý chunk cũ khi tài liệu thay đổi?

Giả sử tài liệu quy định thời hạn lưu nhật ký được cập nhật từ 30 ngày lên 45 ngày. Sau khi lập chỉ mục lại, vector store có thể chứa cả hai nội dung:

- Chunk cũ: “Nhật ký ứng dụng được lưu trong 30 ngày.”
- Chunk mới: “Nhật ký ứng dụng được lưu trong 45 ngày.”

Cả hai chunk đều liên quan mạnh đến câu hỏi “Nhật ký ứng dụng được lưu trong bao lâu?”. Nếu bộ truy xuất trả về cả hai, chat model có thể chọn nhầm nội dung cũ, tổng hợp hai phiên bản hoặc đưa ra câu trả lời mâu thuẫn. Dẫn nguồn cũng có thể trỏ đến một tài liệu đã bị thay thế.

Một số tình huống cần xử lý chunk cũ:

- Tài liệu được sửa nội dung hoặc cập nhật chính sách.
- Tài liệu được thay bằng phiên bản mới.
- Một phần tài liệu bị xóa hoặc không còn được phép sử dụng.
- Quy trình chuẩn hóa, chunking hoặc embedding model thay đổi khiến chỉ mục cần tạo lại.
- Tài liệu bị thu hồi, hết hiệu lực hoặc nguồn dữ liệu không còn được phép truy cập.

Cần phân biệt **xóa phiên bản cũ** với **xóa tài liệu hoàn toàn**. Khi thay phiên bản, dữ liệu mới cần trở thành phiên bản hoạt động và dữ liệu cũ được dọn dẹp theo chính sách lưu giữ. Khi tài liệu bị thu hồi hoàn toàn, hệ thống cần ngăn truy xuất ngay, sau đó xóa các chunk và bản sao liên quan theo quy trình xóa dữ liệu.

## 2. Xác định chính xác chunk cần xóa

Không nên xóa dựa trên nội dung văn bản hoặc chỉ số chunk đơn lẻ. Mỗi chunk cần có định danh ổn định và metadata cho phép truy ngược về tài liệu, phiên bản và lần lập chỉ mục đã tạo ra nó.

Một bộ metadata có thể gồm:

| Trường | Mục đích |
|---|---|
| ``document_id`` | Định danh tài liệu nguồn |
| ``document_version`` | Phiên bản nội dung tài liệu |
| ``index_generation`` | Lần tạo chỉ mục hoặc pipeline generation |
| ``chunk_id`` | Định danh chunk trong tài liệu |
| ``source_uri`` | Vị trí nguồn để kiểm chứng và dẫn nguồn |
| ``content_hash`` | Phát hiện nội dung chunk thay đổi |
| ``embedding_profile`` | Mô hình và cấu hình embedding |
| ``normalization_profile`` | Quy tắc chuẩn hóa văn bản |
| ``index_status`` | Trạng thái như STAGED, ACTIVE hoặc RETIRED |
| ``created_at`` | Thời điểm chunk được lập chỉ mục |

### 2.1. Thiết kế ID không phụ thuộc vị trí đơn thuần

Nếu dùng ID như ``document-123-chunk-4``, chunk thứ 4 có thể mang nội dung khác sau khi tài liệu được chia lại. Một lần lập chỉ mục mới có thể ghi đè chunk cũ trước khi xác định đầy đủ những chunk cần xóa.

Có thể tạo ID theo tài liệu, phiên bản và định danh nội dung hoặc vị trí:

```text
document_id / document_version / chunk_key
policy-123 / v3 / 7f3a...
policy-123 / v4 / a92c...
```

Ví dụ, ``chunk_key`` có thể dựa trên hash nội dung đã chuẩn hóa kết hợp vị trí hoặc định danh đoạn. Không nên dùng hash nội dung đơn lẻ làm ID toàn cục nếu hai tài liệu khác nhau có thể chứa cùng một đoạn. Định danh cần bảo đảm các chunk thuộc hai tài liệu hoặc hai phiên bản không vô tình ghi đè lẫn nhau.

Khi lập chỉ mục, hãy lưu danh sách ID chunk đã tạo vào catalog hoặc cơ sở dữ liệu quản lý tài liệu. Danh sách này giúp xóa chính xác các bản ghi cũ ngay cả khi vector store không hỗ trợ lọc xóa theo metadata.

### 2.2. Lưu quan hệ giữa tài liệu và chunk

Một catalog có thể theo dõi cấu trúc:

| Tài liệu | Phiên bản | Trạng thái | Số chunk | Thời điểm |
|---|---|---|---:|---|
| policy-123 | v2 | RETIRED | 18 | 2026-10-01 |
| policy-123 | v3 | ACTIVE | 21 | 2026-11-10 |
| policy-456 | v1 | ACTIVE | 9 | 2026-11-12 |

Catalog cũng nên lưu các ID chunk của từng phiên bản. Vector store phục vụ tìm kiếm gần đúng; catalog quản lý vòng đời, trạng thái và quan hệ nguồn. Tách hai trách nhiệm giúp ứng dụng không phải suy đoán dữ liệu nào cần xóa từ kết quả tìm kiếm.

## 3. Chọn thời điểm xóa chunk cũ

Có ba cách tiếp cận thường gặp. Mỗi cách có ảnh hưởng khác nhau đến khả năng truy xuất trong lúc cập nhật.

### 3.1. Xóa cũ trước, sau đó ghi phiên bản mới

Quy trình:

1. Tìm toàn bộ ID chunk thuộc phiên bản đang hoạt động.
2. Xóa các ID đó khỏi vector store.
3. Chia tài liệu mới thành chunk.
4. Tạo embedding và ghi chunk mới.
5. Kiểm tra số lượng và khả năng truy xuất.
6. Đánh dấu phiên bản mới là hoạt động.

Ưu điểm là không có hai phiên bản cùng xuất hiện trong kết quả tìm kiếm sau khi xóa thành công. Quy trình này đơn giản cho thí nghiệm nhỏ hoặc hệ thống chấp nhận khoảng thời gian tài liệu tạm thời không truy xuất được.

Rủi ro là nếu embedding service, vector store hoặc tiến trình ứng dụng lỗi sau khi xóa, tài liệu không còn chunk nào để trả lời. Nếu nguồn cũ không được lưu hoặc không có khả năng lập chỉ mục lại, việc khôi phục có thể khó khăn. Vì vậy, chỉ dùng cách này khi khoảng trống truy xuất được chấp nhận và nguồn chuẩn có thể phục hồi.

### 3.2. Ghi phiên bản mới trước, sau đó xóa cũ

Quy trình:

1. Tạo chunk và embedding cho phiên bản mới.
2. Ghi chunk mới vào vector store.
3. Kiểm tra phiên bản mới.
4. Chuyển ứng dụng sang phiên bản mới.
5. Xóa chunk cũ.

Ưu điểm là dữ liệu cũ vẫn còn trong lúc chuẩn bị dữ liệu mới. Nếu việc lập chỉ mục thất bại trước bước chuyển đổi, phiên bản đang hoạt động vẫn có thể phục vụ truy vấn.

Rủi ro là hai phiên bản cùng tồn tại trong vector store. Nếu truy xuất không lọc theo phiên bản hoạt động, kết quả có thể chứa nội dung cũ. Cần có cơ chế phân biệt trạng thái phiên bản và bảo đảm mọi truy vấn chỉ nhận chunk thuộc phiên bản đang được phục vụ. Việc xóa cũ nên có thể chạy lại nếu lần đầu thất bại.

### 3.3. Tạo chỉ mục mới, kiểm tra rồi chuyển phiên bản hoạt động

Đây là cách phù hợp khi ưu tiên tính liên tục và cần kiểm soát rõ trạng thái. Quy trình có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["Nhận phiên bản tài liệu mới"] --> B["Tạo chunk và embedding"]
    B --> C["Ghi vào vùng chỉ mục STAGED"]
    C --> D["Kiểm tra số lượng, metadata và truy xuất"]
    D --> E{"Đạt yêu cầu?"}
    E -- "Không" --> F["Giữ phiên bản cũ hoạt động"]
    E -- "Có" --> G["Chuyển active version"]
    G --> H["Truy vấn chỉ phiên bản mới"]
    H --> I["Đưa chunk cũ vào hàng đợi dọn dẹp"]
    I --> J["Xóa chunk cũ và xác nhận"]
```

Phiên bản mới chỉ được công bố sau khi đã ghi và kiểm tra đầy đủ. Việc chuyển trạng thái hoạt động cần được điều phối qua một nguồn trạng thái có thẩm quyền, chẳng hạn catalog trong cơ sở dữ liệu quan hệ. Sau khi chuyển, tác vụ dọn dẹp có thể chạy nền.

Nếu vector store hỗ trợ alias, collection hoặc index generation, có thể xây dựng chỉ mục mới độc lập rồi chuyển alias sang chỉ mục mới. Nếu chỉ có một collection, có thể lưu phiên bản trong metadata và áp dụng bộ lọc theo catalog. Cần xác minh khả năng lọc và cập nhật metadata của vector store đang dùng.

## 4. Không giả định thao tác vector store và catalog là một transaction

Trong nhiều hệ thống, catalog nằm trong cơ sở dữ liệu quan hệ còn vector nằm trong vector store riêng. Một transaction của cơ sở dữ liệu quan hệ thường không bao trùm thao tác ghi hoặc xóa ở dịch vụ vector store. Vì vậy, không thể mặc định rằng một ``@Transactional`` sẽ hoàn tác được cả hai phía.

Ví dụ, ứng dụng thực hiện:

1. Ghi chunk mới vào vector store.
2. Cập nhật catalog thành ACTIVE.
3. Xóa chunk cũ.

Nếu bước 2 thành công nhưng bước 3 thất bại, dữ liệu cũ vẫn còn. Nếu bước 1 thành công nhưng bước 2 thất bại, chunk mới tồn tại nhưng chưa được công bố. Các trạng thái trung gian này cần được mô hình hóa rõ ràng.

Một cách xử lý là dùng quy trình nhiều bước có thể tiếp tục sau lỗi:

- Catalog ghi nhận yêu cầu cập nhật với ID tác vụ và trạng thái.
- Tác vụ ghi chunk mới và lưu danh sách ID đã ghi.
- Ứng dụng kiểm tra dữ liệu mới.
- Catalog chuyển con trỏ phiên bản hoạt động bằng thao tác cập nhật có kiểm soát.
- Tác vụ dọn dẹp xóa ID cũ và ghi nhận kết quả.
- Nếu tiến trình dừng giữa chừng, worker nền đọc trạng thái và tiếp tục bước còn thiếu.

Có thể dùng transactional outbox để ghi sự kiện yêu cầu lập chỉ mục hoặc xóa vào cùng transaction với thay đổi catalog. Một tiến trình nền đọc sự kiện và thực hiện thao tác trên vector store. Cơ chế này giúp không mất yêu cầu khi ứng dụng dừng đột ngột sau khi commit catalog, nhưng vẫn cần xử lý retry và thao tác lặp an toàn.

## 5. Thiết kế trạng thái vòng đời của phiên bản

Một phiên bản tài liệu có thể đi qua các trạng thái:

| Trạng thái | Ý nghĩa | Có được truy xuất? |
|---|---|---|
| RECEIVED | Đã nhận nguồn mới | Không |
| PROCESSING | Đang trích xuất, chuẩn hóa và chia chunk | Không |
| STAGED | Đang ghi dữ liệu vào chỉ mục mới | Không |
| READY | Đã ghi và vượt qua kiểm tra | Chưa, chờ công bố |
| ACTIVE | Đang được dùng để trả lời | Có |
| RETIRED | Đã bị thay thế | Không |
| DELETING | Đang xóa các chunk cũ | Không |
| DELETED | Đã xóa và xác nhận | Không |
| FAILED | Quá trình xử lý thất bại | Không, trừ khi phiên bản cũ vẫn ACTIVE |

Không nhất thiết mọi ứng dụng phải triển khai đầy đủ tất cả trạng thái. Điều quan trọng là phải phân biệt phiên bản đang chuẩn bị, phiên bản đã sẵn sàng, phiên bản đang hoạt động và phiên bản cần dọn dẹp.

Khi chuyển phiên bản, catalog nên kiểm tra phiên bản hiện hành trước khi cập nhật. Nếu hai tác vụ đồng thời cùng thay một tài liệu, tác vụ đến sau có thể vô tình công bố phiên bản dựa trên trạng thái cũ. Có thể dùng optimistic locking, số phiên bản tăng dần hoặc khóa theo ``document_id`` để ngăn cập nhật cạnh tranh.

## 6. Lọc phiên bản khi truy xuất

Xóa vật lý có thể diễn ra chậm hoặc thất bại tạm thời. Vì vậy, cơ chế truy xuất cần bảo đảm chunk đã RETIRED không được đưa vào prompt.

Một số cách thực hiện:

- Lọc theo ``document_version`` hoặc trạng thái ACTIVE trong vector store nếu hỗ trợ bộ lọc metadata phù hợp.
- Lưu phiên bản hoạt động trong catalog và kiểm tra kết quả truy xuất theo catalog trước khi ghép ngữ cảnh.
- Dùng collection hoặc index generation riêng cho từng đợt cập nhật, sau đó chuyển alias.
- Với hệ thống nhiều tenant, kết hợp lọc phiên bản với lọc quyền truy cập và tenant ở phía server.

Nếu lọc hậu kỳ sau khi lấy top-k, chunk cũ có thể chiếm các vị trí đầu rồi bị loại bỏ, khiến số kết quả còn lại quá ít. Có thể truy xuất dư một số ứng viên, lọc theo phiên bản rồi bổ sung truy vấn khi thiếu bằng chứng; tuy nhiên, lọc phía vector store thường hiệu quả hơn nếu được hỗ trợ.

Không nên dựa vào prompt để yêu cầu chat model bỏ qua phiên bản cũ. Chat model có thể vẫn sử dụng thông tin đã được đưa vào ngữ cảnh. Kiểm soát phiên bản cần được thực hiện trước khi tạo prompt.

## 7. Ví dụ quản lý chunk ID với Spring AI

Spring AI cung cấp abstraction ``VectorStore`` để thêm và xóa tài liệu. Cách tạo ID, lọc metadata và các khả năng cụ thể có thể khác theo phiên bản hoặc implementation của vector store. Ví dụ dưới đây minh họa việc lưu ID chunk theo phiên bản trong catalog để có thể xóa chính xác.

### 7.1. Tạo chunk với định danh và metadata

```java
String documentId = "policy-123";
String version = "v4";

List<Document> chunks = chunker.chunk(sourceText).stream()
        .map(chunk -> {
            String chunkId = documentId + ":" + version + ":" + chunk.key();

            Map<String, Object> metadata = Map.of(
                    "document_id", documentId,
                    "document_version", version,
                    "index_status", "STAGED",
                    "source_uri", sourceUri,
                    "chunk_id", chunk.key()
            );

            return new Document(chunkId, chunk.text(), metadata);
        })
        .toList();

vectorStore.add(chunks);

// Lưu chính xác ID các chunk đã tạo vào catalog để phục vụ quản lý vòng đời.
catalog.recordChunkIds(documentId, version,
        chunks.stream().map(Document::getId).toList());
```

Đoạn mã trên là ví dụ cấu trúc; kiểu chunk và catalog là thành phần do ứng dụng định nghĩa. Trong triển khai thật, cần xử lý trường hợp ghi vector thành công nhưng lưu danh sách ID thất bại. Có thể lưu danh sách ID dự kiến trước khi ghi, dùng tác vụ có trạng thái và đối soát với vector store để phục hồi.

### 7.2. Xóa phiên bản cũ bằng danh sách ID đã lưu

```java
void deleteVersion(String documentId, String oldVersion) {
    List<String> oldChunkIds =
            catalog.findChunkIds(documentId, oldVersion);

    if (oldChunkIds.isEmpty()) {
        catalog.markVersionDeleted(documentId, oldVersion);
        return;
    }

    vectorStore.delete(oldChunkIds);

    catalog.markVersionDeleted(documentId, oldVersion);
}
```

Xóa theo ID giúp giới hạn phạm vi thao tác chính xác. Nếu vector store hỗ trợ xóa theo filter metadata, ứng dụng có thể dùng ``document_id`` và ``document_version`` làm điều kiện. Cần xác minh cú pháp filter và khả năng xóa của implementation Spring AI đang sử dụng. Không xóa chỉ theo ``document_id`` khi tài liệu mới đã được ghi vào cùng kho, vì thao tác đó có thể xóa cả phiên bản mới.

### 7.3. Điều phối thay phiên bản có kiểm soát

Mã dưới đây mô tả thứ tự nghiệp vụ. Các phương thức catalog là API của ứng dụng, còn việc chuyển ACTIVE phải được thực hiện bằng cập nhật có kiểm soát trong nguồn trạng thái có thẩm quyền.

```java
public void replaceDocument(
        String documentId,
        String expectedActiveVersion,
        String newVersion,
        String sourceText) {

    // 1. Tạo và ghi phiên bản mới ở trạng thái chưa công bố.
    List<Document> newChunks =
            chunkFactory.create(documentId, newVersion, sourceText);

    catalog.beginReplacement(
            documentId, expectedActiveVersion, newVersion);

    vectorStore.add(newChunks);
    catalog.recordChunkIds(
            documentId,
            newVersion,
            newChunks.stream().map(Document::getId).toList());

    // 2. Xác minh chỉ mục mới trước khi công bố.
    indexVerifier.verify(documentId, newVersion, newChunks);

    // 3. Chỉ chuyển nếu phiên bản hiện tại vẫn là phiên bản dự kiến.
    catalog.activateVersion(
            documentId, expectedActiveVersion, newVersion);

    // 4. Dọn dẹp cũ bằng tác vụ có thể retry.
    cleanupQueue.enqueue(documentId, expectedActiveVersion);
}
```

Ví dụ không phải một transaction phân tán hoàn chỉnh. Nếu ``vectorStore.add`` thành công nhưng bước lưu catalog hoặc xác minh thất bại, ứng dụng phải giữ phiên bản cũ hoạt động và ghi nhận phiên bản mới để có thể retry hoặc dọn dẹp. Nếu chuyển ACTIVE thành công nhưng tác vụ xóa cũ thất bại, bộ lọc truy xuất vẫn phải loại phiên bản cũ; tác vụ dọn dẹp có thể chạy lại sau.

Không đặt toàn bộ các lệnh trên trong một transaction cơ sở dữ liệu rồi cho rằng thao tác vector store sẽ được rollback tự động.

## 8. Xử lý lỗi, retry và thao tác lặp an toàn

Các thao tác ghi hoặc xóa có thể timeout dù phía vector store đã xử lý xong. Nếu ứng dụng gửi lại yêu cầu mà không có định danh ổn định, có thể tạo bản ghi trùng hoặc xóa nhầm dữ liệu.

### 8.1. Làm cho thao tác có thể chạy lại

- Dùng ID chunk xác định theo tài liệu, phiên bản và chunk key.
- Ghi nhận ID tác vụ thay phiên bản và trạng thái từng bước.
- Xóa theo danh sách ID của đúng phiên bản.
- Khi xóa lại một ID đã không còn tồn tại, coi đó là trạng thái đã đạt được nếu API và chính sách của kho cho phép.
- Không chuyển trạng thái DELETED chỉ vì đã gửi yêu cầu xóa; cần có xác nhận phù hợp từ vector store hoặc bước đối soát.
- Retry có giới hạn, backoff và phân loại lỗi tạm thời với lỗi dữ liệu hoặc cấu hình.

### 8.2. Bảng tình huống phục hồi

| Tình huống | Trạng thái cần giữ | Hành động phục hồi |
|---|---|---|
| Embedding phiên bản mới thất bại | Phiên bản cũ vẫn ACTIVE | Retry tạo embedding hoặc đánh dấu phiên bản mới FAILED |
| Ghi vector mới timeout | Chưa công bố phiên bản mới | Đối soát ID đã ghi, tiếp tục ghi phần thiếu theo ID ổn định |
| Catalog không lưu được ID chunk | Phiên bản mới chưa READY | Đối soát theo generation hoặc ID dự kiến rồi lưu lại |
| Kiểm tra chỉ mục mới thất bại | Phiên bản cũ vẫn ACTIVE | Giữ bản mới ở STAGED/FAILED để điều tra |
| Chuyển ACTIVE thất bại do xung đột | Không thay đổi phiên bản hiện hành | Đọc lại catalog, xác định tác vụ mới hơn và hủy hoặc làm mới kế hoạch |
| Xóa chunk cũ timeout | Phiên bản mới vẫn ACTIVE | Đưa tác vụ xóa vào hàng đợi retry và đối soát |
| Ứng dụng dừng giữa các bước | Trạng thái tác vụ được lưu bền vững | Worker nền tiếp tục từ bước chưa hoàn tất |

Một tác vụ dọn dẹp nên có thể chạy nhiều lần mà không làm hỏng phiên bản đang hoạt động. Nếu xóa theo filter, phải giới hạn filter bằng cả tài liệu, phiên bản và generation để tránh xóa dữ liệu mới.

### 8.3. Giữ khả năng rollback

Không xóa phiên bản cũ ngay sau khi chuyển ACTIVE nếu ứng dụng cần thời gian xác nhận chất lượng phiên bản mới. Có thể giữ dữ liệu cũ ở trạng thái RETIRED trong một khoảng thời gian theo chính sách, nhưng phải bảo đảm truy xuất không đưa dữ liệu đó vào prompt.

Nếu phát hiện lỗi nội dung ở phiên bản mới, có thể chuyển con trỏ hoạt động về phiên bản cũ khi dữ liệu cũ vẫn còn. Rollback cần ghi lại lý do, người hoặc tác vụ thực hiện và phiên bản trước/sau. Sau khi hết thời hạn rollback, tác vụ dọn dẹp mới xóa vật lý dữ liệu cũ.

## 9. Cập nhật một phần tài liệu và xóa chunk không còn tương ứng

Không phải mọi lần cập nhật đều yêu cầu thay toàn bộ tài liệu. Nếu chỉ một mục thay đổi, ứng dụng có thể so sánh hash của các chunk sau chuẩn hóa:

- Chunk có cùng ID và cùng hash: có thể giữ lại nếu cách chia chunk, embedding profile và metadata ngữ nghĩa không đổi.
- Chunk có nội dung thay đổi: tạo embedding mới và thay bản ghi tương ứng.
- Chunk không còn xuất hiện trong phiên bản mới: đưa vào danh sách xóa.
- Chunk mới phát sinh: tạo embedding và thêm vào chỉ mục.

Tuy nhiên, thay đổi ở đầu tài liệu có thể làm ranh giới chunk dịch chuyển, khiến nhiều chunk phía sau thay đổi dù một đoạn nội dung chỉ sửa nhỏ. Nếu chunking dựa trên vị trí hoặc kích thước cố định, cần so sánh theo hash nội dung và ngữ cảnh, đồng thời kiểm tra metadata. Nếu cấu trúc tài liệu thay đổi lớn hoặc profile chunking thay đổi, lập chỉ mục lại toàn bộ tài liệu thường dễ kiểm soát hơn.

Không tái sử dụng vector cũ chỉ vì văn bản nhìn gần giống. Nếu embedding text đã thay đổi do thêm tiêu đề, thay metadata ngữ nghĩa hoặc đổi quy tắc chuẩn hóa, vector cần được tạo lại cho chunk bị ảnh hưởng.

## 10. Quan sát quá trình xóa và kiểm tra kết quả

Một quy trình cập nhật chỉ đáng tin cậy khi có thể biết dữ liệu nào đã được thêm, công bố, nghỉ hưu và xóa.

Nên ghi nhận các thông tin:

- ID tài liệu, phiên bản cũ và phiên bản mới.
- ID tác vụ và generation lập chỉ mục.
- Số chunk dự kiến, số chunk ghi thành công và số chunk được xác nhận.
- Thời điểm bắt đầu/kết thúc từng bước.
- Số ID chunk cần xóa, số ID đã xóa và số lần retry.
- Trạng thái ACTIVE hiện tại trong catalog.
- Lỗi từ embedding service, vector store hoặc catalog.
- Thời gian từ lúc phiên bản mới được công bố đến khi dữ liệu cũ được dọn sạch.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Indexing success rate | Tỷ lệ tác vụ lập chỉ mục hoàn thành |
| Replacement duration | Thời gian từ lúc nhận phiên bản mới đến khi công bố |
| Cleanup lag | Khoảng trễ từ lúc phiên bản cũ bị retire đến khi xóa xong |
| Stale chunk count | Số chunk cũ còn tồn tại trong vector store |
| Duplicate version retrieval | Tần suất truy vấn nhận chunk từ nhiều phiên bản của cùng tài liệu |
| Retry count | Số lần thử lại khi ghi hoặc xóa |
| Active chunk count | Số chunk đang được phép truy xuất theo catalog |

Log cần có correlation ID để nối các bước ingest, embedding, ghi vector, chuyển ACTIVE và dọn dẹp. Tránh ghi nội dung tài liệu hoặc dữ liệu cá nhân vào log nếu không cần thiết; dùng ID và metadata tối thiểu để chẩn đoán.

### 10.1. Các kiểm tra sau khi thay phiên bản

Trước khi kết thúc tác vụ, kiểm tra:

1. Catalog chỉ xác định một phiên bản ACTIVE cho tài liệu.
2. Phiên bản mới có đủ số chunk dự kiến hoặc sai lệch đã được giải thích.
3. Truy vấn thử tìm được nội dung mới bằng câu hỏi đại diện.
4. Kết quả không chứa chunk thuộc phiên bản RETIRED.
5. Trích dẫn trỏ đến nguồn và phiên bản mới.
6. Các bộ lọc tenant và quyền truy cập vẫn được áp dụng.
7. Tác vụ xóa cũ đã hoàn thành hoặc có trạng thái retry rõ ràng.
8. Có thể khôi phục hoặc tiếp tục xử lý nếu tác vụ bị gián đoạn.

Đừng chỉ kiểm tra số lượng vector trong kho. Số lượng đúng không chứng minh các chunk thuộc đúng tài liệu, đúng phiên bản hoặc có thể truy xuất được.

## 11. Nguyên tắc lựa chọn chiến lược

- **Thí nghiệm đơn giản, chấp nhận gián đoạn:** có thể xóa cũ trước rồi nạp mới, miễn là nguồn chuẩn luôn có thể lập chỉ mục lại.
- **Ứng dụng cần duy trì truy xuất:** ghi phiên bản mới, xác minh rồi chuyển ACTIVE; dọn dẹp phiên bản cũ bằng tác vụ nền.
- **Tái lập chỉ mục quy mô lớn:** tạo index generation mới, kiểm tra và chuyển alias hoặc con trỏ hoạt động.
- **Cập nhật thường xuyên và từng phần:** theo dõi ID/hash của chunk, chỉ thay phần thay đổi khi quy tắc chunking và metadata đủ ổn định.
- **Dữ liệu cần xóa theo yêu cầu:** vô hiệu hóa khả năng truy xuất ngay, sau đó xóa vector, nội dung lưu trữ, cache và bản sao liên quan theo chính sách.

Dù chọn cách nào, ứng dụng cần xác định một nguồn trạng thái có thẩm quyền cho phiên bản đang hoạt động, lưu lại danh sách chunk theo phiên bản và thiết kế tác vụ xóa có thể retry. Với Spring AI, ``VectorStore`` cung cấp điểm tích hợp chung cho thao tác thêm và xóa, còn tính năng filter, update, alias và bảo đảm nhất quán phụ thuộc vector store cụ thể. Hãy xác minh khả năng của implementation trước khi thiết kế quy trình vận hành.

Một quy trình thay phiên bản tốt giúp RAG luôn truy xuất đúng nội dung đang có hiệu lực, tránh trộn bằng chứng cũ với mới, đồng thời phục hồi được khi một bước lập chỉ mục hoặc dọn dẹp gặp lỗi. Điều đó trực tiếp cải thiện độ tin cậy của câu trả lời và khả năng giải thích nguồn dữ liệu mà ứng dụng đã sử dụng.
