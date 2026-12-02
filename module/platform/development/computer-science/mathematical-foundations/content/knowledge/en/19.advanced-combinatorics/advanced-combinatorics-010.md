# Bổ đề Burnside trong đếm các cấu hình tương đương

## 1. Vì sao đối xứng làm bài toán đếm khó hơn?

Giả sử tô mỗi đỉnh của một hình vuông bằng một trong hai màu đỏ và xanh. Nếu bốn vị trí đỉnh đã được đánh số, có \(2^4=16\) cách tô.

Nhưng nếu hai cách tô được xem là giống nhau khi có thể quay hình vuông để biến cách này thành cách kia, số cấu hình thực sự khác nhau sẽ nhỏ hơn 16. Ta đang đếm **các lớp tương đương theo phép quay**, thay vì đếm các cách tô trên những vị trí được cố định nhãn.

Một ý tưởng dễ mắc là lấy \(16\) chia cho \(4\), vì hình vuông có bốn phép quay bảo toàn vị trí các đỉnh. Cách này cho 4, nhưng đáp án đúng là 6.

Nguyên nhân: một cấu hình không nhất thiết tạo ra bốn cách tô khác nhau khi quay. Cấu hình toàn đỏ không thay đổi qua bất kỳ phép quay nào, còn cấu hình chỉ có một đỉnh đỏ tạo ra bốn cách tô khác nhau.

**Bổ đề Burnside** xử lý chính xác việc các cấu hình có mức độ đối xứng khác nhau. Trong chương **Tổ hợp nâng cao**, nó kết nối nguyên lý đếm với quan hệ tương đương, tác động nhóm và phép đếm hai cách. Đây là nền tảng hữu ích khi mô hình hóa các đối tượng dữ liệu giống nhau sau khi đổi vị trí theo một tập phép biến đổi được cho phép.

## 2. Trước hết phải xác định “tương đương” có nghĩa gì

Cùng một tập cách tô có thể dẫn đến những đáp án khác nhau:

- Nếu vị trí các đỉnh có nhãn cố định và không được biến đổi, mọi bộ màu khác nhau đều được tính riêng.
- Nếu chỉ cho phép quay, hai cấu hình tương đương khi một phép quay biến cấu hình này thành cấu hình kia.
- Nếu cho phép cả quay lẫn phản xạ, ta gộp thêm những cấu hình là ảnh gương của nhau.
- Nếu còn cho phép đổi tên màu, đó là một quan hệ tương đương khác nữa.

Trong các ví dụ chính của bài, **tên màu được giữ nguyên**. Đỏ không được tự động đổi thành xanh. Chỉ vị trí mang màu được biến đổi.

Bổ đề Burnside không tự quyết định phép biến đổi nào nên được xem là hợp lệ. Đó là một phần của mô hình bài toán và phải được nêu rõ trước khi tính.

## 3. Nhóm đối xứng và tác động lên tập cấu hình

### 3.1. Nhóm hữu hạn ở mức cần dùng

Một nhóm hữu hạn \(G\) là một tập hữu hạn các phép biến đổi có phép hợp thành, thỏa các tính chất:

1. Hợp thành hai phép trong \(G\) vẫn thuộc \(G\).
2. Hợp thành có tính kết hợp.
3. Có phép đồng nhất \(e\), không làm thay đổi đối tượng.
4. Mỗi phép có một phép nghịch đảo cũng nằm trong \(G\).

Ví dụ, các phép quay bảo toàn hình vuông là:

\[
G=\{r_0,r_{90},r_{180},r_{270}\}.
\]

Quay \(90^\circ\) rồi quay \(180^\circ\) tương đương quay \(270^\circ\). Phép nghịch đảo của quay \(90^\circ\) là quay \(270^\circ\).

Nếu chọn riêng tập “đồng nhất và quay \(90^\circ\)” thì chưa có nhóm, vì hợp thành hai lần quay \(90^\circ\) cho quay \(180^\circ\), không nằm trong tập đã chọn.

### 3.2. Tác động nhóm

