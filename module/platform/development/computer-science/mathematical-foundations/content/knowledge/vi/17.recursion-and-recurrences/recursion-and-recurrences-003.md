# Giải truy hồi bằng khai triển lặp

Một phương trình truy hồi mô tả giá trị hiện tại thông qua những giá trị ở đầu vào nhỏ hơn. Ví dụ:

$$
T(n)=T(n-1)+3
$$

nói rằng chi phí ở kích thước \(n\) bằng chi phí ở kích thước \(n-1\), cộng thêm 3 đơn vị công việc. Muốn biết chi phí theo \(n\), ta cần loại dần các giá trị truy hồi ở vế phải.

**Khai triển lặp** là phương pháp liên tục thay công thức truy hồi vào chính nó, nhận ra mẫu sau một số lần thay, xác định lúc chạm điều kiện cơ sở rồi tính tổng phần công việc đã tích lũy.

Từ “lặp” ở đây chỉ việc lặp lại phép thế trong một lập luận toán học. Nó không có nghĩa là phải chuyển chương trình đệ quy thành chương trình dùng vòng lặp.

Sau bài học này, bạn có thể:

- Khai triển truy hồi giảm theo phép trừ hoặc phép chia.
- Viết công thức sau \(k\) lần thế và tìm đúng giá trị dừng của \(k\).
- Tính các tổng số học và hình học xuất hiện trong khai triển.
- Phân biệt số mức đệ quy với tổng lượng công việc.
- Xử lý điều kiện cơ sở, phép làm tròn và sự khác nhau giữa nghiệm chính xác với cận tiệm cận.

## 1. Đọc đủ một truy hồi trước khi giải

Một bài toán truy hồi cần nêu cả quy tắc và điều kiện cơ sở. Chẳng hạn:

$$
T(1)=2,
$$

$$
T(n)=T(n-1)+3\qquad(n\ge2).
$$

Nếu chỉ có dòng thứ hai, ta chưa xác định được nghiệm duy nhất: các giá trị khác nhau của \(T(1)\) tạo ra các hàm khác nhau.

Khi truy hồi mô hình hóa thuật toán, cần làm rõ thêm:

- \(n\) là kích thước gì và chạy trên miền nào?
- \(T(n)\) đếm số lần gọi, số phép toán hay thời gian theo một mô hình chi phí?
- Một lần gọi tạo ra bao nhiêu bài toán con, với kích thước bao nhiêu?
- Phần công việc ngoài các lời gọi đệ quy có chi phí gì?
- Truy hồi có áp dụng cho mọi số nguyên dương hay chỉ cho \(n\) là lũy thừa của một cơ số?

Ví dụ, biểu thức \(T(n/2)\) chưa hoàn chỉnh trên miền số nguyên nếu \(n\) lẻ và chưa quy định cách làm tròn. Trong các ví dụ chia đôi không có dấu làm tròn dưới đây, ta sẽ xét \(n=2^m\), \(m\in\mathbb N\), và dừng tại kích thước 1.

## 2. Quy trình khai triển lặp

Một quy trình có thể áp dụng cho nhiều dạng truy hồi:

1. Thế truy hồi vào vế phải hai hoặc ba lần.
2. Nhận ra kích thước đối số còn lại và hệ số đứng trước nó.
3. Viết công thức sau \(k\) lần thế, gồm phần truy hồi còn lại và tổng tích lũy.
4. Tìm \(k\) làm đối số còn lại chạm điều kiện cơ sở.
5. Thay giá trị cơ sở và tính hoặc chặn tổng.
6. Nếu cần nghiệm chính xác, đối chiếu công thức với điều kiện cơ sở và truy hồi.

Hai câu hỏi phải được trả lời riêng:

- Sau bao nhiêu lần thế thì dừng?
- Tổng phần công việc của tất cả các lần thế là bao nhiêu?

Chỉ biết câu trả lời đầu tiên thường chưa đủ để xác định độ phức tạp.

