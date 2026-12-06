# Chặn chiều cao của cấu trúc ngẫu nhiên ở mức định hướng

Nhiều cấu trúc dữ liệu dùng ngẫu nhiên để tạo ra hình dạng cân bằng mà không cần duy trì cân bằng bằng các phép quay hay tái cấu trúc phức tạp. Skip list là một ví dụ: mỗi phần tử được đưa lên các tầng cao hơn theo những lần tung đồng xu độc lập. Cấu trúc có thể có chiều cao ngẫu nhiên, nhưng ta vẫn muốn bảo đảm rằng chiều cao đó không vượt quá một mức quá lớn so với số phần tử.

Một cách phân tích hiệu quả là tìm **cận trên một phía** cho xác suất chiều cao vượt ngưỡng. Ta không cần biết chính xác phân phối của chiều cao cực đại; chỉ cần chặn xác suất từng phần tử đạt đến một tầng cao, rồi dùng **bất đẳng thức hợp** (union bound) để chặn xác suất có ít nhất một phần tử đạt tầng đó. Từ cận này, ta chọn ngưỡng theo số phần tử \(n\) và xác suất thất bại mục tiêu \(\delta\).

Bài học này dùng skip list làm mô hình chính để suy ra cận \(O(\log n+\log(1/\delta))\) cho chiều cao với xác suất ít nhất \(1-\delta\), tính thêm kỳ vọng của chiều cao cực đại và giải thích cách chọn tham số xác suất thăng tầng. Sau đó, ta tổng quát hóa lập luận cho các cấu trúc có đuôi chiều cao giảm theo hàm mũ, phân biệt cận trên với cận dưới, và chỉ ra giới hạn khi muốn suy luận thời gian tìm kiếm hoặc áp dụng kết quả cho cây ngẫu nhiên khác.

## 1. Chiều cao ngẫu nhiên và mục tiêu của cận một phía

Với một cấu trúc dữ liệu dạng nhiều tầng hoặc dạng cây, **chiều cao** mô tả số tầng hoặc số cạnh trên đường đi dài nhất, tùy quy ước. Chiều cao ảnh hưởng đến số bước phải đi theo chiều dọc khi tìm kiếm, cập nhật hoặc duyệt cấu trúc.

Nếu cấu trúc được tạo bằng lựa chọn ngẫu nhiên, chiều cao là một biến ngẫu nhiên \(H_n\), trong đó \(n\) là số phần tử. Ta thường muốn chứng minh:

\[
P(H_n\ge h)\le\delta
\]

với một ngưỡng \(h\) đủ nhỏ và một xác suất lỗi \(\delta\) đủ thấp.

Đây là một **cận đuôi trên**: nó chặn xác suất chiều cao vượt ngưỡng. Phát biểu tương đương là:

\[
P(H_n<h)\ge1-\delta.
\]

Khi \(\delta\) nhỏ, ta nói cận đúng với xác suất cao (with high probability, viết tắt w.h.p.). Cần luôn nêu rõ \(\delta\) phụ thuộc vào \(n\) như thế nào. Chẳng hạn, \(\delta=n^{-c}\) với hằng số \(c>0\) cho một bảo đảm mạnh khi \(n\) tăng.

Một cận chiều cao không tự động là cận cho mọi khía cạnh của cấu trúc. Nó trực tiếp giới hạn số tầng hoặc độ sâu dọc; để suy ra thời gian tìm kiếm, còn phải phân tích số bước ngang ở từng tầng.

## 2. Mô hình skip list

Skip list lưu các khóa đã sắp xếp ở tầng cơ sở. Mỗi nút xuất hiện ở tầng 0. Khi tạo nút, ta liên tiếp tung đồng xu:

- Với xác suất \(p\), nút được thăng lên thêm một tầng.
- Với xác suất \(1-p\), quá trình thăng tầng dừng lại.

Các lần tung đồng xu độc lập. Mỗi nút dùng một chuỗi lựa chọn ngẫu nhiên riêng, độc lập với các nút khác.

Gọi \(L_i\) là số lần nút thứ \(i\) được thăng lên khỏi tầng cơ sở. Khi đó:

\[
L_i\in\{0,1,2,\ldots\}.
\]

Nếu \(L_i=0\), nút chỉ có ở tầng 0. Nếu \(L_i=3\), nút có mặt ở các tầng 0, 1, 2 và 3.

Với một số nguyên \(h\ge0\), để \(L_i\ge h\), nút phải thắng liên tiếp ít nhất \(h\) lần tung đồng xu đầu tiên. Vì mỗi lần thắng có xác suất \(p\):

\[
\boxed{P(L_i\ge h)=p^h.}
\]

