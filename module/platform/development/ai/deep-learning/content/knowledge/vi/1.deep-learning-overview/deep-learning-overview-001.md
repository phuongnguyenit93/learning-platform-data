# Phân biệt học máy, học biểu diễn và học sâu

Trong trí tuệ nhân tạo, **học máy** (*machine learning*), **học biểu diễn** (*representation learning*) và **học sâu** (*deep learning*) liên quan chặt chẽ nhưng không đồng nghĩa. Điểm khác nhau nằm ở **phần nào của hệ thống được học từ dữ liệu**, **dữ liệu được biến đổi thành đặc trưng ra sao** và **các phép biến đổi ấy được tổ chức như thế nào**.

Bài học thuộc chương **Tổng quan học sâu** của mô-đun **AI_DEEP_LEARNING**. Các khái niệm ở đây là nền tảng để thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phát biểu đúng ba khái niệm và mô tả quan hệ bao hàm giữa chúng.
2. Phân biệt đặc trưng do con người thiết kế với biểu diễn được mô hình học từ dữ liệu.
3. Giải thích tại sao nhiều tầng biến đổi làm nên một mạng học sâu và tại sao số tầng không tự bảo đảm chất lượng.
4. Nhận diện ba cách tiếp cận trong cùng một bài toán ảnh, văn bản hoặc chuỗi thời gian.
5. Thiết lập một so sánh thực nghiệm có kiểm soát và tránh suy luận sai từ độ chính xác của một lần chạy.

## 2. Ba khái niệm nằm trong quan hệ nào?

### 2.1. Học máy: học quy luật từ dữ liệu

**Học máy (ML)** nghiên cứu các phương pháp điều chỉnh mô hình dựa trên dữ liệu hoặc kinh nghiệm để thực hiện nhiệm vụ, thay vì phải lập trình thủ công mọi quy tắc đầu ra. Đầu vào có thể là bảng số liệu, tín hiệu, ảnh, văn bản hoặc cấu trúc đồ thị; đầu ra có thể là nhãn, giá trị dự đoán, hành động hoặc nhóm dữ liệu.

Ví dụ: từ lịch sử giao dịch có nhãn gian lận, một mô hình hồi quy logistic học trọng số để dự đoán xác suất giao dịch mới là gian lận. Kỹ sư có thể tự xây dựng các đặc trưng như `số_giao_dịch_24h`, `giá_trị_so_với_trung_bình` rồi để mô hình học cách kết hợp chúng.

Học máy là phạm vi rộng, bao gồm hồi quy tuyến tính, cây quyết định, rừng ngẫu nhiên, máy véc-tơ hỗ trợ, phân cụm, học tăng cường và các mạng nơ-ron. **Một phương pháp là học máy không có nghĩa nó nhất thiết học được một biểu diễn trung gian phức tạp.**

### 2.2. Học biểu diễn: học cách mã hóa dữ liệu

**Học biểu diễn** là nhánh của học máy trong đó hệ thống học phép ánh xạ dữ liệu gốc thành một dạng biểu diễn hữu ích cho nhiệm vụ hoặc cho việc khai thác cấu trúc dữ liệu:

\[
z = \phi_{\theta}(x), \qquad \hat{y} = g_{\omega}(z).
\]

Trong đó:

- \(x\) là dữ liệu đầu vào, chẳng hạn ảnh gồm các giá trị điểm ảnh.
- \(\phi_{\theta}\) là phép biến đổi có tham số được **học từ dữ liệu**.
- \(z\) là biểu diễn hay *embedding* (cũng thường được gọi là đặc trưng đã học).
- \(g_{\omega}\) là mô hình sử dụng biểu diễn để dự đoán \(\hat{y}\).

Biểu diễn tốt giữ lại thông tin cần thiết và giúp nhiệm vụ phía sau dễ giải quyết hơn. Ví dụ, các từ có ngữ nghĩa liên quan có thể có véc-tơ biểu diễn gần nhau, hoặc hai ảnh cùng một đối tượng chụp dưới góc nhìn khác nhau có thể được ánh xạ đến vùng biểu diễn tương đồng.

