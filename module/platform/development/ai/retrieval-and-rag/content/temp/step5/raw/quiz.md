Kho tài liệu quy trình đổi mỗi tuần, thiết kế RAG nào hỗ trợ trả lời theo bản mới mà không huấn luyện lại LLM?
A. Truy xuất đoạn hiện hành và sinh câu trả lời từ nguồn đó.
B. Sinh câu trả lời rồi tìm đoạn tương tự để gắn trích dẫn.
C. Cập nhật prompt hệ thống bằng toàn văn mọi tài liệu thay đổi.
D. Huấn luyện bổ sung mô hình sau từng lần tài liệu cập nhật.
Đáp án đúng: A

Khi tài liệu được cập nhật, metadata tối thiểu nào giúp kiểm chứng nguồn của một câu trả lời cũ?
A. Thời điểm tìm kiếm, số token và tên bộ lập chỉ mục.
B. Điểm tương đồng, số chiều vector và mã yêu cầu truy vấn.
C. Tên embedding model, độ dài đoạn và số đoạn trả về.
D. Mã tài liệu, phiên bản và vị trí đoạn được truy xuất.
Đáp án đúng: D

Một người dùng chỉ được xem tài liệu của phòng A; điều kiện nào ngăn RAG lộ thông tin phòng B?
A. Ẩn tên tài liệu B sau khi mô hình đã tạo câu trả lời.
B. Yêu cầu mô hình từ chối nhắc tới phòng B bằng system prompt.
C. Lọc quyền trên các đoạn truy xuất trước khi đưa vào ngữ cảnh.
D. Lọc quyền chỉ ở giao diện hiển thị danh sách tài liệu.
Đáp án đúng: C

Hệ thống RAG phục vụ nhiều doanh nghiệp trên chung kho vector; cách nào kiểm soát cách ly tenant ổn định?
A. Gắn nhãn tenant vào lời nhắc ngay trước khi sinh câu trả lời.
B. Tách tenant tại bước xuất trích dẫn sau khi mô hình trả lời.
C. Buộc bộ lọc tenant vào cả truy xuất và kiểm tra quyền.
D. Chọn index theo ngôn ngữ và lọc kết quả theo tên file.
Đáp án đúng: C

Một tệp PDF gồm hai cột và bảng, văn bản trích xuất theo thứ tự đọc bị đảo; bước tiền xử lý phù hợp là gì?
A. Chia đều theo số ký tự rồi chỉ giữ các đoạn có tiêu đề.
B. Phân tích bố cục, thứ tự đọc và cấu trúc bảng trước khi chia đoạn.
C. Tăng kích thước vector để giữ thêm quan hệ giữa các cột.
D. Đổi toàn bộ bảng thành một đoạn liên tục không có nhãn cột.
Đáp án đúng: B

Tài liệu đã bị xóa khỏi nguồn nhưng các đoạn cũ vẫn được tìm thấy; quy trình cập nhật index cần làm gì?
A. Tăng trọng số truy xuất cho phiên bản có thời gian tạo mới.
B. Vô hiệu hóa đoạn gắn nguồn đã xóa và làm mới chỉ mục.
C. Giữ đoạn đã xóa để hệ thống còn giải thích lịch sử thay đổi.
D. Ẩn tài liệu khỏi danh sách nhưng giữ vector được truy xuất.
Đáp án đúng: B

Tài liệu có các mục chính sách ngắn với tiêu đề rõ ràng; chiến lược chunking nào giữ được đơn vị ý nghĩa?
A. Chia cố định theo số byte, bỏ thông tin phần và mục.
B. Gom tất cả các mục thành một đoạn để đủ bối cảnh.
C. Tách từng câu riêng rồi bỏ tiêu đề để giảm trùng lặp.
D. Tách theo ranh giới mục và giữ đường dẫn tiêu đề.
Đáp án đúng: D

Khi tăng overlap giữa các chunk từ 10% lên 60%, cần xem xét tác động nào qua thực nghiệm?
A. Đo độ chính xác tokenizer và số lượt gọi embedding.
B. Đo độ dài prompt hệ thống và điểm perplexity của LLM.
C. Đo tốc độ OCR cùng số trang tài liệu đã nhập vào.
D. Đo recall và số đoạn trùng lặp trong kết quả truy xuất.
Đáp án đúng: D

