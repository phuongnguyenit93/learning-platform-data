# Backtracking search cho bài toán thỏa mãn ràng buộc

Trong chương **Ràng buộc và kế hoạch** của học phần **AI_MACHINE_LEARNING**, nhiều vấn đề thực tế không yêu cầu dự đoán một con số hay một nhãn, mà yêu cầu **tìm một phương án đáp ứng đồng thời các điều kiện bắt buộc**. Ví dụ: xếp lịch thi để hai lớp có sinh viên chung không thi cùng giờ, phân phòng học đúng sức chứa, tô màu các khu vực sao cho hai khu giáp nhau khác màu hoặc phân công nhân sự theo ca.

Đây là nhóm **bài toán thỏa mãn ràng buộc** (*constraint satisfaction problem*, CSP). Một phương pháp giải nền tảng là **backtracking search**: xây dựng lời giải từng phần, phát hiện nhánh vi phạm ràng buộc, rồi quay lại lựa chọn trước đó để thử phương án khác.

Học phần hướng đến việc **chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa**. CSP thuộc nhánh tìm kiếm và suy luận có cấu trúc: các điều kiện cần tuân thủ được mô hình hóa tường minh, còn kết quả là một phép gán hợp lệ. Những dự đoán từ mô hình học máy có thể hỗ trợ xây dựng chi phí hoặc gợi ý thứ tự tìm kiếm, nhưng **không thay thế bước kiểm tra các ràng buộc bắt buộc**.

Sau bài học, bạn có thể:

1. Xác định **biến**, **miền giá trị** và **ràng buộc** của một CSP.
2. Phân biệt phép gán từng phần, phép gán đầy đủ, tính nhất quán và nghiệm hợp lệ.
3. Giải thích vì sao backtracking có thể bỏ qua cả nhánh tìm kiếm khi phát hiện xung đột.
4. Áp dụng các heuristic **MRV**, **degree** và **LCV** để chọn biến và thứ tự giá trị.
5. So sánh kiểm tra ràng buộc cơ bản với **forward checking** và **arc consistency**.
6. Đọc một chương trình Python giải bài toán tô màu bản đồ, hiểu trạng thái đệ quy, cách hoàn tác và trường hợp vô nghiệm.
7. Đánh giá hiệu quả bằng số nút, số lần quay lui, thời gian và độ đúng của nghiệm.

## 1. Mô hình hóa một CSP

Một bài toán thỏa mãn ràng buộc được biểu diễn bằng bộ ba:

$$
\mathrm{CSP}=(X,D,C),
$$

trong đó:

- **$X=\{X_1,\ldots,X_n\}$** là tập biến cần gán.
- **$D=\{D_1,\ldots,D_n\}$** là tập miền giá trị; mỗi biến $X_i$ được chọn một giá trị trong miền hữu hạn $D_i$ ở phiên bản CSP rời rạc thông dụng.
- **$C=\{C_1,\ldots,C_m\}$** là tập ràng buộc, quy định những tổ hợp giá trị nào được cho phép.

Một **phép gán từng phần** chỉ gán giá trị cho một số biến. Phép gán **đầy đủ** gán đúng một giá trị cho mọi biến. Một **nghiệm** là phép gán đầy đủ mà **mọi ràng buộc đều được thỏa mãn**.

Ví dụ, nếu có $X_1,X_2\in\{1,2,3\}$ và ràng buộc $X_1\ne X_2$:

| Phép gán | Đầy đủ? | Nhất quán với ràng buộc? | Là nghiệm? |
| --- | --- | --- | --- |
| $X_1=1$ | Chưa | Có, chưa thấy vi phạm | Chưa |
| $X_1=1,X_2=1$ | Có | Không | Không |
| $X_1=1,X_2=2$ | Có | Có | Có |

**Nhất quán của phép gán từng phần** nghĩa là chưa có ràng buộc nào có đủ biến được gán mà bị vi phạm; nó **không bảo đảm** phép gán có thể mở rộng thành nghiệm đầy đủ. Chẳng hạn, một biến chưa gán có thể hết mọi giá trị khả thi dù các giá trị đã gán chưa trực tiếp vi phạm.

### 1.1. Ràng buộc đơn ngôi, nhị nguyên và toàn cục

| Loại | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Đơn ngôi (unary)** | Một biến | Lịch thi $X_A$ không được ở ca tối. |
| **Nhị nguyên (binary)** | Hai biến | Hai môn có sinh viên chung: $X_A\ne X_B$. |
| **Nhiều biến / toàn cục (global)** | Ba biến trở lên | Ba phòng hoặc ba ca phải khác nhau: $\operatorname{AllDifferent}(X_A,X_B,X_C)$. |

Ràng buộc có thể là đẳng thức, bất đẳng thức, quan hệ thứ tự, tài nguyên hoặc quy tắc chuyên ngành. Ví dụ, nếu biến mang cặp **(phòng, ca thi)**, một ràng buộc có thể cấm hai môn dùng cùng phòng và ca.

**Ràng buộc cứng** (*hard constraint*) bắt buộc thỏa mãn. Những mong muốn như “hạn chế thi cuối tuần” là **ràng buộc mềm** (*soft constraint*): chúng thường được đưa vào một hàm chi phí hoặc mức ưu tiên, chuyển bài toán thành **tối ưu hóa có ràng buộc** nếu cần tìm phương án tốt nhất. Backtracking CSP thuần túy trước hết trả lời câu hỏi **có tồn tại phương án hợp lệ hay không?**

### 1.2. Ví dụ thực tế: xếp lịch kiểm tra

Giả sử ba môn $A,B,C$ cần xếp vào một trong ba ca $S_1,S_2,S_3$. Hai môn $A$ và $B$ có sinh viên học chung; $B$ và $C$ cũng có sinh viên học chung. Môn $A$ không thể thi ở $S_3$ do giảng viên bận.

Ta xác định:

$$
X=\{A,B,C\},\quad
D_A=\{S_1,S_2\},\quad
D_B=D_C=\{S_1,S_2,S_3\}.
$$

Ràng buộc:

$$
A\ne B,\qquad B\ne C.
$$

Phép gán $A=S_1,B=S_2,C=S_1$ là một nghiệm. Hai môn $A$ và $C$ được phép thi cùng ca vì ví dụ **không có** ràng buộc giữa chúng. Ngược lại, nếu có giới hạn phòng hoặc giám thị chưa đưa vào mô hình thì nghiệm CSP này **chưa chứng minh lịch khả thi trong thực tế**. Chất lượng mô hình hóa quyết định ý nghĩa của nghiệm.

## 2. Bài toán xuyên suốt: tô màu bốn vùng

Xét bốn vùng ký hiệu $A,B,C,D$. Hai vùng có chung biên giới theo danh sách sau không được cùng màu:

$$
E=\{(A,B),(A,C),(B,C),(B,D),(C,D)\}.
$$

Mỗi vùng có thể nhận một trong ba màu:

$$
D_A=D_B=D_C=D_D=\{\text{đỏ},\text{xanh dương},\text{xanh lá}\}.
$$

Ràng buộc cho mỗi cạnh $(u,v)\in E$ là:

$$
\operatorname{color}(u)\ne\operatorname{color}(v).
$$

Biểu diễn quan hệ:

~~~text
    A -------- B
     \        /|
      \      / |
       \    /  |
        \  /   |
         C ----D

Canh thuc te: AB, AC, BC, BD, CD.
~~~

Sơ đồ chữ chỉ có tính minh họa, **danh sách $E$ mới là định nghĩa chính xác** của các cạnh. Từ đó:

| Biến | Các vùng kề | Bậc |
| --- | --- | ---: |
| $A$ | $B,C$ | 2 |
| $B$ | $A,C,D$ | 3 |
| $C$ | $A,B,D$ | 3 |
| $D$ | $B,C$ | 2 |

Đây là một **CSP nhị nguyên**: mỗi ràng buộc chỉ liên quan hai vùng. Với bốn biến và ba giá trị, nếu liệt kê mọi phép gán mà chưa dùng ràng buộc để loại sớm thì có:

$$
3^4=81
$$

phép gán đầy đủ có thể phải xem xét trong trường hợp xấu. Đề bài đủ nhỏ để theo dõi bằng tay, nhưng cùng kỹ thuật áp dụng được với số vùng lớn hơn và các CSP rời rạc khác.

## 3. Backtracking: xây phép gán từng phần và quay lui

Backtracking có thể xem là **tìm kiếm theo chiều sâu** (*depth-first search*, DFS) trên cây các phép gán. Mỗi tầng thường gán thêm một biến chưa gán:

1. Nếu **mọi biến đã có giá trị**, trả về phép gán (sau khi đảm bảo các ràng buộc đều thỏa).
2. Chọn một biến chưa gán.
3. Lần lượt thử các giá trị trong miền của biến.
4. Với một giá trị, kiểm tra xem phép gán mới **có vi phạm ràng buộc** nào đã đủ thông tin để xét không.
5. Nếu hợp lệ, gán giá trị và tiếp tục đệ quy. Nếu nhánh sâu hơn không tìm được nghiệm, **hủy phép gán mới** rồi thử giá trị khác.
6. Nếu mọi giá trị đều thất bại, trả tín hiệu thất bại để tầng trước quay lui.

Pseudocode:

~~~text
BACKTRACK(assignment):
    if tat_ca_bien_da_duoc_gan:
        return ban_sao_cua_assignment

    var = SELECT_UNASSIGNED_VARIABLE(assignment)

    for value in ORDER_DOMAIN_VALUES(var, assignment):
        if CONSISTENT(var, value, assignment):
            assignment[var] = value

            result = BACKTRACK(assignment)
            if result la mot nghiem:
                return result

            bo_gan_assignment[var]      # Quay lui

    return FAILURE
~~~

Điểm quyết định là **pruning** (*loại nhánh sớm*): nếu một phép gán đã vi phạm ràng buộc cứng, **mọi phép gán mở rộng của nó đều không thể trở thành nghiệm** (với ràng buộc trên các giá trị đã gán không thay đổi). Ta bỏ cả cây con thay vì thử mọi tổ hợp còn lại.

### 3.1. Diễn tiến khi tìm một nghiệm tô màu

Giả sử thử gán biến theo thứ tự $A,B,C,D$, xét màu theo thứ tự **đỏ, xanh dương, xanh lá** và kiểm tra tính hợp lệ ngay khi gán:

| Bước | Thao tác | Kết quả |
| --- | --- | --- |
| 1 | $A=\text{đỏ}$ | Hợp lệ. |
| 2 | Thử $B=\text{đỏ}$ | Vi phạm $A\ne B$; bỏ ngay. |
| 3 | Thử $B=\text{xanh dương}$ | Hợp lệ. |
| 4 | Thử $C=\text{đỏ}$ | Vi phạm $A\ne C$; bỏ. |
| 5 | Thử $C=\text{xanh dương}$ | Vi phạm $B\ne C$; bỏ. |
| 6 | Thử $C=\text{xanh lá}$ | Hợp lệ. |
| 7 | Thử $D=\text{đỏ}$ | Khác $B$ và $C$, hợp lệ. |

Một nghiệm tìm được:

$$
A=\text{đỏ},\quad
B=\text{xanh dương},\quad
C=\text{xanh lá},\quad
D=\text{đỏ}.
$$

Vì $A$ và $D$ không có cạnh nối trong $E$, chúng được phép cùng màu.

Trong ví dụ này, ta đã **loại giá trị xung đột** nhưng chưa phải quay lui lên một biến đã gán, vì vẫn luôn tìm được một giá trị khả thi cho biến kế tiếp. “Backtracking search” là tên chiến lược có khả năng quay lui, không có nghĩa mọi lần chạy đều buộc phải lùi về tầng trước.

### 3.2. Trường hợp phải quay lui và bài toán vô nghiệm

Xét chỉ ba biến $A,B,C$ tạo thành tam giác, tức có các cạnh $AB,BC,AC$, nhưng **chỉ cho phép hai màu** đỏ và xanh:

~~~text
         A
        / \
       B---C
~~~

Nếu $A=\text{đỏ}$, thì $B$ và $C$ đều phải **xanh** để khác $A$. Nhưng do $B$ kề $C$, chúng lại phải **khác nhau**. Không thể đồng thời thỏa tất cả ba ràng buộc.

Một nhánh tìm có thể diễn ra:

~~~text
A=do
  B=do        -> xung dot voi A
  B=xanh
    C=do      -> xung dot voi A
    C=xanh    -> xung dot voi B
    C=het gia tri
  -> lui ve B, khong con gia tri
-> lui ve A, thu A=xanh
  ... moi nhanh deu that bai
-> FAILURE
~~~

Backtracking **đầy đủ** trên các miền hữu hạn, khi xét hết giá trị hợp lệ và không cắt sai, sẽ kết luận **vô nghiệm** nếu mọi nhánh đều thất bại. Cần phân biệt “đã chứng minh vô nghiệm” với “đã hết thời gian tìm”: timeout chỉ cho biết thuật toán **chưa tìm ra kết quả trong ngân sách**, không đủ để kết luận vô nghiệm.

## 4. Biến thể tìm kiếm và vai trò của kiểm tra nhất quán

### 4.1. Không cần sinh tất cả phép gán đầy đủ

**Generate-and-test** ngây thơ tạo mọi bộ giá trị rồi mới kiểm tra tất cả điều kiện. Backtracking kiểm tra sớm khi một biến vừa được gán; nó bỏ ngay những phần mở rộng chắc chắn không hợp lệ.

Ví dụ nếu $A=\text{đỏ}$, việc thử $B=\text{đỏ}$ bị loại ngay, bất kể $C,D$ nhận màu nào. Nhánh gồm $3^2=9$ phép gán đầy đủ dưới $A=\text{đỏ},B=\text{đỏ}$ không cần được duyệt.

