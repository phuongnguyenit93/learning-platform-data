# Tính khả thi thực tế và ý nghĩa nhập môn của P, NP, NP-complete, NP-hard

## 1. Từ “có lời giải” đến “có thể giải trong thời gian cho phép”

Một hệ thống học tập cần xử lý các yêu cầu rất khác nhau:

- Tìm đường kết nối giữa hai máy chủ trong mạng.
- Sắp xếp một triệu kết quả bài kiểm tra.
- Phân công giảng viên vào phòng và ca học sao cho không trùng lịch.
- Chọn một tập máy chủ tối thiểu vẫn đáp ứng mọi nhu cầu lưu trữ.
- Tạo đề thi từ hàng nghìn câu hỏi với hàng chục ràng buộc về chủ đề, độ khó và thứ tự.

Nhiều bài toán trong số này đều có **thuật toán chính xác, luôn kết thúc** khi đầu vào hữu hạn. Nhưng chi phí thực thi có thể chênh lệch khổng lồ. Có bài xử lý hàng triệu đối tượng trong thời gian hợp lý, còn có bài với vài chục lựa chọn đã khiến thuật toán vét cạn phải thử quá nhiều trường hợp.

Trong khoa học máy tính, **phân tích chi phí** không chỉ hỏi “đoạn code này chạy bao nhiêu giây trên máy tôi?” mà còn hỏi:

> Khi kích thước đầu vào tăng, lượng thời gian, bộ nhớ và các tài nguyên cần thiết tăng như thế nào? Những bài toán nào có thuật toán được coi là hiệu quả trong lý thuyết, và những bài toán nào có cấu trúc khó mà ta cần nhận diện trước khi triển khai?

Bốn khái niệm **P, NP, NP-complete và NP-hard** cung cấp ngôn ngữ căn bản để trả lời phần thứ hai. Tuy nhiên, chúng **không phải** bốn nhãn hiệu năng tuyệt đối cho từng chương trình. Chúng mô tả những quan hệ toán học giữa **các bài toán** theo một mô hình tính toán và cách đo kích thước đầu vào.

### 1.1. Hai câu hỏi phải tách riêng

1. **Có tồn tại một thuật toán quyết định đúng và luôn kết thúc không?** Đây là câu hỏi về *tính quyết định được*.
2. **Nếu có thuật toán, chi phí của nó tăng ra sao và có giải được trên dữ liệu thực tế không?** Đây là câu hỏi về *độ phức tạp và tính khả thi*.

Ví dụ, với một đồ thị hữu hạn có trọng số, bài toán tìm chu trình du lịch ngắn nhất có thể được giải bằng cách liệt kê tất cả những chu trình hợp lệ rồi chọn chu trình tốt nhất. Thuật toán ấy **chắc chắn kết thúc** với một đầu vào hữu hạn thích hợp, nhưng số phương án có thể tăng theo giai thừa.

Ngược lại, bài toán dừng tổng quát của chương trình tùy ý không có bộ quyết định luôn đúng và luôn dừng trên mọi đầu vào trong mô hình máy Turing. Không nên gọi SAT hay TSP là “không thể giải tổng quát” chỉ vì hiện chưa có thuật toán đa thức cho chúng; đây là **hai loại giới hạn khác nhau**.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải đúng kích thước đầu vào, thời gian đa thức, thời gian hàm mũ và chi phí bộ nhớ.
2. Phân biệt phiên bản **quyết định**, **tìm kiếm** và **tối ưu** của cùng một họ bài toán.
3. Hiểu P là gì, NP là gì và tại sao `P⊆NP`.
4. Hiểu định nghĩa NP-hard, NP-complete, ý nghĩa và **chiều của phép quy giảm**.
5. Nhận ra điều đã biết, điều **chưa được chứng minh** trong câu hỏi `P=?NP`.
6. Lựa chọn kỹ thuật thực tế: thuật toán chính xác, quy hoạch động, khai thác cấu trúc, xấp xỉ, heuristic, tham số hóa và dùng bộ giải.
7. Đánh giá tính khả thi trên CPU, RAM, đĩa, mạng và hệ thống thực thay vì dùng một nhãn độ phức tạp để kết luận vội vàng.

## 2. Phát biểu bài toán đúng trước khi phân lớp độ phức tạp

Các lớp P, NP, NP-complete được định nghĩa chuẩn cho **bài toán quyết định (decision problem)**: với mỗi đầu vào hợp lệ, chương trình phải trả lời **Có** hoặc **Không**.

Một câu hỏi thực tế thường có nhiều phiên bản:

| Dạng bài toán | Ví dụ với lịch học | Kết quả |
| --- | --- | --- |
| **Quyết định** | Có cách xếp tất cả các lớp mà không trùng phòng/giảng viên không? | Có / Không |
| **Tìm kiếm** | Nếu có, hãy đưa ra một cách xếp hợp lệ | Một lịch cụ thể hoặc kết luận không có |
| **Tối ưu** | Hãy tìm lịch có tổng chi phí đổi phòng thấp nhất | Lịch tốt nhất và giá trị chi phí |
| **Đếm** | Có bao nhiêu lịch hợp lệ? | Một số nguyên không âm |

Chúng liên hệ với nhau nhưng **không tự động cùng một định nghĩa lớp độ phức tạp**. Chẳng hạn P, NP được định nghĩa qua bài toán quyết định; bài toán đếm có các lớp như `#P` và không nên gắn nhãn NP chỉ vì kết quả cần tìm là một con số.

### 2.1. Ví dụ chuyển tối ưu thành quyết định

Bài toán **người du lịch (Traveling Salesperson Problem, TSP)** phiên bản tối ưu:

> Cho các thành phố và chi phí di chuyển giữa các cặp, hãy tìm chu trình ghé mỗi thành phố đúng một lần, quay về nơi xuất phát, có tổng chi phí nhỏ nhất.

Phiên bản quyết định:

> Có tồn tại chu trình như vậy với tổng chi phí **không vượt ngưỡng B** không?

Phiên bản quyết định trả Có/Không và là đối tượng thích hợp để phát biểu tính NP-complete trong những cách mã hóa chuẩn. Phiên bản **tối ưu** thường được gọi là **NP-hard**, vì tìm được giá trị tối ưu cũng giúp trả lời những câu hỏi ngưỡng.

### 2.2. Đầu vào phải được mã hóa hữu hạn và rõ ràng

Trong mô hình chuẩn, dữ liệu được biểu diễn thành **chuỗi bit hữu hạn**. Nếu `x` là mã hóa một đầu vào, ký hiệu:

\[
n=|x|
\]

thường chỉ **số bit của mã đầu vào**.

Ví dụ, số nguyên dương `N` viết bằng hệ nhị phân cần:

\[
\lfloor\log_2 N\rfloor+1
\]

bit. Số `N=2^{100}` có cách biểu diễn nhị phân chỉ 101 bit, nhưng một thuật toán thực hiện `N` bước sẽ phải thực hiện lượng công việc cực lớn.

Nếu nói một thuật toán chạy `O(N)` mà `N` là **giá trị số được nhập**, không được mặc nhiên kết luận nó chạy **đa thức theo độ dài bit của đầu vào**. Đặc biệt, đây là mấu chốt của khái niệm *giả đa thức (pseudo-polynomial)*.

### 2.3. Điều kiện của bài toán có thể thay đổi độ khó

Một bài toán lập lịch có thể đơn giản nếu chỉ cần tối đa số khoảng không chồng lấn, nhưng khó hơn khi thêm trọng số hoặc ràng buộc giảng viên, tài nguyên và thứ tự trước–sau.

Tương tự:

- **2-SAT** giải được trong thời gian đa thức.
- **3-SAT** tổng quát là NP-complete.
- Đường đi ngắn nhất trên đồ thị với trọng số phù hợp có thuật toán hiệu quả.
- Chu trình Hamilton (đi qua mỗi đỉnh đúng một lần) ở phiên bản quyết định là NP-complete.

Vì vậy phải xét **đúng phạm vi đầu vào, điều kiện và đầu ra** trước khi gán nhãn.

## 3. Đo chi phí thuật toán theo kích thước đầu vào

Cho thuật toán `A` và kích thước đầu vào `n`, ta có thể quan tâm:

- `T_A(n)`: số bước tính toán trong mô hình, thường là trường hợp xấu nhất với các đầu vào kích thước `n`.
- `S_A(n)`: số ô nhớ hoặc số bit bộ nhớ phụ cần dùng.
- Chi phí thực tế như thao tác đọc/ghi đĩa, byte qua mạng, truy cập bộ nhớ, cấp phát, tiêu thụ năng lượng và độ trễ.

**Big-O** dùng để mô tả cận trên tiệm cận:

\[
T(n)=O(f(n))
\]

nếu tồn tại các hằng số `c>0` và `n_0` sao cho `T(n)≤cf(n)` với mọi `n≥n_0`.

Tương tự:

- `Ω(f(n))` diễn đạt cận dưới tiệm cận.
- `Θ(f(n))` diễn đạt cả cận trên và cận dưới cùng bậc.

Cần phân biệt **cận trên của một thuật toán** với **cận dưới của mọi thuật toán có thể giải bài toán**. Phát hiện một cách giải `O(2^n)` chỉ chứng minh ta có **một thuật toán dừng trong thời gian kiểu hàm mũ**; nó không chứng minh không thể có cách giải nhanh hơn.

### 3.1. Những mức tăng trưởng thường gặp

| Bậc thời gian minh họa | Mô tả | Ví dụ |
| --- | --- | --- |
| `O(1)` | Hằng số theo `n` trong mô hình thích hợp | Đọc ô mảng theo chỉ số |
| `O(\log n)` | Tăng chậm khi dữ liệu lớn hơn | Tìm kiếm nhị phân trên mảng đã sắp xếp |
| `O(n)` | Tăng tuyến tính | Duyệt mọi phần tử một lần |
| `O(n\log n)` | Gần tuyến tính | Mergesort, heapsort |
| `O(n^2)` | Tăng bậc hai | So sánh mọi cặp trong tập |
| `O(n^3)` | Tăng bậc ba | Floyd–Warshall cho đường đi ngắn nhất trong mô hình chuẩn |
| `O(2^n)` | Tăng hàm mũ | Thử mọi tập con |
| `O(n!)` | Tăng giai thừa | Thử mọi thứ tự của `n` phần tử |

Các thuật toán còn có thể mang độ phức tạp `O(n^{100})`, `O(1.01^n)`, `O(n\sqrt n)` hoặc phụ thuộc nhiều tham số. **Đa thức không đồng nghĩa lúc nào cũng nhanh**, và **hàm mũ không đồng nghĩa mọi giá trị n đều không xử lý được**.

### 3.2. Các số minh họa bùng nổ


| Kích thước `n` | `n^2` | `2^n` |
| ---: | ---: | ---: |
| 10 | 100 | 1.024 |
| 20 | 400 | 1.048.576 |
| 30 | 900 | 1.073.741.824 |
| 40 | 1.600 | 1.099.511.627.776 |
| 50 | 2.500 | 1.125.899.906.842.624 |
| 60 | 3.600 | 1.152.921.504.606.846.976 |

Giả sử **mỗi trường hợp** được kiểm tra với một thao tác lý tưởng và phần cứng kiểm tra `10^8` trường hợp mỗi giây, duyệt `2^{60}` trường hợp vẫn cần khoảng **365 năm**. Đây chỉ là phép ước lượng theo tốc độ cố định, **không phải benchmark phần mềm thật**.

