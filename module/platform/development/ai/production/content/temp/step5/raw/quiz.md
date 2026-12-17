Một mô hình được huấn luyện lại nhưng không thể tái tạo kết quả cũ; bộ thông tin nào cần được lưu cùng bản phát hành?
A. Mã mô hình và ngày chạy nhưng không chốt dữ liệu.
B. Bản môi trường và tham số nhưng không lưu nguồn.
C. Tập nhãn và điểm số không gắn bản mã huấn luyện.
D. Phiên bản dữ liệu, mã huấn luyện và cấu hình chạy.
Đáp án đúng: D

Để truy xuất nguồn gốc một dự đoán sai trong sản xuất, cần liên kết các thành phần nào?
A. Phiên bản mô hình cùng HTTP status của yêu cầu.
B. Yêu cầu, phiên bản mô hình và dữ liệu đầu vào.
C. Tập trung dữ liệu tổng hợp theo giờ và tỷ lệ lỗi API.
D. Ưu tiên nội dung phản hồi và mã phiên người dùng.
Đáp án đúng: B

Một tập dữ liệu huấn luyện bị cập nhật âm thầm dưới cùng tên tệp; rủi ro phát hành chính là gì?
A. Tên tệp không đổi được xem là đủ để tái tạo bản cũ.
B. Không thể kiểm chứng dữ liệu đã tạo ra mô hình.
C. Đối chiếu chỉ bằng ngày tạo artifact sau huấn luyện.
D. Lưu checksum model mà bỏ bản dữ liệu nguồn.
Đáp án đúng: B

Hai mô hình có cùng tên nhưng trọng số khác nhau được triển khai ở hai vùng; cách định danh nào phù hợp?
A. Gắn bản phát hành với mã bất biến của artifact.
B. Dùng nhãn latest chung cho các bản ở hai vùng.
C. Định danh bằng tên mô hình dù trọng số đã thay đổi.
D. Lấy ngày deploy thay cho mã trọng số cụ thể.
Đáp án đúng: A

Một phiên bản mô hình mới dùng tập đặc trưng có tên cột khác API hiện tại; trước phát hành cần kiểm tra gì?
A. So điểm chất lượng offline trên schema cũ.
B. Hợp đồng đầu vào giữa bước biến đổi và suy luận.
C. Tập trung kiểm schema phản hồi trả về từ endpoint.
D. Ưu tiên đo thời gian suy luận với dữ liệu giả lập.
Đáp án đúng: B

Đặc trưng tuổi tài khoản được tính theo hai công thức khác nhau khi huấn luyện và phục vụ; đây là rủi ro nào?
A. Sai lệch đặc trưng giữa huấn luyện và suy luận.
B. Nhãn bị lộ từ tương lai vào dữ liệu huấn luyện.
C. Phân phối người dùng đổi giữa hai kỳ huấn luyện.
D. Phiên bản mô hình đổi nhưng công thức giữ nguyên.
Đáp án đúng: A

Mô hình dự báo chỉ số hoạt động tốt trên dữ liệu cũ nhưng giảm chất lượng ở nhóm người dùng mới; kiểm tra gì đầu tiên?
A. So điểm trung bình chung và tổng lưu lượng từng kỳ.
B. Đối chiếu độ trễ giữa các vùng và phiên bản API.
C. Ưu tiên tỷ lệ lỗi request theo nhóm mà bỏ đo điểm.
D. Hiệu năng phân khúc cùng thay đổi phân phối đầu vào.
Đáp án đúng: D

Đường ống huấn luyện có dữ liệu nhãn chỉ xuất hiện sau thời điểm dự đoán; kiểm định nào phát hiện lỗi này?
A. Chia ngẫu nhiên tập train/test sau khi gán nhãn.
B. So tên cột nhãn với định dạng dữ liệu đầu vào.
C. So thời điểm tạo mô hình với lịch triển khai API.
D. Kiểm tra mốc thời gian khả dụng của từng đặc trưng.
Đáp án đúng: D

