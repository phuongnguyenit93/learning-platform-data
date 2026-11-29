# Cấu trúc một chứng minh và nghĩa vụ cần hoàn thành

Một chứng minh là một lập luận có cấu trúc cho thấy kết luận buộc phải đúng khi các giả thiết đã nêu đúng. Nó phải giải thích được vì sao từng bước hợp lệ và vì sao những bước đó đủ để hoàn thành toàn bộ điều cần chứng minh.

Trong khoa học máy tính, yêu cầu này xuất hiện khi lập luận rằng một chương trình trả về kết quả đúng, một vòng lặp kết thúc, một cấu trúc dữ liệu giữ được bất biến hoặc một thuật toán đáp ứng một tính chất cho mọi đầu vào hợp lệ. Chạy thử vài ví dụ giúp phát hiện lỗi, nhưng một chứng minh phải bao quát đúng phạm vi mà phát biểu tuyên bố.

Bài mở đầu của chương **Phương pháp chứng minh** tập trung vào cách đọc đề, chia mục tiêu thành các nghĩa vụ cụ thể và tổ chức lời giải. Đây là nền tảng để tiếp tục học các phương pháp như chứng minh trực tiếp, phản chứng, phản đảo và quy nạp.

## 1. Một chứng minh cần bắt đầu bằng phát biểu rõ ràng

Xét phát biểu:

> Với mọi số nguyên \(n\), nếu \(n\) chẵn thì \(n^2\) chia hết cho 4.

Dạng ký hiệu là:

\[
\forall n\in\mathbb Z,\ Even(n)\rightarrow 4\mid n^2.
\]

Trước khi chứng minh, phải xác định được:

- **Miền:** \(n\) là số nguyên.
- **Giả thiết:** \(n\) chẵn.
- **Kết luận:** \(n^2\) chia hết cho 4.
- **Định nghĩa được dùng:** chẵn nghĩa là bằng \(2k\) với một \(k\in\mathbb Z\); \(4\mid n^2\) nghĩa là \(n^2=4t\) với một \(t\in\mathbb Z\).

Từ đó, câu hỏi “phải chứng minh gì?” trở nên cụ thể: từ giả thiết có một số nguyên \(k\) sao cho \(n=2k\), cần tạo được một số nguyên \(t\) sao cho \(n^2=4t\).

Nếu chưa rõ miền hoặc ý nghĩa của tính chất, một chuỗi biến đổi dài vẫn có thể không giải quyết đúng đề bài.

## 2. Các thành phần của một chứng minh

Một lời giải thường có bốn phần liên hệ với nhau.

### 2.1. Phát biểu và dữ kiện được phép dùng

Phát biểu xác định phạm vi kết luận. Dữ kiện được phép dùng có thể gồm:

- Giả thiết của bài toán.
- Định nghĩa đã thống nhất.
- Các tính chất cơ bản của miền đang xét.
- Định lý hoặc bổ đề đã được chứng minh trước đó.
- Các giả định tạm thời được mở ra đúng theo phương pháp đang sử dụng.

Ví dụ, khi \(k\in\mathbb Z\), ta được dùng \(k^2\in\mathbb Z\). Khi làm việc trên số thực, không được tự áp dụng một tính chất chỉ đúng cho số nguyên như tính chia hết.

### 2.2. Kế hoạch hoặc mục tiêu trung gian

Một kết luận thường cần nhiều bước. Với câu “\(n^2\) chia hết cho 4”, mục tiêu trung gian có thể là đưa \(n^2\) về dạng \(4\) nhân với một số nguyên.

Mục tiêu trung gian giúp định hướng, nhưng chưa phải dữ kiện đã biết. Viết “ta cần có \(n^2=4t\)” không có nghĩa được phép dùng ngay đẳng thức đó để suy luận.

### 2.3. Chuỗi suy luận có căn cứ

Mỗi bước cần được hỗ trợ bởi một lý do: thay thế một biểu thức bằng biểu thức bằng nó, áp dụng định nghĩa, dùng một định lý với đủ điều kiện hoặc suy ra bằng quy tắc logic hợp lệ.

Không phải mọi bước đều cần ghi tên định lý. Tuy nhiên, các bước có điều kiện như chia cho một biểu thức, lấy căn hoặc dùng một định lý tồn tại phải nêu đủ điều kiện cần thiết.

