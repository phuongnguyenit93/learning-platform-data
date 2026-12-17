# Tìm đường trên lưới và nguyên lý thuật toán A*

> **Trọng tâm bài học:** Biến bản đồ ô và quy tắc chi phí của trò chơi thành một truy vấn A* có đường đi, trạng thái kết thúc và phạm vi bảo đảm kiểm chứng được. **Nguyên tắc cốt lõi:** Chỉ kết luận tối ưu khi đồ thị, heuristic và cơ chế cập nhật giá đúng hợp đồng; một đường trên snapshot không tự cho phép di chuyển thân tác nhân hoặc phối hợp nhiều tác nhân.

## Mục tiêu học tập

1. Biến một bản đồ ô vuông thành đồ thị với quy tắc nối ô và chi phí có đơn vị rõ ràng.
2. Tính `g`, `h` và `f` cho một bước tìm kiếm, đồng thời giải thích tại sao ô gần đích trên hình chưa chắc được chọn.
3. Dùng Manhattan đúng điều kiện và nhận ra trường hợp đi chéo, dịch chuyển đặc biệt hoặc trọng số làm một ước lượng không còn an toàn.
4. Cài A* có hàng đợi ưu tiên, cập nhật đường tốt hơn, bỏ bản ghi cũ và mở lại đỉnh khi cần.
5. Phân biệt thành công, đích bị chặn, không có đường và hết ngân sách tìm kiếm.
6. Tách đường toàn cục khỏi chuyển động, tránh tác nhân cục bộ và quá trình xác nhận kết quả theo phiên bản bản đồ.

Một robot chuyển khay trong trò chơi nhà kính biết mình đang ở ô nào và được yêu cầu đi đến một ô nhận hàng. Giữa hai ô có dãy chậu cây không được bước qua. Nếu robot chỉ quay mặt về đích rồi tiến thẳng, nó có thể đứng mãi trước chậu cây. Nếu thử mọi hướng ngẫu nhiên, nó có thể đến nơi nhưng người chơi khó đoán được hành vi. Ta cần một cách tạo **chuỗi ô hợp lệ**, có chi phí được định nghĩa trước và có kết quả rõ ràng khi không thể đến đích.

A* giải bài toán đó bằng cách kết hợp phần chi phí đã biết với một ước lượng phần còn lại. Nó không đọc ý định của người chơi, không tự điều khiển vận tốc và không thay thế hệ thống va chạm. Trong bài này, mọi bản đồ và tác nhân đều là dữ liệu của trò chơi giả lập không bạo lực.

## 1. Bối cảnh và điều kiện chuẩn bị

Bạn cần biết mảng, vòng lặp, hàm, đồ thị đỉnh/cạnh ở mức cơ bản và khoảng cách trên hệ tọa độ 2D. Phần thực hành dùng JavaScript tự chứa, chạy bằng Node.js, không cần engine, gói ngoài hay tài nguyên âm thanh/hình ảnh. Nếu chưa học heap, có thể đọc hợp đồng `push/pop` trước rồi quay lại phần cài đặt.

**Phạm vi của ví dụ:** bản đồ hữu hạn, bốn hướng, chi phí nguyên dương, một truy vấn đồng bộ trên một ảnh chụp dữ liệu bất biến. Không có vật lý liên tục, tìm đường nhiều tác nhân theo thời gian, điều hướng người thật hoặc cảm biến ngoài trò chơi.

## 2. Bản đồ không phải chỉ là một bức ảnh

### 2.1. Chọn đỉnh, cạnh và đơn vị

Với bản đồ rộng `W`, cao `H`:

- Ô có tọa độ nguyên `(x, y)`, với `0 ≤ x < W`, `0 ≤ y < H`.
- Gốc nằm ở góc trên trái; `x` tăng sang phải, `y` tăng xuống dưới.
- Mỗi ô đi được là một đỉnh.
- Có cạnh từ ô hiện tại đến ô kề phải, dưới, trái, trên nếu cả hai đều đi được.
- Một cạnh nghĩa là một bước rời rạc, chưa có vận tốc hoặc gia tốc.
- Chi phí là **điểm chi phí di chuyển**, không tự động là pixel, mét hay giây.

Ta gán mã đỉnh `id = y × W + x`. Phép ngược là `x = id % W` và `y = floor(id / W)`. Đỉnh `(0, 1)` trên bản đồ rộng 7 có `id = 7`, không phải 1. Nhầm hàng/cột thường làm đường trông hợp lệ trong mảng nhưng lệch trên màn hình.

Ví dụ dùng hai loại dữ liệu độc lập:

| Dữ liệu | Ý nghĩa | Có được thay cho loại kia không? |
|---|---|---|
| `blocked` hoặc ký hiệu `#` | Không có cạnh đi vào ô đó | Không nên thay bằng chi phí rất lớn nếu thật sự không thể đi |
| Trọng số `1..9` | Đi được nhưng có mức chi phí khác nhau | Không diễn tả được một bức tường tuyệt đối |
| Vị trí world/local | Chỗ đặt hình hoặc collider trong engine | Không dùng trực tiếp làm chỉ số mảng |
| Đích logic | Ô cần đến theo luật nhiệm vụ | Không nhất thiết là tâm của một vật thể có thể đứng lên |

Một bàn đặt khay có thể là vật cản. Đích hợp lệ khi ấy là ô đứng bên cạnh bàn, chứ không phải ô bị bàn chiếm. Hãy giải quyết cách chọn ô tương tác ở tầng luật trò chơi trước khi gọi bộ tìm đường; đừng buộc A* tự đoán người thiết kế muốn gì.

### 2.2. Chi phí vào ô, không trả tiền hai lần cho ô xuất phát

Quy ước trong chương trình:

`c(u, v) = weight(v)`

Vào một ô thường tốn 1; vào một ô đất mềm có số `9` tốn 9. Khởi đầu tại ô hiện tại có `g(start) = 0`, vì chưa bước đi. Nếu đi từ ô trọng số 2 sang ô trọng số 9 thì chi phí bằng 9; quay lại là 2. Đồ thị này có cạnh hai chiều nhưng **chi phí theo hai chiều có thể khác nhau**.

Chi phí của một đường `[p0, p1, ..., pk]` là tổng chi phí các cạnh từ `p0` đến `pk`, không cộng trọng số `p0`. Nếu bạn cần tính cả một phí khởi hành, hãy biểu diễn nó riêng và giữ nguyên quy ước trong kiểm thử.

Không dùng hệ số âm để khuyến khích đi qua ô thưởng. Một vòng lặp có tổng chi phí âm làm ý nghĩa “đường rẻ nhất” thay đổi căn bản. Ví dụ cũng chủ động từ chối chi phí bằng 0 để giữ hợp đồng dương đơn giản. Điều đó là lựa chọn triển khai của bài, không phải tuyên bố rằng mọi biến thể A* đều cấm cạnh bằng 0.

### 2.3. Đồ thị phải diễn tả đúng tác nhân

Một khe rộng một ô có thể hợp với robot nhỏ nhưng không hợp với xe đẩy rộng hai ô. Nếu chỉ đánh dấu tâm các bức tường rồi để mọi tâm ô còn lại đi được, đường của một điểm có thể đưa thân xe xuyên vật cản.

Trước khi tìm đường, cần tạo dữ liệu đi được theo kích thước và khả năng của nhóm tác nhân:

- Đánh dấu những vị trí mà toàn bộ dấu chân tác nhân có thể đứng.
- Chỉ tạo cạnh khi chuyển tiếp giữa hai vị trí cũng hợp lệ.
- Tách các lớp cho robot nhỏ, xe đẩy lớn hoặc tác nhân không đi qua đất mềm.
- Giữ bản đồ logic và dữ liệu collider trong một quy trình cập nhật thống nhất.

Đánh dấu ô gần vật cản rộng thêm là một xấp xỉ bảo thủ có thể dùng cho trò chơi lưới. Nó không tự chứng minh an toàn hình học trong mọi bản đồ hoặc thay thế một kiểm thử collider cụ thể. Ví dụ số học dưới đây coi mỗi robot là một điểm ở tâm ô.

## 3. Vì sao A* không chỉ là “chọn ô gần nhất”?

### 3.1. Ba đại lượng có vai trò khác nhau

Với một đỉnh `n`:

- `g(n)`: chi phí nhỏ nhất **đã tìm được đến lúc này** từ điểm đầu đến `n`.
- `h(n)`: ước lượng chi phí còn lại từ `n` đến đích.
- `f(n) = g(n) + h(n)`: khóa ưu tiên chính.

Từ “đã tìm được” rất quan trọng. Khi mới thấy một đỉnh, `g` của nó có thể chưa là chi phí tối ưu. Một nhánh khác xuất hiện sau đó có thể đến cùng đỉnh với giá rẻ hơn. Vì vậy, mảng `g` không chỉ được ghi một lần.

Giả sử hai ứng viên:

| Ứng viên | `g` đã trả | `h` còn ước lượng | `f` |
|---|---:|---:|---:|
| A | 8 | 2 | 10 |
| B | 3 | 5 | 8 |

Greedy chỉ nhìn `h` sẽ chọn A. A* chọn B trước vì tổng ước lượng của B thấp hơn. Nó không hứa đi theo đường nhìn thẳng đến đích ở từng bước, mà ưu tiên những phần đường có triển vọng tốt trong toàn bộ bài toán chi phí.

Nếu đặt `h = 0` ở mọi đỉnh, thứ tự ưu tiên chỉ còn dựa vào `g`, tương ứng cách tìm kiếm chi phí đều của Dijkstra. Khi mọi cạnh cùng chi phí, BFS cũng có thể tìm đường ít bước nhất. Đừng dùng BFS để tối ưu một bản đồ có ô 1 và ô 9 rồi chỉ đếm số cạnh.

### 3.2. OPEN, kết quả tốt nhất và quan hệ cha

Bộ tìm kiếm cần ba loại thông tin:

1. **OPEN:** hàng đợi các ứng viên cần xem xét, lấy phần tử có ưu tiên nhỏ nhất.
2. **Best-known records:** `g[n]` và `parent[n]`, ghi giá và bước trước tốt nhất hiện biết.
3. **Expanded bookkeeping:** biết một đỉnh đã được mở rộng để đo số lần mở lại; không được dùng thông tin này để cấm cải thiện vô điều kiện.

Khi xét cạnh `u → v`, tính:

`candidate = g[u] + c(u, v)`

Nếu `candidate < g[v]`:

- Thay `g[v]`.
- Đặt `parent[v] = u`.
- Cho `v` vào hàng đợi với ưu tiên mới.
- Nếu `v` đã mở rộng, cho phép nó được xem xét lại.

