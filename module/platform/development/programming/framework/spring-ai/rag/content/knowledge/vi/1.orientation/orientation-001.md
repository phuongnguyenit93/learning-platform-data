# RAG là gì và giải quyết hạn chế nào của mô hình ngôn ngữ

Một trợ lý AI có thể giải thích khái niệm lập trình rất tốt nhưng lại không biết quy định nghỉ phép mới nhất của công ty, tài liệu thiết kế nội bộ hoặc trạng thái của một đơn hàng vừa được cập nhật. Những thông tin này có thể chưa từng xuất hiện trong dữ liệu huấn luyện của mô hình, nằm trong hệ thống riêng của tổ chức hoặc thay đổi sau thời điểm mô hình được huấn luyện. Nếu yêu cầu mô hình tự trả lời, nó có thể đoán dựa trên những gì có vẻ hợp lý và trình bày suy đoán đó như một sự thật.

Retrieval-Augmented Generation (RAG), hay sinh nội dung có tăng cường truy xuất, là một cách thiết kế ứng dụng để giải quyết bài toán này. Trước khi mô hình tạo câu trả lời, ứng dụng tìm những đoạn thông tin phù hợp từ nguồn tri thức được phép sử dụng, đưa chúng vào ngữ cảnh của yêu cầu rồi mới gọi mô hình. Nhờ vậy, câu trả lời có cơ sở từ dữ liệu mà ứng dụng kiểm soát, có thể cập nhật mà không cần huấn luyện lại mô hình và có thể đi kèm thông tin nguồn để người dùng kiểm chứng.

RAG là nền tảng quan trọng khi xây dựng ứng dụng hỏi đáp trên tài liệu doanh nghiệp với Spring AI. Tuy nhiên, RAG không tự động làm cho mọi câu trả lời trở nên đúng. Chất lượng của hệ thống còn phụ thuộc vào tài liệu đầu vào, cách chia đoạn, khả năng truy xuất, cách xây dựng ngữ cảnh, mô hình sinh và cơ chế đánh giá, bảo vệ dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích RAG và phân biệt hai giai đoạn truy xuất thông tin, sinh câu trả lời.
- Nhận diện các hạn chế của mô hình ngôn ngữ mà RAG có thể hỗ trợ xử lý.
- Mô tả luồng dữ liệu từ tài liệu nguồn đến câu trả lời có dẫn nguồn.
- Giải thích vai trò của embedding, vector store, retriever và mô hình ngôn ngữ.
- Nhận biết những trường hợp RAG vẫn có thể trả lời sai hoặc làm lộ dữ liệu.
- Liên hệ các khái niệm RAG với những thành phần thường dùng trong Spring AI.

## Mô hình ngôn ngữ gặp hạn chế gì khi ứng dụng vào dữ liệu thực tế?

Mô hình ngôn ngữ lớn (Large Language Model, viết tắt là LLM) học cách dự đoán và tạo chuỗi ngôn ngữ dựa trên các mẫu trong dữ liệu huấn luyện. Quá trình đó giúp mô hình có khả năng diễn đạt, tổng hợp và suy luận trên nhiều chủ đề. Nhưng bản thân mô hình không mặc nhiên có quyền truy cập vào mọi dữ liệu mà một ứng dụng cần.

### Kiến thức có giới hạn theo dữ liệu huấn luyện

Kiến thức được lưu trong tham số của mô hình phản ánh dữ liệu mà mô hình đã được huấn luyện hoặc tinh chỉnh. Dữ liệu đó có thể không bao gồm tài liệu riêng của một doanh nghiệp, một phiên bản API vừa phát hành hoặc thay đổi mới nhất của một quy trình.

Ví dụ, một nhân viên hỏi: “Quy trình phê duyệt hoàn tiền hiện tại yêu cầu ai xác nhận?”. Mô hình có thể biết các quy trình hoàn tiền phổ biến, nhưng không thể suy ra chính xác quy định nội bộ nếu chưa được cung cấp tài liệu tương ứng. Một câu trả lời nghe hợp lý vẫn có thể sai với chính sách đang có hiệu lực.

### Không tự biết dữ liệu riêng hoặc dữ liệu đang thay đổi

