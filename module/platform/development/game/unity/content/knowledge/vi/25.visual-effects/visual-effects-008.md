# Thiết kế mức chi tiết và phương án giảm chất lượng cho hiệu ứng hình ảnh trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình C# với `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một cảnh chiến đấu có thể chạy mượt với vài hiệu ứng lửa nhưng giảm khung hình mạnh khi nhiều vụ nổ, khói, tia lửa và vệt sáng cùng xuất hiện. **Tối ưu VFX không chỉ là giảm số hạt**: cần quyết định hiệu ứng nào giữ lại, khoảng cách nào dùng bản đơn giản hơn và thiết bị nào phải dùng phương án thay thế.

Bài thuộc chương **Hiệu ứng hình ảnh**, tập trung vào **mức chi tiết (Level of Detail – LOD)** và **phương án giảm chất lượng (quality fallback)** của VFX. Sau bài, bạn có thể:

1. Phân loại chi phí VFX thành simulation, rendering, overdraw, ánh sáng, collision và tài nguyên.
2. Thiết kế các mức **High / Medium / Low / Off** giữ nguyên tín hiệu gameplay quan trọng.
3. Chọn LOD theo khoảng cách, kích thước trên màn hình, mức ưu tiên và ngân sách toàn cảnh.
4. Phân biệt cách tối ưu **Particle System** và **Visual Effect Graph**.
5. Dùng C# chuyển chất lượng hiệu ứng môi trường theo khoảng cách với **hysteresis** và giới hạn tần suất kiểm tra.
6. Thiết kế hiệu ứng one-shot chọn chất lượng khi sinh để tránh giật/popping giữa animation.
7. Tách giới hạn hỗ trợ GPU/pipeline của thiết bị khỏi quyết định chất lượng theo hiệu năng.
8. Kiểm thử và đo trên thiết bị đích, không coi việc giảm số particle trong Inspector là bằng chứng tối ưu đã thành công.

## 1. VFX LOD khác LOD của mesh như thế nào?

Đối với mô hình 3D, `LODGroup` thường chuyển giữa các mesh có số tam giác khác nhau dựa trên **kích thước tương đối trên màn hình**. VFX có thể bao gồm nhiều hệ đồng thời:

- Particle System mô phỏng hạt trên CPU hoặc các chức năng do engine quản lý, tùy module và pipeline.
- Visual Effect Graph (VFX Graph) dùng hệ xử lý hướng GPU với các yêu cầu hỗ trợ compute/render pipeline tương ứng.
- Mesh particles, shader trong suốt, vệt chuyển động, trails, distortion/refraction, decals, đèn phụ và âm thanh.
- Collider, raycast hoặc gameplay event gắn với một hiệu ứng.

Vì vậy, VFX LOD có thể thay đổi **số lượng hạt, thuật toán mô phỏng, shader, kích thước texture, ánh sáng, thời gian sống, số lớp và cách cập nhật**, không chỉ đổi mesh.

| Cấp độ | Mục tiêu hình ảnh | Phần có thể giữ | Phần thường giảm |
| --- | --- | --- | --- |
| **High** | Cận cảnh, hiệu ứng nổi bật | Nhiều lớp, tia lửa, khói, glow, distortion có kiểm soát | Giới hạn theo ngân sách |
| **Medium** | Khoảng cách vừa | Silhouette chính, màu và nhịp hiệu ứng | Ít hạt, ít lớp, bỏ ánh sáng phụ |
| **Low** | Xa hoặc thiết bị yếu | Dấu hiệu trực quan cần để hiểu sự kiện | Hạt phụ, collision, trails, distortion |
| **Off** | Không đáng vẽ / ngoài phạm vi | Gameplay, tín hiệu âm thanh/UI nếu quan trọng | Không phát hình ảnh hoặc chỉ một dấu hiệu thay thế rất rẻ |

**LOD thấp không có nghĩa sự kiện gameplay bị hủy.** Nếu vụ nổ gây 40 damage trong bán kính 3 m, hệ damage chạy **độc lập** với việc VFX chọn High, Low hay Off. Nếu cảnh cần thông báo nổ nguy hiểm mà người chơi có thể nhìn thấy, không được tắt toàn bộ tín hiệu hình ảnh chỉ vì khoảng cách.

### Hai kiểu hiệu ứng cần chính sách khác nhau

- **One-shot:** nổ, hit impact, tia lửa trúng đạn. Nên chọn một profile ngay lúc sinh và giữ ổn định đến khi kết thúc, tránh đổi chất lượng giữa một vụ nổ.
- **Persistent:** lửa trại, sương, thác nước, bụi trong vùng, đèn nhấp nháy. Có thể chuyển profile theo khoảng cách với **fade hoặc hysteresis** để tránh dao động qua lại.

## 2. Đọc đúng nút thắt: CPU, GPU, overdraw hay bộ nhớ?

Một hiệu ứng “có nhiều particle” không nhất thiết là thủ phạm lớn nhất. Một ít sprite trong suốt có kích thước khổng lồ có thể tốn GPU hơn hàng trăm tia lửa nhỏ.

| Chi phí | Thường phát sinh từ | Cách kiểm chứng |
| --- | --- | --- |
| **CPU simulation** | Cập nhật hạt, module phức tạp, emission, collision, sub-emitter, script điều phối | Profiler CPU, Timeline, Scripts/Particles theo phiên bản |
| **GPU vertex/compute** | Mesh particles, VFX Graph simulation, nhiều thuộc tính hạt, vertex animation | GPU profiler, VFX diagnostics và công cụ GPU của thiết bị |
| **Fill rate/overdraw** | Sprite alpha lớn, nhiều lớp khói lồng nhau, additive blending, full-screen distortion | Overdraw visualization, Frame Debugger, GPU frame time |
| **Shader cost** | Noise nhiều lần lấy mẫu, soft particles, distortion, refraction, lighting phức tạp | Thử shader đơn giản và so GPU timing |
| **Draw calls/đổi state** | Nhiều material, texture, render queue, renderer khác nhau | Frame Debugger, batching/render counters |
| **Lighting** | Particle lights, shadows, volumetric effects, nhiều đèn động | So pass lighting/shadow và tắt riêng |
| **Memory/bandwidth** | Texture flipbook lớn, render targets cho distortion, mesh buffer, VFX buffers | Memory Profiler, capture GPU, thống kê texture/RT |
| **Loading/GC** | Instantiate/Destroy mỗi vụ nổ, tải asset bất ngờ, allocation callback | Profiler CPU/GC, asset lifecycle, đo thời điểm spawn |

**Đừng suy luận “GPU chậm” chỉ vì game tụt FPS khi có khói.** Cần phân biệt CPU-bound và GPU-bound bằng profiler trên **player build**. Giảm emission có thể giải quyết CPU simulation nhưng không xử lý được một pass distortion gần fullscreen.

