# Tắt lần lượt bóng đổ, vật liệu trong suốt và hậu kỳ để đo chi phí GPU của từng bước

> **Trọng tâm bài học:** thiết kế phép loại bỏ có kiểm soát cho bóng đổ, vật liệu trong suốt và hậu kỳ để tìm khoản thời gian GPU đáng điều tra. **Nguyên tắc cốt lõi:** chỉ so sánh cùng điều kiện, xác minh pass thực sự đã bỏ và không xem các chênh lệch phụ thuộc ngữ cảnh là ba chi phí độc lập có thể cộng tùy ý.

## Mục tiêu học tập

1. Phân biệt thời gian GPU, thời gian CPU gửi lệnh, khoảng cách giữa các khung hình hiển thị và FPS.
2. Tạo ba công tắc chẩn đoán không làm thay đổi luật chơi: bóng đổ động, nhóm vật liệu trong suốt và chuỗi hậu kỳ.
3. Thiết kế cả phép đo bỏ từng nhóm từ baseline lẫn phép đo tắt nối tiếp.
4. Ghi điều kiện chạy, bỏ mẫu không hợp lệ và so sánh các lượt chạy tương ứng.
5. Phát hiện tương tác giữa các nhóm thay vì cộng mọi mức giảm thành một dự báo sai.
6. Biến kết quả chẩn đoán thành một thay đổi nhỏ, giữ được chất lượng hình ảnh quan trọng rồi đo lại.

Một nguyên mẫu 3D chạy chậm không có nghĩa là mọi hiệu ứng đẹp đều phải bỏ đi. Bóng đổ có thể đắt khi nhiều vật thể cùng tạo bóng; các lớp kính hoặc hạt khói có thể đắt khi phủ chồng lên màn hình; hậu kỳ có thể đắt khi xử lý nhiều ảnh trung gian. Nhưng thứ tự ưu tiên chỉ có giá trị sau khi đo trên cảnh, thiết bị và cấu hình cần phục vụ.

Bài này xây dựng một thí nghiệm **loại bỏ có kiểm soát**: giữ nguyên cảnh, lần lượt bỏ từng nhóm công việc dựng hình, đo thời gian GPU rồi đối chiếu với bản đầy đủ. Kết quả cần trả lời được hai câu khác nhau:

- Khi bỏ một nhóm khỏi cấu hình hiện tại, toàn khung hình GPU giảm bao nhiêu mili giây?
- Trong phần việc đã giảm, những pass và tài nguyên nào thực sự biến mất hoặc thay đổi?

Câu thứ nhất giúp chọn việc đáng điều tra. Câu thứ hai giúp tránh một kết luận sai nguyên nhân. Không dùng một lần nhìn FPS để thay cho cả hai.

> Các số liệu và chương trình phân tích trong bài là **dữ liệu tổng hợp phục vụ học tập**, không phải phép đo từ GPU thật. Chương trình chạy bằng Node.js để kiểm tra cách tổ chức, lọc và phân tích dữ liệu. Muốn kết luận về trò chơi của mình, phải thay bằng capture và mẫu đo thật trên thiết bị đích.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết mesh, material, camera, depth buffer, render target và khái niệm một lượt dựng hình (*render pass*). Không cần viết một render pipeline mới. Nếu dùng engine, cần biết cách mở GPU profiler và trình xem chuỗi sự kiện dựng hình của phiên bản đang dùng.

Trong bài, “vật liệu trong suốt” chủ yếu chỉ nhóm bề mặt pha màu với nội dung phía sau như kính, hạt khói và lớp hào quang. Vật liệu cắt lỗ bằng alpha test là trường hợp khác: có thể ghi depth và đi qua đường dựng hình khác. Hãy ghi rõ nhóm thực tế thay vì gộp mọi texture có kênh alpha vào cùng một nhãn.

## 2. Đo đúng đại lượng trước khi tắt hiệu ứng

### 2.1. Mili giây dễ so sánh hơn FPS

Ngân sách thời gian cho một tần suất mục tiêu là:

\[
B = \frac{1000}{F_{mục\ tiêu}}\;\text{ms}.
\]

| Mục tiêu | Ngân sách danh nghĩa cho một khung hình |
|---|---:|
| 30 khung hình/giây | 33,33 ms |
| 60 khung hình/giây | 16,67 ms |
| 90 khung hình/giây | 11,11 ms |
| 120 khung hình/giây | 8,33 ms |

Đây không phải phần ngân sách có thể tiêu hết cho một hiệu ứng. Trò chơi còn phải chạy mô phỏng, chuẩn bị lệnh dựng hình, xử lý hệ điều hành và duy trì nhịp trình chiếu. Cần khoảng dự phòng phù hợp thiết bị và yêu cầu sản phẩm.

Nếu GPU giảm từ 20 ms xuống 16 ms, mức giảm là 4 ms, tương đương 20% thời gian GPU ban đầu. Nếu giảm từ 10 ms xuống 6 ms thì cũng là 4 ms nhưng tương đương 40%. Không nói “tăng 20% FPS” để thay cho “giảm 20% thời gian GPU”: hai tỷ lệ đó không đồng nhất.

Với dữ liệu GPU:

\[
\Delta T_X = T_{đầy\ đủ} - T_{bỏ\ X},\qquad
R_X = \frac{\Delta T_X}{T_{đầy\ đủ}}\times100\%.
\]

`1000 / GPU_ms` chỉ là tần suất tương đương của phần việc GPU trong mô hình đơn giản. Nó **không tự trở thành FPS quan sát được**.

### 2.2. CPU và GPU có thể làm việc chồng lấp

Thời gian CPU và GPU không phải hai khoản luôn nối tiếp để cộng thẳng. Trong một pipeline đã chạy ổn định, mô hình thô thường dùng để suy nghĩ là:

\[
T_{nhịp} \approx \max(T_{CPU}, T_{GPU}),
\]

