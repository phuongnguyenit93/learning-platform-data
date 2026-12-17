# Thiết lập collider, vật liệu vật lý và ràng buộc chuyển động

> **Trọng tâm bài học:** Thiết lập hình va chạm, phản ứng vật liệu của cặp bề mặt và bậc tự do để khối hộp, viên bi đồ chơi tuân theo luật chơi đã chọn. **Nguyên tắc cốt lõi:** Sửa đúng lớp cấu hình và thay một biến mỗi lượt thử; chỉ kết luận sau khi đối chiếu hình debug, điều kiện đầu và số đo vật lý.

## Mục tiêu học tập

- Chọn collider đơn giản phù hợp với tương tác thay vì sao chép nguyên lưới hiển thị.
- Kiểm tra kích thước, tâm, hướng và hệ tọa độ của collider.
- Phân biệt collider rắn với vùng cảm biến, vật liệu hiển thị với vật liệu vật lý.
- Dự đoán định tính ảnh hưởng của ma sát, độ nảy và quy tắc kết hợp hai vật liệu.
- Khóa đúng bậc tự do cho trò chơi 2.5D hoặc vật thể phải giữ thẳng đứng.
- Tách lỗi hình học, lỗi lọc va chạm, lỗi vật liệu và lỗi điều khiển để sửa đúng chỗ.

Một khối đồ chơi nhìn như đang đặt trên sàn nhưng lại lơ lửng; một viên bi trượt mãi dù sàn được gọi là “cao su”; một nhân vật đang đi thẳng bỗng lật nghiêng khi chạm cạnh hộp. Ba hiện tượng này có thể xuất phát từ ba lớp cấu hình khác nhau: **hình va chạm**, **quy tắc tiếp xúc** và **bậc tự do được phép**. Chỉnh trọng lực hoặc tăng khối lượng không thay thế được việc thiết lập đúng ba lớp đó.

Trong bài này, ta xây dựng một bàn thử ảo với khối hộp và viên bi đồ chơi. Mục tiêu là làm cho va chạm phục vụ luật chơi, không phải sao chép mọi chi tiết của vật thật. Nội dung thuộc nền tảng phát triển trò chơi: cấu hình một nguyên mẫu có thể giải thích được, đo được và điều chỉnh được trước khi thêm đồ họa, âm thanh hay đồng bộ nhiều người chơi.

## 1. Bối cảnh và kiến thức cần có
Bạn nên biết vị trí, vận tốc, lực, mô-men lực và sự khác nhau giữa body static, dynamic, kinematic. Trong các ví dụ số, một đơn vị chiều dài được quy ước là một mét mô phỏng, thời gian tính bằng giây. Đây là quy ước của bàn thử, không phải khẳng định mọi engine đều dùng cùng đơn vị.

## 2. Bốn lớp mô tả cùng một vật thể

| Lớp | Trả lời câu hỏi | Ví dụ với khối đồ chơi |
|---|---|---|
| Hình hiển thị | Người chơi nhìn thấy gì? | Mô hình hộp có góc bo và nhãn màu |
| Body vật lý | Ai quyết định chuyển động? | Dynamic body chịu trọng lực |
| Collider | Bề mặt nào tham gia phát hiện va chạm? | Một box đơn giản bao lấy phần thân |
| Vật liệu và ràng buộc | Tiếp xúc phản ứng ra sao; hướng nào được di chuyển? | Ma sát vừa, không nảy, không được quay |

Collider không tự quyết định toàn bộ chuyển động. Một collider gắn với static body có vai trò khác collider cùng hình dạng gắn với dynamic body. Vật liệu không biến cảm biến thành sàn rắn. Khóa chuyển động không tạo ra hình va chạm còn thiếu.

Một cách suy nghĩ hữu ích là:

```mermaid
flowchart TD
    A["Hình va chạm và bộ lọc"] --> B{"Cặp được phép tương tác?"}
    B -->|Không| C["Bỏ qua cặp trong bước này"]
    B -->|Có| D{"Vai trò của cặp"}
    D -->|Cảm biến| E["Ghi nhận giao nhau cho gameplay"]
    D -->|Rắn| F["Điểm tiếp xúc, pháp tuyến và độ xuyên"]
    F --> G["Vật liệu, trạng thái body và ràng buộc"]
    G --> H["Bộ giải điều chỉnh chuyển động"]
    H --> I["Tư thế mô phỏng và hình hiển thị"]
```

Đây là sơ đồ khái niệm, không phải cam kết thứ tự triển khai nội bộ của mọi engine. Với body do bộ giải điều khiển, hãy dùng cơ chế di chuyển vật lý của engine thay vì để một đoạn mã khác liên tục viết đè tư thế sau mỗi bước.

## 3. Collider là mô hình tương tác, không phải bản sao hình ảnh

### 3.1. Chọn hình theo việc người chơi sẽ làm

| Hình | Phù hợp khi | Cần chú ý |
|---|---|---|
| Box hoặc rectangle | Hộp, sàn, tường, bậc lớn | Góc sắc có thể mắc vào mép hoặc khe |
| Sphere hoặc circle | Viên bi, vật cần lăn, vùng gần tròn | Không thể hiện mặt phẳng đỡ của một chiếc hộp |
| Capsule | Nhân vật hoặc đồ chơi dạng đứng cần đi qua mép trơn | Vẫn cần logic kiểm tra mặt đất và độ dốc |
| Convex hull | Vật lồi không khớp primitive | Tốn hình học hơn primitive; không giữ hốc lõm |
| Nhiều collider ghép | Hình lõm có thể xấp xỉ bằng vài khối | Nhiều phần có thể sinh nhiều cặp tiếp xúc |
| Mesh/chuỗi cạnh theo engine | Địa hình hoặc bề mặt phức tạp phù hợp quy tắc engine | Phải kiểm tra giới hạn về body động, mặt một phía và hiệu năng |

Không có thứ tự “mesh luôn tốt hơn box”. Collider tốt là collider thể hiện đúng tương tác quan trọng với chi phí hợp lý. Một chiếc cốc đồ chơi chỉ dùng làm chướng ngại có thể cần một hình lồi; nếu luật chơi yêu cầu thả viên bi vào lòng cốc, hình lồi phủ kín miệng sẽ làm sai luật. Khi đó, phải mô hình hóa phần đáy và thành sao cho hốc thực sự tồn tại trong hình va chạm.

