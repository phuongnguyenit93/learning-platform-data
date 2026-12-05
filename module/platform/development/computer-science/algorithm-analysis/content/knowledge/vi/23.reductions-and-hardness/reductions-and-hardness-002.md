# Quy dẫn và độ khó

## Chiều quy dẫn khi chứng minh cận dưới hoặc độ khó

Quy dẫn (reduction) là cách biến một bài toán thành bài toán khác sao cho lời giải cho bài toán đích có thể được dùng để giải bài toán nguồn. Hướng biến đổi quyết định kết luận độ khó được chuyển theo chiều nào.

Ký hiệu:

\[
A\le_p B
\]

có nghĩa là có thể biến mỗi thể hiện của A thành một thể hiện của B trong thời gian đa thức, đồng thời bảo toàn câu trả lời đúng. Nếu giải được B hiệu quả thì ta cũng giải được A hiệu quả bằng cách biến đổi đầu vào rồi gọi thuật toán giải B.

Vì vậy, nếu A đã được biết là khó, và \(A\le_p B\), thì B ít nhất khó bằng A trong mô hình quy dẫn đang xét. Đây là chiều cần dùng khi muốn chứng minh B khó. Ngược lại, \(B\le_p A\) chỉ cho biết A có thể giải quyết B; riêng quan hệ đó không chứng minh B khó.

Bài học thuộc chương **Quy dẫn và độ khó** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Quy dẫn tạo cầu nối giữa các bài toán: ta có thể chuyển cận dưới hoặc kết quả độ khó từ một bài toán đã hiểu sang một bài toán mới, miễn là chiều biến đổi, tính đúng đắn và chi phí quy dẫn được kiểm soát.

Sau bài học, người học có thể:

- Định nghĩa quy dẫn và đọc đúng ký hiệu \(A\le_p B\).
- Xác định bài toán nguồn và bài toán đích trong một chứng minh.
- Giải thích vì sao \(A\le_p B\) có nghĩa B ít nhất khó bằng A.
- Phân biệt chiều cần thiết khi chứng minh độ khó với chiều dùng để chuyển một thuật toán nhanh.
- Chứng minh tính đúng đắn của phép biến đổi bằng hai chiều kéo theo.
- Tính chi phí biến đổi và độ dài thể hiện mới.
- Chuyển cận dưới thời gian khi chi phí quy dẫn đủ nhỏ.
- Dùng quy dẫn đa thức để chứng minh NP-hard và NP-complete.
- Hiểu ví dụ quy dẫn từ 3SAT sang CLIQUE.
- Phân biệt many-one reduction với Turing reduction.
- Nhận biết giới hạn của quy dẫn trong bài toán tối ưu, xấp xỉ và phân tích thời gian chính xác.
- Tránh đảo chiều quy dẫn hoặc bỏ qua độ phình kích thước.

## 1. Quy dẫn là gì?

Một quy dẫn mô tả cách giải một bài toán A bằng cách sử dụng một bộ giải cho bài toán B. Ta gọi:

- **Bài toán nguồn A:** bài toán ban đầu cần giải hoặc đã biết độ khó.
- **Bài toán đích B:** bài toán mà ta muốn dùng bộ giải của nó.
- **Phép biến đổi f:** chuyển đầu vào x của A thành đầu vào y của B.
- **Bộ giải B:** thuật toán quyết định hoặc giải bài toán B.
- **Bước diễn giải:** chuyển câu trả lời hoặc lời giải của B thành câu trả lời hoặc lời giải cho A.

Sơ đồ thực hiện:

    Đầu vào x của A
          |
          v
    Phép biến đổi f
          |
          v
    Đầu vào y = f(x) của B
          |
          v
    Thuật toán giải B
          |
          v
    Chuyển kết quả về đáp án của A

Nếu phép biến đổi và các bước xử lý phụ có chi phí thấp, một thuật toán nhanh cho B sẽ tạo ra thuật toán nhanh cho A.

### 1.1. Quy dẫn cho bài toán quyết định

Một bài toán quyết định có câu trả lời Có hoặc Không. Với hai bài toán quyết định A và B, quy dẫn many-one từ A sang B là một hàm f sao cho:

\[
\boxed{x\in A\iff f(x)\in B}
\]

Điều kiện này có hai chiều:

- Nếu x là thể hiện Có của A, f(x) phải là thể hiện Có của B.
- Nếu x là thể hiện Không của A, f(x) phải là thể hiện Không của B.

Tương đương, phép biến đổi bảo toàn câu trả lời Có/Không.

Nếu f tính được trong thời gian đa thức theo kích thước đầu vào, ta viết:

\[
A\le_m^p B
\]

hoặc thường viết gọn:

\[
A\le_p B
\]

trong ngữ cảnh đang nói về quy dẫn many-one đa thức.

### 1.2. Vì sao phải bảo toàn cả hai chiều?

Giả sử chỉ chứng minh:

\[
x\in A\Rightarrow f(x)\in B
\]

thì một thể hiện Có của A được chuyển thành thể hiện Có của B, nhưng một thể hiện Không của A có thể cũng chuyển thành Có của B. Bộ giải B khi trả lời Có chưa đủ để kết luận A là Có.

Tương tự, nếu chỉ chứng minh chiều ngược lại, ta chưa bảo đảm các thể hiện Có của A được chuyển đúng.

Với quy dẫn many-one cho bài toán quyết định, cần chứng minh tương đương:

\[
x\in A\iff f(x)\in B
\]

### 1.3. Ví dụ đơn giản

Giả sử A hỏi: “Số nguyên x có chia hết cho 2 không?” và B hỏi: “Số nguyên y có phần dư 0 khi chia cho 2 không?”

Phép biến đổi f(x)=x bảo toàn câu trả lời. Đây là ví dụ rất đơn giản về quy dẫn; nó không cho thấy hai bài toán có độ khó đáng kể khác nhau.

Trong chứng minh độ khó, phép biến đổi thường mã hóa cấu trúc của một bài toán vào thể hiện của bài toán khác.

## 2. Đọc đúng chiều \(A\le_p B\)

Ký hiệu \(A\le_p B\) được đọc là “A quy dẫn đa thức về B”. Hãy hiểu nó theo câu hỏi:

**Nếu đã có bộ giải cho B, ta có thể dùng nó để giải A trong thời gian đa thức không?**

Nếu câu trả lời là Có, hướng quy dẫn là A sang B.

Do đó:

\[
A\le_p B
\quad\Longrightarrow\quad
B\text{ ít nhất khó bằng A}
\]

Cụm “ít nhất khó bằng” cần được hiểu trong phạm vi mô hình và loại quy dẫn đã định nghĩa.

### 2.1. Quy tắc ghi nhớ

| Điều đã biết | Quy dẫn cần xây dựng | Kết luận |
|---|---|---|
| A khó, muốn chứng minh B khó | \(A\le_p B\) | Độ khó của A chuyển sang B |
| B dễ, muốn suy ra A dễ | \(A\le_p B\) | Biến đổi x rồi gọi bộ giải B |
| B quy dẫn về A | \(B\le_p A\) | A có thể giải B nếu giải được A |
| A khó, chỉ biết \(B\le_p A\) | Sai chiều cho mục tiêu chứng minh B khó | Chưa suy ra B khó |

### 2.2. Vì sao chiều quy dẫn mang ý nghĩa độ khó?

Giả sử A là bài toán đã biết khó. Nếu ta có một thuật toán rất nhanh cho B, ta có thể:

1. Nhận đầu vào x của A.
2. Tính y=f(x).
3. Chạy thuật toán nhanh của B trên y.
4. Dùng tính đúng đắn của f để trả lời A.

Nếu toàn bộ các bước này chạy hiệu quả, ta đã có thuật toán hiệu quả cho A. Vì A được biết là khó trong mô hình đang xét, điều đó cho thấy B không thể có bộ giải hiệu quả như giả định, trừ khi các lớp độ phức tạp tương ứng sụp đổ.

### 2.3. Không nên đọc mũi tên như thứ tự dễ đến khó một cách máy móc

Có thể nói A quy dẫn về B nghĩa là B đủ sức giải A. B thường được xem là ít nhất khó bằng A. Nhưng quan hệ này không khẳng định B khó hơn nghiêm ngặt.

Hai bài toán có thể quy dẫn lẫn nhau:

\[
A\le_p B
\quad\text{và}\quad
B\le_p A
\]

Khi đó chúng tương đương theo quy dẫn đa thức many-one trong phạm vi đang xét.

## 3. Định lý chuyển độ khó

**Định lý.** Nếu \(A\le_p B\), thì mọi thuật toán đa thức giải B có thể được dùng để tạo thuật toán đa thức giải A.

Giả sử:

- f tính được trong thời gian đa thức.
- Độ dài f(x) bị chặn bởi một đa thức theo |x|.
- B có thuật toán chạy thời gian đa thức.

Thuật toán giải A thực hiện f rồi gọi bộ giải B. Thành phần của hai thời gian đa thức vẫn là đa thức.

### 3.1. Hệ quả về độ khó

Nếu A là NP-hard và \(A\le_p B\), thì B là NP-hard.

Lý do: mọi bài toán C thuộc NP đều quy dẫn đa thức về A. Do tính bắc cầu:

\[
C\le_p A,\quad A\le_p B
\quad\Longrightarrow\quad C\le_p B
\]

Vì vậy mọi bài toán trong NP đều quy dẫn về B, đúng theo định nghĩa NP-hard dưới quy dẫn đa thức many-one.

### 3.2. Muốn chứng minh NP-complete cần thêm điều kiện

Để chứng minh B là NP-complete, cần hai việc:

1. Chứng minh B là NP-hard.
2. Chứng minh B thuộc NP.

Quy dẫn từ một bài toán NP-complete đã biết chỉ hoàn thành phần NP-hard. Ta vẫn phải chỉ ra rằng một chứng chỉ cho thể hiện Có của B có thể được kiểm tra trong thời gian đa thức.

### 3.3. Ví dụ suy luận

Giả sử A là 3SAT, một bài toán NP-complete đã biết, và ta xây dựng được:

\[
3SAT\le_p B
\]

Khi đó B là NP-hard. Nếu đồng thời chứng minh \(B\in NP\), ta kết luận B là NP-complete.

Nếu ta chỉ xây dựng:

\[
B\le_p 3SAT
\]

thì kết quả cho biết B có thể được giải bằng bộ giải 3SAT. Điều này không chứng minh B NP-hard.

## 4. Ví dụ: quy dẫn từ 3SAT sang CLIQUE

Ta minh họa chiều quy dẫn bằng một phép biến đổi quen thuộc:

\[
\boxed{3SAT\le_p CLIQUE}
\]

### 4.1. Bài toán nguồn 3SAT

Một thể hiện 3SAT là công thức Boolean dạng hội của các mệnh đề, mỗi mệnh đề có tối đa ba literal:

\[
\varphi=C_1\land C_2\land\cdots\land C_k
\]

Một literal là biến \(x\) hoặc phủ định \(\neg x\).

Câu hỏi: có phép gán giá trị Đúng/Sai cho các biến để toàn bộ công thức \(\varphi\) đúng không?

### 4.2. Bài toán đích CLIQUE

Một thể hiện CLIQUE gồm đồ thị vô hướng G=(V,E) và số nguyên t.

Câu hỏi: G có một clique gồm ít nhất t đỉnh không?

Một clique là tập đỉnh mà mọi cặp đỉnh khác nhau trong tập đều có cạnh nối.

### 4.3. Xây dựng đồ thị

Với công thức có k mệnh đề, tạo một đỉnh cho mỗi lần xuất hiện literal trong mỗi mệnh đề.

Nếu mỗi mệnh đề có đúng ba literal, số đỉnh là 3k. Để dễ diễn giải, ta gắn nhãn đỉnh bằng cặp (mệnh đề, literal).

Tạo cạnh giữa hai đỉnh khi và chỉ khi:

1. Hai đỉnh thuộc hai mệnh đề khác nhau.
2. Hai literal tương ứng không mâu thuẫn với nhau.

Ví dụ, literal x và literal \(\neg x\) mâu thuẫn, nên không nối cạnh giữa hai đỉnh đó. Hai literal y và z không phủ định lẫn nhau, nên có thể nối cạnh nếu chúng thuộc hai mệnh đề khác nhau.

