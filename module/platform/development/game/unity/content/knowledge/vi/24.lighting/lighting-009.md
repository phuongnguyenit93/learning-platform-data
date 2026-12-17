# Cân bằng chất lượng, thời gian bake, bộ nhớ và chi phí runtime của ánh sáng trong Unity

## 1. Bài toán: đẹp ở Editor chưa chắc chạy tốt trên máy người chơi

Một cảnh hang động có 30 ngọn đuốc, tường đá nhận bóng mềm và nhân vật di chuyển qua các vùng sáng tối. Nếu để tất cả đuốc là **Realtime Light có shadow**, cảnh có thể đẹp nhưng GPU chịu thêm công việc mỗi frame. Nếu đổi toàn bộ sang **Baked**, chi phí đổ bóng realtime giảm nhưng build chứa nhiều lightmap hơn, bake kéo dài và ngọn đuốc không thể di chuyển hay thay đổi hiệu ứng ánh sáng đã được tính sẵn như một đèn realtime.

Bài thuộc chương **Ánh sáng** trong module **GAME_UNITY**: thiết kế scene, GameObject và prefab, cấu hình Light/Renderer, tích hợp animation và vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là **định lượng sự đánh đổi** giữa chất lượng hình ảnh, thời gian tạo dữ liệu, bộ nhớ và chi phí runtime thay vì tăng mọi thiết lập lên mức cao nhất.

Sau bài học, bạn có thể:

- Chọn giữa **Baked, Mixed và Realtime** theo tính chất môi trường và tương tác gameplay.
- Ước lượng tác động của **Lightmap Resolution**, kích thước atlas, Directional Mode, UV và compression.
- Điều chỉnh số mẫu/bounce và backend light baker để giảm thời gian bake mà không làm mất các chi tiết quan trọng.
- Kết hợp **Light Probes**, **Adaptive Probe Volumes (APV)** và **Reflection Probes** cho vật thể động, vật liệu phản chiếu.
- Giảm chi phí shadow map, additional lights, cascade, shadow distance trong **URP** theo ngân sách của máy đích.
- Sử dụng công cụ C# chỉ đọc để ghi nhận lightmap, memory estimate và phân loại đèn, sau đó thực hiện so sánh A/B có cùng điều kiện.

**Phạm vi:** Ví dụ ưu tiên Unity 6 và Universal Render Pipeline (URP), có nêu sự khác biệt giữa phiên bản. Các thuật ngữ **bake**, **runtime** và **VRAM** không thể thay thế cho nhau: chạy bake trong Editor sử dụng tài nguyên máy phát triển, còn bản build sử dụng dữ liệu baked trên thiết bị người chơi.

## 2. Bốn ngân sách phải đo riêng

| Ngân sách | Câu hỏi | Chỉ số cần ghi | Có thể đánh đổi |
| --- | --- | --- | --- |
| **Chất lượng hình ảnh** | Bóng có sắc, có vệt sáng, vùng tối có bệt hoặc lộ seam? | Ảnh cùng camera/exposure, tiêu chí nhìn gần/xa | Tăng samples, độ phân giải hoặc hỗ trợ realtime có chọn lọc |
| **Thời gian bake** | Team có thể sửa scene và chờ bao lâu mỗi lần? | Phút/giây mỗi bake trên máy cố định, số texel, backend | Hạ samples/bounces, khoanh vùng cần bake, thay backend |
| **Bộ nhớ & dung lượng** | Bao nhiêu lightmap/probe data phải được tải và giữ? | Số atlas, kích thước, định dạng nén, Memory Profiler, build size | Giảm texel density, dùng Non-Directional nơi phù hợp, streaming/probe coverage |
| **Chi phí runtime** | GPU/CPU có giữ được tốc độ frame trên thiết bị đích? | GPU frame time, shadow passes, draw calls, bandwidth, CPU render | Bake thêm chiếu sáng tĩnh, giảm bóng realtime và vùng ảnh hưởng đèn |

**Không tối ưu nhầm ngân sách:** giảm thời gian bake từ 15 phút xuống 5 phút không có nghĩa FPS tốt hơn; giảm số realtime light không bảo đảm tổng RAM giảm nếu bạn thay bằng nhiều lightmap độ phân giải cao. Ngược lại, tăng chất lượng texture lightmap có thể tăng VRAM và bandwidth mà không làm nặng phần tính GI realtime.

Với mục tiêu **60 FPS**, tổng thời gian khung hình lý tưởng là khoảng `1000/60 ≈ 16,67 ms`. Đây là ngân sách cho **toàn bộ frame**, không phải 16,67 ms dành riêng cho lighting. Một hệ thống lighting hợp lý phải chừa thời gian cho geometry, animation, VFX, physics, UI và các hiệu ứng hậu kỳ.

### 2.1. Chi phí phải quy về kết quả mong muốn

Trước mỗi thay đổi, hãy nói rõ “chất lượng” ở đây là gì: viền bóng của nhân vật phải rõ khi đánh nhau, mặt sàn phải đọc được, phản chiếu trên áo giáp phải ổn định hay hang phải có ánh sáng hắt chân thực? Không cần tăng texel density của **mặt sau tòa nhà** khi người chơi không bao giờ thấy nó.

Một bảng ưu tiên minh họa:

| Khu vực | Mức quan trọng thị giác | Chính sách |
| --- | --- | --- |
| Nền phòng, tường tĩnh ở xa | Thấp–trung bình | Baked, texel density thấp, ít chi tiết bóng |
| Sàn gần camera, điểm giao chiến | Cao | Lightmap đủ sắc; một nguồn bóng realtime cho nhân vật nếu cần |
| Nhân vật di chuyển | Cao | Probes/APV + đèn realtime quan trọng, không kỳ vọng lightmap tĩnh di chuyển theo |
| Đuốc/đèn tĩnh trang trí | Trung bình | Baked hoặc Mixed tùy yêu cầu bóng động |
| Phép thuật hoặc đèn pin thay đổi | Cao khi kích hoạt | Realtime giới hạn phạm vi, duration và shadow |

