# Phân hoạch và các lớp không giao nhau

Chia người dùng theo một mã khu vực duy nhất có thể tạo ra những nhóm không chồng lấn và bao phủ toàn bộ hệ thống. Chia người dùng theo các sở thích thường không có tính chất ấy: một người có thể xuất hiện trong nhiều nhóm. Cả hai đều là cách tạo các tập con, nhưng chỉ cách thỏa những điều kiện cụ thể mới là một **phân hoạch**.

Bài học thuộc chương **Tập hợp**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ định nghĩa phân hoạch, kiểm tra các lớp không giao nhau, xây dựng phân hoạch bằng khóa phân loại và liên hệ với các lớp tương đương. Những ý tưởng này hỗ trợ mô hình hóa dữ liệu, phân chia không gian trạng thái và chia phạm vi công việc thành các phần rõ ràng.

## 1. Một họ tập con dùng để chia một tập

Cho tập \(S\). Một họ các tập con của \(S\) có thể viết:

\[
\mathcal P=\{B_1,B_2,\ldots\}.
\]

Mỗi \(B_i\) được gọi là một **khối** hoặc **lớp**. Trong bài học, đây là các nhóm phần tử, không phải lớp theo nghĩa `class` của lập trình hướng đối tượng.

Để \(\mathcal P\) là một phân hoạch của \(S\), phải thỏa ba điều kiện:

1. Mỗi khối không rỗng.
2. Các khối khác nhau không giao nhau.
3. Hợp của tất cả các khối bằng \(S\).

Viết chính xác:

\[
\forall B\in\mathcal P,\quad B\subseteq S\text{ và }B\ne\varnothing,
\]

\[
\forall B,C\in\mathcal P,\quad B\ne C\to B\cap C=\varnothing,
\]

\[
\bigcup_{B\in\mathcal P}B=S.
\]

Điều kiện thứ hai gọi là **rời nhau từng đôi**. Nó nói về mọi cặp khối khác nhau.

## 2. Ví dụ đầu tiên

Cho:

\[
S=\{1,2,3,4,5,6\},
\]

\[
\mathcal P=\{\{1,4\},\{2,5\},\{3,6\}\}.
\]

Kiểm tra:

- Mỗi khối có hai phần tử, nên không rỗng.
- Không số nào xuất hiện ở hai khối khác nhau.
- Hợp ba khối là toàn bộ \(S\).

Vậy \(\mathcal P\) là một phân hoạch của \(S\).

Có thể nhìn qua bảng gán khối:

| Phần tử | Khối chứa phần tử |
|---|---|
| \(1\) | \(\{1,4\}\) |
| \(2\) | \(\{2,5\}\) |
| \(3\) | \(\{3,6\}\) |
| \(4\) | \(\{1,4\}\) |
| \(5\) | \(\{2,5\}\) |
| \(6\) | \(\{3,6\}\) |

Thứ tự liệt kê các khối không quan trọng. Đổi tên hoặc đổi vị trí các khối trong cách trình bày không đổi phân hoạch, miễn tập các khối vẫn như cũ.

## 3. Cách hiểu tương đương: mỗi phần tử thuộc đúng một khối

Ba điều kiện của phân hoạch tương đương với yêu cầu:

- Các khối là những tập con không rỗng của \(S\).
- Mỗi \(x\in S\) thuộc **đúng một** khối trong \(\mathcal P\).

Ký hiệu:

\[
\forall x\in S\;\exists!B\in\mathcal P,\quad x\in B.
\]

Dấu \(\exists!\) nghĩa là tồn tại duy nhất.

### 3.1. Điều kiện bao phủ cho sự tồn tại

Vì hợp các khối bằng \(S\), mỗi \(x\in S\) phải xuất hiện trong ít nhất một khối.

### 3.2. Rời nhau từng đôi cho tính duy nhất

Nếu \(x\in B\) và \(x\in C\), thì \(x\in B\cap C\). Khi hai khối khác nhau, giao phải rỗng, nên tình huống đó không thể xảy ra. Vì vậy \(B=C\).

### 3.3. Vì sao vẫn cần loại khối rỗng?

