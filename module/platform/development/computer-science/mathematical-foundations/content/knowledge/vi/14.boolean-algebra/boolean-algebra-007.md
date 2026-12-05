# Liên hệ giữa biểu thức Boolean với cổng logic

Một biểu thức Boolean mô tả cách kết hợp các giá trị đúng/sai; một mạch logic thực hiện chính phép tính đó bằng các cổng điện tử. Chẳng hạn, biểu thức `Y=(A∧B)∨¬C` có thể được triển khai bằng một cổng AND nhận A và B, một cổng NOT nhận C, rồi đưa hai kết quả vào cổng OR. Nhờ mối liên hệ này, ta có thể chuyển một yêu cầu logic thành mạch, hoặc đọc mạch để viết lại biểu thức toán học tương ứng.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, đại số Boolean cung cấp ngôn ngữ để mô hình hóa điều kiện, trạng thái nhị phân và tính đúng đắn của phép xử lý. Bài học thuộc chương **Đại số Boolean**, tập trung vào cách biểu thức Boolean tương ứng với cổng logic, cách ghép cổng thành mạch tổ hợp, cách dùng bảng chân trị để kiểm tra và cách biến đổi đại số để đơn giản hóa mạch.

Sau bài học, bạn có thể:

- Liên hệ các phép NOT, AND, OR và XOR với cổng logic tương ứng.
- Đọc bảng chân trị và xác định hàm Boolean do một cổng hoặc mạch thực hiện.
- Chuyển biểu thức Boolean thành sơ đồ cổng logic và chuyển sơ đồ về biểu thức.
- Dùng luật đại số Boolean và định luật De Morgan để biến đổi mạch tương đương.
- Hiểu vì sao NAND và NOR là các cổng phổ dụng.
- Xây dựng các mạch tổ hợp đơn giản như bộ chọn dữ liệu và bộ cộng bán phần.
- Phân biệt mạch tổ hợp với mạch tuần tự có trạng thái nhớ.

## 1. Từ giá trị Boolean đến tín hiệu logic

Đại số Boolean làm việc với hai giá trị:

\[
\mathbb B=\{0,1\}.
\]

Trong cách diễn giải logic, 0 thường biểu diễn sai (false), còn 1 biểu diễn đúng (true). Trong mạch số, hai giá trị này được mã hóa bằng hai mức tín hiệu điện được quy định bởi công nghệ và thiết kế mạch. Ở mức trừu tượng của bài học, ta chỉ quan tâm đến hai giá trị logic 0 và 1.

Một **biến Boolean** như A hoặc B nhận một trong hai giá trị 0, 1. Một **biểu thức Boolean** kết hợp các biến bằng những phép toán như:

- NOT: phủ định, ký hiệu `¬A` hoặc `A̅`.
- AND: hội, ký hiệu `A∧B` hoặc `A·B`.
- OR: tuyển bao hàm, ký hiệu `A∨B` hoặc `A+B`.
- XOR: tuyển loại trừ, ký hiệu `A⊕B`.

Một biểu thức với n biến xác định một hàm Boolean:

\[
f:\{0,1\}^n\to\{0,1\}.
\]

Mỗi tổ hợp đầu vào nhận đúng một đầu ra. Cổng logic là phần tử mạch thực hiện một hàm Boolean như vậy.

### Phép toán logic và cổng tương ứng

| Phép toán | Biểu thức | Cổng logic | Ý nghĩa đầu ra |
|---|---|---|---|
| Phủ định | `¬A` | NOT | Đảo 0 thành 1, 1 thành 0 |
| Hội | `A∧B` | AND | 1 khi cả A và B đều là 1 |
| Tuyển | `A∨B` | OR | 1 khi ít nhất một đầu vào là 1 |
| Tuyển loại trừ | `A⊕B` | XOR | 1 khi hai đầu vào khác nhau |

