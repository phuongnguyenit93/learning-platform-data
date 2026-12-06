# Thuật toán ngẫu nhiên

## Băm phổ dụng và số va chạm kỳ vọng

Bảng băm cần ánh xạ khóa vào một số hữu hạn bucket. Nếu nhiều khóa cùng ánh xạ đến một bucket, cấu trúc phải xử lý va chạm bằng chaining, probing hoặc một cơ chế khác. Một hàm băm cố định có thể hoạt động tốt trên một tập khóa nhưng rất kém trên tập khác. Băm phổ dụng (universal hashing) giải quyết vấn đề này bằng cách chọn ngẫu nhiên một hàm từ một họ hàm có bảo đảm xác suất va chạm cho từng cặp khóa phân biệt.

Ý tưởng quan trọng là ta không cần chứng minh mọi cặp khóa luôn đi vào bucket khác nhau. Ta chỉ cần bảo đảm rằng, với mỗi cặp khóa phân biệt đã cố định trước khi chọn hàm băm, xác suất chúng va chạm không vượt quá một ngưỡng nhỏ. Từ cận cho từng cặp, tính tuyến tính của kỳ vọng cho phép suy ra cận cho tổng số cặp va chạm và độ dài bucket kỳ vọng.

Bài học thuộc chương **Thuật toán ngẫu nhiên** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Băm phổ dụng là ví dụ điển hình về cách một lựa chọn ngẫu nhiên có kiểm soát tạo ra bảo đảm kỳ vọng cho cấu trúc dữ liệu, ngay cả khi tập khóa không được giả định là lấy ngẫu nhiên từ một phân bố thuận lợi.

Sau bài học, người học có thể:

- Định nghĩa một họ hàm băm và tính chất phổ dụng.
- Phân biệt một hàm băm cố định với việc chọn ngẫu nhiên hàm từ một họ.
- Phát biểu xác suất va chạm của một cặp khóa phân biệt.
- Dùng biến chỉ báo và tính tuyến tính của kỳ vọng để tính số cặp va chạm kỳ vọng.
- Suy ra cận kỳ vọng cho độ dài bucket của một khóa hoặc truy vấn cố định.
- Liên hệ hệ số tải với chi phí tìm kiếm trong chaining.
- Phân biệt băm phổ dụng với giả định các khóa đầu vào phân bố đều.
- Nhận biết khác biệt giữa họ phổ dụng và họ có đầu ra từng cặp độc lập.
- Hiểu giới hạn của bảo đảm khi đối thủ chọn khóa sau khi biết hàm băm.
- Phân biệt cận kỳ vọng của chaining với phân tích probing trong open addressing.
- Đọc và chứng minh một họ hàm băm affine trên trường hữu hạn.
- Diễn giải đúng điều gì được bảo đảm và điều gì không được bảo đảm bởi số va chạm kỳ vọng.

## 1. Mô hình bảng băm

Bảng băm có một tập khóa U và một bảng gồm m bucket. Ta đánh số bucket:

\[
[m]=\{0,1,\ldots,m-1\}
\]

Một hàm băm là ánh xạ:

\[
h:U\rightarrow[m]
\]

Với khóa x, giá trị h(x) cho biết bucket chứa khóa đó.

Gọi S là tập gồm n khóa phân biệt đang được lưu. Ta dùng:

- \(n=|S|\): số khóa.
- \(m\): số bucket.
- \(\alpha=n/m\): hệ số tải (load factor).
- \(h(x)\): bucket của khóa x.
- Va chạm giữa x và y: \(h(x)=h(y)\) với \(x\ne y\).

Trong bài, khi nói đến một cặp va chạm, ta đang đếm một cặp khóa phân biệt cùng bucket. Nếu ba khóa cùng bucket thì chúng tạo ra ba cặp va chạm, không phải một.

### 1.1. Chaining

Với chaining, mỗi bucket lưu một danh sách hoặc một cấu trúc chứa tất cả khóa được ánh xạ vào bucket đó.

Ví dụ:

    bucket 0: [k2, k8]
    bucket 1: []
    bucket 2: [k1]
    bucket 3: [k4, k5, k9]

Độ dài bucket là số khóa đang được lưu trong bucket. Tìm kiếm một khóa thường kiểm tra các phần tử trong bucket tương ứng. Vì vậy, độ dài bucket là đại lượng quan trọng để phân tích số phép so sánh.

### 1.2. Open addressing

Với open addressing, mọi khóa được lưu trực tiếp trong bảng. Khi bucket ban đầu đã có phần tử, thuật toán dò các vị trí khác theo một chuỗi probe.

Va chạm vẫn là hiện tượng hai khóa có cùng giá trị băm ban đầu, nhưng chi phí tìm kiếm còn phụ thuộc quy tắc dò, cụm ô đã chiếm và trạng thái bảng. Cận về số cặp va chạm không tự động là cận đầy đủ cho số lần probe. Bài học sẽ phân biệt hai mô hình này.

### 1.3. Hàm băm cố định và hàm băm được chọn ngẫu nhiên

Nếu ta cố định một hàm h, tập khóa S có thể rơi vào những bucket rất không đều. Có thể một bucket chứa hầu hết khóa, dù bảng có rất nhiều bucket.

Băm phổ dụng không tuyên bố rằng một hàm h bất kỳ luôn phân phối mọi tập khóa tốt. Thay vào đó, ta chọn h ngẫu nhiên từ một họ H và phân tích xác suất theo lựa chọn đó.

Kết quả kỳ vọng thường được phát biểu cho một tập khóa S đã cố định, độc lập với việc chọn h. Tập khóa không cần tự nó được sinh ngẫu nhiên.

## 2. Họ hàm băm

Một họ hàm băm H là tập các hàm cùng ánh xạ từ không gian khóa U vào tập bucket [m]:

\[
H=\{h:U\rightarrow[m]\}
\]

Thuật toán chọn một hàm h theo một phân bố xác suất xác định trên H, thường là chọn đều từ một họ hữu hạn.

