# Mô hình hóa constraint satisfaction problem bằng biến, miền và ràng buộc

Một tổ chức muốn xếp lịch lớp học, phân công giảng viên, gán tài nguyên cho công việc hoặc cấu hình một hệ thống theo những quy tắc bắt buộc. Những tình huống này thường không thiếu dữ liệu để dự đoán; điều khó nằm ở việc tìm một **phương án đồng thời thỏa tất cả điều kiện**. Đó là hướng tiếp cận của **bài toán thỏa mãn ràng buộc** (*Constraint Satisfaction Problem*, viết tắt **CSP**).

Trong module **AI_MACHINE_LEARNING**, việc nhận biết khi nào cần tìm kiếm, suy luận hoặc học máy là bước đầu tiên để giải đúng bài toán thực tế. CSP là công cụ cho nhánh **tìm kiếm và suy luận**: thay vì huấn luyện mô hình dự đoán từ dữ liệu lịch sử, ta phát biểu bài toán thành **biến**, **miền giá trị** và **ràng buộc**, rồi tìm một phép gán hợp lệ. Kỹ năng này cũng hỗ trợ chuẩn bị dữ liệu đầu vào, làm rõ các điều kiện nghiệp vụ và kiểm thử một hệ thống ra quyết định.

Sau bài học, bạn có thể:

- Mô tả CSP bằng bộ ba `(X,D,C)` và giải thích từng thành phần.
- Chuyển mô tả nghiệp vụ thành **biến quyết định**, **miền ứng viên** và **ràng buộc kiểm tra được**.
- Phân biệt ràng buộc đơn ngôi, hai ngôi, nhiều ngôi, ràng buộc toàn cục và ràng buộc cứng/mềm.
- Tìm và kiểm tra nghiệm trên ví dụ xếp lịch có đủ dữ kiện.
- Hiểu vai trò của backtracking, MRV, forward checking và lan truyền ràng buộc.
- Nhận diện các lỗi mô hình hóa gây nghiệm sai, vô nghiệm giả hoặc không gian tìm kiếm quá lớn.

## 1. Định nghĩa hình thức: CSP là bộ ba `(X,D,C)`

Một CSP hữu hạn thường được mô tả bởi:

\[
\operatorname{CSP}=(X,D,C),
\]

trong đó:

- `X = \{X_1,X_2,\ldots,X_n\}` là tập **biến quyết định** cần gán giá trị.
- `D = \{D_1,D_2,\ldots,D_n\}` là các **miền** tương ứng; mỗi `D_i` là tập các giá trị biến `X_i` được phép nhận.
- `C = \{C_1,C_2,\ldots,C_m\}` là tập **ràng buộc**; mỗi ràng buộc quy định những tổ hợp giá trị nào của một nhóm biến là hợp lệ.

Một **phép gán đầy đủ** `a` chọn đúng một giá trị `a(X_i)\in D_i` cho mỗi biến. Phép gán đó là **nghiệm (solution)** nếu và chỉ nếu **mọi ràng buộc** đều thỏa.

\[
a\text{ là nghiệm}\quad \Longleftrightarrow\quad
\bigl[\forall X_i\in X,\ a(X_i)\in D_i\bigr]
\;\land\;
\bigl[\forall C_j\in C,\ C_j(a)=\text{True}\bigr].
\]

Một **phép gán từng phần (partial assignment)** mới gán giá trị cho một số biến. Phép gán từng phần được gọi là **nhất quán** nếu không vi phạm ràng buộc nào đã có thể kiểm tra từ các giá trị hiện biết; điều này **không bảo đảm** nó sẽ mở rộng được thành một nghiệm đầy đủ.

### Ba khái niệm dễ nhầm

| Thành phần | Trả lời câu hỏi | Ví dụ trong xếp lịch |
| --- | --- | --- |
| **Biến** | Ta cần quyết định điều gì? | Giờ tổ chức hoạt động A |
| **Miền** | Biến đó có thể nhận những giá trị nào? | Slot 1 hoặc slot 2 |
| **Ràng buộc** | Những tổ hợp giá trị nào được phép tồn tại cùng nhau? | A phải diễn ra trước D |

**Biến không phải là một bản ghi dữ liệu đã biết.** Trong CSP, biến thường biểu thị **quyết định chưa chọn**. Dữ liệu đầu vào như thời gian rảnh, số người, ngân sách, quan hệ phụ thuộc... dùng để xác định miền và ràng buộc.

Một CSP có thể có **một nghiệm**, **nhiều nghiệm** hoặc **không có nghiệm**. Nếu nhiệm vụ chỉ là “tìm bất kỳ phương án hợp lệ nào”, không cần có hàm tối ưu. Nếu muốn phương án tốt nhất trong số nghiệm hợp lệ, ta đang mở rộng sang **constraint optimization**.

## 2. Từ bài toán thực tế tới ba thành phần

Khi nhận yêu cầu “hãy tự động xếp lịch”, đừng bắt đầu bằng lựa chọn thuật toán. Trước hết phải chốt **đơn vị quyết định**, **độ chi tiết của miền** và **quy tắc bắt buộc**.

Ví dụ câu hỏi cần làm rõ:

| Câu hỏi nghiệp vụ | Ảnh hưởng tới mô hình |
| --- | --- |
| Một hoạt động chiếm bao nhiêu thời gian? | Mỗi hoạt động chiếm một slot hay nhiều slot liên tiếp? |
| Có bao nhiêu khung giờ? | Xác định tập giá trị trong miền thời gian |
| Ai tham gia hoạt động nào? | Tạo ràng buộc không trùng giờ cho nhóm có người dùng chung |
| Hoạt động nào phải diễn ra trước? | Tạo ràng buộc thứ tự |
| Khung nào bị cấm vì thiết bị/giảng viên bận? | Loại giá trị khỏi miền hoặc thêm ràng buộc đơn ngôi |
| Có nhiều phòng cùng dùng được không? | Có cần biến phòng và ràng buộc tài nguyên? |
| Cần một lịch hợp lệ hay lịch tốt nhất? | CSP thỏa mãn hay bài toán tối ưu có hàm mục tiêu |
| Quy định nào bắt buộc, mong muốn nào chỉ là ưu tiên? | Phân biệt **hard constraint** và **soft preference** |

