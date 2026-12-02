# Biến ngẫu nhiên là hàm từ kết quả phép thử đến giá trị

Một lần chạy chương trình có thể tạo ra rất nhiều thông tin: các lựa chọn ngẫu nhiên, thứ tự xử lý, kết quả trả về và số phép so sánh. Khi phân tích, ta thường chỉ quan tâm một đại lượng, chẳng hạn số lần thử hoặc chi phí thực hiện.

**Biến ngẫu nhiên** là công cụ chuyển mỗi kết quả đầy đủ của phép thử thành giá trị của đại lượng cần nghiên cứu. Cách nhìn quan trọng là: biến ngẫu nhiên là một **hàm xác định**, còn tính ngẫu nhiên đến từ kết quả được đưa vào hàm.

Trong chương **Biến ngẫu nhiên**, bài học này nối kiến thức về hàm và tập hợp với xác suất. Ta sẽ phân biệt kết quả sơ cấp, hàm quan sát và giá trị nhận được; sau đó xây dựng phân bố bằng cách gom xác suất của những kết quả cho cùng một giá trị.

## 1. Ba tầng cần phân biệt

Xét một phép thử có không gian mẫu \(\Omega\). Một kết quả sơ cấp là một phần tử \(\omega\in\Omega\).

Một biến ngẫu nhiên thực được viết:

\[
X:\Omega\longrightarrow\mathbb R.
\]

Hàm \(X\) gán cho mỗi kết quả \(\omega\) đúng một số thực \(X(\omega)\).

| Ký hiệu | Đối tượng | Ví dụ |
|---|---|---|
| \(\omega\) | Kết quả đầy đủ của một lần thử | Chuỗi bit \(101\) |
| \(X\) | Quy tắc biến kết quả thành số | Đếm số bit 1 |
| \(X(\omega)\) | Giá trị ở kết quả cụ thể | \(X(101)=2\) |
| \(x\) | Một giá trị số đang xét | \(x=2\) |

Trước khi phép thử xảy ra, ta chưa biết sẽ nhận \(\omega\) nào nên chưa biết \(X(\omega)\). Khi \(\omega\) đã được xác định đầy đủ, giá trị của hàm cũng được xác định.

Không có yêu cầu rằng các kết quả khác nhau phải cho giá trị khác nhau. Ngược lại, việc gom nhiều kết quả thành cùng một giá trị là vai trò thường gặp của biến ngẫu nhiên.

## 2. Ví dụ đầy đủ: đếm bit 1 trong ba lần sinh bit

Sinh ba bit độc lập và cân bằng. Không gian mẫu là:

\[
\Omega=\{000,001,010,011,100,101,110,111\}.
\]

Mỗi chuỗi có xác suất \(1/8\). Định nghĩa:

\[
X(\omega)=\text{số bit 1 trong chuỗi }\omega.
\]

Bảng của hàm:

| Kết quả \(\omega\) | \(X(\omega)\) |
|---|---:|
| \(000\) | 0 |
| \(001\) | 1 |
| \(010\) | 1 |
| \(011\) | 2 |
| \(100\) | 1 |
| \(101\) | 2 |
| \(110\) | 2 |
| \(111\) | 3 |

Tập giá trị thực sự đạt được là:

\[
X(\Omega)=\{0,1,2,3\}.
\]

Hàm được khai báo có đích là \(\mathbb R\), nhưng không có nghĩa là nó nhận mọi số thực. Nó không nhận giá trị \(-1\), \(1{,}5\) hay 7 trong mô hình này.

### 2.1. Tính ngẫu nhiên không nằm trong quy tắc đếm

Quy tắc “đếm số bit 1” không thay đổi giữa các lần thử. Với đầu vào \(101\), nó luôn trả 2.

Điều thay đổi là chuỗi được sinh ra. Vì đầu vào là ngẫu nhiên, đầu ra của hàm trở thành một đại lượng ngẫu nhiên.

