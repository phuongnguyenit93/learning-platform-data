# Xử lý giá trị thiếu theo khả năng của thuật toán hoặc pipeline

## 1. Vì sao giá trị thiếu cần được xử lý?

Trong dữ liệu thực tế, không phải mẫu nào cũng có đầy đủ đặc trưng. Một hồ sơ khách hàng có thể không có thu nhập vì khách hàng chưa khai báo; cảm biến có thể mất tín hiệu trong một khoảng thời gian; một đơn hàng chưa có ngày giao vì chưa hoàn tất. Các trường hợp này đều có thể được biểu diễn bằng giá trị thiếu, thường là NaN, None hoặc một mã quy ước như chuỗi rỗng.

Giá trị thiếu ảnh hưởng trực tiếp đến quá trình học. Nhiều thuật toán không thể tính toán trên NaN; một số thuật toán cây có cơ chế định tuyến giá trị thiếu ngay trong lúc tìm điểm chia; một số thư viện yêu cầu người dùng điền giá trị trước khi huấn luyện. Vì vậy, không có một quy tắc duy nhất áp dụng cho mọi mô hình mang tên “cây quyết định”.

Trong mô-đun **AI_MACHINE_LEARNING**, người học cần biết cách chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Xử lý giá trị thiếu là một phần quan trọng của quy trình đó: quyết định xử lý có thể làm thay đổi dữ liệu, ranh giới phân chia, kết quả đánh giá và cả ý nghĩa của dự đoán.

Sau bài học, bạn có thể:

- Phân biệt các nguyên nhân và cơ chế phát sinh giá trị thiếu.
- Giải thích vì sao một số cây quyết định xử lý NaN trực tiếp, còn một số mô hình cần imputation.
- So sánh định tuyến giá trị thiếu trong thuật toán với điền giá trị trong pipeline.
- Chọn cách điền phù hợp cho đặc trưng số và đặc trưng phân loại.
- Sử dụng missing indicator khi bản thân việc thiếu dữ liệu mang thông tin.
- Đặt bước xử lý thiếu bên trong pipeline để tránh data leakage.
- Đánh giá tác động của cách xử lý thiếu lên hiệu năng và khả năng khái quát hóa.

## 2. Giá trị thiếu hình thành như thế nào?

### 2.1. Những tình huống thường gặp

Giá trị thiếu có thể xuất hiện vì nhiều lý do:

- **Không được thu thập:** biểu mẫu không yêu cầu trường đó hoặc người dùng bỏ qua.
- **Không áp dụng:** thuộc tính không có ý nghĩa với một số đối tượng, chẳng hạn ngày tốt nghiệp đối với người chưa tốt nghiệp.
- **Lỗi thiết bị hoặc hệ thống:** cảm biến mất kết nối, bản ghi bị hỏng hoặc quá trình đồng bộ thất bại.
- **Giới hạn quyền truy cập:** hệ thống không được phép đọc một thuộc tính.
- **Chưa xảy ra sự kiện:** thời điểm giao hàng chưa tồn tại vì đơn vẫn đang được xử lý.
- **Lỗi nhập liệu:** dữ liệu bị bỏ trống, sai định dạng hoặc bị chuyển thành mã thiếu.

Cần hiểu nguyên nhân trước khi chọn cách xử lý. Một giá trị “không áp dụng” có ý nghĩa khác với giá trị “đáng lẽ có nhưng hệ thống không thu thập được”.

### 2.2. Ba cơ chế thiếu dữ liệu

Trong thống kê, người ta thường phân biệt ba cơ chế:

**MCAR — Missing Completely At Random**

Việc thiếu dữ liệu không phụ thuộc vào giá trị quan sát được hay giá trị chưa quan sát. Ví dụ, một số bản ghi bị mất ngẫu nhiên do sự cố lưu trữ không liên quan đến khách hàng hoặc kết quả.

**MAR — Missing At Random**

Sau khi điều kiện hóa trên các biến đã quan sát, khả năng thiếu có thể được giải thích bằng những biến đó. Ví dụ, một nhóm khách hàng ở khu vực nhất định thường bỏ qua trường thu nhập; khu vực là biến quan sát được có liên quan đến khả năng thiếu.

**MNAR — Missing Not At Random**

Khả năng thiếu còn phụ thuộc vào chính giá trị chưa quan sát hoặc một yếu tố chưa được ghi nhận. Ví dụ, người có thu nhập rất cao có thể chủ động không khai báo thu nhập.

Ba cơ chế này giúp suy nghĩ về nguyên nhân thiếu dữ liệu; chúng không thể luôn được xác định chỉ bằng cách nhìn vào bảng dữ liệu. Đặc biệt, MNAR có thể gây thiên lệch mà việc điền trung vị đơn giản không giải quyết được.

### 2.3. Thiếu dữ liệu có thể mang thông tin

Trong một số bài toán, bản thân việc một trường bị thiếu đã liên quan đến nhãn cần dự đoán. Ví dụ:

- Khách hàng không khai báo thu nhập có thể có hành vi khác nhóm khai báo.
- Một xét nghiệm chỉ được thực hiện khi bác sĩ nghi ngờ một tình trạng cụ thể.
- Một cảm biến ngừng gửi dữ liệu có thể báo hiệu sự cố thiết bị.