## 3. Giảm một đơn vị: chi phí thêm vào là hằng số

Xét:

$$
T(1)=d,\qquad T(n)=T(n-1)+c\quad(n\ge2),
$$

với \(c,d>0\) là các hằng số.

### 3.1. Khai triển vài lần đầu

$$
\begin{aligned}
T(n)
&=T(n-1)+c\\
&=T(n-2)+2c\\
&=T(n-3)+3c.
\end{aligned}
$$

Sau \(k\) lần thế:

$$
T(n)=T(n-k)+kc.
$$

### 3.2. Tìm điều kiện dừng

Cơ sở là \(T(1)\), nên:

$$
n-k=1\quad\Longrightarrow\quad k=n-1.
$$

Thay vào:

$$
T(n)=d+c(n-1).
$$

Do \(c,d\) là các hằng số dương:

$$
T(n)=\Theta(n).
$$

Nếu \(d=2\), \(c=3\), nghiệm chính xác là:

$$
T(n)=3n-1.
$$

Có \(n-1\) bước chuyển từ kích thước \(n\) xuống 1, nhưng có \(n\) giá trị kích thước xuất hiện nếu tính cả hai đầu. Sự khác biệt này giải thích vì sao cần ghi rõ công việc tại điều kiện cơ sở thay vì đếm mức theo cảm tính.

## 4. Giảm một đơn vị: chi phí thay đổi theo kích thước

Xét:

$$
T(1)=d,\qquad T(n)=T(n-1)+n\quad(n\ge2).
$$

Khai triển:

$$
\begin{aligned}
T(n)
&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n.
\end{aligned}
$$

Sau \(k\) lần:

$$
T(n)=T(n-k)+\sum_{j=0}^{k-1}(n-j).
$$

Dừng tại \(k=n-1\):

$$
T(n)=T(1)+\sum_{i=2}^{n}i.
$$

Dùng tổng số học:

$$
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
$$

ta được:

$$
T(n)=d+\frac{n(n+1)}2-1=\Theta(n^2).
$$

Khi \(n=1\), tổng từ 2 đến 1 là tổng rỗng và được quy ước bằng 0; công thức vẫn cho đúng \(T(1)=d\).

### Vì sao không viết đơn giản là n bước nhân với n?

Phần công việc thêm vào lần lượt là \(n,n-1,\ldots,2\), không phải luôn bằng \(n\). Lấy \(n\cdot n\) cho một cận trên đúng, nhưng chưa phản ánh chính xác tổng. Muốn có cận dưới, có thể dùng công thức tổng hoặc nhận xét rằng một phần đáng kể số hạng có giá trị ít nhất tỷ lệ với \(n\).

## 5. Chia đôi: mỗi lần thêm một hằng số

Xét trên \(n=2^m\):

$$
T(1)=d,\qquad T(n)=T(n/2)+c\quad(n\ge2).
$$

Khai triển:

$$
\begin{aligned}
T(n)
&=T(n/2)+c\\
&=T(n/4)+2c\\
&=T(n/8)+3c.
\end{aligned}
$$

Sau \(k\) lần:

$$
T(n)=T(n/2^k)+kc.
$$

Điều kiện dừng:

$$
\frac{n}{2^k}=1
\quad\Longleftrightarrow\quad
2^k=n
\quad\Longleftrightarrow\quad
k=\log_2 n.
$$

Vậy:

$$
T(n)=d+c\log_2 n.
$$

Với \(c,d>0\), suy ra \(T(n)=\Theta(\log n)\) khi \(n\) tăng trên miền lũy thừa của 2.

Đây là dạng thường gặp khi thuật toán tiếp tục trên một bài toán con có kích thước bằng một nửa và chỉ làm công việc hằng số ngoài lời gọi đó.

## 6. Chia đôi: mỗi lần thêm chi phí tuyến tính

Xét:

$$
T(1)=d,\qquad T(n)=T(n/2)+n,
$$

vẫn với \(n=2^m\).

Khai triển:

$$
\begin{aligned}
T(n)
&=T(n/2)+n\\
&=T(n/4)+\frac n2+n\\
&=T(n/8)+\frac n4+\frac n2+n.
\end{aligned}
$$

Sau \(k\) lần:

$$
T(n)=T(n/2^k)+n\sum_{j=0}^{k-1}\left(\frac12\right)^j.
$$

Tại \(k=\log_2 n\), ta có \(2^k=n\). Dùng tổng hình học:

$$
\sum_{j=0}^{k-1}r^j=\frac{1-r^k}{1-r}\qquad(r\ne1),
$$

suy ra:

$$
\begin{aligned}
T(n)
&=d+n\frac{1-(1/2)^k}{1-1/2}\\
&=d+2n\left(1-\frac1n\right)\\
&=2n-2+d.
\end{aligned}
$$

Do đó:

$$
T(n)=\Theta(n).
$$

Có \(\log_2 n\) bước giảm kích thước, nhưng tổng chi phí là tuyến tính. Không thể lấy chi phí đầu tiên \(n\) nhân số mức rồi kết luận cận chặt \(\Theta(n\log n)\), vì chi phí giảm một nửa sau mỗi lần thế.

## 7. Hai bài toán con: hệ số phải được truyền qua mỗi lần thế

Xét dạng tổng quát:

$$
T(n)=aT(n/b)+f(n),
$$

với \(a\ge1\), \(b>1\) là các hằng số, \(n=b^m\), và \(T(1)=d\). Trong mô hình chia để trị, \(a\) thường là số nguyên đếm các bài toán con, \(b\) là cơ số giảm kích thước.

Khai triển lần thứ hai:

$$
\begin{aligned}
T(n)
&=a\left[aT(n/b^2)+f(n/b)\right]+f(n)\\
&=a^2T(n/b^2)+a f(n/b)+f(n).
\end{aligned}
$$

Lần thứ ba:

$$
T(n)=a^3T(n/b^3)+a^2f(n/b^2)+a f(n/b)+f(n).
$$

Mẫu tổng quát sau \(k\) lần thế là:

$$
\boxed{
T(n)=a^kT(n/b^k)+\sum_{j=0}^{k-1}a^j f(n/b^j)
}
$$

Trong đó:

- \(a^kT(n/b^k)\) là phần truy hồi còn lại sau \(k\) lần khai triển.
- \(a^j\) là số bài toán con tương ứng ở độ sâu \(j\).
- \(f(n/b^j)\) là công việc ngoài đệ quy tại mỗi bài toán con ở độ sâu đó.
- Tích \(a^j f(n/b^j)\) là tổng công việc của độ sâu \(j\).

Dừng tại:

$$
k=\log_b n.
$$

Khi đó:

$$
T(n)=a^{\log_b n}d+
\sum_{j=0}^{\log_b n-1}a^j f(n/b^j).
$$

Đẳng thức:

$$
a^{\log_b n}=n^{\log_b a}
$$

giúp rút gọn số hạng cơ sở. Công thức này là kết quả của khai triển trực tiếp, không cần dùng một định lý phân loại truy hồi để có được.

### 7.1. Vì sao công thức sau k lần là đúng?

Ta có thể chứng minh bằng quy nạp theo \(k\). Với \(k=0\), tổng rỗng bằng 0 và công thức chỉ là \(T(n)=T(n)\).

Giả sử công thức đúng sau \(k\) lần, khi đối số còn lại chưa chạm cơ sở. Thế tiếp:

$$
T(n/b^k)=aT(n/b^{k+1})+f(n/b^k).
$$

Nhân với \(a^k\) rồi thay vào biểu thức đang có:

$$
T(n)=a^{k+1}T(n/b^{k+1})+
\sum_{j=0}^{k}a^j f(n/b^j).
$$

