# Viết đặc tả bằng logic và tìm phản ví dụ

Một yêu cầu như “tìm phần tử”, “sắp xếp đúng” hoặc “kết quả chứa đủ dữ liệu” dễ hiểu trong giao tiếp, nhưng chưa đủ chính xác để kiểm tra một chương trình. Logic giúp biến yêu cầu đó thành các mệnh đề có miền, điều kiện và kết luận rõ ràng. Phản ví dụ giúp phát hiện nơi yêu cầu hoặc cách cài đặt không đáp ứng mệnh đề đã viết.

Trong bài này, ta thực hành một chu trình: xác định mô hình, viết đặc tả, phủ định điều muốn bảo đảm, tìm một trường hợp vi phạm và sửa đúng chỗ. Ví dụ xuyên suốt là hàm tìm **vị trí xuất hiện đầu tiên** của một giá trị trong mảng hữu hạn.

## 1. Đặc tả nói về hành vi nào được chấp nhận

Một đặc tả mô tả điều kiện mà đầu vào và đầu ra phải đáp ứng. Nó có thể chưa quyết định thuật toán dùng để tạo đầu ra đó.

Ví dụ, hai chương trình có thể cùng đáp ứng yêu cầu “trả về vị trí đầu tiên chứa giá trị cần tìm”, dù một chương trình duyệt tuần tự và chương trình khác sử dụng một cấu trúc chỉ mục đã xây dựng trước.

Đặc tả cần xác định ít nhất:

- **Miền:** loại đối tượng và các giá trị được xét.
- **Tiền điều kiện:** điều cần đúng trước khi thực hiện.
- **Hậu điều kiện:** quan hệ cần đúng giữa đầu vào và kết quả.
- **Tác động lên trạng thái:** dữ liệu nào được phép thay đổi hoặc phải giữ nguyên, khi điều này thuộc yêu cầu.

Đối với thuật toán, còn cần phân biệt:

- Nếu thuật toán dừng thì kết quả đáp ứng hậu điều kiện: tính đúng đắn bộ phận.
- Thuật toán dừng và kết quả đáp ứng hậu điều kiện: tính đúng đắn toàn phần.

Một hậu điều kiện chính xác chưa tự chứng minh chương trình sẽ dừng.

## 2. Chuẩn bị miền và ký hiệu trước khi viết công thức

Cho mảng hữu hạn số nguyên:

\[
A=(A[0],A[1],\ldots,A[n-1]),\qquad n\ge0.
\]

Đặt tập chỉ số hợp lệ:

\[
I_n=\{i\in\mathbb Z\mid0\le i<n\}.
\]

Với \(n=0\), tập \(I_n\) rỗng. Không có phần tử \(A[0]\) để truy cập trong mảng rỗng.

Cho giá trị cần tìm \(t\in\mathbb Z\). Định nghĩa mệnh đề “\(t\) xuất hiện trong \(A\)”:

\[
\operatorname{Present}(A,t)
\equiv
\exists i\in I_n:\ A[i]=t.
\]

Ký hiệu \(\equiv\) ở đây diễn đạt một định nghĩa hoặc sự tương đương logic, không phải phép gán trong chương trình.

Ta dùng logic hai giá trị: một mệnh đề xác định nhận giá trị đúng hoặc sai. Các đối tượng như dữ liệu thiếu, giá trị không hợp lệ hoặc lỗi truy cập phải được mô hình hóa riêng nếu hệ thống có chúng. Không nên để một biểu thức chưa có nghĩa xuất hiện trong công thức rồi xem nó như một mệnh đề sai thông thường.

### Giới hạn truy cập là một phần của ý nghĩa

Câu “\(A[r]=t\)” chỉ có nghĩa với chỉ số hợp lệ \(r\in I_n\). Vì vậy, khi kiểm tra một kết quả số nguyên tùy ý, cần kiểm tra miền của \(r\) trước khi truy cập mảng.

Trong trình bày toán học, có thể viết đặc tả theo các trường hợp để mỗi biểu thức truy cập chỉ xuất hiện ở nhánh mà chỉ số đã hợp lệ.

