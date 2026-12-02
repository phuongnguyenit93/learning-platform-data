# Lập và giải truy hồi cho một quá trình rời rạc

Nhiều quá trình trong khoa học máy tính diễn ra theo từng bước: một vòng lặp cập nhật dữ liệu, một thế hệ sinh thêm đối tượng, một hàng đợi nhận công việc mới, hoặc một bài toán được chia thành các bài toán nhỏ hơn. Thay vì tính từng trạng thái bằng tay, ta có thể mô tả quan hệ giữa các trạng thái bằng **truy hồi**.

Giải một bài toán truy hồi có hai phần khác nhau: lập đúng mô hình của quá trình, rồi suy ra thông tin từ mô hình đó. Một công thức được biến đổi đúng vẫn có thể trả lời sai bài toán ban đầu nếu thời điểm đo, điều kiện đầu hoặc quy tắc cập nhật bị hiểu sai.

Bài học này trình bày quy trình từ mô tả bằng lời đến phương trình truy hồi, một số cách giải cơ bản, cách kiểm chứng và cách suy ra tốc độ tăng trưởng.

## 1. Truy hồi là gì?

Một truy hồi xác định giá trị hiện tại thông qua một hoặc nhiều giá trị ở các chỉ số trước đó. Ví dụ:

\[
a_0=4,\qquad a_{n+1}=2a_n+3\quad(n\ge0).
\]

Ở đây:

- \(n\) là số bước đã thực hiện, nhận giá trị trong \(\mathbb N_0=\{0,1,2,\ldots\}\).
- \(a_n\) là trạng thái hoặc đại lượng đang theo dõi sau \(n\) bước.
- \(a_0=4\) là điều kiện đầu.
- \(a_{n+1}=2a_n+3\) là quy tắc chuyển từ bước \(n\) sang bước \(n+1\).

Các giá trị đầu tiên là:

\[
4,\ 11,\ 25,\ 53,\ 109,\ldots
\]

Một công thức tường minh cho cùng dãy là:

\[
a_n=7\cdot2^n-3.
\]

Truy hồi diễn đạt cách chuyển trạng thái; công thức tường minh diễn đạt giá trị theo chỉ số mà không cần tính lần lượt các giá trị trước đó.

Không phải mọi truy hồi đều có công thức tường minh đơn giản. Có những bài toán chỉ cần tính hiệu quả, tìm cận tăng trưởng hoặc xác định tính ổn định, thay vì tìm một biểu thức đóng.

## 2. Xác định đại lượng và thời điểm đo

Trước khi viết phương trình, cần xác định rõ “một bước” là gì và đo trạng thái vào thời điểm nào.

Ví dụ, xét một quá trình tạo dữ liệu:

- Ban đầu có \(4\) bản ghi.
- Mỗi vòng thay mỗi bản ghi đang có bằng hai bản ghi của thế hệ tiếp theo.
- Sau đó bổ sung thêm \(3\) bản ghi mới.
- Mọi bản ghi được xem là phân biệt; không gộp trùng hoặc xóa thêm bản ghi.

Đặt \(a_n\) là số bản ghi **sau khi hoàn thành \(n\) vòng**, trước khi bắt đầu vòng tiếp theo. Khi đó:

\[
a_0=4.
\]

Từ \(a_n\) bản ghi, thao tác thay thế tạo \(2a_n\) bản ghi, rồi bổ sung \(3\), nên:

\[
a_{n+1}=2a_n+3.
\]

Từ “thay” có vai trò thiết yếu. Nếu bản ghi cũ vẫn giữ nguyên và mỗi bản ghi cũ sinh thêm hai bản ghi, tổng sau phần sinh sẽ là \(3a_n\), không phải \(2a_n\).

### Những câu hỏi cần trả lời khi lập mô hình

1. Chỉ số đếm thời gian, vòng lặp, độ dài hay kích thước đầu vào?
2. Trạng thái được đo trước hay sau cập nhật?
3. Những thành phần nào được giữ lại, tạo thêm, tiêu thụ hoặc loại bỏ?
4. Các cập nhật xảy ra đồng thời hay lần lượt?
5. Đại lượng nhận số nguyên, số thực, giá trị không âm hay một miền khác?
6. Quy tắc có phụ thuộc vào đầu vào ngoài hoặc lịch sử xa hơn một bước không?