Đặt mục tiêu:

\[
t=k
\]

### 4.4. Vì sao công thức thỏa mãn thì có clique kích thước k?

Giả sử \(\varphi\) thỏa mãn. Trong mỗi mệnh đề C_i, ít nhất một literal phải đúng theo phép gán đã chọn.

Chọn một đỉnh đại diện cho một literal đúng trong từng mệnh đề. Ta chọn đúng k đỉnh, mỗi mệnh đề đóng góp một đỉnh.

Hai literal được chọn không thể mâu thuẫn với nhau, vì một phép gán không thể làm cả x và \(\neg x\) cùng đúng. Chúng cũng thuộc hai mệnh đề khác nhau. Theo quy tắc xây dựng, mọi cặp đỉnh được chọn đều có cạnh.

Vì vậy, k đỉnh này tạo thành một clique kích thước k.

### 4.5. Vì sao clique kích thước k thì công thức thỏa mãn?

Giả sử đồ thị có clique gồm k đỉnh.

Không có cạnh giữa hai đỉnh thuộc cùng một mệnh đề. Vì mọi cặp đỉnh trong clique phải có cạnh, clique không thể chứa hai đỉnh cùng mệnh đề.

Có k mệnh đề và clique có k đỉnh, nên clique phải chứa đúng một đỉnh từ mỗi mệnh đề.

Theo quy tắc tạo cạnh, các literal tương ứng với những đỉnh này không mâu thuẫn. Vì vậy ta có thể gán giá trị cho các biến sao cho tất cả literal đã chọn đều đúng: nếu chọn x thì đặt x=True; nếu chọn \(\neg x\) thì đặt x=False. Các biến chưa được ràng buộc có thể gán tùy ý.

Mỗi mệnh đề có một literal được chọn và literal đó đúng. Do đó toàn bộ công thức thỏa mãn.

### 4.6. Kết luận tương đương

Ta đã chứng minh:

\[
\varphi\in3SAT
\iff
(G,k)\in CLIQUE
\]

Phép biến đổi tạo O(k) đỉnh. Có nhiều nhất O(k²) cặp đỉnh cần xét để thêm cạnh, nên thời gian xây dựng là đa thức theo kích thước công thức.

Do đó:

\[
3SAT\le_p CLIQUE
\]

Vì 3SAT NP-complete, CLIQUE là NP-hard. Kết hợp với việc chứng minh CLIQUE thuộc NP, ta có thể kết luận CLIQUE là NP-complete.

### 4.7. Điều gì sẽ xảy ra nếu đảo chiều?

Nếu mục tiêu là chứng minh CLIQUE khó, phép biến đổi vừa rồi có đúng hướng: lấy một công thức 3SAT và tạo thể hiện CLIQUE.

Nếu ta chỉ biến một thể hiện CLIQUE thành một thể hiện 3SAT, tức:

\[
CLIQUE\le_p3SAT
\]

thì ta mới chứng minh rằng có thể dùng bộ giải 3SAT để giải CLIQUE. Điều này không cho thấy CLIQUE khó; bộ giải đích 3SAT vốn đã là bài toán khó đã biết.

Một phép quy dẫn ngược vẫn có thể hữu ích cho mục tiêu khác, chẳng hạn chứng minh CLIQUE không khó hơn 3SAT theo quy dẫn đang xét, nhưng nó không thay thế chứng minh NP-hard cho CLIQUE.

## 5. Quy dẫn như phép mô phỏng thuật toán

Có thể chứng minh chiều quy dẫn bằng cách viết thuật toán giải bài toán nguồn từ bộ giải bài toán đích.

Giả sử \(A\le_p B\) qua hàm f. Thuật toán giải A:

    Solve-A(x):
        y = f(x)
        answer = Solve-B(y)
        return answer

Nếu f bảo toàn Có/Không, kết quả Solve-B(y) chính là câu trả lời cho x.

### 5.1. Tính đúng đắn

Cần chứng minh:

\[
x\in A\iff f(x)\in B
\]

Khi Solve-B trả lời đúng cho f(x), thuật toán Solve-A cũng trả lời đúng cho x.

### 5.2. Độ phức tạp

Gọi:

- \(n=|x|\): kích thước đầu vào A.
- \(r(n)\): thời gian tính f.
- \(s(n)\): cận trên kích thước f(x).
- \(T_B(m)\): thời gian bộ giải B trên đầu vào kích thước m.

Khi đó:

\[
\boxed{
T_A(n)=O(r(n)+T_B(s(n)))
}
\]

Công thức này là cơ sở để chuyển cả kết quả về tính được trong thời gian đa thức lẫn cận thời gian định lượng.

### 5.3. Độ phình kích thước

Phép biến đổi phải tạo thể hiện B có kích thước được kiểm soát. Nếu f tạo đầu ra dài theo hàm mũ của n, một thuật toán đa thức theo kích thước đầu ra có thể trở thành thuật toán mũ theo kích thước đầu vào ban đầu.

Với quy dẫn đa thức, cần:

\[
r(n)\le n^{O(1)}
\]

và:

\[
s(n)\le n^{O(1)}
\]

Không chỉ thời gian tính f mà cả kích thước đầu ra đều phải bị chặn đa thức.

### 5.4. Bước hậu xử lý

Một số quy dẫn không chỉ cần câu trả lời Có/Không mà còn cần chuyển chứng chỉ hoặc lời giải từ B về A. Khi đó phải tính cả chi phí hậu xử lý.

Đối với quy dẫn many-one cho bài toán quyết định, phép biến đổi f bảo toàn câu trả lời nên chỉ cần trả lại Có/Không. Với bài toán tìm kiếm hoặc tối ưu, cần nêu rõ cách chuyển lời giải và chứng minh lời giải thu được hợp lệ.

## 6. Dùng quy dẫn để chuyển cận dưới thời gian

Quy dẫn không chỉ dùng cho NP-hardness. Nó còn có thể chuyển cận dưới định lượng giữa các bài toán.

Giả sử:

- A có cận dưới thời gian trường hợp xấu nhất \(L_A(n)\).
- \(A\le B\) qua phép biến đổi f.
- Chi phí biến đổi là r(n).
- Kích thước lớn nhất của thể hiện B được tạo ra từ đầu vào A kích thước n là s(n).
- \(T_B^{\le s(n)}\) là thời gian trường hợp xấu nhất của bộ giải B trên các thể hiện có kích thước không quá s(n).

Mô phỏng A bằng B cho:

\[
T_A(n)\le c\left(r(n)+T_B^{\le s(n)}\right)
\]

với một hằng số c dương. Vì mọi thuật toán giải A phải tốn ít nhất \(L_A(n)\), ta có:

\[
T_B^{\le s(n)}\ge\frac{L_A(n)}c-r(n)
\]

với cách hiểu là cận trên các thể hiện B có thể được tạo từ những đầu vào A tương ứng. Đặc biệt, nếu \(r(n)=o(L_A(n))\), thì \(T_B^{\le s(n)}=\Omega(L_A(n))\).

### 6.1. Điều kiện để cận dưới chuyển được

Để kết luận một cận dưới có ý nghĩa cho B, cần kiểm tra:

1. Quy dẫn bảo toàn đáp án hoặc lời giải.
2. Chi phí biến đổi nhỏ hơn cận muốn chứng minh, hoặc ít nhất không che khuất nó.
3. Kích thước thể hiện B có quan hệ đủ rõ với kích thước đầu vào A.
4. Chi phí hậu xử lý được tính.
5. Mô hình tính toán của hai cận tương thích.

Nếu chi phí biến đổi đã lớn hơn cận dưới của A, ta không thể suy ra cận tương ứng cho bộ giải B vì phần tốn thời gian có thể nằm hoàn toàn ở bước biến đổi.

### 6.2. Ví dụ về chi phí biến đổi

Giả sử một bài toán A có cận dưới \(\Omega(n\log n)\), nhưng phép biến đổi sang B cần O(n²) thời gian.

Nếu ta dùng một thuật toán B rất nhanh, mô phỏng A vẫn có thể mất O(n²) chỉ để tạo thể hiện B. Vì vậy, cận dưới \(\Omega(n\log n)\) của A không buộc bộ giải B phải tốn \(\Omega(n\log n)\).

Muốn chuyển cận dưới đó một cách hữu ích, ta cần một phép biến đổi có chi phí thấp hơn, chẳng hạn O(n), hoặc một lập luận định lượng khác kiểm soát tổng thời gian.

### 6.3. Theo dõi kích thước đầu ra

Giả sử các thể hiện B được tạo trong họ đầu vào khó có kích thước:

\[
m(n)=\Theta(n^c)
\]

và cận dưới của A là \(\Omega(n^d)\). Nếu chi phí quy dẫn nhỏ hơn đáng kể, từ \(n=\Theta(m^{1/c})\) ta có:

\[
T_B(m)=\Omega(m^{d/c})
\]

trên họ thể hiện được quy dẫn tạo ra. Cần có quan hệ kích thước đủ chặt, chẳng hạn \(m(n)=\Theta(n^c)\), hoặc một lập luận padding phù hợp. Chỉ biết \(|f(x)|\le n^c\) chưa đủ để suy ra trực tiếp cận theo kích thước chính xác m.

Không được chỉ thay n bằng m mà bỏ qua quan hệ giữa hai kích thước.

### 6.4. Cận dưới theo số phép toán

Nếu quy dẫn tạo ra một thể hiện B có kích thước tuyến tính theo n và chỉ dùng O(n) phép toán, còn A cần \(\Omega(n\log n)\) phép toán, thì bộ giải B phải thực hiện đủ công việc để mô phỏng phần vượt quá chi phí biến đổi.

Đây là dạng lập luận thường gặp khi chứng minh một bài toán ít nhất khó bằng một bài toán đã có cận dưới.

## 7. Quy dẫn và NP-hardness

Một bài toán B là NP-hard nếu mọi bài toán trong NP có thể quy dẫn về B theo loại quy dẫn được chọn, thường là quy dẫn many-one đa thức.

Một cách chứng minh phổ biến:

1. Chọn bài toán A đã biết là NP-complete.
2. Xây dựng quy dẫn đa thức \(A\le_p B\).
3. Chứng minh phép biến đổi bảo toàn đáp án.
4. Chứng minh phép biến đổi chạy trong thời gian đa thức.
5. Kết luận B là NP-hard.
6. Nếu muốn kết luận B là NP-complete, chứng minh thêm \(B\in NP\).

### 7.1. Vì sao chỉ cần một bài toán NP-complete đã biết?

Vì A là NP-complete, mọi C thuộc NP đều có:

\[
C\le_p A
\]

Nếu ta còn có:

\[
A\le_p B
\]

thì tính bắc cầu cho:

\[
C\le_p B
\]

Vậy mọi bài toán trong NP đều quy dẫn về B. Đây chính là điều kiện NP-hard.

### 7.2. Không cần B thuộc NP để là NP-hard

NP-hard không yêu cầu bản thân B thuộc NP. Một bài toán tối ưu hoặc một bài toán nằm ngoài NP vẫn có thể là NP-hard theo định nghĩa quy dẫn thích hợp.

Nếu muốn dùng thuật ngữ NP-complete, B phải vừa NP-hard vừa thuộc NP.

### 7.3. Chứng minh B thuộc NP

Với bài toán quyết định B, cần chỉ ra:

- Mỗi thể hiện Có có một chứng chỉ kích thước đa thức.
- Có bộ kiểm tra xác định trong thời gian đa thức.
- Bộ kiểm tra chấp nhận chứng chỉ đúng và từ chối chứng chỉ không hợp lệ.

Ví dụ với CLIQUE, chứng chỉ là danh sách t đỉnh. Bộ kiểm tra xác minh các đỉnh thuộc đồ thị và mọi cặp trong danh sách có cạnh, mất O(t²) phép tra cứu cạnh nếu dùng biểu diễn phù hợp.

## 8. Quy dẫn many-one và Turing

Không phải mọi quy dẫn đều có cùng sức mạnh.

### 8.1. Many-one reduction

Quy dẫn many-one biến một thể hiện x của A thành đúng một thể hiện f(x) của B. Câu trả lời của B trực tiếp cho câu trả lời của A:

\[
x\in A\iff f(x)\in B
\]

