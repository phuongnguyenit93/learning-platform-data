# Forward checking, constraint propagation và arc consistency

## Vì sao cần lan truyền ràng buộc trước khi tìm nghiệm?

Trong **AI_MACHINE_LEARNING**, không phải bài toán thực tế nào cũng cần huấn luyện mô hình. Khi cần xếp lịch, phân công nguồn lực, gán cấu hình hoặc lập kế hoạch dưới những quy tắc rõ ràng, ta có thể chuyển vấn đề thành **bài toán thỏa mãn ràng buộc** (*constraint satisfaction problem*, CSP) rồi tìm một phép gán hợp lệ. Đây là một nhánh quan trọng bên cạnh tìm kiếm, suy luận và học máy; kết quả cũng có thể kết hợp với mô hình học máy để ước lượng thời lượng, chi phí hoặc nhu cầu trước khi lập lịch.

Ví dụ, một công ty cần sắp xếp các công việc A, B, C và D vào ba ca, trong đó A phải xong trước B, B trước C, còn C và D không được dùng cùng một ca vì tranh chấp máy móc. **Thử mọi cách gán ca rồi mới kiểm tra** sẽ lãng phí nhiều bước. Nếu biết B bắt buộc nằm sau A, việc loại các ca không thể dùng cho B có thể giúp suy ra ca của C, rồi tiếp tục loại ca của D.

Hai kỹ thuật thường gặp là:

- **Forward checking (FC):** sau khi gán một biến, loại các giá trị không còn phù hợp ở **những biến chưa gán có ràng buộc trực tiếp** với biến đó.
- **Constraint propagation:** liên tục dùng các ràng buộc và miền giá trị hiện tại để suy ra những giá trị không còn khả thi, có thể lan qua nhiều biến.
- **Arc consistency (AC):** một mức nhất quán cục bộ cụ thể cho **ràng buộc nhị phân**; mỗi giá trị của một biến phải có ít nhất một giá trị tương thích trong miền của biến bên kia.

Ba khái niệm liên quan nhưng không đồng nghĩa: **forward checking là một dạng lan truyền giới hạn; arc consistency là một tính chất; AC-3 là thuật toán đạt tính chất ấy bằng cách lan truyền trên các cung**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa CSP bằng biến, miền giá trị và ràng buộc; phân biệt thỏa mãn, tối ưu và tìm kiếm theo trạng thái.
2. Thực hiện thủ công forward checking và AC-3, giải thích giá trị nào bị loại và vì sao.
3. Phân biệt **arc có hướng** trong kiểm tra nhất quán với **quan hệ ràng buộc** giữa hai biến.
4. Kết hợp AC-3 với backtracking theo chiến lược **MAC** (*maintaining arc consistency*) và sử dụng các heuristic chọn biến.
5. Phát hiện miền rỗng, nhận biết giới hạn của arc consistency và lựa chọn cách biểu diễn ràng buộc phức tạp.
6. Cài đặt một solver CSP nhị phân nhỏ, đối chiếu kết quả và tránh các lỗi chia sẻ trạng thái giữa các nhánh.

## 1. Mô hình hóa bài toán thỏa mãn ràng buộc

Một CSP thường được ký hiệu bằng bộ ba:

\[
\mathrm{CSP}=(X,D,C),
\]

trong đó:

- \(X=\{X_1,\ldots,X_n\}\) là tập **biến quyết định**.
- \(D=\{D_1,\ldots,D_n\}\) là các **miền giá trị**; \(D_i\) chứa những giá trị có thể gán cho \(X_i\).
- \(C\) là tập **ràng buộc** quy định tổ hợp giá trị nào được phép.

Một **nghiệm đầy đủ** là phép gán \(X_i=x_i\in D_i\) cho mọi biến, thỏa tất cả ràng buộc. Trong quá trình tìm kiếm, một **phép gán bộ phận** chỉ gán một số biến; các biến còn lại giữ miền giá trị có thể bị thu hẹp.

| Bài toán | Biến | Miền | Ràng buộc |
|---|---|---|---|
| Xếp lịch họp | Mỗi cuộc họp | Các khung giờ khả dụng | Hai cuộc họp dùng cùng phòng không được trùng giờ |
| Phân công nhân viên | Người phụ trách mỗi nhiệm vụ | Các nhân viên có kỹ năng phù hợp | Một người không nhận hai nhiệm vụ cùng thời điểm |
| Sudoku | Giá trị của từng ô | Các chữ số 1–9 | Mỗi hàng, cột, vùng 3×3 có các giá trị khác nhau |
| Xếp công đoạn | Ca bắt đầu của từng công đoạn | Các ca 1, 2, 3, ... | A trước B, máy chung không vận hành đồng thời |

Ràng buộc có thể là **đơn biến** (\(X\neq 3\)), **nhị phân** (\(X<Y\), \(X\neq Y\)) hoặc **nhiều biến** (\(\mathrm{AllDifferent}(X,Y,Z)\), tổng giờ làm \(\le 40\)). Bài này trước hết xét CSP có miền hữu hạn với **ràng buộc nhị phân** để giải thích rõ forward checking và arc consistency.

### 1.1. Biểu diễn quan hệ nhị phân

Một ràng buộc nhị phân giữa \(X_i\) và \(X_j\) có thể viết dưới dạng tập cặp được phép:

\[
C_{ij}\subseteq D_i\times D_j.
\]

Ví dụ \(X<Y\), \(D_X=\{1,2,3\}\), \(D_Y=\{1,2,3\}\) có tập cặp hợp lệ:

\[
C_{XY}=\{(1,2),(1,3),(2,3)\}.
\]

Các **miền** là những giá trị của từng biến; **ràng buộc** xác định sự tương thích giữa các giá trị ở hai biến. Việc một giá trị vẫn nằm trong miền không khẳng định nó đã xuất hiện trong một nghiệm tổng thể.

### 1.2. Đồ thị ràng buộc