### 4.2. “Nhất quán” không đồng nghĩa “chắc chắn có nghiệm”

Một phép gán từng phần được coi là nhất quán khi các ràng buộc đang có đủ giá trị đều không bị vi phạm. Có thể chưa thấy mâu thuẫn nhưng không còn cách mở rộng.

Ví dụ với tam giác hai màu, phép gán $A=\text{đỏ},B=\text{xanh}$ chưa vi phạm cạnh $AB$. Tuy nhiên $C$ phải khác cả đỏ và xanh, nên không còn màu. Kiểm tra các cạnh chỉ sau khi **gán $C$** sẽ phát hiện thất bại muộn; một số kỹ thuật suy luận có thể phát hiện sớm hơn.

### 4.3. Tìm một nghiệm, liệt kê nghiệm và tối ưu nghiệm

Ba yêu cầu khác nhau:

| Yêu cầu | Điều kiện dừng | Kết quả |
| --- | --- | --- |
| **Tìm một nghiệm CSP** | Dừng ngay khi có một phép gán đầy đủ thỏa mọi ràng buộc. | Một nghiệm hoặc xác nhận vô nghiệm sau khi tìm hết. |
| **Liệt kê mọi nghiệm** | Không dừng ở nghiệm đầu; tiếp tục nhánh khác. | Tập tất cả nghiệm; có thể rất lớn. |
| **Tối ưu có ràng buộc (COP)** | Tìm phương án hợp lệ có điểm tốt nhất theo hàm mục tiêu. | Cần so sánh chi phí, có thể dùng branch-and-bound hoặc bộ giải tối ưu. |

Trong xếp lịch, chỉ đáp ứng các điều kiện cứng là một mục tiêu CSP. Nếu còn muốn **giảm số buổi tối hoặc khoảng chờ**, cần thêm hàm chi phí và chiến lược tối ưu; tìm được một lịch hợp lệ chưa chứng minh đó là lịch có chi phí nhỏ nhất.

## 5. Heuristic: chọn biến và giá trị để tìm nhanh hơn

Backtracking có thể duyệt cùng một không gian lời giải theo những thứ tự rất khác nhau. **Heuristic** thay đổi thứ tự thử, không nhất thiết thay đổi tập nghiệm hợp lệ. Chúng thường giúp phát hiện mâu thuẫn sớm hoặc ưu tiên các nhánh dễ mở rộng.

### 5.1. MRV – Minimum Remaining Values

**MRV** chọn biến chưa gán có **ít giá trị còn hợp lệ nhất** trong miền hiện tại. Đây là nguyên tắc *fail first*: ưu tiên biến khó để mâu thuẫn lộ ra sớm.

Ví dụ sau một số phép gán/lan truyền:

| Biến chưa gán | Giá trị còn lại | Số giá trị |
| --- | --- | ---: |
| $A$ | {đỏ, xanh lá} | 2 |
| $C$ | {xanh lá} | 1 |
| $D$ | {đỏ, xanh dương, xanh lá} | 3 |

MRV chọn **$C$** vì chỉ còn một lựa chọn. Nếu một biến có miền rỗng, nhánh hiện tại thất bại ngay, không cần thử gán biến ấy.

MRV cần dựa trên **miền đã được cập nhật chính xác**; chỉ nhìn kích thước miền gốc là không đủ. Trong mô hình không duy trì các miền sau suy luận, có thể tính số lựa chọn hợp lệ theo phép gán hiện tại để áp dụng cùng ý tưởng.

### 5.2. Degree heuristic – phá hòa bằng số ràng buộc với biến chưa gán

Nếu nhiều biến cùng ít giá trị còn lại, có thể ưu tiên biến **ràng buộc nhiều biến chưa gán khác nhất**. Đây là *degree heuristic* hoặc biến thể *dynamic degree*.

Trên đồ thị tô màu ban đầu, bốn biến có ba màu nên MRV hòa. $B$ và $C$ đều có bậc 3, lớn hơn bậc 2 của $A,D$. Vì thế chọn $B$ hoặc $C$ trước là một lựa chọn hợp lý.

Sau khi một số biến đã được gán, nên tính bậc trên **các biến chưa gán** thay vì chỉ nhìn bậc cố định của đồ thị ban đầu. Nếu mọi tiêu chí vẫn hòa, cần quy tắc ổn định, chẳng hạn thứ tự tên, để kết quả có thể tái tạo.

### 5.3. LCV – Least Constraining Value

Khi đã chọn biến, **LCV** ưu tiên giá trị khiến **các biến chưa gán khác còn nhiều lựa chọn nhất**. Trong tô màu nhị nguyên, một cách chấm nhanh là đếm số giá trị sẽ bị loại khỏi miền các vùng kề chưa gán nếu thử màu đó.

Giả sử đã chọn $B$, có hai màu hợp lệ đỏ và xanh, trong khi:

- Một hàng xóm chưa gán chỉ còn {đỏ, xanh lá}.
- Hàng xóm khác chỉ còn {đỏ, xanh}.

Nếu chọn **đỏ**, mỗi hàng xóm mất một lựa chọn, tổng cộng 2. Nếu chọn **xanh**, hàng xóm thứ nhất không mất gì, hàng xóm thứ hai mất một lựa chọn, tổng cộng 1. Theo quy tắc này, LCV ưu tiên **xanh**.

LCV là heuristic; nếu muốn tìm **tất cả** nghiệm hoặc chứng minh vô nghiệm, thuật toán vẫn phải xét những giá trị hợp lệ còn lại. Chọn giá trị tốt theo LCV cũng không đảm bảo đó là thành phần của nghiệm cuối.

### 5.4. Cách phối hợp

Một công thức lựa chọn phổ biến:

~~~text
Chon bien:
    MRV it gia tri con lai nhat
    neu hoa -> degree voi nhung bien chua gan lon nhat
    neu van hoa -> quy tac thu tu co dinh

Thu gia tri:
    LCV: gia tri loai it lua chon cua hang xom nhat
    neu hoa -> quy tac thu tu co dinh
~~~

Trong đồ thị bốn vùng, ban đầu có thể chọn $B$ nhờ degree. Nếu $B=\text{đỏ}$, các vùng kề $A,C,D$ không thể đỏ. Khi chọn tiếp $C$, có thể cho $C=\text{xanh dương}$; khi đó $A,D$ đều có thể xanh lá. Kết quả là $B=\text{đỏ},C=\text{xanh dương},A=D=\text{xanh lá}$, thỏa mọi cạnh.

## 6. Suy luận khi tìm kiếm: forward checking và arc consistency

Backtracking cơ bản chỉ kiểm tra việc gán một giá trị có xung đột với những biến **đã được gán** hay không. Ta có thể phát hiện thất bại sớm hơn bằng cách **thu hẹp miền còn lại** của các biến chưa gán sau mỗi quyết định.

### 6.1. Forward checking