Đây là loại quy dẫn thường dùng trong các chứng minh NP-hard cơ bản.

### 8.2. Turing reduction

Quy dẫn Turing cho phép thuật toán giải A gọi bộ giải B như một oracle nhiều lần, có thể dựa vào kết quả trước để tạo truy vấn tiếp theo.

Một Turing reduction có thể mạnh hơn many-one vì không cần gói toàn bộ bài toán A vào một thể hiện B duy nhất.

### 8.3. Hệ quả về chiều

Nếu A Turing-reduces về B, một oracle B đủ để giải A. Do đó, một thuật toán hiệu quả cho B cũng có thể được dùng để giải A trong mô hình quy dẫn tương ứng.

Tuy nhiên, khi phát biểu NP-hard hoặc NP-complete, cần nêu loại quy dẫn đang dùng. Các kết quả chuẩn thường được phát biểu dưới quy dẫn many-one đa thức.

### 8.4. Không tráo đổi loại quy dẫn

Một chứng minh dùng nhiều truy vấn thích nghi không tự động là chứng minh many-one. Nếu định lý yêu cầu many-one, phải xây dựng đúng một thể hiện đích và chứng minh tương đương.

## 9. Tính bắc cầu của quy dẫn

Nếu:

\[
A\le_p B
\quad\text{và}\quad
B\le_p C
\]

thì:

\[
\boxed{A\le_p C}
\]

Giả sử f biến thể hiện A thành B và g biến thể hiện B thành C. Ta dùng hợp thành:

\[
h(x)=g(f(x))
\]

Tính đúng đắn:

\[
x\in A
\iff f(x)\in B
\iff g(f(x))\in C
\]

Vì f và g đều tính được trong thời gian đa thức và kích thước đầu ra của f bị chặn đa thức, phép hợp thành h cũng chạy trong thời gian đa thức.

### 9.1. Chuỗi quy dẫn

Nếu:

\[
A\le_p B,\quad B\le_p C,\quad C\le_p D
\]

thì:

\[
A\le_p D
\]

Điều này cho phép xây dựng một chuỗi chứng minh độ khó. Ta có thể dùng kết quả đã biết của A để chứng minh D khó, miễn mọi mũi tên đều đi đúng chiều và từng phép biến đổi thỏa điều kiện.

### 9.2. Sơ đồ suy luận

    A đã biết NP-hard
          |
          | A <=p B
          v
    B NP-hard
          |
          | B <=p C
          v
    C NP-hard

Mỗi mũi tên phải có một phép biến đổi được chứng minh. Không thể suy ra độ khó của nút cuối nếu một mũi tên bị đảo.

## 10. Chọn bài toán nguồn phù hợp

Để chứng minh B khó, cần chọn A sao cho:

- A đã có kết quả độ khó được chứng minh.
- A có cấu trúc phù hợp để mã hóa vào B.
- Phép biến đổi từ A sang B dễ mô tả và chứng minh.
- Kích thước thể hiện mới tăng không quá nhanh.
- Các ràng buộc của A được biểu diễn chính xác trong B.

### 10.1. Chọn bài toán đã biết độ khó

Thường dùng một bài toán NP-complete quen thuộc như 3SAT, CLIQUE, VERTEX-COVER, HAMILTONIAN-CYCLE hoặc SUBSET-SUM, tùy cấu trúc của B.

Không cần chọn bài toán nguồn có vẻ gần B nhất về tên gọi. Điều quan trọng là có phép mã hóa đúng và có thể chứng minh.

### 10.2. Chọn chiều biến đổi thuận lợi

Nếu B mô tả một cấu trúc đồ thị, có thể chọn A là bài toán logic hoặc bài toán tổ hợp mà các ràng buộc có thể mã hóa thành đỉnh, cạnh hoặc trọng số.

Nếu B mô tả lịch biểu, có thể chọn bài toán nguồn có các lựa chọn và xung đột có thể mã hóa thành tài nguyên và thời điểm.

Hãy bắt đầu từ câu hỏi: “Nếu có bộ giải B, làm sao dùng nó để giải A?” Câu hỏi này thường giúp xác định đúng chiều.

### 10.3. Tránh chọn nguồn quá phức tạp

Một bài toán nguồn đã biết NP-hard nhưng phép biến đổi rất khó chứng minh có thể khiến chứng minh dài và dễ sai. Chọn một nguồn có cấu trúc phù hợp thường giúp làm rõ cả hai chiều đúng đắn.

## 11. Chứng minh tính đúng đắn của một quy dẫn

Một phép biến đổi thường cần hai phần chứng minh.

Giả sử f ánh xạ thể hiện x của A sang thể hiện y=f(x) của B.

### 11.1. Chiều thuận

Giả sử x là thể hiện Có của A. Từ một nghiệm của A, xây dựng hoặc suy ra một nghiệm của B.

Mục tiêu:

\[
x\in A\Rightarrow f(x)\in B
\]

### 11.2. Chiều đảo

Giả sử f(x) là thể hiện Có của B. Từ nghiệm của B, xây dựng hoặc suy ra một nghiệm của A.

Mục tiêu:

\[
f(x)\in B\Rightarrow x\in A
\]

Chiều này thường là nơi phát hiện phép biến đổi có tạo ra nghiệm giả hay không.

### 11.3. Chứng minh chi phí

Sau khi chứng minh tương đương, cần phân tích:

- Số đối tượng được tạo.
- Số cạnh, ràng buộc hoặc phần tử được thêm.
- Chi phí kiểm tra các cặp.
- Chi phí mã hóa dữ liệu.
- Kích thước đầu ra.
- Thời gian thực hiện từng bước.

Nếu đầu vào A có kích thước n, phải chứng minh các đại lượng này bị chặn bởi đa thức theo n.

### 11.4. Khuôn mẫu

Một chứng minh quy dẫn có thể trình bày:

**Xây dựng:** Từ thể hiện x của A, tạo thể hiện y=f(x) của B theo quy tắc ...

**Tính đúng đắn:** Chứng minh x là Có khi và chỉ khi y là Có.

**Độ phức tạp:** Phép biến đổi tạo tối đa ... đối tượng và ... quan hệ, do đó chạy trong thời gian đa thức.

