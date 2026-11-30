# Mô hình hóa quan hệ thành đồ thị để duyệt và tìm đường

Khi mở bản đồ một khuôn viên, tìm chuỗi bài học tiên quyết, phân tích những dịch vụ phụ thuộc nhau hoặc xác định đường truyền giữa hai máy tính, ta đang giải những bài toán có một điểm chung: **các đối tượng được nối với nhau bằng những quan hệ**. Liệt kê riêng từng đối tượng là chưa đủ; điều quan trọng nằm ở việc **đối tượng nào liên quan đến đối tượng nào**, quan hệ có hướng hay không, và việc di chuyển qua quan hệ có chi phí bao nhiêu.

**Đồ thị (graph)** cung cấp mô hình toán học gọn và linh hoạt cho những bài toán ấy. Sau khi mô hình hóa, ta có thể dùng **BFS** để tìm đường có ít bước nhất trên đồ thị không trọng số, **DFS** để khám phá các đỉnh có thể đến được, hoặc **Dijkstra** để tìm đường có tổng chi phí nhỏ nhất khi trọng số cạnh không âm. Tuy nhiên, thuật toán chỉ đúng với **mô hình và giả định đầu vào** đã chọn: một đường ít chặng chưa chắc nhanh nhất, và quan hệ một chiều không thể tùy ý xem thành hai chiều.

Bài này thuộc phần **Thiết kế thuật toán** của nền tảng khoa học máy tính, kết nối tư duy mô hình hóa, cấu trúc dữ liệu, độ phức tạp, logic chứng minh, lập trình và những ứng dụng thực tế trên hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Chuyển mô tả quan hệ trong thực tế thành tập **đỉnh** và **cạnh**, chọn đúng hướng và trọng số.
2. Phân biệt đồ thị vô hướng/có hướng, có trọng số/không trọng số, đường đi, chu trình và khả năng đến được.
3. Biểu diễn đồ thị bằng **danh sách cạnh**, **danh sách kề** và **ma trận kề**, so sánh chi phí lưu trữ và truy vấn.
4. Áp dụng BFS, DFS để duyệt đồ thị có chu trình mà không lặp vô hạn.
5. Dựng lại đường đi bằng **bảng cha** (*parent/predecessor*).
6. Phân biệt **ít cạnh nhất** với **tổng trọng số nhỏ nhất**; chọn BFS hoặc Dijkstra theo yêu cầu.
7. Giải thích tính đúng cơ bản và độ phức tạp của từng thuật toán.
8. Kiểm thử trường hợp không có đường, đỉnh trùng, hòa chi phí, cạnh một chiều, trọng số âm và dữ liệu thay đổi.

## 1. Khi nào một quan hệ trở thành đồ thị?

Một đồ thị thường được ký hiệu:

\[
G=(V,E).
\]

Trong đó:

- **V (vertices)** là tập **đỉnh**: trạm xe, ngã rẽ, trang web, người dùng, dịch vụ, môn học hoặc trạng thái.
- **E (edges)** là tập **cạnh**: đường nối giữa hai trạm, liên kết giữa trang, quan hệ kết bạn, yêu cầu dịch vụ hoặc điều kiện tiên quyết.

### 1.1. Vô hướng hay có hướng?

**Đồ thị vô hướng:** cạnh giữa A và B có thể đi theo **cả hai chiều**, ký hiệu \(\{A,B\}\). Ví dụ hai tòa nhà nối bằng lối đi bộ cho phép đi hai chiều.

**Đồ thị có hướng:** cạnh \((A,B)\) có chiều **từ A sang B**; có cạnh A → B **không có nghĩa** tồn tại B → A. Ví dụ:

- Đường một chiều.
- Trang A chứa hyperlink đến trang B.
- Môn “Nhập môn lập trình” là điều kiện tiên quyết của “Cấu trúc dữ liệu”.
- Dịch vụ X gọi dịch vụ Y, không nhất thiết có chiều gọi ngược lại.

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    C["C"] --- D["D"]
~~~

Trong sơ đồ, A → B là cạnh có hướng; C — D biểu diễn cạnh vô hướng. **Chọn sai hướng có thể tạo ra một con đường không tồn tại ngoài đời.**

### 1.2. Có trọng số hay không trọng số?

Với mỗi cạnh \(e\), đồ thị có trọng số gắn một số \(w(e)\):

- **Thời gian** di chuyển, ví dụ 4 phút.
- **Quãng đường** tính theo mét.
- **Chi phí** vận chuyển hoặc sử dụng dịch vụ.
- **Độ trễ** của một kết nối mạng.

Nếu tất cả cạnh được xem là có chi phí như nhau, ta có thể giải bài toán tìm đường **ít cạnh nhất** trên đồ thị không trọng số (hoặc mọi cạnh có trọng số đơn vị). Nhưng nếu thời gian các cạnh khác nhau, tối thiểu số cạnh **không nhất thiết** tối thiểu thời gian.

Đơn vị và ý nghĩa trọng số phải được phát biểu rõ. Không thể cộng trực tiếp “3 phút” với “5 đồng” để tối ưu nếu chưa có hàm mục tiêu thống nhất.

### 1.3. Thuật ngữ cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Hai đỉnh kề nhau | Có cạnh nối trực tiếp theo quan hệ đang xét | A kề B |
| Bậc của đỉnh | Số cạnh liên thuộc; đồ thị có hướng phân biệt bậc vào và bậc ra | B có ba hàng xóm |
| Đường đi (*path*) | Dãy đỉnh nối bằng các cạnh hợp lệ | A → B → D → F |
| Độ dài theo chặng | Số cạnh được đi qua | A → B → D → F có 3 cạnh |
| Tổng trọng số | Tổng chi phí trên các cạnh của đường | 4 + 5 + 2 = 11 phút |
| Chu trình (*cycle*) | Đường đi quay về đỉnh đầu theo định nghĩa thích hợp | A → B → C → A |
| Khả năng đến được (*reachability*) | Có tồn tại đường đi từ s đến t không? | Từ A đến được F |
| Thành phần liên thông | Nhóm đỉnh liên thông với nhau trong đồ thị vô hướng | Các đỉnh trong một cụm không tách rời |

**Quy ước của bài:** khi nói “đường đi” tìm từ s tới t, ta ưu tiên dãy không lặp đỉnh trong ví dụ; đối với trọng số không âm, luôn có ít nhất một đường đi ngắn nhất đơn giản nếu có đường đến t. Trường hợp đi qua một cạnh và quay lại có thể được gọi là *walk*; không cần liệt kê mọi walk để tìm đường ngắn nhất.

## 2. Ví dụ xuyên suốt: các tòa nhà trong khuôn viên

Giả sử khuôn viên có sáu địa điểm **A, B, C, D, E, F**. Các lối đi được phép theo **hai chiều**, có thời gian di chuyển không âm và không thay đổi trong lúc tính toán.

| Lối đi vô hướng | Thời gian (phút) |
| --- | ---: |
| A — B | 4 |
| A — C | 2 |
| B — D | 5 |
| B — E | 3 |
| C — D | 3 |
| C — E | 8 |
| D — F | 2 |
| E — F | 4 |

Ta muốn trả lời:

1. **Tính liên thông:** Từ A có đến được F không?
2. **Tìm đường bất kỳ:** Có thể đi từ A qua những tòa nhà nào để đến F?
3. **Ít chặng nhất:** Đường từ A đến F có ít cạnh nhất là gì?
4. **Ít thời gian nhất:** Đường từ A đến F có tổng số phút nhỏ nhất là gì?
5. **Khám phá:** Những tòa nhà nào có thể đến được nếu bắt đầu ở A?

Đây là **cùng một đồ thị**, nhưng đầu ra của năm yêu cầu khác nhau.

~~~mermaid
flowchart LR
    A((A)) ---|"4"| B((B))
    A ---|"2"| C((C))
    B ---|"5"| D((D))
    B ---|"3"| E((E))
    C ---|"3"| D
    C ---|"8"| E
    D ---|"2"| F((F))
    E ---|"4"| F
~~~

**Đáp án quan trọng cần nhớ trước khi viết thuật toán:**

- A có thể đến F.
- Đường **A → B → D → F** có **3 cạnh**, tổng thời gian **11 phút**.
- Đường **A → C → D → F** cũng có **3 cạnh**, nhưng chỉ mất **7 phút**.
- Vì vậy, tìm đường ít cạnh nhất có thể trả một phương án **không nhanh nhất**.

