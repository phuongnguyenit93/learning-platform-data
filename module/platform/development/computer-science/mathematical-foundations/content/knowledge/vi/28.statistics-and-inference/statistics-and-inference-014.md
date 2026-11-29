# Thiên lệch chọn mẫu, kiểm định nhiều lần và khả năng tái lập

Một thử nghiệm có thể tính đúng mọi công thức nhưng vẫn đưa ra kết luận sai mục tiêu. Dữ liệu chỉ chứa những lần chạy thành công, một trong hàng trăm phép so sánh được chọn vì có giá trị p nhỏ nhất, hoặc nhóm khác không thể xác định cấu hình đã dùng để tạo kết quả.

Ba vấn đề này xuất hiện ở những bước khác nhau:

- **Thiên lệch chọn mẫu:** những gì được quan sát không đại diện đúng đối tượng cần kết luận.
- **Kiểm định nhiều lần:** nhiều cơ hội tìm thấy kết quả nổi bật làm thay đổi nguy cơ kết luận sai.
- **Khả năng tái lập:** cần đủ thông tin để thực hiện lại phân tích và kiểm tra xem kết luận còn đứng vững trên dữ liệu mới hay không.

Trong chương **Thống kê và suy luận**, bài học này nối các vấn đề đó với xác suất có điều kiện, cận hợp và thiết kế quy trình phân tích. Các ví dụ về đo hiệu năng và thử nghiệm phần mềm giúp phân biệt một con số được tính đúng với một kết luận thống kê có thể kiểm tra.

## 1. Xác định quần thể và kết luận mục tiêu

Trước khi phân tích, cần nói rõ muốn kết luận về ai hoặc điều gì:

- Tất cả yêu cầu gửi đến một dịch vụ trong một khoảng thời gian?
- Những yêu cầu đã hoàn thành?
- Tất cả người dùng hay mỗi phiên truy cập?
- Một tập đầu vào kiểm thử hay những đầu vào sẽ xuất hiện khi vận hành?

**Quần thể mục tiêu** là tập đối tượng hoặc cơ chế mà kết luận hướng tới. **Mẫu quan sát** là dữ liệu thực sự được ghi lại.

Hai tập không nhất thiết trùng nhau. Một mẫu chỉ gồm người dùng hoạt động vẫn có thể mô tả đúng nhóm người dùng hoạt động, nhưng chưa tự cho phép kết luận về cả những người đã ngừng sử dụng.

Vì vậy, không gọi mọi khác biệt giữa mẫu và quần thể là lỗi một cách máy móc. Cần đối chiếu với chính mục tiêu đã đặt ra.

### Cùng dữ liệu, khác trọng số có thể là khác câu hỏi

Trung bình theo từng yêu cầu và trung bình theo từng người dùng không giống nhau nếu số yêu cầu của mỗi người khác nhau.

Một người tạo 1000 yêu cầu sẽ có trọng số lớn hơn một người tạo một yêu cầu trong trung bình theo yêu cầu. Nếu muốn mỗi người đóng góp ngang nhau, phải định nghĩa và tính theo đơn vị người dùng.

Xác định đơn vị phân tích trước giúp tránh việc gọi một thống kê là “trải nghiệm người dùng trung bình” trong khi thực tế đang đo “trải nghiệm của một yêu cầu được chọn đều”.

## 2. Chọn mẫu là một phép điều kiện hóa

Gọi \(Y\) là đại lượng cần nghiên cứu và \(S\) là chỉ báo một đối tượng được đưa vào dữ liệu:

\[
S=1\quad\text{nghĩa là được quan sát}.
\]

Phân bố trong dữ liệu được chọn là:

\[
P(Y\in A\mid S=1),
\]

trong khi mục tiêu có thể là:

\[
P(Y\in A).
\]

Với các mẫu số dương, Bayes cho:

\[
P(Y\in A\mid S=1)
=\frac{P(S=1\mid Y\in A)P(Y\in A)}{P(S=1)}.
\]

Nếu khả năng được chọn khác nhau theo những đặc điểm liên quan đến \(Y\), phân bố quan sát có thể khác phân bố mục tiêu.

Một điều kiện đủ để hai phân bố bằng nhau là \(Y\) độc lập với việc được chọn. Điều kiện này cần được biện minh từ thiết kế hoặc mô hình, không được suy ra chỉ vì đã thu thập nhiều dữ liệu.

### Sai lệch và dao động ngẫu nhiên

