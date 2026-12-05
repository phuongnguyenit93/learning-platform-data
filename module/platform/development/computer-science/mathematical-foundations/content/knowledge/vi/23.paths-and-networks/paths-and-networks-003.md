# Đường đi Euler, chu trình Euler và điều kiện tồn tại

Trong một mạng gồm các đỉnh và cạnh, đôi khi mục tiêu không phải thăm mọi đỉnh mà là đi qua **mọi cạnh đúng một lần**. Một hành trình như vậy được gọi là đường đi Euler; nếu hành trình quay về đỉnh xuất phát, đó là chu trình Euler. Bài toán này xuất hiện khi cần kiểm tra mọi đoạn đường, mọi kết nối hoặc mọi liên kết mà không lặp lại cạnh.

Điều kiện tồn tại đường đi Euler có thể kiểm tra bằng số cạnh kề mỗi đỉnh và tính liên thông của đồ thị. Với đồ thị vô hướng, số đỉnh có bậc lẻ quyết định hành trình có thể mở hay phải khép kín. Với đồ thị có hướng, ta xét riêng bậc vào và bậc ra. Bài học thuộc module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi các cấu trúc rời rạc được dùng để mô hình hóa mạng và phân tích thuật toán.

## 1. Đường đi và chu trình Euler

Cho đồ thị `G=(V,E)`.

- **Đường đi Euler** (*Euler trail* hoặc *Euler path*) là một hành trình đi qua mỗi cạnh của đồ thị đúng một lần. Đỉnh có thể được thăm nhiều lần.
- **Chu trình Euler** (*Euler circuit* hoặc *Euler cycle*) là đường đi Euler bắt đầu và kết thúc tại cùng một đỉnh.
- **Đồ thị Euler** là đồ thị có chu trình Euler.
- **Đồ thị nửa Euler** thường được dùng để chỉ đồ thị có đường đi Euler nhưng không có chu trình Euler.

Nếu một đường đi Euler không khép kín, nó có hai đầu mút khác nhau. Trong đồ thị vô hướng, hai đầu mút này chính là hai đỉnh bậc lẻ.

Ví dụ, đồ thị đường thẳng `A—B—C` có đường đi Euler `A → B → C`: mỗi cạnh được đi đúng một lần. Nó không có chu trình Euler vì không thể quay lại `A` mà không đi lại một cạnh.

Một đồ thị có chu trình `A—B—C—A` có chu trình Euler `A → B → C → A`, sử dụng mỗi cạnh đúng một lần.

## 2. Euler khác Hamilton

Hai khái niệm thường bị nhầm lẫn:

| Khái niệm | Đối tượng phải đi qua đúng một lần | Có thể lặp lại |
|---|---|---|
| Euler | Mỗi cạnh | Đỉnh có thể lặp |
| Hamilton | Mỗi đỉnh | Không cần sử dụng mọi cạnh |

Đường đi Euler tập trung vào cạnh; đường đi Hamilton tập trung vào đỉnh. Điều kiện bậc chẵn/lẻ của định lý Euler không phải điều kiện tồn tại đường đi Hamilton.

Ví dụ, một ngôi sao có một đỉnh trung tâm nối với nhiều lá. Đồ thị có thể không có đường đi Hamilton nếu có quá hai lá, nhưng ta vẫn có thể kiểm tra đường đi Euler bằng bậc các đỉnh và liên thông.

## 3. Bậc của đỉnh trong đồ thị vô hướng

Bậc `deg(v)` của đỉnh `v` là số cạnh kề với `v`. Trong đồ thị đa cạnh, các cạnh song song được đếm riêng. Một khuyên (cạnh nối một đỉnh với chính nó) đóng góp 2 vào bậc của đỉnh đó vì nó có hai đầu mút tại cùng đỉnh.

Đỉnh có bậc chẵn nếu `deg(v)` chia hết cho 2; có bậc lẻ nếu `deg(v)` không chia hết cho 2.

Ví dụ:

```text
A --- B --- C
      |
      D
```

Ta có:

- `deg(A)=1`.
- `deg(B)=3`.
- `deg(C)=1`.
- `deg(D)=1`.

