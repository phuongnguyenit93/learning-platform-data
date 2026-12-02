# Mô hình phân cấp, cây quyết định và biểu thức toán học

Cây có gốc không chỉ là một tập nút được vẽ theo từng tầng. Ý nghĩa của nút và cạnh quyết định cách đọc cấu trúc: một cạnh có thể nói “thuộc về”, “nếu điều kiện này đúng thì đi tiếp”, hoặc “đây là toán hạng thứ nhất”.

Trong chương **Cây**, bài này dùng ba mô hình phổ biến để nối định nghĩa toán học với ứng dụng: phân cấp, cây quyết định và cây biểu thức. Trọng tâm là xác định cấu trúc nào thực sự là cây, ý nghĩa của đường đi và cách chứng minh một phép xử lý trên cây cho kết quả đúng.

## 1. Khung chung: cây có gốc

Một cây có gốc hữu hạn, không rỗng gồm một tập nút và một gốc r. Mỗi nút khác gốc có đúng một cha, và có đúng một đường đi từ gốc đến mỗi nút.

Nếu cây có n nút thì có n−1 cạnh. Các cạnh có thể được trình bày bằng mũi tên từ cha xuống con, nhưng ý nghĩa nghiệp vụ của mũi tên phải được định nghĩa riêng.

Theo quy ước đếm cạnh:

- Độ sâu gốc bằng 0.
- Độ sâu một nút là số cạnh từ gốc đến nó.
- Lá là nút không có con.
- Chiều cao cây là độ sâu lớn nhất.

Cùng cấu trúc cây có thể mang những ý nghĩa rất khác nhau. Không được suy ra cách xử lý chỉ từ hình dạng của sơ đồ.

## 2. Mô hình phân cấp

### 2.1. Nút là thành phần, cạnh là quan hệ cha–con

Một mô hình phân cấp dạng cây thường có:

- Gốc biểu diễn toàn bộ hệ thống hoặc một phạm vi tổng thể.
- Nút con biểu diễn thành phần trực tiếp thuộc nút cha.
- Lá biểu diễn thành phần không tiếp tục phân rã trong mô hình đang xét.

Ví dụ:

```mermaid
flowchart TD
    App[Ứng dụng] --> API[API]
    App --> Web[Web]
    App --> Data[Dữ liệu]
    API --> Auth[Xác thực]
    API --> Search[Tìm kiếm]
    Web --> Home[Trang chính]
    Web --> Profile[Trang hồ sơ]
```

Đường từ gốc đến một nút mô tả chuỗi phạm vi chứa nút đó. Ví dụ:

```text
Ứng dụng -> API -> Xác thực
```

Trong mô hình này, độ sâu mô tả số mức phân rã từ toàn hệ thống, không phải thời gian xử lý hay mức độ quan trọng.

### 2.2. Khi nào một phân cấp là cây?

Muốn dùng mô hình cây cho toàn bộ cấu trúc, cần kiểm tra:

1. Có một gốc chung cho mọi nút.
2. Mỗi nút khác gốc có đúng một cha theo quan hệ đang mô hình hóa.
3. Không có vòng cha–con.
4. Mọi nút đều đi tới được từ gốc.

Một nút không có cha nhưng không phải gốc sẽ tạo một phần rời. Nếu có nhiều gốc độc lập, cấu trúc phù hợp hơn với một rừng, trừ khi ta chủ động thêm một gốc tổng hợp và giải thích ý nghĩa của nó.

### 2.3. Quan hệ nhiều cha không còn là cây

Giả sử một thành phần dùng chung được xem là con của cả API và Web. Nếu đó là **cùng một đối tượng**, nó có hai cha, nên cấu trúc không còn là cây thông thường.

Có thể lựa chọn mô hình theo mục tiêu:

- Chọn một quan hệ sở hữu chính duy nhất để tạo cây phân cấp.
- Giữ các quan hệ tham chiếu dùng chung trong một đồ thị riêng.
- Nếu cần biểu diễn đầy đủ phụ thuộc, dùng một đồ thị, có thể là đồ thị có hướng không chu trình nếu không có vòng phụ thuộc.

