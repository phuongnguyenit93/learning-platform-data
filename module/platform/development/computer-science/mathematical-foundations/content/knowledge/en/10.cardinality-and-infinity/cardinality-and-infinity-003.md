# Tập vô hạn đếm được và cách xây dựng phép liệt kê

Một tập vô hạn đếm được có thể được ghép một–một với các số tự nhiên. Ta có thể đặt các phần tử thành một danh sách vô hạn sao cho mỗi phần tử xuất hiện ở một vị trí hữu hạn và không bị lặp.

Điều đó không có nghĩa việc đếm toàn bộ tập sẽ kết thúc. Với mỗi phần tử cụ thể, phải có một chỉ số hữu hạn dành cho nó; còn toàn bộ danh sách vẫn kéo dài vô hạn.

Bài học thuộc chương **Lực lượng và vô hạn**, trình bày các cách xây dựng phép liệt kê cho số nguyên, cặp số tự nhiên, số hữu tỉ và chuỗi hữu hạn. Những cách này cũng gợi nguyên tắc tổ chức tìm kiếm để không bỏ quên một nhóm ứng viên vô hạn.

## 1. Định nghĩa và quy ước

Trong bài này:

\[
\mathbb N=\{0,1,2,\ldots\}.
\]

Một tập \(A\) là **vô hạn đếm được** nếu tồn tại một song ánh:

\[
e:\mathbb N\rightarrow A.
\]

Khi đó:

\[
A=\{e(0),e(1),e(2),\ldots\},
\]

với mỗi phần tử của \(A\) xuất hiện đúng một lần. Ta viết:

\[
|A|=\aleph_0.
\]

Ký hiệu \(\aleph_0\) chỉ lực lượng của tập số tự nhiên.

Một số tài liệu dùng “đếm được” để bao gồm cả tập hữu hạn. Trong bài, khi nói “có nhiều nhất đếm được”, ta cho phép hữu hạn hoặc vô hạn đếm được; còn “vô hạn đếm được” luôn có nghĩa vô hạn và có song ánh với \(\mathbb N\).

## 2. Những nghĩa vụ của một phép liệt kê

Để chứng minh một quy tắc \(e\) là song ánh từ \(\mathbb N\) đến \(A\), cần kiểm tra:

1. **Được xác định:** mỗi chỉ số \(n\in\mathbb N\) có một giá trị \(e(n)\).
2. **Đúng miền đích:** mọi \(e(n)\) đều thuộc \(A\).
3. **Không bỏ sót:** mỗi \(a\in A\) có một chỉ số hữu hạn \(n\) sao cho \(e(n)=a\).
4. **Không lặp:** nếu \(e(n)=e(m)\), thì \(n=m\).

Hai điều cuối chính là toàn ánh và đơn ánh.

Viết một vài phần tử đầu chỉ gợi ý danh sách. Phải có quy tắc đủ rõ để biết nó tiếp tục thế nào và vì sao mọi phần tử đều được bao phủ.

### Liệt kê có lặp vẫn có thể dùng làm bước trung gian

Nếu một dãy chứa mọi phần tử của \(A\) nhưng có lặp, ta mới có một toàn ánh từ \(\mathbb N\) đến \(A\). Khi \(A\) vô hạn, có thể giữ lần xuất hiện đầu tiên của mỗi giá trị để thu một danh sách không lặp.

Về mặt toán học, mỗi giá trị có một chỉ số xuất hiện đầu tiên, vì tập các chỉ số xuất hiện của nó là tập con không rỗng của \(\mathbb N\). Khi muốn thực hiện việc lọc bằng chương trình, còn cần cách biểu diễn và so sánh phần tử phù hợp.

Sự tồn tại của một song ánh là một khẳng định về lực lượng. Yêu cầu có một thuật toán tính danh sách theo mô hình cụ thể cần được phát biểu riêng. Các ví dụ chính trong bài đều đưa ra những quy tắc liệt kê cụ thể.

## 3. Ví dụ đơn giản: Số nguyên dương và số chẵn

