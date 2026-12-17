# Thiết kế LOD, occlusion culling và khoảng cách hiển thị trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, một cảnh game không chỉ chứa GameObject, prefab, C# và `MonoBehaviour` mà còn có renderer, vật liệu, shader, ánh sáng, bóng đổ, hiệu ứng hình ảnh và camera. Khi phát hành lên PC hoặc thiết bị di động, một cảnh nhìn đẹp trong Editor có thể bị giảm tốc độ khung hình vì GPU phải xử lý quá nhiều tam giác, pixel, bóng đổ hoặc lượt vẽ.

Bài thuộc chương **Tối ưu GPU**, tập trung vào ba quyết định: **mỗi vật thể cần mức chi tiết nào (LOD)**, **vật thể có bị che khuất nên bỏ qua việc vẽ hay không (occlusion culling)**, và **vật thể ở xa đến mức nào thì không cần hiển thị (distance culling)**. Ba quyết định phối hợp với frustum culling nhưng không thay thế nhau.

Sau bài, bạn có thể:

1. Phân biệt **frustum culling, LOD, occlusion culling, distance culling** và các chi phí GPU mà chúng tác động.
2. Thiết kế các mức `LOD0`, `LOD1`, `LOD2` và điều kiện cull dựa trên **kích thước hiển thị trên màn hình**.
3. Chuẩn bị mesh, material, normal, UV và bóng đổ để đổi LOD mà không gây lỗi hình ảnh.
4. Sử dụng `LODGroup`, hiểu screen-relative transition height, cross-fade và Quality Settings `LOD Bias`.
5. Xác định cảnh nào hưởng lợi từ **occlusion culling có dữ liệu bake**, cảnh nào không.
6. Thiết lập **khoảng cách hiển thị theo camera/layer**, tránh tắt nhầm AI, physics hay đối tượng gameplay.
7. Cân nhắc **HLOD, impostor, batching, alpha overdraw và shadow distance** khi tối ưu cảnh lớn.
8. Lập kế hoạch đo **GPU frame time, draw calls, triangles, CPU culling overhead và bộ nhớ**.
9. Giải bài tập định lượng và kiểm thử trên thiết bị đích, không kết luận hiệu quả chỉ từ số lượng polygon.

## 1. Vấn đề gốc: GPU đang tốn thời gian vào đâu?

Giả sử scene arena có **400 cột đá**, mỗi cột dùng mesh **10.000 triangles**. Một số cột ở ngay trước camera, nhiều cột ở xa hoặc nằm sau tường. Nếu tất cả đều cần dựng mesh cao nhất, tổng số tam giác mà các cột có thể đóng góp là:

\[
400\times10\,000=4\,000\,000\ \text{triangles}
\]

Đây mới là **số tam giác lý thuyết của 400 renderer**, không phải số tam giác GPU thật sự xử lý. Trước khi vẽ, Unity và pipeline còn kiểm tra camera frustum, visibility, shader passes, shadows, LOD, batching và các điều kiện khác.

### Những nút thắt thường gặp

| Nút thắt | Triệu chứng/cơ chế | Cách giảm tải đáng cân nhắc |
| --- | --- | --- |
| **Geometry/vertex processing** | Quá nhiều đỉnh/tam giác, animation/skinning phức tạp | Mesh LOD, HLOD, giảm mesh/submesh khi thích hợp |
| **Fragment/fill-rate** | Nhiều pixel, alpha overdraw, shader tốn phép tính | Giảm diện tích hiển thị, alpha layers, shader complexity |
| **Draw call/render state** | Nhiều renderer/material passes; chi phí CPU render thread/driver | Batching, instancing, SRP Batcher, grouping có đo |
| **Shadow rendering** | Nhiều vật thể đổ bóng, shadow map passes/cascades | Giới hạn shadow distance, caster LOD, cấu hình shadow |
| **Bandwidth/memory** | Texture lớn, streaming và render target đắt | Texture compression/mipmaps, asset/RT policy |
| **CPU culling và submission** | Tính visibility, tổ chức lệnh vẽ quá tốn CPU | Chia scene hợp lý, giảm renderer, batch/occlusion đúng chỗ |

**LOD không tự giảm shader overdraw theo đúng tỷ lệ tam giác.** Một cột đá giảm từ 10.000 còn 2.000 tam giác nhưng vẫn chiếm cùng vùng pixel trên màn hình có thể chỉ giảm vertex cost, trong khi shader fragment tiếp tục tốn nhiều thời gian.

Ngược lại, **occlusion/distance culling** có thể loại bỏ cả renderer khỏi một số lượt vẽ, giúp giảm geometry và shading của renderer đó, nhưng có chi phí tính visibility và không đảm bảo loại bỏ mọi pass/loại đối tượng trong mọi pipeline.

### Trước khi sửa: xác định CPU-bound hay GPU-bound

- **CPU-bound:** main/render thread mất nhiều thời gian dựng/sắp lệnh; GPU có thể đang chờ. Giảm geometry chưa chắc cải thiện FPS.
- **GPU-bound:** GPU mất nhiều thời gian hoàn thành frame; giảm pixel overdraw, geometry hoặc shadow passes có thể hữu ích.
- **VSync/FPS cap:** FPS không thay đổi dù GPU time giảm; xem frame time chứ không chỉ FPS.
- **Mobile throttling:** lúc đầu ổn nhưng vài phút sau chậm vì nhiệt độ; đo trong thời gian đủ dài.

Sử dụng **Unity Profiler**, **Frame Debugger**, Rendering Statistics và GPU tooling tương ứng nền tảng. Không giả định một chỉ số “Batches giảm” đồng nghĩa GPU time giảm.

## 2. Bốn cơ chế khác nhau: frustum, LOD, occlusion và distance

```mermaid
flowchart TD
    A["Renderer trong scene"] --> B{"Có trong camera frustum?"}
    B -->|"Không"| X["Không cần vẽ cho camera này"]
    B -->|"Có"| C{"Vượt khoảng cách cull đã định?"}
    C -->|"Có"| X
    C -->|"Không"| D{"Bị occluder che khuất theo hệ culling?"}
    D -->|"Có"| X
    D -->|"Không"| E["Chọn mức LOD theo screen size"]
    E --> F["Gửi các render passes phù hợp"]
```

Sơ đồ trên là **mô hình tư duy**, không phải thứ tự bắt buộc mà mọi Unity render pipeline thực thi từng bước. Unity có thể phối hợp các bước, thực hiện theo pass hoặc có cơ chế GPU-driven khác.

| Kỹ thuật | Câu hỏi | Dữ liệu quyết định | Ví dụ |
| --- | --- | --- | --- |
| **Frustum culling** | Camera có thể nhìn vào bounds này không? | Camera frustum và renderer bounds | Nhà nằm phía sau hướng nhìn camera |
| **LOD** | Nếu vẫn phải vẽ, nên dùng mesh/renderer nào? | Kích thước projected tương đối trên màn hình, chất lượng | Cây gần dùng 8.000 tam giác, cây xa dùng 500 |
| **Occlusion culling** | Dù ở trong frustum, vật thể có bị che khuất không? | Dữ liệu/hệ kiểm tra vật che và vùng bị che | Cột đá sau bức tường kín |
| **Distance culling** | Vật thể có quá xa để cần vẽ không? | Khoảng cách camera, layer hoặc chính sách visibility | Cỏ cách camera hơn 45 m |

