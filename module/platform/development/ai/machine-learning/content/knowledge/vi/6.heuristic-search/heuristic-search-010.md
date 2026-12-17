# So sánh heuristic theo số trạng thái mở rộng, chi phí nghiệm và thời gian

## 1. Bối cảnh và mục tiêu học tập

Trong hệ thống dẫn đường robot, một thuật toán có thể tìm được đường đến đích nhưng phải duyệt hàng chục nghìn trạng thái. Một cách ước lượng quãng đường còn lại (**heuristic**) có thể giúp nó ưu tiên các trạng thái hứa hẹn hơn. Tuy nhiên, câu hỏi “heuristic nào tốt nhất?” không thể trả lời chỉ bằng việc nhìn vào số trạng thái được duyệt:

- Một heuristic có thể giúp **mở rộng ít trạng thái** nhưng **tốn thời gian tính toán** cho từng trạng thái.
- Một heuristic rất mạnh có thể làm thuật toán **đến đích nhanh** nhưng **chọn đường chi phí cao hơn tối ưu** nếu nó đánh giá quá mức hoặc ta thay đổi quy tắc tìm kiếm.
- Một heuristic có bảo đảm tối ưu có thể cho cùng chi phí nghiệm với heuristic khác nhưng cần bộ nhớ hoặc thời gian khác nhau.

Trong module **AI_MACHINE_LEARNING**, bài học thuộc phần **Tìm kiếm heuristic**: chuyển yêu cầu thực tế thành bài toán tìm kiếm, xây dựng cách đánh giá trạng thái và tiến hành so sánh thực nghiệm. Tư duy so sánh này cũng liên quan đến quy trình học máy: chọn thước đo, thiết kế thử nghiệm công bằng, phân tích sai số và kiểm tra khả năng khái quát hóa thay vì chỉ báo cáo một kết quả thuận lợi.

Sau bài học, người học có thể:

1. Nêu đúng ý nghĩa của **expanded states**, **chi phí nghiệm**, **thời gian tìm kiếm** và các thước đo bổ trợ.
2. Phân biệt tính chất **admissible**, **consistent** và **mức độ cung cấp thông tin** của heuristic.
3. So sánh những heuristic khác nhau khi giữ cố định thuật toán, đồ thị, quy tắc hòa điểm và điều kiện dừng.
4. Đọc bảng kết quả để nhận diện sự đánh đổi giữa **tốc độ**, **công sức tìm kiếm** và **chất lượng nghiệm**.
5. Thiết kế thử nghiệm có thể lặp lại bằng mã Python, phân tích dữ liệu nhiều lần chạy và nêu giới hạn của kết luận.

## 2. Nhắc lại A* và vai trò của heuristic

Giả sử bài toán có:

- **S**: tập trạng thái;
- **s₀**: trạng thái bắt đầu;
- **G**: tập trạng thái đích;
- **Succ(s)**: các trạng thái kế tiếp hợp lệ;
- **c(s,s′)**: chi phí bước chuyển, giả sử không âm;
- **h(s)**: giá trị heuristic ước lượng chi phí còn lại từ s tới một trạng thái đích.

A* đánh giá một trạng thái **n** bằng:

**f(n) = g(n) + h(n)**,

trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| **g(n)** | Chi phí đường đi tốt nhất từ đầu đến n đã tìm được |
| **h(n)** | Ước lượng chi phí tối thiểu còn lại từ n đến đích |
| **f(n)** | Ước lượng tổng chi phí của một lời giải đi qua n |
| **h*(n)** | Chi phí thực sự nhỏ nhất từ n đến đích, nếu có đường đi |

A* thường dùng **hàng đợi ưu tiên (OPEN)** để lấy trạng thái có f nhỏ nhất ra xử lý. Cùng một đồ thị, thay **h** sẽ thay thứ tự mở rộng và có thể thay lượng công việc phải thực hiện.

### 2.1. Heuristic chấp nhận được (admissible)

Heuristic **admissible** khi nó không ước lượng vượt quá chi phí tối ưu còn lại:

**0 ≤ h(n) ≤ h*(n)** với mọi trạng thái n có đường tới đích; quy ước **h(goal)=0**.

Ví dụ: robot đi trên lưới ô vuông, chỉ được lên, xuống, trái, phải, mỗi bước tốn 1. Khoảng cách **Manhattan** đến đích:

**h_M((x,y)) = |x − x_g| + |y − y_g|**

không vượt số bước cần đi, kể cả khi có vật cản, vì mỗi bước chỉ có thể thay đổi một tọa độ đúng một đơn vị. Do đó đây là một heuristic admissible cho **đúng mô hình di chuyển** này.

Nếu có bước đi chéo giá 1, hoặc có cạnh tắt giá thấp, Manhattan có thể **đánh giá quá cao** và không còn bảo đảm admissible. Phải đối chiếu heuristic với **hành động và chi phí thật**, không chỉ với hình dạng bản đồ.

### 2.2. Heuristic nhất quán (consistent)

Heuristic **consistent** nếu với mọi cạnh tiến hợp lệ **u → v**:

**h(u) ≤ c(u,v) + h(v)**,

và **h(goal)=0**. Đây là một dạng bất đẳng thức tam giác: dự đoán từ u không được lớn hơn giá thực đi một bước sang v cộng dự đoán từ v.

Khi consistent:

**f(v) = g(u)+c(u,v)+h(v) ≥ g(u)+h(u) = f(u)**

dọc theo một đường đi mà v được sinh từ u. Trên đồ thị với chi phí cạnh không âm, thuộc tính này giúp A* dạng graph-search có thể kết luận chi phí g của một trạng thái là tối ưu khi lấy nó ra khỏi OPEN lần đầu, trong điều kiện quản lý OPEN/CLOSED thích hợp.

Một heuristic admissible **có thể không consistent**. Khi đó, triển khai A* muốn giữ bảo đảm tối ưu thường phải cho phép **mở lại trạng thái (reopen)** nếu tìm được đường tốt hơn đến trạng thái đã mở rộng.