Sao chép cùng một tên ở hai nhánh không tự giải quyết bài toán danh tính. Phải nói rõ đó là hai bản sao độc lập hay hai lần tham chiếu đến cùng một đối tượng.

### 2.4. Lá phụ thuộc mức độ mô hình hóa

Một mục đang là lá có thể chứa cấu trúc bên trong chưa được đưa vào mô hình. Ví dụ, “Xác thực” là lá ở sơ đồ trên, nhưng có thể được phân rã tiếp thành các thành phần nhỏ hơn.

Vì vậy, lá nghĩa là “không có con trong cây đang xét”, không nhất thiết là “không thể phân chia trong thực tế”.

## 3. Cây quyết định

### 3.1. Thành phần của mô hình

Trong một cây quyết định xác định:

- Nút trong là một câu hỏi hoặc phép kiểm tra.
- Cạnh ra được gắn điều kiện hoặc kết quả của phép kiểm tra.
- Lá chứa kết luận hoặc kết quả đầu ra.

Một đầu vào bắt đầu từ gốc, đi theo cạnh phù hợp sau mỗi phép kiểm tra và dừng ở một lá.

Khác cây phân cấp, đi từ cha xuống con ở đây không có nghĩa “thuộc về”. Nó mô tả luồng xử lý phụ thuộc vào dữ liệu đầu vào.

### 3.2. Ví dụ phân loại dấu của số nguyên

Xét miền đầu vào là các số nguyên x:

```mermaid
flowchart TD
    Q1{x < 0?} -->|Có| N[Số âm]
    Q1 -->|Không| Q2{x = 0?}
    Q2 -->|Có| Z[Số không]
    Q2 -->|Không| P[Số dương]
```

Các đường tới lá tương ứng với:

| Lá | Các điều kiện trên đường đi | Kết luận |
|---|---|---|
| Số âm | \(x<0\) | x âm |
| Số không | \(x\ge0\) và \(x=0\) | x bằng 0 |
| Số dương | \(x\ge0\) và \(x\ne0\) | x dương |

Mỗi đường từ gốc đến lá là một phép hội các điều kiện. Tập đầu vào được cây phân chia thành các vùng ứng với những đường đi đó.

### 3.3. Điều kiện xác định và đầy đủ

Tại mỗi nút kiểm tra, các nhánh cần:

- Không chồng lấn trên miền đầu vào đang có thể tới nút: một đầu vào không bị buộc đi hai nhánh khác nhau.
- Bao phủ mọi trường hợp hợp lệ có thể tới nút: không có đầu vào bị kẹt vì thiếu nhánh.

Ngoài ra, các nhãn kết luận tại lá phải đúng với các điều kiện đã tích lũy trên đường đi.

Nếu một nhánh không thể xảy ra vì mâu thuẫn với điều kiện phía trên, nó là nhánh không tới được và không cung cấp một trường hợp đầu vào thực sự mới.

## 4. Độ sâu và chi phí của cây quyết định

Nếu mỗi nút trong thực hiện một phép kiểm tra có cùng đơn vị chi phí, số kiểm tra để tới một lá bằng độ sâu của lá.

Trong ví dụ phân loại dấu:

- Số âm dừng sau một kiểm tra.
- Số 0 và số dương dừng sau hai kiểm tra.
- Trường hợp xấu nhất dùng hai kiểm tra, bằng chiều cao cây.

### 4.1. Chi phí trung bình cần phân bố đầu vào

Gọi các lá là \(\ell_1,\ldots,\ell_t\), với xác suất đi tới tương ứng \(p_1,\ldots,p_t\). Nếu các xác suất cộng lại bằng 1, số kiểm tra kỳ vọng là:

\[
\boxed{\mathbb E[D]=\sum_{i=1}^{t}p_i d(\ell_i).}
\]

Không thể suy ra chi phí trung bình chỉ từ chiều cao nếu chưa biết cách đầu vào phân bố giữa các lá.

Nếu các phép kiểm tra có chi phí khác nhau, cần cộng chi phí các nút đã đi qua. Độ sâu khi đó đếm số phép kiểm tra nhưng chưa trực tiếp bằng tổng thời gian.