Học biểu diễn **không bắt buộc dùng mạng nhiều tầng**. Phân tích thành phần chính (*principal component analysis*, PCA) học các hướng chiếu tuyến tính từ dữ liệu; một hệ thống phân rã ma trận có thể học véc-tơ ẩn cho người dùng và sản phẩm; mô hình *autoencoder* nông cũng có thể học biểu diễn.

### 2.3. Học sâu: học biểu diễn qua nhiều tầng biến đổi

**Học sâu** là nhánh của học máy dựa trên các mô hình có nhiều tầng xử lý, thường là mạng nơ-ron, để học những biểu diễn có tính phân cấp. Thay vì chỉ học một phép biến đổi trực tiếp, mô hình ghép nhiều phép biến đổi:

\[
h_0 = x,\qquad h_\ell = \sigma_\ell(W_\ell h_{\ell-1}+b_\ell),\qquad
\hat{y} = g(h_L).
\]

Ở đây, mỗi tầng \(\ell\) tạo ra biểu diễn \(h_\ell\) từ biểu diễn của tầng trước. \(W_\ell\), \(b_\ell\) là tham số học được; \(\sigma_\ell\) có thể là hàm kích hoạt phi tuyến. Đây là dạng minh họa cho mạng truyền thẳng; CNN, Transformer và mạng nơ-ron đồ thị có những phép biến đổi tầng chuyên biệt hơn.

Trong bài toán ảnh, tầng đầu có thể phản ứng với cạnh hoặc họa tiết đơn giản; tầng sau kết hợp chúng thành bộ phận và cấu trúc phức tạp hơn. Đây là **trực giác** về biểu diễn phân cấp, không phải cam kết rằng mọi nơ-ron hay mọi tầng đều học đúng một loại khái niệm có thể gọi tên.

Không tồn tại một ngưỡng số tầng thống nhất cho mọi tài liệu để phân biệt mạng *nông* và mạng *sâu*. Trong thực hành, người ta thường gọi mạng có nhiều tầng ẩn là mạng sâu; quan trọng hơn số đếm là khả năng học **chuỗi phép biến đổi biểu diễn** và cách chúng tương tác trong quá trình tối ưu.

### 2.4. Nhìn quan hệ bao hàm

```text
HỌC MÁY (Machine Learning)
│
├── Những cách tiếp cận không nhất thiết học biểu diễn trung gian
│   └── Ví dụ: hồi quy logistic trên đặc trưng do chuyên gia xây dựng
│
└── HỌC BIỂU DIỄN (Representation Learning)
    ├── Ví dụ không sâu: PCA, phân rã ma trận
    │
    └── HỌC SÂU (Deep Learning)
        ├── CNN, mạng nhiều tầng, autoencoder sâu
        ├── Transformer và các bộ mã hóa sâu
        └── Mạng nơ-ron đồ thị nhiều tầng
```

Sơ đồ thể hiện cách phân loại **theo năng lực học biểu diễn**. Trong thực tế, một hệ thống còn có thể kết hợp các khối khác nhau: dùng bộ mã hóa học sâu tạo embedding, rồi dùng một bộ phân loại học máy đơn giản để đưa ra quyết định. Do đó cần phân biệt **phương pháp tạo biểu diễn**, **mô hình dự đoán cuối** và **toàn bộ hệ thống**.

## 3. Điểm mấu chốt: đặc trưng thủ công và đặc trưng học được

Giả sử cần nhận dạng ảnh chữ số viết tay kích thước \(8\times8\) điểm ảnh. Ảnh gốc chứa 64 giá trị cường độ sáng.

**Cách thiết kế đặc trưng thủ công:** người xây dựng hệ thống quyết định trước cách biến ảnh thành đặc trưng. Có thể chia ảnh thành các ô, lấy độ sáng trung bình từng ô, đếm vùng có nét hoặc đo phân bố nét theo hàng và cột. Mô hình phía sau chỉ học cách kết hợp các con số đó để đoán chữ số.

**Cách học biểu diễn:** thuật toán học trực tiếp cách biến 64 giá trị đầu vào thành một véc-tơ mới dựa trên dữ liệu. Với PCA, các trục của không gian đặc trưng được ước lượng từ dữ liệu huấn luyện; chúng không được người học chọn từng trục bằng tay. PCA vẫn là phép biến đổi tuyến tính, nên khả năng biểu diễn có giới hạn.

