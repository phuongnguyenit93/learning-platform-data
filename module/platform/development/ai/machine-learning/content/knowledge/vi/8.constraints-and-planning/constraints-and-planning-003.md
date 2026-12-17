# Chọn biến bằng MRV, degree heuristic và chọn giá trị bằng LCV

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô hình hóa một bài toán lập lịch, tô màu đồ thị hoặc phân công công việc thành **bài toán thỏa mãn ràng buộc** (*Constraint Satisfaction Problem*, CSP).
2. Phân biệt **chọn biến** với **chọn giá trị** trong thuật toán quay lui (*backtracking search*).
3. Vận dụng **Minimum Remaining Values (MRV)** để chọn biến còn ít giá trị hợp lệ nhất và **degree heuristic** để phá hòa giữa những biến có cùng số lựa chọn.
4. Dùng **Least Constraining Value (LCV)** để ưu tiên giá trị loại ít lựa chọn nhất của các biến chưa gán.
5. Kết hợp ba heuristic với **forward checking**, đọc diễn tiến miền giá trị, phát hiện miền rỗng, và giải thích vì sao heuristic cải thiện hiệu quả thực tế nhưng không tự bảo đảm tìm lời giải.
6. Xây dựng baseline, đo số nút đã mở rộng, số lần quay lui và thời gian chạy khi so sánh những chiến lược tìm kiếm khác nhau.

Bài thuộc chương **Ràng buộc và kế hoạch** của module **AI_MACHINE_LEARNING**. Trong phạm vi module, một nhiệm vụ thực tế có thể được chuyển thành bài toán tìm kiếm hoặc suy luận, thay vì nhất thiết phải huấn luyện mô hình học máy. Khi đã biểu diễn thành biến, miền giá trị và ràng buộc, các heuristic MRV, degree và LCV giúp tìm một phương án hợp lệ hiệu quả hơn; những kỹ năng chuẩn bị dữ liệu, kiểm tra giả định, so sánh baseline và phân tích lỗi vẫn rất hữu ích để đánh giá lời giải.

## 1. CSP: biến, miền giá trị và ràng buộc

Một **CSP hữu hạn** thường được mô tả bằng bộ ba:

\[
\mathcal{P}=(X,D,C),
\]

trong đó:

- \(X=\{X_1,\ldots,X_n\}\) là các **biến cần quyết định**.
- \(D=\{D(X_1),\ldots,D(X_n)\}\) là các **miền giá trị** có thể gán cho từng biến.
- \(C=\{C_1,\ldots,C_m\}\) là các **ràng buộc** mà phép gán cuối cùng phải thỏa.

**Lời giải** là phép gán cho mọi biến sao cho không vi phạm bất kỳ ràng buộc cứng nào. Phép gán một phần chỉ mới ấn định một số biến; thuật toán tìm kiếm phải tiếp tục chọn biến còn lại và thử giá trị.

Ví dụ, lập lịch cho bốn hoạt động \(A,B,C,D\) trong các khung giờ \(\{1,2,3\}\):

- Mỗi biến biểu diễn **khung giờ** của một hoạt động.
- Miền \(D(A)=\{1,2\}\) cho biết A chỉ được tổ chức vào giờ 1 hoặc 2.
- Ràng buộc \(A\ne B\) cho biết hai hoạt động dùng chung tài nguyên nên không thể ở cùng khung giờ.

Ta có thể xem đây là **tô màu đồ thị**: mỗi hoạt động là một đỉnh, mỗi khung giờ là một màu, mỗi cạnh \(X_i-X_j\) yêu cầu hai đỉnh có màu khác nhau.

| Thành phần trong CSP | Ví dụ tô màu/lập lịch | Câu hỏi cần trả lời |
|---|---|---|
| Biến | \(A,B,C,D\) | Cần quyết định cho những hoạt động nào? |
| Miền ban đầu | \(D(A)=\{1,2\}\) | Mỗi hoạt động có thể chọn các giờ nào? |
| Ràng buộc nhị phân | \(A\ne B\) | Cặp hoạt động nào không thể trùng giờ? |
| Phép gán một phần | \(A=2\) | Những lựa chọn nào đã được ấn định? |
| Miền còn lại | \(D(B)=\{1\}\) sau khi loại giờ 2 | Những lựa chọn nào còn hợp lệ sau suy diễn hiện tại? |
| Lời giải hoàn chỉnh | \(A=2,B=1,C=3,D=1\) | Có thỏa mọi ràng buộc và miền giá trị không? |

Không phải mọi CSP đều chỉ có ràng buộc \(\ne\). Một bài toán phân bổ tài nguyên còn có thể yêu cầu \(\sum_i\text{chi phí}_i\le B\), điều kiện tiên quyết, ràng buộc nhiều biến (*all-different*) hoặc quan hệ thứ tự. Khi dùng heuristic, phải tính giá trị hợp lệ dựa trên **ràng buộc thực tế**, không áp dụng công thức của tô màu đồ thị một cách máy móc.

## 2. Chọn biến và chọn giá trị là hai quyết định khác nhau

Trong backtracking, mỗi bước chưa có lời giải hoàn chỉnh thường làm hai việc theo thứ tự:

1. **Chọn biến chưa gán tiếp theo**, chẳng hạn A hay B.
2. **Chọn thứ tự thử các giá trị** trong miền của biến đã chọn, chẳng hạn giờ 1 trước hay giờ 2 trước.