Các câu trả lời xác định phương trình, miền chỉ số và số điều kiện đầu cần có.

## 3. Điều kiện đầu là một phần của bài toán

Phương trình:

\[
a_{n+1}=2a_n+3
\]

chưa xác định một dãy duy nhất. Mỗi lựa chọn \(a_0\) có thể tạo ra một dãy khác nhau.

Ví dụ:

- Nếu \(a_0=0\), dãy bắt đầu bằng \(0,3,9,21,\ldots\).
- Nếu \(a_0=4\), dãy bắt đầu bằng \(4,11,25,53,\ldots\).

Đối với truy hồi bậc hai:

\[
f_n=f_{n-1}+f_{n-2}\quad(n\ge2),
\]

thông thường cần hai giá trị đầu, chẳng hạn \(f_0\) và \(f_1\), để xác định dãy theo hướng tăng chỉ số.

Bậc của truy hồi được hiểu theo số bước lùi xa nhất trong dạng đang xét. Chẳng hạn \(a_n=3a_{n-1}+1\) là bậc một; \(a_n=a_{n-1}+a_{n-2}\) là bậc hai.

Một mô hình được xác định đầy đủ khi các điều kiện đầu cùng quy tắc cho phép tìm giá trị tiếp theo một cách duy nhất. Nếu phương trình chỉ đặt ràng buộc mà không cho cập nhật duy nhất, cần phân tích thêm tính tồn tại và duy nhất của nghiệm; không thể mặc nhiên xem mọi quan hệ giữa các số hạng là một thuật toán sinh dãy.

## 4. Mở truy hồi để nhận diện cấu trúc

Một kỹ thuật cơ bản là thay lặp lại quy tắc cập nhật.

Với:

\[
a_{n+1}=2a_n+3,
\]

ta có:

\[
\begin{aligned}
a_1&=2a_0+3,\\
a_2&=2(2a_0+3)+3=2^2a_0+3(2+1),\\
a_3&=2^3a_0+3(2^2+2+1).
\end{aligned}
\]

Mẫu hình gợi ý:

\[
a_n=2^na_0+3\sum_{j=0}^{n-1}2^j.
\]

Với \(n=0\), tổng được hiểu là tổng rỗng và bằng \(0\). Vì:

\[
\sum_{j=0}^{n-1}2^j=2^n-1,
\]

nên:

\[
a_n=2^na_0+3(2^n-1).
\]

Thay \(a_0=4\):

\[
\boxed{a_n=7\cdot2^n-3.}
\]

Phần \(2^na_0\) là đóng góp của dữ liệu ban đầu sau các lần nhân đôi. Những bản ghi được bổ sung ở các thời điểm khác nhau còn trải qua số lần nhân đôi khác nhau, tạo nên tổng hình học.

Việc giải thích từng thành phần giúp kiểm tra công thức có phản ánh đúng quá trình hay không. Chỉ nhìn một vài số đầu rồi đoán công thức chưa đủ để xác lập kết quả cho mọi \(n\).

## 5. Kiểm chứng công thức bằng quy nạp

Sau khi tìm được công thức ứng viên, cần xác nhận nó đáp ứng cả điều kiện đầu và quy tắc truy hồi.

Ta muốn chứng minh:

\[
a_n=7\cdot2^n-3\quad\text{với mọi }n\ge0.
\]

**Cơ sở.** Khi \(n=0\):

\[
7\cdot2^0-3=4=a_0.
\]

**Bước quy nạp.** Giả sử công thức đúng tại \(n=k\ge0\):

\[
a_k=7\cdot2^k-3.
\]

Theo truy hồi:

\[
\begin{aligned}
a_{k+1}
&=2a_k+3\\
&=2(7\cdot2^k-3)+3\\
&=7\cdot2^{k+1}-3.
\end{aligned}
\]

Vậy công thức đúng tại \(k+1\), nên đúng với mọi số nguyên \(n\ge0\).

Chứng minh này xác nhận công thức giải truy hồi. Để kết luận nó mô tả quá trình thực tế, vẫn cần lập luận mô hình hóa ở phần trước: tại sao một vòng thực sự tạo đúng \(2a_n+3\) bản ghi.

## 6. Truy hồi cộng dồn và tổng sai phân