Ngay cả một thiết kế lấy mẫu tốt cũng có dao động giữa các mẫu. Nhưng thiên lệch do cơ chế chọn không đại diện có thể vẫn tồn tại khi kích thước mẫu tăng.

Thêm nhiều quan sát từ cùng một nhóm bị chọn lệch có thể chỉ làm ước lượng ổn định hơn quanh một mục tiêu khác với mục tiêu mong muốn.

## 3. Ví dụ thời gian phản hồi bị chọn hoặc bị chặn

Xét một tập giả định gồm 100 tác vụ có thời gian hoàn thành đầy đủ:

- 90 tác vụ mất 10 ms.
- 10 tác vụ mất 1000 ms.

Trung bình của toàn bộ tập là:

\[
\frac{90\cdot10+10\cdot1000}{100}=109\text{ ms}.
\]

### 3.1. Chỉ lưu những tác vụ hoàn thành trước 100 ms

Dữ liệu chỉ còn 90 giá trị bằng 10 ms, cho trung bình 10 ms.

Phép tính trung bình trên dữ liệu đã lưu đúng. Tuy nhiên, nó mô tả thời gian **của nhóm hoàn thành trước hạn**, không phải thời gian hoàn thành đầy đủ của mọi tác vụ.

Mười tác vụ chậm không chỉ là dữ liệu thiếu ngẫu nhiên: việc có xuất hiện trong nhật ký phụ thuộc chính đại lượng thời gian.

### 3.2. Ghi giá trị bị chặn tại 100 ms

Nếu hệ thống ghi:

\[
Z=\min(Y,100\text{ ms}),
\]

thì mười tác vụ chậm đều được ghi thành 100 ms. Trung bình ghi nhận là:

\[
\frac{90\cdot10+10\cdot100}{100}=19\text{ ms}.
\]

Đây là trung bình của thời gian bị chặn, không phải 109 ms của thời gian hoàn thành đầy đủ trong ví dụ.

Nếu chương trình thật sự hủy tác vụ ở 100 ms, thời gian tài nguyên đã dùng và thời gian giả định nếu tác vụ được chạy đến hết là hai đại lượng khác nhau. Cần xác định đại lượng nào tồn tại và có thể quan sát trong thiết kế, không tự coi mọi bản ghi 100 ms là một lần hoàn thành đúng ở 100 ms.

### 3.3. Thông tin cần giữ

Một thiết kế đo phù hợp có thể ghi riêng:

- Tác vụ có được khởi chạy không?
- Kết thúc do hoàn thành, lỗi hay hết hạn?
- Thời gian đã quan sát được là bao nhiêu?
- Có biết thời gian hoàn thành đầy đủ hay chỉ biết nó vượt một ngưỡng?

Giữ trạng thái giúp tránh biến một giới hạn đo thành một giá trị đầy đủ không đúng nghĩa.

## 4. Các cơ chế chọn mẫu thường gặp

| Cơ chế | Ví dụ | Nguy cơ đối với kết luận |
|---|---|---|
| Chọn theo khả năng truy cập | Chỉ đo thiết bị đang trực tuyến | Bỏ những thiết bị thường mất kết nối |
| Tự nguyện phản hồi | Chỉ dùng người trả lời khảo sát | Nhóm có động lực phản hồi có thể khác nhóm còn lại |
| Chỉ giữ đối tượng còn tồn tại | Chỉ phân tích tác vụ hoặc phiên còn hoạt động | Bỏ những trường hợp thất bại hoặc rời đi |
| Chọn theo kết quả | Chỉ lưu lần chạy thành công hoặc đủ nhanh | Làm thay đổi trực tiếp phân bố cần đo |
| Chọn đầu vào thuận tiện | Chỉ thử dữ liệu nhỏ hoặc đã tối ưu | Khó suy ra hiệu năng trên đầu vào vận hành |
| Đếm lặp một đơn vị | Hàng nghìn yêu cầu từ một số ít người | Tạo trọng số và mức phụ thuộc khác mục tiêu |

Không phải mọi dữ liệu thiếu đều có cùng cơ chế. Việc bỏ một hàng có thể vô hại dưới một thiết kế cụ thể, nhưng làm sai mục tiêu nếu khả năng thiếu liên hệ với kết quả chưa được quan sát.

Cũng không thể chỉ nhìn các hàng còn lại để luôn xác định cơ chế mất dữ liệu. Thông tin về quy trình thu thập thường quan trọng không kém bảng số cuối cùng.

## 5. Gộp nhóm có thể đảo chiều so sánh

Xét tỷ lệ thành công của hai phương án trên hai nhóm đầu vào:

| Nhóm đầu vào | Phương án A | Phương án B |
|---|---:|---:|
| Dễ | \(81/90=90\%\) | \(19/20=95\%\) |
| Khó | \(1/10=10\%\) | \(16/80=20\%\) |
| Gộp | \(82/100=82\%\) | \(35/100=35\%\) |

B có tỷ lệ cao hơn A trong từng nhóm, nhưng tỷ lệ gộp của A cao hơn B vì A được thử chủ yếu trên đầu vào dễ, còn B chủ yếu trên đầu vào khó.

Đây là một ví dụ đảo chiều khi gộp nhóm, thường được gọi là nghịch lý Simpson. Không có mâu thuẫn số học: những tỷ lệ gộp dùng các trọng số nhóm khác nhau.

Nếu mục tiêu là so sánh trên một quần thể giả định gồm 50% dễ và 50% khó, chuẩn hóa theo cùng trọng số cho:

\[
A:\quad\frac12\cdot0{,}9+\frac12\cdot0{,}1=0{,}5,
\]

\[
B:\quad\frac12\cdot0{,}95+\frac12\cdot0{,}2=0{,}575.
\]

Phân tích theo nhóm không tự chứng minh tác động nhân quả nếu việc chọn phương án còn phụ thuộc yếu tố khác. Ví dụ cho thấy phải xác định cùng một quần thể và cơ chế phân nhóm trước khi đọc tỷ lệ gộp như một so sánh công bằng.

Không phải lúc nào phân tầng cũng đúng cho mọi mục tiêu. Cần hiểu vai trò của biến nhóm và thiết kế nghiên cứu, thay vì tách theo bất kỳ biến nào sau khi đã thấy kết quả.

## 6. Giảm thiên lệch bằng thiết kế và thông tin về chọn mẫu

Những hành động có ích thường bắt đầu trước bước tính thống kê:

1. Xác định khung lấy mẫu gần đúng với quần thể mục tiêu.
2. Lấy mẫu ngẫu nhiên hoặc theo tầng khi thiết kế cho phép.
3. Ghi cả trường hợp thất bại, không phản hồi và bị chặn theo cách phân biệt được.
4. Giữ đơn vị phân tích nhất quán và nhận diện các cụm phụ thuộc.
5. So sánh thành phần mẫu với quần thể trên những đặc điểm đã biết.
6. Báo cáo nhóm nào chưa được quan sát hoặc không đủ thông tin.

Khi biết xác suất đưa từng đơn vị vào mẫu, có thể dùng trọng số để điều chỉnh một số cơ chế chọn.

Ví dụ, trong quần thể hữu hạn có \(N\) đơn vị, giá trị cố định \(y_i\), chỉ báo được chọn \(S_i\), và xác suất chọn đã biết \(\pi_i>0\), ước lượng:

\[
\widehat\mu=\frac1N\sum_{i:S_i=1}\frac{y_i}{\pi_i}
\]

có kỳ vọng theo thiết kế bằng trung bình quần thể:

\[
\mathbb E[\widehat\mu]
=\frac1N\sum_i\frac{\mathbb E[S_i]y_i}{\pi_i}
=\frac1N\sum_i y_i.
\]

Đẳng thức không yêu cầu các chỉ báo chọn độc lập. Tuy nhiên, độ dao động còn phụ thuộc thiết kế và các xác suất chọn chung.

Điều chỉnh trọng số không tạo thông tin về một nhóm có xác suất quan sát bằng 0. Nếu các xác suất chọn phải được ước lượng hoặc phụ thuộc kết quả chưa biết, cần thêm mô hình và kiểm tra. Không tự gán trọng số rồi xem sai lệch đã được giải quyết.

## 7. Nhiều kiểm định tạo nhiều cơ hội báo nhầm

Giả sử một kiểm định có xác suất bác bỏ \(H_0\) không quá \(\alpha\) khi \(H_0\) đúng. Đây là bảo đảm cho phép kiểm định đó trong thiết kế đã nêu.

Nếu thực hiện nhiều phép rồi chọn bất kỳ kết quả nào đạt ngưỡng, quy tắc toàn bộ khác với một phép đơn.

Ví dụ, có 20 kiểm định độc lập, mọi giả thuyết không đều đúng, và mỗi phép báo nhầm với xác suất chính xác 0,05. Xác suất không phép nào báo nhầm là \(0{,}95^{20}\), nên:

\[
\boxed{P(\text{ít nhất một báo nhầm})=1-0{,}95^{20}\approx0{,}6415.}
\]

