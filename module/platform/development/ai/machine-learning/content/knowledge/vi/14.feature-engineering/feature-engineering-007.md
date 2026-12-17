# Đặc trưng phân loại có nhiều giá trị và lựa chọn chiến lược mã hóa

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **cardinality** của đặc trưng phân loại, phân biệt số lượng giá trị khác nhau với tần suất và phân bố đuôi dài.
2. Chọn chiến lược mã hóa phù hợp giữa **one-hot, ordinal, frequency/count, grouping rare categories, target encoding, binary encoding, hashing** và cách xử lý trực tiếp của mô hình.
3. Nhận diện khi nào thứ tự danh mục có ý nghĩa, khi nào mã số chỉ là nhãn tùy ý và có thể khiến mô hình hiểu sai khoảng cách.
4. Giải thích **smoothing**, **out-of-fold encoding** và rủi ro target leakage khi mã hóa theo nhãn.
5. Xử lý riêng **missing, rare và unseen categories**, đồng thời thiết kế fallback khi dữ liệu triển khai xuất hiện danh mục mới.
6. Xây dựng pipeline mã hóa có thể tái lập, tránh rò rỉ dữ liệu và so sánh chiến lược bằng cùng cách chia tập, cùng mô hình và thước đo phù hợp.

Bài thuộc chương **Xây dựng đặc trưng** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Mã hóa biến phân loại là bước biến thông tin dạng nhãn thành biểu diễn mà thuật toán có thể sử dụng. Một phép mã hóa tốt cần giữ được ý nghĩa dữ liệu, kiểm soát số chiều, xử lý danh mục mới và không làm rò rỉ nhãn.

## 1. Vì sao cần mã hóa biến phân loại?

Nhiều dữ liệu thực tế chứa các giá trị dạng danh mục:

- Loại khóa học: `python`, `statistics`, `machine_learning`.
- Kênh đăng ký: `organic`, `referral`, `campaign`, `partner`.
- Thiết bị: `desktop`, `mobile`, `tablet`.
- Khu vực: tên tỉnh, thành phố hoặc quốc gia.
- Mã khóa học, mã sản phẩm, mã đối tác.

Các giá trị này thường là chuỗi hoặc mã định danh. Phần lớn mô hình học máy cổ điển nhận ma trận số, nên cần **mã hóa (encoding)** để chuyển danh mục thành một hay nhiều đặc trưng số.

Không có một cách mã hóa tốt nhất cho mọi dữ liệu. Ví dụ:

- Với `device_type` có ba giá trị, one-hot thường đơn giản và dễ giải thích.
- Với `education_level` có thứ tự rõ ràng, ordinal encoding có thể phù hợp.
- Với `city` có hàng trăm hoặc hàng nghìn giá trị, one-hot có thể tạo ma trận rất rộng.
- Với `student_id` gần như mỗi người một mã, mã hóa trực tiếp có thể khiến mô hình ghi nhớ thay vì học quy luật có thể khái quát hóa.

Chọn sai chiến lược có thể làm mô hình hiểu danh mục như một đại lượng có thứ tự giả, tạo quá nhiều chiều, mất thông tin hữu ích hoặc khai thác nhầm nhãn.

## 2. Cardinality và phân bố tần suất

**Cardinality** của một đặc trưng phân loại là số lượng giá trị khác nhau của nó trong tập dữ liệu:

\[
\operatorname{cardinality}(X)=|\operatorname{unique}(X)|.
\]

Ví dụ:

| Đặc trưng | Số giá trị khác nhau | Cardinality |
|---|---:|---:|
| `device_type` | desktop, mobile, tablet | 3 |
| `course_level` | beginner, intermediate, advanced | 3 |
| `referral_source` | 12 kênh | 12 |
| `city` | 320 thành phố | 320 |
| `course_id` | 1.800 mã khóa học | 1.800 |
| `student_id` | 50.000 học viên | 50.000 |

Không nên quyết định chỉ dựa vào cardinality. Cần xem thêm **phân bố tần suất**:

- **Danh mục phổ biến:** xuất hiện nhiều lần, có đủ dữ liệu để ước lượng hành vi.
- **Danh mục hiếm (rare):** xuất hiện ít, ước lượng riêng dễ không ổn định.
- **Danh mục chưa từng thấy (unseen/OOV):** xuất hiện ở validation, test hoặc production nhưng không có trong train.
- **Đuôi dài (long tail):** một số ít danh mục phổ biến, rất nhiều danh mục còn lại chỉ xuất hiện vài lần.

### 2.1. Cardinality ratio

Một chỉ số mô tả đơn giản:

\[
\text{cardinality ratio}
=\frac{\text{số giá trị khác nhau}}{\text{số dòng}}.
\]

Nếu một cột có 900 giá trị khác nhau trong 1.000 dòng, tỷ lệ bằng 0,9; có thể đây là mã định danh hoặc trường có mức phân biệt rất cao. Tuy nhiên, tỷ lệ này **không đủ để kết luận cột vô ích**. Một mã sản phẩm lặp lại theo nhiều giao dịch có thể mang thông tin; một cột chỉ có vài danh mục cũng có thể gây leakage.

### 2.2. Đuôi dài và danh mục hiếm

Ví dụ `referral_source` có phân bố:

| Danh mục | Số lần xuất hiện |
|---|---:|
| organic | 4.000 |
| search_ads | 2.000 |
| partner | 800 |
| email | 500 |
| event_01 | 12 |
| event_02 | 5 |
| event_03 | 2 |
| Các nguồn khác | 1–4 mỗi loại |

Nếu one-hot giữ tất cả danh mục, nhiều cột chỉ có một vài giá trị 1. Mô hình khó ước lượng tác động ổn định của các danh mục hiếm, nhất là khi dữ liệu có nhiễu hoặc tỷ lệ nhãn thấp.

Có thể gom danh mục ít xuất hiện vào một nhóm như `__INFREQUENT__`, nhưng phải xác định ngưỡng dựa trên **train**, không nhìn tần suất của test để quyết định.

## 3. Quy trình chọn chiến lược mã hóa

Trước khi chọn encoder, trả lời các câu hỏi:

1. Danh mục có **thứ tự tự nhiên** hay chỉ là tên gọi?
2. Cardinality và phân bố tần suất ra sao?
3. Có nhiều danh mục hiếm hoặc danh mục mới ở production không?
4. Mô hình phía sau là tuyến tính, cây, mô hình có xử lý category trực tiếp hay mạng neural?
5. Cần giải thích ảnh hưởng theo từng danh mục hay ưu tiên giảm số chiều?
6. Nhãn có được dùng trong encoder không? Nếu có, cách nào bảo đảm không rò rỉ?
7. Cách chia train/test có phản ánh thời gian, người dùng hoặc thực thể mới không?

~~~mermaid
flowchart TD
    A["Đặc trưng phân loại"] --> B{"Có thứ tự tự nhiên?"}
    B -- "Có" --> C["Ordinal encoding có thứ tự rõ"]
    B -- "Không" --> D{"Cardinality thấp/vừa?"}
    D -- "Có" --> E["One-hot encoding"]
    D -- "Không" --> F{"Có đủ dữ liệu nhãn và cần mã hóa theo target?"}
    F -- "Có" --> G["Target encoding có smoothing + OOF"]
    F -- "Không" --> H{"Chấp nhận hash collisions?"}
    H -- "Có" --> I["Feature hashing"]
    H -- "Không" --> J["Frequency/count, rare grouping hoặc mô hình native category"]
    C --> K["Kiểm tra unseen, leakage và hiệu năng"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Đây là sơ đồ định hướng, không phải luật cứng. Có thể thử nhiều chiến lược trên cùng quy trình đánh giá rồi chọn theo chất lượng, độ ổn định, khả năng giải thích và chi phí vận hành.

## 4. One-hot encoding

**One-hot encoding** tạo một cột nhị phân cho mỗi danh mục. Với `device_type`:

| device_type | device_desktop | device_mobile | device_tablet |
|---|---:|---:|---:|
| desktop | 1 | 0 | 0 |
| mobile | 0 | 1 | 0 |
| tablet | 0 | 0 | 1 |

### 4.1. Ưu điểm

- Không áp đặt thứ tự giả giữa các danh mục.
- Dễ giải thích: mỗi cột biểu thị một danh mục.
- Phù hợp với hồi quy tuyến tính, logistic regression và nhiều mô hình cổ điển.
- Ma trận có thể lưu ở dạng sparse để không phải lưu toàn bộ số 0.

### 4.2. Hạn chế

- Số chiều tăng theo số danh mục.
- Nhiều danh mục hiếm tạo cột rất thưa, ước lượng dễ nhiễu.
- Danh mục mới ở production không có cột tương ứng nếu encoder không có chính sách unknown.
- Nếu tạo ma trận dense, bộ nhớ có thể tăng mạnh.

### 4.3. Bẫy biến giả trong hồi quy tuyến tính

Với hồi quy có intercept và đầy đủ \(k\) cột one-hot cho một biến có đúng \(k\) danh mục, tổng các cột bằng 1 trên mọi dòng. Điều này tạo phụ thuộc tuyến tính hoàn hảo (**dummy variable trap**). Có thể bỏ một danh mục tham chiếu (`drop='first'`) khi dùng mô hình tuyến tính không regularize hoặc khi cần diễn giải hệ số theo baseline.

Với mô hình regularized hoặc mô hình khác, quyết định bỏ một cột cần cân nhắc mục tiêu và cách giải thích. Không nên bỏ tùy tiện nếu muốn giữ biểu diễn đối xứng hoặc dùng mô hình không có intercept.

### 4.4. Xử lý danh mục chưa thấy

Một encoder có thể:

- Báo lỗi khi gặp danh mục lạ.
- Bỏ qua danh mục lạ, khiến hàng one-hot của danh mục đó toàn 0.
- Đưa danh mục lạ vào nhóm infrequent nếu encoder hỗ trợ và nhóm này đã tồn tại khi fit.

Trong scikit-learn, `OneHotEncoder(handle_unknown='ignore')` là lựa chọn an toàn phổ biến cho việc transform danh mục mới mà không phát sinh lỗi. Tuy nhiên, hàng toàn 0 cần được hiểu là **không có cột đã biết nào khớp**, không phải một danh mục thực sự có ý nghĩa. Nếu cần theo dõi unknown riêng, tạo cờ OOV hoặc chuẩn hóa danh mục trước encoder.

## 5. Ordinal encoding

**Ordinal encoding** gán mỗi danh mục một số nguyên. Nó phù hợp khi danh mục có **thứ tự tự nhiên**:

| course_level | Mã |
|---|---:|
| beginner | 0 |
| intermediate | 1 |
| advanced | 2 |

Trong trường hợp này, thứ tự 0 < 1 < 2 có ý nghĩa.

### 5.1. Không áp thứ tự tùy ý

Giả sử `device_type` được mã hóa:

| device_type | Mã tùy ý |
|---|---:|
| desktop | 0 |
| mobile | 1 |
| tablet | 2 |

Một mô hình tuyến tính có thể hiểu tablet lớn hơn mobile và mobile lớn hơn desktop, đồng thời giả định chênh lệch 0→1 bằng 1→2. Đây là quan hệ **không có cơ sở** nếu thiết bị chỉ là danh mục.

Với cây quyết định, ngưỡng chia trên mã số cũng có thể nhóm danh mục theo thứ tự giả. Không nên mặc định cây sẽ tự khắc phục mọi vấn đề của ordinal encoding.

### 5.2. Danh mục có thứ tự nhưng khoảng cách không đều

Các mức `low`, `medium`, `high` có thứ tự nhưng không nhất thiết khoảng cách tác động là bằng nhau. Ordinal encoding vẫn áp dụng được cho một số mô hình cây, nhưng với mô hình tuyến tính, cần cân nhắc one-hot hoặc biểu diễn khác nếu giả định khoảng cách tuyến tính không hợp lý.

### 5.3. Giá trị không biết

Nếu dùng `OrdinalEncoder`, có thể đặt `handle_unknown='use_encoded_value'` và `unknown_value=-1`. Nhưng cần bảo đảm -1 không bị diễn giải như một mức thấp hơn tất cả mức hợp lệ. Có thể tạo cờ unknown riêng và dùng một cách biểu diễn phù hợp cho mô hình.

## 6. Frequency encoding và count encoding

Hai cách mã hóa này thay danh mục bằng tần suất xuất hiện trong tập huấn luyện:

- **Count encoding:** số dòng thuộc danh mục.
- **Frequency encoding:** tỷ lệ dòng thuộc danh mục trên tổng số dòng.

Với ví dụ:

| referral_source | Count | Frequency |
|---|---:|---:|
| organic | 400 | 0,40 |
| search_ads | 250 | 0,25 |
| partner | 200 | 0,20 |
| email | 150 | 0,15 |

### 6.1. Ưu điểm

- Chỉ tạo một cột số cho mỗi đặc trưng phân loại.
- Hữu ích khi cardinality cao và tần suất danh mục mang thông tin.
- Không sử dụng nhãn nên tránh được một dạng target leakage trực tiếp.
- Dễ tính và triển khai.

### 6.2. Hạn chế

- Hai danh mục khác nhau có thể có cùng tần suất, khiến chúng nhận cùng mã.
- Tần suất cao không có nghĩa là giá trị mục tiêu cao hoặc thấp.
- Nếu tần suất được tính trên toàn bộ dữ liệu trước khi chia tập, encoder đã nhìn thấy phân phối test.
- Phân phối danh mục có thể thay đổi theo thời gian; count/frequency cũ có thể không còn đại diện.

### 6.3. Danh mục mới

Danh mục chưa xuất hiện trong train có thể được mã hóa bằng 0, một giá trị mặc định hoặc một nhóm unknown. Cần giữ thêm chỉ báo unknown nếu sự khác biệt giữa “danh mục rất hiếm” và “danh mục hoàn toàn mới” quan trọng.

### 6.4. Mã hóa bằng mapping chỉ fit trên train

~~~python
import pandas as pd

train_category = pd.Series(["organic", "organic", "partner", "email"])
valid_category = pd.Series(["organic", "new_channel", "partner"])

# Mapping chỉ được học từ train.
frequency_map = train_category.value_counts(normalize=True)
count_map = train_category.value_counts()

valid_frequency = valid_category.map(frequency_map)
valid_count = valid_category.map(count_map)
valid_is_unknown = valid_category.isin(frequency_map.index).eq(False)

# Unknown nhận fallback 0 và có cờ riêng để không nhầm với danh mục đã biết.
valid_frequency = valid_frequency.fillna(0.0)
valid_count = valid_count.fillna(0)

print(valid_frequency.tolist())
print(valid_is_unknown.tolist())
~~~

Ở ví dụ này, `new_channel` chưa có trong train nên được gán tần suất/count bằng 0 và có cờ unknown. Nếu dùng 0 cũng là tần suất hợp lệ cho một nhóm khác, cờ unknown giúp phân biệt hai trường hợp. Trong hệ thống thực, mapping phải được lưu cùng phiên bản encoder và cập nhật theo quy trình phát hành mô hình.

## 7. Gom danh mục hiếm (rare category grouping)

Khi một số danh mục có quá ít quan sát, có thể gom chúng vào một nhóm chung:

\[
\operatorname{map}(c)=
\begin{cases}
c,&\operatorname{count}_{train}(c)\ge m,\\
\texttt{__INFREQUENT__},&\text{ngược lại}.
\end{cases}
\]

Trong đó \(m\) là ngưỡng tần suất tối thiểu được chọn bằng train/validation.

Ví dụ với \(m=20\):

| Danh mục | Count trong train | Sau grouping |
|---|---:|---|
| organic | 4.000 | organic |
| search_ads | 2.000 | search_ads |
| partner | 800 | partner |
| event_01 | 12 | `__INFREQUENT__` |
| event_02 | 5 | `__INFREQUENT__` |
| event_03 | 2 | `__INFREQUENT__` |

### 7.1. Ưu điểm và đánh đổi

- Giảm số chiều one-hot.
- Tăng số quan sát trong nhóm được gom, có thể giúp mô hình ước lượng ổn định hơn.
- Giảm nguy cơ học quá khớp từng danh mục xuất hiện một vài lần.
- Mất thông tin riêng của các danh mục hiếm; hai danh mục hiếm có hành vi khác nhau bị gộp chung.

Ngưỡng 20 ở ví dụ chỉ để minh họa. Ngưỡng phù hợp phụ thuộc cỡ mẫu, tỷ lệ nhãn, cardinality và cách phân phối danh mục ở production.

### 7.2. Rare và unknown phải được phân biệt

- **Rare:** danh mục đã có trong train nhưng xuất hiện ít hơn ngưỡng.
- **Unknown/OOV:** danh mục chưa từng xuất hiện trong train.
- **Missing:** giá trị không có hoặc không biết.

Ba trạng thái này có thể có ý nghĩa khác nhau. Nếu gom tất cả vào một giá trị, mô hình mất khả năng phân biệt “nguồn dữ liệu chưa từng thấy” với “danh mục đã biết nhưng hiếm” hoặc “người dùng không cung cấp”.

## 8. Target encoding (mean encoding)

**Target encoding** thay danh mục bằng thống kê của biến mục tiêu. Với phân loại nhị phân \(y\in\{0,1\}\), một cách đơn giản là dùng tỷ lệ dương trong từng danh mục:

\[
TE(c)=\frac{\sum_{i:x_i=c}y_i}{n_c}.
\]

Ví dụ, nếu 70 trong 100 học viên đến từ kênh `organic` thuộc lớp dương, mã hóa là 0,70. Cách này có thể nén hàng trăm danh mục thành một cột số.

### 8.1. Ví dụ mã hóa theo target

Giả sử tỷ lệ dương toàn bộ train là:

\[
\mu=P(y=1)=0{,}40.
\]

| Kênh | Số mẫu \(n_c\) | Số dương | Mean target |
|---|---:|---:|---:|
| organic | 100 | 70 | 0,70 |
| partner | 20 | 8 | 0,40 |
| event_small | 2 | 2 | 1,00 |

Mã hóa `event_small` bằng 1,00 có vẻ rất mạnh, nhưng chỉ dựa trên hai mẫu. Nếu một mẫu thay đổi nhãn, giá trị có thể giảm một nửa. Đây là lý do cần **smoothing**.

### 8.2. Smoothing (làm trơn)

Một dạng target encoding có làm trơn:

\[
TE_{\alpha}(c)=
\frac{\sum_{i:x_i=c}y_i+\alpha\mu}{n_c+\alpha},
\]

trong đó:

- \(n_c\): số mẫu của danh mục \(c\) trong dữ liệu dùng để fit encoder.
- \(\mu\): trung bình target toàn cục trên dữ liệu fit.
- \(\alpha>0\): mức kéo giá trị danh mục về trung bình toàn cục.

Với \(\alpha=10,\mu=0{,}40\):

| Kênh | \(n_c\) | Số dương | Mean thô | Smoothed target |
|---|---:|---:|---:|---:|
| organic | 100 | 70 | 0,70 | \((70+4)/110\approx0,6727\) |
| partner | 20 | 8 | 0,40 | \((8+4)/30=0,40\) |
| event_small | 2 | 2 | 1,00 | \((2+4)/12=0,50\) |

Danh mục ít mẫu bị kéo mạnh hơn về mức trung bình chung. Danh mục nhiều mẫu giữ gần giá trị quan sát hơn.

Smoothing không tự giải quyết leakage; nó chỉ làm giảm độ biến động do số mẫu nhỏ.

### 8.3. Target encoding có nguy cơ leakage cao

Nếu encoder tính tỷ lệ dương của danh mục từ **toàn bộ train**, rồi dùng chính giá trị đó để biến đổi lại từng dòng train, nhãn của dòng đang được mã hóa đã góp phần tạo ra đặc trưng của chính nó.

Trường hợp danh mục chỉ xuất hiện một lần:

- Nếu dòng đó có \(y=1\), target encoding thô của danh mục là 1.
- Nếu dòng đó có \(y=0\), target encoding thô của danh mục là 0.

Mô hình có thể gần như đọc được nhãn từ đặc trưng. Kết quả train rất đẹp nhưng không phản ánh khả năng dự đoán trên dữ liệu mới.

### 8.4. Out-of-fold target encoding

Quy trình **OOF (out-of-fold)**:

1. Chia tập train thành \(K\) fold.
2. Với từng fold \(k\), fit bảng target encoding trên \(K-1\) fold còn lại.
3. Transform fold bị giữ lại bằng bảng vừa fit.
4. Ghép các giá trị transform của các fold thành đặc trưng train.
5. Fit một encoder cuối trên toàn bộ train để transform validation, test và dữ liệu production.

Như vậy mỗi dòng train được mã hóa bằng thống kê không sử dụng nhãn của chính dòng đó. Trong cross-validation để đánh giá mô hình, quy trình OOF phải nằm **bên trong từng training fold**, không được fit encoder bằng nhãn của validation fold.

Với dữ liệu theo thời gian, không thể chia fold ngẫu nhiên nếu tương lai được phép ảnh hưởng quá khứ. Cần dùng **time-aware encoding**: mã hóa mẫu ở thời điểm \(t\) bằng các nhãn đã đủ điều kiện biết trước \(t\), hoặc thiết kế một chiến lược cross-fitting tôn trọng thời gian.

### 8.5. Target encoding cho nhiều lớp và hồi quy

- **Phân loại nhị phân:** mã hóa bằng trung bình của nhãn 0/1.
- **Hồi quy:** mã hóa bằng trung bình mục tiêu hoặc thống kê có làm trơn.
- **Phân loại nhiều lớp:** có thể tạo một giá trị theo từng lớp hoặc dùng một biến đổi đa lớp thích hợp; số chiều có thể tăng theo số lớp.

Khi dùng nhiều lớp, cần đánh giá độ ổn định của từng xác suất/đại lượng và bảo đảm encoder chỉ học từ fold train.

## 9. Binary encoding

**Binary encoding** gán mỗi danh mục một mã số duy nhất rồi biểu diễn mã đó bằng các bit nhị phân.

Với 8 danh mục, có thể dùng 3 bit:

| Danh mục | Mã nhị phân |
|---|---|
| A | 000 |
| B | 001 |
| C | 010 |
| D | 011 |
| E | 100 |
| F | 101 |
| G | 110 |
| H | 111 |

Thay vì 8 cột one-hot, chỉ cần 3 cột bit.

### 9.1. Ưu điểm và hạn chế

- Số chiều tăng gần theo \(\log_2(K)\), với \(K\) là cardinality.
- Có thể giảm kích thước biểu diễn so với one-hot.
- Mã bit phụ thuộc cách gán chỉ số cho danh mục.
- Hai danh mục không có quan hệ tự nhiên có thể có mã gần nhau hoặc khác nhau ở nhiều bit.
- Một số mô hình có thể học các ngưỡng bit không có ý nghĩa nghiệp vụ.
- Cần lưu vocabulary/mapping và xử lý danh mục chưa biết.

Binary encoding không phải cách “nén không mất thông tin” theo nghĩa mô hình sẽ hiểu danh mục tốt hơn. Nó giảm số cột, nhưng cấu trúc bit có thể đưa vào những quan hệ giả.

## 10. Feature hashing (hashing trick)

**Feature hashing** dùng hàm băm để ánh xạ danh mục vào một số lượng cột cố định \(m\):

\[
h:\mathcal C\rightarrow\{0,1,\ldots,m-1\}.
\]

Ví dụ, `city=Hanoi` và `city=DaNang` có thể được ánh xạ vào hai cột khác nhau, nhưng cũng có thể trùng cột do **hash collision**.

### 10.1. Ưu điểm

- Không cần lưu toàn bộ vocabulary.
- Số chiều cố định dù danh mục mới xuất hiện.
- Phù hợp dữ liệu rất lớn hoặc luồng danh mục thay đổi liên tục.
- Có thể xử lý token, category kết hợp và các đặc trưng dạng chuỗi.

### 10.2. Hạn chế

- Hash collision làm hai danh mục chia sẻ một chiều.
- Khó giải thích chiều số 127 tương ứng với danh mục nào.
- Chọn số chiều quá nhỏ làm collision tăng.
- Hashing không tự giải quyết dữ liệu thiếu hoặc khác biệt ngữ nghĩa giữa danh mục.

Có thể dùng hashing có dấu (signed hashing) để giảm thiên lệch collision trong một số thiết kế. Cần cố định thuật toán/hash seed và cấu hình để kết quả tái lập.

## 11. Mô hình xử lý danh mục trực tiếp và embeddings

Không phải mọi mô hình đều yêu cầu tự tạo one-hot trước khi huấn luyện.

### 11.1. Cây tăng cường có hỗ trợ categorical

Một số thư viện hỗ trợ biến phân loại trực tiếp hoặc có cách xử lý nội bộ:

- **CatBoost:** có cơ chế xử lý categorical dựa trên thống kê mục tiêu có thứ tự và các kỹ thuật giảm leakage.
- **LightGBM:** hỗ trợ categorical feature khi dữ liệu được chuẩn bị đúng kiểu và khai báo phù hợp.
- Một số triển khai cây khác có thể yêu cầu one-hot hoặc mã số tùy phiên bản.

Ưu điểm là giảm công sức tạo ma trận one-hot rất rộng và có thể xử lý danh mục theo cơ chế của thuật toán. Tuy nhiên, vẫn phải kiểm tra danh mục lạ, cách chia tập, cấu hình categorical và quy trình đánh giá. **Không có xử lý native nào miễn nhiễm với leakage từ dữ liệu hoặc nhãn.**

### 11.2. Embeddings

Mạng neural có thể học vector embedding cho mỗi danh mục:

\[
c\longrightarrow \mathbf e_c\in\mathbb R^d.
\]

Ví dụ một `course_id` được ánh xạ thành vector 16 chiều thay vì 1.800 cột one-hot. Trong quá trình huấn luyện, các vector được tối ưu cùng mô hình.

Embeddings có thể hữu ích khi có nhiều dữ liệu và cần học quan hệ phức tạp, nhưng:

- Cần đủ dữ liệu cho mỗi danh mục hoặc chiến lược xử lý item mới.
- Có nguy cơ overfit với danh mục hiếm.
- Khó diễn giải hơn one-hot.
- Không phải lựa chọn mặc định cho mọi mô hình học máy cổ điển.

## 12. Phân biệt missing, rare và unknown trong triển khai

Một encoder dùng trong production nên có chính sách rõ ràng cho ít nhất ba trường hợp:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Missing** | Không có giá trị được cung cấp | `device_type = NULL` |
| **Rare** | Đã thấy trong train nhưng quá ít để giữ riêng | `referral_source = event_03` xuất hiện 2 lần |
| **Unknown/OOV** | Danh mục chưa xuất hiện trong train | Production có `smart_tv` nhưng train không có |

Có thể chuẩn hóa thành:

- `__MISSING__` cho giá trị thiếu.
- `__INFREQUENT__` cho danh mục đã thấy nhưng dưới ngưỡng.
- `__UNKNOWN__` cho danh mục chưa có trong vocabulary train.

Không nên dùng cùng một mã cho ba trạng thái nếu chúng có ý nghĩa vận hành khác nhau. Nếu dùng one-hot, ba trạng thái có thể có ba cột riêng. Nếu dùng target encoding, missing/rare/unknown cần fallback được định nghĩa rõ, thường là prior/global mean hoặc thống kê đã làm trơn.

### 12.1. Danh mục mới sau triển khai

Theo dõi:

- Tỷ lệ bản ghi có ít nhất một danh mục OOV.
- Danh mục mới xuất hiện nhiều nhất.
- OOV theo thời gian, nguồn dữ liệu và nhóm đối tượng.
- Tác động của OOV đến phân phối đặc trưng và chất lượng dự đoán.

Nếu tỷ lệ unknown tăng nhanh, đó có thể là **data drift**, thay đổi schema hoặc nguồn mới. Không nên âm thầm huấn luyện lại encoder mỗi ngày mà không quản lý phiên bản vì mapping đã thay đổi có thể làm mô hình nhận dữ liệu không nhất quán.

## 13. Ví dụ xuyên suốt: dự đoán học viên cần hỗ trợ

Giả sử mô hình dự đoán học viên có nguy cơ không hoạt động trong 7 ngày tiếp theo. Các đặc trưng phân loại:

| Tên | Cardinality trong train | Ý nghĩa |
|---|---:|---|
| `device_type` | 3 | Thiết bị truy cập |
| `course_level` | 3 | Trình độ khóa học, có thứ tự |
| `referral_source` | 12 | Kênh giới thiệu |
| `city` | 320 | Thành phố |
| `course_id` | 1.800 | Mã khóa học |
| `student_id` | 50.000 | Mã học viên |

Một lựa chọn ban đầu:

- `device_type`: one-hot.
- `course_level`: ordinal nếu thứ tự beginner < intermediate < advanced đúng theo nghiệp vụ; nếu không chắc, one-hot.
- `referral_source`: one-hot hoặc gom rare trước one-hot.
- `city`: frequency encoding, target encoding OOF hoặc hashing; thử nghiệm theo mục tiêu và cỡ mẫu.
- `course_id`: one-hot nếu cardinality/cỡ dữ liệu cho phép; nếu không, target encoding OOF, hashing hoặc mô hình categorical native.
- `student_id`: thường loại khỏi mô hình dự đoán khả năng khái quát hóa cho người học mới; chỉ dùng khi bài toán có mục tiêu dự đoán lặp lại trên người đã biết và có cách chia dữ liệu phù hợp.

### 13.1. Vì sao student_id thường nguy hiểm?

Nếu mỗi học viên có một mã riêng, one-hot có thể tạo 50.000 cột và mỗi cột chỉ có rất ít quan sát. Mô hình dễ ghi nhớ hành vi lịch sử của từng người.

Nếu train và test chứa cùng học viên ở các thời điểm khác nhau, điểm số có thể cao vì mô hình đã nhận diện người đó, trong khi mục tiêu triển khai có thể là dự đoán cho **học viên mới**. Khi đó phải chia theo `student_id` hoặc đánh giá riêng nhóm người chưa thấy.

Không phải mọi ID đều vô ích: mã khóa học có thể đại diện cho nội dung/giảng viên/độ khó khác nhau. Nhưng cần so sánh với các thuộc tính giải thích được, tránh phụ thuộc vào một ID tùy ý và kiểm tra khả năng dự đoán khi có ID mới.

### 13.2. Quyết định theo mục tiêu

| Mục tiêu | Cách đánh giá ưu tiên |
|---|---|
Giải thích tác động từng danh mục | One-hot cho cardinality thấp, nhóm rare có ý nghĩa, kiểm tra hệ số |
Giảm số chiều với category lớn | Frequency/count, target encoding OOF, hashing |
Đón nhận danh mục mới liên tục | Hashing hoặc encoder có chính sách unknown rõ |
Giữ thứ tự cấp bậc | Ordinal với thứ tự được nghiệp vụ xác nhận |
Mô hình cây hỗ trợ categorical | Thử native categorical và đối chiếu baseline |
Dự đoán cho thực thể mới | Chia theo entity, không để ID bị lộ giữa train/test |

## 14. Thực hành với scikit-learn

Ví dụ dùng một bảng nhỏ có cả danh mục ít và nhiều giá trị. Các số liệu chỉ nhằm minh họa cấu trúc pipeline; trong dự án thật cần chọn cách chia phù hợp thời gian và đối tượng.

### 14.1. Chuẩn bị dữ liệu

~~~python
import pandas as pd

df = pd.DataFrame({
    "device_type": [
        "desktop", "mobile", "mobile", "tablet",
        "desktop", "mobile", "tablet", "mobile",
        "desktop", "mobile", "desktop", "tablet",
    ],
    "course_level": [
        "beginner", "intermediate", "advanced", "beginner",
        "advanced", "intermediate", "beginner", "advanced",
        "intermediate", "beginner", "advanced", "intermediate",
    ],
    "referral_source": [
        "organic", "organic", "search_ads", "partner",
        "organic", "event_01", "search_ads", "organic",
        "partner", "event_02", "organic", "search_ads",
    ],
    "city": [
        "Hanoi", "HCMC", "HCMC", "Danang",
        "Hanoi", "Cantho", "HCMC", "Hanoi",
        "Danang", "HCMC", "Hanoi", "Cantho",
    ],
    "study_minutes": [20, 15, 45, 10, 50, 5, 25, 35, 40, 8, 55, 18],
    "inactive_next_7d": [0, 1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1],
})

X = df.drop(columns="inactive_next_7d")
y = df["inactive_next_7d"]

for column in ["device_type", "course_level", "referral_source", "city"]:
    print(column, X[column].nunique(), X[column].value_counts().head())
~~~

### 14.2. One-hot cho danh mục không có thứ tự

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression

low_cardinality = ["device_type", "referral_source"]
numeric_features = ["study_minutes"]

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="constant",
        fill_value="__MISSING__",
    )),
    ("onehot", OneHotEncoder(
        handle_unknown="ignore",
        min_frequency=2,
    )),
])

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