### Những điều dễ hiểu sai

- **LOD khác culling:** `LOD1` hay `LOD2` vẫn được vẽ; mức cuối cùng có thể thiết kế để cull nhưng đó là một lựa chọn.
- **Frustum khác occlusion:** một vật thể sau bức tường vẫn nằm trong frustum.
- **Distance khác screen size:** cây cao 30 m ở xa có thể chiếm nhiều pixel hơn viên đá nhỏ ở gần.
- **Không vẽ khác không tồn tại:** renderer không xuất hiện trên camera nhưng AI, collider, animation, audio hoặc network gameplay có thể vẫn cần chạy.
- **Camera culling không giống shadow culling:** vật thể không hiện trong main camera có thể vẫn ảnh hưởng shadow/reflection passes tùy hệ thống; phải kiểm tra riêng.

## 3. LODGroup: chọn mesh theo kích thước hiển thị

`LODGroup` là component cho phép Unity chọn một trong nhiều nhóm **Renderer** theo mức chi tiết. Một prefab có thể có:

```text
RockPillar_Prefab
├── LODGroup
├── LOD0_High             [MeshFilter + MeshRenderer]
├── LOD1_Medium           [MeshFilter + MeshRenderer]
└── LOD2_Low              [MeshFilter + MeshRenderer]
```

Các child mesh mô tả **cùng một vật thể** với mức đơn giản hóa khác nhau. `LOD0` dùng khi vật thể lớn trên màn hình; `LOD1` ở khoảng trung gian; `LOD2` khi nhỏ; dưới ngưỡng culling cuối, renderer có thể không còn được vẽ.

### Ví dụ ngưỡng ban đầu

| Khoảng screen-relative height | Lựa chọn trong ví dụ | Triangle budget mỗi cột |
| --- | --- | ---: |
| `h ≥ 0,40` | `LOD0` | 10.000 |
| `0,15 ≤ h < 0,40` | `LOD1` | 2.500 |
| `0,05 ≤ h < 0,15` | `LOD2` | 400 |
| `h < 0,05` | Culling theo `LODGroup` | 0 cho renderer nhóm này |

Các ngưỡng là **số minh họa để thực hành**, không phải preset Unity khuyến nghị cho tất cả tài nguyên. Đối với cỏ, tán lá, nhân vật và công trình lớn, cần ngưỡng khác vì **silhouette, chuyển động và tầm quan trọng thị giác** khác nhau.

### “Screen-relative” không phải khoảng cách cố định

`LODGroup` chủ yếu xét kích thước hiển thị đã chiếu của bounds so với chiều cao màn hình. Vật thể cùng khoảng cách nhưng **kích thước thực khác nhau** có thể được chọn LOD khác; thay FOV, orthographic size hoặc kích thước màn hình tương đối cũng có thể ảnh hưởng lựa chọn.

Một mô hình chiếu đơn giản cho vật thể cao `H`, ở khoảng cách `d`, camera phối cảnh có vertical FOV `θ`:

\[
h_\text{relative}\ \approx\
\frac{H}{2d\tan(\theta/2)}
\]

Giả thiết: vật thể tương đối thẳng mặt phẳng ảnh và đủ nhỏ để xấp xỉ; Unity còn dựa vào bounds/reference point của `LODGroup`. Không dùng biểu thức này để dự đoán chính xác từng frame khi vật thể quay, rất gần camera hoặc bounds quá lớn.

**Ví dụ:** vật thể cao **2 m**, cách camera **20 m**, vertical FOV **60°**:

\[
h_\text{relative}\approx
\frac{2}{2\times20\times\tan30^\circ}
\approx0{,}0866=8{,}66\%
\]

Với ngưỡng bảng trên, khoảng **8,66%** thuộc **LOD2**. Nếu vật thể lớn gấp 4 lần ở cùng khoảng cách thì tỷ lệ chiếu xấp xỉ lớn hơn và có thể dùng LOD1/LOD0.

### Các bước thiết lập trong Editor

1. Tạo prefab gốc với `LODGroup`.
2. Đặt các mesh con theo **cùng pivot, scale và hướng**, tránh chúng “nhảy vị trí” khi đổi LOD.
3. Trong Inspector của LODGroup, tạo các mức `LOD0`, `LOD1`, `LOD2` và kéo đúng Renderer vào từng mức.
4. Chỉnh **screen-relative transition height** theo silhouette/độ chi tiết quan sát thực tế.
5. Kiểm tra bounds và **LOD reference point**; nếu bounds không bao phủ đúng mesh hoặc bị phóng quá lớn, quyết định LOD có thể thiếu hợp lý.
6. Dùng thanh preview/Scene view và Game view với nhiều FOV/độ phân giải, di chuyển camera để thấy các điểm đổi.
7. Nếu pipeline/shader hỗ trợ, thử **Cross Fade** và thiết lập fade tương ứng; kiểm tra vật liệu không phát sinh artifact.
8. Đọc GPU/CPU Profiler và Frame Debugger trước khi coi cấu hình mới là tối ưu.

**Lưu ý:** Quality Settings `LOD Bias` có thể làm thay đổi cách ngưỡng LOD được áp dụng ở các chất lượng khác nhau. `Maximum LOD Level` và những cấu hình pipeline/build liên quan cũng có thể giới hạn mức được dùng. Vì vậy hãy thử trên **quality tier và player build thực**, không chỉ ở Scene view trong Editor.

## 4. Làm mesh LOD đúng: giảm hình học nhưng giữ nhận diện

Một mesh low-poly hiệu quả không chỉ là lấy mesh high-poly rồi giảm đều mọi tam giác.

### Ưu tiên giữ gì?

- **Silhouette:** đường bao nhìn từ xa quan trọng hơn khe nhỏ khuất bên trong.
- **Tỷ lệ và pivot:** vị trí chân cột, cửa ra vào, thân cây phải không lệch giữa LOD.
- **Normal và smoothing:** đổi LOD không tạo mảng sáng/tối đột ngột.
- **UV/material:** vùng texture, normal map, atlas và shader keywords hợp lý.
- **Alpha cutout:** lá cây/cỏ có thể vẫn tốn overdraw nếu mesh low-poly không làm giảm diện tích alpha.
- **Bóng đổ:** caster mesh/LOD thay đổi có thể gây bóng “bật/tắt” hay biến dạng.
- **Collider:** không tự chuyển collider theo mesh LOD nếu gameplay/physics không yêu cầu.

### Ví dụ thiết kế cột đá