**Kết luận:** \(A\le_p B\). Vì A đã biết là NP-hard, B là NP-hard.

## 12. Quy dẫn cho bài toán tối ưu

Bài toán tối ưu yêu cầu tìm một lời giải tốt nhất theo hàm mục tiêu, thay vì chỉ trả lời Có/Không.

Ví dụ:

- Tìm clique lớn nhất.
- Tìm đường đi ngắn nhất.
- Tìm lịch có tổng độ trễ nhỏ nhất.
- Tìm tập phủ có kích thước nhỏ nhất.

Một phép biến đổi giữa hai bài toán tối ưu cần bảo toàn nhiều thông tin hơn việc giữ nguyên câu trả lời Có/Không.

### 12.1. Bảo toàn nghiệm

Một quy dẫn tối ưu thường cần chỉ ra:

- Nghiệm khả thi của A chuyển thành nghiệm khả thi của B.
- Nghiệm của B có thể chuyển ngược thành nghiệm của A.
- Giá trị mục tiêu liên hệ theo một công thức hoặc cận xác định.
- Nghiệm tối ưu của B giúp suy ra nghiệm tối ưu của A.

Không phải mọi quy dẫn many-one giữa các phiên bản quyết định đều tự động cho quy dẫn giữa phiên bản tối ưu.

### 12.2. Ngưỡng quyết định

Có thể chuyển bài toán tối ưu thành bài toán quyết định bằng một ngưỡng K.

Ví dụ, với bài toán clique lớn nhất, câu hỏi quyết định là:

“Đồ thị có clique kích thước ít nhất K không?”

Nếu giải được phiên bản tối ưu, ta có thể trả lời phiên bản quyết định bằng cách so sánh giá trị tối ưu với K.

Chiều ngược lại có thể cần nhiều truy vấn quyết định hoặc tìm kiếm nhị phân trên ngưỡng, tùy miền giá trị và cách trích xuất nghiệm.

### 12.3. Quy dẫn bảo toàn xấp xỉ

Trong nghiên cứu thuật toán xấp xỉ, cần quy dẫn giữ được quan hệ giữa chất lượng nghiệm, chẳng hạn:

\[
\text{OPT}_B \quad\text{và}\quad \text{OPT}_A
\]

Một quy dẫn chỉ bảo toàn khả năng tồn tại nghiệm chính xác có thể không bảo toàn tỷ lệ xấp xỉ. Vì vậy, khi chứng minh độ khó xấp xỉ, phải nêu loại quy dẫn cụ thể và cách nó biến đổi giá trị mục tiêu.

## 13. Quy dẫn và các cận dưới định lượng tinh hơn

NP-hardness cho biết không có thuật toán đa thức nếu \(P\ne NP\), nhưng nó thường không cung cấp ngay một cận thời gian như \(\Omega(n^2)\) hoặc \(\Omega(n\log n)\).

Muốn chứng minh cận định lượng, cần quy dẫn giữ kích thước và thời gian đủ chặt.

### 13.1. Fine-grained reduction

Một quy dẫn tinh (fine-grained reduction) kiểm soát chính xác:

- Kích thước đầu vào nguồn.
- Kích thước đầu vào đích.
- Chi phí phép biến đổi.
- Số lần gọi bộ giải đích.
- Mức cải thiện thời gian giả định.

Mục tiêu là chứng minh rằng một thuật toán nhanh hơn đáng kể cho B sẽ tạo ra thuật toán nhanh hơn giả định cho A.

### 13.2. Ví dụ dạng suy luận

Giả sử A có giả thuyết cận dưới \(n^2\) trong một mô hình cụ thể. Nếu mỗi thể hiện A kích thước n được biến thành một thể hiện B kích thước \(\Theta(n)\) trong O(n) thời gian, và một thuật toán B chạy \(O(m^{2-\varepsilon})\), thì mô phỏng sẽ giải A trong:

\[
O(n+n^{2-\varepsilon})
=O(n^{2-\varepsilon})
\]

Điều này mâu thuẫn với giả thuyết cận dưới của A. Do đó B không thể có thuật toán thời gian \(O(m^{2-\varepsilon})\) nếu giả thuyết nguồn đúng.

Đây là dạng lập luận có điều kiện theo một giả thuyết độ phức tạp. Không được trình bày giả thuyết đó như một định lý đã chứng minh.

### 13.3. Chi phí quy dẫn không được che lấp cải thiện

Nếu biến đổi tốn O(n²), thì dù bộ giải B chạy rất nhanh, thuật toán A mô phỏng vẫn có thể tốn O(n²). Khi đó ta không thể suy ra mâu thuẫn với cận dưới nguồn.

Để chuyển một cận tinh, chi phí quy dẫn thường phải nhỏ hơn thời gian mục tiêu hoặc được kiểm soát bằng một phép phân tích khác.

## 14. Các kiểu kết luận khác nhau từ cùng một quy dẫn

Giả sử đã chứng minh \(A\le_p B\). Tùy thông tin đã biết, ta có thể kết luận:

| Thông tin bổ sung | Kết luận hợp lệ |
|---|---|
| A thuộc P | Chưa đủ để kết luận B thuộc P |
| B thuộc P | A thuộc P |
| A NP-hard | B NP-hard |
| B thuộc NP và A NP-hard | B NP-complete |
| A có cận dưới định lượng | Có thể chuyển sang B nếu chi phí và kích thước quy dẫn phù hợp |
| B NP-hard | Không suy ra A NP-hard chỉ từ \(A\le_p B\) |
| A NP-complete | B NP-hard, chưa đủ để kết luận B thuộc NP |

Điểm cần nhớ: quy dẫn cho phép chuyển khả năng giải từ bài toán đích về bài toán nguồn; vì vậy, độ khó được truyền từ nguồn sang đích.

## 15. Quan hệ tương đương theo quy dẫn

Nếu có cả hai chiều:

\[
A\le_p B
\quad\text{và}\quad
B\le_p A
\]

thì A và B tương đương theo quy dẫn đa thức many-one.

Điều đó có nghĩa mỗi bài toán có thể được giải đa thức bằng cách dùng bộ giải của bài toán còn lại, với chi phí biến đổi đa thức.

### 15.1. Không có nghĩa hai bài toán giống hệt nhau

