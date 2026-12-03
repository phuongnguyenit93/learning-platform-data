# Băm phổ dụng và số va chạm kỳ vọng

Băm phổ dụng (universal hashing) dùng một họ hàm băm và chọn ngẫu nhiên một hàm từ họ đó. Thay vì dựa vào một hàm cố định có thể bị một tập khóa đặc biệt làm cho nhiều khóa rơi vào cùng vị trí, ta thiết kế họ hàm sao cho với mọi cặp khóa phân biệt, xác suất chúng va chạm bị chặn nhỏ. Cách tiếp cận này cho phép phân tích số va chạm kỳ vọng ngay cả khi tập khóa đã được cố định trước.

Với \(n\) khóa phân biệt và bảng băm có \(m\) ô, nếu họ hàm là 2-universal thì xác suất hai khóa bất kỳ va chạm không vượt quá \(1/m\). Dùng biến chỉ thị và tính tuyến tính của kỳ vọng, ta thu được:

\[
\boxed{\mathbb{E}[C]\leq\binom{n}{2}\frac1m
=\frac{n(n-1)}{2m}}
\]

Ở đây \(C\) là số cặp khóa phân biệt cùng ánh xạ vào một ô. Công thức không yêu cầu các sự kiện va chạm của những cặp khác nhau độc lập. Bài học này xây dựng định nghĩa, chứng minh cận kỳ vọng, liên hệ với chaining và giải thích giới hạn của việc chỉ biết kỳ vọng.

## 1. Bảng băm và va chạm

Cho tập khóa \(U\) và bảng có \(m\) ô, đánh chỉ số từ 0 đến \(m-1\). Một hàm băm có dạng:

\[
h:U\rightarrow\{0,1,\ldots,m-1\}
\]

Khi lưu khóa \(x\), bảng đặt khóa tại ô \(h(x)\). Hai khóa phân biệt \(x\ne y\) xảy ra va chạm (collision) nếu:

\[
h(x)=h(y)
\]

Không thể ánh xạ một tập khóa lớn tùy ý vào bảng hữu hạn mà không có va chạm. Mục tiêu của thiết kế bảng băm là phân bố khóa sao cho số va chạm và chi phí xử lý va chạm được kiểm soát.

Trong bài này, ta xét \(n\) khóa phân biệt. Nếu dữ liệu có khóa trùng lặp, cần quyết định trước rằng các bản ghi có cùng khóa được xem là một khóa logic hay là các mục riêng; định nghĩa số cặp va chạm ở đây chỉ đếm các cặp khóa phân biệt.

## 2. Đếm số cặp khóa va chạm

Gọi \(S\subseteq U\) là tập khóa cố định, với \(|S|=n\). Với mỗi ô \(j\), gọi \(k_j\) là số khóa được ánh xạ vào ô đó.

Số cặp khóa va chạm trong ô \(j\) là:

\[
\binom{k_j}{2}
=\frac{k_j(k_j-1)}2
\]

Tổng số cặp va chạm của bảng:

\[
C=\sum_{j=0}^{m-1}\binom{k_j}{2}
\]

Một cách tương đương là xét trực tiếp mọi cặp khóa không thứ tự:

\[
C=\sum_{\{x,y\}\subseteq S,\ x\ne y}
\mathbf{1}[h(x)=h(y)]
\]

Trong đó \(\mathbf{1}[P]\) là biến chỉ thị, bằng 1 nếu mệnh đề \(P\) đúng và bằng 0 nếu sai. Mỗi cặp khóa được đếm đúng một lần nếu hai khóa cùng ô.

Ví dụ, nếu ba khóa \(a,b,c\) cùng rơi vào một ô thì ô đó đóng góp:

\[
\binom32=3
\]

ba cặp \(\{a,b\},\{a,c\},\{b,c\}\). Cách đếm theo cặp giúp việc tính kỳ vọng trở nên trực tiếp.

## 3. Họ hàm băm phổ dụng

