# Chi phí biến đổi đầu vào và chuyển kết quả về bài toán gốc

Quy dẫn (reduction) dùng một bài toán đã biết để biểu diễn một bài toán khác. Ta biến đổi đầu vào của bài toán gốc thành một thể hiện của bài toán đích, giải bài toán đích bằng thuật toán sẵn có, rồi diễn giải kết quả để trả lời bài toán gốc. Khi phân tích một phép quy dẫn, không thể chỉ tính thời gian chạy của thuật toán đích: việc tạo thể hiện mới và chuyển kết quả trở lại cũng tiêu tốn thời gian, bộ nhớ và có thể làm kích thước dữ liệu tăng lên.

Gọi `x` là đầu vào bài toán gốc, `f(x)` là thể hiện bài toán đích, `A_B` là thuật toán giải bài toán đích và `g(x,y)` là phép chuyển lời giải `y` của bài toán đích về lời giải cho `x`. Chi phí tổng quát có dạng:

\[
T_{total}(x)=T_f(x)+T_B(f(x))+T_g(x,y)
\]

Trong đó `T_f` là chi phí biến đổi đầu vào, `T_B` là chi phí giải thể hiện đích, còn `T_g` là chi phí giải mã hoặc chuyển kết quả. Nếu bỏ qua hai thành phần đầu/cuối, ta có thể đánh giá thấp thời gian thực tế hoặc đưa ra kết luận sai về việc phép quy dẫn có bảo toàn tính đa thức hay không.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán, đồng thời dùng quy dẫn để so sánh độ khó giữa các bài toán. Bài học này trình bày hai phép biến đổi ở hai đầu của quy trình quy dẫn, cách tính tổng chi phí theo kích thước thể hiện đích và ví dụ từ 3-SAT sang CLIQUE để thấy cả việc xây dựng đồ thị lẫn giải mã nghiệm đều phải được tính.

## 1. Một phép quy dẫn gồm những bước nào?

Giả sử cần giải bài toán `A` nhưng đã có thuật toán giải bài toán `B`. Một quy dẫn từ `A` sang `B` thường có ba bước:

1. **Biến đổi đầu vào:** nhận thể hiện `x` của `A` và tạo thể hiện `f(x)` của `B`.
2. **Giải bài toán đích:** chạy thuật toán `B` trên `f(x)` để thu kết quả `y`.
3. **Chuyển kết quả:** dùng `x` và `y` để tạo câu trả lời hoặc lời giải cho bài toán gốc `A`.

Sơ đồ luồng dữ liệu:

```text
Thể hiện x của A
       |
       v
Biến đổi f(x)       Chi phí T_f
       |
       v
Thể hiện của B
       |
       v
Giải B bằng A_B    Chi phí T_B
       |
       v
Kết quả y của B
       |
       v
Chuyển g(x, y)      Chi phí T_g
       |
       v
Câu trả lời / lời giải cho A
```

Với bài toán quyết định, bước cuối thường chỉ cần giữ nguyên câu trả lời YES/NO nếu quy dẫn bảo toàn tính đúng đắn. Với bài toán tìm kiếm hoặc tối ưu, thuật toán đích có thể trả về một chứng cứ hay cấu hình cụ thể; khi đó cần một phép ánh xạ lời giải để chuyển chứng cứ đó về bài toán gốc.

## 2. Phân biệt quy dẫn quyết định và quy dẫn lời giải

### Bài toán quyết định

Một phép quy dẫn many-one (Karp) từ `A` sang `B` là phép biến đổi `f` sao cho:

\[
x\in A\iff f(x)\in B
\]

Nghĩa là câu trả lời YES/NO được bảo toàn. Nếu `f` tính được trong thời gian đa thức, mọi thuật toán đa thức giải `B` cũng tạo ra thuật toán đa thức giải `A`: biến đổi `x`, chạy bộ giải `B`, rồi dùng kết quả YES/NO.

Với dạng quy dẫn này, không nhất thiết có bước giải mã một cấu trúc nghiệm; câu trả lời của bài toán đích đã là câu trả lời cho bài toán gốc. Dù vậy, chi phí tạo `f(x)` vẫn phải được tính.

### Bài toán tìm kiếm hoặc tối ưu

