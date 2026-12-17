# Giới hạn về dữ liệu, tính toán, khả năng giải thích và độ tin cậy

> **Chương:** Tổng quan học sâu  
> **Mô-đun:** AI_DEEP_LEARNING

Mạng nơ-ron sâu có thể học biểu diễn từ ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, nhưng hiệu quả trong một thí nghiệm không bảo đảm hệ thống hoạt động đúng khi triển khai. Trong mô-đun AI_DEEP_LEARNING, việc thiết kế, huấn luyện, đánh giá kiến trúc và phương pháp tối ưu cần luôn đặt cạnh bốn giới hạn thực tế: **dữ liệu**, **tài nguyên tính toán**, **khả năng giải thích** và **độ tin cậy**.

Bài học tập trung vào cách nhận diện các giới hạn này, đo lường chúng bằng thực nghiệm và chọn biện pháp giảm thiểu có thể kiểm chứng. Không có biện pháp đơn lẻ nào giải quyết triệt để mọi giới hạn.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **thiếu dữ liệu**, **dữ liệu kém chất lượng**, **sai lệch phân phối** và **rò rỉ dữ liệu**; giải thích vì sao điểm kiểm thử cao vẫn có thể gây hiểu lầm.
2. Ước lượng sơ bộ chi phí bộ nhớ, thời gian và vận hành; nêu được những đánh đổi khi chọn kiến trúc và phương pháp tối ưu.
3. Phân biệt **giải thích dự đoán**, **kiểm tra độ trung thực của lời giải thích** và **chứng minh quan hệ nhân quả**.
4. Đánh giá độ tin cậy qua hiệu năng trên nhóm dữ liệu, hiệu chỉnh xác suất, tính vững, khả năng phát hiện dữ liệu lạ và theo dõi sau triển khai.
5. Đề xuất kế hoạch thực nghiệm có tiêu chí chấp nhận rõ ràng cho một bài toán học sâu cụ thể.

## 1. Vì sao mô hình có thể đạt điểm cao nhưng vẫn thất bại?

Thông thường, ta huấn luyện để giảm hàm mất mát trên tập huấn luyện rồi dùng tập kiểm thử để ước lượng khả năng khái quát hóa. Tuy nhiên, ước lượng ấy chỉ có ý nghĩa đối với **quy trình lấy mẫu và điều kiện dữ liệu mà tập kiểm thử đại diện**.

Ví dụ, bộ phân loại ảnh lỗi sản phẩm đạt độ chính xác 99% trên ảnh từ một dây chuyền. Khi chuyển sang dây chuyền có camera khác, góc chiếu khác và tỷ lệ lỗi khác, độ chính xác có thể giảm mạnh. Điểm 99% ban đầu không hề chứng minh mô hình sẽ đạt 99% ở mọi dây chuyền.

Có thể mô tả chuỗi phụ thuộc như sau:

```mermaid
flowchart LR
    A[Dữ liệu và nhãn] --> B[Huấn luyện]
    C[Kiến trúc và ngân sách tính toán] --> B
    B --> D[Đánh giá nhiều điều kiện]
    D --> E[Triển khai có giám sát]
    E --> F[Phản hồi và dữ liệu mới]
    F --> A
```

Bốn nhóm giới hạn liên quan chặt chẽ với nhau: dữ liệu hiếm làm việc đánh giá bất định hơn; mô hình lớn tốn tài nguyên kiểm thử hơn; lời giải thích dễ gây ngộ nhận khi mô hình dựa trên tín hiệu nhiễu; hệ thống thiếu giám sát sẽ khó phát hiện suy giảm sau triển khai.

## 2. Giới hạn về dữ liệu

### 2.1. Số lượng không thay thế chất lượng và tính đại diện

Học sâu thường cần nhiều ví dụ để học các mẫu phức tạp. Dù vậy, tăng số lượng mẫu gần giống nhau không chắc cải thiện khả năng tổng quát hóa. Cần xem xét:

| Vấn đề | Dấu hiệu hoặc ví dụ | Hệ quả | Cách kiểm tra, giảm thiểu |
| --- | --- | --- | --- |
| Ít mẫu có nhãn | Chỉ có vài chục ảnh cho một kiểu lỗi | Dễ quá khớp, ước lượng hiệu năng thiếu chắc chắn | Đường cong học theo cỡ dữ liệu; tăng dữ liệu có chủ đích; chuyển giao tri thức |
| Nhãn sai hoặc thiếu nhất quán | Hai chuyên gia gán nhãn khác nhau cho cùng bản ghi | Mô hình học mục tiêu nhiễu | Kiểm tra mẫu bất đồng, hướng dẫn gán nhãn, kiểm định nhãn |
| Mất cân bằng lớp | 98% sản phẩm bình thường, 2% lỗi | Độ chính xác tổng thể che khuất lớp hiếm | Precision, recall, PR-AUC, ma trận nhầm lẫn và tỷ lệ nền |
| Sai lệch chọn mẫu | Chỉ thu ảnh ban ngày từ một nhà máy | Mô hình không đại diện cho ca đêm hoặc địa điểm mới | Thống kê từng nguồn, chia tập theo nhóm, thử trên nguồn độc lập |
| Thiếu trường hợp dài đuôi | Âm thanh nền ồn, giọng địa phương, lỗi hiếm | Thất bại trên trường hợp ít gặp nhưng quan trọng | Tập kiểm thử theo tình huống; thu thập chủ đích |
| Rò rỉ dữ liệu | Các khung hình gần như giống nhau xuất hiện ở cả train và test | Điểm đo bị thổi phồng | Chia theo người dùng, thiết bị, phiên, thời gian hoặc thực thể gốc |
| Dịch chuyển phân phối | Từ vựng mới, cảm biến mới, mùa mới | Hiệu năng sau triển khai khác thử nghiệm | Kiểm thử ngoài miền, theo dõi drift, đánh giá định kỳ |

**Thiếu dữ liệu** là thiếu số lượng hoặc phạm vi ví dụ hữu ích. **Dữ liệu kém chất lượng** là có thông tin sai, thiếu, nhãn nhiễu hoặc định dạng không nhất quán. Hai vấn đề này đòi hỏi giải pháp khác nhau: thu thêm mẫu sẽ không tự sửa được nhãn sai hàng loạt.

### 2.2. Phân phối học và phân phối sử dụng

Gọi $P_{\mathrm{train}}(X,Y)$ là phân phối dữ liệu lúc huấn luyện, $P_{\mathrm{deploy}}(X,Y)$ là phân phối khi vận hành. Mô hình dễ gặp rủi ro khi hai phân phối khác nhau đáng kể.

- **Covariate shift:** phân phối đầu vào $P(X)$ thay đổi, chẳng hạn camera đổi độ sáng. Trong định nghĩa chuẩn, quan hệ $P(Y\mid X)$ được giả định giữ nguyên; thực tế giả định này phải được kiểm tra.
- **Label/prior shift:** tỷ lệ các lớp $P(Y)$ thay đổi, ví dụ lỗi tăng trong một đợt sản xuất.
- **Concept drift:** mối quan hệ giữa đầu vào và nhãn thay đổi, ví dụ cách phân loại gian lận thay đổi do hành vi đối tượng thay đổi.
- **Out-of-distribution (OOD):** đầu vào khác đáng kể những gì mô hình từng học; mô hình vẫn có thể xuất ra điểm tin cậy rất cao.

Một phép thử ngẫu nhiên trên dữ liệu thu cùng ngày chủ yếu đánh giá sự tương đồng trong mẫu thu thập. Để đo khả năng áp dụng thực tế, có thể bổ sung **kiểm thử theo thời gian tương lai**, **thiết bị/địa điểm chưa thấy**, **người dùng chưa thấy**, hoặc **điều kiện môi trường mới**.

### 2.3. Rò rỉ dữ liệu: lỗi thiết kế thực nghiệm thường gặp

Rò rỉ xuất hiện khi thông tin không có sẵn lúc suy luận thực tế lại đi vào quá trình học hoặc đánh giá. Ví dụ:

- Trích khung hình từ cùng một video rồi chia ngẫu nhiên từng khung vào train/test.
- Chuẩn hóa toàn bộ bảng dữ liệu trước khi chia tập, làm thống kê của test ảnh hưởng bước xử lý train.
- Dùng biến được ghi nhận **sau** kết quả cần dự đoán để dự đoán kết quả đó.
- Chọn siêu tham số nhiều lần dựa trên chính điểm của tập test cuối cùng.
- Trong dữ liệu đồ thị, giữ các liên kết hoặc đặc trưng tiết lộ nhãn của đỉnh cần dự đoán dù bài toán thực tế không cho phép biết trước.

Quy tắc thực hành là xác định **đơn vị độc lập** và **mốc thời gian có thể biết thông tin**, rồi mới tạo tập train/validation/test. Mọi phép ước lượng thống kê của bước tiền xử lý phải được khớp trên train và áp dụng nguyên trạng lên validation/test.

Ví dụ chia ảnh theo lô sản xuất thay vì theo từng ảnh:

```python
from sklearn.model_selection import GroupShuffleSplit

# X: dữ liệu ảnh hoặc đặc trưng; y: nhãn của từng ảnh.
# batch_ids: mã lô; các ảnh cùng lô không bị chia sang hai tập.
splitter = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
train_idx, test_idx = next(
    splitter.split(X, y, groups=batch_ids)
)

# Cần tạo validation độc lập từ train và kiểm tra lại tỷ lệ lớp.
# Nếu bài toán dự báo tương lai, ưu tiên cách chia theo thời gian.
```

