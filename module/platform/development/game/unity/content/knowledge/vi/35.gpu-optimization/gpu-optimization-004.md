# Giảm overdraw từ transparency, particle và UI trong Unity

## 1. Khi nhiều lớp hình ảnh cùng vẽ lên một pixel

Một trận đánh trong Unity có sàn đá, hai lớp khói, hiệu ứng lửa, vòng cảnh báo boss và giao diện HUD. Trên màn hình điện thoại, phần lớn GameObject chỉ có vài polygon; **GPU vẫn có thể phải tính fragment shader nhiều lần cho cùng pixel** vì các lớp trong suốt chồng nhau. FPS giảm rõ khi người chơi tiến sát đám khói dù số lượng NPC không thay đổi.

Trong chương **Tối ưu GPU** của module **GAME_UNITY**, bài này tập trung vào chi phí **overdraw** do vật liệu transparent, Particle System/Visual Effect Graph và UI. Kiến thức kết nối trực tiếp với thiết kế scene, GameObject/prefab, Shader Graph/URP, UI, C# và MonoBehaviour, quản lý tài nguyên và **đo trên thiết bị đích**.

Sau bài học, bạn có thể:

- Giải thích overdraw, fill-rate, fragment cost và vì sao **ít draw call không đồng nghĩa ít overdraw**.
- Chọn **Opaque / Alpha Clipping / Transparent** theo nhu cầu hình ảnh và hành vi depth.
- Giới hạn số hạt, **diện tích phủ màn hình**, lifetime và số hệ VFX đang phát.
- Giảm các lớp UI trang trí chồng lên HUD mà vẫn giữ **thông tin gameplay thiết yếu**.
- Sử dụng **URP Rendering Debugger → Overdraw**, Frame Debugger và GPU Profiler để xác minh giả thuyết.
- Thực hành hai script C# dùng ngân sách Particle System và bật/tắt lớp UI trang trí, rồi thiết kế phép đo A/B và regression.

**Phạm vi:** Ví dụ ưu tiên **Unity 6 + Universal Render Pipeline (URP)**. Tên menu/debug option có thể thay đổi giữa các phiên bản URP; một số chế độ debug và GPU timestamp **không có trên mọi thiết bị**. Mọi con số benchmark được ghi rõ là giả định, không phải kết quả đo từ một GPU thực.

## 2. Overdraw là gì và vì sao ảnh hưởng GPU?

**Overdraw** xảy ra khi nhiều lần vẽ tác động tới **cùng vùng pixel** trong quá trình tạo một frame. Một bề mặt Opaque ở gần thường có thể chặn nội dung xa nhờ **depth testing/depth writing** và các tối ưu của GPU. Ngược lại, nhiều vật liệu **alpha blended** cần đọc và phối trộn màu theo thứ tự; chúng thường không ghi depth theo cách vật liệu opaque làm nên các lớp phía sau vẫn có thể được shade.

```text
Camera nhìn vào vùng trung tâm:

Lớp 1: Environment Opaque  ────► depth/color
Lớp 2: Smoke Transparent   ────► blend tại pixel P
Lớp 3: Smoke Transparent   ────► blend tại pixel P lần nữa
Lớp 4: Fire Additive       ────► cộng màu tại pixel P
Lớp 5: HUD tinted panel    ────► blend tại pixel P

Pixel P có thể bị xử lý bởi nhiều fragment trong cùng frame.
```

### 2.1. Mô hình chi phí đơn giản

Để **ước lượng mức độ chồng lớp**, có thể dùng:

\[
\text{fragment work tương đối} \;\propto\;
\sum_{i=1}^{N}
(\text{số pixel được lớp }i\text{ phủ})
\times
(\text{chi phí fragment shader}_i).
\]

Đây là mô hình **định hướng**, không phải phép đo GPU chính xác: GPU có depth/stencil/early-Z, tile-based rendering, batching, MSAA, blending, texture cache và nhiều tối ưu riêng. Một quad có nhiều phần alpha bằng 0 vẫn có thể gây công việc shader/blend tùy shader và quy trình culling. Không thể suy “một layer = một mức GPU time cố định”.

Giả sử màn hình **1920 × 1080 = 2.073.600 pixel**. Bốn quad trong suốt cùng phủ **40% màn hình**, chồng đúng một vùng:

- Mỗi quad có footprint xấp xỉ **829.440 pixel**.
- Bốn quad tạo tối đa khoảng **3.317.760 fragment covers** theo mô hình hình học thô, tương đương **1,6 lượt phủ toàn màn hình**.
- Một pixel trong vùng chồng có thể bị shade/blend **bốn lần** chỉ từ bốn quad đó, **chưa kể nền, HUD và post-process**.

Nếu giữ bốn hạt nhưng giảm footprint mỗi hạt từ **40% xuống 10%**, tổng covers theo mô hình giảm từ **1,6 xuống 0,4 lượt phủ toàn màn hình** — giảm **75% diện tích phủ**, **không bảo đảm GPU time giảm 75%**. Fragment shader, thứ tự vẽ, độ phân giải, GPU và những bottleneck khác vẫn quyết định thời gian thật.

### 2.2. Ba con số dễ bị nhầm

| Chỉ số | Đo gì? | Có thay thế được overdraw? |
| --- | --- | --- |
| **Draw calls / batches** | Số lệnh/nhóm công việc được submit | **Không**: một draw call phủ toàn màn hình nhiều lần vẫn có thể tốn GPU |
| **Triangles/vertices** | Chi phí hình học, vertex processing | **Không**: một billboard hai triangle có thể phủ hàng triệu pixel |
| **Fragment/pixel workload** | Mức phủ, shader và blending trên pixel | Gần trực tiếp hơn, nhưng cần debug và GPU timing |

**Dấu hiệu thường gặp của fill-rate pressure:** nhìn gần một khối khói làm GPU time tăng; giảm độ phân giải render hoặc footprint VFX làm GPU time giảm rõ, trong khi CPU time gần như không đổi. Đây chỉ là **dấu hiệu**, phải đối chiếu Profiler/Frame Debugger trước khi kết luận.

## 3. Opaque, Alpha Clipping và Transparent: chọn theo nhu cầu

Trong **URP Lit/Unlit hoặc Shader Graph**, nhóm Surface Type/Alpha Clipping quyết định cách bề mặt được vẽ. Không nên chọn `Transparent` cho mọi texture có kênh alpha.

