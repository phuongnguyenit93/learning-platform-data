# Đặc tả phép biến đổi dữ liệu bằng hàm

Đặc tả một phép biến đổi dữ liệu bằng hàm nghĩa là xác định chính xác đầu vào được chấp nhận, đầu ra được phép và quy tắc nối hai phía. Một đặc tả tốt còn cho biết các trường hợp không hợp lệ được xử lý thế nào, thông tin nào được giữ và những tính chất nào cài đặt phải bảo đảm.

Ví dụ, “chuẩn hóa mã hàng” chưa đủ rõ nếu chưa nói ký tự nào bị bỏ, chữ nào được đổi, mã rỗng có hợp lệ không và hai mã khác nhau có thể trở thành cùng một kết quả hay không.

Bài học thuộc chương **Hàm số**, dùng miền, đối miền, tập ảnh và hợp thành để mô tả phép xử lý dữ liệu theo cách có thể kiểm tra và chứng minh.

## 1. Các thành phần của một đặc tả hàm

Một khai báo cơ bản là:

\[
F:A\rightarrow B.
\]

Cần làm rõ:

- **Miền \(A\):** loại dữ liệu và những điều kiện mà đầu vào phải thỏa.
- **Đối miền \(B\):** cấu trúc kết quả, gồm cả kết quả lỗi nếu được mô hình hóa.
- **Quy tắc gán:** mỗi đầu vào nhận giá trị nào.
- **Tính chất cần giữ:** các quan hệ giữa đầu vào và đầu ra.
- **Giả thiết mô hình:** dữ liệu tham chiếu, tham số cấu hình, thời điểm hoặc trạng thái liên quan.

Hàm toàn phần trên \(A\) phải có đúng một đầu ra trong \(B\) cho mọi \(a\in A\). Nếu một trường hợp của \(A\) chưa có kết quả được chỉ định, đặc tả chưa xác định một hàm toàn phần trên miền đó.

Một bảng kiểu dữ liệu mới mô tả được các hình dạng có thể biểu diễn; các điều kiện nghiệp vụ thường còn cần được viết riêng.

## 2. Miền dữ liệu có thể là tập các bản ghi

Giả sử một dòng hàng đầu vào có hai trường:

```text
(codeRaw, quantity)
```

Ta mô hình hóa:

\[
Raw=Strings\times\mathbb Z.
\]

Mỗi đầu vào \(x=(s,q)\) là một bộ có thứ tự, với \(s\) là chuỗi và \(q\) là số nguyên.

Đầu ra thành công cần có mã chuẩn và số lượng dương:

\[
Valid=Code\times\mathbb Z_{>0}.
\]

Việc dùng một đầu ra là một bản ghi không vi phạm điều kiện “đúng một đầu ra”. Hàm trả một bộ duy nhất, trong bộ có nhiều trường.

Miền dùng số nguyên toán học để tập trung vào ý nghĩa phép biến đổi. Một cài đặt với kiểu số hữu hạn cần nêu thêm giới hạn biểu diễn hoặc quy tắc kiểm tra tương ứng.

## 3. Ví dụ xuyên suốt: Chuẩn hóa và kiểm tra một dòng hàng

Ta chọn những quy tắc cụ thể sau cho mô hình ví dụ:

1. Bỏ ký tự khoảng trắng thông thường `U+0020` ở hai đầu mã.
2. Đổi các chữ thường ASCII `a` đến `z` thành `A` đến `Z`.
3. Các ký tự khác được giữ nguyên ở bước chuẩn hóa.
4. Mã hợp lệ phải dài từ 1 đến 8 ký tự và chỉ chứa `A` đến `Z` hoặc `0` đến `9`.
5. Số lượng phải là số nguyên dương.

Các quy tắc này là lựa chọn của ví dụ, cần được thay bằng quy tắc nghiệp vụ cụ thể khi áp dụng vào hệ thống khác.

Đặt:

\[
N:Strings\rightarrow Strings
\]

là hàm thực hiện hai thao tác bỏ khoảng trắng đầu–cuối và đổi chữ ASCII đã nêu.

Đặt:

\[
Code=\{s\in Strings:
1\le|s|\le8\land
\text{mọi ký tự của }s\text{ thuộc }A\!\text{–}\!Z\text{ hoặc }0\!\text{–}\!9\}.
\]

