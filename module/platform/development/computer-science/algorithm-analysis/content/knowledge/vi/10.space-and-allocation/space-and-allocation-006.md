# Cây đệ quy và thứ tự thực hiện ảnh hưởng đến đỉnh sử dụng bộ nhớ

Một thuật toán đệ quy có thể tạo ra rất nhiều lời gọi, nhưng không phải tất cả lời gọi đều cần tồn tại trong bộ nhớ cùng một lúc. Khi một lời gọi đang chờ lời gọi con hoàn thành, khung ngăn xếp của nó vẫn còn hoạt động. Khi lời gọi con trả về, khung của nó thường được giải phóng, dù kết quả trả về có thể tiếp tục được giữ lại để xử lý.

Vì vậy, khi phân tích bộ nhớ của thuật toán đệ quy, cần phân biệt **tổng số lời gọi** với **số lời gọi đang hoạt động đồng thời**, đồng thời xét những vùng nhớ mà mỗi lời gọi giữ trong khi chờ. Cây đệ quy mô tả quan hệ giữa các lời gọi; thứ tự thực hiện các nhánh quyết định những khung và kết quả nào cùng tồn tại tại một thời điểm. Đại lượng cần quan tâm thường là **đỉnh bộ nhớ đang sống** (peak live memory), tức lượng bộ nhớ được cấp phát và chưa thể thu hồi lớn nhất trong suốt quá trình chạy.

Bài học thuộc chương **Không gian và cấp phát** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Phân biệt cây đệ quy, độ sâu đệ quy, tổng số lời gọi và số khung lời gọi đang hoạt động.
- Ước lượng bộ nhớ ngăn xếp theo đường đi đang hoạt động trong cây đệ quy.
- Tính đỉnh bộ nhớ khi lời gọi cha giữ dữ liệu trong lúc lời gọi con chạy.
- So sánh thực hiện tuần tự theo chiều sâu, duyệt theo chiều rộng và thực hiện các nhánh song song.
- Phân tích ví dụ cây nhị phân, Fibonacci, sinh tập con và chia để trị.
- Lập quan hệ truy hồi cho bộ nhớ, tách bộ nhớ ngăn xếp khỏi bộ nhớ phụ và đầu ra.
- Giải thích vì sao thứ tự gọi nhánh có thể làm thay đổi đỉnh bộ nhớ dù số phép tính không đổi.

## 1. Ba đại lượng không nên nhầm lẫn

Một cây đệ quy có một nút cho mỗi lời gọi hàm. Cạnh từ nút cha đến nút con biểu diễn lời gọi được tạo ra khi thực hiện nút cha. Từ cây này, ta có thể đo ba đại lượng khác nhau:

1. **Tổng số nút:** số lời gọi được thực hiện trong toàn bộ quá trình. Đại lượng này thường liên quan đến thời gian chạy.
2. **Chiều cao cây:** số cạnh lớn nhất trên một đường từ gốc đến lá. Đại lượng này thường quyết định độ sâu đệ quy lớn nhất.
3. **Số nút đang hoạt động tại một thời điểm:** số lời gọi chưa trả về, tức các khung ngăn xếp hiện còn tồn tại. Đại lượng này phụ thuộc thứ tự thực hiện và mức song song.

Với cách thực hiện đệ quy tuần tự thông thường, chương trình đi sâu vào một nhánh trước khi quay lại xử lý nhánh kế tiếp. Các lời gọi đang hoạt động tạo thành một đường đi từ gốc đến nút hiện tại. Vì thế, số khung lời gọi đồng thời không vượt quá chiều cao cây cộng một.

Điều này không có nghĩa tổng bộ nhớ luôn bằng chiều cao cây. Mỗi khung có thể giữ biến cục bộ, mảng tạm hoặc kết quả của nhánh đã hoàn thành. Những vùng nhớ đó vẫn sống khi chương trình tiếp tục đi xuống nhánh khác. Đỉnh bộ nhớ phải tính cả phần dữ liệu được giữ lại này.

## 2. Đỉnh bộ nhớ đang sống

Gọi \(M(t)\) là tổng dung lượng của tất cả vùng nhớ đã được cấp phát và vẫn còn cần thiết tại thời điểm \(t\). Đỉnh bộ nhớ trong lần chạy là:

\[
M_{\text{peak}}=\max_t M(t)
\]

Trong mô hình phân tích thuật toán, có thể tách:

\[
M_{\text{peak}}=
M_{\text{input}}+
M_{\text{stack}}(t)+
M_{\text{heap-live}}(t)+
M_{\text{output-live}}(t)
\]

và lấy giá trị lớn nhất theo thời gian. Đây là cách phân loại khái niệm; trong một hệ thống thực tế, một vùng nhớ có thể thuộc nhiều nhóm hoặc được cấp phát từ vùng nhớ chung.

- **Bộ nhớ đầu vào:** dữ liệu đã có trước khi thuật toán bắt đầu. Một số quy ước tính toàn bộ đầu vào, số khác chỉ tính bộ nhớ phụ.
- **Ngăn xếp lời gọi:** khung hàm, địa chỉ quay về, tham số và biến cục bộ của các lời gọi chưa kết thúc.
- **Bộ nhớ heap đang sống:** mảng, nút, bộ đệm và đối tượng được cấp phát động nhưng chưa thể giải phóng.
- **Đầu ra đang giữ:** kết quả đã tạo nhưng vẫn cần lưu để trả về hoặc dùng trong bước sau.