Thêm một khối rỗng không làm phần tử nào thuộc nhiều hơn một khối và cũng không làm thay đổi hợp. Nhưng theo định nghĩa phân hoạch đang dùng, khối phải đại diện cho một nhóm thực sự có phần tử, nên khối rỗng bị loại.

Ví dụ:

\[
\{\{1\},\{2\},\varnothing\}
\]

không phải một phân hoạch của \(\{1,2\}\) theo định nghĩa này, dù mỗi phần tử thuộc đúng một khối không rỗng.

## 4. Ba kiểu không phải phân hoạch

Cho \(S=\{1,2,3,4\}\).

### 4.1. Bao phủ nhưng chồng lấn

\[
\mathcal A=\{\{1,2\},\{2,3,4\}\}.
\]

Hợp bằng \(S\), nhưng \(2\) thuộc cả hai khối. Điều kiện rời nhau từng đôi sai.

### 4.2. Rời nhau nhưng bỏ sót

\[
\mathcal B=\{\{1\},\{2,3\}\}.
\]

Hai khối rời nhau và không rỗng, nhưng phần tử \(4\) không thuộc khối nào. Điều kiện bao phủ sai.

### 4.3. Có khối rỗng

\[
\mathcal C=\{\{1,2\},\{3,4\},\varnothing\}.
\]

Hai nhóm có dữ liệu đã chia đúng \(S\), nhưng cả họ vẫn chứa một khối rỗng, không đáp ứng định nghĩa phân hoạch.

| Họ tập con | Không rỗng ở từng khối | Rời nhau từng đôi | Bao phủ \(S\) | Phân hoạch |
|---|---|---|---|---|
| \(\{\{1,2\},\{3,4\}\}\) | Có | Có | Có | Có |
| \(\mathcal A\) | Có | Không | Có | Không |
| \(\mathcal B\) | Có | Có | Không | Không |
| \(\mathcal C\) | Không | Có | Có | Không |

Ba điều kiện có vai trò riêng. Không nên dùng một điều kiện để thay cho các điều kiện còn lại.

## 5. Giao của cả họ rỗng chưa đủ để rời nhau từng đôi

Xét:

\[
A=\{1,2\},
\qquad
B=\{2,3\},
\qquad
C=\{1,3\}.
\]

Ta có:

\[
A\cap B\cap C=\varnothing,
\]

vì không phần tử nào có mặt trong cả ba tập.

Nhưng:

\[
A\cap B=\{2\},
\qquad
A\cap C=\{1\},
\qquad
B\cap C=\{3\}.
\]

Mỗi cặp đều giao nhau. Họ \(\{A,B,C\}\) không phải phân hoạch của \(\{1,2,3\}\).

Điều kiện cần là không có phần tử nào thuộc **hai khối khác nhau**, chứ không chỉ là không có phần tử nào thuộc tất cả các khối cùng lúc.

## 6. Những trường hợp biên

### 6.1. Phân hoạch chỉ có một khối

Nếu \(S\ne\varnothing\), thì:

\[
\{S\}
\]

là một phân hoạch của \(S\). Nó không chia nhỏ tập ban đầu nhưng vẫn thỏa định nghĩa.

### 6.2. Phân hoạch thành các tập một phần tử

Với mọi tập \(S\), họ:

\[
\{\{x\}\mid x\in S\}
\]

là một phân hoạch. Mỗi phần tử có một khối riêng.

Với \(S\) hữu hạn có \(n>0\) phần tử, phân hoạch này có \(n\) khối.

### 6.3. Phân hoạch của tập rỗng

Theo quy ước của bài học, phân hoạch của \(\varnothing\) là **họ rỗng**:

\[
\mathcal P=\varnothing.
\]

Không có khối nào vi phạm điều kiện không rỗng hoặc rời nhau; hợp của họ rỗng là \(\varnothing\).

Phải phân biệt:

\[
\varnothing
\qquad\text{và}\qquad
\{\varnothing\}.
\]

Họ thứ nhất không có khối, phù hợp khi tập cần phân hoạch rỗng. Họ thứ hai có một khối rỗng, vi phạm định nghĩa.

