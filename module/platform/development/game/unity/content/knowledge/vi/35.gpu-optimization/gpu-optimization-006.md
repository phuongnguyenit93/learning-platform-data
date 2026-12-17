# Điều chỉnh ánh sáng, bóng đổ và post processing

> **Chương:** Tối ưu GPU  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một cảnh Unity có ánh nắng chiếu qua tán cây, vài đèn cảnh báo nhấp nháy, bóng đổ mềm và Bloom làm biển hiệu phát sáng. Trong Editor cảnh rất đẹp, nhưng trên thiết bị Android mục tiêu GPU mất 24 ms mỗi frame. Nếu mục tiêu là 60 FPS (ngân sách khoảng 16,67 ms), chỉnh một tham số ngẫu nhiên có thể làm hình tối đi mà không cải thiện điểm nghẽn. Ngược lại, giảm đúng chi phí **shadow map**, số đèn ảnh hưởng mỗi vật thể hoặc một pass hậu kỳ có thể giải phóng nhiều mili-giây.

Bài này hướng dẫn **đo trước — đổi một biến — đo lại** đối với ba nhóm thường tốn GPU: **ánh sáng**, **bóng realtime** và **post processing**. Ví dụ ưu tiên **Universal Render Pipeline (URP)**; những lựa chọn tương đương trong Built-in Render Pipeline và HDRP được giải thích ở phần riêng. Bạn sẽ dựng scene nhỏ, tạo các kịch bản A/B bằng MonoBehaviour, ghi profile trên Development Build và đánh giá cả **thời gian GPU lẫn tính đúng của hình ảnh**.

Không có một cấu hình “đẹp nhất và nhanh nhất” cho mọi dự án. Đích đến là tập thiết lập đáp ứng **mục tiêu đồ họa và ngân sách GPU của đúng thiết bị**, không phải chỉ giảm số đèn đến bằng không.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí **đổ sáng**, **render shadow maps**, **lấy mẫu bóng** và **post-processing passes**.
2. Xác định khi nào nên dùng **Realtime**, **Baked** hoặc **Mixed Lighting**; hiểu đổi sang baked là đánh đổi động học lấy chi phí ánh sáng/memory.
3. Tối ưu **Main Light**, **Additional Lights**, phạm vi đèn và lựa chọn lighting mode trong URP.
4. Điều chỉnh **shadow distance, cascades, atlas resolution, soft shadows, shadow casters** mà không làm đứt thông tin gameplay.
5. Phân biệt **Global/Local Volume**, Bloom, Depth of Field, Color Adjustments, SSAO và các Renderer Features.
6. Hiểu vì sao render scale, HDR, MSAA và các pass toàn màn hình ảnh hưởng đến hiệu quả của hậu kỳ.
7. Dựng bài thử gồm cảnh cố định, đường camera lặp lại và mã bật/tắt **từng nhóm hiệu ứng**.
8. Đọc CPU/GPU frame time, Rendering, Frame Debugger và công cụ GPU nền tảng; biết giới hạn dữ liệu Development Build.
9. Lập bảng A/B có baseline, giả thuyết, số đo và điều kiện chấp nhận hình ảnh.
10. Tạo checklist áp dụng trong GAME_UNITY trước khi chốt quality preset hoặc release build.

## 2. GPU thực sự làm việc gì khi cảnh có đèn và bóng?

### 2.1. Luồng render đơn giản hóa

```mermaid
flowchart TD
    A["Camera và danh sách vật thể nhìn thấy"] --> B["Culling / chọn ánh sáng, shadow casters"]
    B --> C["Shadow map passes (nếu có)"]
    B --> D["Opaque / transparent passes"]
    C --> D
    D --> E["Lighting/shading & shadow sampling"]
    E --> F["Post-processing / render features"]
    F --> G["Upscale / final blit / present"]
    G --> H["Màn hình"]
```

Đây là sơ đồ khái niệm, không phải thứ tự pass bất biến của mọi renderer. Trong URP, **Forward**, **Forward+** hoặc **Deferred**, camera stacking và các Renderer Features có thể thay đổi số pass, cách lưu light lists và thứ tự render.

Một nguồn sáng có thể khiến GPU làm nhiều việc khác nhau:

- **Light shading:** tính phản xạ/chiếu sáng trên những pixel hoặc bề mặt bị ảnh hưởng.
- **Shadow casting:** vẽ hình học từ góc nhìn đèn để tạo bản đồ độ sâu/bóng (shadow map).
- **Shadow sampling/filtering:** trong lúc render vật thể, shader kiểm tra có nằm trong bóng không, có thể phải lấy nhiều mẫu cho soft shadow.
- **Post processing:** xử lý kết quả hình ảnh sau khi render scene, thường dùng những texture trung gian và pass fullscreen.

**Một đèn không có shadows vẫn có chi phí chiếu sáng.** **Một đèn đã bake có thể giảm việc tính trực tiếp ở runtime nhưng lightmap/probe vẫn chiếm memory và phải được lấy mẫu.** Đánh đổi cần được đo thay vì mặc định mọi thứ baked đều “miễn phí”.

### 2.2. Tại sao số draw calls không nói hết GPU time?

Cảnh A có 50 draw calls với nhiều particle transparent phủ màn hình và Bloom. Cảnh B có 150 draw calls cho những object nhỏ opaque. Cảnh A vẫn có thể nặng GPU hơn vì **fragment shading**, overdraw và pass hậu kỳ.

Quan sát đồng thời:

| Nhóm chỉ số | Gợi ý vấn đề |
| --- | --- |
| GPU frame time (ms) | GPU có đáp ứng ngân sách không. |
| Shadow map/render passes | Đèn nào yêu cầu render thêm hình học. |
| Render resolution / pixels | Pixel shading và fullscreen effects tăng theo diện tích. |
| Visible renderers, SetPass, batches | CPU render submission và công việc setup GPU. |
| Transparent overdraw | Nhiều pixel bị tô lặp, đặc biệt khi bật Bloom. |
| Memory/bandwidth | Shadow atlas, depth/normal/intermediate textures, lightmaps. |

## 3. Đặt ngân sách và môi trường đo

### 3.1. Ngân sách GPU không phải FPS do CPU tự báo

\[
\text{Frame budget (ms)} = \frac{1000}{\text{FPS mục tiêu}}
\]

| Mục tiêu | Frame budget |
| --- | ---: |
| 30 FPS | 33,33 ms |
| 60 FPS | 16,67 ms |
| 90 FPS | 11,11 ms |
| 120 FPS | 8,33 ms |

Ví dụ **CPU main thread = 9 ms**, **GPU = 21 ms** trong đoạn gameplay ổn định. GPU là ứng viên nút cổ chai vì vượt mục tiêu 60 FPS. Nhưng khi **CPU có marker WaitForTargetFPS lớn** hoặc `Gfx.WaitForPresent...`, phải phân biệt **chờ nhịp frame/VSync** với công việc GPU trước khi kết luận.

CPU và GPU thường chạy chồng lấp giữa các frame. **Không cộng 9 + 21 = 30 ms để suy FPS**. Hãy đọc frame pacing và nguồn GPU timing được hỗ trợ.

### 3.2. Cố định điều kiện trước khi thử tối ưu

Ghi rõ:

- Unity Editor version, URP package/pipeline asset và renderer đang được dùng;
- thiết bị, OS, graphics API, GPU, nhiệt độ/trạng thái pin tương đối;
- độ phân giải màn hình **và render scale**, HDR/MSAA, quality preset;
- mục tiêu frame rate/VSync, shadow settings, camera path, scene và số object;
- Development Build, Autoconnect Profiler, Deep Profiling/Script Debugging flags;
- thời lượng warm-up, đoạn capture, số lượt đo.

Để so sánh A/B, thay **một nhóm điều kiện** ở mỗi lần thử, không đồng thời đổi độ phân giải, shadow distance và Bloom. Nếu phải thay nhiều thứ để tạo một preset phát hành, đo từng thay đổi trước rồi đo **cả preset tổng hợp** sau.

### 3.3. Định nghĩa số đo cần lưu

- **GPU p50/median:** thời gian GPU điển hình trong đoạn đo.
- **GPU p95** hoặc **frame p95:** giúp thấy những frame chậm thay vì chỉ chọn frame đẹp; cần ghi rõ nguồn đo.
- **CPU Main/Render Thread:** kiểm tra phần CPU có đang trở thành bottleneck khi giảm GPU.
- **FPS/frame pacing trong release build:** kiểm chứng cuối trên thiết bị thật.
- **Chất lượng hình ảnh:** shadow gameplay cần có, vùng quá tối/sáng, lỗi aliasing, light leaks, ghosting, vật thể mất bóng.

Không chỉ ghi “FPS tăng” hoặc “bóng mờ hơn” mà không lưu capture và điều kiện test.

## 4. Thiết lập thực hành URP

### 4.1. Bố cục scene

Tạo scene `Assets/Scenes/GpuLightingLab.unity` trong một project **URP 3D**, hoặc một scene thử trong project hiện có. Đảm bảo URP Asset/Renderer đang hoạt động cho quality level bạn sẽ test.

```text
GpuLightingLab
├── Ground (MeshRenderer, nhận bóng)
├── StaticBuilding (MeshRenderer, được đánh dấu GI nếu bake)
├── Pillars / Trees (các MeshRenderer tạo shadow casters)
├── MovingCharacter (SkinnedMeshRenderer hoặc mesh động)
├── MainDirectionalLight (Realtime shadows, 1 nguồn)
├── WarningLights
│   ├── RedLamp (Point Light, Realtime)
│   ├── BlueLamp (Spot Light, Realtime)
│   └── FillLamp (Spot Light, Realtime)
├── GlobalVolume (Volume Profile: Bloom, Depth Of Field)
├── Main Camera (URP camera)
├── CameraStart / CameraEnd (Transform)
└── BenchmarkControls (GpuFeatureScenarioController + Button UI)
```

Giữ light cường độ vừa phải và vật liệu phù hợp URP. Đặt StaticBuilding/Pillars để bóng nhìn rõ trên Ground. Một số bóng phải là thông tin thị giác hữu ích (ví dụ vị trí vật cản/nhân vật), để bài thử có **tiêu chí chất lượng**, không phải chỉ tắt tính năng vì FPS.

### 4.2. Những asset/config thật sự quyết định kết quả

Trong URP, đừng chỉnh sai một URP Asset không active:

1. Kiểm tra **Project Settings → Graphics** và **Quality**: Render Pipeline Asset có thể được override theo quality level.
2. Mở **URP Asset** đang dùng: tìm nhóm Lighting, Shadows, Quality/Rendering phù hợp phiên bản.
3. Kiểm tra **Renderer Data** và các Renderer Features: có SSAO/Screen Space Shadows/feature fullscreen nào bật không.
4. Kiểm tra **Camera**: HDR, anti-aliasing, render post-processing, renderer selection, Volume Layer Mask (khi được cung cấp).
5. Kiểm tra **GlobalVolume**: Profile có Bloom/Depth Of Field thật sự được add, active và override state của property phù hợp.
6. Nếu dùng **Camera Stack**, xác định Base/Overlay camera và pass hậu kỳ, tránh diễn giải GPU time như một camera độc lập.

Tên/nhóm setting thay đổi giữa URP versions; ví dụ số cascades và các lựa chọn render path có thể không giống nhau. Bài học cố tình nói theo **chức năng** để bạn xác minh trên Editor đúng phiên bản.

## 5. Điều chỉnh ánh sáng: Realtime, Baked và Mixed

### 5.1. Khi nào một đèn nên chạy realtime?

| Loại | Khi phù hợp | Điều phải kiểm tra |
| --- | --- | --- |
| **Realtime** | Đèn pin, đèn báo bật/tắt, vật di chuyển cần phản hồi ánh sáng. | Số pixel nhận sáng, shadow casters, số đèn ảnh hưởng một vật thể. |
| **Baked** | Tường/sàn/kiến trúc tĩnh, ánh sáng môi trường ít đổi. | Bộ nhớ lightmap, UV lightmap, chất lượng bake, probe cho vật động. |
| **Mixed** | Cảnh chủ yếu tĩnh nhưng cần một số bóng/ánh sáng tương tác động. | Lighting Mode hỗ trợ trong pipeline/version, Shadowmask và cách xử lý vật động. |

**Đèn baked không tự chiếu sáng một vật động giống đèn realtime ở mọi tình huống.** Vật di chuyển có thể lấy ánh sáng gián tiếp từ **Light Probes/Adaptive Probe Volumes** theo hệ thống đang dùng, hoặc nhận phần realtime theo Mixed mode. Kiểm tra trực tiếp trên nhân vật chuyển động.

**Baked không có nghĩa không trả giá:** lightmap thêm texture memory và bandwidth, có thể kéo theo tăng thời gian load hoặc chất lượng kém khi UV/bake settings sai. Khi đổi qua Baked, phải đo cả **GPU**, **bộ nhớ** và độ đúng của hình.

### 5.2. Ánh sáng nào thường không cần realtime shadow?

- Đèn trang trí nhỏ mà bóng hầu như không nhìn thấy;
- đèn fill dùng để nâng độ sáng vùng tối, không cần tạo nhiều lớp bóng;
- đèn có bán kính ảnh hưởng nhỏ nằm ngoài lộ trình camera;
- ánh sáng tĩnh của công trình có thể bake;
- VFX đèn lóe rất ngắn nếu thiết kế cho phép dùng emissive material/Bloom thay vì một realtime light mới mỗi particle.

**Không suy từ “đèn nhỏ” là “rẻ”.** Một point light lớn chiếu lên nhiều vật và bật bóng có thể đắt hơn vài đèn nhỏ không bóng. Độ phủ, shader, render path và số shadow casters mới quyết định chi phí.

### 5.3. URP Main Light và Additional Lights

Trong một scene URP phổ biến:

- **Main Light:** thường là Directional Light chính; shadow atlas/cascades được thiết lập riêng.
- **Additional Lights:** point/spot/directional khác tùy pipeline; cost phụ thuộc số đèn, phạm vi ảnh hưởng và renderer mode.
- **Per-object additional lights limit:** trong một số đường render URP Forward, giới hạn số đèn ảnh hưởng từng renderer có thể làm chênh lệch cả chất lượng và cost.
- **Forward+ / Deferred:** có cơ chế xử lý đèn khác; không thể khẳng định luôn nhanh hơn Forward trong mọi scene/hardware.