Khi đó, thay giá trị thiếu bằng trung bình hoặc trung vị có thể làm mất thông tin. Một **missing indicator** — đặc trưng chỉ báo trường đó có bị thiếu hay không — có thể giúp mô hình học mối liên hệ này.

Tuy nhiên, thiếu dữ liệu cũng có thể phản ánh quy trình thu thập không công bằng hoặc một lỗi hệ thống. Không nên mặc định việc thiếu luôn là tín hiệu hữu ích; cần kiểm tra theo nhóm, thời gian và mục tiêu nghiệp vụ.

## 3. Cây quyết định xử lý giá trị thiếu như thế nào?

### 3.1. Cây quyết định và phép chia

Một cây quyết định phân loại dữ liệu bằng các câu hỏi tại từng nút. Ví dụ:

- Thu nhập có nhỏ hơn 20 triệu đồng không?
- Số lần thanh toán trễ có lớn hơn 2 không?
- Loại hợp đồng có thuộc nhóm dài hạn không?

Với một đặc trưng số \(x_j\), một phép chia nhị phân có thể viết:

\[
x_j \leq t
\quad \text{hoặc} \quad
x_j > t,
\]

trong đó \(t\) là ngưỡng được chọn trong quá trình huấn luyện.

Nếu \(x_j\) bị thiếu, phép so sánh không thể cho kết quả đúng/sai theo cách thông thường. Thuật toán cần một quy tắc bổ sung để quyết định mẫu đi về nhánh trái hay nhánh phải.

### 3.2. Định tuyến giá trị thiếu ngay trong thuật toán

Một số triển khai cây quyết định có **native missing-value handling**. Khi tìm một phép chia trên đặc trưng, thuật toán có thể thử phân các mẫu có giá trị quan sát được theo ngưỡng, sau đó đánh giá hai phương án:

1. Đưa tất cả mẫu thiếu của đặc trưng đó về nhánh trái.
2. Đưa tất cả mẫu thiếu của đặc trưng đó về nhánh phải.

Thuật toán chọn phương án tạo ra mức cải thiện tiêu chí chia tốt hơn, chẳng hạn giảm impurity nhiều hơn. Như vậy, hướng đi của giá trị thiếu được học từ dữ liệu huấn luyện tại nút tương ứng.

Khi dự đoán, nếu đặc trưng bị thiếu và nút đã học được hướng định tuyến, mẫu được đưa theo hướng đó. Một số triển khai còn có quy tắc dự phòng, chẳng hạn đưa mẫu thiếu về nhánh có nhiều mẫu huấn luyện hơn nếu đặc trưng đó không có giá trị thiếu tại thời điểm fit.

Cơ chế cụ thể phụ thuộc thư viện, estimator, phiên bản và cấu hình. Không nên suy ra rằng mọi thuật toán cây đều có cách xử lý NaN giống nhau.

### 3.3. Ví dụ trực quan

Giả sử một nút cây phân chia khách hàng theo thu nhập:

\[
\text{Thu nhập} \leq 20
\]

Trong tập huấn luyện tại nút này có:

- 40 khách hàng có thu nhập được ghi nhận và đi về nhánh trái.
- 30 khách hàng có thu nhập được ghi nhận và đi về nhánh phải.
- 10 khách hàng bị thiếu thu nhập.

Thuật toán đánh giá cả hai cách định tuyến 10 khách hàng thiếu. Nếu đưa họ sang trái làm impurity giảm nhiều hơn, hướng trái được lưu lại cho nút đó. Đây là ví dụ minh họa; kết quả thực tế phải được tính theo tiêu chí và phân phối nhãn của dữ liệu.

Điểm quan trọng là hướng định tuyến có thể khác nhau giữa các nút. Không nhất thiết tất cả giá trị thiếu của một đặc trưng đều được đưa về cùng một nhánh trong toàn bộ cây.

### 3.4. Không phải mọi mô hình cây đều hỗ trợ NaN native

Khả năng xử lý giá trị thiếu phụ thuộc triển khai:

- Một số phiên bản mới của **scikit-learn DecisionTreeClassifier** và **DecisionTreeRegressor** có hỗ trợ NaN trực tiếp trong các cấu hình được tài liệu hóa; hỗ trợ này được giới thiệu từ scikit-learn 1.3.
- **HistGradientBoostingClassifier** và **HistGradientBoostingRegressor** của scikit-learn có cơ chế xử lý giá trị thiếu trong thuật toán boosting.
- Các thư viện như XGBoost, LightGBM và CatBoost có cách xử lý thiếu riêng; quy tắc và tham số không hoàn toàn giống nhau.
- Một estimator cây khác hoặc một phiên bản thư viện cũ có thể từ chối dữ liệu chứa NaN.

Trước khi bỏ bước imputation, hãy kiểm tra tài liệu của đúng estimator và phiên bản đang cài đặt. Nếu pipeline có nhiều mô hình khác nhau, bước tiền xử lý chung có thể cần thiết để bảo đảm mọi mô hình nhận được dữ liệu hợp lệ.

