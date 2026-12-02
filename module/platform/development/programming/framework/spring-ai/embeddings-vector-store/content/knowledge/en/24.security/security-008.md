# Thiết kế thời hạn lưu giữ và xóa dữ liệu khỏi chỉ mục, bản sao, bản sao lưu

Trong hệ thống tìm kiếm ngữ nghĩa, dữ liệu không chỉ nằm ở tài liệu nguồn. Khi ứng dụng đưa tài liệu vào Spring AI, nội dung thường được chia thành các đoạn nhỏ (chunk), chuyển thành vector embedding, gắn metadata rồi ghi vào VectorStore. Trong quá trình vận hành, dữ liệu còn có thể xuất hiện trong cache, bản sao đọc, snapshot, log, hàng đợi xử lý và bản sao lưu.

Vì vậy, xóa một tài liệu khỏi nơi lưu trữ ban đầu chưa đủ để kết luận dữ liệu đã được xóa khỏi hệ thống. Một chính sách lưu giữ đáng tin cậy phải xác định dữ liệu nào được giữ, giữ trong bao lâu, sự kiện nào bắt đầu tính thời hạn, nơi nào phải nhận lệnh xóa và bằng chứng nào xác nhận việc xóa đã hoàn tất.

Bài học này tập trung vào vòng đời của dữ liệu trong ứng dụng Spring AI sử dụng EmbeddingModel và VectorStore. Mục tiêu là xây dựng quy trình có thể thực thi, thử lại an toàn và kiểm chứng được khi dữ liệu hết hạn hoặc có yêu cầu xóa.

## 1. Xác định toàn bộ phạm vi dữ liệu cần quản lý

Trước khi đặt thời hạn lưu giữ, cần lập bản đồ dữ liệu từ lúc tiếp nhận đến khi bị xóa. Một tài liệu có thể tạo ra nhiều bản ghi dẫn xuất và mỗi bản ghi có vòng đời riêng.

| Nhóm dữ liệu | Ví dụ | Việc cần quản lý |
|---|---|---|
| Dữ liệu nguồn | PDF, HTML, nội dung trong cơ sở dữ liệu, tệp tải lên | Thời hạn lưu giữ gốc, phiên bản và nơi lưu |
| Nội dung đã xử lý | Văn bản đã chuẩn hóa, chunk, đoạn trích | Xóa mọi chunk thuộc tài liệu và phiên bản tương ứng |
| Vector embedding | Vector sinh từ từng chunk | Xóa vector cùng metadata liên quan |
| Metadata | sourceId, tenantId, thời điểm tạo, phân loại | Xác định phạm vi xóa và hỗ trợ truy vết |
| Chỉ mục và bản sao | VectorStore chính, read replica, chỉ mục phụ | Theo dõi độ trễ đồng bộ và xác nhận xóa |
| Dữ liệu tạm | Cache, kết quả truy xuất, hàng đợi, dead-letter queue | Xóa hoặc làm mất hiệu lực dữ liệu cũ |
| Dữ liệu vận hành | Log, trace, báo cáo lỗi, dữ liệu phân tích | Giới hạn nội dung nhạy cảm và thời hạn riêng |
| Bản sao lưu | Snapshot, backup cơ sở dữ liệu, WAL, bản xuất dữ liệu | Hạn dùng, quyền truy cập và xử lý khi phục hồi |

Embedding là dữ liệu dẫn xuất, nhưng vẫn có thể tiết lộ thông tin về nội dung nguồn hoặc cho phép truy xuất lại đoạn văn bản nếu hệ thống lưu cả nội dung chunk. Do đó, không nên mặc định rằng vector không phải dữ liệu cần bảo vệ.

Phân biệt ba trạng thái quan trọng:

- **Ngừng phục vụ (logical deletion):** dữ liệu bị đánh dấu không còn hợp lệ và không được đưa vào kết quả truy xuất. Bản ghi vật lý có thể vẫn tồn tại trong lúc chờ đồng bộ hoặc xóa.
- **Xóa khỏi hệ thống đang hoạt động (online physical deletion):** dữ liệu đã bị xóa khỏi chỉ mục chính, các bản sao trực tuyến, cache và các kho dẫn xuất thuộc phạm vi.
- **Hết vòng đời bản sao lưu:** các bản backup chứa dữ liệu đã hết hạn lưu giữ hoặc đã được xử lý theo quy trình xóa được phê duyệt. Trạng thái này thường có mốc hoàn tất khác với xóa trực tuyến.