### Ví dụ tính tải pixel, chỉ là ước lượng

Giả sử có **100 particle quad**, mỗi particle chiếm khoảng **120 × 120 pixel** trên màn hình và được rasterize toàn bộ:

\[
100 \times 120 \times 120
=1\,440\,000\ \text{pixel-fragments}
\]

Trên màn hình 1920 × 1080:

\[
1\,440\,000/(1920\times1080)
\approx 0.69
\]

Tức xấp xỉ **0,69 lần diện tích màn hình** tính theo số fragment tiềm năng, **không** phải “69% số pixel màn hình bị phủ duy nhất”. Nếu **500** quads tương tự chồng lên nhau, số fragment lý thuyết khoảng **7,2 triệu** (3,47 lần diện tích màn hình). Pixel shader, blending và depth/occlusion quyết định chi phí thực, nên phép tính chỉ giúp **phát hiện nguy cơ overdraw**.

Giảm một nửa **kích thước mỗi chiều** của sprite làm diện tích phủ giảm xấp xỉ **bốn lần** trong giả định đơn giản. Đôi khi chỉnh size/lifetime của khói hiệu quả hơn giảm vài chục particle nhỏ.

## 3. Định nghĩa mục tiêu hình ảnh trước khi đặt ngưỡng LOD

Một VFX là **ngôn ngữ thông tin** của game, không chỉ là trang trí:

- **Telegraph tấn công:** báo trước đòn đánh và vùng nguy hiểm; phải rõ ở cự ly người chơi cần phản ứng.
- **Impact feedback:** xác nhận đòn đánh trúng, shield vỡ hoặc vật nhận damage.
- **Environmental ambience:** tăng bối cảnh (sương, bụi, lá rơi), thường có thể giảm nhiều khi xa.
- **Cinematic showcase:** khoảnh khắc quan trọng, có thể được ưu tiên ngân sách trong một khoảng thời gian có chủ đích.

Trước khi tối ưu, ghi **những gì không thể đánh mất**:

| Loại hiệu ứng | Tín hiệu phải giữ | Thành phần có thể cắt trước |
| --- | --- | --- |
| Vòng cảnh báo boss | Hình dạng/vị trí vùng nguy hiểm, thời điểm phát | Hạt lấp lánh và distortion |
| Nổ mìn | Flash/shape cho thấy nơi nổ và thời điểm | Khói dày, sparks phụ, đèn bổ sung |
| Lửa trại | Vị trí nguồn lửa và hướng chuyển động | Hạt tro, glow thứ hai, light phụ ở xa |
| Mưa/khói nền | Cảm giác môi trường ở vùng nhìn gần | Hạt xa camera, collision từng giọt, layer phụ |
| Hiệu ứng nhặt vật phẩm | Xác nhận vật phẩm đã nhận | Hạt trang trí; có thể thay bằng UI/audio rõ ràng |

**Không để shader VFX làm chuẩn va chạm.** Vòng cảnh báo có thể được vẽ bằng decal/mesh/particles, nhưng vùng damage thật phải lấy từ gameplay physics/logic. Hạ chất lượng VFX không được thay đổi bán kính hoặc timing damage.

## 4. Thiết kế bốn profile chất lượng cho cùng một hiệu ứng

Ví dụ prefab `ExplosionImpact` trong một arena 3D. Ba biến thể hình ảnh (High, Medium, Low) dùng cùng màu/nhịp nổ để người chơi nhận ra chúng là **cùng một loại sự kiện**.

| Thông số minh họa | High | Medium | Low | Off |
| --- | ---: | ---: | ---: | --- |
| Sparks tối đa mục tiêu | 240 | 90 | 24 | 0 |
| Smoke particles tối đa mục tiêu | 100 | 30 | 8 | 0 |
| Distortion/refraction pass | Có, giới hạn | Không | Không | Không |
| Particle lights | 1 đèn ngắn | 0 | 0 | 0 |
| Trails/collision hạt | Có nếu thật sự cần | Giảm/tắt | Tắt | Tắt |
| Texture/flipbook | Độ chi tiết đầy đủ | Giảm frame hoặc mẫu | Atlas nhỏ/simple shader | Không |
| Thời gian tồn tại hình ảnh | 2,0 s | 1,6 s | 0,8 s | 0 s |
| Gameplay damage/collider | **Không đổi** | **Không đổi** | **Không đổi** | **Không đổi** |

Đây là **ngân sách khởi điểm để thử nghiệm**, không phải số lượng khuyến nghị phổ quát. Particle count không thể được coi là tổng chi phí nếu High dùng shader rất rẻ còn Low dùng fullscreen distortion.

### Nguyên tắc giảm chất lượng theo mức ảnh hưởng

1. **Giữ silhouette, màu chủ đạo và thời điểm phát** của tín hiệu quan trọng.
2. Giảm bớt **lớp trang trí**, hạt phụ và sub-emitters.
3. Bỏ **per-particle lights**, collisions/trails không cần gameplay.
4. Giảm **kích thước on-screen, số hạt còn sống và thời gian khói** để giảm overdraw.
5. Thay shader đắt bằng shader đơn giản **không distortion/refraction** ở cự ly vừa/xa.
6. Điều chỉnh **flipbook texture, mesh complexity, simulation capacity** theo platform nếu đo cho thấy cần.
7. Chỉ dùng Off nếu người chơi không cần nhìn thấy tín hiệu, hoặc có **fallback rõ ràng** như marker/UI/audio.

**Đừng đồng thời thay số hạt, thời gian sống, shader, ánh sáng và texture trong một phép thử A/B.** Thay một nhóm tham số mỗi lượt để biết thay đổi nào thực sự đem lại lợi ích.

## 5. Chọn LOD theo khoảng cách, kích thước màn hình và mức ưu tiên

### Khoảng cách world-space: đơn giản nhưng không đầy đủ

Với một camera gameplay và hiệu ứng kích thước tương đối ổn định, có thể thử:

| Khoảng cách camera–VFX | Profile thử nghiệm |
| --- | --- |
| 0–12 m | High |
| Trên 12–28 m | Medium |
| Trên 28–48 m | Low |
| Trên 48 m | Off, nếu phù hợp ngữ cảnh |

Khoảng cách chỉ là **heuristic**. Camera có FOV hẹp hoặc zoom lớn khiến hiệu ứng xa vẫn chiếm nhiều pixel; ngược lại hiệu ứng cách camera 10 m nhưng nằm sau tường có thể không đáng render đầy đủ.

### Kích thước trên màn hình (screen-space coverage)

Với camera perspective, bán kính thế giới `r` của một hiệu ứng ở độ sâu camera `z > 0` có bán kính pixel xấp xỉ:

\[
r_{\mathrm{pixel}}
\approx
\frac{H}{2\tan(FOV_y/2)}\cdot\frac{r}{z}
\]

Trong đó `H` là chiều cao màn hình tính bằng pixel và `FOV_y` là vertical FOV. Đây là **ước lượng** cho vật gần tâm nhìn, không thay phép đo bounds/screen projection thực; với orthographic camera hoặc VFX trải dài, dùng cách tính phù hợp khác.

Từ `r_pixel`, hệ thống có thể xếp High/Medium/Low theo mức hiệu ứng **thực sự chiếm trên màn hình**, giống ý tưởng của `LODGroup`. Nhưng cần cẩn trọng:

- VFX khói có **bounds** rộng hơn khu vực sáng nhìn thấy.
- Một particle ở sát camera có thể phủ cả màn hình dù origin rất xa.
- Pixel coverage không cho biết mức **nguy hiểm/gameplay priority** của sự kiện.
- Nhiều camera, camera stack, split-screen hoặc minimap làm bài toán “camera nào?” phức tạp hơn.

### Ưu tiên gameplay và ngân sách toàn cảnh

Một chiến lược trưởng thành kết hợp:

\[
\text{TIER}
=f(\text{screen size},\ \text{distance},\
\text{importance},\ \text{platform budget})
\]

Ví dụ vòng cảnh báo boss đang nhắm player có `importance = Critical` nên cần profile **ít nhất Low có khả năng nhận diện**, dù hiệu ứng trang trí cùng cự ly đã chuyển Off. Không dùng một ngưỡng khoảng cách cho mọi VFX mà bỏ qua vai trò.

## 6. Chống nhấp nháy khi chuyển LOD: hysteresis, cooldown và fade

Khi camera đứng gần **12 m**, một chuyển động rất nhỏ có thể khiến VFX chuyển liên tục giữa High và Medium:

```text
11.95 m → High
12.05 m → Medium
11.98 m → High
12.03 m → Medium
```

Hiện tượng **LOD thrashing** có thể làm particle system liên tục stop/play, gây popping và chi phí script. Giải pháp là **hysteresis** (ngưỡng vào/ra khác nhau).

Ví dụ tại ranh giới 12 m với vùng đệm 2 m:

- Đang **High**: chỉ hạ xuống Medium nếu khoảng cách **> 14 m**.
- Đang **Medium**: chỉ nâng lên High nếu khoảng cách **< 10 m**.
- Ở giữa 10–14 m: **giữ profile hiện tại**.

Thêm **sampling interval**, ví dụ xét LOD mỗi 0,25 s cho VFX môi trường, thay vì thực hiện tính toán với mọi particle mỗi frame.

### Chuyển mượt mà không làm mất particle đang sống

Đối với hiệu ứng kéo dài:

- Giảm dần **Emission Rate** để hạt cũ tự hết lifetime.
- Có thể blend hệ số màu, size, alpha hoặc tham số shader theo thời gian.
- Khi chuyển xa, tắt ánh sáng phụ ngay nếu không cần, nhưng kiểm tra sự thay đổi brightness có gây giật không.
- `StopEmitting` khiến hệ ngừng phát hạt mới nhưng những hạt đang sống thường tiếp tục hoàn tất; `StopEmittingAndClear` xóa ngay, dễ tạo popping.

Đối với **vụ nổ one-shot**, ưu tiên **chọn profile tại thời điểm Spawn** và giữ nguyên suốt 0,8–2 s. Việc camera đi thêm 2 m trong một vụ nổ không nên tự làm lớp khói biến mất giữa chừng.

## 7. Particle System: những nút tối ưu có tác dụng cụ thể

Unity **Particle System** cung cấp nhiều module. Khi tạo profile:

| Module/thành phần | Chi phí tiềm năng | Hành động giảm chất lượng |
| --- | --- | --- |
| **Emission** | Số particle spawn và update | Hạ Rate over Time, Burst Count |
| **Main / Start Lifetime** | Số particle sống đồng thời | Giảm lifetime khi không phá nhịp |
| **Max Particles** | Trần hạt, tránh tăng vô hạn | Đặt trần phù hợp từng tier |
| **Shape** | Phân bố spawn, số hạt thực | Giữ silhouette chính, giảm số phát |
| **Collision / Triggers** | Truy vấn/cập nhật và callbacks | Tắt với bụi trang trí ở tier thấp |
| **Sub Emitters** | Sinh thêm hệ particle theo hạt/sự kiện | Giảm hoặc bỏ ở Medium/Low |
| **Trails** | Hình học vệt, overdraw | Chỉ giữ khi vệt là thông tin chính |
| **Lights** | Chi phí đèn phụ/shadow | Bỏ particle lights ở xa |
| **Noise / Velocity** | Simulation thêm | Giảm cấp độ/đổi chuyển động đơn giản |
| **Texture Sheet Animation** | UV animation/atlas size, shader samples | Dùng flipbook nhỏ hơn nếu đo cần |
| **Renderer / Material** | Overdraw, shader, draw calls | Giảm size, layers, shader complexity |
| **Simulation Space** | Tọa độ local/world, vòng đời khi object di chuyển | Chọn theo hiệu ứng, không đổi ngẫu nhiên để “tối ưu” |

**Lưu ý:** tắt một module không bảo đảm hiệu năng cải thiện đáng kể nếu nút thắt nằm ở pixel shader hoặc GPU overdraw. Hãy tách thử **đổi shader** và **đổi particle count** để thấy thủ phạm.

### Culling và giới hạn cập nhật

Particle System có các thiết lập **Culling Mode** tùy phiên bản, nhưng hành vi cụ thể phụ thuộc looping, emission, renderer visibility và các hệ thống liên quan. Culling có thể giảm chi phí khi hạt không được nhìn thấy, song:

- Không dùng VFX culling để quyết định một vụ nổ có gây damage hay không.
- Những VFX mà gameplay hoặc âm thanh chờ `OnParticleSystemStopped` cần được kiểm tra khi culling/pooling.
- Particle còn sống trong **World Simulation Space** có thể nằm trên màn hình dù origin đã ra ngoài; culling chỉ theo vị trí root không luôn đúng.
- Một hệ vẫn active, mô phỏng hạt nhưng tắt Renderer có thể **tiết kiệm chi phí vẽ** mà không loại được simulation CPU.

Culling là một **thành phần** của giải pháp, không phải chính sách LOD hoàn chỉnh.

## 8. Visual Effect Graph: GPU simulation và fallback theo nền tảng

**Visual Effect Graph (VFX Graph)** phù hợp với nhiều hiệu ứng có số lượng hạt lớn trên GPU, sử dụng graph context cho spawn, initialize, update và output. Công cụ và chức năng phụ thuộc **Unity version, URP/HDRP, package và hỗ trợ compute shader/graphics API**; không giả định một VFX Graph xây trên HDRP chạy nguyên trạng trên Built-in hoặc mọi điện thoại.