Việc chọn hàm là bước ngẫu nhiên. Sau khi đã chọn h, các phép băm trong một giai đoạn sử dụng cùng hàm đó, trừ khi thuật toán chủ động thay hàm hoặc tái băm.

### 2.1. Phân bố chọn hàm

Nếu H hữu hạn và chọn đều, mỗi hàm có xác suất \(1/|H|\). Xác suất một cặp khóa va chạm là tỷ lệ số hàm trong H làm chúng va chạm.

Nếu chọn hàm theo phân bố không đều, xác suất phải được tính theo đúng trọng số của từng hàm. Định nghĩa phổ dụng áp dụng cho phân bố chọn hàm đã được chỉ định; không nhất thiết phải là phân bố đều.

### 2.2. Vì sao chọn một họ?

Một hàm cố định có thể bị khai thác bởi tập khóa đặc biệt. Chẳng hạn, nếu h(x)=x mod m, mọi khóa có cùng phần dư modulo m sẽ rơi vào một bucket.

Chọn ngẫu nhiên từ một họ hàm có tính chất phổ dụng khiến mỗi cặp khóa phân biệt có xác suất va chạm bị chặn. Điều này tạo bảo đảm xác suất theo lựa chọn hàm, thay vì dựa vào giả định rằng dữ liệu tình cờ phân bố đẹp.

## 3. Định nghĩa băm phổ dụng

Họ hàm H ánh xạ U vào m bucket được gọi là phổ dụng nếu với mọi cặp khóa phân biệt x,y:

\[
\boxed{
\Pr_{h\sim H}[h(x)=h(y)]\le\frac1m
}
\]

Ký hiệu \(h\sim H\) nghĩa là hàm h được chọn ngẫu nhiên theo phân bố quy định trên họ H.

Điều kiện có lượng từ:

\[
\forall x,y\in U,\quad x\ne y
\]

Nó nói về từng cặp khóa phân biệt, không yêu cầu các cặp va chạm khác nhau độc lập.

Một số tài liệu dùng khái niệm \(\varepsilon\)-universal với điều kiện:

\[
\Pr[h(x)=h(y)]\le\varepsilon
\]

Băm phổ dụng chuẩn trong mô hình m bucket thường lấy \(\varepsilon=1/m\).

### 3.1. Điều gì được ngẫu nhiên?

Trong định nghĩa, tập khóa x,y được giữ cố định, còn h được chọn ngẫu nhiên. Do đó xác suất là theo lựa chọn hàm băm.

Điều này khác với mô hình trong đó khóa x,y tự được lấy ngẫu nhiên từ U và hàm h cố định. Hai mô hình có thể cho cùng một con số trong một số trường hợp, nhưng giả định và phạm vi bảo đảm khác nhau.

### 3.2. Không yêu cầu mọi hàm đều tốt

Một họ phổ dụng có thể chứa các hàm gây va chạm cho một cặp cụ thể. Điều kiện chỉ giới hạn tỷ lệ xác suất của các hàm gây va chạm đối với cặp đó.

Vì vậy:

- Không có bảo đảm rằng mọi lần chọn h đều cho số va chạm thấp.
- Không có bảo đảm rằng không xảy ra va chạm.
- Có bảo đảm xác suất cho mỗi cặp khóa cố định.
- Có thể suy ra các cận kỳ vọng cho tổng số va chạm.

### 3.3. So sánh với phân bố đều của khóa

Giả định “các khóa được băm độc lập và đều vào m bucket” thường cho xác suất va chạm 1/m. Băm phổ dụng đạt được một bảo đảm tương tự cho mỗi cặp khóa cố định bằng cách ngẫu nhiên hóa hàm băm.

Điểm khác biệt là băm phổ dụng không cần giả định các khóa trong tập S được lấy độc lập từ phân bố đều. Tập khóa có thể có cấu trúc hoặc được chọn có chủ đích, miễn là được cố định độc lập với hàm h được chọn.

## 4. Biến chỉ báo cho va chạm

Để đếm số cặp va chạm, ta tạo một biến chỉ báo cho từng cặp khóa.

Với mỗi cặp không thứ tự \(\{x,y\}\subseteq S\), x khác y, định nghĩa:

\[
I_{xy}=
\begin{cases}
1 & \text{nếu }h(x)=h(y)\\
0 & \text{nếu }h(x)\ne h(y)
\end{cases}
\]

Kỳ vọng của biến chỉ báo bằng xác suất biến cố tương ứng:

\[
\mathbb{E}[I_{xy}]
=\Pr[h(x)=h(y)]
\]

Do H phổ dụng:

\[
\mathbb{E}[I_{xy}]\le\frac1m
\]

Đây là bước chuyển từ định nghĩa phổ dụng sang một đại lượng có thể cộng được.

### 4.1. Số cặp va chạm

Gọi C là tổng số cặp khóa phân biệt va chạm:

\[
C=\sum_{\{x,y\}\subseteq S,\ x\ne y}I_{xy}
\]

Có:

\[
\binom n2=\frac{n(n-1)}2
\]

cặp khóa phân biệt.

### 4.2. Tính tuyến tính của kỳ vọng

Áp dụng tính tuyến tính:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{\{x,y\}\subseteq S}\mathbb{E}[I_{xy}]\\
&=\sum_{\{x,y\}\subseteq S}\Pr[h(x)=h(y)]\\
&\le\binom n2\frac1m
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\mathbb{E}[C]\le\frac{n(n-1)}{2m}
}
\]

Đây là cận kỳ vọng số cặp va chạm quan trọng nhất của băm phổ dụng.

### 4.3. Không cần độc lập giữa các biến chỉ báo

Các biến \(I_{xy}\) có thể phụ thuộc. Ví dụ, các cặp {x,y} và {x,z} cùng sử dụng khóa x. Một lựa chọn h làm x va chạm với y có thể ảnh hưởng xác suất đồng thời của các sự kiện khác.

Tính tuyến tính của kỳ vọng không cần độc lập. Ta chỉ cần cộng kỳ vọng của từng biến chỉ báo.

Đây là lý do phương pháp biến chỉ báo rất hữu ích: để tính kỳ vọng của tổng số cặp va chạm, không cần tìm toàn bộ phân bố chung của mọi cặp.

