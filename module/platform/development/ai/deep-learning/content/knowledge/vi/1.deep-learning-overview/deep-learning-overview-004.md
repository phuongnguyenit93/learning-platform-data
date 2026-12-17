# Ứng dụng học sâu cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị

## 1. Từ dữ liệu đến bài toán học sâu

Học sâu (*deep learning*) sử dụng mạng nơ-ron nhiều tầng để học biểu diễn từ dữ liệu, sau đó dùng biểu diễn đó để dự đoán, phân loại, nhận dạng, sinh nội dung hoặc hỗ trợ ra quyết định. Trong phạm vi **AI_DEEP_LEARNING**, mục tiêu không chỉ là biết tên kiến trúc, mà còn là **thiết kế, huấn luyện, đánh giá và so sánh mạng nơ-ron bằng thực nghiệm** trên các loại dữ liệu khác nhau.

Trong chương **Tổng quan học sâu**, năm loại dữ liệu dưới đây là những trường hợp tiêu biểu:

- **Ảnh:** mang cấu trúc không gian, màu sắc, hình dạng và quan hệ vị trí giữa các vùng ảnh.
- **Âm thanh:** là tín hiệu thay đổi theo thời gian, chứa nhịp điệu, tần số, giọng nói và âm thanh môi trường.
- **Văn bản:** gồm các đơn vị ngôn ngữ có ngữ cảnh, thứ tự và quan hệ ngữ nghĩa.
- **Chuỗi thời gian:** là các quan sát có mốc thời gian, xu hướng, mùa vụ và phụ thuộc quá khứ.
- **Đồ thị:** biểu diễn thực thể và quan hệ giữa chúng; cấu trúc kết nối là một phần của dữ liệu.

Một bài toán có giám sát thường được mô tả bằng:

\[
\hat{y}=f_{\theta}(x),\qquad
\theta^{*}=\arg\min_{\theta}\frac{1}{N}\sum_{i=1}^{N}
\mathcal{L}(f_{\theta}(x_i),y_i).
\]

Trong đó \(x\) là đầu vào, \(y\) là nhãn hoặc giá trị mục tiêu, \(f_{\theta}\) là mạng nơ-ron có tham số \(\theta\), và \(\mathcal{L}\) là hàm mất mát được tối ưu khi huấn luyện. Với học tự giám sát, nhãn huấn luyện có thể được tạo từ chính dữ liệu, chẳng hạn dự đoán token bị che hoặc đoạn tín hiệu bị ẩn. Với mô hình sinh, đầu ra có thể là một chuỗi token, một dạng sóng hoặc nội dung khác thay vì một nhãn duy nhất.

**Không có một kiến trúc tốt nhất cho mọi dữ liệu.** Cần bắt đầu bằng câu hỏi nghiệp vụ, loại đầu vào, loại đầu ra, điều kiện gán nhãn, nguồn lực tính toán và thước đo thành công.

| Loại dữ liệu | Biểu diễn đầu vào thường gặp | Tác vụ điển hình | Nhóm kiến trúc thường dùng | Chỉ số phù hợp |
| --- | --- | --- | --- | --- |
| Ảnh | Tensor pixel `[C, H, W]`, bản vá ảnh (*patch*) | Phân loại, phát hiện vật thể, phân đoạn | CNN, Vision Transformer, mô hình encoder–decoder | Macro-F1, mAP, IoU/Dice |
| Âm thanh | Dạng sóng, phổ thời gian–tần số, log-mel | Nhận dạng tiếng nói, nhận diện âm thanh, phân loại người nói | CNN, Conformer, Transformer, mô hình chuỗi | WER/CER, F1, EER |
| Văn bản | Token ID, attention mask, embedding | Phân loại, trích xuất thực thể, hỏi đáp, tóm tắt | Transformer encoder, encoder–decoder, decoder | F1, Exact Match, Recall@k, đánh giá con người |
| Chuỗi thời gian | Cửa sổ `[T, F]` và dấu thời gian | Dự báo, phát hiện bất thường, phân loại chuỗi | LSTM/GRU, TCN, Transformer thời gian | MAE/RMSE, MASE, PR-AUC |
| Đồ thị | Đỉnh, cạnh, thuộc tính đỉnh/cạnh | Phân loại nút, dự đoán liên kết, phân loại đồ thị | GCN, GraphSAGE, GAT, GNN dị thể | Macro-F1, ROC-AUC/PR-AUC, Hits@k |

Các chỉ số trong bảng chỉ là gợi ý. Việc lựa chọn phụ thuộc cách định nghĩa bài toán: ví dụ, phân loại ảnh đa nhãn khác phân loại ảnh một nhãn; phát hiện sự cố hiếm gặp cần quan tâm đặc biệt đến độ chính xác cảnh báo và tỷ lệ bỏ sót.

## 2. Ứng dụng với ảnh

### 2.1. Dữ liệu ảnh được xử lý như thế nào?

