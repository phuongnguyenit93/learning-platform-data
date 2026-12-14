# Kết quả thỏa mãn, không thỏa mãn hoặc chưa xác định

## Mục tiêu học tập

Trong **thực thi ký hiệu** (*symbolic execution*), công cụ không cần chọn ngay một giá trị cụ thể cho mọi đầu vào. Thay vào đó, nó biểu diễn đầu vào bằng **biến ký hiệu**, đi qua các nhánh chương trình và tích lũy những ràng buộc mô tả khi nào một đường đi có thể xảy ra. Các ràng buộc này thường được gửi tới bộ giải **SAT/SMT** để hỏi liệu có giá trị đầu vào nào đáp ứng chúng hay không.

Ba kết quả đặc biệt quan trọng là:

- **Thỏa mãn — `SAT` (*satisfiable*)**: tồn tại ít nhất một phép gán giá trị làm các ràng buộc trong truy vấn đúng.
- **Không thỏa mãn — `UNSAT` (*unsatisfiable*)**: không tồn tại phép gán nào đáp ứng đồng thời các ràng buộc của truy vấn.
- **Chưa xác định — `UNKNOWN` (*unknown*)**: bộ giải chưa đưa ra được kết luận SAT hoặc UNSAT cho truy vấn đó.

Sau bài học, bạn có thể đọc ba kết quả trong đúng **ngữ cảnh đường đi, thuộc tính và mô hình ngữ nghĩa Java**, không nhầm `SAT` với “chương trình đã đúng” hoặc `UNSAT` với “toàn bộ ứng dụng không có lỗi”. Bạn cũng sẽ biết cách suy ra phản ví dụ, nhận diện giới hạn mô hình và dùng kết quả để kiểm thử, xử lý cảnh báo trong IDE, build, CI.

Bài thuộc chương **Thực thi ký hiệu** của học phần phân tích tĩnh mã nguồn và bytecode Java. Trọng tâm là ý nghĩa của kết quả giải ràng buộc; đây là kiến thức nền để phân tích lỗi số học, tham chiếu `null`, điều kiện bảo mật và các thuộc tính khác.

## 1. Từ một đường thực thi đến công thức logic

Xét hàm Java:

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes < 0) {
        throw new IllegalArgumentException("negative boxes");
    }
    return units / boxes;
}
```

Hàm biên dịch thành công nhưng vẫn có nguy cơ chia cho 0. Nếu chạy trực tiếp, một ca đầu vào như `(units = 12, boxes = 3)` chỉ kiểm tra một tình huống. Thực thi ký hiệu đặt:

```text
units = U
boxes = B
```

Ở đây `U` và `B` là những giá trị **ký hiệu** mang miền `int` Java. Công cụ theo dõi hai nhánh:

| Đường đi | Điều kiện đường đi (*path condition*, ký hiệu `PC`) | Hành vi |
| --- | --- | --- |
| Nhánh ném ngoại lệ | `B < 0` | Ném `IllegalArgumentException` |
| Nhánh tiếp tục đến phép chia | `B >= 0` | Đánh giá `U / B` |

Muốn kiểm tra **nguy cơ chia cho 0** trên nhánh tiếp tục, công cụ cần giải:

```text
PC ∧ điều_kiện_gây_lỗi
(B >= 0) ∧ (B == 0)
```

Truy vấn này **thỏa mãn** với `B = 0`. Như vậy, ta đã tìm được điều kiện đầu vào để tới phép chia với mẫu số 0; `U` có thể là bất kỳ giá trị `int` nào.

Điều cần ghi nhớ là **kết quả SAT hay UNSAT luôn thuộc về một công thức cụ thể**, không phải một nhãn tuyệt đối gắn cho toàn bộ phương thức.

### 1.1. Các thành phần của trạng thái ký hiệu

Một trạng thái thực thi ký hiệu thường mang:

- **Vị trí lệnh** (*program counter*): câu lệnh hoặc bytecode sắp xét.
- **Môi trường ký hiệu**: ánh xạ biến/slot sang hằng, biến ký hiệu hoặc biểu thức như `B + 1`.
- **Điều kiện đường đi `PC`**: tập ràng buộc phải cùng đúng để đi theo các nhánh đã chọn.
- **Trạng thái heap, mảng, ngoại lệ**: mô hình các đối tượng và thao tác cần thiết cho tính chất đang kiểm tra.

Ví dụ, nếu code có `int adjusted = boxes + 1;` thì công cụ có thể lưu `adjusted = B + 1` thay vì chọn một giá trị cụ thể. Khi gặp `if (adjusted == 0)`, nó thêm điều kiện tương ứng cho nhánh đúng.

### 1.2. Cây đường đi

```mermaid
flowchart TD
    E["Entry: units = U, boxes = B"] --> C{"boxes < 0 ?"}
    C -->|"Đúng: B < 0"| T["Ném IllegalArgumentException"]
    C -->|"Sai: B >= 0"| D{"Có thể có B == 0?"}
    D -->|"SAT"| W["Phản ví dụ: B = 0"]
    D -->|"UNSAT"| S["Không có đầu vào gây chia cho 0 trên đường này"]
    D -->|"UNKNOWN"| U["Chưa kết luận; cần xử lý giới hạn"]
