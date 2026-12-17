# Duyệt các trạng thái vị trí và chìa khóa để tìm màn không thể hoàn thành

> **Trọng tâm bài học:** Kiểm tra màn giải đố bằng trạng thái vị trí × tập chìa khóa để phân biệt có một đường thắng với việc mọi lựa chọn tới được còn cách hoàn thành. **Nguyên tắc cốt lõi:** Chỉ kết luận mắc kẹt bằng duyệt ngược trên đồ thị trạng thái đã mở rộng đầy đủ; khi cap từ chối công việc tiếp theo, giữ witness đã xác nhận nhưng trả UNKNOWN cho yêu cầu chưa đủ bằng chứng.

## Mục tiêu học tập

1. Biểu diễn tình huống chơi bằng vị trí và tập chìa khóa, thay vì chỉ dùng vị trí.
2. Định nghĩa chính xác điều kiện qua cổng, thời điểm nhặt vật phẩm và điều kiện kết thúc.
3. Duyệt thuận để tìm đường thắng và lưu một đường dẫn tới phản ví dụ.
4. Duyệt ngược từ thắng để tìm trạng thái tới được nhưng không còn cách hoàn thành.
5. Trả kết quả chưa biết khi hết ngân sách, không báo nhầm thành đạt hoặc không thể thắng.
6. Giữ snapshot, phiên bản luật và đường chẩn đoán đủ để tái hiện một màn sinh bị lỗi.

Một sơ đồ phòng có đường nối từ điểm xuất phát tới lối ra chưa đủ để kết luận màn chơi hoàn thành được. Cửa trên đường đó có thể cần chìa khóa nằm ở phía bên kia. Ngay cả khi tìm được một lượt chơi thắng, người chơi vẫn có thể rẽ vào nhánh một chiều với bộ vật phẩm khác và không còn cách tiếp tục.

Bài này xây một bộ kiểm tra cho **trò chơi giải đố ảo**, dùng robot làm vườn, phòng nhà kính và thẻ mở cổng giả lập. Bộ sinh tạo dữ liệu; validator xét dữ liệu theo luật; engine thể hiện và thực thi. Một chứng minh trên mô hình rời rạc không xác nhận rằng nhân vật thật sự đi lọt cửa trong bản build, nhìn thấy chìa khóa hay hiểu được gợi ý.

## 1. Bối cảnh và kiến thức đầu vào

Bạn cần biết mảng, đối tượng, tập hợp, hàng đợi và đồ thị có hướng. Chương trình dùng JavaScript chạy bằng Node.js, không cần package ngoài hay engine. Mọi kiểm thử là trên dữ liệu tổng hợp, không phải chơi thử với người dùng.

**Nguyên tắc:** chỉ gộp hai tình huống thành một trạng thái nếu chúng cho cùng những lựa chọn tương lai trong phạm vi luật đang kiểm tra. Cùng đứng trước một cổng nhưng mang chìa khóa khác nhau thường không phải cùng trạng thái.

## 2. Hai câu hỏi khác nhau về một màn chơi

### 2.1. Có ít nhất một đường thắng từ đầu?

Gọi trạng thái ban đầu là \(s_0\), tập trạng thái thắng là \(W\). Câu hỏi tồn tại là:

\[
\exists \text{ đường từ } s_0 \text{ tới } W?
\]

Nếu có, trả lại một **đường chứng minh**, thường gọi là witness. Nó cho tác giả một chuỗi bước cụ thể để kiểm tra trong mô hình rồi xác nhận riêng trong engine.

Nếu duyệt đầy đủ mà không có trạng thái thắng, kết luận không có đường thắng trong mô hình. Nếu tìm kiếm bị dừng sớm, “chưa tìm thấy” chưa phải “không tồn tại”.

