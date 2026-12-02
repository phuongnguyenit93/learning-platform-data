# Giới hạn của RAG: có tài liệu liên quan chưa bảo đảm câu trả lời đúng

Retrieval-Augmented Generation (RAG) giúp ứng dụng tìm thông tin trong kho tài liệu rồi đưa phần thông tin đó vào ngữ cảnh để mô hình ngôn ngữ tạo câu trả lời. Với **SPRING_AI_RAG**, Spring AI cung cấp các thành phần để xây dựng pipeline nạp tài liệu, chia nhỏ, tạo embedding, lưu vector, truy xuất và kết hợp ngữ cảnh với mô hình. Cách làm này giúp câu trả lời có cơ sở từ dữ liệu của ứng dụng, nhưng bản thân việc tìm được tài liệu có vẻ phù hợp không chứng minh rằng câu trả lời cuối cùng là đúng.

Điểm cần nhớ là **độ liên quan của kết quả truy xuất và độ đúng của câu trả lời là hai thuộc tính khác nhau**. Một đoạn văn có thể nói về cùng chủ đề nhưng không chứa câu trả lời, áp dụng cho đối tượng khác, đã hết hiệu lực hoặc thiếu điều kiện quan trọng. Mô hình vẫn có thể nối các chi tiết đó thành một câu trả lời trôi chảy nhưng sai.

Sau bài học này, người xây dựng RAG cần nhận biết được giới hạn ở từng công đoạn, đánh giá riêng chất lượng truy xuất và chất lượng sinh câu trả lời, đồng thời thiết kế cách trả lời có căn cứ, dẫn nguồn và từ chối khi thiếu bằng chứng.

## 1. Tài liệu liên quan không đồng nghĩa với bằng chứng đủ

Truy xuất ngữ nghĩa thường tìm những đoạn có ý nghĩa gần với câu hỏi. Embedding biểu diễn văn bản thành vector để hệ thống so sánh mức độ tương đồng. Cơ chế này hữu ích khi câu hỏi và tài liệu dùng từ khác nhau, nhưng nó không thực hiện phép chứng minh rằng nội dung được tìm thấy kéo theo kết luận mà người dùng đang hỏi.

Hãy phân biệt các khái niệm sau:

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Liên quan (relevance) | Đoạn văn có cùng chủ đề hoặc gần về ý nghĩa với câu hỏi không? |
| Đủ bằng chứng (sufficiency) | Đoạn văn có trực tiếp hỗ trợ kết luận cần trả lời không? |
| Đúng phạm vi (scope) | Đoạn văn nói về đúng sản phẩm, người dùng, loại dữ liệu, môi trường và điều kiện được hỏi không? |
| Đáng tin cậy (authority) | Nguồn có được phê duyệt, có nguồn gốc rõ ràng và phù hợp để làm căn cứ không? |
| Còn hiệu lực (validity) | Nội dung có đúng phiên bản và thời điểm áp dụng không? |
| Nhất quán (consistency) | Các đoạn được truy xuất có mâu thuẫn nhau hoặc thiếu điều kiện bổ sung không? |

Ví dụ, câu hỏi “Dữ liệu hồ sơ khách hàng được lưu trong bao lâu?” có thể khiến bộ truy xuất chọn được đoạn “Nhật ký ứng dụng được lưu trong 30 ngày để phục vụ điều tra sự cố”. Hai đoạn có liên hệ về chủ đề lưu trữ dữ liệu và thời hạn, nhưng đoạn được tìm thấy nói về nhật ký ứng dụng, không phải hồ sơ khách hàng. Nếu mô hình trả lời “30 ngày”, câu trả lời đã suy rộng ngoài bằng chứng.

Một câu trả lời phù hợp trong trường hợp này là: “Tài liệu hiện có chỉ nêu thời hạn lưu nhật ký ứng dụng; chưa có căn cứ để xác định thời hạn lưu hồ sơ khách hàng.” Câu trả lời như vậy hữu ích hơn một con số được suy đoán.

## 2. Vì sao RAG có thể trả lời sai dù đã tìm thấy tài liệu?

Một câu trả lời RAG đi qua nhiều công đoạn. Sai lệch ở bất kỳ công đoạn nào cũng có thể ảnh hưởng đến kết quả cuối cùng.