Thực tế, chi phí tạo cấu hình, kiểm tra ràng buộc, truy cập bộ nhớ và lưu kết quả còn làm thời gian tăng. Chỉ cần `n` tăng thêm 1, số tập con `2^n` **nhân đôi**.

### 3.3. Chi phí bộ nhớ cũng có thể là nút thắt

Một thuật toán dùng `O(n^2)` bộ nhớ để lưu ma trận các cặp của `n` đối tượng:

\[
n=100\,000\Rightarrow n^2=10^{10}\text{ ô}.
\]

Nếu mỗi ô cần 8 byte, riêng dữ liệu thô đã khoảng **80 GB** (theo đơn vị thập phân), chưa tính overhead và các bản sao. Một thuật toán chạy trong thời gian đa thức vẫn có thể không khả thi vì RAM.

Vì vậy phải phân tích **cả thời gian, bộ nhớ và cấu trúc dữ liệu** chứ không chỉ một nhãn P hay NP.

## 4. “Thời gian đa thức” trong lý thuyết không giống “vài giây” trên máy thật

Một thuật toán được gọi là **thời gian đa thức** khi có một hằng số `k≥0` và các hằng số khác sao cho thời gian chạy bị chặn bởi `O(n^k)` theo **độ dài mã đầu vào**.

Khái niệm này được dùng như tiêu chuẩn lý thuyết cho *tính giải được hiệu quả* bởi nó:

- Có tính ổn định tương đối khi chuyển giữa các mô hình tính toán hợp lý.
- Thường ghép được nhiều bước đa thức thành một quy trình đa thức.
- Phân biệt rõ với việc duyệt số tổ hợp tăng theo `2^n` hoặc `n!`.

Nhưng từ định nghĩa không thể suy ra “mọi thuật toán đa thức đều chạy nhanh”:

\[
T(n)=n^{40}
\]

vẫn đa thức nhưng vô cùng lớn ngay khi `n` tăng vừa phải. Một thuật toán `O(1.001^n)` có thể tốt hơn `O(n^{40})` cho nhiều kích thước đầu vào ứng dụng mặc dù giới hạn tiệm cận về lâu dài khác nhau.

### 4.1. Không được bỏ hằng số khi đánh giá thực tế

Một thuật toán có thời gian:

\[
T_1(n)=1000n
\]

và thuật toán khác:

\[
T_2(n)=n^2
\]

có thể đổi vị trí nhanh/chậm tùy `n`. Khi `n=100`, `T_1=100\,000` còn `T_2=10\,000`. Khi `n=10\,000`, `T_1=10^7` còn `T_2=10^8`.

Big-O giúp mô tả **xu thế dài hạn**, nhưng chọn thuật toán triển khai còn đòi hỏi:

- Biết kích thước và phân bố đầu vào thực tế.
- Ước lượng hằng số, chi phí thao tác, cache, I/O và cấp phát.
- Đo thử trên máy và dữ liệu đại diện.
- Xem xét bộ nhớ, độ trễ, giới hạn ngân sách và tải đồng thời.

### 4.2. “Đa thức” phải tính cả phép toán trên số lớn

Một thuật toán dùng `O(n)` phép cộng trên các số nguyên có hàng triệu bit không nhất thiết chạy `O(n)` đơn vị thời gian máy thật. Chi phí số học phụ thuộc số bit của toán hạng. Trong mô hình phức tạp chuẩn, cần tính đến chi phí xử lý mã nhị phân, đặc biệt khi các giá trị số tăng mạnh trong quá trình tính.

Tương tự, một phép kiểm tra so sánh chuỗi có thể mất thời gian theo **độ dài chuỗi**, không luôn là `O(1)`.

## 5. P: những bài toán quyết định giải được trong thời gian đa thức

**P** là tập các bài toán quyết định có **thuật toán xác định**, luôn kết thúc với đáp án đúng và chạy trong **thời gian đa thức** theo độ dài đầu vào trên mô hình máy Turing xác định.

Nói ngắn gọn:

> `P` mô tả những bài toán Có/Không có thể được giải tổng quát bởi một thuật toán thời gian đa thức.

### 5.1. Ví dụ kiểm tra đường đi trong đồ thị

Cho đồ thị hữu hạn `G=(V,E)` và hai đỉnh `s,t`:

> Có đường đi từ `s` đến `t` hay không?

Ta có thể duyệt đồ thị bằng **BFS** hoặc **DFS**. Với biểu diễn danh sách kề, thuật toán duyệt mỗi đỉnh/cạnh một số lần hữu hạn, thời gian `O(V+E)`, bộ nhớ `O(V)` cho dấu đã thăm và cấu trúc duyệt, không tính bộ nhớ lưu đồ thị.

~~~python
from collections import deque

def co_duong_di(adj: list[list[int]], s: int, t: int) -> bool:
    n = len(adj)
    if not (0 <= s < n and 0 <= t < n):
        raise ValueError("Dinh khong hop le")

    seen = [False] * n
    seen[s] = True
    queue = deque([s])

    while queue:
        u = queue.popleft()
        if u == t:
            return True

        for v in adj[u]:
            if not (0 <= v < n):
                raise ValueError("Canh co dinh ngoai mien")
            if not seen[v]:
                seen[v] = True
                queue.append(v)

    return False


print(co_duong_di([[1], [2], [], []], 0, 2))  # True
print(co_duong_di([[1], [2], [], []], 0, 3))  # False
~~~

Hàm luôn trả Có hoặc Không cho đồ thị hữu hạn hợp lệ; đây là một bài toán thuộc P.

### 5.2. Một số bài toán thuộc P khác

- **Kiểm tra tính liên thông** của đồ thị hữu hạn.
- **Tìm cây khung nhỏ nhất** hoặc phiên bản quyết định “có cây khung với tổng trọng số ≤ `B` không?” trên đồ thị có trọng số hữu hạn theo mã hóa chuẩn.
- **Kiểm tra một đồ thị có hướng có chu trình không**.
- **2-SAT** trên công thức CNF mỗi mệnh đề có tối đa hai literal.
- **Kiểm tra số nguyên có phải số nguyên tố** theo thuật toán đa thức đã biết.

Chúng khác nhau về cài đặt và độ phức tạp chi tiết, nhưng cùng có thuật toán thời gian đa thức.

### 5.3. Tại sao P chỉ có bài toán quyết định trong định nghĩa?

Một bài toán tìm kiếm hay tối ưu có thể có thuật toán đa thức, nhưng để áp dụng ngôn ngữ chuẩn `P`, ta thường xét **phiên bản quyết định** tương ứng.

Ví dụ “tìm MST” là một nhiệm vụ tối ưu; câu “có MST với tổng trọng số không vượt B không?” là nhiệm vụ quyết định. Việc tìm MST có thuật toán đa thức cũng dẫn đến bộ quyết định đa thức cho câu hỏi ngưỡng.

Trong lĩnh vực lý thuyết có các lớp dành cho **hàm**, **tìm kiếm** và **đếm**; không nên tự gán nhãn P cho mọi kiểu đầu ra mà không nói rõ quy ước.

## 6. NP: những trường hợp Có có thể được xác minh nhanh

**NP** là tập các bài toán quyết định có thể **xác minh một chứng nhận cho đáp án Có trong thời gian đa thức**.

Có thể phát biểu bằng hai điều kiện:

1. Với mỗi đầu vào `x` có đáp án **Có**, tồn tại một **chứng nhận** `y` có độ dài bị chặn bởi một đa thức theo `|x|`.
2. Có thuật toán xác định `V(x,y)` chạy thời gian đa thức theo kích thước phù hợp, chấp nhận **khi và chỉ khi** chứng nhận `y` thực sự chứng tỏ đầu vào `x` có đáp án Có.

Một định nghĩa tương đương là giải được trong thời gian đa thức bởi **máy Turing không xác định (nondeterministic Turing machine)**. Cách diễn đạt bằng chứng nhận thường gần với thực hành hơn.

### 6.1. Ví dụ kiểm tra một lịch phân công

Đầu vào gồm ca làm, nhân sự, ràng buộc ca, số lượng nhân viên cần có, giới hạn thời gian. Câu hỏi:

> Có một lịch phân công thỏa mọi ràng buộc không?

Một **chứng nhận** là bảng phân công cụ thể. Ta kiểm tra:

- Mỗi ca đủ người.
- Không người nào được phân vào hai ca chồng lấn.
- Giờ làm mỗi người không vượt ngưỡng.
- Những nhân sự được phân đúng kỹ năng.
- Những điều kiện bổ sung đều hợp lệ.

Nếu bảng phân công có kích thước đa thức và những kiểm tra này chạy trong thời gian đa thức theo dữ liệu, phiên bản quyết định **thuộc NP**. Nhưng việc **tìm ra** bảng phân công thỏa các điều kiện có thể rất khó.

### 6.2. Ví dụ chu trình Hamilton

Cho đồ thị vô hướng hữu hạn. Câu hỏi:

> Có chu trình đi qua mỗi đỉnh đúng một lần rồi trở về đỉnh xuất phát không?

Một chứng nhận là danh sách thứ tự các đỉnh trong chu trình. Để xác minh, kiểm tra:

1. Danh sách chứa mỗi đỉnh đúng một lần.
2. Mỗi cặp liên tiếp nối nhau bằng cạnh.
3. Đỉnh cuối nối về đỉnh đầu.

Có thể kiểm tra trong thời gian đa thức. Việc xác minh một chu trình ứng viên **khác** với bài toán phải tự tìm một chu trình đúng.

### 6.3. Không phải mọi “kiểm tra nhanh” đều đủ để nói NP

Định nghĩa đòi:

- Đầu vào là một **bài toán quyết định**.
- Độ dài chứng nhận **không vượt đa thức** theo độ dài đầu vào.
- **Thuật toán xác minh** là đa thức trong mô hình được nêu.
- Nếu đầu vào là Không, **không có chứng nhận nào** có thể khiến bộ xác minh chấp nhận.

Một lời chứng “có thể kiểm tra nhanh bằng người” nhưng không xác định được chi phí và kích thước mã hóa chưa đủ cho kết luận toán học.

### 6.4. NP không có nghĩa “không đa thức”

Tên `NP` là viết tắt của **Nondeterministic Polynomial time**, **không phải** “Non-Polynomial”.

Mọi bài toán trong P đều thuộc NP: nếu đã có thuật toán đa thức tự quyết định Có/Không thì bộ xác minh có thể chạy thuật toán ấy, thậm chí **không cần chứng nhận đặc biệt**.

\[
P\subseteq NP.
\]

Đây là quan hệ **đã chứng minh**, không phải giả thuyết.

## 7. Câu hỏi P và NP: phần nào đã biết, phần nào chưa biết?

Câu hỏi nổi tiếng:

\[
P\stackrel{?}{=}NP.
\]

Nói bằng lời:

> Nếu một đáp án Có có thể được kiểm chứng nhanh, liệu có luôn tồn tại cách **tìm hoặc quyết định** sự tồn tại của đáp án ấy nhanh trong trường hợp tổng quát không?

Trong ngữ cảnh chuẩn, “nhanh” là **thời gian đa thức** theo độ dài mã đầu vào.

Tính đến phạm vi lý thuyết phổ biến hiện nay, **chưa có chứng minh được chấp nhận rằng `P=NP` hay `P≠NP`**. Do đó không thể khẳng định:

- “Mọi bài toán NP đều chắc chắn không giải được trong đa thức.”
- “SAT chắc chắn cần thời gian hàm mũ đối với mọi thuật toán.”
- “Tất cả bài toán khó hiện nay đều không thể cải thiện về lý thuyết.”

