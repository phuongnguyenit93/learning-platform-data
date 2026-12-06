# Phân biệt đếm thiếu, đếm trùng và chia theo đối xứng không hợp lệ

Một lời giải tổ hợp có thể dùng đúng công thức nhưng vẫn cho kết quả sai nếu cách biểu diễn đối tượng không được kiểm soát. Ta có thể bỏ sót một số đối tượng, đếm một đối tượng nhiều lần, hoặc chia cho số hoán vị dù các đối tượng không có cùng số cách biểu diễn. Những lỗi này thường xuất hiện khi chia bài toán thành trường hợp, sắp thứ tự các lựa chọn hoặc loại bỏ khác biệt do đối xứng.

Để kiểm tra một phép đếm, cần xác định rõ **đối tượng cần đếm**, **cách biểu diễn được dùng để đếm** và **số biểu diễn tương ứng với mỗi đối tượng**. Bài học này dùng ánh xạ giữa biểu diễn và đối tượng để phân biệt đếm thiếu với đếm trùng, chỉ ra khi nào phép chia theo đối xứng hợp lệ, và giới thiệu công thức Burnside khi kích thước các lớp đối xứng khác nhau.

## 1. Đối tượng cần đếm và cách biểu diễn

Giả sử \(S\) là tập các đối tượng cần đếm. Ta xây dựng một tập \(R\) gồm các cách biểu diễn hoặc cách tạo ra đối tượng, rồi dùng hàm:

\[
\varphi:R\to S
\]

để chuyển mỗi biểu diễn thành đối tượng mà nó mô tả.

Ví dụ, nếu cần đếm các cặp không có thứ tự \(\{a,b\}\), ta có thể dùng các cặp có thứ tự \((a,b)\) làm biểu diễn. Khi đó:

\[
\varphi((a,b))=\{a,b\}
\]

Một đối tượng có thể có một hoặc nhiều biểu diễn. Điều cần kiểm tra là:

- Mọi đối tượng trong \(S\) có được tạo ra bởi ít nhất một biểu diễn trong \(R\) hay không?
- Một đối tượng có được tạo ra nhiều lần hay không?
- Nếu có nhiều biểu diễn, số lượng biểu diễn của từng đối tượng có bằng nhau hay không?

Ba câu hỏi này xác định phép đếm có bỏ sót, đếm trùng hay có thể chia đều theo một hệ số.

### Hai tính chất quan trọng của ánh xạ

- **Toàn ánh (surjective):** với mọi \(s\in S\), tồn tại ít nhất một \(r\in R\) sao cho \(\varphi(r)=s\). Không có đối tượng đích nào bị bỏ sót.
- **Đơn ánh (injective):** nếu \(\varphi(r_1)=\varphi(r_2)\) thì \(r_1=r_2\). Hai biểu diễn khác nhau không mô tả cùng một đối tượng.

Nếu \(\varphi\) vừa đơn ánh vừa toàn ánh, nó là song ánh (bijection). Khi đó mỗi đối tượng có đúng một biểu diễn và:

\[
|R|=|S|
\]

Song ánh là cách chứng minh hai tập có cùng số phần tử.

## 2. Đếm thiếu: bỏ sót đối tượng cần đếm

Một phép đếm bị **đếm thiếu** khi có ít nhất một đối tượng hợp lệ không được đưa vào bất kỳ trường hợp hoặc biểu diễn nào.

Trong mô hình ánh xạ, điều này xảy ra khi \(\varphi\) không toàn ánh: tồn tại \(s\in S\) không có biểu diễn \(r\in R\) thỏa \(\varphi(r)=s\).

Một nguyên nhân phổ biến là chia trường hợp không bao phủ hết khả năng. Ví dụ, lời giải chỉ xét số dương mà quên số 0, chỉ xét trường hợp các phần tử khác nhau mà quên trường hợp trùng nhau, hoặc chỉ xét chuỗi bắt đầu bằng một nhóm ký tự.

### Ví dụ: đếm số có ba chữ số khác nhau

Ta cần đếm các số nguyên có ba chữ số, trong đó ba chữ số đôi một khác nhau.

Đếm đúng theo từng vị trí:

- Hàng trăm có 9 lựa chọn: từ 1 đến 9.
- Hàng chục có 9 lựa chọn: từ 0 đến 9, trừ chữ số đã dùng ở hàng trăm.
- Hàng đơn vị có 8 lựa chọn: trừ hai chữ số đã dùng.