| Chế độ | Hành vi chính | Ưu điểm | Trường hợp |
| --- | --- | --- | --- |
| **Opaque** | Surface không pha alpha với nền; depth write thường bật theo pipeline | GPU có thêm cơ hội culling/depth tối ưu | Tường, sàn, vỏ xe kín, nền UI đặc |
| **Opaque + Alpha Clipping** | Pixel dưới threshold bị loại, pixel còn lại đặc | Viền cắt rành mạch, tránh nhiều lớp alpha blend | Lá cây, hàng rào lưới, biển hiệu cắt hình |
| **Transparent / Alpha Blend** | Phối màu bề mặt với màu đã có; thường `ZWrite Off` | Chuyển tiếp alpha mượt | Khói, kính, ánh sáng mềm, UI bán trong suốt |
| **Additive** | Cộng sáng vào nền theo phép blend | Phù hợp tia lửa, năng lượng sáng | Spark, fire glow, magic trail |

### 3.1. Những điều không nên khẳng định tuyệt đối

- **Alpha clipping không miễn phí.** GPU vẫn cần thực thi các thao tác để xác định fragment nào bị cắt; cảnh nhiều lớp foliage dày vẫn có overdraw và alpha-test/shader cost. Đường tối ưu depth/early-Z phụ thuộc shader và GPU.
- **Opaque không có nghĩa mọi fragment phía sau đều không tốn chi phí**: thứ tự vẽ và kiến trúc GPU ảnh hưởng khả năng reject sớm.
- **Alpha = 0 không bảo đảm “GPU không làm gì”.** Transparent quad rất lớn với texture rỗng không nhất thiết tránh được rasterization/shading. Nếu không cần hiển thị, **đừng submit lớp đó**.
- **Dùng clip cho khói mềm là sai hình ảnh**: alpha clipping tạo ranh giới cứng, có thể flicker/alias ở mép; có thể cần transparent hoặc kỹ thuật thay thế có đánh đổi riêng.
- **Dither/alpha-to-coverage** có thể giúp một số loại foliage, nhưng phụ thuộc shader, MSAA và nền tảng. Phải xác minh với URP/thiết bị đích thay vì mặc định luôn tốt hơn.

### 3.2. Kiểm tra ZTest, ZWrite và render queue

Vật liệu transparent thường được render **sau opaque**, sắp xếp tương đối theo khoảng cách và `Render Queue`. `ZTest` kiểm tra độ sâu; `ZWrite` quyết định có cập nhật depth buffer hay không.

- **Đổi Render Queue chỉ để đưa khói lên trước** không làm giảm overdraw và có thể gây lỗi sắp thứ tự với hiệu ứng khác.
- **Bật `ZWrite On` một cách tùy tiện cho transparent** có thể che sai các lớp transparent phía sau.
- Dùng một surface Opaque cho vật liệu đáng ra là Opaque thường đáng thử **trước khi** viết shader depth trick phức tạp.
- Nhiều render passes, refraction/distortion, soft particles đọc depth và shader nhiều texture có thể đắt hơn một lớp Unlit đơn giản dù footprint tương tự.

Khi thay shader blend mode, phải kiểm tra **độ rõ gameplay, chất lượng mép hình, shadow và sorting** trên camera thật.

## 4. Cách tìm vùng overdraw trong URP

Đừng tối ưu từ số lượng Particle System trong Hierarchy. Hãy **nhìn vùng GPU phải xử lý nhiều lớp** và kiểm tra frame time trên thiết bị.

### 4.1. URP Rendering Debugger

Trong Unity 6:

1. Mở scene ở góc camera gameplay tiêu biểu.
2. Chọn **Window → Analysis → Rendering Debugger** (tên menu theo phiên bản).
3. Tìm nhóm **Rendering → Overdraw** hoặc debug view Overdraw trong bản URP đang dùng.
4. Nếu có lựa chọn **Opaque / Transparent / All**, so vùng chỉ có transparent với tổng scene.
5. Chụp ảnh **cùng camera, cùng độ phân giải, cùng số particle đang sống** trước/sau thay đổi.
6. Kiểm tra tiếp trong **Frame Debugger** để thấy các draw events/pass tương ứng.

Debug view làm sáng/tô màu theo mức vẽ chồng để giúp **định vị** điểm nóng, nhưng **màu trên view không chuyển trực tiếp thành ms GPU**. Hãy dùng Profiler/GPU debugger để đo, và so hình ảnh bình thường để chắc chắn không mất tín hiệu chiến đấu.

**Lưu ý khi chạy trên thiết bị:** URP Rendering Debugger runtime có thể mở trong **Development Build**; để dùng đầy đủ debug modes, một số phiên bản cần tắt **Strip Debug Variants** tại **Project Settings → Graphics → URP Global Settings** cho bản điều tra. Đây **không phải** tùy chọn nên giữ mặc định trong Release vì tăng shader variants/build cost. UI Toolkit và uGUI dạng Screen Space - Overlay có thể thuộc pha render không được overdraw overlay của camera biểu diễn đầy đủ; khi nghi ngờ, dùng **so sánh bật/tắt riêng UI, Frame Debugger hoặc GPU capture phù hợp nền tảng**.

### 4.2. Frame Debugger và GPU Profiler

| Công cụ | Đặt câu hỏi | Cần cẩn trọng |
| --- | --- | --- |
| **URP Rendering Debugger → Overdraw** | Vùng nào bị render nhiều lớp, lớp opaque/transparent nào? | Chủ yếu phục vụ quan sát, không phải benchmark GPU time |
| **Frame Debugger** | Draw event nào, material nào, pass nào xuất hiện trong frame? | Số draw call ≠ số pixel; Editor có thể khác player |
| **Unity Profiler → GPU Usage** | VFX/UI passes chiếm bao nhiêu thời gian GPU nếu hỗ trợ? | Không phải GPU nào cũng cung cấp timing; Development Build có overhead |
| **RenderDoc / platform GPU profiler** | Fragment shader, overdraw, bandwidth, tile/counters thực | Hỗ trợ khác nhau theo Graphics API và thiết bị |
| **Memory Profiler** | Texture flipbook, render texture, mesh/buffer chiếm bao nhiêu bộ nhớ? | Memory là ngân sách khác, không suy GPU time từ dung lượng |

**Quy trình chẩn đoán ngắn:** nếu CPU main thread đang chặn vì script AI, giảm overdraw có thể không cải thiện FPS. Cần xác định **GPU-bound** hoặc ít nhất phần GPU rendering là một chi phí cần giảm trước khi đầu tư sửa VFX/UI.

## 5. Tối ưu particle: giảm diện tích trước khi giảm số hệ