Cho \(X\) là tập hữu hạn các cấu hình. Một tác động của \(G\) lên \(X\) gán cho mỗi \(g\in G\), \(x\in X\) một cấu hình \(g\cdot x\), sao cho:

\[
e\cdot x=x,
\]

\[
(gh)\cdot x=g\cdot(h\cdot x).
\]

Phép biến đổi phải đưa cấu hình hợp lệ thành cấu hình hợp lệ. Ví dụ, nếu \(X\) chỉ gồm các cách tô có đúng hai đỉnh đỏ, phép quay vẫn bảo toàn điều kiện đó.

Nếu điều kiện lại là “đỉnh được đánh số 1 phải đỏ”, phép quay có thể biến một cấu hình hợp lệ thành cấu hình không còn thuộc \(X\). Khi đó toàn bộ nhóm quay không tác động lên tập \(X\) đã chọn, và không thể áp dụng Burnside trực tiếp với mô hình ấy.

## 4. Quỹ đạo, điểm cố định và nhóm ổn định

Ba khái niệm sau cần được phân biệt.

### 4.1. Quỹ đạo của một cấu hình

Quỹ đạo của \(x\in X\) là:

\[
\operatorname{Orb}(x)=\{g\cdot x:g\in G\}.
\]

Đây là tập tất cả cấu hình tương đương với \(x\). Các quỹ đạo chia \(X\) thành những lớp rời nhau.

Đếm cấu hình không tương đương chính là đếm số quỹ đạo, ký hiệu \(|X/G|\).

### 4.2. Tập điểm cố định của một phép biến đổi

Với \(g\in G\), đặt:

\[
\operatorname{Fix}(g)=\{x\in X:g\cdot x=x\}.
\]

Đây là các cấu hình không đổi sau khi thực hiện **phép \(g\) cụ thể**.

Chẳng hạn, một cách tô xen kẽ đỏ–xanh–đỏ–xanh quanh hình vuông được giữ nguyên bởi phép quay \(180^\circ\), nhưng không được giữ nguyên bởi quay \(90^\circ\).

### 4.3. Nhóm ổn định của một cấu hình

Với \(x\in X\), đặt:

\[
\operatorname{Stab}(x)=\{g\in G:g\cdot x=x\}.
\]

Ở đây ta giữ cấu hình \(x\) cố định và hỏi những phép biến đổi nào không làm nó thay đổi.

- \(\operatorname{Fix}(g)\) là tập **cấu hình**, ứng với một phép biến đổi.
- \(\operatorname{Stab}(x)\) là tập **phép biến đổi**, ứng với một cấu hình.

Đây là hai hướng nhìn của cùng điều kiện \(g\cdot x=x\).

## 5. Phát biểu bổ đề Burnside

Nếu nhóm hữu hạn \(G\) tác động lên tập hữu hạn \(X\), thì:

\[
\boxed{
|X/G|=\frac{1}{|G|}\sum_{g\in G}|\operatorname{Fix}(g)|.
}
\]

Nói bằng lời:

> Số lớp cấu hình tương đương bằng trung bình cộng số cấu hình được giữ nguyên bởi từng phép biến đổi trong nhóm.

Đây là trung bình theo **các phần tử của nhóm**, không phải trung bình theo các loại đối xứng mà không xét số lượng của từng loại. Nếu hai phép quay khác nhau có cùng số điểm cố định, cả hai vẫn đóng góp vào tổng.

Phép đồng nhất luôn giữ nguyên mọi cấu hình, nên:

\[
|\operatorname{Fix}(e)|=|X|.
\]

Các số hạng còn lại điều chỉnh cho sự tồn tại của những cấu hình có đối xứng riêng.

## 6. Chứng minh bằng đếm hai cách

Xét tập các cặp:

\[
\Omega=\{(g,x)\in G\times X:g\cdot x=x\}.
\]

### Cách 1: cố định phép biến đổi

Với mỗi \(g\), có \(|\operatorname{Fix}(g)|\) cấu hình được giữ nguyên. Do đó:

\[
|\Omega|=\sum_{g\in G}|\operatorname{Fix}(g)|.
\]

### Cách 2: cố định cấu hình

Với mỗi \(x\), có \(|\operatorname{Stab}(x)|\) phép giữ nguyên nó. Vì vậy:

\[
|\Omega|=\sum_{x\in X}|\operatorname{Stab}(x)|.
\]

Định lý quỹ đạo–ổn định cho biết:

\[
\boxed{|\operatorname{Orb}(x)|\,|\operatorname{Stab}(x)|=|G|.}
\]

Có thể hiểu công thức này bằng ánh xạ \(g\mapsto g\cdot x\): mỗi cấu hình trong quỹ đạo có đúng \(|\operatorname{Stab}(x)|\) phép biến đổi đưa \(x\) đến nó.

Trong cùng một quỹ đạo \(O\), mọi \(x\in O\) có \(|\operatorname{Stab}(x)|=|G|/|O|\). Vì vậy tổng đóng góp của quỹ đạo đó là:

\[
\sum_{x\in O}|\operatorname{Stab}(x)|
=|O|\frac{|G|}{|O|}=|G|.
\]

Mỗi quỹ đạo đóng góp đúng \(|G|\). Nếu có \(|X/G|\) quỹ đạo:

\[
\sum_{g\in G}|\operatorname{Fix}(g)|
=|G|\,|X/G|.
\]

Chia cho \(|G|\) thu được bổ đề Burnside.

Lập luận giải thích vì sao ta không cần mọi quỹ đạo có cùng kích thước: quỹ đạo nhỏ hơn có nhóm ổn định lớn hơn, và hai yếu tố bù nhau trong phép đếm các cặp.

## 7. Đếm cách tô được giữ nguyên bằng chu trình hoán vị

Giả sử có \(n\) vị trí, mỗi vị trí được tô một trong \(q\ge1\) màu có tên cố định. Một đối xứng \(g\) hoán vị các vị trí.

Để cách tô không đổi sau khi áp dụng \(g\), các vị trí nằm trong cùng một chu trình của hoán vị phải cùng màu.

Ví dụ, nếu:

\[
g=(1\ 2\ 3\ 4),
\]

thì bất biến đòi hỏi màu tại 1 bằng màu tại 2, tại 3 và tại 4. Cả bốn vị trí phải cùng màu.

Nếu:

\[
g=(1\ 3)(2\ 4),
\]

thì vị trí 1 và 3 cùng màu, vị trí 2 và 4 cùng màu. Hai cặp được chọn màu độc lập.

Nếu \(c(g)\) là số chu trình, kể cả chu trình độ dài 1, thì:

\[
\boxed{|\operatorname{Fix}(g)|=q^{c(g)}.}
\]

Công thức áp dụng khi mọi cách tô đều được phép. Nếu có ràng buộc số lượng màu hoặc điều kiện khác, phải đếm lại các cách gán màu cho chu trình đáp ứng điều kiện đó.

## 8. Ví dụ hoàn chỉnh: tô đỉnh hình vuông, chỉ xét quay

Đánh số bốn đỉnh theo chiều quanh hình vuông. Nhóm quay có bốn phần tử:

| Phép quay | Dạng chu trình trên bốn đỉnh | Số chu trình | Số cách tô cố định |
|---|---|---:|---:|
| \(0^\circ\) | \((1)(2)(3)(4)\) | 4 | \(q^4\) |
| \(90^\circ\) | \((1\ 2\ 3\ 4)\) | 1 | \(q\) |
| \(180^\circ\) | \((1\ 3)(2\ 4)\) | 2 | \(q^2\) |
| \(270^\circ\) | \((1\ 4\ 3\ 2)\) | 1 | \(q\) |

Theo Burnside:

\[
\boxed{N_{\mathrm{quay}}(q)=\frac{q^4+q^2+2q}{4}.}
\]

Với hai màu:

\[
N_{\mathrm{quay}}(2)=\frac{16+4+4}{4}=6.
\]

Sáu loại có thể mô tả như sau:

1. Không có đỉnh đỏ.
2. Có đúng một đỉnh đỏ.
3. Có đúng hai đỉnh đỏ kề nhau.
4. Có đúng hai đỉnh đỏ đối diện nhau.
5. Có đúng ba đỉnh đỏ.
6. Cả bốn đỉnh đỏ.