Đồ thị có bốn đỉnh bậc lẻ, nên không có đường đi Euler. Để có đường đi Euler trong đồ thị vô hướng, số đỉnh bậc lẻ chỉ có thể là 0 hoặc 2.

## 4. Định lý Euler cho đồ thị vô hướng

Giả sử đồ thị vô hướng hữu hạn có ít nhất một cạnh. Đặt `V⁺={v∈V:deg(v)>0}` là tập các đỉnh có bậc dương. Khi đó:

**Định lý:**

1. Đồ thị có **chu trình Euler** khi và chỉ khi đồ thị con trên `V⁺` liên thông và mọi đỉnh trong `V⁺` đều có bậc chẵn.
2. Đồ thị có **đường đi Euler** khi và chỉ khi đồ thị con trên `V⁺` liên thông và có đúng 0 hoặc 2 đỉnh bậc lẻ.

Nếu có đúng 2 đỉnh bậc lẻ, mọi đường đi Euler mở phải bắt đầu ở một trong hai đỉnh đó và kết thúc ở đỉnh còn lại. Nếu không có đỉnh bậc lẻ, đường đi Euler có thể khép kín và là chu trình Euler.

Điều kiện liên thông chỉ yêu cầu các đỉnh có cạnh tham gia nằm trong cùng một thành phần. Các đỉnh cô lập không ảnh hưởng đến việc đi qua mọi cạnh, nên không cần loại đồ thị chỉ vì có một đỉnh cô lập.

## 5. Vì sao số đỉnh bậc lẻ phải là 0 hoặc 2?

Ta chứng minh điều kiện về bậc là cần thiết.

Khi đi qua một đỉnh ở giữa hành trình Euler, mỗi lần đi vào bằng một cạnh thì phải đi ra bằng một cạnh khác. Các cạnh được ghép thành từng cặp vào/ra, nên số cạnh kề được sử dụng tại đỉnh đó là chẵn.

- Với chu trình Euler, mọi đỉnh xuất hiện trong hành trình đều có số lần vào bằng số lần ra. Vì hành trình khép kín, mọi đỉnh có bậc dương phải có bậc chẵn.
- Với đường đi Euler mở, đỉnh bắt đầu có một lần đi ra không được ghép với lần đi vào trước đó; đỉnh kết thúc có một lần đi vào không được ghép với lần đi ra sau đó. Hai đỉnh đầu mút có bậc lẻ, còn các đỉnh khác có bậc chẵn.

Do đó số đỉnh bậc lẻ là 0 trong trường hợp chu trình và đúng 2 trong trường hợp đường đi mở.

Một cách kiểm tra bổ sung là định lý bắt tay:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Vế phải là số chẵn, nên tổng số đỉnh bậc lẻ luôn là số chẵn. Định lý bắt tay cho biết số đỉnh bậc lẻ không thể là 1, 3, 5,...; định lý Euler thu hẹp số lượng phù hợp với đường đi Euler xuống 0 hoặc 2, đồng thời cần điều kiện liên thông.

## 6. Vì sao điều kiện liên thông là cần thiết?

Một hành trình liên tục chỉ có thể chuyển từ một cạnh sang cạnh khác tại đỉnh chung. Nếu các cạnh nằm trong hai thành phần liên thông khác nhau, không có cách đi từ thành phần này sang thành phần kia.

Do đường đi Euler phải sử dụng tất cả các cạnh, tất cả đỉnh có bậc dương phải nằm trong cùng một thành phần liên thông. Các đỉnh cô lập có bậc 0 không chứa cạnh cần đi qua và có thể được bỏ qua khi kiểm tra.

Ví dụ, hai tam giác rời nhau đều có mọi đỉnh bậc 2, nhưng toàn đồ thị không có đường đi Euler vì không thể chuyển từ tam giác thứ nhất sang tam giác thứ hai. Điều kiện “mọi bậc chẵn” riêng lẻ chưa đủ; điều kiện liên thông cũng bắt buộc.

## 7. Tại sao các điều kiện cũng đủ?

Ta phác thảo lập luận đủ cho chu trình Euler trong đồ thị vô hướng liên thông có mọi đỉnh bậc chẵn.

