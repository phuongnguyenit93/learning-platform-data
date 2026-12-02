# Số chiều giống nhau chưa đủ để bảo đảm cùng không gian biểu diễn

Hai mô hình embedding có thể cùng tạo vector 768 chiều nhưng các vector của chúng vẫn không thể thay thế cho nhau trong cùng một phép tìm kiếm. Số chiều chỉ cho biết độ dài của vector. Nó không nói lên mỗi tọa độ biểu diễn điều gì, quan hệ hình học giữa các vector được học ra sao hoặc mô hình đã được huấn luyện để so sánh loại văn bản nào.

Trong ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, điều này ảnh hưởng trực tiếp đến việc nạp tài liệu và truy vấn. Nếu chunk tài liệu được mã hóa bằng một mô hình nhưng câu hỏi được mã hóa bằng một mô hình khác, `VectorStore` vẫn có thể nhận hai vector cùng kích thước và thực hiện phép tính cosine hoặc distance. Kết quả số học đó không có ý nghĩa ngữ nghĩa đáng tin cậy nếu hai mô hình không chia sẻ một không gian biểu diễn tương thích.

Vì vậy, khi thiết kế pipeline, cần quản lý **hợp đồng embedding** gồm danh tính mô hình, phiên bản, cách tiền xử lý, chế độ mã hóa cho tài liệu và truy vấn, số chiều cùng cấu hình vector. Chỉ kiểm tra kích thước vector là chưa đủ.

## Số chiều cho biết điều gì?

Embedding biểu diễn một đoạn văn bản bằng một vector số thực. Nếu mô hình tạo vector có 768 phần tử, ta nói embedding có số chiều 768. Vector đó là một điểm trong không gian toán học \(\mathbb{R}^{768}\).

Số chiều xác định cấu trúc của vector:

- Hai vector 768 chiều có thể được lưu trong cùng một cột vector có kích thước 768.
- Các phép tính như dot product, cosine similarity hoặc Euclidean distance có thể được thực hiện về mặt toán học.
- Vector database có thể kiểm tra rằng dữ liệu đầu vào có đúng số phần tử theo schema.

Những điều trên chỉ chứng minh vector có hình dạng phù hợp với phép tính. Chúng không chứng minh hai vector được tạo từ hai mô hình khác nhau có thể so sánh về ý nghĩa.

Ví dụ, mô hình A và mô hình B đều tạo vector 768 chiều. Mô hình A có thể học cách đặt các câu hỏi hỗ trợ khách hàng gần với các đoạn trả lời tương ứng. Mô hình B có thể học không gian khác để phân biệt chủ đề của bài báo. Cùng một tọa độ thứ 120 trong hai mô hình không có nghĩa là cùng một đặc trưng. Hướng và khoảng cách được học trong từng không gian cũng có thể khác nhau.

Có thể hình dung hai bản đồ cùng dùng lưới 768 tọa độ nhưng được vẽ theo hai hệ quy chiếu độc lập. Việc một địa điểm có tọa độ (x, y) trong bản đồ thứ nhất không có nghĩa tọa độ tương tự trong bản đồ thứ hai chỉ cùng địa điểm. Embedding cũng vậy: cùng số chiều không tạo ra một hệ quy chiếu ngữ nghĩa chung.

## Không gian biểu diễn được hình thành như thế nào?

Mô hình embedding học cách ánh xạ văn bản thành vector thông qua kiến trúc, dữ liệu và mục tiêu huấn luyện. Các yếu tố này cùng quyết định hình học của không gian:

| Yếu tố | Ảnh hưởng đến embedding |
|---|---|
| Kiến trúc và trọng số mô hình | Quyết định cách biến token thành biểu diễn và cách tổng hợp thành vector cuối |
| Dữ liệu huấn luyện | Tạo ra những quan hệ ngữ nghĩa mà mô hình học được |
| Mục tiêu huấn luyện | Quy định những cặp văn bản nào cần gần nhau hoặc xa nhau |
| Tokenizer | Quyết định văn bản được chia thành token như thế nào |
| Pooling và xử lý đầu ra | Quyết định cách lấy biểu diễn token thành một vector đại diện |
| Chuẩn hóa vector | Có thể thay đổi độ dài vector và ảnh hưởng cách tính similarity |
| Chỉ dẫn hoặc task mode | Có thể khiến cùng văn bản được mã hóa theo vai trò truy vấn hoặc tài liệu |
| Phiên bản và cấu hình triển khai | Có thể làm thay đổi vector dù tên dịch vụ hoặc số chiều vẫn giữ nguyên |