Theo quy tắc nhân:

\[
9\cdot9\cdot8=648
\]

Một cách đếm thiếu thường gặp là cho rằng cả hàng trăm lẫn hàng chục đều phải chọn từ 1 đến 9. Cách đó tạo ra:

\[
9\cdot8\cdot8=576
\]

Ta đã bỏ sót mọi số có chữ số hàng chục bằng 0. Có:

\[
9\cdot1\cdot8=72
\]

số như vậy. Do đó:

\[
576+72=648
\]

Ví dụ này cho thấy cần xét miền lựa chọn của từng vị trí riêng biệt. Hàng trăm không được bằng 0, nhưng hàng chục và hàng đơn vị được phép bằng 0 nếu chữ số đó chưa được dùng.

### Kiểm tra một phép chia trường hợp

Nếu các trường hợp \(S_1,\ldots,S_k\) được dùng để đếm tập \(S\), muốn cộng:

\[
|S|=|S_1|+\cdots+|S_k|
\]

thì phải bảo đảm:

1. **Bao phủ:** \(S=S_1\cup\cdots\cup S_k\).
2. **Đôi một rời nhau:** \(S_i\cap S_j=\varnothing\) khi \(i\ne j\).

Nếu thiếu bao phủ, ta đếm thiếu. Nếu các trường hợp giao nhau, ta có thể đếm trùng.

## 3. Đếm trùng: một đối tượng được tính nhiều lần

Một phép đếm bị **đếm trùng** khi có hai hoặc nhiều biểu diễn khác nhau cùng mô tả một đối tượng, nhưng lời giải cộng tất cả biểu diễn như thể chúng là các đối tượng riêng biệt.

Trong mô hình ánh xạ, điều này xảy ra khi \(\varphi\) không đơn ánh. Với một đối tượng \(s\), tập:

\[
\varphi^{-1}(s)=\{r\in R\mid\varphi(r)=s\}
\]

được gọi là **thớ** (fiber) của \(s\), tức tập tất cả biểu diễn tạo ra \(s\).

Nếu một đối tượng có nhiều biểu diễn, thớ của nó có nhiều phần tử. Số biểu diễn của \(s\) là:

\[
m(s)=|\varphi^{-1}(s)|
\]

### Ví dụ: cặp có thứ tự và cặp không có thứ tự

Cho tập \(A\) có \(n\) phần tử. Ta muốn đếm các tập con gồm đúng hai phần tử.

Nếu đếm các cặp có thứ tự \((a,b)\) với \(a\ne b\), quy tắc nhân cho:

\[
n(n-1)
\]

Nhưng đối tượng cần đếm là tập không có thứ tự \(\{a,b\}\). Hai biểu diễn:

\[
(a,b)\quad\text{và}\quad(b,a)
\]

đều mô tả cùng một tập \(\{a,b\}\). Mỗi tập con có đúng hai biểu diễn vì \(a\ne b\). Do đó:

\[
\binom n2=\frac{n(n-1)}2
\]

Ở đây phép chia cho 2 hợp lệ vì mọi đối tượng đều có đúng hai cách sắp thứ tự.

Với \(n=5\), có \(5\cdot4=20\) cặp có thứ tự nhưng chỉ có:

\[
\frac{20}{2}=10
\]

tập con gồm hai phần tử.

### Đếm trùng do các trường hợp giao nhau

Nếu hai tập trường hợp \(A\) và \(B\) không rời nhau, cộng \(|A|+|B|\) sẽ đếm các phần tử thuộc giao \(A\cap B\) hai lần.

Công thức đúng là:

\[
|A\cup B|=|A|+|B|-|A\cap B|
\]

Ví dụ, trong tập các chuỗi nhị phân độ dài 3:

- Có 7 chuỗi chứa ít nhất một bit 0.
- Có 7 chuỗi chứa ít nhất một bit 1.
- Có 6 chuỗi chứa cả bit 0 lẫn bit 1.

Nếu cộng \(7+7\), sáu chuỗi ở giao bị tính hai lần. Số chuỗi thuộc ít nhất một trong hai nhóm là:

\[
7+7-6=8
\]

đúng bằng toàn bộ \(2^3=8\) chuỗi nhị phân độ dài 3.

