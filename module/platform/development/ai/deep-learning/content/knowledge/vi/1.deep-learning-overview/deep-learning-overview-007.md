# Chu trình từ xác định bài toán đến huấn luyện, đánh giá và triển khai

> **Học phần:** AI_DEEP_LEARNING · **Chương:** Tổng quan học sâu  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; lựa chọn kiến trúc, cách học biểu diễn và cách tối ưu bằng bằng chứng thực nghiệm.

Một mô hình có độ chính xác cao trên tập dữ liệu thử nghiệm chưa chắc giải quyết được nhu cầu thực tế. Sản phẩm học sâu chỉ có ích khi **bài toán được xác định đúng, dữ liệu phản ánh môi trường sử dụng, phép đánh giá đo đúng rủi ro và hệ thống triển khai tiếp tục hoạt động ổn định**. Vì vậy, xây dựng mạng nơ-ron là một chu trình kỹ thuật liên tục, không kết thúc khi vòng huấn luyện chạy xong.

Sau bài này, người học có thể:

1. Chuyển yêu cầu nghiệp vụ thành đầu vào, đầu ra, mục tiêu đo lường và ràng buộc vận hành của một hệ thống học sâu.
2. Thiết kế luồng dữ liệu, tách tập huấn luyện/xác thực/kiểm thử và nhận diện rò rỉ dữ liệu.
3. Chọn mô hình đối chứng, họ kiến trúc và quy trình huấn luyện phù hợp với từng loại dữ liệu.
4. Đọc kết quả thực nghiệm, phát hiện sai lầm trong đánh giá và ra quyết định có nên triển khai hay chưa.
5. Mô tả quy trình đưa mô hình vào sử dụng, giám sát, xử lý suy giảm và cải tiến phiên bản.

## 1. Toàn cảnh chu trình

~~~mermaid
flowchart TD
    A["Xác định bài toán<br/>và tiêu chí thành công"] --> B["Thu thập, kiểm định,<br/>gán nhãn dữ liệu"]
    B --> C["Khám phá dữ liệu<br/>và chia tập"]
    C --> D["Baseline, kiến trúc<br/>và thiết kế thí nghiệm"]
    D --> E["Huấn luyện<br/>và điều chỉnh"]
    E --> F["Đánh giá độc lập<br/>và phân tích lỗi"]
    F --> G{"Đạt tiêu chí<br/>và an toàn vận hành?"}
    G -- "Chưa" --> H["Điều tra nguyên nhân:<br/>dữ liệu, nhãn, mô hình, ngưỡng"]
    H --> B
    G -- "Đạt" --> I["Đóng gói, thử nghiệm<br/>và triển khai"]
    I --> J["Giám sát chất lượng,<br/>độ trễ, chi phí, thay đổi dữ liệu"]
    J --> K{"Có suy giảm<br/>hoặc nhu cầu mới?"}
    K -- "Có" --> A
    K -- "Chưa" --> J
~~~

Sơ đồ mô tả luồng chính; trong thực tế các bước có thể lặp. Chẳng hạn, khi quan sát lỗi trên ảnh chụp thiếu sáng, nhóm có thể quay lại thu thập dữ liệu và gán nhãn trước khi thử kiến trúc lớn hơn.

| Giai đoạn | Câu hỏi phải trả lời | Sản phẩm bàn giao có thể kiểm tra |
|---|---|---|
| Xác định bài toán | Dự đoán điều gì, cho ai, vào lúc nào, sai theo cách nào thì tốn kém? | Đặc tả bài toán và chỉ số chấp nhận |
| Dữ liệu | Mẫu đến từ đâu, ai gán nhãn, có đại diện cho thực tế không? | Phiên bản dữ liệu, quy tắc gán nhãn, báo cáo chất lượng |
| Chuẩn bị và chia tập | Có trùng lặp, rò rỉ hay lệch phân phối giữa các tập không? | Danh sách ID theo tập, bộ biến đổi dữ liệu được cố định |
| Thiết kế thí nghiệm | Mô hình đơn giản nào là mốc so sánh? Thử nghiệm đang kiểm chứng giả thuyết gì? | Baseline, cấu hình, kế hoạch thí nghiệm |
| Huấn luyện | Tối ưu như thế nào, dựa vào tập nào để chọn phiên bản? | Checkpoint, lịch sử loss/metric, nhật ký thí nghiệm |
| Đánh giá | Có đạt yêu cầu trên dữ liệu chưa thấy? Sai ở nhóm mẫu nào? | Báo cáo kiểm thử và phân tích lỗi |
| Triển khai | Chạy với dữ liệu thật ra sao, khi gặp lỗi thì xử lý thế nào? | Gói suy luận, hợp đồng API, kế hoạch triển khai và quay lui |
| Giám sát | Đầu vào, hành vi dự đoán và chất lượng có thay đổi theo thời gian không? | Dashboard, ngưỡng cảnh báo, quy trình cải tiến |

Trong suốt bài, ta dùng **một ví dụ xuyên suốt**: nhà máy muốn phát hiện sản phẩm lỗi qua ảnh camera ở cuối dây chuyền. Các con số là giả định minh họa, không phải benchmark hoặc tiêu chuẩn áp dụng cho mọi nhà máy.

## 2. Xác định bài toán trước khi chọn mạng nơ-ron

### 2.1. Dịch nhu cầu thành một phát biểu có thể kiểm chứng

Yêu cầu mơ hồ: “Dùng AI để giảm sản phẩm lỗi lọt khỏi dây chuyền.”

Phát biểu kỹ thuật cụ thể hơn:

- **Đơn vị dự đoán:** Một sản phẩm đi qua trạm chụp; có thể có nhiều ảnh từ các góc chụp.
- **Đầu vào:** Ảnh RGB từ camera cố định, kèm thông tin phiên bản camera/trạm chụp nếu được phép và hữu ích.
- **Đầu ra:** Điểm nghi ngờ lỗi trong khoảng 0–1 và quyết định “kiểm tra thủ công” hoặc “cho qua”.
- **Nhãn đích:** Có lỗi thực sự hay không theo tiêu chuẩn kiểm định tại thời điểm chụp; nhãn do người kiểm định xác nhận theo quy trình nhất quán.
- **Điểm quyết định:** Ngay sau khi ảnh được chụp, trước khi sản phẩm rời trạm phân loại.
- **Mức chi phí của lỗi:** Bỏ sót sản phẩm hỏng (false negative, FN) thường nghiêm trọng hơn kiểm tra nhầm sản phẩm tốt (false positive, FP).
- **Giới hạn vận hành:** Ví dụ 95% yêu cầu phải trả kết quả trong 100 ms trên phần cứng dự kiến (độ trễ p95), có cơ chế chuyển sang kiểm tra thủ công khi dịch vụ không sẵn sàng.

Để biến “tốt” thành “đạt”, nhóm có thể đặt **mục tiêu thí điểm**: recall của lớp lỗi ít nhất 90%, precision ít nhất 70%, độ trễ p95 không quá 100 ms và tỷ lệ yêu cầu xử lý thành công ít nhất 99,9%. Đây là các ngưỡng minh họa cần được bên vận hành thống nhất; chúng phải được kiểm tra trên cả chất lượng dự đoán lẫn hệ thống chạy thật.

**Phân biệt đầu ra mô hình và hành động nghiệp vụ:** điểm dự đoán (score) không tự động đồng nghĩa với xác suất đã hiệu chuẩn; ngưỡng chuyển từ score sang hành động phải chọn từ dữ liệu xác thực và chi phí sai sót, không mặc định 0,5 là tối ưu.

### 2.2. Nhận dạng loại nhiệm vụ và cấu trúc dữ liệu

| Dữ liệu | Ví dụ bài toán | Đơn vị, nhãn, phép đánh giá cần làm rõ | Hướng mô hình ứng viên |
|---|---|---|---|
| Ảnh | Phân loại sản phẩm lỗi; khoanh vùng vết nứt | Nhãn cấp ảnh hay hộp/maske theo pixel; recall, precision, IoU | CNN, Vision Transformer, bộ phát hiện/phân đoạn |
| Âm thanh | Phát hiện tiếng máy bất thường; nhận dạng lời nói | Đoạn âm có độ dài bao nhiêu; lỗi phát hiện sự kiện hay lỗi phiên âm; F1/WER | CNN trên phổ, Conformer, Transformer |
| Văn bản | Phân loại ý định; trích xuất thực thể | Nhãn câu, token hoặc chuỗi; macro-F1, span-F1 | Transformer encoder, mô hình ngôn ngữ tinh chỉnh |
| Chuỗi thời gian | Cảnh báo hỏng thiết bị trong 24 giờ tới | Cửa sổ quan sát, thời điểm dự báo, khoảng nhìn trước; PR-AUC, độ trễ cảnh báo | TCN, RNN, Transformer thời gian |
| Đồ thị | Dự báo liên kết gian lận; phân loại nút | Định nghĩa nút/cạnh, thời điểm tồn tại cạnh, chia tập theo thời gian; AP/AUC | GNN, GraphSAGE, GAT |

Không có “kiến trúc tốt nhất cho mọi tình huống”. Việc chọn CNN, Transformer, GNN hay một mô hình gọn hơn tùy thuộc cấu trúc đầu vào, lượng dữ liệu, chi phí gán nhãn, phần cứng và mức kiểm chứng cần thiết.

### 2.3. Xác lập phạm vi và tiêu chí trước khi thử nghiệm

Ở ví dụ nhà máy, mô hình chỉ nhận diện **các loại lỗi đã có định nghĩa và nhãn** trong phạm vi các dây chuyền được đưa vào dữ liệu. Không nên suy ra khả năng phát hiện mọi lỗi chưa từng gặp. Một biểu mẫu đặc tả nên ghi: tập người sử dụng, trường hợp nằm ngoài phạm vi, chi phí FP/FN, mục tiêu định lượng, yêu cầu bảo mật dữ liệu, thời gian phản hồi, ngân sách suy luận và phương án khi mô hình không chắc chắn.

Nếu không thể thu được nhãn đủ tin cậy hoặc không thể triển khai hành động sau dự đoán, hãy giải quyết hai vướng mắc đó trước khi đầu tư huấn luyện mạng lớn.

## 3. Thiết kế dữ liệu và phép chia tập không rò rỉ

### 3.1. Thu thập và quản lý nhãn

Giả sử có **20.000 ảnh** sản phẩm đã được kiểm tra, khoảng **5% ảnh mang nhãn lỗi**. Cần lưu ít nhất: ID sản phẩm, ID ảnh, thiết bị/camera, thời điểm chụp, nhãn, phiên bản hướng dẫn gán nhãn và nguồn xác nhận. Khi có nhiều ảnh cho cùng một sản phẩm, ID sản phẩm giúp ngăn cùng đối tượng xuất hiện ở cả tập huấn luyện và tập kiểm thử.

Quy tắc gán nhãn phải trả lời các tình huống khó: vết trầy chấp nhận được có tính là lỗi không; ảnh nhòe hoặc sản phẩm bị che một phần được bỏ qua hay đưa vào nhóm “không đủ dữ liệu”; khi hai kiểm định viên bất đồng thì ai phân xử. Có thể kiểm tra độ nhất quán nhãn trên một mẫu được gán độc lập; các trường hợp bất đồng là nguồn cải thiện định nghĩa nhãn.