Những câu trên mạnh hơn kiến thức đã chứng minh.

### 7.1. Nếu P = NP thì điều gì xảy ra?

Nếu `P=NP`, mọi bài toán trong NP, bao gồm các bài toán NP-complete, đều có thuật toán quyết định thời gian đa thức. Đây là phát biểu **tồn tại thuật toán**, không hứa rằng thuật toán ấy có bậc nhỏ hay chạy ngay trong một giây.

### 7.2. Nếu P khác NP thì điều gì xảy ra?

Nếu `P≠NP`, tồn tại bài toán trong NP **không thuộc P**. Đặc biệt không có bài toán NP-complete nào thuộc P.

Tuy nhiên, điều đó vẫn không có nghĩa các trường hợp thực tế cụ thể không thể giải nhanh, hoặc không thể có thuật toán xấp xỉ tốt, phương pháp tham số hóa hay solver hiệu quả trên những họ đầu vào nhất định.

### 7.3. Điều đã biết chắc: P khác EXPTIME

Định lý phân cấp thời gian cho biết:

\[
P\subsetneq EXPTIME,
\]

với `EXPTIME` gồm những bài toán quyết định giải được trong thời gian `2^{poly(n)}` trên máy Turing xác định.

Vì vậy **đã biết tồn tại** bài toán quyết định được nhưng không có thuật toán đa thức. Điều này **không giải** được câu hỏi `P=?NP`, bởi ta chưa biết tất cả các bài toán ấy có nằm trong NP hay không.

## 8. Quy giảm đa thức: chuyển độ khó từ bài toán A sang B

Để so sánh độ khó các bài toán, cần một công cụ ngoài việc đo thời gian thuật toán hiện có: **phép quy giảm (reduction)**.

Với hai bài toán quyết định `A` và `B`, một **quy giảm many-one thời gian đa thức** từ `A` sang `B` là hàm `f`:

1. `f(x)` được tính trong thời gian đa thức theo `|x|`.
2. `x` có đáp án Có trong `A` **khi và chỉ khi** `f(x)` có đáp án Có trong `B`.

Viết:

\[
A\le_p B.
\]

Hình dung:

~~~text
Đầu vào x của bài toán A
           |
           v
Chuyển đổi đa thức f
           |
           v
Đầu vào f(x) của bài toán B
           |
           v
       Bộ giải B
           |
           v
    Đáp án Có / Không
           |
           v
    Suy ra đáp án A
~~~

Nếu `B` có bộ quyết định đa thức thì `A` cũng có: chỉ cần tính `f(x)` rồi gọi bộ giải `B`.

### 8.1. Hướng quy giảm rất quan trọng

Phát biểu `A≤ₚB` có nghĩa:

> Dùng cách giải `B` để giải `A`, sau một bước chuyển đổi không quá tốn kém.

Nó diễn đạt `B` **ít nhất khó bằng `A`** theo cách so sánh đang dùng, **không phải** `A` ít nhất khó bằng `B`.

Vì thế muốn chứng minh bài toán mới `B` là NP-hard, hãy quy giảm một bài toán **đã biết NP-hard** `A` **sang `B`**:

\[
A\le_p B.
\]

Nếu chỉ chứng minh `B≤ₚA`, bạn chưa chứng minh được `B` NP-hard.

### 8.2. Quy giảm cần giữ nguyên đúng/sai, không chỉ giống trực giác

Một phép biến đổi hợp lệ phải chứng minh cả hai hướng:

- Nếu `x` là trường hợp Có của `A` thì `f(x)` là trường hợp Có của `B`.
- Nếu `f(x)` là trường hợp Có của `B` thì `x` là trường hợp Có của `A`.

Chỉ cho thấy “bài toán này trông khá giống bài toán kia” không đủ.

Ngoài ra phải chỉ ra kích thước `f(x)` không tăng quá đa thức và phép chuyển đổi thực hiện trong thời gian đa thức. Một bước chuyển đổi vốn đã phải thử `2^n` trường hợp không phải quy giảm đa thức hữu ích cho định nghĩa NP-hard.

## 9. NP-hard: khó ít nhất như mọi bài toán trong NP

Một bài toán `B` được gọi là **NP-hard** nếu **mọi** bài toán quyết định trong NP đều có thể quy giảm thời gian đa thức về `B`, theo cách định nghĩa quy giảm phù hợp.

Hình dung: nếu xây được một thuật toán đa thức cho `B`, thì ta có thể dùng nó cùng phép quy giảm để giải đa thức **mọi bài toán trong NP**.

Cụm “hard” ở đây mang nghĩa **độ khó tương đối bằng quy giảm**, không khẳng định:

- Bài toán `B` không có thuật toán nào luôn kết thúc.
- Bài toán `B` chắc chắn không có thuật toán đa thức.
- Mọi đầu vào thực tế của `B` đều mất nhiều thời gian.
- `B` nhất thiết phải thuộc NP.

### 9.1. NP-hard không nhất thiết thuộc NP

NP là lớp **bài toán quyết định** có chứng nhận cho đáp án Có kiểm tra được trong thời gian đa thức. Trong khi đó, **NP-hard** cũng được dùng cho:

- Những bài toán **tối ưu**, như tìm hành trình TSP tối ưu.
- Những bài toán **tìm kiếm**, tùy quy ước và kiểu quy giảm.
- Những bài toán quyết định **không nằm trong NP**.
- Thậm chí một số bài toán **không quyết định được**, khi xem chúng theo quan hệ độ khó thích hợp.

Vì vậy không thể suy ra:

\[
NP\text{-hard}\Rightarrow NP.
\]

Và cũng không thể suy ra:

\[
NP\text{-hard}\Rightarrow\text{không quyết định được}.
\]

Nhiều bài toán NP-hard trong ứng dụng **quyết định được** bằng một phép tìm kiếm hữu hạn, chỉ có thể tốn rất nhiều tài nguyên.

### 9.2. Một bài toán còn khó khi không phải bài toán quyết định

Với bài toán tối ưu TSP, nếu có công cụ trả về hành trình tối ưu trong thời gian đa thức, ta có thể:

1. Chạy công cụ để tìm giá trị tối ưu `OPT`.
2. So sánh `OPT≤B`.
3. Trả Có hoặc Không cho phiên bản quyết định TSP với ngưỡng `B`.

Do phiên bản quyết định TSP tổng quát là NP-complete, phiên bản tối ưu có độ khó ít nhất như bài toán đó, nên được gọi là NP-hard.

**Lưu ý về ký hiệu:** quy giảm many-one chuẩn `A≤ₚB` định nghĩa giữa các bài toán quyết định. Khi `B` là bài toán tối ưu hoặc tìm kiếm, người ta có thể dùng phép quy giảm phù hợp cho nhiệm vụ hàm/tối ưu; nên nói rõ đang dùng kiểu quy giảm nào thay vì trộn các định nghĩa.

## 10. NP-complete: vừa thuộc NP, vừa NP-hard

Một bài toán quyết định `B` là **NP-complete** khi thỏa **cả hai**:

\[
B\in NP
\]

và

\[
B\text{ là NP-hard}.
\]

Nói cách khác, nó vừa có **chứng nhận Có kiểm tra được trong đa thức**, vừa có thể dùng để giải mọi bài toán NP sau một bước quy giảm đa thức.

### 10.1. Tại sao NP-complete quan trọng?

Một kết quả nền tảng cho biết **SAT** là NP-complete. Sau khi có một bài toán NP-complete gốc, ta có thể chứng minh nhiều bài toán khác NP-complete bằng chuỗi quy giảm.

Ví dụ, trong những biến thể quyết định chuẩn, các bài toán sau là NP-complete:

- SAT và 3-SAT.
- Chu trình Hamilton trong đồ thị.
- CLIQUE: có tập `k` đỉnh đôi một kề nhau không?
- INDEPENDENT SET: có tập `k` đỉnh mà không cặp nào có cạnh nối không?
- VERTEX COVER: có tập không quá `k` đỉnh phủ mọi cạnh không?
- Subset Sum với số nguyên mã hóa nhị phân.
- Phiên bản quyết định của TSP tổng quát.

Các bài toán này khác bề ngoài, nhưng **liên kết bằng quy giảm**, cho thấy một thuật toán đa thức cho một bài toán NP-complete sẽ giải quyết toàn bộ câu hỏi `P=?NP` theo hướng `P=NP`.

### 10.2. Quy trình chứng minh một bài toán mới NP-complete

Giả sử muốn chứng minh bài toán mới `B` là NP-complete:

**Bước 1 — chứng minh `B∈NP`:** xây một chứng nhận Có có kích thước đa thức và chỉ rõ cách kiểm tra chứng nhận đó trong thời gian đa thức.

**Bước 2 — chứng minh NP-hard:** chọn bài toán `A` đã biết NP-complete, xây quy giảm đa thức `A≤ₚB` và chứng minh sự tương đương đáp án.

Khi hoàn thành cả hai mới được kết luận `B` là NP-complete.

Chỉ có thuật toán vét cạn chậm hoặc vài benchmark thất bại **không** đủ để chứng minh NP-complete. Chỉ chứng minh NP-hard cũng **chưa đủ**, vì `B` có thể không thuộc NP.

### 10.3. Một ví dụ cụ thể về quy giảm: CLIQUE và Independent Set

Cho đồ thị đơn vô hướng `G=(V,E)`. **Đồ thị bù** \(\overline G\) có cùng tập đỉnh, và hai đỉnh phân biệt được nối cạnh trong \(\overline G\) **khi và chỉ khi** chúng không có cạnh trong `G`.

Với `k` bất kỳ:

\[
CLIQUE(G,k)
\iff
INDEPENDENT\_SET(\overline G,k).
\]

**Chứng minh:**

- Nếu `S` có `k` đỉnh đôi một kề trong `G`, thì không cặp nào của `S` kề trong đồ thị bù, nên `S` là tập độc lập trong \(\overline G\).
- Nếu `S` là tập độc lập `k` đỉnh trong đồ thị bù, thì mọi cặp đỉnh khác nhau của `S` đều có cạnh trong `G`, nên `S` là clique trong `G`.

Dựng đồ thị bù làm được trong thời gian đa thức theo kích thước mã hóa đồ thị. Vì vậy:

\[
CLIQUE\le_p INDEPENDENT\_SET.
\]

Do CLIQUE đã biết NP-complete và Independent Set thuộc NP, quy giảm này là một cách chứng minh Independent Set NP-complete.

**Điểm cốt lõi:** phép biến đổi là cụ thể, hiệu quả và giữ nguyên câu trả lời, không chỉ là nhận xét hai bài toán “giống nhau”.

## 11. Sơ đồ mối quan hệ: đừng biến câu hỏi mở thành định lý

Cần hình dung hai khái niệm khác loại:

- `P` và `NP` là **các lớp bài toán quyết định**.
- “NP-hard” là **thuộc tính về độ khó dưới quy giảm**, có thể áp dụng rộng hơn NP.
- `NP-complete` là **phần giao** của NP với các bài toán NP-hard.

Ta biết chắc:

\[
P\subseteq NP,
\]

\[
NP\text{-complete}=NP\cap NP\text{-hard}.
\]

### 11.1. Bảng tra để không hiểu nhầm