```

Sơ đồ là luồng **đặt câu hỏi cho bộ giải**. Với mã hiện tại, câu hỏi ở nút D nhận kết quả SAT. Sau khi đổi guard thành `boxes <= 0`, chính câu hỏi đó trở thành UNSAT trên đường bình thường.

## 2. SAT là gì: tồn tại ít nhất một mô hình thỏa ràng buộc

Một công thức `Φ` là **SAT** khi tồn tại phép gán cho các biến của nó sao cho `Φ` đúng:

```text
SAT(Φ)  ⇔  tồn tại một phép gán M: M thỏa Φ
```

Bộ giải thường có thể trả về một **model** (*mô hình nghiệm*): các giá trị của biến, mảng, hàm hoặc biểu thức đủ để đáp ứng ràng buộc, tùy khả năng và cấu hình solver.

Ví dụ:

```text
Φ = (x >= 0) ∧ (x < 5) ∧ (x == 3)
Kết quả: SAT
Một nghiệm: x = 3
```

Truy vấn không nhất thiết chỉ có một nghiệm:

```text
Φ = (x > 0) ∧ (x < 5)
Kết quả: SAT
Các nghiệm số nguyên: x = 1, 2, 3, 4
```

Solver chỉ cần chứng minh **có ít nhất một nghiệm**; nó không bắt buộc liệt kê mọi nghiệm.

### 2.1. SAT của điều kiện gây lỗi có thể tạo phản ví dụ

Quay lại phương thức `unitsPerBox`. Nếu gửi `B >= 0 ∧ B == 0`, solver tìm được `B = 0`. Ta có thể viết kiểm thử hồi quy để xác nhận lỗi:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BoxTest {
    @Test
    void zeroBoxesCausesArithmeticException() {
        assertThrows(ArithmeticException.class,
                () -> unitsPerBox(12, 0));
    }

    static int unitsPerBox(int units, int boxes) {
        if (boxes < 0) {
            throw new IllegalArgumentException("negative boxes");
        }
        return units / boxes;
    }
}
```

Test ở đây **tái hiện lỗi của phiên bản ban đầu**, không biểu thị hành vi mong muốn cuối cùng. Sau khi sửa guard thành `boxes <= 0`, nên đổi test thành kỳ vọng phù hợp hợp đồng, ví dụ `IllegalArgumentException` cho `boxes = 0`.

### 2.2. SAT chưa luôn có nghĩa lỗi runtime thực

Cần phân biệt hai mệnh đề:

1. **Ràng buộc được mã hóa là SAT**: tồn tại nghiệm trong **mô hình logic đang giải**.
2. **Ứng dụng có lỗi thực có thể tái hiện**: nghiệm đó tương ứng đầu vào hợp lệ, đường chạy khả thi và cách mô hình hóa Java/thư viện là đủ chính xác.

Nếu mô hình xấp xỉ quá rộng, không xét đúng alias, ngoại lệ, string API hoặc điều kiện của môi trường, nghiệm của solver có thể biểu diễn một **đường đi không khả thi** trên JVM thực. Khi đó cảnh báo có thể là *false positive*.

Với trường hợp chia cho 0 vừa nêu, `boxes = 0` là một đầu vào Java thực và đường đi rất đơn giản, nên việc xác nhận dễ dàng. Với nhiều lời gọi liên hàm hoặc dữ liệu mạng, cần đánh giá mô hình kỹ hơn.

### 2.3. SAT trong kiểm tra thuộc tính có thể là tín hiệu tốt hoặc xấu

Nếu hỏi `PC ∧ badCondition` và nhận SAT thì có **đường vi phạm tiềm năng**. Nhưng nếu hỏi `PC ∧ desiredCondition`, SAT chỉ nói có **ít nhất một đường thỏa điều mong muốn**; nó **không** chứng minh mọi đường đều tốt.

Ví dụ, công thức `x >= 0` là SAT nhưng không chứng minh mọi đầu vào `int` đều không âm. **Đọc câu truy vấn trước, đọc kết quả sau.**

## 3. UNSAT là gì: không có nghiệm cho toàn bộ ràng buộc

Một công thức `Φ` là **UNSAT** khi không có phép gán nào khiến tất cả ràng buộc đồng thời đúng:

```text
UNSAT(Φ)  ⇔  không tồn tại M: M thỏa Φ
```

Ví dụ:

```text
Φ = (x > 10) ∧ (x < 5)
Kết quả: UNSAT
```

Không có số nguyên nào vừa lớn hơn 10 vừa nhỏ hơn 5.