### Những chi phí phải xem xét

- **Capacity** và GPU buffer chứa dữ liệu hạt.
- Các block **Initialize/Update** dùng noise, curl, collision hoặc tính toán phức tạp.
- Output shader, mesh/quad và fragment overdraw.
- GPU simulation scheduling, synchronization và phụ thuộc camera/scene.
- Texture/flipbook, sampler và tài nguyên shader.
- Bounds, culling và hệ thống phát event/trigger effect.

Giảm capacity có thể giảm áp lực bộ nhớ, nhưng nếu vẫn vẽ sprite fullscreen với shader đắt, overdraw vẫn là vấn đề. Hạ spawn rate mà giữ capacity lớn cũng không nhất thiết giải phóng toàn bộ buffer capacity được cấp phát.

### Thiết kế fallback có ý thức

| Điều kiện thiết bị/pipeline | Phương án |
| --- | --- |
| VFX Graph được hỗ trợ, GPU đủ ngân sách | Dùng graph High/Medium được kiểm chứng |
| VFX Graph được hỗ trợ nhưng thiết bị yếu | Dùng graph nhẹ hơn hoặc quality profile thấp |
| Graph hoặc tính năng render/compute không khả dụng | Dùng **Particle System fallback** hoặc mesh/sprite đơn giản |
| Hiệu ứng không cần nhìn thấy | Off phần trang trí, giữ gameplay và tín hiệu bắt buộc |

**`SystemInfo.supportsComputeShaders` chỉ là một điều kiện**, không chứng minh VFX Graph, shader variant và render pipeline thực tế đều hoạt động. Cần danh sách thiết bị/graphics API được sản phẩm hỗ trợ, build player và thử nghiệm feature cụ thể.

Khi dùng graph nhiều output/layer, cân nhắc **tách graph quan trọng và graph trang trí**. Khi hạ chất lượng, bỏ phần trang trí mà vẫn giữ dấu hiệu cơ bản. Không dùng runtime property “nâng/hạ 100 tham số” nếu graph có thể được thiết kế thành vài biến thể asset dễ kiểm thử hơn.

## 9. Ví dụ C#: LOD cho hiệu ứng môi trường kéo dài

Đối với một đống lửa trại kéo dài, ta cần:

- Một **ParticleSystem core** luôn biểu diễn ngọn lửa.
- Một **ParticleSystem highDetail** độc lập cho tia lửa/khói phụ.
- Một **Light phụ** chỉ hoạt động ở High.
- Các ngưỡng khoảng cách **12/28/48 m**, vùng hysteresis 2 m.
- Xét camera mỗi **0,25 s** thay vì mỗi frame.
- Các hệ số emission `1,0 / 0,45 / 0,15 / 0` tương ứng High/Medium/Low/Off.

Tạo `AmbientVfxLOD.cs`:

```csharp
using UnityEngine;

public sealed class AmbientVfxLOD : MonoBehaviour
{
    private enum Tier { High = 0, Medium = 1, Low = 2, Off = 3 }

    [Header("References")]
    [SerializeField] private Camera viewCamera;
    [SerializeField] private ParticleSystem core;
    [SerializeField] private ParticleSystem highDetail;
    [SerializeField] private Light accentLight;

    [Header("Distance thresholds (world units)")]
    [SerializeField, Min(0.1f)] private float highEnd = 12f;
    [SerializeField, Min(0.1f)] private float mediumEnd = 28f;
    [SerializeField, Min(0.1f)] private float lowEnd = 48f;
    [SerializeField, Min(0f)] private float hysteresis = 2f;
    [SerializeField, Min(0.05f)] private float pollInterval = 0.25f;

    private float baseEmissionMultiplier;
    private float nextPollAt;
    private Tier currentTier = Tier.Off;
    private bool tierApplied;

    private void Awake()
    {
        if (core == null)
        {
            Debug.LogError(
                "AmbientVfxLOD requires a core ParticleSystem.", this);
            enabled = false;
            return;
        }

        baseEmissionMultiplier =
            core.emission.rateOverTimeMultiplier;
    }

    private void OnEnable()
    {
        currentTier = Tier.Off;
        tierApplied = false;
        nextPollAt = 0f;
    }

    private void Update()
    {
        if (core == null || Time.time < nextPollAt)
            return;

        nextPollAt = Time.time + pollInterval;

        if (viewCamera == null)
            viewCamera = Camera.main;

        if (viewCamera == null)
        {
            ApplyTier(Tier.Off);
            return;
        }

        float distance = Vector3.Distance(
            viewCamera.transform.position,
            transform.position);

        Tier wanted = tierApplied
            ? ApplyHysteresis(distance)
            : TierForDistance(distance);

        ApplyTier(wanted);
    }

    private Tier TierForDistance(float distance)
    {
        if (distance <= highEnd) return Tier.High;
        if (distance <= mediumEnd) return Tier.Medium;
        if (distance <= lowEnd) return Tier.Low;
        return Tier.Off;
    }

    // Một chuyển động lớn có thể vượt nhiều ngưỡng trong 1 lần.
    private Tier ApplyHysteresis(float distance)
    {
        int next = (int)currentTier;
        float margin = Mathf.Max(0f, hysteresis);

        while (next < 3 && distance > Boundary(next) + margin)
            next++;

        while (next > 0 && distance < Boundary(next - 1) - margin)
            next--;

        return (Tier)next;
    }

    private float Boundary(int tierIndex)
    {
        switch (tierIndex)
        {
            case 0: return highEnd;
            case 1: return mediumEnd;
            default: return lowEnd;
        }
    }

    private void ApplyTier(Tier tier)
    {
        if (tierApplied && tier == currentTier)
            return;

        tierApplied = true;
        currentTier = tier;

        float factor =
            tier == Tier.High ? 1f :
            tier == Tier.Medium ? 0.45f :
            tier == Tier.Low ? 0.15f : 0f;

        var emission = core.emission;
        emission.rateOverTimeMultiplier =
            baseEmissionMultiplier * factor;

        if (tier == Tier.Off)
            core.Stop(true,
                ParticleSystemStopBehavior.StopEmitting);
        else if (!core.isPlaying)
            core.Play(true);

        if (highDetail != null)
        {
            if (tier == Tier.High)
            {
                if (!highDetail.isPlaying)
                    highDetail.Play(true);
            }
            else
            {
                highDetail.Stop(true,
                    ParticleSystemStopBehavior.StopEmitting);
            }
        }

        if (accentLight != null)
            accentLight.enabled = tier == Tier.High;
    }

    private void OnDisable()
    {
        if (core != null)
        {
            core.Stop(true,
                ParticleSystemStopBehavior.StopEmittingAndClear);

            var emission = core.emission;
            emission.rateOverTimeMultiplier =
                baseEmissionMultiplier;
        }

        if (highDetail != null)
        {
            highDetail.Stop(true,
                ParticleSystemStopBehavior.StopEmittingAndClear);
        }

        if (accentLight != null)
            accentLight.enabled = false;
    }

    private void OnValidate()
    {
        // Tránh các ngưỡng sai thứ tự trong Inspector.
        highEnd = Mathf.Max(0.1f, highEnd);
        mediumEnd = Mathf.Max(highEnd + 0.1f, mediumEnd);
        lowEnd = Mathf.Max(mediumEnd + 0.1f, lowEnd);

        // Hysteresis không lớn đến mức không thể nâng LOD.
        hysteresis = Mathf.Clamp(
            hysteresis, 0f,
            Mathf.Min(highEnd * 0.5f,
                (mediumEnd - highEnd) * 0.45f,
                (lowEnd - mediumEnd) * 0.45f));
    }
}
```