### 2.3. Heuristic nhiều thông tin hơn có luôn tốt hơn?

Nếu hai heuristic admissible **h₁** và **h₂** thỏa **h₁(n) ≥ h₂(n)** ở mọi trạng thái n, ta nói h₁ **dominate** h₂: h₁ đưa ra cận dưới sát hơn hoặc bằng. Trong nhiều điều kiện chuẩn, điều này giúp A* tránh khám phá những trạng thái không cần thiết.

Nhưng không nên biến thành câu “h₁ luôn chạy nhanh hơn và luôn mở ít trạng thái hơn trong mọi lần chạy”, vì:

- Thời gian **tính h₁** có thể cao hơn nhiều.
- Số trạng thái mở rộng quan sát được còn phụ thuộc **hòa điểm f**, cách kiểm tra trạng thái lặp và điều kiện dừng.
- Đỉnh ở ranh giới **f = C*** có thể được mở theo thứ tự khác nhau (với C* là chi phí tối ưu).

Trong một thí nghiệm công bằng, cần giữ các quy tắc triển khai cố định rồi mới so sánh.

### 2.4. Baseline quan trọng: h(n) = 0

Nếu đặt **h(n)=0**, A* trở thành tìm kiếm theo **g(n)**, tương ứng **Uniform Cost Search / Dijkstra** với chi phí cạnh không âm và triển khai thích hợp. Đây là một baseline hữu ích: nếu thuật toán hoàn tất, nó cho biết **C*** — chi phí nghiệm tối ưu để đối chiếu.

Tuy nhiên, h=0 không nhất thiết là phương án chậm nhất về thời gian đo được; nó có lợi thế là chi phí tính heuristic gần như bằng không.

## 3. Ba thước đo chính và cách đếm nhất quán

### 3.1. Số trạng thái mở rộng (expanded states)

Một trạng thái được coi là **mở rộng** khi thuật toán lấy một mục **hợp lệ** khỏi OPEN và **duyệt các chuyển tiếp kế tiếp** của trạng thái đó.

Quy ước đo trong bài:

- **Expanded count**: tăng 1 mỗi lần thực sự duyệt các cạnh đi ra; nếu mở lại cùng trạng thái, lần mở lại **được tính tiếp**.
- **Unique expanded**: số trạng thái **khác nhau** từng được mở rộng.
- **Goal pop**: khi lấy được đích và dừng ngay trước khi duyệt cạnh đi ra, **không tính đích** vào expanded.
- **Stale pop**: mục cũ trong heap có g không còn là g tốt nhất **không tính** là mở rộng vì không duyệt cạnh.

Một tài liệu khác có thể tính cả trạng thái đích hoặc đếm mỗi trạng thái đúng một lần. Hai kết quả không thể so sánh trực tiếp nếu không thống nhất quy ước.

Ngoài expanded, nên ghi thêm:

| Thước đo | Cách định nghĩa trong bài | Phản ánh |
| --- | --- | --- |
| **Generated transitions** | Tổng số cạnh kế tiếp được xét từ các trạng thái đã mở rộng | Khối lượng kiểm tra chuyển tiếp |
| **Successful relaxations** | Số lần tìm được đường tốt hơn và đưa ứng viên mới vào OPEN | Số lần cập nhật g và heap |
| **Re-expansions** | Số lần mở rộng một trạng thái đã từng được mở rộng trước đó | Chi phí của việc tìm lại đường tốt hơn |
| **Peak OPEN size** | Số phần tử lớn nhất có trong heap, kể cả mục cũ | Một chỉ báo nhu cầu bộ nhớ |

Nếu graph có cạnh song song, **generated transitions** có thể lớn hơn số trạng thái kế tiếp khác nhau. Nếu OPEN chứa mục cũ, peak OPEN không đồng nghĩa số trạng thái đang chờ khác nhau. Việc định nghĩa chính xác tránh hiểu sai bảng số liệu.

### 3.2. Chi phí nghiệm (solution cost)

Với đường đi hợp lệ **π = (s₀, s₁, …, s_k)**, chi phí nghiệm là:

**C(π) = Σᵢ₌₀ᵏ⁻¹ c(sᵢ, sᵢ₊₁)**.

Chi phí phải đo bằng **chi phí thật của cạnh**, không cộng các giá trị h. Nó cũng không nhất thiết bằng **số bước**; một cạnh có thể mất 5 phút hoặc 20 đơn vị năng lượng.

Khi đã biết **C*** từ một phương pháp tìm kiếm tối ưu độc lập, có thể tính:

**Tỷ lệ chi phí ρ = C(π)/C***, với **C* > 0**.

- **ρ = 1**: nghiệm có chi phí tối ưu.
- **ρ > 1**: nghiệm đắt hơn tối ưu.
- **ρ = 1,25**: chi phí cao hơn tối ưu 25%.

Nếu **C*=0** (ví dụ đầu đã là đích), tỷ lệ chia trên không xác định; nên báo **chi phí tuyệt đối** hoặc chênh lệch **C − C***. Nếu không tìm thấy nghiệm, ghi **không có nghiệm được trả về**, không tự điền chi phí 0 hoặc tỷ lệ 1.

### 3.3. Thời gian tìm kiếm (search time)

**Thời gian chạy** là khoảng thời gian từ lúc bắt đầu thuật toán đến khi trả về đường đi hoặc thông báo thất bại. Với cùng đầu vào, đo bằng đồng hồ phù hợp như **time.perf_counter()** trong Python.

Trong bài, thời gian bao gồm:

- Đọc và cập nhật OPEN/CLOSED hoặc bản đồ g tốt nhất.
- Tạo các trạng thái kế tiếp và kiểm tra cạnh.
- **Tính h(n)** khi cần.
- Lưu cha và khôi phục đường đi.
- Kiểm tra điều kiện kết thúc.