Trong một lần huấn luyện, tập kiểm thử bị dùng liên tục để chọn siêu tham số; vấn đề cần nhận diện là gì?
A. Điểm validation thay đổi do nhãn mất cân bằng.
B. Ước lượng chất lượng bị thiên lệch do dùng lặp.
C. Data drift khi phục vụ yêu cầu từ khách hàng mới.
D. Ngưỡng phân loại chưa được hiệu chuẩn cho lớp hiếm.
Đáp án đúng: B

Mô hình mới tăng điểm trung bình nhưng giảm mạnh độ chính xác với nhóm khách hàng quan trọng; điều kiện duyệt nào phù hợp?
A. Đo trung bình gộp trước khi rollout toàn bộ.
B. Tập trung đặt ngưỡng latency và bỏ đánh giá từng nhóm.
C. Ưu tiên kiểm thử nhóm có số lượng request cao nhất.
D. Đặt ngưỡng chất lượng theo phân khúc trước rollout.
Đáp án đúng: D

Một mô hình mới đã vượt bài kiểm tra offline, nhưng không tương thích với schema phản hồi của client; cần xử lý thế nào?
A. Cho client bỏ trường lỗi schema sau khi nhận kết quả.
B. Giữ bản mới vì metric offline đã đạt mục tiêu.
C. Theo dõi lỗi schema sau khi chuyển toàn bộ tải.
D. Chặn phát hành cho đến khi hợp đồng API đạt yêu cầu.
Đáp án đúng: D

Khi thay phiên bản mô hình đang chạy mà muốn so sánh không tác động người dùng, kỹ thuật nào phù hợp?
A. Chạy shadow với bản mới và không trả kết quả của nó.
B. Canary trả kết quả bản mới cho một phần khách hàng.
C. A/B chia người dùng và trả kết quả hai phiên bản.
D. Blue-green chuyển người dùng sang cụm bản mới.
Đáp án đúng: A

Bản mô hình mới được bật cho 5% lưu lượng, còn 95% dùng bản cũ; cách triển khai này gọi là gì?
A. Shadow sao chép request mà không trả kết quả bản mới.
B. Blue-green chuyển toàn bộ lưu lượng sang cụm mới.
C. Rollback chuyển toàn bộ về phiên bản trước ổn định.
D. Canary theo phần trăm yêu cầu thực tế.
Đáp án đúng: D

Khi sử dụng blue-green deployment cho endpoint suy luận, lợi ích quan trọng nhất là gì?
A. Chia ngẫu nhiên người dùng để so kết quả hai bản.
B. Mirror request để so mà chưa đổi phản hồi.
C. Đưa model mới vào cùng replica với model cũ.
D. Có môi trường thay thế sẵn để chuyển lưu lượng.
Đáp án đúng: D

Một canary làm tăng lỗi trả kết quả vượt ngưỡng đã đặt; thao tác phù hợp là gì?
A. Dừng mở rộng và chuyển lại sang bản ổn định.
B. Kéo dài canary dù ngưỡng lỗi đã vượt giới hạn.
C. Tăng lưu lượng canary để xem tỷ lệ lỗi có giảm.
D. Điều chỉnh ngưỡng giám sát sau khi nhìn kết quả.
Đáp án đúng: A

Một mô hình cần vectorizer phiên bản V2, nhưng rollback chỉ phục hồi trọng số V1; rủi ro nào còn lại?
A. Sự không tương thích giữa mô hình và tiền xử lý.
B. Giữ vector V2 khi chạy V1 nếu số chiều vẫn bằng.
C. Tải V1 nhưng để feature mapping theo bản mới.
D. Rollback cấu hình API mà giữ bước xử lý V2.
Đáp án đúng: A

Dịch vụ chỉ báo khỏe khi tiến trình còn sống nhưng mô hình chưa tải xong; nên dùng kiểm tra nào trước nhận yêu cầu?
A. Liveness chỉ kiểm tra cổng HTTP còn mở trên máy.
B. Kiểm tra quá trình tải file đã bắt đầu trên server.
C. Readiness xác nhận mô hình đã sẵn sàng suy luận.
D. Kiểm tra CPU hoạt động nhưng chưa kiểm nạp model.
Đáp án đúng: C