Nếu quá trình tăng thêm một lượng đã biết ở mỗi bước:

\[
a_n=a_{n-1}+g(n)\quad(n\ge1),
\]

thì:

\[
a_n-a_{n-1}=g(n).
\]

Cộng các đẳng thức từ \(1\) đến \(n\), các số hạng trung gian triệt tiêu:

\[
\begin{aligned}
a_n-a_0
&=(a_1-a_0)+(a_2-a_1)+\cdots+(a_n-a_{n-1})\\
&=\sum_{k=1}^{n}g(k).
\end{aligned}
\]

Do đó:

\[
\boxed{a_n=a_0+\sum_{k=1}^{n}g(k).}
\]

### Ví dụ: số thao tác của một quá trình mở rộng

Ban đầu có \(1\) thao tác chuẩn bị. Tại bước \(n\ge1\), hệ thống thực hiện thêm \(2n\) thao tác. Đặt \(a_n\) là tổng số thao tác sau bước \(n\):

\[
a_0=1,\qquad a_n=a_{n-1}+2n.
\]

Suy ra:

\[
a_n=1+2\sum_{k=1}^{n}k
=1+n(n+1).
\]

Mỗi bước có chi phí tuyến tính theo chỉ số bước, nhưng tổng chi phí qua \(n\) bước là bậc hai:

\[
a_n=\Theta(n^2).
\]

Cần phân biệt chi phí riêng của bước thứ \(n\) với tổng chi phí tích lũy đến bước đó.

## 7. Truy hồi affine bậc một

Một lớp thường gặp là:

\[
a_n=ra_{n-1}+b\quad(n\ge1),
\qquad a_0\text{ đã biết},
\]

với \(r,b\) là các hằng số.

Mở truy hồi cho:

\[
a_n=r^na_0+b\sum_{j=0}^{n-1}r^j.
\]

### Trường hợp \(r\ne1\)

Dùng tổng cấp số nhân:

\[
\boxed{a_n=r^na_0+b\frac{r^n-1}{r-1}.}
\]

### Trường hợp \(r=1\)

Không được thay \(r=1\) vào biểu thức có mẫu \(r-1\). Khi đó truy hồi là:

\[
a_n=a_{n-1}+b,
\]

nên:

\[
\boxed{a_n=a_0+nb.}
\]

### Cách nhìn qua điểm cố định

Khi \(r\ne1\), giá trị \(L\) thỏa \(L=rL+b\) là:

\[
L=\frac{b}{1-r}.
\]

Đặt \(u_n=a_n-L\). Khi đó:

\[
u_n=r u_{n-1},
\]

nên:

\[
a_n=L+r^n(a_0-L).
\]

Ví dụ với \(r=2,b=3\), ta có \(L=-3\). Vì vậy \(a_n+3=2(a_{n-1}+3)\), đưa ngay bài toán về cấp số nhân.

Trong mô hình số thực, nếu \(|r|<1\) thì \(r^n\to0\), nên \(a_n\to L\). Nếu \(r>1\), sai lệch \(a_0-L\) thường bị khuếch đại; riêng khi \(a_0=L\), dãy giữ nguyên tại điểm cố định. Không nên kết luận tăng mũ chỉ từ hệ số \(r>1\) mà bỏ qua giá trị đầu và hệ số của thành phần mũ.

Nếu \(a_n\) biểu diễn số lượng đối tượng, cần kiểm tra nghiệm có còn là số nguyên không âm trong miền sử dụng. Một công thức hợp lệ trên số thực chưa tự tạo thành mô hình đếm phù hợp.

## 8. Truy hồi bậc hai từ một bài toán đếm

Xét số cách lát một đoạn dài \(n\) đơn vị bằng các viên có độ dài \(1\) hoặc \(2\), không có khe hở và không chồng lên nhau. Thứ tự các viên được tính là khác nhau nếu tạo dãy độ dài khác nhau.

Đặt \(f_n\) là số cách lát đoạn dài \(n\). Ta chọn:

\[
f_0=1,\qquad f_1=1.
\]

Giá trị \(f_0=1\) biểu thị một cách lát đoạn rỗng: không đặt viên nào.

Với \(n\ge2\), chia theo viên cuối cùng:

- Nếu viên cuối dài \(1\), phần trước là một cách lát đoạn dài \(n-1\), có \(f_{n-1}\) cách.
- Nếu viên cuối dài \(2\), phần trước là một cách lát đoạn dài \(n-2\), có \(f_{n-2}\) cách.

Hai trường hợp không trùng nhau và bao phủ mọi cách lát. Do đó:

\[
\boxed{f_n=f_{n-1}+f_{n-2}\quad(n\ge2).}
\]

Dãy bắt đầu bằng:

\[
1,\ 1,\ 2,\ 3,\ 5,\ 8,\ldots
\]

Điểm cốt lõi không chỉ là nhận ra một dãy quen thuộc, mà là chứng minh phép chia trường hợp đúng: mỗi cách lát thuộc đúng một nhánh, và mỗi cách lát phần còn lại mở rộng thành đúng một cách thuộc nhánh đó.

### Giải bằng phương trình đặc trưng

Thử nghiệm dạng \(f_n=\lambda^n\) với \(\lambda\ne0\). Thay vào truy hồi cho:

\[
\lambda^2=\lambda+1.
\]

Hai nghiệm phân biệt là:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Vì mỗi dãy \(\varphi^n\) và \(\psi^n\) thỏa truy hồi tuyến tính thuần nhất, mọi tổ hợp:

\[
f_n=C\varphi^n+D\psi^n
\]

cũng thỏa truy hồi. Dùng hai điều kiện đầu để tìm \(C,D\), ta được:

\[
\boxed{f_n=\frac{\varphi^{n+1}-\psi^{n+1}}{\sqrt5}.}
\]

Biểu thức này thỏa \(f_0=f_1=1\) và truy hồi. Vì hai điều kiện đầu xác định duy nhất dãy theo quy tắc trên, đây là nghiệm cần tìm.

Do \(\varphi>1\) và \(|\psi|<1\):

\[
f_n=\Theta(\varphi^n).
\]

Cách thử \(\lambda^n\) là một phương pháp cho truy hồi tuyến tính thuần nhất hệ số hằng. Không được áp dụng nguyên văn công thức này cho mọi truy hồi phi tuyến, truy hồi có hệ số biến đổi hoặc truy hồi có phần bổ sung mà chưa xử lý phần đó.

## 9. Truy hồi chia để trị: chỉ số không nhất thiết giảm từng đơn vị

Trong phân tích thuật toán, chỉ số thường là kích thước đầu vào. Một ví dụ lý tưởng hóa:

- Với đầu vào kích thước \(1\), chi phí là \(1\).
- Với kích thước \(n>1\), tạo hai bài toán con kích thước \(n/2\).
- Phần công việc ngoài các lời gọi con tốn \(n\) đơn vị.

Để tránh làm tròn trong bước đầu, giới hạn \(n\) là lũy thừa của \(2\). Khi đó:

\[
T(1)=1,\qquad T(n)=2T(n/2)+n.
\]

Số hạng \(2T(n/2)\) tính cả hai nhánh, không phải chỉ chi phí của một nhánh. Số hạng \(n\) phải có lý do từ công việc thực tế như chia hoặc kết hợp dữ liệu.

### Mở theo các mức

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n\\
&=2^kT(n/2^k)+kn.
\end{aligned}
\]

Dừng khi \(n/2^k=1\), tức \(k=\log_2n\). Vì \(2^k=n\):

\[
T(n)=nT(1)+n\log_2n.
\]

Do \(T(1)=1\):

\[
\boxed{T(n)=n+n\log_2n}
\]

trên miền \(n\) là lũy thừa của \(2\). Suy ra \(T(n)=\Theta(n\log n)\) khi \(n\to\infty\) trong miền đó.

### Cách đọc bằng cây truy hồi

Ở mức \(j\), có \(2^j\) bài toán kích thước \(n/2^j\). Tổng chi phí ngoài đệ quy của mức đó là:

\[
2^j\cdot\frac{n}{2^j}=n.
\]

Có \(\log_2n\) mức còn chia tiếp và \(n\) lá, mỗi lá chi phí \(1\). Kết quả vẫn là \(n\log_2n+n\).

