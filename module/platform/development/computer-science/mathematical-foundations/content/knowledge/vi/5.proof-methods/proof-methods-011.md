# Tách bổ đề và tổ chức chuỗi lập luận

Trong **Computer Science Mathematical Foundations**, một chứng minh thường cần nhiều bước hơn một phép suy luận đơn lẻ. Khi mục tiêu phức tạp, ta nên chia nó thành những kết quả trung gian có thể chứng minh và kiểm tra độc lập. Một kết quả trung gian được dùng để hỗ trợ chứng minh chính thường được gọi là **bổ đề** (lemma). Việc tách bổ đề giúp làm rõ các giả định, giảm số việc phải xử lý cùng lúc và tạo ra những kết quả có thể tái sử dụng.

Bài học trình bày cách phân rã một mục tiêu thành các bổ đề, xác định quan hệ phụ thuộc giữa chúng, sắp xếp thứ tự chứng minh và ghép các kết quả thành một chuỗi lập luận hoàn chỉnh. Ta cũng xem cách nhận biết vòng lặp lập luận, kiểm tra điều kiện của từng bước và áp dụng cách tổ chức này khi chứng minh tính đúng đắn của thuật toán.

## 1. Định lý, bổ đề, hệ quả và khẳng định phụ

Một chứng minh thường có nhiều loại kết quả với vai trò khác nhau:

- **Định lý** (theorem) là kết quả chính mà tài liệu hoặc bài toán muốn thiết lập.
- **Bổ đề** (lemma) là một kết quả trung gian được chứng minh để hỗ trợ một hoặc nhiều kết quả khác. Bổ đề vẫn là một mệnh đề toán học cần có chứng minh đầy đủ.
- **Hệ quả** (corollary) là kết quả suy ra tương đối trực tiếp từ một định lý hoặc kết quả đã chứng minh.
- **Khẳng định phụ** (claim/subclaim) là một bước nhỏ trong cấu trúc chứng minh. Nó có thể chỉ được dùng tại một vị trí, nhưng vẫn phải được chứng minh trước khi dựa vào nó.

Sự khác biệt giữa các tên gọi chủ yếu nằm ở vai trò trình bày, không nằm ở mức độ nghiêm ngặt. Một bổ đề không được phép dựa trên một giả định yếu hơn mà không nói rõ; một hệ quả cũng cần chỉ ra nó theo sau từ kết quả nào.

Ví dụ, khi chứng minh một thuật toán sắp xếp trả về dãy tăng dần, ta có thể cần các bổ đề về việc mỗi vòng lặp duy trì tính chất của một đoạn đã xử lý, hoặc về việc thao tác đổi chỗ không làm mất phần tử. Định lý chính sau đó kết hợp các tính chất trung gian để kết luận toàn bộ đầu ra được sắp xếp và giữ nguyên đa tập phần tử đầu vào.

## 2. Vì sao cần tách chứng minh thành các bổ đề?

Một mục tiêu lớn thường chứa nhiều nghĩa vụ chứng minh khác nhau. Nếu xử lý tất cả trong một đoạn dài, người đọc khó biết bước nào sử dụng giả định nào và một kết luận được thiết lập ở đâu. Tách bổ đề mang lại một số lợi ích cụ thể:

1. **Giảm tải lập luận.** Mỗi bổ đề tập trung vào một tính chất nhỏ, nên có thể chứng minh bằng một phương pháp phù hợp.
2. **Làm rõ phụ thuộc.** Ta biết kết quả chính cần những sự kiện nào và mỗi sự kiện được chứng minh từ đâu.
3. **Tái sử dụng.** Một bổ đề được phát biểu tổng quát có thể hỗ trợ nhiều định lý hoặc nhiều phần của cùng một chứng minh.
4. **Dễ kiểm tra.** Khi phát hiện lỗi, có thể khoanh vùng bổ đề hoặc bước suy diễn gây lỗi thay vì đọc lại toàn bộ chứng minh.
5. **Tách ý tưởng khỏi chi tiết.** Định lý chính có thể tập trung vào cách kết hợp kết quả, còn bổ đề chứa các phép biến đổi kỹ thuật.

