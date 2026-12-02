# Đại số Boolean, bảng chân trị và các cổng logic cơ bản

Một máy tính lưu trữ và xử lý thông tin bằng các bit. Ở tầng mạch số, những phép toán tưởng chừng phức tạp như cộng số nguyên, so sánh địa chỉ, chọn dữ liệu từ bộ nhớ hay quyết định một lệnh rẽ nhánh đều được xây dựng từ các phép toán logic trên tín hiệu nhị phân. **Đại số Boolean** cung cấp ngôn ngữ mô tả các phép toán ấy; **bảng chân trị** xác định chính xác kết quả ứng với từng tổ hợp đầu vào; còn **cổng logic** là khối phần cứng thực hiện phép toán.

Bài này thuộc phần **Logic số** trong lộ trình nền tảng hệ thống máy tính. Các khái niệm bên dưới là bước chuẩn bị để tìm hiểu mạch tổ hợp, bộ cộng, CPU, bộ nhớ, thời gian truyền tín hiệu và cách phần mềm được thực thi trên phần cứng.

## 1. Từ bit đến biến Boolean

**Biến Boolean** chỉ nhận một trong hai giá trị:

- \(0\) — sai (*false*), mức logic thấp (*LOW*).
- \(1\) — đúng (*true*), mức logic cao (*HIGH*).

Ví dụ, một tín hiệu \(R\) có thể biểu thị yêu cầu đọc bộ nhớ: \(R=1\) nghĩa là có yêu cầu, \(R=0\) nghĩa là không có. Một tín hiệu \(E\) có thể cho biết khối tính toán có được phép hoạt động hay không.

Trong thiết bị thực, dây dẫn mang **điện áp liên tục**, không mang những con số 0 và 1 trừu tượng. Mạch số quy định các *khoảng điện áp* được nhận biết là LOW hoặc HIGH. Điện áp ở vùng không được bảo đảm có thể dẫn tới kết quả khó xác định. Vì vậy, phép toán Boolean mô tả **hành vi logic lý tưởng**; còn đặc tính điện, nhiễu và độ trễ cần được xét khi thiết kế phần cứng thực tế.

Trong bài, \(A\), \(B\), \(C\) là tín hiệu đầu vào; \(Y\), \(S\) hoặc \(C_{\text{out}}\) là đầu ra. Các phép toán áp dụng cho **một bit** trước, sau đó có thể thực hiện song song trên nhiều bit để xử lý các từ dữ liệu.

## 2. Ba phép toán nền tảng: NOT, AND, OR

### NOT — phủ định

NOT đảo giá trị đầu vào:

\[
Y=\neg A
\]