Chia theo nhóm loại bỏ một dạng rò rỉ, nhưng **không tự bảo đảm** cân bằng lớp hay tính đại diện. Tập test phải được giữ riêng cho đánh giá cuối, tránh dùng để lặp lại lựa chọn mô hình.

### 2.4. Các chiến lược cải thiện dữ liệu và giới hạn của chúng

- **Data augmentation:** biến đổi ảnh, âm thanh hoặc văn bản để mô phỏng biến thiên hợp lệ. Phép biến đổi phải giữ nguyên nhãn; lật ảnh y tế, đảo chuỗi thời gian hay thay từ có thể làm sai ý nghĩa trong một số bài toán.
- **Transfer learning / fine-tuning:** tận dụng biểu diễn từ mô hình tiền huấn luyện; hữu ích khi ít nhãn, nhưng vẫn có rủi ro khác miền, thiên lệch hoặc giới hạn giấy phép của dữ liệu/mô hình nguồn.
- **Self-supervised learning:** học biểu diễn từ dữ liệu chưa gán nhãn; giảm phụ thuộc vào nhãn thủ công nhưng không làm mất yêu cầu kiểm thử bằng nhãn đáng tin cậy.
- **Active learning:** chọn mẫu có giá trị để chuyên gia gán nhãn. Mẫu mà mô hình ít chắc chắn chưa chắc bao phủ được mọi nhóm khó hoặc mẫu OOD.
- **Synthetic data:** có thể giúp mở rộng trường hợp hiếm, nhưng nếu dữ liệu mô phỏng khác thực tế, mô hình có thể học đặc điểm giả.

Ngoài chất lượng thống kê, cần xét **quyền thu thập, quyền sử dụng, bảo mật và dữ liệu cá nhân**. Dữ liệu không phù hợp về pháp lý hoặc quyền riêng tư không trở nên phù hợp chỉ vì giúp tăng điểm đo.

## 3. Giới hạn về tính toán

### 3.1. Ba loại chi phí cần phân biệt

1. **Huấn luyện:** thời gian, phép tính, bộ nhớ và năng lượng để cập nhật tham số; phụ thuộc số mẫu, số epoch, kiến trúc, độ dài đầu vào và chiến lược tối ưu.
2. **Suy luận:** độ trễ, thông lượng, bộ nhớ và năng lượng để tạo dự đoán; quan trọng khi chạy thời gian thực, trên điện thoại hoặc thiết bị biên.
3. **Thử nghiệm và bảo trì:** chi phí tìm siêu tham số, lặp nhiều seed, lưu checkpoint, đánh giá độ vững, giám sát và huấn luyện lại. Tổng chi phí dự án có thể lớn hơn một lần train thành công rất nhiều.

Không nên đánh đồng **số tham số**, **FLOPs**, **bộ nhớ** và **thời gian chạy thực tế**. Hai mô hình có FLOPs tương đương vẫn có độ trễ khác nhau vì khả năng song song, truy cập bộ nhớ, kernel, phần cứng và kích thước batch.

### 3.2. Ước lượng bộ nhớ và giới hạn phần cứng

Nếu mô hình có $N$ tham số và mỗi tham số lưu bằng $b$ byte, bộ nhớ tối thiểu chỉ dành cho trọng số xấp xỉ:

$$
M_{\mathrm{weights}} \approx N \times b.
$$

Ví dụ, **100 triệu tham số** ở FP32 (4 byte/tham số) cần khoảng **400 MB (hệ thập phân)** chỉ để lưu trọng số. Khi huấn luyện, còn phải chứa gradient, trạng thái bộ tối ưu và các activation cho lan truyền ngược.

Với thiết lập Adam dùng FP32 thông thường, riêng trọng số, gradient, hai moment của Adam có thể chiếm xấp xỉ $4 \times N \times 4$ byte = **1,6 GB** cho 100 triệu tham số, *chưa tính activation, tensor trung gian, overhead, bản sao bổ sung hoặc cache*. Đây là ước lượng định hướng, không phải cam kết bộ nhớ; mixed precision và cách triển khai bộ tối ưu có thể làm con số khác đi.

| Yếu tố | Ảnh hưởng điển hình | Cách xử lý và đánh đổi |
| --- | --- | --- |
| Batch size lớn | Tăng bộ nhớ activation; có thể tăng thông lượng | Batch nhỏ hoặc gradient accumulation; cần chú ý BatchNorm và động lực học tối ưu |
| Ảnh độ phân giải cao | Tăng tensor đặc trưng và phép tính | Resize, crop, kiến trúc đa tỷ lệ; nguy cơ bỏ sót chi tiết nhỏ |
| Chuỗi dài ở Transformer attention đầy đủ | Phần attention thường có chi phí tính toán và/hoặc bộ nhớ bậc hai theo độ dài chuỗi trong biểu diễn trực tiếp | Giới hạn độ dài, attention tối ưu, cửa sổ cục bộ; có thể mất ngữ cảnh xa |
| Đồ thị lớn, nhiều hàng xóm | Phát sinh nhiều nút/cạnh cần truyền thông điệp | Lấy mẫu hàng xóm, mini-batch; nguy cơ mất thông tin cấu trúc |
| Precision thấp | Giảm dung lượng và đôi khi tăng tốc | Mixed precision/quantization; phải đo sai số số học và tác động lên metric |
| Mô hình sâu/rộng | Tăng khả năng biểu diễn nhưng tăng chi phí | Chọn kiến trúc vừa đủ, pruning, distillation; có thể giảm hiệu năng nhóm hiếm |