Tập số nguyên dương \(\mathbb Z_{>0}\) vô hạn đếm được qua:

\[
e(n)=n+1.
\]

Mỗi số nguyên dương \(k\) có chỉ số \(k-1\), và hai chỉ số khác nhau cho hai giá trị khác nhau.

Tập số nguyên chẵn không âm:

\[
E=\{0,2,4,6,\ldots\}
\]

có song ánh:

\[
f:\mathbb N\rightarrow E,
\qquad f(n)=2n.
\]

Với \(2k\in E\), chỉ số là \(k\). Tính đơn ánh theo ngay từ \(2n=2m\Rightarrow n=m\).

Dù \(E\) là tập con thực sự của \(\mathbb N\), hai tập có cùng lực lượng. Tính chất “tập con thực sự có ít phần tử hơn” của tập hữu hạn không được áp dụng nguyên vẹn cho tập vô hạn.

## 4. Liệt kê toàn bộ số nguyên bằng cách xen kẽ

Không thể bắt đầu liệt kê \(\mathbb Z\) theo thứ tự tăng thông thường từ một số nguyên nhỏ nhất, vì số nguyên không có phần tử nhỏ nhất.

Có thể dùng thứ tự khác:

\[
0,1,-1,2,-2,3,-3,4,-4,\ldots
\]

Một công thức theo chỉ số là:

\[
e(n)=
\begin{cases}
-\dfrac n2 & \text{nếu }n\text{ chẵn},\\
\dfrac{n+1}{2} & \text{nếu }n\text{ lẻ}.
\end{cases}
\]

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| e(n) | 0 | 1 | -1 | 2 | -2 | 3 | -3 | 4 | -4 |

### Không bỏ sót

Nếu \(z>0\), chọn \(n=2z-1\), là số tự nhiên lẻ, thì \(e(n)=z\).

Nếu \(z\le0\), chọn \(n=-2z\), là số tự nhiên chẵn, thì \(e(n)=z\).

### Không lặp

Nhánh chẵn chỉ cho các số không dương, nhánh lẻ chỉ cho các số dương, nên hai nhánh không trùng nhau. Trong mỗi nhánh, công thức gán các giá trị khác nhau cho các chỉ số khác nhau.

Vậy \(e\) là song ánh và \(\mathbb Z\) vô hạn đếm được. \(\square\)

Đếm được không đòi hỏi phép liệt kê phải giữ thứ tự lớn–bé quen thuộc của phần tử.

## 5. Vì sao liệt kê từng hàng có thể bỏ sót?

Với các cặp \((m,n)\in\mathbb N^2\), có thể hình dung bảng:

```text
(0,0)  (0,1)  (0,2)  (0,3)  ...
(1,0)  (1,1)  (1,2)  (1,3)  ...
(2,0)  (2,1)  (2,2)  (2,3)  ...
  ...
```

Nếu nói “liệt kê hết hàng 0, rồi hàng 1”, ta không bao giờ xong hàng 0 sau hữu hạn bước. Cặp \((1,0)\) không nhận được vị trí hữu hạn nào trong quy trình đó.

Mỗi hàng riêng lẻ có thể liệt kê được, nhưng ghép các hàng theo cách dành vô hạn bước cho hàng đầu chưa tạo một phép liệt kê toàn bảng.

Cần một lịch duyệt dành cơ hội cho mọi hàng sau hữu hạn thời gian. Cách theo đường chéo đáp ứng điều này.

## 6. Liệt kê N² theo đường chéo

Nhóm các cặp theo tổng:

\[
t=m+n.
\]

Với mỗi \(t\), chỉ có hữu hạn cặp:

\[
(0,t),(1,t-1),\ldots,(t,0).
\]

Liệt kê lần lượt các đường chéo \(t=0,1,2,\ldots\):

| Tổng t | Các cặp được liệt kê |
|---|---|
| 0 | \((0,0)\) |
| 1 | \((0,1),(1,0)\) |
| 2 | \((0,2),(1,1),(2,0)\) |
| 3 | \((0,3),(1,2),(2,1),(3,0)\) |