### 2.4. Kết luận khớp với mục tiêu ban đầu

Cuối cùng, cần chỉ ra rằng đối tượng vừa xây dựng hoặc tính chất vừa thu được đáp ứng đúng kết luận. Nếu mục tiêu là “với mọi \(n\)”, phải giải thích rằng \(n\) được chọn tùy ý. Nếu mục tiêu là “đúng một”, phải hoàn thành cả tồn tại lẫn duy nhất.

Ký hiệu \(\square\) hoặc câu “điều phải chứng minh” chỉ đánh dấu kết thúc. Chúng không thay thế những nghĩa vụ còn thiếu.

## 3. Ví dụ hoàn chỉnh và cách đọc từng phần

**Mệnh đề.** Với mọi \(n\in\mathbb Z\), nếu \(n\) chẵn thì \(4\mid n^2\).

**Chứng minh.** Lấy \(n\in\mathbb Z\) tùy ý và giả sử \(n\) chẵn. Theo định nghĩa số chẵn, tồn tại \(k\in\mathbb Z\) sao cho \(n=2k\). Do đó:

\[
n^2=(2k)^2=4k^2.
\]

Vì \(k^2\in\mathbb Z\), ta có \(n^2\) bằng 4 nhân với một số nguyên, nên \(4\mid n^2\). Lập luận áp dụng cho mọi số nguyên chẵn \(n\), do đó mệnh đề được chứng minh. \(\square\)

Các câu trong chứng minh có vai trò khác nhau:

| Phần của lời giải | Nghĩa vụ được hoàn thành |
|---|---|
| Lấy \(n\in\mathbb Z\) tùy ý | Chuẩn bị chứng minh cho mọi \(n\) |
| Giả sử \(n\) chẵn | Mở giả thiết của phép kéo theo |
| Có \(k\in\mathbb Z\) sao cho \(n=2k\) | Khai triển định nghĩa trong giả thiết |
| \(n^2=4k^2\) | Đưa biểu thức về dạng cần có |
| \(k^2\in\mathbb Z\) | Xác nhận nhân chứng thuộc đúng miền |
| Suy ra \(4\mid n^2\) | Áp dụng định nghĩa trong kết luận |
| \(n\) được chọn tùy ý | Hoàn tất phạm vi phổ quát |

Chi tiết \(k^2\in\mathbb Z\) có thể ngắn nhưng có ý nghĩa: nếu hệ số còn lại không được bảo đảm nguyên, chưa thể kết luận tính chia hết.

## 4. Nghĩa vụ chứng minh phụ thuộc vào cấu trúc kết luận

Không có một cách mở đầu duy nhất cho mọi bài. Dạng logic của kết luận cho biết cần hoàn thành những gì.

| Mục tiêu | Nghĩa vụ cần hoàn thành |
|---|---|
| \(P\land Q\) | Chứng minh cả \(P\) và \(Q\) |
| \(P\lor Q\) | Có thể chứng minh một trong hai vế; khi cần, phân trường hợp để mỗi trường hợp suy ra phép tuyển |
| \(P\rightarrow Q\) | Giả sử \(P\), rồi suy ra \(Q\) |
| \(P\leftrightarrow Q\) | Chứng minh \(P\rightarrow Q\) và \(Q\rightarrow P\) |
| \(\forall x\in D,\ P(x)\) | Lấy \(x\) tùy ý trong \(D\), chứng minh \(P(x)\) mà không hạn chế thêm \(x\) |
| \(\exists x\in D,\ P(x)\) | Chỉ ra hoặc lập luận được sự tồn tại của một đối tượng thuộc \(D\) thỏa \(P\) |
| Có đúng một \(x\in D\) thỏa \(P(x)\) | Chứng minh tồn tại và chứng minh không thể có hai đối tượng khác nhau cùng thỏa |
| \(\neg P\) | Chứng minh rằng giả sử \(P\) sẽ dẫn đến mâu thuẫn |

Bảng mô tả những cách triển khai cơ bản. Có thể dùng các tương đương logic hoặc định lý đã biết để đưa mục tiêu về dạng thuận lợi hơn, nhưng các nghĩa vụ logic cuối cùng vẫn phải được đáp ứng.

### 4.1. Kết luận có phép hội: không bỏ quên một vế

