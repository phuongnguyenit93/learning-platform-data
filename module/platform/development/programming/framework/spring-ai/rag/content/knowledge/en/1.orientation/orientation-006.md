# Khi nào RAG phù hợp và khi nào truy vấn dữ liệu có cấu trúc hiệu quả hơn

Trong một ứng dụng dùng mô hình ngôn ngữ lớn (LLM), câu hỏi thường gặp là nên tìm thông tin bằng Retrieval-Augmented Generation (RAG) hay truy vấn trực tiếp cơ sở dữ liệu và API nghiệp vụ. Chọn đúng cách giúp câu trả lời có căn cứ, cập nhật, dễ kiểm soát và có chi phí hợp lý. Chọn sai có thể khiến hệ thống tìm kiếm chậm, trả lời thiếu chính xác hoặc dùng LLM cho những phép tính mà cơ sở dữ liệu vốn làm tốt hơn.

Trong phạm vi **SPRING_AI_RAG**, ta xây dựng ứng dụng RAG bằng Spring AI: nạp và chia nhỏ tài liệu, tạo embedding, lưu vector, truy xuất các đoạn liên quan rồi bổ sung chúng vào ngữ cảnh của LLM. Quy trình này đặc biệt hữu ích khi tri thức nằm trong tài liệu và người dùng diễn đạt câu hỏi theo nhiều cách. Tuy nhiên, RAG chỉ là một cách cung cấp ngữ cảnh. Với dữ liệu có cấu trúc, truy vấn SQL hoặc gọi API nghiệp vụ thường là con đường trực tiếp và đáng tin cậy hơn.

## 1. Phân biệt hai cách lấy dữ liệu

### RAG: tìm những đoạn nội dung có liên quan về ngữ nghĩa

RAG thường bắt đầu từ một tập tài liệu như quy định, hướng dẫn, hợp đồng, tài liệu kỹ thuật, biên bản hoặc bài viết nội bộ. Ở giai đoạn chuẩn bị dữ liệu, ứng dụng đọc tài liệu, chuẩn hóa nội dung, chia thành các đoạn (chunk), tạo vector embedding và lưu vector cùng metadata vào vector store.

Khi có câu hỏi, ứng dụng biến câu hỏi thành embedding, tìm các đoạn gần nghĩa, áp dụng bộ lọc metadata và chọn những đoạn phù hợp. Các đoạn được truy xuất trở thành ngữ cảnh để LLM soạn câu trả lời. Có thể hình dung luồng xử lý như sau:

```mermaid
flowchart TD
    A[Kho tài liệu] --> B[Đọc và chuẩn hóa]
    B --> C[Chia chunk và gắn metadata]
    C --> D[Tạo embedding]
    D --> E[(Vector store)]
    Q[Câu hỏi người dùng] --> QE[Tạo embedding câu hỏi]
    QE --> R[Truy xuất và lọc kết quả]
    E --> R
    R --> X[Đưa ngữ cảnh vào prompt]
    Q --> X
    X --> L[LLM tạo câu trả lời]
    L --> O[Câu trả lời và nguồn tham chiếu]
```

RAG không tìm kiếm một bản ghi theo khóa chính và cũng không tự bảo đảm rằng nội dung được tìm thấy là mới nhất. Nó tìm các đoạn có mức liên quan theo cách biểu diễn ngữ nghĩa, sau đó dựa vào LLM để tổng hợp. Chất lượng phụ thuộc vào tài liệu nguồn, cách chia chunk, embedding, chiến lược truy xuất, metadata, prompt và khả năng tuân thủ nguồn của mô hình.

### Truy vấn dữ liệu có cấu trúc: lấy giá trị chính xác theo điều kiện

Dữ liệu có cấu trúc thường được tổ chức thành bảng, cột, quan hệ, khóa và kiểu dữ liệu rõ ràng. Ví dụ: đơn hàng, khách hàng, tồn kho, giao dịch, điểm số, trạng thái xử lý hoặc số liệu đo lường. Ứng dụng có thể dùng SQL, repository, dịch vụ miền hoặc API để lọc, nối bảng, sắp xếp, phân trang và tính toán.

Ví dụ, câu hỏi “Có bao nhiêu đơn hàng chưa giao trong tháng này?” cần một phép đếm trên dữ liệu đơn hàng. Truy vấn có điều kiện rõ ràng sẽ phù hợp hơn việc nhúng mô tả đơn hàng thành vector rồi tìm các đoạn gần nghĩa:

```sql
SELECT COUNT(*) AS pending_orders
FROM orders
WHERE status IN ('CONFIRMED', 'PROCESSING')
  AND created_at >= :month_start
  AND created_at < :next_month_start;
```

Ứng dụng có thể đưa kết quả `pending_orders` vào câu trả lời bằng ngôn ngữ tự nhiên. LLM có thể giải thích kết quả, nhưng phép đếm phải do cơ sở dữ liệu thực hiện. Cách này giữ được ý nghĩa của kiểu dữ liệu, điều kiện lọc, quyền truy cập và quy tắc nghiệp vụ.

## 2. Khi nào nên chọn RAG?

RAG phù hợp khi câu hỏi cần hiểu hoặc tổng hợp nội dung từ tài liệu, đặc biệt khi người dùng không biết chính xác tên trường, mã bản ghi hay từ khóa đã dùng trong tài liệu.

- **Tri thức chủ yếu nằm trong văn bản:** chính sách, quy trình, tài liệu hướng dẫn, đặc tả kỹ thuật, câu hỏi thường gặp, hợp đồng hoặc báo cáo.
- **Cách hỏi linh hoạt:** người dùng có thể hỏi “Tôi cần làm gì khi tài khoản bị khóa?” dù tài liệu dùng tiêu đề “Quy trình khôi phục quyền truy cập”. Tìm kiếm ngữ nghĩa có thể nối hai cách diễn đạt này.
- **Câu trả lời cần tổng hợp nhiều nguồn:** cần đối chiếu các mục trong nhiều tài liệu, giải thích một quy trình hoặc tóm tắt các điểm liên quan.
- **Cần đưa bằng chứng vào câu trả lời:** hệ thống có thể trả về đoạn trích, tên tài liệu, phiên bản, trang hoặc liên kết để người đọc kiểm chứng.
- **Dữ liệu không có mô hình quan hệ ổn định:** nội dung thay đổi định dạng, có cấu trúc bán phần hoặc được lưu trong nhiều loại tệp.

Ví dụ, nhân viên hỏi: “Nếu làm mất thiết bị xác thực khi đang đi công tác thì cần xử lý thế nào?”. Câu trả lời có thể cần kết hợp quy trình báo mất thiết bị, chính sách xác thực và hướng dẫn liên hệ bộ phận hỗ trợ. Đây là nhiệm vụ tìm và tổng hợp nội dung, phù hợp với RAG nếu kho tài liệu đã được cập nhật và người dùng có quyền đọc các nguồn đó.

RAG cũng có ích khi muốn xây dựng giao diện hỏi đáp trên một kho tri thức lớn mà không phải thiết kế trước một truy vấn riêng cho mọi cách diễn đạt. Dù vậy, cần giữ nguồn và metadata đi cùng mỗi chunk để hệ thống có thể lọc theo phạm vi, phiên bản, đơn vị sở hữu hoặc mức phân loại dữ liệu.

## 3. Khi nào truy vấn dữ liệu có cấu trúc hiệu quả hơn?

Hãy ưu tiên truy vấn SQL, repository hoặc API nghiệp vụ khi câu hỏi yêu cầu giá trị chính xác từ dữ liệu có schema và quy tắc rõ ràng.

- **Tra cứu một thực thể xác định:** tìm đơn hàng theo mã, hồ sơ theo ID, hoặc trạng thái của một yêu cầu.
- **Lọc và phân trang:** lấy các bản ghi thỏa điều kiện ngày, trạng thái, khu vực hoặc người phụ trách.
- **Tính toán và tổng hợp:** đếm, cộng, tính trung bình, nhóm theo tháng, so sánh tỷ lệ hoặc xếp hạng.
- **Cần dữ liệu hiện thời:** số dư, giá, tồn kho, trạng thái giao dịch hoặc lịch hẹn cần phản ánh trạng thái mới nhất tại thời điểm truy vấn.
- **Cần bảo đảm tính nhất quán nghiệp vụ:** kiểm tra quyền sở hữu, trạng thái chuyển tiếp, giới hạn giao dịch hoặc điều kiện trước khi thực hiện một thao tác.
- **Cần kiểm soát chính xác điều kiện:** “từ ngày A đến trước ngày B”, “số lượng lớn hơn 10” hoặc “trạng thái bằng APPROVED” có ngữ nghĩa rõ ràng trong truy vấn.

Ví dụ, câu hỏi “Sản phẩm A còn bao nhiêu chiếc trong kho Hà Nội?” nên được xử lý bằng truy vấn tồn kho hoặc API của hệ thống quản lý kho. Một vector store có thể chứa mô tả sản phẩm, nhưng không nên là nguồn quyết định số lượng tồn hiện tại.