1. Bắt đầu ở một đỉnh có bậc dương và đi theo các cạnh chưa dùng.
2. Vì mọi đỉnh có bậc chẵn, khi đến một đỉnh khác điểm xuất phát, số cạnh đã dùng để đi vào không thể làm hết các cạnh tại đó mà không còn cạnh để đi ra. Do đó hành trình chỉ có thể dừng tại điểm xuất phát, tạo thành một chu trình.
3. Nếu chu trình hiện tại chưa dùng hết mọi cạnh, tính liên thông bảo đảm tồn tại một đỉnh trên chu trình có cạnh chưa dùng dẫn tới phần cạnh còn lại.
4. Bắt đầu một chu trình mới từ đỉnh đó bằng các cạnh chưa dùng. Lập luận bậc chẵn vẫn áp dụng, nên chu trình mới khép kín.
5. Ghép chu trình mới vào chu trình cũ tại đỉnh chung. Lặp lại cho đến khi không còn cạnh chưa dùng.

Kết quả là một chu trình duy nhất sử dụng mỗi cạnh đúng một lần. Đây là ý tưởng của thuật toán Hierholzer.

Với đúng hai đỉnh bậc lẻ `s,t`, thêm một cạnh giả nối `s` và `t`. Khi đó mọi đỉnh có bậc chẵn và đồ thị vẫn liên thông trên các đỉnh có bậc dương, nên đồ thị mới có chu trình Euler. Xóa cạnh giả khỏi chu trình, ta nhận được một đường đi Euler mở trong đồ thị ban đầu, với hai đầu mút `s,t`.

## 8. Ví dụ kiểm tra điều kiện Euler

Xét đồ thị có các cạnh:

\[
E=\{AB,BC,CD,DA,AC\}.
\]

Các bậc:

| Đỉnh | Các cạnh kề | Bậc |
|---|---|---:|
| A | AB, DA, AC | 3 |
| B | AB, BC | 2 |
| C | BC, CD, AC | 3 |
| D | CD, DA | 2 |

Đồ thị liên thông và có đúng hai đỉnh bậc lẻ là `A` và `C`. Vì vậy tồn tại đường đi Euler mở, bắt đầu tại `A` và kết thúc tại `C` hoặc ngược lại.

Một đường đi cụ thể là:

\[
A\to B\to C\to D\to A\to C.
\]

Đường đi dùng lần lượt `AB,BC,CD,DA,AC`, mỗi cạnh đúng một lần.

Nếu thêm cạnh `BD`, bậc của `B` và `D` tăng lên 3, còn `A,C` vẫn bậc 3. Khi đó có bốn đỉnh bậc lẻ và không tồn tại đường đi Euler.

## 9. Đồ thị có hướng: bậc vào và bậc ra

Trong đồ thị có hướng, mỗi cạnh là một cung `u→v`.

- **Bậc ra** `outdeg(v)` là số cung đi ra từ `v`.
- **Bậc vào** `indeg(v)` là số cung đi vào `v`.

Một khuyên `v→v` đóng góp 1 vào bậc vào và 1 vào bậc ra của `v`.

Khi đi qua một đỉnh ở giữa một hành trình có hướng, mỗi cung đi vào được ghép với một cung đi ra. Vì thế các đỉnh ở giữa phải cân bằng bậc vào và bậc ra.

## 10. Điều kiện Euler cho đồ thị có hướng

Xét đồ thị có hướng hữu hạn với ít nhất một cung. Bỏ qua các đỉnh có cả bậc vào và bậc ra bằng 0.

### Chu trình Euler có hướng

Đồ thị có chu trình Euler khi và chỉ khi:

1. Mọi đỉnh có bậc dương thỏa `indeg(v)=outdeg(v)`.
2. Tất cả đỉnh có bậc dương thuộc cùng một thành phần liên thông mạnh (SCC).

Điều kiện SCC bảo đảm có thể di chuyển theo hướng giữa các phần của đồ thị. Cân bằng bậc bảo đảm mỗi lần vào một đỉnh đều có cung chưa dùng để đi ra cho đến khi hoàn tất chu trình.