| Mức | Hình học giữ lại | Tác động dự kiến | Rủi ro hình ảnh |
| --- | --- | --- | --- |
| LOD0 | Nứt, cạnh nhỏ, nhiều bevel | Silhouette đẹp ở gần | Nhiều vertex/triangles |
| LOD1 | Giữ dáng tổng thể, giảm cạnh và các khe nhỏ | Ít vertex hơn | Normal/tangent khác gây đổi ánh sáng |
| LOD2 | Khối chính và ít bevel; chi tiết qua normal/texture khi hữu ích | Thấp geometry cost | Popping khi silhouette thay đổi |
| Culled | Không vẽ vật thể | Loại bỏ render cost cho camera | Có thể mất mốc định hướng ở xa |

Trong Unity, mỗi mức LOD có thể sử dụng một hoặc nhiều Renderer. Nếu LOD0 có 3 material/submesh nhưng LOD2 chỉ một, bạn có thể giảm cả draw-call/pass overhead, **nhưng điều đó phụ thuộc batching, material và pipeline**. Không bảo đảm 10× ít tam giác sẽ đồng nghĩa 10× ít draw calls.

### Baked lighting và vật thể động

LOD thường phải tương thích với chiến lược GI/lighting:

- Với mesh static được lightmap bake, kiểm tra UV, lightmap seams, sự thay đổi màu/độ sáng khi đổi mức.
- Với vật thể động, kiểm tra light probes/reflection probes, normal maps và shadows theo hệ render đang dùng.
- Nếu mức thấp dùng material khác, shader feature/keywords có thể làm khác ánh sáng; đổi ít shader pass hơn là một quyết định cần đo.
- Không để collider hoặc gameplay hitbox biến mất chỉ vì `LOD2` không còn một phần geometry trang trí.

## 5. Chuyển LOD không gây popping: cross-fade và hysteresis

**Popping** là hiện tượng vật thể đổi silhouette, normal hoặc vật liệu quá đột ngột khi camera qua một ngưỡng. Với hàng trăm cây, popping đồng loạt rất dễ bị nhận ra.

### Cross-fade

Trong `LODGroup`, chế độ **Cross Fade** (khi được phiên bản Unity, shader và render pipeline hỗ trợ) tạo vùng chuyển giữa hai mức. Một số shader dùng **dithered LOD fading** để trộn hai renderer mà không đòi blending trong suốt thông thường.

**Đánh đổi:** trong vùng fade có thể cả hai mức tham gia render trong một khoảng, khiến số tam giác, passes và shading **tạm thời tăng**. Một vùng fade rộng không mặc định tốt hơn một chuyển ngưỡng gọn. Dither cũng có thể tạo nhiễu/hạt, cần xem trên thiết bị và khi dùng TAA/MSAA/độ phân giải thấp.

### Hysteresis

Nếu camera đứng ngay ranh giới LOD, một dao động nhỏ có thể làm renderer chuyển qua lại liên tục. `Hysteresis` nghĩa là dùng ngưỡng **đi vào** và **đi ra** khác nhau.

Ví dụ một hệ chuyển thủ công theo khoảng cách:

- Từ LOD0 sang LOD1 khi camera **xa hơn 18 m**.
- Quay lại LOD0 chỉ khi camera **gần hơn 16 m**.

Khoảng 16–18 m tạo **vùng ổn định**. Không cần tự viết cơ chế nếu `LODGroup` và fade hiện có đủ tốt; hãy dùng khi đã chứng minh popping do camera oscillation hoặc khi hệ LOD tự thiết kế cần tránh rung.

### Chọn mức bằng dữ liệu, không chỉ nhìn Editor

Kiểm tra cùng prefab tại:

1. Camera gần, góc xiên và thẳng mặt.
2. Camera chạy nhanh qua ngưỡng LOD.
3. FOV rộng/hẹp, camera zoom, camera cinematic.
4. Độ phân giải thấp với texture mipmaps.
5. Chất lượng bóng đổ khác nhau.
6. Nhiều bản sao cùng lúc qua ngưỡng (ví dụ hàng cây), vì một chuyển đẹp ở một vật thể có thể gây spike khi 200 vật thể fade đồng thời.

## 6. LOD giảm được bao nhiêu? Bài toán 400 cột đá

Giả sử tất cả 400 cột đá có mesh high **10.000 triangles**. Trong một camera view cụ thể, hệ LOD chọn:

- **80 cột gần** dùng LOD0: 10.000 triangles/cột.
- **160 cột trung bình** dùng LOD1: 2.500 triangles/cột.
- **160 cột xa** dùng LOD2: 400 triangles/cột.

Tổng số tam giác hình học danh nghĩa:

\[
N_\text{LOD}=
80\times10\,000+
160\times2\,500+
160\times400
\]

\[
N_\text{LOD}=800\,000+400\,000+64\,000
=1\,264\,000
\]

So với `4.000.000` triangles nếu tất cả dùng mesh high:

\[
\text{Giảm geometry}=
\frac{4\,000\,000-1\,264\,000}{4\,000\,000}
\times100\%
=68{,}4\%
\]

**Kết quả đúng là giảm 68,4% số tam giác danh nghĩa của nhóm cột đá trong giả định**, không phải FPS tăng 68,4% hoặc GPU time giảm 68,4%.

Các điều kiện làm số liệu thực khác:

- Renderer có nhiều passes hoặc thêm shadow caster.
- Một LOD được fade chồng với LOD khác.
- Một số cột bị frustum/occlusion/distance culling.
- Dữ liệu GPU triangle/vertex count còn phụ thuộc instancing, mesh topology, vertex splitting và cách công cụ thống kê.
- Pixel shader, texture sampling, shadows, CPU culling/render submission có thể chiếm nhiều hơn vertex cost.

Nếu Profiler cho thấy GPU chủ yếu tốn **transparent particles/overdraw**, tối ưu cột đá có thể giảm triangles mạnh nhưng tăng FPS không đáng kể.

## 7. Occlusion culling: vật thể trong camera nhưng bị che

**Frustum culling** loại vật thể ở ngoài vùng nhìn. **Occlusion culling** nhắm vào vật thể **nằm trong frustum nhưng bị các bề mặt khác che khuất**.

```text
Camera --> Corridor --> Solid Wall --> Room B
            Room A                 (100 props)

Frustum có thể bao cả hai phòng.
Bức tường kín có thể che Room B.
Occlusion culling: bỏ qua nhiều renderer của Room B.
```

Ví dụ phù hợp:

- Tòa nhà với nhiều **phòng**, hành lang và bức tường kín.
- Khu thành phố với **khối nhà lớn** che các tuyến phố sau.
- Hang động có nhiều khúc cua, vùng hiển thị nối qua cửa.
- Scene có nhiều vật thể ẩn ổn định sau các hình khối đặc.

Ví dụ khó có lợi:

- Đồng cỏ rộng, đồi thoải, ít bức tường kín.
- Nhiều hàng rào/cây lá mảnh có khoảng trống lớn.
- Vật che di chuyển liên tục, ví dụ cửa khổng lồ mở/đóng nếu cơ chế occlusion dùng **bản bake tĩnh**.
- Vật thể quá nhỏ/lẻ để culling tiết kiệm hơn chi phí tính visibility.
- Cảnh mà hệ thống đã bị GPU fill-rate của transparent effects giới hạn, occlusion chưa giảm được phần dominant.

