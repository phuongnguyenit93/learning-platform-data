# So sánh RAG với prompt dài, fine-tuning, bộ nhớ hội thoại và tool calling

Trong một ứng dụng dùng mô hình ngôn ngữ lớn (LLM), việc đưa thêm thông tin vào câu trả lời có thể được thực hiện theo nhiều cách. Ta có thể chèn tài liệu vào prompt, huấn luyện bổ sung mô hình, lưu lịch sử hội thoại, gọi API bên ngoài hoặc xây dựng một pipeline Retrieval-Augmented Generation (RAG).

Các cách này giải quyết những nhu cầu khác nhau. RAG tập trung tìm bằng chứng phù hợp từ nguồn dữ liệu bên ngoài rồi đưa phần bằng chứng đó vào ngữ cảnh để LLM tạo câu trả lời. Trong Spring AI, ứng dụng có thể kết hợp các abstraction như `Document`, `EmbeddingModel`, `VectorStore` và `ChatClient` để xây dựng luồng nạp tài liệu, truy xuất và sinh câu trả lời.

Bài học thuộc chương **Định hướng** của module **SPRING_AI_RAG**. Module này hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, từ nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất, bổ sung ngữ cảnh cho mô hình đến đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt mục đích và cách hoạt động của RAG, prompt dài, fine-tuning, bộ nhớ hội thoại và tool calling.
- Chọn phương pháp phù hợp với loại dữ liệu, yêu cầu cập nhật và hành vi mà ứng dụng cần.
- Nhận biết trường hợp nên kết hợp nhiều phương pháp trong cùng một ứng dụng Spring AI.
- Đánh giá các đánh đổi về độ chính xác, độ mới của dữ liệu, chi phí, độ trễ, bảo mật và khả năng kiểm chứng.

## 1. Bắt đầu từ nhu cầu mà ứng dụng cần giải quyết

Một LLM đã được huấn luyện có thể hiểu ngôn ngữ và tạo câu trả lời, nhưng ứng dụng thực tế thường cần thêm những khả năng cụ thể:

| Nhu cầu | Câu hỏi ví dụ | Điều ứng dụng cần |
|---|---|---|
| Cung cấp tri thức ngoài mô hình | “Quy trình hoàn tiền hiện hành quy định thế nào?” | Tìm tài liệu đáng tin cậy và đưa đoạn liên quan vào ngữ cảnh |
| Giữ chỉ dẫn hoặc dữ liệu nhỏ trong một lần gọi | “Trả lời bằng tiếng Việt, theo mẫu JSON này” | Đưa chỉ dẫn và nội dung cần thiết vào prompt |
| Thay đổi cách mô hình hành xử | “Luôn phân loại yêu cầu theo bộ nhãn chuyên ngành” | Điều chỉnh hành vi hoặc định dạng đầu ra một cách ổn định |
| Duy trì tính liên tục giữa các lượt chat | “Hãy tiếp tục kế hoạch chúng ta vừa thống nhất” | Lưu và truy xuất trạng thái hoặc thông tin hội thoại |
| Lấy dữ liệu trực tiếp hoặc thực hiện thao tác | “Kiểm tra đơn hàng này” hoặc “Tạo phiếu nghỉ phép” | Gọi API hoặc công cụ có quyền truy cập hệ thống nghiệp vụ |

Đây là năm nhu cầu thường bị gom chung thành khái niệm “thêm context cho AI”. Tuy nhiên, nguồn dữ liệu, thời điểm lấy dữ liệu và tác động lên hệ thống của chúng khác nhau. Xác định đúng nhu cầu trước khi chọn kỹ thuật sẽ giúp tránh xây dựng một pipeline phức tạp cho vấn đề chỉ cần một prompt ngắn, hoặc dùng prompt để xử lý dữ liệu lớn và thay đổi liên tục.

## 2. RAG hoạt động như thế nào?