Rà soát dữ liệu trước huấn luyện:

- **Độ phủ:** Đủ ca sáng/tối, nhiều lô sản xuất, máy chụp, thời điểm, chủng loại sản phẩm và dạng lỗi quan trọng chưa?
- **Chất lượng:** Ảnh hỏng, nhòe, sai định dạng, trùng lặp gần như giống hệt, nhãn thiếu hoặc mâu thuẫn?
- **Tính đại diện:** Mẫu được lấy từ tình huống sẽ triển khai hay chỉ từ một phòng thử nghiệm thuận lợi?
- **Nguồn gốc và quyền sử dụng:** Có quyền dùng, lưu, chia sẻ và xử lý dữ liệu theo chính sách hiện hành không?
- **Thiên lệch:** Một máy ảnh hoặc một dây chuyền có vô tình trở thành dấu hiệu thay thế cho nhãn lỗi không?

### 3.2. Tách train, validation và test

Ví dụ chia **70% / 15% / 15% theo sản phẩm** từ 20.000 ảnh: khoảng 14.000 ảnh huấn luyện, 3.000 ảnh xác thực và 3.000 ảnh kiểm thử. Số lượng ảnh có thể lệch đôi chút khi bắt buộc giữ cùng một sản phẩm trong đúng một tập. Cố gắng duy trì tỷ lệ lớp phù hợp **sau khi** áp dụng ràng buộc nhóm, nhưng ưu tiên chống rò rỉ hơn đạt số đếm tuyệt đối.

| Tập | Được dùng để làm gì? | Điều không được làm |
|---|---|---|
| **Train** | Học trọng số, tính tham số chuẩn hóa, tạo mẫu tăng cường, ước tính trọng số lớp | Học từ dữ liệu của validation/test |
| **Validation** | Chọn kiến trúc, siêu tham số, thời điểm dừng, ngưỡng quyết định và mô hình được giữ lại | Cập nhật gradient trực tiếp trên mẫu validation |
| **Test** | Đánh giá cuối cùng một quy trình đã khóa; báo cáo khả năng khái quát | Thử lặp ngưỡng/kiến trúc trên test cho đến khi đạt |

**Rò rỉ dữ liệu (data leakage)** là việc dùng thông tin không sẵn có tại thời điểm suy luận, hoặc để thông tin từ tập đánh giá ảnh hưởng đến huấn luyện/chọn mô hình. Ví dụ: ảnh gần trùng nhau của một sản phẩm lọt vào train và test; dùng số liệu kiểm định phát sinh **sau** lúc ra quyết định làm đặc trưng; chuẩn hóa theo trung bình và phương sai của toàn bộ tập trước khi chia. Một phép kiểm thử có thể đạt điểm rất cao trong cả ba trường hợp nhưng không dự báo đúng hiệu quả triển khai.

Với chuỗi thời gian, thường phải chia theo **trục thời gian** thay vì xáo trộn ngẫu nhiên và bảo đảm không dùng thông tin của tương lai. Với dữ liệu người dùng/bệnh nhân/thiết bị, chia theo **nhóm thực thể** để tránh trùng một cá thể qua nhiều tập. Với đồ thị, xác định rõ cạnh và đặc trưng nào thực sự tồn tại tại thời điểm dự đoán; việc chia ngẫu nhiên các cạnh có thể làm lộ cấu trúc tương lai. Với văn bản, cần kiểm tra các câu gần trùng, tài liệu cùng nguồn và nhãn tạo ra từ những trường mà mô hình không được phép nhìn thấy.

Nếu sản phẩm sẽ hoạt động trên camera mới hoặc nhà máy khác, nên dành một **tập ngoại miền (external/shifted test)** để kiểm tra khả năng chuyển miền. Báo cáo rõ tập này khác phân phối huấn luyện ở đâu.

### 3.3. Tiền xử lý và tăng cường dữ liệu

Luồng xử lý ảnh có thể gồm: kiểm tra định dạng → đổi kích thước → chuẩn hóa theo thông số của tập train hoặc đúng cấu hình của mô hình tiền huấn luyện → đưa vào mạng. Phép tăng cường (xoay, thay đổi sáng/tối, crop, nhiễu) chỉ dùng trên train và phải giữ nguyên ý nghĩa nhãn: một phép crop làm mất vết lỗi nhưng vẫn giữ nhãn “lỗi” sẽ tạo tín hiệu học sai.

Lưu **phiên bản** bộ xử lý cùng trọng số mạng. Không được dùng công thức chuẩn hóa khác trong dịch vụ suy luận. Tương tự, với văn bản cần cố định tokenizer và độ dài cắt; với âm thanh cần cố định tần số lấy mẫu/cửa sổ phổ; với chuỗi thời gian phải cố định cửa sổ quan sát và cách xử lý dữ liệu thiếu; với đồ thị phải cố định cách sinh nút, cạnh và đặc trưng.

## 4. Xây baseline và chọn kiến trúc có căn cứ

### 4.1. Baseline là điều kiện để biết học sâu có mang lại giá trị

Với tỷ lệ lỗi 5%, quy tắc **“luôn dự đoán không lỗi”** đạt accuracy xấp xỉ **95%**, nhưng recall cho sản phẩm lỗi bằng **0%**. Vì thế, chỉ số accuracy rất dễ đánh lừa khi phân loại mất cân bằng. Các đối chứng nên gồm:

1. Một quy tắc nghiệp vụ đang được vận hành hoặc cách làm thủ công.
2. Một baseline đơn giản và tái lập được, chẳng hạn đặc trưng ảnh + logistic regression, hoặc mô hình CNN nhỏ.
3. Một mô hình học sâu hợp lý, chẳng hạn **ResNet-18 tiền huấn luyện** rồi tinh chỉnh trên ảnh nhà máy.

