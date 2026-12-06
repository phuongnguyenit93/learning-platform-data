# Đường đi Hamilton, chu trình Hamilton và sự khác biệt với Euler

Trong chương **Đường đi và mạng**, bài học này phân biệt hai mục tiêu thường gặp khi đi qua một đồ thị: thăm mỗi đỉnh đúng một lần và đi qua mỗi cạnh đúng một lần. Đường đi Hamilton đi qua tất cả đỉnh mà không lặp đỉnh; chu trình Hamilton còn quay về điểm xuất phát. Trong khi đó, đường đi Euler sử dụng mọi cạnh đúng một lần và có thể đi qua một đỉnh nhiều lần. Hiểu rõ đối tượng cần đi qua là đỉnh hay cạnh giúp chọn đúng mô hình và thuật toán cho bài toán mạng.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Các khái niệm Hamilton và Euler là công cụ để mô hình hóa lộ trình, thứ tự thăm trạng thái, kiểm tra kết nối và tối ưu việc di chuyển trong mạng.

Sau bài học, người học có thể:

- Định nghĩa đường đi Hamilton và chu trình Hamilton trong đồ thị hữu hạn.
- Phân biệt đường đi/chu trình Hamilton với đường đi/chu trình Euler.
- Nhận diện các điều kiện cần để một đồ thị có chu trình Hamilton.
- Áp dụng định lý Dirac và định lý Ore như các điều kiện đủ.
- Dùng tính hai phía và đỉnh khớp để suy luận về khả năng Hamilton.
- Mô tả thuật toán tìm chu trình Hamilton bằng quay lui hoặc quy hoạch động tập con.
- Giải thích vì sao bài toán Hamilton khó hơn bài toán Euler trên đồ thị tổng quát.
- Chọn mô hình Hamilton hoặc Euler phù hợp với một bài toán mạng thực tế.

## 1. Đồ thị, đường đi và chu trình

Trong bài học, ta xét đồ thị đơn vô hướng hữu hạn:

\[
G=(V,E),
\]

trong đó `V` là tập đỉnh và `E` là tập cạnh. Một **đường đi** là dãy đỉnh liên tiếp mà mỗi cặp đỉnh đứng cạnh nhau trong dãy được nối bởi một cạnh. Một **chu trình** là một đường đi khép kín, có đỉnh đầu trùng đỉnh cuối.

Khi xét đường đi đơn, các đỉnh không lặp lại. Với chu trình đơn trong đồ thị đơn, các đỉnh xuất hiện chỉ một lần, ngoại trừ đỉnh đầu được lặp lại ở cuối để khép kín chu trình.

Hai câu hỏi đếm khác nhau sẽ dẫn đến hai khái niệm trọng tâm:

- Ta cần thăm tất cả **đỉnh** hay không?
- Ta cần sử dụng tất cả **cạnh** hay không?

Hamilton tập trung vào đỉnh; Euler tập trung vào cạnh.

## 2. Đường đi Hamilton

Một **đường đi Hamilton** (*Hamiltonian path*) trong đồ thị `G` là một đường đi đi qua mọi đỉnh của `G` đúng một lần.

Nếu đồ thị có `n` đỉnh, một đường đi Hamilton có đúng `n` đỉnh và `n−1` cạnh. Thứ tự các đỉnh có thể được viết:

\[
v_1,v_2,\ldots,v_n,
\]

trong đó:

- Mọi đỉnh của `G` xuất hiện đúng một lần.
- Với mỗi `i=1,...,n−1`, cạnh `{vᵢ,vᵢ₊₁}` thuộc `E`.

Đường đi Hamilton không bắt buộc bắt đầu hoặc kết thúc tại một đỉnh được chỉ định, trừ khi đề bài thêm điều kiện đó.

### Ví dụ

Đồ thị đường đi `P₄` có các đỉnh `a,b,c,d` và các cạnh `ab,bc,cd`. Dãy:

\[
a\to b\to c\to d
\]

là một đường đi Hamilton vì nó thăm cả bốn đỉnh đúng một lần.

Một đồ thị có thể có nhiều đường đi Hamilton khác nhau, hoặc không có đường đi Hamilton nào.

## 3. Chu trình Hamilton