### 4.2. Số lá và cận chiều cao

Nếu mỗi nút trong có nhiều nhất b nhánh, với \(b\ge2\), và chiều cao không quá h, cây có nhiều nhất:

\[
b^h
\]

lá.

Nếu cần phân biệt N trường hợp mà mỗi trường hợp phải dẫn tới một lá riêng biệt, ta cần ít nhất N lá. Do đó:

\[
N\le b^h
\quad\Longrightarrow\quad
\boxed{h\ge\lceil\log_bN\rceil.}
\]

Đây là cận dưới về số kiểm tra trong trường hợp xấu nhất. Nó không nói một cây quyết định cụ thể sẽ đạt được cận đó.

Các trường hợp cần phân biệt phải thực sự đòi hỏi kết quả hoặc cách xử lý khác nhau. Nếu nhiều đầu vào được phép có cùng kết quả, không cần một lá riêng cho từng giá trị đầu vào.

## 5. Cây quyết định trong phân tích thuật toán so sánh

Xét sắp xếp n khóa phân biệt chỉ bằng các phép so sánh giữa khóa.

Có n! thứ tự tương đối có thể có của đầu vào. Để xác định kết quả sắp xếp đúng, cây quyết định phải phân biệt những khả năng đó. Mỗi phép so sánh hai khóa phân biệt có hai kết quả có thể xảy ra: nhỏ hơn hoặc lớn hơn.

Nếu h là số so sánh trong trường hợp xấu nhất:

\[
2^h\ge n!,
\]

nên:

\[
\boxed{h\ge\lceil\log_2(n!)\rceil.}
\]

Cận này tăng theo bậc \(n\log n\). Chẳng hạn, xét ít nhất khoảng một nửa các thừa số lớn nhất trong n!, mỗi thừa số có độ lớn cỡ n, đã cho một cận logarit tổng cỡ \(n\log n\).

Với n=3, có 6 thứ tự tương đối, nên hai so sánh chỉ phân biệt tối đa 4 lá và không thể luôn đủ. Trường hợp xấu nhất cần ít nhất 3 so sánh.

Lập luận áp dụng cho mô hình sắp xếp dựa trên so sánh và các khóa phân biệt. Nó không tự tạo một cận cho mọi thuật toán dùng thêm thông tin khác về miền giá trị, chẳng hạn xử lý theo chữ số hoặc đếm tần suất.

Ví dụ này cho thấy chiều cao cây quyết định có thể dùng để chứng minh giới hạn của cả một mô hình thuật toán, thay vì chỉ phân tích một chương trình cụ thể.

## 6. Cây biểu thức toán học

### 6.1. Nút là toán tử hoặc toán hạng

Trong cây biểu thức:

- Lá thường là hằng số hoặc biến.
- Nút trong là toán tử hoặc lời gọi hàm.
- Các con là các toán hạng hoặc đối số.

Một nút biểu diễn toàn bộ biểu thức con nằm trong cây con gốc tại nút đó.

Ví dụ:

\[
(3+5)\times(10-4)
\]

được biểu diễn bởi:

```mermaid
flowchart TD
    Mul[Nhân] --> Add[Cộng]
    Mul --> Sub[Trừ]
    Add --> N3[3]
    Add --> N5[5]
    Sub --> N10[10]
    Sub --> N4[4]
```

Gốc là phép nhân. Cây con trái là \(3+5\), cây con phải là \(10-4\).

Cây có 4 lá, 3 nút trong, tổng cộng 7 nút. Chiều cao theo cạnh là 2.

### 6.2. Thứ tự các con mang ý nghĩa

Với toán tử hai ngôi, phải phân biệt toán hạng trái và phải:

\[
a-b\ne b-a
\]

nói chung. Vì vậy cây biểu thức thường là cây có thứ tự.

Hai cạnh đi ra từ một phép trừ cần được hiểu là “toán hạng trái” và “toán hạng phải”, không chỉ là hai liên kết không có vai trò.