Nếu cần chứng minh một hàm là song ánh, phải chứng minh cả đơn ánh và toàn ánh theo định nghĩa đang dùng. Chỉ có đơn ánh chưa đủ kết luận song ánh.

Tương tự, muốn chứng minh một số nguyên “dương và chẵn”, phải kiểm tra cả dấu dương lẫn tính chẵn. Hai tính chất này không tự kéo theo nhau.

### 4.2. Kết luận hai chiều: không nhầm một chiều với tương đương

Với \(P\leftrightarrow Q\), thường nên ghi rõ:

- Chiều thuận: giả sử \(P\), suy ra \(Q\).
- Chiều ngược: giả sử \(Q\), suy ra \(P\).

Một chuỗi biến đổi có thể thay cho hai đoạn riêng nếu mọi bước thực sự tương đương. Nếu một bước chỉ là kéo theo, không được tự đổi ký hiệu \(\Rightarrow\) thành \(\Leftrightarrow\).

Ví dụ, từ \(x=2\) suy ra \(x^2=4\), nhưng từ \(x^2=4\) trên \(\mathbb R\) còn có khả năng \(x=-2\).

## 5. Biến tùy ý và nhân chứng tồn tại

### 5.1. “Tùy ý” khác “chọn một ví dụ thuận tiện”

Để chứng minh:

\[
\forall n\in\mathbb Z,\ P(n),
\]

có thể bắt đầu bằng “Lấy \(n\in\mathbb Z\) tùy ý”. Sau đó, không được tự giả sử \(n=2\) hoặc \(n>0\) nếu những điều đó không có trong đề.

Kiểm tra \(P(1),P(2),P(3)\) mới xử lý ba trường hợp, chưa xử lý mọi số nguyên. Một ví dụ có thể gợi cách chứng minh nhưng không thay thế lập luận tổng quát.

Nếu mục tiêu là \(\forall n>0,\ P(n)\), điều kiện \(n>0\) được phép dùng vì nó thuộc miền giới hạn. Không cần chứng minh cho các số không thuộc miền đó.

### 5.2. Nhân chứng phải có tên, thuộc đúng miền và thỏa tính chất

Để chứng minh:

\[
\exists m\in\mathbb Z,\ m>100,
\]

có thể chọn \(m=101\), kiểm tra \(101\in\mathbb Z\) và \(101>100\).

Với mục tiêu:

\[
\forall n\in\mathbb Z,\ \exists m\in\mathbb Z,\ m>n,
\]

lấy \(n\) tùy ý rồi chọn \(m=n+1\). Cần kiểm tra:

\[
m=n+1\in\mathbb Z,
\qquad
m>n.
\]

Nhân chứng \(m\) được phép phụ thuộc vào \(n\) vì lượng từ \(\exists m\) nằm trong phạm vi của \(\forall n\).

Nếu đề là:

\[
\exists m\in\mathbb Z,\ \forall n\in\mathbb Z,\ m>n,
\]

thì phải có một \(m\) chung cho tất cả \(n\), không thể chọn lại \(m=n+1\) sau mỗi lần thay \(n\). Thực tế phát biểu này sai.

### 5.3. Dùng thông tin tồn tại một cách cẩn thận

Từ “Có \(k\in\mathbb Z\) sao cho \(n=2k\)”, ta có thể đặt tên \(k\) cho một nhân chứng phù hợp. Nhưng không được tự quy định thêm \(k\) dương, bằng 1 hoặc có tính chất chưa được bảo đảm.

Nếu \(a\) và \(b\) đều chẵn, nên viết:

\[
a=2r,\qquad b=2s,\qquad r,s\in\mathbb Z.
\]

Không viết ngay \(a=2k\) và \(b=2k\) với cùng một \(k\), vì điều đó vô tình giả sử \(a=b\).

## 6. Giả định tạm thời và phạm vi sử dụng

Để chứng minh \(P\rightarrow Q\), ta được giả sử \(P\) trong một phần của lập luận. Khi suy ra \(Q\), kết quả thu được là quan hệ điều kiện \(P\rightarrow Q\); không phải \(Q\) đúng vô điều kiện.

Ví dụ:

> Giả sử \(n\) chia hết cho 6. Khi đó \(n=6k=3(2k)\), nên \(n\) chia hết cho 3.

Kết luận là:

\[
6\mid n\rightarrow 3\mid n.
\]

Không được bỏ giả thiết rồi kết luận mọi số nguyên đều chia hết cho 3.

Trong chứng minh chia trường hợp, mỗi nhánh cũng có giả thiết cục bộ. Nếu nhánh thứ nhất giả sử \(x\ge 0\), các kết quả dựa vào giả thiết đó không tự áp dụng cho nhánh \(x<0\).

Một cách kiểm soát tốt là luôn biết tại mỗi bước:

- Những giả thiết nào đang còn hiệu lực?
- Mệnh đề nào đã được chứng minh dưới các giả thiết đó?
- Kết luận cuối cùng còn phụ thuộc vào giả định nào?

Đây cũng là cách đọc các khối điều kiện trong chương trình: thông tin có được trong một nhánh không mặc nhiên đúng ở nhánh khác.

## 7. Chia trường hợp: phải bao phủ toàn bộ miền

Xét mệnh đề:

> Với mọi \(n\in\mathbb Z\), tích \(n(n+1)\) là số chẵn.

**Chứng minh.** Lấy \(n\in\mathbb Z\) tùy ý. Mọi số nguyên hoặc chẵn hoặc lẻ, nên xét hai trường hợp.

- Nếu \(n=2k\) với \(k\in\mathbb Z\), thì \(n(n+1)=2[k(n+1)]\), là số chẵn vì \(k(n+1)\in\mathbb Z\).
- Nếu \(n=2k+1\) với \(k\in\mathbb Z\), thì \(n+1=2(k+1)\), nên \(n(n+1)=2[n(k+1)]\), cũng là số chẵn.

Hai trường hợp bao phủ mọi số nguyên, vì vậy kết luận đúng với mọi \(n\in\mathbb Z\). \(\square\)

Các nghĩa vụ trong cách chia này là:

1. Giải thích vì sao mọi đối tượng đang xét rơi vào ít nhất một trường hợp.
2. Chứng minh cùng kết luận trong từng trường hợp.
3. Không dùng giả thiết của nhánh này để giải quyết nhánh khác.

Các trường hợp không nhất thiết phải rời nhau, nhưng phải đầy đủ. Ví dụ, nếu chia số thực thành “dương” và “âm” thì còn thiếu \(0\). Nếu chia thành “không âm” và “không dương”, miền đã được bao phủ dù \(0\) thuộc cả hai nhánh.

Trong chứng minh trên, tính chất “mọi số nguyên hoặc chẵn hoặc lẻ” là một kết quả được dùng làm nền. Nếu người học chưa có kết quả đó, cần chứng minh hoặc được phép viện dẫn nó từ định lý chia có dư.

## 8. Tồn tại và duy nhất là hai nghĩa vụ riêng

Xét phát biểu:

> Có đúng một số thực \(x\) thỏa \(3x+2=11\).

Một chứng minh đầy đủ có thể chia làm hai phần.

**Tồn tại.** Chọn \(x=3\). Khi đó \(3\cdot3+2=11\), nên có một nghiệm thực.

**Duy nhất.** Giả sử \(y\in\mathbb R\) cũng thỏa \(3y+2=11\). Trừ 2 ở hai vế rồi chia cho \(3\ne0\), ta có \(y=3\). Vì mọi nghiệm đều bằng 3, nghiệm là duy nhất. \(\square\)

Nếu chỉ tìm được \(x=3\), ta mới hoàn thành tồn tại. Nếu chỉ nói “mọi nghiệm phải bằng 3” mà không kiểm tra 3 thực sự là nghiệm, trong các bài phức tạp có thể bỏ sót tồn tại.

Cũng có thể chứng minh duy nhất bằng cách giả sử \(x\) và \(y\) đều là nghiệm rồi suy ra \(x=y\). Cách này chỉ giới hạn số lượng nghiệm nhiều nhất là một; vẫn cần một lập luận tồn tại riêng hoặc một bước đã bảo đảm tồn tại.

## 9. Điều kiện áp dụng của từng phép biến đổi

Một suy luận có thể trông quen thuộc nhưng không hợp lệ nếu thiếu điều kiện.

### 9.1. Chia hoặc khử một thừa số

Từ:

\[
ax=ay,
\]

chỉ được kết luận \(x=y\) khi đã biết \(a\ne0\). Nếu \(a=0\), đẳng thức ban đầu đúng với mọi \(x,y\).

