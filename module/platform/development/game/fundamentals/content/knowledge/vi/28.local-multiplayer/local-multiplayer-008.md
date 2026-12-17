# Kiểm thử giao diện và hiệu năng khi có nhiều góc nhìn

> **Trọng tâm bài học:** Xây dựng phép kiểm thử giao diện theo từng người chơi và quy trình đo nhiều góc nhìn có thể tái hiện, từ quyền sở hữu đầu vào đến cách đọc khung hình chậm. **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn với đúng tầng bằng chứng; mô hình dữ liệu tổng hợp không thay thế phép đo trên thiết bị, ảnh render hoặc quan sát người chơi thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập ma trận kiểm thử cho một, hai và bốn góc nhìn, kể cả chuyển bố cục và mất thiết bị.
- Kiểm tra quyền sở hữu viewport, giao diện và đầu vào mà không đồng nhất số camera với số thế giới gameplay.
- Chuyển vùng an toàn về đúng hệ tọa độ, giao với từng viewport và phát hiện bố cục thiếu chỗ.
- Thu một lượt đo có cấu hình, đường đi, pha làm nóng và cửa sổ mẫu rõ ràng.
- Đọc frame time, CPU, GPU, percentile, tỷ lệ vượt ngân sách và khung hình dài mà không cộng nhầm các đại lượng chồng lấp.
- Phân biệt lỗi hợp đồng, lỗi capture, hồi quy hiệu năng và câu hỏi khả năng đọc chưa được kiểm chứng.

## 1. Bối cảnh và điều kiện chuẩn bị

Một bản dựng chạy mượt khi chỉ có P1 chưa chứng minh được chế độ bốn người đã sẵn sàng. Khi chia cửa sổ, mỗi người nhận ít diện tích hiển thị hơn, nhưng trò chơi có thể phải chuẩn bị cảnh, lệnh vẽ, hậu kỳ và giao diện cho nhiều camera. Một lỗi điều phối đầu vào còn có thể khiến P2 bấm vào menu của P1 dù mọi hình chữ nhật đều đúng vị trí.

Bài này xây dựng một cách kiểm thử có thể lặp lại cho trò chơi nhà kính cục bộ, không bạo lực. Người chơi chăm các luống cây trong cùng một thế giới; giao diện và góc nhìn có thể dùng chung hoặc chia theo người. Ta tách ba thứ: hợp đồng dữ liệu có thể kiểm bằng chương trình, chi phí cần đo trong bản dựng thật và trải nghiệm chỉ người chơi mới có thể đánh giá.

Các timing trong ví dụ JavaScript đều được tạo tổng hợp. Chúng dùng để kiểm tra bộ phân tích, không phải benchmark của Godot, Unity, GPU, tay cầm hay một nhóm người chơi thực.

Bạn cần biết tọa độ hình chữ nhật, vòng lặp cập nhật, scene/camera, đầu vào theo người chơi và HUD. Ví dụ chạy bằng Node.js với thư viện chuẩn, không cần engine hoặc gói ngoài. Khi tích hợp, cố định phiên bản engine, package, pipeline và API đồ họa.

**Sản phẩm của buổi thực hành** gồm bảng cấu hình, bộ thao tác tái hiện, biên bản lỗi UI, các lượt đo riêng biệt và kết luận đúng phạm vi bằng chứng. Nó không chỉ là một số FPS.

## 2. Ba câu hỏi không thay thế được nhau

### 2.1 Hợp đồng: đúng người, đúng vùng, đúng đời

Điểm số trong ô P2 phải được suy ra từ trạng thái đã xác nhận của P2. Nó không được đổi vì callback render P1 chạy trước. Con trỏ ở nửa phải cũng không tự chứng minh thiết bị đó có quyền điều khiển giao diện bên phải.

Ba lớp kiểm cơ bản:

1. **Sở hữu nội dung:** viewport thuộc slot nào; HUD riêng hay HUD đội.
2. **Sở hữu đầu vào:** thiết bị/nguồn sự kiện đang ghép với slot nào.
3. **Đời hiệu lực:** sự kiện còn thuộc lần ghép thiết bị và bố cục đang sống không.

Assertion có thể kiểm quy tắc dữ liệu. Nhưng assertion hộp chữ không xác nhận phông tiếng Việt đã rasterize đúng, nút dễ nhận biết hoặc tay cầm thật phát callback theo thứ tự giả định.

### 2.2 Hiệu năng: công việc gì làm cửa sổ đo không đạt?

Với mục tiêu 60 khung/giây, khoảng thời gian tham chiếu là \(1000/60 \approx 16{,}667\) ms. Bộ mẫu dùng policy minh họa: **16,7 ms**, tối đa **5%** mẫu vượt ngân sách và không có mẫu dài hơn **50 ms**.

Đây là hợp đồng của dữ liệu học tập, không phải chuẩn phổ quát. Nếu dự án có mục tiêu khác, thay policy trước khi đo. Không đổi ngưỡng sau khi thấy lượt chạy xấu để biến nó thành đạt.

### 2.3 Trải nghiệm: người chơi có hiểu và thao tác được không?

HUD có thể nằm trọn trong viewport nhưng quá nhỏ khi ngồi xa. Capture có thể đạt mà nhãn mục tiêu chỉ hiện trong vài khung hình. Lỗi đọc chữ không được sửa bằng cách tăng giới hạn frame time.

Khi quan sát người chơi, dùng tác vụ cụ thể và quyền dừng rõ: “P2 mở tùy chọn của mình, tăng cỡ chữ, rồi trở lại luống đang chăm”. Không yêu cầu chịu khó chịu để hoàn thành test. Ghi riêng lỗi kỹ thuật, tự dừng và tác vụ chưa xong. Một số ít người thử không tạo thành chứng nhận khả năng tiếp cận.

## 3. Chia màn hình không chỉ là chia số pixel

Có thể phân loại công việc:

\[
W \approx W_\text{shared} + \sum_{v=1}^{N} W_{\text{view},v} + W_\text{composite}.
\]

Đây là cách đặt giả thuyết, không phải công thức cộng thời gian đo của CPU/GPU.

- `shared`: mô phỏng thế giới, quy tắc chăm cây, một phần animation và tài nguyên dùng chung.
- `view`: culling, chuẩn bị lệnh vẽ, hiệu ứng và HUD phụ thuộc camera.
- `composite`: ghép render target, đường phân cách, overlay chung và trình bày cuối.

Nếu cửa sổ 1600×900 được phủ bằng bốn ô không chồng, tổng diện tích vẫn là 1.440.000 pixel. Nhưng chuẩn bị cảnh cho bốn camera không tự thành một phần tư. Hai camera cùng thấy nhà kính có thể lặp công việc dù texture dùng chung.

Ngược lại, không phải mọi thứ nhân bốn. Ví dụ chỉ có một thế giới, một lần commit hành động mỗi tick. Đếm điểm tưới cây bốn lần vì có bốn HUD là lỗi logic, không phải giá bắt buộc của split screen.

### 3.1 Biến chi phí và câu hỏi điều tra

| Biến | Cần ghi nhận | Câu hỏi điều tra |
| --- | --- | --- |
| Camera hoạt động | Camera nào thật sự render | Camera cũ còn cập nhật sau đổi chế độ không? |
| Vùng nhìn trùng | Cùng khu hay bốn khu | Cảnh nặng hơn hay số lần chuẩn bị tăng? |
| Render scale | Độ phân giải nội bộ từng view | Có đang đổi chất lượng khi tưởng chỉ đổi mã? |
| Hậu kỳ | Theo camera hay sau ghép | Hiệu ứng có bị chạy cả hai tầng? |
| Bóng đổ | Chính sách pipeline | Camera nhìn vùng khác có tăng pass? |
| UI | Canvas/lớp, phần rebuild | Một giá trị đổi có dựng lại mọi HUD? |
| Tài nguyên | Chia sẻ hay copy | Tạo viewport có nhân scene/font ngoài ý muốn? |
| Trình bày | VSync, cap, chờ | Thời gian chờ bị gọi nhầm là script chậm? |

