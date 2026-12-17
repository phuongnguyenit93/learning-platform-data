# Individual conditional expectation để xem khác biệt giữa các mẫu

## Mục tiêu học tập

Một biểu đồ tác động trung bình có thể cho thấy một feature làm dự đoán tăng hay giảm, nhưng không nói được tác động đó có giống nhau ở mọi mẫu hay không. Individual Conditional Expectation (ICE) giải quyết câu hỏi này bằng cách vẽ một đường phản hồi riêng cho từng quan sát: thay đổi giá trị của một feature, giữ các feature còn lại của quan sát đó cố định và ghi lại đầu ra mô hình.

Sau bài học, bạn có thể:

1. Giải thích ICE curve và ý nghĩa của việc giữ các feature còn lại cố định.
2. Phân biệt ICE với Partial Dependence Plot (PDP).
3. Đọc sự khác nhau giữa các đường ICE để nhận diện tác động không đồng nhất.
4. Dùng centered ICE để so sánh hình dạng và độ dốc giữa các mẫu.
5. Chọn grid giá trị feature phù hợp và hạn chế ngoại suy ngoài vùng dữ liệu.
6. Tạo ICE cho hồi quy, xác suất phân loại và feature dạng phân loại.
7. Nhận biết tương tác feature qua các đường ICE không song song hoặc giao nhau.
8. Hiểu rủi ro khi thay đổi feature tương quan và tạo tổ hợp dữ liệu không thực tế.
9. Dùng scikit-learn hoặc hàm dự đoán bất kỳ để tính và trực quan hóa ICE.
10. Diễn giải ICE đúng phạm vi, không nhầm phản hồi của mô hình với quan hệ nhân quả.

Bài thuộc chương **Giải thích mô hình** trong module **AI_MACHINE_LEARNING**. Giải thích mô hình giúp hiểu cách mô hình phản hồi với feature và vì sao dự đoán có thể khác nhau giữa các đối tượng. ICE tập trung vào khác biệt giữa từng quan sát, bổ sung góc nhìn cá nhân mà một đường tác động trung bình có thể che khuất.

## 1. ICE trả lời câu hỏi gì?

Giả sử một mô hình dự đoán giá nhà từ diện tích, vị trí, số phòng ngủ và tuổi căn nhà. Ta muốn biết nếu diện tích thay đổi thì dự đoán của mô hình thay đổi thế nào.

Một câu trả lời trung bình có thể nói rằng tăng diện tích thường làm giá dự đoán tăng. Nhưng tác động có thể khác nhau:

- Với nhà ở trung tâm, diện tích tăng có thể làm dự đoán tăng mạnh.
- Với nhà ở khu vực xa trung tâm, mức tăng có thể nhỏ hơn.
- Với nhà đã rất lớn, mô hình có thể dự đoán mức tăng chậm lại.

ICE tạo một đường cho từng căn nhà. Khi thay diện tích trên một căn nhà, các feature khác như vị trí, số phòng và tuổi nhà được giữ nguyên. Nhờ đó ta quan sát được mô hình thay đổi đầu ra ra sao trong bối cảnh feature còn lại của chính căn nhà đó.

### 1.1. ICE là một phương pháp giải thích hậu nghiệm

ICE được tính sau khi mô hình đã huấn luyện. Phương pháp không cần biết mô hình bên trong là cây quyết định, rừng ngẫu nhiên, boosting, mạng neural hay một pipeline khác; chỉ cần gọi được hàm dự đoán.

ICE thường được xem là model-agnostic vì có thể áp dụng cho nhiều loại mô hình. Kết quả giải thích hành vi của mô hình đã huấn luyện trên các đầu vào được tạo ra, không tự động giải thích cơ chế của thế giới thực.

### 1.2. Vì sao có chữ conditional?

Trong ICE, ta thay đổi một feature và điều kiện hóa trên các giá trị feature còn lại của từng quan sát. Chữ conditional ở đây nói về việc giữ bối cảnh feature của từng mẫu cố định.

ICE không phải là ước lượng trực tiếp phân phối có điều kiện của biến mục tiêu, cũng không phải phép can thiệp nhân quả. Việc thay một feature trong đầu vào mô hình là một phép thử trên hàm dự đoán, không chứng minh điều gì sẽ xảy ra nếu ta can thiệp feature đó trong thế giới thực.

## 2. Định nghĩa toán học

Giả sử mô hình đã huấn luyện là:

\[
f(x_1,x_2,\ldots,x_p).
\]

Chọn feature cần giải thích là \(X_j\). Với quan sát thứ i, giữ tất cả feature còn lại tại giá trị quan sát đó và thay \(X_j\) bằng giá trị x:

\[
\boxed{
ICE_i(x)=
f(x_{1,i},\ldots,x_{j-1,i},x,
x_{j+1,i},\ldots,x_{p,i}).
}
\]

Trong đó:

- i là chỉ số quan sát.
- x là giá trị đang thử cho feature \(X_j\).
- Các feature khác giữ nguyên theo hàng i.
- \(ICE_i(x)\) là đầu ra mô hình cho quan sát i sau khi thay feature.

Nếu feature cần giải thích là một tập S gồm nhiều feature, có thể viết:

\[
ICE_i(x_S)=f(x_S,x_{C,i}),
\]