Một họ hàm băm \(\mathcal{H}\) gồm các hàm từ \(U\) đến bảng có \(m\) ô. Ta chọn \(h\) ngẫu nhiên từ \(\mathcal{H}\), thường hiểu là chọn đều một hàm trong họ.

Họ \(\mathcal{H}\) được gọi là **2-universal** nếu với mọi cặp khóa phân biệt \(x,y\in U\):

\[
\boxed{\Pr_{h\sim\mathcal{H}}[h(x)=h(y)]\leq\frac1m}
\]

Xác suất ở đây chỉ lấy theo việc chọn hàm băm ngẫu nhiên. Tập khóa \(S\) có thể đã cố định trước khi chọn \(h\).

Một số tài liệu dùng thuật ngữ *universal family* cho điều kiện trên; cũng có tài liệu gọi là *2-universal*. Điều cần giữ nhất quán là cận va chạm cho mọi cặp khóa phân biệt không vượt quá \(1/m\).

Nếu với mọi cặp phân biệt xác suất va chạm đúng bằng \(1/m\), ta có một họ có xác suất va chạm bằng mức của phân phối đều. Điều kiện 2-universal chỉ yêu cầu cận trên, nên có thể cho xác suất nhỏ hơn.

### Phân biệt với một hàm băm cố định

Với một hàm cố định, một cặp khóa cụ thể hoặc va chạm hoặc không; xác suất không có ý nghĩa nếu chưa đặt thêm mô hình ngẫu nhiên. Trong universal hashing, tính ngẫu nhiên đến từ việc chọn hàm \(h\) trong họ.

Đối với mỗi cặp \(x,y\), cận phổ dụng được bảo đảm đồng đều, không phụ thuộc cặp khóa nào được chọn. Đây là đặc điểm quan trọng khi phân tích một tập khóa cố định nhưng có cấu trúc bất lợi đối với một hàm băm cụ thể.

## 4. Chứng minh số cặp va chạm kỳ vọng

Với mỗi cặp không thứ tự \(\{x,y\}\subseteq S\), đặt:

\[
I_{x,y}=\mathbf{1}[h(x)=h(y)]
\]

Theo tính chất biến chỉ thị:

\[
\mathbb{E}[I_{x,y}]
=\Pr[h(x)=h(y)]
\leq\frac1m
\]

Số cặp va chạm là tổng các biến chỉ thị:

\[
C=\sum_{\{x,y\}\subseteq S}I_{x,y}
\]

Lấy kỳ vọng hai vế:

\[
\mathbb{E}[C]
=\mathbb{E}\left[\sum_{\{x,y\}\subseteq S}I_{x,y}\right]
\]

Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{\{x,y\}\subseteq S}\mathbb{E}[I_{x,y}]\\
&\leq\sum_{\{x,y\}\subseteq S}\frac1m\\
&=\binom n2\frac1m
\end{aligned}
\]

Vậy:

\[
\boxed{\mathbb{E}[C]\leq\frac{n(n-1)}{2m}}
\]

Điểm then chốt là tính tuyến tính của kỳ vọng đúng ngay cả khi các biến chỉ thị phụ thuộc nhau. Ta không cần giả sử các va chạm giữa các cặp khóa độc lập.

## 5. Ví dụ tính số va chạm kỳ vọng

Giả sử có \(n=20\) khóa phân biệt và bảng băm có \(m=100\) ô. Với họ 2-universal:

\[
\begin{aligned}
\mathbb{E}[C]
&\leq\binom{20}{2}\frac1{100}\\
&=\frac{190}{100}\\
&=1{,}9
\end{aligned}
\]

Số cặp va chạm kỳ vọng không vượt quá 1,9. Đây là kỳ vọng trên lựa chọn hàm băm; một lần chọn hàm cụ thể vẫn có thể có 0, 1, 2 hoặc nhiều cặp va chạm.

Với \(n=100\), \(m=1000\):

\[
\mathbb{E}[C]\leq\frac{100\cdot99}{2\cdot1000}=4{,}95
\]

