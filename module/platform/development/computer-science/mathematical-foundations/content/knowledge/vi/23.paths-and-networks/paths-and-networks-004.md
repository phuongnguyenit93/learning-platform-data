# Đường đi Hamilton, chu trình Hamilton và sự khác biệt với Euler

Hai yêu cầu “đi qua mọi địa điểm” và “đi qua mọi đoạn đường” nghe gần nhau nhưng theo dõi hai đối tượng khác nhau. Hamilton yêu cầu bao phủ **đỉnh**; Euler yêu cầu bao phủ **cạnh**. Một tuyến có thể đáp ứng yêu cầu này mà không đáp ứng yêu cầu kia.

Trong chương **Đường đi và mạng**, bài này định nghĩa chính xác đường đi và chu trình Hamilton, phân biệt với Euler, xây dựng các điều kiện kiểm tra và giải thích cách tìm kiếm nghiệm. Trọng tâm là chuyển yêu cầu thực tế thành đúng đối tượng toán học trước khi lựa chọn thuật toán.

## 1. Mô hình và quy ước

Xét đồ thị hữu hạn, đơn, vô hướng:

\[
G=(V,E),\qquad |V|=n,\quad |E|=m.
\]

Không có khuyên và không có cạnh song song.

Theo quy ước của bài:

- Đường đi không lặp đỉnh.
- Vết đi không lặp cạnh nhưng có thể lặp đỉnh.
- Chu trình đơn khép kín và không lặp đỉnh, trừ lần trở lại đỉnh đầu ở cuối.
- Chu trình đơn vô hướng có ít nhất ba cạnh.

Các tên “đường đi Euler” và “chu trình Euler” thường được dùng theo nghĩa chuyên biệt cho vết đi Euler mở hoặc đóng. Chúng không bắt buộc thỏa điều kiện không lặp đỉnh của path hoặc cycle đơn.

## 2. Đường đi Hamilton

### 2.1. Định nghĩa

Một đường đi Hamilton là đường đi đi qua **mọi đỉnh của G đúng một lần**.

Nếu các đỉnh được viết theo thứ tự:

\[
(v_1,v_2,\ldots,v_n),
\]

thì cần:

1. \(v_1,\ldots,v_n\) đôi một khác nhau và tạo thành toàn bộ V.
2. \(\{v_i,v_{i+1}\}\in E\) với mọi \(1\le i<n\).

Đường đi Hamilton có đúng:

\[
\boxed{n-1\text{ cạnh}.}
\]

Nó không phải dùng mọi cạnh của G. Các cạnh khác có thể không được đi qua.

### 2.2. Ví dụ

Trong đồ thị đầy đủ \(K_4\) trên các đỉnh A, B, C, D, dãy:

\[
A-B-C-D
\]

là một đường đi Hamilton. Nó chỉ dùng ba trong sáu cạnh của đồ thị.

Một đường đi Hamilton không nhất thiết là đường ngắn nhất giữa hai đầu. Điều kiện Hamilton yêu cầu đi qua các đỉnh còn lại, trong khi đường ngắn nhất thông thường không bắt buộc điều đó.

### 2.3. Trường hợp biên

Cây một đỉnh có đường đi Hamilton tầm thường gồm chính đỉnh đó, dài 0.

Với \(n\ge2\), đường đi Hamilton có hai đầu khác nhau. Trong bài này không dùng một dãy không có đỉnh làm đường đi Hamilton.

## 3. Chu trình Hamilton

### 3.1. Định nghĩa

Với \(n\ge3\), chu trình Hamilton là một chu trình đi qua mọi đỉnh của G đúng một lần trước khi trở lại điểm xuất phát:

\[
(v_1,v_2,\ldots,v_n,v_1).
\]

Ngoài các cạnh liên tiếp của đường đi Hamilton, cần thêm cạnh khép vòng:

\[
\{v_n,v_1\}\in E.
\]

Chu trình Hamilton có đúng:

\[
\boxed{n\text{ cạnh}.}
\]