Nếu một heuristic cần **tiền xử lý** để tạo bảng tra, ví dụ tính trước khoảng cách từ nhiều landmark, phải nói rõ thời gian báo cáo là **thời gian tiền xử lý + tìm kiếm** hay chỉ **thời gian truy vấn sau tiền xử lý**. Hai thước đo này hữu ích cho hai tình huống khác nhau: một truy vấn đơn lẻ và nhiều truy vấn dùng chung dữ liệu đã tính.

Đối với những lần chạy rất ngắn, nhiễu do hệ điều hành và quá trình Python có thể chiếm tỷ lệ lớn; nên lặp nhiều lần, báo **trung vị** và khi cần thêm phân vị (p90/p95) thay vì kết luận từ vài micro giây của một lần chạy.

## 4. Ví dụ tính tay: mở rộng ít hơn chưa chắc nghiệm tốt hơn

Xét đồ thị **có hướng** sau. Mọi chi phí là số dương:

~~~text
           (1)        (1)       (5)
        S ----> A --------> C --------> G
        |
        | (1)      (1)       (2)
        +------> B ----> D ----------> G
~~~

Danh sách cạnh:

| Cạnh | Chi phí |
| --- | ---: |
| S → A | 1 |
| S → B | 1 |
| A → C | 1 |
| B → D | 1 |
| C → G | 5 |
| D → G | 2 |

Có hai đường đến G:

- **S → A → C → G**: chi phí **1+1+5=7**.
- **S → B → D → G**: chi phí **1+1+2=4** (**tối ưu**).

Để so sánh rõ ràng, thống nhất A* lấy **f thấp hơn trước**, khi cùng f lấy **g lớn hơn trước**, nếu vẫn bằng nhau lấy **thứ tự được chèn**; xét cạnh của S theo thứ tự **A rồi B**. Đích được kiểm tra khi **lấy khỏi OPEN**, bỏ qua mục heap cũ, và **không tính đích vào expanded**.

Ta thử ba heuristic có giá trị được khai báo trực tiếp:

| Trạng thái n | h₀(n) | h_hướng_dẫn(n) | h_thổi_phồng(n) | h*(n) thật |
| --- | ---: | ---: | ---: | ---: |
| S | 0 | 3 | 0 | 4 |
| A | 0 | 4 | 0 | 6 |
| B | 0 | 2 | 100 | 3 |
| C | 0 | 3 | 0 | 5 |
| D | 0 | 2 | 100 | 2 |
| G | 0 | 0 | 0 | 0 |

- **h₀**: không cung cấp thông tin.
- **h_hướng_dẫn**: một heuristic **admissible và consistent** trên toàn bộ các cạnh đã liệt kê. Ví dụ tại A, **h(A)=4 ≤ c(A,C)+h(C)=1+3=4**.
- **h_thổi_phồng**: quá cao ở B và D nên **không admissible**, cố tình đánh giá nhánh tối ưu là rất đắt.

Diễn biến A* theo quy ước đã nêu:

| Heuristic | Các đỉnh được lấy khỏi OPEN theo thứ tự | Expanded (không tính G) | Chi phí nghiệm |
| --- | --- | ---: | ---: |
| **h₀** | S, A, B, C, D, G | **5** | **4** |
| **h_hướng_dẫn** | S, B, D, G | **3** | **4** |
| **h_thổi_phồng** | S, A, C, G | **3** | **7** |

Giải thích:

1. Với **h₀**, A* xét theo g nên phải mở rộng A, B, C, D trước khi lấy được G với g=4. Đường tới G với g=7 đã được phát hiện từ C nhưng được cải thiện thành g=4 khi đi qua D.
2. Với **h_hướng_dẫn**, sau S ta có **f(A)=1+4=5** và **f(B)=1+2=3**. Do đó ưu tiên B, D rồi tới G, chỉ mở rộng ba trạng thái và vẫn tìm nghiệm chi phí 4.
3. Với **h_thổi_phồng**, **f(B)=1+100=101**; nhánh A được ưu tiên và nghiệm chi phí 7 được lấy khỏi OPEN trước khi khám phá B. Ít mở rộng không đồng nghĩa tìm được đường tốt.

**Không gán thời gian chạy bằng số cố định cho bảng này**: thời gian phụ thuộc chi phí tính h, ngôn ngữ triển khai và máy thực thi. Một heuristic rẻ và một heuristic có bảng tra lớn có thể mở cùng số trạng thái nhưng mất thời gian rất khác.

Ví dụ cũng nhắc rằng số trạng thái mở rộng **không trực tiếp đo chất lượng nghiệm**. Bắt buộc báo đồng thời **expanded**, **cost** và **time**.

## 5. Thiết kế phép so sánh công bằng

### 5.1. Những yếu tố phải giữ cố định

Khi mục tiêu là **đánh giá heuristic**, phải cố định các yếu tố khác:

| Yếu tố | Yêu cầu |
| --- | --- |
| **Bài toán** | Cùng bản đồ/đồ thị, trạng thái đầu, đích, tập hành động, chi phí |
| **Thuật toán lõi** | Cùng A*, cùng cách phát hiện trạng thái lặp, cùng quy tắc reopen |
| **Điều kiện dừng** | Cùng cách xác định đã tìm thấy đích và xử lý hết thời gian/bộ nhớ |
| **Tie-breaking** | Cùng quy tắc hòa f, ví dụ ưu tiên g lớn hơn rồi thứ tự chèn |
| **Môi trường** | Cùng máy, phiên bản Python, tải hệ thống càng tương đồng càng tốt |
| **Tiền xử lý** | Cùng quy ước tính hoặc không tính chi phí xây dựng heuristic |
| **Bộ dữ liệu** | Nhiều bài toán, bao gồm trường hợp dễ/khó và có/không có đường |
| **Ngẫu nhiên** | Cố định seed cho việc sinh bài toán; không đổi seed để chỉ giữ trường hợp thuận lợi |