Nghiên cứu Sturgeon-MKIII trình bày việc sinh đồng thời màn chơi và một lượt chơi mẫu thể hiện tính hoàn thành được. Đó là một ví dụ về giá trị của witness. Bài hiện tại xét thêm câu hỏi hồi phục sau các lựa chọn khác, không suy kết luận ấy từ một lượt chơi mẫu. [Nghiên cứu gốc](https://pcgworkshop.com/archive/cooper2023sturgeon.pdf).

### 2.2. Mọi trạng thái tới được còn ít nhất một cách thắng?

Gọi \(R\) là tập trạng thái tới được từ \(s_0\). Yêu cầu mạnh hơn của nhà kính là:

\[
\forall s \in R,\quad \exists \text{ đường từ } s \text{ tới } W?
\]

Một trạng thái trong \(R\) nhưng không có đường tới thắng là một **trạng thái mắc kẹt về khả năng hoàn thành**. Bài dùng “mắc kẹt” theo đúng nghĩa này.

Hai lượng từ có ý nghĩa khác nhau:

- “Mọi trạng thái” xét tất cả lựa chọn được luật cho phép trước khi lượt kết thúc.
- “Có một cách thắng” không yêu cầu người chơi phải chọn cách đó.

Người chơi vẫn có thể đi vòng mãi dù lối ra ở gần. “Từ mọi trạng thái còn đường thắng” không phải “mọi chuỗi thao tác đều bắt buộc kết thúc”. Muốn bảo đảm kết thúc bất kể hành vi cần đặc tả khác, thường còn phải nêu giả định công bằng và tác nhân nào điều khiển từng lựa chọn.

### 2.3. Bảng diễn giải kết quả

| Tình huống | Có witness? | Có trạng thái mắc kẹt tới được? | Kết luận |
|---|---:|---:|---|
| Không có đường thắng sau duyệt đầy đủ | Không | Có, gồm trạng thái đầu | Màn không hoàn thành được theo luật |
| Có đường thắng nhưng có nhánh một chiều sai vật phẩm | Có | Có | Qua câu hỏi tồn tại, không qua yêu cầu hồi phục |
| Mọi trạng thái tới được đều có đường tới thắng | Có | Không | Qua yêu cầu hồi phục của mô hình |
| Chạm giới hạn trước khi duyệt hết | Có thể đã có hoặc chưa có | Chưa được kết luận bằng loại trừ | Một phần kết quả là chưa biết |

Một số thể loại cố ý có thất bại không thể hồi phục. Validator không quyết định thay nhà thiết kế. Nó làm lộ hợp đồng. Ở đây ta chọn một màn giải đố thân thiện: không để một lựa chọn hợp lệ, chưa kết thúc lượt, làm mất mọi cách hoàn thành mà không có cơ chế hồi phục được định nghĩa.

“Có nút bắt đầu lại” cũng là một lựa chọn thiết kế cần nói rõ. Nếu yêu cầu không buộc người chơi bỏ cả lượt để sửa một nhánh rẽ, thì restart toàn màn không tự làm yêu cầu đó đạt.

## 3. Định nghĩa trạng thái và luật chuyển

### 3.1. Vị trí nhân với tập chìa khóa

Một trạng thái của bài là:

\[
s=(p,m)
\]

- \(p\): vị trí/phòng.
- \(m\): tập loại chìa khóa vĩnh viễn đã nhặt.

Để nén tập nhỏ, mỗi loại chìa khóa được gán một bit. Với thứ tự chuẩn `blue, green`:

| Tập chìa khóa | Nhị phân | Giá trị |
|---|---:|---:|
| Rỗng | `00` | 0 |
| Chỉ blue | `01` | 1 |
| Chỉ green | `10` | 2 |
| Cả hai | `11` | 3 |

Bit không phản ánh thứ tự nhặt. Danh sách tên được sắp xếp khi biên dịch; đường báo cáo dùng tên để con người không phải suy từ mặt nạ số.

Hai tập `{blue}` và `{green}` cùng có một chìa khóa nhưng không có quyền đi qua các cổng như nhau. Chỉ lưu số lượng chìa khóa làm mất thông tin. Chỉ lưu tổng điểm hay số vật phẩm cũng không thay thế được tập quyền mà guard thực sự đọc.

### 3.2. Luật chìa khóa của chương trình

Chương trình bên dưới dùng hợp đồng cố định:

- Mỗi loại chìa khóa là một cờ có/không.
- Nhặt tự động khi vào vị trí chứa chìa khóa.
- Nhặt lại không tạo bản sao và không làm mất loại khác.
- Qua cổng không tiêu hao chìa khóa.
- Cổng không có cờ mở vĩnh viễn độc lập với tập chìa khóa.
- Không thể bỏ, đổi màu hoặc chuyển chìa khóa cho tác nhân khác.
- Không có vật phẩm bắt buộc ngoài các chìa khóa đã khai báo.

Để đi cạnh \(p \rightarrow q\), dùng mặt nạ **ở nguồn**:

\[
(m \mathbin{\&} need)=need
\]

Nếu điều kiện đúng, trạng thái sau khi tới là:

\[
(q,\ m \mathbin{|} grant[q])
\]

Cổng cần chìa khóa xanh nhưng chìa khóa nằm ở đích không được dùng chìa khóa tương lai để cho qua cổng. Thứ tự “kiểm tra guard trước, thêm grant sau” là luật gameplay, không chỉ một chi tiết lập trình.

Nếu runtime có cách tương tác lấy vật phẩm qua một cửa sổ từ phía trước, đó là một hành động khác phải được mô tả riêng. Không sửa ngầm thứ tự này để hợp thức hóa một bố trí sai.

### 3.3. Chuẩn hóa trạng thái đầu và điều kiện thắng

Nếu vị trí đầu có chìa khóa tự nhặt, cấp nó trước khi đưa state đầu vào hàng đợi. Nếu không, validator sinh ra state không tồn tại trong runtime.

Thắng là ở đúng `goal.at` và có đủ `goal.requires`. Tên phòng `E` không tự làm lượt thắng. Nếu đang ở `E` nhưng thiếu điều kiện, state đó vẫn được mở rộng như state bình thường theo luật bài.

Khi đạt điều kiện thắng, lượt kết thúc: không mở rộng cạnh ra nữa. Nếu trò chơi cho chạm lối ra rồi chờ nút xác nhận, cần trạng thái hoặc hành động xác nhận riêng. Một tối ưu dừng mở rộng terminal chỉ đúng nếu thật sự có hợp đồng terminal.

Tương tự, nhãn “checkpoint” không tự thêm hành động reset, không tự trả chìa khóa và không tự thắng. Phải biết reset về đâu, giữ gì và xóa gì trước khi mô hình hóa nó.

### 3.4. Biến nào không cần có trong state?

Màu hoa, animation, vị trí HUD và lịch sử đã nhìn thấy phòng không cần nằm trong state nếu luật không đọc chúng để quyết định hành động hay mục tiêu. Seed cũng không cần nếu bố cục đã được sinh cố định, không còn bước ngẫu nhiên trong gameplay.

Nhưng khi thêm một cửa mở sau 10 bước, số bước hoặc pha thời gian trở nên quan trọng. Khi thêm một cầu chỉ dùng một lần, cần nhớ nó đã dùng chưa. Khi có thùng di chuyển chắn đường, vị trí thùng ảnh hưởng tương lai.

Không chọn state bằng thói quen “mọi bài khóa cửa đều chỉ cần mask”. Hãy viết các guard và update trước, rồi hỏi mọi dữ liệu chúng đọc có nằm trong state hoặc snapshot bất biến không.

## 4. Vì sao chỉ đánh dấu vị trí đã thăm sẽ sai?

Giả sử `S ↔ K`, vào `K` nhặt thẻ xanh, `S → E` cần thẻ xanh.

Lần đầu ở `S` chưa có thẻ. Sau `S → K → S`, robot vẫn đứng ở `S` nhưng có quyền mới. Nếu `visited` chỉ chứa `S`, lần quay lại bị loại; validator có thể kết luận không tới được `E` dù đường hợp lệ tồn tại.

Phải phân biệt `(S,0)` và `(S,1)`.

Mã state trong bài là:

\[
code=index(p)\times 2^k+mask
\]

Với \(0 \le mask < 2^k\), cách mã hóa này không trùng giữa các cặp. Chương trình giới hạn 512 vị trí và 12 loại chìa khóa; phép nhân vị trí dùng số nguyên an toàn, không ghép toàn bộ bằng dịch bit.

JavaScript có giới hạn biểu diễn bitwise. Không tăng lên 40 loại chìa khóa rồi tiếp tục dùng `1 << i` như không có gì thay đổi. Cần đổi biểu diễn và kiểm thử lại serialization, so sánh tập và cap. [ECMAScript Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger).

### 4.1. Không dùng nhiều chìa khóa hơn để xóa state ít chìa khóa hơn

Với đúng luật chìa khóa vĩnh viễn, không có điều kiện “phải không mang chìa khóa”, thêm chìa khóa không làm mất cạnh đang đi được. Tính đơn điệu này có thể giúp một số tối ưu cho **câu hỏi tồn tại**.

Nhưng yêu cầu bài còn giữ **tất cả state tới được** để tìm mắc kẹt. Có `C1` thắng được không có nghĩa `C0` cũng thắng được. Loại state ít chìa hơn có thể xóa chính phản ví dụ cần thấy.

Vì vậy code giữ mọi cặp chính xác, không cắt tỉa theo quan hệ tập con. Tối ưu sau này phải chứng minh bảo toàn từng trường công bố: `canWin`, `strandedCount`, đường lỗi và khả năng phục hồi checkpoint, không chỉ một Boolean tiện lợi.

### 4.2. Đường ít bước tới phòng không thay mọi đường có vật phẩm khác

BFS tìm đường ít cạnh tới một state cụ thể, không phải quyền xóa mọi state khác cùng phòng. Nếu bước đi tiêu hao năng lượng, ngay cả state cùng vị trí/cùng chìa khóa có thể còn năng lượng khác nhau; lúc đó mô hình hiện tại không còn đủ.

Tương tự, số chìa khóa không thay loại chìa khóa. Chỉ được gộp khi đã chứng minh quan hệ tương đương đối với luật tương lai, không vì làm queue ngắn hơn.

## 5. Duyệt thuận: tìm witness và giữ quan hệ chuyển

BFS ở đây có các bước:

1. Chuẩn hóa state đầu, đưa vào queue và tập đã gặp.
2. Lấy state tiếp theo theo FIFO.
3. Nếu đã thắng, không mở rộng.
4. Với mỗi cạnh nguồn, kiểm tra guard bằng mask hiện tại.
5. Tính state đích sau khi thêm grant.
6. Với state mới, lưu cha và thêm vào queue.
7. Với mọi cạnh hợp lệ đã xét, kể cả cạnh tới state cũ, lưu cạnh ngược.

BFS trên đồ thị không trọng số hỗ trợ đường ít cạnh. Phần mở rộng trong bài là xây đỉnh thành vị trí × vật phẩm và dùng đồ thị đó cho phân tích hồi phục. [MIT 6.006, bài giảng BFS](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/resources/lecture-13-breadth-first-search-bfs/).

### 5.1. Cây cha và đồ thị ngược không cùng công dụng

`parent[next]` chỉ gán khi phát hiện state lần đầu. Nó đủ tạo:

- Một witness từ đầu.
- Một tiền tố tới state mắc kẹt.
- Một đường chẩn đoán ổn định theo thứ tự duyệt.

Nhưng một state có thể có nhiều cạnh vào. Cạnh không thuộc cây cha vẫn có thể là đường cứu một nhánh. Nếu phân tích ngược chỉ dùng cây, ta có thể báo mắc kẹt giả.

Vì vậy `reverse[next]` giữ mọi nguồn tạo chuyển hợp lệ, không chỉ cạnh phát hiện mới. Cạnh về state đã thấy cũng cần được lưu.

### 5.2. Vì sao không dừng ngay ở witness đầu?

Vì một đường thắng chưa xét hết các lựa chọn khác. Queue vẫn phải được xử lý tới hết để phân loại hồi phục.

Witness đầu tiên được giữ ngay khi phát hiện. Nếu sau đó hết ngân sách, `canWin=true` vẫn có bằng chứng. Nhưng `allRecoverable` phải chưa biết. Tách ba trường `canWin`, `allRecoverable`, `complete` tránh việc nhét nhiều mức bảo đảm khác nhau vào cờ `valid`.

Nếu mỗi cạnh có thời lượng khác nhau, witness BFS vẫn là đường hợp lệ nhưng không tối ưu theo giây. Muốn tối thiểu hóa một chi phí không âm, chọn thuật toán chi phí phù hợp; không gọi số cạnh là thời gian thực đo được.

### 5.3. Thứ tự ổn định giúp regression, không tạo đáp án duy nhất

Tên vị trí, tên chìa khóa và cạnh được chuẩn hóa theo thứ tự. Đảo mảng đầu vào nhưng không đổi nghĩa thì identity và kết quả không đổi.

Có thể có nhiều witness ngắn bằng nhau. Chương trình chọn một theo thứ tự của nó, không khẳng định đó là cách chơi thú vị nhất, dễ hiểu nhất hay rẻ nhất theo mọi tiêu chí.

## 6. Duyệt ngược: phân loại state không còn đường thắng

Sau khi duyệt thuận hoàn tất:

- \(R\): tập state tới được.
- \(W_R\): các state thắng trong \(R\).
- \(B\): các state có đường tới \(W_R\).

Để tính \(B\), khởi tạo queue ngược bằng tất cả state thắng, rồi lần theo các cạnh ngược cho tới khi hết queue.

\[
Stranded=R\setminus B
\]

Nếu không có state thắng, queue ngược rỗng; mọi state tới được đều mắc kẹt, gồm cả đầu. Đó là kết quả đúng.

### 6.1. Lập luận tính đúng và điều kiện cần

Mỗi state được lan ngược từ thắng có một cạnh thuận tới state đã biết hoàn thành được. Lưu cạnh kế tiếp sẽ tạo một hậu tố cụ thể tới thắng.

Ngược lại, nếu một state có một đường thuận tới thắng, đọc ngược chuỗi ấy sẽ đưa nó vào tập được đánh dấu. Vì thế phần còn lại không có đường thắng **trong đồ thị hoàn chỉnh**.

Điều kiện in đậm là bắt buộc. Một cạnh ra chưa được mở rộng do cap có thể dẫn tới lối ra. Không được dùng phần bù của đồ thị thiếu như một chứng minh không tồn tại.

### 6.2. Không phải cứ có cạnh ra là không mắc kẹt

`A ↔ B` nhưng không có đường từ vòng này tới `E`: mỗi đỉnh đều có cạnh ra, vẫn không thể thắng. Đếm dead end theo out-degree sẽ bỏ sót.

Nếu thêm `B → E`, không còn state mắc kẹt theo định nghĩa bài, dù người chơi vẫn có thể đi vòng. Phân biệt không có đường hoàn thành với không chịu chọn đường hoàn thành giúp báo cáo đúng và tránh “sửa” sai loại vấn đề.

### 6.3. Cạnh ngược không phải hành động đảo thời gian

Chuyển thật `(F,0) → (K,1)` tạo một quan hệ ngược dùng trong phân tích từ `(K,1)` về `(F,0)`. Nó không cấp cho gameplay hành động làm mất chìa khóa rồi trở về quá khứ.

Đường hồi phục xuất cho tác giả phải được đọc theo cạnh thuận của mô hình gốc. Chỉ quá trình tính tập tiền trạng thái dùng đồ thị ngược.

## 7. Ví dụ hoàn chỉnh: nhà kính sáu vị trí có witness và vẫn có softlock

**Đầu vào của sản phẩm mẫu:** hai snapshot `garden(false)` và `garden(true)`, cùng luật `pk-state-v1`, start S không có key, goal E terminal và cap mặc định; chúng chỉ khác cạnh hồi phục C→F. **Đầu ra bàn giao:** chương trình độc lập ở mục 8, báo cáo JSON ở mục 8.1, witness được replay, prefix tới C0 và kết quả trước/sau sửa. Bản gốc phải ghi `complete=true`, `canWin=true`, `allRecoverable=false`, `strandedCount=1`; bản sửa giữ `reached=9` và đưa `allRecoverable=true`, `strandedCount=0`. Ca cap phải giữ các trường chưa biết là `null`, không đổi chúng thành 0.

### 7.1. Dữ kiện

| Mã | Vai trò |
|---|---|
| S | Điểm xuất phát |
| F | Ngã rẽ |
| K | Nhặt tự động thẻ xanh vĩnh viễn |
| C | Sàn một chiều xuống khu checkpoint |
| G | Phòng sau cổng cần thẻ xanh |
| E | Lối ra terminal |

Kết nối:

- `S ↔ F`.
- `F ↔ K`.
- `F → C`, không có đường về.
- `C → G` cần thẻ xanh.
- `G → E`.

Không có reset, dịch chuyển, trao vật phẩm hoặc cổng tự mở theo thời gian. Tên checkpoint ở `C` không bổ sung luật nào.

Witness:

`S0 → F0 → K1 → F1 → C1 → G1 → E1`.

Tiền tố làm mất khả năng thắng:

`S0 → F0 → C0`.

0/1 chỉ chưa có/có thẻ xanh, không phải số lần vào phòng.

### 7.2. Các state tới được

Tập state là:

`S0, F0, C0, K1, F1, C1, S1, G1, E1`.

Có 9 state, không phải 6 vị trí. Không có `K0` vì vào là nhận chìa khóa. Không có `G0` vì cạnh tới G đòi chìa khóa. Cận lý thuyết là \(6\times2=12\), nhưng không phải mọi phần tử đều tới được.

Chỉ `C0` mắc kẹt. `C1` vẫn thắng được. Đây là phản ví dụ trực tiếp cho việc xóa state ít chìa hơn khi đã thấy state nhiều chìa hơn cùng vị trí.

### 7.3. Bản sửa

Thêm đúng cạnh `C → F`.

Từ `C0` có đường:

`C0 → F0 → K1 → F1 → C1 → G1 → E1`.

Số state tới được vẫn 9; số mắc kẹt giảm từ 1 xuống 0. Số đỉnh bằng nhau không nói được hai đồ thị có cùng tính chất.

Một biển “hãy lấy thẻ trước” không đổi luật, nên không đổi kết quả validator. Nó có thể làm người chơi ít chọn nhánh sai hơn nhưng không xóa lựa chọn ấy.

Nếu thay bằng reset, phải định nghĩa reset trả về đâu và giữ gì. Reset về `C0` không sửa được lỗi; reset về `S0` có thể tạo đường hồi phục nhưng thay đổi chi phí chơi lại. Không có điều gì trong chữ “checkpoint” tự quyết định các chi tiết đó.

### 7.4. Các lựa chọn thiết kế của lời giải

**Giữ hướng cạnh:** một cạnh một chiều có thể gây lỗi dù sơ đồ phòng trông vẫn nối liền.

**Nhặt trong transition:** không cấp cùng lúc mọi chìa khóa nhìn thấy trên một vùng flood-fill.

**Tiếp tục sau witness:** cần xét nhánh `C0`, không chỉ dừng ở đường đẹp qua `K1`.

**Trả prefix phản ví dụ:** tác giả nhận `S0 → F0 → C0` để tái hiện, không chỉ “có một lỗi”.

Ngoại lệ được xử lý riêng: schema sai bị từ chối; đầu đã thắng có witness một state; không có đường chỉ được xác nhận sau duyệt đủ; cap cho kết quả chưa biết.

## 8. Ví dụ chạy được bằng JavaScript

Chép nguyên khối vào file JavaScript của dự án học tập và chạy bằng Node.js hiện đại có `node:assert/strict` và `Array.prototype.at`. Không cần cài package.

Hợp đồng:

- `version` là `pk-state-v1`.
- ID ASCII bắt đầu bằng chữ, còn lại là chữ/số/underscore, tối đa 24 ký tự.
- Tối đa 512 vị trí, 12 loại chìa khóa, 4096 cạnh.
- Các mảng `grants`, `requires` và `initialKeys` bắt buộc có mặt, kể cả rỗng.
- Từ chối ID trùng, tham chiếu thiếu, loại chìa khóa chưa khai báo, trường thừa và mảng thưa.
- `compile` lấy dữ liệu riêng; sửa object gốc không đổi cuộc phân tích.
- `identity` là chuỗi chuẩn hóa riêng của schema bài học, không phải hash bảo mật hay một chuẩn canonical JSON phổ quát.
- `replay` dùng dạng đường chuẩn mà chương trình xuất: thuộc tính `at` rồi `keys` đã sắp xếp. Nó không phải parser nhận mọi cách viết JSON tương đương.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, note) { checks++; assert.ok(value, note); }
function eq(a, b, note) { checks++; assert.deepEqual(a, b, note); }
function bad(fn) { checks++; assert.throws(fn); }

