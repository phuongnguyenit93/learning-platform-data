# Hiểu luồng từ camera, hình học, vật liệu đến ảnh cuối

## Mục tiêu học tập

Khi một GameObject có mặt trong **Hierarchy** nhưng không hiện trong Game view, hoặc một tấm kính được vẽ sai thứ tự, người mới học Unity thường thử đổi shader, thêm đèn hoặc tăng chất lượng mà chưa biết vấn đề nằm ở **bước nào của quá trình dựng hình**. Render pipeline là chuỗi công việc biến nội dung scene thành những pixel cuối cùng trên màn hình; hiểu chuỗi này giúp chẩn đoán đúng lỗi, chọn URP/HDRP/Built-in và đo hiệu năng trên thiết bị đích.

Bài thuộc chương **Render pipeline** của module **GAME_UNITY**, nơi bạn phát triển trò chơi bằng scene, GameObject/prefab, C# và MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng. Trọng tâm bài là **luồng dữ liệu hình ảnh**: vật lý có thể di chuyển nhân vật, nhưng chính Camera, Renderer, Mesh, Material, Shader và GPU mới quyết định nhân vật được vẽ ra sao.

Sau bài học, bạn có thể:

1. Mô tả đường đi **scene → camera/culling → hình học → shader/vật liệu → các lượt vẽ → hậu kỳ → ảnh cuối**.
2. Phân biệt **GameObject/Transform**, **Mesh/MeshRenderer hoặc SpriteRenderer**, **Material** và **Shader**.
3. Giải thích frustum culling, layer mask, depth test, opaque/transparent và ánh sáng/bóng.
4. Nhận diện điểm khác nhau giữa **Built-in Render Pipeline**, **URP** và **HDRP** mà không đồng nhất các API của chúng.
5. Dùng **Frame Debugger**, Profiler và một script C# chẩn đoán để lần theo một vật thể không hiển thị.
6. Kiểm thử hình ảnh cùng ngân sách CPU/GPU thực tế trên bản build thiết bị đích.

> **Mô hình tư duy:** Scene là dữ liệu mô tả; Camera quyết định góc nhìn và kết quả cần tạo; Render Pipeline tổ chức các lượt vẽ; Shader và trạng thái GPU quyết định pixel; hậu kỳ và cách xuất hình biến các buffer trung gian thành ảnh người chơi nhìn thấy.

---

## 1. Bức tranh toàn cảnh của một khung hình

Unity mô tả render pipeline ở mức cao gồm **culling**, **rendering** và **post-processing**. Để hiểu các bước bên trong, có thể hình dung:

~~~mermaid
flowchart TD
    A["Scene: Transform, Mesh, Renderer,<br/>Material, Light, Camera"] --> B["Chọn Camera và target"]
    B --> C["Culling: layer, frustum,<br/>occlusion nếu cấu hình"]
    C --> D["Chuẩn bị shadow/depth<br/>và danh sách draw"]
    D --> E["Vẽ geometry opaque<br/>bằng Shader/Material"]
    E --> F["Các lượt vẽ bổ sung:<br/>sky, transparent, VFX..."]
    F --> G["Post-processing / AA<br/>tone mapping nếu bật"]
    G --> H["Compositing UI, camera khác,<br/>final blit tùy pipeline"]
    H --> I["Display hoặc RenderTexture"]
~~~

**Sơ đồ là mô hình khái niệm, không phải lịch pass bắt buộc.** Unity có thể tạo shadow map trước các lượt tô màu, render depth prepass, G-buffer, depth copy, motion vectors, opaque texture hoặc resolve MSAA; URP/HDRP có thể tối ưu/reorder/merge pass, còn UI và nhiều camera có đường tổng hợp riêng. Một Render Feature hoặc custom pass cũng có thể làm thay đổi thứ tự. Hãy dùng **Frame Debugger** để xem thứ tự thực tế của frame trong đúng project.

### Đầu vào và đầu ra

| Đầu vào | Đóng góp |
| --- | --- |
| `Transform` | Vị trí, xoay, scale; chuyển các đỉnh mesh từ local space sang world space. |
| `MeshFilter`/`SkinnedMeshRenderer` hoặc dữ liệu sprite | Hình học: đỉnh, tam giác, normals, UV, skinning. |
| `MeshRenderer`/`SpriteRenderer` | Renderer quyết định việc hiển thị mesh/sprite, material và các tùy chọn vẽ. |
| `Material` | Chọn shader và giá trị tham số như màu, texture, metallic, smoothness. |
| `Shader` | Chương trình và trạng thái GPU: biến đổi đỉnh, tính màu, depth/blend và các pass. |
| `Light`, shadow, reflection/probe | Dữ liệu chiếu sáng và phản xạ được pipeline/shader dùng theo cấu hình. |
| `Camera` | View/projection, clipping planes, layer mask, viewport, HDR và render target. |
| Pipeline/Renderer Asset | Quyết định các render pass và khả năng hỗ trợ, nhất là trong URP/HDRP. |

**Một GameObject tồn tại không đồng nghĩa nó được vẽ.** GameObject không có thành phần renderer phù hợp sẽ không tự biến thành pixel; một collider 3D/2D dùng cho vật lý cũng không phải mesh nhìn thấy được.

## 2. Built-in, URP và HDRP: cùng mục tiêu, cách thực hiện khác nhau