Hai bài toán có thể có cách phát biểu, cấu trúc dữ liệu, đầu ra và thuật toán cụ thể rất khác nhau. Tương đương theo quy dẫn chỉ nói chúng mô phỏng được nhau trong phạm vi quy dẫn.

### 15.2. Tương đương không xác định hằng số thời gian

Một quy dẫn có thể làm tăng kích thước đầu vào đáng kể. Vì vậy, hai bài toán tương đương theo quy dẫn đa thức có thể khác nhau nhiều về thời gian thực tế hoặc cận tiệm cận tinh.

### 15.3. Tương đương NP-hardness

Nếu A và B NP-complete, chúng quy dẫn đa thức lẫn nhau theo định nghĩa chuẩn. Tuy nhiên, để chứng minh một bài toán mới NP-complete, ta thường chỉ cần một chiều từ bài toán NP-complete đã biết sang bài toán mới, rồi chứng minh bài toán mới thuộc NP.

## 16. Quy trình kiểm tra chiều quy dẫn

Trước khi viết chứng minh, hãy trả lời lần lượt:

1. Bài toán nào đã biết khó?
2. Bài toán nào đang muốn chứng minh khó?
3. Nếu có bộ giải cho bài toán đích, ta có giải được bài toán nguồn không?
4. Phép biến đổi nhận đầu vào của bài toán nào?
5. Phép biến đổi tạo đầu vào của bài toán nào?
6. Câu trả lời Có/Không có được bảo toàn theo cả hai chiều không?
7. Phép biến đổi chạy trong thời gian đa thức không?
8. Kích thước đầu ra tăng tối đa bao nhiêu?
9. Có bước hậu xử lý hoặc trích xuất nghiệm không?
10. Loại quy dẫn có đúng với định lý muốn áp dụng không?
11. Nếu chuyển cận thời gian, chi phí biến đổi có nhỏ hơn cận cần chứng minh không?
12. Nếu kết luận NP-complete, đã chứng minh bài toán đích thuộc NP chưa?

### 16.1. Câu hỏi kiểm tra hướng mũi tên

Hãy thử giả sử có một thuật toán rất nhanh cho B.

- Ta có thể dùng nó để giải A không?
- Nếu có, thì A quy dẫn về B.
- Nếu A đã biết khó, B phải ít nhất khó bằng A.

Đây là cách tự kiểm tra chiều quy dẫn trước khi bắt đầu chứng minh.

## 17. Những lỗi thường gặp

1. **Đảo chiều quy dẫn.** Muốn chứng minh B khó từ A khó thì cần \(A\le_p B\), không phải \(B\le_p A\).
2. **Chỉ chứng minh một chiều đúng đắn.** Quy dẫn many-one cho bài toán quyết định cần \(x\in A\iff f(x)\in B\).
3. **Không nêu rõ bài toán nguồn và đích.** Người đọc không biết phép biến đổi đang đi từ đâu đến đâu.
4. **Chỉ mô tả cách tạo thể hiện mà không chứng minh tương đương.** Một cấu trúc được tạo ra chưa đủ để chứng minh quy dẫn.
5. **Bỏ qua chi phí xây dựng.** Phép biến đổi phải chạy trong thời gian đa thức nếu muốn dùng quy dẫn đa thức.
6. **Bỏ qua kích thước đầu ra.** Bộ giải B chạy đa thức theo đầu vào mới chỉ giúp A chạy đa thức nếu đầu vào mới có kích thước đa thức.
7. **Nhầm NP-hard với NP-complete.** NP-complete cần thêm điều kiện thuộc NP.
8. **Cho rằng B NP-hard thì mọi bài toán A quy dẫn về B đều NP-hard.** Kết luận độ khó không truyền ngược theo hướng đó.
9. **Dùng quy dẫn Turing khi định lý yêu cầu many-one.** Phải đúng loại quy dẫn.
10. **Bỏ qua bước chuyển nghiệm.** Với bài toán tìm kiếm hoặc tối ưu, cần chỉ ra cách khôi phục nghiệm hợp lệ.
11. **Chuyển cận thời gian mà không trừ chi phí quy dẫn.** Chi phí biến đổi có thể chiếm toàn bộ thời gian.
12. **Không theo dõi quan hệ kích thước n và m.** Cận theo n phải được chuyển chính xác sang kích thước thể hiện B.
13. **Dùng quy dẫn quyết định để kết luận khó xấp xỉ.** Cần loại quy dẫn bảo toàn xấp xỉ thích hợp.
14. **Coi NP-hard đồng nghĩa với không có thuật toán.** NP-hard không có nghĩa không thể giải; nó nói về hệ quả độ phức tạp nếu tồn tại thuật toán thuộc lớp nhất định.
15. **Coi quy dẫn đa thức là bảo đảm chạy nhanh trong thực tế.** Đa thức bậc lớn hoặc hằng số lớn vẫn có thể rất tốn kém.
16. **Không kiểm tra tính bắc cầu của các bước.** Mỗi mũi tên trong chuỗi quy dẫn phải được chứng minh riêng.

## 18. Bài tập tự kiểm tra

### Bài 1: Đọc ký hiệu

\(A\le_p B\) có nghĩa là gì?

**Đáp án:**

Có phép biến đổi tính được trong thời gian đa thức, bảo toàn câu trả lời, đưa thể hiện A thành thể hiện B. Nếu giải được B hiệu quả thì có thể giải A hiệu quả.

### Bài 2: Chiều chứng minh NP-hard

A đã biết NP-complete. Muốn chứng minh B NP-hard, cần xây dựng chiều nào?

**Đáp án:**

\[
A\le_p B
\]

Phải biến thể hiện A thành thể hiện B.

### Bài 3: Chiều ngược

Nếu chỉ chứng minh \(B\le_p A\) và A NP-hard, có kết luận B NP-hard được không?

**Đáp án:**

Không. Kết quả chỉ cho biết bộ giải A có thể được dùng để giải B. Nó không chuyển độ khó từ A sang B.

### Bài 4: Chứng minh NP-complete

Ngoài việc chứng minh A NP-complete và \(A\le_p B\), cần chứng minh gì để kết luận B NP-complete?

**Đáp án:**

Cần chứng minh thêm \(B\in NP\).