Ba trạng thái trên không đồng nghĩa. Báo cáo xóa cần nêu rõ trạng thái đã đạt được ở từng lớp dữ liệu.

## 2. Xây dựng chính sách lưu giữ có thể thực thi

Một chính sách tốt phải trả lời được bốn câu hỏi: loại dữ liệu nào được giữ, thời hạn là bao lâu, thời hạn bắt đầu từ sự kiện nào và khi hết hạn hệ thống phải làm gì.

Thời hạn không nên được chọn tùy tiện hoặc dùng một con số chung cho mọi dữ liệu. Cần xét mục đích xử lý, cam kết với khách hàng, yêu cầu pháp lý áp dụng, phân loại dữ liệu, nhu cầu vận hành và khả năng khôi phục sau sự cố. Khi có nhiều yêu cầu cùng áp dụng, chính sách phải quy định cách xử lý trường hợp thời hạn khác nhau hoặc có lệnh giữ dữ liệu hợp lệ.

Ví dụ về ma trận chính sách:

| Loại dữ liệu | Sự kiện bắt đầu tính hạn | Khi hết hạn |
|---|---|---|
| Tài liệu nghiệp vụ | Ngày tạo hoặc ngày kết thúc mục đích sử dụng | Xóa nguồn và phát lệnh xóa các dữ liệu dẫn xuất |
| Chunk và embedding | Kế thừa hạn của tài liệu nguồn | Xóa khỏi VectorStore và chỉ mục phụ |
| Cache truy xuất | Thời điểm tạo hoặc thời điểm hết hiệu lực của nguồn | Hết TTL và chủ động vô hiệu hóa khi có lệnh xóa |
| Log kỹ thuật | Thời điểm ghi log | Xóa hoặc ẩn danh theo chính sách log |
| Backup | Thời điểm tạo bản backup | Hết hạn theo lịch backup; xử lý tombstone khi restore nếu cần |

Mỗi chính sách nên có mã phiên bản và tối thiểu các thuộc tính:

- Phạm vi áp dụng: loại dữ liệu, tenant, nguồn hoặc nhóm tài liệu.
- Sự kiện bắt đầu và khoảng thời gian lưu giữ.
- Hành động khi hết hạn: cảnh báo, hạn chế truy cập, xóa hay chuyển sang lưu trữ.
- Ngoại lệ được phê duyệt, thời điểm hết ngoại lệ và người chịu trách nhiệm.
- Phiên bản chính sách, người phê duyệt và ngày hiệu lực.

Nên lưu thời điểm hết hạn cụ thể, chẳng hạn expiresAt, trên bản ghi quản lý tài liệu. Một tiến trình định kỳ có thể tìm các bản ghi đã đến hạn, nhưng quyết định xóa phải dựa trên chính sách đã được xác định và trạng thái ngoại lệ hiện hành. Nếu tài liệu đang thuộc diện giữ lại hợp lệ, tiến trình phải ghi nhận lý do hoãn và kiểm tra lại khi ngoại lệ kết thúc.

## 3. Thiết kế định danh và quan hệ nguồn - chunk - embedding

Muốn xóa chính xác, ứng dụng phải biết một tài liệu đã tạo ra những bản ghi nào. Không nên dựa vào nội dung tìm kiếm gần đúng để suy ra danh sách cần xóa.

Một mô hình lineage (truy vết nguồn gốc) có thể dùng các định danh sau:

| Thuộc tính | Ý nghĩa |
|---|---|
| tenantId | Phạm vi khách hàng hoặc tổ chức sở hữu dữ liệu |
| sourceId | Định danh ổn định của tài liệu nguồn |
| sourceVersion | Phiên bản nội dung đã được lập chỉ mục |
| chunkId | Định danh duy nhất của một chunk |
| indexGeneration | Thế hệ chỉ mục đã nhận dữ liệu |
| createdAt | Thời điểm tạo bản ghi dẫn xuất |
| expiresAt | Thời điểm hết hạn theo chính sách |
| deletionState | Trạng thái xử lý yêu cầu xóa |