Đây chính là công thức cho \(k+1\). Quy nạp bảo đảm mẫu không chỉ đúng ở vài bước đầu.

## 8. Ba ví dụ với hai nhánh chia đôi

Trong cả ba ví dụ, xét \(n=2^m\), \(T(1)=d>0\).

### 8.1. Công việc mỗi bài toán con là hằng số

Cho:

$$
T(n)=2T(n/2)+c,\qquad c>0.
$$

Sau \(k\) lần:

$$
T(n)=2^kT(n/2^k)+c\sum_{j=0}^{k-1}2^j.
$$

Tại \(k=\log_2 n\):

$$
T(n)=nd+c(2^k-1)=nd+c(n-1).
$$

Vậy:

$$
T(n)=\Theta(n).
$$

Chiều sâu chỉ là \(\log_2 n\), nhưng số lượng bài toán con tăng gấp đôi theo độ sâu. Do đó tổng công việc không phải \(\Theta(\log n)\).

Nếu \(c=d=1\), công thức trở thành \(T(n)=2n-1\). Khi đếm một đơn vị cho mỗi lời gọi, đây cũng là tổng số lời gọi của quá trình đệ quy nhị phân đầy đủ này.

### 8.2. Công việc mỗi bài toán con tỷ lệ với kích thước

Cho:

$$
T(n)=2T(n/2)+n.
$$

Khai triển:

$$
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n.
\end{aligned}
$$

Tại độ sâu \(j\), tổng công việc là:

$$
2^j\cdot\frac{n}{2^j}=n.
$$

Có \(k=\log_2 n\) độ sâu chưa phải cơ sở, nên:

$$
T(n)=2^k d+kn=nd+n\log_2 n.
$$

Suy ra:

$$
T(n)=\Theta(n\log n).
$$

Các mức khác nhau có số bài toán con và kích thước khác nhau, nhưng tích của hai đại lượng giữ nguyên. Đây là lý do phép nhân “số mức nhân chi phí mỗi mức” đúng trong ví dụ này.

### 8.3. Công việc mỗi bài toán con là bình phương kích thước

Cho:

$$
T(n)=2T(n/2)+n^2.
$$

Tại độ sâu \(j\):

$$
2^j\left(\frac{n}{2^j}\right)^2
=\frac{n^2}{2^j}.
$$

Do đó:

$$
T(n)=nd+n^2\sum_{j=0}^{k-1}\left(\frac12\right)^j,
\qquad k=\log_2 n.
$$

Tính tổng:

$$
T(n)=nd+2n^2\left(1-\frac1n\right)
=2n^2+(d-2)n.
$$

Vì vậy:

$$
T(n)=\Theta(n^2).
$$

Dù số bài toán con tăng, tổng công việc mỗi độ sâu lại giảm một nửa. Các mức gần gốc quyết định bậc tăng trưởng của tổng.

### 8.4. So sánh ba cấu trúc tổng

| Truy hồi | Công việc tại độ sâu \(j\) | Tổng công việc ngoài cơ sở | Bậc của \(T(n)\) |
| --- | --- | --- | --- |
| \(2T(n/2)+c\) | \(c2^j\) | Tổng hình học tăng | \(\Theta(n)\) |
| \(2T(n/2)+n\) | \(n\) | \(n\) nhân số mức | \(\Theta(n\log n)\) |
| \(2T(n/2)+n^2\) | \(n^2/2^j\) | Tổng hình học giảm | \(\Theta(n^2)\) |

Cả ba có cùng độ sâu, nhưng không có cùng tổng chi phí.

## 9. Giảm một đơn vị nhưng nhân đôi phần truy hồi

Không phải mọi truy hồi có hệ số 2 đều chia đôi kích thước. Xét:

$$
T(1)=d,\qquad T(n)=2T(n-1)+c,
$$

với \(c,d>0\).

Khai triển:

$$
\begin{aligned}
T(n)
&=2T(n-1)+c\\
&=4T(n-2)+3c\\
&=8T(n-3)+7c.
\end{aligned}
$$

Sau \(k\) lần:

$$
T(n)=2^kT(n-k)+c\sum_{j=0}^{k-1}2^j.
$$

Lần này điều kiện dừng là \(n-k=1\), nên \(k=n-1\), chứ không phải \(\log_2 n\).

Vậy:

$$
T(n)=2^{n-1}d+c(2^{n-1}-1)
=(d+c)2^{n-1}-c.
$$

Do đó:

$$
T(n)=\Theta(2^n).
$$

Cần đọc cả hệ số nhân và cách đối số giảm. Hai truy hồi \(2T(n-1)+c\) và \(2T(n/2)+c\) có hành vi tăng trưởng rất khác nhau.

## 10. Xử lý phép làm tròn và điều kiện cơ sở

### 10.1. Chia đôi làm tròn xuống

Xét trên mọi số nguyên \(n\ge1\):

$$
T(1)=d,\qquad
T(n)=T(\lfloor n/2\rfloor)+c\quad(n\ge2).
$$

Sau \(k\) lần, đối số còn lại là \(\lfloor n/2^k\rfloor\). Ta cần:

$$
\left\lfloor\frac{n}{2^k}\right\rfloor=1.
$$

Điều này tương đương:

$$
2^k\le n<2^{k+1},
$$

nên số bước giảm trước khi chạm cơ sở là:

$$
k=\lfloor\log_2 n\rfloor.
$$

Do đó:

$$
T(n)=d+c\lfloor\log_2 n\rfloor.
$$

Ví dụ, từ \(n=13\):

```text
13 → 6 → 3 → 1
```

Có 3 bước giảm.

### 10.2. Chia đôi làm tròn lên

Nếu thay bằng:

$$
T(n)=T(\lceil n/2\rceil)+c\quad(n\ge2),\qquad T(1)=d,
$$

thì sau \(k\) lần, đối số là \(\lceil n/2^k\rceil\). Để đạt 1, cần \(2^k\ge n\), và số bước nhỏ nhất là:

$$
k=\lceil\log_2 n\rceil.
$$

Vậy:

$$
T(n)=d+c\lceil\log_2 n\rceil.
$$

Với \(n=13\):

```text
13 → 7 → 4 → 2 → 1
```

Có 4 bước giảm. Hai cách làm tròn cùng cho bậc \(\Theta(\log n)\), nhưng công thức chính xác và số bước tại một đầu vào cụ thể khác nhau.

### 10.3. Không tiếp tục khai triển sau điều kiện cơ sở

Nếu cơ sở áp dụng khi \(n\le1\), quy tắc truy hồi không còn được phép dùng tại \(n=1\). Không thể tiếp tục thay \(T(1)\) bằng \(T(1/2)+c\) nếu quy tắc đó chỉ được định nghĩa cho \(n\ge2\).

Với truy hồi giảm 2 đơn vị, chẳng hạn \(T(n)=T(n-2)+c\), thường cần cả cơ sở cho 0 và 1 để bao phủ hai loại chẵn, lẻ. Điều kiện dừng phải được xác định theo đúng miền của truy hồi.

## 11. Khi phần công việc chỉ được biết qua cận tiệm cận

Nếu đề bài viết:

$$
T(n)=2T(n/2)+\Theta(n),
$$

thì \(\Theta(n)\) không phải một giá trị chính xác có thể cộng như số \(n\). Hãy hiểu rằng có một hàm chi phí cụ thể \(g(n)\) và:

$$
T(n)=2T(n/2)+g(n),\qquad g(n)=\Theta(n).
$$

Để thấy cách khai triển cận, trước hết xét trường hợp tồn tại \(c_1,c_2>0\) sao cho:

$$
c_1n\le g(n)\le c_2n\qquad(n\ge2).
$$