| Tên gọi | Định nghĩa nhập môn | Có nhất thiết là bài toán quyết định? | Điều cần nhớ |
| --- | --- | --- | --- |
| **P** | Quyết định được trong thời gian đa thức xác định | Có, theo định nghĩa chuẩn | Lớp bài toán có thuật toán tổng quát đa thức |
| **NP** | Đáp án Có có chứng nhận ngắn, kiểm tra được trong đa thức | Có | Bao gồm P, không có nghĩa “chắc chắn chậm” |
| **NP-hard** | Mọi bài toán NP quy giảm đa thức về nó | Không bắt buộc, tùy dạng nhiệm vụ | Không tự yêu cầu thuộc NP hay quyết định được |
| **NP-complete** | Vừa NP vừa NP-hard | Có | Nếu một bài toán NP-complete thuộc P thì `P=NP` |

### 11.2. Không nên vẽ P và NP thành hai tập đã chứng minh rời nhau

Nếu `P=NP`, các bài toán NP-complete cũng nằm trong P. Nếu `P≠NP`, mọi bài toán NP-complete đều nằm ngoài P.

Vì câu hỏi `P=?NP` chưa được giải quyết, một hình minh họa vẽ NP-complete hoàn toàn nằm ngoài P có thể tạo **ấn tượng sai rằng điều đó đã được chứng minh**.

Một minh họa chữ an toàn hơn:

~~~text
                  NP-hard
        (không nhất thiết thuộc NP)
                 /      \
                /        \
               v          v
     NP-complete       Các bài toán NP-hard
    (vừa NP vừa        nằm ngoài NP / hoặc
      NP-hard)         các nhiệm vụ tối ưu

P luôn nằm trong NP.
Chưa biết P có bằng NP hay không.
~~~

### 11.3. Bài toán quyết định được nhưng không thuộc NP

Không phải cứ quyết định được là thuộc NP. Ta biết có những lớp và những bài toán giải được với giới hạn tài nguyên lớn hơn, ví dụ:

\[
P\subseteq NP\subseteq PSPACE\subseteq EXPTIME.
\]

`PSPACE` là lớp bài toán quyết định dùng không gian đa thức; `EXPTIME` là lớp bài toán quyết định dùng thời gian hàm mũ `2^{poly(n)}`.

Định lý phân cấp thời gian chứng minh `P≠EXPTIME`. Nhưng quan hệ chính xác giữa một số lớp trung gian vẫn còn câu hỏi mở; không nên kết luận mọi dấu bao hàm đều là bao hàm chặt.

## 12. SAT và 3-SAT: có thể thử hết, nhưng chi phí có thể rất lớn

**SAT (Boolean Satisfiability Problem)** hỏi:

> Có cách gán Đúng/Sai cho các biến của một công thức logic hữu hạn để toàn bộ công thức đúng không?

Ví dụ:

\[
F=(a\lor b)\land(\neg a\lor c)\land(\neg b\lor\neg c).
\]

Gán `a=True`, `b=False`, `c=True` khiến tất cả mệnh đề thành phần đúng, nên `F` **thỏa được**.

Với `n` biến Boolean, có `2^n` cách gán. Do số cách gán hữu hạn, SAT **quyết định được bằng vét cạn**. Một chứng nhận Có là một phép gán; kiểm tra giá trị công thức chạy trong thời gian đa thức theo kích thước công thức, nên `SAT∈NP`.

Kết quả lý thuyết kinh điển khẳng định SAT là **NP-complete**.

### 12.1. Vét cạn bằng Python để minh họa tính quyết định được

~~~python
from itertools import product

def sat_vet_can(so_bien: int, danh_gia) -> bool:
    """danh_gia nhận tuple Boolean và trả True/False."""
    if so_bien < 0:
        raise ValueError("So bien phai khong am")

    for values in product((False, True), repeat=so_bien):
        if danh_gia(values):
            return True
    return False


def f(values):
    a, b, c = values
    return (a or b) and ((not a) or c) and ((not b) or (not c))

print(sat_vet_can(3, f))  # True
~~~

Mã trên chỉ minh họa một cách duyệt toàn bộ; với `n` lớn, `2^n` phép gán có thể không khả thi. Nó không đại diện cho độ hiệu quả của các **SAT solver** hiện đại và không chứng minh SAT bắt buộc phải mất thời gian hàm mũ với mọi thuật toán.

### 12.2. 2-SAT so với 3-SAT

Xét công thức ở dạng chuẩn hội CNF, tức phép **và** của nhiều mệnh đề, mỗi mệnh đề là phép **hoặc** của một số literal.

- **2-SAT:** mỗi mệnh đề có **tối đa hai literal**; có thuật toán đa thức dựa trên đồ thị kéo theo và thành phần liên thông mạnh.
- **3-SAT:** mỗi mệnh đề có **tối đa ba literal** trong định nghĩa thông dụng; bài toán tổng quát **NP-complete**.

Hai bài toán khác nhau bởi **điều kiện trên cấu trúc đầu vào**. Điều này cho thấy không nên chỉ nghe “dùng công thức Boolean” rồi kết luận độ khó.

### 12.3. SAT solver thực tế có thể xử lý nhiều trường hợp lớn

Các SAT solver có thể tận dụng:

- Đơn giản hóa công thức.
- Lan truyền ràng buộc.
- Heuristic chọn biến.
- Học mệnh đề sau xung đột.
- Khởi động lại chiến lược tìm kiếm.
- Cấu trúc và tính đối xứng của dữ liệu.

Một bộ giải có thể xử lý hiệu quả công thức rất lớn thuộc **những họ đầu vào thuận lợi**, dù SAT tổng quát là NP-complete. Ngược lại, một công thức nhỏ hơn nhưng có cấu trúc khó cũng có thể gây tốn tài nguyên.

**NP-complete không phải công thức dự đoán số giây chạy.** Nó cho biết mối liên hệ độ khó trong trường hợp tổng quát.

## 13. TSP: phân biệt quyết định, tối ưu và chứng nhận

Giả sử có `n` thành phố phân biệt và một đồ thị hoàn chỉnh có trọng số nguyên không âm đã mã hóa hữu hạn.

**Phiên bản quyết định TSP:**

> Có chu trình bắt đầu tại một thành phố, ghé mỗi thành phố còn lại đúng một lần, quay lại điểm đầu, có chi phí ≤`B` không?

Một chứng nhận là **thứ tự các thành phố** trong chu trình. Xác minh mỗi thành phố xuất hiện đúng một lần và cộng trọng số các cạnh là các bước đa thức theo đầu vào. Do đó phiên bản này thuộc NP; và trong mô hình tổng quát đã biết nó là NP-complete.

**Phiên bản tối ưu TSP:**

> Tìm chu trình có tổng chi phí thấp nhất.

Nếu giải được tối ưu, so sánh với `B` sẽ giải được phiên bản quyết định; vì vậy nhiệm vụ tối ưu này NP-hard.

### 13.1. Cách vét cạn cơ bản

Cố định một thành phố xuất phát để tránh đếm các phép quay vòng của cùng một hành trình. Thử mọi thứ tự của `n−1` thành phố còn lại.

Số thứ tự ứng viên:

\[
(n-1)!.
\]

Với `n=10`, có `9!=362\,880` ứng viên. Với `n=20`, có `19!` ứng viên, lớn hơn `10^{17}`.

Nếu đường có hướng hoặc chiều đi có ý nghĩa, không được tự ý chia đôi số đường theo việc đảo ngược chu trình. Nếu đồ thị vô hướng đối xứng, chu trình và chu trình đảo ngược có cùng chi phí nhưng số thứ tự ứng viên vét cạn có thể trùng nhau theo định nghĩa nghiệm.

### 13.2. Một thuật toán chính xác tốt hơn vét cạn giai thừa

Thuật toán quy hoạch động kiểu **Held–Karp** cho TSP có thời gian khoảng:

\[
O(n^2 2^n)
\]

và không gian khoảng:

\[
O(n2^n)
\]

trong mô hình thông dụng. Nó cải thiện đáng kể so với `n!`, nhưng vẫn tăng theo hàm mũ.

Đây là ví dụ quan trọng về **cải thiện thuật toán trong một lớp bài toán khó**: không cần có thuật toán đa thức mới có thể đạt tiến bộ lớn trong thực tế.

### 13.3. Chú ý khi dùng “TSP metric”

Một biến thể **metric TSP** yêu cầu khoảng cách thỏa **bất đẳng thức tam giác**. Điều này mở ra các thuật toán xấp xỉ có bảo đảm trong những mô hình phù hợp.

Không được lấy bảo đảm xấp xỉ của metric TSP rồi áp dụng cho mọi TSP có trọng số tùy ý; sự thay đổi **ràng buộc trên dữ liệu** làm thay đổi những định lý có thể dùng.

## 14. Subset Sum: quyết định được, NP-complete, lại có quy hoạch động giả đa thức

Bài toán **Subset Sum**:

> Cho `n` số nguyên và mục tiêu `T`, có thể chọn một **tập con các vị trí** sao cho tổng các số được chọn đúng bằng `T` không?

Với `n` phần tử, có đúng `2^n` tập con theo vị trí; duyệt tất cả sẽ luôn tìm được đáp án đúng, nên bài toán **quyết định được**.

Ở dạng tổng quát với số nguyên mã hóa nhị phân, phiên bản quyết định này là **NP-complete**. Một chứng nhận Có chỉ cần chỉ ra những vị trí được chọn; cộng các số và so với `T` là đa thức theo kích thước mã đầu vào.

### 14.1. Giải chính xác bằng quy hoạch động khi số không âm

Nếu **mọi số trong đầu vào đều không âm** và `T≥0`, ta có thể dùng mảng Boolean `dp[s]` cho `0≤s≤T`.

`dp[s]=True` nghĩa là có thể chọn tập con của các phần tử **đã xử lý** với tổng `s`.

~~~python
def subset_sum_nonnegative(nums: list[int], target: int) -> bool:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Yeu cau nums va target khong am")

    dp = [False] * (target + 1)
    dp[0] = True  # tập rỗng có tổng 0

    for x in nums:
        # Duyệt giảm để không dùng phần tử hiện tại quá một lần.
        for s in range(target, x - 1, -1):
            dp[s] = dp[s] or dp[s - x]

    return dp[target]


print(subset_sum_nonnegative([3, 7, 11], 10))  # True
print(subset_sum_nonnegative([3, 7, 11], 12))  # False
~~~

Độ phức tạp về số lần cập nhật Boolean là:

\[
O(nT)\text{ thời gian},\qquad O(T)\text{ bộ nhớ}.
\]

Nếu `T` nhỏ, đây có thể là một thuật toán rất thực dụng. Nhưng khi `T` biểu diễn bằng nhị phân, số bit để lưu `T` chỉ khoảng `\log_2 T`. Do đó `O(nT)` **không phải thời gian đa thức theo độ dài bit của toàn bộ đầu vào**.

Thuật toán được gọi là **giả đa thức (pseudo-polynomial)**.

### 14.2. Một ví dụ về chênh lệch giá trị và độ dài mã hóa

- `T=1\,000`: mảng `dp` khoảng một nghìn phần tử, rất nhỏ.
- `T=10^{12}`: mảng `dp` theo cách cài đặt trên cần trên một nghìn tỷ phần tử, không khả thi về bộ nhớ thông thường.
- Nhưng `10^{12}` chỉ cần khoảng **40 bit** để biểu diễn dưới dạng số nguyên nhị phân.

Vì vậy không thể nhìn công thức `O(nT)` rồi kết luận đa thức chỉ vì nó có dạng tích của hai tham số.

### 14.3. Dùng bitset và meet-in-the-middle khi thích hợp

Với `T` vừa phải, có thể dùng **bitset** để biểu diễn những tổng có thể đạt và cập nhật theo phép dịch bit, khai thác khả năng xử lý nhiều bit trong một thao tác máy. Mô hình chi phí bit và kích thước bộ nhớ vẫn cần được tính đúng.