RAG kết hợp hai giai đoạn. Giai đoạn chuẩn bị dữ liệu diễn ra khi tài liệu được nạp hoặc cập nhật. Giai đoạn truy vấn diễn ra khi người dùng đặt câu hỏi.

**Giai đoạn chuẩn bị dữ liệu (indexing):**

1. Đọc dữ liệu từ PDF, Word, HTML, cơ sở dữ liệu hoặc nguồn phù hợp khác.
2. Chuẩn hóa nội dung và chuyển thành các `Document`.
3. Chia tài liệu thành các đoạn nhỏ (chunk) có kích thước và phần chồng lấn phù hợp.
4. Tạo embedding cho từng đoạn để biểu diễn ngữ nghĩa dưới dạng vector.
5. Lưu vector, nội dung và metadata vào vector store.

**Giai đoạn truy vấn (retrieval và generation):**

1. Nhận câu hỏi; có thể chuẩn hóa hoặc viết lại câu hỏi nếu cần.
2. Tìm các đoạn liên quan trong vector store, thường kết hợp bộ lọc metadata hoặc tìm kiếm từ khóa.
3. Có thể xếp hạng lại kết quả (reranking) để chọn bằng chứng phù hợp hơn.
4. Ghép các đoạn được chọn vào prompt cùng với câu hỏi và chỉ dẫn trả lời.
5. Gọi LLM và trả kết quả; ứng dụng có thể đính kèm trích dẫn đến tài liệu, trang hoặc đoạn nguồn.

```mermaid
flowchart TD
    A[PDF, HTML, dữ liệu nghiệp vụ] --> B[Đọc và chuẩn hóa]
    B --> C[Chia thành Document chunks]
    C --> D[Tạo embedding]
    D --> E[(Vector store)]
    Q[Câu hỏi người dùng] --> R[Chuẩn hóa câu hỏi]
    R --> S[Truy xuất và lọc quyền truy cập]
    E --> S
    S --> T[Chọn hoặc xếp hạng lại đoạn]
    T --> P[Ghép prompt và bằng chứng]
    Q --> P
    P --> L[LLM]
    L --> O[Câu trả lời và nguồn tham chiếu]
```

RAG không tự làm cho câu trả lời đúng. Chất lượng phụ thuộc vào tài liệu nguồn, cách chia chunk, embedding, chiến lược tìm kiếm, bộ lọc quyền truy cập, số lượng đoạn được lấy và cách LLM sử dụng bằng chứng. Nếu truy xuất sai hoặc thiếu, mô hình vẫn có thể trả lời sai dù prompt được viết tốt.

Trong Spring AI, `Document` thường mang nội dung cùng metadata; `EmbeddingModel` tạo biểu diễn vector; `VectorStore` cung cấp thao tác lưu và tìm kiếm; `ChatClient` giúp điều phối lời gọi mô hình. Có thể kết nối truy xuất với bước chat bằng advisor RAG phù hợp với phiên bản Spring AI đang dùng, hoặc tự điều phối việc tìm kiếm và ghép ngữ cảnh. Chi tiết cấu hình phụ thuộc phiên bản và loại vector store.

## 3. So sánh nhanh năm phương pháp