## 5. Ví dụ tính số cặp va chạm kỳ vọng

Giả sử có n = 6 khóa phân biệt và m = 12 bucket. Họ băm thỏa điều kiện phổ dụng:

\[
\Pr[h(x)=h(y)]\le\frac1{12}
\]

cho mọi cặp x khác y.

Số cặp khóa:

\[
\binom62=15
\]

Do đó:

\[
\mathbb{E}[C]\le15\cdot\frac1{12}=1.25
\]

Kết quả nói rằng số cặp va chạm kỳ vọng không quá 1,25. Nó không nói mỗi lần chọn hàm sẽ có đúng một hoặc hai cặp va chạm, cũng không nói số cặp luôn nhỏ hơn hoặc bằng 1,25 vì C là số nguyên.

### 5.1. Đổi kích thước bảng

Nếu giữ n = 6 nhưng tăng m = 60:

\[
\mathbb{E}[C]\le\frac{15}{60}=0.25
\]

Bảng lớn hơn làm cận kỳ vọng va chạm giảm.

Nếu m = 3:

\[
\mathbb{E}[C]\le\frac{15}{3}=5
\]

Cận vẫn hợp lệ dù có thể không chặt. Một cận kỳ vọng lớn hơn không có nghĩa mọi hàm trong họ đều gây nhiều va chạm.

### 5.2. Đọc đúng đơn vị

C là số cặp khóa va chạm. Nếu một bucket chứa ba khóa, bucket đó đóng góp:

\[
\binom32=3
\]

cặp va chạm. Không nên đồng nhất số cặp va chạm với số bucket bị chiếm hoặc số bucket có ít nhất hai khóa.

## 6. Cận cho độ dài bucket của một khóa cố định

Giả sử x là một khóa đã nằm trong tập S. Độ dài bucket chứa x là:

\[
L_x=\left|\{y\in S:h(y)=h(x)\}\right|
\]

Vì x luôn nằm trong bucket của chính nó, ta có thể viết:

\[
L_x=1+\sum_{y\in S,\ y\ne x}I_{xy}
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[L_x]
&=1+\sum_{y\ne x}\mathbb{E}[I_{xy}]\\
&\le1+\frac{n-1}{m}
\end{aligned}
\]

Do đó:

\[
\boxed{
\mathbb{E}[L_x]\le1+\frac{n-1}{m}
}
\]

Cận áp dụng cho một khóa x cố định, với tập S cố định độc lập với h.

### 6.1. Ý nghĩa của cận

Nếu m = n, ta có:

\[
\mathbb{E}[L_x]\le1+\frac{n-1}{n}<2
\]

Nếu m = \(\Theta(n)\), độ dài bucket kỳ vọng của một khóa cố định là O(1).

Nếu m nhỏ hơn nhiều so với n, cận tăng theo n/m. Điều này phù hợp với trực giác rằng nhiều khóa trên ít bucket làm chaining dài hơn.

### 6.2. Không phải cận cho bucket dài nhất

Kết quả trên nói về bucket chứa một khóa x cố định. Nó không trực tiếp nói bucket dài nhất trong toàn bảng có kỳ vọng nhỏ hơn cùng một cận.

Để phân tích:

\[
L_{\max}=\max_{x\in S}L_x
\]

ta cần xử lý xác suất đồng thời hoặc dùng một cận hợp, cận đuôi và các công cụ bổ sung. Không thể thay L_x bằng max L_x mà giữ nguyên chứng minh.

## 7. Cận cho truy vấn không thành công

Xét một khóa truy vấn q không thuộc S và được cố định độc lập với việc chọn h.

Độ dài bucket mà q ánh xạ tới là:

\[
L_q=\sum_{y\in S}I_{qy}
\]

với \(I_{qy}=1\) khi h(q)=h(y).

Theo tính tuyến tính và tính phổ dụng:

\[
\begin{aligned}
\mathbb{E}[L_q]
&=\sum_{y\in S}\Pr[h(q)=h(y)]\\
&\le\frac{n}{m}
\end{aligned}
\]

Vậy:

\[
\boxed{
\mathbb{E}[L_q]\le\frac nm
}
\]

Với chaining, truy vấn không thành công phải kiểm tra toàn bộ bucket tương ứng trong cách cài đặt danh sách đơn giản. Số phép so sánh kỳ vọng bị chặn bởi O(1+n/m), tính cả chi phí tính hàm băm và kiểm tra kết thúc.

### 7.1. Nếu truy vấn có thể thuộc tập khóa

Nếu q là một khóa đã lưu, bucket chứa q có độ dài kỳ vọng không quá:

\[
1+\frac{n-1}{m}
\]

Nếu q không thuộc tập khóa, cận là n/m. Hai trường hợp có một phần tử khác nhau vì trường hợp thành công luôn có chính khóa q trong bucket.

### 7.2. Truy vấn không cố định

Nếu q được chọn dựa trên hàm h đã quan sát, điều kiện của định nghĩa phổ dụng cho một q cố định không tự động áp dụng. Cần mô hình hóa cách chọn q và thời điểm q được biết.

## 8. Hệ số tải và chi phí chaining

Hệ số tải:

\[
\alpha=\frac nm
\]

là số khóa trung bình trên mỗi bucket theo phép đếm tổng thể. Băm phổ dụng cho cận kỳ vọng:

- Khóa x cố định đã lưu: \(\mathbb{E}[L_x]\le1+(n-1)/m\).
- Truy vấn q cố định chưa lưu: \(\mathbb{E}[L_q]\le n/m\).

Do đó, với chaining:

\[
\mathbb{E}[\text{chi phí tìm kiếm}]
=O(1+\alpha)
\]

trong mô hình chi phí mà một lần kiểm tra một phần tử là O(1).

### 8.1. Giữ hệ số tải hằng số

Nếu bảng được cấp số bucket sao cho m = \(\Theta(n)\), thì \(\alpha=\Theta(1)\). Khi đó, cận tìm kiếm kỳ vọng là O(1).

