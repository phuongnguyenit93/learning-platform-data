# Chứng minh tính chất của cây bằng quy nạp cấu trúc

Một cây lớn được tạo từ một nút gốc và những cây con nhỏ hơn. Quy nạp cấu trúc biến chính cách xây dựng đó thành cách chứng minh: xác nhận tính chất ở các đối tượng cơ sở, rồi chứng minh nó được bảo toàn khi ghép các cây con.

Phương pháp này phù hợp với các cấu trúc đệ quy trong khoa học máy tính như cây cú pháp, cây biểu thức và cây lưu dữ liệu phân cấp. Cùng một phân rã có thể dùng để định nghĩa đại lượng, chứng minh công thức và xác nhận tính đúng đắn của một hàm đệ quy.

## 1. Xác định lớp cây trước khi chứng minh

Ta bắt đầu với **cây có gốc hữu hạn, không rỗng**. Có thể mô tả đệ quy bằng hai dạng:

1. Một nút không có con là một cây, gọi là lá.
2. Nếu \(T_1,\ldots,T_k\) là các cây với \(k\ge1\), tạo một gốc mới và nối nó với gốc của từng cây con để được

\[
T=\operatorname{Node}(T_1,\ldots,T_k).
\]

Các tập nút của các cây con được xem là rời nhau, và gốc mới không thuộc bất kỳ cây con nào. Không có cạnh bổ sung nối chéo giữa các cây con.

Việc đánh số \(T_1,\ldots,T_k\) chỉ giúp viết chứng minh. Các tính chất đếm trong phần này không cần thứ tự các con có ý nghĩa.

Mọi cây có gốc hữu hạn không rỗng đều có phân rã như vậy: nếu không phải lá, bỏ gốc sẽ tách nó thành các cây con tại những người con của gốc.

### Vì sao điều kiện không dùng chung nút quan trọng?

Nếu hai nhánh cùng trỏ đến một đối tượng nút, cấu trúc lưu trong bộ nhớ có thể là một DAG dùng chung cấu trúc, thay vì một cây theo danh tính nút. Cộng số nút của hai nhánh khi đó có thể đếm cùng một nút hai lần.

Nếu có con trỏ tạo chu trình, quá trình phân rã thậm chí có thể không kết thúc. Các chứng minh dưới đây áp dụng cho đúng lớp cây hữu hạn đã định nghĩa.

## 2. Nguyên lý quy nạp cấu trúc

Muốn chứng minh mệnh đề \(P(T)\) đúng với mọi cây trong lớp trên, thực hiện:

**Cơ sở:** chứng minh \(P\) đúng với cây một nút.

**Bước cấu trúc:** với mọi \(k\ge1\), giả sử \(P(T_i)\) đúng cho từng cây con \(T_i\). Từ các giả thiết đó, chứng minh

\[
P\bigl(\operatorname{Node}(T_1,\ldots,T_k)\bigr).
\]

Kết luận \(P(T)\) đúng với mọi cây hữu hạn được tạo bởi các quy tắc.

Giả thiết quy nạp được dùng cho **tất cả cây con trực tiếp cần xét**, không chỉ một cây con được chọn tùy ý. Không được giả sử trước \(P(T)\) của chính cây đang cần chứng minh.

### Tại sao nguyên lý này hợp lệ?

Mỗi cây con có ít nút hơn cây chứa nó. Nếu tồn tại cây phản ví dụ, chọn một phản ví dụ có số nút nhỏ nhất. Nó không thể là lá vì bước cơ sở đã đúng. Mọi cây con của nó có ít nút hơn nên đều thỏa \(P\); bước cấu trúc lại suy ra cả cây thỏa \(P\), mâu thuẫn.

Lập luận này giải thích sự liên hệ với quy nạp mạnh theo số nút. Quy nạp cấu trúc trình bày trực tiếp theo các thành phần đệ quy của đối tượng.

## 3. Những đẳng thức xuất phát từ phép ghép cây

Gọi:

- \(N(T)\): số nút.
- \(E(T)\): số cạnh.
- \(L(T)\): số lá theo cấu trúc có gốc.
- \(I(T)\): số nút trong, tức nút có ít nhất một con.
- \(h(T)\): chiều cao tính bằng số cạnh.

Với lá:

\[
N=1,\qquad E=0,\qquad L=1,\qquad I=0,\qquad h=0.
\]

Với \(T=\operatorname{Node}(T_1,\ldots,T_k)\), \(k\ge1\):

\[
\boxed{N(T)=1+\sum_{i=1}^{k}N(T_i)},
\]

\[
\boxed{E(T)=k+\sum_{i=1}^{k}E(T_i)},
\]

\[
L(T)=\sum_{i=1}^{k}L(T_i),
\qquad
I(T)=1+\sum_{i=1}^{k}I(T_i),
\]

\[
\boxed{h(T)=1+\max_{1\le i\le k}h(T_i)}.
\]

Mỗi công thức phản ánh một thao tác cụ thể: thêm một gốc, thêm \(k\) cạnh nối xuống hoặc tăng độ dài đường đi xuống cây con thêm một cạnh. Bước chứng minh thường bắt đầu từ các đẳng thức này rồi thay giả thiết quy nạp.

## 4. Chứng minh số cạnh bằng số nút trừ một

Mệnh đề:

\[
\boxed{E(T)=N(T)-1}
\]

với mọi cây có gốc hữu hạn không rỗng.

### Cơ sở

Cây một nút có 0 cạnh:

\[
E(T)=0=1-1=N(T)-1.
\]

### Giả thiết quy nạp

Với mỗi cây con \(T_i\), giả sử

\[
E(T_i)=N(T_i)-1.
\]

### Bước cấu trúc

Với \(T=\operatorname{Node}(T_1,\ldots,T_k)\):

\[
\begin{aligned}
E(T)
&=k+\sum_{i=1}^{k}E(T_i)\\
&=k+\sum_{i=1}^{k}(N(T_i)-1)\\
&=k+\sum_{i=1}^{k}N(T_i)-k\\
&=\sum_{i=1}^{k}N(T_i)\\
&=N(T)-1.
\end{aligned}
\]

Vậy mệnh đề đúng với mọi cây trong lớp đang xét.

Hai phần \(+k\) và \(-k\) có nguồn gốc khác nhau: thêm \(k\) cạnh từ gốc mới đến các cây con, còn mỗi cây con có số cạnh ít hơn số nút một đơn vị. Việc chỉ viết “ghép cây vẫn đúng” sẽ bỏ qua điểm cần giải thích này.

Một cây vô hướng không rỗng có thể được chọn gốc tùy ý. Vì số cạnh và số nút không phụ thuộc gốc, kết quả cũng áp dụng cho cây vô hướng.

## 5. Chứng minh đường đi đơn giữa hai nút là duy nhất

Mệnh đề \(P(T)\): với mọi cặp nút của T, tồn tại đúng một đường đi đơn nối chúng.

Ở cơ sở một nút, chỉ có đường đi độ dài 0 từ nút đó đến chính nó.

Giả sử mệnh đề đúng trong từng cây con \(T_1,\ldots,T_k\). Xét hai nút của cây sau khi thêm gốc r.

**Nếu một nút là r:** nút còn lại nằm trong duy nhất một cây con. Muốn đi đến nó phải qua cạnh duy nhất nối r với cây con ấy, rồi theo đường đi duy nhất bên trong cây con.

**Nếu hai nút cùng thuộc một cây con:** có đường đi duy nhất bên trong cây con theo giả thiết quy nạp. Một đường đơn không thể ra ngoài rồi quay lại cây con đó, vì chỉ có một cạnh nối cây con với phần ngoài; dùng lối ra rồi vào lại sẽ lặp nút hoặc cạnh.

