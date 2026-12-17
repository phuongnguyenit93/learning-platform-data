# Biểu diễn bag-of-words và TF-IDF cho phân tích nội dung

Một ứng dụng đặt chỗ lưu trú nhận nhiều phản hồi từ người dùng: “Không đăng nhập được”, “Tôi cần hoàn tiền”, “Thanh toán bị lỗi”, “Chờ hoàn tiền quá lâu”. Đội DATA_ANALYTICS muốn biến những câu chữ không đồng nhất thành **dữ liệu có cấu trúc** để tìm chủ đề phổ biến, nhóm phản hồi giống nhau, phân loại nội dung và ưu tiên cải tiến trải nghiệm. Máy tính không thể trực tiếp tính tương quan, mô hình phân loại hay cosine similarity giữa những câu thô theo cách nó tính trên các cột số. Ta cần **biểu diễn văn bản thành vector**.

Hai biểu diễn nền tảng là **bag-of-words (BoW)** và **term frequency–inverse document frequency (TF-IDF)**:

- **BoW:** mỗi văn bản là một vector số lần xuất hiện hoặc cờ hiện diện của các từ/cụm từ trong từ điển.
- **TF-IDF:** vẫn sử dụng một hệ trục từ vựng, nhưng gán trọng số lớn hơn cho từ có tính phân biệt hơn trong **tập văn bản được fit**, và có thể chuẩn hóa vector theo độ dài.

Chúng dễ giải thích, xử lý hiệu quả trên ma trận thưa và thường là baseline tốt cho truy hồi tài liệu, khám phá nội dung, phân loại ticket hoặc đánh giá các biến thể mô hình. Tuy nhiên, BoW và TF-IDF **không hiểu ngữ nghĩa như con người**: hai câu không chia sẻ từ có thể cùng ý, phủ định dễ bị hiểu sai nếu tiền xử lý bất cẩn, và kết quả chịu ảnh hưởng rất lớn của cách tách từ tiếng Việt, bộ từ vựng và thời điểm fit.

Bài **“Biểu diễn bag-of-words và TF-IDF cho phân tích nội dung”** thuộc chương **Phân tích văn bản** của module **DATA_ANALYTICS**. Ta đi từ câu hỏi kinh doanh → định nghĩa dữ liệu → tiền xử lý tiếng Việt → lập ma trận BoW → tính IDF và TF-IDF bằng công thức → đo độ tương tự → xây pipeline Python/scikit-learn trên 18 phản hồi tổng hợp → đánh giá, kiểm tra leakage và đưa ra khuyến nghị.

> **Toàn bộ phản hồi, nhãn, tài khoản giả định và con số trong bài đều do bài học dựng để minh họa**, không được lấy từ ticket, chat, khách hàng hay dữ liệu nội bộ nào. Ví dụ 18 phản hồi dùng ba nhãn nhu cầu **thanh_toán**, **hoàn_tiền** và **đăng_nhập**, không phải một taxonomy hay kết quả phân loại đã được công ty phê duyệt. Các ô Python là bài thực hành và assertions để người học/STEP 6 tự xác minh; **không có mã Python, Gradle hay Content QA chuyên môn được chạy trong lượt viết Markdown này**.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Mô tả cách chuyển **một văn bản thành vector có cùng chiều từ vựng** với các văn bản khác.
2. Phân biệt **document**, **token**, **term**, **vocabulary**, **count**, **document frequency** và **term frequency**.
3. Tính BoW counts bằng tay và bằng `CountVectorizer`.
4. Phân biệt count BoW với **binary BoW** và các biến thể n-gram.
5. Hiểu tính **thưa/sparse**, độ lớn vocabulary và lý do không luôn chuyển ma trận thành dense.
6. Tính **smoothed IDF** theo đúng công thức triển khai của scikit-learn.
7. Tính **TF-IDF thô** và giải thích sự khác biệt với **TF-IDF chuẩn hóa L2**.
8. Tính **cosine similarity** và giải thích khi nào độ tương tự từ vựng hữu ích.
9. Nêu rủi ro của **token hóa tiếng Việt bằng khoảng trắng** vì từ nhiều âm tiết.
10. Thực hiện **Unicode normalization**, casefold, tách từ/cụm thuật ngữ, bảo toàn dấu tiếng Việt và phủ định.
11. Thiết kế xử lý **PII, URL, số điện thoại** trước khi vector hóa, đồng thời nhận biết regex không đủ làm hệ thống ẩn danh hoàn chỉnh.
12. Dựng tập ticket tổng hợp có nhãn, **split theo thời gian và theo khách hàng**, không để cùng người dùng xuất hiện hai phía.
13. Fit vocabulary, IDF và model **chỉ trên tập train**, dùng `transform` cho validation/test.
14. So BoW, binary BoW và TF-IDF qua frequency audit, IDF và nearest neighbors.
15. Xây pipeline TF-IDF + logistic regression để thực hành phân loại ý định ở mức baseline.
16. Đánh giá bằng confusion matrix, per-class precision/recall/F1, macro-F1 và phân tích lỗi; không chỉ xem accuracy.
17. Phân biệt **lexical similarity**, **semantic similarity**, **classification confidence** và **tác động kinh doanh**.
18. Lập kiểm soát **temporal drift, OOV, zero vectors, tokenization failure, dữ liệu nhạy cảm, bias và human review**.

## 2. Đơn vị phân tích: văn bản nào là một quan sát?

### 2.1. Hợp đồng dữ liệu

Ví dụ nghiệp vụ: phân loại **chủ đề chính** của một phản hồi/ticket do người dùng gửi. Một dòng là **một phản hồi được tạo tại thời điểm nhất định**, không mặc nhiên là một khách hàng duy nhất.

| Trường | Ý nghĩa | Quy tắc bài học |
| --- | --- | --- |
| `message_id` | Khóa định danh một phản hồi | Độc nhất trên 18 dòng |
| `user_id` | Người gửi giả định | 9 user, mỗi người 2 phản hồi |
| `created_at_utc` | Thời điểm phản hồi | Train tháng 10/2026; test tháng 11/2026 |
| `text_raw` | Nội dung phản hồi | Tiếng Việt giả định, không PII thật |
| `intent_label` | Chủ đề chính do người gắn nhãn giả định | Một trong ba nhãn |
| `text_clean` | Nội dung sau tiền xử lý đã version | Fit bằng code deterministic |
| `split` | Train hay test | 12 train, 6 test; không trùng user |
| `preprocess_version` | Quy tắc xử lý từ/cụm từ | Bảo toàn khi train và inference |
| `model_version` | Cấu hình vectorizer và classifier | Được xác định trong pipeline |

**Không lấy một ticket nhiều tin nhắn** rồi tùy tiện chia từng tin thành nhiều nhãn độc lập khi mục tiêu là xử lý ticket: nhiều câu của cùng ticket/user có thể lặp thông tin, làm sai trọng số và gây **train/test leakage** nếu cùng cuộc hội thoại nằm ở cả hai phía.

Đối với dữ liệu thật, trước khi fit còn cần xác nhận timezone, bản ghi bị trùng do retry, text đã bị chỉnh sửa, nhãn do ai gắn và có nhãn **multi-label** không. Nhãn “thanh toán” và “hoàn tiền” có thể cùng xuất hiện trong một ticket; bài giả định **primary intent độc nhất** để dễ minh họa, không cho rằng sản phẩm thật luôn có một nhãn.

### 2.2. Ba lớp của vấn đề

1. **Đại diện (representation):** biến nội dung thành vector số bằng BoW/TF-IDF.
2. **Bài toán phân tích:** dùng vector để đếm từ, nhóm phản hồi, đo tương tự hay huấn luyện classifier.
3. **Quyết định:** team có thể dùng kết quả để **tổng hợp xu hướng nhu cầu** hoặc **gợi ý hàng đợi xử lý**, nhưng chưa tự động phê duyệt hoàn tiền, khóa tài khoản hay gán nguyên nhân nếu không có xác nhận nghiệp vụ và kiểm soát lỗi.

**Vector hóa không tự kiểm định giả thuyết hoặc chứng minh nhân quả.** Nếu phản hồi “hoàn tiền” tăng sau một bản phát hành ứng dụng, phân tích văn bản giúp nhận diện tín hiệu; kết luận bản phát hành **gây ra** sự tăng đó vẫn cần đối chứng, measurement checks và causal design.

## 3. Bag-of-words: mỗi từ là một tọa độ

### 3.1. Từ văn bản sang từ điển và ma trận

Giả sử ba tài liệu đã được tách từ và các cụm tiếng Việt được nối bằng dấu gạch dưới:

| Document ID | Văn bản đã token hóa | Ý nghĩa giả định |
| --- | --- | --- |
| **d0** | `đặt_phòng lỗi lỗi` | Một booking gặp lỗi hai lần được nhắc |
| **d1** | `đặt_phòng hoàn_tiền` | Booking liên quan hoàn tiền |
| **d2** | `hoàn_tiền chậm` | Hoàn tiền chậm |

Ở ví dụ này, `đặt_phòng` và `hoàn_tiền` là **một term**, không phải hai từ riêng. Từ vựng gồm **4 terms**. Chọn thứ tự từ vựng cố định:

\[
V=[\text{chậm},\text{hoàn\_tiền},\text{lỗi},\text{đặt\_phòng}].
\]

Ma trận **count BoW**, hàng là tài liệu, cột là term:

| Document | chậm | hoàn_tiền | lỗi | đặt_phòng |
| --- | ---: | ---: | ---: | ---: |
| **d0** | 0 | 0 | **2** | **1** |
| **d1** | 0 | **1** | 0 | **1** |
| **d2** | **1** | **1** | 0 | 0 |

Đây là ma trận \(X\in\mathbb R^{3\times4}\). Công thức:

\[
\boxed{
X_{dj}=\#\{\text{term }j\text{ xuất hiện trong document }d\}.
}
\]

**Count** cho biết “lỗi” được lặp hai lần trong d0; **không biết** lần nhắc ấy là bực bội, phủ định hay trích dẫn lời người khác.

### 3.2. Binary BoW, count BoW, n-gram

| Biến thể | Vector d0 minh họa | Ý nghĩa |
| --- | --- | --- |
| **Count BoW** | `[0,0,2,1]` | Lưu số lần term xuất hiện |
| **Binary BoW** | `[0,0,1,1]` | Chỉ ghi term có/không |
| **Unigram** | “đặt_phòng”, “lỗi” | Một term tại một vị trí |
| **Bigram** | “đặt_phòng lỗi”, “lỗi lỗi” | Hai terms liên tiếp |
| **Unigram+bigram** | Kết hợp cả hai | Giữ một phần ngữ cảnh gần |

BoW **bỏ qua thứ tự tổng quát**: “khách hủy đặt phòng” và “đặt phòng hủy khách” có thể có counts giống nhau dù nghĩa khác. N-grams giữ **thứ tự trong cửa sổ ngắn**, ví dụ “không đăng_nhập” khác “đăng_nhập”, nhưng vocab phình nhanh và các biến thể cách viết tạo features khác nhau.

**Không mặc định bỏ stop words “không”, “chưa”, “đã”**: trong phân tích ticket, phủ định **không thanh toán được** khác với **đã thanh toán**. Loại từ chỉ vì “xuất hiện thường xuyên” có thể làm đảo ý nghĩa.

### 3.3. Vì sao thường dùng sparse matrix?

Với 100.000 phản hồi và từ vựng 50.000 terms, nếu dense float64:

\[
\boxed{
100.000\times50.000\times8
=40.000.000.000\text{ bytes}\approx40\text{ GB (thập phân)}.
}
\]

Đa số một phản hồi ngắn chỉ chứa vài chục terms, nên hàng có rất nhiều số **0**. `CountVectorizer`, `TfidfVectorizer` trả về sparse CSR mặc định, lưu các giá trị khác 0 cùng indices/indptr, giúp tiết kiệm rất nhiều bộ nhớ.

**Không ép `toarray()` với corpus lớn.** Bài chỉ chuyển sang dense trong **bộ ví dụ 3×4** để học công thức; với dữ liệu thật, dùng sparse operations, nnz/density và sampling có giới hạn.

### 3.4. Những thứ BoW không tự giải quyết

- **Từ đồng nghĩa:** “trả lại tiền” và “hoàn tiền” có thể không chia sẻ unigram đủ mạnh.
- **Từ đa nghĩa:** “phòng” có thể là căn phòng, phòng chống hoặc bộ phận.
- **Dấu tiếng Việt:** “ma” khác “má”, “mạ”; xóa dấu làm mất thông tin.
- **Từ ghép:** “đăng nhập”, “thanh toán”, “đặt phòng” thường có nhiều âm tiết.
- **Phủ định, mỉa mai, quan hệ xa:** cùng từ vựng không có nghĩa cùng ý.
- **Out-of-vocabulary (OOV):** từ mới không có trong train bị bỏ qua khi transform.
- **Length effect:** văn bản dài có counts lớn hơn; TF-IDF L2 normalization chỉ giảm một phần chênh độ dài.

## 4. TF-IDF: điều chỉnh mức độ phân biệt của terms

### 4.1. Term frequency và document frequency là hai đại lượng khác

Với một term \(w\):

- \(tf(w,d)\): số lần \(w\) xuất hiện **trong document \(d\)** ở triển khai thô mặc định.
- \(df(w)\): số documents có **ít nhất một lần \(w\)**; không cộng tất cả số lần term xuất hiện.

Ví dụ mini corpus:

| Term | \(tf\) trong d0 | \(df\) trên ba tài liệu |
| --- | ---: | ---: |
| chậm | 0 | **1** |
| hoàn_tiền | 0 | **2** |
| lỗi | **2** | **1** |
| đặt_phòng | **1** | **2** |

Term “lỗi” được nhắc **hai lần trong d0**, nhưng chỉ xuất hiện trong **một document**, nên \(df(\mathrm{lỗi})=1\), **không phải 2**.

### 4.2. IDF làm trơn theo scikit-learn

Một công thức thường thấy trong sách là \(\ln(N/df)\). Để đối soát chính xác với cấu hình **`TfidfVectorizer(smooth_idf=True)` của scikit-learn**, ta dùng:

\[
\boxed{
idf(w)=
\ln\!\left(\frac{1+N}{1+df(w)}\right)+1.
}
\]

Ở đây \(N=3\) documents. Kết quả:

\[
\boxed{
\begin{aligned}
df=1:&\quad idf=\ln(4/2)+1
\approx1{,}693147,\\
df=2:&\quad idf=\ln(4/3)+1
\approx1{,}287682.
\end{aligned}
}
\]

Từ **ít xuất hiện theo document** được trọng số cao hơn, vì có thể phân biệt những văn bản mà các từ phổ biến không phân biệt được. Đây là **độ hiếm trong tập tài liệu train**, **không phải** xác suất một term mang nghĩa quan trọng về nghiệp vụ.

**Không dùng IDF lớn làm tiêu chí “từ này cấp bách”**: tên riêng, mã OTP, số hợp đồng, lỗi đánh máy, dữ liệu cá nhân hoặc token do pipeline tạo ra cũng có thể rất hiếm. Cần PII/quality controls và đánh giá có mục tiêu.

### 4.3. TF-IDF thô và chuẩn hóa L2

Với TF thô:

\[
\boxed{
tfidf_{\mathrm{raw}}(w,d)
=tf(w,d)\times idf(w).
}
\]

Trong d0 có “lỗi” hai lần, “đặt_phòng” một lần:

\[
\boxed{
TFIDF_{\mathrm{raw}}(d0)
=[0,\ 0,\ 2(1{,}693147),\ 1{,}287682]
}
\]

tức:

\[
\boxed{
[0,\ 0,\ 3{,}386294,\ 1{,}287682].
}
\]

Mặc định `TfidfVectorizer(norm="l2")` chuẩn hóa mỗi hàng:

\[
\boxed{
\hat{x}_{dj}
=\frac{x_{dj}}{\sqrt{\sum_{k}x_{dk}^2}}
\quad\text{khi }\|x_d\|_2>0.
}
\]

Kết quả xấp xỉ:

| Document | chậm | hoàn_tiền | lỗi | đặt_phòng |
| --- | ---: | ---: | ---: | ---: |
| **d0** | 0 | 0 | **0,934702** | **0,355432** |
| **d1** | 0 | **0,707107** | 0 | **0,707107** |
| **d2** | **0,795961** | **0,605349** | 0 | 0 |

**Đừng trộn** giá trị TF-IDF thô như **3,386** với TF-IDF normalized **0,935** rồi cho rằng scikit-learn tính sai. Chúng khác **chế độ normalization**.

### 4.4. Các lựa chọn ảnh hưởng tới kết quả

| Tham số | Ý nghĩa | Cần chú ý |
| --- | --- | --- |
| `use_idf=True` | Có nhân IDF | Nếu False, gần TF-normalized |
| `smooth_idf=True` | Dùng \(1+N,1+df\) | Phải công bố nếu làm bài tính tay |
| `norm="l2"` | Chuẩn hóa hàng về norm 1 | Zero rows vẫn norm 0 |
| `norm=None` | Giữ trọng số thô | Độ dài ảnh hưởng độ lớn vector |
| `sublinear_tf=True` | \(tf\to1+\log(tf)\) cho count dương | Không còn bằng 2×IDF khi term lặp hai lần |
| `binary=True` trong CountVectorizer | Chỉ hiện diện | Không giữ số lần lặp term |
| `min_df` | Bỏ terms quá hiếm theo **train df** | Có thể xóa tên lỗi mới/rare alerts |
| `max_df` | Bỏ terms quá phổ biến theo train | Có thể xóa terms nghiệp vụ |
| `max_features` | Giới hạn kích thước vocab | Feature selection phải fit train-only |
| `ngram_range=(1,2)` | Unigrams + bigrams | Tăng features và dữ liệu cần thiết |
| `token_pattern` | Xác định token hợp lệ | Quan trọng cho tiếng Việt/underscore |
| `lowercase` | Chuẩn hóa hoa/thường | Bị bỏ qua khi đã preprocessor xử lý |
| `strip_accents` | Loại dấu Unicode nếu bật | **Không nên mặc định bật cho tiếng Việt** |

**IDF được tính từ corpus dùng để fit**; chỉ cần thêm/bớt documents, tính IDF có thể đổi. Vì vậy TF-IDF scores của hai vectorizers fit trên hai corpora khác nhau **không so trực tiếp** như các điểm số cùng một thang nếu vocabulary/IDF khác.

## 5. Cosine similarity để tìm phản hồi có từ vựng tương tự

Với hai vector không-zero \(u,v\):

\[
\boxed{
\cos(u,v)
=\frac{u^\top v}{\|u\|_2\|v\|_2}.
}
\]

Với TF-IDF **không âm, chuẩn L2**, cosine nằm trong \([0,1]\) và bằng dot product. Ở ví dụ ba tài liệu:

| Cặp | Cosine TF-IDF L2 | Vì sao |
| --- | ---: | --- |
| **d0–d1** | **≈0,251329** | Chỉ chung “đặt_phòng” |
| **d1–d2** | **≈0,428046** | Chỉ chung “hoàn_tiền” |
| **d0–d2** | **0** | Không có term chung |

d1 gần d2 hơn d0 theo **từ vựng và trọng số trong corpus này**. Không suy “hoàn tiền” là vấn đề nghiêm trọng hơn “đặt phòng”, cũng không kết luận cặp có cosine0 **khác nghĩa hoàn toàn**.

**Cosine similarity không phải xác suất một ticket có cùng nhãn.** Nếu cần phân loại có nhãn, phải đánh giá classifier. Nếu cần semantic retrieval, một baseline TF-IDF tốt để so với sentence embeddings, nhưng cần đánh giá relevance trên dữ liệu gắn nhãn và chú ý chi phí/latency/privacy.

### 5.1. BoW/TF-IDF hữu ích cho bài toán nào?

| Bài toán | Dùng biểu diễn để làm gì? | Metric/kiểm soát |
| --- | --- | --- |
| Đếm thuật ngữ | Top terms theo corpus/segment/time | Count vs df, stopword/PII audit |
| Tìm feedback gần nhau | Cosine nearest neighbors | Relevance@k, nhóm theo customer/thread |
| Gợi ý phân loại intent | Linear classifier trên sparse vectors | Macro-F1, per-class recall, confusion |
| Khám phá chủ đề | Clustering, NMF/LSA với vectorizers | Topic coherence, analyst review |
| Theo dõi phản hồi theo tháng | Count/tỷ lệ nhóm từ vựng hoặc dự đoán nhãn | Sample mix, drift, reporting uncertainty |
| Phát hiện spike thuật ngữ | So term frequency theo thời gian | Denominator/mùa vụ, tracking breaks |
| Tìm các phản hồi tương tự lỗi hiện tại | Query vector so training index | OOV, tokenization, privacy, human triage |

Không gọi token “hoàn_tiền” tăng là bằng chứng chính sách mới **gây ra** sự tăng ấy; cần kiểm tra mix sản phẩm, thay đổi tracking, data availability và nghiên cứu nguyên nhân.

## 6. Thực hành Python A: đối soát BoW, IDF và cosine trên ba câu

Dùng **Python 3, NumPy, pandas và scikit-learn**. Các đoạn mã được thiết kế chạy theo thứ tự trong notebook; dữ liệu là **synthetic**, không cần mạng/file ngoài.

### Ô 1 — Tạo mini corpus và khóa thứ tự từ vựng

~~~python
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import (
    CountVectorizer,
    TfidfVectorizer,
)
from sklearn.metrics.pairwise import cosine_similarity

mini_docs = [
    "đặt_phòng lỗi lỗi",
    "đặt_phòng hoàn_tiền",
    "hoàn_tiền chậm",
]
mini_ids = ["d0","d1","d2"]
expected_vocab = [
    "chậm","hoàn_tiền","lỗi","đặt_phòng",
]

assert len(mini_docs) == 3
assert len(mini_ids) == len(mini_docs)
assert all(isinstance(s,str) and s for s in mini_docs)
print(pd.DataFrame({
    "document_id":mini_ids,
    "text":mini_docs,
}).to_string(index=False))
~~~

**Lưu ý:** mini corpus **đã được tách cụm từ** bằng underscore để học phép vector hóa; không suy scikit-learn có khả năng tự hiểu “hoàn tiền” là một từ ghép trong văn bản thô tiếng Việt.

### Ô 2 — CountVectorizer và ma trận BoW khớp bảng tính tay

~~~python
bow_vectorizer = CountVectorizer(
    lowercase=False,
    token_pattern=r"(?u)\b\w+\b",
)
X_bow = bow_vectorizer.fit_transform(mini_docs)
vocab_bow = bow_vectorizer.get_feature_names_out()
expected_counts = np.array([
    [0,0,2,1],
    [0,1,0,1],
    [1,1,0,0],
],dtype=np.int64)

assert X_bow.shape == (3,4)
assert vocab_bow.tolist() == expected_vocab
np.testing.assert_array_equal(
    X_bow.toarray(),expected_counts
)
assert X_bow.nnz == 6

print(pd.DataFrame(
    X_bow.toarray(),
    columns=vocab_bow,index=mini_ids,
).to_string())
~~~

Chuyển `toarray()` ở đây chỉ an toàn vì ma trận có **3×4 phần tử**. Với hàng trăm nghìn phản hồi, giữ sparse CSR và đo `nnz`, không ép dense.

### Ô 3 — Binary BoW và n-grams giữ một phần ngữ cảnh gần

~~~python
binary_vectorizer = CountVectorizer(
    lowercase=False,
    token_pattern=r"(?u)\b\w+\b",
    binary=True,
)
X_binary = binary_vectorizer.fit_transform(mini_docs)

np.testing.assert_array_equal(
    X_binary.toarray(),
    np.array([
        [0,0,1,1],
        [0,1,0,1],
        [1,1,0,0],
    ]),
)

ngram_vectorizer = CountVectorizer(
    lowercase=False,
    token_pattern=r"(?u)\b\w+\b",
    ngram_range=(1,2),
)
X_ngram = ngram_vectorizer.fit_transform(mini_docs)
ngram_terms = set(
    ngram_vectorizer.get_feature_names_out()
)
assert X_ngram.shape[0] == 3
assert X_ngram.shape[1] > X_bow.shape[1]
assert "đặt_phòng lỗi" in ngram_terms
assert "lỗi lỗi" in ngram_terms
assert "hoàn_tiền chậm" in ngram_terms

print({
    "unigram_vocabulary_size":X_bow.shape[1],
    "unigram_bigram_vocabulary_size":X_ngram.shape[1],
})
~~~

Binary BoW không còn phân biệt “lỗi” xuất hiện một hay hai lần. Bigrams thêm thứ tự gần, nhưng cũng sinh thêm từ vựng và tăng nguy cơ sparse/overfitting.

### Ô 4 — Tính document frequencies và IDF bằng tay

~~~python
N = X_bow.shape[0]
df_terms = np.asarray(
    (X_bow > 0).sum(axis=0)
).reshape(-1)
manual_idf = (
    np.log(
        (1+N)/(1+df_terms)
    ) + 1
)
expected_df = np.array([1,2,1,2])
expected_idf = np.array([
    1+np.log(2),
    1+np.log(4/3),
    1+np.log(2),
    1+np.log(4/3),
])

np.testing.assert_array_equal(
    df_terms,expected_df
)
np.testing.assert_allclose(
    manual_idf,expected_idf,
    atol=1e-12,
)
assert np.isclose(manual_idf[0],1.69314718056)
assert np.isclose(manual_idf[1],1.28768207245)
assert df_terms[2] == 1  # "lỗi" dù d0 lặp 2 lần

print(pd.DataFrame({
    "term":vocab_bow,
    "document_frequency":df_terms,
    "smoothed_idf":manual_idf,
}).round(6).to_string(index=False))
~~~

**IDF là document-frequency-based**, không đếm token tổng. Cụm “lỗi” xuất hiện hai lần trong d0 nhưng chỉ ở một tài liệu, nên IDF của nó cao hơn “đặt_phòng” có trong hai tài liệu.

### Ô 5 — Đối soát TF-IDF thô và chuẩn hóa L2

~~~python
X_counts_dense = X_bow.toarray().astype(float)
manual_raw_tfidf = (
    X_counts_dense * manual_idf.reshape(1,-1)
)

tfidf_no_norm = TfidfVectorizer(
    lowercase=False,
    token_pattern=r"(?u)\b\w+\b",
    smooth_idf=True,
    use_idf=True,
    sublinear_tf=False,
    norm=None,
)
X_tfidf_raw = tfidf_no_norm.fit_transform(
    mini_docs
)
assert tfidf_no_norm.get_feature_names_out().tolist() == (
    expected_vocab
)
np.testing.assert_allclose(
    tfidf_no_norm.idf_,manual_idf,
)
np.testing.assert_allclose(
    X_tfidf_raw.toarray(),manual_raw_tfidf,
)
np.testing.assert_allclose(
    manual_raw_tfidf[0],
    [0,0,3.38629436112,1.28768207245],
    atol=1e-8,
)