Nếu bài toán đích trả về một lời giải `y`, ta thường cần thêm hàm `g` để tạo lời giải cho đầu vào gốc:

\[
y\in Sol_B(f(x))\quad\Longrightarrow\quad
g(x,y)\in Sol_A(x)
\]

Hàm `g` có thể cần cả đầu vào gốc `x` lẫn lời giải đích `y`. Phép quy dẫn chỉ hữu ích cho việc giải bài toán gốc nếu:

- `f` tạo được thể hiện đích hợp lệ.
- Tính đúng đắn được bảo toàn theo cả hai chiều cần thiết.
- Nếu bài toán yêu cầu lời giải, `g` chuyển mọi lời giải hợp lệ của bài toán đích thành lời giải hợp lệ của bài toán gốc.
- Các bước `f` và `g` có chi phí được kiểm soát.

Không thể giả định rằng một lời giải của bài toán đích tự động có cùng ý nghĩa với lời giải của bài toán gốc. Cần mô tả rõ quy tắc giải mã và chứng minh nó bảo toàn các ràng buộc.

## 3. Công thức tính tổng chi phí

Gọi:

- `n=|x|` là độ dài mã hóa của đầu vào gốc.
- `m=|f(x)|` là độ dài mã hóa của thể hiện đích.
- `T_f(n)` là thời gian tạo thể hiện đích.
- `T_B(m)` là thời gian chạy thuật toán giải bài toán đích trên đầu vào dài `m`.
- `T_g(n,m)` là thời gian chuyển kết quả về bài toán gốc.

Khi các giai đoạn được thực hiện tuần tự:

\[
\boxed{T_{total}(n)=T_f(n)+T_B(m)+T_g(n,m)}
\]

Nếu bộ giải đích có thời gian `O(h(m))`, cận tổng là:

\[
T_{total}(n)=O(T_f(n)+h(m)+T_g(n,m))
\]

Để kết luận quy dẫn chạy trong thời gian đa thức theo kích thước đầu vào gốc, cần chứng minh cả ba điều:

1. `T_f(n)` là đa thức theo `n`.
2. Kích thước thể hiện đích `m` bị chặn bởi một đa thức theo `n`.
3. `T_g(n,m)` là đa thức theo kích thước dữ liệu liên quan.

Nếu `m≤n^d` và bộ giải đích chạy `O(m^c)`, thì phần giải bài toán đích có cận `O(n^{dc})`. Vì vậy, phép quy dẫn đa thức không làm mất tính đa thức của một thuật toán đích đa thức.

## 4. Vì sao phải đo kích thước thể hiện đích?

Thời gian của thuật toán đích phụ thuộc vào kích thước `m` của thể hiện sau biến đổi, không nhất thiết phụ thuộc trực tiếp vào `n` theo cùng một bậc. Một phép biến đổi có thể tạo ra:

- Thể hiện cùng kích thước: `m=Θ(n)`.
- Thể hiện lớn hơn theo đa thức: `m=Θ(n²)` hoặc `m=Θ(n^3)`.
- Thể hiện tăng theo hàm mũ: `m=2^{Θ(n)}`.

Ví dụ, nếu bộ giải đích chạy `O(m²)`:

| Kích thước thể hiện đích | Chi phí bộ giải theo `n` |
|---|---|
| `m=Θ(n)` | `O(n²)` |
| `m=Θ(n²)` | `O(n⁴)` |
| `m=Θ(n³)` | `O(n⁶)` |
| `m=2^{Θ(n)}` | `2^{Θ(n)}` |

Một phép quy dẫn vẫn có thể là quy dẫn đa thức nếu `m` chỉ tăng đa thức và `f` được tính trong thời gian đa thức. Tuy nhiên, mức tăng kích thước ảnh hưởng đáng kể đến cận thời gian sau khi thay `m` bằng hàm của `n`.

Không nên chỉ ghi “phép quy dẫn có thể tính trong thời gian đa thức” rồi bỏ qua độ lớn đầu ra. Trong mô hình máy tính thông thường, việc ghi ra `m` ký hiệu cũng cần ít nhất `Ω(m)` thời gian, nên `m` phải được tính vào chi phí biến đổi.

## 5. Ví dụ: quy dẫn 3-SAT sang CLIQUE