**Nếu hai nút thuộc hai cây con khác nhau:** mọi đường nối phải đi từ cây con thứ nhất lên r rồi xuống cây con thứ hai. Các đoạn bên trong mỗi cây con là duy nhất theo giả thiết quy nạp, và hai cạnh nối với r cũng được xác định.

Các trường hợp bao phủ mọi vị trí của hai nút. Mỗi trường hợp đều cho tồn tại và duy nhất, nên mệnh đề được bảo toàn.

Chú ý phạm vi giả thiết: ta cần tính duy nhất giữa **mọi cặp nút trong mỗi cây con**, không chỉ giữa gốc cây con và một nút cụ thể.

## 6. Chứng minh cận chiều cao

Mệnh đề:

\[
\boxed{h(T)\le N(T)-1}.
\]

Chiều cao đo bằng cạnh, nên cây một nút có \(h=0=N-1\).

Giả sử với mỗi cây con:

\[
h(T_i)\le N(T_i)-1.
\]

Với gốc có \(k\ge1\) con:

\[
\begin{aligned}
h(T)
&=1+\max_i h(T_i)\\
&\le1+\max_i(N(T_i)-1)\\
&=\max_iN(T_i)\\
&\le\sum_iN(T_i)\\
&=N(T)-1.
\end{aligned}
\]

Cây dạng chuỗi đạt đẳng thức. Không thể thay cận này bằng một cận logarithmic cho mọi cây nhị phân, vì cây nhị phân vẫn có thể có một con ở mỗi nút trong.

Đại lượng trong mỗi cây con được đo theo gốc của chính cây con đó. Nếu dùng độ sâu tính từ gốc toàn cây, phải đưa phần tăng thêm do ghép gốc vào công thức; không được đổi tâm đo mà bỏ qua hiệu chỉnh.

## 7. Cây full nhị phân: số lá bằng số nút trong cộng một

Đổi sang một lớp cấu trúc cụ thể hơn:

- Một lá là cây full nhị phân.
- Nếu L, R là hai cây full nhị phân không rỗng, \(\operatorname{Branch}(L,R)\) là cây có gốc mới với đúng hai cây con ấy.

Mọi nút trong của lớp này có đúng hai con. Mệnh đề cần chứng minh là

\[
\boxed{L(T)=I(T)+1}.
\]

### Cơ sở

Một lá có \(L=1,I=0\), nên công thức đúng.

### Bước cấu trúc

Giả sử \(L(L)=I(L)+1\), \(L(R)=I(R)+1\). Khi ghép:

\[
\begin{aligned}
L(T)
&=L(L)+L(R)\\
&=I(L)+1+I(R)+1\\
&=I(L)+I(R)+2\\
&=I(T)+1.
\end{aligned}
\]

Gốc mới là một nút trong nên \(I(T)=1+I(L)+I(R)\). Các lá vẫn là các lá của hai cây con.

Suy ra

\[
N(T)=I(T)+L(T)=2I(T)+1=2L(T)-1.
\]

### Vì sao không áp dụng cho cây nhị phân tùy ý?

Một gốc có đúng một con là lá tạo cây hai nút: \(L=1,I=1\), nên \(L\ne I+1\). Cây này không được tạo bởi hai quy tắc full nêu trên.

Chứng minh đúng trên một lớp cấu trúc không tự trở thành chứng minh cho lớp rộng hơn. Các phép dựng xác định chính xác miền áp dụng của định lý.

### Mở rộng sang full m nhánh

Nếu mỗi nút trong có đúng \(m\) con, giả thiết quy nạp là

\[
L(T_i)=(m-1)I(T_i)+1.
\]

Cộng trên \(m\) cây con:

\[
\begin{aligned}
L(T)
&=(m-1)\sum_{i=1}^{m}I(T_i)+m\\
&=(m-1)(I(T)-1)+m\\
&=(m-1)I(T)+1.
\end{aligned}
\]

Mỗi số hạng \(+1\) trong giả thiết cây con góp vào phần hiệu chỉnh cần thiết cho gốc mới.