Hai mô hình có cùng số chiều nhưng được huấn luyện độc lập thường tạo ra hai hệ tọa độ khác nhau. Ngay cả khi chúng được huấn luyện trên cùng loại dữ liệu, điều đó cũng không tự động bảo đảm các vector tương thích. Chúng cần được huấn luyện hoặc căn chỉnh có chủ đích để chia sẻ một không gian biểu diễn.

### Mô hình đối xứng và mô hình bất đối xứng

Một số mô hình dùng cùng cách mã hóa cho văn bản truy vấn và văn bản tài liệu. Một số mô hình khác được huấn luyện theo hai vai trò khác nhau: query encoder cho câu hỏi và document/passage encoder cho nội dung cần tìm. Hai encoder có thể có cấu hình đầu vào khác nhau nhưng được huấn luyện để vector của truy vấn và tài liệu nằm trong cùng không gian tương thích.

Với mô hình bất đối xứng, không nên tự ý dùng document encoder cho câu hỏi hoặc query encoder cho tài liệu. Cần tuân theo chỉ dẫn của model card hoặc nhà cung cấp, bao gồm prefix, instruction, task type và cách gọi tương ứng. Hai chế độ có thể tạo vector cùng số chiều nhưng không có cùng ý nghĩa nếu dùng sai vai trò.

Điều này không có nghĩa mọi trường hợp bắt buộc phải gọi cùng một endpoint theo cùng một cách. Một cặp query/document encoder được huấn luyện chung là hợp lệ. Điều cần bảo đảm là chúng thuộc cùng một thiết kế embedding đã được xác nhận tương thích.

## Vì sao trộn embedding cùng số chiều gây lỗi?

Giả sử tài liệu được mã hóa bằng mô hình A, sau đó lưu vector vào `VectorStore`. Khi người dùng hỏi, ứng dụng dùng mô hình B để mã hóa câu hỏi. Cả hai vector đều có 768 phần tử nên vector database không báo lỗi kích thước. Tuy nhiên, phép tính khoảng cách đang so sánh hai điểm thuộc hai hệ quy chiếu khác nhau.

```mermaid
flowchart TD
    D["Chunk tài liệu"] --> A["Embedding model A"]
    A --> VA["Vector 768 chiều trong không gian A"]
    VA --> DB["VectorStore"]
    Q["Câu hỏi"] --> B["Embedding model B"]
    B --> VB["Vector 768 chiều trong không gian B"]
    VB --> S["Tính similarity với vector đã lưu"]
    DB --> S
    S --> R["Thứ hạng có thể sai dù kích thước hợp lệ"]
```

Hậu quả có thể khó nhận ra:

- Không có lỗi dimension mismatch vì số phần tử giống nhau.
- Truy vấn vẫn trả về kết quả và score, khiến pipeline trông như hoạt động bình thường.
- Các chunk đúng có thể bị xếp hạng thấp, trong khi chunk không liên quan xuất hiện ở đầu.
- Ngưỡng similarity đã hiệu chỉnh cho mô hình A có thể không còn phù hợp với kết quả từ mô hình B.
- Chất lượng câu trả lời giảm dù `ChatModel` và prompt không thay đổi.

Đây là lỗi tương thích ngữ nghĩa, không phải lỗi cấu trúc vector. Tăng `topK`, thay prompt hoặc đổi mô hình chat có thể che khuất triệu chứng nhưng không khôi phục được quan hệ đúng giữa vector truy vấn và vector tài liệu.

## Những trường hợp cần kiểm tra ngoài tên model và số chiều

Không nên chỉ lưu một chuỗi như `embedding-768` rồi xem đó là định danh đầy đủ. Các cấu hình sau cũng có thể làm thay đổi không gian hoặc phân phối vector:

| Trường hợp | Vì sao cần chú ý | Cách quản lý |
|---|---|---|
| Hai model khác nhau cùng 768 chiều | Trọng số và mục tiêu huấn luyện khác nhau | Không trộn vector nếu chưa có bằng chứng tương thích |
| Cùng họ model nhưng khác phiên bản | Phiên bản mới có thể thay trọng số hoặc cách xử lý | Ghi model revision và kiểm thử trước khi chuyển |
| Cùng model nhưng khác tokenizer hoặc preprocessing | Đầu vào token hóa và nội dung thực tế khác nhau | Version hóa pipeline chuẩn hóa và tokenizer nếu có thể cấu hình |
| Dùng sai query/document mode | Hai vai trò được huấn luyện theo chỉ dẫn khác nhau | Dùng đúng encoder, prefix hoặc task type theo tài liệu model |
| Khác pooling hoặc normalization | Vector cuối có thể có hình học và phân phối khác | Cố định và ghi lại cấu hình đầu ra |
| Thay đổi dimension bằng truncation | Vector có cùng kích thước sau cắt nhưng thông tin giữ lại khác | Coi đây là một cấu hình embedding mới và đánh giá lại |
| Đổi metric tìm kiếm | Cùng vector nhưng thứ hạng có thể thay đổi | Chọn metric phù hợp với cách model được khuyến nghị sử dụng |
| Model provider âm thầm cập nhật deployment | Tên endpoint có thể giữ nguyên trong khi model phía sau đổi | Theo dõi revision hoặc ngày triển khai và chạy kiểm tra tương thích |

Một số mô hình có hỗ trợ giảm số chiều đầu ra. Đây là tính năng được thiết kế riêng trong quá trình huấn luyện hoặc triển khai, nhưng không nên tự ý cắt vector để làm cho hai mô hình có cùng kích thước. Truncation chỉ có ý nghĩa khi mô hình và nhà cung cấp xác nhận cách sử dụng đó; nó không biến hai không gian độc lập thành một.

## Hợp đồng embedding cho ứng dụng Spring AI

Trong Spring AI, `EmbeddingModel` cung cấp abstraction để ứng dụng tạo vector mà không cần gắn logic nghiệp vụ với một SDK riêng. `VectorStore` thường phối hợp với embedding model được cấu hình để mã hóa nội dung khi thêm tài liệu và mã hóa truy vấn khi tìm kiếm. Cấu hình cụ thể tùy loại vector store và cách tích hợp.

Ứng dụng nên định nghĩa một mô tả phiên bản embedding cho mỗi index. Ví dụ:

```java
public record EmbeddingSpaceDescriptor(
        String provider,
        String model,
        String modelRevision,
        int dimensions,
        String documentTask,
        String queryTask,
        String preprocessingVersion,
        String normalization,
        String indexVersion
) {}
```

Một descriptor mẫu có thể ghi nhận:

```java
EmbeddingSpaceDescriptor descriptor = new EmbeddingSpaceDescriptor(
        "provider-x",
        "retrieval-embed",
        "revision-2025-10",
        768,
        "passage",
        "query",
        "text-normalization-v2",
        "l2-normalized",
        "knowledge-index-v4"
);
```

Đây là cấu trúc quản lý cấu hình do ứng dụng định nghĩa, không phải lớp bắt buộc của Spring AI. Giá trị cụ thể cần lấy từ cấu hình triển khai và tài liệu của model. Có thể lưu descriptor trong cấu hình index hoặc registry nội bộ; metadata của `Document` cũng có thể mang `embeddingSpaceId` để truy nguyên khi cần. Không nên chỉ dựa vào metadata từng chunk để quyết định model đang hoạt động, vì một index có thể chứa nhiều lô dữ liệu được nạp ở những thời điểm khác nhau.

### Dùng cùng một không gian cho nạp và truy vấn

Với một mô hình embedding đối xứng, luồng đơn giản có thể dùng cùng một bean `EmbeddingModel` cho cả tài liệu và câu hỏi:

```java
float[] documentVector = embeddingModel.embed(
        "Tài khoản quản trị phải bật xác thực đa yếu tố."
);

float[] queryVector = embeddingModel.embed(
        "Tài khoản nào phải bật MFA?"
);
```