manual_norm = np.linalg.norm(
    manual_raw_tfidf,axis=1,keepdims=True
)
manual_l2 = manual_raw_tfidf / manual_norm

tfidf_l2 = TfidfVectorizer(
    lowercase=False,
    token_pattern=r"(?u)\b\w+\b",
    smooth_idf=True,
    use_idf=True,
    sublinear_tf=False,
    norm="l2",
)
X_tfidf_l2 = tfidf_l2.fit_transform(
    mini_docs
)
np.testing.assert_allclose(
    X_tfidf_l2.toarray(),manual_l2,
    atol=1e-12,
)
np.testing.assert_allclose(
    np.linalg.norm(
        X_tfidf_l2.toarray(),axis=1
    ),
    [1,1,1],
)

print(pd.DataFrame(
    X_tfidf_l2.toarray(),
    index=mini_ids,columns=expected_vocab,
).round(6).to_string())
~~~

Cùng dữ liệu, **norm=None** có TF-IDF “lỗi” ở d0 là ≈3,386; **norm=L2** đưa nó về ≈0,935. Nếu không ghi tham số, một phép so TF-IDF trong báo cáo rất dễ sai vì các normalization conventions khác nhau.

### Ô 6 — Cosine similarity và retrieval nhỏ

~~~python
cosine_matrix = cosine_similarity(
    X_tfidf_l2
)
assert cosine_matrix.shape == (3,3)
np.testing.assert_allclose(
    np.diag(cosine_matrix),np.ones(3)
)
np.testing.assert_allclose(
    cosine_matrix,
    cosine_matrix.T,
)
assert np.isclose(
    cosine_matrix[0,1],
    0.2513287082708997,
    atol=1e-9,
)
assert np.isclose(
    cosine_matrix[1,2],
    0.42804603506311856,
    atol=1e-9,
)
assert np.isclose(cosine_matrix[0,2],0.0)
assert cosine_matrix[1,2] > cosine_matrix[0,1]

print(pd.DataFrame(
    cosine_matrix,
    index=mini_ids,columns=mini_ids,
).round(6).to_string())
~~~

D0–d2 không chia sẻ từ vựng nên cosine=0 trong mini corpus. **Không** có nghĩa hai câu chắc chắn không liên quan: chúng có thể cùng một nghiệp vụ qua synonyms, không được lexical vectorizer hiểu.

### Ô 7 — Document length, cosine và zero vectors

~~~python
count_lengths = np.asarray(
    X_bow.sum(axis=1)
).reshape(-1)
distinct_terms_per_doc = np.asarray(
    (X_bow > 0).sum(axis=1)
).reshape(-1)
normalized_l2_lengths = np.linalg.norm(
    X_tfidf_l2.toarray(),axis=1
)

np.testing.assert_array_equal(
    count_lengths,[3,2,2]
)
np.testing.assert_array_equal(
    distinct_terms_per_doc,[2,2,2]
)
np.testing.assert_allclose(
    normalized_l2_lengths,[1,1,1]
)

new_doc = "không_có_từ_nào_trong_vocab"
new_bow = bow_vectorizer.transform([new_doc])
new_tfidf = tfidf_l2.transform([new_doc])
assert new_bow.shape == (1,4)
assert new_bow.nnz == 0
assert new_tfidf.nnz == 0
assert np.isclose(
    np.linalg.norm(new_tfidf.toarray()),0
)

print({
    "count_document_lengths":count_lengths.tolist(),
    "distinct_terms":distinct_terms_per_doc.tolist(),
    "l2_norms":normalized_l2_lengths.tolist(),
    "unseen_document_nonzero":new_tfidf.nnz,
})
~~~

**OOV-only documents trở thành vector 0** với vocabulary cố định. Không thể coi cosine tới mọi tài liệu là “khác nhau hoàn toàn về nghĩa”: phải báo **unknown/OOV rate** và có fallback/human review khi representation không chứa tín hiệu.
## 7. Tiền xử lý tiếng Việt: không chỉ gọi split theo dấu cách

### 7.1. Tiếng Việt thường có từ nhiều âm tiết

Trong nhiều văn bản tiếng Việt, **dấu cách phân tách âm tiết**, chưa chắc phân tách đơn vị từ vựng mà ta muốn biểu diễn:

| Cụm gốc | Nếu tách khoảng trắng | Một cách tách theo từ | Ý nghĩa |
| --- | --- | --- | --- |
| “đặt phòng” | “đặt”, “phòng” | `đặt_phòng` | Hành động booking |
| “hoàn tiền” | “hoàn”, “tiền” | `hoàn_tiền` | Nhu cầu refund |
| “đăng nhập” | “đăng”, “nhập” | `đăng_nhập` | Hành động login |
| “tài khoản” | “tài”, “khoản” | `tài_khoản` | User account |
| “mật khẩu” | “mật”, “khẩu” | `mật_khẩu` | Password |
| “mã giảm giá” | “mã”, “giảm”, “giá” | `mã_giảm_giá` | Promotion code |

Nếu chỉ dùng token pattern trên raw string, `CountVectorizer` **không tự hiểu** “đặt phòng” thành một token. Bigram có thể tạo “đặt phòng”, nhưng vẫn bị phân tách bởi từ chen vào hoặc khác cách viết. Các tokenizer từ vựng tiếng Việt như **VnCoreNLP, underthesea hoặc PyVi** có thể được cân nhắc trong môi trường đã duyệt, nhưng cần kiểm tra licence, version, hiệu suất trên dữ liệu thực, domain slang, code-switch, PII và logging. **Bài không cài hoặc sử dụng thư viện bên ngoài.**

Để tập trung vào BoW/TF-IDF, ta dùng một **danh sách cụm từ cố định** nối bằng underscore. Đây là cách **đơn giản hóa chỉ có ích cho ví dụ dựng**, **không phải word-segmentation tổng quát**: câu “trả tiền” và “hoàn tiền” không tự được gom thành synonym, và không phải mọi ngữ cảnh có cụm “đặt phòng” đều cần xem là một token.

### 7.2. Những quyết định chuẩn hóa không nên làm máy móc

- **Unicode normalization:** tiếng Việt có thể dùng dấu ghép tổ hợp hoặc ký tự dựng sẵn; chuẩn hóa **NFC** giúp thống nhất một số dạng viết. NFKC có thêm compatibility folding, cần kiểm tra tác động tới mã sản phẩm/ký hiệu.
- **Hoa/thường:** casefold thường có ích cho đa số phản hồi, nhưng tên brand hoặc mã OTP có thể mất tín hiệu phân biệt.
- **Dấu tiếng Việt:** không mặc định xóa; “ma/má/mạ”, “đặt/dat” có thể khác nghĩa.
- **Dấu câu:** xóa quá mạnh có thể mất emoji, “!”, dấu hỏi, icon support, currency.
- **Phủ định:** **“không/chưa/đừng” là terms có thông tin**, đừng loại bằng một stopword list chung.
- **Số và mã:** ticket IDs, booking references, số tiền có thể là PII hoặc leakage; nên mask/anonymize theo chính sách, nhưng không tự xóa mọi con số nếu mục tiêu phân tích giá trị giao dịch.
- **Email/phone/URL:** phải xử lý trước vector hóa nếu thuộc diện nhạy cảm; regex minh họa chỉ bắt được một số mẫu, **không đủ bảo đảm ẩn danh**.
- **Tin nhắn trống/emoji-only:** có thể thành zero vector. Cần log rate và fallback.
- **Code-switch/typo:** “refund”, “login”, “khong”, “ko”, “đăng nhâp” cần kiểm tra coverage; không tự thay bằng một rule khiến nghĩa sai.
- **HTML/Markdown/quote:** phần quoted auto-reply hoặc template có thể chi phối vector hơn thông tin người dùng thực sự nhập.
- **Trích dẫn, chữ ký:** nếu rất phổ biến có thể tạo n-grams giả; cần kiểm tra riêng.

**Chính sách dữ liệu và quyền riêng tư phải đi trước vector hóa.** TF-IDF không phải hình thức ẩn danh: một vector thưa chứa từ hiếm và tên riêng có thể tiết lộ nội dung cá nhân. Không lưu nguyên raw ticket/embedding/vocabulary debug vào logs công khai; áp dụng access control, retention và quy trình xử lý theo chính sách tổ chức.

### 7.3. Bộ từ điển minh họa và thứ tự biến đổi

Ta triển khai các bước định trước:

1. Đầu vào phải là chuỗi, thiếu/không hợp lệ phải xử lý có chủ đích.
2. **NFC → casefold** để thống nhất biểu diễn.
3. **Mask URL/email/số điện thoại theo mẫu minh họa**, nhưng không tuyên bố loại hết PII.
4. Thay thế các cụm thuật ngữ đã định nghĩa bằng một token có underscore, ưu tiên cụm dài.
5. Giữ Unicode letters/digits/underscore/whitespace, đổi phần còn lại sang khoảng trắng.
6. Nén khoảng trắng, giữ nguyên phủ định.
7. Đưa vào vectorizer bằng cùng một **preprocess_version** lúc train và inference.

**Không sử dụng stopword removal ở ví dụ chính** vì corpus nhỏ và các từ phủ định/cụm thời gian có thể quyết định intent. Trong production, stopword list phải được gắn version, đánh giá ablation với nhãn thật và kiểm tra những trường hợp nguy hiểm.

## 8. Bộ phản hồi tổng hợp để thực hành phân loại nội dung

### 8.1. Ba intent và cỡ mẫu

| Intent chính | Ý nghĩa nghiệp vụ giả định | Train (10/2026) | Test (11/2026) |
| --- | --- | ---: | ---: |
| **thanh_toán** | Thanh toán, thẻ, mã giảm giá, trừ tiền | **4** | **2** |
| **hoàn_tiền** | Refund, hoàn khoản đặt cọc sau hủy | **4** | **2** |
| **đăng_nhập** | Login, mật khẩu, xác thực, OTP | **4** | **2** |
| **Tổng** | **18 phản hồi** | **12** | **6** |

Có **9 user giả định**, mỗi user có 2 phản hồi thuộc cùng primary intent trong ví dụ. Các tài khoản `c01..c06` chỉ nằm trong train, `c07..c09` chỉ trong test. Điều này giúp tránh **same-user leakage** khi một người có cách viết hoặc lịch sử lặp lại.

Train có 6 users ×2 messages =12 rows (mỗi intent bốn). Test có 3 users ×2 messages =6 rows (mỗi intent hai). Split này đã được **định trước**, không chọn sau khi nhìn model performance; thời gian test **sau** thời gian train và user groups **không trùng**. Nhưng **mẫu cực nhỏ, cân bằng có chủ đích** và chỉ ba chủ đề, vì thế **không thể dùng test accuracy để ước lượng hiệu suất thật trong production**. Để có suy luận vững cần dataset lớn, gắn nhãn nhất quán, segment drift và đánh giá trên thời gian tương lai.

### 8.2. Ví dụ về ý định và nhập nhằng

| Phản hồi | Primary intent giả định | Nhập nhằng cần kiểm tra |
| --- | --- | --- |
| “Thanh toán báo lỗi nhưng tiền đã bị trừ” | thanh_toán | Có thể liên quan xử lý hoàn tiền nếu đã trừ lặp |
| “Tôi muốn hoàn tiền cho đặt phòng đã hủy” | hoàn_tiền | Cũng nhắc đặt phòng |
| “Không đăng nhập được dù đúng mật khẩu” | đăng_nhập | Phủ định quan trọng |
| “Bị trừ tiền hai lần ở bước trả tiền” | thanh_toán | Có thể cần escalations sang chargeback |
| “Khi nào tôi nhận lại khoản đặt cọc?” | hoàn_tiền | Không chứa đúng chuỗi “hoàn tiền” |
| “OTP không gửi đến số điện thoại” | đăng_nhập | Thiếu từ “đăng nhập” nhưng cùng workflow |

Đây là lý do **không kiểm tra bằng việc classifier đoán đúng đúng 6 tin nhắn nhỏ rồi tuyên bố đã hiểu tiếng Việt**. Một bài toán thực tế có thể cần multi-label, hierarchical intent, unknown/open-set detection và human triage.

### 8.3. Hai phân tích tách biệt

**Không giám sát (unsupervised/retrieval):** TF-IDF có thể đo cosine, tìm feedback gần nhau, đếm terms hoặc nhập vào clustering. Không cần nhãn intent nhưng cần người đánh giá coherence.

**Có giám sát (supervised):** TF-IDF là features đầu vào cho logistic regression, linear SVM hoặc model khác. Cần **labels, train/test strategy và đánh giá out-of-sample**. Không nên coi TF-IDF tự phân loại ticket; cùng một vectorizer có thể phục vụ nhiều downstream tasks.

### 8.4. Leakage đặc thù NLP cần tránh