Nếu A* có hai cách tie-breaking khác nhau, chỉ số expanded có thể đổi đáng kể dù **cùng heuristic**. Muốn so sánh tie-breaking thì làm một thí nghiệm riêng, giữ h cố định.

### 5.2. Những heuristic nên đưa vào baseline

Trên lưới 2D **chỉ cho phép bốn hướng, mỗi bước giá 1**, ta có thể thử:

| Heuristic | Công thức | Kỳ vọng và điều kiện |
| --- | --- | --- |
| **Zero** | h(n)=0 | Baseline Dijkstra, chi phí h gần như 0 |
| **Euclidean** | căn bậc hai của (Δx²+Δy²) | Admissible và consistent với bốn hướng giá 1 |
| **Manhattan** | \|Δx\|+\|Δy\| | Admissible, consistent; không nhỏ hơn Euclidean |
| **1,5 × Manhattan** | 1,5·h_M(n) | Có thể vượt chi phí tối ưu còn lại; mất bảo đảm admissible |

Heuristic **1,5 × Manhattan** được đưa vào để khảo sát đánh đổi: nó có thể làm thuật toán mở ít trạng thái hơn và trả lời nhanh hơn, nhưng đường đi **có thể đắt hơn tối ưu**. Nếu dùng điểm **g + w·h** với **w > 1**, đó là một dạng **Weighted A***. Muốn phát biểu một bảo đảm chặn tỷ lệ chi phí, cần nêu và kiểm tra chính xác điều kiện của biến thể thuật toán đang triển khai; không tự gán bảo đảm của A* chuẩn cho mọi cách thay đổi trọng số hay điều kiện dừng.

Với hành động di chuyển khác (được đi chéo, chi phí không bằng 1, có dịch chuyển đặc biệt), phải **xây dựng lại heuristic** phù hợp. Một tên như “Manhattan” không tự chứng minh được tính admissible.

### 5.3. Báo cáo trên nhiều trường hợp

Một bản đồ duy nhất có thể tình cờ ưu ái một heuristic. Để kiểm tra khả năng khái quát hóa của kết luận, hãy chuẩn bị nhiều bài toán với:

- Kích thước không gian trạng thái khác nhau.
- Mật độ và cấu trúc vật cản khác nhau: vùng trống, hành lang hẹp, ngõ cụt.
- Độ dài đường tối ưu khác nhau.
- Những trường hợp **không có đường** để đo khả năng kết luận thất bại.
- Nếu phù hợp, nhiều vị trí start/goal trên cùng bản đồ.

Khi thống kê nhiều bài toán, nên tính **trung vị** và phân vị theo từng thước đo, báo **số trường hợp có nghiệm** và **tỷ lệ giải thành công trong giới hạn**. Đối với nghiệm thiếu hoặc timeout, không xóa kết quả khỏi báo cáo rồi chỉ lấy trung bình trên các bài dễ đã giải được.

## 6. Ví dụ Python: đo ba tiêu chí trên cùng một lưới

Ví dụ dùng **thư viện chuẩn Python** và dữ liệu giả định. Mọi trạng thái là tọa độ nguyên trong lưới **12 × 9**; bắt đầu tại **(0,4)**, đích **(11,4)**, đi bốn hướng, mỗi cạnh hợp lệ có chi phí 1. Các vật cản cố định tạo ra lối rẽ; vị trí và bộ biến đổi được giữ nguyên khi đổi heuristic.

Các giá trị thời gian, số trạng thái mở rộng và đường đi cuối cùng sẽ **do chương trình tính khi chạy**. Bài học không khẳng định trước rằng một heuristic chắc chắn thắng trên bản đồ cụ thể này.

~~~python
from collections import defaultdict
from heapq import heappop, heappush
from itertools import count
from math import hypot, inf
from statistics import median
from time import perf_counter

WIDTH, HEIGHT = 12, 9
START = (0, 4)
GOAL = (11, 4)

# Hai vách dọc có những khoảng trống, thêm vật cản giữa bản đồ.
BLOCKED = (
    {(3, y) for y in range(1, 8) if y not in (2, 6)}
    | {(7, y) for y in range(1, 8) if y not in (1, 5)}
    | {(x, 4) for x in (4, 6)}
)
MOVES = ((1, 0), (0, 1), (-1, 0), (0, -1))


def valid(p):
    x, y = p
    return (
        0 <= x < WIDTH
        and 0 <= y < HEIGHT
        and p not in BLOCKED
    )


def successors(p):
    x, y = p
    for dx, dy in MOVES:
        q = (x + dx, y + dy)
        if valid(q):
            yield q, 1  # Mỗi cạnh có chi phí thật là 1.


def h_zero(p):
    return 0.0


def h_euclidean(p):
    return hypot(p[0] - GOAL[0], p[1] - GOAL[1])


def h_manhattan(p):
    return abs(p[0] - GOAL[0]) + abs(p[1] - GOAL[1])


def h_inflated(p):
    return 1.5 * h_manhattan(p)


