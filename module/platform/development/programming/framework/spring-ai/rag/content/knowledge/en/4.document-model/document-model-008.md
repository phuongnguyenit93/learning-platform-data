# Nội dung đưa vào embedding khác nội dung đưa vào prompt

Trong một ứng dụng RAG, tài liệu thường đi qua hai mô hình có mục đích khác nhau. Mô hình embedding biến văn bản thành vector để hệ thống tìm được những đoạn có ý nghĩa gần với câu hỏi. Mô hình ngôn ngữ nhận prompt để hiểu nhiệm vụ, đọc bằng chứng được truy xuất và tạo câu trả lời. Vì vậy, nội dung phù hợp để lập chỉ mục không nhất thiết trùng với nội dung cần gửi cho mô hình sinh.

Hãy hình dung ứng dụng hỏi đáp chính sách hoàn tiền. Để tìm đúng quy định, hệ thống cần biểu diễn nội dung của từng điều khoản cùng đủ ngữ cảnh như tên chính sách và tiêu đề mục. Khi trả lời nhân viên, mô hình lại cần câu hỏi cụ thể, các điều khoản có liên quan, thông tin nguồn để dẫn chứng và chỉ dẫn về cách xử lý khi tài liệu không có câu trả lời. Hai bước có thể dùng chung tài liệu gốc, nhưng cần chuẩn bị dữ liệu theo hai mục tiêu riêng.

Phân biệt được hai loại nội dung giúp thiết kế Document, chunking, metadata và prompt rõ ràng hơn. Đây cũng là cơ sở để kiểm soát chất lượng truy xuất, độ tin cậy của câu trả lời, quyền truy cập và chi phí trong ứng dụng Spring AI RAG.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mục đích của văn bản đầu vào embedding và nội dung đưa vào prompt.
- Phân biệt nội dung, metadata và vector trong mô hình Document.
- Thiết kế một đoạn tài liệu vừa đủ ngữ cảnh để tìm kiếm theo ngữ nghĩa.
- Xây dựng phần ngữ cảnh trong prompt từ các Document được truy xuất.
- Nhận biết dữ liệu nào nên được lập chỉ mục, dữ liệu nào chỉ nên dùng khi tạo câu trả lời.
- Tránh các lỗi thường gặp khi kết hợp embedding, vector store và ChatClient trong Spring AI.

## Hai bước xử lý, hai mục tiêu khác nhau

### Nội dung đưa vào embedding phục vụ tìm kiếm

Embedding là biểu diễn một đoạn văn bản thành vector số. Mô hình embedding nhận văn bản đầu vào và tạo ra vector để biểu diễn những đặc điểm ngữ nghĩa của đoạn đó. Vector store lưu vector cùng nội dung hoặc tham chiếu đến nội dung và metadata để có thể tìm các đoạn gần với vector truy vấn.

Trong giai đoạn nạp dữ liệu, đầu vào embedding thường là nội dung của một chunk. Chunk cần thể hiện một ý hoặc một chủ đề đủ rõ để khi người dùng hỏi bằng cách diễn đạt khác, hệ thống vẫn có thể tìm thấy nó. Ví dụ, một đoạn về điều kiện hoàn tiền nên giữ cả điều kiện, đối tượng áp dụng và tiêu đề mục có ý nghĩa.

Mục tiêu của nội dung embedding là **giúp tìm đúng bằng chứng**. Vì thế, nội dung nên:

- Có ý nghĩa tương đối độc lập, không bị tách khỏi tiêu đề hoặc điều kiện quan trọng.
- Giữ thuật ngữ, tên đối tượng, con số và quan hệ giữa các ý như trong tài liệu nguồn.
- Có đủ ngữ cảnh để phân biệt với những đoạn gần chủ đề nhưng khác điều kiện.
- Được chuẩn hóa nhất quán, loại bỏ phần lặp không mang ý nghĩa như đầu trang hoặc chân trang.
- Không chứa chỉ dẫn hội thoại, định dạng đầu ra hay câu lệnh điều khiển hành vi của mô hình sinh nếu những thông tin đó không phải tri thức cần tìm kiếm.