**Cách học sâu:** mạng nhiều tầng học các phép biến đổi liên tiếp. Một tầng có thể học mẫu nét cục bộ, tầng khác kết hợp chúng thành cấu trúc có ích cho việc nhận dạng. Khi huấn luyện có giám sát từ nhãn chữ số, cả bộ tạo biểu diễn và bộ dự đoán có thể được tối ưu cùng nhau.

| Câu hỏi | ML với đặc trưng thủ công | Học biểu diễn không sâu | Học sâu |
|---|---|---|---|
| Ai quyết định các đặc trưng chính? | Con người thiết kế trước | Thuật toán học từ dữ liệu | Mạng học qua nhiều tầng |
| Ví dụ trên ảnh chữ số | Thống kê nét + hồi quy logistic | PCA + hồi quy logistic | Mạng nơ-ron có nhiều tầng ẩn |
| Biểu diễn trung gian được học? | Không nhất thiết | Có | Có, thường qua nhiều mức |
| Có bắt buộc là mạng nơ-ron? | Không | Không | Trong cách dùng hiện đại, thường có |
| Giới hạn đáng chú ý | Phụ thuộc chất lượng đặc trưng thủ công | Có thể khó mô tả cấu trúc phi tuyến phức tạp | Cần tối ưu, điều chuẩn và dữ liệu phù hợp |

Không nên hiểu cột đầu tiên là toàn bộ học máy: **cả ba cột đều là những cách làm thuộc học máy**. Tương tự, việc dùng một phương pháp học biểu diễn không bảo đảm kết quả tốt hơn đặc trưng thủ công trong mọi bộ dữ liệu.

### 3.1. Học biểu diễn khác chọn đặc trưng như thế nào?

- **Thiết kế đặc trưng** (*feature engineering*): chuyên gia xác định phép tính mới, ví dụ tỷ lệ giao dịch trong đêm.
- **Chọn đặc trưng** (*feature selection*): chọn một tập con của các đặc trưng hiện có, ví dụ giữ 12 trong 30 cột đầu vào.
- **Học biểu diễn** (*representation learning*): học phép ánh xạ tạo ra một không gian biểu diễn từ dữ liệu, có thể thay đổi số chiều và ý nghĩa từng chiều.

Ba thao tác có thể cùng xuất hiện trong một pipeline. Chẳng hạn, chọn các cột đo lường có chất lượng tốt trước khi đưa vào autoencoder để học véc-tơ nén.

## 4. Mạng sâu học như thế nào và vì sao hữu ích?

Với bài toán phân loại có nhãn, một quy trình phổ biến gồm:

1. **Lan truyền xuôi:** tính các biểu diễn \(h_1,h_2,\ldots,h_L\) và dự đoán \(\hat y\).
2. **Tính hàm mất mát:** đo độ lệch giữa dự đoán và nhãn, ví dụ cross-entropy.
3. **Lan truyền ngược:** dùng quy tắc dây chuyền để tính gradient của hàm mất mát đối với tham số các tầng.
4. **Cập nhật tham số:** dùng thuật toán tối ưu như SGD hoặc Adam.
5. **Đánh giá trên dữ liệu chưa dùng để học:** theo dõi khả năng khái quát, không chỉ mức khớp trên tập huấn luyện.

Một lợi ích quan trọng của học sâu là **học đặc trưng phù hợp với mục tiêu**: trong huấn luyện đầu-cuối (*end-to-end*), tín hiệu lỗi ở đầu ra có thể điều chỉnh tham số ở nhiều tầng biểu diễn. Nhờ đó, hệ thống giảm nhu cầu thiết kế từng đặc trưng thủ công cho dữ liệu phức tạp.

Tuy nhiên, học sâu **không đồng nghĩa chỉ có học có giám sát**. Ví dụ, bộ mã hóa ngôn ngữ có thể học biểu diễn từ nhiệm vụ tự giám sát (dự đoán các thành phần bị che); bộ mã hóa ảnh có thể học từ việc đối chiếu hai góc nhìn của cùng ảnh. Khi đưa vào nhiệm vụ mới, ta có thể **đóng băng** bộ mã hóa và chỉ huấn luyện bộ phân loại, hoặc **tinh chỉnh** một phần hay toàn bộ mạng. Cả hai trường hợp đều sử dụng biểu diễn do học sâu tạo ra.