Không nên cộng tất cả vùng nhớ từng được cấp phát trong suốt lần chạy. Một vùng nhớ đã được giải phóng trước khi vùng khác được cấp phát không làm tăng đỉnh cùng lúc. Ngược lại, nếu chương trình giữ kết quả của nhánh trước trong khi chạy nhánh tiếp theo, cả hai vùng nhớ phải được tính đồng thời.

### 2.1. Bộ nhớ tổng cộng được cấp phát khác đỉnh bộ nhớ

Giả sử một thuật toán tạo rồi giải phóng một bộ đệm kích thước \(n\) ở mỗi lượt, lặp \(n\) lượt. Tổng lượng cấp phát trong suốt lần chạy có thể là \(\Theta(n^2)\), nhưng nếu mỗi bộ đệm được giải phóng trước khi cấp phát bộ đệm tiếp theo thì đỉnh bộ nhớ chỉ là \(\Theta(n)\).

Ngược lại, nếu giữ lại tất cả \(n\) bộ đệm kích thước \(n\), đỉnh bộ nhớ có thể lên đến \(\Theta(n^2)\). Vì vậy, phân tích không gian cần theo dõi thời điểm bắt đầu và kết thúc vòng đời của vùng nhớ, không chỉ đếm số lần cấp phát.

## 3. Ngăn xếp lời gọi đi theo một đường của cây

Xét một hàm đệ quy gọi đúng một lời gọi con với kích thước nhỏ hơn:

~~~text
Solve(n):
    if n <= 1:
        return base_result
    return Solve(n - 1)
~~~

Với đầu vào \(n\), cây lời gọi là một đường dài \(n\). Tổng số lời gọi là \(\Theta(n)\), chiều sâu đệ quy là \(\Theta(n)\). Nếu mỗi khung lời gọi dùng \(O(1)\) bộ nhớ và không cấp phát dữ liệu lớn khác, ngăn xếp cần:

\[
M_{\text{stack}}(n)=\Theta(n)
\]

Một ví dụ khác:

~~~text
Halve(n):
    if n <= 1:
        return
    Halve(floor(n / 2))
~~~

Mỗi lời gọi giảm kích thước còn khoảng một nửa. Độ sâu đệ quy là \(\Theta(\log n)\). Nếu mỗi khung dùng \(O(1)\) bộ nhớ:

\[
M_{\text{stack}}(n)=\Theta(\log n)
\]

Trong hai ví dụ, tổng số lời gọi và số khung tối đa cùng tỷ lệ với độ sâu vì mỗi nút chỉ tạo một lời gọi con. Với cây phân nhánh, tổng số nút có thể lớn hơn rất nhiều độ sâu.

## 4. Cây phân nhánh: tổng số lời gọi không phải đỉnh ngăn xếp

Xét hàm Fibonacci đệ quy trực tiếp:

~~~text
Fib(n):
    if n <= 1:
        return n
    return Fib(n - 1) + Fib(n - 2)
~~~

Mỗi lời gọi với \(n>1\) tạo hai lời gọi con. Tổng số nút trong cây đệ quy tăng theo hàm mũ, và thời gian chạy cũng tăng theo hàm mũ trong cách cài đặt trực tiếp này.

Tuy nhiên, hai lời gọi con được đánh giá tuần tự trong cách thực thi thông thường. Chương trình đi sâu vào Fib(n - 1), trả về rồi mới thực hiện Fib(n - 2). Đường sâu nhất giảm đối số từng đơn vị từ \(n\) về 1, nên độ sâu ngăn xếp là \(\Theta(n)\). Nếu mỗi khung chỉ giữ một số hằng lượng biến:

\[
M_{\text{stack}}(n)=\Theta(n)
\]

Như vậy, cây có số nút theo hàm mũ nhưng đỉnh bộ nhớ ngăn xếp chỉ tăng tuyến tính. Nếu triển khai để thực hiện cả hai nhánh đồng thời, số lời gọi đang hoạt động và bộ nhớ có thể tăng mạnh hơn; khi đó phải phân tích mô hình lập lịch song song.

Ví dụ Fibonacci cho thấy:

- Tổng số lời gọi là chỉ số liên quan đến tổng công việc.
- Chiều cao cây là chỉ số liên quan đến độ sâu ngăn xếp khi thực hiện tuần tự.
- Đỉnh bộ nhớ còn phụ thuộc dữ liệu mà các lời gọi giữ lại và cách thực hiện các nhánh.

## 5. Duyệt cây theo chiều sâu và chiều rộng

Một cây có \(N\) nút, chiều cao \(h\) và độ rộng lớn nhất \(w\). Hai cách duyệt phổ biến giữ những tập nút khác nhau trong bộ nhớ.

### 5.1. Duyệt theo chiều sâu

DFS đi sâu vào một nhánh trước, sau đó quay lui. Nếu cài đặt bằng đệ quy và mỗi khung lời gọi dùng \(O(1)\) bộ nhớ phụ, số khung đồng thời là \(O(h)\):