Đồ thị này chưa mô hình hóa chờ thang máy, lối đi đóng cửa, thay đổi theo giờ hoặc hạn chế cho xe lăn. Nếu những yếu tố ấy ảnh hưởng đến mục tiêu, phải bổ sung **đỉnh, cạnh, trạng thái hoặc hàm trọng số** tương ứng.

### 2.1. Quy trình mô hình hóa từ yêu cầu thực tế

Trước khi chọn thuật toán, hãy trả lời lần lượt:

1. **Đối tượng nào là đỉnh?** Ở đây là tòa nhà; với bản đồ chi tiết, một tòa nhà có thể cần nhiều cổng vào và trở thành nhiều đỉnh.
2. **Thế nào là một cạnh hợp lệ?** Một lối đi trực tiếp thực sự có thể đi qua.
3. **Cạnh có hướng không?** Ví dụ này cho phép hai chiều. Nếu có đường một chiều, phải lưu riêng cạnh theo chiều được phép.
4. **Có cần trọng số?** Nếu cần ít chặng, có thể bỏ qua thời gian; nếu cần nhanh nhất, phải giữ số phút.
5. **Định nghĩa đường tốt nhất?** Ít bước, ít thời gian, ít chi phí, ít chuyển tuyến hay một tổ hợp có ưu tiên?
6. **Điểm đầu và điểm cuối là gì?** A và F, phải thuộc đồ thị.
7. **Không có đường thì trả gì?** Ví dụ `None` hoặc trạng thái rõ ràng, không trả một đường đi giả.
8. **Có thể thay đổi dữ liệu khi tính không?** Phải quy định sử dụng một bản chụp nhất quán, hoặc chấp nhận kết quả chỉ hợp lệ ở thời điểm tính.

Nếu bước mô hình hóa sai, ngay cả thuật toán được chứng minh đúng cũng có thể cho kết quả không dùng được ngoài đời.

## 3. Ba cách biểu diễn đồ thị trong bộ nhớ

### 3.1. Danh sách cạnh (*edge list*)

Lưu mỗi cạnh dưới dạng `(u, v, weight)`:

~~~text
(A, B, 4)
(A, C, 2)
(B, D, 5)
(B, E, 3)
(C, D, 3)
(C, E, 8)
(D, F, 2)
(E, F, 4)
~~~

Danh sách cạnh tự nhiên khi nhập dữ liệu từ tệp CSV, bảng cơ sở dữ liệu hoặc cần duyệt toàn bộ cạnh. Với đồ thị vô hướng, **mỗi cặp chỉ ghi một dòng** nếu dùng cách biểu diễn này; khi xây dựng danh sách kề sẽ thêm **hai hướng**.

Nhược điểm: nếu muốn biết mọi hàng xóm của một đỉnh u, cách duyệt danh sách cạnh đơn giản có thể phải quét cả tập cạnh.

### 3.2. Danh sách kề (*adjacency list*)

Mỗi đỉnh lưu một danh sách các đỉnh kề, hoặc các cặp `(đỉnh_kề, trọng_số)`:

~~~text
A: (B,4), (C,2)
B: (A,4), (D,5), (E,3)
C: (A,2), (D,3), (E,8)
D: (B,5), (C,3), (F,2)
E: (B,3), (C,8), (F,4)
F: (D,2), (E,4)
~~~

Vì đồ thị ví dụ **vô hướng**, mọi cạnh A — B xuất hiện ở danh sách A và **một lần nữa** ở danh sách B. Đây là **cùng một cạnh vô hướng**, không phải hai lối đi riêng biệt cần đếm hai lần.

Ưu điểm: thao tác “từ u, có thể đi tới đâu?” rất nhanh vì danh sách hàng xóm nằm ngay cạnh u. Với đồ thị thưa (ít cạnh so với số cặp đỉnh có thể có), bộ nhớ thường hiệu quả.

### 3.3. Ma trận kề (*adjacency matrix*)

Với n đỉnh được đánh chỉ số 0..n−1, ma trận \(M\) có \(n\times n\) ô:

- Đồ thị không trọng số: \(M[i][j]=1\) nếu có cạnh, ngược lại 0.
- Đồ thị có trọng số: ô có thể lưu trọng số hoặc một giá trị đặc biệt biểu thị **không có cạnh**.

Một ma trận không trọng số của đồ thị ví dụ:

| | A | B | C | D | E | F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 | 0 | 0 |
| **B** | 1 | 0 | 0 | 1 | 1 | 0 |
| **C** | 1 | 0 | 0 | 1 | 1 | 0 |
| **D** | 0 | 1 | 1 | 0 | 0 | 1 |
| **E** | 0 | 1 | 1 | 0 | 0 | 1 |
| **F** | 0 | 0 | 0 | 1 | 1 | 0 |

Ma trận vô hướng đối xứng qua đường chéo. Tra cứu “có cạnh trực tiếp từ i tới j không?” mất **O(1)** với truy cập mảng; nhưng để liệt kê hàng xóm của i thường phải quét n cột.

**Lưu ý khi dùng trọng số:** không nên dùng **0** làm ký hiệu “không có cạnh” nếu đồ thị cho phép cạnh có trọng số 0. Hãy dùng một giá trị phân biệt như `None` hoặc vô cực theo hợp đồng dữ liệu.

### 3.4. So sánh chi phí biểu diễn

Ký hiệu \(V\) là **số đỉnh** và \(E\) là **số cạnh**:

| Biểu diễn | Bộ nhớ điển hình | Liệt kê hàng xóm của u | Kiểm tra cạnh u → v |
| --- | --- | --- | --- |
| Danh sách cạnh | O(V + E), nếu lưu cả tập đỉnh | O(E) nếu quét toàn bộ | O(E) nếu quét |
| Danh sách kề bằng list | O(V + E) | O(deg(u)) | O(deg(u)) nếu dò list |
| Ma trận kề | O(V²) | O(V) | O(1) |

Với danh sách kề lưu bằng **tập hợp hoặc bảng băm** cho hàng xóm, kiểm tra cạnh có thể đạt **O(1) trung bình** theo mô hình băm, đổi lại cách tổ chức và chi phí bộ nhớ. Độ phức tạp trên là quy ước phổ biến trong mô hình RAM; hiệu năng thực tế còn phụ thuộc cấu trúc, bộ nhớ đệm và kiểu nhãn đỉnh.

## 4. Duyệt đồ thị: vì sao cần đánh dấu đã thăm?

Khác với một danh sách chỉ đi từ đầu đến cuối, đồ thị có thể chứa **chu trình** và nhiều con đường dẫn về cùng một đỉnh.

Ở khuôn viên, ta có chu trình A → B → D → C → A. Nếu chỉ “đến đỉnh nào thì lại duyệt tất cả hàng xóm” mà không ghi nhớ trạng thái, thuật toán có thể liên tục quay lại những đỉnh cũ.

Vì vậy BFS và DFS thường duy trì:

- **Tập đã thăm/đã phát hiện** (`visited` hoặc `seen`).
- **Cấu trúc chờ xử lý:** hàng đợi (*queue*) của BFS hoặc ngăn xếp (*stack*) của DFS.
- **Bảng cha** (`parent`) nếu muốn dựng lại một đường đi.

~~~mermaid
flowchart TD
    A["Chọn đỉnh bắt đầu s"] --> B["Đánh dấu s đã phát hiện"]
    B --> C["Đưa s vào cấu trúc chờ"]
    C --> D{"Còn đỉnh chờ?"}
    D -- "Không" --> Z["Kết thúc duyệt"]
    D -- "Có" --> E["Lấy đỉnh u"]
    E --> F["Duyệt các hàng xóm v của u"]
    F --> G{"v đã phát hiện?"}
    G -- "Có" --> D
    G -- "Chưa" --> H["Đánh dấu v;<br/>ghi parent[v] = u;<br/>đưa v vào chờ"]
    H --> D
~~~

Sơ đồ trên mô tả ý tưởng khái quát; chi tiết “lấy đỉnh tiếp theo” và thứ tự xử lý hàng xóm khác nhau giữa BFS và DFS.

**Phân biệt quan trọng:** đồ thị có chu trình **không đồng nghĩa** thuật toán duyệt phải chạy mãi. Việc đánh dấu đã phát hiện bảo đảm mỗi đỉnh được xử lý trong phạm vi thích hợp.

## 5. BFS: duyệt theo lớp và tìm đường ít cạnh nhất

**Breadth-First Search (BFS)** sử dụng **hàng đợi FIFO** (*first in, first out*). Nó khám phá các đỉnh theo số cạnh tối thiểu tính từ đỉnh bắt đầu:

- Lớp 0: chính đỉnh s.
- Lớp 1: các đỉnh kề trực tiếp chưa phát hiện.
- Lớp 2: các đỉnh mới có thể tới bằng hai cạnh.
- Tiếp tục cho đến khi hết đỉnh có thể đến hoặc gặp mục tiêu.

### 5.1. Giả mã BFS tìm đường

~~~text
BFS_PATH(graph, start, goal):
    KIỂM_TRA start, goal thuộc graph

    queue  ← hàng đợi chứa start
    parent ← {start: KHÔNG_CÓ}

    TRONG KHI queue chưa rỗng:
        u ← LẤY_ĐẦU(queue)

        NẾU u = goal:
            TRẢ VỀ đường dựng lại từ parent

        VỚI MỖI v thuộc hàng_xóm(u), theo thứ tự xác định:
            NẾU v chưa nằm trong parent:
                parent[v] ← u
                THÊM_CUỐI(queue, v)

    TRẢ VỀ KHÔNG_CÓ_ĐƯỜNG
~~~

Dùng `parent` như tập đã phát hiện giúp **đánh dấu ngay khi đưa vào hàng đợi**, không phải đợi đến khi lấy ra. Điều này tránh thêm cùng một đỉnh nhiều lần từ những đỉnh cha khác nhau và giúp giữ cha được tìm thấy đầu tiên.

### 5.2. Vết duyệt BFS trên khuôn viên

Giả sử các hàng xóm được lưu theo thứ tự:

~~~text
A: B, C
B: A, D, E
C: A, D, E
D: B, C, F
E: B, C, F
F: D, E
~~~

| Lượt | Lấy khỏi queue | Đỉnh mới được phát hiện | Queue sau lượt |
| ---: | --- | --- | --- |
| Khởi tạo | — | A | [A] |
| 1 | A | B, C | [B, C] |
| 2 | B | D, E | [C, D, E] |
| 3 | C | Không có | [D, E] |
| 4 | D | F | [E, F] |
| 5 | E | Không có | [F] |
| 6 | F | Đạt mục tiêu | [] |

Bảng cha được tạo:

~~~text
parent[A] = None
parent[B] = A
parent[C] = A
parent[D] = B
parent[E] = B
parent[F] = D
~~~

Lần ngược từ F: **F ← D ← B ← A**. Đảo chiều nhận đường:

**A → B → D → F**, gồm **3 cạnh**.

### 5.3. Vì sao BFS cho đường ít cạnh nhất?

BFS lấy đỉnh từ hàng đợi theo thứ tự tăng dần **khoảng cách tính bằng số cạnh**. Mọi đỉnh mới được phát hiện từ một đỉnh ở lớp k sẽ thuộc lớp k+1 nếu chưa có đường ngắn hơn đã được phát hiện trước đó.

Do vậy, lần đầu phát hiện v ta có một đường từ s đến v với số cạnh tối thiểu. Khi goal được lấy khỏi hàng đợi (hoặc khi được phát hiện, nếu thuật toán dừng ở thời điểm đó một cách nhất quán), đường dựng từ parent có **ít cạnh nhất**.

**Giới hạn:** lập luận này tối ưu theo **số cạnh**, không theo tổng phút hoặc tổng tiền nếu mỗi cạnh có trọng số khác nhau.

### 5.4. Dừng sớm và nhiều đường đồng hạng

BFS được phép dừng khi đã chứng minh tìm được mục tiêu ở lớp nhỏ nhất; không cần đi hết các đỉnh khác nếu chỉ cần một đường.

Ở ví dụ, A → C → D → F cũng có 3 cạnh. BFS chọn đường nào phụ thuộc thứ tự hàng xóm và quy tắc ghi cha. Nếu yêu cầu **mọi đường có số cạnh ít nhất**, thuật toán cần lưu thêm thông tin về nhiều tiền nhiệm cùng lớp và thiết kế bước liệt kê; một bảng cha đơn chỉ trả **một** đường.

## 6. DFS: đi sâu để khám phá khả năng đến được

**Depth-First Search (DFS)** ưu tiên đi sâu theo một nhánh trước khi quay lại xét nhánh khác. Có thể triển khai bằng **đệ quy** (call stack) hoặc **ngăn xếp tường minh**.

### 6.1. Giả mã DFS đệ quy

~~~text
DFS_VISIT(u):
    đánh dấu u đã thăm
    ghi nhận u
    VỚI MỖI v thuộc hàng_xóm(u):
        NẾU v chưa được thăm:
            DFS_VISIT(v)
~~~

Với đồ thị hữu hạn và kiểm tra đã thăm, mỗi đỉnh chỉ được thăm một lần. DFS có thể phục vụ:

- Kiểm tra có đường đi từ s đến t hay không.
- Tìm **một đường đi**, không nhất thiết ít chặng hay ít thời gian.
- Phân tích thành phần liên thông của đồ thị vô hướng.
- Phát hiện chu trình bằng trạng thái duyệt phù hợp.
- Sắp xếp topo trên đồ thị có hướng không chu trình (DAG), nếu bổ sung thuật toán thích hợp.

### 6.2. BFS và DFS khác nhau ở đâu?

| Tiêu chí | BFS | DFS |
| --- | --- | --- |
| Cấu trúc điều khiển | Queue FIFO | Call stack hoặc stack LIFO |
| Hướng khám phá | Theo các lớp khoảng cách | Đi sâu rồi quay lui |
| Bảo đảm ít cạnh nhất trong đồ thị không trọng số | Có | Không |
| Tìm một đường bất kỳ | Có | Có |
| Duyệt mọi đỉnh tới được | Có | Có |
| Thời gian với danh sách kề | O(V + E) | O(V + E) |

Ví dụ DFS đi từ A có thể đi qua A → B → E → F trước khi xét một nhánh khác, tùy thứ tự hàng xóm. Đường tìm được bằng DFS **không tự động** là đường ít cạnh nhất.

### 6.3. Lưu ý về đệ quy

DFS đệ quy dễ đọc nhưng có thể gặp **giới hạn độ sâu lời gọi** trong một số ngôn ngữ hoặc môi trường chạy khi đồ thị là một chuỗi rất dài. Dùng stack tường minh có thể tránh giới hạn đệ quy của ngôn ngữ, nhưng vẫn cần bộ nhớ tương ứng với số đỉnh trên đường duyệt.

Với đồ thị **có hướng**, phát hiện chu trình không thể chỉ dựa vào câu hỏi “có đỉnh đã thăm hay chưa”: một cạnh tới đỉnh đã xử lý xong không nhất thiết tạo chu trình. Thường cần phân biệt các trạng thái **chưa thăm**, **đang ở ngăn xếp đệ quy**, và **đã xử lý xong**.

## 7. Tìm đường ít thời gian: vì sao BFS chưa đủ?

Trong đồ thị khuôn viên, các cạnh mang số phút khác nhau. Ta muốn:

\[
\min_{\text{đường }P:A\leadsto F}
\sum_{e\in P}w(e).
\]

So sánh một số đường:

| Đường đi | Số cạnh | Tổng phút |
| --- | ---: | ---: |
| A → B → D → F | 3 | 4 + 5 + 2 = 11 |
| A → B → E → F | 3 | 4 + 3 + 4 = 11 |
| A → C → D → F | 3 | 2 + 3 + 2 = **7** |
| A → C → E → F | 3 | 2 + 8 + 4 = 14 |

Các đường có **cùng 3 cạnh** nhưng tổng trọng số khác nhau. BFS theo thứ tự trong phần 5 trả A → B → D → F, tức 11 phút, nên **không đạt mục tiêu ít thời gian nhất**.

Muốn tìm chi phí nhỏ nhất, ta dùng một thuật toán có tính đến **trọng số**. Với giả định **mọi trọng số cạnh không âm**, lựa chọn cơ bản là **Dijkstra**.

## 8. Dijkstra: mở rộng đỉnh có chi phí tạm thời nhỏ nhất

Thuật toán **Dijkstra** duy trì:

- `dist[v]`: chi phí tốt nhất đã biết từ s đến v.
- `parent[v]`: đỉnh đứng trước v trên đường tốt nhất đã biết.
- Một **hàng đợi ưu tiên** (*priority queue / min-heap*) để lấy đỉnh có khoảng cách tạm thời nhỏ nhất.

Khởi tạo `dist[start] = 0`, các đỉnh khác có thể coi là vô cực. Mỗi lần lấy đỉnh u có chi phí nhỏ nhất đang chờ, thuật toán thử **nới lỏng cạnh** (*relaxation*) từ u sang v:

\[
\text{nếu }\operatorname{dist}[u]+w(u,v)
<\operatorname{dist}[v],
\text{ thì cập nhật }\operatorname{dist}[v]\text{ và parent}[v].
\]