Tương tự, râu, dây trang trí và nút nhỏ trên mô hình thường không cần va chạm rắn. Nếu người chơi chỉ cần nhận ra mình đã chạm phần thân, collider đơn giản còn giúp tương tác ít bất ngờ hơn.

### 3.2. Tâm, kích thước và phép biến đổi

Giả sử hộp có kích thước đầy đủ `1,0 × 0,8 × 0,6 m`, tâm ở `(0; 0,4; 0)`, sàn có mặt trên tại `y = 0`. Khi hộp không xoay:

- Nửa kích thước theo Y là `0,4 m`.
- Đáy hộp nằm ở `0,4 − 0,4 = 0 m`, đúng mặt sàn.
- Nếu collider cao `1,0 m` nhưng hình chỉ cao `0,8 m`, hình có thể trông như đang nổi `0,1 m` khi collider chạm sàn.

Sai số cuối cùng còn có thể liên quan đến khoảng đệm tiếp xúc của engine, nhưng trước hết phải kiểm tra hình học. Không giảm khoảng đệm toàn cục chỉ để bù một collider quá lớn.

Một lỗi thường gặp khác là nhầm **kích thước đầy đủ** với **half-extents**. API nhận half-extents `(0,5; 0,4; 0,3)` có thể tạo đúng hộp trên; API nhận size đầy đủ lại cần `(1,0; 0,8; 0,6)`. Đọc nhãn trong Inspector hoặc tài liệu API, không đoán theo tên biến.

Quy trình kiểm tra:

1. Bật hiển thị collider trong cửa sổ debug.
2. Quan sát từ ít nhất hai hướng, không chỉ camera chơi.
3. Kiểm tra offset tâm collider so với pivot hình.
4. Kiểm tra kích thước đã tính cả scale của đối tượng cha hay chưa.
5. Xoay thử body để nhận ra collider có lệch hướng hoặc lệch tâm không.
6. Kiểm tra vị trí khởi tạo không xuyên sàn hay nằm trong tường.

Với vật thể vật lý, nên thống nhất scale của asset sớm và hạn chế chuỗi cha vừa xoay vừa scale không đều. Phép biến đổi phức tạp có thể tạo hình dạng không như dự kiến hoặc không được loại collider đó hỗ trợ. Cần xem hình va chạm thực tế của engine, không chỉ tin hình hiển thị.

### 3.3. Collider ghép và quyền sở hữu body

Trong cấu hình compound điển hình, một body sở hữu nhiều hình va chạm cùng chuyển động như một khối:

```text
ToyTrayRoot: body động
├── Visual: hình hiển thị, không cần collider
├── Bottom: box collider
├── LeftWall: box collider
└── RightWall: box collider
```

Nếu thêm một body độc lập vào mỗi thành khay, bạn đã chuyển từ “một vật có nhiều hình” sang “nhiều vật”. Chúng có thể tách nhau hoặc cần liên kết riêng. Đừng thêm body chỉ để làm cho từng collider “hoạt động”.

Với Unity 6.0 3D, compound được cấu thành từ một Rigidbody ở đối tượng gốc và các collider con; các collider cùng thuộc một Rigidbody nhưng callback vẫn có thể phản ánh từng collider riêng. Vì vậy, một lần chạm về nghĩa gameplay không nhất thiết tương ứng đúng một callback. Tham khảo [Unity: Introduction to compound colliders](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/collider-shapes/compound-colliders/introduction).

Nếu khay có nhiều phần, hãy gắn định danh cho cả khay và từng hình. Khi phát âm thanh chạm, có thể gộp các sự kiện của cùng cặp vật trong một khoảng ngắn, thay vì phát một âm cho mỗi điểm tiếp xúc.

## 4. Collider rắn, cảm biến và bộ lọc

### 4.1. Rắn và cảm biến là hai mục đích khác nhau

Collider rắn dùng để tạo phản ứng tiếp xúc, chẳng hạn hộp được sàn đỡ. Cảm biến, thường gọi là trigger hoặc sensor, dùng để nhận biết giao nhau mà không tự tạo phản ứng đẩy tách như bề mặt rắn.

Ví dụ, một viên bi có thể có:

- Một sphere collider rắn làm thân.
- Một vùng cảm biến lớn hơn để phát hiện đến gần ô đích.
- Một hình hiển thị không liên quan đến hai kích thước trên.

Vùng cảm biến không nên chặn viên bi. Cũng không nên dùng chính collider rắn quá lớn chỉ để ô đích dễ nhận biết. Tách vai trò giúp mỗi tham số có một ý nghĩa.

Việc có nhận sự kiện hay không còn tùy cặp body, cờ bật mô phỏng, bộ lọc và quy tắc callback của engine. “Hai hình đang chồng nhau trên màn hình” không đủ để kết luận callback phải xuất hiện.

### 4.2. Ma trận tương tác trước khi tinh chỉnh vật liệu

Một bàn thử nhỏ có thể dùng ba nhóm:

| Cặp nhóm | Ý định gameplay |
|---|---|
| Toy – World | Va chạm rắn |
| Toy – Toy | Va chạm rắn nếu luật chơi cần |
| Toy – GoalSensor | Chỉ nhận biết đi vào/đi ra |
| World – GoalSensor | Không cần tương tác |
| GoalSensor – GoalSensor | Không cần tương tác |

Đây là **bảng ý định**. Cách biểu diễn bằng layer, category/mask hoặc collision channel tùy engine. Bộ lọc truy vấn raycast/overlap cũng có thể khác bộ lọc va chạm giữa body.

Nếu dùng category/mask hai phía theo quy tắc bit thông dụng, cặp chỉ hợp lệ khi:

```text
(A.category & B.mask) khác 0
và
(B.category & A.mask) khác 0
```

Không áp công thức này cho mọi engine một cách máy móc: một số hệ thống có group override hoặc luật ưu tiên khác. Điều cần giữ là cấu hình phải khớp ý định, và cả hai phía phải được kiểm tra.

## 5. Vật liệu vật lý: quy tắc cho một cặp bề mặt