Một ảnh màu thường được biểu diễn bằng tensor ba kênh đỏ, xanh lá, xanh dương (*RGB*). Khi huấn luyện theo lô, dữ liệu có thể có dạng `[B, C, H, W]`, trong đó `B` là số ảnh mỗi lô, `C` là số kênh và `H, W` là chiều cao, chiều rộng.

Các tầng tích chập của **CNN** học bộ lọc cục bộ: các tầng đầu có thể phản hồi mạnh với cạnh và kết cấu, còn tầng sâu kết hợp chúng thành mẫu phức tạp hơn. **Vision Transformer (ViT)** chia ảnh thành các *patch*, biến chúng thành token và học quan hệ giữa các vùng qua attention. Hai hướng có ưu thế khác nhau về dữ liệu, chi phí huấn luyện, khả năng tận dụng mô hình tiền huấn luyện và bài toán cụ thể; cần kiểm chứng trên tập đánh giá thay vì kết luận kiến trúc nào luôn vượt trội.

### 2.2. Các bài toán chính

| Bài toán | Câu hỏi cần trả lời | Nhãn cần có | Đầu ra |
| --- | --- | --- | --- |
| Phân loại ảnh | Ảnh thuộc lớp nào? | Một hoặc nhiều nhãn cho cả ảnh | Xác suất theo lớp |
| Phát hiện vật thể | Có vật gì và nằm ở đâu? | Hộp giới hạn (*bounding box*) và lớp | Danh sách hộp, lớp, độ tin cậy |
| Phân đoạn ngữ nghĩa | Mỗi pixel thuộc loại nào? | Mặt nạ nhãn từng pixel | Bản đồ lớp theo pixel |
| Phân đoạn đối tượng | Pixel nào thuộc từng cá thể riêng? | Mặt nạ cho từng đối tượng | Các mặt nạ đối tượng |
| Truy xuất ảnh tương tự | Ảnh nào gần nhất về nội dung? | Cặp tương tự hoặc tín hiệu tự giám sát | Vector embedding và kết quả tìm kiếm |

**Ví dụ: kiểm tra lỗi bề mặt sản phẩm.** Nếu chỉ cần xác định một ảnh *đạt/không đạt*, phân loại ảnh là điểm xuất phát hợp lý. Nếu cần chỉ ra vết xước nằm ở đâu để công nhân xử lý, bài toán chuyển sang phát hiện hoặc phân đoạn. Hai hệ thống có thể dùng cùng camera nhưng khác hoàn toàn về công sức gán nhãn và cách đánh giá.

### 2.3. Quy trình thực nghiệm cho ảnh

1. **Thu thập có bao phủ:** ghi nhận thay đổi ánh sáng, góc máy, nền, thiết bị chụp và nhiều lô sản phẩm. Kiểm tra tỷ lệ ảnh lỗi và ảnh bình thường.
2. **Chia dữ liệu trước khi tăng cường:** các ảnh của cùng sản phẩm hoặc cùng phiên chụp nên được đặt trong cùng một tập để hạn chế rò rỉ. Chỉ tăng cường dữ liệu huấn luyện.
3. **Tiền xử lý nhất quán:** đổi kích thước, chuẩn hóa kênh và áp dụng augmentation phù hợp. Không xoay hoặc lật tùy ý nếu thao tác đó làm thay đổi ý nghĩa nhãn.
4. **Huấn luyện baseline rồi mô hình sâu:** so sánh một bộ phân loại đơn giản hoặc mô hình tiền huấn luyện đã tinh chỉnh (*fine-tuning*) với mô hình phức tạp hơn.
5. **Phân tích lỗi theo tình huống:** quan sát ma trận nhầm lẫn, ảnh dự đoán sai, vùng dự đoán và độ tin cậy trên thiết bị hoặc điều kiện ánh sáng chưa thấy.

Các thước đo cần chọn đúng: **macro-F1** hữu ích khi các lớp lệch nhau; **mAP** thường được dùng cho phát hiện đối tượng ở nhiều ngưỡng giao nhau; **IoU** hoặc **Dice** phù hợp với phân đoạn. Với ảnh y tế hay kiểm tra an toàn, độ nhạy, độ đặc hiệu và ngưỡng cảnh báo phải phù hợp rủi ro thực tế. Dự đoán của mô hình không nên được xem như kết luận chuyên môn độc lập.

## 3. Ứng dụng với âm thanh

### 3.1. Từ dạng sóng đến đặc trưng

Âm thanh được số hóa thành dãy mẫu \(s[n]\) theo tần số lấy mẫu, ví dụ 16 kHz nghĩa là 16.000 mẫu trong một giây. Khi xử lý cần nhất quán tần số lấy mẫu, số kênh, độ dài đoạn và cách chuẩn hóa biên độ.

Hai cách biểu diễn phổ biến là:

- **Dạng sóng thô (*waveform*):** mạng xử lý trực tiếp chuỗi biên độ, có thể học bộ lọc từ tín hiệu.
- **Phổ thời gian–tần số:** chia âm thanh thành các khung ngắn, dùng biến đổi Fourier thời gian ngắn (*STFT*), rồi biến đổi thành *mel spectrogram* hoặc *log-mel spectrogram*. Cách này làm nổi bật biến thiên năng lượng ở các dải tần theo thời gian.

Phổ âm thanh có cấu trúc hai chiều nhưng không đồng nghĩa với ảnh thông thường: trục thời gian và tần số có ý nghĩa vật lý khác nhau; tăng cường dữ liệu phải bảo toàn tín hiệu cần nhận dạng.

### 3.2. Tác vụ và kiến trúc

**Nhận dạng tiếng nói tự động (ASR)** biến âm thanh lời nói thành văn bản. Hệ thống có thể sử dụng encoder âm thanh với CTC hoặc kiến trúc encoder–decoder; mô hình Conformer kết hợp học đặc trưng cục bộ và ngữ cảnh dài. Một số mô hình tiền huấn luyện âm thanh cho phép tinh chỉnh khi dữ liệu gán nhãn còn ít.

**Phân loại âm thanh môi trường** xác định tiếng còi xe, tiếng mưa hoặc dấu hiệu hỏng hóc từ một đoạn âm. CNN trên log-mel là baseline mạnh và dễ kiểm tra. **Phát hiện sự kiện âm thanh** cần cả loại sự kiện lẫn khoảng thời gian bắt đầu/kết thúc. **Xác minh người nói** so sánh embedding giọng nói giữa hai mẫu; đây là bài toán khác với chuyển tiếng nói thành chữ.

**Ví dụ: phát hiện tiếng máy vận hành bất thường.** Mỗi đoạn 5 giây được biến thành log-mel spectrogram, đưa qua CNN để dự đoán `bình thường` hoặc `bất thường`. Nếu âm thanh bất thường chỉ xuất hiện trong 0,2 giây, nhãn cho cả đoạn có thể thiếu chính xác; có thể cần mô hình phát hiện theo khung thời gian.

### 3.3. Đánh giá và bẫy thực nghiệm

Với ASR, **WER (*Word Error Rate*)** thường được tính bằng:

\[
\mathrm{WER}=\frac{S+D+I}{N},
\]

trong đó `S` là số từ bị thay thế, `D` là số từ bị xóa, `I` là số từ chèn thêm và `N` là số từ trong bản chép tham chiếu. Có thể dùng **CER** khi đánh giá theo ký tự, đặc biệt trong những thiết lập mà tách từ chưa thống nhất. WER càng thấp thường càng tốt, nhưng cần quy định thống nhất cách chuẩn hóa dấu câu, chữ hoa và cách tách từ trước khi so sánh.

Với phân loại sự kiện hiếm, theo dõi precision, recall, F1 và PR-AUC; với phát hiện theo thời gian, thêm sai lệch vị trí thời gian và mức trễ phát hiện. Với xác minh người nói, **EER** là một thước đo thường gặp; ngưỡng vận hành thực tế nên được chọn theo chi phí xác minh sai hoặc từ chối nhầm.

Cần tránh đưa các đoạn ghi từ **cùng một bản thu**, cùng người nói hoặc cùng môi trường có dấu hiệu nhận dạng đặc biệt vào nhiều tập đánh giá. Một mô hình có thể học tiếng nền hoặc loại micro thay vì nội dung lời nói. Đánh giá riêng theo tiếng ồn, phương ngữ, thiết bị và khoảng cách tới micro giúp phát hiện hạn chế này.

## 4. Ứng dụng với văn bản

### 4.1. Biểu diễn văn bản

Máy tính không đọc trực tiếp câu chữ theo nghĩa con người. Văn bản được *tokenize* thành token (từ, mảnh từ hoặc ký hiệu), ánh xạ thành số nguyên rồi chuyển thành **embedding**. Transformer dùng attention để kết hợp thông tin ngữ cảnh của các token.

- **Encoder** thường phù hợp với phân loại, gán nhãn token, tìm kiếm ngữ nghĩa và biểu diễn văn bản.
- **Encoder–decoder** thường được sử dụng cho các bài toán biến đổi chuỗi thành chuỗi như dịch hoặc tóm tắt.
- **Decoder tự hồi quy** tạo token kế tiếp dựa vào ngữ cảnh trước đó, phù hợp nhiều tác vụ sinh văn bản và hội thoại.

Đây là các nhóm thiết kế, không phải giới hạn cứng: với dữ liệu và cách huấn luyện phù hợp, một kiến trúc có thể giải quyết nhiều tác vụ.

### 4.2. Ví dụ bài toán

**Phân loại văn bản:** dự đoán chủ đề phản hồi khách hàng hoặc mức độ ưu tiên của một yêu cầu hỗ trợ. Đầu ra là lớp hoặc các lớp và điểm tin cậy.