Trước khi chia cho \(x-y\), phải biết \(x\ne y\). Nhiều lập luận sai tạo ra kết quả vô lý vì chia cho một biểu thức thực tế bằng 0.

### 9.2. Bình phương và lấy căn

Trên số thực:

\[
x=y\Rightarrow x^2=y^2,
\]

nhưng chiều ngược lại không luôn đúng. Tương tự, \(\sqrt{x^2}=|x|\), không phải luôn bằng \(x\).

Khi bình phương một phương trình để tìm nghiệm, có thể thu được ứng viên không thỏa phương trình gốc. Khi chứng minh tương đương, phải kiểm tra đủ điều kiện để giữ cả hai chiều.

### 9.3. Bất đẳng thức

Khi nhân hoặc chia một bất đẳng thức với số âm, phải đổi chiều. Nếu chưa biết dấu của biểu thức nhân hoặc chia, cần xác định dấu hoặc chia trường hợp.

Từ \(a<b\), không được tự kết luận \(ac<bc\) khi chưa biết \(c>0\). Nếu \(c=0\), hai tích bằng nhau; nếu \(c<0\), chiều bất đẳng thức đảo lại.

### 9.4. Dùng một định lý

Một định lý thường có giả thiết riêng. Trước khi áp dụng, cần nối từng giả thiết đó với thông tin đang có. Viện dẫn đúng tên định lý nhưng thiếu điều kiện áp dụng vẫn để lại một khoảng trống trong chứng minh.

## 10. Từ chứng minh toán học đến nghĩa vụ của chương trình

Một đặc tả chương trình thường gồm:

- **Tiền điều kiện** \(Pre\): đầu vào hoặc trạng thái ban đầu được phép.
- **Hậu điều kiện** \(Post\): quan hệ giữa đầu vào, đầu ra và trạng thái sau khi thực hiện.
- **Mô hình thực thi:** cách hiểu kiểu dữ liệu, phép toán và sự thay đổi trạng thái.

Một ký hiệu thường dùng là:

\[
\{Pre\}\ C\ \{Post\},
\]

trong đó \(C\) là đoạn chương trình.

Cần phân biệt hai loại kết luận:

- **Tính đúng đắn bộ phận:** nếu bắt đầu trong trạng thái thỏa \(Pre\) và chương trình kết thúc, thì trạng thái cuối thỏa \(Post\).
- **Tính đúng đắn toàn phần:** ngoài tính đúng đắn bộ phận, chương trình còn được bảo đảm kết thúc với mọi đầu vào thỏa \(Pre\).

Một chương trình lặp vô hạn không trả về kết quả sai, nhưng cũng không đáp ứng yêu cầu phải trả về kết quả. Vì thế, chứng minh hậu điều kiện khi kết thúc chưa tự chứng minh sự kết thúc.

## 11. Ví dụ: chứng minh hàm tìm phần tử bằng 0

Xét hàm Java:

```java
static boolean containsZero(int[] values) {
    int i = 0;
    while (i < values.length) {
        if (values[i] == 0) {
            return true;
        }
        i++;
    }
    return false;
}
```

### 11.1. Phát biểu cần chứng minh

Tiền điều kiện: `values != null`. Giả sử độ dài và các phần tử của mảng không bị thay đổi bởi tác nhân khác trong thời gian hàm chạy.

Đặt \(n=\text{values.length}\). Hậu điều kiện là:

\[
result=\texttt{true}
\quad\leftrightarrow\quad
\exists j\in\mathbb Z,\ 0\le j<n\land values[j]=0.
\]

Phát biểu hai chiều đòi hỏi kết quả `true` đúng khi và chỉ khi có phần tử bằng 0. Hàm luôn trả về `true` sẽ thỏa một chiều “nếu có phần tử 0 thì trả về true”, nhưng không đáp ứng toàn bộ đặc tả.

### 11.2. Chọn bất biến vòng lặp

Tại đầu mỗi lần kiểm tra điều kiện `while`, dùng bất biến:

\[
0\le i\le n
\quad\land\quad
\forall j\in\mathbb Z,\ 0\le j<i\rightarrow values[j]\ne0.
\]

