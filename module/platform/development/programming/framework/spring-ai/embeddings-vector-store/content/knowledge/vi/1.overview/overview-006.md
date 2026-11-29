# Phân biệt mô hình embeddings, mô hình hội thoại và huấn luyện mô hình

Trong một ứng dụng Spring AI có tìm kiếm ngữ nghĩa, ba khái niệm *embedding model*, *chat model* và *model training* thường xuất hiện cùng nhau. Chúng có liên quan nhưng đảm nhiệm những công việc khác nhau:

- **Embedding model** chuyển văn bản thành vector số để máy có thể so sánh mức độ gần nhau về ngữ nghĩa.
- **Chat model** nhận chỉ dẫn và ngữ cảnh, sau đó tạo câu trả lời bằng ngôn ngữ tự nhiên.
- **Huấn luyện mô hình** điều chỉnh các tham số bên trong mô hình để thay đổi năng lực hoặc hành vi của mô hình.

Hiểu đúng ranh giới này giúp thiết kế luồng xử lý tài liệu, lưu vector và truy xuất dữ liệu trong Spring AI. Một hệ thống tìm kiếm tăng cường bằng truy xuất (RAG) thường kết hợp embedding model, vector store và chat model; hệ thống đó vẫn có thể dùng các mô hình đã được huấn luyện sẵn mà không cần tự huấn luyện mô hình.

## 1. Embedding model: biểu diễn ý nghĩa bằng vector

Embedding model nhận một đoạn văn bản và ánh xạ nó thành một dãy số thực có số chiều cố định. Dãy số này gọi là **vector embedding**. Các đoạn văn bản có nội dung hoặc ý định gần nhau thường được biểu diễn thành những vector gần nhau theo một phép đo tương đồng, chẳng hạn cosine similarity hoặc khoảng cách Euclid.

Ví dụ, các câu “cách đặt lại mật khẩu”, “khôi phục mật khẩu tài khoản” và “quên mật khẩu thì làm gì?” có cách viết khác nhau nhưng cùng đề cập một nhu cầu. Embedding model có thể đưa chúng đến những vị trí tương đối gần nhau trong không gian vector. Nhờ đó, hệ thống tìm được tài liệu phù hợp ngay cả khi câu hỏi không chứa đúng từ khóa trong tài liệu.

Embedding model **không tạo câu trả lời** và vector của nó không phải bản tóm tắt dễ đọc. Vector là biểu diễn số phục vụ tính toán. Muốn biết một đoạn văn nói gì, ứng dụng vẫn cần đọc văn bản gốc hoặc dùng một mô hình tạo sinh để diễn giải.

Trong Spring AI, `EmbeddingModel` cung cấp giao diện làm việc với mô hình embedding. Ví dụ, khi cần lấy vector trực tiếp:

```java
float[] vector = embeddingModel.embed(
    "Quy trình cấp quyền truy cập cho nhân viên"
);
```

Ứng dụng thường không phải tự quản lý từng vector khi sử dụng `VectorStore`. Khi thêm tài liệu hoặc tìm kiếm, một triển khai vector store có thể sử dụng `EmbeddingModel` đã cấu hình để tạo embedding cho nội dung tài liệu và câu truy vấn. Việc gọi `embed` trực tiếp hữu ích khi cần kiểm tra vector, tích hợp một cơ chế lưu trữ riêng hoặc thực hiện phép tính tùy chỉnh.

### Những thuộc tính cần quan tâm

