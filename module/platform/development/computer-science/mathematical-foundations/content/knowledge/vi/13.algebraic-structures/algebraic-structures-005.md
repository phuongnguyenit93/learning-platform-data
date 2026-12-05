# Nhóm con, nhóm sinh bởi một phần tử và cấp của phần tử

Trong một nhóm, mỗi phần tử có thể sinh ra một nhóm con bằng cách lặp lại phép toán nhóm và sử dụng phần tử nghịch đảo. Nhóm con đó có thể trùng với toàn bộ nhóm và được gọi là **nhóm con sinh bởi phần tử**. Số phần tử của nhóm con này, nếu hữu hạn, chính là **cấp của phần tử**.

Ba khái niệm nhóm con, nhóm cyclic và cấp phần tử liên hệ chặt chẽ với nhau. Chúng giúp xác định cấu trúc bên trong một nhóm, tìm các phần tử có khả năng sinh ra toàn bộ nhóm, phân loại nhóm cyclic hữu hạn và kiểm tra những khả năng có thể xảy ra trong một nhóm hữu hạn.

Trong khoa học máy tính, các ý tưởng này xuất hiện trong phép toán modulo, chu kỳ của phép biến đổi, cấu trúc đại số dùng trong mật mã, các phép quay và đối xứng, cũng như việc phân tích trạng thái lặp của một phép toán.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Nhận biết một tập con có phải là nhóm con hay không.
- Sử dụng tiêu chuẩn nhóm con để chứng minh một cấu trúc là nhóm con.
- Xây dựng nhóm con sinh bởi một phần tử và hiểu khái niệm nhóm cyclic.
- Xác định cấp hữu hạn hoặc vô hạn của một phần tử.
- Tính cấp của phần tử trong nhóm cộng modulo và nhóm nhân modulo.
- Vận dụng định lý Lagrange và công thức cấp của lũy thừa.
- Xác định phần tử sinh của nhóm cyclic và các nhóm con của nhóm cyclic.
- Liên hệ cấp phần tử với chu kỳ trong thuật toán và cấu trúc đại số trong khoa học máy tính.

## 1. Ôn lại khái niệm nhóm

Một **nhóm** là một tập \(G\) cùng phép toán hai ngôi, thường ký hiệu bằng phép nhân \(\cdot\), thỏa mãn bốn tiên đề:

1. **Đóng:** nếu \(a,b\in G\), thì \(a\cdot b\in G\).
2. **Kết hợp:** với mọi \(a,b,c\in G\),
   \[
   (a\cdot b)\cdot c=a\cdot(b\cdot c).
   \]
3. **Phần tử đơn vị:** tồn tại \(e\in G\) sao cho:
   \[
   e\cdot a=a\cdot e=a
   \]
   với mọi \(a\in G\).
4. **Phần tử nghịch đảo:** với mỗi \(a\in G\), tồn tại \(a^{-1}\in G\) sao cho:
   \[
   a\cdot a^{-1}=a^{-1}\cdot a=e.
   \]

Nếu phép toán còn có tính giao hoán:

\[
a\cdot b=b\cdot a,
\]

thì \(G\) là **nhóm Abel** (nhóm giao hoán).

Trong một nhóm, phần tử đơn vị là duy nhất và nghịch đảo của mỗi phần tử cũng là duy nhất. Các kết quả này cho phép dùng ký hiệu \(e\) và \(a^{-1}\) mà không gây nhập nhằng.

### 1.1. Ký hiệu nhân và ký hiệu cộng

Không phải nhóm nào cũng dùng phép nhân. Với nhóm số nguyên theo phép cộng, ta thường viết:

- Phép toán là \(a+b\).
- Phần tử đơn vị là \(0\).
- Nghịch đảo của \(a\) là \(-a\).
- Lũy thừa \(a^k\) được thay bằng bội \(ka\).

Vì vậy, khi đọc công thức cấp phần tử, cần xác định đang dùng ký hiệu nhân hay ký hiệu cộng.

### 1.2. Ví dụ về nhóm

- \((\mathbb{Z},+)\) là nhóm Abel, có đơn vị 0 và nghịch đảo của \(a\) là \(-a\).
- \((\mathbb{Z}_n,+_n)\) là nhóm cộng các lớp dư modulo \(n\).
- \((\mathbb{R}\setminus\{0\},\cdot)\) là nhóm nhân các số thực khác 0.
- Tập các hoán vị của \(n\) phần tử, với phép hợp thành, tạo thành nhóm đối xứng \(S_n\). Với \(n\geq3\), nhóm này không giao hoán.

Nhóm con và nhóm sinh luôn được xét tương đối với một nhóm lớn đã xác định.

## 2. Nhóm con

Cho \(G\) là một nhóm. Một tập con \(H\subseteq G\) là **nhóm con** của \(G\) nếu \(H\), với phép toán kế thừa từ \(G\), cũng là một nhóm.

Ký hiệu:

\[
H\leq G.
\]

Điều này có nghĩa \(H\) phải thỏa mãn các tiên đề nhóm với cùng phép toán và cùng phần tử đơn vị của \(G\).

### 2.1. Tiêu chuẩn kiểm tra nhóm con

Thay vì kiểm tra lại toàn bộ bốn tiên đề, ta thường dùng tiêu chuẩn sau.

Một tập con \(H\subseteq G\) là nhóm con khi và chỉ khi:

1. \(H\ne\varnothing\).
2. Với mọi \(a,b\in H\), ta có:
   \[
   ab^{-1}\in H.
   \]