Vật liệu hiển thị điều khiển màu, độ bóng và cách nhận ánh sáng. Vật liệu vật lý điều khiển các tham số tiếp xúc như ma sát và độ nảy. Một sàn nhìn giống băng chưa chắc trơn; một sàn nhìn giống cao su chưa chắc bám. Nên liên kết chúng bằng dữ liệu thiết kế, không xem đó là cùng một hệ thống.

### 5.1. Ma sát tĩnh và ma sát trượt

Trong mô hình Coulomb đơn giản:

- Khi chưa trượt, lực ma sát tiếp tuyến tự điều chỉnh để chống xu hướng trượt, tối đa khoảng `μs N`.
- Khi đang trượt, độ lớn lực ma sát xấp xỉ `μk N`, ngược hướng vận tốc trượt tương đối.
- `N` là độ lớn phản lực pháp tuyến; `μs`, `μk` là hệ số không thứ nguyên.

Ma sát tĩnh **không phải** lúc nào cũng bằng `μs N`. Nếu cần `1 N` để giữ hộp đứng yên và giới hạn là `4 N`, phản lực tiếp tuyến chỉ cần khoảng `1 N`. Bằng cách này, mô hình không tự kéo hộp theo hướng ngược lại.

Các công thức trên là mô hình lý tưởng để hiểu xu hướng. Bộ giải thời gian rời rạc có thể xử lý bằng xung lực và nhiều điểm tiếp xúc, nên không nên đòi mọi phép đo trong engine khớp tuyệt đối công thức liên tục. Không phải engine nào cũng có hai thanh chỉnh `μs`, `μk` riêng.

**Ví dụ kiểm tra nhanh.** Một hộp `2 kg` nằm trên sàn ngang, lấy `g = 10 m/s²`, không có lực theo phương đứng khác, nên `N ≈ 20 N`. Nếu `μs = 0,4`, giới hạn ma sát tĩnh xấp xỉ `8 N`. Lực kéo ngang `6 N` có thể chưa làm hộp trượt; `10 N` vượt giới hạn này. Không dùng kết quả đó nếu hộp đang được script đặt vận tốc cưỡng bức hoặc bị một vật khác ép xuống.

### 5.2. Không nhầm ma sát với damping

Ma sát tiếp xúc phụ thuộc vào tiếp xúc và chuyển động tương đối tại bề mặt. Damping làm suy giảm vận tốc theo mô hình của body ngay cả khi nó không chạm sàn. Nếu một hộp đang bay cũng giảm tốc ngang như đang trượt, damping hoặc logic điều khiển là ứng viên cần kiểm tra.

Ma sát trượt cũng không đồng nghĩa lực cản lăn. Một viên bi có thể lăn gần như không trượt và tiếp tục đi rất lâu trong mô hình cứng lý tưởng. Nếu thiết kế muốn bi chậm dần, hãy xác định cần lực cản lăn, damping hay một luật gameplay; không tăng vô hạn ma sát rồi mong mọi dạng chuyển động đều dừng giống nhau.

### 5.3. Độ nảy và thành phần pháp tuyến

Hệ số hoàn nguyên `e`, thường gọi là restitution hoặc bounciness, mô tả quan hệ giữa tốc độ tách ra và tốc độ tiến lại gần theo pháp tuyến tiếp xúc. Với mặt sàn đứng yên, chọn pháp tuyến hướng lên:

```text
v_n_trước < 0: vật đang tiến vào sàn
v_n_sau ≈ −e × v_n_trước
```

Trong mô hình lý tưởng, `e = 0` không tạo vận tốc nảy pháp tuyến, `e = 1` giữ độ lớn thành phần đó. Công thức không có nghĩa toàn bộ vector vận tốc bị nhân với `−e`; vận tốc tiếp tuyến được xử lý bởi ma sát và các hiệu ứng khác.

Thả viên bi từ độ cao **đáy bi** `h = 1 m` trên sàn, bỏ qua cản không khí, giả sử chỉ có một lần va chạm lý tưởng và `e = 0,6`:

- Tốc độ chạm sàn xấp xỉ `√(2gh)`.
- Tốc độ nảy lên bằng `0,6` lần tốc độ chạm sàn.
- Độ cao đáy bi ở đỉnh nảy đầu xấp xỉ `e²h = 0,36 m`.

Không dự đoán `0,6 m`: độ cao phụ thuộc bình phương tốc độ. Khi đo tọa độ tâm bi, phải trừ bán kính và cao độ mặt sàn trước khi so với `h`.

Engine thường có ngưỡng tốc độ để không tạo các lần nảy rất nhỏ gây rung. Vì vậy, phép thử nảy gần trạng thái nghỉ có thể không cho đúng tỷ lệ lý tưởng; hãy bắt đầu từ một độ cao đủ nhìn rõ và giữ nguyên thiết lập mô phỏng khi so sánh.

### 5.4. Hai vật liệu được kết hợp như thế nào?

Kết quả tiếp xúc thuộc về **cặp** bề mặt. Cùng một vật liệu “trơn” có thể tạo kết quả khác trên các sàn nếu luật kết hợp khác nhau.

Với hai hệ số ma sát giả định `0,2` và `0,8`:

| Quy tắc | Giá trị kết hợp |
|---|---:|
| Minimum | `0,2` |
| Maximum | `0,8` |
| Average | `(0,2 + 0,8)/2 = 0,5` |
| Multiply | `0,2 × 0,8 = 0,16` |
| Trung bình nhân | `√(0,2 × 0,8) = 0,4` |

Bảng này là phép toán minh họa, không phải danh sách tùy chọn phổ quát. Với Unity 6.0 3D, các chế độ kết hợp gồm Minimum, Maximum, Average, Multiply; nếu hai vật liệu chọn khác chế độ, engine có luật ưu tiên. Cần ghi cả chế độ của hai phía khi tái hiện lỗi. Xem [Unity: How collider surface values combine](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/collider-surfaces/combine).