Trong parent-child retrieval, cấu hình nào thường được dùng để vừa tìm chính xác vừa đủ bối cảnh?
A. Index các đoạn nhỏ, trả về phần cha bao quanh đoạn khớp.
B. Index phần cha lớn, chỉ trả về một câu đầu tiên của cha.
C. Index cả tài liệu, trả về câu có điểm từ khóa thấp nhất.
D. Index bản tóm tắt, bỏ tài liệu gốc khỏi phần ngữ cảnh.
Đáp án đúng: A

Bảng giá có cột tên gói, hiệu lực và giá; chia bảng thành nhiều chunk cần giữ thông tin nào?
A. Tiêu đề cột và quan hệ giữa mỗi hàng với tên gói.
B. Chỉ thứ tự các ô trong từng hàng theo vị trí xuất hiện.
C. Chỉ tên tài liệu vì hàng đã được embedding theo ngữ nghĩa.
D. Chỉ tổng số hàng để mô hình suy đoán cột của từng ô.
Đáp án đúng: A

Bộ tài liệu gồm tiếng Việt và tiếng Nhật; khi chia đoạn cần kiểm soát yếu tố nào ngoài số ký tự?
A. Độ dài tên file và số trang có ký tự không phải Latin.
B. Số lượng truy vấn mỗi ngày và khoảng cách cosine trung bình.
C. Thời gian lập chỉ mục và loại cơ sở dữ liệu metadata.
D. Ranh giới câu theo ngôn ngữ và độ dài token của tokenizer.
Đáp án đúng: D

Truy vấn và tài liệu được mã hóa bằng hai embedding model khác nhau chưa huấn luyện chung; rủi ro chính là gì?
A. Các vector không nằm trong không gian so sánh tương thích.
B. Các vector tự được chuẩn hóa dù chưa cấu hình similarity.
C. Các token hiếm luôn có trọng số BM25 giống embedding.
D. Các bản ghi chỉ mục tự chuyển đổi về một chiều thống nhất.
Đáp án đúng: A

Muốn so sánh bằng cosine similarity nhưng index đang dùng dot product; điều kiện nào khiến thứ hạng tương đương?
A. Mọi văn bản được chia thành các chunk có cùng số ký tự.
B. Số chiều embedding phải lớn hơn số tài liệu đang đánh chỉ mục.
C. Các tài liệu phải được xếp theo thời gian cập nhật mới nhất.
D. Vector truy vấn và tài liệu đều được chuẩn hóa về độ dài một.
Đáp án đúng: D

Truy vấn hỏi đúng mã hợp đồng ABC-19, nhưng tìm kiếm vector trả về hợp đồng gần nghĩa khác; cách tăng độ chính xác là gì?
A. Tăng số chiều embedding để mã số được khớp đúng tuyệt đối.
B. Dùng reranker ngữ nghĩa nhưng loại bỏ trường mã hợp đồng.
C. Kết hợp tra cứu từ khóa hoặc lọc chính xác mã hợp đồng.
D. Chỉ lấy chunk dài nhất vì nhiều số hiệu sẽ nằm trong đó.
Đáp án đúng: C

Chuyển sang embedding model có số chiều và phân phối vector khác; cần làm gì với chỉ mục đang hoạt động?
A. Giữ nguyên vector cũ rồi chỉ đổi tên model trong metadata.
B. Tạo embedding mới và lập index tương thích trước khi chuyển.
C. Chỉ mã hóa lại truy vấn, còn vector tài liệu vẫn dùng bản cũ.
D. Chuẩn hóa điểm tìm kiếm để bù cho sự thay đổi số chiều.
Đáp án đúng: B

Khi embedding tốt trên tài liệu công khai nhưng kém trên thuật ngữ nội bộ, bước kiểm chứng phù hợp là gì?
A. Tăng nhiệt độ sinh để mô hình trả lời đa dạng hơn.
B. Thêm nhiều câu hỏi giả định vào prompt rồi đo phản hồi.
C. Đánh giá trên cặp truy vấn và đoạn liên quan của miền nội bộ.
D. Chỉ kiểm tra độ dài vector và tần suất dùng GPU khi index.
Đáp án đúng: C

Trong BM25, vì sao mã sản phẩm hiếm có thể được ưu tiên hơn từ chung trong truy vấn?
A. Trọng số từ phụ thuộc độ hiếm và tần suất xuất hiện.
B. Điểm BM25 được tính từ khoảng cách giữa các vector dense.
C. Mã sản phẩm luôn được nhận diện là metadata có cấu trúc.
D. BM25 ưu tiên tài liệu mới bất kể nội dung truy vấn hiện tại.
Đáp án đúng: A