Một **chu trình Hamilton** (*Hamiltonian cycle*) là chu trình đi qua mọi đỉnh của đồ thị đúng một lần rồi quay về đỉnh xuất phát.

Với đồ thị đơn có ít nhất 3 đỉnh, một chu trình Hamilton có dạng:

\[
v_1\to v_2\to\cdots\to v_n\to v_1,
\]

trong đó `v₁,...,vₙ` là tất cả các đỉnh phân biệt của `G`, và mọi cặp liên tiếp kể cả `{vₙ,v₁}` đều là cạnh.

Đồ thị có chu trình Hamilton được gọi là **đồ thị Hamilton** (*Hamiltonian graph*). Mọi đồ thị có chu trình Hamilton đều có đường đi Hamilton: chỉ cần bỏ một cạnh của chu trình. Chiều ngược lại không đúng; có đường đi Hamilton chưa chắc có chu trình Hamilton.

### Ví dụ

Đồ thị chu trình `C₄` có chu trình Hamilton:

\[
a\to b\to c\to d\to a.
\]

Trong khi đó `P₄` có đường đi Hamilton nhưng không có chu trình Hamilton vì hai đầu mút không được nối với nhau.

## 4. Đường đi Euler và chu trình Euler

Một **đường đi Euler** (*Euler trail* hoặc *Eulerian trail*) là một hành trình đi qua mỗi cạnh của đồ thị đúng một lần. Hành trình có thể lặp lại đỉnh.

Một **chu trình Euler** (*Euler circuit* hoặc *Eulerian circuit*) là đường đi Euler khép kín: bắt đầu và kết thúc tại cùng một đỉnh, đồng thời sử dụng mỗi cạnh đúng một lần.

Đồ thị có chu trình Euler được gọi là **đồ thị Euler**. Đồ thị có đường đi Euler mở nhưng không có chu trình Euler thường được gọi là nửa Euler (*semi-Eulerian*).

Điểm cốt lõi:

- Hamilton: mọi đỉnh được thăm đúng một lần.
- Euler: mọi cạnh được đi qua đúng một lần.

Trong đường đi Euler, một đỉnh có thể xuất hiện nhiều lần trong dãy vì hành trình có thể đi vào và rời khỏi cùng đỉnh qua các cạnh khác nhau.

## 5. Bảng phân biệt Hamilton và Euler

| Đặc điểm | Hamilton | Euler |
|---|---|---|
| Đối tượng phải đi qua | Tất cả đỉnh | Tất cả cạnh |
| Quy tắc lặp | Mỗi đỉnh đúng một lần (trừ việc khép chu trình) | Mỗi cạnh đúng một lần; đỉnh có thể lặp |
| Đường đi | Bắt đầu và kết thúc có thể khác nhau | Có thể mở nếu có đúng hai đỉnh bậc lẻ |
| Chu trình | Thăm mỗi đỉnh một lần rồi quay về đầu | Dùng mọi cạnh một lần rồi quay về đầu |
| Điều kiện đặc trưng dễ kiểm tra | Không có tiêu chuẩn đơn giản cần-và-đủ tổng quát cho đồ thị đơn | Dựa vào tính liên thông và số đỉnh bậc lẻ |
| Độ khó tổng quát | Tìm chu trình Hamilton là NP-đầy đủ | Tìm đường đi/chu trình Euler có thuật toán thời gian tuyến tính |

Đừng suy ra một đồ thị Hamilton nhất thiết là Euler hoặc ngược lại. Hai tính chất đặt ra hai yêu cầu khác nhau.

## 6. Ví dụ cho thấy hai khái niệm khác nhau

### Đường đi `P₄`

Đồ thị `P₄` có dãy:

\[
a-b-c-d.
\]

Nó có đường đi Hamilton `a→b→c→d`. Nó cũng có đường đi Euler vì hành trình này dùng mọi cạnh đúng một lần. Tuy nhiên:

- Không có chu trình Hamilton vì không có cạnh `da` để khép kín.
- Không có chu trình Euler vì hai đỉnh `a,d` có bậc lẻ.

### Hai tam giác chung một đỉnh

Xét đồ thị gồm hai tam giác `a-b-c-a` và `a-d-e-a`, chỉ chung đỉnh `a`:

```mermaid
graph LR
    B((b)) --- A((a))
    A --- C((c))
    C --- B
    A --- D((d))
    D --- E((e))
    E --- A
```

Đồ thị có chu trình Euler:

\[
a\to b\to c\to a\to d\to e\to a.
\]

Mỗi cạnh được sử dụng đúng một lần và mọi đỉnh đều có bậc chẵn. Nhưng đồ thị không có chu trình Hamilton. Đỉnh `a` là đỉnh khớp: bỏ `a` đi thì đồ thị tách thành hai thành phần. Một chu trình đơn không thể đi qua `a` hai lần để nối cả hai tam giác mà vẫn thăm mỗi đỉnh đúng một lần.

Ví dụ này chứng minh một đồ thị có thể Euler nhưng không Hamilton.

## 7. Điều kiện cần cho chu trình Hamilton

Các điều kiện sau là **cần**, nghĩa là đồ thị Hamilton phải thỏa mãn chúng. Tuy nhiên, thỏa mãn một hoặc nhiều điều kiện này chưa chắc đã bảo đảm có chu trình Hamilton.

### 7.1. Đồ thị phải liên thông

Nếu đồ thị có chu trình đi qua mọi đỉnh, mọi đỉnh đều nằm trên cùng một chu trình và do đó đồ thị phải liên thông.

### 7.2. Mọi đỉnh phải có bậc ít nhất 2

Trong chu trình Hamilton, mỗi đỉnh phải có hai cạnh của chu trình đi vào và đi ra. Vì vậy:

\[
\boxed{deg(v)\ge2\quad\text{với mọi }v\in V.}
\]

Nếu có một đỉnh bậc 0 hoặc 1, đồ thị không thể có chu trình Hamilton.

### 7.3. Không có đỉnh khớp

Một **đỉnh khớp** (*cut vertex*) là đỉnh mà khi xóa nó cùng các cạnh kề, số thành phần liên thông của đồ thị tăng lên.

Đồ thị có chu trình Hamilton không có đỉnh khớp. Trực giác: một chu trình đi qua mọi đỉnh vẫn cung cấp một đường vòng thay thế; xóa một đỉnh khỏi chu trình chỉ để lại một đường đi nối tất cả các đỉnh còn lại. Vì vậy đồ thị còn lại vẫn liên thông.

Điều kiện này cũng có thể phát biểu là đồ thị Hamilton có tính 2-liên thông (với đồ thị có ít nhất 3 đỉnh).

### 7.4. Đồ thị hai phía phải có hai phía bằng nhau

Trong đồ thị hai phía `G=(U∪W,E)`, mọi cạnh nối một đỉnh thuộc `U` với một đỉnh thuộc `W`. Khi đi dọc theo một chu trình, ta phải luân phiên giữa hai phía.

Một chu trình Hamilton chứa tất cả đỉnh nên số đỉnh hai phía phải bằng nhau:

\[
\boxed{|U|=|W|.}
\]

Do đó, đồ thị hai phía có số đỉnh ở hai phía khác nhau không thể có chu trình Hamilton.

Tương tự, nếu đồ thị hai phía có đường đi Hamilton thì:

\[
\boxed{\bigl||U|-|W|\bigr|\le1.}
\]

Vì một đường đi luân phiên giữa hai phía, số lần xuất hiện ở hai phía chỉ có thể bằng nhau hoặc lệch nhau một đỉnh.

## 8. Điều kiện đủ: định lý Dirac

Một điều kiện đủ nổi tiếng để bảo đảm có chu trình Hamilton là **định lý Dirac**:

> Nếu `G` là đồ thị đơn có `n≥3` đỉnh và bậc tối thiểu thỏa
> 
> \[
> \delta(G)\ge\frac n2,
> \]
> 
> thì `G` có chu trình Hamilton.

Ở đây `δ(G)=min{deg(v):v∈V}` là bậc nhỏ nhất của đồ thị.

### Ví dụ

Xét đồ thị đơn có 8 đỉnh và mọi đỉnh có bậc ít nhất 4. Ta có:

\[
\delta(G)\ge4=\frac82.
\]

Theo định lý Dirac, đồ thị có chu trình Hamilton.

Dirac là điều kiện **đủ**, không phải điều kiện cần. Nếu `δ(G)<n/2`, ta chỉ biết định lý không áp dụng được; không thể kết luận đồ thị không Hamilton.