Đối với mô hình sinh tự hồi quy, bộ nhớ suy luận còn phụ thuộc **KV cache**, độ dài ngữ cảnh, số luồng yêu cầu đồng thời và cấu hình triển khai; tính riêng kích thước trọng số là chưa đủ.

### 3.3. Đổi chi phí lấy chất lượng một cách có kiểm soát

Những kỹ thuật thường dùng gồm:

- **Mixed precision:** kết hợp kiểu số để giảm bộ nhớ hoặc tăng tốc; theo dõi tràn số, NaN và sai lệch trong huấn luyện.
- **Gradient checkpointing:** tính lại một phần activation trong backward để tiết kiệm bộ nhớ, đổi lấy thêm phép tính.
- **Gradient accumulation:** cộng dồn gradient từ nhiều mini-batch để đạt batch hiệu dụng lớn hơn trong một số thiết lập; không hoàn toàn tương đương batch vật lý lớn trong mọi mô hình.
- **Parameter-efficient fine-tuning:** chỉ cập nhật một phần tham số hoặc adapter; giảm tài nguyên huấn luyện nhưng không nhất thiết giảm chi phí suy luận của mô hình nền.
- **Pruning, quantization, distillation:** giảm kích thước/độ trễ khi triển khai; cần đo lại độ chính xác, độ vững và hiệu năng các nhóm sau khi nén.
- **Early stopping và giới hạn ngân sách thử nghiệm:** tránh chạy thêm khi lợi ích không tương xứng; dựa trên validation và một tiêu chí dừng đã xác định.

Chiến lược thực nghiệm có trách nhiệm là đo **đường biên đánh đổi**: với cùng dữ liệu và tiêu chí đánh giá, vẽ chất lượng theo độ trễ, bộ nhớ hoặc chi phí. Mô hình lớn nhất không mặc nhiên là lựa chọn tốt nhất.

## 4. Giới hạn về khả năng giải thích

### 4.1. Một dự đoán có thể đúng nhưng khó giải thích

Mạng nơ-ron có nhiều tầng phi tuyến và biểu diễn phân tán. Ta quan sát được trọng số, activation và đầu ra nhưng khó diễn giải chúng thành một chuỗi nguyên nhân trực giác. Cần phân biệt:

- **Interpretability (tính dễ diễn giải):** cấu trúc hoặc quy tắc của mô hình dễ hiểu đến mức nào, ví dụ một cây quyết định nhỏ.
- **Explainability (khả năng đưa ra lời giải thích):** phương pháp mô tả những yếu tố có liên quan đến một dự đoán của mô hình phức tạp.
- **Faithfulness (độ trung thực):** lời giải thích phản ánh đúng cơ chế mô hình sử dụng hay chỉ có vẻ thuyết phục.
- **Causality (quan hệ nhân quả):** thay đổi yếu tố nào thực sự gây thay đổi kết quả trong thế giới; cần thiết kế kiểm chứng nhân quả, không suy ra chỉ từ bản đồ chú ý.

Ví dụ, bản đồ nhiệt tô vùng sáng trên ảnh lỗi có thể giúp người kiểm tra tập trung quan sát, nhưng vùng sáng không tự chứng minh rằng mô hình nhận diện đúng vết nứt. Nó có thể đang dựa vào nền, nhãn dán hoặc dấu hiệu rò rỉ khác.

### 4.2. Phương pháp giải thích và cách đọc đúng

| Phương pháp | Cung cấp điều gì? | Điều không nên suy ra |
| --- | --- | --- |
| Saliency, Integrated Gradients | Độ nhạy hoặc quy gán đóng góp của đặc trưng đối với đầu ra theo một định nghĩa cụ thể | “Pixel/từ này là nguyên nhân thực tế” |
| Grad-CAM | Vùng đặc trưng liên quan tới điểm lớp ở một lớp tích chập được chọn | “Mô hình luôn nhìn đúng vật thể” |
| LIME, SHAP | Ước lượng mức liên quan/đóng góp theo giả định, nền tham chiếu và cách lấy mẫu | “Đây là lời giải thích duy nhất, không phụ thuộc cấu hình” |
| Attention visualization | Trọng số chú ý giữa các token hoặc thành phần trong một cơ chế attention | “Trọng số attention là bằng chứng đủ cho lời giải thích nhân quả” |
| Counterfactual | Một thay đổi giả định của đầu vào có thể đổi dự đoán | “Thay đổi này chắc chắn khả thi và gây cùng kết quả ngoài đời” |
| Phân tích lỗi theo nhóm | Tình huống mô hình sai và mức độ sai lệch | “Đã biết mọi nguyên nhân của lỗi” |