Khoảng 64,15% không phải 5%. Công thức này có các giả thiết độc lập và mức báo nhầm chính xác; không thay chúng bằng những giả thiết ngầm.

### 7.1. Một “phép thử” có thể là nhiều lựa chọn phân tích

Nhiều cơ hội lựa chọn có thể xuất hiện khi:

- Thử nhiều chỉ số hiệu năng.
- So nhiều phiên bản thuật toán.
- Kiểm tra nhiều phân nhóm người dùng.
- Thử nhiều cửa sổ thời gian.
- Đổi cách loại ngoại lệ hoặc biến đổi dữ liệu.
- Xem liên tục rồi dừng khi kết quả vừa đạt ngưỡng.

Không phải mọi phân tích thăm dò đều cần bị cấm. Vấn đề là kết luận phải phản ánh quá trình tìm kiếm thực tế, thay vì chỉ báo một giá trị p cuối như thể đó là câu hỏi duy nhất đã định trước.

## 8. Kiểm soát xác suất có ít nhất một sai lầm

Gọi \(V\) là số lần bác bỏ sai những giả thuyết \(H_0\) thực sự đúng. **FWER** là:

\[
\operatorname{FWER}=P(V\ge1).
\]

Để tránh nhầm ngôn ngữ, trong phần này “báo nhầm” luôn nghĩa là bác bỏ một \(H_0\) đang đúng.

### 8.1. Bonferroni từ cận hợp

Có \(m\) kiểm định, mỗi giá trị p hợp lệ dưới giả thuyết không tương ứng. Dùng ngưỡng:

\[
\boxed{p_j\le\frac\alpha m}
\]

cho mỗi phép. Nếu \(m_0\le m\) giả thuyết không thật sự đúng, cận hợp cho:

\[
P(V\ge1)
\le\sum_{j:H_{0,j}\text{ đúng}}P\left(p_j\le\frac\alpha m\right)
\le m_0\frac\alpha m
\le\alpha.
\]

Không cần độc lập giữa các phép để có bảo đảm này. Nhưng mỗi giá trị p vẫn phải hợp lệ trong quy trình thực.

Ví dụ, với 100 phép và mục tiêu FWER không quá 0,05, ngưỡng đơn giản là \(0{,}0005\) cho từng phép.

### 8.2. Holm: một quy tắc tuần tự trên các giá trị p đã có

Sắp các giá trị p:

\[
p_{(1)}\le p_{(2)}\le\cdots\le p_{(m)}.
\]

Lần lượt so:

\[
p_{(j)}\le\frac\alpha{m-j+1}.
\]

Bác bỏ các giả thuyết theo thứ tự cho đến khi gặp bất đẳng thức không thỏa; tại đó dừng và không bác bỏ những giả thuyết còn lại.

Quy trình Holm kiểm soát FWER dưới sự phụ thuộc tùy ý khi các giá trị p thành phần hợp lệ. Nó có thể bác bỏ nhiều hơn Bonferroni đơn giản vì các ngưỡng sau tăng dần.

Ví dụ, \(m=3,\alpha=0{,}05\), các giá trị p đã sắp là:

\[
0{,}01;\ 0{,}03;\ 0{,}04.
\]

- So 0,01 với \(0{,}05/3\): đạt, bác bỏ giả thuyết đầu.
- So 0,03 với \(0{,}05/2=0{,}025\): không đạt, dừng.
- Không tiếp tục bác bỏ giả thuyết cuối chỉ vì 0,04 nhỏ hơn 0,05.

“Tuần tự” ở đây là thứ tự áp dụng ngưỡng cho một họ giá trị p, không có nghĩa tự động cho phép theo dõi dữ liệu theo thời gian rồi dừng tùy ý.

## 9. Kiểm soát tỷ lệ phát hiện sai là mục tiêu khác

Gọi:

- \(R\): tổng số giả thuyết bị bác bỏ.
- \(V\): số bác bỏ sai trong đó.

Tỷ lệ phát hiện sai thực hiện là:

\[
\operatorname{FDP}=\frac{V}{\max(R,1)}.
\]

Nếu không bác bỏ gì, tỷ lệ được định nghĩa bằng 0. **FDR** là kỳ vọng:

\[
\boxed{\operatorname{FDR}=\mathbb E\left[\frac{V}{\max(R,1)}\right].}
\]

FWER hỏi khả năng có **bất kỳ** sai lầm nào. FDR hỏi tỷ lệ sai trung bình trong những phát hiện qua các mẫu lặp lại. Đây là hai tiêu chí khác nhau.