Kỹ thuật mô hình hóa tốt thường bắt đầu bằng một bản đặc tả nhỏ:

> **Biến:** mỗi hoạt động một biến thời gian. **Miền:** các slot mà hoạt động được phép diễn ra. **Ràng buộc:** không trùng slot nếu dùng chung người/tài nguyên; bảo đảm hoạt động tiên quyết xảy ra trước. **Tiêu chuẩn hoàn thành:** mọi hoạt động được gán đúng một slot và tất cả điều kiện bắt buộc đều thỏa.

Nếu một hoạt động có thời lượng khác một slot hoặc cần nhiều phòng, phát biểu trên có thể **chưa đủ thông tin**; khi đó cần thêm biến và quy tắc biểu diễn khoảng thời gian, sức chứa hoặc gán phòng.

## 3. Phân loại ràng buộc theo số biến liên quan

### 3.1. Ràng buộc đơn ngôi (*unary constraint*)

Ràng buộc trên **một biến**, ví dụ:

\[
X_A \ne 3,
\qquad
X_C \in \{2,3\}.
\]

Diễn giải: hoạt động A không thể ở slot 3; hoạt động C chỉ có thể ở slot 2 hoặc 3.

Ràng buộc đơn ngôi thường được áp dụng trực tiếp bằng cách **thu hẹp miền**. Nếu ban đầu `D_A=\{1,2,3\}` và có điều kiện `X_A\ne3`, có thể cập nhật `D_A=\{1,2\}`. Cách này giảm số ứng viên phải thử mà không làm mất nghiệm hợp lệ.

### 3.2. Ràng buộc hai ngôi (*binary constraint*)

Ràng buộc liên quan **hai biến**, ví dụ:

\[
X_A\ne X_B,
\qquad
X_A<X_D.
\]

- `X_A\ne X_B`: A và B không được trùng giờ.
- `X_A<X_D`: A phải diễn ra ở một slot **sớm hơn** D.

Hai quan hệ này có ý nghĩa khác nhau: `X_A\ne X_B` không yêu cầu A đứng trước B; `X_A<X_D` vừa bắt buộc khác giờ vừa quy định thứ tự.

Nếu domain thời gian là số slot nguyên `1,2,3`, dấu `<` có ý nghĩa thứ tự. Nếu domain là các chuỗi như `"morning"` hay `"afternoon"`, cần ánh xạ thứ tự thời gian rõ ràng; không suy diễn thứ tự từ tên chuỗi.

### 3.3. Ràng buộc nhiều ngôi (*n-ary constraint*)

Một ràng buộc có thể liên quan từ ba biến trở lên. Ví dụ:

\[
X_A+X_B+X_C\le 6,
\]

trong bài toán số người được phân bổ cho ba ca, nghĩa là tổng nhân sự không vượt quá 6.

Hoặc:

\[
\operatorname{AllDifferent}(X_A,X_B,X_C).
\]

Ràng buộc `AllDifferent` bắt buộc **ba biến nhận ba giá trị khác nhau**. Về mặt tập nghiệm, có thể biểu diễn bằng ba điều kiện `X_A\ne X_B`, `X_A\ne X_C`, `X_B\ne X_C`. Nhưng bộ giải hỗ trợ **global constraint** có thể lan truyền thông tin mạnh hơn nếu giữ `AllDifferent` ở dạng toàn cục.

**Không thêm `AllDifferent` chỉ vì nhiều hoạt động cần xếp lịch.** Nếu B và C dùng phòng/nhân sự riêng, có thể diễn ra cùng slot; áp dụng `AllDifferent(A,B,C,D)` sẽ vô tình cấm lịch hợp lệ.

### 3.4. Biểu diễn quan hệ bằng công thức hoặc bảng nghiệm hợp lệ

Một ràng buộc có thể viết dưới dạng:

- **Intensional:** công thức như `X_A<X_D`.
- **Extensional:** bảng liệt kê các bộ giá trị hợp lệ, ví dụ cặp `(A,D)\in\{(1,2),(1,3),(2,3)\}`.

Dạng bảng hữu ích khi quan hệ nghiệp vụ không đơn giản thành một công thức nhưng số tổ hợp được phép đủ nhỏ để liệt kê chính xác. Nếu bảng quá lớn, cách biểu diễn bằng công thức hoặc ràng buộc chuyên biệt thường tiết kiệm hơn.

## 4. Ví dụ xuyên suốt: xếp lịch bốn hoạt động trong ba slot

Giả sử một trung tâm có bốn hoạt động **A, B, C, D** và ba khung thời gian **slot 1, 2, 3**, theo thứ tự từ sớm đến muộn. Mỗi hoạt động chiếm **đúng một slot**. Các hoạt động không có ràng buộc xung đột với nhau **được phép trùng slot**; ví dụ có đủ phòng và người để tổ chức B và C đồng thời.

### 4.1. Bước 1 — Chọn biến

Đặt:

\[
X=\{A,B,C,D\},
\]

trong đó giá trị của từng biến là **số thứ tự slot** dành cho hoạt động tương ứng. Để tránh nhầm, sau đây viết `A=1` thay cho `X_A=1`.

### 4.2. Bước 2 — Xác định miền ban đầu

| Biến | Miền | Ngữ nghĩa |
| --- | --- | --- |
| A | `D_A=\{1,2\}` | A không thể tổ chức ở slot 3 |
| B | `D_B=\{1,2,3\}` | B có thể ở cả ba slot |
| C | `D_C=\{2,3\}` | C không thể ở slot 1 |
| D | `D_D=\{2,3\}` | D không thể ở slot 1 |

Các miền đã phản ánh điều kiện đơn ngôi. Không nên vừa xóa slot 1 khỏi miền C, vừa để bộ giải xét C=1 rồi kiểm tra sai về sau nếu việc loại sớm có thể làm dễ dàng.