Đây là **tiêu chuẩn nhóm con một bước**.

Vì sao tiêu chuẩn này đủ?

- Chọn \(a\in H\). Khi lấy \(a=b\), ta được:
  \[
  aa^{-1}=e\in H.
  \]
  Do đó \(H\) chứa phần tử đơn vị.
- Vì \(e,a\in H\), áp dụng tiêu chuẩn cho \(e\) và \(a\):
  \[
  ea^{-1}=a^{-1}\in H.
  \]
  Do đó \(H\) chứa nghịch đảo của mọi phần tử.
- Nếu \(a,b\in H\), ta đã biết \(b^{-1}\in H\). Áp dụng tiêu chuẩn cho \(a\) và \(b^{-1}\):
  \[
  a(b^{-1})^{-1}=ab\in H.
  \]
  Do đó \(H\) đóng với phép toán nhóm.
- Tính kết hợp được kế thừa từ \(G\).

Vậy \(H\) là nhóm con.

Một cách phát biểu tương đương thường dùng là: \(H\) không rỗng, đóng với phép toán và đóng với phép nghịch đảo.

### 2.2. Tiêu chuẩn trong ký hiệu cộng

Nếu nhóm \(G\) dùng phép cộng, tiêu chuẩn nhóm con trở thành:

\[
H\ne\varnothing
\quad\text{và}\quad
a-b\in H\quad\forall a,b\in H.
\]

Ví dụ, \(2\mathbb{Z}\), tập các số nguyên chẵn, là nhóm con của \((\mathbb{Z},+)\), vì hiệu của hai số chẵn vẫn là số chẵn.

### 2.3. Ví dụ: các bội của một số nguyên

Xét:

\[
H=3\mathbb{Z}=\{\ldots,-6,-3,0,3,6,\ldots\}.
\]

Ta kiểm tra \(H\leq(\mathbb{Z},+)\):

- \(H\) không rỗng vì \(0\in H\).
- Nếu \(a=3m\), \(b=3n\), thì:
  \[
  a-b=3(m-n)\in H.
  \]

Do đó \(H\) là nhóm con của \((\mathbb{Z},+)\).

Tương tự, \(n\mathbb{Z}\) là nhóm con của \(\mathbb{Z}\) với mọi \(n\in\mathbb{Z}\). Nếu \(n=0\), ta có nhóm con \(\{0\}\).

### 2.4. Ví dụ: tập không phải nhóm con

Xét tập các số nguyên dương:

\[
H=\mathbb{Z}_{>0}
\]

trong nhóm \((\mathbb{Z},+)\).

Tập này không phải nhóm con vì không chứa phần tử đơn vị 0 và không chứa nghịch đảo cộng của số nguyên dương. Chẳng hạn \(2\in H\) nhưng \(-2\notin H\).

Tập con không tự động là nhóm con. Nó phải giữ được đơn vị, nghịch đảo và phép toán của nhóm lớn.

## 3. Các nhóm con đặc biệt và phép giao nhóm con

Hai nhóm con luôn có thể được kết hợp bằng phép giao.

Nếu \(H,K\leq G\), thì:

\[
\boxed{H\cap K\leq G.}
\]

Thật vậy, giao không rỗng vì cả hai nhóm con đều chứa đơn vị \(e\). Nếu \(a,b\in H\cap K\), thì \(a,b\) thuộc cả \(H\) và \(K\). Do cả hai là nhóm con:

\[
ab^{-1}\in H
\quad\text{và}\quad
ab^{-1}\in K.
\]

Suy ra \(ab^{-1}\in H\cap K\), nên giao là nhóm con.

### 3.1. Nhóm con tầm thường

Hai nhóm con luôn tồn tại trong mọi nhóm \(G\):

\[
\{e\}\leq G,\qquad G\leq G.
\]

- \(\{e\}\) là nhóm con chỉ có phần tử đơn vị.
- \(G\) là nhóm con của chính nó.

### 3.2. Hợp của hai nhóm con

Khác với giao, hợp của hai nhóm con không nhất thiết là nhóm con:

\[
H\cup K
\]

có thể không đóng với phép toán.

Ví dụ trong \((\mathbb{Z},+)\), lấy:

\[
H=2\mathbb{Z},\qquad K=3\mathbb{Z}.
\]

Ta có \(2\in H\), \(3\in K\), nhưng \(2+3=5\notin H\cup K\). Vì vậy \(H\cup K\) không phải nhóm con.

Một kết quả hữu ích: hợp của hai nhóm con \(H,K\) là nhóm con khi và chỉ khi \(H\subseteq K\) hoặc \(K\subseteq H\).

## 4. Nhóm con sinh bởi một phần tử

Cho \(G\) là nhóm và \(a\in G\). **Nhóm con sinh bởi \(a\)** là nhóm con nhỏ nhất của \(G\) chứa \(a\), ký hiệu:

\[
\boxed{\langle a\rangle.}
\]

Với ký hiệu nhân:

\[
\boxed{
\langle a\rangle=\{a^k\mid k\in\mathbb{Z}\}.
}
\]

Với ký hiệu cộng:

\[
\boxed{
\langle a\rangle=\{ka\mid k\in\mathbb{Z}\}.
}
\]

Ta sử dụng số mũ nguyên, bao gồm số mũ 0 và số mũ âm:

- \(a^0=e\).
- \(a^{-k}=(a^{-1})^k\) khi \(k>0\).