Tương tự, nếu người dùng yêu cầu “liệt kê 20 hóa đơn quá hạn có số tiền lớn nhất”, cơ sở dữ liệu nên lọc, sắp xếp và giới hạn kết quả. LLM chỉ cần chuyển kết quả thành phần giải thích dễ đọc nếu cần.

## 4. Bảng so sánh để chọn phương pháp

| Tiêu chí | RAG | Truy vấn dữ liệu có cấu trúc |
|---|---|---|
| Nguồn phù hợp | Tài liệu, văn bản, nội dung bán cấu trúc | Bảng, quan hệ, API và dữ liệu theo schema |
| Cách tìm | Tương đồng ngữ nghĩa, từ khóa, bộ lọc metadata | Điều kiện, phép nối, khóa, chỉ mục và biểu thức truy vấn |
| Câu hỏi điển hình | “Quy trình xử lý sự cố gồm những bước nào?” | “Có bao nhiêu sự cố đang mở?” |
| Độ chính xác mong đợi | Phụ thuộc chất lượng truy xuất và tổng hợp | Có thể xác định rõ theo logic truy vấn và dữ liệu nguồn |
| Dữ liệu mới | Phụ thuộc đồng bộ, lập chỉ mục lại hoặc cập nhật vector | Có thể đọc trạng thái hiện tại từ nguồn giao dịch |
| Tính toán số liệu | Không phải thế mạnh; dễ bỏ sót hoặc suy diễn | Phù hợp với phép tính, tổng hợp và sắp xếp |
| Bằng chứng | Đoạn tài liệu và metadata nguồn | Bản ghi, mã định danh, kết quả truy vấn và thời điểm đọc |
| Chi phí chính | Embedding, lưu vector, truy xuất và token LLM | Truy vấn, chỉ mục, tài nguyên cơ sở dữ liệu và xử lý nghiệp vụ |

Không có một phương pháp thắng trong mọi trường hợp. Tiêu chí quan trọng nhất là bản chất của thông tin cần trả lời: nội dung cần diễn giải hay giá trị cần tính và xác nhận.

## 5. Kết hợp RAG và truy vấn có cấu trúc

Nhiều ứng dụng thực tế cần cả hai. Ví dụ, trợ lý hỗ trợ bán hàng có thể phải tra cứu tồn kho và giá hiện tại, đồng thời giải thích chính sách đổi trả. API sản phẩm cung cấp giá và số lượng; RAG tìm nội dung chính sách; LLM kết hợp hai nguồn thành một câu trả lời.

```mermaid
flowchart TD
    U[Câu hỏi] --> I[Phân tích ý định và thực thể]
    I --> D{Loại thông tin cần lấy?}
    D -->|Số liệu hoặc trạng thái| S[SQL hoặc API nghiệp vụ]
    D -->|Nội dung tài liệu| R[RAG: truy xuất tài liệu]
    D -->|Cần cả hai| H[Chạy truy vấn và RAG]
    S --> C[Kiểm tra quyền và chuẩn hóa kết quả]
    R --> C
    H --> C
    C --> G[LLM tổng hợp theo ngữ cảnh]
    G --> A[Câu trả lời kèm nguồn]
```

Một cách triển khai dễ kiểm soát là xác định trước các nhóm ý định và công cụ được phép gọi:

1. Câu hỏi về chính sách, hướng dẫn hoặc giải thích tài liệu được chuyển tới pipeline RAG.
2. Câu hỏi về số lượng, trạng thái, thời gian hoặc bản ghi cụ thể được chuyển tới các truy vấn đã định nghĩa hoặc API nghiệp vụ.
3. Câu hỏi cần cả giải thích và số liệu gọi cả hai nguồn, sau đó gắn nhãn rõ nguồn của từng phần dữ liệu.
4. Nếu không xác định được ý định hoặc không có nguồn đủ tin cậy, hệ thống hỏi lại hoặc nói rõ chưa có dữ liệu phù hợp.

Trong ứng dụng Spring AI, có thể tổ chức các thành phần theo trách nhiệm: `ChatClient` điều phối tương tác với mô hình; `EmbeddingModel` tạo vector; `VectorStore` lưu và tìm tài liệu; các reader và splitter chuẩn bị tài liệu; còn repository hoặc service Spring quản lý truy vấn dữ liệu nghiệp vụ. Một advisor hoặc thành phần điều phối truy xuất có thể bổ sung kết quả RAG vào yêu cầu gửi tới mô hình. Truy vấn nghiệp vụ nên đi qua service có hợp đồng rõ ràng và kiểm tra quyền trước khi trả kết quả.