## 3. Các liên kết logic trong đặc tả

Các phép thường dùng gồm:

| Ký hiệu | Cách đọc | Khi nào đúng? |
|---|---|---|
| \(P\land Q\) | \(P\) và \(Q\) | Cả hai cùng đúng |
| \(P\lor Q\) | \(P\) hoặc \(Q\) | Ít nhất một điều đúng, có thể cả hai |
| \(\neg P\) | Không \(P\) | \(P\) sai |
| \(P\Rightarrow Q\) | Nếu \(P\) thì \(Q\) | Không có trường hợp \(P\) đúng mà \(Q\) sai |
| \(P\Leftrightarrow Q\) | \(P\) khi và chỉ khi \(Q\) | Hai mệnh đề có cùng giá trị chân lý |

Từ “hoặc” trong logic thường là hoặc bao hàm. Nếu yêu cầu chỉ cho phép đúng một trong hai điều, cần mô tả thêm:

\[
(P\lor Q)\land\neg(P\land Q).
\]

Dấu ngoặc giúp bộc lộ cấu trúc yêu cầu. Chẳng hạn:

\[
\operatorname{Active}(u)\land
\bigl(\operatorname{Editor}(u)\lor\operatorname{Admin}(u)\bigr)
\]

khác với:

\[
\bigl(\operatorname{Active}(u)\land\operatorname{Editor}(u)\bigr)
\lor\operatorname{Admin}(u).
\]

Với một đối tượng có `Admin` đúng nhưng `Active` sai, công thức thứ nhất sai còn công thức thứ hai đúng. Đây là một phản ví dụ giúp làm rõ yêu cầu có bắt buộc trạng thái hoạt động cho mọi vai trò hay không.

### Một chiều và hai chiều

Nếu viết:

\[
\operatorname{Present}(A,t)\Rightarrow r\ge0,
\]

ta mới yêu cầu trả về số không âm khi giá trị có mặt. Công thức này chưa ngăn chương trình trả về số không âm khi giá trị vắng mặt.

Nếu yêu cầu đúng cả hai hướng, cần viết hai điều kiện hoặc dùng \(\Leftrightarrow\). Ngay cả vậy, điều kiện “\(r\ge0\)” vẫn chưa bảo đảm \(r\) nằm trong mảng hay trỏ tới đúng giá trị; cần bổ sung những phần còn thiếu.

## 4. Lượng từ diễn đạt phạm vi của yêu cầu

Hai lượng từ cơ bản là:

\[
\forall x\in D:\ P(x)
\]

nghĩa là mọi phần tử của \(D\) thỏa \(P\), và:

\[
\exists x\in D:\ P(x)
\]

nghĩa là có ít nhất một phần tử của \(D\) thỏa \(P\).

Ví dụ:

- “Mọi phần tử của mảng đều không âm”:

  \[
  \forall i\in I_n:\ A[i]\ge0.
  \]

- “Có ít nhất một phần tử âm”:

  \[
  \exists i\in I_n:\ A[i]<0.
  \]

- “Không có phần tử nào bằng \(t\)”:

  \[
  \forall i\in I_n:\ A[i]\ne t.
  \]

### Thứ tự lượng từ thay đổi ý nghĩa

Hai câu sau khác nhau:

\[
\forall u\in U,\ \exists s\in S:
\operatorname{Handles}(s,u)
\]

và:

\[
\exists s\in S,\ \forall u\in U:
\operatorname{Handles}(s,u).
\]

Câu thứ nhất nói mỗi yêu cầu \(u\) có một bộ xử lý phù hợp; bộ xử lý có thể khác nhau theo yêu cầu. Câu thứ hai đòi hỏi một bộ xử lý duy nhất có thể xử lý mọi yêu cầu.

Để thấy khác biệt, lấy hai yêu cầu và hai bộ xử lý, mỗi bộ chỉ xử lý một yêu cầu riêng. Công thức thứ nhất đúng, công thức thứ hai sai.

### Miền rỗng và chân lý rỗng

Nếu \(D=\varnothing\):

\[
\forall x\in D:\ P(x)
\]

