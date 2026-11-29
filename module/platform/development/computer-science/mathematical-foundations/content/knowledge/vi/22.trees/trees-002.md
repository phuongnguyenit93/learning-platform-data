# Quan hệ giữa số đỉnh, số cạnh và tính liên thông

Một cây có n đỉnh thì có n−1 cạnh. Nhưng chỉ đếm được n−1 cạnh chưa đủ để kết luận một đồ thị là cây: một phần đồ thị có thể chứa chu trình trong khi phần khác bị tách rời.

Trong chương **Cây**, bài này xây dựng mối liên hệ chính xác giữa số đỉnh, số cạnh, tính liên thông và việc không có chu trình. Các tương đương thu được là cơ sở để chứng minh cấu trúc dữ liệu, kiểm tra cây bằng thuật toán và hiểu số liên kết tối thiểu của một mạng liên thông.

## 1. Mô hình và các khái niệm

Xét đồ thị hữu hạn, đơn, vô hướng:

\[
G=(V,E),\qquad n=|V|,\quad m=|E|.
\]

Không có khuyên và không có cạnh song song.

- G **liên thông** nếu giữa mọi cặp đỉnh có một đường đi.
- G **không có chu trình**, hay **phi chu trình**, nếu không chứa chu trình đơn.
- Một **cây** là đồ thị có ít nhất một đỉnh, liên thông và không có chu trình.
- Một **rừng** là đồ thị không có chu trình; các thành phần liên thông của nó đều là cây.

Ký hiệu c là số thành phần liên thông, tính cả các đỉnh cô lập. Một đỉnh cô lập là một thành phần có một đỉnh và không có cạnh.

Quy ước biên:

- Đồ thị một đỉnh, không cạnh là một cây.
- Đồ thị không có đỉnh là một rừng rỗng, có \(n=m=c=0\), nhưng không được gọi là cây trong bài.

## 2. Vì sao chỉ có m = n−1 là chưa đủ?

Xét bốn đỉnh A, B, C, D. Cho A, B, C tạo thành tam giác và D cô lập:

```mermaid
graph LR
    A --- B
    B --- C
    C --- A
    D
```

Ta có:

\[
n=4,\qquad m=3=n-1.
\]

Tuy nhiên, đồ thị không phải cây vì:

- Không liên thông: D không được nối với các đỉnh khác.
- Có chu trình A–B–C–A.

So sánh với đường bốn đỉnh:

```mermaid
graph LR
    A --- B --- C --- D
```

Đồ thị thứ hai cũng có 4 đỉnh, 3 cạnh nhưng liên thông và không có chu trình, nên là cây.

Cùng số đỉnh và số cạnh có thể tạo ra những cấu trúc khác nhau. Một điều kiện đếm phải đi kèm một điều kiện cấu trúc thích hợp.

## 3. Định lý: cây có đúng n−1 cạnh

### 3.1. Phát biểu

Nếu T là cây có n đỉnh, với \(n\ge1\), thì:

\[
\boxed{|E(T)|=n-1.}
\]

Để chứng minh bằng quy nạp, trước hết cần biết có thể bỏ một lá mà vẫn còn cây.

### 3.2. Bổ đề về lá

Một lá của cây có ít nhất hai đỉnh là đỉnh bậc 1. Mọi cây hữu hạn có ít nhất hai đỉnh đều có ít nhất hai lá.

**Chứng minh:** lấy một đường đi dài nhất trong cây. Xét một đầu mút v của đường đó.

- Nếu v có hàng xóm chưa nằm trên đường, có thể kéo dài đường, trái với tính dài nhất.
- Nếu v có hàng xóm khác đỉnh kề ngay trước nó nhưng đã nằm trên đường, cạnh đó cùng một đoạn đường tạo chu trình, trái với tính chất cây.

Vậy v chỉ có đúng một hàng xóm. Hai đầu mút của đường dài nhất đều là lá.