### 4.3. Bước 3 — Viết ràng buộc bắt buộc

Giả sử các cặp hoạt động dùng chung người hoặc thiết bị là A–B, A–C, B–D và C–D. Ngoài ra, A phải diễn ra trước D:

\[
\begin{aligned}
C_1 &: A\ne B,\\
C_2 &: A\ne C,\\
C_3 &: B\ne D,\\
C_4 &: C\ne D,\\
C_5 &: A<D.
\end{aligned}
\]

**Không có ràng buộc `B\ne C`:** B và C có thể diễn ra đồng thời. **Không có yêu cầu tất cả A, B, C, D khác slot:** chỉ những cặp thực sự xung đột mới không được trùng.

### 4.4. Bước 4 — Kiểm tra một nghiệm đầy đủ

Thử phép gán:

\[
A=1,\quad B=2,\quad C=2,\quad D=3.
\]

Đối chiếu:

| Điều kiện | Thay số | Kết quả |
| --- | --- | --- |
| Miền A | `1\in\{1,2\}` | Đúng |
| Miền B | `2\in\{1,2,3\}` | Đúng |
| Miền C | `2\in\{2,3\}` | Đúng |
| Miền D | `3\in\{2,3\}` | Đúng |
| `A\ne B` | `1\ne2` | Đúng |
| `A\ne C` | `1\ne2` | Đúng |
| `B\ne D` | `2\ne3` | Đúng |
| `C\ne D` | `2\ne3` | Đúng |
| `A<D` | `1<3` | Đúng |

Đây là **một nghiệm CSP hợp lệ**. Lưu ý B và C cùng ở slot 2 **không gây vi phạm** vì yêu cầu nghiệp vụ không cấm.

Một nghiệm khác là:

\[
A=1,\quad B=3,\quad C=3,\quad D=2.
\]

Cả hai nghiệm đều thỏa ràng buộc cứng nhưng có thể khác nhau về chất lượng vận hành nếu tồn tại sở thích về khung giờ.

### 4.5. Bước 5 — Nhận diện một phép gán sai

Thử `A=2` và `D=3`. Điều kiện `A<D` được thỏa nhưng:

- Vì `A\ne C` và `D_C=\{2,3\}`, C không được nhận 2 nên chỉ có thể là 3.
- Vì `C\ne D` và `D=3`, C lại không được nhận 3.
- Miền của C bị **rỗng**, chứng minh nhánh `A=2,D=3` không thể mở rộng thành nghiệm.

Khi miền của một biến trở thành rỗng (**domain wipeout**), ta phải **quay lui** thay vì tiếp tục thử các biến khác trong nhánh đó. Đây là ý tưởng nền tảng của lan truyền ràng buộc.

## 5. Mạng ràng buộc (*constraint network*) và đồ thị ràng buộc

Đối với CSP chỉ gồm các ràng buộc hai ngôi, có thể vẽ **constraint graph**:

- **Đỉnh:** từng biến CSP.
- **Cạnh:** nối hai biến nếu chúng có ít nhất một ràng buộc nhị phân chung.

Với ví dụ:

```text
     A -------- B
     |  \       |
     |   \      |
     |    \     |
     C -------- D

Cạnh: A-B, A-C, A-D, B-D, C-D
Không có cạnh B-C
```

Cạnh A–D mang quan hệ thứ tự `A<D`; những cạnh còn lại thể hiện xung đột giờ. **Cạnh không tự nói rõ loại điều kiện**, vì vậy phải lưu nhãn/biểu thức ràng buộc cùng cấu trúc đồ thị.

Bậc (*degree*) của một biến là số biến khác có ràng buộc nhị phân với nó. Trong ví dụ:

| Biến | Biến kề | Bậc |
| --- | --- | ---: |
| A | B, C, D | 3 |
| B | A, D | 2 |
| C | A, D | 2 |
| D | A, B, C | 3 |

Đồ thị ràng buộc giúp chọn thứ tự tìm kiếm, phát hiện các thành phần độc lập và định hướng thuật toán lan truyền. Với ràng buộc nhiều ngôi, cần dùng **hypergraph** hoặc một cách biểu diễn thích hợp thay vì giả định mọi quy tắc đều chỉ phụ thuộc hai biến.

### Tối ưu cách mô hình hóa trạng thái

Trong một bài toán khác, mỗi hoạt động còn cần **phòng** và **giảng viên**. Lúc đó chỉ có biến thời gian là chưa đủ; ta có thể dùng:

\[
T_i\in\{\text{slot hợp lệ}\},\quad
R_i\in\{\text{phòng hợp lệ}\},\quad
L_i\in\{\text{giảng viên hợp lệ}\}.
\]

Ràng buộc phải nói rõ khi nào **hai hoạt động dùng cùng phòng, cùng giảng viên hoặc chung người tham gia** thì không thể trùng khoảng thời gian. Nếu mỗi hoạt động có **thời lượng** khác nhau, so sánh chỉ số slot bằng `T_i\ne T_j` không ngăn được hai khoảng thời gian chồng lấp; cần điều kiện trên **thời điểm bắt đầu/kết thúc**.

Một biểu diễn thiếu thông tin có thể cho ra nghiệm thỏa **mô hình** nhưng sai **thực tế**. Việc chọn đủ biến và đúng ngữ nghĩa là yêu cầu trước cả khi chọn bộ giải.

## 6. Tìm nghiệm bằng quay lui (*backtracking search*)

Nếu có `n` biến, mỗi biến tối đa `d` giá trị, số phép gán đầy đủ tối đa là `d^n`. Duyệt tất cả có thể tốn kém, nên phương pháp phổ biến là **gán từng biến**, kiểm tra ràng buộc sớm và quay lui khi nhánh không thể thành công.

### 6.1. Lược đồ thuật toán