Một cách phát biểu tương đương thường dùng là: mọi đỉnh có bậc dương nằm trong cùng một thành phần liên thông yếu và mọi đỉnh cân bằng bậc vào/ra. Với điều kiện cân bằng bậc, liên thông yếu trên các đỉnh có cung kéo theo chúng nằm trong cùng một SCC.

### Đường đi Euler mở có hướng

Đồ thị có đường đi Euler mở từ `s` đến `t` (`s≠t`) khi và chỉ khi:

- `outdeg(s)=indeg(s)+1`.
- `indeg(t)=outdeg(t)+1`.
- Mọi đỉnh `v` khác `s,t` có `indeg(v)=outdeg(v)`.
- Tất cả đỉnh có bậc dương thuộc cùng một thành phần liên thông yếu.

Đỉnh bắt đầu có đúng một cung ra nhiều hơn cung vào; đỉnh kết thúc có đúng một cung vào nhiều hơn cung ra. Những đỉnh ở giữa cân bằng.

Có thể hiểu điều kiện đủ bằng cách thêm một cung giả `t→s`. Khi đó mọi đỉnh cân bằng và đồ thị liên thông yếu trên các đỉnh hoạt động; ta tìm chu trình Euler rồi bỏ cung giả để thu được đường đi Euler từ `s` đến `t`.

## 11. Ví dụ đồ thị có hướng

Xét các cung:

\[
A\to B,\quad B\to C,\quad C\to A,\quad A\to D,\quad D\to A.
\]

Mỗi đỉnh có bậc vào bằng bậc ra:

| Đỉnh | Bậc vào | Bậc ra |
|---|---:|---:|
| A | 2 | 2 |
| B | 1 | 1 |
| C | 1 | 1 |
| D | 1 | 1 |

Các đỉnh đều thuộc cùng một SCC. Vì vậy đồ thị có chu trình Euler, chẳng hạn:

\[
A\to B\to C\to A\to D\to A.
\]

Mỗi cung được dùng đúng một lần và hành trình quay về `A`.

Nếu bỏ cung `D→A`, đỉnh `A` có bậc ra nhiều hơn bậc vào 1, còn `D` có bậc vào nhiều hơn bậc ra 1. Các đỉnh khác vẫn cân bằng. Đồ thị có đường đi Euler mở bắt đầu ở `A` và kết thúc ở `D`:

\[
A\to B\to C\to A\to D.
\]

## 12. Thuật toán Hierholzer

Định lý Euler cho biết khi nào đường đi tồn tại. Thuật toán **Hierholzer** xây dựng trực tiếp đường đi hoặc chu trình bằng cách lần lượt ghép các chu trình con.

Ý tưởng:

1. Chọn đỉnh bắt đầu phù hợp với điều kiện bậc.
2. Đi theo các cạnh/cung chưa dùng cho đến khi không còn lựa chọn.
3. Nếu một đỉnh trên hành trình hiện tại còn cạnh chưa dùng, bắt đầu một vòng đi mới từ đỉnh đó.
4. Ghép vòng mới vào hành trình cũ.
5. Lặp lại cho đến khi mọi cạnh đã được sử dụng.

Một cài đặt lặp dùng ngăn xếp:

```text
hierholzer(start):
    stack = [start]
    route = []

    while stack is not empty:
        v = stack.top()

        if v has an unused incident edge (undirected)
           or an unused outgoing arc (directed):
            choose one unused edge/arc e from v
            mark e as used
            w = the other endpoint (undirected)
                or destination (directed)
            stack.push(w)
        else:
            route.append(stack.pop())

    reverse(route)
    return route
```

Để áp dụng cho đường đi Euler mở, chọn đúng đỉnh bắt đầu từ điều kiện bậc. Có thể triển khai trực tiếp bằng ngăn xếp như trên; cách tương đương là thêm cạnh/cung giả từ đỉnh kết thúc về đỉnh bắt đầu, tìm chu trình Euler rồi cắt chu trình tại cạnh/cung giả.

### Chi tiết cài đặt đồ thị vô hướng