**Nhận dạng thực thể có tên (NER):** đánh dấu những đoạn văn bản biểu diễn người, địa điểm, tổ chức, mã sản phẩm hoặc loại thực thể được định nghĩa. Việc đánh giá cần xét đúng ranh giới thực thể, không chỉ đúng nhãn từng token.

**Truy xuất ngữ nghĩa:** mã hóa câu hỏi và tài liệu thành embedding, tìm các tài liệu liên quan. Có thể kết hợp mô hình truy xuất với mô hình sinh để trả lời dựa trên tài liệu (*retrieval-augmented generation*, RAG). Khi đó phải đánh giá **độ phù hợp của tài liệu truy xuất** và **mức độ có căn cứ của câu trả lời** như hai khía cạnh riêng.

**Tóm tắt và hỏi đáp:** chuyển văn bản dài thành thông tin ngắn, hoặc trả lời câu hỏi từ một đoạn nguồn. Các hệ thống cần kiểm tra khả năng bỏ sót, suy diễn sai và bịa thông tin, nhất là khi đầu ra được dùng cho quyết định quan trọng.

### 4.3. Thiết kế dữ liệu và phép đo

**Ví dụ: phân loại phiếu hỗ trợ.** Dữ liệu đầu vào gồm tiêu đề và mô tả; nhãn là `thanh toán`, `tài khoản`, `lỗi kỹ thuật` hoặc `khác`. Có thể bắt đầu bằng TF-IDF kết hợp bộ phân loại tuyến tính, sau đó tinh chỉnh một encoder Transformer. Nếu phiếu có thể thuộc nhiều chủ đề, cần đổi bài toán từ *đa lớp một nhãn* sang *đa nhãn* và điều chỉnh loss, ngưỡng dự đoán.

Các phép đo thường dùng:

| Tác vụ | Phép đo gợi ý | Điều cần chú ý |
| --- | --- | --- |
| Phân loại văn bản | Macro-F1, confusion matrix, precision/recall từng lớp | Lớp hiếm và chi phí nhầm lẫn |
| NER | Precision, recall, F1 ở cấp thực thể | Đúng cả vị trí bắt đầu, kết thúc và nhãn |
| Truy xuất | Recall@k, MRR, nDCG | Có hay không tài liệu phù hợp trong top-k; thứ tự kết quả |
| Hỏi đáp trích xuất | Exact Match, token F1 | Quy tắc chuẩn hóa và nhiều đáp án hợp lệ |
| Sinh/tóm tắt | ROUGE hoặc chỉ số tham khảo kết hợp đánh giá con người | Tính đúng sự thật, độ bao phủ, mức độ hữu ích |

**Rò rỉ nội dung** xảy ra khi các phiếu gần như trùng nhau, cùng một đoạn tài liệu hoặc những câu trả lời mẫu xuất hiện cả trong dữ liệu huấn luyện và kiểm thử. Cần xử lý trùng lặp và cân nhắc chia theo khách hàng, chủ đề, nguồn hoặc thời gian đúng với điều kiện dùng thực tế.

Với văn bản có thông tin cá nhân, nên ẩn hoặc quản lý dữ liệu nhạy cảm theo quyền truy cập, mục đích sử dụng và quy trình lưu trữ trước khi đưa vào pipeline huấn luyện.

## 5. Ứng dụng với chuỗi thời gian

### 5.1. Điểm khác biệt cốt lõi: thứ tự thời gian

Chuỗi thời gian gồm các quan sát có thứ tự, ví dụ doanh số mỗi ngày, nhiệt độ mỗi phút, công suất mỗi giây hoặc nhịp tim theo thời gian. Một mẫu đa biến có thể viết:

\[
X_t=[x_t^{(1)},x_t^{(2)},\ldots,x_t^{(F)}],
\]

với `F` là số biến đo tại thời điểm `t`. Nhiệm vụ dự báo một bước với cửa sổ dài `L` và chân trời `h` có dạng:

\[
(X_{t-L+1},\ldots,X_t)\longrightarrow \hat{y}_{t+h}.
\]

Nếu một giá trị chỉ được biết **sau** thời điểm `t`, không được đưa vào đầu vào dự báo tại `t`, kể cả khi trường dữ liệu đã xuất hiện trong tệp lưu trữ sau này.

### 5.2. Tác vụ và mô hình

- **Dự báo:** ước lượng nhu cầu, lượng điện, lưu lượng hoặc giá trị cảm biến tương lai.
- **Phân loại chuỗi:** nhận diện trạng thái vận hành hoặc loại hoạt động từ một đoạn tín hiệu.
- **Phát hiện bất thường:** tìm khoảng thời gian có hành vi khác thường, có thể dựa trên nhãn hoặc học cấu trúc dữ liệu bình thường.
- **Ước lượng xác suất/độ bất định:** dự đoán phân vị hoặc khoảng dự báo để hỗ trợ quyết định có tính đến rủi ro.