Nhiều nguồn tri thức chỉ tồn tại trong hệ thống của tổ chức: tài liệu trên kho nội bộ, hướng dẫn vận hành, cơ sở dữ liệu sản phẩm, hợp đồng, hồ sơ hỗ trợ khách hàng hoặc wiki kỹ thuật. Dữ liệu cũng có thể thay đổi hằng ngày.

Muốn mô hình biết những dữ liệu này, ứng dụng phải đưa thông tin phù hợp vào phiên làm việc hoặc kết nối mô hình với một công cụ có quyền truy cập dữ liệu. RAG là một mẫu kiến trúc phổ biến để thực hiện việc đó với tài liệu và kho tri thức có thể tìm kiếm.

### Có thể tạo ra thông tin không được nguồn hỗ trợ

LLM được tối ưu để tạo văn bản mạch lạc, không phải để bảo đảm mọi mệnh đề đều có bằng chứng. Khi câu hỏi thiếu dữ kiện, ngữ cảnh mơ hồ hoặc kiến thức của mô hình không đủ, mô hình có thể tạo ra chi tiết không có trong nguồn. Hiện tượng này thường được gọi là hallucination (ảo giác).

Việc yêu cầu mô hình “hãy luôn trả lời chính xác” không cung cấp thêm bằng chứng. Muốn giảm nguy cơ bịa thông tin, ứng dụng cần đưa dữ liệu đáng tin cậy vào ngữ cảnh, yêu cầu mô hình bám sát dữ liệu đó và kiểm tra câu trả lời khi cần.

### Khó kiểm chứng nguồn gốc câu trả lời

Một câu trả lời tự sinh thường không cho biết mệnh đề cụ thể đến từ tài liệu, phiên bản hoặc vị trí nào. Trong các tình huống như hỗ trợ khách hàng, tài chính, vận hành hay tuân thủ, người dùng cần kiểm tra căn cứ trước khi hành động.

RAG có thể giữ lại metadata của đoạn được truy xuất, chẳng hạn tên tài liệu, phiên bản, mục, trang hoặc đường dẫn. Ứng dụng có thể dùng thông tin này để tạo dẫn nguồn. Dẫn nguồn chỉ hữu ích khi nó thực sự trỏ đến bằng chứng hỗ trợ nội dung trả lời; gắn một đường dẫn bất kỳ vào cuối câu trả lời chưa đủ để chứng minh tính đúng đắn.

| Hạn chế của cách chỉ gọi LLM | RAG hỗ trợ như thế nào |
| --- | --- |
| Mô hình không biết tài liệu nội bộ | Truy xuất các đoạn liên quan từ kho tri thức được kết nối |
| Kiến thức có thể cũ | Cập nhật hoặc lập chỉ mục lại nguồn dữ liệu mà không phải huấn luyện lại mô hình |
| Câu trả lời có thể thiếu căn cứ | Cung cấp đoạn nguồn làm ngữ cảnh và giữ metadata để tạo dẫn nguồn |
| Khó trả lời câu hỏi phụ thuộc vào một bộ tài liệu cụ thể | Giới hạn ngữ cảnh vào tập tài liệu và bộ lọc phù hợp với yêu cầu |
| Không thể biết tài liệu nào đang được dùng | Ghi nhận tài liệu và đoạn đã truy xuất để kiểm tra, quan sát và đánh giá |

RAG không mở rộng kiến thức của mô hình theo nghĩa thay đổi tham số. Nó giúp ứng dụng cung cấp đúng thông tin vào đúng thời điểm gọi mô hình.

## RAG hoạt động như thế nào?

RAG kết hợp hai hoạt động:

1. **Retrieval – truy xuất:** tìm những dữ liệu có liên quan đến câu hỏi từ một hoặc nhiều nguồn tri thức.
2. **Generation – sinh nội dung:** đưa câu hỏi cùng dữ liệu vừa tìm được vào mô hình ngôn ngữ để tạo câu trả lời.

Phần “Augmented” (tăng cường) là ngữ cảnh bổ sung được đưa vào yêu cầu gửi cho mô hình. Mô hình vẫn thực hiện việc tạo ngôn ngữ, nhưng có thêm bằng chứng bên ngoài thay vì chỉ dựa vào kiến thức đã học trong quá trình huấn luyện.

Có thể hình dung luồng tổng quát như sau:

~~~mermaid
flowchart TD
    A["Tài liệu và nguồn tri thức"] --> B["Đọc, làm sạch, chuẩn hóa"]
    B --> C["Chia tài liệu thành các đoạn"]
    C --> D["Tạo embedding"]
    D --> E[("Vector store / chỉ mục tìm kiếm")]

    Q["Câu hỏi của người dùng"] --> P["Chuẩn hóa câu hỏi"]
    P --> V["Tạo embedding cho câu hỏi"]
    V --> R["Truy xuất các đoạn phù hợp"]
    E --> R
    R --> F["Lọc, xếp hạng và chọn ngữ cảnh"]
    F --> G["Ghép câu hỏi với ngữ cảnh"]
    G --> L["Mô hình ngôn ngữ"]
    L --> O["Câu trả lời và dẫn nguồn"]
~~~

Sơ đồ thể hiện hai luồng có thời điểm khác nhau. Việc chuẩn bị tài liệu thường diễn ra trước khi người dùng đặt câu hỏi, còn truy xuất và sinh câu trả lời diễn ra khi có yêu cầu. Tách hai luồng giúp ứng dụng không phải đọc và xử lý lại toàn bộ tài liệu ở mỗi lần hỏi.

### Giai đoạn chuẩn bị tri thức

**1. Thu thập và đọc dữ liệu.** Ứng dụng lấy tài liệu từ các nguồn được cho phép, ví dụ PDF, Word, HTML, Markdown, trang wiki hoặc cơ sở dữ liệu. Bộ đọc tài liệu chuyển nội dung thành dạng mà pipeline có thể xử lý. Với PDF scan hoặc ảnh, có thể cần OCR; với bảng, biểu mẫu và tài liệu nhiều cột, cần kiểm tra việc trích xuất để không làm sai thứ tự hoặc mất quan hệ giữa các trường.

**2. Làm sạch và chuẩn hóa.** Loại bỏ phần lặp không có giá trị như đầu trang, chân trang hoặc ký tự lỗi; chuẩn hóa khoảng trắng và định dạng; giữ lại cấu trúc tiêu đề, mục, bảng khi chúng mang ý nghĩa. Cần lưu metadata như mã tài liệu, tên nguồn, phiên bản, ngày hiệu lực, bộ phận sở hữu và phạm vi quyền truy cập. Không nên xóa metadata quá sớm vì chúng hỗ trợ lọc, dẫn nguồn và điều tra khi có sự cố.

**3. Chia nhỏ tài liệu (chunking).** Một tài liệu dài thường được chia thành các đoạn nhỏ hơn để truy xuất chính xác và đưa vào giới hạn ngữ cảnh của mô hình. Nếu đoạn quá dài, nó có thể chứa nhiều chủ đề khiến kết quả tìm kiếm kém tập trung. Nếu đoạn quá ngắn, thông tin phụ thuộc lẫn nhau có thể bị tách rời, chẳng hạn một điều khoản bị tách khỏi tiêu đề hoặc điều kiện áp dụng.

Kích thước đoạn nên dựa trên cấu trúc và cách người dùng đặt câu hỏi. Có thể chia theo tiêu đề, đoạn văn, mục, trang hoặc kết hợp giới hạn token. Một phần nội dung chồng lấn giữa hai đoạn (overlap) đôi khi giúp giữ ngữ cảnh ở ranh giới, nhưng overlap quá lớn làm tăng dung lượng chỉ mục và có thể khiến cùng một thông tin xuất hiện nhiều lần trong kết quả.

**4. Tạo embedding.** Embedding là biểu diễn nội dung thành một vector số trong không gian nhiều chiều. Các đoạn có ý nghĩa gần nhau thường có vector gần nhau theo một thước đo tương đồng. Nhờ đó, hệ thống có thể tìm đoạn liên quan về mặt ngữ nghĩa ngay cả khi câu hỏi không dùng đúng từ ngữ của tài liệu.

Embedding không phải bản tóm tắt và cũng không xác nhận nội dung là đúng. Chất lượng tìm kiếm phụ thuộc vào mô hình embedding, ngôn ngữ, miền dữ liệu, cách chia đoạn và cách diễn đạt câu hỏi. Mô hình embedding dùng để lập chỉ mục và mô hình embedding dùng để truy vấn cần tương thích về không gian vector; thay mô hình có thể đòi hỏi tạo lại embedding cho dữ liệu cũ.