Trong danh sách kề, mỗi cạnh vô hướng thường xuất hiện ở hai danh sách kề. Cần gán một `edgeId` duy nhất cho mỗi cạnh và đánh dấu `used[edgeId]` để không đi qua cạnh đó hai lần. Với đa đồ thị, hai cạnh song song phải có hai ID khác nhau. Với khuyên, cần biểu diễn hai đầu mút của cùng một cạnh theo cách phù hợp để bậc được tính là 2 nhưng cạnh chỉ được dùng một lần.

Trong đồ thị có hướng, mỗi cung được lưu một lần ở danh sách kề của đỉnh nguồn; khi lấy cung, chuyển đến đỉnh đích.

## 13. Độ phức tạp của Hierholzer

Với danh sách kề và cách đánh dấu cạnh đã dùng:

- Mỗi cạnh hoặc cung được lấy ra và sử dụng đúng một lần.
- Mỗi đỉnh được đưa vào và lấy khỏi ngăn xếp số lần tỷ lệ với số cạnh kề cộng số lần xuất hiện trong tuyến kết quả.
- Mỗi mục danh sách kề được xét số lần hằng nếu dùng con trỏ vị trí hoặc loại bỏ mục đã xử lý.

Do đó thời gian chạy là:

\[
\boxed{O(V+E).}
\]

Ngăn xếp và tuyến kết quả cần `O(V+E)` bộ nhớ trong trường hợp lưu cả dãy đỉnh/cạnh. Nếu chỉ cần kiểm tra tồn tại, có thể kiểm tra bậc và liên thông mà không cần lưu toàn bộ tuyến.

## 14. Cách kiểm tra nhanh một đồ thị có đường đi Euler

Với đồ thị vô hướng có ít nhất một cạnh:

1. Tính bậc mọi đỉnh.
2. Bỏ qua đỉnh bậc 0 khi kiểm tra liên thông.
3. Chạy BFS/DFS từ một đỉnh có bậc dương để kiểm tra tất cả đỉnh bậc dương đều được thăm.
4. Đếm số đỉnh bậc lẻ.
5. Kết luận: 0 đỉnh lẻ thì có chu trình Euler; 2 đỉnh lẻ thì có đường đi Euler mở; trường hợp khác thì không có đường đi Euler.

Với đồ thị có hướng:

1. Tính `indeg(v)` và `outdeg(v)` cho mọi đỉnh.
2. Kiểm tra điều kiện cân bằng bậc cho chu trình hoặc điều kiện hai đầu mút cho đường đi mở.
3. Kiểm tra liên thông phù hợp: SCC cho chu trình; liên thông yếu trên các đỉnh có cung cho đường đi mở.
4. Nếu đủ điều kiện, chọn đỉnh bắt đầu theo bậc rồi chạy Hierholzer.

Không nên chỉ kiểm tra bậc mà bỏ qua liên thông. Một đồ thị có thể có tất cả bậc chẵn nhưng gồm nhiều thành phần chứa cạnh, nên vẫn không có một chu trình Euler duy nhất đi qua tất cả cạnh.

## 15. Bài toán bảy cây cầu Königsberg

Bài toán bảy cây cầu Königsberg là ví dụ lịch sử dẫn đến lý thuyết đồ thị. Mô hình hóa mỗi vùng đất thành một đỉnh và mỗi cây cầu thành một cạnh. Câu hỏi là có thể đi qua mỗi cây cầu đúng một lần hay không.

Trong mô hình đó có bốn đỉnh bậc lẻ. Theo định lý Euler, đồ thị vô hướng có đường đi Euler chỉ khi có 0 hoặc 2 đỉnh bậc lẻ. Vì vậy hành trình đi qua mỗi cầu đúng một lần là không thể.

Điểm quan trọng của mô hình hóa là hình dạng thực tế của bản đồ không ảnh hưởng đến kết luận; chỉ cấu trúc đỉnh, cạnh và bậc mới quyết định khả năng tồn tại đường đi Euler.

## 16. Ứng dụng trong khoa học máy tính và mạng

### Kiểm tra mọi liên kết