## 8. Một mô hình cơ sở khác: cây nhị phân cho phép rỗng

Trong lập trình, cây nhị phân thường được định nghĩa bằng:

\[
T=\operatorname{Empty}
\quad\text{hoặc}\quad
T=\operatorname{Node}(L,R),
\]

trong đó L, R đều có thể rỗng. Đây là lớp khác với lớp full ở phần trước: nút có thể có 0, 1 hoặc 2 con thật.

Nguyên lý quy nạp tương ứng phải có cơ sở tại `Empty`, rồi chứng minh bước `Node(L, R)` từ hai giả thiết trên L và R.

### Chứng minh số vị trí rỗng bằng số nút cộng một

Gọi \(Z(T)\) là số lần xuất hiện của `Empty` trong biểu diễn đệ quy, tức số ô con rỗng. Quy ước:

\[
N(\operatorname{Empty})=0,
\qquad Z(\operatorname{Empty})=1.
\]

Với nút không rỗng:

\[
N(T)=1+N(L)+N(R),
\qquad Z(T)=Z(L)+Z(R).
\]

Cần chứng minh

\[
\boxed{Z(T)=N(T)+1}.
\]

Cơ sở: \(1=0+1\). Bước cấu trúc:

\[
Z(T)=N(L)+1+N(R)+1=N(T)+1.
\]

Số ô rỗng không phải số lá của cây thật. Một nút lá có hai ô con rỗng.

Ví dụ này cũng cho thấy vì sao không nên chọn cơ sở theo thói quen. Nếu mô hình có cây rỗng, mệnh đề \(E=N-1\) không đúng tại cơ sở rỗng, vì \(0\ne-1\). Phải giới hạn phát biểu ở cây không rỗng hoặc điều chỉnh phát biểu trước khi quy nạp.

## 9. Liên hệ với tính đúng đắn của hàm đệ quy

Một hàm đệ quy trên cây thường có cùng hình dạng với phép dựng cây:

1. Xử lý lá hoặc đối tượng rỗng.
2. Gọi đệ quy cho từng cây con.
3. Kết hợp kết quả để tạo câu trả lời cho gốc hiện tại.

Có thể dùng quy nạp cấu trúc để chứng minh tính đúng đắn của hàm. Giả thiết quy nạp khi đó là “lời gọi trên mỗi cây con trả về đúng kết quả”, và bước chứng minh là “phép kết hợp tạo đúng kết quả của cả cây”.

### Ví dụ tổng hợp số nút, số lá và chiều cao trong Java

Đoạn mã giả định đầu vào là cây hữu hạn, không có tham chiếu con rỗng và không dùng chung đối tượng nút giữa các nhánh. Các số đếm được giả định nằm trong miền của kiểu dữ liệu sử dụng.

```java
import java.util.Arrays;
import java.util.List;

public class StructuralTreeProof {
    static final class Node {
        final List<Node> children;

        Node(Node... children) {
            this.children = Arrays.asList(children);
        }
    }

    static final class Summary {
        final long nodes;
        final long leaves;
        final int height;

        Summary(long nodes, long leaves, int height) {
            this.nodes = nodes;
            this.leaves = leaves;
            this.height = height;
        }
    }

    static Summary summarize(Node tree) {
        long nodes = 1;
        long leaves = tree.children.isEmpty() ? 1 : 0;
        int height = 0;

        for (Node child : tree.children) {
            Summary part = summarize(child);
            nodes += part.nodes;
            leaves += part.leaves;
            height = Math.max(height, part.height + 1);
        }
        return new Summary(nodes, leaves, height);
    }

    public static void main(String[] args) {
        Node tree = new Node(
                new Node(),
                new Node(new Node(), new Node()));

        Summary result = summarize(tree);
        System.out.println(result.nodes);  // 5
        System.out.println(result.leaves); // 3
        System.out.println(result.height); // 2
    }
}
```

### Chứng minh kết quả trả về