Không phải mọi chứng minh đều cần nhiều bổ đề. Nếu mục tiêu ngắn và các bước liên kết trực tiếp, thêm nhiều bổ đề nhỏ có thể làm cách trình bày rườm rà. Chỉ tách khi một kết quả trung gian có vai trò rõ ràng, đủ độc lập hoặc giúp người đọc theo dõi tốt hơn.

## 3. Phân rã mục tiêu chứng minh

Trước khi viết chứng minh, hãy diễn đạt mục tiêu thành giả thiết và kết luận. Nếu mục tiêu có dạng:

\[
A_1\land A_2\land\cdots\land A_k\;\Rightarrow\; C,
\]

hãy xác định các thông tin cần có để suy ra \(C\). Nếu kết luận là một hội, cần chứng minh từng thành phần. Nếu kết luận là một mệnh đề tồn tại, cần tìm nhân chứng. Nếu kết luận là mệnh đề phổ dụng, cần xét một đối tượng tùy ý. Các dạng kết luận khác nhau gợi ý những nghĩa vụ chứng minh khác nhau.

Một cách phân rã thực tế là đi ngược từ kết luận:

1. Hỏi cần biết điều gì để suy ra kết luận cuối.
2. Nếu điều cần biết chưa có trong giả thiết, phát biểu nó thành một mục tiêu trung gian.
3. Hỏi mục tiêu trung gian đó có thể được suy ra từ những kết quả nào.
4. Tiếp tục cho đến khi các mục tiêu nhỏ có thể chứng minh trực tiếp từ định nghĩa, tiên đề hoặc kết quả đã biết.
5. Sau đó sắp xếp lại các bước theo chiều chứng minh: chứng minh các kết quả nền trước, rồi dùng chúng để chứng minh kết quả ở tầng trên.

Cách phân tích ngược giúp tìm cấu trúc, nhưng bản chứng minh cuối cùng phải đi theo chiều hợp lệ từ giả thiết đến kết luận. Không được viết một điều cần chứng minh như thể nó đã là sự thật.

### Ví dụ phân rã một mục tiêu

Giả sử muốn chứng minh một số nguyên lẻ \(n\) có tính chất \(8\mid(n^2-1)\). Theo định nghĩa, điều này có nghĩa tồn tại số nguyên \(m\) sao cho:

\[
n^2-1=8m.
\]

Từ giả thiết \(n\) lẻ, ta viết được \(n=2k+1\) với \(k\in\mathbb{Z}\). Khi thay vào biểu thức cần chứng minh:

\[
n^2-1=(2k+1)^2-1=4k(k+1).
\]

Để biểu thức cuối chia hết cho 8, ta chỉ còn cần biết \(k(k+1)\) là số chẵn. Như vậy, mục tiêu lớn được tách thành bổ đề:

\[
\forall k\in\mathbb{Z},\quad 2\mid k(k+1).
\]

Bổ đề này độc lập với biến \(n\) của định lý chính và có thể được chứng minh riêng. Sau khi có bổ đề, định lý chính chỉ cần thay biểu diễn của số lẻ và áp dụng kết quả trung gian.

## 4. Phát biểu bổ đề tốt

Một bổ đề hữu ích cần có phát biểu chính xác và điều kiện đủ để dùng lại. Khi viết bổ đề, hãy kiểm tra các điểm sau:

- **Miền và kiểu đối tượng:** biến thuộc tập số nào, cấu trúc nào hoặc miền dữ liệu nào?
- **Giả thiết:** những điều kiện nào phải đúng trước khi áp dụng bổ đề?
- **Kết luận:** bổ đề khẳng định chính xác thuộc tính gì?
- **Phạm vi:** bổ đề có đúng cho mọi đối tượng trong miền hay chỉ cho một trường hợp đặc biệt?
- **Mức độ tổng quát:** có thể phát biểu độc lập với tên biến hoặc tình huống riêng của định lý chính không?

