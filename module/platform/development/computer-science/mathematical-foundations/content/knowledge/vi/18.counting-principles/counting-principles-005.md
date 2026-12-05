# Hoán vị, chỉnh hợp và tổ hợp

Khi đếm số cách sắp xếp hoặc lựa chọn các đối tượng, điều quan trọng đầu tiên là xác định **thứ tự có làm thay đổi kết quả hay không**. Nếu dùng tất cả đối tượng phân biệt và thứ tự quan trọng, ta đếm hoán vị. Nếu chọn `k` đối tượng từ `n` đối tượng và thứ tự quan trọng, ta đếm chỉnh hợp. Nếu chỉ quan tâm nhóm được chọn mà không quan tâm thứ tự, ta đếm tổ hợp.

Ba khái niệm này là những công cụ cơ bản của nguyên lý đếm trong toán rời rạc. Chúng giúp tính số mật khẩu, lịch phân công, cách chọn nhóm, trạng thái có thể của thuật toán và kích thước không gian tìm kiếm. Trong module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, việc phân biệt đúng hoán vị, chỉnh hợp và tổ hợp giúp mô hình hóa bài toán bằng tập hợp, hàm và quy tắc đếm, từ đó lập luận chính xác về số trường hợp cần xét.

## 1. Hai quy tắc đếm nền tảng

Trước khi dùng công thức giai thừa, cần nhận diện hai quy tắc đếm.

### Quy tắc cộng

Nếu một công việc được thực hiện theo một trong các lựa chọn loại trừ nhau, với:

- Cách thứ nhất có `m` khả năng.
- Cách thứ hai có `n` khả năng.

thì tổng số khả năng là `m+n`.

Ví dụ, một mã phân loại có thể bắt đầu bằng một trong 4 ký tự chữ hoặc một trong 6 ký tự số, và hai loại lựa chọn không trùng nhau. Số cách chọn ký tự đầu là `4+6=10`.

### Quy tắc nhân

Nếu một quá trình gồm nhiều bước liên tiếp, và:

- Bước 1 có `m₁` lựa chọn.
- Với mỗi lựa chọn ở bước 1, bước 2 có `m₂` lựa chọn.
- ...
- Bước `r` có `mᵣ` lựa chọn.

thì số kết quả có thứ tự là:

\[
\boxed{m_1m_2\cdots m_r.}
\]

Ví dụ, mã gồm 3 chữ số, mỗi vị trí có thể nhận một trong 10 chữ số và được phép lặp, có:

\[
10\cdot10\cdot10=10^3=1000
\]

mã.

Hoán vị và chỉnh hợp xuất hiện khi các bước lựa chọn không còn cùng số khả năng vì một đối tượng đã được dùng ở bước trước.

## 2. Giai thừa

Với số nguyên không âm `n`, giai thừa được định nghĩa:

\[
\boxed{n!=n(n-1)(n-2)\cdots2\cdot1,}
\]

và quy ước:

\[
0!=1.
\]

Ví dụ:

\[
1!=1,\quad 3!=6,\quad 5!=120.
\]

Quy ước `0!=1` phù hợp với cách hiểu có đúng một cách sắp xếp tập rỗng: không chọn phần tử nào và không tạo ra lựa chọn bổ sung. Nó cũng giúp các công thức tổ hợp hoạt động nhất quán ở biên.

Một số tính chất thường dùng:

\[
n!=n(n-1)!,\qquad n\ge1,
\]

và với `0≤k≤n`:

\[
\frac{n!}{(n-k)!}=n(n-1)\cdots(n-k+1).
\]

Giai thừa tăng rất nhanh. Khi cài đặt, không nên mặc định một kiểu số nguyên thông thường đủ chứa `n!` với `n` lớn; có thể cần số nguyên độ chính xác tùy ý hoặc tính toán theo modulo.

## 3. Hoán vị của n đối tượng phân biệt

**Hoán vị** của `n` đối tượng phân biệt là một cách sắp xếp tất cả `n` đối tượng theo thứ tự.