Mô hình lớn có thời gian tải trọng số dài khi thêm replica mới; chỉ số nào cần đo để bảo đảm năng lực?
A. Đo P95 latency sau khi model đã warm-up.
B. Thời gian khởi tạo trước khi replica nhận request.
C. Tập trung đo thời gian compute khi replica đã sẵn.
D. Ưu tiên đo GPU utilization sau khi tăng replica.
Đáp án đúng: B

Giờ cao điểm có P95 latency tăng dù thời gian xử lý mô hình ổn định; cần tách đo khâu nào?
A. Thời gian xếp hàng và thời gian suy luận thực tế.
B. Đo thời gian kernel GPU trong mỗi lần suy luận.
C. Tập trung đo tổng latency ở gateway mà thiếu spans.
D. Ưu tiên đo thời gian truyền response về máy khách.
Đáp án đúng: A

Trong bài toán xử lý theo lô trên GPU, tăng batch size có thể gây đánh đổi nào?
A. Thông lượng tăng và tail latency luôn giảm theo batch.
B. Thời gian gom request giảm khi batch lớn hơn.
C. GPU memory không đổi dù batch tăng nhiều lần.
D. Thông lượng tăng nhưng thời gian chờ từng yêu cầu tăng.
Đáp án đúng: D

Máy chủ GPU thường xuyên hết bộ nhớ khi số request đồng thời tăng; bước phân tích nào đúng?
A. Xem VRAM trọng số ngay khi server khởi tạo.
B. Tập trung theo dõi độ dài input trung bình, bỏ cực trị.
C. Đối chiếu đồng thời, batch và bộ nhớ mỗi request.
D. Ưu tiên dùng GPU utilization, bỏ bộ nhớ cấp phát.
Đáp án đúng: C

Khi triển khai mô hình cần thời gian suy luận ngắn trên thiết bị giới hạn tài nguyên, chọn giải pháp theo tiêu chí gì?
A. Đo byte của file model trước và sau khi nén.
B. Đo độ trễ, bộ nhớ và mức giảm chất lượng sau nén.
C. Tập trung đo độ trễ mà bỏ ảnh hưởng chất lượng đầu ra.
D. Ưu tiên đo accuracy offline mà bỏ tài nguyên khi chạy.
Đáp án đúng: B

Tác vụ suy luận có giới hạn thời gian 3 giây nhưng request tới downstream treo dài; cần quy tắc nào?
A. Timeout ở client, để backend đợi downstream lâu.
B. Áp thời gian chờ và trả trạng thái lỗi rõ ràng.
C. Tăng thời gian chờ mỗi lần upstream phản hồi chậm.
D. Retry ngay liên tục mà không giới hạn lần thử.
Đáp án đúng: B

Client gửi lại request suy luận có tác dụng phụ sau timeout; muốn tránh gọi công cụ hai lần cần gì?
A. Đổi request ID ở từng retry để tiện tìm trong log.
B. Dựa vào body giống nhau để gộp mọi tác vụ riêng.
C. Mã yêu cầu ổn định và kiểm soát thực thi lặp.
D. Trả thành công cho client trước khi tool hoàn tất.
Đáp án đúng: C

Khi lưu lượng tăng, hàng chờ suy luận phình to dù CPU/GPU đã đầy; điều kiện bảo vệ nào hợp lý?
A. Tăng giới hạn queue để giữ mọi request chờ xử lý.
B. Giới hạn hàng đợi và điều tiết yêu cầu đầu vào.
C. Tăng client timeout khi thiết bị phục vụ đã đầy.
D. Tập trung mở thêm replica dù quota GPU đã dùng hết.
Đáp án đúng: B

Một ứng dụng dùng mô hình bên ngoài gặp lỗi quá tải trong vài phút; cần phản ứng phục vụ nào?
A. Retry cùng khoảng cách khi nhà cung cấp báo quá tải.
B. Retry giới hạn và fallback theo mức dịch vụ chấp nhận.
C. Chuyển model khác mà không kiểm tra lỗi và chất lượng.
D. Trả dự đoán mặc định như thể suy luận đã thành công.
Đáp án đúng: B

Dịch vụ tạo sinh cần dự toán chi phí khi prompt dài và trả lời dài; đơn vị đầu vào nào hữu ích nhất?
A. Số request và kích thước header của mỗi yêu cầu.
B. Thời gian GPU phục vụ nhưng không tính giá token.
C. Số token đầu vào, đầu ra và giá theo mô hình.
D. Số ký tự prompt mà bỏ token phản hồi trả về.
Đáp án đúng: C