Ở đây \(|s|\) là độ dài chuỗi theo các ký tự đang được dùng trong mô hình. Với chuỗi hợp lệ chỉ gồm ASCII, điều kiện này không phụ thuộc các cách mã hóa nhiều đơn vị của ký tự ngoài ASCII.

Ví dụ:

\[
N(\texttt{" ab12 "})=\texttt{"AB12"}.
\]

Còn \(N(\texttt{"ab-12"})=\texttt{"AB-12"}\), nhưng kết quả đó không thuộc \(Code\), vì có dấu gạch nối.

Chuẩn hóa và kiểm tra hợp lệ là hai công việc khác nhau. Bước chuẩn hóa trong ví dụ không tự sửa mọi ký tự không được phép.

## 4. Đặc tả trên miền đầu vào hợp lệ

Nếu chỉ xử lý thành công các dòng thỏa điều kiện, đặt:

\[
D=\{(s,q)\in Raw:N(s)\in Code\land q>0\}.
\]

Hàm thành công là:

\[
\boxed{T:D\rightarrow Valid,
\qquad T(s,q)=(N(s),q).}
\]

Các cam kết của \(T\):

- Mã đầu ra đúng bằng \(N(s)\).
- Số lượng đầu ra bằng số lượng đầu vào.
- Mã đầu ra thuộc \(Code\).
- Số lượng đầu ra dương.

Hai điều cuối được bảo đảm từ định nghĩa miền \(D\). Với mỗi đầu vào trong \(D\), công thức tạo đúng một bản ghi thuộc \(Valid\).

Đặc tả này không chỉ định kết quả cho \(Raw\setminus D\). Nếu chương trình phải nhận mọi dòng thuộc \(Raw\), cần một mô hình kết quả rộng hơn hoặc một hành vi bổ sung rõ ràng.

## 5. Đặc tả kết quả lỗi bằng các giá trị có nhãn

Cho tập mã lỗi:

\[
E=\{BAD\_CODE,BAD\_QUANTITY\}.
\]

Ta muốn báo tất cả điều kiện lỗi bị vi phạm, nên định nghĩa tập lỗi của đầu vào:

\[
Errors(s,q)=E_c(s)\cup E_q(q),
\]

trong đó:

\[
E_c(s)=
\begin{cases}
\varnothing & \text{nếu }N(s)\in Code,\\
\{BAD\_CODE\} & \text{nếu }N(s)\notin Code,
\end{cases}
\]

\[
E_q(q)=
\begin{cases}
\varnothing & \text{nếu }q>0,\\
\{BAD\_QUANTITY\} & \text{nếu }q\le0.
\end{cases}
\]

Đối miền kết quả được chọn là:

\[
Result=
\bigl(\{OK\}\times Valid\bigr)
\cup
\bigl(\{ERROR\}\times(\mathcal P(E)\setminus\{\varnothing\})\bigr).
\]

Nhãn \(OK\) và \(ERROR\) phân biệt hai loại kết quả. Một kết quả lỗi chứa một tập lỗi không rỗng.

Định nghĩa hàm toàn phần:

\[
\boxed{F:Raw\rightarrow Result,}
\]

\[
F(s,q)=
\begin{cases}
(OK,(N(s),q)) & \text{nếu }Errors(s,q)=\varnothing,\\
(ERROR,Errors(s,q)) & \text{nếu }Errors(s,q)\ne\varnothing.
\end{cases}
\]

Hai điều kiện rời nhau và phủ mọi đầu vào. Mỗi nhánh tạo đúng một kết quả có kiểu phù hợp.

Việc chọn báo toàn bộ lỗi là một phần của đặc tả. Nếu muốn chỉ báo lỗi đầu tiên, phải quy định thêm thứ tự ưu tiên; nếu không, hai cài đặt có thể đưa kết quả khác nhau mà đều có vẻ hợp lý.

## 6. Bảng kiểm tra ý nghĩa của đặc tả

| Đầu vào | Mã sau chuẩn hóa | Kết quả |
|---|---|---|
| `(" ab12 ", 2)` | `"AB12"` | `OK("AB12", 2)` |
| `("AB12", 2)` | `"AB12"` | `OK("AB12", 2)` |
| `("ab12", 0)` | `"AB12"` | `ERROR({BAD_QUANTITY})` |
| `("ab-12", 3)` | `"AB-12"` | `ERROR({BAD_CODE})` |
| `("  ", -1)` | `""` | `ERROR({BAD_CODE, BAD_QUANTITY})` |