Điều này không có nghĩa mọi bucket đều có độ dài hằng số trong mọi lần chọn h. Nó là cận kỳ vọng cho truy vấn hoặc khóa cố định theo mô hình.

### 8.2. Khi hệ số tải tăng

Nếu số khóa tăng nhưng m không đổi, \(\alpha\) tăng. Cận O(1+\alpha) cho chaining cũng tăng.

Một triển khai có thể mở rộng bảng khi hệ số tải vượt ngưỡng, sau đó chọn một hàm băm mới và phân phối lại khóa. Chi phí tái băm là vấn đề bổ sung; phân tích va chạm cho một bảng với m bucket không tự động tính toàn bộ chi phí thay đổi kích thước.

### 8.3. Chi phí cập nhật

Với chaining, chèn một khóa mới có thể thêm vào đầu danh sách bucket trong O(1) sau khi tính h(x), nếu không cần kiểm tra trùng trong danh sách. Nếu phải xác định khóa đã tồn tại, cần tìm trong bucket, với chi phí kỳ vọng O(1+\alpha) theo cận độ dài.

Xóa khóa cần tìm khóa trong bucket rồi loại bỏ nó. Cận tìm kiếm tương tự. Băm phổ dụng giúp kiểm soát độ dài bucket kỳ vọng, còn chi phí quản lý bộ nhớ và tái băm phải được tính riêng.

## 9. Xác suất có ít nhất một va chạm

Gọi C là số cặp va chạm. Biến cố “có ít nhất một va chạm” chính là \(C\ge1\).

Vì C là biến nguyên không âm:

\[
\mathbf{1}_{\{C\ge1\}}\le C
\]

Lấy kỳ vọng:

\[
\Pr[C\ge1]\le\mathbb{E}[C]
\]

Kết hợp cận đã chứng minh:

\[
\boxed{
\Pr[\text{có ít nhất một cặp va chạm}]
\le\min\left(1,\frac{n(n-1)}{2m}\right)
}
\]

Đây cũng có thể được suy ra bằng union bound trên tất cả các cặp khóa.

### 9.1. Diễn giải

Nếu n(n-1)/(2m) nhỏ, xác suất có ít nhất một va chạm được chặn bởi một số nhỏ. Nếu cận lớn hơn 1, ta chỉ còn cận tầm thường bằng 1.

Cận này có thể khá lỏng. Nó không cho xác suất chính xác của việc có va chạm và không cho biết có bao nhiêu va chạm nếu sự kiện xảy ra.

### 9.2. Cận Markov cho số va chạm lớn

Với mọi t > 0, bất đẳng thức Markov cho:

\[
\Pr[C\ge t]\le\frac{\mathbb{E}[C]}{t}
\]

Do đó:

\[
\Pr[C\ge t]\le
\frac{n(n-1)}{2mt}
\]

và có thể lấy min với 1.

Cận cho biết xác suất số cặp va chạm vượt một ngưỡng lớn. Nó vẫn là cận đuôi dựa trên kỳ vọng, thường không chặt bằng các công cụ tập trung mạnh hơn khi có thêm giả định.

### 9.3. Điều không thể kết luận

Từ \(\mathbb{E}[C]\) nhỏ, không thể kết luận rằng:

- Mọi hàm h được chọn đều có ít va chạm.
- Xác suất C bằng 0 chính xác là một giá trị cụ thể.
- Bucket dài nhất luôn nhỏ.
- Các biến chỉ báo va chạm độc lập.
- Độ dài probe trong open addressing có cùng cận.

Mỗi kết luận cần một lập luận riêng.

## 10. Họ phổ dụng và họ độc lập từng cặp

Một họ phổ dụng chỉ yêu cầu:

\[
\Pr[h(x)=h(y)]\le\frac1m
\]

với mọi x khác y.

Một họ có đầu ra độc lập từng cặp (pairwise independent) yêu cầu mạnh hơn: với mọi x khác y và mọi bucket a,b:

\[
\Pr[h(x)=a\land h(y)=b]=\frac1{m^2}
\]

Khi đó h(x) và h(y) độc lập và phân bố đều trên [m]. Đặc biệt:

\[
\Pr[h(x)=h(y)]=\frac1m
\]

Vì vậy, họ độc lập từng cặp là một ví dụ của họ phổ dụng, nhưng một họ phổ dụng không nhất thiết phải có toàn bộ tính chất độc lập từng cặp.

### 10.1. Vì sao phân biệt hai định nghĩa?

Bảo đảm phổ dụng đủ để chặn kỳ vọng số cặp va chạm và độ dài bucket của một khóa cố định.

Tính độc lập từng cặp cung cấp thêm thông tin về phân bố chung của hai giá trị băm, hữu ích cho một số phân tích khác. Tuy nhiên, ngay cả độc lập từng cặp cũng không đồng nghĩa mọi giá trị băm của nhiều khóa độc lập toàn bộ.

### 10.2. Thuật ngữ trong tài liệu

Một số tài liệu dùng “2-universal” để chỉ điều kiện xác suất va chạm; một số tài liệu dùng “pairwise independent” hoặc “strongly universal” cho điều kiện phân bố chung đều độc lập từng cặp. Khi đọc tài liệu, hãy kiểm tra định nghĩa chính xác thay vì chỉ dựa vào tên gọi.

## 11. Một họ băm độc lập từng cặp trên trường hữu hạn

Có thể xây dựng họ hàm băm độc lập từng cặp khi số bucket là một số nguyên tố p và khóa được biểu diễn bằng các phần tử của trường hữu hạn \(\mathbb{F}_p\).

Chọn ngẫu nhiên độc lập hai tham số:

\[
a,b\sim\mathbb{F}_p
\]

và định nghĩa:

\[
h_{a,b}(x)=(ax+b)\bmod p
\]

Họ gồm p² hàm, ứng với mọi cặp tham số (a,b).

### 11.1. Chứng minh đầu ra của một khóa là đều

Với x cố định, khi b chạy đều trên \(\mathbb{F}_p\), giá trị ax+b cũng chạy đều trên \(\mathbb{F}_p\). Vì vậy h(x) phân bố đều trên p bucket.