Ý nghĩa: chỉ số \(i\) hợp lệ theo giới hạn đã nêu, và mọi phần tử đứng trước \(i\) đều đã được kiểm tra là khác 0.

Bất biến không khẳng định gì về các phần tử từ \(i\) trở đi. Chúng chưa được kiểm tra.

### 11.3. Nghĩa vụ khởi tạo

Ban đầu \(i=0\). Vì độ dài mảng không âm, \(0\le i\le n\).

Không có chỉ số nguyên \(j\) thỏa \(0\le j<0\), nên mệnh đề về đoạn đã kiểm tra đúng trên miền rỗng. Bất biến đúng trước lần lặp đầu tiên.

### 11.4. Nghĩa vụ an toàn và bảo toàn

Giả sử bất biến đúng và điều kiện vòng lặp \(i<n\) đúng. Khi kết hợp với \(i\ge0\), ta có:

\[
0\le i<n,
\]

nên truy cập `values[i]` nằm trong giới hạn mảng.

Nếu `values[i] == 0`, hàm trả về ngay và nhánh này được xử lý bằng nghĩa vụ hậu điều kiện bên dưới.

Nếu `values[i] != 0`, mọi vị trí trước \(i\) vốn khác 0, và vị trí \(i\) cũng khác 0. Sau `i++`, mọi vị trí trước giá trị mới của \(i\) đều khác 0. Giá trị mới vẫn không vượt \(n\). Vì vậy bất biến được bảo toàn cho lần kiểm tra tiếp theo.

Phép tăng cũng không gây tràn `int`: trước khi tăng, \(i<n\), mà độ dài mảng được biểu diễn bằng một giá trị `int` không âm, nên giá trị sau tăng nhiều nhất bằng \(n\).

### 11.5. Nghĩa vụ khi trả về sớm

Nếu hàm trả về `true`, nhánh đó đã kiểm tra được \(values[i]=0\) với \(0\le i<n\). Chọn \(j=i\) làm nhân chứng, suy ra tồn tại phần tử bằng 0.

Đây là một đường thoát riêng. Chỉ chứng minh điều xảy ra sau vòng lặp sẽ bỏ sót đường trả về sớm này.

### 11.6. Nghĩa vụ khi vòng lặp kết thúc bình thường

Nếu vòng lặp kết thúc do điều kiện sai, ta có \(i\ge n\). Kết hợp với bất biến \(i\le n\), suy ra \(i=n\).

Bất biến lúc này cho biết mọi chỉ số \(0\le j<n\) đều có \(values[j]\ne0\). Không tồn tại phần tử bằng 0, nên trả về `false` là đúng.

Hai đường trả về bao phủ mọi cách hàm kết thúc. Trên mỗi đường, kết quả đáp ứng hậu điều kiện tương ứng, do đó có tính đúng đắn bộ phận.

### 11.7. Nghĩa vụ kết thúc

Dùng đại lượng giảm:

\[
V=n-i.
\]

Ở đầu mỗi lần lặp, \(V\) là số nguyên không âm. Nếu vòng lặp tiếp tục mà chưa trả về, `i++` làm \(V\) giảm đúng 1. Không có dãy số nguyên không âm giảm nghiêm ngặt kéo dài vô hạn.

Mỗi thao tác trong thân lặp đều kết thúc; vì vậy vòng lặp sẽ thoát hoặc hàm sẽ trả về sớm. Hàm kết thúc trên mọi đầu vào thỏa tiền điều kiện. Kết hợp với phần trước, hàm có tính đúng đắn toàn phần theo mô hình đã nêu.

Ví dụ này cho thấy một chứng minh chương trình có nhiều nghĩa vụ: khởi tạo bất biến, bảo toàn bất biến, an toàn truy cập, xử lý từng đường thoát và kết thúc. Đặt tên bất biến chưa đồng nghĩa đã chứng minh các nghĩa vụ ấy.

## 12. Phân biệt chứng minh, kiểm tra ví dụ và phản ví dụ

### 12.1. Ví dụ hỗ trợ khám phá

Thử \(n=1,2,3\) với biểu thức \(n(n+1)\) cho kết quả chẵn có thể gợi dự đoán. Tuy nhiên, ba phép tính chưa bao phủ mọi số nguyên.

Tương tự, một bộ kiểm thử thành công cung cấp thông tin về những đầu vào đã chạy. Nếu miền còn trường hợp chưa kiểm tra, kết quả đó chưa tự chứng minh tính đúng trên toàn miền.