function record(x, allowed, label) {
  if (!x || typeof x !== "object" || Array.isArray(x) ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(x))) {
    throw new TypeError(label + ": object required");
  }
  for (const key of Object.keys(x)) {
    if (!allowed.includes(key)) throw new TypeError(label + ": unknown " + key);
  }
}
function list(x, max, label) {
  if (!Array.isArray(x) || x.length > max) throw new TypeError(label + ": array");
  for (let i = 0; i < x.length; i++) {
    if (!Object.hasOwn(x, i)) throw new TypeError(label + ": sparse array");
  }
  return x;
}
function name(x, label) {
  if (typeof x !== "string" || !/^[A-Za-z][A-Za-z0-9_]{0,23}$/.test(x)) {
    throw new TypeError(label + ": invalid id");
  }
  return x;
}
function uniqueNames(x, max, label) {
  const out = list(x, max, label).map(v => name(v, label));
  if (new Set(out).size !== out.length) throw new TypeError(label + ": duplicate");
  return out.sort();
}
function positive(x, ceiling, label) {
  if (!Number.isSafeInteger(x) || x < 1 || x > ceiling) {
    throw new RangeError(label);
  }
  return x;
}
function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

function compile(raw) {
  record(raw, ["version", "keys", "nodes", "edges", "start",
               "initialKeys", "goal"], "level");
  if (raw.version !== "pk-state-v1") throw new TypeError("unsupported version");
  const keys = uniqueNames(raw.keys, 12, "keys");
  const bit = new Map(keys.map((k, i) => [k, 1 << i]));
  const maskOf = (xs, label) => {
    const names = uniqueNames(xs, keys.length, label);
    let mask = 0;
    for (const k of names) {
      if (!bit.has(k)) throw new TypeError(label + ": undeclared " + k);
      mask |= bit.get(k);
    }
    return mask;
  };
  const nodes = list(raw.nodes, 512, "nodes").map(n => {
    record(n, ["id", "grants"], "node");
    return { id: name(n.id, "node id"), grant: maskOf(n.grants, "grants") };
  }).sort((a, b) => cmp(a.id, b.id));
  if (!nodes.length || new Set(nodes.map(n => n.id)).size !== nodes.length) {
    throw new TypeError("empty or duplicate nodes");
  }
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const find = (id, label) => {
    name(id, label);
    if (!index.has(id)) throw new TypeError(label + ": absent " + id);
    return index.get(id);
  };
  const start = find(raw.start, "start");
  const initial = maskOf(raw.initialKeys, "initialKeys") | nodes[start].grant;
  record(raw.goal, ["at", "requires"], "goal");
  const goalAt = find(raw.goal.at, "goal at");
  const goalMask = maskOf(raw.goal.requires, "goal requires");
  const edges = list(raw.edges, 4096, "edges").map(e => {
    record(e, ["from", "to", "requires"], "edge");
    return {
      from: find(e.from, "edge from"),
      to: find(e.to, "edge to"),
      need: maskOf(e.requires, "edge requires")
    };
  }).sort((a, b) => a.from - b.from || a.to - b.to || a.need - b.need);
  const edgeIDs = edges.map(e => [e.from, e.to, e.need].join(":"));
  if (new Set(edgeIDs).size !== edgeIDs.length) throw new TypeError("duplicate edge");
  const adj = nodes.map(() => []);
  for (const e of edges) adj[e.from].push(Object.freeze(e));
  for (const a of adj) Object.freeze(a);
  for (const n of nodes) Object.freeze(n);
  Object.freeze(nodes);
  Object.freeze(edges);
  Object.freeze(adj);
  const stride = 2 ** keys.length;
  const startCode = start * stride + initial;
  const unpack = code => ({ node: Math.floor(code / stride), mask: code % stride });
  const winning = code => {
    const s = unpack(code);
    return s.node === goalAt && (s.mask & goalMask) === goalMask;
  };
  const show = code => {
    const s = unpack(code);
    return {
      at: nodes[s.node].id,
      keys: keys.filter(k => (s.mask & bit.get(k)) !== 0)
    };
  };
  function trail(parent, end) {
    const codes = [];
    for (let c = end; c !== null; c = parent.get(c)) codes.push(c);
    codes.reverse();
    return codes.map(show);
  }
  function replay(path) {
    if (!Array.isArray(path) || !path.length) return false;
    let code = startCode;
    if (JSON.stringify(path[0]) !== JSON.stringify(show(code))) return false;
    for (let i = 1; i < path.length; i++) {
      if (winning(code)) return false;
      const s = unpack(code);
      let next = null;
      for (const e of adj[s.node]) {
        if ((s.mask & e.need) !== e.need) continue;
        const candidate = e.to * stride + (s.mask | nodes[e.to].grant);
        if (JSON.stringify(path[i]) === JSON.stringify(show(candidate))) {
          next = candidate;
          break;
        }
      }
      if (next === null) return false;
      code = next;
    }
    return winning(code);
  }

  function analyze(options = {}) {
    record(options, ["maxStates", "maxChecks", "maxDiagnostic"], "options");
    const maxStates = positive(options.maxStates ?? 50000, 200000, "maxStates");
    const maxChecks = positive(options.maxChecks ?? 300000, 2000000, "maxChecks");
    const maxDiagnostic = positive(options.maxDiagnostic ?? 8, 64, "maxDiagnostic");
    const order = [startCode], parent = new Map([[startCode, null]]);
    const reverse = new Map([[startCode, []]]);
    const winningCodes = [];
    let firstWin = null, head = 0, examined = 0, accepted = 0, reason = null;
    const noticeWin = code => {
      if (winning(code)) {
        winningCodes.push(code);
        if (firstWin === null) firstWin = code;
      }
    };
    noticeWin(startCode);

    search:
    while (head < order.length) {
      const current = order[head++];
      if (winning(current)) continue; // Thắng là kết thúc lượt.
      const s = unpack(current);
      for (const e of adj[s.node]) {
        if (examined === maxChecks) { reason = "MAX_CHECKS"; break search; }
        examined++;
        if ((s.mask & e.need) !== e.need) continue;
        const next = e.to * stride + (s.mask | nodes[e.to].grant);
        if (!parent.has(next)) {
          if (order.length === maxStates) { reason = "MAX_STATES"; break search; }
          parent.set(next, current);
          reverse.set(next, []);
          order.push(next);
          noticeWin(next);
        }
        reverse.get(next).push(current);
        accepted++;
      }
    }
    const witness = firstWin === null ? null : trail(parent, firstWin);
    const base = {
      complete: reason === null,
      reason,
      reached: order.length,
      examined,
      accepted,
      stateUpperBound: nodes.length * stride,
      witness
    };
    if (reason !== null) {
      return {
        ...base,
        canWin: witness ? true : null,
        allRecoverable: null,
        strandedCount: null,
        strandedSamples: [],
        recoverySamples: []
      };
    }

    const canFinish = new Set(winningCodes);
    const reverseQueue = [...winningCodes], nextTowardWin = new Map();
    for (let i = 0; i < reverseQueue.length; i++) {
      const target = reverseQueue[i];
      for (const source of reverse.get(target)) {
        if (canFinish.has(source)) continue;
        canFinish.add(source);
        nextTowardWin.set(source, target);
        reverseQueue.push(source);
      }
    }
    const stranded = order.filter(c => !canFinish.has(c));
    const recoverFrom = code => {
      if (!canFinish.has(code)) return null;
      const path = [code];
      let current = code;
      while (!winning(current)) {
        current = nextTowardWin.get(current);
        path.push(current);
      }
      return path.map(show);
    };
    return {
      ...base,
      canWin: canFinish.has(startCode),
      allRecoverable: stranded.length === 0,
      strandedCount: stranded.length,
      strandedSamples: stranded.slice(0, maxDiagnostic).map(code => ({
        state: show(code),
        prefix: trail(parent, code)
      })),
      recoverySamples: order.filter(c => canFinish.has(c))
        .slice(0, maxDiagnostic).map(code => ({
          state: show(code),
          suffix: recoverFrom(code)
        }))
    };
  }
  return Object.freeze({
    analyze,
    replay,
    identity: JSON.stringify({
      version: raw.version, keys,
      nodes: nodes.map(n => ({ id: n.id, grant: n.grant })),
      edges, start, initial, goalAt, goalMask
    })
  });
}