Khi test, chỉ đổi **một trong các yếu tố**: bật/tắt additional realtime lights, giảm range, bỏ shadow, đổi render path hoặc giảm per-object limit. Sau mỗi lần, ghi lại **lighting fidelity**: vùng nào tối đi, đèn nào không còn ảnh hưởng tới Player.

## 6. Bóng đổ: bốn đòn bẩy quan trọng

### 6.1. Shadow casters và receivers

Một renderer có thể **Cast Shadows** và/hoặc **Receive Shadows** tùy component, shader và pipeline. Shadow caster thường khiến hình học được render thêm trong shadow pass. Shadow receiver có thể khiến pixel shader phải lấy mẫu shadow map.

Vì vậy nên kiểm tra riêng:

- **Ai thật sự cần đổ bóng?** Player, tường lớn, vật chủ chốt cho cảm nhận vị trí.
- **Ai chỉ trang trí?** Hạt bụi, mảnh VFX, cỏ rất nhỏ, các chi tiết khó nhìn thấy bóng.
- **Ai cần nhận bóng?** Ground, vật thể tạo chiều sâu và tín hiệu gameplay.
- **Ai đang được vẽ nhiều lần?** Một mesh được nhiều đèn có shadows chiếu tới có thể tham gia nhiều shadow passes.

Trong Renderer Inspector, với một số loại renderer Unity cung cấp **Cast Shadows: On / Off / Two Sided / Shadows Only**; shader/pipeline có thể ảnh hưởng ý nghĩa. Với object nhỏ không ảnh hưởng gameplay, thử **Cast Shadows = Off**, đo và so sánh ảnh.

Đừng tắt tất cả bóng của nhân vật nếu người chơi cần bóng chân để ước lượng điểm tiếp đất.

### 6.2. Shadow distance

**Shadow Distance** hạn chế phạm vi camera mà realtime shadows được xử lý/hiển thị. Trong URP thường cấu hình tại URP Asset đang active và có thể chịu tác động của chất lượng/nền tảng.

Ví dụ mức thử nghiệm cho một scene third-person:

| Lượt | Shadow Distance | Quan sát cần ghi |
| --- | ---: | --- |
| A | 80 world units | Cây/tòa nhà xa còn đổ bóng không? |
| B | 50 world units | GPU ms giảm bao nhiêu? |
| C | 30 world units | Mất bóng xa có gây “pop” khi camera tiến? |

Các giá trị chỉ để **luyện đo**, không phải preset chung cho mobile. Với camera top-down nhìn gần, có thể giảm mạnh; với thế giới mở nhìn xa, giảm quá nhiều sẽ làm vùng xa mất chiều sâu.

**Lợi ích không nhất thiết tỷ lệ tuyến tính với khoảng cách.** Shadow atlas, culling và số casters trong phạm vi quyết định work. Một cảnh chỉ có caster gần camera có thể ít thay đổi khi giảm Shadow Distance.

### 6.3. Cascades cho directional shadow

Cascaded Shadow Maps chia vùng nhìn thành nhiều dải khoảng cách để phân bổ độ phân giải bóng phù hợp.

- **Ít cascades:** thường có ít vùng chiếu/render shadow hơn, có thể giảm chi phí nhưng bóng gần/xa dễ thiếu chi tiết hoặc có đường nối.
- **Nhiều cascades:** thường giữ chất lượng bóng ở nhiều khoảng cách tốt hơn nhưng có thể tăng shadow rendering, atlas/coordination cost.
- **Cascade splits:** quyết định cách phân bổ độ phân giải gần/xa, phải kiểm tra trên camera thật.
- **Bias/Normal Bias:** chỉnh để tránh “shadow acne” hoặc bóng tách khỏi chân vật; không dùng như nút tối ưu GPU chính.

URP hỗ trợ các lựa chọn cascades khác nhau theo bản và platform. Không lấy số cascades của HDRP/Built-in rồi áp cứng cho URP.

### 6.4. Shadow resolution, atlas và soft shadow

| Setting | Tác động thường gặp | Rủi ro |
| --- | --- | --- |
| **Main Light Shadow Resolution** | Chi tiết shadow map của đèn chính; shadow map lớn tăng memory/bandwidth và công việc pixel. | Bóng răng cưa hoặc quá mờ khi giảm. |
| **Additional Lights Shadow Atlas Resolution** | Ngân sách texture cho các đèn phụ đổ bóng. | Nhiều đèn chia atlas có thể bị giảm chi tiết. |
| **Soft Shadows / filtering** | Làm mượt cạnh bóng bằng bộ lọc lấy mẫu. | Nhiều taps/sample làm tăng GPU cost; thuật toán tùy pipeline. |
| **Shadow Distance/Cascades** | Phạm vi và phân vùng bóng realtime. | Bóng biến mất/cạnh phân vùng dễ thấy. |
| **Cast/Receive Shadows** | Những mesh và pixel thật sự dùng bóng. | Mất tín hiệu gameplay nếu tắt quá tay. |

**Point Light có bóng** có thể cần render shadow theo nhiều hướng (về mặt mô hình thường là sáu mặt), nên có khả năng đắt hơn một Spot Light đơn hướng với phạm vi tương đương. Cách triển khai cụ thể phụ thuộc pipeline/version; cần nhìn **Frame Debugger/GPU capture** thay vì nhân đơn giản số đèn với sáu cho mọi trường hợp.

### 6.5. Chọn thứ tự điều chỉnh bóng

Trong một scene nhiều đèn:

1. Xác định đèn **không cần đổ bóng**; tắt shadows của đèn đó trước.
2. Loại **shadow caster trang trí** không thấy được hoặc không có ý nghĩa.
3. Giới hạn **shadow distance** dựa trên camera gameplay.
4. Thử số **cascades**, splits và **resolution** với cùng camera path.
5. Nếu còn GPU-bound ở shadow sampling, thử **Hard vs Soft** với điều kiện art direction cho phép.
6. Đo lại và kiểm tra chính xác bóng dưới chân nhân vật, bóng cửa, bóng cover và các transition.

Không thay cả sáu thứ trong một lần thử; bạn sẽ không biết đổi nào tiết kiệm GPU và đổi nào phá hình.

## 7. Post processing: một hoặc nhiều pass trên toàn màn hình

### 7.1. Volume không phải phép màu miễn phí

Trong URP, **Volume** cung cấp nhiều override hậu kỳ như Bloom, Depth of Field, Color Adjustments, Tonemapping, Vignette (tùy package/version). Một **Global Volume** có hiệu lực rộng; **Local Volume** có vùng ảnh hưởng và blend tùy khoảng cách/priority.

Tuy nhiên **có Volume component trong scene chưa có nghĩa hiệu ứng đang chạy**. Cần kiểm tra:

- Profile có component hiệu ứng và component đang **active**;
- property override state/giá trị đã thiết lập;
- camera dùng Volume Layer Mask phù hợp;
- **Post Processing** đang được camera/pipeline cho phép;
- renderer hỗ trợ và feature không bị tắt theo quality preset;
- camera stacking và các Volume khác có thể ghi đè/blend.

Thử tắt một component Volume chỉ có ý nghĩa khi **trước đó hiệu ứng thực sự thấy rõ trên camera**. Nếu Bloom đang vô hiệu sẵn, “tắt Bloom” không giảm GPU là kết quả đúng, không phải Profiler hỏng.

### 7.2. Bloom