đúng, vì không có phần tử nào vi phạm; còn:

\[
\exists x\in D:\ P(x)
\]

sai, vì không có phần tử làm nhân chứng.

Do đó, mệnh đề “mọi phần tử trong mảng rỗng đều không âm” là đúng. Nếu yêu cầu còn đòi mảng phải có phần tử, cần viết thêm \(n>0\). Không thể trông chờ lượng từ “mọi” tự bảo đảm sự tồn tại.

## 5. Ví dụ chính: đặc tả tìm vị trí đầu tiên

Yêu cầu bằng lời:

> Cho mảng hữu hạn số nguyên \(A\) và số nguyên \(t\). Trả về vị trí nhỏ nhất chứa \(t\); nếu không có thì trả về \(-1\). Không thay đổi mảng đầu vào.

Không yêu cầu mảng đã sắp xếp. Đặt \(r\in\mathbb Z\) là kết quả trả về.

Một đặc tả đầy đủ của kết quả có hai trường hợp:

### Trường hợp không tìm thấy

\[
r=-1
\quad\land\quad
\forall i\in I_n:\ A[i]\ne t.
\]

### Trường hợp tìm thấy

\[
r\in I_n,
\qquad A[r]=t,
\qquad
\forall j\in\mathbb Z:\ 0\le j<r\Rightarrow A[j]\ne t.
\]

Trong công thức cuối, với \(r\in I_n\), mọi \(j\) thỏa \(0\le j<r\) đều là chỉ số hợp lệ. Điều kiện đó nói không có vị trí sớm hơn \(r\) chứa giá trị cần tìm.

Hậu điều kiện là: **một trong hai trường hợp trên phải đúng**. Hai trường hợp không thể đồng thời đúng vì trường hợp thứ hai có \(r\ge0\).

### Đặc tả theo một tập vị trí

Đặt:

\[
S(A,t)=\{i\in I_n\mid A[i]=t\}.
\]

Có thể viết gọn:

\[
r=
\begin{cases}
-1,&S(A,t)=\varnothing,\\
\min S(A,t),&S(A,t)\ne\varnothing.
\end{cases}
\]

Vì \(I_n\) hữu hạn, một tập con không rỗng của nó có phần tử nhỏ nhất duy nhất. Đặc tả vì vậy xác định đúng một kết quả cho mỗi đầu vào thuộc miền.

Đây là một lợi ích của mô hình tập hợp: khái niệm “đầu tiên” được chuyển thành “chỉ số nhỏ nhất” trên một tập có thứ tự.

### Điều kiện giữ nguyên dữ liệu

Gọi \(A_{\text{in}}\) là mảng trước lời gọi và \(A_{\text{out}}\) là mảng sau lời gọi. Yêu cầu không thay đổi mảng được mô tả bởi:

\[
|A_{\text{out}}|=|A_{\text{in}}|,
\qquad
\forall i\in I_n:\
A_{\text{out}}[i]=A_{\text{in}}[i].
\]

Kết quả tìm kiếm phải được hiểu theo đầu vào ban đầu. Nếu không mô tả tác động lên trạng thái, một chương trình có thể trả về chỉ số đúng nhưng vẫn thay đổi dữ liệu theo cách không được yêu cầu.

## 6. Đặc tả yếu có thể cho phép kết quả sai ý định

Xét đặc tả chỉ yêu cầu:

> Nếu trả về một chỉ số hợp lệ thì phần tử tại chỉ số đó bằng \(t\).

Đặc tả này quá yếu:

- Chương trình luôn trả về \(-1\) không vi phạm điều kiện trên.
- Một kết quả đúng giá trị nhưng không phải vị trí đầu tiên vẫn có thể được chấp nhận.
- Nếu không có quy tắc về miền kết quả, các số không phải chỉ số hợp lệ cũng chưa bị loại trừ đầy đủ.

Thêm điều kiện “trả về \(-1\) khi và chỉ khi không có \(t\)” sẽ xử lý việc tìm thấy hay không. Nhưng để đặc tả “đầu tiên”, vẫn cần điều kiện không có vị trí nhỏ hơn chứa \(t\).