FDR không là xác suất từng kết quả đã báo là sai, và mức FDR 5% không bảo đảm danh sách cụ thể vừa quan sát có nhiều nhất 5% kết quả sai.

### 9.1. Ý tưởng Benjamini–Hochberg

Với mức mục tiêu \(q\), sắp các giá trị p. Tìm chỉ số lớn nhất:

\[
r=\max\left\{j:p_{(j)}\le\frac{jq}{m}\right\}.
\]

Nếu không có chỉ số nào thỏa, không bác bỏ gì. Nếu có, bác bỏ những giả thuyết ứng với \(p_{(1)},\ldots,p_{(r)}\).

Quy trình Benjamini–Hochberg có bảo đảm FDR quen thuộc dưới những điều kiện phù hợp; độc lập giữa các kiểm định với giá trị p hợp lệ là một điều kiện đủ chuẩn. Một số dạng phụ thuộc dương cũng được phép, nhưng không mở rộng bảo đảm sang mọi cấu trúc phụ thuộc mà không kiểm tra định lý tương ứng.

Lựa chọn FWER hay FDR phụ thuộc câu hỏi và hậu quả của một phát hiện sai. Một nghiên cứu thăm dò nhiều ứng viên có thể có mục tiêu khác một phép xác nhận cuối cùng cho một thay đổi quan trọng.

Không chọn tiêu chí sau khi thấy phương pháp nào cho nhiều kết quả thuận lợi hơn rồi diễn giải như kế hoạch ban đầu.

## 10. Chọn kết quả nhỏ nhất và mức phóng đại của ước lượng

Giả sử nhiều phương án có cùng hiệu năng thật nhưng ước lượng bị nhiễu. Chọn phương án có kết quả mẫu tốt nhất có xu hướng chọn cả một phần nhiễu thuận lợi.

Kết quả thắng cuộc trong mẫu tìm kiếm có thể phóng đại lợi ích thật. Hiện tượng này thường được gọi là **winner's curse**, tức mức ước lượng của phương án được chọn bị đẩy lên do chính quá trình chọn.

Hai vấn đề cần được phân biệt:

- Hiệu chỉnh nhiều kiểm định nhằm kiểm soát một tiêu chí sai lầm của các quyết định.
- Đánh giá độ lớn hiệu ứng sau lựa chọn cần xét sự bất định và sai lệch do chọn phương án.

Giá trị p đã hiệu chỉnh không tự làm ước lượng hiệu ứng trở nên không chệch, cũng không tự làm mọi khoảng thông thường có bao phủ đúng sau lựa chọn.

### Tách dữ liệu phát triển và xác nhận

Một cách thiết kế là:

1. Dùng dữ liệu phát triển để khám phá, chọn mô hình và tinh chỉnh.
2. Chốt câu hỏi, chỉ số và phương pháp đánh giá.
3. Dùng dữ liệu xác nhận độc lập để đánh giá phương án đã chọn.

Nếu liên tục nhìn kết quả trên tập xác nhận rồi chỉnh phương án, tập đó dần trở thành một phần của quá trình phát triển. Tên “test” của một tệp không giữ được tính độc lập sau khi nó đã được dùng để ra nhiều quyết định.

Cần giữ ranh giới theo cách dữ liệu được sử dụng thực tế, không chỉ theo tên thư mục.

## 11. Xem dữ liệu nhiều lần và quy tắc dừng

Một kiểm định thiết kế cho cỡ mẫu cố định không tự có cùng mức sai lầm nếu tính lại sau mỗi quan sát và dừng ngay khi đạt \(p\le0{,}05\).

Quy tắc thực tế khi đó là “bác bỏ nếu từng có một lần đạt ngưỡng”. Nó là hợp của nhiều sự kiện, nên cần được phân tích như một quy trình toàn bộ.

Một số cách xử lý phù hợp tùy bài toán:

- Chốt cỡ mẫu và thời điểm phân tích trước.
- Lập kế hoạch một số lần xem với ngân sách sai lầm thích hợp.
- Dùng kiểm định hoặc khoảng có bảo đảm tuần tự phù hợp với quy tắc theo dõi.

Nếu có \(K\) lần xem cố định trước, và giá trị p ở từng thời điểm hợp lệ cho thời điểm đó, ngưỡng \(\alpha/K\) tại mỗi lần là một cách đủ qua cận hợp. Cách này không đòi hỏi các lần xem độc lập, nhưng có thể bảo thủ.