Trong CSP nhị phân, mỗi biến là một đỉnh và có một cạnh nối hai biến nếu giữa chúng có ràng buộc. Ví dụ:

```mermaid
flowchart LR
    A["A: ca công đoạn A"] ---|"A < B"| B["B: ca công đoạn B"]
    B ---|"B < C"| C["C: ca công đoạn C"]
    C ---|"C ≠ D"| D["D: ca công đoạn D"]
```

Đây là **đồ thị phụ thuộc giữa các biến**, khác với đồ thị tìm kiếm đường đi trong UCS/A*. Trong CSP, các **nút tìm kiếm** là những phép gán bộ phận và những miền còn lại. Thông tin có thể lan từ A tới B, từ B tới C, rồi từ C tới D mà chưa cần gán toàn bộ biến.

## 2. Forward checking: kiểm tra các biến kề sau một phép gán

### 2.1. Quy tắc lọc miền

Giả sử ta vừa gán \(X_i=a\). Với mỗi biến \(X_j\) **chưa gán** có ràng buộc trực tiếp với \(X_i\), forward checking loại những giá trị \(b\in D_j\) không tương thích với \(a\):

\[
D_j\leftarrow
\{b\in D_j\mid (a,b)\in C_{ij}\}.
\]

Nếu một miền trở thành **rỗng**, phép gán hiện tại **không thể** dẫn tới nghiệm; thuật toán cần quay lui (*backtrack*) ngay. Nếu miền thu hẹp mà chưa rỗng, FC tiếp tục duyệt lựa chọn như thường lệ.

**Ví dụ:** \(A<B\), \(D_A=\{1,2\}\), \(D_B=\{1,2,3\}\). Nếu gán \(A=2\), FC loại 1 và 2 khỏi \(D_B\), còn \(D_B=\{3\}\). Nếu chỉ có \(D_B=\{1,2\}\), FC nhận ra thất bại ngay vì \(D_B=\varnothing\).

### 2.2. Vì sao FC chưa phải lan truyền đầy đủ?

Giả sử có chuỗi \(A<B\), \(B<C\), \(C\neq D\). Nếu vừa gán \(A=1\):

1. FC chỉ xét ràng buộc liên quan trực tiếp tới A, tức \(A<B\).
2. FC có thể thu hẹp \(D_B\) xuống \(\{2\}\).
3. **FC thông thường không tự động dùng** \(B=2\) suy ra \(C=3\), vì B chưa được chọn làm một biến gán trong vòng tìm kiếm.
4. Càng không tự động lan tới D qua \(C\neq D\).

Ngay cả khi một miền chỉ còn một giá trị, việc miền đó trở thành **singleton** chưa có nghĩa FC đã thực hiện mọi hệ quả logic của nó. Muốn lan qua nhiều cạnh, cần một cơ chế **constraint propagation**; AC-3 là một cách cho CSP nhị phân.

### 2.3. Forward checking trong backtracking

Một sơ đồ đơn giản:

```text
BACKTRACK(assignment, domains):
    nếu mọi biến đã gán:
        trả về nghiệm nếu mọi ràng buộc đều thỏa
    chọn một biến X chưa gán
    với mỗi giá trị a trong D[X]:
        nếu X=a không xung đột với các biến đã gán:
            tạo bản sao domains cho nhánh này
            gán X=a
            FORWARD_CHECK(X=a, các miền còn lại)
            nếu không có miền rỗng:
                thử BACKTRACK trên nhánh mới
                nếu tìm được nghiệm: trả nghiệm
    trả về thất bại
```

**Phải phục hồi miền khi quay lui.** Nếu một nhánh gán \(A=2\) xóa giá trị 1 khỏi B rồi thất bại, nhánh khác gán \(A=1\) phải bắt đầu từ miền hợp lệ của nhánh cha; không được kế thừa các xóa bỏ chỉ đúng cho nhánh \(A=2\). Cách đơn giản để minh họa là **sao chép miền** trước mỗi nhánh; các solver lớn thường dùng *trail* (nhật ký thay đổi) để hoàn tác tiết kiệm bộ nhớ.

## 3. Constraint propagation: lan truyền hệ quả giữa nhiều biến

**Constraint propagation** là quá trình dùng thông tin miền hiện tại và ràng buộc để loại bỏ các giá trị **không thể tham gia nghiệm**, lặp lại đến khi không còn thay đổi hoặc phát hiện mâu thuẫn.

Quá trình thường có dạng:

```text
Miền ban đầu
    |
    v
Áp dụng bộ lọc của ràng buộc
    |
    v
Có miền rỗng? -- Có --> Nhánh vô nghiệm
    |
   Không
    |
    v
Miền nào thay đổi?
    |
    v
Đưa các ràng buộc bị ảnh hưởng vào hàng đợi
    |
    v
Tiếp tục đến điểm bất động (fixpoint)
```

Đặc tính cần bảo đảm là **soundness**: chỉ xóa giá trị khi có cơ sở rằng giá trị ấy không thể tham gia bất kỳ nghiệm nào phù hợp với miền và ràng buộc hiện có. Nếu bộ lọc xóa một giá trị vẫn có thể nằm trong nghiệm, solver có thể bỏ sót nghiệm hoặc báo vô nghiệm sai.

Trong CSP miền hữu hạn, nếu bộ lọc chỉ **xóa** giá trị và không tự thêm lại trong cùng một nhánh, quá trình sẽ dừng sau hữu hạn lần xóa. Khi đã ổn định, ta đạt **điểm bất động theo bộ lọc đã chọn**, không có nghĩa đã tìm được nghiệm.

### 3.1. Các mức nhất quán thường gặp