## 4. Khi nào được chia cho số biểu diễn?

Không phải cứ thấy một đối tượng có nhiều cách biểu diễn là có thể chia tổng số biểu diễn cho một con số tùy ý. Phép chia đều chỉ hợp lệ khi mọi đối tượng có cùng số biểu diễn.

Nếu:

\[
|\varphi^{-1}(s)|=k
\quad\text{với mọi }s\in S
\]

thì mỗi đối tượng có đúng \(k\) biểu diễn. Vì các thớ tạo thành một phân hoạch của \(R\), ta có:

\[
|R|=k|S|
\]

và:

\[
\boxed{|S|=\frac{|R|}{k}}
\]

Một ánh xạ có đúng \(k\) phần tử trong mỗi thớ được gọi là ánh xạ \(k\)-đều (k-to-one).

Ví dụ cặp có thứ tự ở phần trước là trường hợp \(k=2\). Mỗi tập con hai phần tử có đúng hai thứ tự, nên chia cho 2.

### Vì sao phải kiểm tra từng thớ?

Giả sử có 12 biểu diễn. Nếu một đối tượng có 2 biểu diễn, một đối tượng khác có 4 biểu diễn và các đối tượng còn lại có số biểu diễn khác, thì không thể chia 12 cho 2 hoặc 4 để thu được số đối tượng.

Điều cần chứng minh không phải “thường có \(k\) cách”, mà là:

\[
\text{mọi đối tượng hợp lệ đều có đúng }k\text{ biểu diễn}
\]

Nếu số biểu diễn thay đổi theo đối tượng, cần phân nhóm theo số biểu diễn hoặc dùng một phương pháp đếm khác.

## 5. Đối xứng và phép chia theo nhóm

Đối xứng là một nguyên nhân quan trọng tạo ra nhiều biểu diễn cho cùng một đối tượng. Một nhóm các phép biến đổi có thể hoán đổi vị trí hoặc thay đổi cách trình bày mà vẫn giữ nguyên đối tượng theo tiêu chuẩn đang xét.

Ví dụ, khi đếm các cặp phần tử không có thứ tự, phép đổi chỗ hai tọa độ không tạo ra đối tượng mới:

\[
(a,b)\longleftrightarrow(b,a)
\]

Trong ngôn ngữ đại số, ta mô tả những phép biến đổi này bằng **tác động nhóm** (group action).

### Quỹ đạo

Cho một nhóm hữu hạn \(G\) tác động lên tập \(X\). Với \(x\in X\), **quỹ đạo** của \(x\) là:

\[
\operatorname{Orb}(x)=\{g\cdot x\mid g\in G\}
\]

Quỹ đạo gồm tất cả đối tượng có thể nhận được từ \(x\) bằng các phép biến đổi thuộc nhóm. Nếu ta muốn đếm các đối tượng được xem là tương đương dưới đối xứng, mỗi quỹ đạo được tính là một đối tượng.

### Nhóm ổn định

Nhóm ổn định của \(x\) là:

\[
\operatorname{Stab}(x)=\{g\in G\mid g\cdot x=x\}
\]

Đây là tập các phép biến đổi không làm thay đổi \(x\).

Định lý quỹ đạo–ổn định cho nhóm hữu hạn:

\[
|\operatorname{Orb}(x)|
=\frac{|G|}{|\operatorname{Stab}(x)|}
\]

Do đó, quỹ đạo có kích thước bằng \(|G|\) chỉ khi nhóm ổn định chỉ chứa phép đồng nhất. Nếu có phép biến đổi khác đồng nhất vẫn giữ nguyên đối tượng, quỹ đạo sẽ nhỏ hơn \(|G|\).

## 6. Khi nào chia cho kích thước nhóm là hợp lệ?

Tác động nhóm được gọi là **tự do** (free) nếu:

\[
g\cdot x=x\Rightarrow g=e
\]

với mọi \(x\in X\), trong đó \(e\) là phần tử đơn vị của nhóm.

Nếu tác động tự do, mọi nhóm ổn định đều chỉ có phần tử đơn vị. Theo định lý quỹ đạo–ổn định:

\[
|\operatorname{Orb}(x)|=|G|
\]

Mọi quỹ đạo có cùng kích thước \(|G|\). Vì vậy số quỹ đạo là:

\[
\boxed{\frac{|X|}{|G|}}
\]

Đây là điều kiện quan trọng để chia tổng số đối tượng có nhãn cho số phép đối xứng.

### Ví dụ hợp lệ: cặp có thứ tự gồm hai phần tử khác nhau

Xét:

\[
X=\{(a,b)\mid a,b\in A,\ a\ne b\}
\]

Nhóm \(G=\{e,\tau\}\) có hai phần tử, trong đó \(\tau\) đổi chỗ:

\[
\tau(a,b)=(b,a)
\]

Vì \(a\ne b\), phép đổi chỗ không giữ nguyên bất kỳ cặp nào. Tác động là tự do, mỗi quỹ đạo có đúng hai phần tử:

\[
\{(a,b),(b,a)\}
\]

Do đó số cặp không có thứ tự gồm hai phần tử là:

\[
\frac{n(n-1)}2
\]

### Phản ví dụ: cho phép hai phần tử bằng nhau

Nếu thay \(a\ne b\) bằng \(a=b\) cũng được phép, các cặp đường chéo:

\[
(a,a)
\]

bị phép đổi chỗ giữ nguyên. Chúng có quỹ đạo kích thước 1, trong khi các cặp \((a,b)\) với \(a\ne b\) có quỹ đạo kích thước 2.

Vì vậy tác động không còn tự do. Nếu chia toàn bộ \(n^2\) cặp cho 2, ta thu được \(n^2/2\), thường không phải số nguyên và không phải số tập con có thể lặp phần tử.

Số tập con đa tập gồm hai phần tử, cho phép lặp, phải được đếm riêng:

- Có \(n\) tập dạng \(\{a,a\}\).
- Có \(\binom n2\) tập dạng \(\{a,b\}\) với \(a\ne b\).

Tổng là:

\[
n+\binom n2=\frac{n(n+1)}2
\]

Ví dụ này cho thấy phép chia theo nhóm chỉ đúng khi kích thước các quỹ đạo bằng nhau.

## 7. Khi các quỹ đạo có kích thước khác nhau

Một tác động nhóm không tự do có thể tạo ra các quỹ đạo có kích thước khác nhau. Khi đó không thể lấy tổng số phần tử chia cho \(|G|\).

Xét tập:

\[
X=\{(x,y,z)\in\mathbb{N}_0^3\mid x+y+z=3\}
\]

Ta có:

\[
|X|=\binom{3+3-1}{3-1}=\binom52=10
\]

Nhóm hoán vị \(S_3\) tác động bằng cách đổi vị trí ba tọa độ. Ta muốn đếm các bộ không phân biệt thứ tự, tức các quỹ đạo.

Các dạng bộ đại diện và kích thước quỹ đạo là:

| Đại diện | Các hoán vị phân biệt | Kích thước quỹ đạo |
|---|---|---:|
| \((3,0,0)\) | \((3,0,0),(0,3,0),(0,0,3)\) | 3 |
| \((2,1,0)\) | Mọi hoán vị của ba giá trị khác nhau | 6 |
| \((1,1,1)\) | Chỉ có một bộ | 1 |

Tổng số bộ có thứ tự vẫn là:

\[
3+6+1=10
\]

Nhưng có 3 quỹ đạo. Không thể chia \(10\) cho \(3!=6\), vì các quỹ đạo có kích thước 3, 6 và 1.

Lý do:

- \((3,0,0)\) có hai tọa độ bằng nhau, nên đổi chỗ hai tọa độ 0 không tạo bộ mới.
- \((2,1,0)\) có ba tọa độ khác nhau, nên cả sáu hoán vị đều khác nhau.
- \((1,1,1)\) không thay đổi dưới bất kỳ hoán vị nào.

Đây là tình huống chia theo đối xứng không hợp lệ nếu ta giả định mọi đối tượng đều có cùng số cách sắp xếp.

## 8. Công thức Burnside: đếm quỹ đạo khi kích thước không đều

Khi tác động nhóm không tự do, một công cụ tổng quát để đếm số quỹ đạo là **bổ đề Burnside**.

Với nhóm hữu hạn \(G\) tác động lên tập hữu hạn \(X\), số quỹ đạo là:

\[
\boxed{
|X/G|=\frac{1}{|G|}
\sum_{g\in G}|\operatorname{Fix}(g)|
}
\]

