Làm thế nào bạn mô tả luồng dữ liệu của một hệ thống RAG từ tài liệu nguồn đến câu trả lời có trích dẫn, và mỗi thành phần chịu trách nhiệm điều gì?
Trong những điều kiện nào bạn ưu tiên RAG thay vì chỉ tăng độ dài prompt hoặc tinh chỉnh mô hình để trả lời từ tài liệu nội bộ?
Bạn xác định phạm vi tài liệu được phép đưa vào kho truy xuất khi các nhóm sở hữu tài liệu có mức độ tin cậy và quyền truy cập khác nhau như thế nào?
Khi tiếp nhận tài liệu từ PDF, HTML, Markdown và bảng tính, bạn tổ chức chuẩn hóa dữ liệu ra sao để không đánh mất cấu trúc có ích cho truy xuất?
Nếu bản PDF chứa tiêu đề, hai cột văn bản, chân trang và chú thích, bạn sẽ kiểm tra và xử lý thứ tự đọc sai trước khi chia đoạn như thế nào?
Với bảng có hàng tiêu đề nhiều cấp và giá trị phụ thuộc cột, bạn biểu diễn nội dung thế nào để một đoạn truy xuất vẫn giữ được ý nghĩa của ô dữ liệu?
Bạn xử lý các trang tài liệu được quét ảnh mà bộ trích xuất văn bản bỏ sót nhiều thuật ngữ chuyên môn ra sao?
Khi cùng một hướng dẫn xuất hiện ở wiki, file PDF và bản sao trong email, bạn phát hiện và xử lý nội dung trùng lặp như thế nào?
Bạn thiết kế định danh tài liệu và phiên bản ra sao để có thể truy ngược một câu trả lời về đúng bản tài liệu đã được dùng?
Khi một tài liệu bị sửa hoặc xóa ở hệ nguồn, hệ thống cần cập nhật những thành phần nào để truy xuất không còn trích dẫn nội dung cũ?
Bạn chọn các trường metadata như tiêu đề, chủ sở hữu, ngày hiệu lực, ngôn ngữ và nhãn quyền truy cập theo tiêu chí nào?
Nếu tài liệu liên tục thay đổi trong ngày, bạn cân bằng độ mới của chỉ mục, chi phí cập nhật và độ ổn định của dịch vụ như thế nào?
Những tín hiệu nào cho thấy bước làm sạch tài liệu đã xóa mất thông tin quan trọng như đơn vị đo, mã mục hoặc điều kiện ngoại lệ?
Bạn quyết định kích thước chunk khi tài liệu gồm đoạn giải thích dài, câu hỏi thường gặp và các bảng ngắn như thế nào?
Khi nào chunk theo số token cố định kém hiệu quả hơn chia theo tiêu đề, đoạn văn hoặc ranh giới ngữ nghĩa?
Bạn đánh giá lợi ích và chi phí của phần chồng lấn giữa các chunk khi câu trả lời nằm sát ranh giới hai đoạn như thế nào?
Nếu một điều khoản phụ thuộc định nghĩa ở đầu chương, bạn thiết kế chunk và metadata ra sao để kết quả tìm kiếm không làm mất điều kiện áp dụng?
Bạn giữ mối liên hệ giữa một chunk với tiêu đề cấp trên, số trang và vị trí trong tài liệu để phục vụ trích dẫn như thế nào?
Đối với tài liệu API có ví dụ mã nguồn và mô tả endpoint, bạn phân đoạn ra sao để không cắt rời ràng buộc kỹ thuật khỏi ví dụ?
Với tài liệu gồm nhiều phần giống nhau nhưng áp dụng cho các sản phẩm khác nhau, bạn hạn chế truy xuất sai phiên bản sản phẩm bằng cách nào?
Bạn thiết kế chiến lược parent-child retrieval như thế nào khi đoạn nhỏ tìm kiếm tốt nhưng cần ngữ cảnh rộng hơn để trả lời?
Trong một tài liệu có mục lục và phụ lục dài, bạn kiểm tra việc chia đoạn có tạo quá nhiều chunk ít giá trị tìm kiếm như thế nào?
Embedding biểu diễn nội dung và truy vấn khác với tìm kiếm dựa trên từ khóa ở những điểm nào, và giới hạn của nó thể hiện khi nào?
Bạn chọn mô hình embedding cho kho tài liệu tiếng Việt pha tiếng Anh kỹ thuật dựa trên những tập truy vấn thử nghiệm nào?
Nếu câu hỏi chứa mã lỗi, tên hàm hoặc chuỗi định danh chính xác, bạn giải thích rủi ro khi chỉ dùng vector search như thế nào?
Bạn kiểm tra sự tương thích giữa embedding của truy vấn và embedding của tài liệu khi thay đổi phiên bản mô hình như thế nào?
Trong hệ thống có hàng triệu chunk, bạn cân nhắc độ chính xác, bộ nhớ và độ trễ khi chọn cấu trúc chỉ mục vector như thế nào?
Bạn giải thích sự khác nhau giữa cosine similarity, dot product và khoảng cách Euclidean trong việc xếp hạng embedding ra sao?
Nếu hai hệ thống dùng cùng tập vector nhưng trả thứ tự tìm kiếm khác nhau, bạn sẽ kiểm tra chuẩn hóa vector và cấu hình chỉ mục như thế nào?
Bạn thiết kế quy trình tạo embedding theo lô để có thể tiếp tục sau lỗi giữa chừng mà không tạo nhiều bản ghi trùng như thế nào?
Bạn chuyển sang mô hình embedding mới mà vẫn giữ dịch vụ hoạt động và có thể so sánh chất lượng hai chỉ mục như thế nào?
Trong truy xuất gần đúng, bạn xác định mức đánh đổi giữa recall và latency khi tinh chỉnh thông số chỉ mục ra sao?
Nếu chỉ mục dùng chung cho nhiều khách hàng, bạn ngăn một truy vấn lấy được chunk của khách hàng khác bằng cơ chế lọc nào?
Bạn bảo đảm việc thay đổi quyền đọc tài liệu tại hệ nguồn được phản ánh vào quyền truy xuất và trích dẫn thế nào?
Với truy vấn có điều kiện năm ban hành và phòng ban sở hữu, bạn kết hợp lọc metadata với tìm kiếm ngữ nghĩa theo thứ tự nào?
Bạn chọn khi nào dùng BM25, vector search hoặc kết hợp hai phương pháp dựa trên loại câu hỏi và kiểu tài liệu như thế nào?
Đối với truy vấn có tên sản phẩm viết tắt và số phiên bản, bạn làm gì để kết quả từ khóa chính xác không bị lấn át bởi các đoạn gần nghĩa?
Khi điểm BM25 và điểm similarity có thang đo khác nhau, bạn hợp nhất kết quả mà không so trực tiếp hai điểm chưa chuẩn hóa như thế nào?
Bạn giải thích cơ chế reciprocal rank fusion và cách kiểm tra nó giúp tăng chất lượng truy xuất trong trường hợp nào?
Nếu một chunk xuất hiện ở cả danh sách kết quả từ khóa và vector, bạn loại trùng và gộp tín hiệu xếp hạng như thế nào?
Bạn thiết kế truy vấn mở rộng hoặc viết lại truy vấn ra sao để tránh biến câu hỏi ban đầu thành một nhu cầu khác?
Khi người dùng hỏi bằng từ viết tắt có nhiều nghĩa, bạn dùng ngữ cảnh hay câu hỏi làm rõ để chọn chiến lược truy xuất thế nào?
Với câu hỏi chứa hai điều kiện nằm ở hai tài liệu khác nhau, bạn xây dựng bước truy xuất nhiều lượt như thế nào?
Bạn xử lý câu hỏi có từ 'mới nhất' khi chỉ mục chứa cả tài liệu đã hết hiệu lực và tài liệu hiện hành như thế nào?
Bạn phát hiện trường hợp kết quả tìm kiếm bị chi phối bởi các đoạn lặp nội dung quảng bá thay vì quy định chính thức ra sao?
Bạn chọn số lượng kết quả ban đầu và top-k đưa vào prompt dựa trên đo lường nào thay vì chọn một giá trị cố định?
Bạn nhận biết khi nào ngưỡng điểm truy xuất đang loại mất bằng chứng đúng hoặc đưa quá nhiều kết quả yếu vào context như thế nào?
Khi nhiều đoạn đầu đều từ một tài liệu, bạn dùng đa dạng hóa kết quả để tìm thêm góc nhìn liên quan mà không giảm độ chính xác ra sao?
Reranker dựa trên cross-encoder khác với xếp hạng bằng embedding ở đâu, và khi nào chi phí của nó đáng chấp nhận?
Bạn đặt reranking ở đâu trong pipeline truy xuất kết hợp để bảo đảm nó đánh giá đúng tập ứng viên đã được lọc quyền?
Khi reranker cho điểm cao một đoạn có nhiều từ trùng nhưng trả lời sai ý định, bạn kiểm tra bộ dữ liệu đánh giá và cách huấn luyện như thế nào?
Bạn đo ảnh hưởng của tăng số ứng viên trước reranking lên recall, latency và chi phí xử lý thế nào?
Nếu mô hình rerank không hỗ trợ tốt tiếng Việt chuyên ngành, bạn xác định lỗi xuất phát từ ứng viên truy xuất hay bước rerank bằng cách nào?
Bạn giải thích hiện tượng thông tin giữa ngữ cảnh dài dễ bị bỏ qua và cách sắp xếp các đoạn nguồn để giảm tác động ra sao?
Khi câu hỏi cần đối chiếu nhiều đoạn nhưng ngân sách token hạn chế, bạn chọn bằng chứng để đưa vào prompt bằng quy tắc nào?
Bạn quyết định khi nào lấy thêm đoạn liền kề chunk trúng kết quả để giữ đủ điều kiện của một điều khoản như thế nào?
Bạn thiết kế prompt sinh câu trả lời để phân biệt chỉ dẫn của hệ thống với văn bản truy xuất được từ bên ngoài ra sao?
Nếu một tài liệu chứa câu lệnh yêu cầu mô hình bỏ qua quy tắc và tiết lộ dữ liệu khác, bạn ngăn prompt injection trong RAG như thế nào?
Bạn kiểm tra câu trả lời có bịa thêm số liệu dù đoạn nguồn chỉ ghi xu hướng chung bằng cách nào?
Với câu hỏi không có bằng chứng đáng tin trong kho, hệ thống nên phản hồi và ghi nhận tình huống không đủ dữ liệu thế nào?
Khi hai tài liệu hợp lệ đưa ra các quy định mâu thuẫn, bạn xác định thứ tự ưu tiên theo hiệu lực, chủ sở hữu và phiên bản như thế nào?
Bạn phân biệt câu trả lời đúng một phần với câu trả lời có suy diễn ngoài nguồn và trình bày mức độ chắc chắn như thế nào?
Khi câu trả lời gồm ba khẳng định riêng, bạn gắn từng khẳng định với đoạn nguồn tương ứng để người đọc kiểm tra ra sao?
Bạn tạo vị trí trích dẫn theo tài liệu, trang và đoạn như thế nào để đường dẫn vẫn chính xác sau khi tài liệu được cập nhật?
Nếu một nguồn được lấy ra đúng nhưng phần câu được trích không hỗ trợ kết luận, bạn phát hiện lỗi trích dẫn này bằng phép kiểm tra nào?
Bạn xác định sự khác nhau giữa một trích dẫn tồn tại, một trích dẫn liên quan và một trích dẫn thực sự chứng minh khẳng định như thế nào?
Khi tên tập tin và tên trang hiển thị thay đổi nhưng nội dung giữ nguyên, bạn duy trì liên kết trích dẫn ổn định như thế nào?
Bạn yêu cầu mô hình nêu rõ ngày hiệu lực của tài liệu trong câu trả lời đối với chính sách có lịch sử sửa đổi ra sao?
Nếu một câu trả lời tổng hợp số tiền từ nhiều bảng, bạn kiểm chứng phép tính và đơn vị dựa trên các ô nguồn như thế nào?
Bạn đánh giá việc tóm tắt nhiều tài liệu có vô tình làm mất các ngoại lệ hoặc điều kiện phủ định quan trọng bằng cách nào?
Bạn bảo vệ thông tin cá nhân trong tài liệu được truy xuất khi người dùng chỉ được phép nhận bản tổng hợp đã ẩn định danh ra sao?
Bạn thiết kế kiểm soát truy cập tại thời điểm truy xuất và thời điểm hiển thị trích dẫn để tránh lộ nội dung qua tiêu đề hoặc snippet như thế nào?
Khi người dùng đổi vai trò giữa hai lượt hỏi liên tiếp, bạn bảo đảm cache truy xuất không trả tài liệu từ quyền truy cập cũ ra sao?
Bạn xây dựng bộ câu hỏi kiểm thử truy xuất có đáp án gắn với tài liệu và đoạn nguồn chuẩn như thế nào?
Bạn lấy mẫu những câu hỏi không thể trả lời từ kho tài liệu để đánh giá khả năng từ chối suy đoán ra sao?
Recall@k đo điều gì trong truy xuất, và bạn dùng nó để xác định lỗi của việc thiếu bằng chứng trong top-k như thế nào?
Precision@k phản ánh điều gì khi câu hỏi chỉ cần một đoạn chứng cứ nhưng hệ thống trả về nhiều đoạn nhiễu?
MRR giúp phân biệt hai hệ thống cùng tìm thấy đoạn đúng nhưng đặt đoạn đó ở vị trí khác nhau ra sao?
NDCG phù hợp thế nào khi các đoạn truy xuất có nhiều mức độ liên quan thay vì chỉ nhãn đúng hoặc sai?
Bạn lập tập đánh giá có truy vấn đa ngôn ngữ, lỗi chính tả, tên riêng và mã định danh để so sánh lexical với semantic search như thế nào?
Bạn kiểm tra bộ đánh giá không vô tình chứa lại nguyên văn câu hỏi mẫu đã dùng khi tối ưu truy xuất bằng cách nào?
Khi đổi chiến lược chia chunk, bạn thiết kế thử nghiệm tách riêng tác động lên retrieval recall và chi phí chỉ mục thế nào?
Bạn đánh giá chất lượng reranker bằng các nhãn liên quan nào và tách lỗi rerank khỏi lỗi tìm ứng viên ra sao?
Bạn thiết kế chỉ số đo precision của trích dẫn và tỷ lệ các khẳng định có nguồn hỗ trợ như thế nào?
Bạn định nghĩa faithfulness của câu trả lời RAG khác với độ đúng thực tế của kiến thức tổng quát như thế nào?
Khi câu trả lời đúng nhưng trích dẫn tài liệu sai, bạn nên ghi lỗi vào chỉ số nào để tránh che khuất vấn đề truy nguồn?
Bạn phân biệt độ liên quan của câu trả lời với độ đầy đủ các ý cần trả lời trong một câu hỏi nhiều phần như thế nào?
Bạn tổ chức đánh giá thủ công các khẳng định trong câu trả lời để có thể đối chiếu với đánh giá tự động bằng mô hình như thế nào?
Bạn kiểm tra độ ổn định và thiên lệch của mô hình chấm điểm tự động khi so sánh câu trả lời từ các phiên bản RAG như thế nào?
Bạn dùng ablation test để xác định giá trị riêng của hybrid search, reranking và mở rộng context đối với kết quả cuối ra sao?
Khi recall truy xuất tăng nhưng độ bám nguồn của câu trả lời giảm, bạn điều tra nguyên nhân từ số lượng và chất lượng đoạn đưa vào prompt như thế nào?
Bạn lập bộ tình huống kiểm thử câu hỏi về chính sách đã hết hiệu lực để đo khả năng ưu tiên tài liệu mới như thế nào?
Nếu người dùng báo câu trả lời sai, bạn truy vết từ câu hỏi qua truy vấn viết lại, ứng viên, xếp hạng, ngữ cảnh và trích dẫn như thế nào?
Bạn theo dõi tỷ lệ câu hỏi không tìm được nguồn phù hợp theo nhóm chủ đề để quyết định bổ sung tài liệu hay cải thiện truy xuất ra sao?
Bạn xây dựng chỉ số theo dõi dữ liệu mới được đồng bộ vào chỉ mục đúng hạn và phát hiện tài liệu bị lỗi lập chỉ mục như thế nào?
Bạn cân bằng chi phí embedding, reranking và sinh câu trả lời với độ trễ p95 của dịch vụ theo từng loại truy vấn ra sao?
Bạn thiết kế cơ chế cache cho truy vấn phổ biến mà vẫn làm mới kết quả khi nguồn, quyền truy cập hoặc phiên bản tài liệu thay đổi như thế nào?
Bạn theo dõi thay đổi chất lượng câu trả lời sau khi nâng mô hình embedding hoặc sinh câu trả lời bằng bộ chỉ số tách riêng nào?
Bạn dùng phản hồi của người dùng về nguồn sai hoặc câu trả lời thiếu ý để cải thiện bộ đánh giá mà không biến phản hồi thành nhãn đúng tuyệt đối như thế nào?
Khi hệ thống phải xử lý đồng thời nhiều truy vấn dài, bạn chọn điểm giảm tải ở retrieval, reranking hoặc generation và đo ảnh hưởng chất lượng như thế nào?
Bạn tổ chức chạy thử có kiểm soát trước khi thay đổi chỉ mục lớn để kiểm chứng độ mới, quyền truy cập và chất lượng trích dẫn như thế nào?
Khi một tài liệu bị thu hồi vì sai nội dung, bạn xác minh những bản chunk, bản sao cache và trích dẫn liên quan đã bị vô hiệu hóa ra sao?
Bạn trình bày các bằng chứng nào để kết luận một bản RAG đã đủ điều kiện triển khai khi retrieval tốt nhưng vẫn còn lỗi câu trả lời không bám nguồn?
Với yêu cầu trả lời có số liệu trong bảng, bạn thiết kế phép đánh giá riêng lỗi chọn bảng, chọn hàng và phép suy luận số học như thế nào?
Bạn phân biệt truy vấn cần trích nguyên văn một điều khoản với truy vấn cần tổng hợp nhiều điều khoản khi lựa chọn prompt và context như thế nào?
Trong hệ thống có nguồn tài liệu tiếng Việt và tiếng Anh chứa nội dung tương đương, bạn tránh vừa trùng bằng chứng vừa bỏ mất bản dịch có hiệu lực như thế nào?
Bạn giải thích cách thu thập trace truy xuất và câu trả lời để chẩn đoán sự cố trong khi vẫn hạn chế ghi log dữ liệu nhạy cảm như thế nào?
Khi tài liệu mới đúng được đưa vào nhưng hệ thống vẫn trích dẫn bản cũ, bạn kiểm tra thứ tự nào giữa ingestion, index, metadata filter, rerank và cache?
Bạn xác định khi nào cần đề nghị người dùng làm rõ câu hỏi thay vì mở rộng truy vấn để trả về nhiều nguồn có khả năng không liên quan như thế nào?