Ở vị trí đầu tiên có `n` lựa chọn. Sau khi chọn một đối tượng, vị trí thứ hai còn `n-1` lựa chọn. Tiếp tục như vậy, vị trí cuối cùng chỉ còn 1 lựa chọn. Theo quy tắc nhân:

\[
\boxed{P(n)=n!}
\]

Ví dụ, 4 cuốn sách khác nhau có:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

cách xếp thành một hàng.

Với tập `A={A,B,C}`, sáu hoán vị là:

\[
ABC,\ ACB,\ BAC,\ BCA,\ CAB,\ CBA.
\]

Mỗi hoán vị dùng mọi đối tượng đúng một lần. Nếu chỉ chọn một phần đối tượng, ta dùng chỉnh hợp hoặc tổ hợp.

## 4. Chỉnh hợp chập k của n đối tượng

**Chỉnh hợp chập `k`** của `n` đối tượng phân biệt là cách chọn `k` đối tượng và sắp xếp chúng theo thứ tự. Ta dùng ký hiệu:

\[
A_n^k\quad\text{hoặc}\quad P(n,k).
\]

Ở vị trí đầu có `n` lựa chọn; vị trí thứ hai còn `n-1`; ...; vị trí thứ `k` còn `n-k+1`. Vì vậy:

\[
\begin{aligned}
A_n^k
&=n(n-1)\cdots(n-k+1)\\
&=\boxed{\frac{n!}{(n-k)!}},
\end{aligned}
\]

với `0≤k≤n`.

Ví dụ, từ 5 ứng viên chọn người đứng nhất, nhì và ba. Thứ tự giải thưởng có ý nghĩa, nên số cách là:

\[
A_5^3=\frac{5!}{2!}=5\cdot4\cdot3=60.
\]

Nếu chỉ chọn 3 người vào một nhóm mà không phân biệt vai trò, 60 cách này đang đếm lặp mỗi nhóm nhiều lần. Khi đó phải dùng tổ hợp.

### Trường hợp biên

- `A_n^0=1`: có đúng một cách chọn và sắp xếp không phần tử.
- `A_n^n=n!`: chọn và sắp xếp tất cả `n` đối tượng chính là hoán vị.
- Nếu `k>n`, không thể chọn `k` đối tượng phân biệt từ `n` đối tượng; số cách bằng 0.

## 5. Tổ hợp chập k của n đối tượng

**Tổ hợp chập `k`** của `n` đối tượng phân biệt là một nhóm gồm `k` đối tượng, trong đó thứ tự không quan trọng. Ký hiệu:

\[
\binom nk\quad\text{hoặc}\quad C_n^k.
\]

Để suy ra công thức, trước hết chọn và sắp xếp `k` đối tượng, có `A_n^k` cách. Nhưng mỗi nhóm gồm `k` đối tượng được tính `k!` lần vì `k` đối tượng có thể được sắp xếp theo `k!` thứ tự khác nhau mà vẫn là cùng một nhóm.

Do đó:

\[
\binom nk=\frac{A_n^k}{k!}
=\boxed{\frac{n!}{k!(n-k)!}},
\]

với `0≤k≤n`.

Ví dụ, chọn 3 người từ 5 người để lập một ủy ban, không phân vai:

\[
\binom53=\frac{5!}{3!2!}=10.
\]

Nhóm `{An, Bình, Chi}` giống nhau dù ta liệt kê tên theo thứ tự An–Bình–Chi hay Chi–An–Bình. Vì thứ tự không tạo nhóm mới, không được dùng trực tiếp chỉnh hợp.

## 6. Phân biệt hoán vị, chỉnh hợp và tổ hợp

| Khái niệm | Chọn bao nhiêu? | Có dùng tất cả `n` phần tử? | Thứ tự có quan trọng? | Công thức |
|---|---:|---:|---:|---|
| Hoán vị | `n` | Có | Có | `n!` |
| Chỉnh hợp chập `k` | `k` | Không nhất thiết | Có | `n!/(n-k)!` |
| Tổ hợp chập `k` | `k` | Không nhất thiết | Không | `n!/[k!(n-k)!]` |

