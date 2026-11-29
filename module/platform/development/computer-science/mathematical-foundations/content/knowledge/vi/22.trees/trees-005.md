# Độ sâu, chiều cao, lá và nút trong

Sau khi chọn gốc cho một cây, ta có thể hỏi một nút cách gốc bao xa, nhánh dài nhất bên dưới nó dài bao nhiêu và nút đó còn con hay không. Các câu hỏi tương ứng với **độ sâu**, **chiều cao**, **lá** và **nút trong**.

Trong chương **Cây**, bài này định nghĩa các đại lượng theo một quy ước thống nhất, chứng minh những quan hệ đếm cơ bản và xây dựng cách tính trên toàn cây. Những khái niệm này là cơ sở để phân tích số mức của cấu trúc dữ liệu, độ dài đường tìm kiếm và chi phí của thuật toán đệ quy.

## 1. Cây có gốc và quan hệ cha–con

Xét một cây hữu hạn, không rỗng, có gốc r. Giữa r và mỗi nút v có đúng một đường đi đơn.

Với mỗi nút khác gốc:

- **Cha** là nút đứng ngay trước nó trên đường từ gốc.
- **Con** là những nút có nó làm cha.
- **Tổ tiên** là các nút trên đường từ gốc đến nó; khi cần tính cả chính nút đó, phải nói rõ.
- **Hậu duệ** là những nút bên dưới theo quan hệ cha–con.

Bài này dùng “cây con gốc v” để chỉ v cùng toàn bộ hậu duệ của nó, với v làm gốc của cây con.

Các thuật ngữ cha, con, độ sâu và lá theo nghĩa cây có gốc phụ thuộc vào gốc được chọn. Một cây vô hướng chưa có gốc chỉ cung cấp quan hệ kề, chưa tự quyết định đầu nào là cha.

## 2. Quy ước đếm theo cạnh

Trong bài:

- Độ sâu của gốc bằng 0.
- Độ sâu là số cạnh từ gốc đến nút.
- Chiều cao của lá bằng 0.
- Chiều cao là số cạnh trên đường dài nhất từ nút xuống một lá.

Một số tài liệu đếm theo số nút thay vì số cạnh. Khi đó gốc hoặc lá có thể mang giá trị 1. Hai quy ước đều có thể dùng, nhưng phải điều chỉnh mọi công thức liên quan.

| Đại lượng | Quy ước của bài | Quy ước đếm số nút thường gặp |
|---|---:|---:|
| Độ sâu gốc | 0 | 1 |
| Chiều cao lá | 0 | 1 |
| Cây chỉ có một nút | Chiều cao 0 | Chiều cao 1 |
| Đường gồm k cạnh | Có k+1 nút | Có k+1 nút |

Không nên trộn độ sâu đếm theo cạnh với chiều cao đếm theo nút trong cùng một công thức mà không ghi rõ.

## 3. Độ sâu của một nút

### 3.1. Định nghĩa

Độ sâu của v, ký hiệu \(d(v)\), là số cạnh trên đường duy nhất từ gốc r đến v:

\[
\boxed{d(r)=0.}
\]

Nếu u là cha của v:

\[
\boxed{d(v)=d(u)+1.}
\]

Do đó độ sâu được tính từ trên xuống: biết độ sâu cha thì biết độ sâu các con.

### 3.2. Mức hoặc tầng

Nếu các nút có cùng độ sâu được xếp thành một tầng, tầng d gồm các nút v thỏa \(d(v)=d\). Theo quy ước này, gốc ở tầng 0.

Một giao diện hoặc tài liệu có thể gọi gốc là tầng 1. Khi đó số tầng hiển thị bằng độ sâu cộng 1. Cần phân biệt số thứ tự tầng với số cạnh từ gốc.

Hai nút cùng cha có cùng độ sâu. Chiều đảo không đúng: hai nút cùng độ sâu có thể thuộc hai nhánh khác nhau và có cha khác nhau.

## 4. Lá và nút trong

### 4.1. Định nghĩa theo số con

- **Lá** là nút không có con.
- **Nút trong** là nút có ít nhất một con.