**Forward checking (FC)** là cơ chế sau khi gán $X_i=v$ sẽ xem xét ràng buộc giữa $X_i$ và những biến chưa gán có liên quan, rồi loại các giá trị của chúng **không còn tương thích với phép gán mới**. Với CSP tô màu:

~~~text
Sau khi gan B = do:
    D_A = {xanh duong, xanh la}
    D_C = {xanh duong, xanh la}
    D_D = {xanh duong, xanh la}
~~~

Nếu một biến chưa gán bị loại hết giá trị, nhánh hiện tại không thể có nghiệm; thuật toán có thể quay lui **trước khi cố gán biến ấy**.

Khi quay lui, những giá trị từng bị loại do quyết định vừa hủy **phải được phục hồi**. Hai cách tổ chức phổ biến:

1. **Sao chép miền trước khi thử một nhánh:** dễ hiểu, an toàn cho ví dụ nhỏ, tốn thêm bộ nhớ và công sao chép.
2. **Ghi nhật ký các giá trị bị loại (trail) rồi hoàn tác:** tiết kiệm sao chép trong các bộ giải lớn nhưng dễ sai nếu bỏ sót bước phục hồi.

Trong CSP nhị nguyên tô màu với ràng buộc khác màu, một bước FC đơn giản là loại màu đang gán khỏi miền của các hàng xóm chưa gán. Trong CSP tổng quát, **không thể mặc định mọi ràng buộc đều được xử lý bằng phép xóa cùng một giá trị**: cần sử dụng đúng quan hệ ràng buộc của từng cặp biến, và với ràng buộc nhiều biến cần cơ chế lọc tương ứng.

### 6.2. Forward checking mạnh hơn kiểm tra gán, nhưng chưa phải arc consistency

Hãy quay lại **tam giác $A,B,C$ chỉ có hai màu**. Gán $A=\text{đỏ}$:

$$
D_B=D_C=\{\text{xanh}\}.
$$

FC sau khi gán $A$ chưa thấy miền nào rỗng: cả $B$ và $C$ đều còn màu xanh. Tuy vậy $B$ và $C$ có cạnh nối, nên chúng không thể **cùng xanh**. Mâu thuẫn chỉ được phát hiện khi gán tiếp $B$ hoặc khi suy luận thêm về ràng buộc giữa **hai biến chưa gán**.

Đó là động lực của **arc consistency (AC)**, một mức suy luận mạnh hơn đối với các CSP nhị nguyên.

### 6.3. Arc consistency: mỗi giá trị cần có giá trị hỗ trợ

Với ràng buộc nhị nguyên $C_{ij}(X_i,X_j)$, cung có hướng $(X_i,X_j)$ được gọi là **arc-consistent** nếu với **mọi** giá trị $a\in D_i$ đều tồn tại **ít nhất một** $b\in D_j$ sao cho $C_{ij}(a,b)$ đúng.

Một bước **REVISE($X_i,X_j$)** loại khỏi $D_i$ những giá trị không tìm được giá trị hỗ trợ trong $D_j$. Nếu $D_i$ thay đổi, các cung khác liên quan tới $X_i$ có thể cần được kiểm tra lại. Thuật toán **AC-3** duy trì hàng đợi các cung để lặp việc sửa miền đến khi:

- Không còn cung cần xử lý: các cung được xét đã nhất quán; **chưa chắc có nghiệm toàn cục**.
- Hoặc một miền rỗng: phát hiện nhánh hiện tại **vô nghiệm**.

Trong tam giác hai màu sau khi gán $A=\text{đỏ}$, $D_B=D_C=\{\text{xanh}\}$. Ràng buộc $B\ne C$ không cho giá trị xanh của $B$ một giá trị hỗ trợ ở $D_C$, nên bước REVISE loại nó, tạo miền rỗng và phát hiện mâu thuẫn mà không cần gán tiếp biến.

Khi áp dụng **duy trì nhất quán cung trong lúc tìm kiếm** (*maintaining arc consistency*, MAC), thuật toán có thể thực hiện các bước lọc cung sau mỗi quyết định, rồi quay lui nếu phát hiện miền rỗng. MAC thường loại nhiều nhánh hơn FC nhưng có thêm chi phí suy luận.

| Kỹ thuật | Kiểm tra/lọc những gì? | Phát hiện được trong tam giác hai màu sau $A=\text{đỏ}$? |
| --- | --- | --- |
| **Kiểm tra gán cơ bản** | Các ràng buộc có đủ biến đã gán. | Chưa. |
| **Forward checking** | Giá trị không tương thích trực tiếp với biến vừa gán. | Chưa; $B,C$ đều còn xanh. |
| **Arc consistency** | Mỗi giá trị của một biến cần có giá trị hỗ trợ ở biến liên quan. | Có; ràng buộc $B\ne C$ tạo miền rỗng. |

**AC không đồng nghĩa giải được mọi CSP bằng suy luận.** Có những CSP nhất quán cung nhưng vô nghiệm toàn cục; vẫn cần tìm kiếm hoặc kỹ thuật suy luận mạnh hơn. Với ràng buộc toàn cục như **AllDifferent**, bộ giải chuyên dụng có thể lan truyền mạnh hơn nhiều so với việc chỉ kiểm tra các cặp bất đẳng thức.

### 6.4. Kết hợp với MRV, degree và LCV

Khi duy trì miền được lọc bởi FC hoặc MAC, kích thước miền trở thành tín hiệu trực tiếp cho **MRV**. Degree giải quyết tình huống nhiều biến có cùng số giá trị còn lại; LCV thử giá trị ít làm mất lựa chọn của các biến khác.

Một vòng tìm có thể khái quát:

~~~text
Chon bien theo MRV, neu hoa theo degree
    |
Thu gia tri theo LCV
    |
Kiem tra rang buoc voi assignment
    |
Ap dung forward checking / propagation tren ban sao mien
    |
Neu mien nao rong: loai nhanh va thu gia tri khac
Neu khong: de quy
    |
Neu de quy that bai: hoan tac assignment va mien
~~~

Cần phân biệt **heuristic chọn thứ tự** với **suy luận loại giá trị**. MRV/LCV chỉ đổi thứ tự thăm nhánh; FC/MAC thực sự làm nhỏ miền theo những suy diễn từ ràng buộc. Cả hai đều phải **giữ tính đúng**: không được xóa một giá trị vẫn có thể xuất hiện trong nghiệm hợp lệ.

## 7. Hiện thực Python: tô màu bản đồ với backtracking và forward checking

Đoạn mã sau dùng **thư viện chuẩn Python**, chỉ xử lý CSP tô màu đồ thị với ràng buộc **hai vùng kề không cùng màu**. Mục tiêu là minh họa rõ các thành phần: phép gán, miền còn lại, MRV + degree, LCV, forward checking và quay lui. Đây **không phải bộ giải CSP tổng quát** cho mọi loại ràng buộc.

