# Phân loại văn bản bằng TF-IDF với Naive Bayes, logistic regression và SVM

Một hệ thống hỗ trợ khách hàng có thể nhận hàng nghìn yêu cầu mỗi ngày: không đăng nhập được, cần hoàn tiền, thanh toán thất bại hoặc ứng dụng gặp lỗi. Nếu nhân viên phải đọc và phân loại thủ công từng yêu cầu, thời gian phản hồi tăng và việc điều phối dễ thiếu nhất quán. Một mô hình phân loại văn bản có thể đề xuất nhóm xử lý để nhân viên ưu tiên và chuyển yêu cầu tới đúng bộ phận.

Trong dự án này, bạn xây dựng một quy trình phân loại văn bản bằng TF-IDF và so sánh ba mô hình học máy cổ điển: Multinomial Naive Bayes, Logistic Regression và Linear Support Vector Machine (Linear SVM). Cả ba mô hình dùng cùng dữ liệu huấn luyện, cùng cách chia tập và cùng biểu diễn văn bản để phép so sánh tập trung vào khác biệt giữa thuật toán. Bạn sẽ đánh giá bằng nhiều metric, đọc confusion matrix, phân tích lỗi và đưa ra lựa chọn có bằng chứng cùng giới hạn khái quát.

Bài học thuộc chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Dự án này đi qua một quy trình học máy có thể tái lập từ dữ liệu văn bản tới báo cáo lựa chọn mô hình.

Sau dự án, bạn có thể:

- Xác định bài toán phân loại văn bản, đơn vị dự đoán và nhãn.
- Kiểm tra chất lượng nhãn, dữ liệu trùng lặp và mất cân bằng lớp.
- Tiền xử lý văn bản tiếng Việt phù hợp với TF-IDF.
- Tạo đặc trưng n-gram bằng TfidfVectorizer.
- Huấn luyện Multinomial Naive Bayes, Logistic Regression và Linear SVM.
- So sánh mô hình trên cùng split và cùng metric.
- Dùng cross-validation để chọn siêu tham số mà không nhìn vào test set.
- Phân tích precision, recall, macro-F1 và confusion matrix.
- Kiểm tra độ ổn định qua nhiều lần chia hoặc nhiều seed.
- Đưa ra quyết định lựa chọn mô hình, nêu bằng chứng và giới hạn.

## 1. Bài toán và phạm vi dự án

### 1.1. Tình huống

Một nền tảng dịch vụ nhận yêu cầu hỗ trợ bằng tiếng Việt. Mỗi yêu cầu có một đoạn văn bản ngắn do khách hàng viết. Hệ thống cần dự đoán yêu cầu thuộc một trong ba nhóm:

| Nhãn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| tai_khoan | Đăng nhập, mật khẩu, hồ sơ tài khoản | Không đăng nhập được, quên mật khẩu |
| thanh_toan | Thanh toán, giao dịch, hóa đơn, hoàn tiền | Giao dịch bị từ chối, cần hoàn tiền |
| ky_thuat | Lỗi ứng dụng, thiết bị hoặc chức năng | Ứng dụng bị treo, trang không tải |

Đây là bài toán phân loại đa lớp, mỗi văn bản được gán một nhãn chính. Nếu một yêu cầu thực tế có nhiều vấn đề, quy trình gán nhãn phải xác định nhãn chính theo quy tắc nghiệp vụ hoặc chuyển sang bài toán multi-label; không tự ép nhãn theo suy đoán của mô hình.

### 1.2. Đầu vào và đầu ra

- Đầu vào: một văn bản tiếng Việt đã được kiểm tra theo schema.
- Đầu ra: nhãn dự đoán và, nếu mô hình hỗ trợ, score hoặc xác suất theo từng lớp.
- Đơn vị dự đoán: một yêu cầu hỗ trợ.
- Mục đích: đề xuất nhóm xử lý để nhân viên xem xét, không tự động từ chối hay giải quyết yêu cầu.

### 1.3. Tiêu chí thành công

Không đặt trước một con số accuracy tùy ý. Trước khi huấn luyện, hãy thống nhất:

- Metric chính, ví dụ macro-F1 nếu các nhóm đều quan trọng.
- Mức recall tối thiểu cho nhóm có chi phí bỏ sót cao.
- Mức latency và tài nguyên có thể chấp nhận.
- Tỷ lệ yêu cầu được phép chuyển sang nhân viên xem xét.
- Cách xử lý khi score thấp hoặc mô hình không chắc chắn.

Mô hình được chọn phải tốt hơn baseline hợp lý, có lỗi hiểu được và đáp ứng điều kiện triển khai của bài toán.

## 2. Dữ liệu và quy tắc gán nhãn

### 2.1. Cấu trúc dữ liệu

Chuẩn bị file CSV, ví dụ support_requests.csv, có ít nhất hai cột:

| text | label |
| --- | --- |
| Tôi quên mật khẩu và không thể đăng nhập | tai_khoan |
| Giao dịch bị trừ tiền nhưng đơn chưa cập nhật | thanh_toan |
| Ứng dụng bị treo khi mở trang chủ | ky_thuat |

Các dòng trên chỉ là ví dụ minh họa cấu trúc, không phải dữ liệu đủ để huấn luyện một mô hình đáng tin cậy. Bộ dữ liệu thật cần có đủ số mẫu cho từng lớp, nhiều cách diễn đạt và những trường hợp khó phân biệt.

### 2.2. Quy tắc gán nhãn

Trước khi thu thập dữ liệu, viết hướng dẫn gán nhãn:

- Một yêu cầu có nhiều vấn đề thì chọn vấn đề chính theo tiêu chí nào?
- Yêu cầu chỉ hỏi thông tin chung được đưa vào lớp nào?
- Văn bản thiếu ngữ cảnh hoặc không đủ thông tin được gán nhãn ra sao?
- Nội dung spam, quảng cáo hoặc không liên quan có lớp riêng hay bị loại?
- Khi hai người gán nhãn bất đồng, ai phân xử?

Không dùng mô hình để tự tạo nhãn cho tập test. Nhãn đánh giá phải đến từ quy trình gán nhãn độc lập và có thể kiểm tra.

### 2.3. Kiểm tra dữ liệu trước khi chia tập

Kiểm tra:

- Văn bản rỗng, null hoặc chỉ có khoảng trắng.
- Nhãn ngoài danh sách cho phép.
- Dòng trùng lặp hoàn toàn.
- Cùng một văn bản nhưng mang nhãn khác nhau.
- Nhiều bản ghi gần giống nhau do cùng template hoặc cùng hội thoại.
- Phân phối số lượng mẫu theo lớp.
- Dữ liệu theo thời gian, người dùng hoặc ticket/thread.

Nếu các câu gần như giống hệt nhau xuất hiện ở cả train và test, metric có thể cao giả tạo vì mô hình đã gặp nội dung tương tự. Với dữ liệu nhiều yêu cầu từ cùng khách hàng, hội thoại hoặc template, cân nhắc chia theo group hoặc theo thời gian để kiểm tra khả năng tổng quát hóa thực tế.

### 2.4. Khám phá phân phối nhãn

Đếm số mẫu mỗi lớp và tính tỷ lệ:

$$
p_k=\frac{n_k}{N},
$$

