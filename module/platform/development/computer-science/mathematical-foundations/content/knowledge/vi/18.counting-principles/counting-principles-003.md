# Quy tắc nhân và quá trình lựa chọn theo bước

## 1. Khi một kết quả được tạo qua nhiều lựa chọn

Giả sử một hệ thống cho phép tạo một cấu hình bằng ba bước:

1. Chọn một trong \(2\) chế độ xử lý.
2. Chọn một trong \(3\) định dạng xuất.
3. Chọn một trong \(2\) ngôn ngữ.

Nếu mọi lựa chọn ở một bước đều có thể tiếp tục với đúng số lựa chọn đã nêu ở các bước sau, số cấu hình là:

\[
2\cdot3\cdot2=12.
\]

Đây là ứng dụng của **quy tắc nhân**: đếm các kết quả hoàn chỉnh bằng cách đếm số cách thực hiện từng bước.

Trong khoa học máy tính, quy tắc này giúp đếm chuỗi, cấu hình, phép gán, trạng thái, trường hợp kiểm thử và số đường đi trong một quá trình sinh dữ liệu. Điều quan trọng không chỉ là nhân các con số, mà còn là xác định đúng các bước và bảo đảm mỗi kết quả được đếm đúng một lần.

## 2. Phát biểu quy tắc nhân

### 2.1. Hai bước

Giả sử một công việc được hoàn thành qua hai bước:

- Bước 1 có \(m\) lựa chọn.
- Sau **mỗi** lựa chọn hợp lệ của bước 1, bước 2 có đúng \(k\) lựa chọn hợp lệ.

Nếu mỗi cặp lựa chọn tạo ra một kết quả phân biệt và mọi kết quả cần đếm đều được tạo ra như vậy, tổng số kết quả là:

\[
\boxed{m\cdot k.}
\]

Có thể hình dung \(m\) nhóm kết quả, mỗi nhóm ứng với một lựa chọn đầu tiên và chứa \(k\) kết quả hoàn chỉnh. Các nhóm không trùng nhau vì kết quả vẫn phân biệt được lựa chọn đầu tiên của nó.

### 2.2. Nhiều bước

Giả sử có \(r\) bước. Sau mỗi chuỗi lựa chọn hợp lệ của \(i-1\) bước đầu, bước \(i\) có đúng \(k_i\) cách tiếp tục. Khi đó, số chuỗi lựa chọn hoàn chỉnh là:

\[
\boxed{\prod_{i=1}^{r}k_i=k_1k_2\cdots k_r.}
\]

Để tích này cũng là số **kết quả cần đếm**, phải có sự tương ứng một-một giữa chuỗi lựa chọn hoàn chỉnh và các kết quả đó.

Các số \(k_i\) có thể khác nhau giữa các bước. Điều cần giữ là tại cùng bước \(i\), mọi nhánh đã đến bước đó đều có cùng \(k_i\) cách tiếp tục, nếu ta muốn dùng trực tiếp một tích duy nhất như trên.

### 2.3. Lập luận bằng quy nạp theo số bước

Sau bước đầu có \(k_1\) chuỗi lựa chọn dài \(1\). Nếu sau \(i-1\) bước có \(k_1\cdots k_{i-1}\) chuỗi, và mỗi chuỗi có \(k_i\) cách mở rộng, thì sau bước \(i\) có:

\[
(k_1\cdots k_{i-1})k_i
\]

chuỗi. Tiếp tục đến bước \(r\) cho công thức tích.

Lập luận này giải thích điều kiện “sau mỗi chuỗi lựa chọn hợp lệ”: ta phải biết mọi chuỗi ở tầng trước có bao nhiêu cách mở rộng, không chỉ biết một nhánh điển hình.

## 3. Tích Descartes và cây lựa chọn

### 3.1. Trường hợp các tập lựa chọn cố định

Nếu bước 1 chọn từ tập hữu hạn \(A\), bước 2 chọn từ tập hữu hạn \(B\), và mọi cặp đều được phép, tập kết quả là tích Descartes:

\[
A\times B=\{(a,b):a\in A,\ b\in B\}.
\]

Quy tắc nhân cho:

\[
|A\times B|=|A||B|.
\]

Tổng quát:

\[
|A_1\times\cdots\times A_r|
=|A_1|\cdots|A_r|.
\]

Ví dụ, nếu \(A=\{\text{nhanh},\text{đầy đủ}\}\) và \(B=\{\text{JSON},\text{CSV},\text{XML}\}\), có \(2\cdot3=6\) cặp chế độ và định dạng.