### 4.1. Biểu diễn phân cấp theo kiểu dữ liệu

| Dữ liệu | Ví dụ biểu diễn đầu vào | Kiến trúc thường gặp | Biểu diễn học được có thể phục vụ việc gì? |
|---|---|---|---|
| Ảnh | Điểm ảnh, mảng kênh màu | CNN, Vision Transformer | Phân loại, nhận dạng đối tượng, phân đoạn |
| Âm thanh | Dạng sóng, phổ thời gian–tần số | CNN, Transformer, bộ mã hóa âm thanh | Nhận dạng tiếng nói, sự kiện âm thanh |
| Văn bản | Token và embedding token | Transformer | Phân loại tài liệu, trích xuất thông tin, sinh văn bản |
| Chuỗi thời gian | Giá trị đo theo thời điểm và đặc trưng thời gian | RNN/LSTM, CNN 1D, Transformer | Dự báo, phát hiện bất thường |
| Đồ thị | Nút, cạnh, thuộc tính nút/cạnh | Graph Neural Network (GNN) | Phân loại nút, dự đoán liên kết, phân loại đồ thị |

Đây là những lựa chọn thường gặp, không phải ánh xạ một-một bắt buộc. Ví dụ, Transformer có thể xử lý cả văn bản, ảnh và âm thanh; mô hình nông vẫn có thể phù hợp với nhiều chuỗi thời gian.

### 4.2. Độ sâu có tự động làm mô hình mạnh hơn không?

Không. Thêm tầng làm thay đổi năng lực biểu diễn và cách tối ưu, nhưng hiệu quả còn phụ thuộc vào dữ liệu, kiến trúc, hàm mất mát, quy trình huấn luyện và điều chuẩn. Mạng quá lớn có thể học cả nhiễu, tiêu tốn tài nguyên, khó huấn luyện hoặc khái quát kém.

Đặc biệt với dữ liệu bảng quy mô vừa và nhỏ, các mô hình cây tăng cường hoặc hồi quy có thể là đường chuẩn mạnh, nhanh và dễ kiểm tra. Với ảnh, lời nói hoặc văn bản có nhiều cấu trúc và dữ liệu phù hợp, mạng sâu thường có lợi thế nhờ khả năng học biểu diễn trực tiếp. **Loại dữ liệu và kết quả thực nghiệm** mới là cơ sở lựa chọn mô hình.

## 5. Thí nghiệm nhỏ: cùng dữ liệu, ba cách xử lý

Thí nghiệm sau dùng bộ `digits` trong scikit-learn: ảnh chữ số viết tay \(8\times8\), 10 nhãn từ 0 đến 9. Chúng ta giữ nguyên phép chia tập huấn luyện/kiểm tra và dùng ba cách tiếp cận:

1. **Đặc trưng thủ công + hồi quy logistic:** lấy trung bình ô \(2\times2\), trung bình theo hàng và cột, sau đó học bộ phân loại tuyến tính.
2. **PCA + hồi quy logistic:** PCA học phép chiếu 64 chiều xuống 20 chiều từ tập huấn luyện; bộ phân loại học trên biểu diễn ấy.
3. **MLP hai tầng ẩn:** mạng `64 → 64 → 32 → 10` học các phép biến đổi phi tuyến cùng bộ phân loại bằng dữ liệu có nhãn.

> **Mục đích:** quan sát sự khác nhau về cách tạo đặc trưng và kết quả thực tế, không nhằm chứng minh kiến trúc nào luôn thắng. Ví dụ dùng MLP nhỏ cho phép chạy trên CPU; thí nghiệm CNN với ảnh độ phân giải cao sẽ phù hợp hơn để nghiên cứu sâu cấu trúc không gian của ảnh.

### 5.1. Mã Python có thể chạy

Cài `scikit-learn` và `numpy`, rồi chạy đoạn mã sau. `Pipeline` đảm bảo các bước học như chuẩn hóa và PCA chỉ được `fit` trên dữ liệu huấn luyện, tránh rò rỉ thông tin từ tập kiểm tra.