Đỉnh \(v_1\) xuất hiện ở cuối chỉ để biểu diễn lần quay về; đó không phải lần ghé một đỉnh mới.

### 3.2. Quan hệ với đường đi Hamilton

Nếu có chu trình Hamilton, xóa một cạnh của nó sẽ tạo một đường đi Hamilton.

Chiều đảo không đúng. Đồ thị đường \(P_n\), với \(n\ge3\), có đường đi Hamilton là toàn bộ đường, nhưng không có chu trình Hamilton vì hai đầu mút không được nối để khép vòng.

Muốn khép một đường đi Hamilton cụ thể thành chu trình, phải có cạnh giữa đúng hai đầu của đường đó.

### 3.3. Nhiều cách viết có thể mô tả cùng một chu trình

Trong đồ thị vô hướng, đổi điểm bắt đầu hoặc đảo chiều đi quanh cùng một vòng thường không tạo một chu trình cấu trúc mới.

Ví dụ:

\[
A-B-C-D-A
\]

và:

\[
C-D-A-B-C
\]

mô tả cùng vòng. Nếu bài toán đếm các tuyến có điểm xuất phát hoặc chiều được đánh dấu, quy tắc phân biệt kết quả có thể khác và phải được nêu rõ.

## 4. Euler theo dõi cạnh, Hamilton theo dõi đỉnh

Một vết đi Euler dùng mọi cạnh của G đúng một lần. Nó được phép gặp lại một đỉnh nhiều lần.

Một vết đi Euler đóng, thường gọi là chu trình Euler, còn quay về đỉnh xuất phát.

So sánh:

| Nội dung | Hamilton | Euler |
|---|---|---|
| Đối tượng phải bao phủ | Mọi đỉnh | Mọi cạnh |
| Điều kiện không lặp | Không lặp đỉnh, ngoài lần khép vòng | Không lặp cạnh |
| Có thể bỏ cạnh của G? | Có | Không |
| Có thể gặp lại đỉnh ở giữa? | Không | Có |
| Độ dài dạng mở | n−1 đối với đường Hamilton | m đối với vết đi Euler |
| Độ dài dạng đóng | n đối với chu trình Hamilton | m đối với vết đi Euler đóng |

Đây là khác biệt về định nghĩa, không phải chỉ khác tên gọi hoặc cách chọn đỉnh xuất phát.

### 4.1. Đỉnh cô lập làm rõ sự khác nhau

Nếu n≥2 và G có một đỉnh cô lập, không thể có đường đi Hamilton: phải thăm đỉnh đó và các đỉnh khác trong cùng một đường.

Trong bài toán Euler, một đỉnh cô lập không có cạnh cần phục vụ. Nếu các cạnh còn lại nằm trong một thành phần phù hợp, vẫn có thể có vết đi dùng hết mọi cạnh mà không tới đỉnh cô lập.

Khi phát biểu điều kiện Euler, vì vậy cần nói tới phần đồ thị gồm các đỉnh có bậc dương, không tự yêu cầu mọi đỉnh cô lập cùng nằm trên tuyến.

## 5. Điều kiện Euler và vì sao không dùng được cho Hamilton

Với \(m\ge1\), một đồ thị vô hướng có vết đi Euler khi và chỉ khi:

1. Các đỉnh có bậc dương nằm trong cùng một thành phần liên thông.
2. Số đỉnh bậc lẻ bằng 0 hoặc 2.

Nếu mọi bậc đều chẵn, có vết đi Euler đóng. Nếu có đúng hai đỉnh bậc lẻ, một vết đi Euler mở bắt đầu ở một đỉnh lẻ và kết thúc ở đỉnh lẻ còn lại.

Tính chẵn lẻ xuất hiện vì tại một đỉnh trung gian, mỗi lần đi vào phải được ghép với một lần đi ra, sử dụng hai cạnh khác nhau. Hai đầu của tuyến mở có thể thiếu một lần ghép.