Ký hiệu trong bảng viết gọn các bộ có nhãn ở định nghĩa.

Bảng làm rõ một số trường hợp và giúp phát hiện chỗ hiểu khác nhau. Chứng minh tổng quát vẫn cần dựa trên các điều kiện của hàm, không chỉ dựa vào những ví dụ đã thử.

## 7. Đặc tả bằng tiền điều kiện và hậu điều kiện

Một cách viết khác là dùng:

\[
Pre(x)
\]

cho điều kiện đầu vào và:

\[
Post(x,y)
\]

cho điều kiện kết quả \(y\) phải thỏa đối với \(x\).

Với hàm thành công \(T\), có thể đặt:

\[
Pre(s,q):\quad N(s)\in Code\land q>0,
\]

và, với \(y=(c,r)\):

\[
Post((s,q),(c,r)):\quad c=N(s)\land r=q.
\]

Nếu muốn điều kiện \(Post\) tự xác định một hàm duy nhất trên miền hợp lệ, cần:

\[
\forall x\in D,\exists!y\in Valid,\ Post(x,y).
\]

Tồn tại bảo đảm có kết quả; duy nhất bảo đảm quy tắc không cho nhiều giá trị cạnh tranh.

### Một hậu điều kiện có thể chỉ mô tả các kết quả được phép

Điều kiện \(y\ge x\) trên số nguyên không xác định một đầu ra duy nhất. Các lựa chọn \(y=x\), \(y=x+1\) và nhiều giá trị khác đều đáp ứng.

Một đặc tả quan hệ như vậy vẫn có thể hữu ích: một cài đặt xác định chọn một kết quả được phép. Nhưng không nên gọi riêng điều kiện ấy là định nghĩa đầy đủ của một hàm duy nhất.

Ví dụ, “sắp xếp bản ghi theo độ ưu tiên” có thể để nhiều thứ tự hợp lệ giữa các bản ghi cùng ưu tiên. Nếu kết quả phải xác định duy nhất, cần thêm quy tắc như giữ thứ tự ban đầu khi bằng khóa hoặc dùng một khóa phụ đã chỉ rõ.

## 8. Các nghĩa vụ để chứng minh một cài đặt đúng

Với hàm \(F\) trong ví dụ, một cài đặt cần đáp ứng:

### Bao phủ đầu vào

Mọi \((s,q)\in Raw\) đi đến đúng một nhánh trả kết quả, không bỏ sót chuỗi rỗng, số lượng 0 hoặc số lượng âm.

### Chuẩn hóa đúng quy tắc

Chỉ bỏ ký tự khoảng trắng đã quy định ở hai đầu và đổi các chữ ASCII tương ứng. Khoảng trắng ở giữa không bị tự loại nếu đặc tả không yêu cầu.

### Kiểm tra đúng điều kiện

Mã phải có độ dài và tập ký tự hợp lệ. Số lượng phải dương. Tập lỗi chứa đúng các lỗi bị vi phạm, không thiếu hoặc thêm mã lỗi ngoài quy tắc.

### Bảo toàn trường cần giữ

Trong kết quả thành công, số lượng vẫn bằng đầu vào. Một cài đặt làm tròn, giới hạn hoặc tự đổi số lượng là một phép biến đổi khác nếu những hành vi đó chưa có trong đặc tả.

### Kết thúc và kiểu kết quả

Chương trình phải kết thúc trên miền cam kết và tạo giá trị thuộc \(Result\). Dừng bằng một lỗi thực thi chưa được mô hình hóa không đồng nghĩa trả một kết quả \(ERROR\) theo đặc tả.

Các nghĩa vụ này nối công thức toán học với hành vi chương trình thực tế.

## 9. Hợp thành các bước biến đổi

Trong mô hình ví dụ, có thể tách:

1. Chuẩn hóa mã bằng \(N\).
2. Tính các điều kiện lỗi.
3. Tạo bản ghi thành công hoặc kết quả lỗi có nhãn.