## 9. Điều kiện đủ: định lý Ore

Một tiêu chuẩn đủ khác là **định lý Ore**:

> Nếu `G` là đồ thị đơn có `n≥3` đỉnh và với mọi cặp đỉnh phân biệt `u,v` không kề nhau đều có
> 
> \[
> deg(u)+deg(v)\ge n,
> \]
> 
> thì `G` có chu trình Hamilton.

Định lý Ore tổng quát hơn Dirac theo nghĩa điều kiện bậc được kiểm tra trên các cặp đỉnh không kề nhau, thay vì yêu cầu từng đỉnh có bậc ít nhất `n/2`.

Nếu `G` thỏa điều kiện Dirac thì với mọi cặp đỉnh không kề `u,v`:

\[
deg(u)+deg(v)\ge\frac n2+\frac n2=n,
\]

nên điều kiện Ore cũng được thỏa mãn.

Như với Dirac, điều kiện Ore là đủ nhưng không cần. Không thỏa điều kiện Ore không đồng nghĩa không có chu trình Hamilton.

## 10. Điều kiện Euler trong đồ thị vô hướng

Euler có tiêu chuẩn cần-và-đủ đơn giản dựa trên bậc đỉnh.

Với đồ thị vô hướng hữu hạn có ít nhất một cạnh, bỏ qua các đỉnh cô lập khi xét liên thông:

- Đồ thị có **chu trình Euler** khi và chỉ khi mọi đỉnh có bậc dương nằm trong cùng một thành phần liên thông và mọi đỉnh đều có bậc chẵn.
- Đồ thị có **đường đi Euler mở** khi và chỉ khi mọi đỉnh có bậc dương nằm trong cùng một thành phần liên thông và có đúng hai đỉnh bậc lẻ.

Nếu đồ thị liên thông (kể cả các đỉnh cô lập không gây vấn đề khi không có cạnh), cách phát biểu quen thuộc là:

- 0 đỉnh bậc lẻ: có chu trình Euler.
- 2 đỉnh bậc lẻ: có đường đi Euler mở, bắt đầu ở một đỉnh lẻ và kết thúc ở đỉnh lẻ còn lại.
- Nhiều hơn 2 đỉnh bậc lẻ: không có đường đi Euler.

### Vì sao số đỉnh bậc lẻ quyết định?

Trong một hành trình Euler khép kín, mỗi lần đi vào một đỉnh phải có một lần đi ra tương ứng, nên các cạnh kề với đỉnh được ghép thành từng cặp. Bậc của mọi đỉnh vì vậy chẵn.

Trong hành trình Euler mở, chỉ hai đầu mút có một lần vào/ra không được ghép cặp; chúng có bậc lẻ. Các đỉnh ở giữa vẫn có bậc chẵn.

Định lý bắt tay bảo đảm tổng số đỉnh bậc lẻ là chẵn, nhưng để có đường đi Euler, số đó phải là 0 hoặc 2 và đồ thị phải liên thông trên các đỉnh có cạnh.

## 11. So sánh điều kiện Hamilton và Euler

| Câu hỏi | Hamilton | Euler |
|---|---|---|
| Có cần liên thông? | Có, nếu có chu trình Hamilton | Các đỉnh có bậc dương phải nằm trong một thành phần liên thông |
| Điều kiện bậc đơn giản | Chu trình cần `deg(v)≥2` cho mọi đỉnh | Chu trình cần mọi bậc chẵn; đường đi mở cần đúng 2 đỉnh bậc lẻ |
| Đỉnh khớp | Chu trình Hamilton không thể có đỉnh khớp | Đồ thị Euler có thể có đỉnh khớp |
| Đồ thị hai phía | Chu trình Hamilton cần hai phía bằng nhau | Không có điều kiện cân bằng hai phía tương tự |
| Tiêu chuẩn tổng quát | Không có tiêu chuẩn bậc đơn giản cần-và-đủ | Có tiêu chuẩn bậc và liên thông cần-và-đủ |
| Thuật toán tổng quát | Bài toán quyết định NP-đầy đủ | Hierholzer tìm đường/chu trình trong `O(|V|+|E|)` |