trong đó C là tập feature còn lại và \(x_{C,i}\) được giữ cố định ở quan sát i.

### 2.1. Từ công thức đến biểu đồ

Để vẽ ICE cho một feature:

1. Chọn một tập quan sát đại diện.
2. Tạo một grid các giá trị của feature cần giải thích.
3. Với mỗi quan sát i và mỗi giá trị x trên grid, thay feature đó bằng x.
4. Gọi mô hình để lấy dự đoán.
5. Vẽ một đường nối các điểm \((x,ICE_i(x))\) cho mỗi quan sát.

Trục ngang là giá trị feature đang thay đổi. Trục dọc là đầu ra mô hình, chẳng hạn giá dự đoán, xác suất lớp dương hoặc score.

<escape>
Mỗi đường ICE = phản hồi của mô hình trên một quan sát
             khi chỉ thay feature đang phân tích.
</escape>

## 3. ICE và Partial Dependence Plot

PDP (Partial Dependence Plot) biểu diễn tác động trung bình của feature trên tập quan sát. Với cùng một grid, PDP là trung bình các đường ICE:

\[
\boxed{
PDP(x)=\frac{1}{n}\sum_{i=1}^{n}ICE_i(x).
}
\]

Nói cách khác:

- ICE giữ lại một đường riêng cho từng quan sát.
- PDP lấy trung bình các đường ICE tại mỗi giá trị feature.

### 3.1. Ví dụ trực quan

Giả sử có ba quan sát và ICE tại ba giá trị feature:

| Giá trị feature x | ICE mẫu 1 | ICE mẫu 2 | ICE mẫu 3 | PDP |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 20 | 30 | 20 |
| 2 | 12 | 25 | 32 | 23 |
| 3 | 14 | 30 | 34 | 26 |

PDP chỉ cho thấy đầu ra trung bình tăng từ 20 lên 26. ICE cho thấy:

- Mẫu 1 tăng 2 đơn vị mỗi bước.
- Mẫu 2 tăng 5 đơn vị mỗi bước.
- Mẫu 3 tăng 2 đơn vị mỗi bước.

Nếu chỉ nhìn PDP, khác biệt về độ nhạy của mẫu 2 có thể bị che khuất.

### 3.2. Khi PDP có thể che giấu khác biệt

Giả sử một feature làm dự đoán tăng mạnh ở nhóm A nhưng giảm ở nhóm B. Khi lấy trung bình, hai tác động có thể triệt tiêu nhau và PDP gần như phẳng.

PDP phẳng không có nghĩa feature không ảnh hưởng đến bất kỳ quan sát nào. ICE có thể cho thấy các đường tăng và giảm khác nhau, làm lộ tính không đồng nhất.

### 3.3. Khi nên xem cả ICE và PDP?

Nên xem đồng thời khi:

- Muốn biết xu hướng trung bình và khác biệt cá nhân.
- Nghi ngờ có tương tác giữa feature.
- PDP có vẻ phẳng nhưng metric hoặc phân tích lỗi cho thấy feature quan trọng.
- Muốn kiểm tra một hiệu ứng trung bình có đại diện cho phần lớn quan sát hay không.

PDP tóm tắt dễ hơn khi có nhiều quan sát. ICE giàu thông tin hơn nhưng có thể rất rối nếu vẽ quá nhiều đường.

## 4. Đọc hình dạng ICE curve

### 4.1. Các đường gần song song

Nếu các đường có hình dạng gần song song, tác động của feature có thể tương đối đồng nhất trên các quan sát. Mức dự đoán ban đầu có thể khác nhau, nhưng độ thay đổi theo feature tương tự.

Điều này không chứng minh mô hình không có tương tác ở bất kỳ feature nào khác; nó chỉ cho thấy trong phạm vi quan sát và grid đang xét, phản hồi theo feature này tương đối giống nhau.

### 4.2. Đường có độ dốc khác nhau

Nếu độ dốc thay đổi giữa các đường, feature có thể tác động mạnh hơn lên một số quan sát. Đây là dấu hiệu của tính không đồng nhất và có thể liên quan đến tương tác với các feature đang được giữ cố định.

Ví dụ, tác động của diện tích nhà có thể phụ thuộc vào vị trí. Trong một mô hình có tương tác:

\[
f(x_1,x_2)=2x_1+1,5x_1x_2,
\]

độ dốc theo \(x_1\) là:

\[
\frac{\partial f}{\partial x_1}=2+1,5x_2.
\]

Vì vậy, hai căn nhà có vị trí \(x_2\) khác nhau sẽ có ICE slope khác nhau khi thay diện tích \(x_1\).

### 4.3. Đường giao nhau

Khi các đường ICE giao nhau, thứ tự dự đoán giữa một số quan sát có thể thay đổi theo giá trị feature. Đây là dấu hiệu mạnh hơn của sự khác biệt phản hồi.

Ví dụ, ở diện tích nhỏ, căn nhà A có giá dự đoán cao hơn B; ở diện tích lớn, B có thể vượt A do vị trí hoặc chất lượng xây dựng tương tác với diện tích trong mô hình.

Đường giao nhau không tự động chứng minh một tương tác có ý nghĩa nghiệp vụ. Cần kiểm tra:

- Các mẫu đó có đại diện không?
- Grid có nằm trong vùng dữ liệu quan sát không?
- Các feature tương quan có tạo ra tổ hợp phi thực tế không?
- Mô hình có học được quan hệ ổn định trên validation không?

### 4.4. Đường cong phi tuyến

ICE có thể cho thấy:

- Tác động tăng dần.
- Tác động giảm dần.
- Ngưỡng hoặc vùng bão hòa.
- Quan hệ hình chữ U hoặc chữ S.
- Những đoạn thay đổi đột ngột do cấu trúc cây.

Với mô hình cây, ICE thường có dạng bậc thang vì dự đoán thay đổi khi feature vượt qua ngưỡng chia nhánh.

### 4.5. Đường gần như phẳng

Nếu một ICE curve gần phẳng trên grid, mô hình ít thay đổi dự đoán cho quan sát đó khi thay feature trong phạm vi đang xét.

Điều này không đồng nghĩa feature hoàn toàn không quan trọng. Feature có thể quan trọng ở vùng giá trị khác, trong nhóm khác hoặc thông qua tương tác không được thể hiện bởi grid hiện tại.

## 5. Centered ICE (c-ICE)

Các ICE curve có thể bắt đầu ở mức dự đoán khác nhau. Sự khác biệt về mức ban đầu đôi khi khiến việc so sánh độ dốc và hình dạng khó khăn.

Centered ICE trừ giá trị của mỗi đường tại một điểm tham chiếu \(x_0\):

\[
\boxed{
cICE_i(x)=ICE_i(x)-ICE_i(x_0).
}
\]

Tất cả đường c-ICE bằng 0 tại \(x_0\). Trục dọc biểu diễn mức thay đổi dự đoán so với điểm tham chiếu của chính quan sát đó.

### 5.1. Chọn điểm tham chiếu

Có thể chọn:

- Trung vị feature trong tập dữ liệu.
- Một giá trị nghiệp vụ dễ diễn giải.
- Một giá trị phổ biến và nằm trong vùng dữ liệu có mật độ cao.

Không nên chọn điểm tham chiếu nằm ngoài support hoặc ở vùng có rất ít quan sát. Khi đó các đường có thể phải ngoại suy để đi qua điểm tham chiếu.

### 5.2. Cách diễn giải c-ICE

Nếu tại \(x_0\), mọi đường bằng 0:

- Đường đi lên cho biết dự đoán tăng so với mức tại \(x_0\).
- Đường đi xuống cho biết dự đoán giảm.
- Đường dốc hơn biểu thị mức thay đổi mạnh hơn theo feature.
- Các đường không song song cho thấy mức thay đổi khác nhau giữa các quan sát.

c-ICE loại bỏ khác biệt về intercept giữa các mẫu để làm rõ khác biệt về hình dạng. Nó không làm mất khác biệt về tác động; nó thay đổi mốc so sánh.

### 5.3. Centered PDP

Trung bình các đường c-ICE:

\[
\frac{1}{n}\sum_i cICE_i(x)
=PDP(x)-PDP(x_0).
\]

Đây là PDP được đặt mốc bằng 0 tại \(x_0\).

## 6. Derivative ICE và mức nhạy của dự đoán

Ngoài hình dạng đường, có thể xem tốc độ thay đổi của dự đoán theo feature.

Với feature liên tục, đạo hàm ICE:

\[
DICE_i(x)=\frac{\partial ICE_i(x)}{\partial x}.
\]

Nếu không tính được đạo hàm giải tích, dùng sai phân hữu hạn:

\[
DICE_i(x)\approx
\frac{ICE_i(x+h)-ICE_i(x-h)}{2h}.
\]

Giá trị dương nghĩa là tăng feature làm đầu ra mô hình tăng tại bối cảnh của mẫu i; giá trị âm nghĩa là đầu ra giảm.

Derivative ICE hữu ích khi:

- Muốn so sánh độ nhạy giữa các quan sát.
- ICE curve có hình dạng phức tạp.
- Muốn tóm tắt tương tác qua độ dốc.

Cần lưu ý h phải phù hợp với thang đo và độ mịn grid. Với mô hình cây có dự đoán bậc thang, đạo hàm số có thể bằng 0 ở nhiều đoạn rồi thay đổi đột ngột tại ngưỡng; không nên diễn giải như đạo hàm trơn của một hàm liên tục.

## 7. Chọn feature grid và tập quan sát

ICE cần một grid giá trị để thay feature. Grid quyết định vùng phản hồi mà biểu đồ thể hiện.

### 7.1. Dùng phân vị thay vì min-max một cách máy móc

Một lựa chọn phổ biến cho feature liên tục là dùng các phân vị 5% đến 95% của dữ liệu:

\[
G=\{Q_{0.05},Q_{0.06},\ldots,Q_{0.95}\}.
\]

Grid theo phân vị hạn chế ảnh hưởng của ngoại lệ và tập trung vào vùng có dữ liệu. Có thể chọn khoảng khác tùy mục tiêu và miền nghiệp vụ.

Không phải lúc nào 5%-95% cũng đúng. Với dữ liệu có đuôi dài, ngưỡng kỹ thuật quan trọng hoặc vùng cực trị có ý nghĩa, cần lựa chọn grid theo bối cảnh.

### 7.2. Dùng cùng grid cho mọi quan sát