**LSTM/GRU** xử lý tuần tự với trạng thái ẩn; **TCN** dùng tích chập theo thời gian, có thể dùng tích chập nhân quả để tránh nhìn trước tương lai; **Transformer thời gian** học phụ thuộc giữa các mốc bằng attention. Đối với dữ liệu ít, có mùa vụ rõ rệt, các baseline như dự báo giá trị cuối cùng (*naive*) hoặc lặp lại cùng kỳ (*seasonal naive*) có thể rất cạnh tranh.

**Ví dụ: dự báo điện năng một giờ tới.** Đầu vào có thể là 24 giờ gần nhất của điện năng tiêu thụ, nhiệt độ và lịch vận hành; mục tiêu là điện năng ở giờ tiếp theo. Phải xác định rõ nhiệt độ trong tương lai có thực sự được dự báo trước hay không, thay vì vô tình dùng số đo tương lai khi huấn luyện.

### 5.3. Chia tập theo thời gian và đánh giá

Chia ngẫu nhiên từng hàng thường tạo đánh giá quá lạc quan vì các cửa sổ lân cận có dữ liệu chồng lặp và có thể chứa thông tin tương lai. Cách thông dụng là chia theo trục thời gian:

```text
Thời gian tăng dần ---------------------------------------------------->
|              Train              |   Validation   |       Test       |
                  ^                      ^                  ^
        học tham số và scaler   chọn siêu tham số    kiểm tra cuối
```

Nên đánh giá thêm bằng **walk-forward backtesting**: huấn luyện trên một khoảng quá khứ, dự đoán khoảng tiếp theo, dịch mốc cắt rồi lặp lại. Với nhiều máy hoặc cửa hàng, cần cân nhắc cả việc chia theo **thực thể** nếu mô hình sẽ chạy trên thực thể chưa từng xuất hiện.

Một quy trình dự báo đúng cần:

1. Xác định thời điểm ra quyết định, chân trời dự báo và biến thực sự quan sát được lúc đó.
2. Chia train/validation/test theo thời gian hoặc thực thể trước khi học mọi phép biến đổi từ dữ liệu.
3. Tính tham số chuẩn hóa, bù giá trị thiếu hoặc chọn đặc trưng **chỉ trên train**, rồi áp dụng sang các tập còn lại.
4. Tạo cửa sổ với mục tiêu tại đúng thời điểm; không cho nhãn hoặc thống kê tương lai đi vào đầu vào.
5. So sánh với baseline đơn giản trên cùng những mốc dự báo.

Đối với dự báo số, **MAE** là trung bình độ lệch tuyệt đối, **RMSE** nhấn mạnh sai số lớn, còn **MASE** chuẩn hóa sai số bằng mức sai số của baseline naive trên dữ liệu huấn luyện. Nếu dùng dự báo phân vị, *pinball loss* đánh giá mức độ phù hợp của các phân vị dự báo. Không nên dựa riêng vào MAPE khi giá trị thực bằng hoặc rất gần 0.

Chẳng hạn, với ba giá trị thực `[10, 12, 9]` và dự báo `[8, 11, 10]`:

\[
\mathrm{MAE}=\frac{2+1+1}{3}\approx 1{,}33,
\qquad
\mathrm{RMSE}=\sqrt{\frac{2^2+1^2+1^2}{3}}\approx 1{,}41.
\]

Trong phát hiện bất thường, điểm số dự báo tốt không đảm bảo bắt được sự cố. Cần đo precision/recall trên các sự kiện thực, tỷ lệ cảnh báo sai theo giờ hoặc theo ngày, và độ trễ phát hiện.

### 5.4. Ví dụ cấu trúc mô hình bằng PyTorch

Đoạn mã dưới đây minh họa **hình dạng tensor** cho mạng LSTM dự báo một giá trị từ một cửa sổ đa biến. Dữ liệu ngẫu nhiên chỉ để kiểm tra cách nối các tầng, **không phải** kết quả huấn luyện hay bằng chứng về chất lượng dự báo.

```python
import torch
from torch import nn


class ForecastLSTM(nn.Module):
    def __init__(self, n_features: int, hidden_size: int = 64):
        super().__init__()
        self.encoder = nn.LSTM(
            input_size=n_features,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: [batch, lookback, n_features]
        outputs, _ = self.encoder(x)
        return self.head(outputs[:, -1, :]).squeeze(-1)


model = ForecastLSTM(n_features=4)
x = torch.randn(32, 48, 4)  # 32 cửa sổ, 48 mốc, 4 biến
y_hat = model(x)             # [32], chưa qua huấn luyện
assert y_hat.shape == (32,)
```

Trong thí nghiệm thực, cần thay tensor ngẫu nhiên bằng cửa sổ từ dữ liệu train, xây dựng target khớp chân trời dự báo, tính loss với nhãn thật, tối ưu tham số và đo sai số trên các khoảng thời gian độc lập.

## 6. Ứng dụng với đồ thị

### 6.1. Vì sao cần mô hình hiểu quan hệ?

Không phải mọi dữ liệu đều là một hàng thuộc tính độc lập. Trong mạng xã hội, hệ thống gợi ý, chuỗi cung ứng hoặc mạng giao thông, việc **ai liên kết với ai** có thể quyết định dự đoán.