```text
BACKTRACK(assignment):
    Nếu đã gán đủ biến:
        Nếu tất cả ràng buộc đúng: trả assignment
        Ngược lại: thất bại

    Chọn một biến chưa gán
    Với mỗi giá trị có thể của biến:
        Thử gán giá trị vào assignment
        Nếu không vi phạm điều kiện đã kiểm tra được:
            Lan truyền các hạn chế lên miền biến chưa gán
            Nếu không miền nào bị rỗng:
                Tiếp tục BACKTRACK
                Nếu tìm được nghiệm: trả nghiệm
        Hoàn tác thử nghiệm hiện tại

    Trả thất bại nếu mọi giá trị đều không dẫn tới nghiệm
```

Các từ khóa:

- **Nhất quán cục bộ:** một phép gán chưa gây xung đột với ràng buộc đã có đủ thông tin để kiểm tra.
- **Quay lui:** quay về quyết định trước và thử giá trị khác nếu không thể mở rộng nhánh hiện tại.
- **Pruning/cắt tỉa:** loại những giá trị hoặc nhánh chắc chắn không thể dẫn đến nghiệm.
- **Propagation/lan truyền ràng buộc:** suy ra các giá trị miền phải loại dựa vào ràng buộc và phép gán hiện tại.

Với CSP hữu hạn và phép cắt tỉa **bảo toàn nghiệm**, backtracking xét đủ các phương án cần thiết nên có thể tìm một nghiệm nếu tồn tại; khi duyệt hết mà không có nghiệm, báo bài toán vô nghiệm. Chất lượng mô hình và việc cài đặt đúng ràng buộc quyết định kết quả này có phản ánh nghiệp vụ hay không.

### 6.2. Chọn biến theo MRV (*Minimum Remaining Values*)

**MRV** chọn biến chưa gán có **ít giá trị hợp lệ còn lại nhất** tại thời điểm hiện tại. Ý tưởng: giải quyết biến khó nhất trước để phát hiện vô nghiệm sớm.

Trong ví dụ lúc đầu:

- A: 2 giá trị.
- B: 3 giá trị.
- C: 2 giá trị.
- D: 2 giá trị.

MRV có hòa giữa A, C và D. Có thể phá hòa bằng **degree heuristic**: chọn biến liên quan tới nhiều **biến chưa gán** nhất. A và D đều có bậc 3, C bậc 2; một quy tắc ổn định theo tên biến có thể chọn A.

Lưu ý: MRV là cách **chọn biến**, không thay đổi ngữ nghĩa ràng buộc hay tập nghiệm.

### 6.3. Chọn giá trị theo LCV (*Least Constraining Value*)

**LCV** ưu tiên giá trị làm giảm ít lựa chọn nhất của các biến chưa gán. Ví dụ khi thử gán A, có thể đếm số giá trị bị loại từ các miền B, C, D và ưu tiên lựa chọn gây ít cắt tỉa hơn.

MRV và LCV giải quyết hai câu hỏi khác nhau:

| Heuristic | Chọn gì? | Mục đích |
| --- | --- | --- |
| MRV | **Biến** chưa gán | Phát hiện nhánh khó và xung đột sớm |
| Degree | Biến khi MRV hòa | Ưu tiên biến ràng buộc nhiều biến khác |
| LCV | **Giá trị** để thử | Để lại nhiều khả năng cho bước sau |

Các heuristic có thể giúp giảm thời gian tìm kiếm trên một số bài toán, nhưng không bảo đảm luôn nhanh hơn mọi thứ tự khác.

## 7. Forward checking và arc consistency

### 7.1. Forward checking: nhìn trước một bước

Khi gán một biến `X_i=x`, **forward checking** loại khỏi miền của những biến chưa gán các giá trị không tương thích với `X_i=x` theo các ràng buộc liên quan. Nếu miền nào rỗng, nhánh thất bại ngay.

Ví dụ sau khi gán `A=2`:

- `B\ne A` nên loại B=2, được `D_B=\{1,3\}`.
- `C\ne A` nên loại C=2, được `D_C=\{3\}`.
- `A<D` và `D_D=\{2,3\}` nên loại D=2, được `D_D=\{3\}`.

Nhìn vào hai biến chưa gán C và D, cả hai đều phải bằng 3 nhưng có ràng buộc `C\ne D`. **Forward checking chỉ xét từng quan hệ với biến vừa gán** có thể chưa phát hiện xung đột C–D này cho đến khi gán tiếp C hoặc D.

### 7.2. Arc consistency: mỗi giá trị phải có giá trị hỗ trợ

Một cung có hướng `X_i\to X_j` được coi là **arc-consistent** theo ràng buộc nhị phân khi:

> Với **mỗi** giá trị `x\in D_i`, tồn tại **ít nhất một** giá trị `y\in D_j` sao cho cặp `(x,y)` thỏa quan hệ giữa `X_i` và `X_j`.

Nếu không có giá trị hỗ trợ, loại `x` khỏi miền của `X_i`. **AC-3** là một thuật toán thường dùng để lặp kiểm tra và cập nhật các cung cho tới khi không loại được giá trị nào nữa hoặc phát hiện miền rỗng.

Trong ví dụ sau `A=2`, forward checking cho `D_C=D_D=\{3\}`. Cung `C\to D` với điều kiện `C\ne D` **không có giá trị hỗ trợ** cho C=3, nên lan truyền arc consistency có thể làm miền C rỗng và phát hiện thất bại **trước khi gán thêm biến**.

**Arc consistency không đồng nghĩa CSP đã giải xong.** Một mạng có thể arc-consistent nhưng vẫn không có phép gán đầy đủ. Với ràng buộc nhiều ngôi, bộ giải có thể dùng các kỹ thuật **generalized arc consistency** hoặc propagation dành cho global constraint như `AllDifferent`.

### 7.3. Khi nào nên áp dụng lan truyền?