Mỗi chunk nên mang đủ metadata để xác định tenant, nguồn, phiên bản và thời hạn. Ví dụ:

~~~java
Map<String, Object> metadata = Map.of(
    "tenantId", tenantId,
    "sourceId", sourceId,
    "sourceVersion", sourceVersion,
    "chunkNumber", chunkNumber,
    "expiresAt", expiresAt.toString()
);

Document chunk = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(chunk));
~~~

Đoạn mã minh họa việc gắn metadata vào Document trước khi ghi vào VectorStore. Tên trường phải thống nhất giữa luồng nạp dữ liệu, truy xuất, xóa và kiểm tra. Với hệ thống đa tenant, tenantId phải được kiểm tra ở tầng ứng dụng và trong bộ lọc truy vấn; không được để một yêu cầu xóa của tenant này tác động đến tenant khác.

Chunk ID nên ổn định trong phạm vi một phiên bản tài liệu. Có thể tạo ID từ sourceId, sourceVersion và số thứ tự chunk, hoặc lưu ánh xạ chunk trong một kho quản lý riêng. Khi tài liệu thay đổi, tạo phiên bản mới để có thể phân biệt dữ liệu cũ và mới. Không tái sử dụng ID theo cách khiến lệnh xóa phiên bản cũ vô tình xóa bản ghi của phiên bản mới.

Một bảng quản lý tài liệu hoặc chunk catalog có thể giữ quan hệ sourceId → sourceVersion → chunkId. Danh sách này giúp xóa theo ID chính xác, kể cả khi metadata filter của một backend bị giới hạn. Metadata trong VectorStore vẫn hữu ích cho truy vấn và thao tác theo nhóm, nhưng không nên là bản ghi duy nhất về lineage nếu yêu cầu xóa cần độ tin cậy cao.

## 4. Tổ chức quy trình xóa theo vòng đời

Quy trình xóa nên có trạng thái rõ ràng và hỗ trợ thực hiện nhiều lần. Một yêu cầu có thể đến từ bộ lập lịch hết hạn, người quản trị, hệ thống nguồn hoặc quy trình xử lý yêu cầu dữ liệu.

~~~mermaid
flowchart TD
    A["Phát hiện hết hạn hoặc nhận yêu cầu xóa"] --> B["Kiểm tra phạm vi, chính sách và ngoại lệ"]
    B --> C["Ghi tombstone và sự kiện xóa"]
    C --> D["Chặn truy xuất dữ liệu đã bị thu hồi"]
    D --> E["Xóa chunk và embedding khỏi VectorStore"]
    E --> F["Xóa cache, chỉ mục phụ và bản sao trực tuyến"]
    F --> G["Kiểm tra kết quả và ghi bằng chứng"]
    G --> H{"Các lớp trực tuyến đã xác nhận?"}
    H -->|Chưa| I["Đưa vào retry hoặc hàng đợi xử lý lỗi"]
    I --> E
    H -->|Rồi| J["Theo dõi thời hạn backup và manifest xóa"]
    J --> K["Đóng yêu cầu theo trạng thái đã đạt được"]
~~~

**Bước 1: xác thực yêu cầu.** Xác định tài liệu, phiên bản, tenant, người yêu cầu và căn cứ chính sách. Kiểm tra lệnh giữ dữ liệu hoặc ngoại lệ đã được phê duyệt. Yêu cầu xóa theo sourceId phải xác định rõ là xóa một phiên bản hay toàn bộ các phiên bản.

**Bước 2: ghi nhận tombstone.** Tombstone là dấu ghi nhận rằng một nguồn hoặc phiên bản đã bị thu hồi. Ghi tombstone trước khi phát lệnh xóa để luồng truy xuất và luồng nạp dữ liệu có thể nhận biết trạng thái này. Tombstone cũng ngăn một tác vụ nạp chậm hoặc một lần đồng bộ lại đưa dữ liệu đã xóa trở lại chỉ mục.