```python
import numpy as np
from sklearn.datasets import load_digits
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


def dac_trung_thu_cong(x):
    """32 đặc trưng được định nghĩa trước cho mỗi ảnh 8x8."""
    anh = x.reshape(-1, 8, 8)
    # 16 trung bình từ lưới 4x4, mỗi ô gộp 2x2 điểm ảnh.
    o = anh.reshape(-1, 4, 2, 4, 2).mean(axis=(2, 4))
    theo_hang = anh.mean(axis=2)  # 8 giá trị
    theo_cot = anh.mean(axis=1)   # 8 giá trị
    return np.concatenate(
        [o.reshape(-1, 16), theo_hang, theo_cot], axis=1
    )


x, y = load_digits(return_X_y=True)
x_train, x_test, y_train, y_test = train_test_split(
    x, y, test_size=0.25, random_state=42, stratify=y
)

mo_hinh = {
    "ML - đặc trưng thủ công": Pipeline([
        ("dac_trung", FunctionTransformer(dac_trung_thu_cong)),
        ("chuan_hoa", StandardScaler()),
        ("phan_loai", LogisticRegression(max_iter=3000)),
    ]),
    "Học biểu diễn - PCA": Pipeline([
        ("chuan_hoa", StandardScaler()),
        ("pca", PCA(n_components=20, random_state=42)),
        ("phan_loai", LogisticRegression(max_iter=3000)),
    ]),
    "Học sâu - MLP 2 tầng ẩn": Pipeline([
        ("chuan_hoa", StandardScaler()),
        ("mang", MLPClassifier(
            hidden_layer_sizes=(64, 32),
            activation="relu",
            max_iter=500,
            random_state=42,
        )),
    ]),
}

for ten, model in mo_hinh.items():
    model.fit(x_train, y_train)
    du_doan = model.predict(x_test)
    acc = accuracy_score(y_test, du_doan)
    f1 = f1_score(y_test, du_doan, average="macro")
    print(f"{ten:30s} | accuracy={acc:.3f} | macro-F1={f1:.3f}")
```

Các con số được **in ra khi thực sự chạy chương trình**; bài học không giả định trước mô hình nào đạt độ chính xác cao nhất. Một lần chia dữ liệu và một hạt giống ngẫu nhiên chưa đủ để kết luận mô hình này ưu việt hơn mô hình khác.

### 5.2. Đọc kết quả theo đúng câu hỏi nghiên cứu

| Quan sát | Câu hỏi cần đặt ra |
|---|---|
| Hồi quy logistic trên đặc trưng thủ công hoạt động tốt | Các thống kê nét do con người định nghĩa đã giữ lại thông tin hữu ích nào? |
| PCA đạt kết quả khác với đặc trưng thủ công | Phép chiếu được học từ dữ liệu giữ lại hoặc làm mất thông tin gì? |
| MLP đạt kết quả cao hoặc thấp hơn | Lợi ích từ biến đổi phi tuyến có bù được chi phí tối ưu và nguy cơ quá khớp không? |
| Accuracy và macro-F1 khác biệt | Hiệu năng có đồng đều giữa các chữ số hay bị ảnh hưởng bởi nhãn khó/ít mẫu? |

Để so sánh nghiêm túc hơn, hãy cố định cùng tập kiểm tra, tạo tập validation hoặc dùng cross-validation trên dữ liệu huấn luyện, chọn siêu tham số **chỉ** từ dữ liệu huấn luyện/validation, lặp lại với nhiều hạt giống và báo cáo trung bình kèm độ phân tán. Nếu so sánh chi phí, ghi nhận thêm thời gian huấn luyện, số tham số và bộ nhớ. Tập kiểm tra chỉ dùng cho đánh giá cuối cùng sau khi lựa chọn mô hình.

Trong thí nghiệm này, cách tiếp cận dùng PCA học một biểu diễn **không giám sát** để phục vụ bộ phân loại **có giám sát**. MLP học cả biểu diễn và bộ phân loại theo nhãn. Hai cách học này khác nhau về tín hiệu huấn luyện, không chỉ về độ sâu kiến trúc.

## 6. Những nhầm lẫn phổ biến

**“Học sâu khác hẳn học máy.”** Sai. Học sâu là một nhóm phương pháp trong học máy. So sánh “học máy so với học sâu” trong thực tế thường là cách nói tắt của “các mô hình ML truyền thống so với mạng sâu”, không phải hai tập hợp loại trừ nhau.