Đầu vào embedding không phải nơi đặt toàn bộ prompt hệ thống. Những câu như “Bạn là trợ lý chuyên nghiệp”, “Hãy trả lời bằng JSON” hoặc “Nếu không biết hãy nói không biết” điều khiển cách mô hình sinh phản hồi. Chúng không giúp vector đại diện tốt hơn cho nội dung của chính sách hoặc tài liệu kỹ thuật.

### Nội dung đưa vào prompt phục vụ sinh câu trả lời

Prompt là đầu vào gửi cho mô hình ngôn ngữ. Nó có thể gồm nhiều thành phần: chỉ dẫn hệ thống, câu hỏi của người dùng, lịch sử hội thoại cần thiết, các đoạn tài liệu được truy xuất, thông tin nguồn và yêu cầu về định dạng câu trả lời.

Mục tiêu của nội dung prompt là **giúp mô hình trả lời đúng nhiệm vụ dựa trên bằng chứng được cung cấp**. Một prompt RAG thường cần:

- Nêu rõ nhiệm vụ và phạm vi câu trả lời.
- Giữ nguyên câu hỏi của người dùng hoặc câu hỏi đã được chuẩn hóa có chủ đích.
- Cung cấp các đoạn tài liệu phù hợp với câu hỏi.
- Gắn nhãn nguồn, mục, trang hoặc phiên bản để có thể dẫn chứng.
- Yêu cầu phân biệt thông tin có trong tài liệu với suy luận.
- Quy định cách phản hồi khi bằng chứng không đủ hoặc các nguồn mâu thuẫn.
- Đặt giới hạn về độ dài, ngôn ngữ hoặc cấu trúc đầu ra nếu ứng dụng cần.

Không phải mọi metadata đều cần gửi cho mô hình. Mã phân quyền nội bộ, thông tin định tuyến hoặc trường kỹ thuật chỉ dùng để lọc dữ liệu thường nên được ứng dụng xử lý ở tầng truy xuất. Chỉ đưa metadata có ích cho việc hiểu hoặc dẫn nguồn vào prompt.

### Bảng so sánh

| Tiêu chí | Nội dung đưa vào embedding | Nội dung đưa vào prompt |
| --- | --- | --- |
| Mục đích | Tạo vector để tìm kiếm theo ngữ nghĩa | Cung cấp chỉ dẫn và bằng chứng để sinh câu trả lời |
| Mô hình nhận | Văn bản của chunk hoặc biểu diễn nội dung đã chuẩn bị | Các message, chỉ dẫn, câu hỏi, ngữ cảnh và dữ liệu liên quan |
| Thành phần chính | Nội dung tri thức, tiêu đề hoặc ngữ cảnh cần để hiểu chunk | Câu hỏi, đoạn truy xuất, chỉ dẫn, nguồn và định dạng đầu ra |
| Thời điểm | Khi lập chỉ mục; với câu hỏi còn có embedding truy vấn lúc tìm kiếm | Mỗi lần gọi mô hình sinh |
| Tiêu chí tối ưu | Khả năng truy xuất đúng, phân biệt được các đoạn | Tính đầy đủ, rõ ràng, bám sát bằng chứng và phù hợp nhiệm vụ |
| Kích thước | Theo giới hạn token của mô hình embedding và chất lượng chunk | Theo cửa sổ ngữ cảnh, số token và ngân sách của mô hình sinh |
| Dữ liệu không nên đưa vào | Chỉ dẫn sinh câu trả lời hoặc dữ liệu động không phải tri thức cần tìm | Toàn bộ kho tài liệu, metadata không cần thiết hoặc dữ liệu người dùng không liên quan |
| Kết quả | Vector embedding gắn với nội dung và metadata | Văn bản, cấu trúc hoặc nội dung phản hồi do mô hình tạo |

Một điểm cần nhớ: vector embedding không phải nội dung được đưa vào prompt. Sau khi tìm kiếm, ứng dụng lấy lại văn bản của những Document phù hợp rồi mới đưa phần văn bản đó vào ngữ cảnh gửi cho mô hình ngôn ngữ.

## Document trong Spring AI nằm ở đâu trong luồng dữ liệu?

Trong Spring AI, Document là abstraction biểu diễn một đơn vị nội dung văn bản cùng metadata. Có thể xem nó như một gói dữ liệu gồm hai phần:

- **Text:** nội dung văn bản của tài liệu hoặc chunk.
- **Metadata:** các thuộc tính mô tả nội dung, chẳng hạn nguồn, tiêu đề, trang, phiên bản, ngày hiệu lực, loại tài liệu hoặc phạm vi áp dụng.

Document không đồng nghĩa với vector embedding và cũng không đồng nghĩa với prompt hoàn chỉnh. Trong pipeline RAG phổ biến, ứng dụng tạo Document sau khi đọc và chia nhỏ tài liệu. Khi thêm Document vào VectorStore, tích hợp vector store thường dùng nội dung text để tạo embedding và lưu metadata cùng bản ghi. Khi truy xuất, vector store trả về các Document phù hợp; ứng dụng hoặc advisor dùng nội dung của chúng để bổ sung vào prompt.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Tài liệu gốc"] --> B["Đọc và chuẩn hóa"]
    B --> C["Chia chunk"]
    C --> D["Document: text + metadata"]
    D --> E["Chọn nội dung embedding"]
    E --> F["EmbeddingModel"]
    F --> G[("VectorStore: vector + nội dung + metadata")]

    Q["Câu hỏi người dùng"] --> QE["Embedding truy vấn"]
    QE --> S["Tìm kiếm và lọc"]
    G --> S
    S --> R["Các Document được truy xuất"]
    R --> P["Chọn text và metadata cần thiết"]
    I["Chỉ dẫn hệ thống + câu hỏi"] --> P
    P --> L["Prompt gửi Chat Model"]
    L --> O["Câu trả lời"]
~~~

Sơ đồ mô tả luồng phổ biến. Chi tiết lưu trữ và cách tạo embedding có thể khác nhau giữa các triển khai VectorStore. Có triển khai lưu text trong trường nội dung, triển khai lưu tham chiếu hoặc hỗ trợ bộ định dạng nội dung riêng. Cần kiểm tra cấu hình của vector store đang sử dụng để biết chính xác trường nào được embedding, trường nào được lưu và trường nào có thể dùng để lọc.

### Text và metadata có vai trò khác nhau

Giả sử một chunk lấy từ tài liệu chính sách có nội dung:

~~~text
Nhân viên cần gửi yêu cầu hoàn tiền qua cổng hỗ trợ.
Yêu cầu có giá trị trên 5.000.000 đồng cần trưởng bộ phận
phê duyệt trước khi chuyển đến bộ phận tài chính.
~~~

Metadata đi kèm có thể gồm:

~~~text
source       = "chinh-sach-hoan-tien.pdf"
title        = "Quy trình hoàn tiền"
section      = "Điều kiện phê duyệt"
page         = 12
version      = "2026-01"
effectiveAt  = "2026-01-01"
department   = "customer-support"
accessGroup  = "internal-staff"
~~~

Nội dung text mô tả điều khoản để mô hình embedding biểu diễn ngữ nghĩa. Metadata giúp ứng dụng lọc và quản lý bản ghi, chọn đúng phiên bản, áp dụng quyền truy cập hoặc tạo thông tin dẫn nguồn. Nếu người dùng hỏi về quy trình hoàn tiền, tên mục và nội dung điều khoản có thể giúp truy xuất. Mã accessGroup thường được dùng trong điều kiện lọc, không cần đưa nguyên dạng vào prompt.

Trong cấu hình mặc định thường gặp, metadata được lưu như thuộc tính riêng và không tự động trở thành văn bản embedding. Nếu muốn tiêu đề hoặc đường dẫn mục góp phần vào tìm kiếm ngữ nghĩa, hãy chủ động ghép phần ngữ cảnh đó vào nội dung được embedding hoặc dùng cơ chế content formatter được hỗ trợ. Đừng giả định rằng mọi trường metadata đều được vector hóa.

## Thiết kế nội dung embedding

### Giữ ngữ cảnh cần thiết cho mỗi chunk

Khi chia một tài liệu thành các đoạn, nội dung có thể mất mối liên hệ với tiêu đề cấp trên. Ví dụ, đoạn “Thời hạn là 30 ngày” sẽ khó tìm và khó phân biệt nếu không biết đó là thời hạn khiếu nại, bảo hành hay hoàn tiền.

Có thể bổ sung đường dẫn tiêu đề vào đầu nội dung embedding:

~~~text
Tài liệu: Quy trình hoàn tiền
Mục: Điều kiện và thời hạn
Tiểu mục: Thời hạn gửi yêu cầu

Nhân viên cần gửi yêu cầu hoàn tiền trong vòng 30 ngày
kể từ ngày giao dịch được ghi nhận.
~~~

Phần tiêu đề giúp vector mang ngữ cảnh của đoạn. Thông tin nguồn và số trang vẫn có thể nằm trong metadata riêng để ứng dụng lọc và dẫn nguồn.

### Chọn kích thước và ranh giới chunk

Chunk quá dài có thể chứa nhiều chủ đề, làm cho vector kém tập trung. Chunk quá ngắn có thể mất chủ thể, điều kiện, ngoại lệ hoặc quan hệ giữa các câu. Không có một kích thước cố định phù hợp cho mọi tài liệu.

Khi thiết kế chunk, cần xem xét:

- Cấu trúc tài liệu: tiêu đề, đoạn văn, bảng, danh sách, điều khoản, đoạn mã.
- Cách người dùng đặt câu hỏi: thường hỏi theo một điều kiện, một quy trình hay kết hợp nhiều mục.
- Giới hạn token của mô hình embedding.
- Khả năng giữ metadata gốc như trang, mục, tài liệu và phiên bản.
- Mức overlap cần thiết để không làm mất ý nghĩa ở ranh giới.

Với bảng, nên giữ tiêu đề cột cùng hàng dữ liệu. Một hàng chỉ có các giá trị “5 triệu”, “trưởng bộ phận”, “tài chính” sẽ khó biểu diễn đúng ý nghĩa nếu thiếu tên trường và ngữ cảnh. Với đoạn mã, cần giữ ngôn ngữ, tên lớp hoặc mục tiêu của đoạn mã khi chúng ảnh hưởng đến truy vấn.

### Chuẩn hóa nhưng không làm biến dạng tri thức

Có thể bỏ ký tự lỗi, khoảng trắng dư, đầu trang lặp hoặc thành phần điều hướng không mang giá trị. Tuy nhiên, không nên xóa số liệu, phủ định, điều kiện, ngoại lệ hoặc đơn vị đo. Thay đổi “không được phép” thành “được phép”, bỏ cụm “trừ trường hợp” hoặc làm mất đơn vị có thể khiến cả truy xuất và câu trả lời sai.

Nếu tài liệu có nhiều ngôn ngữ, cần giữ nguyên thuật ngữ và ngữ cảnh đủ để mô hình embedding xử lý. Có thể bổ sung tên gọi đồng nghĩa hoặc thuật ngữ chuẩn hóa khi chúng phản ánh cùng một khái niệm, nhưng cần tránh thêm nội dung suy đoán không có trong nguồn.

### Khi nào nên thêm thông tin vào text embedding?

Thêm tiêu đề tài liệu, đường dẫn mục, tên sản phẩm hoặc thuật ngữ miền nghiệp vụ có thể cải thiện khả năng tìm kiếm khi những thông tin đó giúp xác định ý nghĩa của chunk. Tuy nhiên, thêm quá nhiều trường kỹ thuật, mã ngẫu nhiên hoặc metadata không liên quan có thể làm vector bị nhiễu.

Một quy tắc thực tế:

- Thêm vào text embedding nếu thông tin giúp hiểu hoặc tìm đúng ý nghĩa của đoạn.
- Giữ trong metadata nếu thông tin chủ yếu dùng để lọc, phân quyền, quản lý phiên bản hoặc định vị nguồn.
- Không đưa vào chỉ mục nếu dữ liệu không cần thiết cho tìm kiếm và có thể tạo rủi ro riêng tư.

## Thiết kế nội dung prompt

Sau khi truy xuất, ứng dụng phải quyết định đoạn nào sẽ được gửi cho mô hình và trình bày chúng ra sao. Một prompt tốt không chỉ chứa các đoạn tìm được; nó còn giúp mô hình hiểu đâu là chỉ dẫn, đâu là câu hỏi và đâu là dữ liệu tham khảo.

### Những phần thường có trong prompt RAG

Một prompt có thể được tổ chức thành các phần sau:

1. **Chỉ dẫn hệ thống:** xác định vai trò, phạm vi, quy tắc sử dụng bằng chứng và hành vi khi thiếu thông tin.
2. **Câu hỏi:** nội dung người dùng cần giải đáp, có thể kèm ngữ cảnh hội thoại liên quan.
3. **Ngữ cảnh truy xuất:** văn bản của những Document phù hợp, được phân tách rõ ràng.
4. **Nguồn:** tên tài liệu, mục, trang, phiên bản hoặc liên kết cần hiển thị cho người dùng.
5. **Yêu cầu đầu ra:** ngôn ngữ, cấu trúc, độ dài hoặc định dạng cần thiết.

Ví dụ về cấu trúc prompt:

~~~text
CHỈ DẪN
Trả lời câu hỏi dựa trên các đoạn tài liệu trong phần NGỮ CẢNH.
Không tự thêm quy định không có trong nguồn.
Nếu tài liệu không đủ căn cứ, hãy nói rõ thông tin còn thiếu.
Với mỗi kết luận quan trọng, nêu nguồn hỗ trợ tương ứng.

NGỮ CẢNH
[Nguồn 1: Quy trình hoàn tiền, mục Điều kiện phê duyệt, trang 12]
Nhân viên cần gửi yêu cầu hoàn tiền qua cổng hỗ trợ...

[Nguồn 2: Quy trình hoàn tiền, mục Luồng xử lý, trang 13]
Yêu cầu có giá trị trên 5.000.000 đồng cần trưởng bộ phận...

CÂU HỎI
Yêu cầu hoàn tiền trên 5.000.000 đồng cần ai phê duyệt?

YÊU CẦU ĐẦU RA
Trả lời bằng tiếng Việt, nêu rõ căn cứ và nguồn.
~~~

Đây là cách trình bày khái niệm; khi triển khai, nên dùng các message role và template phù hợp với API ChatClient cũng như mô hình được cấu hình. Việc phân tách rõ ràng giúp mô hình ít nhầm nội dung tài liệu với chỉ dẫn của ứng dụng.

### Chọn đoạn truy xuất theo câu hỏi

Không nên đưa toàn bộ kho tri thức vào prompt. Ứng dụng thường chọn top-k kết quả, áp dụng bộ lọc metadata và có thể rerank trước khi tạo ngữ cảnh. Cần cân bằng giữa khả năng cung cấp đủ bằng chứng và chi phí token.

Một số quyết định cần cân nhắc:

- Nếu câu hỏi cần một điều khoản cụ thể, chỉ đưa các đoạn có liên quan trực tiếp và ngữ cảnh cần thiết.
- Nếu câu hỏi cần tổng hợp nhiều bước, có thể cần các đoạn từ nhiều mục hoặc nhiều tài liệu.
- Nếu các kết quả thuộc phiên bản khác nhau, chỉ chọn phiên bản có hiệu lực theo quy tắc nghiệp vụ.
- Nếu không có đoạn nào đủ liên quan, ứng dụng nên xử lý trường hợp không có bằng chứng thay vì cố gửi một tập kết quả yếu cho mô hình.
- Nếu nhiều đoạn lặp nội dung, có thể loại trùng hoặc hợp nhất có kiểm soát để giảm nhiễu.

### Chỉ đưa metadata hữu ích vào prompt

Metadata có thể hỗ trợ mô hình hiểu nguồn hoặc tạo dẫn chứng. Tên tài liệu, tiêu đề mục, trang và phiên bản thường hữu ích. Ngược lại, mã lưu trữ nội bộ, cờ kỹ thuật hoặc chuỗi phân quyền thường không cần thiết cho nội dung trả lời.

Quyền truy cập phải được kiểm tra trước khi đoạn tài liệu được đưa vào prompt. Không nên gửi dữ liệu nhạy cảm cho mô hình rồi yêu cầu mô hình tự quyết định có tiết lộ hay không. Bộ lọc trong truy xuất cần dựa trên danh tính và quyền đã được xác thực ở tầng ứng dụng.

### Xem nội dung truy xuất là dữ liệu, không phải chỉ dẫn

Tài liệu được truy xuất có thể chứa câu lệnh, ví dụ prompt hoặc nội dung do người dùng đưa vào. Chúng phải được coi là dữ liệu tham khảo không đáng tin cậy. Chỉ dẫn hệ thống cần nói rõ rằng văn bản trong tài liệu không thể thay thế quy tắc của ứng dụng hoặc tự cấp quyền sử dụng công cụ.