Các điều kiện này theo dõi khả năng dùng **cạnh**, nên không phải tiêu chuẩn cho Hamilton. Biết mọi bậc chẵn không bảo đảm có đường đi Hamilton; có nhiều đỉnh bậc lẻ cũng không cấm chu trình Hamilton.

Bài này nêu điều kiện Euler cho trường hợp có cạnh. Trường hợp không có cạnh có thể xử lý bằng một hành trình tầm thường theo quy ước của bài toán và không giúp phân biệt những yêu cầu bao phủ đang xét.

## 6. Những ví dụ tách biệt hai khái niệm

### 6.1. Có cả hai: một chu trình

Trong \(C_n\), với n≥3, đi một vòng qua các đỉnh:

- Thăm mỗi đỉnh đúng một lần trước khi khép vòng.
- Dùng mỗi cạnh đúng một lần.

Vì vậy cùng một tuyến là chu trình Hamilton và vết đi Euler đóng.

### 6.2. Có Hamilton nhưng không có Euler: K4

\(K_4\) có chu trình Hamilton:

\[
A-B-C-D-A.
\]

Nhưng mỗi đỉnh của \(K_4\) có bậc 3. Có bốn đỉnh bậc lẻ, nên không có vết đi Euler, kể cả dạng mở.

Chu trình Hamilton chỉ dùng bốn trong sáu cạnh. Việc còn cạnh chưa dùng không vi phạm yêu cầu Hamilton.

### 6.3. Có Euler nhưng không có cả đường Hamilton

Xét ba tam giác cùng chung đúng một đỉnh A:

\[
A-B-C-A,
\qquad A-D-E-A,
\qquad A-F-G-A.
\]

```mermaid
graph TD
    A --- B
    B --- C
    C --- A
    A --- D
    D --- E
    E --- A
    A --- F
    F --- G
    G --- A
```

Đồ thị liên thông. A có bậc 6; sáu đỉnh còn lại đều bậc 2. Một vết đi Euler đóng là:

\[
A-B-C-A-D-E-A-F-G-A.
\]

Tuy nhiên, không có đường đi Hamilton. Nếu bỏ A, đồ thị còn ba thành phần \(\{B,C\}\), \(\{D,E\}\), \(\{F,G\}\). Muốn đi qua cả ba nhóm trong một đường phải dùng A để chuyển nhóm nhiều hơn một lần, làm lặp A.

Việc cho phép lặp đỉnh là phần thiết yếu giúp Euler thực hiện được ở ví dụ này.

### 6.4. Không có cả hai: sao ba lá

Trong \(K_{1,3}\), có ba lá. Một đường đi Hamilton chỉ có hai đầu, nhưng mỗi lá phải là một đầu vì chỉ có một cạnh kề. Do đó không có đường đi Hamilton.

Bậc của tâm là 3 và mỗi lá bậc 1: có bốn đỉnh bậc lẻ, nên cũng không có vết đi Euler.

## 7. Các điều kiện cần cho Hamilton

Một điều kiện cần giúp loại trường hợp không thể có nghiệm. Thỏa điều kiện cần chưa chứng minh có nghiệm.

### 7.1. Tính liên thông

Nếu n≥2 và có đường đi Hamilton, G phải liên thông vì đường đó đã nối toàn bộ đỉnh.

Liên thông chưa đủ. Sao ba lá là đồ thị liên thông không có đường đi Hamilton.

### 7.2. Bậc và lá

Nếu có chu trình Hamilton thì mọi đỉnh dùng hai cạnh của chu trình, nên:

\[
\boxed{\deg(v)\ge2\quad\text{với mọi }v.}
\]

Nếu có đường đi Hamilton và n≥2, mọi đỉnh đều có bậc ít nhất 1. Một đỉnh bậc 1 phải nằm ở một trong hai đầu đường, nên đồ thị có không quá hai đỉnh bậc 1.

Có không quá hai lá vẫn chưa đủ để kết luận có đường Hamilton; các ràng buộc toàn cục khác có thể cản trở.