Mỗi cặp \((m,n)\) nằm ở đường chéo hữu hạn \(t=m+n\). Trước đường chéo đó chỉ có hữu hạn đường, mỗi đường hữu hạn, nên cặp xuất hiện ở một vị trí hữu hạn.

Cặp không lặp vì tổng xác định duy nhất đường chéo, còn tọa độ thứ nhất xác định duy nhất vị trí trong đường.

### Một công thức đánh số cụ thể

Số cặp trước đường chéo tổng \(t\) là:

\[
1+2+\cdots+t=\frac{t(t+1)}2.
\]

Với quy tắc đi từ tọa độ thứ nhất 0 đến \(t\), đặt:

\[
\boxed{\pi(m,n)=\frac{(m+n)(m+n+1)}2+m.}
\]

Đây là chỉ số bắt đầu từ 0 của cặp \((m,n)\).

Ví dụ:

\[
\pi(2,3)=\frac{5\cdot6}{2}+2=17.
\]

Các chỉ số của đường chéo \(t\) tạo đoạn:

\[
\frac{t(t+1)}2,
\ldots,
\frac{(t+1)(t+2)}2-1.
\]

Các đoạn liên tiếp không chồng nhau và phủ \(\mathbb N\), nên \(\pi\) là song ánh từ \(\mathbb N^2\) đến \(\mathbb N\). Đảo cách đánh số đó cho một phép liệt kê \(\mathbb N\rightarrow\mathbb N^2\).

Vậy \(\mathbb N^2\) vô hạn đếm được. \(\square\)

## 7. Mở rộng sang những bộ hữu hạn nhiều tọa độ

Từ phép đánh số cặp, có thể tiếp tục mã hóa bộ ba bằng cách ghép hai lần:

\[
(m,n,p)\longmapsto\pi(\pi(m,n),p).
\]

Vì mỗi lần ghép là song ánh giữa hai tập tương ứng, ta có cách đánh số các bộ ba số tự nhiên. Tiếp tục tương tự cho \(\mathbb N^k\), với \(k\ge1\) cố định hữu hạn.

Kết hợp phép liệt kê \(\mathbb Z\) với cách duyệt cặp, ta cũng có thể liệt kê \(\mathbb Z^2\): duyệt \((i,j)\in\mathbb N^2\), rồi xuất \((e(i),e(j))\).

Cần giữ điều kiện số tọa độ là một số hữu hạn cố định trong lập luận này. Dãy vô hạn tọa độ là một kiểu đối tượng khác, chưa được bao phủ chỉ bằng việc lặp hữu hạn phép ghép cặp.

## 8. Liệt kê các số hữu tỉ dương

Mỗi số hữu tỉ dương có một biểu diễn phân số tối giản:

\[
\frac pq,
\qquad p,q\in\mathbb Z_{>0},
\qquad\gcd(p,q)=1.
\]

Với mẫu dương, biểu diễn tối giản của cùng một số hữu tỉ là duy nhất.

Ta duyệt các cặp \((p,q)\) theo tổng \(p+q=2,3,4,\ldots\), và chỉ giữ cặp có \(\gcd(p,q)=1\):

```text
với s = 2, 3, 4, ...:
    với p = 1, 2, ..., s - 1:
        q = s - p
        nếu gcd(p, q) = 1:
            xuất p/q
```

Những phần tử đầu là:

\[
1,\frac12,2,\frac13,3,\frac14,
\frac23,\frac32,4,\frac15,5,\ldots
\]

Ví dụ, ở tổng 4, cặp \((2,2)\) bị bỏ vì phân số chưa tối giản; số 1 đã được xuất từ \((1,1)\).

### Không bỏ sót

Với bất kỳ số hữu tỉ dương, lấy biểu diễn tối giản \(p/q\). Cặp này thuộc đường chéo hữu hạn \(p+q\), nên được xét và được giữ.

### Không lặp

Hai cặp khác nhau có tử và mẫu dương, tối giản không biểu diễn cùng một số hữu tỉ. Vì vậy mỗi giá trị chỉ được xuất một lần.