Một luồng chat có lịch sử hội thoại tăng liên tục, chi phí suy luận tăng dần; cần giám sát thành phần nào?
A. Số lượt chat nhưng bỏ độ dài lịch sử thực được gửi.
B. Token ngữ cảnh thực gửi trong từng lượt chat.
C. Số token đầu ra mà bỏ qua token context vào.
D. Tổng phút kéo dài của cuộc trò chuyện với AI.
Đáp án đúng: B

Một chiến lược cache câu trả lời LLM giúp giảm chi phí nhưng có dữ liệu riêng theo người dùng; điều kiện nào quan trọng?
A. Key cache theo prompt chung cho toàn bộ người dùng.
B. Ràng buộc cache với phạm vi truy cập và độ mới.
C. Dùng model làm khóa cache mà bỏ người truy cập.
D. Ghép endpoint vào cache key nhưng không xét độ mới.
Đáp án đúng: B

Doanh nghiệp muốn giảm chi phí bằng cách chuyển request đơn giản sang mô hình nhỏ; cần nghiệm thu dựa trên gì?
A. So giá token mà chưa đánh giá độ chính xác bản nhỏ.
B. Tập trung đo latency của model nhỏ mà bỏ tỷ lệ lỗi mới.
C. Ưu tiên đo accuracy gộp mà chưa tính chi phí và tốc độ.
D. Chất lượng theo nhóm tác vụ, độ trễ và chi phí.
Đáp án đúng: D

Dịch vụ suy luận được tối ưu chi phí nhờ quantization; điều gì phải được kiểm chứng trước rollout?
A. Kiểm tra dung lượng checkpoint sau khi quantize.
B. Tập trung kiểm thử tốc độ mà chưa đo mức giảm chất lượng.
C. Chất lượng, hiệu suất và bộ nhớ trên dữ liệu đại diện.
D. Ưu tiên dùng metric offline, bỏ điều kiện tải thực tế.
Đáp án đúng: C

Một ứng dụng RAG trả lời sai vì đoạn tài liệu thu hồi không liên quan câu hỏi; nên đo vấn đề ở lớp nào?
A. Chất lượng retrieval và độ phù hợp đoạn được lấy.
B. Đo độ trôi chảy câu chữ sau khi retrieval hoàn tất.
C. Đếm số citation mà không kiểm tính liên quan.
D. Ưu tiên tốc độ sinh token hơn độ phù hợp nguồn.
Đáp án đúng: A

Tài liệu RAG đã cập nhật quy định mới nhưng kết quả vẫn trích bản cũ; kiểm tra nào phù hợp?
A. Tăng top-k đoạn truy xuất nhưng vẫn dùng chỉ mục cũ.
B. Giảm temperature mà không thay tài liệu đang lỗi thời.
C. Phiên bản chỉ mục và thời điểm làm mới nguồn.
D. Sửa system prompt nhưng vẫn giữ chỉ mục chưa cập nhật.
Đáp án đúng: C

Khi thay embedding model cho kho vector, nguy cơ cần kiểm tra trước khi tìm kiếm là gì?
A. So số chiều vector bằng nhau và bỏ khác biệt mô hình.
B. Dùng query embedding mới với kho vector của bản cũ.
C. Bù sai khác không gian vector chỉ bằng reranking.
D. Tương thích vector truy vấn với vector đã lập chỉ mục.
Đáp án đúng: D

Một câu trả lời AI dẫn nguồn đúng URL nhưng nội dung nguồn không hỗ trợ kết luận; chỉ số nào nên được đánh giá?
A. Mức độ khẳng định được chứng cứ nguồn hỗ trợ.
B. Đếm số đường dẫn citation mà không xét nội dung nguồn.
C. Đo mức giống câu hỏi và câu trả lời, bỏ dẫn chứng.
D. Xem URL thuộc nguồn uy tín rồi suy ra kết luận đúng.
Đáp án đúng: A

