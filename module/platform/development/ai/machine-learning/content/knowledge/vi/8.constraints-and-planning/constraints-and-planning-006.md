# Biểu diễn bài toán bằng SAT và kiểm tra tính thỏa mãn

Trong nhiều bài toán AI, hệ thống cần tìm một phương án **thỏa các quy định đã biết**, chẳng hạn chọn học phần đúng điều kiện tiên quyết, xếp lịch không trùng tài nguyên hoặc lập kế hoạch các hành động theo thứ tự hợp lệ. Nếu các điều kiện có thể viết bằng logic, ta có thể sử dụng **Boolean Satisfiability (SAT)** để kiểm tra có phương án nào đáp ứng tất cả hay không.

SAT là bài toán tìm một phép gán giá trị **Đúng/Sai** cho các biến để toàn bộ công thức logic đúng. SAT thuộc nhóm bài toán **suy luận và tìm kiếm ràng buộc**, không đòi hỏi dữ liệu gán nhãn để huấn luyện như học máy (Machine Learning — ML). Trong module AI và ML, cách biểu diễn này giúp chuyển bài toán thực tế thành mô hình logic rõ ràng, rồi kết hợp với tìm kiếm, lập kế hoạch hoặc ML khi thích hợp.

Sau bài học, người học có thể:

1. Phân biệt kết quả **SAT**, **UNSAT**, **UNKNOWN** và phép gán thỏa mãn.
2. Dịch điều kiện “nếu”, “chỉ khi”, “đúng một”, “tối đa” thành công thức mệnh đề.
3. Chuyển các điều kiện sang **conjunctive normal form (CNF)** và đọc DIMACS CNF.
4. Kiểm tra một bài toán chọn học phần bằng suy luận và Python thuần.
5. Giải thích ý tưởng của **DPLL**, unit propagation và quay lui.
6. Mã hóa kế hoạch nhiều bước thành SAT có chỉ số thời gian.
7. Phát hiện mã hóa thiếu ràng buộc, ràng buộc thừa và giới hạn khi muốn tối ưu chi phí.

## 1. Khái niệm SAT và ý nghĩa kết quả

Một **biến mệnh đề** như \(A\) hoặc \(B\) nhận một trong hai giá trị \(True\) và \(False\). Xét công thức:

\[
F=(A\lor B)\land(\neg A\lor B).
\]

Phép gán \(A=False, B=True\) làm cả hai vế đều đúng, do đó **SAT**. Phép gán này được gọi là **model** hay *satisfying assignment* trong ngữ cảnh SAT. Ngược lại, công thức \(A\land\neg A\) **UNSAT**, vì một biến không thể đồng thời đúng và sai.

| Kết quả | Ý nghĩa chính xác |
| --- | --- |
| **SAT** | Tồn tại ít nhất một phép gán cho các biến làm mọi ràng buộc trong công thức đúng. |
| **UNSAT** | Không tồn tại phép gán nào thỏa đồng thời tất cả các ràng buộc đã mã hóa. |
| **UNKNOWN** (nếu solver hỗ trợ) | Bộ giải chưa xác định SAT hay UNSAT, ví dụ vì hết thời gian hoặc tài nguyên. |

SAT **không** mặc nhiên có nghĩa là phương án tốt nhất, rẻ nhất hoặc hợp lý nhất về nghiệp vụ. UNSAT chỉ khẳng định **bộ điều kiện hiện được mô hình hóa** mâu thuẫn; có thể điều chỉnh yêu cầu để tìm phương án khác. UNKNOWN **không được suy diễn thành UNSAT**.

### Các phép toán mệnh đề

| Ký hiệu | Tên gọi | Điều kiện đúng |
| --- | --- | --- |
| \(\neg A\) | Phủ định | \(A=False\) |
| \(A\land B\) | Và | Cả hai đúng |
| \(A\lor B\) | Hoặc bao hàm | Ít nhất một đúng, có thể cả hai |
| \(A\Rightarrow B\) | Kéo theo | Sai duy nhất khi \(A=True\), \(B=False\) |
| \(A\Leftrightarrow B\) | Tương đương | Hai biến cùng giá trị |
| \(A\oplus B\) | Hoặc loại trừ | Đúng chính xác một biến |

Trong logic, “A **hoặc** B” mặc định là **hoặc bao hàm**. Khi yêu cầu **chọn đúng một** trong hai lựa chọn, cần thêm điều kiện không thể chọn cả hai.

## 2. Biến điều kiện nghiệp vụ thành ràng buộc Boolean