## 3. Baked, Mixed và Realtime: chọn đúng vai trò

| Light Mode | Lợi thế | Chi phí/ràng buộc | Tình huống |
| --- | --- | --- | --- |
| **Baked** | Ánh sáng và phần bóng trên đối tượng tĩnh được tính trước; giảm công việc lighting runtime | Chờ bake, lightmap/probe data, không thay đổi kết quả đã bake theo đèn đang di chuyển | Mặt trời của cảnh tĩnh, đèn trang trí cố định |
| **Mixed** | Kết hợp kết quả baked với phần realtime theo **Mixed Lighting Mode** | Vẫn có chi phí realtime, có thể thêm shadowmask/lightmap data, phức tạp hơn | Đèn cố định nhưng cần bóng từ nhân vật di chuyển |
| **Realtime** | Đèn di chuyển/đổi màu, cường độ và chiếu trực tiếp trong runtime | Chi phí per-frame; shadow atlas, culling, shading và overdraw có thể lớn | Đèn pin, cháy nổ, boss spell, ngày-đêm thực sự đổi ánh sáng |

Đây là cách phân loại **đèn**, không phải quy tắc mọi Renderer trong scene chỉ được chọn một loại ánh sáng. Một sàn tĩnh có thể nhận GI baked trong khi nhân vật dùng ánh sáng realtime/probes. **Baked Lights không tự chiếu dynamic GameObject bằng một lightmap dành cho vật thể tĩnh**: muốn nhân vật nhận ánh sáng hắt đã tính sẵn, sử dụng Light Probes/APV hoặc giải pháp chiếu sáng tương đương.

### 3.1. Mixed không có một chế độ cố định cho mọi pipeline

**Mixed** có thể dùng các cơ chế như baked indirect và shadowmask tùy pipeline, lựa chọn thiết lập và phiên bản. Shadowmask thường mang thêm dữ liệu về mức che khuất của các nguồn đèn, thay đổi cách phối hợp bóng static/dynamic theo chế độ.

Khi lựa chọn Mixed, xác minh bằng **Lighting Settings** và tài liệu phiên bản hiện tại:

- Đèn có thật sự cần cập nhật **direct light** trên nhân vật?
- Bóng của static environment đã được bake hay vẫn có shadow pass runtime?
- Có thêm texture **shadowmask** hay không?
- Các chế độ Mixed tương ứng có được URP/target platform hỗ trợ không?

Đừng đánh giá Mixed chỉ qua nhãn trên Light component. Ở một số cấu hình, nó vẫn có phần chi phí gần Realtime; phải profile shadow pass và dung lượng lightmap/shadowmask thực sau bake.

### 3.2. Không dùng Baked cho mọi đèn muốn thay đổi

Khi đèn Baked được làm mờ bằng script sau khi build, **lightmap chứa ánh sáng đã tính sẵn vẫn như cũ**. Bạn có thể tắt một hiệu ứng ánh sáng trực quan nhưng vệt sáng trên tường không biến mất theo nó. Muốn chuyển ngày/đêm, có thể cần nhiều bộ dữ liệu baked, cơ chế blend chiếu sáng được thiết kế riêng hoặc ánh sáng realtime. Mỗi hướng có chi phí build/memory/CPU riêng; đừng chỉ đổi `light.intensity` rồi kỳ vọng dữ liệu baked được cập nhật.

## 4. Lightmap Resolution: mật độ texel là đòn bẩy lớn

Trong **Window → Rendering → Lighting**, Lighting Settings Asset chứa các thiết lập về lightmap, ví dụ **Lightmap Resolution**, **Max Lightmap Size**, **Directional Mode**, samples và compression (tên nhóm có thể khác theo bản Unity).

**Lightmap Resolution** là số texel trên mỗi **world unit** đối với đối tượng có đóng góp lightmap. Nếu giữ nguyên bề mặt và UV:

\[
\text{Số texel chiếm dụng} \propto
\text{diện tích bề mặt}\times
(\text{texel trên unit})^2.
\]

Với một mặt phẳng diện tích **4 m²** được unwrap tương đối đều:

- 10 texel/unit → khoảng `4 × 10² = 400` texel mục tiêu.
- 20 texel/unit → khoảng `4 × 20² = 1600` texel mục tiêu.
- 40 texel/unit → khoảng `4 × 40² = 6400` texel mục tiêu.

**Gấp đôi mật độ có thể tăng số texel khoảng 4 lần.** Thời gian bake, số atlas, bộ nhớ và chất lượng hình ảnh *có xu hướng* tăng theo nhưng **không mặc định đúng hệ số 4** vì UV packing, padding, GPU/CPU backend, số samples, atlas size và diện tích vật thể được chọn.

### 4.1. Global Resolution và Scale in Lightmap

| Thiết lập | Ảnh hưởng | Khi chỉnh |
| --- | --- | --- |
| **Lightmap Resolution** | Mật độ texel cơ bản trên toàn dữ liệu baked của scene | Chọn mức phù hợp máy và phong cách hình ảnh |
| **Scale in Lightmap** trên Renderer phù hợp | Tăng/giảm diện tích UV mà **một Renderer** chiếm trong atlas | Dồn chất lượng vào mặt tiền/sàn quan trọng, giảm ở trần khuất |
| **Max Lightmap Size** | Giới hạn kích thước từng atlas | Giảm size có thể khiến **số atlas tăng**, không tự bảo đảm giảm tổng RAM |
| **Lightmap Padding** | Khoảng cách giữa UV charts trong atlas | Tránh bleed/seam, đổi lại dùng thêm diện tích |
| **Compression** | Định dạng/lựa chọn nén dữ liệu lightmap | Giảm bộ nhớ/đĩa nhưng có thể tạo banding, block artifacts |

Mỗi lần thay đổi, quan sát **Occupied Texels** và **Lightmap Preview/Scene Draw Mode**. Một atlas nhiều vùng trống có thể cần sửa UV charts hoặc packing thay vì tăng resolution lên nữa.

