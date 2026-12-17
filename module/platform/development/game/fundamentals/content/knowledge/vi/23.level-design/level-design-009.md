# Kiểm tra khả năng hoàn thành và ngăn người chơi mắc kẹt

> **Trọng tâm bài học:** Kiểm tra riêng việc tồn tại một lộ trình thắng và việc mọi trạng thái đạt được đều còn đường hoàn thành, để tìm cả nhánh mắc kẹt mà lượt chơi thành công đã bỏ qua. **Nguyên tắc cốt lõi:** Chỉ kết luận trong đúng không gian trạng thái và luật đã khai báo; khi tìm kiếm bị cắt bởi ngân sách, giữ kết quả UNKNOWN thay vì tự trao đường phục hồi hoặc báo toàn bộ màn đã an toàn.

## Mục tiêu học tập

- Viết rõ mục tiêu kiểm tra là tồn tại một đường thắng hay mọi trạng thái đang chơi đều còn đường thắng.
- Chọn đủ thành phần trạng thái để phân biệt vị trí giống nhau nhưng khả năng tiếp tục khác nhau.
- Dùng tìm kiếm tiến để liệt kê trạng thái đạt được và tìm kiếm ngược để xác định trạng thái còn khả năng hoàn thành.
- Đưa ra đường tái hiện ngắn dẫn đến một trạng thái mắc kẹt, không chỉ ghi một nhãn “FAIL”.
- Phân biệt kết quả đã duyệt đủ, kết quả chưa biết do hết ngân sách và dữ liệu đầu vào không hợp lệ.
- Lập ca kiểm tra checkpoint, khôi phục trạng thái và bản dựng thực tế mà không phóng đại kết quả của mô hình.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một người thử chơi tìm được lối ra chưa đủ để kết luận màn chơi không có lỗi mắc kẹt. Người đó có thể đã nhặt đúng chìa khóa trước khi đi xuống một lối một chiều. Người chơi khác chọn thứ tự ngược lại, vẫn điều khiển nhân vật bình thường, nhưng không còn cách nào hoàn thành mục tiêu.

Bài học xây dựng một quy trình kiểm tra cho trò chơi nguyên mẫu: mô tả luật thành trạng thái và hành động, tìm một đường hoàn thành, rồi kiểm tra cả những trạng thái có thể đạt tới nhưng không còn đường hoàn thành. Ví dụ xuyên suốt là một câu đố nhà kính hoàn toàn giả lập, gồm phòng, chìa khóa và cổng. Không có nội dung gây hại hay hướng dẫn áp dụng ngoài trò chơi.

Ý chính: kiểm tra một lộ trình thắng trả lời “có cách chơi thành công không?”. Kiểm tra mắc kẹt còn phải trả lời “sau một lựa chọn hợp lệ khác, người chơi có còn cách hoàn thành không?”. Hai câu hỏi cần hai loại bằng chứng.

Bạn cần biết đối tượng/mảng, hàm thuần, hàng đợi và điều kiện rẽ nhánh. Đoạn thực hành chạy bằng JavaScript trong Node.js, không cần thư viện. Kiến thức về đồ thị có hướng sẽ hữu ích nhưng được giải thích ngay tại chỗ.

Phạm vi là thiết kế và kiểm tra một nguyên mẫu trò chơi. Chương trình không chạy engine, không đo kích thước collider, không mô phỏng động học và không thực hiện thử nghiệm với người chơi. Những phần đó vẫn phải được kiểm tra khi chuyển mô hình sang một bản dựng.

## 2. Bốn câu hỏi thường bị gộp thành một

### 2.1. Lối ra có nối với điểm bắt đầu không?

Đây là câu hỏi hình học hoặc tô-pô. Nếu coi phòng là đỉnh, hành lang là cạnh, ta có thể tìm xem có đường nối S tới E hay không.

Nó chưa nói rằng nhân vật đủ khả năng đi qua đường đó. Một cạnh có thể cần chìa khóa, một công tắc có thể ở phía bên kia cổng, hoặc một thùng đồ có thể chặn đường khi bị đẩy sai chỗ. Đồ thị chỉ có phòng thường bỏ mất các điều kiện này.