- **Số chiều (dimensions):** mỗi mô hình tạo vector có số chiều xác định. Vector store phải được cấu hình tương thích với kích thước này.
- **Không gian vector:** vector của tài liệu và vector của câu truy vấn phải được tạo bởi cùng mô hình hoặc một cặp mô hình được thiết kế để dùng chung không gian biểu diễn. Không thể tùy ý trộn vector từ các mô hình khác nhau.
- **Ngôn ngữ và miền dữ liệu:** khả năng xử lý tiếng Việt, thuật ngữ chuyên ngành, mã định danh và văn bản nhiều ngôn ngữ ảnh hưởng trực tiếp đến chất lượng tìm kiếm.
- **Cách chia đoạn:** embedding chỉ phản ánh phần văn bản được đưa vào. Đoạn quá dài có thể chứa nhiều chủ đề; đoạn quá ngắn có thể mất ngữ cảnh cần thiết.
- **Phiên bản mô hình:** đổi mô hình hoặc cách tạo embedding có thể làm thay đổi toàn bộ không gian vector. Khi đó cần tạo lại embedding cho dữ liệu đã lập chỉ mục trước khi so sánh với vector mới.

Embedding model thường được gọi khi nạp dữ liệu và khi tìm kiếm. Với một tập tài liệu ổn định, chi phí embedding lúc nạp thường phát sinh một lần cho mỗi phiên bản nội dung; mỗi truy vấn mới vẫn cần một embedding cho câu hỏi. Có thể giảm chi phí bằng cách xử lý theo lô, tránh lập chỉ mục trùng lặp và lưu cache phù hợp.

## 2. Chat model: hiểu yêu cầu và tạo câu trả lời

Chat model nhận một hoặc nhiều thông điệp, có thể kèm system instruction, lịch sử hội thoại và ngữ cảnh được truy xuất. Mô hình dự đoán nội dung tiếp theo để tạo câu trả lời, giải thích, tóm tắt, phân loại hoặc thực hiện một tác vụ ngôn ngữ khác.

Trong Spring AI, `ChatModel` là lớp trừu tượng cho mô hình hội thoại. Ứng dụng cũng có thể dùng `ChatClient` để xây dựng lời gọi theo kiểu fluent:

```java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("Giải thích các bước cấp quyền truy cập.")
    .call()
    .content();
```

Chat model phù hợp khi ứng dụng cần biến thông tin thành câu trả lời dễ hiểu. Tuy nhiên, chỉ đưa câu hỏi cho chat model không đồng nghĩa với việc mô hình sẽ tìm chính xác một bản ghi trong kho dữ liệu riêng của ứng dụng. Mô hình có thể trả lời từ kiến thức đã học, suy luận từ nội dung được cung cấp hoặc tạo ra thông tin không có trong nguồn dữ liệu.

Vì vậy, khi câu trả lời phải dựa trên tài liệu nội bộ hoặc dữ liệu thường xuyên thay đổi, ứng dụng thường truy xuất các đoạn liên quan trước rồi đưa chúng vào ngữ cảnh của chat model. Chat model chịu trách nhiệm tổng hợp và diễn đạt; vector store chịu trách nhiệm lưu trữ và tìm các đoạn ứng viên; embedding model giúp biểu diễn câu hỏi và tài liệu trong không gian vector.

Chat model thường được gọi ở bước tạo câu trả lời. Chi phí và độ trễ phụ thuộc vào mô hình, độ dài prompt, lượng ngữ cảnh đưa vào và số token đầu ra. Tăng số đoạn truy xuất không phải lúc nào cũng tốt: ngữ cảnh dư thừa làm prompt dài hơn và có thể khiến câu trả lời kém tập trung.

## 3. Huấn luyện mô hình: thay đổi tham số của mô hình

Huấn luyện là quá trình dùng dữ liệu và thuật toán tối ưu để điều chỉnh các tham số (weights) bên trong mô hình. Kết quả là một mô hình có năng lực hoặc hành vi khác so với phiên bản trước. Quá trình này khác với việc tạo embedding, lưu tài liệu hoặc gửi prompt.

Một số hình thức thường gặp:

- **Pre-training:** huấn luyện mô hình nền trên tập dữ liệu lớn để học các mẫu tổng quát.
- **Fine-tuning:** tiếp tục huấn luyện một mô hình đã có trên tập dữ liệu được chọn để cải thiện một nhiệm vụ hoặc miền ứng dụng cụ thể.
- **Instruction tuning:** tinh chỉnh mô hình để làm theo chỉ dẫn và định dạng yêu cầu tốt hơn.
- **Fine-tuning embedding model:** điều chỉnh mô hình embedding để quan hệ gần xa trong không gian vector phù hợp hơn với dữ liệu và tiêu chí truy xuất của một miền cụ thể.

Đưa tài liệu mới vào `VectorStore` **không phải** là huấn luyện chat model hay embedding model. Trong RAG, tài liệu được chuyển thành embedding và lưu bên ngoài mô hình. Khi có câu hỏi, ứng dụng truy xuất nội dung liên quan rồi đưa nội dung đó vào prompt. Cách này cho phép cập nhật hoặc xóa tài liệu mà không cần huấn luyện lại mô hình.

Fine-tuning có thể hữu ích khi đã có dữ liệu huấn luyện phù hợp và đánh giá cho thấy mô hình chưa đáp ứng một yêu cầu ổn định, chẳng hạn cách phân loại chuyên biệt hoặc cách biểu diễn truy vấn trong một miền hẹp. Với tri thức thay đổi thường xuyên, tài liệu cần trích dẫn hoặc dữ liệu phải cập nhật độc lập, truy xuất từ nguồn dữ liệu thường dễ kiểm soát hơn việc cố gắng ghi toàn bộ tri thức vào tham số mô hình.

Nếu fine-tune embedding model, không gian vector có thể thay đổi. Cần đánh giá lại chất lượng truy xuất và thường phải tạo lại embedding cho tập dữ liệu đã lưu bằng phiên bản mới. Nếu fine-tune chat model, cần đánh giá lại chất lượng sinh câu trả lời, khả năng tuân thủ chỉ dẫn và hành vi khi thiếu ngữ cảnh.

## 4. So sánh ba khái niệm

| Tiêu chí | Embedding model | Chat model | Huấn luyện mô hình |
|---|---|---|---|
| Mục tiêu | Biểu diễn văn bản thành vector | Tạo nội dung từ prompt và ngữ cảnh | Điều chỉnh tham số mô hình |
| Đầu vào điển hình | Văn bản hoặc danh sách văn bản | Thông điệp, chỉ dẫn, ngữ cảnh | Dữ liệu huấn luyện và cấu hình tối ưu |
| Đầu ra | Vector số | Văn bản hoặc cấu trúc do mô hình sinh | Một phiên bản mô hình đã được cập nhật |
| Vai trò trong tìm kiếm ngữ nghĩa | Tạo vector cho tài liệu và truy vấn | Diễn giải kết quả truy xuất thành câu trả lời | Có thể cải thiện biểu diễn hoặc hành vi nếu cần |
| Khi nào thực hiện | Khi lập chỉ mục và khi truy vấn | Khi cần sinh hoặc biến đổi nội dung | Trong giai đoạn phát triển/tinh chỉnh mô hình |
| Có tự cập nhật tri thức khi thêm tài liệu? | Không; ứng dụng tạo và lưu vector mới | Không; prompt chỉ cung cấp ngữ cảnh cho lần gọi đó | Chỉ khi dữ liệu được đưa qua quy trình huấn luyện |

`VectorStore` là một thành phần khác: nó quản lý việc lưu vector, nội dung tài liệu, metadata và truy xuất theo độ tương đồng. Nó không phải một loại mô hình và cũng không tự làm cho mô hình học thêm kiến thức.

Ví dụ, khi dùng PGvector, PostgreSQL lưu vector cùng dữ liệu tài liệu và metadata, đồng thời hỗ trợ truy vấn theo độ tương đồng qua extension `pgvector`. Spring AI cung cấp abstraction `VectorStore` để ứng dụng làm việc với kho này; `EmbeddingModel` vẫn quyết định cách văn bản được chuyển thành vector. Cần bảo đảm số chiều của cột vector và cấu hình chỉ mục tương thích với embedding model đang dùng.