### 4.2. UV2, seam và ánh sáng tràn giữa các đảo

Một mesh có texture UV đẹp chưa chắc có **lightmap UV** tốt. Các chart lightmap cần đủ khoảng cách, không overlap trái phép và ít kéo giãn. Có thể để Unity **Generate Lightmap UVs** khi import model hoặc cung cấp UV riêng từ DCC theo pipeline dự án.

Các lỗi thường gặp:

- Viền sáng tối lạ ở mép tường vì charts sát nhau, padding nhỏ.
- Bóng bị mờ/bệt do ít texel hoặc UV chart bị kéo giãn.
- Mặt trần hoặc mặt khuất chiếm nhiều atlas dù không quan trọng.
- Các mảnh modular tường có seam vì UV và cách bake khác nhau.

Đừng vội tăng sample lên 10 lần nếu nguyên nhân thực sự là **UV hoặc texel density thấp**.

## 5. Lựa chọn Directional/Non-Directional và bộ nhớ texture

Trong lightmapping, **Directional Mode** lưu thêm thông tin hướng ánh sáng chủ đạo để shader hỗ trợ chiếu sáng trên bề mặt có normal map tốt hơn. **Non-Directional** đơn giản hơn, thường cần ít lightmap texture/memory hơn nhưng khả năng diễn đạt chiếu sáng theo normal hạn chế.

Ví dụ số học **giả định, chưa tính mipmaps, compression, shadowmask, alignment hay padding**:

| Dữ liệu | Dung lượng RGBA32 thô |
| --- | ---: |
| Một texture 1024 × 1024 × 4 byte | 4 MiB |
| Một texture 2048 × 2048 × 4 byte | 16 MiB |
| Một texture 4096 × 4096 × 4 byte | 64 MiB |
| Hai lightmap màu 2048² | 32 MiB |
| Hai lightmap màu + hai lightmap hướng 2048² | 64 MiB |

Một chuỗi mipmap đầy đủ tăng dữ liệu thô xấp xỉ **1/3** so với mức 0, nên ví dụ **64 MiB** có thể xấp xỉ **85,3 MiB** nếu cả bốn texture có đầy đủ mipmaps RGBA32. Dung lượng thực tế phụ thuộc **định dạng texture được Unity/platform chọn**, compression, texture streaming, residency và dữ liệu phụ khác.

**Lưu ý:** Không phải cứ chuyển atlas từ 2048 xuống 1024 là tổng RAM giảm bốn lần: nếu do giới hạn size, số atlas tăng từ 2 lên 8, số pixel tổng lại gần như không đổi. Chỉ giảm **số texel thật sự cần thiết** hoặc định dạng/chi phí texture mới giảm bộ nhớ ở mức đáng kể.

### 5.1. Compression và chất lượng

Nén lightmap có thể giảm kích thước trên đĩa và RAM/VRAM tùy cấu hình, nhưng thường dễ lộ block artifacts hoặc banding ở mảng sáng tối mượt. Cần so **ảnh từ thiết bị đích**, không chỉ ánh sáng trong Scene view:

- Mặt tường lớn màu gần đồng nhất có banding không?
- Bóng mềm trên sàn bị bậc/ô vuông không?
- Khi bật normal map, Non-Directional có làm mất thông tin bề mặt quan trọng không?
- GPU đích có hỗ trợ định dạng nén đã chọn, và Unity có phải giải nén sang định dạng tốn hơn khi chạy không?

Nếu asset được nén theo format khác nhau trên Android/iOS/PC, số MB trong Editor **không đại diện** cho VRAM của tất cả bản build.

## 6. Bake nhanh hơn: backend, số mẫu và lặp thiết kế

Tạo một **Lighting Settings Asset** dành cho scene hoặc nhóm scene và giữ lại các bản **Low/Review/Final** theo quy trình team. Không sửa toàn bộ cài đặt cùng lúc rồi mất dấu nguyên nhân hình ảnh khác đi.

### 6.1. Chọn backend theo Unity version và phần cứng

| Backend | Tài nguyên bake | Khi phù hợp |
| --- | --- | --- |
| **Progressive GPU Lightmapper** | GPU/VRAM của máy phát triển, dùng OpenCL trong các bản liên quan | Máy có GPU/VRAM tốt, muốn iterate bake nhanh |
| **Progressive CPU Lightmapper** | CPU/system RAM | Dự án/version cũ hoặc máy hạn chế GPU; **đã được Unity đánh dấu deprecated ở các bản Unity 6 mới** |
| **Unity Compute Light Baker** | GPU/VRAM, Unity Compute/Unified Ray Tracing API | Có trong **các bản Unity 6 mới** hỗ trợ URP/HDRP, lựa chọn thay thế backend cũ |

**Quan trọng về phiên bản:** Unity 6 không phải một phiên bản duy nhất. Trong tài liệu **Unity 6.6**, backend **Unity Compute Light Baker** có thể được chọn tại **Project Settings → Graphics → Light Baker**, và Progressive CPU được thông báo deprecated. Tài liệu **Unity 6.0/6.3** chủ yếu giới thiệu Progressive CPU/GPU. **Không tìm Unity Compute Light Baker trong một bản Editor chưa có tính năng đó.**

Backend GPU có thể nhanh hơn trên một máy nhưng chậm, thiếu VRAM hoặc không được hỗ trợ trên máy khác. Không so bake time giữa hai backend khi đổi đồng thời samples/resolution; hình ảnh cũng có thể khác do phương pháp sampling/denoising.

### 6.2. Các thông số ảnh hưởng thời gian bake