### Cách thiết lập prefab

```text
CampfireVfx.prefab
├── Flame_Core           [ParticleSystem, looping]
├── Sparks_HighDetail    [ParticleSystem, looping; không là con Core]
└── AccentLight          [Light, Shadows Off nếu chỉ dùng glow]
```

Gắn script lên root và kéo ba reference vào Inspector. Đặt **Play On Awake = Off** cho hai ParticleSystem để script chủ động phát khi LOD được đánh giá; bảo đảm chúng là **hai hệ riêng**, không lồng `highDetail` dưới `core` vì `Stop(true)` có thể tác động child systems. Gán `viewCamera` là camera gameplay thực, đặc biệt khi dự án có camera stack hoặc Cinemachine; đừng mặc định `Camera.main` luôn là camera dùng để đánh giá LOD.

### Đọc đúng hành vi mẫu

- Ban đầu script chọn tier theo khoảng cách. Khi camera đứng tại **13 m** và VFX đang High, nó vẫn giữ High cho tới khi vượt **14 m**.
- Khi đã Medium, camera phải tiến về **dưới 10 m** để nâng lại High.
- `core` giảm tốc độ phát hạt theo hệ số; **các hạt cũ vẫn sống tới hết lifetime** khi chuyển Off, trừ lúc component bị disable và script clear.
- `accentLight` chỉ bật ở High; nên test chuyển bật/tắt gây thay đổi ánh sáng có quá đột ngột không.
- `highDetail` ngừng phát ở Medium/Low; không bị Instantiate/Destroy liên tục.
- Script dùng **Time.time** nên khi `Time.timeScale = 0`, lịch xét LOD tạm ngừng. Nếu ứng dụng vẫn di chuyển camera trong menu pause, cần chính sách dùng unscaled time riêng.

**Giới hạn:** đây là mô hình khoảng cách cho **một** VFX duy trì liên tục, không phải hệ ngân sách toàn scene. Nó chưa đo occlusion, camera FOV, cường độ pixel thật hoặc tự điều chỉnh theo GPU frame time. Nếu hệ đã cấp phát texture/buffer lớn, giảm emission không nhất thiết thu hồi hết VRAM. Với một quần thể hiệu ứng lớn, hãy kết hợp manager theo mục 11.

## 10. One-shot VFX: chọn chất lượng trước khi Play

Vụ nổ ngắn không nên chuyển High → Low giữa animation. Một **spawn policy** có thể quyết định profile trước khi kích hoạt:

```text
Gameplay phát sự kiện Explosion(position, radius, damage)
    ↓
Combat tính hit/damage độc lập
    ↓
VFX manager kiểm tra camera, visibility, importance, platform
    ↓
Chọn profile High / Medium / Low / Off
    ↓
Lấy prefab biến thể từ pool → Initialize → Play
    ↓
Khi hoàn tất hạt sống → Despawn / trả pool
```

Ví dụ helper tính tier theo khoảng cách và **trần chất lượng của nền tảng** (tier số lớn hơn nghĩa là thấp hơn):

```csharp
using UnityEngine;

public static class ImpactVfxTierPolicy
{
    public enum Tier { High = 0, Medium = 1, Low = 2, Off = 3 }

    public static Tier Choose(
        Vector3 origin,
        Camera camera,
        Tier platformMinimumTier,
        bool isGameplayCritical)
    {
        if (camera == null)
            return isGameplayCritical ? Tier.Low : Tier.Off;

        float distance = Vector3.Distance(
            camera.transform.position, origin);

        Tier byDistance =
            distance <= 12f ? Tier.High :
            distance <= 28f ? Tier.Medium :
            distance <= 48f ? Tier.Low : Tier.Off;

        // Cần ít nhất tín hiệu Low khi sự kiện bắt buộc phải thấy.
        if (isGameplayCritical && byDistance == Tier.Off)
            byDistance = Tier.Low;

        // Min tier về chất lượng do platform quyết định:
        // Mobile có thể yêu cầu Medium, Low hoặc Off.
        int selected = Mathf.Max(
            (int)byDistance,
            (int)platformMinimumTier);

        // Nếu gameplay-critical, platform phải có phương án
        // tối thiểu an toàn, ví dụ sprite/telegraph cực nhẹ.
        if (isGameplayCritical && selected == (int)Tier.Off)
            return Tier.Low;

        return (Tier)selected;
    }
}
```

**Cảnh báo hợp đồng:** đoạn helper chỉ trả **quyết định về biểu diễn**. Nếu platform cấm High/Medium/Low vì shader/compute không tương thích, `Tier.Low` vẫn phải trỏ tới **fallback đã được kiểm chứng** trên phần cứng đó. Không dùng nó để ép chạy một shader không hỗ trợ. Với tín hiệu gameplay quan trọng, nên có biểu tượng/mesh/UI fallback rẻ mà luôn hoạt động, thay vì nâng lên một prefab nặng vượt budget.

Đối với pool, mỗi biến thể được tái sử dụng theo vòng đời có kiểm soát. Không mặc định `OnParticleSystemStopped` chạy trong mọi đường culling, stop, scene unload hoặc object disable; có thể thêm **timeout an toàn** và callback despawn riêng theo quy tắc game. Tránh tự hủy object khi pool đang sở hữu nó.

## 11. Ngân sách toàn cảnh: không thể để mọi VFX tự chọn High

Nếu arena có 40 vụ nổ cùng lúc, mỗi vụ tự quyết định High theo khoảng cách thì tổng chi phí có thể vượt ngân sách dù từng hiệu ứng đơn lẻ chạy mượt.

### Tư duy ngân sách

Xác định một đơn vị chi phí tương đối cho sản phẩm, ví dụ:

| Loại VFX | High | Medium | Low | Off |
| --- | ---: | ---: | ---: | ---: |
| ExplosionImpact | 8 | 4 | 1 | 0 |
| CampfireAmbient | 5 | 2 | 0,5 | 0 |
| DustPuff | 2 | 1 | 0,25 | 0 |

Các điểm là **trọng số tương đối để ưu tiên**, không phải thời gian GPU đo được. Nếu tổng budget của scene là **40 điểm** và có 6 vụ nổ High:

\[
6\times8=48>40
\]

Hệ phải chuyển một vài hiệu ứng xuống Medium/Low hoặc cắt những phần trang trí ít quan trọng. Chẳng hạn **4 vụ High + 2 vụ Medium = 4×8 + 2×4 = 40 điểm**; vẫn cần kiểm tra GPU frame time vì điểm số không phải đơn vị phần cứng thực.

### Quy tắc xếp ưu tiên

1. **Critical gameplay cues:** vùng nguy hiểm, hit feedback bắt buộc; giữ tín hiệu **tối thiểu**.
2. **Near player / large screen coverage:** vụ nổ gần, boss ở vùng camera đang nhìn.
3. **Scene storytelling:** VFX kịch bản/Timeline quan trọng tại thời điểm cụ thể.
4. **Decorative ambience:** bụi xa, mưa nền, hạt trang trí.
5. **Off-screen / occluded:** có thể giảm mạnh nếu gameplay không cần xem.

Nếu dùng **frame-time feedback** để tự giảm tier, nên làm mượt số đo trong nhiều frame, dùng hysteresis và khoảng chờ trước mỗi lần thay quality. Không tự động nâng/hạ liên tục theo một frame spike do tải asset hoặc GC mà tạo hiện tượng hình ảnh nhấp nháy.

### Chất lượng theo nền tảng là “trần”, không phải toàn bộ quyết định

Ví dụ:
- Desktop GPU phù hợp: có thể dùng High.
- Mobile tầm trung: trần Medium cho nhiều effect trang trí.
- Mobile yếu hoặc compute/path không hỗ trợ: dùng Low Particle System hoặc mesh sprite fallback.

Cấu hình này phải đến từ **kiểm thử thực tế và profile sản phẩm**, không chỉ dựa vào `Application.platform`, tên thiết bị hay `SystemInfo.supportsComputeShaders`. Một thiết bị có compute shader vẫn có thể chạy VFX Graph nặng quá chậm; ngược lại một nền tảng không có graph phù hợp vẫn có thể hiển thị Particle System rất tốt.

## 12. LOD, pooling, culling và vòng đời asset phải phối hợp

### Spawn/Despawn khác Enable/Disable

Khi nhiều hiệu ứng được tạo và hủy bằng `Instantiate/Destroy`, VFX có thể tạo spike do:

- Khởi tạo GameObject, Particle Systems, Renderer và script.
- Đăng ký/hủy callback.
- Tạo buffers, tải Texture/Material/mesh lần đầu.
- Allocation/GC khi lặp nhiều lần.

**Pooling** giúp tái sử dụng instance, nhưng phải reset trạng thái khi lấy lại:

| Khi spawn từ pool | Khi trả về pool |
| --- | --- |
| Gán vị trí, rotation và tier | Dừng emission và xử lý hạt còn sống |
| Reset simulation time/seed khi thiết kế cần | Clear hạt hoặc chờ hoàn tất theo policy |
| Gán properties/material effect | Reset các overrides đã đổi |
| Play đúng child systems | Disable lights, audio, trails phụ |
| Đăng ký owner/event cần thiết | Hủy subscription và callback |
| Đặt timeout hoặc chờ hoàn tất | Đánh dấu không còn tham gia budget |

Đối với particle nổ có **Simulation Space = World**, tắt root ngay sau khi hiệu ứng “vừa nổ” có thể làm hạt biến mất; có thể cần chờ đến khi không còn hạt sống. Ngược lại việc giữ emitter mãi chỉ vì chưa phát callback có thể gây rò reference/pool occupancy.

### Culling ở camera không đồng nghĩa giải phóng mọi chi phí

Một effect nằm ngoài frustum có thể tạm không được render, nhưng **simulation/buffer/lifecycle** vẫn có thể chiếm tài nguyên tùy hệ. Cần đo:

- Khi **disable Renderer**.
- Khi **stop emission**.
- Khi **disable component/GameObject**.
- Khi **despawn về pool**.
- Khi **release Addressables handle** cuối cùng hoặc unload scene.

**Tắt GameObject chỉ xử lý một phần vòng đời.** Shared textures/materials/graph assets có thể vẫn còn resident do những instance khác hoặc cache. Không khẳng định memory đã được giải phóng chỉ vì Hierarchy không còn particle đang chạy.

### Bounding box của VFX và lỗi biến mất bất thường

VFX Graph và một số hệ particle dùng bounds để quyết định culling. Nếu particle GPU bay rất xa nhưng bounds quá nhỏ, hiệu ứng có thể bị cắt khi origin ra khỏi camera dù hạt vẫn ở vùng nhìn thấy. Ngược lại bounds quá lớn có thể khiến renderer ít được cull.

Dự án cần kiểm tra **computed/manual bounds**, simulation space, camera movement và VFX Graph culling policy theo đúng phiên bản. Với persistent emitter đặt ngoài màn hình nhưng các hạt bay vào tầm nhìn, culling dựa **chỉ trên origin** có thể sai.

## 13. Đo chất lượng và hiệu năng bằng cùng một kịch bản

Tạo scene `VfxLodLab` với:

```text
VfxLodLab
├── PlayerCamera              [Cố định được FOV và vị trí]
├── Ground                    [Mesh + Collider]
├── ImpactSpawnPoints         [Gần / vừa / xa]
├── CampfireVfx               [AmbientVfxLOD]
├── ExplosionImpact_High
├── ExplosionImpact_Medium
├── ExplosionImpact_Low
├── VfxSpawner                [Tạo nổ theo nhịp có thể kiểm soát]
└── UIStats                   [FPS / GPU frame time / active VFX count]
```

### Bảng điều kiện đo

| Lượt đo | Camera / cảnh | Cấu hình |
| --- | --- | --- |
| **Baseline** | Cùng camera, 1 vụ nổ | High |
| **A/B 1** | Cùng camera, 1 vụ nổ | Medium rồi Low |
| **A/B 2** | Cùng camera, 10 vụ nổ đồng thời | High, sau đó budgeted |
| **A/B 3** | Camera đi quanh ranh giới 12 m | Có/không hysteresis |
| **A/B 4** | 20 campfire ở xa | Không LOD, sau đó LOD |
| **Platform** | Cùng spawn script và camera | Desktop/mobile mục tiêu |