### 11.2. Chứng minh hai đầu ra độc lập

Lấy hai khóa phân biệt x và y. Xét ánh xạ từ tham số (a,b) sang cặp đầu ra:

\[
(a,b)\mapsto(u,v)=(ax+b,ay+b)
\]

Với mọi cặp đầu ra u,v, hệ phương trình:

\[
ax+b=u
\]

\[
ay+b=v
\]

có nghiệm duy nhất vì x-y khác 0 trong trường \(\mathbb{F}_p\):

\[
a=(u-v)(x-y)^{-1}
\]

\[
b=u-ax
\]

Do đó, ánh xạ là một-một và phủ lên toàn bộ \(\mathbb{F}_p^2\). Khi (a,b) được chọn đều, cặp (h(x),h(y)) cũng đều trên p² cặp giá trị.

Suy ra:

\[
\Pr[h(x)=u\land h(y)=v]=\frac1{p^2}
\]

với mọi u,v. Hai đầu ra độc lập và đều.

### 11.3. Xác suất va chạm

Có p cặp giá trị đường chéo (u,u) trong p² cặp đầu ra. Do đó:

\[
\Pr[h(x)=h(y)]=\frac{p}{p^2}=\frac1p
\]

Họ này thỏa điều kiện phổ dụng với m = p.

### 11.4. Phạm vi của xây dựng

Xây dựng trên yêu cầu khóa được mã hóa thành các phần tử phân biệt của \(\mathbb{F}_p\). Nếu không gian khóa có nhiều phần tử hơn p, cần chọn một trường đủ lớn hoặc có bước ánh xạ phù hợp mà vẫn bảo toàn tính chất cần chứng minh.

Không được lấy một công thức băm tùy ý rồi tuyên bố nó phổ dụng chỉ vì có tham số ngẫu nhiên. Cần chứng minh xác suất va chạm cho mọi cặp khóa phân biệt.

## 12. Băm phổ dụng không phải băm mật mã

Băm phổ dụng được thiết kế để cung cấp bảo đảm xác suất cho cấu trúc dữ liệu và phân tích thuật toán. Nó không tự động cung cấp các thuộc tính bảo mật như:

- Khó tìm tiền ảnh.
- Khó tìm va chạm trước một đối thủ tính toán bị giới hạn.
- Kháng tấn công phân tích mật mã.
- Không tiết lộ thông tin về khóa.
- Chống giả mạo thông điệp.

Một họ phổ dụng có thể có hàm được mô tả đơn giản và dễ phân tích. Điều đó không làm nó trở thành hàm băm mật mã.

### 12.1. Mục tiêu khác nhau

| Băm phổ dụng | Băm mật mã |
|---|---|
| Kiểm soát xác suất va chạm cho cặp khóa cố định | Kháng các tấn công tìm tiền ảnh/va chạm theo mô hình bảo mật |
| Phục vụ phân tích bảng băm và cấu trúc dữ liệu | Phục vụ toàn vẹn, chữ ký, xác thực và ứng dụng bảo mật |
| Thường chọn hàm ngẫu nhiên từ họ đã chứng minh | Dùng thiết kế mật mã và giả định an toàn riêng |
| Cận xác suất toán học theo phân bố chọn hàm | Bảo đảm tính toán và mô hình đối thủ mật mã |

Không nên dùng một kết quả universal hashing làm bằng chứng rằng dữ liệu được bảo vệ trước đối thủ.

## 13. Mô hình đối thủ và thời điểm chọn khóa

Bảo đảm phổ dụng cho một cặp x,y đã cố định trước khi chọn h. Thứ tự lựa chọn này quan trọng.

### 13.1. Đầu vào cố định trước khi chọn hàm

Giả sử tập S được xác định trước, sau đó thuật toán chọn h ngẫu nhiên từ H. Với mọi cặp khóa cố định trong S, xác suất va chạm không quá 1/m. Các cận kỳ vọng đã chứng minh áp dụng.

Tập S có thể có cấu trúc, không đều hoặc do một bên lựa chọn, miễn là bên đó không biết lựa chọn h khi quyết định các khóa.

### 13.2. Đối thủ biết hàm trước khi chọn khóa

Nếu đối thủ quan sát h rồi mới chọn khóa, đối thủ có thể tìm các khóa cùng bucket. Khi đó, cặp khóa không còn được cố định độc lập với h.

Ví dụ, với một hàm h đã biết từ U vào m bucket, nếu U đủ lớn thì có thể tìm nhiều khóa cùng một bucket. Xác suất va chạm theo lựa chọn h không còn là mô hình thích hợp cho một cặp được chọn sau khi quan sát h.

### 13.3. Đối thủ thích nghi

Trong hệ thống động, đối thủ có thể quan sát kết quả truy vấn hoặc trạng thái bảng rồi quyết định khóa tiếp theo. Nếu thông tin đó tiết lộ đủ về h, các lựa chọn tiếp theo có thể phụ thuộc vào h.

Khi đó, cần phân tích mô hình đối thủ thích nghi, lượng thông tin h bị lộ và cơ chế thay đổi seed hoặc hàm băm. Không được áp dụng máy móc cận cho tập khóa cố định.

### 13.4. Bảo mật và seed

Nếu seed hoặc tham số của h có thể bị lộ, một đối thủ có thể chọn đầu vào có chủ đích. Trong môi trường nhiều người dùng, cần xem xét cách tạo và bảo vệ seed, giới hạn quan sát và khả năng tái băm.

Đây là vấn đề thiết kế hệ thống và mô hình đối thủ. Tính phổ dụng của họ hàm là một thành phần toán học, không thay thế toàn bộ cơ chế chống tấn công.

## 14. Số va chạm, số bucket có nhiều khóa và bucket dài nhất

Ba đại lượng thường bị nhầm lẫn:

1. Số cặp va chạm C.
2. Số bucket có ít nhất hai khóa.
3. Độ dài lớn nhất của một bucket.

Nếu một bucket có k khóa, nó đóng góp:

\[
\binom{k}{2}
\]

cặp va chạm.

Vì vậy, một bucket có nhiều khóa tạo ra số cặp va chạm tăng theo bình phương k.

