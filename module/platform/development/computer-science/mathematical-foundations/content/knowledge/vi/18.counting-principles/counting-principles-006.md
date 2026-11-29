# Lựa chọn có lặp và không lặp

## 1. Hai câu hỏi cần trả lời trước khi đếm

Giả sử có \(4\) ký hiệu A, B, C, D và cần chọn \(3\) lần. Số kết quả không được quyết định chỉ bởi hai con số \(4\) và \(3\). Ta còn phải biết:

1. **Có được dùng cùng một ký hiệu nhiều lần không?**
2. **Thứ tự các lần chọn có tạo ra kết quả khác nhau không?**

Nếu cho phép lặp và giữ thứ tự, `AAB` là một kết quả hợp lệ và khác `ABA`. Nếu không cho phép lặp, cả hai bị loại. Nếu bỏ thứ tự nhưng cho phép lặp, `AAB` và `ABA` biểu diễn cùng một kết quả: hai A và một B.

Hai câu hỏi này tạo ra bốn mô hình đếm cơ bản. Chúng xuất hiện khi tạo chuỗi, chọn nhóm, phân vai, gán tác vụ và phân phối số lượng trong khoa học máy tính. Để chọn đúng công thức, cần xác định chính xác ý nghĩa của “một kết quả”.

Trong bài, \(n\) là số đối tượng hoặc loại đối tượng ban đầu và \(r\) là số lần chọn hay tổng số đơn vị cần chọn. Trừ các trường hợp biên được nêu riêng, ta xét \(n\ge1\), \(r\ge0\) là các số nguyên.

## 2. Có lặp và không lặp nghĩa là gì?

### 2.1. Không lặp

Không lặp nghĩa là một đối tượng hoặc loại đã được chọn không được dùng lại trong cùng kết quả. Với ký hiệu, mỗi ký hiệu xuất hiện nhiều nhất một lần.

Ví dụ, chọn trưởng nhóm và thư ký từ \(n\) người, không cho một người giữ cả hai vai trò, là lựa chọn không lặp theo danh tính người. Chọn \(r\) phần tử của một tập hợp cũng không lặp, vì tập hợp không ghi một phần tử nhiều lần.

Nếu mỗi đối tượng chỉ được dùng một lần, không thể chọn \(r>n\) đối tượng. Khi đó, số kết quả bằng \(0\).

### 2.2. Có lặp

Có lặp nghĩa là một đối tượng hoặc một loại có thể được chọn lại. Ví dụ, trong chuỗi chữ số, chữ số \(7\) có thể xuất hiện ở nhiều vị trí. Khi chọn nhiều đơn vị cùng một loại hàng với nguồn cung không giới hạn, một loại cũng có thể được lấy nhiều lần.

“Có lặp” là **cho phép** lặp, không phải **bắt buộc** có một phần tử lặp. Chuỗi `ABC` vẫn thuộc không gian chuỗi độ dài \(3\) có cho phép lặp trên bảng chữ cái chứa A, B, C.

### 2.3. Chọn lại cùng đối tượng và chọn cùng giá trị

Giả sử có ba thẻ vật lý: hai thẻ mang chữ A và một thẻ mang chữ B. Nếu các thẻ được phân biệt theo danh tính, việc chọn hai thẻ A khác nhau là chọn hai đối tượng khác nhau, dù giá trị hiển thị trùng nhau.

Nếu kết quả chỉ ghi chữ trên thẻ, hai lựa chọn vật lý có thể tạo cùng kết quả quan sát. Vì vậy, phải nói rõ đang đếm danh tính đối tượng, loại, giá trị hay bản ghi hiển thị.

Một câu như “chọn không hoàn lại” mô tả việc lấy các đối tượng vật lý. Nó không tự bảo đảm các **giá trị** thu được đều khác nhau nếu ban đầu đã có nhiều đối tượng cùng giá trị.

