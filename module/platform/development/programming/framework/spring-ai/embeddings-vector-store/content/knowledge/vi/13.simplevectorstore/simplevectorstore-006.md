# Giới hạn về độ bền dữ liệu, tài nguyên và khả năng dùng trong vận hành thực tế

SimpleVectorStore là một vector store đơn giản của Spring AI, hữu ích khi học cách tạo embedding, thử nghiệm tìm kiếm tương đồng và xây dựng prototype với một tập dữ liệu nhỏ. Cách sử dụng trực tiếp giúp người học tập trung vào Document, EmbeddingModel và VectorStore mà chưa phải triển khai một hệ quản trị vector riêng.

Tuy nhiên, một kho vector chạy trong bộ nhớ của tiến trình ứng dụng có những giới hạn rõ ràng về vòng đời dữ liệu, dung lượng RAM, thời gian nạp và tìm kiếm, khả năng chia sẻ giữa nhiều instance và quy trình khôi phục sau sự cố. Một số phiên bản SimpleVectorStore hỗ trợ lưu và nạp dữ liệu qua file JSON, nhưng thao tác này vẫn mang tính snapshot của kho trong bộ nhớ; nó không tự biến SimpleVectorStore thành một cơ sở dữ liệu có transaction, replication, chỉ mục phân tán hoặc cơ chế backup vận hành đầy đủ.

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, cần hiểu những giới hạn đó để chọn SimpleVectorStore đúng phạm vi: học tập, kiểm thử và thử nghiệm nhỏ; đồng thời biết khi nào nên chuyển sang backend bền vững như PostgreSQL với PGvector hoặc một vector database phù hợp với tải thực tế.

## 1. SimpleVectorStore hoạt động như thế nào?

SimpleVectorStore triển khai abstraction VectorStore của Spring AI. Ứng dụng đưa Document vào kho; nội dung của Document được chuyển thành embedding thông qua EmbeddingModel đã cấu hình; kho giữ vector cùng nội dung và metadata để tìm kiếm tương đồng.

Luồng cơ bản:

1. Tạo EmbeddingModel cho nhà cung cấp hoặc mô hình đang dùng.
2. Tạo SimpleVectorStore với EmbeddingModel đó.
3. Chuẩn bị Document gồm nội dung và metadata.
4. Gọi add để tạo embedding và đưa tài liệu vào kho.
5. Gọi similaritySearch để tìm các tài liệu gần với câu hỏi.
6. Đọc nội dung và metadata của các kết quả được trả về.

Ví dụ khởi tạo và sử dụng:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.SearchRequest;

SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

Document document = new Document(
    "Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày.",
    Map.of(
        "source", "refund-policy",
        "language", "vi"
    )
);

vectorStore.add(List.of(document));

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Tôi có thể lấy lại tiền trong bao lâu?")
        .topK(5)
        .build()
);
~~~

Đoạn mã minh họa API của các phiên bản Spring AI hiện đại; kiểm tra import và chữ ký phương thức theo phiên bản BOM của dự án. SimpleVectorStore phù hợp để thử luồng tìm kiếm, nhưng việc chạy được ví dụ không chứng minh kho đáp ứng yêu cầu về độ bền dữ liệu hoặc tải production.

## 2. Vòng đời dữ liệu gắn với vòng đời tiến trình

Vì SimpleVectorStore lưu dữ liệu trong bộ nhớ của ứng dụng, dữ liệu chỉ tồn tại trong phạm vi vòng đời của đối tượng và tiến trình đang chạy. Khi ứng dụng khởi động lại, container bị thay thế hoặc máy chủ gặp sự cố, dữ liệu trong RAM sẽ mất nếu ứng dụng không có cơ chế nạp lại từ nguồn lưu trữ bên ngoài.

Các tình huống thường gặp:

- Khởi động ứng dụng lần đầu: kho bắt đầu rỗng cho tới khi ingest tài liệu.
- Restart tiến trình: dữ liệu trong RAM được tạo lại; nếu không nạp snapshot hoặc ingest lại, kho rỗng.
- Scale out thành nhiều instance: mỗi instance có vùng nhớ riêng và có thể giữ một tập vector khác nhau.
- Redeploy container: filesystem tạm thời và RAM có thể bị thay thế tùy nền tảng triển khai.
- Crash trước khi lưu snapshot: các thay đổi kể từ lần snapshot gần nhất có thể mất.