Ví dụ:

\[
A=[5,2,5],\qquad t=5.
\]

Kết quả \(r=2\) trỏ tới một giá trị đúng, nhưng không phải vị trí đầu tiên vì \(A[0]=5\). Đây là phản ví dụ cho ý tưởng rằng “trỏ tới phần tử bằng \(t\)” đã đủ để mô tả “vị trí đầu tiên”.

### Đặc tả mạnh quá mức cũng có vấn đề

Nếu vô tình yêu cầu \(r>0\) khi tìm thấy, vị trí \(0\) bị loại bỏ. Đầu vào \(A=[5]\), \(t=5\) có kết quả mong muốn là \(0\), nhưng không có kết quả đáp ứng yêu cầu sai này cùng các điều kiện còn lại.

Một đặc tả cần đủ mạnh để loại hành vi không mong muốn và vẫn cho phép hành vi mong muốn tồn tại trên mọi đầu vào được chấp nhận.

## 7. Phủ định đặc tả để tìm phản ví dụ

Một bảo đảm thường có dạng:

\[
\forall x\in D:\ P(x)\Rightarrow Q(x).
\]

Phủ định của nó là:

\[
\exists x\in D:\ P(x)\land\neg Q(x).
\]

Vì vậy, để bác bỏ bảo đảm, cần một đầu vào:

1. Thuộc miền \(D\).
2. Thỏa tiền điều kiện \(P\).
3. Làm hậu điều kiện \(Q\) sai.

Một đầu vào vi phạm tiền điều kiện không bác bỏ bảo đảm có điều kiện này. Nếu hàm chỉ được đặc tả cho mảng sắp xếp, một mảng chưa sắp xếp không phải phản ví dụ cho tính đúng đắn trên miền đã sắp xếp. Nó có thể cho thấy vì sao không nên bỏ tiền điều kiện.

### Các quy tắc phủ định quan trọng

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q,
\]

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q,
\]

\[
\neg(P\Rightarrow Q)\equiv P\land\neg Q,
\]

\[
\neg\bigl(\forall x\in D:\ P(x)\bigr)
\equiv
\exists x\in D:\neg P(x),
\]

\[
\neg\bigl(\exists x\in D:\ P(x)\bigr)
\equiv
\forall x\in D:\neg P(x).
\]

Phủ định lượng từ cần đồng thời đổi lượng từ và phủ định mệnh đề bên trong. Chỉ thêm một chữ “không” ở đầu câu thường chưa đủ để lập kế hoạch tìm trường hợp vi phạm.

### Phủ định điều kiện “đầu tiên”

Với \(r\) đã là chỉ số hợp lệ chứa \(t\), điều kiện đầu tiên là:

\[
\forall j\in\mathbb Z:\
0\le j<r\Rightarrow A[j]\ne t.
\]

Một cách vi phạm điều kiện này là:

\[
\exists j\in\mathbb Z:\
0\le j<r\land A[j]=t.
\]

Như vậy, để tìm lỗi trả về vị trí quá muộn, hãy tạo ít nhất hai bản sao của giá trị cần tìm và xem thuật toán có trả về bản sao sau hay không.

## 8. Từ công thức phủ định đến một lỗi cài đặt cụ thể

Xét giả mã:

```text
findFirst(A, t):
    result = -1

    for i from 0 to length(A) - 1:
        if A[i] == t:
            result = i

    return result
```

Tên hàm gợi ý tìm vị trí đầu tiên, nhưng mỗi lần gặp \(t\), chương trình ghi đè kết quả. Nó thực tế giữ vị trí cuối cùng đã gặp.

Chọn:

\[
A=[0,0],\qquad t=0.
\]

Vết thực thi:

| Thời điểm | Chỉ số đang xét | Giá trị `result` sau bước |
|---|---:|---:|
| Khởi tạo | Chưa xét | \(-1\) |
| Xét phần tử đầu | \(0\) | \(0\) |
| Xét phần tử sau | \(1\) | \(1\) |
| Trả về | — | \(1\) |