Một phương pháp khác cho `n` không quá lớn nhưng các giá trị số rất lớn là **meet-in-the-middle**:

1. Chia dãy thành hai nửa.
2. Tính các tổng tập con của từng nửa.
3. Tìm hai tổng ghép lại thành `T`.

Số tổng ở mỗi nửa khoảng `2^{n/2}`, có thể giảm đáng kể không gian tìm kiếm so với `2^n` trong một số cách triển khai, đổi lại chi phí lưu và ghép các tổng. Cả hai phương pháp vẫn có giới hạn khi `n` rất lớn.

### 14.4. Một thay đổi nhỏ ở yêu cầu có thể đổi bài toán

Hàm trên xem **tập con rỗng là hợp lệ**, nên `T=0` trả Có ngay cả khi danh sách rỗng. Nếu nghiệp vụ yêu cầu **chọn ít nhất một phần tử**, trạng thái hoặc điều kiện phải thay đổi.

Nếu cho phép **dùng một phần tử nhiều lần**, đó là phiên bản khác; nếu có số âm, DP chỉ số từ 0 tới `T` không còn bao phủ đúng miền tổng có thể đạt. Độ phức tạp luôn gắn với **bài toán đã phát biểu**, không phải tên ngắn “Subset Sum” đơn thuần.

## 15. Bài toán khó không đồng nghĩa mọi trường hợp đều khó

Một bài toán NP-complete cho **trường hợp tổng quát** có thể có những lớp đầu vào đặc biệt với thuật toán đa thức.

Ví dụ:

| Bài toán tổng quát | Trường hợp có cấu trúc đặc biệt |
| --- | --- |
| SAT | 2-SAT giải được đa thức |
| TSP | Một số họ đồ thị/cấu trúc đường đi hoặc trường hợp kích thước nhỏ có giải thuật hiệu quả phù hợp |
| Subset Sum | Mục tiêu `T` nhỏ có thể dùng DP giả đa thức |
| Lập lịch nhiều ràng buộc | Bỏ bớt ràng buộc hoặc cố định số tài nguyên có thể cho cấu trúc giải riêng |
| Set Cover | Một số họ tập có cấu trúc đặc biệt hoặc tham số nhỏ cho phép chiến lược tốt hơn |
| Bài toán tối ưu trên đồ thị | Đồ thị cây, đường đi, hoặc đồ thị có tham số cấu trúc nhỏ thường khai thác được |

### 15.1. Ví dụ lịch không trọng số và có trọng số

Chọn **nhiều khoảng thời gian không chồng lấn nhất** có thuật toán tham lam: sắp hoạt động theo thời điểm kết thúc và chọn những hoạt động tương thích, với thời gian `O(n\log n)`.

Nếu mỗi hoạt động có **trọng số** và mục tiêu là tổng trọng số tối đa, quy tắc “kết thúc sớm nhất” không còn tối ưu. Tuy vậy **weighted interval scheduling** vẫn có quy hoạch động đa thức, thường `O(n\log n)` nếu tìm tiền nhiệm tương thích bằng tìm kiếm nhị phân.

Điều này minh họa rằng **một thuật toán tham lam thất bại không đồng nghĩa bài toán đã thành NP-hard**. Phải tiếp tục phân tích cấu trúc để biết có quy hoạch động hiệu quả hay không.

### 15.2. Độ khó tổng quát không phải nhãn cố định cho mọi dữ liệu

Có đầu vào thuận lợi khiến solver tìm ngay chứng nhận Có; có đầu vào đòi nhiều nhánh tìm kiếm. Một bài toán NP-complete có thể xử lý tốt với `n` lớn khi ràng buộc mạnh, nhưng có thể khó với `n` nhỏ hơn khi các nhánh phải cạnh tranh phức tạp.

Vì vậy dự đoán tài nguyên cần dựa trên **kích thước, cấu trúc và phân bố dữ liệu**, bên cạnh phân loại độ phức tạp.

## 16. “Tìm lời giải” và “kiểm chứng lời giải” có những chi phí khác nhau

Một câu rất phổ biến là “NP là lớp bài toán giải khó nhưng kiểm tra dễ”. Câu này có giá trị trực giác, nhưng cần hiểu đúng:

- **NP** chỉ yêu cầu **tồn tại chứng nhận ngắn có thể xác minh trong thời gian đa thức cho trường hợp Có**.
- Nó **không chứng minh** rằng tìm chứng nhận bắt buộc chậm.
- Nếu `P=NP`, các bài toán NP-complete cũng có thuật toán quyết định đa thức.
- Phiên bản **tìm kiếm** có thể được phân tích thông qua những phép chuyển đổi thích hợp, nhưng không nên đồng nhất mọi bài toán tìm kiếm với bài toán quyết định.

### 16.1. Ví dụ minh họa bằng một đề thi có ràng buộc

Một hệ thống có 200 câu hỏi và cần chọn 20 câu thỏa:

- Đúng 5 câu về thuật toán.
- Ít nhất 6 câu về mạng.
- Đúng 4 câu độ khó cao.
- Không chọn cùng lúc hai câu có nội dung trùng.
- Tổng thời gian làm bài không quá 60 phút.

Một **bộ câu hỏi đã chọn** có thể kiểm tra nhanh theo số câu và số điều kiện. Nhưng **tìm** một bộ 20 câu thỏa mọi ràng buộc có thể khó, tùy cấu trúc và cách diễn giải ràng buộc.

**Không thể** chỉ nhìn ví dụ này rồi tuyên bố bài toán “NP-complete” nếu chưa chứng minh một cách hình thức. Tuy nhiên nó cho thấy vì sao người thiết kế cần tách **kiểm chứng một ứng viên** khỏi **tìm ứng viên hợp lệ**.

### 16.2. Chứng nhận Không có thể khó xác minh hơn

Với SAT, một phép gán làm công thức đúng là chứng nhận Có ngắn. Nhưng “**không có phép gán nào làm công thức đúng**” không được chứng nhận đơn giản bằng cách đưa ra một phép gán thất bại; còn phải loại được mọi phép gán khác.

Điều này dẫn tới khái niệm **coNP**, lớp các bài toán mà **trường hợp Không của bài toán gốc** có thể có chứng nhận kiểm tra đa thức theo định nghĩa tương đương. Quan hệ `NP` và `coNP` là câu hỏi lý thuyết sâu hơn; không được tự suy rằng chúng đã được chứng minh khác nhau.

Trong ứng dụng, một solver có thể đưa ra chứng cứ về tính **vô nghiệm** ở dạng có thể kiểm tra bằng một bộ kiểm tra chứng minh phù hợp, nhưng độ dài hoặc chi phí xây chứng cứ không được suy ra là luôn đa thức từ định nghĩa NP.

## 17. Thuật toán chính xác: vẫn rất có giá trị trên bài toán NP-hard

**Thuật toán chính xác (exact algorithm)** cố gắng trả đáp án tối ưu hoặc kết luận chính xác theo đặc tả, chứ không chỉ đưa ra một phương án tốt.

Với bài toán NP-hard, những cách tiếp cận thường gặp là:

- **Vét cạn (brute force):** thử tất cả ứng viên hợp lệ.
- **Quay lui (backtracking):** xây ứng viên từng bước, quay lại khi vi phạm ràng buộc.
- **Nhánh và cận (branch-and-bound):** bỏ các nhánh không còn khả năng cải thiện nghiệm tốt nhất.
- **Quy hoạch động trên tập con:** chia bài toán thành các trạng thái con để tránh tính lại.
- **Meet-in-the-middle:** chia không gian tìm kiếm thành những phần nhỏ rồi kết hợp.
- **SAT/SMT/ILP/CP solvers:** mã hóa điều kiện để công cụ khai thác suy luận, cắt nhánh, học ràng buộc và các chiến lược tìm kiếm.

Các kỹ thuật này có thể giúp **rất nhiều trường hợp thực tế** chạy nhanh hơn vét cạn, dù thường không có bảo đảm thời gian đa thức cho **mọi đầu vào** của bài toán NP-complete.

### 17.1. Nhánh và cận: dùng giới hạn để bỏ trường hợp chắc chắn vô ích

Giả sử cần tối thiểu hóa tổng chi phí. Trong quá trình xây một lời giải:

- Ta đã biết một nghiệm hợp lệ có chi phí `U`: đây là **cận trên** cho giá trị tối ưu.
- Với một nhánh đang xét, tính được `L` là **cận dưới** của chi phí mọi nghiệm có thể hoàn thành từ nhánh ấy.

Nếu:

\[
L\ge U,
\]

thì nhánh không thể tìm được nghiệm tốt hơn nghiệm hiện có. Có thể **cắt bỏ nhánh** mà vẫn giữ khả năng tìm được tối ưu.

Điểm quyết định là `L` phải thật sự là **cận dưới hợp lệ** đối với mọi cách hoàn thành trong nhánh. Một con số “ước lượng khả năng” không có tính chất này có thể khiến ta cắt mất nghiệm tối ưu.

### 17.2. Kết quả từ solver cần được phân biệt rõ

| Trạng thái | Ý nghĩa cần làm rõ |
| --- | --- |
| **OPTIMAL** | Có nghiệm tối ưu và căn cứ chứng minh tính tối ưu trong mô hình |
| **FEASIBLE** | Có một nghiệm hợp lệ; chưa chắc tối ưu |
| **INFEASIBLE** | Đã chứng minh không tồn tại nghiệm hợp lệ trong mô hình |
| **TIME_LIMIT** | Hết hạn thời gian; có thể đã có nghiệm hoặc chưa |
| **UNKNOWN** | Chưa đủ bằng chứng để kết luận theo yêu cầu |
| **ERROR** | Mô hình, dữ liệu, tài nguyên hoặc công cụ gặp lỗi |

Ví dụ, solver phân công lịch tìm được lịch đủ điều kiện sau 3 giây và hết hạn sau 30 giây. Nếu chưa chứng minh rằng không lịch nào tốt hơn, kết quả hợp lý là **có nghiệm** và **chưa chứng minh tối ưu**, không phải “lịch đã tối ưu”.

### 17.3. Một nghiệm lớn không nói lên độ khó trường hợp xấu nhất

Một solver có thể xử lý hàng triệu biến nhờ ràng buộc mạnh và cấu trúc thuận lợi; cũng có thể vật lộn với vài nghìn biến khi cần phân biệt những nhánh rất khó. Benchmark có ích cho vận hành, nhưng **không thay thế kết luận độ phức tạp**.

Khi lựa chọn bộ giải, nên thử trên **phân bố dữ liệu thật**, đồng thời lưu những đầu vào đối kháng hoặc biên để tránh đánh giá quá lạc quan.

## 18. Thuật toán xấp xỉ và heuristic: đổi yêu cầu lấy tính khả thi

Khi tìm tối ưu chính xác quá tốn tài nguyên, có thể thay đổi mục tiêu:

> Thay vì bắt buộc tìm được nghiệm tối ưu, hãy tìm nghiệm hợp lệ có chất lượng được kiểm soát hoặc đủ tốt trong thời hạn.

### 18.1. Thuật toán xấp xỉ có bảo đảm

Với bài toán **tối thiểu hóa**, thuật toán có tỉ lệ xấp xỉ `\alpha≥1` nếu, theo định nghĩa phù hợp, trả nghiệm hợp lệ với chi phí:

\[
ALG\le\alpha\cdot OPT
\]