| Công đoạn | Vấn đề thường gặp | Hệ quả |
|---|---|---|
| Nạp và phân tích tài liệu | Bỏ sót trang, lỗi OCR, mất bảng hoặc tiêu đề, đọc sai định dạng | Kho tri thức thiếu hoặc sai nội dung ngay từ đầu |
| Chia nhỏ (chunking) | Cắt rời điều kiện, ngoại lệ, tiêu đề hoặc phần giải thích | Đoạn được truy xuất mất ngữ cảnh cần thiết |
| Embedding và tìm kiếm | Hai nội dung gần nghĩa nhưng khác đối tượng hoặc mục đích | Kết quả có vẻ liên quan nhưng không trả lời câu hỏi |
| Lọc và xếp hạng | Bộ lọc metadata sai, top-k quá nhỏ hoặc thứ tự xếp hạng chưa tốt | Bỏ lỡ tài liệu quan trọng hoặc chọn nhầm tài liệu |
| Ghép ngữ cảnh | Đoạn trùng lặp, mâu thuẫn, bị cắt do giới hạn token | Mô hình nhận được bằng chứng thiếu hoặc khó phân biệt |
| Sinh câu trả lời | Mô hình tự lấp khoảng trống, suy diễn điều kiện hoặc hòa trộn nguồn | Câu trả lời nghe hợp lý nhưng không được tài liệu hỗ trợ |
| Dẫn nguồn | Gắn nhầm đoạn, trang hoặc tài liệu cho một nhận định | Người đọc không thể kiểm chứng, hoặc kiểm chứng ra nội dung khác |

Các lỗi này có thể cộng dồn. Chẳng hạn, tài liệu được nạp đúng nhưng bị chia nhỏ ngay tại câu chứa ngoại lệ; bộ truy xuất lấy phần quy tắc chung; mô hình không nhìn thấy ngoại lệ nên tạo câu trả lời sai. Chỉ kiểm tra câu trả lời cuối cùng sẽ khó xác định nguyên nhân nằm ở bước nào.

### 2.1. Giới hạn của embedding và điểm tương đồng

Điểm tương đồng đo mức gần nhau theo một hàm so sánh vector. Nó không phải xác suất câu trả lời đúng, không phải điểm tin cậy của nguồn và cũng không phải phép kiểm tra sự thật.

Một đoạn có điểm tương đồng cao vẫn có thể:

- Nói về một phiên bản cũ trong khi câu hỏi yêu cầu phiên bản hiện hành.
- Nói về môi trường thử nghiệm trong khi người dùng hỏi môi trường sản xuất.
- Nói về một loại dữ liệu hoặc nhóm người dùng khác.
- Chỉ chứa từ khóa chung mà không chứa mệnh đề cần thiết để trả lời.
- Đưa ra quy tắc chung nhưng bỏ qua ngoại lệ nằm ở đoạn khác.

Vì vậy, không nên diễn giải ngưỡng similarity như “trên 0,8 thì câu trả lời chắc chắn đúng”. Ngưỡng chỉ là một tham số của bộ truy xuất, cần được hiệu chỉnh trên tập câu hỏi và tài liệu thực tế.

### 2.2. Giới hạn của chunking và ngữ cảnh

Một đoạn tài liệu thường được chia nhỏ để embedding và truy xuất hiệu quả. Tuy nhiên, ranh giới chunk có thể làm mất quan hệ giữa các câu. Ví dụ, chunk đầu chứa “Thời hạn mặc định là 30 ngày”, còn chunk kế tiếp mới chứa “Quy định này không áp dụng cho dữ liệu khách hàng thuộc hợp đồng đặc biệt”. Nếu chỉ chunk đầu được đưa vào prompt, mô hình không thể áp dụng ngoại lệ mà nó chưa được cung cấp.

Chunk quá lớn cũng có vấn đề: nhiều nội dung không liên quan chiếm chỗ trong context window, làm tăng chi phí và khiến mô hình khó tập trung. Chunk quá nhỏ có thể tách rời định nghĩa, điều kiện, bảng biểu hoặc tham chiếu. Kích thước chunk và overlap cần được chọn theo cấu trúc tài liệu, sau đó kiểm tra bằng các câu hỏi đại diện.

### 2.3. Giới hạn của mô hình sinh