~~~python
def solve_map_coloring(regions, edges, colors):
    """Tra mot phep gan mau hop le, hoac None neu vo nghiem."""
    regions = tuple(regions)
    colors = tuple(dict.fromkeys(colors))

    if len(regions) != len(set(regions)):
        raise ValueError("Region names must be unique")

    neighbors = {region: set() for region in regions}
    for left, right in edges:
        if left not in neighbors or right not in neighbors:
            raise ValueError("Edge references an unknown region")
        if left == right:
            return None  # Rang buoc X != X khong the thoa.
        neighbors[left].add(right)
        neighbors[right].add(left)

    if regions and not colors:
        return None

    assignment = {}
    domains = {region: set(colors) for region in regions}
    region_order = {name: i for i, name in enumerate(regions)}
    color_order = {name: i for i, name in enumerate(colors)}

    def choose_variable(current_domains):
        unassigned = [v for v in regions if v not in assignment]
        # MRV: mien nho nhat. Degree: nhieu hang xom chua gan nhat.
        return min(
            unassigned,
            key=lambda v: (
                len(current_domains[v]),
                -sum(w not in assignment for w in neighbors[v]),
                region_order[v],
            ),
        )

    def order_values(var, current_domains):
        # LCV: so gia tri se bi loai o cac hang xom chua gan.
        def impact(color):
            return sum(
                color in current_domains[w]
                for w in neighbors[var]
                if w not in assignment
            )

        return sorted(
            current_domains[var],
            key=lambda color: (impact(color), color_order[color]),
        )

    def backtrack(current_domains):
        if len(assignment) == len(regions):
            return assignment.copy()

        var = choose_variable(current_domains)
        for color in order_values(var, current_domains):
            # Nhat quan voi cac bien da gan.
            if any(
                assignment[w] == color
                for w in neighbors[var]
                if w in assignment
            ):
                continue

            # Tao mien rieng cho nhanh nay: quay lui khong ro ri trang thai.
            next_domains = {
                v: set(values)
                for v, values in current_domains.items()
            }
            next_domains[var] = {color}

            # Forward checking cho rang buoc khac mau.
            feasible = True
            for w in neighbors[var]:
                if w not in assignment:
                    next_domains[w].discard(color)
                    if not next_domains[w]:
                        feasible = False
                        break
            if not feasible:
                continue

            assignment[var] = color
            result = backtrack(next_domains)
            if result is not None:
                return result

            # Neu nhanh that bai, huy gan truoc khi thu mau tiep theo.
            del assignment[var]

        return None

    return backtrack(domains)


regions = ["A", "B", "C", "D"]
edges = [("A", "B"), ("A", "C"), ("B", "C"),
         ("B", "D"), ("C", "D")]
colors = ["do", "xanh_duong", "xanh_la"]

solution = solve_map_coloring(regions, edges, colors)
print(solution)
assert solution is not None
assert set(solution) == set(regions)
assert all(solution[a] != solution[b] for a, b in edges)

# Tam giac voi hai mau la CSP vo nghiem.
impossible = solve_map_coloring(
    ["A", "B", "C"],
    [("A", "B"), ("B", "C"), ("A", "C")],
    ["do", "xanh"],
)
print(impossible)
assert impossible is None
~~~

Với đúng dữ liệu mẫu và thứ tự khai báo trên, kết quả dự kiến:

~~~text
{'B': 'do', 'C': 'xanh_duong', 'A': 'xanh_la', 'D': 'xanh_la'}
None
~~~

Nghiệm hợp lệ vì hai vùng có cạnh nối luôn khác màu; $A$ và $D$ có thể trùng màu vì chúng không có cạnh nối. Những thứ tự chọn biến hoặc sắp màu khác cũng có thể cho ra **nghiệm hợp lệ khác**. Giá trị **None** cho tam giác hai màu chỉ được trả về sau khi mọi khả năng đã bị loại, không phải do hết ngân sách thời gian.

### 7.1. Giải thích các điểm quan trọng trong mã

| Thành phần | Vai trò trong thuật toán |
| --- | --- |
| **neighbors** | Biểu diễn đồ thị ràng buộc; mỗi cạnh tương ứng điều kiện khác màu. |
| **assignment** | Chỉ chứa các biến đã được quyết định tại nhánh hiện tại. |
| **current_domains** | Miền còn lại được cập nhật riêng cho mỗi nhánh đệ quy. |
| **choose_variable** | MRV; nếu hòa, chọn biến có nhiều hàng xóm chưa gán nhất; nếu vẫn hòa, chọn theo thứ tự đầu vào. |
| **order_values** | LCV: đếm tác động lên những miền của các hàng xóm chưa gán. |
| **feasible** | Dừng ngay nếu forward checking làm một miền trống. |
| **assignment.copy()** | Trả về nghiệm độc lập với những thay đổi sau đó. |
| **del assignment[var]** | Hủy quyết định khi nhánh không tìm được nghiệm. |

Sao chép **next_domains** giúp minh họa rõ việc không để thay đổi miền từ nhánh này ảnh hưởng nhánh khác. Với CSP lớn, có thể dùng một **trail** ghi các giá trị đã xóa và hoàn tác khi quay lui, nhưng phải xử lý trạng thái thật cẩn thận.

### 7.2. Vì sao đây là tìm kiếm hoàn chỉnh trên bài toán đồ thị hữu hạn?

Mỗi lần gọi đệ quy thành công chọn **một biến chưa gán**, mỗi biến được thử tối đa số màu hữu hạn trong miền của nó, và không có biến nào được gán hai lần trên cùng một nhánh. Vì vậy độ sâu đệ quy không vượt số vùng.

Việc loại một màu khỏi miền hàng xóm chỉ xảy ra khi vùng vừa gán cùng màu đó, chính là ràng buộc **phải khác màu** của ví dụ. Vì thế không bỏ một phép gán nào có thể mở rộng thành nghiệm. Khi không có nghiệm, chương trình thử hết các nhánh còn hợp lệ và trả None. Khi có nghiệm, nó kiểm tra mọi cạnh khi gán biến liên quan rồi trả về bản sao assignment.

Nếu biến hoặc giá trị ở một CSP thực không phải chuỗi có thể băm, hoặc ràng buộc không phải “khác màu”, phải thiết kế lại cách biểu diễn và cơ chế lọc; không sao chép nguyên xi mã đồ thị để giải xếp lịch có ràng buộc phòng, sức chứa hoặc AllDifferent.

### 7.3. Cần bổ sung gì nếu muốn dùng trong hệ thống thật?

Chương trình này không có giới hạn thời gian, giải thích nguyên nhân vô nghiệm, xử lý ràng buộc có trọng số, điều kiện nhiều biến hoặc kiểm tra bất biến phức tạp. Với dữ liệu lớn, còn cần đo hiệu năng, phân quyền dữ liệu và cơ chế lưu/báo cáo.

Đặc biệt, nếu cần **dừng sớm vì timeout**, phải trả trạng thái kiểu **UNKNOWN/TIMEOUT**, không đánh đồng với **UNSAT**. Một lời giải đầy đủ và hợp lệ tìm được trước khi dừng có thể dùng; nếu chưa có thì không có bằng chứng rằng bài toán vô nghiệm.