Đây cũng là cách một chương trình xác định có thể tạo ra chi phí ngẫu nhiên khi đầu vào hoặc các lựa chọn trong quá trình chạy là ngẫu nhiên.

## 3. Biến cố về giá trị là một tập kết quả sơ cấp

Biểu thức:

\[
\{X=x\}
\]

là cách viết ngắn của:

\[
\{\omega\in\Omega:X(\omega)=x\}.
\]

Nó là một **biến cố**, tức một tập con của không gian mẫu. Không nên hiểu \(X=x\) là đang gán lại hàm \(X\) bằng một hằng số.

Trong ví dụ:

\[
\{X=2\}=\{011,101,110\}.
\]

Tương tự:

\[
\{X\ge2\}=\{011,101,110,111\},
\]

và:

\[
\{X\le1\}=\{000,001,010,100\}.
\]

Do đó:

\[
P(X=2)=\frac38,
\qquad
P(X\ge2)=\frac48=\frac12.
\]

Xác suất được gán cho các **tập kết quả** mà điều kiện về \(X\) mô tả.

### 3.1. Cách viết bằng ảnh ngược

Với một tập giá trị \(B\subseteq\mathbb R\), đặt:

\[
X^{-1}(B)=\{\omega\in\Omega:X(\omega)\in B\}.
\]

Đây là ảnh ngược của \(B\) qua hàm \(X\), không phải một hàm nghịch đảo số học.

Ta có:

\[
\boxed{P(X\in B)=P(X^{-1}(B)).}
\]

Ví dụ, với \(B=\{0,3\}\):

\[
X^{-1}(B)=\{000,111\},
\qquad
P(X\in\{0,3\})=\frac14.
\]

Cách viết ảnh ngược làm rõ cầu nối giữa một điều kiện số học và một biến cố trong không gian mẫu.

## 4. Từ hàm quan sát đến phân bố xác suất

Một biến ngẫu nhiên không chỉ có tập giá trị; mỗi giá trị còn có một xác suất nhận được.

Trong mô hình hữu hạn, với mỗi \(x\):

\[
\boxed{
P(X=x)=\sum_{\omega:\,X(\omega)=x}P(\{\omega\}).
}
\]

Ta cộng xác suất của tất cả kết quả sơ cấp được hàm gửi tới cùng giá trị \(x\).

Với số bit 1 trong ba bit cân bằng:

| Giá trị \(x\) | Kết quả cho giá trị đó | \(P(X=x)\) |
|---:|---|---:|
| 0 | \(000\) | \(1/8\) |
| 1 | \(001,010,100\) | \(3/8\) |
| 2 | \(011,101,110\) | \(3/8\) |
| 3 | \(111\) | \(1/8\) |

Bảng này là **phân bố xác suất** của \(X\). Tổng các xác suất bằng 1:

\[
\frac18+\frac38+\frac38+\frac18=1.
\]

Lý do là mỗi kết quả sơ cấp được gửi tới đúng một giá trị. Các tập \(\{X=x\}\), với \(x\) chạy qua những giá trị đạt được, rời nhau và phủ toàn bộ \(\Omega\).

### 4.1. Không gian mẫu đều chưa làm giá trị của biến ngẫu nhiên đều

Tám chuỗi đồng khả năng nhưng bốn giá trị \(0,1,2,3\) không đồng khả năng. Giá trị 1 và 2 có nhiều kết quả sơ cấp tạo ra hơn.

Trong mô hình hữu hạn đồng khả năng:

\[
P(X=x)=\frac{|\{\omega:X(\omega)=x\}|}{|\Omega|}.
\]

Chỉ khi các nhóm kết quả có cùng số phần tử thì những giá trị tương ứng mới đồng khả năng.

### 4.2. Thay xác suất đầu vào có thể thay phân bố đầu ra

Nếu ba bit vẫn được đếm bằng cùng hàm \(X\), nhưng bit 1 xuất hiện với xác suất khác \(1/2\), phân bố của \(X\) sẽ thay đổi.