Để thấy khác biệt giữa engine, tài liệu Box2D hiện hành mô tả mặc định trộn ma sát bằng trung bình nhân và trộn restitution bằng giá trị lớn hơn; cũng lưu ý va chạm tốc độ nhỏ có thể được xử lý không nảy để giảm rung. Không suy quy tắc Unity 2D chỉ từ Unity 3D hoặc từ một bản Box2D khác. Xem [Box2D: Simulation, Friction và Restitution](https://box2d.org/documentation/md_simulation.html).

Khi thiết kế ba loại sàn, hãy ghi cặp kết quả mong muốn, chẳng hạn “khối A trượt xa hơn trên sàn I so với sàn R”, thay vì chỉ đặt tên “Ice”, “Rubber” rồi coi như đã hoàn tất.

## 6. Ràng buộc chuyển động: bỏ bậc tự do không phục vụ luật chơi

### 6.1. Sáu bậc tự do của một body 3D

Một body 3D có ba bậc tự do tịnh tiến và ba bậc tự do quay. Khóa một bậc tự do có nghĩa bộ giải phải giữ hạn chế tương ứng, không có nghĩa body trở thành static.

| Bối cảnh | Được tịnh tiến | Được quay | Ý định |
|---|---|---|---|
| Khối đồ chơi tự do | X, Y, Z | Quanh X, Y, Z | Có thể ngã và lăn |
| Nhân vật 3D luôn đứng | X, Y, Z | Có thể chỉ quanh trục đứng | Tránh ngã vì va cạnh |
| Trò chơi 2.5D trên mặt phẳng XY | X, Y | Chỉ quanh Z nếu cần | Không trôi theo chiều sâu |
| Hộp 2.5D không được lật | X, Y | Không quay | Giữ hình dáng dễ đọc |
| Con trượt trên trục X ngang | X | Không quay | Chuyển động một chiều |

Trong dòng con trượt, nếu khóa cả Y và không cho quay, hệ ràng buộc chịu trách nhiệm loại bỏ chuyển động ra ngoài đường trượt. Đây không còn là hộp tự do cần sàn đỡ theo cùng nghĩa. Khi muốn đo ma sát trên sàn do trọng lực, **đừng khóa Y** rồi vẫn dùng `N = mg` như thể tiếp xúc sàn là nguồn đỡ duy nhất.

Khóa vị trí theo Z trong game XY cũng không tự tạo ra một thế giới vật lý 2D: engine vẫn có thể dùng collider 3D, tiếp xúc 3D và chi phí tương ứng. Ngược lại, khi dùng hệ 2D thật, không trộn collider 3D với body 2D rồi mong chúng va chạm.

### 6.2. Hệ tọa độ của khóa phải rõ

“Khóa X” chưa đủ rõ nếu đối tượng đã xoay. Cần biết trục đó thuộc không gian world, local hay một hệ quy chiếu được cấu hình riêng. Bàn thử trong bài dùng trục world khi mô tả khóa tịnh tiến.

Cụ thể, tài liệu Rigidbody Unity 6.0 3D mô tả Freeze Position theo trục world và Freeze Rotation theo trục local. Đừng áp mô tả này cho mọi engine hoặc mọi loại joint. Xem [Unity: Rigidbody component reference, Constraints](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/rigidbody/class-rigidbody).

Một khóa trục toàn cục cũng không phải công cụ tổng quát để tạo ray nghiêng hay cửa bản lề. Với trục chuyển động tương đối giữa hai vật, cần cơ chế liên kết hoặc bộ điều khiển thích hợp. Bài này tập trung vào khóa bậc tự do của body, chưa triển khai các liên kết đó.

### 6.3. Khóa đúng nơi thay vì sửa tư thế mỗi frame

Cách dễ gây xung đột:

```text
Bộ giải cho hộp quay vì va chạm
→ script đặt góc quay về 0 sau bước vật lý
→ bước sau bộ giải lại phản ứng với tư thế bị ép
```

Việc liên tục viết đè có thể làm hình hiển thị giật, gây xuyên chồng hoặc làm phản ứng khó giải thích. Nếu luật chơi là hộp không được quay, hãy dùng tính năng ràng buộc của hệ vật lý và xác định ai sở hữu tư thế của body.

Tương tự, đặt vận tốc bằng vector zero mỗi frame không tương đương cấu hình body đứng yên đúng cách. Nó có thể xóa cả xung lực hợp lệ theo những trục đáng lẽ được tự do. Khi bật hoặc tắt khóa trong lúc chơi, cần quyết định rõ vận tốc cũ có được giữ lại hay đặt lại, rồi dùng API engine phù hợp.

## 7. Bàn thử nguyên mẫu: một thay đổi, một kết luận

### 7.1. Cảnh thử và dữ liệu gốc

Tạo một scene riêng, chưa thêm hoạt ảnh hay hiệu ứng:

| Đối tượng | Thiết lập ban đầu |
|---|---|
| Floor | Hộp static đủ dày, mặt trên `y = 0`, collider rắn |
| SliderToy | Hộp dynamic `1,0 × 0,8 × 0,6 m`, tâm `(0; 0,4; 0)` |
| BallToy | Hình cầu dynamic bán kính `0,2 m`, tâm lúc thả `y = 1,2 m` |
| GoalSensor | Vùng cảm biến tách khỏi collider sàn |

Để đo trượt, khóa quay của SliderToy và khóa tịnh tiến Z, **không khóa X và Y**. Y còn tự do để hộp chịu trọng lực và được sàn đỡ. Cho hộp ổn định trước khi bắt đầu phép đo. Dùng vận tốc ngang ban đầu duy nhất `3 m/s`, sau đó không tiếp tục ghi vận tốc hoặc kéo bằng input.

Ghi rõ các giả định: sàn ngang đứng yên, damping bằng 0 trong phép thử, không có lực điều khiển sau lúc xuất phát, không chạm mép sàn, không có vật khác. Dùng một bước vật lý cố định đã chọn, chẳng hạn `1/120 s`, và giữ nguyên qua các lượt. Đây là giá trị thử nghiệm, không phải yêu cầu mọi trò chơi phải chạy ở tần số đó.

### 7.2. Thứ tự cấu hình

1. **Hình học trước:** tắt bớt vật, bật debug collider, kiểm tra hộp nằm đúng sàn.
2. **Body và bộ lọc:** xác nhận SliderToy thật sự dynamic, cặp Toy–World được phép tiếp xúc, Floor không phải trigger.
3. **Vật liệu:** gán rõ vật liệu cho cả hai phía, ghi quy tắc kết hợp, bắt đầu với độ nảy bằng 0.
4. **Khóa:** khóa quay theo ý định; giữ Y tự do cho phép thử ma sát.
5. **Đo:** cho vận tốc ngang một lần, ghi vị trí và vận tốc theo bước vật lý.
6. **Thay một biến:** thay ma sát của một phía hoặc đổi quy tắc kết hợp, không đổi cả hình và damping.
7. **Khôi phục:** reset cả tư thế, vận tốc thẳng, vận tốc góc và trạng thái gameplay trước lượt tiếp theo.

Nếu thay đổi kích thước collider, hãy coi đó là một cấu hình mới. Không so một lượt hộp có đáy phẳng với một lượt dùng sphere rồi kết luận khác biệt chỉ do ma sát.

### 7.3. Dự đoán rồi mới đo

Giả sử cặp tiếp xúc có `μk hiệu dụng = 0,3`, `g = 10 m/s²`, hộp không quay, vẫn trượt trên sàn phẳng và không chịu lực khác. Mô hình liên tục cho:

```text
Gia tốc hãm: a = μk × g = 3 m/s²
Thời gian dừng: t = v0/a = 3/3 = 1 s
Quãng đường dừng: d = v0²/(2a) = 9/6 = 1,5 m
```

Đây là mốc kiểm tra xu hướng, không phải lời hứa bộ giải sẽ trả đúng từng chữ số. Hãy định nghĩa “đã dừng”, ví dụ tốc độ ngang nhỏ hơn `0,02 m/s` trong `0,1 s`, rồi dùng cùng tiêu chí cho mọi lượt.

Nếu tăng `μk` gấp đôi trong cùng mô hình, thời gian và quãng đường dừng giảm một nửa. Nếu tốc độ ban đầu tăng gấp đôi, quãng đường dừng tăng bốn lần. Nếu đo không theo xu hướng này, kiểm tra giả định trước khi kết luận solver sai.

Với phép thử nảy, dùng BallToy, bỏ khóa theo Y và không để hộp gây va chạm phụ. Giữ nguyên vật liệu sàn, thay hệ số nảy của bi sao cho **hệ số cặp thực tế** có các giá trị cần thử. Đo đỉnh nảy bằng tọa độ vật lý; hình nội suy của frame render không phải dữ liệu chính để tính độ cao cực đại.

## 8. Sản phẩm mẫu: bộ kiểm tra bàn thử đồ chơi

**Kịch bản đầu-cuối.** Trước khi dựng scene, nhóm cần một bộ kiểm tra tự động cho bàn thử ở mục 7. Đầu vào gồm hộp cao `0,8 m`, tâm Y `0,4 m`; nhóm Toy, World và GoalSensor; hộp chỉ tự do tịnh tiến X/Y; hai hệ số ma sát `0,25` và `0,36` trộn bằng trung bình nhân; `g = 10 m/s²`, `v0 = 3 m/s`; bi thả từ độ cao đáy `1 m` với hệ số nảy cặp `0,6`. Đầu ra là chương trình kiểm tra đầy đủ bên dưới, ba dòng kết quả cố định, và lỗi dừng chương trình nếu một điều kiện kiểm tra bị vi phạm. Lưu nguyên đoạn mã thành `toy-setup-check.js`, chạy `node toy-setup-check.js` để kiểm chứng phần tính toán độc lập với engine.

Đoạn mã sau chạy bằng Node.js hoặc môi trường JavaScript có `console`. Nó **không phải physics engine**, không phát hiện hay giải va chạm. Mục đích là kiểm tra phép tính kích thước, bộ lọc hai phía, quy tắc kết hợp đã chọn và dự đoán lý tưởng. Khóa trong mã chỉ dùng để đếm bậc tự do, không mô phỏng cách solver thực thi khóa.

```javascript
"use strict";

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function near(actual, expected, epsilon = 1e-9) {
  return Math.abs(actual - expected) <= epsilon;
}

function combine(a, b, mode) {
  check(Number.isFinite(a) && a >= 0, "Hệ số A không hợp lệ");
  check(Number.isFinite(b) && b >= 0, "Hệ số B không hợp lệ");
  switch (mode) {
    case "minimum": return Math.min(a, b);
    case "maximum": return Math.max(a, b);
    case "average": return (a + b) / 2;
    case "multiply": return a * b;
    case "geometric": return Math.sqrt(a * b);
    default: throw new Error("Chưa chỉ rõ quy tắc kết hợp");
  }
}

// Chỉ áp dụng quy tắc category/mask hai phía của bàn thử này.
function pairAllowed(a, b) {
  return (a.category & b.mask) !== 0 &&
         (b.category & a.mask) !== 0;
}

function freeDegrees(locked) {
  check(locked.length === 6, "Cần đúng sáu cờ khóa");
  check(locked.every(v => typeof v === "boolean"), "Cờ phải là boolean");
  return locked.filter(v => !v).length;
}

const GROUP = { TOY: 1, WORLD: 2, SENSOR: 4 };
const toy = { category: GROUP.TOY, mask: GROUP.WORLD | GROUP.SENSOR };
const floor = { category: GROUP.WORLD, mask: GROUP.TOY };
const sensor = { category: GROUP.SENSOR, mask: GROUP.TOY };
const excludedFloor = { category: GROUP.WORLD, mask: 0 };

check(pairAllowed(toy, floor), "Toy cần tương tác với sàn");
check(pairAllowed(toy, sensor), "Toy cần được cảm biến nhận biết");
check(!pairAllowed(toy, excludedFloor), "Một phía loại thì cặp bị loại");
// Được lọc qua không có nghĩa là va chạm rắn: sensor vẫn là cảm biến.

const height = 0.8;
const centerY = 0.4;
check(near(centerY - height / 2, 0), "Đáy hộp phải ở mặt sàn");

// Thứ tự: khóa X, Y, Z, quay X, quay Y, quay Z.
const lockForSliding = [false, false, true, true, true, true];
check(freeDegrees(lockForSliding) === 2, "Cần để tự do X và Y");

const mu = combine(0.25, 0.36, "geometric");
const g = 10;
const v0 = 3;
check(mu > 0, "Công thức dừng yêu cầu ma sát dương");
const stopTime = v0 / (mu * g);
const stopDistance = v0 * v0 / (2 * mu * g);
check(near(mu, 0.3), "Sai hệ số cặp");
check(near(stopTime, 1), "Sai thời gian dừng lý tưởng");
check(near(stopDistance, 1.5), "Sai quãng đường dừng lý tưởng");

const e = 0.6;
const bottomDropHeight = 1;
const firstReboundHeight = e * e * bottomDropHeight;
check(near(firstReboundHeight, 0.36), "Sai độ cao nảy lý tưởng");

console.log("PASS: hình học, bộ lọc, cờ khóa và phép tính lý tưởng");
console.log(`mu=${mu.toFixed(2)}, t=${stopTime.toFixed(2)} s`);
console.log(`d=${stopDistance.toFixed(2)} m, h=${firstReboundHeight.toFixed(2)} m`);
```

Kết quả mong đợi:

```text
PASS: hình học, bộ lọc, cờ khóa và phép tính lý tưởng
mu=0.30, t=1.00 s
d=1.50 m, h=0.36 m
```

Việc đoạn mã này chạy qua chỉ xác nhận những điều đã kiểm tra bằng mã. Nó chưa xác nhận collider trong scene có cùng kích thước, engine đang dùng cùng quy tắc kết hợp hay ràng buộc thật sự có hiệu lực. Bước tiếp theo luôn là quan sát và đo scene nguyên mẫu.

**Phân tích thiết kế:**

1. Kiểm tra đáy hộp bằng `centerY - height / 2` trước khi tính vật liệu, vì sai hình học không thể được sửa bằng ma sát hoặc trọng lực.
2. Bộ lọc kiểm tra cả hai phía; đồng thời giữ ghi chú rằng lọc qua không biến GoalSensor thành collider rắn. Điều này tách quyền nhận biết khỏi quyền chặn chuyển động.
3. Cờ khóa để X/Y tự do nhưng cấm Z và mọi phép quay, nhờ đó phép thử trượt không bị lẫn với lăn và hộp vẫn được sàn đỡ theo Y.
4. Trung bình nhân được ghi rõ như một lựa chọn của bàn thử, không gắn nhầm cho mọi engine. Các mốc `1 s`, `1,5 m`, `0,36 m` là dự đoán lý tưởng, không phải log của một scene đã chạy.

**Trường hợp biên:** Nếu đổi một hệ số ma sát thành `0`, phép trộn trung bình nhân cho `mu = 0`. Kiểm tra `mu > 0` phải báo lỗi trước phép chia; trong mô hình không lực cản này hộp không có thời gian dừng hữu hạn. Không thay bằng một số cực nhỏ chỉ để chương trình in ra một kết quả hữu hạn. Khi đưa bộ tính vào công cụ thiết kế, hãy biểu diễn trường hợp này bằng trạng thái “không dừng trong mô hình”, không coi đó là scene bị hỏng.


## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hình nổi trên sàn rồi tăng trọng lực | Collider quá lớn, offset hoặc scale sai làm bề mặt tiếp xúc lệch hình; trọng lực không sửa kích thước | Bật debug, tính đáy bằng tâm trừ nửa chiều cao, sửa size/offset rồi kiểm tra khoảng đệm tiếp xúc nếu hình học đã đúng |
| Hộp xuyên sàn rồi tăng ma sát | Thiếu collider rắn, bộ lọc loại cặp hoặc tư thế đầu xuyên sàn khiến không có tiếp xúc đỡ đúng | Đặt Floor rắn, kiểm tra body và cờ mô phỏng, cho phép Toy–World hai phía, khởi tạo hộp ngoài sàn rồi thả ở tốc độ thấp |
| Không có sự kiện cảm biến rồi đổi màu vật liệu | Hệ 2D/3D, cặp body, bộ lọc hoặc cờ sự kiện không hợp lệ; màu hiển thị không quyết định callback | Dùng cùng hệ vật lý, bật cảm biến và sự kiện đúng API, kiểm tra mask hai phía rồi cho Toy đi qua vùng trong scene tối giản |
| Hộp quá trơn rồi chỉ tăng khối lượng | Có thể sai vật liệu cặp hoặc script ghi vận tốc; trong mô hình ma sát ngang lý tưởng khối lượng triệt tiêu khỏi gia tốc hãm | Gán lại vật liệu cả hai phía, ghi luật trộn, tắt điều khiển và damping để đo riêng một lượt trượt |
| Sửa độ nảy một vật liệu nhưng kết quả không đổi | Gán nhầm asset, luật trộn ưu tiên phía còn lại hoặc tốc độ dưới ngưỡng nảy | Kiểm tra asset trên collider thực, tính hệ số cặp và thử từ độ cao đáy cố định đủ rõ trước khi chỉnh ngưỡng engine |
| Nhân vật lật khi chạm cạnh rồi đặt góc về 0 mỗi frame | Mô-men tiếp xúc được giải nhưng script lại ép tư thế, có thể gây giật và phản ứng khó giải thích | Khóa đúng trục quay theo thiết kế bằng ràng buộc body; bỏ đoạn ghi đè rotation xung đột |
| Vật trôi khỏi mặt phẳng chơi rồi thêm nhiều tường vô hình | Khóa sai trục/hệ quy chiếu hoặc script ghi đè; tường tạo thêm tiếp xúc ngoài luật chơi | Với game XY khóa tịnh tiến Z, xác nhận hệ trục của API và bỏ nơi ghi đè tư thế ngoài cơ chế vật lý |
| Một lần chạm phát nhiều âm rồi tắt collider con | Compound có nhiều cặp tiếp xúc; tắt hình con có thể làm mất thành hoặc đáy cần thiết | Giữ collider đúng hình, gắn định danh body/collider và gộp sự kiện âm thanh cùng cặp vật trong khoảng đã chọn |
| Bi lăn lâu rồi tăng ma sát vô hạn | Lăn gần không trượt không tiêu tán như trượt; thiếu luật cản lăn hoặc damping mong muốn | Quan sát lăn hay trượt, chọn lực cản lăn/damping/gameplay rõ ràng, đo riêng và không dùng lượt đó để suy ma sát trượt |

Nếu vật chỉ xuyên khi chuyển động nhanh, cần kiểm tra bước thời gian và phương pháp phát hiện va chạm liên tục trong bài phù hợp. Collider đúng vẫn là điều kiện cần, nhưng không phải lời giải đầy đủ cho mọi hiện tượng xuyên ở tốc độ cao.

Một bản ghi lỗi hữu ích nên có: hình collider, loại body, scale, bộ lọc, vật liệu hai phía, quy tắc kết hợp, cờ khóa, bước vật lý, tư thế và vận tốc đầu. Chụp mỗi hình hiển thị mà không có các dữ kiện này thường chưa đủ để người khác tái hiện.

## Bài thực hành

### Bài 1: Sửa khối đồ chơi đang nổi

Một hộp hiển thị cao `0,8 m`, collider cao `1,0 m`, cả hai dùng chung tâm. Collider nghỉ trên sàn có mặt trên `y = 0`.

1. Tính độ cao tâm khi collider vừa chạm sàn.
2. Tính vị trí đáy hình hiển thị.
3. Nêu cách sửa nếu thiết kế muốn phần đáy hình chạm sàn và không muốn thay kích thước hình.

**Đầu ra:** Hai phép tính có đơn vị và một cấu hình chiều cao collider/tâm mới.

### Bài 2: Chọn khóa cho game 2.5D

Một khối trong game XY phải rơi xuống và trượt ngang, không được trôi sâu theo Z, không được quay. Ban đầu cả sáu bậc tự do đều mở.

1. Liệt kê bậc tự do còn lại và sáu cờ khóa theo thứ tự của chương trình mẫu.
2. Vì sao khóa Y là sai ý định?
3. Vì sao một script đặt Z về 0 sau mỗi frame chưa tương đương với ràng buộc trong solver?

**Đầu ra:** Danh sách trục tự do, mảng sáu boolean và giải thích hai lỗi thiết kế.

### Bài 3: Dự đoán nảy và phân biệt tâm với đáy

Một viên bi có đáy cách sàn `0,8 m` trước lúc thả. Hệ số nảy hiệu dụng của cặp là `0,5`; bán kính bi `0,2 m`. Bỏ qua damping, ngưỡng nảy và sai số số học.

1. Tính độ cao đáy bi ở đỉnh nảy đầu.
2. Tính tọa độ tâm ở đỉnh nảy so với mặt sàn.
3. Nêu ít nhất ba giả định cần kiểm tra trước nếu kết quả đo khác dự đoán.

**Đầu ra:** Hai giá trị có công thức và danh sách kiểm tra phép đo.

### Bài 4: Thiết kế phép thử chỉ thay ma sát

Bạn muốn so quãng đường trượt giữa hai sàn nhưng đã đồng thời đổi ma sát, tăng damping, khóa Y và đổi hộp thành sphere. Hãy thiết kế lại bằng hộp không quay, `v0 = 3 m/s`, `g = 10 m/s²`; hệ số ma sát trượt hiệu dụng của hai lượt là `0,3` và `0,6`. Không có lực điều khiển sau xuất phát.

1. Giải thích vì sao cấu hình ban đầu không tách được tác động của ma sát.
2. Viết cấu hình chung và biến duy nhất thay đổi; nêu tiêu chí dừng nhất quán.
3. Tính thời gian/quãng đường dừng lý tưởng của cả hai lượt và lập mẫu bản ghi đủ để tái hiện.

**Đầu ra:** Một kế hoạch A/B, hai cặp kết quả dự đoán và các trường log. Không yêu cầu dựng hay tuyên bố đã chạy scene engine.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Tâm collider ở `0,5 m`; đáy hình ở `0,5 − 0,4 = 0,1 m`. Sửa collider cao `0,8 m`, tâm chung ở `0,4 m` để cả hai đáy bằng `0`, nếu không có offset hay scale khác. Phải sửa hình va chạm thay vì dùng trọng lực để bù sai hình học.
2. **Bài 2:** Chỉ tự do tịnh tiến X/Y, mảng khóa là `[false, false, true, true, true, true]`. Khóa Y ngăn rơi và làm sai phép thử sàn đỡ. Sửa Transform sau mô phỏng không đặt cùng một ràng buộc vào solver, có thể mâu thuẫn với tiếp xúc và gây giật; phải dùng API khóa phù hợp với hệ trục đã xác nhận.
3. **Bài 3:** Đáy bi nảy lên `0,5² × 0,8 = 0,2 m`; tâm cao `0,2 + 0,2 = 0,4 m`. Kiểm tra đo tâm hay đáy, độ cao thả, hệ số cặp thực, damping, vận tốc sàn, ngưỡng nảy và các va chạm phụ. Những điều đó quyết định mô hình lý tưởng còn áp dụng hay không.
4. **Bài 4:** Cùng đổi hình, damping, khóa và vật liệu làm lẫn nguyên nhân. Giữ cùng hộp, khóa quay/Z, để Y tự do, damping bằng 0, cùng tư thế đầu, bước vật lý và `v0`; chỉ đổi một tham số vật liệu đã xác định để đạt hệ số cặp yêu cầu. Có thể dùng tiêu chí `|vx| < 0,02 m/s` liên tục `0,1 s`. Với `μk = 0,3`: `a = 3 m/s²`, `t = 1 s`, `d = 1,5 m`; với `μk = 0,6`: `a = 6 m/s²`, `t = 0,5 s`, `d = 0,75 m`. Bản ghi gồm mã lượt, hình/size/offset, loại body, cờ khóa, vật liệu hai phía và luật trộn, hệ số cặp, damping, bước vật lý, tư thế/vận tốc đầu, tiêu chí dừng, thời gian/quãng đường đo. Các giá trị tính là mốc xu hướng; kết quả đo dùng tiêu chí dừng có thể chênh nhỏ so với dừng toán học ở vận tốc bằng 0.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao collider bao kín miệng cốc không phù hợp với luật thả viên bi vào lòng cốc dù hình hiển thị có hốc?
2. Một cặp đã qua bộ lọc nhưng một phía là sensor. Điều đó có bảo đảm viên bi được đỡ không? Vì sao?
3. Vì sao ma sát tĩnh không luôn bằng `μs N`?
4. Một hộp đang bay vẫn chậm ngang. Nên phân biệt hai nguồn giảm tốc nào trước khi sửa vật liệu sàn?
5. Hai vật liệu có hệ số ma sát khác nhau. Vì sao biết một hệ số riêng lẻ chưa đủ dự đoán ma sát cặp?
6. Khi hệ số ma sát hiệu dụng bằng 0 trong mô hình trượt của bài, vì sao không được dùng công thức thời gian dừng như trường hợp ma sát dương?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hình va chạm quyết định vùng bị chặn, không phải hình hiển thị. Collider lồi phủ kín miệng tạo mặt đỡ ở đó; cần các phần đáy/thành ghép phù hợp để giữ hốc mà luật chơi sử dụng.
2. Không. Qua bộ lọc chỉ cho phép tương tác; sensor nhận biết giao nhau nhưng không tạo phản ứng đẩy/đỡ như collider rắn. Phải giữ sàn rắn riêng.
3. `μs N` là giới hạn của lực ma sát tĩnh trong mô hình đơn giản. Lực thực chỉ cần đủ chống xu hướng trượt, nếu không vật có thể bị kéo ngược một cách vô lý.
4. Phân biệt ma sát tiếp xúc với damping hoặc điều khiển ghi vận tốc. Khi không có tiếp xúc sàn, ma sát sàn không phải nguyên nhân trực tiếp gây giảm tốc; cần kiểm tra lực/logic khác của body.
5. Cần hệ số của cả hai bề mặt và quy tắc trộn, kể cả ưu tiên khi hai phía chọn khác chế độ. Minimum, Average hay trung bình nhân có thể cho kết quả khác dù hệ số riêng không đổi.
6. Gia tốc hãm `μk g` bằng 0 nên phép chia `v0/(μk g)` không xác định dưới dạng thời gian hữu hạn. Với vận tốc đầu khác 0 và không lực cản khác, mô hình dự đoán tiếp tục trượt, không phải dừng sau một thời gian cực lớn do làm tròn.

</details>

## Checklist trước khi xuất bản

- [ ] Bật debug collider và đối chiếu size, half-extents, offset, scale từ ít nhất hai hướng.
- [ ] Kiểm tra collider giữ đúng các hốc và bề mặt mà luật chơi sử dụng; bỏ chi tiết va chạm không cần thiết.
- [ ] Xác nhận body sở hữu các hình ghép; không có body con ngoài ý muốn.
- [ ] Tách collider rắn và cảm biến, kiểm tra Toy được sàn đỡ nhưng không bị vùng đích chặn.
- [ ] Kiểm tra bộ lọc cả hai phía và đúng hệ vật lý 2D hoặc 3D; không suy callback chỉ từ giao nhau trên màn hình.
- [ ] Ghi vật liệu cả hai phía, chế độ trộn và hệ số cặp; không dùng vật liệu hiển thị để suy ma sát.
- [ ] Liệt kê trục được tự do và trục bị khóa, xác nhận hệ quy chiếu API, giữ Y tự do trong phép đo ma sát sàn.
- [ ] Loại đoạn ghi đè tư thế/vận tốc xung đột; reset tư thế và cả vận tốc thẳng/góc trước lượt mới.
- [ ] Chạy bộ kiểm tra JavaScript, đối chiếu ba dòng kết quả và thử nhánh ma sát bằng 0 để chắc lỗi được báo trước phép chia.
- [ ] Lưu điều kiện đầu, bước vật lý, tiêu chí dừng và số đo từng lượt; tách dự đoán lý tưởng khỏi số liệu scene thực chưa chạy hoặc đã chạy.

## 9. Chốt cấu hình trước khi mở rộng nguyên mẫu

Một cấu hình có thể bàn giao được không chỉ là cảnh “trông có vẻ chạy”. Hãy đảm bảo:

- Hình va chạm thể hiện đúng phần cần chạm và phần cần rỗng.
- Body sở hữu collider rõ ràng; không có body con ngoài ý muốn.
- Bộ lọc và vai trò rắn/cảm biến khớp luật chơi.
- Vật liệu được gán đúng, quy tắc kết hợp được ghi lại, không nhầm với vật liệu hiển thị.
- Ràng buộc chỉ loại bậc tự do không phục vụ thiết kế; hệ quy chiếu đã rõ.
- Một nơi duy nhất có trách nhiệm quyết định chuyển động của body.
- Phép thử có điều kiện đầu, dữ liệu đo và tiêu chí dừng nhất quán.

Khi sang nhiều người chơi, các thông số collider, vật liệu và khóa là một phần của cấu hình mô phỏng cần nhất quán giữa những nơi cùng tính vật lý. Tuy nhiên, cấu hình giống nhau chưa bảo đảm mô phỏng xác định tuyệt đối trên mọi nền tảng. Trước mắt, hãy làm bàn thử đơn máy có kết quả giải thích được; đó là cơ sở để phát hiện sai lệch khi mở rộng.

**Ý chính:** Chọn hình để mô tả tiếp xúc, chọn vật liệu để mô tả phản ứng của cặp bề mặt, chọn ràng buộc để mô tả chuyển động được phép. Ba quyết định này phải phục vụ cùng một luật chơi và được thử riêng rẽ trước khi phối hợp.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức đã đối chiếu cho ví dụ; quy tắc Unity 3D và Box2D không được dùng thay thế lẫn nhau.

- [Unity 6.0 — Introduction to compound colliders](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/collider-shapes/compound-colliders/introduction): Tra cấu trúc một Rigidbody sở hữu nhiều collider con và việc ghi nhận va chạm theo từng collider.
- [Unity 6.0 — How collider surface values combine](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/collider-surfaces/combine): Tra bốn chế độ trộn ma sát/độ nảy và thứ tự ưu tiên khi hai vật liệu chọn khác chế độ.
- [Unity 6.0 — Rigidbody component reference](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/rigidbody/class-rigidbody): Tra Constraints để phân biệt Freeze Position theo world với Freeze Rotation theo local trong phiên bản đang dẫn.
- [Box2D — Simulation](https://box2d.org/documentation/md_simulation.html): Tra các phần Friction, Restitution và Filtering để kiểm tra công thức trộn mặc định, ngưỡng nảy và quy tắc lọc của Box2D.