Ví dụ, phát biểu “tích hai số liên tiếp là chẵn” có thể viết chính xác:

\[
\forall k\in\mathbb{Z},\quad k(k+1)\text{ là số chẵn}.
\]

Phát biểu này nêu rõ miền là số nguyên và áp dụng cho mọi \(k\). Nếu chỉ viết “tích này là chẵn” mà không xác định \(k\) hay điều kiện của nó, người đọc không thể biết phạm vi của kết quả.

Một bổ đề quá hẹp có thể khó tái sử dụng; một bổ đề quá rộng có thể sai hoặc khó chứng minh. Hãy chọn phạm vi vừa đủ để hỗ trợ định lý và vẫn giữ được tính đúng đắn.

## 5. Sắp xếp chuỗi lập luận bằng quan hệ phụ thuộc

Nếu định lý \(T\) cần bổ đề \(L_1\) và \(L_2\), còn \(L_2\) cần \(L_3\), ta có quan hệ phụ thuộc:

\[
L_3\;\longrightarrow\;L_2\;\longrightarrow\;T,
\qquad L_1\;\longrightarrow\;T.
\]

Mũi tên ở đây có nghĩa “kết quả ở đầu mũi tên được dùng để chứng minh kết quả ở cuối mũi tên”. Sơ đồ phụ thuộc giúp xác định thứ tự trình bày: chứng minh các bổ đề nền trước, rồi các bổ đề phụ thuộc vào chúng, cuối cùng mới chứng minh định lý chính.

Một cấu trúc phụ thuộc hợp lệ thường là **đồ thị có hướng không chu trình** (DAG). Nếu một bổ đề cần chính định lý đang dùng nó để chứng minh, ta có vòng lặp. Vòng lặp đó cho thấy lập luận chưa hoàn chỉnh, trừ khi ta đang sử dụng một nguyên lý chứng minh đặc biệt được phát biểu rõ, chẳng hạn định nghĩa đệ quy, quy nạp đồng thời hoặc một hệ suy diễn cho phép thiết lập các mệnh đề cùng lúc.

```mermaid
flowchart TD
    L3[Định nghĩa hoặc kết quả nền] --> L2[Bổ đề 2]
    L1[Bổ đề 1] --> T[Định lý chính]
    L2 --> T
```

Trong sơ đồ, `L1` và `L3` có thể được chứng minh độc lập; `L2` sử dụng `L3`; định lý chính sử dụng cả `L1` và `L2`. Vì vậy, thứ tự hợp lý là `L1`, `L3`, `L2`, rồi `T` (hoặc `L3`, `L2`, `L1`, rồi `T`). Những kết quả không phụ thuộc nhau có thể được trình bày theo thứ tự thuận tiện.

### Bảng theo dõi phụ thuộc

Với một chứng minh có nhiều kết quả trung gian, bảng nhỏ sau giúp kiểm soát tiến độ:

| Kết quả | Cần kết quả nào trước? | Trạng thái chứng minh |
|---|---|---|
| \(L_1\) | Định nghĩa số lẻ | Đã chứng minh |
| \(L_2\) | \(L_1\) | Đã chứng minh |
| \(T\) | \(L_1\) và \(L_2\) | Chưa chứng minh |

Không cần tạo bảng cho mọi bài toán. Nó đặc biệt hữu ích khi có nhiều bổ đề, nhiều nhánh hoặc nhiều người cùng kiểm tra một lập luận.

## 6. Ví dụ đầy đủ: chứng minh số lẻ có bình phương trừ 1 chia hết cho 8

Ta sẽ tổ chức chứng minh thành một bổ đề và một định lý.

### Bổ đề: tích hai số nguyên liên tiếp là số chẵn

**Phát biểu.** Với mọi \(k\in\mathbb{Z}\), tích \(k(k+1)\) là số chẵn.