**Cách kiểm tra lời giải thích:** thay đổi hoặc che vùng được cho là quan trọng và đo xem dự đoán biến đổi ra sao; đối chiếu nhiều phương pháp, nhiều mẫu; thử cả trường hợp mô hình sai; xem lời giải thích có ổn định trước thay đổi nhỏ không. Phép che/xóa có thể tạo đầu vào không tự nhiên, nên kết quả cũng phải được diễn giải thận trọng.

### 4.3. Giải thích cho đúng người, đúng quyết định

Nhà nghiên cứu cần phân tích gradient, ví dụ lỗi và kiểm tra ablation; người vận hành cần biết khi nào mô hình yêu cầu kiểm tra thủ công; người chịu trách nhiệm sản phẩm cần biết dữ liệu sử dụng, phạm vi hợp lệ và giới hạn hiệu năng.

Một lời giải thích hữu ích thường trả lời bốn câu hỏi thực tế:

1. Mô hình dự đoán gì, với ngưỡng và mức độ bất định nào?
2. Những tín hiệu nào được ghi nhận là có liên quan và bằng chứng kiểm tra chúng là gì?
3. Trong điều kiện nào kết quả dễ sai?
4. Con người cần kiểm tra hoặc can thiệp ra sao?

Tài liệu mô hình (model card), dữ liệu (dataset documentation), nhật ký phiên bản và báo cáo thử nghiệm giúp kiểm toán được hệ thống, nhưng không biến mô hình thành hoàn toàn minh bạch.

## 5. Giới hạn về độ tin cậy

### 5.1. Độ tin cậy là tập hợp nhiều thuộc tính

Một hệ thống đáng tin cậy cần được đánh giá ngoài điểm trung bình:

| Thuộc tính | Câu hỏi cần trả lời | Bằng chứng nên có |
| --- | --- | --- |
| Khái quát hóa | Có hoạt động trên dữ liệu độc lập? | Test không rò rỉ, nguồn dữ liệu khác, khoảng tin cậy |
| Tính vững (robustness) | Có chịu được nhiễu, thiếu dữ liệu, thay đổi đầu vào hợp lệ? | Bộ test stress và biến đổi thực tế |
| Hiệu chỉnh (calibration) | Khi dự đoán 80% tự tin, tần suất đúng có tương xứng trong các nhóm được xét? | Reliability diagram, Brier score hoặc ECE kèm phân tích nhóm |
| Bất định và khả năng từ chối | Có nhận ra trường hợp khó, ngoài miền hoặc cần người xem xét? | Tỷ lệ từ chối, độ phủ và lỗi trên phần được chấp nhận |
| Công bằng theo bối cảnh | Có nhóm người, thiết bị, môi trường nào bị lỗi vượt mức chấp nhận? | Metric theo lát cắt dữ liệu và phân tích nguyên nhân |
| An toàn và khả năng phục hồi | Khi mô hình/hạ tầng lỗi, hệ thống xử lý thế nào? | Kiểm thử fallback, giám sát sự cố, quy trình rollback |
| Tái lập | Có tái tạo được kết quả và truy nguyên phiên bản? | Seed, cấu hình, dữ liệu, mã nguồn, checkpoint và log |

Không thể kết luận một mô hình “đáng tin cậy” chỉ bằng accuracy hoặc một phép thử nhiễu duy nhất. Phải xác định **ngữ cảnh sử dụng, mức thiệt hại khi sai và ngưỡng chấp nhận** trước khi đánh giá.

### 5.2. Độ chính xác không đủ cho dữ liệu mất cân bằng

Xét một **tình huống giả định**: kiểm tra 1.000 sản phẩm, gồm 20 sản phẩm lỗi và 980 sản phẩm tốt. Nếu mô hình luôn nói “tốt”, accuracy vẫn đạt:

$$
\mathrm{Accuracy} = \frac{980}{1000} = 98\%,
$$

nhưng **recall của lớp lỗi bằng 0%**: hệ thống bỏ sót toàn bộ 20 sản phẩm lỗi.

Giả sử một mô hình khác có ma trận nhầm lẫn sau (lớp dương là “lỗi”):

| | Dự đoán lỗi | Dự đoán tốt |
| --- | ---: | ---: |
| **Thực tế lỗi** | TP = 16 | FN = 4 |
| **Thực tế tốt** | FP = 24 | TN = 956 |

Khi đó:

- **Accuracy** = $(16+956)/1000 = 97{,}2\%$.
- **Precision lớp lỗi** = $16/(16+24) = 40\%$: trong 40 sản phẩm bị báo lỗi, có 16 sản phẩm thực sự lỗi.
- **Recall lớp lỗi** = $16/(16+4) = 80\%$: phát hiện 16 trong 20 sản phẩm lỗi.
- **F1 lớp lỗi** = $2PR/(P+R) \approx 53{,}3\%$.