Nếu thuật toán nhận mọi số nguyên dương, cần lập truy hồi với kích thước con thực sự, chẳng hạn dùng phần nguyên dưới và phần nguyên trên. Không được mặc nhiên tuyên bố công thức chính xác trên lũy thừa của \(2\) cũng đúng nguyên vẹn cho mọi \(n\). Cận tiệm cận có thể được mở rộng bằng lập luận phù hợp, nhưng đó là một bước cần nêu.

## 10. Khi quy tắc có chặn: mô hình hàng đợi

Không phải quá trình rời rạc nào cũng cho truy hồi tuyến tính đơn giản.

Đặt \(q_n\) là số công việc đang chờ ngay trước lượt \(n\). Trong lượt đó:

1. Có \(u_n\ge0\) công việc mới đến.
2. Hệ thống xử lý tối đa \(c\ge0\) công việc từ tổng số đang có.

Khi đó:

\[
\boxed{q_{n+1}=\max(0,q_n+u_n-c).}
\]

Hàm `max` bảo đảm số công việc không âm. Nếu bỏ nó, truy hồi có thể sinh một “hàng đợi âm”, không đúng ý nghĩa đại lượng.

Nếu thay thứ tự bằng xử lý công việc cũ trước rồi mới nhận công việc mới, mô hình trở thành:

\[
q_{n+1}=\max(0,q_n-c)+u_n.
\]

Hai công thức không tương đương. Với \(q_n=0\), \(u_n=3\), \(c=5\):

- Nhận rồi xử lý cho \(q_{n+1}=0\).
- Xử lý rồi nhận cho \(q_{n+1}=3\).

Ví dụ này cho thấy thời điểm đo và thứ tự sự kiện phải được xác định trước khi giải.

Khi lượng đến cố định \(u_n=u\), có thể phân tích các trường hợp dựa trên dấu của \(u-c\) và việc hàng đợi chạm \(0\). Khi lượng đến thay đổi tùy ý, thường cần tính theo chuỗi đầu vào, tìm cận hoặc phân tích thêm các giả thiết về đầu vào. Không có lý do để bỏ hàm `max` chỉ nhằm đưa bài toán về một công thức quen thuộc.

## 11. Tính dãy không đồng nghĩa với gọi đệ quy trực tiếp

Truy hồi là một mô tả toán học. Có nhiều cách cài đặt cùng mô tả đó.

Với số cách lát đoạn:

```text
countWays(n):
    require n is an integer and n >= 0

    if n == 0:
        return 1

    previousTwo = 1
    previousOne = 1

    for k from 2 to n:
        current = previousOne + previousTwo
        previousTwo = previousOne
        previousOne = current

    return previousOne
```

Tại đầu vòng lặp với chỉ số \(k\), hai biến chứa \(f_{k-2}\) và \(f_{k-1}\). Sau khi tính `current`, cập nhật đưa trạng thái tới hai giá trị liên tiếp kế tiếp.

Thuật toán thực hiện \(O(n)\) phép cộng và giữ một số lượng cố định các biến số. Điều đó khác với việc gọi lại hai nhánh đệ quy mà không lưu kết quả, vốn tính lặp nhiều giá trị.

### Mô hình chi phí số học

Giá trị \(f_n\) tăng theo hàm mũ, nên số bit để biểu diễn nó tăng theo \(\Theta(n)\). Vì vậy:

- “Có \(O(n)\) phép cộng” là phát biểu về số phép toán số học.
- “Dùng số lượng biến hằng số” không có nghĩa số bit bộ nhớ luôn hằng số.
- Nếu dùng số nguyên độ dài tùy ý, chi phí cộng phụ thuộc độ dài số.
- Nếu dùng kiểu số nguyên có giới hạn, cần xét miền \(n\) mà kết quả còn biểu diễn được.

Công thức đóng có căn và lũy thừa cũng không tự trở thành cách tính số nguyên chính xác tốt nhất trên máy. Số học gần đúng có thể tạo sai số; mục tiêu chứng minh tăng trưởng và mục tiêu tính chính xác cần được phân biệt.

## 12. Từ nghiệm chính xác đến tốc độ tăng trưởng

Một nghiệm chính xác thường cho biết cả chi tiết lẫn bậc tăng trưởng.

