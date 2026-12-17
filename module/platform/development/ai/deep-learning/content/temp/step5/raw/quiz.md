Câu 1: Mạng phân loại một nhãn với softmax nên dùng loss nào?
A. Categorical cross-entropy trên xác suất của lớp đúng
B. Binary cross-entropy độc lập cho từng nhãn
C. Contrastive loss trên các cặp mẫu trong batch
D. Mean squared error trên vector đặc trưng
Đáp án đúng: A

Câu 2: Mỗi ảnh có thể mang nhiều nhãn độc lập. Đầu ra phù hợp là gì?
A. Một linear output cùng mean squared error
B. Một softmax chung với cross-entropy đa lớp
C. Một softmax cho mọi nhãn cùng nhãn one-hot
D. Sigmoid riêng và binary cross-entropy theo nhãn
Đáp án đúng: D

Câu 3: Với phân loại một nhãn, softmax giúp ràng buộc điều gì?
A. Mỗi logit là một giá trị không âm đã chuẩn hóa
B. Mọi lớp đều nhận xác suất lớn hơn một nửa
C. Các xác suất dự báo trên mọi lớp có tổng bằng một
D. Mỗi lớp có xác suất độc lập với lớp khác
Đáp án đúng: C

Câu 4: Loss train thấp dần nhưng loss validation tăng liên tục cho thấy điều gì?
A. Mô hình chưa có đủ năng lực để học tập train
B. Mô hình không cập nhật trọng số ở mỗi epoch
C. Mô hình luôn đạt metric cao hơn trên tập mới
D. Quá khớp, khi mô hình tốt trên train nhưng kém trên validation
Đáp án đúng: D

Câu 5: Train loss và validation loss cùng cao sau nhiều epoch gợi ý gì?
A. Mô hình đạt hội tụ tối ưu ở mọi điểm trong mạng
B. Rò rỉ nhãn test vào quá trình chuẩn hóa đầu vào
C. Quá khớp mạnh vì chỉ nhớ tập dữ liệu train
D. Mạng thiếu năng lực hoặc chưa được huấn luyện đủ
Đáp án đúng: D

Câu 6: Khởi tạo He thường dùng cho mạng ReLU để ổn định gì?
A. Phân phối nhãn của tập validation theo batch
B. Trung bình learning rate của toàn bộ optimizer
C. Duy trì phương sai tín hiệu tương đối ổn định qua nhiều lớp
D. Tổng của trọng số trong từng kernel convolution
Đáp án đúng: C

Câu 7: Trong ResNet, phép cộng skip connection hỗ trợ điều gì?
A. Loại bỏ toàn bộ gradient của khối residual
B. Ngăn mạng cập nhật các tham số của lớp sâu
C. Tạo đường truyền tắt cho đặc trưng và gradient qua khối
D. Chỉ lấy trung bình nhãn ở các lớp trung gian
Đáp án đúng: C

Câu 8: Khi chuyển từ train sang eval, BatchNorm thay đổi gì?
A. Dùng thống kê minibatch và cập nhật nó tiếp
B. Dùng thống kê của riêng tập test để học lại
C. Dùng nhãn đã dự đoán thay cho thống kê chạy
D. Dùng thống kê chạy thay vì thống kê minibatch
Đáp án đúng: D

Câu 9: LayerNorm tính thống kê chuẩn hóa dựa vào đâu?
A. Các lớp mô hình tính từ đầu đến cuối mạng
B. Các chiều đặc trưng trong từng mẫu đầu vào
C. Các nhãn thật của toàn bộ tập dữ liệu train
D. Các mẫu khác nhau của toàn bộ minibatch hiện tại
Đáp án đúng: B

Câu 10: Với dropout, thao tác phù hợp giữa train và eval là gì?
A. Tắt dropout khi train và lấy mẫu mask lúc eval
B. Giữ mask cố định cho cả train lẫn eval mode
C. Lấy mẫu mask khi train và tắt dropout lúc eval
D. Dùng nhãn thật tạo mask cho mỗi mẫu lúc eval
Đáp án đúng: C