Mô hình thứ hai có accuracy thấp hơn 98%, nhưng có thể hữu ích hơn nếu bỏ sót lỗi gây thiệt hại lớn. Ví dụ giả định, một lỗi bị bỏ sót có chi phí 50 đơn vị, một sản phẩm tốt bị cảnh báo nhầm có chi phí 1 đơn vị: mô hình thứ hai gây chi phí $4\times50 + 24\times1 = 224$ đơn vị; mô hình luôn đoán “tốt” gây $20\times50 = 1000$ đơn vị trên cùng tập giả định. Đây chỉ là minh họa **cách chọn metric theo chi phí lỗi**, không phải chi phí thực tế của nhà máy.

Trong trường hợp lớp hiếm, nên báo cáo **precision–recall curve / PR-AUC**, cùng tỷ lệ nền và ma trận nhầm lẫn tại ngưỡng vận hành; ROC-AUC có thể chưa thể hiện rõ số lượng cảnh báo giả khi lớp dương rất hiếm. Cần nêu kích thước mẫu: với chỉ 20 trường hợp lỗi, recall đo được còn có sai số lấy mẫu đáng kể.

### 5.3. Điểm tin cậy không đồng nghĩa xác suất đúng

Đầu ra softmax 0,99 là một **điểm dự đoán** do mô hình tạo ra. Nó không tự bảo đảm rằng “99% trường hợp như vậy sẽ đúng”. Chỉ khi được hiệu chỉnh và kiểm chứng trên phân phối phù hợp, điểm số mới có thể được diễn giải gần với tần suất đúng theo cách xác định.

Quy trình kiểm tra có thể gồm:

1. Chia một tập validation độc lập; không dùng tập test cuối để hiệu chỉnh.
2. Nhóm dự đoán theo khoảng điểm, so sánh độ tự tin trung bình với tỷ lệ đúng quan sát.
3. Tính Brier score, negative log-likelihood hoặc ECE; diễn giải ECE theo cách chia bin và cỡ mẫu.
4. Nếu cần, thử temperature scaling, Platt scaling hoặc isotonic regression **trên validation**.
5. Đo lại trên test độc lập và trên các nhóm/nguồn dữ liệu có ý nghĩa; kiểm tra lại sau khi phân phối thay đổi.

**Hiệu chỉnh xác suất** và **phát hiện OOD** là hai bài toán khác nhau. Mô hình được hiệu chỉnh tốt trên dữ liệu quen thuộc vẫn có thể quá tự tin trước đầu vào lạ.

### 5.4. Tính vững, OOD và cách từ chối có kiểm soát

Những biến đổi cần thử tùy miền:

- **Ảnh:** độ sáng, mờ, nén ảnh, góc chụp, che khuất, thay camera; giới hạn ở biến đổi vẫn giữ nhãn hợp lệ.
- **Âm thanh:** tiếng ồn, tiếng vọng, micro khác, tốc độ nói hoặc giọng nói khác.
- **Văn bản:** lỗi chính tả, từ mới, biến thể ngôn ngữ, câu dài và đầu vào cố tình đánh lừa.
- **Chuỗi thời gian:** mất mẫu, sai lệch đồng hồ, trễ dữ liệu, mùa vụ hoặc thay đổi cảm biến.
- **Đồ thị:** nút/cạnh mới, thiếu liên kết, sai lệch cách thu thập đồ thị, biến đổi cấu trúc.

Với đầu vào ít chắc chắn hoặc ngoài phạm vi, có thể **chuyển sang kiểm tra thủ công**, yêu cầu bổ sung dữ liệu, hoặc dùng quy trình dự phòng. Một ngưỡng “không chắc chắn” không hoàn hảo; phải đo đồng thời **độ phủ** (tỷ lệ mẫu được tự động xử lý), **tỷ lệ lỗi trên mẫu chấp nhận** và tải công việc chuyển cho con người.

Các đầu vào được tạo có chủ đích để làm sai mô hình (adversarial examples) là một trường hợp rủi ro bổ sung. Thử nghiệm perturbation thông thường không đủ để chứng minh an toàn trước tấn công đối kháng.

### 5.5. Độ tin cậy sau triển khai là quá trình liên tục

Theo dõi các chỉ số có khả năng quan sát, chẳng hạn chất lượng ảnh hoặc tỷ lệ thiếu trường, phân phối điểm đầu ra, tỷ lệ từ chối, độ trễ, tỷ lệ lỗi hệ thống và kết quả có nhãn khi nhãn đến muộn. **Phát hiện drift của đầu vào không đồng nghĩa chắc chắn chất lượng giảm**, và không phát hiện drift cũng không chứng minh chất lượng còn tốt.