Nếu ký hiệu số con của v là \(c(v)\), thì:

\[
v\text{ là lá}\Longleftrightarrow c(v)=0,
\]

\[
v\text{ là nút trong}\Longleftrightarrow c(v)\ge1.
\]

Gốc có thể là lá: điều đó xảy ra khi cây chỉ có một nút.

Nút trong không có nghĩa là “nút nằm giữa hình vẽ”. Vị trí trực quan của nút không quyết định loại của nó; chỉ số con mới quyết định.

### 4.2. Phân biệt số con với bậc vô hướng

Trong cây có gốc:

\[
c(v)=\deg(v)-1\quad\text{nếu }v\ne r,
\]

vì một cạnh nối v với cha, còn các cạnh khác nối với con.

Riêng gốc không có cha:

\[
c(r)=\deg(r).
\]

Do đó:

- Nút khác gốc là lá khi và chỉ khi có bậc vô hướng 1.
- Gốc là lá khi và chỉ khi có bậc 0.
- Gốc có bậc 1 vẫn là nút trong, vì nó có một con.

Dùng điều kiện “bậc bằng 1 là lá” cho mọi nút có thể phân loại sai gốc.

## 5. Chiều cao của một nút và của cây

### 5.1. Định nghĩa

Chiều cao của v, ký hiệu \(h(v)\), là số cạnh lớn nhất trên một đường từ v xuống một lá trong cây con gốc v.

Vì cây hữu hạn, mỗi nhánh đi xuống kết thúc tại một lá. Do đó chiều cao luôn được xác định và không âm.

Công thức đệ quy:

\[
\boxed{
h(v)=
\begin{cases}
0,&v\text{ là lá},\\
1+\max\limits_{u\text{ là con của }v}h(u),&v\text{ là nút trong}.
\end{cases}
}
\]

Khác với độ sâu, chiều cao được tính từ dưới lên: phải biết chiều cao các con trước khi hoàn tất chiều cao cha.

### 5.2. Chiều cao toàn cây

Chiều cao của cây là chiều cao gốc:

\[
\boxed{H=h(r).}
\]

Đồng thời:

\[
\boxed{H=\max_{v\in V}d(v).}
\]

Một nút có độ sâu lớn nhất phải là lá; nếu còn con thì con đó sâu hơn.

Số tầng từ gốc đến tầng sâu nhất, tính cả gốc, là:

\[
H+1.
\]

### 5.3. Quy ước cho cây con rỗng

Một cây có gốc thực sự trong bài là không rỗng. Tuy nhiên, trong cài đặt cây nhị phân, một vị trí con có thể là `null`.

Nếu muốn dùng thống nhất công thức:

```text
height(node) = 1 + max(height(left), height(right))
```

thì có thể đặt:

```text
height(null) = -1
```

Khi đó một lá có hai con rỗng sẽ có chiều cao \(1+\max(-1,-1)=0\).

Giá trị −1 là quy ước cho đối tượng rỗng trong hàm hỗ trợ, không phải chiều cao của một nút thật. Nếu đặt chiều cao rỗng bằng 0, công thức tương tự sẽ dẫn đến quy ước chiều cao lá bằng 1.

## 6. Ví dụ xuyên suốt

Xét cây có gốc A:

```mermaid
flowchart TD
    A --> B
    A --> C
    A --> D
    B --> E
    B --> F
    C --> G
    G --> H
    G --> I
```

Các mũi tên ở hình biểu diễn quan hệ cha–con từ gốc đi xuống.

| Nút | Cha | Số con | Độ sâu | Chiều cao | Loại |
|---|---|---:|---:|---:|---|
| A | Không có | 3 | 0 | 3 | Nút trong, gốc |
| B | A | 2 | 1 | 1 | Nút trong |
| C | A | 1 | 1 | 2 | Nút trong |
| D | A | 0 | 1 | 0 | Lá |
| E | B | 0 | 2 | 0 | Lá |
| F | B | 0 | 2 | 0 | Lá |
| G | C | 2 | 2 | 1 | Nút trong |
| H | G | 0 | 3 | 0 | Lá |
| I | G | 0 | 3 | 0 | Lá |