| Phương pháp | Cơ chế chính | Dữ liệu hoặc tín hiệu được dùng | Phù hợp nhất khi | Hạn chế cần lưu ý |
|---|---|---|---|---|
| **RAG** | Truy xuất bằng chứng lúc chạy và đưa vào prompt | Tài liệu, bản ghi hoặc tri thức bên ngoài được lập chỉ mục | Tri thức lớn, cần cập nhật và cần dẫn nguồn | Phụ thuộc chất lượng truy xuất; cần vận hành pipeline và kho dữ liệu |
| **Prompt dài** | Chèn trực tiếp chỉ dẫn và nội dung vào context window | Nội dung do ứng dụng hoặc người dùng cung cấp cho lần gọi hiện tại | Context nhỏ, ổn định, ít thay đổi hoặc cần chỉ dẫn rõ ràng | Tốn token mỗi lần gọi; giới hạn context; khó tìm đúng phần trong tài liệu lớn |
| **Fine-tuning** | Huấn luyện thêm để điều chỉnh tham số mô hình | Bộ ví dụ đầu vào và đầu ra, dữ liệu huấn luyện đã tuyển chọn | Cần định hình phong cách, cấu trúc hoặc mẫu hành vi chuyên biệt | Tốn công chuẩn bị và đánh giá; cập nhật tri thức thực tế không linh hoạt |
| **Bộ nhớ hội thoại** | Lưu và đưa lại thông tin từ các lượt tương tác trước | Lịch sử, bản tóm tắt, sở thích hoặc trạng thái phiên | Cần duy trì ngữ cảnh và tính liên tục giữa nhiều lượt chat | Có thể lưu thông tin lỗi thời hoặc nhạy cảm; cần chính sách vòng đời và quyền truy cập |
| **Tool calling** | LLM yêu cầu ứng dụng gọi hàm hoặc API được khai báo | Dữ liệu trực tiếp từ hệ thống hoặc kết quả thực thi công cụ | Cần truy vấn trạng thái hiện tại hoặc thực hiện hành động | Cần kiểm soát quyền, tham số, lỗi, tác dụng phụ và xác nhận thao tác |

Có thể nhớ sự khác biệt qua câu hỏi mà mỗi kỹ thuật trả lời:

- **RAG:** Trong nguồn tri thức của ứng dụng, bằng chứng nào liên quan đến câu hỏi này?
- **Prompt dài:** Tôi cần cung cấp chỉ dẫn hoặc nội dung nào ngay trong lần gọi này?
- **Fine-tuning:** Tôi muốn mô hình học cách phản hồi theo mẫu nào một cách ổn định?
- **Bộ nhớ hội thoại:** Những thông tin nào từ tương tác trước cần được giữ lại?
- **Tool calling:** Hệ thống bên ngoài cần cung cấp dữ liệu hoặc thực hiện thao tác nào?

## 4. RAG và prompt dài

Với prompt dài, ứng dụng gửi trực tiếp tài liệu hoặc một phần lớn nội dung vào context window của mô hình. Cách này đơn giản vì không cần xây dựng bước lập chỉ mục và truy xuất. Nó phù hợp khi nội dung ngắn, đã biết trước và có thể gửi cùng mỗi yêu cầu.

Ví dụ, một ứng dụng phân loại phản hồi có thể gửi một bộ hướng dẫn một trang và yêu cầu mô hình trả về một trong năm nhãn. Nội dung này ổn định, đủ nhỏ và có tác dụng như chỉ dẫn. Dùng vector store cho trường hợp đó có thể làm tăng độ phức tạp mà không đem lại lợi ích rõ ràng.

Khi số lượng tài liệu tăng, việc chèn toàn bộ nội dung vào prompt tạo ra các vấn đề:

- **Chi phí token:** Nội dung được gửi lại trong nhiều lần gọi, kể cả phần không liên quan đến câu hỏi.
- **Giới hạn context:** Tổng chỉ dẫn, lịch sử, tài liệu và câu hỏi có thể vượt giới hạn đầu vào.
- **Khả năng tập trung:** Một lượng lớn nội dung làm việc chọn đúng bằng chứng trở nên khó hơn; mô hình có thể bỏ qua chi tiết nằm giữa context.
- **Cập nhật và phân quyền:** Ứng dụng phải tự chọn nội dung mới nhất và bảo đảm mỗi người chỉ nhận được tài liệu họ được phép xem.
- **Truy vết nguồn:** Nếu chỉ gửi một khối văn bản tổng hợp, việc xác định đoạn nào hỗ trợ câu trả lời sẽ khó hơn.

RAG xử lý quy mô bằng cách truy xuất một tập con có liên quan thay vì gửi toàn bộ kho dữ liệu. Dù vậy, RAG cũng có chi phí lập chỉ mục, lưu vector, truy vấn và có thể thêm bước reranking. Với tập nội dung rất nhỏ, prompt trực tiếp có thể rẻ và dễ vận hành hơn.

