# Mức chi tiết, loại bỏ ngoài vùng nhìn và ngân sách đa giác

> **Trọng tâm bài học:** kết hợp LOD, phép loại bỏ bảo thủ ngoài vùng nhìn và ngân sách tam giác để tạo một danh sách biểu diễn có thể giải thích, kiểm thử được. **Nguyên tắc cốt lõi:** chỉ loại bằng bằng chứng phù hợp với từng camera, giữ ý nghĩa của nội dung bắt buộc và kiểm chứng hiệu quả bằng thời gian thực đo, không suy FPS từ số tam giác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt LOD, frustum culling, occlusion culling, clipping và back-face culling.
- Chọn một chỉ số kích thước màn hình phù hợp, nói rõ đơn vị và giả định của nó.
- Dùng thể tích bao để loại bỏ bảo thủ các vật thể chắc chắn nằm ngoài vùng nhìn.
- Chống đổi LOD liên tục ở ranh giới bằng hysteresis.
- Tính ngân sách tam giác cho một tập đối tượng, báo rõ khi ngân sách không đủ cho nội dung bắt buộc.
- Thiết kế phép đo để biết giảm hình học có giải quyết đúng nút thắt hiệu năng hay không.

## 1. Bối cảnh và kiến thức cần có

Một khu vườn trong trò chơi có thể chứa hàng nghìn cây, ghế và chậu hoa, nhưng camera chỉ nhìn thấy một phần nhỏ. Ngay cả trong phần đó, chiếc ghế cách camera hai mét và chiếc ghế chỉ còn vài chục điểm ảnh không cần cùng một lượng hình học. Vấn đề không phải làm mọi mô hình ít đa giác nhất, mà là dành chi phí cho những gì giúp người chơi đọc được thế giới và đưa ra quyết định.

Bài này xây dựng một bộ lập danh sách vẽ bằng JavaScript: kiểm tra vùng nhìn, chọn mức chi tiết theo kích thước ước lượng trên màn hình, rồi phân bổ ngân sách tam giác. Chương trình chạy độc lập trong Node.js, không cần engine hay thư viện. Nó minh họa quyết định trước khi gửi lệnh vẽ, **không dựng hình và không đo GPU**.

Bạn cần biết tọa độ 3D, phép chiếu phối cảnh, vector pháp tuyến và vòng lặp cập nhật. Chưa cần biết viết shader. Các ví dụ dùng đồ vật trang trí trong nguyên mẫu trò chơi khám phá khu vườn; không thay đổi luật chơi, vật lý hay trạng thái mạng khi một đối tượng không được vẽ.

## 2. Ba câu hỏi khác nhau trước một khung hình

| Câu hỏi | Kỹ thuật chính | Đầu ra |
| --- | --- | --- |
| Vật này chắc chắn không thể xuất hiện trong camera này? | Frustum culling | Loại khỏi tập ứng viên của camera |
| Vật còn lại cần bao nhiêu chi tiết để dễ nhận biết? | Level of Detail, viết tắt LOD | Chọn biểu diễn hình ảnh |
| Tổng biểu diễn đã chọn có nằm trong khả năng phân bổ? | Chính sách ngân sách | Hạ chi tiết, hoãn trang trí hoặc báo vượt ngân sách |

Một vật nằm trong vùng nhìn vẫn có thể bị tường che. Một vật nhìn thấy rất nhỏ vẫn có thể quan trọng, như biển chỉ đường đến lối ra. Một vật rất ít tam giác vẫn có thể tốn GPU vì vật liệu nhiều lớp và diện tích phủ màn hình lớn. Không được dùng một câu trả lời thay cho cả ba.

```mermaid
flowchart TD
    A["Thế giới và camera đã cập nhật"] --> B["Cập nhật thể tích bao"]
    B --> C{"Chắc chắn ngoài frustum?"}
    C -->|Có| D["Không gửi vẽ cho camera này"]
    C -->|Không| E["Ước lượng kích thước màn hình"]
    E --> F["Chọn LOD với lịch sử riêng của camera"]
    F --> G["Phân bổ ngân sách và báo bất khả thi"]
    G --> H["Danh sách biểu diễn cho renderer"]
    A --> I["Gameplay và vật lý có quy tắc riêng"]
```

Thứ tự trên là một lựa chọn triển khai dễ hiểu, không phải pipeline bắt buộc cho mọi engine. Hệ thống lớn có thể duyệt cây không gian, kiểm tra cả nhóm, kết hợp LOD và culling trong cùng một lượt.

## 3. Đếm đúng thứ đang tối ưu

### 3.1. “Đa giác” trong tài sản khác “tam giác được gửi vẽ”

Mô hình trong phần mềm dựng hình có thể có mặt bốn cạnh hoặc nhiều cạnh. Khi lập ngân sách hình học thời gian thực, nên quy về **tam giác sau khi chuẩn bị dữ liệu cho renderer**. Một mặt bốn cạnh phẳng thường được chia thành hai tam giác, nhưng đừng suy số tam giác của tài sản phức tạp chỉ từ số mặt hiển thị trong công cụ tạo hình.

