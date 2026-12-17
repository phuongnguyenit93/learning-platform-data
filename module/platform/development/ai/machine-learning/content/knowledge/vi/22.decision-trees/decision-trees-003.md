# Lựa chọn phép chia cho biến số và biến phân loại đã mã hóa

## Mục tiêu học tập

Cây quyết định xây dựng quy tắc bằng cách chia dữ liệu thành các nhóm nhỏ hơn. Ở mỗi nút, thuật toán phải chọn **đặc trưng nào** và **điều kiện chia nào** để các nhóm con trở nên thuần hơn theo mục tiêu dự đoán. Với biến số, điều kiện thường là một ngưỡng như age <= 30 hoặc income <= 15000000. Với biến phân loại đã mã hóa, điều kiện có thể là một cột one-hot bằng 0 hay 1, hoặc một ngưỡng trên mã thứ bậc.

Sau bài học, bạn có thể:

1. Giải thích cách cây quyết định tìm phép chia tham lam tại mỗi nút.
2. Mô tả cách tạo các ngưỡng ứng viên cho biến số từ những giá trị quan sát.
3. Tính impurity trước và sau phép chia bằng Gini hoặc entropy.
4. Hiểu cách một cột one-hot tạo phép chia nhóm một danh mục so với các danh mục còn lại.
5. Phân biệt mã hóa one-hot, ordinal encoding và cách xử lý danh mục có nhiều giá trị.
6. Nhận diện ảnh hưởng của mã hóa, giá trị thiếu, lớp hiếm và cardinality đến cấu trúc cây.
7. Xây dựng pipeline scikit-learn có imputation, encoding và DecisionTreeClassifier, đồng thời tránh data leakage.
8. Đánh giá phép chia bằng cross-validation, độ sâu cây, kích thước lá và hiệu năng trên dữ liệu chưa thấy.

Bài thuộc chương **Cây quyết định** trong module **AI_MACHINE_LEARNING**. Cây quyết định là mô hình học máy cổ điển có khả năng biểu diễn các quy tắc phân nhánh dễ kiểm tra. Chất lượng cây phụ thuộc vào cách biểu diễn đặc trưng và tiêu chí chọn phép chia; cùng một dữ liệu có thể tạo ra cấu trúc cây khác nhau khi thay đổi encoding hoặc tiêu chí.

## 1. Cây quyết định chọn phép chia như thế nào?

Ở mỗi nút, cây đang xét một tập mẫu. Thuật toán tìm một điều kiện để chia tập đó thành các nhánh con. Một phép chia tốt thường làm cho các nhánh con thuần hơn về nhãn (classification) hoặc có sai số mục tiêu nhỏ hơn (regression).

Quy trình tổng quát:

1. Xét các đặc trưng có thể dùng tại nút hiện tại.
2. Tạo các điều kiện chia ứng viên cho từng đặc trưng.
3. Tính độ hỗn tạp/sai số của các nhóm con sau chia.
4. Tính mức cải thiện so với nút cha.
5. Chọn phép chia tốt nhất thỏa các điều kiện dừng.
6. Lặp lại trên từng nút con cho đến khi đạt điều kiện dừng hoặc không còn phép chia đủ tốt.

Đây là cách học **tham lam (greedy)**: mỗi nút chọn phép chia tốt nhất tại thời điểm đó theo tiêu chí đang dùng. Cây không tìm kiếm toàn bộ mọi cấu trúc cây có thể để bảo đảm nghiệm tối ưu toàn cục.

### 1.1. Hai thành phần của một phép chia

Một phép chia thường được xác định bởi:

- **Đặc trưng:** ví dụ age, income, channel_app.
- **Điều kiện:** ví dụ age <= 30, income > 15000000, channel_app <= 0.5.

Với phép chia nhị phân, các mẫu đi về nhánh trái nếu điều kiện đúng và nhánh phải nếu điều kiện sai. Tên nhánh trái/phải chỉ là quy ước triển khai; điều quan trọng là tập mẫu được phân chia như thế nào.

### 1.2. Impurity và impurity reduction

Với bài toán phân loại, một nút thuần nếu hầu hết hoặc toàn bộ mẫu thuộc cùng một lớp. Hai tiêu chí phổ biến là Gini impurity và entropy.

**Gini impurity:**

\[
\boxed{G(S)=1-\sum_{k=1}^{K}p_k^2}
\]

**Entropy:**

\[
\boxed{H(S)=-\sum_{k=1}^{K}p_k\log_2 p_k}
\]

Trong đó p_k là tỷ lệ mẫu thuộc lớp k trong tập S. Nếu nút chỉ có một lớp thì Gini và entropy bằng 0; nút có các lớp phân bố đều thường có độ hỗn tạp cao hơn.