Tại mỗi độ sâu chưa phải cơ sở, tổng phần công việc nằm giữa \(c_1n\) và \(c_2n\). Vì vậy, với \(n=2^k\), \(T(1)=d>0\):

$$
nd+c_1n\log_2 n
\le T(n)
\le nd+c_2n\log_2 n.
$$

Suy ra \(T(n)=\Theta(n\log n)\), nhưng không suy ra nghiệm chính xác \(nd+n\log_2 n\).

Nếu cận cho \(g\) chỉ đúng từ một ngưỡng cố định lớn hơn 2, ta áp dụng nó trên các mức có kích thước đủ lớn. Phần có kích thước nhỏ hơn ngưỡng chỉ chiếm một số mức cố định gần đáy; với chi phí cơ sở và chi phí ở các kích thước nhỏ cố định, tổng đóng góp của phần đó là \(O(n)\). Các mức còn lại vẫn tạo ra bậc \(n\log n\).

## 12. Những lỗi thường gặp khi khai triển

| Lỗi | Vì sao sai | Cách kiểm soát |
| --- | --- | --- |
| Quên nhân phần công việc khi thế vào \(aT(\cdot)\) | Bỏ mất số lượng bài toán con | Viết đủ ngoặc rồi phân phối hệ số |
| Dùng \(k=\log n\) cho \(T(n-1)\) | Nhầm giảm theo trừ với giảm theo chia | Giải phương trình đối số chạm cơ sở |
| Có \(\log n\) mức nên kết luận luôn \(\Theta(\log n)\) | Chưa tính công việc của tất cả các nhánh | Tính tổng công việc tại từng độ sâu |
| Tính tổng đến \(k\) nhưng vẫn cộng thêm cơ sở riêng | Có thể đếm trùng mức cơ sở | Tách \(a^kT(1)\) và tổng từ 0 đến \(k-1\) |
| Bỏ số hạng cơ sở có hệ số \(a^k\) | Hệ số này có thể tăng rất nhanh | Rút gọn cả phần cơ sở lẫn tổng |
| Dùng \(n/2\) trên mọi số nguyên mà không nêu làm tròn | Truy hồi chưa xác định đầy đủ | Nêu miền lũy thừa hoặc quy tắc làm tròn |
| Thay \(\Theta(n)\) bằng đúng \(n\) để lấy nghiệm chính xác | Mất thông tin về hệ số và số hạng phụ | Dùng hai bất đẳng thức cho hàm chi phí thực |
| Áp công thức chia đều cho các nhánh kích thước khác nhau | Không còn cùng một đối số dư sau mỗi lần thế | Viết lại khai triển theo đúng từng nhánh |

Khai triển vài bước giúp tìm mẫu; công thức tổng quát, điều kiện dừng và cách tính tổng mới tạo thành lời giải đầy đủ.

## 13. Bài tập tự kiểm tra

Trong các bài chia đôi không có dấu làm tròn, xét \(n=2^m\).

### Bài 1 — Giảm một đơn vị

Cho \(T(1)=2\), \(T(n)=T(n-1)+3\). Tìm nghiệm chính xác bằng khai triển.

### Bài 2 — Tổng số học

Cho \(T(1)=1\), \(T(n)=T(n-1)+2n\). Viết công thức sau \(k\) lần thế và tìm \(T(n)\).

### Bài 3 — Một nhánh chia đôi

Cho \(T(1)=4\), \(T(n)=T(n/2)+5\). Tìm nghiệm chính xác và bậc tăng trưởng.

### Bài 4 — Ba bài toán con

Cho \(T(1)=1\), \(T(n)=3T(n/2)+2\). Khai triển đến cơ sở và biểu diễn nghiệm theo \(n\).

### Bài 5 — Tính tại một đầu vào

Cho \(T(1)=1\), \(T(n)=2T(n/2)+n\). Tính \(T(8)\) bằng công thức tổng quát và đối chiếu với phép thế trực tiếp.