Không áp nó bằng cách lấy số lần xem đã xảy ra sau khi dừng rồi xem như số đó đã được cố định trước. Những kế hoạch thích ứng hoặc thời điểm chọn theo dữ liệu cần một bảo đảm tương ứng.

Dừng vì lý do vận hành có thể vẫn cần thiết. Khi đó, phân tích cần ghi đúng quy tắc đã thực hiện và giới hạn của kết luận, thay vì sửa lịch sử thành một thí nghiệm khác.

## 12. Khả năng thực hiện lại và kiểm chứng trên dữ liệu mới

Thuật ngữ về tái lập và lặp lại có thể được dùng khác nhau giữa các cộng đồng. Trong bài, ta phân biệt hai mục tiêu:

### 12.1. Thực hiện lại cùng phân tích

Dùng cùng dữ liệu và mã, với môi trường được mô tả đủ, để tái tạo các kết quả báo cáo trong một dung sai số phù hợp.

Cần giữ thông tin như:

- Phiên bản dữ liệu và cách tạo tập đầu vào phân tích.
- Các bước làm sạch, loại bỏ và biến đổi.
- Mã tính thống kê, kiểm định và hình ảnh.
- Cấu hình tham số, hạt giống ngẫu nhiên và số lượt mô phỏng khi có.
- Môi trường chạy, phụ thuộc và đơn vị đo quan trọng.

Một hạt giống cố định giúp lặp lại một số lựa chọn ngẫu nhiên, nhưng không tự bảo đảm mọi nền tảng, xử lý song song hoặc phép tính số thực cho kết quả từng bit giống nhau. Cần nêu mức độ tái tạo số thực sự cần thiết.

### 12.2. Kiểm chứng bằng dữ liệu độc lập mới

Thực hiện lại nghiên cứu hoặc đánh giá câu hỏi trên dữ liệu mới được thu thập theo một thiết kế phù hợp, để xem kết luận có tiếp tục được hỗ trợ không.

Mục tiêu này kiểm tra điều mà chạy lại cùng mã chưa kiểm tra được: kết quả có phụ thuộc vào một mẫu may mắn, một nhóm hẹp hoặc một điều kiện vận hành cụ thể không?

Một kết quả có thể được tái tạo hoàn toàn từ cùng dữ liệu nhưng vẫn chứa thiên lệch chọn mẫu hoặc một giả thiết sai. Khả năng chạy lại là điều kiện giúp kiểm tra, không phải chứng minh kết luận đã đúng.

Ngược lại, một nghiên cứu mới có thể cho giá trị p khác vì cỡ mẫu, độ dao động, thành phần quần thể hoặc điều kiện đo khác nhau. Không đạt cùng nhãn “có ý nghĩa” không tự chứng minh nghiên cứu trước sai hoặc có hành vi không trung thực.

## 13. Đánh giá một kết quả lặp lại bằng độ lớn và bất định

Không nên chỉ so sánh hai nhãn “đạt 0,05” và “không đạt 0,05”. Hai giá trị p bằng 0,049 và 0,051 không tạo một ranh giới đột ngột về cơ chế.

Một đánh giá có ích nên xem:

- Hiệu ứng được định nghĩa giống nhau không?
- Ước lượng có cùng hướng và độ lớn gần nhau không?
- Khoảng bất định có đủ chính xác để phân biệt những mức hiệu ứng quan trọng không?
- Quần thể, dữ liệu, cấu hình và phương pháp có những khác biệt nào?
- Nghiên cứu mới có khả năng phát hiện mức hiệu ứng hợp lý không?

Khi cần so sánh hai hiệu ứng, nên phân tích trực tiếp chênh lệch giữa chúng với mô hình phù hợp. Không suy rằng hiệu ứng khác nhau chỉ vì một bên đạt ý nghĩa còn bên kia không đạt.

Nếu nghiên cứu đầu được chọn từ rất nhiều phân tích còn nghiên cứu mới đánh giá một câu hỏi đã chốt, mức phóng đại do lựa chọn có thể là một lý do hợp lý khiến hiệu ứng mới nhỏ hơn.

Kết quả mới nên được dùng để cập nhật đánh giá tổng thể, kiểm tra cơ chế và cải thiện mô hình, thay vì chỉ phân loại một nghiên cứu là thành công hoặc thất bại theo một ngưỡng duy nhất.

## 14. Một quy trình giúp kết luận có thể kiểm tra

### Trước khi xem kết quả chính