Trong bài này, OR là phép tuyển bao hàm: khi cả A và B đều bằng 1, `A∨B` vẫn bằng 1. XOR khác OR ở trường hợp cả hai đầu vào đều bằng 1.

## 2. Bảng chân trị của các cổng cơ bản

Bảng chân trị liệt kê đầu ra ứng với mọi tổ hợp đầu vào. Với hai đầu vào A và B, có bốn tổ hợp có thể xảy ra.

| A | B | AND `A∧B` | OR `A∨B` | XOR `A⊕B` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

Với cổng NOT chỉ có một đầu vào:

| A | NOT `¬A` |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

Từ bảng, có thể diễn giải:

- AND giống điều kiện “tất cả đều đúng”.
- OR giống điều kiện “ít nhất một điều đúng”.
- XOR giống điều kiện “chỉ một trong hai đúng” đối với hai đầu vào.
- NOT đảo giá trị logic.

### Cổng NAND, NOR và XNOR

Ngoài các cổng cơ bản, mạch số thường dùng các cổng kết hợp:

\[
\begin{aligned}
NAND(A,B)&=\neg(A\land B),\\
NOR(A,B)&=\neg(A\lor B),\\
XNOR(A,B)&=\neg(A\oplus B).
\end{aligned}
\]

| A | B | NAND | NOR | XNOR |
|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 |
| 1 | 1 | 0 | 0 | 1 |

NAND là NOT đặt sau AND; NOR là NOT đặt sau OR; XNOR cho kết quả 1 khi hai đầu vào bằng nhau.

## 3. Đọc biểu thức Boolean như một mạch logic

Một biểu thức phức hợp được triển khai bằng cách tạo cổng cho từng phép toán, sau đó nối đầu ra của cổng trước vào đầu vào của cổng sau. Có thể xem cấu trúc biểu thức như một cây: các biến là lá, các phép toán là nút trong, còn nút gốc là đầu ra.

### Ví dụ: `Y=(A∧B)∨¬C`

Ta phân tích biểu thức thành ba thao tác:

1. Tính `A∧B` bằng cổng AND.
2. Tính `¬C` bằng cổng NOT.
3. OR hai kết quả để tạo Y.

```mermaid
flowchart LR
    A[A] --> G1[AND]
    B[B] --> G1
    C[C] --> G2[NOT]
    G1 --> G3[OR]
    G2 --> G3
    G3 --> Y[Y]
```

Bảng chân trị của toàn mạch:

| A | B | C | `A∧B` | `¬C` | Y |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

Ví dụ ở hàng cuối, A và B đều bằng 1 nên AND bằng 1; C bằng 1 nên NOT C bằng 0; OR của 1 và 0 vẫn bằng 1.

### Thứ tự thực hiện phép toán

Để tránh nối cổng sai, cần đọc đúng cấu trúc biểu thức. Quy ước thường dùng là:

1. NOT được thực hiện trước.
2. AND được thực hiện trước OR.
3. Các phép cùng mức ưu tiên được nhóm theo ngoặc hoặc quy ước kết hợp đã chọn.

Ví dụ:

\[
A\lor B\land C
\]

được hiểu là:

\[
A\lor(B\land C),
\]

không phải `(A∨B)∧C`. Hai biểu thức có thể cho kết quả khác nhau. Khi vẽ mạch, nên thêm ngoặc rõ ràng trước khi triển khai.

## 4. Chuyển biểu thức thành mạch và chuyển mạch thành biểu thức

### Quy trình từ biểu thức sang mạch

Với một biểu thức Boolean bất kỳ:

1. Xác định các biến đầu vào và đầu ra.
2. Đặt ngoặc để làm rõ thứ tự phép toán.
3. Tìm các phép toán ở phần trong cùng của biểu thức.
4. Tạo cổng tương ứng với từng phép toán.
5. Nối tín hiệu theo quan hệ phụ thuộc: đầu ra của phép toán con trở thành đầu vào của phép toán cha.
6. Kiểm tra số lượng và thứ tự đầu vào của mỗi cổng.
7. Lập bảng chân trị để xác nhận mạch cho đúng hàm mong muốn.