Hai vector trên được tạo bởi cùng một model và cấu hình. Trong ứng dụng sử dụng `VectorStore` tích hợp `EmbeddingModel`, thường không cần tự tạo vector rồi gọi trực tiếp như ví dụ; vector store sẽ thực hiện embedding theo cấu hình của nó.

Với mô hình bất đối xứng, cần dùng đúng hai vai trò được huấn luyện chung. Cấu trúc minh họa:

```java
float[] documentVector = documentEmbeddingModel.embed(documentText);
float[] queryVector = queryEmbeddingModel.embed(question);
```

Tên hai bean chỉ mô tả vai trò. Chúng phải là cặp encoder được nhà cung cấp hoặc model card xác nhận tương thích trong cùng một không gian. Nếu `documentEmbeddingModel` và `queryEmbeddingModel` là hai model độc lập chỉ tình cờ có cùng số chiều, cách gọi này vẫn sai.

Đối với pipeline do `VectorStore` tự thực hiện embedding, hãy kiểm tra cách triển khai cho phép chỉ định encoder truy vấn và encoder tài liệu. Nếu abstraction hoặc adapter đang dùng chỉ hỗ trợ một `EmbeddingModel`, cần xác nhận model có hỗ trợ cùng một cách mã hóa cho cả hai loại đầu vào hay không. Không giả định rằng có thể thay một model bất kỳ vào bean mà không cần lập chỉ mục lại.

## Lưu trữ vector và kiểm soát tương thích

Vector database thường kiểm tra số chiều vì đó là điều kiện cấu trúc để lưu và tính khoảng cách. Một số hệ thống còn lưu metric, tên index hoặc schema. Nhưng vector database không nhất thiết biết model nào đã tạo ra vector, model revision nào được dùng, hay query encoder có tương thích với document encoder không.

Do đó, ứng dụng cần quản lý thông tin ngoài schema vector:

- Một ID không gian embedding duy nhất, ví dụ `support-search-v4`.
- Nhà cung cấp, model và revision hoặc deployment đã xác định.
- Số chiều và metric.
- Cách tiền xử lý, tokenizer hoặc phiên bản pipeline chuẩn hóa.
- Vai trò document/query và prefix hoặc task instruction.
- Quy tắc normalization và các tham số đầu ra.
- Phiên bản index cùng thời điểm tạo dữ liệu.

Trước khi ghi vector mới vào index, hãy xác nhận descriptor của batch nạp tương thích với descriptor của index. Trước khi truy vấn, hãy xác nhận cấu hình query encoder thuộc cùng hợp đồng. Nếu không khớp, từ chối truy vấn hoặc định tuyến sang index phù hợp thay vì âm thầm trộn vector.

Một kiểm tra dimension vẫn hữu ích:

```java
if (documentVector.length != expectedDimensions) {
    throw new IllegalStateException(
            "Embedding dimension does not match the index schema"
    );
}
```

Kiểm tra này bắt được lỗi kích thước nhưng không phát hiện được hai model cùng tạo 768 chiều. Vì vậy, nó phải đi cùng kiểm tra descriptor và quy trình quản lý phiên bản.

## Khi nào có thể dùng vector từ hai mô hình khác nhau?

Không gian embedding khác nhau không phải lúc nào cũng không thể kết hợp. Có những thiết kế được huấn luyện để các encoder khác nhau ánh xạ sang cùng không gian chung, chẳng hạn mô hình dual-encoder dùng một query encoder và một passage encoder được huấn luyện cùng nhau. Một số hệ thống cũng dùng phép biến đổi hoặc mô hình căn chỉnh để chuyển vector giữa hai không gian.

Tuy nhiên, việc này cần bằng chứng kỹ thuật rõ ràng:

1. Tài liệu mô hình hoặc quy trình huấn luyện xác nhận các encoder chia sẻ không gian hoặc có phép ánh xạ đã được học.
2. Vector được tạo đúng vai trò và đúng chỉ dẫn.
3. Phép đo similarity được thiết kế cho cặp encoder đó.
4. Bộ đánh giá thực tế xác nhận chất lượng retrieval đáp ứng mục tiêu.