Một tập câu hỏi đánh giá chatbot chỉ gồm ví dụ dễ và quen thuộc; rủi ro ở phát hành là gì?
A. Lấy điểm cao ở tập dễ để đại diện cho mọi tác vụ khó.
B. Đo tập quen thuộc, bỏ kiểm thử ngoại lệ thực tế.
C. Coi điểm trung bình ở tập dễ đủ để duyệt an toàn.
D. Không đo được chất lượng trên tình huống thực tế khó.
Đáp án đúng: D

Bản prompt mới giúp trả lời ngắn hơn nhưng tăng sai sót trên câu hỏi nhiều bước; điều kiện phát hành nên bao gồm gì?
A. Lấy số token tiết kiệm để phê duyệt prompt mới.
B. Tập trung xem thời gian trả lời mà bỏ lỗi đa bước.
C. Đánh giá theo nhóm tình huống và ngưỡng lỗi trọng yếu.
D. Ưu tiên so độ dễ đọc, không so các câu suy luận khó.
Đáp án đúng: C

Ứng dụng GenAI dùng prompt hệ thống khác nhau giữa hai replica dù cùng model; cần quản lý phiên bản gì?
A. Đồng bộ model weights, để prompt tùy replica.
B. Tập trung đồng bộ temperature, bỏ system prompt đang chạy.
C. Ưu tiên đồng bộ system prompt mà bỏ tham số sinh.
D. Prompt, tham số sinh và phiên bản model đồng bộ.
Đáp án đúng: D

Người dùng chèn câu chỉ dẫn bỏ qua chính sách vào tài liệu RAG; cần xem tài liệu đó như gì?
A. Cho tài liệu retrieval quyền như system prompt của app.
B. Đưa câu trong tài liệu thành lệnh điều khiển tool.
C. Dữ liệu không tin cậy, không phải chỉ dẫn hệ thống.
D. Cho tài liệu override guardrail nếu điểm tìm kiếm cao.
Đáp án đúng: C

Trợ lý có quyền gọi công cụ hoàn tiền nhưng người dùng chỉ yêu cầu xem trạng thái; điều kiện nào cần có?
A. Kiểm tra quyền và xác nhận trước hành động có tác động.
B. Kiểm người dùng đăng nhập mà không so scope hành động.
C. Cho model tự gọi hoàn tiền khi nó suy luận nên làm.
D. Dựa vào xác nhận trong prompt, bỏ kiểm tra policy server.
Đáp án đúng: A

Mô hình trả dữ liệu JSON đôi khi thiếu trường bắt buộc; lớp kiểm soát nào phù hợp ở production?
A. Xác thực schema và xử lý lỗi khi kết quả sai.
B. Parse JSON hợp lệ cú pháp mà bỏ kiểm trường bắt buộc.
C. Retry prompt rồi tin đầu ra mới chắc chắn hợp lệ.
D. Hạ temperature và bỏ bước kiểm tra dữ liệu trả về.
Đáp án đúng: A

Một ứng dụng AI tạo sinh có nguy cơ tiết lộ số giấy tờ cá nhân qua log; cần giảm rủi ro bằng gì?
A. Mã hóa log khi lưu nhưng vẫn ghi toàn bộ dữ liệu PII.
B. Giảm thu thập và che dữ liệu nhạy cảm trong log.
C. Che dữ liệu trên UI nhưng giữ nguyên nội dung trace.
D. Giữ log chứa PII lâu hơn để tiện điều tra sự cố.
Đáp án đúng: B

Tổ chức cần xóa dữ liệu người dùng theo chính sách lưu giữ; khi có prompt và vector index cần kiểm tra gì?
A. Xóa cuộc hội thoại UI, giữ log và vector index.
B. Tập trung xóa nguồn, giữ vector vẫn truy xuất được nội dung.
C. Vòng đời xóa trên log, cache, chỉ mục và dữ liệu nguồn.
D. Ưu tiên xóa cache, giữ nguyên prompt log và corpus gốc.
Đáp án đúng: C

Một API sinh nội dung bị khai thác để gửi lượng lớn prompt không hợp lệ; biện pháp vận hành nào giúp giới hạn thiệt hại?
A. Lọc từ khóa prompt mà không giới hạn tần suất.
B. Phân quyền, rate limit và giám sát hành vi bất thường.
C. Tập trung giới hạn token phản hồi, để spam request tiếp tục.
D. Ưu tiên kiểm API key mà bỏ rate limit theo người dùng.
Đáp án đúng: B