### 3.2. Cây lựa chọn

Trong cây lựa chọn:

- Gốc biểu diễn chưa thực hiện bước nào.
- Một nút ở độ sâu \(i\) biểu diễn chuỗi lựa chọn của \(i\) bước đầu.
- Các nút con biểu diễn những cách thực hiện bước tiếp theo.
- Mỗi lá ở tầng cuối biểu diễn một chuỗi lựa chọn hoàn chỉnh.

Ví dụ, với \(2\) lựa chọn đầu và \(3\) lựa chọn sau mỗi lựa chọn đầu:

```text
Bắt đầu
├── A
│   ├── A1
│   ├── A2
│   └── A3
└── B
    ├── B1
    ├── B2
    └── B3
```

Cây có \(6\) lá. Nếu mỗi lá lại có \(2\) cách chọn ngôn ngữ, số lá mới là \(6\cdot2=12\).

Không cần vẽ toàn bộ cây để dùng quy tắc nhân. Cây là công cụ kiểm tra xem số nhánh có thật sự đều ở mỗi tầng và có nhánh nào bị cấm hay không.

## 4. Không cần các lựa chọn hoàn toàn độc lập

### 4.1. Số lựa chọn có thể phụ thuộc những gì đã chọn

Chọn người giữ hai vai trò khác nhau từ \(5\) người, với điều kiện một người không giữ cả hai vai trò:

- Vai trò thứ nhất: \(5\) cách.
- Vai trò thứ hai: \(4\) cách, vì người đã chọn bị loại.

Số phép phân vai là:

\[
5\cdot4=20.
\]

Danh sách người được chọn ở bước 2 phụ thuộc người đã chọn ở bước 1. Tuy vậy, **số lượng** lựa chọn ở bước 2 luôn bằng \(4\), nên quy tắc nhân vẫn áp dụng.

Đây là điểm thường bị nhầm khi nói các bước phải “độc lập”. Đối với quy tắc đếm đang xét, không cần tập lựa chọn sau hoàn toàn giữ nguyên; cần số cách tiếp tục đúng theo từng nhánh và các kết quả được phân biệt rõ.

### 4.2. Các tập khác nhau nhưng cùng số phần tử

Một giao diện có hai màu:

- Màu đỏ hỗ trợ kích thước S và M.
- Màu xanh hỗ trợ kích thước M và L.

Có \(2\) cách chọn màu, và sau mỗi màu có đúng \(2\) kích thước hợp lệ. Tổng số cặp màu-kích thước là \(2\cdot2=4\), dù tập kích thước phụ thuộc màu đã chọn.

Tuy nhiên, nếu muốn đếm **các kích thước xuất hiện**, kết quả chỉ là \(3\): S, M, L. Đại lượng được đếm đã thay đổi, nên không thể dùng số cặp để trả lời câu hỏi về số kích thước.

### 4.3. Không đồng nhất quy tắc đếm với tính độc lập xác suất

Ở đây, ta đếm số kết quả hợp lệ. Không cần giả định các lựa chọn được thực hiện ngẫu nhiên, có xác suất bằng nhau hoặc độc lập theo nghĩa xác suất. Những giả định đó chỉ cần khi chuyển sang một bài toán xác suất cụ thể.

## 5. Đếm chuỗi và mã theo vị trí

### 5.1. Cho phép lặp ký hiệu

Một chuỗi độ dài \(r\) trên bảng chữ cái có \(k\) ký hiệu, cho phép lặp ở mọi vị trí, có:

\[
\boxed{k^r}
\]

khả năng. Mỗi vị trí là một bước, và ở mỗi bước có \(k\) lựa chọn.

Ví dụ, một chuỗi \(8\) bit có \(2^8=256\) giá trị chuỗi. Ký hiệu tại một vị trí được phép giống ký hiệu ở vị trí khác.

Thứ tự vị trí là một phần của kết quả: `001` và `010` là hai chuỗi khác nhau dù chúng có cùng số chữ số \(0\) và \(1\).

### 5.2. Các vị trí có bảng ký hiệu khác nhau

Giả sử một mã gồm đúng \(3\) chữ cái viết hoa trong A–Z, sau đó là đúng \(2\) chữ số trong 0–9. Cho phép lặp mọi ký hiệu. Số mã là:

\[
26\cdot26\cdot26\cdot10\cdot10=26^3\cdot10^2.
\]