trong đó n_k là số mẫu lớp k, N là tổng số mẫu. Nếu một lớp chiếm phần lớn, accuracy có thể cao ngay cả khi mô hình bỏ sót lớp nhỏ. Vì vậy, lưu phân phối lớp trước và sau khi chia tập.

## 3. Chia dữ liệu để so sánh công bằng

Chia dữ liệu thành train và test trước khi huấn luyện. Tập train dùng để fit vectorizer, huấn luyện và chọn siêu tham số bằng cross-validation. Test chỉ dùng một lần ở bước đánh giá cuối sau khi đã chọn cấu hình.

### 3.1. Stratified split

Với phân loại đa lớp, train_test_split(..., stratify=y) giúp duy trì tỷ lệ lớp gần với toàn bộ dữ liệu. Ví dụ có thể dùng 80% train và 20% test, nhưng tỷ lệ thực tế phụ thuộc kích thước dữ liệu và số mẫu hiếm.

Không chia ngẫu nhiên nếu dữ liệu có quan hệ phụ thuộc:

- Cùng một ticket hoặc hội thoại có nhiều message.
- Cùng khách hàng tạo nhiều yêu cầu gần giống nhau.
- Nhiều bản ghi được sinh từ một template.
- Dữ liệu có thứ tự thời gian và mục tiêu là dự đoán tương lai.

Trong các trường hợp này, dùng group split hoặc temporal split. Chia theo thời gian thường phù hợp hơn nếu production luôn dự đoán yêu cầu đến sau thời điểm huấn luyện.

### 3.2. Tránh data leakage

Vectorizer phải được fit trên train, sau đó transform validation/test. Nếu fit TF-IDF trên toàn bộ dữ liệu trước khi chia, vocabulary và IDF đã sử dụng thông tin từ test. Dù không dùng nhãn test, đây vẫn là rò rỉ thông tin về phân phối dữ liệu.

Đặt TfidfVectorizer bên trong Pipeline của scikit-learn để mỗi fold chỉ fit vectorizer trên phần train của fold đó.

### 3.3. Giữ test set độc lập

Không thử nhiều cấu hình trên test rồi chọn cấu hình có điểm cao nhất. Làm như vậy khiến test trở thành một phần của quá trình lựa chọn và kết quả cuối lạc quan hơn khả năng tổng quát hóa thật. Mọi lựa chọn siêu tham số phải dựa trên cross-validation của train; test chỉ xác nhận cấu hình cuối.

## 4. Tiền xử lý văn bản tiếng Việt

Văn bản tiếng Việt có dấu, từ ghép nhiều âm tiết và cách viết không đồng nhất. Một cụm từ như “ngân hàng” gồm hai âm tiết nhưng thường mang một ý nghĩa từ vựng. Nếu chỉ tách theo khoảng trắng, vectorizer xem “ngân” và “hàng” là hai token độc lập.

### 4.1. Chuẩn hóa cơ bản

Có thể áp dụng:

- Chuẩn hóa Unicode về NFC để thống nhất cách biểu diễn ký tự.
- Loại khoảng trắng thừa.
- Chuẩn hóa chữ hoa/chữ thường nếu không mang ý nghĩa phân loại.
- Thay URL, email hoặc mã định danh bằng token chung nếu chúng không cần thiết.
- Giữ dấu tiếng Việt.

Không loại bỏ từ phủ định như “không”, “chưa”, “không thể”. Những từ này có thể đảo ý nghĩa câu. Cũng không xóa toàn bộ số nếu số phiên bản, mã lỗi hoặc thời hạn có giá trị dự đoán.

### 4.2. Word segmentation

Với word n-gram, nên dùng bộ tách từ tiếng Việt. Trong ví dụ, dùng underthesea.word_tokenize(..., format="text"), trả về các từ ghép được nối bằng dấu gạch dưới. Ví dụ, cụm “ngân hàng” có thể trở thành ngân_hàng.

Không phải mọi miền dữ liệu đều cần cùng một mức tiền xử lý. Hãy kiểm tra lỗi do từ viết tắt, teencode, lỗi chính tả, tên sản phẩm và từ chuyên ngành. Từ điển phân đoạn có thể không nhận ra tên riêng hoặc thuật ngữ nội bộ.

### 4.3. Word n-gram và character n-gram

- Word n-gram biểu diễn từ hoặc chuỗi từ; dễ diễn giải và có thể nắm bắt cụm từ.
- Character n-gram biểu diễn chuỗi ký tự; hữu ích khi có lỗi chính tả, biến thể cách viết hoặc từ chưa có trong từ điển.
- Có thể thử riêng hai loại hoặc kết hợp chúng, nhưng phải xem đây là một thay đổi feature pipeline và đánh giá bằng cùng quy trình.

Trong dự án chính, ta dùng word n-gram sau word segmentation để so sánh ba thuật toán. Sau đó có thể chạy thí nghiệm mở rộng với character n-gram.

## 5. Biểu diễn văn bản bằng TF-IDF

Mô hình học máy cổ điển không trực tiếp xử lý câu chữ. Ta chuyển văn bản thành vector số. TF-IDF gán trọng số cho token dựa trên mức độ xuất hiện trong một văn bản và mức độ phổ biến của token trong toàn bộ tập train.

### 5.1. Term Frequency

TF (term frequency) đo mức độ xuất hiện của term trong một văn bản. Có nhiều cách chuẩn hóa, chẳng hạn số lần xuất hiện hoặc tần suất đã chuẩn hóa theo độ dài văn bản.

### 5.2. Inverse Document Frequency

IDF giảm trọng số các token xuất hiện trong nhiều văn bản và tăng trọng số tương đối của token ít phổ biến hơn:

$$
idf(t)=\log\left(\frac{1+N}{1+df(t)}\right)+1,
$$

trong đó N là số văn bản train và df(t) là số văn bản chứa token t. Công thức trên là dạng smooth IDF thường dùng trong TfidfVectorizer của scikit-learn.

### 5.3. Trọng số TF-IDF

Trọng số trước chuẩn hóa có thể viết:

$$
w_{t,d}=tf(t,d)\times idf(t).
$$

Sau đó vector thường được chuẩn hóa L2 để các văn bản có độ dài khác nhau dễ so sánh hơn. Một token phổ biến như “tôi” có thể nhận trọng số IDF thấp; cụm đặc trưng như “hoàn tiền” hoặc “không đăng nhập” có thể mang nhiều thông tin phân biệt hơn trong corpus cụ thể.

### 5.4. Vì sao dùng n-gram?

- unigram (1,1): từng token riêng lẻ.
- bigram (2,2): cặp token liên tiếp.
- (1,2): kết hợp unigram và bigram.

Bigram giúp giữ một phần ngữ cảnh như “không đăng nhập”, “hoàn tiền” hoặc “mã otp”. Tuy nhiên, n-gram lớn làm số chiều tăng nhanh và có thể tạo nhiều đặc trưng hiếm. Hãy chọn n-gram bằng validation, không chọn theo kết quả test.

### 5.5. Ma trận thưa

Mỗi văn bản chỉ chứa một phần nhỏ trong toàn bộ vocabulary. Ma trận TF-IDF vì vậy thường rất thưa (sparse). scikit-learn lưu các giá trị khác 0 theo cấu trúc sparse matrix để tiết kiệm bộ nhớ. Không chuyển ma trận lớn sang dense bằng toarray() nếu không có lý do và ngân sách bộ nhớ rõ ràng.