### 12.2. Một phản ví dụ đủ bác bỏ mệnh đề phổ quát

Phát biểu:

> Nếu \(a+b\) chẵn thì cả \(a\) và \(b\) đều chẵn.

sai trên \(\mathbb Z\), vì \(a=b=1\) làm tổng chẵn nhưng cả hai số đều lẻ.

Khi phát biểu sai, nhiệm vụ hợp lý là nêu phản ví dụ hoặc sửa phát biểu, không cố tạo ra một chuỗi suy luận dẫn đến kết luận sai.

### 12.3. Chứng minh bằng kiểm tra toàn bộ cần phạm vi hữu hạn rõ ràng

Nếu miền thực sự hữu hạn và đã kiểm tra đúng mọi trường hợp, cách kiểm tra toàn bộ có thể hoàn thành một chứng minh cho miền đó. Nghĩa vụ lúc này là bảo đảm danh sách trường hợp đầy đủ và việc kiểm tra đáng tin cậy.

Chẳng hạn, chứng minh một tính chất cho mọi số nguyên từ 0 đến 9 có thể thực hiện bằng mười trường hợp. Kết quả ấy không tự mở rộng thành chứng minh cho mọi số nguyên không âm.

## 13. Những khoảng trống thường gặp

### 13.1. Dùng điều cần chứng minh làm giả thiết

Nếu cần chứng minh \(P\), bắt đầu bằng “vì \(P\) đúng nên…” là lập luận vòng tròn, trừ khi đang thực hiện một cấu trúc giả định tạm thời hợp lệ với mục tiêu khác, chẳng hạn suy ra mâu thuẫn để chứng minh \(\neg P\).

Khi đi từ kết luận để tìm hướng giải, những phép biến đổi đó mới là quá trình khám phá. Bản chứng minh cuối phải nêu được các bước hợp lệ từ dữ kiện được phép dùng, hoặc giải thích rõ các tương đương có thể đảo chiều.

### 13.2. Giả sử thêm một trường hợp thuận tiện

Đề cho \(n\in\mathbb Z\) nhưng lời giải chỉ xử lý \(n>0\) sẽ bỏ sót số 0 và số âm. Có thể chia trường hợp hoặc chứng minh một lập luận chung, nhưng không được lặng lẽ thu hẹp miền.

### 13.3. Bỏ qua một chiều hoặc một nhánh

Một nửa của tương đương chưa chứng minh tương đương. Một nhánh của phép chia trường hợp chưa bao phủ toàn miền. Một đường trả về đúng chưa đủ chứng minh toàn bộ hàm đúng.

### 13.4. Tạo nhân chứng nhưng không kiểm tra

Chọn \(x\) rồi khẳng định “đó là đối tượng cần tìm” chưa đủ nếu chưa biết \(x\) thuộc đúng miền và thỏa mọi điều kiện. Với thuật toán xây dựng kết quả, nghĩa vụ này còn bao gồm việc đối tượng thực sự được tạo ra và biểu diễn hợp lệ trong mô hình chương trình.

### 13.5. Nhầm “chưa có phản ví dụ” với “đã chứng minh”

Không tìm thấy lỗi trong thời gian đã thử không suy ra không tồn tại lỗi. Ngược lại, một chứng minh có khoảng trống cũng chưa tự cho thấy phát biểu sai; cần phân biệt chất lượng lập luận với giá trị chân lý của phát biểu.

## 14. Cách lập một bảng nghĩa vụ trước khi viết

Với bài toán mới, có thể ghi ngắn gọn:

| Câu hỏi | Nội dung cần xác định |
|---|---|
| Phát biểu chính xác là gì? | Miền, giả thiết, kết luận và lượng từ |
| Định nghĩa nào xuất hiện trong đề? | Dạng có thể khai triển để suy luận |
| Kết luận tách thành mấy phần? | Hai chiều, nhiều tính chất, tồn tại và duy nhất |
| Có cần chia trường hợp không? | Các trường hợp bao phủ toàn miền |
| Có đối tượng cần xây dựng không? | Nhân chứng và điều kiện hợp lệ |
| Có phép biến đổi có điều kiện không? | Khác 0, dấu, miền xác định, điều kiện của định lý |
| Giả định tạm thời nào đang được dùng? | Phạm vi và thời điểm kết thúc của từng giả định |
| Nếu là chương trình, đã xử lý gì? | Tiền điều kiện, bất biến, mọi đường thoát và sự kết thúc |