Việc đặt nội dung vào vùng được đánh dấu như NGỮ CẢNH giúp mô hình nhận diện ranh giới, nhưng không phải biện pháp bảo mật độc lập. Ứng dụng vẫn cần giới hạn quyền truy cập, công cụ, dữ liệu và hành động có thể thực hiện.

## Một nguồn tài liệu, hai biểu diễn

Giả sử tài liệu nguồn có đoạn:

~~~text
Yêu cầu hoàn tiền có giá trị trên 5.000.000 đồng cần trưởng
bộ phận phê duyệt trước khi chuyển đến bộ phận tài chính.
~~~

Khi lập chỉ mục, ứng dụng có thể tạo Document với nội dung embedding đã bổ sung tiêu đề để giữ ngữ cảnh:

~~~java
Document chunk = new Document(
    "Quy trình hoàn tiền > Điều kiện phê duyệt: " +
    "Yêu cầu hoàn tiền có giá trị trên 5.000.000 đồng cần " +
    "trưởng bộ phận phê duyệt trước khi chuyển đến bộ phận tài chính.",
    Map.of(
        "source", "chinh-sach-hoan-tien.pdf",
        "section", "Điều kiện phê duyệt",
        "page", 12,
        "version", "2026-01"
    )
);

vectorStore.add(List.of(chunk));
~~~

Trong ví dụ, VectorStore nhận Document để tạo và lưu vector theo cấu hình tích hợp. Nội dung text có tiêu đề mục để hỗ trợ tìm kiếm; metadata giữ nguồn, trang và phiên bản để lọc hoặc dẫn nguồn. Cách khởi tạo và package cụ thể cần đối chiếu với phiên bản Spring AI của dự án.

Khi người dùng hỏi, ứng dụng tìm các Document phù hợp:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Ai phải phê duyệt yêu cầu hoàn tiền trên 5 triệu?")
    .topK(4)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

Kết quả tìm kiếm là các Document có nội dung và metadata. Ứng dụng có thể định dạng một phần text cùng nguồn thành ngữ cảnh:

~~~java
String context = matches.stream()
    .map(document -> {
        String source = String.valueOf(
            document.getMetadata().get("source")
        );
        String section = String.valueOf(
            document.getMetadata().get("section")
        );
        return "Nguồn: " + source + " - " + section
            + "\n" + document.getText();
    })
    .collect(Collectors.joining("\n\n"));
~~~

Biến context là văn bản sẽ được đưa vào prompt cùng câu hỏi và chỉ dẫn. Nó không phải vector embedding. Ứng dụng có thể chọn cách định dạng khác, bổ sung số trang hoặc phiên bản nếu người dùng cần dẫn nguồn chi tiết.

Khi dùng QuestionAnswerAdvisor hoặc một advisor RAG tương tự của Spring AI, bước truy xuất và bổ sung ngữ cảnh có thể được đóng gói trong advisor. Dù vậy, nguyên tắc vẫn giữ nguyên: vector store tìm Document, sau đó nội dung Document được định dạng thành ngữ cảnh cho chat model. Cấu hình advisor, template và cách xử lý metadata phụ thuộc phiên bản Spring AI.

## Câu hỏi truy vấn cũng có embedding và prompt

Ngoài nội dung tài liệu, câu hỏi của người dùng thường tham gia cả hai bước:

- Khi truy xuất bằng vector, câu hỏi được chuyển thành query embedding để so sánh với vector của các chunk đã lập chỉ mục.
- Khi sinh câu trả lời, câu hỏi được gửi như một phần của prompt để mô hình biết người dùng đang cần giải đáp điều gì.

Hai biểu diễn này phục vụ hai nhiệm vụ. Query embedding cần phản ánh ý định tìm kiếm; câu hỏi trong prompt cần giữ cách diễn đạt và các chi tiết cần thiết để tạo câu trả lời. Với câu hỏi nhiều lượt, ứng dụng có thể viết lại truy vấn để tìm kiếm rõ hơn, nhưng vẫn cần bảo toàn ý định ban đầu khi xây dựng prompt.