## 3. Thứ tự có quan trọng không?

### 3.1. Giữ thứ tự: kết quả là một bộ hoặc chuỗi

Khi giữ thứ tự, vị trí hoặc vai trò của từng lựa chọn là một phần của kết quả:

\[
(A,B,C)\ne(B,A,C).
\]

Ví dụ:

- Một mã dài \(r\) có các vị trí phân biệt.
- Phân công trưởng nhóm và thư ký có các vai trò phân biệt.
- Gán máy cho các tác vụ đã được đặt tên giữ lại danh tính từng tác vụ.

Quá trình chọn có thể được thực hiện lần lượt hoặc đồng thời; điều quyết định là kết quả có phân biệt vị trí hay không, không phải thao tác thực tế diễn ra theo thứ tự thời gian nào.

### 3.2. Không giữ thứ tự: kết quả là tập hoặc đa tập

Nếu không lặp và không giữ thứ tự, kết quả là một tập con. Nhóm \(\{A,B,C\}\) không thay đổi khi đổi cách liệt kê các thành viên.

Nếu có lặp và không giữ thứ tự, kết quả cần ghi **số lần xuất hiện** của mỗi loại. Cấu trúc này gọi là **đa tập**. Ví dụ, đa tập có hai A và một B khác đa tập có một A và hai B, nhưng không phân biệt `AAB`, `ABA`, `BAA`.

Một tập hợp thông thường không thể biểu diễn đầy đủ đa tập: \(\{A,A,B\}\) theo nghĩa tập hợp chỉ là \(\{A,B\}\), làm mất thông tin “hai A”. Có thể biểu diễn đa tập bằng bảng số lượng như \((x_A,x_B,x_C,\ldots)\).

## 4. Bảng bốn trường hợp cơ bản

Giả sử các \(n\) đối tượng hoặc loại đều phân biệt, không có điều kiện phụ khác và nguồn cung đủ theo quy định cho phép lặp:

| Thứ tự | Lặp | Kiểu kết quả | Số kết quả |
|---|---|---|---|
| Có phân biệt | Cho phép | Chuỗi độ dài \(r\) | \(n^r\) |
| Có phân biệt | Không cho phép | Chuỗi gồm \(r\) đối tượng khác nhau | \(n(n-1)\cdots(n-r+1)=n!/(n-r)!\), nếu \(r\le n\) |
| Không phân biệt | Không cho phép | Tập con có \(r\) phần tử | \(\binom nr\), nếu \(r\le n\) |
| Không phân biệt | Cho phép | Đa tập có tổng \(r\) đơn vị | \(\binom{n+r-1}{r}\) |

Ở đây:

\[
\binom nr=\frac{n!}{r!(n-r)!}\quad(0\le r\le n),
\]

với \(0!=1\). Hai trường hợp không lặp có số kết quả bằng \(0\) khi \(r>n\). Khi \(r=0\), mỗi mô hình có đúng một kết quả rỗng.

Bảng chỉ có ích sau khi các giả thiết được xác định. Điều kiện như cấm ký hiệu đầu là \(0\), yêu cầu các vị trí kề nhau khác nhau hoặc giới hạn tồn kho có thể làm thay đổi công thức.

## 5. Giữ thứ tự và cho phép lặp

Mỗi vị trí có \(n\) lựa chọn, không giảm sau các lần chọn trước. Theo quy tắc nhân:

\[
\boxed{n^r.}
\]

Với \(n=4\), \(r=3\), có \(4^3=64\) chuỗi. Chúng bao gồm cả `AAA`, `AAB` và `ABC`.

### 5.1. Ví dụ gán tác vụ

Có \(3\) tác vụ phân biệt và \(5\) máy phân biệt. Mỗi tác vụ được gán cho một máy; một máy có thể nhận nhiều tác vụ. Số phép gán là:

\[
5^3=125.
\]