### 14.1. Quan hệ giữa số cặp và bucket dài

Gọi \(L_b\) là số khóa trong bucket b. Khi đó:

\[
C=\sum_{b=0}^{m-1}\binom{L_b}{2}
\]

Mỗi cặp va chạm thuộc đúng một bucket, nên tổng trên đếm mọi cặp đúng một lần.

Đẳng thức này cho thấy C đo tổng mức độ va chạm theo cặp, còn bucket dài nhất đo trường hợp tập trung cực đại.

### 14.2. Một cận đơn giản cho bucket dài nhất

Nếu bucket dài nhất có k khóa, bucket đó tạo ít nhất \(\binom{k}{2}\) cặp va chạm. Do đó:

\[
\binom{L_{\max}}2\le C
\]

Bất đẳng thức cho phép liên hệ L_max với C trong từng lần chọn h. Tuy nhiên, để lấy kỳ vọng của L_max từ kỳ vọng C, cần xử lý hàm căn và phân bố của C; không thể chỉ thay kỳ vọng vào một cách tùy ý.

### 14.3. Cận kỳ vọng không mô tả toàn bộ phân bố

Hai họ băm có thể cùng thỏa cận va chạm từng cặp nhưng phân bố các va chạm nhiều khóa khác nhau. Để có cận xác suất mạnh cho bucket dài nhất, thường cần thêm giả định như độc lập nhiều mức, giới hạn đuôi hoặc một cấu trúc họ hàm mạnh hơn.

## 15. Băm phổ dụng và open addressing

Với chaining, số khóa trong bucket trực tiếp quyết định số phần tử phải duyệt. Vì vậy, cận kỳ vọng độ dài bucket chuyển thành cận tìm kiếm tự nhiên.

Với open addressing, khi hai khóa có cùng bucket ban đầu, chuỗi probe của chúng còn phụ thuộc quy tắc probing. Các cụm ô đã chiếm có thể làm một thao tác cần nhiều lần thử, kể cả khi số cặp va chạm ban đầu không quá lớn.

### 15.1. Linear probing

Trong linear probing, nếu vị trí ban đầu đã bị chiếm, thuật toán kiểm tra các ô kế tiếp. Các khóa có vị trí ban đầu gần nhau có thể tạo cụm liên tiếp.

Chi phí tìm kiếm phụ thuộc:

- Hệ số tải.
- Phân bố vị trí băm ban đầu.
- Cách xử lý xóa và tombstone.
- Hình dạng cụm đã hình thành.
- Thứ tự chèn.

Cận phổ dụng cho một cặp va chạm không tự động kiểm soát toàn bộ các yếu tố đó.

### 15.2. Universal hashing không thay thế phân tích probing

Để chứng minh cận kỳ vọng cho open addressing, cần phân tích chính sách dò cụ thể. Một số kết quả yêu cầu giả định về tính độc lập bậc cao hoặc dùng mô hình băm ngẫu nhiên mạnh hơn.

Không nên lấy kết luận O(1+\alpha) cho chaining rồi áp dụng nguyên xi cho linear probing.

## 16. Chọn lại hàm băm khi mở rộng bảng

Khi số khóa tăng, hệ số tải có thể vượt ngưỡng. Một chiến lược là:

1. Cấp phát bảng có số bucket mới.
2. Chọn hàm h mới từ một họ phổ dụng.
3. Tính lại bucket cho từng khóa.
4. Chèn lại tất cả khóa vào bảng mới.
5. Thay bảng cũ sau khi quá trình hoàn tất.

### 16.1. Chi phí một lần tái băm

Nếu có n khóa, một lần tái băm thường cần O(n) phép tính hàm băm và chèn, giả sử mỗi thao tác bucket có chi phí hằng số hoặc kỳ vọng phù hợp.

Một thao tác chèn kích hoạt mở rộng có thể vì vậy rất đắt.

### 16.2. Tách chi phí va chạm và chi phí resize

Hai vấn đề cần phân tích riêng:

- Băm phổ dụng kiểm soát xác suất va chạm cho tập khóa cố định với số bucket m.
- Phân tích khấu hao kiểm soát tổng chi phí của nhiều lần mở rộng nếu capacity tăng theo một quy tắc thích hợp.

Không thể dùng cận va chạm để tự suy ra tổng chi phí tái băm. Cũng không thể dùng cận khấu hao của resize để chứng minh phân bố bucket tốt.

### 16.3. Chọn hàm mới

Nếu chọn lại h độc lập khi mở rộng, ta cần xác định tập khóa hiện tại có được chọn độc lập với hàm mới hay không. Nếu tập khóa được hình thành dựa trên các hàm cũ nhưng h mới độc lập với lịch sử, có thể phân tích điều kiện theo tập khóa hiện tại rồi áp dụng bảo đảm cho h mới.

Nếu việc chọn h mới phụ thuộc dữ liệu hoặc thông tin đã quan sát theo cách làm lộ kết quả, cần mô hình hóa rõ hơn.

## 17. Ví dụ tổng hợp: bảng băm với chaining

Giả sử:

- Có n = 1.000 khóa phân biệt.
- Bảng có m = 500 bucket.
- Chọn h từ họ phổ dụng.
- Tập khóa được cố định trước khi chọn h.

Hệ số tải:

\[
\alpha=\frac{1000}{500}=2
\]

### 17.1. Độ dài bucket của một khóa đã lưu

Với khóa x cố định:

\[
\mathbb{E}[L_x]
\le1+\frac{999}{500}
=2.998
\]

Do đó, số phần tử trong bucket chứa x có kỳ vọng nhỏ hơn 3 theo cận này.

### 17.2. Độ dài bucket cho truy vấn không thành công

Với q cố định không thuộc tập khóa:

\[
\mathbb{E}[L_q]\le\frac{1000}{500}=2
\]

Truy vấn không thành công phải duyệt toàn bộ bucket, nên số kiểm tra khóa kỳ vọng bị chặn bởi 2 theo mô hình đếm phần tử.

### 17.3. Số cặp va chạm kỳ vọng

Có:

\[
\binom{1000}{2}=499500
\]

cặp khóa. Vì vậy:

\[
\mathbb{E}[C]\le\frac{499500}{500}=999
\]

Cận này không mâu thuẫn với độ dài bucket của một khóa nhỏ. Tổng số cặp va chạm cộng trên toàn bộ bảng có thể lớn, trong khi bucket chứa một khóa cố định vẫn có độ dài kỳ vọng hằng số.

### 17.4. Vì sao hai cận có vẻ khác nhau?

- C là tổng trên gần n²/2 cặp.
- L_x chỉ xét n-1 cặp có chung đầu mút x.

Do đó, cận của C có bậc O(n²/m), còn cận L_x có bậc O(1+n/m). Chúng đo hai đại lượng khác nhau.

## 18. Những điều kiện cần ghi trong một chứng minh

Một chứng minh băm phổ dụng nên nêu rõ:

- Không gian khóa U.
- Số bucket m.
- Họ hàm H và phân bố chọn h.
- Tính chất va chạm của mọi cặp khóa phân biệt.
- Tập khóa S có được cố định trước khi chọn h không.
- Đại lượng đang đếm: số cặp va chạm, độ dài bucket hay chi phí truy vấn.
- Cấu trúc xử lý va chạm là chaining hay open addressing.
- Kỳ vọng lấy theo lựa chọn hàm nào.
- Có tính chi phí tái băm hoặc cấp phát hay không.

Nếu bỏ các điều kiện này, một kết luận có thể bị hiểu rộng hơn phạm vi chứng minh.

## 19. Quy trình phân tích băm phổ dụng

Khi cần phân tích một bảng băm bằng băm phổ dụng, thực hiện theo trình tự:

1. Xác định tập khóa U và tập khóa hiện tại S.
2. Ghi số khóa n và số bucket m.
3. Xác định họ hàm H cùng phân bố chọn h.
4. Kiểm tra định nghĩa phổ dụng cho mọi cặp x khác y.
5. Với mỗi cặp, tạo biến chỉ báo va chạm \(I_{xy}\).
6. Viết tổng số cặp va chạm \(C=\sum I_{xy}\).
7. Áp dụng tính tuyến tính để tính \(\mathbb{E}[C]\).
8. Nếu quan tâm bucket chứa một khóa x, viết \(L_x=1+\sum_{y\ne x}I_{xy}\).
9. Nếu quan tâm truy vấn q không có trong bảng, viết \(L_q=\sum_yI_{qy}\).
10. Chuyển cận độ dài bucket thành chi phí chaining.
11. Nếu cần xác suất có va chạm hoặc có nhiều va chạm, dùng union bound hoặc Markov.
12. Không giả định độc lập giữa các biến chỉ báo nếu chưa chứng minh.
13. Kiểm tra thời điểm đối thủ chọn khóa và thời điểm hàm h được tiết lộ.
14. Phân tích riêng probing nếu dùng open addressing.
15. Phân tích riêng resize và chi phí khấu hao nếu bảng động.
16. Nêu rõ giới hạn của kết quả và mô hình xác suất.

## 20. Những lỗi thường gặp

1. **Nhầm băm phổ dụng với mọi khóa được phân bố đều.** Băm phổ dụng ngẫu nhiên hóa hàm và bảo đảm xác suất cho cặp khóa cố định.
2. **Cho rằng không có va chạm.** Định nghĩa chỉ giới hạn xác suất va chạm, không loại bỏ va chạm.
3. **Đếm một bucket có k khóa là k va chạm.** Số cặp va chạm là \(\binom{k}{2}\).
4. **Quên số cặp khóa.** Có \(\binom n2\) cặp không thứ tự, không phải n² cặp.
5. **Cộng xác suất rồi giả định các biến chỉ báo độc lập.** Tính tuyến tính của kỳ vọng không cần độc lập.
6. **Dùng cận kỳ vọng như bảo đảm cho mọi lần chọn h.** Một số hàm được chọn vẫn có thể gây nhiều va chạm.
7. **Nhầm số cặp va chạm với bucket dài nhất.** Hai đại lượng liên quan nhưng không giống nhau.
8. **Dùng cận cho khóa cố định để kết luận cho khóa được chọn sau khi thấy h.** Thứ tự thông tin của đối thủ rất quan trọng.
9. **Tách kỳ vọng của tích mà không kiểm tra độc lập.** Cần phân tích phân bố chung hoặc điều kiện phù hợp.
10. **Áp dụng kết quả chaining cho open addressing.** Chi phí probing cần phân tích riêng.
11. **Gọi một hàm băm là phổ dụng chỉ vì có seed ngẫu nhiên.** Phải chứng minh xác suất va chạm cho mọi cặp phân biệt.
12. **Nhầm băm phổ dụng với băm mật mã.** Hai mục tiêu và bảo đảm khác nhau.
13. **Bỏ qua hệ số tải.** Chi phí chaining kỳ vọng phụ thuộc n/m.
14. **Gộp chi phí resize vào cận va chạm.** Tái băm cần một phân tích riêng, có thể dùng khấu hao.
15. **Giả định độc lập toàn bộ từ độc lập từng cặp.** Hai khái niệm khác nhau.
16. **Không nêu phân bố chọn hàm.** Xác suất va chạm phụ thuộc quy tắc lấy mẫu h từ H.

## 21. Bài tập tự kiểm tra

### Bài 1: Định nghĩa phổ dụng

Một họ hàm ánh xạ U vào m bucket. Điều kiện phổ dụng chuẩn cho một cặp khóa x khác y là gì?

**Đáp án:**

\[
\Pr_{h\sim H}[h(x)=h(y)]\le\frac1m
\]

Xác suất lấy theo việc chọn h từ họ H.

### Bài 2: Số cặp khóa

Có n = 8 khóa phân biệt. Có bao nhiêu cặp không thứ tự cần xét?

**Đáp án:**

\[
\binom82=\frac{8\cdot7}{2}=28
\]

### Bài 3: Số va chạm kỳ vọng

