# Phân tích trực tuyến

## Tỉ số cạnh tranh và hằng số cộng trong phát biểu bảo đảm

Thuật toán trực tuyến (online algorithm) phải đưa ra quyết định khi dữ liệu đến từng phần, trong khi chưa biết toàn bộ đầu vào tương lai. Để đánh giá chất lượng quyết định, ta so sánh chi phí của thuật toán trực tuyến với chi phí của thuật toán tối ưu ngoại tuyến (offline optimum), vốn biết trước toàn bộ chuỗi yêu cầu.

Với bài toán tối thiểu hóa, gọi \(\operatorname{ALG}(\sigma)\) là chi phí thuật toán trực tuyến trên chuỗi yêu cầu \(\sigma\), và \(\operatorname{OPT}(\sigma)\) là chi phí nhỏ nhất mà một thuật toán ngoại tuyến có thể đạt trên chính chuỗi đó. Một bảo đảm cạnh tranh có dạng:

\[
\boxed{
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

với mọi chuỗi \(\sigma\), trong đó \(c\ge1\) là hệ số cạnh tranh và \(\beta\ge0\) là hằng số cộng, không phụ thuộc độ dài hay nội dung của chuỗi đầu vào.

Hệ số c cho biết chi phí của thuật toán tăng tối đa bao nhiêu lần so với tối ưu khi quy mô bài toán lớn. Hằng số cộng \(\beta\) cho phép bảo đảm vẫn đúng khi có chi phí khởi động, trạng thái ban đầu hoặc một số trường hợp đầu vào nhỏ mà tỉ số thuần túy không mô tả tốt. Nếu \(\beta\) tăng theo độ dài đầu vào, nó không còn là hằng số cộng trong bảo đảm này.

Ví dụ, phát biểu:

\[
\operatorname{ALG}(\sigma)
\le 3\operatorname{OPT}(\sigma)+8
\]

nói rằng trên mọi chuỗi yêu cầu, chi phí trực tuyến không vượt quá ba lần chi phí tối ưu cộng thêm tám đơn vị cố định. Khi \(\operatorname{OPT}\) lớn, phần tám đơn vị trở nên ít quan trọng; với đầu vào nhỏ, nó có thể ảnh hưởng đáng kể.

Bài học thuộc chương **Phân tích trực tuyến** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Tỉ số cạnh tranh bổ sung một cách đánh giá theo chuỗi yêu cầu và thông tin mà thuật toán được phép biết tại thời điểm ra quyết định.

Sau bài học, người học có thể:

- Phân biệt thuật toán trực tuyến và ngoại tuyến.
- Định nghĩa chi phí \(\operatorname{ALG}\) và tối ưu ngoại tuyến \(\operatorname{OPT}\).
- Viết bảo đảm cạnh tranh cho bài toán tối thiểu hóa.
- Phân biệt tỉ số cạnh tranh nghiêm ngặt với bảo đảm có hằng số cộng.
- Giải thích vai trò của hệ số c và hằng số \(\beta\).
- Kiểm tra liệu \(\beta\) có thực sự độc lập với chuỗi đầu vào hay không.
- Phân tích trường hợp \(\operatorname{OPT}=0\) hoặc rất nhỏ.
- Diễn giải ý nghĩa tiệm cận của bất đẳng thức cạnh tranh.
- Viết bảo đảm cho bài toán tối đa hóa theo một quy ước nhất quán.
- Dùng ví dụ thuê hay mua (ski rental) để tính tỉ số cạnh tranh.
- Hiểu cách đối thủ chọn chuỗi yêu cầu trong phân tích xấu nhất.
- Phân biệt bảo đảm xác định với bảo đảm kỳ vọng của thuật toán ngẫu nhiên.
- Trình bày một định lý cạnh tranh với đầy đủ lượng từ và giả định.

## 1. Bối cảnh của phân tích trực tuyến

Trong bài toán ngoại tuyến, thuật toán nhận toàn bộ đầu vào trước khi quyết định. Nó có thể dùng thông tin về các yêu cầu tương lai để chọn chiến lược tốt nhất.

Trong bài toán trực tuyến, đầu vào xuất hiện theo thời gian. Sau khi nhận một yêu cầu, thuật toán phải xử lý hoặc quyết định ngay; quyết định đó có thể không thể đảo ngược. Thuật toán không biết yêu cầu tiếp theo là gì.

Ví dụ:

- Hệ điều hành phải cấp phát tài nguyên khi tiến trình mới đến.
- Bộ định tuyến phải chọn đường truyền khi gói tin xuất hiện.
- Bộ nhớ đệm phải quyết định trang nào cần loại bỏ khi có yêu cầu mới.
- Dịch vụ đám mây phải quyết định thuê thêm máy khi tải tăng.
- Hệ thống cho thuê thiết bị phải chọn tiếp tục thuê hay mua.
- Bộ lập lịch phải chọn công việc tiếp theo khi các công việc đến dần.

Trong các tình huống này, thuật toán không thể chờ đến khi thấy toàn bộ tương lai rồi mới hành động. Cần đánh giá chất lượng của quyết định trong điều kiện thiếu thông tin.

### 1.1. Chuỗi yêu cầu

Ký hiệu:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

là chuỗi gồm n yêu cầu. Thuật toán nhận \(r_1\), đưa ra hành động, sau đó mới nhận \(r_2\), và tiếp tục như vậy.

Trạng thái sau yêu cầu thứ i có thể phụ thuộc vào:

- Trạng thái ban đầu.
- Các yêu cầu \(r_1,\ldots,r_i\) đã nhìn thấy.
- Các quyết định trước đó.
- Ngẫu nhiên nội bộ nếu thuật toán có dùng ngẫu nhiên.

Thuật toán không được dùng trực tiếp \(r_{i+1},\ldots,r_n\) khi quyết định ở thời điểm i.

### 1.2. Thuật toán ngoại tuyến tối ưu

\(\operatorname{OPT}(\sigma)\) là chi phí nhỏ nhất mà một thuật toán ngoại tuyến hợp lệ có thể đạt khi biết toàn bộ chuỗi \(\sigma\) từ đầu.

OPT là chuẩn so sánh, không nhất thiết là một thuật toán có thể triển khai trực tuyến. Nó có thể chọn quyết định đầu tiên dựa trên việc biết các yêu cầu cuối cùng.

Để so sánh công bằng:

- ALG và OPT xử lý cùng một chuỗi yêu cầu.
- Cả hai tuân theo cùng quy tắc hợp lệ của bài toán.
- Cùng tính các khoản chi phí được quy định.
- Dùng cùng giả định về trạng thái ban đầu, tài nguyên và mô hình chi phí.

Nếu hai thuật toán dùng trạng thái ban đầu khác nhau hoặc tính chi phí khác nhau, tỉ số cạnh tranh có thể không còn ý nghĩa.

### 1.3. Vì sao không chỉ đo thời gian trung bình?

Một thuật toán trực tuyến có thể hoạt động rất tốt trên chuỗi yêu cầu thường gặp nhưng rất kém trên một chuỗi được sắp xếp bất lợi. Phân tích cạnh tranh thường xét chuỗi xấu nhất để đưa ra bảo đảm không phụ thuộc vào dự đoán về tương lai.

Cách đánh giá này hữu ích khi:

- Không có phân phối xác suất đáng tin cậy cho yêu cầu.
- Hệ thống phải có bảo đảm trong tình huống bất lợi.
- Một quyết định sai có chi phí cao.
- Muốn so sánh thuật toán mà không cần giả định đầu vào trung bình.

## 2. Chi phí ALG và OPT trong bài toán tối thiểu hóa

Trước hết xét bài toán tối thiểu hóa chi phí, chẳng hạn tổng chi phí phục vụ yêu cầu, số lần nạp dữ liệu hoặc tổng thời gian thuê tài nguyên.

Với một chuỗi \(\sigma\), định nghĩa:

\[
\operatorname{ALG}(\sigma)
\]

là tổng chi phí thuật toán trực tuyến phải trả, và:

\[
\operatorname{OPT}(\sigma)
\]

là tổng chi phí của lời giải ngoại tuyến tối ưu.

Cả hai đều là hàm của cùng một chuỗi yêu cầu.

### 2.1. Tỉ số trên một chuỗi

Nếu \(\operatorname{OPT}(\sigma)>0\), tỉ số chi phí trên chuỗi đó là:

\[
R(\sigma)=
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\]

- \(R(\sigma)=1\): thuật toán trực tuyến đạt chi phí bằng tối ưu.
- \(R(\sigma)=2\): chi phí trực tuyến gấp đôi tối ưu.
- \(R(\sigma)<1\): thường cho thấy mô hình chi phí hoặc tập hành động của hai bên chưa được định nghĩa nhất quán, vì OPT là tối ưu trong cùng tập lời giải.

Tỉ số này thay đổi theo chuỗi đầu vào. Một chuỗi dễ có thể cho tỉ số gần 1, trong khi chuỗi bất lợi có thể tạo tỉ số lớn.

### 2.2. Tỉ số cạnh tranh nghiêm ngặt

Tỉ số cạnh tranh nghiêm ngặt của một thuật toán xác định thường được định nghĩa:

\[
\boxed{
c_{\mathrm{strict}}=
\sup_{\sigma:\operatorname{OPT}(\sigma)>0}
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
}
\]

Nó là tỉ số xấu nhất trên tất cả chuỗi đầu vào hợp lệ có OPT dương.

Nếu \(c_{\mathrm{strict}}\le c\), ta có:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

cho mọi chuỗi có OPT dương.

Đây là bảo đảm thuần nhân: không có khoản cộng cố định.

### 2.3. Vấn đề khi OPT bằng 0

Nếu \(\operatorname{OPT}(\sigma)=0\), tỉ số ALG/OPT không xác định. Ngay cả khi OPT rất nhỏ, một chi phí khởi động cố định cũng có thể làm tỉ số rất lớn.

Ví dụ, giả sử:

\[
\operatorname{OPT}(\sigma)=1,\qquad
\operatorname{ALG}(\sigma)=6
\]

thì tỉ số bằng 6. Nếu thuật toán có thêm chi phí khởi động 5 đơn vị và đầu vào chỉ tạo ra chi phí tối ưu 1 đơn vị, phần khởi động chi phối kết quả.

Hằng số cộng giúp mô tả bảo đảm trên cả các trường hợp có OPT nhỏ, miễn là chi phí dư được chặn bởi một hằng số độc lập với đầu vào.

## 3. Bảo đảm cạnh tranh có hằng số cộng

Một thuật toán được gọi là c-cạnh tranh với hằng số cộng \(\beta\) cho bài toán tối thiểu hóa nếu:

\[
\boxed{
\forall\sigma,\quad
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

Trong đó:

- \(c\ge1\) là hệ số cạnh tranh.
- \(\beta\ge0\) là hằng số cộng.
- \(\beta\) không phụ thuộc vào độ dài chuỗi, giá trị yêu cầu hay nội dung đầu vào.
- Bất đẳng thức phải đúng với mọi chuỗi hợp lệ, kể cả chuỗi ngắn.

Cách viết này đôi khi được gọi là bảo đảm cạnh tranh tiệm cận (asymptotic competitive guarantee).

### 3.1. Ý nghĩa của hệ số c

c kiểm soát phần chi phí tăng theo OPT. Khi OPT lớn, thành phần \(c\operatorname{OPT}\) là thành phần chi phối.

Nếu hai thuật toán có bảo đảm:

\[
\operatorname{ALG}_A\le2\operatorname{OPT}+100
\]

và:

\[
\operatorname{ALG}_B\le3\operatorname{OPT}+1
\]

thì thuật toán A có hệ số nhân tốt hơn, nhưng khoản cộng lớn hơn. Với đầu vào nhỏ, B có thể có cận chặt hơn; với đầu vào lớn, hệ số 2 của A có lợi hơn.

Không thể chỉ nhìn một trong hai hằng số mà kết luận thuật toán nào luôn tốt hơn.

### 3.2. Ý nghĩa của hằng số cộng beta

\(\beta\) có thể hấp thụ những khoản chi phí cố định như:

- Khởi tạo cấu trúc dữ liệu.
- Nạp trạng thái ban đầu.
- Một số thao tác bắt buộc ở đầu phiên.
- Chi phí thiết lập kết nối.
- Chênh lệch do một số yêu cầu đầu tiên.
- Sai khác cố định giữa cách tính chi phí của thuật toán và cận tối ưu.

Đây là những ví dụ về nguồn gốc có thể có của \(\beta\), không phải lý do để tùy ý chọn một số đủ lớn. Trong chứng minh, phải chỉ ra rằng phần chi phí chưa được chặn bởi \(c\operatorname{OPT}\) thực sự không vượt quá một hằng số cố định.

### 3.3. Beta phải độc lập với chuỗi đầu vào

Một phát biểu như:

\[
\operatorname{ALG}(\sigma)
\le
2\operatorname{OPT}(\sigma)+n
\]

không phải bảo đảm có hằng số cộng nếu n là độ dài chuỗi. n thay đổi theo đầu vào nên phần cộng không cố định.

Tương tự, các biểu thức \(\log n\), \(\sqrt n\) hoặc \(n/100\) không phải hằng số cộng khi n là kích thước đầu vào.

Ngược lại, một số \(\beta=12\) cố định có thể phụ thuộc vào thuật toán hoặc tham số hệ thống đã cố định trước, miễn là nó không thay đổi theo chuỗi \(\sigma\).

### 3.4. Bất đẳng thức phải đúng với mọi chuỗi

Không đủ để chứng minh:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

chỉ cho chuỗi dài hoặc chuỗi trung bình. Bảo đảm với beta phải đúng cho mọi chuỗi hợp lệ, bao gồm cả chuỗi rỗng nếu mô hình cho phép, chuỗi một yêu cầu và các chuỗi có OPT bằng 0.

Nếu chứng minh chỉ đúng từ một ngưỡng độ dài \(n_0\), ta cần kiểm tra hữu hạn các trường hợp nhỏ hơn và chọn một beta đủ lớn để bao phủ chúng, nếu chi phí trong các trường hợp đó có cận hữu hạn.

## 4. Strict competitive ratio và asymptotic competitive ratio

Hai cách phát biểu thường gặp khác nhau ở việc có cho phép hằng số cộng hay không.

### 4.1. Strict competitive ratio

Bảo đảm nghiêm ngặt có dạng:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

với mọi chuỗi \(\sigma\) trong miền xét. Nó không có khoản cộng để hấp thụ chi phí cố định.

Một thuật toán có thể không đạt cận nghiêm ngặt tốt vì một khoản khởi tạo nhỏ, dù với chuỗi dài khoản đó không đáng kể.

### 4.2. Asymptotic competitive ratio

Bảo đảm tiệm cận cho phép:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

với một \(\beta\) hữu hạn và cố định. Hệ số c được gọi là hệ số cạnh tranh tiệm cận.

Hệ số cạnh tranh tiệm cận là infimum của các giá trị c sao cho tồn tại beta hữu hạn thỏa bất đẳng thức trên cho mọi chuỗi; infimum này không nhất thiết phải đạt được bởi một c cụ thể.

### 4.3. Quan hệ giữa hai bảo đảm

Nếu một thuật toán thỏa bảo đảm nghiêm ngặt với hệ số c, nó cũng thỏa bảo đảm có hằng số cộng với cùng c và \(\beta=0\).

Chiều ngược lại không luôn đúng: một thuật toán có thể cần beta dương để xử lý các trường hợp nhỏ hoặc chi phí khởi tạo.

Do đó, tập thuật toán thỏa bảo đảm nghiêm ngặt với một c cụ thể thường là tập con của những thuật toán thỏa bảo đảm có beta không âm với cùng c.

### 4.4. Cách nhìn qua tỉ số khi OPT tăng

Từ:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

với \(\operatorname{OPT}(\sigma)>0\), chia hai vế cho OPT:

\[
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\le
c+\frac{\beta}{\operatorname{OPT}(\sigma)}
\]

Nếu OPT tăng không giới hạn, thành phần:

\[
\frac{\beta}{\operatorname{OPT}(\sigma)}
\to0
\]

Vì vậy, tỉ số tiến gần cận c khi chi phí tối ưu lớn. Đây là trực giác của từ “tiệm cận”.

Tuy nhiên, nếu OPT luôn nhỏ hoặc bằng 0, không thể bỏ qua beta. Bảo đảm gốc vẫn là bất đẳng thức có beta, không phải tỉ số thuần.

## 5. Ví dụ diễn giải một bảo đảm có hằng số cộng

Giả sử một hệ thống trực tuyến có chi phí phục vụ yêu cầu và một khoản khởi động cố định. Ta chứng minh được:

\[
\operatorname{ALG}(\sigma)
\le2\operatorname{OPT}(\sigma)+7
\]

cho mọi chuỗi yêu cầu.

### 5.1. Chuỗi có OPT lớn

Nếu \(\operatorname{OPT}(\sigma)=1000\), thì:

\[
\operatorname{ALG}(\sigma)\le2007
\]

Tỉ số bị chặn bởi:

\[
2007/1000=2,007
\]

Khoản cộng 7 chỉ làm tỉ số tăng 0,007.

Nếu OPT bằng 1.000.000:

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le2+\frac7{1.000.000}
\]

Tỉ số gần 2 hơn nhiều.

### 5.2. Chuỗi có OPT nhỏ

Nếu \(\operatorname{OPT}(\sigma)=2\), bảo đảm chỉ cho:

\[
\operatorname{ALG}(\sigma)\le11
\]

Tỉ số cận trên là 5,5. Không thể nói chi phí trên chuỗi nhỏ này chỉ gấp đôi OPT.

Đây không phải mâu thuẫn. Bảo đảm đang kiểm soát phần chi phí tăng theo OPT bằng hệ số 2, đồng thời cho phép tối đa 7 đơn vị chi phí cố định.

### 5.3. Chuỗi có OPT bằng 0

Nếu \(\operatorname{OPT}(\sigma)=0\), ta có:

\[
\operatorname{ALG}(\sigma)\le7
\]

Bất đẳng thức vẫn có nghĩa, trong khi tỉ số ALG/OPT không xác định.

Ví dụ này minh họa tại sao hằng số cộng hữu ích khi miền đầu vào có thể chứa các chuỗi mà chi phí tối ưu rất nhỏ.

## 6. Ví dụ kinh điển: bài toán thuê hay mua

Bài toán thuê hay mua (ski rental) minh họa cách xây dựng tỉ số cạnh tranh cho một thuật toán trực tuyến.

Một người cần dùng thiết bị trong một số ngày chưa biết trước:

- Thuê thiết bị tốn 1 đơn vị mỗi ngày.
- Mua thiết bị tốn B đơn vị một lần.
- Khi đã mua, các ngày sau không phải trả tiền thuê.
- Người dùng không biết trước ngày cuối cùng của mùa sử dụng.

Ta giả sử B là số nguyên dương và người dùng cần thiết bị liên tục từ ngày đầu đến ngày T.

### 6.1. Thuật toán trực tuyến

Một chiến lược đơn giản:

1. Thuê thiết bị trong B ngày đầu.
2. Nếu cần dùng tiếp sang ngày B+1, mua thiết bị vào ngày đó.
3. Dùng thiết bị đã mua cho các ngày còn lại.

Thuật toán không cần biết trước T. Nó chỉ quan sát liệu có yêu cầu sử dụng ngày tiếp theo hay không.

### 6.2. Chi phí ngoại tuyến tối ưu

Thuật toán ngoại tuyến biết trước T, nên có thể chọn giữa thuê toàn bộ mùa và mua ngay từ đầu:

\[
\boxed{
\operatorname{OPT}(T)=\min(T,B)
}
\]

- Nếu T≤B, thuê T ngày có chi phí T.
- Nếu T>B, mua ngay có chi phí B.

### 6.3. Chi phí thuật toán trực tuyến

Có hai trường hợp.

Nếu \(T\le B\), thuật toán chỉ thuê:

\[
\operatorname{ALG}(T)=T
\]

Nếu \(T>B\), thuật toán thuê B ngày rồi mua:

\[
\operatorname{ALG}(T)=B+B=2B
\]

Do đó:

\[
\operatorname{ALG}(T)=
\begin{cases}
T,&T\le B\\
2B,&T>B
\end{cases}
\]

### 6.4. Chứng minh tỉ số cạnh tranh

Nếu T≤B:

\[
\operatorname{ALG}(T)=T=\operatorname{OPT}(T)
\]

Nếu T>B:

\[
\operatorname{ALG}(T)=2B
=2\operatorname{OPT}(T)
\]

Vì vậy, với mọi T:

\[
\boxed{
\operatorname{ALG}(T)\le2\operatorname{OPT}(T)
}
\]

Thuật toán đạt bảo đảm 2-cạnh tranh nghiêm ngặt trong mô hình này; không cần hằng số cộng.

### 6.5. Ví dụ số

Giả sử B=10:

| Số ngày T | Chi phí trực tuyến | Chi phí tối ưu | Tỉ số |
|---:|---:|---:|---:|
| 3 | 3 | 3 | 1 |
| 8 | 8 | 8 | 1 |
| 10 | 10 | 10 | 1 |
| 11 | 20 | 10 | 2 |
| 15 | 20 | 10 | 2 |
| 100 | 20 | 10 | 2 |

Với mùa ngắn, thuật toán trực tuyến có thể đạt tối ưu. Khi mùa kéo dài hơn B ngày, nó tốn tối đa gấp đôi chi phí mua ngay của OPT.

### 6.6. Vai trò của thông tin tương lai

OPT mua ngay từ đầu vì biết chắc mùa sử dụng dài hơn B ngày. Thuật toán trực tuyến không có thông tin đó. Nếu mua ngay mà mùa kết thúc sau một ngày, nó trả B trong khi OPT chỉ trả 1. Nếu tiếp tục thuê quá lâu, tổng tiền thuê có thể vượt giá mua.

Tỉ số cạnh tranh lượng hóa cái giá phải trả cho việc không biết tương lai.

## 7. Đối thủ trong phân tích cạnh tranh

Một cách chứng minh cận xấu nhất là xem chuỗi yêu cầu như được chọn bởi một đối thủ (adversary). Đối thủ tìm chuỗi làm cho thuật toán trực tuyến tốn kém so với OPT.

### 7.1. Đối thủ biết thuật toán xác định

Với thuật toán xác định, hành động của thuật toán được quyết định bởi tiền tố yêu cầu đã thấy. Khi chứng minh cận dưới, ta có thể xây dựng chuỗi yêu cầu dựa trên quy tắc quyết định của thuật toán.

Mục tiêu là chỉ ra rằng với mọi thuật toán thuộc lớp xét, tồn tại ít nhất một chuỗi làm tỉ số không nhỏ hơn một ngưỡng nào đó.

### 7.2. Đối thủ không phải OPT

Đối thủ là công cụ xây dựng đầu vào bất lợi, còn OPT là lời giải tốt nhất khi biết toàn bộ chuỗi đã được tạo.

Không nên nhầm hai vai trò:

- Đối thủ chọn hoặc xây dựng chuỗi yêu cầu.
- Thuật toán trực tuyến phản ứng từng bước.
- OPT được tính sau khi chuỗi hoàn chỉnh đã xác định.

### 7.3. Chứng minh cận trên và cận dưới

Để chứng minh thuật toán có hệ số c:

- Cận trên: chứng minh bất đẳng thức \(\operatorname{ALG}\le c\operatorname{OPT}+\beta\) với mọi chuỗi.
- Cận dưới: chứng minh không thuật toán nào trong mô hình có thể đạt hệ số nhỏ hơn một giá trị nhất định, theo định nghĩa đối thủ và loại thuật toán được xét.

Nếu cận trên và cận dưới trùng nhau, ta xác định được hệ số cạnh tranh tối ưu trong mô hình đó.

### 7.4. Vai trò của trạng thái ban đầu

Đối thủ và OPT phải dùng cùng trạng thái ban đầu. Nếu thuật toán trực tuyến bắt đầu với cache rỗng còn OPT bắt đầu với cache đầy, phép so sánh không công bằng trừ khi mô hình cho phép rõ ràng.

Trạng thái ban đầu có thể tạo chi phí cố định. Nếu chênh lệch này được chặn độc lập với chuỗi đầu vào, nó có thể xuất hiện trong beta.

## 8. Bài toán tối đa hóa

Không phải mọi bài toán trực tuyến đều tối thiểu hóa chi phí. Một số bài toán tối đa hóa lợi nhuận, số yêu cầu được phục vụ hoặc giá trị thu được.

Gọi:

- \(\operatorname{ALG}(\sigma)\): lợi nhuận hoặc giá trị thuật toán trực tuyến đạt được.
- \(\operatorname{OPT}(\sigma)\): lợi nhuận tối ưu ngoại tuyến.

Vì giá trị càng lớn càng tốt, chiều bất đẳng thức đổi lại.

Một quy ước thường dùng là yêu cầu:

\[
\boxed{
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}{c}-\beta
}
\]

với c≥1 và beta≥0.

Điều này nói rằng giá trị trực tuyến ít nhất bằng một phần \(1/c\) của tối ưu, trừ đi một khoản cố định.

Có thể viết tương đương:

\[
\operatorname{OPT}(\sigma)
\le c\operatorname{ALG}(\sigma)+c\beta
\]

Nếu dùng quy ước khác, chẳng hạn \(\operatorname{OPT}\le c\operatorname{ALG}+\beta'\), cần nói rõ beta' là hằng số cộng theo quy ước đó. Không nên đổi công thức mà vẫn giữ nguyên ý nghĩa số học của beta.

### 8.1. Ví dụ

Giả sử một thuật toán tối đa hóa thỏa:

\[
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}{2}-5
\]

Nếu OPT=100, thuật toán bảo đảm đạt ít nhất 45 đơn vị giá trị. Nếu OPT=1, cận dưới là -4, không cung cấp bảo đảm hữu ích về giá trị nhưng bất đẳng thức vẫn có thể đúng.

Hằng số cộng lại điều chỉnh hành vi của các trường hợp nhỏ.

### 8.2. Chọn đúng chiều bất đẳng thức

| Mục tiêu | Bảo đảm có hằng số cộng |
|---|---|
| Tối thiểu hóa chi phí | \(\operatorname{ALG}\le c\operatorname{OPT}+\beta\) |
| Tối đa hóa lợi nhuận | \(\operatorname{ALG}\ge \operatorname{OPT}/c-\beta\) |

Luôn xác định rõ đại lượng nào càng nhỏ càng tốt và đại lượng nào càng lớn càng tốt trước khi viết bảo đảm.

## 9. Hằng số cộng và phân tích tiệm cận

Hằng số cộng có vai trò tương tự phần hằng số trong nhiều phân tích tiệm cận: nó không tăng theo kích thước đầu vào. Tuy nhiên, trong bảo đảm cạnh tranh, nó xuất hiện trong một bất đẳng thức phải đúng cho mọi chuỗi, không chỉ mô tả tốc độ tăng của một hàm.

### 9.1. Từ cận mọi chuỗi đến cận tỉ số khi OPT lớn

Nếu:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

thì với OPT dương:

\[
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\le
c+\frac{\beta}{\operatorname{OPT}(\sigma)}
\]

Với các chuỗi có OPT tiến tới vô hạn, số hạng beta/OPT tiến về 0. Do đó, tỉ số bị chặn tiệm cận bởi c.

### 9.2. Không thể bỏ beta ở đầu vào nhỏ

Giả sử:

\[
\operatorname{ALG}(\sigma)\le2\operatorname{OPT}(\sigma)+10
\]

Khi OPT=1, cận trên là 12. Không thể suy ra ALG≤2.

Bỏ beta sẽ làm phát biểu mạnh hơn và có thể sai. Khi trình bày định lý, phải giữ nguyên khoản cộng nếu chứng minh cần nó.

### 9.3. Beta có thể phụ thuộc tham số cố định

Giả sử thuật toán chạy với dung lượng cache M đã cố định. Một chi phí khởi tạo phụ thuộc M nhưng không phụ thuộc chuỗi yêu cầu có thể được hấp thụ vào beta:

\[
\beta=\beta(M)
\]

Khi phân tích theo M, cần nói rõ beta có phụ thuộc M hay không. Nếu định lý yêu cầu một beta đồng nhất cho mọi M, thì không thể âm thầm dùng một hàm tăng theo M.

Điều quan trọng là xác định biến nào đang được xem là đầu vào và biến nào đã cố định trong mô hình.

## 10. Cách chứng minh một bảo đảm có hằng số cộng

Một chứng minh thường có thể tách chi phí thành hai phần:

\[
\operatorname{ALG}(\sigma)
=
C_{\mathrm{main}}(\sigma)+C_{\mathrm{extra}}(\sigma)
\]

Ta chứng minh:

\[
C_{\mathrm{main}}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

và:

\[
C_{\mathrm{extra}}(\sigma)\le\beta
\]

với beta là hằng số độc lập với chuỗi. Cộng hai bất đẳng thức:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

Đây là một mẫu chứng minh phổ biến, nhưng không phải cách duy nhất. Có thể dùng thế năng, ghép cặp sự kiện hoặc quy nạp trên tiền tố yêu cầu.

### 10.1. Tách chi phí khởi động

Nếu thuật toán có chi phí khởi động K và phần phục vụ sau khởi động được chặn bởi cOPT:

\[
\operatorname{ALG}(\sigma)
=K+C(\sigma)
\]

với:

\[
C(\sigma)\le c\operatorname{OPT}(\sigma)
\]

thì:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+K
\]

Có thể chọn \(\beta=K\).

Nếu chi phí khởi động thực tế phụ thuộc độ dài chuỗi, không thể dùng lập luận này để gọi nó là hằng số.

### 10.2. Dùng một ngưỡng cho chuỗi ngắn

Đôi khi ta chứng minh được bất đẳng thức nhân cho mọi chuỗi có độ dài ít nhất n0:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\quad\text{khi }|\sigma|\ge n_0
\]

Để có bảo đảm cho mọi chuỗi, cần xử lý các chuỗi ngắn hơn. Nếu có hữu hạn cấu hình hoặc chi phí của các trường hợp ngắn được chặn bởi một số cố định, ta có thể chọn beta đủ lớn để bao phủ chúng.

Không được giả định beta tồn tại nếu các yêu cầu có giá trị không bị chặn khiến chi phí các chuỗi ngắn cũng không bị chặn.

### 10.3. Chứng minh beta hữu hạn

Một cách trình bày rõ ràng:

1. Xác định phần chi phí được so sánh với OPT.
2. Chứng minh phần đó không vượt quá cOPT.
3. Liệt kê các khoản dư.
4. Chứng minh tổng các khoản dư bị chặn bởi beta.
5. Chỉ ra beta không phụ thuộc n hoặc chuỗi \(\sigma\).
6. Kiểm tra các trường hợp biên và trạng thái ban đầu.

Nếu không chứng minh được bước 4 và 5, phát biểu có hằng số cộng chưa được thiết lập.

## 11. Thuật toán ngẫu nhiên và tỉ số cạnh tranh kỳ vọng

Một thuật toán trực tuyến có thể dùng ngẫu nhiên để tránh hành vi xấu nhất của thuật toán xác định. Khi đó, chi phí ALG là biến ngẫu nhiên.

Một bảo đảm thường gặp cho bài toán tối thiểu hóa là:

\[
\boxed{
\mathbb{E}[\operatorname{ALG}(\sigma)]
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

với mọi chuỗi \(\sigma\) cố định, trong đó kỳ vọng lấy theo ngẫu nhiên nội bộ của thuật toán.

### 11.1. Kỳ vọng không phải bảo đảm cho mọi lần chạy

Bất đẳng thức kỳ vọng giới hạn chi phí trung bình qua nhiều lần chạy ngẫu nhiên. Nó không nói rằng mọi lần chạy riêng lẻ đều có chi phí dưới cOPT+beta.

Một lần chạy có thể tốn nhiều hơn, miễn là phân phối chi phí vẫn thỏa bảo đảm kỳ vọng.

### 11.2. Đối thủ bất biến và đối thủ thích nghi

Trong phân tích thuật toán ngẫu nhiên, cần nêu đối thủ được phép biết gì.

- **Đối thủ bất biến (oblivious adversary):** chọn toàn bộ chuỗi trước khi thấy kết quả ngẫu nhiên của thuật toán.
- **Đối thủ thích nghi (adaptive adversary):** có thể chọn yêu cầu tiếp theo dựa trên một phần hành vi đã quan sát, tùy mô hình.

Các định nghĩa này có thể tạo ra hệ số cạnh tranh khác nhau. Một định lý chỉ chứng minh với đối thủ bất biến không tự động áp dụng cho đối thủ thích nghi.

### 11.3. Thứ tự lấy kỳ vọng và cực đại

Hai đại lượng sau không nói chung bằng nhau:

\[
\sup_\sigma \mathbb{E}[\operatorname{ALG}(\sigma)]
\]

và:

\[
\mathbb{E}\left[\sup_\sigma
\operatorname{ALG}(\sigma)\right]
\]

Khi phát biểu bảo đảm, cần nói rõ chuỗi được chọn trước hay sau khi biết ngẫu nhiên. Đây là một phần của mô hình, không phải chi tiết có thể bỏ qua.

### 11.4. Hằng số cộng trong bảo đảm kỳ vọng

Beta vẫn phải là hằng số độc lập với chuỗi đầu vào:

\[
\mathbb{E}[\operatorname{ALG}(\sigma)]
\le c\operatorname{OPT}(\sigma)+\beta
\]

Kỳ vọng chỉ thay đổi cách đo ALG; nó không làm cho một khoản cộng tăng theo n trở thành hằng số.

## 12. Những lỗi thường gặp khi phát biểu tỉ số cạnh tranh

1. **Không định nghĩa ALG và OPT.** Phải nói rõ chúng đo chi phí hay lợi nhuận.
2. **So sánh trên hai chuỗi khác nhau.** ALG và OPT phải được đánh giá trên cùng một chuỗi yêu cầu.
3. **Quên thông tin ngoại tuyến.** OPT biết toàn bộ chuỗi; thuật toán trực tuyến chỉ thấy tiền tố.
4. **Dùng sai chiều bất đẳng thức.** Tối thiểu hóa dùng ALG ở vế nhỏ hơn; tối đa hóa cần quy ước riêng.
5. **Gọi beta là hằng số khi nó phụ thuộc n.** Một số hạng n, log n hoặc \(\sqrt n\) không phải hằng số cộng.
6. **Chỉ chứng minh cho chuỗi dài.** Phải xử lý các trường hợp ngắn nếu định lý nói mọi chuỗi.
7. **Bỏ qua OPT bằng 0.** Tỉ số thuần không xác định ở trường hợp này.
8. **Nhầm cận nghiêm ngặt với cận tiệm cận.** Cận tiệm cận có thể cần beta dương.
9. **Nói beta không quan trọng trong mọi trường hợp.** Với OPT nhỏ, beta có thể chi phối toàn bộ cận.
10. **Chọn beta sau khi biết chuỗi.** Beta phải là một hằng số cố định cho toàn bộ lớp chuỗi.
11. **Quên trạng thái ban đầu.** ALG và OPT phải được so sánh trong cùng điều kiện.
12. **Không nói loại đối thủ cho thuật toán ngẫu nhiên.** Bảo đảm với đối thủ bất biến có thể khác đối thủ thích nghi.
13. **Nhầm kỳ vọng với bảo đảm từng lần chạy.** Bảo đảm kỳ vọng không giới hạn mọi kết quả riêng lẻ.
14. **Đồng nhất tỉ số cạnh tranh với tỉ số xấp xỉ ngoại tuyến.** Phân tích cạnh tranh xét hạn chế thông tin trực tuyến và chuỗi yêu cầu.
15. **Chỉ đưa ra ví dụ mà không chứng minh cho mọi chuỗi.** Một vài trường hợp minh họa không thiết lập cận xấu nhất.
16. **Không nêu giả định chi phí.** Cần ghi rõ đơn vị chi phí, trạng thái đầu và quy tắc hợp lệ.

## 13. Quy trình viết một định lý cạnh tranh

Khi viết một bảo đảm cho thuật toán trực tuyến, có thể dùng trình tự sau:

1. **Nêu bài toán.** Xác định mục tiêu tối thiểu hóa hay tối đa hóa.
2. **Định nghĩa chuỗi đầu vào.** Cho biết yêu cầu đến theo thứ tự nào.
3. **Định nghĩa thông tin trực tuyến.** Nêu thuật toán được biết tiền tố nào khi ra quyết định.
4. **Định nghĩa ALG.** Xác định chính xác khoản chi phí hoặc lợi nhuận được tính.
5. **Định nghĩa OPT.** Nêu lời giải ngoại tuyến tối ưu trên cùng chuỗi.
6. **Nêu trạng thái ban đầu.** Bảo đảm hai bên bắt đầu trong cùng điều kiện.
7. **Chọn loại bảo đảm.** Strict hay asymptotic; xác định có beta hay không.
8. **Nêu lượng từ.** Bất đẳng thức phải đúng với mọi chuỗi hợp lệ.
9. **Định nghĩa c và beta.** Nói rõ các hằng số có phụ thuộc vào tham số cố định nào.
10. **Chứng minh cận trên.** Phân tích chi phí của thuật toán trực tuyến.
11. **Kiểm tra chuỗi biên.** Xét chuỗi rỗng, ngắn, OPT nhỏ hoặc bằng 0 nếu được phép.
12. **Nêu đối thủ và cận dưới nếu cần.** Chỉ rõ loại đối thủ và lớp thuật toán.
13. **Nếu thuật toán ngẫu nhiên, nêu kỳ vọng.** Ghi rõ đối thủ bất biến hay thích nghi.
14. **Diễn giải ý nghĩa.** Giải thích c nói gì khi OPT lớn và beta ảnh hưởng ra sao khi OPT nhỏ.

### 13.1. Mẫu phát biểu cho bài toán tối thiểu hóa

> Với mọi chuỗi yêu cầu hợp lệ \(\sigma\), thuật toán trực tuyến A có chi phí thỏa
>
> \[
> \operatorname{ALG}_A(\sigma)
> \le c\operatorname{OPT}(\sigma)+\beta,
> \]
>
> trong đó c≥1 và beta≥0 là các hằng số độc lập với \(\sigma\). Vì vậy, A là c-cạnh tranh tiệm cận.

Nếu thuật toán xác định và beta=0, có thể phát biểu bảo đảm cạnh tranh nghiêm ngặt.

### 13.2. Mẫu phát biểu cho thuật toán ngẫu nhiên

> Với mọi chuỗi \(\sigma\) được đối thủ bất biến chọn trước, kỳ vọng chi phí của thuật toán ngẫu nhiên A thỏa
>
> \[
> \mathbb{E}[\operatorname{ALG}_A(\sigma)]
> \le c\operatorname{OPT}(\sigma)+\beta.
> \]

Cần nêu rõ kỳ vọng lấy theo các lựa chọn ngẫu nhiên của A và beta độc lập với chuỗi.

## 14. Bài tập tự kiểm tra

### Bài 1: Xác định ALG và OPT

Một thuật toán trực tuyến xử lý các yêu cầu theo thứ tự đến. ALG và OPT được tính trên những dữ liệu nào?

**Đáp án:**

Cả hai được tính trên cùng một chuỗi yêu cầu \(\sigma\). ALG tuân theo thông tin trực tuyến; OPT là lời giải ngoại tuyến tối ưu biết toàn bộ chuỗi.

### Bài 2: Diễn giải bảo đảm

Giải thích:

\[
\operatorname{ALG}(\sigma)
\le3\operatorname{OPT}(\sigma)+4
\]

**Đáp án:**

Với mọi chuỗi hợp lệ, chi phí trực tuyến không vượt quá ba lần chi phí tối ưu cộng thêm bốn đơn vị cố định. Số 4 không phụ thuộc độ dài hoặc nội dung chuỗi.

### Bài 3: Beta có phải hằng số?

Bất đẳng thức:

\[
\operatorname{ALG}(\sigma)
\le2\operatorname{OPT}(\sigma)+|\sigma|
\]

có hằng số cộng không?

**Đáp án:**

Không. \(|\sigma|\) là độ dài chuỗi và thay đổi theo đầu vào.

### Bài 4: Tỉ số trên một chuỗi

Nếu ALG=18 và OPT=6, tỉ số chi phí trên chuỗi đó là bao nhiêu?

**Đáp án:**

\[
18/6=3
\]

Tỉ số trên chuỗi này bằng 3; nó chưa tự chứng minh tỉ số cạnh tranh xấu nhất của thuật toán bằng 3.

### Bài 5: Strict hay asymptotic?

Một thuật toán chỉ được chứng minh thỏa:

\[
\operatorname{ALG}\le2\operatorname{OPT}+5
\]

Đây là loại bảo đảm nào?

**Đáp án:**

Bảo đảm cạnh tranh tiệm cận với hệ số 2 và hằng số cộng 5. Không thể bỏ 5 để gọi là bảo đảm nghiêm ngặt nếu chưa chứng minh bất đẳng thức mạnh hơn.

### Bài 6: OPT bằng 0

Vì sao tỉ số ALG/OPT không dùng được khi OPT=0?

**Đáp án:**

Phép chia cho 0 không xác định. Bất đẳng thức có hằng số cộng vẫn có thể phát biểu và yêu cầu ALG≤beta trên chuỗi đó.

### Bài 7: Ảnh hưởng của beta

Cho ALG≤2OPT+10. Nếu OPT=1000, cận tỉ số là bao nhiêu?

**Đáp án:**

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le2+\frac{10}{1000}=2,01
\]

### Bài 8: Đầu vào nhỏ

Với cùng bảo đảm ALG≤2OPT+10 và OPT=2, cận trên của ALG là bao nhiêu?

**Đáp án:**

\[
\operatorname{ALG}\le2\cdot2+10=14
\]

Khoản cộng chi phối kết quả.

### Bài 9: Thuê hay mua

Giá mua B=12, giá thuê mỗi ngày là 1. Thuật toán thuê 12 ngày đầu rồi mua nếu cần ngày tiếp theo. Nếu mùa kéo dài 20 ngày, chi phí trực tuyến là bao nhiêu?

**Đáp án:**

Thuê 12 ngày tốn 12; mua tốn 12. Tổng là 24.

### Bài 10: OPT trong thuê hay mua

Với B=12 và mùa kéo dài T=20 ngày, chi phí tối ưu ngoại tuyến là bao nhiêu?

**Đáp án:**

\[
\operatorname{OPT}=\min(20,12)=12
\]

OPT mua ngay từ đầu.

### Bài 11: Tỉ số thuê hay mua

Dùng kết quả hai bài trước, tỉ số chi phí là bao nhiêu?

**Đáp án:**

\[
24/12=2
\]

### Bài 12: Chuỗi mùa ngắn

Với B=12 và T=5, thuật toán thuê 12 ngày đầu có chi phí bao nhiêu? OPT là bao nhiêu?

**Đáp án:**

Cả hai đều thuê 5 ngày, nên ALG=OPT=5 và tỉ số bằng 1.

### Bài 13: Bài toán tối đa hóa

Viết bảo đảm có hằng số cộng theo quy ước \(\operatorname{ALG}\ge\operatorname{OPT}/c-\beta\).

**Đáp án:**

\[
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}c-\beta
\]

với c≥1, beta≥0 và bất đẳng thức đúng cho mọi chuỗi hợp lệ.

### Bài 14: Đối thủ và OPT

Đối thủ và OPT có cùng vai trò không?

**Đáp án:**

Không. Đối thủ xây dựng chuỗi bất lợi; OPT là lời giải ngoại tuyến tốt nhất trên chuỗi hoàn chỉnh đó.

### Bài 15: Bảo đảm kỳ vọng

Với thuật toán ngẫu nhiên, biểu thức \(\mathbb{E}[\operatorname{ALG}]\le c\operatorname{OPT}+\beta\) nói gì?

**Đáp án:**

Chi phí kỳ vọng của thuật toán, lấy theo ngẫu nhiên nội bộ, bị chặn bởi c lần OPT cộng beta cho từng chuỗi cố định thuộc mô hình đối thủ được nêu. Nó không bảo đảm mọi lần chạy riêng lẻ đều đạt cận.

### Bài 16: Kiểm tra lượng từ

Một chứng minh chỉ xét các chuỗi có độ dài ít nhất 100 có đủ để kết luận bảo đảm cho mọi chuỗi không?

**Đáp án:**

Chưa đủ. Cần kiểm tra các chuỗi ngắn hơn và chứng minh có một beta hữu hạn, cố định bao phủ các trường hợp đó.

## 15. Kết luận về tỉ số cạnh tranh và hằng số cộng trong phát biểu bảo đảm

Phân tích cạnh tranh đánh giá thuật toán trực tuyến bằng cách so sánh chi phí của nó với lời giải ngoại tuyến tối ưu trên cùng chuỗi yêu cầu. Với bài toán tối thiểu hóa, bảo đảm có hằng số cộng có dạng:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

Hệ số c kiểm soát phần chi phí tăng theo OPT; beta hấp thụ khoản dư cố định và phải độc lập với độ dài cũng như nội dung chuỗi. Khi OPT lớn, beta/OPT tiến về 0; khi OPT nhỏ hoặc bằng 0, beta vẫn cần được giữ trong phát biểu.

Bảo đảm nghiêm ngặt không có beta, còn bảo đảm tiệm cận cho phép một hằng số cộng hữu hạn. Với bài toán tối đa hóa, phải đổi chiều bất đẳng thức theo quy ước đã nêu. Với thuật toán ngẫu nhiên, cần ghi rõ kỳ vọng và loại đối thủ.

Ví dụ thuê hay mua cho thấy cách tính ALG, OPT và chứng minh tỉ số 2 trên mọi thời lượng sử dụng. Khi viết một định lý cạnh tranh, hãy xác định mô hình thông tin, trạng thái ban đầu, hàm chi phí, lượng từ trên mọi chuỗi và tính độc lập của các hằng số. Một phát biểu rõ ràng phải cho biết chính xác thuật toán được bảo đảm điều gì và trong điều kiện nào.