Các vị trí lựa chọn được xác định bởi danh tính tác vụ. Gán tác vụ 1 cho máy A và tác vụ 2 cho máy B khác với phép gán đổi hai máy đó, dù số tác vụ trên mỗi máy có thể giống nhau.

### 5.2. Có lặp không nhất thiết nghĩa là hoàn lại vật lý

Khi tạo một chuỗi, ta không lấy ký hiệu ra khỏi một hộp rồi trả lại. Mỗi vị trí chỉ có quyền dùng lại cùng giá trị. Tương tự, gán nhiều tác vụ cho cùng máy là lặp giá trị máy trong các lựa chọn, không phải tạo thêm bản sao của máy.

## 6. Giữ thứ tự và không cho phép lặp

Sau mỗi lần chọn, có một đối tượng bị loại khỏi các lựa chọn còn lại. Với \(r\le n\):

\[
\boxed{n(n-1)\cdots(n-r+1)=\frac{n!}{(n-r)!}.}
\]

Với \(n=4\), \(r=3\), số chuỗi là \(4\cdot3\cdot2=24\).

### 6.1. Ví dụ phân vai

Từ \(6\) người, chọn ba người khác nhau cho ba vai trò trưởng nhóm, thư ký và kiểm tra viên. Có:

\[
6\cdot5\cdot4=120
\]

phép phân vai. Không dùng \(\binom63\) vì cùng ba người nhưng đổi vai trò tạo ra kết quả khác nhau.

### 6.2. Trường hợp chọn hết

Nếu \(r=n\), công thức trở thành \(n!\), số cách sắp xếp toàn bộ \(n\) đối tượng phân biệt.

Nếu \(r=0\), không có bước chọn nào, nên có đúng một chuỗi rỗng. Công thức giai thừa cho \(n!/n!=1\), nhất quán với cách diễn giải này.

## 7. Không giữ thứ tự và không cho phép lặp

Trước hết, đếm các chuỗi gồm \(r\) đối tượng khác nhau: có \(n!/(n-r)!\) chuỗi. Mỗi tập con gồm \(r\) đối tượng xuất hiện trong đúng \(r!\) thứ tự. Vì số lần đếm lặp giống nhau với mọi tập con, ta chia cho \(r!\):

\[
\boxed{\binom nr=\frac{n!}{r!(n-r)!}.}
\]

Với \(n=4\), \(r=3\), có \(\binom43=4\) nhóm: ABC, ABD, ACD và BCD, nếu dùng cách ghi theo thứ tự chữ cái làm đại diện duy nhất cho mỗi tập.

### Ví dụ chọn nhóm kiểm tra

Từ \(6\) người, chọn một nhóm \(3\) người không có vai trò riêng. Có:

\[
\binom63=\frac{6\cdot5\cdot4}{3\cdot2\cdot1}=20
\]

nhóm. Đây là cùng nguồn \(6\) người và cùng số lượng \(3\) như ví dụ phân vai, nhưng đối tượng cuối cùng khác nên phép đếm khác.

Việc “bỏ thứ tự” phải dựa trên ý nghĩa của kết quả, không phải một mẹo chia cho giai thừa áp dụng trong mọi bài toán.

## 8. Không giữ thứ tự và cho phép lặp

### 8.1. Chuyển sang số lượng từng loại

Có \(n\) loại, cần chọn tổng cộng \(r\) đơn vị, nguồn cung mỗi loại đủ nhiều. Gọi \(x_i\) là số đơn vị loại \(i\). Mỗi kết quả tương ứng đúng một bộ số nguyên không âm thỏa:

\[
\boxed{x_1+x_2+\cdots+x_n=r,\qquad x_i\ge0.}
\]

Không có thứ tự lấy hàng hoặc vị trí nào được giữ lại. Ta chỉ quan tâm có bao nhiêu đơn vị của từng loại.

### 8.2. Mô hình sao và vạch