### 3.1. Sửa guard và chứng minh không chia cho 0 trên đường bình thường

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes <= 0) {
        throw new IllegalArgumentException("boxes must be positive");
    }
    return units / boxes;
}
```

Đường đến phép chia có điều kiện `B > 0`. Câu hỏi về chia cho 0 là:

```text
PC ∧ badCondition
(B > 0) ∧ (B == 0)
Kết quả: UNSAT
```

Với ngữ nghĩa số nguyên Java và giả thiết đường đi nêu trên, ta kết luận: **không có đầu vào nào tới phép chia này theo luồng bình thường mà `boxes == 0`**.

Nhưng đừng diễn giải quá rộng:

- UNSAT chỉ chứng minh **không có nghiệm cho công thức đã mã hóa**.
- Nó không tự chứng minh **kết quả chia nguyên đúng nghiệp vụ**, ví dụ quy tắc làm tròn, giới hạn số lượng hay quyền truy cập.
- Nó không chứng minh toàn bộ ứng dụng an toàn nếu còn các phương thức hoặc đường đi **chưa được phân tích**.
- Nếu mô hình bỏ sót ngoại lệ, thư viện hoặc nhánh quan trọng, kết luận chỉ có giá trị **trong phạm vi mô hình đó**.

### 3.2. UNSAT của một đường đi không đồng nghĩa UNSAT của toàn bộ chương trình

Giả sử có hai nhánh, mỗi nhánh dẫn đến một phép chia. Đường thứ nhất có `PC₁`, đường thứ hai có `PC₂`. Nếu muốn tìm **bất kỳ** đường nào gây chia cho 0, cần xét:

```text
(PC₁ ∧ bad₁) ∨ (PC₂ ∧ bad₂)
```

Hoặc giải riêng từng đường và tổng hợp đầy đủ. Nếu nhánh thứ nhất UNSAT nhưng nhánh thứ hai SAT, chương trình vẫn có đường gây lỗi.

**Kết luận “không có lỗi loại X” chỉ có cơ sở khi tất cả đường/trạng thái liên quan đã được bao phủ theo một cách đầy đủ và sound**, không phải sau một truy vấn UNSAT đơn lẻ.

### 3.3. Dạng kiểm chứng: tìm phản ví dụ cho mệnh đề cần đúng

Gọi `P` là điều kiện để tới điểm kiểm tra và `Q` là thuộc tính cần đúng tại đó. Truy vấn kiểm chứng thường là:

```text
P ∧ ¬Q
```

Diễn giải:

| Kết quả của `P ∧ ¬Q` | Ý nghĩa hợp lệ |
| --- | --- |
| **SAT** | Có nghiệm của mô hình khiến thuộc tính `Q` bị vi phạm; kiểm tra nghiệm có thể tái hiện trên chương trình không |
| **UNSAT** | Không tồn tại trạng thái vi phạm `Q` trong phạm vi `P` **đã mô hình hóa**; nếu bao phủ và ngữ nghĩa sound thì có thể chứng minh `Q` trong phạm vi đó |
| **UNKNOWN** | Chưa thể kết luận có hay không trạng thái vi phạm từ truy vấn này |

Đây là bảng quan trọng nhất khi đọc công cụ thực thi ký hiệu dùng để tìm lỗi.

## 4. UNKNOWN là gì: bộ giải chưa đưa ra được kết luận

**UNKNOWN** không có nghĩa công thức “nửa đúng nửa sai”. Trong logic cổ điển, một công thức cụ thể có hoặc không có nghiệm. `UNKNOWN` là **trạng thái của quá trình giải**: solver hoặc công cụ chưa xác định được kết quả theo khả năng, thời gian hay lý thuyết được hỗ trợ.

Các nguyên nhân thường gặp:

- **Timeout** hoặc hết ngân sách CPU/bộ nhớ.
- **Lý thuyết hoặc phép toán không được hỗ trợ đầy đủ**: ví dụ công cụ chỉ xử lý một phần mô hình chuỗi, số thực phi tuyến hoặc hàm ngoài.
- **Giới hạn về heuristic/thuật toán** đối với một lớp công thức khó.
- **Độ phức tạp quá lớn** khi ràng buộc đi qua nhiều nhánh, vòng lặp, mảng hoặc đối tượng.
- **Giới hạn phân tích do công cụ bao ngoài**: đôi khi executor đánh dấu *incomplete*, *timeout* hoặc *unknown* vì không thể xây dựng/duyệt thêm đường đi, dù solver cho các truy vấn đã gửi vẫn trả SAT/UNSAT.

Điểm cuối phải đặc biệt chú ý: **UNKNOWN của solver** và **chưa hoàn thành bao phủ đường đi của symbolic executor** là hai tình huống khác nhau, dù UI có thể hiển thị gần giống.

### 4.1. Ví dụ giả định

```text
Truy vấn: các ràng buộc rất lớn, dùng lý thuyết khó
Solver chạy tới giới hạn 2 giây
Kết quả: UNKNOWN (reason: timeout)
```

**Không suy luận** rằng “không tìm thấy đầu vào lỗi nên không có lỗi”. Trạng thái đúng là “chưa kết luận”.

Một truy vấn tương tự có thể cho SAT hoặc UNSAT nếu đổi solver, cấp thêm ngân sách hoặc xây dựng mô hình hiệu quả hơn. Việc cải thiện điều kiện giải **không tự đảm bảo** kết quả sẽ thay đổi: có lớp bài toán không thể giải tổng quát theo cách quyết định hoàn chỉnh.

### 4.2. Phải xử lý UNKNOWN như thế nào?

1. Xem **lý do** nếu solver cung cấp: timeout, unsupported operation, resource exhaustion...
2. Xác nhận câu truy vấn thực sự biểu diễn thuộc tính đang kiểm tra.
3. Giảm phạm vi: một phương thức, đường đi ngắn hơn, giả thiết đầu vào có căn cứ.
4. Cân nhắc tăng ngân sách hoặc đổi chiến lược/solver phù hợp.
5. Nếu không thể giải, ghi rõ **chưa có chứng minh**, không đưa đường đó vào nhóm “đã an toàn”.
6. Bổ sung kiểm thử, quan sát runtime và code review theo mức rủi ro, nhưng không mô tả chúng là chứng minh tương đương.

Có solver cho phép lấy thêm thông tin trong một số trường hợp UNKNOWN, nhưng **không được giả định `get-model` sau UNKNOWN luôn trả được nghiệm hợp lệ**.

## 5. SAT/UNSAT/UNKNOWN là kết quả của truy vấn, không phải trạng thái tổng quát của ứng dụng

Bảng sau tổng hợp những ngộ nhận phổ biến:

| Phát biểu | Đúng hay sai? | Cách hiểu phù hợp |
| --- | --- | --- |
| “Solver trả SAT nghĩa là chương trình đúng.” | **Sai** | SAT chỉ cho biết công thức đang hỏi có nghiệm |
| “Solver trả SAT với điều kiện lỗi nghĩa là đã có lỗi runtime.” | **Chưa chắc** | Cần kiểm tra phản ví dụ, phạm vi, giả thiết và sự trung thực của mô hình |
| “Solver trả UNSAT với `PC ∧ bad` là không thể xảy ra lỗi trên đường đó.” | **Đúng có điều kiện** | Trong ngữ nghĩa đã mã hóa, lỗi không thể xảy ra trên đường đó |
| “Một nhánh UNSAT thì toàn chương trình an toàn.” | **Sai** | Phải bao phủ các nhánh/đường liên quan khác |
| “UNKNOWN nghĩa là chương trình không an toàn.” | **Sai** | Chưa đủ thông tin để kết luận an toàn hay không an toàn |
| “UNKNOWN nghĩa là không có lỗi nào được tìm thấy.” | **Không phải kết luận an toàn** | Có thể thiếu tài nguyên, thiếu mô hình hoặc chưa hoàn thành phân tích |
| “Tất cả truy vấn đã chạy đều UNSAT, vậy toàn bộ chương trình an toàn.” | **Chưa chắc** | Cần chứng minh các truy vấn bao phủ đầy đủ tất cả hành vi cần kiểm tra |
| “Một SAT khả thi với đầu vào tái hiện lỗi có giá trị hơn cảnh báo suy đoán.” | **Thường đúng khi mục tiêu là tìm lỗi** | Có thể tạo test hồi quy và kiểm tra sửa lỗi |

Một báo cáo có chất lượng nên nêu **loại truy vấn, đường đi, giả thiết, kết quả và trạng thái bao phủ**, thay vì chỉ ghi ba chữ SAT/UNSAT/UNKNOWN.

## 6. Từng bước tính đường đi ký hiệu trên Java

Xét phương thức:

```java
static int discountPerItem(int totalDiscount, int itemCount) {
    if (itemCount < 0) {
        throw new IllegalArgumentException("negative itemCount");
    }

    int adjustedCount = itemCount + 1;

    if (adjustedCount == 1) {
        return 0;
    }

    return totalDiscount / (adjustedCount - 1);
}
```

Đặt:

```text
totalDiscount = T
itemCount     = N
```

Để tập trung vào công thức, ta xét `int` Java đúng ngữ nghĩa với biểu thức trên, đặc biệt phép cộng và trừ dùng 32-bit signed semantics. Không được tự động thay chúng bằng số nguyên toán học không giới hạn.

### 6.1. Nhánh thứ nhất

```text
N < 0
```

Nếu đúng, phương thức ném `IllegalArgumentException` trước mọi phép chia.

### 6.2. Đường tiếp tục sau guard

```text
PC₁: N >= 0
adjustedCount = N + 1   (phép toán int Java)
```

Với `N == Integer.MAX_VALUE`, phép cộng `int` tràn, nên `adjustedCount` có thể là `Integer.MIN_VALUE`. Đây là chi tiết cần có trong mô hình bit-vector.

### 6.3. Nhánh trả về sớm

```text
PC₂: N >= 0 ∧ (adjustedCount == 1)
```

Với `N = 0`, `adjustedCount = 1` và hàm trả về 0. Truy vấn `PC₂ ∧ (N == 0)` là SAT.

### 6.4. Nhánh đến phép chia

```text
PC₃: N >= 0 ∧ (adjustedCount != 1)
denominator = adjustedCount - 1  (phép toán int Java)
bad: denominator == 0
```

Do phép cộng/trừ đối xứng modulo 2³², `(N + 1) - 1 == N` trên `int`; điều kiện `denominator == 0` buộc `N == 0`. Nhưng `N == 0` khiến `adjustedCount == 1` và đi vào nhánh trả về sớm, trái với `PC₃`.

Vì vậy:

```text
PC₃ ∧ bad
= (N >= 0) ∧ (N + 1 != 1) ∧ ((N + 1) - 1 == 0)
= UNSAT theo phép toán bit-vector 32-bit
```

**Kết luận đúng:** không có đường từ entry tới **phép chia này** với mẫu số 0 theo luồng điều khiển và ngữ nghĩa đã mã hóa. Điều này không chứng minh tổng giá chiết khấu được phân bổ đúng theo yêu cầu kinh doanh.

### 6.5. Hình cây nhánh minh họa

```mermaid
flowchart TD
    A["N là int ký hiệu"] --> B{"N < 0?"}
    B -->|"Có"| E1["Exception: IllegalArgumentException"]
    B -->|"Không"| C["adjusted = N + 1 (int)"]
    C --> D{"adjusted == 1?"}
    D -->|"Có"| R0["return 0"]
    D -->|"Không"| Q["Kiểm tra adjusted - 1 == 0"]
    Q --> U["UNSAT trên đường tới phép chia"]