| Pipeline | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| **Built-in Render Pipeline** | Pipeline truyền thống của Unity, tùy biến pipeline hạn chế hơn SRP; được dùng nhiều trong dự án kế thừa. | Duy trì project cũ hoặc phụ thuộc shader/plugin Built-in. |
| **Universal Render Pipeline (URP)** | SRP hỗ trợ nhiều nền tảng, có Pipeline Asset, Renderer Asset/Renderer Features, nhiều tùy chọn chất lượng. | Game mobile, PC, console, 2D/3D khi muốn cân bằng khả năng và hiệu năng. |
| **High Definition Render Pipeline (HDRP)** | SRP hướng tới đồ họa chất lượng cao với tập tính năng dành cho phần cứng hỗ trợ. | Dự án PC/console cấu hình cao và yêu cầu chất lượng/ánh sáng phức tạp. |
| **Custom SRP** | Tự định nghĩa các bước culling/draw và quản lý render pipeline. | Khi có yêu cầu thật sự đặc thù và đội có kinh nghiệm đồ họa. |

**Không có pipeline "tự động nhanh nhất" cho mọi scene.** Độ phức tạp shader, số đèn, độ phân giải, post-processing, overdraw, băng thông bộ nhớ, cấu hình GPU và chất lượng asset quyết định hiệu năng thực tế.

### Pipeline đang dùng được chọn ở đâu?

Trong Unity 6, **Project Settings > Graphics** có Render Pipeline Asset mặc định; **Project Settings > Quality** có thể ghi đè bằng Render Pipeline Asset riêng cho từng mức chất lượng. Nếu cả hai không gán SRP Asset, Unity dùng **Built-in**. Với URP, Render Pipeline Asset và Renderer Asset điều khiển các lựa chọn như bóng, HDR, renderer features và đường rendering phù hợp phiên bản.

**Thận trọng khi chuyển pipeline:** material/shader Built-in không mặc định tương thích URP/HDRP; shader có thể hiện **màu hồng/magenta** vì không tìm thấy pass/shader hỗ trợ. Đổi asset pipeline không phải là bước nâng cấp không mất mát: phải kiểm tra material converter, shader tự viết, post-processing, ánh sáng, VFX, UI và mọi camera.