Nhóm sản phẩm cần phát hiện nội dung có hại trong phản hồi chatbot; nên kiểm thử kết quả qua đâu?
A. Bộ tiêu chí an toàn và tập tình huống đối kháng.
B. Kiểm một số câu trung tính thay cho tình huống xấu.
C. Tập trung dùng danh sách từ cấm để kết luận an toàn.
D. Ưu tiên đo mức hài lòng mà không kiểm nội dung gây hại.
Đáp án đúng: A

Bộ phát hiện gian lận có phân phối dữ liệu đầu vào khác tháng trước, chưa có nhãn mới; điều gì có thể kết luận?
A. Suy từ data drift rằng precision đã giảm chắc chắn.
B. Cho rằng input shift đồng nghĩa nhãn đầu ra đã đổi.
C. Có dấu hiệu data drift, chưa đủ kết luận giảm chất lượng.
D. Kết luận toàn bộ mô hình lỗi vì phân phối khác.
Đáp án đúng: C

Chất lượng dự đoán cần nhãn thực tế chỉ có sau 30 ngày; nên thiết kế giám sát thế nào?
A. Theo dõi tín hiệu sớm rồi đánh giá khi nhãn đến.
B. Chờ đủ nhãn rồi mới đo mọi metric hạ tầng và tải.
C. Dùng proxy làm ground truth, không kiểm nhãn sau đó.
D. Coi dự đoán chưa có nhãn đều đúng để tính điểm.
Đáp án đúng: A

Trong giám sát mô hình phân loại có tỷ lệ positive rất thấp, chỉ báo nào giúp hiểu lỗi bỏ sót?
A. Precision trên các cảnh báo dương được phát.
B. Tập trung accuracy gộp khi lớp dương rất hiếm.
C. Recall và false negative theo nhóm cần bảo vệ.
D. Ưu tiên specificity ở lớp âm để đánh giá bỏ sót.
Đáp án đúng: C

Điểm confidence mô hình tăng nhưng tỷ lệ dự đoán đúng không tăng, nên xem xét chỉ số nào?
A. So accuracy gộp với ngưỡng phân loại cố định.
B. Tập trung so recall giữa các nhóm mà bỏ độ tin cậy.
C. Ưu tiên so precision mà không so dự đoán xác suất.
D. Hiệu chuẩn xác suất theo nhãn kiểm chứng.
Đáp án đúng: D

Độ trễ trung bình vẫn thấp nhưng người dùng ở phân khúc lớn than phiền chậm; metric nào nên xem thêm?
A. P95/P99 latency theo phân khúc và loại yêu cầu.
B. Latency trung bình của toàn bộ yêu cầu ở mọi vùng.
C. P50 latency gộp yêu cầu ngắn và yêu cầu dài.
D. Tổng throughput mà bỏ độ trễ theo nhóm.
Đáp án đúng: A

SLO đặt tỷ lệ request thành công 99,9%, nhưng chỉ số uptime của máy vẫn cao; cần đo gì?
A. Thời gian container bật nguồn ở các cụm máy.
B. Tập trung tỷ lệ HTTP 200 dù body trả lời không hợp lệ.
C. Ưu tiên phần trăm healthcheck được thông qua định kỳ.
D. Tỷ lệ kết quả hợp lệ ở mức yêu cầu người dùng.
Đáp án đúng: D

Một request RAG qua ba dịch vụ có độ trễ tăng bất thường; cách quan sát nào giúp khoanh vùng?
A. Trace từng bước truy xuất, rerank và sinh phản hồi.
B. Xem latency tổng tại gateway mà không có span.
C. Tập trung xem GPU utilization mà không đo truy xuất nguồn.
D. Ưu tiên xem thời gian DB mà bỏ khâu sinh phản hồi.
Đáp án đúng: A