### Có vô hạn đầu ra

Các cặp \((1,q)\), với \(q\ge1\), đều tối giản và cho các giá trị khác nhau. Do đó việc lọc không làm danh sách trở thành hữu hạn. Mỗi vị trí đầu ra đều có thể được tìm sau hữu hạn cặp được xét.

Vậy tập số hữu tỉ dương là vô hạn đếm được.

## 9. Liệt kê toàn bộ Q

Gọi danh sách hữu tỉ dương vừa xây dựng là:

\[
r_1,r_2,r_3,\ldots.
\]

Xen kẽ số đối và thêm số 0:

\[
0,r_1,-r_1,r_2,-r_2,r_3,-r_3,\ldots.
\]

Những phần tử đầu là:

\[
0,1,-1,\frac12,-\frac12,2,-2,
\frac13,-\frac13,3,-3,\ldots.
\]

Số 0 xuất hiện một lần. Mọi số hữu tỉ khác 0 có một dấu và một độ lớn hữu tỉ dương, nên xuất hiện đúng một lần trong danh sách.

Do đó:

\[
|\mathbb Q|=\aleph_0.
\]

### Dày đặc không đồng nghĩa không đếm được

Giữa hai số hữu tỉ phân biệt \(a<b\), số \((a+b)/2\) là một số hữu tỉ khác nằm giữa. Vì vậy không có hai số hữu tỉ kề nhau theo thứ tự lớn–bé.

Điều này không cản phép liệt kê, vì danh sách không cần đi theo thứ tự tăng. Mật độ giữa các giá trị và lực lượng của cả tập là hai khái niệm khác nhau.

## 10. Liệt kê mọi chuỗi bit hữu hạn

Cho bảng chữ cái \(\Sigma=\{0,1\}\). Tập \(\Sigma^*\) gồm mọi chuỗi hữu hạn, bao gồm chuỗi rỗng \(\varepsilon\).

Liệt kê theo độ dài tăng dần, rồi theo thứ tự từ điển trong mỗi độ dài:

\[
\varepsilon,
0,1,
00,01,10,11,
000,001,010,011,100,101,110,111,\ldots
\]

Mỗi độ dài \(\ell\) có đúng \(2^\ell\) chuỗi, là một số hữu hạn. Mọi chuỗi có một độ dài hữu hạn, nên xuất hiện sau hữu hạn khối.

Nếu \(w\) có độ dài \(\ell\) và giá trị nhị phân \(v\in\{0,\ldots,2^\ell-1\}\), chỉ số của nó là:

\[
\boxed{index(w)=2^\ell-1+v.}
\]

Với chuỗi rỗng, quy ước giá trị \(v=0\), nên chỉ số là 0.

Ví dụ, chuỗi `101` có \(\ell=3\), \(v=5\), nên chỉ số là \(7+5=12\).

Độ dài phải được giữ trong mô hình: chuỗi `0` và `00` là hai phần tử khác nhau dù cùng có giá trị số bằng 0.

Cách liệt kê này mở rộng cho một bảng chữ cái hữu hạn không rỗng bằng cách xếp theo độ dài rồi theo thứ tự các ký tự đã chọn. Tập các chuỗi hợp lệ theo một quy tắc cú pháp là tập con của tập chuỗi hữu hạn, nên có nhiều nhất đếm được.

Các chuỗi có độ dài vô hạn là đối tượng khác. Cách xếp theo từng độ dài hữu hạn ở đây không liệt kê chúng.

## 11. Một tập con vô hạn của N cũng đếm được

Cho \(S\subseteq\mathbb N\) vô hạn. Có thể định nghĩa:

\[
s_0=\min S,
\]

và:

\[
s_{k+1}=\min\bigl(S\setminus\{s_0,\ldots,s_k\}\bigr).
\]

Sau khi bỏ hữu hạn phần tử khỏi một tập vô hạn, vẫn còn phần tử. Nguyên lý thứ tự tốt bảo đảm mỗi bước có minimum.