Godot giải thích nút thắt dựng hình có thể ở CPU, driver hoặc GPU và phụ thuộc phần cứng. Tên “bốn camera” không xác định trước một tầng duy nhất. [Godot 4.5: GPU optimization](https://docs.godotengine.org/en/4.5/tutorials/performance/gpu_optimization.html).

Đặt giả thuyết từ marker, timeline và số instance thật của lượt đo, không từ cảm giác tên hệ thống nào có vẻ nặng.

### 3.2 Ước lượng bộ nhớ không phải đo bộ nhớ

Một attachment RGBA8 1600×900 cần số học \(1600\times900\times4=5.760.000\) byte. Nếu giả sử ba bản cùng kích thước, ta có 17.280.000 byte, khoảng 16,48 MiB. Bốn ô bằng nhau có tổng pixel bằng cửa sổ cho cùng tổng **trong mô hình attachment đơn giản đó**.

Nó chưa tính depth/stencil, MSAA, mipmap, padding, định dạng khác, tài nguyên trung gian, lịch giữ hoặc bản sao backend. Không kết luận “bốn viewport không thêm RAM”.

Scale tuyến tính 0,5 làm diện tích nội bộ lý tưởng còn 0,25, không phải 0,5. HUD cuối vẫn có thể dựng full-resolution. Cần ghi độ phân giải thế giới và UI riêng, rồi đo thực.

## 4. Ma trận kiểm thử nhỏ nhưng có chủ đích

Chọn ca làm lộ từng lớp lỗi thay vì chạy mọi tổ hợp ngẫu nhiên.

| Mã | Góc nhìn và tình huống | Mục tiêu |
| --- | --- | --- |
| V1 | Một camera, P1 chăm cây | Baseline; không HUD/camera mồ côi |
| V2 | Hai ô dọc, hai người gần nhau | Owner UI và device không chéo |
| V4-near | Bốn người cùng khu | Chi phí khi nội dung thấy trùng |
| V4-far | Mỗi người một khu | Culling, tải và pass từng view |
| V-switch | Shared ↔ split khi menu mở | Không nhận input theo layout cũ |
| V-loss | Tháo thiết bị P2 khi giữ nút | Không tự xác nhận ở menu sau reconnect |
| V-text | Bốn ô, chữ lớn, tiếng Việt | Reflow/scroll hợp lệ, đủ thông tin |
| V-long | Vào/ra chế độ nhiều lần | Instance, subscription, memory theo đời |

V4-near và V4-far là workload khác nhau. Không trộn chúng thành “bốn người trung bình” rồi mất khả năng truy nguyên.

### 4.1 Metadata cần khóa

Mỗi capture gắn với build, engine/pipeline, API, thiết bị, cấu hình nguồn điện, độ phân giải, renderScale, preset, VSync, frameCap. Ghi số view, snapshot đầu, route có phiên bản, seed và thời điểm cửa sổ bắt đầu.

Ghi cả công cụ/module profiler, instrumentation, quy tắc warmup, số mẫu, thứ tự chạy và đường dẫn trace/ảnh của dự án. Seed giống nhau không đủ nếu thứ tự dùng RNG hoặc lịch tải đổi. Snapshot và script thao tác giúp nhận ra sai khác; biến không khóa được phải được công bố.

Một capture chẩn đoán nhiều marker sâu có thể chậm hơn cấu hình sản phẩm. Chọn cấu hình nghiệm thu riêng rồi chạy lại. Không ghép nửa lượt profiler bật với nửa lượt tắt. Godot lưu ý việc thu profiler có chi phí, nên không tự bật mặc định. [Godot 4.5: The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html).

### 4.2 Ma trận là tài liệu sống có kiểm soát

Nếu thêm một ca mới sau khi phát hiện lỗi, giữ nó làm regression có tên và lý do. Không xóa baseline xấu khỏi lịch sử. Nếu loại một lượt vì hệ thống bị can thiệp ngoài kịch bản, ghi quy tắc loại đã đặt, trace và lý do, rồi chạy lại cả lượt.

Khung hình chậm do tải hợp lệ của trò chơi phải được giữ. Warmup không phải vùng vứt mọi khung khó chịu. Cold start hoặc lần đầu chuyển cảnh có thể là ca riêng, nhưng vẫn là trải nghiệm sản phẩm cần kiểm.

## 5. Hợp đồng giao diện theo góc nhìn

### 5.1 Chuẩn hóa hệ tọa độ

Mã dùng pixel **cửa sổ ứng dụng**, gốc trên-trái, x sang phải, y xuống dưới. Rect `{x,y,w,h}` nhận điểm theo:

\[
x \le p_x < x+w,\quad y \le p_y < y+h.
\]

Cạnh phải/dưới mở giúp một điểm trên đường chia chỉ có một owner. Hai ô `[0,800)` và `[800,1600)` cho `x=800` vào ô phải; `x=1600` ngoài cả hai.

Nếu API trả rect dưới-trái:

\[
y_\text{top}=H_\text{window}-(y_\text{bottom}+h).
\]

Không dùng chỉ `H-y`. Rect `(10,20,80,30)` trong cửa sổ cao 200 thành `(10,150,80,30)`. Nếu nguồn là pixel màn hình vật lý, viewport render target hoặc UI logical unit, chuyển về cùng hệ trước.

Unity công bố `Screen.safeArea` theo pixel, tương đối cửa sổ ứng dụng và gốc dưới-trái. Khi chuyển sang hệ UI khác, xác minh bằng fixture có chiều cao khác 0, không chép biểu thức khi chưa kiểm hợp đồng. [Unity 6.0: Screen.safeArea](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/screen/safearea).

### 5.2 Safe area toàn cửa sổ không lặp nguyên xi trong mỗi ô

Quy trình:

1. Có window/safe rect cùng hệ.
2. Xác định viewport mỗi người.
3. Lấy giao `viewport ∩ safe`.
4. Áp lề nội bộ thiết kế lên phần giao.
5. Đặt HUD trong vùng dùng được của chủ.
6. Nếu thiếu chỗ, chọn biến thể layout hoặc báo không hỗ trợ; không co chữ vô hạn.

Ví dụ dùng lề tổng hợp trái/phải 40 px, trên/dưới 24 px và inset nội bộ 12 px. Đây không phải mô tả notch thiết bị thật.

Bốn ô ở 1600×900 cho P1 usable `(52,36,736,402)`, P4 `(812,462,736,402)`. Mép chia nội bộ không tự là mép vật lý bị overscan. Inset 12 px ở đó là lựa chọn thiết kế, không nhân lại safe area hệ thống.

### 5.3 Hộp chữ không phải chữ nhìn thấy

Test chỉ biết hộp 220×72 có nằm trong vùng không. Nó không đo glyph, dấu tiếng Việt, kerning, wrap hoặc khoảng cách người chơi ngồi.

Dùng chuỗi thực như “Đã ghi 1 điểm: luống cà chua đã được tưới”, font mục tiêu, bản dịch dài và cỡ người chơi chọn. Kiểm ảnh sau bước ghép cuối, nút đóng/số điểm còn hiện và đường thông tin thay thế khi không dùng hình.

Xbox XAG 101 phân biệt kích thước chữ hiển thị với tham số font và nhấn mạnh khả năng cấu hình. Hộp hình học đạt không tạo chứng nhận khả năng tiếp cận. [Xbox XAG 101: Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display).

### 5.4 Sở hữu đầu vào phải độc lập với vị trí

Một click chỉ nhận nếu nguồn đang ghép đúng slot, binding generation khớp, layout revision khớp và điểm nằm trong viewport owner. Menu còn cần context/focus hợp lệ; mã bài này chỉ minh họa bốn điều đầu, không giả triển khai đầy đủ focus.

Với tay cầm/bàn phím, không cần tọa độ pointer nhưng vẫn cần owner và focus. Không tạo con trỏ giả để né thiết kế điều hướng.

Khi layout đổi, tăng revision trước khi nhận tương tác mới. Tem được đóng **lúc enqueue**. Đừng lấy revision hiện tại lúc dequeue rồi hợp thức hóa click sinh từ menu cũ.

## 6. Quy trình thu một lượt đo

### 6.1 Trước capture

Khôi phục snapshot; đếm camera/render target/listener/HUD sống; gắn input theo slot và đưa về trung tính. Xác nhận công cụ thu đúng metric, đơn vị và target.

Làm nóng bằng cùng nội dung cần đo, không đứng ở menu khác. Bắt cửa sổ tại mốc script định trước, không tại lúc FPS tình cờ đẹp. Giữ cold-start/transition thành ca riêng nếu muốn đo chúng; đừng giả warmup chứng minh lần tải đầu không giật.

### 6.2 Trong capture

Giữ route, số người, hành vi camera, thời điểm mở menu và số thông báo. Kịch bản tự động phải tạo workload như hợp đồng, không chỉ thêm ba nhân vật đứng im.

Không xóa spike. Sự kiện OS ngoài hợp đồng có thể làm lượt không hợp lệ theo quy tắc đặt trước; giữ trace/lý do và chạy lại. Nếu spike thuộc trò chơi, nó là dữ liệu.

Dùng trace để nối “P2 mở inventory” với frame/marker. Một giá trị cực đại không có ngữ cảnh vẫn hữu ích, nhưng khó chẩn đoán hơn sự kiện có mốc tái hiện.

### 6.3 Sau capture

Kiểm frame sequence, phase, số mẫu và giá trị hữu hạn. Giữ trace gốc. Tính từng lượt; báo GPU coverage và phần chưa có. Đối chiếu ảnh UI cùng build/scenario, không dùng ảnh build khác.

Lặp theo thứ tự đã định; cân nhắc đổi thứ tự A/B để giảm nhiễu nhiệt/cache. Kết luận đạt cửa sổ đã đo trên cấu hình X, không “mượt mọi máy”.

Ba lượt của ví dụ là policy thực hành, không phải cỡ mẫu đủ cho mọi sản phẩm. Số lượt phụ thuộc độ biến thiên và mức rủi ro; frame trong cùng capture thường không độc lập thống kê.

## 7. Đọc timing không tạo câu chuyện giả

### 7.1 Frame interval, CPU và GPU không phải ba số cộng được

`frameMs` trong bài là interval đã xác định tại điểm thu. Engine có thể đưa CPU frame time, present cadence hoặc marker khác. Tên trường giống nhau không đảm bảo cùng nghĩa.

`cpuBusyMs` thuộc một phạm vi CPU được chọn, không là tổng tất cả thread. `gpuMs` là mẫu GPU nếu có. Hai bộ xử lý có thể chồng lấp và timestamp có thể gắn frame khác; không cộng CPU+GPU rồi gọi đó là frame time. Không trừ hai percentile để suy chính xác thời gian chờ: p95 mỗi phân bố có thể thuộc frame khác nhau.

Unity CPU Usage có category UI, rendering, chờ và overhead Editor/profiler. Đọc timeline/thread/marker trước khi gọi nó là computation. [Unity 6.0: CPU Usage Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/visualizing-data/cpu/cpu).

GPU timing thiếu phải là `null`/unavailable, không 0. Công cụ có phạm vi API/nền tảng hỗ trợ; có thể cần công cụ khác. [Unity 6.0: GPU Usage Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profile-rendering/profiler-gpu).

### 7.2 Percentile cần định nghĩa

Mã dùng nearest rank:

\[
Q_p=x_{(\lceil pn\rceil)}
\]

sau khi sắp tăng, chỉ số toán học từ 1. Không nội suy. Với 100 mẫu, p95 là mẫu thứ 95. Nếu 95 mẫu 15 ms và 5 mẫu 18 ms, p95 vẫn 15, p99=18.

Sai không nằm ở phép tính; sai là chỉ báo p95 và giấu 5 mẫu vượt ngân sách. Báo p50/p95/p99/max, số/tỷ lệ miss, hitch, n, cửa sổ và coverage kênh phụ.

Với 99 mẫu 15 và một spike 80, p99 cũng có thể 15. `max` và hitch vẫn bắt lỗi. Cửa sổ không trở thành đạt vì một percentile quen thuộc đẹp.

### 7.3 Tránh trung bình FPS không có nghĩa

Với các interval, \(1000/\overline{\Delta t}\) mô tả tốc độ theo tổng thời gian tập frame. Trung bình \(1000/\Delta t_i\) là đại lượng khác, có thể làm nhẹ khung chậm. Bài giữ ms để lộ spike.

Không gộp lượt dài/ngắn rồi mất danh tính. Lượt dài có thể át một lượt ngắn lỗi. Bộ mẫu giữ p95/max mỗi lượt, mọi lượt phải qua policy. Đó là quyết định nghiệm thu bảo thủ, không kiểm thống kê chứng minh mọi frame tương lai.

### 7.4 Chênh lệch mô tả chưa là nhân quả

Cùng workload/công cụ/cấu hình giảm nhiễu nhưng chưa loại nhiệt, lịch OS, cache hoặc diff ngoài ý muốn. A p95=19 và B=15 cho phép nói “cửa sổ B thấp hơn 4 ms”, không tự chứng minh nguyên nhân duy nhất.

Muốn quy cho sửa đổi, kiểm diff, trace cơ chế và lượt lặp. Đừng đặt nhãn “proofOfOptimization” cho một phép trừ.

## 8. Ví dụ hoàn chỉnh: kiểm thử bốn luống cây

### 8.1 Dữ kiện

Cửa sổ 1600×900, bốn ô phủ kín, mỗi ô P1…P4. Safe area `(40,24,1520,852)`; inset 12. Policy usable tối thiểu 280×160, hộp HUD 220×72. P2 dùng device 8 generation 3, layout revision 8.

Capture tổng hợp có 10 warmup +100 mẫu đo. Policy 16,7 ms, miss tối đa 5%, không mẫu trên 50 ms. Muốn báo p95 GPU cần đủ 100% coverage trong cấu hình này.

Build A: một view 10 ms, hai view 13 ms, bốn view 19 ms. B bốn view: 95 mẫu 15, năm mẫu 18. Biến thể lỗi B: 99 mẫu 15 và một mẫu cuối 80.

### 8.2 Đầu ra cần đạt trong mô hình

- Hình học/HUD đúng trả `PASS_MODEL`; P2 tại `(800,100)` có local `(0,100)`.
- Đưa HUD P1 sang x=900 bị báo sai owner, không tự chữa.
- Capture A bốn view không đạt; B đúng fixture đạt.
- B một spike không đạt dù p95=15.
- GPU vắng trả `null`, không kết luận GPU nhanh.
- A/B khác renderScale bị từ chối so cùng điều kiện.

### 8.3 Lý do thiết kế

**Khóa metadata trước trừ.** Hạ scale 1→0,75 là biến thể chất lượng có thể hợp lệ, không phải sửa cùng cấu hình. Tách nó thay vì giấu trong delta.

**Tách lỗi capture với không đạt.** Frame thiếu/trùng/NaN làm dữ liệu không hợp lệ. Dữ liệu đủ nhưng chậm trả `FAIL_WINDOW`. Hai tình huống cần hành động khác.

**Không suy quyền từ tọa độ.** Viewport đúng chưa đủ: cần source và đời binding. Con trỏ ở phải không tự giành UI phải.

**Báo thiếu chỗ thay vì giảm font ngầm.** 640×360 chia bốn không đủ policy nên yêu cầu layout khác. Mã không bỏ thông tin bắt buộc để lấy dấu đạt.

**Giữ spike.** Trường hợp p95 đẹp/max xấu buộc người đọc xem nhiều metric.

**Không tự chẩn đoán bottleneck.** CPU/GPU trong fixture là số giả để kiểm schema. `FAIL_WINDOW` không có nghĩa tự động CPU-bound hay GPU-bound.

### 8.4 Ngoại lệ cần kiểm

Kích thước/số ô sai bị từ chối. Packet revision cũ bị bỏ. Binding P2 inactive không route menu P1. GPU thiếu giữ unavailable. Capture cắt dở không được phân tích như đủ. Một lượt có hitch làm toàn bộ lứa mẫu không đạt.

## 9. Ví dụ JavaScript tự chứa

Lưu mã dưới vào file thực hành của bạn và chạy Node.js. Nó chỉ tính trong bộ nhớ, in JSON, không truy cập engine, GPU, thiết bị, mạng hoặc tài nguyên.

Mô hình chỉ hỗ trợ 1/2/4 ô, HUD hình chữ nhật, một binding mỗi slot, tối đa 10.000 mẫu đo. Nó không triển khai focus đầy đủ, render-target allocation, callback trình bày bất đồng bộ hoặc framework benchmark sản phẩm. Các vòng duyệt điểm mẫu cùng bất biến đại số không là test thị giác.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value) { checks++; assert.ok(value); }
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function bad(fn) { checks++; assert.throws(fn); }
function finite(x, name, min = 0) {
  if (typeof x !== "number" || !Number.isFinite(x) || x < min)
    throw Error("invalid " + name);
  return x;
}
function integer(x, name, min = 0, max = 1000000) {
  finite(x, name, min);
  if (!Number.isSafeInteger(x) || x > max) throw Error("invalid " + name);
  return x;
}
function rect(r) {
  if (!r || typeof r !== "object") throw Error("missing rect");
  finite(r.x, "x"); finite(r.y, "y");
  finite(r.w, "w", Number.MIN_VALUE);
  finite(r.h, "h", Number.MIN_VALUE);
  return {x:r.x, y:r.y, w:r.w, h:r.h};
}
function inside(a, b) {
  return a.x >= b.x && a.y >= b.y &&
    a.x+a.w <= b.x+b.w && a.y+a.h <= b.y+b.h;
}
function intersect(a, b) {
  const x = Math.max(a.x,b.x), y = Math.max(a.y,b.y);
  const w = Math.min(a.x+a.w,b.x+b.w)-x;
  const h = Math.min(a.y+a.h,b.y+b.h)-y;
  return w > 0 && h > 0 ? {x,y,w,h} : null;
}
function contains(r, p) {
  return p.x >= r.x && p.y >= r.y &&
    p.x < r.x+r.w && p.y < r.y+r.h;
}
function fromBottomLeft(r, windowHeight) {
  r = rect(r); finite(windowHeight,"windowHeight",1);
  if (r.y+r.h > windowHeight) throw Error("outside height");
  return {x:r.x, y:windowHeight-(r.y+r.h), w:r.w, h:r.h};
}
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
function makeLayout(width, height, count, revision = 1) {
  integer(width,"width",160,8192); integer(height,"height",120,8192);
  integer(revision,"revision",1);
  if (![1,2,4].includes(count)) throw Error("unsupported count");
  const window = {x:0,y:0,w:width,h:height};
  const safe = {x:40,y:24,w:width-80,h:height-48};
  const cols = count === 1 ? 1 : 2, rows = count === 4 ? 2 : 1;
  const panes = Array.from({length:count},(_,i) => {
    const left = Math.floor((i%cols)*width/cols);
    const right = Math.floor((i%cols+1)*width/cols);
    const top = Math.floor(Math.floor(i/cols)*height/rows);
    const bottom = Math.floor((Math.floor(i/cols)+1)*height/rows);
    const viewport = {x:left,y:top,w:right-left,h:bottom-top};
    const clipped = intersect(viewport,safe);
    const usable = clipped && clipped.w > 24 && clipped.h > 24 ?
      {x:clipped.x+12,y:clipped.y+12,w:clipped.w-24,h:clipped.h-24} : null;
    return {slot:"P"+(i+1),viewport,usable};
  });
  return freeze({revision,window,safe,panes});
}
function auditLayout(layout, hud) {
  const issues = [], seen = new Set();
  const w = rect(layout.window), s = rect(layout.safe);
  integer(layout.revision,"revision",1);
  if (!inside(s,w)) issues.push("SAFE_OUTSIDE_WINDOW");
  if (!Array.isArray(layout.panes) || !layout.panes.length ||
      layout.panes.length > 4) throw Error("invalid panes");
  let area = 0;
  for (const p of layout.panes) {
    rect(p.viewport);
    if (seen.has(p.slot)) issues.push("DUPLICATE_SLOT");
    seen.add(p.slot);
    if (!inside(p.viewport,w)) issues.push("VIEWPORT_OUTSIDE");
    area += p.viewport.w*p.viewport.h;
    const clip = intersect(p.viewport,s);
    if (!p.usable || !clip || !inside(rect(p.usable),clip) ||
        p.usable.w < 280 || p.usable.h < 160)
      issues.push("ALTERNATE_LAYOUT_REQUIRED:"+p.slot);
  }
  for (let i=0;i<layout.panes.length;i++)
    for (let j=i+1;j<layout.panes.length;j++)
      if (intersect(layout.panes[i].viewport,layout.panes[j].viewport))
        issues.push("OVERLAPPING_VIEWPORTS");
  if (area !== w.w*w.h) issues.push("INCOMPLETE_COVERAGE");
  if (!Array.isArray(hud) || hud.length > 100) throw Error("invalid HUD");
  for (const item of hud) {
    const pane = layout.panes.find(p => p.slot === item.slot);
    const r = rect(item.bounds);
    if (!pane || !pane.usable || !inside(r,pane.usable))
      issues.push("HUD_OUTSIDE_OWNER:"+item.id);
  }
  return {status:issues.length ? "FAIL_MODEL" : "PASS_MODEL",issues};
}
function sampleHud(layout) {
  return layout.panes.filter(p => p.usable).map(p=>({
    id:"meter-"+p.slot,slot:p.slot,
    bounds:{x:p.usable.x,y:p.usable.y,w:220,h:72}
  }));
}
function route(layout, bindings, packet) {
  if (!Array.isArray(bindings) || bindings.length > 4) throw Error("bindings");
  const devices = new Set(), slots = new Set();
  for (const b of bindings) {
    integer(b.generation,"binding generation",1);
    if (devices.has(b.device) || slots.has(b.slot)) throw Error("ambiguous binding");
    devices.add(b.device); slots.add(b.slot);
  }
  integer(packet.bindingGeneration,"packet generation",1);
  integer(packet.layoutRevision,"packet layout",1);
  const b = bindings.find(x=>x.device===packet.device);
  if (!b || !b.active || b.generation!==packet.bindingGeneration ||
      packet.layoutRevision!==layout.revision) return null;
  const pane = layout.panes.find(p=>p.slot===b.slot);
  if (!pane) return null;
  finite(packet.point.x,"point.x"); finite(packet.point.y,"point.y");
  if (!contains(pane.viewport,packet.point)) return null;
  return {slot:b.slot,localX:packet.point.x-pane.viewport.x,
    localY:packet.point.y-pane.viewport.y};
}
const conditionKeys = [
  "engine","device","api","width","height","renderScale","quality",
  "vsync","frameCap","scenario","seed","routeVersion","views","profiler"
];
function metadata(m) {
  if (!m || typeof m !== "object") throw Error("metadata");
  for (const key of conditionKeys) if (!(key in m)) throw Error("missing "+key);
  for (const key of ["build","engine","device","api","quality","scenario",
      "routeVersion","profiler"])
    if (typeof m[key]!=="string" || !m[key].length || m[key].length>120)
      throw Error("bad "+key);
  integer(m.width,"width",1,8192); integer(m.height,"height",1,8192);
  finite(m.renderScale,"renderScale",0.1);
  if (m.renderScale>2 || ![1,2,4].includes(m.views)) throw Error("quality/views");
  if (typeof m.vsync!=="boolean") throw Error("vsync");
  integer(m.frameCap,"frameCap",0,1000); integer(m.seed,"seed",0,0xffffffff);
}
function quantile(values, p) {
  if (!values.length || !Number.isFinite(p) || p<=0 || p>1)
    throw Error("quantile domain");
  const sorted = [...values].sort((a,b)=>a-b);
  return sorted[Math.ceil(p*sorted.length)-1]; // nearest rank, not interpolation
}
function analyze(capture, policy) {
  metadata(capture.meta);
  const warm = integer(capture.warmupFrames,"warmupFrames",0,10000);
  const n = integer(capture.measureFrames,"measureFrames",1,10000);
  if (!Array.isArray(capture.rows) || capture.rows.length!==warm+n)
    throw Error("incomplete capture");
  finite(policy.budgetMs,"budgetMs",Number.MIN_VALUE);
  finite(policy.longFrameMs,"longFrameMs",policy.budgetMs);
  finite(policy.maxMissRatio,"maxMissRatio");
  finite(policy.minGpuCoverage,"minGpuCoverage");
  if (policy.maxMissRatio>1 || policy.minGpuCoverage>1) throw Error("ratios");
  const measured = [];
  capture.rows.forEach((r,i)=>{
    if (!r || r.frame!==i || r.phase!==(i<warm?"warmup":"measure"))
      throw Error("frame gap/duplicate/phase");
    finite(r.frameMs,"frameMs",Number.MIN_VALUE);
    finite(r.cpuBusyMs,"cpuBusyMs");
    if (r.gpuMs!==null) finite(r.gpuMs,"gpuMs");
    finite(r.memoryMiB,"memoryMiB");
    if (i>=warm) measured.push(r);
  });
  const times=measured.map(r=>r.frameMs), gpu=measured
    .filter(r=>r.gpuMs!==null).map(r=>r.gpuMs);
  const missed=times.filter(x=>x>policy.budgetMs).length;
  const hitches=times.filter(x=>x>policy.longFrameMs).length;
  const gpuCoverage=gpu.length/n;
  const gpuReady=gpuCoverage>=policy.minGpuCoverage && gpu.length>0;
  const result = {
    n,p50:quantile(times,0.5),p95:quantile(times,0.95),
    p99:quantile(times,0.99),max:Math.max(...times),
    missed,missRatio:missed/n,hitches,
    cpuBusyP95:quantile(measured.map(r=>r.cpuBusyMs),0.95),
    gpuCoverage,gpuP95:gpuReady?quantile(gpu,0.95):null,
    gpuStatus:gpuReady?"AVAILABLE_SUBSET":"UNAVAILABLE",
    memoryStart:measured[0].memoryMiB,
    memoryEnd:measured.at(-1).memoryMiB,
    memoryPeak:Math.max(...measured.map(r=>r.memoryMiB))
  };
  result.status = result.p95<=policy.budgetMs &&
    result.missRatio<=policy.maxMissRatio && !hitches ? "PASS_WINDOW":"FAIL_WINDOW";
  return freeze(result);
}
function compare(a,b,policy) {
  metadata(a.meta); metadata(b.meta);
  const mismatch=conditionKeys.filter(k=>a.meta[k]!==b.meta[k]);
  if (a.warmupFrames!==b.warmupFrames || a.measureFrames!==b.measureFrames)
    mismatch.push("captureWindow");
  if (mismatch.length) throw Error("unmatched: "+mismatch.join(","));
  const ar=analyze(a,policy),br=analyze(b,policy);
  return {baseline:ar.status,candidate:br.status,deltaP95Ms:br.p95-ar.p95,
    interpretation:"DESCRIPTIVE_MATCHED_WINDOW_NOT_CAUSAL_PROOF"};
}
function repeated(captures, policy) {
  if (!Array.isArray(captures) || captures.length!==3) throw Error("need 3 runs");
  const first=captures[0];
  captures.forEach(c=>{
    if (c.meta.build!==first.meta.build) throw Error("different build in repeat");
    compare(first,c,policy);
  });
  const reports=captures.map(c=>analyze(c,policy));
  return {status:reports.every(r=>r.status==="PASS_WINDOW")?"PASS_REPEATS":"FAIL_REPEATS",
    perRunP95:reports.map(r=>r.p95),worstMaxMs:Math.max(...reports.map(r=>r.max))};
}
const policy=freeze({budgetMs:16.7,longFrameMs:50,maxMissRatio:0.05,minGpuCoverage:1});
const baseMeta={
  build:"garden-A",engine:"toy-contract-v1",device:"synthetic-device",
  api:"none",width:1600,height:900,renderScale:1,quality:"garden-high",
  vsync:true,frameCap:60,scenario:"separate-garden",seed:17,
  routeVersion:"path-v1",views:4,profiler:"synthetic"
};
function fixture(views,base,{build="garden-A",tail=base,spike=null,gpu=true}={}) {
  const rows=Array.from({length:110},(_,frame)=>{
    const j=frame-10,measuring=frame>=10;
    let dt=measuring && j>=95?tail:base;
    if (measuring && j===99 && spike!==null) dt=spike;
    return {frame,phase:measuring?"measure":"warmup",
      frameMs:measuring?dt:100,cpuBusyMs:base/2,
      gpuMs:gpu?base*0.7:null,memoryMiB:128};
  });
  return {meta:{...baseMeta,views,build},warmupFrames:10,measureFrames:100,rows};
}
const layout=makeLayout(1600,900,4,8);
eq(auditLayout(layout,sampleHud(layout)).status,"PASS_MODEL");
eq(layout.panes[0].usable,{x:52,y:36,w:736,h:402});
eq(layout.panes[3].usable,{x:812,y:462,w:736,h:402});
eq(fromBottomLeft({x:40,y:24,w:1520,h:852},900),
  {x:40,y:24,w:1520,h:852});