**Chứng minh.** Xét hai trường hợp theo tính chẵn lẻ của \(k\):

- Nếu \(k\) chẵn, tồn tại \(t\in\mathbb{Z}\) sao cho \(k=2t\). Khi đó:

  \[
  k(k+1)=2t(2t+1)=2[t(2t+1)],
  \]

  nên tích chia hết cho 2.

- Nếu \(k\) lẻ, tồn tại \(t\in\mathbb{Z}\) sao cho \(k=2t+1\). Khi đó:

  \[
  k(k+1)=(2t+1)(2t+2)=2[(2t+1)(t+1)],
  \]

  nên tích cũng chia hết cho 2.

Hai trường hợp bao phủ mọi số nguyên \(k\), do đó \(k(k+1)\) luôn chẵn. \(\square\)

### Định lý: nếu n lẻ thì n bình phương trừ 1 chia hết cho 8

**Phát biểu.** Với mọi \(n\in\mathbb{Z}\), nếu \(n\) lẻ thì:

\[
8\mid(n^2-1).
\]

**Chứng minh.** Lấy \(n\) là số nguyên lẻ tùy ý. Theo định nghĩa số lẻ, tồn tại \(k\in\mathbb{Z}\) sao cho \(n=2k+1\). Ta biến đổi:

\[
\begin{aligned}
n^2-1&=(2k+1)^2-1\\
&=4k^2+4k\\
&=4k(k+1).
\end{aligned}
\]

Theo bổ đề, \(k(k+1)\) là số chẵn. Vì vậy tồn tại \(m\in\mathbb{Z}\) sao cho \(k(k+1)=2m\). Thay vào biểu thức trên:

\[
n^2-1=4\cdot 2m=8m.
\]

Theo định nghĩa chia hết, \(8\mid(n^2-1)\). Vì \(n\) được chọn tùy ý trong tập số nguyên lẻ, định lý đúng với mọi số nguyên lẻ. \(\square\)

### Chuỗi lập luận đã được ghép như thế nào?

1. Định nghĩa số lẻ chuyển giả thiết thành dạng \(n=2k+1\).
2. Phép khai triển đại số đưa mục tiêu về \(4k(k+1)\).
3. Bổ đề cung cấp thông tin \(k(k+1)=2m\) với một số nguyên \(m\).
4. Thay kết quả bổ đề vào biểu thức để có \(n^2-1=8m\).
5. Định nghĩa chia hết hoàn tất kết luận.

Mỗi bước có một vai trò riêng: định nghĩa tạo biểu diễn, bổ đề cung cấp tính chất trung gian, phép biến đổi kết nối các biểu thức và định nghĩa chuyển kết quả đại số thành kết luận chia hết.

## 7. Tổ chức chuỗi suy diễn hình thức

Một chuỗi lập luận có thể được trình bày như một dãy các mệnh đề, trong đó mỗi dòng phải được biện minh bằng giả thiết, định nghĩa, tiên đề, bổ đề hoặc quy tắc suy diễn đã biết.

Giả sử có:

\[
A\rightarrow B,\qquad B\rightarrow C,\qquad A.
\]

Ta tổ chức chuỗi như sau:

| Bước | Mệnh đề | Cơ sở |
|---|---|---|
| 1 | \(A\rightarrow B\) | Giả thiết |
| 2 | \(B\rightarrow C\) | Bổ đề đã chứng minh |
| 3 | \(A\) | Giả thiết |
| 4 | \(B\) | Modus ponens từ bước 1 và 3 |
| 5 | \(C\) | Modus ponens từ bước 2 và 4 |

Bảng này làm rõ rằng một kết luận ở bước 4 có thể trở thành tiền đề cho bước 5. Mỗi kết luận chỉ được dùng sau khi nó đã được thiết lập.

Trong chứng minh dài, nên giữ một số nguyên tắc:

- Ghi rõ tên bổ đề hoặc số bước khi viện dẫn kết quả đã chứng minh.
- Nêu điều kiện của bổ đề khi áp dụng; nếu bổ đề chỉ đúng với số nguyên không âm, không được áp dụng trực tiếp cho một số thực tùy ý.
- Nếu dùng một định lý tổng quát cho trường hợp cụ thể, hãy chỉ rõ phép thay biến hoặc đối tượng được chọn.
- Nếu có giả thiết tạm thời trong chứng minh kéo theo hoặc chứng minh phản chứng, phải chỉ ra chỗ giả thiết được đóng và kết luận được rút ra.
- Không bỏ qua một bước quan trọng bằng câu “hiển nhiên” nếu bước đó cần một định nghĩa hoặc kết quả chưa được giới thiệu.

## 8. Chọn giữa chứng minh trực tiếp, phản chứng và chia trường hợp

Tách bổ đề là cách tổ chức nội dung; nó có thể kết hợp với nhiều phương pháp chứng minh khác nhau.

- **Chứng minh trực tiếp:** dùng giả thiết và các kết quả đã có để đi thẳng đến kết luận. Phù hợp khi chuỗi suy diễn ngắn hoặc có các bổ đề hỗ trợ rõ ràng.
- **Chứng minh phản đảo:** để chứng minh \(P\rightarrow Q\), có thể chứng minh mệnh đề tương đương \(\neg Q\rightarrow\neg P\). Cách này hữu ích khi giả thiết phủ định của kết luận dẫn đến điều dễ phân tích hơn.
- **Chứng minh phản chứng:** giả sử phủ định kết luận cùng các giả thiết, rồi suy ra mâu thuẫn. Một bổ đề có thể cô lập phần mâu thuẫn khó nhất.
- **Chia trường hợp:** phân hoạch miền thành các trường hợp bao phủ toàn bộ khả năng, chứng minh kết luận trong từng trường hợp rồi kết hợp lại.
- **Quy nạp:** chứng minh trường hợp cơ sở và bước quy nạp. Các bổ đề có thể hỗ trợ phép biến đổi đại số hoặc bảo toàn một bất biến trong bước quy nạp.

Không nên chọn phương pháp chỉ vì tên gọi quen thuộc. Hãy xem cấu trúc của giả thiết, kết luận và các kết quả trung gian cần thiết. Ví dụ, bổ đề về tính chẵn lẻ ở phần trước dùng chia trường hợp vì mọi số nguyên hoặc chẵn hoặc lẻ.

## 9. Dùng bổ đề trong chứng minh thuật toán

Trong khoa học máy tính, một thuật toán có thể được chứng minh đúng bằng cách tách các tính chất cần thiết thành bổ đề về cấu trúc dữ liệu, vòng lặp hoặc thao tác chuyển trạng thái.

Xét thuật toán tìm giá trị lớn nhất trong một danh sách không rỗng, với giả định các phần tử thuộc một miền có thứ tự toàn phần để mọi cặp giá trị đều so sánh được. Một cách tổ chức chứng minh là:

- Bổ đề 1: sau khi xử lý \(i\) phần tử đầu tiên, biến \(best\) bằng giá trị lớn nhất trong đoạn đã xử lý.
- Bổ đề 2: nếu thêm phần tử tiếp theo và cập nhật \(best\) bằng giá trị lớn hơn giữa \(best\) hiện tại và phần tử mới, thì biến vẫn là giá trị lớn nhất của đoạn đã xử lý sau cập nhật.
- Định lý chính: sau khi xử lý hết danh sách, \(best\) là giá trị lớn nhất của toàn bộ danh sách.

Mã minh họa:

```python
def maximum(values):
    if not values:
        raise ValueError("Danh sách phải không rỗng")

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best
```

Bất biến vòng lặp có thể phát biểu: sau khi đã xử lý một tiền tố không rỗng của danh sách, \(best\) bằng giá trị lớn nhất trong tiền tố đó.