Giả sử phép chia tạo hai nhóm L và R. Impurity sau chia là trung bình có trọng số theo số mẫu:

\[
I_{\mathrm{after}}=
\frac{|L|}{|S|}I(L)+
\frac{|R|}{|S|}I(R).
\]

Mức giảm impurity:

\[
\boxed{
\Delta I=I(S)-I_{\mathrm{after}}.
}
\]

Thuật toán ưu tiên phép chia làm giảm impurity nhiều hơn, tùy tiêu chí và các ràng buộc của mô hình. Không được so sánh trực tiếp trị số Gini với entropy như thể chúng cùng thang đo; hãy so sánh các phép chia trong cùng tiêu chí.

Với bài toán hồi quy, tiêu chí thường dựa trên mức giảm sai số trong các nút, chẳng hạn tổng bình phương sai lệch quanh giá trị trung bình (squared error). Một phép chia tốt làm giảm độ biến thiên của target trong các nhóm con.

## 2. Phép chia cho biến số

Biến số có thứ tự tự nhiên, ví dụ tuổi, thu nhập, nhiệt độ hoặc số lần mua hàng. Cây thường xét điều kiện dạng:

\[
\boxed{x_j\le t\quad\text{và}\quad x_j>t}
\]

trong đó t là ngưỡng chia (threshold).

### 2.1. Tạo ngưỡng ứng viên

Giả sử tại một nút, các giá trị phân biệt của đặc trưng x sau khi sắp xếp là:

\[
v_1<v_2<\cdots<v_m.
\]

Các ngưỡng ứng viên thường được đặt giữa hai giá trị liên tiếp:

\[
\boxed{t_i=\frac{v_i+v_{i+1}}{2},\quad i=1,\ldots,m-1.}
\]

Với mỗi ngưỡng, cây chia mẫu thành nhóm có x <= t_i và nhóm có x > t_i rồi tính mức giảm impurity. Nếu các giá trị là số nguyên hoặc dữ liệu rời rạc, điều kiện tương đương có thể được viết theo ranh giới giữa hai giá trị liên tiếp; midpoint giúp mô tả ngưỡng một cách tổng quát.

Không cần thử mọi số thực có thể nằm trên trục số. Chỉ những ranh giới giữa các giá trị quan sát mới có thể làm thay đổi cách phân chia các mẫu train tại nút đó.

### 2.2. Ví dụ tạo ngưỡng

Tại một nút, đặc trưng age có các giá trị:

\[
18,\ 20,\ 22,\ 30,\ 32,\ 35.
\]

Các ngưỡng ứng viên:

| Hai giá trị kề nhau | Ngưỡng midpoint |
| --- | ---: |
| 18 và 20 | 19 |
| 20 và 22 | 21 |
| 22 và 30 | 26 |
| 30 và 32 | 31 |
| 32 và 35 | 33,5 |

Ví dụ, ngưỡng 21 chia mẫu có tuổi 18 và 20 sang trái; các mẫu tuổi 22, 30, 32 và 35 sang phải. Sau đó thuật toán tính độ hỗn tạp nhãn ở hai nhánh.

### 2.3. Ví dụ tính Gini reduction

Giả sử sáu khách hàng được sắp theo tuổi như sau:

| Khách hàng | Tuổi | Nhãn gia hạn |
| --- | ---: | --- |
| A | 18 | Không |
| B | 20 | Không |
| C | 22 | Có |
| D | 30 | Không |
| E | 32 | Có |
| F | 35 | Có |

Ở nút cha có 3 mẫu Có và 3 mẫu Không:

\[
G(S)=1-\left(\frac36\right)^2-\left(\frac36\right)^2=0{,}5.
\]

Xét ngưỡng age <= 21:

- Nhánh trái: A, B; cả hai đều Không nên Gini bằng 0.
- Nhánh phải: C, D, E, F; có 3 Có và 1 Không.

Gini nhánh phải:

\[
G(R)=1-\left(\frac34\right)^2-\left(\frac14\right)^2
=0{,}375.
\]

Impurity sau chia:

\[
G_{\mathrm{after}}
=\frac26(0)+\frac46(0{,}375)=0{,}25.
\]

Mức giảm Gini:

\[
\boxed{\Delta G=0{,}5-0{,}25=0{,}25.}
\]

Đây là một phép chia cải thiện đáng kể độ thuần của các nhánh. Thuật toán sẽ so sánh nó với các ngưỡng khác của age và với các đặc trưng khác trong cùng nút.

### 2.4. Phép chia số không có nghĩa là chia đều khoảng giá trị