Trường hợp cây một đỉnh được xử lý riêng: đỉnh duy nhất có bậc 0.

### 3.3. Bỏ một lá

Giả sử v là lá và u là hàng xóm duy nhất của nó. Bỏ v cùng cạnh uv:

- Không thể tạo ra chu trình mới vì chỉ xóa đỉnh và cạnh.
- Các đỉnh còn lại vẫn liên thông. Một đường đi giữa hai đỉnh còn lại không cần đi qua v như đỉnh trung gian, vì v chỉ có một cạnh kề.

Do đó phần còn lại vẫn là cây, với ít hơn một đỉnh và một cạnh.

### 3.4. Quy nạp theo số đỉnh

**Cơ sở:** n = 1. Cây chỉ có một đỉnh và không có cạnh, nên \(m=0=n-1\).

**Bước quy nạp:** giả sử mọi cây n−1 đỉnh có n−2 cạnh. Với một cây n đỉnh, n≥2, bỏ một lá. Cây còn lại có n−1 đỉnh nên có n−2 cạnh. Thêm lại lá cùng cạnh duy nhất của nó:

\[
m=(n-2)+1=n-1.
\]

Vậy định lý đúng với mọi \(n\ge1\).

## 4. Công thức tổng quát cho rừng

Giả sử một rừng có c thành phần liên thông, lần lượt chứa:

\[
n_1,n_2,\ldots,n_c
\]

đỉnh. Mỗi thành phần là cây, nên có \(n_i-1\) cạnh.

Cộng theo các thành phần:

\[
m=\sum_{i=1}^{c}(n_i-1)
=\sum_{i=1}^{c}n_i-c.
\]

Vì tổng số đỉnh là n:

\[
\boxed{m=n-c.}
\]

Tương đương:

\[
\boxed{c=n-m\quad\text{khi đồ thị là rừng}.}
\]

Công thức vẫn đúng với rừng rỗng, khi n=m=c=0.

### 4.1. Ví dụ

Một rừng có 9 đỉnh và 6 cạnh thì có:

\[
c=9-6=3
\]

thành phần liên thông.

Trong một rừng không rỗng:

\[
m\le n-1,
\]

vì c≥1. Dấu bằng xảy ra khi và chỉ khi c=1, tức rừng đó là một cây.

### 4.2. Đỉnh cô lập cũng phải được đếm

Nếu một rừng có một cây 4 đỉnh và hai đỉnh cô lập, thì:

\[
n=6,\quad m=3,\quad c=3.
\]

Ta vẫn có \(3=6-3\). Bỏ qua các đỉnh cô lập khi đếm thành phần sẽ làm sai công thức.

## 5. Đồ thị liên thông cần ít nhất n−1 cạnh

### 5.1. Cây khung

Một cây khung của đồ thị liên thông G là một đồ thị con bao trùm vừa giữ toàn bộ đỉnh của G vừa là cây.

Mọi đồ thị hữu hạn liên thông có ít nhất một cây khung. Có thể xây dựng bằng cách:

1. Bắt đầu từ một đỉnh.
2. Khi chưa lấy hết đỉnh, chọn một cạnh nối tập đỉnh đã lấy với một đỉnh chưa lấy.
3. Thêm đỉnh mới và cạnh đó.

Cạnh như vậy luôn tồn tại nếu G liên thông và vẫn còn đỉnh bên ngoài. Mỗi bước thêm đúng một đỉnh mới, nên không tạo chu trình. Sau n−1 bước, ta có một cây trên toàn bộ n đỉnh.

### 5.2. Cận dưới

Cây khung có n−1 cạnh và mọi cạnh của nó đều thuộc G. Vì vậy:

\[
\boxed{G\text{ liên thông}\Longrightarrow m\ge n-1.}
\]

Đây là số liên kết tối thiểu cần thiết để nối n đỉnh trong mô hình vô hướng.

