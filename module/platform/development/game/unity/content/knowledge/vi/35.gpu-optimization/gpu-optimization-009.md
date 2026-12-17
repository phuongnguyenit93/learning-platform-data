# Thiết kế quality tier và phương án suy giảm hiệu ứng trong Unity

> **Chương:** Tối ưu GPU  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **GPU-bound**, giới hạn CPU, frame pacing/VSync và vấn đề thiếu bộ nhớ trước khi thiết kế mức chất lượng.
2. Xây **quality tier** có mục tiêu rõ (Low, Balanced, High), thông số có thể kiểm thử và **đường suy giảm hiệu ứng** theo mức ưu tiên.
3. Phân biệt cài đặt **Project Settings > Quality**, **Render Pipeline Asset** của URP/HDRP và những hiệu ứng được bật/tắt trên scene/prefab.
4. Chọn phương án giảm chi phí shadow, post-processing, transparent VFX, render resolution, texture/bandwidth mà vẫn giữ **UI, độ rõ mục tiêu và tín hiệu gameplay**.
5. Viết ScriptableObject cho cấu hình tier và MonoBehaviour chuyển tier mà không làm tích lũy multiplier hoặc tự thay đổi asset chung.
6. Thiết kế **hysteresis, cooldown, dữ liệu đo hợp lệ** nếu có tự động giảm chất lượng; không hạ tier chỉ vì `Time.deltaTime` lớn.
7. Tạo thí nghiệm A/B trên PC/Android, theo dõi GPU ms, p95/p99 frame time, GPU memory, nhiệt và chất lượng hình ảnh.

## 1. Quality tier là quyết định sản phẩm, không phải một nút “tối ưu GPU”

Một game Unity 3D có khu rừng, bóng đổ của mặt trời, hiệu ứng mưa, hạt khói trong chiến đấu và post-processing. Trên PC mạnh, tất cả có thể chạy đẹp; trên điện thoại phổ thông, khói và bóng đổ cùng lúc khiến GPU chậm. Nếu chỉ **tắt mọi particle**, người chơi có thể không nhìn thấy cảnh báo đòn đánh. Nếu chỉ **giảm độ phân giải xuống quá thấp**, chữ trên HUD hoặc silhouette kẻ địch trở nên khó đọc.

**Quality tier** là tập các quyết định *đã được thiết kế và kiểm thử*, mô tả game đánh đổi chi tiết nào để giữ hiệu năng trên từng nhóm thiết bị. **Graceful degradation** là cách suy giảm những hiệu ứng ít quan trọng trước, giữ tính đúng đắn gameplay và khả năng đọc cảnh.

```text
             Đo hiệu năng của scene thật
                       |
            Xác nhận nghẽn GPU?
                /             \
              Không            Có
              |                |
      Kiểm CPU/VSync/       Xác định pass/chi phí
      Loading/Memory            |
                               v
                     Danh sách hiệu ứng:
                  quan trọng / tùy chọn
                               |
                               v
                     Tier High -> Balanced
                               |
                    Vẫn vượt ngân sách?
                      /             \
                    Không            Có
                     |               |
                Giữ tier         Tier Low
                     |               |
                     +-------+-------+
                             |
                Kiểm gameplay, art, UI, GPU ms,
                RAM, p95/p99 và thiết bị đích
```

**Đừng nhầm ba việc:**

- **Tier cố định:** người chơi hoặc phần cứng được đề xuất dùng Low/Balanced/High.
- **Điều chỉnh thích ứng:** có cơ chế đổi tier hoặc thay render scale/hiệu ứng sau khi thu thập số liệu *đủ tin cậy*.
- **Tối ưu gốc:** sửa shader hoặc render pass nặng, giảm overdraw, giảm chi phí bóng; việc này có thể giúp **mọi tier**, không chỉ tạo thêm preset.

Tier **không tự chữa CPU bottleneck**. Nếu AI hoặc physics đã làm Main Thread mất 28 ms trong khi GPU 10 ms, hạ shadow resolution có thể không nâng FPS. Tương tự, máy hết bộ nhớ cần chiến lược giảm footprint/peak thay vì chỉ tắt hiệu ứng đang được vẽ.

## 2. Ngân sách GPU: chọn mục tiêu trước khi đổi cài đặt

Với FPS mục tiêu `f`, thời gian lý tưởng cho một khung hình là:

\[
B_{\mathrm{frame}}=\frac{1000}{f}\ \mathrm{ms}.
\]

| Mục tiêu | Tổng budget/frame | Cách sử dụng |
| --- | ---: | --- |
| 30 FPS | **33,33 ms** | Mức mục tiêu phổ biến cho một số thiết bị di động/cảnh nặng. |
| 60 FPS | **16,67 ms** | Cần GPU có đủ headroom cho frame xấu và thay đổi nhiệt độ. |
| 90 FPS | **11,11 ms** | Chỉ phù hợp khi target màn hình/nền tảng yêu cầu. |
| 120 FPS | **8,33 ms** | Áp lực GPU/CPU cao hơn; cần xác minh phần cứng. |

**Đây là ngân sách toàn frame**, không phải toàn bộ CPU và GPU luôn được cộng nối tiếp. Trong pipeline render, CPU và GPU có thể chạy chồng; frame throughput bị chi phối bởi critical path, đồng bộ và Present. Vì vậy phải đo **GPU frame time** cùng CPU Timeline/Render Thread, frame pacing và FPS cap.

Ví dụ game nhắm 60 FPS trên PC: CPU critical work **11 ms**, GPU **22 ms** trong một cảnh có nhiều khói. Nếu GPU timing đáng tin, GPU đã vượt ngân sách 16,67 ms; thí nghiệm giảm overdraw là hợp lý. Nhưng nếu GPU 7 ms và CPU 25 ms, việc thay shader có thể không giúp FPS.

### 2.1. Headroom là gì?

Một scene có GPU p50 **14 ms** gần mục tiêu 60 FPS **16,67 ms** nhưng khi combat p95 lên **23 ms** sẽ giật dù lúc đứng yên đẹp. Team thường nên thiết kế **headroom** (khoảng dự phòng) cho cảnh đông, camera chuyển góc, thời tiết, thermal throttling và thay đổi driver.

**Ví dụ chính sách, không phải chuẩn bắt buộc:** đặt mục tiêu **GPU p95 ≤ 80% tổng budget** ở cảnh tham chiếu. Với 60 FPS, ngưỡng này là khoảng **13,33 ms**; với 30 FPS là khoảng **26,67 ms**. Đây là khoảng dự phòng do đội tự chọn, **không bảo đảm** mọi frame sẽ đạt mục tiêu. Phải đánh giá cả p99 và kịch bản tải nặng.

### 2.2. Những chỉ số cần lưu theo từng tier

| Chỉ số | Lý do |
| --- | --- |
| GPU frame time median/p95/p99 (ms) | Biết tier có thực sự giảm GPU cost và spike. |
| CPU Main/Render Thread active work | Phân biệt GPU với CPU bottleneck. |
| Frame time p95/p99, số frame vượt budget | Biết người chơi có trải nghiệm mượt, không chỉ GPU khỏe. |
| GPU/graphics memory, peak RAM | Một tier có thể nhanh hơn nhưng tốn bộ nhớ. |
| Resolution/render scale, shadows, post effects, VFX count | Ghi lại cấu hình thực, tránh so hai bản build khác nhau. |
| Nhiệt độ/trạng thái throttling khi có thể | Phân biệt hiệu năng ban đầu với sau vài phút trên mobile. |
| Screenshot/video và kiểm tra khả năng đọc gameplay | Không đánh đổi tín hiệu gameplay để lấy FPS đẹp. |

**Không dùng `Time.deltaTime` như GPU time**: nó là khoảng thời gian frame của game, bao gồm các loại giới hạn khác và bị ảnh hưởng bởi CPU, VSync/cap, loading, GC. Unity GPU Profiler hoặc công cụ GPU trên nền tảng chỉ có số liệu khi **thiết bị/API hỗ trợ**; nếu không có, kết luận phải ghi “chưa xác nhận GPU-bound”.

## 3. Tìm đúng GPU bottleneck trước khi tạo tier

| Nhóm chi phí | Triệu chứng gợi ý | Phép kiểm chứng có kiểm soát |
| --- | --- | --- |
| **Fill-rate/overdraw** | Smoke, mưa, foliage trong suốt phủ nhiều pixel; GPU tăng khi camera sát hiệu ứng. | Giảm screen coverage/VFX, thử render scale, kiểm GPU pass. |
| **Shadows** | Cảnh nhiều shadow casters/cascades, đèn realtime, độ phân giải bóng cao. | Tắt riêng một loại shadow, giảm distance/cascades; đo pass. |
| **Post-processing** | AO, bloom nhiều pass, depth of field, motion blur, volumetrics. | Tắt từng effect, so GPU ms và chất lượng; không tắt cả volume một cách mù quáng. |
| **Shader/material** | Nhiều texture samples, fragment shader nặng, layer hoặc keyword variants. | Dùng GPU counters/timing, Frame Debugger xác định pass, đơn giản hóa shader có mục tiêu. |
| **Geometry/vertex/skin** | Nhiều mesh phức tạp, shadow casters, skinned meshes, draw submissions. | Kiểm vertex workload, LOD, occlusion/culling và Render Thread CPU. |
| **Bandwidth/render targets** | HDR, MSAA, nhiều màn hình trung gian, texture sampling lớn. | Đổi format/MSAA/render scale có kiểm chứng, theo dõi GPU memory. |
| **Texture streaming/memory pressure** | Mờ texture, upload spike, thiếu VRAM/graphics memory, crash. | Memory Profiler + nền tảng, texture import/streaming budget, peak. |