Câu 11: AdamW xử lý weight decay khác Adam cộng L2 thế nào?
A. Tách weight decay khỏi bước cập nhật gradient thích nghi
B. Áp dụng suy giảm trọng số theo xác suất softmax
C. Áp dụng suy giảm trọng số thông qua nhãn validation
D. Áp dụng suy giảm trọng số khi gradient bằng không
Đáp án đúng: A

Câu 12: Khi RNN gặp exploding gradient, biện pháp nào phù hợp?
A. Giới hạn số lớp đầu ra bằng cách giảm batch
B. Giới hạn norm gradient trước mỗi lần cập nhật
C. Giới hạn dropout trong pha evaluation của mạng
D. Giới hạn số nhãn bằng cách bỏ mẫu hiếm gặp
Đáp án đúng: B

Câu 13: Loss scaling trong huấn luyện FP16 chủ yếu tránh vấn đề gì?
A. Ngăn underflow làm gradient nhỏ bị làm tròn về không
B. Dữ liệu validation bị trộn vào optimizer
C. Loss phân loại bị đổi sang loss hồi quy tuyến tính
D. Gradient lớn làm tăng chiều không gian đặc trưng
Đáp án đúng: A

Câu 14: Gradient accumulation tạo batch hiệu dụng lớn bằng cách nào?
A. Cộng gradient nhiều minibatch rồi mới cập nhật
B. Cộng nhãn validation vào batch cuối mỗi epoch
C. Cộng dự đoán nhiều epoch rồi mới tính loss
D. Cộng kết quả ensemble sau khi đã huấn luyện
Đáp án đúng: A

Câu 15: Learning-rate warmup có tác dụng chính nào lúc đầu train?
A. Tăng dần số nhãn khi đầu ra đang chưa hội tụ
B. Tăng dần kích thước tập test trước khi đánh giá
C. Tăng dần ngưỡng confidence ở các batch sau
D. Tăng từ learning rate nhỏ trong giai đoạn đầu huấn luyện
Đáp án đúng: D

Câu 16: Early stopping thường chọn checkpoint dựa vào tín hiệu nào?
A. Tốc độ đọc dữ liệu nhanh hơn qua từng epoch
B. Validation loss không cải thiện sau vài epoch
C. Loss train giảm rất nhanh trong vài bước đầu
D. Số tham số của mô hình tăng sau mỗi lượt train
Đáp án đúng: B

Câu 17: Một ảnh gốc và bản augment của nó nằm ở hai tập khác nhau. Rủi ro gì?
A. Giảm số chiều đặc trưng trong lớp cuối cùng
B. Rò rỉ nội dung tương tự giữa train và test
C. Làm mất một lớp nhãn trong tập đầu ra
D. Giảm tính ngẫu nhiên của các minibatch train
Đáp án đúng: B

Câu 18: Tập ảnh y tế có nhiều ảnh cùng bệnh nhân. Nên chia tập thế nào?
A. Theo ảnh rồi để mỗi bệnh nhân vào nhiều tập
B. Theo độ phân giải ảnh tại từng epoch kiểm tra
C. Chia dữ liệu theo bệnh nhân trước khi phân tập ảnh train và test
D. Theo confidence do mô hình pretrained tạo ra
Đáp án đúng: C

Câu 19: Vì sao báo cáo kết quả từ nhiều random seed hữu ích?
A. Thể hiện số lớp huấn luyện được của mỗi epoch
B. Thể hiện biến động metric giữa các lần huấn luyện
C. Thể hiện nhãn mới được tạo sau khi khởi tạo
D. Thể hiện số batch bị bỏ do thiếu bộ nhớ GPU
Đáp án đúng: B

Câu 20: Ablation study kiểm chứng đóng góp của khối attention bằng cách nào?
A. Chỉ thay khối attention, giữ các yếu tố khác
B. Đổi luôn nhãn đầu ra để so sánh độ khó
C. Đổi khối attention cùng dataset và metric test
D. Đổi bộ dữ liệu, số epoch và cả optimizer
Đáp án đúng: A

Câu 21: Với dữ liệu lớp hiếm, macro-F1 nhấn mạnh cách tổng hợp nào?
A. Lấy trung bình confidence của lớp phổ biến
B. Lấy trung bình F1 mỗi lớp với trọng số đều
C. Lấy tổng số dự đoán đúng chia mọi số mẫu
D. Lấy tổng loss chia tổng số epoch huấn luyện
Đáp án đúng: B