Ví dụ, với:

\[
Y=\neg(A\lor B)\land C,
\]

ta dùng OR cho A và B, NOT cho kết quả OR, rồi AND với C.

```mermaid
flowchart LR
    A[A] --> G1[OR]
    B[B] --> G1
    G1 --> G2[NOT]
    G2 --> G3[AND]
    C[C] --> G3
    G3 --> Y[Y]
```

### Quy trình từ mạch sang biểu thức

Để đọc một mạch có nhiều tầng:

1. Đặt tên cho đầu ra của từng cổng trung gian.
2. Viết biểu thức của từng cổng từ các đầu vào của nó.
3. Thay biểu thức trung gian vào cổng ở tầng sau.
4. Rút gọn biểu thức nếu cần.
5. Kiểm tra lại bằng bảng chân trị hoặc so sánh với mạch ban đầu.

Ví dụ, nếu cổng G1 nhận A, B và là AND, còn G2 nhận đầu ra G1 và C qua OR, ta có:

\[
G1=A\land B,\qquad Y=G1\lor C.
\]

Thay G1 vào:

\[
Y=(A\land B)\lor C.
\]

Đây là biểu thức Boolean của mạch.

## 5. Cổng logic và các luật đại số Boolean

Một biểu thức có thể được viết theo nhiều cách nhưng vẫn mô tả cùng một hàm Boolean. Hai biểu thức tương đương khi chúng cho cùng đầu ra với mọi tổ hợp đầu vào. Trong mạch số, điều này có nghĩa hai mạch có thể khác cách nối cổng nhưng thực hiện cùng chức năng logic.

Một số luật cơ bản:

| Luật | AND | OR |
|---|---|---|
| Đồng nhất | `A∧1=A` | `A∨0=A` |
| Phần tử triệt tiêu | `A∧0=0` | `A∨1=1` |
| Lũy đẳng | `A∧A=A` | `A∨A=A` |
| Bù | `A∧¬A=0` | `A∨¬A=1` |
| Giao hoán | `A∧B=B∧A` | `A∨B=B∨A` |
| Kết hợp | `(A∧B)∧C=A∧(B∧C)` | `(A∨B)∨C=A∨(B∨C)` |

Luật phân phối:

\[
A\land(B\lor C)=(A\land B)\lor(A\land C),
\]

\[
A\lor(B\land C)=(A\lor B)\land(A\lor C).
\]

Các luật này cho phép thay một cụm cổng bằng cụm cổng khác tương đương. Việc rút gọn có thể làm giảm số cổng, số tầng logic hoặc độ phức tạp kết nối, tùy mục tiêu thiết kế.

### Ví dụ rút gọn mạch

Xét biểu thức:

\[
Y=(A\land B)\lor(A\land\neg B).
\]

Đặt A làm nhân tử chung:

\[
\begin{aligned}
Y&=A\land(B\lor\neg B)\\
 &=A\land1\\
 &=A.
\end{aligned}
\]

Mạch ban đầu cần NOT, hai AND và một OR; biểu thức sau rút gọn chỉ cần nối A trực tiếp tới Y. Hai mạch có cùng bảng chân trị dù số cổng khác nhau.

## 6. Định luật De Morgan và cách đổi cổng

Hai định luật De Morgan là:

\[
\boxed{\neg(A\land B)=\neg A\lor\neg B,}
\]

\[
\boxed{\neg(A\lor B)=\neg A\land\neg B.}
\]

Về mặt mạch, khi phủ định đầu ra của AND, ta có thể thay bằng OR với hai đầu vào được phủ định. Tương tự, phủ định đầu ra của OR tương đương AND với hai đầu vào được phủ định.

