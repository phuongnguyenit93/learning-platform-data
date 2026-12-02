# Tính đầy đủ hàm của tập phép toán

Một mạch logic có thể chỉ cung cấp vài loại cổng, trong khi chương trình hoặc thiết kế cần thực hiện rất nhiều hàm Boolean. Câu hỏi là: với những cổng đã có, có thể ghép thành mọi hàm Boolean hay chỉ một phần trong số đó?

**Tính đầy đủ hàm** trả lời câu hỏi này. Tập AND, OR, NOT là đầy đủ, nhưng điều đáng chú ý hơn là chỉ một loại cổng NAND, hoặc chỉ một loại cổng NOR, cũng đủ. Ngược lại, một tập có nhiều phép toán như AND, OR cùng các hằng vẫn có thể thiếu khả năng tạo ra một phép phủ định.

Bài học xây dựng định nghĩa, chứng minh các cơ sở đầy đủ quen thuộc và sử dụng những tính chất được bảo toàn để chứng minh một tập phép toán không đầy đủ.

## 1. Hàm Boolean và cách ghép phép toán

Một hàm Boolean \(n\) biến là ánh xạ:

\[
f:\{0,1\}^n\to\{0,1\}.
\]

Trong bài, các hàm đích có \(n\geq1\). Một hàm có thể không thật sự phụ thuộc vào mọi biến, chẳng hạn \(f(x,y)=x\) hoặc hàm hằng \(f(x,y)=0\).

Ta được phép tạo biểu thức bằng cách:

- Dùng các biến đầu vào.
- Dùng một biến hoặc một kết quả trung gian nhiều lần.
- Đưa đầu ra của phép toán này vào phép toán khác.
- Dùng hằng \(0,1\) khi chúng được cho phép trong cơ sở, hoặc khi đã dựng được chúng từ các phép toán còn lại.

Giả thiết cho phép lặp đầu vào quan trọng: công thức NAND tạo NOT sẽ dùng cùng một biến ở cả hai đầu vào của cổng.

### 1.1. Một biểu thức mô tả một hàm

Hai biểu thức khác nhau có thể cùng mô tả một hàm:

\[
x\lor(x\land y)=x.
\]

Khi xét khả năng biểu diễn, điều cần giữ là kết quả trên mọi cách gán, không phải hình dạng ban đầu của biểu thức.

Có \(2^n\) bộ đầu vào và mỗi bộ có hai lựa chọn đầu ra, nên có:

\[
2^{2^n}
\]

hàm Boolean \(n\) biến. Tính đầy đủ là khả năng biểu diễn tất cả các hàm này với mọi \(n\geq1\).

## 2. Định nghĩa tính đầy đủ hàm

Một tập phép toán Boolean \(B\) được gọi là **đầy đủ hàm** nếu mọi hàm Boolean hữu hạn biến đều có thể biểu diễn bằng một biểu thức hữu hạn chỉ dùng các phép toán trong \(B\), cùng các biến và những hằng được phép.

Tập \(B\) cũng được gọi là một **cơ sở đầy đủ**.

Định nghĩa không yêu cầu:

- Biểu thức thu được phải ngắn nhất.
- Mỗi hàm có đúng một biểu thức.
- Một biểu thức duy nhất mô tả mọi hàm.
- Phải dùng tất cả các phép toán của cơ sở trong mỗi biểu thức.

Nếu \(B\) đầy đủ, mọi tập phép toán chứa \(B\) cũng đầy đủ. Thêm phép toán không làm mất những cách biểu diễn đã có.

Tính đầy đủ hàm nói về khả năng biểu diễn các hàm, khác với tính đầy đủ của một hệ suy diễn dùng để chứng minh mệnh đề.

## 3. Vì sao AND, OR, NOT tạo cơ sở đầy đủ?

Xét hàm Boolean \(f(x_1,\ldots,x_n)\). Với mỗi bộ đầu vào \(a=(a_1,\ldots,a_n)\) mà \(f(a)=1\), tạo một hạng:

\[
m_a=\ell_1\land\ell_2\land\cdots\land\ell_n,
\]

trong đó:

\[
\ell_i=
\begin{cases}
x_i,&a_i=1,\\
\neg x_i,&a_i=0.
\end{cases}
\]

Hạng \(m_a\) đúng ở đúng một bộ đầu vào: bộ \(a\).

Lấy OR của tất cả các hạng ứng với các dòng đầu ra bằng \(1\):