Câu 22: Một classifier chính xác nhưng quá tự tin. Nên kiểm tra khía cạnh nào?
A. Chỉ nhãn của mẫu có confidence cao nhất
B. Chỉ thời gian train ở các bước cuối cùng
C. Hiệu chỉnh xác suất với reliability diagram
D. Chỉ số lượng tầng mạng đã được fine-tune
Đáp án đúng: C

Câu 23: Khi ít ảnh gán nhãn, cách bắt đầu transfer learning phù hợp là gì?
A. Dùng tập test để cập nhật toàn bộ encoder
B. Thay nhãn train thành dự đoán của mô hình cũ
C. Dùng backbone pretrained và học classifier head
D. Khởi tạo ngẫu nhiên toàn bộ backbone rất sâu
Đáp án đúng: C

Câu 24: Contrastive learning muốn đạt quan hệ nào giữa hai view cùng mẫu?
A. Embedding của mọi positive phải cách xa nhau hơn
B. Embedding của hai view positive gần nhau hơn
C. Embedding của mọi cặp đều trùng hệt nhau
D. Embedding của mọi negative phải gần nhau hơn
Đáp án đúng: B

Câu 25: Masked pretraining học từ dữ liệu chưa gán nhãn bằng cách nào?
A. Dự đoán tốc độ optimizer từ tập validation
B. Dự đoán nhãn người dùng cho toàn bộ tập train
C. Dự đoán vùng bị che nhờ ngữ cảnh của các phần không bị che
D. Dự đoán nhãn test từ các chú giải thủ công
Đáp án đúng: C

Câu 26: Linear probe trên biểu diễn pretrained đánh giá gì?
A. Khả năng chuẩn hóa nhãn theo kích thước batch
B. Khả năng cập nhật lại toàn bộ encoder nhiều tầng
C. Khả năng tách lớp bằng classifier tuyến tính
D. Khả năng sinh augmentation từ dữ liệu test
Đáp án đúng: C

Câu 27: Weight sharing trong CNN có nghĩa gì?
A. Dùng một kernel tại nhiều vị trí của ảnh
B. Mỗi kênh đầu ra luôn có cùng một kernel
C. Mỗi pixel dùng kernel riêng ở mọi lớp sâu
D. Một kernel chỉ được áp dụng cho một pixel
Đáp án đúng: A

Câu 28: Khi thêm các lớp convolution 3x3 liên tiếp, receptive field thay đổi sao?
A. Mỗi đầu ra luôn nhìn đúng một pixel duy nhất
B. Vùng ảnh tác động đến một đầu ra rộng dần
C. Vùng ảnh được nhìn luôn giữ nguyên qua mọi lớp
D. Mỗi neuron đầu ra lập tức nhìn cả ảnh ở lớp đầu
Đáp án đúng: B

Câu 29: Convolution với stride 2 thường ảnh hưởng feature map thế nào?
A. Tăng kích thước không gian lên gấp đôi ảnh
B. Giữ độ phân giải và tăng số mẫu trong batch
C. Giữ nguyên mọi kích thước feature map đầu ra
D. Giảm độ phân giải không gian so với stride 1
Đáp án đúng: D

Câu 30: Dilated convolution tăng vùng receptive field nhờ đâu?
A. Thay một kernel bằng các nhãn đã được gán
B. Tăng minibatch size mà không tăng bộ nhớ
C. Tăng số channel bắt buộc ở mọi lớp đầu ra
D. Giãn các vị trí lấy mẫu trong kernel
Đáp án đúng: D

Câu 31: Depthwise separable convolution giảm tính toán bằng cách nào?
A. Tách dữ liệu ảnh thành hai nhóm nhãn bằng nhau
B. Tách tập train và test để chia chi phí học
C. Lọc theo kênh, rồi trộn kênh bằng 1x1
D. Tách learning rate theo từng nhãn đầu ra
Đáp án đúng: C