## 6. Ba thuật toán cần so sánh

### 6.1. Multinomial Naive Bayes

Multinomial Naive Bayes (MNB) ước lượng xác suất lớp và xác suất token theo lớp, với giả định các token độc lập có điều kiện khi biết lớp. Dạng suy luận:

$$
\hat{c}=\arg\max_c
\left[
\log P(c)+\sum_t x_t\log P(t\mid c)
\right],
$$

trong đó x_t là trọng số hoặc số lần xuất hiện của token t. TF-IDF là đặc trưng không âm nên thường có thể dùng với MNB, dù giả định sinh dữ liệu ban đầu của mô hình gắn với số đếm từ.

Tham số alpha dùng để làm trơn xác suất, tránh xác suất bằng 0 cho token chưa thấy trong một lớp. MNB thường huấn luyện nhanh và là baseline mạnh cho phân loại văn bản.

### 6.2. Logistic Regression

Logistic Regression là mô hình tuyến tính phân biệt. Với nhiều lớp, mô hình học trọng số cho từng lớp và chuyển score thành xác suất qua softmax. Regularization giúp kiểm soát trọng số khi vocabulary có nhiều chiều.

- C nhỏ hơn thường regularize mạnh hơn.
- C lớn hơn cho phép mô hình khớp dữ liệu train linh hoạt hơn.
- class_weight có thể điều chỉnh ảnh hưởng của các lớp khi dữ liệu mất cân bằng.

Logistic Regression thường cung cấp predict_proba, thuận tiện nếu cần xem độ tin cậy hoặc chọn ngưỡng. Xác suất vẫn cần được kiểm tra calibration trên dữ liệu phù hợp.

### 6.3. Linear Support Vector Machine

Linear SVM tìm một siêu phẳng phân tách các lớp với biên (margin) lớn. LinearSVC thường phù hợp với không gian TF-IDF nhiều chiều và thưa.

- C điều khiển mức phạt cho lỗi phân loại so với độ rộng margin.
- C nhỏ hơn tăng regularization.
- C lớn hơn phạt lỗi train mạnh hơn và có thể làm mô hình nhạy với outlier.

LinearSVC không cung cấp xác suất đã hiệu chỉnh qua predict_proba mặc định. Nó trả decision_function; không diễn giải trực tiếp score này như xác suất. Nếu thật sự cần probability, có thể dùng calibration trên dữ liệu validation riêng, nhưng phải đưa bước calibration vào quy trình đánh giá.

### 6.4. So sánh đặc tính

| Mô hình | Điểm mạnh | Điểm cần chú ý |
| --- | --- | --- |
| MultinomialNB | Nhanh, ít tham số, baseline tốt cho văn bản | Giả định độc lập token; alpha ảnh hưởng kết quả |
| Logistic Regression | Tuyến tính, regularization rõ, có thể trả probability | Cần chọn C; có thể tốn thời gian hơn NB |
| Linear SVM | Thường mạnh với TF-IDF sparse, tối ưu margin | Score không phải probability; cần kiểm tra hội tụ |

Không có mô hình tốt nhất trong mọi corpus. Kết quả phụ thuộc nhãn, kích thước dữ liệu, độ dài văn bản, mất cân bằng và cách tiền xử lý.

## 7. Baseline và thiết kế so sánh

Trước khi so sánh ba thuật toán, tạo baseline đơn giản để biết mô hình có học được tín hiệu hữu ích hay không.

### 7.1. Dummy baseline

DummyClassifier với chiến lược most_frequent luôn dự đoán lớp phổ biến nhất. Với dữ liệu mất cân bằng, accuracy của baseline này có thể khá cao nhưng macro-F1 thường thấp. Một mô hình phức tạp chỉ có ý nghĩa nếu cải thiện so với baseline theo metric liên quan.

### 7.2. Cố định những yếu tố cần giữ nguyên

Để so sánh thuật toán:

- Cùng tập train/test.
- Cùng quy tắc tiền xử lý và word segmentation.
- Cùng vectorizer và feature settings ở vòng so sánh đầu.
- Cùng metric và cùng danh sách class.
- Cùng cách xử lý dữ liệu thiếu hoặc lỗi.
- Cùng ngân sách tìm kiếm siêu tham số hoặc công bố rõ khác biệt.

Sau vòng so sánh đầu, có thể tối ưu riêng từng mô hình bằng cross-validation. Khi đó, mục tiêu là so sánh phiên bản tốt nhất có thể đạt được trong cùng ngân sách tuning, không còn chỉ so sánh thuật toán với cấu hình mặc định.

### 7.3. Tránh lợi thế do tuning không cân bằng

Nếu SVM được thử 100 cấu hình còn Naive Bayes chỉ dùng một cấu hình mặc định, kết quả tốt hơn của SVM có thể đến từ ngân sách tìm kiếm lớn hơn. Ghi số cấu hình, không gian tìm kiếm, số fold và metric chọn mô hình. Không dùng test set để quyết định khi nào dừng tuning.

## 8. Chuẩn bị môi trường và dữ liệu bằng Python

Ví dụ dùng Python, pandas, NumPy, scikit-learn và underthesea. Cài các thư viện trong môi trường dự án đã khóa phiên bản:

~~~bash
python -m pip install pandas numpy scikit-learn underthesea
~~~

### 8.1. Đọc và kiểm tra dữ liệu

~~~python
import re
import unicodedata

import numpy as np
import pandas as pd
from underthesea import word_tokenize

from sklearn.model_selection import train_test_split


def normalize_text(value):
    text = unicodedata.normalize("NFC", str(value))
    text = re.sub(r"\s+", " ", text).strip()
    return text


df = pd.read_csv("support_requests.csv")
required_columns = {"text", "label"}
if not required_columns.issubset(df.columns):
    raise ValueError(f"CSV cần có các cột: {required_columns}")

df = df.dropna(subset=["text", "label"]).copy()
df["text"] = df["text"].map(normalize_text)
df["label"] = df["label"].astype(str).str.strip()
df = df[df["text"].ne("") & df["label"].ne("")]

allowed_labels = {"tai_khoan", "thanh_toan", "ky_thuat"}
unexpected_labels = set(df["label"]) - allowed_labels
if unexpected_labels:
    raise ValueError(f"Nhãn ngoài ontology đã thống nhất: {unexpected_labels}")

# Phát hiện văn bản chuẩn hóa giống nhau nhưng mang nhãn khác nhau.
df["text_key"] = df["text"].str.lower()
label_counts = df.groupby("text_key")["label"].nunique()
conflicting_keys = label_counts[label_counts > 1].index
if len(conflicting_keys):
    raise ValueError(
        "Có văn bản trùng sau chuẩn hóa nhưng nhãn mâu thuẫn; "
        "hãy rà soát nhãn trước khi huấn luyện."
    )

# Loại các bản sao exact sau chuẩn hóa; giữ lại một bản ghi mỗi text_key.
df = df.drop_duplicates(subset=["text_key"]).reset_index(drop=True)
df = df.drop(columns=["text_key"])

class_counts = df["label"].value_counts()
if len(class_counts) < 2:
    raise ValueError("Cần ít nhất hai lớp để huấn luyện phân loại")