trên mọi đầu vào của lớp đang xét, với `OPT>0` và xử lý trường hợp `OPT=0` theo quy ước cụ thể.

Với bài toán **tối đa hóa**, một cách phát biểu thường gặp là:

\[
ALG\ge\frac{OPT}{\alpha}.
\]

Bảo đảm về `\alpha` là **định lý theo giả định đã nêu**, không phải một kết quả benchmark trung bình.

### 18.2. Ví dụ: Set Cover

Cho tập hữu hạn `U` gồm các yêu cầu cần phủ và họ tập con `S_1,\ldots,S_m`. Cần chọn **ít tập nhất** sao cho hợp của chúng bằng `U`.

Thuật toán tham lam phổ biến:

1. Khởi đầu tất cả phần tử của `U` đều chưa được phủ.
2. Chọn tập phủ **nhiều phần tử chưa được phủ nhất**.
3. Đánh dấu các phần tử vừa được phủ.
4. Lặp đến khi phủ hết.

Tham lam có thể **không tối ưu**. Xét:

\[
U=\{1,2,3,4,5,6\},
\]

\[
A=\{1,2,3,4\},\qquad
B=\{1,2,5\},\qquad
C=\{3,4,6\}.
\]

Tham lam chọn A trước vì phủ 4 phần tử, sau đó phải chọn cả B để phủ 5 và C để phủ 6: **3 tập**. Nhưng chọn B và C đã phủ đủ toàn bộ `U` chỉ với **2 tập**.

Dù vậy, với Set Cover không trọng số và giả định mọi phần tử đều có thể được phủ, tham lam có bảo đảm xấp xỉ:

\[
ALG\le H_{|U|}\cdot OPT,
\quad
H_m=\sum_{i=1}^{m}\frac{1}{i}
\le 1+\ln m.
\]

**Đúng đắn ở đây là bảo đảm chất lượng**, không phải luôn tìm ra tối ưu.

### 18.3. Heuristic: giải pháp thực dụng nhưng có thể thiếu bảo đảm

Một **heuristic** là quy tắc tìm kiếm thực dụng, ví dụ:

- Ưu tiên công việc có thời lượng ngắn.
- Chọn biến ràng buộc nhất trước.
- Luân phiên sửa cục bộ một lịch hiện có.
- Chạy nhiều lần với điểm xuất phát ngẫu nhiên rồi chọn nghiệm tốt nhất.

Heuristic có thể rất hữu ích, nhưng **không mặc nhiên có tỉ lệ xấp xỉ đã chứng minh** cho tất cả đầu vào.

Nếu bộ giải trả về một lịch làm việc tốt trong 5 giây, điều đó hữu ích vận hành; tuy nhiên phải ghi rõ “lịch tốt nhất tìm được” chứ không tự nhận “lịch tối ưu” nếu không có căn cứ.

### 18.4. Cận trên, cận dưới và khoảng cách tối ưu

Với một bài toán **tối thiểu hóa**, giả sử tìm được nghiệm hợp lệ chi phí `U` và đã chứng minh rằng mọi nghiệm đều có chi phí ít nhất `L`, với `0<L≤U`. Khi đó:

\[
L\le OPT\le U.
\]

Ta có thể báo khoảng cách tương đối kiểu:

\[
gap=\frac{U-L}{U}
\]

hoặc một quy ước khác do solver định nghĩa. Cần ghi **công thức** để người đọc hiểu cách đo. Khi `L=U`, đã có bằng chứng nghiệm hiện tại tối ưu.

Đối với tối đa hóa, vai trò của cận trên và cận dưới được đảo ngược phù hợp.

## 19. Thuật toán tham số hóa: dữ liệu lớn nhưng tham số khó nhỏ

Kích thước đầu vào `n` không phải thước đo duy nhất. Một bài toán có thể chứa một tham số cấu trúc `k` nhỏ, chẳng hạn:

- Số cạnh cần xóa để sửa một đồ thị.
- Số giảng viên đặc biệt.
- Số xung đột tối đa được phép.
- Kích thước lời giải mong muốn.

**Fixed-parameter tractability (FPT)** xét thuật toán có thời gian:

\[
f(k)\cdot n^{O(1)},
\]

với `f` chỉ phụ thuộc `k`.

Ví dụ `2^k n^2` có thể rất nhanh khi `k=10` dù `n` lớn, nhưng có thể không khả thi khi `k=100`.

### 19.1. Ví dụ Vertex Cover với tham số k

**VERTEX COVER** hỏi: với đồ thị vô hướng hữu hạn `G=(V,E)`, có chọn được nhiều nhất `k` đỉnh sao cho **mọi cạnh có ít nhất một đầu mút được chọn** không?

Bài toán quyết định tổng quát là NP-complete. Nhưng có cách phân nhánh theo `k`:

1. Nếu không còn cạnh, trả Có.
2. Nếu `k=0` mà còn cạnh, trả Không.
3. Chọn một cạnh `(u,v)` chưa được phủ.
4. Mọi vertex cover phải chọn **u hoặc v**, nên thử hai nhánh:
   - Chọn `u` và bỏ các cạnh kề `u`.
   - Hoặc chọn `v` và bỏ các cạnh kề `v`.
5. Mỗi nhánh giảm `k` một đơn vị.

Cây tìm kiếm có nhiều nhất khoảng `2^k` lá; mỗi nút cần cập nhật danh sách cạnh với chi phí đa thức. Đây là một ví dụ FPT cho tham số kích thước nghiệm.

~~~python
def vertex_cover_at_most_k(
    edges: list[tuple[int, int]], k: int
) -> bool:
    """
    Đồ thị vô hướng đơn, không self-loop.
    Trả Có nếu có vertex cover kích thước <= k.
    Minh họa phân nhánh theo tham số k, không tối ưu.
    """
    if k < 0:
        return False
    if not edges:
        return True
    if k == 0:
        return False

    u, v = edges[0]
    without_u = [e for e in edges if u not in e]
    without_v = [e for e in edges if v not in e]

    return (
        vertex_cover_at_most_k(without_u, k - 1)
        or vertex_cover_at_most_k(without_v, k - 1)
    )


print(vertex_cover_at_most_k([(0, 1), (1, 2)], 1))  # True
print(vertex_cover_at_most_k([(0, 1), (2, 3)], 1))  # False
~~~

**Chứng minh phân nhánh:** một cạnh `(u,v)` chỉ được phủ nếu một trong hai đầu mút thuộc tập chọn; vì vậy mọi nghiệm đều xuất hiện trong ít nhất một nhánh. Không nhánh nào tự bỏ mất tất cả nghiệm hợp lệ. Nhánh được kiểm tra giảm `k` nên kết thúc sau không quá `k` cấp sâu.

### 19.2. FPT không chứng minh P = NP

Một thuật toán `2^k n^2` chỉ hữu ích khi `k` nhỏ. Nếu `k` có thể tăng tuyến tính theo `n`, thời gian vẫn hàm mũ theo `n`.

FPT cung cấp một góc nhìn khác: có những bài toán tổng quát khó nhưng **dễ trên dữ liệu có tham số cấu trúc nhỏ**. Đây là công cụ quan trọng khi thiết kế giải pháp thực tế.

## 20. Ngẫu nhiên hóa: thay đổi hiệu năng kỳ vọng, không tự giải P vs NP

Một thuật toán có thể sử dụng lựa chọn ngẫu nhiên, chẳng hạn chọn pivot trong quicksort hoặc ngẫu nhiên thứ tự thử nhánh.

Hai kiểu bảo đảm thường gặp:

- **Las Vegas:** kết quả khi thuật toán trả lời là đúng, nhưng thời gian chạy phụ thuộc ngẫu nhiên; cần phân tích rõ việc dừng và kỳ vọng.
- **Monte Carlo:** có thời gian/budget được kiểm soát nhưng có thể chấp nhận một xác suất sai khác 0; phải chỉ rõ loại lỗi và cận xác suất.

Ví dụ quicksort chọn pivot ngẫu nhiên có thời gian **kỳ vọng `O(n\log n)`** theo các giả định thông dụng, nhưng không bảo đảm thời gian `O(n\log n)` cho mọi chuỗi lựa chọn pivot có thể xảy ra.

### 20.1. Các phân loại không phải “hoặc P hoặc NP-hard”

Lý thuyết còn nghiên cứu các lớp xác suất và những dạng độ phức tạp khác. Nhưng việc một thuật toán **chạy tốt trung bình** hoặc **dùng ngẫu nhiên** không tự suy ra nó là thuật toán đa thức xác định cho mọi đầu vào của một bài toán NP-complete.

Trong hệ thống thực, có thể dùng randomization để tránh một số đầu vào xấu hoặc đa dạng hóa tìm kiếm. Khi báo cáo, cần phân biệt:

- Thời gian trường hợp xấu nhất.
- Thời gian kỳ vọng trên **lựa chọn ngẫu nhiên của thuật toán**.
- Thời gian trung bình trên **phân bố đầu vào**.
- Xác suất tìm được nghiệm trong ngân sách.
- Xác suất trả lời sai nếu thuật toán cho phép lỗi.

Một kết quả “trung bình 0,1 giây” không thay cho bảo đảm rằng **mọi request đều xong trước 1 giây**.

## 21. Tính khả thi thực tế không chỉ là thời gian CPU

Độ phức tạp là **một lớp bằng chứng** cho quyết định thiết kế. Khi triển khai hệ thống thật, còn nhiều yếu tố có thể chi phối chi phí.

### 21.1. Bộ nhớ và cách biểu diễn

Một bài toán trên đồ thị có `V` đỉnh và `E` cạnh:

- **Ma trận kề** cần `Θ(V^2)` ô, thuận tiện kiểm tra cạnh trực tiếp.
- **Danh sách kề** cần khoảng `Θ(V+E)` mục trong mô hình thông dụng, hữu ích với đồ thị thưa.

Với `V=100\,000`, một ma trận kề đầy đủ có tới `10^{10}` ô. Nếu dùng một byte cho mỗi ô, riêng dữ liệu thô khoảng **10 GB**; nếu dùng 8 byte, khoảng **80 GB**. Trong khi đó một đồ thị thưa có thể lưu gọn hơn nhiều bằng danh sách kề.

Thuật toán `O(V+E)` cũng chỉ có ý nghĩa khi cách biểu diễn hỗ trợ duyệt hàng xóm hiệu quả.

### 21.2. Đọc/ghi đĩa và mạng

Một API có thể dùng thuật toán gần tuyến tính nhưng vẫn chậm vì:

- Phải tải lượng dữ liệu lớn qua mạng.
- Lặp nhiều truy vấn cơ sở dữ liệu (*N+1 query*).
- Đọc ngẫu nhiên từ ổ đĩa.
- Chờ khóa giao dịch.
- Cần đồng bộ nhiều dịch vụ.

Một phép tối ưu như **gom truy vấn**, **đặt chỉ mục** hoặc **giảm dữ liệu truyền** có thể quan trọng hơn việc đổi thuật toán có cùng Big-O.

### 21.3. Tải đồng thời và đuôi độ trễ

Nếu một request mất trung bình 20 ms trên máy thử nghiệm nhưng có đuôi độ trễ rất dài khi chạy đồng thời, hệ thống vẫn có thể không đáp ứng SLA.

Các thước đo có thể gồm:

- **Latency:** độ trễ của từng request.
- **Throughput:** số request hoàn thành mỗi giây.
- **p95/p99:** các phân vị độ trễ.
- **Memory footprint:** bộ nhớ sử dụng.
- **CPU utilization:** mức sử dụng CPU.
- **I/O, network, lock wait:** thời gian chờ tài nguyên.