### Occluder và occludee

| Vai trò | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Occluder** | Hình học có thể che phần phía sau trong dữ liệu occlusion | Tường bê tông kín, mặt ngoài nhà lớn |
| **Occludee** | Renderer có thể bị loại nếu kết luận đang bị che | Đồ nội thất sau tường, cột đá trong phòng khác |
| **Static occluder** | Dùng trạng thái hình học ổn định để bake visibility | Tường không thay đổi trong lúc chơi |
| **Dynamic occludee** | Vật có thể di chuyển nhưng có thể bị cull bởi dữ liệu/hệ occlusion tùy cơ chế | NPC trong phòng khuất |

Trong workflow **occlusion culling được bake**, occluder thường cần được xác định phù hợp là tĩnh; khả năng cull đối tượng động và tùy chọn static/occludee phụ thuộc phiên bản Unity, scene setup và renderer pipeline. Kiểm thử **đúng target** thay vì giả định mọi vật di chuyển đều không được cull, hoặc mọi vật che chuyển động đều được bake đúng.

**Cảnh báo:** dữ liệu occlusion bake có thể **sai logic visibility** nếu cửa/vách được bake như occluder kín nhưng lại **mở hoặc biến mất lúc runtime**. Lúc đó vật thể thực sự nhìn thấy có thể bị cull dựa trên trạng thái cũ. Kiểm tra cửa động, tường phá hủy, elevator, procedural geometry và scene additive trước khi đánh dấu occluder static.

## 8. Workflow thiết lập và kiểm chứng occlusion culling

Tên menu và các trường có thể khác giữa Unity versions và render pipelines. Một quy trình học tập thường có:

1. **Dựng scene thử nghiệm** có camera, hai phòng và một bức tường kín giữa chúng.
2. Chọn các tường/khối nhà ổn định để tham gia **occlusion bake/occluder**, và các renderer cần có khả năng bị cull theo workflow của phiên bản.
3. Mở giao diện **Occlusion Culling** trong nhóm Rendering/Window tương ứng của Unity; kiểm tra cài đặt bake, kích thước vùng/độ chính xác và dữ liệu scene.
4. **Bake dữ liệu visibility** nếu project dùng hệ occlusion được tiền tính; đợi quá trình hoàn tất, xác nhận data gắn đúng scene.
5. Trên camera, kiểm tra tùy chọn **Occlusion Culling** có bật. Với Camera API thông thường, trường runtime tương ứng là `Camera.useOcclusionCulling`.
6. Sử dụng chế độ **Visualization**/Scene view của công cụ nếu phiên bản hỗ trợ để xem vật thể nào được đánh dấu visible từ camera.
7. Mở **Frame Debugger** và Profiler: camera ngoài phòng có bỏ được nhiều renderer phía sau tường không?
8. Quay camera qua góc, đi qua cửa và trở lại; xác nhận **không có vật thể nhìn thấy bị cull nhầm**.
9. Thử game build theo scene loading thực tế, đặc biệt khi dùng **additive scenes, Addressables** hoặc procedural level.
10. So số liệu và kiểm tra đúng trên thiết bị đích; nếu không có lợi ích, có thể tắt/bỏ bake để giảm chi phí bộ nhớ và công sức bảo trì.

### Những tham số dễ gây tradeoff

- Độ chi tiết bake cao có thể cull chính xác hơn trong một số cảnh, nhưng tốn **thời gian bake, dữ liệu và bộ nhớ**.
- Bake quá thô có thể bảo thủ, không cull được nhiều vật thể; hoặc cần cấu hình lại vì vùng nhỏ/cửa hẹp không được mô tả tốt.
- Culling quá mạnh không được gây **mất vật thể lộ ra ngay mép cửa**.
- Dữ liệu occlusion được bake cho một cấu trúc scene: thay đổi kiến trúc level, tường, cửa cố định hoặc scene composition có thể cần **bake lại**.

**Không lấy số renderer biến mất trong Scene view làm bằng chứng duy nhất.** Hiệu quả thực cần xem render pass, CPU culling overhead, GPU time và kiểm tra tính đúng đắn ở camera đang chạy.

### Occlusion CPU/GPU và hệ mới

Unity có nhiều cơ chế culling tùy phiên bản và pipeline, gồm **baked occlusion data** và các khả năng **GPU-driven occlusion** ở những tổ hợp version/renderer nhất định. Chúng không phải một nút chung có hành vi giống nhau. Trước khi viết hướng dẫn thao tác chính xác cho dự án, cần xác nhận:

- Phiên bản Unity, render pipeline (Built-in, URP, HDRP) và renderer.
- Tính năng occlusion nào thực sự được hỗ trợ trên target graphics API.
- Đối tượng, shader, instancing và scene structure nào tham gia.
- Chi phí upload data, CPU/GPU culling và độ trễ visibility.

Bài này tập trung vào nguyên lý và quy trình **bake/verify** phổ biến, không giả định mọi dự án đều có cùng loại GPU occlusion query hay hệ render hiện đại.

## 9. Distance culling: giới hạn hiển thị theo ý đồ thiết kế

Nếu vật thể ở **quá xa**, nó có thể không còn mang thông tin quan trọng. Một bụi cỏ cách camera 80 m không cần mô hình 3D nếu ở độ phân giải hiện tại chỉ chiếm vài pixel.

Các nhóm thường có khoảng cách hiển thị khác nhau:

| Nhóm | Ví dụ giới hạn để thử nghiệm | Điều cần kiểm chứng |
| --- | ---: | --- |
| Cỏ và hoa nhỏ | 25–45 m | Có bị bật/tắt gây “đường chân trời cỏ” không? |
| Bụi cây, đá nhỏ | 40–80 m | Silhouette xa có cần LOD/impostor? |
| Cây lớn/cột mốc | 100–250 m | Có quan trọng cho định hướng không? |
| Công trình nền | Xa hơn, dùng HLOD/impostor nếu cần | Bảo toàn hình khối đường chân trời |
| Vật thể gameplay quan trọng | Không chỉ quyết định bằng khoảng cách render | UI marker/AI/collision không mất sai |

Các con số là **giá trị minh họa** cho bài thực hành; không phải tiêu chuẩn của mọi map/thiết bị. Trên mobile camera thấp, culling cỏ 40 m có thể hợp lý; game bắn tỉa tầm xa cần vật thể quan trọng hiển thị xa hơn.

### Ba cách kiểm soát khoảng cách

1. **LODGroup culling:** mức cuối cùng kết thúc khi screen size nhỏ hơn threshold. Ưu điểm: tính tới kích thước projected của object.
2. **Camera.layerCullDistances:** đặt giới hạn theo **layer và khoảng cách camera**, thích hợp nhóm small props/foliage.
3. **Visibility scheduler/CullingGroup/custom gate:** khi cần chính sách theo từng vùng, ưu tiên hoặc số lượng lớn. Cần xử lý vòng đời và chi phí CPU.