if class_counts.min() < 2:
    raise ValueError("Mỗi lớp cần ít nhất hai mẫu để stratified split")
test_size = 0.2
n_test = int(np.ceil(test_size * len(df)))
n_train = len(df) - n_test
if n_test < len(class_counts) or n_train < len(class_counts):
    raise ValueError("Train và test cần đủ chỗ cho ít nhất một mẫu mỗi lớp")

X = df["text"]
y = df["label"]
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=test_size,
    random_state=42,
    stratify=y,
)

print("Train:", len(X_train), "Test:", len(X_test))
print("Train class counts:")
print(y_train.value_counts())
print("Test class counts:")
print(y_test.value_counts())
if y_train.value_counts().min() < 2:
    raise ValueError("Train cần ít nhất hai mẫu mỗi lớp để chạy cross-validation")
~~~

Đoạn mã này dùng stratified random split khi các bản ghi độc lập. Nếu nhiều dòng cùng khách hàng, ticket hoặc template, cần thay bằng group-aware split; nếu mục tiêu dự báo dữ liệu tương lai, dùng temporal split. Kiểm tra số mẫu test của từng lớp sau khi chia; tập test phải đủ mẫu để metric theo lớp có ý nghĩa.

### 8.2. Tokenizer tiếng Việt

~~~python
def vietnamese_tokenizer(text):
    segmented = word_tokenize(text, format="text")
    return segmented.split()
~~~

Tokenizer phải giống nhau giữa lúc train và lúc inference. Hãy lưu phiên bản thư viện và pipeline cùng model artifact. Nếu không thể cài underthesea trong môi trường triển khai, cần đóng gói hoặc thay tokenizer bằng một triển khai đã được kiểm tra parity.

## 9. Xây dựng pipeline và huấn luyện ba mô hình

Đặt TF-IDF trong Pipeline để vectorizer chỉ học vocabulary và IDF từ dữ liệu train của từng lần fit. Ba mô hình bên dưới dùng cùng cấu hình TF-IDF ở vòng so sánh ban đầu.

### 9.1. Tạo pipeline

~~~python
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC


def make_pipeline(classifier):
    return Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                tokenizer=vietnamese_tokenizer,
                token_pattern=None,
                lowercase=True,
                strip_accents=None,
                ngram_range=(1, 2),
                min_df=2,
                max_df=0.98,
                sublinear_tf=True,
                max_features=200_000,
                dtype=np.float32,
            ),
        ),
        ("classifier", classifier),
    ])


models = {
    "Naive Bayes": make_pipeline(
        MultinomialNB(alpha=0.5)
    ),
    "Logistic Regression": make_pipeline(
        LogisticRegression(
            C=1.0,
            max_iter=2000,
            class_weight=None,
        )
    ),
    "Linear SVM": make_pipeline(
        LinearSVC(
            C=1.0,
            class_weight=None,
            max_iter=5000,
        )
    ),
}
~~~

min_df loại token xuất hiện quá ít, max_df loại token xuất hiện ở gần như mọi văn bản, còn max_features giới hạn kích thước vocabulary. Đây là giá trị khởi đầu minh họa; cần điều chỉnh dựa trên quy mô corpus và cross-validation. Không phải mọi corpus đều phù hợp với cùng các giá trị này.

### 9.2. Huấn luyện và dự đoán

~~~python
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix,
)


classes = sorted(y.unique())
all_models = {
    "Dummy": DummyClassifier(strategy="most_frequent"),
    **models,
}

fitted_models = {}
predictions = {}
rows = []

for name, estimator in all_models.items():
    estimator.fit(X_train, y_train)
    y_pred = estimator.predict(X_test)
    fitted_models[name] = estimator
    predictions[name] = y_pred

    rows.append({
        "model": name,
        "accuracy": accuracy_score(y_test, y_pred),
        "macro_f1": f1_score(
            y_test, y_pred,
            labels=classes,
            average="macro",
            zero_division=0,
        ),
        "weighted_f1": f1_score(
            y_test, y_pred,
            labels=classes,
            average="weighted",
            zero_division=0,
        ),
    })

    print(f"\n=== {name} ===")
    print(classification_report(
        y_test,
        y_pred,
        labels=classes,
        zero_division=0,
    ))
    print("Confusion matrix:")
    print(confusion_matrix(y_test, y_pred, labels=classes))

results = pd.DataFrame(rows).sort_values(
    "macro_f1",
    ascending=False,
)
print(results.to_string(index=False))
~~~

Đây là vòng baseline trên một split cố định, chưa phải bằng chứng rằng mô hình đứng đầu sẽ luôn tốt hơn. Sau bước này, dùng cross-validation trên train để chọn cấu hình, rồi fit lại trên toàn bộ train và chỉ đánh giá test ở cuối.

## 10. Đọc metric và confusion matrix

### 10.1. Accuracy

Accuracy là tỷ lệ dự đoán đúng trên toàn bộ mẫu:

\[
Accuracy=\frac{\text{số dự đoán đúng}}{N}.
\]

Accuracy dễ hiểu nhưng có thể che khuất lỗi ở lớp ít mẫu. Nếu 90% yêu cầu thuộc lớp thanh toán, mô hình dự đoán mọi yêu cầu là thanh toán có accuracy 90% nhưng không giúp phân loại các lớp còn lại.

### 10.2. Precision, recall và F1

Với một lớp đang xét:

\[
Precision=\frac{TP}{TP+FP},\qquad Recall=\frac{TP}{TP+FN},
\]