Không nên để mô hình tự do tạo và thực thi mọi câu SQL trên cơ sở dữ liệu thật. Nếu dùng mô hình để chuyển câu hỏi thành truy vấn, cần giới hạn schema và thao tác được phép, kiểm tra cú pháp và tham số, áp dụng quyền theo người dùng, giới hạn thời gian và số dòng, đồng thời ghi nhận truy vấn để kiểm tra. Với nghiệp vụ quan trọng, các truy vấn mẫu hoặc API có kiểu dữ liệu rõ ràng thường dễ kiểm soát hơn.

## 6. Ví dụ chọn phương pháp theo câu hỏi

| Câu hỏi | Phương pháp phù hợp | Lý do |
|---|---|---|
| “Chính sách hoàn tiền áp dụng trong trường hợp nào?” | RAG | Cần tìm và diễn giải điều khoản trong tài liệu |
| “Đơn hàng DH1024 đang ở trạng thái nào?” | API hoặc SQL | Tra cứu một bản ghi theo mã xác định |
| “Tổng doanh thu theo tháng trong quý vừa rồi là bao nhiêu?” | SQL hoặc dịch vụ phân tích | Cần lọc thời gian và tổng hợp số liệu |
| “So sánh quy trình xử lý sự cố giữa hai phiên bản hướng dẫn” | RAG | Cần tìm và đối chiếu nội dung ở nhiều tài liệu |
| “Tôi có thể đổi sản phẩm này không và đơn hàng đã giao chưa?” | Kết hợp | Chính sách đổi trả nằm trong tài liệu; trạng thái giao hàng nằm trong hệ thống đơn hàng |
| “Vì sao số lượng tồn kho vừa giảm?” | Kết hợp, có thể cần truy vết nghiệp vụ | API cung cấp số liệu và lịch sử biến động; tài liệu giải thích quy tắc nếu cần |

Một câu hỏi có thể chứa nhiều ý định. Ví dụ “Tôi có được hoàn tiền cho đơn này không?” cần kiểm tra chính sách bằng RAG, nhưng cũng cần tra trạng thái, thời điểm giao hàng và lịch sử thanh toán của chính đơn hàng bằng API. Câu trả lời cuối cùng chỉ nên đưa ra kết luận khi đã có đủ dữ kiện cần thiết.

## 7. Những yếu tố cần kiểm tra trước khi quyết định

### Chất lượng và độ mới của nguồn

Với RAG, hãy xác định ai sở hữu tài liệu, tài liệu nào còn hiệu lực, cách nhận biết phiên bản và cách loại bỏ nội dung đã hết hạn. Đồng bộ tài liệu mới mà không xử lý phiên bản cũ có thể khiến hệ thống truy xuất hai quy định mâu thuẫn. Với dữ liệu có cấu trúc, hãy xác định nguồn dữ liệu chính thức, độ trễ đọc và thời điểm mà kết quả được xem là hợp lệ.

### Quyền truy cập và bảo vệ dữ liệu

Quyền phải được áp dụng trước khi dữ liệu đi vào ngữ cảnh của mô hình. Với RAG, metadata có thể hỗ trợ lọc theo tenant, nhóm, tài liệu hoặc phân loại; tuy nhiên bộ lọc cần được tạo từ danh tính và quyền đã xác thực ở phía máy chủ. Không để người dùng tự gửi điều kiện lọc tùy ý rồi coi đó là kiểm soát truy cập. Với SQL và API, service phải kiểm tra quyền trên từng tài nguyên và từng hành động. Không dùng kết quả RAG để vượt qua quyền truy cập của nguồn gốc.

### Khả năng dẫn nguồn và kiểm chứng

Khi trả lời từ RAG, giữ lại định danh tài liệu, phiên bản, tiêu đề và vị trí đoạn trích để có thể dẫn nguồn. Khi trả lời từ truy vấn nghiệp vụ, có thể ghi nhận tên hệ thống nguồn, thời điểm truy vấn và phạm vi dữ liệu. LLM nên phân biệt dữ kiện được truy xuất với phần giải thích được suy luận; nếu không có bằng chứng đủ mạnh, cần nói rõ giới hạn thay vì tự bổ sung chi tiết.

### Độ trễ và chi phí