Một câu hỏi hữu ích khi chọn công thức:

1. Có dùng tất cả đối tượng không? Nếu có và thứ tự quan trọng, đó là hoán vị.
2. Chỉ dùng `k` đối tượng và thứ tự có quan trọng không? Nếu có, đó là chỉnh hợp.
3. Chỉ quan tâm tập con được chọn? Nếu có, đó là tổ hợp.

Ví dụ với các chữ `A,B,C` và chọn 2 chữ:

- Chỉnh hợp: `AB` và `BA` là hai kết quả khác nhau.
- Tổ hợp: `{A,B}` chỉ là một kết quả, không phân biệt thứ tự.

## 7. Quan hệ giữa chỉnh hợp và tổ hợp

Từ công thức:

\[
A_n^k=\frac{n!}{(n-k)!}
\]

và:

\[
\binom nk=\frac{n!}{k!(n-k)!},
\]

ta có:

\[
\boxed{A_n^k=\binom nk k!.}
\]

Diễn giải: chọn một nhóm `k` phần tử trước, có `C(n,k)` cách; sau đó sắp xếp `k` phần tử trong nhóm, có `k!` cách. Mỗi chỉnh hợp được tạo ra duy nhất theo quy trình này.

Quan hệ này cũng là cách kiểm tra xem một lời giải có đếm thứ tự hai lần hay không. Nếu đề bài yêu cầu một nhóm rồi phân vai cho mọi thành viên, có thể đếm bằng tổ hợp nhân với số cách phân vai.

## 8. Tính chất đối xứng của tổ hợp

Ta có:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Chứng minh từ công thức:

\[
\binom n{n-k}
=\frac{n!}{(n-k)!k!}
=\binom nk.
\]

Về ý nghĩa, chọn `k` phần tử để đưa vào nhóm tương đương với chọn `n-k` phần tử để ở ngoài nhóm. Ví dụ, chọn 2 người từ 8 người có cùng số cách với chọn 6 người bị loại khỏi nhóm:

\[
\binom82=\binom86=28.
\]

Tính đối xứng giúp giảm số phép tính khi `k` lớn hơn `n/2` và là một cách kiểm tra kết quả.

## 9. Đồng nhất thức Pascal

Với `1≤k≤n-1`, ta có:

\[
\boxed{\binom nk=\binom{n-1}k+\binom{n-1}{k-1}.}
\]

**Chứng minh bằng đếm hai trường hợp:** cố định một phần tử đặc biệt, chẳng hạn phần tử `x`, trong tập có `n` phần tử. Khi chọn nhóm `k` phần tử:

- Không chọn `x`: chọn cả `k` phần tử từ `n-1` phần tử còn lại, có `C(n-1,k)` cách.
- Có chọn `x`: chọn thêm `k-1` phần tử từ `n-1` phần tử còn lại, có `C(n-1,k-1)` cách.

Hai trường hợp loại trừ nhau và bao phủ mọi nhóm, nên tổng số cách là tổng của hai số trên.

Đồng nhất thức Pascal tạo ra tam giác Pascal và được dùng để tính tổ hợp bằng quy hoạch động:

\[
C[n][k]=C[n-1][k]+C[n-1][k-1].
\]

Các giá trị biên là `C[n][0]=C[n][n]=1`.

## 10. Hoán vị có các đối tượng giống nhau

Nếu có `n` vị trí nhưng một số đối tượng không phân biệt được, dùng trực tiếp `n!` sẽ đếm trùng.

Giả sử có `n` đối tượng, trong đó:

- `n₁` đối tượng giống nhau loại 1.
- `n₂` đối tượng giống nhau loại 2.
- ...
- `nᵣ` đối tượng giống nhau loại `r`.

với `n₁+n₂+...+nᵣ=n`. Số cách sắp xếp phân biệt là:

\[
\boxed{\frac{n!}{n_1!n_2!\cdots n_r!}.}
\]