\[
M_{\text{DFS-stack}}=O(h)
\]

Với cây cân bằng có \(N\) nút, chiều cao \(h=\Theta(\log N)\), nên ngăn xếp đệ quy là \(O(\log N)\). Với cây suy biến thành một đường, \(h=\Theta(N)\), nên ngăn xếp có thể là \(O(N)\).

### 5.2. Duyệt theo chiều rộng

BFS xử lý từng mức của cây. Các nút ở mức kế tiếp được đưa vào hàng đợi trước khi chúng được lấy ra xử lý. Bộ nhớ hàng đợi có thể tỷ lệ với độ rộng lớn nhất:

\[
M_{\text{BFS-queue}}=O(w)
\]

Với cây nhị phân cân bằng, mức cuối có thể chứa \(\Theta(N)\) nút, nên hàng đợi BFS có thể cần \(\Theta(N)\) bộ nhớ. Với cây rất hẹp, BFS có thể dùng ít hơn.

### 5.3. So sánh

| Đặc điểm | DFS đệ quy | BFS |
|---|---|---|
| Cấu trúc lưu trạng thái | Ngăn xếp lời gọi | Hàng đợi |
| Đại lượng quyết định bộ nhớ | Chiều cao \(h\) | Độ rộng \(w\) |
| Cây cân bằng nhị phân | \(O(\log N)\) khung | Có thể \(O(N)\) nút ở hàng đợi |
| Cây dạng đường | \(O(N)\) khung | Hàng đợi thường nhỏ |
| Thứ tự thăm | Đi sâu rồi quay lui | Theo từng mức |

Đây là hai thuật toán duyệt khác nhau, không chỉ là hai thứ tự gọi cùng một hàm đệ quy. Chúng minh họa nguyên tắc chung: bộ nhớ phụ thuộc vào tập trạng thái cần giữ để tiếp tục công việc, và tập đó thay đổi theo thứ tự xử lý.

## 6. Khung cha còn sống khi lời gọi con chạy

Khi một hàm gọi hàm con, khung của hàm cha chưa biến mất. Nó phải giữ thông tin cần thiết để tiếp tục sau khi lời gọi con trả về, chẳng hạn địa chỉ quay về, biến cục bộ, biến vòng lặp hoặc dữ liệu đã tính.

Gọi \(F(v)\) là dung lượng khung và dữ liệu cục bộ của lời gọi tại nút \(v\), chưa tính bộ nhớ thuộc các lời gọi con. Nếu thực hiện tuần tự theo chiều sâu và không giữ kết quả lớn ngoài đường đang hoạt động, bộ nhớ ngăn xếp tại một thời điểm là tổng \(F(v)\) trên đường đi từ gốc đến nút hiện tại:

\[
M_{\text{path}}=
\sum_{v\in P}F(v)
\]

Đỉnh ngăn xếp là giá trị lớn nhất của tổng này trên mọi đường thực sự được đi qua.

Nếu mỗi khung dùng không quá \(c\) byte và chiều sâu tối đa là \(h\), ta có:

\[
M_{\text{stack}}\leq c(h+1)=O(h)
\]

Nếu kích thước khung thay đổi theo kích thước bài toán con, không thể dùng \(O(h)\) một cách máy móc. Cần cộng dung lượng các khung đang hoạt động theo từng mức.

## 7. Kết quả của nhánh trước có thể được giữ trong khi chạy nhánh sau

Xét một hàm đệ quy thực hiện hai bài toán con tuần tự:

~~~text
Solve(n):
    if base_case(n):
        return small_result

    left = Solve(left_size(n))
    right = Solve(right_size(n))
    return Combine(left, right)
~~~

Khi Solve(left_size) trả về, khung lời gọi con bên trái được giải phóng. Nhưng nếu biến left vẫn cần cho bước Combine, dữ liệu kết quả bên trái còn sống. Khi chương trình gọi nhánh phải, bộ nhớ này chồng lấp với ngăn xếp và vùng tạm của nhánh phải.

Gọi:

- \(L(v)\): bộ nhớ cục bộ của lời gọi cha còn sống trong lúc gọi con.
- \(S(c_i)\): đỉnh bộ nhớ phát sinh khi thực hiện nhánh con thứ \(i\), tính từ trạng thái đầu vào của nhánh.
- \(R_i\): dung lượng kết quả của nhánh \(i\) còn được cha giữ sau khi nhánh đó trả về.

Nếu thực hiện các nhánh tuần tự theo thứ tự \(1,2,\ldots,k\), trong lúc chạy nhánh \(j\), bộ nhớ của cha và các kết quả đã giữ là:

\[
L(v)+\sum_{i<j}R_i
\]

Do đó, một cận cho đỉnh bộ nhớ trong giai đoạn gọi các nhánh là:

\[
M(v)\leq
\max_{1\leq j\leq k}
\left(
L(v)+\sum_{i<j}R_i+S(c_j)
\right)
\]

Còn khi tất cả nhánh đã trả về, dữ liệu kết quả có thể cùng tồn tại trong lúc kết hợp. Khi đó phải tính thêm:

\[
L(v)+\sum_{i=1}^{k}R_i+W(v)
\]

với \(W(v)\) là vùng nhớ tạm của bước kết hợp. Đỉnh của lời gọi cha là giá trị lớn nhất giữa các giai đoạn này.

Công thức cho thấy thứ tự nhánh có thể ảnh hưởng đến đỉnh bộ nhớ: kết quả của nhánh đã chạy trước có thể phải được giữ trong lúc nhánh tiếp theo đang dùng bộ nhớ.

### 7.1. Ví dụ về thứ tự hai nhánh

Giả sử mỗi nhánh có đỉnh bộ nhớ 8 đơn vị, trong đó kết quả trả về được tính trong con số này. Sau khi kết thúc:

- Nhánh A trả về kết quả 1 đơn vị.
- Nhánh B trả về kết quả 7 đơn vị.

Giả sử bước kết hợp không cần thêm vùng nhớ tạm. Nếu chạy A trước, trong lúc B chạy chỉ phải giữ kết quả A, nên đỉnh liên quan là \(1+8=9\) đơn vị. Nếu chạy B trước, trong lúc A chạy phải giữ kết quả B, nên đỉnh là \(7+8=15\) đơn vị. Sau khi cả hai nhánh hoàn tất, hai kết quả chiếm tổng cộng 8 đơn vị, thấp hơn cả hai đỉnh trên. Các chi phí tính toán và kết quả của hai nhánh không đổi, nhưng đỉnh bộ nhớ khác nhau.

Đây là mô hình minh họa cho tình huống kết quả nhánh trước còn sống trong lúc nhánh sau chạy. Nếu kết quả có thể được giải phóng, ghi ra ngoài hoặc tái sử dụng trước khi gọi nhánh kế tiếp, phần chồng lấp có thể giảm.

## 8. Thực hiện tuần tự và thực hiện song song

Với một nút có hai nhánh con, thực hiện tuần tự thường chỉ có một nhánh đang chạy tại một thời điểm. Khi đó, đỉnh bộ nhớ phụ thuộc nhánh đang chạy và dữ liệu kết quả của nhánh đã hoàn thành mà cha giữ lại.

Nếu hai nhánh được tạo và thực hiện song song, cả hai cây con có thể có các lời gọi đang hoạt động đồng thời. Một cận đơn giản khi không có chia sẻ hay giải phóng sớm là:

\[
M_{\text{parallel}}(v)
\leq L(v)+S(c_1)+S(c_2)+M_{\text{results}}
\]

Trong đó \(M_{\text{results}}\) gồm dữ liệu được giữ để kết hợp. Cận này có thể lỏng, nhưng cho thấy chạy song song có thể làm tăng đỉnh bộ nhớ vì nhiều nhánh cùng sống.

Với cây đệ quy nhị phân cân bằng có độ sâu \(\Theta(\log n)\):

- Thực hiện tuần tự, mỗi nhánh dùng ngăn xếp riêng theo chiều sâu; số khung đồng thời có thể là \(O(\log n)\) nếu khung có kích thước hằng số và không giữ dữ liệu lớn.
- Thực hiện song song toàn bộ nhánh, số tác vụ và khung đang tồn tại có thể tăng theo số nút của cây, tùy cách tạo tác vụ và bộ lập lịch.

Trong thực tế, hệ thống song song thường giới hạn số luồng hoặc tác vụ hoạt động cùng lúc. Đỉnh bộ nhớ khi đó phụ thuộc số bộ xử lý, hàng đợi tác vụ, dữ liệu chia sẻ và chính sách giữ kết quả. Không thể suy ra bộ nhớ song song chỉ từ chiều cao cây.

## 9. Ví dụ: sinh mọi tập con

Cho tập \(n\) phần tử. Một thuật toán đệ quy quyết định với mỗi phần tử có đưa nó vào tập con hiện tại hay không:

~~~text
Generate(i, current):
    if i == n:
        output(current)
        return

    Generate(i + 1, current)
    add item[i] to current
    Generate(i + 1, current)
    remove item[i] from current
~~~

Mỗi mức xử lý một phần tử và tạo hai nhánh. Cây đệ quy có \(2^n\) lá và tổng số nút là:

\[
1+2+4+\cdots+2^n=2^{n+1}-1
=\Theta(2^n)
\]

Nhưng khi chạy tuần tự theo chiều sâu, độ sâu tối đa chỉ là \(n+1\). Nếu current được cập nhật tại chỗ bằng thao tác thêm/xóa và mỗi khung chỉ giữ một lượng thông tin hằng số, ngăn xếp và tập con hiện tại cần \(O(n)\) bộ nhớ phụ.

Nếu chương trình lưu lại tất cả tập con, đầu ra có \(2^n\) tập con. Mỗi tập con có thể chứa đến \(n\) phần tử, nên bộ nhớ đầu ra trong trường hợp lưu tường minh có thể là:

\[
M_{\text{output}}=O(n2^n)
\]

Hai kết luận không mâu thuẫn: bộ nhớ phụ của quá trình sinh theo chiều sâu có thể là \(O(n)\), trong khi bộ nhớ để giữ toàn bộ kết quả là \(O(n2^n)\). Nếu chỉ phát từng tập con ra luồng rồi bỏ qua, không cần giữ toàn bộ đầu ra trong RAM.