**Quy tắc lựa chọn:** Dùng prompt cho chỉ dẫn và lượng nội dung nhỏ, có giới hạn rõ ràng. Dùng RAG khi cần tìm trong một kho tri thức lớn, thay đổi thường xuyên hoặc cần gắn câu trả lời với nguồn cụ thể.

## 5. RAG và fine-tuning

Fine-tuning là quá trình huấn luyện thêm trên một tập dữ liệu được chuẩn bị để điều chỉnh tham số của mô hình. Mục tiêu thường là làm cho mô hình phản hồi theo một phong cách, cấu trúc, quy tắc phân loại hoặc mẫu tác vụ ổn định hơn.

Ví dụ, một doanh nghiệp có thể cần mô hình phân loại yêu cầu hỗ trợ theo taxonomy riêng và trả về JSON theo schema nhất quán. Nếu đã có nhiều ví dụ chất lượng cao, fine-tuning có thể giúp mô hình học mẫu hành vi đó.

RAG và fine-tuning khác nhau ở vị trí thông tin được đưa vào hệ thống:

- RAG lấy nội dung liên quan từ nguồn bên ngoài tại thời điểm truy vấn. Khi tài liệu được cập nhật và lập chỉ mục lại, câu trả lời có thể sử dụng nội dung mới mà không phải huấn luyện lại mô hình.
- Fine-tuning thay đổi cách mô hình phản hồi thông qua quá trình huấn luyện. Nó không phải cơ chế đáng tin cậy để tra cứu một chính sách mới, giá sản phẩm hiện tại hoặc trạng thái giao dịch cụ thể.

Không nên xem fine-tuning như một cơ sở dữ liệu. Kiến thức được học qua huấn luyện không có bảo đảm rằng mô hình sẽ nhớ chính xác từng con số, điều khoản hoặc phiên bản tài liệu. Khi cần chứng minh câu trả lời dựa trên một tài liệu có thẩm quyền, RAG cùng cơ chế dẫn nguồn phù hợp hơn.

Hai kỹ thuật có thể bổ sung cho nhau. Fine-tuning giúp mô hình tuân theo cách phân loại hoặc định dạng của tổ chức; RAG cung cấp chính sách, quy trình và dữ kiện mới nhất để trả lời. Khi kết hợp, cần đánh giá riêng khả năng tuân thủ định dạng và khả năng sử dụng bằng chứng, vì cải thiện một mặt không tự động cải thiện mặt còn lại.

**Quy tắc lựa chọn:** Dùng RAG để cung cấp tri thức có thể thay đổi và cần truy xuất. Cân nhắc fine-tuning khi có đủ dữ liệu huấn luyện đại diện và cần điều chỉnh hành vi lặp lại mà prompt thông thường chưa đáp ứng tốt.

## 6. RAG và bộ nhớ hội thoại

Bộ nhớ hội thoại lưu thông tin cần thiết để ứng dụng tiếp tục tương tác qua nhiều lượt hoặc nhiều phiên. Dữ liệu có thể là lịch sử chat, bản tóm tắt, mục tiêu người dùng đã nêu, lựa chọn trước đó hoặc trạng thái của một quy trình đang diễn ra.

Ví dụ, người dùng nói: “Tôi đang chuẩn bị triển khai dịch vụ lên môi trường staging.” Ở lượt sau, họ hỏi: “Bước tiếp theo là gì?”. Bộ nhớ có thể giữ mục tiêu triển khai và các bước đã hoàn thành để câu trả lời tiếp tục đúng ngữ cảnh.

RAG thường truy xuất tri thức mà ứng dụng quản lý, chẳng hạn tài liệu kỹ thuật hoặc chính sách. Bộ nhớ hội thoại truy xuất thông tin về tương tác cụ thể. Một hệ thống có thể dùng chung công nghệ lưu trữ, thậm chí dùng embedding và vector store cho cả hai, nhưng cần phân biệt chúng bằng nguồn dữ liệu, phạm vi truy cập, thời hạn lưu và mục đích sử dụng.