**Không dùng `GameObject.SetActive(false)` chỉ để tiết kiệm renderer trong mọi trường hợp.** Cách đó còn tắt script/collider/animation của GameObject và toàn bộ con, có thể phá gameplay, pooling hoặc state. Muốn chỉ ẩn hình ảnh, ưu tiên kiểm soát renderer/camera/LOD với hợp đồng rõ.

### Camera far clip không phải giải pháp duy nhất

Giảm `Camera.farClipPlane` có thể giảm vùng camera vẽ nhưng tác động **mọi đối tượng** theo frustum, bao gồm nhà lớn, địa hình và sky/horizon tùy render setup. Một layer cull khoảng cách riêng cho **SmallProps** thường chính xác hơn khi game vẫn cần nhìn thấy núi hoặc công trình ở xa.

## 10. Ví dụ C#: giới hạn culling theo layer cho một camera

Tạo layer `SmallProps` trong **Tags and Layers**, gán cho những GameObject trang trí **không giữ vai trò quan trọng về silhouette hoặc tương tác**. Ví dụ dùng `Camera.layerCullDistances` để đặt khoảng cách cho layer đó và `Camera.layerCullSpherical` để chọn culling dạng khoảng cách cầu thay vì xử lý lớp khoảng cách theo mặt phẳng camera.

Tạo `CameraDetailDistancePolicy.cs` và gắn vào GameObject **có Camera**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class CameraDetailDistancePolicy : MonoBehaviour
{
    [SerializeField]
    private string detailLayerName = "SmallProps";

    [SerializeField, Min(1f)]
    private float detailCullDistance = 45f;

    [SerializeField]
    private bool useSphericalDistance = true;

    private Camera targetCamera;
    private float[] previousDistances;
    private bool previousSpherical;
    private bool applied;

    private void OnEnable()
    {
        targetCamera = GetComponent<Camera>();

        int layer = LayerMask.NameToLayer(detailLayerName);
        if (layer < 0)
        {
            Debug.LogError(
                "Distance culling layer not found: " +
                detailLayerName, this);
            enabled = false;
            return;
        }

        // Một array có 32 phần tử ứng với 32 Unity layers.
        float[] existing = targetCamera.layerCullDistances;
        if (existing == null || existing.Length != 32)
        {
            Debug.LogError(
                "Camera layer culling distances unavailable.",
                this);
            enabled = false;
            return;
        }

        previousDistances = (float[])existing.Clone();
        previousSpherical = targetCamera.layerCullSpherical;

        // Không sửa array lưu backup.
        float[] modified = (float[])existing.Clone();
        modified[layer] = detailCullDistance;

        targetCamera.layerCullDistances = modified;
        targetCamera.layerCullSpherical =
            useSphericalDistance;

        applied = true;
    }

    private void OnDisable()
    {
        if (!applied || targetCamera == null)
            return;

        targetCamera.layerCullDistances =
            previousDistances;

        targetCamera.layerCullSpherical =
            previousSpherical;

        applied = false;
    }

    private void OnValidate()
    {
        detailCullDistance =
            Mathf.Max(1f, detailCullDistance);
    }
}
```

### Thiết lập và kiểm thử

1. Tạo layer `SmallProps` và gán cho các đá nhỏ/cỏ trang trí cần culling xa.
2. Giữ player, enemy, trigger gameplay và cột mốc quan trọng ở layer khác.
3. Gắn script vào camera gameplay và để `detailCullDistance=45` m làm mốc thử.
4. Chạy Game view: cho camera đi từ 30 m đến 60 m, quan sát props xuất hiện/biến mất.
5. Thử camera khác (minimap, cutscene, reflection nếu có): **layerCullDistances áp dụng theo camera**, không tự áp hết mọi camera.
6. Tắt component rồi bật lại để kiểm tra thiết lập cũ được phục hồi.
7. Kiểm tra gameplay: vật thể trang trí bị ẩn **không được làm logic cần thiết biến mất**; nếu nó có collider hoặc event, phải có thiết kế riêng.

### Điều code này không tự làm

- Không tạo layer; layer phải có sẵn trong project.
- Không cập nhật live nếu bạn sửa `detailCullDistance` trong Inspector lúc component đã enabled; cần reapply có chủ đích hoặc toggle component khi thử.
- Không làm fade mềm ở ngưỡng 45 m: bụi cỏ có thể **pop**. Muốn mượt hơn, dùng culling distance kèm vegetation shader fade/LOD hoặc hệ visibility có hysteresis.
- Không gỡ GameObject, không dừng AI hay physics; camera chỉ quyết định việc **culling cho kết quả render** theo hệ hỗ trợ.
- Không bảo đảm **shadow passes** và camera khác đều áp dụng cùng quy tắc distance cull; phải xem pipeline thực.
- Khôi phục mảng cũ trên `OnDisable` là một chính sách **exclusive ownership**. Nếu script khác sửa `layerCullDistances` khi component này đang hoạt động, thao tác restore có thể ghi đè thay đổi đó. Trong sản phẩm thật, dùng **một Camera Culling Policy Service** làm chủ giá trị thay vì nhiều script cùng ghi.

## 11. Phối hợp LOD, occlusion và distance trong một scene

Một cách xây scene thực tế:

```text
Camera Gameplay
│
├── Vùng gần (0–25 m)
│   ├── LOD0 cho props quan trọng
│   ├── Cỏ thật / foliage tương tác nếu cần
│   └── Shadow chất lượng cao theo policy
│
├── Vùng trung bình (25–80 m)
│   ├── LOD1, mesh giảm chi tiết
│   ├── Occlusion nếu có tường/nhà che
│   └── SmallProps có thể cull từ 45 m
│
├── Vùng xa (80–250 m)
│   ├── LOD2, cây/công trình còn nhận diện được
│   ├── HLOD/impostor cho các cụm lớn
│   └── Culling theo screen coverage và camera
│
└── Xa hơn
    ├── Distant terrain/horizon theo thiết kế
    └── Không vẽ decorative props không cần thiết