| Truy hồi và điều kiện đầu | Nghiệm | Bậc tăng trưởng khi chỉ số lớn |
|---|---|---|
| \(a_0=4,\ a_n=a_{n-1}+3\) | \(4+3n\) | \(\Theta(n)\) |
| \(a_0=1,\ a_n=a_{n-1}+2n\) | \(1+n(n+1)\) | \(\Theta(n^2)\) |
| \(a_0=4,\ a_n=2a_{n-1}+3\) | \(7\cdot2^n-3\) | \(\Theta(2^n)\) |
| \(f_0=f_1=1,\ f_n=f_{n-1}+f_{n-2}\) | \((\varphi^{n+1}-\psi^{n+1})/\sqrt5\) | \(\Theta(\varphi^n)\) |
| \(T(1)=1,\ T(n)=2T(n/2)+n\), \(n=2^k\) | \(n+n\log_2n\) | \(\Theta(n\log n)\) trên miền đã nêu |

Không nên chỉ nhìn sự xuất hiện của đệ quy để đoán độ phức tạp. Các yếu tố quyết định gồm số bài toán con, kích thước mỗi bài toán con, công việc ngoài các nhánh và khả năng dùng lại kết quả.

Cũng cần phân biệt chỉ số bước với kích thước dữ liệu. Trong quá trình \(a_n=7\cdot2^n-3\), số bản ghi tăng mũ theo số vòng \(n\). Nếu hỏi chi phí theo số bản ghi cuối cùng \(N=a_n\), cần biểu diễn hoặc phân tích lại theo \(N\), thay vì giữ nguyên diễn đạt “tăng mũ” mà không nói biến nào.

## 13. Các lỗi thường gặp và cách phát hiện

### Thiếu hoặc sai điều kiện đầu

Một truy hồi bậc hai chỉ có một giá trị đầu thường chưa xác định duy nhất dãy. Hãy xác định những giá trị cần có để thực hiện lần cập nhật đầu tiên.

### Lệch chỉ số

Viết “mỗi bước thêm \(2n\)” nhưng không nói \(n\) là bước vừa hoàn thành hay bước sắp thực hiện có thể làm lệch toàn bộ tổng. Tính tay hai bước đầu và đối chiếu ý nghĩa của \(a_0,a_1,a_2\).

### Đếm trùng khi chia trường hợp

Trong bài toán đếm, phép cộng hai số lượng yêu cầu các nhóm không trùng nhau hoặc phải có hiệu chỉnh phần giao. Chia theo viên cuối dài \(1\) hoặc \(2\) là hợp lệ vì một cách lát không thể thuộc cả hai nhóm.

### Quên các nhánh của quá trình

Nếu có hai bài toán con thì phải tính cả hai. Một truy hồi chi phí chỉ ghi một nhánh có thể mô tả độ sâu lời gọi thay vì tổng công việc.

### Bỏ qua chi phí kết hợp

Truy hồi \(T(n)=2T(n/2)\) và \(T(n)=2T(n/2)+n\) mô tả hai mô hình chi phí khác nhau. Cần xem công việc chia, kết hợp hoặc xử lý ngoài đệ quy có được tính không.

### Đoán từ vài số đầu rồi coi là đã chứng minh

Nhiều dãy có cùng một đoạn đầu hữu hạn. Công thức ứng viên cần đáp ứng quy tắc cho mọi chỉ số hợp lệ và điều kiện đầu, thường được kiểm chứng bằng quy nạp.

### Dùng công thức ngoài điều kiện của nó

Công thức tổng cấp số nhân có mẫu \(r-1\) cần tách trường hợp \(r=1\). Công thức truy hồi chia đôi chính xác trên \(n=2^k\) cần giữ đúng miền. Công thức cho số thực không tự bảo đảm số lượng đếm là số nguyên không âm.

### Nhầm nghiệm của mô hình với mô tả chính xác mọi hệ thống

Quá trình thực tế có thể có giới hạn bộ nhớ, hủy công việc, gộp dữ liệu hoặc thay đổi tốc độ. Nếu những yếu tố đó không nằm trong truy hồi, nghiệm không tự bao gồm chúng.

## 14. Bài tập thực hành

### Bài 1 — Tăng thêm hằng số

Một hệ thống có \(5\) đối tượng ban đầu, sau mỗi vòng bổ sung \(4\) đối tượng và không loại bỏ đối tượng nào. Lập truy hồi theo số vòng hoàn thành và tìm công thức tường minh.