Các kích thước quỹ đạo tương ứng là \(1,4,4,2,4,1\), tổng bằng 16. Quỹ đạo không đồng đều là lý do phép chia \(16/4\) thất bại.

Với ba màu có tên cố định:

\[
N_{\mathrm{quay}}(3)=\frac{81+9+6}{4}=24.
\]

## 9. Nếu cho phép thêm phản xạ

Nhóm đối xứng đầy đủ của hình vuông, thường ký hiệu \(D_4\), có tám phần tử theo quy ước của bài này:

- Bốn phép quay.
- Hai phản xạ qua đường chéo nối hai đỉnh đối diện.
- Hai phản xạ qua đường nối trung điểm hai cạnh đối diện.

Các phép quay đóng góp như trên. Với phản xạ:

- Qua một đường chéo: hai đỉnh trên trục được giữ riêng, hai đỉnh còn lại đổi chỗ. Có ba chu trình, nên \(q^3\) cách tô cố định.
- Qua đường nối trung điểm cạnh: bốn đỉnh chia thành hai cặp đổi chỗ. Có hai chu trình, nên \(q^2\) cách tô cố định.

Do đó:

\[
\begin{aligned}
N_{\mathrm{quay+gương}}(q)
&=\frac{q^4+q^2+2q+2q^3+2q^2}{8}\\
&=\boxed{\frac{q^4+2q^3+3q^2+2q}{8}}.
\end{aligned}
\]

Với ba màu:

\[
N_{\mathrm{quay+gương}}(3)
=\frac{81+54+27+6}{8}=21.
\]

So với 24 lớp khi chỉ xét quay, một số lớp được gộp thêm khi cho phép phản xạ. Với hai màu, cả hai mô hình tình cờ đều cho 6; điều đó không có nghĩa phép quay và phản xạ luôn tạo cùng quan hệ tương đương.

Tên gọi “vòng cổ”, “vòng tay” trong các đề bài có thể dùng với quy ước khác nhau. Hãy đọc mô tả xem có được lật mặt hay không để chọn đúng nhóm biến đổi.

## 10. Công thức cho vòng gồm \(n\) vị trí

Xét \(n\ge1\) vị trí xếp trên một vòng, mỗi vị trí có \(q\) lựa chọn màu. Chỉ xét tương đương theo phép quay, không xét phản xạ.

Quay \(r\) bước, với \(0\le r<n\), tạo ra

\[
\gcd(n,r)
\]

chu trình, mỗi chu trình có độ dài \(n/\gcd(n,r)\). Quy ước \(\gcd(n,0)=n\) cho phép quay đồng nhất.

Bởi vậy:

\[
\boxed{
N(n,q)=\frac1n\sum_{r=0}^{n-1}q^{\gcd(n,r)}.
}
\]

Ví dụ, với sáu vị trí và hai màu, số chu trình của các phép quay lần lượt là \(6,1,2,3,2,1\):

\[
N(6,2)=\frac{2^6+2^1+2^2+2^3+2^2+2^1}{6}
=\frac{84}{6}=14.
\]

Lý do xuất hiện ước chung lớn nhất là phép quay \(r\) bước đưa vị trí \(i\) đến \(i+r\pmod n\). Số bước nhỏ nhất để trở lại vị trí ban đầu là số nguyên dương \(t\) thỏa \(tr\equiv0\pmod n\), tức \(t=n/\gcd(n,r)\). Chia \(n\) vị trí cho độ dài mỗi chu trình cho số chu trình nêu trên.

## 11. Ràng buộc số lượng màu: không thể luôn dùng \(q^{c(g)}\)

Tô bốn đỉnh hình vuông bằng đỏ và xanh, nhưng yêu cầu **đúng hai đỉnh đỏ**. Ta vẫn chỉ xét phép quay.

Tập cấu hình hợp lệ được bảo toàn bởi mọi phép quay, nên Burnside vẫn áp dụng. Tuy nhiên, số điểm cố định phải được tính trong tập có ràng buộc:

| Phép quay | Số cách tô hợp lệ được giữ nguyên | Giải thích |
|---|---:|---|
| \(0^\circ\) | \(\binom42=6\) | Chọn hai đỉnh đỏ bất kỳ |
| \(90^\circ\) | 0 | Bất biến đòi hỏi cả bốn đỉnh cùng màu |
| \(180^\circ\) | 2 | Chọn một trong hai cặp đỉnh đối diện làm cặp đỏ |
| \(270^\circ\) | 0 | Tương tự quay \(90^\circ\) |

Kết quả:

\[
\frac{6+0+2+0}{4}=2.
\]

Hai loại là “hai đỉnh đỏ kề nhau” và “hai đỉnh đỏ đối diện”.

### Cách dùng độ dài chu trình

Nếu \(g\) có các chu trình dài \(\ell_1,\ldots,\ell_s\), một cách tô đỏ–xanh bất biến phải chọn màu cho từng chu trình. Tô đỏ chu trình thứ \(i\) đóng góp \(\ell_i\) đỉnh đỏ; tô xanh đóng góp 0.

Vì vậy số cách tô bất biến có đúng \(a\) đỉnh đỏ là:

\[
\boxed{[t^a]\prod_{i=1}^{s}(1+t^{\ell_i}).}
\]

Ký hiệu \([t^a]\) nghĩa là lấy hệ số của \(t^a\). Với phép quay \(180^\circ\), hai chu trình đều dài 2 nên biểu thức là \((1+t^2)^2\), có hệ số của \(t^2\) bằng 2.

## 12. Quy trình áp dụng Burnside

Một lời giải nên đi theo các bước sau:

1. **Xác định tập \(X\):** một cấu hình gồm những thông tin nào, có những ràng buộc gì?
2. **Xác định nhóm \(G\):** những phép biến đổi nào được xem là không tạo cấu hình mới?
3. **Kiểm tra tính bảo toàn:** mọi \(g\in G\) có đưa cấu hình hợp lệ thành cấu hình hợp lệ không?
4. **Phân loại phần tử nhóm:** gom những phép có cùng cách đếm điểm cố định để giảm công việc.
5. **Tính \(|\operatorname{Fix}(g)|\):** dựa vào chu trình hoặc một lập luận riêng nếu có ràng buộc.
6. **Cộng có trọng số theo số phép:** một loại có \(a\) phép thì đóng góp \(a\) lần số điểm cố định của một phép.
7. **Chia cho \(|G|\):** đây là bước kết luận của Burnside.

Kết quả phải là số nguyên không âm. Nếu nhận được phân số, cần kiểm tra việc liệt kê nhóm, số lượng mỗi loại và cách tính điểm cố định. Tính nguyên là một kiểm tra hữu ích, nhưng một kết quả nguyên vẫn có thể sai nếu mô hình ban đầu sai.

## 13. Góc nhìn thuật toán

Khi nhóm được biểu diễn thành danh sách các hoán vị trên \(n\) vị trí, bài toán tô màu không ràng buộc có thể tính như sau:

```text
sum = 0
for each permutation g in G:
    visited = array of n false values
    cycles = 0
    for each position i:
        if visited[i] is false:
            cycles = cycles + 1
            follow g from i until returning to a visited position
            mark all positions encountered as visited
    sum = sum + q^cycles
return sum / size(G)
```

Đầu vào phải thực sự là toàn bộ một nhóm tác động đang dùng. Chỉ đưa các phép sinh như “quay một bước” vào danh sách rồi lấy trung bình trên danh sách ấy là sai; cần bao gồm cả các phép hợp thành tạo nên nhóm, kể cả phép đồng nhất.

Mỗi hoán vị cần \(O(n)\) lượt thăm vị trí để đếm chu trình. Với nhóm có \(|G|\) phần tử, phần duyệt chu trình tốn \(O(|G|n)\) bước và \(O(n)\) bộ nhớ phụ. Cần tính thêm chi phí lũy thừa và cộng số nguyên lớn.

Nếu muốn số lượng chính xác khi \(n\) lớn, nên dùng số nguyên lớn cho tổng và các lũy thừa, rồi thực hiện phép chia nguyên cuối cùng. Dùng số thực để tính trung bình có thể gây sai số làm tròn đối với số đếm lớn.