Một vòng giám sát tối thiểu:

1. Xác định điều kiện sử dụng hợp lệ, metric chính, ngưỡng cảnh báo và người chịu trách nhiệm.
2. Ghi phiên bản mô hình, dữ liệu, bộ tiền xử lý và quyết định; bảo vệ dữ liệu nhật ký theo yêu cầu quyền riêng tư.
3. Lấy mẫu trường hợp sai hoặc khó để gán nhãn và đánh giá lại định kỳ.
4. Khi vi phạm ngưỡng, điều tra nguyên nhân, cân nhắc fallback, rollback hoặc huấn luyện lại.
5. Trước khi thay mô hình, chạy lại bộ kiểm thử cố định và kiểm thử nguồn dữ liệu mới.

Lưu seed, cấu hình và phiên bản thư viện làm tăng khả năng tái lập, nhưng một số phép tính song song hoặc kernel có thể không hoàn toàn xác định trên mọi phần cứng.

## 6. Tình huống xuyên suốt: phát hiện lỗi bề mặt sản phẩm

**Bối cảnh giả định:** Một nhóm muốn dùng mạng nơ-ron tích chập để phát hiện lỗi bề mặt qua ảnh camera. Tập ban đầu có 10.000 ảnh từ một dây chuyền, trong đó 200 ảnh lỗi (2%). Ảnh được chụp theo nhiều khung từ cùng một sản phẩm, và hệ thống phải trả kết quả trong tối đa 100 ms/ảnh trên phần cứng triển khai dự kiến.

### 6.1. Bốn vấn đề dễ bỏ sót

| Giới hạn | Rủi ro trong tình huống | Quyết định thực nghiệm |
| --- | --- | --- |
| Dữ liệu | 200 ảnh lỗi có thể chỉ mô tả ít kiểu lỗi; nhiều ảnh cùng sản phẩm gây rò rỉ | Chia theo mã sản phẩm/lô; lấy mẫu lỗi mới; giữ tập kiểm thử từ ca hoặc camera khác |
| Tính toán | Kiến trúc lớn đạt điểm cao nhưng vượt 100 ms/ảnh | Đo p50/p95 latency và bộ nhớ trên thiết bị đích, với batch và kích thước ảnh thực tế |
| Giải thích | Mô hình có thể dựa vào nền hay nhãn dán thay vì vùng lỗi | Xem bản đồ quy gán, thử che nền, thử ảnh đổi nền và kiểm tra trường hợp sai |
| Độ tin cậy | Bỏ sót lỗi hiếm gây thiệt hại; cảnh báo giả gây dừng chuyền | Báo cáo precision/recall/PR-AUC, ma trận nhầm lẫn theo ca và ngưỡng; bố trí kiểm tra thủ công |

### 6.2. Kế hoạch đo lường trước khi triển khai

**Bước 1 — Xác định mục tiêu.** Thống nhất chi phí FN và FP với người vận hành. Chọn recall lớp lỗi là chỉ tiêu an toàn chính, precision để kiểm soát số cảnh báo giả; không chỉ tối ưu accuracy.

**Bước 2 — Thiết kế dữ liệu.** Dành các lô và thời điểm độc lập cho test; kiểm tra cùng sản phẩm có xuất hiện ở nhiều tập không. Ghi loại lỗi, camera, ánh sáng, ca sản xuất; không chia khung hình ngẫu nhiên.

**Bước 3 — Lập baseline.** Thử một CNN vừa phải và mô hình chuyển giao, cùng kích thước ảnh và lịch huấn luyện công bằng. So sánh theo recall, precision, PR-AUC, bộ nhớ và độ trễ thực đo.

**Bước 4 — Đánh giá lỗi.** Phân tích FN/FP và bản đồ quy gán trên từng nguồn, kể cả trường hợp hiếm; thay đổi ánh sáng và camera trong giới hạn nhãn không đổi. Kiểm tra calibration và thử ngưỡng từ chối.

**Bước 5 — Chốt tiêu chí.** Ví dụ, nhóm có thể đặt ngưỡng recall, giới hạn số cảnh báo giả mỗi ca, p95 latency tối đa 100 ms và độ phủ tự động tối thiểu theo yêu cầu nghiệp vụ. Các ngưỡng chất lượng thực tế **phải do nhóm quyết định dựa trên thiệt hại, số liệu và cỡ mẫu**, không suy ra từ số liệu minh họa.

**Bước 6 — Giám sát.** Theo dõi tỷ lệ lỗi xác nhận khi có nhãn, thay đổi thiết bị và điều kiện vận hành. Định nghĩa quy trình chuyển người kiểm tra và điều kiện rollback.

Kết quả đúng cần trình bày như một **báo cáo đánh đổi**: chất lượng tại ngưỡng được chọn, khoảng tin cậy, hiệu năng trên nhóm khó, chi phí triển khai và cách ứng xử khi mô hình không đủ chắc chắn.