eq(fromBottomLeft({x:10,y:20,w:80,h:30},200),{x:10,y:150,w:80,h:30});
bad(()=>fromBottomLeft({x:0,y:190,w:10,h:20},200));
const wrong=sampleHud(layout);wrong[0].bounds.x=900;
ok(auditLayout(layout,wrong).issues.includes("HUD_OUTSIDE_OWNER:meter-P1"));
eq(auditLayout(makeLayout(640,360,4),[]).issues.length,4);
const bindings=[{slot:"P1",device:7,generation:1,active:true},
  {slot:"P2",device:8,generation:3,active:true}];
const packet={device:8,bindingGeneration:3,layoutRevision:8,point:{x:800,y:100}};
eq(route(layout,bindings,packet),{slot:"P2",localX:0,localY:100});
eq(route(layout,bindings,{...packet,point:{x:799,y:100}}),null);
eq(route(layout,bindings,{...packet,layoutRevision:7}),null);
eq(route(layout,bindings,{...packet,bindingGeneration:2}),null);
eq(route(layout,bindings,{...packet,point:{x:1600,y:100}}),null);
bad(()=>route(layout,[...bindings,{...bindings[0],slot:"P3"}],packet));
for (const width of [800,1280,1601,1920]) {
  for (const height of [600,720,901]) for (const n of [1,2,4]) {
    const l=makeLayout(width,height,n);
    eq(auditLayout(l,sampleHud(l)).status,"PASS_MODEL");
    eq(l.panes.reduce((s,p)=>s+p.viewport.w*p.viewport.h,0),width*height);
    for (let y=0;y<height;y+=67) for (let x=0;x<width;x+=71)
      eq(l.panes.filter(p=>contains(p.viewport,{x,y})).length,1);
  }
}
const one=fixture(1,10),two=fixture(2,13),four=fixture(4,19);
const opt=fixture(4,15,{build:"garden-B",tail:18});
const hitch=fixture(4,15,{build:"garden-B",spike:80});
const noGpu=fixture(4,15,{gpu:false});
eq(analyze(one,policy).status,"PASS_WINDOW");
eq(analyze(two,policy).status,"PASS_WINDOW");
eq(analyze(four,policy).status,"FAIL_WINDOW");
eq(analyze(opt,policy).p95,15);
eq(analyze(opt,policy).p99,18);
eq(analyze(opt,policy).missed,5);
eq(analyze(opt,policy).status,"PASS_WINDOW");
eq(analyze(hitch,policy).p95,15);
eq(analyze(hitch,policy).hitches,1);
eq(analyze(hitch,policy).status,"FAIL_WINDOW");
eq(analyze(noGpu,policy).gpuP95,null);
eq(analyze(noGpu,policy).gpuStatus,"UNAVAILABLE");
eq(compare(four,opt,policy).deltaP95Ms,-4);
bad(()=>compare(two,opt,policy));
const badQuality=structuredClone(opt);badQuality.meta.renderScale=0.75;
bad(()=>compare(four,badQuality,policy));
const gap=structuredClone(opt);gap.rows.splice(25,1);bad(()=>analyze(gap,policy));
const duplicate=structuredClone(opt);duplicate.rows[25].frame=24;
bad(()=>analyze(duplicate,policy));
const invalid=structuredClone(opt);invalid.rows[12].frameMs=NaN;
bad(()=>analyze(invalid,policy));
const unknownGpu=structuredClone(opt);delete unknownGpu.rows[12].gpuMs;
bad(()=>analyze(unknownGpu,policy));
eq(repeated([opt,fixture(4,15.1,{build:"garden-B",tail:18}),
  fixture(4,15.2,{build:"garden-B",tail:18})],policy).status,"PASS_REPEATS");