Để so sánh các ICE curve, nên dùng cùng grid cho mọi mẫu. Nếu mỗi mẫu dùng một khoảng riêng, sự khác biệt giữa các đường khó đọc và không thể so sánh trực tiếp tại cùng giá trị feature.

### 7.3. Chọn một tập con quan sát

Vẽ ICE cho hàng chục nghìn mẫu có thể gây rối và tốn tài nguyên. Có thể:

- Lấy mẫu ngẫu nhiên có seed cố định.
- Lấy mẫu phân tầng theo lớp hoặc nhóm quan trọng.
- Lấy mẫu theo cluster nếu dữ liệu có nhóm phụ thuộc.
- Chọn các nhóm đại diện và hiển thị riêng.

Nếu lấy mẫu phân tầng hoặc cân bằng nhóm, cần ghi rõ. Trung bình ICE trên tập con được chọn không nhất thiết bằng PDP của toàn bộ quần thể.

### 7.4. Không chỉ chọn các mẫu dễ nhìn

Không nên chỉ chọn mẫu có đường đẹp hoặc ủng hộ giả thuyết ban đầu. Cần nêu quy tắc lấy mẫu, số quan sát và nhóm được đại diện.

## 8. ICE với feature phân loại

Với feature phân loại, không có một trục số liên tục tự nhiên. Ta thay feature bằng từng category hợp lệ và tính đầu ra.

Ví dụ với loại hợp đồng:

\[
ICE_i(\text{loại})=
f(\text{loại},x_{-j,i}).
\]

Mỗi category là một điểm trên trục ngang; không nên nối các category thành đường liên tục nếu thứ tự giữa chúng không có ý nghĩa.

### 8.1. Feature có thứ tự

Với feature ordinal như mức độ rủi ro thấp/trung bình/cao, có thể hiển thị theo thứ tự nghiệp vụ. Tuy vậy, khoảng cách giữa các mức không nhất thiết bằng nhau.

### 8.2. One-hot encoding

Nếu mô hình dùng one-hot encoding, nên thay category trên feature gốc qua pipeline để encoder tạo lại vector hợp lệ. Không nên tự bật/tắt một cột dummy riêng lẻ nếu điều đó tạo ra trạng thái không hợp lệ như hai category cùng bật hoặc tất cả đều tắt.

### 8.3. Category chưa từng xuất hiện

Không nên tạo ICE cho category mà mô hình không được huấn luyện hoặc pipeline không hỗ trợ. Với encoder có unknown category handling, đầu ra có thể chỉ phản ánh cách encoder xử lý giá trị lạ chứ không phải một phản hồi có ý nghĩa.

## 9. ICE cho bài toán phân loại

Trong phân loại, hàm đầu ra f cần được xác định rõ. Có thể chọn:

- Xác suất lớp dương trong binary classification.
- Xác suất của một lớp cụ thể trong multiclass.
- Decision score hoặc logit.
- Margin giữa hai lớp nếu đó là đại lượng phục vụ quyết định.

Với binary classification, ICE trên xác suất lớp dương:

\[
ICE_i(x)=P_{\hat f}(Y=1\mid x,X_{-j}=x_{-j,i}).
\]

### 9.1. Chọn đầu ra nhất quán

Không nên trộn xác suất của lớp 0 với xác suất lớp 1 trong cùng một biểu đồ. Trong multiclass, xác suất của các lớp có tổng bằng 1; khi xác suất một lớp tăng, xác suất các lớp còn lại phải giảm tổng cộng.

Hãy nêu rõ lớp đang giải thích và dùng cùng response function cho mọi quan sát.

### 9.2. Xác suất và decision score khác nhau

Xác suất có thể được calibration hoặc chưa calibration. Decision score thường không nằm trong [0,1]. ICE của hai đại lượng trả lời hai câu hỏi khác nhau:

- ICE xác suất: feature làm thay đổi xác suất mô hình gán cho lớp ra sao?
- ICE score: feature làm thay đổi mức độ ưu tiên hoặc margin quyết định ra sao?

Nếu so sánh mô hình, cần dùng cùng loại đầu ra hoặc diễn giải rõ sự khác nhau.

## 10. Tương tác feature và ICE

ICE hữu ích để phát hiện sự khác nhau giữa các mẫu khi thay một feature. Nếu các đường có độ dốc hoặc hình dạng khác nhau, một nguyên nhân có thể là tương tác với feature còn lại.

### 10.1. Ví dụ tương tác

Xét mô hình:

\[
f(x_1,x_2)=2x_1+1,5x_1x_2+0,8x_2^2.
\]

Khi thay \(x_1\) và giữ \(x_2\) cố định:

\[
ICE_i(x_1)=
(2+1,5x_{2,i})x_1+0,8x_{2,i}^2.
\]

Độ dốc là:

\[
\frac{\partial ICE_i}{\partial x_1}=2+1,5x_{2,i}.
\]

Nếu \(x_{2,i}=-1\), slope bằng 0,5. Nếu \(x_{2,i}=1\), slope bằng 3,5. ICE cho thấy feature \(x_1\) có tác động khác nhau theo bối cảnh \(x_2\).

### 10.2. ICE một chiều không xác định feature tương tác nào