Với spark, khói, bụi và vệt kiếm, ba yếu tố lớn là **diện tích phủ pixel**, **số lớp tồn tại đồng thời** và **chi phí shader**. Particle System có 8 hạt to ở sát camera có thể tốn fill rate hơn 80 hạt nhỏ ở xa.

### 5.1. Danh sách điều chỉnh theo tác động

| Đòn bẩy | Vấn đề nhắm tới | Đánh đổi |
| --- | --- | --- |
| **Start Size / Size over Lifetime** | Hạt nở quá rộng gần camera | Khói/spark nhỏ, ít hoành tráng hơn |
| **ParticleSystemRenderer.maxParticleSize** | Billboard quá lớn tính theo phần màn hình | Giới hạn kích thước khi camera áp sát, có thể nhìn thấy bị clamp |
| **Start Lifetime** | Nhiều thế hệ particle chồng nhau | Effect tan sớm, cần đảm bảo hit feedback vẫn rõ |
| **Emission Rate / Burst count** | Quá nhiều hạt cùng phát | Giảm mật độ VFX |
| **Max Particles** | Một hệ tạo quá nhiều hạt | Không bảo đảm giới hạn số **hệ** cùng hoạt động |
| **Particle System pool + concurrent cap** | Nhiều one-shot effect đồng thời, Instantiate/Destroy spam | Có thể bỏ VFX trang trí khi hết ngân sách |
| **Material Unlit, shader ít texture samples** | Fragment shader quá đắt | Bớt lighting/detail của hạt |
| **Culling / distance / frustum** | Sinh VFX ngoài vùng nhìn | Phải giữ gameplay state độc lập khỏi việc VFX được hiển thị |
| **Flipbook texture / mesh phù hợp** | Quad chứa nhiều góc hoàn toàn trong suốt, shader tốn trên diện tích lớn | Thêm chi phí geometry, atlas hoặc asset pipeline |

Đối với **Visual Effect Graph**, ý tưởng tương tự nhưng cấu hình dùng hệ GPU events, bounds, output quad/mesh, spawn/culling, capacity và shader phù hợp; không áp trực tiếp mọi API của `ParticleSystem` sang VFX Graph. GPU simulation nhanh không có nghĩa fragment blending miễn phí.

### 5.2. Lựa chọn vật liệu và hình học

- Dùng **Unlit transparent** khi particle không cần nhận lighting phức tạp.
- Cân nhắc **mesh/quad ôm sát hình alpha**: một quad vuông cực lớn với hình khói chỉ chiếm một góc texture vẫn có thể rasterize nhiều pixel không có ý nghĩa. Tuy nhiên quá nhiều vertices cũng tăng chi phí; đo cả vertex và fragment.
- **Soft Particles/Depth Fade** có thể giảm đường cắt khi khói chạm tường, nhưng đòi đọc depth và có thể tăng shader cost.
- **Distortion/refraction/scene-color sampling** có thể đòi thêm texture/pass; với hiệu ứng trang trí rất nhỏ, kiểm tra liệu cải thiện thị giác có đáng chi phí.
- Những hạt cực gần camera có footprint khổng lồ. Đặt camera near clip, kích thước và max particle size hợp lý; không chỉnh near plane chỉ để “chữa” overdraw mà làm lỗi culling gameplay.

**Lưu ý về alpha:** Việc giảm opacity của cùng một Quad **không giảm số pixel phải shader** nếu nó vẫn được vẽ. Tắt emitter, giảm kích thước hình học hoặc loại bỏ lớp không cần là những cách thường trực tiếp hơn.

## 6. C# ví dụ 1: ngân sách Particle System để tránh spam và quad quá lớn

Tạo prefab `PFB_ImpactSpark` có **một Particle System one-shot**, không loop và không có child Particle System chạy vô hạn. Gắn `ImpactFxBudgetPool` lên GameObject `ImpactFxRoot` **đang active** trong scene.

Mục tiêu: giữ **tối đa 12 one-shot systems** hoạt động, mỗi hệ tối đa **24 hạt** và giới hạn kích thước billboard theo màn hình; các hit nằm sau camera, ngoài viewport hoặc quá xa sẽ **không phát VFX trang trí**. Hệ combat vẫn xử lý hit/damage trước khi gọi `TryPlay`.

```csharp
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.GpuOptimization
{
    public sealed class ImpactFxBudgetPool : MonoBehaviour
    {
        [SerializeField] private ParticleSystem _prefab;
        [SerializeField] private Camera _camera;
        [SerializeField, Min(1)] private int _capacity = 12;
        [SerializeField, Min(0)] private int _prewarm = 8;
        [SerializeField, Min(1)] private int _maxParticles = 24;
        [SerializeField, Range(0.01f, 1f)]
        private float _maxScreenSize = 0.15f;
        [SerializeField, Min(0.5f)]
        private float _maxVisibleDistance = 30f;

        private readonly List<ParticleSystem> _pool =
            new List<ParticleSystem>();

        private void Awake()
        {
            if (_prefab == null)
            {
                Debug.LogError("Thiếu ParticleSystem prefab.", this);
                enabled = false;
                return;
            }

            int count = Mathf.Min(_prewarm, _capacity);
            for (int i = 0; i < count; i++)
                Create();
        }

        private ParticleSystem Create()
        {
            ParticleSystem effect = Instantiate(_prefab, transform);
            var main = effect.main;
            main.loop = false;
            main.playOnAwake = false;
            main.stopAction = ParticleSystemStopAction.None;
            main.maxParticles = _maxParticles;
            main.simulationSpace = ParticleSystemSimulationSpace.World;

            ParticleSystemRenderer renderer =
                effect.GetComponent<ParticleSystemRenderer>();
            if (renderer != null)
                renderer.maxParticleSize = _maxScreenSize;

            effect.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            effect.gameObject.SetActive(false);
            _pool.Add(effect);
            return effect;
        }

        public bool TryPlay(Vector3 hitPoint)
        {
            if (!isActiveAndEnabled || _prefab == null)
                return false;

            if (_camera != null)
            {
                Vector3 viewport =
                    _camera.WorldToViewportPoint(hitPoint);
                float distance = Vector3.Distance(
                    _camera.transform.position, hitPoint);

                if (viewport.z <= 0f ||
                    viewport.x < 0f || viewport.x > 1f ||
                    viewport.y < 0f || viewport.y > 1f ||
                    distance > _maxVisibleDistance)
                    return false;
            }

            ParticleSystem chosen = null;
            foreach (ParticleSystem effect in _pool)
            {
                if (effect != null && !effect.gameObject.activeSelf)
                {
                    chosen = effect;
                    break;
                }
            }

            if (chosen == null && _pool.Count < _capacity)
                chosen = Create();

            // Hết visual budget: bỏ qua spark; không sửa hit/damage.
            if (chosen == null)
                return false;

            chosen.transform.position = hitPoint;
            chosen.gameObject.SetActive(true);
            chosen.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            chosen.Play(true);
            return true;
        }

        private void Update()
        {
            foreach (ParticleSystem effect in _pool)
            {
                if (effect == null || !effect.gameObject.activeSelf)
                    continue;

                if (!effect.IsAlive(true))
                    effect.gameObject.SetActive(false);
            }
        }

        private void OnDisable()
        {
            foreach (ParticleSystem effect in _pool)
            {
                if (effect == null) continue;
                effect.Stop(
                    true, ParticleSystemStopBehavior.StopEmittingAndClear);
                effect.gameObject.SetActive(false);
            }
        }
    }
}
```