Sau khi gán giá trị, hệ thống kiểm tra các ràng buộc liên quan, có thể suy diễn để giảm miền các biến còn lại, rồi tiếp tục đệ quy. Nếu một nhánh dẫn đến mâu thuẫn, thuật toán **quay lui** để thử giá trị khác.

| Heuristic | Dùng ở quyết định nào? | Nguyên tắc |
|---|---|---|
| **MRV** | Chọn biến | Ưu tiên biến còn **ít** giá trị hợp lệ nhất |
| **Degree heuristic** | Chọn biến, thường để phá hòa MRV | Ưu tiên biến liên quan tới **nhiều** biến chưa gán nhất |
| **LCV** | Chọn giá trị cho biến đã chọn | Ưu tiên giá trị **ít hạn chế** lựa chọn của các biến khác nhất |

Hai ý tưởng chính là **fail first** và **giữ tính linh hoạt**:

- **MRV (fail first):** nếu một biến có thể hết lựa chọn, nên phát hiện điều ấy sớm để không mất công khám phá phần còn lại.
- **Degree (most constraining variable):** nếu phải chọn giữa các biến đang cấp bách ngang nhau, xử lý biến ảnh hưởng đến nhiều quyết định chưa đưa ra.
- **LCV (least constraining value):** khi đã chọn một biến, thử trước giá trị để lại nhiều không gian hơn cho những biến còn lại.

MRV và degree tập trung vào **biến**, LCV tập trung vào **giá trị**. Vì vậy câu hỏi “chọn A bằng MRV hay chọn giờ 2 bằng LCV?” không phải hai phương án cạnh tranh; chúng là hai pha liên tiếp.

## 3. MRV — Minimum Remaining Values

### Định nghĩa

Tại thời điểm \(t\), gọi \(U_t\) là tập biến **chưa gán**, còn \(D_t(X)\) là miền **hiện tại** của biến \(X\) sau những phép gán và suy diễn đã thực hiện. MRV chọn:

\[
\boxed{X^\star\in\arg\min_{X\in U_t}|D_t(X)|.}
\]

MRV còn được gọi là *most constrained variable heuristic*: biến nào bị giới hạn nghiêm ngặt nhất được xử lý trước.

Ví dụ:

| Biến chưa gán | Miền hiện tại | Số lựa chọn |
|---|---|---:|
| \(A\) | \(\{1,2\}\) | 2 |
| \(B\) | \(\{1,3\}\) | 2 |
| \(C\) | \(\{2\}\) | **1** |
| \(D\) | \(\{1,2,3\}\) | 3 |

MRV chọn **C** vì chỉ còn một giá trị. Nếu gán \(C=2\) làm một biến lân cận rỗng miền, nhánh hiện tại thất bại ngay và ta có thể quay lui.

### Miền được đếm là miền nào?

**Không** lấy kích thước miền ban đầu cố định nếu các bước trước đã loại giá trị. Ví dụ, ban đầu \(D(B)=\{1,2,3\}\) nhưng một ràng buộc với biến đã gán loại 1 và 2 thì miền hiện tại của B chỉ còn \(\{3\}\); MRV phải xem B có **1 lựa chọn**.

Mức chính xác của miền hiện tại phụ thuộc cơ chế suy diễn:

- **Kiểm tra ràng buộc khi gán:** loại những giá trị xung đột trực tiếp với phép gán đã thực hiện.
- **Forward checking:** sau khi gán một biến, loại những giá trị không tương thích ở các biến chưa gán có ràng buộc trực tiếp với nó.
- **Arc consistency (ví dụ AC-3):** còn có thể suy luận sâu hơn giữa các biến chưa gán để loại những giá trị không có hỗ trợ ở miền lân cận.

MRV được áp dụng trên **miền mà thuật toán thực sự duy trì**. Miền có một giá trị còn lại chưa chắc bảo đảm toàn bài toán giải được, vì có thể tồn tại mâu thuẫn với các biến chưa gán khác.

### Quy tắc miền rỗng

Nếu có \(X\in U_t\) mà \(D_t(X)=\varnothing\), không có giá trị nào để thử cho X trong nhánh hiện tại. Đây là **domain wipeout**; phải quay lui ngay. Không chọn một giá trị ngoài miền để “cứu” nhánh, vì như vậy vi phạm mô hình CSP.

Nếu nhiều biến cùng có kích thước miền nhỏ nhất, MRV **không xác định duy nhất** biến được chọn. Khi đó có thể dùng degree heuristic để phá hòa.

## 4. Degree heuristic — ưu tiên biến ảnh hưởng nhiều ràng buộc

### Định nghĩa

Trong CSP có các ràng buộc nhị phân, xây dựng **đồ thị ràng buộc**: mỗi biến là một đỉnh, một cạnh nối hai biến khi có ràng buộc liên quan đến cả hai. Degree heuristic thường chọn biến có **nhiều láng giềng chưa gán nhất** trong các biến đang hòa MRV:

\[
\operatorname{degree}_t(X)
=|\{Y\in U_t\setminus\{X\}:Y\text{ có ràng buộc với }X\}|.
\]

Nếu \(S_t=\arg\min_{X\in U_t}|D_t(X)|\) là tập biến hòa MRV, áp dụng:

\[
\boxed{X^\star\in\arg\max_{X\in S_t}\operatorname{degree}_t(X).}
\]

Một phiên bản có thể dùng tổng số ràng buộc thay vì số láng giềng phân biệt hoặc trọng số ràng buộc. Khi so sánh kết quả, cần **ghi rõ biến thể**. Trong bài này dùng số **láng giềng chưa gán phân biệt**.

### Vì sao dùng degree để phá hòa?

Một biến có nhiều láng giềng chưa gán có thể thu hẹp lựa chọn của nhiều biến khác khi được gán, nhờ đó thông tin từ ràng buộc lan ra sớm. Đây là trực giác *most constraining variable*; không phải đảm bảo rằng chọn biến degree cao sẽ luôn tạo cây tìm kiếm nhỏ nhất.

**Ví dụ:** ba biến A, B, D đều có hai lựa chọn nhưng A nối với ba biến chưa gán, B nối với hai, D nối với hai. MRV hòa, degree chọn **A**.

### Degree không phải lúc nào cũng là ràng buộc mạnh nhất

Một cạnh \(\ne\) với miền rộng thường ít hạn chế hơn một quan hệ số học phức tạp trên miền hẹp. Degree thông thường chỉ **đếm láng giềng**, không đo chính xác độ mạnh của từng ràng buộc. Các biến thể nâng cao như **weighted degree** hoặc **dom/wdeg** cập nhật trọng số cho các ràng buộc gây thất bại, nhưng không phải định nghĩa của degree heuristic cơ bản.

Khi một biến được gán, degree trong phần đồ thị **còn lại** phải được cập nhật: láng giềng đã gán không còn là biến chưa giải cần tác động. Dùng degree cố định của toàn đồ thị chỉ là một biến thể đơn giản hơn.

## 5. LCV — Least Constraining Value

### Định nghĩa

Sau khi chọn biến X, LCV sắp **các giá trị trong \(D_t(X)\)** theo mức chúng làm giảm lựa chọn hợp lệ của các biến **chưa gán** khác. Với ràng buộc bất đẳng thức \(X\ne Y\), nếu gán \(X=v\), giá trị \(v\) phải bị loại khỏi miền của mọi láng giềng chưa gán Y.

Một điểm đơn giản cho bài toán tô màu là:

\[
\operatorname{removed}_t(X=v)
=\sum_{Y\in N(X)\cap U_t}
\mathbf 1[v\in D_t(Y)],
\]

với \(N(X)\) là tập láng giềng có ràng buộc \(\ne\) với X. **LCV thử trước giá trị có điểm \(\operatorname{removed}\) nhỏ nhất**.

Tổng quát hơn, một cách hiểu là thử mỗi \(v\in D_t(X)\), suy diễn tạm thời trên miền của các biến còn lại và chấm:

\[
\operatorname{LCVScore}_t(v)
=\sum_{Y\in U_t\setminus\{X\}}|D^{X=v}_t(Y)|.
\]

Ở đây \(D^{X=v}_t(Y)\) là miền của Y sau phép gán thử \(X=v\) và **cùng một thủ tục suy diễn**. Ưu tiên giá trị có **điểm lớn nhất**, tức bảo toàn nhiều lựa chọn nhất. Với các ràng buộc khác \(\ne\), phải kiểm tra quan hệ tương thích hoặc dùng cơ chế suy diễn thích hợp; không được đếm đơn giản những giá trị bằng \(v\).

### Ví dụ nhanh

Cho X có miền \(\{\text{Đỏ},\text{Xanh}\}\), ba láng giềng phải khác X:

| Biến | Miền hiện tại |
|---|---|
| X | \(\{\text{Đỏ},\text{Xanh}\}\) |
| Y | \(\{\text{Đỏ},\text{Xanh}\}\) |
| Z | \(\{\text{Đỏ},\text{Vàng}\}\) |
| W | \(\{\text{Đỏ},\text{Xanh},\text{Vàng}\}\) |

- Gán **X = Đỏ** loại Đỏ khỏi Y, Z, W: **3** lựa chọn bị loại.
- Gán **X = Xanh** loại Xanh khỏi Y và W: **2** lựa chọn bị loại.

LCV ưu tiên **Xanh** vì để lại nhiều lựa chọn hơn cho các biến lân cận.

**Lưu ý:** LCV là cách **sắp thứ tự thử giá trị**. Nó không có nghĩa là chỉ giữ duy nhất giá trị đứng đầu; nếu nhánh đầu thất bại, thuật toán backtracking phải còn khả năng thử những giá trị khác. LCV đơn giản không chứng minh giá trị ưu tiên dẫn đến lời giải.

## 6. Ví dụ xuyên suốt: kết hợp MRV, degree và LCV

Xét bốn hoạt động \(A,B,C,D\), mỗi hoạt động phải nhận một trong các khung giờ được phép. Những cặp nối bằng cạnh dùng chung tài nguyên nên không được trùng giờ.

### Bước 1 — Mô hình hóa CSP

| Hoạt động | Miền khung giờ ban đầu |
|---|---|
| \(A\) | \(\{1,2\}\) |
| \(B\) | \(\{1,2\}\) |
| \(C\) | \(\{1,2,3\}\) |
| \(D\) | \(\{1,3\}\) |

Các ràng buộc là:

\[
A\ne B,\quad A\ne C,\quad A\ne D,\quad B\ne C,\quad C\ne D.
\]

Không có ràng buộc trực tiếp \(B\ne D\), vì hai hoạt động này **có thể cùng giờ**.

~~~mermaid
graph TD
    A["A: {1, 2}"] --- B["B: {1, 2}"]
    A --- C["C: {1, 2, 3}"]
    A --- D["D: {1, 3}"]
    B --- C
    C --- D
~~~

### Bước 2 — MRV chọn biến có ít lựa chọn nhất

| Biến chưa gán | \(|D_t(X)|\) | Degree với biến chưa gán |
|---|---:|---:|
| A | **2** | **3** (B, C, D) |
| B | **2** | 2 (A, C) |
| C | 3 | 3 (A, B, D) |
| D | **2** | 2 (A, C) |

MRV cho kết quả hòa **A, B, D** (đều có hai lựa chọn). Chỉ trong tập hòa này, degree chọn **A** vì A liên quan đến nhiều biến chưa gán nhất. C có degree 3 nhưng vẫn có **3 lựa chọn**, nên không vượt qua vòng ưu tiên MRV.

### Bước 3 — LCV chọn thử giá trị cho A

Mọi cạnh của A đều là ràng buộc \(\ne\):

| Gán thử | Giá trị bị loại khỏi B | Giá trị bị loại khỏi C | Giá trị bị loại khỏi D | Tổng |
|---|---|---|---|---:|
| \(A=1\) | 1 | 1 | 1 | **3** |
| \(A=2\) | 2 | 2 | Không có 2 | **2** |

LCV ưu tiên **A = 2**, vì làm mất ít lựa chọn hơn. Sau **forward checking**, miền còn lại:

\[
D(B)=\{1\},\qquad D(C)=\{1,3\},\qquad D(D)=\{1,3\}.
\]

### Bước 4 — MRV và suy diễn tiếp

1. **B** chỉ còn \(\{1\}\), được MRV chọn và gán \(B=1\).
2. Ràng buộc \(B\ne C\) loại giá trị 1 khỏi C; nay \(D(C)=\{3\}\).
3. **C** được chọn và gán \(C=3\).
4. Ràng buộc \(C\ne D\) loại 3 khỏi D; \(D(D)=\{1\}\).
5. Gán **D = 1**.

Lời giải tìm được:

\[
\boxed{A=2,\quad B=1,\quad C=3,\quad D=1.}
\]

Kiểm tra năm cạnh:

| Ràng buộc | Giá trị | Hợp lệ? |
|---|---|---|
| \(A\ne B\) | \(2\ne1\) | Có |
| \(A\ne C\) | \(2\ne3\) | Có |
| \(A\ne D\) | \(2\ne1\) | Có |
| \(B\ne C\) | \(1\ne3\) | Có |
| \(C\ne D\) | \(3\ne1\) | Có |

### Điều gì xảy ra nếu thử A = 1 trước?

Sau khi gán \(A=1\) và forward checking:

\[
D(B)=\{2\},\quad D(C)=\{2,3\},\quad D(D)=\{3\}.
\]

Hai biến B và D đều đơn trị; thử \(B=2\) khiến \(C=3\). Nhưng khi đó \(C\ne D\) buộc D khác 3, trong khi miền D chỉ có \(\{3\}\): **domain wipeout**, phải quay lui. Như vậy, ở ví dụ này LCV đã đặt một nhánh dẫn đến lời giải lên trước một nhánh thất bại.

Không được suy rộng rằng **LCV luôn tìm được lời giải ngay ở giá trị đầu tiên**. Có những CSP mà giá trị giữ nhiều lựa chọn cục bộ lại dẫn đến mâu thuẫn khó thấy ở các tầng sâu hơn.

## 7. Forward checking và suy diễn ràng buộc

Ba heuristic quyết định **thứ tự khám phá**. **Suy diễn ràng buộc** quyết định có thể loại bỏ ngay những giá trị nào khi đi theo một nhánh.

### Forward checking hoạt động thế nào?

Khi gán \(X=v\), với từng láng giềng **chưa gán** \(Y\), loại khỏi \(D(Y)\) mọi giá trị \(y\) không thỏa ràng buộc \(C(X,Y)\). Nếu miền nào rỗng, nhánh thất bại; nếu không, tiếp tục.

Ví dụ ràng buộc \(A\ne B\): gán A = 2 và B có miền \(\{1,2\}\), forward checking loại 2, giữ \(\{1\}\). Nếu B vốn chỉ có \(\{2\}\), miền B trở thành rỗng ngay.

### Forward checking khác arc consistency

Forward checking kiểm tra tác động trực tiếp của **biến vừa gán** lên các biến chưa gán. Arc consistency có thể đi sâu hơn: với mỗi giá trị \(x\in D(X)\) và ràng buộc nhị phân \(C(X,Y)\), cần tồn tại ít nhất một giá trị \(y\in D(Y)\) hỗ trợ \(x\). Giá trị không có hỗ trợ bị loại, và việc này có thể tiếp tục lan truyền giữa những biến đều chưa gán.

Ví dụ hai biến chưa gán U, V đều có miền \(\{1\}\) và ràng buộc \(U\ne V\). Chỉ nhìn các miền riêng lẻ, MRV thấy hai biến mỗi biến có một giá trị; **arc consistency** nhận ra ngay không có cặp giá trị hợp lệ. Forward checking thường chỉ phát hiện khi một trong hai biến được gán.