Điều này khác với một database có lưu trữ bền vững. Database quản lý dữ liệu trên storage và có cơ chế phục hồi theo thiết kế của hệ thống. SimpleVectorStore không tự cung cấp các bảo đảm đó chỉ bằng cách triển khai interface VectorStore.

## 3. Lưu và nạp file là snapshot, không phải cơ chế database

Một số phiên bản SimpleVectorStore cung cấp thao tác lưu trạng thái ra file JSON và nạp lại trạng thái đó khi khởi động. Cách làm này hữu ích cho demo, dữ liệu mẫu hoặc môi trường phát triển cần giữ lại tập vector nhỏ giữa các lần chạy.

Ví dụ theo API save/load dạng File được cung cấp ở một số phiên bản:

~~~java
import java.io.File;

SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

vectorStore.add(documents);
vectorStore.save(new File("data/simple-vector-store.json"));
~~~

Ở lần khởi động sau, ứng dụng tạo kho và nạp snapshot:

~~~java
SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

vectorStore.load(new File("data/simple-vector-store.json"));
~~~

Tên và chữ ký API lưu/nạp có thể thay đổi theo phiên bản Spring AI. Hãy đối chiếu Javadoc hoặc tài liệu của đúng phiên bản đang dùng. Đường dẫn file trong ví dụ là đường dẫn tương đối cho môi trường minh họa; production cần cấu hình nơi lưu trữ rõ ràng.

Snapshot file có các giới hạn cần tính đến:

- **Không tự lưu liên tục:** nếu chỉ gọi save theo lịch hoặc tại một thời điểm cụ thể, thay đổi sau snapshot có thể mất khi tiến trình dừng đột ngột.
- **Không có transaction cho toàn pipeline:** việc tạo embedding, cập nhật file và cập nhật trạng thái ingest có thể không nằm trong cùng một transaction.
- **Không tự đồng bộ nhiều instance:** hai instance có thể ghi hai file snapshot riêng hoặc ghi đè dữ liệu của nhau nếu cùng dùng một đường dẫn mà không có cơ chế điều phối.
- **Phụ thuộc filesystem:** file trong container có thể mất khi container bị thay thế nếu không dùng volume bền vững.
- **Cần quản lý backup và phục hồi:** ứng dụng phải biết snapshot nào hợp lệ, cách kiểm tra file hỏng và cách khôi phục bản gần nhất.
- **Có chi phí serialize và deserialize:** file lớn làm tăng thời gian lưu, nạp và sử dụng dung lượng đĩa.

Không xem việc có file JSON là tương đương với backup database hoặc bảo đảm durability. Snapshot là một bản chụp trạng thái tại một thời điểm; nó cần quy trình vận hành riêng nếu được dùng để giữ dữ liệu.

## 4. Rủi ro khi nhiều instance cùng sử dụng SimpleVectorStore

Giả sử ứng dụng chạy ba replica sau một đợt scale out. Mỗi replica khởi tạo SimpleVectorStore riêng:

~~~text
Replica A                 Replica B                 Replica C
SimpleVectorStore         SimpleVectorStore         SimpleVectorStore
RAM riêng                 RAM riêng                 RAM riêng
Vector set A              Vector set B              Vector set C
~~~

Một request ingest đi vào replica A có thể chỉ cập nhật kho của A. Request tìm kiếm tiếp theo đi vào replica B có thể không thấy tài liệu mới. Nếu mỗi replica nạp snapshot tại thời điểm khởi động, các bản sao còn có thể lệch nhau theo thời gian.

Một file snapshot dùng chung không tự giải quyết vấn đề đồng bộ. Nếu nhiều instance cùng đọc/ghi file, ứng dụng cần xử lý khóa, xung đột, cập nhật đồng thời, tính toàn vẹn và thời điểm công bố snapshot. Nếu không có cơ chế điều phối rõ ràng, có thể xảy ra ghi đè hoặc một instance nạp trạng thái cũ.

Với hệ thống cần nhiều replica, dữ liệu vector nên nằm trong backend dùng chung có cơ chế truy cập đồng thời và lưu trữ bền vững. Mỗi instance ứng dụng khi đó gửi thao tác tới cùng kho dữ liệu, thay vì giữ một bản sao RAM độc lập.

## 5. Bộ nhớ tăng theo số vector và số chiều

Mỗi vector chiếm bộ nhớ theo số chiều. Nếu dùng phép ước lượng đơn giản với mỗi thành phần là số thực 32-bit, phần dữ liệu vector thô có kích thước gần:

\[
M_{\text{vectors}} \approx N \times D \times 4\ \text{bytes}
\]

Trong đó:

- \(N\) là số vector được lưu.
- \(D\) là số chiều của mỗi vector.
- 4 bytes là kích thước giả định của một giá trị float 32-bit.

Ví dụ với embedding 1.536 chiều:

| Số vector | Dung lượng vector thô ước tính |
|---:|---:|
| 10.000 | Khoảng 58,6 MiB |
| 100.000 | Khoảng 585,9 MiB |
| 1.000.000 | Khoảng 5,72 GiB |

Đây chỉ là phần vector thô theo giả định float32, không phải dự báo heap thực tế của JVM. Dung lượng thực tế còn bao gồm nội dung văn bản, metadata, map, object, cấu trúc collection, chuỗi, chi phí quản lý bộ nhớ và bản sao tạm trong quá trình xử lý. Cách biểu diễn nội bộ của từng phiên bản cũng có thể khác nhau.

Ví dụ, nếu mỗi chunk còn lưu vài kilobyte nội dung và metadata, phần văn bản có thể chiếm dung lượng đáng kể bên cạnh vector. Khi số lượng chunk tăng, GC phải xử lý nhiều object hơn; thời gian khởi động, snapshot và tìm kiếm cũng có thể tăng.

Vì vậy, không nên xác định giới hạn số vector chỉ dựa trên phép nhân số chiều với 4 bytes. Hãy đo heap trên dữ liệu đại diện, cộng dự phòng cho tải đỉnh, batch ingest và hoạt động của các thành phần khác trong ứng dụng.

## 6. Chi phí tìm kiếm tăng theo quy mô dữ liệu

SimpleVectorStore được thiết kế để đơn giản hóa việc lưu và tìm vector trong bộ nhớ. Không nên mặc định nó có cùng khả năng mở rộng hoặc cơ chế chỉ mục ANN như một vector database chuyên dụng.

Với cách tìm kiếm phải so sánh truy vấn với nhiều vector đã lưu, lượng công việc có thể tăng theo cả số vector và số chiều. Có thể hình dung độ phức tạp ở mức khái quát:

\[
T_{\text{search}} = O(N \times D)
\]

Đây là mô hình ước lượng cho phép so sánh tuyến tính trên tập vector, không phải cam kết về chi tiết implementation của mọi phiên bản. Thời gian thực tế còn phụ thuộc phép đo, chuẩn hóa vector, phần cứng, số luồng, số kết quả cần lấy và cách backend triển khai.

Khi N tăng, mỗi truy vấn có thể cần nhiều phép tính hơn. Nếu nhiều người dùng truy vấn đồng thời, tổng CPU và độ trễ có thể tăng nhanh. Việc giữ toàn bộ vector và nội dung trong RAM cũng làm giới hạn quy mô bởi bộ nhớ của từng tiến trình.

Các cách giảm tải ở mức ứng dụng như giới hạn kích thước corpus, lọc dữ liệu trước khi tìm kiếm, cache truy vấn phổ biến hoặc chia nhỏ tập dữ liệu có thể hữu ích trong thử nghiệm. Tuy nhiên, chúng không biến SimpleVectorStore thành một hệ thống có chỉ mục phân tán, replication hay khả năng scale ngang.

## 7. Chi phí ingest và tạo embedding

SimpleVectorStore không loại bỏ chi phí tạo embedding. Khi thêm Document, ứng dụng vẫn cần chuyển nội dung qua EmbeddingModel. Nếu model chạy qua API, mỗi lần ingest hoặc tạo lại vector có thể phát sinh:

- Chi phí theo token hoặc request của nhà cung cấp.
- Độ trễ mạng và giới hạn tốc độ.
- Retry khi provider lỗi hoặc quá tải.
- Tài nguyên CPU/RAM nếu dùng mô hình cục bộ.
- Thời gian lưu vector và metadata trong bộ nhớ.

Nếu ứng dụng khởi động lại rồi ingest lại toàn bộ tài liệu, chi phí embedding có thể phát sinh lặp lại. Có thể giảm việc tạo lại embedding bằng cách lưu trạng thái nguồn, content hash và phiên bản pipeline ở một nơi bền vững, sau đó chỉ xử lý các tài liệu thay đổi. Tuy nhiên, trạng thái ingest phải nhất quán với dữ liệu thực sự đang có trong vector store.

