# Tính đếm được của số nguyên và số hữu tỉ

Số nguyên trải dài về cả phía âm và phía dương. Số hữu tỉ còn có vô số giá trị nằm giữa hai giá trị khác nhau. Dù vậy, cả hai tập đều có thể được sắp vào một dãy mà mỗi phần tử xuất hiện ở một vị trí hữu hạn. Theo nghĩa lực lượng, chúng có cùng kích thước vô hạn với tập số tự nhiên.

Bài học thuộc chương **Lực lượng và vô hạn**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là xây dựng các cách liệt kê cụ thể, chứng minh không bỏ sót phần tử và xử lý biểu diễn phân số trùng nhau. Ta cũng phân biệt tính đếm được với việc có thứ tự tăng dần, có khoảng cách giữa các phần tử hoặc có thể lưu tất cả trong một cấu trúc hữu hạn.

## 1. “Đếm được” nghĩa là gì?

Trong bài này:

\[
\mathbb N=\{0,1,2,3,\ldots\}.
\]

Một tập \(S\) là **vô hạn đếm được** nếu tồn tại một song ánh:

\[
e:\mathbb N\to S.
\]

Nghĩa là có thể viết:

\[
S=\{s_0,s_1,s_2,\ldots\},
\]

trong đó mỗi phần tử của \(S\) xuất hiện đúng một lần.

Lực lượng đó thường ký hiệu:

\[
|S|=\aleph_0.
\]

Ta dùng “đếm được” theo nghĩa rộng gồm tập hữu hạn và tập vô hạn đếm được. Khi cần phân biệt, sẽ nói rõ “vô hạn đếm được”. Cả \(\mathbb Z\) và \(\mathbb Q\) trong bài thuộc trường hợp vô hạn.

### 1.1. Không cần hoàn thành danh sách vô hạn

Một phép liệt kê vô hạn không có bước cuối. Điều cần bảo đảm là:

> Với mỗi phần tử cụ thể của tập, có một chỉ số hữu hạn tại đó phần tử ấy xuất hiện.

Không có yêu cầu phải chạy đến hết danh sách rồi dừng.

### 1.2. Liệt kê chưa chắc theo thứ tự số học

Song ánh với \(\mathbb N\) chỉ gán số thứ tự cho các phần tử. Nó không cần giữ thứ tự \(<\) của chúng.

Đây là điểm then chốt khi liệt kê các số nguyên âm hoặc các phân số rất gần nhau.

## 2. Tập số nguyên là vô hạn đếm được

Ta có thể liệt kê:

\[
0,1,-1,2,-2,3,-3,4,-4,\ldots.
\]

Bảng đầu dãy:

| Chỉ số \(n\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| \(e(n)\) | 0 | 1 | -1 | 2 | -2 | 3 | -3 | 4 | -4 |

Định nghĩa chính xác:

\[
e(0)=0,
\]

\[
e(2k-1)=k\qquad(k\ge1),
\]

\[
e(2k)=-k\qquad(k\ge1).
\]

Mỗi chỉ số tự nhiên nằm đúng một trong ba trường hợp: bằng \(0\), lẻ dương hoặc chẵn dương.

### 2.1. Không bỏ sót số nguyên

- Số \(0\) xuất hiện tại chỉ số \(0\).
- Số nguyên dương \(k\) xuất hiện tại chỉ số \(2k-1\).
- Số nguyên âm \(-k\), với \(k\ge1\), xuất hiện tại chỉ số \(2k\).

Vậy \(e\) toàn ánh lên \(\mathbb Z\).

### 2.2. Không lặp số nguyên

Giá trị \(0\) chỉ ở trường hợp đầu. Giá trị dương chỉ được tạo từ các chỉ số lẻ dương, và mỗi \(k\) có đúng một chỉ số \(2k-1\). Giá trị âm tương tự có đúng một chỉ số \(2k\).

Vậy \(e\) đơn ánh. Do đó:

\[
\boxed{|\mathbb Z|=|\mathbb N|=\aleph_0.}
\]

Tập số tự nhiên là một tập con thực sự của số nguyên, nhưng hai tập vô hạn vẫn có cùng lực lượng.

## 3. Một cách đánh mã ngược cho số nguyên

Song ánh trên có ánh xạ ngược từ \(\mathbb Z\) đến \(\mathbb N\):

\[
code(z)=
\begin{cases}
0,&z=0,\\
2z-1,&z>0,\\
-2z,&z<0.
\end{cases}
\]

Ví dụ:

\[
code(3)=5,
\qquad code(-3)=6.
\]

Mỗi số nguyên được gán một mã tự nhiên duy nhất, và mọi mã tự nhiên được dùng.

Việc có một công thức cụ thể giúp kiểm tra song ánh trực tiếp. Không cần nói chung chung rằng “vô hạn cộng thêm vô hạn vẫn vô hạn”; khẳng định về lực lượng cần được bảo đảm bằng một tương ứng.

## 4. Vì sao không thể bắt đầu ở số nguyên nhỏ nhất?

Tập \(\mathbb Z\) không có số nhỏ nhất. Với mọi số nguyên \(z\), số \(z-1\) còn nhỏ hơn.

Vì vậy, không thể liệt kê toàn bộ \(\mathbb Z\) theo cách “bắt đầu từ số nhỏ nhất rồi tăng dần”. Nhưng điều đó không ngăn việc liệt kê theo thứ tự xen kẽ dương–âm.

Một tập không có phần tử nhỏ nhất vẫn có thể đếm được. Thứ tự số học và lực lượng là hai cấu trúc khác nhau.

Cách liệt kê cũng không duy nhất. Chẳng hạn, có thể đặt số âm trước số dương ở mỗi độ lớn, miễn chứng minh được mọi phần tử xuất hiện đúng một lần.

## 5. Chuẩn bị cho số hữu tỉ: một giá trị có nhiều phân số biểu diễn

Mọi số hữu tỉ có thể viết:

\[
r=\frac pq,
\qquad p\in\mathbb Z,
\quad q\in\mathbb Z_{>0}.
\]

Ta có thể yêu cầu mẫu dương bằng cách chuyển dấu lên tử.

Nhưng nhiều cặp tử–mẫu cho cùng giá trị:

\[
\frac12=\frac24=\frac36=\cdots.
\]

Vì vậy, liệt kê các cặp \((p,q)\) chưa tự cho một danh sách không lặp của các số hữu tỉ.

Có hai hướng xử lý:

- Cho phép lặp để chứng minh mọi giá trị đều được liệt kê, rồi loại các lần lặp.
- Chỉ liệt kê phân số tối giản ngay từ đầu.

Bài học dùng cách thứ hai để có một song ánh rõ ràng.

Với số hữu tỉ dương, biểu diễn tối giản:

\[
\frac pq,
\qquad p,q\ge1,
\quad\gcd(p,q)=1,
\]

là duy nhất khi giữ mẫu dương. Ký hiệu \(\gcd\) là ước chung lớn nhất.

## 6. Vì sao duyệt từng hàng vô hạn sẽ bỏ sót?

Các phân số dương có thể sắp vào một bảng theo tử và mẫu:

| Tử / Mẫu | 1 | 2 | 3 | 4 | ... |
|---|---|---|---|---|---|
| 1 | \(1/1\) | \(1/2\) | \(1/3\) | \(1/4\) | ... |
| 2 | \(2/1\) | \(2/2\) | \(2/3\) | \(2/4\) | ... |
| 3 | \(3/1\) | \(3/2\) | \(3/3\) | \(3/4\) | ... |
| 4 | \(4/1\) | \(4/2\) | \(4/3\) | \(4/4\) | ... |

Nếu chạy hết hàng đầu trước khi sang hàng thứ hai, ta sẽ ở mãi trong:

\[
1/1,1/2,1/3,\ldots
\]

và không đến \(2/1\) tại bất kỳ bước hữu hạn nào.

Giải pháp là chia việc duyệt thành các giai đoạn **hữu hạn**, sao cho mọi ô nằm trong một giai đoạn hữu hạn. Các đường chéo có tổng tử và mẫu cố định đáp ứng điều đó.

## 7. Liệt kê số hữu tỉ dương theo đường chéo

Xét lần lượt:

\[
s=p+q=2,3,4,\ldots.
\]

Ở mỗi \(s\), duyệt:

\[
p=1,2,\ldots,s-1,
\qquad q=s-p.
\]

Chỉ giữ phân số \(p/q\) khi \(\gcd(p,q)=1\).

| Tổng \(s\) | Các cặp tử–mẫu | Các giá trị được giữ |
|---|---|---|
| 2 | \((1,1)\) | \(1\) |
| 3 | \((1,2),(2,1)\) | \(1/2,2\) |
| 4 | \((1,3),(2,2),(3,1)\) | \(1/3,3\) |
| 5 | \((1,4),(2,3),(3,2),(4,1)\) | \(1/4,2/3,3/2,4\) |
| 6 | \((1,5),(2,4),(3,3),(4,2),(5,1)\) | \(1/5,5\) |

Các phân số như \(2/2\), \(2/4\), \(3/3\) bị bỏ vì chưa tối giản.

Ta thu được dãy:

\[
r_0,r_1,r_2,\ldots
=
1,\frac12,2,\frac13,3,\frac14,\frac23,\frac32,4,\frac15,5,\ldots.
\]

Đây không phải thứ tự tăng dần của giá trị. Thứ tự được chọn để không ô nào bị trì hoãn vô hạn.

## 8. Chứng minh danh sách phân số dương là đầy đủ và không lặp

### 8.1. Mỗi phân số dương xuất hiện sau hữu hạn bước

Lấy \(r\in\mathbb Q_{>0}\) tùy ý. Viết tối giản:

\[
r=\frac pq,
\qquad p,q\ge1,
\quad\gcd(p,q)=1.
\]

Ô \((p,q)\) nằm trên đường chéo:

\[
s=p+q.
\]

Trước đó chỉ có hữu hạn đường chéo, và mỗi đường chéo chỉ có hữu hạn ô. Khi đến \(s\), thuật toán xét \((p,q)\) và giữ nó vì phân số tối giản.

Do đó, \(r\) xuất hiện tại một vị trí hữu hạn.

### 8.2. Không có hai lần xuất hiện cùng một giá trị

Giả sử hai phân số tối giản với tử, mẫu dương có cùng giá trị:

\[
\frac pq=\frac{p'}{q'}.
\]

Tính duy nhất của biểu diễn tối giản cho \(p=p'\), \(q=q'\). Mỗi cặp được xét đúng một lần, tại đường chéo \(p+q\). Vì vậy giá trị không lặp.

### 8.3. Danh sách có vô hạn phần tử

Mỗi số nguyên dương \(k\) xuất hiện dưới dạng \(k/1\), luôn tối giản. Chúng là những giá trị phân biệt, nên danh sách không hữu hạn.

Vậy có một song ánh giữa \(\mathbb N\) và \(\mathbb Q_{>0}\):

\[
\boxed{|\mathbb Q_{>0}|=\aleph_0.}
\]

Việc bỏ một số ô do phân số chưa tối giản không làm mất giá trị, vì mỗi giá trị đã có một biểu diễn tối giản riêng.

## 9. Mở rộng đến toàn bộ số hữu tỉ

Từ danh sách số hữu tỉ dương \(r_0,r_1,\ldots\), tạo:

\[
0,r_0,-r_0,r_1,-r_1,r_2,-r_2,\ldots.
\]

Định nghĩa:

\[
e_{\mathbb Q}(0)=0,
\]

\[
e_{\mathbb Q}(2k+1)=r_k,
\qquad
 e_{\mathbb Q}(2k+2)=-r_k
\qquad(k\ge0).
\]

Các giá trị đầu là:

\[
0,1,-1,\frac12,-\frac12,2,-2,\frac13,-\frac13,3,-3,\ldots.
\]

### 9.1. Toàn ánh

- \(0\) xuất hiện đầu tiên.
- Mỗi số hữu tỉ dương là một \(r_k\).
- Mỗi số hữu tỉ âm là \(-r_k\) với một số hữu tỉ dương \(r_k\).

### 9.2. Đơn ánh

Không giá trị dương nào bằng một giá trị âm hoặc bằng \(0\). Trong mỗi phía, danh sách \(r_k\) không lặp. Vì vậy, toàn bộ danh sách không lặp.

Do đó:

\[
\boxed{|\mathbb Q|=|\mathbb N|=\aleph_0.}
\]

Kết hợp với phần số nguyên:

\[
\boxed{|\mathbb Z|=|\mathbb Q|=\aleph_0.}
\]

Dù \(\mathbb Z\subsetneq\mathbb Q\), hai tập vẫn có cùng lực lượng vô hạn.

## 10. Mã giả cho phép liệt kê

### 10.1. Liệt kê số hữu tỉ dương

```text
function enumerate_positive_rationals():
    s = 2
    while true:
        for p from 1 to s - 1:
            q = s - p
            if gcd(p, q) == 1:
                emit rational(p, q)
        s = s + 1
```

Mỗi giai đoạn \(s\) hữu hạn. Với một phân số tối giản cụ thể \(p/q\), giai đoạn \(p+q\) bảo đảm nó được phát ra.

### 10.2. Liệt kê toàn bộ số hữu tỉ

```text
emit 0
for each r from enumerate_positive_rationals():
    emit r
    emit -r
```

Đây là một bộ sinh vô hạn có chủ ý. Nó không hoàn thành toàn bộ danh sách, nhưng mỗi giá trị cụ thể xuất hiện sau hữu hạn bước.

Mã giả dùng số nguyên toán học và phân số chính xác. Phép kiểm tra ước chung lớn nhất được thực hiện hữu hạn cho từng cặp số nguyên dương. Mỗi giai đoạn cũng luôn có các phân số tối giản, chẳng hạn \((s-1)/1\), nên việc lọc không làm danh sách dừng tạo giá trị mới.

Một triển khai có kiểu số và bộ nhớ hữu hạn chỉ mô phỏng được một phần hữu hạn của quá trình. Điều đó không thay đổi phát biểu về lực lượng trong mô hình toán học.

## 11. Dày đặc không có nghĩa không đếm được

Giữa hai số hữu tỉ \(a<b\), trung điểm:

\[
\frac{a+b}{2}
\]

là số hữu tỉ và nằm giữa chúng. Vì vậy, số hữu tỉ không có các “hàng xóm kế tiếp” theo thứ tự số như số nguyên.

Mạnh hơn, \(\mathbb Q\) dày đặc trong \(\mathbb R\): giữa mọi hai số thực \(a<b\) đều có số hữu tỉ. Một cách thấy là chọn số nguyên dương \(N\) sao cho:

\[
\frac1N<b-a.
\]

Đặt \(k=\lfloor Na\rfloor+1\). Khi đó:

\[
a<\frac kN\le a+\frac1N<b.
\]

Tuy vậy, cách duyệt theo đường chéo vẫn liệt kê mọi số hữu tỉ ở một vị trí hữu hạn.

Hai khái niệm trả lời hai câu hỏi khác nhau:

- Dày đặc nói về việc có phần tử trong các khoảng của thứ tự.
- Đếm được nói về sự tồn tại của một song ánh với số tự nhiên.

Một tập có thể vừa dày đặc vừa đếm được.

## 12. Không thể liệt kê các số hữu tỉ dương theo thứ tự tăng dần

Nếu một danh sách tăng dần bao phủ mọi số hữu tỉ dương, phần tử đầu phải là số hữu tỉ dương nhỏ nhất. Nhưng với mọi \(r>0\):

\[
0<r/2<r.
\]

Không có số hữu tỉ dương nhỏ nhất, nên không có cách liệt kê tăng dần như vậy.

Điều này không mâu thuẫn với tính đếm được. Danh sách theo đường chéo không tăng dần, và định nghĩa đếm được không yêu cầu tăng dần.

Tương tự, việc không có phần tử nhỏ nhất đã không ngăn ta liệt kê \(\mathbb Z\).

## 13. Từ phép liệt kê đến biểu diễn dữ liệu

Mỗi số hữu tỉ có thể biểu diễn chính xác bằng một cặp số nguyên với mẫu khác \(0\); dùng mẫu dương và phân số tối giản cho một dạng biểu diễn chuẩn.

Ví dụ:

\[
\frac{8}{12}\longmapsto\frac23.
\]

Phép liệt kê trong bài dùng đúng các biểu diễn chuẩn dương rồi xử lý dấu, nên một giá trị không bị tính thành nhiều phần tử vì các phân số tương đương.

Một số hữu tỉ có khai triển thập phân vô hạn, như \(1/3\), nhưng vẫn có biểu diễn phân số hữu hạn. Tính đếm được không đòi mọi số có số chữ số thập phân hữu hạn.

### 13.1. Đếm được không có nghĩa dùng một số bit cố định là đủ

Với \(b\) bit, chỉ có \(2^b\) cấu hình bit, nên chỉ biểu diễn được hữu hạn đối tượng nếu mỗi cấu hình biểu diễn nhiều nhất một đối tượng.

Tập \(\mathbb Q\) vô hạn. Các biểu diễn phân số của nó không có một cận chung hữu hạn cho độ dài tử và mẫu. Mỗi phân số có thể có mã hữu hạn, nhưng độ dài mã có thể lớn tùy ý.

Vì vậy, cần phân biệt “mỗi đối tượng có một biểu diễn hữu hạn” với “mọi đối tượng đều vừa trong một kích thước lưu trữ cố định”.

## 14. Những lỗi thường gặp

### 14.1. Cho rằng số âm làm lực lượng số nguyên tăng gấp đôi theo trực giác hữu hạn

Một tương ứng cụ thể đã cho \(|\mathbb Z|=\aleph_0\). Các phép so sánh hữu hạn không chuyển máy móc sang tập vô hạn.

### 14.2. Duyệt hết một hàng vô hạn trước khi sang hàng sau

Cách này trì hoãn các hàng sau mãi mãi. Cần chia quá trình thành giai đoạn hữu hạn như đường chéo.

### 14.3. Đếm biểu diễn phân số như những số khác nhau

\(1/2\) và \(2/4\) là cùng phần tử của \(\mathbb Q\). Muốn danh sách không lặp, cần tối giản hoặc loại các giá trị trùng.

### 14.4. Cho rằng có lặp thì hoàn toàn không chứng minh được tính đếm được

Một danh sách có lặp nhưng bao phủ mọi phần tử vẫn có thể chứng minh tập không vượt quá lực lượng đếm được, nếu mỗi phần tử thực sự xuất hiện ở một vị trí hữu hạn. Nhưng để khẳng định chính danh sách là một song ánh, cần tính duy nhất của vị trí hoặc một cách loại lặp hợp lệ.

Trong bài, dùng phân số tối giản giải quyết yêu cầu ấy trực tiếp.

### 14.5. Nhầm dày đặc với không đếm được

Có vô số phân số trong một khoảng không ngăn việc gán chỉ số tự nhiên cho chúng. Thứ tự và lực lượng là hai vấn đề khác nhau.

### 14.6. Cho rằng liệt kê phải tăng dần hoặc phải kết thúc

Không điều nào thuộc định nghĩa. Cần mọi phần tử có vị trí hữu hạn; không cần có bước cuối.

### 14.7. Suy từ số hữu tỉ sang số thực mà không có chứng minh

Phép liệt kê trong bài bao phủ các phân số, tức số hữu tỉ. Nó chưa nói gì về mọi số thực không phải hữu tỉ. Không được mở rộng kết luận chỉ vì \(\mathbb Q\) dày đặc trong \(\mathbb R\).

## 15. Quy trình chứng minh một tập vô hạn có thể liệt kê

1. Nêu rõ tập và tiêu chuẩn hai biểu diễn có cùng một giá trị.
2. Xây một thứ tự duyệt gồm các giai đoạn hữu hạn.
3. Với phần tử tùy ý, chỉ ra giai đoạn hữu hạn chứa nó.
4. Kiểm tra hoặc loại việc xuất hiện lặp nếu cần một song ánh.
5. Chứng minh danh sách có vô hạn phần tử phân biệt.
6. Kết luận có thể đánh chỉ số bằng \(\mathbb N\).

Điểm quyết định không phải hình dung được một bảng vô hạn, mà là chứng minh mọi ô hoặc mọi giá trị cần thiết được đến sau hữu hạn bước.

## 16. Bài tập có lời giải

### Bài 1: Chỉ số của số nguyên

Theo phép liệt kê \(0,1,-1,2,-2,\ldots\), số \(5\) và \(-5\) xuất hiện ở chỉ số nào?

**Lời giải:** \(5\) ở \(2\cdot5-1=9\); \(-5\) ở \(2\cdot5=10\), với chỉ số bắt đầu từ \(0\).

### Bài 2: Không có số nguyên nhỏ nhất

Việc \(\mathbb Z\) không có số nhỏ nhất có bác bỏ tính đếm được không?

**Lời giải:** không. Đếm được không yêu cầu phép liệt kê theo thứ tự tăng dần. Cách xen kẽ quanh \(0\) vẫn tạo song ánh với \(\mathbb N\).

### Bài 3: Đường chéo của một phân số

Phân số tối giản \(5/2\) được xét trên đường chéo nào? Phân số \(8/12\) sẽ được giữ nguyên ở đường chéo \(20\) không?

**Lời giải:** \(5/2\) ở đường chéo \(5+2=7\). Phân số \(8/12\) không được giữ vì có ước chung \(4\); giá trị của nó là \(2/3\), đã xuất hiện ở đường chéo \(5\).

### Bài 4: Vì sao không bỏ sót?

Một số hữu tỉ dương có biểu diễn tối giản \(p/q\). Hãy nêu lý do nó xuất hiện sau hữu hạn bước.

**Lời giải:** nó được xét tại đường chéo \(p+q\). Trước đó có hữu hạn đường chéo và mỗi đường chéo có hữu hạn ô; điều kiện tối giản bảo đảm nó không bị loại.

### Bài 5: Thứ tự tăng dần

Có thể bắt đầu danh sách mọi số hữu tỉ dương bằng một phần tử nhỏ nhất không?

**Lời giải:** không. Với mọi ứng viên \(r>0\), số \(r/2\) là hữu tỉ dương nhỏ hơn. Không có phần tử nhỏ nhất, nhưng vẫn có phép liệt kê không theo thứ tự tăng dần.

### Bài 6: Giá trị và biểu diễn

Một danh sách chứa \(1/2,2/4,3/6\) đã chứa ba số hữu tỉ phân biệt chưa?

**Lời giải:** chưa. Ba phân số biểu diễn cùng giá trị \(1/2\). Để đếm phần tử của \(\mathbb Q\), phải nhận diện những biểu diễn tương đương.

### Bài 7: Dày đặc và đếm được

Giữa hai số hữu tỉ luôn có một số hữu tỉ khác. Vì sao điều đó không mâu thuẫn với danh sách theo đường chéo?

**Lời giải:** tính dày đặc ràng buộc thứ tự số học, còn danh sách chỉ gán một chỉ số hữu hạn cho mỗi giá trị. Các phần tử ở vị trí liên tiếp trong danh sách không cần là hàng xóm theo thứ tự số.

### Bài 8: Biểu diễn bằng bit cố định

Có thể dùng một kiểu dữ liệu có đúng \(64\) bit để biểu diễn chính xác mọi số hữu tỉ khác nhau bằng những cấu hình khác nhau không?

**Lời giải:** không. Chỉ có \(2^{64}\) cấu hình, là hữu hạn, trong khi \(\mathbb Q\) vô hạn. Biểu diễn từng phân số hữu hạn không có nghĩa tồn tại một cận chung \(64\) bit cho tất cả phân số.

## 17. Điều cần giữ khi so sánh lực lượng

Số nguyên được liệt kê bằng cách xen kẽ hai phía quanh \(0\). Số hữu tỉ được liệt kê bằng các phân số tối giản trên những đường chéo hữu hạn, rồi thêm \(0\) và dấu âm. Các cách xây dựng này cho song ánh với \(\mathbb N\), nên cả hai tập có lực lượng \(\aleph_0\).

Khi chứng minh tính đếm được, hãy kiểm tra vị trí hữu hạn của phần tử tùy ý và phân biệt giá trị với biểu diễn. Không cần thứ tự tăng dần hay một bước kết thúc toàn danh sách; cần một phép liệt kê không bỏ sót và, khi dùng làm song ánh, không lặp phần tử.