### 8.1. Giả mã

~~~text
DIJKSTRA(graph, start):
    YÊU_CẦU: mọi trọng số cạnh >= 0

    dist[start] ← 0
    dist[v khác start] ← VÔ_CỰC
    parent[start] ← KHÔNG_CÓ
    min_heap ← [(0, start)]

    TRONG KHI min_heap không rỗng:
        (d, u) ← lấy phần tử có d nhỏ nhất
        NẾU d khác dist[u]: BỎ_QUA (mục heap cũ)

        VỚI MỖI (v, weight) thuộc hàng_xóm(u):
            candidate ← d + weight
            NẾU candidate < dist[v]:
                dist[v] ← candidate
                parent[v] ← u
                thêm (candidate, v) vào min_heap

    TRẢ VỀ dist và parent
~~~

Khi chỉ tìm đường tới một đích cụ thể, có thể kết thúc ngay khi đích được **lấy ra khỏi min-heap với khoảng cách còn hiệu lực**. Không nên kết thúc lúc đích **đầu tiên được đưa vào heap**: lúc đó vẫn có thể còn một đường rẻ hơn chưa được tìm thấy.

### 8.2. Lần theo Dijkstra từ A

Các mốc cập nhật chính:

| Bước | Đỉnh có chi phí nhỏ nhất được xử lý | Các khoảng cách cải thiện |
| ---: | --- | --- |
| Khởi tạo | — | A = 0 |
| 1 | A (0) | B = 4, C = 2 |
| 2 | C (2) | D = 5, E = 10 |
| 3 | B (4) | E giảm còn 7; D vẫn 5 |
| 4 | D (5) | F = 7 |
| Tiếp theo | E (7) hoặc F (7), tùy quy tắc phá hòa | Không có đường tới F rẻ hơn 7 |

Khi F được lấy ra với chi phí 7, bảng cha cho kết quả:

~~~text
parent[F] = D
parent[D] = C
parent[C] = A
~~~

Đường ngắn nhất theo trọng số là **A → C → D → F**, tổng **7 phút**.

### 8.3. Vì sao trọng số không âm là điều kiện quan trọng?

Dijkstra dựa vào nguyên tắc: khi u được lấy ra với khoảng cách nhỏ nhất còn hiệu lực, sẽ không có một đường đi chưa khám phá nào **đi vòng qua những đỉnh khác rồi làm giảm chi phí của u**, miễn là các cạnh còn lại đều có trọng số không âm.

Nếu có cạnh âm, một đường đến u qua những đỉnh được xử lý muộn có thể rẻ hơn dự đoán hiện tại; chứng minh “chốt” khoảng cách không còn đúng. Khi bài toán có cạnh âm, cần chọn thuật toán thích hợp khác (ví dụ **Bellman–Ford**) và xét khả năng **chu trình âm**.

**Không phải mọi số âm đều vô lý:** trong một số mô hình tối ưu, cạnh có thể đại diện cho *chi phí ròng* hoặc mức giảm chi phí. Nhưng **thời gian di chuyển** không nên là số âm, và việc dùng trọng số âm để biểu diễn thời gian thường là lỗi mô hình hóa.

## 9. Python hoàn chỉnh: tạo đồ thị, BFS, DFS và Dijkstra

Ví dụ sử dụng các nhãn đỉnh `"A"` đến `"F"`, trọng số là số nguyên không âm tính bằng phút. Danh sách kề dưới đây biểu diễn **cạnh vô hướng bằng hai mục có hướng tương ứng**.

~~~python
from collections import deque
from heapq import heappop, heappush


# Mỗi cặp (neighbor, minutes) mô tả một cạnh theo chiều từ
# đỉnh hiện tại tới neighbor. Hai chiều được khai báo đối xứng.
weighted_graph = {
    "A": [("B", 4), ("C", 2)],
    "B": [("A", 4), ("D", 5), ("E", 3)],
    "C": [("A", 2), ("D", 3), ("E", 8)],
    "D": [("B", 5), ("C", 3), ("F", 2)],
    "E": [("B", 3), ("C", 8), ("F", 4)],
    "F": [("D", 2), ("E", 4)],
}


def validate_weighted_graph(graph):
    for u, edges in graph.items():
        for v, minutes in edges:
            if v not in graph:
                raise ValueError(f"Dinh {v} khong co trong graph")
            if type(minutes) is not int or minutes < 0:
                raise ValueError("Trong so phai la so nguyen khong am")


def reconstruct_path(parent, target):
    """parent đã chứa target; trả đường từ start tới target."""
    path = []
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]
    return list(reversed(path))


def bfs_shortest_hops(graph, start, goal):
    """Trả một đường ít cạnh nhất, hoặc None nếu không tới được."""
    if start not in graph or goal not in graph:
        raise ValueError("Dinh bat dau/ket thuc khong ton tai")

    queue = deque([start])
    parent = {start: None}  # cũng là tập đã phát hiện

    while queue:
        u = queue.popleft()
        if u == goal:
            return reconstruct_path(parent, goal)
        for v in graph[u]:
            if v not in parent:
                parent[v] = u
                queue.append(v)

    return None


def dfs_reachable(graph, start):
    """Trả tập đỉnh đến được bằng DFS dùng stack."""
    if start not in graph:
        raise ValueError("Dinh bat dau khong ton tai")

    seen = set()
    stack = [start]
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        for v in reversed(graph[u]):
            if v not in seen:
                stack.append(v)
    return seen


def dijkstra_shortest_minutes(graph, start, goal):
    """Trả (phút tối ưu, đường đi) hoặc (None, None) nếu không tới."""
    if start not in graph or goal not in graph:
        raise ValueError("Dinh bat dau/ket thuc khong ton tai")
    validate_weighted_graph(graph)

    dist = {start: 0}
    parent = {start: None}
    heap = [(0, start)]

    while heap:
        minutes, u = heappop(heap)
        if minutes != dist.get(u):
            continue  # bỏ mục heap cũ sau một lần cải thiện khác

        if u == goal:  # chỉ dừng khi goal được lấy ra hợp lệ
            return minutes, reconstruct_path(parent, goal)

        for v, weight in graph[u]:
            candidate = minutes + weight
            if candidate < dist.get(v, float("inf")):
                dist[v] = candidate
                parent[v] = u
                heappush(heap, (candidate, v))

    return None, None


# Mô hình không trọng số: chỉ giữ tên hàng xóm,
# giữ nguyên thứ tự duyệt trong dữ liệu mẫu.
unweighted_graph = {
    u: [v for v, _ in edges]
    for u, edges in weighted_graph.items()
}

hop_path = bfs_shortest_hops(unweighted_graph, "A", "F")
reachable = dfs_reachable(unweighted_graph, "A")
best_minutes, weighted_path = dijkstra_shortest_minutes(
    weighted_graph, "A", "F"
)

print(hop_path)        # ['A', 'B', 'D', 'F']
print(len(hop_path)-1) # 3 cạnh
print(sorted(reachable))  # ['A', 'B', 'C', 'D', 'E', 'F']
print(best_minutes)    # 7
print(weighted_path)   # ['A', 'C', 'D', 'F']
~~~

### 9.1. Vì sao có `parent`?

Các thuật toán có thể cho biết **khoảng cách tới mục tiêu**, nhưng người dùng cần **dãy tòa nhà cần đi qua**. Khi lần đầu phát hiện đỉnh v trong BFS hoặc khi cải thiện khoảng cách trong Dijkstra, lưu `parent[v] = u` để biết v được nối từ đâu.

Để dựng đường từ A tới F, lần ngược theo `parent` cho tới A (có cha `None`), rồi đảo dãy. Việc dùng `None` cho cha của đỉnh bắt đầu giúp điểm dừng rõ ràng.

**Nếu không tới được đích**, không có cha của đích và ta trả một trạng thái rõ ràng; không nên cố truy cập `parent[goal]` khi khóa ấy chưa tồn tại.

### 9.2. Vì sao Dijkstra cần bỏ mục heap cũ?

Giả sử đầu tiên tìm được một đường tới E tốn 10 phút, sau đó tìm được đường tốt hơn tốn 7 phút. Min-heap đơn giản có thể còn chứa **cả `(10, E)` lẫn `(7, E)`**. Kiểm tra:

~~~python
if minutes != dist.get(u):
    continue
~~~

sẽ bỏ kết quả **không còn là khoảng cách tốt nhất hiện tại**, tránh xử lý vô ích. Đây là cách thường dùng khi thư viện heap không cung cấp thao tác giảm khóa trực tiếp (*decrease-key*).

### 9.3. Quy định dữ liệu đầu vào