Một công cụ tìm đường trên lưới có thể hỗ trợ xác minh một phần chuyển động. Chẳng hạn, Godot mô tả AStarGrid2D là công cụ tìm đường trên lưới, với các ô solid và chế độ đi chéo. Công cụ đó không tự biết mục tiêu nhiệm vụ, chìa khóa hay chính sách checkpoint của trò chơi. [Tài liệu AStarGrid2D](https://docs.godotengine.org/en/stable/classes/class_astargrid2d.html)

### 2.2. Có ít nhất một chuỗi hành động dẫn tới thắng không?

Đây là kiểm tra khả năng hoàn thành từ trạng thái ban đầu. Ta cần một **nhân chứng hoàn thành**, tức chuỗi trạng thái và hành động hợp lệ kết thúc ở mục tiêu.

Nếu luật đã được mô hình hóa chính xác, chuỗi này chứng minh có một cách thắng trong mô hình. Nó không chứng minh mọi lựa chọn khác đều có thể cứu vãn. Nghiên cứu Sturgeon-MKIII là một ví dụ công bố cách sinh đồng thời màn và một lượt chơi minh họa khả năng hoàn thành. Bảo đảm về một lượt chơi không nên bị diễn đạt thành bảo đảm về mọi trạng thái trung gian. [Bài báo của Seth Cooper](https://pcgworkshop.com/archive/cooper2023sturgeon.pdf)

### 2.3. Mọi trạng thái có thể đến đều còn một cách hoàn thành không?

Đây là tiêu chí chính của bài:

“Với mỗi trạng thái mà người chơi có thể đạt tới bằng các hành động được mô hình cho phép, tồn tại ít nhất một chuỗi tiếp theo dẫn tới thắng.”

Nó hữu ích với câu đố không muốn người chơi rơi vào ngõ cụt không được báo trước. Người chơi có thể đi vòng, quay lại nhặt đồ hoặc dùng một lối phục hồi đã thiết kế. Miễn còn đường hoàn thành, trạng thái đó chưa phải mắc kẹt theo hợp đồng này.

Từ “còn” rất quan trọng. Một trạng thái không đạt được từ bất kỳ đầu vào được phép nào không phải lỗi softlock có thể tái hiện của lượt chơi đang xét, dù nó vẫn có thể là lỗi dữ liệu hoặc là đầu vào khôi phục cần kiểm tra riêng.

### 2.4. Mọi lượt chơi đều sẽ kết thúc bằng thắng?

Đây là yêu cầu mạnh hơn và thường không mong muốn. Trong một màn hoàn toàn có thể hoàn thành, người chơi vẫn có thể đứng yên hoặc đi qua lại giữa hai phòng mãi mãi.

Không còn ngõ cụt không đồng nghĩa người chơi buộc phải thắng. Ngược lại, một vòng lặp không có đường ra có thể là softlock dù nhân vật vẫn di chuyển và không có vị trí nào “không bấm được gì”.

Bài dùng tiêu chí ở mục 2.3, không dùng tiêu chí “mọi hành vi cuối cùng đều thắng”. Cần thêm giả định công bằng, thời gian hoặc mô hình người điều khiển nếu muốn phân tích yêu cầu tiến triển theo thời gian.

### 2.5. Thua có chủ ý có phải lỗi?

Không phải mọi thất bại đều là lỗi thiết kế. Trò chơi có thể cố ý cho một lượt chơi kết thúc mà không đạt mục tiêu. Tuy nhiên, báo cáo phải nói đúng thuộc tính:

- “Lượt hiện tại không còn đường tới mục tiêu” vẫn là sự thật nếu người chơi đã tiêu hết tài nguyên.
- “Đây là lỗi không chủ ý” là quyết định tiếp theo của nhà thiết kế.
- “Có thể thử lại” chỉ là một đường phục hồi nếu luật khởi động lại thật sự được chỉ rõ, khả dụng và chấp nhận được.

Đừng đổi mọi trạng thái thua thành “thắng” để bộ kiểm tra xanh. Nếu trò chơi chấp nhận một kết thúc thất bại, hãy kiểm tra riêng tính rõ ràng của kết thúc đó và khả năng bắt đầu một lượt mới. Nếu yêu cầu là không softlock trong lượt, hãy đưa chuyển tiếp phục hồi của lượt vào mô hình.

## 3. Đơn vị kiểm tra là trạng thái, không chỉ là vị trí

### 3.1. Hai người đứng cùng một phòng có thể không có cùng tương lai

Xét hai trạng thái:

- C0: ở checkpoint C, chưa có chìa khóa.
- C1: ở checkpoint C, đã có chìa khóa.

Nếu cổng phía trước cần chìa và không có đường quay lại, C1 có thể hoàn thành còn C0 không thể. Một tập visited chỉ lưu tên phòng C sẽ gộp hai trường hợp không tương đương.

Trong ví dụ cơ sở, trạng thái có dạng:

\[
s=(p,k)
\]

Trong đó \(p\) là phòng hiện tại, \(k\) là tập chìa khóa vĩnh viễn đã giữ. Tập chìa có thể được mã hóa bằng bitmask; bitmask là cách biểu diễn, không phải lý do để bỏ bớt luật.

### 3.2. Chỉ đưa vào những gì có thể thay đổi hành động hoặc kết quả

| Thành phần | Khi nào phải có trong trạng thái? | Ví dụ bỏ sót dẫn tới kết luận sai |
|---|---|---|
| Vị trí/vùng đứng | Khi thay đổi hành động đi được | Đứng hai phía khác nhau của cổng một chiều |
| Chìa/vật phẩm bắt buộc | Khi là điều kiện hoặc bị tiêu hao | Đi xuống trước khi nhặt chìa |
| Công tắc/cửa | Khi cùng vị trí có kết nối khác nhau | Đã đóng cổng sau lưng |
| Tài nguyên còn lại | Khi có thể dùng hết trước mục tiêu | Dùng hết năng lượng mở cửa tùy chọn |
| Vị trí vật thể đẩy | Khi thay đổi đường đi hoặc thao tác | Đẩy thùng vào góc không kéo lại được |
| Trạng thái nhiệm vụ | Khi quyết định kết quả hợp lệ | Tới lối ra nhưng chưa xác nhận giao hạt |
| Pha thời gian | Khi một luật hữu hạn phụ thuộc pha | Cửa mở ở pha này và đóng ở pha khác |
| Checkpoint đã lưu | Khi phục hồi phụ thuộc snapshot | Cùng vị trí hiện tại, điểm phục hồi khác nhau |

Màu hiệu ứng trang trí không cần có nếu nó không đổi luật hay mục tiêu. Nhưng “chỉ là giao diện” không có nghĩa luôn có thể bỏ qua: nếu game buộc xác nhận một hộp thoại mới mở cổng, trạng thái xác nhận có liên quan tới tiến triển.

### 3.3. Chuẩn hóa trước khi đưa vào visited

Trong mô hình này, bước vào phòng có chìa tự động nhặt chìa. Vì thế K0 không phải trạng thái ổn định có thể lưu; bước vào K lập tức thành K1.

Quy tắc chuẩn hóa là:

1. Thực hiện chuyển phòng hợp lệ.
2. Hợp tập chìa đang giữ với chìa tại phòng đích.
3. Dùng kết quả để tạo định danh trạng thái.
4. Mới xét visited và mục tiêu.

Nếu lưu K0 rồi chờ một sự kiện nhặt ở vòng sau, bạn đã tạo một mô hình khác. Mô hình đó có thể đúng cho game có nút nhặt riêng, nhưng phải có hành động nhặt, thứ tự và trạng thái trung gian tương ứng.

### 3.4. Đừng dùng phép “có nhiều chìa hơn thì tốt hơn” quá sớm

Trong game chỉ có chìa vĩnh viễn và không có tác dụng bất lợi, có thêm chìa thường không làm mất khả năng đi tiếp. Điều này đôi khi giúp tìm một đường thắng nhanh hơn.

Nhưng để kiểm tra **mọi** trạng thái còn đường thắng, không được vì đã thấy C1 mà bỏ qua C0. C0 chính là phản ví dụ cần tìm. Tối ưu trội trạng thái dành cho bài toán tìm một đường có thể làm mất lỗi trong bài toán kiểm tra toàn bộ.

Nếu có giới hạn túi đồ, vật phẩm tiêu hao hoặc cửa yêu cầu không mang một món, ngay cả giả định “nhiều hơn luôn tốt hơn” cũng không còn đúng.

### 3.5. Hành động phải có tên và hướng

Một cạnh không chỉ là cặp phòng. Nó là một hành động có:

- ID ổn định dùng trong đường tái hiện.
- Phòng xuất phát và phòng đích.
- Điều kiện cần có.
- Hiệu ứng lên trạng thái.
- Quy tắc kết thúc nếu đạt mục tiêu.

Hai hành động có thể dẫn tới cùng trạng thái nhưng có chi phí hay phản hồi khác nhau. Bộ kiểm tra cơ sở giữ cả hai cạnh mang ID riêng. BFS tìm số hành động ít nhất, không tự tìm thời gian chơi ngắn nhất.

## 4. Ví dụ hoàn chỉnh: nhà kính có đường thắng nhưng vẫn có softlock

### 4.1. Dữ kiện đầy đủ

Sáu địa điểm là:

| ID | Vai trò trong câu đố | Luật đặc biệt |
|---|---|---|
| S | Điểm bắt đầu | Không có chìa |
| F | Chỗ rẽ | Chọn đi lấy chìa hoặc xuống C |
| K | Phòng chứa chìa | Nhặt tự động, chìa không bị tiêu hao |
| C | Checkpoint bên dưới | Chưa có hành động reset trong mô hình |
| G | Phía sau cổng | Cần chìa để đi từ C vào G |
| E | Lối ra | Đạt mục tiêu và kết thúc lượt |

Các kết nối:

- S ↔ F.
- F ↔ K.
- F → C là lối xuống một chiều.
- C → G chỉ khi có chìa.
- G → E.
- Không có đường hay nút phục hồi nào khác.

Tên “checkpoint” ở đây chỉ đặt bối cảnh. Nó không tự tạo quyền quay về S, nạp lại túi đồ hay nhặt chìa từ xa.

### 4.2. Một đường thắng hợp lệ

Chuỗi sau hoàn thành:

\[
S0 \rightarrow F0 \rightarrow K1 \rightarrow F1
\rightarrow C1 \rightarrow G1 \rightarrow E1
\]

Điều kiện tại cổng được đáp ứng vì chìa đã ở trong túi từ lúc vào K. Lượt chơi dùng sáu hành động chuyển phòng.

Một phép kiểm tra “tìm thấy E thì dừng” sẽ chấp nhận màn này. Đó là kết luận đúng cho câu hỏi tồn tại đường thắng, nhưng chưa trả lời câu hỏi về softlock.

### 4.3. Đường dẫn tới mắc kẹt

Người chơi cũng được phép đi:

\[
S0 \rightarrow F0 \rightarrow C0
\]

Tại C0, hành động tới G bị chặn vì thiếu chìa. F → C một chiều nên không quay về K được. Không có hành động phục hồi được khai báo. Nhân vật không hỏng input và bản đồ vẫn hiển thị, nhưng mục tiêu không thể đạt được.

Có đúng chín trạng thái đạt được trong mô hình: S0, F0, C0, K1, F1, S1, C1, G1, E1. Đây là tập, thứ tự trình bày không phải thứ tự bắt buộc của mọi lượt chơi. Trong đó chỉ C0 không còn đường hoàn thành.

### 4.4. Một bản sửa nhỏ nhưng có ý nghĩa

Thêm C → F cho phép người quên chìa quay lại. Khi đó:

- Vẫn có chín trạng thái đạt được.
- C0 không biến mất.
- Từ C0 có thể quay về F0, đi K1 rồi xuống C1.
- Không còn trạng thái đạt được nào mất khả năng hoàn thành.

Bản sửa giữ được quyền chọn sai thứ tự nhưng biến sai sót thành một vòng đi thêm. Nó khác với cấm người chơi xuống trước khi nhặt chìa, vốn loại bỏ C0 khỏi không gian trạng thái.

```mermaid
flowchart TD
    S["S: bắt đầu"] <--> F["F: chỗ rẽ"]
    F <--> K["K: tự nhặt chìa vĩnh viễn"]
    F --> C["C: checkpoint bên dưới"]
    C --> Q{"Đã có chìa?"}
    Q -->|"Có"| G["G: qua cổng"]
    G --> E["E: hoàn thành"]
    Q -->|"Chưa"| L["C0: không còn đường thắng"]
    C -. "Bản sửa: thêm lối trở lại" .-> F
```

Sơ đồ chỉ minh họa các quyết định chính. Khi phân tích, phải dùng hai trạng thái C0 và C1 thay vì một nút C chung như hình không gian.


### 4.5. Sản phẩm đầu ra và lý do chọn thiết kế

Sản phẩm là bộ kiểm tra JavaScript tự chứa ở mục 6, nhận mô hình sáu phòng trên và trả đủ status, tập state, nhân chứng thắng cùng đường tái hiện lỗi. Đầu ra nghiệm thu: bản gốc có 9 state và đúng một stranded là C0; bản thêm C → F vẫn có 9 state nhưng không còn stranded. Nếu hết ngân sách, status phải là UNKNOWN, allReachableCanWin và stranded giữ null; startCanWin vẫn có thể true nếu đã lưu một nhân chứng hợp lệ. Không dùng kết quả cắt cụt để chấp nhận toàn bộ màn.

Bốn lựa chọn thiết kế cần giữ khi chuyển ví dụ sang công cụ:

1. **Lưu vị trí cùng túi chìa** để C0 không bị C1 che mất; chỉ lưu tên phòng sẽ xóa chính phản ví dụ.
2. **Chuẩn hóa pickup trước visited** để không sinh K0 giả; hành động nhặt riêng chỉ được thêm nếu game thật yêu cầu nó.
3. **Giữ cả hai đường nhân chứng** để tác giả thấy vì sao màn vừa có thể thắng vừa có thể kẹt, và tái hiện đúng nhánh cần sửa.
4. **Thêm lối phục hồi trong dữ liệu game, không trong đồ thị ngược của bộ phân tích** để bản sửa thực sự đổi quyền di chuyển. Cạnh ngược chỉ giúp suy luận; bản dựng vẫn phải xác nhận C → F khả dụng.

## 5. Tìm kiếm tiến, sau đó tìm kiếm ngược

### 5.1. Tìm toàn bộ trạng thái đạt được

Bắt đầu từ trạng thái đã chuẩn hóa \(s_0\). Dùng hàng đợi:

1. Lấy một trạng thái chưa mở rộng.
2. Liệt kê mọi hành động hợp lệ theo luật.
3. Tính và chuẩn hóa trạng thái đích.
4. Thêm trạng thái chưa gặp vào hàng đợi.
5. Lưu cạnh, cạnh ngược và cha của lần gặp đầu.

Lặp đến khi hàng đợi được xử lý hết. Tập kết quả gọi là \(R\).

Nếu trạng thái mới đạt mục tiêu, có thể lưu nhân chứng thắng ngay. Nhưng đừng dừng duyệt nếu hợp đồng cần tìm softlock ở các nhánh khác. Tìm kiếm theo chiều rộng cho một đường ngắn theo số cạnh trong đồ thị không trọng số; tài liệu của chính dự án NetworkX mô tả phạm vi loại đường đi này. [single_source_shortest_path](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.unweighted.single_source_shortest_path.html)

### 5.2. Tìm trạng thái còn đường hoàn thành

Gọi \(W\) là các trạng thái thắng trong \(R\). Đặt:

\[
V_0 = W
\]

Sau đó lặp:

\[
V_{i+1} = V_i \cup
\{s \in R : \exists t \in V_i,\ (s,t)\text{ là cạnh hợp lệ}\}
\]

Khi tập không tăng nữa, ta có \(V\): mọi trạng thái có ít nhất một đường hữu hạn dẫn tới thắng.

Trong cài đặt, không cần quét lại mọi cạnh nhiều lần. Khởi tạo hàng đợi bằng các trạng thái thắng và duyệt trên **cạnh ngược** đã lưu. Từ t, đi ngược tới s nghĩa là “s có thể đi tới một trạng thái đã biết là cứu được”. Nó không khẳng định nhân vật được phép đi ngược một hành lang một chiều trong game.

Tập mất khả năng hoàn thành là:

\[
B = R \setminus V
\]

- \(s_0 \in V\): có ít nhất một cách thắng từ đầu.
- \(B=\varnothing\): mọi trạng thái đạt được còn ít nhất một cách thắng.
- \(B\ne\varnothing\): cần xem phản ví dụ và chính sách thất bại của game.

### 5.3. Vì sao không chỉ đếm đỉnh không có cạnh ra?

Trong một biến thể, từ S người chơi có thể tới E hoặc đi vào vòng A ↔ B. A và B đều có hành động ra nhưng không có đường tới E. Chúng vẫn nằm trong B.

Tìm kiếm ngược phát hiện cả ngõ cụt đơn lẫn vùng vòng lặp mất khả năng hoàn thành. Nếu cần gom hàng nghìn trạng thái lỗi thành nhóm dễ đọc, có thể phân tích thành phần liên thông mạnh trên đồ thị đạt được. Một thành phần không thắng, không có cạnh đi ra ngoài là vùng đóng; các trạng thái dẫn vào vùng đó cũng có thể thuộc B. [Tài liệu SCC của NetworkX](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.components.strongly_connected_components.html)

### 5.4. Kết luận phụ thuộc việc đã duyệt đủ

Nếu đã chạm giới hạn bộ nhớ hoặc số trạng thái, những cạnh chưa duyệt có thể dẫn từ một “ngõ cụt có vẻ đúng” tới lối ra. Không được dùng đồ thị bị cắt cụt để tuyên bố một trạng thái chắc chắn mắc kẹt.

Chương trình có hai trạng thái tìm kiếm:

- COMPLETE: đã mở rộng đủ mọi trạng thái đạt được trong mô hình hữu hạn.
- UNKNOWN: dừng vì ngân sách, chưa đủ bằng chứng để kết luận toàn bộ.

UNKNOWN vẫn có thể chứa một nhân chứng thắng đã thấy. Khi đó có thể nói “đã tìm được một đường thắng”, nhưng thuộc tính “mọi trạng thái còn đường thắng” phải để chưa biết.

Dữ liệu sai cấu trúc là lỗi đầu vào, không phải UNKNOWN và không phải chứng minh màn không hoàn thành.

## 6. Thực hành chạy được: bộ kiểm tra trạng thái hữu hạn

### 6.1. Hợp đồng của chương trình

Mô hình chỉ có chìa **vĩnh viễn**, phòng và kết nối có hướng. Nó cố ý không chứa vật phẩm tiêu hao, công tắc bật/tắt, đồng hồ, vật thể đẩy hay chuyển động liên tục.

Quy ước:

- Mỗi cạnh là một hành động nguyên tử, thành công xác định.
- Điều kiện need yêu cầu giữ đủ mọi chìa trong danh sách.
- Bước vào phòng tự nhặt mọi chìa tại đó.
- Mục tiêu là tới một phòng và có đủ chìa nếu goal khai báo need.
- Thắng là terminal; liên kết đi ra từ phòng thắng không được dùng sau khi đã thắng.
- Không có wait, restart hoặc restore ẩn.
- Chỉ số vị trí và bitmask chỉ là biểu diễn nội bộ.
- Compiler sao chép và đóng băng dữ liệu, để chỉnh sửa object nguồn không làm đổi đồ thị đang duyệt.
- Ngân sách đếm trạng thái đã lưu và cạnh hợp lệ đã lưu, không phải mili giây CPU.
- Kết quả không có giá trị kiểm định cho luật ngoài hợp đồng trên.

Đầu vào giới hạn 128 phòng, 12 loại chìa và 4.096 cạnh để phạm vi hữu hạn, rõ ràng. Tối đa lý thuyết về cặp vị trí/tập chìa là số phòng nhân \(2^K\); số thực đạt được thường nhỏ hơn. Ngân sách mặc định có thể dừng trước cận đó, khi ấy kết quả là UNKNOWN.

### 6.2. Mã JavaScript tự chứa

Lưu khối dưới thành một tệp JavaScript của bài thực hành rồi chạy bằng Node.js. Các hàm kiểm tra ở cuối cố ý chạy cùng chương trình để bạn có thể sửa một luật và thấy hồi quy ngay. Không cần cài package hay chạy engine.

```javascript
"use strict";

let checks = 0;
function check(ok, message = "check failed") {
  checks += 1;
  if (!ok) throw new Error(message);
}
function same(a, b, message = "values differ") {
  check(JSON.stringify(a) === JSON.stringify(b), message);
}
function throws(fn, fragment) {
  let message = "";
  try { fn(); } catch (e) { message = String(e.message); }
  check(message.includes(fragment), "expected error: " + fragment);
}
function clone(x) { return JSON.parse(JSON.stringify(x)); }

function object(value, allowed, label) {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value) ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(value))) {
    throw new Error(label + ": expected plain object");
  }
  for (const key of Object.keys(value)) {
    if (!allowed.includes(key)) throw new Error(label + ": unknown " + key);
  }
}
function list(value, label, max) {
  if (!Array.isArray(value) || value.length > max) {
    throw new Error(label + ": invalid array");
  }
}
function identifier(value, label) {
  if (typeof value !== "string" ||
      !/^[A-Za-z][A-Za-z0-9_-]{0,31}$/.test(value)) {
    throw new Error(label + ": invalid id");
  }
}
function integer(value, min, max, label) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new Error(label + ": invalid integer");
  }
}

// Pure compiler: copies input, rejects unknown fields and returns frozen data.
// Key order, node order and action order are canonical, not editor-order based.
function compile(raw) {
  object(raw, ["keys", "nodes", "edges", "start", "goals"], "model");
  list(raw.keys, "keys", 12);
  const keys = [...raw.keys];
  keys.forEach(k => identifier(k, "key"));
  if (new Set(keys).size !== keys.length) throw new Error("duplicate key");
  keys.sort();
  const bit = new Map(keys.map((key, i) => [key, 1 << i]));
  function mask(names, label) {
    list(names, label, keys.length);
    let result = 0;
    const seen = new Set();
    for (const name of names) {
      if (!bit.has(name)) throw new Error(label + ": unknown key");
      if (seen.has(name)) throw new Error(label + ": duplicate key");
      seen.add(name);
      result |= bit.get(name);
    }
    return result;
  }

  list(raw.nodes, "nodes", 128);
  if (raw.nodes.length === 0) throw new Error("nodes: empty");
  const nodeRows = raw.nodes.map(node => {
    object(node, ["id", "pickup"], "node");
    identifier(node.id, "node");
    return { id: node.id, pickup: mask(node.pickup === undefined ? [] : node.pickup, "pickup") };
  }).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  const names = nodeRows.map(n => n.id);
  if (new Set(names).size !== names.length) throw new Error("duplicate node");
  const index = new Map(names.map((name, i) => [name, i]));
  function position(name, label) {
    if (!index.has(name)) throw new Error(label + ": unknown node");
    return index.get(name);
  }

  list(raw.edges, "edges", 4096);
  const edges = raw.edges.map(edge => {
    object(edge, ["id", "from", "to", "need"], "edge");
    identifier(edge.id, "action");
    return {
      id: edge.id,
      from: position(edge.from, "from"),
      to: position(edge.to, "to"),
      need: mask(edge.need === undefined ? [] : edge.need, "need")
    };
  }).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  if (new Set(edges.map(e => e.id)).size !== edges.length) {
    throw new Error("duplicate action");
  }
  const outgoing = names.map(() => []);
  edges.forEach(edge => outgoing[edge.from].push(Object.freeze(edge)));

  object(raw.start, ["at", "keys"], "start");
  const start = Object.freeze({
    at: position(raw.start.at, "start"),
    mask: mask(raw.start.keys === undefined ? [] : raw.start.keys, "start keys")
  });
  list(raw.goals, "goals", 128);
  if (raw.goals.length === 0) throw new Error("goals: empty");
  const goals = raw.goals.map(goal => {
    object(goal, ["at", "need"], "goal");
    return Object.freeze({
      at: position(goal.at, "goal"),
      need: mask(goal.need === undefined ? [] : goal.need, "goal need")
    });
  });

  return Object.freeze({
    keys: Object.freeze(keys),
    names: Object.freeze(names),
    pickup: Object.freeze(nodeRows.map(n => n.pickup)),
    outgoing: Object.freeze(outgoing.map(es => Object.freeze(es))),
    start,
    goals: Object.freeze(goals)
  });
}

function label(model, state) {
  return {
    at: model.names[state.at],
    keys: model.keys.filter((_, i) => (state.mask & (1 << i)) !== 0)
  };
}
function enter(model, at, held) {
  return Object.freeze({ at, mask: held | model.pickup[at] });
}
function won(model, state) {
  return model.goals.some(goal => goal.at === state.at &&
    (state.mask & goal.need) === goal.need);
}
function stateId(state) { return state.at + "/" + state.mask; }

// One edge = one abstract player action. All transitions are deterministic.
// Victory is terminal. There is NO hidden wait, restart or checkpoint reset.
function analyze(model, options = {}) {
  object(options, ["maxStates", "maxEdges"], "options");
  const maxStates = options.maxStates ?? 20000;
  const maxEdges = options.maxEdges ?? 100000;
  integer(maxStates, 1, 1000000, "maxStates");
  integer(maxEdges, 0, 4000000, "maxEdges");

  const states = [enter(model, model.start.at, model.start.mask)];
  const seen = new Map([[stateId(states[0]), 0]]);
  const graph = [[]], reverse = [[]];
  const parent = [-1], via = [null];
  let edgeCount = 0, expanded = 0, reason = null;
  let firstGoal = won(model, states[0]) ? 0 : -1;

  expansion:
  for (let head = 0; head < states.length; head += 1) {
    const source = states[head];
    if (!won(model, source)) {
      for (const edge of model.outgoing[source.at]) {
        if ((source.mask & edge.need) !== edge.need) continue;
        const target = enter(model, edge.to, source.mask);
        const key = stateId(target);
        let next = seen.get(key);
        if (next === undefined && states.length >= maxStates) {
          reason = "STATE_BUDGET";
          break expansion;
        }
        if (edgeCount >= maxEdges) {
          reason = "EDGE_BUDGET";
          break expansion;
        }
        if (next === undefined) {
          next = states.length;
          states.push(target);
          seen.set(key, next);
          graph.push([]);
          reverse.push([]);
          parent.push(head);
          via.push(edge.id);
          if (firstGoal === -1 && won(model, target)) firstGoal = next;
        }
        graph[head].push({ to: next, action: edge.id });
        reverse[next].push(head);
        edgeCount += 1;
      }
    }
    expanded += 1;
  }

  function witness(index) {
    if (index < 0) return null;
    const nodes = [], actions = [];
    for (let current = index; current !== -1; current = parent[current]) {
      nodes.push(label(model, states[current]));
      if (via[current] !== null) actions.push(via[current]);
    }
    return { states: nodes.reverse(), actions: actions.reverse() };
  }

  const complete = reason === null;
  let viable = null, stranded = null, deadEnds = null;
  if (complete) {
    const canFinish = new Set();
    const queue = [];
    states.forEach((state, i) => {
      if (won(model, state)) { canFinish.add(i); queue.push(i); }
    });
    for (let head = 0; head < queue.length; head += 1) {
      for (const predecessor of reverse[queue[head]]) {
        if (!canFinish.has(predecessor)) {
          canFinish.add(predecessor);
          queue.push(predecessor);
        }
      }
    }
    viable = states.flatMap((s, i) =>
      canFinish.has(i) ? [label(model, s)] : []);
    stranded = states.flatMap((s, i) =>
      canFinish.has(i) ? [] : [label(model, s)]);
    deadEnds = states.flatMap((s, i) =>
      !won(model, s) && graph[i].length === 0 ? [label(model, s)] : []);
    const firstBad = states.findIndex((_, i) => !canFinish.has(i));
    return {
      status: "COMPLETE", reason: null,
      reached: states.length, edges: edgeCount, expanded,
      startCanWin: firstGoal !== -1,
      allReachableCanWin: stranded.length === 0,
      winningWitness: witness(firstGoal),
      strandedWitness: witness(firstBad),
      reachedStates: states.map(s => label(model, s)),
      viable, stranded, deadEnds
    };
  }

  // Incomplete successor information cannot establish a stranded state.
  return {
    status: "UNKNOWN", reason,
    reached: states.length, edges: edgeCount, expanded,
    startCanWin: firstGoal !== -1 ? true : null,
    allReachableCanWin: null,
    winningWitness: witness(firstGoal),
    strandedWitness: null,
    reachedStates: states.map(s => label(model, s)),
    viable, stranded, deadEnds
  };
}

function fixture(returnPath = false) {
  const raw = {
    keys: ["key"],
    nodes: ["S", "F", "K", "C", "G", "E"].map(id =>
      ({ id, pickup: id === "K" ? ["key"] : [] })),
    edges: [
      { id: "S_F", from: "S", to: "F" },
      { id: "F_S", from: "F", to: "S" },
      { id: "F_K", from: "F", to: "K" },
      { id: "K_F", from: "K", to: "F" },
      { id: "F_C", from: "F", to: "C" },
      { id: "C_G", from: "C", to: "G", need: ["key"] },
      { id: "G_E", from: "G", to: "E" }
    ],
    start: { at: "S", keys: [] },
    goals: [{ at: "E" }]
  };
  if (returnPath) raw.edges.push({ id: "C_F", from: "C", to: "F" });
  return raw;
}
function shortState(s) { return s.at + (s.keys.length ? "1" : "0"); }
function summary(result) {
  return {
    status: result.status,
    reached: result.reached,
    startCanWin: result.startCanWin,
    allReachableCanWin: result.allReachableCanWin,
    stranded: result.stranded === null ? null : result.stranded.map(shortState),
    winning: result.winningWitness?.states.map(shortState) ?? null,
    badRoute: result.strandedWitness?.states.map(shortState) ?? null
  };
}

// --- Named regressions ---
const badRaw = fixture(false);
const before = JSON.stringify(badRaw);
const bad = analyze(compile(badRaw));
const fixed = analyze(compile(fixture(true)));
same(JSON.stringify(badRaw), before, "compiler must not mutate source");
same(bad.reached, 9);
same(bad.startCanWin, true);
same(bad.allReachableCanWin, false);
same(bad.stranded, [{ at: "C", keys: [] }]);
same(bad.deadEnds, [{ at: "C", keys: [] }]);
same(bad.winningWitness.states.map(shortState),
  ["S0", "F0", "K1", "F1", "C1", "G1", "E1"]);
same(bad.strandedWitness.states.map(shortState), ["S0", "F0", "C0"]);
same(fixed.reached, 9);
same(fixed.stranded, []);
same(fixed.allReachableCanWin, true);
check(fixed.winningWitness !== null);
same(fixed.deadEnds, []);

// Restoring a checkpoint is a fresh analysis of a COMPLETE restored snapshot.
const restoreNoKey = fixture(false);
restoreNoKey.start = { at: "C", keys: [] };
const restoreWithKey = fixture(false);
restoreWithKey.start = { at: "C", keys: ["key"] };
same(analyze(compile(restoreNoKey)).startCanWin, false);
same(analyze(compile(restoreWithKey)).winningWitness.states.map(shortState),
  ["C1", "G1", "E1"]);

// A closed loop can be stranded even when it has no dead-end node.
const cycleRaw = {
  keys: [], nodes: ["S", "A", "B", "E"].map(id => ({ id })),
  edges: [
    { id: "to_loop", from: "S", to: "A" },
    { id: "to_win", from: "S", to: "E" },
    { id: "A_B", from: "A", to: "B" },
    { id: "B_A", from: "B", to: "A" }
  ],
  start: { at: "S" }, goals: [{ at: "E" }]
};
const cycle = analyze(compile(cycleRaw));
same(cycle.stranded.map(s => s.at).sort(), ["A", "B"]);
same(cycle.deadEnds, []);
same(cycle.startCanWin, true);
const loopWithExit = clone(cycleRaw);
loopWithExit.edges.push({ id: "B_E", from: "B", to: "E" });
same(analyze(compile(loopWithExit)).stranded, []);

// Terminal victory must not be mistaken for a dead end.
const immediate = {
  keys: [], nodes: [{ id: "S" }], edges: [],
  start: { at: "S" }, goals: [{ at: "S" }]
};
const immediateResult = analyze(compile(immediate), { maxStates: 1, maxEdges: 0 });
same(immediateResult.status, "COMPLETE");
same(immediateResult.startCanWin, true);
same(immediateResult.winningWitness.actions, []);
same(immediateResult.deadEnds, []);

// An unvisited room is not a reachable softlock.
const inaccessible = fixture(true);
inaccessible.nodes.push({ id: "Unused" });
same(analyze(compile(inaccessible)).stranded, []);

// Budget exhaustion is UNKNOWN, never a proof that all branches are safe.
const limited = analyze(compile(fixture(true)), { maxStates: 2 });
same(limited.status, "UNKNOWN");
same(limited.startCanWin, null);
same(limited.stranded, null);
same(limited.allReachableCanWin, null);
const edgeLimited = analyze(compile(fixture(false)), { maxEdges: 0 });
same(edgeLimited.status, "UNKNOWN");
same(edgeLimited.reason, "EDGE_BUDGET");
const goalThenCut = clone(cycleRaw);
goalThenCut.edges[0].id = "z_to_loop";
goalThenCut.edges[1].id = "a_to_win";
const partialWin = analyze(compile(goalThenCut), { maxStates: 2 });
same(partialWin.status, "UNKNOWN");
same(partialWin.startCanWin, true);
same(partialWin.allReachableCanWin, null);

// Static input rejection is distinct from UNKNOWN search.
const invalidGoal = fixture();
invalidGoal.goals[0].at = "Missing";
throws(() => compile(invalidGoal), "unknown node");
const invalidKey = fixture();
invalidKey.edges[0].need = ["missing"];
throws(() => compile(invalidKey), "unknown key");
const duplicateNode = fixture();
duplicateNode.nodes.push({ id: "S" });
throws(() => compile(duplicateNode), "duplicate node");
const duplicateAction = fixture();
duplicateAction.edges.push(clone(duplicateAction.edges[0]));
throws(() => compile(duplicateAction), "duplicate action");
const typo = fixture();
typo.edges[0].needs = ["key"];
throws(() => compile(typo), "unknown needs");
throws(() => analyze(compile(fixture()), { maxStates: 0 }), "maxStates");
throws(() => analyze(compile(fixture()), { maxEdges: NaN }), "maxEdges");
throws(() => compile({ ...fixture(), hiddenRestart: true }), "unknown hiddenRestart");

// Input permutation does not change canonical witnesses.
const shuffled = fixture();
shuffled.nodes.reverse();
shuffled.edges.reverse();
same(summary(analyze(compile(shuffled))), summary(bad));
const compiledCopy = compile(fixture());
check(Object.isFrozen(compiledCopy));
check(Object.isFrozen(compiledCopy.outgoing[0]));
throws(() => { compiledCopy.names[0] = "Changed"; }, "read only");

// Independent matrix oracle: enumerate all 4-node directed graphs without loops.
// No keys here: transitive closure is computed differently from analyzer BFS.
let graphsChecked = 0;
const N = 4;
const pairs = [];
for (let a = 0; a < N; a += 1) {
  for (let b = 0; b < N; b += 1) if (a !== b) pairs.push([a, b]);
}
for (let bits = 0; bits < (1 << pairs.length); bits += 1) {
  const reach = Array.from({ length: N }, (_, a) =>
    Array.from({ length: N }, (_, b) => a === b));
  const raw = {
    keys: [], nodes: ["A", "B", "C", "D"].map(id => ({ id })),
    edges: [], start: { at: "A" }, goals: [{ at: "D" }]
  };
  pairs.forEach(([a, b], i) => {
    if ((bits & (1 << i)) !== 0) {
      // D is terminal in both semantics; outgoing editor links are ignored.
      if (a !== 3) reach[a][b] = true;
      raw.edges.push({ id: "e" + a + "_" + b,
        from: raw.nodes[a].id, to: raw.nodes[b].id });
    }
  });
  for (let k = 0; k < N; k += 1) {
    for (let a = 0; a < N; a += 1) {
      for (let b = 0; b < N; b += 1) {
        reach[a][b] = reach[a][b] || (reach[a][k] && reach[k][b]);
      }
    }
  }
  const result = analyze(compile(raw));
  const reachedNames = raw.nodes.filter((_, i) => reach[0][i]).map(n => n.id);
  const badNames = raw.nodes.filter((_, i) =>
    reach[0][i] && !reach[i][3]).map(n => n.id);
  same(result.status, "COMPLETE");
  same(result.reachedStates.map(s => s.at).sort(), reachedNames);
  same(result.stranded.map(s => s.at).sort(), badNames);
  same(result.startCanWin, reach[0][3]);
  same(result.allReachableCanWin, badNames.length === 0);
  graphsChecked += 1;
}

// Independent expanded-state matrix oracle with one permanent key.
// 64 topologies x 3 pickup rooms x 2 initial inventories = 384 fixtures.
let keyedGraphsChecked = 0;
const keyPairs = [[0, 1], [0, 2], [1, 0], [1, 2], [2, 0], [2, 1]];
for (let bits = 0; bits < 64; bits += 1) {
  for (let pickupAt = 0; pickupAt < 3; pickupAt += 1) {
    for (let initialKey = 0; initialKey < 2; initialKey += 1) {
      const names = ["A", "B", "C"];
      const raw = {
        keys: ["key"],
        nodes: names.map((id, i) => ({
          id, pickup: i === pickupAt ? ["key"] : []
        })),
        edges: [],
        start: { at: "A", keys: initialKey ? ["key"] : [] },
        goals: [{ at: "C", need: ["key"] }]
      };
      keyPairs.forEach(([a, b], i) => {
        if ((bits & (1 << i)) !== 0) raw.edges.push({
          id: "edge_" + i, from: names[a], to: names[b],
          need: i % 2 === 0 ? ["key"] : []
        });
      });
      const matrix = Array.from({ length: 6 }, (_, a) =>
        Array.from({ length: 6 }, (_, b) => a === b));
      for (let room = 0; room < 3; room += 1) {
        for (let has = 0; has < 2; has += 1) {
          if (room === 2 && has === 1) continue; // terminal C1
          for (const edge of raw.edges) {
            if (edge.from !== names[room]) continue;
            if (edge.need.length && has === 0) continue;
            const targetRoom = names.indexOf(edge.to);
            const targetHas = has || targetRoom === pickupAt ? 1 : 0;
            matrix[room * 2 + has][targetRoom * 2 + targetHas] = true;
          }
        }
      }
      for (let k = 0; k < 6; k += 1) {
        for (let a = 0; a < 6; a += 1) {
          for (let b = 0; b < 6; b += 1) {
            matrix[a][b] = matrix[a][b] || (matrix[a][k] && matrix[k][b]);
          }
        }
      }
      const start = initialKey || pickupAt === 0 ? 1 : 0;
      const reachedLabels = [], strandedLabels = [];
      for (let state = 0; state < 6; state += 1) {
        if (matrix[start][state]) {
          const text = names[Math.floor(state / 2)] + (state % 2);
          reachedLabels.push(text);
          if (!matrix[state][5]) strandedLabels.push(text);
        }
      }
      const result = analyze(compile(raw));
      same(result.reachedStates.map(shortState).sort(), reachedLabels);
      same(result.stranded.map(shortState).sort(), strandedLabels);
      same(result.startCanWin, matrix[start][5]);
      same(result.allReachableCanWin, strandedLabels.length === 0);
      keyedGraphsChecked += 1;
    }
  }
}
const nullPickup = fixture();
nullPickup.nodes[0].pickup = null;
throws(() => compile(nullPickup), "invalid array");

console.log(JSON.stringify({
  bad: summary(bad),
  repaired: summary(fixed),
  closedLoop: {
    stranded: cycle.stranded.map(s => s.at).sort(),
    deadEnds: cycle.deadEnds.length
  },
  exhaustiveNoKeyGraphs: graphsChecked,
  exhaustiveKeyFixtures: keyedGraphsChecked,
  checks
}, null, 2));

```

### 6.3. Kết quả quan trọng khi chạy

Lần chạy của mã đi kèm cho các trường chính sau:

| Trường | Màn ban đầu | Thêm C → F |
|---|---|---|
| status | COMPLETE | COMPLETE |
| reached | 9 | 9 |
| startCanWin | true | true |
| allReachableCanWin | false | true |
| stranded | C0 | Rỗng |
| Đường tái hiện lỗi | S0 → F0 → C0 | Không có |
| Đường thắng | S0 → F0 → K1 → F1 → C1 → G1 → E1 | Cùng đường thắng ngắn |

Phần closedLoop báo A và B là stranded nhưng deadEnds bằng 0. Điều đó xác nhận bộ kiểm tra không chỉ tìm các phòng “không có cạnh ra”.

Cuối output có:

- exhaustiveNoKeyGraphs: 4096.
- exhaustiveKeyFixtures: 384.
- checks: 22062.

Đây là số ca và số lời kiểm tra do chính chương trình thực hiện, không phải số màn đã chạy trong engine hay số người chơi đã tham gia. Bộ oracle ma trận và bộ tìm kiếm dùng cách tính khác nhau, nhưng chúng vẫn kiểm tra cùng một mô hình trừu tượng, không phải vật lý của trò chơi.

### 6.4. Các phần quan trọng của cài đặt

**Compiler không tự đoán lỗi chính tả.** Một edge có needs thay vì need bị từ chối. Nếu lặng lẽ bỏ qua trường đó, một cổng bắt buộc có thể trở thành cổng mở, làm bộ kiểm tra đưa ra đường thắng giả.

**Canonical hóa thứ tự.** Node, chìa và cạnh được sắp theo ID trước khi tạo chỉ số. Đổi thứ tự dữ liệu biên tập không làm đổi nhân chứng ngắn được chọn trong bài này. Điều đó hỗ trợ so sánh báo cáo và tránh diff không liên quan.

**Lưu cha chỉ ở lần gặp đầu.** Một trạng thái có thể đến từ nhiều đường. BFS chỉ cần một cha để tạo đường ngắn nhất theo số hành động tới trạng thái đó. Các cạnh khác vẫn được lưu cho phân tích khả năng hoàn thành.

**Không mở rộng sau thắng.** Nếu thiết kế cho phép trở lại sau màn kết quả, cần mô hình trạng thái kết quả và hành động trở lại rõ ràng. Ví dụ ở đây kết thúc ngay ở mục tiêu, nên một node thắng không phải ngõ cụt lỗi dù không có cạnh hoạt động.

**Không đánh đồng giới hạn với thất bại.** Nếu mới lưu hai trạng thái rồi cạn ngân sách, chưa tìm thấy E không có nghĩa E không thể tới được. Nếu đã thấy E trước khi cạn ngân sách, một đường thắng được xác nhận trong mô hình nhưng các nhánh khác vẫn chưa được kiểm tra đủ.

**Cạnh ngược chỉ phục vụ phân tích.** reverse[next] chứa những state đi vào next, không chứa các thao tác đi lùi cho nhân vật. Thêm vào reverse không phải bản sửa cho game; phải thêm cạnh C_F vào dữ liệu thiết kế thì game mới có lối quay lại theo mô hình.

### 6.5. Cách đọc đường tái hiện

strandedWitness gồm danh sách state và action. Với lỗi C0, người sửa cần:

1. Bắt đầu đúng layout và cấu hình luật.
2. Tại S chưa có chìa.
3. Thực hiện S_F rồi F_C.
4. Xác nhận vị trí C và túi không có chìa.
5. Thử những hành động mà game thật báo là có thể dùng.
6. So sánh successor thực tế với tập successor mô hình.

Nếu game thật có nút quay lại chỗ rẽ, vấn đề có thể ở mô hình thiếu luật. Nếu game thật không có nút đó, phản ví dụ đã chỉ đúng một lựa chọn thiết kế cần xử lý.

Đường tái hiện ngắn giảm thời gian thử lại. Nó không nhất thiết là lộ trình người chơi thường chọn nhất. Muốn biết tần suất và mức khó nhận ra, cần quan sát những lượt thử chơi phù hợp.

## 7. Chọn bản sửa theo trải nghiệm, không chỉ theo màu xanh của bộ kiểm tra

Với ca nhà kính, có nhiều cách loại bỏ softlock nhưng mỗi cách đổi trải nghiệm khác nhau.

| Bản sửa độc lập trên màn ban đầu | Số trạng thái đạt được | Số trạng thái mất đường thắng | Đánh đổi |
|---|---:|---:|---|
| Không sửa | 9 | 1 | Người xuống sớm mất đường hoàn thành |
| Thêm C → F | 9 | 0 | Giữ lựa chọn sai thứ tự, phải đi thêm một vòng |
| F → C cũng yêu cầu chìa | 8 | 0 | Không cho xuống sớm; cần phản hồi lý do bị chặn |
| Chuyển chìa từ K sang C, nhặt tự động | 6 | 0 | Bỏ yêu cầu nhớ lấy chìa ở nhánh trước |
| Thêm hành động C → S giữ nguyên túi đồ | 9 | 0 | Có lối quay về đầu theo luật đã khai báo |

Các con số trên áp dụng **riêng từng bản sửa**, không cộng dồn. Bản sửa C → S trong bảng là một cạnh di chuyển trừu tượng không đổi chìa. Nó chưa phải hệ thống restart hoàn chỉnh có khôi phục world.

### 7.1. Loại bỏ trạng thái xấu hay tạo đường phục hồi?

Hai hướng chính:

- **Ngăn từ trước:** không cho thực hiện hành động dẫn tới trạng thái không thể cứu, nếu việc chặn phù hợp thế giới và được giải thích rõ.
- **Cho sửa sai:** vẫn cho thực hiện nhưng cung cấp đường quay lại hoặc khôi phục hợp lệ.

Chặn một nhánh có thể làm màn khó hiểu nếu người chơi không biết thiếu điều kiện gì. Đường phục hồi có thể làm tăng quãng đi lại đến mức mệt mỏi. Bộ kiểm tra chỉ xác định tính tồn tại; người thiết kế phải đánh giá chi phí và độ rõ của đường đó.

### 7.2. Một đường tồn tại không có nghĩa một đường hợp lý

Giả sử từ C0 có thể trở về S0 nhưng phải đi qua hai mươi phòng trống. Kết quả “mọi trạng thái còn đường thắng” vẫn đúng. Nó chưa đánh giá:

- Người chơi có biết lối trở về không.
- Có thao tác thay thế phù hợp phương án điều khiển đang dùng không.
- Có phải lặp lại phần hướng dẫn đã hiểu quá nhiều lần không.
- Tốc độ chạy, cỡ nhân vật và góc camera có khiến đường quay lại khó chịu không.
- Lối đó có phụ thuộc một thao tác chỉ một nhóm nhỏ thực hiện được không.

Sau khi loại bỏ lỗi logic, có thể đo thêm độ dài phục hồi theo hành động, thời gian ước tính hoặc chi phí tài nguyên. Nếu dùng trọng số, cần thuật toán phù hợp thay vì gọi độ dài BFS là “chi phí nhỏ nhất”.

### 7.3. Đừng sửa bằng cách trao bí mật cho bộ kiểm tra

Một đường thắng giả có thể xuất hiện nếu bộ kiểm tra:

- Cho phép đi qua cổng khi chìa đang ở một phòng bất kỳ chứ không trong túi.
- Cho phép dùng vật phẩm đã bị tiêu hao.
- Tự nạp lại checkpoint khi thiếu đồ.
- Bỏ qua khoảng cách tương tác.
- Bật lại công tắc đã bị khóa.
- Cho chọn một trạng thái trước đó từ lịch sử như thể có nút quay ngược thời gian.

Mỗi hành động trên chỉ hợp lệ nếu trò chơi thật có luật tương ứng. “Bot giải được” không phải bằng chứng khi bot đang chơi một phiên bản luật dễ hơn người chơi.

### 7.4. Tái kiểm tra cả nhánh cũ và nhánh sửa

Sau khi thêm C → F:

1. Giữ ca lỗi S0 → F0 → C0 làm hồi quy.
2. Xác nhận C0 giờ có đường hoàn thành.
3. Chạy lại đường thắng cũ, bảo đảm không bị phá.
4. Kiểm tra biến thể dữ liệu thiếu chìa, sai ID hoặc điều kiện cổng sai.
5. Đưa đường C → F vào bản dựng và xác nhận thật sự đi được.
6. Kiểm tra checkpoint không lưu một snapshot khác với trạng thái đã kiểm tra.

Không chỉ xác nhận “đã thêm cạnh” trong editor. Một liên kết mô hình và một lối di chuyển vật lý có thể lệch nhau.

## 8. Checkpoint và khôi phục: đầu vào khác cũng cần chứng minh

### 8.1. Checkpoint không phải một vị trí đơn lẻ

Một snapshot có thể cần:

- Vị trí nhân vật và phương án đặt lại nếu chỗ đó không còn hợp lệ.
- Chìa, vật phẩm nhiệm vụ và tài nguyên liên quan.
- Trạng thái cửa, công tắc và các vật thể đã nhặt.
- Mục tiêu đang theo dõi.
- Các quy tắc giữ nguyên hoặc xóa hiệu ứng tạm.
- Phiên bản schema, layout và cấu hình luật.
- Danh tính checkpoint, không chỉ tọa độ gần nhất.

Tài liệu Godot về lưu game bắt đầu từ việc xác định các đối tượng bền vững và dữ liệu cần giữ. Đó là quyết định dữ liệu ứng dụng, không phải hệ quả tự động của việc gọi hàm đọc JSON. [Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html)

Trong bài, C1 phục hồi với chìa có đường C1 → G1 → E1. C0 phục hồi không chìa thì không có đường trong màn ban đầu. Cùng tên checkpoint C chưa đủ để kết luận.

### 8.2. Kiểm tra mọi loại đầu vào được phép

Một mô hình duyệt từ S0 chỉ bao phủ trạng thái đạt được từ S0 theo luật của nó. Game thật có thể tạo trạng thái từ những nguồn khác:

- New Game với lựa chọn độ khó khác.
- Restore checkpoint.
- Tiếp tục save cũ sau cập nhật.
- Bắt đầu trực tiếp một màn qua màn chọn chế độ.
- Debug spawn được dùng trong quy trình kiểm thử.

Mỗi đầu vào thuộc sản phẩm cần được chuẩn hóa và kiểm tra. Debug spawn cố ý bỏ điều kiện có thể bị đánh dấu ngoài phạm vi sản phẩm, nhưng không nên lẫn báo cáo với New Game hợp lệ.

Nếu dùng nhiều start state, có thể duyệt hợp các nguồn trong một đồ thị, nhưng vẫn cần giữ nhãn nguồn của phản ví dụ. Với bài thực hành nhỏ, chạy analyze riêng từ từng snapshot giúp người học đọc kết quả rõ hơn.

### 8.3. Ví dụ lỗi restore hợp lệ cấu trúc nhưng sai ngữ nghĩa

Snapshot nói:

- at: C.
- keys: rỗng.
- Bản world coi chìa ở K đã bị nhặt.

Tệp vẫn có thể parse bình thường và mọi ID đều tồn tại. Nhưng đây là trạng thái khác mô hình chìa vĩnh viễn cơ sở: chìa không nằm trong túi cũng không còn ở K. Ngay cả khi thêm C → F, người chơi có thể vẫn không lấy lại được.

Muốn mô hình trạng thái đó, cần biểu diễn cả trạng thái vật phẩm trong world và quy tắc nhặt. Không được dùng kết quả “C → F sửa được” của mô hình cũ làm bằng chứng cho snapshot mới.

Bản sửa sản phẩm có thể là:

- Lưu nhân vật và world thành một snapshot nhất quán.
- Xác minh invariant “chìa đã lấy thì chìa vẫn được sở hữu hoặc hiệu ứng cửa tương ứng đã được áp dụng”.
- Migration save theo phiên bản.
- Fallback khôi phục đã xác định rõ khi snapshot không còn dùng được.

Không nên lặng lẽ trao vật phẩm hay đổi checkpoint mà không thiết kế ý nghĩa và phản hồi của sự phục hồi.

### 8.4. Chuyển tiếp phục hồi phải khả dụng thật

Một nút “thử lại checkpoint” chỉ cứu được nếu:

- Nút vẫn truy cập được khi game mất tiến triển.
- Input không bị một modal mồ côi giữ.
- Khôi phục không bị callback cũ ghi đè.
- Snapshot không lặp lại chính trạng thái bị kẹt.
- Người chơi được biết phần nào sẽ mất hoặc giữ.
- Thời gian chờ có lối xử lý lỗi, không chờ vô hạn.

Bộ đồ thị có thể mô hình reset như một hành động, nhưng không tự kiểm tra những điều kiện UI, bất đồng bộ hay dữ liệu đĩa trên. Chúng cần kiểm thử riêng ở adapter và bản dựng.

## 9. Mở rộng đúng: vật phẩm tiêu hao, công tắc và thời gian

### 9.1. Vật phẩm tiêu hao làm đổi cả trạng thái lẫn chuyển tiếp

Giả sử một vé dùng một lần có thể mở cổng tùy chọn hoặc cổng tới lối ra. Một trạng thái “đã từng nhặt vé” không đủ. Phải biết vé còn bao nhiêu và vé trong world còn hay đã hết.

Một mở rộng tối thiểu có thể là:

\[
s=(p,n,c)
\]

Trong đó \(n\) là số vé còn trong túi, \(c\) ghi vé trong world đã được thu hay chưa. Dùng vé làm giảm n; quay lại nơi cũ không tự sinh thêm vé nếu c đã được đánh dấu thu.

Không thể chỉ thêm thao tác xóa bit vào mã hiện tại. enter hiện hợp bit pickup mỗi lần vào phòng. Nếu giữ nguyên nó rồi tiêu bit ở cổng, quay lại phòng sẽ tạo chìa vô hạn. Cần thay cả luật pickup và không gian trạng thái.

### 9.2. Công tắc cần nhớ cấu hình, không phải chỉ nhớ đã đi qua

Cửa mở theo công tắc bật/tắt có thể yêu cầu bit switch. Hai state cùng phòng, cùng chìa nhưng switch khác nhau phải được giữ riêng nếu tập hành động khác.

Một lỗi thường gặp là ghi “đã gặp công tắc” thay cho trạng thái hiện tại của nó. Người chơi bật rồi tắt, còn bộ kiểm tra vẫn coi cửa mở. Hãy mô tả hiệu ứng toggle và đánh giá điều kiện cửa từ cùng một snapshot.

Nếu thay đổi nhiều công tắc trong một thao tác, xác định tính nguyên tử. Trạng thái trung gian có được quan sát hoặc lưu không? Nếu có, nó có thể tạo lỗi không thấy trong một chuyển tiếp gộp.

### 9.3. Vật thể đẩy có thể khiến không gian trạng thái tăng nhanh

Với m vật thể và n ô, một cận thô là \(n^{m+1}\) trước khi loại các tổ hợp đè nhau và vị trí không hợp lệ. Chỉ giữ vị trí nhân vật là quá ít, nhưng duyệt mọi tọa độ thực là không khả thi.

Có thể bắt đầu bằng mô hình ô rời rạc và số lượng vật thể nhỏ, sau đó:

- Loại cấu hình chồng nhau.
- Chuẩn hóa danh tính những vật thể thật sự hoán đổi được.
- Giữ lại vật thể có thuộc tính khác nhau.
- Dùng fixture đẩy vào góc, chặn cửa, chặn điểm reset.
- Xác minh phép gộp trạng thái không xóa một cách cứu hoặc tạo một cách cứu giả.

Nếu hai thùng khác màu nhưng luật không khác, có thể đổi chỗ danh tính mà tương lai không đổi. Nếu một thùng là vật phẩm nhiệm vụ, không được gộp tùy tiện.

### 9.4. Thời gian không chỉ là một cạnh “đợi”

Một cổng định kỳ có thể biểu diễn bằng pha hữu hạn nếu chu kỳ và hành động thật sự rời rạc. Khi đó cần lưu pha và cập nhật nó sau mỗi hành động theo luật.

Nhưng một cạnh wait tự lặp không tự chứng minh:

- Callback engine cuối cùng sẽ chạy.
- Một request mạng sẽ được trả về.
- Cửa sẽ mở dù đồng hồ đang pause.
- Input giữ/toggle thực sự tạo được hành động cần thiết.
- Người chơi có thể thực hiện một thao tác trong cửa sổ rất hẹp.

Nếu mục tiêu là thời hạn, phải lưu đủ thời gian hoặc một trừu tượng bảo toàn thuộc tính đó. Kiểm tra “có một đường hữu hạn” không đo khả năng phản ứng hay độ trễ hiển thị.

### 9.5. Nhiều kết quả ngoài quyền người chơi cần bài toán mạnh hơn

Mô hình cơ sở coi mỗi hành động dẫn tới đúng một state. Nếu một thao tác có thể sinh ngẫu nhiên nhiều kết quả, tìm kiếm thường sẽ chọn một kết quả thuận lợi để chứng minh tồn tại đường.

Điều này trả lời “có một kết quả may mắn dẫn tới thắng”, không nhất thiết trả lời “người chơi có chiến lược bảo đảm thắng trước mọi kết quả”.

Khi cần bảo đảm theo đối kháng hoặc môi trường không xác định, phải phân biệt:

- Nút người chơi chọn hành động.
- Các kết quả mà môi trường có thể chọn sau hành động đó.
- Điều kiện tồn tại hành động mà mọi kết quả còn cứu được.

Đó không còn là chỉ lấy reverse reachability thông thường. Đừng đổi nhãn kết quả của mã bài này thành chứng minh chiến lược tổng quát.

Phân tích logic trạng thái, invariant và chu kỳ không tiến triển là các chủ đề quen thuộc trong kiểm chứng mô hình. Tài liệu chính thức của SPIN phân biệt mô phỏng và kiểm tra trạng thái; bài này chỉ mượn cách đặt câu hỏi rõ ràng, không triển khai hay chạy SPIN. [Concise Promela Reference](https://spinroot.com/spin/Man/Quick.html)

## 10. Từ mô hình sang engine: đối chiếu hợp đồng ở ranh giới

### 10.1. Một cạnh trừu tượng phải có chứng cứ thực thi

“Mô hình có cạnh F_C” nghĩa là luật trừu tượng cho phép đi. Trong engine, hãy kiểm tra:

- Collider/độ cao/khoảng trống có cho nhân vật hiện tại đi được không.
- Tương tác ở đúng khoảng cách và góc camera có phát hiện được không.
- Animation kết thúc có xác nhận chuyển state hay chỉ phát hiệu ứng.
- Thành công có được commit đúng một lần không.
- Nhặt chìa và chuyển phòng có cùng thứ tự như enter không.
- Mục tiêu có được đánh giá sau cập nhật trạng thái cần thiết không.

Chương trình bài này không có bộ motor để tự chứng minh các điều trên. Nó cung cấp danh sách đường cần thử và các state cần so sánh.

### 10.2. Tạo adapter thử lại đường nhân chứng

Một adapter thử nghiệm có thể:

1. Nạp layout cùng phiên bản và cấu hình nhân vật.
2. Đặt state hợp lệ ban đầu qua API dành cho test.
3. Với mỗi action ID, yêu cầu game thực hiện thao tác.
4. Chờ điều kiện xác nhận cụ thể hoặc timeout.
5. Đọc state thật đã commit, không đọc một label UI đang trễ.
6. Chuẩn hóa state thật theo cùng schema trừu tượng.
7. So sánh với state dự kiến trước khi tiếp tục.

Nếu không khớp, dừng tại bước đầu tiên và lưu lý do. Đừng tiếp tục ép state theo mô hình sau mỗi bước, vì như thế có thể che việc thao tác game thật chưa bao giờ thành công.

Đây là quy trình đề xuất, chưa có adapter engine nào trong mã bài. Một test thất bại cần phân loại: mô hình sai, adapter sai, dữ liệu lệch phiên bản hay hành vi engine sai.

### 10.3. Mô hình quá dễ và mô hình quá chặt

- Nếu mô hình cho phép nhiều hành động hơn bản dựng, nó có thể tìm đường thắng giả. Một kết quả xanh có thể không có ý nghĩa cho game thật.
- Nếu mô hình thiếu hành động bản dựng cho phép, nó có thể báo softlock giả.
- Nếu mô hình bỏ qua một hành động gây mất tài nguyên, nó có thể bỏ sót softlock thật ở một lựa chọn mà tester chưa thử.
- Nếu điều kiện thắng mô hình yếu hơn sản phẩm, tới E chưa chắc hoàn thành.

Để nói bảo đảm nào được giữ giữa mô hình và game, cần chứng minh quan hệ tương ứng phù hợp. Với nguyên mẫu nhỏ, đối chiếu có hệ thống từng loại chuyển tiếp thường thực tế hơn việc tuyên bố bao phủ toàn bộ engine.

### 10.4. Tách lỗi logic và lỗi khả năng nhận biết

Người chơi đứng ở C1 nhưng không nhìn thấy cổng G có thể báo “bị kẹt”. Bộ kiểm tra logic cho biết còn đường, nhưng phản hồi đó vẫn quan trọng.

Kiểm tra thêm:

- Điểm định hướng có xuất hiện trước khi buộc quyết định không.
- Thông báo thiếu chìa có nói đúng sự thật đang có không.
- Nút tương tác có hiện với phương án điều khiển thay thế không.
- Cỡ chữ và camera có làm mất gợi ý không.
- Reset có giải thích rõ thay đổi và có thể hủy không.

Phản hồi “không biết làm gì” không nên bị bác bỏ chỉ vì đã có một witness trong máy tính. Nó thuộc một lớp bằng chứng khác cần quan sát và cải thiện.

## 11. Thiết kế bộ kiểm tra theo nhiều tầng

### 11.1. Tầng dữ liệu

Trước tìm kiếm, kiểm tra ID trùng, cạnh trỏ sai, tên chìa không tồn tại, mục tiêu rỗng và trường không hỗ trợ. Phân biệt lỗi layout với lỗi công cụ.

Việc từ chối dữ liệu không phải kết luận “màn không thắng được”. Nó là “chưa thể phân tích màn theo hợp đồng”. Báo lỗi đủ rõ để sửa nguồn, không tự tạo phòng hay chìa còn thiếu.

### 11.2. Tầng mô hình hữu hạn

Chạy cả:

- Màn thắng ngay ở state đầu.
- Màn không có đường thắng.
- Có đường thắng nhưng có nhánh mất khả năng hoàn thành.
- Vòng kín không thắng nhưng vẫn có cạnh ra tại từng state.
- Màn có vòng tự do nhưng vẫn có đường tới thắng.
- Phòng lỗi không đạt được từ start.
- Hai state cùng vị trí, khác chìa.
- Ngân sách hết trước và sau khi thấy một mục tiêu.
- Đổi thứ tự dữ liệu không làm đổi ý nghĩa.

Mã đi kèm duyệt 4.096 đồ thị nhập có bốn node, không có chìa, và 384 cấu hình ba node/một chìa. Bộ oracle ma trận tính đóng bắc cầu độc lập với thuật toán BFS/duyệt ngược, giúp phát hiện lỗi cài đặt. Nó không bao phủ mọi mô hình mười hai chìa hay mọi cơ chế game.

### 11.3. Tầng engine và dữ liệu xuất bản

Chạy lại nhân chứng thắng và nhân chứng lỗi trên đúng bản dựng đích. Đối chiếu phiên bản layout, điều kiện cửa, vật phẩm, collider, checkpoint và mục tiêu.

Kiểm tra thay đổi chỉ ảnh hưởng hình ảnh vẫn có thể làm thay đổi hành vi nếu:

- Art mới đưa collider vào đường cũ.
- Một mesh che gợi ý tương tác.
- Prefab cửa dùng cấu hình mặc định khác.
- Điểm spawn bị dời ra ngoài vùng đứng hợp lệ.
- Một animation event đổi thời điểm commit.

Những lỗi này không được bao phủ bởi việc file mô hình chưa đổi.

### 11.4. Tầng thử chơi tự nguyện

Với nhiệm vụ cụ thể, quan sát người chơi:

- Hiểu mục tiêu mà không được người hướng dẫn giải hộ.
- Thử một nhánh khác đường tác giả định sẵn.
- Phát hiện thiếu vật phẩm và tìm đường phục hồi.
- Dùng pause/reset và phương án điều khiển thay thế.
- Giải thích điều gì khiến họ nghĩ mình mất tiến triển.

Không cần cố làm họ bối rối hoặc giữ họ tiếp tục khi muốn dừng. Ghi nhận kết quả “dừng”, “cần trợ giúp”, “không thấy mục tiêu” riêng thay vì biến tất cả thành thời gian hoàn thành.

Một lượt quan sát có thể chỉ ra lỗi mới, nhưng không chứng minh toàn bộ không gian trạng thái sạch. Ngược lại, kiểm tra toàn trạng thái không chứng minh trải nghiệm dễ hiểu.

## 12. Ngân sách, tái hiện lỗi và cổng kiểm tra nội dung

### 12.1. Chi phí của tìm kiếm

Gọi R là số state đạt được và T là số cạnh hợp lệ giữa chúng. Khi đồ thị đã có, tìm kiếm tiến và tìm kiếm ngược dùng bộ nhớ tỷ lệ với R + T. Trong chương trình, ngoài T còn có chi phí thử điều kiện của các cạnh đi ra ở từng state; cạnh bị chặn vẫn phải được kiểm tra.

Compiler còn có chi phí sắp thứ tự và kiểm tra dữ liệu. Các giới hạn maxStates/maxEdges là giới hạn tài nguyên mô hình, không phải cam kết thời gian thực. Đổi máy hoặc engine không biến 100.000 cạnh thành một số mili giây cố định.

Không dùng thời gian chạy nhanh của màn sáu phòng để dự đoán chi phí cho màn có hàng chục vật phẩm, thùng đồ và công tắc.

### 12.2. Hết ngân sách phải hiện rõ trong báo cáo

Một cổng kiểm tra thực dụng có thể phân loại:

| Loại kết quả | Điều được phép kết luận | Bước tiếp theo |
|---|---|---|
| Lỗi schema | Chưa phân tích được dữ liệu | Sửa nguồn hoặc contract công cụ |
| COMPLETE, không có đường thắng | Không thắng được trong mô hình từ start này | Kiểm tra mô hình rồi sửa thiết kế |
| COMPLETE, có đường thắng và có B | Có lựa chọn dẫn tới mất khả năng hoàn thành | Xem witness và chính sách thất bại |
| COMPLETE, B rỗng | Mọi state đạt được còn đường thắng trong mô hình | Tiếp tục đối chiếu engine và thử chơi |
| UNKNOWN, chưa có witness | Chưa biết có đường thắng không | Tăng ngân sách, giảm mô hình hợp lệ hoặc chia bài toán |
| UNKNOWN, có witness | Có một đường thắng; toàn bộ nhánh chưa được chứng minh | Không gắn nhãn “không softlock” |

Nếu sinh nội dung thủ tục cần màn dùng ngay, một fallback thủ công đã được kiểm tra là lựa chọn thiết kế có thể dùng khi UNKNOWN hoặc bộ sinh hết lần thử. Bộ kiểm tra không được tự đổi mục tiêu hay bỏ luật để làm một màn được chấp nhận.

### 12.3. Snapshot bất biến trong một lần phân tích

Đừng để công cụ đọc từng cửa từ scene đang chỉnh sửa trong khi duyệt. Báo cáo có thể trộn cạnh của hai phiên bản và tạo một lộ trình chưa từng tồn tại.

Quy trình:

1. Chụp dữ liệu cần thiết.
2. Xác minh schema và phiên bản.
3. Tạo mô hình bất biến.
4. Phân tích snapshot đó.
5. So sánh phiên bản hiện tại trước khi gắn kết quả vào bản dựng.
6. Nếu đã đổi, giữ báo cáo cũ như lịch sử, không gọi là kết quả của bản mới.

Mã compile đóng băng các mảng đã sao chép để minh họa tính bất biến. Nó không quản lý revision của một editor hay tính hash file. Phần tích hợp cần tự bổ sung danh tính dữ liệu tương ứng.

### 12.4. Một seed chưa đủ để tái hiện mọi thứ

Với màn được sinh, lưu tối thiểu:

- Seed và phiên bản bộ sinh.
- Phiên bản luật và cấu hình.
- Layout chuẩn hóa khi khả thi.
- Start state đã chuẩn hóa.
- Hạn mức tìm kiếm và lý do dừng.
- Action witness và state đầu tiên không khớp.
- Phiên bản bản dựng dùng để tái hiện.

Godot ghi rõ thuật toán bên trong RandomNumberGenerator là chi tiết triển khai. Do đó, đừng coi cùng một seed là cam kết bản đồ giống nhau qua mọi phiên bản engine hoặc thay đổi bộ sinh. [RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html)

Ca sáu phòng trong bài là dữ liệu viết tay. Nó không có seed bộ sinh, và không nên tự gán một seed rồi gọi đó là nguyên nhân lịch sử của lỗi.

## 13. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Kiểm tra/sửa cụ thể |
|---|---|---|
| Bộ giải có đường thắng nhưng người chơi xuống sớm bị kẹt | Dừng ngay khi gặp mục tiêu đầu tiên | Duyệt đủ R rồi tính R trừ V; giữ ca chọn nhánh sai thứ tự |
| Kết quả thay đổi theo thứ tự duyệt phòng | visited chỉ dùng vị trí hoặc có mutation ngầm | Dùng định danh đầy đủ, snapshot bất biến; đảo thứ tự input để thử |
| Không báo vòng A ↔ B bị kẹt | Chỉ tìm state không có cạnh ra | Dùng tìm kiếm ngược từ mọi state thắng |
| Thắng ngay bị báo dead end | Không tách terminal thắng khỏi state đang chơi | Kiểm tra mục tiêu trước khi xét cạnh ra |
| Màn luôn xanh sau khi thêm tính năng reset | Reset được giả định nhưng UI không gọi được | Mô hình hóa hành động rõ; kiểm tra input/focus và snapshot thật |
| Cổng mở dù người chơi thiếu đồ | need bị viết sai hoặc kiểm tra world thay vì túi | Từ chối trường lạ; thử ca at=C, keys=[] |
| UNKNOWN bị báo thành không có đường | Hết ngân sách được gộp với hàng đợi rỗng | Giữ trạng thái và reason riêng, không ép null thành false |
| C0 bị bỏ qua khi C1 đã gặp | Dùng dominance cho sai loại thuộc tính | Không loại state ít đồ hơn khi kiểm tra mọi state |
| Tạo chìa vô hạn sau khi thêm tiêu hao | Nhặt tự động lặp lại mà không lưu vật phẩm đã lấy | Biểu diễn world pickup và số lượng còn lại |
| Restore đúng vị trí nhưng không thể hoàn thành | Túi đồ và world không cùng snapshot | Kiểm tra invariant liên hệ, migration và fallback |
| Witness mô hình đi được nhưng motor không qua cửa | Trừu tượng quá thoáng hoặc collider lệch | Chạy adapter từng action trên build đúng phiên bản |
| Mọi state có đường nhưng người chơi vẫn nói bị kẹt | Gợi ý, camera, thao tác hoặc chi phí phục hồi không rõ | Quan sát nhiệm vụ cụ thể, kiểm tra phản hồi đa phương thức |
| Báo cáo xanh của bản trước được dùng cho bản mới | Thiếu danh tính layout/luật | Gắn version/hash và start state vào kết quả |
| Bộ kiểm tra quá lớn bị treo | Không gian state tăng tổ hợp, thiếu giới hạn | Giới hạn rõ, trả UNKNOWN, chia mô hình có lý giải |
| Vùng thua cố ý bị che thành thắng | Thay đổi predicate để tránh báo lỗi | Giữ thuộc tính gốc, kiểm tra kết thúc/thử lại bằng hợp đồng riêng |
| Một đồ thị ngẫu nhiên “sạch” được coi là kiểm định toàn game | Nhầm mẫu test với bao phủ toàn bộ | Ghi đúng phạm vi, bổ sung hồi quy luật và engine/user tests |

## 14. Bài thực hành

Mỗi bài có dữ kiện riêng. Không cộng dồn các bản sửa trừ khi đề nói rõ. Có thể làm bằng giấy trước rồi dùng hàm compile/analyze để kiểm tra phần thuộc phạm vi mô hình.

### Bài 1 — Đọc đúng phản ví dụ

Cho S ↔ F, F ↔ K, F → C, C → G cần chìa, G → E. Bắt đầu S không chìa. K tự trao chìa vĩnh viễn khi vào. E terminal, không có reset.

Yêu cầu:

1. Liệt kê các state đạt được.
2. Viết một đường thắng và một đường dẫn tới state không còn đường thắng.
3. Cho biết startCanWin và allReachableCanWin khác nhau thế nào.
4. Giải thích vì sao K0 không có trong kết quả.

### Bài 2 — Hai cách sửa, hai trải nghiệm

Dùng đúng màn của Bài 1, xét **riêng** hai biến thể:

- A: thêm C → F.
- B: không thêm C → F, thay F → C bằng cạnh cũng cần chìa.

Yêu cầu dự đoán số state đạt được và số stranded của từng biến thể. Viết một test cho mỗi kết quả. Chọn một bản sửa cho game muốn người chơi được tự phát hiện sai thứ tự rồi quay lại, và giải thích phản hồi cần có trong build.

### Bài 3 — Vòng lặp không phải lối thoát

Màn không có chìa, start S, goal E. Cạnh S → E, S → A, A → B, B → A. E terminal, không reset.

Yêu cầu:

1. Liệt kê stranded và deadEnds.
2. Thêm **một** cạnh để tất cả state đạt được còn đường thắng.
3. Giải thích vì sao bản sửa không bảo đảm người chơi tự nguyện rời vòng lặp.
4. Nêu một chỉ dấu UI hoặc không gian giúp họ nhận ra lối ra, và phần nào của chỉ dấu đó không được đồ thị chứng minh.

### Bài 4 — Khôi phục checkpoint

Dùng màn gốc Bài 1, không lối C → F. Hai snapshot ứng viên:

- P: ở C, giữ chìa; world vẫn theo luật chìa vĩnh viễn của đề.
- Q: ở C, không chìa; world vẫn theo luật chìa vĩnh viễn của đề.

Yêu cầu chạy hoặc suy luận riêng từ từng snapshot. Viết đường hoàn thành nếu có. Sau đó xét một snapshot R: ở C không chìa nhưng chìa ở K đã biến mất. Vì sao không được dùng nguyên compiler hiện tại để tuyên bố R được cứu nhờ C → F? Đề xuất ít nhất hai field hoặc invariant cần thêm.

### Bài 5 — Báo cáo chưa biết dù đã có nhân chứng

Không có chìa. Start S, goal E. Cạnh có ID a_win: S → E, z_loop: S → A và A_A: A → A. Compiler sắp cạnh theo ID. Chạy với maxStates=2, maxEdges=100.

Yêu cầu dự đoán status, startCanWin, allReachableCanWin và stranded. Có được phát hành báo cáo “toàn bộ màn không có softlock” không? Nếu tăng maxStates=3, kết luận đầy đủ thay đổi thế nào?

### Bài 6 — Chìa tiêu hao không phải chìa vĩnh viễn

Ba phòng S, O và E. Ban đầu nhân vật ở S có đúng một vé. Có hai hành động:

- open_optional: S → O, cần và tiêu một vé.
- finish: S → E, cần và tiêu một vé.

Có O → S không tốn vé. E terminal. Không có nơi nhận thêm vé, không reset.

Yêu cầu:

1. Chỉ ra một đường thắng và một đường dẫn tới mất khả năng hoàn thành.
2. Giải thích vì sao mã chìa vĩnh viễn cơ sở sẽ cho kết quả sai nếu chỉ ghi need=["ticket"] mà không mô hình tiêu hao.
3. Đề xuất state và successor tối thiểu phù hợp.
4. Nếu thêm pickup vé dùng một lần tại O, cần nhớ gì để không cho nhận vé vô hạn?
5. Nêu một giới hạn engine hoặc trải nghiệm vẫn còn sau khi mô hình hữu hạn đã xanh.

<details>
<summary>Đáp án và lập luận để tự đối chiếu</summary>

**Bài 1.** Tập đạt được là S0, F0, C0, K1, F1, S1, C1, G1, E1. Đường thắng là S0 → F0 → K1 → F1 → C1 → G1 → E1. Đường lỗi ngắn là S0 → F0 → C0. startCanWin=true nhưng allReachableCanWin=false vì C0 không còn đường tới E. K0 không phải state ổn định do pickup tự động được áp dụng trước khi đưa state vào visited.

**Bài 2.** A có 9 state, 0 stranded. C0 vẫn có thể đạt nhưng có đường quay lại. B có 8 state, 0 stranded vì C0 không còn đạt được. Có thể kiểm tra A bằng fixture(true); với B lấy fixture(false) rồi đặt need=["key"] cho cạnh có id F_C trước khi compile. Với yêu cầu cho phép nhận ra sai thứ tự và quay lại, A phù hợp hơn; cần cho thấy lối trở về, giữ nguyên trạng thái nhặt chìa và tránh tạo quãng lặp quá dài. Đồ thị không chứng minh người chơi nhìn thấy lối đó.

**Bài 3.** Stranded là A và B; deadEnds rỗng vì A có B, B có A, S có hai cạnh, E là terminal thắng. Thêm B → E hoặc B → S đều có thể tạo đường thắng cho mọi state đạt được. Người chơi vẫn có thể chọn A ↔ B mãi, nên thuộc tính “mọi state còn một đường” không phải “mọi lượt chơi cuối cùng thắng”. Một biển chỉ dẫn tới cửa mới có thể giúp, nhưng việc biển đủ lớn, tương phản và xuất hiện đúng lúc cần kiểm tra bản dựng và người chơi.

**Bài 4.** P hoàn thành bằng C1 → G1 → E1, gồm 3 state nếu duyệt từ snapshot đó. Q chỉ đạt C0 và không thắng được. R không thuộc hợp đồng pickup-vĩnh-viễn của mô hình hiện tại: enter sẽ giả định vào K lại được chìa, trong khi world thật đã bỏ chìa. Có thể thêm worldKeyCollected cùng ownedKey, hoặc mô hình item location/consumed và invariant liên hệ; snapshot cũng cần schema/layout version. Cần xác định hành động phục hồi thật sự làm gì, không tự giả định nhận lại vật phẩm.

**Bài 5.** S được mở rộng theo a_win trước nên E được lưu và có witness S → E. Khi thử z_loop, thêm A sẽ vượt maxStates=2. Kết quả UNKNOWN, startCanWin=true, allReachableCanWin=null, stranded=null. Chưa có chứng minh toàn bộ. Với giới hạn 3 state và đủ cạnh, kết quả COMPLETE: A là stranded dù A có self-loop; startCanWin vẫn true, allReachableCanWin=false.

**Bài 6.** finish từ S với một vé thắng ngay. open_optional đưa tới O với 0 vé; O → S tạo S với 0 vé, không còn finish được. Mô hình vĩnh viễn sẽ giữ ticket sau open_optional và kết luận có thể quay về S rồi finish, nên sai luật. State tối thiểu trong bản không pickup là (room,tickets) với tickets thuộc {0,1}; successor kiểm tra đủ vé rồi trừ đúng một lần. Nếu O có một pickup dùng một lần, thêm cờ đã thu hoặc vị trí/trạng thái vật phẩm; quay lại O không cấp lại vé khi cờ đã thu. Collider, input, thông báo chi phí và khả năng nhận ra hậu quả vẫn cần xác minh ngoài mô hình.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một witness thắng không loại trừ tồn tại softlock?
2. Vì sao C0 và C1 không thể dùng chung một khóa visited?
3. Tìm kiếm ngược có cho nhân vật quyền đi ngược hành lang một chiều không?
4. Một state có cạnh ra có thể vẫn mất khả năng hoàn thành thế nào?
5. UNKNOWN với startCanWin=true cho phép nói điều gì, không cho phép nói điều gì?
6. Vì sao ngăn mọi ngõ cụt không buộc mọi lượt chơi cuối cùng thắng?
7. Khi nào một snapshot save cần được xét như một đầu vào mới?
8. Bộ kiểm tra chạy 22.062 lời kiểm tra có chứng minh một build engine không có softlock không?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Witness chỉ xác nhận một chuỗi thuận lợi; lựa chọn khác có thể dẫn tới một state không còn đường thắng.
2. Tập hành động và khả năng qua cổng khác nhau; gộp chúng làm mất thông tin quyết định tương lai.
3. Không. Cạnh ngược là cấu trúc dữ liệu suy luận tiền nhiệm, không phải hành động game.
4. Nó có thể ở trong một vòng kín như A ↔ B hoặc dẫn vào các state đều không tới mục tiêu.
5. Đã có một đường thắng trong phần mô hình được kiểm tra; chưa biết mọi nhánh đạt được còn đường thắng hay không, cũng không suy ra không có softlock.
6. Người chơi có thể đứng yên hoặc lặp một vòng tự do; thuộc tính ở đây chỉ bảo đảm tồn tại một cách tiếp tục từ mỗi state.
7. Khi snapshot hợp lệ được game cho phép nạp nhưng không nằm trong phạm vi start/luật đã phân tích, hoặc khi phiên bản dữ liệu/luật đổi. Vẫn phải xét tính nhất quán và khả năng thực thi trong engine.
8. Không. Các lời kiểm tra xác minh chương trình trên các fixture và mô hình đã nêu; engine, hình học thật, input, giao diện, restore và trải nghiệm chưa được tự động kiểm chứng.

</details>

## 16. Checklist nghiệm thu

- [ ] Mục tiêu được định nghĩa bằng state đã commit, không bằng hiệu ứng hay label hiển thị.
- [ ] Phân biệt rõ tồn tại đường thắng và mọi state đạt được còn đường thắng.
- [ ] State chứa đủ vật phẩm, world flag và tài nguyên ảnh hưởng tiến triển.
- [ ] Pickup, tiêu hao và kết thúc hành động có thứ tự rõ.
- [ ] Start, checkpoint, save và lựa chọn chế độ hợp lệ được bao phủ đúng phạm vi.
- [ ] Không có reset, wait hay quyền đi xuyên cổng được ngầm trao cho bộ giải.
- [ ] Có nhân chứng thắng và phản ví dụ ngắn cho các ca hồi quy đã biết.
- [ ] Vòng kín không thắng được kiểm tra, không chỉ state không có cạnh ra.
- [ ] Hết ngân sách được báo UNKNOWN, không báo xanh hoặc không có đường.
- [ ] Báo cáo gắn với snapshot layout/luật và phiên bản đang dùng.
- [ ] Đường nhân chứng được đối chiếu với hành động thực thi trong build mục tiêu.
- [ ] Khả năng nhìn thấy gợi ý, thao tác và chi phí phục hồi được đánh giá riêng bằng bằng chứng phù hợp.

Một kiểm tra tốt không kết thúc ở chữ PASS. Nó cho biết đang chứng minh điều gì, với những luật nào, phần nào còn chưa biết và cách tái hiện một phản ví dụ. Với màn câu đố, sự khác biệt nhỏ đó giúp tránh biến một lựa chọn hợp lệ của người chơi thành một lượt chơi không thể tiếp tục.

## 17. Tài liệu tham khảo

Các nguồn sau là tài liệu gốc của dự án hoặc công bố nghiên cứu, được đối chiếu khi soạn bài. Câu đố sáu địa điểm, mã JavaScript, số liệu kiểm tra và bài tập là mô hình tự xây dựng cho bài này, không phải mã engine được sao chép từ các nguồn. Với đường stable và tài liệu trực tuyến, hãy khóa phiên bản trước khi tích hợp.

1. [Seth Cooper — Sturgeon-MKIII: Simultaneous Level and Example Playthrough Generation via Constraint Satisfaction with Tile Rewrite Rules](https://pcgworkshop.com/archive/cooper2023sturgeon.pdf). Ví dụ nghiên cứu kết hợp sinh màn và lượt chơi làm bằng chứng khả năng hoàn thành; không được suy rộng thành mọi trạng thái đều cứu được.
2. [NetworkX — single_source_shortest_path](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.unweighted.single_source_shortest_path.html). Phạm vi tìm đường ngắn từ một nguồn trên đồ thị; dùng để đối chiếu khái niệm, không phải thư viện cần cài cho mã JavaScript.
3. [NetworkX — strongly_connected_components](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.components.strongly_connected_components.html). Khái niệm nhóm liên thông mạnh trong đồ thị có hướng, hữu ích khi gom vùng vòng lặp để chẩn đoán.
4. [SPIN — Concise Promela Reference](https://spinroot.com/spin/Man/Quick.html). Tài liệu khái niệm lịch sử về mô phỏng, kiểm tra trạng thái, invariant và chu kỳ không tiến triển; bài không sử dụng API hay tuyên bố đã chạy SPIN.
5. [Godot Engine — AStarGrid2D](https://docs.godotengine.org/en/stable/classes/class_astargrid2d.html). Tìm đường trên lưới, ô solid và điều kiện chuyển động; tách với kiểm tra luật nhiệm vụ và inventory.
6. [Godot Engine — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html). Xác định các đối tượng và dữ liệu cần lưu; không tự bảo đảm snapshot đáp ứng invariant thiết kế của trò chơi.
7. [Godot Engine — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html). Seed/state và giới hạn phụ thuộc thuật toán nội bộ; hỗ trợ lý do lưu cả phiên bản, dữ liệu sinh và đường tái hiện.
