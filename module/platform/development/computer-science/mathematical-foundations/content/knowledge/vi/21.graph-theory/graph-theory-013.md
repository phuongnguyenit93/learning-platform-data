# Tô màu đỉnh, tô màu cạnh và các bài toán xung đột

Nếu hai công việc không thể thực hiện cùng lúc, ta có thể nối chúng bằng một cạnh và yêu cầu chúng nhận hai màu khác nhau. Khi đó, mỗi màu biểu diễn một khung giờ hoặc một tài nguyên dùng chung cho các công việc không xung đột.

Một mô hình khác xuất hiện khi mỗi công việc sử dụng đồng thời hai đầu mối, chẳng hạn một cuộc gặp giữa hai người. Lúc này công việc phù hợp với **cạnh** hơn là đỉnh, và các cạnh có chung đầu mút phải khác màu.

Trong chương **Lý thuyết đồ thị**, bài này phân biệt tô màu đỉnh với tô màu cạnh, xây dựng các cận cơ bản và giải thích khi nào một bài toán xung đột thực sự được mô hình hóa bằng tô màu.

## 1. Quy ước

Xét đồ thị hữu hạn, đơn, vô hướng:

\[
G=(V,E).
\]

Không có khuyên và không có cạnh song song. Đặt:

\[
n=|V|,
\qquad m=|E|,
\qquad \Delta=\max_{v\in V}\deg(v)
\]

khi có ít nhất một đỉnh.

“Màu” chỉ là nhãn phân nhóm, không cần là một màu thị giác. Có thể dùng các số \(1,2,\ldots,k\), tên khung giờ hoặc mã tài nguyên.

Hai màu khác tên được coi là khác nhau trong phép gán cụ thể, nhưng khi tối ưu ta chủ yếu quan tâm số màu đã dùng.

## 2. Tô màu đỉnh đúng

### 2.1. Định nghĩa

Một phép tô màu đỉnh đúng bằng k màu là một hàm:

\[
c:V\to\{1,2,\ldots,k\}
\]

thỏa mãn:

\[
\boxed{\{u,v\}\in E\Longrightarrow c(u)\ne c(v).}
\]

Chỉ các đỉnh kề nhau bị buộc khác màu. Hai đỉnh không kề có thể nhận cùng màu hoặc khác màu.

Một đồ thị gọi là k-tô được nếu tồn tại phép tô màu đúng dùng không quá k màu. “Được phép dùng k màu” không bắt buộc mọi màu đều xuất hiện.

### 2.2. Số sắc

Số màu đỉnh nhỏ nhất cần dùng là **số sắc**, ký hiệu:

\[
\boxed{\chi(G).}
\]

Nếu G có ít nhất một đỉnh và không có cạnh, \(\chi(G)=1\). Mọi đỉnh có thể cùng màu.

Với đồ thị không có đỉnh, quy ước \(\chi(G)=0\).

### 2.3. Lớp màu là tập độc lập

Các đỉnh cùng màu không được kề nhau, nên mỗi lớp màu là một tập độc lập.

Vì vậy, tô màu đỉnh tương đương với chia tập đỉnh thành các tập độc lập không rỗng ứng với những màu thực sự được dùng.

Nếu một tập gồm k đỉnh tạo thành clique, mọi cặp đỉnh trong đó đều kề, nên cần k màu khác nhau.

## 3. Các ví dụ tô màu đỉnh

### 3.1. Đường và chu trình

Một đường có thể tô luân phiên hai màu. Nếu có ít nhất một cạnh, nó cần đúng hai màu.

Với chu trình:

\[
\chi(C_n)=
\begin{cases}
2,&n\text{ chẵn},\\
3,&n\text{ lẻ},
\end{cases}
\qquad n\ge3.
\]

Chu trình chẵn khép lại đúng hai màu luân phiên. Với chu trình lẻ, nếu dùng hai màu luân phiên thì đỉnh cuối kề đỉnh đầu nhưng nhận cùng màu, nên hai màu không đủ. Ba màu có thể thực hiện bằng cách tô hai màu dọc các đỉnh đầu và dùng màu thứ ba khi khép vòng.

### 3.2. Đồ thị đầy đủ

Trong \(K_n\), mọi cặp đỉnh đều kề nhau, nên:

\[
\boxed{\chi(K_n)=n.}
\]