```

Tính tay với một số trường hợp có thể xác nhận trực giác:

| `N` | `adjustedCount` | Nhánh | Phép chia có xảy ra với mẫu số 0 không? |
| --- | --- | --- | --- |
| -1 | Không tính | Ném ngoại lệ ngay | Không |
| 0 | 1 | Trả về 0 | Không |
| 1 | 2 | Chia cho 1 | Không |
| 5 | 6 | Chia cho 5 | Không |
| `Integer.MAX_VALUE` | `Integer.MIN_VALUE` do tràn `int` | Chia cho `Integer.MAX_VALUE` | Không |

Ví dụ này cho thấy **UNSAT có thể vẫn đúng khi phải mô hình hóa overflow**, nhưng kết luận phải xuất phát từ ngữ nghĩa thực của Java chứ không chỉ từ biến đổi đại số trên số nguyên vô hạn.

## 7. SAT/SMT solver thường giải công thức gì?

**SAT** cổ điển giải tính thỏa mãn của công thức mệnh đề. **SMT** (*Satisfiability Modulo Theories*) mở rộng khả năng diễn đạt bằng những lý thuyết như:

- **Bit-vector**: số nguyên độ rộng cố định, phù hợp mô hình `int` và `long` ở mức bit.
- **Integer/real arithmetic**: số nguyên toán học hoặc số thực, cần chọn đúng khi mô hình hóa Java.
- **Arrays**: mô tả phép đọc/ghi mảng ở mức logic.
- **Strings**, **uninterpreted functions**, các cấu trúc dữ liệu khác: khả năng và mức độ hoàn thiện tùy solver.

Đối với Java, chọn lý thuyết phù hợp rất quan trọng. `int` là số nguyên có dấu 32-bit, `long` có dấu 64-bit; số thực dấu phẩy động có ngữ nghĩa IEEE 754 và trường hợp `NaN`, `Infinity`. Dùng số nguyên không giới hạn để mô hình một biểu thức `int` có thể làm sai kết luận khi có tràn.

### 7.1. Ví dụ SMT-LIB minh họa SAT

Đoạn dưới mô tả `boxes` dưới dạng bit-vector 32-bit, kiểm tra có giá trị không âm và bằng 0:

```lisp
(set-logic QF_BV)
(declare-const boxes (_ BitVec 32))
(assert (bvsge boxes (_ bv0 32)))
(assert (= boxes (_ bv0 32)))
(check-sat)
```

Kết quả kỳ vọng: **`sat`** với `boxes = 0`.

### 7.2. Ví dụ SMT-LIB minh họa UNSAT

Đổi điều kiện thành `boxes > 0`:

```lisp
(set-logic QF_BV)
(declare-const boxes (_ BitVec 32))
(assert (bvsgt boxes (_ bv0 32)))
(assert (= boxes (_ bv0 32)))
(check-sat)
```

Kết quả kỳ vọng: **`unsat`** vì bit-vector `boxes` không thể đồng thời lớn hơn 0 và bằng 0.

Hai đoạn là **ví dụ truy vấn độc lập**. Chúng minh họa đầu ra logic của solver, không biểu thị rằng đã chạy solver hoặc đã phân tích bất kỳ dự án Java cụ thể nào.

### 7.3. Model và unsat core

Khi truy vấn SAT, solver thường hỗ trợ lấy model nếu được bật và hỗ trợ bởi môi trường. Model có thể cung cấp **đầu vào ứng viên cho test**.

Khi UNSAT, một số solver có thể hỗ trợ **unsat core**: tập con các ràng buộc gắn nhãn hoặc được chỉ định tham gia tạo mâu thuẫn. Điều này giúp giải thích vì sao đường đi không khả thi, nhưng không phải solver nào hoặc cấu hình nào cũng trả cùng kiểu minh chứng.

Với UNKNOWN, không được tự động coi một model tạm thời hay unsat core là chứng cứ chắc chắn, trừ khi công cụ có cam kết cụ thể phù hợp.

## 8. Vòng lặp và bùng nổ đường đi: SAT/UNSAT chưa đủ để nói toàn bộ công việc xong

Thực thi ký hiệu có thể **fork** hai trạng thái khi gặp một `if`. Với `n` điều kiện độc lập, số tổ hợp đường đi có thể lên tới `2^n`. Vòng lặp còn tạo đường đi theo số lần lặp khác nhau, nên số trường hợp cần xét có thể rất lớn.

```java
static int sumUntil(int[] values, int stopAt) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        if (i == stopAt) {
            break;
        }
        sum += values[i];
    }
    return sum;
}
```

Để phân tích chính xác các đường đi, công cụ có thể phải xét kích thước mảng, chỉ số dừng, giá trị phần tử, số vòng lặp, khả năng tràn `int` và các trường hợp exception như `values == null`.

### 8.1. Các lý do phân tích không bao phủ hết

- Giới hạn số lần **unroll** vòng lặp hoặc độ sâu đệ quy.
- Giới hạn số đường đi, thời gian hoặc bộ nhớ.
- Mô hình **heap/alias** quá phức tạp; dữ liệu mảng, chuỗi hoặc reflection vượt khả năng.
- Lời gọi thư viện hoặc native method không được mô tả đầy đủ.
- Phân tích chỉ xét một số entry point hoặc các giả thiết đầu vào hẹp.

Ngay cả khi **mọi truy vấn được gửi** cho solver đều nhận SAT/UNSAT, symbolic executor vẫn có thể **bỏ dở các đường chưa khám phá**. Vì thế, luôn tách hai trường:

1. **Trạng thái truy vấn:** SAT, UNSAT hay UNKNOWN.
2. **Trạng thái bao phủ phân tích:** đã duyệt đầy đủ trong phạm vi/giới hạn đã công bố hay chưa.

Nếu các đường chưa xét có thể chứa lỗi, không được báo “đã chứng minh an toàn toàn chương trình”.

### 8.2. Bounded symbolic execution

Một số kỹ thuật chỉ xét tối đa `k` lần lặp hoặc độ sâu gọi hàm. Nếu mọi truy vấn vi phạm trong giới hạn ấy UNSAT, chỉ có thể kết luận **không tìm thấy vi phạm trong phạm vi được duyệt đến giới hạn k**, trừ khi có thêm chứng minh rằng giới hạn đó đã bao phủ mọi hành vi liên quan.

Một phản ví dụ SAT trong giới hạn k, sau khi được xác nhận với ngữ nghĩa thật, vẫn là bằng chứng giá trị của một lỗi. Ngược lại, thiếu phản ví dụ khi bị chặn độ sâu **không phải chứng minh** vắng mặt lỗi ngoài giới hạn.

### 8.3. Kết hợp diễn giải trừu tượng và thực thi ký hiệu

Diễn giải trừu tượng thường **gộp** nhiều trạng thái bằng miền như interval/nullness/taint. Thực thi ký hiệu thường giữ các điều kiện đường đi rõ hơn và yêu cầu solver kiểm tra khả thi. Hai kỹ thuật không loại trừ nhau: một analyzer có thể dùng khoảng giá trị để cắt bớt nhánh không khả thi, dùng SMT cho đường quan trọng, rồi tổng hợp kết quả qua CFG.

Đánh đổi là **độ chính xác, độ phủ, tốc độ và chi phí tài nguyên**; công cụ thực dụng thường chọn một cấu hình phù hợp mục tiêu thay vì kiểm chứng tổng quát mọi hành vi Java.

## 9. Cách đọc cảnh báo và phân biệt false positive/false negative

Một báo cáo có thể ghi “Possible division by zero”, “Null dereference”, “Potential SQL injection” hoặc “Assertion violation”. Kết quả SMT chỉ là một phần của câu chuyện.

| Tình huống | Nên hiểu thế nào? | Hành động |
| --- | --- | --- |
| `PC ∧ bad` trả SAT, có model đầu vào cụ thể | Có **ứng viên phản ví dụ** trong mô hình | Tái hiện trên Java, kiểm tra API/miền đầu vào, viết test hồi quy |
| `PC ∧ bad` trả UNSAT | Không có nghiệm vi phạm trên đường và công thức đang xét | Kiểm tra bao phủ, giả thiết, mô hình trước khi khẳng định rộng hơn |
| Solver trả UNKNOWN | Chưa giải quyết được truy vấn | Xem nguyên nhân, thu nhỏ hoặc thay đổi chiến lược, ghi trạng thái chưa kết luận |
| Một đường được đánh dấu **unexplored** | Chưa hề kiểm tra hết đường đó | Không suy từ kết quả các đường khác rằng nó an toàn |
| Model SAT nhưng không tái hiện trên JVM | Có thể do mô hình quá rộng, đường không khả thi hoặc môi trường khác | Kiểm tra giả thiết, alias, overflow, thư viện, ràng buộc bị thiếu |
| Không có cảnh báo do thiếu source/sink hoặc rule | Công cụ có thể bỏ sót lỗi | Kiểm tra cấu hình phân tích và bổ sung kiểm thử/review |

### 9.1. Ví dụ bảo mật: đầu vào tới SQL sink

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username='" + user + "'";
Statement st = connection.createStatement();
ResultSet rows = st.executeQuery(sql);
```