Các điều kiện trong bảng áp dụng cho đồ thị vô hướng theo phạm vi đã nêu. Với đồ thị có hướng, tiêu chuẩn Euler và Hamilton cần được phát biểu theo bậc vào, bậc ra và hướng cạnh.

## 12. Tìm đường đi hoặc chu trình Hamilton bằng quay lui

Một cách trực tiếp là xây dựng dãy đỉnh từng bước. Tại mỗi bước, ta chọn một đỉnh chưa được thăm và kề với đỉnh cuối hiện tại. Nếu đã thăm tất cả đỉnh, ta kiểm tra thêm cạnh nối đỉnh cuối với đỉnh đầu nếu cần chu trình.

Mã giả tìm chu trình Hamilton:

```text
hamiltonian_cycle(G):
    choose a start vertex s
    path = [s]
    used = {s}

    search(current):
        if length(path) == number_of_vertices(G):
            return edge(current, s)

        for v in neighbors(current):
            if v not in used:
                add v to used and path
                if search(v):
                    return true
                remove v from path and used

        return false

    return search(s)
```

Để tìm đường đi Hamilton, không cần kiểm tra cạnh quay về `s`; có thể thử các đỉnh bắt đầu hoặc thêm một đỉnh nguồn giả nối với mọi đỉnh để biến bài toán đường đi thành bài toán chu trình trong đồ thị mở rộng thích hợp.

Quay lui có thể loại bỏ sớm một nhánh khi không còn cách mở rộng hợp lệ. Tuy nhiên, số thứ tự đỉnh cần xét có thể tăng theo giai thừa, nên phương pháp này không hiệu quả với đồ thị lớn trong trường hợp xấu nhất.

## 13. Quy hoạch động tập con cho chu trình Hamilton

Với đồ thị có `n` đỉnh, có thể dùng quy hoạch động theo tập con (thuật toán Held–Karp). Cố định một đỉnh bắt đầu `s` để tránh xét lại cùng chu trình qua các cách xoay điểm bắt đầu.

Định nghĩa:

\[
DP[S][v]=\text{true}
\]

nếu tồn tại một đường đi bắt đầu tại `s`, đi qua đúng tập đỉnh `S` và kết thúc tại `v`. Ta chỉ xét `s∈S`.

Điều kiện cơ sở:

\[
DP[\{s\}][s]=true.
\]

Chuyển trạng thái, với `v∈S` và `v≠s`:

\[
DP[S][v]=\bigvee_{u\in S\setminus\{v\}}
\bigl(DP[S\setminus\{v\}][u]\land\{u,v\}\in E\bigr).
\]

Có chu trình Hamilton khi và chỉ khi tồn tại `v≠s` sao cho:

\[
DP[V][v]=true\quad\text{và}\quad\{v,s\}\in E.
\]

Có `O(2ⁿ)` tập con và tối đa `n` đỉnh kết thúc; mỗi trạng thái xét tối đa `n` đỉnh trước đó. Độ phức tạp điển hình là:

\[
O(n^2 2^n)\text{ thời gian},\qquad
O(n2^n)\text{ bộ nhớ}.
\]

Phương pháp này vẫn tăng theo hàm mũ nhưng thường tốt hơn liệt kê mọi hoán vị khi `n` vừa phải.

## 14. Tìm đường đi Euler bằng thuật toán Hierholzer

Với đồ thị vô hướng thỏa điều kiện Euler, thuật toán **Hierholzer** tìm chu trình Euler trong thời gian tuyến tính theo kích thước đồ thị.

Ý tưởng:

1. Bắt đầu từ một đỉnh có cạnh (hoặc một đỉnh bậc lẻ nếu tìm đường đi Euler mở).
2. Đi theo một cạnh chưa sử dụng, đánh dấu cạnh đó đã dùng.
3. Tiếp tục cho đến khi quay lại điểm bắt đầu hoặc không còn cạnh chưa dùng tại đỉnh hiện tại.
4. Nếu còn cạnh chưa dùng gắn với một đỉnh trên hành trình, tạo một chu trình mới từ đỉnh đó rồi ghép vào hành trình cũ.
5. Lặp đến khi mọi cạnh đều được dùng.

Mã giả rút gọn:

```text
hierholzer(G, start):
    stack = [start]
    circuit = []

    while stack is not empty:
        v = top(stack)
        if v has an unused incident edge (v, u):
            mark edge (v, u) as used
            push u onto stack
        else:
            append pop(stack) to circuit

    reverse(circuit)
    return circuit
```

Mỗi cạnh được đánh dấu và xử lý một số lần hằng, mỗi đỉnh được đưa vào và lấy khỏi ngăn xếp theo số lần tỷ lệ với các cạnh đi qua. Với biểu diễn danh sách kề và cấu trúc đánh dấu cạnh phù hợp, thời gian là:

\[
O(|V|+|E|).
\]

Khác với Hamilton, Euler có thể được tìm hiệu quả sau khi kiểm tra điều kiện bậc và liên thông.

## 15. Độ khó tính toán: vì sao Hamilton khó hơn Euler?

Bài toán quyết định **có tồn tại chu trình Hamilton hay không** là NP-đầy đủ đối với đồ thị tổng quát. Điều đó có nghĩa:

- Nếu được cung cấp một chu trình ứng viên, ta có thể kiểm tra trong thời gian đa thức rằng nó đi qua mỗi đỉnh đúng một lần và mọi cạnh liên tiếp đều tồn tại.
- Chưa biết thuật toán thời gian đa thức giải được mọi trường hợp của bài toán trên đồ thị tổng quát; nếu tìm được thuật toán như vậy, ta sẽ có `P=NP`.

Bài toán tìm đường đi Hamilton cũng khó trong trường hợp tổng quát. Các phương pháp thực tế thường dùng quay lui có cắt tỉa, quy hoạch động tập con, heuristic hoặc khai thác cấu trúc đặc biệt của đồ thị.

Ngược lại, bài toán Euler có tiêu chuẩn cấu trúc đơn giản và thuật toán Hierholzer thời gian `O(|V|+|E|)`. Đây là khác biệt quan trọng khi thiết kế hệ thống cần thăm đỉnh hoặc cần đi qua từng liên kết.

## 16. Mô hình hóa ứng dụng

### 16.1. Lộ trình ghé thăm địa điểm

Nếu mỗi địa điểm là một đỉnh và có cạnh khi hai địa điểm có thể di chuyển trực tiếp giữa nhau, lộ trình ghé thăm tất cả địa điểm đúng một lần là bài toán đường đi Hamilton. Nếu phải quay về nơi xuất phát, ta cần chu trình Hamilton.

Nếu mỗi con đường cần được kiểm tra hoặc đi qua đúng một lần, bài toán gần với đường đi Euler hơn. Trong thực tế, trọng số, hướng đường, thời gian và giới hạn phương tiện có thể làm mô hình phức tạp hơn hai khái niệm cơ bản.

### 16.2. Kiểm thử các liên kết

Giả sử hệ thống có các thiết bị là đỉnh và các liên kết cần kiểm tra là cạnh. Nếu mục tiêu là kiểm tra từng liên kết đúng một lần, mô hình Euler phù hợp. Nếu mục tiêu là thăm từng thiết bị đúng một lần, mô hình Hamilton phù hợp.

### 16.3. Thứ tự thực thi các tác vụ

Nếu mỗi tác vụ là một đỉnh và cạnh biểu thị hai tác vụ có thể được thực hiện liên tiếp, một thứ tự thực hiện mỗi tác vụ đúng một lần là đường đi Hamilton. Nếu có ràng buộc phụ thuộc có hướng, cần dùng đồ thị có hướng và kiểm tra tính kề theo hướng; không thể áp dụng nguyên xi mọi kết quả của đồ thị vô hướng.