| Dạng leakage | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Vocabulary/IDF fit trên test** | Fit TF-IDF bằng cả 18 câu rồi chia 12/6 | Split trước; fit vectorizer chỉ 12 train |
| **Same-user/thread duplication** | Cùng user có tin nhắn gần y hệt ở hai tập | Group theo user/thread/booking |
| **Near-duplicate templates** | Agent tự động dán mẫu giống nhau | Deduplicate/group templates nếu mục tiêu cần |
| **Time leakage** | Tin nhắn tháng 11 trong train dự báo tháng 10 | Chronological split/as-of features |
| **Label-derived features** | Có cột workflow assigned team sau resolution | Chỉ feature có trước quyết định |
| **Target-aware preprocessing** | Sửa từ điển dựa vào lỗi test rồi báo test nguyên bản | Khóa preprocess version trước final test |
| **Customer PII leakage** | Tên/số booking đặc trưng một nhãn | Mask và kiểm tra rare tokens |
| **Annotation leakage** | Nhãn do model cũ tạo rồi đánh giá như gold | Human-labelled independent adjudication |
| **Corpus duplicates** | Một ticket bị ingest ba lần | Logical ID dedupe, idempotency |

Trong ví dụ, **fit trên train và transform test** là quy tắc kỹ thuật cơ bản. Nếu cần chọn min_df/max_df/ngram_range, phải làm bằng **validation/group folds trong train**, rồi giữ final test chưa dùng để tuning.

## 9. Thực hành Python B: văn bản tiếng Việt và vocab train-only

### Ô 8 — Tạo 18 phản hồi giả định có thời gian và nhóm người dùng

~~~python
import re
import unicodedata
from sklearn.model_selection import GroupKFold

records = [
    # message_id, user_id, created_day, text, intent
    ("m01","c01","2026-10-02",
     "Tôi không thanh toán được thẻ ngân hàng.",
     "thanh_toán"),
    ("m02","c01","2026-10-03",
     "Thanh toán báo lỗi nhưng tiền đã bị trừ.",
     "thanh_toán"),
    ("m03","c02","2026-10-04",
     "Mã giảm giá không áp dụng khi trả tiền.",
     "thanh_toán"),
    ("m04","c02","2026-10-05",
     "Không thể hoàn tất bước thanh toán đặt phòng.",
     "thanh_toán"),
    ("m05","c03","2026-10-06",
     "Tôi muốn hoàn tiền cho đặt phòng đã hủy.",
     "hoàn_tiền"),
    ("m06","c03","2026-10-07",
     "Đơn hủy rồi bao giờ nhận tiền hoàn?",
     "hoàn_tiền"),
    ("m07","c04","2026-10-08",
     "Yêu cầu trả lại tiền đặt cọc bị chậm.",
     "hoàn_tiền"),
    ("m08","c04","2026-10-09",
     "Vui lòng kiểm tra trạng thái hoàn tiền.",
     "hoàn_tiền"),
    ("m09","c05","2026-10-10",
     "Không đăng nhập được vào tài khoản.",
     "đăng_nhập"),
    ("m10","c05","2026-10-11",
     "Quên mật khẩu cần lấy lại quyền truy cập.",
     "đăng_nhập"),
    ("m11","c06","2026-10-12",
     "Ứng dụng báo lỗi xác thực đăng nhập.",
     "đăng_nhập"),
    ("m12","c06","2026-10-13",
     "Không nhận mã OTP để vào tài khoản.",
     "đăng_nhập"),
    # Holdout khách hàng + thời gian mới hơn:
    ("m13","c07","2026-11-02",
     "Thanh toán thẻ thất bại khi đặt phòng.",
     "thanh_toán"),
    ("m14","c07","2026-11-03",
     "Bị trừ tiền hai lần ở bước trả tiền.",
     "thanh_toán"),
    ("m15","c08","2026-11-04",
     "Đã hủy nhưng chưa được hoàn tiền.",
     "hoàn_tiền"),
    ("m16","c08","2026-11-05",
     "Khi nào tôi nhận lại khoản đặt cọc?",
     "hoàn_tiền"),
    ("m17","c09","2026-11-06",
     "Không đăng nhập được dù đúng mật khẩu.",
     "đăng_nhập"),
    ("m18","c09","2026-11-07",
     "OTP không gửi đến số điện thoại.",
     "đăng_nhập"),
]
corpus = pd.DataFrame(
    records,
    columns=[
        "message_id","user_id","created_day",
        "text_raw","intent_label",
    ],
)
corpus["created_at_utc"] = pd.to_datetime(
    corpus["created_day"],utc=True
)
LABELS = ["thanh_toán","hoàn_tiền","đăng_nhập"]

assert len(corpus) == 18
assert corpus["message_id"].is_unique
assert corpus["user_id"].nunique() == 9
assert corpus.groupby("user_id").size().eq(2).all()
assert corpus["intent_label"].value_counts().reindex(
    LABELS
).tolist() == [6,6,6]
assert corpus["text_raw"].str.len().gt(0).all()
assert corpus["created_at_utc"].is_monotonic_increasing
print(corpus[[
    "message_id","user_id","created_day",
    "intent_label","text_raw",
]].to_string(index=False))
~~~

**Các nhãn được gán theo giả định bài học**, không phải annotation quality đã được kiểm chứng. Trong production cần data dictionary, multi-annotator agreement, ambiguous/multi-intent policy và kiểm tra nhãn theo từng phân khúc.

### Ô 9 — Tiền xử lý tiếng Việt theo từ điển minh họa

~~~python
PHRASES = [
    "mã giảm giá",
    "thẻ ngân hàng",
    "số điện thoại",
    "đăng nhập",
    "hoàn tiền",
    "thanh toán",
    "đặt phòng",
    "mật khẩu",
    "tài khoản",
    "đặt cọc",
    "trả tiền",
]
PHRASES = sorted(PHRASES,key=len,reverse=True)
PREPROCESS_VERSION = "vi_nfc_phrase_demo_v1"

def preprocess_vi(raw):
    if not isinstance(raw,str):
        return ""
    text = unicodedata.normalize(
        "NFC",raw
    ).casefold()
    # Demo only: regex does NOT fully anonymize PII.
    text = re.sub(
        r"https?://\S+"," pii_url ",
        text,flags=re.IGNORECASE
    )
    text = re.sub(
        r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
        " pii_email ",text,
        flags=re.IGNORECASE
    )
    text = re.sub(
        r"(?<!\w)(?:\+84|0)\d{9,10}(?!\w)",
        " pii_phone ",text,
    )
    for phrase in PHRASES:
        expression = (
            r"(?<!\w)" + re.escape(phrase)
            + r"(?!\w)"
        )
        text = re.sub(
            expression,
            phrase.replace(" ","_"),
            text,
        )
    text = re.sub(
        r"[^\w\s]+"," ",text,
        flags=re.UNICODE,
    )
    text = re.sub(r"\s+"," ",text).strip()
    return text

assert preprocess_vi(
    "Không đăng nhập được!"
) == "không đăng_nhập được"
assert preprocess_vi(
    "Đặt phòng, hoàn tiền."
) == "đặt_phòng hoàn_tiền"
assert preprocess_vi(
    "Gửi mail t@example.com"
).endswith("pii_email")
assert "pii_phone" in preprocess_vi(
    "Liên hệ 0901234567 nhé"
)
assert "không" in preprocess_vi(
    "Không đăng nhập được"
).split()

corpus["text_clean"] = corpus[
    "text_raw"
].map(preprocess_vi)
assert corpus["text_clean"].str.len().gt(0).all()
print(corpus[[
    "message_id","text_raw","text_clean",
]].head(9).to_string(index=False))
~~~

Hàm chỉ thực hiện **phrase joining từ danh sách hạn chế**, không phải tokenizer cho toàn bộ tiếng Việt. Regex PII có thể bỏ sót số điện thoại tách bằng khoảng trắng, địa chỉ, tên người, mã booking; trong hệ thống thật cần DLP/NER và đánh giá coverage trước khi log hoặc huấn luyện.

### Ô 10 — Split trước khi fit, chặn cả time và user leakage

~~~python
CUTOFF = pd.Timestamp("2026-11-01T00:00:00Z")
train = corpus.loc[
    corpus["created_at_utc"].lt(CUTOFF)
].copy()
test = corpus.loc[
    corpus["created_at_utc"].ge(CUTOFF)
].copy()

assert len(train) == 12
assert len(test) == 6
assert train["user_id"].nunique() == 6
assert test["user_id"].nunique() == 3
assert set(train["user_id"]).isdisjoint(
    set(test["user_id"])
)
assert train["created_at_utc"].max() < (
    test["created_at_utc"].min()
)
assert train["intent_label"].value_counts().reindex(
    LABELS
).tolist() == [4,4,4]
assert test["intent_label"].value_counts().reindex(
    LABELS
).tolist() == [2,2,2]
assert not set(train["message_id"]) & set(
    test["message_id"]
)

print({
    "train_rows":len(train),
    "test_rows":len(test),
    "train_customers":train["user_id"].nunique(),
    "test_customers":test["user_id"].nunique(),
    "train_last_date":str(train["created_at_utc"].max()),
    "test_first_date":str(test["created_at_utc"].min()),
})
~~~

**Split sau khi làm sạch là okay** nếu làm sạch hoàn toàn rule-based và không học thống kê từ toàn corpus; **không okay** nếu tiền xử lý dùng IDF, min_df, feature selection, learned segmentation dictionary hoặc stopword list được lựa bằng cả train+test. Ở đây preprocessor là quy tắc **đã định trước, deterministic**, còn vocabulary/IDF sẽ chỉ fit train.

### Ô 11 — BoW và TF-IDF unigram+bigram chỉ fit trên train

~~~python
TOKEN_PATTERN = r"(?u)\b\w+\b"

train_bow_vectorizer = CountVectorizer(
    preprocessor=preprocess_vi,
    lowercase=False,
    token_pattern=TOKEN_PATTERN,
    ngram_range=(1,2),
    min_df=1,
)
train_tfidf_vectorizer = TfidfVectorizer(
    preprocessor=preprocess_vi,
    lowercase=False,
    token_pattern=TOKEN_PATTERN,
    ngram_range=(1,2),
    min_df=1,
    smooth_idf=True,
    sublinear_tf=False,
    norm="l2",
)

X_train_bow = train_bow_vectorizer.fit_transform(
    train["text_raw"]
)
X_test_bow = train_bow_vectorizer.transform(
    test["text_raw"]
)
X_train_tfidf = (
    train_tfidf_vectorizer.fit_transform(
        train["text_raw"]
    )
)
X_test_tfidf = train_tfidf_vectorizer.transform(
    test["text_raw"]
)

assert X_train_bow.shape[0] == 12
assert X_test_bow.shape[0] == 6
assert X_train_tfidf.shape[0] == 12
assert X_test_tfidf.shape[0] == 6
assert X_train_bow.shape[1] == X_test_bow.shape[1]
assert X_train_tfidf.shape[1] == (
    X_test_tfidf.shape[1]
)
assert (
    train_bow_vectorizer.get_feature_names_out()
    .tolist()
    == train_tfidf_vectorizer.get_feature_names_out()
    .tolist()
)
assert X_train_tfidf.nnz > 0
print({
    "train_vocabulary_size":X_train_tfidf.shape[1],
    "train_nonzeros":X_train_tfidf.nnz,
    "test_nonzeros":X_test_tfidf.nnz,
})
~~~

**Quan trọng:** test gọi `transform`, không gọi `fit_transform`. Nếu fit IDF riêng trên test, hai vector spaces không còn cùng hệ trọng số; nếu fit trên cả 18 rows, thông tin **document frequencies của test** đã chảy ngược vào train.

### Ô 12 — Sparse density và top terms theo train

~~~python
vocab_train = (
    train_bow_vectorizer.get_feature_names_out()
)
term_counts = np.asarray(
    X_train_bow.sum(axis=0)
).reshape(-1)
term_docfreq = np.asarray(
    (X_train_bow > 0).sum(axis=0)
).reshape(-1)
n_tokens = len(vocab_train)
density = (
    X_train_bow.nnz
    / (X_train_bow.shape[0]*X_train_bow.shape[1])
)
top_order = np.argsort(
    -term_counts,
    kind="stable"
)[:12]
top_features = pd.DataFrame({
    "term":vocab_train[top_order],
    "count_train":term_counts[top_order],
    "df_train":term_docfreq[top_order],
})

assert n_tokens == X_train_bow.shape[1]
assert n_tokens > 30
assert 0 < density < 1
assert (term_docfreq <= len(train)).all()
assert (term_counts >= term_docfreq).all()
assert X_train_bow.nnz <= (
    X_train_bow.shape[0]*X_train_bow.shape[1]
)
print("BoW sparse density:",round(density,4))
print(top_features.to_string(index=False))
~~~

**Top counts không phải top business impact.** Những từ như “không”, “được”, “tiền” có thể xuất hiện ở nhiều chủ đề; cần phân tích theo lớp/nguồn, kiểm tra phủ định và đối chiếu nhãn để tránh kể câu chuyện sai từ frequency chart.

### Ô 13 — IDF train-only và từ mới ở test (OOV)

~~~python
tfidf_terms = (
    train_tfidf_vectorizer.get_feature_names_out()
)
train_idf = pd.Series(
    train_tfidf_vectorizer.idf_,
    index=tfidf_terms,
    name="idf_on_train",
)

assert "otp" in train_idf.index
assert "không" in train_idf.index
assert train_idf.loc["otp"] > train_idf.loc["không"]
assert "thất" not in train_idf.index
assert (train_idf >= 1).all()

test_unigrams = set()
for text in test["text_raw"]:
    clean = preprocess_vi(text)
    test_unigrams.update(
        re.findall(TOKEN_PATTERN,clean)
    )
unseen_test_unigrams = sorted(
    token for token in test_unigrams
    if token not in train_idf.index
)
assert "thất" in unseen_test_unigrams
assert len(unseen_test_unigrams) >= 1