Chỉ tăng độ phức tạp nếu mô hình mới đem lại lợi ích đáng kể trên chỉ số nghiệp vụ hoặc đạt cùng chất lượng với chi phí tốt hơn.

### 4.2. Chọn cách học biểu diễn

Trong học sâu, mạng biến đổi dữ liệu thô thành **biểu diễn (representation)** hữu ích cho nhiệm vụ. Các tầng đầu của CNN thường học họa tiết/cạnh; tầng sâu kết hợp chúng thành cấu trúc phức tạp hơn. Transformer học quan hệ qua cơ chế attention; GNN tổng hợp thông tin từ nút và lân cận trên đồ thị. Biểu diễn tốt phải giữ tín hiệu liên quan đến nhãn, đồng thời đủ ổn định trước nhiễu không liên quan.

Các chiến lược phổ biến:

| Chiến lược | Khi nào phù hợp? | Điểm cần kiểm chứng |
|---|---|---|
| Huấn luyện từ đầu | Có nhiều nhãn, miền dữ liệu đặc thù hoặc kiến trúc rất gọn | Có đủ mẫu để tránh overfit không? |
| Transfer learning: đóng băng backbone | Ít dữ liệu gán nhãn, cần baseline nhanh | Biểu diễn tiền huấn luyện có phù hợp miền mới không? |
| Fine-tuning một phần/toàn bộ backbone | Dữ liệu và tài nguyên đủ để thích nghi sâu | Có cải thiện test độc lập và chi phí suy luận tương xứng không? |
| Self-supervised pretraining | Có nhiều dữ liệu chưa nhãn, ít nhãn chất lượng | Biểu diễn tiền huấn luyện có giúp downstream task không? |
| Distillation/quantization | Cần chạy trên edge hoặc giảm độ trễ/bộ nhớ | Suy giảm chất lượng ở lớp hiếm và nhóm khó đến mức nào? |

Ví dụ kiểm chứng một giả thuyết: “Tinh chỉnh toàn bộ ResNet-18 tăng recall lớp lỗi so với chỉ huấn luyện lớp cuối”. Giữ nguyên phiên bản dữ liệu, cách chia, phép tiền xử lý, tiêu chí chọn checkpoint và ngưỡng đánh giá; thay **một yếu tố chính** giữa hai lần chạy. Nếu thay đồng thời kiến trúc, dữ liệu, learning rate và ngưỡng, rất khó biết đâu là nguyên nhân cải thiện.

## 5. Thiết kế vòng huấn luyện có thể tái lập

### 5.1. Thành phần của một lần chạy

Với bài toán phân loại nhị phân:

- Mô hình nhận ảnh \(x\), xuất ra một **logit** \(z=f_\theta(x)\). Điểm sau sigmoid là \(p=\sigma(z)=1/(1+e^{-z})\).
- Nhãn \(y\in\{0,1\}\); với lỗi BCE, loss trung bình trên minibatch là \(\mathcal{L}=-\frac1N\sum_{i=1}^{N}[y_i\log p_i+(1-y_i)\log(1-p_i)]\).
- Optimizer, chẳng hạn AdamW, cập nhật tham số \(\theta\) từ gradient của loss. Learning rate quyết định độ lớn bước cập nhật; weight decay có thể giúp điều chuẩn.
- Một **epoch** là một lượt qua tập train, một **batch** là nhóm mẫu dùng cho một bước tính gradient. Sau mỗi epoch, đánh giá trên validation mà không cập nhật tham số.

Với lớp lỗi hiếm, có thể thử class weighting, focal loss hoặc lấy mẫu có kiểm soát. Trọng số lớp phải ước tính từ **train**, và cần kiểm tra tác động lên precision, recall, hiệu chuẩn điểm số và mức độ báo động giả. Không mặc nhiên dùng đồng thời nhiều cách cân bằng vì chúng có thể đẩy mô hình quá thiên về lớp hiếm.

### 5.2. Ví dụ khung huấn luyện PyTorch

Đoạn sau giả định đã có **train_loader** và **val_loader** từ phép chia theo ID sản phẩm, mỗi batch trả về tensor ảnh có kích thước phù hợp với ResNet-18 và nhãn nhị phân 0/1. Bộ tiền xử lý phải được cấu hình nhất quán với trọng số tiền huấn luyện, được lưu riêng cùng phiên bản mô hình. Đây là **khung minh họa vòng train/validation**; phần tải và kiểm định dữ liệu cần triển khai cho hệ thống cụ thể.

~~~python
import copy
import torch
from torch import nn
from torchvision.models import resnet18, ResNet18_Weights

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.manual_seed(42)  # Ghi cả seed, phiên bản thư viện và cấu hình chạy.

model = resnet18(weights=ResNet18_Weights.DEFAULT)
model.fc = nn.Linear(model.fc.in_features, 1)  # 1 logit / ảnh
model = model.to(device)

criterion = nn.BCEWithLogitsLoss()
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-4, weight_decay=1e-4
)

def run_epoch(loader, training):
    model.train(mode=training)
    total_loss = 0.0
    total_items = 0

    with torch.set_grad_enabled(training):
        for images, labels in loader:
            images = images.to(device)
            labels = labels.to(device).float().reshape(-1)
            logits = model(images).reshape(-1)
            loss = criterion(logits, labels)

            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()

            batch_size = labels.numel()
            total_loss += loss.item() * batch_size
            total_items += batch_size

    return total_loss / max(total_items, 1)

best_val_loss = float("inf")
best_state = copy.deepcopy(model.state_dict())
epochs_without_improvement = 0
patience = 5