### 3.5. Native handling không có nghĩa là không cần kiểm tra dữ liệu

Ngay cả khi mô hình hỗ trợ NaN, vẫn cần:

- Đo tỷ lệ thiếu của từng đặc trưng.
- Kiểm tra sự khác biệt giữa nhóm có dữ liệu và nhóm bị thiếu.
- Xác định giá trị thiếu do không áp dụng hay do lỗi thu thập.
- Kiểm tra liệu đặc trưng có thể bị thiếu ở thời điểm dự đoán hay không.
- Theo dõi tỷ lệ thiếu sau triển khai.

Native handling giải quyết cách thuật toán phân nhánh khi gặp NaN; nó không tự sửa dữ liệu sai, không loại bỏ thiên lệch do cơ chế thiếu và không bảo đảm mô hình khái quát tốt.

## 4. Các chiến lược xử lý giá trị thiếu

Có hai quyết định thường bị nhầm lẫn:

- **Định tuyến thiếu trong thuật toán:** mô hình học cách xử lý mẫu thiếu khi chia nút.
- **Imputation trong pipeline:** thay giá trị thiếu bằng một giá trị được ước lượng hoặc quy ước trước khi mô hình nhận dữ liệu.

Ngoài ra, có thể thêm missing indicator để giữ lại thông tin về việc thiếu.

### 4.1. Giữ nguyên NaN khi estimator hỗ trợ

Đây là lựa chọn có thể cân nhắc khi:

- Estimator có native missing-value handling.
- Cơ chế định tuyến phù hợp với cách dữ liệu thiếu phát sinh.
- Các đặc trưng và định dạng đầu vào được estimator hỗ trợ.
- Muốn tránh áp đặt một giá trị điền có thể làm sai lệch phân phối.

Ưu điểm là mô hình học hướng xử lý thiếu trực tiếp trong quá trình tối ưu. Hạn chế là phụ thuộc estimator và phiên bản; khi thay mô hình, bước tiền xử lý có thể phải thiết kế lại.

### 4.2. Xóa hàng có giá trị thiếu

Có thể loại bỏ các hàng bị thiếu nếu:

- Tỷ lệ thiếu rất nhỏ.
- Việc thiếu gần như ngẫu nhiên.
- Số mẫu còn lại vẫn đủ đại diện cho các lớp và nhóm quan trọng.
- Quy trình nghiệp vụ chấp nhận bỏ các bản ghi đó.

Không nên xóa hàng theo phản xạ. Nếu khách hàng có thu nhập cao thường không khai báo, việc xóa họ có thể làm thay đổi phân phối dữ liệu và khiến mô hình đánh giá sai nhóm này.

Cũng cần phân biệt xóa hàng thiếu đặc trưng với xử lý nhãn mục tiêu bị thiếu. Với bài toán học có giám sát, nếu không biết nhãn thật thì thông thường không thể dùng hàng đó để tính loss giám sát; nhưng vẫn có thể giữ lại cho các mục tiêu khai thác dữ liệu khác.

### 4.3. Điền bằng trung bình hoặc trung vị

Với đặc trưng số:

- **Mean imputation:** thay giá trị thiếu bằng trung bình của đặc trưng.
- **Median imputation:** thay bằng trung vị của đặc trưng.

Trung bình nhạy với ngoại lệ. Trung vị thường bền vững hơn khi phân phối lệch hoặc có outlier.

Ví dụ, thu nhập của một nhóm khách hàng là:

\[
8,\ 10,\ 12,\ 14,\ 56.
\]

Trung bình bằng 20, còn trung vị bằng 12. Nếu thu nhập có phân phối lệch phải, điền trung vị có thể tạo giá trị đại diện hợp lý hơn.

Tuy nhiên, cả hai cách đều làm giảm độ biến thiên của đặc trưng và không phản ánh bất định của giá trị chưa quan sát. Cần so sánh trên validation thay vì mặc định trung vị luôn tốt.

### 4.4. Điền bằng giá trị cố định

Có thể dùng một hằng số như 0, -1 hoặc một mã đặc biệt. Cần kiểm tra giá trị đó có thể là giá trị hợp lệ trong dữ liệu hay không.

- Nếu 0 là giá trị có ý nghĩa, dùng 0 để biểu diễn thiếu có thể làm mô hình nhầm lẫn.
- Với đặc trưng phân loại, có thể dùng một category riêng như “Không rõ” hoặc “Chưa cung cấp”.
- Với đặc trưng số, một giá trị sentinel ngoài miền hợp lệ có thể hữu ích nếu miền dữ liệu được xác định chắc chắn, nhưng vẫn nên cân nhắc missing indicator.

Giá trị cố định không tự bảo đảm mô hình hiểu đây là thiếu. Cây có thể tạo một nhánh riêng cho sentinel nếu dữ liệu hỗ trợ điều đó, nhưng phải kiểm tra tính ổn định và ý nghĩa của cách mã hóa.

### 4.5. Điền theo nhóm

Một số trường có phân phối rất khác nhau giữa các nhóm. Có thể điền trung vị theo khu vực, loại sản phẩm hoặc nhóm tuổi thay vì dùng một trung vị chung.