| Thiết lập | Tăng lên thường giúp | Đổi lại |
| --- | --- | --- |
| **Direct Samples** | Bớt noise ở ánh sáng trực tiếp | Thêm phép tính bake |
| **Indirect Samples** | Bớt noise tại vùng nhận ánh sáng hắt | Bake lâu hơn, nhất là nội thất phức tạp |
| **Environment Samples** (khi có) | Bớt nhiễu ánh sáng bầu trời | Tăng bake time |
| **Bounces** | Ánh sáng hắt qua nhiều bề mặt phong phú hơn | Có thêm công việc; lợi ích giảm dần theo scene |
| **Lightmap Resolution** | Bóng và chi tiết GI trên bề mặt tĩnh sắc hơn | Nhiều texel, UV/atlas, bộ nhớ và thời gian |
| **Denoiser / Filtering** | Bớt noise ở cùng mức samples | Có thể làm mờ chi tiết/bóng, phụ thuộc backend |

Tên thông số và phạm vi hỗ trợ thay đổi theo light baker. Không lấy “số samples cao nhất” làm tiêu chí chất lượng. Một pipeline thường dùng:

1. **Preview bake:** resolution thấp, samples vừa đủ xem bố cục ánh sáng.
2. **Review bake:** tăng texel density ở vùng quan trọng, chỉnh UV, ánh sáng và bóng.
3. **Final bake:** chỉ tăng samples/bounces ở mức cần để loại noise trên target quality, sau đó kiểm tra build.

Để so sánh, **ghi thời gian từ lúc bắt đầu Generate Lighting tới khi dữ liệu sẵn sàng**, backend, máy, RAM/VRAM, scene, samples và số texel. Lần đầu có thể có bước import/cache làm số đo khác lần kế tiếp; đo nhiều lượt khi cần.

### 6.3. Đừng tăng samples trước khi xử lý nguyên nhân khác

- Nếu ánh sáng có **seam**: kiểm tra lightmap UV, padding, normals và geometry.
- Nếu bóng chỉ **thiếu độ sắc**: kiểm tra texel density trước khi tăng sample.
- Nếu vùng sáng có **hạt noise**: tăng sample/denoising phù hợp.
- Nếu một tường tối bất thường: kiểm tra Light Mode, GI contribution, normals, exposure và khả năng bị tường khác chắn.
- Nếu ánh sáng hắt chưa đủ: kiểm tra nguồn bounce, vật liệu albedo, bounces và cách light baker mô phỏng scene.

Tối ưu theo **đúng triệu chứng** giúp tránh bake lâu hơn mà kết quả gần như không đổi.

## 7. Light Probes, APV và Reflection Probes: tránh ép mọi vật vào lightmap

Lightmap chủ yếu phục vụ **bề mặt tĩnh**. Nhân vật, quái, cửa động và vật phẩm di chuyển không thể lấy một lightmap đã bake lên tường rồi tự cập nhật theo vị trí mới.

### 7.1. Light Probe Groups và Adaptive Probe Volumes

**Light Probes** lưu thông tin chiếu sáng gián tiếp theo các điểm probe; Renderer động có thể nội suy để nhận ánh sáng môi trường baked phù hợp vị trí. Probe không tạo bóng realtime của nhân vật lên sàn.

**Adaptive Probe Volumes (APV)** trong các pipeline/phiên bản hỗ trợ giúp tạo và quản lý dữ liệu probe theo mật độ hình học, cung cấp giải pháp phù hợp cho không gian lớn. APV có khả năng **streaming dữ liệu probe** theo workflow tương ứng, nhưng không phải “bật APV là RAM bằng 0”: vẫn cần bake, lưu dữ liệu và giữ vùng probe đang được sử dụng.

| Chọn giải pháp | Điểm mạnh | Chi phí/rủi ro |
| --- | --- | --- |
| Light Probe Group thủ công | Đơn giản trong level nhỏ, kiểm soát vị trí probe | Đặt dày thủ công tốn công; nội suy kém nếu bố trí quá thưa |
| APV | Tự phân bổ probe theo không gian và hỗ trợ streaming/bake sets ở phiên bản phù hợp | Thiết lập nhiều hơn, baking/coverage/budget data cần đo |
| Không dùng probe | Ít dữ liệu baked hơn | Nhân vật có thể lệch sáng rõ rệt so với môi trường |

**Thử trong scene:** cho nhân vật đi từ hành lang sáng sang phòng tối; so trước/sau khi thêm probe. Nếu nhân vật vẫn “sáng như ban ngày” trong góc khuất, kiểm tra bố trí probe, lighting settings và realtime light đang ảnh hưởng, không tăng lightmap resolution của sàn để chữa lỗi trên nhân vật.

### 7.2. Reflection Probe cho kim loại, nước và kính

Reflection Probe chứa dữ liệu môi trường phản chiếu, thường là **cubemap**. Nó giúp áo giáp, sàn bóng hoặc vỏ xe phản chiếu phù hợp với khu vực hơn so với một reflection fallback chung.

- **Baked probe:** thích hợp phòng/tòa nhà ổn định; tăng dữ liệu texture và thời gian bake.
- **Realtime probe:** cho môi trường thực sự đổi phản chiếu; render cubemap có thể tốn nhiều lượt render và GPU, đặc biệt khi cập nhật thường xuyên.
- **Resolution, compression và số lượng probes** đều ảnh hưởng memory. Cubemap có **6 mặt**, chưa kể mipmaps, encoding và compression.
- Trên URP mobile cấu hình yếu, cân nhắc tắt **Probe Blending/Box Projection** nếu chúng không cải thiện chất lượng đáng kể; profile thiết bị trước khi kết luận.

**Một Light Probe không thay thế Reflection Probe**: một bên chủ yếu mô tả diffuse lighting gián tiếp, bên kia phục vụ phản chiếu/specular của vật liệu.

## 8. Runtime URP: shadow thường là chi phí lớn

Đèn có thể là Realtime/Mixed, nhưng chi phí của nó phụ thuộc rất mạnh vào **độ lớn vùng ảnh hưởng, shadow casting, số Renderer, số camera, resolution shadow map và số lights overlap**.

Trong **URP Asset** và **Universal Renderer Asset**, kiểm tra các nhóm **Main Light**, **Additional Lights**, **Shadows** theo phiên bản:

| Đòn bẩy | Lợi ích tiềm năng | Đánh đổi |
| --- | --- | --- |
| **Main Light Shadow Resolution** | Giảm kích thước shadow map và chi phí GPU/memory | Bóng mất chi tiết |
| **Shadow Distance** | Cắt bớt vùng render shadow xa camera | Bóng xa biến mất hoặc chuyển sang baked/probe |
| **Cascade Count** | Ít vùng shadow map cần xử lý | Bóng gần/xa có thể thiếu độ sắc/ổn định |
| **Additional Lights Cast Shadows** | Bỏ shadow pass tốn kém của đèn phụ | Một số đèn vẫn sáng nhưng không có bóng động |
| **Additional Lights Per-Object Limit** (khi pipeline có) | Giới hạn số light ảnh hưởng mỗi object trong Forward rendering | Bớt nguồn sáng trên vật thể có nhiều đèn chồng nhau |
| **Soft Shadows** | Tắt/cấu hình gọn để giảm chi phí sampling | Viền bóng cứng hơn |
| **Light Range/Spot Angle/Culling Mask** | Thu hẹp vùng chiếu và số Renderer liên quan | Hiệu ứng đèn nhỏ đi; phải kiểm tra gameplay |

**Không có một “cấu hình URP tốt nhất” cho mọi GPU.** Một Light điểm có shadow trong phòng nhỏ khác hẳn 20 đèn điểm có shadow chồng lên nhiều mesh skinned trong khu vực rộng. Hãy giảm **số đèn thật sự tạo bóng**, không chỉ giảm cường độ `intensity`: tắt sáng không bảo đảm tắt mọi thiết lập render shadow nếu light vẫn active theo pipeline.

### 8.1. Bóng nhân vật: kết hợp baked và realtime có chọn lọc

Một setup thực dụng cho game mobile:

- Môi trường tĩnh nhận **baked GI** và lightmap vừa đủ.
- Player nhận **probe/APV** cho màu ánh sáng hắt và một **Main Light** quan trọng nếu cần chiếu sáng trực tiếp.
- Đèn phụ trang trí dùng **baked hoặc không có realtime shadow** khi không ảnh hưởng khả năng đọc gameplay.
- Bóng nhân vật dùng realtime shadow phạm vi ngắn, **blob shadow** hoặc kỹ thuật giả lập phù hợp phong cách; đừng mặc định mọi ngọn đuốc cần shadow map riêng.

**GI baked không có nghĩa runtime cost bằng 0**: shader vẫn đọc texture lightmap/probes, GPU dùng bandwidth và memory, và tài nguyên baked có thể kéo dài thời gian load. Baked thường giảm **phép tính ánh sáng và shadow realtime**, không miễn mọi chi phí.

## 9. C# chỉ đọc: kiểm kê lightmap ở runtime

Tạo `LightmapRuntimeAudit.cs`, gắn lên GameObject debug trong scene. Script đọc các texture lightmap đã tải, tổng hợp **ước lượng native memory** và số lượng bản đồ màu/hướng/shadowmask; **không** tự đổi lightmap hoặc force unload:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Profiling;

namespace MiniRunner.Lighting
{
    public sealed class LightmapRuntimeAudit : MonoBehaviour
    {
        [ContextMenu("Audit Loaded Lightmaps")]
        public void Audit()
        {
            LightmapData[] maps = LightmapSettings.lightmaps;
            var unique = new HashSet<Texture>();

            int colorCount = 0;
            int directionCount = 0;
            int maskCount = 0;

            foreach (LightmapData data in maps)
            {
                if (data == null) continue;
                if (data.lightmapColor != null)
                {
                    colorCount++;
                    unique.Add(data.lightmapColor);
                }
                if (data.lightmapDir != null)
                {
                    directionCount++;
                    unique.Add(data.lightmapDir);
                }
                if (data.shadowMask != null)
                {
                    maskCount++;
                    unique.Add(data.shadowMask);
                }
            }

            long estimatedBytes = 0;
            foreach (Texture texture in unique)
            {
                estimatedBytes +=
                    Profiler.GetRuntimeMemorySizeLong(texture);

                Debug.Log(
                    $"Lightmap texture: {texture.name}, " +
                    $"{texture.width}x{texture.height}, " +
                    $"estimated native MB=" +
                    $"{Profiler.GetRuntimeMemorySizeLong(texture) / 1048576f:F2}",
                    this);
            }

            Debug.Log(
                $"Lightmap sets={maps.Length}; " +
                $"color={colorCount}; dir={directionCount}; " +
                $"shadowmask={maskCount}; uniqueTextures={unique.Count}; " +
                $"estimated native MiB={estimatedBytes / 1048576f:F2}",
                this);
        }
    }
}
```

**Cách chạy:** trong Play Mode, chọn component → **Audit Loaded Lightmaps**. Khi tải/unload additive scenes, gọi lại để so số texture đã tải. `LightmapSettings.lightmaps` bao gồm các lightmap của các scene đang được load; không gọi property này mỗi frame vì nó có chi phí và trả mảng dữ liệu.

**Giới hạn số đo:** `Profiler.GetRuntimeMemorySizeLong` trả **ước lượng native memory** của Unity cho Object, **không phải tổng VRAM chính xác** hay dung lượng texture thật đang resident theo mọi cơ chế streaming. Số liệu không bao gồm đầy đủ Light Probes/APV, reflection probes, shadow maps runtime, render targets, driver overhead hoặc file size. Dùng **Memory Profiler + GPU profiler trên build** để đo ngân sách thật.

## 10. C# Editor-only: kiểm tra đèn realtime/mixed/baked

Trong **Unity project khi tự thực hành**, tạo file `Assets/Editor/SceneLightAudit.cs` để thống kê các Light đang tồn tại trong các scene đã mở. Đặt trong thư mục **Editor** vì thuộc tính `Light.lightmapBakeType` chỉ dùng được ở ngữ cảnh Editor.

```csharp
using UnityEditor;
using UnityEngine;