Nhờ vậy nhóm con sinh bởi \(a\) tự động chứa đơn vị, nghịch đảo và mọi tích lũy thừa của \(a\).

### 4.1. Vì sao \(\langle a\rangle\) là nhóm con nhỏ nhất chứa \(a\)?

Trước hết, \(a=a^1\in\langle a\rangle\).

- \(e=a^0\in\langle a\rangle\).
- Nếu \(a^r,a^s\in\langle a\rangle\), thì:
  \[
  a^r(a^s)^{-1}=a^{r-s}\in\langle a\rangle.
  \]

Theo tiêu chuẩn nhóm con, \(\langle a\rangle\leq G\).

Bây giờ, giả sử \(H\leq G\) và \(a\in H\). Vì \(H\) chứa đơn vị, nghịch đảo và đóng với phép toán, nên nó chứa mọi lũy thừa nguyên của \(a\). Do đó:

\[
\langle a\rangle\subseteq H.
\]

Vậy \(\langle a\rangle\) là nhóm con nhỏ nhất của \(G\) chứa \(a\).

### 4.2. Nhóm con sinh bởi một tập phần tử

Khái niệm có thể mở rộng cho một tập con \(S\subseteq G\). Nhóm con sinh bởi \(S\), ký hiệu \(\langle S\rangle\), là nhóm con nhỏ nhất chứa mọi phần tử của \(S\).

Trong nhóm nhân, nó gồm mọi tích hữu hạn của các phần tử thuộc \(S\) và nghịch đảo của chúng. Trong nhóm cộng, nó gồm mọi tổ hợp tuyến tính nguyên hữu hạn của các phần tử thuộc \(S\).

Nếu \(S=\{a\}\), ta thu được \(\langle S\rangle=\langle a\rangle\).

## 5. Nhóm cyclic

Một nhóm \(G\) được gọi là **nhóm cyclic** (nhóm cyclic, hay nhóm sinh bởi một phần tử) nếu tồn tại \(a\in G\) sao cho:

\[
\boxed{G=\langle a\rangle.}
\]

Phần tử \(a\) được gọi là **phần tử sinh** (generator) của \(G\).

Một nhóm cyclic có thể có hữu hạn hoặc vô hạn phần tử.

### 5.1. Nhóm cyclic vô hạn

Xét nhóm cộng số nguyên:

\[
(\mathbb{Z},+).
\]

Ta có:

\[
\langle1\rangle
=\{k\cdot1\mid k\in\mathbb{Z}\}
=\mathbb{Z}.
\]

Vì vậy \(\mathbb{Z}\) là nhóm cyclic vô hạn, được sinh bởi 1. Phần tử \(-1\) cũng sinh toàn bộ nhóm:

\[
\langle-1\rangle=\mathbb{Z}.
\]

Ngược lại, với \(m\in\mathbb{Z}\):

\[
\langle m\rangle=m\mathbb{Z}.
\]

Nếu \(|m|>1\), nhóm con này chỉ gồm các bội của \(m\), nên không bằng \(\mathbb{Z}\).

### 5.2. Nhóm cyclic hữu hạn

Xét nhóm cộng modulo 8:

\[
\mathbb{Z}_8=\{[0],[1],\ldots,[7]\}.
\]

Phần tử \([1]\) sinh toàn bộ nhóm:

\[
\langle[1]\rangle
=\{[0],[1],[2],[3],[4],[5],[6],[7]\}.
\]

Do đó \(\mathbb{Z}_8\) là nhóm cyclic cấp 8.

Phần tử \([2]\) chỉ sinh:

\[
\langle[2]\rangle
=\{[0],[2],[4],[6]\}.
\]

Đây là nhóm con có 4 phần tử, không phải toàn bộ \(\mathbb{Z}_8\).

### 5.3. Mọi nhóm cyclic đều giao hoán

Giả sử \(G=\langle a\rangle\). Mọi phần tử của \(G\) có dạng \(a^m\), \(a^n\). Khi đó:

\[
a^ma^n=a^{m+n}=a^{n+m}=a^na^m.
\]

Vì vậy mọi nhóm cyclic đều là nhóm Abel.

Chiều ngược lại không đúng: không phải mọi nhóm Abel đều cyclic. Chẳng hạn nhóm cộng \(\mathbb{Z}_2\times\mathbb{Z}_2\) có 4 phần tử nhưng không có phần tử nào sinh toàn bộ nhóm.

## 6. Cấp của một phần tử

**Cấp của phần tử** \(a\in G\), ký hiệu \(\operatorname{ord}(a)\), là số phần tử của nhóm con sinh bởi \(a\):

\[
\operatorname{ord}(a)=|\langle a\rangle|.
\]

Nếu có một số nguyên dương nhỏ nhất \(n\) sao cho:

\[
a^n=e,
\]

thì cấp của \(a\) là \(n\). Nếu không tồn tại số nguyên dương như vậy, cấp của \(a\) là vô hạn.

Với ký hiệu cộng, ta tìm số nguyên dương nhỏ nhất \(n\) sao cho \(na=0\).

### 6.1. Cấp của phần tử đơn vị

Vì:

\[
e^1=e,
\]

nên:

\[
\boxed{\operatorname{ord}(e)=1.}
\]

Phần tử đơn vị chỉ sinh nhóm con \(\{e\}\).

### 6.2. Cấp hữu hạn

Nếu \(\operatorname{ord}(a)=n\), thì:

\[
\langle a\rangle=\{e,a,a^2,\ldots,a^{n-1}\}.
\]