Biểu diễn \(r\) đơn vị bằng \(r\) dấu sao và chia chúng thành \(n\) nhóm bằng \(n-1\) vạch ngăn. Ví dụ, với \(n=3\), \(r=4\):

```text
**||**
```

biểu diễn \((x_1,x_2,x_3)=(2,0,2)\). Vạch ở sát nhau biểu thị một loại có số lượng bằng \(0\). Vạch cũng có thể nằm ở đầu hoặc cuối để biểu thị nhóm đầu hoặc cuối rỗng.

Mỗi bộ số lượng tương ứng đúng một chuỗi gồm \(r\) dấu sao và \(n-1\) vạch. Chọn vị trí cho \(r\) dấu sao trong tổng \(r+n-1\) vị trí cho:

\[
\boxed{\binom{n+r-1}{r}=\binom{n+r-1}{n-1}.}
\]

Đây là công thức **tổ hợp có lặp** trong điều kiện số lượng mỗi loại không bị chặn trên.

### 8.3. Ví dụ

Có \(3\) loại tác vụ A, B, C. Cần mô tả một lô gồm \(4\) tác vụ chỉ bằng số lượng từng loại, không phân biệt danh tính các tác vụ cùng loại và không ghi thứ tự. Số cấu hình số lượng là:

\[
\binom{3+4-1}{4}=\binom64=15.
\]

Cấu hình \((2,0,2)\) là một trong số đó. Nếu các tác vụ được gắn nhãn riêng hoặc có thứ tự thực hiện, không gian kết quả sẽ khác.

### 8.4. Trường hợp chỉ có một loại

Nếu \(n=1\), với mọi \(r\ge0\), chỉ có một cách chọn: lấy đúng \(r\) đơn vị của loại đó. Công thức cho \(\binom rr=1\), đúng với diễn giải.

## 9. Vì sao có lặp rồi bỏ thứ tự không thể cứ chia cho r!?

Xét hai ký hiệu A, B và hai lần chọn có giữ thứ tự, cho phép lặp. Có bốn chuỗi:

\[
\texttt{AA},\quad\texttt{AB},\quad\texttt{BA},\quad\texttt{BB}.
\]

Khi bỏ thứ tự, ta có ba đa tập:

- Hai A: chỉ có một chuỗi đại diện `AA`.
- Một A và một B: có hai chuỗi `AB`, `BA`.
- Hai B: chỉ có một chuỗi đại diện `BB`.

Mỗi kết quả không bị đếm cùng số lần. Vì vậy, \(2^2/2!=2\) không phải đáp án. Công thức đúng là:

\[
\binom{2+2-1}{2}=3.
\]

Tổng quát, một đa tập có số lượng \(x_1,\ldots,x_n\), tổng bằng \(r\), tạo được:

\[
\frac{r!}{x_1!x_2!\cdots x_n!}
\]

chuỗi phân biệt. Số lượng này thay đổi theo phân bố lặp. Ví dụ, đa tập AAB có \(3\) thứ tự phân biệt, còn AAA chỉ có \(1\).

Phép chia để loại đếm trùng chỉ hợp lệ khi biết đúng số lần mỗi đối tượng bị đếm. Đối với tổ hợp có lặp, biểu diễn bằng số lượng và sao-vạch tránh được vấn đề số lần đếm trùng không đồng đều.

## 10. Cùng một ví dụ, bốn đáp án khác nhau

Với \(4\) ký hiệu A, B, C, D và chọn \(3\) đơn vị:

| Mô hình | Ví dụ về sự phân biệt | Số kết quả |
|---|---|---:|
| Giữ thứ tự, có lặp | `AAB` khác `ABA`; `AAA` hợp lệ | \(4^3=64\) |
| Giữ thứ tự, không lặp | `ABC` khác `BAC`; `AAB` bị loại | \(4\cdot3\cdot2=24\) |
| Bỏ thứ tự, không lặp | ABC và BAC là cùng một tập | \(\binom43=4\) |
| Bỏ thứ tự, có lặp | AAB, ABA, BAA là cùng một đa tập | \(\binom63=20\) |