Nếu dùng snapshot để nạp lại vector đã tạo, cần bảo đảm snapshot tương thích với embedding model và cấu hình đã dùng. Khi đổi model hoặc số chiều, không thể giả định vector cũ và vector mới thuộc cùng một không gian biểu diễn.

## 8. Giới hạn về cập nhật, xóa và nhất quán dữ liệu

Một kho trong bộ nhớ có thể hỗ trợ các thao tác add, delete và similarity search, nhưng ứng dụng vẫn phải quản lý vòng đời dữ liệu:

- Khi tài liệu nguồn thay đổi, xác định các chunk cần tạo lại.
- Khi tài liệu bị xóa, xóa tất cả chunk tương ứng.
- Khi chia chunk thay đổi, dọn các chunk cũ không còn tồn tại.
- Khi ingest thất bại một phần, ghi nhận chunk nào đã thành công và chunk nào cần retry.
- Khi lưu snapshot, xác định snapshot phản ánh trạng thái trước hay sau batch cập nhật.
- Khi chạy nhiều instance, ngăn các bản sao dữ liệu lệch nhau.

Không nên dựa vào thao tác add để suy ra hành vi upsert hoặc cập nhật ID trùng trên mọi phiên bản và backend. Hãy kiểm tra hành vi của implementation đang dùng. Với dữ liệu cần đồng bộ chính xác, cần một nguồn dữ liệu chuẩn và quy trình cập nhật có thể phát hiện, thử lại và đối chiếu.

SimpleVectorStore không thay thế một hệ thống quản lý dữ liệu nguồn. Tài liệu gốc, phiên bản, content hash và trạng thái ingest nên được quản lý rõ ràng để có thể tái tạo kho vector khi cần.

## 9. Giới hạn vận hành và khả năng quan sát

Khi chạy trong production, một vector store cần được vận hành như một thành phần dữ liệu quan trọng. Ngoài độ trễ tìm kiếm, nhóm vận hành thường cần:

- Backup và kiểm tra khả năng restore.
- Giám sát dung lượng RAM, heap, GC và thời gian khởi động.
- Theo dõi số lượng vector, số chunk, tốc độ ingest và tỷ lệ lỗi.
- Kiểm soát cập nhật đồng thời và tính nhất quán giữa replica.
- Kiểm soát truy cập, cách ly tenant và lưu giữ dữ liệu.
- Theo dõi thời gian snapshot, kích thước file và trạng thái nạp lại.
- Có kế hoạch phục hồi khi file snapshot bị thiếu, hỏng hoặc không tương thích.

SimpleVectorStore không tự cung cấp đầy đủ những khả năng vận hành này. Ứng dụng có thể tự bổ sung một số cơ chế, nhưng khi phải tự xây dựng locking, replication, backup, restore, phân vùng và chỉ mục, lợi ích đơn giản ban đầu có thể không còn phù hợp với yêu cầu production.

## 10. Khi nào SimpleVectorStore phù hợp?

SimpleVectorStore phù hợp trong những tình huống có phạm vi nhỏ và vòng đời dữ liệu đơn giản:

- **Học tập:** hiểu cách Document được embedding và tìm kiếm.
- **Demo:** trình bày luồng tìm kiếm ngữ nghĩa với một tập tài liệu mẫu.
- **Unit test hoặc integration test:** kiểm tra logic xử lý ở phạm vi dữ liệu nhỏ, có thể tái tạo.
- **Prototype:** xác nhận trải nghiệm truy vấn trước khi lựa chọn backend vận hành.
- **Thử nghiệm cục bộ:** phát triển tính năng mà chưa cần dựng database vector riêng.
- **Tập dữ liệu tạm thời:** dữ liệu có thể tái tạo từ nguồn chuẩn và không yêu cầu durability cao.

Nó có thể được dùng trong một ứng dụng chạy đơn instance, corpus nhỏ, tải thấp và dữ liệu có thể nạp lại. Nếu cần giữ dữ liệu qua restart, phải bổ sung cơ chế snapshot và kiểm tra khả năng phục hồi; việc đó vẫn không tự giải quyết các giới hạn còn lại.

## 11. Khi nào nên chuyển sang vector store bền vững?

Hãy đánh giá backend khác khi xuất hiện một hoặc nhiều yêu cầu:

- Dữ liệu phải tồn tại qua restart và sự cố máy chủ với mục tiêu RPO/RTO xác định.
- Nhiều instance cần đọc và ghi cùng một tập vector.
- Số vector hoặc số chiều làm RAM của tiến trình tăng quá mức.
- Độ trễ tìm kiếm không đáp ứng khi corpus hoặc concurrency tăng.
- Cần chỉ mục ANN, filter metadata hiệu quả hoặc tìm kiếm lai.
- Cần transaction, backup, restore, replication, monitoring và quản trị dữ liệu.
- Cần phân tách tenant hoặc kiểm soát quyền ở tầng lưu trữ.
- Cần cập nhật và xóa dữ liệu có kiểm soát, có thể kiểm toán.

Ví dụ lựa chọn:

| Nhu cầu | Hướng đánh giá |
|---|---|
| Ứng dụng đã dùng PostgreSQL, cần lưu vector bền vững | PGvector |
| Cần dịch vụ vector chuyên dụng và khả năng mở rộng độc lập | Vector database phù hợp với hạ tầng |
| Cần thử logic embedding trong bộ test nhỏ | SimpleVectorStore |
| Cần demo cục bộ với dữ liệu tái tạo được | SimpleVectorStore, có thể dùng snapshot |

Không có một backend tốt nhất cho mọi hệ thống. Cần chọn theo quy mô corpus, tải truy vấn, filter, yêu cầu durability, kỹ năng vận hành và tổng chi phí.

## 12. Chuyển từ SimpleVectorStore sang PGvector

Khi prototype phát triển thành ứng dụng dùng chung, có thể giữ abstraction VectorStore trong service và thay implementation bằng PGvectorStore. Cách này giảm sự phụ thuộc của logic nghiệp vụ vào chi tiết của kho, nhưng không có nghĩa dữ liệu trong SimpleVectorStore tự động được chuyển sang database.

Một quy trình chuyển đổi có kiểm soát:

1. Xác định nguồn tài liệu chuẩn và phiên bản hiện tại của từng nguồn.
2. Xuất hoặc đọc lại nội dung cùng metadata từ SimpleVectorStore nếu phiên bản và API đang dùng cho phép; nếu không, ingest lại từ nguồn chuẩn.
3. Kiểm tra embedding model, số chiều và cấu hình similarity.
4. Chuẩn bị PostgreSQL, extension PGvector, schema và quyền truy cập.
5. Nạp lại Document vào PGvectorStore để tạo vector theo cấu hình đích.
6. Đối chiếu số nguồn, số chunk, metadata và lỗi ingest.
7. Chạy tập truy vấn đánh giá để so sánh kết quả, recall, precision và độ trễ.
8. Chuyển traffic sang backend mới sau khi xác minh.
9. Giữ phương án rollback cho tới khi hệ thống vận hành ổn định.

Nếu đổi embedding model trong lúc di chuyển, cần tạo lại embedding cho toàn bộ dữ liệu cần tìm kiếm bằng model mới. Không sao chép vector cũ vào schema mới rồi giả định chúng tương thích. Nếu chỉ đổi vector store nhưng giữ cùng model và nội dung, vẫn cần xác minh cách metric, filter và ranking của hai backend tạo ra kết quả tương đương.

## 13. Ví dụ cấu hình theo môi trường

Có thể dùng profile Spring để chọn implementation khác nhau giữa môi trường phát triển và môi trường dùng chung. Ví dụ khái quát:

~~~java
@Configuration
public class VectorStoreConfiguration {

    @Bean
    @Profile("local")
    VectorStore localVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }

    // Bean PGvectorStore được cấu hình riêng cho profile triển khai phù hợp.
}
~~~

Đây là ví dụ về cách tách cấu hình theo profile; phần khởi tạo PGvectorStore phụ thuộc dependency và thuộc tính của phiên bản Spring AI trong dự án. Bảo đảm chỉ có một bean VectorStore phù hợp được chọn cho mỗi môi trường, hoặc định danh rõ bean nếu ứng dụng chủ động dùng nhiều kho.

Không nên để profile local vô tình được kích hoạt ở production. Hãy kiểm tra profile đang chạy, log loại VectorStore được khởi tạo và cấu hình kết nối trước khi nhận traffic.

## 14. Bộ kiểm tra trước khi chọn SimpleVectorStore

Trước khi quyết định dùng SimpleVectorStore, trả lời các câu hỏi:

1. Dữ liệu có thể tái tạo hoàn toàn từ nguồn chuẩn không?
2. Mất dữ liệu trong RAM khi restart có chấp nhận được không?
3. Nếu dùng snapshot, ai lưu file, backup, kiểm tra và restore?
4. Snapshot có nằm trên storage bền vững hay filesystem tạm của container?
5. Ứng dụng có chạy nhiều replica không?
6. Số vector, số chiều và nội dung chunk cần bao nhiêu RAM khi tải đỉnh?
7. Thời gian nạp snapshot và thời gian tìm kiếm có đáp ứng yêu cầu không?
8. Tải truy vấn đồng thời có được đo trên phần cứng gần production không?
9. Có cần metadata filter, ANN index, hybrid search hoặc phân quyền ở tầng kho không?
10. Có yêu cầu audit, backup, restore, replication hoặc SLA không?

Nếu các câu hỏi về durability, nhiều instance, dung lượng và SLA đều có yêu cầu chặt, hãy đánh giá vector store bền vững trước khi triển khai. Đừng chờ tới khi tiến trình hết RAM hoặc dữ liệu bị mất mới bắt đầu thiết kế lại.

## 15. Quy trình đánh giá giới hạn trong thực tế

Một thử nghiệm nhỏ có thể giúp xác định thời điểm SimpleVectorStore không còn phù hợp:

~~~mermaid
flowchart TD
    A["Xác định corpus và embedding model"] --> B["Tạo tập dữ liệu đại diện"]
    B --> C["Đo RAM theo số vector và nội dung"]
    C --> D["Đo thời gian ingest và startup"]
    D --> E["Đo latency theo topK và concurrency"]
    E --> F["Thử restart và phục hồi snapshot"]
    F --> G["Thử nhiều instance và cập nhật đồng thời"]
    G --> H["Đối chiếu durability, recall và SLA"]
    H --> I{"Đạt yêu cầu vận hành?"}
    I -->|Có| J["Giữ trong phạm vi nhỏ đã kiểm soát"]
    I -->|Không| K["Đánh giá PGvector hoặc vector database"]
~~~

Khi benchmark, tăng dần số lượng vector và số truy vấn đồng thời; không chỉ đo với vài chục tài liệu. Ghi lại heap sau ingest, thời gian GC, thời gian snapshot, thời gian load và phân vị độ trễ tìm kiếm. Dùng cùng bộ câu hỏi và cùng embedding model khi so sánh với backend khác.

Đối với durability, thử dừng tiến trình ở các thời điểm khác nhau: trước snapshot, sau snapshot và trong khi cập nhật. Xác nhận dữ liệu nào có thể phục hồi và khoảng thay đổi nào có thể mất. Đối với nhiều instance, kiểm tra một instance ghi rồi instance khác tìm; nếu không có cơ chế đồng bộ, kết quả có thể khác nhau.

## 16. Nguyên tắc áp dụng

Khi sử dụng SimpleVectorStore, hãy ghi nhớ:

1. SimpleVectorStore là lựa chọn đơn giản trong bộ nhớ, phù hợp cho học tập, demo, test và prototype nhỏ.
2. Dữ liệu trong RAM gắn với vòng đời tiến trình; restart có thể làm mất dữ liệu nếu không nạp lại.
3. File save/load ở các phiên bản hỗ trợ là snapshot, không thay thế database có transaction và durability.
4. Nhiều instance có các bản sao bộ nhớ độc lập nếu không có backend dùng chung.
5. RAM tăng theo số vector, số chiều, nội dung, metadata và overhead của JVM.
6. Tìm kiếm và nạp dữ liệu có thể chậm dần khi corpus tăng; cần benchmark theo tải thực tế.
7. Ingest lặp có thể phát sinh chi phí embedding; dùng hash và trạng thái nguồn để tránh tạo lại không cần thiết.
8. Quản lý cập nhật, xóa, snapshot và phục hồi như một quy trình riêng.
9. Khi cần durability, scale ngang, ANN, backup hoặc kiểm soát vận hành, đánh giá PGvector hay vector database phù hợp.
10. Giữ logic nghiệp vụ làm việc qua VectorStore để có thể thay backend với chi phí thay đổi hợp lý.

SimpleVectorStore giúp bắt đầu nhanh với tìm kiếm vector trong Spring AI, nhưng phạm vi sử dụng nên được giới hạn theo khả năng của bộ nhớ và vòng đời tiến trình. Khi dữ liệu trở thành tài sản cần bảo vệ, nhiều instance cùng truy cập hoặc tải tăng lên, hãy chuyển sang một vector store có lưu trữ bền vững và cơ chế vận hành đáp ứng yêu cầu của hệ thống.