Ngay cả với phép cộng hoặc nhân có tính giao hoán trên các số thông thường, cây cú pháp vẫn có thể giữ thứ tự viết ban đầu. Nếu muốn đồng nhất các biểu thức qua giao hoán, đó là một bước biến đổi hoặc một quan hệ tương đương bổ sung.

### 6.3. Số con là số ngôi của toán tử

- Phép đổi dấu \(-x\) có một toán hạng.
- Phép trừ \(a-b\) có hai toán hạng.
- Một lời gọi \(f(a,b,c)\) có ba đối số.

Do đó, không phải mọi cây biểu thức đều là cây nhị phân. Tính nhị phân đến từ việc chỉ dùng các toán tử một hoặc hai ngôi theo cách biểu diễn đã chọn.

Nếu mọi nút trong đều là toán tử hai ngôi, cây là nhị phân đầy đủ. Với J nút trong và L lá:

\[
L=J+1.
\]

## 7. Cấu trúc cây xác định thứ tự tính

### 7.1. Dấu ngoặc và độ ưu tiên

Biểu thức:

\[
(3+5)\times(10-4)
\]

có giá trị 48. Nếu viết thành:

\[
3+5\times10-4,
\]

theo độ ưu tiên thông thường của phép nhân, giá trị là 49. Hai chuỗi biểu thức không có cùng cây cấu trúc.

Cây biểu thức làm rõ phép nào là gốc và các toán hạng của mỗi phép, nên không cần suy đoán lại độ ưu tiên khi đánh giá cây đã được xây dựng đúng.

### 7.2. Tính kết hợp không được giả định cho mọi toán tử

Hai cấu trúc:

\[
(a-b)-c
\]

và:

\[
a-(b-c)
\]

có cây khác nhau và thường có giá trị khác nhau. Với a=10, b=3, c=2, chúng cho 5 và 9.

Việc chuyển cách đặt ngoặc phải dựa trên tính chất đại số được phép dùng, không chỉ vì số lượng toán tử và toán hạng giống nhau.

### 7.3. Cây cú pháp trừu tượng và cây phân tích

Một cây phân tích theo văn phạm có thể chứa các nút dành cho quy tắc ngữ pháp, dấu ngoặc hoặc những tầng trung gian.

Một cây cú pháp trừu tượng, thường gọi AST, thường giữ các cấu trúc có ý nghĩa như toán tử, biến và hằng số, đồng thời bỏ bớt chi tiết cú pháp không cần thiết cho bước xử lý sau.

Vì vậy, cùng một biểu thức có thể có những cây biểu diễn khác nhau tùy mức trừu tượng. Phải xác định đang đếm nút cú pháp, token hay toán tử trước khi phân tích kích thước và chiều cao.

## 8. Đánh giá cây biểu thức từ dưới lên

Muốn tính một nút toán tử, trước hết phải biết giá trị các cây con. Do đó cách xử lý tự nhiên là hậu thứ tự:

1. Tính các toán hạng con.
2. Áp dụng toán tử của nút hiện tại.
3. Trả giá trị của toàn bộ biểu thức con.

Với ví dụ:

\[
3+5=8,
\qquad10-4=6,
\qquad8\times6=48.
\]

### 8.1. Ví dụ Java với số nguyên lớn

Đoạn mã minh họa chỉ hỗ trợ hằng số nguyên và ba phép cộng, trừ, nhân. Nó không xây dựng bộ phân tích chuỗi biểu thức.

```java
import java.math.BigInteger;
import java.util.Objects;

public final class ExpressionTree {
    public interface Expr {
        BigInteger evaluate();
    }

    public static final class Literal implements Expr {
        private final BigInteger value;

        public Literal(long value) {
            this.value = BigInteger.valueOf(value);
        }

        public BigInteger evaluate() {
            return value;
        }
    }

    public static final class Binary implements Expr {
        private final char operator;
        private final Expr left;
        private final Expr right;

        public Binary(char operator, Expr left, Expr right) {
            if (operator != '+' && operator != '-' && operator != '*') {
                throw new IllegalArgumentException("Toan tu khong ho tro");
            }
            this.operator = operator;
            this.left = Objects.requireNonNull(left);
            this.right = Objects.requireNonNull(right);
        }

        public BigInteger evaluate() {
            BigInteger a = left.evaluate();
            BigInteger b = right.evaluate();
            switch (operator) {
                case '+': return a.add(b);
                case '-': return a.subtract(b);
                case '*': return a.multiply(b);
                default: throw new IllegalStateException("Toan tu khong hop le");
            }
        }
    }
}
```