| Tiêu chí | RAG trên kho tri thức | Bộ nhớ hội thoại |
|---|---|---|
| Nguồn | Tài liệu hoặc dữ liệu nghiệp vụ do tổ chức quản lý | Tương tác và trạng thái của người dùng hoặc phiên |
| Mục đích | Trả lời dựa trên tri thức liên quan | Duy trì tính liên tục và cá nhân hóa |
| Phạm vi | Theo tenant, nhóm, vai trò hoặc quyền truy cập tài liệu | Theo người dùng, phiên hoặc cuộc hội thoại |
| Vòng đời | Theo phiên bản và chính sách quản lý tài liệu | Theo thời hạn phiên, chính sách lưu lịch sử và yêu cầu riêng tư |
| Dẫn nguồn | Có thể dẫn đến tài liệu, trang hoặc bản ghi gốc | Thường tham chiếu đến nội dung tương tác trước |

Không nên mặc định mọi nội dung hội thoại đều cần lưu dài hạn. Bộ nhớ có thể chứa thông tin nhạy cảm, lỗi thời hoặc do người dùng nhập sai. Ứng dụng cần xác định thông tin nào được lưu, thời gian lưu, cách sửa hoặc xóa, và cách cô lập dữ liệu giữa người dùng. Khi lấy bộ nhớ để đưa vào prompt, cần xem nó là dữ liệu có nguồn gốc và độ tin cậy xác định, không phải chỉ dẫn hệ thống.

RAG và bộ nhớ có thể phối hợp: bộ nhớ cung cấp mục tiêu hoặc ngữ cảnh hội thoại để diễn giải câu hỏi; RAG tìm bằng chứng trong kho tài liệu. Ví dụ, câu hỏi “Chính sách này áp dụng cho kế hoạch của tôi không?” có thể dùng bộ nhớ để hiểu “kế hoạch của tôi” là gì, rồi dùng RAG để tra chính sách hiện hành.

**Quy tắc lựa chọn:** Dùng bộ nhớ khi cần duy trì trạng thái tương tác. Dùng RAG khi cần tìm bằng chứng trong kho tri thức. Nếu kết hợp, giữ ranh giới quyền truy cập và nguồn dữ liệu rõ ràng.

## 7. RAG và tool calling

Tool calling cho phép mô hình yêu cầu ứng dụng thực thi một hàm đã khai báo với các tham số cụ thể. Ứng dụng kiểm tra yêu cầu, gọi công cụ hoặc API tương ứng, sau đó đưa kết quả trở lại để mô hình tạo phản hồi.

Ví dụ, với câu hỏi “Đơn hàng A123 đang ở đâu?”, hệ thống có thể gọi API quản lý đơn hàng để lấy trạng thái mới nhất. Với yêu cầu “Tạo phiếu nghỉ phép từ ngày mai đến thứ Sáu”, hệ thống có thể gọi API tạo đơn sau khi kiểm tra danh tính, quyền và các quy tắc nghiệp vụ.

RAG và tool calling có thể cùng lấy dữ liệu bên ngoài, nhưng vai trò thường khác nhau:

- RAG tìm nội dung liên quan trong kho dữ liệu đã lập chỉ mục, thường trả về các đoạn văn bản hoặc bản ghi làm bằng chứng.
- Tool calling gọi một hàm hoặc API cụ thể, thường để lấy trạng thái có cấu trúc, tính toán hoặc thực hiện hành động.
- Kết quả tool có thể được đưa vào prompt như một phần ngữ cảnh. Tương tự, một hệ thống có thể đóng gói thao tác truy xuất thành một tool; khi đó cần phân biệt cơ chế gọi công cụ với chiến lược tìm kiếm mà công cụ thực hiện.