Mô hình ngôn ngữ được tối ưu để tạo văn bản mạch lạc. Khi ngữ cảnh không có câu trả lời đầy đủ, mô hình có thể dùng kiến thức đã học, mẫu ngôn ngữ hoặc suy luận để lấp chỗ trống. Câu trả lời vẫn có thể tự tin và trôi chảy.

Prompt như “chỉ sử dụng tài liệu được cung cấp” giúp định hướng hành vi, nhưng không bảo đảm mô hình luôn tuân thủ. Nếu cần mức tin cậy cao, phải kết hợp hướng dẫn prompt với kiểm tra bằng chứng, xác thực trích dẫn, quy tắc từ chối và đánh giá thực nghiệm.

## 3. Ví dụ: kết quả tìm kiếm đúng chủ đề nhưng sai đối tượng

Giả sử kho tri thức của ứng dụng có đoạn sau:

```text
Nguồn: Quy trình vận hành hệ thống
Mục: Lưu trữ nhật ký
Nội dung: Nhật ký ứng dụng được lưu trong 30 ngày để phục vụ điều tra sự cố.
```

Người dùng hỏi: “Hồ sơ khách hàng được lưu trong bao lâu?”

Bộ truy xuất chọn đoạn trên vì có các khái niệm gần với câu hỏi như dữ liệu, lưu trữ và thời hạn. Tuy nhiên, tài liệu không nêu thời hạn lưu hồ sơ khách hàng. Nếu mô hình trả lời “Hồ sơ khách hàng được lưu trong 30 ngày” thì nó đã chuyển quy tắc của nhật ký ứng dụng sang một loại dữ liệu khác.

Có thể xử lý tình huống theo trình tự:

1. Kiểm tra metadata của đoạn: nguồn, mục, loại tài liệu, phiên bản và phạm vi áp dụng.
2. So sánh đối tượng trong câu hỏi với đối tượng trong bằng chứng: “hồ sơ khách hàng” khác “nhật ký ứng dụng”.
3. Xác định không có đoạn nào hỗ trợ trực tiếp cho thời hạn được hỏi.
4. Trả lời rằng chưa đủ thông tin và nêu rõ tài liệu hiện tìm thấy chỉ nói về nhật ký ứng dụng.
5. Nếu phù hợp, yêu cầu người dùng cung cấp phạm vi hoặc tìm kiếm thêm trong nguồn quy định về hồ sơ khách hàng.

Ví dụ này cho thấy một kết quả truy xuất có thể hữu ích để định hướng tìm kiếm tiếp theo nhưng chưa đủ điều kiện để trở thành câu trả lời.

## 4. Đánh giá riêng chất lượng truy xuất và chất lượng câu trả lời

Không nên dùng một chỉ số duy nhất để kết luận hệ thống RAG hoạt động tốt. Cần đánh giá ít nhất hai lớp: bộ truy xuất có tìm được bằng chứng phù hợp hay không, và mô hình có sử dụng bằng chứng đó đúng cách hay không.

| Lớp đánh giá | Chỉ số hoặc tiêu chí | Ý nghĩa |
|---|---|---|
| Truy xuất | Recall@k | Trong top-k kết quả có tìm thấy các tài liệu/đoạn cần thiết hay không |
| Truy xuất | Precision@k | Tỷ lệ kết quả trong top-k thực sự liên quan |
| Truy xuất | MRR hoặc nDCG | Kết quả quan trọng có xuất hiện ở vị trí đủ cao hay không |
| Sinh câu trả lời | Correctness | Câu trả lời có đúng theo nguồn chuẩn hoặc người đánh giá hay không |
| Sinh câu trả lời | Faithfulness/groundedness | Các nhận định có được ngữ cảnh truy xuất hỗ trợ hay không |
| Sinh câu trả lời | Completeness | Câu trả lời có bỏ sót điều kiện, ngoại lệ hoặc phần quan trọng không |
| Dẫn nguồn | Citation accuracy | Trích dẫn có trỏ đúng tài liệu và thực sự hỗ trợ nhận định đi kèm không |
| Từ chối | Abstention quality | Hệ thống có nhận ra trường hợp thiếu bằng chứng và từ chối đúng lúc không |