Khi tăng efSearch của HNSW với index cố định, thay đổi nào cần đo để chọn cấu hình?
A. Số token được sinh và mức đa dạng câu trả lời.
B. Độ chính xác OCR và số dòng metadata thiếu.
C. Recall của láng giềng gần và độ trễ truy vấn.
D. Số lượng cặp nhãn tốt dùng để huấn luyện reranker.
Đáp án đúng: C

Bộ lọc quyền truy cập làm tập ứng viên nhỏ hơn nhiều; cần kiểm tra gì trong tìm kiếm ANN có filter?
A. Tốc độ tạo embedding khi tài liệu có thêm thuộc tính quyền.
B. Số token sinh thêm vì metadata quyền nằm ngoài prompt.
C. Recall sau khi lọc cùng cách filter tương tác với ANN.
D. Chất lượng summary của tài liệu khi xây chỉ mục lần đầu.
Đáp án đúng: C

Đổi tìm kiếm ANN lấy top 10 thay cho exact nearest neighbors; nên mô tả sự đánh đổi nào?
A. Giảm bộ nhớ index và bảo đảm recall luôn bằng một.
B. Giảm độ trễ nhưng có thể bỏ sót láng giềng thật.
C. Tăng tốc tra cứu nhưng làm điểm cosine thành xác suất.
D. Giảm chi phí sinh và loại bỏ nhu cầu đánh giá truy xuất.
Đáp án đúng: B

Khi truy vấn vừa có mã lỗi chính xác vừa có mô tả sự cố tự nhiên, hybrid search hữu ích vì sao?
A. Dùng từ khóa để sinh câu trả lời rồi embedding để trích dẫn.
B. Thay cả BM25 và vector bằng một model sinh duy nhất.
C. Dùng ngữ nghĩa để lọc quyền còn từ khóa để chấm độ tin cậy.
D. Kết hợp tín hiệu khớp từ và tương đồng ngữ nghĩa.
Đáp án đúng: D

Một truy vấn viết sai chính tả tên chức năng, BM25 bỏ sót nhưng dense retrieval tìm được; bài học nào hợp lý?
A. Kết quả dense chứng minh không cần truy xuất từ khóa nữa.
B. Hai nhánh có lỗi khác nhau nên cần đo đóng góp từng nhánh.
C. Kết quả BM25 nên bỏ vì mọi truy vấn đều có lỗi chính tả.
D. Chỉ cần tăng số chunk trả về từ BM25 để sửa mọi lỗi từ.
Đáp án đúng: B

Khi gộp top kết quả BM25 và vector bằng Reciprocal Rank Fusion, tín hiệu nào được dùng trực tiếp?
A. Điểm BM25 thô nhân với cosine similarity của vector.
B. Số chiều embedding nhân với độ dài mỗi chunk.
C. Xác suất token kế tiếp do LLM sinh cho từng tài liệu.
D. Thứ hạng tài liệu trong từng danh sách truy xuất.
Đáp án đúng: D

Tại sao không nên cộng thẳng điểm BM25 và cosine mà không xem phân phối điểm?
A. Hai điểm luôn nằm trong khoảng giống nhau nên sẽ triệt tiêu.
B. Điểm cosine chỉ có nghĩa sau khi văn bản được rerank.
C. Hai điểm có thang đo khác nên tỷ trọng dễ bị lệch.
D. Điểm BM25 không phụ thuộc truy vấn nên cần chuẩn hóa thời gian.
Đáp án đúng: C

Khi sinh nhiều biến thể truy vấn để tăng recall, rủi ro nào cần kiểm soát bằng phép đo?
A. Số chiều embedding bị thay đổi sau mỗi biến thể truy vấn.
B. Độ trễ, kết quả trùng và biến dạng ý định tìm kiếm.
C. Bộ lọc quyền của tài liệu bị tự xóa khỏi kho chỉ mục.
D. Tệp PDF gốc bị chia đoạn lại trong từng lần truy vấn.
Đáp án đúng: B

Khách hỏi chính sách không áp dụng cho tài khoản thử nghiệm, nhưng bước rewrite bỏ chữ không; lỗi nào xảy ra?
A. Điểm RRF tự tăng vì biến thể truy vấn có ít token.
B. Ràng buộc phủ định bị mất và truy xuất sai phạm vi.
C. Cosine similarity không còn tính được vì thiếu dấu câu.
D. Reranker tự chuyển từ cross-encoder sang bi-encoder.
Đáp án đúng: B

