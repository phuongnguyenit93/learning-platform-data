# Biểu diễn bài toán bằng trạng thái, phép chuyển và chi phí đường đi

## 1. Vì sao cần mô hình hóa trước khi tìm kiếm?

Một robot kho cần tìm đường từ vị trí nhận hàng đến khu giao hàng, nhưng không được xuyên qua kệ hàng. Câu hỏi “đi thế nào?” nghe đơn giản, song muốn dùng thuật toán tìm kiếm phải xác định chính xác:

- Robot đang ở **trạng thái** nào?
- Từ trạng thái đó được thực hiện những **hành động** nào?
- Mỗi hành động tạo ra **trạng thái kế tiếp** nào?
- Khi nào được xem là **đã đạt đích**?
- Chi phí mỗi hành động và **tổng chi phí đường đi** được tính ra sao?

Trong chương **Tìm kiếm cơ bản** của mô-đun **AI_MACHINE_LEARNING**, biểu diễn bài toán là cầu nối từ yêu cầu thực tế đến một mô hình máy tính có thể giải được. Mục tiêu rộng của mô-đun là chuyển các bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình học máy cổ điển và phân tích sai số cùng khả năng khái quát hóa. Bài này tập trung vào nhánh **tìm kiếm**, đặc biệt là cách xây dựng mô hình trước khi chọn thuật toán.

Sau bài học, bạn có thể xác định đầy đủ sáu thành phần của bài toán tìm kiếm; phân biệt trạng thái, nút tìm kiếm và đường đi; tính chi phí tích lũy; giải thích vì sao ít bước nhất có thể khác rẻ nhất; và nhận diện lỗi thường gặp khi đặc tả bài toán.

## 2. Sáu thành phần của bài toán tìm kiếm

Với môi trường xác định, bài toán tìm kiếm có thể được mô tả bằng:

\[
\mathcal P=(\mathcal S,s_0,\mathcal A,T,\mathrm{Goal},c).
\]

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| \(\mathcal S\) | Không gian trạng thái | Những cấu hình nào của bài toán có thể được biểu diễn? |
| \(s_0\in\mathcal S\) | Trạng thái ban đầu | Xuất phát từ đâu? |
| \(\mathcal A(s)\) | Hành động hợp lệ tại trạng thái \(s\) | Tại đây được thực hiện những thao tác nào? |
| \(T(s,a)\) | Hàm chuyển sang trạng thái kế tiếp | Làm hành động \(a\) ở \(s\) thì đến đâu? |
| \(\mathrm{Goal}(s)\) | Hàm kiểm tra trạng thái đích | Đã hoàn thành yêu cầu chưa? |
| \(c(s,a,s')\) | Chi phí của một phép chuyển | Bước từ \(s\) qua hành động \(a\) tới \(s'\) tốn bao nhiêu? |

Hàm \(\mathcal A(s)\) là **tập các hành động khả thi ở trạng thái đó**, không nhất thiết giống nhau cho mọi \(s\). Trong mô hình xác định, \(T(s,a)\) cho ra duy nhất một trạng thái. Nếu hành động có thể thất bại hoặc dẫn tới nhiều kết quả ngẫu nhiên, mô hình này phải được mở rộng, chẳng hạn bằng chuyển trạng thái có xác suất.

Một **lời giải** là dãy hành động hợp lệ:

\[
\pi=(a_0,a_1,\ldots,a_{k-1}),
\]

tạo ra chuỗi trạng thái:

\[
s_0\xrightarrow{a_0}s_1\xrightarrow{a_1}\cdots
\xrightarrow{a_{k-1}}s_k,
\]

trong đó \(s_{i+1}=T(s_i,a_i)\) và \(\mathrm{Goal}(s_k)=\text{true}\).

Nếu chi phí bước có thể cộng dồn, ta định nghĩa **chi phí đường đi**:

\[
g(\pi)=\sum_{i=0}^{k-1}c(s_i,a_i,s_{i+1}).
\]

Bài toán chỉ yêu cầu **tìm một đường đi đến đích** khác với bài toán tối ưu:

\[
\pi^\ast\in\arg\min_{\pi:\mathrm{Goal}(s_k)}
g(\pi).
\]

Một lời giải hợp lệ chưa chắc là lời giải tốt nhất. Trước khi giải, phải chốt yêu cầu là “đi được”, “ít bước nhất” hay “tổng chi phí nhỏ nhất”.

### 2.1. Giới hạn của mô hình đơn giản

Đặc tả trên phù hợp khi trạng thái đủ thông tin để xác định hành động, kết quả hành động và chi phí tương lai. Nó còn giả định chi phí đường đi là tổng của các chi phí bước. Nếu cần cân nhắc xác suất thành công, rủi ro không cộng dồn, biến động thời gian, nhiều mục tiêu hoặc tác động từ đối thủ, phải mở rộng mô hình thay vì lặng lẽ áp dụng giả định sai.

## 3. Thiết kế trạng thái đủ thông tin và không dư thừa

### 3.1. Trạng thái thể hiện điều gì?

**Trạng thái** là biểu diễn những thông tin cần để quyết định bước tiếp theo, xác định kết quả chuyển, tính chi phí và kiểm tra đích.

Trên lưới không có pin hay ràng buộc khác, vị trí robot \((r,c)\) có thể là đủ. Nếu robot chỉ được đi khi còn pin, trạng thái cần thêm mức pin:

\[
s=(r,c,b).
\]

Hai cấu hình có cùng tọa độ nhưng khác \(b\) có thể dẫn đến tập hành động khác nhau, nên **không được coi là một trạng thái**.

Tương tự, khi giao hàng cho nhiều khách, chỉ lưu vị trí không cho biết khách nào đã được giao. Một biểu diễn thích hợp là:

\[
s=(\text{vị trí},\text{tập khách đã phục vụ}).
\]

Đây là tinh thần của **tính chất Markov**: khi biết trạng thái hiện tại, những thông tin cần thiết để xác định bước tương lai đã nằm trong trạng thái và quy tắc chuyển. Nếu lịch sử còn ảnh hưởng tương lai, cần tóm tắt phần lịch sử liên quan vào trạng thái.

### 3.2. Không nên sao chép dữ liệu bất biến vào mỗi trạng thái

Nếu bản đồ không đổi, ta có thể giữ bản đồ làm **dữ liệu cố định của bài toán**, còn trạng thái robot chỉ chứa vị trí, pin hoặc những thuộc tính thực sự thay đổi. Một trạng thái lưu thừa quá nhiều thông tin sẽ tạo ra không gian tìm kiếm lớn mà không cải thiện độ chính xác.

| Bài toán | Biểu diễn trạng thái gợi ý | Lý do |
| --- | --- | --- |
| Mê cung tĩnh | \((r,c)\) | Vị trí đủ để xác định bước đi. |
| Robot còn pin | \((r,c,b)\) | Mức pin ảnh hưởng hành động. |
| Hút bụi hai phòng | \((p,d_A,d_B)\) | Cần biết phòng nào còn bẩn. |
| Giao nhiều đơn hàng | \((p,D)\) với \(D\) là tập đơn đã giao | Điều kiện đích và bước tiếp theo phụ thuộc đơn đã giao. |
| Đường có thời gian chạy thay đổi theo giờ | \((p,t)\) | Chi phí đi tiếp phụ thuộc giờ xuất phát. |

### 3.3. Định danh trạng thái và dạng chuẩn

Thuật toán phải so sánh được hai trạng thái. Ví dụ, tập các khách đã giao \(\{A,B\}\) và \(\{B,A\}\) về bản chất giống nhau. Nếu mã hóa chúng bằng danh sách mà thứ tự lại bị coi là khác nhau, thuật toán tạo ra nhiều nút trùng ý nghĩa.

Nên sử dụng dạng biểu diễn chuẩn: tuple cho tọa độ/pin; frozenset cho tập phần tử không phân biệt thứ tự; chuỗi hoặc mã số cho các trạm. Chỉ được gộp hai trạng thái nếu chúng thực sự tương đương đối với **mọi hành động, chi phí và điều kiện đích còn lại**.

## 4. Hành động, phép chuyển và bất biến

### 4.1. Hàm chuyển và hàm sinh láng giềng

Với robot đi trên lưới, tập hành động ứng viên là lên, xuống, trái, phải. Tại một ô cụ thể, đi ra ngoài bản đồ hoặc xuyên vật cản phải được loại bỏ.

Có thể viết:

\[
\mathcal A(s)=\{a\mid\mathrm{precondition}(s,a)\},
\]

\[
T(s,a)=s'\quad\text{nếu }a\in\mathcal A(s).
\]

- **Tiền điều kiện**: điều kiện để hành động hợp lệ.
- **Hiệu ứng**: những thuộc tính trạng thái thay đổi sau hành động.
- **Bất biến**: điều luôn đúng sau mọi phép chuyển, ví dụ robot không nằm trong ô cấm, mức pin không âm.

Trong cài đặt, ta thường dùng hàm sinh trạng thái kế tiếp:

\[
\mathrm{successors}(s)=
\{(a,s',c(s,a,s'))\mid a\in\mathcal A(s),\
s'=T(s,a)\}.
\]

Không nhất thiết phải xây sẵn toàn bộ không gian trạng thái; khi thuật toán mở rộng một trạng thái, nó mới gọi hàm này để lấy các bước tiếp theo.

### 4.2. Ví dụ robot trên lưới

Lưới có 3 hàng và 3 cột; tọa độ bắt đầu từ 0, vật cản tại \((1,1)\), robot ở \((0,1)\):

| Hành động | Ô dự kiến | Kết luận |
| --- | --- | --- |
| Lên | \((-1,1)\) | Không hợp lệ: ngoài bản đồ |
| Xuống | \((1,1)\) | Không hợp lệ: vật cản |
| Trái | \((0,0)\) | Hợp lệ |
| Phải | \((0,2)\) | Hợp lệ |

Nếu mỗi bước có chi phí 1, trạng thái \((0,1)\) sinh ra đúng hai trạng thái kế tiếp với chi phí 1. Mô hình phải kiểm tra điều kiện hợp lệ **trước khi thêm phép chuyển**, nếu không thuật toán có thể trả về đường đi không thể thực thi.

### 4.3. Đích có thể là một tập trạng thái

Với bài toán tìm đường, \(\mathrm{Goal}(s)\) có thể là điều kiện “vị trí là điểm G”. Với bài toán dọn phòng, đích có thể là “tất cả phòng đã sạch”, không cần quan tâm robot đang đứng ở đâu:

\[
\mathrm{Goal}(p,d_A,d_B)\iff d_A=0\land d_B=0.
\]

Vì vậy, hàm kiểm tra đích có thể nhận **nhiều trạng thái khác nhau**, thay vì so sánh với một chuỗi hoặc tọa độ đích cố định.

## 5. Phân biệt không gian trạng thái, đồ thị và cây tìm kiếm

| Khái niệm | Ý nghĩa | Đặc điểm |
| --- | --- | --- |
| **Không gian trạng thái** | Tập những cấu hình có thể biểu diễn hoặc đạt được từ ban đầu | Có thể hữu hạn, rất lớn hoặc vô hạn. |
| **Đồ thị trạng thái** | Đỉnh là trạng thái; cạnh/cung là phép chuyển hợp lệ | Một đỉnh có thể được đến từ nhiều đường, có thể có chu trình. |
| **Cây tìm kiếm** | Nút là một đường đi được tạo bằng quá trình mở rộng | Cùng một trạng thái có thể xuất hiện ở nhiều nút. |
| **Đường đi** | Chuỗi các trạng thái/hành động từ đầu đến một nút | Có độ sâu, chi phí và chuỗi nút cha cụ thể. |

Xem đồ thị có các cạnh và chi phí sau. Mũi tên biểu diễn các phép chuyển được phép:

~~~mermaid
flowchart LR
    S["S — xuất phát"] -->|"2"| A["A"]
    S -->|"3"| B["B"]
    A -->|"2"| C["C"]
    B -->|"2"| C
    A -->|"8"| G["G — đích"]
    C -->|"2"| G
~~~

Trạng thái \(C\) có thể đạt qua \(S\to A\to C\) với chi phí \(2+2=4\), hoặc qua \(S\to B\to C\) với chi phí \(3+2=5\). Đó là **hai nút tìm kiếm khác nhau cùng chứa trạng thái \(C\)**.

Một nút tìm kiếm thường chứa:

\[
n=(s,\mathrm{parent},a,g,\mathrm{depth}),
\]

trong đó \(s\) là trạng thái, \(\mathrm{parent}\) là nút cha, \(a\) là hành động vừa thực hiện, \(g\) là chi phí đi từ đầu đến nút và \(\mathrm{depth}\) là số bước.

**Lưu ý:** Chi phí \(g\) thuộc **đường đi tới trạng thái**, không phải đặc trưng nội tại của trạng thái. Nếu bỏ qua mọi đường đến \(C\) sau lần đầu thấy \(C\), thuật toán có thể đánh mất đường có chi phí thấp hơn.

### 5.1. Chu trình và lặp trạng thái

Nếu có thể đi ngược lại từ \(A\) về \(S\), thuật toán có thể sinh \(S\to A\to S\to A\to\cdots\). Vì vậy cần kiểm soát trạng thái lặp.

- Với **BFS** và các bước có cùng chi phí, thường có thể đánh dấu trạng thái khi đưa vào hàng đợi để tìm đường ít bước nhất.
- Với **uniform-cost search (UCS)**, cần theo dõi **chi phí tốt nhất đã biết** đến từng trạng thái và cập nhật nếu tìm được đường rẻ hơn.
- Với tìm kiếm có trạng thái chứa nguồn lực hoặc thời gian, \((A,\text{pin}=5)\) và \((A,\text{pin}=2)\) là hai trạng thái khác nhau; không được gộp chỉ vì cùng vị trí.

Việc chống lặp phải tôn trọng biểu diễn trạng thái và mục tiêu tối ưu, không chỉ dựa trên vị trí nhìn thấy.

## 6. Chi phí bước và chi phí đường đi

### 6.1. Chi phí có thể là gì?

Chi phí có thể đại diện cho số thao tác, thời gian, năng lượng, tiền hoặc một đại lượng rủi ro đã được định nghĩa. Các phép cộng phải có **đơn vị thống nhất**. Không thể cộng trực tiếp “3 phút + 2 kWh” và xem đó là một chi phí có ý nghĩa.

Nếu có nhiều tiêu chí, một cách là đặt hàm trọng số được giải thích rõ:

\[
c=\alpha\cdot\text{thời gian chuẩn hóa}
+\beta\cdot\text{năng lượng chuẩn hóa}.
\]

Một cách khác là tối thiểu thời gian với ràng buộc năng lượng không vượt ngân sách. Mỗi lựa chọn phản ánh một yêu cầu nghiệp vụ **khác nhau**.

### 6.2. Chi phí cộng dồn

Với đường đi \(p=(s_0,\ldots,s_k)\):

\[
g(p)=\sum_{i=0}^{k-1}c(s_i,s_{i+1}).
\]

Nếu \(g(s_0)=0\), khi xét phép chuyển từ \(s\) sang \(s'\), ta tính:

\[
g_{\mathrm{candidate}}(s')=g(s)+c(s,s').
\]

Đây là **chi phí của một đường ứng viên**, chưa chắc là chi phí tốt nhất tới \(s'\). Nếu trước đó đã có đường rẻ hơn, không cần thay đường tốt bằng đường xấu.

Với đồ thị ở mục 5:

| Đường đi | Số bước | Tổng chi phí |
| --- | ---: | ---: |
| \(S\to A\to G\) | 2 | \(2+8=10\) |
| \(S\to B\to C\to G\) | 3 | \(3+2+2=7\) |
| \(S\to A\to C\to G\) | 3 | \(2+2+2=6\) |

**Đường ít bước nhất** là \(S\to A\to G\) nhưng **đường chi phí nhỏ nhất** là \(S\to A\to C\to G\).

Nếu tất cả các bước có chi phí bằng 1, tối thiểu số bước tương đương tối thiểu tổng chi phí, nên BFS phù hợp. Nếu các chi phí không âm và khác nhau, có thể dùng UCS/Dijkstra để tìm đường có tổng chi phí tối thiểu.

### 6.3. Kiểm tra giả định về chi phí

| Loại trọng số | Điều cần chú ý |
| --- | --- |
| **Không âm** | Phù hợp điều kiện cơ bản để UCS/Dijkstra tối ưu trên đồ thị hữu hạn. |
| **Bằng 0** | Có thể hợp lệ; phải quản lý chu trình và lặp trạng thái. |
| **Âm** | UCS/Dijkstra thông thường không còn bảo đảm tối ưu; cần phương pháp khác. |
| **Chu trình âm** | Có thể không tồn tại đường tối ưu hữu hạn nếu có thể đi vòng giảm chi phí mãi trên đường tới đích. |
| **Phụ thuộc thời điểm** | Cần biết thời gian tại trạng thái hoặc mô hình tìm kiếm theo thời gian. |

Các chi phí có thể được ước lượng bằng **học máy** từ dữ liệu lịch sử; khi đó chất lượng đường tìm được còn phụ thuộc sai số của ước lượng. Thuật toán có thể tìm tối ưu **theo mô hình** nhưng thực tế khác vì dữ liệu hoặc giả định không chính xác.

## 7. Tình huống hoàn chỉnh: giao hàng qua năm trạm

Giả sử một nhân viên giao hàng xuất phát tại \(S\), cần đến \(G\). Các trạm trung gian là \(A,B,C\). Các đoạn đường **hai chiều**, chi phí như nhau ở cả hai chiều, được đo bằng **phút**:

| Hai trạm kề nhau | Thời gian di chuyển |
| --- | ---: |
| \(S\leftrightarrow A\) | 2 |
| \(S\leftrightarrow B\) | 3 |
| \(A\leftrightarrow C\) | 2 |
| \(B\leftrightarrow C\) | 2 |
| \(A\leftrightarrow G\) | 8 |
| \(C\leftrightarrow G\) | 2 |

Đây là **bộ số liệu giả định để học**, không phải ước lượng thời gian thật của một địa điểm.

~~~mermaid
flowchart LR
    S(("S")) ---|"2"| A(("A"))
    S ---|"3"| B(("B"))
    A ---|"2"| C(("C"))
    B ---|"2"| C
    A ---|"8"| G(("G"))
    C ---|"2"| G
~~~

Mô hình gồm:

| Thành phần | Định nghĩa |
| --- | --- |
| \(\mathcal S\) | \(\{S,A,B,C,G\}\) |
| \(s_0\) | \(S\) |
| \(\mathcal A(s)\) | “Đi tới một trạm kề \(s\)” |
| \(T(s,\text{đi tới }v)\) | Trả về \(v\) nếu hai trạm nối nhau |
| \(\mathrm{Goal}(s)\) | Đúng khi \(s=G\) |
| \(c\) | Số phút của đoạn nối hai trạm |

Mục tiêu là tối thiểu **tổng phút di chuyển**, không có ràng buộc pin hoặc giờ đóng cửa.

### 7.1. Tính chi phí tốt nhất đến các trạng thái

Khởi tạo \(g(S)=0\); các trạng thái khác có chi phí chưa biết (xem như \(+\infty\)). Mỗi bước chọn trạng thái trong danh sách chờ có **chi phí tốt nhất đã biết nhỏ nhất**:

1. Lấy \(S\): phát hiện \(A\) với \(g=2\), \(B\) với \(g=3\).
2. Lấy \(A\) có \(g=2\): phát hiện \(C\) với \(g=4\), \(G\) với \(g=10\).
3. Lấy \(B\) có \(g=3\): đường mới đến \(C\) là \(3+2=5\); không cải thiện \(g(C)=4\).
4. Lấy \(C\) có \(g=4\): đường mới đến \(G\) có \(g=4+2=6\), tốt hơn 10.
5. Lấy \(G\) với \(g=6\): tìm được đường tối ưu theo tổng chi phí, nhờ chi phí cạnh không âm và quy tắc chọn của UCS.

Truy vết nút cha cho lời giải:

\[
\boxed{S\to A\to C\to G,\qquad g=2+2+2=6\text{ phút}.}
\]

**Không dừng ngay khi lần đầu sinh ra \(G\)** với chi phí 10. Khi ấy vẫn có đường khác tốt hơn chưa được khám phá. Với UCS, điều kiện dừng tối ưu là khi trạng thái đích được **lấy ra khỏi hàng đợi ưu tiên** với chi phí hợp lệ nhỏ nhất.


## 8. Cài đặt minh họa bằng Python chuẩn

Ta biểu diễn cùng bài toán qua một **dictionary**: khóa là trạng thái, giá trị là bảng các trạng thái kề và chi phí. Đoạn mã dùng hàng đợi ưu tiên để thực hiện UCS, không cần thư viện ngoài Python chuẩn.

~~~python
from heapq import heappush, heappop
from itertools import count
from math import inf

# Đồ thị hai chiều; mỗi cạnh được ghi đủ cả hai phía.
graph = {
    "S": {"A": 2, "B": 3},
    "A": {"S": 2, "C": 2, "G": 8},
    "B": {"S": 3, "C": 2},
    "C": {"A": 2, "B": 2, "G": 2},
    "G": {"A": 8, "C": 2},
}

def uniform_cost_search(graph, start, goal):
    if start not in graph or goal not in graph:
        raise ValueError("Start and goal must exist in graph")

    # Kiểm tra điều kiện cơ bản của UCS trên đồ thị này.
    for state, neighbors in graph.items():
        for next_state, step_cost in neighbors.items():
            if next_state not in graph or step_cost < 0:
                raise ValueError(f"Invalid edge from {state}")

    # count() tạo thứ tự phụ ổn định khi hai nút có cùng cost.
    order = count()
    frontier = [(0, next(order), start)]
    best_g = {start: 0}
    parent = {start: None}

    while frontier:
        cost, _, state = heappop(frontier)

        # Một trạng thái có thể có nhiều bản ghi trong frontier.
        # Chỉ mở rộng bản ghi có chi phí tốt nhất đang được lưu.
        if cost != best_g[state]:
            continue

        if state == goal:
            path = []
            current = state
            while current is not None:
                path.append(current)
                current = parent[current]
            path.reverse()
            return path, cost

        for next_state, step_cost in graph[state].items():
            candidate = cost + step_cost
            if candidate < best_g.get(next_state, inf):
                best_g[next_state] = candidate
                parent[next_state] = state
                heappush(
                    frontier,
                    (candidate, next(order), next_state),
                )

    return None, inf  # Không có đường đến goal.

path, total_cost = uniform_cost_search(graph, "S", "G")
print("Path:", " -> ".join(path) if path else "No route")
print("Total cost:", total_cost)
~~~

Kết quả kỳ vọng:

~~~text
Path: S -> A -> C -> G
Total cost: 6
~~~

**Đọc mã theo mô hình bài toán:**

- Bảng **graph** lưu tập trạng thái và phép chuyển; mỗi cạnh chứa chi phí bước.
- **start** là \(s_0\), còn so sánh trạng thái với **goal** thực hiện kiểm tra đích.
- **frontier** lưu các ứng viên chờ mở rộng, ưu tiên **chi phí tích lũy thấp nhất**.
- **best_g** lưu chi phí tốt nhất đã tìm được tới mỗi trạng thái; **parent** lưu đường để truy vết.
- Có thể phát hiện trạng thái đích nhiều lần với những chi phí khác nhau. Thuật toán dừng khi lấy đích ra khỏi frontier ở bản ghi còn hợp lệ.
- Nếu không tồn tại đường đến đích, hàm trả về \(\mathrm{None}\) và \(+\infty\). Đây là kết quả của **mô hình bài toán**, không có nghĩa địa hình ngoài đời hoàn toàn không có đường.

Ví dụ chỉ dùng chi phí nguyên, để phép so sánh chi phí chính xác. Khi áp dụng số thực đo thời gian hoặc năng lượng, cần lưu ý sai số chấm động. Đối với đồ thị hữu hạn, cạnh không âm và cùng định nghĩa chi phí cho mọi đường, quy tắc UCS trong mã tìm đường có chi phí tổng nhỏ nhất.

### 8.1. Mô hình và thuật toán là hai phần khác nhau

Có thể **giữ nguyên bộ giải UCS** và đổi điểm xuất phát, điểm đích hoặc cấu trúc đồ thị để giải bài toán khác. Nhưng nếu câu hỏi đổi thành “ít trạm đi qua nhất” thì phải thay cách tính chi phí hoặc thuật toán cho phù hợp. Nếu không được qua trạm \(A\), có thể loại những phép chuyển đi vào \(A\), hoặc đưa ràng buộc thích hợp vào quy tắc hành động.

Thuật toán có thể chạy đúng hoàn toàn nhưng vẫn trả lời sai yêu cầu thực tế nếu **mô hình chi phí, trạng thái hoặc điều kiện đích sai**.

## 9. Ví dụ thứ hai: bài toán hút bụi có nhiều trạng thái đích

Một máy hút bụi có thể ở phòng \(A\) hoặc phòng \(B\). Mỗi phòng có trạng thái sạch (0) hoặc bẩn (1). Nếu chỉ lưu vị trí, robot không thể biết mình đã làm sạch đủ chưa.

Biểu diễn:

\[
s=(p,d_A,d_B),
\]

với \(p\in\{A,B\}\) và \(d_A,d_B\in\{0,1\}\). Số cấu hình tối đa là \(2\times2\times2=8\).

Giả sử:

- Ban đầu \(s_0=(A,1,1)\): robot ở A và cả hai phòng đều bẩn.
- Hành động **Suck** chỉ hợp lệ khi phòng đang đứng bị bẩn, làm phòng đó sạch; chi phí 1.
- Hành động **Move** chuyển robot sang phòng còn lại; chi phí 1.
- Đích là cả hai phòng sạch, không quan tâm robot đang ở đâu:

\[
\mathrm{Goal}(p,d_A,d_B)\iff(d_A=0)\land(d_B=0).
\]

Một lời giải:

\[
(A,1,1)
\xrightarrow{\mathrm{Suck},1}(A,0,1)
\xrightarrow{\mathrm{Move},1}(B,0,1)
\xrightarrow{\mathrm{Suck},1}(B,0,0).
\]

Đường này có **ba bước và chi phí 3**. Để chắc đây là tối ưu, quan sát rằng cần ít nhất hai lần hút (hai phòng ban đầu đều bẩn) và một lần di chuyển (robot không thể hút cả hai phòng khi ở một chỗ); vậy không thể đạt đích với dưới ba hành động, theo định nghĩa bài toán.

**Bài học về biểu diễn:** trạng thái \((A,1,1)\) khác \((A,0,1)\) dù vị trí robot giống nhau. Nếu gộp hai trạng thái chỉ theo vị trí, mô hình mất thông tin cần để kiểm tra hành động và đích.

## 10. Khi bài toán có ràng buộc, thời gian và nhiều mục tiêu

### 10.1. Pin hoặc năng lượng giới hạn

Giả sử robot còn 4 đơn vị pin, trong khi tuyến ngắn nhất cần tiêu hao 6 đơn vị. Nếu mô hình chỉ lưu vị trí, thuật toán có thể xuất một đường không thực hiện được. Hãy mở rộng trạng thái:

\[
s=(p,b),
\]

trong đó \(p\) là vị trí, \(b\) là pin còn lại. Nếu một bước cần năng lượng \(e(p,p')\), bước đó chỉ hợp lệ khi \(b\ge e(p,p')\), và:

\[
T((p,b),\text{đi đến }p')
=(p',b-e(p,p')).
\]

Nếu có thể sạc tại một số vị trí, phải bổ sung hành động sạc, tác động lên \(b\) và chi phí tương ứng. Mở rộng trạng thái làm tăng số cấu hình nhưng giúp loại các lời giải không khả thi.

### 10.2. Thời gian thay đổi chi phí đi lại

Đường \(A\to B\) có thể mất 5 phút trước 07:00 và 15 phút trong giờ cao điểm. Khi đó chi phí không thể là một số bất biến trên cạnh nếu mục tiêu là tối ưu thời gian di chuyển thực tế.

Trạng thái có thể được mở rộng:

\[
s=(p,t),
\]

với \(t\) là thời điểm hiện tại. Phép chuyển:

\[
(p,t)\rightarrow
(p',t+\tau(p,p',t)),
\]

trong đó \(\tau\) là thời gian đi đoạn \(p\to p'\) khi khởi hành tại \(t\). Nếu cho phép chờ, hành động chờ cũng cần quy tắc chuyển và chi phí. Các giả định cho thuật toán tìm đường **theo thời gian** phải được kiểm tra riêng, không thể tự động chuyển mọi kết luận của đồ thị tĩnh sang.

### 10.3. Nhiều mục tiêu không có nghĩa chỉ cần một tổng

Ví dụ mục tiêu là giảm thời gian nhưng phải giữ tổng năng lượng không vượt 10:

\[
\min_{\pi}\sum_{i}t_i
\quad\text{với}\quad
\sum_i e_i\le 10.
\]

Bài toán này khác tối ưu tổng thời gian và năng lượng có trọng số. Có thể đưa năng lượng còn lại vào trạng thái, hoặc dùng thuật toán giải bài toán đường đi có ràng buộc. Với nhiều mục tiêu như thời gian, tiền và an toàn, có thể tồn tại **nhiều lời giải không trội nhau**; cần quy định cách ưu tiên trước khi nói một đường là “tốt nhất”.

## 11. Chọn hướng tìm kiếm từ cách biểu diễn

Sau khi có mô hình, thuật toán nào phù hợp phụ thuộc mục tiêu, chi phí và kích thước không gian trạng thái.

| Bối cảnh | Hướng tìm kiếm | Điều cần nhớ |
| --- | --- | --- |
| Chỉ cần tìm một lời giải và chấp nhận không tối ưu | **Depth-first search (DFS)** | Có thể lạc sâu; cần xử lý chu trình/giới hạn độ sâu. |
| Muốn ít bước nhất, mọi bước cùng chi phí | **Breadth-first search (BFS)** | Với đồ thị xử lý lặp đúng, có thể tìm đường số bước tối thiểu. |
| Muốn tổng chi phí nhỏ nhất, mọi chi phí cạnh không âm | **Uniform-cost search (UCS)** / Dijkstra | Ưu tiên trạng thái có \(g(n)\) nhỏ nhất. |
| Có ước lượng chi phí còn lại hợp lý | **A\*** | Xếp ưu tiên theo \(f(n)=g(n)+h(n)\). |
| Phép chuyển ngẫu nhiên hoặc quan sát không đầy đủ | Mô hình/thuật toán chuyên biệt | Phải mô tả bất định thay vì giả định một đường kết quả duy nhất. |

Với A*, \(h(n)\) là hàm ước lượng chi phí còn lại từ \(n\) tới đích. Một **heuristic chấp nhận được** (*admissible*) không vượt quá chi phí tối ưu thực sự còn lại; tính tối ưu của A* còn phụ thuộc các điều kiện và cách xử lý trạng thái lặp. Khi mới học cách biểu diễn, có thể chưa cần xây heuristic; trước hết phải đảm bảo \(g(n)\) được tính đúng.

### 11.1. Không gian trạng thái có thể bùng nổ

Nếu trung bình mỗi trạng thái có \(b\) hành động hợp lệ và lời giải có độ sâu \(d\), cây tìm kiếm có thể phát triển theo cấp số nhân, khoảng \(O(b^d)\) trường hợp trước khi loại lặp và áp dụng hướng dẫn.

Ví dụ, nếu có \(R\) vị trí, \(B\) mức pin khác nhau và \(K\) đơn hàng có trạng thái “đã giao/chưa giao”, số cấu hình lý thuyết có thể lên đến:

\[
R\cdot B\cdot2^K.
\]

Nhiều cấu hình có thể không đạt tới được, nhưng biểu thức cho thấy lý do chọn trạng thái **đủ dùng, chuẩn hóa và giảm hành động vô ích** rất quan trọng.

## 12. Sai sót phổ biến trong khâu biểu diễn

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ lưu vị trí trong bài có pin hoặc nhiệm vụ đã hoàn thành | Trạng thái khác nhau bị gộp sai | Kiểm tra cùng trạng thái có luôn cho cùng hành động và đích hay không. |
| Xem trạng thái và nút tìm kiếm là một | Bỏ mất đường rẻ hơn tới cùng trạng thái | Tách mô tả thế giới khỏi nút cha, độ sâu và \(g\). |
| Mô tả đích mơ hồ | Không biết khi nào nên dừng | Định nghĩa \(\mathrm{Goal}(s)\) trả về đúng/sai. |
| Sinh hành động qua vật cản | Đường tìm được không khả thi | Kiểm tra tiền điều kiện trước khi sinh phép chuyển. |
| Gộp đơn vị thời gian và năng lượng tùy ý | Hàm chi phí không có ý nghĩa | Dùng đơn vị nhất quán, quy đổi có căn cứ hoặc ràng buộc riêng. |
| Dùng BFS để tối thiểu tổng trọng số khác nhau | Chọn đường ít bước nhưng tốn chi phí | Dùng UCS khi phù hợp điều kiện trọng số không âm. |
| Đánh dấu một trạng thái đã thấy và không cập nhật dù có đường rẻ hơn | Có thể trả về nghiệm không tối ưu | Theo dõi chi phí tốt nhất đã biết khi tìm theo trọng số. |
| Không chống chu trình | Mở rộng lặp vô hạn trong một số bài toán | Chuẩn hóa định danh trạng thái và quản lý trạng thái lặp. |
| Giả định chi phí cạnh không đổi dù có giờ cao điểm | Đường tối ưu trên mô hình có thể không phù hợp thực tế | Đưa thời gian hoặc yếu tố liên quan vào trạng thái/chi phí. |
| Chỉ thử một đường đi thành công | Không phát hiện trường hợp biên | Thử không có đường, ban đầu đã là đích, nhiều đường bằng chi phí, chi phí 0. |

## 13. Quy trình thực hành mô hình hóa

Trước khi viết thuật toán, hãy tự đối chiếu lần lượt:

1. **Đối tượng và mục tiêu:** ta muốn tìm một trạng thái, chuỗi hành động, số bước ít nhất hay tổng chi phí thấp nhất?
2. **Biến trạng thái:** liệu hai thế giới có cùng biểu diễn trạng thái có luôn cùng hành động, kết quả và chi phí tương lai?
3. **Dữ liệu cố định:** bản đồ, quy định và các dữ liệu không đổi có thể để riêng khỏi trạng thái không?
4. **Hành động:** từng hành động có tiền điều kiện và hiệu ứng rõ ràng không?
5. **Bất biến:** trạng thái sau chuyển có vẫn hợp lệ theo yêu cầu không?
6. **Đích:** hàm kiểm tra đích có kiểm đúng tất cả yêu cầu và không đòi thừa không?
7. **Chi phí:** đơn vị, cách cộng và giả định trọng số có nhất quán không?
8. **Trạng thái trùng:** có thể đến cùng trạng thái theo nhiều đường không? Cần lưu đường tốt nhất theo tiêu chí gì?
9. **Trường hợp biên:** đã ở đích, không có hành động, bế tắc, chu trình, nhiều lời giải đồng chi phí?
10. **Đối chiếu thực tế:** đường tối ưu trong mô hình có thực sự giải quyết đúng nhu cầu vận hành không?

Việc xác minh **mô hình** khác với kiểm thử **thuật toán**. Khi dữ liệu chi phí được ước lượng bằng học máy, còn cần đánh giá sai số dự đoán, tính ổn định theo thời gian và trường hợp dự đoán nằm ngoài phạm vi dữ liệu huấn luyện.

## 14. Bài tập: xe đẩy trên bốn trạm

### Đề bài

Một xe đẩy có thể đi giữa bốn trạm \(P,Q,R,T\). Xe bắt đầu tại \(P\), cần tới \(T\). Các đoạn đều **hai chiều** với chi phí năng lượng giả định:

| Đoạn đường | Chi phí (đơn vị năng lượng) |
| --- | ---: |
| \(P\leftrightarrow Q\) | 2 |
| \(P\leftrightarrow R\) | 5 |
| \(Q\leftrightarrow R\) | 1 |
| \(Q\leftrightarrow T\) | 7 |
| \(R\leftrightarrow T\) | 2 |

Ở bốn câu đầu, giả sử xe **đủ năng lượng cho mọi đường**, không có ràng buộc pin.

1. Định nghĩa \(\mathcal S,s_0,\mathcal A,T,\mathrm{Goal},c\).
2. Viết các successor của \(P\) và \(Q\), gồm trạng thái kế tiếp và chi phí.
3. Tính tổng chi phí của \(P\to Q\to T\), \(P\to R\to T\) và \(P\to Q\to R\to T\).
4. Xác định đường ít bước nhất và đường ít năng lượng nhất. Chúng có giống nhau không?
5. Nếu xe **chỉ có 4 đơn vị pin** và không có trạm sạc, hãy đề xuất trạng thái mới và quy tắc xác định hành động hợp lệ. Có thể tới \(T\) không?

Hãy tự giải trước khi xem đáp án bên dưới. Kiểm tra đặc biệt rằng dữ kiện chi phí áp dụng **cùng một đơn vị**, đường đi hai chiều có thể sinh cả hai hướng và yêu cầu tại đích là **đến \(T\)**.

### Đáp án tự đối chiếu

**Câu 1:** \(\mathcal S=\{P,Q,R,T\}\), \(s_0=P\), \(\mathrm{Goal}(s)\iff s=T\). Hành động ở một trạm là “đi đến trạm kề”; \(T\) trả về trạm đó; \(c\) là số đơn vị năng lượng ghi trong bảng.

**Câu 2:**

\[
\mathrm{successors}(P)=\{(Q,2),(R,5)\},
\]

\[
\mathrm{successors}(Q)=\{(P,2),(R,1),(T,7)\}.
\]

Trong ký hiệu gọn trên, mỗi cặp chứa (trạng thái tiếp theo, chi phí); hành động “đi tới trạng thái đó” được hiểu ngầm.

**Câu 3:**

\[
g(P\to Q\to T)=2+7=9,
\]

\[
g(P\to R\to T)=5+2=7,
\]

\[
g(P\to Q\to R\to T)=2+1+2=5.
\]

**Câu 4:** Đường **ít bước nhất** là hai đường có 2 bước: \(P\to Q\to T\) và \(P\to R\to T\). Trong hai đường đó, đường qua \(R\) có chi phí nhỏ hơn (7 so với 9). Tuy nhiên đường **ít năng lượng nhất toàn cục** là \(P\to Q\to R\to T\), tốn 5 đơn vị dù có 3 bước.

**Câu 5:** Dùng trạng thái \((p,b)\), với \(p\in\{P,Q,R,T\}\) và \(b\) là năng lượng còn lại, \(0\le b\le4\). Chỉ được đi qua cạnh tiêu hao \(e\) nếu \(b\ge e\); trạng thái mới là \((p',b-e)\). Với 4 đơn vị ban đầu, **không có đường khả thi** từ \(P\) đến \(T\): đường ít năng lượng nhất đã cần 5 đơn vị. Trả về “không có lời giải” là đúng; thuật toán không được xuất một hành trình vượt pin.

## 15. Bảng ghi nhớ

| Khái niệm | Điều cần nhớ |
| --- | --- |
| **Trạng thái** | Mô tả thông tin cần thiết để dự đoán các bước tiếp theo và kiểm tra đích. |
| **Hành động hợp lệ** | Lựa chọn thỏa tiền điều kiện trong trạng thái hiện tại. |
| **Phép chuyển** | Quy tắc từ trạng thái và hành động sang trạng thái tiếp theo. |
| **Điều kiện đích** | Hàm trả về đúng/sai đối với một trạng thái; có thể có nhiều trạng thái đích. |
| **Chi phí bước** | Đại lượng đo chi phí của một phép chuyển. |
| **Chi phí đường đi** | Tổng chi phí các bước trên một đường đi cụ thể. |
| **Đồ thị trạng thái** | Đỉnh là trạng thái, cạnh/cung là phép chuyển. |
| **Nút tìm kiếm** | Kết hợp trạng thái với thông tin về đường đi tới nó. |
| **Lời giải tối ưu** | Lời giải hợp lệ có chi phí thấp nhất theo đúng mục tiêu đã định nghĩa. |

**Kết luận:** Biểu diễn trạng thái, phép chuyển và chi phí đường đi là bước thiết kế quan trọng trước khi dùng thuật toán tìm kiếm. Trạng thái đúng giữ đủ thông tin cho tương lai; phép chuyển đúng tạo các hành động khả thi; hàm chi phí đúng thể hiện nhu cầu cần tối ưu. Khi mô hình đã rõ, các thuật toán như BFS, UCS hoặc A* mới có cơ sở để tìm được lời giải có thể giải thích và kiểm chứng.