Cây có:

- 9 nút và 8 cạnh.
- 5 lá: D, E, F, H, I.
- 4 nút trong: A, B, C, G.
- Chiều cao 3 và 4 tầng nếu tính cả tầng gốc.

Ví dụ cho thấy lá không nhất thiết ở cùng độ sâu. D là lá ở độ sâu 1, còn H và I là lá ở độ sâu 3.

B và C cùng độ sâu 1 nhưng có chiều cao khác nhau. Độ sâu đo vị trí so với gốc; chiều cao đo phần cấu trúc bên dưới nút.

## 7. Quan hệ giữa độ sâu và chiều cao

Với mỗi nút v, nối đường từ gốc đến v với một đường dài nhất từ v xuống lá. Tổng số cạnh là:

\[
d(v)+h(v).
\]

Đây là độ sâu lớn nhất của một lá trong cây con gốc v. Nó không thể vượt quá chiều cao toàn cây:

\[
\boxed{d(v)+h(v)\le H.}
\]

Dấu bằng xảy ra khi v nằm trên ít nhất một đường từ gốc đến lá có độ dài H.

Trong ví dụ:

- C có \(d(C)+h(C)=1+2=3=H\).
- B có \(d(B)+h(B)=1+1=2<H\).
- D có \(d(D)+h(D)=1+0=1<H\).

Vì vậy, công thức:

\[
h(v)=H-d(v)
\]

không đúng cho mọi nút. Nó chỉ đúng với những nút nằm trên một nhánh đạt chiều cao toàn cây.

Nếu u là tổ tiên của v, độ dài đường từ u xuống v bằng:

\[
d(v)-d(u).
\]

Với hai nút bất kỳ không có quan hệ tổ tiên, không được lấy hiệu hai độ sâu làm khoảng cách giữa chúng. Hai nút khác nhau có thể cùng độ sâu nhưng vẫn cách nhau nhiều cạnh.

## 8. Đổi gốc làm thay đổi các đại lượng

Độ sâu, chiều cao và quan hệ cha–con phụ thuộc gốc được chọn.

Ví dụ, xét đồ thị sao gồm một tâm O và ít nhất hai lá:

- Nếu lấy O làm gốc, chiều cao cây bằng 1; mọi đỉnh khác là lá.
- Nếu lấy một lá làm gốc, O trở thành con của gốc và các lá còn lại nằm ở độ sâu 2; chiều cao cây bằng 2.

Lá được chọn làm gốc ban đầu có bậc vô hướng 1 nhưng nay có một con, nên là nút trong theo định nghĩa cây có gốc.

Cấu trúc cạnh vô hướng không thay đổi, nhưng cách nhìn phân cấp thay đổi. Vì vậy, khi so sánh hai bảng độ sâu hoặc chiều cao, cần xác nhận chúng dùng cùng gốc và cùng quy ước đếm.

## 9. Đếm lá và nút trong

Gọi:

- L là số lá.
- J là số nút trong.
- n là tổng số nút.

Mỗi nút thuộc đúng một trong hai loại:

\[
\boxed{n=L+J.}
\]

Mỗi cạnh của cây nối một cha với một con. Mỗi nút khác gốc có đúng một cha, nên:

\[
\boxed{\sum_{v\in V}c(v)=n-1.}
\]

Vì lá có số con bằng 0:

\[
\sum_{v\text{ nút trong}}c(v)=L+J-1.
\]

Chuyển vế:

\[
\boxed{L=1+\sum_{v\text{ nút trong}}(c(v)-1).}
\]

Công thức cho thấy các nút chỉ có một con không làm tăng số lá trong biểu thức này; mỗi nút có nhiều con đóng góp mức phân nhánh vượt quá một.

### 9.1. Kiểm tra trên ví dụ

Các nút trong A, B, C, G có số con lần lượt 3, 2, 1, 2. Do đó:

\[
L=1+(3-1)+(2-1)+(1-1)+(2-1)=5.
\]

Công thức vẫn đúng với cây một nút: không có nút trong, tổng rỗng bằng 0, nên L=1.

### 9.2. Khi mọi nút trong có đúng b con