## 5. Cách ba thành phần phối hợp trong Spring AI

Một luồng RAG cơ bản có hai giai đoạn: lập chỉ mục tài liệu và trả lời truy vấn.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Làm sạch và chia chunk"]
    B --> C["EmbeddingModel tạo vector"]
    C --> D[("VectorStore: vector + nội dung + metadata")]
    Q["Câu hỏi người dùng"] --> E["EmbeddingModel tạo vector truy vấn"]
    E --> F["Tìm kiếm tương đồng và lọc metadata"]
    D --> F
    F --> G["Các đoạn tài liệu liên quan"]
    G --> H["ChatModel tổng hợp câu trả lời"]
    Q --> H
    H --> I["Câu trả lời"]
```

**Giai đoạn lập chỉ mục:** ứng dụng lấy nội dung từ nguồn, làm sạch, chia thành các chunk có kích thước hợp lý và gắn metadata như mã tài liệu, nguồn, loại nội dung hoặc quyền truy cập. Khi gọi `vectorStore.add(documents)`, triển khai vector store được cấu hình có thể tạo embedding cho từng tài liệu rồi lưu vector cùng nội dung và metadata.

**Giai đoạn truy vấn:** ứng dụng nhận câu hỏi, yêu cầu vector store tìm các đoạn gần nghĩa, có thể giới hạn số kết quả và áp dụng điều kiện metadata. Triển khai vector store thường dùng embedding model đã cấu hình để tạo vector cho câu hỏi. Kết quả truy xuất được đưa vào prompt để chat model tạo câu trả lời.

Ví dụ rút gọn với các abstraction của Spring AI:

```java
// Tạo và lưu tài liệu. VectorStore sử dụng EmbeddingModel đã cấu hình.
List<Document> documents = List.of(
    new Document(
        "Nhân viên phải được cấp quyền theo vai trò đã phê duyệt.",
        Map.of("source", "access-policy", "department", "operations")
    )
);
vectorStore.add(documents);

// Truy xuất các đoạn gần với câu hỏi và giới hạn theo metadata.
String question = "Nhân viên được cấp quyền truy cập như thế nào?";
List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression("department == 'operations'")
        .build()
);

String context = matches.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

// ChatModel dùng câu hỏi và ngữ cảnh đã truy xuất để tạo câu trả lời.
String answer = ChatClient.create(chatModel)
    .prompt()
    .system("Trả lời dựa trên ngữ cảnh sau. Nếu ngữ cảnh không đủ, hãy nói rõ.\n\n" + context)
    .user(question)
    .call()
    .content();