**Frame Debugger** hữu ích để nhìn các draw/pass và đối tượng, nhưng **không tự là đồng hồ đo GPU**. Giảm 500 draw calls có thể giảm CPU render submission mà không đáng kể GPU pixel shading; giảm 50% pixel phủ bởi particle có thể cải thiện GPU nhiều dù draw calls giữ nguyên.

### 3.1. Thí nghiệm render scale

Giả sử một camera render ở 1920×1080:

\[
P_1=1920\times1080=2.073.600\ \mathrm{pixel}.
\]

Khi **scale chiều rộng và cao xuống 0,75**, diện tích raster lý tưởng:

\[
P_2 \approx 0,75^2P_1=0,5625P_1,
\]

tức giảm khoảng **43,75% số pixel mục tiêu**. Nhưng GPU time **không nhất thiết** giảm 43,75%: vertex work, shadows, UI overlay, fixed-cost passes và internal buffers có thể không scale giống nhau.

**Quy trình kiểm:** giữ scene/camera/particles không đổi, thay render scale, ghi GPU ms của pass trước/sau và screenshot. Nếu GPU time giảm nhiều, nghi pixel/shading/bandwidth; nếu không, kiểm shadow-map/geometry/compute và CPU bottleneck. Không coi render scale 0,75 là tối ưu mặc định cho mọi device.

## 4. Ba tầng cấu hình trong Unity: đừng chỉ gọi SetQualityLevel

Trong một dự án Unity, không phải tất cả cài đặt chất lượng đều nằm ở một nơi.

| Tầng | Ví dụ | Ai quản lý? |
| --- | --- | --- |
| **Project Settings > Quality** | Các quality levels và cài đặt per-level do Unity hỗ trợ, ánh xạ pipeline assets theo level. | Team cấu hình sẵn trong Editor và dùng `QualitySettings` để chọn. |
| **Render Pipeline Asset/Renderer** | URP render scale, MSAA, shadows, renderer features và các tùy chọn tương ứng phiên bản; HDRP có bộ cài đặt riêng. | Technical artist/render engineer quản lý asset của từng tier. |
| **Scene/prefab/runtime owner** | VFX tùy chọn, đèn trang trí, post FX riêng, mật độ hạt, tầm nhìn hiệu ứng. | `GraphicsTierController` hoặc hệ UI/scene/VFX có quyền sở hữu rõ ràng. |

### 4.1. Built-in, URP và HDRP không dùng một bảng API

- **Built-in Render Pipeline:** nhiều thiết lập chất lượng chịu ảnh hưởng trực tiếp từ `QualitySettings`; vẫn có ánh sáng, particle và scripts ở scene.
- **Universal Render Pipeline (URP):** một số cài đặt như render scale, MSAA, shadow quality, opaque/depth textures và renderer features thường được định nghĩa bởi **URP Pipeline/Renderer assets**. Muốn khác nhau theo tier, nên chuẩn bị **những URP assets riêng**, liên kết chúng với quality levels theo đúng Unity version.
- **High Definition Render Pipeline (HDRP):** có cơ chế **Frame Settings**, Volume, pipeline assets và giới hạn platform riêng; không đem nguyên bảng URP sang HDRP.

**Mẫu an toàn:** chuẩn bị các asset/quality levels trong Editor, rồi chọn đúng tên level ở runtime. Đừng chỉnh thẳng một URP/HDRP ScriptableObject asset chung mỗi khi đổi tier rồi mong setting tự reset; việc sửa đối tượng chia sẻ có thể ảnh hưởng camera/scene hoặc để lại trạng thái khó kiểm soát. Với Volume Profile hoặc renderer feature thay đổi tại runtime, cần quản lý **instance/clone/owner** theo phiên bản và thiết kế cụ thể.

### 4.2. Thiết lập tier trong Editor

1. Chọn render pipeline thực tế của project (ví dụ URP), xác minh Editor và package version.
2. Trong **Project Settings > Quality**, tạo hoặc thống nhất tên quality levels `Low`, `Balanced`, `High`.
3. Nếu dùng URP, tạo **URP Pipeline Assets riêng** cho từng tier và cấu hình đúng Render Pipeline Asset trên quality level tương ứng, theo giao diện phiên bản Unity.
4. Chỉnh các yếu tố của pipeline trong từng asset: render scale, shadow distance/resolution/cascades, MSAA, depth/opaque texture khi thật sự cần; tránh đổi mọi trường cùng lúc trong một phép thử.
5. Cấu hình **Volume/Renderer Features** và prefab VFX theo ý đồ riêng, không giả định `SetQualityLevel` tự tắt mọi component trong scene.
6. Kiểm **tên quality level** trên PC và Android vì danh sách/thiết lập khả dụng theo target platform có thể khác; không hardcode một index mà chưa xác nhận.
7. Lưu asset và cấu hình `ProjectSettings`/`.meta` vào version control; thử **build trên thiết bị**.

Một quality level có thể chỉ được chọn bằng tên/index trong code; **giá trị thật của shadow/render scale phụ thuộc asset đã gán**. Khi đổi tier, kiểm chứng bằng cách nhìn active pipeline và GPU capture — không dựa riêng vào label “Low” trên menu.

## 5. Định nghĩa tier theo ngân sách và sự khác biệt có thể đo

Ví dụ cho game 3D stylized sử dụng URP, nhắm **60 FPS PC** và **30 FPS Android**. Các trị số là **điểm xuất phát thử nghiệm**, không phải khuyến nghị cứng cho mọi thiết bị.

| Hạng mục | Low | Balanced | High |
| --- | --- | --- | --- |
| **Đối tượng mục tiêu** | Android phổ thông/thiết bị yếu. | Android mạnh hơn hoặc PC tầm trung. | PC đủ năng lực GPU. |
| **URP render scale mẫu** | 0,75 | 0,90 | 1,00 |
| **Shadow distance mẫu** | 15 m | 30 m | 55 m |
| **Shadow cascades** | 0 hoặc cấu hình không cascades theo API | 2 | 4 |
| **Realtime shadow bổ sung** | Chỉ đèn chính cần thiết. | Giới hạn đèn phụ quan trọng. | Thêm chi tiết nếu đo đủ headroom. |
| **Screen-space AO** | Off | Off hoặc hiệu ứng rẻ được chứng minh | On nếu không che tín hiệu/hết budget. |
| **Bloom** | Off hoặc mức nhẹ | On nhẹ | On theo art direction. |
| **Depth of field/motion blur** | Off | Off | Chỉ khi hợp UX và hiệu năng. |
| **VFX tùy chọn** | Tắt lớp trang trí, giảm mật độ. | Mật độ trung bình. | Mật độ đầy đủ có kiểm soát. |
| **VFX thiết yếu** | Giữ telegraph/hit cues, đơn giản hình ảnh. | Giữ đầy đủ thông tin. | Thêm chi tiết nhưng không đổi timing. |
| **Texture/filtering** | Streaming/format/mip budget phù hợp mobile. | Cân bằng. | Nâng chất lượng nếu đủ memory/bandwidth. |
| **Kiểm chứng** | GPU + nhiệt + chất lượng đọc trên Android. | GPU p95/p99 PC/Android tương ứng. | GPU/memory PC ở cảnh nặng nhất. |

**Shadow cascades = 0** trong bảng có nghĩa *không sử dụng cascade splits* theo khả năng cấu hình của pipeline version; không tự hiểu là “tắt mọi bóng” — cần cấu hình và test thực tế. Render scale, shadow distance và cascades thuộc những tài sản/chế độ hỗ trợ trong pipeline; **không phải mọi thông số đều có thể đổi qua cùng `QualitySettings` API ở runtime**.

### 5.1. Một quality level không phải một nền tảng

Thiết bị Android mạnh có thể chạy Balanced, PC yếu có thể cần Low. Ngược lại, bản High PC có thể đặt 60 FPS hoặc 120 FPS tùy mục tiêu. Không gắn nhãn “Android = Low” trong mọi trường hợp; nên xây **quy tắc lựa chọn mặc định theo nhóm phần cứng**, sau đó cho phép người chơi đổi và kiểm tra thiết bị thực.

### 5.2. Giới hạn bắt buộc xuyên suốt tier

**Không được tự ý suy giảm:**

- **Hit telegraph**: vòng cảnh báo nổ, đường đạn quan trọng hoặc vùng nguy hiểm phải còn nhìn rõ.
- **Enemy silhouette** và contrast cần để phân biệt địch/đồng đội.
- **HUD, text, reticle và button focus** cần đọc được ở độ phân giải/khung hình mục tiêu.
- **Gameplay collision, hit timing và damage rules** không thay đổi chỉ vì tier.
- Các chỉ báo accessibility như màu thay bằng hình/viền, subtitle, icon tín hiệu cần thiết.