Không nên dùng RAG để giả lập một giao dịch cần dữ liệu trực tiếp. Một bản ghi đơn hàng được lập chỉ mục từ hôm qua có thể không phản ánh trạng thái hiện tại. Ngược lại, không nhất thiết gọi một API riêng cho từng câu hỏi về nội dung của hàng nghìn trang hướng dẫn; RAG phù hợp hơn với nhu cầu tìm kiếm ngữ nghĩa trên kho tài liệu.

Tool có thể gây tác dụng phụ. Ứng dụng phải xác thực người gọi, kiểm tra quyền trên từng tài nguyên, xác thực kiểu và miền giá trị của tham số, xử lý timeout và lỗi, kiểm soát lặp yêu cầu, đồng thời yêu cầu xác nhận ở những thao tác có ảnh hưởng đáng kể. Không được xem lời gọi do mô hình đề xuất là đã được người dùng cho phép.

**Quy tắc lựa chọn:** Dùng tool calling để lấy trạng thái trực tiếp hoặc thực hiện nghiệp vụ. Dùng RAG để tìm và trích dẫn tri thức. Kết hợp cả hai khi người dùng cần vừa hiểu quy định vừa thực hiện một thao tác theo quy định đó.

## 8. Ví dụ lựa chọn trong một trợ lý chính sách nội bộ

Giả sử xây dựng trợ lý cho nhân viên hỏi về chính sách nghỉ phép. Hệ thống có các nguồn và yêu cầu sau:

1. Sổ tay nhân sự và quy định nghỉ phép được cập nhật theo từng phiên bản.
2. Nhân viên có thể hỏi tiếp dựa trên kế hoạch nghỉ đã trao đổi ở lượt trước.
3. Nhân viên muốn biết số ngày phép còn lại theo dữ liệu hiện tại.
4. Nhân viên có thể yêu cầu tạo đơn nghỉ phép.
5. Câu trả lời phải trình bày theo định dạng thống nhất và nêu nguồn chính sách.

Thiết kế hợp lý có thể phân công như sau:

| Thành phần | Cách sử dụng |
|---|---|
| RAG | Lập chỉ mục sổ tay và quy định; truy xuất điều khoản liên quan; trả kèm mã tài liệu, phiên bản và vị trí nguồn |
| Prompt | Đặt vai trò trợ lý, yêu cầu trả lời theo bằng chứng, nêu rõ khi không đủ thông tin và quy định định dạng đầu ra |
| Bộ nhớ hội thoại | Giữ kế hoạch nghỉ mà nhân viên đã trao đổi nếu chính sách lưu trữ cho phép |
| Tool calling | Gọi hệ thống nhân sự để đọc số ngày phép còn lại hoặc tạo đơn nghỉ phép sau khi kiểm tra quyền và xác nhận cần thiết |
| Fine-tuning (nếu cần) | Điều chỉnh cách phân loại hoặc định dạng phản hồi khi có tập ví dụ đủ tốt và prompt chưa đáp ứng ổn định |

Khi nhân viên hỏi “Tôi còn bao nhiêu ngày phép và chính sách cho phép nghỉ liên tục tối đa bao lâu?”, hệ thống có thể gọi tool để lấy số dư hiện tại, dùng RAG để truy xuất điều khoản giới hạn nghỉ, rồi kết hợp hai kết quả trong câu trả lời. Bộ nhớ chỉ cần thiết nếu câu hỏi phụ thuộc vào kế hoạch đã trao đổi trước đó.

Ví dụ này cho thấy một ứng dụng không nhất thiết chỉ chọn một kỹ thuật. Mỗi kỹ thuật đảm nhiệm đúng phần việc của nó; ứng dụng điều phối dữ liệu và kiểm soát quyền trước khi đưa kết quả cho mô hình.

## 9. Tổ chức luồng RAG trong Spring AI

Ở mức kiến trúc, có thể chia phần triển khai thành hai luồng độc lập.

**Luồng nạp tài liệu:**