```mermaid
flowchart LR
    subgraph Left[Phủ định đầu ra AND]
        A1[A] --> G1[AND]
        B1[B] --> G1
        G1 --> N1[NOT]
    end
    subgraph Right[OR của hai đầu vào phủ định]
        A2[A] --> NA[NOT]
        B2[B] --> NB[NOT]
        NA --> G2[OR]
        NB --> G2
    end
    N1 --> EQ[Hai đầu ra bằng nhau]
    G2 --> EQ
```

Sơ đồ trên minh họa quan hệ đại số; khi thiết kế thực tế, các dấu phủ định có thể được biểu diễn bằng vòng tròn nhỏ ở đầu vào hoặc đầu ra cổng.

### Ví dụ biến đổi

Cho:

\[
Y=\neg((A\land B)\lor C).
\]

Áp dụng De Morgan:

\[
Y=\neg(A\land B)\land\neg C.
\]

Tiếp tục:

\[
Y=(\neg A\lor\neg B)\land\neg C.
\]

Hai cách viết cho cùng một hàm Boolean. Tùy cổng có sẵn và mục tiêu thiết kế, ta có thể chọn dạng biểu thức tạo mạch đơn giản hơn.

## 7. NAND và NOR là cổng phổ dụng

Một cổng được gọi là **phổ dụng** (universal gate) nếu chỉ dùng loại cổng đó, ta có thể xây dựng mọi hàm Boolean. NAND và NOR đều có tính chất này.

### Xây dựng NOT, AND và OR chỉ bằng NAND

Vì:

\[
NAND(A,A)=\neg(A\land A)=\neg A,
\]

ta có thể tạo NOT bằng cách nối cùng tín hiệu A vào cả hai đầu vào của NAND.

AND được tạo bằng cách đảo đầu ra NAND:

\[
A\land B=NAND(NAND(A,B),NAND(A,B)).
\]

OR được tạo theo De Morgan:

\[
A\lor B=NAND(NAND(A,A),NAND(B,B)).
\]

Như vậy, NOT, AND và OR đều có thể được tạo chỉ từ NAND. Vì mọi biểu thức Boolean có thể viết bằng NOT, AND và OR, NAND là cổng phổ dụng.

### Xây dựng bằng NOR

Tương tự:

\[
NOR(A,A)=\neg A,
\]

\[
A\lor B=NOR(NOR(A,B),NOR(A,B)),
\]

\[
A\land B=NOR(NOR(A,A),NOR(B,B)).
\]

Vì vậy NOR cũng là cổng phổ dụng.

Tính phổ dụng rất hữu ích trong thiết kế mạch: một họ cổng đơn nhất có thể đủ để triển khai mọi hàm Boolean, dù số lượng cổng và độ sâu mạch có thể không tối ưu bằng việc kết hợp nhiều loại cổng.

## 8. Ví dụ mạch tổ hợp: bộ chọn dữ liệu 2:1

Một **multiplexer 2:1** (MUX 2:1) chọn một trong hai dữ liệu đầu vào `D0`, `D1` dựa trên tín hiệu chọn S. Khi `S=0`, đầu ra bằng D0; khi `S=1`, đầu ra bằng D1.

Biểu thức Boolean:

\[
\boxed{Y=(\neg S\land D_0)\lor(S\land D_1).}
\]

Giải thích:

- Nhánh `¬S∧D₀` chỉ truyền D₀ khi S bằng 0.
- Nhánh `S∧D₁` chỉ truyền D₁ khi S bằng 1.
- OR kết hợp hai nhánh; vì hai điều kiện chọn loại trừ nhau, chỉ một nhánh được kích hoạt tại một thời điểm.

```mermaid
flowchart LR
    S[S] --> NS[NOT]
    S --> A2[AND]
    D0[D0] --> A1[AND]
    NS --> A1
    D1[D1] --> A2
    A1 --> O[OR]
    A2 --> O
    O --> Y[Y]
```

Bảng chân trị rút gọn theo tín hiệu chọn:

| S | D0 | D1 | Y |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