Chẳng hạn, trong mã sử dụng các lớp trên:

```java
ExpressionTree.Expr expression = new ExpressionTree.Binary('*',
    new ExpressionTree.Binary('+',
        new ExpressionTree.Literal(3), new ExpressionTree.Literal(5)),
    new ExpressionTree.Binary('-',
        new ExpressionTree.Literal(10), new ExpressionTree.Literal(4))
);

BigInteger result = expression.evaluate(); // 48
```

Dùng số nguyên lớn giữ tính chính xác của các phép toán nguyên trong phạm vi tài nguyên cho phép. Nếu bổ sung phép chia, số thực hoặc biến, phải định nghĩa thêm miền giá trị, môi trường gán biến và các trường hợp không hợp lệ tương ứng.

### 8.2. Chứng minh đúng bằng quy nạp cấu trúc

- **Cơ sở:** nút hằng số trả đúng giá trị được lưu.
- **Bước quy nạp:** giả sử hai cây con được đánh giá đúng. Nút cha lấy đúng hai giá trị theo vai trò trái–phải rồi áp dụng đúng toán tử, nên trả đúng giá trị biểu thức tại nút đó.

Mọi biểu thức trong mô hình được tạo hữu hạn từ các nút hằng và nút toán tử, nên lập luận bao phủ toàn bộ cây.

Đây là quy nạp theo cấu trúc: hình thức xây dựng đối tượng quyết định các trường hợp cần chứng minh.

### 8.3. Chi phí

Nếu cấu trúc đúng là cây n nút và mỗi nút được đánh giá một lần, có \(O(n)\) lần xử lý nút. Ngăn xếp đệ quy có thể có \(O(H+1)\) mức, với H là chiều cao.

Với số nguyên lớn, chi phí phép cộng hoặc nhân còn phụ thuộc độ dài các số. Vì vậy \(O(n)\) ở đây đếm số lần xử lý và số phép toán, không coi mọi phép nhân số lớn luôn có thời gian hằng số.

## 9. Cây hay đồ thị có chia sẻ biểu thức con?

Xét:

\[
(x+y)\times(x+y).
\]

Một cây cú pháp có thể chứa hai nút cộng riêng, mỗi nút có các lá x và y riêng theo từng lần xuất hiện.

Một biểu diễn có chia sẻ có thể để hai vị trí toán hạng của phép nhân cùng tham chiếu đến một nút cộng. Khi đó cấu trúc đối tượng có chia sẻ không còn là cây: nút cộng được dùng từ nhiều vị trí cha–con. Cần giữ vai trò của từng vị trí toán hạng trong biểu diễn đó.

Nếu không có vòng phụ thuộc, đây là một dạng đồ thị có hướng không chu trình. Có thể lưu kết quả của một biểu thức con để dùng lại, thay vì tính lại mỗi lần tham chiếu, khi các phép tính thuần và môi trường giá trị không thay đổi.

Nếu không phân biệt cây với đồ thị chia sẻ:

- Có thể đếm sai số nút thực sự được lưu.
- Có thể đánh giá cùng một nút nhiều lần dù biểu diễn chỉ lưu một bản.
- Có thể áp dụng sai kết luận n−1 cạnh của cây cho một cấu trúc không còn là cây.

Nếu xuất hiện vòng phụ thuộc, đánh giá đệ quy thông thường không còn được bảo đảm kết thúc. Cần kiểm tra cấu trúc hoặc sử dụng một mô hình giải quyết phụ thuộc khác.

## 10. Ba mô hình dùng cùng hình thức nhưng khác ngữ nghĩa