def astar(heuristic):
    tic = perf_counter()
    if not valid(START) or not valid(GOAL):
        raise ValueError("START hoặc GOAL không hợp lệ")

    serial = count()
    best_g = {START: 0}
    parent = {START: None}
    expanded_once = set()

    # (f, -g, thứ_tự_chèn, trạng_thái)
    # Khi f bằng nhau: ưu tiên g lớn hơn, rồi FIFO.
    heap = [
        (heuristic(START), 0, next(serial), START)
    ]

    expanded = 0
    re_expanded = 0
    generated = 0
    relaxations = 0
    h_calls = 1
    peak_open = 1

    while heap:
        f, neg_g, _, current = heappop(heap)
        g = -neg_g

        # Bỏ phần tử cũ nếu đã tìm được g tốt hơn.
        if g != best_g[current]:
            continue

        # Đích được lấy khỏi OPEN nhưng không mở rộng.
        if current == GOAL:
            path = []
            p = current
            while p is not None:
                path.append(p)
                p = parent[p]
            path.reverse()

            return {
                "cost": g,
                "path": path,
                "expanded": expanded,
                "unique_expanded": len(expanded_once),
                "re_expanded": re_expanded,
                "generated": generated,
                "relaxations": relaxations,
                "h_calls": h_calls,
                "peak_open": peak_open,
                "time_ms": (perf_counter() - tic) * 1000,
            }

        if current in expanded_once:
            re_expanded += 1
        else:
            expanded_once.add(current)
        expanded += 1

        for nxt, edge_cost in successors(current):
            generated += 1
            candidate_g = g + edge_cost
            if candidate_g < best_g.get(nxt, inf):
                best_g[nxt] = candidate_g
                parent[nxt] = current
                h_value = heuristic(nxt)
                h_calls += 1
                heappush(
                    heap,
                    (
                        candidate_g + h_value,
                        -candidate_g,
                        next(serial),
                        nxt,
                    ),
                )
                relaxations += 1
                peak_open = max(peak_open, len(heap))

    return {
        "cost": None,
        "path": None,
        "expanded": expanded,
        "unique_expanded": len(expanded_once),
        "re_expanded": re_expanded,
        "generated": generated,
        "relaxations": relaxations,
        "h_calls": h_calls,
        "peak_open": peak_open,
        "time_ms": (perf_counter() - tic) * 1000,
    }


HEURISTICS = {
    "Zero": h_zero,
    "Euclidean": h_euclidean,
    "Manhattan": h_manhattan,
    "1.5 x Manhattan": h_inflated,
}

# Baseline h=0 dùng để tính chi phí tối ưu C*.
baseline = astar(h_zero)
optimal_cost = baseline["cost"]
assert optimal_cost is not None, "Ví dụ này cần có đường tới đích"

print("C* =", optimal_cost)
print("Heuristic | expanded | cost | cost/C* | median ms")

for name, h in HEURISTICS.items():
    # Một lượt làm nóng để giảm nhiễu lần gọi đầu.
    _ = astar(h)
    trials = [astar(h) for _ in range(21)]
    first = trials[0]
    elapsed_median = median(r["time_ms"] for r in trials)

    ratio = (
        first["cost"] / optimal_cost
        if first["cost"] is not None and optimal_cost > 0
        else None
    )
    ratio_text = f"{ratio:.3f}" if ratio is not None else "N/A"

    print(
        f"{name:>17} | {first['expanded']:>8} | "
        f"{str(first['cost']):>4} | {ratio_text:>7} | "
        f"{elapsed_median:.3f}"
    )

    print(
        "  unique=", first["unique_expanded"],
        "generated=", first["generated"],
        "relaxations=", first["relaxations"],
        "re-expanded=", first["re_expanded"],
        "h calls=", first["h_calls"],
        "peak OPEN=", first["peak_open"],
    )

    # Đảm bảo đường trả về thực sự là các bước hợp lệ.
    path = first["path"]
    if path is not None:
        assert path[0] == START and path[-1] == GOAL
        assert all(
            any(nxt == b for nxt, _ in successors(a))
            for a, b in zip(path, path[1:])
        )
        assert first["cost"] == len(path) - 1
~~~

### 6.1. Kết quả cần đọc như thế nào?

Chương trình in một bảng:

~~~text
C* = <chi phí tối ưu tính được>
Heuristic | expanded | cost | cost/C* | median ms
...
~~~

Các giá trị trong dấu **<...>** là chỗ để điền từ kết quả chạy, không phải kết quả mẫu đã đo. Mỗi dòng cho biết:

- **Expanded:** số lần thực sự duyệt cạnh từ một trạng thái.
- **Cost:** chi phí thật của đường A* trả về.
- **Cost/C*:** tỷ lệ so với baseline tối ưu.
- **Median ms:** trung vị thời gian từ 21 lần chạy cùng heuristic.

Lần chạy được thực hiện với cùng bản đồ và quy tắc hòa điểm; số expanded và cost **nên ổn định** qua các lần thử vì không có yếu tố ngẫu nhiên trong thuật toán. Thời gian có thể dao động. Việc dùng **thời gian thực** thay vì suy thời gian từ expanded giúp nhận ra chi phí tính heuristic và quản lý hàng đợi.

### 6.2. Giải thích các quyết định cài đặt

**Không đóng cứng trạng thái đã mở rộng.** Mã cho phép cập nhật g nếu tìm được đường rẻ hơn và mở lại trạng thái. Đây là lựa chọn an toàn khi khảo sát heuristic có thể **không consistent**. Với heuristic consistent như Manhattan trên lưới đã nêu, không cần reopen để bảo đảm A* tối ưu, nhưng giữ một quy tắc quản lý thống nhất giúp phép so sánh rõ ràng hơn.

**Dùng -g để hòa điểm.** Khi hai trạng thái có cùng f, mã ưu tiên g lớn hơn. Một cách hòa điểm khác, ví dụ ưu tiên g nhỏ, có thể làm expanded đổi rất nhiều. Đây là **một phần giao thức thử nghiệm**, không phải tính chất tự nhiên của heuristic.

**Bỏ mục heap cũ.** Khi tìm được một g tốt hơn cho cùng trạng thái, heap có thể vẫn chứa mục cũ. Lệnh kiểm tra **g != best_g[current]** bỏ qua mục cũ mà không tăng expanded. Vì chi phí trong ví dụ là số nguyên, phép so sánh bằng chính xác là phù hợp; với chi phí số thực, nên cân nhắc thiết kế lưu phiên bản trạng thái để tránh các vấn đề so sánh do sai số dấu phẩy động.

**Không dùng h để chấm chi phí nghiệm.** Kết quả cost chính là g tại đích, tổng chi phí cạnh thực. Mã cũng kiểm tra rằng đường đi toàn bước hợp lệ, bắt đầu và kết thúc đúng, cost bằng số cạnh vì mỗi cạnh giá 1.