Ví dụ, thời gian xử lý đơn hàng có thể khác nhau giữa dịch vụ tiêu chuẩn và dịch vụ nhanh. Điền một giá trị chung có thể tạo ra giá trị không đại diện cho cả hai nhóm.

Cần bảo đảm:

- Nhóm dùng để điền có sẵn tại thời điểm dự đoán.
- Thống kê nhóm chỉ được học từ training data.
- Có quy tắc dự phòng cho nhóm mới hoặc nhóm không có quan sát hợp lệ.
- Việc phân nhóm không sử dụng thông tin tương lai hoặc nhãn test.

### 4.6. KNN imputation và iterative imputation

Các phương pháp phức tạp hơn gồm:

- **KNN imputation:** tìm các mẫu gần nhau dựa trên đặc trưng quan sát được rồi dùng giá trị của hàng xóm để điền.
- **Iterative imputation:** lần lượt dự đoán một đặc trưng bị thiếu từ các đặc trưng còn lại, lặp lại qua nhiều vòng.

Chúng có thể giữ được cấu trúc tương quan tốt hơn cách điền một hằng số đơn giản trong một số dữ liệu. Tuy nhiên, chi phí tính toán cao hơn, phụ thuộc thang đo và có thể tạo ra giá trị sai nếu các mẫu gần nhau không thực sự tương đồng.

Đối với cây quyết định, phương pháp điền phức tạp không mặc nhiên tốt hơn. Cần so sánh với median/most-frequent và native missing handling trên cùng quy trình validation.

## 5. Missing indicator: giữ thông tin về việc thiếu

### 5.1. Ý tưởng

Với một đặc trưng \(x_j\), tạo biến chỉ báo:

\[
m_j=
\begin{cases}
1,& x_j\text{ bị thiếu},\\
0,& x_j\text{ được quan sát}.
\end{cases}
\]

Sau đó điền giá trị cho \(x_j\) và đưa cả \(x_j\) lẫn \(m_j\) vào mô hình.

Ví dụ:

| Thu nhập ban đầu | Thu nhập sau imputation | Thiếu thu nhập |
| ---: | ---: | ---: |
| 12 | 12 | 0 |
| NaN | 15 | 1 |
| 20 | 20 | 0 |
| NaN | 15 | 1 |

Mô hình có thể dùng đặc trưng thu nhập đã điền để phân chia theo mức thu nhập và dùng cột chỉ báo để học sự khác biệt giữa người khai báo và người không khai báo.

### 5.2. Khi nào nên dùng?

Missing indicator có thể hữu ích khi:

- Việc thiếu liên quan đến quy trình nghiệp vụ.
- Tỷ lệ thiếu khác nhau đáng kể giữa các nhóm.
- Bản thân hành vi không cung cấp dữ liệu có ý nghĩa dự đoán.
- Cần phân tích xem mô hình có đang dựa quá nhiều vào trạng thái thiếu hay không.

Không cần tạo chỉ báo cho mọi cột trong mọi trường hợp. Nếu thiếu hoàn toàn ngẫu nhiên và không mang thông tin, biến chỉ báo có thể không giúp ích. Nếu missingness phản ánh quy trình thu thập không ổn định, mô hình có thể phụ thuộc vào tín hiệu đó rồi suy giảm khi quy trình thay đổi.

### 5.3. Cách tạo trong scikit-learn

Với đặc trưng số, **SimpleImputer(add_indicator=True)** có thể vừa điền giá trị vừa thêm chỉ báo thiếu. Mặc định, chỉ những đặc trưng có giá trị thiếu trong tập fit mới có cột chỉ báo tương ứng. Nếu cần chỉ báo cho mọi đặc trưng, có thể dùng **MissingIndicator(features="all")** trong một nhánh xử lý riêng của pipeline.

Với đặc trưng phân loại, điền một category riêng như “Không rõ” rồi one-hot encode cũng có thể giữ thông tin về trạng thái thiếu.

## 6. Xử lý riêng cho đặc trưng số và phân loại

### 6.1. Đặc trưng số

Một quy trình phổ biến:

1. Kiểm tra tỷ lệ thiếu và phân phối.
2. Xem xét ngoại lệ và đơn vị đo.
3. Chọn native handling, median/mean hoặc phương pháp phù hợp.
4. Thêm missing indicator nếu việc thiếu mang thông tin.
5. Đánh giá tác động đến metric và phân tích sai số.

Cây quyết định không yêu cầu đặc trưng số phải chuẩn hóa như một số mô hình dựa trên khoảng cách. Tuy vậy, việc xử lý thiếu vẫn cần nhất quán và đúng thời điểm.

### 6.2. Đặc trưng phân loại

Với biến phân loại, có thể:

- Điền bằng category xuất hiện nhiều nhất.
- Điền bằng category riêng “Không rõ”.
- Dùng encoder hỗ trợ giá trị thiếu theo cách được tài liệu hóa.
- Giữ NaN nếu estimator và cách biểu diễn đầu vào hỗ trợ trực tiếp.

Nếu dùng one-hot encoding, phải đặt imputer trước encoder trong cùng pipeline để dữ liệu đầu vào hợp lệ. Cần cấu hình **handle_unknown="ignore"** hoặc một chính sách tương đương để xử lý category mới xuất hiện khi dự đoán.