const clone = value => JSON.parse(JSON.stringify(value));
const node = (id, grants = []) => ({ id, grants });
const edge = (from, to, requires = []) => ({ from, to, requires });
const spec = (nodes, edges, keys = [], start = nodes[0].id,
              goal = { at: nodes[nodes.length - 1].id, requires: [] }) => ({
  version: "pk-state-v1", keys, nodes, edges, start, initialKeys: [], goal
});
function garden(withReturn = false) {
  const raw = spec(
    [node("S"), node("F"), node("K", ["green"]), node("C"), node("G"), node("E")],
    [
      edge("S", "F"), edge("F", "S"),
      edge("F", "K"), edge("K", "F"), edge("F", "C"),
      edge("C", "G", ["green"]), edge("G", "E")
    ],
    ["green"], "S", { at: "E", requires: [] }
  );
  if (withReturn) raw.edges.push(edge("C", "F"));
  return raw;
}
const stateText = s => s.at + (s.keys.includes("green") ? "1" : "0");
const trap = compile(garden()).analyze();
const fixed = compile(garden(true)).analyze();
eq(trap.complete, true);
eq(trap.reached, 9);
eq(trap.canWin, true);
eq(trap.allRecoverable, false);
eq(trap.strandedCount, 1);
eq(trap.strandedSamples[0].state, { at: "C", keys: [] });
eq(trap.witness.map(stateText), ["S0", "F0", "K1", "F1", "C1", "G1", "E1"]);
eq(trap.strandedSamples[0].prefix.map(stateText), ["S0", "F0", "C0"]);
eq(fixed.reached, 9);
eq(fixed.strandedCount, 0);
eq(fixed.allRecoverable, true);
ok(compile(garden()).replay(trap.witness));

const capped = compile(garden()).analyze({ maxStates: 3 });
eq(capped.complete, false);
eq(capped.reason, "MAX_STATES");
eq(capped.canWin, null);
eq(capped.strandedCount, null);
eq(capped.allRecoverable, null);
const direct = spec([node("S"), node("E"), node("X")],
  [edge("S", "E"), edge("S", "X"), edge("X", "X")], [], "S",
  { at: "E", requires: [] });
const yesButUnknown = compile(direct).analyze({ maxChecks: 1 });
eq(yesButUnknown.canWin, true);
eq(yesButUnknown.allRecoverable, null);
eq(yesButUnknown.complete, false);
eq(compile(direct).analyze().strandedCount, 1);
const noExit = spec([node("S"), node("E")], [edge("S", "S")]);
const no = compile(noExit).analyze();
eq(no.canWin, false);
eq(no.strandedCount, 1);
eq(no.allRecoverable, false);
const selfWin = spec([node("E", ["green"])], [], ["green"], "E",
  { at: "E", requires: ["green"] });
const self = compile(selfWin).analyze({ maxStates: 1, maxChecks: 1 });
eq(self.canWin, true);
eq(self.reached, 1);
eq(self.examined, 0);
eq(self.witness.length, 1);
const startNeedKey = clone(selfWin);
startNeedKey.nodes[0].grants = [];
eq(compile(startNeedKey).analyze().canWin, false);
const twoKeys = spec(
  [node("S"), node("A", ["a"]), node("B", ["b"]), node("E")],
  [edge("S", "A"), edge("A", "S"), edge("S", "B"), edge("B", "S"),
   edge("S", "E", ["a", "b"])], ["b", "a"], "S",
  { at: "E", requires: ["a", "b"] }
);
const both = compile(twoKeys).analyze();
eq(both.canWin, true);
eq(both.allRecoverable, true);
ok(both.witness.at(-1).keys.includes("a"));
ok(both.witness.at(-1).keys.includes("b"));
ok(compile(twoKeys).replay(both.witness));
const mutating = garden();
const privateSnapshot = compile(mutating);
const before = privateSnapshot.analyze();
mutating.edges.length = 0;
mutating.nodes[0].grants.push("green");
eq(privateSnapshot.analyze(), before);
const shuffled = garden();
shuffled.nodes.reverse(); shuffled.edges.reverse();
eq(compile(shuffled).identity, compile(garden()).identity);
eq(compile(shuffled).analyze(), trap);
const forged = clone(trap.witness);
forged[1].keys = ["green"];
eq(compile(garden()).replay(forged), false);
const pastGoal = [...trap.witness, { at: "E", keys: ["green"] }];
eq(compile(garden()).replay(pastGoal), false);
const repeatedKey = spec([node("A", ["x"]), node("E")],
  [edge("A", "A"), edge("A", "E", ["x"])], ["x"]);
eq(compile(repeatedKey).analyze().reached, 2);
const capsExact = compile(garden()).analyze({ maxStates: 9 });
eq(capsExact.complete, true);
eq(capsExact.reached, 9);
eq(compile(garden()).analyze({ maxChecks: trap.examined }).complete, true);
eq(compile(garden()).analyze({ maxChecks: trap.examined - 1 }).complete, false);
bad(() => compile({ ...garden(), keys: new Array(1) }));
bad(() => compile({ ...garden(), extra: true }));
bad(() => compile({ ...garden(), version: "v2" }));
bad(() => compile({ ...garden(), keys: ["green", "green"] }));
bad(() => compile({ ...garden(), initialKeys: ["unknown"] }));
bad(() => compile({ ...garden(), start: "NOPE" }));
bad(() => compile({ ...garden(), keys: Array.from({ length: 13 }, (_, i) => "k" + i) }));
const malformed = garden(); malformed.edges[0].requires = ["unknown"];
bad(() => compile(malformed));
const duplicate = garden(); duplicate.edges.push(clone(duplicate.edges[0]));
bad(() => compile(duplicate));
bad(() => compile(garden()).analyze({ maxStates: 0 }));
bad(() => compile(garden()).analyze({ maxChecks: 1.5 }));
bad(() => compile(garden()).analyze({ maxDiagnostic: 65 }));
bad(() => compile(garden()).analyze({ unrecognized: true }));