Ta bắt đầu với `n!` cách xem mọi bản sao là phân biệt. Nhưng hoán đổi `nᵢ` bản sao cùng loại không tạo cách sắp xếp mới, nên phải chia cho `nᵢ!` với từng loại.

**Ví dụ:** từ các chữ của từ `BANANA`, có 6 chữ, trong đó `A` xuất hiện 3 lần, `N` xuất hiện 2 lần và `B` xuất hiện 1 lần. Số chuỗi khác nhau là:

\[
\frac{6!}{3!2!1!}=\frac{720}{12}=60.
\]

Nếu xem ba chữ A và hai chữ N là các đối tượng riêng biệt, ta đã đếm mỗi chuỗi nhiều lần.

## 11. Hoán vị vòng tròn

Khi sắp xếp `n` đối tượng phân biệt quanh một vòng tròn và hai cách chỉ khác nhau bởi phép quay được xem là cùng một cách, ta cố định một đối tượng làm mốc. Sắp xếp `n-1` đối tượng còn lại quanh mốc đó:

\[
\boxed{(n-1)!}
\]

cách.

Ví dụ, 5 người ngồi quanh một bàn tròn, nếu chỉ khác nhau do xoay ghế thì được xem là cùng cách. Số cách xếp là:

\[
(5-1)!=4!=24.
\]

**Lưu ý về phản chiếu:** công thức `(n-1)!` chỉ đồng nhất các cách qua phép quay. Nếu cách ngồi nhìn như ảnh gương cũng được xem là giống nhau, cần tính thêm việc đồng nhất qua phép phản chiếu. Với các đối tượng phân biệt và `n>2`, số cách trong mô hình vòng tròn không phân biệt chiều thường là `(n-1)!/2`; với các bài toán vòng cổ tổng quát hoặc có đối tượng lặp, cần dùng lập luận đối xứng phù hợp (chẳng hạn bổ đề Burnside), không chia đôi máy móc.

## 12. Chỉnh hợp có lặp

Nếu chọn `k` vị trí theo thứ tự từ `n` loại giá trị và **được phép dùng lại một loại nhiều lần**, mỗi vị trí có `n` lựa chọn độc lập. Số dãy là:

\[
\boxed{n^k.}
\]

Ví dụ, mã PIN gồm 4 chữ số, mỗi chữ số từ 0 đến 9 và được phép lặp, có:

\[
10^4=10000
\]

mã.

Nếu không được lặp, số cách là chỉnh hợp `A_n^k`. Vì vậy, cần đọc kỹ điều kiện lặp trong đề bài.

## 13. Tổ hợp có lặp

Nếu chọn `k` phần tử từ `n` loại, không quan tâm thứ tự và cho phép một loại được chọn nhiều lần, số cách là:

\[
\boxed{\binom{n+k-1}{k}.}
\]

Đây là bài toán chọn một đa tập (*multiset*) kích thước `k` từ `n` loại.

### Giải thích bằng phương pháp sao và vạch

Gọi `xᵢ` là số lần chọn loại `i`. Ta cần đếm số nghiệm nguyên không âm của:

\[
x_1+x_2+\cdots+x_n=k.
\]

Biểu diễn `k` phần tử được chọn bằng `k` dấu sao và dùng `n-1` vạch để chia thành `n` nhóm. Tổng số ký hiệu là `k+n-1`; chọn vị trí cho `k` dấu sao (hoặc `n-1` vạch) cho:

\[
\binom{k+n-1}{k}
\]

cách.

**Ví dụ:** chọn 4 viên kẹo từ 3 loại, không phân biệt thứ tự và mỗi loại có thể lấy nhiều viên. Số cách là:

\[
\binom{3+4-1}{4}=\binom64=15.
\]

Nếu có giới hạn số lượng tối đa của từng loại, công thức sao và vạch cơ bản cần được điều chỉnh.

## 14. Chọn nhóm rồi phân vai