```text
Nguồn tài liệu
    -> Document reader / parser
    -> Chuẩn hóa và chia nhỏ nội dung
    -> Gắn metadata nguồn và quyền truy cập
    -> EmbeddingModel
    -> VectorStore
```

**Luồng trả lời câu hỏi:**

```text
Câu hỏi và ngữ cảnh hội thoại
    -> Xác thực người dùng và phạm vi dữ liệu
    -> Truy xuất từ VectorStore (có bộ lọc phù hợp)
    -> Chọn / xếp hạng lại bằng chứng
    -> Ghép prompt với các đoạn và thông tin nguồn
    -> ChatClient / LLM
    -> Kiểm tra và định dạng câu trả lời, trích dẫn
```

Ví dụ sau minh họa riêng thao tác tìm kiếm bằng abstraction của Spring AI. Cấu hình `VectorStore`, embedding, metadata filter và cách đưa kết quả vào `ChatClient` cần được hoàn thiện theo phiên bản và hạ tầng của ứng dụng:

```java
List<Document> passages = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
```

`topK(5)` chỉ là giá trị minh họa. Chọn quá ít đoạn có thể làm thiếu bằng chứng; chọn quá nhiều làm prompt dài, tăng chi phí và có thể đưa thêm nội dung nhiễu. Cần đo trên bộ câu hỏi đại diện để chọn cấu hình phù hợp. Với dữ liệu có phân quyền, phải áp dụng bộ lọc dựa trên danh tính và quyền đã được máy chủ xác thực trước khi sử dụng kết quả; không giao quyết định phân quyền cho LLM.

Khi lưu mỗi chunk, nên giữ metadata đủ để kiểm tra nguồn và áp dụng chính sách, chẳng hạn `documentId`, `source`, `page`, `version`, `updatedAt`, `tenantId` hoặc nhãn phân loại. Chỉ lưu metadata thực sự cần thiết và tránh đưa thông tin nhạy cảm vào log không được bảo vệ.

## 10. Đánh giá chất lượng và vận hành

So sánh các kỹ thuật cần dựa trên cùng một tập câu hỏi và tiêu chí. Với RAG, phải đánh giá riêng bước truy xuất và bước sinh câu trả lời vì lỗi ở hai bước có nguyên nhân khác nhau.

**Đánh giá truy xuất:**

- `Recall@k`: trong top-k đoạn được truy xuất, hệ thống có lấy được bằng chứng cần thiết hay không.
- `Precision@k`: tỷ lệ đoạn trong top-k thực sự liên quan.
- `MRR` hoặc `nDCG`: vị trí và chất lượng xếp hạng của bằng chứng phù hợp.
- Độ bao phủ theo nguồn, phiên bản tài liệu, nhóm người dùng và loại câu hỏi.

**Đánh giá câu trả lời:**

- Tính đúng đắn so với bằng chứng và dữ liệu chuẩn.
- Mức độ bám sát ngữ cảnh được truy xuất (faithfulness) và mức độ trả lời đúng câu hỏi.
- Độ đầy đủ, khả năng từ chối khi thiếu bằng chứng và tỷ lệ câu trả lời có trích dẫn hợp lệ.
- Khả năng trích dẫn đúng tài liệu, phiên bản và đoạn hỗ trợ cho từng nhận định.

**Đánh giá toàn hệ thống:**

- Độ trễ từng bước và độ trễ tổng, đặc biệt ở truy xuất, reranking và gọi mô hình.
- Số token đầu vào/đầu ra, số đoạn được truy xuất và chi phí theo loại yêu cầu.
- Tỷ lệ lỗi đọc tài liệu, embedding, vector store, API công cụ và mô hình.
- Kết quả kiểm tra cô lập tenant, quyền truy cập, dữ liệu nhạy cảm và prompt injection trong tài liệu.

Để quan sát pipeline, nên gắn một trace hoặc request ID xuyên suốt các bước. Ghi nhận cấu hình truy xuất, định danh và phiên bản tài liệu, số lượng chunk, điểm xếp hạng khi phù hợp, thời gian xử lý, lượng token và kết quả từng bước. Log cần tuân theo chính sách bảo vệ dữ liệu; không ghi toàn bộ prompt, lịch sử hoặc nội dung tài liệu nhạy cảm nếu không có căn cứ và biện pháp bảo vệ thích hợp.