**5. Lưu chỉ mục.** Vector của các đoạn cùng nội dung và metadata được đưa vào vector store hoặc một hệ thống tìm kiếm có hỗ trợ vector. Vector store cung cấp khả năng thêm dữ liệu, tìm kiếm theo độ tương đồng và thường hỗ trợ lọc theo metadata. Tùy bài toán, ứng dụng có thể kết hợp tìm kiếm vector với tìm kiếm từ khóa hoặc truy vấn dữ liệu có cấu trúc.

### Giai đoạn xử lý câu hỏi

**1. Tiếp nhận và chuẩn bị câu hỏi.** Ứng dụng có thể chuẩn hóa câu hỏi, bổ sung ngữ cảnh hội thoại cần thiết hoặc viết lại câu hỏi theo cách dễ tìm kiếm hơn. Với câu hỏi như “còn trường hợp đó thì sao?”, hệ thống cần xác định “trường hợp đó” đang nói đến nội dung nào trước khi truy xuất.

**2. Tìm các đoạn liên quan.** Câu hỏi được chuyển thành embedding hoặc được đưa vào bộ tìm kiếm phù hợp. Retriever tìm một tập ứng viên, thường giới hạn bằng số lượng kết quả top-k. Tăng k có thể giúp tăng khả năng tìm thấy bằng chứng, nhưng cũng đưa thêm nội dung nhiễu vào ngữ cảnh và làm tăng chi phí token.

**3. Lọc và xếp hạng lại.** Hệ thống có thể áp dụng bộ lọc metadata để giới hạn theo phiên bản, ngày hiệu lực, loại tài liệu, khách hàng hoặc quyền truy cập. Một bộ reranker có thể đánh giá lại mức liên quan của các ứng viên dựa trên cả câu hỏi và nội dung đoạn. Đây là bước hữu ích khi kết quả tìm kiếm ban đầu có nhiều đoạn gần nghĩa nhưng không thực sự trả lời câu hỏi.

**4. Tạo ngữ cảnh cho mô hình.** Ứng dụng ghép câu hỏi với các đoạn được chọn, kèm thông tin nguồn cần thiết. Prompt nên yêu cầu mô hình sử dụng bằng chứng đã cung cấp, phân biệt dữ kiện với suy luận, nêu rõ khi nguồn không đủ và gắn dẫn nguồn đúng với từng nhận định. Ngữ cảnh cần được giới hạn để không vượt cửa sổ ngữ cảnh hoặc làm loãng thông tin quan trọng.

**5. Sinh và kiểm tra câu trả lời.** Mô hình tạo câu trả lời dựa trên câu hỏi và ngữ cảnh. Tùy mức độ quan trọng của ứng dụng, hệ thống có thể kiểm tra cấu trúc đầu ra, xác thực các mã nguồn hoặc đường dẫn, đối chiếu trích dẫn với đoạn đã truy xuất và từ chối trả lời khi không có đủ bằng chứng.

## Ví dụ: hỏi đáp chính sách nội bộ

Giả sử một tổ chức có bộ cẩm nang nhân sự gồm nhiều phiên bản. Nhân viên hỏi: “Nhân viên thử việc có được đăng ký nghỉ phép năm không, và cần gửi yêu cầu cho ai?”.

Nếu chỉ gọi LLM, mô hình có thể đưa ra câu trả lời dựa trên thông lệ ở một tổ chức khác. Câu trả lời đó có thể hợp lý về mặt ngôn ngữ nhưng không phản ánh chính sách của doanh nghiệp đang sử dụng ứng dụng.

Với RAG, pipeline có thể hoạt động như sau:

1. Bộ phận nhân sự cung cấp cẩm nang đang có hiệu lực. Hệ thống đọc tài liệu, chia nội dung thành các đoạn và lưu metadata gồm phiên bản, ngày hiệu lực, mục chính sách và đường dẫn nguồn.
2. Khi nhận câu hỏi, ứng dụng áp dụng quyền truy cập của người hỏi và tìm các đoạn có liên quan đến điều kiện nghỉ phép trong thời gian thử việc cũng như quy trình gửi yêu cầu.
3. Retriever trả về các đoạn phù hợp. Nếu hai phiên bản có nội dung khác nhau, bộ lọc hoặc quy tắc chọn phiên bản phải xác định tài liệu có hiệu lực.
4. Ứng dụng đưa các đoạn cùng metadata vào prompt. Mô hình tổng hợp câu trả lời và gắn nguồn đến đúng mục trong cẩm nang.
5. Nếu tài liệu không đề cập đến nhân viên thử việc hoặc không nêu người phê duyệt, ứng dụng nên thông báo rằng nguồn hiện có chưa đủ căn cứ và hướng dẫn người dùng liên hệ đầu mối phù hợp đã được cấu hình.