Trong mạng cáp hoặc hệ thống đường ống, nếu mỗi kết nối cần được kiểm tra đúng một lần, mô hình Euler cho biết có thể thiết kế một tuyến kiểm tra liên tục hay không.

### Lập tuyến cho người đưa thư hoặc xe kiểm tra

Một nhân viên cần đi qua từng đoạn đường trong một khu vực. Nếu đồ thị đường phố có chu trình Euler, có thể xuất phát và quay về cùng nơi mà không cần lặp đoạn đường. Nếu có hai đỉnh bậc lẻ, có thể bắt đầu ở một đỉnh và kết thúc ở đỉnh còn lại.

Nếu có nhiều hơn hai đỉnh bậc lẻ, bài toán có thể cần lặp một số cạnh. Đây là động cơ của bài toán người đưa thư Trung Hoa (*Chinese Postman Problem*), tìm tuyến ngắn nhất đi qua mọi cạnh ít nhất một lần.

### Sinh chuỗi và kiểm thử

Một số bài toán xây dựng chuỗi hoặc kiểm thử liên kết có thể được biểu diễn bằng đồ thị mà cạnh đại diện cho chuyển tiếp cần thực hiện. Chu trình Euler giúp tạo một hành trình bao phủ mỗi chuyển tiếp đúng một lần, nếu đồ thị thỏa điều kiện tồn tại.

## 17. Những lỗi thường gặp

**Nhầm Euler với Hamilton.** Euler yêu cầu đi qua mọi cạnh đúng một lần; Hamilton yêu cầu thăm mọi đỉnh đúng một lần.

**Cho rằng mọi bậc chẵn là đủ.** Cần thêm điều kiện liên thông trên các đỉnh có bậc dương. Hai chu trình rời nhau đều có bậc chẵn nhưng không có một chu trình Euler chung.

**Đếm đỉnh cô lập như một thành phần làm hỏng điều kiện.** Đỉnh cô lập không chứa cạnh cần đi qua; khi kiểm tra Euler, bỏ qua chúng và xét liên thông của các đỉnh có bậc dương.

**Cho rằng đường đi Euler mở có một đỉnh bậc lẻ.** Theo định lý bắt tay, số đỉnh bậc lẻ luôn chẵn; đường đi Euler mở có đúng hai đỉnh bậc lẻ.

**Đếm khuyên sai bậc.** Trong đồ thị vô hướng, khuyên đóng góp 2 vào bậc; trong đồ thị có hướng, nó đóng góp 1 vào bậc vào và 1 vào bậc ra.

**Không phân biệt cạnh song song.** Trong đa đồ thị, hai cạnh cùng nối một cặp đỉnh vẫn là hai cạnh riêng và phải được sử dụng riêng đúng một lần.

**Dùng điều kiện vô hướng cho đồ thị có hướng.** Với đồ thị có hướng, phải xét cân bằng bậc vào/ra và liên thông theo hướng hoặc liên thông yếu phù hợp.

**Đánh dấu cạnh bằng cặp đỉnh trong đa đồ thị.** Nếu có nhiều cạnh song song, cặp `(u,v)` không định danh được một cạnh duy nhất. Nên dùng `edgeId`.

**Chỉ tìm một chu trình rồi dừng.** Một đồ thị có thể có nhiều chu trình con; Hierholzer phải ghép chúng cho đến khi tất cả cạnh được dùng.

## 18. Quy trình giải bài toán Euler

1. **Xác định loại đồ thị:** vô hướng hay có hướng; có khuyên hoặc cạnh song song không.
2. **Xác định yêu cầu:** đường đi mở hay chu trình khép kín; có cần xuất tuyến cụ thể không.
3. **Tính bậc:** đồ thị vô hướng dùng `deg`; đồ thị có hướng dùng `indeg` và `outdeg`.
4. **Kiểm tra liên thông:** chỉ xét các đỉnh có bậc dương; với đồ thị có hướng, chọn kiểm tra SCC hoặc liên thông yếu theo loại hành trình.
5. **Đối chiếu định lý:** kiểm tra số đỉnh lẻ hoặc điều kiện cân bằng bậc.
6. **Chọn điểm bắt đầu:** chu trình có thể bắt đầu tại đỉnh có cạnh; đường đi mở bắt đầu ở đỉnh lẻ hoặc đỉnh có `outdeg-indeg=1`.
7. **Chạy Hierholzer:** dùng stack và đánh dấu từng cạnh/cung đúng một lần.
8. **Xác minh kết quả:** tuyến phải có `|E|+1` đỉnh nếu có `|E|` cạnh, bắt đầu/kết thúc đúng, và mỗi cạnh/cung xuất hiện đúng một lần.