Các đường không song song cho thấy phản hồi khác nhau, nhưng biểu đồ một chiều không tự nói được feature nào gây ra khác biệt. Có thể tô màu các đường theo một feature nghi ngờ, hoặc chia nhóm theo phân vị để xem sự khác biệt có liên hệ với feature đó không.

Việc tô màu là công cụ khám phá. Cần kiểm tra thêm bằng mô hình, phân tích tương tác hoặc dữ liệu validation.

### 10.3. Two-way ICE

Có thể thay đồng thời hai feature và tạo bề mặt dự đoán riêng cho mỗi quan sát:

\[
ICE_i(x_j,x_k)=
f(x_j,x_k,x_{-(j,k),i}).
\]

Kết quả là một surface hoặc heatmap cho từng mẫu. Two-way ICE có chi phí tính toán và độ phức tạp trực quan cao hơn; nên chỉ dùng khi có câu hỏi cụ thể về tương tác giữa hai feature.

## 11. Giới hạn do feature tương quan và vùng dữ liệu không thực tế

ICE thay đổi một feature trong khi giữ các feature còn lại cố định. Điều này rất hữu ích để cô lập phản hồi của hàm mô hình, nhưng có thể tạo ra tổ hợp feature hiếm hoặc không thể xảy ra.

Ví dụ:

- Tăng tuổi của một thiết bị nhưng giữ nguyên số giờ vận hành ở mức không thể có.
- Thay đổi diện tích căn hộ nhưng giữ nguyên số phòng và mật độ sử dụng trong một tổ hợp không thực tế.
- Thay đổi thu nhập nhưng giữ nguyên một biến được tính trực tiếp từ thu nhập.

### 11.1. Off-manifold combinations

Nếu feature tương quan mạnh, thay một feature độc lập có thể đưa điểm dữ liệu ra ngoài vùng phân phối mà mô hình đã thấy khi huấn luyện. Mô hình vẫn trả về dự đoán, nhưng phản hồi đó có thể là ngoại suy thiếu căn cứ.

Đường ICE ở vùng này phản ánh hành vi của mô hình trên tổ hợp đầu vào ít được hỗ trợ bởi dữ liệu.

### 11.2. Kiểm tra support của dữ liệu

Trước khi diễn giải:

1. Xem histogram hoặc mật độ của feature.
2. Kiểm tra tương quan và quan hệ ràng buộc với các feature khác.
3. Xác định vùng grid có đủ quan sát.
4. Kiểm tra các tổ hợp được tạo có hợp lệ về nghiệp vụ không.
5. Giới hạn grid trong vùng support phù hợp.

Có thể hiển thị rug plot hoặc histogram dưới trục ICE để người đọc biết vùng nào có nhiều dữ liệu.

### 11.3. Conditional ICE và các biến thể

Một số biến thể cố gắng xử lý tương quan bằng cách lấy các feature còn lại từ những quan sát phù hợp với giá trị feature đang xét, hoặc tính trung bình theo phân phối có điều kiện.

Những biến thể này thay đổi câu hỏi và cách lấy mẫu; chúng không còn là ICE chuẩn với mọi feature còn lại được cố định theo từng quan sát. Khi sử dụng, cần mô tả rõ quy trình tạo dữ liệu và đại lượng đang ước lượng.

### 11.4. ICE không phải hiệu ứng nhân quả

ICE mô tả:

> Nếu đưa một giá trị feature khác vào cùng các feature còn lại của một quan sát, mô hình sẽ trả về đầu ra nào?

ICE không chứng minh:

> Nếu can thiệp làm thay đổi feature đó ngoài đời thực, kết quả thực tế sẽ thay đổi bao nhiêu?

Để suy luận nhân quả cần thiết kế, giả định và phương pháp nhân quả riêng. Không dùng ICE để khẳng định tác động chính sách hoặc hiệu quả can thiệp.

## 12. Thực hành Python: tính và vẽ ICE cho hồi quy

Ví dụ tạo dữ liệu tổng hợp có tương tác giữa x1 và x2. Ta huấn luyện Random Forest, sau đó thay x1 trên một grid trong khi giữ x2 và x3 của từng mẫu cố định.

Các ví dụ ở phần 13-15 tiếp tục dùng biến model, X_train, X_test và hàm compute_ice được tạo ở phần này. Có thể chạy lần lượt các đoạn trong cùng một notebook.

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n_samples = 1500

x1 = rng.uniform(-3, 3, n_samples)
x2 = rng.uniform(-2, 2, n_samples)
x3 = rng.normal(0, 1, n_samples)

y = (
    2.0 * x1
    + 1.5 * x1 * x2
    + 0.8 * (x2 ** 2)
    + 0.5 * x3
    + rng.normal(0, 1, n_samples)
)

X = pd.DataFrame({
    "x1": x1,
    "x2": x2,
    "x3": x3,
})

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
)

model = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

# Chọn một tập con mẫu để biểu đồ không quá rối.
X_ice = X_test.sample(
    n=min(100, len(X_test)),
    random_state=42,
)

# Dùng grid chung trong vùng phân vị 5%-95% của train.
grid = np.unique(
    np.quantile(
        X_train["x1"],
        np.linspace(0.05, 0.95, 40),
    )
)