| Mức | Ý tưởng | Phạm vi |
|---|---|---|
| **Node consistency** | Giá trị của từng biến thỏa các ràng buộc đơn biến | Một biến |
| **Arc consistency (AC)** | Mỗi giá trị ở đầu một cung có ít nhất một giá trị hỗ trợ ở đầu kia | Từng ràng buộc nhị phân, theo hướng |
| **Generalized arc consistency (GAC)** | Mỗi giá trị có thể mở rộng thành một bộ giá trị thỏa **toàn bộ ràng buộc nhiều biến** đang xét | Ràng buộc n-ary |
| **Path consistency** | Xét khả năng mở rộng cặp giá trị qua biến thứ ba | Cặp và bộ ba biến |

Mức nhất quán mạnh hơn thường loại được nhiều giá trị hơn nhưng tốn chi phí truyền và kiểm tra lớn hơn. Những mức này là **thuộc tính cục bộ**; trong CSP tổng quát, chúng không tự đảm bảo tồn tại nghiệm đầy đủ.

## 4. Arc consistency: giá trị phải có “hỗ trợ”

### 4.1. Định nghĩa cung có hướng

Xét một ràng buộc nhị phân \(C_{ij}\) giữa \(X_i\) và \(X_j\). **Cung có hướng** \((X_i,X_j)\) được gọi là **arc-consistent** nếu:

\[
\forall a\in D_i,\ \exists b\in D_j:
(a,b)\in C_{ij}.
\]

Giá trị \(b\) này gọi là **support** (giá trị hỗ trợ) của \(a\) tại biến \(X_j\). Nếu \(a\) **không có bất kỳ hỗ trợ** nào ở \(D_j\), ta có thể xóa \(a\) khỏi \(D_i\).

Điều kiện xét theo **hướng** rất quan trọng. Với \(X<Y\):

- Kiểm tra cung \((X,Y)\): xóa các giá trị của **X** không có một giá trị **Y** lớn hơn.
- Kiểm tra cung \((Y,X)\): xóa các giá trị của **Y** không có một giá trị **X** nhỏ hơn.

Hai cung của cùng một quan hệ có thể loại các giá trị **khác nhau**.

### 4.2. Ví dụ kiểm tra hai hướng

Cho \(D_X=D_Y=\{1,2,3\}\) và \(X<Y\).

| Cung đang kiểm tra | Giá trị không có support | Miền sau khi xử lý |
|---|---|---|
| \((X,Y)\) | \(X=3\) (không có Y lớn hơn 3) | \(D_X=\{1,2\}\) |
| \((Y,X)\) | \(Y=1\) (không có X nhỏ hơn 1) | \(D_Y=\{2,3\}\) |

Sau hai bước này, cung \((X,Y)\) vẫn có hỗ trợ cho mọi giá trị của X; cung \((Y,X)\) cũng vậy. Ta không buộc phải chọn ngay X=1 hoặc Y=3: arc consistency chỉ thu hẹp miền.

### 4.3. Hàm REVISE

Toán tử cơ bản của AC-3 là:

```text
REVISE(Xi, Xj):
    removed = false
    cho mỗi a trong D[Xi]:
        nếu không tồn tại b trong D[Xj] sao cho Cij(a, b) đúng:
            xóa a khỏi D[Xi]
            removed = true
    trả removed
```

**REVISE chỉ sửa miền của biến thứ nhất** \(X_i\). Hàm không tự sửa \(X_j\), vì kiểm tra chiều ngược lại thuộc cung \((X_j,X_i)\). Khi \(D_i\) thay đổi, các cung từ những biến khác **trỏ vào** \(X_i\) có thể mất hỗ trợ và cần kiểm tra lại.

## 5. AC-3: dùng hàng đợi cung để lan truyền

Thuật toán **AC-3** (*Arc Consistency Algorithm 3*) lần lượt xử lý các cung có thể cần kiểm tra. Với các ràng buộc nhị phân, có thể biểu diễn:

```text
AC3(domains, queue = tất cả cung có hướng):
    trong khi queue không rỗng:
        lấy (Xi, Xj) khỏi queue
        nếu REVISE(Xi, Xj) đã xóa giá trị khỏi D[Xi]:
            nếu D[Xi] rỗng:
                trả false  # mâu thuẫn
            với mỗi Xk kề Xi và Xk != Xj:
                đưa (Xk, Xi) vào queue
    trả true  # các cung đã nhất quán theo những miền hiện tại
```

Lý do thêm \((X_k,X_i)\): trước đó một giá trị của \(X_k\) có thể được hỗ trợ bởi giá trị vừa bị xóa khỏi \(D_i\); bây giờ cần xác nhận nó vẫn có một hỗ trợ khác.

AC-3 có thể chạy:

- **Trước backtracking:** loại bớt giá trị bất khả thi ngay từ miền ban đầu.
- **Sau mỗi quyết định gán:** thiết lập biến vừa gán thành singleton và lan lại trên các cung bị ảnh hưởng. Chiến lược kết hợp với backtracking này thường gọi là **MAC — Maintaining Arc Consistency**.

Nếu một miền rỗng, ta đã chứng minh **không có nghiệm cho nhánh hiện tại**. Nếu không có miền rỗng, điều đó chỉ chứng minh đạt mức nhất quán cục bộ, **chưa chứng minh toàn bộ bài toán có nghiệm**.

### 5.1. Độ phức tạp và cái giá của việc lan truyền

Gọi \(n\) là số biến, \(d\) là kích thước miền lớn nhất và \(e\) là số **quan hệ ràng buộc nhị phân**. Trong bản AC-3 cơ bản, nếu kiểm tra tính hợp lệ của một cặp giá trị mất \(O(1)\), một lần REVISE tốn tối đa \(O(d^2)\). Vì các miền có thể giảm nhiều lần, cận trên thường dùng cho AC-3 cơ bản là **\(O(ed^3)\)**; các biến thể cải tiến có thể giảm chi phí bằng cách duy trì thông tin hỗ trợ.

Forward checking sau một phép gán thường chỉ kiểm tra các miền **kề trực tiếp**: nếu biến vừa gán có bậc \(k\), chi phí lọc gần \(O(kd)\) khi phép kiểm tra một cặp tốn \(O(1)\). MAC có thể tốn nhiều phép kiểm tra hơn ở **mỗi nút tìm kiếm**, nhưng đôi khi tiết kiệm rất nhiều lần quay lui.