## 19. Tự kiểm tra

1. Đường đi Euler khác chu trình Euler ở điểm nào?
2. Đường đi Euler khác đường đi Hamilton ở đối tượng nào phải được thăm đúng một lần?
3. Một đồ thị vô hướng liên thông có các bậc `2,2,4,4`. Nó có chu trình Euler không?
4. Một đồ thị liên thông có đúng hai đỉnh bậc lẻ. Nó có loại hành trình Euler nào?
5. Vì sao đồ thị gồm hai tam giác rời nhau không có chu trình Euler dù mọi đỉnh đều bậc 2?
6. Một đồ thị có hướng có đường đi Euler mở từ `s` đến `t` phải thỏa điều kiện bậc nào?
7. Khuyên đóng góp bao nhiêu vào bậc của đỉnh trong đồ thị vô hướng?
8. Vì sao Hierholzer cần ID cạnh trong đồ thị có cạnh song song?
9. Độ phức tạp của Hierholzer với danh sách kề là bao nhiêu?
10. Trong bài toán bảy cây cầu Königsberg, vì sao không tồn tại đường đi Euler?

**Gợi ý trả lời:**

1. Đường đi Euler dùng mỗi cạnh đúng một lần; chu trình Euler cũng dùng mỗi cạnh đúng một lần nhưng bắt đầu và kết thúc tại cùng đỉnh.
2. Euler yêu cầu mỗi cạnh đúng một lần; Hamilton yêu cầu mỗi đỉnh đúng một lần.
3. Có. Mọi đỉnh bậc dương đều liên thông và bậc chẵn.
4. Có đường đi Euler mở, bắt đầu ở một đỉnh lẻ và kết thúc ở đỉnh lẻ còn lại.
5. Các cạnh nằm trong hai thành phần khác nhau; không có hành trình liên tục chuyển giữa hai tam giác.
6. `outdeg(s)=indeg(s)+1`, `indeg(t)=outdeg(t)+1`, mọi đỉnh khác cân bằng, và các đỉnh có cung thuộc cùng một thành phần liên thông yếu.
7. 2.
8. Vì hai cạnh song song có cùng hai đầu mút nhưng vẫn là hai cạnh khác nhau, cần đánh dấu và sử dụng riêng từng cạnh.
9. `O(V+E)`.
10. Đồ thị có bốn đỉnh bậc lẻ, trong khi đường đi Euler vô hướng chỉ có thể có 0 hoặc 2 đỉnh bậc lẻ.

## Kết luận

Đường đi Euler sử dụng mỗi cạnh đúng một lần; chu trình Euler còn yêu cầu điểm đầu và điểm cuối trùng nhau. Với đồ thị vô hướng có ít nhất một cạnh, điều kiện tồn tại là các đỉnh có bậc dương nằm trong cùng một thành phần liên thông và có 0 hoặc 2 đỉnh bậc lẻ; trường hợp 0 đỉnh lẻ cho chu trình, trường hợp 2 đỉnh lẻ cho đường đi mở. Với đồ thị có hướng, chu trình yêu cầu mọi đỉnh hoạt động cân bằng bậc vào/ra và nằm trong cùng SCC; đường đi mở có đúng một đỉnh lệch bậc ra `+1`, một đỉnh lệch bậc vào `+1`, các đỉnh còn lại cân bằng và phần đồ thị hoạt động liên thông yếu. Thuật toán Hierholzer xây dựng tuyến Euler trong `O(V+E)`. Các điều kiện này giúp xác định khả năng bao phủ mọi liên kết trong mạng và là nền tảng cho nhiều bài toán định tuyến, kiểm thử và tối ưu tuyến đường.