Câu 32: Vision Transformer đưa ảnh vào encoder bằng cách nào?
A. Biến patch thành chuỗi embedding có vị trí
B. Biến ảnh thành một nhãn duy nhất trước encoder
C. Biến mọi pixel thành một lớp softmax riêng
D. Biến ground-truth box thành toàn bộ token
Đáp án đúng: A

Câu 33: Tại sao patch token của ViT cần positional embedding?
A. Giúp attention không cần học ma trận query key
B. Giúp attention tăng số lượng ảnh gán nhãn train
C. Giúp mô hình nhận biết vị trí của các patch
D. Giúp attention bỏ qua mọi thứ tự không gian
Đáp án đúng: C

Câu 34: Với phân đoạn ảnh, IoU đo mức khớp nào?
A. Độ lệch confidence giữa hai lớp softmax
B. Số pixel nền đúng chia tổng số pixel ảnh
C. Tỷ lệ nhãn dự đoán đúng trên toàn bộ ảnh
D. Tỷ lệ giao trên hợp giữa hai vùng mask
Đáp án đúng: D

Câu 35: Trong detection, mAP thường tổng hợp những gì?
A. Accuracy nhãn ảnh khi bỏ qua mọi bounding box
B. Tổng số hộp thật được đánh dấu trong tập train
C. Trung bình AP qua lớp và các ngưỡng IoU
D. Sai số bình phương của từng tọa độ hộp dự đoán
Đáp án đúng: C

Câu 36: Khi lật ảnh detection, cần thay đổi gì cho nhãn?
A. Biến đổi tọa độ bounding box theo phép lật
B. Biến đổi số epoch đã dùng khi chụp ảnh gốc
C. Biến đổi loss của checkpoint trước khi augment
D. Biến đổi tên các lớp vật thể theo thứ tự mới
Đáp án đúng: A

Câu 37: Ảnh chụp studio đạt điểm cao nhưng ảnh đường phố kém. Nguyên nhân nên xét?
A. Số lớp của mô hình tự động giảm khi đổi camera
B. Tất cả gradient đang bị triệt tiêu lúc suy luận
C. Mất nhãn chắc chắn ở lớp softmax của mô hình
D. Domain shift vì ảnh triển khai khác ảnh train
Đáp án đúng: D

Câu 38: Đầu vào log-mel spectrogram biểu diễn âm thanh theo gì?
A. Dải tần mel qua các mốc thời gian liên tiếp
B. Biên độ nhãn qua những batch optimizer liên tiếp
C. Số người nói qua những lớp decoder liên tiếp
D. Nhãn âm vị qua những epoch huấn luyện liên tiếp
Đáp án đúng: A

Câu 39: Cửa sổ STFT dài hơn thường tạo đánh đổi nào?
A. Chi tiết tần số tốt hơn nhưng định thời kém hơn
B. Cả thời gian lẫn tần số đều tốt hơn cùng lúc
C. Chi tiết thời gian tốt hơn và giảm tần số nhiễu
D. Không thay đổi phân giải nếu cùng kích thước batch
Đáp án đúng: A

Câu 40: SpecAugment thao tác nào trên spectrogram lúc train?
A. Chỉ bỏ mọi đoạn ghi âm có người nói thứ hai
B. Thay độ dài âm thanh bằng số epoch cố định
C. Đổi toàn bộ nhãn âm vị sang các mã mới khác
D. Che các dải thời gian hoặc tần số được chọn
Đáp án đúng: D

Câu 41: CTC hữu ích trong ASR khi thiếu thông tin gán nhãn nào?
A. Số bước tính gradient của từng batch đã học
B. Toàn bộ transcript của mỗi bản ghi dùng train
C. Chuỗi mẫu sóng gốc của mỗi bản ghi âm thanh
D. Mốc căn chỉnh token đích với frame âm thanh
Đáp án đúng: D

Câu 42: WER được tính từ những loại lỗi so với văn bản tham chiếu nào?
A. Lỗi thay, chèn, xóa chia số từ tham chiếu
B. Sai tên người nói và sai lớp trên tổng file âm thanh
C. Sai confidence của từ trên tổng số epoch train
D. Sai thời lượng từng frame trên tổng số frame ghi
Đáp án đúng: A