Tìm nghiệm CSP vẫn có độ phức tạp tăng theo hàm mũ trong tình huống xấu. Propagation **giảm không gian tìm kiếm hiệu quả**, chứ không biến mọi CSP tổng quát thành bài toán giải được trong thời gian đa thức.

## 6. Ví dụ xuyên suốt: bốn công đoạn và ba ca

Giả sử có bốn công đoạn \(A,B,C,D\); các số 1, 2, 3 là chỉ số ca. Đặt các ràng buộc:

\[
A<B,\qquad B<C,\qquad C\ne D.
\]

Định nghĩa miền ban đầu:

| Biến | Miền ban đầu | Ý nghĩa |
|---|---|---|
| A | \(\{1,2\}\) | Công đoạn A có thể bắt đầu ca 1 hoặc 2 |
| B | \(\{1,2\}\) | Công đoạn B có thể bắt đầu ca 1 hoặc 2 |
| C | \(\{1,2,3\}\) | Công đoạn C có thể bắt đầu ở ba ca |
| D | \(\{1,2,3\}\) | Công đoạn D có thể bắt đầu ở ba ca |

Để tránh nhập nhằng nghiệp vụ, **ví dụ này xem mỗi công đoạn chiếm đúng một ca**; \(A<B\) nghĩa là ca của A có chỉ số nhỏ hơn ca của B. Chưa có thêm ràng buộc giữa A/D hay B/D. Đây là mô hình học tập, không phải kế hoạch sản xuất hoàn chỉnh.

### 6.1. Forward checking sau khi gán A = 1

Giả sử backtracking chọn \(A=1\). FC chỉ xử lý \(A<B\), nên:

\[
D_A=\{1\},\quad
D_B=\{2\},\quad
D_C=\{1,2,3\},\quad
D_D=\{1,2,3\}.
\]

FC biết B chỉ còn giá trị 2 nhưng **chưa lan** từ B sang C hay từ C sang D. Khi tiếp tục quyết định gán B=2, FC sẽ lọc C thành \(\{3\}\); sau đó gán C=3 mới lọc D thành \(\{1,2\}\).

Nếu thử \(A=2\), FC kiểm tra \(A<B\) với \(D_B=\{1,2\}\); không giá trị nào của B lớn hơn 2. **Miền B rỗng**, nhánh \(A=2\) bị loại ngay.

### 6.2. AC-3 làm được gì trước cả khi gán?

Chạy AC-3 từ **miền ban đầu** sẽ tự suy ra:

| Bước lan truyền | Giải thích | Kết quả |
|---|---|---|
| \((A,B)\) theo \(A<B\) | A=2 không có B lớn hơn 2 | \(D_A=\{1\}\) |
| \((B,A)\) theo \(A<B\) | B=1 không có A nhỏ hơn 1 | \(D_B=\{2\}\) |
| \((C,B)\) theo \(B<C\) | C=1,2 không có B nhỏ hơn | \(D_C=\{3\}\) |
| \((D,C)\) theo \(C\neq D\) | D=3 không có C khác 3 | \(D_D=\{1,2\}\) |

Các cung còn lại vẫn cần được xác nhận, nhưng không tạo thêm thay đổi. Tập miền ở điểm bất động:

\[
\boxed{
D_A=\{1\},\;
D_B=\{2\},\;
D_C=\{3\},\;
D_D=\{1,2\}.
}
\]

Hai nghiệm đầy đủ là:

\[
(A,B,C,D)=(1,2,3,1)
\quad\text{hoặc}\quad
(1,2,3,2).
\]

Ở ví dụ này, AC-3 tìm được gần như toàn bộ kết quả **không cần thử một nhánh gán rồi quay lui**. Nhưng điều đó không có nghĩa AC-3 luôn giải được CSP tổng quát.

### 6.3. Đối chiếu FC và AC-3

| Tiêu chí | Forward checking sau A=1 | AC-3 từ miền ban đầu |
|---|---|---|
| Giảm miền A | A đã được gán thành \(\{1\}\) | Tự loại A=2 qua ràng buộc |
| Giảm miền B | \(\{2\}\) | \(\{2\}\) |
| Giảm miền C | Vẫn \(\{1,2,3\}\) | \(\{3\}\) |
| Giảm miền D | Vẫn \(\{1,2,3\}\) | \(\{1,2\}\) |
| Phạm vi suy luận | Hàng xóm trực tiếp của biến vừa gán | Nhiều cạnh tới điểm bất động |

Lưu ý: so sánh trên dùng **hai thời điểm kích hoạt khác nhau** để thể hiện khả năng của từng kỹ thuật. Nếu AC-3 được gọi **sau** khi gán A=1, nó cũng suy ra miền cuối như trên. Nếu FC tiếp tục gán B rồi C, nó cũng có thể đạt cùng miền cuối, nhưng qua **nhiều quyết định**.

## 7. Cài đặt Python: forward checking, AC-3 và MAC

Đoạn mã dưới đây dùng **thư viện chuẩn Python**, gồm:

1. Khai báo miền và ràng buộc nhị phân.
2. Hàm `allowed` kiểm tra tương thích, kể cả khi duyệt cung ngược chiều khai báo.
3. Hàm `forward_check` chỉ lọc hàng xóm trực tiếp của một biến vừa gán.
4. Hàm `revise` và `ac3` lan truyền đến điểm bất động.
5. Backtracking với lựa chọn **FC** hoặc **MAC**, sao chép miền cho từng nhánh để có thể quay lui an toàn.