Burnside có thể giảm mạnh việc liệt kê cấu hình, nhưng không tự bảo đảm thuật toán nhanh: nếu nhóm quá lớn hoặc việc đếm điểm cố định quá khó, vẫn cần khai thác cấu trúc toán học để gom các phép biến đổi.

## 14. Khi nào phép chia thông thường là đủ?

Nếu mọi phép biến đổi khác đồng nhất đều không giữ nguyên cấu hình nào, thì:

\[
|\operatorname{Fix}(g)|=0\quad(g\ne e).
\]

Khi đó Burnside trở thành:

\[
|X/G|=\frac{|X|}{|G|}.
\]

Đây là trường hợp mọi nhóm ổn định chỉ chứa đồng nhất, nên mỗi quỹ đạo có đúng \(|G|\) phần tử.

Muốn dùng phép chia \(|X|/|G|\), phải chứng minh điều kiện về kích thước quỹ đạo hoặc nhóm ổn định. Việc chỉ biết có \(|G|\) phép biến đổi không đủ.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tam giác, chỉ xét quay

Tô ba đỉnh tam giác bằng \(q\) màu có tên, chỉ gộp theo phép quay. Tìm công thức số lớp.

**Lời giải.** Nhóm có đồng nhất và hai phép quay \(120^\circ,240^\circ\). Đồng nhất giữ nguyên \(q^3\) cách tô; mỗi phép quay còn lại có một chu trình nên giữ nguyên \(q\) cách. Kết quả:

\[
\frac{q^3+2q}{3}.
\]

Với hai màu, có \((8+4)/3=4\) lớp.

### Bài 2 — Hình vuông với ba màu

Có bao nhiêu cách tô không tương đương bốn đỉnh hình vuông bằng ba màu nếu cho phép cả quay và phản xạ?

**Lời giải.** Dùng nhóm tám đối xứng:

\[
\frac{3^4+2\cdot3^3+3\cdot3^2+2\cdot3}{8}=21.
\]

### Bài 3 — Một hoán vị cho trước

Hoán vị \(g=(1\ 2\ 3)(4\ 5)(6)\) tác động lên sáu vị trí. Có bao nhiêu cách tô bằng bốn màu được giữ nguyên bởi \(g\)?

**Lời giải.** Có ba chu trình, mỗi chu trình phải cùng màu. Số cách là \(4^3=64\). Đây là số điểm cố định của một phép, chưa phải số quỹ đạo theo một nhóm.

### Bài 4 — Kiểm tra nhóm được liệt kê

Một lời giải cho hình vuông lấy trung bình số điểm cố định của ba phép quay \(0^\circ,90^\circ,180^\circ\). Vì sao chưa thể dùng Burnside như vậy?

**Lời giải.** Tập ba phép này không đóng dưới hợp thành: quay \(90^\circ\) rồi quay \(180^\circ\) cho quay \(270^\circ\), nhưng phép đó bị thiếu. Cần dùng đầy đủ nhóm bốn phép quay hoặc một nhóm con thực sự phù hợp với quan hệ tương đương của đề.

### Bài 5 — Đúng một đỉnh đỏ

Tô bốn đỉnh hình vuông bằng đỏ và xanh, đúng một đỉnh đỏ, xét tương đương theo quay. Có bao nhiêu lớp?

**Lời giải.** Đồng nhất giữ nguyên bốn cách tô. Không phép quay khác đồng nhất nào giữ nguyên vị trí duy nhất mang màu đỏ. Do đó có \((4+0+0+0)/4=1\) lớp. Trong trường hợp này, phép chia trực tiếp cho 4 cho kết quả đúng vì mọi quỹ đạo đều có kích thước 4.

Bổ đề Burnside chuyển câu hỏi khó “có bao nhiêu lớp tương đương?” thành những câu hỏi thường dễ hơn: “mỗi phép đối xứng giữ nguyên bao nhiêu cấu hình?”. Tập cấu hình, nhóm biến đổi và điều kiện bất biến phải được xác định chính xác thì phép lấy trung bình mới mang ý nghĩa đếm mong muốn.