# Cây đệ quy và thứ tự thực hiện ảnh hưởng đến đỉnh sử dụng bộ nhớ

Khi phân tích một thuật toán đệ quy, ta thường đếm số lời gọi hàm hoặc vẽ cây đệ quy để thấy toàn bộ công việc. Nhưng số nút của cây không trực tiếp cho biết chương trình cần bao nhiêu bộ nhớ tại một thời điểm. Điều quyết định bộ nhớ đỉnh là những khung gọi hàm, vùng dữ liệu tạm và công việc đang chờ nào còn tồn tại đồng thời.

Một thuật toán có thể tạo ra rất nhiều lời gọi nhưng thực hiện từng nhánh theo chiều sâu, nhờ đó chỉ giữ một đường đi trong cây đệ quy. Nếu xử lý theo chiều rộng hoặc chạy nhiều nhánh song song, nhiều nút cùng mức có thể còn hoạt động đồng thời và cần thêm bộ nhớ. Vì vậy, thứ tự thực hiện và vòng đời của dữ liệu có thể làm thay đổi đáng kể bộ nhớ đỉnh dù tổng số phép tính không đổi.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích bộ nhớ bổ sung cho phân tích thời gian để đánh giá khả năng mở rộng của thuật toán. Bài này tập trung vào cây đệ quy, ngăn xếp lời gọi, bộ nhớ tạm trên heap, cách thực hiện tuần tự hoặc song song, và cách xác định lượng bộ nhớ còn sống đồng thời tại thời điểm cao nhất.

## 1. Tổng số lời gọi khác với số lời gọi còn hoạt động

Xét một hàm đệ quy chia bài toán thành hai bài toán con có kích thước bằng một nửa:

```text
SOLVE(n)
    if n <= 1
        return
    SOLVE(n / 2)
    SOLVE(n / 2)
```

Nếu `n` là lũy thừa của 2, cây lời gọi có `n` lá và `2n - 1` nút. Vì vậy, tổng số lời gọi là `Θ(n)`. Tuy nhiên, chiều cao của cây chỉ là `Θ(log n)`.

Nếu chương trình thực hiện lời gọi con thứ nhất xong rồi mới thực hiện lời gọi con thứ hai, nó đi theo cây theo kiểu chiều sâu (depth-first). Khi đang xử lý một lá, các lời gọi còn hoạt động chỉ nằm trên một đường từ gốc đến lá. Số khung gọi đồng thời là `Θ(log n)`, không phải `Θ(n)`.

```mermaid
flowchart TD
    A[n] --> B[n/2]
    A --> C[n/2]
    B --> D[n/4]
    B --> E[n/4]
    C --> F[n/4]
    C --> G[n/4]
    D --> H[...]
    E --> I[...]
    F --> J[...]
    G --> K[...]
```

Hình cây biểu diễn tất cả lời gọi có thể xảy ra. Trong thực thi tuần tự theo chiều sâu, chương trình không giữ mọi nút của cây trong ngăn xếp cùng lúc. Nó chỉ giữ các khung trên đường đi hiện tại và tiếp tục sang nhánh còn lại sau khi nhánh trước trả về.

Đây là khác biệt cơ bản giữa:

- **Tổng công việc:** số nút hoặc số lời gọi được thực hiện trong toàn bộ quá trình.
- **Bộ nhớ đang sống đồng thời:** dữ liệu cần tồn tại cùng lúc tại một thời điểm.
- **Bộ nhớ đỉnh (peak memory):** giá trị lớn nhất của tổng bộ nhớ đang sống trong suốt quá trình chạy.

Đếm tổng số nút của cây thường hữu ích cho phân tích thời gian. Để phân tích bộ nhớ, ta cần biết cách cây được duyệt và dữ liệu của mỗi nút được giữ trong bao lâu.

## 2. Ngăn xếp lời gọi và độ sâu đệ quy

Mỗi lần gọi hàm thường tạo một **khung ngăn xếp** (stack frame) chứa thông tin cần thiết để tiếp tục thực thi sau khi lời gọi kết thúc, chẳng hạn:

- Địa chỉ quay về và trạng thái điều khiển.
- Tham số và biến cục bộ được lưu trong khung.
- Các giá trị tạm hoặc thông tin phục vụ quản lý lời gọi.