## 7. Xây dựng phân hoạch bằng một khóa phân loại

Cho một hàm:

\[
f:S\to K.
\]

Mỗi phần tử \(x\in S\) được gán đúng một khóa \(f(x)\in K\). Với mỗi khóa thực sự xuất hiện, tạo khối:

\[
B_k=\{x\in S\mid f(x)=k\}.
\]

Họ các khối không rỗng:

\[
\mathcal P_f=\{B_k\mid k\in f(S)\}
\]

là một phân hoạch của \(S\).

### 7.1. Vì sao các điều kiện được bảo đảm?

- \(k\in f(S)\) nghĩa là có phần tử nhận khóa \(k\), nên \(B_k\ne\varnothing\).
- Một phần tử không thể có đồng thời hai giá trị khóa khác nhau, nên hai khối ứng với hai khóa khác nhau rời nhau.
- Mỗi \(x\in S\) có một khóa \(f(x)\), nên thuộc khối tương ứng. Vì vậy các khối bao phủ \(S\).

Nếu tạo nhóm cho **mọi** \(k\in K\), một số nhóm có thể rỗng vì khóa không xuất hiện. Muốn thu được phân hoạch theo định nghĩa, chỉ giữ các nhóm không rỗng.

### 7.2. Ví dụ nhóm theo mã khu vực

Mỗi người dùng có đúng một mã khu vực đã xác định. Các nhóm người dùng theo mã khu vực tạo thành phân hoạch nếu mọi người dùng đều được gán mã và chỉ giữ nhóm thực sự có người.

Nếu một người được gắn nhiều nhãn sở thích, nhóm theo từng sở thích có thể chồng lấn. Đó là một họ nhóm hữu ích nhưng chưa phải phân hoạch. Cần giữ đúng sự khác biệt giữa một khóa duy nhất và một tập nhãn có thể có nhiều phần tử.

## 8. Ví dụ số học: các lớp theo số dư

Chia tập số nguyên \(\mathbb Z\) thành ba khối:

\[
B_0=\{3q\mid q\in\mathbb Z\},
\]

\[
B_1=\{3q+1\mid q\in\mathbb Z\},
\]

\[
B_2=\{3q+2\mid q\in\mathbb Z\}.
\]

Đây là các số có số dư \(0,1,2\) khi chia cho \(3\), với số dư được chọn trong \(\{0,1,2\}\).

- Mỗi khối không rỗng: \(0\in B_0\), \(1\in B_1\), \(2\in B_2\).
- Mỗi số nguyên có đúng một số dư trong ba giá trị đó, nên hợp ba khối bằng \(\mathbb Z\).
- Tính duy nhất của số dư bảo đảm ba khối rời nhau từng đôi.

Ví dụ, \(-1\in B_2\) vì:

\[
-1=3(-1)+2.
\]

Một phân hoạch có thể gồm các khối vô hạn. Khái niệm không chỉ áp dụng cho tập hữu hạn hoặc những nhóm có thể liệt kê hết.

## 9. Liên hệ với quan hệ tương đương

Một quan hệ \(\sim\) trên \(S\) được gọi là tương đương nếu có:

- Phản xạ: \(x\sim x\) với mọi \(x\in S\).
- Đối xứng: \(x\sim y\Rightarrow y\sim x\).
- Bắc cầu: \(x\sim y\land y\sim z\Rightarrow x\sim z\).

### 9.1. Từ phân hoạch đến quan hệ tương đương

Cho phân hoạch \(\mathcal P\), định nghĩa:

\[
x\sim y
\iff
\text{có một khối }B\in\mathcal P\text{ chứa cả }x\text{ và }y.
\]

Quan hệ này là tương đương:

1. Mỗi \(x\) thuộc một khối, nên \(x\sim x\).
2. Nếu một khối chứa \(x,y\), nó cũng chứa \(y,x\), nên đối xứng.
3. Nếu \(x,y\) cùng khối \(B\), còn \(y,z\) cùng khối \(C\), thì \(y\in B\cap C\). Hai khối giao nhau phải là cùng khối, nên \(B=C\). Vậy \(x,z\) cùng khối, cho tính bắc cầu.

