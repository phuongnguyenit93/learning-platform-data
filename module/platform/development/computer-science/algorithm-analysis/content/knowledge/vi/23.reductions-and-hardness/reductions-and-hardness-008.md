# NP-khó, NP-đầy đủ và điều kiện chứng minh tương ứng

Khi nghiên cứu độ khó tính toán, hai nhãn **NP-khó** (*NP-hard*) và **NP-đầy đủ** (*NP-complete*) thường xuất hiện cùng nhau, nhưng chúng không có cùng ý nghĩa. NP-khó nói rằng một bài toán khó ít nhất bằng mọi bài toán trong NP theo một loại phép quy dẫn được xác định. NP-đầy đủ yêu cầu thêm bài toán đó thuộc NP, nghĩa là lời giải “có” có thể được kiểm chứng trong thời gian đa thức.

Để chứng minh một bài toán mới là NP-khó hoặc NP-đầy đủ, kỹ thuật chuẩn là quy dẫn đa thức từ một bài toán đã biết khó. Chiều quy dẫn rất quan trọng: muốn chứng minh bài toán đích \(B\) khó, ta quy dẫn một bài toán khó đã biết \(A\) **về** \(B\), tức \(A\le_p B\). Nếu muốn kết luận NP-đầy đủ, sau đó phải chứng minh thêm \(B\in NP\).

## 1. Nhắc lại lớp P và NP

Các định nghĩa NP-khó và NP-đầy đủ được xây dựng trên các bài toán quyết định, tức bài toán có câu trả lời Có hoặc Không.

### Lớp P

P là lớp các bài toán quyết định có thuật toán tất định giải được trong thời gian đa thức theo kích thước đầu vào. Ví dụ, kiểm tra một đồ thị có liên thông hay không có thể thực hiện bằng BFS hoặc DFS trong thời gian \(O(V+E)\).

### Lớp NP

NP là lớp các bài toán quyết định mà với mỗi đầu vào có câu trả lời Có, tồn tại một **chứng chỉ** (*certificate*) có độ dài đa thức để một bộ kiểm chứng tất định xác nhận trong thời gian đa thức.

Một ngôn ngữ \(L\) thuộc NP nếu tồn tại bộ kiểm chứng \(V\) và đa thức \(p\) sao cho:

\[
x\in L
\iff
\exists y,\ |y|\le p(|x|):
V(x,y)=1,
\]

trong đó \(V\) chạy trong thời gian đa thức theo kích thước đầu vào và chứng chỉ.

Có thể hiểu:

- \(x\) là thể hiện bài toán.
- \(y\) là chứng chỉ cho câu trả lời Có.
- Bộ kiểm chứng xác nhận chứng chỉ có hợp lệ hay không.
- Nếu đáp án là Không, không tồn tại chứng chỉ hợp lệ nào.

Ví dụ, với bài toán SAT, chứng chỉ là một phép gán giá trị đúng/sai cho các biến. Bộ kiểm chứng thay các giá trị đó vào công thức Boolean và kiểm tra công thức có đúng hay không. Việc kiểm tra một phép gán mất thời gian đa thức theo độ dài công thức, nên SAT thuộc NP.

P nằm trong NP vì nếu có thuật toán giải quyết một bài toán trong thời gian đa thức, ta có thể dùng chính thuật toán đó để kiểm chứng câu trả lời mà không cần chứng chỉ bổ sung. Tuy nhiên, hiện chưa biết P có bằng NP hay không.

## 2. Quy dẫn đa thức là gì?

Một quy dẫn đa thức từ bài toán quyết định \(A\) sang bài toán quyết định \(B\), ký hiệu:

\[
\boxed{A\le_p B,}
\]

là một hàm biến đổi \(f\) có thể tính trong thời gian đa thức, thỏa:

\[
\boxed{
x\in A\iff f(x)\in B.
}
\]

Nói cách khác, \(f\) chuyển mỗi thể hiện của \(A\) thành một thể hiện của \(B\), đồng thời bảo toàn câu trả lời Có/Không.

Quy dẫn phải đáp ứng hai yêu cầu:

1. **Tính được hiệu quả:** tính \(f(x)\) mất thời gian đa thức theo kích thước \(x\).
2. **Bảo toàn đáp án:** \(x\) là thể hiện Có của \(A\) khi và chỉ khi \(f(x)\) là thể hiện Có của \(B\).

Quy dẫn không cần giữ nguyên cấu trúc hay kích thước chính xác của đầu vào. Nó được phép tạo một thể hiện khác, miễn là kích thước đầu ra và thời gian xây dựng đều bị chặn đa thức.