Không thể suy ra khả năng tương thích chỉ từ việc hai model có cùng số chiều, cùng nhà cung cấp, cùng tên họ hoặc cùng được huấn luyện trên dữ liệu tiếng Việt. Cũng không nên tự xoay, chuẩn hóa hoặc biến đổi vector theo một phép toán tùy ý để làm chúng “trông giống nhau”; phép biến đổi chỉ hợp lệ nếu được xác định và kiểm chứng cho mục tiêu căn chỉnh cụ thể.

## Thay đổi embedding model: cần tái lập chỉ mục như thế nào?

Khi đổi model, đổi revision hoặc thay đổi cấu hình làm thay đổi không gian biểu diễn, cần coi đây là một phiên bản index mới. Không nên ghi đè vector mới lên một phần dữ liệu cũ trong cùng index rồi tiếp tục truy vấn như thể tất cả vector tương thích.

Một quy trình di trú có kiểm soát gồm các bước:

1. **Chốt hợp đồng mới.** Ghi model, revision, dimension, task mode, preprocessing, normalization và metric dự kiến.
2. **Tạo index mới.** Đặt tên hoặc version riêng để vector mới không trộn với vector cũ.
3. **Tái xử lý tài liệu.** Đọc nguồn, chuẩn hóa, chia chunk theo chính sách đã chọn và tạo lại embedding bằng cấu hình mới.
4. **Kiểm tra tính toàn vẹn.** Đối chiếu số tài liệu/chunk, ID, metadata, số chiều và lỗi nạp.
5. **Đánh giá retrieval.** Chạy bộ truy vấn chuẩn, đo Recall@K, MRR hoặc nDCG và kiểm tra các truy vấn quan trọng bằng tay.
6. **Đánh giá câu trả lời RAG.** Kiểm tra độ đúng, mức bám sát nguồn, citation, tỷ lệ không trả lời khi thiếu bằng chứng, độ trễ và chi phí.
7. **Chuyển hướng có kiểm soát.** Chạy shadow hoặc so sánh song song, sau đó chuyển traffic khi đạt tiêu chí đã đặt.
8. **Giữ phương án quay lại.** Giữ index cũ trong thời gian quan sát để có thể rollback nếu chất lượng hoặc vận hành suy giảm.

```mermaid
flowchart TD
    A["Index hiện tại: không gian A"] --> B["Tạo index mới: không gian B"]
    S["Nguồn tài liệu chuẩn"] --> C["Parse và chunk"]
    C --> D["Embedding bằng model B"]
    D --> B
    Q["Bộ truy vấn đánh giá"] --> E["Truy vấn index A và index B"]
    A --> E
    B --> E
    E --> F["So sánh retrieval, citation, answer quality"]
    F --> G{"Đạt tiêu chí?"}
    G -- "Không" --> H["Điều chỉnh hoặc giữ index A"]
    G -- "Có" --> I["Chuyển traffic sang index B"]
    I --> J["Theo dõi và giữ phương án rollback"]
```

Nếu nguồn tài liệu lớn, có thể nạp theo batch và theo dõi tiến độ. Trong giai đoạn chuyển đổi, mỗi request cần được định tuyến đến đúng index và đúng query encoder. Không gửi query vector của không gian B vào index A chỉ vì cả hai có cùng số chiều.

## Đánh giá tính tương thích bằng dữ liệu

Tính tương thích phải được kiểm tra ở hai tầng: vector có tuân theo hợp đồng kỹ thuật và retrieval có đáp ứng mục tiêu nghiệp vụ.

### Kiểm tra kỹ thuật

- Model và revision thực tế có khớp descriptor đã khai báo không?
- Document encoder và query encoder có thuộc cùng thiết kế đã được xác nhận không?
- Số chiều, kiểu dữ liệu, normalization và metric có đúng cấu hình index không?
- Preprocessing, tokenizer, prefix và task instruction có nhất quán không?
- Batch nạp có trộn vector từ nhiều không gian không?
- Có tài liệu hoặc chunk nào thiếu thông tin phiên bản embedding không?

### Kiểm tra chất lượng