| Cơ chế | Chức năng | Lợi ích và chi phí |
|---|---|---|
| Kiểm tra ràng buộc sau gán | Từ chối phép gán vi phạm với biến đã gán | Đơn giản nhưng có thể phát hiện mâu thuẫn muộn |
| Forward checking | Cập nhật miền láng giềng chưa gán của biến vừa gán | Thường phát hiện miền rỗng sớm với chi phí vừa phải |
| Maintaining Arc Consistency (MAC) | Sau mỗi phép gán, khôi phục tính nhất quán cung trong phần CSP liên quan | Loại thêm giá trị nhưng tốn công suy diễn hơn |

Suy diễn có thể hỗ trợ MRV hiệu quả hơn vì miền còn lại phản ánh nhiều ràng buộc hơn. Tuy nhiên, thuật toán phải **khôi phục miền chính xác khi quay lui**; không thể giữ những giá trị đã bị loại bởi một phép gán đã hủy.

## 8. Backtracking với MRV → degree → LCV

Một sơ đồ thực hiện phù hợp cho CSP miền hữu hạn là:

~~~mermaid
flowchart TD
    A["Phép gán hiện tại và các miền còn lại"] --> B{"Đã gán mọi biến?"}
    B -->|"Có"| OK["Trả lời giải hợp lệ"]
    B -->|"Chưa"| C{"Có miền rỗng?"}
    C -->|"Có"| FAIL["Quay lui"]
    C -->|"Không"| D["Chọn biến: MRV, hòa thì degree"]
    D --> E["Sắp giá trị: LCV"]
    E --> F["Thử lần lượt một giá trị"]
    F --> G["Kiểm tra ràng buộc, forward checking"]
    G --> H{"Miền còn hợp lệ?"}
    H -->|"Không"| I["Thử giá trị kế tiếp"]
    I --> F
    H -->|"Có"| J["Đệ quy với phép gán mới"]
    J --> A
~~~

Giả mã:

~~~text
BACKTRACK(assignment, domains):
    nếu mọi biến đã được gán:
        trả assignment
    nếu tồn tại biến chưa gán có miền rỗng:
        trả FAILURE

    X = biến chưa gán có ít giá trị nhất theo MRV
        (nếu hòa: nhiều láng giềng chưa gán nhất theo degree)

    với mỗi v trong miền X, theo thứ tự ưu tiên LCV:
        nếu X=v xung đột với phép gán hiện tại: tiếp tục
        domains_next = bản sao miền hiện tại
        gán X=v vào bản sao
        áp dụng FORWARD_CHECKING(X=v, domains_next)
        nếu không có miền rỗng:
            result = BACKTRACK(assignment + {X=v}, domains_next)
            nếu result khác FAILURE: trả result

    trả FAILURE
~~~

Lưu ý **LCV không sửa vĩnh viễn miền** chỉ vì đang tính thứ tự giá trị: mọi phép gán thử và suy diễn dùng để tính điểm phải được hoàn tác, hoặc thực hiện trên bản sao. Việc quên hoàn tác có thể loại lời giải hợp lệ mà không báo lỗi rõ ràng.

## 9. Cài đặt Python bằng thư viện chuẩn