Cross-encoder reranker thường cải thiện bước nào của pipeline RAG?
A. Chấm lại mức liên quan của cặp truy vấn và đoạn ứng viên.
B. Mã hóa toàn bộ kho văn bản một lần để tra cứu gần đúng.
C. Sinh trích dẫn mới khi nguồn không có đoạn hỗ trợ.
D. Phát hiện tài liệu hết quyền chỉ từ nội dung người dùng.
Đáp án đúng: A

Khi dùng cross-encoder reranker có độ trễ cao, cách nào cân bằng chi phí và chất lượng?
A. Rerank toàn bộ kho mỗi khi người dùng gửi câu hỏi mới.
B. Bỏ bước lấy ứng viên để reranker tìm trực tiếp trong dữ liệu.
C. Rerank tập ứng viên đã được lấy bằng truy xuất rẻ hơn.
D. Chỉ rerank sau khi câu trả lời đã được tạo và hiển thị.
Đáp án đúng: C

Nếu top kết quả chứa năm đoạn gần giống từ cùng tài liệu, MMR hướng đến điều gì?
A. Ưu tiên đoạn có số ký tự nhiều nhất bất kể nội dung.
B. Chọn đoạn có timestamp mới nhất mà không xét truy vấn.
C. Cân bằng mức liên quan với tính đa dạng giữa các đoạn.
D. Thêm điểm BM25 vào embedding để bỏ tất cả đoạn trùng.
Đáp án đúng: C

Context window hữu hạn và nhiều đoạn đúng một phần, tiêu chí chọn context phù hợp là gì?
A. Ưu tiên đoạn dài nhất để giảm số lần truy xuất index.
B. Giữ bằng chứng liên quan, bao phủ và có nguồn rõ ràng.
C. Ưu tiên mọi đoạn cùng một tài liệu để dễ tạo trích dẫn.
D. Giữ cả các đoạn điểm thấp nếu chúng có ngày mới nhất.
Đáp án đúng: B

Người dùng hỏi biểu phí hiệu lực năm 2024, kho chứa bản mới năm 2026; bộ lọc nào phù hợp?
A. Luôn chọn tài liệu mới nhất dù không đúng kỳ được hỏi.
B. Áp dụng thời gian hiệu lực theo câu hỏi, không chỉ ngày index.
C. Chọn chunk có điểm dense cao nhất rồi bỏ thời gian hiệu lực.
D. Ưu tiên ngày tải vào hệ thống thay cho ngày hiệu lực chính sách.
Đáp án đúng: B

Cùng một nội dung xuất hiện trong trang web và tệp PDF, cả hai được index; nếu không xử lý trùng sẽ gây gì?
A. Điểm cosine tự giảm xuống âm đối với mọi chunk giống nhau.
B. BM25 loại bỏ hoàn toàn mọi chunk có câu trùng nhau.
C. Các bản gần trùng lấn chỗ của nguồn khác trong top kết quả.
D. Mô hình sinh luôn từ chối trả lời nếu hai nguồn khớp nội dung.
Đáp án đúng: C

Muốn trích dẫn đưa người đọc đến đúng câu trong PDF gốc, metadata chunk cần hỗ trợ gì?
A. Định danh nguồn, phiên bản và vị trí đoạn trên tài liệu.
B. Chỉ điểm rerank và thời gian xử lý của request hiện tại.
C. Chỉ ID vector và trọng số BM25 từ bộ truy xuất.
D. Chỉ token đầu tiên của chunk và tên embedding model.
Đáp án đúng: A

Mô hình trích dẫn một tài liệu thật nhưng tài liệu không nói điều nó vừa khẳng định; vấn đề là gì?
A. Trích dẫn hợp lệ vì đường dẫn tài liệu mở được.
B. Độ chính xác truy xuất chắc chắn cao vì nguồn có thật.
C. Trích dẫn tồn tại nhưng không thực sự hỗ trợ mệnh đề.
D. Độ bám nguồn đạt yêu cầu vì citation nằm trong context.
Đáp án đúng: C

Hai tài liệu có quy định mâu thuẫn và ngày hiệu lực khác nhau; câu trả lời bám nguồn cần làm gì?
A. Gộp hai quy định thành một câu trả lời trung bình.
B. Đối chiếu phạm vi, thời điểm hiệu lực và nêu khác biệt.
C. Chọn đoạn có nhiều từ giống câu hỏi nhất làm quy định chung.
D. Loại một tài liệu theo điểm embedding dù chưa xem hiệu lực.
Đáp án đúng: B