Một bộ phân tích bảo mật có thể theo dấu đầu vào chưa được tin cậy tới lệnh thực thi SQL. Nếu công cụ mã hóa điều kiện các nhánh và tìm được SAT cho một đường source → sink, điều đó cho biết có **đường dữ liệu khả thi theo mô hình**, chưa tự chứng minh mọi payload sẽ thực hiện thành công.

Biện pháp phòng ngừa thích hợp là **tham số hóa**:

```java
String sql = "SELECT id FROM accounts WHERE username = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, user);
    try (ResultSet rows = ps.executeQuery()) {
        // Xử lý kết quả.
    }
}
```

Phân tích ký hiệu không thay thế việc xác định đúng **source, sink, sanitizer, mô hình thư viện và yêu cầu bảo mật**. Công cụ thiếu mô hình có thể trả kết quả trông có vẻ “sạch” nhưng vẫn bỏ sót đường nguy hiểm.

### 9.2. False positive không nhất thiết do solver trả sai

Solver thường trả đúng với **công thức đã nhận** trong những lớp logic mà nó hỗ trợ và giải thành công. Cảnh báo giả có thể xuất hiện vì **công thức không phản ánh đủ ngữ nghĩa của chương trình**, ví dụ công cụ giả định một giá trị `null` khả thi dù hợp đồng đã được bảo đảm ở chỗ khác. Khi điều tra, hãy phân biệt lỗi mã hóa/mô hình với lỗi của thuật toán giải.