Nếu buộc phải thay VFX thiết yếu, dùng **phiên bản thay thế chi phí thấp** mà vẫn giữ **vị trí, thời lượng, màu/chuyển động có ý nghĩa và độ rõ**. Không tắt hẳn cảnh báo chỉ vì có cùng prefab với hạt khói trang trí.

## 6. Thứ tự suy giảm hiệu ứng: bỏ chi phí ít quan trọng trước

Mục tiêu là thiết kế một **ladder** (thang giảm) có thể kiểm thử, thay vì đặt mọi thứ từ 100% xuống 20% cùng lúc.

| Ưu tiên | Điều chỉnh dự kiến khi GPU quá tải | Rủi ro cần kiểm |
| --- | --- | --- |
| **1 — Trang trí tùy chọn** | Giảm mưa/hạt bụi/lấp lánh phụ, particle count và kích cỡ quad trong suốt. | Không vô tình tắt projectile trail hoặc hit indicator. |
| **2 — Post FX không thiết yếu** | Giảm/tắt motion blur, depth of field, AO và bloom phụ. | Không làm mất định hướng/độ đọc cảnh, thay đổi tone quá lớn. |
| **3 — Shadows** | Giảm shadow distance, cascades/resolution, số đèn phụ có bóng. | Chân nhân vật vẫn có grounding/shadow hint nếu cần. |
| **4 — Pixel workload** | Giảm render scale, giảm overdraw và fullscreen passes. | UI/reticle/chữ không nhòe; foliage và enemy còn nhận diện. |
| **5 — Texture/bandwidth** | Điều chỉnh mip/streaming budgets và compression theo platform, chỉ khi nguyên nhân được đo. | Pop-in, độ sắc nét, normal/alpha artifacts, memory. |
| **6 — Nội dung/LOD** | Cải thiện mesh LOD/culling, giảm số đối tượng trang trí ở xa. | Không cắt vật thể gameplay quan trọng hoặc gây pop-in khó chịu. |

**Thứ tự không tuyệt đối:** nếu GPU capture chỉ ra shadow maps chiếm phần lớn time còn particles rẻ, ưu tiên shadows trước. Ladder là **chiến lược sản phẩm có kiểm chứng**, không thay kết quả đo.

### 6.1. Graceful degradation cho hiệu ứng nổ

Một vụ nổ có thể tách:

```text
ExplosionRoot
├── GameplayHitArea          (logic hit/physics, luôn tồn tại)
├── CoreFlash                (tín hiệu trúng, luôn bật)
├── DangerRing               (vòng cảnh báo, luôn bật)
└── OptionalVisuals
    ├── ThickSmoke           (High/Balanced nếu đủ GPU)
    ├── FlyingDebris         (High)
    └── ExtraSparks          (High/Balanced)
```

Low chỉ giảm **OptionalVisuals**, không đụng gameplay hit area hoặc DangerRing. Khi làm prefab, đừng gộp script collider/damage vào root hiệu ứng trang trí rồi `SetActive(false)` toàn bộ: đó là **thay đổi gameplay** chứ không phải tối ưu GPU.

### 6.2. Render scale và dynamic resolution khác nhau

- **Tier render scale:** cố định theo cấu hình đã được gán trong URP/HDRP assets hoặc cơ chế pipeline phù hợp.
- **Dynamic resolution:** thay đổi nội bộ resolution theo GPU load tại runtime, nếu pipeline, camera và platform hỗ trợ. Thường có mức min/max, hysteresis/cooldown riêng.

Hai cơ chế có thể **cạnh tranh** nếu cùng điều khiển resolution mà không có owner. Đội nên xác định một hệ có quyền cuối cùng và kiểm tra pipeline path. Đừng giả định gọi API giảm buffer scale sẽ tự làm mọi camera/UI dùng dynamic resolution — phải bật đúng hỗ trợ render pipeline và test screenshot trên thiết bị.

## 7. Cấu trúc dữ liệu: một ScriptableObject cho mỗi quality tier

Để tránh đặt hàng chục `if (low)` rải rác trong các prefab, tạo một **GraphicsTierProfile** mô tả những thông số **mà code runtime thật sự sở hữu**. Những thuộc tính renderer như URP render scale, shadow cascade và MSAA nên được cấu hình trong **Render Pipeline Asset tương ứng** tại Editor, không trùng quyền sở hữu với script mẫu.

Tạo file **`GraphicsTierProfile.cs`** trong assembly runtime:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "GraphicsTier",
    menuName = "Game Unity/Graphics/Quality Tier")]
public sealed class GraphicsTierProfile : ScriptableObject
{
    [Header("Matches a level in Project Settings > Quality")]
    public string unityQualityLevelName = "Balanced";

    [Header("Important visual effects - never remove gameplay cues")]
    [Range(0.05f, 1f)]
    public float essentialParticleEmissionScale = 1f;
    [Min(1)]
    public int essentialMaxParticlesPerSystem = 200;

    [Header("Truly optional scene effects")]
    public bool optionalVfxEnabled = true;
    public bool decorativeLightsEnabled = true;
    public bool optionalPostFxEnabled = true;
}
```

### 7.1. Tạo các asset cấu hình

Trong Project:

```text
Assets/
└── Game/
    └── Graphics/
        ├── QualityTiers/
        │   ├── TierLow.asset
        │   ├── TierBalanced.asset
        │   └── TierHigh.asset
        └── GraphicsTierController.cs
```

Chọn **Create > Game Unity > Graphics > Quality Tier** để tạo ba profile. Gán `unityQualityLevelName` chính xác `Low`, `Balanced`, `High` như trong Project Settings. Ví dụ:

| Profile | Emission scale của VFX thiết yếu | Max particles mỗi hệ thiết yếu | VFX trang trí | Đèn trang trí | Post FX tùy chọn |
| --- | ---: | ---: | --- | --- | --- |
| `TierLow` | 0,45 | 80 | Off | Off | Off |
| `TierBalanced` | 0,75 | 150 | On | Off | On nếu đủ budget |
| `TierHigh` | 1,00 | 250 | On | On | On |

**Không áp các giá trị này cho toàn bộ ParticleSystem trong game.** VFX thiết yếu cần hợp đồng hiệu ứng riêng: `DangerRing` có thể dùng một mesh/emissive decal với timing cố định thay vì giảm số hạt bằng 0,45; một flame trail ảnh hưởng nhận diện đường đạn có thể không được giảm.

**Thông số “Max particles” là trần cho từng system**; không phải trần tổng hạt của cả cảnh. Nếu mỗi prefab có 20 hệ, tổng số hạt vẫn có thể lớn. Với CPU/GPU particles tùy pipeline, thay emission và maxParticles có tác động khác nhau; phải đo GPU time thay vì coi số hạt là chi phí GPU tuyến tính.

### 7.2. Vì sao ScriptableObject không chứa toàn bộ cài đặt?

Nếu profile có field `renderScale` nhưng Unity đang dùng URP Pipeline Asset gán trong Quality Settings, một script đổi số trong profile **không tự đổi độ phân giải thực tế**. Việc giữ cùng dữ liệu ở hai nơi tạo tình trạng Settings hiển thị Low trong khi render vẫn chạy High. Mã mẫu sẽ:

1. Tìm đúng Quality Level bằng **tên**, không dùng index hardcode.
2. Gọi `QualitySettings.SetQualityLevel` đúng một lần khi thật sự chuyển tier.
3. Điều khiển những đối tượng **optional** ở scene và scale VFX **của hệ được quản lý**.
4. Cho các settings do URP/HDRP asset sở hữu áp theo quality level đã cấu hình trước.

## 8. C# triển khai GraphicsTierController có baseline

Ví dụ này dùng một **scene owner duy nhất**. Chọn các ParticleSystem của hiệu ứng **vẫn cần nhìn thấy** nhưng có thể giảm số hạt; các hiệu ứng chỉ trang trí hoàn toàn thì gán vào `optionalVfxRoots`. Đèn được gán vào `decorativeLights` phải thật sự không cần cho gameplay; các Behaviour trong `optionalPostFxBehaviours` chỉ được chứa những component dành riêng cho effect tùy chọn.

Tạo file **`GraphicsTierController.cs`**:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class GraphicsTierController : MonoBehaviour
{
    [Header("Ordered from low to high")]
    [SerializeField] private GraphicsTierProfile[] tiers;
    [SerializeField, Min(0)] private int defaultTierIndex = 1;

    [Header("Effects that remain visible")]
    [SerializeField] private ParticleSystem[] essentialParticles;

    [Header("Optional only - no gameplay components")]
    [SerializeField] private GameObject[] optionalVfxRoots;
    [SerializeField] private Light[] decorativeLights;
    [SerializeField] private Behaviour[] optionalPostFxBehaviours;

    private struct ParticleBaseline
    {
        public ParticleSystem System;
        public float EmissionMultiplier;
        public int MaxParticles;
    }

    private ParticleBaseline[] baselines;

    public int CurrentTierIndex { get; private set; } = -1;
    public int MaxTierIndex =>
        tiers == null ? -1 : tiers.Length - 1;

    private void Awake()
    {
        // Cache giá trị GỐC một lần, không nhân dồn mỗi
        // khi chuyển High -> Low -> High.
        var snapshots = new List<ParticleBaseline>();

        if (essentialParticles != null)
        {
            foreach (ParticleSystem system in essentialParticles)
            {
                if (system == null)
                    continue;

                var emission = system.emission;
                var main = system.main;
                snapshots.Add(new ParticleBaseline
                {
                    System = system,
                    EmissionMultiplier =
                        emission.rateOverTimeMultiplier,
                    MaxParticles = main.maxParticles
                });
            }
        }

        baselines = snapshots.ToArray();
    }

    private void Start()
    {
        TryApplyTier(defaultTierIndex);
    }

    public bool TryApplyTier(int tierIndex)
    {
        if (tiers == null || tierIndex < 0
            || tierIndex >= tiers.Length)
        {
            Debug.LogWarning("Quality tier index không hợp lệ.", this);
            return false;
        }

        GraphicsTierProfile profile = tiers[tierIndex];
        if (profile == null
            || string.IsNullOrWhiteSpace(
                profile.unityQualityLevelName))
        {
            Debug.LogError("Thiếu GraphicsTierProfile.", this);
            return false;
        }

        int qualityLevel = Array.IndexOf(
            QualitySettings.names,
            profile.unityQualityLevelName);

        if (qualityLevel < 0)
        {
            Debug.LogError(
                "Không có Quality Level: " +
                profile.unityQualityLevelName, this);
            return false;
        }

        if (tierIndex == CurrentTierIndex)
            return true;

        // Có thể thay pipeline/shadow/texture configuration
        // tốn tài nguyên. Chỉ gọi khi chuyển tier thực sự.
        QualitySettings.SetQualityLevel(qualityLevel, true);

        foreach (ParticleBaseline original in baselines)
        {
            if (original.System == null)
                continue;

            var emission = original.System.emission;
            emission.rateOverTimeMultiplier =
                original.EmissionMultiplier
                * profile.essentialParticleEmissionScale;

            var main = original.System.main;
            main.maxParticles = Mathf.Min(
                original.MaxParticles,
                profile.essentialMaxParticlesPerSystem);
        }

        if (optionalVfxRoots != null)
        {
            foreach (GameObject root in optionalVfxRoots)
            {
                if (root != null)
                    root.SetActive(profile.optionalVfxEnabled);
            }
        }

        if (decorativeLights != null)
        {
            foreach (Light light in decorativeLights)
            {
                if (light != null)
                    light.enabled =
                        profile.decorativeLightsEnabled;
            }
        }

        if (optionalPostFxBehaviours != null)
        {
            foreach (Behaviour effect in optionalPostFxBehaviours)
            {
                if (effect != null)
                    effect.enabled = profile.optionalPostFxEnabled;
            }
        }

        CurrentTierIndex = tierIndex;
        return true;
    }

    public bool TryLowerTier()
    {
        return CurrentTierIndex > 0
            && TryApplyTier(CurrentTierIndex - 1);
    }

    public bool TryRaiseTier()
    {
        return CurrentTierIndex >= 0
            && CurrentTierIndex < MaxTierIndex
            && TryApplyTier(CurrentTierIndex + 1);
    }
}
```