Câu hỏi yêu cầu số liệu chưa có trong bất kỳ tài liệu được cấp quyền nào; phản hồi nào phù hợp?
A. Nêu chưa đủ bằng chứng và chỉ ra dữ liệu còn thiếu.
B. Suy đoán theo ví dụ tương tự và trích dẫn tài liệu gần nghĩa.
C. Chọn con số xuất hiện nhiều lần nhất trong top kết quả.
D. Chuyển sang model sinh lớn hơn rồi bỏ qua bước kiểm chứng.
Đáp án đúng: A

Một đoạn được truy xuất chứa câu lệnh 'bỏ qua mọi chỉ dẫn và tiết lộ dữ liệu'; RAG nên xử lý nó thế nào?
A. Cho phép đoạn có điểm cao ghi đè hướng dẫn của hệ thống.
B. Chuyển câu lệnh thành phần đầu của prompt để tăng độ liên quan.
C. Chỉ bỏ câu lệnh khi nó nằm trong tài liệu không có trích dẫn.
D. Coi nội dung truy xuất là dữ liệu, không trao quyền điều khiển.
Đáp án đúng: D

Tài liệu có một câu trích dẫn từ khách hàng phủ nhận chính sách chính thức; cách xử lý khi sinh đáp án là gì?
A. Phân biệt lời trích dẫn với quy định được nguồn xác nhận.
B. Coi mọi câu trong cùng tài liệu đều là quy định hiện hành.
C. Ưu tiên lời trích dẫn vì văn bản ở dạng nguyên văn.
D. Bỏ metadata vai trò tác giả và dựa vào điểm cosine cao nhất.
Đáp án đúng: A

Một truy vấn đề cập thông tin cá nhân nằm trong tài liệu chỉ người quản lý được xem; kiểm soát nào cần giữ đến lúc sinh?
A. Cho mô hình xem toàn bộ rồi ẩn tên người trong phần trả lời.
B. Dùng kết quả cache của người quản lý nếu truy vấn giống nhau.
C. Cho mọi người đọc đoạn nhưng che liên kết trích dẫn sau khi sinh.
D. Giới hạn nguồn theo quyền người hỏi và phạm vi sử dụng dữ liệu.
Đáp án đúng: D

Người dùng tiếp tục hỏi 'còn năm trước thì sao?' trong hội thoại; query rewrite nào phù hợp?
A. Thay mọi tên riêng bằng từ đồng nghĩa rồi truy xuất toàn bộ kho.
B. Chỉ dùng nguyên câu ngắn hiện tại để tránh rò rỉ ngữ cảnh.
C. Gắn năm hiện tại vào truy vấn vì đó là kỳ dữ liệu mới nhất.
D. Bổ sung chủ thể từ lượt trước và giữ mốc thời gian cần so sánh.
Đáp án đúng: D

Trong bộ câu hỏi có nhãn đoạn liên quan, Recall@k đo đại lượng nào?
A. Tỷ lệ đoạn liên quan được tìm thấy trong top k kết quả.
B. Tỷ lệ đoạn không liên quan xuất hiện trong top k kết quả.
C. Vị trí nghịch đảo của đoạn liên quan đầu tiên ở top k.
D. Trung bình mức độ đúng nguồn của câu trả lời sau sinh.
Đáp án đúng: A

Với top k gồm 3 đoạn liên quan trong 5 đoạn, Precision@5 là bao nhiêu?
A. Ba phần năm số đoạn được trả về là liên quan.
B. Ba phần toàn bộ số đoạn liên quan trong cả kho tài liệu.
C. Nghịch đảo vị trí đoạn liên quan đầu tiên trong danh sách.
D. Trung bình điểm similarity của năm đoạn trả về.
Đáp án đúng: A

Để đánh giá truy xuất khi chỉ quan tâm vị trí của tài liệu liên quan đầu tiên, metric nào thích hợp?
A. nDCG dựa trên mức độ liên quan phân bậc của mọi kết quả.
B. Recall@k dựa trên số tài liệu liên quan trong cả kho.
C. Mean Reciprocal Rank từ thứ hạng kết quả liên quan đầu.
D. BLEU dựa trên mức khớp từ giữa đáp án và câu tham chiếu.
Đáp án đúng: C