def compute_ice(
    estimator,
    X_reference,
    feature,
    feature_grid,
    predict_fn=None,
):
    if predict_fn is None:
        predict_fn = estimator.predict

    curves = np.empty(
        (len(X_reference), len(feature_grid)),
        dtype=float,
    )

    for j, value in enumerate(feature_grid):
        X_changed = X_reference.copy()
        X_changed[feature] = value
        curves[:, j] = np.asarray(
            predict_fn(X_changed)
        ).reshape(-1)

    return curves


ice = compute_ice(
    model,
    X_ice,
    feature="x1",
    feature_grid=grid,
)

pdp = ice.mean(axis=0)

fig, ax = plt.subplots(figsize=(9, 5))
for curve in ice:
    ax.plot(grid, curve, alpha=0.15, linewidth=1)

ax.plot(
    grid,
    pdp,
    color="black",
    linewidth=2.5,
    label="PDP = mean ICE",
)
ax.set_xlabel("x1")
ax.set_ylabel("Predicted target")
ax.set_title("ICE curves for x1")
ax.legend()
plt.show()
```

Mỗi đường trong biểu đồ là phản hồi của mô hình trên một hàng trong X_ice. PDP được tính bằng trung bình các đường ICE của tập con này. Vì dùng tập con, PDP trong biểu đồ là trung bình của X_ice chứ không phải nhất thiết PDP trên toàn bộ test hoặc quần thể triển khai.

## 13. Thực hành Python: centered ICE

Ta có thể đặt mốc chung tại giá trị trung vị của x1 trên train:

```python
reference_value = float(X_train["x1"].median())
reference_index = int(
    np.argmin(np.abs(grid - reference_value))
)

centered_ice = ice - ice[:, [reference_index]]
centered_pdp = centered_ice.mean(axis=0)

fig, ax = plt.subplots(figsize=(9, 5))
for curve in centered_ice:
    ax.plot(grid, curve, alpha=0.15, linewidth=1)

ax.plot(
    grid,
    centered_pdp,
    color="black",
    linewidth=2.5,
    label="Centered PDP",
)
ax.axhline(0, color="gray", linewidth=1, linestyle="--")
ax.axvline(
    grid[reference_index],
    color="gray",
    linewidth=1,
    linestyle=":",
)
ax.set_xlabel("x1")
ax.set_ylabel("Change in prediction from reference")
ax.set_title("Centered ICE curves for x1")
ax.legend()
plt.show()
```

Các đường c-ICE đều bằng 0 tại grid point gần trung vị x1. Đường đi lên hoặc đi xuống thể hiện mức thay đổi dự đoán so với mốc của chính mẫu đó. Nếu các đường có độ dốc khác nhau, tác động của x1 không đồng nhất giữa các quan sát.

## 14. Thực hành Python: ICE xác suất phân loại

Với classifier, chỉ cần thay hàm dự đoán để trả xác suất của lớp cần giải thích. Ví dụ sau dùng xác suất lớp dương:

```python
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

X_cls, y_cls = make_classification(
    n_samples=1200,
    n_features=8,
    n_informative=5,
    n_redundant=2,
    weights=[0.75, 0.25],
    random_state=42,
)

feature_names = [f"feature_{j}" for j in range(X_cls.shape[1])]
X_cls = pd.DataFrame(X_cls, columns=feature_names)

Xc_train, Xc_test, yc_train, yc_test = train_test_split(
    X_cls,
    y_cls,
    test_size=0.25,
    stratify=y_cls,
    random_state=42,
)

classifier = RandomForestClassifier(
    n_estimators=250,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1,
)
classifier.fit(Xc_train, yc_train)

Xc_ice = Xc_test.sample(
    n=min(100, len(Xc_test)),
    random_state=42,
)
class_feature = "feature_0"
class_grid = np.unique(
    np.quantile(
        Xc_train[class_feature],
        np.linspace(0.05, 0.95, 35),
    )
)

def positive_probability(X_batch):
    return classifier.predict_proba(X_batch)[:, 1]

class_ice = compute_ice(
    classifier,
    Xc_ice,
    feature=class_feature,
    feature_grid=class_grid,
    predict_fn=positive_probability,
)

fig, ax = plt.subplots(figsize=(9, 5))
for curve in class_ice:
    ax.plot(class_grid, curve, alpha=0.15, linewidth=1)

ax.plot(
    class_grid,
    class_ice.mean(axis=0),
    color="black",
    linewidth=2.5,
    label="Mean probability response",
)
ax.set_xlabel(class_feature)
ax.set_ylabel("Predicted probability for class 1")
ax.set_ylim(0, 1)
ax.set_title("ICE curves for positive-class probability")
ax.legend()
plt.show()
```

Trong ví dụ, mỗi đường thể hiện xác suất lớp 1 của một mẫu khi thay feature_0. Với bài toán nhiều lớp, thay hàm positive_probability bằng hàm trả xác suất của lớp cần giải thích và nêu rõ lớp đó. Không so sánh trực tiếp các ICE curve nếu chúng dùng đầu ra khác nhau.

## 15. Dùng scikit-learn PartialDependenceDisplay

scikit-learn có sẵn công cụ vẽ PDP và ICE qua PartialDependenceDisplay. Tham số kind có thể là:

- average: chỉ vẽ PDP.
- individual: chỉ vẽ ICE.
- both: vẽ cả ICE và PDP.

Ví dụ:

```python
import matplotlib.pyplot as plt
from sklearn.inspection import PartialDependenceDisplay