### 6.3. Giá trị thiếu và giá trị không hợp lệ

Không nên chuyển mọi giá trị bất thường thành NaN mà không xem xét ý nghĩa. Ví dụ:

- Tuổi bằng -5 có thể là lỗi nhập liệu.
- Thu nhập bằng 0 có thể là hợp lệ.
- Chuỗi “N/A” có thể có nghĩa không áp dụng, không rõ hoặc chưa thu thập.
- Ngày 01/01/1900 có thể là ngày mặc định của hệ thống chứ không phải ngày thực.

Cần chuẩn hóa mã thiếu và xác định quy tắc dữ liệu trước khi huấn luyện. Nếu không, mô hình có thể học từ lỗi nhập liệu hoặc cách mã hóa thiếu không nhất quán.

## 7. Pipeline giúp xử lý thiếu đúng cách

### 7.1. Vì sao cần pipeline?

Giả sử ta tính trung vị trên toàn bộ dữ liệu rồi mới chia train/test. Trung vị khi đó đã sử dụng thông tin từ test. Dù không dùng nhãn test, đây vẫn là một dạng **data leakage** vì thống kê tiền xử lý của test đã ảnh hưởng đến dữ liệu huấn luyện.

Quy trình đúng là:

1. Chia dữ liệu thành train, validation và test theo cấu trúc phù hợp.
2. Fit imputer trên train.
3. Dùng imputer đã fit để biến đổi validation và test.
4. Huấn luyện mô hình trong cùng pipeline.
5. Chọn siêu tham số bằng validation hoặc cross-validation.
6. Chỉ đánh giá test sau khi đã chốt quy trình.

Khi dùng cross-validation, đặt imputer trong pipeline để mỗi fold chỉ học thống kê từ phần training của fold đó.

### 7.2. Pipeline cho dữ liệu số và phân loại

Ví dụ sau dùng trung vị cho đặc trưng số, thêm missing indicator, điền category riêng cho biến phân loại, one-hot encode rồi huấn luyện DecisionTreeClassifier.

~~~python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

# X là DataFrame; y là nhãn phân loại.
numeric_features = ["age", "income", "late_payments"]
categorical_features = ["region", "contract_type"]

numeric_pipeline = Pipeline(
    steps=[
        (
            "imputer",
            SimpleImputer(
                strategy="median",
                add_indicator=True,
            ),
        ),
    ]
)

categorical_pipeline = Pipeline(
    steps=[
        (
            "imputer",
            SimpleImputer(
                strategy="constant",
                fill_value="__MISSING__",
            ),
        ),
        (
            "onehot",
            OneHotEncoder(handle_unknown="ignore"),
        ),
    ]
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ]
)