### Bài 5: Hai chiều đúng đắn

Với quy dẫn many-one cho bài toán quyết định, điều kiện bảo toàn đáp án là gì?

**Đáp án:**

\[
x\in A\iff f(x)\in B
\]

Phải chứng minh cả chiều thuận và chiều đảo.

### Bài 6: Chi phí mô phỏng

Phép biến đổi f tốn O(n²), thể hiện B có kích thước O(n²), và bộ giải B tốn O(m). Thời gian mô phỏng A là bao nhiêu?

**Đáp án:**

\[
O(n^2)+O(n^2)=O(n^2)
\]

vì m=O(n²).

### Bài 7: Kích thước đầu ra

Vì sao quy dẫn đa thức phải kiểm soát kích thước f(x), ngoài thời gian tính f?

**Đáp án:**

Bộ giải B chạy đa thức theo kích thước thể hiện mới. Nếu f(x) có kích thước mũ theo n, thời gian đa thức theo m có thể trở thành thời gian mũ theo n.

### Bài 8: 3SAT sang CLIQUE

Trong quy dẫn 3SAT sang CLIQUE, tạo bao nhiêu đỉnh khi công thức có k mệnh đề, mỗi mệnh đề có ba literal?

**Đáp án:**

Có 3k đỉnh, mỗi lần xuất hiện literal tạo một đỉnh.

### Bài 9: Điều kiện nối cạnh

Vì sao không nối cạnh giữa hai đỉnh biểu diễn literal x và \(\neg x\)?

**Đáp án:**

Hai literal mâu thuẫn, không thể cùng đúng dưới một phép gán. Một clique chọn các literal tương thích nên không được chứa cặp đó.

### Bài 10: Clique kích thước k

Vì sao clique kích thước k trong đồ thị được xây dựng phải chọn đúng một đỉnh từ mỗi trong k mệnh đề?

**Đáp án:**

Không có cạnh giữa hai đỉnh cùng mệnh đề. Clique không thể chọn hai đỉnh từ cùng một mệnh đề. Có k đỉnh và k mệnh đề nên mỗi mệnh đề đóng góp đúng một đỉnh.

### Bài 11: Tính bắc cầu

Nếu \(A\le_p B\) và \(B\le_p C\), ta kết luận gì?

**Đáp án:**

\[
A\le_p C
\]

Dùng hợp thành hai phép biến đổi.

### Bài 12: Chuyển cận dưới

A có cận dưới \(\Omega(n\log n)\), nhưng phép biến đổi A sang B tốn O(n²). Có thể suy ra bộ giải B cần \(\Omega(n\log n)\) không?

**Đáp án:**

Không từ lập luận đó. Chi phí quy dẫn O(n²) đã lớn hơn cận nguồn, nên nó có thể chiếm toàn bộ thời gian mô phỏng A.

### Bài 13: Turing reduction

Một thuật toán giải A được phép gọi bộ giải B nhiều lần, với truy vấn sau phụ thuộc kết quả truy vấn trước. Đây có phải dạng many-one cơ bản không?

**Đáp án:**

Không. Đây là đặc trưng của Turing reduction. Many-one tạo một thể hiện B duy nhất từ mỗi thể hiện A.

### Bài 14: NP-hard và NP-complete

Một bài toán B đã được chứng minh NP-hard nhưng chưa chứng minh thuộc NP. Có thể gọi B NP-complete không?

**Đáp án:**

Không. Cần chứng minh thêm \(B\in NP\).

### Bài 15: Chiều dùng thuật toán nhanh

Nếu \(A\le_p B\) và B có thuật toán đa thức, ta suy ra điều gì?

**Đáp án:**

A cũng có thuật toán đa thức: biến đổi đầu vào A thành thể hiện B, chạy bộ giải B rồi trả kết quả.

### Bài 16: Kiểm tra hướng mũi tên

Muốn chứng minh bài toán lịch biểu B khó bằng một bài toán phân hoạch A đã biết NP-hard, ta nên hỏi câu nào trước?

**Đáp án:**

“Hãy biến một thể hiện A thành thể hiện B như thế nào để câu trả lời được bảo toàn?” Nếu xây dựng được phép biến đổi đa thức, ta có \(A\le_p B\), đúng hướng chuyển độ khó.

## 19. Kết luận về chiều quy dẫn khi chứng minh cận dưới hoặc độ khó

Quy dẫn \(A\le_p B\) có nghĩa là ta có thể biến một thể hiện của A thành thể hiện của B trong thời gian đa thức và bảo toàn câu trả lời. Vì vậy, một bộ giải hiệu quả cho B sẽ tạo ra bộ giải hiệu quả cho A. Độ khó được chuyển từ bài toán nguồn A sang bài toán đích B.

Muốn chứng minh B NP-hard từ một bài toán A đã biết NP-hard, phải xây dựng:

\[
A\le_p B
\]

và chứng minh phép biến đổi đúng theo cả hai chiều, chạy trong thời gian đa thức, đồng thời tạo đầu vào có kích thước đa thức. Để kết luận B NP-complete, cần chứng minh thêm B thuộc NP. Ví dụ \(3SAT\le_p CLIQUE\) tạo một đỉnh cho mỗi lần xuất hiện literal và nối các literal tương thích thuộc những mệnh đề khác nhau; công thức thỏa mãn khi và chỉ khi đồ thị có clique kích thước bằng số mệnh đề.

Quy dẫn cũng chuyển cận dưới thời gian nếu chi phí biến đổi và độ phình kích thước đủ nhỏ. Phải tính cả bước hậu xử lý và biểu diễn cận theo kích thước đầu vào đích. Một quy dẫn đa thức đủ cho kết luận NP-hardness nhưng có thể chưa đủ để chuyển một cận thời gian tinh nếu chi phí biến đổi đã lớn hơn cận nguồn.

Trước khi hoàn tất một chứng minh, hãy tự hỏi: “Nếu có bộ giải cho bài toán đích, tôi có giải được bài toán nguồn không?” Câu trả lời xác định chiều mũi tên. Giữ đúng chiều này, chứng minh hai chiều bảo toàn đáp án và kiểm soát chi phí quy dẫn là nền tảng để chuyển kết quả độ khó một cách chính xác.