```

### Thứ tự ra quyết định phù hợp

1. **Đầu tiên xác định tầm quan trọng thị giác/gameplay**: đâu là player, enemy, cover, landmark, nền trang trí?
2. **LOD:** giữ hình khối vật thể còn quan trọng khi xa, giảm chi tiết nhỏ.
3. **Distance:** chỉ cull hoàn toàn những gì thiết kế cho phép biến mất.
4. **Occlusion:** với phòng/tường/khối nhà kín, loại bỏ renderer đang bị che.
5. **Shadow/transparent:** nếu GPU vẫn chậm, profile riêng shadow and fill-rate.
6. **Kiểm chứng:** frame time GPU, frame time CPU, draw calls, triangle counts, memory, popping và hành vi.

Không luôn phải bật cả ba kỹ thuật. Một bản đồ nhỏ, ít geometry có thể không cần occlusion bake. Một open world nhiều cây có thể hưởng lợi lớn từ vegetation LOD/instancing và khoảng cách cull nhưng ít lợi từ occluder tĩnh.

### Cảnh nhiều camera

- **Minimap camera** có thể cần render props theo chính sách khác, thậm chí chỉ hiển thị icon/map layers.
- **Cinematic camera** dùng FOV khác nên LODGroup có thể chọn mức khác.
- **Reflection cameras/planar reflections** có thể tạo passes bổ sung; chi phí vẫn phải profile.
- **Split-screen/XR** có nhiều camera/eyes và view khác nhau; một khoảng distance cull cứng cho tất cả có thể không phù hợp.

## 12. HLOD, billboard và impostor khi vật thể rất xa

`Hierarchical LOD (HLOD)` là ý tưởng **gom một nhóm vật thể thành đại diện đơn giản hơn ở xa**. Ví dụ một dãy 30 nhà có thể dùng hàng trăm renderer khi camera ở gần, nhưng ở rất xa được thay bằng một nhóm mesh/texture đại diện.

| Kỹ thuật | Phù hợp | Đánh đổi |
| --- | --- | --- |
| **LOD mesh cho từng object** | Cây, đá, props, nhân vật | Vẫn có nhiều renderer riêng ở xa |
| **HLOD theo cluster/cell** | Thành phố, dãy nhà, quần thể props | Build pipeline và streaming phức tạp; chuyển cluster có thể pop |
| **Billboard** | Cây/biển hiệu ở rất xa | Có thể sai hình khối khi nhìn từ góc khác |
| **Impostor có nhiều hướng nhìn** | Công trình/cây xa, cần giữ vẻ ngoài | Texture memory, artifacts ánh sáng/chuyển góc |
| **Distance cull hoàn toàn** | Cỏ nhỏ, vật trang trí không quan trọng | Có thể tạo đường ranh bật/tắt |

Không giả định Unity cung cấp **HLOD tự động giống nhau** ở mọi phiên bản/Render Pipeline. Có thể dùng công cụ hoặc quy trình xử lý asset do project chọn; phải kiểm tra tương thích với material, shadow, lightmap, streaming và occlusion data.

### Billboard có thể đổi bài toán từ triangles sang pixels

Một billboard chỉ có hai tam giác nhưng mang texture lớn với vùng alpha trong suốt. Nếu có nhiều lớp cây/bụi chồng nhau, GPU vẫn phải shading các fragment và xử lý alpha/cutout. Vì vậy cần đo:

- **Overdraw** của foliage.
- Texture resolution và mipmaps.
- Shader cutout/transparent passes.
- Shadow caster material và mức độ nhận/đổ bóng.
- Camera distance và số lượng billboard visible.

“Chỉ còn hai tam giác” **không đồng nghĩa GPU gần như miễn phí**.

## 13. Batching, bóng đổ và vật liệu có thể thay đổi kết quả

### LOD và batching

Unity có những kỹ thuật như **SRP Batcher**, GPU instancing, static/dynamic batching và hệ render GPU-driven tùy pipeline/version. Chúng giảm loại chi phí khác nhau:

- **LOD:** giảm độ phức tạp renderer được chọn theo mức nhìn.
- **Instancing:** nhiều instance cùng mesh/material phù hợp có thể chia sẻ draw submission.
- **SRP Batcher:** tối ưu CPU setup cho các shader/material tương thích trên SRP.
- **Static batching:** có thể giảm một số overhead nhưng thường đánh đổi bộ nhớ và xử lý geometry theo mô hình riêng.
- **Occlusion:** cull những gì không cần render theo view.

Một thay đổi material ở LOD1 có thể làm mất instancing/ảnh hưởng batching. Một LOD2 nhiều renderer hơn LOD1 dù ít triangles hơn có thể làm draw-call overhead tăng. **So cả CPU render thread và GPU time**, không chỉ `Tris`.

### Bóng đổ của object xa

Ngay cả khi main camera dùng LOD thấp, **shadow map** có thể vẫn có chi phí đáng kể tùy cấu hình. Cân nhắc:

1. Giảm **shadow distance** theo target quality/pipeline.
2. Chỉ cho phép một số nhóm renderers cần cast shadows ở xa.
3. Sử dụng mesh caster đơn giản hơn nếu hỗ trợ/thiết kế cho phép.
4. Giảm số shadow-casting lights và shadow cascades khi phù hợp.
5. Kiểm tra artifact: bóng của cây/cột mốc bị bật/tắt, thiếu bóng gần player, self-shadow quá khác giữa LOD.

Đừng gắn `ShadowCastingMode.Off` lên tất cả LOD2 một cách máy móc nếu game cần bóng để nhận biết chiều sâu hay hướng vật thể. Chạy A/B trên thiết bị đích.

### Transparent VFX và UI

Một scene GPU-bound do hàng ngàn hạt trong suốt hoặc UI alpha overdraw có thể **không cải thiện đáng kể** sau khi thiết lập occlusion/LOD cho tường đá. Trước khi tối ưu, dùng Profiler/Frame Debugger để xác định chi phí theo **opaque, shadow, transparent, postprocessing**. Tối ưu đúng pass chiếm nhiều thời gian mới có ý nghĩa.

## 14. Kiểm thử bằng Unity Profiler và Frame Debugger

### Một quy trình đo nhất quán

1. Dựng scene test có số lượng renderer và camera path cố định; lưu build ID và quality setting.
2. Đo **baseline** khi chưa giảm LOD/occlusion/distance, nhưng giữ những hệ khác giống nhau.
3. Bật **LOD** riêng; đo triangles, draw calls, CPU/GPU frame time và popping.
4. Bật **occlusion** khi có dữ liệu bake hợp lệ; đo draw calls ở các vị trí bị tường che và chi phí culling.
5. Bật **distance policy** cho SmallProps; kiểm tra props biến mất đúng ngưỡng và ảnh hưởng CPU/GPU.
6. Bật kết hợp; đo lại và so với baseline.
7. Di chuyển camera theo **cùng tuyến đường**; kiểm tra khu vực có nhiều đối tượng chuyển LOD đồng thời.
8. Thử nhiều camera, quality tiers, các renderer path/graphics API mà sản phẩm hỗ trợ.
9. Đo **player build trên thiết bị đích**, không dùng Game view Editor làm kết quả cuối.
10. Kiểm tra gameplay: collider, AI, audio, save state và occlusion/LOD không làm mất chức năng khi chỉ muốn ẩn hình.

### Công cụ nên dùng đúng câu hỏi

| Công cụ | Giúp trả lời | Không nên suy ra |
| --- | --- | --- |
| **Profiler CPU Usage** | Culling, render submission, scripting có tốn CPU? | GPU time từ mỗi dòng CPU marker |
| **Profiler GPU Usage** (khi platform hỗ trợ) | Pass nào tốn GPU? | Mọi thiết bị đều có GPU timings chính xác |
| **Frame Debugger** | Renderer/draw calls/passes nào được gửi? | Thời gian GPU cuối cùng chỉ từ số draw calls |
| **Rendering Statistics** | Batches, triangles, verts trong view | Toàn bộ GPU workload hoặc overdraw |
| **Scene/LOD preview** | Chuyển mức có đẹp hay pop? | Tốc độ thật của Player build |
| **Occlusion visualization** | Renderer bị occluded như dự kiến? | Lợi ích CPU/GPU không cần đo |
| **GPU capture/platform tools** | Overdraw, bandwidth, shader/driver cost | Chi phí CPU gameplay nói chung |

### Đọc số liệu theo điều kiện thử nghiệm

Để so sánh có ý nghĩa, giữ giống nhau:

- Resolution/render scale, frame cap, VSync.
- Camera transform, FOV, culling mask, đường di chuyển.
- Chất lượng ánh sáng/shadow, graphics API.
- Tập object active, animation và VFX đang phát.
- Thời gian warm-up và độ dài bài đo.
- Tình trạng nhiệt/power mode trên mobile.

Một screenshot có “triangles giảm” là tín hiệu tốt cho geometry, nhưng chưa chứng minh **GPU-bound bottleneck** đã được xử lý.

## 15. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| LOD đổi tạo “nháy” silhouette | Mesh khác pivot/bounds hoặc ngưỡng quá gần | Đồng bộ pivot, điều chỉnh thresholds/fade |
| Camera đứng yên nhưng LOD rung | Bounds animation/scale thay đổi, camera jitter | Kiểm tra bounds, transition policy/hysteresis |
| LOD thấp trông đen hoặc quá sáng | Normal/tangent/lightmap/material khác | Đối chiếu shader và lighting |
| Dither cross-fade thành nhiều hạt | Fade shader/TAA/MSAA/resolution không phù hợp | Kiểm tra fade mode và shader support |
| Vừa bật LOD GPU time không giảm | Bottleneck là pixel/shadow/CPU khác | Profile đúng pass, không chỉ triangles |
| LOD2 giảm triangles nhưng draw calls tăng | Thêm submesh/material/passes | Giảm renderer/material hoặc chỉnh shader |
| Props biến mất quá sớm | Layer cull distance hoặc LOD threshold quá gần | Kiểm tra layer, camera, bounds và quality LOD Bias |
| Cỏ bật/tắt thành vòng rõ | Culling cứng không có fade | Vegetation fade/hysteresis, chọn khoảng cách |
| Sau bake occlusion, vật thể trong phòng biến mất sai | Cửa/tường động bị bake như occluder tĩnh | Sửa static flags, rebake và test cửa mở |
| Occlusion không cull gì | Chưa bake, camera không bật, object setup sai | Kiểm tra dữ liệu scene/camera/visualization |
| Occlusion bật nhưng FPS kém hơn | Cảnh mở, lợi ích thấp, culling overhead | So A/B, cân nhắc tắt |
| Scene additive bị thiếu occlusion | Dữ liệu bake/scene composition không tương thích | Kiểm tra workflow scene và bake lại đúng |
| Culling làm enemy ngừng hoạt động | Tắt GameObject thay vì chỉ renderer | Tách simulation/gameplay khỏi render visibility |
| Đổi scene xong camera distance culling không đúng | Script owner/camera reference thay đổi | Reapply policy trên camera đúng |
| Minimap mất landmarks | Dùng cùng culling policy với camera gameplay | Camera-specific layers/distances |
| Shadow xa vẫn tốn GPU | Shadow distance/casters/passes riêng | Profile shadow passes, chỉnh target quality |
| Billboard hai tam giác vẫn chậm | Alpha overdraw hoặc texture lớn | GPU capture/overdraw, tối ưu shader/coverage |
| Test Editor nhanh, mobile chậm | API, fill-rate, bandwidth, thermal khác | Test Player build, đo sau warm-up |

**Cách debug hiệu quả:** xác định object có nằm trong frustum không → layer/distance policy → LODGroup và thresholds → occlusion status/bake → renderer/material/shadow passes → Profiler và GPU capture. Chỉ đổi **một giả thuyết mỗi lượt** để biết thay đổi nào thực sự có tác dụng.

## 16. Ma trận kiểm thử LOD, occlusion và distance

Tạo scene `GpuVisibilityLab` gồm 400 cột đá có ba mesh LOD, một dãy phòng có tường kín, 100 bụi cỏ thuộc `SmallProps`, camera gameplay và camera minimap nếu dự án có.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **GPU-01** | Mở scene ở camera gần cột | LOD0 được chọn, silhouette đúng |
| **GPU-02** | Di camera qua ngưỡng LOD0/1/2 | Không có teleport/popping nghiêm trọng |
| **GPU-03** | Đổi FOV/zoom | LOD đổi theo projected size, không theo một khoảng cách cố định |
| **GPU-04** | Đổi Quality LOD Bias | Ngưỡng hiệu lực thay đổi có kiểm soát |
| **GPU-05** | Cross Fade ở nhiều camera speeds | Không có dither artifact khó chấp nhận |
| **GPU-06** | 80 LOD0, 160 LOD1, 160 LOD2 | Số tam giác danh nghĩa là 1.264.000, giảm 68,4% |
| **GPU-07** | Camera quay khỏi các cột | Frustum culling bỏ renderer ngoài view |
| **GPU-08** | Camera nhìn phòng sau tường kín | Occlusion bake cull đối tượng bị che theo hỗ trợ |
| **GPU-09** | Mở cửa/tường thay đổi khi runtime | Không cull sai vật thể lộ ra |
| **GPU-10** | Chạy không có occlusion data/bật/tắt camera culling | Hiểu rõ sự khác biệt, không báo PASS khi bake thiếu |
| **GPU-11** | Gán layer SmallProps và cull 45 m | Cỏ/props xa bị ẩn đúng; gameplay giữ nguyên |
| **GPU-12** | Tắt/bật CameraDetailDistancePolicy | Layer cull distances/spherical mode được phục hồi |
| **GPU-13** | Camera minimap hoặc camera phụ | Chính sách culling khác được kiểm chứng |
| **GPU-14** | So opaque vs transparent overdraw | Biết phần nào còn GPU-bound |
| **GPU-15** | Kiểm tra shadow pass và LOD | Không mất bóng quan trọng, đo chi phí |
| **GPU-16** | Spawn 400 props, đổi scene/load additive | Không mất reference/bake data/lỗi visibility |
| **GPU-17** | Đo CPU render thread, GPU frame time, memory và triangles | Có số liệu so baseline–LOD–occlusion–distance |
| **GPU-18** | Chạy Player build trên thiết bị đích đủ thời gian | Visibility đúng, frame time ổn định, không thermal regression |

**Không coi GPU-17/GPU-18 đã đạt chỉ vì các công thức đúng.** Test hiệu năng phải dùng dữ liệu đo thực tế; test camera/occlusion phải kiểm tra hình ảnh với cửa mở, cảnh rộng và các góc nhìn đặc biệt.

## 17. Bài tập tổng hợp: tối ưu arena và khu phòng bên cạnh

**Bối cảnh:** một game 3D trong **GAME_UNITY** có arena ngoài trời nối với ba phòng qua hành lang. Arena chứa **400 cột đá** giống nhau, mỗi cột có mesh LOD0=10.000 tam giác, LOD1=2.500 tam giác, LOD2=400 tam giác. Camera phối cảnh vertical FOV=60°. Cột mẫu cao 2 m, một lần thử đặt ở khoảng cách 20 m. Theo camera đang xét, **80 cột thuộc LOD0, 160 cột LOD1, 160 cột LOD2**. Có thêm 100 bụi cỏ trang trí dùng layer `SmallProps`, dự định cull ở **45 m**. Phòng bên kia tường có nhiều đồ đạc và dữ liệu occlusion được bake trong một phiên bản thử nghiệm.

### Nhiệm vụ thực hành

1. Tạo `LODGroup` cho prefab cột đá, dùng ba mesh có cùng pivot và material tương thích. Đặt các ngưỡng minh họa **0,40 / 0,15 / 0,05**; kiểm tra cull dưới ngưỡng cuối.
2. Tính số tam giác khi tất cả dùng LOD0.
3. Tính số tam giác cho phân bố **80/160/160** và tỷ lệ giảm danh nghĩa.
4. Với cột cao 2 m ở 20 m, FOV 60°, tính `h_relative` xấp xỉ và suy mức LOD theo ngưỡng.
5. Thử Cross Fade rồi đổi camera nhanh qua ranh giới; ghi nhận nơi popping hoặc dither artifact xuất hiện.
6. Gắn `CameraDetailDistancePolicy`, tạo layer `SmallProps` và kiểm tra cỏ ở khoảng 30 m và 60 m. Thử camera khác có chính sách độc lập.
7. Bake occlusion cho tường kín; kiểm chứng đồ đạc trong phòng phía sau có thực sự bị loại khỏi các draw calls tương ứng không.
8. Biến một cửa phòng thành cửa động có thể mở; giải thích vì sao không được dùng trạng thái “cửa kín” cố định để cull đồ đang lộ ra.
9. Thử một phiên bản không occlusion, một bản có occlusion, một bản có thêm LOD/distance; giữ camera và quality settings như nhau.
10. Đo CPU render thread, GPU frame time, shadow passes, draw calls, triangles và memory. Chỉ kết luận kết quả khi có số đo trên target.
11. Thử một billboard/impostor ở xa; đánh giá số triangle giảm nhưng transparent overdraw có thể tăng.
12. Thực hiện GPU-01 đến GPU-18, lưu bằng chứng về ảnh, build ID, cấu hình camera, Profiler và những ca chưa kiểm chứng.

### Tự đối chiếu

**A. Nếu 400 cột đều là LOD0, bao nhiêu tam giác?**

\[
400\times10\,000=4\,000\,000
\]

**B. Phân bố ba LOD trong đề bài có bao nhiêu tam giác?**

\[
80\times10\,000+
160\times2\,500+
160\times400
=1\,264\,000
\]

Tỷ lệ giảm danh nghĩa:

\[
(4\,000\,000-1\,264\,000)/4\,000\,000
=0{,}684=68{,}4\%
\]

**C. Cột 2 m ở 20 m, FOV 60° có kích thước projected xấp xỉ bao nhiêu?**

\[
h\approx\frac{2}{2\times20\times\tan30^\circ}
\approx0{,}0866=8{,}66\%
\]

Theo ngưỡng minh họa 0,40/0,15/0,05, vật thể nằm ở **LOD2**. Đây là mô hình xấp xỉ, còn `LODGroup` thực tế xét bounds và các settings.

**D. Có thể tuyên bố GPU nhanh hơn 68,4% không?**

Không. Đây là **tỷ lệ giảm triangle count của nhóm cột**. GPU time còn phụ thuộc fragment shaders, overdraw, draw calls, shadows, memory bandwidth, các renderer khác và tình trạng CPU/GPU bottleneck.

**E. Tại sao cỏ 60 m có thể biến mất nhưng AI không được tắt theo?**

`Camera.layerCullDistances` điều khiển khả năng hiển thị của camera đối với layer; nó không phải cơ chế dừng toàn bộ simulation. Những đối tượng gameplay phải được phân lớp/điều phối đúng. Không dùng `SetActive(false)` không có hợp đồng khi chỉ muốn ẩn trang trí.

**F. Tường kín che đồ nhưng player vẫn thấy hình qua cửa đang mở: cần làm gì?**

Occlusion data tĩnh không được giả định một cửa động luôn kín. Cần cấu hình occluders/bake hợp với trạng thái runtime hoặc dùng cơ chế visibility thích hợp cho geometry động; kiểm chứng không cull sai các vật thể lộ ra.

**G. Khi nào nên không dùng occlusion bake?**

Khi scene rất mở, ít vật che kín, culling overhead/dữ liệu bake vượt lợi ích hoặc procedural layout thay đổi khiến dữ liệu không còn phù hợp. Quyết định dựa trên test tính đúng và **Profiler trên thiết bị đích**.

## 18. Ghi nhớ

- **Frustum culling** bỏ đối tượng ngoài vùng camera; **occlusion** bỏ đối tượng bị che; **distance** bỏ đối tượng quá xa; **LOD** chọn chi tiết phù hợp của đối tượng còn được vẽ.
- **LODGroup dựa trên kích thước chiếu lên màn hình**, không phải một khoảng cách thế giới cố định. Bounds, FOV, LOD Bias và camera có thể làm mức chọn khác nhau.
- **Mesh LOD tốt giữ silhouette, pivot, material/lighting nhất quán**; không chỉ giảm đều số triangle.
- **Cross Fade** giảm popping nhưng có thể tốn thêm geometry/shading trong vùng chuyển và cần shader hỗ trợ.
- **Baked occlusion** phù hợp phòng, tường, khối nhà tĩnh; geometry động và scene additive đòi kiểm chứng kỹ.
- **Khoảng cách hiển thị phải dựa trên vai trò vật thể**; đừng tắt simulation khi chỉ muốn cull renderer.
- **HLOD/impostor** giúp xử lý cụm rất xa, nhưng texture/alpha overdraw có thể trở thành bottleneck.
- **LOD, batching, shadows và occlusion phối hợp nhưng giải quyết chi phí khác nhau**; đừng lấy một chỉ số triangle/draw calls làm kết luận tổng thể.
- **Mọi lựa chọn phải được đo và kiểm thử:** GPU/CPU frame time, visual correctness, memory, camera khác nhau và thiết bị đích.

Câu hỏi quan trọng nhất khi tối ưu GPU trong **GAME_UNITY** là: **“Vật thể này có thực sự cần được vẽ từ camera hiện tại không; nếu cần, mức chi tiết nào đủ giữ chất lượng hình ảnh mà không lãng phí tài nguyên?”** Thiết kế LOD, occlusion culling và khoảng cách hiển thị theo câu hỏi đó giúp giảm công việc render có chủ đích, không đánh đổi sai hành vi gameplay và vẫn kiểm soát được kết quả qua Profiler trên thiết bị đích.