### 8.1. Gắn trong scene

1. Tạo GameObject `GraphicsManager` ở scene chính; gắn `GraphicsTierController`.
2. Kéo `TierLow`, `TierBalanced`, `TierHigh` vào `tiers` **theo thứ tự từ thấp đến cao**.
3. Kéo các ParticleSystem **thiết yếu nhưng có thể giảm mật độ** vào `essentialParticles`. Không đưa cùng ParticleSystem vào nhiều cơ chế điều khiển khác nhau mà chưa xác định quyền ưu tiên.
4. Kéo các **root chỉ chứa visual trang trí** vào `optionalVfxRoots`. Không đặt `DamageArea`, collider gameplay hoặc script điều khiển AI ở root có thể tắt.
5. Kéo những `Light` không thiết yếu và những component post FX **tùy chọn, có owner riêng** vào danh sách tương ứng. Không tắt toàn bộ Volume điều khiển color/exposure cần cho gameplay.
6. Gắn Button/menu option Low/Balanced/High gọi `TryApplyTier(0/1/2)`; với menu sản phẩm, lưu lựa chọn người chơi và khôi phục trước khi bắt đầu cảnh nặng.
7. Chạy Play Mode: thử High → Low → High → Low. Kiểm particle emission luôn tính từ **baseline ban đầu**, không giảm chồng theo từng lần.
8. Đối chiếu **active Render Pipeline Asset** và GPU measurements trên Player build, vì tier name không chứng minh pipeline configuration đã đổi.

### 8.2. Những giới hạn được giữ chủ ý

- `rateOverTimeMultiplier` thay **rate over time**; nó không tự giảm **burst count, mesh particle geometry, trails, shader complexity, sub-emitters hoặc lượng hạt đã tồn tại**. Nếu hiệu ứng vẫn nặng, sửa VFX Graph/ParticleSystem theo version và profile pass GPU.
- `main.maxParticles` giới hạn mỗi system và có thể làm hạt đang sống bị ảnh hưởng; thay tier lúc chiến đấu cần kiểm flicker/popping. Không dùng giới hạn quá nhỏ làm biến mất hit cue.
- `SetActive(false)` với visual root sẽ kích hoạt `OnDisable` ở các component dưới root. Chỉ áp cho GameObject được thiết kế **thuần visual**, không chứa damage/animation state thiết yếu.
- `QualitySettings.SetQualityLevel(..., true)` áp những thay đổi tốn chi phí khi chuyển tier; **không gọi mỗi frame**. Nếu quality-level mapping chưa được cấu hình riêng theo SRP, đổi label có thể gần như không đổi GPU time.
- `optionalPostFxBehaviours` là cách bật/tắt **component riêng biệt**, không phải một API tổng quát để sửa từng effect trong Volume Profile. Với URP/HDRP nên quản lý Volume overrides/renderer features **đúng pipeline và đúng ownership**.
- `baselines` ghi khi `Awake`. Nếu prefab runtime khác được spawn sau đó, manager mẫu **không tự phát hiện và áp tier**. Hệ production nên có `OnTierChanged`/registration event để VFX factory áp profile lên prefab mới, tránh tìm toàn scene mỗi frame.
- Nếu object bị pool reset hoặc có một script khác thay emission trong runtime, phải làm rõ **thứ tự quyền sở hữu**. Không cho nhiều script cùng ghi rate/particle cap mà không có hợp đồng.

### 8.3. Khi áp dụng một quality setting không phải thay tier nguyên khối

Các nút **Graphics Settings** riêng (Shadows, VFX, Resolution, Post FX) cho phép người chơi tùy chỉnh hỗn hợp. Khi đó cần một mô hình **profile + user overrides**: tier thiết lập baseline, các cài đặt người chơi ghi đè một nhóm thuộc tính có owner cụ thể. Đừng để mỗi lần gọi `SetQualityLevel` xóa cài đặt tùy chỉnh mà không báo.

Một thứ tự rõ ràng:

```text
Profile chất lượng mặc định theo thiết bị
                 |
          Người chơi chọn tier
                 |
          User overrides riêng
                 |
           Runtime apply một lần
                 |
        Renderer/VFX dùng cấu hình cuối
```

Nếu đã có user custom settings, nên lưu **tier được chọn** và **những override được chỉnh** trong một config có version; đừng chỉ lưu index vì thứ tự levels trong project có thể thay đổi.

## 9. Tự giảm chất lượng: cần hysteresis và GPU telemetry hợp lệ

Một hệ thống tự điều chỉnh chất lượng rất dễ **nhấp nháy**: frame nặng khiến tier giảm → GPU nhanh → tier tăng → frame nặng trở lại. Nếu chỉ dựa FPS, một spike do **GC, tải scene hoặc CPU** cũng khiến hiệu ứng bị hạ vô ích.

### 9.1. Điều kiện được phép chuyển

- **Có dữ liệu GPU hợp lệ**, ví dụ GPU p95 trên một cửa sổ đo xác định, từ công cụ/telemetry hỗ trợ platform.
- Xác nhận GPU đang giới hạn throughput hoặc chịu áp lực đủ lớn; nếu CPU-bound thì không tự suy GPU có vấn đề.
- **Nhiều cửa sổ liên tiếp** vượt ngưỡng mới hạ tier; nâng tier cần nhiều cửa sổ tốt hơn hạ tier.
- Có **cooldown** sau lần thay tier, không dùng số liệu nhiễu ngay trong lúc shader/asset đang chuyển.
- Không đổi tier giữa **cutscene quan trọng, ảnh chụp, tutorial hoặc hiệu ứng báo nguy**, trừ chính sách sản phẩm cho phép.
- Tôn trọng lựa chọn người chơi: **manual tier lock** hoặc tùy chọn Auto. Không tự nâng lên High khiến máy quá nóng, hao pin hoặc vi phạm chế độ tiết kiệm điện của người dùng.

### 9.2. C# mẫu: gate ra quyết định, không tự giả vờ có GPU time

Lớp dưới đây **không lấy `Time.deltaTime` làm GPU ms**. Nó nhận GPU p95 đã đo từ **một hệ telemetry riêng** và cờ xác thực mẫu. Mỗi lần gọi giả định đại diện **một cửa sổ đo đã hoàn thành** (ví dụ 5 giây), không gọi từ mỗi `Update`.

Tạo file **`GpuTierDecisionGate.cs`**:

```csharp
using UnityEngine;

public sealed class GpuTierDecisionGate
{
    private const int BadWindowsRequired = 3;
    private const int GoodWindowsRequired = 8;
    private const float CooldownSeconds = 20f;

    private int consecutiveBad;
    private int consecutiveGood;
    private float lastSwitchRealtime =
        float.NegativeInfinity;

    // Trả về index được đề xuất. Nếu không đủ điều kiện,
    // giữ nguyên currentTier.
    public int Recommend(
        int currentTier,
        int maximumTier,
        float gpuP95Ms,
        float frameBudgetMs,
        bool validGpuBoundSample,
        float realtimeSeconds)
    {
        if (!validGpuBoundSample
            || float.IsNaN(gpuP95Ms)
            || float.IsInfinity(gpuP95Ms)
            || gpuP95Ms <= 0f
            || frameBudgetMs <= 0f
            || currentTier < 0
            || maximumTier < 0)
        {
            consecutiveBad = 0;
            consecutiveGood = 0;
            return currentTier;
        }

        if (realtimeSeconds - lastSwitchRealtime
            < CooldownSeconds)
            return currentTier;

        // Giả định sản phẩm muốn GPU p95 có headroom.
        // Thay ngưỡng sau khi đo target device.
        if (gpuP95Ms > frameBudgetMs * 0.90f)
        {
            consecutiveBad++;
            consecutiveGood = 0;
            if (consecutiveBad >= BadWindowsRequired
                && currentTier > 0)
                return currentTier - 1;
        }
        else if (gpuP95Ms < frameBudgetMs * 0.60f)
        {
            consecutiveGood++;
            consecutiveBad = 0;
            if (consecutiveGood >= GoodWindowsRequired
                && currentTier < maximumTier)
                return currentTier + 1;
        }
        else
        {
            consecutiveBad = 0;
            consecutiveGood = 0;
        }

        return currentTier;
    }

    public void ConfirmApplied(float realtimeSeconds)
    {
        // Chỉ gọi sau khi TryApplyTier thành công.
        lastSwitchRealtime = realtimeSeconds;
        consecutiveBad = 0;
        consecutiveGood = 0;
    }
}
```

**Ví dụ ghép logic, không phải lớp tự thu GPU metrics:**

```csharp
// Gọi một lần khi hệ đo GPU kết thúc cửa sổ hợp lệ.
int proposed = gate.Recommend(
    controller.CurrentTierIndex,
    controller.MaxTierIndex,
    gpuP95Milliseconds,
    targetFrameBudgetMilliseconds,
    gpuBottleneckConfirmed,
    Time.realtimeSinceStartup);

if (proposed != controller.CurrentTierIndex
    && controller.TryApplyTier(proposed))
{
    gate.ConfirmApplied(Time.realtimeSinceStartup);
}
```

**Giới hạn:** snippet gọi `gate`/`controller` và số liệu do hệ bao ngoài cung cấp; nó không tự biên dịch thành một component đo GPU hoàn chỉnh nếu chưa có **telemetry owner**. `validGpuBoundSample` phải do công cụ đo thực sự quyết định, không đặt `true` tùy tiện. Sau đổi tier, cần loại khoảng đo chuyển trạng thái khỏi cửa sổ đánh giá tiếp theo.

### 9.3. Vì sao ngưỡng tăng và giảm khác nhau?

Giả sử target 60 FPS, budget 16,67 ms:

- Ngưỡng hạ tier ở ví dụ là **0,9 × 16,67 ≈ 15,00 ms GPU p95**, trong **3 cửa sổ liên tiếp**.
- Ngưỡng nâng tier là **0,6 × 16,67 ≈ 10,00 ms GPU p95**, trong **8 cửa sổ liên tiếp**.
- Sau đổi tier chờ ít nhất **20 giây** để cooldown, tùy config.

Hai ngưỡng tạo khoảng **hysteresis**: khi GPU p95 nằm giữa 10–15 ms, tier giữ nguyên. Điều này giảm oscillation, nhưng **không bảo đảm** chất lượng trải nghiệm: nếu người chơi vừa mở menu, scene chuyển hoặc CPU bị nghẽn, mẫu GPU có thể không đại diện cho gameplay. Thời lượng 5 giây/cửa sổ, 3/8 cửa sổ và cooldown 20 giây là ví dụ thử nghiệm; đo rồi chọn thông số phù hợp từng game.

**Không có GPU telemetry tin cậy?** Hãy dùng tier **manual/static**, đề xuất theo thiết bị và cho người chơi tự đổi. Một hệ auto dựa trên số liệu không đúng có thể làm hình ảnh liên tục thay đổi mà hiệu năng chẳng cải thiện.

## 10. Suy giảm hiệu ứng mà không làm sai gameplay và art direction

### 10.1. Thiết kế VFX thành phần “bắt buộc” và “tùy chọn”

Một VFX tốt cho nhiều tier không chỉ có một preset High rồi tắt toàn bộ trên Low. Với mỗi effect, tạo **effect budget sheet**:

| Thuộc tính | Ví dụ đòn đánh diện rộng | Hợp đồng phải giữ |
| --- | --- | --- |
| **Gameplay signal** | Vòng đỏ cảnh báo trước 0,8 s. | Vị trí/bán kính/thời lượng rõ ràng trên mọi tier. |
| **Core visual** | Tia sáng ngắn tại tâm va chạm. | Người chơi biết đã kích hoạt hiệu ứng. |
| **Optional visual** | Khói nhiều lớp và debris. | Có thể giảm hoặc tắt, không ảnh hưởng hit detection. |
| **Audio feedback** | Âm báo nổ và tiếng warning. | Quản lý qua audio settings riêng, không đồng nhất với GPU tier. |
| **Visual fallback** | Một decal/mesh ring đơn giản thay cho particle ring phức tạp. | Giữ đường kính, thời lượng và độ tương phản. |

Các phiên bản có thể dùng **prefab variant** hoặc child GameObjects để duy trì cùng gameplay core. Tuy nhiên, đổi variant lúc đang diễn hoạt có thể gây pop, reset ParticleSystem hoặc gọi lại `OnEnable`; phải quyết định thời điểm đổi (mở màn, checkpoint, sau khi hiệu ứng kết thúc) và có **state handoff** nếu cần.

### 10.2. Thứ tự suy giảm theo nhóm hiệu ứng

| Hiệu ứng High | Balanced | Low | Điều phải kiểm |
| --- | --- | --- | --- |
| Khói dày nhiều quad trong suốt | Ít quad hơn, kích thước vừa | Khói mỏng/flipbook đơn giản | Không che enemy silhouette; GPU overdraw giảm thật. |
| Mưa + vệt nước + bọt nhiều lớp | Mưa vừa, bớt splash nhỏ | Mưa trong nền, ít close-up splash | Bầu không khí còn nhận diện; không làm ẩn projectile. |
| Bóng đổ từ nhiều đèn phụ | Chỉ vài đèn có bóng | Bóng đèn chính hoặc blob/contact hint | Nhân vật vẫn đọc được vị trí trên nền. |
| AO/DOF/Motion Blur toàn màn | Chỉ effect cần cho phong cách | Tắt effect không thiết yếu | UI, độ rõ vật thể và cảm giác điều khiển. |
| Projectile trail nhiều hạt | Giảm hạt, giữ đường bay | Mesh/line đơn giản | Không được mất hướng và thời gian cảnh báo. |
| Explosion nhiều sparks | Bớt sparks tùy chọn | Core flash + Danger Ring | Không đổi hit area/damage timing. |

**Không quyết định chỉ theo số ParticleSystem.** Một quad trong suốt rất lớn có thể tốn nhiều GPU pixel work hơn hàng chục hạt nhỏ; một shader đặc biệt có thể tiêu tốn nhiều bandwidth/shader time dù số hạt thấp. Đo pass **trước/sau** từng cấu hình.

### 10.3. Shader variants và chất lượng khi chuyển tier

Tạo nhiều variant vật liệu/shader hoặc bật/tắt keyword theo tier có thể làm tăng **build size, shader compilation/warm-up, memory** và gây hitch khi lần đầu effect hiện ra. Vì vậy:

1. Xác định liệu các tier thực sự cần **hai shader paths** hay chỉ giảm số particle/resolution/pass.
2. Đảm bảo những shader variants cần thiết được đưa vào build và warm-up theo quy trình phù hợp.
3. Đo **cold run** lần đầu chuyển tier/effect và **warm run**; một mức GPU time đẹp sau warm-up vẫn có thể giật lúc gameplay.
4. Với Addressables hoặc asset chất lượng riêng, tính cả download/load/decode và peak memory nếu hai phiên bản cùng tồn tại trong quá trình chuyển.
5. Không dùng thay shader trong gameplay critical khi chưa có chuyển trạng thái an toàn.

## 11. Khởi tạo, lưu thiết lập và vòng đời thay đổi tier

### 11.1. Chọn tier mặc định

Một màn hình Graphics Settings nên có:

- **Auto/Recommended** hoặc lựa chọn mặc định theo thiết bị, *không tuyên bố dò GPU chỉ từ tên model*.
- **Low/Balanced/High** có mô tả những gì bị giảm.
- Tùy chọn **Restore Defaults**, kiểm tra bằng screenshot trước/sau nếu hữu ích.
- Hướng dẫn khi thay tier cần reload một phần render settings/scene, nếu pipeline version hoặc texture budget không thể đổi tức thì.