eq(repeated([opt,opt,hitch],policy).status,"FAIL_REPEATS");
eq(quantile([10,10,10,100],0.95),100);
eq(quantile([10,10,10,100],0.5),10);
bad(()=>quantile([],0.95));
bad(()=>makeLayout(1600,900,3));
bad(()=>makeLayout(NaN,900,2));
console.log(JSON.stringify({
  layout:auditLayout(layout,sampleHud(layout)),
  scaling:[one,two,four].map(c=>({views:c.meta.views,p95:analyze(c,policy).p95,
    result:analyze(c,policy).status})),
  optimized:analyze(opt,policy),hitch:analyze(hitch,policy),
  comparison:compare(four,opt,policy),
  repeats:repeated([opt,fixture(4,15.1,{build:"garden-B",tail:18}),
    fixture(4,15.2,{build:"garden-B",tail:18})],policy),
  checks
},null,2));
```


### 9.1 Đọc kết quả của chương trình

Các dòng chính cần đối chiếu:

| Mục | Kết quả của fixture |
| --- | --- |
| Hình học bốn ô | `PASS_MODEL`, không issue |
| Một/hai/bốn view build A | p95 lần lượt 10/13/19 ms |
| Bốn view build B | p50=15, p95=15, p99=18, max=18 ms |
| Miss của build B | 5/100=5%, vẫn đúng ngưỡng minh họa |
| Biến thể có spike | p95=15, p99=15, max=80, một hitch, `FAIL_WINDOW` |
| Chênh p95 A→B cùng bốn view | −4 ms, chỉ là so sánh mô tả |
| Ba lượt B hợp lệ | p95 15/15,1/15,2 ms, `PASS_REPEATS` |
| Bộ assertion trong ví dụ | 8.476 kiểm tra |

Con số assertion gồm nhiều điểm hình học trên một tập kích thước hữu hạn. Nó không có nghĩa đã kiểm 8.476 cấu hình phần cứng, người chơi hay cảnh render. Những kiểm tra này chỉ chạy JavaScript trong bộ nhớ.

`AVAILABLE_SUBSET` chỉ nói có tập GPU sample đáp ứng coverage policy. Tên này không khẳng định toàn bộ pipeline GPU đã được đo. Với `minGpuCoverage=1`, mọi mẫu đo phải có GPU timing; nếu bạn đặt thấp hơn, percentile đó chỉ mô tả tập quan sát được và phải công bố tỷ lệ. Mẫu mất có thể tập trung đúng lúc tải cao, nên coverage cao chưa bảo đảm không thiên lệch.

### 9.2 Những điều mã cố tình không tự quyết định

- **Hình chữ nhật:** `auditLayout` giả định các ô cần phủ kín một cửa sổ hình chữ nhật. Nếu sản phẩm có letterbox, đường phân cách có độ dày hoặc overlay dành riêng, sửa vùng đích và quy tắc phủ trước; đừng bỏ assertion diện tích chỉ để hết lỗi.
- **Kích thước tối thiểu:** 280×160 là policy trong bài, không phải chuẩn chữ đọc được. Phải kiểm font, nội dung và khoảng cách quan sát thật.
- **Input:** `route` không quản lý context stack, focus, trạng thái nút đang giữ hoặc quyền sửa thiết lập chung. Các điều kiện đó thuộc lớp tích hợp; không được coi một route hợp lệ là lệnh đã được gameplay chấp nhận.
- **Dữ liệu đầu vào:** đây là bộ kiểm cho fixture và adapter nội bộ tin cậy, không phải API nhận JSON bất kỳ từ Internet. Ví dụ `quantile` được gọi sau khi các timing đã qua kiểm số hữu hạn trong `analyze`; nếu dùng độc lập, bổ sung hợp đồng dữ liệu tương ứng.
- **Đóng băng:** `Object.freeze` ngăn sửa vô tình các plain object đã đóng băng trong ví dụ, không tạo ranh giới bảo mật hoặc cơ chế cô lập thread.
- **Warmup:** các frame warmup vẫn phải đúng schema. Chúng bị tách khỏi thống kê theo số lượng đặt trước, không theo việc timing đẹp hay xấu.
- **Hiệu năng:** `cpuBusyP95` và `gpuP95` không phải bằng chứng xác định bottleneck. Cần trace có nghĩa metric, marker và căn chỉnh frame đúng.
- **Bộ nhớ:** ba số đầu/cuối/đỉnh chỉ là mô tả mẫu. Không có phép “nếu tăng thì leak” trong chương trình.

Điểm chấp nhận là giao của nhiều hợp đồng. Tắt cập nhật HUD P2 có thể làm timing đẹp, nhưng nếu P2 không còn thấy điểm tưới cây thì bản sửa không đạt chức năng. Một tối ưu phải giữ workload và thông tin đã cam kết, hoặc phải được ghi thành biến thể thiết kế mới.

## 10. Đưa hợp đồng vào engine mà không trộn các tầng

### 10.1 Adapter nhỏ, mô hình kiểm độc lập

Tạo adapter nối dữ liệu engine với schema bài học. Không đưa mọi logic engine vào bộ tính percentile.

1. Sau khi layout được engine áp dụng, chụp một snapshot bất biến gồm window, safe rect, viewport, slot và revision.
2. Đổi đơn vị/gốc tọa độ tại một điểm có test fixture. Không đổi hai lần giữa input và UI.
3. Ghi slot, device/binding generation và layout revision khi sự kiện đi vào hàng đợi.
4. Chỉ thu metric đã biết nghĩa và phạm vi; ghi `null` cho kênh GPU không có. Timestamp GPU bất đồng bộ phải được gắn đúng frame hoặc báo giới hạn ghép mẫu.
5. Gắn ID capture vào ảnh, trace và sự kiện để đối chiếu.
6. Giữ raw capture; phân tích bằng hàm độc lập, không sửa trace gốc để hợp báo cáo.

Snapshot bố cục phải tương ứng với khung UI mà người chơi đã thấy. Khi resize hoặc đổi kiểu chia, có thể cần khóa tương tác một khoảng chuyển tiếp rõ ràng hoặc chờ xác nhận layout/render commit. Chỉ tăng số revision ở model nhưng để UI cũ nhận click thêm một frame vẫn là race.

Godot tổ chức render qua viewport, hỗ trợ `SubViewport` và camera của từng viewport. Khi nhiều góc nhìn cùng một thế giới, kiểm tra camera, world và target thực sự được dùng; đừng vô tình tạo nhiều bản gameplay chỉ để có nhiều hình. Cách chuyển input còn phụ thuộc việc dùng container và cấu trúc scene. [Godot 4.5: Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html).

Trong Unity Input System, `PlayerInput` cung cấp bản action theo người và lọc thiết bị ghép. Giao diện nhiều người cần cấu hình module đầu vào UI và event system phù hợp, thay vì mặc định mọi callback toàn cục thuộc người đang có menu. Kiểm tài liệu đúng package; ví dụ bài học không thay thế thiết lập đó. [Input System 1.14: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html).

### 10.2 Kịch bản ownership theo đời giao diện

Một kịch bản thủ công đủ cụ thể để người khác lặp lại:

1. P1/P2 cùng vào nhà kính, xác nhận nhãn và thiết bị mỗi người.
2. P2 mở menu cá nhân; P1 tiếp tục chăm cây. Điểm P1 vẫn cập nhật đúng ô.
3. P2 tăng cỡ chữ của mình. Nếu thiết kế cho cỡ chữ riêng, P1 không đổi; nếu là thiết lập toàn phiên, UI phải nói rõ và áp chính sách đồng thuận đã chọn.
4. P1 mở menu cùng lúc. Điều hướng mỗi người không lấy focus của người kia.
5. Trong khi P2 đang trỏ một nút, đổi từ hai ô sang bốn ô. Sự kiện cũ không kích nút mới dưới cùng tọa độ.
6. Ngắt thiết bị P2 khi đang giữ nút xác nhận. Khi ghép lại, yêu cầu trạng thái trung tính/lần nhấn mới theo hợp đồng, không tự xác nhận màn sau.
7. Đóng/mở menu nhiều lần; đếm event subscription, camera/HUD đang hoạt động và cập nhật.
8. Trở về shared view; phần UI cá nhân được tháo hoặc chuyển chủ đúng, không chỉ ẩn hình nhưng còn nhận input.

Không áp chính sách “người bấm đầu tiên làm chủ tất cả” nếu sản phẩm chưa chọn như vậy. Menu pause/toàn phiên cần quy tắc riêng: ai được mở, ai được đóng, cảnh còn chạy không, một hay mọi người xác nhận. Đó là yêu cầu thiết kế phải kiểm được, không để tình cờ theo thứ tự callback.

### 10.3 Kiểm giao diện ở đầu ra cuối cùng

Ảnh cần chụp sau composite ở độ phân giải đích, không chỉ ảnh từng render target. Kiểm:

- Dấu tiếng Việt, chuỗi dài, số lớn, wrap, cắt và cuộn.
- Cỡ chữ người chơi chọn; menu vẫn có nút xác nhận/hủy tiếp cận được.
- Nhãn chủ sở hữu có chữ/hình phù hợp, không chỉ phân biệt bằng màu.
- Focus có dấu hiệu nhìn thấy; hit target và hình vẽ cùng vị trí sau scale/resize.
- Overlay chung không che toàn bộ tác vụ của một ô; subtitle/thông báo có phạm vi rõ.
- Cảnh sáng/tối hoặc có nhiều lá cây phía sau chữ; nền đỡ chữ không che mục tiêu quan trọng.
- UI full-resolution khi thế giới giảm render scale; không suy từ ảnh render target nội bộ rằng chữ cuối đã rõ.

Tác vụ có yếu tố âm thanh cũng cần ranh giới: bốn HUD không tự phát bốn lần cùng âm thanh “đội đã hoàn thành”. Nếu có đọc UI, các menu cá nhân không nên cùng lúc tranh một kênh không có điều phối. Đây là ca cần kiểm trong sản phẩm, không phải hành vi mà mã ví dụ đã thực hiện.

### 10.4 Khoanh vùng hiệu năng bằng biến thể có tên

Khi bốn view chậm, tạo các biến thể chẩn đoán nhỏ và lưu chúng riêng:

| Biến thể | Giữ nguyên | Thay đổi có chủ đích | Cách đọc thận trọng |
| --- | --- | --- | --- |
| Giảm độ phân giải thế giới | Route, UI, số view | Render scale | Cải thiện có thể hỗ trợ giả thuyết liên quan pixel; chưa đủ quy nguyên nhân |
| Bỏ một hiệu ứng thử nghiệm | Camera, nội dung, scale | Một pass đã xác định | Đối chiếu marker/pass và chất lượng mất đi |
| HUD ít rebuild | Dữ liệu hiển thị/tần suất cần thiết | Cách cập nhật UI | Phải chứng minh P2…P4 vẫn cập nhật đúng |
| Giới hạn camera mồ côi | Scene, đường đi, người chơi | Dọn đúng vòng đời | Đếm camera/target trước và sau chuyển chế độ |
| Đo bản dựng đích | Nội dung/cấu hình | Môi trường Editor→target | Không coi chênh lệch là tối ưu thuật toán |

Đừng tắt cả bóng, UI, hậu kỳ và một nửa scene rồi tuyên bố đã tìm được bottleneck. Mỗi biến thể có lý do và giới hạn. Sau khi sửa, trở lại workload đầy đủ và lặp bài nghiệm thu cùng hợp đồng.

Sơ đồ ra quyết định:

```mermaid
flowchart TD
    A["Chốt build, thiết bị, policy và kịch bản"] --> B["Kiểm owner, safe area và ảnh UI"]
    B --> C{"Hợp đồng UI đạt?"}
    C -->|Không| D["Sửa chức năng hoặc đổi layout có chủ đích"]
    D --> B
    C -->|Có| E["Warmup định trước rồi thu raw capture"]
    E --> F{"Schema, cửa sổ và metadata hợp lệ?"}
    F -->|Không| G["Giữ lý do lỗi capture và thu lại"]
    G --> E
    F -->|Có| H["Tính mỗi lượt: percentile, miss, max, coverage"]
    H --> I{"Policy của các lượt đều đạt?"}
    I -->|Không| J["Đọc trace và thử một giả thuyết"]
    J --> B
    I -->|Có| K["Kiểm UI và tác vụ trên cấu hình đích"]
    K --> L["Báo kết luận giới hạn theo bằng chứng"]