Bloom tạo quầng quanh vùng sáng; thường có bước giảm độ phân giải/blur rồi phối lại, nên tốn **fullscreen passes, texture memory và bandwidth**. Chi phí phụ thuộc triển khai, render resolution, HDR/threshold và thiết lập.

- Dùng Bloom để nhấn tín hiệu ánh sáng quan trọng, không biến mọi vật sáng thành mảng trắng.
- Giảm **intensity/threshold** chủ yếu đổi hình ảnh; **không bảo đảm giảm số pass GPU**.
- Nếu muốn giảm chi phí lớn, thử tắt Bloom hoặc chọn phiên bản/chất lượng Bloom thấp hơn mà pipeline hỗ trợ.
- Giữ nền tối/sáng đại diện khi so hình; Bloom đôi khi gần như vô hình trên cảnh quá sáng.

**Đèn emissive + Bloom** có thể thay một số đèn trang trí realtime, nhưng **emissive material không tự chiếu sáng dynamic objects giống realtime light**. Đừng thay đèn gameplay cần soi Player bằng billboard emissive chỉ để tiết kiệm GPU.

### 7.3. Depth of Field, Motion Blur và Color Grading

| Hiệu ứng | Chi phí/rủi ro thường gặp | Cách xác nhận |
| --- | --- | --- |
| **Depth of Field (DoF)** | Blur phụ thuộc depth/circle of confusion; có thể tốn nhiều pass/bandwidth, gây mờ HUD/điểm ngắm nếu cấu hình sai. | Tắt DoF, đo GPU và kiểm tra camera chuyển động. |
| **Motion Blur** | Có thể cần motion vectors/history; tăng pass, dễ tạo ghosting và khó đọc gameplay tốc độ cao. | Tắt/giảm theo render pipeline support; test di chuyển nhanh. |
| **Color Adjustments/Tonemapping** | Có thể hợp nhất vào color grading/final pass; đôi khi bật/tắt không giảm cost đáng kể. | Dựa trên GPU capture, không kỳ vọng mỗi override là một pass riêng. |
| **Vignette/Film Grain** | Thường xử lý toàn màn hình hoặc gộp với final pass tùy version. | So hình và GPU ms, không đoán từ số checkbox. |
| **Chromatic Aberration** | Thêm màu lệch rìa, có thể gây khó nhìn UI/văn bản. | Kiểm tra chất lượng và cost với gameplay camera thật. |

**Không phải post effect nào cũng tạo một full-screen pass riêng.** URP có thể gộp một số hiệu ứng, dùng intermediate texture chung hoặc có tối ưu chuyên biệt. Vì vậy bật/tắt một component mà GPU không thay đổi rõ vẫn là kết quả hợp lý.

### 7.4. SSAO và Renderer Features

**Screen Space Ambient Occlusion (SSAO)** trong URP thường là một **Renderer Feature** với setting/sample/bước blur và tài nguyên depth/normal phù hợp (chi tiết phụ thuộc version), chứ không nhất thiết là một component Volume giống Bloom.

Để đo SSAO:

1. Mở **Renderer Data** mà camera thật sự dùng.
2. Xác định **SSAO Renderer Feature** có đang active.
3. Chụp hình các góc tiếp xúc sàn/tường, nơi AO hiện rõ.
4. Tắt feature trong một **cấu hình thử có kiểm soát** (hoặc tạm bật/tắt trên editor khi không thu frame thời gian).
5. Build lại với cấu hình A/B tương ứng nếu feature thay shader variants/render passes theo build.
6. So GPU ms và chất lượng bóng góc, không coi đây là thay thế bóng realtime hay baked AO.

**Không giả định gọi `Volume.profile.TryGet<SSAO>()`** sẽ điều khiển SSAO trên mọi URP version. Nếu tính năng là Renderer Feature, phải dùng đúng API/config của Renderer Feature đó. HDRP còn có hệ screen-space effects và Volume riêng; không sao chép logic URP một cách máy móc.

## 8. Render scale, HDR, MSAA và số pixel

### 8.1. Pixel count thường thay đổi theo bình phương tỷ lệ

Giả sử internal render scale giảm từ **1,0 xuống 0,8** cả hai chiều, số pixel nền lý thuyết thay đổi:

\[
0{,}8 \times 0{,}8 = 0{,}64
\]

Tức khoảng **64% số pixel** so với ban đầu, giảm khoảng **36% pixel nền**. Điều này **không đồng nghĩa GPU frame time giảm 36%**, vì geometry, shadow maps ở độ phân giải riêng, CPU và các pass khác không nhất thiết giảm tương ứng.

Với post effect fullscreen và fragment-bound scene, giảm render scale là thử nghiệm hữu ích để xác nhận bottleneck về pixel/fill/bandwidth. Nhưng phải ghi rõ độ sắc nét, text/UI, aliasing và upscale; đừng thay render scale trong cùng lượt thử riêng về shadow distance.

### 8.2. HDR và intermediate textures

- **HDR camera/render target** cho phép dải sáng rộng hơn và hỗ trợ một số quy trình Bloom/Tonemapping, nhưng có thể làm tăng chi phí texture/bandwidth.
- **Intermediate textures** dùng cho một số hậu kỳ, camera stack, renderer feature, copy color/depth và anti-aliasing.
- **MSAA** có ích ở cạnh hình học trong trường hợp thích hợp nhưng tốn memory/bandwidth, hỗ trợ thay đổi theo render path và platform.
- **TAA/FXAA/SMAA** là lựa chọn chống răng cưa có mô hình chi phí/artifact khác; TAA có thể có history/ghosting, cần kiểm tra version/pipeline.

Giữ những lựa chọn này **cố định** khi thử riêng ánh sáng/bóng/hậu kỳ. Nếu GPU vẫn chậm sau khi giảm các pass đó, mới lập phép đo độc lập cho render scale, HDR hoặc anti-aliasing.

### 8.3. Camera stacking và nhiều camera

Một camera minimap, reflection camera hoặc Overlay camera có thể làm render thêm scene/pass. Nếu bật post processing cho nhiều camera theo những cách khác nhau, chi phí tổng không đơn giản bằng chi phí của Main Camera.

Khi đọc Frame Debugger, kiểm tra **camera nào sinh mỗi pass**. Đừng tắt Bloom trên Main Camera rồi kết luận toàn bộ ứng dụng không còn hậu kỳ khi camera khác vẫn đang render.

## 9. Script 1 — Đổi từng kịch bản chất lượng để đo

Tạo file `Assets/Scripts/GpuFeatureScenarioController.cs` trong project URP. Ví dụ này dùng API `UnityEngine.Rendering.Universal` nên **chỉ biên dịch khi project có package URP tương thích**.

Script không sửa URP Asset hoặc Renderer Data tại runtime. Nó chỉ thay **Light.shadows**, trạng thái **Additional Lights** và hai component **Bloom/DepthOfField** trên một bản **Volume Profile runtime**, đủ cho phép đo bật/tắt tại cùng scene.