Câu 43: Với nhận dạng lời nói streaming, encoder cần hạn chế điều gì?
A. Phụ thuộc vào các frame trước thời điểm hiện tại
B. Phụ thuộc vào các frame tương lai chưa có
C. Phụ thuộc vào độ dài của chuỗi âm thanh nhận
D. Phụ thuộc vào embedding của các token đã có
Đáp án đúng: B

Câu 44: Khi thêm tiếng ồn vào audio để augment, nên bảo toàn điều gì?
A. Nội dung nhãn phải thay theo loại tiếng ồn
B. Mỗi tín hiệu phải mất một số từ trong nhãn
C. Nội dung phiên âm của mẫu huấn luyện gốc
D. Tất cả mẫu phải có cùng cường độ tiếng ồn
Đáp án đúng: C

Câu 45: Padding mask trong batch audio khác độ dài nhằm tránh gì?
A. Loss thay đổi theo số lớp âm vị trong từ điển
B. Convolution nhận nhiều kênh tần số khác nhau
C. Optimizer cập nhật tham số theo minibatch khác
D. Attention tính cả các frame đệm thành dữ liệu thật
Đáp án đúng: D

Câu 46: Scaled dot-product attention xây trọng số từ phép toán nào?
A. Tương đồng giữa value và nhãn rồi áp sigmoid
B. Tương đồng giữa query và key rồi áp softmax
C. Tổng embedding nhãn trước lớp attention đầu
D. Tổng vector value không phụ thuộc vào query
Đáp án đúng: B

Câu 47: Causal mask của Transformer decoder áp đặt giới hạn nào?
A. Chặn token hiện tại đọc token tương lai
B. Không cho token hiện tại đọc token quá khứ
C. Không cho decoder dùng encoder attention
D. Không cho token hiện tại đọc embedding của nó
Đáp án đúng: A

Câu 48: Teacher forcing khi train decoder sử dụng đầu vào gì ở bước kế tiếp?
A. Token tự sinh trước đó thay cho token đích thật
B. Nhãn của tập test thay cho token hiện hành
C. Token đích trước đó thay cho token tự sinh
D. Loss validation thay cho embedding token trước
Đáp án đúng: C

Câu 49: Exposure bias mô tả sai khác giữa train và generate ở đâu?
A. Train dùng lịch sử thật, generate dùng lịch sử tự sinh
B. Train chỉ đọc token tương lai và generate đọc quá khứ
C. Train và generate đều chỉ đọc nhãn cuối câu
D. Train và generate đều dùng lịch sử thật như nhau
Đáp án đúng: A

Câu 50: Subword tokenization hỗ trợ từ hiếm theo cách nào?
A. Ghép đơn vị con đã học để biểu diễn từ hiếm
B. Ánh xạ mọi từ hiếm vào một token duy nhất
C. Loại từ hiếm khỏi tập huấn luyện trước khi mã hóa
D. Giữ mọi từ hiếm luôn là một token nguyên vẹn
Đáp án đúng: A

Câu 51: Perplexity của language model liên hệ với cross-entropy thế nào?
A. Là số từ đúng nhân với độ dài câu tham chiếu
B. Hàm mũ của cross-entropy trung bình trên token
C. Là bình phương độ chính xác của từng token dự đoán
D. Là trung bình số tham số đang có trong decoder
Đáp án đúng: B

Câu 52: Encoder bidirectional hỗ trợ gán nhãn token vì sao?
A. Mỗi token chỉ đọc được các token ở bên trái nó
B. Mỗi token luôn đọc được nhãn thật của tập test
C. Mỗi token được cập nhật nhờ loss của câu khác
D. Token dùng ngữ cảnh cả bên trái lẫn phải
Đáp án đúng: D

Câu 53: Nếu cùng một tài liệu xuất hiện ở train và test cho NLP, sai sót là gì?
A. Không thể học attention trên chuỗi có nhiều token
B. Không thể dùng subword tokenization cho dữ liệu
C. Rò rỉ nội dung đánh giá sang tập huấn luyện
D. Không thể tính perplexity với mô hình đã fine-tune
Đáp án đúng: C