Nếu chỉ cấm lặp trong ba chữ cái, còn hai chữ số vẫn được lặp, số mã là:

\[
26\cdot25\cdot24\cdot10\cdot10=1\,560\,000.
\]

Quy định “không lặp” phải được nói rõ áp dụng cho những vị trí nào. Không tự giảm số lựa chọn chữ số chỉ vì ba chữ cái trước đó đã khác nhau.

### 5.3. Số có r chữ số khác mã gồm r chữ số

Với số nguyên \(r\ge1\), số nguyên dương có đúng \(r\) chữ số thập phân có:

\[
9\cdot10^{r-1}
\]

khả năng. Chữ số đầu có \(9\) cách, từ \(1\) đến \(9\); các vị trí còn lại có \(10\) cách.

Ví dụ, có \(9\cdot10^5=900\,000\) số có đúng \(6\) chữ số. Trong khi đó, một mã gồm đúng \(6\) chữ số và cho phép bắt đầu bằng \(0\) có \(10^6\) chuỗi.

Phải xác định đang đếm biểu diễn dạng chuỗi hay số nguyên có độ dài biểu diễn nhất định. Điều kiện ở vị trí đầu phụ thuộc lựa chọn này.

## 6. Không lặp và các điều kiện cục bộ

### 6.1. Chọn có thứ tự, không hoàn lại

Chọn một dãy gồm \(r\) đối tượng khác nhau từ \(n\) đối tượng phân biệt, với \(0\le r\le n\):

- Vị trí 1 có \(n\) cách.
- Vị trí 2 có \(n-1\) cách.
- Tiếp tục đến vị trí \(r\), có \(n-r+1\) cách.

Số dãy là:

\[
\boxed{n(n-1)\cdots(n-r+1)=\frac{n!}{(n-r)!}.}
\]

Trong công thức, \(n!=1\cdot2\cdots n\), với \(0!=1\). Nếu \(r=0\), có đúng một dãy rỗng, tương ứng tích rỗng bằng \(1\). Nếu \(r>n\), không thể chọn đủ các đối tượng khác nhau và số kết quả bằng \(0\); không dùng biểu thức giai thừa có đối số âm.

Ví dụ, xếp \(3\) tác vụ phân biệt vào \(3\) máy khác nhau trong \(5\) máy, mỗi máy nhận nhiều nhất một tác vụ, có \(5\cdot4\cdot3=60\) phép gán. Nếu một máy được phép nhận nhiều tác vụ, số phép gán sẽ là \(5^3=125\).

### 6.2. Chỉ cấm hai ký hiệu liên tiếp giống nhau

Với bảng chữ cái có \(k\ge2\) ký hiệu và chuỗi dài \(r\ge1\):

- Vị trí đầu có \(k\) lựa chọn.
- Mỗi vị trí tiếp theo có \(k-1\) lựa chọn vì chỉ cần khác vị trí ngay trước.

Số chuỗi là:

\[
\boxed{k(k-1)^{r-1}.}
\]

Ví dụ, với \(8\) ký hiệu và độ dài \(4\), số chuỗi không có hai ký hiệu liên tiếp giống nhau là:

\[
8\cdot7^3=2744.
\]

Trong khi đó:

- Cho phép lặp hoàn toàn: \(8^4=4096\).
- Cấm mọi lần lặp trong toàn chuỗi: \(8\cdot7\cdot6\cdot5=1680\).

Hai điều kiện “khác ký hiệu trước” và “khác mọi ký hiệu đã dùng” tạo ra hai quá trình lựa chọn khác nhau. Chẳng hạn, `ABAB` thỏa điều kiện thứ nhất nhưng không thỏa điều kiện thứ hai.

## 7. Khi số cách tiếp tục khác nhau giữa các nhánh

### 7.1. Không thể lấy một số nhánh tùy ý để nhân

Giả sử có ba màu sản phẩm:

- Đỏ có \(2\) kích thước.
- Xanh có \(3\) kích thước.
- Đen có \(1\) kích thước.

Không thể nói “\(3\) màu, tối đa \(3\) kích thước, nên có \(3\cdot3=9\) sản phẩm” nếu đang cần số lượng chính xác. Tổng số cặp hợp lệ là:

\[
2+3+1=6.
\]

Biểu thức \(3\cdot3=9\) có thể cho một chặn trên trong ví dụ này, nhưng không phải số kết quả thực tế.

### 7.2. Công thức tổng theo lựa chọn đầu