```python
from collections import deque

VARIABLES = ("A", "B", "C", "D")
INITIAL_DOMAINS = {
    "A": [1, 2],
    "B": [1, 2],
    "C": [1, 2, 3],
    "D": [1, 2, 3],
}

# Mỗi quan hệ được định nghĩa theo đúng thứ tự cặp khóa.
CONSTRAINTS = {
    ("A", "B"): lambda a, b: a < b,
    ("B", "C"): lambda b, c: b < c,
    ("C", "D"): lambda c, d: c != d,
}

NEIGHBORS = {variable: set() for variable in VARIABLES}
for x, y in CONSTRAINTS:
    NEIGHBORS[x].add(y)
    NEIGHBORS[y].add(x)


def copy_domains(domains):
    return {x: list(values) for x, values in domains.items()}


def allowed(x, vx, y, vy):
    """Kiểm tra ràng buộc giữa x=vx và y=vy, đúng cả hai chiều."""
    if (x, y) in CONSTRAINTS:
        return CONSTRAINTS[(x, y)](vx, vy)
    if (y, x) in CONSTRAINTS:
        return CONSTRAINTS[(y, x)](vy, vx)
    return True  # Hai biến không có ràng buộc nhị phân chung


def forward_check(domains, assigned, newly_assigned):
    """Lọc hàng xóm chưa gán của newly_assigned; sửa domains tại chỗ."""
    value = domains[newly_assigned][0]  # biến vừa gán có miền singleton
    for neighbor in NEIGHBORS[newly_assigned]:
        if neighbor in assigned:
            # Kiểm tra nhất quán với những biến đã gán.
            if not allowed(
                newly_assigned, value, neighbor, domains[neighbor][0]
            ):
                return False
            continue

        domains[neighbor] = [
            v for v in domains[neighbor]
            if allowed(newly_assigned, value, neighbor, v)
        ]
        if not domains[neighbor]:
            return False
    return True


def revise(domains, x, y):
    """Loại khỏi D[x] các giá trị không có support trong D[y]."""
    supported = [
        vx for vx in domains[x]
        if any(allowed(x, vx, y, vy) for vy in domains[y])
    ]
    changed = len(supported) != len(domains[x])
    if changed:
        domains[x] = supported
    return changed


def ac3(domains, arcs=None):
    """Đạt arc consistency, hoặc False khi phát hiện miền rỗng."""
    if arcs is None:
        queue = deque(
            (x, y) for x in VARIABLES for y in NEIGHBORS[x]
        )
    else:
        queue = deque(arcs)

    while queue:
        x, y = queue.popleft()
        if revise(domains, x, y):
            if not domains[x]:
                return False
            # Miền D[x] nhỏ đi, nên các cung trỏ vào x có thể mất support.
            for z in NEIGHBORS[x]:
                if z != y:
                    queue.append((z, x))
    return True


def is_solution(assignment):
    """Kiểm tra toàn bộ các ràng buộc trên một phép gán đầy đủ."""
    return all(
        allowed(x, assignment[x], y, assignment[y])
        for x, y in CONSTRAINTS
    )


def solve(initial_domains, mode="mac"):
    """Trả về một nghiệm; mode: 'fc' hoặc 'mac'."""
    if mode not in ("fc", "mac"):
        raise ValueError("mode phải là 'fc' hoặc 'mac'")

    domains = copy_domains(initial_domains)
    if any(not domains[v] for v in VARIABLES):
        return None
    if mode == "mac" and not ac3(domains):  # AC-3 ban đầu
        return None

    def backtrack(current, assigned):
        if len(assigned) == len(VARIABLES):
            candidate = {x: current[x][0] for x in VARIABLES}
            return candidate if is_solution(candidate) else None

        # MRV: chọn miền nhỏ nhất; phá hòa bằng bậc và tên biến.
        variable = min(
            (x for x in VARIABLES if x not in assigned),
            key=lambda x: (len(current[x]), -len(NEIGHBORS[x]), x),
        )

        for value in current[variable]:
            branch = copy_domains(current)
            branch[variable] = [value]
            new_assigned = assigned | {variable}

            # Không được tạo xung đột với các biến đã gán.
            if any(
                not allowed(variable, value, x, branch[x][0])
                for x in NEIGHBORS[variable] if x in assigned
            ):
                continue

            if mode == "fc":
                ok = forward_check(branch, new_assigned, variable)
            else:
                # MAC: chỉ các cung chịu tác động bởi miền biến mới gán
                # cần vào hàng đợi; AC-3 sẽ tự lan tiếp nếu miền thay đổi.
                ok = ac3(
                    branch,
                    [(x, variable) for x in NEIGHBORS[variable]],
                )

            if ok:
                answer = backtrack(branch, new_assigned)
                if answer is not None:
                    return answer
        return None

    return backtrack(domains, set())


# Minh họa phạm vi lọc sau A=1.
fc_domains = copy_domains(INITIAL_DOMAINS)
fc_domains["A"] = [1]
assert forward_check(fc_domains, {"A"}, "A")
assert fc_domains == {
    "A": [1], "B": [2], "C": [1, 2, 3], "D": [1, 2, 3]
}

ac_domains = copy_domains(INITIAL_DOMAINS)
assert ac3(ac_domains)
assert ac_domains == {
    "A": [1], "B": [2], "C": [3], "D": [1, 2]
}

fc_solution = solve(INITIAL_DOMAINS, mode="fc")
mac_solution = solve(INITIAL_DOMAINS, mode="mac")
assert fc_solution is not None and is_solution(fc_solution)
assert mac_solution is not None and is_solution(mac_solution)
assert (fc_solution["A"], fc_solution["B"], fc_solution["C"]) == (1, 2, 3)
assert (mac_solution["A"], mac_solution["B"], mac_solution["C"]) == (1, 2, 3)

print("FC:", fc_solution)
print("MAC:", mac_solution)
```

Các nghiệm in ra có thể chọn \(D=1\) hoặc \(D=2\) tùy thứ tự duyệt; cả hai đều hợp lệ. Code dành cho **CSP nhị phân hữu hạn**, một quan hệ cho mỗi cặp biến và chi phí kiểm tra quan hệ nhỏ. Với ràng buộc nhiều biến, thay đổi theo thời gian hoặc tối ưu chi phí, cần mở rộng mô hình và thuật toán.