Đây là đuôi hình học của chiều cao một nút. Từ đây, ta sẽ suy ra cận cho chiều cao cực đại của toàn bộ skip list.

## 3. Chiều cao cực đại

Với \(n\) nút, định nghĩa số lần thăng tầng lớn nhất:

\[
H_n=\max_{1\le i\le n}L_i.
\]

Theo quy ước này, tầng cao nhất có chỉ số \(H_n\), còn tổng số tầng được đánh số từ 0 là \(H_n+1\). Một số tài liệu gọi \(H_n+1\) là chiều cao; sự khác nhau chỉ là một đơn vị và không làm đổi bậc tiệm cận.

Sự kiện \(H_n\ge h\) có nghĩa là **ít nhất một** trong \(n\) nút được thăng lên từ \(h\) tầng trở lên:

\[
\{H_n\ge h\}
=\bigcup_{i=1}^{n}\{L_i\ge h\}.
\]

Ta cần chặn xác suất của hợp các sự kiện này.

## 4. Bất đẳng thức hợp

Với các sự kiện bất kỳ \(A_1,\ldots,A_n\), bất đẳng thức hợp cho:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
\]

Đẳng thức không được bảo đảm vì các sự kiện có thể chồng lấn. Điểm hữu ích là bất đẳng thức này **không yêu cầu các sự kiện độc lập**.

Áp dụng với \(A_i=\{L_i\ge h\}\):

\[
\begin{aligned}
P(H_n\ge h)
&=P\left(\bigcup_{i=1}^{n}\{L_i\ge h\}\right)\\
&\le\sum_{i=1}^{n}P(L_i\ge h)\\
&=\sum_{i=1}^{n}p^h\\
&=np^h.
\end{aligned}
\]

Vì xác suất không thể lớn hơn 1, ta có cận:

\[
\boxed{P(H_n\ge h)\le\min(1,np^h).}
\]

Đây là cận trên một phía quan trọng nhất của bài học. Ta đã chuyển đuôi hình học \(p^h\) của một nút thành cận \(np^h\) cho chiều cao cực đại của \(n\) nút.

### 4.1. Vì sao không cần độc lập trong bước này?

Bất đẳng thức hợp chỉ cộng xác suất của từng sự kiện. Do đó, để chứng minh cận trên \(np^h\), chỉ cần biết:

\[
P(L_i\ge h)\le p^h
\]

cho từng nút. Các chiều cao nút có thể phụ thuộc nhau mà cận hợp vẫn đúng.

Trong skip list chuẩn, các lựa chọn thăng tầng thường được tạo độc lập. Tính độc lập sẽ hữu ích khi tính phân phối chính xác hoặc chứng minh cận dưới cho chiều cao cực đại, nhưng không cần thiết cho cận trên vừa suy ra.

## 5. Chọn ngưỡng theo xác suất lỗi mục tiêu

Ta muốn:

\[
P(H_n\ge h)\le\delta.
\]

Từ cận hợp, điều kiện đủ là:

\[
np^h\le\delta.
\]

Với \(0<p<1\), lấy logarit:

\[
h\ln p\le\ln(\delta/n).
\]

Vì \(\ln p<0\), khi chia hai vế cho \(\ln p\), chiều bất đẳng thức đổi:

\[
h\ge\frac{\ln(n/\delta)}{\ln(1/p)}.
\]

Đặt:

\[
\log_{1/p}x=\frac{\ln x}{\ln(1/p)},
\]

ta thu được điều kiện:

\[
\boxed{
h\ge\log_{1/p}\left(\frac{n}{\delta}\right).
}
\]

Chọn số nguyên:

\[
\boxed{
h=\left\lceil\log_{1/p}\left(\frac{n}{\delta}\right)\right\rceil
}
\]

thì:

\[
P(H_n\ge h)\le\delta
\]

và:

\[
\boxed{P(H_n<h)\ge1-\delta.}
\]

Đây là cận chiều cao theo mức tin cậy mong muốn. Nó cho thấy chiều cao cần thiết tăng theo logarit của số phần tử và logarit nghịch đảo của xác suất lỗi.

## 6. Diễn giải bậc tiệm cận

Từ công thức ngưỡng:

\[
h=O\left(\log_{1/p}n+\log_{1/p}(1/\delta)\right).
\]

Nếu \(p\) là hằng số nằm giữa 0 và 1, ta có:

\[
\boxed{h=O(\log n+\log(1/\delta)).}
\]

Một số trường hợp thường gặp:

- Nếu \(\delta=1/10\) là hằng số, \(h=O(\log n)\).
- Nếu \(\delta=1/n\), \(h=O(\log n)\), với hệ số lớn hơn so với khi \(\delta\) cố định.
- Nếu \(\delta=1/n^c\), với hằng số \(c>0\), \(h=O(\log n)\).
- Nếu muốn \(\delta=e^{-n}\), ngưỡng đủ theo cận này là \(O(n+\log n)\); yêu cầu xác suất lỗi cực nhỏ làm ngưỡng tăng đáng kể.