Bảng này cho thấy “có \(4\) lựa chọn, chọn \(3\) lần” chưa phải một đề bài đếm đầy đủ. Chỉ sau khi xác định lặp và thứ tự, công thức mới được quyết định.

## 11. Điều kiện phụ làm thay đổi mô hình

### 11.1. Có lặp nhưng tồn kho hữu hạn

Giả sử có hai loại A, B, với tối đa \(1\) đơn vị A và \(2\) đơn vị B. Cần chọn tổng \(2\) đơn vị, bỏ thứ tự. Các kết quả là:

\[
\text{AB},\qquad\text{BB}.
\]

Có \(2\) kết quả. Công thức tổ hợp có lặp không giới hạn cho \(\binom32=3\) đã đếm thêm AA, một kết quả không có đủ tồn kho.

Mô hình đúng là:

\[
x_A+x_B=2,
\qquad0\le x_A\le1,
\qquad0\le x_B\le2.
\]

Với số loại nhỏ, có thể chia theo số lượng từng loại. Với bài toán lớn hơn, cần những phương pháp đếm có ràng buộc. Không dùng công thức nguồn cung không giới hạn khi giới hạn có thể ảnh hưởng đáp án.

### 11.2. Mỗi loại phải xuất hiện ít nhất một lần

Nếu chọn \(r\) đơn vị từ \(n\) loại, bỏ thứ tự và yêu cầu \(x_i\ge1\), đặt:

\[
y_i=x_i-1\ge0.
\]

Khi đó:

\[
y_1+\cdots+y_n=r-n.
\]

Nếu \(r\ge n\), số kết quả là:

\[
\binom{r-1}{n-1}.
\]

Nếu \(r<n\), không thể có đủ một đơn vị cho mỗi loại, nên số kết quả bằng \(0\). Đây là một ví dụ chuyển điều kiện mới về mô hình tổ hợp có lặp cơ bản.

### 11.3. Cho phép lặp không có nghĩa vị trí nào cũng tùy ý

Một mã chữ số có thể cho phép lặp nhưng cấm chữ số đầu là \(0\). Một chuỗi có thể cho phép ký hiệu xuất hiện lại nhưng cấm hai ký hiệu kề nhau giống nhau. Trong những trường hợp đó, số cách chọn theo vị trí có thể là \(9\cdot10^{r-1}\) hoặc \(n(n-1)^{r-1}\) thay vì \(n^r\), với miền tham số phù hợp.

Cần đọc toàn bộ ràng buộc, không dừng lại ngay khi thấy từ “có lặp”.

## 12. Cho phép lặp và yêu cầu có lặp là hai câu hỏi khác nhau

Với chuỗi độ dài \(r\) trên \(n\) ký hiệu, tổng số chuỗi cho phép lặp là \(n^r\). Nếu \(r\le n\), số chuỗi không có ký hiệu nào lặp là \(n!/(n-r)!\).

Vì vậy, số chuỗi **có ít nhất một ký hiệu lặp** là:

\[
\boxed{n^r-\frac{n!}{(n-r)!}\quad(0\le r\le n).}
\]

Đây là phép đếm phần bù: lấy mọi chuỗi trừ các chuỗi có toàn bộ ký hiệu khác nhau. Nếu \(r>n\), mọi chuỗi đều phải có lặp nên số lượng là \(n^r\).

Ví dụ, với \(n=4\), \(r=3\), số chuỗi có lặp là \(64-24=40\). Có thể kiểm tra bằng cách chia thành hai loại:

- Cả ba ký hiệu giống nhau: \(4\) chuỗi.
- Đúng hai vị trí giống nhau: chọn ký hiệu lặp \(4\) cách, ký hiệu còn lại \(3\) cách, vị trí của ký hiệu còn lại \(3\) cách, cho \(36\) chuỗi.