Ví dụ, nếu chỉ hai chuỗi \(000\) và \(111\) có xác suất dương, mỗi chuỗi \(1/2\), thì:

\[
P(X=0)=P(X=3)=\frac12,
\qquad
P(X=1)=P(X=2)=0.
\]

Hàm quan sát không đổi; phân bố trên không gian mẫu đã đổi. Vì vậy, chỉ biết công thức của \(X\) mà chưa biết cơ chế ngẫu nhiên thì thường chưa đủ để tính phân bố.

## 5. Kết quả sơ cấp không cần là một con số

Không gian mẫu có thể chứa chuỗi, tập, hoán vị, cây hoặc toàn bộ lịch sử chạy chương trình. Biến ngẫu nhiên là phép đo số trên những đối tượng đó.

| Kết quả sơ cấp | Một biến ngẫu nhiên có thể định nghĩa |
|---|---|
| Chuỗi bit độ dài \(n\) | Số bit 1 |
| Một hoán vị của \(n\) phần tử | Số vị trí đúng với thứ tự ban đầu |
| Một tập yêu cầu gửi đến hệ thống | Số yêu cầu bị lỗi |
| Một đồ thị được sinh ngẫu nhiên | Số cạnh hoặc số thành phần liên thông |
| Lịch sử chạy thuật toán | Số phép so sánh hoặc số vòng lặp |

Điều cần là với mỗi kết quả đã mô tả đầy đủ, quy tắc phải cho đúng một giá trị.

### Ví dụ một phép thử có nhiều biến ngẫu nhiên

Trên cùng không gian ba bit, có thể định nghĩa:

\[
X(\omega)=\text{số bit 1},
\]

\[
Y(\omega)=\text{giá trị bit đầu tiên},
\]

\[
Z(\omega)=\text{số lần hai bit kề nhau khác nhau}.
\]

Với \(\omega=101\):

\[
X(101)=2,\qquad Y(101)=1,\qquad Z(101)=2.
\]

Ba biến mô tả ba đặc điểm khác nhau của cùng một lần thử. Không phải mỗi biến ngẫu nhiên đều tương ứng với một phép thử độc lập mới.

## 6. Biến chỉ báo: biến một biến cố thành số

Với một biến cố \(A\), định nghĩa biến chỉ báo:

\[
\mathbf1_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
\]

Nó mã hóa câu trả lời đúng–sai bằng 1–0. Phân bố của nó là:

\[
P(\mathbf1_A=1)=P(A),
\qquad
P(\mathbf1_A=0)=1-P(A).
\]

Ví dụ, \(A=\{\text{lần chạy thất bại}\}\), thì \(\mathbf1_A\) là số lỗi của một lần chạy: 0 hoặc 1.

Nếu có \(n\) yêu cầu và \(A_i\) là biến cố yêu cầu thứ \(i\) lỗi, tổng:

\[
N=\sum_{i=1}^{n}\mathbf1_{A_i}
\]

là số yêu cầu bị lỗi. Công thức định nghĩa \(N\) đúng dù các yêu cầu độc lập hay phụ thuộc; quan hệ giữa chúng sẽ ảnh hưởng phân bố của \(N\).

Biến chỉ báo là cầu nối cơ bản giữa xác suất của biến cố và việc đếm số lần biến cố xuất hiện.

## 7. Hàm của một biến ngẫu nhiên

Nếu \(X\) là biến ngẫu nhiên và \(g\) là một hàm số phù hợp, ta có thể định nghĩa:

\[
Y=g(X),
\qquad
Y(\omega)=g(X(\omega)).
\]

Trong mô hình hữu hạn, mọi phép gán số xác định như vậy đều cho một biến ngẫu nhiên mới.

Ví dụ, nếu \(X\) là số yêu cầu lỗi, có thể đặt:

- \(Y=2X+5\): chi phí theo một công thức cố định.
- \(Z=\mathbf1_{\{X\ge1\}}\): có xuất hiện lỗi hay không.
- \(W=X^2\): bình phương số lỗi, dùng trong các phép phân tích khác.

### 7.1. Gom giá trị khi biến đổi

Nếu \(X\) rời rạc, thì:

\[
P(Y=y)=\sum_{x:\,g(x)=y}P(X=x).
\]

Lấy ví dụ \(X\) là số bit 1 trong ba bit, và:

\[
Y=\min(X,1).
\]

Khi đó \(Y=0\) chỉ nếu \(X=0\), còn \(Y=1\) nếu \(X\) bằng 1, 2 hoặc 3. Do đó:

\[
P(Y=0)=\frac18,
\qquad
P(Y=1)=\frac78.
\]

Phép biến đổi làm mất thông tin: biết \(Y=1\) không cho biết chính xác có bao nhiêu bit 1.

### 7.2. Dữ liệu số không phải lúc nào cũng là đại lượng nên cộng

Có thể mã hóa tên máy chủ thành 1, 2, 3 rồi coi mã nhận được là một biến ngẫu nhiên. Tuy nhiên, trung bình của các mã có thể không mang ý nghĩa nghiệp vụ nào.

Khi chọn biến để phân tích, nên xác định cả ý nghĩa của giá trị và đơn vị đo. Số yêu cầu, thời gian mili giây và mã định danh là ba loại thông tin khác nhau dù đều được biểu diễn bằng số.

## 8. Cùng phân bố không có nghĩa là cùng biến ngẫu nhiên

Sinh hai bit độc lập và cân bằng. Đặt:

\[
X(\omega)=\text{bit thứ nhất},
\qquad
Y(\omega)=\text{bit thứ hai}.
\]

Cả hai đều có phân bố:

\[
P(X=0)=P(X=1)=\frac12,
\]

và tương tự với \(Y\). Nhưng trên kết quả \(01\):

\[
X(01)=0,\qquad Y(01)=1.
\]

Vì vậy \(X\) và \(Y\) là hai hàm khác nhau dù cùng phân bố.

Bây giờ định nghĩa \(Z=X\). \(Z\) cũng có cùng phân bố như \(X,Y\), nhưng:

- \(X,Y\) độc lập theo cơ chế sinh hai bit.
- \(X,Z\) luôn bằng nhau, nên không độc lập trong ví dụ không hằng này.

Chỉ biết phân bố riêng lẻ của các biến chưa đủ để biết chúng liên hệ với nhau thế nào. Cần thông tin về việc các giá trị cùng xuất hiện trên một kết quả sơ cấp.

## 9. Ví dụ khoa học máy tính: số phép so sánh khi tìm kiếm

Có \(n\) phần tử phân biệt, trong đó có đúng một phần tử đích. Chọn đều một hoán vị của các phần tử rồi tìm kiếm tuyến tính từ đầu đến khi gặp đích.

### 9.1. Không gian mẫu

Một kết quả \(\omega\) là một hoán vị đầy đủ. Có:

\[
|\Omega|=n!
\]

kết quả đồng khả năng theo giả thiết xáo trộn đều.

### 9.2. Hàm chi phí

Định nghĩa:

\[
C(\omega)=\text{số phép so sánh để tìm thấy đích trong hoán vị }\omega.
\]

Nếu đích ở vị trí \(j\), thuật toán thực hiện \(j\) phép so sánh, nên:

\[
C(\omega)=j.
\]

Tập giá trị là \(\{1,2,\ldots,n\}\).

### 9.3. Phân bố của chi phí

Với một vị trí \(j\) cố định, có \((n-1)!\) hoán vị đặt đích ở đó: cố định đích, sắp xếp các phần tử còn lại tùy ý.

Do đó:

\[
P(C=j)=\frac{(n-1)!}{n!}=\frac1n.
\]