for epoch in range(30):
    train_loss = run_epoch(train_loader, training=True)
    val_loss = run_epoch(val_loader, training=False)
    print(epoch + 1, train_loss, val_loss)

    if val_loss < best_val_loss:
        best_val_loss = val_loss
        best_state = copy.deepcopy(model.state_dict())
        epochs_without_improvement = 0
    else:
        epochs_without_improvement += 1
        if epochs_without_improvement >= patience:
            break

model.load_state_dict(best_state)
# Tiếp theo: chọn ngưỡng trên validation, khóa cấu hình,
# rồi mới đánh giá một lần trên tập test độc lập.
~~~

Code minh họa nguyên tắc quan trọng: chuyển sang chế độ train/eval phù hợp (đặc biệt với dropout/batch normalization), tắt gradient khi xác thực, lưu **checkpoint tốt nhất theo validation** thay vì tự động lấy epoch cuối. Early stopping giúp tránh tiếp tục huấn luyện sau khi validation không cải thiện; tuy nhiên, chọn theo loss không bảo đảm tối ưu mục tiêu recall hay chi phí, nên bước chọn ngưỡng và đánh giá nghiệp vụ vẫn bắt buộc.

**Khả năng tái lập:** nên ghi commit mã nguồn, phiên bản dữ liệu/split, thông số tiền xử lý, trọng số khởi tạo, seed, phiên bản thư viện, phần cứng, optimizer, lịch learning rate, batch size, số epoch, checkpoint và kết quả theo lần chạy. Seed không bảo đảm mọi phép toán GPU đều hoàn toàn xác định; nếu cần tái lập chặt, phải cấu hình các thuật toán deterministic khả dụng và ghi rõ giới hạn.

### 5.3. Đọc đường cong học

| Quan sát | Khả năng cần kiểm tra | Hướng xử lý có kiểm soát |
|---|---|---|
| Train loss và val loss đều cao | Underfitting, đặc trưng không đủ, nhãn nhiễu, learning rate không phù hợp | Kiểm tra pipeline/nhãn, tăng năng lực vừa phải, điều chỉnh optimizer |
| Train loss giảm nhưng val loss tăng | Overfitting, phân phối validation khác train | Early stopping, điều chuẩn, tăng dữ liệu hợp lệ, phân tích khác biệt phân phối |
| Val loss dao động rất mạnh | Tập validation nhỏ, learning rate quá lớn, lỗi pipeline | Kiểm tra số mẫu, độ ổn định các lần chạy và thiết lập đánh giá |
| Metric tổng tốt nhưng lỗi trên một camera | Học dấu hiệu phụ của thiết bị, thiếu dữ liệu đa dạng | Phân tích theo camera, bổ sung dữ liệu và kiểm thử ngoại miền |

Không nên coi mỗi thử nghiệm thất bại là lý do tăng độ sâu mạng. Sai lệch nhãn, mục tiêu sai hoặc leakage thường cần sửa **dữ liệu và quy trình** trước.

## 6. Đánh giá mô hình: từ confusion matrix đến chi phí nghiệp vụ

### 6.1. Chốt ngưỡng trên validation

Một classifier xuất score; quy tắc suy luận có thể là “dự đoán lỗi nếu score \(\ge t\)”. Khi giảm ngưỡng \(t\), thường phát hiện được nhiều ca lỗi hơn nhưng cũng tăng báo động giả. Chọn ngưỡng trên **validation**, dựa vào quan hệ precision–recall và giới hạn của hệ thống. Nếu dùng hiệu chuẩn xác suất (calibration), bộ hiệu chuẩn cũng được học trên dữ liệu phù hợp, tách biệt với test.

Với tập mất cân bằng, cần ưu tiên **precision, recall, F1, PR-AUC** và báo cáo cách tính; ROC-AUC vẫn hữu ích nhưng không tự phản ánh số báo động giả khi lớp dương rất hiếm. Nếu hành động gây hậu quả khác nhau ở các nhóm sản phẩm, phân tích metric theo nhóm. Nếu có dự đoán với độ tin cậy thấp hoặc ngoài miền, thiết kế hướng xử lý riêng.

### 6.2. Ví dụ đọc kết quả

Giả sử sau khi **khóa** mô hình và ngưỡng, tập **test gồm 3.000 ảnh**, trong đó 150 ảnh thực sự lỗi và 2.850 ảnh đạt chuẩn. Kết quả giả định:

| Nhãn thực tế / Dự đoán | Dự đoán lỗi | Dự đoán đạt |
|---|---:|---:|
| **Thực sự lỗi** | TP = 120 | FN = 30 |
| **Thực sự đạt** | FP = 90 | TN = 2.760 |

Các chỉ số:

\[
\begin{aligned}
\mathrm{Precision} &= \frac{TP}{TP+FP} = \frac{120}{210} \approx 57{,}1\%,\\
\mathrm{Recall} &= \frac{TP}{TP+FN} = \frac{120}{150} = 80\%,\\
\mathrm{F1} &= \frac{2TP}{2TP+FP+FN} = \frac{240}{360} \approx 66{,}7\%,\\
\mathrm{Accuracy} &= \frac{TP+TN}{3000} = \frac{2880}{3000}=96\%,\\
\mathrm{Specificity} &= \frac{TN}{TN+FP}=\frac{2760}{2850}\approx96{,}8\%.
\end{aligned}
\]

Accuracy **96%** cao hơn baseline luôn dự đoán đạt (**95%**) nhưng **không đạt** mục tiêu thí điểm đã đặt: recall 80% thấp hơn 90%, precision 57,1% thấp hơn 70%. Kết luận kỹ thuật phải là **chưa đạt điều kiện triển khai tự động theo tiêu chí đã thống nhất**, kể cả khi accuracy nghe có vẻ ấn tượng. Cần xem xét dữ liệu, ngưỡng, mô hình và khả năng vận hành, chứ không chọn ngưỡng khác dựa trên chính tập test này.