### 6.1. Cách chạy và kiểm tra tác dụng

1. Prefab `PFB_ImpactSpark`: tắt **Looping/Play On Awake**, đặt Stop Action = None, Burst một nhóm hạt ngắn, lifetime khoảng **0,15–0,30 giây** để thử.
2. Kéo prefab từ Project vào `_prefab`, camera gameplay vào `_camera`, `capacity=12`, `maxParticles=24`, `maxScreenSize=0,15`.
3. Chạy tình huống **18 confirmed hits đồng thời**; tất cả 18 damage phải được xử lý trong combat nhưng pool chỉ phát **tối đa 12 effect** (nếu tất cả hit point đều lọt bộ lọc và pool đủ capacity).
4. Đưa camera sát hit point; so billboard có và không có clamp `maxParticleSize` trong **hai phép đo khác nhau**, quan sát footprint và GPU time.
5. Mở URP Overdraw view và so lượng màu chồng vùng impact. Kiểm tra Gameplay view thường để chắc chắn phản hồi trúng đòn vẫn rõ.

**Không hiểu nhầm các giới hạn:**

- `maxParticleSize` là giới hạn kích thước hạt **theo không gian màn hình** của `ParticleSystemRenderer`, **không phải** số byte texture hay số hạt được render mỗi frame.
- `maxParticles` chặn số hạt **mỗi hệ**; với 12 hệ × 24, số hạt tối đa theo cấu hình lý tưởng là **288**, nhưng số fragments còn phụ thuộc kích thước và overlap.
- Bộ lọc viewport chỉ dùng **hitPoint**, không phải bounds toàn effect; một particle có thể vẫn được thấy dù hitPoint nằm sát ngoài mép. Nó cũng không kiểm tra **occlusion bởi tường**.
- Pool cắt bớt VFX chỉ được dùng cho **hiệu ứng không thiết yếu**. Các vòng cảnh báo AOE, tín hiệu hướng nguy hiểm hoặc hit confirmation bắt buộc phải có **kênh khác đảm bảo thông tin gameplay**.
- `IsAlive(true)` chờ cả hệ con kết thúc. Nếu child particle loop mãi, instance không được thu hồi; phải sửa prefab. Điều chỉnh material và emission thực tế mới giảm fill cost, pool chỉ giới hạn **số hệ chạy song song**.
- Script không tự thiết lập material URP hợp lệ: cần gán Shader/Material tương thích pipeline và kiểm tra trên GPU đích.

## 7. Giảm overdraw từ UI: uGUI và UI Toolkit cần xử lý khác nhau

UI thường có nhiều **Image bán trong suốt**: nền dialog, vignette, đường viền, glow, thanh trạng thái, thông báo. Các lớp này có thể phủ diện tích màn hình lớn dù chỉ có vài element.

### 7.1. uGUI / Canvas

| Cách làm | Tác dụng | Rủi ro/cần kiểm tra |
| --- | --- | --- |
| Xóa Image nền trùng, gộp thiết kế trang trí | Giảm số lớp blend thật | Cần giữ contrast và khả năng đọc chữ |
| Dùng ảnh Opaque cho vùng thực sự đặc | Tránh blending không cần thiết khi shader/UI pipeline phù hợp | Không biến cả UI thành opaque khiến che gameplay |
| Giới hạn RectTransform của overlay | Giảm diện tích quad phủ | Anchor/canvas scale cần test 9:16/16:9/21:9 |
| **Ẩn hẳn GameObject của panel không dùng** | Ngăn UI con được submit khi không hiển thị | Re-enable có thể gây layout/rebuild; cập nhật state khi mở |
| Tách HUD ít thay đổi khỏi panel động | Có thể giảm Canvas rebuild CPU | **Không tự giảm overdraw** nếu số lớp nhìn thấy không đổi |
| **RectMask2D** cho vùng scroll | Cắt phần render ngoài viewport trong điều kiện hỗ trợ | Không chữa overdraw **bên trong** viewport; có chi phí/cơ chế riêng |
| Tắt `Raycast Target` trên Image trang trí | Giảm công việc xử lý input/raycast | **Không phải** tối ưu GPU fill-rate trực tiếp |

**CanvasGroup.alpha = 0 không phải lời hứa tối ưu GPU.** Đây là lựa chọn trạng thái/transition UI; để loại hẳn một panel không dùng khỏi render/layout, cân nhắc `GameObject.SetActive(false)` hoặc điều khiển Canvas phù hợp. Cần profile vì cách vô hiệu hóa ảnh hưởng chi phí bật lại và cơ chế cập nhật UI.

Nhiều Image overlay xếp trên nhau để tạo một viền glow có thể được thay bằng **một texture/mesh với thiết kế tương đương**, nhưng chỉ có lợi khi giảm **số pixel/lớp shader** thực sự. Đóng gói nhiều sprite vào atlas chủ yếu giúp **batching/texture switches**, không tự giảm overdraw của các quad đang chồng lên nhau.

### 7.2. UI Toolkit runtime

UI Toolkit vẽ element theo cây `VisualElement`. Nếu element bị che hoàn toàn nhưng vẫn tồn tại và render, nó có thể đóng góp thêm công việc GPU. Unity khuyến nghị:

- Dùng `style.display = DisplayStyle.None` cho các **lớp cần ẩn hẳn**, thay vì chỉ `style.opacity = 0`. Chế độ opacity 0 không được xem là cách bỏ rendering miễn phí.
- Loại hoặc ẩn những element bị che hoàn toàn; dùng `ListView` virtualization với danh sách lớn để không dựng quá nhiều row không hiện.
- Dùng `style.overflow = Overflow.Hidden` ở vùng cần cắt nội dung ngoài biên, nhưng **không mong nó giảm các lớp chồng nhau bên trong vùng đó**.
- Không sửa style/layout toàn bộ cây mỗi frame nếu chỉ có một số trạng thái thay đổi.