// Oracle độc lập: dựng toàn bộ tích P × 2^K, dùng ma trận và bao đóng.
function oracle(raw) {
  const ids = raw.nodes.map(n => n.id);
  const keyIDs = [...raw.keys];
  const keySet = xs => xs.reduce((a, k) => a + 2 ** keyIDs.indexOf(k), 0);
  const grants = raw.nodes.map(n => keySet(n.grants));
  const stride = 2 ** keyIDs.length, count = ids.length * stride;
  const has = (mask, need) => keyIDs.every((_, b) =>
    Math.floor(need / 2 ** b) % 2 === 0 ||
    Math.floor(mask / 2 ** b) % 2 === 1);
  const union = (a, b) => keyIDs.reduce((out, _, i) =>
    out + ((Math.floor(a / 2 ** i) % 2 || Math.floor(b / 2 ** i) % 2)
      ? 2 ** i : 0), 0);
  const startAt = ids.indexOf(raw.start);
  const start = startAt * stride + union(keySet(raw.initialKeys), grants[startAt]);
  const goalAt = ids.indexOf(raw.goal.at), goalNeed = keySet(raw.goal.requires);
  const wins = code => Math.floor(code / stride) === goalAt &&
    has(code % stride, goalNeed);
  const reach = Array.from({ length: count }, (_, i) =>
    Array.from({ length: count }, (_, j) => i === j));
  for (let code = 0; code < count; code++) {
    if (wins(code)) continue;
    const at = Math.floor(code / stride), mask = code % stride;
    for (const e of raw.edges) {
      if (e.from !== ids[at] || !has(mask, keySet(e.requires))) continue;
      const dest = ids.indexOf(e.to);
      reach[code][dest * stride + union(mask, grants[dest])] = true;
    }
  }
  for (let k = 0; k < count; k++) for (let i = 0; i < count; i++) {
    if (!reach[i][k]) continue;
    for (let j = 0; j < count; j++) if (reach[k][j]) reach[i][j] = true;
  }
  const reached = Array.from({ length: count }, (_, i) => i).filter(i => reach[start][i]);
  const stranded = reached.filter(i => !reach[i].some((r, j) => r && wins(j)));
  return {
    reached: reached.length,
    canWin: reach[start].some((r, j) => r && wins(j)),
    strandedCount: stranded.length
  };
}
const orderedPairs = [];
for (const a of ["S", "A", "E"]) for (const b of ["S", "A", "E"]) {
  if (a !== b) orderedPairs.push([a, b]);
}
for (let shape = 0; shape < 64; shape++) {
  for (let keyAt = -1; keyAt < 3; keyAt++) {
    for (let guarded = 0; guarded < 2; guarded++) {
      const ids = ["S", "A", "E"];
      const raw = spec(ids.map((id, i) => node(id, i === keyAt ? ["x"] : [])),
        orderedPairs.filter((_, i) => (shape & (1 << i)) !== 0)
          .map(([a, b]) => edge(a, b, guarded && b === "E" ? ["x"] : [])),
        ["x"], "S", { at: "E", requires: [] });
      const actual = compile(raw).analyze(), expected = oracle(raw);
      eq(actual.complete, true);
      eq(actual.reached, expected.reached);
      eq(actual.canWin, expected.canWin);
      eq(actual.strandedCount, expected.strandedCount);
      eq(actual.allRecoverable, expected.strandedCount === 0);
      if (actual.witness) ok(compile(raw).replay(actual.witness));
      eq(actual.reached <= actual.stateUpperBound, true);
    }
  }
}
const summary = {
  trap: {
    reached: trap.reached, examined: trap.examined,
    canWin: trap.canWin, allRecoverable: trap.allRecoverable,
    strandedCount: trap.strandedCount,
    witness: trap.witness.map(stateText),
    strandedPrefix: trap.strandedSamples[0].prefix.map(stateText)
  },
  repaired: {
    reached: fixed.reached, canWin: fixed.canWin,
    allRecoverable: fixed.allRecoverable, strandedCount: fixed.strandedCount
  },
  capped: {
    complete: capped.complete, reason: capped.reason,
    canWin: capped.canWin, allRecoverable: capped.allRecoverable
  },
  witnessBeforeCap: {
    canWin: yesButUnknown.canWin, allRecoverable: yesButUnknown.allRecoverable,
    complete: yesButUnknown.complete
  },
  keyedOracleCases: 512, checks
};
console.log(JSON.stringify(summary, null, 2));
```

### 8.1. Kết quả mong đợi

Chương trình in JSON với những giá trị sau:

```json
{
  "trap": {
    "reached": 9,
    "examined": 12,
    "canWin": true,
    "allRecoverable": false,
    "strandedCount": 1,
    "witness": ["S0", "F0", "K1", "F1", "C1", "G1", "E1"],
    "strandedPrefix": ["S0", "F0", "C0"]
  },
  "repaired": {
    "reached": 9,
    "canWin": true,
    "allRecoverable": true,
    "strandedCount": 0
  },
  "capped": {
    "complete": false,
    "reason": "MAX_STATES",
    "canWin": null,
    "allRecoverable": null
  },
  "witnessBeforeCap": {
    "canWin": true,
    "allRecoverable": null,
    "complete": false
  },
  "keyedOracleCases": 512,
  "checks": 3349
}
```

Mảng trong output thực được xuống dòng nhiều hơn, nhưng giá trị không đổi. `checks` là số lời gọi assertion đã chạy, không phải số bản build hay người chơi đã được kiểm tra.

`examined=12` là số cạnh cấu trúc được thử từ những state đã mở rộng, kể cả cổng chưa đủ chìa khóa. Nó không bằng 7 cạnh của sơ đồ vị trí vì cùng cạnh `F→C` có thể được xét ở `F0` và `F1`.

### 8.2. Tại sao có oracle độc lập?

Phần `oracle` viết theo một cách khác với thuật toán chính:

- Dựng toàn bộ tích vị trí × mặt nạ cho đồ thị nhỏ.
- Kiểm tra tập bằng phép chia/chữ số nhị phân thay vì lặp lại cùng bitwise.
- Dùng ma trận và bao đóng bắc cầu thay vì BFS thuận/ngược.
- Chỉ lấy các state tới được từ đầu đã chuẩn hóa để so kết quả.

Có 64 kiểu cạnh có hướng không tự nối trên ba vị trí, bốn khả năng vị trí chìa khóa và hai chính sách cổng vào đích: tổng 512 ca. Với mỗi ca, so số state, khả năng thắng, số mắc kẹt và replay witness nếu có.

Đó là kiểm tra chéo hữu hạn, không phải chứng minh mọi code đều đúng trên mọi đầu vào. Hai cách vẫn dùng cùng đặc tả. Nếu đặc tả quên chìa khóa tiêu hao, cả hai có thể cùng trả kết quả không áp dụng cho runtime thật.

Test giúp bắt lỗi triển khai; việc chọn đủ biến state vẫn cần lập luận về luật.

### 8.3. Snapshot nội bộ và định dạng chẩn đoán

`compile` sao chép giá trị và không trả tham chiếu Map/danh sách kề nội bộ. Điều này tránh việc code gọi ngoài thay cạnh trong lúc phân tích.

Không dùng `Object.freeze(map)` để khẳng định nội dung Map đã bất biến: đóng băng vỏ object không đồng nghĩa khóa các entry của tập hợp. Ở đây sự cô lập đến từ closure và bản sao dữ liệu. Báo cáo chứa object mô tả mới, không chứa cấu trúc điều khiển tìm kiếm. [Đặc tả ECMAScript Map](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects).

Đầu vào dự kiến là dữ liệu thuần sau khi đọc JSON, không phải proxy hoặc getter chạy mã tùy ý. Đây không phải sandbox cho JavaScript không tin cậy. Nếu nhận file bên ngoài, biên nhập còn cần giới hạn byte, parser và chính sách lỗi riêng; chương trình không triển khai phần đó.

Mã state là chi tiết trong một snapshot. `code=7` của hai bản đồ không có nghĩa giống nhau. Không lưu mỗi code để khôi phục game sau khi thêm phòng, đổi tên key hoặc đổi thứ tự schema. Báo cáo chuyển giao nên dùng tên vị trí, tên chìa khóa, identity nội dung, phiên bản luật và đường chẩn đoán.

## 9. Ngân sách và kết luận chưa biết

### 9.1. State tăng theo lũy thừa số loại chìa khóa

Với \(n\) vị trí và \(k\) loại chìa khóa:

\[
|V_s|\le n2^k
\]

| Số vị trí | Số loại chìa khóa | Cận trên state |
|---:|---:|---:|
| 6 | 1 | 12 |
| 100 | 4 | 1.600 |
| 100 | 8 | 25.600 |
| 512 | 12 | 2.097.152 |

Số tới được có thể thấp hơn, nhưng không được lấy một seed dễ để suy mọi seed đều rẻ.

Giới hạn schema cho phép mô tả một màn lớn hơn cap mặc định. Điều đó có chủ đích: validator có quyền nói chưa biết thay vì cố cấp phát toàn bộ cận trên rồi treo công cụ.

Sau biên dịch, duyệt thuận tỷ lệ với số state và số cạnh được xét trong đồ thị state; duyệt ngược tỷ lệ với số đỉnh/cạnh hợp lệ đã lưu. Đây là độ phức tạp thuật toán, không phải đo RAM hay CPU thực tế. Mỗi object, Map entry và mảng có overhead của runtime.

### 9.2. Hai cap đếm hai thứ khác nhau

`maxStates` chặn số state khác nhau được đưa vào cấu trúc. Khi cần thêm một state mới nhưng đã đầy, dừng với `MAX_STATES`.

`maxChecks` chặn số lần xem cạnh cấu trúc từ một state. Nó tính cả lần cổng bị khóa. Nếu chỉ đếm cạnh qua được, một state với nhiều cổng không đủ điều kiện vẫn có thể gây rất nhiều việc mà không chạm cap.

Đạt đúng số công việc bằng cap chưa chắc chưa hoàn tất. Chỉ khi có **công việc tiếp theo bị từ chối** mới xác nhận còn thiếu. Vì vậy:

- `maxStates=9` vẫn hoàn tất nhà kính.
- `maxChecks=examined` vẫn hoàn tất.
- `maxChecks=examined-1` không hoàn tất.

Việc ngắt ở cap được làm trước khi thêm cạnh/state chưa được chấp nhận. Witness đã có luôn chỉ gồm các bước thực sự xác nhận hợp lệ.

### 9.3. Giá trị null phải giữ nguyên nghĩa

| Trường | true | false | null |
|---|---|---|---|
| `canWin` | Có witness đã xác nhận | Duyệt đầy đủ mà không có đường thắng | Dừng sớm trước khi có witness |
| `allRecoverable` | Duyệt đầy đủ, mọi state tới được có đường thắng | Duyệt đầy đủ, có state mắc kẹt | Chưa xét đầy đủ |
| `strandedCount` | Không dùng Boolean | Không dùng Boolean | Chưa được công bố tổng số |

Khi hoàn tất, `strandedCount` là số nguyên từ 0 trở lên. Khi chưa hoàn tất, dùng `null` chứ không dùng 0. Dashboard dễ hiểu 0 thành “không lỗi”.

`complete=false` và `canWin=true` không mâu thuẫn. Một đường trực tiếp `S→E` có thể đã được tìm thấy trước khi cap cắt nhánh còn lại. Witness tồn tại là kết luận đã có; hồi phục mọi state vẫn chưa biết.

Code chủ động không xuất các state chưa đánh dấu ngược là phản ví dụ sau cap. Một thuật toán khác có thể chứng minh cục bộ một vùng đóng là mắc kẹt dù chưa duyệt hết, nhưng phải triển khai tiêu chí ấy riêng. Không thể tự nhận có bằng chứng âm chỉ vì một state đang thiếu đường trong phần đồ thị đã xem.

### 9.4. Mẫu lỗi không thay tổng lỗi

`maxDiagnostic` giới hạn số mẫu state xuất ra, không giới hạn `strandedCount`. Nếu có 90 state mắc kẹt và chỉ lấy 8 mẫu, báo cáo vẫn phải ghi 90.

Mỗi mẫu có thể có prefix dài. Giới hạn số mẫu chưa phải giới hạn byte của artifact. Production có thể cần giới hạn chiều dài đường xuất, lưu cấu trúc cha nén hoặc tách artifact đầy đủ; đường bị cắt phải được gắn nhãn cắt, không gọi nó là witness đầy đủ.

Bài giữ đường hoàn chỉnh để dễ học, có cap tổng state và số mẫu. Chưa có giới hạn RAM vật lý, streaming, thời gian tường thực hay worker hủy bất đồng bộ. Không lấy một lần chạy nhanh làm cam kết rằng mọi dự án sẽ không bị khựng.

### 9.5. Không trộn trạng thái schema sai với chưa biết

Đầu vào sai ID, key chưa khai báo hoặc cap không hợp lệ bị từ chối bằng exception trước/tại biên yêu cầu. Đó không phải `canWin=false`.

Nên có ba nhãn ở lớp điều phối:

- `INVALID`: dữ liệu/luật không thuộc miền được hỗ trợ.
- `UNKNOWN`: miền hợp lệ nhưng chưa đủ ngân sách để kết luận yêu cầu.
- `COMPLETE`: đã xét xong, có thể là đạt hoặc không đạt.

Thông tin đó giúp tác giả biết nên sửa dữ liệu, tăng ngân sách/giảm mô hình hay sửa thiết kế gameplay. Một cờ “failed” duy nhất làm việc điều tra mơ hồ.

## 10. Khi vị trí và mask không còn đủ

### 10.1. Chìa khóa tiêu hao và cửa giữ mở

Nếu chìa khóa dùng một lần để mở cửa và cửa giữ mở, có thể cần:

\[
state=(p,\ keyCounts,\ openedDoorMask,\ collectedPickupMask)
\]

`keyCounts` giữ số lượng hiện có. `openedDoorMask` phân biệt cửa đã mở sau khi tiêu hao. `collectedPickupMask` ngăn quay lại nhặt một pickup đã biến mất.

Hai state cùng vị trí/0 chìa khóa nhưng một state có cửa đã mở và state kia còn đóng có tương lai khác nhau. Hai state cùng vị trí/0 chìa khóa/cửa đóng nhưng một state còn pickup có thể lấy lại và state kia đã lấy hết cũng khác nhau.

Nếu cửa chỉ mở trong một lượt qua rồi đóng, luật lại khác: không thêm cờ mở vĩnh viễn cho tiện. Nếu chìa khóa có màu và số lượng tối đa khác nhau, miền count cũng khác.

**Chương trình hiện tại không hỗ trợ luật tiêu hao.** Đổi vài dòng mô tả mà giữ grant vĩnh viễn sẽ xác minh một trò chơi khác. Cần đổi schema, transition, state key, oracle và test cùng nhau.

### 10.2. Công tắc, cầu một lần và vật di chuyển

Công tắc ảnh hưởng đường đi cần state. Cầu biến mất sau khi qua cần cờ đã dùng. Thùng có thể đẩy cần vị trí hoặc một phép trừu tượng hóa được chứng minh phù hợp.

Không phải cứ thêm mọi thứ là giải pháp tốt. Không gian có thể quá lớn, hoặc vô hạn nếu dùng số thực không giới hạn. Cần miền hữu hạn, mục tiêu xác minh rõ và cap.

Một mô hình bỏ bớt vật cản có thể kiểm tra một điều kiện cần hoặc tạo witness lạc quan. Nó không tự chứng minh nhân vật qua được khi vật cản thật vẫn ở đó. Gắn nhãn trừu tượng hóa và hướng sai số, không gom mọi mô hình giản lược vào chữ “đúng”.

### 10.3. Thời gian và điều kiện ngẫu nhiên

Nếu cổng mở theo chu kỳ T tick và mỗi bước mất một tick, có thể thêm pha `tick mod T`, đồng thời thêm hành động đợi nếu runtime cho phép. Nếu trạng thái thời gian có thành phần không lặp, chỉ modulo là thiếu.

Cửa mở sau lần thứ ba đi qua một ô không chỉ phụ thuộc pha thời gian. Một deadline một lần, bộ đếm tài nguyên hoặc sự kiện ngoại sinh cũng có thể cần state.

Khi RNG quyết định kết quả, “tồn tại một kết quả may mắn” không phải “người chơi có chiến lược bảo đảm thắng”. Tương tự, cạnh do NPC hay người khác điều khiển không nên bị coi như lựa chọn tự do của người chơi.

Bài dừng ở đồ thị quyết định đơn tác nhân. Muốn xét xác suất, đối kháng hay nhiều người hợp tác, phải đổi lượng từ và mô hình; không nới cam kết từ một validator đơn giản.

### 10.4. Checkpoint và reset phải giữ thế giới nhất quán

Một snapshot khôi phục có thể cần giữ vị trí, chìa khóa, cửa mở, pickup đã lấy và tiến trình nhiệm vụ. Reset một phần có thể tạo softlock chưa có từ lượt ban đầu.

Ví dụ lưu checkpoint tại `C1`, sau reset vẫn đứng ở C nhưng mất thẻ, đồng thời không khôi phục pickup theo đường nào có thể tới: runtime tạo `C0`. Đường thắng từ S không chứng minh snapshot này hồi phục được.

Có hai cách xét:

- Đưa hành động reset và quy tắc lưu vào đồ thị.
- Chuẩn hóa từng snapshot restore hợp lệ, kiểm tra từ đó dưới cùng luật.

Không âm thầm thêm cạnh về S chỉ để validator đạt. Cạnh đó phải có trong gameplay và yêu cầu thiết kế phải chấp nhận chi phí chơi lại tương ứng.

### 10.5. Xét mọi checkpoint không đồng nghĩa chỉ xét các phòng checkpoint

Cùng phòng C có thể lưu các bộ chìa khóa khác nhau. Nếu chỉ chạy một state đại diện có đủ vật phẩm, bạn có thể bỏ sót bản lưu thiếu chìa khóa.

Ngược lại, không cần kiểm tra những state mà pipeline lưu thật không bao giờ tạo được, trừ khi mục tiêu là kiểm tra dữ liệu hỏng/migration. Phân biệt snapshot hợp lệ của luật, snapshot được tạo trong runtime và snapshot từ phiên bản cũ. Mỗi loại cần hợp đồng riêng.

Nếu migrate đổi map hoặc ID vật phẩm, phải kiểm tra lại tính hợp lệ và khả năng hoàn thành sau migration, hoặc có fallback được người thiết kế chấp nhận.

## 11. Tích hợp vào pipeline sinh màn

### 11.1. Thứ tự đề nghị

```mermaid
flowchart TD
    A["Sinh snapshot bố cục và luật"] --> B["Kiểm tra schema và tham chiếu"]
    B -->|Sai| C["INVALID: báo lỗi dữ liệu"]
    B -->|Đúng| D["Biên dịch dữ liệu riêng"]
    D --> E["Duyệt thuận vị trí × chìa khóa"]
    E --> F{"Có công việc bị cap từ chối?"}
    F -->|Có| G["Giữ witness nếu có, phần còn lại UNKNOWN"]
    F -->|Không| H["Duyệt ngược từ trạng thái thắng"]
    H --> I{"Có state tới được không thể thắng?"}
    I -->|Có| J["Lưu prefix phản ví dụ và snapshot"]
    I -->|Không| K["Qua yêu cầu hồi phục của mô hình"]
    K --> L["Kiểm tra engine và trải nghiệm riêng"]
    J --> M["Sửa hoặc thử sinh lại trong giới hạn"]
    G --> M
    M --> N["Hết lượt thử: fallback đã kiểm tra"]