### Hệ quả về độ khó

Nếu \(A\le_p B\), một thuật toán đa thức giải \(B\) sẽ tạo ra thuật toán đa thức giải \(A\):

1. Tính \(f(x)\) trong thời gian đa thức.
2. Chạy thuật toán giải \(B\) trên \(f(x)\).
3. Trả lại câu trả lời đó cho \(x\), vì quy dẫn bảo toàn đáp án.

Do đó, \(B\) ít nhất khó bằng \(A\) trong mô hình quy dẫn này. Đây là lý do phải quy dẫn **từ bài toán đã biết khó sang bài toán cần chứng minh khó**.

## 3. NP-khó

Một bài toán quyết định \(B\) là NP-khó nếu mọi bài toán \(A\) thuộc NP đều quy dẫn đa thức về \(B\):

\[
\boxed{
\forall A\in NP,\quad A\le_p B.
}
\]

Có thể dùng một bài toán NP-đầy đủ đã biết làm điểm xuất phát. Nếu \(A\) đã NP-đầy đủ và:

\[
A\le_p B,
\]

thì \(B\) là NP-khó. Lý do là mọi bài toán trong NP quy dẫn về \(A\), và quy dẫn đa thức có tính bắc cầu.

NP-khó mô tả độ khó tương đối. Nó **không yêu cầu** bài toán quyết định \(B\) thuộc NP; chẳng hạn, một ngôn ngữ NP-khó không nhất thiết có chứng chỉ được kiểm chứng trong thời gian đa thức. Khi mở rộng khái niệm sang bài toán tối ưu hóa hoặc bài toán không phải quyết định, cần nêu loại quy dẫn phù hợp; một cách phổ biến là xét phiên bản quyết định liên quan.

Với bài toán tối ưu hóa, cách nói “NP-khó” thường được thiết lập bằng cách xét phiên bản quyết định liên quan hoặc dùng một khái niệm quy dẫn phù hợp cho tối ưu hóa. Cần nêu rõ phiên bản và loại quy dẫn đang sử dụng.

## 4. NP-đầy đủ

Một bài toán quyết định \(B\) là NP-đầy đủ nếu đồng thời:

1. \(B\in NP\).
2. \(B\) là NP-khó.

Viết gọn:

\[
\boxed{
B\text{ là NP-đầy đủ}
\iff
B\in NP\ \land\ B\text{ là NP-khó}.
}
\]

NP-đầy đủ là nhóm các bài toán nằm trong NP và có độ khó đại diện cho toàn bộ NP: mọi bài toán trong NP đều có thể quy dẫn đa thức về chúng.

### Bảng phân biệt

| Thuộc tính | NP-khó | NP-đầy đủ |
|---|---|---|
| Khó ít nhất bằng mọi bài toán trong NP | Có | Có |
| Bắt buộc thuộc NP | Không | Có |
| Bắt buộc là bài toán quyết định | Không, có thể mở rộng khái niệm sang tối ưu hóa | Có trong định nghĩa chuẩn |
| Cần chứng minh quy dẫn từ bài toán NP-khó đã biết | Có | Có |
| Cần chứng chỉ được kiểm chứng đa thức | Không | Có |

Vì vậy, chứng minh NP-khó chưa đủ để kết luận NP-đầy đủ. Phần kiểm tra \(B\in NP\) là một nghĩa vụ chứng minh riêng.

## 5. Chiều quy dẫn quyết định kết luận

Giả sử \(A\) là một bài toán NP-đầy đủ đã biết và \(B\) là bài toán cần nghiên cứu.

~~~mermaid
flowchart TD
    A["A: bài toán đã biết NP-khó"] -->|"A ≤p B"| B["B: bài toán cần chứng minh NP-khó"]
    B --> C{"B có thuộc NP?"}
    C -->|"Có"| D["B là NP-đầy đủ"]
    C -->|"Không hoặc chưa chứng minh"| E["Chỉ kết luận được NP-khó"]
~~~

Nếu \(B\) còn thuộc NP, ta kết luận \(B\) NP-đầy đủ.

Nếu chứng minh theo chiều ngược:

\[
B\le_p A,
\]

thì ta chỉ cho thấy \(B\) không khó hơn \(A\) theo quy dẫn đó. Nếu \(A\) đã có thuật toán đa thức, phép quy dẫn này có thể giúp suy ra \(B\) cũng giải được trong thời gian đa thức. Nó không chứng minh \(B\) NP-khó.

Một mẹo kiểm tra hướng quy dẫn là hỏi: “Nếu tôi có bộ giải nhanh cho bài toán đích \(B\), tôi có dùng nó để giải bài toán khó đã biết \(A\) không?” Nếu câu trả lời là Có, hướng quy dẫn có thể đang đúng.