### 7.1. Những lựa chọn triển khai cần hiểu

- **Hai hướng của một ràng buộc:** `allowed(x, vx, y, vy)` đảo thứ tự đối số nếu quan hệ được khai báo dưới khóa `(y, x)`. Với điều kiện \(A<B\), kiểm tra chiều \((B,A)\) phải sử dụng \(a<b\) đúng thứ tự, không thành \(b<a\) một cách vô ý.
- **Không phá hủy miền của nhánh cha:** `copy_domains` tạo danh sách mới cho từng biến; giá trị xóa trong một nhánh không rò sang nhánh khác.
- **Không ngầm coi singleton là một phép gán đã được chọn:** `assigned` lưu các biến đã được quyết định trong cây tìm kiếm. FC không tự lan từ các singleton mới hình thành, còn AC-3 thì có.
- **Hàng đợi MAC đúng hướng:** khi \(D_X\) bị thu hẹp bởi một phép gán, các cung cần xét trước là \((Y,X)\) đối với từng hàng xóm Y. Nếu miền Y bị giảm, AC-3 sẽ tiếp tục đưa các cung \((Z,Y)\) liên quan vào hàng đợi.
- **MRV** (*minimum remaining values*) giúp chọn biến ít giá trị nhất còn lại. Khi hòa, quy tắc bậc ưu tiên biến có nhiều hàng xóm hơn; đây là **heuristic chọn biến**, khác với thuật toán lọc miền.
- **AC-3 thay đổi miền tại chỗ:** nếu cần dùng lại dữ liệu ban đầu, phải tạo bản sao trước khi gọi.

Nếu bổ sung nhiều ràng buộc cho **cùng một cặp biến**, hàm `allowed` phải kiểm tra **tất cả** điều kiện tương ứng, thay vì chỉ giữ một quan hệ trong dictionary và làm mất điều kiện khác.

## 8. Arc consistency không phải lời giải tổng thể

### 8.1. Phản ví dụ: tam giác hai màu

Cho ba biến \(X,Y,Z\), cùng miền \(\{\text{đỏ},\text{xanh}\}\), với ba ràng buộc:

\[
X\neq Y,\qquad Y\neq Z,\qquad Z\neq X.
\]

**Mọi cung đều arc-consistent**: với một màu ở X luôn có màu kia làm support ở Y và Z. Tương tự cho mọi biến. AC-3 không loại giá trị nào.

Nhưng **bài toán không có nghiệm**: nếu X đỏ thì Y và Z đều phải xanh, trái với \(Y\neq Z\); X xanh cũng mâu thuẫn tương tự. Đây là bài toán tô màu một chu trình lẻ bằng hai màu.

Vì vậy, **AC-3 trả True không phải bằng chứng CSP có nghiệm**. Nó chỉ cho biết không phát hiện mâu thuẫn bằng mức nhất quán này. Backtracking vẫn có thể phải thử các phép gán.

### 8.2. Ràng buộc toàn cục có thể mạnh hơn tách thành cặp

Xét:

\[
D_X=D_Y=\{1,2\},\quad D_Z=\{1,2,3\},
\quad \operatorname{AllDifferent}(X,Y,Z).
\]

Nếu tách thành \(X\neq Y\), \(X\neq Z\), \(Y\neq Z\), mọi cung nhị phân có support; **AC-3 theo các cặp không buộc Z=3**.

Tuy nhiên, với ràng buộc **AllDifferent toàn cục**, X và Y phải chiếm **hai giá trị 1 và 2** theo một thứ tự nào đó, nên \(Z\) bắt buộc bằng 3. Một bộ lọc **GAC cho AllDifferent** có thể suy ra điều này. Đây là ví dụ của việc ràng buộc toàn cục biểu diễn thông tin mạnh hơn so với chỉ kiểm tra arc consistency của các bất đẳng thức cặp.

Một cách nhìn hữu ích là **điều kiện Hall**: nếu một tập \(k\) biến trong AllDifferent chỉ có đúng \(k\) giá trị khả dụng trong hợp miền, những giá trị này phải dành riêng cho nhóm đó; không thể dùng cho các biến còn lại trong cùng ràng buộc.

### 8.3. Lan truyền mạnh hơn không đồng nghĩa luôn nhanh hơn

FC thường có chi phí nhỏ hơn mỗi lần gán nhưng có thể phải quay lui rất nhiều. MAC kiểm tra nhiều hơn và có thể tìm ra mâu thuẫn sớm. GAC trên các ràng buộc toàn cục còn có thể loại được nhiều giá trị hơn, nhưng thuật toán kiểm tra phức tạp và tốn bộ nhớ.

Khi lựa chọn, nên đo:

- **Số nút tìm kiếm:** bao nhiêu phép gán thử hoặc số lần quay lui?
- **Số lần xóa giá trị:** bộ lọc loại được bao nhiêu trường hợp không thể tham gia nghiệm?
- **Thời gian và bộ nhớ:** propagation có tốn hơn phần tìm kiếm tiết kiệm được không?
- **Khả năng phát hiện vô nghiệm:** có phát hiện sớm những trường hợp khó mà không cần thử tất cả tổ hợp không?
- **Tính đúng đắn:** các bộ lọc không loại nhầm giá trị hợp lệ và nghiệm cuối thỏa tất cả ràng buộc.

## 9. Kết hợp propagation với các heuristic tìm kiếm

Propagation và chiến lược chọn biến bổ sung cho nhau:

| Kỹ thuật | Câu hỏi được giải quyết | Vai trò |
|---|---|---|
| **MRV** | Nên gán biến nào tiếp theo? | Ưu tiên biến có ít giá trị khả dụng nhất, phát hiện nhánh khó sớm |
| **Degree heuristic** | Nếu MRV hòa, nên ưu tiên biến nào? | Biến ảnh hưởng nhiều biến chưa gán khác |
| **LCV** (*least constraining value*) | Nên thử giá trị nào trước? | Ưu tiên giá trị loại ít lựa chọn của các biến khác |
| **Forward checking** | Gán này làm hàng xóm còn giá trị hợp lệ không? | Lan truyền một bước từ quyết định mới |
| **AC-3 / MAC** | Các giá trị hiện tại còn có support trên mọi cung liên quan không? | Lan truyền đến điểm bất động trong mỗi nhánh |
| **Backtracking** | Nếu còn nhiều khả năng, tìm nghiệm bằng cách nào? | Thử lựa chọn, quay lui khi mâu thuẫn |

Các heuristic MRV/LCV **thay đổi thứ tự tìm kiếm**, không được loại giá trị chỉ vì một giá trị ít hấp dẫn. FC/AC-3 là các **bộ lọc dựa trên logic ràng buộc**. Khi kết hợp đúng, solver có thể giảm số nhánh phải duyệt mà vẫn không bỏ sót nghiệm.

### 9.1. Giữa “thỏa mãn” và “tối ưu”

CSP cơ bản hỏi: **có phép gán thỏa mọi ràng buộc không?** Ví dụ, nhân viên nào làm ca nào để không trùng lịch?

Nếu yêu cầu **chi phí thấp nhất** trong số các lịch hợp lệ, bài toán trở thành **constraint optimization problem (COP)**. Có thể cần branch-and-bound, CP-SAT, mixed-integer programming hoặc giải pháp khác để tối ưu hàm mục tiêu. Forward checking và arc consistency vẫn hữu ích để loại phương án vô lý, nhưng **một phép gán thỏa mãn đầu tiên chưa bảo đảm tối ưu chi phí**.

### 9.2. Bài toán lập kế hoạch và biến trạng thái

Trong **planning**, một chuỗi hành động làm thay đổi thế giới theo thời gian. Khi chuyển một bài toán lập kế hoạch thành CSP theo từng mốc thời gian, ta có thể tạo biến biểu diễn:

- Trạng thái hệ thống tại các bước \(t=0,1,\ldots,T\).
- Hành động được chọn ở bước t.
- Điều kiện trước (*preconditions*) và hiệu ứng (*effects*) nối trạng thái t sang t+1.
- Nhu cầu nguồn lực, thứ tự, công việc không thể chạy đồng thời.

Lan truyền ràng buộc có thể loại các tổ hợp không hợp lệ **trước khi** tạo toàn bộ kế hoạch. Tuy nhiên, cần đảm bảo biểu diễn đúng quá trình chuyển trạng thái và ràng buộc thời gian; không thể chỉ gán ca độc lập mà bỏ điều kiện trạng thái chuyển tiếp.

## 10. Sai lầm phổ biến và checklist thực hành

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Xem FC, propagation và AC-3 là một thuật toán | Không hiểu mức suy luận và trường hợp nào được lọc | Phân biệt FC một bước, AC thuộc tính, AC-3 thuật toán |
| Quên cung ngược chiều | Giá trị không có support ở chiều kia vẫn tồn tại | Khởi tạo cả \((X_i,X_j)\) và \((X_j,X_i)\) cho ràng buộc nhị phân |
| Sau khi giảm \(D_i\), không thêm các cung \((X_k,X_i)\) | Bỏ sót hiệu ứng dây chuyền | Duy trì hàng đợi cung bị ảnh hưởng |
| Tạo miền rỗng mà vẫn tìm tiếp | Tốn thời gian hoặc trả nghiệm sai | Dừng và backtrack ngay |
| Sửa miền dùng chung cho nhiều nhánh | Xóa giá trị hợp lệ ở nhánh khác | Sao chép miền hoặc dùng trail phục hồi chính xác |
| Tưởng AC-3 trả True nghĩa là có nghiệm | Báo thành công nhầm với CSP vô nghiệm nhưng arc-consistent | Kiểm tra nghiệm đầy đủ và giữ bước backtracking |
| Chia AllDifferent thành các cặp rồi mặc định có cùng lực lọc | Bỏ lỡ suy luận mạnh từ ràng buộc toàn cục | Dùng bộ lọc GAC phù hợp nếu cần |
| Dùng MRV/LCV để loại bỏ hẳn lựa chọn | Bỏ sót nghiệm | Heuristic chỉ sắp thứ tự, bộ lọc phải dựa trên ràng buộc |
| Dùng ràng buộc “trước” mà không định nghĩa thời lượng | Lịch có thể chồng lấp dù chỉ số ca khác | Mô hình hóa ca, thời lượng, thời điểm và nguồn lực rõ ràng |

Checklist ngắn trước khi triển khai:

1. Các **biến, miền và ràng buộc** đã nêu hết chưa? Có điều kiện nào giữa hơn hai biến cần xử lý riêng không?
2. Mỗi quan hệ nhị phân có được kiểm tra đúng ở **cả hai chiều cung** không?
3. Sau khi một miền thay đổi, các cung bị ảnh hưởng có được đưa lại vào hàng đợi không?
4. Khi miền rỗng, solver có báo thất bại ở đúng nhánh không?
5. Backtracking có **khôi phục miền của nhánh cha** trước khi thử giá trị khác không?
6. Nghiệm trả về có được kiểm tra lại bằng **tất cả ràng buộc gốc** không?
7. Việc đánh giá hiệu năng có kiểm soát cùng biến, cùng miền, cùng ràng buộc và cùng chính sách chọn biến không?

## 11. Luyện tập và tự đối chiếu

**Bài 1 — Forward checking.** Cho \(X<Y\), \(D_X=\{1,2,3\}\), \(D_Y=\{1,2,3,4\}\). Sau khi gán \(X=3\), hãy tính miền của Y. Nếu miền ban đầu của Y chỉ là \(\{1,2\}\) thì kết luận gì?