## 7. Khung đánh giá để so sánh kiến trúc và phương pháp học

Khi so CNN, Transformer, mô hình âm thanh, mạng chuỗi thời gian hoặc GNN, giữ công bằng những yếu tố có thể giữ: tập chia, quy trình xử lý, ngân sách huấn luyện, tiêu chí chọn checkpoint và cách đo suy luận. Báo cáo đầy đủ:

| Câu hỏi | Thông tin tối thiểu |
| --- | --- |
| Mô hình học từ đâu? | Nguồn, khoảng thời gian, phân phối lớp, cách gán nhãn, quyền sử dụng dữ liệu |
| Đánh giá trên gì? | Đơn vị chia tập, cỡ mẫu, mức độc lập, các nhóm/nguồn kiểm thử |
| Kết quả tốt đến đâu? | Metric chính và phụ, ngưỡng quyết định, ma trận nhầm lẫn, độ biến thiên hoặc khoảng tin cậy |
| Chi phí bao nhiêu? | GPU/CPU hoặc thiết bị đích, độ dài/kích thước input, batch, precision, bộ nhớ, latency, thời gian train |
| Sai trong trường hợp nào? | Phân tích lỗi, điều kiện khó, OOD, giới hạn lời giải thích |
| Vận hành thế nào? | Fallback, quy trình người duyệt, giám sát, rollback, phiên bản |

Chỉ một bảng xếp hạng accuracy không đủ để đưa ra quyết định lựa chọn kiến trúc. Mô hình ít tham số hơn có thể đạt mục tiêu ứng dụng tốt hơn nếu đủ chính xác, nhanh hơn, dễ giám sát hơn và chi phí lỗi thấp hơn.

## 8. Câu hỏi tự kiểm tra

**Câu 1.** Một bộ nhận diện giọng nói đạt lỗi thấp trên bản ghi phòng thu nhưng lỗi cao trên âm thanh điện thoại ngoài đường. Bạn nghi ngờ những dạng giới hạn nào, và sẽ thử nghiệm ra sao?

**Câu 2.** Với 100 triệu tham số FP32, vì sao con số 400 MB không đủ để dự toán bộ nhớ huấn luyện bằng Adam?

**Câu 3.** Một bản đồ Grad-CAM tô sáng đúng vùng vật thể cần nhận diện. Điều đó chứng minh được gì? Cần làm gì để đánh giá độ trung thực?

**Câu 4.** Trong ví dụ 1.000 sản phẩm ở mục 5.2, vì sao mô hình accuracy 97,2% có thể có giá trị vận hành cao hơn mô hình 98%?

**Câu 5.** Sau khi triển khai, phân phối ảnh thay đổi nhưng chưa có nhãn mới. Có thể kết luận ngay rằng mô hình đã giảm chất lượng không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Có thể có sai lệch môi trường thu âm, tiếng ồn và thiết bị (covariate shift), thiếu mẫu dài đuôi. Tạo test độc lập theo thiết bị/môi trường, đo WER và theo từng nhóm, bổ sung dữ liệu đúng bối cảnh và kiểm thử lại.
2. Cần thêm gradient, hai trạng thái moment của Adam, activation, tensor trung gian và overhead; kích thước còn phụ thuộc precision, batch và cách triển khai.
3. Chỉ cung cấp một tín hiệu giải thích theo Grad-CAM trong điều kiện đang xem. Hãy kiểm tra trên ca đúng/sai, che hoặc thay đổi vùng liên quan, đối chiếu với phép đo khác và kiểm tra phụ thuộc vào nền.
4. Mô hình 98% bỏ sót cả 20 lỗi; mô hình 97,2% tìm được 16 lỗi. Nếu FN tốn kém, chi phí kỳ vọng có thể thấp hơn dù nhiều FP hơn.
5. Không. Drift là tín hiệu cần điều tra. Cần dữ liệu có nhãn, thử nghiệm stress hoặc proxy đáng tin để đánh giá tác động thực tế.

</details>

## Tổng kết

Giới hạn của học sâu không chỉ đến từ việc thuật toán chưa đủ mạnh. **Dữ liệu có thể thiếu đại diện**, **chi phí tính toán đặt trần cho thiết kế**, **lời giải thích có thể thiếu trung thực**, và **độ tin cậy cần kiểm chứng trong bối cảnh sử dụng cụ thể**. Cách làm có thể bảo vệ được kết luận là đặt mục tiêu rõ, thiết kế chia tập không rò rỉ, đánh giá nhiều điều kiện, đo chi phí trên môi trường thực, phân tích lỗi và duy trì giám sát sau triển khai.

Trong mọi kết quả thực nghiệm, nên hỏi đồng thời: *Mô hình đúng với ai và trong tình huống nào? Sai theo cách nào? Tốn bao nhiêu tài nguyên? Và ta có thể nhận ra, giải thích, xử lý sai sót đó đến mức nào?*