public static class SceneLightAudit
{
    [MenuItem("Tools/Lighting/Audit Scene Lights")]
    private static void Audit()
    {
        Light[] lights = Object.FindObjectsByType<Light>(
            FindObjectsInactive.Include, FindObjectsSortMode.None);

        int baked = 0;
        int mixed = 0;
        int realtime = 0;
        int realtimeShadowed = 0;

        foreach (Light light in lights)
        {
            if (!light.gameObject.scene.isLoaded) continue;

            switch (light.lightmapBakeType)
            {
                case LightmapBakeType.Baked:
                    baked++;
                    break;
                case LightmapBakeType.Mixed:
                    mixed++;
                    break;
                case LightmapBakeType.Realtime:
                    realtime++;
                    break;
            }

            if (light.lightmapBakeType != LightmapBakeType.Baked &&
                light.enabled && light.gameObject.activeInHierarchy &&
                light.shadows != LightShadows.None)
            {
                realtimeShadowed++;
            }
        }

        Debug.Log(
            $"Scene lights: Baked={baked}, Mixed={mixed}, " +
            $"Realtime={realtime}; active shadow-capable " +
            $"Mixed/Realtime={realtimeShadowed}.");
    }
}
```

Audit này **không đổi Light Mode, không bake và không sửa scene**. Số đèn `realtimeShadowed` chỉ đếm những Light đang active có thiết lập shadow; **không phải số shadow draw calls**. Một light có thể không tạo shadow theo camera, layer, pipeline hoặc hardware; muốn biết chi phí thực phải mở Frame Debugger/Profiler.

Không dùng `Light.lightmapBakeType` trong script runtime của player build. Nếu muốn cấu hình chất lượng tại runtime, hãy expose **cài đặt được build hỗ trợ** và quản lý bằng một cấu hình riêng, không cố gọi API Editor khi phát hành.

## 11. Quy trình đo A/B và lập ngân sách theo thiết bị

### 11.1. Tạo baseline có thể tái hiện

1. Chọn **một scene chuẩn**: có bề mặt lớn, bóng mảnh, nhân vật di chuyển, kính/kim loại phản chiếu và tối thiểu một nguồn đèn phụ.
2. Khóa **camera, resolution, render scale, FOV, exposure, post-processing, URP asset, shadow settings và vị trí vật thể**.
3. Ghi lại máy bake (CPU/GPU/RAM/VRAM), Unity version, backend, bake settings, thời gian bake, số lightmap, occupied texels.
4. Build lên **ít nhất một thiết bị đích**. Đo frame time trong cùng một đường camera: cảnh sáng, cảnh tối và cảnh nhiều shadow casters.
5. Lập bảng A/B, **chỉ thay một yếu tố mỗi lượt**. Lặp 2–3 lần nếu kết quả dao động rõ.

### 11.2. Bảng đo mẫu (số liệu giả định để luyện đọc)

| Cấu hình thử | Bake | Lightmap texture memory (mô phỏng) | GPU frame time (mô phỏng) | Quan sát |
| --- | ---: | ---: | ---: | --- |
| A: nhiều shadow realtime, lightmap thấp | 3 phút | 24 MiB | 19,0 ms | Bóng động đẹp nhưng không đạt 60 FPS |
| B: bake đèn trang trí, giữ main shadow ngắn | 8 phút | 48 MiB | 14,8 ms | Đạt mục tiêu 60 FPS nếu CPU cũng đáp ứng |
| C: như B, tăng gấp đôi texel density | 23 phút | 115 MiB | 15,2 ms | Chỉ thấy tăng độ nét sát tường |
| D: như B, giảm lightmap ở bề mặt ít thấy | 6 phút | 37 MiB | 14,5 ms | Hình ảnh gameplay gần tương đương B |

**Các số chỉ là dữ liệu bài tập**, không phải benchmark có thể áp dụng cho mọi GPU hay URP version. Không dùng chúng để kết luận D luôn tốt hơn B nếu cảnh thực có mức quan trọng thị giác khác; phải đối chiếu ảnh và frametime.

### 11.3. Cách đọc quyết định

- A vượt ngân sách GPU `16,67 ms` cho 60 FPS, ngay cả khi CPU rất nhanh.
- B đạt khoảng `1000/14,8 ≈ 67,6 FPS` **về giới hạn GPU lý thuyết**, chưa tính CPU/vsync/overhead hệ thống; không khẳng định game thực chạy 67 FPS.
- C tốn thêm khoảng `115 - 48 = 67 MiB` cho lightmap so với B và bake lâu hơn `15 phút`, trong khi lợi ích nhìn thấy trong gameplay nhỏ: chưa chắc đáng.
- D so với B giảm khoảng `11 MiB`, bake nhanh hơn `2 phút`, GPU trong ví dụ giảm `0,3 ms`. Nếu ảnh vẫn đủ tốt ở vùng người chơi quan sát, D là ứng viên kiểm thử sâu hơn.

### 11.4. Điều kiện tối thiểu để kết quả có nghĩa

- Đo **CPU frame time và GPU frame time riêng**; game có thể CPU-bound dù đèn tốn GPU.
- Chụp cùng camera và **khóa exposure/tonemapping**. Auto exposure khác nhau dễ khiến một cấu hình trông “sáng hơn” dù lightmap không tốt hơn.
- Kiểm tra **shadow draw calls, shadow atlas, lightmap bytes, render texture memory, số lights ảnh hưởng** trong Frame Debugger/Rendering Debugger/Mem Profiler theo phiên bản.
- Đừng đo trong Scene view làm số chính. Cần build trên thiết bị mục tiêu và một đường thử có thể lặp lại.
- Xem **thời gian tải scene** khi tăng lightmap: dù GPU render tốt, bản mobile có thể bị spike do tải nhiều texture baked.

## 12. Thực hành: MiniRunner — hang đuốc và sân chiến đấu

**Tình huống:** Scene `LightingBudgetLab` có một hang dài **20 m**, khu vực sân ngoài trời **12 × 12 m**, **12 ngọn đuốc cố định**, 1 Directional Light và 4 kẻ địch di chuyển. Người chơi dùng điện thoại mục tiêu **60 FPS**. Scene có sàn đá, tường modular, một tấm giáp kim loại để kiểm tra reflection và một khu vực tối để thử probes.

### 12.1. Chuẩn bị và cấu hình A

1. Tạo scene và Lighting Settings Asset. Xác định Light Mode của đuốc/Directional Light và để camera/post-processing cố định.
2. Đặt các Renderer môi trường tĩnh vào nhóm **Contribute GI** theo thiết lập Unity đang dùng; bật nhận lightmap khi phù hợp. Kiểm tra UV lightmap và surface scale.
3. Cấu hình một bản baseline có lightmap tương đối thấp, các đuốc realtime có shadow. Bake/buildup dữ liệu cần thiết và chụp ảnh cùng góc camera.
4. Gắn `LightmapRuntimeAudit` trong scene thử và chạy menu `SceneLightAudit` trong Editor để ghi số lượng light/texture.
5. Build trên máy đích, đo GPU/CPU time ở ba vị trí: sân, cửa hang và giữa hang.

### 12.2. Từng thay đổi cần thử

1. **Baked/Mixed:** chuyển đuốc cố định thành Baked (hoặc Mixed cho đúng những đuốc cần bóng động), bake lại. So bóng môi trường với bóng nhân vật.
2. **Texel density:** thử Lightmap Resolution **10 → 20 texels/unit** cho cùng geometry/samples; ghi số **Occupied Texels, atlas, bake time, lightmap memory** và mức thay đổi ảnh.
3. **Selective density:** đưa global resolution về mức vừa phải, tăng **Scale in Lightmap** cho sàn chỗ giao chiến và giảm cho trần tường xa khuất.
4. **Directional Mode:** nếu scene có normal maps ở tường/sàn, so Directional với Non-Directional; kiểm tra normal detail và texture memory.
5. **Compression:** thử chế độ nén phù hợp nền tảng; quan sát gradient tối và bóng mềm trên mobile.
6. **Probes/APV:** cho Enemy đi từ sân vào hang; đo độ khớp sáng và ghi kích thước dữ liệu probe trước/sau.
7. **Reflection:** thêm một Reflection Probe phù hợp cho tấm giáp; so Baked probe với cập nhật realtime khi môi trường thay đổi.
8. **Shadows URP:** giảm shadow distance, additional lights shadow, cascade hoặc atlas resolution **mỗi lần một tham số**.
9. **Bake backend:** trên phiên bản hỗ trợ, so Progressive GPU và backend khác ở **cùng mức chất lượng đã chọn**, đo thêm VRAM máy bake.
10. **Tối ưu cuối:** chọn cấu hình tốt nhất theo target FPS/bộ nhớ và giữ ảnh so sánh trước–sau cho review.

### 12.3. Ma trận kiểm thử

| Ca | Phép thử | Kết quả cần xác nhận |
| --- | --- | --- |
| A | Tường/sàn tĩnh baked | Bóng baked đúng, không “đi theo” đèn realtime khi đèn Baked đổi vị trí |
| B | Enemy động đi qua cửa hang | Probe/APV giúp màu GI phù hợp không gian; không kỳ vọng lightmap của tường áp lên Enemy |
| C | Chuyển global texel density 10 → 20 | Texel mục tiêu tăng xấp xỉ 4 lần ở bề mặt tương đương; kiểm tra số atlas thực |
| D | Giảm Scale in Lightmap ở mặt khuất | Giảm texel/bộ nhớ mà không làm xấu góc chơi |
| E | Directional → Non-Directional | Texture hướng giảm nhưng normal-map lighting baked có thể kém |
| F | Bật compression trên máy đích | Giảm memory/size nếu định dạng hỗ trợ, xem banding |
| G | 12 đuốc đều có shadow realtime | GPU shadow pass cao; so với chỉ chọn vài nguồn quan trọng |
| H | Giảm shadow distance/cascades | Shadow xa giảm, GPU có thể được lợi |
| I | Bật Reflection Probe cập nhật realtime | Có thể tăng chi phí nhiều lượt render; ghi GPU time |
| J | Scene load/unload lặp lại | Kiểm tra texture/probe data có vòng đời phù hợp, không giữ tài nguyên vô thời hạn |

### 12.4. Câu hỏi và tự đối chiếu

**Đề bài:**

1. Một bề mặt có **6 m²** và Lightmap Resolution **10 texels/unit**. Hãy ước lượng texel mục tiêu. Khi đổi lên **20 texels/unit** thì ước lượng bao nhiêu, gấp mấy lần?
2. Hai lightmap màu kích thước **2048²**, dùng RGBA32 chưa nén và không mipmaps, cần khoảng bao nhiêu MiB? Nếu Directional Mode thêm hai texture hướng cùng kích thước, tổng sơ bộ bao nhiêu?
3. Cấu hình A có GPU frame time **19 ms** và B **14,8 ms**. Cấu hình nào đáp ứng ngân sách 60 FPS **theo GPU**? Vì sao không kết luận ngay FPS cuối?
4. Nhân vật trông quá tối khi đi vào vùng đèn Baked nhưng tường đã sáng; bạn ưu tiên điều chỉnh probe/APV hay tăng lightmap Resolution của tường?
5. Bạn chọn cách nào cho đèn pin quay theo người chơi, và cho 12 đuốc cố định? Yếu tố nào có thể buộc vài đuốc dùng Mixed?
6. Vì sao giảm Max Lightmap Size từ 2048 xuống 1024 có thể không giúp tổng RAM giảm?

**Tự đối chiếu:**

- `6 × 10² = 600` texel; `6 × 20² = 2400` texel, tức **4 lần** theo mô hình mật độ/diện tích lý tưởng. Atlas thực có UV charts/padding và việc sắp xếp có thể khác.
- Một texture `2048² × 4 byte = 16 MiB`. Hai texture màu = **32 MiB**; thêm hai texture hướng = **64 MiB**, chưa kể mipmaps/compression/shadowmask.
- A vượt `16,67 ms`; B thấp hơn giới hạn **về GPU**, nhưng CPU, loading, frame pacing và vsync còn ảnh hưởng FPS.
- Đối tượng di chuyển cần lighting từ **probes/APV hoặc direct realtime**; tăng độ phân giải lightmap tĩnh không tự sửa ánh sáng trên nhân vật.
- Đèn pin cần Realtime. Đuốc cố định thường Baked; một số có thể Mixed khi cần bóng động/chiếu trực tiếp lên đối tượng chuyển động.
- Max Lightmap Size nhỏ hơn có thể khiến Unity **tạo nhiều atlas hơn**, tổng số pixel xấp xỉ hoặc lớn hơn trước.

## 13. Lỗi thường gặp và hướng khắc phục

| Vấn đề | Nguyên nhân có thể | Hành động ưu tiên |
| --- | --- | --- |
| Bake rất lâu sau khi tăng Resolution | Số texel/atlas tăng mạnh | Kiểm tra Occupied Texels, thử selective density, preview settings |
| GPU yếu dù đã bake nhiều đèn | Vẫn còn Mixed/Realtime shadows, nhiều light overlap, post-processing hoặc lightmaps lớn | Frame Debugger/Profiler, shadow passes và texture bandwidth |
| Nhân vật chuyển động sáng không khớp tường | Thiếu hoặc bố trí probe không phù hợp | Light Probes/APV, thử chuyển vùng sáng-tối |
| Tường có vệt sáng lạ ở đường nối | UV lightmap sai, padding, normals, texel density | Debug lightmap UV/charts trước khi tăng samples |
| Vùng tối có hạt noise | Samples/denoiser chưa phù hợp | So samples/denoising tại một cấu hình cố định |
| Bóng baked mờ quá mức | Texel density thấp, UV chart nhỏ | Tăng Scale in Lightmap tại vùng quan trọng |
| RAM/VRAM tăng khi chuyển sang baked | Nhiều atlas, directional/light probe/reflection data | Giảm density chọn lọc, kiểm tra mode/nén và memory |
| Material phản chiếu sai dù lightmap đẹp | Thiếu Reflection Probe hoặc reflection setup | Probe thích hợp, kiểm tra skybox/reflection |
| Bật compression làm bóng có ô/bệt màu | Compression gây artifact | So format/quality trên thiết bị đích |
| Đèn đã Baked vẫn “sáng” sau khi tắt runtime | Lightmap là dữ liệu được tính trước | Thay thiết kế dùng Realtime/Mixed hoặc bộ bake khác |
| Thay shadow distance nhưng không giảm frame time | Scene không bị GPU-shadow-bound hoặc bottleneck nằm chỗ khác | Xem GPU counters/Frame Debugger, đo nhiều lần |
| Lightmap đẹp trong Editor nhưng xấu trên mobile | Nén texture, render scale, exposure, định dạng GPU khác | Build/profile trên thiết bị thật, khóa điều kiện camera |

## 14. Kết luận và tài liệu Unity chính thức

**Cân bằng lighting là bài toán nhiều mục tiêu**, không phải kéo từng thanh thiết lập tới mức tối đa:

1. Dùng **Baked** cho chiếu sáng tĩnh có thể dự đoán, **Realtime** cho ánh sáng thực sự thay đổi, và **Mixed** đúng nơi cần phối hợp bóng/ánh sáng động.
2. Phân phối **texel density theo mức quan trọng thị giác**; kiểm tra UV, padding, Directional Mode và compression trước khi tăng số atlas.
3. Giảm **thời gian bake** bằng vòng lặp Preview → Review → Final và chọn light baker phù hợp **phiên bản Unity + phần cứng**.
4. Cho vật thể động nhận GI qua **Light Probes/APV**, vật liệu phản chiếu qua **Reflection Probes** khi cần, thay vì tăng lightmap của môi trường để chữa các lỗi không liên quan.
5. Profile **shadow runtime**, số đèn chồng nhau, GPU/CPU frame time và bộ nhớ trong **build trên thiết bị đích**. Kết quả đáng giữ là hình ảnh đủ tốt **trong ngân sách**, không phải bộ tham số lớn nhất.

### Tài liệu Unity chính thức

- [Unity 6 — Choose a Light Mode (Baked, Mixed, Realtime)](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/lighting-light-sources/components/configuring/light-modes/choose)
- [Unity 6 — Introduction to lightmaps and baking](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/direct-and-indirect-lighting/lightmapping/baking-before-runtime/lightmappers)
- [Unity 6 — Lightmapping Settings (resolution, samples, directional mode)](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/direct-and-indirect-lighting/lightmapping/baking-before-runtime/lightmaps-reference)
- [Unity 6 — Troubleshoot lightmapping quality](https://docs.unity.com/en-us/engine/6000.7/manual/lighting-overview/direct-and-indirect-lighting/lightmapping/baking-before-runtime/troubleshooting/troubleshooting-lightmapping-quality)
- [Unity 6 — Choose a light baking backend (Unity 6.6)](https://docs.unity.com/en-us/engine/6000.6/manual/lighting-overview/direct-and-indirect-lighting/lightmapping/baking-before-runtime/configure/progressive-lightmapper)
- [Unity 6 — Optimize URP runtime performance](https://docs.unity.com/en-us/engine/6000.5/manual/render-pipelines/universal-render-pipeline/introduction/configure-for-better-performance)
- [Unity 6 — Adaptive Probe Volumes overview](https://docs.unity.com/en-us/engine/6000.5/manual/lighting-overview/lighting/probevolumes/concept)
- [Unity API — LightmapSettings.lightmaps](https://docs.unity.cn/6000.7/Documentation/ScriptReference/LightmapSettings-lightmaps.html)
- [Unity API — Light.lightmapBakeType (Editor only)](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/light/lightmapbaketype)