Chi phí đồng khả năng trên các vị trí, dù không gian mẫu ban đầu gồm \(n!\) đối tượng lớn hơn nhiều.

Nếu muốn tính xác suất phải thực hiện hơn \(k\) phép so sánh, với \(0\le k\le n\):

\[
P(C>k)=\frac{n-k}{n}.
\]

Đây là một câu hỏi về phân bố chi phí, khác với chỉ hỏi chi phí xấu nhất là \(n\).

### 9.4. Điều gì làm mô hình đúng hoặc sai?

Kết luận phụ thuộc các giả thiết:

- Đích tồn tại đúng một lần.
- Hoán vị được chọn đều.
- Thuật toán tìm từ trái sang phải và dừng khi gặp đích.
- Chi phí đang đếm là số phép so sánh, không phải thời gian chạy vật lý.

Nếu phần tử đích thường được đặt gần đầu danh sách, phân bố của \(C\) không còn đều. Nếu muốn đo thời gian thực, có thể cần mô hình hóa thêm bộ nhớ đệm, lịch thực thi hoặc các yếu tố khác.

Biến ngẫu nhiên buộc ta nói rõ đang đo đại lượng nào trên những lần chạy nào.

## 10. Mô hình hóa phần ngẫu nhiên của một chương trình

Một chương trình có thể gọi bộ sinh số ngẫu nhiên nhiều lần. Ta có thể coi toàn bộ dãy lựa chọn của nó là một phần của \(\omega\).

Ví dụ:

```text
omega = toàn bộ lựa chọn ngẫu nhiên cho một lần chạy
result = runAlgorithm(input, omega)
X(omega) = số phép so sánh trong result
```

Khi đầu vào và mọi lựa chọn trong \(\omega\) đã cố định, một thuật toán xác định cho một chi phí xác định. Nếu còn yếu tố khiến cùng \(\omega\) có nhiều chi phí khác nhau, mô tả kết quả có thể chưa đủ đầy đủ cho đại lượng đó.

### 10.1. Ngẫu nhiên từ đầu vào và từ thuật toán

Có thể xét các mô hình khác nhau:

| Nguồn ngẫu nhiên | Những gì được giữ cố định |
|---|---|
| Đầu vào ngẫu nhiên | Thuật toán xác định |
| Lựa chọn ngẫu nhiên bên trong | Đầu vào cụ thể |
| Cả đầu vào và lựa chọn bên trong | Các quy tắc sinh tương ứng |

Cùng một chương trình có thể có các biến chi phí với phân bố khác nhau dưới các mô hình này. Không thể dùng kết quả trung bình theo một phân bố đầu vào để tự động kết luận về mọi đầu vào cố định.

### 10.2. Cần định nghĩa giá trị cho mọi kết quả đang xét

Nếu \(X\) là “số bước đến khi tìm được kết quả”, cần xét cả trường hợp không tìm được hoặc chương trình không kết thúc.

Có thể giới hạn số bước bằng thời gian chờ và đo chi phí tới lúc dừng. Cũng có thể dùng giá trị \(+\infty\) trong một mô hình mở rộng, nhưng khi đó phải nói rõ rằng biến nhận giá trị thực mở rộng và các phép phân tích tiếp theo có thể cần điều kiện bổ sung.

Không nên bỏ quên một nhánh có xác suất dương rồi xem \(X\) như một hàm đã xác định đầy đủ.

## 11. Rời rạc, liên tục và điều kiện kỹ thuật

### 11.1. Biến ngẫu nhiên rời rạc

Một biến là rời rạc nếu các giá trị có xác suất dương nằm trong một tập hữu hạn hoặc đếm được, và tổng xác suất trên tập đó bằng 1.

Các ví dụ quen thuộc là số bit 1, số yêu cầu lỗi hoặc số phép so sánh. Giá trị của biến rời rạc không nhất thiết là số nguyên: một biến nhận các giá trị \(0;0{,}5;1\) vẫn rời rạc.