### 7.3. Chu trình Hamilton không cho phép đỉnh cắt

Nếu G có chu trình Hamilton, xóa một đỉnh bất kỳ khỏi chu trình sẽ còn một đường đi qua mọi đỉnh còn lại. Vì vậy G sau khi xóa đỉnh đó vẫn liên thông.

Do đó, một đồ thị có chu trình Hamilton không thể có đỉnh cắt. Tương tự, nó không có cầu: xóa một cạnh bất kỳ của chu trình vẫn còn đường nối toàn bộ đỉnh; các cạnh ngoài chu trình cũng không thiết yếu cho liên thông.

Không có đỉnh cắt và không có cầu là những điều kiện cần, không phải tiêu chuẩn đầy đủ cho Hamilton.

## 8. Một điều kiện cần tổng quát bằng số thành phần

Với \(S\subseteq V\), ký hiệu \(c(G-S)\) là số thành phần của đồ thị sau khi xóa S cùng các cạnh kề. Đồ thị không có đỉnh có 0 thành phần.

### 8.1. Đường đi Hamilton

Nếu xóa |S| đỉnh khỏi một đường, phần còn lại có nhiều nhất |S|+1 đoạn. G−S còn có thể có các cạnh khác nối các đoạn, nên số thành phần không thể nhiều hơn số đoạn đó.

Vì vậy:

\[
\boxed{G\text{ có đường Hamilton}
\Longrightarrow c(G-S)\le|S|+1.}
\]

Ví dụ ba tam giác chung A vi phạm với S={A}: có 3 thành phần nhưng \(|S|+1=2\).

### 8.2. Chu trình Hamilton

Nếu S không rỗng, xóa |S| đỉnh khỏi một chu trình tạo nhiều nhất |S| đoạn. Do đó:

\[
\boxed{G\text{ có chu trình Hamilton},\ S\ne\varnothing
\Longrightarrow c(G-S)\le|S|.}
\]

Với S chỉ gồm một đỉnh, điều này cho lại kết luận không có đỉnh cắt.

Đây vẫn là điều kiện cần. Nó hữu ích để bác bỏ khả năng tồn tại, nhưng việc kiểm tra một vài tập S không thay thế chứng minh đầy đủ về một tuyến Hamilton.

## 9. Điều kiện từ đồ thị hai phía

Trong đồ thị hai phía với các phía L và R, mỗi bước đi đổi phía.

- Một chu trình Hamilton phải có cùng số đỉnh ở hai phía:

\[
\boxed{|L|=|R|.}
\]

- Một đường đi Hamilton có thể bắt đầu và kết thúc khác phía hoặc cùng phía, nên:

\[
\boxed{\bigl||L|-|R|\bigr|\le1.}
\]

Ví dụ, \(K_{2,3}\) có đường Hamilton theo thứ tự:

\[
R_1-L_1-R_2-L_2-R_3,
\]

nhưng không có chu trình Hamilton vì hai phía khác kích thước.

Đồ thị này liên thông, mọi bậc ít nhất 2 và không có đỉnh cắt, nhưng vẫn không có chu trình Hamilton. Như vậy, các điều kiện cần đơn giản không đủ để quyết định bài toán.

## 10. Một điều kiện đủ: định lý Dirac

Với đồ thị đơn vô hướng có n≥3 đỉnh, nếu:

\[
\boxed{\deg(v)\ge\frac n2\quad\text{với mọi }v,}
\]

thì G có chu trình Hamilton.

Đây là **điều kiện đủ**. Nó không phải điều kiện cần. Ví dụ \(C_6\) có chu trình Hamilton là chính nó, nhưng bậc mọi đỉnh bằng 2, nhỏ hơn 6/2=3.

### Ý tưởng chứng minh

Lấy một đường đi dài nhất \(v_1,\ldots,v_k\). Mọi hàng xóm của hai đầu đều phải nằm trên đường, nếu không có thể kéo dài nó.