Nếu mỗi lời gọi tạo một bản sao mới của danh sách current và giữ bản sao đó trong khung khi gọi con, các bản sao ở một đường đi có độ dài lần lượt \(1,2,\ldots,n\). Tổng dung lượng trên đường đi khi đó là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Việc cập nhật tại chỗ rồi hoàn tác bằng thao tác thêm/xóa giúp giảm phần dữ liệu lặp lại trên đường đệ quy.

## 10. Ví dụ: chia để trị và bộ nhớ tạm

Một thuật toán chia để trị thường chia bài toán thành các bài toán con, giải từng bài toán con rồi kết hợp kết quả. Cây đệ quy có thể có nhiều nút, nhưng đỉnh bộ nhớ phụ thuộc vào cách lưu dữ liệu ở từng lời gọi và cách xử lý các nhánh.

### 10.1. Một nhánh con tại mỗi bước

Nếu mỗi lời gọi chỉ gọi một bài toán con kích thước \(n/2\), và mỗi khung giữ \(O(1)\) bộ nhớ:

\[
S(n)=S(n/2)+O(1)
\]

Khai triển:

\[
S(n)=O(1)+O(1)+\cdots+O(1)
\]

qua \(O(\log n)\) mức, nên:

\[
S(n)=O(\log n)
\]

Đây là bộ nhớ ngăn xếp, với giả định không có vùng nhớ lớn được giữ lại ở mỗi mức.

### 10.2. Hai nhánh thực hiện tuần tự, không giữ kết quả lớn

Nếu hai bài toán con có kích thước \(n/2\), được gọi tuần tự, và lời gọi thứ nhất không để lại dữ liệu lớn trong lúc gọi lời gọi thứ hai, cận bộ nhớ có dạng:

\[
S(n)=S(n/2)+O(1)=O(\log n)
\]

Số lời gọi toàn bộ có thể là \(\Theta(n)\), nhưng tại một thời điểm chỉ có một đường đệ quy hoạt động.

### 10.3. Hai nhánh thực hiện tuần tự và giữ kết quả thứ nhất

Nếu kết quả của nhánh thứ nhất có kích thước \(O(n/2)\) và phải được giữ trong lúc chạy nhánh thứ hai, ta có dạng:

\[
S(n)=S(n/2)+O(n)
\]

Khai triển:

\[
S(n)=O(n)+O(n/2)+O(n/4)+\cdots=O(n)
\]

Đỉnh bộ nhớ lúc này là tuyến tính, dù các nhánh vẫn chạy tuần tự.

### 10.4. Hai nhánh chạy đồng thời

Nếu cả hai nhánh con cùng hoạt động và mỗi nhánh cần bộ nhớ \(S(n/2)\), một mô hình đơn giản là:

\[
S(n)=2S(n/2)+O(1)
\]

Với trường hợp cơ sở dùng \(O(1)\) bộ nhớ, nghiệm là \(S(n)=O(n)\). Đây là cận cho mô hình có hai cây con hoạt động cùng lúc và không chia sẻ vùng nhớ. Bộ lập lịch giới hạn số tác vụ có thể làm giảm đỉnh so với thực hiện toàn bộ song song, nhưng phải phân tích theo chính sách lập lịch thực tế.

Các quan hệ trên chỉ là mô hình cho các giả định đã nêu. Khi một lời gọi giữ nhiều mảng, kết quả hoặc vùng tạm, cần thay số hạng \(O(1)\) hay \(O(n)\) bằng dung lượng thực tế.

## 11. Trường hợp điển hình: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả:

~~~text
MergeSort(A, left, right):
    if left >= right:
        return

    mid = floor((left + right) / 2)
    MergeSort(A, left, mid)
    MergeSort(A, mid + 1, right)
    Merge(A, left, mid, right)
~~~

Với mảng có \(n\) phần tử, chiều sâu cây đệ quy là \(O(\log n)\). Mỗi khung lời gọi có thể dùng \(O(1)\) biến chỉ số, nên riêng ngăn xếp đệ quy là \(O(\log n)\).

Thao tác trộn cần một vùng nhớ tạm tỷ lệ với số phần tử của đoạn đang trộn. Nếu dùng một bộ đệm phụ kích thước \(n\) được cấp phát một lần và tái sử dụng ở mọi mức, bộ nhớ phụ là \(O(n)\), còn ngăn xếp là \(O(\log n)\). Tổng bộ nhớ phụ vẫn là:

\[
M(n)=O(n+\log n)=O(n)
\]

Nếu mỗi lời gọi tự cấp phát bộ đệm theo kích thước đoạn và chỉ cấp phát khi bước trộn bắt đầu sau khi hai lời gọi con đã trả về, các bộ đệm trộn ở các mức không nhất thiết cùng sống. Tuy nhiên, nếu lời gọi cha cấp phát vùng tạm trước khi gọi con và giữ nó trong suốt hai lời gọi, vùng tạm của cha sẽ chồng lấp với vùng tạm của con. Cần xét đúng thời điểm cấp phát và giải phóng trong cài đặt.