Nhiều bài toán kết hợp tổ hợp và chỉnh hợp. Ví dụ, từ `n` người chọn `k` người rồi phân họ vào `k` chức vụ khác nhau:

1. Chọn nhóm: `C(n,k)` cách.
2. Phân `k` người vào các chức vụ: `k!` cách.

Tổng số cách:

\[
\binom nk k!=A_n^k.
\]

Ví dụ, từ 10 nhân viên chọn 3 người làm trưởng nhóm, thư ký và phụ trách kiểm thử:

\[
A_{10}^3=10\cdot9\cdot8=720.
\]

Nếu chỉ lập nhóm 3 người không có chức vụ, kết quả là:

\[
\binom{10}{3}=120.
\]

Khác biệt giữa 720 và 120 đến từ việc có hay không phân biệt vai trò.

## 15. Ứng dụng: không gian mật khẩu và mã định danh

Giả sử mật khẩu có độ dài `k`, mỗi vị trí chọn từ bảng gồm `n` ký tự và ký tự được phép lặp. Số mật khẩu là:

\[
n^k.
\]

Nếu không được lặp ký tự, số mật khẩu là:

\[
A_n^k=\frac{n!}{(n-k)!}.
\]

Ví dụ, chuỗi gồm 4 ký tự từ bảng 26 chữ cái, cho phép lặp, có `26⁴` khả năng. Nếu không lặp, số khả năng là `26·25·24·23`.

Đây là phép đếm kích thước không gian ứng viên, không trực tiếp cho biết một hệ thống có an toàn hay không. Đánh giá bảo mật còn phụ thuộc cách tạo mật khẩu, phân bố lựa chọn của người dùng, tốc độ thử đoán, giới hạn đăng nhập, thuật toán băm mật khẩu và nhiều yếu tố khác.

## 16. Ứng dụng: không gian tìm kiếm của thuật toán

Hoán vị và tổ hợp thường mô tả số cấu hình mà một thuật toán vét cạn phải xét.

### Thử mọi thứ tự

Nếu bài toán yêu cầu tìm thứ tự tốt nhất của `n` công việc, vét cạn tất cả thứ tự có `n!` trường hợp. Khi `n` tăng, số trường hợp tăng rất nhanh.

### Thử mọi tập con

Mỗi phần tử có hai lựa chọn: thuộc hoặc không thuộc tập con. Số tập con của tập `n` phần tử là:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

Nếu chỉ xét tập con có đúng `k` phần tử, số trường hợp là `C(n,k)`.

### Ví dụ: chọn cạnh hoặc cặp phần tử

Số cặp không thứ tự từ `n` đối tượng là:

\[
\binom n2=\frac{n(n-1)}2=\Theta(n^2).
\]

Một thuật toán xét mọi cặp phần tử thường có số trường hợp bậc hai. Ngược lại, xét mọi hoán vị có `n!` trường hợp và tăng nhanh hơn mọi hàm đa thức cố định.

Khi phân tích thuật toán, cần phân biệt số cấu hình với chi phí xử lý mỗi cấu hình. Nếu có `n!` cấu hình và mỗi cấu hình cần `Θ(n)` thời gian để kiểm tra, tổng thời gian là `Θ(n·n!)`.

## 17. Sinh hoán vị và tổ hợp bằng quay lui

Công thức cho biết số kết quả, còn thuật toán quay lui có thể liệt kê từng kết quả.

### Sinh hoán vị

Ý tưởng: xây dựng dãy từ trái sang phải; mỗi bước chọn một phần tử chưa dùng. Khi đã chọn đủ `n` phần tử, ghi nhận một hoán vị.

```text
generatePermutations(position):
    if position == n:
        output(current)
        return

    for each item in items:
        if item is not used:
            mark item as used
            current[position] = item
            generatePermutations(position + 1)
            unmark item
```