**Bước 3: phát sự kiện xóa bền vững.** Nếu trạng thái yêu cầu nằm trong cơ sở dữ liệu quan hệ còn VectorStore là hệ thống riêng, hai thao tác thường không nằm trong cùng một transaction. Có thể dùng transactional outbox: ghi trạng thái xóa và sự kiện outbox trong cùng transaction của cơ sở dữ liệu, sau đó worker đọc outbox và thực hiện xóa ở VectorStore. Worker đánh dấu sự kiện hoàn tất sau khi nhận được kết quả và cập nhật trạng thái.

**Bước 4: xóa dữ liệu dẫn xuất.** Xóa theo danh sách chunkId đã lưu hoặc theo bộ lọc metadata có phạm vi đầy đủ. Xóa cache theo sourceId và sourceVersion, vô hiệu hóa kết quả truy xuất đã lưu và gửi yêu cầu đến các chỉ mục phụ hoặc bản sao.

**Bước 5: xác minh và xử lý lỗi.** Kiểm tra lại từng lớp dữ liệu. Nếu một backend tạm thời không sẵn sàng, giữ yêu cầu ở trạng thái chờ, thử lại theo backoff và giới hạn số lần thử trong một khoảng thời gian. Khi vượt ngưỡng, chuyển sự kiện vào dead-letter queue để điều tra; không đánh dấu yêu cầu hoàn tất chỉ vì worker đã gửi lệnh xóa.

Các thao tác xóa phải idempotent: chạy lại cùng một yêu cầu không làm hỏng trạng thái và không xóa nhầm phiên bản mới. Có thể dùng deletionRequestId làm khóa chống xử lý trùng và lưu kết quả cho từng đích xóa.

## 5. Thực hiện xóa bằng Spring AI VectorStore

Spring AI cung cấp abstraction VectorStore để ứng dụng thêm tài liệu, tìm kiếm tương đồng và xóa dữ liệu. Tùy backend, có thể xóa bằng danh sách ID hoặc bằng biểu thức lọc metadata.

### Xóa theo danh sách ID

Khi ứng dụng đã lưu danh sách chunk ID của một phiên bản, xóa theo ID giúp giới hạn phạm vi rõ ràng:

~~~java
List<String> chunkIds = chunkCatalog.findChunkIds(sourceId, sourceVersion);

if (!chunkIds.isEmpty()) {
    vectorStore.delete(chunkIds);
}
~~~

Trong ví dụ, chunkCatalog là thành phần quản lý quan hệ giữa tài liệu nguồn và chunk. Danh sách ID cần được phân trang hoặc chia thành lô phù hợp nếu tài liệu có số chunk lớn. Cần xử lý giới hạn kích thước request của backend và ghi nhận kết quả của từng lô để có thể thử lại phần thất bại.

### Xóa theo metadata filter

Nếu backend hỗ trợ xóa theo filter, có thể nhắm đến tất cả chunk thuộc một nguồn và phiên bản:

~~~java
Filter.Expression filter = new FilterExpressionBuilder()
    .eq("tenantId", tenantId)
    .and()
    .eq("sourceId", sourceId)
    .and()
    .eq("sourceVersion", sourceVersion)
    .build();

vectorStore.delete(filter);
~~~

Biểu thức trên minh họa cách xây dựng điều kiện xóa bằng FilterExpressionBuilder. Cần kiểm tra backend VectorStore đang dùng hỗ trợ các toán tử, kiểu dữ liệu và thao tác delete theo filter đến mức nào. Khả năng lọc metadata khi similarity search không tự động chứng minh rằng backend hỗ trợ cùng biểu thức cho thao tác xóa.

Không nên chỉ lọc theo sourceId nếu một tài liệu có nhiều phiên bản và ứng dụng cần giữ phiên bản mới. Cũng không nên bỏ tenantId trong thao tác đa tenant. Trước khi chạy xóa hàng loạt, hãy xác minh bộ lọc bằng một truy vấn đọc có giới hạn và kiểm tra số bản ghi dự kiến bị ảnh hưởng.