Khi ghép các hàm, đầu ra của bước trước phải thuộc miền của bước sau.

Nếu một bước tiếp theo chỉ nhận \(Valid\), không thể đưa trực tiếp mọi phần tử của \(Result\) vào nó, vì \(Result\) còn chứa các giá trị lỗi.

Một cách đặc tả là nâng bước xử lý \(g:Valid\rightarrow B\) thành một hàm trên kết quả có nhãn:

```text
nếu đầu vào là OK(v):
    trả OK(g(v))
nếu đầu vào là ERROR(errors):
    trả ERROR(errors)
```

Khi đó đối miền cũng phải phản ánh kết quả thành công thuộc \(B\) hoặc tập lỗi. Việc giữ lỗi hay chuyển đổi lỗi đều cần là một phần của quy tắc, thay vì để bước sau nhận một giá trị ngoài miền.

Nếu mọi bước chỉ được xét trên miền thành công, có thể dùng hợp thành thông thường sau khi đã chứng minh đầu ra trung gian hợp lệ.

## 10. Chuẩn hóa và tính lũy đẳng

Một phép chuẩn hóa thường được kỳ vọng không thay đổi kết quả nếu áp dụng lại:

\[
\boxed{N(N(s))=N(s).}
\]

Tính chất này được gọi là **lũy đẳng**.

Trong ví dụ:

- Sau lần đầu, mã không còn ký tự khoảng trắng thông thường ở hai đầu.
- Việc đổi chữ ASCII thường thành chữ hoa không tạo khoảng trắng mới.
- Những chữ đã đổi thành hoa không đổi thêm ở lần sau.

Vì vậy lần thứ hai không tạo thay đổi, nên \(N\) lũy đẳng.

Không phải mọi hàm biến đổi đều lũy đẳng. Chẳng hạn, \(f(n)=n+1\) có \(f(f(n))=n+2\), khác \(f(n)\).

Cũng không được viết \(F(F(x))\) nếu kiểu kết quả của \(F\) không thuộc miền đầu vào của chính nó. Trong ví dụ, \(F\) nhận một dòng thô nhưng trả một kết quả có nhãn; muốn áp dụng lại phải định nghĩa rõ bước chuyển kiểu.

## 11. Mất thông tin và khả năng khôi phục

Chuẩn hóa có thể đưa hai đầu vào khác nhau về cùng kết quả:

\[
N(\texttt{"ab12"})=N(\texttt{" AB12 "})=\texttt{"AB12"}.
\]

Từ kết quả chuẩn không thể biết duy nhất chuỗi ban đầu dùng chữ thường hay chữ hoa, có khoảng trắng hay không. Hàm \(N\) không đơn ánh.

Nếu yêu cầu khôi phục đúng đầu vào cũ từ đầu ra, cần một hàm giải mã \(D\) thỏa:

\[
D\circ E=id_A
\]

với \(E:A\rightarrow B\) là phép mã hóa. Điều đó buộc \(E\) đơn ánh: nếu \(E(x)=E(y)\), áp dụng \(D\) cho hai vế sẽ cho \(x=y\).

Vì vậy, một bước chuẩn hóa làm mất thông tin không tự có hàm ngược khôi phục nguyên văn. Nếu cần dữ liệu gốc, phải giữ nó như một phần của kết quả hoặc một thành phần dữ liệu riêng theo mô hình.

Cùng mã chuẩn cũng chưa tự có nghĩa hai bản ghi là cùng một thực thể. Mô hình cần nói rõ mã chuẩn là khóa nhận diện hay chỉ là một thuộc tính đã được làm đồng nhất định dạng.

## 12. Nâng phép biến đổi lên nhiều bản ghi

Từ hàm trên một dòng chưa tự suy ra cách xử lý một tập hoặc danh sách dòng. Cần chọn cấu trúc của đầu vào tổng thể.

### Dãy hoặc danh sách

Với dãy \((x_1,\ldots,x_n)\), áp dụng theo từng phần tử cho:

\[
(F(x_1),\ldots,F(x_n)).
\]

Đặc tả này giữ số vị trí và thứ tự. Hai dòng cùng kết quả vẫn có hai vị trí trong dãy đầu ra.

### Tập hợp

Với tập hữu hạn \(X\subseteq Raw\), tập ảnh là:

\[
F(X)=\{F(x):x\in X\}.
\]

Nếu hai đầu vào cho cùng đầu ra, tập kết quả chỉ giữ giá trị đó một lần. Do đó số phần tử có thể giảm.

Ví dụ, chuẩn hóa dãy `("a", " A ")` cho dãy `("A", "A")`, còn ảnh của tập \(\{\texttt{"a"},\texttt{" A "}\}\) là tập \(\{\texttt{"A"}\}\).

### Tổng hợp theo khóa

Nếu các dòng cùng mã chuẩn phải được ghép và cộng số lượng, cần định nghĩa một hàm tổng hợp riêng. Chuyển thành tập rồi loại kết quả trùng không tự thực hiện phép cộng và có thể làm mất ý nghĩa số lượng.

Với một lô có dòng lỗi, cũng cần quyết định trả kết quả cho từng dòng, từ chối cả lô hoặc một quy tắc khác. Hàm trên từng dòng chưa tự quy định chính sách của toàn lô.

## 13. Tham số ẩn và trạng thái ngoài dữ liệu

Một phép biến đổi có thể phụ thuộc bảng tra cứu hoặc cấu hình. Nếu kết quả thay đổi theo cấu hình, nên đưa thông tin đó vào mô hình:

\[
G:Raw\times Config\rightarrow Result.
\]

Cùng dòng đầu vào nhưng khác cấu hình có thể cho kết quả khác nhau mà vẫn là một hàm xác định trên cặp đầu vào đầy đủ.

Nếu phép xử lý còn cập nhật trạng thái hệ thống, có thể dùng dạng:

\[
H:S\times A\rightarrow S\times B.
\]

Một đầu vào gồm trạng thái cũ và dữ liệu; một đầu ra gồm trạng thái mới và kết quả. Cách viết này làm rõ tác dụng phụ thay vì chỉ mô tả giá trị được trả về.

Nếu mô hình cho phép nhiều kết quả kế tiếp từ cùng một trạng thái và dữ liệu, một quan hệ chuyển có thể phù hợp hơn một hàm xác định. Chọn mô hình phải theo thông tin và mức độ xác định thực sự được yêu cầu.

## 14. Các tính chất nên được nêu riêng

Ngoài công thức đầu ra, một đặc tả có thể cần những cam kết như:

| Tính chất | Dạng câu hỏi |
|---|---|
| Bảo toàn dữ liệu | Trường nào phải giữ nguyên? |
| Bao phủ miền | Mọi đầu vào hợp đồng có kết quả không? |
| Xác định | Cùng đầu vào đầy đủ có cùng kết quả không? |
| Lũy đẳng | Áp dụng lại có giữ kết quả không? |
| Khôi phục | Có đủ thông tin để dựng lại đầu vào không? |
| Bảo toàn thứ tự | Vị trí tương đối trong dãy có được giữ không? |
| Bảo toàn số lượng | Số bản ghi hoặc tổng lượng có giữ theo quy tắc nào? |
| Tính hợp lệ | Mọi kết quả thành công có thỏa ràng buộc đầu ra không? |

Không cần yêu cầu mọi tính chất cho mọi phép biến đổi. Chỉ chọn những điều thuộc mục tiêu, rồi phát biểu đủ chính xác để kiểm tra. Ví dụ, chuẩn hóa định dạng có thể được phép mất thông tin chữ hoa–thường nhưng vẫn phải giữ số lượng hàng.

## 15. Những lỗi thường gặp

### Chỉ đưa ví dụ mà không có quy tắc chung

Một vài dòng mẫu chưa xác định cách xử lý mọi chuỗi, biên độ dài hoặc giá trị số lượng. Cần miền và điều kiện tổng quát.

### Gọi một hậu điều kiện yếu là định nghĩa đầy đủ

Một điều kiện cho nhiều kết quả được phép chưa chỉ định một hàm duy nhất. Có thể giữ nó như đặc tả quan hệ hoặc bổ sung quy tắc chọn kết quả.

### Ngầm sửa dữ liệu ngoài yêu cầu

Bỏ khoảng trắng giữa mã, thay ký tự lạ hoặc ép số lượng âm thành 0 đều là quy tắc cần được ghi nếu muốn thực hiện. Không thể coi mọi cách làm dữ liệu “đẹp hơn” là cùng một hàm.