### 3.3. Đồ thị hai phía

Đồ thị hai phía có tập đỉnh chia thành hai tập độc lập. Tô mỗi phía một màu tạo phép tô đúng.

Do đó:

\[
\boxed{G\text{ hai phía}\Longleftrightarrow G\text{ tô được bằng không quá hai màu}.}
\]

Nếu có ít nhất một cạnh thì cần đúng hai màu. Nếu không có cạnh và có đỉnh, một màu đã đủ.

Một đồ thị là hai phía khi và chỉ khi nó không chứa chu trình lẻ. Đặc biệt, \(K_{p,q}\) với \(p,q\ge1\) có số sắc bằng 2, dù các bậc đỉnh có thể rất lớn.

## 4. Cận dưới và cận trên của số sắc

### 4.1. Cận dưới từ clique

Gọi \(\omega(G)\) là số đỉnh của một clique lớn nhất. Khi G có đỉnh:

\[
\boxed{\omega(G)\le\chi(G).}
\]

Mọi đỉnh trong một clique phải khác màu.

Không được luôn thay bất đẳng thức bằng dấu bằng. Chu trình \(C_5\) có clique lớn nhất gồm hai đỉnh nhưng cần ba màu:

\[
\omega(C_5)=2,
\qquad\chi(C_5)=3.
\]

### 4.2. Cận trên hiển nhiên

Cho mỗi đỉnh một màu riêng luôn đúng, nên:

\[
\chi(G)\le n.
\]

Tuy nhiên, có một cận hữu ích hơn theo bậc lớn nhất:

\[
\boxed{\chi(G)\le\Delta+1.}
\]

### 4.3. Chứng minh bằng tô màu tham lam

Chọn một thứ tự các đỉnh và xử lý lần lượt. Khi đến đỉnh v, tránh những màu đã xuất hiện ở các hàng xóm được tô trước đó, rồi chọn một màu còn lại.

Vì v có nhiều nhất \(\Delta\) hàng xóm, có nhiều nhất \(\Delta\) màu bị cấm. Trong một bảng \(\Delta+1\) màu, luôn có ít nhất một màu còn dùng được.

Kết quả là một phép tô đúng vì khi một cạnh có cả hai đầu đã tô, đầu được tô sau đã tránh màu của đầu trước.

Chứng minh bảo đảm một cận trên, không bảo đảm thuật toán tham lam luôn tìm số màu nhỏ nhất.

## 5. Thứ tự tham lam có thể làm thay đổi số màu

Xét đường:

\[
A-B-C-D.
\]

Đồ thị này có \(\chi=2\). Nếu tham lam luôn chọn màu có số nhỏ nhất và duyệt theo thứ tự A, D, B, C:

| Bước | Đỉnh | Màu bị cấm lúc đó | Màu được chọn |
|---:|---|---|---:|
| 1 | A | Không có | 1 |
| 2 | D | Không có | 1 |
| 3 | B | Màu 1 của A | 2 |
| 4 | C | Màu 2 của B và màu 1 của D | 3 |

Tham lam dùng ba màu dù hai màu đủ: có thể tô A, C màu 1 và B, D màu 2.

Vì vậy:

- Một phép tô đúng bằng k màu chứng minh \(\chi(G)\le k\).
- Nó chưa chứng minh \(\chi(G)=k\).
- Để kết luận tối ưu, cần thêm một cận dưới đạt k hoặc một chứng minh không thể dùng ít màu hơn.

## 6. Java: tô màu đỉnh tham lam

Đoạn mã sau dùng danh sách kề và một thứ tự xử lý được cung cấp. Đầu vào được giả định là đồ thị đơn vô hướng hợp lệ; `order` là một hoán vị của các chỉ số đỉnh từ 0 đến n−1.

```java
import java.util.Arrays;

public final class GreedyColoring {
    public static int[] color(int[][] neighbors, int[] order) {
        int n = neighbors.length;
        int[] color = new int[n];
        Arrays.fill(color, -1);

        int[] forbiddenAt = new int[n];
        for (int step = 0; step < n; step++) {
            int vertex = order[step];
            int stamp = step + 1;

            for (int next : neighbors[vertex]) {
                if (color[next] != -1) {
                    forbiddenAt[color[next]] = stamp;
                }
            }

            int candidate = 0;
            while (candidate < n && forbiddenAt[candidate] == stamp) {
                candidate++;
            }
            color[vertex] = candidate;
        }
        return color;
    }
}
```