Giả sử \(b\ge2\) và mọi nút trong có đúng b con. Khi đó:

\[
bJ=n-1.
\]

Suy ra:

\[
\boxed{n=bJ+1,}
\]

\[
\boxed{L=(b-1)J+1.}
\]

Đặc biệt, với cây nhị phân mà mỗi nút trong có đúng hai con:

\[
L=J+1,
\qquad n=2J+1.
\]

Điều kiện “đúng hai con” là cần thiết. Một cây nhị phân nói chung cho phép nút có một con, nên không tự động thỏa L=J+1.

## 10. Số nút và chiều cao

### 10.1. Cận dưới không cần giới hạn số con

Nếu chiều cao là H, tồn tại đường từ gốc đến lá có H cạnh, chứa H+1 nút khác nhau. Vì vậy:

\[
\boxed{n\ge H+1,}
\]

hay:

\[
\boxed{H\le n-1.}
\]

Cận này đạt được khi cây là một chuỗi đi xuống, mỗi nút trong có đúng một con.

Nếu không giới hạn số con, không có cận trên hữu hạn cho n chỉ từ H≥1: một gốc có thể có rất nhiều lá mà chiều cao vẫn bằng 1.

### 10.2. Khi mỗi nút có nhiều nhất b con

Giả sử \(b\ge2\). Ở độ sâu d có nhiều nhất \(b^d\) nút, nên:

\[
n\le1+b+b^2+\cdots+b^H.
\]

Tổng cấp số nhân cho:

\[
\boxed{n\le\frac{b^{H+1}-1}{b-1}.}
\]

Với cây nhị phân:

\[
\boxed{n\le2^{H+1}-1.}
\]

Từ đó:

\[
\boxed{H\ge\left\lceil\log_2(n+1)\right\rceil-1.}
\]

Đây là cận dưới cho chiều cao có thể đạt được, không phải khẳng định mọi cây nhị phân đều có chiều cao xấp xỉ logarit. Cây nhị phân vẫn có thể là chuỗi dài với chiều cao n−1.

Ví dụ, một cây nhị phân có chiều cao 2 chỉ chứa tối đa \(1+2+4=7\) nút. Cây nhị phân 9 nút không thể có chiều cao 2 theo quy ước đếm cạnh.

## 11. Tính độ sâu và chiều cao trong một lượt xử lý có tổ chức

### 11.1. Hai hướng truyền thông tin

Độ sâu truyền từ cha xuống con:

```text
depth[root] = 0
for mỗi cạnh cha -> con:
    depth[con] = depth[cha] + 1
```

Chiều cao truyền từ con lên cha:

```text
height[leaf] = 0
height[node] = 1 + max(height[child])
```

Vì vậy, cần một thứ tự mà cha được xử lý trước con để tính độ sâu và một thứ tự ngược lại để tính chiều cao.

### 11.2. Java với thứ tự duyệt lưu sẵn

Đầu vào là cây có gốc hợp lệ: `children[v]` liệt kê các con của v, mỗi nút khác gốc xuất hiện đúng một lần làm con, và mọi nút đi tới được từ gốc.

```java
public final class TreeMeasures {
    public static final class Result {
        public final int[] depth;
        public final int[] height;

        public Result(int[] depth, int[] height) {
            this.depth = depth;
            this.height = height;
        }
    }

    public static Result compute(int[][] children, int root) {
        int n = children.length;
        if (root < 0 || root >= n) {
            throw new IllegalArgumentException("Goc khong hop le");
        }

        int[] depth = new int[n];
        int[] height = new int[n];
        int[] order = new int[n];
        int head = 0;
        int tail = 0;
        order[tail++] = root;

        while (head < tail) {
            int node = order[head++];
            for (int child : children[node]) {
                depth[child] = depth[node] + 1;
                order[tail++] = child;
            }
        }

        for (int i = n - 1; i >= 0; i--) {
            int node = order[i];
            int best = 0;
            for (int child : children[node]) {
                best = Math.max(best, height[child] + 1);
            }
            height[node] = best;
        }
        return new Result(depth, height);
    }
}
```