## 6. Ví dụ: quy dẫn 3-SAT về CLIQUE

Ta minh họa cách chứng minh một bài toán là NP-đầy đủ bằng quy dẫn từ 3-SAT sang CLIQUE.

### Hai bài toán

**3-SAT:** Cho công thức Boolean dạng hội của các mệnh đề, mỗi mệnh đề có ba literal. Hỏi có phép gán biến nào làm công thức đúng không?

Ví dụ:

\[
F=(x_1\lor\neg x_2\lor x_3)
\land
(\neg x_1\lor x_2\lor x_4).
\]

**CLIQUE:** Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\). Hỏi có tập \(k\) đỉnh mà mọi cặp đỉnh trong tập đều được nối bởi một cạnh không?

Ta dùng sự kiện 3-SAT là NP-đầy đủ làm bài toán nguồn.

### Xây dựng đồ thị

Giả sử công thức 3-SAT có \(m\) mệnh đề:

\[
F=C_1\land C_2\land\cdots\land C_m.
\]

Mỗi mệnh đề có ba literal. Xây dựng đồ thị \(G\):

1. Tạo một đỉnh cho mỗi lần xuất hiện của một literal trong một mệnh đề. Tổng cộng có \(3m\) đỉnh.
2. Không nối hai đỉnh thuộc cùng một mệnh đề.
3. Với hai đỉnh thuộc hai mệnh đề khác nhau, nối chúng nếu hai literal tương ứng không mâu thuẫn, tức không phải một biến và phủ định của chính biến đó.
4. Đặt \(k=m\).

Đồ thị có \(3m\) đỉnh và số cạnh không vượt quá \(O(m^2)\). Có thể xây dựng bằng cách xét mọi cặp đỉnh, nên thời gian quy dẫn là đa thức.

### Chiều thuận: công thức thỏa được thì có clique kích thước m

Giả sử có một phép gán làm \(F\) đúng. Mỗi mệnh đề \(C_i\) có ít nhất một literal đúng. Chọn một đỉnh tương ứng với một literal đúng trong mỗi mệnh đề.

Ta chọn đúng \(m\) đỉnh. Không có hai đỉnh nào thuộc cùng một mệnh đề, vì ta chỉ chọn một literal cho mỗi mệnh đề.

Hai literal được chọn không thể mâu thuẫn: nếu một literal là \(x\) và literal kia là \(\neg x\), chúng không thể đồng thời đúng dưới cùng một phép gán. Vì vậy, theo cách xây dựng, mọi cặp đỉnh được chọn đều có cạnh nối.

Do đó, các đỉnh được chọn tạo thành một clique kích thước \(m=k\).

### Chiều đảo: có clique kích thước m thì công thức thỏa được

Giả sử \(G\) có một clique gồm \(m\) đỉnh.

Không có cạnh giữa hai đỉnh thuộc cùng một mệnh đề. Vì vậy clique không thể chứa hai đỉnh từ cùng một mệnh đề. Có đúng \(m\) mệnh đề và clique có \(m\) đỉnh, nên clique chứa đúng một đỉnh từ mỗi mệnh đề.

Do mọi cặp đỉnh trong clique được nối, không có hai literal được chọn nào mâu thuẫn nhau. Ta có thể gán giá trị cho các biến để mọi literal được chọn đều đúng; các biến chưa xuất hiện trong những literal được chọn có thể gán tùy ý.

Mỗi mệnh đề có một literal được chọn và literal đó đúng. Vì vậy tất cả mệnh đề đều đúng, tức \(F\) thỏa được.

Ta đã chứng minh:

\[
\boxed{
F\in 3\text{-SAT}
\iff
(G,m)\in CLIQUE.
}
\]

Kết hợp với việc xây dựng \(G\) trong thời gian đa thức:

\[
3\text{-SAT}\le_p CLIQUE.
\]

Vì 3-SAT NP-khó, CLIQUE là NP-khó.

### Kiểm tra CLIQUE thuộc NP

Chứng chỉ cho một thể hiện Có là danh sách \(k\) đỉnh. Bộ kiểm chứng:

1. Kiểm tra danh sách có đúng \(k\) đỉnh phân biệt.
2. Với mọi cặp đỉnh trong danh sách, kiểm tra có cạnh nối hay không.

Có \(O(k^2)\) cặp, nên việc kiểm tra là đa thức theo kích thước đồ thị. Vì vậy:

\[
CLIQUE\in NP.
\]