Khi chọn `display=None`, việc bật lại sẽ tính lại layout/style; dùng đúng khi panel **không cần hiện mỗi frame**. Đối với animation fade ngắn, opacity là công cụ thị giác hợp lý, nhưng **sau khi fade xong** nên đặt display None nếu panel được thiết kế để tắt.

### 7.3. UI nào không được tắt để tối ưu?

**Giữ thông tin gameplay thiết yếu:** HUD HP, tâm ngắm, telegraph nguy hiểm, cảnh báo đạn, cooldown và nút điều khiển touch. Có thể **giảm trang trí** quanh chúng, nhưng không xóa tín hiệu mà người chơi cần ra quyết định. Thêm lựa chọn Reduced VFX/Low UI Decoration là một cách cho phép giảm hiệu ứng mà không phá khả năng chơi.

## 8. C# ví dụ 2: bật/tắt hẳn lớp UI trang trí

Đặt controller ở **GameObject riêng luôn active**, không đặt trong chính panel sẽ bị ẩn. Script hỗ trợ **uGUI** hoặc **UI Toolkit**; dự án có thể gán một hoặc cả hai reference, miễn chỉ ẩn các thành phần trang trí **độc lập** với HP/telegraph.

```csharp
using UnityEngine;
using UnityEngine.UIElements;

namespace MiniRunner.GpuOptimization
{
    public sealed class OptionalUiLayerSwitch : MonoBehaviour
    {
        [Header("uGUI optional decorative layer")]
        [SerializeField] private GameObject _decorativeCanvasPanel;

        [Header("UI Toolkit optional decorative overlay")]
        [SerializeField] private UIDocument _document;
        [SerializeField] private string _elementName =
            "optional-decoration";

        private VisualElement _toolkitDecoration;
        private bool _showDecorations = true;

        private void OnEnable()
        {
            BindToolkitElement();
            Apply();
        }

        public void SetDecorationsVisible(bool show)
        {
            if (_showDecorations == show) return;
            _showDecorations = show;
            Apply();
        }

        public void UseNormalVisuals()
        {
            SetDecorationsVisible(true);
        }

        public void UseReducedVisuals()
        {
            SetDecorationsVisible(false);
        }

        private void BindToolkitElement()
        {
            _toolkitDecoration = null;
            if (_document == null) return;

            VisualElement root = _document.rootVisualElement;
            if (root != null)
                _toolkitDecoration =
                    root.Q<VisualElement>(_elementName);
        }

        private void Apply()
        {
            if (_decorativeCanvasPanel != null)
                _decorativeCanvasPanel.SetActive(_showDecorations);

            if (_toolkitDecoration != null)
            {
                _toolkitDecoration.style.display =
                    _showDecorations
                        ? DisplayStyle.Flex : DisplayStyle.None;
            }
        }
    }
}
```

**Cách lắp UI Toolkit:** tạo một `VisualElement` với `name="optional-decoration"` chỉ chứa vignette/glow/viền không thiết yếu. `UIDocument` vẫn active, các element chứa HP, nút và cảnh báo nằm **ngoài** element này. Với uGUI, kéo **GameObject panel trang trí** vào `_decorativeCanvasPanel`; không kéo cả Canvas HUD vào.

**Cách thử:** Gắn hai nút debug ngoài panel: một nút gọi `UseNormalVisuals()`, một nút gọi `UseReducedVisuals()`. Ở cùng camera/UI state, mở URP Overdraw/Profiler và so A/B. Một panel tắt thật phải **không xuất hiện trong frame draw events** nếu render path đã loại bỏ nó; nếu không, tìm xem còn ảnh nền ở Canvas/camera khác.

**Giới hạn:** `VisualElement` query này dùng name của **một element**; nếu UIDocument thay Source Asset/root tree trong runtime, controller phải **bind lại** sau khi cây UI được tái tạo. Việc bật lại panel cũng có thể gây một lần layout/rebuild CPU, nên không toggle 60 lần/giây để “tối ưu”.

## 9. Các bẫy khi tối ưu overdraw

### 9.1. Overdraw khác opaque occlusion và batching

- **Occlusion Culling** bỏ những Renderer không nhìn thấy vì bị vật cản, thường hữu ích cho môi trường lớn. Nó không tự cắt các hạt khói đang nhìn thấy phía trước camera.
- **SRP Batcher/Draw Call Batching** chủ yếu giảm overhead CPU render state; không xóa các layer transparent phủ cùng vùng màn hình.
- **GPU Instancing** có thể giúp gửi nhiều instance hiệu quả hơn, nhưng nếu 200 quad trong suốt cùng phủ màn hình thì fragment work vẫn cao.
- **Mesh LOD** giảm hình học/vertex cost; nếu LOD vẫn dùng một transparent quad rộng, overdraw chưa chắc giảm.

### 9.2. Hiệu ứng “mờ hơn” không đồng nghĩa rẻ hơn

Trong khi giảm alpha hoặc đổi material, phải hỏi:

1. Quad có **còn được submit** không?
2. Kích thước vùng phủ có giảm không?
3. Số lớp VFX cùng tồn tại có giảm không?
4. Shader có bớt texture samples, depth sampling hoặc blend passes không?

Nếu câu trả lời đều “không”, GPU cost có thể gần như cũ. Giảm opacity chỉ hữu ích về **thị giác** nếu lớp trang trí ít gây che khuất, không phải cách tối ưu fill rate mặc định.

### 9.3. Đổi Alpha Blend sang Alpha Clip vô điều kiện

| Vật thể | Giữ Transparent khi | Cân nhắc Opaque/Clip khi |
| --- | --- | --- |
| **Khói, sương** | Cần gradient mềm/tan dần | Một hiệu ứng cách điệu chấp nhận mép cứng |
| **Lá cây, hàng rào** | Cần bán trong suốt thật | Hình chỉ có lỗ/cắt rõ, dùng cutout hợp lý |
| **Kính màu** | Cần nhìn xuyên và pha màu nền | Bề mặt giả không cần trong suốt, có thể tạo vật liệu Opaque |
| **Tia lửa** | Cần glow/additive | Một mesh sáng/emissive đặc đáp ứng phong cách |
| **Nền HUD** | Cần thấy game phía sau | Vùng thực sự đặc có thể thiết kế bằng lớp opaque |

Alpha Clip có thể tạo **aliasing** và mất bóng mềm. Không có một blend mode tốt nhất cho mọi đối tượng; quyết định dựa trên **công dụng và chất lượng hình ảnh được chấp nhận**.