Vì thế, phát biểu “chiều cao là \(O(\log n)\) với xác suất cao” cần nói rõ mức xác suất cao. Chẳng hạn, chọn \(\delta=n^{-c}\) cho một \(c\) cố định sẽ cho:

\[
h\ge\log_{1/p}(n^{c+1})
=(c+1)\log_{1/p}n.
\]

## 7. Ví dụ số: một triệu nút, xác suất thăng tầng một nửa

Giả sử:

\[
n=10^6,\qquad p=\frac12,\qquad\delta=10^{-9}.
\]

Ta cần:

\[
h\ge\log_2\left(\frac{10^6}{10^{-9}}\right)
=\log_2(10^{15})
\approx49.83.
\]

Chọn \(h=50\). Khi đó:

\[
\begin{aligned}
P(H_n\ge50)
&\le10^6\left(\frac12\right)^{50}\\
&\approx8.89\times10^{-10}\\
&<10^{-9}.
\end{aligned}
\]

Vậy với xác suất ít nhất \(1-10^{-9}\), không nút nào được thăng lên 50 tầng trở lên. Tầng cao nhất có chỉ số nhỏ hơn 50, theo quy ước \(H_n=\max_iL_i\).

Đây là một cận đủ. Nó không khẳng định xác suất thực tế bằng \(8.89\times10^{-10}\), cũng không nói rằng chiều cao thường xuyên gần 50. Cận trên được thiết kế để bảo đảm xác suất vượt ngưỡng không quá mức đã chọn.

## 8. Cận kỳ vọng của chiều cao cực đại

Ngoài xác suất vượt một ngưỡng, ta có thể chặn kỳ vọng:

\[
\mathbb{E}[H_n].
\]

Với biến nguyên không âm \(H_n\), công thức tổng đuôi là:

\[
\mathbb{E}[H_n]
=\sum_{h=1}^{\infty}P(H_n\ge h).
\]

Từ bất đẳng thức hợp:

\[
P(H_n\ge h)\le\min(1,np^h).
\]

Chọn:

\[
r=\left\lceil\log_{1/p}n\right\rceil.
\]

Với \(h\le r\), dùng cận đơn giản \(P(H_n\ge h)\le1\). Với \(h>r\), dùng \(np^h\):

\[
\begin{aligned}
\mathbb{E}[H_n]
&\le r+\sum_{h=r+1}^{\infty}np^h\\
&=r+n\frac{p^{r+1}}{1-p}.
\end{aligned}
\]

Do \(r\ge\log_{1/p}n\), ta có \(p^r\le1/n\), nên:

\[
n\frac{p^{r+1}}{1-p}
\le\frac{p}{1-p}.
\]

Vì vậy:

\[
\boxed{
\mathbb{E}[H_n]
\le\left\lceil\log_{1/p}n\right\rceil
+\frac{p}{1-p}.
}
\]

Với \(p\) cố định, kỳ vọng chiều cao cực đại là \(O(\log n)\). Nếu tính số tầng thay vì số lần thăng tầng, cộng thêm 1.

## 9. Cận dưới để hiểu quy mô chiều cao

Cận trên cho biết chiều cao hiếm khi vượt một ngưỡng. Để thấy ngưỡng logarit phản ánh đúng quy mô, ta có thể dùng tính độc lập giữa chiều cao các nút trong skip list chuẩn.

Với mỗi nút:

\[
P(L_i<h)=1-p^h.
\]

Nếu các chiều cao độc lập:

\[
\begin{aligned}
P(H_n<h)
&=P(L_1<h,\ldots,L_n<h)\\
&=(1-p^h)^n\\
&\le e^{-np^h},
\end{aligned}
\]

trong đó dùng \(1-u\le e^{-u}\).

Chọn \(h=\lfloor\log_{1/p}n\rfloor\), ta có \(p^h\ge1/n\), nên:

\[
P(H_n<h)\le e^{-1}.
\]

Suy ra:

\[
P(H_n\ge h)\ge1-e^{-1}.
\]

Với xác suất ít nhất khoảng 0,632, chiều cao đạt ít nhất một mức có bậc \(\log_{1/p}n\). Đây là một cận dưới với xác suất hằng số, cho thấy chiều cao cực đại thực sự có quy mô logarit trong mô hình này.

Kết quả cận dưới dùng giả định độc lập giữa các chiều cao nút. Cận trên ở các phần trước không cần giả định đó. Hai lập luận có mục đích khác nhau và không nên tráo đổi điều kiện.