Trong bài, ví dụ yêu cầu:

- Các nhãn đỉnh là chuỗi duy nhất và có mặt trong từ điển kề.
- Trọng số là **số nguyên không âm**.
- Mọi đỉnh kề đều được khai báo trong từ điển, kể cả đỉnh không có cạnh nào.
- Đồ thị vô hướng đã được nhập đối xứng ở cả hai chiều.

Hàm `validate_weighted_graph` kiểm tra đỉnh tham chiếu và trọng số cho Dijkstra nhưng **không tự chứng minh tính đối xứng**. Nếu yêu cầu kiểm tra đây là đồ thị vô hướng, cần thêm bước so khớp cạnh ngược và trọng số, hoặc chỉ nhận **danh sách cạnh vô hướng** rồi sinh hai chiều bằng một hàm thống nhất.

## 10. Kiểm chứng kết quả bằng tính đúng và bất biến

Thuật toán đúng không chỉ vì cho kết quả giống một ví dụ. Cần hiểu **điều luôn đúng trong lúc xử lý** và tại sao điều đó dẫn đến kết luận cuối.

### 10.1. BFS: bất biến về lớp

Khi BFS đang chạy:

1. Mọi đỉnh trong `parent` đều có **một đường hợp lệ** từ đỉnh bắt đầu tới nó.
2. Mọi đỉnh được đưa vào hàng đợi **tối đa một lần**, vì được đánh dấu trước khi thêm vào queue.
3. Khi phát hiện v từ u, đường được lưu cho v dài hơn đường tới u đúng **một cạnh**.
4. Hàng đợi xử lý đỉnh theo **khoảng cách số cạnh không giảm**; vì thế đường được ghi ở lần đầu phát hiện có số cạnh nhỏ nhất.

**Khởi tạo:** start có đường dài 0, `parent[start] = None`, queue chứa duy nhất start.

**Duy trì:** khi lấy u ra, mọi hàng xóm chưa phát hiện được gắn cha u và thêm cuối queue. Không ghi đè những đỉnh đã được tìm thấy với khoảng cách ít cạnh hơn hoặc bằng.

**Kết thúc:** khi lấy được goal, bảng cha dựng ra đường có số cạnh ngắn nhất. Nếu queue rỗng mà không có goal, mọi đỉnh đến được đã được khám phá, nên goal không đến được theo đồ thị đã cho.

### 10.2. DFS: bất biến đã thăm

Trong DFS:

- Mỗi đỉnh được **xử lý** một lần sau khi lần đầu lấy ra khỏi stack.
- Mọi đỉnh mới được đưa vào stack phải là hàng xóm của một đỉnh đã xử lý hoặc là start.
- Nếu còn đỉnh đến được mà chưa được xử lý, có đường từ start tới đỉnh đó; dọc đường ấy phải có cạnh từ vùng đã khám phá sang phần chưa khám phá, nên DFS chưa thể kết thúc khi còn khả năng tiến tới đỉnh mới.

Khi stack rỗng, `seen` chứa đúng tập đỉnh đến được từ start. Vì các đỉnh và cạnh hữu hạn, việc xử lý tối đa một lần trên mỗi đỉnh bảo đảm thuật toán kết thúc. Với phiên bản stack đơn giản ở phần 9, một đỉnh **có thể được đẩy lên stack nhiều lần**, nhưng được xử lý đúng một lần nhờ kiểm tra `if u in seen`.

### 10.3. Dijkstra: tính đúng phụ thuộc trọng số không âm

Khi một đỉnh u được lấy ra khỏi min-heap với khoảng cách tốt nhất còn hiệu lực:

- `dist[u]` là chi phí một đường hợp lệ đã tìm thấy từ start tới u, nên là một **cận trên** của chi phí tối ưu.
- Vì u có khoảng cách tạm thời nhỏ nhất, giả sử tồn tại đường rẻ hơn đi qua một đỉnh chưa xử lý sẽ dẫn tới mâu thuẫn với thứ tự ưu tiên: khi các trọng số còn lại không âm, đỉnh chưa xử lý đầu tiên trên đường đó không thể có chi phí vượt `dist[u]` mà vẫn tạo một đường rẻ hơn tới u.
- Do vậy `dist[u]` là **khoảng cách tối ưu** khi u được lấy ra hợp lệ lần đầu theo nguyên tắc của Dijkstra.

Thuật toán chỉ cập nhật khi tìm được đường có tổng trọng số **nhỏ hơn** đường hiện tại. Khi goal được lấy ra hợp lệ, ta có thể trả về khoảng cách tối ưu và dựng lại đường đi từ `parent`.

Lập luận được thiết lập trên một đồ thị **cố định** và các trọng số **không âm**. Nếu trọng số hay cạnh thay đổi trong khi chạy, cần mô hình và phương pháp xử lý khác hoặc tính lại trên bản chụp dữ liệu mới.

## 11. Độ phức tạp của các thuật toán

Gọi \(V=|V|\) là số đỉnh, \(E=|E|\) là số cạnh. Với đồ thị vô hướng, danh sách kề lưu khoảng **2E mục kề**, nhưng vẫn cùng bậc O(V + E).

| Thuật toán/biểu diễn | Thời gian điển hình | Bộ nhớ phụ | Mục tiêu |
| --- | --- | --- | --- |
| BFS với adjacency list | O(V + E) | O(V) | Duyệt, tìm đường ít cạnh nhất |
| DFS với adjacency list | O(V + E) | O(V + E) cho phiên bản stack có thể đẩy trùng trong bài | Duyệt/khả năng đến được |
| DFS đệ quy với đánh dấu khi vào đỉnh | O(V + E) | O(V) cho visited và stack đệ quy | Duyệt/khám phá |
| Dijkstra với min-heap có mục cũ | O((V + E) log(V + E)) | O(V + E) trong trường hợp lưu các mục heap cũ | Tìm đường ít tổng trọng số không âm |
| BFS với adjacency matrix | O(V²) | O(V) cho queue và parent; ma trận đầu vào O(V²) | Khi liệt kê hàng xóm phải quét cả hàng |

Các cận được nêu cho cách biểu diễn cụ thể:

- BFS đánh dấu ngay khi phát hiện: mỗi đỉnh được enqueue tối đa một lần, mỗi danh sách kề được duyệt một lần.
- DFS phiên bản stack phần 9 có thể **đẩy trùng** đỉnh chưa thăm trước khi pop, nhưng tổng số lần đẩy bị chặn bởi số cạnh được xét; do đó thời gian vẫn O(V + E), bộ nhớ stack có thể cần O(E).
- Dijkstra dùng heap với các mục cũ có thể thêm nhiều mục; mỗi lần cải thiện khoảng cách thêm một mục nên heap có thể chứa O(E) mục. Cận O((V + E) log(V + E)) an toàn cho cách cài đặt này; một số biểu diễn thường viết O((V + E) log V) dưới các giả định đồ thị đơn và cách xử lý heap phù hợp.
- Nếu chỉ quan tâm phần đồ thị đến được từ start, có thể phân tích bằng số đỉnh/cạnh **thực sự được duyệt** thay cho toàn bộ đồ thị.

**Không nhầm độ phức tạp với số phút trên bản đồ.** Thuật toán Dijkstra có thể phải chạy lâu hơn BFS trên máy tính, nhưng trả đường đi ít phút hơn cho người dùng.

## 12. Trường hợp không tới được, đỉnh cô lập và lỗi dữ liệu

### 12.1. Đích tồn tại nhưng không đến được

Thêm một đỉnh `G` **không có cạnh** vào đồ thị:

~~~python
with_isolated = {
    **unweighted_graph,
    "G": [],
}
assert bfs_shortest_hops(with_isolated, "A", "G") is None
assert "G" not in dfs_reachable(with_isolated, "A")

weighted_with_isolated = {
    **weighted_graph,
    "G": [],
}
assert dijkstra_shortest_minutes(
    weighted_with_isolated, "A", "G"
) == (None, None)
~~~

Ở đây `G` **là đỉnh hợp lệ nhưng không tới được**. Điều này khác với yêu cầu tìm `H` khi `H` hoàn toàn không có trong tập đỉnh: ví dụ mã chọn báo **lỗi đầu vào** thay vì trả `None`.

### 12.2. Đỉnh bắt đầu trùng đỉnh đích

Nếu `start == goal` và đó là đỉnh hợp lệ, đường đi là **một đỉnh duy nhất**, số cạnh = 0 và tổng chi phí = 0:

~~~python
assert bfs_shortest_hops(unweighted_graph, "A", "A") == ["A"]
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "A"
) == (0, ["A"])
~~~