Trong đó:

\[
\operatorname{Fix}(g)=\{x\in X\mid g\cdot x=x\}
\]

là tập các phần tử được phép biến đổi \(g\) giữ nguyên.

Khác với cách chia trực tiếp \(|X|/|G|\), công thức Burnside tính số phần tử được cố định bởi từng phép biến đổi rồi mới lấy trung bình.

### Áp dụng Burnside cho các bộ ba có tổng bằng 3

Vẫn xét:

\[
X=\{(x,y,z)\in\mathbb{N}_0^3\mid x+y+z=3\}
\]

Ta có \(|X|=10\) và nhóm hoán vị \(S_3\) có 6 phần tử:

- Một phép đồng nhất: giữ nguyên cả 10 bộ.
- Ba phép đổi chỗ hai tọa độ (hoán vị chuyển vị): mỗi phép giữ nguyên 2 bộ, vì hai tọa độ bị đổi chỗ phải bằng nhau.
- Hai phép xoay vòng ba tọa độ: mỗi phép giữ nguyên 1 bộ, vì khi cả ba tọa độ bằng nhau và tổng bằng 3 thì bộ duy nhất là \((1,1,1)\).

Theo Burnside:

\[
|X/S_3|
=\frac{10+3\cdot2+2\cdot1}{6}
=\frac{18}{6}=3
\]

Kết quả đúng bằng ba dạng bộ đại diện:

\[
(3,0,0),\quad(2,1,0),\quad(1,1,1)
\]

Burnside xử lý được trường hợp quỹ đạo không đều vì mỗi phép biến đổi được tính theo số phần tử mà nó cố định.

## 9. Phân biệt ba lỗi bằng số biểu diễn

Có thể tóm tắt mối quan hệ giữa biểu diễn và đối tượng như sau:

| Tình huống | Tính chất ánh xạ | Hệ quả |
|---|---|---|
| Đếm thiếu | Không toàn ánh | Có đối tượng không được biểu diễn |
| Đếm trùng | Không đơn ánh | Có đối tượng có nhiều biểu diễn |
| Đếm đúng bằng một biểu diễn | Song ánh | Mỗi đối tượng có đúng một biểu diễn |
| Chia đều cho \(k\) | Mọi thớ có đúng \(k\) phần tử | \(|S|=|R|/k\) |
| Chia theo nhóm đối xứng | Mọi quỹ đạo có cùng kích thước | Có thể chia \(|X|\) cho kích thước quỹ đạo |
| Quỹ đạo không đều | Kích thước thớ/quỹ đạo thay đổi | Không chia bằng một hệ số chung; cân nhắc Burnside |

Lưu ý rằng một phép đếm có thể vừa bỏ sót vừa đếm trùng. Khi đó tổng cuối cùng thậm chí có thể tình cờ đúng, nhưng lập luận vẫn không hợp lệ. Cần kiểm tra cấu trúc của phép đếm thay vì chỉ nhìn kết quả số học.

## 10. Quy trình kiểm tra một lời giải tổ hợp

Trước khi chấp nhận kết quả đếm, hãy thực hiện các bước sau:

1. **Định nghĩa tập đích:** viết rõ một đối tượng hợp lệ là gì; có phân biệt thứ tự, nhãn, phần tử lặp hay không?
2. **Định nghĩa tập biểu diễn:** mô tả chính xác các lựa chọn hoặc cấu hình mà lời giải đang đếm.
3. **Xây dựng ánh xạ:** xác định mỗi biểu diễn tạo ra đối tượng nào.
4. **Kiểm tra bao phủ:** chứng minh mọi đối tượng hợp lệ có ít nhất một biểu diễn.
5. **Kiểm tra trùng lặp:** xem hai biểu diễn khác nhau có thể tạo cùng đối tượng hay không.
6. **Đếm số biểu diễn mỗi đối tượng:** nếu định chia cho \(k\), phải chứng minh mọi đối tượng có đúng \(k\) biểu diễn.
7. **Nếu dùng đối xứng:** xác định nhóm tác động, quỹ đạo và nhóm ổn định; kiểm tra tác động có tự do hay các quỹ đạo có cùng kích thước không.
8. **Nếu quỹ đạo không đều:** phân loại theo kích thước quỹ đạo hoặc dùng bổ đề Burnside.
9. **Kiểm tra trường hợp nhỏ:** liệt kê thủ công với tập có ít phần tử để phát hiện bỏ sót hoặc đếm trùng.
10. **Đối chiếu điều kiện:** xác nhận kết quả là số nguyên không âm và phù hợp với các giới hạn hiển nhiên của bài toán.