**Không tính thời gian xây dựng map vào time_ms.** Mỗi lần chạy chỉ đo A* và phép tính heuristic đã định nghĩa. Đây là lựa chọn có chủ ý vì bản đồ giống nhau cho mọi heuristic. Nếu một heuristic tính sẵn bảng tra, ta phải bổ sung thời gian dựng bảng vào số liệu tương ứng hoặc báo riêng **preprocessing_ms** và **query_ms**.

### 6.3. Khi nào Manhattan có thể tốt hơn Euclidean?

Trong lưới bốn hướng giá 1:

**h_M(n) ≥ h_E(n)** ở mọi trạng thái, vì **|Δx|+|Δy| ≥ √(Δx²+Δy²)**.

Cả hai là cận dưới hợp lệ của chi phí còn lại. Manhattan thường định hướng tốt hơn vì ước lượng sát với số bước tối thiểu **khi không có vật cản**. Tuy nhiên:

- Vật cản có thể buộc đi vòng và cả hai vẫn đánh giá thấp đáng kể.
- Cùng f có nhiều đỉnh nên số expanded còn chịu ảnh hưởng tie-breaking.
- Một heuristic tính nhiều phép toán có thể mất thời gian hơn nếu phần tiết kiệm mở rộng quá nhỏ.

Kết luận tốt là kết luận **dựa trên bảng thực nghiệm và giả định cụ thể**, không chỉ từ tên heuristic.

## 7. Đọc kết quả và quyết định dựa trên ba tiêu chí

Giả sử cùng một bộ bài toán, ta có số đo **minh họa** sau (không phải kết quả đã chạy từ mã mục 6):

| Phương án | Expanded | Chi phí nghiệm | Thời gian |
| --- | ---: | ---: | ---: |
| **A — baseline** | 1.000 | 24 | 50 ms |
| **B — heuristic mạnh, tính đắt** | 300 | 24 | 90 ms |
| **C — ưu tiên tốc độ** | 100 | 30 | 20 ms |

Biết **C*=24**, các nhận xét được suy ra:

- Phương án B mở rộng ít hơn A **70%**, nhưng thời gian dài hơn A **80%**: 90/50 − 1 = 0,8. Lý do có thể do tính heuristic, nhưng **chỉ từ bảng này chưa thể kết luận nguyên nhân**; cần đo thời gian thành phần.
- A và B đều trả nghiệm chi phí 24, tức **C/C*=1**.
- C nhanh nhất và mở ít trạng thái nhất, nhưng có **C/C*=30/24=1,25**, cao hơn tối ưu **25%**.
- Không có phương án nào tốt nhất theo **cả ba** tiêu chí.

### 7.1. Tiêu chí lựa chọn tùy yêu cầu nghiệp vụ

**Nếu yêu cầu nghiệm tối ưu là ràng buộc cứng:** Loại phương án C trong ví dụ, chọn giữa A và B theo thời gian, bộ nhớ và độ ổn định; A chạy nhanh hơn ở số liệu minh họa.

**Nếu chấp nhận nghiệm cao hơn tối ưu tối đa 30% và ưu tiên thời gian:** C có thể phù hợp **trên dữ liệu thí nghiệm** vì 25% nằm trong ngưỡng. Nhưng phải kiểm tra nhiều trường hợp khác và xác minh yêu cầu ràng buộc cứng; một vài lần chạy đạt ngưỡng không phải bảo đảm thuật toán luôn đạt ngưỡng.

**Nếu bộ nhớ là ràng buộc chính:** Expanded chưa đủ để quyết định. Cần đo **peak OPEN**, lượng bộ nhớ thực và khả năng giải hết bài toán trong giới hạn RAM.

Một phương án được xem là **Pareto-dominated** khi tồn tại phương án khác không tệ hơn ở mọi tiêu chí cần tối thiểu hóa và tốt hơn ít nhất một tiêu chí. Với ba số đo trên, mỗi phương án có một lợi thế riêng; người thiết kế phải xác định ràng buộc ưu tiên trước khi kết luận chọn heuristic nào.

### 7.2. Khi h đắt, đo sâu hơn vào chi phí tính toán

Số expanded giảm không nhất thiết tương ứng số lần gọi h giảm cùng tỷ lệ. Trong một triển khai, h có thể được gọi cho mỗi **trạng thái được sinh**, mỗi **lần cải thiện g**, hoặc tái sử dụng từ cache.

Nếu muốn giải thích nguyên nhân tốn thời gian, hãy bổ sung:

- **Số lần tính h (h_calls)**.
- **Tổng thời gian tính h** hoặc thời gian trung bình trên mỗi lần gọi.
- **Thời gian quản lý heap** và sinh successor nếu chiếm tỷ trọng lớn.
- **Chi phí tiền xử lý** và khả năng tái sử dụng cho nhiều truy vấn.

Ví dụ, A mở rộng 1.000 trạng thái với h rất rẻ, B mở rộng 300 nhưng mỗi lần gọi h phải chạy một mô hình học máy tốn nhiều thời gian. Không thể đoán B nhanh hơn nếu chưa tính chi phí suy luận từ mô hình đó.

## 8. Cách báo cáo thí nghiệm có thể tái lập

Một báo cáo tốt cần có ít nhất:

1. **Bối cảnh bài toán:** đồ thị hoặc cách sinh trường hợp, hành động, chi phí, start/goal, tỉ lệ bài có nghiệm.
2. **Thuật toán:** phiên bản A*, cách quản lý trạng thái lặp, hỗ trợ reopen, điều kiện dừng, tie-breaking.
3. **Heuristic:** công thức hoặc bộ ước lượng, giá trị tại goal, bằng chứng hoặc điều kiện admissible/consistent nếu dùng các bảo đảm tối ưu.
4. **Môi trường:** Python, CPU, phiên bản thư viện nếu có, quy ước warm-up và số lần đo.
5. **Định nghĩa chỉ số:** expanded có tính đích không, generated tính theo cạnh hay trạng thái, time có tính tiền xử lý không.
6. **Kết quả:** cost, cost/C*, expanded, generated, time trung vị, phân vị thời gian, peak OPEN và tỉ lệ giải thành công.
7. **Giới hạn:** bài toán chọn mẫu, nhiễu đo thời gian, trường hợp vượt giới hạn, thay đổi phân phối bài toán.