### 9.2. Từ quan hệ tương đương đến phân hoạch

Với \(x\in S\), lớp tương đương của \(x\) là:

\[
[x]=\{y\in S\mid y\sim x\}.
\]

Các lớp tương đương phân biệt tạo thành một phân hoạch:

- Phản xạ cho \(x\in[x]\), nên lớp không rỗng.
- Mỗi phần tử nằm trong lớp của chính nó, nên các lớp bao phủ \(S\).
- Hai lớp tương đương hoặc bằng nhau hoặc rời nhau. Nếu chúng có một phần tử chung, đối xứng và bắc cầu cho phép suy ra mọi phần tử của lớp này cũng thuộc lớp kia và ngược lại.

Vì vậy, phân hoạch và quan hệ tương đương là hai cách mô tả cùng một sự phân nhóm: một cách nêu các khối, cách kia nêu điều kiện để hai phần tử cùng khối.

### 9.3. Ví dụ khóa phân loại

Với hàm \(f:S\to K\), đặt:

\[
x\sim y\iff f(x)=f(y).
\]

Bằng nhau của khóa có tính phản xạ, đối xứng và bắc cầu. Các lớp tương đương chính là các nhóm không rỗng theo khóa.

## 10. Đếm phần tử qua các khối hữu hạn

Nếu \(S\) hữu hạn và \(\mathcal P=\{B_1,\ldots,B_k\}\) là phân hoạch của \(S\), thì:

\[
\boxed{|S|=\sum_{i=1}^{k}|B_i|.}
\]

Mỗi phần tử được đếm đúng một lần: không bỏ sót nhờ bao phủ, không đếm lặp nhờ rời nhau từng đôi.

Nếu \(|S|=n>0\), số khối thỏa:

\[
1\le k\le n,
\]

vì cần có khối để bao phủ \(S\) và mỗi khối chứa ít nhất một phần tử.

### 10.1. Đếm đúng tổng chưa đủ chứng minh phân hoạch

Cho:

\[
S=\{1,2,3,4\},
\qquad
B_1=\{1,2\},
\qquad
B_2=\{2,3\}.
\]

Ta có \(|B_1|+|B_2|=4=|S|\), nhưng \(2\) bị đếm hai lần và \(4\) bị bỏ sót. Đây không phải phân hoạch.

Công thức đếm là hệ quả của cấu trúc phân hoạch. Chỉ kiểm tra một đẳng thức số lượng không thay thế việc kiểm tra cấu trúc ấy.

### 10.2. Phân hoạch không có nghĩa là chia đều

Một khối có thể chứa phần lớn phần tử, các khối còn lại rất nhỏ. Muốn các nhóm cân bằng kích thước, phải đặt thêm yêu cầu. Ba điều kiện của phân hoạch không tự bảo đảm tính cân bằng.

## 11. Phân hoạch mịn hơn và việc kết hợp hai cách phân loại

Cho hai phân hoạch \(\mathcal P,\mathcal Q\) của cùng tập \(S\). Nói \(\mathcal P\) **mịn hơn** \(\mathcal Q\) khi mỗi khối của \(\mathcal P\) nằm trọn trong một khối của \(\mathcal Q\):

\[
\forall B\in\mathcal P\;\exists C\in\mathcal Q,
\quad B\subseteq C.
\]

Ví dụ, phân nhóm người dùng theo cặp `(khu vực, vai trò)` mịn hơn phân nhóm chỉ theo khu vực. Mỗi nhóm nhỏ vẫn thuộc đúng một khu vực.

Từ hai phân hoạch, có thể tạo phân hoạch chung:

\[
\mathcal R=
\{B\cap C\mid B\in\mathcal P,\ C\in\mathcal Q,\ B\cap C\ne\varnothing\}.
\]

Mỗi phần tử thuộc đúng một khối của \(\mathcal P\) và đúng một khối của \(\mathcal Q\), nên thuộc đúng một giao tương ứng. Loại các giao rỗng bảo đảm mọi khối của \(\mathcal R\) không rỗng.