Xét công thức 3-CNF có `r` mệnh đề, mỗi mệnh đề gồm ba literal. Ta muốn kiểm tra công thức có thỏa mãn được hay không. Ta xây dựng một đồ thị để chuyển câu hỏi sang bài toán CLIQUE.

### Xây dựng đồ thị

Với mỗi lần xuất hiện của một literal trong một mệnh đề, tạo một đỉnh. Mỗi mệnh đề có ba literal nên đồ thị có `3r` đỉnh. Hai đỉnh được nối cạnh nếu:

- Chúng thuộc hai mệnh đề khác nhau.
- Hai literal không mâu thuẫn, tức không phải một literal là `x` còn literal kia là `¬x`.

Không nối các đỉnh thuộc cùng một mệnh đề. Đặt kích thước clique mục tiêu là `r`.

```text
Mệnh đề C1: (a ∨ ¬b ∨ c)       Mệnh đề C2: (¬a ∨ d ∨ b)

Tạo 3 đỉnh cho C1 và 3 đỉnh cho C2.
Chỉ nối đỉnh của hai mệnh đề nếu hai literal không phủ định nhau.
Không nối hai đỉnh cùng thuộc một mệnh đề.
```

Vì đồ thị có `3r` đỉnh, số cặp đỉnh có thể xét là `O(r²)`. Ta có thể xây dựng các cạnh bằng cách kiểm tra các cặp literal thuộc hai mệnh đề khác nhau, nên thời gian xây dựng là `O(r²)` với cách cài đặt trực tiếp. Kích thước đồ thị cũng là đa thức theo kích thước công thức.

### Vì sao phép biến đổi bảo toàn câu trả lời?

**Nếu công thức thỏa mãn:** trong mỗi mệnh đề, chọn một literal có giá trị TRUE theo phép gán thỏa mãn. Hai literal được chọn từ hai mệnh đề khác nhau không thể mâu thuẫn, vì cùng một phép gán không thể làm cả `x` và `¬x` đều TRUE. Do đó, mọi cặp đỉnh được chọn đều có cạnh. Chọn đúng một đỉnh từ mỗi trong `r` mệnh đề tạo thành clique kích thước `r`.

**Nếu đồ thị có clique kích thước `r`:** không có hai đỉnh trong clique thuộc cùng một mệnh đề vì giữa chúng không có cạnh. Do chỉ có `r` mệnh đề, clique gồm đúng một đỉnh từ mỗi mệnh đề. Mọi cặp literal được chọn không mâu thuẫn. Ta gán các biến để tất cả literal đã chọn đều TRUE; vì không có cặp phủ định nhau, phép gán này nhất quán. Mỗi mệnh đề có một literal TRUE, nên công thức thỏa mãn.

Vậy:

\[
\varphi\in 3SAT\iff (G,r)\in CLIQUE
\]

### Chuyển lời giải CLIQUE về phép gán thỏa mãn

Nếu bộ giải CLIQUE trả về một clique kích thước `r`, ta đọc literal tương ứng ở mỗi đỉnh. Gán giá trị cho các biến để các literal được chọn đều TRUE; các biến không xuất hiện trong clique có thể nhận giá trị tùy ý. Do các literal đã chọn không mâu thuẫn, phép gán là nhất quán và thỏa mãn mọi mệnh đề.

Đồ thị có `3r` đỉnh và tối đa `O(r²)` cạnh. Việc đọc clique và tạo phép gán cần thời gian tuyến tính theo số đỉnh/cạnh được trả về cộng số biến cần xuất, nên là đa thức. Như vậy, cả biến đổi đầu vào lẫn chuyển lời giải đều có chi phí đa thức.

## 6. Tính tổng chi phí trong ví dụ 3-SAT → CLIQUE

Gọi `n` là độ dài mã hóa công thức và `r` là số mệnh đề. Vì mỗi mệnh đề có ba literal, `r=O(n)`.

- **Tạo đồ thị:** có `3r` đỉnh và tối đa `O(r²)` cạnh; cách dựng trực tiếp tốn `O(r²)` thời gian.
- **Giải CLIQUE:** nếu bộ giải đích có thời gian `T_CLIQUE(3r,O(r²))`, ta phải thay kích thước thể hiện thực tế vào cận của nó.
- **Giải mã nghiệm:** đọc tối đa `r` literal được chọn và tạo phép gán cho các biến, tốn `O(n+r)` theo cách biểu diễn thông thường.