Khi \(n\) lớn hơn nhiều so với 1, cận có dạng xấp xỉ:

\[
\mathbb{E}[C]=O\left(\frac{n^2}{m}\right)
\]

Đây là cận trên. Nó không khẳng định mọi họ 2-universal đều đạt đúng giá trị đó.

## 6. Số va chạm kỳ vọng với một khóa cố định

Xét một khóa \(x\in S\). Gọi \(C_x\) là số khóa khác trong \(S\) cùng băm vào ô với \(x\):

\[
C_x=\sum_{y\in S,\ y\ne x}\mathbf{1}[h(x)=h(y)]
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C_x]
&=\sum_{y\ne x}\Pr[h(x)=h(y)]\\
&\leq\frac{n-1}{m}
\end{aligned}
\]

Vì vậy:

\[
\boxed{\mathbb{E}[C_x]\leq\frac{n-1}{m}}
\]

Kết quả này hữu ích khi phân tích tìm kiếm một khóa cụ thể trong bảng dùng chaining. Nếu \(x\) là khóa đã lưu, số khóa khác trong cùng danh sách liên kết có kỳ vọng không vượt quá \((n-1)/m\), khi tập khóa được cố định trước lúc chọn hàm.

Nếu truy vấn là một khóa \(q\notin S\) cố định, số khóa được lưu có cùng ô với \(q\) cũng có kỳ vọng không vượt quá \(n/m\), theo cùng phép tính trên \(n\) khóa lưu trữ.

## 7. Liên hệ với hệ số tải và separate chaining

Hệ số tải (load factor) được định nghĩa:

\[
\alpha=\frac{n}{m}
\]

Nó là số khóa trung bình trên mỗi ô nếu xét trung bình số học, vì tổng số khóa là \(n\) và có \(m\) ô.

Với một khóa lưu trữ \(x\), universal hashing cho:

\[
\mathbb{E}[C_x]\leq\frac{n-1}{m}<\alpha
\]

Trong separate chaining, mỗi ô chứa một danh sách các khóa. Tìm kiếm một khóa đã lưu cần kiểm tra khóa mục tiêu và các phần tử khác trong danh sách đó. Với một khóa cố định trong tập đã lưu, số phần tử khác cùng ô có kỳ vọng không vượt quá \((n-1)/m\), nên số kiểm tra kỳ vọng là \(O(1+\alpha)\), giả sử thao tác tính hàm băm và so sánh khóa có chi phí hằng số.

Với truy vấn không thành công \(q\notin S\) cố định, số khóa trong danh sách tại ô \(h(q)\) có kỳ vọng không vượt quá \(n/m=\alpha\). Do đó số phần tử phải duyệt trong chaining có kỳ vọng \(O(\alpha)\), cộng chi phí hằng số để tính hash và kiểm tra kết quả.

Nếu chọn \(m=\Theta(n)\), hệ số tải \(\alpha=O(1)\), và cận số phần tử va chạm kỳ vọng cho một khóa là hằng số. Đây là một lý do universal hashing thường được dùng để hỗ trợ thời gian thao tác kỳ vọng hằng số trong bảng chaining.

## 8. Cận xác suất có ít nhất một va chạm

Biến cố “có ít nhất một va chạm” tương đương \(C\geq1\). Vì \(C\) không âm, bất đẳng thức Markov cho:

\[
\Pr[C\geq1]\leq\mathbb{E}[C]
\]

Kết hợp cận kỳ vọng:

\[
\boxed{\Pr[C\geq1]\leq
\min\left(1,\frac{n(n-1)}{2m}\right)}
\]

Cũng có thể suy ra cùng cận bằng union bound trên tất cả \(\binom n2\) cặp: xác suất tồn tại ít nhất một cặp va chạm không vượt tổng xác suất va chạm của từng cặp.

Đây là một cận trên, có thể lỏng. Nếu \(n(n-1)/(2m)\) lớn hơn 1, cận xác suất hữu ích nhất chỉ là 1. Khi \(n\) nhỏ so với \(\sqrt m\), cận cho thấy xác suất có va chạm có thể nhỏ.