Phân hoạch mới mịn hơn cả hai phân hoạch ban đầu. Đây là cách mô hình hóa việc chia nhóm đồng thời theo hai thuộc tính.

## 12. Kiểm tra một phân hoạch hữu hạn bằng thuật toán

Giả sử \(S\) hữu hạn và `blocks` là một họ hữu hạn các tập. Có thể kiểm tra:

```text
function is_partition(S, blocks):
    seen = empty set

    for each B in blocks:
        if B is empty:
            return false

        for each x in B:
            if x is not in S:
                return false
            if x is in seen:
                return false
            add x to seen

    return seen == S
```

Ý nghĩa:

- `B is empty` kiểm tra điều kiện khối không rỗng.
- `x is not in S` loại phần tử nằm ngoài tập cần phân hoạch.
- `x is in seen` phát hiện một phần tử xuất hiện ở hai khối khác nhau.
- `seen == S` kiểm tra không bỏ sót phần tử.

Ở đây mỗi `B` là tập nên không có phần tử lặp bên trong nó, và `blocks` được hiểu là họ các khối phân biệt. Nếu đầu vào thực tế là danh sách các nhãn nhóm hoặc danh sách có dữ liệu lặp, cần làm rõ cách chuyển sang mô hình tập hợp trước khi áp dụng đặc tả.

Với \(S=\varnothing\) và họ khối rỗng, thuật toán trả Đúng. Với họ chứa một khối rỗng, nó trả Sai, phù hợp quy ước đã chọn.

## 13. Ứng dụng vào phân chia dữ liệu và công việc

Một phân hoạch của tập bản ghi cho phép giao từng khối làm một phạm vi xử lý riêng:

- Bao phủ bảo đảm mọi bản ghi nằm trong một phạm vi.
- Rời nhau từng đôi bảo đảm các phạm vi không chứa chung bản ghi.
- Khối không rỗng tránh đưa nhóm không có dữ liệu vào họ phân hoạch.

Những điều kiện này mô tả cách chia miền dữ liệu. Việc các tác vụ thực thi thành công, có được chạy lại hay có hoàn thành hay không thuộc về hợp đồng thực thi riêng.

Khi một bản ghi có thể thuộc nhiều nhãn phân loại, các nhóm theo nhãn có thể chồng lấn. Nếu cần một phân hoạch để chia việc, có thể chọn một khóa duy nhất hoặc dùng cả tập nhãn như một giá trị khóa hoàn chỉnh. Điều quan trọng là mỗi phần tử được ánh xạ đến đúng một giá trị khóa theo quy tắc đã định.

## 14. Những nhầm lẫn thường gặp

### 14.1. Chỉ kiểm tra hợp bằng tập ban đầu

Bao phủ chưa loại trừ chồng lấn. Cần kiểm tra mỗi cặp khối khác nhau.

### 14.2. Chỉ kiểm tra giao của tất cả các khối

Giao toàn họ rỗng không bảo đảm rời nhau từng đôi. Ba tập có thể giao nhau từng đôi nhưng không có phần tử chung cho cả ba.

### 14.3. Cho phép một phần tử không thuộc khối nào

Điều đó vi phạm bao phủ. Nếu một khóa chưa xác định, quy tắc phân nhóm cần nêu rõ cách xử lý để vẫn bao phủ miền muốn phân hoạch.

### 14.4. Giữ các nhóm rỗng như những khối của phân hoạch

Có thể giữ các nhãn nhóm chưa có dữ liệu trong một mô hình ứng dụng, nhưng họ các khối của phân hoạch theo định nghĩa phải loại tập rỗng.

### 14.5. Nhầm phân hoạch với chia đều

Các khối không cần bằng nhau về số phần tử. Tính cân bằng là một yêu cầu bổ sung.

### 14.6. Cho rằng có cùng số khối thì cùng phân hoạch

Hai phân hoạch có cùng số khối vẫn có thể nhóm các phần tử hoàn toàn khác nhau. Phân hoạch được xác định bởi các khối cụ thể, không chỉ số lượng khối.

## 15. Bài tập có lời giải

### Bài 1: Kiểm tra ba điều kiện