Recall@k cao không đồng nghĩa câu trả lời đúng: hệ thống có thể tìm thấy đoạn cần thiết nhưng mô hình vẫn diễn giải sai. Ngược lại, câu trả lời đúng trong một vài ví dụ không chứng minh bộ truy xuất ổn định; mô hình có thể đã đoán đúng nhờ kiến thức nền.

### 4.1. Xây dựng tập đánh giá

Tập đánh giá nên có câu hỏi thực tế và đáp án chuẩn được người có hiểu biết về miền nghiệp vụ xác nhận. Với mỗi câu hỏi, lưu lại nguồn hoặc đoạn bằng chứng được chấp nhận, điều kiện áp dụng và trường hợp hệ thống cần từ chối.

Đưa vào tập kiểm thử nhiều dạng tình huống:

- Có một đoạn trả lời trực tiếp và còn hiệu lực.
- Có nhiều đoạn liên quan nhưng không đoạn nào trả lời trực tiếp.
- Có tài liệu cũ và tài liệu mới mâu thuẫn nhau.
- Câu trả lời nằm trong bảng, danh sách, tiêu đề hoặc nhiều đoạn liên tiếp.
- Câu hỏi thiếu đối tượng, thời điểm hoặc phạm vi áp dụng.
- Câu hỏi dùng từ đồng nghĩa, viết tắt, lỗi chính tả hoặc ngôn ngữ khác với tài liệu.
- Người dùng không có quyền đọc một số tài liệu trong kho.

Đánh giá cả kết quả truy xuất lẫn câu trả lời cuối cùng. Khi câu trả lời sai, ghi nhận lỗi thuộc bước nạp, chia nhỏ, truy xuất, ghép ngữ cảnh, sinh câu trả lời hay dẫn nguồn. Cách phân loại này giúp chọn đúng biện pháp sửa chữa thay vì chỉ tăng top-k hoặc đổi prompt.

## 5. Thiết kế pipeline để giảm câu trả lời thiếu căn cứ

### 5.1. Quản lý nguồn và metadata

Mỗi tài liệu nên có định danh và metadata đủ để kiểm tra nguồn gốc, ví dụ:

- Mã tài liệu, tên nguồn và đường dẫn hoặc vị trí gốc.
- Phiên bản, ngày ban hành, ngày hiệu lực và trạng thái còn hiệu lực.
- Chương, mục, trang hoặc vị trí của đoạn trích.
- Loại tài liệu, sản phẩm, môi trường và phạm vi nghiệp vụ áp dụng.
- Phạm vi người dùng hoặc quyền truy cập được phép.

Metadata giúp hệ thống lọc theo phạm vi và giải thích vì sao một đoạn được chọn. Nếu tài liệu thay đổi, cần có quy trình cập nhật hoặc loại bỏ embedding cũ để kết quả truy xuất không trộn lẫn các phiên bản.

### 5.2. Chia nhỏ có giữ ngữ nghĩa

Khi chia tài liệu, cố gắng giữ tiêu đề, định nghĩa, điều kiện và ngoại lệ cùng với nội dung mà chúng bổ nghĩa. Với bảng, cần giữ tên cột và đơn vị đo; với quy trình, cần giữ quan hệ giữa bước và điều kiện. Overlap có thể giúp giảm mất mạch ở ranh giới chunk, nhưng không thay thế việc phân tích cấu trúc tài liệu.

Kiểm tra trực tiếp các chunk sau khi nạp. Nếu người đọc không hiểu đoạn đó đang nói về đối tượng nào hoặc điều kiện nào, mô hình cũng có thể gặp khó khăn tương tự.

### 5.3. Truy xuất theo nhiều tín hiệu

Tùy loại dữ liệu, có thể kết hợp tìm kiếm vector với tìm kiếm từ khóa (hybrid search), lọc metadata và reranking. Tìm kiếm từ khóa hữu ích với mã lỗi, tên API, số hiệu chính sách hoặc thuật ngữ chính xác; tìm kiếm vector hữu ích với câu hỏi diễn đạt khác từ trong tài liệu.

Reranker có thể sắp xếp lại các ứng viên dựa trên mức phù hợp với truy vấn. Dù vậy, reranker cũng không xác nhận nguồn có hiệu lực hay chứng minh nội dung kéo theo câu trả lời. Bộ lọc theo phiên bản, tenant, quyền truy cập và phạm vi nghiệp vụ vẫn cần được áp dụng đúng.