preprocessor = ColumnTransformer(transformers=[
    ("cat", categorical_pipeline, low_cardinality),
    ("num", numeric_pipeline, numeric_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])
~~~

`min_frequency` có trong các phiên bản scikit-learn mới (từ nhánh 1.1). Nếu dùng phiên bản cũ hơn, có thể bỏ tham số này và tự gom danh mục hiếm bằng một transformer fit trên train. `handle_unknown='ignore'` giúp transform không lỗi khi gặp danh mục mới.

### 14.3. Ordinal encoding cho cấp độ có thứ tự

~~~python
from sklearn.preprocessing import OrdinalEncoder

level_encoder = OrdinalEncoder(
    categories=[["beginner", "intermediate", "advanced"]],
    handle_unknown="use_encoded_value",
    unknown_value=-1,
)

level_codes = level_encoder.fit_transform(
    df[["course_level"]]
)
~~~

Thứ tự được khai báo rõ ràng. Nếu thứ tự không có ý nghĩa nghiệp vụ, hãy dùng one-hot thay vì tự sắp xếp chuỗi theo alphabet.

### 14.4. Target encoding bằng scikit-learn

`TargetEncoder` được cung cấp trong scikit-learn từ phiên bản 1.3. Encoder có cơ chế **cross-fitting trong `fit_transform`** để giảm việc mỗi dòng train sử dụng chính nhãn của nó khi tạo đặc trưng. Cần dùng pipeline để bước này được thực hiện đúng trong quá trình huấn luyện.

~~~python
from sklearn.preprocessing import TargetEncoder
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression

target_model = Pipeline(steps=[
    ("target_encoder", TargetEncoder(
        target_type="binary",
        smooth="auto",
        cv=5,
        shuffle=True,
        random_state=42,
    )),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Khi fit pipeline, transformer được gọi qua fit_transform trên train.
target_model.fit(
    X[["city", "referral_source"]],
    y,
)
~~~

**Không thay `fit/fit_transform` bằng cách tự tính mean target trên toàn bộ dữ liệu rồi gán ngược lại train.** Với dữ liệu theo thời gian, cross-fitting ngẫu nhiên cũng có thể không phù hợp; cần thiết kế encoding theo thứ tự thời gian và nhãn đã trưởng thành.

### 14.5. Feature hashing

Với scikit-learn, `FeatureHasher` nhận danh sách các chuỗi đặc trưng:

~~~python
from sklearn.feature_extraction import FeatureHasher

records = [
    ["device=mobile", "city=HCMC", "source=organic"],
    ["device=desktop", "city=Hanoi", "source=partner"],
    ["device=tablet", "city=Danang", "source=search_ads"],
]

hasher = FeatureHasher(
    n_features=64,
    input_type="string",
    alternate_sign=True,
)
hashed_matrix = hasher.transform(records)

print(hashed_matrix.shape)  # (3, 64)
~~~

Trong dữ liệu thật, cần tiền tố tên cột như `city=`, `device=` để cùng một giá trị văn bản ở hai trường khác nhau không bị coi là cùng loại token theo ý muốn. Số chiều 64 chỉ minh họa; cần chọn theo số lượng category/token và mức collision chấp nhận được.

## 15. Đánh giá và lựa chọn chiến lược mã hóa

Không nên chọn encoder chỉ vì nó tạo được ma trận hoặc có điểm train cao. Cần so sánh theo cùng quy trình.

### 15.1. Thiết kế thí nghiệm

Giữ cố định:

1. Tập dữ liệu và định nghĩa nhãn.
2. Cách chia train/validation/test.
3. Thuật toán dự đoán hoặc cùng ngân sách tinh chỉnh.
4. Metric và ngưỡng ra quyết định.
5. Ngân sách tài nguyên và điều kiện chạy.

Thay đổi chiến lược mã hóa theo từng thí nghiệm:

- One-hot đầy đủ.
- One-hot có gom rare.
- Frequency/count encoding.
- Target encoding có OOF và smoothing.
- Hashing với nhiều kích thước.
- Categorical native nếu mô hình hỗ trợ.

### 15.2. Chỉ số cần theo dõi

| Nhóm | Chỉ số |
|---|---|
| Chất lượng dự đoán | F1, precision, recall, ROC-AUC, PR-AUC, log loss tùy bài toán |
| Độ ổn định | Trung bình, độ lệch chuẩn hoặc phân vị qua nhiều seed/fold |
| Cardinality | Số chiều sau encoding, số category rare, số category unseen |
| Tài nguyên | Thời gian fit/transform, bộ nhớ, kích thước artifact |
| Khả năng vận hành | Tỷ lệ OOV, lỗi schema, tốc độ thay đổi vocabulary |
| Khả năng giải thích | Có thể truy nguyên đặc trưng/category và tác động hay không |

### 15.3. Đánh giá theo tần suất danh mục

Ngoài metric tổng, chia danh mục thành các nhóm:

- Phổ biến: trên 100 quan sát.
- Trung bình: 20–100 quan sát.
- Hiếm: dưới 20 quan sát.
- Unseen: không xuất hiện trong train.

Các ngưỡng trên chỉ minh họa. Đánh giá theo nhóm giúp phát hiện encoder hoạt động tốt trên danh mục phổ biến nhưng kém trên đuôi dài. Với category unseen, cần kiểm tra riêng tỷ lệ và chất lượng dự đoán nếu test có đủ mẫu.

### 15.4. Chia tập phải phản ánh mục tiêu

- **Dự đoán tương lai:** chia theo thời gian; không dùng thống kê hoặc target label tương lai trong encoder.
- **Dự đoán cho thực thể mới:** chia theo `student_id`, `course_id` hoặc nhóm thực thể thích hợp để kiểm tra OOV.
- **Dự đoán cho thực thể hiện có:** có thể cho thực thể xuất hiện ở cả train và test nếu đó là kịch bản triển khai, nhưng phải bảo đảm không rò rỉ cửa sổ tương lai.

Target encoding phải được fit bên trong từng fold. Nếu có nhiều mẫu của cùng thực thể, cần cân nhắc GroupKFold hoặc chiến lược split phù hợp để các bản ghi phụ thuộc không làm kết quả đánh giá quá lạc quan.

### 15.5. Bảng quyết định mẫu

| Tình huống | Lựa chọn nên thử đầu tiên | Đối chiếu thêm |
|---|---|---|
3–10 danh mục không có thứ tự | One-hot | Native categorical |
Danh mục có thứ tự rõ | Ordinal | One-hot nếu khoảng cách không phù hợp |
Hàng trăm category, dữ liệu vừa | One-hot + rare grouping | Frequency, target OOF |
Hàng nghìn category, dữ liệu đủ lớn | Target OOF/smoothing hoặc native categorical | Hashing, frequency |
Hàng chục nghìn token/category trong luồng | Hashing | Native categorical, embeddings |
Danh mục thay đổi liên tục | Hashing hoặc unknown policy | Giám sát drift và phiên bản mapping |
ID gần như duy nhất | Thường bỏ hoặc thiết kế lại | Chỉ giữ nếu mục tiêu triển khai cho phép và có bằng chứng giá trị |

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Mã danh mục tùy ý thành 1, 2, 3 rồi dùng như số liên tục | Tạo thứ tự và khoảng cách giả | One-hot hoặc ordinal có thứ tự được xác nhận |
One-hot mọi ID duy nhất | Tạo ma trận rộng, dễ ghi nhớ | Xem xét loại ID, group, hashing hoặc native categorical |
Không xử lý danh mục hiếm | Ước lượng không ổn định | Rare grouping, smoothing hoặc dữ liệu bổ sung |
Không định nghĩa unknown | Lỗi transform hoặc biểu diễn sai | Chính sách OOV rõ và theo dõi tỷ lệ |
Gộp missing vào unknown | Mất ý nghĩa trạng thái thiếu | Giữ missing/rare/unknown riêng khi cần |
Target encoding toàn bộ train rồi transform chính train | Target leakage | OOF/cross-fitting |
Tính target mean trên validation/test | Nhãn test rò rỉ vào đặc trưng | Fit encoder trên train |
Tính frequency trên cả train và test | Thống kê test ảnh hưởng pipeline | Fit mapping chỉ trên train |
Dùng OOF ngẫu nhiên cho dữ liệu thời gian | Nhãn tương lai có thể ảnh hưởng quá khứ | Time-aware encoding |
Chọn ngưỡng rare sau khi xem test | Tối ưu theo tập đánh giá | Chọn trên train/validation |
Không lưu mapping encoder | Khó tái lập và triển khai không nhất quán | Version hóa artifact và schema |
Chỉ xem metric tổng | Che giấu hiệu năng kém ở nhóm hiếm/OOV | Báo cáo theo tần suất và nhóm |

## 17. Bài tập thực hành

### Bài tập 1 — Chọn encoder

Một tập dữ liệu học viên có:

- `device_type`: 3 danh mục không có thứ tự.
- `course_level`: 4 cấp độ có thứ tự đã được nghiệp vụ xác nhận.
- `city`: 250 danh mục, nhiều thành phố chỉ có 1–3 mẫu.
- `student_id`: gần như duy nhất cho mỗi dòng.

Hãy đề xuất chiến lược mã hóa ban đầu cho từng cột và giải thích ít nhất một rủi ro nếu dùng one-hot cho tất cả.

### Bài tập 2 — Tính target encoding có smoothing

Tỷ lệ dương toàn cục của train là \(\mu=0{,}30\). Với \(\alpha=10\), hai danh mục có:

| Danh mục | Số mẫu \(n_c\) | Số mẫu dương |
|---|---:|---:|
| A | 100 | 60 |
| B | 2 | 2 |

1. Tính target encoding thô của A và B.
2. Tính target encoding có smoothing.
3. Giải thích tại sao B bị kéo về gần trung bình toàn cục nhiều hơn A.

### Bài tập 3 — Phát hiện target leakage

Một nhóm tạo cột `city_target_rate` bằng tỷ lệ nhãn dương của từng thành phố trên **toàn bộ train**, rồi dùng chính cột này để huấn luyện logistic regression trên train.

1. Vì sao danh mục chỉ có một dòng có thể tạo ra leakage nghiêm trọng?
2. Mô tả quy trình OOF 5 fold.
3. Khi transform test, encoder được fit trên phần dữ liệu nào?
4. Nếu dữ liệu là chuỗi thời gian, vì sao OOF ngẫu nhiên có thể không hợp lệ?

### Bài tập 4 — Unseen và rare

Trong train, `referral_source` có `organic` 1.000 lần, `partner` 100 lần, `event_a` 4 lần. Ngưỡng rare là 10. Trong production xuất hiện `affiliate_new`.

1. `event_a` thuộc trạng thái nào sau grouping?
2. `affiliate_new` thuộc trạng thái nào?
3. `NULL` thuộc trạng thái nào?
4. Vì sao không nên đưa cả ba vào cùng một mã mà không cân nhắc?

### Bài tập 5 — Thiết kế thí nghiệm

Bạn so sánh one-hot, frequency encoding, target encoding và hashing trên một tập dữ liệu có 5.000 danh mục.

Hãy nêu:

1. Cách chia train/validation/test phù hợp nếu mục tiêu là dự đoán trên danh mục mới.
2. Ít nhất năm metric hoặc thông tin cần ghi.
3. Cách chống leakage cho target encoding.
4. Cách kiểm tra collision/unknown và chất lượng trên nhóm danh mục hiếm.

## 18. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

- `device_type`: one-hot vì danh mục không có thứ tự và cardinality thấp.
- `course_level`: ordinal với thứ tự đã được xác nhận; thử one-hot nếu mô hình tuyến tính không nên giả định khoảng cách bằng nhau.
- `city`: gom rare rồi one-hot, hoặc frequency/target OOF/hashing tùy cỡ dữ liệu và yêu cầu giải thích.
- `student_id`: thường loại nếu mục tiêu là khái quát hóa sang học viên mới; nếu cần dự đoán lặp lại trên học viên cũ, phải đánh giá theo đúng kịch bản và kiểm soát split.

One-hot cho tất cả có thể tạo hàng chục nghìn cột, rất thưa, nhiều cột hiếm và dễ ghi nhớ ID.

### Đáp án Bài tập 2

Target encoding thô:

\[
TE(A)=60/100=0{,}60,\qquad TE(B)=2/2=1{,}00.
\]

Có smoothing:

\[
TE_{10}(A)=\frac{60+10(0{,}30)}{100+10}
=\frac{63}{110}\approx0{,}5727.
\]

\[
TE_{10}(B)=\frac{2+10(0{,}30)}{2+10}
=\frac{5}{12}\approx0{,}4167.
\]

B chỉ có hai quan sát nên giá trị thô 1,00 rất thiếu ổn định; smoothing kéo nó mạnh về prior 0,30. A có 100 quan sát nên thống kê dữ liệu có trọng lượng lớn hơn.

### Đáp án Bài tập 3

Nếu danh mục chỉ xuất hiện một lần, mean target của nó bằng đúng nhãn của dòng duy nhất đó. Mô hình có thể suy ra nhãn train gần như trực tiếp từ encoder. OOF chia train thành 5 fold; mỗi fold được transform bằng encoder fit trên bốn fold còn lại, sau đó ghép lại thành đặc trưng train. Encoder cuối được fit trên **toàn bộ train** để transform validation/test. Với dữ liệu thời gian, OOF ngẫu nhiên có thể dùng nhãn tương lai để mã hóa quá khứ; cần encoding theo thời gian hoặc chỉ dùng nhãn đã trưởng thành trước cutoff.

### Đáp án Bài tập 4

- `event_a`: **rare**, đã thấy trong train nhưng dưới ngưỡng 10, được gom vào `__INFREQUENT__`.
- `affiliate_new`: **unknown/OOV**, chưa xuất hiện trong train.
- `NULL`: **missing**, không có giá trị.

Ba trạng thái có nguyên nhân và ý nghĩa khác nhau; gộp chung có thể làm mất tín hiệu về dữ liệu chưa biết, danh mục hiếm hoặc nguồn không cung cấp.

### Đáp án Bài tập 5

Nếu mục tiêu là danh mục mới, nên giữ một tập test có **thực thể/category không xuất hiện trong train**, có thể kết hợp chia theo thời gian nếu triển khai tương lai. Theo dõi ít nhất: metric dự đoán phù hợp, số chiều, thời gian fit/transform, bộ nhớ, tỷ lệ OOV, tỷ lệ rare và chất lượng theo nhóm tần suất. Target encoding phải OOF trong train, fit encoder cuối trên toàn train rồi transform test mà không đọc nhãn test. Với hashing, chọn số chiều và kiểm tra mức collision trên vocabulary đại diện; với unknown, đo tỷ lệ xuất hiện và chất lượng dự đoán riêng.

## 19. Checklist trước khi đưa encoder vào pipeline

1. **Hiểu danh mục:** cardinality, tần suất, đuôi dài, giá trị hiếm và danh mục mới.
2. **Xác nhận thứ tự:** chỉ dùng ordinal khi thứ tự có ý nghĩa được nghiệp vụ xác nhận.
3. **Đặt chính sách rare:** chọn ngưỡng bằng train/validation, có fallback rõ.
4. **Phân biệt trạng thái:** missing, rare và unknown không bị gộp vô tình.
5. **Chống leakage:** frequency/target mapping chỉ fit trên train; target encoding dùng OOF hoặc time-aware.
6. **Quản lý mapping:** lưu encoder, vocabulary, phiên bản schema và cách xử lý OOV.
7. **Đánh giá đúng kịch bản:** time split hoặc group split nếu mục tiêu yêu cầu.
8. **Đo theo nhóm:** category phổ biến, hiếm và unseen; không chỉ metric tổng.
9. **Theo dõi vận hành:** tỷ lệ danh mục mới, thay đổi phân phối, lỗi schema và chi phí bộ nhớ.
10. **So baseline:** one-hot đơn giản là mốc đối chiếu hữu ích trước khi dùng encoder phức tạp.

**Chiến lược mã hóa cần phản ánh bản chất của danh mục và kịch bản sử dụng mô hình.** One-hot giữ từng giá trị riêng nhưng tăng số chiều; ordinal chỉ hợp lệ khi có thứ tự; frequency và hashing giảm kích thước với những đánh đổi riêng; target encoding tận dụng nhãn nhưng phải chống leakage bằng smoothing và OOF. Việc phân biệt missing, rare và unknown, kết hợp đánh giá theo nhóm và theo đúng cách chia dữ liệu, giúp đặc trưng phân loại có nhiều giá trị hoạt động ổn định hơn khi triển khai.