Một cài đặt khác tạo các mảng con mới bằng thao tác cắt mảng. Khi đó các bản sao có thể cùng tồn tại với khung cha và kết quả con. Dù các kích thước trên một đường đi thường tạo thành tổng hình học \(n+n/2+n/4+\cdots=O(n)\), việc cấp phát nhiều bản sao hoặc giữ nhiều kết quả có thể làm hằng số bộ nhớ tăng đáng kể. Phải phân tích đúng mô hình cài đặt thay vì chỉ nhìn công thức thời gian \(T(n)=2T(n/2)+O(n)\).

## 12. Quan hệ truy hồi cho đỉnh bộ nhớ

Quan hệ truy hồi thời gian thường cộng chi phí của mọi lời gọi con vì tất cả đều phải được thực hiện. Quan hệ truy hồi bộ nhớ cần xét cách các lời gọi con chồng lấp theo thời gian.

Một số dạng thường gặp:

| Cách thực hiện | Quan hệ bộ nhớ mô hình hóa | Kết quả điển hình |
|---|---|---|
| Một lời gọi con kích thước \(n/2\), khung cha \(O(1)\) | \(S(n)=S(n/2)+O(1)\) | \(O(\log n)\) |
| Hai lời gọi con tuần tự, không giữ kết quả lớn | \(S(n)=S(n/2)+O(1)\) | \(O(\log n)\) |
| Hai lời gọi tuần tự, giữ kết quả thứ nhất cỡ \(n/2\) | \(S(n)=S(n/2)+O(n)\) | \(O(n)\) |
| Hai lời gọi cùng hoạt động song song | \(S(n)=2S(n/2)+O(1)\) | \(O(n)\) |

Khi lập quan hệ truy hồi, hãy hỏi:

- Lời gọi cha còn giữ bao nhiêu bộ nhớ khi con chạy?
- Kết quả của lời gọi con có được giữ lại không?
- Các lời gọi con chạy tuần tự hay đồng thời?
- Vùng nhớ tạm được cấp phát trước hay sau lời gọi con?
- Vùng nhớ có thể tái sử dụng hoặc giải phóng ngay không?

Không được lấy công thức truy hồi thời gian rồi thay \(T\) bằng \(S\) một cách máy móc. Ví dụ:

\[
T(n)=2T(n/2)+O(n)
\]

thường mô tả tổng công việc của Merge Sort. Nhưng ngăn xếp của hai lời gọi con tuần tự không bằng tổng bộ nhớ của cả hai cây con. Cần xây dựng truy hồi bộ nhớ từ lịch thực hiện và vòng đời dữ liệu.

## 13. Chọn thứ tự nhánh để giảm đỉnh bộ nhớ

Khi các nhánh được thực hiện tuần tự và kết quả của nhánh trước phải được giữ lại, thứ tự gọi có thể ảnh hưởng đỉnh bộ nhớ. Nếu có quyền chọn thứ tự, hãy cân nhắc:

- Nhánh nào có đỉnh sử dụng bộ nhớ lớn khi đang chạy?
- Kết quả nhánh đó có kích thước bao nhiêu sau khi trả về?
- Kết quả của nhánh trước có cần tồn tại trong suốt nhánh sau không?
- Có thể xử lý hoặc ghi kết quả ra ngoài rồi giải phóng trước khi gọi nhánh kế tiếp không?

Một chiến lược có thể giảm đỉnh là chạy trước nhánh có đỉnh sử dụng bộ nhớ lớn nhưng trả về kết quả nhỏ, rồi mới chạy nhánh cần ít bộ nhớ hơn. Tuy nhiên, không có thứ tự tối ưu chung nếu các nhánh có đặc tính khác nhau hoặc có phụ thuộc dữ liệu. Cần tính các giai đoạn sống cụ thể.

Thay đổi thứ tự chỉ hợp lệ khi các nhánh độc lập hoặc khi hoán đổi thứ tự không làm thay đổi kết quả theo đặc tả. Nếu một nhánh phụ thuộc kết quả của nhánh trước, không thể tự ý đổi thứ tự chỉ để tiết kiệm bộ nhớ.

## 14. Kỹ thuật giảm đỉnh bộ nhớ

Một số kỹ thuật cài đặt có thể làm giảm lượng dữ liệu cùng sống:

1. **Giải phóng sớm:** bỏ tham chiếu đến dữ liệu tạm ngay khi không còn cần thiết.
2. **Tái sử dụng bộ đệm:** dùng chung vùng nhớ cho các giai đoạn không chồng lấp.
3. **Cập nhật tại chỗ:** thay đổi cấu trúc hiện có và hoàn tác khi quay lui, thay vì sao chép toàn bộ trạng thái ở mỗi lời gọi.
4. **Xử lý theo luồng:** phát kết quả từng phần thay vì giữ toàn bộ đầu ra.
5. **Thực hiện tuần tự:** tránh tạo đồng thời quá nhiều nhánh khi giới hạn bộ nhớ quan trọng.
6. **Giảm dữ liệu giữ trong khung cha:** chỉ lưu những giá trị cần thiết để tiếp tục sau khi lời gọi con trả về.
7. **Chuyển đệ quy đuôi thành vòng lặp khi phù hợp:** có thể loại bỏ sự tăng của ngăn xếp nếu ngôn ngữ hoặc trình biên dịch không tự tối ưu lời gọi đuôi.