### 5.4. Ghép ngữ cảnh có kiểm soát

Trước khi gửi cho mô hình:

- Loại bỏ đoạn trùng lặp và ưu tiên các đoạn bổ sung thông tin cho nhau.
- Giữ thông tin nguồn và vị trí trích dẫn cùng mỗi đoạn.
- Nhận diện các đoạn mâu thuẫn; áp dụng quy tắc chọn nguồn có thẩm quyền và còn hiệu lực, hoặc nêu rõ mâu thuẫn khi chưa thể phân giải.
- Giới hạn số token theo ngân sách, nhưng không cắt mất điều kiện hay ngoại lệ cần thiết.
- Không đưa tài liệu vượt quyền của người dùng vào ngữ cảnh.

Không nên tăng top-k một cách máy móc. Nhiều đoạn hơn có thể tăng khả năng tìm thấy bằng chứng, nhưng cũng có thể đưa thêm nội dung nhiễu, mâu thuẫn và chi phí token.

### 5.5. Hướng dẫn mô hình và kiểm tra đầu ra

Prompt nên quy định rõ rằng mô hình chỉ được đưa ra nhận định thực tế khi ngữ cảnh hỗ trợ nhận định đó; cần dẫn nguồn cho các thông tin quan trọng; phải nói rõ khi thiếu căn cứ; và không được tự tạo tên tài liệu, số trang hay trích dẫn.

Có thể yêu cầu đầu ra theo cấu trúc gồm câu trả lời, bằng chứng, nguồn và trạng thái đủ/thiếu bằng chứng. Sau khi sinh, ứng dụng nên kiểm tra các mã nguồn được trích dẫn có tồn tại trong tập tài liệu đã truy xuất hay không. Với nghiệp vụ quan trọng, cần thêm bước kiểm tra xem từng nhận định có thực sự được đoạn dẫn nguồn hỗ trợ hay không.

Một lời nhắc tốt làm giảm rủi ro nhưng không thay thế kiểm thử. Bộ xác thực cũng cần được đánh giá vì một bộ kiểm tra tự động có thể bỏ sót lỗi ngữ nghĩa hoặc xác nhận nhầm một trích dẫn chỉ vì nó tồn tại.

## 6. Áp dụng trong ứng dụng Spring AI

Spring AI cung cấp các abstraction để kết nối mô hình embedding và vector store. Ở tầng truy xuất, ứng dụng có thể tạo yêu cầu tìm kiếm và nhận về các đối tượng tài liệu cùng metadata. Ví dụ minh họa dưới đây tập trung vào việc quan sát kết quả truy xuất trước khi quyết định đưa chúng vào prompt:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);