```csharp
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public sealed class GpuFeatureScenarioController : MonoBehaviour
{
    [Header("Scene references")]
    [SerializeField] private Light mainDirectionalLight;
    [SerializeField] private Light[] additionalRealtimeLights;
    [SerializeField] private Volume globalVolume;

    private LightShadows originalMainShadows;
    private bool[] originalAdditionalEnabled;

    private Bloom bloom;
    private DepthOfField depthOfField;
    private bool originalBloomActive;
    private bool originalDofActive;

    private bool initialized;

    private void Awake()
    {
        if (mainDirectionalLight == null)
        {
            Debug.LogError(
                "Thiếu Main Directional Light.", this
            );
            enabled = false;
            return;
        }

        originalMainShadows = mainDirectionalLight.shadows;

        if (additionalRealtimeLights == null)
            additionalRealtimeLights = new Light[0];

        originalAdditionalEnabled =
            new bool[additionalRealtimeLights.Length];

        for (int i = 0; i < additionalRealtimeLights.Length; i++)
        {
            Light light = additionalRealtimeLights[i];

            if (light != null)
                originalAdditionalEnabled[i] = light.enabled;
        }

        // profile tạo/lấy profile riêng cho Volume instance.
        // Không sửa sharedProfile là asset của project.
        if (globalVolume != null &&
            globalVolume.sharedProfile != null)
        {
            VolumeProfile runtimeProfile = globalVolume.profile;

            if (runtimeProfile.TryGet(out bloom))
                originalBloomActive = bloom.active;

            if (runtimeProfile.TryGet(out depthOfField))
                originalDofActive = depthOfField.active;
        }

        initialized = true;
        RestoreBaseline();
    }

    private void RestoreBaseline()
    {
        if (!initialized)
            return;

        mainDirectionalLight.shadows = originalMainShadows;

        for (int i = 0; i < additionalRealtimeLights.Length; i++)
        {
            Light light = additionalRealtimeLights[i];

            if (light != null)
                light.enabled = originalAdditionalEnabled[i];
        }

        if (bloom != null)
            bloom.active = originalBloomActive;

        if (depthOfField != null)
            depthOfField.active = originalDofActive;
    }

    public void SetBaseline()
    {
        RestoreBaseline();
        Debug.Log("GPU test: Baseline", this);
    }

    public void TestWithoutMainShadows()
    {
        RestoreBaseline();

        if (initialized)
            mainDirectionalLight.shadows = LightShadows.None;

        Debug.Log("GPU test: Main shadows OFF", this);
    }

    public void TestWithoutAdditionalLights()
    {
        RestoreBaseline();

        foreach (Light light in additionalRealtimeLights)
        {
            if (light != null)
                light.enabled = false;
        }

        Debug.Log("GPU test: Additional lights OFF", this);
    }

    public void TestWithoutBloom()
    {
        RestoreBaseline();

        if (bloom == null)
        {
            Debug.LogWarning(
                "Volume không có Bloom component.", this
            );
            return;
        }

        bloom.active = false;
        Debug.Log("GPU test: Bloom OFF", this);
    }

    public void TestWithoutDepthOfField()
    {
        RestoreBaseline();

        if (depthOfField == null)
        {
            Debug.LogWarning(
                "Volume không có DepthOfField component.", this
            );
            return;
        }

        depthOfField.active = false;
        Debug.Log("GPU test: DoF OFF", this);
    }

    private void OnDisable()
    {
        // Trả scene về trạng thái ban đầu khi tắt script.
        RestoreBaseline();
    }
}
```

### 9.1. Cách nối vào scene

1. Gắn `GpuFeatureScenarioController` lên `BenchmarkControls`.
2. Kéo `MainDirectionalLight` vào field chính.
3. Kéo **ba Light realtime** từ `WarningLights` vào mảng additional; **không** kéo Main Light lặp vào mảng.
4. Kéo **GlobalVolume** vào field Volume; đảm bảo profile có **Bloom** và **Depth Of Field** đang active, và camera cho phép post-processing.
5. Tạo năm nút UI: **Baseline**, **No Main Shadows**, **No Additional Lights**, **No Bloom**, **No DoF**.
6. Nối mỗi Button tới đúng public method. Không gọi các method này liên tục trong `Update`.
7. Chuyển từng kịch bản, chờ một khoảng ổn định rồi mới ghi capture trên thiết bị.

**Không gọi cả bốn method “No…” theo thứ tự để tạo một cấu hình tổng hợp.** Mỗi method trước hết gọi `RestoreBaseline()`, nên ý nghĩa của nó là **một thay đổi đơn lẻ**. Nếu muốn preset phối hợp nhiều thay đổi, cần viết phương thức riêng, định nghĩa/ghi dữ kiện rồi đo preset đó trong một lượt riêng.

### 9.2. Những giới hạn có chủ đích của code

- `Light.shadows = None` tắt **realtime shadow** của Main Light, không tự xóa phần bóng **đã bake** trong lightmap hoặc shadowmask.
- Tắt Additional Light đã bake có thể **không làm mất** contribution đã bake nếu chưa bake lại; bài đo nên chọn các **realtime additional lights**.
- `globalVolume.profile` tạo/lấy profile instance dùng runtime; **không chỉnh `sharedProfile`** hoặc asset gốc trong project bằng script test. Unity/Volume quản lý vòng đời instance theo component/pipeline; không tạo profile mới mỗi lần bấm nút.
- Nếu có **Volume khác** ghi đè Bloom/DoF hoặc camera không nhận post-processing, hình ảnh có thể không thay đổi. Điều đó phải được kiểm tra trước phép đo.
- Các thay đổi về **SSAO Renderer Feature, cascade count, shadow atlas resolution, render scale, HDR hoặc URP Asset** không nằm trong script, vì thường cần **cấu hình quality/build riêng** để so sánh chính xác, không nên chỉnh asset đang dùng một cách ngầm định trong runtime.
- Log xuất hiện **khi nhấn nút**, không phải mỗi frame. Đừng spam nút trong lúc thu capture ổn định.

## 10. Script 2 — Đường camera lặp lại để giữ góc nhìn nhất quán

Tạo file `Assets/Scripts/GpuBenchmarkCameraSweep.cs`. Nó giúp camera lặp lại tuyến đường ngắn, khiến số object/shadow casters trong view tương đối giống nhau giữa các lượt đo.

```csharp
using UnityEngine;

public sealed class GpuBenchmarkCameraSweep : MonoBehaviour
{
    [SerializeField] private Transform startPoint;
    [SerializeField] private Transform endPoint;

    [SerializeField, Min(0.1f)]
    private float sweepSeconds = 12f;

    private float elapsed;
    private bool running;

    public void StartSweep()
    {
        if (startPoint == null || endPoint == null)
        {
            Debug.LogWarning(
                "Chưa gán Camera Start/End.", this
            );
            return;
        }

        elapsed = 0f;
        running = true;
        ApplyPose(0f);
    }

    private void Update()
    {
        if (!running)
            return;

        elapsed += Time.deltaTime;
        float normalized = Mathf.Clamp01(
            elapsed / sweepSeconds
        );

        ApplyPose(normalized);

        if (normalized >= 1f)
            running = false;
    }

    private void ApplyPose(float t)
    {
        Vector3 position = Vector3.Lerp(
            startPoint.position,
            endPoint.position,
            t
        );

        Quaternion rotation = Quaternion.Slerp(
            startPoint.rotation,
            endPoint.rotation,
            t
        );

        transform.SetPositionAndRotation(
            position, rotation
        );
    }
}
```

**Thao tác:** gắn script lên Main Camera, tạo hai Empty Transform `CameraStart`/`CameraEnd` có cùng quỹ đạo bạn muốn thử, nối nút **Start Sweep** tới `StartSweep()`. Trước mỗi lượt:

1. Đặt lại trạng thái scene/NPC/VFX về cùng checkpoint.
2. Chọn một kịch bản bằng `GpuFeatureScenarioController`.
3. Chờ shaders/asset/lighting được warm-up theo mục đích phép đo.
4. Nhấn Start Sweep và thu đoạn thời gian camera di chuyển.
5. Lưu capture và ghi kịch bản.

**Không chạy đồng thời Cinemachine hoặc camera-follow script khác đang ghi Transform của Main Camera**, nếu không tuyến đường sẽ không xác định. Nếu cần benchmark camera động đã có trong game, hãy dùng replay/input ghi sẵn của chính hệ camera đó thay vì thêm hai owner.

`Time.deltaTime` khiến camera tuân thủ đồng hồ gameplay; so cùng `Time.timeScale = 1`. Nếu trò chơi pause trong quá trình đo, phải loại lần thử hoặc định nghĩa riêng bài kiểm tra pause.

## 11. Kế hoạch A/B với đúng một biến mỗi lượt

### 11.1. Bảng thí nghiệm đề xuất

| Lượt | Thay đổi duy nhất so với baseline | Chỉ số chính | Kiểm tra hình ảnh |
| --- | --- | --- | --- |
| **A** | Toàn bộ bật theo cấu hình ban đầu | GPU p50, p95, CPU Main/Render | Ảnh chuẩn tại 3 checkpoint. |
| **B** | Tắt realtime shadow Main Light | GPU time, shadow passes | Bóng chân/cover biến mất ở đâu? |
| **C** | Tắt các Additional Lights realtime của demo | GPU time, lighting passes | Nhân vật, vùng cảnh báo còn đọc được? |
| **D** | Tắt Bloom | GPU time, post passes | Tín hiệu biển hiệu/nút tương tác có mất không? |
| **E** | Tắt Depth of Field | GPU time, post passes | Tiêu điểm gameplay rõ hơn hay tệ đi? |
| **F** | Giảm shadow distance, giữ mọi thứ khác | GPU time, shadow coverage | Có pop bóng ở xa không? |
| **G** | Giảm main shadow resolution, giữ mọi thứ khác | GPU time/memory | Bóng gần bị răng cưa? |
| **H** | Giảm cascade count, giữ mọi thứ khác | GPU time/cascades | Transition/độ nét bóng theo khoảng cách? |
| **I** | Tắt SSAO trong Renderer Data được dùng | GPU time và passes | Góc tường/chân vật mất chiều sâu? |
| **J** | Render scale 1,0 → 0,8 | GPU time và chất lượng | Cạnh hình, text và upscale có chấp nhận? |

Các lượt A–E chạy được bằng script. F–J thường cần cấu hình URP Asset/Renderer/Quality hoặc build profile riêng. **Không sửa tất cả lúc một lần rồi so với A** nếu mục đích là quy nguyên nhân.

### 11.2. Warm-up và ghi dữ liệu

- Dùng **Development Build** có Profiler kết nối tới đúng **Player trên thiết bị đích**.
- Bật module cần điều tra, ghi **CPU Usage, GPU Usage** (khi được hỗ trợ), Rendering và tài nguyên liên quan.
- Chạy một đoạn warm-up ngắn, ví dụ **15–30 giây**, để bỏ quá trình load/compile đầu tiên khỏi capture gameplay ổn định.
- Thu **đoạn camera sweep**, lặp **ít nhất ba lượt** cho mỗi biến thể với cùng scene reset.
- Ghi median/p95 và các frame bất thường; phân biệt spike do **chuyển kịch bản** với chi phí khi kịch bản đã ổn định.
- Với các thay đổi URP Asset/Renderer có thể làm thay shader variants, **build lại** và ghi flag/build ID tương ứng.
- Kiểm tra thêm trong **release build** trên cùng thiết bị để không đánh đồng chi phí Dev/Profiler với bản phát hành.

**Không dùng Deep Profiling** cho baseline GPU nếu không có lý do; instrumentation managed có thể làm thay đổi frame pacing. Nếu GPU module không có số liệu trên thiết bị, dùng GPU profiler của platform và ghi rõ **“không khả dụng”** với Unity GPU module.

### 11.3. Bảng số liệu minh họa, không phải kết quả đo thật

**Toàn bộ số sau chỉ là giả định để luyện cách đọc profile.**

| Biến thể | GPU p50 (ms) | CPU Main p50 (ms) | Nhận định ban đầu |
| --- | ---: | ---: | --- |
| A — Baseline | 22,0 | 9,5 | GPU vượt ngân sách 16,67 ms của mục tiêu 60 FPS. |
| B — No Main Shadows | 16,8 | 9,4 | Shadows có thể là nhóm cost lớn; phải kiểm tra bóng gameplay. |
| C — No Additional Lights | 19,6 | 9,2 | Đèn phụ có cost, chưa đủ một mình để đạt budget. |
| D — No Bloom | 20,1 | 9,5 | Bloom có cost nhưng không phải nguồn nặng nhất. |
| E — No DoF | 21,4 | 9,5 | DoF trong cảnh này có tác động nhỏ hơn. |

Từ ví dụ, **không** được kết luận “tắt tất cả hiệu ứng sẽ đạt 11 ms” bằng cách cộng các mức giảm. Chi phí có thể tương tác giữa các pass, bandwidth, culling và shader variants. Phải đo **preset phối hợp** riêng.

Tương tự, GPU p50 = 16,8 ms ở B vẫn **hơi vượt** ngân sách 16,67 ms, chưa kể p95/spikes và frame pacing. Không tuyên bố đã bảo đảm 60 FPS.

## 12. Đọc Unity Profiler, Frame Debugger và GPU capture

### 12.1. Profiler trên thiết bị

Các bước:

1. Build và chạy player thật trên thiết bị đích.
2. Trong Editor, mở **Window → Analysis → Profiler**, attach đúng player thay vì mục **Editor**.
3. Thu baseline và chọn một frame/đoạn có GPU time cao đáng tin cậy.
4. Đối chiếu CPU Main Thread/Render Thread, WaitForTargetFPS, Gfx.WaitForPresent... nếu có.
5. Xem **GPU Usage** để tìm vùng Shadow/Rendering/Post Processing khi module cung cấp mẫu theo pass.
6. Ghi Build/Quality/Resolution/Render Scale, không chỉ screenshot biểu đồ.

**GPU frame time không có nghĩa tự động tin cậy trên mọi thiết bị.** GPU timestamp/counter có thể thiếu, bị trễ hoặc chỉ phản ánh một tập pass. Trường hợp này dùng công cụ tương ứng: **Android GPU Inspector**, RenderDoc (nếu platform/driver hỗ trợ), hoặc **Xcode Metal GPU tools** trên iOS.

### 12.2. Frame Debugger trả lời câu hỏi khác Profiler

**Frame Debugger** giúp nhìn các draw events/render passes theo thứ tự và xác định:

- Camera nào đang render;
- shadow map pass của main/additional lights;
- opaque/transparent/post passes;
- Renderer Features có tạo thêm pass không;
- texture trung gian/copy/screen-space effects.

Nhưng **Frame Debugger không thay thế GPU timing chính xác trên thiết bị**; bật nó có thể thay lịch render và overhead. Dùng nó để **giải thích vì sao** có pass, rồi đo mức chi phí bằng Profiler/platform GPU capture.