Nếu một FN gây tổn thất minh họa 100 đơn vị chi phí và một FP là 5 đơn vị, chi phí lỗi trên tập test là:

\[
30\times100+90\times5=3\,450\ \text{đơn vị}.
\]

Chi phí này giúp diễn giải mức độ ảnh hưởng, nhưng không thay thế việc đo số mẫu kiểm tra thủ công, năng lực xử lý của dây chuyền và chi phí triển khai. Nếu có nhiều ngưỡng thỏa điều kiện nghiệp vụ trên validation, có thể chọn ngưỡng có chi phí dự kiến thấp nhất, sau đó xác nhận **một lần** trên test.

### 6.3. Phân tích lỗi có cấu trúc

Không chỉ xem một con số gộp. Cần kiểm tra:

- **False negative:** Lỗi dạng nào bị bỏ sót? Có tập trung ở ảnh tối, vết nứt nhỏ, sản phẩm mới hay camera cụ thể?
- **False positive:** Bóng phản chiếu, chữ in hợp lệ hoặc nền ảnh nào khiến mạng báo lỗi nhầm?
- **Theo lát cắt dữ liệu:** Tính metric theo lô sản xuất, ca làm, camera, nhóm sản phẩm, độ sáng và thời gian (khi có đủ mẫu).
- **Theo mức tin cậy:** Score có được hiệu chuẩn hay quá tự tin ở mẫu ngoài phân phối?
- **Theo tính ổn định:** Nhiều seed/lần huấn luyện có chênh lệch lớn không? Số mẫu test có đủ để suy ra metric đáng tin cậy không?

Có thể dùng khoảng tin cậy (ví dụ bootstrap phù hợp với đơn vị nhóm) để diễn tả độ bất định. Tránh diễn giải các nhóm có vài mẫu như bằng chứng kết luận. Duy trì tập kiểm thử ngoại miền và phân tích lỗi theo bối cảnh triển khai là cách kiểm tra khả năng khái quát tốt hơn việc chỉ báo cáo một điểm số.

### 6.4. Tài liệu hóa và quyết định qua cổng chất lượng

Một báo cáo đánh giá tối thiểu nên chứa: phiên bản mô hình, phiên bản dữ liệu, quy tắc split, phân phối nhãn, metric/định nghĩa metric, ngưỡng và nguồn chọn ngưỡng, confusion matrix, kết quả theo lát cắt, giới hạn dữ liệu, hiệu năng suy luận trên phần cứng đích, đánh giá rủi ro và người chịu trách nhiệm phê duyệt. Kết quả “không đạt” cũng là dữ liệu học được; cần lưu để tránh lặp thí nghiệm vô ích.

## 7. Triển khai là một hệ thống phần mềm, không chỉ là tệp trọng số

### 7.1. Đóng gói đúng những gì đã được đánh giá

Một gói suy luận cần gồm:

1. **Checkpoint đã chọn**, phiên bản kiến trúc, dependency và cấu hình phần cứng cần thiết.
2. **Pipeline tiền xử lý** giống validation/test: định dạng dữ liệu, thay đổi kích thước, chuẩn hóa, tokenizer hoặc phép tạo đặc trưng tùy loại dữ liệu.
3. **Bước hậu xử lý:** chuyển logit thành score, ngưỡng đã khóa, quy tắc phân loại, kiểm tra đầu vào ngoài phạm vi.
4. **Hợp đồng dữ liệu:** tên trường, kiểu, dải giá trị, đơn vị, cách xử lý mẫu sai định dạng và mã lỗi.
5. **Khả năng quan sát:** version, thời gian xử lý, quyết định, cảnh báo lỗi; hạn chế lưu dữ liệu nhạy cảm và kiểm soát thời hạn lưu.

~~~mermaid
flowchart LR
    A["Ảnh đầu vào"] --> B["Kiểm tra định dạng<br/>và chất lượng"]
    B --> C["Tiền xử lý<br/>đã đóng phiên bản"]
    C --> D["Mạng nơ-ron<br/>phiên bản v1"]
    D --> E["Score + ngưỡng<br/>đã chọn trên validation"]
    E --> F["Quyết định:<br/>kiểm tra thủ công / cho qua"]
    F --> G["Ghi log có kiểm soát<br/>và phản hồi nhãn"]
    B --> H["Ảnh không hợp lệ:<br/>xử lý dự phòng"]
~~~

Để tránh lệch giữa môi trường nghiên cứu và sản xuất, cần kiểm thử tính tương đương đầu ra giữa pipeline offline và pipeline online trên cùng mẫu chuẩn, cho phép sai số số học đã xác định nếu có tối ưu phần cứng.

### 7.2. Chọn cách phục vụ mô hình theo ràng buộc

| Phương án | Lợi ích | Giới hạn cần đo |
|---|---|---|
| Suy luận theo lô (batch) | Tận dụng phần cứng, phù hợp dữ liệu xử lý theo kỳ | Không phù hợp nếu cần quyết định tức thời |
| API thời gian thực | Dễ tích hợp, cập nhật mô hình tập trung | Phụ thuộc mạng, tải đồng thời, độ trễ p95/p99 |
| Edge/trên máy tại trạm | Độ trễ thấp, có thể hoạt động khi mất mạng | Bộ nhớ, công suất, quản lý bản cập nhật và nhiệt |

Trong ví dụ dây chuyền, đo **p50/p95/p99 latency, throughput, tỷ lệ lỗi, sử dụng RAM/VRAM, tài nguyên CPU/GPU, chi phí trên mỗi 1.000 dự đoán**, tại tải bình thường và tải cực đại. Độ trễ phải tính theo đường đi thực từ lúc nhận ảnh đến khi có quyết định, bao gồm tiền/hậu xử lý. Tăng throughput bằng batch có thể làm tăng thời gian chờ của một sản phẩm; phải đánh giá theo yêu cầu thực tế.