## 9. Một họ hàm băm mẫu bằng phép toán trên bit

Một ví dụ xây dựng 2-universal rõ ràng dùng các vector bit. Giả sử khóa thuộc:

\[
U=\{0,1\}^{k}
\]

và bảng có \(m=2^r\) ô, mỗi ô được biểu diễn bằng một vector \(r\) bit. Chọn ngẫu nhiên một ma trận \(A\) kích thước \(r\times k\), trong đó từng bit của ma trận được chọn độc lập và đều từ \(\{0,1\}\). Định nghĩa:

\[
h_A(x)=Ax
\]

trong đó phép nhân và cộng được thực hiện trên trường \(\mathbb{F}_2\), tức cộng hai bit tương đương XOR.

Xét hai khóa phân biệt \(x\ne y\). Khi đó \(z=x\oplus y\) là vector khác 0. Ta có:

\[
h_A(x)=h_A(y)
\iff A(x\oplus y)=0
\iff Az=0
\]

Vì \(z\ne0\), tích vô hướng của một hàng ngẫu nhiên của \(A\) với \(z\) là bit 0 hoặc 1 với xác suất bằng nhau. Các hàng được chọn độc lập, nên vector \(Az\) phân bố đều trên \(\{0,1\}^r\). Do đó:

\[
\Pr[h_A(x)=h_A(y)]
=\Pr[Az=0]
=2^{-r}
=\frac1m
\]

Vậy họ hàm này là 2-universal. Ví dụ cho thấy điều cần chứng minh là với mọi cặp khóa phân biệt, hiệu XOR của chúng khác 0 và đầu ra \(Az\) phân bố đều trên \(r\) bit.

Trong triển khai thực tế, cần cân nhắc chi phí lưu ma trận và tính tích trên bit. Những họ hàm khác có thể gọn hơn, nhưng vẫn phải chứng minh cận va chạm theo định nghĩa.

## 10. Điều gì không thể suy ra chỉ từ tính 2-universal?

Tính 2-universal giới hạn xác suất va chạm của từng cặp khóa. Nó đủ để chặn kỳ vọng số cặp va chạm bằng tính tuyến tính của kỳ vọng, nhưng không tự động cung cấp mọi tính chất của phân phối đồng đều độc lập hoàn toàn.

Không nên suy ra rằng:

- Mọi ô có tải gần bằng nhau trong mọi lần chọn hàm.
- Các biến cố va chạm của các cặp khác nhau độc lập.
- Số va chạm luôn gần giá trị kỳ vọng.
- Xác suất có nhiều va chạm có đuôi giảm theo Chernoff như khi các biến chỉ thị độc lập.
- Mọi chuỗi truy vấn thích nghi sau khi quan sát hàm băm vẫn được bảo vệ bởi cùng mô hình.

Để chứng minh phương sai hoặc cận đuôi mạnh, có thể cần giả định độc lập cao hơn, chẳng hạn 4-wise independence, hoặc một họ hàm có tính chất bổ sung phù hợp. Cần nêu rõ điều kiện nào được dùng trong từng chứng minh.

## 11. Tập khóa cố định và đối thủ thích nghi

Phân tích phổ dụng cơ bản giả định tập khóa \(S\) được cố định độc lập với việc chọn hàm \(h\). Sau đó ta lấy ngẫu nhiên \(h\) từ họ.

Nếu đối thủ được quan sát hàm băm đã chọn rồi mới tạo khóa, đối thủ có thể tìm các khóa cùng ánh xạ vào một ô. Khi đó tập khóa phụ thuộc vào \(h\), nên không thể áp dụng trực tiếp chứng minh cho tập khóa cố định.

Trong hệ thống thực tế có nguy cơ bị chọn khóa có chủ đích, cần xem xét cách quản lý seed, khả năng thay đổi seed, giới hạn đầu vào và các hàm băm có khóa được thiết kế cho môi trường đối kháng. Universal hashing là công cụ phân tích quan trọng, nhưng giả định về thứ tự chọn khóa và hàm băm phải khớp với mô hình đe dọa.