Xác định quần thể mục tiêu, đơn vị phân tích, tham số hoặc hiệu ứng cần đo, các chỉ số chính và ngưỡng có ý nghĩa thực tế. Ghi kế hoạch lấy mẫu, quy tắc dừng và họ kiểm định cần kiểm soát.

Một kế hoạch được ghi trước giúp phân biệt phần xác nhận với phần khám phá. Nó không tự sửa một mô hình sai, và vẫn có thể cần điều chỉnh có lý do khi có sự cố; những thay đổi đó cần được lưu rõ.

### Khi thu thập và xử lý

Giữ dấu vết số lượng ở từng bước: số đối tượng đủ điều kiện, được chọn, có dữ liệu, bị loại và được phân tích. Ghi lý do loại theo quy tắc đã nêu, đồng thời giữ thông tin lỗi và hết hạn cần thiết cho mục tiêu.

Với dữ liệu nhạy cảm, khả năng kiểm tra không đồng nghĩa phải công khai mọi bản ghi. Có thể mô tả phương pháp, dùng dữ liệu tổng hợp thích hợp hoặc một cơ chế truy cập được cho phép mà vẫn giữ các giới hạn cần thiết.

### Khi phân tích

Áp dụng phương pháp phù hợp với thiết kế: phân tầng, trọng số, cụm, ghép cặp hoặc phụ thuộc theo thời gian nếu có. Xác định rõ đang kiểm soát FWER, FDR hay một tiêu chí khác.

Báo cáo các phân tích nhạy cảm có lý do, nhưng tránh chỉ giữ phương án cho kết quả thuận lợi. Một thay đổi giả thiết làm kết luận đổi mạnh là thông tin quan trọng về độ chắc chắn của kết quả.

### Khi báo cáo và bàn giao

Trình bày ước lượng hiệu ứng, đơn vị, cỡ mẫu, khoảng bất định, phương pháp kiểm định và điều chỉnh nhiều phép nếu dùng. Phân biệt kết quả đã định trước với phát hiện thăm dò.

Lưu mã và mô tả các đầu vào đủ để người khác biết con số được tạo từ đâu. Với một phát hiện quan trọng, thiết kế một bước xác nhận trên dữ liệu độc lập có thể cung cấp thông tin mà việc chạy lại cùng dữ liệu không có.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Có rất nhiều dữ liệu thì không còn thiên lệch | Cỡ mẫu lớn giảm một số dao động nhưng không tự sửa cơ chế chọn sai mục tiêu. |
| Chỉ bỏ các lần lỗi thì kết quả vẫn đại diện mọi lần chạy | Nhóm giữ lại có thể là một phân bố có điều kiện khác. |
| Tỷ lệ gộp cao hơn nghĩa tốt hơn trong mọi nhóm | Trọng số nhóm có thể khác và đảo chiều so sánh. |
| Mỗi kiểm định 5% thì nguy cơ báo nhầm toàn bộ vẫn 5% | Nhiều cơ hội bác bỏ cần một bảo đảm cho toàn bộ quy trình. |
| Bonferroni hoặc Holm cần các kiểm định độc lập | Chúng kiểm soát FWER dưới phụ thuộc tùy ý khi các giá trị p thành phần hợp lệ. |
| FDR 5% bảo đảm danh sách hiện tại có nhiều nhất 5% sai | Đó là một kỳ vọng qua các mẫu, không phải cận chắc chắn cho danh sách hiện tại. |
| Hiệu chỉnh giá trị p là sửa mọi sai lệch sau lựa chọn | Độ lớn hiệu ứng và khoảng sau lựa chọn vẫn cần được phân tích. |
| Tập dữ liệu tên test luôn là xác nhận độc lập | Cách sử dụng thực tế quyết định; xem rồi chỉnh nhiều lần làm mất vai trò giữ lại. |
| Cùng hạt giống là đủ để tái tạo mọi kết quả máy | Môi trường, dữ liệu, song song và tính số cũng có thể ảnh hưởng. |
| Chạy lại cùng mã ra cùng số là chứng minh mô hình đúng | Sai lệch và lỗi mô hình có thể được tái tạo hoàn toàn. |
| Một kết quả đạt ngưỡng, một kết quả không đạt nghĩa hai hiệu ứng khác nhau | Cần so sánh trực tiếp các hiệu ứng với độ bất định phù hợp. |

## 16. Bài tập tự kiểm tra

### Bài 1: Mục tiêu và nhóm được quan sát

Một báo cáo thời gian chỉ chứa yêu cầu hoàn thành trước thời hạn. Trung bình đó có mặc nhiên ước lượng thời gian hoàn thành của mọi yêu cầu không?