**“Hễ hệ thống tự học trọng số thì là học biểu diễn.”** Chưa đủ. Hồi quy logistic học trọng số phân loại nhưng không nhất thiết học một không gian biểu diễn trung gian. Cần xem mô hình có học phép mã hóa dữ liệu \(\phi(x)\) phục vụ nhiệm vụ hay không.

**“Học biểu diễn bắt buộc là học sâu.”** Sai. PCA, phân rã ma trận và một số mô hình nông vẫn học được biểu diễn.

**“Thêm tầng luôn tăng độ chính xác.”** Sai. Độ sâu tăng có thể làm bài toán tối ưu khó hơn hoặc tăng quá khớp. Cần so sánh trên dữ liệu chưa dùng để huấn luyện và dưới các điều kiện thực nghiệm rõ ràng.

**“Học sâu không cần kiến thức miền.”** Sai. Dù giảm công sức tạo đặc trưng thủ công, ta vẫn phải hiểu dữ liệu, nhãn, tiền xử lý, chọn kiến trúc phù hợp, xây dựng phép đánh giá và phát hiện sai lệch dữ liệu.

**“Embedding luôn dễ diễn giải.”** Sai. Các chiều của embedding đã học có thể hữu ích về mặt dự đoán nhưng không nhất thiết tương ứng với những khái niệm riêng lẻ, dễ đặt tên.

## 7. Tự kiểm tra kiến thức

**Câu 1.** Một hệ thống nhận dữ liệu giao dịch, dùng các cột chuyên gia thiết kế rồi huấn luyện cây quyết định dự đoán gian lận. Hệ thống chắc chắn thuộc nhóm nào?

**Câu 2.** Một nhóm dùng PCA để nén tín hiệu cảm biến thành 10 thành phần, rồi dùng hồi quy tuyến tính dự báo mức tiêu thụ điện. Bước nào học biểu diễn? Có bắt buộc là học sâu không?

**Câu 3.** Một bộ mã hóa Transformer đã tiền huấn luyện tạo embedding văn bản; chỉ bộ phân loại logistic phía sau được huấn luyện cho bài toán mới. Hệ thống có sử dụng học sâu không? Phần nào đang được cập nhật?

**Câu 4.** Trên một tập dữ liệu nhỏ, mạng 8 tầng kém hơn rừng ngẫu nhiên. Kết quả đó có phủ nhận khả năng học biểu diễn của mạng sâu không? Cần kiểm tra thêm điều gì?

### Gợi ý tự đối chiếu

1. **Học máy.** Không thể kết luận hệ thống đang học biểu diễn trung gian hay dùng học sâu chỉ từ mô tả ấy.
2. **PCA** học phép chiếu biểu diễn từ dữ liệu. Không cần mạng sâu; bộ dự báo cuối là hồi quy tuyến tính.
3. **Có sử dụng biểu diễn do học sâu học được.** Trong cấu hình đóng băng encoder, chỉ tham số bộ phân loại logistic thay đổi trên bài toán mới; encoder giữ nguyên.
4. **Không.** Kết quả phụ thuộc tập dữ liệu, cách chia train/validation/test, kiến trúc, số tham số, siêu tham số, điều chuẩn, ngân sách tối ưu và độ ổn định qua nhiều lần chạy.

## 8. Ghi nhớ để học các bài tiếp theo

- **Học máy** trả lời câu hỏi rộng: *mô hình học quy luật từ dữ liệu như thế nào?*
- **Học biểu diễn** tập trung vào câu hỏi: *mô hình học cách mã hóa dữ liệu thành đặc trưng hữu ích như thế nào?*
- **Học sâu** tập trung vào câu hỏi: *nhiều tầng biến đổi học các biểu diễn nối tiếp nhau và cùng được tối ưu như thế nào?*

Khi nghiên cứu một kiến trúc mới, hãy luôn làm rõ: **đầu vào được biểu diễn ra sao, phần nào được học, tín hiệu học đến từ đâu, bao nhiêu tầng thực sự tham gia biến đổi, và việc đánh giá được thực hiện trên dữ liệu nào**. Những câu hỏi này giúp so sánh công bằng mô hình cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