Danh sách tăng nghiêm ngặt, nên không lặp. Nó cũng không bỏ sót một \(s\in S\): nếu \(s\) chưa được chọn, mỗi lần chọn minimum còn lại phải cho giá trị không lớn hơn \(s\). Không thể tạo vô hạn giá trị khác nhau chỉ trong tập hữu hạn \(\{0,1,\ldots,s\}\). Vì vậy \(s\) phải xuất hiện.

Đây là một phép liệt kê về mặt toán học. Muốn thực hiện quy tắc bằng chương trình, phải có cách thích hợp để tìm hoặc kiểm tra các ứng viên thuộc \(S\); định nghĩa bằng minimum không tự cung cấp mọi chi tiết tính toán.

Kết quả này cũng giúp hiểu việc bỏ lặp khỏi một danh sách có lặp: các chỉ số xuất hiện đầu tiên tạo một tập con của \(\mathbb N\), và có thể được sắp tăng dần.

## 12. Ghép các danh sách bằng cách duyệt đường chéo

Giả sử đã có cách liệt kê cho từng tập \(A_0,A_1,A_2,\ldots\), mỗi tập có hữu hạn hoặc vô hạn đếm được phần tử.

Xếp danh sách của \(A_i\) thành hàng thứ \(i\). Duyệt các vị trí \((i,j)\) theo đường chéo, bỏ vị trí không có phần tử nếu hàng hữu hạn, rồi giữ lần xuất hiện đầu tiên của mỗi giá trị.

Mỗi phần tử của hợp nằm ở một hàng và một vị trí hữu hạn nào đó, nên được gặp. Do đó hợp có nhiều nhất đếm được phần tử.

Nếu hợp là vô hạn, phép bỏ lặp cho một danh sách vô hạn không lặp, nên hợp vô hạn đếm được. Nếu hợp hữu hạn, không được kết luận nó vô hạn chỉ vì có vô hạn hàng.

Ví dụ, nếu \(A_i=\{0\}\) với mọi \(i\), hợp chỉ có một phần tử. Còn tập chuỗi hữu hạn là hợp theo độ dài của các tập chuỗi độ dài cố định; các khối độ dài tạo cách liệt kê đã trình bày.

Khi diễn giải cách duyệt như thuật toán, cần bảo đảm có thể truy cập vị trí của từng hàng và nhận diện phần tử trùng. Phần lập luận về bao phủ và phần điều kiện thực thi cần được giữ rõ ràng.

## 13. Nguyên tắc công bằng khi tìm kiếm

Duyệt đường chéo minh họa một nguyên tắc: mỗi nhóm ứng viên phải được xử lý sau một số bước hữu hạn, thay vì để một nhóm vô hạn chiếm toàn bộ quá trình.

Nếu tìm trên cặp \((m,n)\), việc tăng dần tổng \(m+n\) bảo đảm một cặp đích cụ thể sẽ được xét. Đây là một bảo đảm về lịch duyệt, chưa tự bảo đảm toàn bộ công việc tìm kiếm kết thúc nếu không có đích.

Mỗi thao tác kiểm tra ứng viên cũng phải kết thúc. Một lịch duyệt tốt vẫn có thể bị chặn nếu dừng mãi ở phép kiểm tra đầu tiên chưa hoàn thành.

Vì vậy, khi chuyển phép liệt kê thành chương trình tìm kiếm, cần kiểm tra cả cách phân phối lượt xét lẫn hành vi của công việc thực hiện ở từng lượt.

## 14. Những lỗi thường gặp

### Chỉ viết một đoạn đầu mà không chứng minh bao phủ

Một danh sách có vẻ đều đặn vẫn có thể bỏ một lớp phần tử. Hãy lấy phần tử tùy ý và chỉ ra vì sao nó có vị trí hữu hạn.

### Duyệt hết một nhóm vô hạn rồi mới sang nhóm sau

Không có thời điểm hữu hạn để hoàn thành nhóm đầu. Với bảng vô hạn, cần xen kẽ hoặc duyệt đường chéo.

### Đồng nhất đếm được với sắp tăng dần