**Gợi ý đối chiếu:** Không. Nó mô tả nhóm đã hoàn thành trước hạn. Cần xác định và xử lý những trường hợp bị loại hoặc bị chặn để trả lời mục tiêu toàn bộ.

### Bài 2: Sai lầm toàn bộ

Có 10 kiểm định độc lập, mọi giả thuyết không đều đúng và mỗi phép báo nhầm đúng 5%. Viết xác suất có ít nhất một báo nhầm.

**Gợi ý đối chiếu:** \(1-0{,}95^{10}\). Không lấy 5% làm xác suất chung của mười cơ hội.

### Bài 3: Bonferroni

Muốn FWER không quá 0,01 cho 20 phép kiểm định có giá trị p hợp lệ. Ngưỡng Bonferroni mỗi phép là bao nhiêu? Có cần độc lập không?

**Gợi ý đối chiếu:** Ngưỡng \(0{,}01/20=0{,}0005\). Cận hợp không yêu cầu độc lập giữa các phép.

### Bài 4: Holm

Với \(\alpha=0{,}05\), ba giá trị p là 0,005; 0,02; 0,2. Theo Holm, bác bỏ những giả thuyết nào?

**Gợi ý đối chiếu:** Giá trị đầu nhỏ hơn \(0{,}05/3\), giá trị thứ hai nhỏ hơn \(0{,}05/2\), giá trị cuối lớn hơn 0,05. Bác bỏ hai giả thuyết đầu rồi dừng ở giả thuyết cuối.

### Bài 5: FDR và danh sách cụ thể

Một quy trình có FDR không quá 5%. Có thể từ đó bảo đảm trong mọi danh sách 20 phát hiện luôn có nhiều nhất một phát hiện sai không?

**Gợi ý đối chiếu:** Không. FDR là kỳ vọng của tỷ lệ phát hiện sai qua quy trình, không phải một bảo đảm chắc chắn cho từng danh sách.

### Bài 6: Dữ liệu giữ lại bị dùng nhiều lần

Một nhóm thử 100 cấu hình, mỗi lần nhìn điểm trên cùng tập test rồi sửa cấu hình. Lần cuối có được gọi là đánh giá độc lập của một phương án đã chốt không?

**Gợi ý đối chiếu:** Không mặc nhiên. Tập test đã cung cấp thông tin cho lựa chọn. Cần dữ liệu xác nhận mới hoặc phân tích đã tính đến toàn bộ cơ chế lựa chọn.

### Bài 7: Hai mức tái lập

Chạy lại cùng mã và dữ liệu cho đúng kết quả ban đầu. Điều đó đã chứng minh hiệu ứng sẽ xuất hiện trên một mẫu mới chưa?

**Gợi ý đối chiếu:** Chưa. Nó kiểm tra khả năng thực hiện lại cùng phân tích. Kiểm chứng trên dữ liệu độc lập là một mục tiêu khác.

### Bài 8: So sánh nghiên cứu

Nghiên cứu đầu có giá trị p bằng 0,04, nghiên cứu mới bằng 0,07. Có đủ để kết luận hai hiệu ứng khác nhau không?

**Gợi ý đối chiếu:** Không. Cần xem độ lớn, khoảng bất định, thiết kế và một phân tích trực tiếp về sự khác biệt. Hai nhãn hai phía ngưỡng không tự kiểm định chênh lệch giữa hiệu ứng.

## 17. Những điều cần nắm vững

Thiên lệch chọn mẫu là vấn đề về sự liên hệ giữa cơ chế quan sát và mục tiêu suy luận. Phép điều kiện hóa theo việc được chọn có thể thay đổi phân bố; thêm dữ liệu không tự làm mất khác biệt đó.

Kiểm định nhiều lần thay đổi cơ hội có kết quả nổi bật. FWER và FDR kiểm soát những tiêu chí khác nhau, với những giả thiết và diễn giải khác nhau. Việc chọn mô hình, chỉ số, nhóm hoặc thời điểm dừng sau khi xem dữ liệu cũng cần được tính vào quy trình.

Khả năng thực hiện lại cùng phân tích giúp kiểm tra cách tạo kết quả, còn nghiên cứu trên dữ liệu độc lập giúp đánh giá kết luận có tiếp tục được hỗ trợ không. Một quy trình tốt giữ rõ thiết kế, bước chọn, các phân tích đã thử, độ lớn hiệu ứng và sự bất định, để kết quả có thể được xem xét trên toàn bộ chuỗi lập luận thay vì chỉ một con số cuối.