Có n = 8 khóa và m = 16 bucket, họ băm phổ dụng. Cận kỳ vọng số cặp va chạm là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[C]\le\binom82\frac1{16}
=\frac{28}{16}=1.75
\]

### Bài 4: Độ dài bucket của khóa đã lưu

Có n khóa và m bucket. Cận kỳ vọng độ dài bucket chứa khóa x cố định là gì?

**Đáp án:**

\[
\mathbb{E}[L_x]\le1+\frac{n-1}{m}
\]

Một đơn vị là chính khóa x; các khóa còn lại được tính bằng biến chỉ báo va chạm.

### Bài 5: Truy vấn không thành công

Với q cố định không thuộc tập S gồm n khóa, cận kỳ vọng số khóa trong bucket h(q) là gì?

**Đáp án:**

\[
\mathbb{E}[L_q]\le\frac nm
\]

### Bài 6: Hệ số tải

Bảng có 2.400 khóa và 800 bucket. Tính hệ số tải và cận độ dài bucket của một khóa cố định.

**Đáp án:**

\[
\alpha=\frac{2400}{800}=3
\]

\[
\mathbb{E}[L_x]\le1+\frac{2399}{800}<4
\]

### Bài 7: Xác suất có va chạm

Nếu \(\mathbb{E}[C]\le0.2\), cận Markov đơn giản cho xác suất có ít nhất một cặp va chạm là bao nhiêu?

**Đáp án:**

Vì C là số nguyên không âm:

\[
P(C\ge1)\le\mathbb{E}[C]\le0.2
\]

### Bài 8: Có cần độc lập?

Khi tính kỳ vọng tổng số cặp va chạm bằng tổng kỳ vọng các biến chỉ báo, có cần các biến chỉ báo độc lập không?

**Đáp án:**

Không. Tính tuyến tính của kỳ vọng đúng cả khi các biến phụ thuộc.

### Bài 9: Ba khóa cùng bucket

Một bucket chứa ba khóa phân biệt. Nó đóng góp bao nhiêu cặp va chạm?

**Đáp án:**

\[
\binom32=3
\]

Các cặp là khóa thứ nhất với thứ hai, thứ nhất với thứ ba và thứ hai với thứ ba.

### Bài 10: Độc lập từng cặp

Một họ có đầu ra h(x), h(y) độc lập và đều trên m bucket với mọi x khác y. Xác suất va chạm là bao nhiêu?

**Đáp án:**

\[
P(h(x)=h(y))=\sum_{b=0}^{m-1}\frac1m\frac1m
=\frac1m
\]

### Bài 11: Chọn khóa sau khi biết hàm

Vì sao bảo đảm phổ dụng cho một cặp khóa cố định không tự động áp dụng khi đối thủ chọn cặp khóa sau khi quan sát h?

**Đáp án:**

Khi đó cặp khóa phụ thuộc vào h. Giả định cặp được cố định độc lập với việc chọn hàm không còn đúng; đối thủ có thể tìm các khóa cùng bucket của hàm đã biết.

### Bài 12: Chaining và probing

Cận kỳ vọng độ dài bucket O(1+n/m) trực tiếp hỗ trợ phân tích cấu trúc nào?

**Đáp án:**

Chaining, vì tìm kiếm duyệt các khóa trong bucket. Với open addressing, số lần probe còn phụ thuộc quy tắc dò và cụm ô đã chiếm, nên cần chứng minh riêng.

### Bài 13: Tái băm

Băm phổ dụng có tự chứng minh tổng chi phí của nhiều lần mở rộng bảng là O(n) không?

**Đáp án:**

Không. Nó kiểm soát xác suất va chạm cho một bảng với m bucket. Chi phí cấp phát và di chuyển khóa khi mở rộng cần phân tích riêng, thường dùng phân tích khấu hao.

### Bài 14: Họ affine

Trên trường hữu hạn \(\mathbb{F}_p\), chọn a,b đều và độc lập rồi đặt h(x)=ax+b mod p. Với hai khóa phân biệt, vì sao cặp đầu ra phân bố đều?

**Đáp án:**

Hệ phương trình ax+b=u và ay+b=v có nghiệm duy nhất cho mọi u,v vì x-y khác 0 và có nghịch đảo trong trường. Do ánh xạ từ (a,b) sang (u,v) là song ánh, cặp đầu ra đều trên p² khả năng.

## 22. Kết luận về băm phổ dụng và số va chạm kỳ vọng

Băm phổ dụng chọn ngẫu nhiên một hàm từ họ H sao cho với mọi cặp khóa phân biệt cố định, xác suất hai khóa cùng bucket không vượt quá 1/m. Tính chất này không loại bỏ va chạm và không bảo đảm từng hàm được chọn đều tốt; nó kiểm soát xác suất va chạm theo mô hình đã xác định.

Bằng cách gán một biến chỉ báo cho mỗi cặp khóa và dùng tính tuyến tính của kỳ vọng, ta có:

\[
\mathbb{E}[C]\le\binom n2\frac1m
\]

Không cần các biến chỉ báo va chạm độc lập. Tương tự, với một khóa đã lưu x cố định, độ dài bucket kỳ vọng không quá \(1+(n-1)/m\); với truy vấn q cố định không có trong bảng, số khóa trong bucket của q kỳ vọng không quá n/m. Với chaining và hệ số tải hằng số, các cận này cho chi phí tìm kiếm kỳ vọng O(1).

Cần phân biệt số cặp va chạm, độ dài bucket, bucket dài nhất và số lần probe. Bảo đảm cho chaining không tự động áp dụng cho open addressing. Bảo đảm cũng phụ thuộc thứ tự chọn khóa và hàm băm: tập khóa phải được cố định độc lập với hàm được chọn nếu muốn áp dụng trực tiếp định nghĩa phổ dụng. Khi bảng mở rộng, chi phí tái băm cần phân tích riêng.

Một phân tích tốt luôn nêu họ hàm, phân bố chọn hàm, tập khóa, số bucket, đại lượng đang đếm và mô hình đối thủ. Nhờ vậy, kết quả kỳ vọng có thể được diễn giải đúng phạm vi và dùng làm cơ sở chọn cấu trúc dữ liệu.