### 7.3. Phát hành có kiểm soát và quay lui

Một quy trình thận trọng:

1. Kiểm thử offline, tích hợp và chịu tải với phiên bản mô hình đã khóa.
2. **Shadow mode:** chạy mô hình mới trên dữ liệu thật nhưng chưa điều khiển dây chuyền; so sánh dự đoán/độ trễ và thu nhãn khi có thể.
3. **Canary hoặc giới hạn tỷ lệ traffic:** chỉ cho một phần nhỏ trường hợp sử dụng phiên bản mới, có giám sát và tiêu chí dừng rõ ràng.
4. Mở rộng khi đạt ngưỡng đã thống nhất, đồng thời giữ bản trước để **rollback** nhanh nếu độ trễ, lỗi hệ thống hoặc chất lượng vượt ngưỡng.

Khi dịch vụ không sẵn sàng, đầu vào không hợp lệ hoặc score thuộc vùng cần kiểm chứng, chuyển sang quy trình dự phòng (ví dụ kiểm tra thủ công). Không âm thầm coi lỗi dịch vụ là “sản phẩm đạt”.

## 8. Giám sát sau triển khai và vòng lặp cải tiến

Trên dữ liệu mới, tỷ lệ lỗi thực tế, chất lượng camera, loại sản phẩm và thói quen vận hành có thể thay đổi. Có thể phân biệt:

- **Data drift / covariate shift:** phân phối đầu vào thay đổi, ví dụ đổi camera hoặc ánh sáng. Drift không tự động đồng nghĩa mô hình kém, nhưng là tín hiệu cần điều tra.
- **Label shift:** tỷ lệ các lớp mục tiêu thay đổi, ví dụ một lô sản phẩm có tỷ lệ lỗi cao đột biến.
- **Concept drift:** quan hệ giữa đầu vào và nhãn thay đổi, chẳng hạn xuất hiện kiểu lỗi mới hoặc quy trình kiểm định đổi tiêu chuẩn.

| Tín hiệu giám sát | Cách đo có thể thực hiện | Hành động khi vượt ngưỡng |
|---|---|---|
| Hệ thống | p95 latency, timeout, HTTP 5xx, RAM/VRAM, queue depth | Điều tra sự cố, giảm tải, quay lui hoặc chuyển dự phòng |
| Dữ liệu đầu vào | Thiếu trường, ảnh nhòe, độ sáng, kích thước, loại sản phẩm mới | Cảnh báo thu thập và kiểm tra pipeline/camera |
| Hành vi mô hình | Phân phối score, tỷ lệ báo lỗi, mức bất định theo nhóm | Soát mẫu đại diện và so sánh với baseline |
| Chất lượng có nhãn | Recall, precision, FN/FP theo cửa sổ thời gian và nhóm | Đánh giá nguyên nhân, cập nhật dữ liệu và thử nghiệm bản mới |
| Hiệu quả nghiệp vụ | Lỗi lọt, khối lượng kiểm tra thủ công, thời gian dừng dây chuyền | Rà soát tiêu chí chấp nhận với bên vận hành |

**Độ trễ nhãn là một vấn đề riêng:** nhãn đúng có thể xuất hiện sau nhiều giờ hoặc vài ngày. Trong thời gian chưa có nhãn, chỉ số dựa vào score và drift là tín hiệu gián tiếp; không được gọi đó là “recall thật”. Thiết kế kênh lấy mẫu để nhân viên kiểm tra và ghi nhận nhãn, kể cả mẫu mà mạng đã cho qua, nếu không sẽ có **feedback loop** làm tập dữ liệu mới chỉ chứa các ca mô hình đã cảnh báo.

Không huấn luyện lại tự động chỉ vì một chỉ số drift tăng. Quy trình hợp lý là: kiểm tra nguyên nhân → thu mẫu và nhãn đáng tin → cập nhật/sửa dữ liệu → huấn luyện và so sánh với bản hiện tại → đánh giá trên tập kiểm thử phù hợp → phát hành có kiểm soát. Lưu nguồn gốc dữ liệu và phiên bản mô hình để truy vết khi xảy ra lỗi.

## 9. Thực nghiệm có ý nghĩa: so sánh mô hình theo nhiều mục tiêu

Trong AI_DEEP_LEARNING, so sánh “kiến trúc nào tốt hơn” chỉ có giá trị khi thống nhất mục tiêu, cách chia dữ liệu, quy trình đo và chi phí tài nguyên. Ví dụ dưới đây là **bảng thí nghiệm minh họa**, không phải kết quả đo thực tế:

| Ứng viên | Recall lỗi trên validation | Precision lỗi trên validation | p95 suy luận (giả định) | Nhận xét |
|---|---:|---:|---:|---|
| Quy tắc luôn “đạt” | 0% | Không xác định vì không dự đoán dương | 1 ms | Accuracy cao trên lớp chiếm đa số nhưng vô dụng để phát hiện lỗi |
| CNN nhỏ, huấn luyện từ đầu | 75% | 60% | 18 ms | Nhẹ, cần xem lỗi do thiếu dữ liệu hay thiếu năng lực |
| ResNet-18, đóng băng backbone | 84% | 69% | 25 ms | Cải thiện nhờ học biểu diễn có sẵn |
| ResNet-18, fine-tuning | 91% | 73% | 27 ms | Đạt hai ngưỡng chất lượng ví dụ trên validation |
| Transformer thị giác nhỏ | 92% | 71% | 60 ms | Có thể tăng recall nhưng cần cân nhắc độ trễ và độ ổn định |