Khi hàm gọi hàm con, khung của hàm cha thường vẫn còn tồn tại vì chương trình cần quay lại để tiếp tục. Khi lời gọi con trả về, khung tương ứng được thu hồi. Vì vậy, số khung đồng thời thường tỷ lệ với độ sâu tối đa của chuỗi lời gọi đang hoạt động.

Nếu mỗi khung dùng `Θ(1)` bộ nhớ và độ sâu đệ quy là `h(n)`, bộ nhớ ngăn xếp là:

\[
S_{\text{stack}}(n) = \Theta(h(n)).
\]

Ví dụ:

| Thuật toán hoặc cấu trúc | Độ sâu tối đa | Bộ nhớ ngăn xếp nếu mỗi khung `Θ(1)` |
|---|---:|---:|
| Tính giai thừa bằng đệ quy | `Θ(n)` | `Θ(n)` |
| Tìm kiếm nhị phân đệ quy | `Θ(log n)` | `Θ(log n)` |
| Duyệt cây cân bằng có `n` nút theo DFS | `Θ(log n)` | `Θ(log n)` |
| Duyệt cây lệch thành một chuỗi có `n` nút | `Θ(n)` | `Θ(n)` |

Độ sâu phụ thuộc vào hình dạng cây và cách chia bài toán, không chỉ phụ thuộc tổng số nút. Một cây có nhiều nút nhưng cân bằng có thể có đường đi ngắn; cây lệch có ít nhánh nhưng một đường đi rất dài.

## 3. Cùng một cây, DFS và BFS có bộ nhớ khác nhau

Xét việc duyệt một cây nhị phân có `N` nút. Có hai chiến lược phổ biến:

- **DFS (depth-first search):** đi sâu theo một nhánh trước, sau đó quay lui để xử lý nhánh khác.
- **BFS (breadth-first search):** xử lý các nút theo từng mức từ gốc xuống.

DFS có thể được cài đặt bằng đệ quy hoặc bằng một ngăn xếp tường minh. BFS thường dùng một hàng đợi để giữ các nút đã phát hiện nhưng chưa xử lý.

```python
def dfs(node):
    if node is None:
        return
    visit(node)
    dfs(node.left)
    dfs(node.right)


from collections import deque

def bfs(root):
    if root is None:
        return

    queue = deque([root])
    while queue:
        node = queue.popleft()
        visit(node)
        if node.left is not None:
            queue.append(node.left)
        if node.right is not None:
            queue.append(node.right)
```

Với cây nhị phân cân bằng có chiều cao `h`:

- DFS giữ một đường đi từ gốc đến nút hiện tại, nên ngăn xếp có `O(h)` khung.
- BFS giữ một phần lớn các nút của một mức trong hàng đợi. Số nút tối đa ở một mức có thể là `Θ(2^h)`.

Với cây nhị phân đầy đủ, `N = Θ(2^h)`. Do đó, DFS dùng `O(log N)` bộ nhớ ngăn xếp, trong khi hàng đợi BFS có thể dùng `O(N)` bộ nhớ ở mức rộng nhất.

| Cách duyệt | Cấu trúc phụ trợ | Bộ nhớ phụ trợ điển hình |
|---|---|---|
| DFS đệ quy | Ngăn xếp lời gọi | `O(h)` |
| DFS lặp | Ngăn xếp tường minh | `O(h)` trong cách duyệt cây nhị phân thông thường |
| BFS | Hàng đợi | `O(w)`, với `w` là chiều rộng cực đại của cây |

Nếu cây lệch, `h = Θ(N)` và chiều rộng có thể chỉ là 1, nên DFS có thể cần `Θ(N)` khung trong khi BFS chỉ giữ rất ít nút. Vì vậy, kết luận phải dựa trên hình dạng cây hoặc các giới hạn về chiều cao và chiều rộng, không chỉ dựa trên tên DFS/BFS.

## 4. Thứ tự gọi các nhánh con trong thuật toán chia để trị

Xét một thủ tục xử lý hai bài toán con kích thước `n/2`. Giả sử mỗi lời gọi đang hoạt động dùng một lượng bộ nhớ cục bộ `s(n)` và các nhánh được chạy lần lượt:

```text
DIVIDE(n)
    if n <= 1
        return
    DIVIDE(n / 2)     // nhánh trái hoàn tất trước
    DIVIDE(n / 2)     // sau đó mới chạy nhánh phải
```

Trong lúc chạy nhánh trái, khung của lời gọi cha vẫn còn. Sau khi nhánh trái trả về, các khung của nhánh đó được giải phóng trước khi nhánh phải bắt đầu. Do đó, nếu kết quả nhánh trái không cần được giữ lại để dùng trong khi chạy nhánh phải, bộ nhớ đỉnh thỏa truy hồi:

\[
S_{\text{seq}}(n) = S_{\text{seq}}(n/2) + s(n).
\]

Nếu `s(n) = Θ(1)`, ta có `S_seq(n) = Θ(log n)`. Nếu mỗi khung giữ một vùng tạm có kích thước `Θ(n)`, ta có:

\[
S_{\text{seq}}(n) = S_{\text{seq}}(n/2) + Θ(n)
                 = Θ(n).
\]

Vì lượng bộ nhớ trên đường đi hiện tại là:

\[
n + \frac n2 + \frac n4 + \cdots < 2n.
\]

Ngược lại, nếu hai nhánh chạy đồng thời và mỗi nhánh cần giữ bộ nhớ riêng, tổng bộ nhớ của chúng có thể cùng tồn tại. Với `s(n)=Θ(1)` và hai nhánh có kích thước `n/2`, ta có mô hình:

\[
S_{\text{par}}(n) = 2S_{\text{par}}(n/2) + Θ(1)
                 = Θ(n).
\]

So với thực thi tuần tự cần `Θ(log n)` ngăn xếp trong giả định khung hằng số, thực thi song song có thể cần `Θ(n)` bộ nhớ cho các lời gọi đang hoạt động hoặc tác vụ được lập lịch. Đây là chi phí đổi lấy khả năng thực hiện nhiều nhánh cùng lúc.

Các truy hồi trên dựa vào giả định cụ thể về dữ liệu còn sống. Nếu lời gọi cha giữ kết quả của nhánh trái trong lúc chạy nhánh phải, hoặc các nhánh chia sẻ một bộ đệm, phải cộng phần bộ nhớ đó vào mô hình. Không thể chỉ nhìn vào số nhánh để kết luận bộ nhớ.

## 5. Vòng đời biến cục bộ và vùng nhớ trên heap

Ngăn xếp không phải nguồn bộ nhớ duy nhất. Một hàm có thể cấp phát mảng, đối tượng hoặc nút cây trên heap. Bộ nhớ này chỉ được giải phóng khi không còn được tham chiếu (đối với ngôn ngữ có thu gom rác) hoặc khi chương trình chủ động giải phóng (đối với cách quản lý bộ nhớ thủ công).

Hãy xét hai kiểu cài đặt trừu tượng:

```text
PROCESS(n)
    buffer = allocate(n)
    PROCESS(n / 2)
    release(buffer)
```

Ở đây, `buffer` của lời gọi cha còn sống trong suốt thời gian lời gọi con chạy. Nếu mỗi mức cấp phát `Θ(n)` byte theo kích thước bài toán tại mức đó, tổng bộ nhớ trên đường đệ quy là:

\[
n + \frac n2 + \frac n4 + \cdots = Θ(n).
\]

Trong khi đó, nếu bộ đệm được cấp phát một lần ở bên ngoài và tái sử dụng cho các lời gọi con, lượng bộ nhớ tạm có thể giảm đáng kể. Cách tổ chức dữ liệu và thời điểm giải phóng có thể quan trọng ngang với số lượng lời gọi.

Một số yếu tố cần theo dõi:

- **Biến cục bộ theo giá trị:** nếu kích thước cố định, thường góp `Θ(1)` cho mỗi khung.
- **Mảng hoặc đối tượng được cấp phát động:** đóng góp theo kích thước thật và thời gian chúng còn được tham chiếu.
- **Kết quả bài toán con:** nếu cha giữ kết quả của nhiều nhánh cùng lúc, các kết quả có thể cộng dồn.
- **Bộ đệm dùng chung:** có thể giảm cấp phát trùng lặp, nhưng cần quản lý truy cập khi chạy song song.
- **Đầu ra được tích lũy:** nếu lưu toàn bộ kết quả, bộ nhớ đầu ra có thể chi phối đỉnh dù bộ nhớ phụ trợ của thuật toán nhỏ.

## 6. Ví dụ: đỉnh bộ nhớ khi duyệt cây

Giả sử cây nhị phân đầy đủ có `N` nút và chiều cao `h = Θ(log N)`. Không tính bộ nhớ của bản thân cây và không tính mảng kết quả được ghi ra ngoài.