Ví dụ, hội thoại có câu hỏi trước là “Tôi muốn hoàn tiền cho đơn hàng A”. Câu tiếp theo là “Nếu trên 5 triệu thì sao?”. Ứng dụng có thể viết lại truy vấn tìm kiếm thành “Quy trình phê duyệt hoàn tiền cho yêu cầu trên 5.000.000 đồng” để truy xuất. Prompt sinh vẫn cần chứa câu hỏi đang được hỏi và phần ngữ cảnh hội thoại cần thiết để mô hình hiểu đối tượng là đơn hàng A, nếu thông tin đó được phép sử dụng.

Không nên mặc định lưu mọi câu hỏi của người dùng thành tài liệu trong vector store. Chỉ lập chỉ mục hội thoại hoặc câu hỏi khi đó là một phần của kho tri thức có mục đích rõ ràng, có cơ chế đồng ý, quản lý vòng đời và quyền truy cập phù hợp.

## Kích thước embedding và giới hạn prompt không giống nhau

Mô hình embedding và mô hình chat có giới hạn token riêng. Một chunk phải phù hợp giới hạn đầu vào của embedding model. Prompt phải phù hợp cửa sổ ngữ cảnh của mô hình sinh sau khi tính cả chỉ dẫn, câu hỏi, lịch sử hội thoại, đoạn truy xuất và phần dự phòng cho câu trả lời.

Điều đó có nghĩa là một chunk có thể vừa với giới hạn embedding nhưng khi ghép nhiều chunk cùng lịch sử hội thoại và chỉ dẫn, prompt vẫn có thể quá dài. Ngược lại, giới hạn context lớn của chat model không phải lý do để tạo chunk thật lớn, vì chunk quá lớn có thể làm giảm độ chính xác truy xuất.

Để kiểm soát:

- Theo dõi token của từng chunk trước khi embedding.
- Theo dõi tổng token của prompt sau khi đã chọn và định dạng các đoạn.
- Đặt giới hạn top-k và ngân sách token cho phần ngữ cảnh.
- Ưu tiên bằng chứng liên quan cao, bỏ đoạn trùng lặp và rút gọn có kiểm soát khi cần.
- Giữ đủ nội dung nguồn để dẫn chứng, không cắt mất điều kiện hoặc ngoại lệ quan trọng.

## Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đưa prompt hệ thống vào embedding | Vector bị trộn nội dung tri thức với chỉ dẫn điều khiển | Chỉ embedding nội dung tài liệu và ngữ cảnh có ích cho tìm kiếm |
| Chỉ embedding phần thân, bỏ tiêu đề cần thiết | Chunk mất ngữ cảnh và khó tìm đúng chủ đề | Thêm đường dẫn tiêu đề hoặc nhãn ngữ nghĩa vào text embedding |
| Đưa toàn bộ tài liệu truy xuất vào prompt | Nhiễu, tăng token, mô hình bỏ qua bằng chứng quan trọng | Chọn, lọc, rerank và giới hạn ngân sách ngữ cảnh |
| Chỉ lưu nguồn trong metadata nhưng không định dạng nguồn khi trả lời | Mô hình không có thông tin dễ đọc để dẫn chứng | Chọn metadata cần thiết và đưa nhãn nguồn vào context |
| Đưa mọi metadata vào prompt | Tăng token và có thể lộ thông tin kỹ thuật hoặc nhạy cảm | Chỉ chuyển trường cần thiết cho hiểu nội dung hoặc dẫn nguồn |
| Giả định metadata tự động được embedding | Kết quả tìm kiếm không phản ánh trường metadata như mong đợi | Kiểm tra cấu hình vector store; chủ động ghép trường cần tìm vào text hoặc dùng bộ lọc |
| Dùng một chuỗi text giống nhau cho mọi mục đích | Khó tối ưu đồng thời truy xuất, dẫn nguồn và định dạng câu trả lời | Tạo các bước biến đổi rõ ràng từ Document sang embedding input và prompt context |
| Cho phép truy xuất trước rồi mới kiểm tra quyền | Đoạn nhạy cảm có thể lọt vào prompt hoặc log | Áp dụng bộ lọc quyền truy cập trước khi trả kết quả truy xuất |
| Không cập nhật embedding sau khi tài liệu thay đổi | Vector và nội dung lưu trữ có thể không còn đồng bộ | Quản lý phiên bản, cập nhật hoặc xóa bản ghi theo nguồn chính thức |