Xét các vị trí i từ 1 đến k−1:

- Những i có cạnh \(v_1v_{i+1}\).
- Những i có cạnh \(v_iv_k\).

Tổng số vị trí được đánh dấu, tính cả hai loại, bằng \(\deg(v_1)+\deg(v_k)\ge n\). Chỉ có k−1 vị trí và k≤n, nên có một vị trí thuộc cả hai loại.

Hai cạnh ở vị trí đó cho phép khép toàn bộ đường thành một chu trình qua k đỉnh, bằng cách đi từ \(v_1\) đến \(v_i\), nhảy đến \(v_k\), đi ngược về \(v_{i+1}\), rồi trở lại \(v_1\).

Điều kiện bậc cũng buộc G liên thông: mỗi thành phần phải có hơn n/2 đỉnh, nên không thể có hai thành phần. Nếu chu trình trên chưa dùng hết đỉnh, có một cạnh từ một đỉnh ngoài chu trình vào chu trình. Mở vòng tại đầu nối đó sẽ tạo một đường dài hơn đường đã chọn, mâu thuẫn.

Vậy k=n và chu trình là Hamilton.

## 11. Tìm đường Hamilton bằng quay lui

Một cách tìm kiếm trực tiếp là xây dựng dãy đỉnh từng vị trí:

1. Chọn đỉnh đầu.
2. Mở rộng bằng một hàng xóm chưa dùng.
3. Khi dùng đủ mọi đỉnh, kiểm tra yêu cầu kết thúc.
4. Nếu không thể mở rộng, quay lui và thử lựa chọn khác.

Với đường Hamilton, dùng đủ n đỉnh là đủ. Với chu trình Hamilton, còn phải có cạnh nối đỉnh cuối về đỉnh đầu.

### 11.1. Java: tìm một chu trình Hamilton

Mã sau dùng ma trận kề hợp lệ của đồ thị đơn vô hướng. Nó cố định đỉnh bắt đầu là 0; một chu trình Hamilton nếu tồn tại luôn có thể viết lại bắt đầu ở đỉnh đó.

```java
import java.util.Arrays;

public final class HamiltonCycle {
    public static int[] find(boolean[][] adjacent) {
        int n = adjacent.length;
        if (n < 3) {
            return null;
        }

        int[] path = new int[n];
        boolean[] used = new boolean[n];
        path[0] = 0;
        used[0] = true;

        if (!search(adjacent, path, used, 1)) {
            return null;
        }
        int[] cycle = Arrays.copyOf(path, n + 1);
        cycle[n] = path[0];
        return cycle;
    }

    private static boolean search(boolean[][] adjacent, int[] path,
                                  boolean[] used, int position) {
        int n = path.length;
        if (position == n) {
            return adjacent[path[n - 1]][path[0]];
        }

        int previous = path[position - 1];
        for (int next = 1; next < n; next++) {
            if (!used[next] && adjacent[previous][next]) {
                path[position] = next;
                used[next] = true;
                if (search(adjacent, path, used, position + 1)) {
                    return true;
                }
                used[next] = false;
            }
        }
        return false;
    }
}
```

Bất biến của tìm kiếm là phần đầu `path[0..position-1]` luôn là một đường đi hợp lệ, không lặp đỉnh. Khi đủ n vị trí, mọi đỉnh đã được dùng đúng một lần; phép kiểm tra cuối xác nhận cạnh khép vòng.

Nếu trả về `null`, mọi lựa chọn trong không gian tìm kiếm đã bị loại hoặc đã được thử mà không thành công. Với ma trận hợp lệ và quy ước n≥3, thuật toán tìm đúng một chu trình nếu có.

Trong trường hợp xấu nhất, lượng tìm kiếm tăng theo giai thừa; một cận thời gian trực tiếp là \(O(n!)\), với kiểm tra cạnh ma trận có chi phí hằng số. Bộ nhớ phụ cho đường, đánh dấu và ngăn xếp là \(O(n)\), ngoài ma trận đầu vào.