## 8. Từ tô màu bản đồ đến xếp lịch với ràng buộc thực tế

Bài toán tô màu chỉ có một loại ràng buộc **khác màu**. Trong xếp lịch, mỗi biến có thể chứa **nhiều thuộc tính** như ca và phòng, còn ràng buộc cần xét cả giáo viên, sinh viên, sức chứa và tài nguyên.

Giả sử một trường muốn xếp ba môn $M_1,M_2,M_3$ vào hai ca $S_1,S_2$ và hai phòng $R_1,R_2$:

| Môn | Số sinh viên | Nhóm xung đột lịch |
| --- | ---: | --- |
| $M_1$ | 40 | Có sinh viên chung với $M_2$. |
| $M_2$ | 25 | Có sinh viên chung với $M_1$ và $M_3$. |
| $M_3$ | 30 | Có sinh viên chung với $M_2$. |

Hai phòng có sức chứa:

$$
\operatorname{cap}(R_1)=50,\qquad \operatorname{cap}(R_2)=30.
$$

**Biến:** mỗi môn $M_i$ nhận một giá trị là cặp $(S_j,R_k)$, thể hiện ca và phòng được phân.

**Miền giá trị ban đầu:** mọi cặp ca–phòng, sau đó lọc theo sức chứa. Ví dụ $M_1$ có 40 sinh viên, nên **không thể dùng $R_2$**. Khi đó:

$$
D_{M_1}=\{(S_1,R_1),(S_2,R_1)\}.
$$

Đối với $M_2$ và $M_3$, cả hai phòng đều đủ chỗ, nên miền của mỗi môn chứa bốn cặp ca–phòng.

**Ràng buộc cứng:**

1. Hai môn có sinh viên chung **không được thi cùng ca**: $\operatorname{slot}(M_1)\ne\operatorname{slot}(M_2)$ và $\operatorname{slot}(M_2)\ne\operatorname{slot}(M_3)$.
2. Hai môn bất kỳ không được dùng **cùng một phòng tại cùng một ca**.
3. Phòng phải có sức chứa không nhỏ hơn số sinh viên của môn.

Một phép gán đáp ứng tất cả điều kiện:

| Môn | Ca | Phòng |
| --- | --- | --- |
| $M_1$ | $S_1$ | $R_1$ |
| $M_2$ | $S_2$ | $R_2$ |
| $M_3$ | $S_1$ | $R_2$ |

Kiểm tra: $M_1$ và $M_2$ khác ca; $M_2$ và $M_3$ khác ca; cùng ca $S_1$ thì $M_1$ dùng $R_1$, $M_3$ dùng $R_2$; số sinh viên mỗi môn không vượt sức chứa.

Đây là **ví dụ tự chứa với số liệu giả định**, chưa xét giảng viên, thời lượng thi, thiết bị, giám thị hay các quy định khác. Nếu bài toán thực có những điều kiện này, chúng cần được bổ sung thành ràng buộc. Một lịch chỉ được xem là hợp lệ theo **các ràng buộc đã mô hình hóa**.

### 8.1. Hai cách biểu diễn biến dẫn đến ràng buộc khác nhau

**Cách A: mỗi môn là một biến**, miền là những cặp $(ca, phòng)$. Ràng buộc phòng và trùng lịch được kiểm tra bằng cách so sánh các cặp giá trị.

**Cách B: tách hai biến cho mỗi môn**, chẳng hạn $S_{M_1}$ và $R_{M_1}$. Khi đó cần ràng buộc nối ca và phòng, đồng thời kiểm tra sức chứa và việc dùng chung tài nguyên giữa nhiều môn.

Không có cách nào luôn vượt trội. Một biểu diễn có miền lớn nhưng ít biến có thể thuận tiện hơn cho một bộ giải; cách khác có nhiều biến nhưng dễ mô tả ràng buộc. Khi quyết định, cần cân nhắc số biến, kích thước miền, cấu trúc ràng buộc và khả năng suy luận.

### 8.2. Điều kiện bắt buộc và sở thích nên được tách riêng

Giả sử ngoài các điều kiện cứng, trường muốn **tránh ca tối**, **giảm khoảng chờ giữa hai kỳ thi** hoặc **chia đều lịch cho các ngày**. Nếu ta biến mọi sở thích thành ràng buộc cứng, CSP có thể vô nghiệm dù thực tế có nhiều phương án sử dụng được.

Một thiết kế thường là:

- **Ràng buộc cứng:** an toàn, sức chứa, không xung đột, quy định bắt buộc.
- **Ràng buộc mềm:** sự tiện lợi, mức cân bằng, sở thích của người dùng.
- **Hàm mục tiêu:** tổng chi phí của những sở thích chưa được đáp ứng, có trọng số nếu cần.

Backtracking CSP thuần tìm phương án đáp ứng toàn bộ điều kiện cứng. Muốn chọn phương án có chi phí nhỏ nhất trong số các phương án hợp lệ, có thể kết hợp **branch-and-bound** hoặc chuyển sang bộ giải tối ưu có hỗ trợ ràng buộc và mục tiêu.

## 9. Tính đúng, tính đầy đủ và độ phức tạp

### 9.1. Vì sao backtracking đúng?

Với CSP hữu hạn, giả sử:

- Mỗi bước chỉ gán một biến chưa gán, không bỏ sót biến.
- Mọi ràng buộc được kiểm tra đúng; mọi phép lọc miền là **hợp lý**, tức chỉ loại giá trị không thể nằm trong nghiệm mở rộng của nhánh hiện tại.
- Thuật toán thử toàn bộ giá trị có thể còn lại, trừ những giá trị đã được chứng minh là không khả thi.
- Không bị giới hạn thời gian, bộ nhớ hoặc số lần mở rộng nút.

Khi trả về một phép gán đầy đủ, mọi ràng buộc đã được giữ trong quá trình gán và/hoặc xác nhận bằng bộ kiểm tra cuối, nên kết quả là **nghiệm hợp lệ** (*soundness*). Nếu có nghiệm, nhánh tương ứng không bị loại sai và cuối cùng sẽ được thăm, nên thuật toán **tìm được một nghiệm** (*completeness*). Nếu không tìm thấy sau khi duyệt hết, ta có thể kết luận **vô nghiệm** theo mô hình.

Những đảm bảo trên **phụ thuộc cách hiện thực**. Một lỗi hoàn tác miền, thiếu ràng buộc hoặc kiểm tra sai thời điểm có thể khiến chương trình trả nghiệm sai hoặc loại bỏ nhánh chứa nghiệm.

### 9.2. Vì sao trường hợp xấu vẫn khó?

Với $n$ biến, mỗi biến có tối đa $d$ giá trị, số phép gán đầy đủ có thể lên tới:

$$
d^n.
$$