```

Đoạn mã minh họa luồng chính; ứng dụng thực tế cần cấu hình bean `EmbeddingModel`, `VectorStore`, `ChatModel`, dependency của nhà cung cấp và các import tương ứng. Tên phương thức hoặc tùy chọn có thể thay đổi theo phiên bản Spring AI và triển khai vector store. Cần kiểm tra tài liệu của phiên bản đang dùng, đặc biệt với cú pháp metadata filter và cách cấu hình kích thước vector.

Không phải mọi truy vấn đều cần chat model. Nếu yêu cầu chỉ là tìm và trả về các tài liệu gần nhất, `VectorStore` có thể trả kết quả trực tiếp. Chat model chỉ cần thiết khi ứng dụng muốn tổng hợp, giải thích hoặc trình bày kết quả bằng ngôn ngữ tự nhiên.

## 6. Chọn đúng công cụ và đánh giá chất lượng

Khi thiết kế một chức năng, hãy bắt đầu từ đầu ra cần có:

1. Nếu cần tìm những đoạn văn có ý nghĩa gần với câu hỏi, chọn embedding model và vector store. Kiểm tra chất lượng trên các câu hỏi thực tế, gồm cả cách diễn đạt khác nhau và thuật ngữ tiếng Việt.
2. Nếu cần giải thích, tóm tắt hoặc kết hợp nhiều đoạn tài liệu thành câu trả lời, bổ sung chat model. Cung cấp nguồn truy xuất trong prompt và hướng dẫn mô hình nói rõ khi dữ liệu không đủ.
3. Nếu kết quả vẫn không đạt sau khi đã kiểm tra chất lượng dữ liệu, chunking, metadata filter, embedding model, cách truy vấn và prompt, hãy xem xét fine-tuning. Xác định trước tập dữ liệu đánh giá và tiêu chí đo lường để biết việc tinh chỉnh có thực sự cải thiện hệ thống hay không.

Với tìm kiếm, có thể đánh giá tỷ lệ truy xuất được tài liệu liên quan trong top-k, thứ hạng của tài liệu đúng và mức độ phù hợp của kết quả với câu hỏi. Với câu trả lời sinh ra, cần đánh giá tính đúng đắn so với nguồn, mức độ bám sát ngữ cảnh và cách xử lý khi không tìm thấy bằng chứng. Điểm tương đồng cao chỉ cho biết hai vector gần nhau theo phép đo đã chọn; nó không phải xác suất câu trả lời đúng.

Một số nguyên tắc vận hành hữu ích:

- Dùng nhất quán embedding model và cấu hình embedding cho cả lúc lập chỉ mục lẫn truy vấn. Khi thay đổi mô hình hoặc số chiều, lập kế hoạch tạo lại vector và tái lập chỉ mục.
- Chọn kích thước chunk dựa trên cấu trúc tài liệu và kết quả đánh giá. Giữ metadata nguồn để có thể truy vết, lọc và cập nhật tài liệu.
- Điều chỉnh `topK`, ngưỡng tương đồng và metadata filter bằng dữ liệu kiểm thử. Ngưỡng quá cao có thể bỏ sót kết quả; ngưỡng quá thấp có thể đưa vào ngữ cảnh các đoạn ít liên quan.
- Theo dõi riêng chi phí embedding và chi phí chat completion. Batch embedding, cache hợp lý và giới hạn độ dài ngữ cảnh giúp kiểm soát chi phí.
- Ghi nhận phiên bản mô hình, cấu hình chunking và thời điểm lập chỉ mục để có thể tái tạo hoặc làm mới dữ liệu khi cần.

## 7. Những nhầm lẫn thường gặp

**“Embedding model có thể trả lời câu hỏi.”** Embedding model trả về vector. Để có câu trả lời bằng ngôn ngữ tự nhiên, ứng dụng cần đọc kết quả hoặc gọi chat model.

**“Chat model tự tìm được tài liệu mới trong database.”** Chat model chỉ nhận được dữ liệu mà ứng dụng đưa vào prompt hoặc qua công cụ được tích hợp. Muốn tìm trong kho tài liệu, ứng dụng cần một bước truy xuất như `VectorStore.similaritySearch`.

**“Thêm tài liệu vào vector store là fine-tuning.”** Thêm tài liệu là cập nhật dữ liệu được lập chỉ mục. Tham số mô hình không thay đổi.

**“Kết quả có similarity score cao chắc chắn đúng.”** Điểm tương đồng phụ thuộc mô hình embedding, dữ liệu, cách chia đoạn và phép đo. Cần kiểm chứng nội dung được truy xuất và đánh giá trên tập câu hỏi đại diện.

**“Có thể đổi embedding model mà giữ nguyên toàn bộ vector cũ.”** Vector của các mô hình khác nhau có thể thuộc những không gian khác nhau. Muốn tìm kiếm nhất quán, cần tạo lại embedding theo mô hình mới và thực hiện chuyển đổi chỉ mục có kiểm soát.

Khi phân biệt rõ ba vai trò, kiến trúc Spring AI trở nên dễ tổ chức: `EmbeddingModel` biểu diễn nội dung, `VectorStore` lưu và truy xuất nội dung theo độ tương đồng, `ChatModel` tạo câu trả lời, còn huấn luyện chỉ được thực hiện khi có lý do và bằng chứng đánh giá đủ rõ.