- **Khởi tạo:** sau khi gán \(best=values[0]\), bất biến đúng cho tiền tố chỉ có phần tử đầu tiên.
- **Duy trì:** giả sử bất biến đúng trước một vòng lặp. Nếu phần tử mới lớn hơn \(best\), cập nhật \(best\) thành phần tử mới; nếu không, \(best\) hiện tại vẫn lớn nhất. Trong cả hai trường hợp, bất biến đúng cho tiền tố đã mở rộng thêm một phần tử.
- **Kết thúc:** vòng lặp đã xử lý toàn bộ các phần tử còn lại. Tiền tố lúc này là toàn danh sách, nên \(best\) là giá trị lớn nhất của danh sách.

Bổ đề về bước duy trì là phần lập luận cốt lõi. Định lý chính dùng bất biến cùng điều kiện kết thúc để suy ra kết quả. Cần nêu rõ danh sách không rỗng vì thuật toán khởi tạo từ phần tử đầu tiên; với danh sách rỗng, điều kiện của bài toán hoặc hành vi của hàm phải được xử lý riêng.

## 10. Tránh vòng lặp lập luận và các lỗi tổ chức

| Lỗi | Vì sao không ổn? | Cách khắc phục |
|---|---|---|
| Dùng định lý chính để chứng minh một bổ đề mà định lý lại cần bổ đề đó | Lập luận phụ thuộc vòng tròn, chưa có nền tảng độc lập. | Sắp xếp lại phụ thuộc hoặc nêu rõ một nguyên lý đồng thời hợp lệ nếu thật sự dùng. |
| Bổ đề thiếu giả thiết | Kết quả có thể bị áp dụng ngoài phạm vi đúng. | Ghi đầy đủ miền, điều kiện và lượng từ. |
| Bổ đề chỉ đổi cách viết của định lý chính | Không giúp chia nhỏ nghĩa vụ chứng minh. | Tìm tính chất trung gian thực sự giải quyết một phần khó của mục tiêu. |
| Dùng kết quả chưa chứng minh | Chuỗi suy diễn có một mắt xích chưa được bảo đảm. | Chứng minh kết quả đó trước hoặc dẫn nguồn định lý đã được chấp nhận. |
| Nhân chứng hoặc biến đổi tên không nhất quán | Người đọc không biết đối tượng nào đang được xét. | Đặt tên biến rõ ràng và giữ nguyên miền của chúng. |
| Chia trường hợp không bao phủ hết miền | Có thể bỏ sót đầu vào khiến kết luận không được chứng minh tổng quát. | Chỉ ra các trường hợp loại trừ nhau và bao phủ toàn bộ miền. |
| Kết luận mạnh hơn điều bổ đề cho phép | Bước ghép không hợp lệ dù từng bổ đề có thể đúng. | Đối chiếu chính xác giả thiết và kết luận của mỗi bổ đề khi áp dụng. |

Một dấu hiệu tốt để phát hiện lỗi là thử viết bên cạnh mỗi dòng chứng minh câu trả lời cho câu hỏi: “Tôi được phép kết luận điều này từ đâu?” Nếu không thể nêu một giả thiết, định nghĩa hoặc kết quả đã chứng minh, chuỗi lập luận đang thiếu một bước.

## 11. Cách viết một chứng minh dễ kiểm tra

Một cấu trúc trình bày phổ biến gồm:

1. **Phát biểu mục tiêu.** Nêu định lý, miền của biến và tất cả giả thiết.
2. **Nêu chiến lược.** Giải thích ngắn gọn sẽ dùng bổ đề nào hoặc phương pháp chứng minh nào.
3. **Phát biểu và chứng minh từng bổ đề.** Mỗi bổ đề có giả thiết, kết luận và chứng minh riêng.
4. **Chứng minh định lý chính.** Viện dẫn các bổ đề theo đúng thứ tự phụ thuộc, giải thích cách chúng dẫn đến kết luận.
5. **Kết thúc rõ ràng.** Đánh dấu kết thúc chứng minh và tránh thêm một kết luận mới chưa được chứng minh.