### 12.3. Kết hợp CPU/GPU findings

| Điều quan sát | Giả thuyết | Bước xác nhận |
| --- | --- | --- |
| GPU cao, CPU rảnh/chờ | GPU-bound do shader, shadow hoặc post | Tắt một pass nặng, so GPU time. |
| CPU render thread cao, GPU không cao | Nhiều Renderer/Draw Calls, culling hoặc setup | Xem Rendering batches/SetPass và CPU Timeline. |
| GPU cao khi nhiều đèn point shadows | Shadow passes nhiều hướng, casters nhiều | Tắt shadows của đèn phụ, so pass + GPU. |
| GPU cao chủ yếu khi camera đi qua cỏ/particle | Transparent overdraw / fill rate | Giảm diện tích overdraw, giữ lighting không đổi. |
| GPU tăng theo resolution, CPU gần như không đổi | Pixel shading/bandwidth bound | Thử render scale riêng. |
| FPS thấp nhưng GPU/CPU work đều thấp | VSync/frame cap/pacing hoặc throttling | Kiểm tra cap, refresh, nhiệt và OS. |

Không nên tối ưu ánh sáng nếu bottleneck thật sự nằm ở **CPU physics hoặc scripting**. Bài này tập trung ánh sáng/post nhưng quy trình đo phải luôn xác nhận **đúng nút cổ chai**.

## 13. Đánh đổi chất lượng và tính đúng gameplay

### 13.1. Shadow không chỉ là trang trí

Trong game platformer, bóng nhân vật trên nền giúp người chơi dự đoán vị trí tiếp đất. Trong game stealth, bóng và ánh sáng có thể là thông tin gameplay. Vì vậy “tắt toàn bộ shadow để tăng FPS” có thể là **sai sản phẩm** dù GPU giảm 5 ms.

Khi thiết kế quality presets:

- Giữ **bóng quan trọng ở vùng gần nhân vật**;
- Giảm shadow distance cho vật thể xa;
- tắt caster nhỏ/ít ý nghĩa thay vì tắt caster của Player;
- chuyển chi tiết tĩnh sang baked khi môi trường cho phép;
- giữ vùng đọc hành động/đạn/telegraph rõ bằng ánh sáng hoặc VFX tối ưu.

Một preset thấp có thể dùng bóng cứng độ phân giải vừa đủ, trong khi preset cao dùng cascades/soft shadow nhiều hơn. Nhưng **cùng gameplay logic phải đúng** ở cả hai.

### 13.2. Bake chiếu sáng: cần kiểm tra cả vật tĩnh và vật động

Một bức tường được bake đẹp không có nghĩa Player chuyển động sẽ nhìn đúng:

- Light Probes hoặc hệ probe phù hợp phải có coverage đúng.
- Mixed lighting và shadowmask tùy mode/pipeline/version.
- Dynamic objects có thể cần nhận realtime direct light/bóng theo thiết kế.
- Lightmap có thể bị quá lớn hoặc gặp seam/UV lỗi; tăng memory làm thiết bị chậm khi tải.

Hãy thử nhân vật chạy qua vùng sáng/tối, cửa mở đóng và scene chuyển thời gian trong ngày. Nếu đèn cần thay đổi real-time, baked light phải có kế hoạch riêng chứ không được xem là thay thế trực tiếp.

### 13.3. Bloom/DoF và khả năng đọc UI

Khi hạ hậu kỳ:

- Tắt **Bloom** có thể làm hiệu ứng mục tiêu/telegraph mất độ nổi bật. Có thể thay bằng VFX/emissive art rẻ hơn mà vẫn giữ tín hiệu.
- Tắt **DoF** đôi khi làm gameplay dễ đọc hơn; nhưng nếu DoF phục vụ cutscene, nên dùng quality/camera policy theo ngữ cảnh.
- Giảm render scale quá mức làm chữ nhỏ hoặc vạch ngắm nhòe; kiểm tra UI ở **Game view và player thật**.
- Dùng Screen Space Ambient Occlusion để tăng chiều sâu nhưng không dựa vào nó để xác định mọi collision/hitbox.

**Định nghĩa “đẹp đủ” bằng kiểm thử có tiêu chí**, không chỉ theo cảm tính của người tối ưu.

## 14. Những lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Chỉnh URP Asset nhưng build không đổi | Quality đang override bằng URP Asset khác. | Xác nhận Graphics/Quality asset **thực sự active**. |
| Tắt Bloom không thay hình | Camera post-process tắt, Bloom không active, Volume Mask sai hoặc Volume khác ghi đè. | Kiểm tra Camera, Profile, Volume priority/weight. |
| Tắt Bloom nhưng GPU time không giảm | Hiệu ứng đã bị disable hoặc các bước được gộp/chi phí không đáng kể. | Xác minh pass bằng Frame Debugger, đo lại nhiều lượt. |
| Đèn Additional không thay đổi sau khi disable | Ánh sáng đã bake, hoặc một đèn khác vẫn chiếu cùng vùng. | Dùng realtime lights rõ ràng, kiểm tra baked contribution. |
| Bóng xa đột nhiên biến mất khi camera tiến | Shadow Distance quá ngắn hoặc cascade splits gây transition. | Tăng distance/đổi splits, test quỹ đạo camera. |
| Bóng răng cưa | Shadow atlas/resolution nhỏ so với kích thước vùng nhìn. | Điều chỉnh resolution/cascades, xem aliasing và bias. |
| Bóng bị tách khỏi chân vật | Bias/Normal Bias quá lớn hoặc caster/receiver khác thiết lập. | Chỉnh bias từng bước, xem geometry/material. |
| Các vệt đen kỳ lạ trên mặt sáng | Shadow acne/bias quá thấp. | Tinh chỉnh bias/normal bias, light direction. |
| Bật Soft Shadows làm chậm GPU | Tăng shadow filtering cost hoặc shader taps. | Thử hard shadow/quality thấp hơn và so hình. |
| Point Light có shadow làm scene nặng | Nhiều shadow directions/casters, atlas và sampling. | Tắt shadow không cần hoặc dùng spot/baked phù hợp. |
| Tắt đèn nhưng cảnh vẫn có GI | Baked lightmaps, probes hoặc environment lighting. | Phân biệt direct realtime với dữ liệu bake. |
| SSAO tắt trong Volume nhưng hình không đổi | SSAO của URP nằm ở Renderer Feature trong workflow hiện hành. | Kiểm tra Renderer Data/feature đúng phiên bản. |
| Shadow cost giảm nhưng FPS không tăng | CPU bottleneck/frame cap hoặc GPU pass khác chi phối. | Xem CPU/GPU/pacing, kiểm tra targetFrameRate/VSync. |
| GPU Profiler không hiện timing | Device/Graphics API không hỗ trợ counter/module. | Dùng platform GPU profiling, không điền số ước đoán. |
| A/B rất nhiễu | Khác camera path, nhiệt, resolution, shader warm-up hoặc scene state. | Reset scene, cố định config, warm-up và đo lặp. |
| Shader/material màu hồng sau đổi pipeline | Shader không tương thích URP/HDRP hoặc variant compile lỗi. | Kiểm tra pipeline/shader và build logs trước benchmark. |
| GPU nhanh nhưng UI/nhân vật khó nhìn | Tối ưu phá art direction/gameplay readability. | Hoàn tác hoặc thiết kế giải pháp thay thế có tiêu chí rõ. |
| Chụp được hình đẹp nhưng không có profile | Chỉ dùng screenshot hoặc Frame Debugger, chưa thu GPU metrics. | Lưu capture và metadata của Development Build. |