## 12. Va chạm, số ô bị chiếm và số khóa trong ô

Ba đại lượng thường bị nhầm:

- **Số cặp va chạm** \(C=\sum_j\binom{k_j}{2}\): đếm từng cặp khóa cùng ô.
- **Số ô bị chiếm:** đếm ô có ít nhất một khóa.
- **Số khóa va chạm theo một khóa truy vấn:** đếm các khóa khác cùng ô với khóa đang xét.

Chúng liên quan nhưng không bằng nhau. Một ô có 4 khóa đóng góp 6 cặp va chạm, chiếm 1 ô và có 3 khóa khác va chạm với mỗi khóa trong ô đó.

Với 2-universal, ta đã chứng minh trực tiếp kỳ vọng số cặp và số khóa va chạm với một khóa cố định. Muốn tính chính xác kỳ vọng số ô bị chiếm theo công thức của các phép thử độc lập, cần giả định phân phối hash phù hợp mạnh hơn; không được lấy công thức occupancy của các lần băm độc lập hoàn toàn rồi áp dụng cho mọi họ 2-universal.

## 13. Ví dụ so sánh khi thay đổi kích thước bảng

Với \(n=100\) khóa, cận số cặp va chạm kỳ vọng phụ thuộc \(m\):

| Số ô \(m\) | Hệ số tải \(\alpha=n/m\) | Cận \(\mathbb{E}[C]\leq n(n-1)/(2m)\) |
|---:|---:|---:|
| 100 | 1 | 49,5 |
| 500 | 0,2 | 9,9 |
| 1.000 | 0,1 | 4,95 |
| 2.000 | 0,05 | 2,475 |

Khi tăng số ô, cận kỳ vọng số cặp va chạm giảm theo \(1/m\). Tuy nhiên, bảng lớn hơn tiêu tốn thêm bộ nhớ. Thiết kế thực tế cân bằng bộ nhớ, hệ số tải, chi phí hàm băm và chi phí xử lý va chạm.

## 14. Những lỗi thường gặp

**Nhầm xác suất va chạm với số va chạm.** \(1/m\) là cận xác suất cho một cặp khóa; số cặp có thể xét là \(\binom n2\).

**Đếm cặp có thứ tự hai lần.** Cặp \(\{x,y\}\) và \(\{y,x\}\) là cùng một cặp, nên dùng \(\binom n2=n(n-1)/2\).

**Giả định các va chạm độc lập.** Chứng minh kỳ vọng không cần độc lập; nhưng phân tích phương sai hoặc đuôi cần điều kiện bổ sung.

**Nhầm số cặp va chạm với số khóa va chạm.** Một ô có nhiều khóa tạo ra nhiều cặp.

**Áp dụng công thức cho tập khóa phụ thuộc hàm băm.** Chứng minh cơ bản giả định tập khóa cố định trước khi chọn \(h\).

**Kết luận mọi ô cân bằng.** Cận kỳ vọng tổng không bảo đảm tải từng ô giống nhau trong mỗi lần chạy.

**Dùng công thức occupancy độc lập cho họ 2-universal bất kỳ.** Cần chứng minh điều kiện phân phối đủ mạnh trước khi áp dụng.

**Bỏ qua kích thước bảng.** Cận phụ thuộc cả \(n\) và \(m\); chỉ nói “va chạm kỳ vọng là nhỏ” mà không nêu hai đại lượng này là chưa đủ.

## 15. Quy trình phân tích băm phổ dụng