Một chính sách khởi tạo hợp lý:

```text
Khởi động game
      |
Đọc cấu hình người chơi (nếu đã lưu)
      |
      +--- Có tier/override hợp lệ? -> áp, validate target platform
      |
      +--- Không -> chọn tier đề xuất theo target + benchmark
      |
Khởi tạo graphics manager trước scene nặng
      |
Load scene, spawn VFX bằng factory có biết tier
      |
Màn Settings cho phép đổi, lưu khi người chơi xác nhận
```

Lưu **tier ID ổn định** như `low`/`balanced`/`high` chứ không chỉ số thứ tự `0/1/2`, vì mảng tier hoặc Project Quality levels có thể được sắp xếp lại. Nếu game hỗ trợ đồ họa tùy chỉnh, lưu phiên bản cấu hình và giá trị override đã được xác minh. Dữ liệu này nhỏ có thể dùng `PlayerPrefs` hoặc settings service chung; kiểm tra field validity khi load và không cần ghi đĩa mỗi frame.

### 11.2. Không đổi tier khi chưa có quyền sở hữu rõ ràng

Một số hệ có thể muốn thay chất lượng:

- User Settings menu.
- Auto GPU adaptation.
- Low-power mode hoặc battery/thermal policy của platform.
- Photo mode/cutscene/photo capture.
- Accessibility mode cần độ rõ nhất định.

Nếu cả năm hệ đều gọi `SetQualityLevel` hoặc ghi VFX emission không có thứ tự, game sẽ liên tục thay cài đặt. Hãy có **một Graphics Settings owner** với luật ưu tiên. Ví dụ:

1. **Platform safety** (mức tối đa được hỗ trợ, tránh OOM) là ràng buộc không được vượt.
2. **Accessibility và gameplay readability** là những điều kiện tối thiểu của hình ảnh.
3. **User manual lock** ngăn auto nâng/hạ tùy ý, trừ những ràng buộc an toàn đã công bố.
4. **Auto adaptation** chỉ hoạt động khi bật Auto và số liệu GPU hợp lệ.
5. **Photo mode** có quyền chuyển chế độ ngắn hạn khi người chơi chủ động yêu cầu, sau đó khôi phục settings trước đó.

Với điện thoại bị giới hạn bởi **thermal throttling**, hạ tier có thể là một cách giảm áp lực GPU nhưng không thay thế chính sách frame cap/power của sản phẩm. Việc đặt game luôn 60 FPS bằng giảm texture cực mạnh có thể còn tốn điện hơn chế độ 30 FPS ổn định; phải đo năng lượng, nhiệt và trải nghiệm.

### 11.3. Chuyển tier trong cảnh đang chạy

Các thay đổi chất lượng **không nhất thiết miễn phí tức thời**: đổi pipeline asset, tạo lại render targets, cache render features hoặc phân bổ lại texture có thể tạo hitch/flash. Quy trình:

1. Đánh dấu yêu cầu chuyển và từ chối yêu cầu trùng/tới dồn trong một frame.
2. Nếu có thể, chuyển ở **menu, loading screen, checkpoint hoặc sau hiệu ứng nổ**.
3. Áp các cài đặt có thể đổi runtime, ghi tier cuối được áp thực tế.
4. Chờ vài frame/cửa sổ ổn định rồi mới thu GPU số liệu mới; đừng lấy chính frame chuyển làm baseline.
5. Xác nhận VFX gameplay còn hiện và không có shader compilation/pink materials.
6. Nếu áp thất bại (chẳng hạn quality level không có), không ghi settings đã áp và có chính sách fallback hiển thị rõ.

**Không xóa/move file asset hoặc chỉnh .meta trong player** để chuyển tier; những thay đổi đó thuộc quy trình import/build, không phải runtime settings.

## 12. Đo và chấp nhận từng tier trên thiết bị đích

### 12.1. Định nghĩa bốn cảnh thử đại diện

| Cảnh | Mục đích | Điều cần giữ cố định |
| --- | --- | --- |
| **Forest traversal** | Foliage, shadows, texture streaming khi di chuyển. | Camera route, tốc độ, số đối tượng và thời tiết. |
| **Combat smoke** | Transparent overdraw, explosion, post FX và nhiều lights. | Số địch, số vụ nổ, tầm nhìn camera. |
| **Town at night** | Đèn realtime, shadows, emissive materials và post-processing. | Ánh sáng, vị trí, số NPC. |
| **Scene transition** | Shader warm-up, material/texture load, peak memory và switching hitch. | Thứ tự scenes, cold/warm cache và data đã nạp. |

Một tier được coi là đạt khi **cả cảnh bình thường và cảnh xấu có thể chấp nhận được**. Không chỉ đo đứng yên trong scene ít hiệu ứng, hoặc chỉ so Frame Debugger draw calls.

### 12.2. Quy trình profiler có thể tái hiện

1. Ghi Unity Editor/URP/HDRP version, target platform, graphics API, GPU/CPU/RAM, refresh rate, độ phân giải, VSync/cap và build mode.
2. Dùng **Development Build + Profiler** để xác định pass/thread nghi vấn; kiểm lại bằng **player build gần cấu hình release**, vì instrumentation làm tăng overhead.
3. Mỗi tier chạy **cùng tuyến camera, thời lượng, enemy/VFX sequence và scene**. Tách lượt cold/warm để không lẫn shader/asset loading.
4. Đo GPU frame time từ Profiler/platform GPU tools **khi hỗ trợ**; chụp CPU Timeline/Render Thread để xác nhận có GPU-bound.
5. Ghi GPU p50/p95/p99, frame time p95/p99, memory/peak và số lần render/hitch vượt mục tiêu.
6. Chụp ảnh cùng frame camera để kiểm **visual fidelity**, VFX cues, alpha, silhouette, HUD text và accessibility.
7. Trên mobile, chạy đủ lâu để thấy **nhiệt và thermal throttling**, so đầu/giữa/cuối lượt; theo dõi background apps và pin hợp lý.
8. Đổi **một yếu tố** trong thí nghiệm A/B (ví dụ tắt AO nhưng giữ render scale và VFX), ghi số liệu và kết luận; sau đó kiểm lại **tier hoàn chỉnh** vì tác động từng yếu tố có thể tương tác.

### 12.3. Không cộng kết quả của các thí nghiệm độc lập

Ví dụ các phép thử riêng ở cùng một scene:

| Thí nghiệm riêng | GPU p95 trước | GPU p95 sau | Nhận xét có thể rút ra |
| --- | ---: | ---: | --- |
| Tắt smoke phụ, giữ mọi thứ khác | 25 ms | 20 ms | Smoke là ứng viên đáng tối ưu. |
| Hạ shadow distance, giữ mọi thứ khác | 25 ms | 22 ms | Shadows cũng có chi phí đo được. |
| Hạ render scale, giữ mọi thứ khác | 25 ms | 18 ms | Pixel workload có đóng góp đáng kể. |

**Không tự tính “25−5−3−7 = 10 ms”** làm thời gian sau khi kết hợp cả ba: các thay đổi tác động qua các pass, memory và scheduling khác nhau, có thể tương tác. Muốn biết tier Low đã kết hợp thực sự đạt bao nhiêu, phải **chạy tier Low và đo lại**.

### 12.4. GPU thời gian tốt nhưng người chơi thấy giật

Nếu GPU p95 9 ms ở target 60 FPS nhưng total frame p99 55 ms, hãy xem:

- CPU main/render/worker spike (AI, physics, UI layout).
- GC collection hoặc cấp phát khi prefab spawn.
- Shader compilation, resource loading/texture upload bất thường.
- Scene activation, network/synchronization hoặc frame pacing/VSync.

Hạ tier tiếp khi GPU đã nhanh có thể làm hình ảnh xấu đi mà không chữa p99. Đây là lý do **thu thập cả CPU và frame time** là phần bắt buộc của kiểm chứng GPU quality tiers.

## 13. Bảng kiểm thử chức năng, hình ảnh và hiệu năng