Các phần tử trong danh sách này đôi một khác nhau. Nếu \(a^i=a^j\) với \(0\leq i<j<n\), nhân hai vế với \(a^{-i}\) sẽ được \(a^{j-i}=e\), mâu thuẫn với tính nhỏ nhất của \(n\).

Mọi lũy thừa tiếp theo lặp lại theo chu kỳ:

\[
a^{k+n}=a^k.
\]

Do đó nhóm con sinh bởi \(a\) có đúng \(n\) phần tử.

### 6.3. Cấp vô hạn

Trong nhóm cộng \((\mathbb{Z},+)\), xét phần tử 5. Ta có:

\[
\langle5\rangle=\{\ldots,-10,-5,0,5,10,\ldots\}.
\]

Không có số nguyên dương \(n\) nào thỏa \(n\cdot5=0\). Vì vậy:

\[
\operatorname{ord}(5)=\infty.
\]

Nhóm con \(\langle5\rangle=5\mathbb{Z}\) có vô hạn phần tử.

### 6.4. Cấp của nghịch đảo

Nếu \(a\) có cấp hữu hạn \(n\), thì \(a^{-1}\) cũng có cấp \(n\), vì:

\[
(a^{-1})^n=(a^n)^{-1}=e.
\]

Nếu có \(k>0\) nhỏ hơn \(n\) sao cho \((a^{-1})^k=e\), lấy nghịch đảo hai vế sẽ được \(a^k=e\), trái với tính nhỏ nhất của \(n\).

## 7. Cấp phần tử trong nhóm cộng modulo

Trong nhóm cộng \(\mathbb{Z}_m\), các phần tử là các lớp dư:

\[
[0],[1],\ldots,[m-1].
\]

Phép toán là cộng modulo \(m\). Cấp của \([k]\) là số nguyên dương nhỏ nhất \(t\) sao cho:

\[
t[k]=[0].
\]

Điều này tương đương:

\[
tk\equiv0\pmod m
\]

hay:

\[
m\mid tk.
\]

Công thức cấp phần tử là:

\[
\boxed{
\operatorname{ord}([k])
=\frac{m}{\gcd(m,k)}.
}
\]

Trong công thức, \(\gcd(m,0)=m\), nên cấp của \([0]\) là 1.

### 7.1. Ví dụ trong \(\mathbb{Z}_{12}\)

Xét phần tử \([8]\). Ta có:

\[
\operatorname{ord}([8])
=\frac{12}{\gcd(12,8)}
=\frac{12}{4}=3.
\]

Thật vậy:

\[
[8],\quad 2[8]=[16]=[4],\quad
3[8]=[24]=[0].
\]

Vậy:

\[
\langle[8]\rangle=\{[0],[8],[4]\}.
\]

Nhóm con có 3 phần tử.

### 7.2. Khi nào một phần tử sinh toàn bộ \(\mathbb{Z}_m\)?

Phần tử \([k]\) sinh toàn bộ nhóm cộng \(\mathbb{Z}_m\) khi và chỉ khi cấp của nó bằng \(m\):

\[
\frac{m}{\gcd(m,k)}=m.
\]

Điều này tương đương:

\[
\boxed{\gcd(m,k)=1.}
\]

Ví dụ, \([5]\) sinh \(\mathbb{Z}_{12}\) vì \(\gcd(12,5)=1\). Các phần tử \([1]\), \([5]\), \([7]\) và \([11]\) đều là phần tử sinh của \(\mathbb{Z}_{12}\).

## 8. Cấp của lũy thừa và phần tử sinh

Cho \(a\) là phần tử có cấp hữu hạn \(n\). Với mọi số nguyên \(k\):

\[
\boxed{
\operatorname{ord}(a^k)
=\frac{n}{\gcd(n,k)}.
}
\]

Công thức này cho phép xác định cấp của một lũy thừa mà không cần liệt kê tất cả các lũy thừa.

### 8.1. Chứng minh công thức

Đặt:

\[
d=\gcd(n,k),\qquad
n=dn',\qquad k=dk'
\]

với \(\gcd(n',k')=1\).

Ta có:

\[
(a^k)^t=e
\iff a^{kt}=e.
\]

Vì \(a\) có cấp \(n\), điều này tương đương \(n\mid kt\):

\[
dn'\mid dk't
\iff n'\mid k't.
\]

Do \(\gcd(n',k')=1\), suy ra \(n'\mid t\). Số nguyên dương nhỏ nhất thỏa điều kiện là \(t=n'\), tức:

\[
\operatorname{ord}(a^k)=n'
=\frac{n}{d}
=\frac{n}{\gcd(n,k)}.
\]

### 8.2. Điều kiện để lũy thừa sinh toàn bộ nhóm cyclic

Nếu \(G=\langle a\rangle\) có cấp \(n\), thì:

\[
\langle a^k\rangle=G
\]

khi và chỉ khi:

\[
\boxed{\gcd(k,n)=1.}
\]

Ví dụ, nếu \(a\) có cấp 12:

- \(a^1\) có cấp 12.
- \(a^5\) có cấp \(12/\gcd(12,5)=12\).
- \(a^8\) có cấp \(12/\gcd(12,8)=3\).
- \(a^6\) có cấp \(12/\gcd(12,6)=2\).

Do đó \(a^5\) cũng là phần tử sinh, nhưng \(a^8\) và \(a^6\) không sinh toàn bộ nhóm.

### 8.3. Số lượng phần tử sinh

Một nhóm cyclic hữu hạn cấp \(n\) có đúng:

\[
\varphi(n)
\]

phần tử sinh, trong đó \(\varphi\) là hàm phi Euler, đếm số nguyên dương không vượt quá \(n\) và nguyên tố cùng nhau với \(n\).

Lý do: các phần tử sinh có dạng \(a^k\) với \(0\leq k<n\) và \(\gcd(k,n)=1\). Số mũ 0 không thỏa điều kiện nếu \(n>1\); số lượng số mũ phù hợp chính là \(\varphi(n)\).

Ví dụ, nhóm cyclic cấp 8 có \(\varphi(8)=4\) phần tử sinh:

\[
a,\quad a^3,\quad a^5,\quad a^7.
\]

## 9. Định lý Lagrange và cấp phần tử

Định lý Lagrange là kết quả quan trọng liên hệ kích thước nhóm con với kích thước nhóm hữu hạn.

**Định lý Lagrange:** Nếu \(G\) là nhóm hữu hạn và \(H\leq G\), thì:

\[
\boxed{|H|\mid|G|.}
\]

Nghĩa là cấp của nhóm con chia hết cấp của nhóm lớn.

### 9.1. Ý tưởng chứng minh

Xét các lớp kề trái của \(H\) trong \(G\):

\[
gH=\{gh\mid h\in H\}.
\]

Mỗi lớp kề có cùng số phần tử với \(H\), vì ánh xạ \(h\mapsto gh\) là song ánh.

Các lớp kề trái hoặc trùng nhau hoặc rời nhau, và chúng phân hoạch toàn bộ \(G\). Vì \(G\) hữu hạn, số phần tử của \(G\) bằng số lớp kề nhân với \(|H|\):

\[
|G|=[G:H]\cdot|H|.
\]

Do đó \(|H|\) chia hết \(|G|\).

### 9.2. Hệ quả về cấp phần tử

Với \(a\in G\), nhóm con \(\langle a\rangle\) là nhóm con của \(G\). Theo định lý Lagrange:

\[
|\langle a\rangle|\mid|G|.
\]

Vì \(\operatorname{ord}(a)=|\langle a\rangle|\), ta có:

\[
\boxed{
\operatorname{ord}(a)\mid|G|.
}
\]

Do đó, cấp của mọi phần tử trong một nhóm hữu hạn phải là ước dương của cấp nhóm.

### 9.3. Ví dụ

Nếu nhóm \(G\) có 12 phần tử, cấp của mỗi phần tử chỉ có thể là một trong các số:

\[
1,2,3,4,6,12.
\]

Đây là điều kiện cần. Không thể kết luận nhóm nhất thiết có phần tử ở mọi cấp này.

Trong nhóm đối xứng \(S_3\), có 6 phần tử. Các hoán vị có cấp 1, 2 hoặc 3; không có phần tử cấp 6. Vì vậy \(S_3\) không cyclic, dù có 6 phần tử.

### 9.4. Điều kiện cần không phải điều kiện đủ

Nếu \(d\mid|G|\), không nhất thiết tồn tại phần tử có cấp \(d\). Định lý Lagrange chỉ khẳng định cấp của nhóm con và cấp phần tử phải chia cấp nhóm.

Ví dụ với \(S_3\), số 6 chia cấp nhóm, nhưng không có phần tử cấp 6. Vì thế không thể đảo ngược hệ quả của Lagrange một cách tùy tiện.

## 10. Các nhóm con của nhóm cyclic hữu hạn

Một tính chất mạnh của nhóm cyclic là mọi nhóm con của nó đều cyclic.

Nếu \(G=\langle a\rangle\) có cấp \(n\), thì:

1. Mọi nhóm con \(H\leq G\) đều có dạng \(\langle a^d\rangle\) với \(d\mid n\).
2. Cấp của \(H\) chia \(n\).
3. Với mỗi ước dương \(r\) của \(n\), có đúng một nhóm con cấp \(r\).

### 10.1. Ý tưởng chứng minh mọi nhóm con đều cyclic

Giả sử \(H\leq G=\langle a\rangle\). Nếu \(H=\{e\}\), nhóm con đã cyclic.

Nếu \(H\ne\{e\}\), chọn số nguyên dương nhỏ nhất \(m\) sao cho \(a^m\in H\). Số này tồn tại vì \(a^n=e\in H\).

Ta chứng minh \(H=\langle a^m\rangle\). Mọi lũy thừa của \(a^m\) đều thuộc \(H\), nên:

\[
\langle a^m\rangle\subseteq H.
\]

Ngược lại, lấy \(a^k\in H\). Theo phép chia có dư, viết:

\[
k=qm+r,\qquad0\leq r<m.
\]

Vì \(a^k\in H\) và \(a^m\in H\), ta có:

\[
a^r=a^k(a^m)^{-q}\in H.
\]

Do \(m\) là số mũ dương nhỏ nhất tạo phần tử thuộc \(H\), phải có \(r=0\). Vì vậy \(m\mid k\), và \(a^k\in\langle a^m\rangle\).

Suy ra \(H\subseteq\langle a^m\rangle\), nên hai nhóm bằng nhau.

Vì \(a^n=e\in H\), viết \(n=qm+r\) với \(0\leq r<m\). Khi đó:

\[
a^r=a^n(a^m)^{-q}\in H.
\]

Theo tính nhỏ nhất của \(m\), phải có \(r=0\). Do đó \(m\mid n\). Cấp của \(\langle a^m\rangle\) là:

\[
\operatorname{ord}(a^m)=\frac{n}{\gcd(n,m)}=\frac{n}{m}.
\]