Cây chọn ngưỡng dựa trên mức cải thiện impurity, không phải để hai nhánh có số mẫu bằng nhau. Một nhánh có thể chứa rất ít mẫu nếu nó tạo ra nhóm thuần hơn và không vi phạm min_samples_leaf, min_samples_split hoặc các ràng buộc khác.

Các tham số như max_depth, min_samples_leaf, min_samples_split và min_impurity_decrease hạn chế cây tạo quá nhiều phép chia nhỏ. Chúng giúp kiểm soát overfitting và tạo lá có đủ mẫu.

## 3. Phép chia cho biến phân loại đã mã hóa

Biến phân loại mô tả nhóm hoặc nhãn, ví dụ:

- Kênh mua hàng: Web, App, Cửa hàng.
- Khu vực: Bắc, Trung, Nam.
- Loại thiết bị: Mobile, Desktop, Tablet.
- Gói dịch vụ: Basic, Standard, Premium.

Các danh mục không nhất thiết có thứ tự số học. Muốn dùng chúng trong cây quyết định, ta cần chọn cách mã hóa phù hợp.

### 3.1. One-hot encoding

One-hot encoding tạo một cột nhị phân cho mỗi danh mục (hoặc cho các danh mục được giữ lại theo cấu hình). Với channel gồm Web, App, Store:

| channel | channel_Web | channel_App | channel_Store |
| --- | ---: | ---: | ---: |
| Web | 1 | 0 | 0 |
| App | 0 | 1 | 0 |
| Store | 0 | 0 | 1 |

Mỗi bản ghi có giá trị 1 ở cột đại diện cho danh mục của nó và 0 ở các cột còn lại.

### 3.2. Một cột one-hot tạo phép chia nào?

Vì cột one-hot chỉ có giá trị 0 hoặc 1, một ngưỡng ở giữa hai giá trị, thường là 0,5, tạo phép chia:

\[
\text{channel\_App}\le0{,}5
\quad\text{so với}\quad
\text{channel\_App}>0{,}5.
\]

Tương đương:

- Một nhánh: các bản ghi không thuộc App (Web hoặc Store).
- Nhánh còn lại: các bản ghi thuộc App.

Như vậy, một phép chia trên cột one-hot có thể cô lập một danh mục so với phần còn lại. Ở các nút tiếp theo, cây có thể tiếp tục tách Web khỏi Store nếu việc đó giúp giảm impurity.

### 3.3. Ví dụ tính impurity cho cột one-hot

Giả sử có 12 khách hàng với nhãn gia hạn:

| Kênh | Có | Không | Tổng |
| --- | ---: | ---: | ---: |
| Web | 3 | 1 | 4 |
| App | 1 | 3 | 4 |
| Store | 2 | 2 | 4 |
| **Tổng** | **6** | **6** | **12** |

Nút cha có Gini bằng 0,5. Xét phép chia channel_App = 1 so với các kênh còn lại:

- Nhánh App: 1 Có, 3 Không, Gini = 0,375.
- Nhánh không phải App: Web + Store có 5 Có, 3 Không.

Gini nhánh không phải App:

\[
G(R)=1-\left(\frac58\right)^2-\left(\frac38\right)^2
=0{,}46875.
\]

Impurity sau chia:

\[
G_{\mathrm{after}}
=\frac4{12}(0{,}375)+\frac8{12}(0{,}46875)
=0{,}4375.
\]

Mức giảm Gini:

\[
\boxed{\Delta G=0{,}5-0{,}4375=0{,}0625.}
\]

Phép chia đã tạo một nhánh App có tỷ lệ Không cao hơn, nhưng mức cải thiện chưa lớn. Thuật toán sẽ so sánh với các cột one-hot khác và các đặc trưng khác.

### 3.4. Cây one-hot có thể gom nhiều danh mục trong cùng một phép chia không?

Trong cây CART nhị phân thông thường của scikit-learn, một phép chia trên một cột one-hot cô lập một danh mục so với phần còn lại. Muốn tạo nhóm như {Web, Store} so với {App}, cây có thể chia App trước; nếu cần phân biệt Web và Store ở nhánh khác, nó tiếp tục chia tại nút sau.

Điều này khác với một số thuật toán cây hỗ trợ danh mục trực tiếp, nơi một phép chia có thể gom một tập con danh mục ở một phía. Không nên mặc định mọi implementation của decision tree xử lý biến phân loại theo cùng một cách.

## 4. One-hot encoding và ordinal encoding

### 4.1. Ordinal encoding

Ordinal encoding ánh xạ danh mục thành số nguyên. Ví dụ:

| Mức dịch vụ | Mã |
| --- | ---: |
| Basic | 0 |
| Standard | 1 |
| Premium | 2 |