Cho \(S=\{a,b,c,d\}\). Họ \(\{\{a,c\},\{b,d\}\}\) có là phân hoạch không?

**Lời giải:** có. Hai khối không rỗng, rời nhau và hợp bằng \(S\).

### Bài 2: Bao phủ nhưng chồng lấn

Với cùng \(S\), vì sao \(\{\{a,b\},\{b,c,d\}\}\) không là phân hoạch?

**Lời giải:** phần tử \(b\) thuộc hai khối khác nhau. Điều kiện rời nhau từng đôi sai, dù hợp vẫn bằng \(S\).

### Bài 3: Giao cả họ

Cho \(A=\{1,2\}\), \(B=\{2,3\}\), \(C=\{1,3\}\). Từ \(A\cap B\cap C=\varnothing\), có suy ra đây là ba khối rời nhau từng đôi không?

**Lời giải:** không. Ví dụ, \(A\cap B=\{2\}\ne\varnothing\). Muốn rời nhau từng đôi, mọi giao của hai khối khác nhau phải rỗng.

### Bài 4: Các khóa không xuất hiện

Một hàm phân loại \(f:S\to\{0,1,2\}\) chỉ nhận giá trị \(0\) hoặc \(2\). Họ nhóm theo cả ba khóa có cần điều chỉnh gì để là phân hoạch?

**Lời giải:** bỏ nhóm rỗng ứng với khóa \(1\). Chỉ giữ các nhóm của những khóa thực sự xuất hiện, tức các phần tử của \(f(S)\).

### Bài 5: Tập rỗng

Theo định nghĩa trong bài, phân hoạch của \(\varnothing\) là \(\varnothing\) hay \(\{\varnothing\}\)?

**Lời giải:** là họ rỗng \(\varnothing\). Họ \(\{\varnothing\}\) chứa một khối rỗng nên không đáp ứng điều kiện khối không rỗng.

### Bài 6: Đếm chưa đủ

Cho \(S=\{1,2,3,4\}\), \(B_1=\{1,2\}\), \(B_2=\{2,3\}\). Tổng số phần tử các khối bằng \(4\). Vì sao vẫn không phải phân hoạch?

**Lời giải:** \(2\) xuất hiện ở hai khối và \(4\) không xuất hiện ở khối nào. Đẳng thức tổng số lượng không phát hiện được việc đếm lặp bù cho bỏ sót.

### Bài 7: Xây phân hoạch chung

Cho:

\[
\mathcal P=\{\{1,2\},\{3,4\}\},
\]

\[
\mathcal Q=\{\{1,3\},\{2,4\}\}.
\]

Tính các giao không rỗng để tạo phân hoạch mịn hơn cả hai.

**Lời giải:** các giao là \(\{1\},\{2\},\{3\},\{4\}\). Mỗi phần tử nằm trong đúng một giao, nên phân hoạch chung là họ bốn tập một phần tử.

### Bài 8: Liên hệ tương đương

Với hàm \(f:S\to K\), tại sao điều kiện \(f(x)=f(y)\) tạo quan hệ bắc cầu?

**Lời giải:** nếu \(f(x)=f(y)\) và \(f(y)=f(z)\), tính bắc cầu của đẳng thức cho \(f(x)=f(z)\). Cùng với phản xạ và đối xứng, đây là quan hệ tương đương có các lớp đúng bằng nhóm theo khóa.

## 16. Điều cần giữ khi phân nhóm

Một phân hoạch gồm các khối không rỗng, rời nhau từng đôi và bao phủ toàn bộ tập đang xét. Cách nhớ tương đương là mỗi phần tử thuộc đúng một khối, đồng thời không giữ khối rỗng trong họ.

Khi mô hình hóa dữ liệu, hãy xác định rõ miền cần bao phủ và quy tắc chọn nhóm duy nhất. Nhóm theo khóa và lớp tương đương cung cấp hai cách xây dựng tự nhiên. Nếu các nhóm có thể chồng lấn hoặc bỏ sót, cần giữ đúng tên gọi và kiểm tra lại yêu cầu trước khi dùng các tính chất đếm hoặc chia phạm vi của phân hoạch.