```

Sơ đồ mô tả công việc cần làm; việc nó xuất hiện trong bài không chứng minh đã render sơ đồ hoặc đã chạy thử engine.

## 11. Báo cáo để người khác kiểm lại được

### 11.1 Ba tầng bằng chứng

| Tầng | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Assertion mô hình | Các fixture thỏa quy tắc hình học, route, schema và phép tính | Chữ đã đọc được trên TV, đầu vào thiết bị thật đúng |
| Capture bản dựng đích | Metric trong cửa sổ/cấu hình được nêu | Mọi cảnh/mọi thiết bị đều mượt |
| Thử tác vụ với người chơi | Những vấn đề/khả năng hoàn thành quan sát được trong buổi thử | Chứng nhận phổ quát từ mẫu nhỏ |

Không viết “đã test” nếu chỉ mới chuẩn bị kịch bản. Ghi rõ đã chạy tầng nào, trên thiết bị nào, phần nào chưa đo. Trong bài này, chỉ có tầng assertion JavaScript và dữ liệu tổng hợp; không có capture bản dựng đích hoặc thử người.

### 11.2 Mẫu kết luận đúng phạm vi

Kết luận không tốt:

> Bốn camera gây quá tải GPU. Bản sửa đã chạy mượt hoàn toàn.

Kết luận có thể kiểm lại **cho fixture của bài**:

> Với 100 mẫu tổng hợp sau 10 mẫu warmup, workload bốn view có p95 từ 19 xuống 15 ms giữa A và B. B có 5% mẫu trên 16,7 ms, max 18 ms, không mẫu trên 50 ms và đạt policy minh họa. Ba lượt B riêng cũng đạt. Đây không phải timing từ GPU thật, không xác định bottleneck và chưa xác nhận giao diện đọc được.

Khi có đo thật, thay phần dữ kiện bằng ID bản dựng, cấu hình, ID capture và trace thực. Không dùng số tổng hợp làm ô trống “tạm” trong báo cáo sản phẩm vì dễ bị hiểu là kết quả.

### 11.3 Biên bản lỗi UI và hồi quy

Một lỗi cần có:

- Build, scenario, số người, resolution/scale và tùy chọn chữ.
- Slot/thiết bị bị ảnh hưởng; binding generation/layout revision nếu liên quan.
- Bước thao tác theo thứ tự, điều kiện đầu và mốc sự kiện.
- Kết quả mong đợi so với quan sát, ảnh hoặc trace liên quan.
- Tần suất tái hiện trên số lượt đã thử, không ghi “luôn luôn” từ một lần.
- Tác động: mất thông tin, sai người thao tác hay chỉ trình bày; workaround nếu đã kiểm.

Ví dụ giả định: sau V-switch, P2 nhìn thấy menu mới nhưng click cũ xác nhận nút mua chậu cây. Hướng điều tra là kiểm revision tại enqueue và thời điểm commit UI. Bài không khẳng định lỗi này tồn tại trong engine nào. Sau sửa, thêm ca cũ + ca đúng generation/revision, và đo lại chuyển layout để việc khóa tương tác không kéo dài ngoài hợp đồng.

## Lỗi thường gặp và cách sửa

| Bẫy | Vì sao sai | Hành động đúng |
| --- | --- | --- |
| Chỉ kiểm một view | Không bao phủ per-view UI/culling | Giữ V1, V2, V4-near, V4-far riêng |
| Lấy tọa độ làm quyền sở hữu | Pointer không chứng minh thiết bị ghép | Kiểm slot, generation, revision và context |
| Gắn revision lúc dequeue | Sự kiện cũ được hợp thức hóa | Đóng tem lúc enqueue; từ chối tem cũ |
| Dùng `H-y` cho rect | Bỏ chiều cao, dịch vùng sai | Dùng `H-(y+h)`, kiểm fixture không đối xứng |
| Trừ notch bốn lần như nhau | Mép nội bộ không là mép vật lý | Giao safe area toàn cửa sổ với từng viewport |
| Tính cả cạnh phải/dưới | Điểm biên có hai owner | Dùng khoảng nửa mở nhất quán |
| Hộp HUD trong ô là đủ | Glyph/focus vẫn có thể cắt | Kiểm output cuối và tác vụ người dùng |
| Hạ scale rồi so như cùng chất lượng | Thay biến ẩn | Ghi biến thể mới, giữ UI/khả năng đọc |
| Cộng p95 CPU và p95 GPU | Chồng lấp, khác frame/phạm vi | Đọc timeline; báo riêng |
| GPU không có ghi 0 | Biến thiếu bằng “không tốn chi phí” | `null`, coverage và giới hạn công cụ |
| Chỉ nhìn p95 | Spike hiếm biến mất | Thêm p99/max/hitch và sự kiện |
| Xóa frame đầu bất kỳ | Có thể xóa trải nghiệm tải thật | Warmup đặt trước; cold/transition thành ca |
| Gộp tất cả run | Run xấu bị trung bình hóa | Báo từng run và policy rõ |
| Editor nhanh/chậm là máy đích | Công cụ và target khác nhau | Đo bản dựng trên cấu hình cần hỗ trợ |
| Memory cuối tăng là leak | Cache/pool/GC chưa phân biệt | Lặp chu kỳ, kiểm live instances và giữ tham chiếu |
| FPS đẹp suy ra input trễ thấp | Cadence không đo toàn đường input→display | Thiết kế phép đo riêng, ghi giới hạn |
| Bốn nhãn chỉ khác màu | Có người không phân biệt được | Thêm ký hiệu/chữ chủ sở hữu và kiểm độ rõ |
| Tắt HUD của ba người để tối ưu | Workload không còn đúng | Giữ chức năng và đo lại đầy đủ |

## Bài thực hành

Các bài dưới độc lập, dùng cùng policy trừ khi ghi khác: budget 16,7 ms, tối đa 5% mẫu vượt budget, không mẫu trên 50 ms, GPU coverage yêu cầu 100%; percentile nearest rank. Không cộng dữ liệu giữa bài. Thử giải trước khi mở đáp án.

### Bài 1 — Biên và vùng dùng được

Cửa sổ 1600×900 chia **hai ô dọc**, safe `(40,24,1520,852)`, inset nội bộ 12. P2 ghép device 8 generation 3, layout revision 8.

1. Tính usable của P2.
2. Packet P2 tại `(800,100)` đi đâu, local là gì? `(1600,100)` thì sao?
3. Đổi rect gốc dưới-trái `(10,20,80,30)` trong cửa sổ cao 200 sang gốc trên-trái.
4. Hình học đạt có xác nhận đoạn chữ tiếng Việt đã đọc được không?

### Bài 2 — Cửa sổ ngắn có hai đuôi chậm

Có 20 mẫu đo: 18 mẫu 15 ms, một mẫu 18 ms và một mẫu 80 ms. Không tính warmup.

Tính p50, p95, p99, max, số/tỷ lệ miss, hitch và thời gian trung bình. Cửa sổ có đạt không? Vì sao không được chỉ xem một percentile?

### Bài 3 — Cadence đạt nhưng GPU thiếu

Có 100 mẫu: 95 mẫu 15 ms và 5 mẫu 18 ms. Có 99 GPU sample 10,5 ms và một `null`.

1. Tính p95, p99, miss và trạng thái cadence.
2. Với `minGpuCoverage=1`, GPU p95 được báo thế nào?
3. Thay một mẫu 18 bằng đúng 16,7 ms. Số miss mới là bao nhiêu?

### Bài 4 — Một so sánh không còn cùng chất lượng

A/B cùng metadata và cửa sổ, trừ A renderScale=1, B=0,75. A p95=19, B p95=15.

`compare` có chấp nhận không? Viết một câu báo cáo đúng và nêu hai điều cần giữ rõ nếu dự án muốn chấp nhận B như một preset chất lượng mới.

### Bài 5 — Sự kiện sống qua thay bố cục và ghép thiết bị

Layout bốn ô revision 9. P2 dùng device 8, binding generation 4, active. Bốn packet đều có điểm `(800,100)`:

| Packet | Binding generation | Layout revision |
| --- | --- | --- |
| A | 3 | 8 |
| B | 3 | 9 |
| C | 4 | 8 |
| D | 4 | 9 |

Packet nào route được? Nếu binding inactive, kết quả của D ra sao? Vì sao không sửa metadata của A thành hiện tại để thử lại?

### Bài 6 — Không để hai lượt tốt che một lượt lỗi

Ba lượt cùng build/cấu hình có 100 mẫu mỗi lượt:

- Lượt 1: 95×15 ms +5×18 ms.
- Lượt 2: 95×15,1 ms +5×18 ms.
- Lượt 3: 99×15,2 ms +1×80 ms.

Tính p95 mỗi lượt, max toàn bộ, p99 lượt 3 và `repeated` status. Nếu memory đầu/cuối một lượt là 128/130 MiB, đã đủ kết luận leak chưa? Đề xuất cách kiểm vòng đời.

<details>
<summary>Đáp án và cách lập luận cho sáu bài</summary>

**Bài 1.** P2 viewport `(800,0,800,900)`. Giao safe là `(800,24,760,852)`. Inset 12 cho usable **`(812,36,736,828)`**. Điểm `(800,100)` thuộc P2 theo cạnh nửa mở, local `(0,100)`, nếu binding/revision/context hợp lệ. Điểm `x=1600` ngoài cửa sổ, bị bỏ. Chuyển rect cho `y=200-(20+30)=150`, kết quả `(10,150,80,30)`. Không suy khả năng đọc từ hộp hình học; cần glyph/font/đầu ra cuối và kiểm tác vụ.

**Bài 2.** Sắp tăng: vị trí 1…18 là 15, vị trí 19 là 18, vị trí 20 là 80. p50 lấy vị trí 10 →15; p95 vị trí 19 →18; p99 vị trí 20 →80; max80. Miss=2/20=10%, hitch=1. Tổng 368 ms, trung bình **18,4 ms**. `FAIL_WINDOW`: p95 vượt budget, miss vượt 5% và có hitch. Ngay khi p95 không vượt trong phân bố khác, hitch vẫn đủ làm không đạt policy này.

**Bài 3.** p95=15, p99=18; miss=5%=5 mẫu, không hitch. Cadence `PASS_WINDOW` đúng policy minh họa. Coverage GPU=0,99, dưới 1 nên `gpuP95=null`, `gpuStatus=UNAVAILABLE`. Không thay `null` bằng 0, không suy GPU nhanh. Khi thay một 18 bằng 16,7, còn 4 miss, vì phép kiểm là **lớn hơn** budget, không lớn hơn hoặc bằng. Dữ liệu GPU không quyết định cadence status trong chương trình; yêu cầu GPU riêng phải là gate báo cáo khác nếu dự án cần.

**Bài 4.** Từ chối với khác `renderScale`; không trả delta như cùng điều kiện. Câu phù hợp: “Ở hai preset khác nhau, cửa sổ B có p95 thấp hơn 4 ms trong dữ liệu nêu; chưa là hồi quy cùng chất lượng hoặc bằng chứng nhân quả.” Cần công bố độ phân giải thế giới/ảnh hưởng chất lượng và giữ UI/khả năng đọc đúng hợp đồng. Nếu UI cũng đổi độ phân giải, phải nêu rõ thay vì gọi toàn bộ là “scale thế giới”.

**Bài 5.** Chỉ D đủ generation4/revision9, route tới P2 local `(0,100)`. Binding inactive làm D trả `null`. A/B có đời binding cũ; A/C có đời layout cũ. Sửa tem A không làm người chơi từng nhìn thấy UI mới và có thể kích nhầm tác vụ. Sự kiện cũ phải bị bỏ hoặc xử lý theo hợp đồng chuyển tiếp rõ, không tự diễn giải lại như một lần nhấn mới.

**Bài 6.** p95=[15;15,1;15,2] ms. Max=80, p99 lượt 3=15,2 vì vị trí 99 vẫn là 15,2. Lượt 3 có hitch nên `FAIL_REPEATS`. Trung bình p95 đẹp không ghi đè lỗi. Tăng 2 MiB một lượt chưa chứng minh leak; có thể là cache, pool hoặc lịch GC. Lặp có kiểm soát chu kỳ shared→split→shared, làm nóng và lấy baseline cùng mốc, theo dõi live camera/UI/subscription/render target, snapshot bộ nhớ và đường giữ tham chiếu bằng công cụ thích hợp. Ghi cả trường hợp tài nguyên được giữ có chủ đích và ngưỡng ổn định, không chỉ nhìn số cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bốn ô cùng tổng pixel với một ô vẫn có thể tốn thêm CPU?
2. Hộp chữ nằm trong safe area chưa chứng minh được điều gì?
3. Có được dùng p95 CPU +p95 GPU làm p95 frame không?
4. GPU timing không có khác GPU timing bằng 0 thế nào?
5. Tại sao 99×15 +1×80 có p99=15 theo định nghĩa bài này?
6. Cạnh nửa mở giải quyết lỗi ownership nào và không giải quyết lỗi nào?
7. Vì sao revision phải gắn lúc enqueue thay vì dequeue?
8. `PASS_REPEATS` của ba fixture chứng minh những gì và không chứng minh những gì?

<details>
<summary>Tự đối chiếu</summary>

1. Công việc culling/chuẩn bị lệnh vẽ/UI và một số pass phụ thuộc từng view, không chỉ pixel. Cần đo để biết phần nào thật sự tăng.
2. Chưa chứng minh glyph/dấu/font/wrap/focus dễ đọc, nút dễ dùng hoặc thông tin hiển thị đủ lâu.
3. Không. Hai bộ xử lý có thể overlap, phạm vi timing khác nhau và percentile có thể từ frame khác.
4. Thiếu là chưa quan sát; 0 là một giá trị đo có nghĩa riêng. Giữ `null` và coverage để không bịa bằng chứng.
5. Vị trí \(\lceil0{,}99\times100\rceil=99\) vẫn là 15. Max và hitch giữ lại spike.
6. Tránh một điểm biên thuộc đồng thời hai rect. Nó không kiểm device ghép, generation, context hoặc focus.
7. Sự kiện phải giữ bối cảnh khi phát sinh; đóng tem hiện tại lúc xử lý có thể cho click cũ tác động lên UI mới.
8. Chứng minh ba tập dữ liệu tổng hợp qua policy đã nêu. Không chứng minh cadence trên phần cứng, input latency, chữ đọc được, mọi cảnh hay tính nhân quả của tối ưu.

</details>

## Checklist nghiệm thu

- [ ] Kịch bản có một/hai/bốn view, gần/xa, chuyển layout, mất thiết bị và chữ lớn phù hợp phạm vi hỗ trợ.
- [ ] Build, engine/package/pipeline, API, thiết bị, cửa sổ, scale, chất lượng, cap/VSync và công cụ thu được ghi rõ.
- [ ] Có baseline và đường đi/snapshot đầu xác định; seed không bị xem là bảo đảm duy nhất.
- [ ] Viewport/safe rect/input cùng hệ tọa độ; biên và kích thước lẻ có fixture.
- [ ] Nội dung, focus và input có owner; generation/revision được kiểm trước khi hành động.
- [ ] Đổi layout hoặc ghép thiết bị không diễn giải sự kiện cũ như lần nhấn mới.
- [ ] Ảnh UI cuối bao phủ tiếng Việt, chuỗi dài, cỡ chữ, focus, hit target và overlay chung.
- [ ] Mô phỏng/điểm đội không nhân theo camera; camera/HUD cũ được giải phóng đúng đời.
- [ ] Warmup/cold-start/transition có hợp đồng riêng; không xóa spike hợp lệ.
- [ ] Raw capture đủ sequence/phase/số mẫu; dữ liệu lỗi không bị trộn với kết quả chậm.
- [ ] Mỗi run báo n, p50/p95/p99/max, miss/hitch và coverage GPU; không cộng percentile CPU/GPU.
- [ ] Mọi lượt lặp được báo riêng; biến thể chất lượng không trá hình thành so sánh cùng điều kiện.
- [ ] Phần đã thực hiện, chưa đo và chưa xác nhận với người chơi được nêu rõ.
- [ ] Bản sửa cuối được kiểm lại chức năng lẫn timing với workload đầy đủ trên target cần hỗ trợ.

Bài học kết thúc ở một nguyên tắc thực hành: **mỗi kết luận phải gắn với đúng tầng bằng chứng**. Mô hình giúp tìm lỗi hợp đồng sớm; capture giúp đo trong cấu hình cụ thể; kiểm giao diện và người chơi giúp biết trò chơi có dùng được. Không tầng nào thay thế hoàn toàn hai tầng còn lại.

## Tài liệu tham khảo

Các đường dẫn được chọn theo phiên bản cụ thể khi có. Khi dự án dùng phiên bản khác, đối chiếu tài liệu tương ứng và ghi phiên bản trong capture; không tự áp bảng hỗ trợ profiler của phiên bản cũ.

1. [Godot 4.5 — Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html): viewport, camera, world và cách chuyển input.
2. [Godot 4.5 — The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html): phạm vi thời gian, chi phí profiler và đọc các phần của frame.
3. [Godot 4.5 — GPU optimization](https://docs.godotengine.org/en/4.5/tutorials/performance/gpu_optimization.html): các tầng chi phí dựng hình và điều tra theo phần cứng.
4. [Unity 6.0 — CPU Usage Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/visualizing-data/cpu/cpu): module CPU, timeline/category và ảnh hưởng Editor/profiler.
5. [Unity 6.0 — GPU Usage Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profile-rendering/profiler-gpu): khả năng và giới hạn module GPU theo cấu hình.
6. [Unity 6.0 — Screen.safeArea](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/screen/safearea): đơn vị và hệ quy chiếu của vùng an toàn.
7. [Unity Input System 1.14 — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html): ghép thiết bị, action theo người và tích hợp UI nhiều người.
8. [Xbox Accessibility Guideline 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): khả năng đọc chữ hiển thị và lựa chọn cấu hình.