Các kỹ thuật này có thể thay đổi thời gian, tính dễ đọc hoặc cách quản lý lỗi. Ví dụ, tái sử dụng bộ đệm cần bảo đảm dữ liệu cũ không còn được tham chiếu; cập nhật tại chỗ cần khôi phục trạng thái chính xác khi quay lui.

## 15. Đệ quy đuôi và giới hạn của tối ưu hóa ngăn xếp

Một lời gọi đệ quy là đệ quy đuôi nếu kết quả của lời gọi con được trả về trực tiếp mà không cần thực hiện thêm công việc trong khung cha. Ví dụ:

~~~text
SumTo(n, acc):
    if n == 0:
        return acc
    return SumTo(n - 1, acc + n)
~~~

Nếu môi trường thực thi hỗ trợ tối ưu lời gọi đuôi, khung hiện tại có thể được tái sử dụng và bộ nhớ ngăn xếp có thể là \(O(1)\). Nếu không có bảo đảm đó, mỗi lời gọi vẫn có thể tạo một khung mới, nên độ sâu ngăn xếp là \(O(n)\).

Không nên giả định mọi ngôn ngữ hoặc trình biên dịch đều thực hiện tối ưu lời gọi đuôi. Khi phân tích theo mô hình ngôn ngữ cụ thể, hãy nêu rõ giả định. Chuyển đệ quy đuôi thành vòng lặp là một cách tường minh để bảo đảm không tăng ngăn xếp do lời gọi đệ quy.

## 16. Bộ nhớ phụ, đầu ra và bộ nhớ của hệ thống

Trong phân tích thuật toán, thuật ngữ “độ phức tạp không gian” có thể được dùng theo các quy ước khác nhau. Một báo cáo rõ ràng cần chỉ ra đang tính:

- Toàn bộ bộ nhớ, bao gồm đầu vào và đầu ra.
- Bộ nhớ phụ, không tính vùng chứa đầu vào.
- Chỉ ngăn xếp đệ quy.
- Bộ nhớ phụ cực đại đang sống, bao gồm cả heap và bộ đệm.

Ví dụ, thuật toán sinh tập con có thể dùng \(O(n)\) bộ nhớ phụ khi phát từng kết quả ra luồng. Nếu giữ mọi kết quả trong một danh sách, bộ nhớ đầu ra có thể là \(O(n2^n)\). Cùng một thuật toán lõi nhưng quy ước lưu kết quả khác nhau dẫn đến con số bộ nhớ khác nhau.

Trong hệ thống thực tế, bộ cấp phát có thể giữ lại các trang nhớ đã giải phóng để tái sử dụng thay vì trả ngay cho hệ điều hành. Vì vậy, bộ nhớ tiến trình quan sát được có thể lớn hơn đỉnh dữ liệu còn sống theo mô hình thuật toán. Phân tích tiệm cận thường mô hình hóa dữ liệu còn cần thiết; đo thực nghiệm cần ghi rõ chỉ số đang đo như heap đang dùng, bộ nhớ cư trú hoặc bộ nhớ đỉnh của tiến trình.

## 17. Quy trình phân tích cây đệ quy và đỉnh bộ nhớ

Khi phân tích một thuật toán đệ quy, hãy thực hiện:

1. Vẽ hoặc mô tả cây lời gọi: số nhánh, kích thước bài toán con và điều kiện cơ sở.
2. Tính tổng số nút và chiều cao cây để phân biệt công việc với độ sâu.
3. Xác định lịch thực hiện: tuần tự theo chiều sâu, theo chiều rộng hay song song.
4. Liệt kê dữ liệu mỗi khung giữ trong lúc chờ lời gọi con.
5. Xác định kết quả nào còn sống sau khi lời gọi con trả về.
6. Xác định thời điểm cấp phát, giải phóng và tái sử dụng bộ đệm.
7. Cộng bộ nhớ trên đường hoạt động hoặc trên các nhánh đang chạy đồng thời.
8. Tính đỉnh trong các giai đoạn gọi con, giữ kết quả và kết hợp.
9. Nêu rõ có tính đầu vào và đầu ra hay chỉ tính bộ nhớ phụ.
10. Kiểm tra trường hợp cây cân bằng, cây lệch và trường hợp đầu vào làm độ sâu đạt cực đại.

Một kết luận như “đệ quy dùng \(O(\log n)\) bộ nhớ” chỉ đúng khi độ sâu là \(O(\log n)\), mỗi khung có kích thước hằng số và không có vùng dữ liệu lớn được giữ lại dọc đường gọi. Nếu thiếu một trong các giả định đó, cần điều chỉnh mô hình.

## 18. Những lỗi thường gặp