Trước khi viết SAT, cần quyết định rõ **mỗi biến biểu diễn điều gì**. Chẳng hạn:

- \(M\): chọn dự án Machine Learning.
- \(S\): chọn dự án Search.
- \(P\): đăng ký học phần Python.
- \(R\): đăng ký học phần Reasoning.

| Yêu cầu bằng ngôn ngữ tự nhiên | Logic | CNF |
| --- | --- | --- |
| Chọn ít nhất một trong A, B | \(A\lor B\) | \((A\lor B)\) |
| Không chọn cả A và B | \(\neg(A\land B)\) | \((\neg A\lor\neg B)\) |
| Chọn đúng một trong A, B | \((A\lor B)\land\neg(A\land B)\) | \((A\lor B)\land(\neg A\lor\neg B)\) |
| Chọn A thì phải chọn B | \(A\Rightarrow B\) | \((\neg A\lor B)\) |
| Chọn A khi và chỉ khi chọn B | \(A\Leftrightarrow B\) | \((\neg A\lor B)\land(\neg B\lor A)\) |
| Bắt buộc chọn A | \(A\) | \((A)\) |
| Không được chọn A | \(\neg A\) | \((\neg A)\) |

**Phân biệt “nếu” và “nếu và chỉ nếu”:** Điều kiện \(M\Rightarrow P\) chỉ nói rằng khi chọn ML thì phải chọn Python. Nó **không bắt buộc** chọn ML nếu học viên đã chọn Python. Tự bổ sung chiều \(P\Rightarrow M\) là thêm một yêu cầu nghiệp vụ mới và có thể loại nhầm phương án hợp lệ.

Một mô hình SAT đáng tin nên phân biệt **ràng buộc cứng** (bắt buộc thỏa) và **sở thích** (muốn tối ưu nếu có thể). Không nên gán một sở thích thành điều kiện bắt buộc nếu nghiệp vụ không yêu cầu.

## 3. CNF: dạng biểu diễn chuẩn của SAT solver

**Conjunctive normal form (CNF)** là phép **VÀ** của nhiều *clause*. Mỗi clause là phép **HOẶC** của những *literal*; literal là biến hoặc phủ định của biến.

\[
(A\lor\neg B\lor C)\land(\neg A\lor B)\land(\neg C)
\]

là CNF gồm ba clause; \(\neg C\) là **unit clause**, vì nó chỉ có một literal.

Một vài phép biến đổi hữu ích:

\[
A\Rightarrow B\equiv\neg A\lor B,
\]

\[
\neg(A\land B)\equiv\neg A\lor\neg B,
\quad
\neg(A\lor B)\equiv\neg A\land\neg B,
\]

\[
A\lor(B\land C)\equiv(A\lor B)\land(A\lor C).
\]

Nhờ đó, các quy tắc nghiệp vụ được đưa về danh sách các clause để bộ giải tiếp nhận.

### 3.1. Ràng buộc số lượng

Với ba lựa chọn \(X,Y,Z\):

- **Ít nhất một:** \((X\lor Y\lor Z)\).
- **Nhiều nhất một:** \((\neg X\lor\neg Y)\land(\neg X\lor\neg Z)\land(\neg Y\lor\neg Z)\).
- **Đúng một:** đồng thời *ít nhất một* và *nhiều nhất một*.
- **Nhiều nhất hai:** \((\neg X\lor\neg Y\lor\neg Z)\).
- **Ít nhất hai:** \((X\lor Y)\land(X\lor Z)\land(Y\lor Z)\).

Mã hóa “nhiều nhất một” theo **mọi cặp biến** cần \(n(n-1)/2\) clause đối với \(n\) lựa chọn. Khi số biến lớn, có thể dùng cách mã hóa cardinality hiệu quả hơn như **sequential counter** hoặc **cardinality network**, thường có biến phụ.

### 3.2. Tương đương logic và tương đương tính thỏa mãn

Phân phối trực tiếp \(\lor\) qua \(\land\) trên biểu thức phức tạp có thể làm số clause tăng rất lớn. **Tseitin encoding** dùng các biến phụ để tạo CNF gần tuyến tính theo kích thước biểu thức.

Tseitin bảo đảm **equisatisfiable**: công thức mới là SAT khi và chỉ khi công thức ban đầu là SAT, khi xét sự tồn tại phép gán cho các biến phụ. Không nên hiểu rằng công thức mới và cũ có cùng tập biến hoặc cùng mọi phép gán.