Có thể bổ sung bảng tổng hợp theo từng nhóm độ khó:

| Nhóm bài toán | Số bài | Heuristic | Expanded trung vị | Cost/C* trung vị | Time trung vị | Tỉ lệ tìm được nghiệm |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Bản đồ trống | … | … | … | … | … | … |
| Hành lang hẹp | … | … | … | … | … | … |
| Nhiều ngõ cụt | … | … | … | … | … | … |
| Không có đường | … | … | … | Không xác định | … | … |

Với hàng **không có đường**, tỷ lệ C/C* không xác định vì không tồn tại chi phí nghiệm hữu hạn. Cần ghi “không áp dụng” và báo thời gian/tài nguyên cho đến khi thuật toán kết luận không có nghiệm hoặc bị dừng bởi giới hạn.

Khi dùng heuristic **học từ dữ liệu**, hãy dành tập bài toán riêng cho kiểm tra. Không nên tinh chỉnh heuristic bằng nhiều lần xem kết quả trên chính tập test rồi tuyên bố nó khái quát hóa tốt. Ngoài chất lượng tìm kiếm, cần đánh giá sai số dự đoán heuristic trên nhiều tình huống và ảnh hưởng của việc đánh giá quá mức đến tối ưu nghiệm.

## 9. Những lỗi thường gặp khi so sánh heuristic

| Lỗi | Vì sao kết luận sai | Cách khắc phục |
| --- | --- | --- |
| Đếm cả mục heap cũ là expanded | Thổi phồng số mở rộng ở triển khai có nhiều cập nhật g | Chỉ đếm khi thực sự duyệt successor; báo stale pop riêng nếu cần |
| Một thuật toán đếm đích, thuật toán khác không | Chênh số trạng thái dù cùng hành vi | Quy định từ đầu và giữ thống nhất |
| Đổi tie-breaking khi đổi h | Không biết hiệu quả đến từ heuristic hay quy tắc hòa điểm | Giữ cố định cả thuật toán và thứ tự ưu tiên |
| Báo g+h ở đích là chi phí nghiệm khi h(goal)≠0 | Không phản ánh chi phí thật | Đo tổng chi phí cạnh g và chuẩn hóa h(goal)=0 khi dùng A* chuẩn |
| Gọi heuristic “mạnh” là luôn tối ưu | Heuristic có thể đánh giá quá mức | Kiểm tra admissible, consistent và điều kiện thuật toán |
| Chỉ so sánh số expanded | Bỏ qua thời gian tính h, chất lượng nghiệm và RAM | Báo expanded, cost, time; bổ sung generated và bộ nhớ |
| So sánh nghiệm theo số bước khi cạnh có trọng số | Đường ngắn bước chưa chắc rẻ | Cộng chi phí thật từng cạnh |
| Bỏ chi phí xây dựng bảng tra của h | Ưu ái heuristic có tiền xử lý đắt | Báo thời gian xây dựng và truy vấn riêng hoặc tính tổng |
| Báo một lần chạy duy nhất | Thời gian nhiễu, bản đồ có thể thiên lệch | Lặp nhiều lần trên nhiều bài, báo trung vị và phân vị |
| Chỉ giữ các bài toán giải thành công | Thiên lệch kết quả về nhóm dễ | Báo success rate, timeout và failure |
| Lấy C* từ một thuật toán chưa bảo đảm tối ưu | Tính tỷ lệ cost/C* sai | Xác minh baseline tối ưu như UCS/Dijkstra khi điều kiện áp dụng |
| Hệ thống thực thay đổi thời gian di chuyển nhưng h vẫn tính bằng số ô | Ước lượng không tương thích hàm chi phí | Thiết kế h theo **đơn vị và mô hình chi phí thực** |

## 10. Bài tập tự luyện

### Bài 1 — Đọc kết quả benchmark

Một thử nghiệm cùng thuật toán A* và cùng tập bài toán cho kết quả:

| Heuristic | Expanded | Cost | Thời gian |
| --- | ---: | ---: | ---: |
| H₀ | 800 | 20 | 40 ms |
| H₁ | 200 | 20 | 70 ms |
| H₂ | 100 | 25 | 18 ms |

Giả sử đã chứng minh **C*=20**.

a. Heuristic nào mở rộng ít trạng thái nhất?  
b. H₁ giảm expanded bao nhiêu phần trăm so với H₀? Nhưng tăng thời gian bao nhiêu phần trăm?  
c. Tỷ lệ **cost/C*** của H₂ là bao nhiêu?  
d. Nếu bài toán bắt buộc tối ưu chi phí, phương án nào trong ba phương án có thể được chọn theo kết quả này?

### Bài 2 — Chọn heuristic có bảo đảm

Trên lưới đi **bốn hướng, mỗi bước giá 1**, xét:

- h_A = 0;
- h_B = Euclidean;
- h_C = Manhattan;
- h_D = 2 × Manhattan.

a. Trong bốn công thức trên, công thức nào **luôn admissible** theo mô hình đã nêu?  
b. Với một trạng thái lệch đích **3 cột và 4 hàng**, tính giá trị từng heuristic.  
c. Nếu **Manhattan = 7**, đường thực ngắn nhất có thể dài 9 bước do vật cản, h_D = 14 có admissible tại trạng thái đó không?

### Bài 3 — Đếm expanded theo quy ước

Một lượt A* lần lượt lấy khỏi heap các mục:

~~~text
S (hợp lệ, mở rộng)
A (hợp lệ, mở rộng)
B (mục cũ, bị bỏ qua)
C (hợp lệ, mở rộng)
A (đường mới tốt hơn, mở rộng lại)
G (đích, dừng ngay)
~~~

Theo quy ước bài học, xác định:

a. Tổng expanded.  
b. Unique expanded.  
c. Số lần re-expansion.  
d. Có tính lần lấy G vào expanded không?

### Bài 4 — Thiết kế thí nghiệm

Một nhóm muốn so sánh hai heuristic: h_ngắn tính gần như tức thời và h_học dùng mô hình dự đoán lớn. Nhóm đang dự định:

- Chạy h_ngắn trên bản đồ dễ, h_học trên bản đồ khó.
- Tính thời gian h_học mà bỏ qua thời gian nạp mô hình.
- Thử 30 cấu hình trên tập test rồi chỉ công bố cấu hình tốt nhất.

Hãy chỉ ra ít nhất ba điểm không công bằng hoặc gây thiên lệch và đề xuất cách sửa.

### Bài 5 — Mức độ tối ưu và quyết định triển khai

Giả sử hệ thống giao hàng yêu cầu đường đi không vượt **10%** chi phí tối ưu trong mọi trường hợp. Một heuristic chưa được chứng minh admissible có median cost/C*=1,03 trên 500 bản đồ, nhưng có một bản đồ cho cost/C*=1,40.

a. Có đủ cơ sở khẳng định heuristic đáp ứng ràng buộc “trong mọi trường hợp” không?  
b. Vì sao báo cáo chỉ trung vị là chưa đủ?  
c. Nêu một hướng thay đổi thuật toán hoặc giao thức kiểm thử nếu tối ưu hay giới hạn chi phí là điều kiện bắt buộc.

---

## 11. Đáp án tự đối chiếu

**Bài 1.**

- a. **H₂** mở rộng ít nhất, chỉ **100** trạng thái.
- b. H₁ giảm expanded **(800−200)/800 = 75%**; thời gian tăng **(70−40)/40 = 75%**.
- c. H₂ có **cost/C* = 25/20 = 1,25**, đắt hơn tối ưu **25%**.
- d. H₀ và H₁ đều cho chi phí tối ưu 20 trên dữ liệu đã đo; H₂ không đáp ứng điều kiện. Nếu cần chọn giữa H₀ và H₁ theo **thời gian của bảng**, H₀ nhanh hơn; nếu ưu tiên giảm mở rộng/bộ nhớ thì cần đo thêm dữ liệu bộ nhớ trước khi kết luận.

**Bài 2.**

- a. **h_A, h_B, h_C** admissible trên lưới 4 hướng, cạnh giá 1. **h_D** có thể đánh giá quá mức nên không admissible nói chung.
- b. **h_A=0; h_B=√(3²+4²)=5; h_C=3+4=7; h_D=14**.
- c. **Không**. Vì **h_D=14 > h*=9**, nó vi phạm điều kiện không vượt chi phí tối ưu.

**Bài 3.**

- a. Expanded **4** lượt: S, A, C và A mở rộng lại.
- b. Unique expanded **3** trạng thái: {S,A,C}.
- c. Có **1** lần re-expansion.
- d. **Không**, vì dừng tại G trước khi duyệt successor theo quy ước bài.

**Bài 4.**

- Dùng **cùng tập bản đồ, trạng thái đầu và đích** cho cả hai h, nếu không khác biệt có thể do độ khó.
- Nêu rõ thời gian đo có gồm **nạp mô hình/tiền xử lý** hay không; nếu có chi phí một lần, báo **khởi tạo** và **truy vấn** riêng để phản ánh số lượt dùng thực tế.
- Không chọn cấu hình theo **tập test**; tách train/validation/test hoặc dùng thiết kế kiểm định phù hợp, chỉ đánh giá test độc lập sau khi chốt cấu hình.
- Nên giữ cố định A*, tie-breaking, giới hạn thời gian/bộ nhớ, cùng môi trường và báo phân bố kết quả trên nhiều bài.

**Bài 5.**

- a. **Không**, vì bản đồ có cost/C*=1,40 vượt ngưỡng 1,10.
- b. Trung vị 1,03 che mất trường hợp sai lệch lớn; ràng buộc “mọi trường hợp” cần bảo đảm thuật toán hoặc kiểm chứng mọi trường hợp thuộc phạm vi được tuyên bố, không thể suy ra từ thống kê của một mẫu hữu hạn.
- c. Có thể chọn **A* với heuristic admissible và triển khai bảo đảm tối ưu**, hoặc chọn một biến thể tìm kiếm có **giới hạn sai lệch được chứng minh** theo điều kiện bài toán. Sau đó kiểm tra chi phí nghiệm và các ràng buộc trên bộ thử đại diện, bao gồm trường hợp khó và ngõ cụt.

## 12. Ghi nhớ

- **Expanded** đo công sức khám phá; phải định nghĩa cách đếm trạng thái đích, trạng thái cũ và mở rộng lại.
- **Solution cost** là tổng **chi phí cạnh thật** trên đường được trả về; dùng **C/C*** khi C*>0 để đánh giá mức sai lệch so với tối ưu.
- **Search time** là thời gian thực thi, cần phản ánh cả chi phí tính h và nêu rõ có tính tiền xử lý hay không.
- **Admissible và consistent** liên quan đến bảo đảm tối ưu của A*; heuristic “có vẻ hướng đúng” chưa đủ để khẳng định những tính chất này.
- Một heuristic tốt theo **một** tiêu chí có thể kém theo tiêu chí khác; đánh giá dựa trên **bảng nhiều thước đo và yêu cầu nghiệp vụ**.
- Thí nghiệm phải giữ nguyên đồ thị, thuật toán, tie-breaking, cách quản lý trạng thái và điều kiện dừng; dùng nhiều trường hợp và nhiều lần đo để tránh kết luận lệch.

Câu hỏi quan trọng khi chọn heuristic không chỉ là **“mở rộng ít hơn bao nhiêu trạng thái?”**, mà còn là **“đường đi được tìm có chi phí gì, tổng thời gian có giảm không, và kết luận ấy có còn đúng trên những bài toán chưa dùng để lựa chọn heuristic không?”**