Gọi \(A\) là tập lựa chọn đầu, và \(m(a)\) là số cách tiếp tục sau lựa chọn \(a\). Tổng số cặp hợp lệ là:

\[
\boxed{\sum_{a\in A}m(a).}
\]

Khi \(m(a)=k\) với mọi \(a\), công thức này trở thành \(|A|k\), chính là quy tắc nhân hai bước.

Nếu các nhánh có thể chia thành những nhóm cùng số cách tiếp tục, có thể dùng **tổng của các tích**. Ví dụ, \(4\) loại cấu hình có \(3\) tùy chọn mỗi loại, và \(2\) loại khác có \(5\) tùy chọn mỗi loại, cho:

\[
4\cdot3+2\cdot5=22
\]

kết quả, với điều kiện hai nhóm loại cấu hình tách biệt.

### 7.3. Ví dụ theo chỉ số

Đếm các cặp số nguyên \((i,j)\) với \(0\le i<j<n\). Sau khi chọn \(i\), số lựa chọn cho \(j\) là \(n-i-1\), thay đổi theo \(i\). Vì vậy:

\[
\#\{(i,j):0\le i<j<n\}
=\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}2.
\]

Không dùng \(n\cdot(n-1)\) vì điều kiện \(i<j\) không chỉ cấm \(j=i\); nó còn cấm mọi \(j<i\).

## 8. Mỗi kết quả có được tạo đúng một lần không?

### 8.1. Quy tắc nhân trước hết đếm đường chọn

Giả sử bước 1 chọn một chuỗi trong \(\{\texttt{a},\texttt{ab}\}\), bước 2 chọn một chuỗi trong \(\{\texttt{bc},\texttt{c}\}\), rồi nối chúng lại.

Có \(2\cdot2=4\) cặp lựa chọn:

| Cặp lựa chọn | Chuỗi sau khi nối |
|---|---|
| (`a`, `bc`) | `abc` |
| (`a`, `c`) | `ac` |
| (`ab`, `bc`) | `abbc` |
| (`ab`, `c`) | `abc` |

Có \(4\) đường chọn nhưng chỉ \(3\) chuỗi kết quả phân biệt. Hai đường khác nhau cùng tạo `abc`.

Vì vậy, tích \(2\cdot2\) là số **cặp chuỗi được chọn**, nhưng không phải số **chuỗi ghép phân biệt**. Nếu kết quả được giữ dưới dạng cặp hoặc có dấu phân cách không gây nhập nhằng, mỗi đường có thể phân biệt được; nếu chỉ giữ chuỗi ghép, cần xử lý sự trùng lặp.

### 8.2. Có thứ tự và không có thứ tự

Từ \(4\) người, chọn một cặp có thứ tự gồm hai người khác nhau có \(4\cdot3=12\) cách. Nếu chỉ cần nhóm hai người, thì chọn A rồi B và chọn B rồi A biểu diễn cùng nhóm.

Mỗi nhóm có đúng \(2\) thứ tự, nên số nhóm là \(12/2=6\). Phép chia hợp lệ vì mọi kết quả bị đếm cùng một số lần. Không thể tự chia cho số bước hoặc số vị trí nếu chưa chứng minh số lần đếm lặp là cố định.

### 8.3. Kiểm tra tính một-một và tính đầy đủ

Để một quá trình lựa chọn đếm đúng tập kết quả mong muốn, cần kiểm tra hai điều:

- Hai chuỗi lựa chọn khác nhau không tạo cùng một kết quả.
- Mọi kết quả hợp lệ đều có thể được tạo bằng quá trình đó.

Điều thứ nhất tránh đếm trùng; điều thứ hai tránh bỏ sót. Chúng là lý do toán học để biến số đường trong cây thành số đối tượng của bài toán.

## 9. Ứng dụng trong phân tích chương trình và cấu hình

### 9.1. Các vòng lặp có số lần chạy cố định theo tầng

Giả sử \(a,b\) là các số nguyên không âm:

```java
for (int i = 0; i < a; i++) {
    for (int j = 0; j < b; j++) {
        process(i, j);
    }
}
```

Mỗi \(i\) có đúng \(b\) giá trị của \(j\), nên `process` được gọi chính xác \(ab\) lần. Nếu thân xử lý có chi phí hằng trong mô hình đang xét, lượng công việc thân vòng lặp tỉ lệ với \(ab\).

Nếu cận vòng trong là `j < i`, số lần chạy phụ thuộc \(i\), và phải cộng theo các giá trị \(i\). Không thể chỉ thấy hai vòng lặp rồi mặc định số lần thân được thực hiện là bình phương của một kích thước nào đó.