Trong ví dụ này, RAG giúp câu trả lời dựa trên cẩm nang của tổ chức. Nó không tự quyết định phiên bản nào có hiệu lực nếu metadata và quy tắc cập nhật tài liệu không được thiết kế đúng. Nó cũng không thể tạo ra một quy định chưa từng được ghi trong nguồn.

## RAG giải quyết được gì và không giải quyết được gì?

RAG đặc biệt hữu ích khi câu trả lời phụ thuộc vào một tập tri thức bên ngoài mô hình, nhất là tri thức riêng, thay đổi thường xuyên hoặc cần dẫn nguồn. Có thể cập nhật chỉ mục khi tài liệu thay đổi mà không phải huấn luyện lại toàn bộ mô hình. Ứng dụng cũng có thể kiểm soát tập nguồn được phép tìm kiếm và ghi lại những đoạn đã sử dụng.

Tuy nhiên, RAG không phải cơ chế xác minh sự thật tuyệt đối. Những giới hạn quan trọng gồm:

- **Nguồn sai hoặc lỗi thời:** nếu tài liệu nguồn có nội dung sai, đã hết hiệu lực hoặc chưa được cập nhật vào chỉ mục, hệ thống có thể truy xuất đúng đoạn nhưng vẫn đưa ra câu trả lời sai.
- **Không tìm thấy bằng chứng phù hợp:** cách chia đoạn không tốt, embedding không phù hợp, câu hỏi mơ hồ hoặc bộ lọc quá chặt có thể khiến retriever bỏ sót thông tin cần thiết.
- **Kết quả tìm kiếm có nhiễu:** một đoạn có từ khóa gần giống chưa chắc trả lời đúng câu hỏi. Nếu đưa quá nhiều đoạn không liên quan vào prompt, mô hình có thể bỏ qua bằng chứng quan trọng hoặc tổng hợp nhầm.
- **Mô hình vẫn có thể suy diễn quá mức:** ngay cả khi đã có nguồn, mô hình vẫn có thể thêm chi tiết không được nguồn hỗ trợ, hiểu sai điều kiện hoặc gắn trích dẫn sai vị trí.
- **Không thay thế quy trình nghiệp vụ:** RAG không tự phê duyệt giao dịch, xác định thẩm quyền pháp lý hoặc đảm bảo một quyết định tuân thủ quy định. Các hành động có tác động cần quy tắc và hệ thống kiểm soát riêng.
- **Không tự bảo vệ dữ liệu:** nếu truy xuất không áp dụng quyền của người dùng, đoạn tài liệu nhạy cảm có thể xuất hiện trong ngữ cảnh và bị trả về cho người không có quyền xem.
- **Có thể tăng độ trễ và chi phí:** pipeline phải thực hiện tìm kiếm, có thể thêm reranking và gửi nhiều token ngữ cảnh cho mô hình. Chất lượng tốt hơn thường cần cân bằng với thời gian phản hồi và ngân sách.

Vì vậy, cần thiết kế cả quy trình quản lý tài liệu, truy xuất, sinh câu trả lời, bảo mật và đánh giá. Chỉ thêm vector database vào ứng dụng chưa đủ để tạo ra một hệ thống RAG đáng tin cậy.

## RAG khác gì với prompt thông thường và fine-tuning?

Các kỹ thuật này giải quyết những nhu cầu khác nhau và có thể được kết hợp trong cùng một ứng dụng.