Ghi tối thiểu **CPU main thread time**, **GPU frame time**, số VFX active, particle count, draw calls, overdraw visualization, texture/RT memory và spike khi spawn/despawn. Khi không có GPU profiler hỗ trợ trực tiếp trên device, dùng công cụ GPU capture thích hợp nền tảng và báo rõ giới hạn đo.

### Quy trình chẩn đoán một hiệu ứng đắt

1. Tắt **renderer nhưng giữ simulation**: nếu GPU giảm nhiều, bottleneck chủ yếu ở vẽ/shader/overdraw.
2. Tắt **simulation/emission**: nếu CPU giảm nhiều, xem module collision/subemitters/script.
3. Tắt riêng **distortion**: nếu GPU giảm mạnh, cần giảm/loại pass này trước khi đụng số sparks nhỏ.
4. Tắt **particle lights**: kiểm tra ánh sáng và shadow passes.
5. Giảm kích thước **sprite smoke**: kiểm tra fill rate và cảm giác thị giác.
6. Thử pooling để so **spawn spikes và GC**, không chỉ FPS trung bình.
7. Sau mỗi đổi, so **ảnh/video cùng góc và timing** để xác nhận gameplay cues không mất.

**Editor Scene view và Gizmos cũng có chi phí.** Nếu đã thử nghiệm trong Editor, cần đo lại bằng player build vì Frame Debugger/profiler/editor overhead có thể làm kết quả khác thiết bị đích.

## 14. Lỗi phổ biến và cách kiểm tra

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| FPS giảm khi có khói lớn dù số hạt ít | Overdraw, alpha blending hoặc shader đắt | Giảm size/layers, kiểm tra GPU overdraw |
| Giảm maxParticles nhưng không tăng FPS | Bottleneck ở distortion/light/script chứ không ở số hạt | Profile từng module/pass |
| Camera ở 12 m khiến VFX chớp liên tục | LOD chuyển ngưỡng không có hysteresis | Dùng hai ngưỡng vào/ra và poll interval |
| Hạ chất lượng làm vòng cảnh báo boss biến mất | Dùng cùng policy Off cho effect critical | Có fallback telegraph tối thiểu |
| VFX Graph không hiện trên một thiết bị | Pipeline, compute/API hoặc shader variant không hỗ trợ | Dùng Particle System/mesh fallback đã thử nghiệm |
| Particle bay vào màn hình nhưng emitter bị cull | Bounds không bao hết phạm vi hạt | Kiểm tra bounds/culling/simulation space |
| Đổi LOD làm khói biến mất đột ngột | Disable root/clear particles khi chuyển | StopEmitting, fade và chờ hết lifetime |
| Pool lấy lại vụ nổ còn khói cũ | Không reset particle time/children | Clear/Initialize đúng khi respawn |
| VFX bị phát hai lần khi pool reuse | PlayOnAwake và script Play đồng thời, callback cũ | Quy định owner phát và reset subscriptions |
| VFX thấp vẫn có 1 đèn realtime | Chỉ giảm emission, quên Light child | Tắt lights theo tier |
| Cảnh đông VFX bất ngờ vẫn tụt FPS | Mỗi instance tự chọn High, không có budget manager | Giới hạn tổng cost và ưu tiên |
| UI báo damage không đồng bộ với vụ nổ | Gameplay phụ thuộc callback particle/culling | Tách damage/telegraph logic khỏi VFX |
| Gần camera nhìn đẹp nhưng xa bị giật | Flipbook/mipmap/LOD transition không phù hợp | Xem texture sampling, fade và hysteresis |
| Tắt GameObject nhưng VRAM vẫn cao | Shared textures, pool, Addressables cache/handles | Đo memory/lifetime, không suy từ Hierarchy |
| Thử trên PC tốt, mobile chậm | GPU bandwidth/fill rate, feature support, HDR/URP config khác | Profile trên build mobile thật |
| One-shot đổi tier giữa phát | Chính sách liên tục dùng cho vụ nổ ngắn | Chọn tier ở Spawn, giữ đến despawn |

## 15. Ma trận kiểm thử theo chất lượng và chức năng

Tạo ít nhất một prefab nổ và một ambient effect. Thực hiện các ca ở cùng camera/resolution và có video ghi lại khi cần.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| VFX-01 | ExplosionImpact High/Medium/Low | Đều nhận diện được vụ nổ; chi tiết giảm đúng profile |
| VFX-02 | Vụ nổ Low và Off | Damage/radius/timing gameplay không thay đổi |
| VFX-03 | Camera qua ngưỡng 12 m liên tục | Ambient không nhấp nháy khi dao động nhỏ |
| VFX-04 | Camera từ 5 m teleport tới 60 m | LOD hạ phù hợp trong lần poll tiếp theo |
| VFX-05 | Camera từ xa tiến lại gần | Nâng LOD khi vượt ngưỡng hysteresis |
| VFX-06 | Campfire chuyển High → Medium | Hệ highDetail dừng emission, hạt cũ kết thúc tự nhiên |
| VFX-07 | Campfire chuyển Low → Off | Không sinh hạt mới; component không mất state gameplay |
| VFX-08 | PlayOnAwake tắt và script quản lý Play | Không tự phát hai lần sau spawn/pool reuse |
| VFX-09 | One-shot di chuyển qua ranh giới khi còn sống | Giữ tier đã chọn, không popping giữa vụ nổ |
| VFX-10 | 10 hiệu ứng High đồng thời | Budget manager hạ các effect ưu tiên thấp theo policy |
| VFX-11 | Critical telegraph ở xa | Có tín hiệu Low/cheap fallback đủ nhận biết |
| VFX-12 | GPU hỗ trợ compute nhưng không đủ ngân sách | Dùng profile nhẹ theo test; không ép High |
| VFX-13 | GPU/pipeline không hỗ trợ graph | Fallback Particle System/mesh hoạt động |
| VFX-14 | Effect phát ngoài camera rồi đi vào tầm nhìn | Bounds/culling không làm hạt biến mất sai |
| VFX-15 | Tắt distortion/particle light riêng | Xác định chi phí từng pass bằng GPU/CPU timing |
| VFX-16 | Spawn/despawn liên tục 100 lần | Pool/lifecycle không giữ callbacks, allocations hay instance cũ |
| VFX-17 | Đổi quality level hoặc dynamic resolution | Gameplay cues vẫn rõ, GPU/memory nằm trong budget |
| VFX-18 | Build trên thiết bị đích | Bản thấp/đầy đủ đều render đúng; không có spike hoặc tính năng thiếu |

**Tiêu chí PASS phải kèm bằng chứng:** screenshot/video cùng góc, profiler capture, loại thiết bị, graphics API, render pipeline và số frame-time. Một ca không áp dụng do platform không hỗ trợ phải ghi rõ **N/A + lý do**, không gán PASS giả.

## 16. Bài tập tổng hợp: tối ưu arena với nhiều vụ nổ