### 9.4. GPU time có giảm mà FPS không đổi

Nếu game đang CPU-bound hoặc bị cap ở 60 FPS, giảm transparent passes có thể tạo **GPU headroom** mà FPS vẫn không tăng. Để xác nhận tiến bộ, xem **GPU frame time/counters** và phân biệt CPU waiting/vSync. Không thay toàn bộ cấu hình FPS/quality trong cùng lượt A/B vì làm mất khả năng quy nguyên nhân.

## 10. Thiết kế scene benchmark `OverdrawArena`

Trong project Unity 6 URP, tạo scene mới `OverdrawArena` với bố cục cố định:

```text
OverdrawArena
├── EnvironmentOpaque           (sàn/tường/props)
├── CameraPath
│   ├── ViewNearSmoke
│   └── ViewFarSmoke
├── VfxEmitters
│   ├── SmokeTransparent        (4 lớp quad/hệ khói)
│   ├── Sparks                  (pool one-shot)
│   └── HazardTelegraph         (luôn hiển thị khi nguy hiểm)
├── UIRoot
│   ├── EssentialHud            (HP, reticle, hit confirm)
│   └── OptionalDecoration      (vignette/glow/panel)
└── BenchmarkControls
    ├── ImpactFxBudgetPool
    └── OptionalUiLayerSwitch
```

**Dữ liệu mẫu để so sánh:** camera 1920×1080 tương đương render target của benchmark; bốn lớp khói mỗi lớp chiếm khoảng **40% khung hình** ở ViewNearSmoke; 18 hit đồng thời; HUD có hai lớp trang trí màn hình rộng. Mục tiêu game **60 FPS** nên tổng frame budget lý thuyết `16,67 ms`, nhưng **không dành toàn bộ 16,67 ms cho VFX/UI**.

### 10.1. Ma trận cấu hình A/B

| Profile | Particle | UI trang trí | Để trả lời |
| --- | --- | --- | --- |
| **A — Baseline** | Khói/impact cấu hình hiện tại | Bật | Tổng chi phí hiện tại |
| **B — Particle only** | Giảm quad size, lifetime hoặc số layer; giữ tín hiệu hit | Bật như A | VFX có phải contributor lớn không? |
| **C — UI only** | Giống A | Tắt lớp trang trí thừa | Overdraw do UI giảm bao nhiêu? |
| **D — Combined** | Như B | Như C | Lợi ích khi áp dụng cả hai có còn đúng? |

**Quan trọng:** Các profile chỉ được coi là một thử nghiệm khi **không đổi cùng lúc số NPC, camera, scene geometry, shader pipeline, render scale hay FPS cap**. Các hiệu ứng trang trí có thể bị ẩn, nhưng **Hit confirmed và Hazard telegraph phải còn hoạt động đúng** trong tất cả profile.

### 10.2. Các bước đo

1. Khóa Build ID, Unity/URP version, platform/Graphics API, Quality, Resolution, URP Render Scale, MSAA/HDR và camera. Trên mobile dùng **render target/scale nhất quán**, không chỉ khóa kích thước màn hình vật lý.
2. Dựng **camera path** hoặc hai camera điểm cố định; ghi cùng góc nhìn mỗi lần. Chọn **ViewNearSmoke** để thấy trường hợp fill rate nặng.
3. Tạo cùng lịch phát hạt: số emitter, emission, seed (khi pipeline hỗ trợ) và thời điểm bắn. **Không** so một lượt bắn dồn với lượt bắn rải rác.
4. Mở URP Rendering Debugger, xem Overdraw của transparent/All; ghi vùng sáng dày và material VFX/UI liên quan.
5. Mở Frame Debugger/Profiler, ghi **GPU frame time**, CPU main thread, số passes/draw events và texture bandwidth khi công cụ hỗ trợ.
6. Chạy A, B, C, D **riêng**; mỗi profile warm-up tương đương, sau đó đo **30 giây** với cùng camera path. Lặp ít nhất **3 lượt/profile**.
7. Chụp screenshot bình thường, kiểm tra khả năng đọc boss telegraph và reticle. Ghi luôn khác biệt chất lượng, không chỉ ms.
8. Build Development để debug và **Release trên thiết bị** để xác minh kết quả không phụ thuộc profiler/debug variants.

**Nếu Rendering Debugger không hiển thị UI Overlay** trong pipeline cụ thể, dùng thử nghiệm C so A hoặc capture GPU phù hợp, không kết luận “UI không có overdraw” chỉ từ debug view của camera.

## 11. Đọc kết quả GPU và diện tích phủ cho đúng

### 11.1. Bảng số liệu minh họa — **không phải benchmark thực**

| Profile | GPU P95 | CPU P95 | GPU peak frame | Độ rõ combat |
| --- | ---: | ---: | ---: | --- |
| A — Baseline | 18,6 ms | 9,1 ms | 29,0 ms | Khói che vùng boss |
| B — Particle only | 15,2 ms | 9,0 ms | 23,0 ms | Dễ thấy telegraph hơn |
| C — UI only | 17,1 ms | 8,9 ms | 27,5 ms | HUD giữ nguyên thông tin |
| D — Combined | 13,9 ms | 9,0 ms | 20,0 ms | Đủ rõ theo test giả định |

Kết quả giả định cho thấy:

- B giảm `18,6 − 15,2 = 3,4 ms` GPU P95 so với A, khoảng **18,3%**.
- C giảm `1,5 ms` GPU P95 so với A, khoảng **8,1%**.
- D giảm `4,7 ms` GPU P95, khoảng **25,3%**.
- GPU P95 của A **vượt** giới hạn 60 FPS `16,67 ms`; D thấp hơn ngưỡng này, nhưng **GPU peak 20 ms vẫn có thể tạo hitch** và còn CPU, VSync, thermal.

**Không cộng lợi ích B + C thành kết quả D** một cách máy móc: shader cost, culling, GPU scheduling, thermal và sự chồng lớp ảnh hưởng lẫn nhau. P95 GPU/CPU cũng không được cộng trực tiếp để suy ra frame time.

### 11.2. GPU time có thể không có trên một số thiết bị

Nếu thiết bị/graphics API không cung cấp GPU timing, ghi **GPU=Unavailable**, không ghi “0 ms”. Có thể dùng platform GPU tool hoặc thay đổi độ phân giải **trong một scenario chẩn đoán riêng** để tìm dấu hiệu fill-rate pressure, sau đó so lại bản build/cấu hình sản phẩm. Không sửa gameplay hoặc ép render scale thấp làm benchmark chính “đẹp” hơn.