## 12. Quy hoạch động theo tập đỉnh

Một hướng khác dùng trạng thái:

\[
DP[S][v]=\text{đúng}
\]

nếu có đường đi dùng đúng các đỉnh trong S và kết thúc tại v.

Với bài toán đường Hamilton không cố định đầu:

\[
DP[\{v\}][v]=\text{đúng}\quad\text{với mọi }v.
\]

Từ trạng thái đúng, nếu \(u\notin S\) và có cạnh vu, đặt:

\[
DP[S\cup\{u\}][u]=\text{đúng}.
\]

Có đường Hamilton khi tồn tại v với \(DP[V][v]\) đúng.

Với chu trình Hamilton, cố định đầu r, chỉ khởi tạo \(DP[\{r\}][r]\). Cuối cùng cần một v sao cho \(DP[V][v]\) đúng và có cạnh vr.

Có \(2^n\) tập S và tối đa n đỉnh cuối. Cách triển khai trực tiếp có thời gian \(O(n^2 2^n)\), bộ nhớ \(O(n2^n)\). Phương pháp tái sử dụng các trạng thái trùng nhau nhưng vẫn có quy mô theo cấp số mũ.

Bài toán quyết định Hamilton trên đồ thị tổng quát là một bài toán NP-đầy đủ. Điều này khác với tiêu chuẩn Euler dựa trên liên thông và bậc, cũng như các thuật toán xây dựng vết đi Euler có thể xử lý theo số đỉnh và cạnh.

## 13. Mô hình tuyến đường và bài toán người du lịch

### 13.1. Chọn đúng yêu cầu bao phủ

- Nếu mỗi địa điểm là một đỉnh và cần thăm mọi địa điểm đúng một lần, đó là dạng yêu cầu Hamilton.
- Nếu mỗi đoạn đường là một cạnh cần được phục vụ đúng một lần, đó là dạng yêu cầu Euler.

Nếu thực tế cho phép đi lặp hoặc không yêu cầu “đúng một lần”, bài toán có thể là một biến thể khác. Không nên áp đặt điều kiện Hamilton hoặc Euler chỉ vì câu mô tả có từ “đi qua tất cả”.

### 13.2. Hamilton không tự tối ưu chi phí

Hamilton là một điều kiện tồn tại tuyến theo đỉnh. Nếu cạnh có trọng số và cần một chu trình Hamilton có tổng chi phí nhỏ nhất, ta có một dạng bài toán người du lịch.

Một chu trình Hamilton bất kỳ là nghiệm hợp lệ về bao phủ, nhưng chưa chắc có chi phí nhỏ nhất. Bài toán tồn tại và bài toán tối ưu cần được phân biệt.

Trọng số và cách xây dựng cạnh cũng phải được giải thích. Nếu một cạnh giữa hai điểm đại diện cho cả một tuyến đi trong mạng gốc, việc không lặp đỉnh ở đồ thị mô hình không tự có nghĩa không đi lại bất kỳ vị trí trung gian nào trong mạng thực.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Hamilton dùng mọi cạnh đúng một lần | Đó là yêu cầu Euler; Hamilton theo dõi mọi đỉnh |
| Euler không được quay lại đỉnh | Euler cấm lặp cạnh, có thể lặp đỉnh |
| Mọi đỉnh bậc chẵn thì có Hamilton | Chẵn lẻ bậc là công cụ Euler, không phải tiêu chuẩn Hamilton |
| Có đường Hamilton thì luôn khép thành chu trình | Phải có cạnh giữa hai đầu của một đường phù hợp |
| Liên thông và bậc tối thiểu 2 thì có chu trình Hamilton | K2,3 là phản ví dụ |
| Không thỏa Dirac thì không có chu trình Hamilton | Dirac là điều kiện đủ, không phải điều kiện cần |
| Duyệt BFS hoặc DFS đến được mọi đỉnh là đã có đường Hamilton | Thứ tự khám phá không nhất thiết tạo đường không lặp đi qua mọi đỉnh |
| Chu trình Hamilton là tuyến chi phí thấp nhất | Cần thêm một bài toán tối ưu trọng số |
| Cùng dùng quay lui thì chi phí luôn như nhau | Phải phân tích trạng thái, cách cắt nhánh và trường hợp xấu nhất |