```

Đây là sơ đồ kiến trúc, không phải code engine đã chạy. `INVALID`, `UNKNOWN` và “không đạt yêu cầu hồi phục” là các nhánh khác nhau.

### 11.2. Cổng chấp nhận tường minh

Để chấp nhận tiêu chí “mọi state tới được có đường thắng trong mô hình”, yêu cầu:

- Schema hợp lệ.
- `complete === true`.
- `canWin === true`.
- `allRecoverable === true`.
- `strandedCount === 0`.
- Snapshot và phiên bản luật khớp nội dung đem vào build.

Không dùng `if (!result.strandedCount)` vì `null` cũng là falsy. Dùng so sánh rõ giúp UNKNOWN không lọt qua như 0 lỗi.

Nếu chỉ cần một witness để tác giả thử đường, có thể dùng yêu cầu yếu hơn có tên riêng. Không gắn nhãn hoàn tất toàn bộ hồi phục cho kết quả chỉ đạt yêu cầu tồn tại.

### 11.3. Retry hữu hạn và fallback cùng tiêu chuẩn

Có thể thử seed khác sau không đạt hoặc chưa biết nhưng cần số lần tối đa. Vòng “sinh đến khi được” không có bound có thể làm người dùng chờ vô hạn.

Fallback viết tay vẫn phải kiểm tra với schema/luật hiện tại. Một map từng đúng khi chìa khóa vĩnh viễn có thể sai sau đổi sang tiêu hao. Đừng coi “do người thiết kế viết” là miễn validator.

Chương trình bài chỉ phân tích một snapshot; chưa triển khai bộ sinh, cache hay CI. Pipeline thực cần xử lý lỗi và cách thông báo thất bại của riêng dự án.

### 11.4. Gói lỗi tái hiện được

| Dữ kiện | Công dụng |
|---|---|
| Bố cục đầu ra chuẩn hóa | Không phụ thuộc seed hiện tại còn sinh cùng nội dung |
| Seed và phiên bản generator/luồng RNG | Điều tra nguồn gốc và replay khi còn tương thích |
| Phiên bản schema và luật | Phân biệt đổi luật với đổi bố trí |
| Điều kiện đầu và thắng | Không đoán checkpoint hay inventory |
| Cap, bộ đếm, cờ hoàn tất | Không nhầm thiếu ngân sách với không tồn tại |
| Witness/prefix tới phản ví dụ | Có chuỗi bước cụ thể để kiểm tra |
| Identity adapter/build tích hợp | Tách logic thuần khỏi thực thi engine |

Godot lưu ý thuật toán RNG bên dưới là chi tiết triển khai. Seed không phải hợp đồng vĩnh viễn xuyên mọi lần cập nhật engine. Khi cần regression bền, giữ cả phiên bản và snapshot đầu ra. [Godot RandomNumberGenerator 4.5](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html).

Một chuỗi identity hay hash nhanh giúp so khác biệt không phải chữ ký chống giả mạo. Nếu có yêu cầu bảo mật, dùng cơ chế chuyên biệt ở hệ thống tương ứng, không suy từ chuỗi identity giáo trình.

### 11.5. Callback cũ không được duyệt bản đồ mới

Nếu chạy validator trong tác vụ nền:

1. Chụp snapshot và revision trước gửi.
2. Gắn request ID.
3. Khi nhận kết quả, kiểm tra request còn hiện hành.
4. Khớp identity nội dung và phiên bản luật.
5. Kết quả cũ chỉ được giữ như chẩn đoán bản cũ, không cập nhật cổng duyệt bản mới.

Một tác vụ cũ trả đạt không được tô xanh map tác giả vừa sửa. Một lỗi cũ cũng không nên khiến họ sửa nhầm bản đã được khắc phục.

Code bài chạy đồng bộ trên bản dữ liệu riêng, chưa triển khai giao thức worker/cancellation. Đây là điều kiện cần khi tích hợp bất đồng bộ, không phải tính năng đã có.

## 12. Ranh giới giữa mô hình và bản build

### 12.1. Một cạnh trừu tượng phải có cách thực hiện

Cạnh `F→C` có thể là hành lang, bậc xuống hoặc chuyển phòng. Adapter phải định nghĩa cách runtime thực hiện nó, rồi kiểm thử các giả định tương ứng:

- Bán kính/capsule nhân vật và khoảng trống.
- Hướng một chiều.
- Bậc cao, khoảng nhảy, mặt sàn.
- Trigger nhặt và thứ tự mở cổng.
- Tọa độ lưới so với thế giới.
- Thời điểm scene/đối tượng sẵn sàng.
- Input, pause, chuyển cảnh.

Đường vẽ nối nhau trên minimap không tự chứng minh collision qua được. Nếu thiếu dữ liệu suy edge, ghi rõ chưa kiểm tra, không tự cho là đi được.

### 12.2. Tìm đường vị trí không thay state vật phẩm

`AStarGrid2D` của Godot hỗ trợ tìm đường trên lưới vị trí. Nó hữu ích cho phần không gian nhưng một truy vấn từ start tới exit trên lưới đã mở mọi cửa không chứng minh thứ tự nhặt chìa khóa.

Muốn dùng lớp đó cho từng cấu hình cửa, vẫn phải quản lý state vật phẩm và luật transition tương ứng. Một cache đường theo vị trí mà bỏ mask có thể dùng nhầm kết quả giữa các quyền đi khác nhau. [Godot AStarGrid2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html).

Giữ dữ liệu logic độc lập giúp validator chạy sớm. Sau đó kiểm tra adapter/engine cho các hợp đồng đã giả định. Khi đổi đơn vị hoặc cơ chế nhặt, chạy lại cả logic lẫn integration.

### 12.3. Ghi tile chưa chắc engine đã sẵn sàng

`TileMapLayer` gom một số cập nhật tới cuối frame và tile-scene có ranh giới khởi tạo riêng. Test ngay sau lệnh đổi tile có thể đọc thế giới chưa phản ánh snapshot.

Khóa phiên bản engine và dùng tín hiệu/ranh giới sẵn sàng phù hợp. Không chèn một khoảng ngủ tùy ý rồi gọi đó là chứng minh mọi nền tảng xong. [Godot TileMapLayer 4.5](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html).

Đây là lưu ý adapter, không phải bằng chứng Node đã chạy Godot. Bài không tạo scene, không chạy collision, không render Mermaid hay đo khung hình.

### 12.4. Có đường logic không đồng nghĩa người chơi nhìn ra

Người chơi có thể không nhận ra thẻ xanh, hiểu nhầm cổng trang trí hay nghĩ checkpoint đã lưu inventory. Những vấn đề đó cần task quan sát và tiêu chí trình bày/tiếp cận phù hợp.

Tách các nhóm lỗi:

- Luật không có đường thắng.
- Có đường nhưng engine không thực hiện đúng.
- Engine đúng nhưng người chơi thiếu thông tin.
- Người chơi biết cách nhưng thao tác/hiển thị khó tiếp cận.
- Người chơi chọn dừng vì lý do khác.

Không biến mọi lần chưa tới lối ra thành softlock đồ thị. Cũng không lấy một người đã biết lời giải làm bằng chứng mọi nhánh đều hồi phục. Bằng chứng phải khớp câu hỏi.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân đáng nghi | Kiểm tra/sửa cụ thể |
|---|---|---|
| Quay về phòng cũ có chìa khóa vẫn bị bỏ qua | visited chỉ theo vị trí | In cả mask; khóa state bằng cặp vị trí/mask |
| Qua cửa để lấy chính chìa khóa ở phía sau | Grant đích cấp trước guard | Guard phải đọc mask nguồn; thêm regression cửa/key cùng đích |
| Báo đạt ngay khi tìm được đường đẹp | Dừng ở witness đầu | Duyệt hết rồi phân tích ngược |
| Vòng hai phòng không thoát mà không bị báo | Chỉ kiểm dead end | Reverse reachability từ thắng |
| Xuất hiện state không thể có ở điểm đầu | Quên grant đầu | Chuẩn hóa trước enqueue |
| Màn có nhiều key hơn nhưng mất lỗi sau tối ưu | Cắt state theo quan hệ tập con | Tắt dominance cho câu hỏi mọi state; giữ C0/C1 |
| Cap được báo như không có lỗi | null bị dùng như 0/falsy | So complete và strandedCount tường minh |
| Đảo mảng dữ liệu làm identity khác | Chưa canonical hóa thứ tự | Sắp những trường không có thứ tự theo hợp đồng |
| Schema sai được báo không thắng | Trộn validation với graph result | Tách INVALID khỏi kết luận hoàn thành |
| Số state giảm bất thường | Chỉ giữ số lượng key | Giữ tên/mask loại, thử hai key khác màu cùng count |
| Validator báo lỗi nhưng game có reset | Mô hình thiếu hành động reset | Mô tả retention/đích rồi thêm đúng luật, không vá ngầm |
| Từ đầu thắng nhưng restore checkpoint kẹt | Không xét snapshot khôi phục | Kiểm tra state restore và world/inventory cùng nhau |
| Chìa dùng một lần mà cứ cấp lại | Dùng mô hình grant vĩnh viễn | Thêm picked/count/opened hoặc từ chối luật chưa hỗ trợ |
| Tô xanh bản mới bằng kết quả cũ | Thiếu revision/identity | Gắn request token và kiểm tra khi nhận |
| Có đường báo cáo nhưng không replay được | Thiếu luật/version hoặc prefix sai | Lưu snapshot, chuẩn hóa đường và replay trước chia sẻ |
| Map qua logic nhưng kẹt vật lý | Edge trừu tượng quá lạc quan | Kiểm tra hình học/collision và adapter riêng |
| 10 seed ổn được coi mọi seed ổn | Suy rộng từ mẫu | Chạy validator trên output thực và giữ regression |

Điều tra từ phản ví dụ nhỏ nhất có thể tái hiện trong mô hình. Không cần đợi art hoàn thiện để biết `C0` không có thẻ và không có đường về. Sau khi sửa logic, vẫn phải kiểm tra bản build cho đúng ca đó.

## Bài thực hành

Các bài độc lập, không cộng dồn sửa đổi nếu không nói rõ. Chìa khóa mặc định vĩnh viễn, nhặt tự động; thắng terminal. Phần đáp án nằm sau toàn bộ đề.

### Bài 1. Đọc ca gốc

Dùng `garden(false)`, cap mặc định.

Nộp số vị trí, cận trên state, số tới được, số mắc kẹt, witness và prefix tới lỗi. Nêu `canWin`, `allRecoverable` và vì sao chúng khác nhau. Phải ghi chìa khóa tại C, không chỉ tên phòng.

### Bài 2. Sửa đường, không đổi mục tiêu

Thêm đúng `C→F` vào ca gốc. Không thêm reset/vật phẩm.

Tính số state và số mắc kẹt trước/sau. Cho một hậu tố từ C0 tới thắng. Vì sao không tăng state nhưng vẫn sửa lỗi? Nếu chỉ đổi chữ HUD thành “hãy lấy thẻ trước” mà không đổi luật, validator có đổi kết quả không?

### Bài 3. Witness trước cap

Không chìa khóa, ba vị trí S, E, X:

- S→E.
- S→X.
- X→X.
- Start S, goal E.
- Thứ tự chuẩn vào E trước X như chương trình.

Chạy `maxChecks=1`. Nộp complete, reason, canWin, allRecoverable, strandedCount. Bỏ cap nhỏ rồi nêu số state và state mắc kẹt. Không suy hồi phục nhánh X từ witness S→E.

### Bài 4. Hai loại chìa khóa

S, A, B, E. Vào A nhận a, vào B nhận b. S↔A, S↔B, S→E cần cả a và b. Goal E cũng cần cả hai. Start S rỗng.

Nộp các tập key tại S, tổng số state tới được, witness ít cạnh, số mắc kẹt. Giải thích vì sao số lượng key không đủ định danh state, dù một thuật toán sai có thể tình cờ tìm được đường ở một ca.

### Bài 5. Vòng kín

Không chìa khóa. Start S, goal E. Cạnh S→A, A→B, B→A.

Tính số tới được, canWin, số mắc kẹt. Vì sao “mọi đỉnh có cạnh ra” không đủ? Thêm B→E rồi tính lại. Sau sửa có bảo đảm mọi chuỗi thao tác đều kết thúc không?

### Bài 6. State mới cho chìa khóa tiêu hao

Bài thiết kế, **không chạy trực tiếp bằng compile hiện tại**:

- S↔K, S↔D, D→E.
- Vào K có đúng một pickup chìa khóa dùng một lần trong toàn lượt.
- S→D tiêu hao một chìa khóa nếu cửa chưa mở; sau đó cửa mở vĩnh viễn.
- D→S luôn đi được.
- Start S, 0 chìa khóa, pickup còn, cửa đóng; goal E.

Nộp biến state ngoài vị trí, hai state cùng vị trí/count nhưng khác tương lai, quy tắc S→D, quy tắc nhặt K không tạo chìa vô hạn, và vì sao không được chỉ đổi mô tả rồi dùng code gốc.

<details>
<summary>Đáp án gợi ý và lập luận</summary>

**Bài 1.** Sáu vị trí, một loại key nên cận trên 12. Chín state tới được, chỉ C0 mắc kẹt. Witness S0→F0→K1→F1→C1→G1→E1; prefix lỗi S0→F0→C0. Có đường thắng nên canWin=true, nhưng đã duyệt đủ và thấy C0 không có đường tới thắng nên allRecoverable=false. C1 không mắc kẹt.

**Bài 2.** Trước và sau đều 9 state; số mắc kẹt 1→0. Hậu tố C0→F0→K1→F1→C1→G1→E1. Cạnh mới nối các state đã có theo cách tạo đường hồi phục. Số đỉnh không diễn tả hết tính chất đồ thị. Chỉ sửa chữ không đổi luật nên kết quả logic giữ nguyên; tác dụng lên quyết định thực tế phải đánh giá riêng.

**Bài 3.** Cạnh đầu tạo witness S→E. Trước cạnh thứ hai cap từ chối việc: complete=false, reason=MAX_CHECKS, canWin=true, allRecoverable=null, strandedCount=null. Duyệt đầy đủ có 3 state, chỉ X mắc kẹt. S không mắc kẹt vì từ S có lựa chọn đi E.

**Bài 4.** S có rỗng, {a}, {b}, {a,b}. A có {a}, {a,b}; B có {b}, {a,b}; E chỉ {a,b}. Tổng 4+2+2+1=9, không mắc kẹt. Một witness năm cạnh: S{}→A{a}→S{a}→B{a,b}→S{a,b}→E{a,b}. Hai tập một key {a}/{b} không thay nhau đối với guard từng loại. Chỉ khi đã chứng minh mọi key thực sự hoán đổi được trong toàn luật mới được gộp theo count.

**Bài 5.** Ban đầu tới S,A,B: 3 state, canWin=false, cả 3 mắc kẹt. Mỗi đỉnh có cạnh ra nhưng không cạnh nào thoát vòng tới E. Thêm B→E: 4 state, canWin=true, 0 mắc kẹt. Vẫn có thể lặp A↔B vô hạn; yêu cầu là mỗi state còn một cách thắng, không phải mọi chuỗi bắt buộc thắng.

**Bài 6.** Có thể dùng (position,keyCount,pickedK,doorOpen), count trong {0,1}. (S,0,false,false) khác (S,0,true,true); cả hai đều tới được trong đề. State đầu phải ghé K để lấy key trước khi qua cửa; state sau đi thẳng qua cửa đã mở. Khi quay tới K, state đầu còn pickup còn state sau không được cấp lại. Khi S→D, cửa mở thì giữ count; cửa đóng/count≥1 thì trừ 1 và đặt mở; cửa đóng/count=0 thì từ chối. Vào K chỉ cấp 1 khi pickedK=false, rồi đặt true. Code gốc chỉ giữ quyền key vĩnh viễn, không count/picked/opened nên xác minh luật khác. Cần đổi cả schema, transition, oracle và ngân sách.

</details>

## Câu hỏi tự kiểm tra

1. Witness tồn tại chứng minh gì, và không chứng minh gì về các lựa chọn khác?
2. Tại sao guard đọc mask nguồn trước grant đích?
3. Cây parent có thay được danh sách cạnh ngược không?
4. Tại sao phần bù của tập thắng-ngược trên đồ thị thiếu chưa là phản ví dụ mắc kẹt?
5. Có phải nhiều key hơn cho phép xóa state ít key hơn khi cần đếm softlock?
6. Vì sao chữ checkpoint không tự thêm reset?
7. Tới vị trí đích nhưng thiếu goal.requires có terminal trong hợp đồng này không?
8. Cần kiểm tra thêm gì để witness trừu tượng thành đường chơi thật?

<details>
<summary>Tự đối chiếu câu hỏi</summary>

1. Chứng minh ít nhất một chuỗi hợp lệ từ đúng đầu tới thắng trong mô hình. Không xóa nhánh mắc kẹt, không chứng minh người chơi hiểu và không xác nhận collision/engine.
2. Nếu dùng grant đích sớm, key sau cổng có thể tự hợp thức hóa bước qua cổng. Đó là đổi luật.
3. Không: parent chỉ giữ một cạnh phát hiện; cạnh khác tới state cũ có thể là đường hồi phục.
4. Cạnh ra tới thắng có thể chưa được mở rộng. Thiếu bằng chứng có đường không phải bằng chứng không có đường; kết luận bài là UNKNOWN.
5. Không cho yêu cầu mọi state. C1 có đường không tạo một hành động cấp key cho C0. Tối ưu tồn tại không tự bảo toàn phân loại toàn bộ.
6. Reset cần đích và quy tắc giữ/xóa world/inventory. Tên checkpoint không xác định chúng; thêm cạnh ngầm làm đổi câu hỏi.
7. Không. Chỉ đáp ứng cả vị trí và điều kiện key mới terminal. Nếu runtime có luật khóa ở cổng thiếu key, phải bổ sung rõ.
8. Kiểm tra hình học, một chiều, trigger, thứ tự nhặt/mở, tọa độ, khởi tạo, input và pause theo snapshot; rồi đánh giá nhận biết/tiếp cận với task riêng. Node không thực hiện các việc ấy.

</details>

## Checklist nghiệm thu

- [ ] State giữ mọi biến ảnh hưởng lựa chọn tương lai trong luật đã nêu.
- [ ] Khai báo rõ key vĩnh viễn hay tiêu hao, không dùng lẫn.
- [ ] Chuẩn hóa grant tại đầu và khi vào vị trí.
- [ ] Guard không mượn key ở đích chưa tới.
- [ ] Hướng cạnh và thắng terminal khớp đặc tả.
- [ ] Phân tích ngược có đủ cạnh, không chỉ cây parent.
- [ ] Witness được replay trên đúng snapshot.
- [ ] Chỉ công bố mắc kẹt bằng phép loại trừ sau duyệt đầy đủ.
- [ ] Cap trả UNKNOWN; null không bị dùng như 0.
- [ ] Có test vòng kín, không lối ra, đầu đã thắng, nhiều key và nhánh một chiều.
- [ ] Giữ snapshot/version/cap/đường chẩn đoán đủ để tái hiện.
- [ ] Tách logic khỏi engine, hiệu năng đo thật và trải nghiệm người chơi.

Một báo cáo có ích nói được luật nào, state đầu nào, đường thắng nào, lựa chọn nào gây mất khả năng thắng và phần nào vẫn chưa biết. Một chữ “valid” thường không chứa đủ những điều đó.

## Tài liệu tham khảo

Các nguồn được kiểm tra khi soạn bài. Chúng hỗ trợ thuật toán nền, hành vi ngôn ngữ hoặc biên tích hợp. Schema pk-state-v1, code, nhà kính và bài tập là mô hình giảng dạy tự xây dựng, không phải validator production do các nguồn xác nhận.

1. [MIT 6.006 — Lecture 13: Breadth-First Search](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/resources/lecture-13-breadth-first-search-bfs/): nền tảng duyệt đồ thị không trọng số.
2. [Seth Cooper — Sturgeon-MKIII, 2023](https://pcgworkshop.com/archive/cooper2023sturgeon.pdf): sinh màn cùng lượt chơi mẫu, hỗ trợ phân biệt witness với yêu cầu mọi state hồi phục.
3. [ECMAScript — Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): giới hạn miền số.
4. [ECMAScript — Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects): hợp đồng tập hợp Map và lý do cần kiểm soát tham chiếu nội bộ.
5. [Godot 4.5 — AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html): lớp tìm đường vị trí, không thay việc xét state key.
6. [Godot 4.5 — TileMapLayer](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html): ranh giới cập nhật tile/scene trong adapter.
7. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state và giới hạn giả định tái tạo xuyên thay đổi triển khai.