# Test-only phrase cannot change fitted vocabulary.
trained_vocab_snapshot = set(
    train_tfidf_vectorizer.vocabulary_
)
_ = train_tfidf_vectorizer.transform(
    ["một từ_hoàn_toàn_mới"]
)
assert trained_vocab_snapshot == set(
    train_tfidf_vectorizer.vocabulary_
)

print({
    "train_vocab":len(train_idf),
    "test_only_unigrams":
        unseen_test_unigrams[:20],
    "otp_idf":float(train_idf.loc["otp"]),
    "khong_idf":float(train_idf.loc["không"]),
})
~~~

**OOV rate là một guardrail quan trọng**: nhiều từ mới trong tháng sau có thể phản ánh sản phẩm/chiến dịch mới, cách viết khác hoặc data pipeline drift. IDF cao của “otp” chỉ cho biết nó hiếm trong 12 train documents, **không** đảm bảo nó là tín hiệu đủ để quyết định xử lý ticket.

### Ô 14 — Tìm phản hồi train gần một truy vấn mới

~~~python
query_text = "Tôi muốn hoàn tiền vì phòng đã hủy"
query_vector = (
    train_tfidf_vectorizer.transform([query_text])
)
similarities = cosine_similarity(
    query_vector,X_train_tfidf
).reshape(-1)
top_idx = np.argsort(-similarities)[:3]

retrieved = train.iloc[top_idx][[
    "message_id","intent_label","text_raw"
]].copy()
retrieved["cosine"] = similarities[top_idx]

assert query_vector.shape == (
    1,X_train_tfidf.shape[1]
)
assert similarities.shape == (12,)
assert np.all(
    (similarities >= -1e-12)
    & (similarities <= 1+1e-12)
)
assert len(set(top_idx.tolist())) == 3
assert similarities[top_idx[0]] > 0
assert retrieved["cosine"].is_monotonic_decreasing

print(retrieved.round(4).to_string(index=False))
~~~

Đây là **lexical nearest-neighbor retrieval**, không phải xác nhận chủ đề hoặc nghiệp vụ đã giải quyết. Nếu truy vấn chứa từ “trả lại tiền” mà train chủ yếu có “hoàn_tiền”, tokenizer không tự gộp nghĩa; retrieval cần đánh giá relevance@k và kiểm tra bỏ sót từ đồng nghĩa.
## 10. Dùng TF-IDF cho bài toán có nhãn: cần downstream model và đánh giá

### 10.1. Pipeline phải bao gồm vectorizer và classifier

Để dự đoán nhãn intent, ta có thể sử dụng mô hình tuyến tính trên TF-IDF:

\[
\boxed{
\widehat{y}
=f_{\theta}\bigl(
TFIDF_{\text{train-fitted}}(text)
\bigr).
}
\]

Trong ví dụ: `TfidfVectorizer(ngram_range=(1,2))` → `LogisticRegression`. Hai thành phần nên nằm **trong một pipeline** để các lần fit development cross-validation chỉ dùng phần train của mỗi fold và để deployment có cùng quy trình chuẩn hóa.

**TF-IDF không phải xác suất nhãn.** Nó là một vector thuộc không gian đặc trưng. Logistic regression chuyển vector thành scores/phân bố xác suất theo mô hình đã học, nhưng **predict_proba chưa chắc được calibrated**. Với chỉ 12 training rows và sáu test rows, **không đủ để kết luận xác suất tin cậy để tự động chuyển ticket hoặc từ chối hỗ trợ**.

### 10.2. Accuracy dễ đánh lừa khi nhãn mất cân bằng

Giả sử trong dữ liệu thật, 90% phản hồi thuộc một nhóm, mô hình luôn đoán nhóm đó sẽ đạt **accuracy 90%** nhưng recall các nhóm còn lại bằng 0. Vì thế nên báo:

- **Confusion matrix** có nhãn hàng/nhãn cột cố định.
- **Precision, recall, F1 và support từng lớp**.
- **Macro-F1**: trung bình F1 của các lớp, không chỉ theo volume.
- **Weighted-F1**: có trọng số support, phản ánh frequency khác.
- **Zero/unknown coverage** và **abstention/human review rate**.
- **Error taxonomy**: nhầm thanh toán với hoàn tiền, login với OTP, hoặc multi-intent.
- **Business loss**: phân loại sai yêu cầu chargeback hoặc hỗ trợ tài khoản có chi phí khác phân loại nhầm feedback thông thường.

Bộ 18 phản hồi của bài **cân bằng nhân tạo 6 mỗi lớp**; accuracy không đại diện cho sự mất cân bằng và drift ở thực tế.

### 10.3. Không dùng test để học vocabulary, IDF hoặc chọn tham số

Một lỗi phổ biến:

~~~text
SAI:
  X_all = TfidfVectorizer(...).fit_transform(all_messages)
  rồi chia X_all theo train/test
  --> document-frequency và vocabulary đã học cả test

ĐÚNG:
  train/test split (time + user groups)
  fit TfidfVectorizer CHỈ trên train
  transform test bằng đúng vectorizer đã fit
  fit classifier CHỈ trên train, score một lần trên test

Nếu có validation:
  mỗi fold fit lại cả vectorizer+classifier trong train fold
  không truyền vocabulary đã fit từ toàn bộ development corpus
~~~

**IDF nhìn test không phải dùng nhãn test**, nhưng vẫn là *unsupervised feature leakage* nếu tại ngày triển khai corpus test chưa có. Đối với một số bài toán *transductive learning* có thể chấp nhận cả unlabeled test corpus nhưng phải tuyên bố bối cảnh đó trước và không gọi là dự báo inductive ngoài mẫu như production.

### 10.4. Đánh giá theo user và theo thời gian là hai kiểm soát khác nhau

Trong bộ bài:

- **Future test** giữ lại tháng 11/2026 và user `c07..c09`.
- **Development group validation** có thể chia train theo nhóm người dùng để kiểm tra same-user generalization.
- Nhưng một group split ngẫu nhiên **không đồng thời là chronological split**; nếu dự báo performance trên thời gian tương lai, cần validation được thiết kế **theo global time**, kết hợp group separation khi có đủ dữ liệu.

**Với 12 train messages** chỉ có sáu người, việc cắt theo thời gian trong train có thể làm một số lớp **chưa từng xuất hiện** ở phần train. Không ép một fold như vậy vào multiclass training rồi diễn giải metric sai; cần thêm dữ liệu và thiết kế validation bảo đảm coverage một cách hợp lệ.

### 10.5. Top features của classifier không phải lời giải thích nhân quả

Với logistic regression tuyến tính, hệ số dương lớn ở một term/bigram có thể giúp nhận diện những token liên quan lớp trong training. Nhưng:

- Hệ số phụ thuộc **các correlated terms, regularization, vocabulary/IDF và sample mix**.
- Token “không” có thể xuất hiện trong nhiều intent và không mang một ý nghĩa duy nhất.
- Sự hiện diện của một từ hiếm có thể trùng với template do CS agent tạo, không phải nguyên nhân business.
- Một feature coefficient không chứng minh chính từ đó **gây ra** nhu cầu/complaint.
- Nếu classifier sai, nên kiểm tra các câu và annotation, không chỉ nhìn top words.

## 11. Thực hành Python C: pipeline, kiểm định và bàn giao

### Ô 15 — Fit hai baselines và TF-IDF + logistic regression

~~~python
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix,
)

def make_tfidf_clf():
    return Pipeline([
        ("vectorizer",TfidfVectorizer(
            preprocessor=preprocess_vi,
            lowercase=False,
            token_pattern=TOKEN_PATTERN,
            ngram_range=(1,2),
            min_df=1,
            smooth_idf=True,
            norm="l2",
        )),
        ("classifier",LogisticRegression(
            max_iter=2000,
            random_state=7,
        )),
    ])

def make_bow_clf():
    return Pipeline([
        ("vectorizer",CountVectorizer(
            preprocessor=preprocess_vi,
            lowercase=False,
            token_pattern=TOKEN_PATTERN,
            ngram_range=(1,2),
        )),
        ("classifier",LogisticRegression(
            max_iter=2000,
            random_state=7,
        )),
    ])

tfidf_clf = make_tfidf_clf().fit(
    train["text_raw"],train["intent_label"]
)
bow_clf = make_bow_clf().fit(
    train["text_raw"],train["intent_label"]
)
dummy_clf = DummyClassifier(
    strategy="most_frequent"
).fit(
    np.zeros((len(train),1)),
    train["intent_label"],
)

test_pred_tfidf = tfidf_clf.predict(test["text_raw"])
test_pred_bow = bow_clf.predict(test["text_raw"])
test_pred_dummy = dummy_clf.predict(
    np.zeros((len(test),1))
)
test_proba = tfidf_clf.predict_proba(
    test["text_raw"]
)
assert len(test_pred_tfidf) == 6
assert len(test_pred_bow) == 6
assert len(test_pred_dummy) == 6
assert test_proba.shape == (6,3)
np.testing.assert_allclose(
    test_proba.sum(axis=1),
    np.ones(6),
    atol=1e-10,
)
assert set(tfidf_clf.classes_) == set(LABELS)
assert set(test_pred_tfidf).issubset(
    set(LABELS)
)

print("TF-IDF predictions:",test_pred_tfidf.tolist())
print("BoW predictions:",test_pred_bow.tolist())
print("Dummy predictions:",test_pred_dummy.tolist())
~~~

**Không chạy lại fit dựa vào test** sau khi xem các predictions rồi vẫn gọi đó là kiểm định độc lập. Trên corpus nhỏ, logistic regression có thể cho kết quả tốt hoặc kém tùy cấu hình; các ô chỉ kiểm tra đúng shape và giao thức, **không khẳng định một accuracy thần kỳ**.

### Ô 16 — Per-class report, confusion matrix và mẫu lỗi

~~~python
eval_rows = []
model_predictions = {
    "dummy_most_frequent":test_pred_dummy,
    "bow_logreg":test_pred_bow,
    "tfidf_logreg":test_pred_tfidf,
}

for model_name,y_pred in model_predictions.items():
    eval_rows.append({
        "model":model_name,
        "n_test":len(test),
        "accuracy":accuracy_score(
            test["intent_label"],y_pred
        ),
        "macro_f1":f1_score(
            test["intent_label"],y_pred,
            labels=LABELS,average="macro",
            zero_division=0,
        ),
    })

comparison = pd.DataFrame(eval_rows)
assert comparison["n_test"].eq(6).all()
assert comparison["accuracy"].between(0,1).all()
assert comparison["macro_f1"].between(0,1).all()
assert np.isclose(
    comparison.loc[
        comparison["model"].eq(
            "dummy_most_frequent"
        ),
        "accuracy",
    ].iloc[0],
    2/6,
)

confusion = confusion_matrix(
    test["intent_label"],
    test_pred_tfidf,
    labels=LABELS,
)
assert confusion.shape == (3,3)
assert confusion.sum() == 6
assert confusion.sum(axis=1).tolist() == [
    2,2,2
]

report = classification_report(
    test["intent_label"],
    test_pred_tfidf,
    labels=LABELS,
    zero_division=0,
)

error_audit = test[[
    "message_id","user_id","text_raw","intent_label",
]].copy()
error_audit["predicted_label"] = test_pred_tfidf
error_audit["correct"] = (
    error_audit["predicted_label"]
    == error_audit["intent_label"]
)
error_audit["max_model_proba"] = (
    test_proba.max(axis=1)
)
assert len(error_audit) == 6

print(comparison.round(4).to_string(index=False))
print("Confusion matrix rows=true, cols=pred:")
print(pd.DataFrame(
    confusion,index=LABELS,columns=LABELS
).to_string())
print(report)
print(error_audit.to_string(index=False))
~~~

**Cần đọc confusion matrix và nội dung lỗi**, không tuyên bố mô hình có giá trị sản xuất chỉ từ vài dòng accuracy. `max_model_proba` là **đầu ra model chưa được hiệu chuẩn**, không nên dùng thẳng làm mức chắc chắn để từ chối hỗ trợ/khóa tài khoản.

### Ô 17 — Chia development theo user groups nhưng giữ future test untouched

~~~python
# Hai group folds trên 12 train messages:
# cả train/validation đều có một user mỗi intent.
DEV_GROUP_FOLDS = [
    (
        {"c01","c03","c05"},
        {"c02","c04","c06"},
    ),
    (
        {"c02","c04","c06"},
        {"c01","c03","c05"},
    ),
]

development_rows = []
for fold_id,(fit_users,val_users) in enumerate(
    DEV_GROUP_FOLDS,start=1
):
    dev_fit = train.loc[
        train["user_id"].isin(fit_users)
    ].copy()
    dev_val = train.loc[
        train["user_id"].isin(val_users)
    ].copy()

    assert set(dev_fit["user_id"]).isdisjoint(
        set(dev_val["user_id"])
    )
    assert len(dev_fit) == 6
    assert len(dev_val) == 6
    assert set(dev_fit["intent_label"]) == (
        set(LABELS)
    )
    assert set(dev_val["intent_label"]) == (
        set(LABELS)
    )
    assert not set(dev_fit["user_id"]) & set(
        test["user_id"]
    )
    assert not set(dev_val["user_id"]) & set(
        test["user_id"]
    )

    # Fresh vectorizer+model INSIDE each fold:
    fold_clf = make_tfidf_clf().fit(
        dev_fit["text_raw"],
        dev_fit["intent_label"],
    )
    dev_pred = fold_clf.predict(
        dev_val["text_raw"]
    )
    development_rows.append({
        "fold_id":fold_id,
        "n_fit":len(dev_fit),
        "n_validation":len(dev_val),
        "group_disjoint":True,
        "macro_f1":f1_score(
            dev_val["intent_label"],dev_pred,
            labels=LABELS,average="macro",
            zero_division=0,
        ),
    })