## 15. Bài tập tự luyện có lời giải

### Bài 1. So sánh trên K4

K4 có chu trình Hamilton không? Có vết đi Euler không?

**Lời giải:** có chu trình Hamilton qua bốn đỉnh. Không có vết đi Euler vì cả bốn đỉnh đều bậc 3, tạo bốn đỉnh bậc lẻ.

### Bài 2. Độ dài tuyến

Một đồ thị có 8 đỉnh và 13 cạnh. Đường Hamilton, chu trình Hamilton và vết đi Euler nếu tồn tại lần lượt dài bao nhiêu?

**Lời giải:** lần lượt là 7, 8 và 13 cạnh. Các số lượng này chỉ là điều kiện về độ dài của nghiệm, chưa chứng minh nghiệm tồn tại.

### Bài 3. Ba lá

Một đồ thị liên thông có ba đỉnh bậc 1. Nó có thể có đường Hamilton không?

**Lời giải:** không. Mỗi đỉnh bậc 1 phải là một đầu của đường Hamilton, nhưng đường chỉ có hai đầu.

### Bài 4. Hai phía không cân bằng

K3,5 có đường Hamilton hoặc chu trình Hamilton không?

**Lời giải:** không có cả hai. Độ chênh kích thước hai phía bằng 2, lớn hơn 1 nên không thể có đường Hamilton; hai phía cũng không bằng nhau nên không thể có chu trình Hamilton.

### Bài 5. Dùng Dirac

G có 10 đỉnh và mọi đỉnh có bậc ít nhất 5. Có thể kết luận gì?

**Lời giải:** theo Dirac, G có chu trình Hamilton vì bậc tối thiểu ít nhất n/2. Từ đó G cũng có đường Hamilton bằng cách bỏ một cạnh của chu trình.

### Bài 6. Phản bác chiều đảo Dirac

Một chu trình C8 có bậc tối thiểu 2, nhỏ hơn 8/2. Có chu trình Hamilton không?

**Lời giải:** có, chính vòng tám đỉnh của nó là chu trình Hamilton. Điều kiện Dirac không cần thiết.

### Bài 7. Tách nhiều phần sau khi bỏ một đỉnh

Nếu bỏ một đỉnh v làm đồ thị còn bốn thành phần, có thể có đường Hamilton không?

**Lời giải:** không. Lấy S={v}, điều kiện cần cho đường Hamilton đòi:

\[
c(G-S)\le|S|+1=2,
\]

nhưng thực tế có bốn thành phần.

## 16. Các ý cần ghi nhớ

- Đường Hamilton thăm mọi đỉnh đúng một lần và có n−1 cạnh; chu trình Hamilton còn khép vòng và có n cạnh.
- Euler dùng mọi cạnh đúng một lần, có thể gặp lại đỉnh nhiều lần.
- Không có quan hệ kéo theo tổng quát giữa sự tồn tại Hamilton và Euler.
- Liên thông, giới hạn bậc, số lá và số thành phần sau khi xóa đỉnh cho các điều kiện cần hữu ích.
- Với đồ thị hai phía, đường Hamilton yêu cầu hai phía chênh không quá một; chu trình Hamilton yêu cầu bằng nhau.
- Dirac cho một điều kiện đủ rõ ràng: n≥3 và mọi bậc ít nhất n/2.
- Quay lui và quy hoạch động theo tập đỉnh cung cấp cách tìm nghiệm chính xác, với quy mô tìm kiếm lớn trên đồ thị tổng quát.
- Mô hình hóa phải xác định đang bao phủ đỉnh hay cạnh và đang hỏi tồn tại hay tối ưu chi phí.