## 11. Những lỗi thường gặp

- **Không phân biệt đối tượng và cách biểu diễn:** hai biểu diễn khác nhau có thể vẫn là cùng một đối tượng.
- **Chia trường hợp không bao phủ hết:** làm mất những trường hợp đặc biệt như số 0, phần tử lặp hoặc thứ tự khác nhau.
- **Cộng các trường hợp có giao:** phần tử ở giao bị tính nhiều lần nếu không trừ phần giao.
- **Chia cho 2 chỉ vì có thể đổi thứ tự:** cần chứng minh mọi đối tượng có đúng hai thứ tự khác nhau.
- **Chia cho \(|G|\) khi tác động không tự do:** đối tượng có đối xứng nội tại có thể có quỹ đạo nhỏ hơn \(|G|\).
- **Cho rằng mọi hoán vị đều khác nhau:** nếu các thành phần trùng nhau, nhiều hoán vị tạo cùng một bộ.
- **Dùng Burnside mà đếm sai phần tử cố định:** phải xét điều kiện \(g\cdot x=x\) riêng cho từng loại phép biến đổi.
- **Chỉ kiểm tra kết quả cuối:** kết quả tình cờ đúng không chứng minh phương pháp đếm hợp lệ.
- **Nhầm số đối tượng có nhãn với không nhãn:** bỏ nhãn hoặc bỏ thứ tự là thao tác lấy lớp tương đương, cần xác định rõ quan hệ tương đương.

## 12. Tự kiểm tra

**Bài 1.** Có \(n(n-1)\) cặp có thứ tự \((a,b)\) với \(a\ne b\). Vì sao số tập con gồm hai phần tử là \(n(n-1)/2\)?

Mỗi tập \(\{a,b\}\) có đúng hai biểu diễn \((a,b)\) và \((b,a)\). Vì hai phần tử khác nhau nên hai biểu diễn này luôn phân biệt. Do đó chia cho 2 là hợp lệ.

**Bài 2.** Đếm số có ba chữ số khác nhau bằng \(9\cdot8\cdot8\) sai ở đâu?

Cách đếm đó loại chữ số 0 khỏi hàng chục, nên bỏ sót các số có hàng chục bằng 0. Hàng chục có 9 lựa chọn, không phải 8; kết quả đúng là \(9\cdot9\cdot8=648\).

**Bài 3.** Nếu mỗi đối tượng có đúng 4 biểu diễn, tổng số biểu diễn là 80, có bao nhiêu đối tượng?

Vì mỗi thớ có đúng 4 phần tử:

\[
|S|=\frac{80}{4}=20
\]

**Bài 4.** Vì sao không thể chia 10 bộ ba không âm có tổng 3 cho \(3!=6\) để đếm các bộ không phân biệt thứ tự?

Vì các quỹ đạo có kích thước 3, 6 và 1. Tác động của \(S_3\) không tự do; các bộ có tọa độ lặp được giữ nguyên bởi một số hoán vị khác đồng nhất.

**Bài 5.** Trong ví dụ các bộ ba có tổng bằng 3, công thức Burnside cho bao nhiêu quỹ đạo?

\[
\frac{10+3\cdot2+2\cdot1}{6}=3
\]

**Bài 6.** Khi cộng số phần tử của hai trường hợp \(A\) và \(B\), điều kiện nào giúp không đếm trùng?

Cần \(A\cap B=\varnothing\). Nếu hai trường hợp giao nhau, phải trừ số phần tử của phần giao theo công thức bao hàm–loại trừ.

Một phép đếm đáng tin cậy cần chứng minh rằng mọi đối tượng đều được tạo ra và số lần mỗi đối tượng được tạo ra đã được kiểm soát. Chia cho một hệ số chỉ hợp lệ khi số biểu diễn hoặc kích thước quỹ đạo là đồng đều. Khi đối xứng tạo ra các quỹ đạo khác kích thước, cần phân tích nhóm ổn định hoặc dùng công thức Burnside thay vì chia cơ học cho số phép biến đổi.