### 9.2. Không gian kiểm thử tổ hợp

Một tính năng có \(3\) chế độ người dùng, \(4\) loại đầu vào và \(2\) lựa chọn bật/tắt. Nếu mọi bộ ba đều hợp lệ, số cấu hình kiểm thử đầy đủ là:

\[
3\cdot4\cdot2=24.
\]

Nếu thêm một tùy chọn có \(5\) giá trị độc lập về tính hợp lệ với các tùy chọn trước, số cấu hình tăng thành \(120\). Quy tắc nhân giải thích vì sao số cấu hình có thể tăng nhanh khi thêm nhiều chiều lựa chọn.

Nếu có các tổ hợp không hợp lệ, như một loại đầu vào không được hỗ trợ ở một chế độ, cần loại trừ đúng các trường hợp đó hoặc chia theo nhánh. Tích kích thước các tập tùy chọn lúc này đếm một không gian rộng hơn tập cấu hình thực tế.

### 9.3. Đếm số lượng khác với liệt kê mọi kết quả

Tính \(k^r\) cho biết số chuỗi, nhưng không tạo ra từng chuỗi. Nếu phải xuất tất cả các chuỗi độ dài \(r\), số ký hiệu cần xuất là \(rk^r\), khi \(k,r\) là các số nguyên dương.

Một biểu thức đếm ngắn gọn có thể mô tả một tập rất lớn. Vì vậy, biết số lượng kết quả không đồng nghĩa việc liệt kê toàn bộ chúng là khả thi trong tài nguyên đang có.

Khi tính các tích lớn trong chương trình, cũng cần chọn kiểu số đủ lớn. Số lượng tổ hợp có thể vượt giới hạn của kiểu số nguyên cố định trước khi số lượng bước lựa chọn trở nên lớn.

## 10. Các trường hợp biên

### Một bước không có lựa chọn

Nếu mọi nhánh đều đến một bước có \(0\) cách tiếp tục, không có kết quả hoàn chỉnh; tích chứa thừa số \(0\) cho kết quả \(0\).

Nếu chỉ **một số** nhánh bế tắc còn các nhánh khác vẫn tiếp tục, không thể gắn thừa số \(0\) cho toàn bộ tầng. Phải đếm theo các nhánh hợp lệ.

### Không có bước nào

Có đúng một chuỗi lựa chọn rỗng. Quy ước tích rỗng bằng \(1\) làm công thức nhất quán. Ví dụ, có đúng một phép gán từ tập tác vụ rỗng vào một tập máy: phép gán không gán gì cả.

### Số bước hoặc điều kiện phụ thuộc lựa chọn trước

Nếu một nhánh kết thúc sau \(2\) bước còn nhánh khác cần \(3\) bước, không nên ép tất cả thành một tích cùng số tầng mà không định nghĩa thêm. Có thể chia theo loại nhánh, dùng cây lựa chọn hoặc xây dựng một quan hệ đếm phù hợp.

### Những kết quả giống nhau về biểu diễn

Nếu các đối tượng đầu vào không được xem là phân biệt, hoặc thứ tự cuối cùng bị bỏ đi, đường chọn có thể đếm nhiều lần cùng đối tượng. Cần xác định quan hệ “hai kết quả được coi là giống nhau” trước khi lập phép đếm.

## 11. Quy trình áp dụng quy tắc nhân

1. **Nói rõ đối tượng cần đếm.** Là chuỗi, số nguyên, bộ có thứ tự, nhóm hay cấu hình?
2. **Chia việc tạo đối tượng thành các bước.** Mỗi kết quả hợp lệ phải được tạo bởi ít nhất một chuỗi bước.
3. **Đếm số cách ở từng bước theo lịch sử đã chọn.** Không bỏ qua điều kiện không lặp, cấm vị trí đầu hoặc giới hạn tương thích.
4. **Kiểm tra số nhánh có đều tại mỗi tầng không.** Nếu đều, dùng tích; nếu không, chia trường hợp hoặc cộng theo nhánh.
5. **Kiểm tra đếm trùng.** Mỗi kết quả có tương ứng đúng một đường chọn không?
6. **Kiểm tra các trường hợp biên.** Tập rỗng, thiếu đối tượng, bước không có lựa chọn và số bước bằng \(0\).