Vì thế, với mỗi ước \(r\mid n\), nhóm \(\langle a^{n/r}\rangle\) có cấp \(r\). Đây cũng là nhóm con duy nhất có cấp \(r\): nếu \(H\) có cấp \(r\), biểu diễn \(H=\langle a^m\rangle\) ở trên buộc \(m=n/r\).

### 10.2. Ví dụ các nhóm con của \(\mathbb{Z}_{12}\)

Xét nhóm cộng cyclic \(\mathbb{Z}_{12}\). Các ước dương của 12 là:

\[
1,2,3,4,6,12.
\]

Vì mỗi ước tương ứng với đúng một nhóm con, ta có:

| Cấp nhóm con | Nhóm con | Phần tử |
|---:|---|---|
| 1 | \(\langle[0]\rangle\) | \(\{[0]\}\) |
| 2 | \(\langle[6]\rangle\) | \(\{[0],[6]\}\) |
| 3 | \(\langle[4]\rangle\) | \(\{[0],[4],[8]\}\) |
| 4 | \(\langle[3]\rangle\) | \(\{[0],[3],[6],[9]\}\) |
| 6 | \(\langle[2]\rangle\) | \(\{[0],[2],[4],[6],[8],[10]\}\) |
| 12 | \(\langle[1]\rangle\) | Toàn bộ \(\mathbb{Z}_{12}\) |

Như vậy, số nhóm con của một nhóm cyclic hữu hạn cấp \(n\) bằng số ước dương của \(n\).

## 11. Ví dụ nhóm nhân modulo

Xét các lớp dư khả nghịch modulo 10:

\[
U(10)=\{[1],[3],[7],[9]\}.
\]

Với phép nhân modulo 10, đây là một nhóm có 4 phần tử.

Xét phần tử \([3]\):

\[
\begin{aligned}
[3]^1&=[3],\\
[3]^2&=[9],\\
[3]^3&=[27]=[7],\\
[3]^4&=[21]=[1].
\end{aligned}
\]

Số mũ dương nhỏ nhất đưa kết quả về đơn vị \([1]\) là 4. Vì vậy:

\[
\operatorname{ord}([3])=4
\]

và:

\[
\langle[3]\rangle=U(10).
\]

Do đó \(U(10)\) là nhóm cyclic.

Phần tử \([7]\) cũng sinh toàn bộ nhóm vì \([7]=[3]^{-1}\), còn \([9]\) có cấp 2 vì \([9]^2=[1]\).

Ví dụ này minh họa rằng phép toán nhóm không nhất thiết là phép cộng. Cấp phần tử luôn được xác định bằng số lần áp dụng phép toán để trở về đơn vị.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Chu kỳ của phép biến đổi

Giả sử một phép biến đổi khả nghịch \(T\) có thể được hợp thành với chính nó. Các lần áp dụng:

\[
T,T^2,T^3,\ldots
\]

có thể tạo thành một chu kỳ. Nếu tồn tại \(n>0\) nhỏ nhất sao cho:

\[
T^n=I,
\]

trong đó \(I\) là phép biến đổi đồng nhất, thì cấp của \(T\) là \(n\).

Ví dụ, phép quay mặt phẳng quanh một tâm một góc \(90^\circ\) có cấp 4, vì sau bốn lần quay ta trở lại vị trí ban đầu.

Cấp phần tử giúp xác định chu kỳ của phép biến đổi mà không cần mô phỏng vô hạn lần.

### 12.2. Phép cộng modulo và bộ đếm vòng

Một bộ đếm có \(m\) trạng thái, tăng một đơn vị rồi quay về 0 sau trạng thái cuối, được mô hình hóa bằng nhóm cộng \(\mathbb{Z}_m\).

Bắt đầu ở 0 và lặp phép cộng \([k]\), các trạng thái đạt được tạo thành nhóm con:

\[
\langle[k]\rangle.
\]

Số trạng thái khác nhau được đi qua trước khi lặp lại là:

\[
\frac{m}{\gcd(m,k)}.
\]

Ví dụ, bộ đếm modulo 12 tăng mỗi lần 8 đơn vị sẽ đi qua ba trạng thái:

\[
[0]\to[8]\to[4]\to[0].
\]

Nó không đi qua toàn bộ 12 trạng thái vì \(\gcd(12,8)=4\).

### 12.3. Mật mã và nhóm cyclic

Nhiều hệ mật mã làm việc với nhóm cyclic hữu hạn hoặc các nhóm con cyclic. Cấp của phần tử ảnh hưởng đến độ dài chu kỳ của phép lũy thừa và kích thước miền giá trị có thể sinh ra.

Trong mật mã dựa trên bài toán logarit rời rạc, các phép tính thường được thực hiện trong một nhóm cyclic có cấp được lựa chọn cẩn thận. Cấu trúc nhóm, cấp nhóm con và cách chọn phần tử sinh đều quan trọng đối với tính đúng đắn và mức an toàn.

Việc hiểu nhóm con giúp phân biệt phép toán trong toàn nhóm với phép toán chỉ nằm trong một nhóm con nhỏ hơn. Các triển khai mật mã thực tế cần dùng tham số và thư viện đã được kiểm chứng; kiến thức nhóm ở đây là nền tảng toán học để hiểu cấu trúc.

### 12.4. Phép hoán vị và trạng thái lặp

Một hoán vị là phép biến đổi khả nghịch trên một tập hữu hạn. Vì có hữu hạn hoán vị, lặp hợp thành một hoán vị sẽ quay lại hoán vị đồng nhất sau một số bước dương.