| Thử nghiệm | Điều kiện | Tiêu chí đạt |
| --- | --- | --- |
| **Khởi động lần đầu** | Chưa có user settings. | Áp tier mặc định hợp lệ trước khi cảnh nặng hiển thị. |
| **Tên Quality Level sai** | Profile ghi `Balnaced`. | Báo lỗi; không ghi trạng thái tier mới đã áp. |
| **Chuyển High → Low → High** | VFX emission scale thay đổi nhiều lần. | Về đúng baseline; không nhân dồn 0,45×0,45. |
| **Particle bursts** | VFX có burst + trail/sub-emitter. | Không coi giảm rateOverTime là đã giảm toàn bộ chi phí. |
| **Prefab explosion** | Low tắt smoke/debris. | DangerRing, damage, timing và audio cue vẫn đúng. |
| **Đèn trang trí** | Low tắt optional lights. | Mục tiêu, lối đi và tương phản vẫn đọc được. |
| **Post-processing** | Tắt AO/DOF/Bloom theo tier. | Không tắt exposure/color correction thiết yếu. |
| **URP assets** | Chuyển cả ba Quality Levels. | Active asset, render scale/shadow thực tế đúng setting. |
| **HUD ở render scale thấp** | Dùng Android màn hình nhỏ. | Text/reticle/focus không bị nhòe hoặc khó nhìn. |
| **Shader/pink material** | Cold run lần đầu bật effect của High. | Không missing shader/variant hoặc hitch vượt ngưỡng. |
| **GC/CPU spike khi đổi tier** | Đổi giữa combat/scene transition. | Có chiến lược hoãn; không phát hành nếu gây lỗi gameplay. |
| **GPU-bound xác minh** | CPU thấp, GPU time cao trong smoke scene. | Giảm tier làm GPU ms giảm; CPU metrics được theo dõi. |
| **CPU-bound case** | Physics/AI chiếm Main Thread. | Không tự đổi GPU tier chỉ vì FPS thấp. |
| **Không hỗ trợ GPU timing** | Thiết bị/graphics API không cung cấp metric. | Auto không hoạt động sai; manual tier vẫn dùng được. |
| **Hysteresis** | GPU p95 dao động sát ngưỡng. | Không đổi tier liên tục; cooldown đúng thời gian. |
| **User manual lock** | Người chơi chọn Balanced cố định. | Auto không tự nâng/hạ ngoài chính sách đã công bố. |
| **Thermal throttling** | Android chạy 15 phút ở cảnh nặng. | Không vượt ngân sách/nhiệt theo ngưỡng sản phẩm; hành vi degrade hợp lý. |
| **Memory peak** | Đổi asset/tier trong cùng scene. | Không giữ vô hạn hai bộ textures/shaders/VFX; tránh OS kill. |
| **Scene unload/pooling** | Spawn VFX mới rồi đổi scene. | VFX mới theo tier, không có owner trùng/tiếp tục thay object đã destroy. |
| **PC và Android build** | Render API/device khác nhau. | Tier thực sự tồn tại/đúng mapping trên từng platform. |

**Đánh giá màn hình thực tế là một phần của bài test, không phải bước trang trí.** Nếu Low đạt 30 FPS nhưng mất vòng cảnh báo sát thương, đó là **fail chức năng**. Nếu High đẹp và GPU p50 đạt nhưng p99 drop vì shader warm-up, đó cũng chưa đạt trải nghiệm mục tiêu.

## 14. Những lỗi thường gặp khi làm Quality Tier

| Triệu chứng | Nguyên nhân khả dĩ | Cách chẩn đoán/sửa |
| --- | --- | --- |
| Chọn Low nhưng GPU time không đổi | Quality Level không trỏ đúng URP asset, VFX không được áp, game CPU-bound. | Kiểm active RP asset, scene toggles, CPU/GPU timings. |
| Render scale đổi mà hình không đổi | Pipeline/camera không dùng cài đặt đó hoặc đang bị cơ chế khác override. | Kiểm active renderer, dynamic resolution, camera và screenshot. |
| Low vẫn quá nặng vì khói | Giảm count nhưng quad/shader trong suốt vẫn che diện tích lớn. | Đo overdraw, size/screen coverage, VFX variant thấp hơn. |
| Shadow ít hơn nhưng scene khó đọc | Tắt toàn bộ shadow/hint thay vì giảm chi phí có chọn lọc. | Giữ blob/contact hint hoặc ánh sáng cơ bản, visual QA. |
| VFX nhỏ dần mỗi lần đổi tier | Nhân multiplier lên giá trị đang sửa thay vì baseline. | Cache giá trị gốc, tính `base×scale` mỗi lần. |
| Đổi tier làm mất sát thương | Tắt GameObject chứa collider/damage logic. | Tách gameplay core khỏi OptionalVisuals; kiểm prefab hierarchy. |
| Low bị mờ chữ HUD | UI/render scale/Canvas hoặc upscale không phù hợp. | Test Canvas mode, text rendering và độ phân giải thiết bị. |
| Low không giảm GPU memory | Tier chỉ tắt GameObject/Renderer; textures vẫn được load/retain. | Memory snapshot, streaming/mip policy, release asset handles. |
| Chuyển tier gây hitch | Tạo pipeline buffers mới, shader variants compile, VFX restart. | Đổi tại checkpoint/menu, warm-up có kiểm chứng, đo cold/warm. |
| Auto liên tục Low ↔ High | Không có hysteresis/cooldown hoặc GPU metric nhiễu. | Dùng nhiều cửa sổ, ngưỡng khác nhau, hold sau switch. |
| FPS giảm do CPU nhưng auto hạ tier | Đọc `Time.deltaTime` làm GPU time. | Bắt GPU-bound confirmation; fallback manual khi thiếu metrics. |
| Android High bị nóng sau vài phút | Thermal throttling/power budget không phù hợp. | Test dài, chọn target FPS/tier hợp lý; không chỉ đo 30 giây. |
| Sprite/VFX trên High không hiển thị | Shader variant stripped, asset chưa load, renderer feature chưa bật. | Cold build trace, shader/asset config và renderer feature settings. |
| QualitySettings đổi nhưng shadow không đổi | SRP asset sở hữu setting thay cho API Built-in. | Chỉnh URP/HDRP asset đúng tier, đối chiếu Editor version. |
| Prefab spawn sau khi chọn Low vẫn nhiều hạt | Manager chỉ cache VFX có sẵn lúc Awake. | Factory/subscriber áp tier cho prefab mới khi spawn. |
| Đổi scene làm tier bị reset | Mỗi scene có GraphicsManager khác, không có owner duy nhất. | Bootstrap một owner, lưu tier ID, quản lý lifecycle. |
| Tier Low làm thông tin nguy hiểm mờ | Quality budget đã tác động telegraph/hit feedback. | Đưa gameplay cues vào non-degradable set hoặc fallback rõ nét. |

## 15. Bài thực hành: chọn tier cho game Rainbound Citadel

**Bối cảnh giả định:** `Rainbound Citadel` là game hành động Unity 3D dùng **URP**, C# cho enemy và prefab, hệ ParticleSystem tạo khói/mưa, shadow của đèn chính và vài đèn trang trí, post-processing và một trận boss có **DangerRing** báo trước đòn nổ. Trò chơi phát hành **PC** (mục tiêu 60 FPS) và **Android** (mục tiêu 30 FPS). Đội đã tạo ba quality levels `Low`, `Balanced`, `High` cùng URP Pipeline Asset tương ứng và dùng một GraphicsTierController như bài học.

**Quy ước đo:** sáu hàng dữ liệu dưới đây là **sáu phép thử riêng trên các thiết bị/cấu hình xác định**, không được cộng kết quả GPU giữa PC và Android. Mỗi hàng là số liệu giả định thu từ **cùng tuyến camera của cảnh boss** trên chính nền tảng đó; các phép đo GPU timing đã được giả định hợp lệ để luyện phân tích. Các số memory là footprint ước lượng theo công cụ thử nghiệm, **không phải ngân sách chuẩn cho mọi máy**.

| Nền tảng/tier | GPU p95 | GPU p99 | CPU p95 | Graphics memory ước lượng |
| --- | ---: | ---: | ---: | ---: |
| **PC – High** | 22,0 ms | 29,0 ms | 10,5 ms | 1.260 MB |
| **PC – Balanced** | 12,8 ms | 16,1 ms | 10,3 ms | 1.090 MB |
| **PC – Low** | 9,2 ms | 12,7 ms | 10,2 ms | 980 MB |
| **Android – High** | 45,0 ms | 65,0 ms | 20,0 ms | 1.000 MB |
| **Android – Balanced** | 31,0 ms | 39,0 ms | 19,0 ms | 880 MB |
| **Android – Low** | 24,0 ms | 31,0 ms | 18,0 ms | 730 MB |

**Chính sách giả định của đội:**

- Ngân sách toàn frame là `1000/FPS`.
- Cảnh boss nên đạt **GPU p95 ≤ 80%** tổng ngân sách để có headroom.
- GPU p99 nên **không vượt** ngân sách toàn frame trong phép đo này.
- **DangerRing và core hit flash** luôn phải hiện; Low có thể tắt thick smoke/debris.
- Render scale: High `1,00`, Balanced `0,90`, Low `0,75`.
- Tự điều chỉnh chỉ bật khi có GPU p95 đáng tin cậy và người chơi chọn **Auto**.

### Yêu cầu

1. Tính ngân sách toàn frame cho PC 60 FPS và Android 30 FPS, sau đó tính ngưỡng GPU p95 **80% budget** của từng nền tảng.
2. Dựa vào **hai tiêu chí p95/p99** đã đặt, chọn một tier mặc định đáp ứng yêu cầu cho **PC** và một tier cho **Android**. Nêu rõ vì sao không chỉ chọn High theo thiết bị.
3. Tính mức giảm tuyệt đối và tương đối của GPU p95 từ **PC High → PC Balanced** và **Android Balanced → Android Low**. Không cộng hai phép thử thành một mức cải thiện chung.
4. Với render scale **1,00 → 0,75**, tính tỷ lệ pixel mục tiêu theo lý thuyết nếu scale theo cả hai chiều. Giải thích vì sao GPU ms không tự giảm bằng đúng tỷ lệ pixel đó.
5. Thiết kế cấu trúc prefab vụ nổ tách **GameplayHitArea/CoreFlash/DangerRing** khỏi **ThickSmoke/FlyingDebris** và mô tả chính sách bật/tắt theo Low/Balanced/High.
6. Nếu `QualitySettings.SetQualityLevel` đổi label nhưng GPU time không đổi, liệt kê ít nhất **bốn** việc cần kiểm tra về URP asset, hiệu ứng, active quality, GPU bottleneck và build.
7. Với `GpuTierDecisionGate` giả sử mỗi cửa sổ là **5 giây**, cần bao nhiêu cửa sổ liên tiếp và tối thiểu bao nhiêu giây để có đề xuất **hạ** hoặc **nâng** tier khi không có thay đổi trước đó? Cooldown tác động thế nào sau lần áp thành công?
8. Nếu một Android device không có **GPU timing đáng tin cậy** nhưng p99 frame time 55 ms, có nên bật tự động hạ tier chỉ dựa vào `Time.deltaTime` không? Đề xuất giải pháp sản phẩm an toàn.
9. Lập ít nhất **tám test** về chuyển tier, VFX gameplay cue, shader warm-up, Android thermal, memory, render scale, scene/pooling lifecycle, manual lock và GPU/CPU-bound.
10. Đề xuất một phép A/B chỉ đổi **một thành phần** (ví dụ tắt smoke phụ hoặc giảm shadow distance) để xác định chi phí thực của nó. Nêu chỉ số và tiêu chí không làm hỏng gameplay.