## 10. Một định lý tổng quát cho chiều cao cực đại

Skip list chỉ là một ví dụ. Giả sử có \(n\) đối tượng với các đại lượng chiều cao ngẫu nhiên \(X_1,\ldots,X_n\), và tồn tại \(0<q<1\) sao cho:

\[
\forall i,\forall h\ge0,\qquad
P(X_i\ge h)\le q^h.
\]

Định nghĩa:

\[
M_n=\max_{1\le i\le n}X_i.
\]

Theo bất đẳng thức hợp:

\[
\boxed{P(M_n\ge h)\le nq^h.}
\]

Do đó, với:

\[
h=\left\lceil\log_{1/q}(n/\delta)\right\rceil,
\]

ta có:

\[
P(M_n<h)\ge1-\delta.
\]

Định lý này không yêu cầu các \(X_i\) độc lập. Nó chỉ yêu cầu cận đuôi riêng lẻ giảm theo hàm mũ.

### 10.1. Ý nghĩa của đuôi hàm mũ

Điều kiện \(P(X_i\ge h)\le q^h\) nói rằng mỗi bước tăng chiều cao làm xác suất đạt mức đó giảm theo một hệ số không đổi. Khi có \(n\) đối tượng, số đối tượng tạo ra cơ hội cho một chiều cao lớn tăng tuyến tính theo \(n\). Cần tăng \(h\) theo logarit của \(n\) để bù lại số cơ hội đó.

Đây là mẫu lập luận thường gặp trong xác suất tổ hợp:

1. Xác định sự kiện xấu ở một đối tượng.
2. Chặn xác suất sự kiện xấu tại đối tượng đó.
3. Đếm số đối tượng có thể gây ra sự kiện.
4. Dùng bất đẳng thức hợp.
5. Chọn ngưỡng để tổng xác suất không vượt \(\delta\).

## 11. Chọn xác suất thăng tầng \(p\)

Tham số \(p\) ảnh hưởng đến cả chiều cao và số nút xuất hiện ở các tầng trên.

- \(p\) nhỏ: xác suất một nút được thăng tầng giảm nhanh, chiều cao cực đại thường thấp hơn, nhưng các tầng cao thưa hơn và khoảng cách ngang giữa nút cao có thể lớn.
- \(p\) lớn: nhiều nút được thăng tầng, các tầng trên dày hơn và chiều cao cực đại tăng theo cơ số \(1/p\).

Từ cận:

\[
h\approx\frac{\ln(n/\delta)}{\ln(1/p)},
\]

ta thấy khi \(p\) tăng gần 1, \(\ln(1/p)\) tiến về 0 và cận chiều cao tăng. Khi \(p\) giảm, cận chiều cao giảm.

Tuy nhiên, chọn \(p\) rất nhỏ không nhất thiết làm tìm kiếm nhanh hơn. Một tầng quá thưa có thể buộc thuật toán đi qua nhiều nút ở tầng thấp trước khi đến vị trí cần tìm. Vì vậy, cần đánh giá đồng thời chiều cao, số bước ngang, bộ nhớ con trỏ và chi phí cập nhật.

Trong triển khai phổ biến, \(p=1/2\) là lựa chọn cân bằng đơn giản: mỗi tầng có số nút kỳ vọng bằng khoảng một nửa tầng ngay dưới. Nhưng lựa chọn tối ưu phụ thuộc mô hình chi phí và workload.

## 12. Số nút kỳ vọng ở mỗi tầng

Gọi \(N_h\) là số nút được thăng lên ít nhất \(h\) tầng. Ta có thể viết:

\[
N_h=\sum_{i=1}^{n}I_i^{(h)},
\]

trong đó \(I_i^{(h)}=1\) nếu nút \(i\) đạt tầng \(h\), và bằng 0 nếu không.

Vì:

\[
\mathbb{E}[I_i^{(h)}]=p^h,
\]

tính tuyến tính của kỳ vọng cho:

\[
\boxed{\mathbb{E}[N_h]=np^h.}
\]

Không cần độc lập để tính kỳ vọng của tổng. Khi \(np^h\) nhỏ hơn 1, số nút kỳ vọng ở tầng đó nhỏ hơn một. Đây là trực giác cho việc chiều cao cực đại thường xuất hiện quanh mức:

\[
h\approx\log_{1/p}n.
\]

Lưu ý: kỳ vọng số nút ở tầng \(h\) nhỏ hơn một không có nghĩa tầng đó chắc chắn rỗng. Cận xác suất rỗng hoặc có ít nhất một nút cần được suy ra riêng.

## 13. Từ chiều cao đến thời gian tìm kiếm