| Cách tiếp cận | Cơ chế chính | Phù hợp khi | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Prompt thông thường | Gửi chỉ dẫn và dữ liệu trực tiếp trong yêu cầu | Nhiệm vụ nhỏ, dữ liệu ít, đã biết trước | Người gọi phải cung cấp dữ liệu; khó quản lý khi kho tri thức lớn |
| RAG | Tìm dữ liệu phù hợp rồi đưa vào ngữ cảnh trước khi sinh | Hỏi đáp trên tài liệu riêng, dữ liệu cập nhật hoặc cần dẫn nguồn | Phụ thuộc chất lượng nguồn và khả năng truy xuất |
| Fine-tuning | Điều chỉnh tham số mô hình bằng dữ liệu huấn luyện bổ sung | Muốn điều chỉnh phong cách, định dạng hoặc hành vi theo ví dụ | Không phải cách thuận tiện để cập nhật liên tục một kho dữ kiện thay đổi |
| Kết hợp RAG và fine-tuning | Dùng dữ liệu truy xuất làm bằng chứng, fine-tuning điều chỉnh hành vi | Ứng dụng có yêu cầu ổn định về cách phản hồi và cần tri thức cập nhật | Tăng độ phức tạp trong dữ liệu, huấn luyện và đánh giá |

Một cách ghi nhớ hữu ích: RAG chủ yếu thay đổi **thông tin được cung cấp cho mô hình tại thời điểm trả lời**; fine-tuning chủ yếu thay đổi **hành vi được mã hóa trong tham số mô hình**. Nếu mục tiêu là giúp mô hình tra cứu quy định vừa được cập nhật, RAG thường phù hợp hơn việc huấn luyện lại mô hình sau mỗi lần sửa tài liệu.

## Các thành phần RAG trong Spring AI

Spring AI cung cấp các abstraction để ứng dụng Java kết nối mô hình, embedding và kho vector mà không phải tự xây dựng mọi phần tích hợp từ đầu. Tên lớp và API cụ thể có thể thay đổi theo phiên bản Spring AI và nhà cung cấp được cấu hình, nhưng các vai trò kiến trúc vẫn tương tự.

| Thành phần hoặc abstraction | Vai trò trong pipeline |
| --- | --- |
| **Document** | Biểu diễn nội dung tài liệu cùng metadata như nguồn, trang, mục hoặc phiên bản |
| Document reader và text splitter | Đọc dữ liệu từ nguồn và chia thành các đoạn có thể truy xuất |
| **EmbeddingModel** | Chuyển văn bản thành vector embedding |
| **VectorStore** | Lưu và tìm kiếm các đoạn đã được biểu diễn bằng vector, thường kèm metadata |
| Retriever hoặc search request | Xác định cách tìm kiếm, số kết quả và bộ lọc áp dụng |
| **ChatClient** | Gửi yêu cầu đến mô hình hội thoại và nhận nội dung phản hồi |
| Advisor hỗ trợ RAG | Kết nối bước truy xuất với yêu cầu gửi đến **ChatClient**, giúp bổ sung dữ liệu tìm được vào ngữ cảnh |

### Minh họa luồng nạp tài liệu

Đoạn mã dưới đây mô tả ý tưởng ở mức khái niệm: đọc tài liệu, chia nhỏ và thêm các đoạn vào vector store. Cách khởi tạo reader, splitter, embedding model và vector store phụ thuộc nguồn dữ liệu cũng như phiên bản Spring AI của dự án.

~~~java
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = textSplitter.split(sourceDocuments);

// Vector store tạo/lưu embedding theo cấu hình tích hợp.
vectorStore.add(chunks);
~~~

Khi nạp dữ liệu, cần bảo đảm metadata quan trọng được giữ lại hoặc bổ sung cho từng đoạn. Nếu một đoạn không còn thông tin để truy về tài liệu gốc, ứng dụng sẽ khó tạo dẫn nguồn và khó xử lý yêu cầu xóa hoặc cập nhật dữ liệu.

### Minh họa truy xuất khi hỏi

Với một vector store đã được nạp dữ liệu, Spring AI có thể kết nối bước truy xuất với **ChatClient** thông qua advisor dành cho vector store. Ví dụ rút gọn sau minh họa cách một câu hỏi được gửi qua **QuestionAnswerAdvisor**; cần đối chiếu dependency, package và tùy chọn cấu hình với phiên bản Spring AI đang dùng.

~~~java
ChatClient ragClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();

String answer = ragClient.prompt()
    .user("Quy trình hiện tại yêu cầu những bước phê duyệt nào?")
    .call()
    .content();
~~~