Khi một bổ đề được dùng nhiều lần, hãy đặt tên ổn định và viện dẫn cùng một tên. Nếu thay đổi phát biểu bổ đề trong quá trình viết, cần kiểm tra lại tất cả nơi sử dụng để bảo đảm các điều kiện vẫn được thỏa mãn.

Một chứng minh dễ đọc không nhất thiết phải có thật nhiều tiêu đề. Với một bài ngắn, một đoạn “Bổ đề” và một đoạn “Chứng minh định lý” có thể đủ. Với một bài dài, các mục nhỏ và sơ đồ phụ thuộc giúp người đọc định vị từng phần.

## 12. Tự kiểm tra

**Câu 1.** Bổ đề khác định lý chính ở điểm nào?

**Gợi ý:** Bổ đề là kết quả trung gian được chứng minh để hỗ trợ kết quả khác; định lý chính là mục tiêu trọng tâm. Cả hai đều cần chứng minh hợp lệ.

**Câu 2.** Nếu định lý \(T\) cần \(L_1\) và \(L_2\), còn \(L_2\) cần \(L_3\), nên chứng minh theo thứ tự nào?

**Gợi ý:** Chứng minh \(L_1\) và \(L_3\) trước, sau đó \(L_2\), rồi định lý \(T\). Hai bổ đề độc lập có thể đổi thứ tự.

**Câu 3.** Vì sao không thể kết luận mọi số nguyên đều có một tính chất chỉ từ việc đã chứng minh tính chất đó cho một số nguyên cụ thể?

**Gợi ý:** Đối tượng cụ thể có thể được chọn vì một thuộc tính riêng. Muốn kết luận phổ dụng, cần chứng minh cho đối tượng tùy ý hoặc dùng một phương pháp bao phủ toàn bộ miền.

**Câu 4.** Trong ví dụ \(8\mid(n^2-1)\) với \(n\) lẻ, bổ đề cung cấp thông tin trung gian nào?

**Gợi ý:** Bổ đề cho biết tích hai số nguyên liên tiếp \(k(k+1)\) là chẵn, từ đó viết được \(k(k+1)=2m\) và suy ra \(n^2-1=8m\).

**Câu 5.** Một sơ đồ phụ thuộc có chu trình cho biết điều gì?

**Gợi ý:** Có ít nhất một kết quả đang phụ thuộc ngược vào chính nó thông qua các kết quả khác. Cần tìm một nền tảng độc lập hoặc sử dụng một nguyên lý đồng thời được nêu và chứng minh hợp lệ.

**Câu 6.** Khi chứng minh vòng lặp, vì sao cần tách khởi tạo, duy trì và kết thúc?

**Gợi ý:** Ba phần lần lượt chứng minh bất biến đúng ban đầu, vẫn đúng sau mỗi vòng và đủ mạnh để suy ra kết quả khi vòng lặp dừng.

## 13. Kết nối với các chủ đề tiếp theo

Tách bổ đề và tổ chức chuỗi lập luận là kỹ năng kết nối logic, phương pháp chứng minh và phân tích thuật toán. Các định nghĩa tạo ra những biểu diễn chính xác; bổ đề biến tính chất cần dùng thành các kết quả có thể kiểm tra; định lý chính ghép chúng theo một thứ tự phụ thuộc hợp lệ. Trong chứng minh bằng quy nạp, phản chứng hoặc bất biến vòng lặp, cách tổ chức này giúp tách riêng nghĩa vụ chứng minh và làm rõ điều kiện để chuyển từ một bước sang bước tiếp theo.

Khi gặp một mục tiêu khó, hãy thử viết ra kết luận cần đạt, xác định mắt xích còn thiếu và phát biểu mắt xích đó thành bổ đề. Sau đó chứng minh từng kết quả từ nền tảng đã có, sắp xếp chúng thành một chuỗi không vòng lặp và kiểm tra lại mọi điều kiện tại nơi sử dụng. Cách làm này tạo ra một chứng minh có cấu trúc, dễ đọc và dễ xác minh.