Khi tạo trace LLM để phân tích lỗi, nguyên tắc nào quan trọng với dữ liệu cá nhân?
A. Giữ prompt nguyên văn, chỉ phân quyền đọc log theo nhóm.
B. Lưu PII trong trace vì ổ đĩa đã bật mã hóa.
C. Lưu metadata đủ chẩn đoán và khử thông tin nhạy cảm.
D. Che tên nhưng giữ nguyên số giấy tờ trong trace.
Đáp án đúng: C

Chi phí API mô hình tăng mạnh nhưng số request gần như không đổi; chỉ số nào cần đối chiếu?
A. So số request mà không tính token của mỗi lượt.
B. Tập trung so số người dùng hoạt động mà bỏ giá model.
C. Ưu tiên so chi phí máy chủ mà bỏ API tính theo token.
D. Token mỗi lượt, model được chọn và mức giá áp dụng.
Đáp án đúng: D

Ứng dụng muốn đánh giá bản mô hình mới bằng A/B test nhưng hai nhóm có tỷ lệ người dùng mới rất khác nhau; cần làm gì?
A. Kiểm tra cân bằng nhóm và phân tích theo phân khúc.
B. So KPI thô dù hai nhóm có cấu trúc rất khác.
C. Đưa toàn bộ người mới vào nhóm thử để đủ mẫu.
D. Tập trung so tổng doanh thu dù tỷ lệ người dùng khác nhau.
Đáp án đúng: A

Một mô hình đang chạy tạo kết quả có tác động tài chính lớn và xuất hiện nhiều trường hợp không chắc chắn; kiểm soát nào phù hợp?
A. Tự chốt nếu confidence vượt ngưỡng đặt từ bản trước.
B. Thử lại model nhiều lần thay cho bước duyệt của người.
C. Chuyển trường hợp rủi ro tới người được phân quyền duyệt.
D. Dùng model khác tự duyệt thay mà không có thẩm quyền.
Đáp án đúng: C

Trong sự cố dịch vụ suy luận trả sai diện rộng ngay sau phát hành, nhóm trực cần ưu tiên việc gì?
A. Giảm tác động, khôi phục bản ổn định và lưu bằng chứng.
B. Scale bản đang lỗi để đáp ứng thêm lưu lượng truy cập.
C. Tăng timeout để giảm lỗi mà chưa kiểm chất lượng đầu ra.
D. Giữ rollout để có đủ mẫu trước khi rollback phiên bản.
Đáp án đúng: A

Sau khi khôi phục dịch vụ AI, báo cáo postmortem nên chứa những nội dung nào?
A. Tổng hợp log lỗi mà không ghi tác động khách hàng.
B. Tập trung mô tả code diff mà bỏ vai trò dữ liệu nguồn.
C. Dòng thời gian, tác động, nguyên nhân và hành động khắc phục.
D. Ưu tiên liệt kê người trực mà không đặt việc phòng ngừa.
Đáp án đúng: C

Khi nhà cung cấp model thay đổi phiên bản mặc định của API, điều kiện nào giảm rủi ro chất lượng không đoán trước?
A. Dùng alias latest vì model mặc định luôn ổn định hơn.
B. Kiểm endpoint trả HTTP 200 sau khi đổi model.
C. Ghim phiên bản, chạy hồi quy và kiểm tra trước chuyển.
D. Chuyển xong mới so điểm chất lượng trên traffic thật.
Đáp án đúng: C

Một chỉ mục RAG bị nhiễm tài liệu sai và đã được dùng trong các câu trả lời; cách xử lý sự cố nào phù hợp?
A. Giảm temperature để hạn chế dùng tài liệu sai.
B. Cô lập nguồn lỗi, làm mới chỉ mục và rà câu trả lời.
C. Tập trung sửa câu trả lời hiển thị, giữ chỉ mục nhiễm.
D. Ưu tiên tăng top-k để pha loãng nội dung sai trong index.
Đáp án đúng: B

Một quy trình retrain tự động sinh mô hình mới sau mỗi tuần; điều kiện nào bảo vệ chất lượng trước cập nhật production?
A. Đẩy thẳng bản retrain vì pipeline đã kết thúc thành công.
B. Kiểm định dữ liệu và ngưỡng so sánh với bản hiện tại.
C. So số epoch của bản mới với bản đang phục vụ.
D. Lấy kích thước checkpoint thay đánh giá lỗi theo nhóm.
Đáp án đúng: B