Cấp của hoán vị là bội chung nhỏ nhất của độ dài các chu trình rời nhau trong phân tích chu trình của nó.

Ví dụ, hoán vị gồm một chu trình độ dài 3 và một chu trình độ dài 2 có cấp:

\[
\operatorname{lcm}(3,2)=6.
\]

Sau 6 lần áp dụng, mọi phần tử đều trở lại vị trí ban đầu.

### 12.5. Kiểm tra chu kỳ trong thuật toán

Nếu một thuật toán lặp một phép biến đổi trạng thái xác định và phép biến đổi đó là song ánh trên không gian trạng thái hữu hạn, trạng thái sẽ nằm trong các chu kỳ. Cấp của phần tử trong nhóm các phép biến đổi có thể mô tả chu kỳ khi phép biến đổi thuộc một nhóm.

Không phải mọi hàm chuyển trạng thái đều là phần tử của nhóm: hàm không khả nghịch không có nghịch đảo, nên không thể áp dụng trực tiếp lý thuyết nhóm cho nó. Khi trạng thái chuyển theo một hàm tùy ý, cần phân tích đồ thị trạng thái tổng quát.

## 13. Quy trình giải bài toán nhóm con và cấp phần tử

Khi gặp một bài toán, có thể thực hiện theo các bước:

1. **Xác định nhóm nền:** ghi rõ tập \(G\), phép toán và phần tử đơn vị \(e\).
2. **Kiểm tra tập con:** nếu được cho \(H\subseteq G\), xác nhận \(H\ne\varnothing\) và dùng tiêu chuẩn \(ab^{-1}\in H\).
3. **Tìm nhóm con sinh:** liệt kê các lũy thừa nguyên \(a^k\), hoặc các bội \(ka\) trong ký hiệu cộng.
4. **Tìm cấp phần tử:** tìm số nguyên dương nhỏ nhất \(n\) sao cho \(a^n=e\); nếu không có, cấp là vô hạn.
5. **Dùng công thức nếu có:** trong \(\mathbb{Z}_m\), dùng \(m/\gcd(m,k)\); với \(a\) cấp \(n\), dùng \(n/\gcd(n,k)\) để tính cấp \(a^k\).
6. **Áp dụng Lagrange:** nếu \(G\) hữu hạn, kiểm tra cấp nhóm con và cấp phần tử phải chia \(|G|\).
7. **Xác định phần tử sinh:** \(a\) sinh nhóm cyclic hữu hạn \(G\) khi \(\operatorname{ord}(a)=|G|\).
8. **Kiểm tra điều kiện:** không suy ra phần tử cấp \(d\) tồn tại chỉ vì \(d\mid|G|\).

Nếu dùng ký hiệu cộng, hãy thay đơn vị \(e\) bằng 0, nghịch đảo bằng số đối và lũy thừa bằng phép nhân số nguyên với phần tử.

## 14. Những nhầm lẫn thường gặp

**Nhầm nhóm con với tập con bất kỳ.** Tập con phải chứa đơn vị, chứa nghịch đảo và đóng với phép toán.

**Chỉ kiểm tra đóng với phép toán.** Một tập không rỗng đóng với phép toán chưa đủ trong mọi trường hợp vô hạn; hãy dùng tiêu chuẩn \(ab^{-1}\in H\) để tránh thiếu điều kiện.

**Quên rằng nhóm con dùng cùng đơn vị với nhóm lớn.** Mọi nhóm con của \(G\) phải chứa phần tử đơn vị \(e\) của \(G\).

**Nhầm nhóm con sinh bởi \(a\) với tập chỉ gồm các lũy thừa dương.** Phải bao gồm \(a^0=e\) và các lũy thừa âm để chứa nghịch đảo.

**Nhầm cấp phần tử với giá trị số của phần tử.** Cấp là số phần tử trong nhóm con sinh ra, hoặc số nguyên dương nhỏ nhất đưa lũy thừa về đơn vị.

**Cho rằng mọi phần tử trong nhóm hữu hạn đều sinh toàn bộ nhóm.** Một phần tử có thể chỉ sinh một nhóm con thực sự.

**Cho rằng mọi ước của cấp nhóm đều là cấp của một phần tử.** Định lý Lagrange chỉ cho điều kiện cần; ví dụ \(S_3\) có cấp 6 nhưng không có phần tử cấp 6.

**Áp dụng công thức modulo sai nhóm.** Công thức \(m/\gcd(m,k)\) áp dụng cho phần tử \([k]\) trong nhóm cộng \(\mathbb{Z}_m\), không tự động áp dụng cho nhóm nhân modulo.

**Nhầm nhóm cyclic với nhóm Abel.** Mọi nhóm cyclic đều Abel, nhưng một nhóm Abel có thể không cyclic.

**Áp dụng lý thuyết nhóm cho phép biến đổi không khả nghịch.** Một phần tử của nhóm phải có nghịch đảo; hàm chuyển trạng thái tùy ý có thể không thỏa điều kiện này.

## 15. Bài tập tự kiểm tra

**Bài 1 — Kiểm tra nhóm con.** Trong nhóm cộng \((\mathbb{Z},+)\), hãy chứng minh \(4\mathbb{Z}\) là nhóm con.

**Bài 2 — Phản ví dụ.** Giải thích vì sao tập số nguyên dương \(\mathbb{Z}_{>0}\) không phải nhóm con của \((\mathbb{Z},+)\).