Nếu thứ tự Basic < Standard < Premium phản ánh đúng ý nghĩa nghiệp vụ, mã hóa này giữ được thứ tự. Cây có thể thử các ngưỡng:

- plan_code <= 0,5: Basic so với Standard/Premium.
- plan_code <= 1,5: Basic/Standard so với Premium.

Với biến **ordinal thật sự**, những phép chia này có ý nghĩa vì các mức có thứ tự tự nhiên. Khoảng cách số học giữa các mức không cần được hiểu là khoảng cách thực; cây chỉ dùng thứ tự để tạo nhóm liên tiếp.

### 4.2. Vì sao ordinal encoding nguy hiểm với danh mục không có thứ tự?

Giả sử city là biến nominal gồm Hà Nội, Đà Nẵng và TP.HCM. Nếu gán mã:

| Thành phố | Mã tùy ý |
| --- | ---: |
| Hà Nội | 0 |
| Đà Nẵng | 1 |
| TP.HCM | 2 |

Cây có thể chia city_code <= 1,5, gom Hà Nội và Đà Nẵng vào một nhánh, TP.HCM vào nhánh kia. Nếu đổi mã thành Hà Nội=2, Đà Nẵng=0, TP.HCM=1, các nhóm có thể khác đi dù dữ liệu nghiệp vụ không thay đổi.

Đó là dấu hiệu mã hóa đã đưa một thứ tự giả vào dữ liệu. Với danh mục nominal, one-hot thường là lựa chọn an toàn hơn khi dùng CART trong scikit-learn.

### 4.3. So sánh

| Đặc điểm | One-hot encoding | Ordinal encoding |
| --- | --- | --- |
| Dữ liệu phù hợp | Danh mục nominal, không có thứ tự | Danh mục ordinal có thứ tự rõ |
| Số cột | Có thể tạo nhiều cột | Thường một cột |
| Phép chia điển hình | Một danh mục so với phần còn lại | Các mức thấp hơn/cao hơn một ngưỡng |
| Rủi ro | Tăng số chiều, nhóm hiếm | Tạo thứ tự giả nếu dùng cho nominal |
| Diễn giải | Cột chỉ báo cho từng danh mục | Ngưỡng trên mã thứ bậc |

Không nên chọn ordinal chỉ vì nó tạo ít cột hơn. Hãy xác định trước biến có thứ tự tự nhiên hay không và cân nhắc tác động của encoding lên cấu trúc cây.

## 5. Danh mục có nhiều giá trị và danh mục hiếm

Một biến như product_id, postal_code hoặc merchant_id có thể chứa hàng trăm/hàng nghìn danh mục. One-hot encoding khi đó tạo rất nhiều cột.

### 5.1. Hệ quả của cardinality cao

- Ma trận đặc trưng tăng chiều và tốn bộ nhớ hơn.
- Nhiều danh mục chỉ có rất ít mẫu, dễ tạo phép chia phù hợp riêng với train nhưng không khái quát hóa.
- Cây có nhiều cơ hội tìm thấy phép chia ngẫu nhiên làm giảm impurity, dẫn tới overfitting.
- Các chỉ số feature importance dựa trên impurity có thể thiên lệch về những biến có nhiều cơ hội chia.

### 5.2. Cách xử lý

Tùy bài toán, có thể:

1. Gộp danh mục hiếm thành nhóm Other theo ngưỡng được xác định trên train.
2. Giữ những danh mục có ý nghĩa nghiệp vụ riêng và theo dõi số mẫu của chúng.
3. Dùng hashing hoặc cách biểu diễn khác khi số danh mục rất lớn, đồng thời kiểm tra va chạm và khả năng giải thích.
4. Dùng thuật toán hỗ trợ xử lý categorical trực tiếp nếu phù hợp với yêu cầu dự án.
5. Giới hạn độ sâu và số mẫu tối thiểu trong lá để cây không tạo nhánh cho vài quan sát.

Nếu dùng target encoding, cần đặc biệt cẩn thận: giá trị mã hóa được tính từ target nên có thể rò rỉ nhãn. Phải dùng out-of-fold encoding hoặc cơ chế smoothing phù hợp trong pipeline; không tính target mean trên toàn bộ dữ liệu rồi mới chia train/test.

### 5.3. Nhóm hiếm không phải lúc nào cũng vô ích

Một danh mục hiếm có thể đại diện cho sự cố, phân khúc rủi ro hoặc sản phẩm mới. Gộp nó vào Other có thể làm mất tín hiệu. Hãy xem số mẫu, chất lượng nhãn, chi phí sai và hiệu năng theo phân khúc trước khi gộp.

## 6. Biến số và biến phân loại có thể cạnh tranh tại cùng một nút

Giả sử một nút có các đặc trưng:

- age (số): nhiều ngưỡng ứng viên.
- income (số): nhiều ngưỡng ứng viên.
- channel_Web, channel_App, channel_Store (one-hot): mỗi cột có thể tạo phép chia nhị phân.

Thuật toán đánh giá các phép chia ứng viên bằng cùng tiêu chí impurity. Nếu income <= t cho mức giảm Gini lớn nhất, cây chọn phép chia đó dù channel_App cũng có tín hiệu. Nếu hai phép chia có cùng mức cải thiện, quy tắc xử lý hòa phụ thuộc implementation và thứ tự/chi tiết thuật toán.

Sau khi chọn phép chia, các mẫu được chuyển vào nhánh con. Ở mỗi nhánh, thuật toán đánh giá lại các đặc trưng và ngưỡng dựa trên tập mẫu mới. Một đặc trưng không được chọn ở nút cha vẫn có thể trở thành phép chia tốt ở nút con.

### 6.1. Phép chia cục bộ không bảo đảm tốt nhất toàn cây

Một biến có thể chỉ tạo mức giảm impurity vừa phải ở nút đầu, nhưng lại hữu ích trong một nhóm con. Ngược lại, một phép chia giảm impurity rất mạnh ở gốc có thể tạo cấu trúc cây sâu và overfit. Do đó, đánh giá chất lượng không chỉ dựa trên phép chia đầu tiên mà phải xem hiệu năng toàn cây trên validation/test.

### 6.2. Điều kiện dừng và regularization

Một số tham số thường dùng:

| Tham số | Vai trò |
| --- | --- |
| max_depth | Giới hạn số tầng của cây |
| min_samples_split | Số mẫu tối thiểu để một nút được phép chia |
| min_samples_leaf | Số mẫu tối thiểu phải có trong mỗi lá |
| max_leaf_nodes | Giới hạn số lá |
| min_impurity_decrease | Chỉ chấp nhận phép chia nếu impurity giảm đủ mức |
| ccp_alpha | Điều chỉnh pruning theo độ phức tạp của cây |

min_samples_leaf đặc biệt hữu ích với biến phân loại có nhiều danh mục hiếm: nó ngăn cây tạo lá quá nhỏ chỉ vì một nhóm có nhãn tình cờ thuần trong train.

## 7. Phép chia trong cây hồi quy

Với bài toán hồi quy, target là số liên tục. Thay vì đo độ thuần nhãn, cây tìm phép chia làm giảm sai số trong các nút con.

Với tiêu chí squared error, giá trị dự đoán tại một lá là trung bình target của các mẫu trong lá. Tổng bình phương sai lệch tại nút S:

\[
\operatorname{SSE}(S)=\sum_{i\in S}(y_i-\bar y_S)^2.
\]

Mức giảm sai số khi chia thành L và R:

\[
\boxed{
\Delta \operatorname{SSE}
=\operatorname{SSE}(S)
-\operatorname{SSE}(L)
-\operatorname{SSE}(R).
}
\]

Quy trình tạo ngưỡng cho biến số vẫn dựa trên các giá trị quan sát và midpoint. Với cột one-hot, phép chia vẫn tách một danh mục khỏi các danh mục còn lại; chỉ tiêu chí đánh giá chuyển từ impurity phân loại sang sai số hồi quy.

Trong scikit-learn, DecisionTreeRegressor có các tiêu chí như squared_error, absolute_error và poisson (tùy điều kiện target). Với absolute error, dự đoán ở lá dựa trên median; Poisson phù hợp với target không âm và deviance tương ứng. Chọn criterion theo phân phối và ý nghĩa của target.

## 8. Thực hành với scikit-learn

scikit-learn DecisionTreeClassifier nhận ma trận đặc trưng số. Với biến phân loại nominal, ta thường mã hóa one-hot trước khi đưa vào cây. Pipeline giúp mọi bước tiền xử lý được fit bên trong từng fold và được áp dụng nhất quán khi dự đoán.

### 8.1. Tạo pipeline cho biến số và biến phân loại

Giả sử DataFrame có:

- Biến số: age, income.
- Biến phân loại: channel, region.
- Target: renewed.

Ví dụ:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

numeric_features = ["age", "income"]
categorical_features = ["channel", "region"]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

tree_model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("tree", DecisionTreeClassifier(
        criterion="gini",
        max_depth=4,
        min_samples_leaf=10,
        random_state=42,
    )),
])
```

Cây quyết định không cần StandardScaler cho biến số theo cách KNN/SVM thường cần, vì thứ tự và các ranh giới giữa giá trị được giữ nguyên dưới phép biến đổi tuyến tính đơn điệu. Tuy nhiên, imputation vẫn cần được fit trên train. Với biến nominal, OneHotEncoder tránh tạo thứ tự giả. Cấu hình handle_unknown="ignore" cho phép transform danh mục chưa xuất hiện trong lúc fit; các cột one-hot tương ứng của danh mục lạ sẽ là 0, vì vậy cần theo dõi tỷ lệ danh mục mới.

### 8.2. Fit, đánh giá và xem cây

```python
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.tree import export_text