Một đồ thị thường viết \(G=(V,E)\), trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh; mỗi đỉnh/cạnh có thể kèm thuộc tính. Đồ thị có thể có hướng, vô hướng, trọng số, thời gian hoặc nhiều loại đỉnh/cạnh (*heterogeneous graph*).

Ví dụ, trong hệ thống gợi ý:

- Đỉnh `người dùng` và `sản phẩm` là hai loại thực thể.
- Cạnh `đã xem` hoặc `đã mua` phản ánh tương tác.
- Thuộc tính đỉnh có thể gồm thông tin sản phẩm, còn cạnh có thể chứa thời gian tương tác.
- Mục tiêu là dự đoán khả năng người dùng tương tác với sản phẩm chưa thấy.

### 6.2. Graph Neural Network học điều gì?

**Graph Neural Network (GNN)** kết hợp thông tin của một đỉnh với thông tin các đỉnh lân cận thông qua nhiều lượt *message passing*. Một biểu thức khái quát là:

\[
h_v^{(k+1)}
=\phi\!\left(h_v^{(k)},
\operatorname{AGG}_{u\in\mathcal{N}(v)}
\psi(h_v^{(k)},h_u^{(k)},e_{uv})\right).
\]

Trong đó \(h_v^{(k)}\) là biểu diễn của đỉnh `v` tại tầng `k`, \(\mathcal{N}(v)\) là các đỉnh kề, \(e_{uv}\) là thông tin cạnh, \(\psi\) tạo thông điệp và \(\operatorname{AGG}\) tổng hợp các thông điệp. Sau một tầng, đỉnh có thể khai thác thông tin lân cận một bước; qua nhiều tầng, phạm vi thông tin có thể mở rộng.

Một số họ kiến trúc:

- **GCN:** tổng hợp đặc trưng lân cận với cách chuẩn hóa dựa trên cấu trúc đồ thị.
- **GraphSAGE:** học cách lấy mẫu và tổng hợp lân cận, phù hợp một số kịch bản suy luận cho đỉnh mới.
- **GAT:** dùng cơ chế attention để gán trọng số khác nhau cho thông tin từ các đỉnh kề.
- **GNN dị thể:** xử lý nhiều loại đỉnh và cạnh, ví dụ người dùng–sản phẩm–danh mục.

Không phải bài toán đồ thị nào cũng cần GNN. Các đặc trưng thống kê cấu trúc, embedding đồ thị đơn giản hoặc bộ phân loại truyền thống là baseline quan trọng, đặc biệt khi ít dữ liệu có nhãn.

### 6.3. Tác vụ và cách kiểm chứng

| Tác vụ | Ví dụ | Điều được dự đoán |
| --- | --- | --- |
| Phân loại đỉnh | Xác định nhóm của một tài khoản | Nhãn cho từng đỉnh |
| Dự đoán liên kết | Gợi ý bạn bè hoặc sản phẩm | Khả năng tồn tại/tương tác của cặp đỉnh |
| Phân loại đồ thị | Dự đoán tính chất một phân tử | Nhãn hoặc giá trị cho toàn đồ thị |
| Phát hiện bất thường | Tìm cụm giao dịch có quan hệ bất thường | Điểm hoặc nhãn bất thường ở nút/cạnh/nhóm |

**Ví dụ: dự đoán gian lận trong mạng giao dịch.** Các tài khoản là đỉnh, giao dịch là cạnh có thời gian và giá trị. Mô hình có thể khai thác các mẫu liên kết đáng ngờ cùng với đặc trưng của tài khoản. Tuy nhiên, khi đánh giá cần chỉ cho mô hình thấy **những giao dịch đã tồn tại tại thời điểm dự đoán**; nếu đưa cả liên kết và kết quả điều tra tương lai vào đồ thị, điểm kiểm thử sẽ bị thổi phồng.

Với dự đoán liên kết, cần xác định rõ cách chọn các cặp **không có liên kết** làm mẫu âm. Không thể mặc định mọi cặp chưa ghi nhận đều là quan hệ thực sự không tồn tại. Chất lượng đánh giá phụ thuộc cách lấy mẫu âm, thời điểm quan sát và ứng dụng dự kiến.

Các lỗi đáng chú ý khác là: thông tin nhãn bị lan truyền giữa tập huấn luyện và kiểm thử; đánh giá đỉnh đã biết nhưng triển khai cho đỉnh mới (*transductive* so với *inductive*); chi phí bộ nhớ khi đồ thị lớn; và **oversmoothing** khi biểu diễn các đỉnh trở nên quá giống nhau qua nhiều tầng. Có thể cần lấy mẫu láng giềng, giới hạn số tầng và đánh giá theo thời gian.

## 7. Chọn kiến trúc và thiết kế thực nghiệm