**Cách 1 — DFS đệ quy:** mỗi lời gọi giữ một số biến và tham chiếu con có kích thước hằng số. Đỉnh ngăn xếp xuất hiện khi đi đến một lá, với khoảng `h` khung đang hoạt động:

\[
S_{DFS} = Θ(h) = Θ(\log N).
\]

**Cách 2 — BFS:** hàng đợi giữ các nút của mức hiện tại và các nút đã được đưa vào nhưng chưa lấy ra. Ở mức gần đáy, số nút có thể là một hằng số nhân với `N`:

\[
S_{BFS} = Θ(N).
\]

**Cách 3 — DFS song song theo từng nhánh:** nếu chương trình tạo tác vụ cho cả hai nhánh và để nhiều tác vụ cùng hoạt động, số khung hoặc mục công việc đang chờ có thể tăng theo số nút của cây. Mức sử dụng cụ thể phụ thuộc số worker, hàng đợi tác vụ và chính sách lập lịch. Nếu chỉ có `p` worker và mỗi worker xử lý một đường đi sâu, phần ngăn xếp đang chạy có thể gần `O(p h)`, nhưng hàng đợi tác vụ vẫn có thể cần thêm bộ nhớ.

| Chiến lược | Bộ nhớ phụ trợ điển hình | Yếu tố quyết định đỉnh |
|---|---:|---|
| DFS tuần tự | `Θ(log N)` | Chiều cao cây và số biến mỗi khung |
| BFS | `Θ(N)` trong cây đầy đủ | Chiều rộng của mức lớn nhất |
| DFS song song | Phụ thuộc `p` và bộ lập lịch; có thể `Θ(N)` | Số nhánh hoạt động và tác vụ chờ |

Ba cách có thể xử lý cùng tập nút, nhưng đỉnh bộ nhớ khác nhau vì tập dữ liệu còn sống đồng thời khác nhau.

## 7. Cách xác định bộ nhớ đỉnh một cách có hệ thống

Khi phân tích một thuật toán đệ quy, hãy mô tả bộ nhớ tại một thời điểm `t` bằng tổng các vùng còn sống:

\[
M(t) = M_{\text{stack}}(t) + M_{\text{heap}}(t)
      + M_{\text{pending}}(t) + M_{\text{output}}(t).
\]

Đỉnh bộ nhớ là:

\[
M_{\text{peak}} = \max_t M(t).
\]

Trong đó:

- `M_stack`: bộ nhớ của các khung lời gọi đang hoạt động.
- `M_heap`: các mảng, đối tượng và vùng cấp phát động còn được giữ.
- `M_pending`: hàng đợi, ngăn xếp tường minh hoặc các tác vụ đang chờ.
- `M_output`: kết quả đã tạo nhưng chưa được ghi hoặc giải phóng.

Tùy mục tiêu, ta có thể báo cáo bộ nhớ phụ trợ mà không tính dữ liệu đầu vào và đầu ra. Nhưng quy ước phải nhất quán. Khi đo trên máy thật, bộ nhớ của bộ cấp phát, runtime, cache hoặc bộ đệm I/O cũng có thể xuất hiện trong số liệu; cần xác định rõ công cụ đo đang tính những gì.

Một quy trình phân tích:

1. Vẽ cây lời gọi hoặc mô tả đồ thị phụ thuộc giữa các tác vụ.
2. Xác định thứ tự thực hiện: DFS, BFS, tuần tự, song song hay kết hợp.
3. Tại mỗi lời gọi, liệt kê khung ngăn xếp và các vùng heap được tạo.
4. Xác định thời điểm mỗi vùng được giải phóng hoặc hết được tham chiếu.
5. Tìm tập các vùng còn sống đồng thời lớn nhất.
6. Viết truy hồi bộ nhớ theo đúng lịch thực thi, rồi giải truy hồi hoặc tính tổng trên đường đi/mức rộng nhất.
7. Ghi rõ có tính đầu vào, đầu ra, runtime và hàng đợi tác vụ hay không.

## 8. Những nhầm lẫn thường gặp

**Lấy tổng số nút cây đệ quy làm bộ nhớ ngăn xếp.** Tổng số nút thường liên quan đến thời gian. Với thực thi DFS tuần tự, ngăn xếp chỉ giữ đường đi hiện tại.

**Cho rằng DFS luôn dùng `O(log N)` bộ nhớ.** Điều đó chỉ đúng khi chiều cao cây là `O(log N)` và mỗi khung dùng bộ nhớ hằng số. Với cây lệch, chiều cao có thể là `Θ(N)`.