Ở lượt đi tới, cha luôn đứng trước con trong `order`, nên độ sâu cha đã biết khi gán cho con.

Ở lượt đi ngược, con luôn được xử lý trước cha, nên mọi chiều cao con đều đã biết. Nút không có con giữ giá trị `best = 0`, đúng chiều cao lá.

Chiều cao toàn cây đọc bằng `result.height[root]`. Độ sâu một nút v đọc bằng `result.depth[v]`.

Cây có n−1 quan hệ cha–con. Mỗi quan hệ được duyệt một lần trong mỗi lượt, nên thời gian là \(O(n)\). Các mảng kết quả và thứ tự duyệt dùng \(O(n)\) bộ nhớ.

Đoạn mã dựa trên giả thiết đầu vào đã là một cây có gốc hợp lệ. Nó không phải một thuật toán xác minh đồ thị bất kỳ có phải cây hay không.

### 11.3. Cách đệ quy và độ sâu ngăn xếp

Có thể tính chiều cao bằng hàm đệ quy đi xuống các con rồi trả kết quả về cha. Khi đó ngăn xếp lời gọi có thể đạt H+1 mức.

Với cây dạng chuỗi, H=n−1 nên độ sâu đệ quy tăng tuyến tính theo n. Một cách lặp lưu thứ tự xử lý như trên tránh phụ thuộc vào ngăn xếp lời gọi của ngôn ngữ.

Nếu gọi lại hàm tính chiều cao riêng cho từng nút và mỗi lần lại duyệt toàn bộ cây con, các vùng có thể bị duyệt nhiều lần. Trên một chuỗi, tổng công việc có thể là:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Tính một lần từ dưới lên cho mọi nút giữ tổng công việc tuyến tính.

## 12. Ý nghĩa trong phân tích cấu trúc dữ liệu

Một thao tác đi từ gốc đến nút v thực hiện d(v) bước qua cạnh. Một thao tác đi dọc một nhánh có thể tốn số bước tỉ lệ với chiều cao cây trong trường hợp xấu nhất.

Do đó, khi phân tích cây tìm kiếm, chiều cao là đại lượng quan trọng. Tuy nhiên, “cây nhị phân” chỉ giới hạn số con, chưa bảo đảm chiều cao nhỏ. Muốn kết luận có chiều cao logarit thường cần thêm một điều kiện cấu trúc hoặc cân bằng thích hợp.

Số lá mô tả số điểm kết thúc của nhánh. Số nút trong mô tả các điểm tiếp tục phân rã. Trong một cây biểu thức hai ngôi đầy đủ, lá có thể là toán hạng và nút trong là phép toán; công thức L=J+1 phản ánh việc số toán hạng nhiều hơn số phép toán đúng một.

Trọng số cạnh không thay đổi độ sâu và chiều cao **theo số cạnh** đã định nghĩa. Nếu ứng dụng muốn đo tổng trọng số từ gốc hoặc chi phí dài nhất xuống lá, cần đặt tên và định nghĩa một đại lượng có trọng số riêng.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Độ sâu và chiều cao là một đại lượng | Độ sâu nhìn lên gốc; chiều cao nhìn xuống lá sâu nhất |
| Chiều cao nút luôn bằng H trừ độ sâu | Chỉ đúng nếu nút nằm trên một nhánh đạt chiều cao toàn cây |
| Mọi lá đều ở tầng sâu nhất | Lá chỉ cần không có con, có thể xuất hiện ở tầng nông |
| Mọi nút bậc vô hướng 1 đều là lá có gốc | Gốc bậc 1 có một con nên là nút trong |
| Nút trong bắt buộc có hai con | Nút trong chỉ cần ít nhất một con trong cây tổng quát |
| Cây nhị phân nào cũng có L=J+1 | Cần mọi nút trong có đúng hai con |
| Chiều cao H nghĩa là có H tầng | Với độ sâu gốc 0, số tầng là H+1 |
| Cây nhị phân luôn có chiều cao logarit | Một chuỗi vẫn là cây nhị phân và cao n−1 |
| Đổi gốc không làm đổi lá | Số con và loại nút có thể thay đổi theo gốc |
| Thay quy ước cho cây rỗng mà giữ nguyên công thức | Phải kiểm tra chiều cao lá thu được từ trường hợp cơ sở |