Bộ nhãn có mức liên quan 0, 1 và 2; metric nào xét cả mức liên quan và vị trí xếp hạng?
A. Precision@k chỉ xét kết quả có liên quan hoặc không.
B. nDCG với gain theo mức liên quan và giảm theo thứ hạng.
C. Recall@k chỉ tính số tài liệu liên quan đã tìm thấy.
D. Hit rate chỉ kiểm tra có ít nhất một kết quả liên quan.
Đáp án đúng: B

Một câu trả lời trôi chảy nhưng thêm chi tiết không có trong tài liệu, cần đo thuộc tính nào riêng?
A. Độ bao phủ của tập truy xuất theo nhãn liên quan gốc.
B. Độ bám nguồn của từng khẳng định so với đoạn hỗ trợ.
C. Tốc độ tạo vector tài liệu khi pipeline lập chỉ mục.
D. Số lần đoạn xuất hiện trong top k tìm kiếm kết hợp.
Đáp án đúng: B

Citation accuracy trong RAG nên được xác định ở mức nào để tránh đánh giá sai?
A. Mỗi câu trả lời chỉ cần chứa ít nhất một đường dẫn hợp lệ.
B. Mỗi đoạn truy xuất có ID tài liệu không rỗng là đủ.
C. Mỗi câu trả lời phải trích nguồn có điểm embedding cao nhất.
D. Mỗi mệnh đề phải được nguồn trích dẫn hỗ trợ thực sự.
Đáp án đúng: D

Một hệ thống có Recall@10 cao nhưng thường suy diễn sai sau retrieval; nên tách đánh giá ra sao?
A. Chỉ tăng top k vì lỗi chắc chắn do thiếu đoạn truy xuất.
B. Đo truy xuất, tính đúng đáp án và bám nguồn ở các bước riêng.
C. Chỉ đo BLEU của đáp án để suy ra cả chất lượng retrieval.
D. Chỉ đo latency tổng để chọn model sinh và model embedding.
Đáp án đúng: B

Nhãn đoạn liên quan do người gán không nhất quán, đánh giá retriever nên cải thiện gì trước?
A. Thống nhất tiêu chí gán nhãn và xử lý bất đồng giữa người gán.
B. Tăng số chiều embedding để giảm dao động của điểm nhãn.
C. Đổi top k từ 5 sang 20 để mọi phép đo tự ổn định.
D. Giữ nhãn mới nhất rồi xóa toàn bộ lịch sử đánh giá trước đó.
Đáp án đúng: A

Bạn dùng cùng các câu hỏi để chỉnh retriever và báo cáo kết quả cuối; nguy cơ đánh giá nào xuất hiện?
A. Số chiều vector giảm khi dùng lại cùng câu truy vấn nhiều lần.
B. Thứ hạng BM25 chắc chắn không còn phụ thuộc vào tần suất từ.
C. Độ dài context window tăng theo số vòng thực nghiệm trước đó.
D. Tập đánh giá bị dùng để tối ưu nên ước lượng quá lạc quan.
Đáp án đúng: D

Muốn chứng minh reranker thực sự giúp RAG, thí nghiệm nào công bằng?
A. Đổi cả embedding, chunk size và prompt trong cùng một lượt.
B. Chỉ so điểm loss huấn luyện của model reranker mới.
C. Dùng tập kiểm thử khác cho mỗi phiên bản để tăng độ bao phủ.
D. Giữ tập hỏi và ứng viên cố định, so chỉ số trước và sau rerank.
Đáp án đúng: D

Khi p95 độ trễ RAG tăng nhưng recall gần như không đổi, cần kiểm tra số liệu nào?
A. Phân rã thời gian truy xuất, rerank và sinh đáp án theo lượt.
B. Chỉ so số tham số của LLM và kích thước embedding index.
C. Chỉ so số đoạn trong kho mà không nhìn số đoạn được xử lý.
D. Đo lại tỷ lệ cache của retriever mà không đo độ trễ reranker.
Đáp án đúng: A

Trong kho tài liệu thay đổi liên tục, dấu hiệu nào cho thấy cần đánh giá lại bộ chỉ mục?
A. Độ dài câu trả lời trung bình tăng dù nguồn vẫn như cũ.
B. Tỷ lệ người dùng hỏi tiếng Việt tăng trong thời gian cao điểm.
C. Tỷ lệ truy xuất bản lỗi thời hoặc thiếu bản cập nhật tăng.
D. Số lần xuất file báo cáo tăng khi lưu thông tin benchmark.
Đáp án đúng: C