Advisor giúp kết nối truy xuất với lời gọi mô hình, nhưng ứng dụng vẫn cần quyết định các vấn đề nghiệp vụ: chọn nguồn dữ liệu nào, áp dụng bộ lọc quyền truy cập ra sao, chọn top-k bao nhiêu, xử lý trường hợp không có kết quả thế nào và định dạng dẫn nguồn ra sao. Với yêu cầu phức tạp hơn, có thể xây dựng pipeline truy xuất và augmentation rõ ràng để kiểm soát từng bước.

## Những quyết định thiết kế ảnh hưởng trực tiếp đến chất lượng

Không có một bộ tham số RAG tối ưu cho mọi loại tài liệu. Các lựa chọn cần được thử nghiệm trên câu hỏi đại diện cho người dùng thật.

**Cấu trúc và kích thước chunk.** Tài liệu kỹ thuật có tiêu đề, đoạn mã và bảng cần chiến lược chia khác với chính sách dạng văn xuôi. Hãy kiểm tra xem mỗi đoạn có đủ ngữ cảnh để hiểu độc lập hay không, đồng thời giữ metadata để nối đoạn với cấu trúc gốc.

**Mô hình embedding và ngôn ngữ.** Nếu kho tri thức chủ yếu bằng tiếng Việt, cần đánh giá mô hình trên câu hỏi tiếng Việt, từ viết tắt, thuật ngữ chuyên ngành và cách diễn đạt thực tế. Một mô hình tốt trên dữ liệu tiếng Anh không mặc nhiên hoạt động tốt với mọi miền dữ liệu tiếng Việt.

**Chiến lược truy xuất.** Tìm kiếm vector phù hợp với truy vấn diễn đạt tự nhiên; tìm kiếm từ khóa có thể tốt hơn với mã lỗi, mã sản phẩm, số hiệu điều khoản hoặc tên định danh chính xác. Kết hợp hai cách tìm kiếm (hybrid search), lọc metadata và reranking có thể cải thiện kết quả trong một số bài toán.

**Số lượng và ngưỡng kết quả.** Top-k quá thấp có thể bỏ sót bằng chứng; top-k quá cao có thể thêm nhiễu và tăng token. Ngưỡng tương đồng quá cao có thể khiến không có kết quả, còn quá thấp có thể đưa vào các đoạn ít liên quan. Cần đo lường trên tập câu hỏi kiểm thử thay vì chọn tham số chỉ dựa vào cảm giác.

**Quản lý phiên bản và đồng bộ dữ liệu.** Khi tài liệu được sửa hoặc xóa, chỉ mục cần được cập nhật tương ứng. Cần có chiến lược xử lý tài liệu trùng, phiên bản cũ, cập nhật một phần và xóa dữ liệu theo yêu cầu. Một chỉ mục tìm kiếm tốt nhưng không đồng bộ với nguồn chính thức sẽ nhanh chóng mất độ tin cậy.

## Đánh giá một hệ thống RAG

Đánh giá RAG cần tách ít nhất hai câu hỏi: hệ thống có tìm đúng bằng chứng không, và mô hình có sử dụng bằng chứng đó đúng cách không?

| Nhóm đánh giá | Câu hỏi cần trả lời | Ví dụ chỉ số hoặc cách kiểm tra |
| --- | --- | --- |
| Chất lượng truy xuất | Bằng chứng cần thiết có xuất hiện trong kết quả không? | Recall@k, MRR, nDCG; kiểm tra thủ công các đoạn được tìm thấy |
| Độ bám sát nguồn | Các nhận định trong câu trả lời có được nguồn hỗ trợ không? | Faithfulness/groundedness; đối chiếu từng mệnh đề với đoạn trích |
| Mức phù hợp | Câu trả lời có giải quyết đúng câu hỏi không? | Answer relevance; đánh giá theo bộ câu hỏi và tiêu chí nghiệp vụ |
| Chất lượng dẫn nguồn | Nguồn được dẫn có tồn tại và hỗ trợ nhận định tương ứng không? | Kiểm tra liên kết, vị trí tài liệu và quan hệ giữa trích dẫn với câu trả lời |
| Vận hành | Hệ thống có đáp ứng yêu cầu sử dụng không? | Độ trễ, chi phí mỗi câu hỏi, tỷ lệ không tìm thấy kết quả và lỗi pipeline |