## 4. Ví dụ xuyên suốt: chọn học phần thỏa ràng buộc

Một nền tảng học tập cần tạo lộ trình kỳ hiện tại. Giả sử quy định **minh họa**:

1. Chọn **đúng một** dự án trong ML (\(M\)) và Search (\(S\)).
2. Nếu chọn ML, bắt buộc học Python (\(M\Rightarrow P\)).
3. Nếu chọn Search, bắt buộc học Reasoning (\(S\Rightarrow R\)).
4. Kỳ này **không thể đăng ký Reasoning** (\(\neg R\)).

Tất cả các điều kiện tương ứng:

\[
\boxed{
F=(M\lor S)\land(\neg M\lor\neg S)
\land(\neg M\lor P)\land(\neg S\lor R)\land(\neg R).
}
\]

Đây là CNF có **bốn biến** và **năm clause**.

### 4.1. Giải thủ công bằng suy luận

| Bước | Clause/điều kiện | Suy ra |
| ---: | --- | --- |
| 1 | \(\neg R\) | \(R=False\) |
| 2 | \(\neg S\lor R\) với \(R=False\) | \(S=False\) |
| 3 | \(M\lor S\) với \(S=False\) | \(M=True\) |
| 4 | \(\neg M\lor P\) với \(M=True\) | \(P=True\) |
| 5 | \(\neg M\lor\neg S\) | Đã đúng vì \(S=False\) |

Kết quả là **SAT** với phép gán duy nhất:

| Biến | Giá trị | Quyết định |
| --- | --- | --- |
| \(M\) | True | Chọn ML |
| \(S\) | False | Không chọn Search |
| \(P\) | True | Chọn Python |
| \(R\) | False | Không chọn Reasoning |