development_scores = pd.DataFrame(development_rows)
assert len(development_scores) == 2
assert development_scores["n_fit"].tolist() == [
    6,6
]
assert development_scores["n_validation"].tolist() == [
    6,6
]
assert development_scores[
    "macro_f1"
].between(0,1).all()

print(development_scores.round(4).to_string(index=False))
~~~

Hai folds này kiểm tra **generalization sang user chưa gặp trong phần development**, nhưng **không phải chronological validation**: fold thứ hai fit trên user c02/c04/c06 có timestamps muộn hơn c01/c03/c05 dùng để validation. Do đó **không dùng nó để ước lượng hiệu quả dự báo thời gian tương lai**. Trên tập lớn nên xây rolling-time/group-aware splits; bộ 12 train rows quá nhỏ để chặn cả time và group mà vẫn bảo đảm đủ ba lớp ở mọi fold.

### Ô 18 — Kiểm tra phủ định, OOV và bảng handoff

~~~python
def remove_negation_for_demo(raw):
    return " ".join(
        token
        for token in preprocess_vi(raw).split()
        if token not in {"không","chưa"}
    )

positive_statement = "Đăng nhập được"
negative_statement = "Không đăng nhập được"

assert preprocess_vi(positive_statement) != (
    preprocess_vi(negative_statement)
)
assert remove_negation_for_demo(
    positive_statement
) == remove_negation_for_demo(
    negative_statement
)

# Khi toàn bộ terms đều lạ, vectorizer tạo zero row.
trained_tfidf = tfidf_clf.named_steps[
    "vectorizer"
]
unknown_message = "qxz_từ_mới_rất_lạ_xyz"
unknown_vector = trained_tfidf.transform(
    [unknown_message]
)
assert unknown_vector.shape == (
    1,len(trained_tfidf.vocabulary_)
)
assert unknown_vector.nnz == 0

linear_model = tfidf_clf.named_steps[
    "classifier"
]
terms = trained_tfidf.get_feature_names_out()
assert linear_model.coef_.shape == (
    3,len(terms)
)
top_terms_by_class = {}
for i,label in enumerate(linear_model.classes_):
    sorted_ix = np.argsort(
        linear_model.coef_[i]
    )[-5:][::-1]
    top_terms_by_class[label] = (
        terms[sorted_ix].tolist()
    )

handoff = pd.DataFrame([{
    "metric_version":"text_bow_tfidf_vi_demo_v1",
    "preprocess_version":PREPROCESS_VERSION,
    "language":"vi",
    "source_scope":"synthetic ticket messages only",
    "split_cutoff_utc":str(CUTOFF),
    "train_rows":len(train),
    "test_rows":len(test),
    "unique_train_users":train["user_id"].nunique(),
    "unique_test_users":test["user_id"].nunique(),
    "n_classes":len(LABELS),
    "class_labels":" | ".join(LABELS),
    "n_train_vocab_terms":len(terms),
    "feature_form":"unigram+bigram tf-idf",
    "idf_smoothing":True,
    "tf_sublinear":False,
    "norm":"l2",
    "fitted_scope":"train only",
    "n_train_nonzeros":X_train_tfidf.nnz,
    "n_test_nonzeros":X_test_tfidf.nnz,
    "oov_test_example":"thất",
    "all_oov_message_zero_vector":bool(
        unknown_vector.nnz == 0
    ),
    "dummy_test_accuracy":float(
        accuracy_score(
            test["intent_label"],test_pred_dummy
        )
    ),
    "bow_test_accuracy":float(
        accuracy_score(
            test["intent_label"],test_pred_bow
        )
    ),
    "tfidf_test_accuracy":float(
        accuracy_score(
            test["intent_label"],test_pred_tfidf
        )
    ),
    "tfidf_macro_f1":float(
        f1_score(
            test["intent_label"],test_pred_tfidf,
            labels=LABELS,average="macro",
            zero_division=0,
        )
    ),
    "n_group_development_folds":len(
        development_scores
    ),
    "privacy_control_note":
        "regex masking is illustrative, not sufficient",
    "data_leakage_note":
        "test transform only; group and time separated",
    "causal_claim":"NONE",
    "production_readiness":"NOT READY: toy sample",
}])

assert handoff.shape == (1,30)
assert handoff.loc[0,"train_rows"] == 12
assert handoff.loc[0,"test_rows"] == 6
assert handoff.loc[0,"n_classes"] == 3
assert handoff.loc[
    0,"all_oov_message_zero_vector"
]
assert handoff.loc[
    0,"production_readiness"
].startswith("NOT READY")
assert set(top_terms_by_class) == set(LABELS)

print("High-positive model terms (not causal):")
print(top_terms_by_class)
print(handoff.round(5).to_string(index=False))
~~~

**Ablation phủ định:** hai câu trái nghĩa về trạng thái “Đăng nhập được” và “Không đăng nhập được” trở thành **cùng token sequence** nếu xóa “không”. Bài không khuyên dùng regex remove-negation ấy; nó minh họa **vì sao stopword removal cần kiểm thử với phản hồi thật**.

**Unknown-only text:** model có thể vẫn trả một nhãn và xác suất qua intercept dù vector là **toàn zero**; do vậy downstream nên kiểm tra `nnz=0`, OOV rate và có **unknown/human-review path**. Bảng handoff là mô phỏng, chưa chứng minh triển khai production; cần privacy review, annotation agreement, independent evaluation data, monitoring/rollback.
## 12. Diễn giải kết quả BoW/TF-IDF theo câu hỏi kinh doanh

### 12.1. “Từ khóa hoàn tiền xuất hiện nhiều hơn” có nghĩa gì?

Trước khi kết luận, hãy phân biệt ba thước đo:

\[
\boxed{
Count_{w,t}
=\sum_{d\in D_t}tf(w,d).
}
\]

\[
\boxed{
DocFreq_{w,t}
=\sum_{d\in D_t}\mathbf1(tf(w,d)>0).
}
\]

\[
\boxed{
ShareDocs_{w,t}
=\frac{DocFreq_{w,t}}{|D_t|}
\quad\text{khi }|D_t|>0.
}
\]

- **Count**: từ “hoàn_tiền” được nhắc tổng cộng bao nhiêu lần trong tháng.
- **Document frequency**: có bao nhiêu phản hồi chứa từ đó ít nhất một lần.
- **Share of documents**: tỷ lệ phản hồi chứa từ đó, dùng mẫu số là số phản hồi hợp lệ của cùng kỳ.

Ba chỉ số khác nhau. Nếu số ticket toàn nền tảng tăng gấp đôi, count “hoàn_tiền” tăng không nhất thiết đồng nghĩa **tỷ lệ vấn đề hoàn tiền tăng**. Nếu một user gửi 20 lần cùng phản hồi, document frequency tăng, nhưng **số user gặp vấn đề** có thể không tăng. Khi quyết định ưu tiên sản phẩm, nên kiểm tra theo **unique user/ticket/booking** tùy câu hỏi, loại bản ghi duplicate và phân tầng theo thị trường hoặc cohort.

Thêm một lưu ý: **đếm từ khóa không bằng đếm yêu cầu**. “Tôi **không** muốn hoàn tiền” vẫn chứa “hoàn tiền”; “Tiền chưa được trả lại” có thể không chứa đúng cụm từ. Để ước lượng số ticket hoàn tiền cần **nhãn nghiệp vụ đáng tin**, quy tắc xác định intent hoặc classifier đã được đánh giá trên representative annotated sample.

### 12.2. Top TF-IDF terms có phải top pain points?

**Không tự động.** TF-IDF đánh giá độ nổi bật của terms **trong một tài liệu so với corpus fit**, không đo:

- độ nghiêm trọng của trải nghiệm người dùng;
- chi phí xử lý ticket;
- số booking mất do lỗi;
- nguyên nhân kỹ thuật;
- mức độ đúng của nhãn intent;
- nguy cơ tài chính hoặc pháp lý;
- xác suất một user cụ thể thật sự có vấn đề.

Một token hiếm như tên người, một mã đặt phòng, chuỗi lỗi ứng dụng rất lạ có thể có IDF cao. Vì thế cần **mask PII, chuẩn hóa lỗi gõ hợp lệ, chẩn đoán rare terms và gắn nhãn domain** trước khi dùng cho quyết định.

Từ “không” có thể có IDF thấp vì xuất hiện nhiều phản hồi, nhưng nó rất quan trọng để phân biệt “đã nhận tiền” với “chưa nhận tiền”. **IDF thấp không có nghĩa term vô dụng cho classifier**; giá trị dự đoán là một câu hỏi downstream.

### 12.3. Cosine cao có nghĩa hai ticket cùng vấn đề?

Cosine TF-IDF cao chỉ cho biết hai văn bản có **đặc trưng từ vựng giống nhau theo weights hiện tại**. Hai thông báo “Thanh toán thành công” và “Thanh toán không thành công” có thể có cosine cao nếu cùng chứa nhiều terms giống nhau; nhưng ý nghĩa xử lý khác.

Khi xây **similar-ticket search**:

1. Định nghĩa **relevance** với annotators, ví dụ “cùng root cause” khác “cùng chủ đề chung”.
2. Tạo tập câu hỏi/nhóm có ground truth, có cả câu synonyms và negation.
3. Đánh giá **Precision@k, Recall@k, nDCG@k** hoặc human ratings phù hợp.
4. So **CountVectorizer, TF-IDF, character n-grams, phrase segmentation và embeddings** trên cùng tập queries.
5. Kiểm tra retrieval quality theo **ngôn ngữ, typo, length, product, market, thời gian**.
6. Không để search index chứa PII hoặc các documents không được người truy cập phép xem.
7. Kiểm tra duplicate templates và tie-breaking: cosine cao do chữ ký/template có thể không có ích.

**Embeddings không phải luôn tốt hơn**: chúng có thể hiểu paraphrases nhưng kém hơn exact lexical match khi truy cập mã lỗi hoặc ký hiệu kỹ thuật. Một hệ thống hybrid có thể kết hợp BM25/TF-IDF và embeddings; chỉ triển khai khi offline relevance và online guardrails có cơ sở.

### 12.4. Vì sao từ mới trong test đáng chú ý?

Trong tập 12 train messages, từ `thất` trong cụm **“thất bại”** chỉ xuất hiện ở test. Vectorizer đã fit **không có cột dành cho từ này**, nên `transform` bỏ qua nó. Điều đó **đúng về phương pháp đánh giá ngoài mẫu**. Không được fit lại IDF/vocabulary trên test để “giúp model hiểu thêm” rồi báo test performance cũ.

Ở production, một sản phẩm mới có thể đưa vào nhiều thuật ngữ mới: “mã xác minh mới”, “ví điện tử mới”, “điều khoản mới”. Khi OOV tăng:

- theo dõi **tỷ lệ token không có trong vocabulary** và **tỷ lệ documents zero vector**;
- kiểm tra có thay đổi product/feature vocabulary, typo, tiếng lóng hay data ingestion không;
- thiết lập lịch **retrain vectorizer+classifier** bằng training data đã gắn nhãn đủ điều kiện;
- dùng evaluation tương lai độc lập trước khi quyết định rollout;
- có fallback/human review cho nội dung lạ;
- không tự động mở rộng vocabulary ở inference mà không update classifier cùng một feature space.

### 12.5. Nếu chủ đề bị trộn, xem xét multi-label

Một phản hồi “Tôi thanh toán hai lần, cần hoàn lại một khoản” có **thanh toán và hoàn tiền**. Trong bài, nhãn được cố tình chọn làm **primary intent** vì dễ dạy classification multiclass. Nhưng thực tế có thể phù hợp hơn với:

- **Multi-label classification:** nhiều nhãn đồng thời.
- **Hierarchical labels:** thanh toán → thẻ/khuyến mãi; hoàn tiền → hủy/đặt cọc.
- **Topic discovery:** để phát hiện nhóm mới chưa có trong taxonomy.
- **Abstain/unknown:** mô hình không chắc, cần người đọc.
- **Rule+model hybrid:** bảo vệ các intent nhạy cảm bằng rule nghiệp vụ, sau đó model gợi ý.

Không tự coi độ tương tự TF-IDF là quy tắc quyết định label cuối cùng. Nhãn phải phù hợp quy trình support, có owner và được cập nhật khi nghiệp vụ thay đổi.

## 13. Vận hành dữ liệu văn bản và kiểm soát chất lượng

### 13.1. Data lineage và nguyên tắc bảo mật

Một pipeline phân tích ticket thật nên ghi:

| Thành phần | Cần biết để kiểm toán |
| --- | --- |
| **Nguồn** | Hệ thống ticket/chat/review, version và owner |
| **Consent/legal basis** | Quy định cho phép xử lý nội dung theo mục đích nào |
| **Access control** | Ai có thể đọc raw text, labels, vocabulary, debug logs |
| **Retention** | Bao lâu giữ raw, masked text, vectors, index và artifacts |
| **PII handling** | Regex/DLP/NER, kiểm tra thủ công, lỗi bỏ sót và recovery path |
| **Logical identity** | ticket_id/message_id/user_id; quy tắc dedupe và thread |
| **Timestamp** | created_at, updated_at, ingested_at, label_available_at |
| **Label quality** | Annotation guideline, adjudication, disagreement rate |
| **Preprocess version** | Unicode, tokenizer, phrase dictionary, regex, stopword rules |
| **Vectorizer version** | Vocabulary, IDF, norm, ngrams, min_df/max_df, train cutoff |
| **Model version** | Classifier, hyperparameters, calibration policy |
| **Split version** | Train/test dates, user groups, near-duplicates |
| **Evaluation** | Confusion, per-class metrics, error samples, unknown coverage |
| **Monitoring** | Language drift, OOV, class mix, sparse density, zero vectors |
| **Decision policy** | Mục đích dùng model, confidence threshold, human review |