RAG thường có các bước embedding câu hỏi, truy xuất, có thể rerank, rồi gọi LLM với các chunk được chọn. Chunk quá dài làm tăng token; chunk quá ngắn có thể mất ngữ cảnh. Truy vấn cấu trúc có thể nhanh và rẻ hơn cho dữ liệu định lượng, nhưng truy vấn thiếu chỉ mục hoặc không giới hạn kết quả cũng có thể gây tải lớn. Hãy đo độ trễ đầu cuối, số token, chi phí embedding và LLM, thời gian truy vấn, cũng như tỷ lệ yêu cầu phải hỏi lại.

### Khả năng quan sát và đánh giá

Với pipeline RAG, ghi nhận các bước nạp tài liệu, số chunk, lỗi embedding, thời gian truy xuất, ID nguồn được chọn, điểm liên quan và kết quả tạo câu trả lời. Tránh ghi nội dung nhạy cảm nguyên văn vào log nếu không cần thiết. Đánh giá riêng chất lượng truy xuất (có tìm đúng nguồn không) và chất lượng câu trả lời (có bám nguồn, đầy đủ, đúng và có dẫn chứng không).

Với truy vấn cấu trúc, theo dõi loại truy vấn, thời gian thực thi, số dòng trả về, lỗi và nguồn dữ liệu. Xây dựng bộ câu hỏi kiểm thử gồm câu hỏi định lượng, câu hỏi tài liệu và câu hỏi kết hợp để xác nhận bộ định tuyến chọn đúng phương pháp. So sánh kết quả với dữ liệu chuẩn hoặc đáp án do chuyên gia xác nhận.

## 8. Quy trình ra quyết định trong một dự án

Khi tiếp nhận một yêu cầu hỏi đáp mới, hãy thực hiện lần lượt:

1. **Xác định đối tượng cần biết:** người dùng cần một đoạn giải thích, một bản ghi, một con số, một trạng thái hay kết hợp nhiều loại?
2. **Xác định nguồn chuẩn:** nội dung nằm trong tài liệu, cơ sở dữ liệu, API hay nhiều nguồn? Nguồn nào có quyền quyết định khi thông tin xung đột?
3. **Xác định yêu cầu về độ mới và độ chính xác:** có cần trạng thái tại thời điểm hiện tại, phép tính chính xác hoặc lịch sử thay đổi không?
4. **Chọn cách truy xuất:** RAG cho nội dung cần tìm theo ngữ nghĩa; truy vấn có cấu trúc cho dữ liệu có schema; kết hợp khi câu hỏi cần cả hai.
5. **Áp dụng quyền và giới hạn:** xác thực người dùng, lọc phạm vi dữ liệu, giới hạn kết quả và bảo vệ thông tin nhạy cảm trước khi gọi LLM.
6. **Đưa bằng chứng vào câu trả lời:** giữ nguồn, thời điểm và ngữ cảnh đủ để kiểm chứng; không yêu cầu mô hình đoán dữ liệu còn thiếu.
7. **Đo lường và cải thiện:** đánh giá chất lượng, độ trễ, chi phí và lỗi định tuyến trên bộ câu hỏi thực tế.

Một nguyên tắc hữu ích là: nếu câu trả lời có thể được xác định bằng một truy vấn rõ ràng trên dữ liệu có cấu trúc, hãy để hệ thống dữ liệu thực hiện truy vấn đó. Nếu câu trả lời cần tìm hiểu và tổng hợp nội dung trong tài liệu, hãy dùng RAG. Nếu người dùng cần cả hai, hãy lấy từng phần từ nguồn phù hợp rồi mới dùng LLM để diễn đạt kết quả.

## 9. Tự kiểm tra

1. Vì sao câu hỏi về số lượng tồn kho hiện tại thường nên gọi API hoặc truy vấn cơ sở dữ liệu thay vì tìm kiếm vector?
2. Một câu hỏi yêu cầu giải thích chính sách và kiểm tra trạng thái đơn hàng cần kết hợp những nguồn nào?
3. Vì sao bộ lọc metadata trong RAG không thể thay thế cơ chế xác thực và phân quyền ở phía máy chủ?
4. Khi đánh giá một ứng dụng RAG, vì sao cần đo chất lượng truy xuất riêng với chất lượng câu trả lời cuối cùng?

Nếu trả lời được các câu hỏi trên, bạn đã có cơ sở để chọn đúng phương pháp lấy dữ liệu cho từng yêu cầu và thiết kế một ứng dụng Spring AI RAG có thể kết hợp an toàn với các dịch vụ dữ liệu nghiệp vụ.