## 14. Bài tập tự luyện có lời giải

### Bài 1. Đọc bảng đại lượng

Trong cây ví dụ, tính độ sâu và chiều cao của B, C và D.

**Lời giải:**

\[
d(B)=1,\ h(B)=1;
\qquad d(C)=1,\ h(C)=2;
\qquad d(D)=1,\ h(D)=0.
\]

Ba nút cùng độ sâu nhưng có ba chiều cao khác nhau.

### Bài 2. Cây một nút

Cây chỉ có gốc r. r là lá hay nút trong? Độ sâu và chiều cao bằng bao nhiêu?

**Lời giải:** r không có con nên là lá. Theo quy ước đếm cạnh:

\[
d(r)=0,\qquad h(r)=0.
\]

Cây có một tầng và không có nút trong.

### Bài 3. Gốc bậc 1

Một gốc có đúng một cạnh nối với con. Có được phân loại nó là lá chỉ vì bậc vô hướng bằng 1 không?

**Lời giải:** không. Gốc có một con nên là nút trong. Điều kiện bậc vô hướng 1 tương đương lá chỉ áp dụng cho nút khác gốc trong cây có ít nhất hai nút.

### Bài 4. Đếm lá của cây phân nhánh đều

Một cây có mỗi nút trong đúng ba con và có 4 nút trong. Tính tổng số nút và số lá.

**Lời giải:**

\[
n=3\cdot4+1=13,
\qquad L=(3-1)\cdot4+1=9.
\]

Kiểm tra: \(13=4+9\).

### Bài 5. Cận chiều cao nhị phân

Một cây nhị phân có 10 nút. Chiều cao nhỏ nhất theo cận số nút có thể là bao nhiêu? Chiều cao lớn nhất có thể là bao nhiêu?

**Lời giải:**

\[
H\ge\lceil\log_2(11)\rceil-1=3.
\]

Có thể bố trí 10 nút trong bốn tầng từ 0 đến 3, nên chiều cao 3 đạt được. Chiều cao lớn nhất là 9, đạt khi cây là một chuỗi 10 nút.

### Bài 6. Kiểm tra một công thức sai

Một cây có chiều cao H=5. Nút v có độ sâu 2. Có thể kết luận h(v)=3 không?

**Lời giải:** chưa thể. Chỉ biết:

\[
h(v)\le5-2=3.
\]

Nút v có thể là lá, khi đó h(v)=0. Dấu bằng chỉ xảy ra nếu v nằm trên một đường gốc–lá dài 5 cạnh.

### Bài 7. Đổi quy ước

Một tài liệu cho chiều cao lá bằng 1 và chiều cao cây bằng số nút trên nhánh dài nhất. Nếu bài này cho H=4, tài liệu đó ghi chiều cao bao nhiêu?

**Lời giải:** bằng 5, vì một đường có 4 cạnh chứa 5 nút. Phải cộng một khi chuyển từ quy ước đếm cạnh sang đếm nút cho cây không rỗng.

## 15. Các ý cần ghi nhớ

- Độ sâu gốc bằng 0 và tăng một khi đi từ cha xuống con.
- Lá không có con; nút trong có ít nhất một con. Gốc một nút cũng là lá.
- Chiều cao lá bằng 0; chiều cao nút trong bằng một cộng chiều cao lớn nhất của các con.
- Chiều cao cây bằng độ sâu lớn nhất và số tầng bằng chiều cao cộng một.
- Với mọi nút v, d(v)+h(v) không vượt quá chiều cao cây; không phải mọi nút đều đạt dấu bằng.
- Tổng số con trên toàn cây bằng n−1; số lá thỏa L=1+Σ(c(v)−1), tổng lấy trên các nút trong.
- Các cận logarit cần điều kiện về số con; cây nhị phân vẫn có thể cao tuyến tính.
- Độ sâu tính từ trên xuống, chiều cao tính từ dưới lên; tổ chức thứ tự xử lý đúng giúp tính mọi đại lượng trong thời gian tuyến tính.