**Một BoW vocabulary có thể chứa PII theo nghĩa đen**, chẳng hạn họ tên hoặc mã giao dịch. TF-IDF vectors cũng có thể tiết lộ presence của các term hiếm. Việc “không lưu raw text” **không tự bảo đảm riêng tư** nếu vectors/vocabulary bị chia sẻ sai.

### 13.2. Định lượng độ thưa và tài nguyên

Cho \(n\) documents và \(p\) features:

\[
\boxed{
Density=\frac{nnz(X)}{n\times p}.
}
\]

Với mỗi document có khoảng 50 nonzero terms và vocabulary khoảng 50.000, density xấp xỉ \(50/50.000=0,1\%\). CSR lưu dữ liệu và chỉ số cho các phần tử khác 0, phù hợp cho linear models và cosine sparse. Tuy nhiên **khi corpus rất lớn**, ta vẫn phải kiểm tra:

- kích thước `vocabulary_` và ma trận `nnz`;
- chi phí n-gram bigram/trigram;
- min_df/max_df, hashing trick hoặc feature selection;
- latency vectorizer.transform và classifier.predict;
- thời gian retrain IDF nếu corpus thay đổi;
- bộ nhớ index truy hồi và chính sách xóa tài liệu theo retention;
- cơ chế duplicate detection và incremental updates.

**HashingVectorizer** tránh lưu vocabulary term→column nhưng có **hash collisions**, khó giải thích feature names và không trực tiếp fit IDF; có thể kết hợp với TfidfTransformer khi phù hợp. **TruncatedSVD/LSA** có thể nén sparse TF-IDF thành latent topics, nhưng làm giảm tính giải thích và cần train-only fitting.

### 13.3. Temporal drift và kiểm tra mẫu số

Nếu dashboard hàng tháng cho thấy tỷ lệ “đăng nhập” tăng, các giả thuyết cần cân nhắc:

- thật sự có lỗi đăng nhập mới;
- thay đổi UI dẫn tới nhiều người tạo ticket hơn;
- chatbot/template khuyến khích dùng từ “đăng nhập”;
- user population hoặc country mix thay đổi;
- taxonomy/annotation guideline thay đổi;
- source logs bắt đầu thu thập thêm kênh phản hồi;
- preprocessor phiên bản mới nối từ khác phiên bản cũ;
- classifier có drift và tự gán sai.

Nên báo cùng lúc **count, share, unique users, active user/booking denominator** (nếu có thể lấy đúng), và **human-labelled audit sample**. Khi so các tháng, cần giữ **cùng dictionary/model version** hoặc tái tính lại lịch sử theo version mới với chính sách restatement rõ; nếu không, sự tăng có thể chỉ do thay vectorizer.

### 13.4. Gắn nhãn và đánh giá human-in-the-loop

Với dữ liệu thật, trước huấn luyện:

1. Chọn mẫu có đủ loại ticket, thị trường, thời gian và trường hợp hiếm.
2. Viết **annotation rubric**, cách xử lý multi-intent, “khác/không rõ” và mô tả owner.
3. Có nhiều người gắn nhãn ở một tập chung để đo **agreement**, giải quyết bất đồng.
4. Khóa nhãn gold và chia theo thời gian/group trước khi tuning.
5. Đánh giá confusion theo **severity, minority intent, product, market, channel, ngôn ngữ**.
6. Định nghĩa loại lỗi nào được auto-route, loại nào phải review, cùng escalation path.
7. Theo dõi drift và feedback của nhân viên support về các phân loại sai.

**Không sử dụng các nhãn classifier đã tự dự đoán làm “ground truth” để tự chứng minh classifier đúng**; cần nhãn độc lập hoặc phương pháp weak supervision có đánh giá phù hợp.

### 13.5. Khi nào nên nâng cấp khỏi BoW/TF-IDF?

| Vấn đề nổi bật | Thử nghiệm phù hợp | Tradeoff |
| --- | --- | --- |
| Từ ghép tiếng Việt bị tách sai | Word segmentation có đánh giá domain | Phụ thuộc version/tokenizer |
| Nhiều lỗi chính tả/không dấu | Character n-grams hoặc normalizer có kiểm chứng | Vocabulary lớn; dễ gom sai |
| Synonyms/paraphrases | Sentence embeddings/hybrid retrieval | Chi phí, privacy, explainability |
| Cụm nhiều ngữ cảnh | N-grams, linear model có domain features | Sparse, overfit khi training ít |
| Văn bản rất dài | Chia đoạn có grain logic, BM25/embedding chunking | Rủi ro trùng và mất context |
| Nhiều topic trong một phản hồi | Multi-label/hierarchical classifiers | Tăng độ phức tạp gắn nhãn |
| Từ vựng thay đổi liên tục | Retrain có version, Hashing+TFIDF | Drift/collisions và giám sát |
| Cần quyết định nhạy cảm | Human review, calibrated thresholds, audit | Tốn nhân lực nhưng an toàn hơn |

BoW/TF-IDF là **baseline mạnh và minh bạch** khi từ khóa nghiệp vụ quan trọng; không cần nâng cấp chỉ vì công nghệ embedding mới. So sánh phải dùng **cùng tập đánh giá**, cùng costs và guardrails chứ không chỉ nhìn demo vài câu.

## 14. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| “BoW hiểu nghĩa câu” | Chỉ đếm term, bỏ ngữ cảnh xa | Kết hợp ngram, evaluation và semantic methods nếu cần |
| “Khoảng trắng tiếng Việt = ranh giới từ” | Từ nhiều âm tiết | Segmentation/phrase rules có kiểm định |
| “Count là số documents có từ” | Count≠document frequency | Tính `(X>0).sum(axis=0)` |
| “Từ được lặp hai lần nên df=2” | Chỉ một document chứa term | Đếm document presence |
| “IDF càng lớn càng nghiêm trọng” | IDF đo hiếm, không đo impact | Business labels/severity/cost |
| “TF-IDF raw và L2 giống nhau” | Norm thay trọng số thực tế | Chốt `norm` trong config |
| “Cosine0 chắc khác chủ đề” | Có thể synonyms không chung từ | Human relevance/embedding benchmark |
| “Cosine cao là xác suất cùng intent” | Similarity không calibrated probability | Classifier và labeled evaluation |
| “Bỏ ‘không’ cho sạch dữ liệu” | Đảo nghĩa câu phủ định | Stopword ablation |
| “Bỏ dấu tiếng Việt luôn tốt” | Dấu phân biệt nghĩa | Giữ dấu, đánh giá robustness |
| “Dùng `fit_transform` trên test cho tiện” | Fit vocab/IDF từ test | Train fit, test transform |
| “Fit TF-IDF tất cả text trước split không sao vì không dùng nhãn” | Unlabeled test vẫn leak vocabulary/df | Split trước khi fit |
| “Train/test không trùng message ID là đủ” | Same user/thread/template leakage | Group/time/near-duplicate audit |
| “Test accuracy 100% trên 6 mẫu là đủ” | Sample quá nhỏ, không đại diện | Nhiều data, per-class CI/validation |
| “Accuracy là metric duy nhất” | Rare classes có thể bị bỏ | Macro-F1, recall, confusion, costs |
| “Logistic predict_proba=0,9 tức chắc 90% đúng” | Chưa calibrated, drift có thể lớn | Reliability curve/heldout calibration |
| “Vector zero vẫn auto-route được” | Không có term nào trong vocab | Unknown/human-review fallback |
| “Rare term không liên quan riêng tư” | Tên/mã cá nhân thường hiếm | DLP, retention và ACL |
| “Regex phone/email là anonymizer hoàn chỉnh” | Bỏ sót nhiều kiểu PII | Privacy pipeline được thẩm định |
| “Top terms là nguyên nhân của complaint” | Correlation/model feature ≠ causality | Business diagnostics/counterfactual |
| “Tập development group CV là future time CV” | Chia group không giữ chronology | Rolling time + group-aware design |
| “Mỗi tháng fit IDF mới rồi so trực tiếp scores” | Trục/weights thay đổi | Frozen model/version hoặc restatement |
| “Điều chỉnh vocabulary sau khi xem test rồi báo test y nguyên” | Test đã bị dùng tuning | Future holdout mới |
| “Chỉ cần CountVectorizer là tự biết nhãn” | Features không phải classifier | Fit downstream model và kiểm định |
| “Tổng số lần từ xuất hiện bằng số khách gặp vấn đề” | Một khách lặp nhiều messages | Unique users/tickets và dedupe |

## 15. Bài tập tự thực hành

**Bài 1 — Ma trận BoW.** Với ba documents d0 “đặt_phòng lỗi lỗi”, d1 “đặt_phòng hoàn_tiền”, d2 “hoàn_tiền chậm”, hãy nêu vocabulary cố định, kích thước ma trận và ba hàng count BoW theo thứ tự đã học.

**Bài 2 — Binary BoW và n-gram.** Chuyển d0 sang binary BoW. Liệt kê hai bigrams trong d0. Trong tình huống nào bigram giúp hiểu phủ định hơn unigram?

**Bài 3 — TF khác DF.** Trong mini corpus, “lỗi” xuất hiện hai lần ở d0. Vì sao document frequency của “lỗi” chỉ bằng 1? Tính DF của từng term.

**Bài 4 — Smoothed IDF.** Với \(N=3\), tính IDF của term có df1 và term có df2 theo công thức scikit-learn với `smooth_idf=True`. Tại sao một term xuất hiện trong mọi document không được coi là “quan trọng vì IDF cao”?

**Bài 5 — Raw và L2 TF-IDF.** Tính TF-IDF thô của d0, sau đó chia cho L2 norm và nêu hai trọng số khác 0 sau chuẩn hóa.

**Bài 6 — Cosine similarity.** Tính/đọc cosine của d0–d1, d1–d2, d0–d2. Cặp nào giống nhất về từ vựng? Có được suy cặp đó cùng root cause không?

**Bài 7 — Sparse memory.** Với 100.000 documents, 50.000 terms và float64 dense, cần bao nhiêu bytes? Vì sao sparse CSR hợp lý hơn? `toarray()` an toàn trong ví dụ nào?

**Bài 8 — Tách từ tiếng Việt.** Giải thích vì sao “đăng nhập”, “mã giảm giá”, “hoàn tiền” không nên luôn tách thành các âm tiết độc lập. Nêu giới hạn của từ điển phrase joining trong bài.

**Bài 9 — Phủ định.** Chứng minh “Đăng nhập được” và “Không đăng nhập được” thành cùng chuỗi token nếu bỏ từ “không”. Vì sao stopword list có thể gây sai nhãn?

**Bài 10 — PII.** Nếu một ticket chứa email, số điện thoại và mã đặt phòng, có nên fit vectorizer trực tiếp rồi chia sẻ vocabulary? Nêu những biện pháp tối thiểu và lý do regex minh họa chưa đủ.

**Bài 11 — Train/test leakage.** Với 18 phản hồi, số train/test, nhãn và số người dùng mỗi tập là bao nhiêu? Vì sao train-only IDF cần thiết và tại sao “thất” ở test bị OOV là tình trạng hợp lệ?

**Bài 12 — Zero vector.** Khi test message chỉ chứa terms chưa từng có trong vocab train, kết quả vectorizer là gì? Classifier có thể vẫn trả nhãn không? Quy tắc nghiệp vụ nào nên áp dụng?

**Bài 13 — Confusion matrix.** Giả sử *một model giả định khác* có confusion matrix hàng true, cột predicted (thứ tự thanh_toán, hoàn_tiền, đăng_nhập):

\[
\begin{bmatrix}
2&0&0\\
1&1&0\\
0&0&2
\end{bmatrix}.
\]

Tính accuracy, recall lớp hoàn_tiền, precision lớp thanh_toán và macro-F1. Kết quả này **không phải** kết quả thực thi classifier của bài.

**Bài 14 — Group validation.** Hai development folds nhóm c01/c03/c05 và c02/c04/c06 có giữ user disjoint không? Có được gọi là chronological validation không? Tại sao future holdout c07..c09 vẫn cần?

**Bài 15 — Tập corpus thay đổi.** Thêm d3 chỉ chứa “đặt_phòng” vào mini corpus. Tính document frequency mới của “đặt_phòng” và IDF mới của nó. Có nên so trực tiếp TF-IDF scores từ hai vectorizers fit trên hai corpora khác nhau không?

**Bài 16 — Memo phân tích.** Viết khoảng 8–10 câu cho đội sản phẩm mô tả BoW/TF-IDF giải quyết việc gì, cách token hóa tiếng Việt, nhãn và split, giới hạn cosine, rủi ro leakage/PII, metric cần kiểm tra, kế hoạch giám sát drift và nguyên tắc dùng kết quả cho quyết định hỗ trợ.

### Đáp án tự đối chiếu

1. **Bài 1:** \(V=[\text{chậm},\text{hoàn\_tiền},\text{lỗi},\text{đặt\_phòng}]\). Ma trận **3×4**, hàng lần lượt **d0=[0,0,2,1]**, **d1=[0,1,0,1]**, **d2=[1,1,0,0]**. Đây là count occurrences theo tài liệu, không có thứ tự từ trong vector.