### 9.3. False negative không nhất thiết do solver bỏ sót SAT

Nếu symbolic executor **không tạo ra truy vấn** cho một nhánh, solver không có cơ hội phát hiện lỗi ở nhánh đó. Những vấn đề về giới hạn đường đi, mô hình thư viện và phạm vi phân tích có thể gây false negative ngay cả khi solver giải chính xác mọi truy vấn đã gửi.

Đừng kết luận chất lượng một hệ phân tích chỉ từ ba nhãn kết quả SAT/UNSAT/UNKNOWN mà bỏ qua **cách sinh công thức và mức độ bao phủ**.

## 10. Tích hợp quy trình làm việc Java: IDE, build, CI và kiểm thử

Không phải mọi bộ lint/analyzer Java đều chạy SMT hoặc thực thi ký hiệu. Ví dụ một rule phong cách Checkstyle có thể chỉ kiểm tra AST; công cụ khác dùng CFG, luồng dữ liệu hoặc các thành phần kiểu symbolic execution. Chọn đúng công cụ dựa trên **loại thuộc tính** và khả năng phân tích được công bố, không dựa vào giả định “mọi static analyzer đều có solver”.

### 10.1. Quy trình khi nhận một phản ví dụ

1. **Đọc rule và thuộc tính:** công cụ đang kiểm tra lỗi gì? Truy vấn có dạng `PC ∧ ¬Q` không?
2. **Xem trạng thái và phạm vi:** SAT/UNSAT/UNKNOWN; phân tích có hoàn tất các đường đi liên quan không?
3. **Kiểm tra model:** chuyển giá trị ký hiệu thành đầu vào Java hợp lệ; chú ý `int`/`long`, `null`, chuỗi, mảng và điều kiện môi trường.
4. **Tái hiện lỗi:** viết unit test/integration test phù hợp; không dùng model chưa xác nhận như bằng chứng thực nghiệm.
5. **Sửa đúng nguyên nhân:** sửa guard, hợp đồng, thao tác số học hoặc API gây nguy cơ; tránh chỉ tắt cảnh báo.
6. **Chạy lại phân tích và test:** kiểm tra phản ví dụ cũ không còn khả thi theo mô hình và hành vi thật đáp ứng yêu cầu.
7. **Review và CI:** lưu lý do nếu phải suppress một trường hợp false positive, đồng thời không biến UNKNOWN thành PASS.