1. **Xác định miền khóa và bảng:** tập \(U\), tập khóa \(S\), số khóa phân biệt \(n\), số ô \(m\).
2. **Nêu cách chọn hàm:** xác định họ \(\mathcal H\) và việc chọn \(h\) có độc lập với tập khóa hay không.
3. **Kiểm tra tính phổ dụng:** với mọi \(x\ne y\), chứng minh \(\Pr[h(x)=h(y)]\leq1/m\).
4. **Định nghĩa đại lượng:** số cặp va chạm, số khóa cùng ô với một khóa hoặc số ô bị chiếm.
5. **Dùng biến chỉ thị:** biểu diễn số cặp va chạm thành tổng các biến chỉ thị.
6. **Lấy kỳ vọng:** dùng tính tuyến tính, không tự giả định độc lập.
7. **Rút gọn:** \(\mathbb{E}[C]\leq n(n-1)/(2m)\).
8. **Liên hệ hệ số tải:** đặt \(\alpha=n/m\) để diễn giải chi phí chaining.
9. **Tách kỳ vọng và cận xác suất:** nếu cần xác suất có ít nhất một va chạm, dùng Markov hoặc union bound.
10. **Nêu giới hạn:** không suy ra cân bằng từng ô, phương sai hoặc cận đuôi mạnh nếu thiếu giả định.

## 16. Bài tập tự kiểm tra

**Bài 1.** Một họ 2-universal ánh xạ \(n=30\) khóa phân biệt vào \(m=60\) ô. Cận trên của số cặp va chạm kỳ vọng là bao nhiêu?

Đáp án:

\[
\mathbb{E}[C]\leq\frac{30\cdot29}{2\cdot60}
=7{,}25
\]

**Bài 2.** Với một khóa cố định trong tập \(n\) khóa, cận trên số khóa khác cùng ô trong kỳ vọng là bao nhiêu?

Đáp án:

\[
\mathbb{E}[C_x]\leq\frac{n-1}{m}
\]

**Bài 3.** Chứng minh số cặp va chạm kỳ vọng có cần giả định các biến chỉ thị độc lập không?

Đáp án: Không. Tính tuyến tính của kỳ vọng cho phép cộng kỳ vọng của các biến chỉ thị dù chúng phụ thuộc nhau.

**Bài 4.** Với \(n=50\), \(m=1000\), cận Markov cho xác suất có ít nhất một cặp va chạm là bao nhiêu?

Đáp án:

\[
\Pr[C\geq1]\leq\mathbb{E}[C]
\leq\frac{50\cdot49}{2\cdot1000}=1{,}225
\]

Vì xác suất không vượt quá 1, cận hữu ích sau khi chặn là 1. Cận này không cho biết xác suất thực tế chính xác.

**Bài 5.** Nếu tăng số ô \(m\) gấp đôi trong khi giữ \(n\) cố định, cận trên \(\mathbb{E}[C]\) thay đổi thế nào?

Đáp án: Cận giảm một nửa vì tỷ lệ với \(1/m\).

**Bài 6.** Có thể kết luận các ô có tải gần nhau chỉ từ tính 2-universal không?

Đáp án: Không. Tính 2-universal chặn xác suất va chạm của từng cặp và kỳ vọng tổng số cặp, nhưng không tự bảo đảm cân bằng tải trong mọi lần chọn hàm hay cận đuôi mạnh.

## 17. Kết luận

Băm phổ dụng chọn ngẫu nhiên một hàm từ họ sao cho với mọi cặp khóa phân biệt, xác suất va chạm không vượt \(1/m\). Với \(n\) khóa cố định, biểu diễn số cặp va chạm bằng tổng biến chỉ thị và dùng tính tuyến tính của kỳ vọng cho:

\[
\boxed{\mathbb{E}[C]\leq\frac{n(n-1)}{2m}}
\]

Với một khóa cố định, số khóa khác cùng ô có kỳ vọng không vượt \((n-1)/m\). Kết quả này hỗ trợ phân tích chi phí kỳ vọng của separate chaining theo hệ số tải \(\alpha=n/m\). Tuy nhiên, kỳ vọng không bảo đảm mọi lần chọn hàm đều ít va chạm, cũng không tự cung cấp cận phương sai hay xác suất đuôi mạnh. Mọi kết luận phải nêu rõ họ hàm, cách chọn ngẫu nhiên, tập khóa và đại lượng va chạm đang được đếm.