Ví dụ dưới đây giải **đúng CSP bốn hoạt động ở phần 6**. Dùng \`set\` cho miền; thứ tự biến và giá trị được cố định để kết quả dễ tái lập. Chương trình minh họa CSP với các ràng buộc **bất đẳng thức nhị phân**, do đó công thức LCV đếm số lần giá trị trùng xuất hiện trong miền láng giềng.

~~~python
# Tô màu đồ thị / xếp lịch: các đầu mút của một cạnh phải khác nhau.
NEIGHBORS = {
    "A": ("B", "C", "D"),
    "B": ("A", "C"),
    "C": ("A", "B", "D"),
    "D": ("A", "C"),
}
INITIAL_DOMAINS = {
    "A": {1, 2},
    "B": {1, 2},
    "C": {1, 2, 3},
    "D": {1, 3},
}


def select_variable(domains, assigned):
    """MRV; nếu hòa thì degree trên các biến chưa gán."""
    remaining = sorted(v for v in domains if v not in assigned)
    remaining_set = set(remaining)
    return min(
        remaining,
        key=lambda v: (
            len(domains[v]),
            -sum(u in remaining_set for u in NEIGHBORS[v]),
            v,  # phá hòa ổn định nếu MRV và degree bằng nhau
        ),
    )


def order_values_lcv(variable, domains, assigned):
    """Thử trước giá trị loại ít lựa chọn ở láng giềng chưa gán."""
    def eliminated(value):
        return sum(
            value in domains[u]
            for u in NEIGHBORS[variable]
            if u not in assigned
        )

    return sorted(domains[variable], key=lambda v: (eliminated(v), v))


def search(domains, assigned, stats):
    if len(assigned) == len(domains):
        return dict(assigned)
    if any(not domains[v] for v in domains if v not in assigned):
        return None

    variable = select_variable(domains, assigned)
    for value in order_values_lcv(variable, domains, assigned):
        stats["trials"] += 1

        # Không được xung đột với biến đã gán.
        if any(
            assigned[u] == value
            for u in NEIGHBORS[variable]
            if u in assigned
        ):
            continue

        # Dùng bản sao để quay lui không làm hỏng miền của nhánh khác.
        next_domains = {v: set(vals) for v, vals in domains.items()}
        next_domains[variable] = {value}
        valid = True

        # Forward checking: với X != Y, loại value khỏi miền Y.
        for neighbor in NEIGHBORS[variable]:
            if neighbor in assigned:
                continue
            next_domains[neighbor].discard(value)
            if not next_domains[neighbor]:
                valid = False
                break

        if not valid:
            stats["domain_wipeouts"] += 1
            continue

        next_assigned = dict(assigned)
        next_assigned[variable] = value
        result = search(next_domains, next_assigned, stats)
        if result is not None:
            return result

    stats["dead_ends"] += 1
    return None


stats = {"trials": 0, "domain_wipeouts": 0, "dead_ends": 0}
solution = search(
    {v: set(vals) for v, vals in INITIAL_DOMAINS.items()},
    {},
    stats,
)

if solution is None:
    print("Không tìm thấy lời giải.")
else:
    # Xác minh trên mọi miền và mọi cạnh của CSP.
    assert all(solution[v] in INITIAL_DOMAINS[v] for v in solution)
    assert all(
        solution[v] != solution[u]
        for v in NEIGHBORS for u in NEIGHBORS[v]
    )
    print("Lời giải:", solution)
    print("Thống kê:", stats)
~~~

Một lời giải dự kiến cho cấu hình này là \`{'A': 2, 'B': 1, 'C': 3, 'D': 1}\`. Chương trình sử dụng **forward checking**, chưa triển khai AC-3 hay MAC; do đó thống kê chỉ phản ánh chiến lược đã mô tả. Thứ tự phá hòa theo tên biến giúp dễ tái lập nhưng không phải tiêu chí tìm kiếm tối ưu.

### Những chỗ phải thay nếu áp dụng bài toán khác

- Nếu ràng buộc là \`X + Y <= 5\` hay điều kiện thời gian, hãy thay kiểm tra \`!=\` bằng **hàm tương thích** phản ánh đúng ràng buộc.
- Nếu quan hệ nhiều biến (*all-different*, tổng tài nguyên, thời gian liên tiếp), cần cơ chế kiểm tra/suy diễn phù hợp với **nhiều biến** thay vì chỉ duyệt láng giềng và loại cùng một giá trị.
- Nếu biến có hàng nghìn giá trị liên tục, CSP miền hữu hạn cơ bản có thể không còn là biểu diễn hiệu quả; có thể cần tối ưu hóa hoặc phương pháp số.
- Nếu muốn **tối ưu chi phí** trong số các phương án hợp lệ, phải thêm hàm mục tiêu và thuật toán tối ưu (như branch and bound, CP-SAT hoặc solver thích hợp). MRV/degree/LCV tự thân chỉ sắp thứ tự tìm kiếm lời giải thỏa ràng buộc.

## 10. Tính đầy đủ, độ phức tạp và những giới hạn

Với \(n\) biến, mỗi biến có tối đa \(d\) giá trị, số phép gán hoàn chỉnh tiềm năng có thể lên tới \(d^n\); tìm kiếm quay lui có **độ phức tạp xấu nhất theo hàm mũ**. MRV, degree và LCV thường giảm số nhánh phải thử trong nhiều trường hợp, nhưng **không loại bỏ** tính khó về mặt tổng quát của CSP.

Các điểm cần phân biệt:

1. **Thứ tự tìm kiếm không giống cắt bỏ nghiệm:** MRV, degree và LCV chỉ quyết định biến/giá trị nào được thử trước. Nếu backtracking cuối cùng thử mọi nhánh còn khả thi, thuật toán vẫn có thể tìm lời giải nếu có.
2. **Suy diễn đúng chỉ loại những giá trị không thể tham gia lời giải:** forward checking với các ràng buộc đã biểu diễn chính xác không loại nghiệm hợp lệ. Ngược lại, triển khai suy diễn sai hoặc không khôi phục miền khi quay lui có thể làm mất nghiệm.
3. **Tính đầy đủ có điều kiện:** với CSP hữu hạn, quay lui không giới hạn ngân sách và kiểm tra ràng buộc chính xác là đầy đủ. Nếu đặt giới hạn thời gian/nút hoặc dùng tìm kiếm heuristic không quay lui, việc “chưa tìm thấy” **không có nghĩa là vô nghiệm**.
4. **Chi phí heuristic cũng đáng kể:** tính LCV bằng suy diễn thử cho từng giá trị có thể rất đắt, nhất là ràng buộc phức tạp; đôi khi một chiến lược đơn giản hơn sẽ nhanh hơn với CSP nhỏ.
5. **Không có đảm bảo tối ưu thời gian chạy:** một heuristic có thể ưu tiên nhánh dẫn đến lời giải sớm trên bộ dữ liệu này nhưng gây nhiều lần quay lui trên bộ dữ liệu khác.

Với mục tiêu **tìm một lời giải hợp lệ**, LCV có thể hữu ích vì ưu tiên nhánh giữ nhiều khả năng cho các biến khác. Nếu mục tiêu **chứng minh không tồn tại lời giải**, thứ tự giá trị LCV có thể cho tác động khác, do cuối cùng cần loại bỏ tất cả các nhánh có thể. Cần đo theo chính mục tiêu thực tế.

## 11. So sánh chiến lược và đo hiệu quả

Một đánh giá có ý nghĩa nên giữ nguyên **bài toán và cơ chế suy diễn**, chỉ thay chiến lược chọn biến/giá trị:

| Cấu hình | Chọn biến | Chọn giá trị | Suy diễn |
|---|---|---|---|
| Baseline | Biến chưa gán đầu tiên theo thứ tự cố định | Giá trị tăng dần | Forward checking |
| MRV | Miền nhỏ nhất | Giá trị tăng dần | Forward checking |
| MRV + degree | Miền nhỏ nhất, hòa chọn degree cao | Giá trị tăng dần | Forward checking |
| MRV + degree + LCV | Như trên | Loại ít lựa chọn nhất trước | Forward checking |

Đo trên **nhiều bài toán đại diện** với quy mô và độ khó khác nhau:

- **Tỷ lệ giải được trong ngân sách** và số trường hợp solver chứng minh vô nghiệm.
- **Số lần thử gán**, số lần phát hiện miền rỗng, số lần quay lui và số nút tìm kiếm.
- **Thời gian thực thi** trung vị và p95, bộ nhớ cực đại, chi phí tính heuristic.
- **Độ nhạy** theo cấu trúc đồ thị, mật độ cạnh, kích thước miền, số lượng biến và loại ràng buộc.

Khi so sánh MRV hoặc LCV, không được bí mật thêm suy diễn mạnh hơn cho một cấu hình vì khi đó không thể tách tác động riêng của heuristic. Nếu thay luôn thuật toán suy diễn, hãy mô tả đó là **một cấu hình khác**. Ghi phiên bản dữ liệu, seed (nếu có ngẫu nhiên), tiêu chí dừng và cách phá hòa để thí nghiệm có thể tái lập.

### Khi nào nên cân nhắc giải pháp khác?

| Tình huống | Hướng tiếp cận |
|---|---|
| CSP hữu hạn nhỏ hoặc trung bình, nhiều ràng buộc nhị phân | Backtracking + MRV/degree/LCV + forward checking hoặc MAC |
| Bài toán lập lịch lớn với ràng buộc toàn cục mạnh | Constraint Programming/CP-SAT, khai thác propagator chuyên dụng |
| Bài toán nhiều ràng buộc tuyến tính và biến liên tục/nguyên | Linear Programming hoặc Mixed-Integer Programming, tùy dạng mô hình |
| Chỉ cần cải thiện nhanh một phép gán đã có cho CSP lớn | Local search, min-conflicts nếu phù hợp với cấu trúc bài toán |
| Cần tối ưu tổng chi phí, chứ không chỉ thỏa mãn | Kết hợp mô hình mục tiêu và solver có cơ chế tìm tối ưu |

Lựa chọn công cụ bắt đầu từ **biến, miền, ràng buộc, mục tiêu và ngân sách**. Heuristic ở bài này là một bộ phận của kỹ thuật tìm kiếm, không phải tên một thuật toán tối ưu toàn năng.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “MRV chọn biến có miền ban đầu nhỏ nhất.” | MRV chọn miền **còn lại tại thời điểm tìm kiếm**, sau cập nhật/suy diễn. |
| “Degree luôn được dùng trước MRV.” | Cách kết hợp thông dụng là **MRV trước, degree để phá hòa**. Có thể dùng biến thể khác nhưng phải ghi rõ. |
| “Degree cao nghĩa là ràng buộc chắc chắn mạnh hơn.” | Degree cơ bản chỉ đếm số láng giềng chưa gán, không đo sức mạnh của quan hệ. |
| “LCV chọn biến còn ít giá trị nhất.” | Đó là **MRV**; LCV chọn **thứ tự giá trị** sau khi đã chọn biến. |
| “LCV loại các giá trị bị chấm điểm kém khỏi miền vĩnh viễn.” | LCV chủ yếu **sắp thứ tự thử**; chỉ suy diễn ràng buộc hợp lệ mới được loại giá trị. |
| “Cứ giữ giá trị ít loại hàng xóm nhất sẽ luôn giải được.” | LCV chỉ nhìn tác động ước lượng/cục bộ; mâu thuẫn sâu hơn có thể vẫn xuất hiện. |
| “Không có giá trị trong miền thì chọn đại một giá trị khác.” | Miền rỗng báo **nhánh thất bại**, cần quay lui. |
| “Forward checking tự kiểm tra hết mâu thuẫn giữa các biến chưa gán.” | Forward checking thông thường chỉ lan truyền từ phép gán mới; MAC/AC-3 sâu hơn. |
| “Solver không tìm được trước timeout nghĩa là CSP vô nghiệm.” | Timeout chỉ có nghĩa **chưa chứng minh được lời giải hoặc vô nghiệm** trong ngân sách. |
| “MRV/LCV giúp tối thiểu chi phí lịch trình.” | Các heuristic này tìm **phép gán thỏa ràng buộc**; muốn tối ưu chi phí cần hàm mục tiêu và thuật toán phù hợp. |

## 13. Bài tập tự kiểm tra

Hãy làm trước khi đọc phần gợi ý.

### Bài 1 — MRV và degree

Tại một bước tìm kiếm, các biến chưa gán có thống kê sau:

| Biến | Miền hiện tại | Số láng giềng chưa gán |
|---|---|---:|
| P | \(\{1,2\}\) | 3 |
| Q | \(\{1\}\) | 1 |
| R | \(\{2,3\}\) | 4 |
| S | \(\{1,2,3\}\) | 5 |

Chọn biến theo MRV và degree. Nếu sau một lần gán miền Q bị loại hết các giá trị, phải làm gì?

### Bài 2 — Chọn biến trong trường hợp hòa

Giả sử P, R đều có hai lựa chọn, Q và S đã được gán. Số láng giềng **chưa gán** của P lần lượt là 1, của R là 2. Biến nào nên chọn khi kết hợp MRV + degree? Có phải sử dụng degree ban đầu của toàn đồ thị không?

### Bài 3 — LCV

Với X có miền \(\{a,b\}\), các láng giềng Y, Z, W phải khác X và có miền:

\[
D(Y)=\{a,b\},\quad D(Z)=\{a,c\},\quad D(W)=\{b,c\}.
\]

Tính số lựa chọn bị loại khi thử X = a và X = b. LCV ưu tiên giá trị nào? Nếu hòa, cần làm gì để kết quả tái lập?

### Bài 4 — Kiểm tra lời giải

Với CSP bốn hoạt động ở phần 6, người học đề xuất \(A=1,B=2,C=3,D=1\). Hãy xác định đề xuất có hợp lệ không; nếu không, chỉ ra ràng buộc hoặc miền bị vi phạm.

### Bài 5 — Thiết kế thí nghiệm

Bạn cần lập lịch cho 20 lớp học, mỗi lớp có 3–6 khung giờ khả dụng, có một số phòng và giảng viên chung. Hãy nêu:

1. Cách biểu diễn biến, miền và ít nhất hai loại ràng buộc.
2. Thứ tự sử dụng MRV, degree và LCV.
3. Một phép đo giúp phân biệt tác động của heuristic với tác động của forward checking.
4. Cách diễn giải nếu solver dừng do hết thời gian.

### Gợi ý tự đối chiếu

1. **Q** được chọn trước vì chỉ còn một giá trị, bất kể degree thấp. Nếu \(D(Q)=\varnothing\), **quay lui**, không tiếp tục chọn Q như thể có thể gán.
2. **R** vì cùng MRV nhưng có hai láng giềng chưa gán, nhiều hơn P. Degree cần được tính trên **phần chưa gán** theo quy tắc bài này.
3. X = a loại a khỏi Y và Z: **2** lựa chọn. X = b loại b khỏi Y và W: **2** lựa chọn. Hai giá trị hòa LCV; có thể dùng thứ tự chữ cái/ID cố định hoặc tiêu chí phụ đã công bố.
4. **Không hợp lệ** vì \(A=1\) và \(D=1\) vi phạm \(A\ne D\). Các giá trị riêng lẻ đều nằm trong miền ban đầu nhưng chưa đủ để bảo đảm lời giải.
5. Một mô hình phù hợp: mỗi biến là lựa chọn thời gian/phòng của một lớp; miền là các cặp (giờ, phòng) khả dụng; ràng buộc không trùng giảng viên/phòng và đủ sức chứa, cùng điều kiện tiên quyết nếu có. Chọn biến MRV, hòa dùng degree, chọn giá trị LCV; so cấu hình trên **cùng cơ chế forward checking**, đo số nút và thời gian. Timeout chỉ nói **chưa tìm thấy/chưa chứng minh trong ngân sách**, không phải vô nghiệm.

## 14. Phiếu kiểm tra trước khi áp dụng heuristic CSP

| Nội dung cần chốt | Câu hỏi |
|---|---|
| Mô hình hóa | Biến, miền, đơn vị và mọi ràng buộc cứng đã đầy đủ, nhất quán chưa? |
| Miền động | Miền có được cập nhật sau gán và khôi phục khi backtrack không? |
| MRV | Biến có miền nhỏ nhất **hiện tại** được ưu tiên chưa? |
| Degree | Khi MRV hòa, đã đếm **láng giềng chưa gán** đúng chưa? |
| LCV | Đã chấm tác động lên miền các biến khác theo **đúng quan hệ ràng buộc** chưa? |
| Suy diễn | Dùng kiểm tra tức thời, forward checking hay MAC? Có xử lý miền rỗng ngay không? |
| Phép gán đầy đủ | Có kiểm tra mọi ràng buộc, kể cả ràng buộc nhiều biến, trước khi trả lời giải không? |
| Ngân sách | Hết thời gian/nút thì báo trạng thái nào? Có phân biệt không tìm thấy với chứng minh vô nghiệm không? |
| Đánh giá | So baseline trên cùng bài toán và cùng suy diễn bằng số nút, backtrack, thời gian chưa? |

**Ghi nhớ:** **MRV chọn biến khó nhất trước** dựa trên miền còn lại; khi có nhiều biến khó ngang nhau, **degree ưu tiên biến ảnh hưởng đến nhiều biến chưa gán**; sau đó **LCV thử giá trị ít hạn chế những quyết định còn lại**. Kết hợp chúng với suy diễn và backtracking đúng sẽ giúp giảm công tìm kiếm trong nhiều CSP, nhưng vẫn phải kiểm tra mọi ràng buộc, quản lý miền chính xác và đánh giá hiệu quả trên dữ liệu thực tế.