- Bài toán có nhiều ràng buộc chặt thường hưởng lợi từ propagation để cắt tỉa sớm.
- Propagation cũng tốn thời gian; CSP rất nhỏ đôi khi backtracking đơn giản là đủ.
- Các phép xóa miền phải được **hoàn tác khi quay lui**, hoặc dùng bản sao miền cho từng nhánh.
- Không được loại giá trị chỉ vì một heuristic “có vẻ ít triển vọng”: cắt tỉa bảo toàn tính đầy đủ chỉ được dựa trên **suy luận đúng từ ràng buộc**.

## 8. Cài đặt ví dụ bằng Python thuần

Mã dưới đây thể hiện đúng mô hình lịch ở mục 4, sử dụng:

- Miền ban đầu đã áp dụng điều kiện đơn ngôi.
- Danh sách **ràng buộc nhị phân**; một ràng buộc chỉ được kiểm tra khi cả hai biến đã có giá trị.
- **MRV** dựa trên số giá trị còn hợp lệ; nếu hòa dùng bậc (*degree*) và tên biến.
- **Forward checking** ở mức bảo đảm mỗi biến chưa gán còn ít nhất một giá trị phù hợp với các biến đã gán.
- **Backtracking** trả nghiệm đầu tiên hoặc `None` khi không tồn tại nghiệm.

Mã dùng Python chuẩn, không cần thư viện ngoài:

```python
# Mỗi hoạt động chiếm đúng một slot.
VARIABLES = ("A", "B", "C", "D")

DOMAINS = {
    "A": (1, 2),
    "B": (1, 2, 3),
    "C": (2, 3),
    "D": (2, 3),
}

# (biến trái, biến phải, phép kiểm tra quan hệ)
# Các predicate nhận giá trị theo đúng thứ tự biến trong tuple.
CONSTRAINTS = (
    ("A", "B", lambda a, b: a != b),
    ("A", "C", lambda a, c: a != c),
    ("B", "D", lambda b, d: b != d),
    ("C", "D", lambda c, d: c != d),
    ("A", "D", lambda a, d: a < d),
)

DEGREE = {
    variable: sum(
        variable in (left, right)
        for left, right, _ in CONSTRAINTS
    )
    for variable in VARIABLES
}


def consistent(assignment):
    """Không ràng buộc nào đã đủ hai giá trị bị vi phạm."""
    for left, right, predicate in CONSTRAINTS:
        if left in assignment and right in assignment:
            if not predicate(assignment[left], assignment[right]):
                return False
    return True


def legal_values(variable, assignment):
    """Các giá trị còn phù hợp với phép gán từng phần."""
    return [
        value for value in DOMAINS[variable]
        if consistent({**assignment, variable: value})
    ]


def backtrack(assignment):
    if len(assignment) == len(VARIABLES):
        return dict(assignment) if consistent(assignment) else None

    unassigned = [
        variable for variable in VARIABLES
        if variable not in assignment
    ]

    # MRV: chọn biến ít lựa chọn nhất; degree phá hòa.
    possible = {
        variable: legal_values(variable, assignment)
        for variable in unassigned
    }

    # Một biến chưa gán không còn giá trị -> nhánh thất bại.
    if any(len(values) == 0 for values in possible.values()):
        return None

    variable = min(
        unassigned,
        key=lambda v: (len(possible[v]), -DEGREE[v], v),
    )

    for value in possible[variable]:
        next_assignment = {**assignment, variable: value}

        # Forward checking: mọi biến còn lại phải có lựa chọn.
        remaining = [v for v in unassigned if v != variable]
        if any(
            not legal_values(v, next_assignment)
            for v in remaining
        ):
            continue

        result = backtrack(next_assignment)
        if result is not None:
            return result

    return None


solution = backtrack({})
print("Nghiệm:", solution)
assert solution is not None
assert set(solution) == set(VARIABLES)
assert all(solution[v] in DOMAINS[v] for v in VARIABLES)
assert consistent(solution)

# Một nghiệm hợp lệ đã kiểm tra bằng tay:
example = {"A": 1, "B": 2, "C": 2, "D": 3}
assert all(example[v] in DOMAINS[v] for v in VARIABLES)
assert consistent(example)

# Bỏ chú thích để chứng minh một ràng buộc mới có thể vô nghiệm:
# CONSTRAINTS += (("B", "C", lambda b, c: b != c),)
# Chú ý: nếu đổi CONSTRAINTS, phải tính lại DEGREE trước khi giải.
```

Trong cách duyệt này, nghiệm đầu tiên theo thứ tự lựa chọn có thể là `A=1,D=2,B=3,C=3`; đây cũng là một nghiệm hợp lệ khác của mô hình. Không nên dựa vào **thứ tự key của dict** như là ý nghĩa nghiệp vụ của lịch. Khi xuất kết quả, nên hiển thị từng hoạt động theo một thứ tự xác định.

### 8.1. Vì sao mã này hợp lệ nhưng chưa phải bộ giải CSP tổng quát?

- Ràng buộc trong ví dụ đều **hai ngôi**; mã chưa có cơ chế tổng quát cho `AllDifferent` nhiều ngôi, các ràng buộc tổng hoặc phép suy luận trên khoảng.
- Forward checking được cài bằng **tính lại các giá trị có thể** từ phép gán đang có. Cách này dễ đọc, nhưng có thể tốn thêm thời gian so với duy trì miền và khôi phục thay đổi hiệu quả.
- Mã chưa triển khai **AC-3** và chưa tự động tìm **tập ràng buộc gây vô nghiệm**.
- Mã trả **nghiệm đầu tiên**, không đếm mọi nghiệm hoặc tối ưu tiêu chí mềm.
- Với bài toán lớn, nên cân nhắc bộ giải constraint programming hoặc các kỹ thuật chuyên biệt, đồng thời ghi rõ phạm vi và phiên bản sử dụng.

Đối với một CSP hữu hạn có các điều kiện mà hàm `consistent` kiểm tra đúng khi đủ biến, phép duyệt backtracking trên đây có thể tìm nghiệm hoặc kết luận không có nghiệm; điều kiện then chốt vẫn là **mô hình đầu vào đúng**.

## 9. Vô nghiệm, nhiều nghiệm và lý do gây xung đột