### 10.2. Một sửa lỗi chia cho 0 và test hồi quy

Phiên bản sửa:

```java
static int unitsPerBox(int units, int boxes) {
    if (boxes <= 0) {
        throw new IllegalArgumentException("boxes must be positive");
    }
    return units / boxes;
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class UnitsPerBoxTest {
    @Test
    void rejectsZeroBoxes() {
        assertThrows(IllegalArgumentException.class,
                () -> unitsPerBox(12, 0));
    }

    @Test
    void calculatesValidRatio() {
        assertEquals(4, unitsPerBox(12, 3));
    }

    private static int unitsPerBox(int units, int boxes) {
        if (boxes <= 0) {
            throw new IllegalArgumentException("boxes must be positive");
        }
        return units / boxes;
    }
}
```

Test không chứng minh mọi đầu vào đều an toàn; ngược lại, một UNSAT có bao phủ thích hợp không thay thế test xác nhận **hành vi nghiệp vụ** như loại ngoại lệ, thông báo lỗi, cách làm tròn.

### 10.3. Maven, IDE và CI

Với Maven:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các plugin và goal được gắn vào lifecycle; **không tự động bật symbolic execution, SMT solver, PMD hay SpotBugs**. Nếu dùng công cụ đọc bytecode Java, bước biên dịch phải chạy trước. Nếu dùng analyzer có SMT trong CI, cần cấu hình tài nguyên, timeout, hành vi với UNKNOWN và cách lưu báo cáo phù hợp với dự án.

Một chính sách CI thận trọng có thể phân biệt:

- **Phản ví dụ SAT đã xác nhận:** coi là lỗi cần sửa trước merge theo mức độ rủi ro.
- **UNSAT cho thuộc tính trong phạm vi được chứng minh:** ghi rõ phạm vi, giả thiết và phiên bản phân tích.
- **UNKNOWN/bao phủ không đầy đủ:** cảnh báo “chưa xác định”, quyết định kiểm tra thêm; không mặc định coi là bằng chứng an toàn.

Không cần ép tất cả UNKNOWN làm thất bại mọi build; mức chặn là **quyết định chính sách chất lượng theo rủi ro**, nhưng báo cáo phải minh bạch thay vì đánh đồng UNKNOWN với PASS.

## 11. Bài tập thực hành

### Bài 1 — SAT: tìm đầu vào gây lỗi

```java
static int divide(int a, int b) {
    if (b < 0) {
        return 0;
    }
    return a / b;
}
```

**Yêu cầu:** viết `PC` tại phép chia và câu truy vấn lỗi chia cho 0. Kết quả SAT/UNSAT/UNKNOWN hợp lý là gì? Nêu đầu vào.

**Đáp án gợi ý:** `PC = (b >= 0)`; truy vấn `(b >= 0) ∧ (b == 0)` là **SAT**. Chọn `a = 10, b = 0` để tái hiện `ArithmeticException`.

### Bài 2 — UNSAT: guard loại bỏ trạng thái lỗi

```java
static int divide(int a, int b) {
    if (b == 0) {
        throw new IllegalArgumentException();
    }
    return a / b;
}
```

**Yêu cầu:** lập truy vấn chia cho 0 tại `return`.

**Đáp án gợi ý:** `PC = (b != 0)`, nên `(b != 0) ∧ (b == 0)` là **UNSAT**. Kết luận áp dụng cho phép chia và điều kiện đã nêu; không bảo đảm công thức chia đáp ứng mọi yêu cầu nghiệp vụ.

### Bài 3 — SAT có phải chứng minh mọi đường tốt?

Cho công thức `(score >= 0) ∧ (score <= 100)` nhận kết quả SAT.

**Yêu cầu:** có thể kết luận mọi lời gọi `int score` đều nằm trong khoảng 0–100 không?

**Đáp án gợi ý:** không. SAT chỉ chứng minh **tồn tại** một giá trị thỏa công thức, chẳng hạn `score = 50`. Muốn chứng minh mọi lời gọi thỏa khoảng, cần có tiền điều kiện phù hợp và giải truy vấn **phủ định thuộc tính** trên tất cả đường liên quan.

### Bài 4 — UNKNOWN khi hết thời gian

Một solver bị timeout khi kiểm tra đường tới `list.get(index)`.

**Yêu cầu:** nên báo “không có lỗi vượt biên” hay “chưa xác định”? Có thể làm gì tiếp?