Do đó:

\[
T_{total}(n)=O(r^2)+T_{CLIQUE}(3r,O(r^2))+O(n+r)
\]

Vì `r=O(n)`, có thể viết cận thô:

\[
T_{total}(n)=O(n^2)+T_{CLIQUE}(O(n),O(n^2))+O(n)
\]

Biểu thức này giữ riêng chi phí quy dẫn và bộ giải đích. Nếu bộ giải CLIQUE chạy trong thời gian đa thức theo kích thước đồ thị, toàn bộ quy trình cũng chạy đa thức theo `n`. Nếu bộ giải đích có thời gian mũ, phép quy dẫn đa thức vẫn giữ tính mũ nhưng số mũ và hằng số có thể thay đổi theo kích thước đồ thị được tạo ra.

## 7. Ví dụ đơn giản: Vertex Cover và Independent Set

Một ví dụ có cả biến đổi đầu vào và chuyển lời giải rất ngắn là quan hệ giữa Vertex Cover và Independent Set.

Cho đồ thị vô hướng `G=(V,E)` và số nguyên `k`:

- Một **vertex cover** là tập đỉnh `C` sao cho mỗi cạnh có ít nhất một đầu mút thuộc `C`.
- Một **independent set** là tập đỉnh `I` không chứa hai đầu mút của cùng một cạnh.

Với mọi đồ thị:

\[
C\text{ là vertex cover}\iff V\setminus C\text{ là independent set}
\]

Vì thế, thể hiện `(G,k)` của Vertex Cover được biến đổi thành `(G, |V|-k)` của Independent Set. Đồ thị không cần thay đổi; chỉ cần tính `|V|-k`, nên chi phí biến đổi là `O(1)` nếu số nguyên vừa mô hình từ máy, hoặc chi phí theo độ dài bit khi dùng mô hình bit.

Nếu bộ giải Independent Set trả về tập `I` có ít nhất `|V|-k` đỉnh, ta chuyển về vertex cover bằng:

\[
C=V\setminus I
\]

Phép lấy phần bù duyệt các đỉnh và cần `O(V)` thời gian, `O(V)` bộ nhớ nếu tạo tập mới, hoặc có thể dùng dấu đánh dấu để quản lý. Tổng chi phí gồm thời gian của bộ giải Independent Set cộng phần chuyển đổi tuyến tính này.

Ví dụ cho thấy ngay cả khi thể hiện đích gần như không đổi, bước chuyển lời giải vẫn có thể cần một lượt duyệt dữ liệu.

## 8. Khi nào chi phí chuyển kết quả có thể chi phối?

Không phải mọi bài toán đích đều trả về một câu trả lời ngắn. Một số bộ giải trả về cấu trúc có kích thước lớn, chẳng hạn:

- Một tập đỉnh, đường đi hoặc cây khung.
- Một phép gán giá trị cho nhiều biến.
- Một lịch biểu hoặc chuỗi thao tác.
- Một phân hoạch hoặc tập các nhóm.

Nếu lời giải đích có `q` phần tử, chỉ riêng việc đọc và xuất các phần tử đó có thể cần `Ω(q)` thời gian. Phép chuyển kết quả có thể cần kiểm tra ràng buộc, đổi tên phần tử, khôi phục thứ tự hoặc xây dựng cấu trúc đầu ra mới.

Ví dụ, nếu một phép quy dẫn tạo đồ thị với `M` đỉnh và bộ giải trả về một đường đi có thể dài `Θ(M)`, việc chuyển đường đi về chuỗi đỉnh của bài toán gốc có thể cần `Θ(M)` thời gian. Nếu chỉ báo cáo thời gian của bộ giải mà bỏ qua giải mã, ta đã bỏ sót một thành phần cùng bậc với kích thước đầu ra.

## 9. Phân tích bộ nhớ của phép quy dẫn

Chi phí bộ nhớ cũng gồm nhiều giai đoạn:

- **Lưu đầu vào gốc:** cần giữ `x` nếu hàm giải mã `g` cần đối chiếu với đầu vào ban đầu.
- **Lưu thể hiện đích:** cần bộ nhớ cho `f(x)`, có thể lớn hơn đầu vào gốc.
- **Bộ nhớ của thuật toán đích:** stack, bảng động, cấu trúc dữ liệu và vùng đệm của `A_B`.
- **Lưu lời giải đích:** có thể phải giữ `y` để giải mã.
- **Tạo lời giải gốc:** có thể cần một cấu trúc đầu ra mới.

Nếu các giai đoạn chạy tuần tự và có thể giải phóng dữ liệu tạm sau khi dùng, bộ nhớ cực đại thường là bộ nhớ của giai đoạn lớn nhất cộng dữ liệu cần giữ lại. Không nên cộng tất cả kích thước cấp phát tích lũy nếu các đối tượng không cùng tồn tại. Ngược lại, nếu phải giữ đầu vào gốc, thể hiện đích và lời giải đích cùng lúc, cần tính tổng các vùng sống đồng thời.

Trong ví dụ 3-SAT → CLIQUE, đồ thị đích có `O(r²)` cạnh nên bộ nhớ lưu đồ thị có thể là `O(r²)` với danh sách cạnh. Nếu dùng ma trận kề, bộ nhớ là `O(r²)` theo số đỉnh `3r` trong trường hợp này. Khi giải mã, có thể giữ đồ thị và phép gán đồng thời; cần nêu rõ cách cài đặt để tính peak memory.

## 10. Quy dẫn đa thức và độ khó NP

Một phép quy dẫn đa thức từ `A` sang `B` cho phép dùng bộ giải của `B` để giải `A` với overhead đa thức. Vì vậy, nếu `A` là bài toán khó và `A≤_p B`, thì `B` ít nhất khó bằng `A` theo nghĩa độ khó tương ứng.

Để chứng minh `B` là NP-hard, hướng quy dẫn quan trọng là từ một bài toán `A` đã biết NP-hard sang `B`:

\[
A\leq_p B
\]

Nếu có thuật toán đa thức cho `B`, ta có thể giải `A` trong thời gian đa thức bằng cách biến đổi, chạy bộ giải và chuyển kết quả nếu cần. Vì `A` đã NP-hard, một thuật toán đa thức cho `B` sẽ kéo theo thuật toán đa thức cho mọi bài toán trong NP.

Chiều quy dẫn ngược `B≤_p A` không chứng minh `B` NP-hard chỉ từ việc `A` NP-hard. Cần chú ý chiều mũi tên và ý nghĩa “bài toán đích ít nhất khó bằng bài toán nguồn”.

Đối với bài toán quyết định, tính đúng đắn thường thể hiện bằng tương đương YES/NO. Với bài toán tìm kiếm, cần thêm phép chuyển chứng cứ. Cả hai phần đều phải có thời gian đa thức để lập luận về NP-hardness theo quy dẫn đa thức được bảo toàn.

## 11. Chi phí theo mô hình bit và mã hóa số

Kích thước đầu vào trong lý thuyết độ phức tạp thường là độ dài mã hóa, không phải giá trị số học của tham số. Nếu đầu vào chứa số nguyên `K`, kích thước biểu diễn nhị phân của nó là `Θ(log K)` bit.

Một phép biến đổi tạo số `K²` không nhất thiết tạo đầu ra dài gấp đôi theo giá trị số; độ dài bit của `K²` chỉ khoảng gấp đôi độ dài bit của `K`. Ngược lại, một phép biến đổi liệt kê `K` phần tử có thể tạo đầu ra dài `Θ(K)`, là hàm mũ theo `log K` nếu `K` được mã hóa nhị phân.

Vì vậy, khi chứng minh phép quy dẫn đa thức, cần kiểm tra:

- Các số nguyên trong thể hiện đích có độ dài bit đa thức theo đầu vào gốc.
- Không lặp `K` lần chỉ vì tham số `K` có giá trị lớn, nếu `K` chỉ chiếm `O(log K)` bit trong đầu vào.
- Việc ghi ra danh sách, ma trận hoặc cấu trúc có kích thước phụ thuộc giá trị số có thể làm phép biến đổi không còn đa thức theo độ dài mã hóa.