- **Đồng nhất tổng số nút với đỉnh ngăn xếp.** Cây có thể có số nút theo hàm mũ nhưng thực hiện tuần tự chỉ giữ một đường gọi đang hoạt động.
- **Chỉ đếm số khung mà bỏ qua dữ liệu trong khung.** Mỗi khung có thể giữ mảng hoặc kết quả lớn.
- **Quên kết quả nhánh trước.** Kết quả đã trả về vẫn chiếm bộ nhớ nếu cha còn giữ tham chiếu.
- **Coi hai lời gọi tuần tự là hai lời gọi đồng thời.** Với thực hiện tuần tự, bộ nhớ của hai cây con không tự động cộng lại.
- **Coi hai lời gọi song song giống thực hiện tuần tự.** Các nhánh cùng hoạt động có thể làm tăng đỉnh bộ nhớ.
- **Dùng truy hồi thời gian làm truy hồi không gian.** Thời gian cộng công việc của các nhánh; bộ nhớ phụ thuộc sự chồng lấp.
- **Bỏ qua thứ tự cấp phát và giải phóng.** Hai chương trình tạo cùng lượng dữ liệu nhưng ở thời điểm khác nhau có thể có đỉnh khác nhau.
- **Nhầm bộ nhớ phụ với bộ nhớ đầu ra.** Lưu tất cả kết quả có thể chi phối không gian dù quá trình sinh chỉ cần ít bộ nhớ.
- **Giả định tối ưu lời gọi đuôi luôn tồn tại.** Cần căn cứ vào ngôn ngữ và môi trường thực thi.
- **Bỏ qua cây đệ quy lệch.** Cây cân bằng có chiều cao logarit, nhưng cây suy biến có thể có chiều cao tuyến tính.

## 19. Bài tập tự luyện

**Bài 1.** Một hàm đệ quy tạo hai lời gọi con kích thước \(n-1\) và thực hiện chúng tuần tự. Mỗi khung lời gọi giữ \(O(1)\) biến, không giữ kết quả lớn. Nếu độ sâu lớn nhất là \(n\), hãy cho biết cận bộ nhớ ngăn xếp và vì sao không lấy tổng số nút của cây làm cận đó.

**Gợi ý đáp án:** Ngăn xếp có tối đa \(O(n)\) khung trên một đường đi, mỗi khung \(O(1)\), nên bộ nhớ ngăn xếp là \(O(n)\). Tổng số nút có thể lớn hơn nhiều nhưng các nhánh được xử lý tuần tự; lời gọi của nhánh trước đã trả về trước khi nhánh tiếp theo được thực hiện.

**Bài 2.** Một cây nhị phân có \(N\) nút. Với cây cân bằng, DFS đệ quy và BFS có cận bộ nhớ phụ điển hình nào?

**Gợi ý đáp án:** Cây cân bằng có chiều cao \(h=\Theta(\log N)\), nên ngăn xếp DFS là \(O(\log N)\) nếu mỗi khung dùng hằng số bộ nhớ. Độ rộng mức cuối có thể là \(\Theta(N)\), nên hàng đợi BFS có thể cần \(O(N)\) bộ nhớ.

**Bài 3.** Một lời gọi cha thực hiện nhánh A, giữ kết quả A có kích thước \(r_A\), sau đó mới thực hiện nhánh B. Trong lúc chạy B, nhánh B cần đỉnh \(S_B\). Hãy viết một cận cho lượng bộ nhớ liên quan đến giai đoạn này.

**Gợi ý đáp án:** Nếu khung cha dùng \(L\) bộ nhớ, trong lúc B chạy cần ít nhất tính phần chồng lấp \(L+r_A+S_B\). Nếu có thêm đầu vào, bộ đệm hoặc dữ liệu khác đang sống, phải cộng các thành phần đó. Đổi thứ tự có thể thay kết quả được giữ trong lúc nhánh còn lại chạy.

**Bài 4.** Cây đệ quy sinh mọi tập con của tập \(n\) phần tử có \(2^n\) lá. Nếu thuật toán dùng một danh sách hiện tại được cập nhật tại chỗ và chỉ phát kết quả ra luồng, hãy phân biệt bộ nhớ phụ với bộ nhớ cần để lưu tất cả kết quả.

**Gợi ý đáp án:** Độ sâu cây là \(O(n)\), nên ngăn xếp và danh sách hiện tại cần \(O(n)\) bộ nhớ phụ. Nếu lưu mọi tập con, có \(2^n\) kết quả và mỗi kết quả có thể chứa đến \(n\) phần tử, nên bộ nhớ đầu ra có thể là \(O(n2^n)\).

## Kết luận

Cây đệ quy mô tả tổng thể các lời gọi, nhưng đỉnh bộ nhớ phụ thuộc những lời gọi và dữ liệu nào cùng sống tại một thời điểm. Khi thực hiện tuần tự theo chiều sâu, ngăn xếp thường tương ứng với một đường từ gốc đến nút hiện tại; khi giữ kết quả nhánh trước hoặc chạy các nhánh song song, nhiều vùng nhớ có thể chồng lấp. Để phân tích chính xác, cần theo dõi kích thước khung, dữ liệu tạm, kết quả được giữ, thứ tự gọi nhánh và thời điểm giải phóng. Phân biệt tổng công việc với đỉnh bộ nhớ giúp chọn cách thực hiện phù hợp khi thuật toán có cây đệ quy lớn.