## 12. Thực hành MiniRunner: 14 ca kiểm thử overdraw

**Bối cảnh:** Trong trận boss, người chơi thấy một đám khói, 18 hit sparking đồng thời, HUD bán trong suốt và vòng cảnh báo AOE. Thiết bị mục tiêu mobile 60 FPS, pipeline URP. Dùng scene `OverdrawArena` và profile A/B/C/D ở trên.

| Ca | Phép thử | Kết quả cần xác nhận |
| --- | --- | --- |
| A | Bật bốn lớp khói chồng nhau ở ViewNearSmoke | Overdraw tăng tại vùng khói; GPU cost cần đo |
| B | Đưa camera ra xa, giữ emitter | Footprint giảm; GPU time có thể giảm khi fill-bound |
| C | Giảm alpha khói từ 0,8 xuống 0,2 nhưng giữ quad | Hình bớt đậm; **không khẳng định fragment work giảm** |
| D | Giảm Start Size, giữ số hạt | Vùng phủ pixel giảm; kiểm tra hiệu ứng vẫn nhận biết |
| E | Giảm emission/lifetime, giữ size | Số lớp sống chồng nhau giảm trong cùng thời điểm |
| F | Dùng `maxParticleSize` khi camera áp sát | Không có hạt chiếm bất hợp lý phần lớn màn hình |
| G | 18 confirmed hit đồng thời, pool cap 12 | Nhiều nhất 12 effect phát; **18 damage vẫn đúng** |
| H | Chuyển một hàng rào từ Transparent sang Alpha Clip | Hình rìa/đổ bóng và GPU cost được review; không mặc định cải thiện |
| I | Ẩn UI bằng `style.opacity=0` rồi thử `display=None` | Phân biệt opacity với việc loại khỏi layout/render |
| J | uGUI decorative panel bị ẩn hẳn | Panel không tạo UI draw events; HUD/telegraph còn |
| K | UI Toolkit `ListView` 1.000 item với viewport nhỏ | Chỉ row visible được tái sử dụng; phân biệt tối ưu UI tree với overdraw |
| L | So Frame Debugger và URP Overdraw view | Xác định material/pass chồng; không suy số ms từ màu debug |
| M | Build Development và Release cùng nội dung | Debug overhead được nhận diện; xác minh trên thiết bị thật |
| N | Giữ camera/quality nhưng đổi MSAA/render scale **ngoài phép đo A/B chính** | Dùng như chẩn đoán fill-rate; báo riêng kết quả |

### 12.1. Bài thực hành từng bước

1. Tạo nền tĩnh Opaque và ba vùng VFX: khói, spark, AOE telegraph. Đừng cho AOE telegraph nằm chung GameObject root với khói trang trí sẽ bị tắt.
2. Tạo một prefab spark theo mục 6 và gắn `ImpactFxBudgetPool` vào scene; bắn 18 hit giả lập từ gameplay test controller.
3. Tạo HUD có HP/reticle và **một hoặc hai lớp trang trí riêng**; gắn `OptionalUiLayerSwitch` để tắt trang trí mà không làm mất HP.
4. Ở cùng camera, ghi screenshot thường và overdraw; đo GPU/CPU frame-time bằng Profiler trên build, mỗi điều kiện tối thiểu 3 lượt.
5. Thử size 100% → 60% cho khói, giữ số hạt và shader, rồi chỉ đổi emission ở lượt sau. Đừng đồng thời thay cả hai trong lần đo B đầu tiên.
6. Thử tắt decorative UI riêng; đối chiếu C với A. Sau đó mới đo D kết hợp.
7. Cho một người khác chơi tình huống né AOE và hỏi họ có nhận biết rõ cảnh báo, hướng tấn công, HP và xác nhận hit không.
8. Ghi bảng benchmark, profile đồ họa, build ID, thiết bị, camera, số particle sống và nguyên nhân chọn cấu hình cuối.

## 13. Bài tập tính toán và tự đối chiếu

### Đề bài

1. Một khung hình **1920×1080** có bao nhiêu pixel? Bốn quad transparent cùng phủ **40% màn hình** mỗi quad tạo bao nhiêu fragment covers theo mô hình footprint, tính theo lượt phủ toàn màn hình?
2. Nếu giảm footprint mỗi quad ở bài 1 còn **10%** nhưng vẫn có bốn quad, tổng diện tích phủ giảm bao nhiêu phần trăm? Có được suy GPU time giảm đúng chừng ấy không?
3. Pool có `capacity=12` và `maxParticles=24`. 18 confirmed hits đồng thời trong khung nhìn có thể phát tối đa bao nhiêu effect, bỏ qua bao nhiêu effect, và giới hạn hạt đồng thời theo mô hình là bao nhiêu?
4. GPU P95 baseline **18,6 ms** và khi giảm particle **15,2 ms**. Tính số ms và phần trăm cải thiện. Chỉ số nào còn cần kiểm tra trước khi kết luận game đạt 60 FPS?
5. Một Image uGUI có alpha 0, nhưng vẫn tồn tại trong Canvas. Vì sao chưa thể khẳng định **không có GPU cost**? Nêu cách thử giảm draw event một cách xác định.
6. Một lá cây có texture trong suốt phần lớn diện tích nhưng chỉ cần mép cắt cứng. Chọn Transparent hay Alpha Clipping để **thử** tối ưu? Những rủi ro hình ảnh/GPU nào còn cần đo?
7. Trong UI Toolkit, khác biệt mục đích giữa `style.opacity=0` và `style.display=DisplayStyle.None` là gì? Vì sao việc chuyển sang None có thể gây layout spike khi bật lại?
8. Sau khi tắt decorative UI, GPU P95 giảm nhưng CPU P95 không đổi và game vẫn bị cap 60 FPS. Bạn đánh giá thay đổi này như thế nào để không vội kết luận “không có tác dụng”?

### Tự đối chiếu