model = Pipeline(
    steps=[
        ("preprocess", preprocessor),
        (
            "tree",
            DecisionTreeClassifier(
                max_depth=5,
                min_samples_leaf=10,
                random_state=42,
            ),
        ),
    ]
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

model.fit(X_train, y_train)
prediction = model.predict(X_test)

print("Classification report:")
print(classification_report(y_test, prediction, zero_division=0))

print("Confusion matrix:")
print(confusion_matrix(y_test, prediction))
~~~

### 7.3. Giải thích pipeline

- **SimpleImputer(strategy="median")** học trung vị từ các mẫu huấn luyện của từng fold.
- **add_indicator=True** thêm chỉ báo cho các cột số bị thiếu trong tập fit.
- **SimpleImputer(strategy="constant")** thay giá trị phân loại thiếu bằng category riêng.
- **OneHotEncoder(handle_unknown="ignore")** mã hóa category và không dừng khi gặp category chưa thấy lúc fit.
- **ColumnTransformer** áp dụng quy trình khác nhau cho cột số và cột phân loại.
- **Pipeline** bảo đảm các bước tiền xử lý được fit cùng mô hình trên phần training thích hợp.

Ví dụ giả định các cột trong DataFrame tồn tại, nhãn không bị thiếu và bài toán phù hợp với phép chia phân tầng. Trong dự án thực, hãy thay tên cột, splitter và metric theo dữ liệu.

Nếu một cột hoàn toàn thiếu trong training, cần kiểm tra hành vi của phiên bản **SimpleImputer** đang dùng và chính sách giữ/xóa cột rỗng. Không được để việc thay đổi số cột sau imputation làm sai lệch thứ tự đặc trưng giữa train và lúc triển khai.

### 7.4. Ví dụ giữ NaN cho estimator có hỗ trợ native

Với phiên bản scikit-learn và estimator có hỗ trợ NaN trực tiếp, có thể huấn luyện cây trên các đặc trưng số còn chứa NaN:

~~~python
from sklearn.tree import DecisionTreeClassifier

native_tree = DecisionTreeClassifier(
    max_depth=5,
    min_samples_leaf=10,
    random_state=42,
)

# X_train_numeric giữ nguyên NaN.
native_tree.fit(X_train_numeric, y_train)

# X_test_numeric cũng có thể chứa NaN nếu estimator hỗ trợ.
prediction = native_tree.predict(X_test_numeric)
~~~

Đoạn mã này chỉ phù hợp khi đúng phiên bản và cấu hình **DecisionTreeClassifier** hỗ trợ giá trị thiếu. Với phiên bản cũ hoặc estimator không hỗ trợ, lệnh fit có thể báo lỗi. Hãy kiểm tra tài liệu của phiên bản cài đặt trước khi bỏ imputation. Không nên bắt lỗi rồi âm thầm thay NaN bằng 0 vì cách làm đó có thể che giấu một lỗi dữ liệu.

## 8. Đánh giá cách xử lý thiếu

Không nên chọn cách xử lý chỉ dựa trên một metric tổng thể. Cần thiết kế thí nghiệm so sánh các phương án trên cùng một phép chia dữ liệu.

### 8.1. Các phương án nên so sánh

Ví dụ:

- Baseline xóa các hàng thiếu nếu tỷ lệ thiếu nhỏ và việc xóa có thể chấp nhận.
- Median imputation cho biến số.
- Most-frequent hoặc category riêng cho biến phân loại.
- Imputation kèm missing indicator.
- Native missing-value handling nếu estimator hỗ trợ.

Giữ các yếu tố khác càng giống nhau càng tốt: dữ liệu, phép chia, cấu hình cây, metric và quy trình chọn tham số. Nếu so sánh hai estimator khác nhau, ghi rõ cả khác biệt về thuật toán chứ không chỉ khác biệt xử lý thiếu.

### 8.2. Metric

Với phân loại:

- **Accuracy:** tỷ lệ dự đoán đúng.
- **Precision và recall:** đánh giá từng lớp.
- **F1 hoặc macro-F1:** cân bằng precision và recall; macro-F1 coi trọng các lớp ngang nhau.
- **Balanced accuracy:** trung bình recall giữa các lớp.
- **Confusion matrix:** cho biết các lớp bị nhầm với nhau.

Với hồi quy:

- **MAE:** sai số tuyệt đối trung bình.
- **RMSE:** nhạy hơn với sai số lớn.
- **R²:** mức độ giải thích biến thiên theo định nghĩa của metric.

Nếu lớp hiếm quan trọng, không nên chỉ xem accuracy. Nếu mục tiêu là dự báo một giá trị liên tục, cần chọn metric phù hợp với chi phí sai số và phân phối mục tiêu.

### 8.3. Phân tích theo nhóm

Đánh giá tỷ lệ thiếu và lỗi dự đoán theo:

- Khu vực hoặc nhóm khách hàng.
- Nhóm sản phẩm hoặc loại dịch vụ.
- Thời gian, mùa vụ hoặc giai đoạn vận hành.
- Nhóm có nhiều và ít dữ liệu thiếu.
- Nhóm category mới xuất hiện khi triển khai.

Một cách xử lý có thể cải thiện metric chung nhưng làm giảm recall ở một nhóm cụ thể. Vì vậy, cần xem cả hiệu năng và mức độ thiếu dữ liệu theo nhóm.

### 8.4. Kiểm tra độ nhạy

Có thể thay đổi chiến lược imputation hoặc tỷ lệ thiếu trong một thí nghiệm có kiểm soát để quan sát độ nhạy của mô hình. Ví dụ, che ngẫu nhiên một phần giá trị đã quan sát trong tập validation rồi so sánh dự đoán trước và sau khi che.

Thí nghiệm này chỉ kiểm tra một kiểu thiếu được mô phỏng. Nếu dữ liệu thực thiếu theo MNAR hoặc theo một quy trình có cấu trúc, che ngẫu nhiên không tái hiện đầy đủ tình huống đó.

## 9. Các rủi ro cần tránh

### 9.1. Data leakage từ imputation

Tính mean, median hoặc mode trên toàn bộ dữ liệu trước khi chia train/test làm thông tin test ảnh hưởng đến bước tiền xử lý. Đặt imputer trong pipeline và fit trên training fold.

### 9.2. Dùng giá trị tương lai để điền dữ liệu quá khứ

Với dữ liệu thời gian, không dùng quan sát xuất hiện sau thời điểm dự đoán để điền một giá trị trong quá khứ. Ví dụ, không dùng số dư cuối tháng để điền số dư tại thời điểm đầu tháng nếu mô hình phải dự đoán ở đầu tháng.

Có thể cần forward fill hoặc thống kê theo cửa sổ quá khứ, nhưng phải bảo đảm không nhìn trước tương lai và quy tắc giống nhau giữa huấn luyện với triển khai.

### 9.3. Điền theo nhóm bằng thông tin không có lúc dự đoán

Nếu dùng trung vị theo nhóm, nhóm phải được xác định từ thông tin có sẵn tại thời điểm dự đoán. Không tạo nhóm dựa trên kết quả tương lai hoặc nhãn mục tiêu.

### 9.4. Giữ một category thiếu nhưng không kiểm tra drift

Nếu mô hình học rằng “Không rõ” gắn với một kết quả, thay đổi quy trình thu thập có thể làm tỷ lệ category này thay đổi mạnh. Cần theo dõi tỷ lệ thiếu theo đặc trưng và nhóm sau triển khai.

### 9.5. Điền nhãn mục tiêu như điền đặc trưng

Không nên tự động dùng mean, mode hoặc một giá trị cố định để điền nhãn mục tiêu bị thiếu trong bài toán học có giám sát. Điều đó tạo ra nhãn giả và làm sai quá trình học. Thông thường, chỉ những hàng có nhãn hợp lệ mới tham gia huấn luyện có giám sát; các hàng không nhãn có thể được giữ cho các mục tiêu dự đoán hoặc học bán giám sát riêng.

### 9.6. Giả định cây quyết định luôn tự xử lý NaN

Tên thuật toán không đủ để kết luận khả năng xử lý thiếu. Hãy xác minh estimator, phiên bản, kiểu dữ liệu và API. Nếu pipeline dùng một bước biến đổi hoặc estimator trung gian không hỗ trợ NaN, dữ liệu vẫn có thể bị từ chối trước khi tới cây.

## 10. Quy trình thực hành đề xuất

1. **Chuẩn hóa mã thiếu:** chuyển chuỗi rỗng, mã đặc biệt và giá trị không hợp lệ thành biểu diễn thiếu nhất quán sau khi xác định ý nghĩa.
2. **Đo tỷ lệ thiếu:** thống kê theo cột, hàng, lớp, nhóm và thời gian.
3. **Tìm nguyên nhân:** xác định thiếu do không áp dụng, không thu thập, lỗi hệ thống hay quyết định của người dùng.
4. **Kiểm tra estimator:** xác minh native missing-value handling trong đúng phiên bản và cấu hình.
5. **Tạo baseline:** thử cách đơn giản như median/most-frequent hoặc native handling.
6. **Thử missing indicator:** đánh giá xem trạng thái thiếu có mang thông tin hữu ích không.
7. **Đóng gói pipeline:** imputer, encoder và mô hình cùng nằm trong pipeline.
8. **Chia dữ liệu đúng:** stratified, group hoặc temporal split tùy cấu trúc quan sát.
9. **So sánh trên validation:** giữ cùng phép chia và metric; chọn phương án theo mục tiêu.
10. **Đánh giá test:** chỉ mở test sau khi chốt quy trình.
11. **Phân tích sai số:** xem hiệu năng theo nhóm và mức độ thiếu.
12. **Giám sát triển khai:** theo dõi tỷ lệ thiếu, category mới và chất lượng dự đoán theo thời gian.

## 11. Các lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nghĩ mọi cây quyết định đều nhận NaN | Hỗ trợ phụ thuộc estimator, thư viện và phiên bản | Kiểm tra tài liệu của đúng cấu hình |
| Điền mọi cột số bằng 0 | 0 có thể là giá trị hợp lệ | Chọn mean, median, sentinel hoặc native handling theo ngữ cảnh |
| Dùng mode cho mọi biến phân loại | Category phổ biến có thể không đại diện cho lý do thiếu | Cân nhắc category riêng và missing indicator |
| Xóa tất cả hàng thiếu | Có thể làm mất nhóm quan trọng và gây thiên lệch | Đánh giá tỷ lệ thiếu và cơ chế thiếu trước |
| Tính median trên toàn bộ dữ liệu | Gây leakage từ validation/test | Đặt imputer trong pipeline |
| Không theo dõi tỷ lệ thiếu sau triển khai | Quy trình thu thập có thể thay đổi | Theo dõi missing rate theo cột, nhóm và thời gian |
| Dùng thông tin tương lai để điền | Làm kết quả đánh giá lạc quan giả tạo | Chỉ dùng thông tin có sẵn tại thời điểm dự đoán |
| Điền nhãn mục tiêu bị thiếu bằng mode | Tạo nhãn giả cho học có giám sát | Chỉ fit trên nhãn hợp lệ hoặc dùng phương pháp bán giám sát phù hợp |
| Tin rằng missing indicator luôn hữu ích | Có thể học tín hiệu không ổn định hoặc thiên lệch | So sánh trên validation và theo dõi drift |
| Dùng một metric tổng thể | Có thể che giấu nhóm có nhiều dữ liệu thiếu và lỗi cao | Báo cáo metric theo lớp và nhóm |

## 12. Bài tập tự luyện

### Bài 1 — Nhận diện cơ chế thiếu

Một nền tảng cho vay có trường thu nhập bị thiếu. Dữ liệu cho thấy người dùng ở một số khu vực thường bỏ qua trường này; sau khi xét khu vực, khả năng thiếu không còn liên quan rõ đến các biến quan sát khác.

1. Cơ chế thiếu nào có thể phù hợp nhất?
2. Vì sao không nên xóa tất cả hàng thiếu ngay lập tức?
3. Một missing indicator có thể giúp mô hình như thế nào?

### Bài 2 — Chọn cách xử lý

Một tập dữ liệu có:

- Tuổi: thiếu 2%, phân phối tương đối đối xứng.
- Thu nhập: thiếu 25%, phân phối lệch phải.
- Khu vực: thiếu 8%, biến phân loại.
- Số lần thanh toán trễ: thiếu 0,5%, giá trị 0 là hợp lệ.

Đề xuất một cách xử lý ban đầu cho từng đặc trưng và giải thích ngắn gọn. Nêu thêm một phương án cần được thử nghiệm để so sánh.

### Bài 3 — Hiểu định tuyến NaN

Tại một nút cây, thuật toán thử đưa các mẫu thiếu sang trái và sang phải. Phương án trái làm impurity sau chia thấp hơn.

1. Thuật toán sẽ lưu hướng nào cho nút đó?
2. Hướng định tuyến có bắt buộc giống nhau ở mọi nút khác không?
3. Vì sao native handling không giải quyết được mọi vấn đề do dữ liệu thiếu?

### Bài 4 — Phát hiện leakage

Một nhóm tính trung vị của toàn bộ cột thu nhập trên 10.000 mẫu, điền NaN rồi mới chia train/test.

1. Quy trình này có vấn đề gì?
2. Thống kê median nên được học từ phần dữ liệu nào?
3. Pipeline giải quyết vấn đề ra sao khi dùng cross-validation?

### Bài 5 — Đọc missing indicator

Một khách hàng có:

- Thu nhập gốc: NaN.
- Thu nhập sau imputation: 15.
- Missing indicator: 1.

Giải thích hai đặc trưng sau imputation biểu diễn điều gì. Vì sao mô hình có thể cần cả hai?

### Đáp án tự đối chiếu

**Bài 1:** Cơ chế có thể phù hợp với MAR nếu khu vực giải thích được khả năng thiếu sau khi xét các biến quan sát. Xóa hàng có thể làm giảm đại diện của một số khu vực. Missing indicator cho phép mô hình học mối liên hệ giữa trạng thái không khai báo và nhãn, nhưng cần kiểm tra xem mối liên hệ đó có ổn định và phù hợp nghiệp vụ hay không.

**Bài 2:** Tuổi có thể thử mean hoặc median; thu nhập nên bắt đầu bằng median do phân phối lệch phải, có thể thêm indicator vì tỷ lệ thiếu đáng kể; khu vực có thể dùng category “Không rõ” rồi one-hot encode; số lần thanh toán trễ có thể dùng median hoặc native handling nếu estimator hỗ trợ, đồng thời xem xét indicator. So sánh với native missing handling hoặc một phương án imputation khác trên validation.

**Bài 3:** Chọn hướng trái vì tạo impurity sau chia thấp hơn theo tiêu chí đang dùng. Hướng định tuyến được học tại từng nút nên có thể khác nhau giữa các nút. Native handling chỉ xác định cách mẫu thiếu đi qua cây; nó không giải quyết nguyên nhân thiếu, thiên lệch MNAR, lỗi nhập liệu hoặc drift.

**Bài 4:** Median đã sử dụng cả thông tin của test, gây leakage. Median phải được fit trên training partition hoặc training fold. Pipeline fit imputer riêng trong mỗi fold, sau đó chỉ transform validation fold bằng thống kê đã học từ phần train của fold đó.

**Bài 5:** Giá trị 15 là giá trị thay thế để mô hình có thể sử dụng đặc trưng số; indicator bằng 1 cho biết giá trị gốc đã bị thiếu. Mô hình có thể dùng mức thu nhập đại diện và đồng thời học khác biệt giữa người khai báo với người không khai báo.

## 13. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Missing value** | Giá trị không được quan sát hoặc không có sẵn trong dữ liệu. |
| **MCAR** | Việc thiếu không phụ thuộc vào dữ liệu quan sát hoặc chưa quan sát. |
| **MAR** | Việc thiếu có thể giải thích bằng các biến đã quan sát. |
| **MNAR** | Việc thiếu còn phụ thuộc vào giá trị chưa quan sát hoặc yếu tố chưa ghi nhận. |
| **Native missing handling** | Estimator học hoặc áp dụng quy tắc xử lý NaN bên trong thuật toán. |
| **Imputation** | Thay giá trị thiếu bằng giá trị ước lượng hoặc quy ước. |
| **Missing indicator** | Biến chỉ báo một đặc trưng có bị thiếu hay không. |
| **SimpleImputer** | Công cụ điền giá trị thiếu theo chiến lược xác định. |
| **ColumnTransformer** | Áp dụng quy trình tiền xử lý khác nhau cho từng nhóm cột. |
| **Pipeline** | Đóng gói tiền xử lý và mô hình để fit đúng trong train/fold train. |
| **Data leakage** | Thông tin từ validation/test ảnh hưởng đến quá trình huấn luyện hoặc tiền xử lý. |
| **Missingness drift** | Tỷ lệ hoặc cơ chế thiếu thay đổi theo thời gian hoặc nhóm. |

**Kết luận:** Giá trị thiếu có thể được xử lý bằng cơ chế native của một số estimator cây, bằng imputation trong pipeline hoặc bằng cách kết hợp imputation với missing indicator. Cách phù hợp phụ thuộc nguyên nhân thiếu, kiểu đặc trưng, khả năng của estimator và thời điểm dự đoán. Cần xác minh hỗ trợ NaN của đúng phiên bản, học thống kê điền chỉ từ training data, so sánh phương án trên validation và theo dõi tỷ lệ thiếu theo nhóm sau triển khai.