**Đáp án gợi ý:** báo **chưa xác định**. Xem nguyên nhân timeout, giảm phạm vi/độ sâu, tăng ngân sách hợp lý, thêm thông tin về độ dài/chỉ số hoặc dùng công cụ khác; song song viết test với trường hợp biên. Không biến UNKNOWN thành UNSAT.

### Bài 5 — Tràn số và mô hình logic

```java
static boolean isPositiveAfterAdd(int x) {
    int y = x + 1;
    return y > 0;
}
```

**Yêu cầu:** tại sao mô hình hóa `x + 1` bằng số nguyên toán học không giới hạn có thể sai khi tìm đầu vào phản ví dụ?

**Đáp án gợi ý:** phép cộng `int` Java có thể tràn. Với `x = Integer.MAX_VALUE`, `y = Integer.MIN_VALUE` và phương thức trả `false`. Một mô hình không giới hạn sẽ cho `y = 2_147_483_648`, sai ngữ nghĩa Java. Cần bit-vector 32-bit hoặc mô hình hóa tràn tương đương.

### Bài 6 — Phân biệt solver đã giải xong và executor đã bao phủ hết

Một công cụ đã giải 500 truy vấn: 499 UNSAT, 1 SAT không liên quan đến thuộc tính cần kiểm tra, nhưng đã dừng khi mới duyệt một phần đường đi do giới hạn 100 bước.

**Yêu cầu:** có thể khẳng định không có vi phạm thuộc tính trên toàn chương trình không?

**Đáp án gợi ý:** không. Kết quả các truy vấn đã gửi không nói gì chắc chắn về những đường chưa duyệt. Cần báo **phạm vi bị giới hạn**, và nếu có thể, mở rộng phân tích hoặc dùng bất biến/chứng minh bổ sung.

### Bài 7 — So sánh hai truy vấn cùng một biến

Cho `PC = (count >= 1)`. Xét:

```text
A = PC ∧ (count == 3)
B = PC ∧ (count == 0)
```

**Yêu cầu:** A và B nhận kết quả nào? Nếu thuộc tính là “count khác 0”, truy vấn nào kiểm tra vi phạm?

**Đáp án gợi ý:** A là **SAT** (count = 3), B là **UNSAT**. Muốn kiểm tra vi phạm “count != 0”, phải hỏi `PC ∧ (count == 0)`, tức B. SAT của A không phải chứng minh toàn bộ đầu vào an toàn.

### Bài 8 — Phản ví dụ từ mô hình trừu tượng

Một analyzer báo SAT cho đường có `divisor = 0` sau khi gộp hai nhánh. Bạn thấy trong Java chỉ có:

```java
int divisor = flag ? -1 : 1;
return 100 / divisor;
```

**Yêu cầu:** tại sao công cụ có thể báo nhưng runtime không chia cho 0? Nên xử lý ra sao?

**Đáp án gợi ý:** nếu analyzer dùng khoảng `[-1, 1]` mà không giữ tính rời rạc/điều kiện nhánh, giá trị 0 xuất hiện trong **xấp xỉ**, không phải một đường Java thực. Cần kiểm tra xem solver đã hỏi công thức chính xác của hai nhánh hay chỉ mô hình xấp xỉ; xác nhận đường không khả thi, cải thiện mô hình hoặc suppress hẹp có giải thích nếu cần. Không kết luận mọi SAT đều là false positive chỉ từ ví dụ này.

## 12. Ghi nhớ

1. **SAT/UNSAT/UNKNOWN là kết quả của một công thức logic**, không phải đánh giá tổng quát “ứng dụng đúng/sai”.
2. Với kiểm tra an toàn, truy vấn phổ biến là **`path condition ∧ điều kiện vi phạm`**. **SAT** tạo ứng viên phản ví dụ; **UNSAT** loại trừ vi phạm trong mô hình/truy vấn; **UNKNOWN** chưa đưa ra kết luận.
3. **Model từ SAT** hữu ích để tạo test, nhưng phải xác nhận đường đi, ràng buộc đầu vào và ngữ nghĩa Java trong môi trường thực.
4. **UNSAT trên một nhánh** không chứng minh mọi nhánh khác an toàn. Cần bao phủ đầy đủ các trường hợp liên quan, hoặc dùng một bất biến/kiểm chứng sound thích hợp.
5. **UNKNOWN không phải PASS cũng không phải FAIL**. Hết thời gian, thiếu hỗ trợ logic và giới hạn tài nguyên cần được ghi nhận rõ.
6. **Kết quả solver** và **mức hoàn thành của symbolic executor** là hai khía cạnh riêng: mọi truy vấn đã giải xong vẫn có thể còn đường chưa duyệt.
7. Khi kiểm tra Java, phải mô hình hóa chính xác **bit-width, overflow, short-circuit, exception, heap, alias và thư viện** ở mức cần thiết cho thuộc tính; nếu không, SAT có thể là cảnh báo nhầm hoặc một UNSAT không đủ căn cứ.
8. Đọc kết quả đúng cách là đi từ **thuộc tính → đường đi → công thức → kết quả → phạm vi bao phủ → xác nhận bằng test/review**.

Thông thạo ba kết quả này giúp bạn phân biệt một **phản ví dụ khả thi**, một **đường đi đã bị loại bằng logic** và một **vấn đề chưa được giải quyết**. Đó là năng lực nền để khai thác thực thi ký hiệu trong phân tích tĩnh mã nguồn/bytecode Java mà không đánh giá quá mức độ bảo đảm của công cụ.