Trong skip list, tìm kiếm bắt đầu ở tầng cao nhất, đi ngang đến khi bước tiếp theo vượt khóa cần tìm, rồi đi xuống một tầng. Số bước dọc không vượt quá số tầng. Vì vậy, cận chiều cao giới hạn phần di chuyển dọc của đường tìm kiếm.

Nhưng thời gian tìm kiếm còn gồm số bước ngang. Một skip list có chiều cao \(O(\log n)\) vẫn có thể tìm kiếm chậm nếu một tầng có khoảng trống rất dài và thuật toán phải quét nhiều nút ngang.

Trong mô hình skip list chuẩn, số lần thăng tầng có phân phối hình học. Khoảng cách giữa các nút xuất hiện ở tầng cao hơn có kỳ vọng hữu hạn, phụ thuộc \(p\). Phân tích kỳ vọng chuẩn kết hợp:

- \(O(\log_{1/p}n)\) tầng kỳ vọng.
- Số bước ngang kỳ vọng \(O(1/p)\) ở mỗi tầng theo mô hình tìm kiếm chuẩn.

Do đó, với \(p\) cố định:

\[
\mathbb{E}[T_{\text{search}}]=O(\log n).
\]

Đây là kết quả về thời gian tìm kiếm kỳ vọng. Muốn chứng minh cận thời gian tìm kiếm với xác suất cao, cần thêm một phân tích đuôi cho tổng số bước ngang; chỉ dùng cận chiều cao là chưa đủ.

## 14. Chặn chiều cao không phải là chặn mọi đường đi trong mọi cây

Kết quả skip list dựa trên một mô hình rất cụ thể: chiều cao của từng nút có đuôi hình học. Không thể tự động áp dụng cùng công thức cho:

- Cây tìm kiếm nhị phân được tạo bởi thứ tự chèn ngẫu nhiên.
- Cây đệ quy ngẫu nhiên.
- Cây treap với thứ tự ưu tiên ngẫu nhiên.
- Cấu trúc phân cấp dùng một quy tắc thăng tầng khác.

Mỗi cấu trúc có cơ chế tạo chiều cao và quan hệ phụ thuộc riêng. Muốn dùng bất đẳng thức hợp, trước tiên phải chứng minh cận:

\[
P(\text{đối tượng }i\text{ có chiều cao}\ge h)\le q^h
\]

hoặc một cận đuôi tương đương. Nếu không có cận đó, công thức \(nq^h\) không có cơ sở.

Đối với cây tìm kiếm nhị phân ngẫu nhiên, chiều cao là kết quả của thứ tự chèn và quan hệ tổ tiên giữa các khóa. Không thể coi chiều cao các nút là các biến hình học độc lập như skip list.

## 15. Cận hợp có thể lỏng đến mức nào?

Bất đẳng thức hợp không tính đến sự chồng lấn giữa các sự kiện. Nếu nhiều nút cùng đạt tầng cao do một nguyên nhân chung, tổng xác suất riêng lẻ có thể lớn hơn đáng kể xác suất hợp thực tế.

Trong skip list, nếu chiều cao các nút độc lập, ta có công thức chính xác:

\[
P(H_n<h)=(1-p^h)^n,
\]

và:

\[
P(H_n\ge h)=1-(1-p^h)^n.
\]

Khi \(np^h\) nhỏ, khai triển gần đúng cho:

\[
1-(1-p^h)^n\approx np^h.
\]

Vì vậy, cận hợp khá sát ở vùng đuôi nhỏ. Khi \(np^h\) không nhỏ, cận \(np^h\) có thể vượt 1 và chỉ còn cận tầm thường 1.

Nếu cần xác suất chính xác hơn, có thể dùng công thức độc lập hoặc các bất đẳng thức tập trung phù hợp. Tuy nhiên, bất đẳng thức hợp thường đủ để chứng minh bậc tiệm cận và dễ áp dụng cho các cấu trúc có phụ thuộc.

## 16. Từ cận xác suất đến lựa chọn tham số vận hành

Giả sử hệ thống chấp nhận xác suất chiều cao vượt ngưỡng tối đa \(\delta\). Quy trình chọn tham số:

1. Xác định số phần tử tối đa \(n_{\max}\) mà cấu trúc có thể chứa.
2. Chọn xác suất thăng tầng \(p\) theo đánh đổi thời gian và bộ nhớ.
3. Chọn xác suất lỗi mục tiêu \(\delta\).
4. Tính:

   \[
   h=\left\lceil\log_{1/p}(n_{\max}/\delta)\right\rceil.
   \]

5. Cấp phát số tầng tối đa phù hợp hoặc xác định chính sách xử lý khi vượt ngưỡng.
6. Đánh giá chi phí số bước ngang và cập nhật, không chỉ chiều cao.
7. Kiểm tra bộ sinh ngẫu nhiên và tính độc lập của các quyết định thăng tầng.