**Không được kết luận ResNet-18 fine-tuning chắc chắn tốt nhất từ bảng ví dụ.** Sau khi so sánh trên validation, nhóm phải khóa cấu hình, chạy trên test độc lập, đo lại p95 trên đúng phần cứng và tải mục tiêu, đánh giá theo camera/lô/ca, rồi mới quyết định. Điểm test minh họa ở mục 6 là của một ứng viên tại một ngưỡng cụ thể, không được gán ngầm cho bất kỳ hàng nào ở bảng validation này.

Khi báo cáo thí nghiệm, nên phân biệt:

- **Thay kiến trúc:** CNN, Transformer hay GNN có phù hợp cấu trúc dữ liệu và ràng buộc hệ thống?
- **Thay biểu diễn:** từ đầu, tiền huấn luyện, fine-tuning hoặc tự giám sát có giúp chất lượng khi số nhãn hạn chế?
- **Thay cách tối ưu:** learning rate, optimizer, batch size, scheduler, regularization, augmentation hay loss có giúp hội tụ/khái quát?
- **Thay quyết định nghiệp vụ:** ngưỡng score và quy trình xử lý ca không chắc chắn ảnh hưởng thế nào tới recall, precision và chi phí?

Mỗi kết luận nên gắn với cấu hình đã cố định, số lần chạy, khoảng dao động và giới hạn đã biết. Một cải thiện nhỏ chỉ trong một seed hoặc trên một tập nhỏ chưa đủ để khẳng định ưu thế kiến trúc.

## 10. Tình huống tổng hợp: nên làm gì khi mô hình chưa đạt?

Từ kết quả test ở mục 6, nhóm biết: 30 ca lỗi bị bỏ sót, 90 ca báo động nhầm; mục tiêu recall 90% và precision 70% đều chưa đạt.

**Bước 1 — Kiểm chứng đánh giá.** Xác nhận ảnh test độc lập theo ID sản phẩm, tiền xử lý nhất quán, nhãn được rà soát và ngưỡng đã chọn trước khi nhìn test. Nếu có leakage hoặc lỗi nhãn, kết quả trước đó không còn là bằng chứng tin cậy.

**Bước 2 — Phân nhóm FN/FP.** Giả sử phần lớn FN xảy ra trên ảnh ánh sáng yếu và lỗi kích thước rất nhỏ. Đây là giả thuyết cần xác minh bằng số liệu theo lát cắt, không phải kết luận dựa vào vài ảnh điển hình.

**Bước 3 — Ưu tiên phương án có thể thử.** Cân nhắc cải thiện chất lượng ảnh/camera, bổ sung dữ liệu các ca khó, sửa hướng dẫn gán nhãn, phép tăng cường hợp lệ, học biểu diễn tiền huấn luyện hoặc hàm mất mát có trọng số. Lập thí nghiệm thay một yếu tố chính và đo lại trên validation.

**Bước 4 — Đo trade-off.** Nếu giảm ngưỡng làm recall đạt 91% nhưng precision chỉ còn 45%, phương án này vẫn không đạt cả hai điều kiện thí điểm. Cần xét năng lực kiểm tra thủ công và khả năng cải thiện chất lượng dữ liệu/mô hình. Không điều chỉnh ngưỡng dựa vào test đã dùng.

**Bước 5 — Ra quyết định.** Nếu phiên bản mới đạt điều kiện trên validation, kiểm chứng một lần trên test còn được bảo toàn (hoặc thiết kế lại test mới nếu test cũ đã bị dùng lặp để điều chỉnh), rồi đo hệ thống ở chế độ shadow. Chỉ chuyển sang canary khi chất lượng, độ trễ và phương án dự phòng đều được xác nhận.

Chu trình này có thể áp dụng tương tự cho nhận dạng tiếng nói (phân tích lỗi theo người nói/tiếng ồn), NLP (theo miền và cách diễn đạt), dự báo thời gian (theo giai đoạn và mùa vụ) và đồ thị (theo loại nút/cạnh và thời điểm), với phương án chia tập và metric tương ứng.

## 11. Checklist bàn giao theo chu trình

| Trước khi chuyển giai đoạn | Tiêu chí tối thiểu |
|---|---|
| Từ xác định bài toán sang dữ liệu | Đầu vào/đầu ra, đơn vị dự đoán, phạm vi, mục tiêu chất lượng, chi phí sai sót và người chịu trách nhiệm đã rõ |
| Từ dữ liệu sang huấn luyện | Quy tắc nhãn, ID nhóm, split không rò rỉ, tiền xử lý, phiên bản dữ liệu và kiểm tra phân phối đã lưu |
| Từ huấn luyện sang đánh giá | Baseline, cấu hình thí nghiệm, checkpoint theo validation, seed và nhật ký chạy có thể truy vết |
| Từ đánh giá sang triển khai | Test độc lập đạt chỉ tiêu, lỗi theo nhóm được rà soát, ngưỡng và tiêu chí vận hành đã khóa |
| Từ triển khai sang vận hành | Có kiểm thử tích hợp/hiệu năng, shadow hoặc canary, theo dõi, cảnh báo, rollback và xử lý dự phòng |
| Từ vận hành sang cải tiến | Có kênh nhận nhãn thực, bằng chứng suy giảm, dữ liệu phiên bản mới và quy trình đánh giá lại trước khi phát hành |

**Ý chính cần nhớ:** học sâu là một quá trình tối ưu cả **hành vi mô hình lẫn hệ thống quyết định trong thực tế**. Mô hình được chọn phải giải quyết đúng bài toán, vượt baseline trên phép đánh giá đáng tin cậy, phù hợp hạn chế triển khai và tiếp tục được kiểm chứng sau khi đưa vào sử dụng.