Nếu tree là lá, vòng lặp không chạy; hàm trả số nút 1, số lá 1, chiều cao 0, đúng định nghĩa.

Nếu tree không phải lá, giả sử mỗi kết quả `part` đã đúng cho cây con. Hàm cộng một gốc với tổng số nút các con, cộng các lá của các con và lấy một cộng chiều cao lớn nhất của con. Đây chính là ba công thức cấu trúc đã xác lập, nên kết quả toàn cây đúng.

### Chứng minh kết thúc và chi phí

Mỗi lời gọi con xử lý một cây có ít nút hơn, và cây hữu hạn, nên mọi nhánh đệ quy đến lá. Khi không dùng chung nút, mỗi nút được xử lý một lần và mỗi cạnh cha–con được duyệt một lần, cho thời gian \(O(n)\).

Ngăn xếp đệ quy có độ sâu theo chiều cao, dùng \(O(h)\) khung lời gọi. Với cây rất sâu, có thể dùng ngăn xếp tường minh để thực hiện cùng quá trình sau khi có kết quả các cây con.

Tính đúng đắn và kết thúc là hai nội dung liên quan nhưng khác nhau: một phép kết hợp đúng không tự bảo đảm các lời gọi sẽ dừng nếu đầu vào chứa chu trình.

## 10. Ứng dụng vào cây biểu thức

Xét cây biểu thức mà:

- Lá là một toán hạng.
- Mỗi nút trong là một toán tử nhị phân, có đúng hai cây biểu thức con.

Đây là cấu trúc full nhị phân. Kết quả ở phần trước cho ngay:

\[
\boxed{\text{số toán hạng}=\text{số toán tử nhị phân}+1}.
\]

Ví dụ, \((a+b)\times(c-d)\) có ba toán tử nhị phân và bốn toán hạng.

Không cần xây lại phép đếm cho từng biểu thức; chỉ cần kiểm tra biểu thức thuộc đúng lớp cấu trúc đã chứng minh. Nếu thêm toán tử một ngôi, số nút trong không còn bằng số toán tử nhị phân, nên phải điều chỉnh cách phát biểu.

Đây là một lợi ích của quy nạp cấu trúc: một định lý được chứng minh theo các phép dựng có thể dùng lại cho mọi đối tượng thực hiện cùng các quy tắc dựng đó.

## 11. So sánh với quy nạp theo số nút

Hai phương pháp có thể chứng minh cùng một định lý nhưng cách tổ chức khác nhau.

| Khía cạnh | Quy nạp theo số nút | Quy nạp cấu trúc |
|---|---|---|
| Mệnh đề | Mọi cây có n nút thỏa tính chất | Một cây T thỏa tính chất |
| Giả thiết | Những kích thước nhỏ hơn, nếu dùng quy nạp mạnh | Các cây con trong phép dựng |
| Bước chính | Biến cây n nút thành đối tượng nhỏ hơn | Ghép các cây con để tạo gốc mới |
| Điều kiện cơ sở | Các kích thước nhỏ nhất phù hợp | Các dạng cơ sở của định nghĩa đệ quy |

Khi tách gốc, các cây con có thể có kích thước rất khác nhau. Không được tự giả sử mọi cây con có \(n-1\) nút hoặc cùng chiều cao. Quy nạp cấu trúc giữ sự khác nhau ấy tự nhiên trong các tổng và phép lấy cực đại.

Nếu chọn quy nạp theo số nút, cần viết đủ lượng từ “với mọi cây có kích thước đó”, tránh chứng minh chỉ cho một hình dạng cây đặc biệt.

## 12. Những lỗi thường gặp