Nếu \(\Omega\) hữu hạn, mọi hàm thực trên \(\Omega\) chỉ có hữu hạn giá trị, nên cho một biến rời rạc trong mô hình xác suất hữu hạn thông thường.

### 11.2. Biến ngẫu nhiên có phân bố liên tục

Một số đại lượng được mô hình hóa bằng phân bố liên tục, chẳng hạn thời gian chờ. Khi đó xác suất thường được tính cho khoảng giá trị, không phải bằng cách cộng hữu hạn các xác suất điểm.

Việc hàm có đích là \(\mathbb R\) chưa làm nó trở thành biến liên tục. Cả biến rời rạc và biến liên tục đều có thể là hàm nhận giá trị thực; phân loại phụ thuộc vào phân bố.

### 11.3. Điều kiện để các câu hỏi xác suất có nghĩa

Trong không gian hữu hạn với mọi tập con đều là biến cố, mọi hàm \(X:\Omega\to\mathbb R\) đều dùng được.

Trong lý thuyết tổng quát, không nhất thiết mọi tập con của \(\Omega\) đều được gán xác suất. Ta yêu cầu \(X\) có tính đo được: với mọi \(t\in\mathbb R\), tập:

\[
\{\omega:X(\omega)\le t\}
\]

phải là một biến cố được phép tính xác suất. Điều kiện này bảo đảm các câu hỏi như \(P(X\le t)\) được xác định. Với các ví dụ hữu hạn trong bài, điều kiện đó tự động thỏa mãn.

## 12. Quy trình xây dựng một biến ngẫu nhiên

Khi mô hình hóa một đại lượng, có thể làm theo trình tự:

1. **Mô tả phép thử:** quá trình nào đang được thực hiện?
2. **Chọn \(\Omega\):** một kết quả cần ghi đủ thông tin nào?
3. **Nêu phân bố của kết quả:** đều, có trọng số hay được sinh theo cơ chế nào?
4. **Định nghĩa hàm:** với từng \(\omega\), đại lượng cần đo được tính ra sao?
5. **Xác định tập giá trị và đơn vị:** số lần, số byte, mili giây hay một đại lượng khác?
6. **Đổi câu hỏi thành biến cố:** chẳng hạn \(\{X\ge k\}\), \(\{X=0\}\).
7. **Gom xác suất:** cộng các kết quả dẫn tới cùng điều kiện giá trị.

Có thể kiểm tra định nghĩa bằng ba câu hỏi:

- Một kết quả cụ thể có cho đúng một giá trị không?
- Có nhánh nào của phép thử chưa được gán giá trị không?
- Những kết quả được gom cùng nhau có thực sự có cùng đại lượng cần đo không?

Một mô hình tốt thường bỏ được thông tin không cần thiết nhưng vẫn giữ đủ thông tin để mọi đại lượng đang nghiên cứu được xác định.

## 13. Các lỗi thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Biến ngẫu nhiên tự thay đổi quy tắc tính giữa các lần thử.” | Hàm được cố định; đầu vào ngẫu nhiên làm giá trị đầu ra thay đổi. |
| “\(X\) là một kết quả sơ cấp.” | \(X\) là hàm; \(\omega\) là kết quả; \(X(\omega)\) là giá trị. |
| “Có bốn giá trị thì mỗi giá trị xác suất \(1/4\).” | Cần cộng xác suất những kết quả sơ cấp dẫn tới từng giá trị. |
| “Hai biến cùng phân bố thì chúng luôn bằng nhau.” | Cùng phân bố chỉ nói các xác suất riêng lẻ bằng nhau, không nói giá trị trên từng lần thử. |
| “Hai biến khác tên thì độc lập.” | Chúng có thể được tính từ cùng dữ liệu và phụ thuộc mạnh. |
| “Đích là số thực nên biến liên tục.” | Một hàm nhận vài giá trị số thực vẫn là biến rời rạc. |
| “Đếm phép so sánh là đo được thời gian thực.” | Đó là một mô hình chi phí; thời gian thực có thể phụ thuộc yếu tố khác. |
| “Chỉ cần định nghĩa chi phí ở các lần chạy thành công.” | Cần xác định cách xử lý mọi kết quả thuộc mô hình, kể cả thất bại hoặc không kết thúc. |