trước khi xét chờ trình chiếu, đồng bộ, hàng đợi và giới hạn nền tảng. Đây là mô hình giải thích, không phải công thức khôi phục timeline từ hai con số. Unity cũng mô tả CPU và GPU được pipeline hóa để cùng xử lý công việc. [Unity: Highlights Profiler module](https://docs.unity.cn/Documentation/Manual/ProfilerHighlights.html).

Ví dụ giả định:

| Trường hợp | CPU thực thi hữu ích | GPU | Điều có thể quan sát |
|---|---:|---:|---|
| A | 8 ms | 19 ms | Giảm GPU có khả năng cải thiện nhịp khung hình |
| B | 23 ms | 19 ms | Giảm GPU xuống 14 ms chưa giải quyết nút thắt CPU |
| C | 8 ms | 12 ms | Nếu khóa ở 60 FPS, GPU xuống 9 ms vẫn có thể hiển thị 60 FPS |

Cần xem timeline để tách công việc CPU hữu ích khỏi thời gian chờ GPU hoặc chờ trình chiếu. Một luồng CPU báo “16 ms” không có nghĩa là nó bận tính toán đủ 16 ms.

### 2.3. Đồng hồ CPU bao quanh hàm render chưa phải đồng hồ GPU

Đo `performance.now()` trước và sau lời gọi render trong JavaScript thường ghi thời gian CPU thực hiện lời gọi và gửi lệnh, không bao trọn quá trình GPU hoàn tất các lệnh ấy. GPU timer hoặc profiler chuyên dụng mới cung cấp góc nhìn GPU cần cho bài này.

Với WebGL 2, đặc tả `EXT_disjoint_timer_query_webgl2` cung cấp phép đo elapsed time; ứng dụng cần kiểm tra có extension, chờ kết quả khả dụng ở các lượt sau và loại kết quả không đáng tin khi có trạng thái disjoint. Đặc tả dùng nanosecond cho kết quả thời gian; đổi sang millisecond bằng cách chia `1e6`. Không thay số đo thiếu bằng `0`. [Khronos: EXT_disjoint_timer_query_webgl2](https://registry.khronos.org/webgl/extensions/EXT_disjoint_timer_query_webgl2/).

Không chèn thao tác đợi GPU hoàn tất vào từng frame chỉ để làm phép đo CPU “trông giống GPU”. Điều đó đổi chính pipeline đang muốn khảo sát. Nếu công cụ không hỗ trợ GPU timing trên tổ hợp API và driver đang dùng, ghi **không có phép đo GPU hợp lệ**, rồi chọn công cụ được hỗ trợ thay vì đổi tên thời gian CPU thành GPU.

## 3. Ba nhóm công việc thực sự gồm những gì?

### 3.1. Bóng đổ: vừa tạo dữ liệu, vừa dùng dữ liệu

Bóng động theo shadow map thường gồm ít nhất hai loại công việc:

- Dựng các vật thể tạo bóng từ góc nhìn nguồn sáng vào shadow map hoặc shadow atlas.
- Dùng thông tin bóng khi chiếu sáng các bề mặt nhìn từ camera.

Có thể còn nhiều cascade, nhiều mặt của nguồn sáng, lọc bóng mềm, cập nhật có điều kiện và các kỹ thuật riêng của pipeline. Vì thế không gán “bóng đổ = đúng một draw call”.

Công tắc **S=0** trong thí nghiệm cơ sở có nghĩa là bỏ nhóm bóng động đã định danh: không tạo các shadow map tương ứng và không lấy mẫu chúng trong chiếu sáng. Nếu engine vẫn cấp phát atlas hoặc vẫn chạy một pass rỗng, cần ghi nhận thay vì mặc định toàn bộ chi phí đã biến mất.

Giữ nguyên ánh sáng trực tiếp, vị trí đèn, cường độ sáng và mesh nhìn thấy được. Không tắt cả đèn để “tắt bóng”: việc đó đồng thời bỏ chiếu sáng, làm mất khả năng quy nguyên nhân.

Một số ngoại lệ cần ghi vào báo cáo:

- Bóng baked có thể nằm trong lightmap; công tắc bóng thời gian thực không loại nó khỏi ảnh.
- Vật thể vẫn cần hiển thị khi không tạo bóng; đừng xóa GameObject có cả logic và renderer.
- Nếu tắt nhận bóng nhưng shadow map vẫn được dựng, đây là thí nghiệm “bỏ nhận bóng”, không phải “bỏ toàn bộ bóng động”.
- Nếu thay đổi số cascade hoặc khoảng cách bóng, đó là một biến thể tối ưu tiếp theo, không phải phép tắt hoàn toàn cùng ý nghĩa.

Cần đối chiếu pass shadow có biến mất và shader nhận bóng có đổi đường thực thi không. Unity URP có các thiết lập riêng cho độ phân giải, khoảng cách và cascade của bóng; tác động phụ thuộc cấu hình. [Unity 6.0: Configure for better performance in URP](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/introduction/configure-for-better-performance).

### 3.2. Trong suốt: diện tích phủ và số lớp quan trọng

Một mảnh khói nhỏ ở góc màn hình và mười lớp khói phủ kín camera không cùng chi phí dù cùng mesh. Nhiều lớp pha màu có thể khiến nhiều fragment cùng đóng góp cho một pixel. Đây là một dạng overdraw có ý nghĩa đối với lựa chọn cảnh kiểm tra. Android khuyến nghị dùng profiler thay vì đoán chi phí vật liệu và lưu ý các lớp trong suốt chồng nhau. [Android Developers: Materials and Shaders](https://developer.android.com/games/optimize/materials?hl=en).

Trong thí nghiệm cơ sở, **T=0** nghĩa là loại các draw của **nhóm transparent đã liệt kê** khỏi đường dựng hình; vẫn chạy cập nhật hạt, animation và logic gameplay theo cùng replay. Nếu đối tượng còn đi vào reflection, depth, motion vector hoặc shadow pass, cần quyết định rõ có bỏ ở những đường ấy hay không và đặt tên biến thể tương ứng.

Những cách tắt sau không tương đương:

| Thao tác | Vì sao dễ hiểu sai |
|---|---|
| Đặt alpha bằng 0 | Shader và draw vẫn có thể chạy; không chứng minh đã bỏ chi phí |
| Đổi shader kính sang opaque | Đổi depth/occlusion và ảnh đầu vào phía sau; là một thử nghiệm khác |
| Tắt renderer của nhóm kính/khói | Hợp lý cho chẩn đoán nếu xác nhận các draw mong muốn đã biến mất |
| Xóa cả hệ thống hạt | Có thể đồng thời bỏ cập nhật CPU và thay đổi gameplay |
| Tắt tất cả UI | Có thể bỏ cả opaque UI hoặc lớp UI không thuộc phạm vi transparent 3D |

Không khẳng định blending luôn có cùng mức phạt băng thông trên mọi GPU. Cách giữ attachment trong tile, render pass và bộ nhớ ngoài khác nhau giữa các kiến trúc. Hướng dẫn Vulkan về tile-based rendering giải thích vì sao quản lý attachment và ranh giới pass cũng ảnh hưởng chi phí. [Vulkan Guide: Tile Based Rendering Best Practices](https://docs.vulkan.org/guide/latest/tile_based_rendering_best_practices.html).

### 3.3. Hậu kỳ: không chỉ là một nút “đẹp hơn”

Hậu kỳ có thể bao gồm bloom, độ sâu trường ảnh, motion blur, phơi sáng, tone mapping, color grading, chống răng cưa theo thời gian hoặc các pass tùy chỉnh. Danh sách thực tế tùy pipeline. Một số hiệu ứng chạy ở độ phân giải thấp, một số cần nhiều mức ảnh, một số được gộp chung; không suy chi phí chỉ từ số mục trong giao diện.

Công tắc **P=0** phải có hợp đồng rõ ràng. Ví dụ của bài:

> Bỏ nhóm bloom, vignette và color grading đang bật; giữ đường xuất ảnh đúng định dạng và giữ tone mapping cần thiết để xem ảnh HDR. Không đổi render scale, MSAA, cấu hình camera, ánh sáng hay target hiển thị.

Nếu muốn bỏ cả tone mapping, hãy đặt tên khác và ghi chú ảnh đầu ra không còn tương đương về ánh xạ độ sáng. Không để một ảnh HDR chưa xử lý bị kẹp sáng rồi kết luận “không ai thấy khác biệt”.

Tương tự, đặt cường độ bloom bằng 0 có thể khiến engine bỏ pass, nhưng cũng có thể chỉ đổi một tham số. Phải nhìn vào sự kiện dựng hình. Với TAA hoặc hiệu ứng dùng lịch sử, đổi cấu hình có thể làm mất hiệu lực history; bỏ các frame chuyển tiếp rồi mới thu mẫu. Một camera phụ hoặc lớp hậu kỳ tùy chỉnh vẫn chạy được dù nút hậu kỳ trên camera chính đã tắt.

**Quy tắc đặt nhãn:** `P=0` luôn phải dẫn đến một danh sách pass đã xác nhận, không chỉ một ảnh chụp công tắc.

## 4. Thiết kế ma trận thí nghiệm

### 4.1. Định nghĩa S, T, P và baseline

Dùng ba bit theo thứ tự cố định:

- **S**: bóng động trong phạm vi kiểm tra.
- **T**: nhóm draw vật liệu trong suốt đã định danh.
- **P**: nhóm hậu kỳ đã định danh.
- `1`: bật như baseline; `0`: loại nhóm tương ứng theo hợp đồng trên.

Ví dụ `101` nghĩa là bóng bật, trong suốt tắt, hậu kỳ bật. Không đổi thứ tự bit trong biểu đồ hoặc tệp xuất.

Baseline `111` là cấu hình đầy đủ được khóa trước khi đo. Nó không phải “cấu hình đẹp nhất có thể”, cũng không được sửa thông số giữa các biến thể.

```mermaid
flowchart TD
    A["Khóa cảnh và điều kiện chạy"] --> B["Baseline 111"]
    B --> C["011: bỏ bóng"]
    B --> D["101: bỏ trong suốt"]
    B --> E["110: bỏ hậu kỳ"]
    C --> F["Thu mẫu GPU và kiểm tra pass"]
    D --> F
    E --> F
    F --> J{"Pass và mẫu đo hợp lệ?"}
    J -- "Không" --> K["Sửa công tắc hoặc thu lại cùng điều kiện"]
    K --> F
    J -- "Có" --> G["So sánh với baseline cùng lượt"]
    G --> H["Chọn giả thuyết tối ưu"]
    H --> I["Sửa một tham số và đo lại"]
```

Sơ đồ là luồng công việc, không phải timeline thực thi của CPU/GPU.

### 4.2. Bỏ từng nhóm từ cùng baseline

Để trả lời nhóm nào đáng điều tra trước, chạy ít nhất bốn cấu hình:

| ID | S | T | P | Câu hỏi |
|---|---:|---:|---:|---|
| `111` | 1 | 1 | 1 | Cấu hình đầy đủ mất bao lâu? |
| `011` | 0 | 1 | 1 | Bỏ bóng trong bối cảnh còn hai nhóm kia giúp bao nhiêu? |
| `101` | 1 | 0 | 1 | Bỏ trong suốt trong bối cảnh hiện tại giúp bao nhiêu? |
| `110` | 1 | 1 | 0 | Bỏ hậu kỳ trong bối cảnh hiện tại giúp bao nhiêu? |

Mỗi phép so sánh quay lại baseline về mặt cấu hình. Không lấy `101` so với `011` rồi gọi chênh lệch là chi phí trong suốt: hai cấu hình đó khác ở cả S lẫn T.

Với bảng **giả định**:

| Cấu hình | Trung vị GPU |
|---|---:|
| `111` | 18,2 ms |
| `011` | 14,8 ms |
| `101` | 15,6 ms |
| `110` | 14,1 ms |

Ta có mức giảm bóng 3,4 ms; trong suốt 2,6 ms; hậu kỳ 4,1 ms. Kết luận đúng là: **trong cảnh và cấu hình này, bỏ nhóm hậu kỳ đã định nghĩa tạo mức giảm lớn nhất trong ba phép thử**. Chưa được kết luận mọi hậu kỳ ở mọi trò chơi đắt hơn bóng.

### 4.3. Tắt nối tiếp trả lời một câu khác

“Tắt lần lượt” cũng có thể là chuỗi:

`111 → 011 → 001 → 000`.

| Bước | GPU giả định | Giảm so với bước trước |
|---|---:|---:|
| Đầy đủ `111` | 18,2 ms | Chưa có |
| Bỏ bóng `011` | 14,8 ms | 3,4 ms |
| Bỏ thêm trong suốt `001` | 12,6 ms | 2,2 ms |
| Bỏ thêm hậu kỳ `000` | 8,9 ms | 3,7 ms |

Các chênh lệch của chuỗi cộng thành 9,3 ms, đúng bằng `18,2 − 8,9`. Nhưng 2,2 ms ở bước thứ ba là mức giảm của transparent **khi bóng đã tắt**, không phải mức 2,6 ms trong baseline đầy đủ. Thứ tự loại bỏ có thể đổi phần giảm gán cho từng bước.

Dùng cả hai cách khi cần: phép bỏ từng nhóm giúp ưu tiên; chuỗi nối tiếp giúp khám phá cấu hình rút gọn cụ thể. Báo cáo rõ mẫu so sánh, không trộn chúng vào một cột “chi phí tuyệt đối”.

### 4.4. Tương tác làm phép cộng đơn giản thất bại

Nếu có đủ thời gian, chạy cả `2³ = 8` tổ hợp:

| STP | GPU giả định | Ý nghĩa |
|---|---:|---|
| `000` | 8,9 ms | Cả ba nhóm đều tắt |
| `100` | 11,8 ms | Chỉ bóng bật trong ba nhóm |
| `010` | 11,1 ms | Chỉ trong suốt bật |
| `001` | 12,6 ms | Chỉ hậu kỳ bật |
| `110` | 14,1 ms | Bóng và trong suốt bật |
| `101` | 15,6 ms | Bóng và hậu kỳ bật |
| `011` | 14,8 ms | Trong suốt và hậu kỳ bật |
| `111` | 18,2 ms | Cả ba bật |

Tổng ba mức giảm độc lập từ baseline là `3,4 + 2,6 + 4,1 = 10,1 ms`, nhưng bỏ cả ba chỉ giảm `9,3 ms`. Nếu dùng tổng 10,1 ms để dự báo `000`, ta đoán 8,1 ms, sai so với 8,9 ms trong bảng.

Gọi:

\[
E = (\Delta T_S + \Delta T_T + \Delta T_P)
    - (T_{111} - T_{000}).
\]

Ở đây `E = 0,8 ms`. Đại lượng này là kiểm tra tính cộng trong thí nghiệm, không phải tên một pass “tương tác 0,8 ms”. Với dữ liệu thật, còn phải xét nhiễu và độ ổn định trước khi khẳng định mức không cộng có ý nghĩa.

Nguyên nhân có thể là bỏ một nhóm làm biến mất tài nguyên dùng chung, đổi cách gộp pass, thay đổi tải bộ nhớ hoặc đổi nút thắt. Ví dụ nếu nhóm transparent có phần phát sáng được bloom xử lý, bỏ transparent cũng đổi ảnh vào của hậu kỳ; tuy nhiên chi phí hậu kỳ có giảm hay không vẫn phụ thuộc cách triển khai, không suy được chỉ từ việc ảnh tối đi.

Thời gian marker của một pass và chênh lệch toàn khung hình sau khi bỏ pass cũng không bắt buộc bằng nhau. Hai cách nhìn có ích nhưng trả lời hai câu hỏi khác nhau.

## 5. Khóa điều kiện để so sánh có ý nghĩa

### 5.1. Phiếu cấu hình trước phép đo

Trước khi chạy, ghi một phiếu tương tự mẫu dưới. Các giá trị là ví dụ cho cách ghi, không phải cấu hình bắt buộc.

| Trường | Nội dung cần lưu |
|---|---|
| Bản chạy | Mã commit/build, chế độ build, có profiler hay không |
| Môi trường | Thiết bị, GPU, CPU, RAM, hệ điều hành, driver, API đồ họa |
| Pipeline | Engine và phiên bản pipeline, đường forward/deferred nếu có |
| Ảnh | Kích thước render thật, kích thước cửa sổ, render scale, HDR, MSAA |
| Nhịp chạy | VSync, giới hạn FPS, dynamic resolution, chế độ nguồn |
| Tình huống | ID cảnh, seed, replay, vị trí camera, tick mô phỏng hoặc đoạn replay |
| Phạm vi S/T/P | Danh sách nhóm vật thể, nguồn sáng, pass và ngoại lệ |
| Thu mẫu | Công cụ và phiên bản, warm-up, số frame, số lượt, thứ tự cấu hình |
| Trạng thái thiết bị | Cắm nguồn/pin, nhiệt độ nếu có, tác vụ nền đáng kể |

Trong thí nghiệm này nên khóa dynamic resolution và adaptive quality ở mức đã chọn. Nếu chúng tự đổi độ phân giải khi tải giảm, bạn đang đo phản ứng của cả bộ điều khiển chất lượng, không còn chỉ đo cùng lượng pixel. Khi cần đánh giá hệ thống adaptive cho sản phẩm, tổ chức một thí nghiệm riêng và lưu độ phân giải từng frame.

Không nhất thiết tắt VSync trong mọi dự án. Điều quan trọng là biết mình đo thời gian GPU hay nhịp hiển thị, giữ cùng chính sách giữa các biến thể và ghi lại. Khi cần đo thông lượng không bị cap, dùng cấu hình được nền tảng hỗ trợ rồi xác nhận lại với chính sách trình chiếu sản phẩm.

### 5.2. Giữ cùng tình huống gameplay

Một phòng thử tốt có thể gồm sàn và vật cản, một đèn tạo bóng, nhóm kính và hạt trang trí, cùng một chuỗi bloom đã định danh. Dùng camera cố định để kiểm soát lần đo đầu. Sau đó kiểm tra thêm đoạn camera có thể tái hiện.

- Giữ seed, vị trí đối tượng, số hạt và thời điểm replay giống nhau.
- Không cho việc tắt renderer dừng hệ thống mô phỏng hạt nếu mục tiêu là tách GPU dựng hình.
- Không thay đổi số kẻ địch hoặc tốc độ mô phỏng để giữ FPS đẹp.
- Nếu dừng thời gian trò chơi, kiểm tra shader có dùng đồng hồ khác khiến cảnh vẫn đổi không.
- Nếu replay theo tick, đối chiếu cùng đoạn tick; không so 240 frame hiển thị ở hai tốc độ khác nhau rồi mặc định chúng bao trùm cùng sự kiện.

Một cảnh tĩnh đo rất tốt tính lặp lại nhưng không đại diện mọi tình huống chơi. Đừng chỉ thử góc camera nhìn bức tường trống khi người chơi thường đi qua lớp khói phủ màn hình.

### 5.3. Warm-up cho từng cấu hình, không chỉ đầu ứng dụng

Mỗi tổ hợp có thể cần shader variant, pipeline state, tài nguyên hoặc history khác nhau. Sau khi chuyển cấu hình:

1. Xác nhận công tắc đã áp dụng tại ranh giới frame.
2. Chạy khoảng khởi động không đưa vào thống kê chính.
3. Kiểm tra các spike biên dịch hoặc tải tài nguyên đã qua chưa.
4. Kiểm tra history cần thiết đã ổn định và bộ đếm tài nguyên không còn tăng bất thường.
5. Mới bắt đầu khoảng thu mẫu được gắn nhãn.

Có thể khởi đầu bằng 120 frame warm-up, 240 frame thu mẫu và ba lượt độc lập cho mỗi cấu hình, rồi tăng thời lượng khi biến động lớn. Những con số này là **thiết kế thực hành**, không bảo đảm đã ổn định trên mọi máy. Một thiết bị di động nóng lên sau vài phút cần quy trình trạng thái nhiệt và thời lượng khác một cảnh desktop ngắn.

Đừng dùng warm-up để che giấu vấn đề người dùng thực sự gặp. Nếu cần đánh giá khựng ở lần bật hiệu ứng đầu, thu một phép thử “cold start/chuyển cấu hình” riêng và giữ spike trong báo cáo ấy.

### 5.4. Cân bằng thứ tự và kiểm tra baseline quay lại

Nếu luôn chạy baseline lúc máy còn mát, rồi biến thể cuối lúc máy nóng, hiệu ứng thứ tự có thể lấn át mức giảm đang đo. Có thể dùng các khối ghép cặp `A-B-B-A` với A là baseline, B là biến thể, hoặc đổi thứ tự giữa các lượt theo một lịch đã lưu.

Cách làm đơn giản cho buổi thực hành:

- Lượt 1: chạy cấu hình theo một thứ tự đã chốt.
- Lượt 2: đảo thứ tự đó.
- Lượt 3: dùng một thứ tự cân bằng khác và lưu nguyên lịch.
- Chèn baseline kiểm tra ở đầu/cuối khoảng đo dài để phát hiện trôi.

Thời gian chờ và điều kiện nhiệt phải được ghi lại. Không chạy lại đến khi có một kết quả hợp ý rồi chỉ giữ lần đó. Nếu baseline cuối lệch nhiều, điều tra và lặp lại **cả cặp so sánh** dưới điều kiện đã kiểm soát, thay vì sửa tay mẫu chậm.

### 5.5. Mẫu thiếu khác mẫu nhanh

Một bản ghi tối thiểu cần `config`, `run`, `frame`, `gpuMs`, `warmup`, `valid`, `invalidReason`. Lưu thêm metadata môi trường và thông tin cảnh ở cấp phiên đo.

| Tình trạng | Xử lý |
|---|---|
| Timer chưa có kết quả | Giữ chờ theo cơ chế bất đồng bộ hoặc đánh dấu thiếu khi hết hạn đã định |
| Timer báo không hợp lệ/disjoint | Loại khỏi thống kê chính và lưu lý do |
| Context/device bị mất | Dừng khoảng thu, khôi phục rồi warm-up lại; không nối giả thành một lượt liên tục |
| Frame warm-up | Lưu để chẩn đoán nhưng không trộn vào khoảng đo steady-state |
| Frame chậm nhưng hợp lệ | Giữ lại; xem timeline để tìm nguyên nhân |
| Giá trị âm, NaN hoặc sai đơn vị | Báo dữ liệu lỗi; không âm thầm sửa thành 0 |

Báo cả số mẫu bị loại. Nếu một biến thể mất phần lớn mẫu, đừng xếp hạng nó chỉ từ vài mẫu còn lại. Việc lọc mẫu phải dựa trên quy tắc chất lượng dữ liệu đã định, không dựa trên việc mẫu có làm kết quả xấu đi hay không.

## 6. Quy trình thu GPU và xác nhận công tắc

### 6.1. Hai lượt công cụ, hai mục đích

**Lượt kiểm tra cấu trúc:** dùng frame debugger/capture để xem pass, draw, render target, shader và vật thể. Mục tiêu là chứng minh đúng nhóm công việc đã bỏ. Chụp cả baseline và biến thể ở cùng camera/tick.

**Lượt đo thời gian:** dùng GPU profiler hoặc GPU timer được hỗ trợ để thu nhiều frame trong trạng thái ổn định. Giữ cùng chế độ thu cho mọi biến thể. Trình bắt một frame và trình replay hữu ích để đào sâu nhưng không mặc định timing trong replay giống hệt chạy bình thường; tài liệu Meta về RenderDoc cũng phân biệt timing tương đối trong replay với thời lượng thực tế của vòng render. [Meta: Using RenderDoc with Browser](https://developers.meta.com/vr/documentation/web/webxr-perf-renderdoc/).

Không bật mọi lớp debug cùng lúc rồi đem so với một bản chạy không bật debug. Nếu bắt buộc dùng cấu hình phát triển có overhead, ghi rõ và kiểm tra lại thay đổi cuối trên cấu hình gần phát hành.

### 6.2. Ví dụ quy trình với Unity 6 / URP

Đây là định hướng cho người dùng Unity, không phải điều kiện để chạy chương trình phân tích bên dưới:

1. Tạo bản chạy gắn với thiết bị đích và chọn đúng tiến trình trong Profiler.
2. Mở GPU Usage khi tổ hợp nền tảng/API hỗ trợ; đọc cảnh báo công cụ nếu không có timing.
3. Xác nhận camera, URP Asset, Renderer và Quality level đang dùng là những đối tượng dự định kiểm tra.
4. Dùng Frame Debugger xác nhận các sự kiện shadow/transparent/post tương ứng với phạm vi S/T/P.
5. Đổi một cấu hình, warm-up, thu GPU ms và lưu ảnh/capture làm bằng chứng.
6. Quay về baseline, xác nhận ảnh và cấu hình trở lại, rồi chạy cặp kế tiếp.

GPU Usage có bảng hỗ trợ theo nền tảng và API; không suy rằng editor có timing thì mọi build cũng có. Overhead của editor cũng có thể làm số liệu kém đại diện. Đối chiếu đúng phiên bản tài liệu và ưu tiên đo ứng dụng trên thiết bị mục tiêu. [Unity: GPU Usage Profiler module](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/graphics-performance-profiling/profile-rendering/profiler-gpu).

Các tùy chọn URP có thể tác động khác nhau tới CPU, GPU, bộ nhớ và băng thông. Tài liệu chính thức khuyến nghị đo ảnh hưởng trong chính dự án thay vì áp một preset cho mọi trường hợp. [Unity 6.0: Introduction to performance in URP](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/in-urp/understand-performance/understand-performance).

### 6.3. Biên bản xác nhận một biến thể

Ví dụ một bản ghi **mẫu**, cần điền bằng capture thật:

```text
Biến thể: 011 (S tắt, T/P giữ nguyên)
Phạm vi S: bóng động của MainLight và hai đèn phụ đã liệt kê
Cảnh/replay/tick: [điền]
Pass shadow tương ứng: [không còn / vẫn còn; tên pass]
Nhận bóng trên opaque: [đã vô hiệu hóa theo hợp đồng / chưa xác minh]
Transparent draw: [số trước/sau; khác biệt ngoài dự kiến]
Nhóm hậu kỳ: [danh sách giữ nguyên]
Render size/scale/MSAA: [trước = sau?]
Ảnh/capture: [tham chiếu trong hệ thống lưu trữ dự án]
Kết luận về tính hợp lệ: [đạt / cần sửa công tắc]
```

Nếu trong `011` các bóng đã tắt nhưng render scale cũng tự tăng, hủy cặp so sánh đó cho mục tiêu hiện tại. Không diễn giải “tắt bóng chỉ giúp 0,2 ms” khi số pixel đã tăng mà chưa được ghi nhận.

## 7. Sản phẩm mẫu — Ví dụ hoàn chỉnh: phân tích tám cấu hình bằng JavaScript

### 7.1. Phạm vi chương trình

**Kịch bản đầu-cuối:** nhóm làm nguyên mẫu một khu vườn 3D cần chọn nhóm hiệu ứng để điều tra trước, không quyết định xóa hiệu ứng khỏi sản phẩm. Đầu vào học tập là tám cấu hình S/T/P, ba lượt cho mỗi cấu hình, các tâm thời gian trong `CENTER` và các cờ chất lượng của từng bản ghi. Đầu ra là bảng trung vị/p95 theo cấu hình, ba chênh lệch độc lập, chuỗi chênh lệch, tổng giảm khi tắt cả ba và kiểm tra tính cộng; mã dưới đây tự sinh dữ liệu và kiểm tra các đầu ra đó.

Lưu đoạn mã sau thành `gpu-ablation.cjs` trong thư mục thực hành của bạn, rồi chạy bằng Node.js:

```sh
node gpu-ablation.cjs
```

Chương trình không gọi API đồ họa, không dựng mesh và không đo GPU. Nó tạo 192 bản ghi tổng hợp, gồm 120 mẫu hợp lệ sau warm-up và 72 bản ghi không đưa vào thống kê chính. Mỗi trong tám cấu hình có ba lượt, mỗi lượt chỉ có năm mẫu hợp lệ để dễ kiểm tra bằng tay. **Năm mẫu không phải khuyến nghị cho capture thật.**

Các quy tắc quan trọng trong chương trình:

- Cấu hình luôn là chuỗi ba bit S/T/P, không phải số có thể mất số 0 đầu.
- `run` ghép cặp các khối đo tương ứng; `frame` là số thứ tự bản ghi trong mỗi nhóm.
- Mẫu warm-up và mẫu timer không hợp lệ được đếm riêng.
- Mỗi cấu hình phải có đủ ba lượt và số mẫu tối thiểu, nếu không thì dừng phân tích.
- Trung tâm của cấu hình là trung vị của các trung vị từng lượt, cho mỗi lượt trọng số bằng nhau.
- Mức giảm dùng trung vị của các chênh lệch ghép cặp, không lấy tùy tiện hai lượt đẹp nhất.
- `p95` dùng quy ước nearest-rank trên các frame hợp lệ được gộp; đây là mô tả tập mẫu, không phải khoảng tin cậy.

```javascript
'use strict';
const assert = require('node:assert/strict');

const CONFIGS = ['000', '100', '010', '001', '110', '101', '011', '111'];
const RUNS = [1, 2, 3];
const MIN_VALID = 5; // Chỉ cho bộ dữ liệu học tập nhỏ này.
const CENTER = {
  '000': 8.9, '100': 11.8, '010': 11.1, '001': 12.6,
  '110': 14.1, '101': 15.6, '011': 14.8, '111': 18.2
};

function requireNumbers(values) {
  if (!Array.isArray(values) || values.length === 0 ||
      values.some(x => !Number.isFinite(x))) {
    throw new Error('Cần một mảng số hữu hạn không rỗng');
  }
}

function median(values) {
  requireNumbers(values);
  const a = [...values].sort((x, y) => x - y);
  const mid = Math.floor(a.length / 2);
  return a.length % 2 ? a[mid] : (a[mid - 1] + a[mid]) / 2;
}

function nearestRank(values, q) {
  requireNumbers(values);
  if (!(q > 0 && q <= 1)) throw new Error('q phải thuộc (0, 1]');
  const a = [...values].sort((x, y) => x - y);
  return a[Math.ceil(q * a.length) - 1];
}

function budgetForFps(fps) {
  if (!Number.isFinite(fps) || fps <= 0) throw new Error('FPS không hợp lệ');
  return 1000 / fps;
}

function syntheticRecords() {
  const rows = [];
  const runOffset = [-0.15, 0, 0.15];
  const frameOffset = [-0.2, -0.1, 0, 0.1, 0.2];
  for (const config of CONFIGS) {
    for (const run of RUNS) {
      const center = CENTER[config] + runOffset[run - 1];
      const add = (frame, gpuMs, warmup, valid, invalidReason = '') => {
        rows.push({ config, run, frame, gpuMs, warmup, valid, invalidReason });
      };
      add(0, center + 8, true, true);
      add(1, center + 4, true, true);
      frameOffset.forEach((offset, i) => {
        add(i + 2, Number((center + offset).toFixed(3)), false, true);
      });
      add(7, null, false, false, 'timer-disjoint');
    }
  }
  return rows;
}

function analyze(rows, minValid = MIN_VALID) {
  if (!Array.isArray(rows) || rows.length === 0) throw new Error('Thiếu dữ liệu');
  if (!Number.isInteger(minValid) || minValid < 1) throw new Error('Sai ngưỡng mẫu');
  const groups = new Map();
  const keys = new Set();
  const counts = { accepted: 0, warmup: 0, invalid: 0 };

  for (const row of rows) {
    const { config, run, frame, gpuMs, warmup, valid, invalidReason } = row;
    if (!CONFIGS.includes(config) || !RUNS.includes(run) ||
        !Number.isInteger(frame) || frame < 0 ||
        typeof warmup !== 'boolean' || typeof valid !== 'boolean' ||
        typeof invalidReason !== 'string') {
      throw new Error('Bản ghi sai cấu trúc');
    }
    const key = `${config}/${run}/${frame}`;
    if (keys.has(key)) throw new Error('Trùng bản ghi');
    keys.add(key);
    if (valid && (!Number.isFinite(gpuMs) || gpuMs <= 0 || invalidReason !== '')) {
      throw new Error('Mẫu hợp lệ phải có GPU ms dương và không có lý do lỗi');
    }
    if (!valid && invalidReason.trim() === '') throw new Error('Thiếu lý do lỗi');
    if (!valid) {
      counts.invalid++;
      continue;
    }
    if (warmup) {
      counts.warmup++;
      continue;
    }
    counts.accepted++;
    const groupKey = `${config}/${run}`;
    if (!groups.has(groupKey)) groups.set(groupKey, []);
    groups.get(groupKey).push(gpuMs);
  }

  const summaries = new Map();
  for (const config of CONFIGS) {
    const runMedians = new Map();
    const allFrames = [];
    for (const run of RUNS) {
      const values = groups.get(`${config}/${run}`) || [];
      if (values.length < minValid) {
        throw new Error(`Thiếu mẫu hợp lệ cho ${config}, lượt ${run}`);
      }
      runMedians.set(run, median(values));
      allFrames.push(...values);
    }
    summaries.set(config, {
      config,
      n: allFrames.length,
      runMedians,
      gpuMedian: median([...runMedians.values()]),
      gpuP95: nearestRank(allFrames, 0.95)
    });
  }
  return { summaries, counts };
}

function compare(summaries, base, variant) {
  const a = summaries.get(base);
  const b = summaries.get(variant);
  if (!a || !b) throw new Error('Thiếu cấu hình để so sánh');
  const deltas = RUNS.map(run => a.runMedians.get(run) - b.runMedians.get(run));
  return {
    base, variant,
    deltaMs: median(deltas),
    minDelta: Math.min(...deltas),
    maxDelta: Math.max(...deltas)
  };
}

function close(actual, expected) {
  assert.ok(Math.abs(actual - expected) < 1e-9, `${actual} != ${expected}`);
}

const rows = syntheticRecords();
const result = analyze(rows);
const { summaries, counts } = result;
const independent = ['011', '101', '110'].map(config => compare(summaries, '111', config));
const chainPairs = [['111', '011'], ['011', '001'], ['001', '000']];
const chain = chainPairs.map(([base, variant]) => compare(summaries, base, variant));
const allOffDelta = compare(summaries, '111', '000').deltaMs;
const independentSum = independent.reduce((sum, item) => sum + item.deltaMs, 0);

// Tự kiểm tra cả kết quả đúng và dữ liệu đầu vào lỗi.
assert.equal(rows.length, 192);
assert.deepEqual(counts, { accepted: 120, warmup: 48, invalid: 24 });
close(median([3, 1, 2]), 2);
close(median([4, 1, 3, 2]), 2.5);
close(nearestRank(Array.from({ length: 20 }, (_, i) => i + 1), 0.95), 19);
close(summaries.get('111').gpuMedian, 18.2);
close(summaries.get('111').gpuP95, 18.55);
[3.4, 2.6, 4.1].forEach((expected, i) => close(independent[i].deltaMs, expected));
[3.4, 2.2, 3.7].forEach((expected, i) => close(chain[i].deltaMs, expected));
close(allOffDelta, 9.3);
close(independentSum - allOffDelta, 0.8);
close(chain.reduce((sum, item) => sum + item.deltaMs, 0), allOffDelta);
close(budgetForFps(60), 1000 / 60);
assert.throws(() => median([]));
assert.throws(() => median([1, NaN]));
assert.throws(() => nearestRank([1], 0));
assert.throws(() => budgetForFps(0));
assert.throws(() => analyze([...rows, rows[0]]));
assert.throws(() => analyze(rows.filter(row => !(row.config === '000' && row.run === 3))));
assert.throws(() => analyze(rows, 6));
assert.throws(() => analyze(rows.map((row, i) => i === 2 ? { ...row, gpuMs: -1 } : row)));
assert.throws(() => analyze(rows.map((row, i) => i === 2 ? { ...row, valid: 'yes' } : row)));
assert.throws(() => analyze(rows.map((row, i) => i === 7 ? { ...row, invalidReason: '' } : row)));

console.log('DỮ LIỆU TỔNG HỢP, KHÔNG PHẢI ĐO GPU THẬT');
console.log(`Hợp lệ: ${counts.accepted}; loại: ${counts.warmup + counts.invalid}`);
console.table([...summaries.values()].map(s => ({
  STP: s.config,
  n: s.n,
  medianMs: s.gpuMedian.toFixed(3),
  pooledP95Ms: s.gpuP95.toFixed(3)
})));
console.log('Bỏ riêng S/T/P, ms:', independent.map(x => x.deltaMs.toFixed(3)).join(', '));
console.log('Chuỗi tắt S/T/P, ms:', chain.map(x => x.deltaMs.toFixed(3)).join(', '));
console.log('Bỏ cả ba, ms:', allOffDelta.toFixed(3));
console.log('Kiểm tra không cộng, ms:', (independentSum - allOffDelta).toFixed(3));
console.log('SELF_TEST=PASS');
```

Kết quả chính cần khớp:

```text
DỮ LIỆU TỔNG HỢP, KHÔNG PHẢI ĐO GPU THẬT
Hợp lệ: 120; loại: 72
Bỏ riêng S/T/P, ms: 3.400, 2.600, 4.100
Chuỗi tắt S/T/P, ms: 3.400, 2.200, 3.700
Bỏ cả ba, ms: 9.300
Kiểm tra không cộng, ms: 0.800
SELF_TEST=PASS
```

Bảng giữa phần xuất có tám dòng; `111` có trung vị 18,200 ms và p95 gộp 18,550 ms. Thứ tự cột và đường viền `console.table` có thể khác tùy phiên bản Node.js nhưng các giá trị phải như trên.

### 7.2. Đọc chương trình mà không tự lừa mình

Offset giữa các lượt trong dữ liệu tổng hợp giống nhau cho mọi cấu hình. Vì vậy phép trừ ghép cặp loại chính xác offset đó và cho mức giảm giống nhau giữa ba lượt. Đây là cấu trúc cố ý để kiểm tra phép tính, **không phải bằng chứng rằng phép đo GPU thật không có nhiễu**.

Với dữ liệu bất kỳ, trung vị của các chênh lệch ghép cặp không bắt buộc bằng hiệu hai trung vị. Tương tự, tổng các trung vị chênh lệch của từng bước không luôn bằng trung vị chênh lệch đầu-cuối. Đẳng thức cộng theo chuỗi luôn đúng khi trừ cùng các giá trị tại từng lượt; nếu tổng hợp bằng trung vị, phải giữ và báo rõ quy tắc tổng hợp. Các đẳng thức trong test ở đây đúng cho dữ liệu tổng hợp đã xây dựng, không phải định luật chung của trung vị.

`minDelta` và `maxDelta` trong hàm `compare` chỉ là biên nhỏ nhất/lớn nhất của ba chênh lệch đã quan sát. Chúng không phải khoảng tin cậy. Với dữ liệu thật, hãy xem từng lượt, độ trôi và biểu đồ frame time; ba lượt chưa đủ để biến một chênh lệch nhỏ thành kết luận chắc chắn.

p95 gộp không đồng nghĩa với trung vị của ba p95 hoặc p95 của các trung vị lượt; các cách tính có thể cho kết quả khác nhau. Phải ghi quy ước. Khi mỗi lượt có độ dài khác nhau, p95 gộp đặt trọng số theo số frame; vì thế chương trình dùng trung vị của trung vị lượt cho chỉ số trung tâm, còn p95 gộp chỉ là chỉ số mô tả bổ sung.

Một frame cực chậm nhưng `valid=true` vẫn nằm trong dữ liệu. Trung vị có thể ít đổi nhưng p95 hoặc timeline sẽ cho thấy vấn đề nếu số spike đủ nhiều. Với các sự kiện rất hiếm, còn cần thời lượng đo dài hơn và báo phân bố/đỉnh theo tình huống, không chỉ một percentile.

**Vì sao chọn thiết kế này:**

| Quyết định | Lý do và điều thiết kế không tự chứng minh |
|---|---|
| Giữ cấu hình dưới dạng chuỗi ba bit | Không mất số 0 đầu và không đảo ý nghĩa S/T/P khi ghép dữ liệu; tên đúng vẫn cần công tắc đúng. |
| Tách `warmup`, `valid` và `invalidReason` | Một mẫu không dùng có lý do truy vết; không biến dữ liệu thiếu thành GPU nhanh giả tạo. |
| Ghép chênh lệch theo `run` và tổng hợp từng lượt | Tránh chọn hai cực có lợi, giữ trọng số lượt rõ ràng; lịch ghép cặp vẫn phải được thiết kế trước. |
| Kiểm tra đủ tám cấu hình và các nhánh lỗi | Không xếp hạng khi thiếu lượt hoặc khóa bản ghi trùng; một phép thử chỉ bốn cấu hình cần bộ phân tích riêng, không nới lỏng âm thầm hợp đồng mã này. |

**Nhánh ngoại lệ:** thiếu mẫu/lượt, khóa trùng, giá trị GPU âm hoặc lý do timer lỗi rỗng đều làm chương trình dừng với lỗi có nghĩa. Ngược lại, một frame 100 ms có `valid=true` vẫn được giữ: tốc độ chậm không phải bằng chứng dữ liệu hỏng. Đầu vào đúng cấu trúc nhưng sai đơn vị vẫn có thể lọt qua, nên không được coi kiểm tra mã là xác minh toàn bộ quy trình đo.

### 7.3. Thay bằng dữ liệu thật

Giữ nguyên các quy tắc kiểm tra, nhưng thay nguồn dữ liệu và cấu hình phân tích:

1. Chỉ ghép các capture có cùng phiếu cấu hình cố định. Chương trình mẫu không tự kiểm chứng GPU, driver, ảnh hoặc pass; việc đó thuộc khâu thu và xác nhận metadata.
2. Đổi `RUNS` và ngưỡng mẫu theo thiết kế đã chốt. Không giữ `MIN_VALID=5` cho tiện nếu thí nghiệm đã yêu cầu 240 frame hợp lệ.
3. Ánh xạ kết quả timer về đúng config và frame đã phát lệnh, không gắn với config ở thời điểm đọc kết quả trễ.
4. Dùng `null` và cờ lỗi khi phép đo bị vô hiệu, không dùng `0 ms`.
5. Giữ raw data, lý do loại, lịch thứ tự và ảnh/capture. Xuất báo cáo từ raw data để người khác kiểm tra lại được.
6. Nếu có baseline trước/sau một biến thể, xác định quy tắc ghép cặp hoặc nội suy đã chọn; không tùy chọn baseline nào có lợi nhất sau khi thấy kết quả.

Chương trình hiện chỉ nhận đúng tám cấu hình và ba lượt, nhằm phát hiện thiếu dữ liệu trong bài thực hành. Nó không phải công cụ nhập mọi định dạng profiler và không tự suy luận quan hệ nhân quả từ một tệp CSV bất kỳ.

## 8. Từ kết quả đo sang một tối ưu có thể giao cho người chơi

### 8.1. Ưu tiên không đồng nghĩa với xóa bỏ

Với ví dụ 18,2 ms, bỏ hậu kỳ giảm 4,1 ms, tương đương khoảng 22,5% thời gian GPU baseline. Đây là ứng viên điều tra trước nếu chi phí và tác động hình ảnh phù hợp. Không cần mặc định bỏ hết hậu kỳ.

Có thể đi theo chuỗi công việc nhỏ:

1. Giữ baseline gốc làm mốc.
2. Đo riêng từng hiệu ứng trong nhóm P nếu có thể cô lập.
3. Thử một biến thể, chẳng hạn giảm độ phân giải chuỗi bloom hoặc số mức xử lý.
4. So ảnh ở cùng cảnh, kiểm tra độ rõ mục tiêu, phản hồi va chạm và khả năng đọc giao diện.
5. Đo lại cả GPU frame và pass liên quan, kể cả ở cảnh khác.
6. Chỉ nhận thay đổi sau khi đạt điều kiện hiệu năng lẫn chất lượng đã chốt.

Nếu bóng là mục tiêu, thử giảm số nguồn sáng tạo bóng, khoảng cách, độ phân giải hoặc tần suất cập nhật theo khả năng pipeline. Nếu transparent là mục tiêu, xem vùng phủ màn hình, số lớp, mesh hạt, mức phức tạp shader và nhu cầu sao chép ảnh. Mỗi đề xuất là giả thuyết cần đo, không phải cam kết tiết kiệm một số mili giây cố định.

### 8.2. Không hy sinh thông tin gameplay một cách mù quáng

Một vệt sáng báo tương tác, bóng tiếp xúc giúp nhận biết khoảng cách hoặc màn khói là tín hiệu luật chơi. Bỏ chúng có thể khiến người chơi hiểu sai trạng thái dù benchmark nhanh hơn.

Tách hai quyết định:

- **Chẩn đoán:** bỏ cả nhóm để tìm nơi cần điều tra, chấp nhận ảnh tạm thời khác rõ rệt.
- **Thiết kế sản phẩm:** giữ thông tin quan trọng bằng cách triển khai rẻ hơn, chất lượng thích ứng hoặc preset được kiểm chứng.

Một preset thấp vẫn cần truyền đạt trạng thái tương tự preset cao. Nếu khói là vật cản tầm nhìn trong luật chơi, không thể đơn giản bỏ hẳn trên máy yếu mà bỏ qua tính công bằng. Có thể cần một biểu diễn khác đủ rẻ nhưng che khuất tương đương; đó là bài toán thiết kế phải thử nghiệm riêng.

### 8.3. Xác nhận ở nhiều cảnh và trạng thái nhiệt

Chọn một bộ tình huống có chủ đích:

| Tình huống | Điều muốn phát hiện |
|---|---|
| Góc nhìn có nhiều vật tạo bóng | Chi phí shadow map và sự thay đổi theo vùng nhìn |
| Nhiều lớp hạt/kính phủ camera | Tải fragment, blending và ảnh hưởng vùng phủ |
| Cảnh sáng với bloom rõ | Chi phí chuỗi P và chất lượng khi giảm tham số |
| Cảnh tối, chuyển camera | Lỗi history, thích nghi phơi sáng hoặc méo chất lượng |
| Đoạn chơi dài trên thiết bị đích | Trôi hiệu năng, nhiệt và giới hạn nguồn |
| Cảnh CPU bận | Kiểm tra mức giảm GPU có thay đổi nút thắt thực tế không |

Đoạn tải nặng nhất không nhất thiết là cảnh có nhiều tam giác nhất. Camera, vùng phủ transparent, số đèn và độ phân giải có thể quyết định khác. Ghi ID của mỗi tình huống để một thành viên khác tái hiện được.

### 8.4. Cách viết kết luận có giới hạn đúng

Kết luận tốt:

> Trong cảnh A, build B, API C, ở render size cố định, bỏ nhóm P giảm trung vị chênh lệch ghép cặp 4,1 ms trong bộ dữ liệu này. Capture xác nhận các pass đã định danh biến mất. Đây là ưu tiên điều tra, chưa phải preset phát hành. Cần đo lại biến thể bloom giảm chất lượng và kiểm tra hình ảnh ở các cảnh A/B/C.

Kết luận yếu:

> Hậu kỳ tốn 4,1 ms trên mọi máy; cộng với bóng và trong suốt sẽ tiết kiệm 10,1 ms; cứ tắt là đạt 120 FPS.

Câu yếu bỏ qua điều kiện chạy, tương tác, ngân sách CPU, giới hạn nhịp hiển thị và chất lượng. Chỉ một con số đúng trong bảng không cứu được kết luận sai phạm vi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tắt bóng rồi chỉ nhìn FPS, thấy gần như không đổi | Có thể đang CPU-bound, nhóm bóng nhỏ hoặc công tắc chưa bỏ pass; dễ tối ưu nhầm nơi | Thu GPU ms và CPU active time, chụp cùng tick để xác minh shadow pass; giữ kết luận “chưa thấy tác động” nếu chênh lệch nằm trong nhiễu. |
| Đặt alpha của khói bằng 0 rồi gọi là bỏ transparent | Draw/shader có thể vẫn chạy; ảnh trống không đồng nghĩa hết chi phí | Loại riêng draw của nhóm renderer đã liệt kê, giữ cập nhật hạt, xác nhận draw biến mất trong capture. |
| Dùng frame đầu sau khi đổi hậu kỳ làm số đo steady-state | Biên dịch, tạo tài nguyên hoặc reset history lẫn vào khoảng đo; phóng đại chi phí vận hành | Tách báo cáo chuyển trạng thái; warm-up riêng từng cấu hình rồi thu lại khoảng ổn định. |
| Chạy baseline lúc máy mát và mọi biến thể lúc máy nóng | Trôi nhiệt/tác vụ nền làm điều kiện không tương đương; thứ tự lấn át tác động công tắc | Lưu trạng thái nguồn/nhiệt, đảo/cân bằng lịch giữa các lượt, thêm baseline quay lại; nếu lệch ngưỡng đã chốt thì thu lại cả khối. |
| Để số pixel thay đổi giữa các biến thể | Dynamic resolution/adaptive quality đổi lượng công việc; không còn cô lập S/T/P | Khóa render size/scale và chất lượng, lưu kích thước thực của từng khoảng; hủy và đo lại cặp khác kích thước. |
| Cộng ba mức giảm độc lập để dự báo tắt tất cả | Nhóm có tương tác hoặc phép đo khác điều kiện; dự báo nhanh hơn thực tế | Đo thêm `000`, kiểm tra tám tổ hợp khi cần và báo sai khác tính cộng; phân biệt rõ từng chênh lệch có baseline nào. |
| Ghi timer lỗi thành 0 rồi tính thống kê | Mẫu thiếu bị biến thành mẫu cực nhanh; biến thể nhiều lỗi được lợi sai | Ghi `valid=false`, lý do lỗi và giá trị thiếu; loại theo quy tắc đã định, báo số loại và thu lại nếu không đủ mẫu. |
| Hứa FPS tăng ngay khi marker GPU giảm | CPU, cap/VSync hoặc chờ đồng bộ còn giới hạn nhịp; đánh đồng timing pass với trải nghiệm | Đối chiếu timeline, toàn khung GPU và FPS thật; chỉ hứa cải thiện nhịp sau phép đo tương ứng. |
| Tắt nút hậu kỳ camera chính nhưng capture vẫn có pass mục tiêu | Camera phụ/renderer khác/tính năng tùy chỉnh còn thực thi; phạm vi P bị ghi sai | Liệt kê camera/target liên quan, tìm chủ sở hữu pass rồi sửa công tắc cho đúng hợp đồng trước khi thu tiếp. |
| Xóa bóng/khói báo trạng thái để benchmark đẹp | Bỏ mất thông tin gameplay hoặc thay luật quan sát; preset nhanh hơn nhưng khó chơi | Dùng biểu diễn thay thế giữ cùng thông tin, so ảnh và thử gameplay ở nhiều cảnh; không chấp nhận thay đổi làm mất tín hiệu đã quy định. |

Không coi “không thấy cải thiện” là thí nghiệm vô ích. Nếu công tắc đã được xác minh và dữ liệu ổn định, kết quả ấy giúp loại một giả thuyết và tránh tối ưu nhầm nơi.

## Bài thực hành

Hãy giải trước khi mở phần đối chiếu. Các số dưới đây đều là giả định và độc lập với dữ liệu của chương trình.

### Bài 1. Hai kiểu tắt, hai cách diễn giải

Bạn thu được trung vị GPU:

- `111 = 21,5 ms`.
- `011 = 17,2 ms`.
- `101 = 20,4 ms`.
- `110 = 15,7 ms`.
- `001 = 16,4 ms`.
- `000 = 11,5 ms`.

Tính mức giảm độc lập của S/T/P; mức giảm theo chuỗi `111 → 011 → 001 → 000`; tổng giảm cả ba; và sai khác nếu cộng ba mức giảm độc lập. Nhóm nào nên điều tra trước theo tiêu chí chỉ xét mức giảm độc lập? Chưa thể kết luận điều gì về bản phát hành?

### Bài 2. Nhận diện phép đo bị nhiễu điều kiện

Một người thu baseline ở 1920×1080, `011` ở render scale 0,8 và `101` ở render scale 1,0. Người ấy báo tắt bóng tiết kiệm nhiều nhất. Ngoài ra, `101` tắt cả hệ thống khói, gồm cập nhật CPU, còn công tắc `110` chỉ đặt bloom intensity bằng 0.

Liệt kê ít nhất ba điều phải xác minh hoặc đo lại. Có được sửa số GPU bằng cách chia đơn giản cho tỷ lệ pixel để cứu phép so sánh không? Vì sao?

### Bài 3. Ghép cặp giữa các lượt

Ba lượt baseline có trung vị `[18,0; 18,4; 18,8] ms`. Ba lượt biến thể tương ứng có trung vị `[17,7; 18,0; 18,4] ms`. Tính ba chênh lệch ghép cặp và trung vị của chúng.

Một người thay cách tính bằng “baseline lớn nhất trừ biến thể nhỏ nhất”. Cách đó ra bao nhiêu và sai ở đâu? Nếu thấy baseline trôi dần, bạn sẽ bổ sung kiểm tra gì trước khi gọi đây là cải thiện chắc chắn?

### Bài 4. GPU nhanh hơn nhưng FPS đứng yên

CPU hữu ích khoảng 22 ms, GPU baseline 18 ms. Bỏ transparent làm GPU còn 14 ms. Trong mô hình đơn giản bỏ qua chờ trình chiếu, dự đoán nhịp khung hình do thành phần nào giới hạn trước và sau thay đổi. Nêu một lợi ích tiềm năng vẫn có thể có và một điều tuyệt đối không được hứa từ dữ kiện này.

### Bài 5. Kiểm thử chương trình phân tích

Đầu vào là `rows = syntheticRecords()` với 192 bản ghi và 120 mẫu được nhận; mỗi tình huống dưới đây bắt đầu từ một bản sao độc lập của mảng ấy. Đầu ra cần nộp là bảng năm ca gồm thay đổi, kết quả nhận/từ chối, số mẫu khi có và lý do. Không sửa raw data gốc:

1. Xóa một lượt của cấu hình `000`: chương trình phải dừng thay vì xếp hạng.
2. Thêm một bản ghi trùng khóa: chương trình phải báo lỗi.
3. Thêm `{ config: '111', run: 1, frame: 8, gpuMs: 100, warmup: false, valid: true, invalidReason: '' }`: xác nhận mẫu không bị tự loại và số `accepted` tăng đúng.
4. Thử một giá trị GPU âm có `valid=true`: xác nhận dữ liệu bị từ chối.
5. Thử toàn bộ GPU ms được ghi bằng nanosecond nhưng metadata vẫn ghi ms: giải thích vì sao kiểm tra cấu trúc hiện tại chưa đủ phát hiện lỗi đơn vị và cần kiểm soát gì ở khâu nhập.

### Bài 6. Thiết kế phép đo có thể bàn giao

Dữ kiện tình huống độc lập: build `Garden-B42`, thiết bị đích ký hiệu D có GPU timer được hỗ trợ, render size cố định 1920×1080, camera replay seed 23 ở tick 600–899. Nhóm S là bóng động của một đèn chính; T là 12 kính trang trí và 400 hạt trang trí (mô phỏng vẫn chạy); P là bloom và vignette, giữ tone mapping. Mục tiêu sản phẩm là 60 FPS; các dấu hiệu vùng tương tác phải còn đọc được. GPU/API/driver cụ thể của D chưa được cung cấp nên cần đánh dấu là thông tin phải ghi trước khi chạy, không tự bịa.

Thiết kế đã chốt 120 frame warm-up trước đoạn thu (chẳng hạn tick 480–599), sau đó phát một frame thử cho mỗi tick 600–899 trong chế độ replay xác định để các cấu hình nhìn cùng trạng thái. Mỗi khoảng có 300 tick thu và phải còn tối thiểu 240 mẫu hợp lệ, ba lượt; không tự kéo dài sang đoạn gameplay khác để bù mẫu. Nếu baseline quay lại lệch quá 5% so với baseline đầu cùng lượt thì khối đó không dùng để kết luận trước khi điều tra; 5% là quy tắc của tình huống này, không phải chuẩn chung.

Viết phiếu một trang gồm: danh sách điều kiện cố định, hợp đồng S/T/P, cách chọn cùng đoạn replay, lịch thứ tự có bốn cấu hình tối thiểu `111/011/101/110` và baseline quay lại trong mỗi lượt, lý do loại mẫu, cách lưu raw data, cách xử lý thiếu mẫu/trôi baseline và tiêu chí kiểm tra hình ảnh. Đầu ra phải cho người khác thu lại được, kèm ít nhất một điều kiện từ chối thay đổi dù GPU nhanh hơn. Không ghi “tắt hiệu ứng” mà không định nghĩa pass hoặc nhóm đối tượng cần bỏ. Bộ dữ liệu chỉ bốn cấu hình này được phân tích theo thiết kế riêng; không nộp trực tiếp cho mã mục 7 vốn đòi đủ tám cấu hình.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Gợi ý bài 1: các phép trừ và giới hạn kết luận</summary>

Bỏ riêng S/T/P cho `4,3 / 1,1 / 5,8 ms`. Chuỗi cho `4,3 / 0,8 / 4,9 ms`, tổng `10,0 ms`, đúng bằng `21,5 − 11,5`.

Tổng mức giảm độc lập là `11,2 ms`, lớn hơn giảm thực tế khi bỏ cả ba `1,2 ms`. Không dự báo `000 = 10,3 ms` bằng cách lấy 21,5 trừ 11,2. Theo tiêu chí mức giảm riêng, nhóm P là ứng viên điều tra đầu tiên.

Chưa biết mức nhiễu, pass có tắt đúng hay không, CPU, chất lượng hình ảnh và hiệu quả trên cảnh khác. Không thể cam kết preset phát hành hoặc FPS chỉ từ sáu trung vị này.

</details>

<details>
<summary>Gợi ý bài 2: sửa thiết kế trước khi sửa phép tính</summary>

Phải khóa cùng render size và kiểm tra dynamic resolution. Phải tách việc bỏ render khói khỏi việc dừng cập nhật CPU nếu mục tiêu là cô lập GPU. Phải xác nhận bloom intensity 0 thực sự bỏ pass nào; đồng thời kiểm tra có hiệu ứng hậu kỳ khác còn hoạt động hay không.

Không cứu bằng một phép chia pixel chung: toàn bộ frame gồm những phần không tỷ lệ tuyến tính với pixel, như shadow map kích thước riêng, hình học, chi phí thiết lập, bộ nhớ và ranh giới pass. Đo lại dưới cùng điều kiện đáng tin hơn một phép chuẩn hóa không có mô hình được kiểm chứng.

</details>

<details>
<summary>Gợi ý bài 3: đừng ghép hai cực có lợi nhất</summary>

Các chênh lệch đúng là `[0,3; 0,4; 0,4] ms`, trung vị `0,4 ms`. Lấy `18,8 − 17,7` ra `1,1 ms` nhưng ghép hai lượt ở điều kiện khác, thổi phồng mức giảm.

Cần xem trạng thái nhiệt, thứ tự chạy, baseline đầu/cuối và các khoảng thời gian tương ứng. Có thể thu lại các khối A-B-B-A hoặc lịch cân bằng và nhiều lượt hơn. Các frame trong cùng lượt có tương quan; hàng nghìn frame không tự thay thế được việc lặp lại ở điều kiện kiểm soát.

</details>

<details>
<summary>Gợi ý bài 4: thay đổi nút thắt và lợi ích chưa được đo</summary>

Mô hình `max(CPU, GPU)` cho khoảng 22 ms cả trước lẫn sau, do CPU giới hạn. Tần suất tương đương khoảng `1000/22 ≈ 45,5` khung hình/giây trong mô hình ấy; FPS thực tế còn phụ thuộc trình chiếu và các chi tiết chưa có.

GPU nhẹ hơn có thể tạo dự phòng tải hoặc giảm mức tiêu thụ năng lượng trong một số chính sách thiết bị, nhưng muốn nói đã tiết kiệm điện cần đo điện/năng lượng thật. Không hứa đã tăng FPS chỉ vì GPU giảm 4 ms.

</details>

<details>
<summary>Gợi ý bài 5: kiểm tra đầu vào không thay thế được metadata</summary>

Các tình huống thiếu lượt, trùng khóa, giá trị âm đã có test từ chối trong chương trình. Frame chậm hợp lệ phải làm tăng số mẫu và có thể đổi percentile, không được tự biến thành mẫu lỗi.

Lỗi đơn vị có thể vẫn là số dương hữu hạn, nên lọt kiểm tra cấu trúc. Cần quy định đơn vị ở giao diện nhập, chuyển đổi tại một điểm duy nhất, lưu nguồn timer và kiểm tra một trường hợp chuẩn. Thêm kiểm tra quy mô bất thường có ích để cảnh báo nhưng không được âm thầm đổi đơn vị theo suy đoán.

Nếu muốn kiểm chứng frame chậm được giữ, gọi `analyze` trên một mảng mới có thêm bản ghi `config: '111', run: 1, frame: 8, gpuMs: 100, warmup: false, valid: true, invalidReason: ''`; số `accepted` phải tăng từ 120 lên 121. Chưa chắc p95 thay đổi cùng mức với giá trị cực đại.

</details>

<details>
<summary>Gợi ý bài 6: tiêu chí đạt là có thể chạy lại, không phải có một số đẹp</summary>

Phiếu khóa build `Garden-B42`, D, 1920×1080, seed 23 và tick 600–899; ghi API/GPU/driver thực trước khi chạy. S bỏ cả tạo và nhận bóng động của đèn chính theo hợp đồng; T bỏ draw của 12 kính/400 hạt nhưng không dừng mô phỏng; P bỏ bloom/vignette, giữ tone mapping. Capture phải xác nhận pass/draw đúng nhóm biến mất và các điều kiện còn lại không đổi.

Một lịch có thể dùng: lượt 1 `111 → 011 → 101 → 110 → 111 kiểm tra`; lượt 2 đảo thứ tự biến thể `111 → 110 → 101 → 011 → 111 kiểm tra`; lượt 3 `111 → 101 → 011 → 110 → 111 kiểm tra`. Đây là lịch ví dụ có ghi lại, chưa phải mọi phép cân bằng thứ tự đều đã được thỏa mãn. Mỗi khoảng có 120 frame warm-up trước tick 600, rồi một frame cho mỗi tick 600–899 và ít nhất 240 mẫu hợp lệ; gắn mẫu với đúng tick/config lúc phát lệnh. Lượt chạy nhanh hơn không được tự đổi đoạn gameplay được so sánh.

Baseline quay lại được lưu dưới nhãn checkpoint riêng để kiểm tra trôi, không trộn tùy tiện vào baseline chính hay tạo khóa trùng. Nếu lệch quá 5%, điều tra nhiệt/nguồn/tác vụ nền rồi thu lại cả khối theo quy tắc; nếu timer disjoint, loại kèm lý do, không thay bằng 0; nếu còn dưới 240 mẫu hợp lệ thì thu lại nguyên khoảng theo cùng replay. Giữ các frame chậm hợp lệ, raw data, lịch chạy và capture. Nếu không đủ mẫu hoặc thiếu metadata quan trọng thì báo chưa đủ bằng chứng, không xếp hạng.

Tiêu chí từ chối: làm mất dấu hiệu vùng tương tác, gây nhấp nháy khi camera di chuyển hoặc làm biến đổi thông tin quan sát giữa preset. 60 FPS tương ứng khoảng 16,67 ms danh nghĩa, nhưng GPU dưới mốc đó chưa chứng minh CPU và trình chiếu đã đạt mục tiêu. Nếu công cụ không cung cấp GPU timing hợp lệ ở lúc chạy, kết quả đúng là báo giới hạn và chọn công cụ/thiết bị phù hợp, không nộp thời gian CPU dưới nhãn GPU.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thời gian CPU bao quanh lời gọi render không chứng minh GPU đã hoàn thành công việc của khung đó?
2. Khi chỉ cần ưu tiên điều tra từ baseline, có bắt buộc đo đủ tám tổ hợp ngay không? Khi nào tám tổ hợp hữu ích?
3. Vì sao marker của một pass và mức giảm toàn khung khi bỏ pass không nhất thiết bằng nhau?
4. Timer trả kết quả sau vài frame: phải gắn mẫu với cấu hình lúc phát query hay cấu hình lúc đọc kết quả? Sai lựa chọn gây vấn đề gì?
5. Một mẫu 100 ms nhưng timer hợp lệ khác mẫu disjoint như thế nào trong thống kê?
6. Nếu `T_baseline − T_variant < 0`, có được đổi dấu hoặc loại lượt ấy để báo “tiết kiệm” không? Cần kiểm tra gì?
7. Không có GPU timing được hỗ trợ, nhưng có frame capture và FPS: kết luận nào vẫn làm được, kết luận nào chưa làm được?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Lời gọi CPU có thể chỉ gửi lệnh vào hàng đợi; GPU thực thi bất đồng bộ. Cần GPU timer/profiler hợp lệ thay vì đổi tên thời gian gửi lệnh thành thời gian GPU.
2. Không: `111/011/101/110` đủ cho ba phép bỏ riêng theo ngữ cảnh baseline. Tám tổ hợp giúp khảo sát tương tác và cấu hình rút gọn; đó là thiết kế đầy đủ mà chương trình mục 7 yêu cầu, không phải điều kiện tối thiểu của mọi thí nghiệm.
3. Bỏ pass có thể đổi tài nguyên dùng chung, cách gộp pass, lịch thực thi hoặc nút thắt. Vì vậy timing bên trong một khung và chênh lệch giữa hai cấu hình là hai phép quan sát khác nhau, cần báo riêng.
4. Gắn với config/frame lúc phát query bằng metadata lưu cùng query. Gắn theo lúc đọc có thể đưa thời gian của baseline vào biến thể mới, làm sai toàn bộ phép so sánh dù giá trị số hợp lệ.
5. Mẫu chậm hợp lệ là hiện tượng hiệu năng cần giữ và điều tra; disjoint là phép đo không đáng tin, phải loại kèm lý do. Nếu loại chỉ vì chậm, báo cáo bị thiên lệch và che mất spike thật.
6. Không đổi dấu hay chọn lọc sau khi xem kết quả. Biến thể có thể chậm hơn hoặc nhiễu/điều kiện trôi; kiểm tra công tắc, baseline quay lại, từng lượt và độ ổn định rồi báo kết quả có dấu trong đúng phạm vi.
7. Capture có thể xác nhận pass/draw nào biến mất, FPS mô tả nhịp hiển thị trong điều kiện đã ghi. Chưa định lượng được “nhóm này giảm X ms GPU”; cần nguồn timing GPU hợp lệ, không lấp chỗ thiếu bằng suy luận từ ảnh hay FPS.

</details>

## Checklist nghiệm thu

### Trước khi thu

- [ ] Baseline, phạm vi S/T/P và thứ tự bit đã viết rõ.
- [ ] Cùng build, thiết bị, API, camera/replay, độ phân giải và chính sách nguồn.
- [ ] Dynamic resolution và chất lượng tự thích ứng được khóa hoặc tách thành thí nghiệm khác.
- [ ] Công cụ thực sự cung cấp GPU timing trên cấu hình này.
- [ ] Đã có quy tắc warm-up, mẫu lỗi, số mẫu, số lượt và lịch thứ tự.

### Trong và sau khi thu

- [ ] Có capture xác minh pass/draw đúng nhóm đã biến mất, không chỉ ảnh đổi.
- [ ] GPU timer trễ được gắn đúng config/frame gốc.
- [ ] Không dùng 0 thay mẫu thiếu; không loại frame chậm chỉ vì chậm.
- [ ] Báo số mẫu hợp lệ, số warm-up và số mẫu lỗi.
- [ ] Có baseline quay lại để kiểm tra trôi điều kiện.
- [ ] Dùng chênh lệch ghép cặp theo thiết kế, không chọn hai cực có lợi.
- [ ] Phân biệt bỏ riêng từ baseline với chuỗi tắt nối tiếp.
- [ ] Không cộng ba mức giảm như các khoản độc lập nếu chưa kiểm tra.
- [ ] Không gọi chênh lệch GPU là cải thiện FPS khi chưa xem CPU và trình chiếu.
- [ ] Thay đổi cuối đã qua so ảnh, thử gameplay và đo lại ở nhiều cảnh.

**Điểm chốt:** tắt một nhóm để chẩn đoán, xác minh công việc đã bỏ bằng capture, rồi đo thời gian GPU ở điều kiện cố định. Kết luận hữu ích nhất không phải “tắt hết cho nhanh”, mà là biết chính xác khoản nào đáng cải thiện, trong bối cảnh nào và với mức đánh đổi chất lượng nào.

## Tài liệu tham khảo

Các nguồn sau giải thích công cụ hoặc cơ chế; chúng không xác nhận các số liệu tổng hợp trong bài. Khi thực hành, chọn đúng tài liệu theo phiên bản engine, API và thiết bị của dự án.

1. [Khronos: EXT_disjoint_timer_query_webgl2](https://registry.khronos.org/webgl/extensions/EXT_disjoint_timer_query_webgl2/) để hiểu kết quả timer, tính khả dụng và trạng thái disjoint trong WebGL 2.
2. [Unity: GPU Usage Profiler module](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/graphics-performance-profiling/profile-rendering/profiler-gpu) để kiểm tra ý nghĩa GPU timing và khả năng hỗ trợ của tổ hợp nền tảng/API.
3. [Unity 6.0: Configure for better performance in URP](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/introduction/configure-for-better-performance) để xem các nhóm thiết lập ảnh hưởng công việc dựng hình.
4. [Unity 6.0: Introduction to performance in URP](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/in-urp/understand-performance/understand-performance) để đặt GPU trong bối cảnh CPU và bộ nhớ.
5. [Android Developers: Materials and Shaders](https://developer.android.com/games/optimize/materials?hl=en) để đọc về chi phí vật liệu và các lớp trong suốt.
6. [Vulkan Guide: Tile Based Rendering Best Practices](https://docs.vulkan.org/guide/latest/tile_based_rendering_best_practices.html) để hiểu tác động của render pass và attachment trên GPU dạng tile.
7. [Meta: Using RenderDoc with Browser](https://developers.meta.com/vr/documentation/web/webxr-perf-renderdoc/) để đọc giới hạn diễn giải timing trong replay và cách đối chiếu sự kiện.
8. [Unity: Highlights Profiler module](https://docs.unity.cn/Documentation/Manual/ProfilerHighlights.html) để phân biệt ngân sách CPU/GPU trong pipeline khung hình.