Đây là tăng trưởng **theo hàm mũ** ở trường hợp xấu; nhiều bài toán CSP hữu hạn tổng quát thuộc nhóm bài toán khó về tính toán. Nếu miền các biến có kích thước khác nhau, số tổ hợp trước khi xét ràng buộc là:

$$
\prod_{i=1}^{n}|D_i|.
$$

Với phép gán theo chiều sâu, phần bộ nhớ cho **đường đi gán hiện tại** thường tỷ lệ với số biến $O(n)$. Nếu mỗi tầng **sao chép toàn bộ miền** như chương trình minh họa, chi phí bộ nhớ còn phụ thuộc tổng kích thước các miền đang được giữ qua các tầng; không nên khẳng định toàn bộ chương trình chỉ dùng $O(n)$ bộ nhớ. Trailing/undo và bộ giải chuyên dụng có thể giảm chi phí sao chép nhưng yêu cầu quản lý trạng thái chặt chẽ.

MRV, degree, LCV và forward checking thường cải thiện hiệu quả trên nhiều trường hợp thực tế, nhưng **không làm cho mọi CSP trở thành bài toán dễ**. Có trường hợp overhead của suy luận quá lớn so với số nhánh tiết kiệm được.

### 9.3. Khi nào nên dùng công cụ khác?

| Bối cảnh | Gợi ý tiếp cận | Lưu ý |
| --- | --- | --- |
| CSP nhỏ, cần hiểu thuật toán | Backtracking tự viết. | Dễ kiểm tra từng bước và nguyên nhân quay lui. |
| CSP nhị nguyên, nhiều xung đột | Backtracking + MRV/LCV + FC hoặc MAC. | Cân bằng chi phí lọc miền và lượng nhánh cắt được. |
| Nhiều ràng buộc toàn cục như AllDifferent, tổng tài nguyên | Bộ giải **constraint programming (CP)**. | Có thể khai thác thuật toán lan truyền dành riêng cho ràng buộc toàn cục. |
| Ràng buộc logic Boolean phức tạp | Chuyển thành **SAT** nếu biểu diễn phù hợp. | Chú ý kích thước và ý nghĩa của phép mã hóa. |
| Ràng buộc tuyến tính nguyên, có chi phí cần tối ưu | **MILP/CP-SAT** hoặc bộ giải tối ưu phù hợp. | Việc chọn mô hình và solver phụ thuộc loại biến, điều kiện và quy mô. |
| Bài toán có bất định hoặc thông tin chưa biết | Mô hình quyết định/kế hoạch phù hợp hơn nếu cần. | Không giả định CSP tĩnh biết sẵn tất cả dữ kiện. |

Chọn giải pháp chuyên dụng không làm mất giá trị của backtracking: hiểu phép gán từng phần, suy luận, giới hạn miền và quay lui giúp đọc kết quả từ các bộ giải hiện đại, kiểm tra mô hình và tìm nguyên nhân bài toán vô nghiệm.

## 10. Đánh giá và phân tích sai số khi triển khai

Một bộ giải CSP cần được đánh giá cả **tính đúng** lẫn **hiệu năng**, trên bộ bài toán đại diện cho môi trường sử dụng.

| Chỉ số/kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| **Nghiệm có thỏa toàn bộ ràng buộc không?** | Mọi biến được gán đúng một giá trị hợp lệ? Có vi phạm hard constraint nào không? |
| **Tình trạng bài toán** | Đã tìm thấy nghiệm, chứng minh vô nghiệm, hay mới chỉ hết tài nguyên? |
| **Số nút/nhánh được mở rộng** | Thuật toán thực tế đã thử bao nhiêu phép gán? |
| **Số lần quay lui** | Có thường xuyên phải hủy quyết định sâu trước đó không? |
| **Số giá trị bị lọc** | Forward checking hoặc propagation loại được bao nhiêu giá trị? |
| **Thời gian và bộ nhớ** | Bộ giải có đáp ứng nhu cầu của dữ liệu thực ở phân vị thời gian cao không? |
| **Độ nhạy theo quy mô** | Khi số biến, kích thước miền hoặc mật độ ràng buộc tăng, hiệu quả đổi ra sao? |

Một phương pháp so sánh:

1. Chuẩn bị một tập CSP đã biết nghiệm hoặc có bộ kiểm chứng độc lập.
2. Chạy **backtracking cơ bản** làm baseline.
3. Bật lần lượt **MRV**, **degree**, **LCV**, **forward checking** hoặc **MAC**.
4. Giữ nguyên **bộ bài toán, máy chạy, quy tắc dừng và tiêu chí đo** khi so sánh.
5. Ghi thời gian, số nút, số lần quay lui, tình trạng SAT/UNSAT/UNKNOWN và tính hợp lệ của nghiệm.
6. Xem cả trung bình lẫn các ca khó; báo cáo rõ trường hợp vượt giới hạn và nguyên nhân thất bại.

Không nên đánh giá một bộ giải chỉ bằng việc tìm được nghiệm đầu tiên trên một ví dụ thuận lợi. Trong một số CSP có nhiều nghiệm, heuristic có thể giúp tìm nghiệm nhanh; nhưng ở CSP vô nghiệm hoặc gần vô nghiệm, chi phí chứng minh không tồn tại lời giải có thể cao hơn rất nhiều.

### 10.1. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Mô hình thiếu điều kiện nghiệp vụ | Thuật toán trả lịch sai ngoài đời dù hợp lệ theo CSP đã viết. | Rà soát schema, ràng buộc và ví dụ phản chứng cùng người hiểu bài toán. |
| Không kiểm tra xung đột ngay khi gán | Duyệt nhiều phép gán đầy đủ vô ích. | Kiểm tra ràng buộc với những biến đã gán ngay lập tức. |
| Xóa giá trị khỏi miền nhưng không phục hồi khi quay lui | Loại mất nhánh có thể chứa nghiệm. | Sao chép miền hoặc lưu trail và undo chính xác. |
| Chỉ dùng MRV với kích thước miền gốc | Không phản ánh các ràng buộc sau phép gán hiện tại. | Duy trì miền đã lọc hoặc tính số giá trị còn khả thi. |
| Xem FC là đã bảo đảm nhất quán của mọi biến chưa gán | Bỏ sót mâu thuẫn giữa các biến chưa gán. | Dùng AC/MAC nếu lợi ích lớn hơn chi phí, hoặc tiếp tục backtracking đúng. |
| Xem miền không rỗng là chắc chắn có nghiệm | Những tương tác ràng buộc khác vẫn có thể tạo vô nghiệm. | Nhận thức FC/AC là suy luận cục bộ, không phải chứng minh nghiệm tổng quát. |
| Trả về từ nhánh đệ quy nhưng vẫn sửa assignment | Nghiệm trả ra có thể thay đổi ngoài ý muốn. | Trả bản sao nghiệm hoặc cấu trúc bất biến. |
| Timeout được báo thành UNSAT | Kết luận vô nghiệm sai. | Dùng trạng thái tách biệt SAT, UNSAT và UNKNOWN/TIMEOUT. |
| Nhầm sở thích với điều kiện bắt buộc | CSP có thể bị làm quá chặt và vô nghiệm. | Phân biệt hard constraint và hàm chi phí mềm. |
| Chỉ so thời gian giữa bộ bài khác nhau | Không giải thích được tác dụng heuristic. | Giữ cùng dữ liệu, môi trường và cách đo. |