**Gợi ý kết quả.** \(a_0=5\), \(a_{n+1}=a_n+4\), nên \(a_n=5+4n\).

### Bài 2 — Thay thế và bổ sung

Mỗi vòng thay một đối tượng bằng ba đối tượng mới, sau đó thêm hai đối tượng. Ban đầu có một đối tượng. Tìm số đối tượng sau \(n\) vòng.

**Gợi ý kết quả.** \(a_0=1\), \(a_{n+1}=3a_n+2\). Đặt \(b_n=a_n+1\), được \(b_{n+1}=3b_n\), \(b_0=2\), nên \(a_n=2\cdot3^n-1\).

### Bài 3 — Tích lũy theo số lẻ

Cho \(a_0=0\), \(a_n=a_{n-1}+2n-1\) với \(n\ge1\). Tính vài giá trị, đoán công thức rồi chứng minh bằng quy nạp.

**Gợi ý kết quả.** \(a_n=n^2\), do tổng \(n\) số nguyên dương lẻ đầu tiên bằng \(n^2\). Trong bước quy nạp, \(k^2+2(k+1)-1=(k+1)^2\).

### Bài 4 — Hàng đợi và thứ tự sự kiện

Ban đầu hàng đợi rỗng. Mỗi lượt có \(3\) công việc mới và khả năng xử lý \(2\) công việc. Tính ba trạng thái tiếp theo theo hai quy tắc “nhận rồi xử lý” và “xử lý rồi nhận”.

**Gợi ý kết quả.** Với \(q_0=0\), quy tắc đầu cho \(q_1,q_2,q_3=1,2,3\). Quy tắc sau cho \(3,4,5\). Sự khác nhau đến từ thời điểm công việc mới được phép xử lý.

### Bài 5 — Một bài toán con mỗi lần

Cho \(T(1)=1\), \(T(n)=T(n/2)+1\) với \(n\) là lũy thừa của \(2\). Giải và so sánh với truy hồi có hai bài toán con ở phần trước.

**Gợi ý kết quả.** Sau \(k=\log_2n\) lần mở, \(T(n)=T(1)+k=1+\log_2n\). Số nhánh ảnh hưởng trực tiếp đến tổng chi phí.

### Bài 6 — Kiểm tra một công thức ứng viên

Với \(a_0=4\), \(a_{n+1}=2a_n+3\), một lời giải đề xuất \(a_n=4\cdot2^n+3n\). Hãy chỉ ra chỗ sai bằng cách kiểm tra giá trị nhỏ, rồi giải thích về mặt quá trình.

**Gợi ý kết quả.** Công thức cho \(a_2=22\), trong khi truy hồi cho \(25\). Các phần bổ sung ở vòng trước cũng bị nhân đôi trong những vòng sau, nên không thể cộng đơn thuần \(3n\).

## 15. Quy trình lập và giải một truy hồi

Có thể sử dụng quy trình sau cho một bài toán mới:

1. **Đặt biến có nghĩa:** ghi rõ đại lượng, đơn vị, miền và thời điểm đo.
2. **Mô tả một lần chuyển:** liệt kê phần giữ lại, tăng thêm, giảm đi hoặc phân nhánh.
3. **Viết điều kiện đầu:** tính trực tiếp các trạng thái nhỏ nhất.
4. **Lập truy hồi:** ghi miền chỉ số và xử lý các trường hợp biên hoặc phép làm tròn.
5. **Đối chiếu vài bước:** so sánh tính bằng mô tả với tính bằng phương trình.
6. **Chọn phương pháp:** cộng sai phân, mở truy hồi, đổi biến, phương trình đặc trưng, cây truy hồi hoặc tìm cận.
7. **Kiểm chứng nghiệm:** kiểm tra điều kiện đầu và chứng minh quy tắc cho mọi chỉ số hợp lệ.
8. **Diễn giải kết quả:** nêu tốc độ tăng trưởng, đại lượng đang được đo và các giả thiết của mô hình.

Một truy hồi tốt nối được hai chiều: từ quy tắc của quá trình tới phương trình, và từ nghiệm của phương trình trở lại ý nghĩa của quá trình. Khi cả hai chiều đều rõ, truy hồi trở thành công cụ để đếm, phân tích thuật toán và dự đoán sự phát triển của hệ thống rời rạc.