for (Document document : candidates) {
    Map<String, Object> metadata = document.getMetadata();

    // Kiểm tra nguồn, phiên bản và phạm vi trước khi dùng làm bằng chứng.
    Object source = metadata.get("source");
    Object version = metadata.get("version");
    Object section = metadata.get("section");

    // Ghi nhận định danh và điểm truy xuất theo cơ chế quan sát của ứng dụng.
}
```

Đây là ví dụ minh họa cho bước tìm kiếm; `topK` và `similarityThreshold` chỉ là giá trị khởi đầu, cần hiệu chỉnh theo dữ liệu và tập đánh giá. Kết quả `similaritySearch` là các ứng viên được truy xuất. Ứng dụng vẫn cần kiểm tra metadata, quyền truy cập, thời hạn hiệu lực, tính đầy đủ và khả năng hỗ trợ câu trả lời trước khi gửi chúng cho mô hình.

Trong một ứng dụng thực tế, có thể tổ chức các bước xử lý thành các thành phần riêng:

1. **Ingestion:** đọc tài liệu, chuẩn hóa nội dung, chia chunk và gắn metadata.
2. **Indexing:** tạo embedding và ghi tài liệu vào `VectorStore`.
3. **Retrieval:** tạo truy vấn, áp dụng bộ lọc, tìm kiếm và xếp hạng ứng viên.
4. **Evidence validation:** kiểm tra quyền, nguồn, phiên bản, phạm vi và mâu thuẫn.
5. **Context assembly:** chọn các đoạn đủ liên quan, giữ thông tin trích dẫn và giới hạn token.
6. **Generation:** yêu cầu mô hình trả lời theo bằng chứng và thể hiện rõ khi chưa đủ thông tin.
7. **Answer validation:** kiểm tra nguồn trích dẫn và các quy tắc đầu ra trước khi trả kết quả.

Với trường hợp đơn giản, các advisor RAG có sẵn của Spring AI có thể giúp kết nối truy xuất với lời gọi mô hình. Khi cần quy tắc riêng về phiên bản tài liệu, quyền truy cập, xử lý mâu thuẫn hoặc xác thực trích dẫn, nên tổ chức các bước đó thành logic ứng dụng có thể quan sát và kiểm thử. Tên lớp và cách cấu hình cụ thể cần đối chiếu với phiên bản Spring AI mà dự án đang sử dụng.

## 7. Quan sát pipeline và tối ưu chi phí

Để tìm nguyên nhân khi câu trả lời sai, mỗi lần chạy RAG nên có dấu vết đủ để tái hiện: câu hỏi sau chuẩn hóa, bộ lọc đã áp dụng, định danh các chunk ứng viên, điểm xếp hạng, các chunk được chọn, phiên bản prompt và mô hình, số token, thời gian từng bước, nguồn được trích dẫn và kết quả cuối cùng.

Khi ghi log, cần cân nhắc dữ liệu nhạy cảm trong câu hỏi và nội dung tài liệu. Ưu tiên định danh, metadata và số liệu cần cho chẩn đoán; giới hạn quyền truy cập và thời gian lưu log theo chính sách dữ liệu của ứng dụng.

Một số cách tối ưu chi phí mà vẫn giữ chất lượng:

- Đo chất lượng theo tập đánh giá trước và sau khi thay đổi top-k, ngưỡng similarity hoặc chunk size.
- Chỉ dùng reranker hoặc bước kiểm tra bổ sung cho các truy vấn cần thiết.
- Loại bỏ chunk trùng lặp và giới hạn ngữ cảnh theo mức cần thiết.
- Cache kết quả embedding hoặc truy xuất khi dữ liệu và quyền truy cập cho phép.
- Theo dõi token đầu vào, token đầu ra, độ trễ và tỷ lệ phải truy xuất lại.
- Đánh giá tác động của mỗi tối ưu lên recall, groundedness, correctness và khả năng từ chối.

Giảm số đoạn hoặc token có thể giảm chi phí nhưng cũng có thể làm mất bằng chứng. Tăng số đoạn có thể cải thiện recall nhưng gây nhiễu. Mọi điều chỉnh cần được kiểm tra trên cùng một tập đánh giá để thấy rõ sự đánh đổi.

## 8. Cách quyết định có nên trả lời

Trước khi trả lời, pipeline nên xác định:

1. Câu hỏi đã rõ đối tượng, phạm vi và thời điểm chưa?
2. Các nguồn được chọn có đúng quyền truy cập, đáng tin cậy và còn hiệu lực không?
3. Có đoạn nào hỗ trợ trực tiếp cho từng nhận định chính không?
4. Các điều kiện, ngoại lệ và nguồn mâu thuẫn đã được xử lý chưa?
5. Trích dẫn có trỏ đến đúng tài liệu và đúng vị trí không?

Nếu thiếu bằng chứng, hệ thống nên nói rõ phần nào chưa xác định được, nêu giới hạn của tài liệu đã tìm thấy và hỏi thêm thông tin khi cần. Nếu các nguồn mâu thuẫn mà không có quy tắc phân giải đáng tin cậy, nên trình bày sự mâu thuẫn hoặc chuyển sang bước xác minh thay vì tự chọn một kết luận.

RAG làm cho câu trả lời có cơ hội dựa trên tài liệu của ứng dụng. Mức độ đáng tin cậy cuối cùng vẫn phụ thuộc vào chất lượng dữ liệu, cách truy xuất, cách ghép ngữ cảnh, hành vi của mô hình và cơ chế kiểm chứng. Vì vậy, một hệ thống RAG tốt phải biết cả khi nào có đủ bằng chứng để trả lời và khi nào cần dừng lại vì tài liệu liên quan chưa đủ để kết luận.