Nếu thêm yêu cầu **không thể học Python** (\(\neg P\)), công thức thành \(F'=F\land\neg P\). Các điều kiện cũ bắt buộc \(M=True\), tiếp đó \(P=True\), mâu thuẫn với \(\neg P\). Vậy **UNSAT**.

Điều này chỉ có nghĩa **không có lộ trình nào thỏa đồng thời các quy định cụ thể**. Thay đổi một điều kiện như cho phép Reasoning, đổi loại dự án hoặc đổi kỳ học có thể tạo bài toán khác có lời giải.

## 5. Mã hóa CNF theo định dạng DIMACS

Nhiều SAT solver nhận công thức ở dạng **DIMACS CNF**: mỗi biến có mã số nguyên dương; literal âm là phủ định của biến; số `0` kết thúc clause.

Chọn ánh xạ \(M=1, S=2, P=3, R=4\), công thức ở mục 4 được viết:

```text
c 1=M 2=S 3=P 4=R
p cnf 4 5
1 2 0
-1 -2 0
-1 3 0
-2 4 0
-4 0
```

- `c`: dòng chú thích.
- `p cnf 4 5`: bốn biến, năm clause.
- `-1 3 0`: \(\neg M\lor P\).
- `-4 0`: clause đơn \(\neg R\).
- `0` là dấu **kết thúc clause**, không phải giá trị False.

Nếu thêm \(\neg P\), phải đổi header thành `p cnf 4 6` và thêm dòng `-3 0`. Việc giữ đúng ánh xạ biến là quan trọng: bộ giải vẫn có thể trả kết quả hợp lệ cho **một công thức bị gán nhầm ý nghĩa biến**.

## 6. Ví dụ Python kiểm tra SAT trên bài nhỏ

Đoạn mã sau thử tất cả \(2^4=16\) phép gán bằng thư viện chuẩn Python. Nó được dùng để **kiểm chứng ý tưởng**, không phải bộ giải có khả năng mở rộng cho hàng nghìn biến.

```python
from itertools import product

# M=1, S=2, P=3, R=4
clauses = [
    [1, 2],     # It nhat mot du an
    [-1, -2],   # Khong chon ca hai
    [-1, 3],    # M -> P
    [-2, 4],    # S -> R
    [-4],       # R=False
]
names = ["M", "S", "P", "R"]


def literal_true(literal, assignment):
    value = assignment[abs(literal)]
    return value if literal > 0 else not value


def formula_true(cnf, assignment):
    return all(
        any(literal_true(lit, assignment) for lit in clause)
        for clause in cnf
    )


def find_models(cnf, variable_names):
    results = []
    for values in product((False, True), repeat=len(variable_names)):
        assignment = {
            index + 1: value
            for index, value in enumerate(values)
        }
        if formula_true(cnf, assignment):
            results.append({
                name: assignment[index + 1]
                for index, name in enumerate(variable_names)
            })
    return results


models = find_models(clauses, names)
print("SAT:", bool(models))
print("Models:", models)

no_python = find_models(clauses + [[-3]], names)
print("UNSAT with not P:", len(no_python) == 0)
```

Đầu ra kỳ vọng:

```text
SAT: True
Models: [{'M': True, 'S': False, 'P': True, 'R': False}]
UNSAT with not P: True
```

Một clause được thỏa khi **ít nhất một** literal trong đó đúng. Vì vậy hàm `formula_true` dùng `any` cho từng clause và `all` cho toàn bộ CNF.

Hai trường hợp biên hữu ích để hiểu biểu diễn: **hội của không clause** được xem là True, còn **một clause rỗng** không thể được thỏa và làm toàn bộ CNF False.

## 7. DPLL, unit propagation và quay lui

Thử \(2^n\) tổ hợp là cách đơn giản nhưng không thực tế khi \(n\) lớn. Những bộ giải SAT chuyên dụng dùng **suy luận trên clause** để giảm số nhánh phải kiểm tra.

**DPLL (Davis–Putnam–Logemann–Loveland)** có các bước:

1. **Unit propagation:** nếu trong một clause chỉ còn đúng một literal có thể làm clause đúng, phải gán literal ấy là True.
2. **Chọn biến rẽ nhánh:** nếu chưa có đáp án, thử một giá trị cho biến chưa gán.
3. **Phát hiện xung đột:** nếu một clause có tất cả literal False, nhánh đang xét không hợp lệ.
4. **Quay lui:** thử nhánh khác khi nhánh hiện tại xung đột.
5. **Kết thúc:** SAT khi tất cả clause được thỏa, UNSAT khi mọi nhánh có thể đều bị bác bỏ.

Trong ví dụ học phần, **không cần rẽ nhánh**, vì chuỗi unit propagation suy ra toàn bộ:

\[
\neg R
\ \Rightarrow\ \neg S
\ \Rightarrow\ M
\ \Rightarrow\ P.
\]

Cần hiểu đây là **chuỗi suy luận dùng các clause liên quan**: từ \(\neg R\) và \((\neg S\lor R)\) suy ra \(\neg S\), từ \(M\lor S\) suy ra \(M\), sau đó từ \(\neg M\lor P\) suy ra \(P\).

SAT solver hiện đại thường dùng **CDCL (Conflict-Driven Clause Learning)**: học thêm các clause từ xung đột và quay lui hiệu quả hơn DPLL cơ bản. Dù hiệu quả tốt trên nhiều trường hợp thực tế, **SAT tổng quát là NP-complete**; không có bảo đảm rằng mọi bài toán lớn đều giải nhanh.

Khi gặp UNSAT, hãy kiểm tra **những nhóm ràng buộc thực sự gây mâu thuẫn**. Một số solver hỗ trợ *assumptions* và trả **unsat core** theo những giả định đó; không nên mặc nhiên cho rằng mọi solver đều trả tập ràng buộc mâu thuẫn nhỏ nhất của toàn bộ CNF.

## 8. Lập kế hoạch bằng SAT với số bước hữu hạn

Một bài toán lập kế hoạch (*planning*) thường có **trạng thái ban đầu**, **hành động**, **điều kiện tiên quyết**, **hiệu ứng hành động** và **mục tiêu**. Bằng cách gắn chỉ số thời gian vào các biến, ta có thể biến câu hỏi “có một kế hoạch hợp lệ không?” thành công thức SAT.

Với **bounded planning**, ta đặt một chân trời \(H\), tức giới hạn số bước thực hiện, rồi hỏi liệu có chuỗi hành động trong \(H\) bước đạt mục tiêu không. Biến trạng thái có các mốc \(0,1,\ldots,H\); hành động diễn ra ở các mốc \(0,1,\ldots,H-1\).

### 8.1. Ví dụ: chuẩn bị Python trước khi huấn luyện mô hình

Xét bài toán **minh họa** có hai loại hành động:

- `Setup`: chuẩn bị xong môi trường Python.
- `Train`: huấn luyện một mô hình học máy sau khi đã có môi trường.

Giả định mỗi hành động hoàn tất trong **một bước**, và ở một bước chỉ thực hiện **tối đa một hành động**. Ta bỏ qua chi phí thật, lỗi cài đặt, thời lượng chạy và chất lượng dữ liệu để tập trung vào ràng buộc logic.

| Biến | Ý nghĩa khi True |
| --- | --- |
| \(R_t\) | Môi trường Python sẵn sàng ở thời điểm \(t\) |
| \(T_t\) | Mô hình đã được huấn luyện ở thời điểm \(t\) |
| \(\mathrm{Setup}_t\) | Hành động chuẩn bị môi trường được thực hiện trong bước \(t\) |
| \(\mathrm{Train}_t\) | Hành động huấn luyện diễn ra trong bước \(t\) |

**Trạng thái đầu:**

\[
\neg R_0\land\neg T_0.
\]

**Tiền điều kiện:** chỉ được huấn luyện nếu môi trường đã sẵn sàng **trước khi bắt đầu bước**:

\[
\mathrm{Train}_t\Rightarrow R_t
\quad\equiv\quad
(\neg\mathrm{Train}_t\lor R_t).
\]

**Không thực hiện đồng thời hai hành động:**

\[
\neg\mathrm{Setup}_t\lor\neg\mathrm{Train}_t.
\]

**Quy tắc chuyển trạng thái với hiệu ứng duy trì:**

\[
R_{t+1}\Leftrightarrow(R_t\lor\mathrm{Setup}_t),
\]

\[
T_{t+1}\Leftrightarrow(T_t\lor\mathrm{Train}_t).
\]

Đây là **successor-state axioms** cho mô hình đơn giản: môi trường đã sẵn sàng thì tiếp tục sẵn sàng, hoặc trở nên sẵn sàng nhờ Setup; mô hình đã huấn luyện thì giữ trạng thái đó, hoặc trở thành đã huấn luyện nhờ Train.

**Mục tiêu** với chân trời \(H=2\):

\[
T_2.
\]

### 8.2. Biến quy tắc chuyển thành CNF

Công thức \(X\Leftrightarrow(Y\lor Z)\) có thể mã hóa chính xác bởi ba clause:

\[
(\neg X\lor Y\lor Z)
\land(X\lor\neg Y)
\land(X\lor\neg Z).
\]

Áp dụng cho trạng thái môi trường:

\[
(\neg R_{t+1}\lor R_t\lor\mathrm{Setup}_t)
\land(R_{t+1}\lor\neg R_t)
\land(R_{t+1}\lor\neg\mathrm{Setup}_t).
\]

Tương tự cho trạng thái huấn luyện:

\[
(\neg T_{t+1}\lor T_t\lor\mathrm{Train}_t)
\land(T_{t+1}\lor\neg T_t)
\land(T_{t+1}\lor\neg\mathrm{Train}_t).
\]

Cần tạo các clause chuyển trạng thái **cho từng bước** \(t=0,1\), cộng với điều kiện đầu, mục tiêu, tiền điều kiện và loại trừ hành động. Nếu chỉ ghi \(\mathrm{Train}_t\Rightarrow T_{t+1}\) mà bỏ chiều ngược, solver có thể cho \(T_{t+1}=True\) dù không có bước huấn luyện nào; đó là **hiệu ứng tự xuất hiện** do thiếu ràng buộc.

### 8.3. Kiểm tra độ dài kế hoạch

Với \(H=1\), bài toán **UNSAT**: \(R_0=False\) khiến \(\mathrm{Train}_0\) không hợp lệ, còn một bước `Setup0` không thể làm \(T_1=True\).

Với \(H=2\), một kế hoạch hợp lệ là:

| Bước | Trạng thái trước hành động | Hành động | Trạng thái sau hành động |
| --- | --- | --- | --- |
| \(t=0\) | \(R_0=False, T_0=False\) | \(\mathrm{Setup}_0\) | \(R_1=True, T_1=False\) |
| \(t=1\) | \(R_1=True, T_1=False\) | \(\mathrm{Train}_1\) | \(R_2=True, T_2=True\) |

Vì \(T_2=True\), bài toán **SAT**. Có thể tìm chân trời nhỏ nhất bằng cách thử \(H=0,1,2,\ldots\) cho tới khi gặp SAT, miễn là đặc tả thời gian và mục tiêu được giữ nhất quán. Việc **một công thức SAT tại chân trời cố định** không tự chứng minh kế hoạch tối ưu về thời gian thực, năng lượng hoặc chi phí hành động.

### 8.4. Lập kế hoạch thực tế cần thêm gì?

Một dự án AI/ML thật có thể cần những ràng buộc như:

- **Phụ thuộc:** chỉ đánh giá mô hình sau khi có tập kiểm tra độc lập và mô hình đã huấn luyện.
- **Tài nguyên:** chỉ một công việc có thể chiếm GPU tại một thời điểm.
- **Thứ tự:** không dùng kết quả của bước sau làm đặc trưng cho bước trước.
- **Loại trừ:** không đồng thời sửa dữ liệu nguồn và chạy huấn luyện trên bản dữ liệu đó.
- **Tính bền vững của trạng thái:** dữ liệu hoặc môi trường có thể bị thu hồi, gây hiệu ứng xóa chứ không chỉ thêm trạng thái True.

Khi bổ sung các yếu tố trên, phải viết đầy đủ **tiền điều kiện, hiệu ứng thêm/xóa và các quy tắc duy trì**. Nếu số học liên tục, lịch có thời lượng biến đổi hoặc nguồn lực phức tạp chi phối bài toán, đôi khi **SMT, constraint programming hoặc tối ưu hóa số nguyên** phù hợp hơn SAT Boolean thuần.

## 9. SAT khác CSP, SMT, tìm kiếm trạng thái và học máy ở đâu?

| Phương pháp | Biểu diễn | Phù hợp với | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| **SAT** | Biến Boolean, clause CNF | Điều kiện logic, cấu hình, kế hoạch hữu hạn | Chỉ kiểm tra tính thỏa mãn nếu không bổ sung tối ưu |
| **CSP** | Biến có miền giá trị và ràng buộc | Xếp lịch, phân công, lựa chọn từ nhiều giá trị | Có thể mã hóa sang SAT nhưng sẽ thay đổi kích thước mô hình |
| **SMT** | Logic kết hợp lý thuyết như số nguyên, số thực, bit-vector, mảng | Điều kiện số học và cấu trúc dữ liệu phức tạp | Khả năng giải phụ thuộc lý thuyết và biểu thức |
| **BFS/A*/tìm kiếm trạng thái** | Trạng thái, hành động, chi phí, thứ tự mở rộng | Tìm đường, chuỗi hành động, tìm lời giải theo heuristic | Đòi hỏi quản lý lặp và không gian trạng thái |
| **MaxSAT / tối ưu hóa ràng buộc** | Ràng buộc cứng cùng mục tiêu hoặc clause mềm | Muốn tối ưu sở thích, số vi phạm hoặc chi phí | Phải nêu đúng hàm mục tiêu và mức ưu tiên |
| **Machine Learning** | Mô hình học quan hệ từ dữ liệu | Dự đoán chi phí, phân loại tình huống, suy ra quy luật chưa biết | Đầu ra có sai số và không tự bảo đảm ràng buộc cứng |

Chúng có thể kết hợp: ML ước lượng thời gian hoàn thành học phần, SAT kiểm tra xem những học phần được chọn có thỏa tiên quyết và tài nguyên, còn một bộ tối ưu hóa có thể tìm phương án có **tổng thời gian dự đoán nhỏ nhất**. Nhưng nếu thời gian do ML dự đoán bị sai, nghiệm tối ưu trên số liệu dự đoán vẫn có thể không tối ưu ngoài thực tế.

## 10. Quy trình thực hành mô hình hóa SAT

1. **Xác định quyết định cần đưa ra.** Có bao nhiêu biến? Mỗi biến mang ý nghĩa True/False cụ thể nào?
2. **Ghi yêu cầu nghiệp vụ độc lập.** Tách điều kiện cứng, sở thích, số lượng và mục tiêu thực sự cần tối ưu.
3. **Dịch thành logic.** Đặc biệt kiểm tra chính xác các từ “ít nhất”, “nhiều nhất”, “chính xác”, “nếu” và “chỉ khi”.
4. **Chuyển về CNF.** Có thể dùng biến phụ với quy trình giữ nguyên tính SAT/UNSAT; phải lưu ánh xạ biến khi xuất DIMACS.
5. **Chạy solver và giải mã model.** Với SAT, đối chiếu từng điều kiện nghiệp vụ ban đầu; không chỉ nhìn vào thông báo SAT.
6. **Phân tích UNSAT.** Tìm nhóm clause gây xung đột, kiểm tra giả định, thiếu lựa chọn hoặc hạn chế quá mạnh.
7. **Thử ca biên.** Ví dụ không có lựa chọn nào, mọi lựa chọn cùng True, mâu thuẫn tiên quyết, chân trời kế hoạch bằng 0 hoặc 1.
8. **Đánh giá quy mô và khả năng giải.** Đếm biến, clause, loại ràng buộc, giới hạn thời gian/bộ nhớ và trường hợp UNKNOWN.
9. **Kiểm tra mục tiêu tối ưu riêng.** SAT cho biết có nghiệm; cần MaxSAT hoặc phương pháp khác nếu muốn nghiệm tốt nhất theo tiêu chí.

Trong môi trường cộng tác, nên duy trì **bảng ánh xạ từ từng nhóm clause tới yêu cầu nguồn**. Khi người dùng đổi quy tắc, việc tìm và cập nhật các clause liên quan sẽ dễ kiểm chứng hơn.

### “Đúng với mô hình” không đồng nghĩa “đúng với nghiệp vụ”

Một SAT solver có thể giải chính xác một công thức **sai hoặc thiếu điều kiện**. Ví dụ, nếu quên \(\neg S\lor R\) trong bài toán học phần, bộ giải có thể cho phép chọn Search dù không chọn Reasoning: đây là **under-constrained**.

Nếu tự thêm điều kiện \(P\Rightarrow M\) trong khi yêu cầu chỉ có \(M\Rightarrow P\), mô hình sẽ cấm học Python mà không chọn ML: đây là **over-constrained**.

Do đó, cần kiểm tra mô hình bằng **những trường hợp hợp lệ và không hợp lệ đã biết trước**, không chỉ bằng việc solver chạy thành công.

## 11. Các lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhầm “A hoặc B” với “đúng một” | Solver có thể chọn cả hai | Thêm clause loại trừ hoặc mã hóa cardinality |
| Đảo chiều kéo theo | Bắt buộc một điều kiện mà nghiệp vụ không yêu cầu | Kiểm tra bảng chân trị của \(A\Rightarrow B\) |
| Quên một chiều của tương đương | Tự xuất hiện một trạng thái/hiệu ứng | Mã hóa đủ hai chiều của \(\Leftrightarrow\) |
| Quên giới hạn tài nguyên | Kế hoạch thực thi hai hành động xung đột | Thêm ràng buộc *mutex* hoặc cardinality |
| Đánh sai ánh xạ biến DIMACS | Model giải mã không tương ứng nghiệp vụ | Lưu bảng ánh xạ nhất quán |
| Xem SAT là tối ưu | Chọn lời giải hợp lệ nhưng quá đắt | Mã hóa mục tiêu bằng MaxSAT hoặc solver tối ưu |
| Xem UNSAT là không có cách làm nào | Bỏ qua khả năng nới quy định | Phân tích clause gây mâu thuẫn và điều kiện có thể thay |
| Xem timeout/UNKNOWN là UNSAT | Báo sai tính bất khả thi | Phân biệt chính xác trạng thái solver |
| Thiếu *frame axioms* trong planning | Trạng thái thay đổi khi không có hành động | Bổ sung quy tắc chuyển trạng thái đầy đủ |
| Dùng biến không có thời điểm cho hành động nhiều bước | Hành động có thể diễn ra sai thứ tự | Dùng biến theo chỉ số \(t\), tiền điều kiện và hiệu ứng |

## 12. Bài tập tự đánh giá

### Bài tập 1 — Dịch phát biểu thành CNF

Ba chức năng được ký hiệu:

- \(X\): bật dự đoán.
- \(Y\): bật ghi nhật ký.
- \(Z\): bật giải thích kết quả.

Các yêu cầu:

1. Bật dự đoán thì phải bật ghi nhật ký.
2. Bật **ít nhất một** trong dự đoán và giải thích.
3. **Không** bật đồng thời dự đoán và giải thích.
4. Trong cấu hình thử nghiệm này, giải thích bị tắt.

Hãy viết CNF, tìm một phép gán thỏa mãn nếu có, rồi thêm yêu cầu **cấm ghi nhật ký** và xác định lại SAT/UNSAT.

### Bài tập 2 — Chọn đúng một

Hệ thống phải chọn **đúng một** trong các lựa chọn \(A,B,C\), đồng thời có điều kiện \(A\Rightarrow B\) và \(\neg C\). Hãy:

1. Viết CNF cho “đúng một” trong ba biến.
2. Tìm lựa chọn còn hợp lệ.
3. Giải thích tại sao \(A\Rightarrow B\) khiến phương án A không thể được chọn dưới điều kiện “đúng một”.

### Bài tập 3 — Bounded planning

Dùng bài toán Setup và Train ở mục 8:

1. Giải thích vì sao \(H=1\) là UNSAT.
2. Liệt kê hành động tại \(t=0,1\) để đạt đích khi \(H=2\).
3. Đổi \(T_{t+1}\Leftrightarrow(T_t\lor\mathrm{Train}_t)\) sang ba clause CNF.
4. Giải thích điều gì xảy ra nếu chỉ ghi \(\mathrm{Train}_t\Rightarrow T_{t+1}\) mà thiếu điều kiện khác.

### Bài tập 4 — Mâu thuẫn tiên quyết

Cho công thức:

\[
A\land(A\Rightarrow B)\land(B\Rightarrow C)\land\neg C.
\]

Hãy xác định SAT/UNSAT, chỉ ra chuỗi suy luận và đề xuất **một điều kiện có thể điều chỉnh** để bài toán mới là SAT.

### Gợi ý tự đối chiếu

**Bài 1:** CNF là:

\[
(\neg X\lor Y)\land(X\lor Z)
\land(\neg X\lor\neg Z)\land\neg Z.
\]

Vì \(Z=False\), phải có \(X=True\) và tiếp tục \(Y=True\). Vậy SAT với \((X,Y,Z)=(True,True,False)\). Thêm \(\neg Y\) làm công thức **UNSAT** do xung đột với \(X\Rightarrow Y\).

**Bài 2:** Ít nhất một: \((A\lor B\lor C)\). Nhiều nhất một: \((\neg A\lor\neg B)\land(\neg A\lor\neg C)\land(\neg B\lor\neg C)\). Thêm \((\neg A\lor B)\land\neg C\). Nếu \(A=True\) thì \(B=True\), mâu thuẫn ràng buộc nhiều nhất một. Do đó \(A=False\), \(C=False\), **chỉ \(B=True\)**.

**Bài 3:** Vì \(R_0=False\), hành động \(\mathrm{Train}_0\) bị cấm. Chạy \(\mathrm{Setup}_0\) chưa thể tạo \(T_1=True\), nên \(H=1\) UNSAT. Với \(H=2\), chọn \(\mathrm{Setup}_0\), rồi \(\mathrm{Train}_1\). Ba clause:

\[
(\neg T_{t+1}\lor T_t\lor\mathrm{Train}_t)
\land(T_{t+1}\lor\neg T_t)
\land(T_{t+1}\lor\neg\mathrm{Train}_t).
\]

Nếu chỉ có \(\mathrm{Train}_t\Rightarrow T_{t+1}\), solver có thể gán \(T_{t+1}=True\) khi cả \(T_t\) và \(\mathrm{Train}_t\) đều False, tức **kết quả xuất hiện không có nguyên nhân**.

**Bài 4:** **UNSAT:** \(A\Rightarrow B\Rightarrow C\) buộc \(C=True\), nhưng \(\neg C\) buộc \(C=False\). Nếu cho phép bỏ điều kiện **bắt buộc A**, có nghiệm \(A=B=C=False\) với ba điều kiện còn lại. Hoặc nếu được phép bỏ cấm C, chọn cả ba biến True.

## 13. Ghi nhớ khi áp dụng SAT

Một bài toán SAT được xây dựng đúng cần:

1. **Biến rõ nghĩa:** mỗi quyết định có định nghĩa True/False cụ thể.
2. **Ràng buộc đầy đủ:** các điều kiện tiên quyết, loại trừ, số lượng và mục tiêu được biểu diễn chính xác.
3. **CNF nhất quán:** phép biến đổi logic hoặc mã hóa biến phụ giữ đúng tính SAT/UNSAT.
4. **Giải thích được kết quả:** SAT có model để kiểm tra; UNSAT cần xác định nhóm điều kiện mâu thuẫn; UNKNOWN không có kết luận.
5. **Lập kế hoạch đúng thời gian:** có biến trạng thái/hành động theo bước, tiền điều kiện, hiệu ứng, quy tắc duy trì và mục tiêu cuối.
6. **Không nhầm khả thi với tối ưu:** muốn ít bước, ít thời gian hoặc ít chi phí phải mô hình hóa và giải thêm mục tiêu đó.

SAT hỗ trợ **suy luận về những luật đã biết**, trong khi học máy có thể hỗ trợ **ước lượng những đại lượng chưa biết**. Kết hợp đúng hai khả năng giúp hệ thống AI tìm được phương án thỏa các điều kiện đã định nghĩa và đánh giá được tác động của dự đoán. Tuy nhiên, chất lượng của lời giải luôn phụ thuộc vào **sự chính xác và đầy đủ của mô hình hóa bài toán thực tế**.