### 9.1. Vô nghiệm do thêm một quy tắc

Ở ví dụ, hai nghiệm hợp lệ được trình bày đều có `B=C`. Nếu bổ sung **ràng buộc cứng** `B\ne C`, bài toán sẽ **không có nghiệm** theo những miền và quy tắc đã định.

Có thể kiểm tra bằng lập luận theo trường hợp:

1. Nếu `A=2`, để thỏa `A<D`, phải chọn `D=3`. Lúc đó C phải khác cả A=2 lẫn D=3, nhưng `D_C=\{2,3\}`, nên bất khả thi.
2. Nếu `A=1,D=2`, B phải khác 1 và 2, nên B=3; C chỉ có thể 2 hoặc 3 và phải khác D=2, nên C=3; vì vậy `B=C=3`.
3. Nếu `A=1,D=3`, B phải khác 1 và 3, nên B=2; C chỉ có thể 2 hoặc 3 và phải khác D=3, nên C=2; vì vậy `B=C=2`.

Không còn trường hợp nào: thêm `B\ne C` sẽ cấm tất cả các nghiệm.

**Báo vô nghiệm là một kết luận có ý nghĩa nghiệp vụ**, không phải lúc nào cũng là lỗi bộ giải. Người thiết kế cần xác nhận liệu ràng buộc mới là yêu cầu bắt buộc hay chỉ là sở thích.

### 9.2. Chẩn đoán khi không có nghiệm

Khi CSP vô nghiệm, hãy kiểm tra theo thứ tự:

- Miền có bị thu hẹp sai do dữ liệu nhập, đơn vị thời gian hoặc sai múi giờ không?
- Có ràng buộc nào **mâu thuẫn trực tiếp**, ví dụ `A<D` đồng thời `D<A`?
- Một yêu cầu chỉ là ưu tiên có bị mô hình hóa thành ràng buộc cứng?
- Đã vô tình thêm `AllDifferent` trong khi cho phép một số hoạt động chạy đồng thời?
- Có thiếu tài nguyên thực tế nên không thể tạo bất kỳ lịch hợp lệ nào?
- Bộ giải đã tìm kiếm đủ và propagation có bảo toàn nghiệm không?

Một **unsatisfiable core** là tập con các ràng buộc đã đủ để tạo vô nghiệm. Một số công cụ có thể hỗ trợ trích xuất/giải thích lõi mâu thuẫn trong những điều kiện nhất định. Với bài toán nhỏ, cũng có thể thử bỏ từng điều kiện để xác định nhóm quy tắc gây xung đột; không nên mặc định một ràng buộc đơn lẻ là nguyên nhân.

### 9.3. Có nhiều nghiệm không phải vấn đề

Nếu mục tiêu chỉ cần lịch **thỏa đủ quy định**, một nghiệm hợp lệ là đủ. Nếu có nhiều lịch hợp lệ, cần hỏi thêm “những lịch này khác nhau về giá trị vận hành ra sao?” trước khi tự động áp một tiêu chí chọn “tốt nhất”.

## 10. Ràng buộc cứng, sở thích mềm và tối ưu hóa

**Hard constraint** là điều kiện không được vi phạm: hoạt động dùng chung giảng viên không trùng giờ, công việc phụ thuộc phải diễn ra sau việc tiên quyết, tổng nhân sự không vượt ngân sách.

**Soft constraint** là điều mong muốn: hạn chế ca muộn, ưu tiên giảng viên có lịch thuận tiện, giảm thời gian chờ. Vi phạm soft constraint có thể bị **phạt điểm**, nhưng không làm lịch mất tính khả thi nếu không có quy định khác.

Ví dụ thêm **hai sở thích giả định** vào CSP ở mục 4:

- Ưu tiên B ở slot 2; nếu B không ở slot 2, cộng **2 điểm phạt**.
- Ưu tiên C ở slot 2; nếu C không ở slot 2, cộng **1 điểm phạt**.

Hàm phạt cho lịch đầy đủ `a` là:

\[
P(a)=2\cdot\mathbf{1}[B\ne2]
+1\cdot\mathbf{1}[C\ne2],
\]

trong đó `\mathbf{1}[\cdot]` bằng 1 khi mệnh đề đúng, bằng 0 khi sai.

So sánh hai nghiệm thỏa toàn bộ ràng buộc cứng:

| Nghiệm | A | B | C | D | Điểm phạt mềm |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lịch 1 | 1 | 2 | 2 | 3 | `0+0=0` |
| Lịch 2 | 1 | 3 | 3 | 2 | `2+1=3` |

Nếu **mục tiêu là giảm tổng điểm phạt mềm** trong tập nghiệm hợp lệ, lịch 1 tốt hơn lịch 2. Đây là **constraint optimization problem (COP)**: trước hết thỏa điều kiện cứng, sau đó tối thiểu hóa `P(a)`.

Không nên xử lý mọi điều kiện bằng **một tổng điểm phạt duy nhất** mà không xác định ưu tiên: một ràng buộc pháp lý hoặc an toàn thường **không thể** bị “bù” bằng điểm sở thích tốt ở phần khác. Cách phát biểu phù hợp là **tối ưu trong tập nghiệm khả thi** hoặc dùng ưu tiên phân cấp được định nghĩa rõ.

### Các biến thể thực tiễn

- **CSP:** tìm một hoặc tất cả phép gán thỏa điều kiện cứng.
- **COP / constraint optimization:** tìm nghiệm thỏa hard constraint và tối ưu hàm mục tiêu.
- **Weighted CSP:** gán chi phí/trọng số cho các mức vi phạm được cho phép theo mô hình cụ thể.
- **SAT:** bài toán thỏa mãn các mệnh đề logic Boolean, có thể mã hóa nhiều CSP hữu hạn.
- **Integer programming / CP:** những cách biểu diễn và giải tối ưu/ràng buộc khác, có khả năng phù hợp hơn tùy cấu trúc.