Tạo bộ truy vấn đại diện có nhãn, trong đó mỗi câu hỏi gắn với một hoặc nhiều tài liệu/chunk liên quan. So sánh các phiên bản embedding trên cùng dữ liệu và cùng tiêu chí:

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@K | Tỷ lệ bằng chứng liên quan xuất hiện trong K kết quả |
| Precision@K | Tỷ lệ kết quả trong K thực sự liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| nDCG | Chất lượng thứ hạng có xét mức độ liên quan |
| Grounded answer rate | Tỷ lệ câu trả lời được hỗ trợ bởi bằng chứng truy xuất |
| Citation accuracy | Tỷ lệ nguồn dẫn thực sự hỗ trợ nhận định |
| Latency và cost | Tác động của cấu hình embedding và retrieval đến vận hành |

Không nên chọn model chỉ vì số chiều thấp hơn hoặc điểm similarity có vẻ cao hơn. Các score giữa hai model khác nhau không nhất thiết cùng thang đo. So sánh bằng tập nhãn và kết quả nghiệp vụ mới cho biết model nào phù hợp với tập dữ liệu và loại câu hỏi của hệ thống.

Tập đánh giá cần có câu hỏi diễn đạt khác với tài liệu, từ viết tắt, tên riêng, mã định danh, câu hỏi đa ngôn ngữ, truy vấn cần kết hợp nhiều chunk và câu hỏi không có bằng chứng trong kho. Nếu hệ thống phục vụ nhiều tenant hoặc nhiều cấp quyền, cần kiểm tra cả việc filter không làm lộ dữ liệu ngoài phạm vi.

## Những hiểu lầm thường gặp

| Nhận định | Thực tế |
|---|---|
| Cùng 768 chiều thì vector có thể so sánh | Cùng số chiều chỉ bảo đảm hình dạng; cần cùng không gian hoặc cặp encoder đã được căn chỉnh |
| Cùng nhà cung cấp thì embedding tương thích | Một nhà cung cấp có thể phát hành nhiều model và không gian khác nhau |
| Tên model không đổi nghĩa là vector không đổi | Deployment có thể được cập nhật revision hoặc cấu hình phía sau |
| Vector database đã kiểm tra dimension nên dữ liệu an toàn | Kiểm tra dimension không phát hiện sai lệch ngữ nghĩa |
| Có thể dùng model A cho tài liệu và model B cho query nếu dimension bằng nhau | Chỉ hợp lệ khi hai encoder được thiết kế/huấn luyện để dùng chung không gian |
| Chỉ cần đổi `EmbeddingModel` bean là xong | Index cũ vẫn chứa vector theo không gian trước; thường cần tái embedding và tạo index mới |
| Score cao chứng minh model tương thích | Score vẫn được tính khi không gian không tương thích và có thể tạo cảm giác tin cậy giả |

## Checklist trước khi đưa embedding vào vận hành

- Xác định model, revision hoặc deployment cụ thể, không chỉ ghi số chiều.
- Xác định rõ encoder và instruction dùng cho tài liệu cũng như câu hỏi.
- Ghi phiên bản preprocessing, tokenizer nếu cấu hình được, pooling và normalization.
- Gắn descriptor với index và theo dõi các batch đã được nạp.
- Kiểm tra dimension để phát hiện lỗi cấu trúc, đồng thời kiểm tra hợp đồng để phát hiện lỗi tương thích.
- Không trộn vector của các không gian chưa được xác nhận trong cùng index.
- Đánh giá retrieval và câu trả lời trên bộ truy vấn có nhãn trước khi chuyển phiên bản.
- Tái lập chỉ mục có kiểm soát khi thay model hoặc cấu hình làm thay đổi không gian.
- Theo dõi chất lượng, citation, độ trễ và chi phí sau khi chuyển đổi.

Trong Spring AI RAG, số chiều là một thuộc tính kỹ thuật cần thiết của vector, còn không gian biểu diễn là hợp đồng ngữ nghĩa quyết định liệu phép so sánh có ý nghĩa hay không. Khi quản lý rõ model, phiên bản, vai trò encoder và cấu hình tiền xử lý, nhóm phát triển tránh được lỗi âm thầm do trộn vector không tương thích và có thể thay đổi embedding model mà vẫn kiểm soát được chất lượng truy xuất.