**Cho rằng BFS luôn tốn `O(N)`.** `O(N)` là cận trên chung vì hàng đợi không thể chứa nhiều hơn số nút; với cây hẹp hoặc lệch, chiều rộng cực đại có thể nhỏ hơn nhiều. Mô tả chính xác hơn là `O(w)`.

**Chỉ đếm stack frame mà bỏ qua heap.** Một khung có thể giữ tham chiếu đến mảng lớn hoặc kết quả của nhánh con. Dữ liệu heap còn sống có thể chi phối bộ nhớ đỉnh.

**Giả sử bộ nhớ được giải phóng ngay khi một lời gọi trả về.** Bộ nhớ heap chỉ được thu hồi khi không còn tham chiếu hoặc khi được giải phóng rõ ràng. Nếu cha giữ kết quả con, vùng dữ liệu có thể tồn tại lâu hơn lời gọi tạo ra nó.

**Đồng nhất số tác vụ song song với số bộ xử lý.** Bộ lập lịch có thể lưu nhiều tác vụ đang chờ hơn số worker. Bộ nhớ của hàng đợi công việc cũng cần được tính.

**Bỏ qua đầu ra.** Nếu thuật toán giữ tất cả kết quả trong bộ nhớ, phần đầu ra có thể lớn hơn bộ nhớ phụ trợ của quá trình tính toán. Cần nêu rõ quy ước đo.

## 9. Liên hệ với thời gian và thiết kế thuật toán

Thực hiện song song nhiều nhánh có thể giảm thời gian hoàn thành nếu có đủ tài nguyên, nhưng thường làm tăng số trạng thái và dữ liệu phải giữ cùng lúc. Thực hiện tuần tự theo chiều sâu có thể giảm bộ nhớ đỉnh, nhưng kéo dài thời gian vì các nhánh không chạy đồng thời. Đây là một đánh đổi giữa thời gian, bộ nhớ và mức độ song song.

Khi thiết kế thuật toán, có thể giảm đỉnh bộ nhớ bằng cách:

- Xử lý tuần tự các nhánh nếu không cần song song hóa.
- Giải phóng hoặc bỏ tham chiếu đến dữ liệu tạm ngay khi không còn cần.
- Tái sử dụng bộ đệm thay vì cấp phát mảng mới ở mỗi lời gọi.
- Dùng DFS thay cho BFS khi thứ tự kết quả cho phép và chiều rộng có thể rất lớn.
- Giới hạn số tác vụ đồng thời hoặc dùng hàng đợi có giới hạn.
- Ghi kết quả theo luồng thay vì giữ toàn bộ đầu ra trong RAM.

Mỗi thay đổi cần giữ nguyên tính đúng đắn và yêu cầu thứ tự xử lý của bài toán. Chẳng hạn, đổi BFS thành DFS có thể thay đổi thứ tự thăm nút; nếu đầu ra yêu cầu thứ tự theo mức, không thể thay thế trực tiếp mà không điều chỉnh cách tổ chức.

## 10. Quy trình thực hành

Với một thuật toán có cây đệ quy, hãy bắt đầu bằng việc phân biệt số lời gọi tổng cộng và độ sâu lớn nhất. Sau đó chọn đúng lịch thực thi, xác định khung nào còn sống khi lời gọi con chạy và các vùng heap nào được giữ lại. Nếu các nhánh chạy song song, tính thêm những nhánh và tác vụ cùng tồn tại; nếu dùng BFS, xem xét chiều rộng lớn nhất của hàng đợi.

Cuối cùng, lập biểu thức cho bộ nhớ tại một thời điểm và tìm giá trị cực đại trong toàn bộ quá trình. Khi cần kiểm chứng, đo bộ nhớ đỉnh trên các đầu vào đại diện, bao gồm cả trường hợp cây cân bằng, cây lệch, đầu vào rộng và đầu vào sâu. Kết quả đo nên được đối chiếu với mô hình để phát hiện vùng cấp phát hoặc thời gian sống của dữ liệu mà phân tích ban đầu chưa tính đến.

Đếm bộ nhớ đỉnh theo dữ liệu còn sống đồng thời giúp giải thích vì sao hai cách duyệt cùng một cây hoặc hai lịch thực hiện cùng một cây đệ quy có thể cần lượng RAM rất khác nhau. Đây là cơ sở để chọn thứ tự thực hiện và chiến lược cấp phát phù hợp với giới hạn bộ nhớ của hệ thống.