## 14. Bài tập tự kiểm tra

### Bài 1: Một biến trên hai xúc xắc

Gieo hai xúc xắc độc lập và cân bằng. Đặt \(X(i,j)=\max(i,j)\).

1. Tính \(X(2,5)\).
2. Mô tả biến cố \(\{X\le2\}\).
3. Tính xác suất biến cố đó.

**Gợi ý đối chiếu:** Giá trị là 5. Biến cố gồm \((1,1),(1,2),(2,1),(2,2)\), nên xác suất bằng \(4/36=1/9\).

### Bài 2: Không đồng khả năng sau khi gom

Chọn đều một số trong \(\{1,2,3,4,5,6\}\). Đặt \(X=0\) nếu số được chọn nhỏ hơn 3, và \(X=1\) trong các trường hợp còn lại.

**Gợi ý đối chiếu:** \(P(X=0)=2/6=1/3\), \(P(X=1)=4/6=2/3\). Hai giá trị không đồng khả năng.

### Bài 3: Hàm của biến ngẫu nhiên

Với ba bit độc lập cân bằng, \(X\) là số bit 1. Đặt \(Y=3-X\). Mô tả ý nghĩa \(Y\) và phân bố của nó.

**Gợi ý đối chiếu:** \(Y\) đếm số bit 0. Phân bố trên \(0,1,2,3\) lần lượt là \(1/8,3/8,3/8,1/8\). Nó cùng phân bố với \(X\), nhưng không phải cùng hàm; ví dụ ở \(000\), \(X=0\), \(Y=3\).

### Bài 4: Biến chỉ báo

Một phép thử có biến cố \(A\) với xác suất \(0{,}2\). Đặt \(I=\mathbf1_A\). Tìm tập giá trị có thể nhận và xác suất của từng giá trị.

**Gợi ý đối chiếu:** \(I\) nhận 1 với xác suất \(0{,}2\), nhận 0 với xác suất \(0{,}8\).

### Bài 5: Chọn đúng không gian mẫu cho chi phí

Một thuật toán dùng ngẫu nhiên để chọn điểm bắt đầu, sau đó quét danh sách theo thứ tự cố định. Muốn số phép kiểm tra là một hàm xác định của kết quả sơ cấp, cần ghi lại thông tin nào?

**Gợi ý đối chiếu:** Cần cố định hoặc ghi đủ đầu vào và lựa chọn điểm bắt đầu, cùng mọi lựa chọn khác ảnh hưởng quá trình quét. Nếu chỉ ghi “tìm thấy hay không”, thông tin có thể chưa đủ để xác định số phép kiểm tra.

## 15. Những điều cần nắm vững

Biến ngẫu nhiên là một hàm từ kết quả đầy đủ của phép thử tới giá trị số của đại lượng cần đo. Tính ngẫu nhiên đến từ kết quả đầu vào; hàm quan sát phải cho một giá trị xác định trên mỗi kết quả được xét.

Một điều kiện về giá trị của biến, như \(X\le t\), tương ứng với ảnh ngược là một biến cố trong không gian mẫu. Phân bố của biến được tạo bằng cách cộng xác suất những kết quả cho cùng giá trị, nên đầu vào đồng khả năng không bảo đảm đầu ra đồng khả năng.

Cách nhìn hàm giúp tách rõ mô hình ngẫu nhiên khỏi đại lượng quan sát. Nó là nền tảng để nghiên cứu số lỗi, thời gian chờ, chi phí thuật toán và các đại lượng khác bằng công cụ xác suất, đồng thời giữ chính xác giả thiết, đơn vị và ý nghĩa của từng phép tính.