\[
F1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

- Precision cao: trong các yêu cầu được dự đoán thuộc lớp đó, tỷ lệ đúng cao.
- Recall cao: mô hình tìm được phần lớn yêu cầu thật sự thuộc lớp đó.
- F1 cân bằng precision và recall theo trung bình điều hòa.

Chi phí FP và FN có thể khác nhau. Ví dụ, bỏ sót yêu cầu thanh toán khẩn cấp có thể nghiêm trọng hơn chuyển nhầm một yêu cầu kỹ thuật sang nhóm thanh toán để nhân viên kiểm tra. Metric chính cần phản ánh mục tiêu nghiệp vụ.

### 10.3. Macro-F1 và weighted-F1

Macro-F1 tính F1 từng lớp rồi lấy trung bình không trọng số:

\[
F1_{macro}=\frac{1}{K}\sum_{k=1}^{K}F1_k.
\]

Weighted-F1 lấy trung bình có trọng số theo support của từng lớp:

\[
F1_{weighted}=\sum_{k=1}^{K}\frac{n_k}{N}F1_k.
\]

Macro-F1 coi trọng các lớp như nhau, phù hợp khi không muốn lớp lớn lấn át lớp nhỏ. Weighted-F1 phản ánh hiệu năng trung bình theo cơ cấu dữ liệu. Báo cáo cả hai cùng per-class precision/recall để người đọc thấy rõ sự đánh đổi.

### 10.4. Confusion matrix

Confusion matrix đếm số mẫu theo nhãn thật và nhãn dự đoán. Trong scikit-learn, hàng là nhãn thật và cột là nhãn dự đoán theo thứ tự labels đã truyền vào.

| Nhãn thật / Nhãn dự đoán | tai_khoan | thanh_toan | ky_thuat |
| --- | ---: | ---: | ---: |
| tai_khoan | 82 | 7 | 11 |
| thanh_toan | 5 | 91 | 4 |
| ky_thuat | 14 | 6 | 80 |

Số liệu trong bảng chỉ minh họa cách đọc. Các phần tử trên đường chéo là dự đoán đúng. Ngoài đường chéo cho biết mô hình nhầm lớp nào với lớp nào. Trong ví dụ, một phần yêu cầu kỹ thuật bị dự đoán thành tài khoản; cần đọc các văn bản đó để biết lỗi do từ ngữ chung hay do quy tắc nhãn.

## 11. Chọn siêu tham số bằng cross-validation

Sau vòng baseline, dùng cross-validation trên train để tìm cấu hình phù hợp. Mỗi fold có vectorizer được fit riêng trên phần train của fold; phần validation chỉ được transform.

### 11.1. Stratified K-fold

StratifiedKFold chia train thành K fold và cố gắng giữ tỷ lệ lớp trong từng fold. Mỗi lần, một fold làm validation và các fold còn lại làm train. Tất cả bước tiền xử lý học từ dữ liệu phải nằm trong Pipeline.

Nếu lớp nhỏ nhất trong train có ít hơn K mẫu, không thể dùng K fold có đủ mẫu cho lớp đó ở mọi fold. Giảm K hoặc thu thập thêm dữ liệu; không cố chạy cross-validation với fold rỗng lớp.

### 11.2. Grid search với cùng ngân sách

Ví dụ dưới đây tìm alpha cho Naive Bayes, C cho Logistic Regression/SVM và thử unigram hoặc unigram+bigram. Mỗi thuật toán có không gian tìm kiếm khác nhau nhưng số cấu hình được kiểm soát và metric chọn giống nhau.

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold


min_train_class = int(y_train.value_counts().min())
if min_train_class < 2:
    raise ValueError("Không đủ mẫu lớp nhỏ nhất cho cross-validation")

n_splits = min(5, min_train_class)
cv = StratifiedKFold(
    n_splits=n_splits,
    shuffle=True,
    random_state=17,
)

search_spaces = {
    "Naive Bayes": {
        "tfidf__ngram_range": [(1, 1), (1, 2)],
        "classifier__alpha": [0.1, 0.5, 1.0],
    },
    "Logistic Regression": {
        "tfidf__ngram_range": [(1, 1), (1, 2)],
        "classifier__C": [0.1, 1.0, 10.0],
        "classifier__class_weight": [None, "balanced"],
    },
    "Linear SVM": {
        "tfidf__ngram_range": [(1, 1), (1, 2)],
        "classifier__C": [0.1, 1.0, 10.0],
        "classifier__class_weight": [None, "balanced"],
    },
}

tuned_models = {}
tuning_rows = []

for name, estimator in models.items():
    search = GridSearchCV(
        estimator=estimator,
        param_grid=search_spaces[name],
        scoring="f1_macro",
        cv=cv,
        n_jobs=-1,
        refit=True,
        return_train_score=True,
    )
    search.fit(X_train, y_train)
    tuned_models[name] = search.best_estimator_
    tuning_rows.append({
        "model": name,
        "cv_macro_f1": search.best_score_,
        "best_params": search.best_params_,
    })

print(pd.DataFrame(tuning_rows).to_string(index=False))
~~~

GridSearchCV refit mô hình tốt nhất trên toàn bộ X_train/y_train sau khi tìm cấu hình. Chỉ sau đó mới gọi predict trên X_test. Không thay đổi search space sau khi xem test score rồi tiếp tục báo test đó như đánh giá độc lập.

### 11.3. Đánh giá cấu hình đã chọn trên test

Sau GridSearchCV, dùng best estimator đã refit trên train để tạo prediction trên test. Dùng chính các prediction này cho phân tích lỗi và so sánh cuối; không chọn cấu hình dựa trên test score.

~~~python
tuned_predictions = {}
tuned_results = []

for name, estimator in tuned_models.items():
    y_pred = estimator.predict(X_test)
    tuned_predictions[name] = y_pred
    tuned_results.append({
        "model": name,
        "macro_f1": f1_score(
            y_test, y_pred,
            labels=classes, average="macro", zero_division=0,
        ),
        "weighted_f1": f1_score(
            y_test, y_pred,
            labels=classes, average="weighted", zero_division=0,
        ),
        "accuracy": accuracy_score(y_test, y_pred),
    })

final_results = pd.DataFrame(tuned_results).sort_values(
    "macro_f1", ascending=False
)
print(final_results.to_string(index=False))
~~~

### 11.4. Tối ưu có kiểm soát

 Nếu cần thử word n-gram, character n-gram, bỏ stopword, chuẩn hóa dấu hoặc thêm feature khác, hãy xem đây là các lựa chọn trong pipeline và đánh giá bằng cùng CV. Ghi lại số cấu hình đã thử và tiêu chí dừng. Search càng rộng thì nguy cơ chọn trúng cấu hình may mắn càng cao.

## 12. So sánh mô hình trên cùng mẫu và độ bất định

Một split duy nhất có thể cho kết quả dao động tùy cách chia. Hai mô hình nên được đánh giá trên cùng test samples để so sánh theo cặp. Không so sánh điểm của hai mô hình trên hai test set khác nhau rồi xem chênh lệch là tác động của thuật toán.

### 12.1. So sánh chênh lệch macro-F1

Giả sử A là mô hình đang cân nhắc và B là baseline. Chênh lệch:

\[
\Delta F1_{macro}=F1_{macro}(A)-F1_{macro}(B).
\]

Delta dương cho thấy A có macro-F1 cao hơn trên tập đang xét. Tuy nhiên, một chênh lệch nhỏ có thể do thành phần mẫu của test set. Cần báo khoảng bất định và mức cải thiện có ý nghĩa thực tế hay không.

### 12.2. Paired bootstrap trên test

Bootstrap ghép cặp lấy lại mẫu từ cùng các chỉ số test cho cả hai mô hình. Mỗi lần lấy mẫu, tính macro-F1 của A và B trên cùng các bản ghi rồi lấy hiệu. Ví dụ sau dùng stratified bootstrap để giữ số mẫu từng lớp:

~~~python
import numpy as np
from sklearn.metrics import f1_score


def paired_bootstrap_macro_f1(
    y_true,
    pred_a,
    pred_b,
    n_boot=2000,
    seed=42,
):
    y = np.asarray(y_true)
    a = np.asarray(pred_a)
    b = np.asarray(pred_b)
    if not (len(y) == len(a) == len(b)) or len(y) == 0:
        raise ValueError("Các mảng phải cùng độ dài và không rỗng")

    labels = np.unique(y)
    class_indices = [
        np.flatnonzero(y == label)
        for label in labels
    ]
    rng = np.random.default_rng(seed)

    observed = (
        f1_score(y, a, labels=labels, average="macro", zero_division=0)
        - f1_score(y, b, labels=labels, average="macro", zero_division=0)
    )
    differences = []

    for _ in range(n_boot):
        sampled = np.concatenate([
            rng.choice(indices, size=len(indices), replace=True)
            for indices in class_indices
        ])
        rng.shuffle(sampled)
        diff = (
            f1_score(
                y[sampled], a[sampled],
                labels=labels, average="macro", zero_division=0,
            )
            - f1_score(
                y[sampled], b[sampled],
                labels=labels, average="macro", zero_division=0,
            )
        )
        differences.append(diff)

    low, high = np.quantile(differences, [0.025, 0.975])
    return {
        "observed_delta": float(observed),
        "ci_95": (float(low), float(high)),
    }


comparison = paired_bootstrap_macro_f1(
    y_test.to_numpy(),
    tuned_predictions["Linear SVM"],
    tuned_predictions["Logistic Regression"],
)
print(comparison)
~~~

Khoảng percentile 95% trong ví dụ phản ánh biến thiên do lấy mẫu các bản ghi test theo lớp, với hai mô hình luôn được so sánh trên cùng mẫu bootstrap. Nó không bao gồm đầy đủ biến thiên do huấn luyện lại, lựa chọn dữ liệu hoặc thay đổi seed. Nếu nhiều bản ghi thuộc cùng người dùng/hội thoại, bootstrap theo từng bản ghi có thể đánh giá thấp sự phụ thuộc; hãy bootstrap theo group phù hợp.

### 12.3. Diễn giải khoảng tin cậy

- Nếu khoảng tin cậy của delta nằm hoàn toàn trên 0, dữ liệu hỗ trợ rằng A có macro-F1 cao hơn B trong phép so sánh này.
- Nếu khoảng tin cậy chứa 0, chưa đủ bằng chứng để khẳng định chênh lệch; điều đó không chứng minh hai mô hình tương đương.
- Nếu khoảng tin cậy rất rộng, test set có thể quá nhỏ hoặc hiệu năng biến thiên mạnh.

Đừng chỉ hỏi chênh lệch có khác 0 hay không. Hãy hỏi chênh lệch có đủ lớn để thay đổi quyết định triển khai hay không.

### 12.4. McNemar và kiểm định ghép cặp

Với hai bộ dự đoán trên cùng mẫu, kiểm định McNemar có thể so sánh tỷ lệ lỗi ghép cặp dựa trên số mẫu mà chỉ A đúng và số mẫu mà chỉ B đúng. Nó tập trung vào các cặp dự đoán bất đồng, không thay thế phân tích macro-F1 theo lớp.

Với nhiều lớp, có thể chuyển mỗi dự đoán thành đúng/sai để so sánh độ chính xác trên cùng mẫu; cách này bỏ qua mô hình nhầm lớp nào. Nếu mục tiêu là macro-F1 hoặc chi phí lỗi theo lớp, paired bootstrap thường trực tiếp hơn.

### 12.5. Không kiểm định ngây thơ trên các fold

Các fold trong K-fold cross-validation có tập train chồng lấp, nên điểm fold không độc lập hoàn toàn. Không lấy vài điểm fold rồi áp dụng t-test thông thường và diễn giải p-value như thể các lần đo độc lập. Hãy dùng CV để ước lượng hiệu năng/chọn cấu hình, và dùng thiết kế kiểm định phù hợp với phụ thuộc dữ liệu nếu cần suy luận thống kê.

## 13. Chọn mô hình theo bằng chứng và mục tiêu

Mô hình có macro-F1 cao nhất trên một lần chạy chưa chắc là lựa chọn tốt nhất. Hãy xem đồng thời hiệu năng, độ ổn định, lỗi theo lớp, chi phí vận hành và khả năng giải thích.

### 13.1. Chênh lệch có ý nghĩa thực tế

Giả sử Linear SVM có macro-F1 cao hơn Logistic Regression 0,003. Nếu chênh lệch nhỏ so với độ bất định, việc đổi mô hình có thể không đáng với chi phí đóng gói, kiểm thử và bảo trì. Ngược lại, cải thiện recall ở lớp thanh toán khẩn cấp có thể quan trọng ngay cả khi macro-F1 chỉ tăng ít.

Định nghĩa trước mức cải thiện tối thiểu có ý nghĩa nghiệp vụ (minimum practical effect). Không quyết định sau khi nhìn số liệu chỉ vì một mô hình đứng đầu bảng.

### 13.2. Nhiều phép so sánh và multiple testing

Nếu thử rất nhiều cấu hình hoặc thực hiện nhiều kiểm định, xác suất tìm được một kết quả có vẻ tốt chỉ do ngẫu nhiên sẽ tăng. Để hạn chế:

- Chốt metric chính và giả thuyết trước khi xem test.
- Dùng cross-validation trên train để lựa chọn.
- Giữ test holdout cho đánh giá cuối.
- Ghi lại số cấu hình đã thử, kể cả cấu hình không tốt.
- Nếu thực hiện nhiều kiểm định xác nhận, cân nhắc điều chỉnh multiple comparisons như Holm.

Điều chỉnh p-value không sửa được leakage hoặc test set đã bị dùng nhiều lần để chọn mô hình.

### 13.3. Đánh đổi theo lớp

Lập bảng per-class precision/recall và xem chi phí:

| Tình huống | Hệ quả có thể có | Câu hỏi cần trả lời |
| --- | --- | --- |
| Recall tai_khoan thấp | Yêu cầu đăng nhập bị chuyển nhầm | Có làm chậm xử lý tài khoản không? |
| Recall thanh_toan thấp | Yêu cầu liên quan tiền bị bỏ sót | Có cần ưu tiên recall cho lớp này? |
| Precision ky_thuat thấp | Nhóm kỹ thuật nhận nhiều ticket không đúng | Chi phí xử lý nhầm là bao nhiêu? |

Nếu lớp có chi phí lỗi khác nhau, có thể cân nhắc class_weight, ngưỡng hoặc cơ chế chuyển người xử lý. Các thay đổi này phải được chọn trên validation, sau đó đánh giá trên test độc lập.

### 13.4. Khả năng giải thích và vận hành

- Naive Bayes rất nhanh và dễ tạo baseline.
- Logistic Regression có thể xem trọng số feature theo lớp và cung cấp probability.
- Linear SVM thường phù hợp với sparse text nhưng score không trực tiếp là xác suất.

Xem thêm thời gian huấn luyện, thời gian suy luận, kích thước artifact, mức sử dụng bộ nhớ và độ phức tạp khi triển khai tokenizer. Nếu chênh lệch chất lượng nhỏ, mô hình đơn giản hơn hoặc ổn định hơn có thể là lựa chọn phù hợp.

## 14. Phân tích lỗi theo văn bản

Metric cho biết mức độ lỗi, nhưng không giải thích mô hình sai vì sao. Hãy tạo bảng các mẫu dự đoán sai, gồm text, nhãn thật, nhãn dự đoán và score nếu có.

### 14.1. Trích xuất các mẫu bị phân loại sai

~~~python
error_table = pd.DataFrame({
    "text": X_test.to_numpy(),
    "true_label": y_test.to_numpy(),
    "predicted_label": tuned_predictions["Linear SVM"],
})
error_table = error_table[
    error_table["true_label"] != error_table["predicted_label"]
].copy()

print(error_table.head(20).to_string(index=False))
~~~

Với Linear SVM, decision_function trả score theo lớp nhưng score không phải xác suất. Nếu muốn lưu score, cần ghi rõ cách ánh xạ class và không đặt tên cột là probability.

### 14.2. Nhóm nguyên nhân lỗi

Khi đọc từng mẫu, phân loại lỗi theo nguyên nhân:

- Nhãn mơ hồ hoặc hướng dẫn gán nhãn chưa đủ rõ.
- Văn bản thiếu ngữ cảnh.
- Một câu chứa nhiều ý định.
- Từ phủ định hoặc quan hệ ngữ nghĩa bị mất.
- Từ viết tắt, teencode hoặc lỗi chính tả.
- Tên sản phẩm hoặc thuật ngữ mới chưa xuất hiện trong train.
- Hai lớp có cách diễn đạt gần nhau.
- Dữ liệu train không đại diện cho cách khách hàng diễn đạt trong test.

Không sửa nhãn chỉ để mô hình có metric cao hơn. Nếu nhãn sai, phải có bằng chứng và quy trình rà soát độc lập.

### 14.3. Kiểm tra các mẫu gần ranh giới

Với Logistic Regression có thể xem xác suất hoặc decision score; với Linear SVM xem decision_function; với Naive Bayes xem predict_log_proba. Các mẫu có khoảng cách nhỏ giữa hai lớp đứng đầu thường khó phân loại hơn.

Một cơ chế an toàn là chuyển yêu cầu có score thấp hoặc margin nhỏ sang nhân viên xem xét. Ngưỡng chuyển người xử lý phải được chọn trên validation và đánh giá bằng tỷ lệ bao phủ, tỷ lệ lỗi còn lại và chi phí vận hành.

### 14.4. Error analysis tạo ra vòng cải thiện

Sau khi nhóm lỗi, đề xuất thay đổi có giả thuyết:

1. Nếu lỗi do từ ghép tiếng Việt, thử word segmentation hoặc character n-gram.
2. Nếu lỗi do từ phủ định, kiểm tra preprocessing và bigram.
3. Nếu lỗi do lớp ít mẫu, bổ sung dữ liệu có nhãn đáng tin cậy hoặc thử class_weight.
4. Nếu lỗi do nhãn mơ hồ, cập nhật hướng dẫn và gán nhãn lại theo quy trình.
5. Nếu lỗi do drift, thu thập dữ liệu mới và đánh giá lại theo thời gian.

Mỗi thay đổi là một thí nghiệm mới. Ghi version dữ liệu, pipeline, cấu hình và metric để biết cải thiện đến từ đâu.

## 15. Lưu mô hình và bảo đảm tái lập

Một pipeline đã chọn cần được lưu cùng vectorizer, tokenizer và classifier. Chỉ lưu classifier sẽ không đủ vì mô hình cần đúng vocabulary, IDF và thứ tự feature đã học.

### 15.1. Chọn mô hình dựa trên validation

Trong ví dụ, chọn cấu hình có CV macro-F1 cao nhất làm ứng viên ban đầu. Trước khi triển khai, vẫn phải kiểm tra test metrics, lỗi theo lớp, độ ổn định và chi phí. Không chọn ứng viên chỉ vì test score cao nhất sau khi đã thử nhiều mô hình trên test.

~~~python
best_cv_row = max(tuning_rows, key=lambda row: row["cv_macro_f1"])
selected_name = best_cv_row["model"]
selected_pipeline = tuned_models[selected_name]
print("Ứng viên theo CV:", selected_name)
~~~

### 15.2. Lưu pipeline và metadata

~~~python
import json
import joblib
from pathlib import Path
from importlib.metadata import version

artifact_dir = Path("artifacts")
artifact_dir.mkdir(parents=True, exist_ok=True)
model_path = artifact_dir / "text_classifier.joblib"
joblib.dump(selected_pipeline, model_path)

metadata = {
    "model_name": selected_name,
    "classes": [str(value) for value in selected_pipeline.classes_],
    "best_cv_macro_f1": float(best_cv_row["cv_macro_f1"]),
    "best_params": best_cv_row["best_params"],
    "python_packages": {
        "scikit-learn": version("scikit-learn"),
        "underthesea": version("underthesea"),
        "joblib": version("joblib"),
    },
    "artifact_file": model_path.name,
}

(artifact_dir / "metadata.json").write_text(
    json.dumps(metadata, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
final_results.to_csv(artifact_dir / "test_metrics.csv", index=False)
~~~

Hàm tokenizer tùy chỉnh phải nằm trong một module Python có thể import ổn định khi nạp joblib ở môi trường khác. Nếu định nghĩa hàm chỉ trong notebook hoặc phiên tương tác, quá trình deserialize có thể không tìm thấy đúng hàm. Không nạp artifact joblib từ nguồn không tin cậy vì pickle/joblib có thể thực thi mã khi deserialize.

### 15.3. Kiểm tra nạp lại

Sau khi lưu, nạp lại artifact trong một tiến trình sạch và so sánh dự đoán trên một tập smoke test với prediction đã lưu. Ghi checksum file, model version, commit code, phiên bản dữ liệu, split ID và effective config. Đóng gói cùng quy tắc tokenizer, nhãn và ngưỡng nếu hệ thống dùng threshold.

### 15.4. Giới hạn tái lập

Kết quả còn phụ thuộc phiên bản dữ liệu, hướng dẫn gán nhãn, phiên bản tokenizer, thư viện, split, seed và phần cứng. Cùng seed không bảo đảm mọi phép tính giống từng bit trong mọi môi trường. Manifest cần ghi những thành phần có thể ảnh hưởng tới kết quả và giữ snapshot dữ liệu có quyền truy cập phù hợp.

## 16. Viết báo cáo lựa chọn mô hình

Báo cáo phải giúp người đọc hiểu mô hình được chọn vì sao, bằng chứng nào hỗ trợ quyết định và trong điều kiện nào kết luận còn đúng. Không điền số liệu giả định vào bảng kết quả của một lần chạy thực tế.

### 16.1. Bằng chứng cần đưa vào bảng so sánh

| Bằng chứng | Câu hỏi mà nó trả lời |
| --- | --- |
| CV macro-F1 và độ biến thiên giữa fold | Cấu hình có ổn định trên các fold train không? |
| Test accuracy | Tỷ lệ dự đoán đúng tổng thể là bao nhiêu? |
| Test macro-F1 và weighted-F1 | Các lớp được xử lý đồng đều hay kết quả bị lớp lớn chi phối? |
| Precision/recall từng lớp | Mô hình bỏ sót lớp nào hoặc chuyển nhầm loại yêu cầu nào? |
| Confusion matrix | Các lớp nào thường bị nhầm lẫn với nhau? |
| Paired bootstrap của chênh lệch | Chênh lệch trên cùng test samples có bất định ra sao? |
| Latency, kích thước artifact và bộ nhớ | Mô hình có phù hợp với điều kiện vận hành không? |

Mỗi kết quả phải gắn với run ID, dataset version, split ID, cấu hình vectorizer và model artifact. Nếu chưa có corpus thực tế, báo cáo cần ghi rõ chưa có kết quả thực nghiệm; không tự tạo con số để lấp bảng.

### 16.2. Cấu trúc báo cáo

1. **Bài toán:** mục tiêu, đơn vị dự đoán, định nghĩa nhãn và chi phí lỗi.
2. **Dữ liệu:** nguồn, khoảng thời gian, số mẫu, phân phối lớp, quy tắc gán nhãn và kiểm tra trùng lặp.
3. **Thiết kế đánh giá:** split strategy, train/test counts, seed, group/time constraints và metric chính.
4. **Đặc trưng:** tokenizer, TF-IDF, n-gram, min_df, max_df và vocabulary size.
5. **Mô hình:** baseline, ba thuật toán, siêu tham số và ngân sách tuning.
6. **Kết quả:** CV scores, test metrics, per-class report, confusion matrix và khoảng bất định.
7. **Phân tích lỗi:** các nhóm lỗi, ví dụ đã ẩn thông tin nhạy cảm và đề xuất cải thiện.
8. **Quyết định:** mô hình được chọn, lý do, đánh đổi, chi phí và phương án fallback.
9. **Giới hạn:** dữ liệu chưa đại diện, nhãn mơ hồ, drift, ngôn ngữ pha trộn và phạm vi không được đánh giá.
10. **Tái lập:** artifact, metadata, dependency versions, commit, split và cách chạy lại.

### 16.3. Viết kết luận có giới hạn

Kết luận cần nêu tên mô hình, metric chính, tập dữ liệu và split được dùng, chênh lệch so với baseline, khoảng bất định, lỗi theo lớp và chi phí vận hành. Đồng thời nêu rõ phạm vi ngôn ngữ, thời gian, loại yêu cầu và nhóm người dùng mà dữ liệu đại diện.

Không viết “SVM tốt nhất” nếu chỉ nhìn một lần chia tập. Nếu khoảng tin cậy của chênh lệch chứa 0, hãy nói rằng bằng chứng hiện tại chưa đủ để khẳng định mô hình nào tốt hơn theo metric đó. Nếu một mô hình có macro-F1 cao hơn nhưng recall ở lớp quan trọng thấp hơn, hãy mô tả đánh đổi và lý do lựa chọn.

### 16.4. Checklist hoàn thành dự án

- [ ] Nhãn có hướng dẫn rõ và đã rà soát bất đồng.
- [ ] Dữ liệu rỗng, trùng lặp và nhãn mâu thuẫn đã được xử lý.
- [ ] Split phù hợp với quan hệ group hoặc thời gian.
- [ ] Vectorizer được fit bên trong Pipeline trên train/fold.
- [ ] Có Dummy baseline và đủ ba mô hình yêu cầu.
- [ ] Tuning dùng cùng metric và ngân sách có ghi nhận.
- [ ] Test chỉ dùng ở bước đánh giá cuối.
- [ ] Có accuracy, macro-F1, weighted-F1 và per-class metrics.
- [ ] Có confusion matrix và error analysis.
- [ ] Chênh lệch mô hình được so sánh trên cùng mẫu.
- [ ] Khoảng bất định và giới hạn thống kê được nêu.
- [ ] Pipeline, tokenizer, metadata và dependency được lưu.
- [ ] Báo cáo nêu rõ bằng chứng, đánh đổi và phạm vi khái quát.

## 17. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Xác định bài toán.** Vì sao dự án này là phân loại đa lớp? Khi nào nên chuyển sang multi-label?

**Bài 2 — Chia dữ liệu.** Một khách hàng gửi 20 yêu cầu gần giống nhau. Nếu chia ngẫu nhiên từng dòng, rủi ro gì có thể xảy ra? Nêu một chiến lược thay thế.

**Bài 3 — TF-IDF.** Vì sao IDF giảm trọng số token xuất hiện trong hầu hết văn bản? N-gram giúp ích gì cho cụm “không đăng nhập”?

**Bài 4 — Naive Bayes.** Vai trò của alpha trong MultinomialNB là gì? Vì sao TF-IDF có thể dùng dù mô hình dựa trên giả định multinomial?

**Bài 5 — Linear SVM.** Vì sao không được diễn giải trực tiếp decision_function như xác suất?

**Bài 6 — Metric.** Dữ liệu có 90% lớp thanh toán. Vì sao accuracy 90% chưa đủ chứng minh mô hình hữu ích?

**Bài 7 — Leakage.** Điều gì xảy ra nếu fit TfidfVectorizer trên toàn bộ dữ liệu trước khi chia train/test?

**Bài 8 — Bootstrap.** Vì sao phải lấy cùng chỉ số mẫu cho hai mô hình khi bootstrap chênh lệch macro-F1?

**Bài 9 — Chọn mô hình.** Linear SVM có macro-F1 cao hơn 0,002 nhưng Logistic Regression có recall lớp thanh toán cao hơn và xác suất dễ hiệu chỉnh hơn. Cần thêm bằng chứng gì trước khi chọn?

### Tự đối chiếu đáp án

1. Mỗi yêu cầu có một nhãn chính trong ba lớp nên là multi-class single-label. Nếu một văn bản có thể đồng thời thuộc nhiều nhãn độc lập, cần multi-label và metric/decision rule tương ứng.
2. Nội dung cùng khách hàng có thể xuất hiện ở cả train và test, làm metric lạc quan. Chia theo customer/ticket group hoặc theo thời gian để kiểm tra khả năng dự đoán trên nhóm/tương lai chưa thấy.
3. Token xuất hiện ở gần như mọi văn bản ít giúp phân biệt lớp nên IDF giảm trọng số. Bigram giữ cụm từ và từ phủ định như “không đăng nhập”, giúp phân biệt với “đăng nhập”.
4. Alpha làm trơn xác suất token theo lớp, tránh xác suất bằng 0 cho token chưa thấy. TF-IDF không âm nên phù hợp về miền giá trị đầu vào của MNB, dù diễn giải sinh dữ liệu khác với số đếm nguyên bản.
5. decision_function là score/margin của bộ phân loại, không được hiệu chỉnh thành xác suất và không nhất thiết nằm trong [0,1].
6. Mô hình luôn dự đoán lớp đa số đã đạt accuracy 90% nhưng recall các lớp khác bằng 0. Cần macro-F1 và metric theo từng lớp.
7. Vocabulary và IDF đã nhìn thấy phân phối test, khiến đánh giá không còn hoàn toàn độc lập. Fit vectorizer bên trong Pipeline ở từng fold/train split.
8. Cùng mẫu bootstrap giữ phép so sánh ghép cặp và loại bớt biến thiên do hai lần lấy mẫu khác nhau. Nếu dữ liệu có group phụ thuộc, cần lấy mẫu theo group.
9. Cần xem khoảng bất định của chênh lệch, confusion matrix, chi phí lỗi theo lớp, độ ổn định qua split/seed, calibration, latency và quy trình fallback. Chọn metric chính theo mục tiêu nghiệp vụ đã xác định trước.

## Ghi nhớ

Dự án phân loại văn bản cần bắt đầu từ định nghĩa nhãn, chất lượng dữ liệu và cách chia tập phù hợp. TF-IDF biến văn bản thành vector sparse; word segmentation quan trọng với tiếng Việt, còn character n-gram là lựa chọn mở rộng. So sánh Multinomial Naive Bayes, Logistic Regression và Linear SVM trên cùng split, cùng pipeline và metric; dùng cross-validation trên train để chọn siêu tham số và giữ test cho đánh giá cuối. Báo cáo accuracy cùng macro/weighted-F1, per-class metrics, confusion matrix, độ bất định và phân tích lỗi. Lựa chọn mô hình cần dựa trên hiệu năng, chi phí lỗi, độ ổn định và vận hành; lưu pipeline, tokenizer, metadata và phiên bản phụ thuộc để tái lập. Không có kết quả số nào có ý nghĩa ngoài dữ liệu, nhãn và thiết kế đánh giá đã tạo ra nó.