\[
f=\bigvee_{a:\,f(a)=1}m_a.
\]

Đây là một dạng tổng các tích của hàm. Mọi hạng chỉ dùng AND và NOT; việc nối các hạng dùng OR. Vì vậy AND, OR, NOT biểu diễn được hàm bất kỳ.

### 3.1. Ví dụ hàm XOR

| \(x\) | \(y\) | \(f(x,y)\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Các dòng có đầu ra \(1\) cho:

\[
f(x,y)=(\neg x\land y)\lor(x\land\neg y).
\]

Vậy XOR không cần là một phép toán cơ sở riêng để biểu diễn được bằng AND, OR, NOT.

### 3.2. Hai hàm hằng

Nếu hàm luôn bằng \(0\), không có dòng đầu ra \(1\). Thay vì cần một cổng hằng sẵn có, với \(n\geq1\) có thể dùng:

\[
0=x_1\land\neg x_1.
\]

Hàm luôn bằng \(1\) được biểu diễn bằng:

\[
1=x_1\lor\neg x_1.
\]

Các biểu thức vẫn nhận biến đầu vào nhưng kết quả không phụ thuộc giá trị của biến. Điều này xử lý các hàm hằng trong quy ước bài học mà không giả định được cấp miễn phí hằng \(0,1\).

### 3.3. Chứng minh tồn tại chưa bảo đảm biểu thức ngắn

Trong trường hợp trực tiếp, có thể cần tới \(2^n\) hạng và mỗi hạng có \(n\) literal. Kích thước biểu thức có thể ở mức \(O(n2^n)\).

Chứng minh này bảo đảm biểu diễn tồn tại, nhưng chưa tối ưu số cổng, độ sâu hoặc mức chia sẻ biểu thức con. Đó là những bài toán thiết kế khác.

## 4. AND với NOT, hoặc OR với NOT, cũng đủ

Luật De Morgan cho:

\[
x\lor y=\neg(\neg x\land\neg y).
\]

Do đó, nếu có AND và NOT, ta dựng được OR. Khi đã dựng đủ AND, OR, NOT, có thể biểu diễn mọi hàm theo phần trước.

Tương tự:

\[
x\land y=\neg(\neg x\lor\neg y),
\]

nên OR và NOT cũng tạo cơ sở đầy đủ.

Phương pháp chứng minh chung là:

1. Chọn một cơ sở đã biết đầy đủ.
2. Biểu diễn từng phép toán của cơ sở đó bằng tập phép toán đang xét.
3. Thay thế từng nút của một biểu thức bằng biểu thức tương ứng.

Việc thay thế hữu hạn bảo toàn hàm được biểu diễn, nên tập mới cũng đầy đủ.

## 5. NAND là một cơ sở chỉ có một phép toán

Định nghĩa:

\[
x\uparrow y=\neg(x\land y).
\]

Đây là phép NAND, còn gọi là phép Sheffer.

| \(x\) | \(y\) | \(x\uparrow y\) |
|---:|---:|---:|
| 0 | 0 | 1 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

### 5.1. Tạo NOT

Nối cùng \(x\) vào cả hai đầu vào:

\[
\boxed{\neg x=x\uparrow x.}
\]

Vì \(x\land x=x\), phủ định tích cho \(\neg x\).

### 5.2. Tạo AND

Đặt \(t=x\uparrow y=\neg(x\land y)\). Phủ định \(t\) bằng NAND tự nối:

\[
\boxed{x\land y=(x\uparrow y)\uparrow(x\uparrow y).}
\]

Trong mạch có chia sẻ kết quả trung gian, tính \(t\) một lần rồi nối nó vào hai đầu vào của cổng kế tiếp.

### 5.3. Tạo OR

Theo De Morgan:

\[
x\lor y=\neg(\neg x\land\neg y).
\]

Thay hai phủ định bằng NAND:

\[
\boxed{x\lor y=(x\uparrow x)\uparrow(y\uparrow y).}
\]

Như vậy chỉ dùng NAND đã tạo được NOT, AND, OR. Kết hợp chứng minh cơ sở ba phép toán đầy đủ, suy ra:

\[
\boxed{\{\operatorname{NAND}\}\text{ đầy đủ hàm}.}
\]

### 5.4. Tạo hằng bằng NAND

Với một đầu vào \(x\), đặt:

\[
p=x\uparrow x=\neg x,
\]

\[
t=x\uparrow p=1,
\]

\[
z=t\uparrow t=0.
\]

Dù dùng đầu vào \(x\), hai kết quả cuối không phụ thuộc giá trị của nó. Không cần giả định có sẵn cổng hằng trong chứng minh NAND đầy đủ.

## 6. NOR cũng là một cơ sở một phép toán

Định nghĩa:

\[
x\downarrow y=\neg(x\lor y).
\]

Bảng chân trị:

| \(x\) | \(y\) | \(x\downarrow y\) |
|---:|---:|---:|
| 0 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 0 |

Ta có:

\[
\boxed{\neg x=x\downarrow x,}
\]

\[
\boxed{x\lor y=(x\downarrow y)\downarrow(x\downarrow y),}
\]

\[
\boxed{x\land y=(x\downarrow x)\downarrow(y\downarrow y).}
\]

Vậy NOR dựng được ba phép toán cơ bản và:

\[
\boxed{\{\operatorname{NOR}\}\text{ đầy đủ hàm}.}
\]

Ví dụ tạo hằng: \(x\downarrow(x\downarrow x)=0\), rồi NOR kết quả đó với chính nó để tạo \(1\).

## 7. Tổng hợp một hàm bằng NAND

Cho:

\[
F(a,b,c)=(a\land b)\lor c.
\]

Thay theo công thức dựng OR và AND sẽ cho một biểu thức NAND hợp lệ. Tuy nhiên, có thể nhận ra một cách ngắn hơn bằng De Morgan:

\[
F=\neg\bigl(\neg(a\land b)\land\neg c\bigr).
\]

Đặt:

\[
t_1=a\uparrow b,
\qquad t_2=c\uparrow c.
\]

Khi đó:

\[
\boxed{F=t_1\uparrow t_2.}
\]

Mạch dùng ba cổng NAND hai đầu vào:

```mermaid
flowchart LR
    A[a] --> N1[NAND]
    B[b] --> N1
    C[c] --> N2["NAND: hai đầu vào cùng c"]
    N1 --> N3[NAND]
    N2 --> N3
    N3 --> F["F = ab OR c"]
```

Chứng minh tính đầy đủ cung cấp khả năng xây mạch; các đẳng thức Boolean giúp giảm số cổng trong một cách xây cụ thể. Hai bước này có liên quan nhưng không đồng nhất.

### 7.1. NAND không kết hợp

Không được bỏ ngoặc như với AND hoặc OR. Chẳng hạn:

\[
(0\uparrow0)\uparrow1=0,
\]

nhưng:

\[
0\uparrow(0\uparrow1)=1.
\]

Vì thế, chuỗi NAND hai đầu vào không được tự động hiểu là một NAND nhiều đầu vào. Khi chuyển biểu thức thành cổng, phải giữ đúng cấu trúc ghép.

### 7.2. XOR bằng bốn NAND có chia sẻ

Một cách dựng là:

\[
t=x\uparrow y,
\qquad u=x\uparrow t,
\qquad v=y\uparrow t,
\]

\[
x\oplus y=u\uparrow v.
\]

Kết quả trung gian \(t\) được dùng ở hai nơi. Nếu viết thành cây công thức rồi chép lại toàn bộ mỗi biểu thức con, số lần xuất hiện ký hiệu có thể lớn hơn số cổng trong mạch có chia sẻ.

## 8. Kiểm tra phép dựng bằng Java

```java
public class CompleteBooleanBasis {
    static boolean nand(boolean x, boolean y) {
        return !(x && y);
    }

    static boolean notFromNand(boolean x) {
        return nand(x, x);
    }

    static boolean andFromNand(boolean x, boolean y) {
        boolean t = nand(x, y);
        return nand(t, t);
    }

    static boolean orFromNand(boolean x, boolean y) {
        return nand(nand(x, x), nand(y, y));
    }

    static boolean synthesized(boolean a, boolean b, boolean c) {
        return nand(nand(a, b), nand(c, c));
    }

    public static void main(String[] args) {
        for (int mask = 0; mask < 4; mask++) {
            boolean x = (mask & 2) != 0;
            boolean y = (mask & 1) != 0;
            if (notFromNand(x) != !x
                    || andFromNand(x, y) != (x && y)
                    || orFromNand(x, y) != (x || y)) {
                throw new AssertionError("Incorrect NAND construction");
            }
        }

        for (int mask = 0; mask < 8; mask++) {
            boolean a = (mask & 4) != 0;
            boolean b = (mask & 2) != 0;
            boolean c = (mask & 1) != 0;
            if (synthesized(a, b, c) != ((a && b) || c)) {
                throw new AssertionError("Incorrect synthesized function");
            }
        }
        System.out.println("All finite truth tables checked");
    }
}
```

Đoạn mã kiểm tra đầy đủ bảng chân trị của các phép dựng cụ thể. Chứng minh rằng NAND biểu diễn được mọi hàm vẫn cần hai phần tổng quát: dựng được AND, OR, NOT và biết ba phép toán đó tạo mọi hàm bằng tổng các tích.

Vì vậy, kiểm tra một danh sách hàm mẫu không tự thay thế được chứng minh đầy đủ hàm cho mọi số biến.

## 9. Chứng minh không đầy đủ bằng tính chất bất biến

Để chứng minh một cơ sở không đầy đủ, có thể tìm một tính chất mà:

1. Mọi phép toán trong cơ sở đều có.
2. Việc ghép biểu thức giữ tính chất đó.
3. Có ít nhất một hàm Boolean không có tính chất đó.

Khi ấy mọi hàm dựng được đều nằm trong một lớp hẹp, nên không thể là toàn bộ các hàm Boolean.

### 9.1. AND và OR không tạo được NOT

Sắp thứ tự hai giá trị \(0\leq1\). Một hàm \(f\) là **đơn điệu** nếu tăng từng đầu vào từ \(0\) lên \(1\) không làm đầu ra giảm từ \(1\) xuống \(0\).

AND và OR đều đơn điệu. Hàm hằng cũng đơn điệu, và hợp thành các hàm đơn điệu vẫn đơn điệu. Vì vậy mọi biểu thức chỉ dùng AND, OR, \(0,1\) đều đơn điệu.

Nhưng NOT không đơn điệu:

\[
0\leq1,
\qquad\neg0=1\nleq0=\neg1.
\]

Do đó:

\[
\{\land,\lor,0,1\}\text{ không đầy đủ hàm}.
\]

Nhiều phép toán không tự đồng nghĩa với đủ khả năng biểu diễn.

### 9.2. Chỉ dùng XOR và NOT vẫn chưa đủ

Mọi biểu thức dùng XOR, NOT và các hằng đều có dạng **affine trên \(\mathbb F_2\)**:

\[
f(x_1,\ldots,x_n)
=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n,
\]

với \(c,a_i\in\{0,1\}\). Trong công thức này, \(a_i\) chỉ chọn có hoặc không dùng biến; không có tích giữa hai biến khác nhau.

Lý do là NOT có dạng \(\neg x=1\oplus x\), còn XOR hai biểu thức affine vẫn affine. Việc lặp biến cũng không tạo tích mới vì \(x\oplus x=0\).

AND hai biến không affine. Nếu:

\[
xy=c\oplus ax\oplus by,
\]

thì thế \((0,0)\), \((1,0)\), \((0,1)\) lần lượt cho \(c=a=b=0\). Nhưng khi \((x,y)=(1,1)\), vế trái bằng \(1\), vế phải bằng \(0\), mâu thuẫn.

Vì vậy \(\{\oplus,\neg,0,1\}\) không đầy đủ, dù nó tạo được phủ định.

### 9.3. Bảo toàn \(0\) hoặc \(1\)

Nếu mọi phép toán cơ sở đều gửi bộ toàn \(0\) về \(0\), và không có hằng hoặc phép toán phá tính chất này, thì mọi biểu thức dựng được cũng bảo toàn \(0\). Nó không thể tạo NOT, vì NOT gửi \(0\) về \(1\).

Tương tự, nếu mọi phép toán đều bảo toàn \(1\), chúng không thể tạo một hàm gửi bộ toàn \(1\) về \(0\).

Ví dụ phép kéo theo:

\[
x\to y=\neg x\lor y
\]

bảo toàn \(1\), vì \(1\to1=1\). Chỉ phép kéo theo, không cho sẵn hằng \(0\), không tạo một cơ sở đầy đủ.

Nếu bổ sung \(0\), ta có \(\neg x=x\to0\), rồi \(x\lor y=(\neg x)\to y\). Khi ấy dựng được OR, NOT và cơ sở trở thành đầy đủ. Việc hằng nào được cấp sẵn có thể đổi kết luận.

## 10. Bức tranh tổng quát: tiêu chuẩn Post

Một kết quả phân loại sâu hơn cho các hàm Boolean là **tiêu chuẩn Post**. Xét năm lớp hàm:

| Lớp | Điều kiện |
|---|---|
| Bảo toàn \(0\) | \(f(0,\ldots,0)=0\) |
| Bảo toàn \(1\) | \(f(1,\ldots,1)=1\) |
| Đơn điệu | Tăng các tọa độ đầu vào không làm đầu ra giảm |
| Tự đối ngẫu | \(f(\neg x_1,\ldots,\neg x_n)=\neg f(x_1,\ldots,x_n)\) |
| Affine | \(f=c\oplus a_1x_1\oplus\cdots\oplus a_nx_n\) |

Một tập phép toán Boolean đầy đủ hàm khi và chỉ khi nó **không nằm trọn trong bất kỳ lớp nào trong năm lớp trên**. Khi có hằng được cho sẵn, xem chúng như các hàm hằng để xét các điều kiện tương ứng.

Điều đó có nghĩa với mỗi lớp, phải có ít nhất một phép toán trong cơ sở nằm ngoài lớp ấy. Các phép toán làm chứng có thể khác nhau; không bắt buộc tồn tại một phép toán duy nhất phá cả năm điều kiện.

Bài học đã chứng minh trực tiếp một số rào cản và các cơ sở NAND, NOR. Phần “đủ” của tiêu chuẩn Post là một định lý phân loại tổng quát hơn, không suy ra chỉ bằng việc thử một số bảng chân trị. Khi chưa sử dụng định lý này, cách dựng AND, OR, NOT vẫn là phương pháp cụ thể, dễ kiểm tra để chứng minh tính đầy đủ.

## 11. So sánh một số cơ sở

| Tập phép toán | Đầy đủ? | Lý do chính |
|---|---|---|
| \(\{\land,\lor,\neg\}\) | Có | Dựng được mọi hàm bằng tổng các tích |
| \(\{\land,\neg\}\) | Có | Dựng OR bằng De Morgan |
| \(\{\lor,\neg\}\) | Có | Dựng AND bằng De Morgan |
| \(\{\uparrow\}\) | Có | Dựng NOT, AND, OR bằng NAND |
| \(\{\downarrow\}\) | Có | Dựng NOT, OR, AND bằng NOR |
| \(\{\land,\lor,0,1\}\) | Không | Mọi hàm dựng được đều đơn điệu |
| \(\{\oplus,\neg,0,1\}\) | Không | Chỉ dựng được các hàm affine |
| \(\{\to\}\) | Không | Bảo toàn \(1\) |
| \(\{\to,0\}\) | Có | Tạo NOT, rồi tạo OR |

Đây là các kết luận về những giả thiết đầu vào và hằng đã nêu. Nếu thay quy tắc ghép, cấm dùng lặp biến hoặc cấp thêm hằng, cần xem lại mô hình thay vì giữ nguyên kết luận một cách máy móc.

## 12. Ý nghĩa và giới hạn trong thiết kế mạch

Nếu một thư viện cổng chỉ có NAND, tính đầy đủ bảo đảm có thể dựng mọi hàm tổ hợp hữu hạn biến. Với nhiều đầu ra, dựng từng hàm đầu ra rồi chia sẻ các phần tính chung khi phù hợp.

Tuy nhiên, một cơ sở đầy đủ chưa cho biết:

- Số cổng cần dùng.
- Độ sâu đường tính toán.
- Mức chia sẻ tín hiệu và số nơi một tín hiệu được sử dụng.
- Độ trễ hoặc tài nguyên của cách triển khai cụ thể.

Một phép toán riêng như XOR có thể giúp biểu thức ngắn hơn dù NAND đã đủ về khả năng biểu diễn.

Mô hình đang xét là hàm tổ hợp: đầu ra được xác định bởi bộ đầu vào hiện tại. Bộ nhớ hoặc trạng thái phụ thuộc lịch sử cần được mô hình hóa thêm. Tính đầy đủ của cổng tổ hợp không tự cung cấp một mô hình thời gian hay bộ nhớ.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có nhiều phép toán thì chắc chắn đầy đủ | AND, OR và các hằng vẫn chỉ tạo hàm đơn điệu |
| Có NOT là đủ | XOR cùng NOT vẫn chỉ tạo hàm affine |
| NAND cần thêm NOT để đầy đủ | NOT được tạo bằng cách nối cùng một đầu vào vào NAND |
| Hàm hằng bắt buộc phải có cổng hằng sẵn | Với ít nhất một đầu vào, NAND hoặc NOR có thể tạo đầu ra hằng |
| Tạo được vài hàm mẫu là chứng minh đầy đủ | Cần một lập luận bao quát mọi hàm hữu hạn biến |
| NAND và NOR có tính kết hợp | Phải giữ ngoặc và cách ghép cổng |
| Đầy đủ nghĩa là luôn cho mạch nhỏ nhất | Đó là khả năng biểu diễn, không phải bảo đảm tối ưu |
| Hằng \(0,1\) không ảnh hưởng kết luận | Bổ sung hằng có thể phá tính chất bất biến và đổi khả năng biểu diễn |
| Một tính chất bất biến bị phá là đủ kết luận đầy đủ | Cần một chứng minh dựng cơ sở đầy đủ hoặc một tiêu chuẩn tổng quát phù hợp |

## 14. Bài tập tự kiểm tra

### Bài 1. Dựng NOT và AND

Viết NOT \(x\) và AND \(x,y\) chỉ bằng NAND.

**Đáp án:**

\[
\neg x=x\uparrow x,
\qquad
x\land y=(x\uparrow y)\uparrow(x\uparrow y).
\]

### Bài 2. Dựng AND bằng NOR

Biểu diễn \(x\land y\) bằng NOR.

**Đáp án:** \((x\downarrow x)\downarrow(y\downarrow y)\), theo De Morgan.

### Bài 3. Một cơ sở thiếu phủ định

Vì sao AND và OR không tạo được NOT, dù cho phép cả \(0,1\)?

**Đáp án:** Mọi phép toán đó đơn điệu và ghép chúng vẫn đơn điệu, trong khi NOT không đơn điệu.

### Bài 4. XOR với NOT

Tập \(\{\oplus,\neg\}\) có đầy đủ không?

**Đáp án:** Không. Mọi hàm dựng được vẫn affine, trong khi AND không affine. Việc có thể tạo phủ định chưa đủ.

### Bài 5. Ảnh hưởng của hằng

Vì sao thêm hằng \(0\) vào phép kéo theo làm cơ sở đầy đủ?

**Lời giải:** \(x\to0=\neg x\). Khi có NOT, dựng OR bằng \((\neg x)\to y=x\lor y\). OR và NOT đã là cơ sở đầy đủ.

### Bài 6. Giữ đúng ngoặc

Tính \((0\uparrow0)\uparrow1\) và \(0\uparrow(0\uparrow1)\). Có thể bỏ ngoặc không?

**Đáp án:** Hai kết quả lần lượt là \(0\) và \(1\). Không thể bỏ ngoặc tùy ý vì NAND không kết hợp.

### Bài 7. Một biểu thức NAND ngắn

Dựng \(F(a,b,c)=(a\land b)\lor c\) bằng ba cổng NAND hai đầu vào.

**Đáp án:** Tính \(t_1=a\uparrow b\), \(t_2=c\uparrow c\), rồi \(F=t_1\uparrow t_2\).

### Bài 8. Khả năng biểu diễn và độ phức tạp

Nếu một cơ sở đầy đủ, có thể kết luận mọi hàm \(n\) biến đều có biểu thức với số cổng đa thức theo \(n\) không?

**Đáp án:** Không. Định nghĩa chỉ bảo đảm tồn tại một biểu thức hữu hạn cho từng hàm, không đưa ra giới hạn đa thức về kích thước.

## 15. Các mốc cần nắm

Tập phép toán đầy đủ hàm biểu diễn được mọi hàm Boolean hữu hạn biến bằng cách ghép hữu hạn các phép toán. AND, OR, NOT đầy đủ nhờ cách dựng từ bảng chân trị; NAND và NOR riêng lẻ đầy đủ vì dựng lại được ba phép toán này.

Để bác bỏ tính đầy đủ, tìm một tính chất được mọi phép toán cơ sở giữ lại và được bảo toàn khi ghép, như đơn điệu, affine hoặc bảo toàn một hằng. Khi áp dụng vào tính toán, cần giữ rõ vai trò của hằng, khả năng dùng lặp đầu vào và sự khác nhau giữa biểu diễn được một hàm với triển khai nó hiệu quả.