Với `n` phần tử phân biệt, thuật toán tạo `n!` kết quả. Nếu sao chép hoặc xuất mỗi dãy mất `Θ(n)` thời gian, tổng thời gian liệt kê là ít nhất `Θ(n·n!)` tính cả chi phí xuất kết quả. Nếu có phần tử lặp, cần bỏ qua lựa chọn trùng ở cùng một mức hoặc dùng cách biểu diễn tần suất để tránh sinh các hoán vị giống nhau.

### Sinh tổ hợp

Để liệt kê các nhóm `k` phần tử từ `n` phần tử, ta xây dựng dãy chỉ số tăng dần. Việc tăng dần bảo đảm cùng một nhóm không xuất hiện theo nhiều thứ tự.

```text
generateCombinations(start, chosen):
    if size(chosen) == k:
        output(chosen)
        return

    remaining = k - size(chosen)
    for i from start to n - remaining:
        chosen.add(items[i])
        generateCombinations(i + 1, chosen)
        chosen.removeLast()
```

Thuật toán tạo đúng `C(n,k)` nhóm. Nếu xuất từng nhóm mất `Θ(k)` thời gian, tổng chi phí xuất là `Θ(k·C(n,k))`.

Quay lui có thể cắt nhánh khi một lựa chọn không thể dẫn đến nghiệm hợp lệ. Khi đó số nút thực sự duyệt có thể nhỏ hơn cây tìm kiếm đầy đủ, nhưng công thức `n!` hoặc `C(n,k)` vẫn mô tả số kết quả cần xét nếu không có cắt nhánh.

## 18. Các trường hợp có ràng buộc

Các công thức cơ bản giả định đối tượng phân biệt và không có ràng buộc đặc biệt ngoài điều kiện đã nêu. Khi có ràng buộc, cần phân tích riêng.

### Hai đối tượng phải đứng cạnh nhau

Nếu hai đối tượng phân biệt `A,B` phải đứng cạnh nhau trong hàng gồm `n` đối tượng, xem cặp `(A,B)` như một khối. Khi đó có `n-1` đơn vị để sắp xếp, cho `(n-1)!` cách; bên trong khối có 2 thứ tự `AB` hoặc `BA`. Tổng:

\[
2(n-1)!.
\]

### Hai đối tượng không được đứng cạnh nhau

Có thể lấy tổng số hoán vị rồi trừ số hoán vị vi phạm. Với `n` đối tượng phân biệt và hai đối tượng cụ thể `A,B`:

\[
n!-2(n-1)!.
\]

### Chọn ít nhất một phần tử

Tổng số tập con của tập `n` phần tử là `2^n`. Loại tập rỗng, số tập con không rỗng là:

\[
2^n-1.
\]

Nếu yêu cầu chọn ít nhất `r` phần tử, có thể cộng:

\[
\sum_{k=r}^{n}\binom nk.
\]

### Chọn từ nhiều nhóm

Nếu chọn `k₁` phần tử từ nhóm thứ nhất có `n₁` phần tử, `k₂` từ nhóm thứ hai có `n₂` phần tử, và các lựa chọn độc lập, số cách là:

\[
\binom{n_1}{k_1}\binom{n_2}{k_2}.
\]

Nếu tổng số phần tử được chọn phải bằng `k`, cần cộng trên mọi cách phân bổ `k₁+k₂=k` phù hợp.

## 19. Hệ thức nhị thức Newton

Khai triển:

\[
\boxed{(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.}
\]

Mỗi hạng tử tương ứng với việc chọn `k` lần lấy `y` trong `n` thừa số giống nhau, còn `n-k` lần lấy `x`. Có `C(n,k)` cách chọn vị trí cho `k` thừa số lấy `y`, nên hệ số là `C(n,k)`.

Cho `x=y=1`, ta được:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Đây cũng là chứng minh bằng đếm rằng một tập có `n` phần tử có `2^n` tập con: chia các tập con theo số phần tử `k`, có `C(n,k)` tập con kích thước `k`.

## 20. Tính toán tổ hợp trong chương trình

Tính trực tiếp `n!/(k!(n-k)!)` bằng ba giai thừa có thể gây tràn số trước khi phép chia được thực hiện. Có thể giảm rủi ro bằng tính đối xứng `k=min(k,n-k)` và nhân chia từng bước:

```text
binomial(n, k):
    if k < 0 or k > n:
        return 0
    k = min(k, n - k)
    result = 1
    for i from 1 to k:
        result = result * (n - k + i) / i
    return result
```

Để bảo đảm phép chia nguyên chính xác ở từng bước, cần dùng thứ tự nhân/chia phù hợp hoặc kiểu số đủ lớn; trong cài đặt tổng quát, có thể dùng số nguyên độ chính xác tùy ý như `BigInteger` và rút gọn bằng gcd trước khi nhân. Nếu kết quả chỉ cần modulo một số nguyên tố, có thể dùng giai thừa và nghịch đảo modulo với điều kiện mô-đun lớn hơn `n`; nếu mô-đun không thỏa điều kiện đó, phải dùng phương pháp khác.

Khi `n` lớn, bản thân kết quả tổ hợp có thể có rất nhiều chữ số. Không có thuật toán nào có thể xuất toàn bộ kết quả chính xác với chi phí nhỏ hơn kích thước đầu ra.

## 21. Bảng chọn công thức nhanh

| Tình huống | Công thức |
|---|---|
| Sắp xếp tất cả `n` đối tượng phân biệt | `n!` |
| Chọn và sắp xếp `k` trong `n`, không lặp | `n!/(n-k)!` |
| Chọn `k` trong `n`, không xét thứ tự, không lặp | `n!/[k!(n-k)!]` |
| Tạo dãy dài `k` từ `n` loại, cho phép lặp | `n^k` |
| Chọn đa tập kích thước `k` từ `n` loại | `C(n+k-1,k)` |
| Sắp xếp `n` phần tử có các nhóm giống nhau kích thước `nᵢ` | `n!/(n₁!⋯nᵣ!)` |
| Sắp xếp vòng tròn, chỉ đồng nhất phép quay | `(n-1)!` |
| Chọn nhóm `k` rồi sắp xếp nhóm | `C(n,k)·k! = A(n,k)` |

## 22. Quy trình giải bài toán đếm

1. **Xác định đối tượng:** có bao nhiêu đối tượng hoặc loại giá trị? Chúng có phân biệt không?
2. **Xác định kết quả cần đếm:** một dãy có thứ tự, một nhóm không thứ tự, hay cách sắp xếp toàn bộ?
3. **Kiểm tra việc lặp:** một đối tượng có thể được chọn nhiều lần không?
4. **Kiểm tra ràng buộc:** có vị trí cố định, phần tử bắt buộc, phần tử cấm đứng cạnh nhau hoặc đối tượng giống nhau không?
5. **Chia thành bước:** dùng quy tắc nhân cho các bước liên tiếp; dùng quy tắc cộng cho các trường hợp loại trừ nhau.
6. **Chọn công thức:** hoán vị, chỉnh hợp, tổ hợp hoặc công thức có lặp.
7. **Loại đếm trùng:** nếu cùng một kết quả được tạo bởi nhiều thứ tự lựa chọn, chia cho số cách tạo trùng hoặc xây dựng một quy tắc đại diện duy nhất.
8. **Kiểm tra biên:** thử `k=0`, `k=n`, `n=0` và các trường hợp nhỏ.
9. **Kiểm tra khả năng tính toán:** cân nhắc tràn số, kích thước đầu ra và yêu cầu modulo.

## 23. Những lỗi thường gặp

**Nhầm thứ tự có ý nghĩa hay không.** Chọn chủ tịch và thư ký là chỉnh hợp vì đổi vai trò tạo kết quả khác; chọn hai thành viên vào một nhóm là tổ hợp.

**Quên điều kiện không lặp.** Mã PIN cho phép lặp thường có `n^k` khả năng; nếu không lặp thì dùng `A(n,k)`.

**Dùng `n!` cho các đối tượng giống nhau.** Nếu có bản sao không phân biệt, phải chia cho giai thừa số lần lặp của từng loại.

**Chia cho `k!` sai chỗ.** Tổ hợp chia chỉnh hợp cho `k!` vì mọi nhóm có `k!` thứ tự. Nếu thứ tự hoặc vai trò có ý nghĩa, không được chia.

**Nhầm hoán vị vòng tròn với hoán vị hàng.** Trong vòng tròn, các phép quay được xem là cùng một cách; do đó có `(n-1)!`, không phải `n!`.

**Chia đôi mọi bài toán vòng tròn.** Chỉ chia đôi khi phản chiếu cũng được xem là tương đương và các giả thiết phù hợp; không áp dụng máy móc cho mọi bài toán vòng cổ.

**Dùng công thức tổ hợp có lặp cho bài toán có giới hạn.** Công thức `C(n+k-1,k)` giả sử mỗi loại có thể được chọn không giới hạn; nếu có sức chứa tối đa, cần xử lý thêm ràng buộc.

**Tính giai thừa bằng kiểu số nhỏ.** `n!` và `C(n,k)` có thể tràn kiểu số nguyên; cần chọn kiểu dữ liệu hoặc thuật toán phù hợp.

## 24. Tự kiểm tra

1. Có bao nhiêu cách sắp xếp 6 cuốn sách phân biệt trên một kệ?
2. Từ 8 ứng viên chọn 3 người vào ba chức vụ khác nhau có bao nhiêu cách?
3. Từ 8 ứng viên chọn một nhóm 3 người không phân vai có bao nhiêu cách?
4. Một mã gồm 5 chữ số, mỗi chữ số từ 0 đến 9 và được phép lặp. Có bao nhiêu mã?
5. Có bao nhiêu chuỗi khác nhau tạo từ các chữ của `LEVEL`?
6. Có bao nhiêu cách xếp 7 người quanh bàn tròn nếu chỉ khác nhau do phép quay được xem là cùng?
7. Chọn 5 viên kẹo từ 4 loại, không xét thứ tự và cho phép lặp. Có bao nhiêu cách?
8. Có bao nhiêu tập con gồm đúng 3 phần tử của một tập 10 phần tử?
9. Giải thích vì sao `C(n,k)=C(n,n-k)`.
10. Một thuật toán liệt kê mọi hoán vị của `n` phần tử và mất `Θ(n)` thời gian để xử lý mỗi hoán vị. Thời gian tổng có bậc nào?

**Gợi ý trả lời:**

1. `6!=720`.
2. `A(8,3)=8·7·6=336`.
3. `C(8,3)=56`.
4. `10^5=100000` mã.
5. `LEVEL` có 5 chữ, trong đó L lặp 2 lần và E lặp 2 lần, nên `5!/(2!2!)=30`.
6. `(7-1)!=720`.
7. `C(4+5-1,5)=C(8,5)=56`.
8. `C(10,3)=120`.
9. Chọn `k` phần tử vào nhóm tương đương với chọn `n-k` phần tử ở ngoài nhóm.
10. Có `n!` hoán vị, mỗi hoán vị tốn `Θ(n)`, nên tổng là `Θ(n·n!)`.

## Kết luận

Hoán vị đếm cách sắp xếp tất cả `n` đối tượng phân biệt và có `n!` kết quả. Chỉnh hợp chập `k` đếm cách chọn rồi sắp thứ tự `k` đối tượng, có `n!/(n-k)!` kết quả. Tổ hợp chập `k` đếm nhóm `k` đối tượng không xét thứ tự, có `n!/[k!(n-k)!]` kết quả. Khi cho phép lặp, có thể gặp `n^k` dãy có thứ tự hoặc `C(n+k-1,k)` đa tập không thứ tự; khi có đối tượng giống nhau, cần loại các cách đếm trùng. Xác định đúng vai trò của thứ tự, điều kiện lặp và ràng buộc là bước quan trọng nhất để chọn công thức. Những phép đếm này cũng cho biết kích thước không gian tìm kiếm và giúp đánh giá chi phí của các thuật toán liệt kê.