Câu 54: Dự báo chuỗi thời gian nên chia dữ liệu train và test ra sao?
A. Trộn mọi thời điểm rồi chia ngẫu nhiên theo tỉ lệ
B. Dùng tương lai để train rồi đo trên quá khứ cũ
C. Giữ train ở quá khứ, test ở tương lai
D. Dùng cùng một cửa sổ làm cả train và test
Đáp án đúng: C

Câu 55: Vì sao không nên fit scaler trên toàn chuỗi trước khi chia tập?
A. Giá trị bị thiếu sẽ tự tăng số lượng nhãn
B. Gradient của mọi lớp biến thành các vector 0
C. Kích thước minibatch bị thay đổi sau khi fit
D. Thống kê tương lai rò rỉ vào bước chuẩn hóa
Đáp án đúng: D

Câu 56: Rolling-origin backtest đánh giá forecasting theo cách nào?
A. Dự báo lần lượt tại các mốc tăng dần
B. Lặp nối test vào dữ liệu train ở cùng mốc
C. Lặp chọn checkpoint dựa trên test tốt nhất
D. Lặp xáo trộn toàn bộ các thời điểm trong tập
Đáp án đúng: A

Câu 57: Dự báo nhiều bước theo cách đệ quy có nhược điểm gì?
A. Không thể dùng RNN hay mạng Transformer nào
B. Sai số dự báo trước có thể tích lũy dần
C. Sai số của các bước chắc chắn độc lập hoàn toàn
D. Luôn cần nhãn thật của mọi bước trong tương lai
Đáp án đúng: B

Câu 58: Temporal causal convolution bảo đảm điều kiện gì?
A. Đầu ra thời điểm t chỉ đọc chính nhãn tại t
B. Đầu ra tại t không đọc quan sát sau t
C. Đầu ra thời điểm t không đọc được quá khứ
D. Đầu ra thời điểm t luôn đọc được nhãn tương lai
Đáp án đúng: B

Câu 59: Dữ liệu cảm biến đo ở các thời điểm không đều nên bổ sung gì?
A. Tổng số lần đánh giá qua mọi lần chạy optimizer
B. Nhãn của thời điểm kế tiếp vào mỗi vector input
C. Kích thước mẫu ngẫu nhiên từ tập validation
D. Khoảng thời gian và mask dữ liệu thiếu
Đáp án đúng: D

Câu 60: Khi dùng biến ngoại sinh cho dự báo tương lai, thông tin hợp lệ là gì?
A. Sai số trên test dùng để điều chỉnh biến đầu vào
B. Biến đã biết tại thời điểm lập dự báo
C. Biến thực tế chỉ xuất hiện sau kỳ cần dự báo
D. Nhãn tương lai dùng trực tiếp làm đặc trưng train
Đáp án đúng: B

Câu 61: Một lớp message passing của GNN cập nhật node dựa trên đâu?
A. Tổng hợp embedding các node kề theo cạnh
B. Tổng hợp các node có confidence cao nhất
C. Tổng hợp node không kề qua một thứ tự bất kỳ
D. Tổng hợp nhãn test của mọi node trong đồ thị
Đáp án đúng: A

Câu 62: Graph attention khác mean aggregator chủ yếu ở điểm nào?
A. Bỏ qua đặc trưng của node ở đầu cạnh đang xét
B. Học trọng số khác nhau cho các láng giềng
C. Cố định mọi cạnh có cùng trọng số khi tổng hợp
D. Luôn thay toàn bộ node bằng một embedding chung
Đáp án đúng: B

Câu 63: Khi GNN quá sâu gây over-smoothing, biểu hiện điển hình là gì?
A. Biểu diễn các node trở nên trực giao hoàn toàn
B. Biểu diễn các node có số chiều tăng vô hạn
C. Biểu diễn các node luôn bằng nhãn thật đầu vào
D. Embedding các node trở nên quá giống nhau
Đáp án đúng: D

Câu 64: Với link prediction, cách nào tránh rò rỉ khi tạo graph train?
A. Chọn negative trên test rồi đánh dấu là positive
B. Không đưa cạnh test vào message-passing graph train
C. Dùng cạnh test để tăng connectivity lúc train
D. Đưa nhãn test vào embedding của các node nguồn
Đáp án đúng: B