Bảng cho thấy khi S bằng 0, Y luôn bằng D0; khi S bằng 1, Y luôn bằng D1. Đây là một ví dụ trực tiếp về cách biểu thức Boolean mô tả hành vi của mạch.

## 9. Ví dụ mạch tổ hợp: bộ cộng bán phần

Bộ cộng bán phần (half adder) cộng hai bit A và B, tạo ra:

- Bit tổng S.
- Bit nhớ C (carry) chuyển sang vị trí cao hơn.

Biểu thức:

\[
S=A\oplus B,
\qquad C=A\land B.
\]

XOR tạo bit tổng vì tổng của hai bit có giá trị 1 khi hai bit khác nhau. AND tạo bit nhớ vì chỉ khi cả hai bit đều bằng 1 thì tổng nhị phân mới tạo ra bit nhớ.

| A | B | Tổng S | Nhớ C |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Sơ đồ mạch gồm hai nhánh song song:

```mermaid
flowchart LR
    A[A] --> X[XOR]
    B[B] --> X
    X --> S[Sum S]
    A --> G[AND]
    B --> G
    G --> C[Carry C]
```

Ví dụ khi `A=B=1`, ta có `S=0`, `C=1`, biểu diễn kết quả nhị phân `10₂`, đúng bằng `1+1=2`.

## 10. Từ yêu cầu logic đến mạch

Khi thiết kế mạch từ một mô tả bằng lời, không nên vẽ cổng ngay. Hãy chuyển yêu cầu thành hàm Boolean trước:

1. Xác định các tín hiệu đầu vào và đầu ra.
2. Viết điều kiện đầu ra bằng lời cho từng trường hợp.
3. Lập bảng chân trị bao phủ mọi tổ hợp đầu vào.
4. Viết biểu thức Boolean từ bảng chân trị.
5. Chuyển biểu thức thành sơ đồ cổng.
6. Đơn giản hóa biểu thức nếu có thể.
7. Kiểm tra mạch sau biến đổi có cùng bảng chân trị với yêu cầu ban đầu.

Ví dụ, yêu cầu “bật đèn Y khi công tắc A bật và cảm biến B phát hiện, hoặc khi tín hiệu khẩn cấp C bật” được mô hình hóa:

\[
Y=(A\land B)\lor C.
\]

Mạch cần một cổng AND cho A,B và một cổng OR kết hợp kết quả với C. Bảng chân trị giúp kiểm tra cả tám trường hợp của ba đầu vào.

### Dạng tổng các tích và tích các tổng

Một hàm Boolean có thể được viết dưới hai dạng phổ biến:

- **Tổng các tích (SOP):** OR của các hạng AND, ví dụ `(A∧B)∨(¬A∧C)`.
- **Tích các tổng (POS):** AND của các hạng OR, ví dụ `(A∨B)∧(¬A∨C)`.

Hai dạng có thể được xây dựng từ bảng chân trị:

- SOP lấy các hàng có đầu ra bằng 1; mỗi hàng tạo một minterm.
- POS lấy các hàng có đầu ra bằng 0; mỗi hàng tạo một maxterm.

Các dạng chuẩn giúp chuyển đổi có hệ thống từ đặc tả sang biểu thức, đặc biệt khi số biến không quá lớn. Sau đó có thể rút gọn để giảm số cổng hoặc tầng logic.

## 11. Tương đương Boolean và tương đương mạch

Hai biểu thức E₁ và E₂ tương đương Boolean nếu:

\[
\forall\text{ tổ hợp đầu vào},\quad E_1=E_2.
\]

Ký hiệu:

\[
E_1\equiv E_2.
\]

Nếu hai mạch có cùng đầu vào và cho cùng đầu ra với mọi tổ hợp đầu vào, chúng **tương đương về logic**. Chúng có thể khác nhau về số cổng, số tầng, độ trễ, công suất hoặc cách đi dây.