### Gợi ý tự đối chiếu

- PC 60 FPS: `1000/60 ≈ 16,67 ms`, headroom p95 80% là `≈13,33 ms`. Android 30 FPS: `1000/30≈33,33 ms`, ngưỡng p95 `≈26,67 ms`.
- **PC Balanced** đạt GPU p95 `12,8 ≤13,33 ms` và p99 `16,1 ≤16,67 ms`; PC High không đạt. **Android Low** đạt p95 `24 ≤26,67 ms` và p99 `31 ≤33,33 ms`; Android Balanced p95 `31 ms` *dưới ngân sách tổng 33,33 ms* nhưng **không đạt headroom** và p99 `39 ms` vượt budget. Không gọi Balanced là “không đạt 30 FPS ở mọi frame” nếu chỉ có các phân vị.
- PC High → Balanced: `22,0−12,8=9,2 ms`, giảm khoảng `9,2/22,0×100 ≈41,8%` theo GPU p95 của hai cấu hình PC. Android Balanced → Low: `31,0−24,0=7,0 ms`, giảm khoảng `7/31×100 ≈22,6%` theo GPU p95 Android.
- Render scale `0,75` cho diện tích `0,75²=0,5625`, tương đương **56,25% số pixel**, giảm lý thuyết **43,75% pixel**; GPU time phụ thuộc nhiều công việc khác không scale.
- Hit/damage và DangerRing là phần **không suy giảm**; chỉ smoke/debris/extra sparks có thể bỏ hoặc dùng bản nhẹ. Không tắt toàn `ExplosionRoot` nếu root sở hữu gameplay.
- Gate mẫu cần **3 cửa sổ xấu** để đề xuất hạ, tức khoảng **15 giây** nếu mỗi cửa sổ 5 giây; cần **8 cửa sổ tốt**, khoảng **40 giây** để đề xuất nâng. Sau khi thay tier thành công mới gọi `ConfirmApplied` và giữ **20 giây cooldown** trước những đánh giá chuyển tiếp tiếp theo.
- Nếu không có GPU telemetry đáng tin, chọn tier đề xuất theo device/benchmark, cho **manual settings** và báo hạn chế; `Time.deltaTime` không đủ để gán nguyên nhân GPU.
- Phép thử A/B phải giữ cùng device, camera, scene, VFX timing, pipeline và resolution; xem GPU p95/p99, frame time, CPU, memory, ảnh/video cùng frame và kết quả hit telegraph.

## 16. Checklist trước khi phát hành quality tiers

- [ ] Đã xác minh **GPU-bound** bằng số liệu GPU/CPU; không dùng FPS thấp làm bằng chứng duy nhất.
- [ ] Có **budget theo FPS**, frame time p95/p99 và headroom được đội định nghĩa rõ.
- [ ] Các tier Low/Balanced/High có **mục tiêu thiết bị**, cấu hình thực và số liệu chấp nhận được.
- [ ] Project Quality Settings và URP/HDRP Render Pipeline Asset **được liên kết đúng** theo từng tier.
- [ ] Các hiệu ứng được phân loại **gameplay-critical**, cần để đọc cảnh và chỉ trang trí; không tắt bừa cả prefab.
- [ ] Có fallback VFX nhẹ cho telegraph, projectile/impact và những tín hiệu quan trọng.
- [ ] Render scale, shadows, AO, bloom, transparents và texture/memory được thay **theo kết quả đo**, không theo mẹo chung.
- [ ] Không có hai owner độc lập ghi cùng một setting render scale, Volume effect hoặc VFX emission.
- [ ] Code điều chỉnh từ **baseline**, không nhân chồng multiplier khi chuyển tier nhiều lần.
- [ ] Scene/prefab/pool spawn mới nhận đúng tier hiện tại; không phụ thuộc việc quét toàn scene liên tục.
- [ ] Thay tier trong gameplay có quy tắc thời điểm, không gây shader compile/hitch, pop hoặc reset trạng thái critical.
- [ ] Nếu dùng Auto, có **GPU telemetry hợp lệ, hysteresis, cooldown, priority và manual lock**.
- [ ] Khi GPU metric không hỗ trợ, có fallback **manual/static**, không tự gán CPU spike là GPU overload.
- [ ] Cài đặt người chơi được lưu bằng stable tier ID, kiểm version và khôi phục đúng khi đổi scene/khởi động.
- [ ] Đã thử đồng bộ High↔Low, invalid profile, cold start, shader variants và user overrides.
- [ ] Đã so **GPU p95/p99, CPU Main/Render, graphics memory/peak, frame pacing** và visual quality.
- [ ] Đã kiểm tra HDR/alpha/normal, HUD text, enemy silhouette, telegraph và accessibility trên màn hình đích.
- [ ] Đã chạy thử **PC/Android player builds** với nhiều scene, sau khi thiết bị đủ nóng để bộc lộ throttling.
- [ ] Có A/B report, ảnh chụp/traces, tiêu chí pass và phương án rollback nếu một tier làm giảm chất lượng gameplay.

**Ghi nhớ:** Quality tier là **một hợp đồng giữa hiệu năng, hình ảnh và gameplay**. Hãy đo đúng GPU bottleneck, xác định hiệu ứng nào được phép suy giảm, dùng những render pipeline settings đúng ownership và thiết kế một đường chuyển High → Balanced → Low có thể kiểm chứng. Hạ GPU ms chỉ có giá trị khi **frame time ổn định và các tín hiệu gameplay vẫn rõ**, đặc biệt trên thiết bị đích.

## Tài liệu tham khảo chính thức

- [Unity Manual — Quality Settings](https://docs.unity3d.com/Manual/class-QualitySettings.html): quality levels và cấu hình chất lượng cho platform.
- [Unity Scripting API — QualitySettings.SetQualityLevel](https://docs.unity3d.com/ScriptReference/QualitySettings.SetQualityLevel.html): đổi level lúc runtime và chi phí thay đổi.
- [Unity Scripting API — QualitySettings.names](https://docs.unity3d.com/ScriptReference/QualitySettings-names.html): lấy danh sách tên quality levels.
- [Unity URP — Universal Render Pipeline Asset](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/universalrp-asset.html): render scale, MSAA, shadows và thông số pipeline theo package.
- [Unity URP — Graphics quality in URP](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/quality-settings.html): quan hệ quality settings và assets theo cấu hình URP.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo frame CPU/GPU/memory và lấy capture.
- [Unity Manual — GPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerGPU.html): GPU time và giới hạn theo nền tảng.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): phân tích draw calls, passes và state.
- [Unity Manual — Memory Profiler](https://docs.unity3d.com/Manual/ProfilerMemory.html): footprint và các vùng bộ nhớ.
- [Unity Scripting API — ParticleSystem.EmissionModule.rateOverTimeMultiplier](https://docs.unity3d.com/ScriptReference/ParticleSystem.EmissionModule-rateOverTimeMultiplier.html): chỉnh lượng phát hạt theo thời gian.
- [Unity Scripting API — ParticleSystem.MainModule.maxParticles](https://docs.unity3d.com/ScriptReference/ParticleSystem.MainModule-maxParticles.html): giới hạn hạt của ParticleSystem.
- [Unity Scripting API — ScalableBufferManager](https://docs.unity3d.com/ScriptReference/ScalableBufferManager.html): API liên quan dynamic-resolution scaling khi được pipeline/platform hỗ trợ.
- [Unity Scripting API — Application.targetFrameRate](https://docs.unity3d.com/ScriptReference/Application-targetFrameRate.html): cấu hình FPS mục tiêu theo platform.
- [Unity Manual — Optimizing graphics performance](https://docs.unity3d.com/Manual/OptimizingGraphicsPerformance.html): hướng dẫn xác định và tối ưu chi phí đồ họa.

> **Lưu ý phiên bản:** API Quality Settings, Render Pipeline Asset, renderer features, GPU timing và dynamic resolution khác nhau theo **Unity Editor, URP/HDRP package, graphics API và thiết bị**. Khi triển khai thực tế, dùng tài liệu đúng phiên bản dự án, kiểm cấu hình quality level/asset đang active và đo bằng player build trên PC/Android hoặc nền tảng phát hành.