**Bài 3 — Nhóm con sinh.** Tìm \(\langle6\rangle\) trong \((\mathbb{Z},+)\). Nhóm con này hữu hạn hay vô hạn?

**Bài 4 — Cấp trong nhóm cộng modulo.** Tính cấp của \([6]\), \([8]\) và \([5]\) trong \(\mathbb{Z}_{12}\). Phần tử nào sinh toàn bộ nhóm?

**Bài 5 — Liệt kê nhóm con.** Liệt kê các phần tử của \(\langle[4]\rangle\) trong \(\mathbb{Z}_{12}\).

**Bài 6 — Cấp lũy thừa.** Nếu \(a\) có cấp 18, hãy tính cấp của \(a^6\) và \(a^5\).

**Bài 7 — Định lý Lagrange.** Một nhóm hữu hạn có 20 phần tử. Những giá trị nào có thể là cấp của một phần tử? Đây có phải danh sách chắc chắn tồn tại không?

**Bài 8 — Nhóm cyclic.** Chứng minh nhóm cyclic luôn giao hoán.

**Bài 9 — Nhóm nhân modulo.** Trong \(U(10)=\{[1],[3],[7],[9]\}\), hãy tìm cấp của \([3]\) và \([9]\).

**Bài 10 — Nhóm con của nhóm cyclic.** Nhóm cyclic cấp 10 có bao nhiêu nhóm con? Các cấp của chúng là bao nhiêu?

**Bài 11 — Phần tử sinh.** Nếu \(G=\langle a\rangle\) có cấp 12, trong các phần tử \(a^2,a^5,a^6,a^9\), phần tử nào sinh toàn bộ \(G\)?

**Bài 12 — Chu kỳ phép biến đổi.** Một phép quay \(60^\circ\) quanh một tâm cố định được thực hiện lặp lại. Cần bao nhiêu lần quay để trở lại vị trí ban đầu? Cấp của phép quay là bao nhiêu?

**Đáp án gợi ý:**

1. \(4\mathbb{Z}\ne\varnothing\). Nếu \(a=4m,b=4n\), thì \(a-b=4(m-n)\in4\mathbb{Z}\). Theo tiêu chuẩn nhóm con, đây là nhóm con.
2. Tập không chứa 0 và không chứa nghịch đảo cộng của phần tử dương, ví dụ \(2\) có nghịch đảo \(-2\) không thuộc tập.
3. \(\langle6\rangle=6\mathbb{Z}=\{\ldots,-12,-6,0,6,12,\ldots\}\), là nhóm con vô hạn.
4. \(\operatorname{ord}([6])=12/\gcd(12,6)=2\); \(\operatorname{ord}([8])=3\); \(\operatorname{ord}([5])=12\). Chỉ \([5]\) sinh toàn bộ \(\mathbb{Z}_{12}\).
5. \(\langle[4]\rangle=\{[0],[4],[8]\}\).
6. \(\operatorname{ord}(a^6)=18/\gcd(18,6)=3\); \(\operatorname{ord}(a^5)=18/\gcd(18,5)=18\).
7. Các cấp có thể có theo Lagrange là \(1,2,4,5,10,20\). Đây chỉ là các giá trị được phép, không bảo đảm tất cả đều xuất hiện.
8. Mọi phần tử có dạng \(a^m,a^n\), và \(a^ma^n=a^{m+n}=a^{n+m}=a^na^m\).
9. \([3]^1=[3]\), \([3]^2=[9]\), \([3]^3=[7]\), \([3]^4=[1]\), nên cấp của \([3]\) là 4. \([9]^2=[1]\) và \([9]\ne[1]\), nên cấp của \([9]\) là 2.
10. Có 4 nhóm con, tương ứng các ước \(1,2,5,10\) của 10.
11. Cấp của \(a^k\) là \(12/\gcd(12,k)\). \(a^5\) sinh toàn bộ nhóm vì \(\gcd(12,5)=1\); ba phần tử còn lại không sinh toàn bộ.
12. Sau 6 lần quay \(60^\circ\), tổng góc là \(360^\circ\). Cấp của phép quay là 6.

## 16. Kết luận học tập

Nhóm con là một tập con giữ nguyên cấu trúc nhóm của nhóm lớn. Tiêu chuẩn \(H\ne\varnothing\) và \(ab^{-1}\in H\) giúp kiểm tra nhóm con nhanh chóng. Với một phần tử \(a\), nhóm con sinh \(\langle a\rangle\) gồm mọi lũy thừa nguyên của \(a\), và là nhóm con nhỏ nhất chứa \(a\).

Cấp của phần tử là số phần tử trong nhóm con sinh bởi nó. Nếu cấp hữu hạn là \(n\), các lũy thừa \(e,a,\ldots,a^{n-1}\) tạo thành một chu kỳ. Nhóm cyclic là nhóm được sinh bởi một phần tử; mọi nhóm cyclic đều giao hoán và mọi nhóm con của nhóm cyclic hữu hạn đều cyclic.

Định lý Lagrange cho biết cấp nhóm con và cấp phần tử phải chia cấp của nhóm hữu hạn. Trong nhóm cộng modulo, cấp của \([k]\) là \(m/\gcd(m,k)\); trong nhóm cyclic cấp \(n\), cấp của \(a^k\) là \(n/\gcd(n,k)\). Các công thức này giúp tìm phần tử sinh, mô tả chu kỳ và hiểu cấu trúc đại số được sử dụng trong khoa học máy tính.