CLIQUE vừa NP-khó vừa thuộc NP, nên:

\[
\boxed{CLIQUE\text{ là NP-đầy đủ}.}
\]

## 7. Quy trình chứng minh một bài toán mới NP-khó

Giả sử bài toán đích là \(B\). Có thể dùng quy trình sau:

1. **Chốt phiên bản bài toán:** xác định rõ đầu vào, điều kiện hợp lệ và câu trả lời Có/Không.
2. **Chọn bài toán nguồn \(A\):** ưu tiên một bài toán đã được chứng minh NP-đầy đủ hoặc NP-khó.
3. **Thiết kế phép biến đổi:** xây dựng \(f(x)\) từ thể hiện \(x\) của \(A\) sang thể hiện của \(B\).
4. **Chứng minh thời gian đa thức:** phân tích kích thước đầu ra và thời gian tạo \(f(x)\).
5. **Chứng minh hai chiều:** chứng minh \(x\in A\Rightarrow f(x)\in B\), rồi chứng minh \(f(x)\in B\Rightarrow x\in A\).
6. **Kết luận NP-khó:** từ \(A\le_p B\) và tính NP-khó của \(A\), suy ra \(B\) NP-khó.

Nếu mục tiêu là NP-đầy đủ, tiếp tục:

7. **Xây dựng chứng chỉ:** mô tả thông tin đủ để chứng minh một thể hiện Có.
8. **Thiết kế bộ kiểm chứng:** kiểm tra chứng chỉ trong thời gian đa thức và chứng minh chứng chỉ có độ dài đa thức.
9. **Kết luận:** khi \(B\in NP\) và \(B\) NP-khó, \(B\) là NP-đầy đủ.

## 8. Những gì cần chứng minh trong một quy dẫn

Một phép quy dẫn được viết dưới dạng hàm \(f\), nhưng chỉ đưa ra công thức biến đổi là chưa đủ. Cần kiểm tra các nghĩa vụ sau:

| Nghĩa vụ | Câu hỏi cần trả lời |
|---|---|
| Đầu vào hợp lệ | Mọi thể hiện nguồn hợp lệ có được chuyển thành thể hiện đích hợp lệ không? |
| Thời gian | Có thể tính \(f(x)\) trong thời gian đa thức không? |
| Kích thước | Đầu ra có kích thước bị chặn đa thức theo đầu vào không? |
| Bảo toàn Có | Nếu \(x\) là Có của \(A\), vì sao \(f(x)\) là Có của \(B\)? |
| Bảo toàn Không | Nếu \(f(x)\) là Có của \(B\), vì sao \(x\) phải là Có của \(A\)? |
| Chiều quy dẫn | Bài toán nguồn khó có thực sự quy dẫn về bài toán đích không? |

Chiều đảo thường là phần dễ bị bỏ sót. Nếu chỉ chứng minh một lời giải của \(A\) tạo được lời giải của \(B\), ta mới có một chiều kéo theo; điều đó chưa bảo đảm hai bài toán tương đương theo phép biến đổi.

## 9. Bài toán tối ưu hóa và phiên bản quyết định

Lớp NP được định nghĩa cho bài toán quyết định. Với bài toán tối ưu hóa, thường xây dựng một phiên bản quyết định bằng cách thêm một ngưỡng.

Ví dụ, bài toán người du lịch (TSP) tối ưu yêu cầu tìm chu trình có tổng trọng số nhỏ nhất đi qua mỗi thành phố đúng một lần. Phiên bản quyết định hỏi:

> Có tồn tại chu trình đi qua mỗi thành phố đúng một lần với tổng trọng số không vượt quá \(K\) hay không?

Chứng chỉ cho câu trả lời Có là danh sách thứ tự các thành phố. Có thể kiểm tra trong thời gian đa thức rằng mỗi thành phố xuất hiện đúng một lần, các cạnh tồn tại và tổng trọng số không vượt \(K\). Vì vậy phiên bản quyết định TSP thuộc NP; phiên bản quyết định này là NP-đầy đủ theo các quy dẫn chuẩn.

Từ đó, bài toán tối ưu TSP được gọi là NP-khó. Cách phát biểu này không có nghĩa bài toán tối ưu là một ngôn ngữ thuộc NP theo định nghĩa lớp NP; nó nói về độ khó của bài toán tối ưu thông qua phiên bản quyết định hoặc một quy dẫn tối ưu hóa phù hợp.

## 10. Quy dẫn nhiều-một và các loại quy dẫn khác