Đại số Boolean chứng minh tương đương về chức năng; nó không tự động chứng minh hai mạch có cùng tốc độ hoặc tiêu thụ năng lượng. Những yếu tố vật lý đó cần mô hình và phân tích mạch riêng.

### Dùng bảng chân trị để xác minh tương đương

Để so sánh hai biểu thức với n biến:

1. Liệt kê `2ⁿ` tổ hợp đầu vào.
2. Tính đầu ra của biểu thức thứ nhất.
3. Tính đầu ra của biểu thức thứ hai.
4. So sánh từng hàng.

Nếu mọi hàng đều trùng, hai biểu thức tương đương. Với nhiều biến, có thể dùng biến đổi đại số để chứng minh thay vì lập bảng lớn; nhưng bảng chân trị vẫn là cách kiểm tra hữu hạn rõ ràng.

## 12. Mạch tổ hợp và mạch tuần tự

Các ví dụ trong bài là **mạch tổ hợp** (combinational circuit): đầu ra tại một thời điểm chỉ phụ thuộc vào các đầu vào hiện tại. Về mặt toán học, mạch tổ hợp biểu diễn một hàm Boolean từ vector đầu vào sang vector đầu ra.

Ngược lại, **mạch tuần tự** (sequential circuit) có phần tử lưu trạng thái như flip-flop hoặc thanh ghi. Đầu ra có thể phụ thuộc cả đầu vào hiện tại và trạng thái trước đó. Khi đó, mô hình không chỉ là một hàm Boolean tĩnh; cần mô tả thêm trạng thái và quy tắc chuyển trạng thái.

Ví dụ, cổng AND là mạch tổ hợp. Một bộ đếm nhị phân cần lưu giá trị đếm trước đó nên là mạch tuần tự. Đại số Boolean vẫn được dùng để mô tả logic chuyển trạng thái, nhưng cần kết hợp với mô hình trạng thái để mô tả toàn bộ hành vi.

## 13. Những lỗi thường gặp

- **Nhầm OR với XOR:** OR cho đầu ra 1 khi cả hai đầu vào đều là 1; XOR cho đầu ra 0 trong trường hợp đó.
- **Đọc sai thứ tự phép toán:** nên thêm ngoặc trước khi vẽ mạch.
- **Đảo nhầm vị trí NOT:** `¬(A∧B)` khác `¬A∧B`; dấu phủ định tác động lên đúng biểu thức nằm trong phạm vi của nó.
- **Bỏ sót tổ hợp đầu vào:** bảng chân trị của n biến phải có `2ⁿ` hàng.
- **Vẽ cạnh như thể đầu ra cổng là đầu vào ban đầu:** cần đặt tên tín hiệu trung gian và nối theo luồng tính toán.
- **Cho rằng hai biểu thức nhìn khác nhau thì mạch khác chức năng:** cần so sánh hàm Boolean, không chỉ so sánh hình vẽ.
- **Rút gọn mà làm mất điều kiện:** mọi phép biến đổi phải tương đương trên tất cả tổ hợp đầu vào.
- **Cho rằng NAND là AND:** NAND là đầu ra phủ định của AND; NOR là đầu ra phủ định của OR.
- **Dùng định luật De Morgan không phủ định từng đầu vào:** khi phủ định AND/OR, phải đổi AND thành OR hoặc OR thành AND và phủ định tất cả toán hạng.
- **Đồng nhất mạch tổ hợp với mạch tuần tự:** mạch có bộ nhớ cần mô tả trạng thái, không chỉ bảng chân trị của đầu vào hiện tại.
- **Cho rằng mạch tương đương logic có hiệu năng vật lý giống nhau:** số cổng, độ trễ và công suất có thể khác.

## 14. Quy trình kiểm tra một mạch logic

Khi nhận một biểu thức hoặc sơ đồ cổng, hãy kiểm tra:

1. Tất cả biến đầu vào đã được khai báo chưa?
2. Mỗi cổng có đúng loại phép toán và đúng số đầu vào không?
3. Tín hiệu phủ định có đặt đúng phạm vi không?
4. Các đầu ra trung gian có được nối đúng thứ tự không?
5. Biểu thức thu được từ mạch có khớp với biểu thức yêu cầu không?
6. Bảng chân trị có bao phủ toàn bộ tổ hợp đầu vào không?
7. Nếu rút gọn, biểu thức mới có tương đương với biểu thức ban đầu không?
8. Bài toán có trạng thái nhớ hay chỉ phụ thuộc đầu vào hiện tại?

| Thành phần cần kiểm tra | Câu hỏi |
|---|---|
| Cổng | AND, OR, NOT, XOR hay cổng kết hợp? |
| Phạm vi phủ định | NOT áp dụng cho một biến hay cả biểu thức? |
| Kết nối | Đầu ra nào được đưa vào cổng tiếp theo? |
| Bảng chân trị | Đã xét đủ `2ⁿ` tổ hợp chưa? |
| Tương đương | Mọi đầu ra có trùng với đặc tả không? |
| Trạng thái | Mạch có bộ nhớ hay không? |

## 15. Bài tập tự kiểm tra

**Bài 1 – Bảng chân trị.** Lập bảng chân trị cho `Y=¬A∨B`. Xác định những hàng mà Y bằng 0.

**Bài 2 – Phân biệt OR và XOR.** Với hai đầu vào A và B, lập bảng chân trị của OR và XOR. Chỉ ra tổ hợp duy nhất mà hai cổng cho kết quả khác nhau.

**Bài 3 – Chuyển biểu thức thành mạch.** Vẽ sơ đồ cổng cho `Y=(A∨B)∧¬C`. Ghi rõ đầu ra trung gian của từng cổng.

**Bài 4 – Đọc mạch thành biểu thức.** Một cổng NAND nhận A và B; đầu ra NAND được đưa vào cổng OR cùng tín hiệu C. Viết biểu thức Boolean của đầu ra và lập bảng chân trị.

**Bài 5 – De Morgan.** Dùng định luật De Morgan biến đổi `¬((A∨B)∧C)` thành biểu thức chỉ còn NOT, AND và OR đặt trên các biến. Vẽ mạch tương ứng.

**Bài 6 – Rút gọn mạch.** Rút gọn `Y=(A∧B)∨(A∧¬B)`. Vẽ hoặc mô tả mạch trước và sau khi rút gọn; giải thích vì sao hai mạch tương đương.

**Bài 7 – Bộ chọn dữ liệu.** Viết bảng chân trị và biểu thức của MUX 2:1 với tín hiệu chọn S, dữ liệu D0 và D1. Giải thích đầu ra khi S bằng 0 và khi S bằng 1.

**Bài 8 – Bộ cộng bán phần.** Cho hai bit A,B. Viết biểu thức đầu ra tổng và bit nhớ; lập bảng chân trị và giải thích vì sao cần XOR cho tổng và AND cho bit nhớ.

**Bài tập tổng hợp:** Một hệ thống cảnh báo phát tín hiệu Y khi cửa A đang mở và cảm biến chuyển động B được kích hoạt, hoặc nút khẩn cấp C được nhấn. Hãy viết biểu thức Boolean; lập bảng chân trị đủ tám hàng; dựng sơ đồ cổng; sau đó dùng luật đại số Boolean kiểm tra xem có thể rút gọn thêm không. Nêu cách kiểm thử mạch bằng cách lần lượt áp dụng mọi tổ hợp đầu vào.

Biểu thức Boolean là mô tả toán học của chức năng logic; cổng logic là phần tử thực hiện từng phép toán; mạch là cách ghép các cổng để tính hàm Boolean hoàn chỉnh. Khi chuyển qua lại giữa biểu thức và mạch, hãy giữ đúng phạm vi phép toán, kiểm tra bằng bảng chân trị và chỉ rút gọn bằng các đẳng thức tương đương.