Không nhất thiết đưa nguyên bảng vào lời giải cuối. Mục đích là tránh viết dài mà chưa biết phần nào còn thiếu.

## 15. Bài tập tự kiểm tra

### Bài 1: Tách nghĩa vụ từ lượng từ

Cần chứng minh:

\[
\forall a,b\in\mathbb Z,\
\bigl(Even(a)\land Even(b)\bigr)\rightarrow Even(a+b).
\]

Hãy nêu cấu trúc chứng minh và hoàn thành nó.

**Lời giải:** Lấy \(a,b\in\mathbb Z\) tùy ý và giả sử cả hai chẵn. Có \(r,s\in\mathbb Z\) sao cho \(a=2r\), \(b=2s\). Khi đó:

\[
a+b=2r+2s=2(r+s).
\]

Vì \(r+s\in\mathbb Z\), tổng chẵn. Hai biến nhân chứng được chọn riêng, và lập luận không giới hạn \(a,b\) ngoài giả thiết đã cho.

### Bài 2: Nghĩa vụ duy nhất bị thiếu

Một lời giải nói: “Phương trình \(x^2=4\) có đúng một nghiệm nguyên vì \(x=2\) là nghiệm”. Lời giải thiếu gì?

**Lời giải:** Việc thay \(x=2\) mới chứng minh tồn tại. Tính duy nhất chưa được chứng minh và thực tế sai, vì \(x=-2\) cũng là nghiệm nguyên. Hai nghiệm khác nhau bác bỏ yêu cầu “đúng một”.

### Bài 3: Điều kiện của phép khử

Từ \(x^2=x\), một người chia hai vế cho \(x\) rồi kết luận \(x=1\). Sai sót ở đâu?

**Lời giải:** Chưa biết \(x\ne0\). Trên \(\mathbb R\), cần xét \(x=0\) hoặc \(x\ne0\). Trường hợp thứ hai cho \(x=1\). Cả 0 và 1 đều thỏa phương trình gốc.

### Bài 4: Bất biến chưa đủ cho kết thúc

Một vòng lặp giữ bất biến “\(i\ge0\)” và được chứng minh rằng nếu thoát thì kết quả đúng. Có thể kết luận tính đúng đắn toàn phần chưa?

**Lời giải:** Chưa. Cần chứng minh vòng lặp kết thúc, chẳng hạn bằng một đại lượng thuộc tập có thứ tự giảm phù hợp và giảm nghiêm ngặt ở mỗi bước tiếp tục. Bất biến mô tả tính chất được giữ lại, không tự bảo đảm có tiến triển đến điểm dừng.

### Bài 5: Nhân chứng phụ thuộc

Với mục tiêu \(\forall n\in\mathbb Z,\exists m\in\mathbb Z,m>n\), vì sao chọn \(m=n+1\) hợp lệ nhưng chọn một hằng số 100 không giải quyết toàn bộ đề?

**Lời giải:** \(m=n+1\) là số nguyên và lớn hơn \(n\) với mọi \(n\). Hằng số 100 không lớn hơn những \(n\ge100\). Đề cho phép nhân chứng phụ thuộc vào \(n\), nhưng vẫn đòi lựa chọn đó làm tính chất đúng với mọi \(n\) trong miền.

## 16. Tiêu chí của một lời giải hoàn chỉnh

Một lời giải hoàn chỉnh làm người đọc xác định được giả thiết đang dùng, mục tiêu đang giải quyết và căn cứ của các bước quan trọng. Nó bao phủ đúng miền và đủ mọi phần của kết luận, đồng thời giải quyết các điều kiện phát sinh từ phương pháp đã chọn.

Độ dài không quyết định mức độ đầy đủ. Một chứng minh ngắn có thể chặt chẽ nếu mọi nghĩa vụ đều rõ; một lời giải dài vẫn có thể thiếu một chiều, một trường hợp biên hoặc một điều kiện khác 0. Thói quen hữu ích là luôn hỏi: “Từ những gì đã có, nghĩa vụ nào đã hoàn thành và nghĩa vụ nào còn lại?”