**Bài 2 — Kiểm tra hai cung.** Với \(X<Y\), \(D_X=D_Y=\{1,2,3\}\), hãy thực hiện REVISE cho cung \((X,Y)\) và \((Y,X)\). Giá trị nào bị xóa ở mỗi chiều?

**Bài 3 — Lan truyền theo chuỗi.** Cho \(A<B\), \(B<C\), \(C\neq D\) với miền như mục 6. Sau khi gán A=1, hãy viết miền còn lại khi dùng FC, rồi khi dùng AC-3 đến điểm bất động.

**Bài 4 — Phát hiện vô nghiệm.** Ba biến X, Y, Z chỉ có màu đỏ và xanh; các biến kề nhau tạo thành tam giác và phải khác màu. Vì sao AC-3 có thể giữ nguyên mọi miền dù không tồn tại nghiệm?

**Bài 5 — GAC và AllDifferent.** Cho \(D_X=D_Y=\{1,2\}\), \(D_Z=\{1,2,3\}\) và \(\mathrm{AllDifferent}(X,Y,Z)\). Hãy suy ra miền cuối của Z sau khi xét ràng buộc toàn cục. Có thể thu được kết quả này chỉ bằng arc consistency của các cặp \(\neq\) không?

**Bài 6 — Tổ chức solver.** Một nhánh thử \(X=1\) khiến \(D_Y\) từ \(\{1,2,3\}\) thành \(\{2,3\}\), rồi nhánh thất bại. Nếu tiếp theo thử \(X=2\), miền Y phải được phục hồi thế nào? Vì sao?

**Bài 7 — Chọn kỹ thuật.** Có hai solver cùng dùng backtracking và MRV: solver F chạy FC, solver M chạy MAC. F kiểm tra nhanh hơn mỗi nút nhưng quay lui nhiều hơn; M tốn lan truyền hơn nhưng phát hiện mâu thuẫn sớm. Chỉ số nào cần đo để lựa chọn trên tập bài toán thực tế?

**Bài 8 — Xếp lịch thực tế.** Ba việc P, Q, R có thời lượng 1, 2, 1 ca; P phải kết thúc trước Q, Q và R dùng cùng một máy, và mỗi việc chỉ được bắt đầu trong ca 1–4. Hãy đề xuất các biến bắt đầu, miền và ràng buộc bảo đảm **không chồng lấp**. Vì sao chỉ ghi \(P<Q\) và \(Q\neq R\) là chưa đủ?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Với X=3, Y phải lớn hơn 3 nên \(D_Y=\{4\}\). Nếu ban đầu Y chỉ có \(\{1,2\}\), miền rỗng và phải backtrack.
2. Cung \((X,Y)\) xóa X=3, còn \(D_X=\{1,2\}\). Cung \((Y,X)\) xóa Y=1, còn \(D_Y=\{2,3\}\).
3. FC sau A=1: \(A=\{1\},B=\{2\},C=\{1,2,3\},D=\{1,2,3\}\). AC-3 lan theo B<C và C≠D: \(A=\{1\},B=\{2\},C=\{3\},D=\{1,2\}\).
4. Mỗi giá trị ở từng cung luôn có màu đối diện làm support, nên mọi cung đều arc-consistent. Tuy nhiên, chu trình lẻ ba cạnh không tô được bằng hai màu; AC-3 không đạt nhất quán toàn cục.
5. Hai biến X và Y phải chiếm hai giá trị 1 và 2, nên \(D_Z=\{3\}\). Chỉ dùng arc consistency của ba ràng buộc nhị phân không loại được 1 hoặc 2 của Z trong ví dụ này.
6. Phải phục hồi \(D_Y=\{1,2,3\}\) theo **miền ở nhánh cha**, rồi mới áp dụng ràng buộc mới cho X=2. Nếu giữ miền đã lọc từ nhánh X=1, có thể loại nhầm một nghiệm hợp lệ của nhánh X=2.
7. Đo tổng thời gian tới nghiệm (hoặc tới khi chứng minh vô nghiệm), số nút tìm kiếm, số lần quay lui, số phép kiểm tra ràng buộc, mức xóa giá trị và bộ nhớ. So sánh trên cùng tập đầu vào, có cả trường hợp dễ và khó; không chọn chỉ theo thời gian mỗi nút.
8. Đặt biến \(S_P,S_Q,S_R\) là **ca bắt đầu**, với miền sao cho việc vẫn kết thúc trong khung lập lịch. Nếu có bốn ca 1–4, \(D_{S_P}=D_{S_R}=\{1,2,3,4\}\), \(D_{S_Q}=\{1,2,3\}\) (Q dài hai ca). P trước Q: \(S_P+1\le S_Q\). Q và R không chồng lấp: \(S_Q+2\le S_R\) **hoặc** \(S_R+1\le S_Q\). Chỉ dùng \(S_P<S_Q\) và \(S_Q\neq S_R\) không diễn tả đủ thời lượng và có thể cho phép hai việc dùng cùng máy trong một ca.

</details>

## 12. Tổng kết

**Forward checking** phát hiện sớm xung đột bằng cách lọc các miền kề trực tiếp với biến vừa gán. **Constraint propagation** mở rộng suy luận tới nhiều ràng buộc và có thể lặp đến điểm bất động. **Arc consistency** yêu cầu mỗi giá trị ở đầu cung có ít nhất một giá trị hỗ trợ ở đầu kia; **AC-3** đạt điều kiện đó bằng cách xử lý lại các cung khi miền thay đổi. Kết hợp AC-3 với backtracking tạo thành **MAC**.

Lựa chọn kỹ thuật phải gắn với đặc điểm bài toán: miền lớn hay nhỏ, ràng buộc thưa hay dày, có ràng buộc toàn cục hay không và chi phí cho mỗi lần lan truyền. Đối với công việc AI rộng hơn, việc mô hình hóa chính xác biến, miền, điều kiện và mục tiêu chính là nền tảng để dùng tìm kiếm, suy luận, mô hình học máy hoặc bộ giải tối ưu một cách đáng tin cậy.