- **Bài 1:** `1920×1080=2.073.600` pixel; mỗi quad `40% × 2.073.600=829.440` pixel; bốn quad khoảng `3.317.760` covers, bằng **1,6 lượt phủ** màn hình (chưa kể nền và UI).
- **Bài 2:** Tổng từ **1,6 xuống 0,4 lượt phủ**; mức giảm diện tích `(1,6−0,4)/1,6×100=75%`. **Không** được gán GPU time giảm 75%; shader/driver/depth và bottleneck khác vẫn quyết định.
- **Bài 3:** tối đa **12 effect**, ít nhất **6 effect không được trình bày** nếu tất cả cố phát cùng lúc và chưa có instance nào hoàn tất; `12×24=288` hạt là giới hạn mô hình nếu các hệ đều đạt max cùng lúc. **Cả 18 damage vẫn do gameplay quyết định**.
- **Bài 4:** giảm **3,4 ms** và `3,4/18,6×100≈18,28%`. Cần xem **frame time thực**, CPU bottleneck, P99/max spike, nhiệt và test Release trên thiết bị; P95 dưới 16,67 ms không bảo đảm mọi frame đạt 60 FPS.
- **Bài 5:** alpha là thuộc tính thị giác/blend, không bảo đảm renderer không submit quad hoặc fragment shader không chạy. Thử **deactivate panel không dùng** hoặc tắt render element, so **Frame Debugger/GPU capture** cùng camera.
- **Bài 6:** thử **Opaque + Alpha Clipping** khi cây chỉ cần biên cắt; kiểm tra aliasing/edge/shadow, alpha test cost, early-Z và chất lượng trên GPU đích. Không mặc định lúc nào cũng nhanh hơn.
- **Bài 7:** `opacity=0` làm trong suốt về hình thức nhưng element vẫn có thể tốn render; `display=None` loại element khỏi display/layout khi ẩn. Bật lại cần cập nhật layout/style.
- **Bài 8:** Giảm GPU P95 tạo **headroom**, có thể tránh drop frame khi tải tăng dù FPS bị cap không đổi. Cần đo CPU/GPU và kiểm thử gameplay; không ép bỏ thay đổi chỉ vì con số FPS tổng giữ 60.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hành động ưu tiên |
| --- | --- | --- |
| GPU chậm khi tiến sát khói | Quad/particles phình to trên màn hình | Kiểm tra footprint, `maxParticleSize`, camera gần |
| Giảm alpha mà FPS không đổi | Vẫn render cùng quad/shader | Giảm kích thước/số lớp hoặc ẩn effect |
| Ít draw calls nhưng GPU vẫn cao | Fragment fill-rate/blending, shader đắt | Overdraw view + GPU timing, so viewport size |
| Đổi kính sang Opaque làm sai hình | Bề mặt cần transparency thật | Giữ blend hoặc thiết kế lại vật liệu |
| Alpha Clip foliage bị nhấp nháy | Mép cắt cứng/aliasing, depth hoặc MSAA | Xem threshold, quality, giải pháp dither nếu hợp |
| Smoke bị cắt gắt vào tường | Không có fade/soft particles phù hợp | Thử depth fade và đo chi phí shader |
| Hết pool thì mất chỉ báo né boss | Dùng chung pool giới hạn cho VFX thiết yếu | Tách Essential telegraph khỏi Decorative VFX |
| Khói rất nhiều dù cap 12 hệ | Nhiều hạt/instance, lifetime dài, hạt to | Giới hạn emission, maxParticles, lifetime, size |
| Tắt CanvasGroup alpha nhưng UI vẫn tốn | Panel ẩn không loại render/layout theo cách mong đợi | Ẩn hẳn root trang trí; đo draw events |
| UI Toolkit opacity 0 nhưng overdraw còn | Element vẫn tồn tại và được render | Dùng `display=None` khi panel thật sự không cần |
| ScrollView UI chậm | Quá nhiều row tạo sẵn/layout nặng | Dùng `ListView` virtualization; phân biệt CPU/UI tree với GPU fill |
| Rendering Debugger không thấy UI Screen Space Overlay | UI ở render path khác camera debug | A/B tắt riêng UI, dùng GPU capture phù hợp |
| GPU time = 0 trên thiết bị | GPU timing không hỗ trợ | Ghi Unavailable, thử GPU tool phù hợp |
| FPS không tăng dù GPU ms giảm | Game CPU-bound/VSync/targetFrameRate cap | Đọc frame pacing, CPU waits và GPU headroom |
| Ảnh đẹp trên Editor nhưng xấu trên mobile | Shader/texture/Graphics API khác | Build device, kiểm tra material, compression, debug |
| Tắt glow giảm overdraw nhưng hit khó nhìn | Bỏ mất feedback thiết yếu | Giữ tín hiệu gameplay, chỉ bỏ decorative layer |

## 15. Tổng kết và tài liệu Unity chính thức

**Giảm overdraw là giảm công việc fragment/blending không cần thiết mà vẫn giữ khả năng đọc gameplay.** Quy trình hiệu quả:

1. **Xác định vùng chồng lớp** bằng URP Overdraw view, Frame Debugger và GPU profiling.
2. Chọn **Opaque hoặc Alpha Clip** khi mục đích hình ảnh phù hợp; không dùng Transparent theo thói quen.
3. Với particle, ưu tiên giảm **screen footprint, lượng hạt sống, thời lượng và số emitter đồng thời**, sau đó tối giản shader.
4. Với UI, loại bỏ **lớp trang trí bị che hoặc không dùng**, dùng `display=None`/deactivate panel phù hợp, không đánh đồng UI batching với giảm pixel work.
5. **Giữ telegraph, HUD và hit confirmation** như thông tin gameplay thiết yếu, không xóa chỉ để đạt FPS cao.
6. **So A/B trên thiết bị đích**, giữ camera, seed, resolution, graphics settings và build identity; quyết định dựa trên GPU time **và** chất lượng hiển thị.

### Tài liệu Unity chính thức

- [Unity 6 — URP Rendering Debugger: Overdraw](https://docs.unity3d.com/6000.0/Documentation/Manual/urp/features/rendering-debugger-reference.html)
- [Unity 6 — URP Rendering Debugger runtime trong Development Build](https://docs.unity3d.com/6000.0/Documentation/Manual/urp/features/rendering-debugger-use.html)
- [Unity 6 — ParticleSystemRenderer.maxParticleSize](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ParticleSystemRenderer-maxParticleSize.html)
- [Unity 6 — Particle System Main Module](https://docs.unity3d.com/6000.0/Documentation/Manual/PartSysMainModule.html)
- [Unity 6 — UI Toolkit: Optimizing performance](https://docs.unity3d.com/6000.0/Documentation/Manual/best-practice-guides/ui-toolkit-for-advanced-unity-developers/optimizing-performance.html)
- [Unity 6 — CanvasGroup Scripting API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CanvasGroup.html)
- [Unity 6 — Frame Debugger](https://docs.unity3d.com/6000.0/Documentation/Manual/FrameDebugger.html)
- [Unity 6 — Unity Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html)
- [Unity 6 — Optimize URP rendering](https://docs.unity3d.com/6000.0/Documentation/Manual/urp/understand-performance-landing.html)