Nếu cấu trúc có giới hạn số tầng cứng \(H_{\max}\), việc cắt chiều cao có thể làm thay đổi phân phối và bảo đảm của cấu trúc. Cần chứng minh riêng rằng giới hạn đó không làm hỏng tính đúng đắn hoặc hiệu năng cần thiết.

## 17. Ví dụ so sánh hai mức xác suất thăng tầng

Giả sử \(n=10^6\) và muốn \(\delta=10^{-6}\).

Với \(p=1/2\):

\[
h\ge\log_2(10^{12})\approx39.86,
\]

nên chọn \(h=40\).

Với \(p=1/4\):

\[
h\ge\log_4(10^{12})\approx19.93,
\]

nên chọn \(h=20\).

Cận chiều cao cho \(p=1/4\) thấp hơn theo số tầng, nhưng điều đó không tự động chứng minh cấu trúc nhanh hơn. Khi \(p=1/4\), khoảng cách ngang kỳ vọng giữa các nút được thăng lên tầng kế tiếp lớn hơn so với \(p=1/2\). Ta phải so sánh tổng chi phí dọc và ngang, số con trỏ mỗi nút và chi phí bộ nhớ.

## 18. Xử lý trường hợp số phần tử nhỏ hoặc rỗng

Các công thức logarit giả định \(n>0\) và \(0<\delta<1\).

- Nếu \(n=0\), cấu trúc rỗng và chiều cao có thể quy ước bằng 0 hoặc không xác định; cần nêu quy ước.
- Nếu \(n=1\), chiều cao là số lần thăng tầng của một nút và vẫn có đuôi \(p^h\).
- Nếu \(\delta\) gần 1, ngưỡng có thể rất nhỏ; cận xác suất khi đó không phải bảo đảm mạnh.
- Nếu \(\delta\) rất nhỏ, \(h\) tăng theo \(\log(1/\delta)\).

Trong thuật toán, cần xử lý riêng cấu trúc rỗng trước khi truy cập tầng cao nhất hoặc nút đầu tiên. Phân tích xác suất không thay thế các điều kiện biên trong cài đặt.

## 19. Mô phỏng để kiểm tra trực giác

Một mô phỏng đơn giản có thể tạo \(n\) chiều cao hình học độc lập, sau đó lấy cực đại:

~~~text
SIMULATE-MAX-HEIGHT(n, p):
    maximum = 0

    for i = 1 to n:
        level = 0
        while RANDOM() < p:
            level = level + 1
        maximum = max(maximum, level)

    return maximum
~~~

Lặp mô phỏng nhiều lần cho phép quan sát phân phối của \(H_n\), tần suất vượt ngưỡng và mức độ lỏng của cận \(np^h\).

Mô phỏng hữu ích để phát hiện lỗi cài đặt hoặc kiểm tra trực giác về hằng số. Nó không thay thế chứng minh: một sự kiện có xác suất rất nhỏ có thể không xuất hiện trong số lần mô phỏng hữu hạn.

Khi đo:

- Dùng các luồng ngẫu nhiên độc lập giữa các lần mô phỏng.
- Ghi rõ \(n,p,h\) và số lần lặp mô phỏng.
- So sánh tần suất quan sát với cận lý thuyết.
- Không kết luận xác suất bằng 0 chỉ vì chưa thấy lần vượt ngưỡng.

## 20. Các giả định của chứng minh

Trước khi sử dụng kết quả, cần kiểm tra:

| Giả định | Vai trò |
|---|---|
| Ở mỗi lần thử, xác suất thăng tầng bằng \(p\), độc lập qua các lần thử của một nút | Tạo đuôi hình học \(p^h\) |
| Các chiều cao nút độc lập với nhau | Cho công thức phân phối cực đại chính xác và cận dưới ở phần 9 |
| Có \(n\) nút được xét | Cho số sự kiện trong bất đẳng thức hợp |
| Chiều cao cực đại là \(\max_iL_i\) | Liên hệ sự kiện chiều cao với hợp các sự kiện nút |
| \(0<p<1\) | Bảo đảm đuôi giảm theo tầng |
| \(0<\delta<1\) | Xác định mức xác suất lỗi mục tiêu |

Độc lập giữa các nút không cần cho cận trên bằng bất đẳng thức hợp. Tuy nhiên, nó cần cho công thức phân phối chính xác và cận dưới ở phần 9.

## 21. Cách tổng quát hóa khi xác suất thăng tầng thay đổi

Nếu xác suất thăng tầng tại tầng \(j\) là \(p_j\), không còn một \(p\) cố định cho mọi tầng. Xác suất một nút đạt ít nhất \(h\) tầng là:

\[
P(L_i\ge h)=\prod_{j=0}^{h-1}p_j.
\]

Do đó:

\[
P(H_n\ge h)
\le n\prod_{j=0}^{h-1}p_j.
\]

Ta chọn \(h\) sao cho:

\[
n\prod_{j=0}^{h-1}p_j\le\delta.
\]

Nếu các \(p_j\) giảm đủ nhanh, chiều cao có thể thấp hơn mô hình xác suất thăng tầng cố định. Nhưng phải tính tích xác suất thực tế; không được thay bằng \(p^h\) nếu chưa có cận thống nhất \(p_j\le p\).

Nếu chỉ biết \(p_j\le p<1\) với mọi \(j\), ta có:

\[
\prod_{j=0}^{h-1}p_j\le p^h
\]

và có thể dùng lại cận \(np^h\).

## 22. Cận xác suất với mục tiêu theo quy mô đầu vào

Trong phân tích thuật toán, \(\delta\) thường được chọn như một hàm của \(n\):

### 22.1. Xác suất lỗi nghịch đảo đa thức

Chọn:

\[
\delta=n^{-c}
\]

với \(c>0\). Khi đó:

\[
h\ge(c+1)\log_{1/p}n.
\]

Chiều cao vẫn là \(O(\log n)\) với xác suất ít nhất \(1-n^{-c}\).

### 22.2. Xác suất lỗi nhỏ hơn mọi nghịch đảo đa thức cố định

Chọn:

\[
\delta=e^{-(\log n)^2}.
\]

Khi đó:

\[
h\ge
\log_{1/p}n+
\frac{(\log n)^2}{\ln(1/p)}.
\]

Ngưỡng tăng theo \(O((\log n)^2)\), mạnh hơn cận logarit khi yêu cầu xác suất lỗi rất nhỏ.

### 22.3. Xác suất lỗi mũ theo \(n\)

Nếu chọn \(\delta=e^{-cn}\) với \(c>0\), ngưỡng theo cận hợp là:

\[
h\ge
\frac{\ln n+cn}{\ln(1/p)}
=O(n).
\]

Đây là một bảo đảm rất mạnh nhưng có ngưỡng đủ lớn. Khi chọn mức tin cậy, phải cân bằng xác suất lỗi với tài nguyên dùng để dự phòng chiều cao.

## 23. Phân biệt ba loại phát biểu về chiều cao

| Phát biểu | Ý nghĩa |
|---|---|
| \(\mathbb{E}[H_n]=O(\log n)\) | Chiều cao trung bình theo phân phối ngẫu nhiên có bậc logarit |
| \(P(H_n\le c\log n)\ge1-\delta\) | Chiều cao không vượt ngưỡng logarit với xác suất ít nhất \(1-\delta\) |
| \(H_n=O(\log n)\) với xác suất cao | Cách viết tiệm cận; phải chỉ rõ cách \(\delta\) phụ thuộc \(n\) nếu cần mức tin cậy định lượng |

Kỳ vọng nhỏ không tự động cho một cận đuôi mạnh. Có thể dùng Markov để suy ra một cận xác suất từ kỳ vọng, nhưng cận thường lỏng. Trong skip list, ta có đuôi hình học của từng nút nên bất đẳng thức hợp cho cận trực tiếp và mạnh hơn.

## 24. Những lỗi thường gặp

- **Nhầm chiều cao một nút với chiều cao cực đại.** \(P(L_i\ge h)=p^h\) là xác suất cho một nút; phải xét tất cả \(n\) nút để chặn cực đại.
- **Quên nhân với \(n\).** Bất đẳng thức hợp cho \(P(H_n\ge h)\le np^h\), không chỉ \(p^h\).
- **Chọn sai cơ số logarit.** Với xác suất thăng tầng \(p\), cơ số phù hợp là \(1/p\): \(h\ge\log_{1/p}(n/\delta)\).
- **Không đổi chiều bất đẳng thức khi chia cho \(\ln p<0\).** Đây là lỗi dấu thường gặp khi giải theo \(h\).
- **Nghĩ bất đẳng thức hợp cần độc lập.** Cận trên không cần độc lập; chỉ cần các xác suất biên.
- **Dùng công thức chính xác \((1-p^h)^n\) khi chưa có độc lập giữa các nút.** Công thức đó cần giả định độc lập; cận hợp thì không.
- **Đồng nhất chiều cao với thời gian tìm kiếm.** Cận chiều cao giới hạn bước dọc, nhưng cần phân tích thêm số bước ngang.
- **Suy ra cận cho cây ngẫu nhiên khác từ skip list.** Phải chứng minh phân phối chiều cao riêng của cấu trúc đó.
- **Nói “với xác suất cao” mà không nêu \(\delta\).** Cần xác định mức lỗi theo \(n\).
- **Coi mô phỏng là chứng minh.** Thử nghiệm hữu hạn không thay thế cận xác suất.
- **Bỏ qua quy ước đếm tầng.** Chiều cao tính bằng số lần thăng tầng và số tầng thực tế lệch nhau một đơn vị.
- **Chọn \(p\) chỉ để giảm chiều cao.** Cần tính cả khoảng cách ngang, số con trỏ và chi phí bộ nhớ.