Nếu bằng nhau, chương trình giữ cha cũ. Quy tắc này vừa tránh bản ghi dư vừa giữ kết quả lặp lại được dưới cùng dữ liệu. Nó không bắt buộc về mặt hình thức cho mọi cài đặt, nhưng phải là một lựa chọn rõ ràng.

### 3.3. Khi nào được kết luận đã tới đích?

Không dừng ngay lúc một hàng xóm là đích được sinh ra. Cạnh dẫn đến nó có thể đắt, trong khi OPEN còn một nhánh rẻ hơn chưa duyệt.

Đồ thị nhỏ:

- `S → G` giá 9.
- `S → A` giá 1.
- `A → G` giá 1.
- `h = 0`.

Ngay khi mở rộng S, ta đã thấy G với giá 9. Dừng ở đó là sai vì đường qua A giá 2. Với hợp đồng heuristic hợp lệ và cho mở lại khi cần, ta kết luận khi **bản ghi hiện hành của G được lấy ra từ OPEN theo ưu tiên nhỏ nhất**.

“Hiện hành” nghĩa là chi phí trong bản ghi hàng đợi khớp `g[G]` mới nhất. Một bản ghi cũ không thể thay cho kết luận.

Ý tưởng A* và điều kiện tối ưu bắt nguồn từ công trình của Hart, Nilsson và Raphael; bài này xây dựng ví dụ, code và các phản ví dụ riêng để bạn kiểm tra từng hợp đồng, thay vì coi tên thuật toán là một bảo đảm đủ dùng. [Bài báo A* gốc](https://ai.stanford.edu/~nilsson/OnlinePubs-Nils/PublishedPapers/astar.pdf).

## 4. Heuristic: ước lượng có kiểm soát

### 4.1. Admissible không có nghĩa là luôn đoán sát

Gọi `h*(n)` là chi phí tối ưu thật sự từ `n` đến đích. Một heuristic admissible, theo hợp đồng không âm trong bài, thỏa:

`0 ≤ h(n) ≤ h*(n)` và `h(goal) = 0`.

`h = 0` hoàn toàn hợp lệ nhưng ít hướng dẫn. Heuristic lớn hơn nhưng vẫn không vượt chi phí thật có thể giảm phần không gian phải tìm. “Có thể” không đồng nghĩa mọi bản đồ đều ít thao tác hơn; các đồng hạng, chướng ngại và dạng dữ liệu cũng ảnh hưởng kết quả.

Bạn thường không biết `h*`, nên cần **lập luận cận dưới**. Hãy bỏ bớt ràng buộc của bài toán, tính giá tối ưu của bài toán dễ hơn và dùng nó làm ước lượng. Bỏ tường khỏi bản đồ bốn hướng là một ví dụ: đường thật phải trả ít nhất số bước bắt buộc để bù độ lệch x và y, ngay cả trước khi tính đường vòng.

Một heuristic không cần “nhìn thấy” bức tường phía trước để hợp lệ. Chính việc bỏ tường làm nó thấp hơn đường thật, chứ không làm nó sai. Nó sai khi đánh giá quá cao, không phải chỉ vì đánh giá chưa đủ cao.

### 4.2. Manhattan cho bốn hướng và trọng số dương

Đặt:

- `dx = abs(x - goalX)`.
- `dy = abs(y - goalY)`.
- `m` là cận dưới hợp lệ của chi phí mỗi bước.

Với cạnh chỉ đi ngang hoặc dọc:

`h(n) = m × (dx + dy)`.

Trong ví dụ, `m` là trọng số nhỏ nhất của mọi ô đi được trong ảnh chụp bản đồ. Nếu có ô 1, một bước bất kỳ có giá ít nhất 1. Chướng ngại có thể buộc đường dài hơn, không thể làm một bước ít hơn giá đã định nghĩa.

Nếu toàn bộ ô đi được có giá ít nhất 2 thì dùng `2 × Manhattan` vẫn là một cận dưới. Nếu một bản cập nhật thêm ô giá 1 nhưng bạn giữ cận dưới 2 trong truy vấn mới, lập luận đó không còn đúng. Giá trị `m` là một phần của snapshot, không phải hằng số được tùy tiện tái dùng mãi.

Trong lưới chỉ có tường và ô 1, Manhattan còn nhất quán: khi đi qua một cạnh, giá trị Manhattan thay đổi nhiều nhất 1, còn giá cạnh ít nhất 1. Với trọng số nhân `m`, lập luận tương tự vẫn giữ.

### 4.3. Consistent và lý do phải biết chuyện mở lại

Một heuristic consistent thỏa mọi cạnh hợp lệ:

`h(u) ≤ c(u, v) + h(v)`.

Có thể hiểu là ước lượng tại u không được cao hơn “mua một bước sang v rồi tiếp tục theo ước lượng tại v”. Trên miền đến được đích, cùng `h(goal)=0`, tính chất này dẫn đến cận dưới bằng cách cộng dồn theo đường.

Tính nhất quán giúp tránh mở rộng lại một đỉnh sau khi đã có giá tối ưu. Nhưng không phải mọi heuristic admissible đều consistent. Khi chỉ biết admissible, cấm vĩnh viễn một đỉnh trong CLOSED có thể loại mất đường tốt hơn.

Ví dụ có hướng độc lập với hình vẽ lưới:

| Cạnh | Giá |
|---|---:|
| S → A | 3 |
| S → B | 1 |
| B → A | 1 |
| A → G | 3 |

Chọn `h(S)=0`, `h(A)=0`, `h(B)=4`, `h(G)=0`. Chi phí thật từ B đến G là 4 nên h(B) không vượt thật. Tuy nhiên `4 > 1 + 0` trên cạnh B → A, nên không nhất quán.

A được mở rộng lần đầu với g=3. Sau khi B được xem xét, A được cải thiện thành g=2. Phải mở lại A để đẩy giá G từ 6 xuống 5. Code của bài kiểm tra đúng ca này. Tài liệu nghiên cứu về heuristic không nhất quán giải thích vì sao việc mở rộng lặp có thể trở thành vấn đề chi phí tính toán; không nên đồng nhất “vẫn tối ưu” với “vẫn nhanh”. [IJCAI 2009: A* Search with Inconsistent Heuristics](https://ijcai.org/proceedings/2009/111).

### 4.4. Đổi mô hình bước đi thì phải xét lại công thức

| Mô hình đường đi | Cận dưới có thể dùng | Điều kiện cần nhớ |
|---|---|---|
| Bốn hướng, mỗi bước ít nhất m | `m(dx + dy)` | Không có cạnh đặc biệt đi xa với giá rẻ hơn lập luận |
| Tám hướng, ngang/dọc D, chéo D2 | `D·max(dx,dy) + (D2-D)·min(dx,dy)` | Trường hợp vuông chuẩn, `D ≤ D2 ≤ 2D`, các giá đó là cận dưới hợp lệ |
| Tám hướng, mọi bước cùng giá D | `D·max(dx,dy)` | Đi chéo phải thật sự được phép |
| Không chứng minh được cận dưới | `0` | Chậm hơn có thể chấp nhận; không tự nhân ước lượng lên |
| Có cạnh dịch chuyển đặc biệt | Cận dưới theo đồ thị thực, hoặc 0 | Khoảng cách hình học thông thường có thể đánh giá quá cao |

Ví dụ tám hướng dùng giá ngang/dọc 10, chéo 14: từ độ lệch `dx=3`, `dy=2`, cận dưới là `10×3 + 4×2 = 38`. Manhattan nhân 10 cho ra 50 và có thể vượt đường thực dùng hai bước chéo rồi một bước thẳng giá 38.

Ngược lại, không bật cạnh chéo trong graph nhưng dùng cận dưới Chebyshev vẫn có thể không vượt thật; chỉ là ước lượng yếu hơn cần thiết. Vấn đề không phải tên công thức, mà là bất đẳng thức giữa nó với chi phí thật của chính đồ thị.

Nếu cho đi chéo qua hai góc tường chạm nhau, một điểm có thể luồn qua chỗ thân robot không qua được. Quy tắc “không cắt góc” phải nằm ở hàm sinh hàng xóm, không phải chỉ là một nét vẽ sau khi tìm xong.

Chương trình bên dưới **không cài tám hướng**, không dùng số thực cho giá và không có cạnh dịch chuyển. Bảng này giúp bạn biết lúc nào không được mang nguyên công thức sang một hệ thống khác.

## 5. Quy trình truy vấn và kết quả có nghĩa

Một yêu cầu tìm đường nên được xử lý theo chuỗi trách nhiệm:

```mermaid
flowchart TD
    A["Nhận start và goal logic"] --> B["Chốt snapshot và phiên bản bản đồ"]
    B --> C{"Dữ liệu và chỉ số hợp lệ?"}
    C -- "Không" --> D["Báo lỗi cấu hình hoặc đầu vào"]
    C -- "Có" --> E{"Hai đầu có đi được?"}
    E -- "Không" --> F["BLOCKED_ENDPOINT"]
    E -- "Có" --> G["Khởi tạo g, parent và OPEN"]
    G --> H{"OPEN còn bản ghi?"}
    H -- "Không" --> I["NO_PATH trên snapshot"]
    H -- "Có" --> J["Lấy bản ghi có ưu tiên nhỏ nhất"]
    J --> K{"Bản ghi đã cũ?"}
    K -- "Có" --> H
    K -- "Không" --> L{"Là goal?"}
    L -- "Có" --> M["Dựng đường bằng parent"]
    L -- "Không" --> N{"Còn ngân sách mở rộng?"}
    N -- "Không" --> O["BUDGET_EXHAUSTED"]
    N -- "Có" --> P["Nới lỏng cạnh và mở lại nếu g tốt hơn"]
    P --> H
    M --> Q["Tầng tích hợp xác nhận phiên bản trước khi dùng"]
```

Sơ đồ tách lỗi đầu vào khỏi kết luận tìm kiếm:

- **Lỗi/exception:** tọa độ phân số, hàng bản đồ lệch chiều rộng, giá âm hoặc heuristic chứa NaN. Không thể coi đó là một truy vấn “không có đường”.
- **BLOCKED_ENDPOINT:** start hoặc goal thuộc ô không đi được theo snapshot. Tầng chọn đích có thể chọn một ô tương tác khác nếu luật cho phép.
- **NO_PATH:** hàng đợi đã cạn, nên không tồn tại đường trong đồ thị đang xét.
- **BUDGET_EXHAUSTED:** chưa kết luận, không được đổi nhãn thành NO_PATH.
- **FOUND:** có đường theo snapshot và mô hình chi phí. Chỉ được nói tối ưu khi hợp đồng heuristic và việc cập nhật cạnh được giữ.

Khi start và goal là cùng một ô hợp lệ, đường là danh sách một phần tử, chi phí 0. Đây là thành công, không phải đường rỗng. Mảng rỗng trong ví dụ được dành cho các trạng thái không trả đường.

Code kiểm tra goal trước khi chặn ngân sách mở rộng: nếu đủ công việc đã làm để lấy goal ra với ưu tiên thấp nhất, nó có thể thành công dù số lần mở rộng vừa bằng giới hạn. Giới hạn đếm **mở rộng**, không đếm mọi lần pop, tạo đỉnh hoặc số mili giây.

## 6. Ví dụ hoàn chỉnh: đường vòng và chi phí địa hình trong nhà kính

### 6.1. Dữ kiện đầu vào

Bản đồ thứ nhất rộng 7, cao 5. Dấu chấm có giá 1; `#` bị chặn:

```text
y=0  .......
y=1  .###...
y=2  .#.....
y=3  .###...
y=4  .......
      0123456
```

Robot bắt đầu ở `(0,2)`; đích là `(6,2)`. Chỉ đi bốn hướng, mỗi ô đi được có giá 1. Không có tác nhân khác và bản đồ không đổi trong lúc tìm. Khoảng cách Manhattan là 6 nhưng ô `(1,2)` chặn đường thẳng.

Một đường tối ưu đi qua hàng trên, có 10 cạnh. Đường đối xứng qua hàng dưới cũng có giá 10. Tại sao ít nhất 10? Phải tăng x tổng cộng 6 lần. Để vượt dải cản ở cột 1, robot phải đến hàng 0 hoặc 4, trả thêm tối thiểu hai bước rời hàng 2 và hai bước quay lại. Tổng tối thiểu `6 + 4 = 10`, và đường đã nêu đạt cận đó.

Một vài giá trị ở nhánh trên:

| Ô | g khi đi theo nhánh này | h Manhattan | f |
|---|---:|---:|---:|
| (0,2) | 0 | 6 | 6 |
| (0,1) | 1 | 7 | 8 |
| (0,0) | 2 | 8 | 10 |
| (1,0) | 3 | 7 | 10 |
| (6,0) | 8 | 2 | 10 |
| (6,1) | 9 | 1 | 10 |
| (6,2) | 10 | 0 | 10 |

h có thể tăng khi robot phải tạm đi xa đích. Điều này không mâu thuẫn với A*: g cũng được tính, và thuật toán không bắt h giảm ở từng bước di chuyển.

### 6.2. Đường ít bước chưa chắc rẻ nhất

Bản đồ thứ hai rộng 5, cao 3:

```text
.....
.999.
.....
```

Start `(0,1)`, goal `(4,1)`. Đường thẳng có bốn bước nhưng phải vào ba ô 9 và ô đích 1, giá `9+9+9+1=28`. Đi vòng qua hàng trên hoặc dưới có sáu bước toàn ô 1, giá 6. Code phải chọn giá 6, không phải chỉ chọn đường có bốn cạnh.

Đây là một khác biệt có chủ đích trong thiết kế trải nghiệm: robot tránh vùng mất nhiều điểm chi phí, dù hình vẽ trông dài hơn. Nếu người chơi thấy hành vi “đi vòng khó hiểu”, cần phản hồi loại địa hình và luật chi phí, không nên sửa h cho đến khi robot đi đúng hình mong muốn nhưng phá bảo đảm của thuật toán.

### 6.3. Những quyết định thiết kế phải bảo vệ được

1. **Bốn hướng trước:** giảm số trường hợp hình học, tránh trộn lỗi tìm kiếm với lỗi cắt góc. Khi đổi sang tám hướng phải sửa graph, heuristic và bộ kiểm thử cùng nhau.
2. **Trọng số nguyên dương:** giữ phép so sánh chính xác và đơn vị rõ ràng. Bản engine có giá thực cần chính sách sai số riêng; không chép tùy tiện `epsilon` vào mọi phép so sánh.
3. **Ảnh chụp bất biến:** một truy vấn không vừa duyệt cạnh của bản đồ cũ vừa tính chi phí của bản mới. Mọi kết luận áp dụng cho đúng snapshot đã nhận.
4. **Đồng hạng xác định:** ưu tiên f nhỏ hơn, rồi h nhỏ hơn, rồi id nhỏ hơn, cuối cùng số thứ tự chèn. Hai đường đồng giá có thể khác nhau giữa engine và code mà vẫn đều đúng.
5. **Không tạo đường một phần giả:** ví dụ trả trạng thái chưa kết luận khi hết ngân sách, không tự chọn ô gần đích để báo thành công.
6. **Không có quyền di chuyển thân:** đường ô là đề xuất cho tầng theo đường; việc đến từng ô vẫn phải do motor/physics xác nhận.

Ngoại lệ cần xử lý ngoài trường hợp thuận lợi:

- Đóng toàn bộ lối thông: trả NO_PATH và để luật nhiệm vụ chọn đợi, đổi đích hoặc hủy yêu cầu.
- Đích là ô bị chậu chiếm: trả BLOCKED_ENDPOINT, không tự xuyên chậu.
- Bản đồ đổi sau khi tính: tầng tích hợp phải từ chối kết quả lỗi thời hoặc xác nhận lại theo chính sách đã định nghĩa.
- Hai robot cùng được cấp một đường: đường vẫn hợp lệ về topology, nhưng chưa có lịch nhường nhau. Đó là bài toán khác.

**Sản phẩm đầu-cuối cần nghiệm thu:** Dùng nguyên dữ kiện mục 6 làm đầu vào cho một chương trình JavaScript tự chứa ở mục 7, nhận đường có điểm đầu/cuối đúng và chi phí được cộng lại từ cạnh, rồi đối chiếu JSON mục 7.2: đường vòng có giá 10, ca đất đắt có giá 6. Chương trình còn trả riêng BLOCKED_ENDPOINT, NO_PATH hoặc BUDGET_EXHAUSTED ở các nhánh kiểm thử, thay vì biến mọi thất bại thành đường rỗng không giải thích. Bộ thử số học là đầu ra hoàn chỉnh của case này; motor, collider và xác nhận phiên bản ở mục 8 vẫn là công việc tích hợp riêng, chưa được giả lập thành bằng chứng engine đã chạy.

## 7. Cài đặt chạy được: A* với heap, bản ghi cũ và mở lại

### 7.1. Hợp đồng của chương trình

Đầu vào bản đồ là mảng chuỗi chỉ có `.`, `#` và số `1..9`. **Không đưa chữ S hoặc G vào chuỗi**; start/goal truyền riêng. Giới hạn 4.096 ô là hàng rào kích thước cho ví dụ, không phải kích thước tối đa lý thuyết của A*.

`graphOf` sao chép và đóng băng các mảng/cạnh, kiểm tra chỉ số và giá. `astar` nhận graph do hàm này tạo, không nhận object giả chưa qua kiểm tra. Heuristic là mảng số nguyên không âm theo đúng số đỉnh. Chương trình kiểm tra hình thức, nhưng **không thể suy ra admissibility chỉ từ việc mảng chứa số đẹp**. Người cung cấp h phải chứng minh cận dưới hoặc dùng h=0.

Thay vì giảm khóa trực tiếp trong heap, mỗi cải thiện g tạo một bản ghi mới. Khi lấy ra, bản ghi có `entry.g !== g[id]` bị bỏ. Bộ đếm `stale` cho biết việc đó đã xảy ra; nó không phải bằng chứng tìm kiếm sai. Khi một đỉnh đã mở rộng được cải thiện, nó được mở lại.

Sao chép toàn bộ khối sau vào một tệp JavaScript của bạn rồi chạy bằng Node.js, hoặc dán vào đầu vào Node. Khối không cần dữ liệu ngoài. Bộ oracle chậm dùng cách quét cạnh lặp, không dùng heap hay heuristic của A*, để so sánh chi phí trên những bản đồ nhỏ có hạt giống cố định.

```javascript
"use strict";

let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error("FAIL: " + label);
}
function eq(a, b, label) {
  check(JSON.stringify(a) === JSON.stringify(b), label);
}
function throws(fn, label) {
  let did = false;
  try { fn(); } catch (_) { did = true; }
  check(did, label);
}
function integer(x, low, high, label) {
  if (!Number.isSafeInteger(x) || x < low || x > high) {
    throw new Error("Invalid " + label);
  }
}
function add(a, b) {
  const sum = a + b;
  if (!Number.isSafeInteger(sum)) throw new Error("Cost overflow");
  return sum;
}
class MinHeap {
  constructor(less) { this.a = []; this.less = less; }
  get size() { return this.a.length; }
  push(value) {
    const a = this.a;
    let i = a.length;
    a.push(value);
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (!this.less(a[i], a[p])) break;
      [a[i], a[p]] = [a[p], a[i]];
      i = p;
    }
  }
  pop() {
    if (!this.a.length) return undefined;
    const a = this.a, first = a[0], last = a.pop();
    if (a.length) {
      a[0] = last;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1, r = l + 1;
        let best = i;
        if (l < a.length && this.less(a[l], a[best])) best = l;
        if (r < a.length && this.less(a[r], a[best])) best = r;
        if (best === i) break;
        [a[i], a[best]] = [a[best], a[i]];
        i = best;
      }
    }
    return first;
  }
}
// Copies and freezes input: no live-world mutation during a query.
function graphOf(adjacency, active) {
  if (!Array.isArray(adjacency)) throw new Error("Invalid adjacency");
  const n = adjacency.length;
  integer(n, 1, 4096, "node count");
  if (active === undefined) active = Array(n).fill(true);
  if (!Array.isArray(active) || active.length !== n ||
      Array.from(active).some(v => typeof v !== "boolean")) {
    throw new Error("Invalid active flags");
  }
  const rows = Array.from(adjacency, (row, from) => {
    if (!Array.isArray(row)) throw new Error("Invalid adjacency row");
    return Object.freeze(Array.from(row, edge => {
      if (!Array.isArray(edge) || edge.length !== 2) {
        throw new Error("Invalid edge");
      }
      const [to, cost] = edge;
      integer(to, 0, n - 1, "neighbor");
      integer(cost, 1, 1000000, "edge cost");
      if (!active[from] || !active[to]) {
        throw new Error("Edge touches blocked node");
      }
      return Object.freeze([to, cost]);
    }));
  });
  return Object.freeze({
    n, adjacency: Object.freeze(rows),
    active: Object.freeze(active.slice())
  });
}
function makeGrid(rows) {
  if (!Array.isArray(rows) || !rows.length ||
      typeof rows[0] !== "string" || !rows[0].length) {
    throw new Error("Invalid grid");
  }
  const height = rows.length, width = rows[0].length;
  integer(width * height, 1, 4096, "cell count");
  const weights = [];
  for (const row of rows) {
    if (typeof row !== "string" || row.length !== width ||
        !/^[.#1-9]+$/.test(row)) throw new Error("Invalid grid row");
    for (const char of row) weights.push(
      char === "#" ? 0 : char === "." ? 1 : Number(char)
    );
  }
  const active = weights.map(v => v > 0);
  const adjacency = weights.map(() => []);
  const dirs = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const from = y * width + x;
      if (!active[from]) continue;
      for (const [dx, dy] of dirs) {
        const nx = x + dx, ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
        const to = ny * width + nx;
        if (active[to]) adjacency[from].push([to, weights[to]]);
      }
    }
  }
  let minimum = Infinity;
  for (const w of weights) if (w > 0) minimum = Math.min(minimum, w);
  return Object.freeze({
    width, height, graph: graphOf(adjacency, active),
    weights: Object.freeze(weights),
    minWeight: Number.isFinite(minimum) ? minimum : 1
  });
}
function cellId(grid, x, y) {
  integer(x, 0, grid.width - 1, "cell x");
  integer(y, 0, grid.height - 1, "cell y");
  return y * grid.width + x;
}
function coords(grid, id) {
  integer(id, 0, grid.graph.n - 1, "cell id");
  return [id % grid.width, Math.floor(id / grid.width)];
}
function manhattan(grid, goal) {
  const [gx, gy] = coords(grid, goal);
  return grid.weights.map((_, id) => {
    const [x, y] = coords(grid, id);
    return (Math.abs(x - gx) + Math.abs(y - gy)) * grid.minWeight;
  });
}
function astar(graph, start, goal, options = {}) {
  const { n, adjacency, active } = graph;
  integer(start, 0, n - 1, "start");
  integer(goal, 0, n - 1, "goal");
  const limit = options.limit === undefined ? Infinity : options.limit;
  if (limit !== Infinity) integer(limit, 0, Number.MAX_SAFE_INTEGER, "limit");
  const h = options.h === undefined ? Array(n).fill(0) : options.h.slice();
  if (h.length !== n) throw new Error("Invalid heuristic length");
  for (const value of h) integer(value, 0, Number.MAX_SAFE_INTEGER, "heuristic");
  if (h[goal] !== 0) throw new Error("Heuristic at goal must be zero");

  const stats = { expanded: 0, popped: 0, stale: 0, reopened: 0, peak: 0 };
  function result(status, path = [], cost = null) {
    return { status, path, cost, stats: { ...stats } };
  }
  if (!active[start] || !active[goal]) return result("BLOCKED_ENDPOINT");
  const g = Array(n).fill(Infinity), parent = Array(n).fill(-1);
  const closed = new Set();
  let serial = 0;
  const open = new MinHeap((a, b) =>
    a.f < b.f || (a.f === b.f &&
      (a.h < b.h || (a.h === b.h &&
        (a.id < b.id || (a.id === b.id && a.serial < b.serial))))));
  function enqueue(id) {
    open.push({ id, g: g[id], h: h[id], f: add(g[id], h[id]), serial: serial++ });
    stats.peak = Math.max(stats.peak, open.size);
  }
  g[start] = 0;
  enqueue(start);
  while (open.size) {
    const entry = open.pop();
    stats.popped++;
    if (entry.g !== g[entry.id]) { stats.stale++; continue; }
    const u = entry.id;
    if (u === goal) {
      const path = [];
      let cursor = goal;
      while (cursor !== -1) {
        path.push(cursor);
        cursor = parent[cursor];
        if (path.length > n) throw new Error("Parent cycle");
      }
      path.reverse();
      return result("FOUND", path, g[goal]);
    }
    if (stats.expanded >= limit) return result("BUDGET_EXHAUSTED");
    closed.add(u);
    stats.expanded++;
    for (const [v, cost] of adjacency[u]) {
      const candidate = add(g[u], cost);
      if (candidate >= g[v]) continue;
      g[v] = candidate;
      parent[v] = u;
      if (closed.delete(v)) stats.reopened++;
      enqueue(v);
    }
  }
  return result("NO_PATH");
}
// Independent slow oracle: edge scans, no heap and no heuristic.
function oracle(graph, start, goal) {
  if (!graph.active[start] || !graph.active[goal]) return null;
  const d = Array(graph.n).fill(Infinity);
  d[start] = 0;
  for (let pass = 0; pass < graph.n - 1; pass++) {
    let changed = false;
    for (let u = 0; u < graph.n; u++) {
      if (!Number.isFinite(d[u])) continue;
      for (const [v, cost] of graph.adjacency[u]) {
        if (d[u] + cost < d[v]) {
          d[v] = d[u] + cost;
          changed = true;
        }
      }
    }
    if (!changed) break;
  }
  return Number.isFinite(d[goal]) ? d[goal] : null;
}
function validatePath(graph, start, goal, found) {
  check(found.status === "FOUND", "path result type");
  check(found.path[0] === start, "path starts at start");
  check(found.path[found.path.length - 1] === goal, "path ends at goal");
  check(new Set(found.path).size === found.path.length, "no cycle");
  let sum = 0;
  for (let i = 1; i < found.path.length; i++) {
    const edge = graph.adjacency[found.path[i - 1]]
      .find(e => e[0] === found.path[i]);
    check(Boolean(edge), "legal edge");
    sum += edge[1];
  }
  check(sum === found.cost, "reported cost");
}
function run(grid, startXY, goalXY, options = {}) {
  const start = cellId(grid, ...startXY), goal = cellId(grid, ...goalXY);
  return astar(grid.graph, start, goal,
    { ...options, h: options.h === undefined ? manhattan(grid, goal) : options.h });
}

const detour = makeGrid([".......", ".###...", ".#.....", ".###...", "......."]);
const detourResult = run(detour, [0, 2], [6, 2]);
eq(detourResult.cost, 10, "blocked tile detour costs ten");
validatePath(detour.graph, 14, 20, detourResult);
eq(detourResult.path.map(id => coords(detour, id)),
  [[0,2],[0,1],[0,0],[1,0],[2,0],[3,0],[4,0],[5,0],[6,0],[6,1],[6,2]],
  "deterministic detour");
eq(run(detour, [0, 2], [6, 2]), detourResult, "repeat deterministic");
const weighted = makeGrid([".....", ".999.", "....."]);
const weightedResult = run(weighted, [0, 1], [4, 1]);
eq(weightedResult.cost, 6, "longer cheap detour");
validatePath(weighted.graph, 5, 9, weightedResult);
eq(weightedResult.path.length - 1, 6, "six steps beat four expensive steps");
eq(run(makeGrid([".#."]), [0,0], [2,0]).status, "NO_PATH", "disconnected");
eq(run(makeGrid(["#."]), [0,0], [1,0]).status,
  "BLOCKED_ENDPOINT", "blocked start");
eq(run(makeGrid([".#"]), [0,0], [1,0]).status,
  "BLOCKED_ENDPOINT", "blocked goal");
const same = run(makeGrid(["2"]), [0,0], [0,0], {limit: 0});
eq([same.status, same.path, same.cost], ["FOUND", [0], 0], "same cell");
eq(run(detour, [0,2], [6,2], {limit: 0}).status,
  "BUDGET_EXHAUSTED", "zero expansion budget");
eq(run(detour, [0,2], [6,2], {limit: 2}).path, [], "no false partial success");
const directed = makeGrid(["29"]);
eq(run(directed, [0,0], [1,0]).cost, 9, "destination cost forward");
eq(run(directed, [1,0], [0,0]).cost, 2, "destination cost reverse");

const reopenGraph = graphOf([[[1,3],[2,1]], [[3,3]], [[1,1]], []]);
const reopenResult = astar(reopenGraph, 0, 3, {h: [0,0,4,0]});
eq(reopenResult.path, [0,2,1,3], "reopened route");
eq(reopenResult.cost, 5, "reopening preserves optimum");
eq(reopenResult.stats.reopened, 1, "one reopen");
const staleGraph = graphOf([[[1,8],[2,1]], [[3,20]], [[1,1]], []]);
const staleResult = astar(staleGraph, 0, 3);
eq(staleResult.cost, 22, "stale graph optimum");
eq(staleResult.stats.stale, 1, "old heap entry discarded");
const firstSeenGraph = graphOf([[[2,9],[1,1]], [[2,1]], []]);
eq(astar(firstSeenGraph, 0, 2).cost, 2, "do not stop on generation");

throws(() => makeGrid(["...", ".."]), "ragged grid");
throws(() => makeGrid([".0."]), "zero cost token");
throws(() => makeGrid([".x."]), "unknown token");
throws(() => makeGrid(Array(65).fill(".".repeat(65))), "size cap");
throws(() => cellId(detour, -1, 0), "negative x");
throws(() => cellId(detour, 7, 0), "outside x");
throws(() => cellId(detour, 0.5, 0), "fractional x");
throws(() => graphOf(Array(2)), "sparse rows");
throws(() => graphOf([Array(1)]), "sparse edges");
throws(() => graphOf([[]], Array(1)), "sparse flags");
throws(() => graphOf([[[1,-1]], []]), "negative cost");
throws(() => graphOf([[[1,0]], []]), "zero cost edge rejected by policy");
throws(() => graphOf([[[2,1]], []]), "invalid edge destination");
throws(() => graphOf([[[1,1]], []], [true,false]), "blocked edge");
throws(() => astar(reopenGraph, 0, 3, {h: [0,0,0,1]}), "nonzero goal h");
throws(() => astar(reopenGraph, 0, 3, {h: [0,NaN,0,0]}), "NaN h");
throws(() => astar(reopenGraph, 0, 3, {h: [0,0]}), "short h");
throws(() => astar(reopenGraph, 0, 3, {limit: -1}), "negative budget");
throws(() => astar(reopenGraph, 0, 3,
  {h: [0,Number.MAX_SAFE_INTEGER,0,0]}), "f overflow");
const sourceRows = ["..."];
const snapshot = makeGrid(sourceRows);
sourceRows[0] = "###";
eq(run(snapshot,[0,0],[2,0]).cost, 2, "snapshot detached from rows");

// Fixed seed, finite small maps. This checks many cases, not a proof.
let seed = 0x12345678;
function random32() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed;
}
let compared = 0;
for (let test = 0; test < 160; test++) {
  const w = 6, height = 5;
  const rows = [];
  for (let y = 0; y < height; y++) {
    let row = "";
    for (let x = 0; x < w; x++) {
      const roll = random32() % 10;
      row += roll < 2 ? "#" : String(1 + random32() % 4);
    }
    rows.push(row);
  }
  rows[0] = "." + rows[0].slice(1);
  rows[height - 1] = rows[height - 1].slice(0, w - 1) + ".";
  const grid = makeGrid(rows);
  const start = 0, goal = w * height - 1;
  const h = manhattan(grid, goal);
  // Consistency over every edge, with the exact grid cost model.
  for (let u = 0; u < grid.graph.n; u++) {
    for (const [v, cost] of grid.graph.adjacency[u]) {
      check(h[u] <= cost + h[v], "Manhattan consistency");
    }
  }
  const result = astar(grid.graph, start, goal, {h});
  const expected = oracle(grid.graph, start, goal);
  eq(result.cost, expected, "oracle cost");
  eq(result.status, expected === null ? "NO_PATH" : "FOUND", "oracle status");
  eq(result.stats.reopened, 0, "consistent heuristic needs no reopen");
  if (expected !== null) validatePath(grid.graph, start, goal, result);
  compared++;
}
console.log(JSON.stringify({
  checks, compared,
  detour: {cost: detourResult.cost, steps: detourResult.path.length - 1},
  weighted: {cost: weightedResult.cost, steps: weightedResult.path.length - 1},
  reopen: {cost: reopenResult.cost, reopened: reopenResult.stats.reopened},
  stale: staleResult.stats.stale
}, null, 2));

```

### 7.2. Kết quả quan sát được và cách đọc

Với đúng khối mã trên, đầu ra là:

```json
{
  "checks": 12965,
  "compared": 160,
  "detour": {
    "cost": 10,
    "steps": 10
  },
  "weighted": {
    "cost": 6,
    "steps": 6
  },
  "reopen": {
    "cost": 5,
    "reopened": 1
  },
  "stale": 1
}
```

`checks` đếm số lần khẳng định được gọi, gồm cả kiểm tra từng cạnh và từng phần tử đường trên nhiều bản đồ. Nó không phải số bản đồ độc lập; `compared` mới là 160 bản đồ giả lập được đối chiếu với oracle. Các kiểm tra này đã chạy bằng Node.js; chưa có engine, nhân vật di chuyển hoặc hình ảnh được render.

Các kết quả quan trọng:

- Đường vòng đầu tiên có 10 bước, giá 10.
- Bản đồ trọng số chọn sáu bước rẻ thay cho bốn bước đắt.
- Ca heuristic admissible nhưng không consistent mở lại một đỉnh và trả giá 5.
- Ca có bản ghi heap cũ bỏ đúng một bản ghi stale.
- Bản đồ ngẫu nhiên có thể không có đường; khi đó cả A* và oracle phải thống nhất về trạng thái và `cost = null`.

Một test “chạy không văng lỗi” chưa đủ. Chương trình còn dựng lại từng cạnh của đường, cộng giá cạnh và kiểm tra điểm đầu/cuối. Nếu parent bị hỏng nhưng số cost tình cờ đúng, những kiểm tra đó giúp phát hiện sự không khớp.

Oracle cũng là code có thể có lỗi. Việc dùng cách quét cạnh khác cơ chế A* làm giảm khả năng hai bản sao cùng mắc một lỗi frontier, nhưng không thay cho lập luận và các ca tính tay. Bản đồ ngẫu nhiên nhỏ không bao quát toàn bộ không gian đồ thị.

### 7.3. Lần theo một bản ghi cũ

Trong `staleGraph`:

1. S sinh A với g=8 và B với g=1.
2. B được lấy ra trước và cải thiện A thành g=2.
3. A ở g=2 được mở rộng, sinh G với g=22.
4. Bản ghi A ở g=8 vẫn nằm trong heap, sau đó được lấy ra.
5. Vì g hiện tại của A là 2, bản ghi g=8 bị bỏ; không mở rộng A lần nữa từ đường cũ.
6. G được lấy ra với giá 22.

Không xóa bản ghi cũ ngay là một lựa chọn đánh đổi cấu trúc dữ liệu. Nó làm heap đơn giản hơn nhưng có thể tốn thêm bộ nhớ. Nếu chỉ lưu `id` trong heap rồi tra `g[id]` mới mỗi lần so sánh, bạn còn có một lỗi khác: khóa ưu tiên của phần tử đã nằm trong heap bị thay đổi mà heap không được sắp lại. Bản ghi bất biến tránh điều đó.

### 7.4. Vì sao không dùng epsilon trong code số nguyên này?

Mọi giá cạnh và h ở đây là số nguyên an toàn. So sánh `candidate < g[v]` và `entry.g === g[id]` là chính xác trong miền đã kiểm tra. `add` từ chối kết quả vượt miền số nguyên an toàn.

Nếu bạn chuyển sang chi phí Euclidean số thực:

- Phải quyết định quy tắc so sánh giá và khóa heap.
- Không dùng comparator với dung sai tùy ý khiến quan hệ thứ tự mất tính bắc cầu.
- Có thể lượng tử hóa sang đơn vị nguyên nếu sai số thiết kế chấp nhận được.
- Nếu giữ số thực, cần phân tích riêng chính sách stale, cải thiện và kiểm tra tối ưu theo dung sai.
- Không lấy một epsilon che lỗi trộn pixel, ô và giây.

Việc làm tròn là một phần của mô hình chi phí. Giá chéo 14 thay cho `10√2` là một mô hình xấp xỉ có chủ đích, không phải hai mô hình hoàn toàn giống nhau.

## 8. Dùng đường trong một vòng lặp trò chơi

### 8.1. Tách bốn tầng

| Tầng | Nhận gì? | Trả gì? | Không được tự nhận quyền gì? |
|---|---|---|---|
| Chọn đích nhiệm vụ | Luật, trạng thái khay và bàn | Ô đứng hợp lệ hoặc từ chối | Không sửa collider để ép có đường |
| Tìm đường toàn cục | Snapshot, profile, start, goal | Chuỗi ô và trạng thái tìm kiếm | Không ghi vị trí world của robot |
| Theo đường | Chuỗi điểm và trạng thái motor | Ý định vận tốc hoặc bước kế tiếp | Không tự bỏ qua vật lý khi bị chặn |
| Motor/physics | Ý định chuyển động và hình học thật trong game | Vị trí, vận tốc thực đạt được | Không tự đổi mục tiêu nhiệm vụ |

Đây là phân chia trách nhiệm đề xuất cho nguyên mẫu, không phải bắt buộc mọi engine phải có bốn class tương ứng. Một codebase nhỏ có thể dùng bốn hàm trong cùng một module nhưng vẫn phải giữ quyền ghi rõ ràng.

Follower không được coi đường là một dãy vị trí để teleport vào mỗi frame. Với nhân vật di chuyển mượt, nó chuyển tâm ô thành waypoint, tiến về waypoint, dùng bán kính chấp nhận hợp với tốc độ và timestep, rồi chuyển sang điểm tiếp. Nếu có va chạm, vị trí thực có thể chưa đạt mục tiêu của frame đó.

Nếu khoảng cách di chuyển trong một tick vượt khoảng cách đến waypoint, follower phải hạn chế bước hoặc tiêu thụ phần quãng đường còn dư theo chính sách đã kiểm thử. So sánh `position == waypoint` ở dạng số thực thường làm tác nhân dao động hoặc không bao giờ coi là tới. Nhưng tăng ngưỡng tùy tiện quá lớn lại cho phép bỏ qua góc hẹp.

### 8.2. Một đường dùng chung không phải một lịch đi chung

Giả sử hai robot nhận cùng chuỗi ô từ hai đầu hành lang. A* tĩnh của từng robot vẫn tìm đúng đường trong graph của mình. Khi chúng gặp nhau, câu hỏi mới là ai nhường, đợi ở đâu và lúc nào một ô bị chiếm được coi là không thể đi.

Ba khái niệm cần tách:

- **Global path:** chọn dãy vùng/ô từ start đến goal.
- **Local avoidance:** chỉnh chuyển động gần tác nhân/vật cản tạm thời.
- **Multi-agent planning:** có thể cần trạng thái ô-thời gian hoặc quyền đặt chỗ để tránh xung đột theo lịch.

Không được quảng cáo A* một tác nhân của bài là lời giải tự động cho cả ba. Đặc biệt, thêm mọi robot làm tường rồi tìm lại mỗi frame có thể gây rung đường: mỗi robot liên tục phản ứng với ảnh chụp khác nhau và chặn lối của nhau.

Trong một nguyên mẫu nhà kính, chính sách đơn giản có thể là nhường tại một ô đợi đã định nghĩa, đặt chỗ cho hành lang hẹp hoặc tạm dừng trước khi yêu cầu tìm lại. Đó là luật phối hợp trong game, không phải một thay đổi heuristic. Cần kiểm thử riêng tình huống hai tác nhân, không chỉ chạy A* nhanh hơn.

Godot cũng tách việc truy vấn/theo đường và avoidance; NavigationAgent không tự di chuyển node cha. Mã di chuyển vẫn phải do trò chơi cung cấp. [Godot 4.5: Using NavigationAgents](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_using_navigationagents.html).

### 8.3. Phiên bản và yêu cầu cũ

Tìm kiếm có thể đồng bộ như ví dụ hoặc được chia frame/chuyển worker trong engine. Khi không còn đồng bộ, hãy gắn một bộ nhận dạng vào yêu cầu:

`(sceneEpoch, agentGeneration, profileRevision, navRevision, goalRevision, requestId)`.

Các trường giải quyết những việc khác nhau:

- `sceneEpoch`: không áp đường của màn trước vào màn mới.
- `agentGeneration`: không áp vào một robot mới tái dùng cùng ID.
- `profileRevision`: không áp đường dành cho thân nhỏ vào thân vừa đổi kích thước.
- `navRevision`: không áp kết quả dựa trên topology/chi phí cũ.
- `goalRevision`: không ghi đè đích vừa được người chơi đổi.
- `requestId`: ngăn kết quả của một yêu cầu cũ về muộn thắng yêu cầu mới hơn.

Đây là hợp đồng tích hợp cần tự cài, **không có sẵn trong hàm astar ở phần 7**. Hàm đó chỉ tìm trên dữ liệu đã nhận.

Ví dụ xử lý kết quả dưới dạng giả mã:

```text
onPathResult(result):
    if result.requestKey != activeRequestKey:
        discard("stale request")
        return

    if result.navRevision != navigation.currentRevision:
        discard("stale navigation snapshot")
        scheduleOneNewRequestIfStillNeeded()
        return

    if actor.currentCell != result.startCell:
        applyExplicitStartRebasePolicyOrRequestAgain()
        return

    switch result.status:
        FOUND:
            follower.replaceRoute(result.path)
        NO_PATH:
            task.enterWaitingOrFailureByGameRule()
        BLOCKED_ENDPOINT:
            task.reselectAllowedStandingCellOrFail()
        BUDGET_EXHAUSTED:
            scheduler.retryWithPolicyOrKeepPending()
```

Không nhất thiết mọi thay đổi ở bản đồ lớn đều phải hủy mọi đường: hệ thống nâng cao có thể theo dõi vùng phụ thuộc và chứng minh thay đổi không ảnh hưởng. Nhưng một phép kiểm tra “các waypoint vẫn chưa bị chặn” không luôn đủ để khẳng định **vẫn tối ưu** khi giá những tuyến khác vừa rẻ hơn. Hãy tách “còn đi được” và “còn tối ưu” thành hai câu hỏi.

Nếu robot đã đi xa start trong lúc tính, không nối bừa vị trí hiện tại vào một điểm bất kỳ trên đường. Đoạn nối mới phải hợp lệ theo graph, dấu chân và quy tắc chi phí; nếu chưa có chính sách xác nhận, yêu cầu lại là cách bảo thủ rõ ràng hơn.

### 8.4. Đổi lưới sang tọa độ hiển thị

Với lưới vuông không xoay, kích thước ô `s` và gốc cục bộ `(ox, oy)`:

- Ô chứa điểm local p: `x = floor((px - ox)/s)`, `y = floor((py - oy)/s)`.
- Tâm ô: `px = ox + (x + 0.5)s`, `py = oy + (y + 0.5)s`.
- Sau đổi tọa độ vẫn phải kiểm tra biên.
- Với tọa độ âm, floor khác cắt bỏ phần thập phân; `floor(-0.1)=-1`.

Nếu bản đồ có transform xoay, scale hoặc layout không vuông thông thường, phải dùng phép chuyển phù hợp thay vì giả định công thức này áp dụng nguyên vẹn.

Với TileMapLayer trong Godot 4.5, `local_to_map` nhận tọa độ local; dữ liệu global cần đổi về local trước. `map_to_local` cho tâm ô local, sau đó mới đổi global nếu motor dùng global. Texture có thể được vẽ lệch tâm ô. [Tài liệu TileMapLayer](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html).

Điểm quan trọng không phải thuộc tên hàm, mà là giữ một đường đi qua các không gian tọa độ có kiểm soát: `world → layer local → cell id → route cell → layer local → world`. Không đưa trực tiếp tọa độ màn hình có camera zoom vào bộ tìm đường.

### 8.5. Ánh xạ ngắn sang AStarGrid2D

Để đối chiếu với ví dụ bốn hướng trong Godot 4.5:

- Cấu hình `region`, rồi `update()`, sau đó đặt solid/weight.
- Dùng `DIAGONAL_MODE_NEVER` và heuristic Manhattan.
- Giữ `jumping_enabled = false` khi cần weight scaling.
- `get_id_path` trả ID ô; `get_point_path` trả vị trí điểm.
- `update()` xóa dữ liệu solid/weight, nên tái áp dữ liệu khi rebuild.
- `set_point_solid` và `set_point_weight_scale` không cần gọi `update()` lại.

Weight scale áp vào giá bước đến điểm đích. Kiểm tra đúng bản engine của dự án; không suy rằng thứ tự đồng hạng, dấu vết mở rộng hay xử lý đầu mút giống chương trình JavaScript. [AStarGrid2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html).

Nếu topology không còn là lưới vuông thường, chẳng hạn waypoint có kết nối một chiều, hãy cân nhắc graph tường minh. `AStar2D` là lựa chọn Godot cho graph 2D tùy kết nối; việc dựng cạnh và giá vẫn cần đúng luật game. [AStar2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_astar2d.html).

Những ghi chú engine này là hướng ánh xạ API đã đối chiếu tài liệu, chưa phải dự án Godot đã chạy. Không có phép đo frame-time hoặc kiểm chứng collider từ phần JavaScript.

## 9. Hiệu năng: đo cái gì trước khi tối ưu?

### 9.1. Đừng chỉ đếm số ô trên đường cuối cùng

Một đường dài 20 ô có thể cần tìm qua rất nhiều ô để chứng minh không có đường rẻ hơn. Ngược lại, một bản đồ trống dài hơn đôi khi được heuristic hướng khá trực tiếp. Chỉ nhìn `path.length` không cho biết truy vấn nặng hay nhẹ.

Các số liệu nên ghi theo từng loại bản đồ:

| Số liệu | Cho biết gì? | Không cho biết gì? |
|---|---|---|
| `expanded` | Số lần sinh hàng xóm của đỉnh hiện hành | Không phải thời gian CPU |
| `popped` | Số lần lấy phần tử khỏi heap | Bao gồm cả bản ghi stale và goal |
| `stale` | Bản ghi cũ được bỏ | Không tự đồng nghĩa có bug |
| `reopened` | Lần cải thiện đỉnh đã mở rộng | Không bắt buộc phải bằng 0 với h không consistent |
| `peak` | Số bản ghi heap cùng tồn tại lớn nhất | Không bằng tổng bộ nhớ chương trình |
| Tổng thời gian truy vấn | Chi phí thực trên thiết bị/phiên bản đã đo | Không được suy từ số phép toán giả lập |
| Thời gian dựng snapshot | Chi phí chuẩn bị dữ liệu | Không nên giấu ngoài ngân sách khung hình |
| Tỉ lệ FOUND/NO_PATH/BUDGET | Phân bố kết quả theo tải | Không phải chỉ số chất lượng chơi một mình |

Các con số `12965 checks` và `160 compared` của bài chỉ mô tả bộ thử tổng hợp, không là benchmark tốc độ engine. Không thể kết luận “đáp ứng 60 FPS” từ việc Node hoàn thành chương trình trên một máy.

### 9.2. Chi phí của heap và bản ghi trùng

Nếu heuristic consistent trên graph cố định, một đỉnh không cần được mở rộng lại sau khi có giá tốt nhất. Bản cài dùng decrease-key chuẩn thường được phân tích với thời gian `O((V+E)log V)` và bộ nhớ phụ tuyến tính theo số đỉnh.

Ví dụ này dùng **lazy duplicate entries**. Số bản ghi heap có thể theo số cải thiện cạnh, không chỉ số đỉnh. Trong trường hợp không mở lại, có thể diễn đạt biên cho cách triển khai này là `O((V+E)log(E+1))` với frontier có thể dùng `O(E)` bản ghi; graph được lưu riêng còn cần `O(V+E)`. Trên lưới bốn hướng, E bị chặn bởi một hằng số nhân V nên hai cách viết có bậc gần nhau, nhưng vẫn không được bỏ qua hằng số và bộ nhớ thực.

Với heuristic inconsistent và reopening, cùng một đỉnh có thể mở rộng nhiều lần. Không áp máy móc biên “mỗi cạnh chỉ được xử lý một lần”. Bộ đếm thực tế và ngân sách truy vấn khi ấy càng quan trọng.

Tối ưu đúng thứ tự:

1. Kiểm tra có gọi tìm lại không cần thiết ở mỗi frame không.
2. Đo chi phí chuyển đổi dữ liệu và cấp phát ngoài vòng A*.
3. Kiểm tra h có hợp mô hình và đủ mạnh mà vẫn là cận dưới không.
4. Kiểm tra heap, bản ghi stale và số lần reopen.
5. Chỉ sau đó mới cân nhắc pool mảng, đánh dấu thế hệ hoặc một cấu trúc dữ liệu khác.

Không nhân h lên chỉ để ép đường gần đường thẳng hơn rồi vẫn quảng cáo cùng bảo đảm tối ưu. Một biến thể có trọng số heuristic cần hợp đồng chất lượng lời giải riêng.

### 9.3. Chia ngân sách và hàng đợi yêu cầu

Giới hạn `limit` trong ví dụ chỉ kết thúc truy vấn với BUDGET_EXHAUSTED; nó **không lưu trạng thái để tiếp tục**. Muốn tìm kiếm chia frame, bạn phải giữ OPEN, g, parent, snapshot, bộ nhận dạng yêu cầu và h cố định trong suốt công việc.

Một scheduler đơn giản của game có thể:

- Gộp nhiều yêu cầu liên tiếp của cùng tác nhân thành yêu cầu mới nhất.
- Chia tổng ngân sách giữa các yêu cầu đang còn cần.
- Hủy công việc khi goalRevision hoặc sceneEpoch đổi.
- Tránh để một yêu cầu NO_PATH lớn làm mọi tác nhân khác chờ mãi.
- Ghi lại thời gian chờ hàng đợi tách khỏi thời gian chạy thuật toán.

Nếu đặt deadline theo thời gian thực, kết quả trên hai máy có thể dừng ở số mở rộng khác nhau. Nếu cần kiểm thử tái lập, dùng ngân sách thao tác là công cụ hữu ích; điều đó không có nghĩa nó tự giữ frame-time ổn định trên mọi thiết bị.

Không cache BUDGET_EXHAUSTED như một bằng chứng “đích không đến được”. Cache đường thành công cũng phải có khóa đủ chứa mô hình di chuyển, snapshot/chi phí và hai đầu mút tương ứng. Một đường của robot nhỏ không dùng chung vô điều kiện cho xe lớn.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm chứng | Cách sửa và phép thử cụ thể |
|---|---|---|
| Robot định đi xuyên chậu | Ô không có hình nhưng vẫn là đỉnh đi được | Vẽ lớp blocked từ chính snapshot tìm kiếm, không chỉ xem tile art |
| Đi qua đất đắt dù có lối vòng rẻ | Dùng BFS hoặc cộng giá nguồn thay giá đích không nhất quán | So giá đường bốn bước 28 và sáu bước 6 trong ca weighted |
| Dừng ở đường giá cao đầu tiên | Dừng khi goal được sinh | Chạy graph S→G=9, S→A=1, A→G=1 và đòi giá 2 |
| Kết quả sai khi heuristic không consistent | CLOSED chặn mọi cải thiện | Chạy graph reopening trong phần 4 và đòi giá 5, reopen=1 |
| Thứ tự heap bất thường sau cải thiện | Chỉ lưu ID rồi thay khóa bên ngoài heap | Dùng decrease-key đúng hoặc bản ghi bất biến kèm kiểm tra stale |
| Chi phí đúng nhưng đường bị lặp | Parent cập nhật sai hoặc truy ngược không có chặn | Kiểm tra từng cạnh, cấm chu trình và so tổng giá với kết quả |
| Đường giống nhau về giá nhưng test báo sai | Test bắt đúng một hình đường dù chưa cố định tie-break | Tách test tối ưu khỏi test đường xác định; chỉ bắt vector khi đã khóa quy tắc |
| Đích ở mép bản đồ làm văng mảng | Không kiểm tra biên trước khi tính id | Thử x=-1, x=W và tọa độ phân số |
| Ô phía trái gốc bị hiểu thành ô 0 | Dùng phép cắt phần thập phân thay floor | Thử điểm local có x=-0.1 ô và yêu cầu từ chối ngoài biên |
| Tới ô bằng lưới nhưng hình bị lệch | Trộn góc ô, tâm ô, layer local và world | Vẽ nhãn cell id tại tâm và kiểm tra chuỗi đổi tọa độ |
| Báo không có đường sau vài ô tìm | Gộp hết ngân sách với OPEN cạn | Giữ hai trạng thái BUDGET_EXHAUSTED và NO_PATH |
| Đường cũ kéo robot về đích trước | Không kiểm tra request/goal revision | Cố ý cho yêu cầu cũ hoàn thành sau yêu cầu mới và đòi bỏ kết quả cũ |
| Đường vừa tìm bị tường mới chặn | Áp snapshot cũ mà không xác nhận phiên bản | Kiểm tra navRevision trước khi nhận đường, hoặc có chính sách tái xác nhận rõ |
| Hai robot rung qua lại ở hành lang | Nhầm đường toàn cục với phối hợp cục bộ | Chạy test hai robot và thêm luật nhường/chờ độc lập với A* |
| Sửa tile xong mọi trọng số biến mất | Rebuild dữ liệu engine nhưng không nạp lại trạng thái | Kiểm tra trình tự rebuild và readback dữ liệu đi được/chi phí |
| Dữ liệu NaN lan vào hàng đợi | Không kiểm tra kiểu, miền và số tràn | Chặn cấu hình trước tìm kiếm; test h=NaN và g+h vượt safe integer |

Đừng bắt đầu bằng thay heuristic nếu chưa vẽ được dữ liệu graph mà bộ tìm kiếm thực sự nhìn thấy. Một h hợp lệ không thể sửa một cạnh sai hoặc một tọa độ sai.

Khi debug, nên lưu một ca tái hiện nhỏ gồm bản đồ, start, goal, quy tắc nối, trọng số, h và khóa tie-break. Tránh phụ thuộc vào log hàng nghìn dòng của một thế giới đang thay đổi mà không ghi phiên bản snapshot.

## 11. Bài thực hành

Các bài tập dưới đây **độc lập**, không cộng dồn bản đồ hoặc trạng thái của bài trước. Với bài sử dụng `makeGrid/run`, giữ nguyên hợp đồng bốn hướng, giá vào ô, g(start)=0 và heuristic Manhattan theo trọng số nhỏ nhất, trừ khi đề nêu khác.

### Bài 1. Cận dưới và đường vòng tối ưu

Bản đồ ba hàng, năm cột:

```text
.....
.###.
.....
```

Start `(0,1)`, goal `(4,1)`, ô thường giá 1.

Yêu cầu:

- Tính h(start).
- Tìm giá tối ưu và số phần tử trong mảng đường có tính cả start/goal.
- Chứng minh cận dưới đường thật đạt được, không chỉ đưa hình đường.
- Nêu tại sao h thấp hơn giá đường không làm nó mất admissibility.

Đầu ra cần có ba con số và một đoạn lập luận ngắn. Không yêu cầu số lần mở rộng cụ thể.

### Bài 2. So bước đi với trọng số

Bản đồ:

```text
.....
.444.
.....
```

Start `(0,1)`, goal `(4,1)`. Có thể đi qua hàng trên/dưới. Gọi w là trọng số chung của ba ô giữa hàng 1, còn các ô khác giá 1.

Yêu cầu:

1. Với w=4, tính giá tuyến đi thẳng và giá tối ưu.
2. Thay w=2, kết quả có đổi loại tuyến không?
3. Với w=1, kết quả có đổi không?
4. Viết bất đẳng thức giữa `3w+1` và 6 để giải thích ngưỡng, thay vì đoán bằng hình.

Đầu ra gồm bảng ba dòng theo w và một bất đẳng thức. Không sửa h để ưu tiên một tuyến mong muốn.

### Bài 3. Hợp đồng tọa độ và biên âm

Lưới vuông không xoay, không scale thêm, gốc local `(100,-40)`; mỗi ô 32 đơn vị local; bản đồ rộng 8, cao 6. Ô dùng khoảng nửa kín theo mỗi trục: cạnh trái/trên thuộc ô, cạnh phải/dưới thuộc ô tiếp theo.

Yêu cầu:

- Điểm local `(196,24)` thuộc ô nào?
- Tâm ô đó có tọa độ local nào?
- Điểm `(99.9,-40)` có hợp lệ không? Giải thích theo floor.
- Nêu bước còn thiếu nếu đầu vào thật sự là tọa độ global của một layer có transform.

Đây là phép tính tọa độ, không cần chạy A*.

### Bài 4. Mở lại một đỉnh

Dùng đúng graph có hướng:

```text
S -> A: 3
S -> B: 1
B -> A: 1
A -> G: 3
h(S)=0, h(A)=0, h(B)=4, h(G)=0
```

Trong `graphOf`, ánh xạ S=0, A=1, B=2, G=3. Hợp đồng tie-break của code giữ nguyên.

Yêu cầu:

- Lập bảng thứ tự các lần pop hiện hành từ đầu đến goal.
- Ghi g(A) lần đầu và sau cải thiện.
- Ghi đường, chi phí, số reopen và số expanded mà code trả.
- Chỉ ra bất đẳng thức consistent bị vi phạm, đồng thời giải thích h(B) vẫn admissible.

Không trả lời rằng mọi heuristic inconsistent đều không tối ưu.

### Bài 5. Snapshot cũ và kết quả chưa kết luận

Một truy vấn của robot có khóa:

```text
sceneEpoch=4
agentGeneration=7
profileRevision=2
navRevision=12
goalRevision=9
requestId=100
```

Bản đồ revision 12:

```text
.....
.#.#.
.....
```

Start `(0,1)`, goal `(4,1)`. Mọi ô đi được giá 1. Trong lúc tìm, revision 13 đóng thêm ô `(2,0)`, các ô khác giữ nguyên. Áp chính sách bảo thủ: chỉ nhận kết quả nếu toàn bộ khóa yêu cầu và revision hiện tại khớp.

Yêu cầu:

- Kết quả FOUND revision 12 có được nhận không?
- Tìm lại trên revision 13, giá tối ưu là bao nhiêu, qua hàng nào?
- Nếu revision 14 đóng thêm `(2,2)`, còn đường hay không?
- Một truy vấn trên revision 14 dừng vì limit=0 có được báo NO_PATH không?
- Phân biệt kết luận về graph của revision 12 với quyền áp kết quả vào revision 13.

Không giả định chương trình tự kiểm tra revision: hãy mô tả kiểm tra ở tầng tích hợp.

### Bài 6. Khi mở lại cũng không cứu được heuristic sai

Graph có hướng:

```text
S -> A: 1
A -> G: 9
S -> B: 1
B -> G: 2
```

S=0, A=1, B=2, G=3. Thử h `[0,0,20,0]` và sau đó h `[0,0,0,0]`. Mọi dữ liệu khác độc lập với bài 4.

Yêu cầu:

1. Tính đường tối ưu bằng tay.
2. Tính kết quả code có thể trả với mảng h thứ nhất theo đúng thứ tự ưu tiên.
3. Chỉ ra điều kiện nào bị vi phạm.
4. Sửa h và nêu kết quả mong đợi.
5. Giải thích vì sao việc cho reopen không đủ thay cho admissibility.

Mục tiêu là biết giới hạn của bảo đảm, không phải học cách làm một heuristic không hợp lệ trông có vẻ nhanh.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

### Đáp án bài 1

h(start)=4. Một đường tối ưu có 6 cạnh, chi phí 6, mảng đường dài 7 phần tử. Bắt đầu phải rời hàng 1 để vượt cột 1 bị chặn, và cuối cùng phải quay lại hàng 1, nên ngoài bốn bước tăng x cần thêm ít nhất hai bước theo y. Đi hàng trên hoặc dưới đều đạt 6.

h=4 là giá của bài toán nới lỏng bỏ tường, không vượt giá thật 6. Nó không cần trùng giá thật để hợp lệ.

### Đáp án bài 2

| w | Giá đi thẳng `3w+1` | Giá đường vòng | Giá tối ưu | Loại tuyến |
|---|---:|---:|---:|---|
| 4 | 13 | 6 | 6 | Vòng |
| 2 | 7 | 6 | 6 | Vòng |
| 1 | 4 | 6 | 4 | Thẳng |

Đường thẳng rẻ hơn khi `3w+1 < 6`, tức `w < 5/3`. Với trọng số nguyên dương, w=1 thuộc nhánh đó. Khi w=2 hoặc 4, đường vòng rẻ hơn. Nếu mở mô hình sang số thực w=5/3, hai tuyến đồng giá; code hiện tại không nhận giá ô phân số.

Phải cộng ô goal giá 1 và không cộng giá ô start. Viết tuyến thẳng thành `3w+2` là đang trả tiền cho ô start trái với quy ước của đề.

### Đáp án bài 3

`x = floor((196-100)/32) = 3`; `y = floor((24+40)/32) = 2`. Tâm ô là `(100+3.5×32, -40+2.5×32) = (212,40)`.

Điểm `(99.9,-40)` có x ô bằng `floor(-0.1/32)=-1`, y ô bằng 0, nên ngoài biên. Cắt phần thập phân về 0 sẽ gán sai điểm đó vào bản đồ.

Với điểm global, phải đổi vào local của chính layer trước khi dùng công thức hoặc API local-to-map. Nếu layout không vuông thông thường, còn phải dùng phép đổi của layout tương ứng.

### Đáp án bài 4

Các lần pop hiện hành là S, A, B, A, G. Các bản ghi:

| Lần pop | Đỉnh | g | h | f | Kết quả |
|---|---|---:|---:|---:|---|
| 1 | S | 0 | 0 | 0 | Sinh A=3, B=1 |
| 2 | A | 3 | 0 | 3 | Sinh G=6 |
| 3 | B | 1 | 4 | 5 | Cải thiện A thành 2, mở lại |
| 4 | A | 2 | 0 | 2 | Cải thiện G thành 5 |
| 5 | G | 5 | 0 | 5 | Trả FOUND |

Đường `[S,B,A,G]` có giá 5. `reopened=1`; `expanded=4` vì goal được nhận trước bước mở rộng hàng xóm. Bản ghi G giá 6 vẫn còn trong heap khi hàm trả, không cần pop tiếp.

Tính consistent thất bại tại B→A: `h(B)=4 > 1+h(A)=1`. Nhưng chi phí thật từ B đến G là 4 nên h(B)=4 vẫn admissible. Không mở lại A sẽ bỏ mất cơ hội giảm G từ 6 xuống 5.

### Đáp án bài 5

Không nhận kết quả revision 12 khi navRevision hiện tại là 13. Điều này không nói kết quả cũ sai cho graph cũ; chỉ là nó không đủ điều kiện áp vào thế giới hiện tại theo hợp đồng bảo thủ.

Trên revision 13, đường qua hàng dưới y=2 có giá 6: xuống một bước, sang phải bốn bước, lên một bước. Hàng trên bị chặn ở x=2. Trên revision 14, cả hai đường vòng đều bị cắt. Ô giữa `(2,1)` bị cô lập bởi bốn láng giềng chặn, nên không có đường nối hai phía.

Một truy vấn limit=0 dừng chưa mở rộng start phải trả BUDGET_EXHAUSTED, không phải NO_PATH, dù người đọc bằng mắt đã chứng minh không có đường. Bộ tìm kiếm chỉ được trả kết luận mà quá trình của nó đã xác nhận. Muốn kiểm tra NO_PATH bằng chương trình, chạy truy vấn không bị cắt ngân sách để OPEN cạn.

### Đáp án bài 6

Đường tối ưu là S→B→G, giá `1+2=3`.

Với h=[0,0,20,0], sau S, A có f=1 còn B có f=21. A sinh G với g=10 và f=10. G được lấy ra trước B, nên code trả giá 10 qua A. mảng h này hợp kiểu số nhưng h(B)=20 lớn hơn chi phí thật 2, vi phạm admissibility.

Đặt h=0 cho cả bốn đỉnh, B được xem xét trước khi G giá 10 được chấp nhận; nó cải thiện G thành 3. Kết quả là đường tối ưu giá 3.

Reopening chỉ giúp khi đỉnh đã mở rộng được phát hiện có g tốt hơn trong khi tìm kiếm còn tiếp tục. Nó không tạo phép chứng minh còn thiếu khi một h đánh giá quá cao đã đẩy nhánh tối ưu về sau goal đắt. Vì vậy, sửa cấu trúc OPEN/CLOSED không thể thay cho việc chọn h có cận dưới đúng.

</details>

## 12. Câu hỏi tự kiểm tra

Hãy giải thích bằng lời hoặc dựng một ca nhỏ cho từng câu:

1. Vì sao Manhattan=6 trong bản đồ nhà kính không buộc đường cuối có sáu bước?
2. Nếu hai đường có cùng giá tối ưu nhưng khác số góc rẽ, A* trong bài có tối ưu số góc rẽ không? Bạn phải đổi trạng thái/giá thế nào nếu muốn đưa tiêu chí đó vào bài toán?
3. Điều gì khác nhau giữa một đỉnh có nhiều bản ghi OPEN và một đỉnh thực sự được mở rộng lại?
4. Tại sao “đã thấy goal” yếu hơn “đã pop bản ghi goal hiện hành theo ưu tiên nhỏ nhất”?
5. Vì sao một h hợp lệ trên graph không có dịch chuyển đặc biệt có thể không hợp lệ sau khi thêm một cạnh đi xa giá rẻ?
6. Nếu navRevision thay đổi chỉ vì một tuyến khác rẻ hơn, đường cũ có thể vẫn đi được nhưng mất tính chất nào?
7. Vì sao hai tác nhân có hai đường riêng hợp lệ vẫn có thể đứng chặn nhau trong một hành lang?
8. Bộ kiểm thử Node đã chứng minh được gì, và còn những gì phải đo/quan sát trong engine?

Một lời giải thích tốt phải nhắc đúng **mô hình**, **thời điểm xác nhận** và **phạm vi bảo đảm**. Chẳng hạn, muốn tối ưu số góc rẽ thì chỉ dựa vào `(x,y)` có thể thiếu hướng đi trước đó; đổi tie-break không tự biến nó thành một mục tiêu chi phí đã được chứng minh. Với bài toán đa tiêu chí, hãy xác định cách so sánh hoặc lượng hóa trước khi sửa thuật toán.

Ở lần tích hợp đầu tiên, nên giữ một bộ ca cố định gồm: bản đồ trống, đường vòng, địa hình đắt, đích bị chặn, không liên thông, cùng một ô, hết ngân sách và kết quả về muộn. Chỉ sau khi nhìn thấy dữ liệu ô và chuyển động thật khớp nhau mới tăng kích thước hoặc số tác nhân.

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

1. **Manhattan là cận dưới khi bỏ tường, không phải chiều dài đường đã tìm.** Chênh lệch x là 6 nên cần ít nhất sáu bước ngang; dải chậu buộc rời hàng hiện tại hai bước rồi quay lại hai bước, làm đường hợp lệ ngắn nhất thành 10. Ước lượng thấp hơn giá thật vẫn admissible.
2. **Không tự tối ưu số góc rẽ.** Code chỉ cộng giá cạnh đã định nghĩa; tie-break f/h/id không phải một chứng minh về số lần đổi hướng. Nếu cần đưa góc rẽ vào mục tiêu, có thể mở rộng trạng thái thành ô cùng hướng trước đó và định nghĩa phí rẽ, hoặc so sánh cặp chi phí theo thứ tự rõ ràng; sau đó phải kiểm tra lại heuristic theo mô hình mới.
3. **Nhiều bản ghi OPEN có thể chỉ là dữ liệu cũ chờ bỏ.** Mỗi lần cải thiện g thêm một bản ghi bất biến; bản ghi g cũ bị kiểm tra stale khi pop. Reopening xảy ra khi một đỉnh đã mở rộng được cải thiện rồi có cơ hội mở rộng lại, nên đó là công việc sinh hàng xóm thực sự có thể lặp, không phải chỉ heap chứa hai bản ghi.
4. **Sinh goal chưa loại trừ nhánh rẻ hơn còn trong OPEN.** Graph S→G=9, S→A=1, A→G=1 cho thấy dừng khi sinh sẽ nhận giá 9. Pop bản ghi goal hiện hành theo ưu tiên nhỏ nhất, với heuristic admissible và cập nhật/reopening đúng, mới cho phép nhận giá tối ưu 2 trong ca này.
5. **Một cạnh đi xa giá rẻ thay đổi cận dưới của bài toán.** Công thức khoảng cách nhân giá bước có thể đòi nhiều bước thường, trong khi cạnh mới hoàn thành quãng đó với giá thấp hơn h. Phải chứng minh lại cận dưới trên graph đã thêm cạnh; nếu chưa chứng minh được, h=0 là lựa chọn bảo thủ trong miền chi phí dương của bài.
6. **Có thể mất tính tối ưu dù chưa mất khả năng đi được.** Kiểm tra các ô trên đường cũ chưa bị chặn chỉ xác nhận một phần tính hợp lệ của chính đường ấy; nó không xét tuyến khác vừa rẻ đi. Muốn giữ nhãn tối ưu phải tìm lại hoặc có lập luận cập nhật riêng, còn chính sách bảo thủ của bài từ chối kết quả khác navRevision.
7. **Hai lời giải tĩnh không phải một lịch phối hợp.** Mỗi graph riêng có thể cho một tuyến hợp lệ, nhưng hai robot gặp nhau ở hành lang không có quy tắc nhường/chờ hay quyền chiếm ô theo thời gian. Local avoidance hoặc điều phối hành lang cần hợp đồng và kiểm thử riêng; sửa heuristic hoặc tìm lại liên tục không bảo đảm hết kẹt.
8. **Node xác nhận những ca số học đã chạy, không xác nhận một trò chơi hoàn chỉnh.** Bộ thử kiểm tra cạnh, tổng giá, đường, trạng thái, reopening/stale và so với oracle trên 160 bản đồ cố định; các kết quả đó không phải chứng minh toàn miền hay benchmark. Trong engine còn phải kiểm tra đổi tọa độ, dấu chân/collider, waypoint và motor, áp/hủy kết quả theo phiên bản, tương tác nhiều tác nhân, chi phí CPU/bộ nhớ thực trên thiết bị mục tiêu và hành vi hiển thị.

</details>

## 13. Checklist nghiệm thu

- [ ] Ghi rõ miền chỉ số, quy tắc nối bốn hướng và chi phí vào ô; bộ thử không cộng phí cho ô start.
- [ ] Từ chối bản đồ sai chiều rộng, token lạ, tọa độ ngoài biên/phân số và dữ liệu chi phí không đúng miền.
- [ ] Xác nhận dữ liệu đi được phù hợp profile tác nhân; không dùng một graph điểm như bằng chứng collider đã an toàn.
- [ ] Chứng minh h là cận dưới cho mô hình hiện tại và h(goal)=0; kiểm tra lại khi đổi trọng số, cạnh chéo hoặc cạnh đặc biệt.
- [ ] Kiểm thử goal được nhận khi pop bản ghi hiện hành, không phải ngay khi sinh từ hàng xóm.
- [ ] Chạy ca cải thiện g, bản ghi stale và admissible-inconsistent; thu được chi phí/reopen đúng như kết quả mẫu.
- [ ] Phân biệt FOUND, BLOCKED_ENDPOINT, NO_PATH và BUDGET_EXHAUSTED; ca cùng ô hợp lệ trả đường một phần tử, giá 0.
- [ ] Dựng lại từng cạnh và cộng chi phí để đối chiếu kết quả, không chỉ so chiều dài hoặc một hình đường mong muốn.
- [ ] Tái lập hai case nhà kính và so oracle trên bộ bản đồ cố định; lưu dữ kiện đầu vào khi một ca thất bại.
- [ ] Tầng tích hợp kiểm tra đầy đủ khóa yêu cầu, navRevision và chính sách start thay đổi trước khi giao đường cho follower.
- [ ] Giữ riêng nhiệm vụ tìm đường, theo đường, motor/physics và phối hợp nhiều tác nhân; có ca hai robot gặp nhau ở hành lang.
- [ ] Báo riêng số thao tác tổng hợp và thời gian/bộ nhớ đo trong engine; không suy FPS hay bảo đảm trải nghiệm từ số checks của Node.

## 14. Tài liệu tham khảo

Các liên kết sau đã được đối chiếu khi soạn bài. Chọn đúng phiên bản engine của dự án; ví dụ, dữ kiện nhà kính, graph phản ví dụ, chương trình và bài tập là nội dung minh họa tự xây dựng, không phải benchmark hoặc bản sao hệ thống của các nguồn.

1. [Hart, Nilsson và Raphael: A Formal Basis for the Heuristic Determination of Minimum Cost Paths](https://ai.stanford.edu/~nilsson/OnlinePubs-Nils/PublishedPapers/astar.pdf). Nguồn gốc lý thuyết A*.
2. [Zhang và cộng sự, IJCAI 2009: A* Search with Inconsistent Heuristics](https://ijcai.org/proceedings/2009/111). Phân tích mở rộng lặp khi h không consistent.
3. [Godot 4.5: AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html). API lưới, heuristic và trọng số.
4. [Godot 4.5: AStar2D](https://docs.godotengine.org/en/4.5/classes/class_astar2d.html). API graph 2D tường minh.
5. [Godot 4.5: TileMapLayer](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html). Tọa độ ô và không gian local.
6. [Godot 4.5: Using NavigationAgents](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_using_navigationagents.html). Phân biệt đường, theo đường và avoidance.