| Nội dung | Phân cấp | Cây quyết định | Cây biểu thức |
|---|---|---|---|
| Nút trong | Thành phần có thể phân rã | Phép kiểm tra | Toán tử hoặc hàm |
| Lá | Thành phần không phân rã tiếp trong mô hình | Kết luận | Hằng số hoặc biến |
| Cạnh | Quan hệ thuộc về hoặc cha–con | Kết quả của phép kiểm tra | Vị trí toán hạng |
| Đường từ gốc | Chuỗi phạm vi chứa | Chuỗi điều kiện được chọn | Chuỗi biểu thức bao quanh một biểu thức con |
| Cách xử lý thường gặp | Duyệt hoặc tổng hợp | Chọn một nhánh theo đầu vào | Đánh giá các con rồi kết hợp |
| Ý nghĩa độ sâu | Số mức phân cấp | Số kiểm tra để tới vị trí đó | Số tầng lồng cấu trúc |

Trong một lần xử lý đầu vào, cây quyết định thường chỉ chọn một nhánh ở mỗi phép kiểm tra. Cây biểu thức với các phép toán thông thường có thể phải đánh giá nhiều cây con để tính nút cha. Không nên dùng cùng một công thức chi phí chỉ vì cả hai đều là cây.

Một ngôn ngữ có phép toán điều kiện hoặc đánh giá ngắn mạch còn cần quy tắc riêng về những cây con nào thực sự được đánh giá.

## 11. Quy trình xây dựng mô hình

1. **Xác định đối tượng của một nút.** Đó là thực thể, câu hỏi, toán tử hay một lần xuất hiện trong cú pháp?
2. **Xác định ý nghĩa cạnh.** Là chứa, phụ thuộc, nhánh điều kiện hay vị trí toán hạng?
3. **Kiểm tra danh tính và số cha.** Một nút có thực sự chỉ thuộc một cha hay đang bị tham chiếu dùng chung?
4. **Xác định gốc và tính đi tới.** Mọi nút có nằm trong cùng một cây không?
5. **Xác định vai trò thứ tự con.** Đổi chỗ hai con có làm thay đổi ý nghĩa không?
6. **Định nghĩa ý nghĩa của lá.** Lá là kết luận, giá trị hay đơn vị chưa phân rã tiếp?
7. **Chọn đại lượng kích thước.** Số nút, số phép kiểm tra, số toán tử hoặc số mức có thể dẫn đến các phân tích khác nhau.
8. **Chứng minh phép xử lý.** Dùng điều kiện đường đi cho quyết định, hoặc quy nạp cấu trúc cho đánh giá biểu thức và tổng hợp cây.

Các bước này giúp tránh việc vẽ một sơ đồ có hình dạng cây rồi mặc định mọi tính chất của cây đều áp dụng cho dữ liệu thực tế.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Mọi hệ thống phân cấp đều là cây | Kiểm tra nhiều cha, vòng tham chiếu và các phần rời |
| Cùng tên ở hai nhánh nghĩa là cùng một nút | Phân biệt nhãn hiển thị với danh tính đối tượng |
| Cây quyết định có một lá cho mỗi đầu vào | Nhiều đầu vào có thể được phép chung kết luận |
| Chiều cao quyết định trực tiếp chi phí trung bình | Chi phí trung bình còn phụ thuộc phân bố đầu vào |
| Mọi nút có b con nên mọi đường đều cần cùng số kiểm tra | Số nhánh không buộc các lá cùng độ sâu |
| Đổi chỗ các con của cây biểu thức không đổi kết quả | Trừ, chia và nhiều hàm phụ thuộc thứ tự toán hạng |
| Cây cú pháp luôn giống cây phân tích văn phạm | Các mức trừu tượng có thể giữ những loại nút khác nhau |
| Cấu trúc chia sẻ vẫn có n−1 cạnh như cây | Chia sẻ có thể tạo đồ thị với nhiều cha hoặc nhiều vị trí tham chiếu |
| O(n) nút nghĩa là mọi phép tính mất tổng thời gian O(n) theo bit | Giá trị số lớn hoặc phép toán phức tạp cần phân tích chi phí riêng |

## 13. Bài tập tự luyện có lời giải

### Bài 1. Nhận diện nhiều cha

Một thành phần X là cùng một đối tượng, được hai thành phần A và B cùng tham chiếu. Nếu giữ cả hai quan hệ làm cạnh cha–con, cấu trúc có còn là cây không?