Hậu điều kiện sai vì \(j=0<1\) và \(A[0]=0=t\). Bộ ba \((A,t,r)=([0,0],0,1)\) là một nhân chứng cụ thể cho lỗi.

Một cách sửa là trả về ngay khi gặp giá trị:

```text
findFirst(A, t):
    for i from 0 to length(A) - 1:
        if A[i] == t:
            return i

    return -1
```

Tại đầu lượt có chỉ số \(i\), bất biến thích hợp là:

> Không có vị trí nào trong \([0,i)\) chứa \(t\).

Nếu \(A[i]=t\), bất biến xác nhận \(i\) là vị trí đầu tiên. Nếu duyệt hết mà chưa trả về, mọi vị trí hợp lệ đều không chứa \(t\), nên trả về \(-1\) đáp ứng đặc tả. Chỉ số tăng qua một miền hữu hạn, nên thuật toán dừng.

Sửa một phản ví dụ cụ thể chưa tự chứng minh mọi trường hợp. Ở đây, bất biến và lập luận dừng giải thích vì sao bản sửa đáp ứng toàn bộ miền đầu vào đã nêu.

## 9. Thiết kế phép kiểm tra đặc tả

Một bộ kiểm tra có thể đối chiếu kết quả với hậu điều kiện mà không cần biết các bước nội bộ của thuật toán.

```text
satisfiesFirstIndexSpec(A, t, r):
    n = length(A)

    if r == -1:
        for i from 0 to n - 1:
            if A[i] == t:
                return false
        return true

    if r < 0 or r >= n:
        return false

    if A[r] != t:
        return false

    for j from 0 to r - 1:
        if A[j] == t:
            return false

    return true
```

Kiểm tra biên được thực hiện trước `A[r]`, nên bản thân bộ kiểm tra không truy cập chỉ số không hợp lệ.

Bộ kiểm tra này xử lý tính đúng đắn của kết quả. Muốn kiểm tra điều kiện không thay đổi dữ liệu, cần giữ bản chụp đầu vào trước lời gọi và đối chiếu sau lời gọi. Muốn xác nhận dừng trên mọi đầu vào, không thể chỉ gọi chương trình trên vài trường hợp rồi suy rộng.

Bộ kiểm tra cũng có thể có lỗi. Nên đọc lại nó theo công thức đặc tả và đối chiếu các trường hợp nhỏ có thể tính bằng tay.

## 10. Tìm phản ví dụ có hệ thống

### Bắt đầu từ các lớp đầu vào có ý nghĩa

Với tìm vị trí đầu tiên, các lớp hữu ích gồm:

| Lớp đầu vào | Ví dụ | Điều đang kiểm tra |
|---|---|---|
| Mảng rỗng | \(A=[],t=3\) | Kết quả vắng mặt và biên rỗng |
| Một phần tử bằng mục tiêu | \(A=[3],t=3\) | Vị trí \(0\) hợp lệ |
| Một phần tử khác mục tiêu | \(A=[2],t=3\) | Phân biệt có và không |
| Mục tiêu ở cuối | \(A=[1,2,3],t=3\) | Không bỏ sót chỉ số cuối |
| Mục tiêu lặp lại | \(A=[3,1,3],t=3\) | Điều kiện vị trí nhỏ nhất |
| Không có mục tiêu | \(A=[1,2],t=3\) | Không trả về chỉ số tùy ý |
| Giá trị âm | \(A=[-2,4],t=-2\) | Không nhầm giá trị phần tử với chỉ số báo lỗi |

Các lớp này xuất phát từ từng thành phần của đặc tả, giúp việc tìm lỗi có mục đích.

### Vét cạn một miền hữu hạn

Có thể xét mọi mảng độ dài từ \(0\) đến \(3\), mỗi phần tử thuộc \(\{-1,0,1\}\), và mọi mục tiêu trong cùng tập đó.

Số mảng là:

\[
1+3+3^2+3^3=40.
\]

Với \(3\) mục tiêu cho mỗi mảng, có \(120\) cặp đầu vào cần kiểm tra.