## 25. Quy trình chứng minh một cận chiều cao

Khi cần chặn chiều cao của một cấu trúc ngẫu nhiên, hãy đi theo các bước:

1. Định nghĩa chính xác chiều cao và quy ước đếm tầng.
2. Xác định các đối tượng riêng lẻ có thể tạo ra chiều cao cực đại.
3. Với một đối tượng, tính hoặc chặn \(P(X_i\ge h)\).
4. Kiểm tra giả định độc lập nào cần cho cận riêng lẻ.
5. Biểu diễn sự kiện cực đại vượt \(h\) thành hợp các sự kiện riêng.
6. Dùng bất đẳng thức hợp để có cận \(P(M_n\ge h)\).
7. Đặt cận đó không vượt \(\delta\) và giải theo \(h\).
8. Làm tròn ngưỡng về số nguyên phù hợp.
9. Nếu cần kỳ vọng, dùng công thức tổng đuôi.
10. Nếu muốn kết luận thời gian tìm kiếm, phân tích thêm chi phí ngang hoặc các bước khác.
11. Ghi rõ cận là kỳ vọng, xác suất cao hay worst-case tuyệt đối.

## 26. Bài tập tự kiểm tra

**Câu 1.** Trong skip list, xác suất một nút được thăng ít nhất \(h\) tầng là bao nhiêu?

**Đáp án:** \(p^h\), vì nút phải vượt qua \(h\) lần tung đồng xu độc lập, mỗi lần có xác suất thành công \(p\).

**Câu 2.** Nếu có \(n\) nút, cận hợp cho xác suất chiều cao cực đại ít nhất \(h\) là gì?

**Đáp án:** \(P(H_n\ge h)\le np^h\), hoặc chặt hơn về hình thức là \(\min(1,np^h)\).

**Câu 3.** Chọn \(h\) thế nào để xác suất vượt ngưỡng không quá \(\delta\)?

**Đáp án:** Chọn \(h\ge\log_{1/p}(n/\delta)\), thường lấy số nguyên bằng trần của biểu thức.

**Câu 4.** Vì sao cận trên bằng bất đẳng thức hợp không cần các chiều cao nút độc lập?

**Đáp án:** Bất đẳng thức hợp đúng với mọi tập sự kiện; nó chỉ cần xác suất của từng sự kiện riêng lẻ.

**Câu 5.** Vì sao cận chiều cao chưa đủ để kết luận thời gian tìm kiếm của skip list?

**Đáp án:** Chiều cao chỉ chặn số bước đi xuống theo tầng. Còn phải chặn số bước đi ngang ở mỗi tầng.

**Câu 6.** Nếu muốn xác suất lỗi \(\delta=n^{-c}\), chiều cao đủ theo cận hợp có bậc nào với \(p\) cố định?

**Đáp án:** \(h=O(\log n)\), cụ thể có thể chọn \(h\ge(c+1)\log_{1/p}n\).

**Câu 7.** Có thể áp dụng \(np^h\) trực tiếp cho chiều cao cây tìm kiếm nhị phân ngẫu nhiên không?

**Đáp án:** Không. Trước hết phải chứng minh cận đuôi \(p^h\) cho một đối tượng hoặc một sự kiện phù hợp trong mô hình cây đó; chiều cao các nút không có phân phối hình học độc lập như skip list.

---

Với skip list, chiều cao của một nút có đuôi hình học \(P(L_i\ge h)=p^h\). Chiều cao cực đại của \(n\) nút vượt ngưỡng \(h\) chỉ khi ít nhất một nút đạt đến tầng đó, nên bất đẳng thức hợp cho \(P(H_n\ge h)\le np^h\). Chọn \(h=\lceil\log_{1/p}(n/\delta)\rceil\) bảo đảm chiều cao nhỏ hơn \(h\) với xác suất ít nhất \(1-\delta\), và công thức tổng đuôi cho kỳ vọng \(O(\log n)\) khi \(p\) cố định. Cận trên này không cần độc lập giữa các nút, dù phân phối chính xác và cận dưới có thể cần giả định đó. Khi áp dụng kết quả, phải giữ đúng mô hình xác suất, quy ước chiều cao và phân biệt số tầng với thời gian tìm kiếm đầy đủ.