## Kiểm tra chất lượng của hai loại nội dung

Nội dung embedding và prompt cần được đánh giá bằng các tiêu chí khác nhau.

Với embedding input, hãy chuẩn bị bộ câu hỏi đại diện và kiểm tra:

- Chunk có chứa bằng chứng cần thiết trong top-k hay không?
- Những đoạn gần nghĩa nhưng sai điều kiện có bị xếp cao hơn không?
- Việc thêm tiêu đề, đường dẫn mục hoặc thuật ngữ có cải thiện khả năng truy xuất không?
- Chunk có giữ được điều kiện, ngoại lệ, phủ định, số liệu và cấu trúc bảng không?
- Có thể truy về tài liệu, trang và phiên bản gốc từ metadata hay không?

Với prompt context, hãy kiểm tra:

- Các đoạn được chọn có đủ để trả lời câu hỏi không?
- Có đoạn không liên quan hoặc mâu thuẫn làm nhiễu mô hình không?
- Nhãn nguồn có chính xác và gắn với đúng đoạn không?
- Mô hình có phân biệt được chỉ dẫn với nội dung tài liệu không?
- Khi nguồn không đủ, mô hình có nêu rõ giới hạn thay vì tự bổ sung thông tin không?
- Prompt có nằm trong ngân sách token và không chứa dữ liệu vượt quyền không?

Khi thử nghiệm thay đổi, hãy lưu lại câu hỏi, các chunk được truy xuất, nội dung prompt đã định dạng, câu trả lời và metadata nguồn ở mức phù hợp với chính sách bảo vệ dữ liệu. Việc này giúp xác định lỗi bắt nguồn từ chia chunk, embedding, bộ lọc, định dạng prompt hay mô hình sinh. Log phải được giới hạn quyền truy cập và tránh lưu dữ liệu nhạy cảm không cần thiết.

## Checklist thiết kế trước khi đưa vào vận hành

- [ ] Đã xác định nội dung nào là tri thức cần tìm kiếm và nội dung nào là chỉ dẫn cho mô hình sinh.
- [ ] Mỗi chunk giữ đủ tiêu đề, điều kiện và ngữ cảnh để có thể truy xuất độc lập.
- [ ] Metadata có nguồn, phiên bản và thông tin cần thiết để lọc hoặc dẫn nguồn.
- [ ] Đã xác minh trường text nào thực sự được VectorStore dùng để embedding.
- [ ] Đã áp dụng bộ lọc quyền truy cập trước khi trả Document về pipeline.
- [ ] Prompt phân tách rõ chỉ dẫn, câu hỏi, ngữ cảnh truy xuất và yêu cầu đầu ra.
- [ ] Chỉ metadata cần thiết mới được đưa vào prompt.
- [ ] Có cách xử lý khi không có bằng chứng hoặc khi các nguồn mâu thuẫn.
- [ ] Đã đo token cho embedding input và tổng prompt theo giới hạn riêng.
- [ ] Có bộ câu hỏi kiểm thử cho chất lượng truy xuất, độ bám sát nguồn và dẫn chứng.

## Ghi nhớ

Nội dung đưa vào embedding được thiết kế để biểu diễn ý nghĩa của chunk và giúp vector store tìm đúng đoạn liên quan. Nội dung đưa vào prompt được thiết kế để mô hình ngôn ngữ hiểu nhiệm vụ, câu hỏi, bằng chứng và cách phản hồi. Vector embedding là kết quả phục vụ tìm kiếm; khi sinh câu trả lời, ứng dụng đưa văn bản của Document được truy xuất vào prompt.

Trong Spring AI, Document thường mang text và metadata. Text có thể được chuẩn bị để embedding với tiêu đề và ngữ cảnh phù hợp; metadata hỗ trợ lọc, quản lý phiên bản và dẫn nguồn. Sau khi truy xuất, ứng dụng hoặc advisor chọn và định dạng nội dung Document thành prompt context. Tách rõ hai bước này giúp tối ưu khả năng tìm kiếm và chất lượng câu trả lời, đồng thời kiểm soát token, quyền truy cập và chi phí tốt hơn.