Nếu mọi cặp đều qua, ta có bằng chứng về toàn bộ miền hữu hạn này, với điều kiện quy trình sinh và bộ kiểm tra đúng. Kết quả chưa phải chứng minh cho mọi mảng số nguyên có độ dài tùy ý.

Kiểm tra theo thuộc tính mở rộng ý tưởng đó bằng cách sinh nhiều đầu vào và kiểm tra một mệnh đề tổng quát trên từng đầu vào. Công cụ giải ràng buộc có thể tìm một gán giá trị làm phủ định đặc tả đúng trong một mô hình nhất định. Dù dùng cách nào, miền và giới hạn của phép tìm kiếm vẫn cần được công bố.

### Thu nhỏ phản ví dụ

Sau khi tìm thấy lỗi trên một mảng dài, hãy thử:

1. Xóa những phần tử không liên quan.
2. Giảm độ lớn của các giá trị mà vẫn giữ lỗi.
3. Giữ nguyên tiền điều kiện.
4. Xác nhận hậu điều kiện vẫn sai.

Lỗi trả về bản sao cuối có thể xuất hiện trên một mảng rất dài, nhưng \([0,0]\) đã đủ thể hiện nguyên nhân. Một phản ví dụ nhỏ giúp phân biệt lỗi logic với chi tiết ngẫu nhiên của dữ liệu.

## 11. Một số đặc tả khác và phản ví dụ tương ứng

### 11.1. Tìm giá trị lớn nhất

Giả sử mảng số nguyên không rỗng. Nếu kết quả là \(m\), chỉ yêu cầu:

\[
\forall i\in I_n:\ A[i]\le m
\]

chưa đủ để nói \(m\) là giá trị lớn nhất trong mảng. Với \(A=[1,2]\), kết quả \(100\) đáp ứng điều kiện trên nhưng không phải một phần tử của mảng.

Cần thêm:

\[
\exists j\in I_n:\ m=A[j].
\]

Hai điều kiện kết hợp nói \(m\) vừa là cận trên của các giá trị vừa được đạt tới trong mảng.

Tiền điều kiện không rỗng có ý nghĩa: nếu mảng rỗng, điều kiện phổ quát đúng nhưng điều kiện tồn tại sai. Nếu muốn hàm xử lý mảng rỗng, cần thiết kế một kết quả riêng hoặc một cách biểu diễn khác.

### 11.2. Sắp xếp không chỉ là tạo dãy tăng

Cho đầu vào \(A\), đầu ra \(B\). Điều kiện:

\[
\forall i,j\in I_{|B|}:\ i<j\Rightarrow B[i]\le B[j]
\]

chỉ nói \(B\) được sắp không giảm. Chương trình luôn trả về mảng rỗng vẫn đáp ứng điều kiện này.

Để mô tả sắp xếp đúng, còn cần giữ nguyên số lần xuất hiện của từng giá trị. Với mọi \(v\in\mathbb Z\), đặt:

\[
\operatorname{count}(A,v)
=|\{i\in I_{|A|}\mid A[i]=v\}|.
\]

Yêu cầu bổ sung:

\[
\forall v\in\mathbb Z:\
\operatorname{count}(B,v)=\operatorname{count}(A,v).
\]

Chỉ yêu cầu hai mảng có cùng tập giá trị cũng chưa đủ. Hai mảng \([1,1,2]\) và \([1,2,2]\) có cùng tập giá trị và cùng độ dài, nhưng số lần xuất hiện khác nhau. Sắp xếp cần bảo toàn dữ liệu có tính đến số lần lặp.

### 11.3. Bộ lọc phải khớp mọi nhãn hay một nhãn?

Cho tập nhãn yêu cầu \(Q\), và tập nhãn của tài liệu \(\operatorname{Tags}(d)\).

Khớp mọi nhãn:

\[
\forall q\in Q:\ q\in\operatorname{Tags}(d).
\]

Khớp ít nhất một nhãn:

\[
\exists q\in Q:\ q\in\operatorname{Tags}(d).
\]

Với \(Q=\{a,b\}\), tài liệu chỉ có nhãn \(a\) thỏa điều kiện thứ hai nhưng không thỏa điều kiện thứ nhất.