## 11. Tự thực hành

### Bài 1 — Mô hình hóa CSP

Ba công việc $A,B,C$ cần thực hiện ở một trong các ca $\{1,2,3\}$. $A$ phải làm trước $B$; $B$ và $C$ không thể cùng ca; $C$ không được ở ca 1.

Hãy xác định tập biến, miền, ràng buộc và cho một phép gán hợp lệ. Chú ý: điều kiện “$A$ trước $B$” khác với chỉ “$A\ne B$”.

### Bài 2 — Lần theo backtracking

Với đồ thị bốn vùng $A,B,C,D$ và năm cạnh ở phần 2, cho các màu theo thứ tự **đỏ, xanh dương, xanh lá**. Nếu chọn biến lần lượt $A,B,C,D$, hãy ghi một nghiệm và giải thích tại sao phải bỏ giá trị đỏ ở $B$ sau khi đã gán $A=\text{đỏ}$.

### Bài 3 — MRV và degree

Sau một số phép gán, giả sử có ba biến chưa gán:

| Biến | Miền hiện tại | Số hàng xóm chưa gán |
| --- | --- | ---: |
| $X$ | {1,2} | 4 |
| $Y$ | {2} | 1 |
| $Z$ | {1,2} | 5 |

MRV chọn biến nào? Nếu thêm một lựa chọn hợp lệ vào miền của $Y$ làm cả ba biến đều có hai giá trị, degree chọn biến nào?

### Bài 4 — Forward checking hay arc consistency?

Ba biến $A,B,C$ có miền hai màu đỏ/xanh, ràng buộc $A\ne B$, $A\ne C$, $B\ne C$. Sau khi gán $A=\text{đỏ}$:

a. Miền của $B$ và $C$ là gì sau forward checking?

b. Vì sao forward checking chưa lập tức tạo miền rỗng?

c. Arc consistency trên cạnh $B\ne C$ phát hiện mâu thuẫn như thế nào?

### Bài 5 — Phân biệt thất bại và vô nghiệm

Một hệ thống xếp lịch có 200 môn, chạy backtracking 15 giây nhưng chưa tìm được phương án; sau đó dừng do giới hạn thời gian. Có được ghi kết quả **UNSAT** không? Cần xuất trạng thái gì và để có kết luận UNSAT đáng tin cậy, cần thêm điều kiện nào?

### Bài 6 — Sửa lỗi hoàn tác

Một chương trình forward checking sửa trực tiếp một dictionary **domains** chung. Sau khi nhánh thứ nhất thất bại, nó xóa phép gán hiện tại nhưng **không khôi phục các giá trị đã bị loại** trong domains, rồi thử nhánh thứ hai. Hãy giải thích vì sao thuật toán có thể bỏ sót nghiệm, và nêu hai cách khắc phục.

### Bài 7 — Lựa chọn phương pháp

Một trường cần xếp lịch môn học, phòng, ca, giảng viên và các giới hạn tài nguyên; thêm mục tiêu giảm khoảng chờ cho sinh viên. Hãy chỉ ra nhóm điều kiện nào là **hard constraint**, nhóm nào có thể là **soft constraint**. Vì sao chương trình tìm **một** nghiệm CSP chưa đủ để khẳng định đã tối ưu lịch?

### Gợi ý tự đối chiếu

1. $X=\{A,B,C\}$; $D_A=D_B=\{1,2,3\}$, $D_C=\{2,3\}$; ràng buộc $A<B$ và $B\ne C$. Ví dụ nghiệm $A=1,B=2,C=3$. Có thể biểu diễn điều kiện unary $C\ne1$ thay vì lọc miền từ đầu.
2. Một nghiệm: $A=\text{đỏ},B=\text{xanh dương},C=\text{xanh lá},D=\text{đỏ}$. $B=\text{đỏ}$ vi phạm cạnh $AB$ ngay khi $A$ đã đỏ, nên bỏ toàn bộ nhánh dưới lựa chọn này.
3. MRV chọn **$Y$** do còn một giá trị. Nếu các miền đều còn hai giá trị, degree chọn **$Z$** vì có nhiều hàng xóm chưa gán nhất (5).
4. Sau FC: $D_B=D_C=\{\text{xanh}\}$, cả hai vẫn khác rỗng. Ràng buộc $B\ne C$ không có cặp giá trị hỗ trợ; AC loại xanh khỏi một miền và phát hiện miền rỗng.
5. **Không** được ghi UNSAT khi chỉ hết giờ. Cần ghi **UNKNOWN/TIMEOUT**; để khẳng định UNSAT phải có phương pháp tìm kiếm/suy luận đúng đã **khảo sát hoặc loại hợp lệ toàn bộ** khả năng, hoặc chứng chỉ vô nghiệm được kiểm tra theo cơ chế tương ứng.
6. Giá trị bị xóa do giả định của nhánh cũ có thể vẫn hợp lệ trong nhánh mới; không hoàn tác khiến bộ tìm kiếm loại sai nghiệm. Có thể **sao chép domains theo từng nhánh** hoặc **ghi nhật ký các giá trị bị loại và khôi phục đầy đủ** khi quay lui.
7. Hard constraint: giảng viên không thể ở hai lớp cùng ca, sức chứa phòng, không dùng trùng phòng/ca và thời gian bắt buộc. Soft constraint: giảm khoảng chờ hoặc ưu tiên ca tiện lợi nếu không bắt buộc. Tìm một nghiệm chỉ chứng minh thỏa hard constraint; tối ưu cần xác định hàm chi phí, so sánh các nghiệm hoặc sử dụng solver tối ưu.

## 12. Ghi nhớ

**Backtracking search** giải CSP bằng cách gán biến từng bước, kiểm tra ràng buộc, **loại nhánh chắc chắn sai** và quay lui khi lựa chọn hiện tại không thể dẫn tới nghiệm. **MRV, degree và LCV** giúp thay đổi thứ tự chọn biến/giá trị; **forward checking và arc consistency** có thể suy luận để thu hẹp miền và phát hiện thất bại sớm hơn.

Một lời giải CSP chỉ đáng tin khi **biến, miền và ràng buộc mô tả đúng bài toán thực tế**, thuật toán không xóa sai các khả năng hợp lệ và mọi ràng buộc được kiểm chứng trên nghiệm cuối. Khi tài nguyên tìm kiếm có giới hạn, phải phân biệt **đã tìm được nghiệm**, **đã chứng minh vô nghiệm** và **chưa biết vì quá thời gian**. Đây là nền tảng để mở rộng sang lập kế hoạch và tối ưu hóa có ràng buộc trong các ứng dụng AI.