### 12.3. Chu trình và đường đi đồng hạng

Chu trình không làm BFS/DFS/Dijkstra dùng các cấu trúc đã nêu lặp vô hạn trên đồ thị hữu hạn. Tuy nhiên, nếu muốn **liệt kê mọi đường đi** trong đồ thị có chu trình, cần phân biệt đường **đơn** và đường được phép đi lặp, nếu không số đường có thể vô hạn.

Khi có nhiều đường tối ưu cùng trọng số, một bảng cha chỉ giữ **một** đường. Nếu đầu ra yêu cầu *tất cả đường tối ưu*, cần lưu nhiều lựa chọn tiền nhiệm phù hợp và đánh giá khả năng số lượng kết quả tăng rất lớn.

### 12.4. Dữ liệu sai

Một vài lỗi mô hình hóa và nhập dữ liệu thường gặp:

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Quên cạnh ngược trong đồ thị vô hướng | Một lối đi hai chiều bị biến thành một chiều | Sinh hai mục kề từ một danh sách cạnh vô hướng |
| Tự thêm cạnh ngược cho đồ thị có hướng | Tạo lối đi không được phép | Giữ đúng hướng ban đầu |
| Trọng số âm nhưng dùng Dijkstra | Phá giả định của chứng minh tính đúng | Xác thực và chọn thuật toán phù hợp |
| Dùng 0 nghĩa là không có cạnh | Mất những cạnh có trọng số 0 hợp lệ | Dùng ký hiệu riêng cho không có cạnh |
| Tham chiếu hàng xóm không tồn tại | Lỗi truy cập cấu trúc dữ liệu | Kiểm tra tập đỉnh trước khi duyệt |
| Đánh dấu đã thăm quá muộn trong BFS | Thêm đỉnh vào queue nhiều lần, ghi cha không nhất quán | Đánh dấu khi enqueue |
| Bỏ qua `parent` nhưng cần trả đường | Chỉ trả được khoảng cách | Lưu tiền nhiệm khi phát hiện/cải thiện |
| Dừng Dijkstra ngay khi đích được đưa vào heap | Có thể trả đường chưa tối ưu | Dừng khi đích được lấy ra với khoảng cách hợp lệ |
| Không quy định thứ tự hoặc phá hòa | Hai lần xử lý có thể trả các đường đồng hạng khác nhau | Chốt chính sách đầu ra rõ ràng |

## 13. Khi nào dùng thuật toán nào?

Các bài toán đồ thị khác nhau cần những thuật toán khác nhau. Không có “một thuật toán tìm đường tốt nhất” cho mọi mục tiêu.

| Nhu cầu | Mô hình/thuật toán nên xem xét | Điều kiện quan trọng |
| --- | --- | --- |
| Có đi từ s tới t được không? | BFS hoặc DFS | Cạnh đúng hướng, biết tập đỉnh |
| Ít chặng nhất | BFS | Cạnh có cùng chi phí một chặng |
| Ít tổng trọng số nhất | Dijkstra | Mọi trọng số không âm |
| Trọng số có thể âm | Bellman–Ford và kiểm tra chu trình âm | Chu trình âm có thể làm không tồn tại chi phí tối ưu hữu hạn |
| Chỉ có trọng số 0 hoặc 1 | 0–1 BFS | Cần hàng đợi hai đầu và cập nhật khoảng cách đúng |
| Lặp nhiều truy vấn tới nhiều đỉnh | Cân nhắc tính trước khoảng cách hoặc xây dựng chỉ mục | Phụ thuộc kích thước và tần suất cập nhật |
| Các môn học phải xếp đúng quan hệ tiên quyết | Sắp xếp topo trên DAG | Nếu có chu trình tiên quyết thì không thể có thứ tự topo |
| Tìm các nhóm liên thông | DFS/BFS cho đồ thị vô hướng | Với đồ thị có hướng, cần định nghĩa mạnh/yếu |
| Tối thiểu tổng chi phí nối tất cả đỉnh | Cây khung nhỏ nhất (MST), ví dụ Kruskal/Prim | **Khác** bài toán đường ngắn nhất s → t |
| Đi nhanh nhất trên bản đồ lớn có ước lượng hướng tới đích | A* với heuristic phù hợp | Bảo đảm tối ưu phụ thuộc các điều kiện của heuristic và cách triển khai |

### 13.1. Trọng số âm và chu trình âm

Một cạnh âm không tự làm bài toán đường ngắn nhất vô nghĩa. Tuy nhiên, nếu có **chu trình tổng trọng số âm** có thể đi từ start tới và từ đó đi tiếp tới goal, ta có thể lặp chu trình nhiều lần để giảm tổng chi phí không giới hạn. Khi ấy **không có đường đi tối ưu hữu hạn theo mô hình walk cho cặp start–goal**.

Bellman–Ford hỗ trợ trọng số âm và có thể phát hiện chu trình âm **đến được từ nguồn**; khi cần đánh giá một đích cụ thể, còn phải xét chu trình âm ấy có thể ảnh hưởng đến đường tới đích không.

### 13.2. Đồ thị phụ thuộc có hướng và sắp xếp topo

Giả sử môn A là tiên quyết của B, môn B là tiên quyết của C:

~~~mermaid
flowchart LR
    A["Nhập môn lập trình"] --> B["Cấu trúc dữ liệu"]
    B --> C["Thiết kế thuật toán"]
    A --> D["Toán rời rạc"]
    D --> C
~~~

Cạnh u → v có nghĩa **phải học u trước v**. Đồ thị này cần một **thứ tự topo** thỏa mọi cạnh hướng từ trước tới sau. Không thể dùng Dijkstra để thay thế sắp xếp topo, vì mục tiêu không phải tìm đường ít tổng trọng số.

Nếu tồn tại chu trình “A cần B trước, B cần C trước, C cần A trước”, không có thứ tự topo hợp lệ. Việc phát hiện chu trình là bước kiểm chứng chất lượng dữ liệu tiên quyết.

## 14. Từ đồ thị trong bộ nhớ tới hệ thống thực tế

### 14.1. Bản đồ giao thông và thời gian thay đổi

Một mô hình đường đi thực tế có thể cần:

- **Đỉnh** là nút giao, cổng ra vào hoặc điểm chuyển phương tiện, thay vì chỉ là tên tòa nhà.
- **Cạnh có hướng** cho đường một chiều.
- **Trọng số thay đổi theo thời điểm**: giờ cao điểm, lịch xe buýt, giờ mở cửa.
- **Ràng buộc lượt rẽ**, tuyến không được phép, giới hạn phương tiện hoặc khả năng tiếp cận.

Ví dụ một ngã rẽ bị cấm có thể không diễn đạt được chỉ bằng “cạnh nào tồn tại” nếu điều kiện phụ thuộc **cạnh vừa đi trước đó**. Có thể cần mô hình trạng thái mở rộng, ví dụ đỉnh biểu diễn **vị trí cùng hướng đi đến**, thay vì chỉ vị trí.

Dijkstra với trọng số tĩnh không âm không tự xử lý được mọi bài toán mạng có trọng số phụ thuộc thời điểm. Cần định nghĩa **thời điểm khởi hành, thời gian chờ, điều kiện FIFO, thời gian đến** và chọn thuật toán phù hợp.

### 14.2. Mạng máy tính

Ta có thể mô hình hóa router như đỉnh và liên kết như cạnh. Trọng số có thể liên quan độ trễ, số chặng hoặc chi phí định tuyến:

- BFS mô tả tốt mục tiêu **ít chặng** khi mọi liên kết được tính ngang nhau.
- Dijkstra mô tả mục tiêu **tổng chi phí định tuyến nhỏ nhất** với trọng số không âm.
- Khi mạng thay đổi, thông tin định tuyến cần được **cập nhật**, và đường tìm được từ một bản chụp cũ có thể không còn sử dụng được.

Trong mạng thật, việc truyền gói còn phụ thuộc hàng đợi, tải và chính sách định tuyến; một đường tối ưu trong đồ thị tĩnh không nhất thiết cho độ trễ thực tế thấp nhất ở mọi thời điểm.

### 14.3. Dịch vụ và phụ thuộc phần mềm

Các dịch vụ có thể tạo đồ thị có hướng: A gọi B, B gọi C. Duyệt từ A giúp tìm **những dịch vụ có thể bị ảnh hưởng** khi một phụ thuộc thay đổi, hoặc kiểm tra đường phụ thuộc tới một hệ thống trọng yếu.