### Kết hợp VectorStore với bộ điều phối xóa

VectorStore không quản lý toàn bộ vòng đời của nguồn dữ liệu, backup, cache và replica. Ứng dụng nên có một thành phần điều phối chịu trách nhiệm phối hợp các hệ thống:

~~~java
public void deleteSourceVersion(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String deletionRequestId) {

    deletionLedger.markRequested(
        deletionRequestId, tenantId, sourceId, sourceVersion);

    List<String> chunkIds =
        chunkCatalog.findChunkIds(tenantId, sourceId, sourceVersion);

    if (!chunkIds.isEmpty()) {
        vectorStore.delete(chunkIds);
    }

    cache.evictSourceVersion(tenantId, sourceId, sourceVersion);
    deletionLedger.markOnlineTargetsProcessed(deletionRequestId);
}
~~~

Đây là ví dụ kiến trúc với các thành phần ứng dụng giả định như deletionLedger, chunkCatalog và cache. Trong hệ thống thực tế, không nên coi lời gọi tuần tự trên là một transaction phân tán. Hãy lưu trạng thái từng đích, phát tác vụ qua outbox hoặc workflow bền vững, và chỉ chuyển sang trạng thái hoàn tất trực tuyến sau khi đã nhận được xác nhận cần thiết. Nếu worker dừng giữa chừng, lần chạy tiếp theo phải tiếp tục từ các đích chưa hoàn tất.

## 6. Xử lý replica và chỉ mục được dựng lại

Một số hệ quản trị vector hoặc kiến trúc triển khai có bản sao đọc, node phân tán hoặc cơ chế đồng bộ bất đồng bộ. Sau khi xóa ở node ghi, một replica có thể vẫn trả về dữ liệu trong một khoảng thời gian do độ trễ đồng bộ.

Ứng dụng cần xác định:

- Backend bảo đảm lệnh xóa được truyền đến replica theo cơ chế nào.
- Có thể quan sát trạng thái đồng bộ hoặc độ trễ replica bằng metric nào.
- Truy vấn đọc có thể đi đến replica chưa đồng bộ hay không.
- Mốc nào được xem là xác nhận xóa trên toàn bộ lớp trực tuyến.

Trong thời gian chờ đồng bộ, tombstone ở tầng ứng dụng nên được dùng để chặn kết quả của nguồn đã thu hồi. Cơ chế này là lớp bảo vệ bổ sung; nó không thay thế việc xóa dữ liệu vật lý khỏi replica.

Chỉ mục có thể được dựng lại từ kho nguồn hoặc từ snapshot. Vì vậy, tiến trình reindex phải kiểm tra trạng thái tombstone và chính sách lưu giữ trước khi nạp từng tài liệu. Nếu chỉ mục mới được dựng từ một bản xuất cũ, các tài liệu đã xóa có thể xuất hiện trở lại. Nên duy trì danh sách xóa hoặc nhật ký sự kiện đủ bền vững để áp dụng lại sau khi dựng chỉ mục.

Khi chuyển đổi indexGeneration, cần theo dõi những thế hệ nào đang hoạt động, thế hệ nào còn được phục vụ và thế hệ nào đã bị loại bỏ. Một nguồn chỉ được coi là đã xóa khỏi hệ thống trực tuyến khi không còn xuất hiện trong bất kỳ thế hệ chỉ mục nào có thể nhận truy vấn.

## 7. Thiết kế thời hạn cho backup và quy trình restore

Backup thường được tạo theo lịch và có thể chứa dữ liệu đã bị xóa khỏi chỉ mục trực tuyến. Vì vậy, chính sách backup cần có thời hạn riêng, kiểm soát quyền truy cập và quy trình xử lý khi phục hồi.

Một số nguyên tắc cần áp dụng:

1. Quy định thời hạn tồn tại cho từng loại backup, snapshot và bản xuất dữ liệu. Lịch tạo backup và thời hạn giữ backup phải được thiết kế cùng nhau để xác định thời điểm bản sao cuối cùng hết hạn.
2. Hạn chế quyền đọc, tải xuống và sao chép backup. Backup cần được mã hóa khi lưu trữ và khi truyền, đồng thời khóa mã hóa phải được quản lý theo chính sách riêng.
3. Ghi nhận backup nào có thể chứa dữ liệu của một nguồn hoặc tenant. Không ghi nội dung nhạy cảm vào manifest hoặc log chỉ để phục vụ việc truy vết.
4. Khi backup hết hạn, xóa hoặc hủy bản sao theo khả năng của hệ thống lưu trữ và ghi lại kết quả thực hiện.
5. Khi restore một backup cũ, áp dụng lại tombstone hoặc deletion manifest trước khi mở dịch vụ cho truy vấn. Nếu không, dữ liệu đã bị xóa sau thời điểm backup được tạo có thể quay lại hệ thống.

Deletion manifest là danh sách có kiểm soát các nguồn hoặc phiên bản đã bị thu hồi sau thời điểm tạo backup. Quy trình restore có thể nạp bản backup vào môi trường cô lập, áp dụng manifest, xác minh các mục đã xóa rồi mới cho phép lưu lượng truy cập. Cần bảo vệ manifest khỏi sửa đổi trái phép và giữ nó đủ lâu để bao phủ vòng đời của các backup có thể phục hồi.

Trong một số kiến trúc, mã hóa bằng khóa riêng cho từng tenant hoặc từng nhóm dữ liệu có thể hỗ trợ crypto-erasure (xóa bằng cách hủy khóa). Cách này chỉ có ý nghĩa khi mọi bản sao dữ liệu đều được mã hóa bằng khóa tương ứng, khóa không còn bản sao có thể khôi phục và hệ thống không giữ bản rõ ở nơi khác. Hủy khóa không tự động xóa dữ liệu bản rõ trong cache, log, export hoặc bản backup được mã hóa bằng khóa chung. Vì vậy, cần đánh giá mô hình khóa và các bản sao thực tế trước khi coi đây là bằng chứng xóa.

## 8. Xác minh và lưu bằng chứng xóa

Một yêu cầu xóa cần có trạng thái theo từng đích, thay vì chỉ một cờ deleted chung. Ví dụ:

| Trạng thái | Ý nghĩa |
|---|---|
| REQUESTED | Đã tiếp nhận và xác thực yêu cầu |
| TOMBSTONED | Đã ghi nhận việc thu hồi và chặn luồng nạp/truy xuất |
| VECTOR_STORE_DELETED | Đã xác nhận xóa khỏi VectorStore chính |
| REPLICAS_CONFIRMED | Các replica trực tuyến thuộc phạm vi đã đồng bộ |
| CACHE_PURGED | Cache và kết quả truy xuất liên quan đã bị vô hiệu hóa |
| BACKUP_EXPIRY_SCHEDULED | Đã xác định các backup liên quan và lịch hết hạn hoặc xử lý |
| VERIFIED | Các kiểm tra bắt buộc đã đạt theo phạm vi chính sách |
| FAILED / NEEDS_REVIEW | Có đích xóa lỗi hoặc cần người vận hành xử lý |

Trạng thái BACKUP_EXPIRY_SCHEDULED chỉ cho biết đã có lịch xử lý backup; nó không có nghĩa mọi bản backup đã bị xóa ngay. Báo cáo cho người yêu cầu phải diễn đạt chính xác phạm vi và thời điểm hoàn tất của từng lớp.

Nên lưu bằng chứng tối thiểu gồm deletionRequestId, tenantId, sourceId, sourceVersion, mã chính sách, thời điểm tiếp nhận, thời điểm thực thi, đích xử lý, số lượng bản ghi dự kiến và thực tế, kết quả xác minh, số lần thử và mã lỗi. Giới hạn quyền truy cập vào ledger kiểm toán và tránh lưu nội dung tài liệu, chunk hoặc embedding trong log.

Kiểm tra sau xóa nên gồm nhiều cách:

- Tra cứu chính xác các chunkId đã biết trong VectorStore hoặc kho dữ liệu tương ứng.
- Truy vấn theo tenantId, sourceId và sourceVersion để tìm bản ghi còn sót.
- Kiểm tra cache và chỉ mục phụ theo cùng định danh.
- Kiểm tra trạng thái đồng bộ của replica.
- Chạy truy vấn similarity với bộ dữ liệu kiểm thử đã biết để phát hiện đường truy xuất còn trả về nội dung cũ.
- Kiểm tra luồng nạp lại và luồng reindex không tái tạo dữ liệu đã bị tombstone.

Một truy vấn similarity không trả về đoạn văn bản mong đợi chưa đủ để chứng minh đã xóa, vì kết quả còn phụ thuộc ngưỡng tương đồng, topK và các bộ lọc. Bằng chứng mạnh hơn là kiểm tra theo ID, filter chính xác và trạng thái của từng đích lưu trữ.

## 9. Các tình huống lỗi cần kiểm thử

Quy trình chỉ đáng tin cậy khi xử lý được các tình huống xảy ra giữa chừng:

- Worker xóa đã ghi tombstone nhưng dừng trước khi gọi VectorStore.
- VectorStore xóa thành công một số lô nhưng một lô khác thất bại.
- Replica vẫn trả về dữ liệu trong thời gian đồng bộ.
- Cache được làm mới từ một nguồn dữ liệu cũ sau khi đã xóa.
- Tác vụ ingest bắt đầu trước yêu cầu xóa nhưng hoàn thành sau yêu cầu xóa.
- Reindex sử dụng snapshot cũ và đưa dữ liệu đã thu hồi trở lại.
- Backup được restore sau khi một yêu cầu xóa đã hoàn tất trực tuyến.
- Yêu cầu xóa bị gửi lặp hoặc hai worker xử lý đồng thời.
- Một bộ lọc thiếu tenantId hoặc sourceVersion và có nguy cơ xóa vượt phạm vi.

Đặc biệt, cần kiểm thử cuộc đua giữa ingest và delete. Worker ingest phải kiểm tra trạng thái tombstone ngay trước khi ghi vào chỉ mục, hoặc dùng phiên bản và cơ chế kiểm soát thứ tự để bảo đảm dữ liệu đã thu hồi không thể được ghi lại. Nếu lệnh xóa đến trước nhưng một tác vụ ingest cũ ghi sau, hệ thống phải phát hiện và xóa phần dữ liệu vừa xuất hiện.

## 10. Checklist triển khai

- [ ] Đã lập danh sách nguồn dữ liệu, chunk, embedding, metadata, cache, replica, log và backup.
- [ ] Mỗi loại dữ liệu có chính sách lưu giữ, sự kiện bắt đầu tính hạn và hành động khi hết hạn.
- [ ] Mỗi chunk có định danh và metadata đủ để truy về tenant, nguồn và phiên bản.
- [ ] Có tombstone hoặc cơ chế tương đương để chặn truy xuất và ngăn ingest/reindex tái tạo dữ liệu đã xóa.
- [ ] Yêu cầu xóa được ghi bền vững và hỗ trợ retry idempotent.
- [ ] Đã kiểm tra khả năng delete theo ID và filter của backend VectorStore thực tế.
- [ ] Có trạng thái xác nhận riêng cho VectorStore, replica, cache, chỉ mục phụ và backup.
- [ ] Quy trình restore áp dụng deletion manifest trước khi mở dịch vụ.
- [ ] Có kiểm tra sau xóa và bằng chứng kiểm toán mà không lưu lại nội dung nhạy cảm.
- [ ] Đã kiểm thử lỗi từng phần, đồng bộ trễ, ingest đồng thời và phục hồi từ backup cũ.

Thiết kế thời hạn lưu giữ và xóa dữ liệu là một phần của kiến trúc dữ liệu trong ứng dụng tìm kiếm ngữ nghĩa. Khi định danh nguồn gốc, chính sách, tombstone, quy trình xóa và bằng chứng được thiết kế cùng nhau, nhóm phát triển có thể quản lý vòng đời của embedding và dữ liệu dẫn xuất một cách nhất quán, kể cả khi hệ thống có nhiều chỉ mục, bản sao và bản sao lưu.