Các con số này bổ sung cho phân tích tiệm cận; chúng **không phải** định nghĩa P, NP hay NP-complete.

### 21.4. Tính toán phân tán không làm mất độ khó tổ hợp

Chia `2^n` ứng viên ra `p` máy có thể giảm thời gian thực thi gần `p` lần trong một số điều kiện lý tưởng. Nhưng nếu `n` tăng thêm 10, số ứng viên tăng `2^{10}=1024` lần.

Song song hóa có thể rất hữu ích, nhưng không biến tự động một thuật toán hàm mũ thành thuật toán đa thức theo `n` khi số máy `p` bị chặn bởi một đa thức theo kích thước đầu vào.

Chi phí truyền dữ liệu, đồng bộ và giới hạn bộ nhớ trên từng nút còn khiến tốc độ tăng khi thêm máy không hoàn toàn tuyến tính.

## 22. Cách đánh giá một thuật toán trong dự án thật

Không nên ra quyết định chỉ bằng nhãn “thuộc P” hoặc “NP-hard”. Một phương pháp đánh giá thực dụng gồm nhiều lớp.

### 22.1. Xác định điều thật sự cần giải

- Có cần **đáp án tối ưu tuyệt đối** không?
- Chỉ cần **một phương án hợp lệ**?
- Có thể chấp nhận **xấp xỉ có bảo đảm**?
- Có giới hạn **thời gian, RAM, chi phí dịch vụ hoặc năng lượng**?
- Những ràng buộc nào là bắt buộc, ràng buộc nào có thể nới?
- Có cần **chứng minh vô nghiệm**, hay chỉ cần không tìm thấy nghiệm trong thời hạn?

Một hệ thống gợi ý lịch học có thể chấp nhận phương án đủ tốt; hệ thống kiểm tra số dư có thể cần bảo đảm tính đúng chứ không được dùng heuristic tùy ý.

### 22.2. Ước lượng hình dáng dữ liệu

Thay vì chỉ biết “đầu vào có 10.000 bản ghi”, hãy xác định:

- Số biến quyết định, số lựa chọn mỗi biến.
- Số ràng buộc và mức độ liên kết giữa chúng.
- Giá trị lớn nhất của tham số số học.
- Mật độ cạnh của đồ thị.
- Có lặp lại những truy vấn tương tự không?
- Có cấu trúc đặc biệt như cây, khoảng thời gian, đồ thị thưa, ngưỡng nhỏ không?

Những đặc trưng này có thể quyết định khả năng dùng DP, bộ giải hay thuật toán chuyên biệt.

### 22.3. Tạo mẫu chuẩn và theo dõi tăng trưởng

Một benchmark có ích nên:

1. Cố định phiên bản thuật toán, ngôn ngữ, thư viện và máy chạy.
2. Chọn các bộ dữ liệu đại diện, không chỉ trường hợp thuận lợi.
3. Tăng kích thước đầu vào và theo dõi thời gian/bộ nhớ.
4. Ghi giá trị trung vị và phân vị phù hợp, không chỉ một lần đo.
5. So sánh với đường tăng trưởng dự kiến, chẳng hạn `n\log n` hoặc `2^n`.
6. Xem rủi ro khi dữ liệu tăng vượt hiện tại vài lần.
7. Ghi các trường hợp timeout, out-of-memory và thất bại chức năng **riêng biệt**.

Không nên suy ra bậc độ phức tạp chính thức từ một vài điểm benchmark. Dữ liệu thực nghiệm giúp lập **dự báo vận hành**, còn phân tích thuật toán cho **giải thích cấu trúc**.

### 22.4. Phân biệt “đã tìm” và “đã chứng minh”

Với bộ giải tối ưu, một kết quả hữu ích có thể gồm:

~~~text
status: FEASIBLE
best_cost: 124
proven_lower_bound: 118
time_limit_seconds: 30
optimality_proved: false
~~~

Ví dụ này có nghĩa đã tìm thấy một phương án chi phí 124 và chứng minh không phương án nào có thể rẻ hơn 118, nhưng **chưa chứng minh** có tồn tại hay không phương án chi phí 118–123. Không nên báo chi phí 124 là tối ưu.

Một báo cáo có cấu trúc rõ ràng giúp phần mềm tích hợp và người dùng không nhầm tính **tìm được nghiệm** với **tối ưu** hoặc **vô nghiệm**.

## 23. Những nhầm lẫn phổ biến về P, NP, NP-hard và tính khả thi

| Nhận định sai hoặc thiếu chính xác | Điều cần hiểu lại |
| --- | --- |
| “NP nghĩa là Not Polynomial.” | NP = *Nondeterministic Polynomial time*; `P⊆NP`. |
| “Bài toán thuộc NP chắc chắn khó.” | NP chứa cả các bài toán thuộc P; chưa biết `P=?NP`. |
| “NP-complete là không quyết định được.” | Bài toán NP-complete **quyết định được**, ví dụ duyệt hữu hạn các chứng nhận. |
| “NP-hard luôn nằm trong NP.” | NP-hard có thể là bài toán tối ưu, ngoài NP hoặc thậm chí không quyết định được. |
| “Một chương trình chạy `2^n` nên bài toán không thể có thuật toán đa thức.” | Đó chỉ là một thuật toán đã biết; chưa phải cận dưới cho mọi thuật toán. |
| “Có chứng nhận Có kiểm tra nhanh thì tìm chứng nhận cũng nhanh.” | Đây chính là loại câu hỏi liên quan tới P so với NP; không thể tự suy ra. |
| “Chưa tìm thấy nghiệm trong 30 giây nghĩa là không có nghiệm.” | Có thể do timeout; cần phân biệt `UNKNOWN` và `INFEASIBLE`. |
| “Đầu vào hữu hạn nên vét cạn luôn khả thi.” | Hữu hạn không đồng nghĩa chi phí nằm trong ngân sách. |
| “Một thuật toán đa thức luôn nhanh hơn mọi thuật toán hàm mũ.” | Với kích thước đầu vào cụ thể, hằng số và bậc đa thức lớn có thể đảo thứ tự nhanh/chậm. |
| “Nếu có tham số `T` và thời gian `O(nT)` thì thuật toán đa thức.” | Nếu `T` được mã hóa nhị phân, đây có thể chỉ là **giả đa thức**. |
| “NP-hard chứng minh bằng cách quy giảm bài toán mới về SAT.” | Muốn chứng minh bài mới NP-hard, cần quy giảm **SAT hoặc bài đã biết NP-hard sang bài mới**. |
| “Chứng minh NP-hard là đủ để gọi NP-complete.” | Còn phải chứng minh bài toán quyết định **thuộc NP**. |
| “Solver SAT xử lý nhanh một triệu biến thì SAT thuộc P.” | Một benchmark không chứng minh thời gian đa thức trong trường hợp xấu nhất trên mọi đầu vào. |
| “Dùng nhiều máy sẽ tự loại bỏ độ phức tạp hàm mũ.” | Song song hóa chỉ chia công việc theo tài nguyên; không tự đổi lớp phức tạp. |
| “Hệ thống có Big-O tốt thì chắc chắn đáp ứng SLA.” | Còn RAM, I/O, cache, mạng, đồng thời, dữ liệu xấu và chi phí cố định. |
| “TSP tối ưu là NP-complete.” | Theo định nghĩa chuẩn, **phiên bản quyết định** là NP-complete; **nhiệm vụ tối ưu** được gọi NP-hard. |

### 23.1. Một thuật toán chạy nhanh không phủ nhận độ khó tổng quát

Giả sử bộ giải SAT trả lời một công thức 100.000 biến trong 0,2 giây. Kết quả này chứng minh **bộ giải hiệu quả trên công thức đó**, không chứng minh SAT thuộc P.

Tương tự, khi một chương trình xử lý 10 triệu phần tử trong vài giây, ta cần biết liệu nó:

- Đã giải **đúng bài toán tổng quát** chưa?
- Có bỏ qua những ràng buộc khó không?
- Có trả kết quả tối ưu hay chỉ một phương án?
- Dùng bộ dữ liệu đặc biệt dễ không?
- Có xử lý trường hợp vô nghiệm đầy đủ không?
- Đo thời gian chuẩn bị, truyền dữ liệu và kết quả hay chỉ thời gian lõi?

Những câu hỏi này giúp tránh đưa ra tuyên bố vượt quá bằng chứng.

### 23.2. Chưa có phản ví dụ hoặc chưa thấy timeout cũng chưa phải chứng minh

Một triệu lần chạy thành công giúp tăng độ tin cậy thực nghiệm. Nhưng để kết luận **tính đúng tổng quát**, cần một đặc tả và lập luận phù hợp; để kết luận **bậc độ phức tạp trường hợp xấu nhất**, cần phân tích số bước/không gian theo cách mã hóa đầu vào.

Kiểm thử và benchmark rất quan trọng, nhưng chúng trả lời **câu hỏi thực nghiệm**, không tự thay thế định lý về P, NP hoặc tính đúng đắn.

## 24. Bài tập vận dụng có gợi ý và lời giải

### Bài 1. Phân biệt P với NP

**Đề:** Một bài toán quyết định có thuật toán luôn dừng và chạy `O(n^3)` theo độ dài đầu vào. Nó thuộc lớp nào?

**Lời giải:** Thuộc **P**, do thuật toán xác định chạy trong thời gian đa thức. Vì `P⊆NP`, nó cũng thuộc **NP**. Không nên gọi nó là “không thuộc NP” chỉ vì có thuật toán nhanh.

### Bài 2. Kiểm tra chứng nhận

**Đề:** Cho đồ thị `G` và số `k`. Câu hỏi “có `k` đỉnh đôi một kề nhau không?” thuộc NP vì sao?

**Lời giải:** Một chứng nhận Có là danh sách `k` đỉnh. Ta kiểm tra danh sách có đúng `k` đỉnh phân biệt và có cạnh giữa mọi cặp đỉnh trong danh sách. Số cặp cần kiểm tra tối đa `k(k−1)/2`, và kiểm tra cạnh là đa thức với biểu diễn phù hợp. Vì vậy chứng nhận có kích thước đa thức và xác minh được trong đa thức, nên CLIQUE thuộc NP.

### Bài 3. Bài toán có thể giải nhưng quá tốn công

**Đề:** Một bài toán có `2^{55}` phương án ứng viên. Nếu máy lý tưởng kiểm tra `10^8` phương án/giây, mất bao lâu để duyệt hết?

**Lời giải:** Có `2^{55}=36\,028\,797\,018\,963\,968` phương án. Thời gian lý tưởng:

\[
\frac{2^{55}}{10^8}
\approx 360\,287\,970\text{ giây}
\approx 11{,}4\text{ năm}.
\]

Đây là ước lượng cực kỳ lạc quan, chưa tính chi phí thật của một phép kiểm tra. Số trường hợp vẫn **hữu hạn**, nên không thể kết luận bài toán không quyết định được.

### Bài 4. Hướng quy giảm

**Đề:** Đã biết `A` NP-complete, có quy giảm `A≤ₚB` và `B∈NP`. Kết luận gì?

**Lời giải:** Do `A` NP-complete, mọi bài toán trong NP đều quy giảm về `A`. Ghép với `A≤ₚB` cho phép quy giảm mọi bài toán NP về `B`, nên `B` NP-hard. Kết hợp `B∈NP`, suy ra **`B` NP-complete**.

### Bài 5. Quy giảm ngược

**Đề:** Đã biết `A` NP-complete và chỉ chứng minh được `B≤ₚA`. Có thể kết luận `B` NP-hard không?