Tùy bài toán, có thể đưa mô hình về SAT, integer programming hoặc constraint programming để tận dụng bộ giải phù hợp. **Chọn công cụ sau khi định nghĩa đúng nghiệm và điều kiện**, không nên định nghĩa biến theo một thư viện trước rồi mới tìm cách ép yêu cầu thực tế vào đó.

## 11. Phân tích độ phức tạp và cách giảm không gian tìm kiếm

Với `n` biến và mỗi biến không quá `d` giá trị, số tổ hợp đầy đủ trong trường hợp xấu nhất là `O(d^n)`. Các chiến lược cắt tỉa có thể giảm đáng kể số nhánh **trong thực tế**, nhưng không biến mọi CSP thành bài toán dễ.

| Biện pháp | Ý tưởng | Điều cần lưu ý |
| --- | --- | --- |
| Thu hẹp miền trước | Áp dụng ràng buộc đơn ngôi, loại slot không thể dùng | Không loại giá trị hợp lệ do hiểu sai dữ liệu |
| MRV | Chọn biến ít giá trị còn lại | Cần tính lại miền còn hợp lệ sau mỗi phép gán |
| Degree | Phá hòa bằng biến có nhiều quan hệ | Có thể tính bậc trên phần đồ thị chưa gán để chính xác hơn |
| LCV | Thử giá trị ít hạn chế biến khác | Tốn chi phí đánh giá ảnh hưởng của giá trị |
| Forward checking | Sau khi gán, loại lựa chọn mâu thuẫn ở biến kề | Không phát hiện mọi mâu thuẫn giữa biến còn trống |
| Arc consistency | Loại giá trị không có hỗ trợ trên cung | Không tự bảo đảm tồn tại nghiệm toàn cục |
| Global constraints | Biểu diễn quan hệ như `AllDifferent`, cumulative | Có thể cho propagation mạnh hơn nhiều cặp điều kiện tách rời |
| Decomposition | Tách các nhóm biến độc lập | Chỉ đúng nếu không có ràng buộc nối các nhóm |
| Symmetry breaking | Loại các nghiệm tương đương do hoán đổi nhãn/tài nguyên | Phải chứng minh tính tương đương để không mất nghiệm khác biệt |

**Cắt tỉa đúng** nghĩa là loại một giá trị hoặc nhánh chỉ khi có thể chứng minh nó không thể dẫn đến nghiệm hợp lệ. Còn heuristic chọn thứ tự chỉ thay đổi thứ tự khám phá nên không nên nhầm với việc loại bỏ nghiệm.

Khi miền rất lớn hoặc có nhiều ràng buộc phi tuyến, lựa chọn thuật toán và bộ giải có thể phụ thuộc loại miền (**hữu hạn, số nguyên, liên tục**), cấu trúc đồ thị và độ mạnh của phép lan truyền. Bài này tập trung vào CSP hữu hạn, rời rạc để giải thích nguyên lý.

## 12. CSP và học máy khác nhau ở điểm nào?

Một yêu cầu “xếp lịch tốt” dễ bị diễn giải thành “hãy dùng AI để dự đoán lịch”. Cần phân biệt bản chất câu hỏi:

| Câu hỏi | CSP / tìm kiếm | Học máy dự đoán |
| --- | --- | --- |
| Đầu vào | Biến quyết định, miền, quy tắc/ràng buộc | Dữ liệu đặc trưng và nhãn/đích |
| Đầu ra | Phép gán hợp lệ hoặc tối ưu theo mục tiêu | Nhãn, xác suất hoặc giá trị dự đoán |
| Cách kiểm chứng chính | Mọi hard constraint phải đúng; tối ưu nếu được yêu cầu | Đánh giá sai số và khả năng khái quát hóa |
| Ví dụ | Xếp lịch không trùng người/phòng | Dự đoán số người đăng ký mỗi lớp |
| Lỗi thường gặp | Thiếu quy tắc, mô hình quá chặt, vô nghiệm | Dữ liệu rò rỉ, phân phối lệch, dự báo kém |

Hai hướng có thể **kết hợp**: mô hình học máy dự báo số người tham gia lớp, rồi CSP/COP xếp phòng theo sức chứa và tránh trùng giảng viên. Tuy nhiên, dự đoán số người có sai số; nếu cần bảo đảm an toàn, cách xây dựng ràng buộc nên phản ánh mức bất định, dự phòng hoặc các tình huống xấu nhất phù hợp, không xem điểm dự đoán là sự thật chắc chắn.

Tương tự, một lịch thỏa CSP dựa trên dữ liệu nhân sự **cũ** có thể không còn khả thi khi lịch bận thay đổi. Do đó cần quy trình cập nhật dữ liệu, xác thực đầu vào và giải lại khi điều kiện thực tế thay đổi.

## 13. Những lỗi mô hình hóa thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng biến “đã xếp hay chưa” nhưng không có biến slot | Không biết hoạt động diễn ra **khi nào** để kiểm tra xung đột | Chọn biến mô tả trực tiếp quyết định cần xuất |
| Miền để tất cả slot kể cả giờ bị cấm | Tăng số nhánh và dễ bỏ sót kiểm tra | Thu hẹp miền bằng điều kiện đơn ngôi |
| Gộp mọi hoạt động vào `AllDifferent` | Cấm các cặp không có xung đột | Chỉ thêm quan hệ thực sự cần thiết |
| Chỉ kiểm tra `A\ne B` khi điều kiện thật là A trước B | Chưa bảo đảm đúng thứ tự | Dùng `A<B` theo ngữ nghĩa slot |
| Một hoạt động kéo dài hai giờ nhưng chỉ gán một slot | Không phát hiện hai khoảng thời gian chồng lấp | Biểu diễn thời điểm bắt đầu và thời lượng/khoảng |
| Không lưu điều kiện chung phòng, giảng viên | “Nghiệm hợp lệ” vẫn trùng tài nguyên | Bổ sung biến và ràng buộc tài nguyên |
| Ưu tiên mềm thành bắt buộc | Tạo vô nghiệm không cần thiết | Phân loại hard/soft và thảo luận trọng số |
| Nghĩ partial assignment không mâu thuẫn là chắc chắn có nghiệm | Chưa xét các biến chưa gán | Dùng propagation và backtracking |
| Xóa miền khi quay lui nhưng không khôi phục | Làm mất nghiệm hợp lệ ở nhánh khác | Dùng bản sao miền hoặc lưu/hoàn tác thay đổi |
| Cho rằng một nghiệm thỏa hard constraint đã tối ưu | Bỏ qua yêu cầu lựa chọn tốt nhất | Thêm hàm mục tiêu và quy trình tối ưu khi được yêu cầu |
| Bỏ qua tình huống vô nghiệm | Bộ giải có thể trả không có lịch mà hệ thống không biết xử lý | Thiết kế thông báo xung đột và quy trình điều chỉnh yêu cầu |