### Bài 6 — Làm tròn lên

Cho \(T(1)=2\), \(T(n)=T(\lceil n/2\rceil)+1\) với \(n\ge2\). Tính \(T(13)\).

### Bài 7 — Phần cơ sở không được bỏ

Cho \(T(1)=1\), \(T(n)=4T(n/2)+n\). Tìm nghiệm chính xác và xác định đóng góp của phần cơ sở.

### Bài 8 — Chỉ ra lỗi hệ số

Một người khai triển:

$$
T(n)=2T(n/2)+n
=4T(n/4)+\frac n2+n.
$$

Dòng thứ hai sai ở đâu? Hãy sửa lại.

### Gợi ý và đáp án

**Bài 1.** Sau \(k\) lần, \(T(n)=T(n-k)+3k\). Dừng ở \(k=n-1\):

$$
T(n)=2+3(n-1)=3n-1.
$$

**Bài 2.** Sau \(k\) lần:

$$
T(n)=T(n-k)+2\sum_{j=0}^{k-1}(n-j).
$$

Thay \(k=n-1\):

$$
T(n)=1+2\sum_{i=2}^{n}i
=n(n+1)-1=\Theta(n^2).
$$

**Bài 3.** Có \(k=\log_2 n\) bước giảm, mỗi bước thêm 5:

$$
T(n)=4+5\log_2 n=\Theta(\log n).
$$

**Bài 4.** Sau \(k\) lần:

$$
T(n)=3^kT(n/2^k)+2\sum_{j=0}^{k-1}3^j.
$$

Với \(k=\log_2 n\):

$$
T(n)=3^k+2\frac{3^k-1}{3-1}
=2\cdot3^k-1
=2n^{\log_2 3}-1.
$$

Vậy \(T(n)=\Theta(n^{\log_2 3})\).

**Bài 5.** Công thức là \(T(n)=n+n\log_2 n\). Do đó \(T(8)=8+24=32\). Thế trực tiếp: \(T(2)=2\cdot1+2=4\), \(T(4)=2\cdot4+4=12\), \(T(8)=2\cdot12+8=32\).

**Bài 6.** Đường giảm kích thước là \(13\to7\to4\to2\to1\), gồm 4 bước. Vì vậy \(T(13)=2+4=6\).

**Bài 7.** Sau \(k\) lần:

$$
T(n)=4^kT(n/2^k)+n\sum_{j=0}^{k-1}2^j.
$$

Với \(k=\log_2 n\), \(4^k=n^2\), nên:

$$
T(n)=n^2+n(2^k-1)=2n^2-n=\Theta(n^2).
$$

Phần cơ sở đã đóng góp \(n^2\); không thể coi nó là một hằng số chỉ vì \(T(1)=1\).

**Bài 8.** Khi thế \(T(n/2)=2T(n/4)+n/2\), phải nhân toàn bộ vế phải với 2:

$$
T(n)=2\left[2T(n/4)+\frac n2\right]+n
=4T(n/4)+2n.
$$

## 14. Những ý chính cần nhớ

- Khai triển lặp thay dần truy hồi để thu được một phần cơ sở có hệ số và một tổng công việc.
- Với giảm theo phép trừ, điều kiện dừng thường cho số bước tuyến tính theo kích thước; với giảm theo phép chia cố định, số bước thường là logarit.
- Số bước hoặc chiều sâu không tự quyết định tổng chi phí. Cần tính cả số lượng nhánh và công việc tại mỗi nhánh.
- Công thức \(a^kT(n/b^k)+\sum_{j=0}^{k-1}a^jf(n/b^j)\) giữ đầy đủ cả hệ số của phần cơ sở lẫn công việc ngoài đệ quy.
- Điều kiện cơ sở, miền đầu vào và phép làm tròn quyết định nghiệm chính xác. Cận tiệm cận cần được suy ra sau khi những yếu tố đó đã được xác định.