## 17. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Nhầm Hamilton với Euler | Một khái niệm yêu cầu thăm đỉnh, khái niệm kia yêu cầu dùng cạnh | Xác định rõ đối tượng phải đi qua |
| Cho rằng đường đi Hamilton phải quay về điểm đầu | Chỉ chu trình Hamilton mới có điều kiện khép kín | Kiểm tra đề bài yêu cầu đường đi hay chu trình |
| Cho rằng Euler không được lặp đỉnh | Euler chỉ cấm dùng lại cạnh; đỉnh có thể lặp | Theo dõi cạnh đã dùng thay vì chỉ theo dõi đỉnh |
| Cho rằng `deg(v)≥2` đủ để có chu trình Hamilton | Đây chỉ là điều kiện cần | Dùng nó để loại trường hợp không thể, không dùng để kết luận có chu trình |
| Áp dụng Dirac hoặc Ore theo chiều ngược | Các định lý là điều kiện đủ, không phải cần | Nếu điều kiện không thỏa, dùng phương pháp khác |
| Dùng số đỉnh bậc lẻ để kết luận Hamilton | Parity của bậc là tiêu chuẩn Euler | Chỉ áp dụng tiêu chuẩn bậc lẻ cho Euler |
| Chọn sai nhóm đối tượng trong mô hình | Có thể giải bài toán đi qua cạnh trong khi đề yêu cầu thăm đỉnh | Xác định ý nghĩa đỉnh và cạnh trước khi chọn thuật toán |
| Dùng thuật toán Euler để tìm chu trình Hamilton | Hai bài toán có ràng buộc khác nhau | Chọn thuật toán dựa trên mục tiêu đỉnh/cạnh |

## 18. Quy trình nhận diện và giải bài toán

Khi gặp một bài toán về hành trình trên mạng, hãy làm theo:

1. **Xây dựng đồ thị:** xác định đỉnh đại diện cho đối tượng nào và cạnh đại diện cho quan hệ nào.
2. **Xác định mục tiêu:** cần thăm mọi đỉnh hay sử dụng mọi cạnh?
3. **Xác định loại hành trình:** đường đi mở hay chu trình khép kín?
4. **Nếu là Hamilton:** kiểm tra liên thông, bậc tối thiểu, đỉnh khớp và cấu trúc hai phía; xem có thể áp dụng Dirac hoặc Ore không.
5. **Nếu là Euler:** kiểm tra liên thông trên các đỉnh có bậc dương và đếm số đỉnh bậc lẻ.
6. **Chọn thuật toán:** Hierholzer cho Euler; quay lui hoặc quy hoạch động tập con cho Hamilton khi kích thước phù hợp.
7. **Kiểm tra kết quả:** Hamilton phải thăm mọi đỉnh đúng một lần; Euler phải dùng mọi cạnh đúng một lần.
8. **Diễn giải giới hạn:** nêu rõ các giả thiết về đồ thị đơn, hướng cạnh, trọng số hoặc ràng buộc bổ sung.

Trước khi kết luận, hãy tự hỏi:

- Đề bài yêu cầu đi qua mọi đỉnh hay mọi cạnh?
- Có bắt buộc quay về điểm xuất phát không?
- Nếu xét Hamilton, các điều kiện cần có loại trừ được đồ thị không?
- Nếu dùng Dirac hoặc Ore, điều kiện đã được kiểm tra đúng chiều chưa?
- Nếu xét Euler, đồ thị có liên thông trên các đỉnh có cạnh và có đúng số đỉnh bậc lẻ không?
- Hành trình cuối cùng có thỏa đúng ràng buộc của đề bài không?

## 19. Ghi nhớ

- Đường đi Hamilton thăm mọi đỉnh đúng một lần; chu trình Hamilton thăm mọi đỉnh rồi quay về đỉnh đầu.
- Đường đi Euler dùng mọi cạnh đúng một lần; chu trình Euler dùng mọi cạnh đúng một lần và khép kín. Đỉnh có thể lặp trong hành trình Euler.
- Có chu trình Hamilton thì đồ thị liên thông, mọi đỉnh có bậc ít nhất 2 và không có đỉnh khớp.
- Trong đồ thị hai phía, chu trình Hamilton cần hai phía có cùng số đỉnh; đường đi Hamilton cần kích thước hai phía lệch nhau không quá 1.
- Định lý Dirac và Ore là các điều kiện đủ để có chu trình Hamilton, không phải điều kiện cần.
- Đồ thị vô hướng có chu trình Euler khi mọi đỉnh có bậc dương liên thông và mọi bậc chẵn; có đường đi Euler mở khi có đúng hai đỉnh bậc lẻ.
- Tìm chu trình Hamilton là bài toán NP-đầy đủ trên đồ thị tổng quát; tìm đường đi Euler có thuật toán tuyến tính.
- Chọn mô hình Hamilton khi cần thăm đỉnh; chọn mô hình Euler khi cần đi qua cạnh.