Tuy nhiên, “A có đường phụ thuộc tới C” chỉ cho biết **khả năng liên quan trong mô hình**, không tự chứng minh mọi lần gọi A đều gọi C. Một số cạnh chỉ được kích hoạt theo điều kiện, cấu hình, dữ liệu hoặc phiên bản.

### 14.4. Cơ sở dữ liệu và truy vấn đồ thị

Đỉnh và cạnh có thể lưu trong các bảng:

~~~sql
-- Mô hình tối giản của các cạnh có hướng.
CREATE TABLE edges (
    source_id VARCHAR(50) NOT NULL,
    target_id VARCHAR(50) NOT NULL,
    minutes INTEGER NOT NULL
);

-- Hàng xóm trực tiếp của đỉnh A.
SELECT target_id, minutes
FROM edges
WHERE source_id = 'A'
ORDER BY target_id;
~~~

Bảng này lưu **cạnh có hướng**. Nếu dữ liệu biểu diễn đồ thị vô hướng, phải có quy ước lưu hai chiều hoặc truy vấn cả hai chiều. Trong ứng dụng thật nên có khóa/ràng buộc và chỉ mục phù hợp để tránh cạnh trùng, nhãn đỉnh thiếu hoặc trọng số sai; đoạn SQL chỉ minh họa ý tưởng biểu diễn, chưa phải toàn bộ thiết kế cơ sở dữ liệu sản xuất.

Một số hệ quản trị hỗ trợ truy vấn đệ quy hoặc mô hình đồ thị chuyên dụng. Nhưng nếu cần tính đường ngắn nhất với nhiều ràng buộc, việc chọn lưu dữ liệu và vị trí chạy thuật toán (ứng dụng hay cơ sở dữ liệu) còn phụ thuộc quy mô, tần suất cập nhật và khả năng của hệ quản trị.

### 14.5. Hệ điều hành và tài nguyên

Đồ thị lớn có thể cần hàng triệu mục kề, queue, heap hoặc tập đã thăm. Hệ điều hành phải cấp và quản lý bộ nhớ; dữ liệu có thể được đọc từ đĩa hoặc qua mạng. Một thuật toán O(V + E) vẫn có thể tốn tài nguyên đáng kể khi V và E rất lớn.

Đừng kết luận “BFS là tuyến tính nên chạy tức thì”. Cần ước lượng **kích thước dữ liệu**, **định dạng lưu**, **bộ nhớ cực đại**, **chi phí I/O** và **giới hạn thời gian phản hồi** trong hệ thống thực.

## 15. Kiểm thử: dữ liệu nhỏ nhưng đủ lộ ra sai khác

Một bộ kiểm thử tốt phải kiểm tra **đầu vào, đầu ra, tính đúng của đường đi và tổng trọng số**, không chỉ xem thuật toán có trả về danh sách hay không.

### 15.1. Bảng ca thử

| Ca thử | Mô hình/đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| BFS mẫu | A → F, đồ thị không trọng số | Đường A–B–D–F, 3 cạnh với thứ tự đã công bố |
| Dijkstra mẫu | A → F, trọng số phút | 7 phút, đường A–C–D–F |
| Start = goal | A → A | [A], 0 cạnh/0 phút |
| Đích cô lập | A → G với G tồn tại, không có cạnh | Không có đường |
| Đỉnh không tồn tại | A → H với H không có trong graph | Báo lỗi đầu vào |
| Đồ thị có chu trình | A–B–D–C–A | Thuật toán kết thúc, không lặp vô hạn |
| Có hai đường ít chặng nhất | A–B–D–F và A–C–D–F | BFS trả một đường theo thứ tự hàng xóm |
| Cạnh có trọng số 0 | Ví dụ cạnh X–Y có 0 phút | Dijkstra vẫn xử lý được |
| Trọng số âm | Có cạnh trọng số -2 | Hàm Dijkstra minh họa từ chối |
| Thiếu cạnh ngược khi cần hai chiều | Chỉ lưu A → B | Cần sửa mô hình hoặc kiểm tra tính đối xứng |

### 15.2. Kiểm thử Python đối chiếu

Các phép kiểm thử sau có thể đặt **sau mã ở phần 9**:

~~~python
assert bfs_shortest_hops(unweighted_graph, "A", "F") == [
    "A", "B", "D", "F"
]
assert dfs_reachable(unweighted_graph, "A") == {
    "A", "B", "C", "D", "E", "F"
}
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "F"
) == (7, ["A", "C", "D", "F"])

assert bfs_shortest_hops(unweighted_graph, "A", "A") == ["A"]
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "A"
) == (0, ["A"])

isolated_u = {**unweighted_graph, "G": []}
isolated_w = {**weighted_graph, "G": []}
assert bfs_shortest_hops(isolated_u, "A", "G") is None
assert dijkstra_shortest_minutes(
    isolated_w, "A", "G"
) == (None, None)

bad_weighted = {"A": [("B", -2)], "B": []}
try:
    dijkstra_shortest_minutes(bad_weighted, "A", "B")
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối trọng số âm")
~~~

Các đoạn mã kiểm thử được trình bày để người học thực hành; việc viết chúng vào tài liệu **không đồng nghĩa đã chạy trong dự án**.

### 15.3. Các thuộc tính nên kiểm chứng

Ngoài các kết quả cố định, hãy kiểm tra:

1. Đường trả về bắt đầu ở `start` và kết thúc ở `goal`.
2. Mọi cặp đỉnh liên tiếp trong đường đều có **cạnh theo đúng chiều được phép**.
3. Tổng trọng số được tính từ các cạnh thực tế đúng bằng chi phí trả về.
4. BFS tìm đường với số cạnh tối thiểu khi dữ liệu được xem là không trọng số.
5. Dijkstra không trả tổng chi phí lớn hơn một đường hợp lệ khác đã biết trên cùng đồ thị với trọng số không âm.
6. Nếu không tồn tại đường, kết quả phải phản ánh rõ điều đó; không dựng đường từ một bảng cha thiếu dữ liệu.
7. Kết quả không được phụ thuộc ngầm vào thứ tự dữ liệu khi yêu cầu bài toán đòi **một đường xác định**: nếu có nhiều nghiệm tối ưu, phải công bố quy tắc phá hòa.

Lưu ý: phép kiểm tra số 5 trên **một vài đường đã biết** chưa tự chứng minh tối ưu tổng quát. Tính tối ưu đến từ **chứng minh thuật toán** hoặc đối chiếu với một phương pháp độc lập, chẳng hạn duyệt hết các đường đơn trên đồ thị rất nhỏ.

## 16. Những lỗi thiết kế thuật toán đồ thị thường gặp

| Sai lầm | Tình huống | Cách khắc phục |
| --- | --- | --- |
| Lấy BFS để tìm đường nhanh nhất khi thời gian mỗi cạnh khác nhau | Đường 3 cạnh mất 11 phút thay vì 7 | Chọn Dijkstra với trọng số không âm |
| Dùng DFS rồi kết luận đường tìm được ít chặng nhất | DFS đi sâu qua nhiều đỉnh | Dùng BFS khi cần số cạnh tối thiểu |
| Không đánh dấu đã thăm | Gặp chu trình, duyệt trùng hoặc vô hạn | Dùng visited/seen hoặc bảng cha |
| Đánh dấu BFS chỉ khi lấy ra, không bảo vệ việc ghi cha | Nhiều đỉnh cùng enqueue một hàng xóm | Đánh dấu khi phát hiện/enqueue |
| Không phân biệt cạnh có hướng và vô hướng | Đường một chiều bị cho phép đi ngược | Đặc tả chiều cạnh và xác thực biểu diễn |
| Lẫn số cạnh với tổng trọng số | Trả đúng 3 chặng nhưng không đúng 7 phút | Xác định hàm mục tiêu và đơn vị |
| Dùng Dijkstra với cạnh âm | Không còn bảo đảm tham lam | Kiểm tra trọng số, dùng thuật toán khác |
| Chọn đường từ dữ liệu đang thay đổi mà không nói rõ thời điểm | Lối đi mới đóng cửa sau khi tính | Chụp phiên bản đồ thị hoặc tính lại |
| Quên lưu đỉnh cô lập | Không thể báo “đỉnh tồn tại nhưng không đến được” | Biểu diễn cả tập đỉnh, kể cả danh sách kề rỗng |
| Trả một đường trong khi người dùng yêu cầu tất cả | Bỏ sót nghiệm đồng hạng | Xác định đầu ra và thuật toán liệt kê |
| Dùng ma trận n×n cho đồ thị khổng lồ thưa | Tốn O(V²) bộ nhớ | Dùng danh sách kề hoặc cấu trúc phù hợp |
| Không ràng buộc trạng thái ngoài đời | Đường phải chờ xe, lối rẽ bị cấm | Mở rộng mô hình và chọn thuật toán phù hợp |