Tài liệu: [Render pipelines](https://docs.unity3d.com/Manual/render-pipelines.html), [Change or detect the active render pipeline](https://docs.unity3d.com/6000.1/Documentation/Manual/srp-setting-render-pipeline-asset.html).

## 3. Camera: góc nhìn, tập đối tượng và ảnh đích

Camera có ít nhất bốn vai trò:

1. **Xác định không gian nhìn:** camera có vị trí/hướng và phép chiếu **Perspective** hoặc **Orthographic**.
2. **Giới hạn hình học có khả năng nhìn thấy:** near/far clipping planes và **view frustum**.
3. **Chọn nhóm đối tượng bằng layer:** `Camera.cullingMask` và cấu hình occlusion culling nếu dùng.
4. **Chọn nơi ghi ảnh:** màn hình/backbuffer hoặc một **RenderTexture** qua `Camera.targetTexture`.

### 3.1. Vì sao vật thể biến mất?

Cần kiểm từng tầng:

| Trường hợp | Kết quả / ý nghĩa |
| --- | --- |
| GameObject inactive hoặc Renderer disabled | Không được vẽ theo cấu hình thông thường. |
| Camera culling mask không chứa Layer của object | Camera bỏ object dù nó đứng trước mắt. |
| Object ngoài frustum hoặc trước near/bên ngoài far | Không qua bước xét vùng nhìn của camera. |
| Object bị vật opaque phía trước che | Có thể bị depth test/occlusion loại pixel; **khác** việc nằm ngoài frustum. |
| Shader không có pass tương thích pipeline | Có thể hiện magenta hoặc không vẽ đúng; không phải lỗi Transform. |
| Material transparent với alpha gần 0 | Pixel có thể trong suốt dù renderer đã có draw. |
| Object có Renderer, nhưng camera vẽ sang RenderTexture khác | Game view không nhất thiết đang xem đúng target. |

**Culling Mask khác với Physics Layer Collision Matrix.** Cùng một Layer có thể tham gia physics nhưng bị camera bỏ qua; đổi Camera Culling Mask không làm Collider biến mất trong Physics2D/Physics3D.

**Renderer.isVisible cũng không đồng nghĩa "camera gameplay chính nhìn thấy".** Thuộc tính này có thể phản ánh khả năng hiển thị bởi các camera khác, kể cả Scene view; dùng kiểm tra riêng frustum/layer khi chẩn đoán camera cụ thể.

### 3.2. Perspective và Orthographic

- Với **Perspective**, vật thể ở xa thường chiếm ít diện tích màn hình hơn; phù hợp phần lớn game 3D.
- Với **Orthographic**, kích thước hiển thị không giảm theo khoảng cách theo cách của perspective; thường dùng 2D/isometric và một số camera UI.
- Cả hai đều phải xử lý vùng clipping, độ sâu, renderer và quy tắc sorting; **Orthographic không có nghĩa vật thể không thể bị che**.

Về toán học, một đỉnh mesh ở local space trải qua phép biến đổi:

\[
p_{\mathrm{clip}} = P\,V\,M\,p_{\mathrm{local}},
\]

trong đó `M` là ma trận model (Transform), `V` là view (Camera), `P` là projection. Sau clipping và phép chia phối cảnh phù hợp, GPU đưa hình học tới tọa độ màn hình để rasterize. Đây là mô hình toán khái quát; Unity và GPU có quy ước ma trận/coordinate/API cụ thể mà lập trình shader phải tuân theo.

### 3.3. Nhiều camera và UI

Một scene có thể có camera gameplay, minimap, camera cinematic hoặc camera render vào RenderTexture cho màn hình trong game. Mỗi camera có thể có **culling, target, clear/depth** và viewport riêng, làm phát sinh công việc render bổ sung.

Trong URP, **Camera Stacking** dùng Base Camera và Overlay Camera theo cấu hình Renderer; không áp đặt cùng một quy tắc như Built-in hay HDRP. Với Canvas:

- **Screen Space - Overlay** được tổng hợp với kết quả hiển thị theo cơ chế UI, không nên giả định các phần tử này cùng chịu post-processing của camera gameplay.
- **Screen Space - Camera** và **World Space** dùng camera/không gian theo cấu hình, có thể chịu sự che khuất/composition khác.
- UI nhìn thấy ở sai độ sâu thường do sorting mode, canvas, camera và vật liệu UI, không phải do physics.

## 4. Hình học: từ mesh tới danh sách draw

Đối với object 3D tĩnh, một mô hình phổ biến là:

~~~text
GameObject
├── Transform                 (model matrix)
├── MeshFilter                (Mesh asset)
├── MeshRenderer              (Material array, shadows, flags)
└── Collider (nếu gameplay cần va chạm)
~~~

- **Vertex** chứa dữ liệu như vị trí, normal, UV, color và bone weights (nếu rigged).
- **Triangle/index buffer** xác định các mặt cần rasterize.
- **MeshFilter** chỉ định mesh; **MeshRenderer** và material biến hình học thành draw.
- **SkinnedMeshRenderer** còn xử lý biến dạng theo xương; sprite dùng `SpriteRenderer` và pipeline 2D tương ứng.
- **Submesh/material slot** và shader pass có thể khiến một object phát sinh nhiều draw; "1 GameObject = 1 draw call" là giả định sai.

### 4.1. Culling có nhiều loại

**Frustum culling:** loại Renderer có bounds nằm ngoài vùng nhìn. Kể cả đã có bounds trong frustum, một phần mesh vẫn có thể bị cắt bởi near/far plane hoặc biên màn hình trong giai đoạn GPU.

**Occlusion culling:** cố giảm render các object nằm hoàn toàn sau vật che lớn, tùy thiết lập và giải pháp occlusion của pipeline. Nó không mặc định được sử dụng hiệu quả trong mọi scene; kiểm tra cài đặt và kết quả capture.

**Back-face culling:** trạng thái shader/GPU có thể bỏ những tam giác quay mặt sau so với camera. Đây là **culling mặt tam giác**, khác với frustum culling của cả Renderer. Một mặt phẳng có normal/hướng sai có thể biến mất từ một phía ngay cả khi Renderer nằm trong camera frustum.

**LOD:** `LODGroup` có thể chọn mesh khác hoặc cull ở khoảng cách xa tùy cấu hình. Camera có thể nhìn thấy object nhưng phiên bản mesh/renderer sử dụng lại không như bạn tưởng.

## 5. Material và Shader quyết định bề mặt được tô như thế nào

**Material** là asset cấu hình; **Shader** là mã/kỹ thuật GPU và các pass mà material sử dụng.

| Khái niệm | Ví dụ | Tác động |
| --- | --- | --- |
| Shader | `Universal Render Pipeline/Lit` | Định nghĩa cách vertex/fragment xử lý ánh sáng, texture và các render pass tương thích URP. |
| Material | `MAT_Goblin_Body` | Chọn shader và gán màu, texture, smoothness, metallic, normal map. |
| MeshRenderer.sharedMaterial | Material asset được gán cho renderer. | Nhiều prefab có thể cùng dùng một asset. |
| Texture import settings | sRGB, normal-map type, compression, mipmaps | Dữ liệu shader nhận được có thể sai dù tên texture đúng. |
| Shader keywords/variants | Nhánh có/không normal map, bóng, feature | Ảnh hưởng shader được biên dịch/chọn và hiệu năng. |

Ví dụ một cube có material xanh, nhưng nếu bạn đổi shader sang loại **Unlit** phù hợp URP thì màu không còn phản ứng với đèn theo mô hình Lit. Đó là khác biệt trong **shader shading model**, không phải Camera tự bỏ light.

### 5.1. Từ vertex tới fragment

Ở mức giản lược, một draw chứa mesh, shader/material, tham số và trạng thái GPU:

~~~text
CPU / SRP: chuẩn bị draw với Mesh + Material + Shader Pass
              │
GPU vertex stage: chuyển đỉnh, normal, UV tới clip space
              │
Clip / triangle setup / rasterization
              │
GPU fragment/pixel stage: lấy texture, ánh sáng, tính màu
              │
Depth/stencil test, blending, ghi vào render targets
~~~

**Không nhất thiết mọi pixel đi qua cùng một shader path.** Trong phong cách forward/deferred, với shadow/depth/lighting passes khác nhau, mesh có thể xuất hiện nhiều lượt, và một số pass không viết màu hiển thị cuối cùng.

### 5.2. Color space và HDR

- **Linear color space** giúp các phép chiếu sáng/phối màu theo phép tính ánh sáng tuyến tính hợp lý hơn so với việc tính trực tiếp trong gamma space; dự án phải chọn cấu hình hỗ trợ cho nền tảng.
- **sRGB texture** phù hợp nhiều texture màu, nhưng **normal map** và dữ liệu kỹ thuật không phải lúc nào cũng là dữ liệu màu sRGB.
- **HDR** cho phép buffer màu trung gian lưu cường độ sáng vượt dải hiển thị thông thường; **tone mapping** (khi được cấu hình) chuyển giá trị về dải phù hợp màn hình.
- **Bloom, Color Grading, Exposure** và các hiệu ứng hậu kỳ thay đổi ảnh sau các lượt dựng hình cần thiết; không tự tạo ánh sáng vật lý nếu scene thiếu light/material phù hợp.

**Lưu ý:** Post-processing không phải công cụ chữa lỗi shader bị magenta, thiếu mesh hoặc culling mask sai.

## 6. Những lượt vẽ quan trọng: depth, ánh sáng và bóng

### 6.1. Depth buffer giải quyết ai ở phía trước

Depth buffer (Z-buffer) lưu thông tin độ sâu để GPU có thể **kiểm tra một fragment có bị che bởi fragment khác hay không**. Với vật liệu opaque, trạng thái thường dùng **depth test** và **depth write**, nên vật phía trước che vật phía sau.

~~~text
Camera → [Cube gần] → [Sphere xa]

Depth test thông thường:
- pixel thuộc Cube gần được ghi.
- pixel Sphere ở sau có thể bị từ chối tại vị trí bị che.
- phần Sphere không bị che vẫn hiện.
~~~

**Z-fighting** xảy ra khi hai bề mặt có độ sâu gần như nhau (ví dụ hai plane chồng đúng vị trí), khiến lựa chọn pixel không ổn định. Không nên sửa bằng cách tăng độ phân giải texture; hãy kiểm tra hình học chồng nhau, near/far clipping và độ chính xác depth.

**Depth prepass** có thể được pipeline dùng để chuẩn bị dữ liệu sâu trước các pass màu; **Depth Copy** là sao chép depth sang texture phục vụ hiệu ứng. Chúng không phải pass bắt buộc xuất hiện đúng một lần ở mọi URP/HDRP project.

### 6.2. Shadow map và lighting

Để vẽ bóng của một Directional Light, pipeline có thể render cảnh theo góc nhìn nguồn sáng vào **shadow map**, rồi dùng dữ liệu đó khi tô vật liệu có nhận bóng. Điều này có thể tạo các draw bổ sung **trước khi** bạn thấy Cube xuất hiện trong camera color target.

- **Cast Shadows:** Renderer có tham gia tạo bóng không?
- **Receive Shadows:** shader/material và renderer có nhận bóng không?
- **Light layer/culling mask và shadow settings:** ánh sáng có ảnh hưởng đối tượng theo cấu hình pipeline?
- **Shadow distance/resolution/cascades:** ảnh hưởng chất lượng và chi phí, không phải chỉ một checkbox bật/tắt.

Nếu nhân vật nhìn thấy nhưng **không có bóng**, kiểm tra material shader, light shadow setting, caster/receiver và từng pass trong Frame Debugger trước khi kết luận mesh hỏng.

### 6.3. Forward và Deferred (khái niệm)

| Rendering path | Ý tưởng | Hạn chế/lưu ý |
| --- | --- | --- |
| **Forward** | Tô bề mặt và tính ánh sáng trong hoặc quanh lượt vẽ vật thể. | Chi phí tăng tùy số đèn/tính năng, chất lượng và pipeline; phù hợp nhiều cấu hình. |
| **Deferred** | Ghi dữ liệu hình học/vật liệu vào các **G-buffer**, sau đó thực hiện lighting bằng các lượt riêng. | Dùng thêm render targets/băng thông, có giới hạn với một số vật liệu/thiết bị; transparent thường cần hướng xử lý khác. |

**Không khẳng định Deferred luôn nhanh hơn Forward.** Trên thiết bị di động, băng thông/G-buffer có thể là điểm nghẽn; còn nhiều đèn động có thể khiến một đường rendering phù hợp hơn đường khác. Cần đo cụ thể, và không phải mọi pipeline/package đều hỗ trợ cùng tùy chọn.

## 7. Vì sao transparent khác opaque?

Với opaque, pixel ở trước thường **che** pixel phía sau. Với material transparent, màu thường được **pha trộn (alpha blending)** với màu đang có trong buffer:

\[
C_{\mathrm{out}} = \alpha C_{\mathrm{src}} + (1-\alpha)C_{\mathrm{dst}}
\]

Công thức trên là trường hợp **straight alpha blending** thông dụng để minh họa. Trạng thái blend khác (premultiplied alpha, additive, custom blend) có thể dùng phương trình khác.

Một pipeline thường ưu tiên opaque sớm và vẽ các đối tượng transparent **sau** với thứ tự **xấp xỉ từ xa đến gần**, nhưng:

- Thứ tự render queue, sorting criteria và shader pass có thể thay đổi theo pipeline.
- Sorting theo renderer không sắp xếp hoàn hảo **từng tam giác** của các mesh transparent giao nhau.
- Nhiều vật liệu alpha-blended không ghi depth theo cách opaque làm; các lớp kính/particle chồng nhau có thể hiển thị sai thứ tự hoặc gây **overdraw** cao.
- **Alpha clipping** (cắt pixel theo ngưỡng alpha) là khác với **alpha blending** và thường có quy tắc depth/queue riêng.

### Ví dụ hiện tượng

Đặt hai tấm kính giao nhau trước một Sphere. Nếu nhìn từ hai góc khác nhau, phần màu giao nhau có thể nhảy thứ tự dù Collider vẫn hoạt động bình thường. Những hướng xử lý gồm điều chỉnh sorting/render queue trong giới hạn, tách mesh, dùng shader/technique phù hợp hoặc thiết kế lại vật thể; **không phải cứ tăng material.renderQueue là sửa được mọi trường hợp**.

Đối với **2D**, `Sorting Layer` và `Order in Layer` có vai trò lớn trong thứ tự vẽ sprite; đối với 3D opaque/transparent, depth/queue và renderer sorting quyết định theo quy tắc tương ứng. **GameObject Layer** dành cho culling mask **không phải** Sorting Layer của SpriteRenderer.

Nguồn: [RenderQueue](https://docs.unity3d.com/ScriptReference/Rendering.RenderQueue.html), [SortingCriteria](https://docs.unity3d.com/ScriptReference/Rendering.SortingCriteria.html), [Material.renderQueue](https://docs.unity3d.com/ScriptReference/Material-renderQueue.html).

## 8. Hậu kỳ, camera stacking, UI và ảnh cuối

Sau các lượt dựng hình cần thiết, pipeline có thể thực hiện:

- **Anti-aliasing:** giảm răng cưa bằng phương án phù hợp (MSAA, FXAA, SMAA, TAA nếu được hỗ trợ/cấu hình). Các phương án có giới hạn chất lượng và chi phí khác nhau.
- **Bloom/Color Grading/Exposure/Tone Mapping:** tạo phong cách hình ảnh, xử lý dải sáng, chuyển sang kết quả xem được.
- **Depth of Field/Motion Blur/SSAO:** thêm hiệu ứng dựa trên depth, normal, chuyển động hoặc màu, tùy pipeline và dữ liệu đầu vào.
- **Camera stacking/compositing:** tổng hợp thêm camera, UI hoặc buffer trung gian.
- **Final blit/resolve/display:** chuyển ảnh từ buffer trung gian sang target hiển thị, có thể bao gồm chuyển đổi định dạng hoặc màu.

Trong URP, **Volume** chứa các override hậu kỳ và Camera/Pipeline phải được cấu hình để áp dụng chúng; có một Global Volume trong scene chưa đủ bảo đảm mọi camera chịu tác dụng. Với URP dùng **Render Graph** trong Unity 6, các render pass và tài nguyên tạm có thể được quản lý/tối ưu theo đồ thị; thứ tự/tên pass thực tế phải xem trong Frame Debugger/Render Graph Viewer của phiên bản sử dụng.

**Một ảnh cuối có thể đi qua nhiều RenderTexture**: color, depth, shadow maps, G-buffer, camera opaque texture, temporary color copy. Không được suy rằng thứ tự logic ở mục 1 là một lần vẽ thẳng duy nhất vào màn hình.

## 9. Script C#: chẩn đoán camera–renderer–material

Mẫu dưới đây **không sửa scene hay pipeline**, chỉ ghi thông tin để phân loại vì sao một object không xuất hiện. Tạo `RenderPathProbe.cs` và gắn vào một GameObject trong scene:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class RenderPathProbe : MonoBehaviour
{
    [SerializeField] private Camera observedCamera;
    [SerializeField] private Renderer observedRenderer;

    [ContextMenu("Inspect Render Path")]
    public void Inspect()
    {
        if (observedCamera == null || observedRenderer == null)
        {
            Debug.LogWarning(
                "Hãy gán Camera và Renderer vào Inspector.", this);
            return;
        }

        RenderPipelineAsset asset =
            GraphicsSettings.currentRenderPipeline;

        string pipelineName = asset == null
            ? "Built-in"
            : asset.GetType().Name;

        bool active =
            observedRenderer.gameObject.activeInHierarchy;

        bool rendererEnabled = observedRenderer.enabled;

        int layer = observedRenderer.gameObject.layer;
        bool layerIncluded =
            (observedCamera.cullingMask & (1 << layer)) != 0;

        // Đây là phép kiểm AABB và frustum lý thuyết,
        // chưa tính occlusion, depth, transparency, shader...
        Plane[] planes =
            GeometryUtility.CalculateFrustumPlanes(observedCamera);

        bool boundsInFrustum =
            GeometryUtility.TestPlanesAABB(
                planes, observedRenderer.bounds);

        Material material = observedRenderer.sharedMaterial;
        string shaderName =
            material != null && material.shader != null
                ? material.shader.name : "(no material/shader)";

        int renderQueue =
            material != null ? material.renderQueue : -1;

        string targetName = observedCamera.targetTexture == null
            ? "Display/backbuffer"
            : observedCamera.targetTexture.name;

        Debug.Log(
            $"Pipeline={pipelineName}; Camera={observedCamera.name}; " +
            $"Target={targetName}; Active={active}; " +
            $"RendererEnabled={rendererEnabled}; " +
            $"CameraHasLayer={layerIncluded}; " +
            $"BoundsInFrustum={boundsInFrustum}; " +
            $"Shader={shaderName}; Queue={renderQueue}",
            this);
    }
}
~~~

### Cách dùng

1. Gán `observedCamera` là camera gameplay đang dùng, và `observedRenderer` là MeshRenderer/SpriteRenderer cần kiểm tra.
2. Chạy Play Mode, mở menu ngữ cảnh component trong Inspector và chọn **Inspect Render Path**.
3. Nếu `CameraHasLayer=false`, xem **Culling Mask** và layer của GameObject.
4. Nếu `BoundsInFrustum=false`, kiểm tra camera position/rotation, clipping, kích thước bounds, hoặc việc object thực sự nằm ngoài góc nhìn.
5. Nếu shader không tương thích pipeline, kiểm tra Material Inspector và chuyển sang shader thích hợp; đừng sửa toàn bộ project chỉ từ một log.
6. Nếu mọi cờ đều đúng mà vật thể vẫn không thấy, bước tiếp theo là **Frame Debugger**: kiểm tra depth, occlusion, transparency, render queue và pass.

**Giới hạn của probe:** `TestPlanesAABB` xác định **bounds có giao frustum không**, không có nghĩa mọi tam giác nằm trong frustum hay renderer chắc chắn đã được vẽ. Nó cũng không phát hiện object bị che bởi opaque, alpha bằng 0, vertex shader đưa hình học ra xa, camera stacking hoặc shader bị lỗi. Đây là phép **chẩn đoán đầu**, không phải hệ thống đo visibility chính xác trên GPU. Script có thể chạy trong Player vì không dùng namespace `UnityEditor`.

## 10. Xem luồng thật bằng Frame Debugger

**Frame Debugger** cho phép dừng tại một frame và đi qua từng draw/event để thấy frame được dựng ra sao. Đây là công cụ tốt nhất khi muốn nối lý thuyết "camera → mesh → material → pixel" với dữ liệu thật.

### Quy trình 7 bước

1. Chạy scene có **Cube opaque**, **Sphere transparent**, **Plane**, **Directional Light** và UI.
2. Vào **Window > Analysis > Frame Debugger**, chọn mục tiêu Editor rồi bật **Enable**.
3. Chọn các event đầu như **Clear** hoặc chuẩn bị shadow/depth; xem buffer đang chứa gì.
4. Đi qua các lượt vẽ shadow, opaque và chỉ ra event liên quan Cube/Plane. Xem **Mesh**, **Shader**, **Material** và trạng thái vẽ.
5. Tìm các lượt transparent của Sphere; so sánh thứ tự với opaque và ghi vì sao kính cần blending.
6. Nếu scene bật hậu kỳ, tìm các event post-processing/final blit; quan sát ảnh thay đổi sau từng bước.
7. Tắt Frame Debugger rồi ghi **số render events/draws và mô tả chính**, không kết luận chi phí GPU chỉ từ số lượng event.

Một scene URP/HDRP có thể gộp/đổi tên pass; một số event vẽ vào **shadow map/RenderTexture** chứ không phải màn hình. Khi nhìn event, luôn xem **render target hiện tại** trước khi kết luận "vật thể được vẽ hai lần không cần thiết".

### Phân biệt Frame Debugger với Profiler

| Công cụ | Dùng trả lời |
| --- | --- |
| **Frame Debugger** | Frame được tạo bởi những pass/draw nào, thứ tự gì, shader/material nào, target buffer nào? |
| **Unity Profiler – CPU Usage/Rendering** | CPU dành bao nhiêu thời gian cho simulation, render submission, batching và các phần khác? |
| **GPU Profiler / GPU capture khi được hỗ trợ** | Pass hoặc shader nào tốn GPU, bandwidth/overdraw/pixel work ra sao? |
| **Game View Stats** | Tổng hợp các con số nhanh như batches/triangles, phù hợp quan sát sơ bộ; không đủ thay profiling. |
| **Render Graph Viewer (URP cấu hình phù hợp)** | Render pass và tài nguyên/quan hệ phụ thuộc trong Render Graph; bổ sung Frame Debugger. |

**Không dùng số draw call để kết luận duy nhất về FPS.** Một fullscreen pass xử lý hàng triệu pixel có thể đắt hơn nhiều draw nhỏ; một material rất nặng có thể là GPU bottleneck trong khi CPU render submission rất thấp.

Nguồn: [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html), [Frame Debugger window reference](https://docs.unity3d.com/Manual/frame-debugger-window.html), [Optimize a Render Graph](https://docs.unity3d.com/Manual/urp/render-graph-optimize.html).

## 11. Những hiểu lầm về tối ưu render

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| "Tắt Collider sẽ giúp object không còn được vẽ." | Collider phục vụ physics; muốn bỏ render phải xem Renderer, Camera/culling hoặc hệ thống visibility. |
| "Một GameObject là một draw call." | Một mesh có nhiều submesh/material/pass/shadow có thể nhiều draw; batching/instancing lại có thể gộp công việc phù hợp. |
| "Mọi opaque đều vẽ trước mọi shadow." | Shadow map/depth thường là pass riêng và có thể được chuẩn bị trước khi camera tô màu. |
| "Transparent giống opaque nhưng có alpha." | Blending, sorting, depth write và overdraw có hành vi đặc thù; giao mesh có thể sai thứ tự. |
| "Có Volume thì chắc chắn Bloom xuất hiện." | Phải đúng pipeline, Camera, Volume layer/weight, override và các thiết lập liên quan. |
| "SRP Batcher làm giảm số draw call bằng 0." | SRP Batcher chủ yếu tối ưu **CPU setup cho draw phù hợp**; không đồng nghĩa xóa mọi draw call. |
| "GPU Instancing và static batching luôn cộng dồn lợi ích." | Tương tác tùy mesh/material/shader, batching settings và pipeline; cần đo, có chi phí bộ nhớ/CPU riêng. |
| "URP luôn nhanh hơn HDRP/Built-in." | Hiệu năng phụ thuộc scene, platform và cấu hình; so trên cùng thiết bị/cảnh. |
| "Đã chạy async load asset nên render không còn giật." | Shader compile, texture upload, Instantiate, draw/fragment, scene activation vẫn có thể gây spike. |
| "Game View đẹp thì build trên điện thoại cũng đẹp và mượt." | Format/compression, shader variants, render scale, GPU và post-processing khác theo thiết bị. |

### Một số điểm tối ưu đáng kiểm tra

- **CPU/render thread:** SRP Batcher cho shader tương thích, giảm thay đổi trạng thái không cần thiết, tổ chức material/shader variants hợp lý.
- **GPU geometry:** giảm tam giác không cần thiết, dùng LOD/culling/instancing phù hợp; không tối ưu số tam giác mà quên pixel shader.
- **GPU fragment/bandwidth:** giảm overdraw của transparent, hạn chế fullscreen passes/render texture copy quá nhiều, chọn render scale và post-processing theo thiết bị.
- **Ánh sáng/bóng:** cân đối số đèn, shadow resolution/distance/cascades theo ngân sách chất lượng.
- **Nhiều camera:** chỉ vẽ lại nội dung thật cần cho minimap/UI; render thêm camera vào texture có thể làm tăng chi phí đáng kể.

**Muốn kết luận tối ưu, phải có phép đo trước/sau**: cùng scene, resolution, Graphics API, pipeline/quality level và thiết bị, đo CPU/GPU frame time khi công cụ hỗ trợ. Mục tiêu 60 FPS tương ứng ngân sách lý tưởng khoảng **16,67 ms cho một frame**, nhưng không phải toàn bộ ngân sách đó dành cho rendering.

---

## 12. Bài thực hành: truy vết một frame từ Cube tới màn hình

### Bối cảnh

Bạn tạo một scene 3D tên `SCN_RenderPath_Lab` trong Unity 6 với **URP** (nếu project đang dùng Built-in/HDRP, có thể làm bài tương tự nhưng phải dùng shader và công cụ của pipeline đó). Scene gồm:

| Đối tượng | Thành phần/cấu hình |
| --- | --- |
| `MainCamera` | Perspective, nhìn về tâm scene, Culling Mask chứa `World` và `Characters`. |
| `GroundPlane` | MeshFilter + MeshRenderer, material **URP/Lit** xám, nhận bóng. |
| `HeroCube` | Cube với URP/Lit xanh, có Renderer và Collider; Layer `Characters`. |
| `GlassSphere` | Sphere với material URP/Lit đặt **Surface Type Transparent** và alpha khoảng `0,4`. |
| `DirectionalLight` | Bật shadow theo cấu hình URP. |
| `GlobalVolume` | Volume có Bloom/Color Grading override nếu project/camera đã bật post-processing. |
| `HUD` | Canvas hiển thị chữ "Render Path Lab". |
| `RenderPathProbe` | Script ở mục 9 trỏ tới MainCamera và HeroCube Renderer. |

**Giả định học tập:** Render Scale = 1, chỉ một camera gameplay ban đầu; mục tiêu là hiểu luồng, **không có số liệu FPS/draw calls được cung cấp**. Nếu học trên project HDRP/Built-in thì điều chỉnh thiết lập cho đúng pipeline, không dùng sai shader của URP.

### Thực hành

1. **Xác định pipeline:** kiểm tra Graphics và Quality; ghi tên Render Pipeline Asset đang active và Renderer Asset nếu dùng URP.
2. **Theo Camera:** xoay camera khỏi Cube, đổi Culling Mask bỏ Layer Characters, rồi phục hồi. Giải thích sự khác biệt giữa **camera không vẽ** và **Collider vẫn còn hoạt động**.
3. **Theo geometry:** tắt MeshRenderer của Cube nhưng giữ Collider. Dùng `RenderPathProbe` xác nhận flag và phân biệt renderer với physics.
4. **Theo material:** thay URP/Lit xanh bằng URP/Unlit cùng màu; ghi khác biệt khi thay hướng Directional Light.
5. **Theo depth:** cho Cube đứng trước Sphere, rồi đổi vị trí. Quan sát occlusion opaque; thử hai bề mặt gần trùng nhau để nhận diện z-fighting.
6. **Theo transparency:** dùng Sphere alpha 0,4; thay đổi vị trí so với Cube và camera, ghi hiện tượng blending/sorting/overdraw. Không coi thứ tự draw là quy tắc bất biến cho mọi pipeline.
7. **Theo bóng:** bật/tắt Cast Shadows của Cube và Shadow của Directional Light, mở Frame Debugger để tìm shadow pass và compare ảnh.
8. **Theo post-processing:** bật/tắt Bloom/Color Grading, kiểm tra Volume, camera Post Processing và render target; tìm event liên quan trong Frame Debugger.
9. **Theo output:** tạo một Camera phụ render vào RenderTexture được dùng bởi RawImage/minimap; ghi số camera và các lượt vẽ tăng thêm. Dọn camera phụ sau phép thử.
10. **Theo hiệu năng:** đo CPU/GPU frame time (khi supported), batches/draws và p95 frame time trên Editor/Development Build rồi kiểm tra trên ít nhất một thiết bị đích nếu có.
11. **So sánh hai cấu hình:** A không shadow/post-processing, B có shadow + post-processing; giữ cố định resolution, camera, quality, số object; chỉ kết luận sau khi có số liệu.
12. **Tổng kết đường đi:** lập bảng "đối tượng → culling → shader/material → pass → buffer → post-processing → output" cho HeroCube, GlassSphere và HUD.

### Tự đối chiếu

- Một Renderer có thể nằm trong frustum nhưng không được vẽ vì **Layer Mask**, disabled state hoặc shader; `TestPlanesAABB` không chứng minh nó đã được draw.
- Bóng có thể được tạo ở pass/target riêng **trước khi** ảnh Camera được tô màu; số lần draw không nhất thiết bằng số object.
- Opaque/depth và transparent/blending có cách xử lý khác nhau; alpha blending điển hình cần kết quả màu phía sau.
- Material chứa tham số, Shader chứa chương trình/pass; cần shader tương thích render pipeline.
- Post-processing lấy dữ liệu đã render và tạo phiên bản ảnh khác; UI có thể được tổng hợp theo cơ chế riêng tùy Canvas.
- Camera phụ/RenderTexture làm tăng công việc và tiêu thụ tài nguyên; không giả định mọi thứ miễn phí.
- Kết quả profiler từ thiết bị là **số đo thực**, không tự chế draw count, CPU ms hay FPS.

## 13. Checklist gỡ lỗi và ghi nhớ

- [ ] Xác định **pipeline thực sự đang active** (Graphics và Quality), shader/material tương thích.
- [ ] Đối tượng có Renderer hoạt động, mesh/sprite hợp lệ và material có shader phù hợp.
- [ ] Camera đúng, Culling Mask gồm layer, near/far và frustum bao được object.
- [ ] Phân biệt frustum/occlusion/depth/back-face culling; không gọi mọi trường hợp "camera lỗi".
- [ ] Kiểm tra depth, Render Queue, Sorting Layer, alpha và blend mode.
- [ ] Kiểm tra Light, Cast/Receive Shadows, shadow maps và shader Lit/Unlit.
- [ ] Kiểm tra Camera target, RenderTexture, Camera Stacking và Canvas rendering mode.
- [ ] Kiểm tra HDR, color space, Volume/Post Processing và các pass liên quan.
- [ ] Dùng Frame Debugger tìm đúng draw và render target trước khi chỉnh ngẫu nhiên.
- [ ] Đo Profiler trên thiết bị đích; kiểm tra CPU, GPU, overdraw, memory và frame time.
- [ ] Chỉ tối ưu sau khi có baseline và so sánh A/B trong cùng điều kiện.

## 14. Kết luận và tài liệu tham khảo

**Render pipeline là cầu nối từ dữ liệu scene sang pixel cuối cùng.** Camera chọn góc nhìn và danh sách có khả năng xuất hiện; hình học cung cấp tam giác; material/shader xác định màu, depth, blend và chiếu sáng; pipeline tổ chức các render pass/buffer; hậu kỳ và compositing tạo ra kết quả hiển thị. Khi hiểu vai trò từng tầng, bạn có thể nói cụ thể "Cube bị loại bởi Culling Mask", "shader không tương thích URP", "Sphere lỗi transparent sorting" hay "bóng được render sang shadow map" thay vì chỉ nói "Unity không vẽ".

**Tài liệu tham khảo chính thức:**

1. Unity, [Render pipelines](https://docs.unity3d.com/Manual/render-pipelines.html): culling, rendering, post-processing; Built-in, URP, HDRP.
2. Unity, [Change or detect active render pipeline — Unity 6](https://docs.unity3d.com/6000.1/Documentation/Manual/srp-setting-render-pipeline-asset.html): Graphics/Quality, Render Pipeline Asset và cách xác định pipeline active.
3. Unity, [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): từng sự kiện dựng hình và render target.
4. Unity, [Frame Debugger window reference](https://docs.unity3d.com/Manual/frame-debugger-window.html): điều hướng sự kiện/draw call và thông tin Shader/Geometry.
5. Unity, [Camera](https://docs.unity3d.com/ScriptReference/Camera.html): projection, cullingMask và targetTexture.
6. Unity, [GeometryUtility.TestPlanesAABB](https://docs.unity3d.com/ScriptReference/GeometryUtility.TestPlanesAABB.html): kiểm tra renderer bounds giao frustum.
7. Unity, [MeshRenderer](https://docs.unity3d.com/Manual/class-MeshRenderer.html) và [Material](https://docs.unity3d.com/Manual/class-Material.html): mesh và vật liệu.
8. Unity, [RenderQueue](https://docs.unity3d.com/ScriptReference/Rendering.RenderQueue.html) và [SortingCriteria](https://docs.unity3d.com/ScriptReference/Rendering.SortingCriteria.html): opaque/transparent và thứ tự draw.
9. Unity, [SRP Batcher](https://docs.unity3d.com/Manual/SRPBatcher.html): tối ưu CPU rendering cho shader tương thích.
10. Unity, [URP Camera Stacking](https://docs.unity3d.com/Manual/urp/camera-stacking.html): Base/Overlay và Culling Mask theo camera.
11. Unity, [Optimize a Render Graph in URP](https://docs.unity3d.com/Manual/urp/render-graph-optimize.html): passes, resource copies và chi phí.
12. Unity, [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GPU và frame time trên bản build.

> Nội dung dùng khái niệm chung cho Unity 6; tên setting, pass, Renderer Feature và hỗ trợ Render Graph thay đổi theo **phiên bản URP/HDRP và Graphics API**. Những ví dụ hướng dẫn nhận diện, chưa thay thế thử biên dịch, Frame Debugger capture và kiểm thử thiết bị thực. Content QA học thuật thuộc STEP 6.