PartialDependenceDisplay.from_estimator(
    model,
    X_test,
    features=["x1"],
    kind="both",
    grid_resolution=40,
    percentiles=(0.05, 0.95),
    subsample=min(100, len(X_test)),
    random_state=42,
)

plt.show()
```

API và các tham số hiển thị có thể thay đổi theo phiên bản scikit-learn. Với pipeline, truyền dữ liệu ở dạng đầu vào mà pipeline mong đợi và dùng tên feature tương ứng. Nếu cần một cách tính độc lập với API plotting, có thể dùng hàm compute_ice ở phần trước.

## 16. Cách báo cáo một phân tích ICE

Một báo cáo ICE có thể gồm:

1. Mô hình và phiên bản được giải thích.
2. Feature được thay đổi và đơn vị đo.
3. Đầu ra được vẽ: dự đoán, xác suất lớp nào hay decision score.
4. Grid và khoảng giá trị, ví dụ phân vị 5%-95%.
5. Số quan sát được lấy để vẽ và quy tắc lấy mẫu.
6. Điểm tham chiếu nếu dùng centered ICE.
7. Quan sát về độ dốc, hình dạng, đường giao nhau và nhóm khác biệt.
8. Mức độ hỗ trợ dữ liệu trên grid và rủi ro feature tương quan.
9. Giới hạn diễn giải, đặc biệt là không suy ra nhân quả.

Ví dụ:

> ICE của feature diện tích cho thấy phần lớn dự đoán giá tăng khi diện tích tăng. Tuy nhiên, độ dốc khác nhau giữa các căn nhà; các đường được tô theo vị trí cho thấy nhóm ở trung tâm có mức tăng dự đoán mạnh hơn. Kết quả mô tả phản hồi của mô hình trên grid phân vị 5%-95%, giữ các feature còn lại cố định theo từng căn nhà. Đây không phải ước lượng tác động nhân quả của việc mở rộng diện tích.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xem PDP | Che giấu khác biệt giữa các mẫu | Xem thêm ICE |
| Vẽ quá nhiều đường | Biểu đồ rối, khó đọc | Lấy mẫu đại diện, dùng alpha thấp hoặc chia nhóm |
| Dùng grid ngoài support | Mô hình ngoại suy trên tổ hợp ít thực tế | Dùng phân vị và kiểm tra mật độ dữ liệu |
| Mỗi mẫu dùng grid riêng | Không so sánh được đường tại cùng giá trị | Dùng grid chung |
| Nối category không có thứ tự | Gợi ý khoảng cách giả giữa category | Dùng điểm/cột và giữ thứ tự hợp lệ |
| Thay từng cột one-hot riêng | Tạo trạng thái mã hóa không hợp lệ | Thay feature gốc qua pipeline |
| Nhầm ICE là quan hệ nhân quả | Kết luận sai về can thiệp ngoài đời | Diễn giải là phản hồi của hàm mô hình |
| Bỏ qua feature tương quan | Tạo tổ hợp off-manifold | Kiểm tra support và quan hệ ràng buộc |
| Xem đường giao nhau là bằng chứng tương tác chắc chắn | Kết luận quá mức | Kiểm tra feature nghi ngờ và xác nhận thêm |
| So sánh xác suất chưa calibration | Hiểu sai độ tin cậy | Đánh giá calibration trên validation |
| Không nêu lớp đầu ra trong classification | Không rõ ICE biểu diễn xác suất nào | Ghi rõ class hoặc response function |
| Xem độ phân tán ICE là confidence interval | Nhầm dị biệt giữa mẫu với bất định ước lượng | Phân biệt heterogeneity và uncertainty |
| Chọn mẫu chỉ để minh họa kết quả mong muốn | Thiên kiến xác nhận | Nêu quy tắc lấy mẫu và xem cả nhóm bất lợi |
| Cập nhật mô hình sau khi xem ICE trên test rồi dùng lại test | Selection bias | Phân tích khám phá trên validation; giữ test độc lập |

## 18. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính ICE và PDP

Một mô hình có ba quan sát. Khi thay feature x từ 1 sang 2, dự đoán của mô hình như sau:

| Quan sát | ICE(1) | ICE(2) |
| --- | ---: | ---: |
| 1 | 10 | 12 |
| 2 | 20 | 25 |
| 3 | 30 | 32 |

1. Tính PDP tại x=1 và x=2.
2. Tính mức thay đổi dự đoán của từng quan sát.
3. Quan sát nào nhạy nhất với x?

### Bài 2 — Centered ICE

Ba ICE curve tại điểm tham chiếu x0 có giá trị lần lượt là 10, 20 và 30. Tại một giá trị x khác, chúng có giá trị 14, 27 và 34.

1. Tính c-ICE cho từng quan sát tại x.
2. Tính centered PDP tại x.
3. Vì sao c-ICE giúp so sánh hình dạng tốt hơn ICE gốc?

### Bài 3 — Nhận diện tương tác

Một mô hình có:

\[
f(x_1,x_2)=2x_1+1,5x_1x_2+0,8x_2^2.
\]

1. Viết ICE theo x1 cho quan sát i khi giữ x2 tại \(x_{2,i}\).
2. Tính slope khi \(x_{2,i}=-1\).
3. Tính slope khi \(x_{2,i}=1\).
4. Giải thích vì sao các ICE curve không song song.

### Bài 4 — Grid và feature tương quan

Một mô hình dự đoán chi phí vận hành từ tuổi máy, số giờ hoạt động và số lần bảo trì. Bạn muốn vẽ ICE theo tuổi máy.

1. Vì sao thay tuổi máy trong khi giữ số giờ hoạt động cố định có thể tạo tổ hợp ít thực tế?
2. Nên chọn grid thế nào?
3. Cần kiểm tra dữ liệu gì trước khi diễn giải?

### Bài 5 — ICE cho phân loại

Một mô hình dự đoán xác suất khách hàng rời bỏ dịch vụ. ICE của feature số tháng sử dụng được vẽ theo xác suất churn.

1. Trục dọc cần biểu diễn đầu ra nào?
2. Nếu dùng score thay xác suất, cách diễn giải thay đổi ra sao?
3. Vì sao cần kiểm tra calibration nếu diễn giải xác suất?

### Bài 6 — Đọc một biểu đồ ICE

Một biểu đồ có 100 đường ICE:

- 60 đường tăng nhẹ.
- 25 đường gần như phẳng.
- 15 đường giảm.
- Các đường giảm chủ yếu thuộc nhóm khách hàng doanh nghiệp.

Hãy nêu:

1. Điều gì có thể kết luận về tính không đồng nhất?
2. Giả thuyết tương tác nào có thể được đặt ra?
3. Những kiểm tra nào cần làm trước khi kết luận nhóm doanh nghiệp có phản hồi khác?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** PDP(1)=(10+20+30)/3=20. PDP(2)=(12+25+32)/3=23. Mức thay đổi lần lượt là 2, 5 và 2; quan sát 2 nhạy nhất.

**Bài 2.** c-ICE lần lượt là 14−10=4, 27−20=7 và 34−30=4. Centered PDP=(4+7+4)/3=5. c-ICE đưa mọi đường về cùng mốc 0 nên khác biệt về mức dự đoán ban đầu không che khuất độ dốc và hình dạng.

**Bài 3.** ICE theo x1 là \(ICE_i(x_1)=(2+1,5x_{2,i})x_1+0,8x_{2,i}^2\). Khi x2=-1, slope=0,5. Khi x2=1, slope=3,5. Độ dốc phụ thuộc x2 nên các đường khác nhau; đây là biểu hiện của tương tác trong hàm mô hình.

**Bài 4.** Tuổi máy và số giờ hoạt động thường liên hệ; giữ số giờ cố định trong khi thay tuổi có thể tạo tổ hợp không phổ biến. Chọn grid trong vùng phân vị hoặc support thực tế, kiểm tra phân phối chung, tương quan, ràng buộc kỹ thuật và mật độ dữ liệu.

**Bài 5.** Trục dọc nên là xác suất churn, tức xác suất lớp dương. Nếu dùng decision score, đường biểu diễn mức thay đổi score chứ không phải xác suất. Calibration cần thiết nếu muốn diễn giải xác suất như tần suất rủi ro có ý nghĩa.

**Bài 6.** Các đường cho thấy phản hồi không đồng nhất: phần lớn tăng, một nhóm phẳng và một nhóm giảm. Có thể đặt giả thuyết loại khách hàng tương tác với feature đang thay đổi. Cần kiểm tra số lượng nhóm doanh nghiệp, phân phối feature, support trên grid, feature tương quan, cách lấy mẫu và lặp lại trên validation hoặc dữ liệu độc lập.

</details>

## Tổng kết

- ICE vẽ phản hồi riêng của mô hình cho từng quan sát khi thay một feature và giữ các feature còn lại cố định.
- PDP là trung bình các đường ICE; trung bình có thể che khuất tác động trái chiều hoặc khác biệt lớn giữa các mẫu.
- Đường ICE không song song, khác độ dốc hoặc giao nhau cho thấy phản hồi không đồng nhất và có thể gợi ý tương tác.
- Centered ICE trừ đầu ra tại một điểm tham chiếu để so sánh hình dạng và mức thay đổi giữa các quan sát.
- Grid nên nằm trong vùng dữ liệu có hỗ trợ; feature phân loại cần được thay bằng category hợp lệ.
- ICE có thể tạo tổ hợp off-manifold khi feature tương quan mạnh; cần kiểm tra support và ràng buộc nghiệp vụ.
- ICE mô tả phản hồi của mô hình, không chứng minh quan hệ nhân quả.
- Với phân loại, phải nêu rõ xác suất lớp hoặc score đang được giải thích.
- Độ phân tán giữa các ICE curve phản ánh khác biệt giữa các quan sát, không tự động là confidence interval.
- Mọi giả thuyết rút ra từ ICE cần được kiểm tra thêm trên validation hoặc dữ liệu độc lập.

ICE giúp nhìn thấy điều mà một đường trung bình không thể hiện: cùng một thay đổi đầu vào có thể làm mô hình phản hồi rất khác nhau giữa các quan sát. Khi đọc đúng phạm vi, kiểm tra vùng hỗ trợ dữ liệu và kết hợp với PDP cùng phân tích nhóm, ICE trở thành công cụ hữu ích để khám phá tính không đồng nhất và tương tác trong mô hình.