Có thể thử một trường hợp nhỏ và liệt kê các kết quả để phát hiện sai mô hình. Việc liệt kê hữu hạn này hỗ trợ kiểm tra, còn lập luận về các bước và tính một-một mới giải thích công thức tổng quát.

## 12. Bài tập tự kiểm tra có lời giải

### Bài 1: Các bước có số lựa chọn cố định

Một bộ cấu hình gồm \(3\) hệ điều hành, \(2\) kiểu lưu trữ và \(4\) mức tài nguyên. Mọi tổ hợp đều hợp lệ. Có bao nhiêu bộ cấu hình?

**Lời giải:** \(3\cdot2\cdot4=24\). Mỗi bộ gồm ba thành phần được phân biệt theo vai trò, nên một bộ tương ứng đúng một chuỗi lựa chọn.

### Bài 2: Không lặp theo vị trí

Có bao nhiêu chuỗi dài \(3\) từ \(6\) ký hiệu phân biệt nếu không ký hiệu nào lặp lại?

**Lời giải:** \(6\cdot5\cdot4=120\). Vị trí thứ hai loại ký hiệu đã chọn, vị trí thứ ba loại cả hai ký hiệu trước.

### Bài 3: Điều kiện ở chữ số đầu

Có bao nhiêu số nguyên dương có đúng \(4\) chữ số thập phân và chữ số cuối là số chẵn? Cho phép lặp chữ số.

**Lời giải:** Chữ số đầu có \(9\) cách, hai chữ số giữa có \(10\) cách mỗi vị trí, chữ số cuối có \(5\) cách là \(0,2,4,6,8\). Tổng là \(9\cdot10\cdot10\cdot5=4500\).

### Bài 4: Phụ thuộc nhưng vẫn nhân được

Từ \(7\) người, phân công trưởng nhóm và thư ký, không để một người giữ cả hai vai trò. Số cách là bao nhiêu?

**Lời giải:** \(7\cdot6=42\). Người được phép chọn làm thư ký phụ thuộc trưởng nhóm, nhưng số người được phép luôn bằng \(6\).

### Bài 5: Số nhánh không đều

Có \(2\) loại báo cáo hỗ trợ \(3\) định dạng mỗi loại và \(1\) loại báo cáo chỉ hỗ trợ \(1\) định dạng. Có bao nhiêu cặp loại báo cáo-định dạng?

**Lời giải:** \(2\cdot3+1\cdot1=7\). Không phải \(3\cdot3\), vì loại cuối không có đủ \(3\) định dạng.

### Bài 6: Cấm lặp cục bộ

Một chuỗi dài \(5\) trên bảng chữ cái có \(3\) ký hiệu không được có hai ký hiệu liên tiếp giống nhau. Có bao nhiêu chuỗi?

**Lời giải:** \(3\cdot2^4=48\). Sau mỗi ký hiệu, chỉ cấm ký hiệu ngay trước, không cấm mọi ký hiệu đã xuất hiện.

### Bài 7: Đếm đường chọn hay đối tượng?

Chọn hai người khác nhau từ \(5\) người, nhưng kết quả cuối là một nhóm không có vai trò. Vì sao \(5\cdot4\) đếm thừa?

**Lời giải:** Mỗi nhóm \(\{A,B\}\) được tạo bởi hai thứ tự A rồi B và B rồi A. Có \(20\) cặp có thứ tự, nhưng chỉ \(20/2=10\) nhóm.

### Bài 8: Không có tác vụ

Có bao nhiêu phép gán \(0\) tác vụ phân biệt vào \(4\) máy, nếu mỗi tác vụ phải được gán cho một máy?

**Lời giải:** Có đúng \(1\) phép gán rỗng, phù hợp \(4^0=1\). Không có yêu cầu nào cần thực hiện, nhưng kết quả rỗng vẫn là một kết quả hợp lệ duy nhất.

## 13. Các điểm cần nắm chắc

Quy tắc nhân đếm các kết quả được xây dựng qua nhiều bước khi biết đúng số cách tiếp tục sau mỗi phần lựa chọn. Các tập lựa chọn có thể phụ thuộc những gì đã chọn; điều cốt yếu là số nhánh và điều kiện hợp lệ được tính đúng.

Một tích đếm trước hết là số chuỗi lựa chọn hoàn chỉnh. Để dùng nó làm số đối tượng mong muốn, phải bảo đảm không bỏ sót và không tạo cùng một đối tượng qua nhiều đường. Khi số nhánh thay đổi, cần kết hợp phép nhân trong từng trường hợp với phép cộng giữa các trường hợp tách biệt.