Mã dùng màu từ 0 thay vì từ 1. Đỉnh chưa tô được đánh dấu bằng −1.

Mảng `forbiddenAt` dùng dấu bước hiện tại để không phải xóa một mảng cấm màu sau mỗi đỉnh. Ở bước đang xét, chỉ những ô mang đúng `stamp` mới là màu bị cấm.

Với đầu vào hợp lệ, luôn có màu trong khoảng 0 đến n−1: trước một đỉnh, có nhiều nhất n−1 hàng xóm đã tô. Vì vậy `candidate` không thể đạt n.

Thuật toán duyệt các mục kề và tìm màu nhỏ nhất không bị cấm. Số màu thử ở mỗi đỉnh không vượt quá số hàng xóm cộng một. Với danh sách kề, tổng thời gian là \(O(n+m)\), bộ nhớ phụ \(O(n)\), chưa tính chi phí tạo thứ tự đầu vào.

Đây là thuật toán tạo một phép tô đúng. Tên hàm và kết quả không có nghĩa nó tính chính xác số sắc tối thiểu.

## 7. Tô màu cạnh đúng

### 7.1. Định nghĩa

Một phép tô màu cạnh đúng bằng k màu là hàm:

\[
\varphi:E\to\{1,2,\ldots,k\}
\]

sao cho mọi hai cạnh khác nhau có chung đầu mút phải khác màu.

Số màu cạnh nhỏ nhất cần dùng là **chỉ số sắc**, ký hiệu:

\[
\boxed{\chi'(G).}
\]

Nếu không có cạnh thì \(\chi'(G)=0\), dù đồ thị có thể có nhiều đỉnh.

### 7.2. Lớp màu cạnh là một bộ ghép

Các cạnh cùng màu không được chung đầu mút. Vì vậy mỗi lớp màu là một bộ ghép, tức một matching.

Một phép tô màu cạnh là cách chia các cạnh thành những bộ ghép. Khác với tô màu đỉnh, các phần được chia ở đây là **cạnh**, không phải đỉnh.

### 7.3. Cận dưới từ bậc lớn nhất

Tại một đỉnh có bậc \(\Delta\), toàn bộ \(\Delta\) cạnh kề phải nhận màu khác nhau. Do đó:

\[
\boxed{\chi'(G)\ge\Delta.}
\]

Một đồ thị sao có một tâm và d lá cần d màu cạnh, vì mọi cạnh đều gặp nhau tại tâm. Nhưng nó chỉ cần hai màu đỉnh khi \(d\ge1\).

Đây là ví dụ rõ ràng cho thấy \(\chi\) và \(\chi'\) đo hai đại lượng khác nhau.

## 8. Một số kết quả cơ bản về màu cạnh

### 8.1. Chu trình

Tô màu cạnh của một chu trình cũng dẫn đến quy tắc luân phiên:

\[
\chi'(C_n)=
\begin{cases}
2,&n\text{ chẵn},\\
3,&n\text{ lẻ}.
\end{cases}
\]

Chu trình lẻ có \(\Delta=2\) nhưng cần 3 màu cạnh. Vì vậy cận dưới \(\Delta\) không phải luôn đạt được.

### 8.2. Định lý Vizing

Với đồ thị đơn vô hướng:

\[
\boxed{\Delta\le\chi'(G)\le\Delta+1.}
\]

Nói cách khác, chỉ số sắc nằm ở một trong hai giá trị \(\Delta\) hoặc \(\Delta+1\). Đây là một định lý về sự tồn tại; một thuật toán tham lam cạnh tùy ý không tự động đạt cận trên này.

Bài này dùng kết quả để định hướng và so sánh các họ đồ thị; chứng minh đầy đủ cần kỹ thuật đổi màu tinh vi hơn chứng minh tham lam \(\Delta+1\) cho màu đỉnh.

Giả thiết **đơn** là quan trọng. Nếu mô hình cho phép nhiều cạnh song song giữa cùng hai đỉnh, không được áp dụng nguyên trạng cận \(\Delta+1\) này.

### 8.3. Đồ thị hai phía

Một kết quả mạnh hơn cho đồ thị hai phía là:

\[
\boxed{\chi'(G)=\Delta.}
\]

Đây là định lý tô màu cạnh của Kőnig. Với \(K_{p,q}\), nó cho:

\[
\chi'(K_{p,q})=\max(p,q).
\]

Trong khi đó, nếu \(p,q\ge1\):

\[
\chi(K_{p,q})=2.
\]

Đồ thị hai phía có thể rất dễ tô hai màu đỉnh nhưng vẫn cần nhiều màu cạnh do có đỉnh bậc lớn.

### 8.4. Đồ thị đầy đủ

Với \(n\ge2\):

\[
\chi'(K_n)=
\begin{cases}
n-1,&n\text{ chẵn},\\
n,&n\text{ lẻ}.
\end{cases}
\]

Với n lẻ, mỗi bộ ghép có nhiều nhất \((n-1)/2\) cạnh. Để chứa toàn bộ \(n(n-1)/2\) cạnh của \(K_n\), cần ít nhất n màu. Cận trên Vizing cho không quá n, nên đạt đúng n.

Với n chẵn, có thể chia các cạnh thành n−1 bộ ghép hoàn hảo, tương ứng với một lịch đấu vòng tròn mà mỗi đội thi đấu đúng một trận trong mỗi vòng.

Ví dụ, \(K_4\) cần ba màu cạnh:

| Màu hoặc vòng | Các cạnh cùng màu |
|---|---|
| 1 | AB, CD |
| 2 | AC, BD |
| 3 | AD, BC |

Mỗi màu chứa hai cạnh không chung đỉnh. Riêng \(K_1\) không có cạnh, nên chỉ số sắc bằng 0.

## 9. Biến tô màu cạnh thành tô màu đỉnh

### 9.1. Đồ thị đường

Đồ thị đường của G, ký hiệu \(L(G)\), được định nghĩa:

- Mỗi cạnh của G trở thành một đỉnh của \(L(G)\).
- Hai đỉnh của \(L(G)\) kề nhau nếu hai cạnh tương ứng trong G chung đầu mút.

Một phép tô màu cạnh của G chính là một phép tô màu đỉnh của \(L(G)\). Do đó:

\[
\boxed{\chi'(G)=\chi(L(G)).}
\]

Ví dụ, ba cạnh của đồ thị sao \(K_{1,3}\) đều gặp nhau tại tâm. Trong đồ thị đường, chúng trở thành ba đỉnh đôi một kề nhau, tức \(K_3\), cần ba màu.

### 9.2. Một cận tham lam cho màu cạnh

Với cạnh uv của đồ thị đơn, số cạnh khác chung đầu với nó là:

\[
\deg(u)+\deg(v)-2.
\]

Không có cạnh khác được tính hai lần ở cả hai đầu vì đồ thị không có cạnh song song.

Do đó, khi \(\Delta\ge1\), bậc lớn nhất của \(L(G)\) không vượt quá \(2\Delta-2\). Tô màu đỉnh tham lam trên \(L(G)\) cho cận:

\[
\chi'(G)\le2\Delta-1.
\]

Cận này yếu hơn Vizing nhưng có một lập luận tham lam trực tiếp. Nó cũng giải thích vì sao tham lam cạnh đơn giản có thể dùng nhiều màu hơn mức tối ưu \(\Delta\) hoặc \(\Delta+1\).

## 10. Mô hình xung đột bằng tô màu đỉnh

### 10.1. Xếp lịch thi

Tạo một đỉnh cho mỗi môn thi. Nối hai môn nếu có sinh viên phải thi cả hai. Mỗi màu là một ca thi.

Một phép tô màu đúng bảo đảm không sinh viên nào phải thi hai môn trong cùng ca. Số sắc là số ca nhỏ nhất trong mô hình xung đột này.

Tuy nhiên, các điều kiện như sức chứa phòng, ca được phép của giảng viên hoặc thời lượng môn thi khác nhau chưa được biểu diễn chỉ bằng các cạnh xung đột. Nếu bài toán có các điều kiện đó, cần thêm ràng buộc vào mô hình.

### 10.2. Các tác vụ dùng một tài nguyên độc quyền

Nếu mỗi tác vụ chiếm đúng một khung thời gian và từng cặp tác vụ có xung đột đã được xác định, một màu có thể là một khung chạy đồng thời.

Hai tác vụ chung màu phải không có cạnh xung đột. Nhiều tác vụ cùng màu tạo một tập độc lập.

Nếu một ràng buộc chỉ xuất hiện khi ba tác vụ cùng chạy, trong khi mọi cặp vẫn hợp lệ, đồ thị xung đột từng cặp không mô tả đầy đủ điều kiện đó. Không phải mọi hạn chế tài nguyên đều rút gọn được thành cạnh giữa hai đỉnh.

## 11. Mô hình xung đột bằng tô màu cạnh

### 11.1. Xếp cuộc gặp giữa các cặp người

Mỗi người là một đỉnh. Mỗi cuộc gặp giữa hai người là một cạnh. Giả sử các cuộc gặp cùng thời lượng, bắt đầu theo những khung đồng bộ, và mỗi người chỉ tham gia một cuộc gặp trong mỗi khung.

Hai cạnh chung đỉnh không thể cùng khung. Vì vậy, mỗi màu cạnh là một khung thời gian, còn số khung nhỏ nhất là \(\chi'(G)\).

Một khung chứa một bộ ghép: các cuộc gặp trong đó không dùng chung người.

### 11.2. Phân biệt với tô màu đỉnh của cùng đồ thị

Tô màu đỉnh trong mô hình trên chia **người** thành các nhóm sao cho hai người có cuộc gặp không cùng nhóm. Nó không trực tiếp xếp thời gian cho các cuộc gặp.

Muốn dùng một thuật toán tô màu đỉnh để xếp cuộc gặp, có thể chuyển sang đồ thị đường, nơi mỗi cuộc gặp trở thành một đỉnh.

Mô hình quyết định đối tượng được tô màu. Không thể chọn đỉnh hay cạnh chỉ theo thuật toán đang có sẵn.

## 12. Kiểm tra tính hợp lệ và kiểm tra tối ưu

Hai nhiệm vụ này khác nhau:

- **Kiểm tra hợp lệ:** phép gán có vi phạm cạnh xung đột nào không?
- **Kiểm tra tối ưu:** có tồn tại phép gán đúng dùng ít màu hơn không?

Với màu đỉnh, kiểm tra mọi cạnh uv thỏa \(c(u)\ne c(v)\) là đủ để xác minh một phép tô đúng. Dùng danh sách cạnh, có thể kiểm tra trong \(O(n+m)\) thời gian nếu tính cả việc xác nhận các nhãn màu của đỉnh.

Với màu cạnh, tại mỗi đỉnh cần bảo đảm các cạnh kề nhận những màu đôi một khác nhau.

Một phép tô đúng chỉ cho cận trên. Ví dụ, nếu tìm được phép tô 4 màu và có một clique 4 đỉnh, ta có:

\[
4\le\chi(G)\le4,
\]

nên đã chứng minh tối ưu.

Nếu không có cận dưới đạt 4, không thể chỉ dựa vào kết quả thuật toán để khẳng định không tồn tại phép tô 3 màu.

## 13. Tóm tắt hai mô hình

| Nội dung | Tô màu đỉnh | Tô màu cạnh |
|---|---|---|
| Đối tượng nhận màu | Đỉnh | Cạnh |
| Hai đối tượng buộc khác màu | Hai đỉnh kề nhau | Hai cạnh chung đầu mút |
| Một lớp màu | Tập độc lập | Bộ ghép |
| Đại lượng tối ưu | \(\chi(G)\) | \(\chi'(G)\) |
| Cận cơ bản | \(\omega(G)\le\chi(G)\le\Delta+1\) | \(\Delta\le\chi'(G)\le\Delta+1\) cho đồ thị đơn |
| Ví dụ lịch | Công việc là đỉnh | Cuộc gặp giữa hai đầu mối là cạnh |

Các cận dùng \(\Delta\) giả định đồ thị có ít nhất một đỉnh. Trường hợp không có đỉnh hoặc không có cạnh được xử lý theo các quy ước đã nêu.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Không kề thì bắt buộc cùng màu | Không kề chỉ có nghĩa được phép cùng màu |
| Dùng k màu nghĩa là mọi màu đều phải xuất hiện | Phép tô bằng k màu thường cho phép dùng ít hơn k |
| Tham lam dùng k màu thì số sắc bằng k | Kết quả chỉ chứng minh cận trên |
| Bậc lớn nhất là cận dưới của số màu đỉnh | Cận \(\Delta\) là cho màu cạnh; một sao có bậc lớn nhưng chỉ cần hai màu đỉnh |
| Đồ thị hai phía chỉ cần hai màu cạnh | Hai màu là cho đỉnh; màu cạnh cần \(\Delta\) |
| Tô màu cạnh là tô khác màu hai đầu của mỗi cạnh | Đó là tô màu đỉnh; tô màu cạnh gán màu cho chính các cạnh |
| Dùng mọi ràng buộc lịch như một cạnh xung đột | Phải kiểm tra ràng buộc có thực sự theo từng cặp và chỉ yêu cầu khác khung không |
| Áp dụng Vizing cho mọi đa đồ thị | Cận \(\Delta+1\) trong bài yêu cầu đồ thị đơn |

## 15. Bài tập tự luyện có lời giải

### Bài 1. Màu đỉnh của đồ thị sao

Đồ thị \(K_{1,5}\) cần bao nhiêu màu đỉnh và bao nhiêu màu cạnh?

**Lời giải:** màu đỉnh cần 2: tâm một màu, các lá màu còn lại. Màu cạnh cần 5 vì năm cạnh đều chung tâm; tô mỗi cạnh một màu đạt được cận đó.

### Bài 2. Chu trình lẻ

Tính \(\chi(C_5)\) và \(\chi'(C_5)\).

**Lời giải:** cả hai bằng 3. Hai màu luân phiên đều gặp xung đột khi khép vòng lẻ, còn ba màu là đủ.

### Bài 3. Đồ thị hai phía đầy đủ

Tính \(\chi(K_{3,4})\) và \(\chi'(K_{3,4})\).

**Lời giải:**

\[
\chi(K_{3,4})=2,
\qquad
\chi'(K_{3,4})=\Delta=4.
\]

Hai phía có thể dùng hai màu đỉnh, nhưng một đỉnh bên phía ba đỉnh kề bốn cạnh nên cần bốn màu cạnh.

### Bài 4. Phép tô đúng có tối ưu không?

Một thuật toán tìm được phép tô đỉnh 5 màu. Đồ thị có clique 4 đỉnh. Có thể kết luận số sắc bằng 5 không?

**Lời giải:** chưa. Ta chỉ biết:

\[
4\le\chi(G)\le5.
\]

Cần chứng minh không thể dùng 4 màu hoặc tìm được phép tô 4 màu để xác định chính xác.

### Bài 5. Xếp các trận đấu

Có 4 đội, mỗi cặp đội đấu đúng một trận. Trong một vòng, mỗi đội chỉ đá một trận. Cần ít nhất bao nhiêu vòng?

**Lời giải:** các đội là đỉnh của \(K_4\), trận đấu là cạnh. Mỗi đội có ba trận, nên ít nhất ba vòng. Ba bộ ghép AB/CD, AC/BD, AD/BC tạo lịch ba vòng, nên tối ưu là 3.

### Bài 6. Chọn đúng đồ thị xung đột

Ba cuộc gặp là AB, AC và BD. Nếu một người chỉ dự một cuộc gặp mỗi khung, cuộc gặp AB xung đột với những cuộc nào?

**Lời giải:** AB xung đột với AC vì chung A và với BD vì chung B. AC và BD không chung người nên có thể cùng khung. Đây là quan hệ kề trong đồ thị đường của mạng cuộc gặp.

## 16. Các ý cần ghi nhớ

- Tô màu đỉnh tách các đỉnh kề nhau; tô màu cạnh tách các cạnh chung đầu mút.
- Lớp màu đỉnh là tập độc lập; lớp màu cạnh là bộ ghép.
- \(\chi(G)\) và \(\chi'(G)\) là hai bài toán tối ưu khác nhau.
- Tham lam đỉnh bảo đảm không quá \(\Delta+1\) màu nhưng phụ thuộc thứ tự và có thể chưa tối ưu.
- Với đồ thị đơn, màu cạnh cần \(\Delta\) hoặc \(\Delta+1\) màu; với đồ thị hai phía, cần đúng \(\Delta\).
- Đồ thị đường biến một bài toán màu cạnh thành màu đỉnh.
- Mô hình xung đột phải xác định đúng đối tượng nhận màu, ý nghĩa của màu và những ràng buộc ngoài quan hệ xung đột từng cặp.