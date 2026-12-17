Bạn xác định khi nào một bài toán nên dùng deep learning thay vì mô hình học máy truyền thống dựa trên dữ liệu, độ phức tạp và chi phí như thế nào?
Bạn chuyển yêu cầu sản phẩm thành đơn vị dự đoán, đầu vào, nhãn và chỉ số thành công cho một mô hình nơ-ron ra sao?
Bạn thiết kế phép chia tập huấn luyện, kiểm định và kiểm thử thế nào khi nhiều mẫu thuộc cùng một người dùng hoặc đối tượng?
Những dạng rò rỉ dữ liệu nào có thể làm kết quả đánh giá deep learning cao giả tạo ngay cả khi đã chia tập ngẫu nhiên?
Bạn ước lượng nhu cầu dữ liệu và chất lượng nhãn trước khi tăng kích thước mô hình như thế nào?
Khi nhãn do nhiều người gán bất đồng, bạn đo mức nhất quán và xử lý trường hợp không có đáp án chắc chắn ra sao?
Bạn xử lý mất cân bằng lớp bằng lấy mẫu, trọng số hàm mất mát hoặc focal loss và đánh giá tác dụng của từng cách như thế nào?
Bạn quyết định phép biến đổi tăng cường dữ liệu nào giữ nguyên ý nghĩa nhãn và phép nào có thể làm sai bài toán ra sao?
Bạn tổ chức bước chuẩn hóa dữ liệu thế nào để các thống kê trên tập kiểm thử không ảnh hưởng đến quá trình huấn luyện?
Bạn tạo một baseline đủ mạnh và ngân sách thử nghiệm công bằng trước khi so sánh nhiều kiến trúc deep learning như thế nào?
Bạn giải thích vai trò của backpropagation và cách đạo hàm được truyền qua các lớp có tham số chia sẻ ra sao?
Khi gradient biến mất hoặc bùng nổ trong mạng sâu, bạn tìm nguyên nhân và chọn cách khắc phục theo dấu hiệu nào?
Bạn chọn hàm kích hoạt và phương pháp khởi tạo trọng số cho từng cấu trúc mạng dựa trên cơ sở nào?
Residual connection thay đổi việc lan truyền tín hiệu và gradient trong một mạng rất sâu như thế nào?
Bạn so sánh Batch Normalization và Layer Normalization khi huấn luyện với batch nhỏ hoặc độ dài chuỗi thay đổi ra sao?
Bạn chọn cross-entropy, binary cross-entropy, MSE hay một loss theo nhiệm vụ dựa trên cách biểu diễn đầu ra như thế nào?
Khi loss huấn luyện giảm nhưng chỉ số sản phẩm không cải thiện, bạn kiểm tra mức độ phù hợp của hàm mất mát ra sao?
Bạn so sánh SGD có momentum với AdamW trong cùng bài toán bằng thiết kế thí nghiệm nào để tránh kết luận thiên lệch?
Bạn lựa chọn learning rate ban đầu, warmup và lịch giảm learning rate dựa trên diễn biến loss và gradient như thế nào?
Batch size, gradient accumulation và tốc độ học tương tác ra sao khi bị giới hạn bộ nhớ GPU?
Bạn quyết định dùng weight decay, dropout, label smoothing và early stopping theo những dấu hiệu quá khớp nào?
Khi một mô hình không học được trên một tập mẫu rất nhỏ, bạn thực hiện các kiểm tra nào để định vị lỗi pipeline?
Bạn dùng gradient clipping trong trường hợp nào và kiểm chứng nó xử lý nguyên nhân hay chỉ che triệu chứng ra sao?
Khi huấn luyện mixed precision xuất hiện NaN, bạn xác định vấn đề ở dữ liệu, loss scaling hay phép toán nào như thế nào?
Bạn thiết kế checkpoint để có thể tiếp tục huấn luyện nhất quán cả trọng số, optimizer, scheduler và trạng thái ngẫu nhiên ra sao?
Bạn kiểm soát seed, phiên bản dữ liệu, cấu hình và môi trường chạy để người khác tái lập cùng kết quả thí nghiệm như thế nào?
Bạn thực hiện tìm kiếm siêu tham số ra sao để không sử dụng tập kiểm thử như một công cụ chọn mô hình?
Bạn dùng ablation study để xác định một thành phần kiến trúc thực sự đóng góp bao nhiêu vào chất lượng mô hình như thế nào?
Bạn báo cáo độ biến thiên giữa nhiều lần chạy và khoảng tin cậy thế nào khi chênh lệch giữa hai mô hình rất nhỏ?
Bạn xác định ngưỡng quyết định khi chi phí false positive và false negative khác nhau trong sản phẩm thực tế ra sao?
Bạn đánh giá chất lượng xác suất dự đoán và hiệu chỉnh calibration khi mô hình phân loại rất tự tin nhưng thường sai như thế nào?
Bạn phân tích lỗi theo từng nhóm dữ liệu, độ khó và bối cảnh sử dụng để phát hiện mô hình hoạt động kém ở đâu?
Bạn phân biệt suy giảm do distribution shift với lỗi xử lý đầu vào khi kết quả thực tế giảm sau triển khai như thế nào?
Bạn so sánh các phương pháp giải thích dự đoán và giới hạn độ tin cậy của bản đồ chú ý hoặc saliency map ra sao?
Bạn giải thích vai trò của kernel, stride, padding và receptive field khi thiết kế CNN cho ảnh có nhiều kích cỡ như thế nào?
Khi cần nhận diện chi tiết rất nhỏ trong ảnh lớn, bạn chọn độ phân giải, crop hoặc cơ chế đa tỉ lệ để giữ thông tin ra sao?
Bạn so sánh CNN và Vision Transformer trên cùng dữ liệu ảnh theo chất lượng, lượng dữ liệu và chi phí suy luận như thế nào?
Bạn quyết định đóng băng backbone, fine-tune toàn bộ hay chỉ huấn luyện head khi chuyển mô hình ảnh sang miền dữ liệu mới ra sao?
Bạn đánh giá một bộ phân loại ảnh có độ lệch ánh sáng, góc chụp và loại thiết bị so với dữ liệu huấn luyện như thế nào?
Khi mô hình phát hiện vật thể có accuracy cao nhưng định vị sai, bạn phân tích precision-recall và các ngưỡng IoU như thế nào?
Bạn lựa chọn Dice loss, IoU loss hoặc pixel-wise loss cho phân đoạn ảnh khi đối tượng cần tìm rất nhỏ ra sao?
Khi nhãn mask phân đoạn có biên không chắc chắn giữa các người gán nhãn, bạn thiết kế đánh giá mô hình thế nào?
Bạn phân biệt tăng cường ảnh hợp lệ cho phân loại và cho các nhiệm vụ có tọa độ như detection hoặc segmentation ra sao?
Bạn chọn biểu diễn waveform, spectrogram hay mel-spectrogram cho một bài toán âm thanh dựa trên thông tin cần giữ như thế nào?
Sample rate, độ dài cửa sổ và hop length trong phép biến đổi thời gian-tần số ảnh hưởng tới khả năng nhận biết âm thanh ngắn như thế nào?
Bạn xử lý âm lượng, nhiễu nền, khoảng lặng và thiết bị thu khác nhau khi chuẩn bị dữ liệu tiếng nói ra sao?
Bạn phân chia dữ liệu theo người nói thế nào để tránh hệ thống nhận diện tiếng nói ghi nhớ giọng đã thấy trong huấn luyện?
Bạn so sánh CTC với encoder-decoder có attention cho nhận dạng tiếng nói ở yêu cầu căn chỉnh và giải mã như thế nào?
Bạn dùng WER hoặc CER để đánh giá ASR nhưng xử lý khác biệt dấu câu, chuẩn hóa chữ số và phương ngữ ra sao?
Khi hệ thống nhận dạng âm thanh phải phản hồi theo thời gian thực, bạn cân bằng độ trễ, độ dài ngữ cảnh và độ chính xác như thế nào?
Bạn xác định augmentation bằng thay đổi tốc độ hoặc trộn nhiễu có làm sai nhãn của một bài toán cảm xúc giọng nói hay không ra sao?
Bạn giải thích tác động của tokenizer và độ dài token lên chất lượng, chi phí và khả năng biểu diễn từ hiếm của mô hình ngôn ngữ như thế nào?
Bạn so sánh embedding tĩnh và embedding theo ngữ cảnh cho bài toán phân loại hoặc truy xuất văn bản ra sao?
Self-attention biểu diễn quan hệ giữa các token khác gì so với RNN, và chi phí tính toán tăng theo độ dài chuỗi như thế nào?
Bạn phân biệt causal mask với bidirectional attention mask và chọn loại phù hợp cho sinh văn bản hoặc phân loại ra sao?
Khi văn bản đầu vào dài hơn giới hạn ngữ cảnh, bạn thiết kế cắt đoạn, cửa sổ trượt hoặc mô hình phân cấp như thế nào?
Bạn cân nhắc fine-tuning toàn bộ, adapter và LoRA dựa trên chất lượng, bộ nhớ và khả năng bảo trì như thế nào?
Bạn xác định khi nào nên dùng encoder-only, decoder-only hoặc encoder-decoder cho phân loại, sinh và tóm tắt văn bản ra sao?
Teacher forcing trong huấn luyện sinh chuỗi có thể tạo khoảng cách với lúc suy luận như thế nào và bạn kiểm tra tác động đó ra sao?
Bạn so sánh greedy decoding, beam search và sampling theo độ chính xác, đa dạng và yêu cầu ứng dụng như thế nào?
Bạn xây dựng thước đo cho đầu ra văn bản khi có nhiều câu trả lời chấp nhận được và các chỉ số tham chiếu tự động chưa đủ ra sao?
Bạn kiểm tra rò rỉ dữ liệu giữa tập pretraining, fine-tuning và benchmark văn bản trước khi tin vào điểm đánh giá như thế nào?
Bạn thiết kế bộ đánh giá cho mô hình sinh văn bản để phát hiện bịa đặt thông tin, thiên lệch và câu trả lời không đúng ngữ cảnh ra sao?
Bạn chọn RNN, LSTM, temporal convolution hay Transformer cho chuỗi thời gian dựa trên độ dài phụ thuộc và chi phí như thế nào?
Bạn chia train-validation-test theo thời gian và nhóm thực thể thế nào để mô phỏng đúng dự báo tương lai?
Những đặc trưng nào từ tương lai dễ gây rò rỉ khi xây tập dữ liệu dự báo chuỗi thời gian và bạn loại trừ chúng ra sao?
Bạn xử lý dữ liệu chuỗi có khoảng lấy mẫu không đều, giá trị thiếu và thay đổi múi giờ trước khi huấn luyện như thế nào?
Bạn thiết kế dự báo nhiều bước trực tiếp, lặp đệ quy hoặc theo chuỗi đầu ra để hạn chế lỗi tích lũy ra sao?
Bạn so sánh các mô hình dự báo bằng rolling-origin backtesting và giữ ngân sách tính toán nhất quán như thế nào?
Bạn chọn MAE, RMSE, MASE hay thước đo xác suất dự báo theo mục tiêu kinh doanh và đặc tính chuỗi như thế nào?
Bạn huấn luyện mô hình dự báo khoảng tin cậy hoặc phân phối dự báo rồi kiểm tra calibration theo từng chân trời ra sao?
Khi chuỗi thời gian có cú sốc bất thường chưa từng gặp, bạn đánh giá tính bền vững của mô hình và lựa chọn fallback như thế nào?
Bạn biểu diễn đỉnh, cạnh, thuộc tính, hướng và loại quan hệ khi chuyển một bài toán kinh doanh thành dữ liệu đồ thị ra sao?
Message passing trong GNN tổng hợp thông tin từ lân cận như thế nào và phụ thuộc vào số lớp ra sao?
Bạn so sánh GCN, GraphSAGE và graph attention cho bài toán dự đoán đỉnh có quan hệ không đồng đều như thế nào?
Bạn nhận diện oversmoothing khi tăng độ sâu GNN và thử các cơ chế giữ thông tin riêng của từng đỉnh ra sao?
Khi quan hệ quan trọng nằm ở các đỉnh rất xa nhau, bạn chẩn đoán oversquashing và thay đổi cấu trúc xử lý như thế nào?
Bạn thiết kế phép chia dữ liệu cho node classification, link prediction và đồ thị thay đổi theo thời gian để tránh rò rỉ ra sao?
Khi huấn luyện link prediction, bạn chọn negative samples như thế nào để không biến liên kết chưa quan sát thành nhãn âm chắc chắn?
Bạn xử lý đồ thị có nhiều loại đỉnh và cạnh bằng kiến trúc hoặc cơ chế attention nào, và so sánh với mô hình đồng nhất ra sao?
Bạn kiểm chứng một GNN có thực sự khai thác cấu trúc đồ thị thay vì chỉ dựa trên thuộc tính đỉnh bằng ablation nào?
Bạn chọn học có giám sát, tự giám sát hoặc contrastive learning khi dữ liệu thô nhiều nhưng nhãn hạn chế như thế nào?
Bạn xây dựng hai góc nhìn tăng cường dữ liệu cho contrastive learning mà vẫn giữ ngữ nghĩa đối tượng ra sao?
Bạn phát hiện representation collapse trong học biểu diễn và đánh giá chất lượng embedding bằng tác vụ downstream như thế nào?
Bạn so sánh linear probing, k-nearest neighbors và fine-tuning để đo khả năng chuyển giao biểu diễn đã học như thế nào?
Bạn phân biệt mục tiêu biểu diễn của autoencoder, variational autoencoder và mô hình diffusion trong một bài toán tạo dữ liệu ra sao?
Bạn đánh giá chất lượng và tính đa dạng của dữ liệu sinh ra khi chỉ nhìn loss huấn luyện không đủ như thế nào?
Khi huấn luyện nhiều nhiệm vụ cùng lúc làm một nhiệm vụ kém đi, bạn phân tích xung đột gradient và cân bằng loss ra sao?
Bạn so sánh teacher-student distillation với huấn luyện mô hình nhỏ trực tiếp trên cùng tập dữ liệu như thế nào?
Bạn đo tác động của pruning và quantization lên độ chính xác, độ trễ và bộ nhớ trên đúng thiết bị triển khai ra sao?
Bạn thiết kế benchmark suy luận để phân biệt latency từng yêu cầu, throughput theo batch và thời gian khởi động mô hình như thế nào?
Bạn xác định rủi ro về dữ liệu cá nhân, khả năng ghi nhớ mẫu hiếm và quyền truy cập khi huấn luyện mô hình trên dữ liệu nhạy cảm ra sao?
Bạn giám sát chất lượng, drift dữ liệu, tỷ lệ lỗi và chi phí sau triển khai để quyết định thời điểm đánh giá lại mô hình như thế nào?
Bạn trình bày kết quả so sánh kiến trúc qua bảng ablation, chi phí huấn luyện, độ chính xác và độ ổn định để nhóm ra quyết định ra sao?