**Bối cảnh:** scene `VfxLodLab` chạy trên màn hình 1920 × 1080. Có một vụ nổ gần player, ba vụ nổ xa và năm đống lửa trong arena. Game yêu cầu người chơi luôn thấy telegraph của đòn boss. Để lập kế hoạch ban đầu, nhóm thiết kế dùng trọng số **High=8, Medium=4, Low=1, Off=0** cho từng vụ nổ. Tổng ngân sách giả định cho các vụ nổ trong một thời điểm là **24 điểm**; đây **không phải mili giây GPU**.

### Dữ kiện

| Hiệu ứng | Khoảng cách | Mức quan trọng | Profile gợi ý trước budget |
| --- | ---: | --- | --- |
| Explosion_A | 6 m | Cao (gần player) | High |
| Explosion_B | 18 m | Thường | Medium |
| Explosion_C | 33 m | Thường | Low |
| Explosion_D | 44 m | Thường | Low |
| BossTelegraph | 52 m | **Critical** | Low fallback, không Off |
| Campfire ×5 | Thay đổi | Trang trí | Theo hysteresis và budget riêng |

### Phần thực hành

1. Tạo ba prefab biến thể `ExplosionImpact_High`, `Medium`, `Low` từ cùng bộ asset, giữ hình dạng và màu tín hiệu chính nhất quán.
2. Tạo `CampfireVfx` và gắn `AmbientVfxLOD`; quan sát biên 12 m khi camera dao động ±1 m quanh ngưỡng.
3. Giảm lần lượt **emission**, **smoke size**, **distortion**, **lights** rồi đo thay đổi CPU/GPU frame time.
4. Tính tổng điểm budget nếu năm hiệu ứng sự kiện ở bảng được chọn theo profile gợi ý.
5. Tạo policy ưu tiên: khi cần cắt budget, giảm effect trang trí xa trước, giữ ít nhất Low cho BossTelegraph.
6. Thử tăng đột ngột số vụ nổ lên 12. Ghi chính sách chọn tier theo mức quan trọng và ngân sách, không để mỗi instance tự High.
7. Chuyển các vụ nổ sang object pool; kiểm tra không còn particles/callback cũ khi reuse.
8. Thử cấu hình mobile không hỗ trợ graph/shader đắt và xác minh có Particle System/mesh fallback.
9. Build lên thiết bị đích; ghi profiler GPU/CPU, số particles, memory và ảnh/video để so chất lượng.
10. Chạy tối thiểu các ca VFX-01 đến VFX-18 phù hợp; ghi rõ điều kiện và trường hợp N/A.

### Tự đối chiếu

**1. Điểm budget của bốn vụ nổ và một telegraph theo bảng là bao nhiêu?**

\[
8+4+1+1+1=15\ \text{điểm}
\]

`15 ≤ 24` nên **theo mô hình giả định** chưa vượt ngân sách dành cho các vụ nổ. Tuy vậy, năm đống lửa có **ngân sách riêng** và tổng GPU frame time thực vẫn cần đo.

**2. Thêm ba vụ High nữa có vượt ngân sách 24 không?**

Ba vụ High thêm `3 × 8 = 24` điểm. Tổng mới `15 + 24 = 39` điểm, vượt `24` tới **15 điểm**. Manager cần hạ tier hoặc bỏ effect trang trí không quan trọng; không làm mất tín hiệu boss.

**3. Vì sao không giảm sát thương của Explosion_C khi chọn Low?**

Vì LOD là quyết định **hiển thị**, còn damage thuộc hệ gameplay. Nếu thay đổi gameplay theo profile VFX, người chơi có thể bị mất/nhận damage khác nhau chỉ vì graphics setting.

**4. Một nhóm khói gồm 100 sprite 120 × 120 px có tải fragment lý thuyết khoảng bao nhiêu?**

`100 × 120 × 120 = 1.440.000 fragment`, xấp xỉ **0,69 lần** diện tích 1920 × 1080 theo phép đếm tổng fragment. Nó không cho biết thời gian GPU chính xác; nhiều lớp chồng và shader quyết định chi phí thực.

**5. Tại ngưỡng 12 m với hysteresis 2 m, khi nào High chuyển Medium?**

Khi khoảng cách **vượt 14 m**. Đang Medium chỉ chuyển lại High khi khoảng cách **dưới 10 m**. Khoảng giữa giữ tier trước đó.

**6. Vì sao giảm capacity của VFX Graph chưa chắc giảm overdraw?**

Capacity giới hạn số dữ liệu hạt có thể tồn tại, nhưng chi phí vẽ còn phụ thuộc số hạt thực, kích thước trên màn hình, shader và số lớp alpha. Vẫn có thể tốn GPU nếu nhiều quads lớn che phủ màn hình.

**7. Vì sao không đánh giá tối ưu chỉ qua FPS trung bình trong Editor?**

Vì cần biết CPU hay GPU là nút thắt, có spawn spikes/GC hay không, và thiết bị đích có khác graphics API, băng thông hay khả năng compute shader. Phải đo **GPU/CPU frame time và memory trên player build**.

## 17. Ghi nhớ

- **VFX LOD là thiết kế trải nghiệm**, không đơn thuần cắt particle.
- **Tách gameplay và VFX:** damage, collision, telegraph timing và reward không phụ thuộc High/Low/Off.
- **Đo đúng chi phí:** CPU simulation, GPU compute/vertex, overdraw, shader, lights, memory và loading.
- **Dùng profile rõ ràng:** High/Medium/Low/Off; giảm trang trí trước khi cắt tín hiệu.
- **Chọn tier hợp bối cảnh:** khoảng cách, screen coverage, gameplay importance và ngân sách toàn scene.
- **Dùng hysteresis và cooldown** cho persistent VFX; **chọn một tier khi spawn** cho one-shot.
- **Particle System và VFX Graph khác nhau** về công cụ, chi phí và hỗ trợ platform; cần fallback được kiểm chứng.
- **Pooling/culling không tự giải quyết hết memory:** quản lý references, lifetime và các asset dùng chung.
- **Đo trên thiết bị đích:** ảnh/video, GPU/CPU frame time, active count, overdraw, allocation và memory.

Câu hỏi quan trọng nhất khi tối ưu một hiệu ứng là: **“Người chơi cần nhìn thấy điều gì để hiểu sự kiện, thành phần nào đang thực sự tốn tài nguyên, và nếu phần cứng không đáp ứng thì bản thay thế nào vẫn giữ đúng ý nghĩa gameplay?”** Trả lời bằng dữ liệu đo và thử nghiệm có kiểm soát giúp **GAME_UNITY** giữ VFX dễ nhận diện, có khả năng mở rộng và chạy ổn định từ desktop đến thiết bị cấu hình thấp.