## 15. Bài tập tự luyện

### Bài 1 — Tính ngân sách và nút cổ chai

Game đặt mục tiêu 60 FPS. Development Build trên điện thoại cho CPU Main Thread p50 = **10,2 ms**, GPU p50 = **23,5 ms** khi camera nhìn qua sân có nhiều đèn và Bloom. Hãy xác định **ứng viên bottleneck**, mức vượt ngân sách GPU và hai kịch bản A/B đầu tiên đáng thử.

### Bài 2 — Shadow distance và chất lượng

Một level third-person có bóng chân Player quan trọng trong phạm vi 10 m, trong khi bóng cây xa trên 70 m khó thấy. Shadow Distance baseline = 100 m. Đề xuất hai mức thử mới và mô tả **ba lỗi hình ảnh** cần phát hiện khi giảm.

### Bài 3 — Render scale và pixel count

Độ phân giải nội bộ 1920 × 1080 tại Render Scale = 1. Nếu Render Scale = 0,75 ở cả hai chiều, tỷ lệ pixel còn lại là bao nhiêu? Vì sao không được kết luận GPU time chắc chắn giảm đúng cùng phần trăm?

### Bài 4 — Volume, SSAO và bật/tắt đúng phạm vi

Bạn dùng URP. Cảnh có Global Volume chứa Bloom/Depth Of Field, trong khi SSAO được bật dưới Renderer Feature. Code `volume.profile.TryGet<Bloom>()` hoạt động, nhưng bạn không tìm thấy SSAO trong Volume Profile. Làm thế nào để đo riêng cost của SSAO mà không sửa nhầm Bloom? Vì sao cần ghi đúng Renderer Data được camera sử dụng?

### Bài 5 — Suy luận từ capture minh họa

Cùng một scene/camera/thiết bị, bạn thu được các số **giả định**: baseline GPU = 22,0 ms, No Main Shadows = 16,8 ms, No Bloom = 20,1 ms. Nếu bóng nhân vật rất quan trọng với gameplay, bạn có nên ship luôn cấu hình No Main Shadows không? Hãy đề xuất ít nhất ba phương án giảm cost nhưng giữ thông tin bóng.

### Gợi ý tự đối chiếu

**Bài 1:** ngân sách 60 FPS khoảng **16,67 ms**. GPU vượt khoảng **23,5 - 16,67 = 6,83 ms**, trong khi CPU 10,2 ms; GPU là ứng viên bottleneck. Nên thử tắt **main/additional realtime shadows** hoặc **Bloom** từng kịch bản, đo lại pass/GPU và kiểm tra hình ảnh, không giảm tất cả cùng lúc.

**Bài 2:** có thể thử **60 m** rồi **35 m** (giá trị minh họa). Kiểm tra bóng biến mất đột ngột/pop khi camera tiến, bóng chân/cover gần có còn đủ rõ và sự thay đổi độ nét/cascade transition trong vùng quan trọng. Nếu cảnh gameplay có camera nhìn xa bất thường, phải test thêm góc đó.

**Bài 3:** tỷ lệ pixel là \(0{,}75^2 = 0{,}5625\) → **56,25%** số pixel, giảm lý thuyết **43,75%** diện tích pixel. GPU time không giảm đúng tỷ lệ vì geometry, shadow maps, CPU/setup, shader passes và memory access không hoàn toàn theo resolution.

**Bài 4:** SSAO của cấu hình này nằm trong **Renderer Feature**, vì vậy tạo **bản cấu hình Renderer Data A/B** có/tắt SSAO, đảm bảo camera dùng đúng renderer, build/capture cùng scene/quality và so hình ở các góc tiếp xúc. Không gọi TryGet SSAO trên Volume chỉ vì Bloom là Volume override.

**Bài 5:** **Không** ship chỉ vì GPU giảm 5,2 ms khi bóng chân mất. Thử tắt shadow của vật trang trí/đèn phụ, giảm shadow distance nhưng giữ bóng vùng gần, điều chỉnh cascade/resolution, bake ánh sáng tĩnh hoặc dùng shadow riêng cho nhân vật theo art direction; sau đó đo GPU lại và kiểm tra điểm tiếp đất.

## 16. Checklist trước khi chốt chất lượng GPU

- [ ] Đã xác minh đúng **URP Asset, Renderer Data và Quality preset** đang hoạt động trên thiết bị.
- [ ] Đã xác định GPU thật sự là nút cổ chai, không nhầm WaitForTargetFPS với công việc GPU.
- [ ] Đã ghi target FPS, GPU frame budget, thiết bị, graphics API, render scale, HDR/MSAA và build flags.
- [ ] Có baseline và các lượt A/B **chỉ đổi một nhóm thiết lập** mỗi lần.
- [ ] Realtime/Baked/Mixed lights được chọn theo mức độ động của scene và khả năng nhận sáng của object.
- [ ] Additional Lights chỉ có shadows khi chúng thật sự cần bóng; phạm vi đèn phù hợp thiết kế.
- [ ] Đã kiểm tra shadow casters/receivers trên mesh nhỏ, VFX, foliage và nhân vật quan trọng.
- [ ] Shadow Distance và Cascades phù hợp camera path; không có pop bóng khó chịu trong vùng gameplay.
- [ ] Shadow Resolution, atlas, Soft Shadows và Bias được chỉnh dựa trên profile **và hình ảnh**.
- [ ] Global/Local Volume và camera post-processing thực sự active trước khi so bật/tắt.
- [ ] Bloom, DoF, SSAO/Renderer Features được đo theo **đúng API và vị trí cấu hình** của pipeline.
- [ ] Không đồng thời đổi render scale/HDR/MSAA khi đang cô lập cost của shadow hoặc Bloom.
- [ ] Đã dùng Frame Debugger để xem pass và GPU Profiler/platform tool để đo thời gian.
- [ ] Đã chạy camera path cố định, reset scene, warm-up và lặp nhiều lượt trên **cùng thiết bị đích**.
- [ ] Đã ghi p50/p95, artifact hình ảnh, memory/bandwidth nếu liên quan và metadata capture.
- [ ] Đã kiểm tra nhân vật, vật cản, ánh sáng báo nguy và UI vẫn **dễ đọc ở preset thấp**.
- [ ] Đã xác minh release build thay vì chỉ dựa vào Development Build/Editor.
- [ ] Nếu cải thiện không đáng kể hoặc phá gameplay, đã hoàn tác và thử giả thuyết khác.

**Kết luận:** ánh sáng, bóng đổ và post processing là các công cụ tạo chiều sâu thị giác nhưng cũng có thể khiến GPU phải render thêm shadow maps, lấy mẫu nhiều lần và chạy các pass toàn màn hình. Với GAME_UNITY, quy trình đúng là **xác nhận GPU-bound, cô lập từng setting, đo trên thiết bị đích và kiểm tra chất lượng hình ảnh**. Một thay đổi chỉ đáng giữ khi tiết kiệm được thời gian GPU có ý nghĩa mà vẫn bảo toàn tín hiệu gameplay, nhất là bóng nhân vật, ánh sáng tương tác và khả năng đọc cảnh ở chất lượng phát hành.