Một số cách tối ưu chi phí và độ trễ gồm loại bỏ tài liệu trùng, chỉ tạo lại embedding cho phần thay đổi, điều chỉnh kích thước chunk và `topK` bằng thực nghiệm, cache kết quả phù hợp với quyền truy cập, và chỉ dùng reranking khi lợi ích đo được lớn hơn chi phí. Không nên tối ưu bằng cách giảm số đoạn hoặc bỏ bộ lọc quyền truy cập trước khi đo ảnh hưởng đến chất lượng và bảo mật.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Có vector store nghĩa là đã có RAG tốt | Vector store chỉ là một thành phần. Cần dữ liệu sạch, chunk phù hợp, truy xuất tốt, ghép prompt và đánh giá đầu ra |
| RAG bảo đảm LLM không bịa | RAG cung cấp bằng chứng; mô hình vẫn có thể hiểu sai, bỏ qua hoặc suy diễn vượt quá bằng chứng |
| Fine-tuning giúp cập nhật chính sách nhanh | Thay đổi tri thức qua huấn luyện cần dữ liệu, huấn luyện và đánh giá lại; RAG thường phù hợp hơn cho tài liệu cập nhật thường xuyên |
| Bộ nhớ hội thoại và kho tri thức là một | Chúng có thể dùng chung công nghệ lưu trữ nhưng khác nguồn, phạm vi truy cập, vòng đời và mục đích |
| Tool calling và RAG có thể thay thế hoàn toàn cho nhau | Tool gọi thao tác hoặc API; RAG tìm bằng chứng trong kho tri thức. Một ứng dụng có thể cần cả hai |
| Đo chất lượng chỉ bằng câu trả lời cuối | Cần đo riêng truy xuất, sinh câu trả lời, trích dẫn, độ trễ, chi phí và quyền truy cập |

## 12. Cách quyết định

Khi thiết kế một tính năng, hãy lần lượt trả lời các câu hỏi sau:

1. **Thông tin cần dùng có nhỏ và đã biết trước không?** Nếu có, đưa vào prompt có thể là đủ.
2. **Ứng dụng phải tìm trong kho tri thức lớn hoặc thường xuyên cập nhật không?** Nếu có, cân nhắc RAG.
3. **Vấn đề chính là cách mô hình phân loại, viết hoặc tuân theo một mẫu ổn định?** Thử prompt và đánh giá trước; cân nhắc fine-tuning khi có dữ liệu huấn luyện chất lượng và lợi ích rõ ràng.
4. **Câu trả lời phụ thuộc vào những gì người dùng đã nói ở lượt trước?** Dùng bộ nhớ hội thoại với phạm vi và thời hạn lưu được kiểm soát.
5. **Cần dữ liệu trực tiếp hoặc thao tác trên hệ thống nghiệp vụ?** Dùng tool calling với xác thực, phân quyền và kiểm tra tham số.
6. **Tính năng có nhiều nhu cầu cùng lúc không?** Kết hợp các phương pháp, nhưng xác định rõ nguồn dữ liệu, thứ tự điều phối và cách kiểm chứng kết quả của từng thành phần.

RAG là lựa chọn phù hợp khi ứng dụng cần trả lời dựa trên tri thức bên ngoài có thể thay đổi, cần tìm đúng phần liên quan và cần truy vết nguồn. Prompt, fine-tuning, bộ nhớ hội thoại và tool calling giải quyết các phần việc khác nhau; chúng có thể bổ sung cho RAG trong một kiến trúc Spring AI thống nhất. Quyết định cuối cùng nên dựa trên chất lượng đo được, yêu cầu cập nhật, quyền truy cập, khả năng kiểm chứng, độ trễ và tổng chi phí vận hành.