- Không xác định có cây rỗng hay không trước khi chọn cơ sở.
- Chứng minh cho cây full rồi áp dụng cho cây có nút một con.
- Dùng giả thiết quy nạp cho chính cây hiện tại.
- Chỉ xét một cây con trong khi kết luận cần mọi cây con.
- Giả sử hai cây con bằng kích thước hoặc bằng chiều cao khi định nghĩa không yêu cầu.
- Quên gốc mới trong tổng số nút, hoặc quên các cạnh nối gốc mới xuống con.
- Cộng đại lượng cây con mà không kiểm tra các tập nút có rời nhau không.
- Nhầm chiều cao theo cạnh với chiều cao theo số mức.
- Bỏ qua việc đại lượng trong cây con đang được đo từ gốc nào.
- Chỉ viết một phép biến đổi số học mà không chỉ ra cấu trúc nào tạo ra các số hạng.

Một bước cấu trúc tốt cần trả lời được: “Phần nào được giữ từ các cây con, phần nào được thêm bởi gốc mới, và vì sao không có thành phần nào bị bỏ hoặc đếm hai lần?”

## 13. Bài tập tự luyện có lời giải

### Bài 1. Kiểm tra số cạnh khi ghép gốc

Một gốc mới ghép ba cây con có lần lượt 2, 4, 1 nút. Cây kết quả có bao nhiêu nút và cạnh?

**Lời giải:** tổng số nút là \(1+2+4+1=8\). Các cây con có \(1,3,0\) cạnh; thêm ba cạnh từ gốc mới, được \(1+3+0+3=7=8-1\).

### Bài 2. Hoàn thiện chứng minh chiều cao

Một nút có ba cây con cao lần lượt 0, 2, 1, tính theo cạnh. Chiều cao cả cây là bao nhiêu?

**Lời giải:** \(1+\max(0,2,1)=3\). Trong chứng minh đệ quy, giả thiết quy nạp bảo đảm ba kết quả con là đúng; phép lấy cực đại chọn nhánh dài nhất, và cộng 1 cho cạnh nối từ gốc.

### Bài 3. Đúng phạm vi cấu trúc

Cây full nhị phân có 5 nút trong có bao nhiêu lá và tổng cộng bao nhiêu nút?

**Lời giải:** \(L=I+1=6\), \(N=I+L=11\). Kết luận dựa vào điều kiện mỗi nút trong có đúng hai con.

### Bài 4. Cơ sở rỗng

Vì sao không thể dùng trực tiếp mệnh đề \(E(T)=N(T)-1\) với cơ sở `Empty` có 0 nút và 0 cạnh?

**Lời giải:** tại cơ sở sẽ cần \(0=-1\), sai. Phải giới hạn mệnh đề cho cây không rỗng hoặc dùng một phát biểu có xử lý riêng cây rỗng.

### Bài 5. Vị trí rỗng

Hãy nêu cơ sở và bước cấu trúc để chứng minh \(Z(T)=N(T)+1\) cho cây nhị phân cho phép cây rỗng.

**Lời giải:** cơ sở `Empty` có \(Z=1,N=0\). Với `Node(L, R)`, dùng \(Z(L)=N(L)+1\), \(Z(R)=N(R)+1\), suy ra \(Z(T)=N(L)+N(R)+2=N(T)+1\).

### Bài 6. Mở rộng cây biểu thức

Nếu có cả toán tử một ngôi và hai ngôi, hãy phát biểu quan hệ đúng giữa số toán hạng và số toán tử hai ngôi.

**Lời giải:** số toán hạng vẫn bằng số toán tử hai ngôi cộng 1. Ở cơ sở một toán hạng, công thức đúng. Thêm nút một ngôi không đổi hai đại lượng này. Ghép bằng một toán tử hai ngôi cộng số toán hạng của hai cây con và tăng số toán tử hai ngôi thêm 1, nên bước quy nạp vẫn đúng. Công thức dùng tổng mọi toán tử sẽ không đúng trong lớp mở rộng này.

Quy nạp cấu trúc dựa trên một sự tương ứng rõ ràng giữa cách tạo đối tượng và cách chứng minh. Khi chọn đúng lớp cây, cơ sở và phép ghép, các công thức đếm và tính đúng đắn của hàm đệ quy có thể được xác lập bằng cùng một khuôn lập luận.