### Đổi cấu trúc đầu vào mà không xét số lần xuất hiện

Dãy, tập và đa tập giữ những thông tin khác nhau. Tập ảnh có thể gộp kết quả trùng; một phép xử lý theo vị trí trong dãy thì giữ chúng.

### Quên đối miền chứa lỗi

Một bước chỉ nhận dữ liệu hợp lệ không tự nhận được giá trị lỗi. Cần nhánh xử lý hoặc một hàm đã được mở rộng miền phù hợp.

### Muốn khôi phục sau một bước không đơn ánh

Nếu hai đầu vào khác nhau cho cùng kết quả và không giữ thông tin phụ, không có cách chọn duy nhất đầu vào gốc chỉ từ kết quả đó.

## 16. Bài tập có lời giải

### Bài 1: Đọc quy tắc chuẩn hóa

Theo ví dụ, đầu vào `(" a-1 ", 2)` cho kết quả gì?

**Lời giải:** Mã chuẩn là `"A-1"`. Dấu gạch nối được giữ ở bước chuẩn hóa nhưng không thuộc tập ký tự hợp lệ, nên kết quả là `ERROR({BAD_CODE})`. Số lượng 2 hợp lệ.

### Bài 2: Nhiều lỗi

Đầu vào `("  ", 0)` có những lỗi nào?

**Lời giải:** Mã chuẩn rỗng nên có `BAD_CODE`; số lượng không dương nên có `BAD_QUANTITY`. Theo chính sách báo toàn bộ lỗi, kết quả chứa cả hai mã.

### Bài 3: Hậu điều kiện có duy nhất không?

Trên số nguyên, điều kiện \(Post(x,y):y>x\) có định nghĩa duy nhất một hàm không?

**Lời giải:** Không. Với mỗi \(x\), có nhiều \(y\) thỏa điều kiện. Có thể chọn hàm cụ thể \(f(x)=x+1\) làm một cài đặt đáp ứng điều kiện, nhưng điều kiện không bắt buộc lựa chọn đó.

### Bài 4: Tập và dãy

Hai mã thô khác nhau cùng chuẩn hóa thành `"A"`. Khi xử lý dãy hai mã và khi lấy ảnh của tập hai mã, số kết quả có giống nhau không?

**Lời giải:** Dãy giữ hai vị trí, nên có hai giá trị `"A"`. Tập ảnh chỉ có một phần tử `"A"`. Phải chọn cấu trúc theo thông tin cần giữ.

### Bài 5: Khôi phục dữ liệu gốc

Vì sao chỉ từ mã chuẩn `"AB12"` không khôi phục duy nhất được chuỗi thô trong ví dụ?

**Lời giải:** Nhiều chuỗi như `"ab12"`, `"AB12"` và `" AB12 "` có cùng mã chuẩn. Hàm chuẩn hóa không đơn ánh. Muốn khôi phục nguyên văn phải giữ thêm thông tin đầu vào.

### Bài 6: Ghép bước xử lý

Cho \(F:Raw\rightarrow Result\) và \(g:Valid\rightarrow B\). Vì sao không thể mặc nhiên viết \(g\circ F\) trên toàn \(Raw\)?

**Lời giải:** Đầu ra \(F\) là giá trị có nhãn và có thể là lỗi, không phải một phần tử trực tiếp của \(Valid\). Cần lấy nhánh `OK` để gọi \(g\), xử lý nhánh `ERROR` theo quy tắc rõ ràng hoặc định nghĩa một hàm trên toàn bộ kiểu kết quả.

## 17. Viết đặc tả trước khi chọn cài đặt

Hãy ghi rõ miền, cấu trúc đầu ra, quy tắc biến đổi, chính sách lỗi và các tính chất cần giữ. Sau đó mới chọn cách biểu diễn và thuật toán để thực hiện những cam kết đó.

Một đặc tả bằng hàm có giá trị khi người đọc có thể xác định kết quả cho mọi đầu vào thuộc hợp đồng, biết thông tin nào bị mất và biết các bước xử lý tiếp theo được phép nhận gì. Khi các điểm này rõ ràng, việc kiểm tra cài đặt và lập luận tính đúng đắn có một mục tiêu cụ thể để đối chiếu.