Số đỉnh cũng không bằng ba lần số tam giác nếu có chỉ mục dùng chung. Ngược lại, cùng một vị trí hình học có thể cần nhiều bản ghi đỉnh do đường biên UV, pháp tuyến hoặc thuộc tính khác. Tài liệu `BufferGeometry` của Three.js phân biệt dữ liệu có chỉ mục và không có chỉ mục; các nhóm vật liệu có thể tạo các draw call riêng. Vì vậy cần theo dõi cả tam giác, đỉnh và số lệnh vẽ thay vì coi chúng là cùng một con số. [Three.js: BufferGeometry](https://threejs.org/docs/pages/BufferGeometry.html)

Ví dụ tự tính: một mesh indexed có 30.000 chỉ mục, dùng chế độ danh sách tam giác đầy đủ, thì có 10.000 tam giác cho một instance trong một lượt vẽ. Nếu có 40 instance đều được vẽ, phần đóng góp hình học của lượt đó là 400.000 tam giác. Việc dùng chung buffer giúp tiết kiệm lưu trữ và có thể giảm chi phí gửi lệnh qua instancing, nhưng không biến 40 hình ảnh thành chi phí hình học của một instance.

### 3.2. Ngân sách phải ghi rõ phạm vi

Câu “cảnh này có 500.000 tam giác” còn thiếu ít nhất:

1. Đây là tổng tài sản đã nạp hay tổng hình học được chọn trong camera?
2. Chỉ tính lượt màu chính hay tính cả bóng, độ sâu, phản chiếu và camera phụ?
3. Đã nhân số instance chưa?
4. Đếm trước hay sau việc loại bỏ ở renderer?
5. Đây là số đo từ công cụ hay ước lượng từ dữ liệu tài sản?

Trong bài, `triangleBudget` chỉ là **giới hạn ước lượng tam giác của các biểu diễn được chọn cho một camera, một lượt vẽ giả định, một instance mỗi đối tượng**. Không tính bóng, phản chiếu, vật liệu nhiều lượt, tessellation hay hình học sinh thêm. Đặt tên như vậy giúp tránh đem kết quả mô phỏng so trực tiếp với số primitive của một frame capture có nhiều lượt.

Không có một con số “tam giác tối đa an toàn” dùng chung cho điện thoại, máy tính, thiết bị thực tế ảo và mọi loại vật liệu. Hãy lấy thiết bị mục tiêu, độ phân giải và cảnh kiểm thử làm cơ sở. Một chỉ tiêu hình học là rào chắn sản xuất nội dung, không phải cam kết về FPS.

### 3.3. Ngân sách thời gian không cộng cơ học CPU và GPU

Nếu mục tiêu là 60 khung hình/giây, khoảng thời gian trung bình tương ứng là `1000 / 60 ≈ 16,67 ms`. Đây không phải toàn bộ phần thời gian dành riêng cho mesh: cập nhật trò chơi, vật lý, âm thanh, dựng giao diện và các công đoạn khác đều cần nguồn lực.

CPU và GPU thường làm việc chồng lấp. Không lấy `CPU 10 ms + GPU 10 ms = frame 20 ms` làm công thức tổng quát. Hãy đọc timeline của công cụ trên nền tảng đang dùng, tìm công đoạn gây chờ, rồi tối ưu công đoạn đó. Giảm một nửa tam giác có thể hầu như không đổi thời gian khung hình nếu nút thắt là script CPU hoặc shader phủ kín màn hình.

## 4. LOD: đổi biểu diễn, giữ ý nghĩa

### 4.1. Một chuỗi LOD có chủ đích

Quy ước trong bài: **LOD 0 chi tiết nhất; chỉ số lớn hơn ít chi tiết hơn**.

| Biểu diễn của một cây trang trí | Ví dụ số tam giác | Mục tiêu |
| --- | ---: | --- |
| LOD 0 | 9.000 | Giữ nhánh và đường viền rõ khi ở gần |
| LOD 1 | 3.000 | Giữ dáng chính, bỏ nhánh rất nhỏ |
| LOD 2 | 750 | Giữ khối tán và thân đủ nhận biết từ xa |

Các số trên là dữ liệu học tập, không phải mức khuyến nghị cho mọi cây. Chuỗi tốt không chỉ giảm đều 50% hoặc 75%. Cần kiểm tra đường viền, điểm xoay, kích thước, UV, màu, normal và độ liên tục khi đổi mức. Một chiếc ghế 1.000 tam giác giữ được chân và mặt ngồi có thể đọc hình tốt hơn chiếc ghế 2.000 tam giác bị đơn giản hóa sai đường viền.

Giữ pivot và transform nhất quán giữa các mức để mô hình không nhảy vị trí. Với tài sản có chuyển động, kiểm tra tư thế biến dạng lớn nhất và sự tương thích animation. Không tự lấy mesh LOD thấp làm collider mới mỗi frame. Đó là thay đổi mô phỏng, có thể ảnh hưởng đường đi, tiếp xúc và đồng bộ nhiều người chơi.

Godot cung cấp mesh LOD sinh trong quá trình nhập và sử dụng chỉ số screen-space; tài liệu cũng lưu ý kết quả đơn giản hóa có thể có lỗi hình ảnh. Đây là công cụ tiết kiệm công việc tạo tài sản, không thay thế việc xem lại từng nhóm tài sản quan trọng. [Godot: Mesh level of detail](https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html)

### 4.2. Vì sao chỉ khoảng cách chưa đủ?

Hai vật cách camera 30 m nhưng có đường kính 0,2 m và 20 m không cần cùng LOD. Cùng một vật ở cùng vị trí cũng chiếm nhiều điểm ảnh hơn khi camera thu hẹp FOV hoặc viewport có độ phân giải cao hơn.

Với camera phối cảnh đối xứng, gọi:

- `H`: chiều cao viewport tính bằng pixel.
- `θ`: FOV theo chiều dọc, tính bằng radian.
- `f = H / (2 tan(θ/2))`: tiêu cự tính bằng pixel.
- `z > 0`: độ sâu theo trục nhìn của tâm vật, không phải độ dài vector từ camera đến tâm.
- `D`: kích thước tham chiếu vuông góc với trục nhìn.

Ước lượng đơn giản:

`p ≈ D × f / z`

Một vật cao tham chiếu 2 m ở độ sâu 20 m, `H = 1080`, FOV dọc 60°, có `f ≈ 935,31 px`, suy ra `p ≈ 93,53 px`. Tăng chiều cao viewport lên 2160 mà giữ FOV làm `p` tăng gấp đôi. Với camera trực giao, kích thước chiếu không giảm theo độ sâu; không dùng lại công thức chia `z`.

**Giới hạn quan trọng:** với hình cầu, dùng `D = 2r` và độ sâu tâm chỉ là kích thước tham chiếu xấp xỉ, không phải đường kính chiếu chính xác hay cận trên bảo đảm của hình cầu, nhất là ở gần camera và lệch trục. Bài chỉ dùng nó để chọn chi tiết, không dùng để kết luận vật vô hình. Hệ thống sản xuất có thể chiếu thể tích bao và xử lý near plane, hoặc dùng sai số hình học screen-space với quy ước đã xác định.

Nếu biết sai số vị trí lớn nhất `e` của một LOD, có thể dùng `e × f / z` làm ước lượng sai số pixel trong điều kiện xấp xỉ tương tự. Cách đó hỏi “sai khác có dễ nhận ra không?”, thay vì chỉ hỏi “vật lớn bao nhiêu?”. Đổi ngưỡng kích thước vật sang ngưỡng sai số là một chính sách khác; phải hiệu chỉnh lại, không thay tên biến rồi giữ nguyên mọi giá trị.

Unity `LOD Group` biểu diễn ngưỡng theo phần chiều cao màn hình; Three.js `LOD` cung cấp các mức theo khoảng cách và tham số hysteresis. Đây là hai API có chỉ số khác nhau. Không chép ngưỡng pixel, phần trăm và mét sang nhau như thể cùng đơn vị. [Unity: LOD Group component reference](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/graphics-performance-profiling/lod/lod-group/class-lodgroup), [Three.js: LOD](https://threejs.org/docs/pages/LOD.html)

### 4.3. Hysteresis: giữ trạng thái trong một dải nhỏ

Giả sử chọn LOD 0 khi kích thước từ 180 px trở lên, LOD 1 từ 60 px, còn lại LOD 2. Camera rung khiến chuỗi `179, 181, 179, 181` đổi mesh liên tục nếu không có trạng thái.

Với dải 10% quanh ngưỡng 180:

- Đang ở LOD 0: chỉ hạ xuống LOD 1 khi kích thước **nhỏ hơn 162 px**.
- Đang ở LOD 1: chỉ nâng lên LOD 0 khi kích thước **lớn hơn 198 px**.
- Trong khoảng 162–198 px: giữ mức cũ; lần xuất hiện đầu tiên dùng ngưỡng cơ sở 180.

Ở ngưỡng 60, hai ranh giới tương ứng là 54 và 66 px. Bài giữ mức cũ tại đúng ranh giới của dải. Quy tắc bằng nhau phải rõ để kiểm thử được.

Hysteresis không làm hai hình khác nhau trông giống nhau. Nó chỉ giảm dao động quyết định. Cross-fade có thể làm chuyển tiếp mềm hơn, nhưng trong đoạn chuyển tiếp có thể phải vẽ cả hai biểu diễn. Khi tính ngân sách cần tính chi phí chồng lấp đó. Demo không cross-fade.

Lịch sử phải gắn với ít nhất `(cameraId, objectId)`. Camera chính đang nhìn gần và camera bản đồ đang nhìn xa không nên giành nhau một biến `lastLOD`. Demo nhận một `Map` lịch sử riêng do bên gọi quản lý, và chủ động quên lịch sử khi vật rời tập ứng viên.

## 5. Loại bỏ ngoài vùng nhìn theo cách bảo thủ

### 5.1. Các thuật ngữ không đồng nghĩa

| Khái niệm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| Frustum culling | Bỏ đối tượng chắc chắn ngoài thể tích nhìn | Không biết vật có bị tường che hay không |
| Occlusion culling | Bỏ đối tượng được xác định bị vật khác che | Không đồng nghĩa chỉ kiểm tra sáu mặt phẳng |
| Back-face culling | Bỏ các mặt có hướng không được vẽ theo cấu hình rasterizer | Không tự bỏ cả vật phía sau tường |
| Clipping | Cắt primitive tại biên clip volume | Không thay thế việc tránh gửi cả mesh chắc chắn ở ngoài |
| Distance/size culling | Bỏ vì quá xa hoặc quá nhỏ theo chính sách | Có thể gây mất vật nhìn thấy; không phải phép loại trừ hình học chắc chắn |

Frustum culling bảo thủ ưu tiên không làm mất hình: chấp nhận vẽ thừa một ít thay vì bỏ nhầm vật có thể nhìn thấy. Tài liệu Three.js mô tả kiểm tra sphere/box với frustum là phép thử nhanh, có thể giữ lại những trường hợp ngoài thật sự nhưng chưa bị một mặt phẳng đơn lẻ tách ra. Vì vậy tên kết quả hợp lý là “ứng viên”, không phải “chắc chắn nhìn thấy”. [Three.js: Frustum](https://threejs.org/docs/pages/Frustum.html)

### 5.2. Sáu mặt phẳng và hình cầu bao

Ta dùng camera-space thuận tay phải, camera ở gốc, nhìn về `-Z`, phía phải là `+X`, phía trên là `+Y`. Frustum phối cảnh đối xứng bị giới hạn bởi trái, phải, trên, dưới, near và far. Pháp tuyến các mặt phẳng hướng vào trong.

Mặt phẳng chuẩn hóa có phương trình:

`n · p + k = 0`, với `|n| = 1`.

Với tâm hình cầu `c`, bán kính `r`, đặt `s = n · c + k`:

- `s < -r`: hình cầu hoàn toàn bên ngoài mặt phẳng đó, có thể loại.
- `s >= -r`: chưa đủ bằng chứng để loại.
- Chỉ cần một mặt phẳng loại được là đủ; nếu cả sáu không loại thì giữ ứng viên.

Nếu chưa chuẩn hóa `n`, so sánh phải là `s < -r × |n|`, không phải `s < -r`. Sai đơn vị này thường làm vật biến mất ở mép nhìn. Demo chuẩn hóa tất cả mặt phẳng và dùng epsilon nhỏ theo đơn vị cảnh để giữ các trường hợp sát biên.

Ví dụ ở mặt near cách camera 0,1 m: phương trình là `-z - 0,1 = 0`. Hình cầu tâm `(0, 0, -0,05)`, bán kính `0,1` vẫn đi qua mặt near, nên phải giữ. Chỉ kiểm tra tâm sẽ bỏ nhầm nó.

### 5.3. Thể tích bao phải bao đúng hình được vẽ

Hình cầu dễ kiểm tra và không cần xoay theo vật, nhưng có thể quá rộng với vật dài. AABB có thể sát hơn trong một số trường hợp, nhưng hộp local cần biến đổi sang đúng không gian của phép thử. Không được so tọa độ local với mặt phẳng world-space.

Với hình cầu local và transform chỉ gồm tịnh tiến, xoay và scale độc lập không có shear, một bán kính world bảo thủ là `r × max(|sx|, |sy|, |sz|)`. Công thức này không được áp dụng mù quáng cho ma trận tổng hợp có shear; khi đó cần cận thích hợp của phép biến đổi tuyến tính hoặc dựng lại hộp/cầu bao an toàn. Scale âm không làm bán kính âm.

Cập nhật bounds sau chuyển động và sau thay đổi hình học ảnh hưởng đến đường viền: skinning, morph, animation mở rộng, cây đung đưa bằng shader. Bounds cũ quá nhỏ gây mất hình; bounds quá lớn thường làm giảm hiệu quả culling. Mesh có cánh lá dài cần được bao cả phần lá, không chỉ bao thân.

Không dùng frustum culling của camera chính để tắt cả entity. Vật ngoài màn hình có thể phát âm thanh, chạm nhân vật khác, chạy cơ chế nhiệm vụ, xuất hiện trong camera thứ hai hoặc đổ bóng vào vùng đang nhìn thấy. Việc giảm tần suất mô phỏng là quyết định riêng, cần luật chơi và kiểm thử riêng.

## 6. Phân bổ ngân sách mà không làm sai trải nghiệm

### 6.1. Hạ chi tiết trước, bỏ trang trí sau

Một chính sách dễ quan sát:

1. Loại đối tượng chắc chắn ngoài frustum.
2. Chọn LOD mong muốn theo kích thước và hysteresis.
3. Cộng số tam giác của các LOD đó.
4. Nếu vượt, hạ LOD đối tượng ít ưu tiên trước.
5. Nếu mọi đối tượng đã ở mức rẻ nhất mà vẫn vượt, bỏ đối tượng **được phép bỏ**.
6. Nếu nội dung bắt buộc vẫn vượt, giữ nội dung bắt buộc và báo ngân sách bất khả thi.

Trong ví dụ, `critical = true` có nghĩa “nếu là ứng viên của camera thì không được bỏ chỉ vì ngân sách”. Nó **không** vô hiệu hóa frustum culling và **không** buộc giữ LOD 0. Trong một trò chơi cụ thể, biển báo cần đọc chữ có thể còn cần ràng buộc LOD tối đa riêng; demo chưa có ràng buộc đó.

Không được âm thầm biến “vật nhặt được”, “mặt sàn đang đứng” hoặc “tín hiệu luật chơi” thành trang trí để đủ ngân sách. Khi ngân sách không khả thi, có thể phải giảm mật độ tài sản, đổi cách biểu diễn, dùng icon giữ ý nghĩa hoặc điều chỉnh chất lượng cấp toàn cảnh. Đây là quyết định thiết kế, không phải cho phép xóa bằng chứng mà người chơi cần.

### 6.2. Chính sách đơn giản chưa phải tối ưu chất lượng

Demo sắp thứ tự bằng `critical`, `priority`, kích thước màn hình rồi `id`. Khi còn vượt, nó hạ liên tiếp một đối tượng trước khi sang đối tượng tiếp theo. Thuật toán tham lam này dễ giải thích, nhưng có thể xuống dưới ngân sách khá nhiều và không tối đa chất lượng. Nó không giải bài toán ba-lô, không so lợi ích thị giác trên mỗi tam giác và không tự nâng lại các mức khi còn dư.

Tách hai trạng thái:

- **LOD mong muốn**: kết quả kích thước + hysteresis, được lưu trong lịch sử.
- **LOD thực cấp**: kết quả sau áp lực ngân sách, chỉ thuộc kế hoạch khung hình này.

Nếu ghi LOD bị ép giảm vào lịch sử chất lượng, áp lực ngân sách một khung hình có thể làm thay đổi ngưỡng phục hồi không chủ ý. Tách trạng thái làm nguyên nhân rõ ràng hơn. Đổi LOD do ngân sách vẫn có thể gây popping; bản sản xuất cần thêm ổn định ngân sách, giới hạn tần suất thay đổi hoặc chính sách chất lượng theo thời gian.

## 7. Ví dụ hoàn chỉnh: lập kế hoạch vẽ cho khu vườn

**Bối cảnh và đầu ra:** nguyên mẫu khám phá khu vườn cần giữ nhân vật đại diện **hero** và có thể giảm chi tiết hoặc bỏ đồ trang trí khi thiếu ngân sách. Đầu vào đầy đủ là camera phối cảnh 60°, viewport cao 1080 px, near/far 0,1–100 m, bảy đối tượng trong mảng **scene**, lịch sử rỗng và hạn mức 10.000 tam giác; tất cả đều được khai báo trong chương trình. Sản phẩm bàn giao là chương trình chạy được bên dưới cùng bản JSON xác định danh sách vẽ, vật bị loại, LOD mong muốn/thực cấp và trạng thái ngân sách, không phải ảnh render.

### 7.1. Hợp đồng dữ liệu và cách chạy

Lưu toàn bộ khối JavaScript sau thành `garden-visibility.cjs`, chạy `node garden-visibility.cjs`. Chương trình chỉ dùng mô-đun chuẩn `node:assert/strict`.

Các tọa độ đầu vào **đã ở camera-space** theo quy ước phần 5. Nếu đưa vào engine, phải biến đổi tâm từ world sang camera-space trước; phép biến đổi view cứng giữ nguyên bán kính sphere world. Không dùng vị trí world trực tiếp khi camera đã dịch chuyển hoặc xoay.

Mỗi đối tượng có đúng ba số tam giác theo thứ tự LOD 0–2, giảm dần hoặc bằng nhau. Số liệu, ưu tiên và hạn mức đều là giả định minh họa, không phải kết quả benchmark. Giới hạn độ lớn số trong mã chỉ nhằm làm hợp đồng mô phỏng hữu hạn, không phải giới hạn không gian của một engine.

```javascript
'use strict';
const assert = require('node:assert/strict');
const THRESHOLDS = Object.freeze([180, 60]); // pixel tham chieu
const EPSILON = 1e-7; // don vi canh, khong phai pixel

function bounded(value, lo, hi, label) {
  if (!Number.isFinite(value) || value < lo || value > hi) {
    throw new RangeError(label);
  }
}

function normalizedPlane(a, b, c, k) {
  const length = Math.hypot(a, b, c);
  if (!(length > 0) || !Number.isFinite(length)) {
    throw new RangeError('plane normal');
  }
  return [a / length, b / length, c / length, k / length];
}

function makeCamera({ fovYDeg, aspect, near, far, height }) {
  bounded(fovYDeg, 1, 179, 'fovYDeg');
  bounded(aspect, 0.1, 10, 'aspect');
  bounded(near, 1e-4, 1e6, 'near');
  bounded(far, 1e-4, 1e6, 'far');
  bounded(height, 1, 16384, 'height');
  if (!(far > near) || !Number.isInteger(height)) {
    throw new RangeError('camera interval or viewport height');
  }
  const ty = Math.tan(fovYDeg * Math.PI / 360);
  const tx = ty * aspect;
  return {
    near, far, tx, ty, focalPixels: height / (2 * ty),
    planes: [
      normalizedPlane( 1,  0, -tx, 0), // trai
      normalizedPlane(-1,  0, -tx, 0), // phai
      normalizedPlane( 0,  1, -ty, 0), // duoi
      normalizedPlane( 0, -1, -ty, 0), // tren
      normalizedPlane( 0,  0,  -1, -near),
      normalizedPlane( 0,  0,   1, far)
    ]
  };
}

function validateObject(o) {
  if (!o || typeof o.id !== 'string' ||
      !/^[A-Za-z0-9_-]+$/.test(o.id)) {
    throw new TypeError('ASCII object id');
  }
  for (const key of ['x', 'y', 'z']) {
    bounded(o[key], -1e6, 1e6, key);
  }
  bounded(o.radius, 1e-6, 1e5, 'radius');
  if (!Number.isSafeInteger(o.priority) || o.priority < 0 ||
      o.priority > 1000 || typeof o.critical !== 'boolean') {
    throw new TypeError('priority or critical');
  }
  if (!Array.isArray(o.triangles) || o.triangles.length !== 3 ||
      o.triangles.some(t => !Number.isSafeInteger(t) || t <= 0) ||
      o.triangles[0] < o.triangles[1] ||
      o.triangles[1] < o.triangles[2]) {
    throw new RangeError('three non-increasing triangle counts');
  }
}

function sphereCandidate(o, camera) {
  return camera.planes.every(([a, b, c, k]) =>
    a * o.x + b * o.y + c * o.z + k >= -o.radius - EPSILON
  );
}

function referencePixels(o, camera) {
  const depth = -o.z;
  // Khi sphere cham/cat near plane, tranh chia do sau qua nho.
  // Infinity o day chi co nghia "chon LOD chi tiet nhat".
  if (depth - o.radius <= camera.near) return Infinity;
  return 2 * o.radius * camera.focalPixels / depth;
}

function chooseLOD(pixels, previous = null, hysteresis = 0.1) {
  if (typeof pixels !== 'number' || Number.isNaN(pixels) || pixels < 0) {
    throw new RangeError('pixels');
  }
  bounded(hysteresis, 0, 0.25, 'hysteresis');
  if (previous !== null &&
      (!Number.isInteger(previous) || previous < 0 || previous > 2)) {
    throw new RangeError('previous LOD');
  }
  if (previous === null) {
    return pixels >= 180 ? 0 : pixels >= 60 ? 1 : 2;
  }
  let lod = previous;
  while (lod < 2 && pixels < THRESHOLDS[lod] * (1 - hysteresis)) lod++;
  while (lod > 0 && pixels > THRESHOLDS[lod - 1] * (1 + hysteresis)) lod--;
  return lod;
}

function byId(a, b) {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function lowValueFirst(a, b) {
  return Number(a.critical) - Number(b.critical) ||
    a.priority - b.priority ||
    (a.pixels === b.pixels ? 0 : a.pixels < b.pixels ? -1 : 1) ||
    byId(a, b);
}

function planFrame(objects, camera, triangleBudget, oldHistory = new Map()) {
  if (!Array.isArray(objects) || !(oldHistory instanceof Map)) {
    throw new TypeError('objects or history');
  }
  if (!Number.isSafeInteger(triangleBudget) || triangleBudget < 0) {
    throw new RangeError('triangleBudget');
  }
  const ids = new Set();
  // Kiem tra tat ca tai san, ke ca tai san se bi cull.
  for (const o of objects) {
    validateObject(o);
    if (ids.has(o.id)) throw new Error('duplicate id');
    ids.add(o.id);
  }
  const history = new Map();
  const culled = [];
  const candidates = [];
  let total = 0;
  for (const o of objects) {
    if (!sphereCandidate(o, camera)) {
      culled.push(o.id);
      continue;
    }
    const pixels = referencePixels(o, camera);
    const previous = oldHistory.has(o.id) ? oldHistory.get(o.id) : null;
    const desired = chooseLOD(pixels, previous);
    history.set(o.id, desired); // khong luu LOD bi ep boi ngan sach
    candidates.push({
      id: o.id, critical: o.critical, priority: o.priority,
      pixels, desired, lod: desired, triangles: o.triangles, dropped: false
    });
    total += o.triangles[desired];
    if (!Number.isSafeInteger(total)) throw new RangeError('triangle sum');
  }
  const desiredTriangles = total;
  const ranked = [...candidates].sort(lowValueFirst);
  for (const item of ranked) {
    while (total > triangleBudget && item.lod < 2) {
      const before = item.triangles[item.lod];
      item.lod++;
      total -= before - item.triangles[item.lod];
    }
  }
  for (const item of ranked) {
    if (total <= triangleBudget) break;
    if (item.critical) continue;
    item.dropped = true;
    total -= item.triangles[item.lod];
  }
  const draw = candidates.filter(i => !i.dropped).sort(byId).map(i => ({
    id: i.id, desired: i.desired, lod: i.lod,
    triangles: i.triangles[i.lod], critical: i.critical
  }));
  return {
    status: total <= triangleBudget ? 'WITHIN_BUDGET' : 'OVER_BUDGET_REQUIRED',
    triangleBudget, desiredTriangles, selectedTriangles: total,
    culled: culled.sort(),
    dropped: candidates.filter(i => i.dropped).map(i => i.id).sort(),
    draw, history
  };
}

const camera = makeCamera({
  fovYDeg: 60, aspect: 16 / 9, near: 0.1, far: 100, height: 1080
});
const scene = [
  { id: 'hero', x: 0, y: 0, z: -8, radius: 1,
    triangles: [12000, 4000, 1000], priority: 100, critical: true },
  { id: 'arch', x: 1, y: 0, z: -20, radius: 3,
    triangles: [18000, 6000, 1500], priority: 50, critical: false },
  { id: 'tree', x: -3, y: 0, z: -35, radius: 2,
    triangles: [9000, 3000, 750], priority: 20, critical: false },
  { id: 'flower', x: 2, y: -1, z: -15, radius: 0.3,
    triangles: [1200, 400, 100], priority: 5, critical: false },
  { id: 'edge', x: 11, y: 0, z: -10, radius: 1,
    triangles: [6000, 2000, 500], priority: 10, critical: false },
  { id: 'outside', x: 30, y: 0, z: -10, radius: 1,
    triangles: [6000, 2000, 500], priority: 1, critical: false },
  { id: 'behind', x: 0, y: 0, z: 5, radius: 0.5,
    triangles: [6000, 2000, 500], priority: 1, critical: false }
];
const result = planFrame(scene, camera, 10000);
console.log(JSON.stringify({
  status: result.status,
  desiredTriangles: result.desiredTriangles,
  selectedTriangles: result.selectedTriangles,
  culled: result.culled,
  dropped: result.dropped,
  draw: result.draw.map(i => `${i.id}:LOD${i.lod}:${i.triangles}`)
}, null, 2));

// Cac kiem tra nay thuoc mo hinh so hoc, khong phai phep do renderer.
let checks = 0;
function equal(actual, expected) {
  assert.deepEqual(actual, expected);
  checks++;
}
function rejects(action) {
  assert.throws(action);
  checks++;
}
equal(result.desiredTriangles, 39100);
equal(result.selectedTriangles, 6850);
equal(result.culled, ['behind', 'outside']);
equal(result.draw.map(i => i.lod), [2, 2, 2, 1, 2]);
equal(chooseLOD(180), 0);
equal(chooseLOD(60), 1);
equal(chooseLOD(179, 0), 0);
equal(chooseLOD(162, 0), 0);
equal(chooseLOD(161, 0), 1);
equal(chooseLOD(198, 1), 1);
equal(chooseLOD(199, 1), 0);
equal(chooseLOD(54, 1), 1);
equal(chooseLOD(53, 1), 2);
equal(chooseLOD(66, 2), 2);
equal(chooseLOD(67, 2), 1);
equal(chooseLOD(Infinity, 2), 0);
equal(chooseLOD(0, 0), 2);
equal(sphereCandidate({ x: 0, y: 0, z: -0.05, radius: 0.1 }, camera), true);
equal(sphereCandidate({ x: 0, y: 0, z: -101, radius: 1 }, camera), true);
equal(sphereCandidate({ x: 0, y: 0, z: -101.01, radius: 1 }, camera), false);
equal(referencePixels({ z: -0.15, radius: 0.1 }, camera), Infinity);
equal(planFrame(scene, camera, 1000).selectedTriangles, 1000);
equal(planFrame(scene, camera, 999).status, 'OVER_BUDGET_REQUIRED');
equal(result.history.get('hero'), 0); // duoc cap LOD1, lich su van LOD0
rejects(() => chooseLOD(NaN));
rejects(() => chooseLOD(100, 4));
rejects(() => planFrame(scene, camera, -1));
rejects(() => planFrame([...scene, scene[0]], camera, 1000));
rejects(() => planFrame([{ ...scene[0], radius: NaN }], camera, 1000));
rejects(() => planFrame([{ ...scene[0], triangles: [1, 2, 3] }], camera, 1000));
rejects(() => makeCamera({ fovYDeg: 60, aspect: 1, near: 1, far: 1, height: 1080 }));

// Mot diem chac chan trong frustum va mot sphere chua diem do:
// phep thu bao thu khong duoc loai sphere nay.
let seed = 123456789;
function random() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 4294967296;
}
for (let i = 0; i < 1000; i++) {
  const depth = 1 + random() * 79;
  const p = {
    x: (random() * 2 - 1) * depth * camera.tx * 0.95,
    y: (random() * 2 - 1) * depth * camera.ty * 0.95,
    z: -depth
  };
  const radius = 0.1 + random() * 3;
  // |offset| <= sqrt(3) * radius / 2 < radius.
  const sphere = {
    x: p.x + (random() - 0.5) * radius,
    y: p.y + (random() - 0.5) * radius,
    z: p.z + (random() - 0.5) * radius,
    radius
  };
  equal(sphereCandidate(sphere, camera), true);
}
const snapshot = JSON.stringify(scene);
for (let budget = 0; budget <= 40000; budget += 137) {
  const plan = planFrame(scene, camera, budget);
  equal(plan.selectedTriangles, plan.draw.reduce((s, i) => s + i.triangles, 0));
  equal(plan.status === 'WITHIN_BUDGET', budget >= 1000);
  equal(plan.draw.some(i => i.id === 'hero'), true);
  equal(plan.draw.every(i => !plan.culled.includes(i.id)), true);
}
equal(JSON.stringify(scene), snapshot);
equal(planFrame([...scene].reverse(), camera, 10000).draw, result.draw);
console.log(`PASS ${checks} checks`);
```

### 7.2. Kết quả cần đọc được

Với dữ liệu nguyên bản, phần JSON có dạng:

```json
{
  "status": "WITHIN_BUDGET",
  "desiredTriangles": 39100,
  "selectedTriangles": 6850,
  "culled": ["behind", "outside"],
  "dropped": [],
  "draw": [
    "arch:LOD2:1500",
    "edge:LOD2:500",
    "flower:LOD2:100",
    "hero:LOD1:4000",
    "tree:LOD2:750"
  ]
}
```

Cuối chương trình in `PASS 2201 checks` khi toàn bộ các kiểm tra đã vượt qua. Thứ tự tên trong `draw` chỉ để báo cáo ổn định; đây **không phải** thứ tự vẽ đúng cho vật liệu trong suốt. Renderer thực phải lập lệnh theo yêu cầu của các lượt vẽ và vật liệu.

Các giá trị kích thước tham chiếu trước khi áp ngân sách, làm tròn hai chữ số:

| Vật | Pixel tham chiếu | LOD mong muốn | Tam giác mong muốn |
| --- | ---: | ---: | ---: |
| hero | 233,83 | 0 | 12.000 |
| arch | 280,59 | 0 | 18.000 |
| tree | 106,89 | 1 | 3.000 |
| flower | 37,41 | 2 | 100 |
| edge | 187,06 | 0 | 6.000 |
| **Tổng** | Không cộng pixel giữa các vật | — | **39.100** |

`outside` và `behind` không tham gia phép cộng. `edge` có tâm nằm ngoài mặt bên phải nếu chỉ xét điểm tâm, nhưng sphere còn chạm vào frustum nên được giữ. Giữ không có nghĩa chương trình đã chứng minh có fragment thật sự được vẽ; chưa có kiểm tra mesh chính xác, vật che hay rasterization.

### 7.3. Truy vết giảm ngân sách

Với hạn mức 10.000 tam giác:

1. `flower` đã ở LOD 2 nên không giảm được nữa.
2. `edge` giảm từ 6.000 xuống 2.000 rồi 500: tổng còn 33.600.
3. `tree` giảm từ 3.000 xuống 750: tổng còn 31.350.
4. `arch` giảm từ 18.000 xuống 6.000 rồi 1.500: tổng còn 14.850.
5. `hero` được bảo vệ khỏi việc bỏ hẳn, nhưng vẫn có thể hạ từ 12.000 xuống 4.000: tổng còn 6.850, dừng.

Mức giảm 39.100 xuống 6.850 là giảm khoảng 82,48% **ước lượng tam giác của tập ứng viên trong mô hình này**, không phải tuyên bố tăng FPS 82,48%. Kết quả còn dư 3.150 tam giác cho thấy thuật toán không cố dùng hết hạn mức để tối đa chất lượng.

Với ngân sách 1.000, mọi vật được hạ đến LOD 2, rồi trang trí bị bỏ theo thứ tự. Chỉ `hero` ở LOD 2 còn lại, đủ hạn mức. Với ngân sách 999, cùng nội dung bắt buộc cần ít nhất 1.000 nên trả `OVER_BUDGET_REQUIRED`. Không gắn nhãn thành công cho một kế hoạch 1.000 tam giác dưới hạn mức 999.

Nếu không có vật bắt buộc và ngân sách bằng 0, chính sách có thể trả danh sách vẽ rỗng. Điều này chỉ an toàn nếu bên thiết kế thật sự đánh dấu tất cả các vật đó là được phép bỏ. Một cờ cấu hình sai vẫn có thể tạo lỗi trải nghiệm dù phép cộng đúng.

### 7.4. Những kiểm tra có ý nghĩa gì?

- Các ca ngưỡng xác nhận quy tắc bằng nhau, hạ/nâng LOD và bước nhảy qua nhiều mức.
- Các ca near/far xác nhận không bỏ sphere còn chạm vùng nhìn.
- Dữ liệu không hợp lệ được từ chối trước khi quyết định culling; không dùng `NaN` làm lý do khiến vật biến mất âm thầm.
- 1.000 sphere ngẫu nhiên có chứa một điểm chắc chắn nằm trong frustum kiểm tra một tính chất bảo thủ quan trọng. Đây không phải chứng minh mọi lỗi số học đã bị loại bỏ.
- Vòng ngân sách kiểm tra tổng luôn khớp danh sách cấp phát và trạng thái bất khả thi luôn được khai báo khi nội dung bắt buộc tối thiểu không thể vừa.
- Đảo thứ tự mảng đầu vào không đổi kết quả nhờ khóa `id` làm tiêu chí cuối. Mảng scene gốc không bị sửa.

Các kiểm tra trên là kiểm tra logic JavaScript. Chúng không xác nhận engine cụ thể dùng cùng thuật toán, không đo độ trễ GPU, không chứng minh chuyển LOD đẹp và không render Mermaid.

### 7.5. Vì sao chọn những quyết định thiết kế này?

1. **Sphere và phép thử bảo thủ thay vì chỉ thử tâm:** phép tính rẻ, có trường hợp biên định nghĩa rõ và giữ được vật giao mép nhìn như **edge**. Đổi lại, có thể giữ thừa; không quảng cáo tập ứng viên là tập mesh chắc chắn tạo pixel.
2. **Kích thước pixel thay vì chỉ khoảng cách:** cùng một công thức phản ánh cả kích cỡ vật, FOV và viewport. Ta chấp nhận đây là chỉ số tham chiếu xấp xỉ, bảo vệ phép chia ở near plane và không dùng nó làm bằng chứng culling.
3. **Tách lịch sử mong muốn khỏi cấp phát thực:** hysteresis xử lý rung tại ngưỡng, còn ngân sách giải quyết thiếu tài nguyên của khung hiện tại. Nhờ vậy một frame thiếu ngân sách không lén thay đổi lịch sử chất lượng; nhiều camera cũng không dùng chung một trạng thái.
4. **Tham lam có thứ tự ổn định và trạng thái bất khả thi:** ưu tiên, kích thước và **id** cho phép tái hiện quyết định; cờ bắt buộc bảo vệ ý nghĩa tối thiểu của cảnh. Chính sách có thể dư ngân sách và chưa tối ưu chất lượng, nhưng báo rõ **OVER_BUDGET_REQUIRED** khi hạn mức 999 thấp hơn 1.000 tam giác tối thiểu, thay vì xóa **hero** để báo thành công giả.

Các nhánh ngoại lệ có hợp đồng kiểm thử riêng: dữ liệu hỏng bị từ chối trước culling; sphere cắt near plane được giữ và chọn LOD mong muốn 0; hạn mức 0 có thể trả danh sách rỗng chỉ khi toàn bộ ứng viên đều được phép bỏ. Việc nghiệm thu giao diện thực còn phải kiểm tra xem biểu diễn tối thiểu có đọc được và các chuyển tiếp có gây khó chịu hay không.

## 8. Từ mô hình số học đến hệ thống trong engine

### 8.1. Cập nhật đúng thời điểm

Một lượt cập nhật đơn giản nên có thứ tự:

1. Hoàn tất vị trí hiển thị của đối tượng, kể cả nội suy nếu có.
2. Hoàn tất camera dùng để dựng khung hình đó.
3. Cập nhật world bounds của các đối tượng bị thay đổi.
4. Với từng camera, kiểm tra culling và chọn biểu diễn riêng.
5. Gửi danh sách cho các lượt vẽ tương ứng.

Nếu culling dùng vị trí vật lý cũ nhưng renderer dùng vị trí đã nội suy mới, vật di chuyển nhanh có thể bị mất ở mép màn hình. Khi dùng dữ liệu chậm một frame có chủ đích, cần mở rộng bounds bằng cận chuyển động hợp lý và chấp nhận một phần vẽ thừa. Không tự tăng epsilon thật lớn để che mọi lỗi đồng bộ.

Một trò chơi nhiều người vẫn phải cập nhật các vật liên quan đến mô phỏng theo thẩm quyền của mạng, kể cả khi máy khách không vẽ chúng. Camera không được quyết định vật đó có còn tồn tại đối với luật chơi hay không. Nếu có cơ chế giảm cập nhật thực thể từ xa, hãy đặc tả nó riêng với rendering LOD.

### 8.2. Engine thường đã có culling; đừng nhân đôi vô ích

Đoạn JavaScript tự tính mặt phẳng để học nguyên lý. Khi dùng renderer có sẵn, trước tiên tìm hiểu bounds và culling tự động của nó. Không cần vừa kiểm tra toàn bộ scene bằng script mỗi frame, vừa để engine duyệt lại đúng tập đó mà chưa đo lợi ích.

Với API Three.js, `Frustum` hỗ trợ thử sphere/box và thiết lập từ ma trận chiếu với tham số hệ tọa độ, reversed depth. Khi ghép ma trận để đưa điểm world vào clip-space, phải giữ đúng quy ước nhân ma trận và hệ clip của renderer đang sử dụng; không chép công thức trích sáu mặt phẳng của một API sang API khác mà bỏ qua khác biệt. [Three.js: Frustum](https://threejs.org/docs/pages/Frustum.html)

Một cách tích hợp mức nền tảng:

| Môi trường | Điểm bắt đầu | Điều cần xác nhận trong dự án |
| --- | --- | --- |
| Three.js | Bounds của geometry, đối tượng `LOD`, công cụ thống kê renderer | Ngưỡng API đang dùng theo khoảng cách hay chỉ số tự triển khai; lịch sử cho nhiều camera |
| Unity | `LOD Group`, bounds bao trọn các renderer của nhóm | Ngưỡng theo chiều cao màn hình, phương thức chuyển tiếp, chất lượng ở camera thực |
| Godot | Mesh LOD khi nhập tài sản, visibility ranges khi cần biểu diễn thủ công | Cấu hình viewport, phạm vi nhóm, hiệu quả thực trong cảnh mục tiêu |

Bảng chỉ định hướng nơi bắt đầu, không phải mã tích hợp theo một phiên bản engine cụ thể. Giữ tài liệu đúng phiên bản dự án khi triển khai; không dựa vào nhãn “latest” để giả định API của bản đang dùng.

### 8.3. Phân vùng không gian trước khi kiểm tra từng vật

Với `N` đối tượng đầu vào, demo kiểm tra tuyến tính từng sphere rồi sắp xếp ứng viên và các danh sách báo cáo. Chi phí tổng thể ở trường hợp xấu nhất là `O(N log N)`, bộ nhớ phụ `O(N)`; riêng phần thử sáu mặt phẳng là `O(N)`. Khi số đối tượng lớn, quét hết mọi vật mỗi camera có thể trở thành nút thắt CPU.

Có thể nhóm không gian thành các ô hoặc một cây bounds:

- Nhóm chắc chắn ở ngoài: bỏ cả nhóm, tránh kiểm tra từng con.
- Nhóm giao biên: tiếp tục xuống các nhóm nhỏ hơn.
- Nhóm hoàn toàn ở trong: có thể bỏ một số phép kiểm tra con nếu bất biến của cấu trúc cho phép; vẫn cần chọn LOD và các điều kiện khác.

Đổi lại, nhóm quá lớn làm bounds rộng, giữ nhiều vật thực tế ngoài vùng nhìn. Nhóm quá nhỏ làm tăng số node và công duyệt. Chọn kích thước ô từ bố cục và phép đo, không từ ý tưởng “gộp tất cả luôn nhanh nhất”.

Instancing cũng có sự đánh đổi tương tự: gom một nghìn cây chung một nhóm lớn có thể giảm lệnh vẽ nhưng làm giảm khả năng loại bỏ từng vùng. Cần biết culling được thực hiện ở mức instance, nhóm hay chunk trong cách triển khai đang dùng, thay vì suy từ tên kỹ thuật.

### 8.4. HLOD, impostor và occlusion khi cần

Với khu nhà ở xa, một biểu diễn chung cho cả cụm có thể rẻ hơn hàng trăm LOD riêng. Đây là hướng HLOD: thay nhiều đối tượng bằng biểu diễn cấp nhóm. Godot mô tả visibility ranges dùng cho HLOD và khả năng thay mesh gần bằng sprite impostor xa. Cần chọn ranh giới nhóm sao cho tiết kiệm lệnh vẽ mà vẫn giữ cơ hội culling ở gần. [Godot: Visibility ranges (HLOD)](https://docs.godotengine.org/en/stable/tutorials/3d/visibility_ranges.html)

Impostor không miễn phí: có thể tăng diện tích vật liệu trong suốt, lộ góc nhìn sai hoặc khó khớp ánh sáng. Nếu biểu diễn xa nhìn xuyên qua nhiều lớp lá bằng alpha, ít tam giác hơn chưa chắc ít công fragment hơn. Kiểm tra cả chuyển tiếp và trường hợp nhìn chéo.

Occlusion culling hữu ích khi có nhiều vật bị che sau tường hay phòng; nó không cần thiết chỉ vì cảnh có nhiều đối tượng. Godot lưu ý có những cảnh ít cơ hội che khuất mà chi phí thiết lập và CPU không đáng với lợi ích. Chọn occluder đơn giản và so sánh bật/tắt trên cảnh đại diện. Demo của bài **không có occlusion culling**. [Godot: Occlusion culling](https://docs.godotengine.org/en/stable/tutorials/3d/occlusion_culling.html)

### 8.5. Camera phụ và các lượt vẽ khác

Đừng chỉ có một biến toàn cục `visible` cho mỗi đối tượng:

- Camera chính và camera phụ có frustum và kích thước viewport riêng.
- Bóng dùng tập vật đổ bóng phù hợp với ánh sáng và vùng nhận bóng; vật ngoài camera chính vẫn có thể tạo bóng nhìn thấy.
- Phản chiếu có góc nhìn và mức chi tiết khác.
- Một icon giao diện có thể cần hiện ngay cả khi mesh 3D không được cấp phát.

Có thể quản lý ngân sách riêng từng lượt, hoặc một ngân sách tổng có phần dự phòng rõ ràng. Không cộng bừa những con số đang mô tả phạm vi khác nhau. Ví dụ, camera chính chọn 80.000 tam giác còn camera phụ chọn 20.000, tổng lượt màu là 100.000 nếu mỗi tập được vẽ một lần theo các giả định đó. Không được gọi 80.000 là toàn bộ chi phí frame khi chưa xét camera phụ và các lượt khác.

## 9. Thử nghiệm hiệu năng: tìm đúng nguyên nhân

### 9.1. Thiết kế một phép so sánh có thể lặp lại

Chọn một lộ trình camera cố định qua ít nhất ba vùng: nhìn gần nhiều tài sản, nhìn xa toàn cảnh, và sát mép culling. Ghi rõ build, thiết bị, độ phân giải, FOV, thiết lập vật liệu, giới hạn FPS và nguồn điện. Làm nóng tài sản trước để không nhầm chi phí nhập lần đầu với chi phí vẽ ổn định, nhưng cũng ghi riêng tình huống nạp mới nếu trò chơi thực gặp nó.

So sánh từng thay đổi, không bật đồng thời mọi tối ưu:

| Cấu hình thử | Điều giữ nguyên | Câu hỏi cần trả lời |
| --- | --- | --- |
| Gốc | Camera và scene cố định | Nút thắt ban đầu nằm ở đâu? |
| Chỉ LOD | Culling và vật liệu giữ nguyên | Giảm hình học có giảm thời gian GPU/CPU liên quan không? |
| Chỉ cải thiện culling | LOD giữ nguyên | Đã bỏ được đủ công để bù chi phí kiểm tra chưa? |
| LOD + culling | Cùng nội dung quan trọng | Hai kỹ thuật kết hợp có còn lợi ích không? |
| Áp ngân sách | Giữ tiêu chí đọc hình | Chất lượng giảm có nằm trong mức chấp nhận? |

Theo dõi thời gian khung hình và phân phối của nó, chẳng hạn median và p95 trong cùng cửa sổ lấy mẫu. FPS trung bình có thể che mất một số khung hình giật mạnh lúc nhiều vật đồng thời đổi LOD. Đánh dấu đoạn camera tương ứng thay vì chỉ đưa một con số tổng.

### 9.2. Các số nên ghi cùng nhau

- Thời gian CPU cho culling/chọn LOD, cập nhật scene và gửi lệnh.
- Thời gian GPU theo lượt, nếu công cụ hỗ trợ đo đúng.
- Số ứng viên trước/sau culling, số tam giác theo phạm vi đã khai báo.
- Draw call, số vật liệu và số lượt vẽ.
- Số lần đổi LOD mỗi giây và số vật cùng cross-fade.
- Bộ nhớ mesh/texture đang thường trú; thời điểm streaming hay biên dịch shader.
- Số lần chính sách trả “bất khả thi”; danh tính nhóm tài sản gây vượt.
- Hình ảnh so sánh và lỗi nhìn thấy: vật biến mất, đường viền nhảy, chữ không đọc được.

Nếu giảm tam giác nhưng thời gian không giảm, đó là dữ kiện cần học, không phải lý do sửa báo cáo để trông tốt hơn. Thử giảm độ phân giải có kiểm soát: nếu GPU cải thiện rõ khi giảm số pixel nhưng ít đổi khi giảm hình học, hãy điều tra công fragment, vật liệu hoặc băng thông. Đây là dấu hiệu định hướng, không phải chẩn đoán chắc chắn cho mọi pipeline.

### 9.3. Không dùng ngân sách phản ứng quá nhanh

Một bộ điều khiển thấy frame chậm liền hạ LOD, thấy frame nhanh liền nâng lại có thể dao động. Có thể dùng cửa sổ lấy mẫu, hai ngưỡng nâng/hạ khác nhau và thời gian lưu trạng thái tối thiểu. Giữ giới hạn chất lượng tối thiểu cho nội dung quan trọng.

Không tự thay đổi ngân sách mỗi frame dựa vào `Date.now()` của hàm lập kế hoạch rồi tuyên bố đó là thời gian render. Hàm chỉ chạy trên CPU; GPU có thể xử lý bất đồng bộ. Demo giữ ngân sách cố định để cô lập bài toán và làm kết quả tái lập được.

## 10. Lỗi thường gặp và cách sửa

Bảng giữ tách biệt triệu chứng, giả thuyết và thao tác xác minh; chỉ áp dụng bản sửa sau khi dữ kiện xác nhận giả thuyết tương ứng.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả cần kiểm tra | Phép phân biệt | Cách sửa cụ thể sau xác nhận |
| --- | --- | --- | --- |
| Cây mất đột ngột ở mép màn hình | Bounds quá nhỏ hoặc sai không gian làm loại nhầm phần lá còn thấy | Bật vẽ bounds; tạm dùng bounds lớn hơn đã biết bao đủ để so sánh | Tính lại bounds bao cả lá và chuyển sang cùng không gian với mặt phẳng; thêm ca sphere giao mép vào kiểm thử |
| Cho rằng vật sau camera còn được giữ chắc chắn là lỗi | Sphere rất lớn có thể giao near; false positive bảo thủ làm tăng số ứng viên nhưng không nhất thiết sai hình | Kiểm tra cả tâm và bán kính; xem bounds có thật sự quá rộng không | Nếu bounds sai thì thu về thể tích vẫn bao đủ; nếu đúng thì giữ ứng viên hoặc dùng bước thử chính xác hơn có đo chi phí, không đổi thành phép thử tâm |
| Culling thay đổi bất hợp lý khi vật xoay tại chỗ | Bounds world không cập nhật hoặc bị trộn với tọa độ local, gây mất hình theo góc | Vẽ bounds và frustum trong cùng không gian, giữ cố định camera | Cập nhật transform trước bounds và culling; tính cận scale/shear phù hợp, kiểm thử nhiều góc xoay |
| LOD chớp qua lại khi đứng yên | Không có hysteresis, camera rung hoặc hai camera ghi chung state | Ghi chuỗi pixel, LOD mong muốn và cameraId | Dùng hai ngưỡng nâng/hạ riêng với lịch sử theo cặp camera–object; kiểm thử 179–181 px và đúng các ranh giới 162/198 px |
| Giảm tam giác nhiều nhưng FPS không đổi | Tối ưu sai nút thắt hoặc so hai cảnh khác nhau, dẫn đến kết luận hiệu quả giả | So CPU/GPU timeline và thử từng biến trong cùng đoạn camera | Đưa camera/build/viewport về cùng điều kiện; tập trung vào lượt hoặc script đang giới hạn frame, không tiếp tục giảm mesh theo phần trăm mù quáng |
| Giật theo đợt khi chuyển cảnh | Nhiều LOD đổi cùng lúc hoặc tài sản chưa sẵn tạo đỉnh chi phí | Ghi số chuyển mức, sự kiện tải và thời gian frame | Chuẩn bị tài sản trước vùng chuyển; giới hạn chuyển tiếp đồng thời hoặc thêm ổn định thời gian, rồi so p95 và bộ nhớ |
| Vật xa bỗng tối/sáng khác khi chuyển LOD | Normal, UV hoặc vật liệu không khớp làm lộ đường chuyển | So các LOD cùng transform, ánh sáng và camera cố định | Sửa normal/UV/vật liệu và pivot của chuỗi tài sản; xem lại hình ảnh tại cả hai phía ngưỡng |
| Bóng biến mất dù vùng nhận bóng còn hiện | Tái dùng tập nhìn thấy của camera chính cho shadow pass nên thiếu vật đổ bóng | Kiểm tra riêng danh sách vật đổ bóng và frustum của lượt tương ứng | Tạo tập ứng viên cho lượt bóng theo phạm vi của nó; thêm ca vật ngoài camera chính vẫn đổ bóng vào vùng nhìn |
| Ngân sách báo vừa nhưng GPU vẫn quá tải | Chỉ đếm lượt chính, bỏ sót pixel/pass/instance nên chỉ số không đại diện toàn frame | Ghi định nghĩa chỉ số và đối chiếu frame capture | Tách số liệu theo lượt/camera/instance; đo GPU đúng phạm vi và bổ sung chỉ tiêu vật liệu hoặc pixel khi cần |
| Vật tương tác biến mất dưới áp lực | Gắn sai loại được phép bỏ hoặc thiếu giới hạn chất lượng tối thiểu làm mất tín hiệu luật chơi | So ưu tiên với yêu cầu gameplay, không chỉ kích thước | Đánh dấu nội dung bắt buộc và quy định LOD/icon tối thiểu; báo bất khả thi nếu không vừa, không xóa entity hay collider |

Cách chẩn đoán phải giữ được một đường đi an toàn: tạm vô hiệu hóa **một tối ưu hình ảnh** để so sánh, không xóa đối tượng khỏi thế giới để “sửa” hình. Chỉ sửa bounds sau khi biết nó đang sai ở đâu; bounds cực lớn cho mọi vật thường chỉ che lỗi và làm culling vô dụng.

## 11. Bài thực hành

Các bài dưới đây độc lập. Không cần dùng dữ liệu khu vườn để giải bài 1 và 3. Tự tính trước khi mở phần đối chiếu.

### Bài 1: chọn LOD đúng đơn vị

Một camera phối cảnh có chiều cao viewport 900 px, FOV dọc 90°. Vật có đường kính tham chiếu 2 m, tâm ở độ sâu 10 m. Dùng công thức xấp xỉ trong bài và ngưỡng cơ sở `[180, 60]` px, chưa có lịch sử.

1. Tính tiêu cự pixel, kích thước tham chiếu và LOD.
2. Giữ FOV và độ sâu, đổi chiều cao viewport thành 1800 px. Kết quả thay đổi thế nào?
3. Một camera trực giao được đặt ở cùng vị trí. Có đủ dữ kiện để tính bằng công thức vừa dùng không? Nếu không, cần thêm gì?

<details>
<summary>Đối chiếu bài 1</summary>

1. `tan(45°) = 1`, nên `f = 900 / 2 = 450 px`. `p = 2 × 450 / 10 = 90 px`. Chọn LOD 1.
2. `f = 900 px`, `p = 180 px`. Lần đầu chọn LOD 0 vì ngưỡng cơ sở dùng `>=`. Nếu đây là lần cập nhật của cùng camera có lịch sử LOD 1 và hysteresis 10%, nó vẫn giữ LOD 1 đến khi vượt 198 px. Vì vậy cần nói rõ đang reset lịch sử hay giữ lịch sử.
3. Không dùng công thức chia độ sâu cho camera trực giao. Cần kích thước vùng nhìn trực giao theo chiều dọc và chiều cao viewport; từ đó quy đổi mét sang pixel. Độ sâu có ảnh hưởng đến near/far, nhưng không làm vật thu nhỏ theo phối cảnh.

</details>

### Bài 2: ngân sách có khả thi không?

Một tập đã qua culling có ba vật, không có lịch sử. A bắt buộc, B và C là trang trí. Trước áp ngân sách, cả ba đều đã được chọn LOD 1. Chính sách hạ toàn bộ đối tượng ít ưu tiên trước, sau đó mới bỏ trang trí, đúng như demo.

| Vật | Tam giác LOD 0 / 1 / 2 | Ưu tiên | Bắt buộc |
| --- | --- | ---: | --- |
| A | 8.000 / 3.000 / 1.200 | 100 | Có |
| B | 6.000 / 2.000 / 500 | 20 | Không |
| C | 4.000 / 1.000 / 300 | 5 | Không |

1. Với ngân sách 4.000, nêu thứ tự hạ và tổng cuối.
2. Với ngân sách 1.000, danh sách cuối là gì và báo trạng thái nào?
3. Vì sao “bỏ luôn A để vừa 1.000” không phải sửa lỗi kỹ thuật hợp lệ theo hợp đồng này?

<details>
<summary>Đối chiếu bài 2</summary>

1. Ban đầu tổng là `3.000 + 2.000 + 1.000 = 6.000`. Hạ C xuống 300 còn 5.300, hạ B xuống 500 còn 3.800. Đã vừa nên giữ A ở LOD 1; không cần bỏ vật nào.
2. Sau khi hạ cả ba đến LOD 2, tổng là `1.200 + 500 + 300 = 2.000`. Bỏ C còn 1.700, bỏ B còn 1.200. Giữ A và báo `OVER_BUDGET_REQUIRED`, vì 1.200 lớn hơn 1.000.
3. A đã được khai báo bắt buộc đối với tập ứng viên. Bỏ A vi phạm yêu cầu trải nghiệm dù phép cộng vừa ngân sách. Cần thay tài sản tối thiểu, thay cách biểu diễn giữ ý nghĩa hoặc điều chỉnh ngân sách có lý do, không lặng lẽ phá hợp đồng.

</details>

### Bài 3: phép thử hình cầu ở mặt phẳng

Một mặt phẳng có phương trình chưa chuẩn hóa `2x + 3 = 0`, phía trong có giá trị không âm. Hình cầu tâm `x = -2`, bán kính `0,6`. Không cần xét y, z vì mặt phẳng chỉ phụ thuộc x.

1. Giá trị biểu thức tại tâm là bao nhiêu?
2. Có thể loại hình cầu bằng mặt phẳng này không?
3. Nếu bán kính đổi thành `0,4` thì sao?
4. Chỉ kiểm tra tâm ở phía âm có đủ an toàn không?

<details>
<summary>Đối chiếu bài 3</summary>

1. Giá trị là `2 × (-2) + 3 = -1`.
2. Độ dài pháp tuyến là 2. Phải so `-1 < -0,6 × 2`, tức `-1 < -1,2`, sai. Không loại được; hình cầu còn chạm phía trong. Chuẩn hóa cũng cho kết quả tương đương: khoảng cách có dấu `-0,5`, so với `-0,6`.
3. So `-1 < -0,4 × 2`, tức `-1 < -0,8`, đúng: hình cầu hoàn toàn ngoài mặt phẳng này nên loại được.
4. Không. Trong trường hợp bán kính 0,6, tâm ở ngoài nhưng một phần hình cầu ở trong. Dùng điểm tâm thay thể tích bao gây bỏ nhầm.

</details>

### Bài 4: đề xuất phép đo, không đoán FPS

Một cảnh đã giảm 70% tam giác ở camera chính nhưng thời gian khung hình chỉ từ 24 ms xuống 23,8 ms. Cảnh có nhiều tán lá alpha, hai lượt phản chiếu và script tìm đường tiêu tốn CPU. Hai số thời gian là dữ kiện giả định cho bài tập, chưa có timeline hay số đo từng lượt. Hãy đề xuất ba phép đo hoặc thí nghiệm tách biệt để biết nên làm gì tiếp. Không được kết luận chắc chắn một nguyên nhân chỉ từ hai số thời gian trên.

**Đầu ra cần nộp:** bảng ba dòng, mỗi dòng ghi giả thuyết, phép đo/biến thay đổi, điều kiện phải giữ nguyên và dấu hiệu giúp ủng hộ hoặc bác bỏ giả thuyết. Nêu thêm một câu giới hạn suy luận; không phải tạo benchmark hay bịa số đo còn thiếu.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

Một bảng trả lời có thể nghiệm thu như sau; các dấu hiệu bên dưới là kết quả **cần quan sát**, không phải số đo đã có:

| Giả thuyết | Phép đo / biến thay đổi | Giữ nguyên | Dấu hiệu phân biệt |
| --- | --- | --- | --- |
| Script tìm đường hoặc gửi lệnh CPU đang giới hạn frame | Đọc CPU/GPU timeline và thời gian các script/lượt; nếu cần, tạm tắt riêng script tìm đường trong bản thử kiểm soát | Lộ trình camera, scene, viewport, thiết bị, build và các cấu hình GPU | CPU giảm mà GPU tương đương giúp định vị phần công CPU; chỉ kết luận nó giới hạn frame nếu timeline cho thấy nó nằm trên đường gây chờ. Không cộng CPU/GPU độc lập máy móc |
| Tán lá alpha gây công fragment/pixel lớn | Giảm riêng độ phân giải ở bản thử, đọc thời gian GPU của lượt tán lá và xem overdraw/vật liệu | FOV, vị trí camera, mật độ cây, vật liệu, số lượt, script và chính sách hình học | Thời gian GPU lượt đó giảm rõ theo số pixel trong khi công hình học gần tương đương là dấu hiệu hỗ trợ giả thuyết; không đủ để quy mọi chi phí cho alpha. Nếu engine tự đổi LOD theo độ phân giải, khóa LOD cho phép so này |
| Hai lượt phản chiếu chứa chi phí không được chỉ số camera chính mô tả | Ghi số lần vẽ/tam giác và thời gian từng lượt; thay riêng tần suất hoặc cấu hình phản chiếu trong bản thử | Camera chính, viewport, script, tài sản, các lượt còn lại | Lượt phản chiếu tốn thời gian đáng kể và tổng GPU đổi theo can thiệp là bằng chứng cần xem lại phạm vi ngân sách. Nếu ít thay đổi, tiếp tục điều tra thay vì đổ lỗi chỉ vì có hai lượt |

Chưa có timeline và độ biến thiên mẫu nên hai giá trị 24 ms/23,8 ms không đủ xác định nút thắt hoặc khẳng định cải thiện có ý nghĩa; phải lặp lại phép đo trong cùng điều kiện và xem phân phối thời gian.

Có thể thêm thử nghiệm tạm tắt script tìm đường trong cảnh kiểm soát, nhưng phải ghi rõ đó không còn là trò chơi đầy đủ. Không dùng kết quả ấy để công bố hiệu năng sản phẩm nguyên bản. Mục tiêu của phép đo là phân lập nguyên nhân, không chọn số đẹp nhất.

</details>

## 12. Câu hỏi tự kiểm tra

Hãy thử giải thích bằng lời của mình:

1. Tại sao vật ngoài frustum của camera chính vẫn có thể cần cập nhật vật lý hoặc vẽ bóng?
2. Tại sao tâm ngoài mặt phẳng không đủ để loại một hình cầu?
3. Ngưỡng 100 px, 10% chiều cao màn hình và 30 m khác nhau ở đâu?
4. Vì sao hysteresis cần lịch sử riêng cho camera, còn LOD bị ép giảm do ngân sách nên được phân biệt với LOD mong muốn?
5. Khi nào một kế hoạch nên báo bất khả thi thay vì âm thầm bỏ nội dung?
6. Vì sao tỷ lệ giảm tam giác không chuyển trực tiếp thành tỷ lệ tăng FPS?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Frustum của camera chính chỉ xác định cơ hội góp hình vào lượt đó, không quyết định thẩm quyền mô phỏng. Vật ngoài màn hình vẫn có thể va chạm, phát âm thanh, liên quan luật chơi hoặc đổ bóng lên vùng đang thấy; vì vậy danh sách gameplay, camera phụ và lượt bóng phải có quy tắc riêng.
2. Một tâm âm theo phương trình mặt phẳng chưa chứng minh toàn sphere âm. Chỉ loại khi khoảng cách có dấu nhỏ hơn âm bán kính với pháp tuyến chuẩn hóa, hoặc dùng **s < -r × |n|** khi chưa chuẩn hóa; phần thể tích giao biên phải được giữ.
3. 100 px là kích thước tuyệt đối trên viewport; 10% chiều cao tương ứng **0,1 × H** px; 30 m là khoảng cách trong không gian. Chúng chỉ quy đổi được khi biết thêm camera, kích thước vật và quy ước đo, nên không sao chép nguyên ngưỡng giữa ba đơn vị.
4. Hai camera có góc nhìn và lịch sử khác nhau; dùng chung state khiến chúng thay nhau kéo LOD. LOD mong muốn thể hiện trạng thái thị giác có hysteresis, còn LOD thực cấp phản ánh ngân sách tạm thời; ghi đè hai thứ vào nhau có thể trì hoãn phục hồi chất lượng dù ngân sách đã hết áp lực.
5. Khi đã hạ đến các biểu diễn tối thiểu được phép và bỏ hết nội dung được phép bỏ mà phần bắt buộc vẫn vượt ngân sách, cần báo bất khả thi. Cờ trạng thái giữ cho thiếu tài nguyên được xử lý bằng thiết kế/tài sản thay vì âm thầm vi phạm yêu cầu trải nghiệm.
6. Tam giác chỉ mô tả một loại công; frame còn có CPU, shader, băng thông, pixel và nhiều lượt vẽ. CPU/GPU còn có thể chồng lấp, nên phải so thời gian và timeline trong điều kiện kiểm soát; giảm 70% tam giác không suy ra tăng 70% FPS.

</details>

Nếu còn nhầm giữa “không vẽ” và “không tồn tại”, hãy quay lại hợp đồng ở phần 2 và 6 trước khi thêm tối ưu. Một hệ thống rẻ hơn nhưng làm mất tín hiệu luật chơi không phải tối ưu thành công.

Khi đưa vào nguyên mẫu, tối thiểu nên quan sát được bounds, vùng nhìn, LOD mong muốn, LOD thực cấp, lý do bị bỏ và số lần vượt ngân sách. Có công cụ giải thích quyết định sẽ tiết kiệm nhiều thời gian hơn việc chỉ có một thanh “chất lượng” mà không biết nó đang làm gì.

## 13. Checklist nghiệm thu

- [ ] Khai báo rõ ngân sách tính tam giác của camera/lượt nào, số instance và những công đoạn chưa được tính.
- [ ] Cập nhật camera, transform và bounds đúng thứ tự; bounds bao đủ hình học biến dạng thực sự được vẽ.
- [ ] Đối chiếu quy ước tọa độ, hướng pháp tuyến và chuẩn hóa; ca sphere cắt near/far hoặc mép bên không bị loại nhầm.
- [ ] Ghi rõ đơn vị ngưỡng LOD và cách xử lý phối cảnh, trực giao, near plane; không dùng kích thước xấp xỉ làm bằng chứng vô hình.
- [ ] Kiểm thử lần xuất hiện đầu, đúng ranh giới nâng/hạ và dao động quanh ngưỡng; lịch sử riêng cho từng camera–object.
- [ ] Quan sát được cả LOD mong muốn và LOD thực cấp; áp lực ngân sách không ghi đè lịch sử mong muốn.
- [ ] Đối chiếu tổng tam giác với danh sách cấp phát; thứ tự đầu vào khác nhau vẫn tạo kết quả ổn định theo chính sách đã công bố.
- [ ] Thử hạn mức 0, hạn mức đúng bằng tối thiểu bắt buộc và nhỏ hơn tối thiểu; không bỏ nội dung bắt buộc để báo thành công giả.
- [ ] Từ chối dữ liệu không hữu hạn, ID trùng và chuỗi tam giác sai trước khi culling; scene đầu vào không bị sửa ngoài ý muốn.
- [ ] Giữ quy tắc gameplay/collider riêng và nghiệm thu camera phụ/lượt bóng; không dùng một biến visible cho mọi phạm vi.
- [ ] So ảnh cùng điều kiện tại các ranh giới LOD, kiểm tra đường viền/vật liệu và chất lượng tối thiểu của tín hiệu tương tác.
- [ ] Đo thời gian CPU/GPU trên thiết bị mục tiêu với camera/build/viewport cố định; ghi rõ phép thử JavaScript không phải phép đo GPU hay bằng chứng tăng FPS.

**Điểm cần nhớ:** loại bỏ khi có bằng chứng hình học an toàn; chọn chi tiết theo độ quan trọng thị giác; phân bổ ngân sách mà không phá ý nghĩa trò chơi; và dùng phép đo trên nền tảng mục tiêu để kiểm chứng lợi ích.

## 14. Tài liệu tham khảo

Các liên kết được đối chiếu khi soạn bài; API cụ thể cần khớp phiên bản dự án. Công thức, số liệu khu vườn, thuật toán phân bổ và bài tập ở đây là mô hình học tập của bài, không phải benchmark hay bản sao pipeline nội bộ của các engine.

- [Three.js: LOD](https://threejs.org/docs/pages/LOD.html): cơ chế các mức chi tiết theo khoảng cách và tham số hysteresis.
- [Three.js: Frustum](https://threejs.org/docs/pages/Frustum.html): kiểm tra giao với thể tích bao và thiết lập mặt phẳng từ ma trận.
- [Three.js: BufferGeometry](https://threejs.org/docs/pages/BufferGeometry.html): cấu trúc geometry, chỉ mục, nhóm và bounds.
- [Unity: LOD Group component reference, Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/graphics-performance-profiling/lod/lod-group/class-lodgroup): ngưỡng theo tỷ lệ chiều cao màn hình và cấu hình nhóm LOD.
- [Godot: Mesh level of detail](https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html): sinh LOD, chỉ số screen-space và cách so sánh hiệu quả.
- [Godot: Visibility ranges (HLOD)](https://docs.godotengine.org/en/stable/tutorials/3d/visibility_ranges.html): thay biểu diễn theo phạm vi, nhóm nhiều vật và impostor.
- [Godot: Occlusion culling](https://docs.godotengine.org/en/stable/tutorials/3d/occlusion_culling.html): loại phần bị che và các điều kiện ảnh hưởng hiệu quả.