Khi \(Q=\varnothing\), điều kiện mọi nhãn đúng và điều kiện tồn tại sai. Nếu sản phẩm muốn cách xử lý khác khi người dùng không chọn nhãn, phải đặc tả trường hợp đó riêng. Kết quả logic làm rõ một quyết định thiết kế; nó không tự quyết định ý định của sản phẩm.

## 12. Phản ví dụ có thể chỉ ra lỗi ở đâu?

Khi một phép kiểm tra thất bại, có ít nhất bốn khả năng cần phân biệt:

1. **Cài đặt sai:** hành vi không đáp ứng một đặc tả đúng với yêu cầu.
2. **Đặc tả sai:** công thức diễn đạt khác điều thực sự mong muốn.
3. **Mô hình đầu vào sai:** phép kiểm tra dùng đối tượng ngoài miền hoặc bỏ tiền điều kiện.
4. **Bộ kiểm tra sai:** cách mã hóa mệnh đề hoặc cách lấy trạng thái không chính xác.

Ví dụ, kết quả \(0\) cho \(A=[5],t=5\) bị một bộ kiểm tra yêu cầu \(r>0\) từ chối. Hành vi chương trình có thể hoàn toàn đúng; lỗi nằm ở điều kiện đặc tả hoặc bộ kiểm tra.

Do đó, mỗi báo cáo phản ví dụ nên ghi đủ:

- Đầu vào cụ thể và tiền điều kiện liên quan.
- Kết quả hoặc trạng thái thực tế.
- Điều khoản đặc tả bị vi phạm.
- Một nhân chứng ngắn, chẳng hạn chỉ số \(j<r\) chứa cùng giá trị.

Cách ghi “kết quả sai” không giúp xác định cần sửa thuật toán, công thức hay giả định đầu vào.

## 13. Tính đầy đủ và nhất quán của đặc tả

Một đặc tả có thể được kiểm tra ở hai khía cạnh khác với việc kiểm tra một chương trình:

### Có cho phép kết quả nào không?

Với mọi đầu vào được chấp nhận, cần tồn tại kết quả đáp ứng hậu điều kiện nếu đó là một hàm được yêu cầu xử lý toàn bộ miền:

\[
\forall x\in D:\
P(x)\Rightarrow\exists y:\ Q(x,y).
\]

Nếu không, có một đầu vào hợp lệ mà không chương trình nào có thể trả về kết quả đúng theo đặc tả.

Ví dụ, yêu cầu tìm một chỉ số hợp lệ chứa \(t\) cho mọi mảng mà không cho phép kết quả vắng mặt là không thực hiện được khi mảng không có \(t\).

### Có yêu cầu kết quả duy nhất không?

Một số đặc tả chấp nhận nhiều kết quả. “Trả về một vị trí chứa \(t\)” cho phép nhiều chỉ số khi có phần tử lặp. Điều đó có thể là chủ ý.

Nếu yêu cầu vị trí đầu tiên, cần đúng một kết quả. Ký hiệu \(\exists!y\) diễn đạt “tồn tại duy nhất \(y\)”. Có thể tách thành:

- Có ít nhất một kết quả đáp ứng.
- Nếu hai kết quả đều đáp ứng thì chúng bằng nhau.

Không nên thêm tính duy nhất vào bài toán vốn cho phép nhiều lời giải hợp lệ, cũng không nên bỏ nó khi yêu cầu thực sự cần một lựa chọn xác định.

## 14. Bài tập thực hành

### Bài 1 — Phủ định một đặc tả

Viết phủ định của câu: “Mọi phần tử trong mảng đều khác \(0\).” Nêu một mảng làm nhân chứng cho phủ định.

**Gợi ý.** Phủ định là “tồn tại một chỉ số hợp lệ có giá trị bằng \(0\)”. Mảng \([4,0,2]\) cùng chỉ số \(1\) là một nhân chứng.

### Bài 2 — Tìm phần còn thiếu

Một hàm tìm giá trị nhỏ nhất có hậu điều kiện “kết quả không lớn hơn mọi phần tử của mảng”. Hãy đưa phản ví dụ cho thấy điều kiện này chưa đủ và bổ sung điều kiện còn thiếu.