2. **Bài 2:** Binary d0 là **[0,0,1,1]**; d0 có bigrams **“đặt_phòng lỗi”** và **“lỗi lỗi”**. Với “không đăng_nhập”, bigram lưu “không đăng_nhập” nên phân biệt một phần với “đăng_nhập” đứng đơn lẻ; vẫn không đủ hiểu mọi kiểu phủ định/phụ thuộc ngữ pháp.

3. **Bài 3:** \(df(w)\) đếm **số documents có term**, nên “lỗi” chỉ có d0 ⇒ **df1** dù TF trong d0 bằng 2. Kết quả theo vocabulary là **[1,2,1,2]**.

4. **Bài 4:** \(\mathrm{idf}_{df1}=\ln(4/2)+1≈\boxed{1,693147}\); \(\mathrm{idf}_{df2}=\ln(4/3)+1≈\boxed{1,287682}\). Nếu df=N, IDF bằng \(\ln((N+1)/(N+1))+1=\boxed{1}\). Term phổ biến có độ phân biệt theo document thấp; cũng không thể suy term phổ biến hay hiếm có mức severity nào chỉ từ IDF.

5. **Bài 5:** D0 raw weights theo vocabulary là **[0,0,3,386294,1,287682]**. Sau L2: **[0,0,0,934702,0,355432]**. Count “lỗi” lặp hai lần được nhân vào TF trước normalization.

6. **Bài 6:** d0–d1 cosine≈**0,251329**; d1–d2≈**0,428046**; d0–d2=**0**. D1–d2 giống nhau nhất về **TF-IDF lexical overlap** trong bộ dựng. Không suy cùng root cause hoặc cùng nhãn nghiệp vụ từ cosine đơn thuần.

7. **Bài 7:** Dense float64 cần \(100.000×50.000×8=\boxed{40.000.000.000}\) bytes ≈**40 GB thập phân**, chưa kể overhead. CSR tiết kiệm khi phần lớn entries=0; `toarray()` chỉ dùng hợp lý với ví dụ mini **3×4**, không ép cả corpus thực thành dense.

8. **Bài 8:** Tiếng Việt có **từ nhiều âm tiết**; khoảng trắng tách âm tiết, nên “đăng nhập” có thể cần một term `đăng_nhập`. Phrase joining bài dùng một **danh sách cố định**, không xử lý hết các biến thể, từ chen, typo, từ đồng nghĩa hoặc đa nghĩa. Production cần tokenizer/segmentation được đánh giá riêng.

9. **Bài 9:** `preprocess_vi("Không đăng nhập được")` = `"không đăng_nhập được"`, còn câu khẳng định là `"đăng_nhập được"`. Bỏ token “không” khiến **cả hai thành “đăng_nhập được”**, dù hàm ý tình trạng trái nhau. Do đó không bỏ phủ định bằng stopword list chung.

10. **Bài 10:** **Không** chia sẻ raw/vocab chứa PII. Cần lawful purpose/permissions, dedupe, redaction phù hợp (DLP/NER và audit), access control, retention, kiểm tra debug logs và hạn chế truy cập từ vựng/tokens hiếm. Regex email/phone minh họa có thể bỏ sót mã booking, số viết có dấu cách, địa chỉ, tên riêng, nên không phải anonymizer hoàn chỉnh.

11. **Bài 11:** Train **12 messages**, **6 users c01..c06**, mỗi nhãn 4; future test **6 messages**, **3 users c07..c09**, mỗi nhãn 2. Fit vocab/IDF trên train để không dùng phân bố test; “thất” mới xuất hiện ở test là OOV, `transform` bỏ qua **đúng theo học ngoài mẫu**, nhưng cần theo dõi drift.

12. **Bài 12:** OOV-only text tạo sparse vector **toàn 0**, \(\|x\|=0\). Classifier có thể vẫn đưa ra nhãn từ intercept/prior nhưng không có lexical evidence. Nên có **unknown/human-review path**, đo zero-vector/OOV rate và không auto-route nội dung nhạy cảm khi thiếu tín hiệu.

13. **Bài 13:** Có 5 dự đoán đúng trên 6 ⇒ **accuracy = 5/6 ≈ 83,33%**. Recall hoàn_tiền **1/2=50%**. Precision thanh_toán **2/3≈66,67%**. F1 thanh_toán \(2×(2/3)×1/((2/3)+1)=\boxed{0,8}\); F1 hoàn_tiền \(2×1×(1/2)/(1+(1/2))=\boxed{2/3}\); F1 đăng_nhập **1**. Macro-F1 \((0,8+2/3+1)/3≈\boxed{0,8222}\). Đây là **ma trận giả định để tính tay**, không phải classifier metrics được đo từ code.

14. **Bài 14:** Hai folds có **user sets không trùng nhau** ở train/val, mỗi bên gồm 3 users ×2 messages và có một user từ mỗi intent. Nhưng fold đảo chiều có thể fit các phản hồi ngày muộn hơn và validation trên ngày sớm hơn, nên **không phải chronological validation**. Future test c07..c09 sau ngày cutoff vẫn cần và không được dùng khi tuning.

15. **Bài 15:** Thêm d3 “đặt_phòng” làm \(N=4\) và \(df(\text{đặt\_phòng})=3\). IDF mới \(\ln((1+4)/(1+3))+1=\ln(5/4)+1≈\boxed{1,223144}\), thấp hơn IDF cũ≈1,287682. Không so trực tiếp TF-IDF vectors/scores khi khác **vocabulary và fitted IDF** nếu không có điều chỉnh/chuẩn mốc chung; giữ model version.

16. **Bài 16:** Ví dụ memo: “BoW và TF-IDF giúp chuyển phản hồi văn bản thành ma trận số để đếm thuật ngữ, tìm câu gần nhau và tạo features cho model phân loại. BoW giữ số lần term xuất hiện còn TF-IDF tăng trọng số các terms có document frequency thấp trong corpus fit, theo một quy tắc IDF phải được ghi phiên bản. Tiếng Việt có từ nhiều âm tiết nên cần tokenization/phrase segmentation, đồng thời giữ dấu và các từ phủ định quan trọng như ‘không’. Bộ minh họa có 18 phản hồi tổng hợp, chia 12 train/6 test theo thời gian và không trùng người dùng. Từ vựng/IDF chỉ được fit trên train, còn test dùng transform để tránh rò rỉ thông tin tương lai. Cosine TF-IDF đo lexical overlap, không phải xác suất cùng root cause hay bằng chứng nhân quả. Đánh giá classifier cần confusion matrix, per-class recall/F1, macro-F1 và kiểm tra zero-vector/OOV, không chỉ accuracy trên sáu mẫu. Việc redaction PII bằng regex là chưa đủ để công bố dữ liệu hoặc cho phép truy cập. Nếu triển khai cần nhiều nhãn human-reviewed, giám sát drift từ mới, chất lượng theo nhóm và có human-review cho các phản hồi khó. Chỉ dùng hệ thống làm gợi ý hỗ trợ sau khi xác nhận privacy, quy trình vận hành và ngưỡng chất lượng.”

## 16. Checklist triển khai phân tích nội dung

### Nguồn dữ liệu và quyền riêng tư

- [ ] Xác định một document là một tin nhắn, ticket hay cả thread, không đếm lẫn.
- [ ] Chốt ID chính, user/thread grouping, timestamp và logical deduplication.
- [ ] Có lý do xử lý dữ liệu hợp lệ, access control, retention và quyền xóa.
- [ ] Mask PII/secret theo chính sách **trước** khi ghi debug logs hoặc xuất vocabulary.
- [ ] Không cho rằng regex bắt email/phone đã đủ anonymize.
- [ ] Kiểm tra missing text, template reply, duplicated messages và ngôn ngữ lạ.
- [ ] Có nhãn primary/multi-label/unknown với guideline, owner và agreement audit.
- [ ] Không dùng các nhãn model dự đoán làm ground truth duy nhất.
- [ ] Xem xét content moderation và kênh xử lý urgent/sensitive ticket độc lập.

### Token hóa và vector hóa

- [ ] Chốt Unicode normalization, casefold, xử lý dấu/emoji/số/URL.
- [ ] Có quy tắc Vietnamese segmentation/phrase joining và version.
- [ ] Kiểm tra từ “không”, “chưa”, “đừng” trước khi bỏ stopwords.
- [ ] Chốt `token_pattern` và n-gram range, không giả định khoảng trắng luôn là từ.
- [ ] Nêu rõ Count BoW hay Binary BoW.
- [ ] Tính document frequency khác total token count.
- [ ] Nếu dùng TF-IDF, chốt `smooth_idf, sublinear_tf, norm` và công thức.
- [ ] Fit vocabulary, IDF, min_df/max_df và preprocessing learned chỉ trên train.
- [ ] Giữ sparse representation khi corpus lớn; đo nnz/density/memory.
- [ ] Giữ tokenizer/vectorizer artifact để transform inference cùng không gian features.
- [ ] Kiểm tra OOV rate, terms hiếm, zero vectors và empty documents.
- [ ] Không xem IDF, cosine hoặc model feature coefficient là chỉ báo severity/cause.

### Đánh giá và vận hành

- [ ] Split theo time và user/thread/booking group khi cần.
- [ ] Tách development tuning khỏi future untouched test.
- [ ] Đảm bảo cùng corpus/labels khi so BoW và TF-IDF.
- [ ] Với retrieval, đánh giá relevance@k/ndcg hoặc human rating.
- [ ] Với classifier, báo per-class precision/recall/F1, macro-F1, confusion và support.
- [ ] Không gọi `predict_proba` calibrated nếu chưa có kiểm tra reliability.
- [ ] Báo uncertainty và giới hạn khi test chỉ có ít phản hồi.
- [ ] Có error review theo intent, sản phẩm, thị trường, ngôn ngữ và channel.
- [ ] Có negative/near-duplicate/negation/synonym challenge set.
- [ ] Theo dõi temporal drift, source coverage, annotation changes, IDF/vocab versions.
- [ ] Định nghĩa human-review/abstention cho low signal và nhãn nhạy cảm.
- [ ] Đánh giá impact của auto-routing bằng metrics hoạt động, không suy ra từ offline F1.
- [ ] Có monitoring, version rollback và data deletion support.
- [ ] Không coi bộ số liệu tổng hợp là benchmark production.

## 17. Ghi nhớ

- **Bag-of-words:** biểu diễn mỗi document bằng **số lần/hiện diện của terms** theo vocabulary; bỏ phần lớn trật tự và ngữ nghĩa.
- Mini corpus **3 câu, 4 terms** có count vectors **[0,0,2,1]**, **[0,1,0,1]**, **[1,1,0,0]**.
- **Document frequency** đếm số tài liệu có term, không phải số lần term lặp trong một tài liệu.
- TF-IDF theo cấu hình smooth của scikit-learn: \(idf=\ln((1+N)/(1+df))+1\); df1→**1,693147**, df2→**1,287682** với N=3.
- D0 TF-IDF thô có weight “lỗi” **3,386294** nhưng sau L2 là **0,934702**; phải chốt normalization.
- **Cosine lexical** d0–d1≈**0,251329**, d1–d2≈**0,428046**, d0–d2=**0**; không chứng minh cùng/khác nghĩa hay nguyên nhân.
- **Tiếng Việt có từ nhiều âm tiết**: cần tách “đăng nhập”, “hoàn tiền”, “đặt phòng” có chủ đích; từ điển underscore trong bài chỉ là minh họa.
- **Không bỏ phủ định máy móc**; giữ dấu tiếng Việt và kiểm tra cách viết mới, typo, code-switch.
- Bộ dataset mô phỏng có **18 phản hồi**, **12 train/6 future test**, **9 users** không trùng phía train/test.
- **Fit vocabulary và IDF trên train**, dùng transform test; từ “thất” mới ở test bị OOV là hành vi đúng của vectorizer ngoài mẫu.
- BoW/TF-IDF vectors có thể dùng retrieval hoặc classifier, nhưng **không tự phân loại hay hiểu ngữ nghĩa**; cần nhãn, baselines và evaluation.
- Accuracy, macro-F1, per-class recall, confusion và error audit phải được đọc cùng nhau; **sáu test messages không đủ chứng minh production readiness**.
- OOV-only text có **zero vector**, classifier vẫn có thể đưa ra nhãn vì intercept, cần **unknown/human-review**.
- **TF-IDF không ẩn danh hóa dữ liệu**: vocabulary/terms hiếm có thể tiết lộ thông tin; cần privacy pipeline, access control và retention.
- Nếu dùng kết quả để ra quyết định kinh doanh, tách **tín hiệu từ vựng**, **nhãn nghiệp vụ**, **xu hướng theo thời gian** và **giả thuyết nhân quả**.

Tư duy **“chốt grain và mục đích phân tích → bảo vệ dữ liệu nhạy cảm → chuẩn hóa/tách từ tiếng Việt → xây BoW và TF-IDF có công thức/phiên bản rõ → kiểm tra sparse/OOV/cosine → chỉ fit trên training corpus → đánh giá downstream task với dữ liệu nhãn và nhóm khách hàng độc lập → rà lỗi, phủ định, synonyms, drift và fairness → kết hợp human review trước quyết định”** giúp người làm DATA_ANALYTICS biểu diễn bag-of-words và TF-IDF cho phân tích nội dung một cách rõ ràng, tái lập được, có trách nhiệm và hữu ích cho cải tiến sản phẩm.
