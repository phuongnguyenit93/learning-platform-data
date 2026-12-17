# Đánh giá tính đầy đủ, tối ưu, độ phức tạp thời gian và bộ nhớ

Một thuật toán tìm kiếm có thể trả lời rất nhanh nhưng bỏ sót lời giải; một thuật toán khác luôn tìm được đường đi ngắn nhất nhưng tiêu tốn quá nhiều bộ nhớ. Vì vậy, câu hỏi **“thuật toán nào tốt nhất?”** chỉ có ý nghĩa khi ta xác định điều kiện của bài toán và cách đánh giá.

Trong chương **Tìm kiếm cơ bản** của module **AI_MACHINE_LEARNING**, bài này cung cấp bốn tiêu chí để lựa chọn và so sánh thuật toán tìm kiếm: **tính đầy đủ** (*completeness*), **tính tối ưu** (*optimality*), **độ phức tạp thời gian** và **độ phức tạp bộ nhớ**. Đây là công cụ nền tảng khi chuyển một yêu cầu thực tế thành bài toán tìm kiếm hoặc suy luận, trước khi quyết định có cần đến mô hình học máy. Cách phân tích cũng tương đồng với việc xây dựng mốc so sánh, đo hiệu năng và kiểm tra khả năng khái quát hóa khi làm ML cổ điển.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả trạng thái, hành động, trạng thái đầu, phép kiểm tra đích, chi phí đường đi và không gian tìm kiếm.
2. Phân biệt **tìm được một lời giải** với **tìm được lời giải có chi phí nhỏ nhất**.
3. Phát biểu điều kiện để BFS, DFS, tìm kiếm giới hạn độ sâu, tìm kiếm sâu dần, UCS, Greedy Best-First Search và A* đầy đủ hoặc tối ưu.
4. Ước lượng số nút sinh ra, số nút mở rộng và mức sử dụng bộ nhớ theo hệ số phân nhánh, độ sâu và chi phí tối ưu.
5. Phân biệt phân tích trên cây tìm kiếm với duyệt đồ thị có đánh dấu trạng thái đã xét.
6. Thiết kế một phép so sánh thực nghiệm công bằng, nhận biết giới hạn thời gian/bộ nhớ và chọn thuật toán phù hợp với điều kiện vận hành.

## 1. Định nghĩa bài toán trước khi đánh giá thuật toán

Xét một ứng dụng điều hướng cho robot trong kho. Robot cần đi từ ô **S** đến ô **G** trên bản đồ có vật cản. Để mô hình hóa thành bài toán tìm kiếm, cần xác định:

| Thành phần | Ý nghĩa | Ví dụ trong kho |
| --- | --- | --- |
| **Trạng thái** (*state*) | Thông tin đủ để xác định vị trí hiện tại và các hành động có thể thực hiện. | Tọa độ robot \((x,y)\); có thể gồm hướng quay hoặc lượng pin nếu chúng ảnh hưởng hành động. |
| **Trạng thái đầu** | Vị trí hoặc cấu hình bắt đầu. | Robot đang ở ô S. |
| **Hành động** | Quy tắc đi từ trạng thái này sang trạng thái khác. | Đi lên, xuống, trái, phải nếu ô kế tiếp không bị chặn. |
| **Hàm chuyển trạng thái** | Kết quả sau khi thực hiện hành động hợp lệ. | Từ \((2,3)\) đi phải tới \((3,3)\). |
| **Kiểm tra đích** | Điều kiện xác nhận đã đạt mục tiêu. | Tọa độ hiện tại bằng G. |
| **Chi phí bước** \(c(s,a,s')\) | Chi phí của một lần chuyển trạng thái. | Quãng đường, thời gian di chuyển hoặc năng lượng tiêu thụ. |
| **Chi phí đường đi** \(g\) | Tổng chi phí các bước của đường đi. | Tổng thời gian di chuyển từ S đến trạng thái hiện tại. |

Một **nút tìm kiếm** (*search node*) thường chứa trạng thái, nút cha, hành động đã thực hiện, độ sâu và chi phí tích lũy. **Một trạng thái có thể xuất hiện ở nhiều nút** nếu có nhiều đường khác nhau dẫn đến nó. Phân biệt này đặc biệt quan trọng: một thuật toán có thể khám phá nhiều đường đi trùng trạng thái, làm tăng mạnh chi phí tìm kiếm.

### Phân biệt ba kiểu mục tiêu

- **Tìm một lời giải hợp lệ:** chỉ cần đường đi kết thúc ở G và các bước hợp lệ.
- **Tìm đường đi ít bước nhất:** tối thiểu hóa *số cạnh* từ S đến G.
- **Tìm đường đi chi phí nhỏ nhất:** tối thiểu hóa \(\sum c(s,a,s')\), dù số bước có thể nhiều hơn.

Ba mục tiêu không luôn tương đương. Chọn sai mục tiêu ngay từ đầu thì thuật toán giải đúng một bài toán kỹ thuật vẫn có thể đưa ra kết quả sai nhu cầu thực tế.

## 2. Bốn tiêu chí đánh giá cốt lõi

### 2.1. Tính đầy đủ (*completeness*)

Một thuật toán được gọi là **đầy đủ** trong một lớp bài toán và dưới các giả định đã nêu nếu **khi tồn tại lời giải**, thuật toán bảo đảm sẽ tìm được ít nhất một lời giải sau một số bước hữu hạn. Đây là tính chất có điều kiện, không phải cam kết chung cho mọi đầu vào.

Ví dụ:

- BFS đầy đủ khi mỗi trạng thái sinh ra hữu hạn trạng thái kế tiếp và tồn tại đích ở độ sâu hữu hạn.
- DFS đi theo một nhánh vô hạn có thể không bao giờ quay lại nhánh có đích, nên không đầy đủ trong không gian độ sâu vô hạn.
- DFS trên **đồ thị hữu hạn với tập đã thăm đúng cách** có thể duyệt hết trạng thái đạt được và tìm đích nếu có; nhận xét “DFS không đầy đủ” không được áp dụng máy móc cho trường hợp này.

**Không tìm thấy lời giải trước khi hết 5 giây** không chứng minh bài toán vô nghiệm. Đó có thể là kết quả **timeout**, **hết bộ nhớ** hoặc đã khám phá đầy đủ một không gian hữu hạn và xác nhận không có đích. Khi báo cáo, ba trường hợp cần được phân biệt.

### 2.2. Tính tối ưu (*optimality*)

Thuật toán tìm kiếm **tối ưu theo chi phí** nếu nó trả về đường đi có chi phí tối thiểu trong số mọi đường hợp lệ đến đích:

\[
C^*=\min_{\pi\in\mathcal P(S,G)}\sum_{e\in\pi}c(e).
\]

Ở đây \(\mathcal P(S,G)\) là tập các đường đi hợp lệ từ S đến G, \(c(e)\) là chi phí của cạnh, và \(C^*\) là **chi phí lời giải tối ưu** khi lời giải tối ưu tồn tại.

Đừng nhầm:

- **Tối ưu số bước:** tìm đường có ít cạnh nhất, phù hợp khi mọi bước có cùng chi phí.
- **Tối ưu tổng chi phí:** tìm đường có tổng chi phí nhỏ nhất; có thể đi nhiều bước hơn.
- **Tối ưu tốc độ chạy thuật toán:** là một tiêu chí về tài nguyên máy tính, không đồng nghĩa đường đi trả về có chi phí tối ưu.

Trong thực tế, có lúc ta **chấp nhận đường đi gần tối ưu** để đổi lấy thời gian hoặc bộ nhớ ít hơn. Khi đó cần ghi rõ giới hạn chất lượng được phép chấp nhận.

### 2.3. Độ phức tạp thời gian

Ở phân tích tìm kiếm, thời gian thường được xấp xỉ bằng **số nút được sinh hoặc mở rộng**. Một phép đếm thực nghiệm cũng có thể là thời gian chạy thực tế, nhưng hai đại lượng không giống nhau: chi phí tính heuristic, quản lý hàng đợi ưu tiên, truy cập bộ nhớ và ngôn ngữ lập trình đều ảnh hưởng thời gian thực.

Các ký hiệu thường dùng:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(b\) | Hệ số phân nhánh lớn nhất: số trạng thái kế tiếp tối đa từ một nút. |
| \(d\) | Độ sâu của **đích nông nhất**, tính bằng số bước, không nhất thiết là đích rẻ nhất. |
| \(m\) | Độ sâu lớn nhất của cây tìm kiếm; có thể vô hạn. |
| \(\ell\) | Giới hạn độ sâu do ta đặt khi tìm kiếm giới hạn độ sâu. |
| \(C^*\) | Tổng chi phí của lời giải tối ưu. |
| \(\varepsilon\) | Cận dưới **dương** của chi phí mỗi bước, khi giả định mọi bước có chi phí ít nhất \(\varepsilon>0\). |
| \(V,E\) | Số trạng thái/đỉnh và cạnh đạt được trong một đồ thị hữu hạn. |

Nếu mỗi nút có chính xác \(b\) con, số nút từ độ sâu 0 đến \(d\) là:

\[
N(d)=1+b+b^2+\cdots+b^d
=\frac{b^{d+1}-1}{b-1}\qquad(b>1).
\]

Chẳng hạn \(b=3\), \(d=5\) thì \(N(5)=1+3+9+27+81+243=364\) nút trong cây đầy đủ tính đến mức 5. Đây là **ước lượng theo mô hình cây**, không phải số nút bắt buộc được duyệt trong mọi đồ thị: có nhánh bị chặn, trùng trạng thái, thứ tự đích và heuristic có thể làm số nút thực tế khác đi.

Ký hiệu \(O(f(n))\) biểu diễn **cận trên tiệm cận** khi kích thước bài toán tăng theo những điều kiện đã nêu; nó không dự đoán số mili giây cụ thể.

### 2.4. Độ phức tạp bộ nhớ

Bộ nhớ thường bao gồm:

- **Frontier / open set:** nút đã phát hiện nhưng chưa xử lý.
- **Tập đã thăm / closed set / best-cost:** thông tin lưu để tránh trạng thái trùng lặp hoặc biết đường tốt nhất đang có.
- **Nút và con trỏ cha:** dùng để dựng lại lời giải.
- **Bộ nhớ tạm** để tính heuristic, xử lý trạng thái và lưu dữ liệu của bài toán.

Trong cùng một không gian tìm kiếm, BFS có thể giữ cả một tầng rất rộng của cây trong khi DFS thường chỉ cần lưu nhánh đang đi cùng các nhánh chưa thử. Do đó một thuật toán ít thao tác tính toán hơn vẫn có thể **không dùng được vì vượt RAM**.

Khi đo thực tế, cần tách **bộ nhớ của đầu vào/đồ thị** khỏi **bộ nhớ bổ sung của thuật toán** và ghi rõ cách đo (số nút trong hàng đợi, RAM đỉnh hay tổng RSS của tiến trình).

## 3. Ví dụ: đường ít bước nhất chưa chắc rẻ nhất

Xem đồ thị có hướng sau; số ghi trên cạnh là chi phí dương:

```text
S --(2)--> A --(2)--> G
S --(1)--> B --(1)--> C --(1)--> G
```

Các đường đi đến đích:

| Đường đi | Số bước | Tổng chi phí |
| --- | ---: | ---: |
| S → A → G | 2 | \(2+2=4\) |
| S → B → C → G | 3 | \(1+1+1=3\) |

Vì nhánh qua A đạt đích sau **hai bước**, BFS có thể trả về \(S\to A\to G\) với chi phí 4. Nhưng nếu mục tiêu là **tối thiểu tổng chi phí**, lời giải tối ưu là \(S\to B\to C\to G\), chi phí 3.

Đây là phản ví dụ quan trọng: **BFS chỉ bảo đảm tối ưu theo chi phí khi chi phí mỗi bước bằng nhau** (hoặc điều kiện khác bảo đảm thứ tự số bước cũng là thứ tự chi phí). UCS và A* với điều kiện thích hợp hướng tới lời giải ít chi phí nhất.

## 4. Tính đầy đủ và tối ưu của những thuật toán thường gặp

Bảng sau nói về **bảo đảm**, không phải khả năng tình cờ tìm ra lời giải tốt trên một bài cụ thể.

| Thuật toán | Tính đầy đủ | Tính tối ưu của đường đi |
| --- | --- | --- |
| **BFS** – tìm kiếm theo chiều rộng | Có, nếu \(b\) hữu hạn và có đích ở độ sâu hữu hạn; với đồ thị hữu hạn có kiểm tra trùng lặp thì cũng đầy đủ. | Tối ưu về **số bước**; tối ưu tổng chi phí nếu mọi bước có cùng chi phí. |
| **DFS** – tìm kiếm theo chiều sâu | Không bảo đảm trong cây vô hạn hoặc khi lặp chu trình không được kiểm soát; đầy đủ trên đồ thị hữu hạn khi quản lý đã thăm đúng. | Không bảo đảm; đường tìm thấy đầu tiên có thể dài và đắt. |
| **DLS** – tìm kiếm giới hạn độ sâu \(\ell\) | Có trong phạm vi giới hạn nếu có đích ở độ sâu \(\le\ell\) và phân nhánh hữu hạn; nếu đích sâu hơn thì có thể trả về *cutoff*. | Không bảo đảm tối ưu, ngay cả khi các bước có chi phí bằng nhau. |
| **IDS / IDDFS** – tìm kiếm sâu dần | Có với \(b\) hữu hạn và có đích ở độ sâu hữu hạn; mỗi vòng tìm lại từ gốc với giới hạn tăng dần. | Tối ưu số bước; tối ưu tổng chi phí nếu chi phí mỗi bước như nhau. |
| **UCS** – tìm kiếm chi phí đồng nhất (*uniform-cost search*) | Có trên không gian phân nhánh hữu hạn nếu \(c(e)\ge\varepsilon>0\); cũng đầy đủ trên đồ thị hữu hạn với chi phí không âm và xử lý trùng lặp đúng. | Tối ưu tổng chi phí với chi phí cạnh không âm, kiểm tra đích khi **lấy khỏi hàng đợi ưu tiên** và cập nhật đường tốt hơn khi cần. |
| **Greedy Best-First Search** | Không bảo đảm trên không gian vô hạn; có thể đầy đủ trên đồ thị hữu hạn khi theo dõi trạng thái đã thăm. | Không bảo đảm vì chọn theo \(h(n)\) mà không tính chi phí đã đi \(g(n)\). |
| **A\*** | Có dưới các giả định phù hợp, chẳng hạn phân nhánh hữu hạn, chi phí mỗi bước \(\ge\varepsilon>0\), heuristic không âm và có lời giải. | Tối ưu trên **cây tìm kiếm** nếu \(h\) chấp nhận được (*admissible*); trên **đồ thị**, bảo đảm tối ưu với heuristic nhất quán (*consistent*) hoặc cách cài đặt cho phép mở lại nút khi tìm đường rẻ hơn. |

Với các thuật toán phụ thuộc đường đi, đánh dấu “đã thăm” một trạng thái rồi **không bao giờ xét lại nó** có thể làm mất đường đi rẻ hơn. Cách quản lý trạng thái/chi phí là một phần của điều kiện bảo đảm tính tối ưu.

### 4.1. BFS so với DFS

**BFS** sử dụng hàng đợi FIFO (*first in, first out*): nút được tạo trước được xử lý trước, nên các tầng độ sâu được khám phá theo thứ tự tăng dần. Nếu đích nông nhất ở độ sâu \(d\) và \(b\) nhỏ, BFS đơn giản và đáng tin để tìm đường ít bước.

**DFS** sử dụng ngăn xếp LIFO hoặc đệ quy: đi sâu trên một nhánh, rồi quay lui. DFS có ưu thế về bộ nhớ trong biến thể tìm kiếm trên cây, nhưng có thể tiêu tốn thời gian khổng lồ trên nhánh dài và bỏ lỡ một đích rất gần ở nhánh khác.

Ví dụ một trạng thái S có hai hành động: đi trái đưa vào chuỗi trạng thái vô hạn \(L_1,L_2,\ldots\), đi phải đưa ngay đến G. DFS ưu tiên đi trái có thể đi mãi, còn BFS sẽ xem cả hai nhánh ở tầng kế tiếp.

### 4.2. DLS và tìm kiếm sâu dần

**DLS** cắt việc khám phá khi độ sâu đạt \(\ell\). Nếu không tìm thấy đích, nên phân biệt **cutoff** (còn nhánh bị chặn tại giới hạn) với **failure** (đã chứng minh không còn trạng thái đạt được trong phạm vi kiểm tra). DLS không tự giải quyết vấn đề tìm đích ở độ sâu chưa biết.

**IDS** chạy lần lượt DLS với \(\ell=0,1,2,\ldots\). Cách này kết hợp ưu điểm “tìm đích nông trước” của BFS với bộ nhớ theo đường đi của DFS. Nó có thể khám phá lại các tầng trên, nhưng khi \(b>1\), phần lớn nút của cây nằm ở tầng sâu nên chi phí lặp lại thường không lớn về bậc tiệm cận.

Với cây đầy đủ \(b=3\), \(d=5\), nếu mỗi vòng IDS duyệt hết mức giới hạn, tổng số lượt thăm nút đến giới hạn 5 là:

\[
6\cdot1+5\cdot3+4\cdot9+3\cdot27+2\cdot81+1\cdot243
=543.
\]

Trong khi toàn bộ cây đến tầng 5 có 364 nút **phân biệt theo vị trí trong cây**. IDS thăm lại các nút nông, đổi lấy việc chỉ cần giữ một phần rất nhỏ của cây trong bộ nhớ. Con số 543 là minh họa cho **duyệt hết từng mức giới hạn**, không khẳng định mọi lần tìm đích đều cần đúng số đó.

### 4.3. UCS: ưu tiên chi phí đã đi

UCS sắp xếp frontier theo \(g(n)\), tức tổng chi phí đường đi từ S đến n. Nếu mỗi cạnh có chi phí **không âm** và ta cập nhật được đường đến trạng thái khi có chi phí thấp hơn, cách tìm kiếm này tương ứng với ý tưởng của thuật toán Dijkstra trên đồ thị hữu hạn.

Nếu chi phí bước có cận dưới dương \(\varepsilon>0\) và hệ số phân nhánh hữu hạn, trước lời giải tối ưu có chi phí \(C^*\), số bước của các đường có chi phí \(\le C^*\) được chặn bởi \(\lfloor C^*/\varepsilon\rfloor\). Đó là cơ sở cho bảo đảm kết thúc/tìm lời giải trong nhiều không gian vô hạn.

**Cảnh báo:** một không gian vô hạn có vô số bước chi phí 0 hoặc các bước dương tiến dần về 0 có thể khiến UCS phải xem vô số trạng thái chi phí thấp trước khi đến đích. Ngược lại, đồ thị **hữu hạn** có cạnh chi phí 0 vẫn có thể xử lý đầy đủ bằng UCS với quản lý trạng thái tốt nhất. Không nên diễn giải điều kiện \(\varepsilon>0\) thành cấm tuyệt đối cạnh 0 ở mọi bài toán.

### 4.4. Greedy và A*: heuristic giúp gì?

**Heuristic** \(h(n)\) ước lượng chi phí còn lại từ n đến một trạng thái đích. Ba chiến lược:

\[
\begin{aligned}
\text{UCS: }& f(n)=g(n),\\
\text{Greedy: }& f(n)=h(n),\\
\text{A*: }& f(n)=g(n)+h(n).
\end{aligned}
\]

**Greedy** chỉ nhìn về phía trước. Nó có thể nhanh trong một số bài, nhưng dễ chọn đường đi có vẻ gần đích rồi cuối cùng tốn chi phí lớn.

**A\*** phối hợp chi phí đã đi và ước lượng còn lại. Hai tính chất heuristic quan trọng:

- **Admissible (không đánh giá quá cao):** \(h(n)\le h^*(n)\), trong đó \(h^*(n)\) là chi phí tối ưu từ n đến một đích, và thông thường \(h(G)=0\).
- **Consistent (nhất quán):** với mọi cạnh \(n\to n'\), \(h(n)\le c(n,n')+h(n')\), cùng với \(h(G)=0\). Khi ấy giá trị \(f=g+h\) không giảm dọc một đường đi, hỗ trợ triển khai A* trên đồ thị không cần mở lại các trạng thái đã đóng.

Với chi phí cạnh không âm, heuristic nhất quán và có giá trị 0 tại đích sẽ là admissible trên các trạng thái có đường tới đích (theo bất đẳng thức dọc đường tối ưu). Heuristic admissible **chưa chắc nhất quán**. Nếu không nhất quán, bản cài đặt A* trên đồ thị cần cho phép **reopen** trạng thái khi phát hiện đường tốt hơn để giữ bảo đảm tối ưu.

Trong robot di chuyển bốn hướng, mỗi bước tốn ít nhất 1 đơn vị và không có dịch chuyển đặc biệt, **khoảng cách Manhattan**

\[
h(x,y)=|x-x_G|+|y-y_G|
\]

không vượt số bước tối thiểu để tới đích; nếu chi phí mỗi bước \(\ge1\), nó cũng là cận dưới của tổng chi phí và là heuristic nhất quán. Nếu cho phép đi chéo giá 1, dịch chuyển tức thời hoặc cạnh có chi phí thấp hơn 1, heuristic Manhattan nguyên bản có thể **đánh giá quá cao** chi phí còn lại. Phải kiểm tra tính hợp lệ theo **đúng quy tắc chuyển trạng thái và đơn vị chi phí**.

## 5. So sánh độ phức tạp thời gian và bộ nhớ

Các công thức dưới đây là **cận trên trong mô hình cây tìm kiếm**, dùng \(b\) là phân nhánh tối đa, \(d\) là độ sâu đích nông nhất, \(m\) là độ sâu cây (giả sử hữu hạn khi cần), và chi phí xử lý mỗi nút được coi là hằng số. Khi lưu toàn bộ bản sao đường đi hoặc tính heuristic tốn kém, chi phí chạy thực tế có thể lớn hơn.

| Thuật toán | Thời gian trong trường hợp xấu | Bộ nhớ phụ trong tìm kiếm trên cây | Nhận xét |
| --- | --- | --- | --- |
| **BFS** | \(O(b^{d+1})\) nếu kiểm tra đích lúc lấy nút ra và có thể sinh các nút ở tầng \(d+1\). | \(O(b^{d+1})\) cho frontier trong cùng quy ước. | Một số tài liệu viết \(O(b^d)\) khi kiểm tra đích **ngay lúc sinh**, hoặc xem \(b\) là hằng số; nêu rõ quy ước khi so sánh. |
| **DFS** | \(O(b^m)\). | \(O(bm)\) cho đường đi cùng các nút anh em chưa khám phá, khi lưu có giới hạn. | Nếu \(m\) vô hạn, không có cận hữu hạn theo \(m\). |
| **DLS** (giới hạn \(\ell\)) | \(O(b^\ell)\). | \(O(b\ell)\). | Cắt sớm giúp hạn chế tài nguyên nhưng có thể bỏ lỡ đích sâu hơn. |
| **IDS** | \(O(b^d)\) khi \(b>1\). | \(O(bd)\). | Lặp lại các tầng nông; bảo toàn ưu thế tìm đích ít bước. |
| **UCS** | \(O\bigl(b^{1+\lfloor C^*/\varepsilon\rfloor}\bigr)\) với chi phí mỗi cạnh \(\ge\varepsilon>0\) trong mô hình cây. | Cùng bậc mũ trong trường hợp xấu. | Nếu chi phí bước nhỏ, số độ sâu phải xét theo ngưỡng chi phí có thể rất lớn. |
| **Greedy Best-First** | Có thể mở rộng theo cấp số nhân số nút; trong cây sâu hữu hạn tối đa \(m\), cận thô \(O(b^m)\). | Có thể tăng theo cấp số nhân; cận thô \(O(b^m)\). | Chất lượng heuristic ảnh hưởng lớn; không có bảo đảm tối ưu chung. |
| **A\*** | Có thể tăng theo cấp số nhân ở trường hợp xấu; phụ thuộc heuristic và phân bố chi phí. | Có thể tăng theo cấp số nhân vì phải lưu frontier. | Heuristic hữu ích thường giảm số nút mở rộng, nhưng không bảo đảm tiết kiệm RAM cho mọi đầu vào. |

Các công thức dạng \(b^d\) cho thấy **bùng nổ tổ hợp**: khi tăng độ sâu thêm một mức, số nút ở tầng cuối có thể nhân lên gần \(b\) lần. Đây là lý do BFS/A* có thể hết bộ nhớ rất sớm dù thuật toán đúng về mặt lý thuyết.

### 5.1. Đồ thị hữu hạn: dùng \(V\) và \(E\)

Nếu ta có **đồ thị hữu hạn biểu diễn tường minh**, đánh dấu mỗi trạng thái đã thăm đúng cách và duyệt danh sách kề, phân tích thường thuận tiện hơn:

| Thuật toán | Thời gian thường gặp | Bộ nhớ bổ sung điển hình |
| --- | --- | --- |
| BFS hoặc DFS | \(O(V+E)\) để duyệt các đỉnh/cạnh đạt được. | \(O(V)\) cho frontier/stack và visited, không tính bộ nhớ chứa sẵn đồ thị. |
| UCS (Dijkstra) | \(O((V+E)\log V)\) với cách cài hàng đợi ưu tiên phù hợp, và chi phí cạnh không âm. | \(O(V)\) cho bảng khoảng cách và hàng đợi có thao tác cập nhật ưu tiên; cài đặt heap có bản sao mục có thể giữ nhiều hơn. |
| A* với heuristic nhất quán | Có thể có cận kiểu \(O((V+E)\log V)\) khi xử lý mỗi trạng thái tối đa một lần và cài đặt hàng đợi phù hợp, **chưa tính chi phí tính heuristic**. | Thường \(O(V)\) cho bảng trạng thái và hàng đợi ưu tiên được quản lý thích hợp. |

Đây là cận theo **kích thước đồ thị đã có**; chúng không đảm bảo việc *tạo ra hoặc lưu trữ* đồ thị từ một bài toán tổ hợp là rẻ. Nếu lập trình bằng `heapq` và thêm nhiều bản ghi của cùng trạng thái thay vì cập nhật ưu tiên, kích thước heap có thể vượt \(V\) và tiến gần số lần cải thiện đường đi/cạnh được xem xét; cần đo đúng cấu trúc dữ liệu thực tế.

### 5.2. Ước lượng bộ nhớ bằng ví dụ cụ thể

Với \(b=3\), \(d=5\), tầng cuối của cây đầy đủ có \(3^5=243\) nút. BFS phải có lúc giữ một frontier rộng cỡ một tầng; nếu đích được kiểm tra lúc **lấy** nút ra và các nút khác ở tầng 5 tiếp tục bị mở rộng, frontier có thể chứa thêm nhiều nút tầng 6. Trong khi đó IDS dùng ngăn xếp theo nhánh và các lựa chọn chưa duyệt, quy mô tăng chủ yếu theo \(b\cdot d\).

Không nên biến những công thức tiệm cận này thành số MB chính xác: một nút Python chứa chuỗi, đường đi và đối tượng có thể lớn hơn nhiều so với một cấu trúc lưu bằng mảng số nguyên; heap, bảng băm và bộ thu gom rác cũng làm thay đổi RAM thực tế.

## 6. Thực hành: cài đặt BFS, UCS, A* và Greedy trên một đồ thị

Đoạn mã Python sau chỉ dùng thư viện chuẩn. Các con số trong đồ thị là dữ liệu **giả định để đối chiếu**; đầu ra giúp quan sát tính tối ưu và cách các thuật toán ưu tiên nút.

Heuristic được chọn:

| Trạng thái | S | A | B | C | G |
| --- | ---: | ---: | ---: | ---: | ---: |
| \(h\) | 3 | 1 | 2 | 1 | 0 |

Các giá trị này **không vượt quá** chi phí còn lại tối ưu trong đồ thị đã cho, và nhất quán với từng cạnh. Chẳng hạn từ A còn chi phí 2, heuristic 1 là cận dưới hợp lệ. Greedy có thể chọn A vì \(h(A)=1<h(B)=2\), nhưng A dẫn đến đường đắt hơn.

```python
from collections import deque
from heapq import heappop, heappush
from itertools import count

graph = {
    "S": [("A", 2), ("B", 1)],
    "A": [("G", 2)],
    "B": [("C", 1)],
    "C": [("G", 1)],
    "G": [],
}
h = {"S": 3, "A": 1, "B": 2, "C": 1, "G": 0}


def bfs(start, goal):
    frontier = deque([(start, [start], 0)])
    discovered = {start}
    processed = 0
    peak_frontier = 1

    while frontier:
        state, path, g = frontier.popleft()
        processed += 1
        if state == goal:
            return path, g, processed, peak_frontier

        for nxt, cost in graph[state]:
            if nxt not in discovered:
                discovered.add(nxt)
                frontier.append((nxt, path + [nxt], g + cost))
        peak_frontier = max(peak_frontier, len(frontier))
    return None


def priority_search(start, goal, heuristic):
    # heuristic=lambda state: 0 -> UCS
    # heuristic=lambda state: h[state] -> A*
    serial = count()
    frontier = [(heuristic(start), next(serial), 0, start, [start])]
    best_g = {start: 0}
    processed = 0
    peak_frontier = 1

    while frontier:
        _, _, g, state, path = heappop(frontier)
        if g != best_g.get(state):
            continue  # Mục cũ trong heap, đã có đường rẻ hơn.

        processed += 1
        if state == goal:  # Chỉ dừng sau khi LẤY đích khỏi heap.
            return path, g, processed, peak_frontier

        for nxt, edge_cost in graph[state]:
            if edge_cost < 0:
                raise ValueError("UCS/A* yêu cầu chi phí cạnh không âm")
            new_g = g + edge_cost
            if new_g < best_g.get(nxt, float("inf")):
                best_g[nxt] = new_g
                heappush(frontier, (
                    new_g + heuristic(nxt),
                    next(serial), new_g, nxt, path + [nxt]
                ))
        peak_frontier = max(peak_frontier, len(frontier))
    return None


def greedy(start, goal):
    serial = count()
    frontier = [(h[start], next(serial), start, [start], 0)]
    discovered = {start}
    while frontier:
        _, _, state, path, g = heappop(frontier)
        if state == goal:
            return path, g
        for nxt, cost in graph[state]:
            if nxt not in discovered:
                discovered.add(nxt)
                heappush(
                    frontier, (h[nxt], next(serial), nxt,
                               path + [nxt], g + cost)
                )
    return None


print("BFS   :", bfs("S", "G"))
print("UCS   :", priority_search("S", "G", lambda state: 0))
print("A*    :", priority_search("S", "G", lambda state: h[state]))
print("Greedy:", greedy("S", "G"))
```

**Kết quả quan trọng cần kiểm tra:**

- **BFS:** đường \(S\to A\to G\), 2 bước, chi phí **4**.
- **UCS:** đường \(S\to B\to C\to G\), 3 bước, chi phí **3**.
- **A\*:** cũng tìm đường \(S\to B\to C\to G\), chi phí **3** với heuristic nêu trên.
- **Greedy:** chọn \(S\to A\to G\), chi phí **4**.

Biến `processed` đếm **nút hợp lệ đã lấy ra khỏi frontier**, bao gồm cả nút đích; đây không hoàn toàn là số *nút mở rộng* nếu định nghĩa “mở rộng” chỉ tính các nút được sinh con. `peak_frontier` đo kích thước hàng đợi đỉnh trong lần chạy. Hai phép đo này hỗ trợ quan sát, **chưa phải** thời gian chạy hoặc lượng RAM chính xác. Mã giữ bản sao `path` trong mỗi phần tử frontier để dễ học; cài đặt hiệu quả hơn thường lưu **con trỏ cha**, tránh sao chép cả đường ở mỗi bước.

**Vì sao cần cập nhật \(best\_g\)?** Trong đồ thị, G có thể được phát hiện lần đầu qua đường chi phí 4 nhưng sau đó được tìm qua đường chi phí 3. Nếu dừng ngay khi **sinh ra** G, UCS/A* có thể trả lời quá sớm. Nếu đánh dấu G đã thăm rồi không cho cải thiện, ta cũng có thể đánh mất lời giải tối ưu. Code dùng bảng chi phí tốt nhất và bỏ qua mục heap lỗi thời; với heuristic không nhất quán, việc tiếp tục xử lý một trạng thái đã từng lấy ra nếu có chi phí tốt hơn là dạng **mở lại** cần thiết.

## 7. Cạm bẫy khi áp dụng khái niệm tối ưu và độ phức tạp

### 7.1. Đồ thị và cây tìm kiếm không giống nhau

Một trạng thái có thể được đến bằng nhiều đường. Tìm kiếm **trên cây** có thể xét cùng trạng thái nhiều lần; tìm kiếm **trên đồ thị** thường dùng tập đã thăm hoặc bảng chi phí tốt nhất. Điều này có thể giảm thời gian mạnh nhưng làm tăng bộ nhớ và đòi hỏi quản lý trùng lặp đúng để giữ tính tối ưu.

Nếu mỗi cạnh có cùng chi phí và chỉ cần một đường ít bước, BFS có thể đánh dấu trạng thái ngay khi **đưa vào queue**. Với UCS/A*, việc phát hiện một trạng thái **chưa chắc** đồng nghĩa đã biết chi phí tốt nhất, nên phải cho phép cải thiện \(g\).

### 7.2. Kiểm tra đích không đúng thời điểm

Trong BFS chi phí đơn vị, dừng khi phát hiện một đích ở tầng nông nhất là an toàn. Với UCS và A* tìm chi phí tối thiểu, điều kiện dừng tiêu chuẩn là **khi lấy trạng thái đích có đường đi tốt nhất khỏi hàng đợi ưu tiên**, dưới các giả định đúng. Dừng ngay khi phát hiện bất kỳ cạnh nào dẫn đến đích có thể trả về đường đi đắt hơn.

### 7.3. Chi phí âm hoặc heuristic không hợp lệ

- UCS/Dijkstra không được áp dụng như một phương pháp tìm đường ngắn nhất thông thường khi có cạnh chi phí âm; có thể cần thuật toán khác và phải xét chu trình âm.
- A* dùng heuristic **đánh giá quá cao** có thể vẫn tìm được đường, nhưng mất bảo đảm tối ưu. Heuristic nhất quán là điều kiện mạnh, có lợi cho graph search.
- Khi chi phí có nhiều thành phần (thời gian, nhiên liệu, rủi ro), cần thống nhất mục tiêu hoặc mô hình nhiều tiêu chí trước khi nói một đường là “tối ưu”.

### 7.4. Dừng vì giới hạn tài nguyên không chứng minh thuật toán thiếu đầy đủ

BFS là đầy đủ theo giả định lý thuyết nhưng có thể hết RAM với bản đồ lớn. Thất bại do giới hạn RAM phải được báo là **resource exhausted**. Tương tự, đặt thời gian chờ 1 giây và không có lời giải không đủ bằng chứng để khẳng định thuật toán không đầy đủ về mặt lý thuyết.

Ngược lại, cho một thuật toán chạy không giới hạn trên đồ thị vô hạn cũng không bảo đảm tìm được lời giải. Đánh giá phải nêu rõ **mô hình không gian, cận tài nguyên và điều kiện thuật toán**.

## 8. Thiết kế phép so sánh thực nghiệm công bằng

Phân tích tiệm cận cho biết xu hướng xấu nhất; một dự án thật còn cần benchmark trên các bài toán đại diện cho dữ liệu triển khai.

### 8.1. Chuẩn bị bộ tình huống

Lấy nhiều đồ thị có kích thước, mật độ cạnh, mức độ trùng trạng thái và chi phí bước khác nhau. Nên có tình huống:

- Đích rất nông và đích rất sâu.
- Nhánh dài, ngõ cụt hoặc chu trình.
- Bước di chuyển có cùng chi phí và bước có chi phí không đồng đều.
- Có lời giải và **không có lời giải** trên đồ thị hữu hạn.
- Đồ thị thưa và đồ thị dày; trường hợp có nhiều đường đến cùng trạng thái.
- Heuristic gần với chi phí thật, heuristic bằng 0 và heuristic thiếu thông tin (đều cần thỏa điều kiện bảo đảm khi so A* tối ưu).

Với thuật toán dùng heuristic học từ dữ liệu, tập bài để **thiết kế/chọn heuristic** phải được tách khỏi tập bài dùng để **báo cáo kết quả cuối**, tương tự phân chia train/validation/test trong học máy. Dù heuristic không học từ dữ liệu, việc liên tục chỉnh tham số sau khi xem kết quả benchmark cuối cũng làm phép so sánh thiếu khách quan.

### 8.2. Ghi những chỉ số phù hợp

| Chỉ số | Ý nghĩa và cách đọc |
| --- | --- |
| **Tỷ lệ giải được** (*success rate*) | Số bài giải được / số bài khảo sát, trong cùng giới hạn thời gian và bộ nhớ. |
| **Chi phí lời giải \(C\)** | Tổng chi phí đường đi thực tế, không chỉ độ sâu. |
| **Độ lệch tối ưu** | Khi biết \(C^*>0\), tỷ lệ \(C/C^*\ge1\) hoặc chênh lệch \(C-C^*\); cần nêu cách biết \(C^*\). |
| **Thời gian chạy** | Thời gian thực đo trong cùng môi trường; có thể báo trung vị và phân vị 90/95 để nhìn trường hợp chậm. |
| **Số nút sinh/mở rộng** | Chỉ số máy tính ít phụ thuộc phần cứng hơn, nhưng cần định nghĩa đếm nhất quán. |
| **Frontier lớn nhất** | Ước lượng áp lực lên cấu trúc lưu trạng thái trong tìm kiếm. |
| **Bộ nhớ đỉnh** | RAM đỉnh với định nghĩa đo rõ ràng; nên bao gồm visited/best-cost nếu tính bộ nhớ thuật toán. |
| **Lý do dừng** | Thành công, chứng minh vô nghiệm, cutoff, timeout hoặc hết bộ nhớ. |

Nếu có trường hợp chi phí tối ưu \(C^*=0\), **không chia cho \(C^*\)** để tính tỷ lệ; thay bằng chênh lệch tuyệt đối hoặc quy tắc được định nghĩa riêng. Với các bài timeout, trung bình thời gian chỉ trên những bài giải được có thể tạo thiên lệch: cần báo song song **tỷ lệ giải thành công** và thời gian của tập bài được giải, hoặc dùng cách phân tích dữ liệu kiểm duyệt phù hợp.

### 8.3. Quy trình benchmark

1. Cố định tập đồ thị, mục tiêu, định nghĩa chi phí, thứ tự hành động và điều kiện dừng cho mọi thuật toán.
2. Chọn cấu hình/heuristic bằng tập bài phát triển; không điều chỉnh sau khi xem kết quả tập đánh giá cuối.
3. Chạy mỗi thuật toán với **cùng giới hạn thời gian và bộ nhớ**, cùng môi trường phần cứng, và ghi cả trạng thái dừng.
4. Kiểm tra đường đi trả về thực sự nối các trạng thái hợp lệ và **tính lại tổng chi phí từ cạnh**, tránh tin tuyệt đối vào số thuật toán tự báo.
5. So sánh cả số trường hợp giải được, chất lượng lời giải, thời gian, đỉnh RAM và số nút. Khi thứ tự giữa các trạng thái đồng hạng ảnh hưởng kết quả, dùng quy tắc cố định hoặc nhiều lần chạy có kiểm soát.
6. Phân tích các nhóm tình huống khiến một thuật toán vượt trội hoặc thất bại. Đừng chỉ nêu một điểm trung bình cho toàn bộ bài toán.

Ví dụ, trên bản đồ nhỏ với bước đều nhau, BFS có thể là lựa chọn đơn giản. Với đường đi có trọng số không âm, UCS cho đường chi phí nhỏ nhất; A* có heuristic admissible/consistent có thể giảm số nút cần xem. Nếu bộ nhớ là giới hạn chính và chỉ cần đường ít bước, IDS có thể phù hợp dù duyệt lại các tầng nông. Nếu chấp nhận lời giải không tối ưu nhưng cần nhanh, Greedy có thể được cân nhắc sau khi đo **chi phí đánh đổi thực tế**.

## 9. Câu hỏi tự luyện

### Đề bài

**Bài 1 — Phân biệt đầy đủ và tối ưu.** Một chương trình DFS luôn tìm được đường đi trên 50 bản đồ hữu hạn đã thử, nhưng đường đi thường dài hơn BFS. Có thể kết luận DFS đầy đủ và tối ưu trên mọi bài toán tìm kiếm không? Vì sao?

**Bài 2 — Phân biệt số bước với chi phí.** Cho hai đường: \(S\to A\to G\) có chi phí hai cạnh là 5 và 5; \(S\to B\to C\to G\) có chi phí ba cạnh là 1, 2, 2. Đường nào ít bước nhất, đường nào rẻ nhất và thuật toán nào có bảo đảm tìm đường rẻ nhất với chi phí không âm?

**Bài 3 — Độ phức tạp.** Trong cây đầy đủ phân nhánh \(b=4\), số nút ở tầng 6 là bao nhiêu? Vì sao BFS có thể ngốn bộ nhớ hơn DFS khi đích sâu?

**Bài 4 — Kiểm tra heuristic.** Robot đi bốn hướng, mỗi bước tốn 1 đơn vị. Đích G ở \((5,5)\), robot ở \((2,3)\). Tính Manhattan. Nếu bổ sung hành động dịch chuyển thẳng tới G tốn 1 đơn vị, heuristic cũ còn admissible không?

**Bài 5 — Đọc báo cáo thực nghiệm.** Thuật toán A hoàn thành 100/100 bài với thời gian trung vị 2 giây; thuật toán B hoàn thành 60/100 bài với thời gian trung vị 0,5 giây **trong số bài hoàn thành**. Có đủ cơ sở nói B nhanh hơn A cho toàn bộ nhu cầu sử dụng không? Nên báo cáo thêm chỉ số nào?

**Bài 6 — Điều kiện A*.** Một heuristic được biết là admissible nhưng không consistent. Nếu A* trên đồ thị đóng trạng thái vĩnh viễn ngay lần đầu lấy khỏi queue, điều gì có thể xảy ra? Cách sửa ở mức ý tưởng là gì?

### Gợi ý đối chiếu

1. Không. Thử nghiệm 50 bản đồ không thay cho bảo đảm toán học; DFS có thể không đầy đủ trên không gian vô hạn và nói chung không tối ưu. Trên đồ thị hữu hạn có visited đúng, DFS đầy đủ theo phạm vi đó.
2. Đường qua A ít bước hơn (2 so với 3) nhưng chi phí 10; đường qua B, C có chi phí 5 và là đường rẻ hơn. UCS bảo đảm tìm đường chi phí tối ưu với điều kiện đã nêu; A* cũng có thể bảo đảm khi heuristic và triển khai phù hợp.
3. Tầng 6 có \(4^6=4096\) nút. BFS lưu nhiều nút cùng tầng trong frontier; DFS trong tìm kiếm trên cây thường chỉ giữ nhánh hiện tại và các lựa chọn chưa thử.
4. Manhattan \(|5-2|+|5-3|=3+2=5\). Với dịch chuyển tới G tốn 1, chi phí còn lại tối ưu có thể là 1, nên ước lượng 5 là **quá cao** và mất tính admissible.
5. Chưa đủ. B chỉ có trung vị trên 60 bài giải được; 40 bài còn lại có thể timeout. Cần báo success rate, thời gian theo cùng giới hạn, tài nguyên, chất lượng đường đi và lý do dừng.
6. Có thể loại bỏ một trạng thái được tìm bằng đường chưa tối ưu, khiến mất bảo đảm đường đi chi phí nhỏ nhất. Cho phép **mở lại** trạng thái khi phát hiện \(g\) thấp hơn, hoặc dùng heuristic nhất quán nếu muốn tránh reopen.

## Ghi nhớ

- **Đầy đủ** nói về bảo đảm tìm được *một* lời giải khi có lời giải; **tối ưu** nói về bảo đảm tìm đường *chi phí nhỏ nhất*. Luôn nêu điều kiện của không gian tìm kiếm.
- **BFS/IDS** ưu tiên độ sâu nông; chỉ tối ưu chi phí khi mọi bước có cùng chi phí. **UCS** ưu tiên tổng chi phí đã đi; **A*** kết hợp chi phí đã đi và heuristic có cơ sở.
- **DFS** tiết kiệm bộ nhớ ở dạng tìm kiếm trên cây nhưng có thể đi vào nhánh quá sâu; **Greedy** có thể nhanh nhưng không bảo đảm tối ưu.
- **Thời gian và RAM** phải được xem cùng nhau. Công thức theo \(b,d,m\) giải thích bùng nổ tổ hợp, còn số đo thực tế phụ thuộc đồ thị, cài đặt, heuristic và giới hạn tài nguyên.
- Trong triển khai, hãy đo **tỷ lệ giải được, tính hợp lệ, chi phí lời giải, thời gian, số nút và bộ nhớ đỉnh** trên một tập tình huống đại diện. Chỉ khi đã hiểu các đánh đổi đó mới quyết định có cần thay đổi chiến lược tìm kiếm, thiết kế heuristic hoặc áp dụng học máy để cải thiện hiệu năng.