**Gợi ý.** Với \(A=[2,3]\), kết quả \(-100\) không lớn hơn phần tử nào nhưng không phải giá trị nhỏ nhất trong mảng. Cần yêu cầu kết quả xuất hiện trong mảng và xử lý miền mảng không rỗng.

### Bài 3 — Phân biệt vị trí bất kỳ với vị trí đầu tiên

Cho \(A=[2,7,2]\), \(t=2\). Kết quả \(r=2\) thỏa yêu cầu nào và vi phạm yêu cầu nào?

**Gợi ý.** Nó thỏa “trả về một vị trí chứa \(t\)”, nhưng vi phạm “vị trí đầu tiên”; chỉ số \(0\) là nhân chứng cho vi phạm.

### Bài 4 — Miền rỗng

Một bộ lọc dùng điều kiện “mọi nhãn được yêu cầu đều có trong tài liệu”. Khi tập nhãn yêu cầu rỗng, điều kiện nhận giá trị gì? Nếu muốn không trả tài liệu nào trong trường hợp này, phải viết thêm gì?

**Gợi ý.** Điều kiện phổ quát đúng trên tập rỗng. Có thể yêu cầu thêm \(Q\ne\varnothing\) nếu đó là hành vi sản phẩm đã chọn.

### Bài 5 — Đặc tả loại bỏ trùng

Viết hậu điều kiện cho một hàm trả về các giá trị không lặp từ mảng đầu vào. Trước hết chỉ yêu cầu cùng tập giá trị và không có hai vị trí đầu ra bằng nhau. Sau đó bổ sung yêu cầu giữ thứ tự xuất hiện đầu tiên.

**Gợi ý.** Hai điều kiện đầu chưa quyết định thứ tự. Muốn giữ thứ tự xuất hiện đầu tiên, vị trí xuất hiện đầu tiên trong đầu vào của các giá trị liên tiếp ở đầu ra phải tăng nghiêm ngặt.

### Bài 6 — Phạm vi của bằng chứng

Bạn kiểm tra thành công mọi mảng độ dài không quá \(3\), giá trị thuộc \(\{-1,0,1\}\). Hãy viết một câu kết luận đúng mức và chỉ ra điều chưa được thiết lập.

**Gợi ý.** Kết quả được xác nhận trên miền hữu hạn đã kiểm tra, giả sử quy trình kiểm tra đúng. Chưa có chứng minh cho mảng dài hơn hoặc các giá trị ngoài miền đó.

## 15. Mẫu quy trình thực hành

Khi chuyển một yêu cầu thành đặc tả, có thể dùng trình tự sau:

1. Viết một ví dụ thành công, một ví dụ vắng kết quả và một trường hợp biên.
2. Xác định miền, chỉ số, ký hiệu và các thao tác có thể chưa được định nghĩa.
3. Tách tiền điều kiện khỏi điều cần bảo đảm sau khi thực hiện.
4. Chuyển “mọi”, “có”, “không có”, “đầu tiên”, “đúng một” thành lượng từ hoặc quan hệ chính xác.
5. Viết riêng từng điều khoản của hậu điều kiện, kể cả yêu cầu giữ nguyên dữ liệu.
6. Kiểm tra sự tồn tại của kết quả cho các đầu vào hợp lệ.
7. Phủ định từng điều khoản để xác định dạng phản ví dụ cần tìm.
8. Tìm một nhân chứng nhỏ và xác nhận nó vẫn thỏa tiền điều kiện.
9. Sửa đúng nguồn lỗi, rồi dùng lập luận hoặc bằng chứng phù hợp để xác nhận phạm vi kết quả.

Đặc tả logic và phản ví dụ hỗ trợ nhau: đặc tả cho biết điều gì phải đúng, còn phản ví dụ làm rõ một cách cụ thể điều gì đã sai. Khi miền, lượng từ và điều kiện biên được viết chính xác, việc kiểm tra chương trình trở thành một bài toán có cấu trúc và có thể giải thích được.