Định nghĩa chuẩn thường dùng để nói NP-đầy đủ là quy dẫn nhiều-một trong thời gian đa thức (*polynomial-time many-one reduction*, còn gọi là Karp reduction). Một hàm \(f\) duy nhất biến đổi một thể hiện nguồn thành một thể hiện đích và bảo toàn đáp án.

Quy dẫn Turing đa thức (*polynomial-time Turing reduction*) cho phép thuật toán nguồn gọi một bộ giải bài toán đích như một oracle nhiều lần. Đây là khái niệm tổng quát hơn về cách sử dụng bộ giải; mọi quy dẫn nhiều-một đa thức cũng là một quy dẫn Turing đa thức, nhưng chiều ngược lại không tự động đúng. Không nên tráo đổi hai loại quy dẫn trong một chứng minh NP-đầy đủ chuẩn.

Khi một tài liệu hoặc bài báo dùng loại quy dẫn khác, phải ghi rõ. Kết luận độ khó phụ thuộc vào loại quy dẫn được phép.

## 11. Hệ quả nếu một bài toán NP-đầy đủ có thuật toán đa thức

Nếu tồn tại bài toán NP-đầy đủ \(B\) có thuật toán tất định thời gian đa thức, thì mọi bài toán \(A\in NP\) có thể:

1. Quy dẫn về \(B\) trong thời gian đa thức.
2. Được giải bằng thuật toán đa thức của \(B\).

Do đó:

\[
NP\subseteq P.
\]

Vì \(P\subseteq NP\), suy ra:

\[
\boxed{P=NP.}
\]

Đây là lý do các bài toán NP-đầy đủ được xem là trung tâm của câu hỏi P so với NP. Tuy nhiên, việc một bài toán đã được chứng minh NP-đầy đủ không tự nó chứng minh rằng bài toán không có thuật toán đa thức; kết luận đó sẽ kéo theo \(P\ne NP\), điều hiện chưa được biết.

## 12. Những lỗi thường gặp

- **Quy dẫn sai chiều:** dùng \(B\le_p A\) để kết luận \(B\) NP-khó. Muốn chứng minh \(B\) khó, phải quy dẫn một bài toán đã biết khó \(A\le_p B\).
- **Chỉ chứng minh một chiều tương đương:** cần chứng minh \(x\in A\iff f(x)\in B\), không chỉ một chiều.
- **Không chứng minh phép biến đổi là đa thức:** một phép biến đổi có thể đúng về logic nhưng tạo đầu ra quá lớn hoặc tốn thời gian siêu đa thức.
- **Nhầm NP-khó với NP-đầy đủ:** NP-khó chưa đòi hỏi bài toán thuộc NP.
- **Chỉ chứng minh \(B\in NP\):** có chứng chỉ kiểm chứng nhanh không chứng minh bài toán khó.
- **Dùng một bài toán nguồn chưa được chứng minh khó:** cần nêu rõ định lý hoặc kết quả đã biết làm cơ sở.
- **Bỏ qua phiên bản quyết định:** định nghĩa NP và NP-đầy đủ áp dụng cho bài toán Có/Không; bài toán tối ưu cần được liên hệ đúng cách.
- **Nhầm quy dẫn nhiều-một với quy dẫn Turing:** phải nêu đúng loại quy dẫn mà định lý yêu cầu.
- **Kết luận \(P\ne NP\) từ NP-đầy đủ:** NP-đầy đủ chỉ cho biết hệ quả nếu tìm được thuật toán đa thức; nó không tự giải quyết câu hỏi P và NP.

## 13. Bảng kiểm trước khi kết luận

| Mục tiêu | Điều kiện cần có |
|---|---|
| Chứng minh \(B\) NP-khó | Chọn \(A\) đã biết NP-khó; xây dựng \(A\le_p B\); chứng minh thời gian đa thức và tương đương Có/Không |
| Chứng minh \(B\) thuộc NP | Chứng chỉ có độ dài đa thức và bộ kiểm chứng tất định chạy đa thức |
| Chứng minh \(B\) NP-đầy đủ | Hoàn thành cả hai mục trên |
| Chứng minh bài toán tối ưu NP-khó | Nêu phiên bản quyết định hoặc loại quy dẫn tối ưu hóa và chứng minh quan hệ độ khó |

NP-khó và NP-đầy đủ là hai kết luận khác nhau. Quy dẫn từ một bài toán đã biết khó về bài toán đích chứng minh rằng bài toán đích khó ít nhất ở mức đó; bộ kiểm chứng đa thức xác lập thêm điều kiện thuộc NP. Một chứng minh đầy đủ phải nêu đúng phiên bản bài toán, loại quy dẫn, chiều biến đổi, tính đa thức và cả hai chiều bảo toàn đáp án.