Ví dụ, nếu một bài toán mã hóa số lượng phần tử `K` bằng nhị phân, thuật toán tạo `K` đỉnh có thể cần thời gian `Ω(K)`, trong khi độ dài mã hóa của `K` chỉ là `Θ(log K)`. Chi phí này là mũ theo kích thước đầu vào; không thể gọi phép biến đổi đó là đa thức chỉ vì nó tuyến tính theo giá trị `K`.

## 12. Cách đánh giá một phép quy dẫn

Khi kiểm tra một phép quy dẫn, hãy dùng danh sách sau:

1. **Xác định chiều quy dẫn:** bài toán nào là nguồn, bài toán nào là đích?
2. **Định nghĩa phép biến đổi `f`:** từng thành phần của thể hiện đích được tạo ra từ dữ liệu gốc như thế nào?
3. **Chứng minh bảo toàn câu trả lời:** chứng minh `x` là YES khi và chỉ khi `f(x)` là YES.
4. **Nếu cần lời giải, định nghĩa `g`:** cách lấy lời giải gốc từ lời giải đích là gì?
5. **Chứng minh giải mã đúng:** mọi lời giải hợp lệ của bài toán đích phải chuyển thành lời giải hợp lệ của bài toán gốc.
6. **Đo thời gian biến đổi:** tính số vòng lặp, thao tác trên cấu trúc và chi phí ghi đầu ra.
7. **Đo kích thước đích:** tìm `m=|f(x)|` theo `n=|x|`, dùng độ dài mã hóa.
8. **Đo chi phí giải mã:** tính thời gian đọc, kiểm tra, đổi biểu diễn và tạo kết quả gốc.
9. **Tính tổng chi phí:** cộng `T_f`, `T_B` và `T_g`; thay `m` bằng cận theo `n`.
10. **Đánh giá bộ nhớ:** xác định dữ liệu nào tồn tại đồng thời và phần nào có thể giải phóng.

Một phép quy dẫn đa thức cần tất cả overhead thiết yếu có thời gian đa thức và kích thước thể hiện đích bị chặn đa thức. Nếu bài toán yêu cầu lời giải, phép giải mã cũng phải đa thức.

## 13. Những lỗi thường gặp

- **Chỉ tính thời gian của bộ giải đích:** bỏ qua việc tạo thể hiện và chuyển kết quả.
- **Không đo kích thước `m`:** thời gian `T_B(m)` phải được biểu diễn theo kích thước thực tế của đầu vào đích.
- **Giả định đầu ra của bài toán đích là lời giải gốc:** thường cần một ánh xạ `g` và chứng minh tính đúng đắn.
- **Chỉ chứng minh một chiều YES kéo theo YES:** quy dẫn many-one cần tương đương hai chiều.
- **Đảo chiều quy dẫn khi chứng minh độ khó:** muốn chứng minh `B` khó từ `A` khó, cần quy dẫn `A≤_p B`.
- **Đếm theo giá trị số thay vì độ dài bit:** có thể đánh giá sai tính đa thức của phép biến đổi.
- **Bỏ qua chi phí xuất thể hiện đích:** đầu ra có `m` ký hiệu cần ít nhất `Ω(m)` thời gian để ghi.
- **Bỏ qua kích thước lời giải:** chuyển một đường đi hoặc tập đỉnh dài có thể tốn thời gian tuyến tính theo kích thước chứng cứ.
- **Cộng sai bộ nhớ:** cần phân biệt peak memory với tổng lượng cấp phát qua các giai đoạn.
- **Cho rằng quy dẫn đa thức làm mọi thuật toán nhanh:** nó chỉ bảo toàn tính đa thức và quan hệ độ khó; mức tăng kích thước vẫn có thể làm thời gian thực tế lớn.

Một phép quy dẫn hữu ích phải bảo toàn câu trả lời hoặc lời giải, đồng thời kiểm soát chi phí ở cả hai đầu. Hãy tính thời gian biến đổi đầu vào, kích thước thể hiện đích, thời gian chạy bộ giải và thời gian chuyển kết quả về bài toán gốc. Khi tất cả overhead cần thiết là đa thức theo độ dài mã hóa đầu vào, quy dẫn đa thức cho phép truyền kết quả về khả năng giải trong thời gian đa thức và lập luận về độ khó giữa các bài toán. Bỏ qua một trong hai phép biến đổi có thể làm sai cả phân tích hiệu năng lẫn kết luận độ phức tạp.