Chiều đảo không đúng. Có ít nhất n−1 cạnh vẫn có thể không liên thông nếu các cạnh tập trung trong một số thành phần.

### 5.3. Tổng quát theo số thành phần

Với đồ thị bất kỳ có c thành phần, chọn một cây khung trong mỗi thành phần. Hợp của chúng là một **rừng khung**, giữ toàn bộ đỉnh và có cùng các thành phần liên thông với G.

Rừng khung có n−c cạnh, nên:

\[
\boxed{m\ge n-c.}
\]

Dấu bằng xảy ra khi và chỉ khi mỗi thành phần không còn cạnh nào ngoài cây khung của nó, tương đương G là một rừng.

## 6. Ba điều kiện đặc trưng của cây

Với đồ thị đơn vô hướng có \(n\ge1\), các phát biểu sau tương đương:

1. G liên thông và không có chu trình.
2. G liên thông và có đúng n−1 cạnh.
3. G không có chu trình và có đúng n−1 cạnh.

### 6.1. Từ cây đến số cạnh

Phát biểu 1 là định nghĩa cây. Định lý đã chứng minh cho m=n−1, nên suy ra cả 2 và 3.

### 6.2. Liên thông và n−1 cạnh suy ra không có chu trình

Giả sử G liên thông, m=n−1 nhưng có chu trình. Xóa một cạnh trên chu trình: hai đầu của cạnh vẫn nối với nhau theo phần còn lại của chu trình, nên đồ thị vẫn liên thông.

Đồ thị mới có n đỉnh và n−2 cạnh, trái với cận dưới n−1 cho đồ thị liên thông.

Vậy G không có chu trình và là cây.

### 6.3. Không có chu trình và n−1 cạnh suy ra liên thông

Vì G là rừng:

\[
m=n-c.
\]

Thay m=n−1:

\[
n-1=n-c\Longrightarrow c=1.
\]

Vậy G liên thông và là cây.

### 6.4. Cách dùng đúng

Muốn chứng minh một đồ thị là cây, không nhất thiết phải kiểm tra cả ba điều kiện liên thông, không chu trình và m=n−1. Hai điều kiện trong một cặp tương đương thích hợp đã đủ.

Nhưng m=n−1 đứng riêng không đủ. Tương tự, “có ít cạnh” không thể thay cho chứng minh không có chu trình.

## 7. Đường đi duy nhất là một đặc trưng khác

Một đồ thị có ít nhất một đỉnh là cây khi và chỉ khi giữa mọi cặp đỉnh có đúng một đường đi đơn.

### 7.1. Nếu là cây

Tính liên thông bảo đảm có ít nhất một đường đi. Nếu có hai đường đi đơn khác nhau giữa cùng hai đỉnh, xét đoạn từ điểm chúng tách ra đến điểm gặp lại: hai đoạn khác nhau tạo một chu trình.

Điều đó mâu thuẫn với tính không chu trình. Vì vậy đường đi là duy nhất.

### 7.2. Nếu có đường đi duy nhất

Có đường đi giữa mọi cặp đỉnh nên đồ thị liên thông. Nếu tồn tại chu trình, giữa hai đỉnh trên chu trình có thể đi theo hai hướng quanh vòng, tạo hai đường đi đơn khác nhau.

Vì vậy không có chu trình, nên đồ thị là cây.

Khi hai đầu là cùng một đỉnh, đường đi đơn được dùng là đường tầm thường độ dài 0. Phát biểu trên không nói mọi hành trình giữa hai đỉnh đều duy nhất: vẫn có thể đi qua lại một cạnh nhiều lần nếu cho phép hành trình lặp.

## 8. Xóa và thêm cạnh trong cây

### 8.1. Xóa bất kỳ cạnh nào đều làm mất liên thông

Cho cạnh e=uv của cây T. Nếu xóa e mà u vẫn nối được với v, đường đi còn lại cùng e tạo thành một chu trình trong T, điều không thể có.