X = df[numeric_features + categorical_features]
y = df["renewed"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

tree_model.fit(X_train, y_train)
predictions = tree_model.predict(X_test)

print(classification_report(y_test, predictions))
print(confusion_matrix(y_test, predictions))

feature_names = tree_model.named_steps["preprocess"].get_feature_names_out()
tree_rules = export_text(
    tree_model.named_steps["tree"],
    feature_names=list(feature_names),
)
print(tree_rules)
```

export_text hiển thị quy tắc trên các cột sau preprocessing. Ví dụ, một điều kiện như cat__channel_App <= 0.50 có nghĩa cây đang tách nhóm không phải App với nhóm App. Tên cột có tiền tố do ColumnTransformer tạo ra; tên cụ thể phụ thuộc phiên bản và cấu hình.

### 8.3. Tìm cấu hình cây bằng cross-validation

Không nên chọn độ sâu, số mẫu lá hoặc criterion dựa trên test. Có thể dùng GridSearchCV với toàn bộ Pipeline:

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

param_grid = {
    "tree__criterion": ["gini", "entropy", "log_loss"],
    "tree__max_depth": [2, 3, 4, 6, None],
    "tree__min_samples_leaf": [5, 10, 20],
    "tree__min_samples_split": [2, 10, 20],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    tree_model,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro-F1:", search.best_score_)

best_model = search.best_estimator_
test_predictions = best_model.predict(X_test)
print(classification_report(y_test, test_predictions))
```

Các giá trị trong grid chỉ là ví dụ. Với dữ liệu nhỏ, số fold và kích thước lá phải phù hợp số mẫu của lớp hiếm. Nếu có nhiều bản ghi từ cùng khách hàng hoặc dữ liệu theo thời gian, dùng splitter theo nhóm hoặc thời gian thay cho StratifiedKFold ngẫu nhiên.

### 8.4. Vì sao Pipeline quan trọng?

Nếu fit OneHotEncoder trên toàn bộ dữ liệu trước khi chia, vocabulary danh mục đã biết phân phối của test. Với một số bộ mã hóa, điều này có thể làm thay đổi tập cột và quá trình lựa chọn mô hình. Pipeline bảo đảm encoder và imputer được fit riêng trong từng fold train, sau đó transform validation/test bằng đúng quy tắc đã học.

Nếu có bước gộp danh mục hiếm, target encoding hoặc chọn đặc trưng dựa trên target, bước đó cũng phải nằm trong quy trình fit của từng fold. Không quyết định nhóm hiếm bằng cách nhìn test.

## 9. Cách đọc phép chia và kiểm tra độ ổn định

Một phép chia dễ hiểu không đồng nghĩa nó ổn định. Khi dữ liệu thay đổi nhẹ, cây có thể chọn ngưỡng hoặc đặc trưng khác, nhất là khi nhiều phép chia có impurity reduction gần bằng nhau.

Hãy kiểm tra:

- **Ngưỡng số:** có nằm ở vùng dữ liệu dày hay chỉ tách một vài điểm ngoại lệ?
- **Cột one-hot:** danh mục được cô lập có đủ mẫu và có ý nghĩa nghiệp vụ không?
- **Kích thước lá:** có nhánh quá nhỏ hoặc chỉ chứa một số ít quan sát không?
- **Độ ổn định:** ngưỡng và feature được chọn có thay đổi mạnh giữa các fold hoặc các lần lấy mẫu không?
- **Hiệu năng theo nhóm:** phép chia có cải thiện metric chung nhưng làm giảm recall/precision của một phân khúc quan trọng không?
- **Dữ liệu mới:** danh mục chưa thấy hoặc giá trị số ngoài miền train sẽ đi qua cây như thế nào?

### 9.1. Feature importance cần được đọc thận trọng

Feature importance mặc định của cây trong scikit-learn thường dựa trên tổng mức giảm impurity do đặc trưng đóng góp. Chỉ số này có thể thiên lệch về đặc trưng có nhiều giá trị hoặc nhiều cơ hội chia. Khi một biến nominal được one-hot thành nhiều cột, tầm quan trọng của biến gốc có thể bị chia nhỏ giữa các dummy.

Có thể cộng importance của các cột one-hot thuộc cùng biến gốc để có góc nhìn tổng hợp, nhưng kết quả vẫn là importance dựa trên impurity. Permutation importance trên validation/test có thể bổ sung góc nhìn về mức suy giảm metric khi xáo trộn đặc trưng; với nhóm one-hot, nên xáo trộn cả nhóm cột tương ứng để tránh tạo tổ hợp không hợp lệ.

### 9.2. Quan hệ giữa ngưỡng và đơn vị đo

Nếu nhân biến số với một hằng số dương hoặc đổi đơn vị theo phép biến đổi tăng đơn điệu, thứ tự mẫu không đổi. Các phân hoạch có thể đạt được bằng threshold cũng không đổi về mặt tập mẫu, dù giá trị threshold được biểu diễn bằng đơn vị mới. Vì vậy, cây thường ít nhạy với scale tuyến tính hơn KNN/SVM.

Điều này không có nghĩa mọi phép biến đổi đều vô hại. Làm tròn, clipping, gộp giá trị hoặc biến đổi không đơn điệu có thể làm thay đổi các giá trị phân biệt và phép chia ứng viên.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng ordinal encoding cho danh mục nominal | Cây học thứ tự giả phụ thuộc mã tùy ý | Dùng one-hot hoặc phương pháp hỗ trợ categorical phù hợp |
| Nghĩ cây luôn gom tùy ý nhiều danh mục trong một split | CART one-hot thường tách một dummy so với phần còn lại | Hiểu cấu trúc split của estimator đang dùng |
| Chỉ nhìn accuracy khi chọn phép chia/cấu hình | Có thể bỏ sót lớp hiếm | Dùng macro-F1, recall theo lớp và confusion matrix |
| Cho cây phát triển không giới hạn | Nhánh nhỏ học nhiễu trong train | Điều chỉnh max_depth, min_samples_leaf và pruning |
| Gộp mọi danh mục hiếm thành Other | Có thể xóa tín hiệu quan trọng | Kiểm tra nghiệp vụ, số mẫu và hiệu năng theo nhóm |
| Fit encoder hoặc nhóm rare categories trên toàn bộ dữ liệu | Leakage từ validation/test | Đặt preprocessing trong Pipeline |
| Dùng target encoding không out-of-fold | Nhãn của chính mẫu có thể rò rỉ vào đặc trưng | Dùng cross-fitting và smoothing |
| Xem feature importance là quan hệ nhân quả | Importance chỉ mô tả đóng góp theo mô hình/tiêu chí | Diễn giải như tín hiệu dự đoán, không phải nhân quả |
| Cho rằng cây không cần xử lý missing | Hành vi phụ thuộc estimator và phiên bản; missing có thể gây lỗi hoặc nhánh thiếu ổn định | Impute hoặc dùng hỗ trợ missing có chủ đích trong pipeline |
| Chọn threshold số theo khoảng cách đều | Không phản ánh mức giảm impurity | Đánh giá midpoint giữa các giá trị quan sát |
| Không theo dõi category mới | Dữ liệu mới có thể rơi vào vector all-zero hoặc nhánh mặc định | Theo dõi unknown categories và định nghĩa fallback |

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tạo ngưỡng cho biến số

Một nút có các giá trị tenure_months đã sắp xếp:

\[
1,\ 2,\ 4,\ 7,\ 10.
\]

1. Liệt kê các midpoint threshold ứng viên.
2. Với ngưỡng 3, hai nhánh chứa những giá trị nào?
3. Vì sao không cần thử mọi số thực từ 1 đến 10?

### Bài 2 — Tính Gini reduction

Một nút có 6 mẫu: 3 Có và 3 Không. Xét phép chia tạo:

- Nhánh trái: 2 mẫu, đều Không.
- Nhánh phải: 3 Có và 1 Không.

1. Tính Gini của nút cha.
2. Tính Gini của mỗi nhánh.
3. Tính weighted impurity sau chia và mức giảm Gini.

### Bài 3 — Phép chia one-hot

Một biến channel có ba giá trị Web, App, Store. Cây được cung cấp các cột one-hot:

1. Viết vector one-hot cho từng danh mục theo thứ tự Web, App, Store.
2. Điều kiện channel_App > 0.5 cô lập nhóm nào?
3. Muốn tách Web khỏi Store sau khi đã tách App, cây cần làm gì?

### Bài 4 — Chọn encoding

Xét hai biến:

- plan: Basic, Standard, Premium theo thứ tự cấp dịch vụ.
- city: Hà Nội, Đà Nẵng, TP.HCM không có thứ tự.

1. Chọn encoding phù hợp cho từng biến khi dùng CART.
2. Vì sao gán city thành 0, 1, 2 có thể làm thay đổi cây nếu đổi mã?
3. Với one-hot, một split thường có thể tách danh mục như thế nào?

### Bài 5 — Cardinality cao

Một biến merchant_id có 2.000 danh mục, trong đó phần lớn chỉ xuất hiện 1–2 lần.

Đề xuất ít nhất ba cách xử lý. Nêu rủi ro nếu gộp tất cả danh mục hiếm và vì sao target encoding cần out-of-fold.

### Bài 6 — Thiết kế pipeline

Bạn cần dự đoán khách hàng gia hạn dịch vụ từ age, income, channel, region. Target bị mất cân bằng.

Hãy mô tả pipeline gồm imputation, encoding, DecisionTreeClassifier, chia dữ liệu, cross-validation và các metric cần báo cáo. Giải thích cách tránh leakage khi chọn độ sâu và số mẫu tối thiểu ở lá.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Midpoint: 1,5; 3; 5,5; 8,5. Với ngưỡng 3, nhánh trái có 1,2 và nhánh phải có 4,7,10 (nếu điều kiện là <=3 và >3). Chỉ các ranh giới giữa giá trị quan sát mới thay đổi tập mẫu train ở hai nhánh.

**Bài 2.** Gini cha = 1 − (3/6)² − (3/6)² = 0,5. Nhánh trái thuần nên Gini=0. Nhánh phải có 3/4 Có và 1/4 Không nên Gini=0,375. Weighted impurity = (2/6)×0 + (4/6)×0,375 = 0,25. Gain = 0,5 − 0,25 = 0,25.

**Bài 3.** Web=(1,0,0), App=(0,1,0), Store=(0,0,1). channel_App > 0.5 chọn App; nhánh còn lại gồm Web và Store. Cây có thể tiếp tục chia một trong các cột dummy còn lại tại nút con.

**Bài 4.** plan có thứ tự thật nên ordinal encoding có thể phù hợp. city là nominal nên dùng one-hot. Mã số tùy ý tạo thứ tự giả; threshold có thể gom nhóm khác nhau khi đổi mã. One-hot split thường cô lập một danh mục so với phần còn lại.

**Bài 5.** Có thể gộp danh mục hiếm theo quy tắc fit trên train, giữ nhóm có ý nghĩa nghiệp vụ, dùng hashing, hoặc chọn thuật toán hỗ trợ categorical. Gộp máy móc có thể xóa tín hiệu của danh mục rủi ro. Target encoding cần out-of-fold vì nếu tính target mean bằng cả nhãn của chính mẫu, đặc trưng chứa thông tin target và gây leakage.

**Bài 6.** Chia train/test trước; dùng ColumnTransformer với SimpleImputer median cho biến số và imputer + OneHotEncoder cho biến phân loại; đặt trong Pipeline cùng DecisionTreeClassifier. Dùng StratifiedKFold hoặc splitter theo nhóm/thời gian nếu dữ liệu yêu cầu; GridSearchCV chọn max_depth/min_samples_leaf trên train/CV. Báo macro-F1, precision/recall từng lớp, confusion matrix và PR-AUC khi phù hợp; test chỉ đánh giá cuối. Vì preprocessing nằm trong pipeline, imputer/encoder được fit riêng ở từng fold.

</details>

## Tổng kết

- Cây quyết định chọn phép chia tham lam để giảm impurity hoặc sai số trong các nút con; Gini và entropy thường dùng cho classification.
- Với **biến số**, cây xét ngưỡng giữa các giá trị quan sát liên tiếp và chọn threshold có mức cải thiện tốt.
- Với **one-hot encoding**, một cột nhị phân thường tạo phép chia một danh mục so với phần còn lại; cây có thể chia tiếp ở các nút con.
- **Ordinal encoding** phù hợp khi danh mục có thứ tự thật. Dùng nó cho biến nominal có thể tạo thứ tự giả và làm cây phụ thuộc mã số tùy ý.
- Cardinality cao và danh mục hiếm làm tăng số cơ hội chia, nguy cơ overfit và chi phí; xử lý rare categories cần dựa trên train và kiến thức nghiệp vụ.
- Dùng Pipeline để fit imputer, encoder và mọi bước chọn danh mục trong train/fold train; chọn độ sâu, kích thước lá và criterion bằng validation/CV.
- Đọc cấu trúc cây cùng kích thước lá, độ ổn định, hiệu năng theo nhóm và dữ liệu mới; feature importance không phải bằng chứng nhân quả.

Một phép chia tốt là phép chia giúp cây dự đoán ổn định trên dữ liệu chưa thấy và tạo ra nhóm có ý nghĩa với bài toán. Hãy hiểu encoding đang áp đặt cấu trúc nào lên dữ liệu, kiểm tra cách cây sử dụng từng cột và xác nhận quyết định bằng đánh giá ngoài mẫu.