Sự khác nhau về dữ liệu dẫn đến sự khác nhau về **đầu vào, ranh giới mẫu và nguy cơ rò rỉ**. Một quy trình nhất quán giúp so sánh mô hình một cách công bằng:

```mermaid
flowchart TD
    A["Định nghĩa quyết định và mục tiêu"] --> B["Khảo sát dữ liệu, nhãn và quyền sử dụng"]
    B --> C["Xác định đơn vị mẫu và cách chia tập"]
    C --> D["Dựng baseline và thước đo"]
    D --> E["Chọn biểu diễn và kiến trúc"]
    E --> F["Huấn luyện, tinh chỉnh trên validation"]
    F --> G["Đánh giá test, phân tích lỗi theo nhóm"]
    G --> H["Triển khai, theo dõi suy giảm và cập nhật"]
    G -->|"Chưa đáp ứng mục tiêu"| E
```

### 7.1. Chọn theo tác vụ thay vì chạy theo tên mô hình

Đặt câu hỏi lần lượt:

1. **Đầu ra cần gì?** Một nhãn, vị trí, chuỗi ký tự, số dự báo, hay xác suất của một quan hệ?
2. **Cấu trúc nào quan trọng?** Không gian của ảnh, tần số–thời gian của âm thanh, thứ tự token, quan hệ quá khứ–tương lai hay cạnh đồ thị?
3. **Có bao nhiêu dữ liệu gán nhãn?** Có mô hình tiền huấn luyện, nguồn nhãn yếu hoặc dữ liệu tự giám sát nào phù hợp?
4. **Mẫu độc lập được định nghĩa ra sao?** Một bệnh nhân, một sản phẩm, một người nói, một văn bản gốc, một máy, một đỉnh hay một khoảng thời gian?
5. **Giới hạn triển khai là gì?** Độ trễ, bộ nhớ, chi phí, tính giải thích, quyền riêng tư, tần suất cập nhật và nhu cầu chạy ngoại tuyến.

Ví dụ, CNN nhỏ có thể hợp lý hơn mô hình thị giác rất lớn khi hệ thống kiểm tra sản phẩm chạy trên thiết bị biên. Ngược lại, một encoder văn bản đã tiền huấn luyện có thể hữu ích khi có ít nhãn nhưng nhiều câu viết đa dạng. Lựa chọn cuối cùng cần được quyết định bằng cùng một giao thức đánh giá.

### 7.2. Loss huấn luyện và metric sản phẩm có vai trò khác nhau

*Loss* giúp cập nhật tham số; *metric* đánh giá kết quả mà người dùng quan tâm. Chúng có thể khác nhau:

- Mô hình phân loại có thể tối ưu cross-entropy, nhưng hệ thống ưu tiên recall tại mức cảnh báo giả cho phép.
- Mô hình dự báo có thể tối ưu MSE, nhưng bộ phận vận hành quan tâm MAE, sai số ở giờ cao điểm và độ tin cậy của khoảng dự báo.
- Mô hình truy xuất có thể học bằng contrastive loss, nhưng cần so sánh Recall@k hay nDCG trên các truy vấn thực tế.

Giữ **test** cho lần đánh giá cuối sau khi đã chọn mô hình và ngưỡng trên **validation**. Nếu liên tục dựa vào test để thay đổi quyết định, test không còn là đánh giá độc lập.

### 7.3. Bảng kiểm tối thiểu trước khi tin kết quả

| Hạng mục | Câu hỏi cần kiểm tra |
| --- | --- |
| Dữ liệu | Có bao phủ điều kiện thực tế, tỷ lệ nhãn, nhóm hiếm, thiết bị/nguồn dữ liệu không? |
| Chia tập | Có mẫu trùng, cùng thực thể, cùng phiên ghi hoặc dữ liệu tương lai đi qua ranh giới tập không? |
| Tiền xử lý | Thống kê chuẩn hóa và từ vựng/biến đổi học từ dữ liệu có chỉ dùng train không? |
| Baseline | Có ít nhất một cách đơn giản để biết mô hình sâu mang lại cải thiện thật không? |
| So sánh | Các mô hình có dùng cùng dữ liệu, cách chia, tài nguyên và metric không? |
| Độ ổn định | Có chạy nhiều seed hoặc khoảng đánh giá để nhận biết biến động không? |
| Phân tích lỗi | Kết quả theo nhóm, thời điểm, loại trường hợp hiếm và độ tin cậy ra sao? |
| Vận hành | Độ trễ, chi phí, drift, dữ liệu thiếu, giám sát và kịch bản quay về baseline đã rõ chưa? |

Các bước trên cũng giúp phân biệt **kết quả thực nghiệm** với khả năng đưa mô hình vào sản phẩm. Đạt metric tốt trên một tập dữ liệu không tự động chứng minh mô hình an toàn, công bằng hay bền vững ở môi trường mới.

## 8. Ví dụ tích hợp: giám sát thiết bị trong nhà máy

Giả sử một cơ sở sản xuất muốn **cảnh báo nguy cơ hỏng thiết bị trong 24 giờ tiếp theo**. Dữ liệu đến từ nhiều nguồn:

| Nguồn | Dữ liệu quan sát | Hướng xử lý học sâu khả dĩ |
| --- | --- | --- |
| Camera | Ảnh bộ phận máy, vết nứt, rò rỉ | CNN/ViT phân loại hoặc phân đoạn vùng lỗi |
| Micro | Tiếng rung, tiếng va chạm, tiếng động cơ | CNN trên log-mel hoặc encoder âm thanh |
| Nhật ký kỹ thuật | Mô tả sửa chữa, mã lỗi viết tự do | Encoder văn bản trích xuất thông tin sự cố |
| Cảm biến | Nhiệt độ, áp suất, rung theo thời gian | TCN/LSTM/Transformer dự báo hoặc nhận biết bất thường |
| Sơ đồ thiết bị | Máy, linh kiện, kết nối phụ thuộc | GNN học quan hệ truyền ảnh hưởng giữa các bộ phận |

Để lập bài toán đúng, cần thống nhất **đơn vị dự đoán** là cặp `(thiết bị, thời điểm t)`, **đầu ra** là khả năng phát sinh sự cố trong khoảng `(t, t + 24 giờ]`, và **đầu vào** chỉ gồm dữ liệu có sẵn đến thời điểm `t`.

Một thiết kế thử nghiệm có thể thực hiện như sau:

1. **Lập nhãn:** dựa vào hồ sơ sự cố đã được xác minh, quy định rõ thế nào là hỏng và xử lý các trường hợp thiếu ghi nhận. Không dùng thông tin sửa chữa sau `t` như một đặc trưng đầu vào tại `t`.
2. **Đồng bộ nguồn:** gắn ảnh, âm thanh, log và cảm biến với ID thiết bị, múi giờ và cửa sổ quan sát; thể hiện rõ nguồn bị thiếu. Không ép các nguồn có tần số khác nhau thành mẫu đồng nhất một cách tùy tiện.
3. **Xây dựng baseline:** dùng ngưỡng cảnh báo cảm biến hoặc mô hình đơn giản trên đặc trưng thống kê.
4. **Thử từng nhánh:** huấn luyện mô hình ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị nếu nguồn dữ liệu tương ứng đủ tin cậy.
5. **Kết hợp biểu diễn:** lấy embedding từ những nhánh hữu ích, nối hoặc kết hợp có cơ chế xử lý thiếu dữ liệu, rồi dự đoán nguy cơ. So sánh với từng nhánh đơn lẻ để xác minh phần đóng góp.
6. **Đánh giá theo thời gian và thiết bị:** giữ các khoảng tương lai độc lập; nếu sản phẩm phục vụ nhà máy hoặc thiết bị mới, có thêm tập đánh giá theo nhà máy/thiết bị chưa thấy.
7. **Đánh giá vận hành:** đo recall sự cố tại một số lượng cảnh báo giả cho phép, thời gian cảnh báo trước khi hỏng, thời gian xử lý và chi phí triển khai.

Không cần tích hợp cả năm nhánh ngay từ đầu. Nếu ảnh và âm thanh ít dữ liệu hoặc chất lượng thấp, mô hình chuỗi thời gian đơn giản có thể là lựa chọn tốt hơn. Nếu thêm nhánh đồ thị không cải thiện kết quả trên tập kiểm thử độc lập, nên cân nhắc chi phí duy trì dữ liệu liên kết trước khi sử dụng.

## 9. Từ mô hình chạy được đến mô hình dùng được

Một hệ thống học sâu vận hành lâu dài cần theo dõi **drift**: camera được thay, tiếng ồn nhà xưởng thay đổi, thuật ngữ trong phiếu hỗ trợ khác đi, mùa vụ dịch chuyển hoặc mạng quan hệ phát triển. Theo dõi thống kê đầu vào, độ trễ, lỗi dữ liệu, tỷ lệ dự đoán, metric khi nhãn thực đến và sự thay đổi hiệu năng theo nhóm.

Khi hiệu năng giảm, hãy kiểm tra lần lượt dữ liệu đầu vào, cách gán nhãn, quy trình tiền xử lý, thay đổi trong môi trường và chỉ sau đó cân nhắc huấn luyện lại. Cần lưu phiên bản dữ liệu, cấu hình, trọng số, thời điểm đánh giá và điều kiện triển khai để một kết quả có thể tái lập.

Trong mọi lĩnh vực, câu hỏi quan trọng nhất khi đọc một báo cáo không phải chỉ là **“mô hình đạt bao nhiêu điểm?”**, mà là **“đạt điểm đó trên dữ liệu nào, với đầu vào nào có sẵn tại thời điểm dự đoán, so với baseline nào, và trong điều kiện vận hành nào?”**. Trả lời đầy đủ các câu hỏi này giúp lựa chọn kiến trúc và ứng dụng học sâu dựa trên bằng chứng thực nghiệm thay vì dựa trên độ phức tạp của mô hình.