Do đó mọi cạnh của cây đều là **cầu**.

Sau khi xóa một cạnh, ta còn một rừng có:

\[
n\text{ đỉnh},\qquad m=n-2.
\]

Theo công thức rừng:

\[
c=n-(n-2)=2.
\]

Vậy xóa một cạnh của cây tách nó thành đúng hai thành phần.

### 8.2. Thêm một cạnh còn thiếu tạo đúng một chu trình

Giả sử u và v là hai đỉnh khác nhau chưa kề nhau trong T. Vì T là cây, có đúng một đường đi đơn từ u đến v.

Thêm cạnh uv sẽ khép đường đi đó thành một chu trình. Mọi chu trình mới đều phải dùng cạnh mới, vì T ban đầu không có chu trình. Bỏ cạnh mới khỏi một chu trình như vậy sẽ cho đường đi đơn u–v trong T, vốn duy nhất.

Do đó chỉ có đúng một chu trình được tạo ra.

Điều kiện “thêm một cạnh còn thiếu” bảo đảm vẫn ở trong mô hình đồ thị đơn. Không tự thêm bản sao của một cạnh đã có.

### 8.3. Tối thiểu liên thông và tối đại không chu trình

Trên một tập đỉnh cố định, cây có thể được nhìn theo hai cách:

- **Tối thiểu về cạnh trong các đồ thị liên thông:** bỏ bất kỳ cạnh nào cũng mất liên thông.
- **Tối đại về cạnh trong các đồ thị không chu trình:** thêm bất kỳ cạnh còn thiếu nào cũng tạo chu trình.

Hai phát biểu này nói về việc thêm hoặc bớt cạnh, không phải một so sánh về trọng số.

## 9. Xóa một đỉnh của cây

Cho một đỉnh v của cây có bậc d. Xóa v cùng d cạnh kề tạo một rừng.

Số đỉnh mới:

\[
n'=n-1.
\]

Số cạnh mới:

\[
m'=(n-1)-d.
\]

Theo công thức rừng:

\[
\boxed{c'=n'-m'=d.}
\]

Vì vậy:

- Xóa một lá của cây có ít nhất hai đỉnh còn đúng một thành phần, tức vẫn là cây.
- Xóa tâm của sao có n−1 lá tạo n−1 thành phần cô lập.
- Xóa một đỉnh bậc 3 tách cây thành ba thành phần.

Nếu cây chỉ có một đỉnh thì d=0; xóa nó tạo rừng rỗng với 0 thành phần, cũng phù hợp công thức.

Kết luận “xóa đỉnh bậc d tạo d thành phần” dùng giả thiết cây. Trong đồ thị có chu trình, các hàng xóm của v có thể vẫn nối với nhau bằng đường khác.

## 10. Số cạnh dư so với một rừng khung

Với đồ thị bất kỳ có n đỉnh, m cạnh và c thành phần, đặt:

\[
\boxed{\beta=m-n+c.}
\]

Ta đã biết m≥n−c, nên \(\beta\ge0\).

Chọn một rừng khung có n−c cạnh. Khi đó \(\beta\) chính là số cạnh nằm ngoài rừng khung này.

- \(\beta=0\) khi và chỉ khi đồ thị là rừng.
- Nếu đồ thị liên thông, \(\beta=m-n+1\).
- Thêm mỗi cạnh ngoài rừng khung vào rừng khung tạo một chu trình theo đường đi duy nhất giữa hai đầu của nó trong thành phần tương ứng.

Đại lượng \(\beta\) thường được gọi là hạng chu trình. Nó không phải số lượng tất cả chu trình đơn khác nhau của đồ thị.

### 10.1. Ví dụ có nhiều chu trình hơn số cạnh dư

Xét hình vuông A–B–C–D–A và đường chéo AC. Có:

\[
n=4,\quad m=5,\quad c=1,
\]

nên:

\[
\beta=5-4+1=2.
\]

Tuy nhiên, có ba chu trình đơn: hai tam giác A–B–C–A, A–C–D–A và vòng vuông A–B–C–D–A.

Hai cạnh dư so với một cây khung không đồng nghĩa chỉ có hai chu trình đơn.

### 10.2. Số cạnh phải bỏ để còn rừng

Có thể xóa đúng \(\beta\) cạnh ngoài một rừng khung để nhận được rừng mà vẫn giữ nguyên các thành phần liên thông ban đầu.

Không thể làm ít hơn \(\beta\) lần xóa cạnh để nhận một rừng trên cùng tập đỉnh: rừng cuối có số thành phần ít nhất c, nên số cạnh không vượt quá n−c.

Do đó, \(\beta\) cũng là số cạnh tối thiểu cần xóa để loại hết chu trình nếu chỉ cho phép xóa cạnh.

## 11. Thêm cạnh giữa các thành phần

Nếu một cạnh mới nối hai thành phần liên thông khác nhau:

\[
m'=m+1,\qquad c'=c-1.
\]

Khi đó:

\[
\beta'=(m+1)-n+(c-1)=\beta.
\]

Cạnh mới nối các phần đang rời nhau và không tạo chu trình mới.

Nếu thêm một cạnh còn thiếu giữa hai đỉnh đã ở cùng thành phần:

\[
m'=m+1,\qquad c'=c,
\]

nên \(\beta'=\beta+1\). Lúc này cạnh mới nối hai đỉnh đã có đường đi với nhau, tạo ít nhất một chu trình.

Riêng khi thành phần ban đầu là cây, đường đi giữa hai đầu là duy nhất nên tạo đúng một chu trình. Với một thành phần đã có nhiều chu trình, một cạnh mới có thể nằm trong nhiều chu trình đơn khác nhau.

## 12. Kiểm tra cây bằng số cạnh và phép duyệt

Một cách kiểm tra trực tiếp dựa trên đặc trưng:

\[
G\text{ là cây}
\Longleftrightarrow
G\text{ liên thông và }m=n-1.
\]

### 12.1. Java với danh sách kề

Đầu vào được giả định là danh sách kề hợp lệ của đồ thị đơn vô hướng: các chỉ số đúng miền, không có khuyên, không có mục trùng, mỗi cạnh xuất hiện ở cả hai đầu.

```java
public final class TreeCheck {
    public static boolean isTree(int[][] adjacency) {
        int n = adjacency.length;
        if (n == 0) {
            return false;
        }

        long degreeSum = 0;
        for (int[] neighbors : adjacency) {
            degreeSum += neighbors.length;
        }
        long edgeCount = degreeSum / 2;
        if (edgeCount != n - 1L) {
            return false;
        }

        boolean[] visited = new boolean[n];
        int[] queue = new int[n];
        int head = 0;
        int tail = 0;
        queue[tail++] = 0;
        visited[0] = true;

        while (head < tail) {
            int vertex = queue[head++];
            for (int next : adjacency[vertex]) {
                if (!visited[next]) {
                    visited[next] = true;
                    queue[tail++] = next;
                }
            }
        }
        return tail == n;
    }
}
```

Tổng độ dài danh sách kề bằng 2m, nên chia hai để có số cạnh. Biến tổng dùng `long` để tránh giới hạn nhỏ hơn của tổng kiểu `int`.

Mỗi đỉnh được đưa vào hàng đợi nhiều nhất một lần vì được đánh dấu ngay khi thêm. Nếu cuối cùng có n đỉnh được thăm, đồ thị liên thông.

Với đầu vào hợp lệ, thuật toán dùng \(O(n+m)\) thời gian và \(O(n)\) bộ nhớ phụ.

### 12.2. Vì sao không cần kiểm tra chu trình thêm lần nữa?

Vì đã kiểm tra liên thông và đúng n−1 cạnh. Định lý tương đương chứng minh rằng hai điều kiện này đủ để loại chu trình.

Điều đó khác với việc chỉ kiểm tra n−1 cạnh rồi bỏ qua phép duyệt. Phản ví dụ tam giác cộng một đỉnh cô lập vẫn phải bị từ chối.

### 12.3. Lựa chọn dùng tập hợp rời nhau

Nếu đầu vào là danh sách cạnh, có thể dùng cấu trúc tập hợp rời nhau:

1. Ban đầu mỗi đỉnh là một thành phần.
2. Với cạnh uv, nếu u và v đã cùng thành phần, cạnh đó tạo chu trình.
3. Nếu khác thành phần, hợp nhất chúng.
4. Sau khi xử lý, kiểm tra còn đúng một thành phần và không phát hiện chu trình.

Mỗi cạnh nối hai thành phần khác nhau làm số thành phần giảm đúng một. Vì thế cần n−1 phép hợp nhất thành công để từ n thành phần ban đầu còn một thành phần.

## 13. Cây duyệt không có nghĩa đồ thị gốc là cây

Khi duyệt một đồ thị liên thông bằng BFS hoặc DFS, các cạnh dùng để khám phá đỉnh mới tạo một cây khung. Cây khám phá có n−1 cạnh ngay cả khi đồ thị gốc có thêm nhiều cạnh tạo chu trình.

Do đó:

- Đếm cạnh của cây cha do phép duyệt tạo ra không thay thế việc đếm cạnh của đồ thị đầu vào.
- Đồ thị gốc có thể có cạnh không thuộc cây duyệt.
- Nếu đồ thị không liên thông, duyệt lần lượt mọi thành phần tạo một rừng gồm n−c cạnh khám phá.

Đây là khác biệt giữa một cấu trúc được thuật toán trích ra và toàn bộ cấu trúc đầu vào.

## 14. Phạm vi áp dụng

### 14.1. Trọng số không thay đổi số cạnh của cây

Một cây có thể có trọng số, nhưng vẫn có n−1 cạnh. Công thức không phụ thuộc trọng số dương, âm hay bằng 0.

Bài toán chọn cây khung có tổng trọng số nhỏ nhất là một bài toán tối ưu bổ sung. Việc một cây khung có n−1 cạnh chưa nói nó có tổng trọng số tối ưu.

### 14.2. Đồ thị có hướng cần định nghĩa khác

Các định lý của bài dùng liên thông vô hướng. Nếu cạnh có hướng, n−1 cạnh và liên thông sau khi bỏ hướng chưa đủ để có một gốc đi tới mọi đỉnh.

Ví dụ:

\[
A\to B\leftarrow C
\]

có ba đỉnh, hai cạnh và đồ thị nền vô hướng là một cây, nhưng không có đỉnh nào đi theo hướng cạnh đến được cả hai đỉnh còn lại.

Khi xét cây có gốc với các cạnh định hướng, phải nói thêm điều kiện về gốc, chiều cạnh và khả năng đi tới.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Có n−1 cạnh thì chắc là cây | Cần thêm liên thông hoặc không chu trình |
| Có ít nhất n−1 cạnh thì chắc liên thông | Cạnh có thể tập trung trong một số thành phần |
| Đồ thị không chu trình luôn có n−1 cạnh | Rừng có c thành phần có n−c cạnh |
| Bỏ qua đỉnh cô lập khi đếm thành phần | Mỗi đỉnh cô lập là một thành phần riêng |
| Mọi hành trình giữa hai đỉnh của cây đều duy nhất | Chỉ đường đi đơn là duy nhất; hành trình có thể đi lặp |
| Thêm một cạnh vào đồ thị bất kỳ luôn tạo đúng một chu trình | Đúng một khi nối hai đỉnh trong một cây; trường hợp khác cần xét thêm |
| n−m luôn là số thành phần | Công thức này yêu cầu đồ thị là rừng |
| Số cạnh dư bằng số mọi chu trình đơn | Các chu trình đơn có thể kết hợp và nhiều hơn số cạnh dư |
| Cây BFS có n−1 cạnh nên đầu vào là cây | Cây BFS có thể chỉ là một cây khung của đồ thị nhiều cạnh hơn |

## 16. Bài tập tự luyện có lời giải

### Bài 1. Đếm cạnh của cây

Một cây có 17 đỉnh. Nó có bao nhiêu cạnh?

**Lời giải:**

\[
m=17-1=16.
\]

### Bài 2. Đếm thành phần của rừng

Một rừng có 12 đỉnh và 8 cạnh. Có bao nhiêu thành phần liên thông?

**Lời giải:**

\[
c=n-m=12-8=4.
\]

Điều kiện rừng là phần cho phép dùng công thức này.

### Bài 3. Dùng cặp điều kiện đủ

G là đồ thị đơn vô hướng liên thông có 10 đỉnh và 9 cạnh. Có cần kiểm tra thêm chu trình để kết luận G là cây không?

**Lời giải:** không cần về mặt toán học. Tính liên thông và m=n−1 đã đủ. Nếu có chu trình, bỏ một cạnh trên chu trình vẫn liên thông nhưng chỉ còn 8 cạnh, trái cận dưới 9.

### Bài 4. Số cạnh chưa đủ

Một đồ thị có 6 đỉnh và 5 cạnh. Hãy mô tả một trường hợp không phải cây.

**Lời giải:** lấy một tam giác trên ba đỉnh và một đường ba đỉnh trên ba đỉnh còn lại. Tổng số cạnh là \(3+2=5\), nhưng có hai thành phần và một chu trình.

### Bài 5. Xóa đỉnh

Xóa một đỉnh bậc 4 khỏi một cây. Phần còn lại có bao nhiêu thành phần?

**Lời giải:** có đúng 4 thành phần. Xóa đỉnh cùng bốn cạnh kề tạo rừng với số thành phần bằng bậc của đỉnh bị xóa.

### Bài 6. Cạnh dư

Một đồ thị có 9 đỉnh, 11 cạnh và 2 thành phần. Cần xóa ít nhất bao nhiêu cạnh để còn một rừng trên cùng tập đỉnh?

**Lời giải:**

\[
\beta=m-n+c=11-9+2=4.
\]

Chọn một cây khung trong mỗi thành phần rồi bỏ bốn cạnh ngoài rừng khung sẽ đạt được, nên số tối thiểu là 4.

### Bài 7. Nối các thành phần của rừng

Một rừng có c≥1 thành phần. Cần thêm tối thiểu bao nhiêu cạnh để trở thành cây, nếu được nối các đỉnh ở các thành phần khác nhau?

**Lời giải:** cần c−1 cạnh. Mỗi cạnh nối hai thành phần chỉ giảm số thành phần một đơn vị. Nối lần lượt các thành phần khác nhau c−1 lần sẽ đạt liên thông mà không tạo chu trình.

## 17. Các ý cần ghi nhớ

- Cây có n≥1 đỉnh thì có đúng n−1 cạnh.
- Rừng có n đỉnh và c thành phần thì có n−c cạnh.
- Đồ thị liên thông cần ít nhất n−1 cạnh; đồ thị có c thành phần cần ít nhất n−c cạnh.
- Với n≥1, liên thông cộng n−1 cạnh, hoặc không chu trình cộng n−1 cạnh, đều đủ để kết luận là cây.
- Trong cây, đường đi đơn giữa hai đỉnh là duy nhất, mọi cạnh là cầu và thêm một cạnh còn thiếu tạo đúng một chu trình.
- Đại lượng m−n+c đo số cạnh dư so với một rừng khung, không đếm trực tiếp mọi chu trình đơn.
- Khi triển khai, phải kiểm tra đúng đồ thị đầu vào và giữ nguyên các giả thiết về hướng, cạnh và đỉnh cô lập.