**Lời giải:** không theo định nghĩa cây thông thường, vì X có hai cha. Có thể dùng đồ thị có chia sẻ hoặc tách quan hệ sở hữu chính khỏi quan hệ tham chiếu.

### Bài 2. Đọc đường quyết định

Trong cây phân loại dấu, số nguyên x=7 đi qua những kiểm tra nào và tới lá nào?

**Lời giải:** kiểm tra x<0 cho kết quả không; kiểm tra x=0 cũng cho kết quả không. Đầu vào tới lá số dương sau hai kiểm tra.

### Bài 3. Cận số câu hỏi

Một cây quyết định có tối đa hai nhánh ở mỗi nút và cần phân biệt 9 trường hợp có kết quả riêng. Chiều cao ít nhất là bao nhiêu?

**Lời giải:**

\[
h\ge\lceil\log_2 9\rceil=4.
\]

Chiều cao 3 chỉ cho tối đa 8 lá nên chưa đủ.

### Bài 4. Cây biểu thức và thứ tự con

Tính hai biểu thức \((10-3)-2\) và \(10-(3-2)\). Vì sao không thể chỉ lưu một danh sách không có thứ tự gồm các số và phép trừ?

**Lời giải:** hai kết quả là 5 và 9. Cấu trúc lồng nhau cùng vai trò toán hạng trái–phải quyết định phép trừ nào được áp dụng vào giá trị nào. Danh sách không có thứ tự làm mất thông tin cần thiết.

### Bài 5. Đếm lá và toán tử

Một cây biểu thức chỉ dùng toán tử hai ngôi, có 6 nút toán tử. Có bao nhiêu lá?

**Lời giải:** cây nhị phân đầy đủ có:

\[
L=J+1=6+1=7.
\]

Nếu cho phép toán tử một ngôi hoặc số ngôi khác, phải kiểm tra lại công thức.

### Bài 6. Phân biệt chi phí của hai mô hình

Một cây quyết định và một cây biểu thức đều có n nút, chiều cao H. Có thể luôn nói một lần xử lý của cả hai đều thăm n nút không?

**Lời giải:** không. Một đầu vào của cây quyết định thường chỉ đi theo một đường, thăm số nút theo độ sâu lá đạt tới. Đánh giá biểu thức với các toán tử cần đủ mọi toán hạng thường phải thăm toàn bộ cây. Ngữ nghĩa của nút và cạnh quyết định cách duyệt.

### Bài 7. Biểu thức con dùng chung

Nếu hai vị trí của một biểu thức cùng tham chiếu đến một biểu thức con không đổi, lợi ích của lưu kết quả đã tính là gì?

**Lời giải:** có thể tránh đánh giá lại cùng biểu thức con nhiều lần. Tuy nhiên, cần bảo đảm giá trị không thay đổi và phép đánh giá không có tác dụng phụ ảnh hưởng đến kết quả. Cấu trúc được xử lý là đồ thị chia sẻ, cần đếm theo các nút và tham chiếu thực sự.

## 14. Các ý cần ghi nhớ

- Hình dạng cây chưa đủ; phải định nghĩa ý nghĩa của nút, cạnh và danh tính đối tượng.
- Phân cấp dạng cây yêu cầu mỗi nút khác gốc có đúng một cha theo quan hệ đang xét.
- Cây quyết định mã hóa các chuỗi điều kiện; số phép kiểm tra theo đường đi liên hệ với độ sâu và chiều cao.
- Cận số lá cho phép chứng minh giới hạn số kiểm tra, với giả thiết rõ về số kết quả mỗi phép kiểm tra.
- Cây biểu thức giữ cấu trúc lồng nhau và vai trò toán hạng; đánh giá tự nhiên đi từ con lên cha.
- Quy nạp cấu trúc là cách chứng minh đúng cho các phép xử lý được định nghĩa theo cấu trúc cây.
- Chia sẻ biểu thức con hoặc nhiều quan hệ cha có thể đưa mô hình từ cây sang đồ thị; các công thức và thuật toán phải được điều chỉnh tương ứng.