**Lời giải:** **Không.** Điều đó chỉ cho thấy `B` có thể được giải bằng bộ giải `A` sau bước chuyển đổi. Để chứng minh `B` NP-hard, cần chứng minh một bài toán đã biết NP-hard **quy giảm về `B`**, không phải chiều ngược lại.

### Bài 6. Quyết định và tối ưu trong TSP

**Đề:** Phân biệt câu “có hành trình chi phí ≤100 không?” và câu “tìm hành trình chi phí nhỏ nhất”.

**Lời giải:** Câu đầu là bài toán **quyết định** và phiên bản TSP tổng quát tương ứng là **NP-complete**. Câu sau là nhiệm vụ **tối ưu**, thường gọi **NP-hard**. Nếu có bộ giải tối ưu, có thể so chi phí tối ưu với 100 để trả lời câu hỏi đầu.

### Bài 7. Subset Sum và mã nhị phân

**Đề:** Một chương trình Subset Sum chạy `O(nT)` và dùng `O(T)` bộ nhớ, với `T` là một số nguyên nhập bằng hệ nhị phân. Có phải thuật toán thời gian đa thức theo số bit đầu vào không?

**Lời giải:** **Không nhất thiết.** `T` có thể rất lớn dù biểu diễn chỉ cần `O(\log T)` bit. `O(nT)` là một độ phức tạp **giả đa thức**; khi `T` nhỏ nó có thể hiệu quả, nhưng không thể suy ra là đa thức theo độ dài bit của đầu vào tổng quát.

### Bài 8. Giới hạn bộ nhớ

**Đề:** Một thuật toán dùng ma trận `100\,000\times100\,000`, mỗi ô 8 byte. Hãy ước lượng bộ nhớ dữ liệu thô.

**Lời giải:**

\[
100\,000^2\times8=80\,000\,000\,000\text{ byte}\approx80\text{ GB}.
\]

Chưa tính overhead, vùng đệm và bản sao. Dù thuật toán có thể có thời gian đa thức, thiết kế này có thể **không khả thi về RAM** trên máy mục tiêu.

### Bài 9. Nhận xét về một solver nhanh

**Đề:** Một SAT solver giải 100 bài thử dưới 1 giây mỗi bài. Có thể tuyên bố “SAT thuộc P” không?

**Lời giải:** Không. Đây là **bằng chứng hiệu năng thực nghiệm trên 100 đầu vào**. Để chứng minh SAT thuộc P cần một thuật toán quyết định thời gian đa thức **cho mọi đầu vào** theo định nghĩa. Điều này, nếu được chứng minh, sẽ kéo theo `P=NP`.

### Bài 10. Xấp xỉ khác tối ưu

**Đề:** Một thuật toán tối thiểu hóa có bảo đảm `ALG≤2OPT`. Với `OPT=50`, biết chắc điều gì về `ALG` nếu luôn trả nghiệm hợp lệ?

**Lời giải:** Nghiệm hợp lệ không thể có chi phí nhỏ hơn `OPT` theo định nghĩa tối ưu; cùng bảo đảm ta có:

\[
50\le ALG\le100.
\]

Không thể kết luận `ALG=50` hay thuật toán luôn tìm tối ưu.

### Bài 11. Kích thước tham số

**Đề:** Một thuật toán có thời gian `O(2^k n^2)`. Nếu `k=8` cố định, thời gian theo `n` thuộc loại nào? Nếu `k=n` thì sao?

**Lời giải:** Với `k=8`, hệ số `2^8=256` cố định, nên tăng trưởng theo `n` là `O(n^2)`. Nếu `k=n`, thời gian là `O(2^n n^2)`, tăng theo hàm mũ. Thuật toán thuộc dạng **FPT theo tham số k**, không nhất thiết đa thức theo kích thước đầu vào khi `k` tăng cùng `n`.

### Bài 12. Chứng nhận vô nghiệm

**Đề:** Một bộ giải xếp lịch chạy 60 giây, chưa tìm được lịch nào và trả `TIME_LIMIT`. Phần mềm có thể hiển thị “không có lịch hợp lệ” không?

**Lời giải:** Không. Hết hạn thời gian chỉ cho biết **chưa tìm thấy** trong ngân sách. Nếu chưa có bằng chứng vô nghiệm, nên dùng `UNKNOWN` hoặc trạng thái `TIME_LIMIT` cùng mô tả thích hợp.

### Bài 13. Weighted interval scheduling

**Đề:** Thuật toán tham lam “chọn hoạt động kết thúc sớm nhất” không tối ưu khi có trọng số. Có phải bài toán lập lịch khoảng có trọng số là NP-hard không?

**Lời giải:** Không thể suy ra như vậy. **Weighted interval scheduling** có quy hoạch động đa thức trên các khoảng đã được mô hình hóa, ví dụ `O(n\log n)` sau sắp xếp và tìm tiền nhiệm tương thích. Thất bại của **một lựa chọn tham lam** không chứng minh bài toán khó.

### Bài 14. Trường hợp đặc biệt và chứng minh tổng quát

**Đề:** Một bài toán NP-complete có thể được giải rất nhanh khi đầu vào là đồ thị cây. Điều này có mâu thuẫn với tính NP-complete không?

**Lời giải:** Không. Phân loại NP-complete áp dụng cho **toàn bộ miền đầu vào** của bài toán đã định nghĩa. Nếu giới hạn miền vào một họ có cấu trúc đặc biệt, ta đang xét **bài toán hẹp hơn**, có thể có thuật toán hiệu quả. Phải xét từng bài toán cụ thể để xác nhận thuật toán trên đồ thị cây.

### Bài 15. Bài toán đếm

**Đề:** Người dùng yêu cầu “đếm số lịch học hợp lệ”, thay vì chỉ hỏi có hay không một lịch hợp lệ. Có được mặc định nói bài toán đếm thuộc NP không?

**Lời giải:** Không. NP được định nghĩa chuẩn cho **bài toán quyết định**. Đếm số nghiệm có thể được phân tích bằng các lớp như `#P` trong ngữ cảnh phù hợp. Cần xác định lại loại đầu ra và kiểu thuật toán trước khi gán nhãn.

## 25. Checklist đánh giá tính khả thi trước khi triển khai

Khi gặp bài toán mới, có thể đi theo 15 bước ngắn sau:

1. **Đầu ra cần gì?** Có/Không, một nghiệm, nghiệm tối ưu hay số lượng nghiệm?
2. **Miền đầu vào ra sao?** Hữu hạn, dữ liệu có trọng số, cho phép số âm, đồ thị có hướng?
3. **Kích thước đo bằng gì?** Số bit, số đỉnh, số cạnh, số biến, giá trị số hay số ràng buộc?
4. **Có thuật toán đa thức đã biết không?** BFS, DFS, sắp xếp, quy hoạch động cấu trúc, cây khung?
5. **Nếu không, có biết bài toán thuộc NP không?** Chứng nhận Có là gì và kiểm tra trong bao lâu?
6. **Có kết quả NP-hard/NP-complete đáng tin không?** Phải xét đúng phiên bản bài toán và chiều quy giảm.
7. **Phát biểu “khó” là đã chứng minh hay chỉ chưa có thuật toán nhanh?** Đừng ngầm giải quyết `P=?NP`.
8. **Có điều kiện đặc biệt để khai thác không?** Cây, khoảng, đồ thị thưa, ít ràng buộc khó, tham số nhỏ?
9. **Có thuật toán giả đa thức không?** Giá trị `T` nhỏ hay lớn theo dữ liệu thật?
10. **Cần lời giải chính xác hay đủ tốt?** Nếu đủ tốt, có bảo đảm xấp xỉ phù hợp không?
11. **Có thể dùng solver hoặc nhánh-cận?** Cần cận, chứng nhận tối ưu hay chỉ nghiệm hợp lệ?
12. **Đã xét bộ nhớ và I/O chưa?** Ma trận lớn có vượt RAM? Dữ liệu có qua mạng nhiều lần?
13. **Đã benchmark với dữ liệu khó và dữ liệu thật chưa?** Cần xem cả đuôi độ trễ và timeout.
14. **Kết quả được báo thế nào?** Phân biệt `FEASIBLE`, `OPTIMAL`, `INFEASIBLE`, `UNKNOWN`.
15. **Điều gì sẽ xảy ra khi dữ liệu gấp 2–10 lần?** Có kế hoạch theo dõi và giới hạn tài nguyên?

### 25.1. Sơ đồ chọn hướng giải

~~~text
               Phát biểu bài toán rõ ràng
                          |
                          v
              Xác định dạng đầu ra
               /          |         \
         Có/Không       Tìm kiếm    Tối ưu/Đếm
              \           |         /
               \          |        /
                v         v       v
               Phân tích kích thước đầu vào
                          |
                          v
           Có thuật toán đa thức phù hợp?
                   /                \
                 Có                 Chưa biết/Không
                 |                       |
                 v                       v
         Triển khai + đo          Xét cấu trúc đặc biệt
         CPU, RAM, I/O             và tham số nhỏ
                                         |
                                         v
                             Chọn đúng mục tiêu:
                             - chính xác / solver
                             - giả đa thức / FPT
                             - xấp xỉ / heuristic
                             - thay đổi ràng buộc
                                         |
                                         v
                           Báo trạng thái và phạm vi
                           bảo đảm một cách chính xác
~~~

Không được hiểu nhánh “Chưa biết/Không” là đã chứng minh không tồn tại thuật toán đa thức: phần lớn thời gian ta chỉ đang **chưa biết thuật toán phù hợp hoặc thiếu nguồn lực**, và phải giữ thái độ chính xác về mức độ chắc chắn.

## 26. Tổng kết: lớp độ phức tạp là bản đồ, không phải đồng hồ bấm giờ

Ba ý quan trọng nhất:

**Thứ nhất, `P` nói về các bài toán quyết định có thuật toán xác định thời gian đa thức; `NP` nói về những bài toán quyết định mà chứng nhận Có có thể kiểm tra trong thời gian đa thức.** Ta biết `P⊆NP`, nhưng chưa biết `P=NP` hay `P≠NP`.

**Thứ hai, `NP-hard` là một khẳng định về độ khó tương đối qua quy giảm, còn `NP-complete` nghĩa là đồng thời NP-hard và thuộc NP.** Nhiệm vụ tối ưu có thể NP-hard mà không phải bài toán quyết định; một bài toán NP-complete vẫn **quyết định được** và có thể giải chính xác bằng thuật toán hữu hạn.

**Thứ ba, “khả thi thực tế” phụ thuộc vào đặc tả, độ lớn và cấu trúc dữ liệu, thuật toán đã chọn, ngân sách CPU/RAM/I/O/mạng, cũng như mức độ bảo đảm cần thiết.** Bài toán thuộc P vẫn có thể quá đắt khi kích thước lớn; bài toán NP-complete vẫn có thể được solver giải nhanh trên nhiều trường hợp thực tế.

Khi thiết kế một hệ thống, hãy kết hợp **phân tích lý thuyết** với **các trường hợp biên, đo đạc và ràng buộc nghiệp vụ**, đồng thời báo cáo rõ bạn đã chứng minh tối ưu, đã tìm một nghiệm hợp lệ, hay chưa thể kết luận trong thời hạn hiện có. Hiểu đúng P, NP, NP-complete và NP-hard giúp người học lựa chọn giải thuật có cơ sở, tránh những tuyên bố vượt quá bằng chứng và phân bổ tài nguyên kỹ thuật hiệu quả hơn.