Tổng là \(4+36=40\), khớp kết quả từ phần bù.

## 13. Một lưu ý khi chuyển từ đếm sang xác suất

Nếu chọn ngẫu nhiên hai lần độc lập, mỗi lần chọn đều A hoặc B với xác suất bằng nhau, bốn chuỗi AA, AB, BA, BB có xác suất bằng nhau. Nhưng ba đa tập sau khi bỏ thứ tự không có xác suất bằng nhau:

\[
P(\text{hai A})=\frac14,
\quad P(\text{một A, một B})=\frac12,
\quad P(\text{hai B})=\frac14.
\]

Có ba kết quả không thứ tự không có nghĩa mỗi kết quả có xác suất \(1/3\). Cơ chế chọn ngẫu nhiên và cách gộp các chuỗi quyết định phân bố xác suất.

Đối với bài toán chỉ yêu cầu số lượng, ta chưa cần giả định các kết quả được chọn đều. Khi có yêu cầu xác suất, cần bổ sung mô hình ngẫu nhiên rõ ràng.

## 14. Các trường hợp biên và cách kiểm tra

- **Chọn \(0\) đơn vị:** có đúng một kết quả rỗng trong cả bốn mô hình, khi nguồn ban đầu có ý nghĩa.
- **Không có loại nào, nhưng cần chọn ít nhất một đơn vị:** không có kết quả.
- **Không có loại nào và chọn \(0\) đơn vị:** có một kết quả rỗng; nên xử lý trực tiếp thay vì áp dụng công thức tổ hợp có lặp với tham số không hợp lệ.
- **Không lặp nhưng \(r>n\):** không có kết quả.
- **Có lặp và \(r>n\):** vẫn có thể chọn nếu nguồn cung các loại đủ; đó là sự khác biệt quan trọng với không lặp.
- **Nguồn cung từng loại bằng \(1\):** mô hình có giới hạn trở thành không lặp theo loại.

Khi kiểm tra một công thức, hãy thử \(r=0\), \(r=1\), \(r=n\) và \(r>n\). Đồng thời liệt kê một ví dụ nhỏ như \(n=2,r=2\) để xem công thức có đang đếm chuỗi, tập hay đa tập.

## 15. Quy trình chọn mô hình

1. **Xác định đơn vị được chọn.** Là người, ký hiệu, loại hàng, đối tượng có danh tính hay các bản sao không phân biệt?
2. **Xác định kết quả cuối cùng.** Có giữ vị trí, vai trò hoặc danh tính của nơi nhận không?
3. **Làm rõ ý nghĩa lặp.** Cùng đối tượng được dùng lại, cùng giá trị được xuất hiện lại, hay mỗi loại có tồn kho hữu hạn?
4. **Kiểm tra điều kiện phụ.** Có bắt buộc xuất hiện, cấm vị trí, giới hạn số lần hoặc ràng buộc giữa các lần chọn không?
5. **Chọn công thức hoặc lập quá trình đếm.** Chỉ dùng bảng bốn trường hợp khi các giả thiết khớp hoàn toàn.
6. **Kiểm tra đếm trùng và trường hợp biên.** Nếu bỏ thứ tự bằng phép chia, phải chứng minh mỗi kết quả đã bị đếm đúng cùng số lần.

Trong ứng dụng, bước khó thường là mô hình hóa đúng đối tượng, không phải tính giá trị giai thừa hay lũy thừa. Những công thức giống nhau về dữ liệu đầu vào vẫn có thể trả lời các câu hỏi khác nhau.

## 16. Bài tập tự kiểm tra có lời giải

### Bài 1: Mã có lặp

Một mã gồm \(4\) ký hiệu lấy từ \(5\) ký hiệu phân biệt, cho phép lặp và giữ thứ tự. Có bao nhiêu mã?