| \(A\) | \(\neg A\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

Một cổng NOT còn được gọi là **inverter** (bộ đảo). Ví dụ, nếu \(B=1\) nghĩa là «đang bận» thì \(\neg B=1\) nghĩa là «không bận».

### AND — đồng thời đúng

AND cho ra 1 **chỉ khi tất cả** đầu vào bằng 1:

\[
Y=A\land B=A\cdot B
\]

Ví dụ, thiết bị chỉ được phép ghi khi có yêu cầu ghi \(W=1\) **và** có quyền truy cập \(P=1\): \(Y=W\land P\).

### OR — ít nhất một điều kiện đúng

OR cho ra 1 khi **có ít nhất một** đầu vào bằng 1:

\[
Y=A\lor B=A+B
\]

Ví dụ, bộ xử lý có thể nhận ngắt nếu thiết bị \(D_1\) **hoặc** thiết bị \(D_2\) yêu cầu: \(I=D_1\lor D_2\).

> **Quy ước ký hiệu:** Trong đại số Boolean, dấu \(+\) nghĩa là **OR**, dấu \(\cdot\) (hoặc viết liền \(AB\)) nghĩa là **AND**; chúng không mặc nhiên là phép cộng và nhân số học. Chẳng hạn \(1+1=1\) trong phép OR, trong khi \(1+1=10_2\) khi cộng hai số nhị phân một bit và giữ cả bit nhớ.

## 3. Các cổng mở rộng: XOR, NAND, NOR, XNOR

Từ NOT, AND và OR có thể định nghĩa các cổng thường gặp khác:

| Cổng | Biểu thức Boolean | Khi nào đầu ra bằng 1? |
|---|---|---|
| AND | \(A\land B\) | Cả hai đầu vào bằng 1 |
| OR | \(A\lor B\) | Có ít nhất một đầu vào bằng 1 |
| XOR (*exclusive OR*) | \(A\oplus B\) | Hai đầu vào **khác nhau** |
| NAND (*NOT AND*) | \(\neg(A\land B)\) | Không phải cả hai đầu vào đều bằng 1 |
| NOR (*NOT OR*) | \(\neg(A\lor B)\) | Cả hai đầu vào đều bằng 0 |
| XNOR (*NOT XOR*) | \(\neg(A\oplus B)\) | Hai đầu vào **giống nhau** |

**XOR khác OR ở trường hợp \(A=B=1\):** OR trả 1 nhưng XOR trả 0. XOR hữu ích khi tính bit tổng và kiểm tra sự khác nhau giữa các bit; XNOR hữu ích khi so sánh bằng nhau.

Một cổng **buffer** có \(Y=A\), không đổi giá trị logic. Trong phần cứng, buffer có thể tăng khả năng dẫn tín hiệu hoặc cô lập tải điện, nhưng nó không thêm một phép toán Boolean mới.

### Bảng chân trị chung cho hai đầu vào

Với hai biến Boolean \(A,B\), có \(2^2=4\) tổ hợp đầu vào:

| \(A\) | \(B\) | AND | OR | XOR | NAND | NOR | XNOR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 |

Bảng chân trị không mô tả hình dạng vật lý của cổng hay tốc độ mạch; nó mô tả **đầu ra logic ổn định** khi biết giá trị các đầu vào.

## 4. Cách lập và đọc bảng chân trị

Với \(n\) đầu vào Boolean độc lập, có \(2^n\) tổ hợp. Cách lập bảng:

1. Liệt kê từng tổ hợp đầu vào, thường từ \(00\ldots0\) đến \(11\ldots1\).
2. Viết rõ biểu thức cần tính, đặt ngoặc cho các phép toán kết hợp.
3. Tính các biểu thức trung gian như NOT, AND trước khi tính OR cuối cùng.
4. Ghi đầu ra cho **mọi** hàng; kiểm tra không bỏ sót tổ hợp nào.

Xét mạch có ba tín hiệu \(A,B,C\):

\[
F=(A\land\neg B)\lor C.
\]

Cách hiểu: \(F=1\) nếu \(C=1\), hoặc nếu \(A=1\) đồng thời \(B=0\). Vì có ba đầu vào, bảng có \(2^3=8\) hàng:

| \(A\) | \(B\) | \(C\) | \(\neg B\) | \(A\land\neg B\) | \(F\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 | 1 |
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 0 | 0 | 0 | 0 |
| 1 | 1 | 1 | 0 | 0 | 1 |

Chẳng hạn, ở hàng \(A=1,B=0,C=0\): \(\neg B=1\), \(A\land\neg B=1\), do đó \(F=1\). Ở hàng \(A=1,B=1,C=0\), cả hai nhánh OR đều bằng 0 nên \(F=0\).

Hai biểu thức có **cùng đầu ra trên tất cả các hàng** của bảng chân trị là *tương đương logic*. Ta có thể thay một biểu thức bằng biểu thức còn lại khi thiết kế mạch tổ hợp, dù số lượng hoặc cách nối cổng có thể khác nhau.

### Mã dùng để kiểm tra bảng chân trị

Có thể dùng Python để liệt kê tổ hợp và đối chiếu phép tính. Đoạn sau chỉ là **mô phỏng hành vi logic**, không phải mạch điện:

~~~python
from itertools import product

print("A B C | F")
for a, b, c in product((0, 1), repeat=3):
    f = (a and not b) or c
    print(a, b, c, "|", int(f))
~~~

Kết quả lần lượt là các giá trị \(F\): \(0,1,0,1,1,1,0,1\), khớp với bảng trên.

## 5. Các định luật quan trọng của đại số Boolean

Các định luật cho phép biến đổi, chứng minh và rút gọn biểu thức **mà không làm thay đổi bảng chân trị**. Dưới đây, \(+\) là OR, phép nhân hoặc viết liền là AND:

| Định luật | Dạng AND | Dạng OR |
|---|---|---|
| Giao hoán | \(AB=BA\) | \(A+B=B+A\) |
| Kết hợp | \((AB)C=A(BC)\) | \((A+B)+C=A+(B+C)\) |
| Phần tử đơn vị | \(A\cdot1=A\) | \(A+0=A\) |
| Phần tử triệt tiêu | \(A\cdot0=0\) | \(A+1=1\) |
| Lũy đẳng | \(AA=A\) | \(A+A=A\) |
| Bù | \(A\neg A=0\) | \(A+\neg A=1\) |
| Hấp thụ | \(A(A+B)=A\) | \(A+AB=A\) |

Ngoài ra:

- **Phủ định kép:** \(\neg(\neg A)=A\).
- **Phân phối AND qua OR:** \(A(B+C)=AB+AC\).
- **Phân phối OR qua AND:** \(A+BC=(A+B)(A+C)\).
- **Định luật De Morgan:**

\[
\neg(AB)=\neg A+\neg B
\qquad\text{và}\qquad
\neg(A+B)=(\neg A)(\neg B).
\]

Hai đẳng thức De Morgan rất hữu ích khi đổi sơ đồ AND/OR/NOT sang cổng NAND/NOR. Chẳng hạn bảng sau xác nhận \(\neg(AB)=\neg A+\neg B\):

| \(A\) | \(B\) | \(AB\) | \(\neg(AB)\) | \(\neg A+\neg B\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 0 | 0 |

### Ví dụ rút gọn biểu thức

Giả sử cần triển khai:

\[
Y=AB+A\neg B+BC.
\]

Hai số hạng đầu có chung \(A\); áp dụng phân phối rồi dùng định luật bù:

\[
\begin{aligned}
Y&=A(B+\neg B)+BC\\
 &=A\cdot1+BC\\
 &=A+BC.
\end{aligned}
\]

Biểu thức ban đầu và biểu thức rút gọn cho cùng một bảng chân trị. Dạng rút gọn có thể sử dụng ít phép toán hơn, nhưng **số transistor, diện tích, tốc độ và công suất thực tế** còn phụ thuộc thư viện cổng, công nghệ chế tạo và cách tối ưu hóa mạch.

### XOR cũng có thể viết bằng AND, OR và NOT

\[
A\oplus B=(A\neg B)+(\neg A B).
\]

Biểu thức nói rằng hai đầu vào khác nhau khi **chỉ \(A\) đúng** hoặc **chỉ \(B\) đúng**. Nó cũng chứng minh XOR không phải là phép toán nguyên thủy bắt buộc: có thể ghép các cổng cơ bản để tạo XOR.

## 6. Từ yêu cầu chức năng đến sơ đồ cổng

Xét **bộ chọn 2 đầu vào (multiplexer 2:1)**. Mạch có:

- Dữ liệu đầu vào \(A\) và \(B\).
- Tín hiệu chọn \(S\).
- Đầu ra \(Y\): lấy \(A\) khi \(S=0\), lấy \(B\) khi \(S=1\).

Đặc tả này tương đương:

\[
Y=(\neg S\land A)\lor(S\land B).
\]

| \(S\) | \(A\) | \(B\) | \(Y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

Ta có thể thực hiện mạch bằng một cổng NOT tạo \(\neg S\), hai cổng AND tạo hai nhánh và một cổng OR ghép kết quả:

~~~mermaid
flowchart LR
    S(["S: chọn"]) --> NOT["NOT"]
    NOT --> AND_A["AND"]
    A(["A: dữ liệu 0"]) --> AND_A
    S --> AND_B["AND"]
    B(["B: dữ liệu 1"]) --> AND_B
    AND_A --> OR["OR"]
    AND_B --> OR
    OR --> Y(["Y: đầu ra"])
~~~

Đây là một ví dụ **mạch tổ hợp** (*combinational logic*): tại trạng thái ổn định, đầu ra chỉ phụ thuộc giá trị đầu vào hiện tại. Trong CPU, các bộ chọn tương tự quyết định toán hạng nào được đưa vào ALU, dữ liệu nào sẽ ghi vào thanh ghi hoặc địa chỉ nào sẽ dùng cho bước tiếp theo.

### Vì sao NAND và NOR được dùng nhiều?

NAND và NOR là **cổng phổ dụng** (*universal gates*): chỉ với một loại cổng này, ta có thể xây dựng mọi hàm Boolean.

Ví dụ, đặt \(A\uparrow B=\neg(AB)\) là phép NAND. Khi đó:

\[
\begin{aligned}
\neg A &= A\uparrow A,\\
AB &= (A\uparrow B)\uparrow(A\uparrow B),\\
A+B &= (A\uparrow A)\uparrow(B\uparrow B).
\end{aligned}
\]

Đẳng thức thứ ba dựa vào De Morgan. Điều này quan trọng khi ánh xạ biểu thức Boolean thành những loại cổng thực sự có trong thư viện phần cứng.

## 7. Ví dụ gắn với CPU: mạch cộng nhị phân

Các cổng logic không chỉ kiểm tra điều kiện: chúng còn tạo thành phần lõi của phép tính số học.

### Half adder — bộ cộng hai bit không có bit nhớ đầu vào

Mạch nhận hai bit \(A,B\) và tạo:

- \(S\) (*sum*) — bit tổng tại vị trí hiện tại.
- \(C_{\text{out}}\) (*carry*) — bit nhớ chuyển sang vị trí cao hơn.

| \(A\) | \(B\) | Tổng nhị phân | \(S\) | \(C_{\text{out}}\) |
|---:|---:|---|---:|---:|
| 0 | 0 | \(0_2\) | 0 | 0 |
| 0 | 1 | \(1_2\) | 1 | 0 |
| 1 | 0 | \(1_2\) | 1 | 0 |
| 1 | 1 | \(10_2\) | 0 | 1 |

Từ bảng chân trị có thể suy ra:

\[
S=A\oplus B,\qquad C_{\text{out}}=A\land B.
\]

Vì vậy một **half adder** có thể thực hiện bằng một cổng XOR tạo bit tổng và một cổng AND tạo bit nhớ:

~~~mermaid
flowchart LR
    A(["A"]) --> XOR["XOR"]
    B(["B"]) --> XOR
    A --> AND["AND"]
    B --> AND
    XOR --> SUM(["S: bit tổng"])
    AND --> CARRY(["Cout: bit nhớ"])
~~~

Điểm dễ nhầm: ở hàng \(A=B=1\), bit tổng **bằng 0** và bit nhớ **bằng 1**. Phép cộng nhị phân phải giữ cả hai đầu ra mới biểu diễn đúng \(1+1=10_2\).

### Full adder — cộng thêm bit nhớ từ vị trí trước

Khi ghép nhiều vị trí bit để cộng số nguyên, mỗi vị trí (ngoại trừ trường hợp đặc biệt ở bit thấp nhất) phải nhận thêm \(C_{\text{in}}\) từ vị trí thấp hơn. **Full adder** có ba đầu vào và hai đầu ra:

\[
\begin{aligned}
S &= A\oplus B\oplus C_{\text{in}},\\
C_{\text{out}} &= AB+C_{\text{in}}(A\oplus B).
\end{aligned}
\]

| \(A\) | \(B\) | \(C_{\text{in}}\) | \(S\) | \(C_{\text{out}}\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Một cách nhìn nhanh: bit tổng bằng 1 khi số lượng bit đầu vào bằng 1 là **lẻ**; bit nhớ bằng 1 khi **ít nhất hai trong ba** đầu vào bằng 1. Ghép các full adder có thể tạo bộ cộng nhiều bit; cách truyền bit nhớ tác động tới độ trễ tính toán và do đó tới thiết kế ALU.

## 8. Mô tả cùng một phép toán bằng ngôn ngữ phần cứng

SystemVerilog cho phép mô tả mạch ở cấp tín hiệu logic. Ví dụ sau thực hiện đúng bảng chân trị của half adder:

~~~systemverilog
module half_adder (
    input  logic a,
    input  logic b,
    output logic sum,
    output logic carry
);
    assign sum   = a ^ b;  // XOR: bit tong
    assign carry = a & b;  // AND: bit nho
endmodule
~~~

Ở đây, \(a,b,sum,carry\) đều là tín hiệu **một bit**. Các phép \(a\ ^\ b\) và \(a\ \&\ b\) tương ứng với XOR và AND theo bit. Hai lệnh gán liên tục mô tả hai quan hệ logic hoạt động đồng thời; đây không phải các bước tuần tự như trong một chương trình thực hiện hai lệnh tính toán thông thường.

Một số ký hiệu trong lập trình và mô tả phần cứng dễ gây nhầm:

| Ý nghĩa | Đại số Boolean | Python trên giá trị Boolean | SystemVerilog |
|---|---|---|---|
| NOT | \(\neg A\) | \(\text{not }a\) | \(\sim a\) (đảo bit), \(!a\) (phủ định logic) |
| AND | \(A\land B\) | \(\text{a and b}\) | \(\text{a \& b}\) (theo bit), \(\text{a \&\& b}\) (logic) |
| OR | \(A\lor B\) | \(\text{a or b}\) | \(\text{a | b}\) (theo bit), \(\text{a || b}\) (logic) |
| XOR | \(A\oplus B\) | \(\text{a ^ b}\) với \(\text{bool}\) | \(\text{a ^ b}\) |

**Lưu ý:** Với tín hiệu nhiều bit, toán tử theo bit thao tác trên từng vị trí, còn toán tử logic thường coi cả vectơ như một điều kiện đúng/sai. SystemVerilog còn có giá trị \(\text{X}\) (không xác định) và \(\text{Z}\) (trở kháng cao) trong mô phỏng; bảng chân trị nhị phân của bài chỉ xét 0 và 1. Khi áp dụng vào ngôn ngữ cụ thể, cần kiểm tra quy tắc độ rộng, ưu tiên toán tử và các giá trị đặc biệt.

## 9. Giới hạn của mô hình Boolean khi gặp phần cứng thật

Hàm Boolean xác định **kết quả đúng về mặt logic**, nhưng chưa cho biết tất cả tính chất vận hành của mạch:

- **Độ trễ lan truyền:** Khi đầu vào đổi, tín hiệu đầu ra cần một khoảng thời gian để ổn định; các đường đi có thể có độ trễ khác nhau.
- **Xung thoáng qua (*glitch*):** Khi nhiều đầu vào đổi gần nhau, các nhánh logic có thể tới cổng cuối tại thời điểm khác nhau, làm đầu ra chớp tạm thời dù bảng chân trị ở trạng thái đầu và cuối đều đúng.
- **Tài nguyên và năng lượng:** Những biểu thức tương đương logic có thể khác nhau về số cổng, tải điện, công suất tiêu thụ và tốc độ.
- **Trạng thái lưu trữ:** Mạch tổ hợp không tự nhớ giá trị trước đó. Thanh ghi, flip-flop và mạch tuần tự cần thêm khái niệm trạng thái và thường liên quan tới tín hiệu đồng hồ.

Khi phân tích hiệu năng của CPU hay độ tin cậy của hệ thống, bảng chân trị là **điểm xuất phát** để kiểm tra chức năng; phân tích thời gian, đồng bộ và kiến trúc phần cứng là những bước tiếp theo.

## 10. Những nhầm lẫn thường gặp

1. **Nhầm OR với XOR:** \(1\lor1=1\), trong khi \(1\oplus1=0\).
2. **Dùng phép cộng số học thay cho OR:** \(A+B\) trong biểu thức Boolean không tự sinh bit nhớ. Bộ cộng phải có biểu thức riêng cho \(S\) và \(C_{\text{out}}\).
3. **Bỏ sót tổ hợp đầu vào:** Ba tín hiệu độc lập cần 8 hàng bảng chân trị, kể cả khi có hàng ít gặp trong thực tế.
4. **Bỏ ngoặc ở biểu thức phức tạp:** Ký hiệu và thứ tự ưu tiên có thể khác giữa sách toán, Python và HDL. Viết \((A\land\neg B)\lor C\) rõ ràng hơn là dựa vào việc người đọc tự suy đoán.
5. **Cho rằng bảng chân trị bảo đảm mạch tức thời:** Logic có thể đúng nhưng đầu ra vẫn tới muộn, xuất hiện glitch hoặc gặp vấn đề khi lấy mẫu.
6. **Cho rằng đảo tín hiệu vật lý luôn tương đương phép toán NOT lý tưởng:** Cần phân biệt ý nghĩa logic 0/1 với mức điện áp, kiểu tín hiệu tích cực mức thấp và chất lượng tín hiệu thực tế.

## 11. Phương pháp giải bài toán mạch logic

Khi được cho một tình huống như «chọn dữ liệu», «bật đầu ra khi thỏa điều kiện» hoặc «cộng bit», có thể làm theo quy trình:

1. **Đặt tên cho đầu vào/đầu ra** và định nghĩa rõ giá trị 0, 1 của từng tín hiệu.
2. **Viết yêu cầu bằng lời** cho từng trường hợp; chú ý các từ «và», «hoặc», «chỉ một», «không».
3. **Lập bảng chân trị đầy đủ** để biến yêu cầu thành đặc tả có thể kiểm tra.
4. **Suy ra biểu thức Boolean**, rồi áp dụng các định luật để rút gọn nếu có lợi.
5. **Chọn cổng và ghép mạch**, hoặc biểu diễn bằng HDL; kiểm tra lại tất cả tổ hợp so với bảng chân trị.
6. Nếu triển khai trên phần cứng thật, **xem xét thêm độ trễ, tải và thời điểm lấy mẫu**.

**Ghi nhớ:** NOT đảo một điều kiện; AND yêu cầu đồng thời; OR chấp nhận ít nhất một; XOR nhận biết sự khác biệt; NAND/NOR có thể xây dựng các hàm khác. Bảng chân trị trả lời «mạch phải cho kết quả gì», đại số Boolean giúp chứng minh và rút gọn, còn các cổng logic biến mô tả đó thành phép tính điện tử. Đây là những khối cơ sở để đi từ bit tới bộ cộng, ALU và các thành phần cốt lõi của hệ thống máy tính.