## 17. Bài tập vận dụng

### Bài 1 — Mô hình hóa quan hệ

Một trường học có năm khóa A, B, C, D, E. A là tiên quyết của B và C; B là tiên quyết của D; C và D đều là tiên quyết của E. Hãy xác định **đỉnh**, **cạnh có hướng**, vẽ đồ thị và trả lời liệu có thể đăng ký E trước D không. Vì sao bài toán này cần quan hệ có hướng?

### Bài 2 — Viết danh sách kề

Dùng tám lối đi của khuôn viên ở phần 2, hãy tự viết **danh sách kề vô hướng** và đếm số mục hàng xóm được lưu. Giải thích vì sao tám cạnh vô hướng tạo **16 mục kề** nếu không có cạnh tự khép và mỗi cạnh được lưu theo hai chiều.

### Bài 3 — Mô phỏng BFS

Với thứ tự hàng xóm trong phần 5, hãy viết trạng thái hàng đợi sau mỗi lượt BFS bắt đầu từ A. Tại thời điểm phát hiện F, bảng cha của F là gì? Hãy dựng ngược đường từ F đến A.

### Bài 4 — Vì sao BFS không chọn đường nhanh nhất?

So sánh hai đường A → B → D → F và A → C → D → F theo **số cạnh** và **thời gian**. Nếu mục tiêu là ít số lần rẽ/đi qua lối nối, thuật toán nào hợp lý? Nếu mục tiêu là ít phút, thuật toán nào hợp lý?

### Bài 5 — Bảng khoảng cách Dijkstra

Từ A, hãy tính khoảng cách tối ưu đến từng tòa nhà B, C, D, E, F. Thử tái hiện thứ tự cập nhật của Dijkstra và xác định các tiền nhiệm trên đường tối ưu tới F.

*Gợi ý đối chiếu:* \(\operatorname{dist}[B]=4\), \(\operatorname{dist}[C]=2\), \(\operatorname{dist}[D]=5\), \(\operatorname{dist}[E]=7\), \(\operatorname{dist}[F]=7\).

### Bài 6 — Đồ thị có hướng

Giả sử lối D → F chỉ đi một chiều, không cho F → D. Hãy sửa danh sách kề để phản ánh chính sách ấy. Dùng BFS từ F tới A: liệu còn đường không? Nếu có, hãy nêu một đường hợp lệ và giải thích vì sao không được sử dụng cạnh F → D.

*Gợi ý:* F vẫn có thể đi F → E → B → A nếu các cạnh khác vẫn hai chiều.

### Bài 7 — Đỉnh cô lập

Thêm đỉnh G không có cạnh. Hãy phân biệt câu trả lời của thuật toán đối với `A → G`, `G → G` và `A → H` khi H không tồn tại. Vì sao cần phân biệt “không tới được” và “đầu vào sai”?

### Bài 8 — Tối ưu có nhiều tiêu chí

Nếu khuôn viên muốn **ưu tiên ít thời gian nhất**, rồi **trong các đường bằng thời gian chọn ít chặng nhất**, hãy nêu vì sao Dijkstra đơn thuần chỉ so sánh tổng phút chưa đủ để quy định lựa chọn đường. Đề xuất cách so sánh một bộ `(tổng_phút, số_chặng)` theo thứ tự từ điển.

### Bài 9 — Chu trình và DFS

Trên đồ thị có hướng A → B, B → C, C → A, hãy mô tả vì sao DFS cần trạng thái “đang khám phá” để nhận biết chu trình. Một cạnh từ đỉnh u tới đỉnh đã xử lý xong có nhất thiết tạo chu trình không?

### Bài 10 — Độ phức tạp

Một mạng có 1.000 đỉnh nhưng chỉ 2.000 cạnh. Hãy so sánh bậc bộ nhớ của danh sách kề với ma trận kề. Vì sao ma trận kề có thể tốn rất nhiều bộ nhớ ngay cả khi hầu hết các cặp đỉnh không nối nhau?

### Bài 11 — Kiểm thử độc lập

Trên một đồ thị chỉ có bốn đỉnh, hãy liệt kê toàn bộ **đường đi đơn** từ s tới t, tính tổng trọng số từng đường và so sánh kết quả nhỏ nhất với Dijkstra. Cách kiểm thử này có mở rộng hiệu quả cho đồ thị hàng triệu đỉnh không? Vì sao?

### Bài 12 — Tình huống hệ thống thực

Một dịch vụ giao hàng nhận bản đồ đường đi qua API; mỗi cạnh có thời gian dự đoán thay đổi theo giờ. Hãy liệt kê tối thiểu năm giả định phải ghi vào đặc tả trước khi sử dụng kết quả tìm đường để chỉ dẫn tài xế. Phân biệt các giả định về **dữ liệu**, **thuật toán**, **thời gian** và **ràng buộc giao thông**.

## 18. Checklist trước khi bàn giao một bài toán đồ thị

1. **Đỉnh là gì?** Đối tượng, địa điểm, trạng thái hay một cấu hình kết hợp?
2. **Cạnh là gì?** Quan hệ có thật, đúng chiều và đúng điều kiện hay chưa?
3. **Trọng số đo gì?** Đơn vị, miền giá trị, có thể âm, bằng 0 hoặc đổi theo thời gian không?
4. **Mục tiêu là gì?** Đến được, ít chặng, ít thời gian, tìm mọi đường hay bài toán khác?
5. **Tập đỉnh có được khai báo đầy đủ?** Bao gồm đỉnh cô lập?
6. **Biểu diễn nào phù hợp?** Edge list, adjacency list hay adjacency matrix; quy mô V và E?
7. **Thuật toán có đúng giả định?** BFS không trọng số; Dijkstra trọng số không âm; DFS tìm khả năng đến được.
8. **Trạng thái duyệt có đủ không?** Visited, queue/stack/heap, dist và parent được cập nhật đúng?
9. **Trường hợp biên đã được xử lý?** start = goal, không có đường, đỉnh không tồn tại, chu trình, nghiệm đồng hạng?
10. **Có chứng minh hoặc lý do đúng?** Bất biến, quy tắc khám phá theo lớp hoặc tính chất tham lam?
11. **Chi phí phù hợp thực tế?** O(V + E), heap, giới hạn RAM, I/O và lưu trữ?
12. **Dữ liệu nguồn có nhất quán không?** Cạnh một chiều, đồ thị thay đổi, cache, mạng và cơ sở dữ liệu?
13. **Kiểm thử có đủ đối chứng?** Một đồ thị nhỏ tính bằng tay, đường hợp lệ, tổng trọng số và trường hợp không tới được?

## Ghi nhớ

- **Đồ thị** mô hình hóa quan hệ bằng **đỉnh** và **cạnh**. Lựa chọn **có hướng hay vô hướng** và **trọng số** là quyết định thiết kế, không phải chi tiết trang trí.
- **Danh sách kề** phù hợp nhiều đồ thị thưa và cho phép duyệt hàng xóm hiệu quả; **ma trận kề** cho phép tra một cạnh trực tiếp nhanh nhưng cần O(V²) bộ nhớ.
- **BFS** dùng queue và cho **đường ít cạnh nhất** trong đồ thị không trọng số; **DFS** dùng đệ quy/stack để khám phá, nhưng không bảo đảm đường ít cạnh nhất.
- **Dijkstra** dùng nới lỏng cạnh và min-heap để tìm **tổng trọng số nhỏ nhất khi trọng số không âm**. Không dùng nó một cách máy móc với cạnh âm.
- **Visited** ngăn duyệt trùng và chu trình; **parent** giúp dựng lại đường; **dist** ghi chi phí tốt nhất đã biết.
- Những thuật toán cơ bản có thể chạy trong **O(V + E)** hoặc gần tuyến tính theo V, E với cấu trúc phù hợp, nhưng chi phí thực tế còn liên quan bộ nhớ, I/O, mạng và quy mô dữ liệu.
- Một đường đi đúng trên đồ thị chỉ hữu ích khi đồ thị phản ánh đúng **quy tắc di chuyển, trạng thái, thời gian và ràng buộc thực tế**.

**Câu hỏi tự kiểm tra:** Khi hai ứng dụng cùng dùng mạng lối đi A–F nhưng một ứng dụng tối thiểu hóa **số chặng**, ứng dụng kia tối thiểu hóa **tổng thời gian**, vì sao chúng có thể trả hai đường khác nhau, và bạn cần kiểm tra điều gì để biết mỗi ứng dụng đang giải đúng bài toán của mình?