**Lời giải:** \(5^4=625\).

### Bài 2: Phân vai không lặp

Từ \(5\) người, chọn trưởng nhóm và thư ký, không để một người giữ hai vai trò. Có bao nhiêu phép phân công?

**Lời giải:** \(5\cdot4=20\), vì vai trò khác nhau và không lặp người.

### Bài 3: Chọn nhóm

Từ \(5\) người, chọn một nhóm \(2\) người không có vai trò. Có bao nhiêu nhóm?

**Lời giải:** \(\binom52=10\). Mỗi nhóm xuất hiện trong đúng \(2!\) thứ tự nếu đếm như bài 2, nên có thể chia \(20\) cho \(2\).

### Bài 4: Chọn số lượng theo loại

Có \(4\) loại dữ liệu mẫu, cần chọn tổng \(3\) đơn vị, không phân biệt thứ tự và nguồn cung đủ nhiều. Có bao nhiêu bộ số lượng?

**Lời giải:** Số nghiệm không âm của \(x_1+x_2+x_3+x_4=3\) là \(\binom63=20\).

### Bài 5: Mỗi loại xuất hiện

Có \(3\) loại, chọn tổng \(7\) đơn vị không thứ tự, mỗi loại ít nhất \(1\) đơn vị. Có bao nhiêu kết quả nếu không giới hạn nguồn cung?

**Lời giải:** Cấp trước mỗi loại \(1\) đơn vị, còn \(4\) đơn vị tự do. Số kết quả là \(\binom{4+3-1}{3-1}=\binom62=15\).

### Bài 6: Nguồn cung hữu hạn

Có tối đa \(1\) đơn vị A và \(2\) đơn vị B, chọn \(2\) đơn vị nhưng lần này giữ thứ tự. Có bao nhiêu kết quả?

**Lời giải:** Các chuỗi hợp lệ là AB, BA và BB, tổng \(3\). Chuỗi AA bị loại vì thiếu A. Không dùng \(2^2=4\).

### Bài 7: Yêu cầu có lặp

Có bao nhiêu chuỗi dài \(3\) trên \(5\) ký hiệu có ít nhất một ký hiệu lặp?

**Lời giải:** Tổng số chuỗi là \(5^3=125\); số chuỗi không lặp là \(5\cdot4\cdot3=60\). Đáp án là \(125-60=65\).

### Bài 8: Cùng số lượng nhưng khác đối tượng

Ba tác vụ phân biệt được gán cho hai máy phân biệt, mỗi máy có thể nhận nhiều tác vụ. Nếu chỉ ghi số tác vụ trên từng máy, có bao nhiêu kết quả? Nếu ghi rõ từng tác vụ được gán đi đâu, có bao nhiêu kết quả?

**Lời giải:** Chỉ ghi số lượng cho \(x_1+x_2=3\), có \(4\) kết quả: \((0,3),(1,2),(2,1),(3,0)\). Giữ danh tính tác vụ cho \(2^3=8\) phép gán. Việc bỏ thông tin danh tính đã thay đổi tập đối tượng được đếm.

## 17. Các điểm cần nắm chắc

Cho phép lặp quyết định một giá trị hoặc loại có thể xuất hiện nhiều lần hay không; giữ thứ tự quyết định vị trí và vai trò có được phân biệt hay không. Hai yếu tố này tạo ra bốn mô hình: chuỗi có lặp, chuỗi không lặp, tập con và đa tập.

Công thức chỉ đúng khi phù hợp với đối tượng và ràng buộc của bài toán. Đặc biệt, tổ hợp có lặp cần nguồn cung đủ và không giữ thứ tự; không thể lấy số chuỗi có lặp rồi chia đồng loạt cho \(r!\). Biểu diễn kết quả bằng vị trí hoặc bằng số lượng từng loại là cách rõ ràng để chọn mô hình đúng.