\(\mathbb Z\) và \(\mathbb Q\) có phép liệt kê nhưng không được liệt kê bằng cách lấy một số nhỏ nhất rồi liên tiếp đi đến số kế tiếp theo thứ tự thông thường.

### Bỏ qua các giá trị lặp

Danh sách mọi phân số có thể lặp cùng một số hữu tỉ nhiều lần. Nếu tuyên bố song ánh, cần một quy tắc tránh lặp hoặc lọc lặp có căn cứ.

### Kết luận vô hạn từ hợp của vô hạn tập

Các tập có thể cùng chứa đúng một phần tử. Cần chứng minh hợp thực sự vô hạn nếu muốn dùng thuật ngữ “vô hạn đếm được”.

### Chuyển kết luận từ chuỗi hữu hạn sang chuỗi vô hạn

Một chuỗi hữu hạn có một độ dài tự nhiên để xếp vào một khối hữu hạn. Dãy vô hạn ký tự không có độ dài hữu hạn đó, nên chưa thuộc cách liệt kê này.

## 15. Bài tập có lời giải

### Bài 1: Chỉ số trong phép liệt kê số nguyên

Trong danh sách \(0,1,-1,2,-2,\ldots\), số \(-5\) ở chỉ số nào nếu bắt đầu từ 0?

**Lời giải:** Với số không dương \(z\), chỉ số là \(-2z\). Do đó \(-5\) ở chỉ số 10. Kiểm tra \(e(10)=-10/2=-5\).

### Bài 2: Chỉ số của một cặp

Dùng \(\pi(m,n)=(m+n)(m+n+1)/2+m\), tìm chỉ số của \((2,3)\).

**Lời giải:** Tổng bằng 5, trước đường chéo đó có 15 cặp. Vị trí trong đường là 2, nên chỉ số bằng 17.

### Bài 3: Phân số lặp

Vì sao cặp \((2,4)\) bị bỏ trong phép liệt kê hữu tỉ dương theo phân số tối giản?

**Lời giải:** \(\gcd(2,4)=2\), nên phân số chưa tối giản. Giá trị \(2/4=1/2\) đã có đại diện tối giản \((1,2)\), được xuất ở đường chéo tổng 3.

### Bài 4: Chuỗi bit

Tìm chỉ số của `101` trong thứ tự độ dài rồi từ điển đã dùng.

**Lời giải:** Có \(1+2+4=7\) chuỗi ngắn hơn độ dài 3. Giá trị nhị phân `101` là 5, nên chỉ số là 12.

### Bài 5: Hợp có vô hạn phần tử không?

Cho \(A_i=\{0\}\) với mọi \(i\in\mathbb N\). Hợp có vô hạn đếm được không?

**Lời giải:** Không. Hợp bằng \(\{0\}\), là tập hữu hạn. Nó có nhiều nhất đếm được phần tử nhưng không phải vô hạn đếm được.

### Bài 6: Phép liệt kê sai miền đích

Quy tắc \(e(n)=2n\) có chứng minh \(\mathbb N\) được liệt kê không lặp và không bỏ sót không?

**Lời giải:** Nó không lặp nhưng bỏ mọi số lẻ, nên không toàn ánh đến \(\mathbb N\). Quy tắc là một phép liệt kê đúng của tập số chẵn không âm, không phải của toàn bộ \(\mathbb N\).

## 16. Cách kiểm tra một phép liệt kê vô hạn

Hãy xác định tập đích, chỉ số bắt đầu và quy tắc tạo phần tử. Sau đó tách hai việc: chứng minh mỗi phần tử đích xuất hiện sau hữu hạn bước và chứng minh không có hai vị trí cho cùng một phần tử, hoặc nêu rõ bước lọc lặp.

Các kỹ thuật xen kẽ, duyệt theo tổng và chia thành các khối hữu hạn biến những tập có vẻ lớn thành một danh sách có cấu trúc. Điều cần giữ xuyên suốt là mọi phần tử cụ thể đều có cơ hội xuất hiện ở một vị trí hữu hạn, dù toàn bộ danh sách không có điểm kết thúc.