## 14. Bài tập thực hành

### Bài 1 — Xác định biến, miền và ràng buộc

Một nhóm có ba buổi hướng dẫn P, Q, R trong ngày. Có ba khung giờ `1,2,3`. P phải diễn ra trước R, Q không tổ chức ở khung 1, và P với Q dùng chung một giảng viên nên không được trùng giờ.

Hãy viết:

1. Tập biến CSP và miền ban đầu của từng biến.
2. Các ràng buộc cứng.
3. Một phép gán đầy đủ hợp lệ và giải thích từng điều kiện.

### Bài 2 — Kiểm tra một phép gán

Với CSP A, B, C, D ở mục 4, xét:

\[
A=1,\quad B=3,\quad C=2,\quad D=3.
\]

Hãy chỉ ra ràng buộc nào bị vi phạm. Nếu chỉ được thay đổi C, có giá trị nào trong miền `D_C` khiến phép gán trở thành nghiệm không?

### Bài 3 — Lan truyền và phát hiện vô nghiệm

Vẫn sử dụng CSP ở mục 4. Gán `A=2`. Hãy dùng các điều kiện `A\ne C` và `A<D` để rút gọn miền của C và D. Sau đó xét `C\ne D` và cho biết nhánh này có thể giải tiếp không.

### Bài 4 — Từ CSP sang tối ưu

Cho hai nghiệm hợp lệ ở mục 10 và hai ưu tiên mềm:

- B không ở slot 2 bị phạt 2 điểm.
- C không ở slot 2 bị phạt 1 điểm.

Hãy tính điểm phạt mỗi lịch và chọn lịch tốt hơn. Phải làm gì nếu xuất hiện một lịch điểm phạt 0 nhưng vi phạm `A<D`?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Biến `P,Q,R`, miền `D_P=\{1,2,3\}`, `D_Q=\{2,3\}` và `D_R=\{1,2,3\}`. Ràng buộc `P<R`, `P\ne Q`. Một nghiệm: `P=1,Q=2,R=3`. P trước R, Q không ở slot 1 và P khác Q.

**Bài 2:** `B=D=3` nên vi phạm `B\ne D`. Chỉ thay C **không thể sửa** vi phạm đó, vì B và D giữ nguyên bằng 3. Muốn thành nghiệm cần xem xét thay đổi ít nhất B hoặc D, đồng thời vẫn thỏa các điều kiện khác.

**Bài 3:** A=2 khiến `C\ne2`, với `D_C=\{2,3\}` nên C=3. Vì `A<D`, với `D_D=\{2,3\}` phải D=3. Khi đó `C=D=3` vi phạm `C\ne D`; nhánh A=2 vô nghiệm và cần quay lui.

**Bài 4:** Lịch `(A,B,C,D)=(1,2,2,3)` có phạt 0; lịch `(1,3,3,2)` có phạt 3. Chọn lịch đầu nếu mục tiêu tối thiểu phạt. Lịch phạt 0 nhưng vi phạm `A<D` là **bất hợp lệ**, không được xem xét trong tập ứng viên tối ưu nếu `A<D` là hard constraint.

</details>

## 15. Bảng kiểm trước khi đưa mô hình CSP vào giải thuật

- [ ] Tôi đã xác định **quyết định** nào cần đưa ra, không nhầm với dữ liệu quan sát.
- [ ] Mỗi biến có miền đủ rõ, đúng đơn vị và chỉ chứa lựa chọn được phép.
- [ ] Tất cả điều kiện nghiệp vụ bắt buộc đã được chuyển thành ràng buộc kiểm tra được.
- [ ] Tôi phân biệt ràng buộc đơn ngôi, hai ngôi, nhiều ngôi và điều kiện toàn cục.
- [ ] Tôi xác nhận những cặp **được phép** cùng nhận một giá trị, tránh dùng `AllDifferent` quá mức.
- [ ] Tôi đã kiểm chứng ít nhất một nghiệm bằng cách thay giá trị vào từng ràng buộc.
- [ ] Tôi xử lý được trường hợp **nhiều nghiệm** và **không có nghiệm**.
- [ ] Tôi hiểu sự khác nhau giữa kiểm tra nhất quán cục bộ, forward checking và arc consistency.
- [ ] Tôi có phương án chọn biến/giá trị và cắt tỉa bảo toàn nghiệm phù hợp.
- [ ] Nếu cần tối ưu, tôi tách **hard constraint** khỏi **soft preference** và định nghĩa hàm mục tiêu.
- [ ] Tôi kiểm tra lại dữ liệu đầu vào và tính khả thi trước khi áp dụng kết quả trong thực tế.

**Ghi nhớ:** CSP bắt đầu từ ba câu hỏi: **biến nào phải được quyết định?**, **mỗi biến có thể nhận giá trị nào?**, và **những tổ hợp giá trị nào được phép?**. Khi đã mô hình hóa đúng `(X,D,C)`, các thuật toán backtracking, MRV và lan truyền ràng buộc giúp tìm nghiệm hiệu quả hơn. Một thuật toán mạnh vẫn không thể bù cho mô hình thiếu điều kiện hoặc mô hình hóa sai yêu cầu thực tế.