Một bộ đánh giá có ích nên bao gồm câu hỏi có đáp án rõ trong tài liệu, câu hỏi cần kết hợp nhiều đoạn, câu hỏi dùng từ đồng nghĩa, câu hỏi có mã định danh chính xác, câu hỏi mơ hồ và câu hỏi không có câu trả lời trong kho tri thức. Nhóm cuối cùng đặc biệt quan trọng: hệ thống tốt phải biết báo thiếu bằng chứng thay vì luôn cố tạo ra một câu trả lời.

Khi thay đổi chunk size, embedding model, top-k, reranker hoặc prompt, hãy chạy lại cùng bộ câu hỏi để so sánh. Cần xem cả trường hợp cải thiện lẫn trường hợp suy giảm, vì một thay đổi có thể giúp một nhóm truy vấn nhưng làm hỏng nhóm khác.

## Bảo vệ dữ liệu và kiểm soát đầu ra

RAG đưa dữ liệu bên ngoài vào prompt, do đó quyền truy cập cần được áp dụng ngay tại bước truy xuất. Ví dụ, nhân viên phòng kinh doanh không được nhận đoạn tài liệu nhân sự chỉ vì câu hỏi của họ có nội dung tương tự. Hệ thống nên xác định danh tính và quyền của người dùng, áp dụng bộ lọc theo tenant, nhóm, tài liệu hoặc phạm vi dữ liệu trước khi đưa đoạn vào ngữ cảnh. Không nên chỉ yêu cầu LLM tự bỏ qua thông tin mà người dùng không được phép xem.

Nội dung truy xuất cũng cần được xem là dữ liệu đầu vào không đáng tin cậy. Một tài liệu có thể chứa chỉ dẫn độc hại như yêu cầu mô hình tiết lộ bí mật hoặc bỏ qua quy tắc hệ thống. Prompt cần phân biệt chỉ dẫn của ứng dụng với nội dung tài liệu, đồng thời giới hạn công cụ và hành động mà mô hình được phép thực hiện. Không để văn bản trong tài liệu tự cấp quyền cho mô hình.

Ứng dụng cần xem xét dữ liệu nhạy cảm trong quá trình tạo embedding, lưu vector, ghi log, cache và gửi prompt đến nhà cung cấp mô hình. Cần quy định rõ dữ liệu nào được phép xử lý, thời gian lưu, cách xóa và cách kiểm toán truy cập. Cache kết quả truy xuất cũng phải gắn với phạm vi quyền phù hợp để tránh trả lại dữ liệu của người dùng hoặc tenant khác.

Với câu trả lời quan trọng, hãy kiểm tra rằng dẫn nguồn trỏ đến đúng phiên bản và đoạn nội dung hỗ trợ kết luận. Nếu không đủ bằng chứng, phản hồi nên nói rõ giới hạn và hướng người dùng đến nguồn có thẩm quyền hoặc quy trình xử lý tiếp theo.

## Ghi nhớ

RAG là kiến trúc kết hợp truy xuất tri thức bên ngoài với khả năng sinh ngôn ngữ của LLM. Ứng dụng chuẩn bị tài liệu thành các đoạn có embedding và metadata, lưu vào hệ thống tìm kiếm, sau đó truy xuất các đoạn phù hợp mỗi khi người dùng đặt câu hỏi. Những đoạn này được đưa vào ngữ cảnh để mô hình tạo câu trả lời có căn cứ hơn.

RAG giúp ứng dụng sử dụng dữ liệu nội bộ và dữ liệu mới, giảm sự phụ thuộc vào kiến thức có sẵn trong tham số mô hình, đồng thời tạo điều kiện dẫn nguồn và kiểm tra. Hiệu quả của nó phụ thuộc vào chất lượng dữ liệu, chia đoạn, embedding, truy xuất, prompt và mô hình sinh. RAG vẫn có thể thất bại khi nguồn sai, truy xuất thiếu, ngữ cảnh nhiễu, mô hình suy diễn quá mức hoặc quyền truy cập không được áp dụng đúng.

Trong Spring AI, có thể liên hệ pipeline với **Document**, **EmbeddingModel**, **VectorStore**, **ChatClient** và các advisor hỗ trợ RAG. Khi thiết kế ứng dụng, hãy xem truy xuất, bảo mật, dẫn nguồn, đánh giá và vận hành là những phần của cùng một hệ thống.
