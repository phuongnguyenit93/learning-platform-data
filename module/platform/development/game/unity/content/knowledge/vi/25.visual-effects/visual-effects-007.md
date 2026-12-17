# Tối ưu số hạt, overdraw và phạm vi cập nhật

## 1. Vì sao một hiệu ứng nhỏ có thể làm tụt FPS?

Trong một game Unity, một vụ nổ gồm hàng trăm hạt có thể trông mượt khi thử riêng. Nhưng khi 30 kẻ địch đồng thời bắn súng, nhiều đám khói nằm chồng lên nhau và camera nhìn xuyên qua các lớp particle bán trong suốt, GPU có thể phải tính màu cho cùng một pixel nhiều lần. Ở một tình huống khác, 100 Particle System nằm xa người chơi vẫn được mô phỏng hoặc cập nhật thuộc tính dù kết quả gần như không thể nhìn thấy.

Để tối ưu hiệu ứng hình ảnh (**VFX**) cần phân biệt ba loại chi phí:

1. **Số hạt và mô phỏng:** hạt được phát sinh, cập nhật chuyển động, kích thước, màu, collision, noise và sub-emitter.
2. **Overdraw và pixel shading:** số lớp trong suốt vẽ đè lên cùng vùng màn hình, độ lớn mỗi hạt, shader, texture sample và hậu kỳ.
3. **Phạm vi và tần suất cập nhật:** hiệu ứng nào thật sự cần tồn tại, render hoặc simulate khi xa camera, ngoài màn hình, ẩn sau vật cản hoặc khi game đang Pause.

Chương này thuộc module `GAME_UNITY`: triển khai VFX bằng **Particle System** hoặc **Visual Effect Graph**, gắn hiệu ứng vào GameObject/Prefab, điều khiển bằng C# và đo trên thiết bị đích. Mục tiêu không phải giảm hạt bằng mọi giá mà là **giữ tín hiệu gameplay rõ ràng trong ngân sách CPU, GPU và bộ nhớ**.

Sau bài học, bạn có thể lập ngân sách cho một hiệu ứng, tìm nút thắt bằng Unity Profiler/Frame Debugger, giảm overdraw, đặt quy tắc culling/LOD, xây cơ chế pooling hiệu ứng bùng phát và kiểm thử lại với số NPC cùng xuất hiện trong Scene.

## 2. Mô hình chi phí: đếm hạt chỉ là bước đầu

```mermaid
flowchart LR
    E[Emission Rate / Bursts] --> N[Số hạt đang sống]
    L[Lifetime] --> N
    N --> C[CPU/GPU Simulation]
    N --> G[Quads / Mesh / Trails]
    Z[Screen Size + Transparency] --> O[Overdraw]
    G --> O
    O --> F[Fragment Shading / Bandwidth]
    C --> T[Frame Time]
    F --> T
    B[Culling / Bounds / LOD] --> C
    B --> F
```

| Biến | Tác động chính | Cần đo/kiểm tra |
| --- | --- | --- |
| `Rate over Time` | Số hạt mới mỗi giây | Hạt/giây theo chất lượng và khoảng cách. |
| `Start Lifetime` | Hạt tồn tại bao lâu | Hạt sống đồng thời và thời gian dọn effect. |
| `Burst` | Tăng hạt đồng loạt ở một thời điểm | Spike khởi tạo, upload và overdraw trong khung hình bùng nổ. |
| `Max Particles` | Trần hạt sống của một Particle System | Hạt bị cắt khi đạt trần; không tự làm emission hợp lý hơn. |
| `Start Size` / Size over Lifetime | Diện tích hạt trên màn hình | Pixel bị phủ, đặc biệt khi camera tới gần khói/lửa. |
| `Renderer Mode` | Billboard, mesh, stretched billboard, trails | Số tam giác/vertex, fill rate và chi phí shader. |
| Collision / Noise / Sub Emitters | Mô phỏng và sinh hiệu ứng phụ | CPU/compute, số particle thực tế vượt dự tính ban đầu. |
| Culling / Bounds | Có cần cập nhật/render khi không thấy không | Hiệu ứng ngoài màn hình hoặc bị cắt sớm. |

### 2.1. Ước lượng số hạt ở trạng thái ổn định

Với một Particle System **phát đều, không burst, không sub-emitter**, nếu tốc độ phát là `R` hạt/giây và mỗi hạt tồn tại trung bình `L` giây:

```text
N_steady ≈ R × L
```

Ví dụ `R = 60` hạt/giây và `L = 1,5` giây thì một hệ đạt khoảng **90 hạt sống** khi đã chạy ổn định. Nếu có **12 hiệu ứng** cùng hoạt động, chúng có thể chứa khoảng **1.080 hạt** trước khi xét burst, giới hạn `maxParticles` và các hệ con.

Đây là **ước lượng**, không phải số đếm tuyệt đối: emission theo khoảng cách, lifetime ngẫu nhiên, burst, va chạm giết hạt sớm, loop và sub-emitter có thể làm kết quả khác. Để biết số hạt thực, dùng thống kê Particle System và công cụ profiling của Unity trong đúng kịch bản.

### 2.2. Burst không giống emission liên tục

Một vụ nổ cần “đọc” ngay trong 0,2 giây có thể dùng **một burst ngắn với sprite lớn và vòng màu tốt** thay vì 200 hạt phát đều trong nhiều giây. Ngược lại, khói kéo dài có thể phát ít hạt hơn nhưng mỗi hạt tồn tại lâu; nếu chỉ giảm Rate mà tăng Lifetime quá nhiều, số hạt sống có thể gần như không đổi.

**Giới hạn `Max Particles`** là biện pháp ngăn vượt trần, không phải giải pháp thiết kế duy nhất: khi hạt bị bỏ bớt, hiệu ứng có thể mất tâm nổ hoặc giảm chất lượng khó dự đoán. Hãy tối ưu **Rate × Lifetime**, Size, số emitter và các module trước, rồi đặt trần an toàn.

## 3. Overdraw: số pixel quan trọng không kém số particle

Một hạt dạng billboard thường vẽ thành hình chữ nhật có texture alpha. Trong pipeline trong suốt phổ biến, nhiều lớp phải blend theo thứ tự; depth buffer thường không loại bỏ được các lớp phía sau theo cách của vật opaque. Vì vậy, một sprite khói rất lớn nhưng alpha gần 0 vẫn có thể tiêu tốn pixel shading trên vùng phủ.

### 3.1. Một phép tính trực giác

Giả sử màn hình 1280 × 720 có **921.600 pixel**. Một đám khói che khoảng 40% khung hình và vùng ấy có trung bình **6 lớp transparent** được vẽ chồng:

```text
PixelsCovered ≈ 921.600 × 0,40 = 368.640 pixel
FragmentWork ≈ 368.640 × 6 = 2.211.840 lượt pixel
```

Con số **2,21 triệu** là mô hình minh họa số lượt xử lý pixel từ những lớp đó, **không phải số pixel vật lý mới** hay số liệu GPU đo được. Shader có nhiều texture sample, distortion, soft particles, lighting hoặc post-process làm chi phí thực thay đổi; phần pixel bị loại sớm cũng khác nhau theo GPU/pipeline.

Điều quan trọng: từ 6 lớp xuống 3 lớp có thể giảm mạnh công việc vẽ, **ngay cả khi tổng số hạt giảm không nhiều**. Ngược lại, giảm 50% số hạt nhưng tăng kích thước mỗi hạt gấp đôi mỗi chiều có thể khiến diện tích tổng tăng đáng kể.

### 3.2. Biện pháp giảm overdraw theo hiệu quả thị giác

| Biện pháp | Tác dụng | Rủi ro/chất lượng cần kiểm tra |
| --- | --- | --- |
| Giảm kích thước hạt trên màn hình | Giảm vùng pixel phải tô | Khói/nổ trông mỏng, mất chiều sâu. |
| Giảm số lớp hạt chồng nhau | Hạn chế blend cùng pixel | Có thể xuất hiện khoảng trống giữa các hạt. |
| Dùng texture có silhouette gọn | Bớt vùng quad vô ích nếu hình học/cắt alpha phù hợp | Alpha mềm vẫn có chi phí; alpha clip có cạnh cứng và chi phí riêng. |
| Thay nhiều hạt nhỏ bằng ít sprite được vẽ tốt | Giảm mô phỏng và số quad | Phải giữ được nhịp và cảm giác chuyển động. |
| LOD giảm khói xa camera | Ít pixel/particle cho vùng không quan trọng | Cần ngưỡng đổi cấp và chính sách effect đang phát. |
| Cắt/giới hạn particle lớn sát camera | Tránh một hạt chiếm toàn màn hình | Cẩn thận không làm biến mất hiệu ứng quan trọng. |
| Rút ngắn thời gian hạt tồn tại ở đoạn alpha rất thấp | Giảm lớp dư cuối vòng đời | Fade-out có thể đột ngột nếu chỉnh thiếu kiểm tra. |
| Giảm sample/lighting trong shader | Giảm chi phí trên mỗi fragment | Có thể mất soft edge, chiếu sáng hoặc độ đẹp vật liệu. |

**Không mặc định dùng alpha clipping sẽ rẻ hơn alpha blending trên mọi thiết bị.** Alpha test/clip có thể tăng aliasing, thay đổi sorting và chi phí GPU; cần đo với đúng shader và pipeline. Tương tự, particle **Additive** có thể trông sáng hơn nhưng vẫn gây overdraw nếu rất nhiều lớp chồng nhau.

### 3.3. Soft particles, distortion và bloom

- **Soft particles** giúp giao giữa hạt và hình học bớt sắc, thường cần thông tin scene depth và thêm phép tính/sample. Nếu dự án URP không bật depth texture hoặc shader không hỗ trợ, hiệu ứng có thể khác Editor.
- **Distortion/refraction** có thể cần lấy mẫu scene color hoặc pass riêng; nó làm tăng băng thông và số render target ở những cấu hình nhất định. Tránh dùng méo màn hình cho hàng trăm hạt bé không ai nhìn thấy.
- **Bloom** là hiệu ứng hậu kỳ tạo quầng sáng; không tự biến hạt có nhiều alpha thành miễn phí. Hạt quá sáng/nhiều lớp có thể bệt trắng và khó đọc gameplay.
- **Lit particles** có thể tạo cảm giác ăn nhập cảnh 3D, nhưng nhiều đèn, shader phức tạp và bóng có thể làm chi phí tăng; thử Unlit cho effect thứ cấp nếu art direction cho phép.

Khi một hiệu ứng chạy tốt ở 1080p nhưng giảm FPS mạnh ở độ phân giải cao, hãy nghi **fill rate/pixel shading** trước khi chỉ giảm Update trong C#.

## 4. Particle System và Visual Effect Graph: chọn đúng công cụ

| Đặc điểm | Built-in Particle System (Shuriken) | Visual Effect Graph |
| --- | --- | --- |
| Điểm mạnh | Dễ tích hợp GameObject, module CPU, emission, collision, events và prefab gameplay | Mô phỏng số lượng lớn trên GPU ở cấu hình hỗ trợ, node graph linh hoạt, nhiều output. |
| Phù hợp | Đạn bắn, va chạm, khói nhỏ, VFX tương tác sát gameplay, số lượng vừa phải | Mưa/sương/bụi dày, hiệu ứng quy mô lớn, GPU particles khi nền tảng đáp ứng. |
| Chi phí cần đo | Main thread/worker simulation, Renderer, scripts, overdraw | GPU simulation, buffer, GPU memory, output rendering/overdraw và đồng bộ CPU-GPU. |
| Kiểm tra vòng đời | `Play`/`Stop`/`Clear`, `IsAlive`, pooling GameObject | `VisualEffect` lifecycle, bounds, events, resource buffers, hỗ trợ package/graphics API. |
| Khả năng dùng trên thiết bị | Rộng, nhưng shader/module cũng có giới hạn nền tảng | Tùy Unity version, SRP, graphics API, compute shader/thiết bị; phải xác minh build. |

**Không đồng nhất “GPU simulation” với “không tốn CPU/GPU”.** VFX Graph có thể giảm gánh nặng cập nhật rất nhiều hạt trên CPU nhưng vẫn tốn fill rate, bộ nhớ buffer, draw calls và băng thông. Một hiệu ứng chỉ có 10 hạt nhưng shader distorting full-screen vẫn có thể đắt hơn 1.000 hạt rất nhỏ.

Với nhu cầu gameplay chính xác như sát thương, va chạm thực, trạng thái đạn và quyết định AI, hãy giữ **logic gameplay** tách khỏi hạt chỉ phục vụ trình diễn. Kết quả collision/event trong VFX không nên là nguồn duy nhất quyết định HP nếu hệ thống gameplay cần tính xác định và tính nhất quán mạng.

## 5. Xem ngân sách từ một Prefab VFX

Ví dụ thiết kế hiệu ứng `EnemyHitVFX.prefab` khi một kẻ địch trúng đạn:

| Thành phần | Cấu hình thử đầu | Vai trò |
| --- | --- | --- |
| Burst tia lửa | 16 hạt, lifetime 0,2–0,45 s | Phản hồi tức thì về hướng va chạm. |
| Khói nhỏ | 8 hạt, lifetime 0,7–1,1 s | Giữ dấu vết va chạm ngắn. |
| Flash sprite | 1 quad rất ngắn | Làm rõ thời điểm tác động. |
| Âm thanh | Một clip qua pool/audio manager | Phản hồi thính giác; vòng đời riêng VFX. |

Đây là **dữ liệu prototype**, không phải thông số Unity bắt buộc. Nếu có 25 cú trúng đòn trong 0,5 giây, chỉ tính số hạt được tạo bởi hai emitter đã là `25 × (16 + 8) = 600` hạt, nhưng **số hạt sống tại cùng một frame** phụ thuộc lifetime và thời điểm spawn. Nếu mỗi hit tạo thêm ba sub-emitter không giới hạn, ngân sách có thể vượt dự tính.

### Cách tối ưu theo mức quan trọng

1. **Primary cue:** giữ tia lửa hoặc flash giúp người chơi nhận biết đã trúng.
2. **Secondary cue:** giảm khói, bụi, mảnh vỡ khi màn hình đông NPC.
3. **Tertiary cue:** bỏ distortion, decal/phản chiếu hoặc hạt li ti khi thiết bị yếu.

Không cắt mọi hiệu ứng cùng tỷ lệ: nếu giảm cùng lúc flash, hit marker và âm thanh, game có thể mất khả năng đọc trạng thái chiến đấu dù FPS tốt hơn.

## 6. Phạm vi cập nhật: nhìn thấy, mô phỏng và cần tồn tại là ba việc khác nhau

**Camera frustum culling** loại phần tử khỏi lượt render khi chúng ngoài khung nhìn theo bounds của Renderer. Nhưng **không render** chưa chắc **không simulate**. Ngoài ra, một hệ hiệu ứng còn có thể làm gameplay, audio hoặc phát sinh object khác dù camera không thấy.

| Trường hợp | Hành vi cần quyết định |
| --- | --- |
| Vụ nổ ngắn hoàn toàn ngoài camera | Có thể bỏ effect thị giác; gameplay sát thương vẫn chạy độc lập. |
| Khói trang trí ngoài camera | Có thể giảm emission, tạm dừng mô phỏng hoặc dùng cấp LOD thấp. |
| Đường đạn được dùng làm logic va chạm | Không tắt logic chỉ vì Particle Renderer bị cull; tách mô phỏng đạn và VFX. |
| Hạt tồn tại lâu rồi camera quay lại | Có cần thấy hạt đã “già đi” trong thời gian ngoài camera không? |
| Mưa toàn khu vực, camera dịch chuyển | Bounds phải đủ rộng hoặc dùng hệ VFX theo camera/khu vực để tránh pop bất thường. |
| Cutscene, Pause, Photo Mode | Có cần mô phỏng theo `Time.timeScale` hoặc unscaled time không? |
| Minimap, camera phụ, Scene View | Một Renderer có thể hiện trong **camera khác** dù không nằm trong camera gameplay. |

### 6.1. Particle System Culling Mode

Trong **Main module** của Particle System, các lựa chọn culling phổ biến gồm:

- `Automatic`: Unity chọn chính sách dựa trên đặc điểm hệ thống và điều kiện hỗ trợ; kiểm tra hành vi thực tế trong phiên bản đang dùng.
- `Pause`: khi hệ bị cull, có thể tạm dừng mô phỏng, rồi tiếp tục từ trạng thái đã dừng.
- `Pause And Catch-up`: tạm dừng khi cull và cố mô phỏng bù thời gian khi xuất hiện lại; có thể tạo chi phí lúc quay camera trở lại.
- `Always Simulate`: duy trì mô phỏng dù không nhìn thấy; phù hợp khi trạng thái phải liên tục, nhưng tốn tài nguyên hơn trong nhiều trường hợp.

Tên và hành vi chi tiết phụ thuộc phiên bản và module của Particle System. **Không** bật `Always Simulate` cho mọi bụi nền “cho chắc”; cũng không chọn `Pause` cho hạt cần phản ánh thời gian thực khi quay lại nếu điều đó gây cảm giác đóng băng.

Đối với hiệu ứng ngoài camera và được phép bỏ hẳn, ngừng **phát thêm** hạt có thể là lựa chọn tốt hơn việc bắt mô phỏng mọi hạt để rồi không render. Nếu đang có hạt sống, `StopEmitting` cho chúng hoàn tất tự nhiên, còn `StopEmittingAndClear` loại bỏ ngay; khác biệt này tác động cảm giác người chơi.

### 6.2. Bounds và VFX Graph

VFX Graph và Particle System đều cần thông tin phạm vi không gian để quyết định culling/render, nhưng **bounds không phải vùng gây sát thương gameplay**.

Với VFX Graph, cấu hình bounds có thể do graph/hệ thống tự xác định hoặc đặt thủ công, tùy phiên bản và khả năng của graph. Một vùng bounds **quá nhỏ** có thể khiến hiệu ứng biến mất khi hạt bay ra ngoài bounds; **quá lớn** giữ hiệu ứng trong danh sách cần xét ngay khi phần hình nhìn thấy rất nhỏ.

Ví dụ một vòi phun nước văng rộng 20 m không nên dùng bounds đúng bằng vòi phun 1 m. Ngược lại, không đặt bounds rộng bằng cả level cho tất cả VFX, vì như vậy culling mất giá trị. Cần kiểm tra khi camera đứng cạnh, quay lưng rồi quay lại và khi VFX xuất hiện qua camera phụ.

`Renderer.isVisible` không phải tín hiệu chắc chắn về “người chơi có nhìn thấy effect hay không”: trong Editor, Scene View và các camera khác cũng có thể ảnh hưởng; sự kiện hiển thị và trạng thái phụ thuộc pipeline. Với tối ưu gameplay, nên dùng **khoảng cách, vùng quan tâm và quy tắc thiết kế** thay vì tắt/bật hiệu ứng mỗi khi `isVisible` đổi.

## 7. C# giảm emission theo khoảng cách theo nhịp lấy mẫu

Một cách tối ưu dễ kiểm soát là thay đổi **số hạt mới** theo khoảng cách tới camera/người chơi, mà không can thiệp vào logic gameplay hoặc chuyển động của hạt đã được phát. Ví dụ dưới đây quản lý các `ParticleSystem` trong cùng Prefab và chỉ tính khoảng cách mỗi 0,35 giây, không mỗi frame.

### `ParticleEmissionDistanceLOD.cs`

```csharp
using UnityEngine;

public sealed class ParticleEmissionDistanceLOD : MonoBehaviour
{
    [SerializeField] private Transform viewer;
    [SerializeField] private ParticleSystem[] systems;
    [SerializeField, Min(0.05f)] private float sampleInterval = 0.35f;
    [SerializeField, Min(0.1f)] private float nearDistance = 12f;
    [SerializeField, Min(0.1f)] private float farDistance = 30f;
    [SerializeField, Range(0f, 1f)] private float mediumRate = 0.45f;
    [SerializeField, Range(0f, 1f)] private float distantRate = 0f;

    private float[] originalRateMultipliers;
    private float nextSample;

    private void Awake()
    {
        if (systems == null || systems.Length == 0)
            systems = GetComponentsInChildren<ParticleSystem>(true);

        originalRateMultipliers = new float[systems.Length];
        for (int i = 0; i < systems.Length; i++)
        {
            if (systems[i] == null) continue;
            originalRateMultipliers[i] =
                systems[i].emission.rateOverTimeMultiplier;
        }
    }

    private void OnEnable()
    {
        nextSample = 0f;
    }

    private void Update()
    {
        if (viewer == null || Time.unscaledTime < nextSample) return;
        nextSample = Time.unscaledTime + sampleInterval;

        float sqrDistance =
            (viewer.position - transform.position).sqrMagnitude;
        float nearSqr = nearDistance * nearDistance;
        float farSqr =
            Mathf.Max(nearDistance, farDistance);
        farSqr *= farSqr;

        float multiplier = sqrDistance <= nearSqr ? 1f :
            sqrDistance <= farSqr ? mediumRate : distantRate;

        for (int i = 0; i < systems.Length; i++)
        {
            ParticleSystem ps = systems[i];
            if (ps == null) continue;

            var emission = ps.emission;
            emission.rateOverTimeMultiplier =
                originalRateMultipliers[i] * multiplier;
        }
    }

    private void OnDisable()
    {
        if (systems == null || originalRateMultipliers == null)
            return;

        for (int i = 0; i < systems.Length; i++)
        {
            ParticleSystem ps = systems[i];
            if (ps == null) continue;

            var emission = ps.emission;
            emission.rateOverTimeMultiplier =
                originalRateMultipliers[i];
        }
    }
}
```

**Sử dụng:** gắn vào root của một Prefab VFX **lặp liên tục** như bụi/khói nền; gán `viewer` là camera gameplay hoặc Transform người chơi; chọn hệ cần điều khiển ở `systems`. Đưa ba mốc khoảng cách vào Inspector, chạy trên build và kiểm tra emission thật khi camera tiến/lùi.

**Giới hạn quan trọng của ví dụ:**

- Chỉ điều chỉnh `rateOverTimeMultiplier`. Nó không tự giảm **Burst**, `Rate over Distance`, sub-emitter, kích thước hạt, collision hay pixel shader. Nếu hệ dùng chỉ Burst và Rate over Time bằng 0, script **không giúp giảm số hạt**.
- Tác động lên những **hạt sắp phát**, không xóa hạt đang sống. Vì vậy vùng xa có thể vẫn còn nhiều hạt trong một khoảng bằng lifetime.
- `Time.unscaledTime` dùng cho lịch kiểm tra LOD kể cả lúc Pause, còn simulation của Particle System có thể tuân theo clock khác. Chọn chính sách Pause cho gameplay, không suy rằng thay emission sẽ làm hiệu ứng tiếp tục phát.
- Một script khác cùng điều chỉnh emission trên những Particle System đó sẽ tranh quyền sở hữu và giá trị reset không còn đúng. Chỉ định một nơi điều phối quality/LOD.
- Với camera di chuyển qua lại quanh ngưỡng 12/30 m, LOD có thể đổi liên tục; trong game thật nên thêm **hysteresis** (hai khoảng cách vào/ra khác nhau) hoặc nội suy rate để tránh “pop”.
- Mẫu phù hợp prototype/ít đối tượng. Với hàng nghìn Prefab, gom phép kiểm tra khoảng cách vào một manager, phân nhóm theo frame và tránh để mỗi effect có một `Update` riêng.

## 8. Pooling: giảm spike `Instantiate` và `Destroy` của hiệu ứng ngắn

Một vụ nổ có thể kết thúc sau 0,8 giây, nhưng khi hàng trăm vụ xảy ra, liên tục `Instantiate` và `Destroy` prefab sẽ gây chi phí tạo/hủy GameObject, Component và cấp phát runtime. **Object pooling** giữ một số instance để sử dụng lại.

**Pooling không tự giảm overdraw**: nếu 50 vụ nổ cùng phát tại một chỗ, GPU vẫn phải vẽ 50 vụ nổ. Pool chỉ giúp kiểm soát chi phí vòng đời object và số instance tối đa; muốn giảm quá tải hình ảnh cần thêm giới hạn effect đồng thời, LOD và phân loại mức quan trọng.

### `PooledOneShotVFX.cs`: một effect biết lúc nào hoàn tất

Đặt script lên root của Prefab chứa `ParticleSystem` chính và các hệ con. Các Particle System của one-shot này phải **không loop vô hạn**.

```csharp
using System;
using UnityEngine;

public sealed class PooledOneShotVFX : MonoBehaviour
{
    [SerializeField] private ParticleSystem root;

    private Action<PooledOneShotVFX> onComplete;
    private bool playing;

    private void Awake()
    {
        if (root == null)
            root = GetComponentInChildren<ParticleSystem>(true);
    }

    public void PlayAt(
        Vector3 position, Action<PooledOneShotVFX> completed)
    {
        if (root == null) return;

        transform.position = position;
        onComplete = completed;
        gameObject.SetActive(true);
        root.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
        root.Play(true);
        playing = true;
    }

    private void Update()
    {
        if (!playing || root == null || root.IsAlive(true)) return;

        playing = false;
        Action<PooledOneShotVFX> callback = onComplete;
        onComplete = null;
        callback?.Invoke(this);
    }

    private void OnDisable()
    {
        playing = false;
        onComplete = null;
    }
}
```

### `OneShotVFXPool.cs`: quản lý số instance tối đa

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class OneShotVFXPool : MonoBehaviour
{
    [SerializeField] private PooledOneShotVFX prefab;
    [SerializeField, Min(1)] private int capacity = 24;

    private readonly Queue<PooledOneShotVFX> available =
        new Queue<PooledOneShotVFX>();
    private int created;

    public bool TryPlay(Vector3 worldPosition)
    {
        if (prefab == null) return false;

        PooledOneShotVFX effect;
        if (available.Count > 0)
        {
            effect = available.Dequeue();
        }
        else if (created < capacity)
        {
            effect = Instantiate(prefab, transform);
            effect.gameObject.SetActive(false);
            created++;
        }
        else
        {
            // Đã đầy ngân sách: bỏ qua VFX thứ cấp.
            return false;
        }

        effect.PlayAt(worldPosition, ReturnToPool);
        return true;
    }

    private void ReturnToPool(PooledOneShotVFX effect)
    {
        if (effect == null) return;
        effect.gameObject.SetActive(false);
        available.Enqueue(effect);
    }
}
```

**Cách áp dụng:** tạo `HitVFXPool` trong Scene, gán Prefab `PooledOneShotVFX` và `capacity = 24`; code combat gọi `TryPlay(hitPoint)`. Nếu pool đầy, hàm trả `false` nhưng logic sát thương vẫn phải xảy ra. Bộ phát âm thanh, camera shake hoặc UI hit marker có thể có chính sách ngân sách riêng, không ràng buộc vào việc tạo được particle.

**Phạm vi mẫu:** chỉ dành cho one-shot có vòng đời rõ, không dành cho khói loop vĩnh viễn. `IsAlive(true)` xét cả các Particle System con để tránh trả object về pool khi sub-emitter còn sống. Nếu prefab có script ngoài Particle System phát âm thanh, decal hoặc animation, manager cần chờ/dọn các thành phần đó theo hợp đồng vòng đời tương ứng.

Một pool có thể **prewarm** số lượng nhỏ khi mở màn để tránh spike lúc combat đầu tiên, nhưng prewarm cũng làm tăng **thời gian load ban đầu và bộ nhớ thường trú**. Nên đo `Awake`/`OnEnable`, số instance đỉnh và memory thay vì tự động tạo 500 prefab ngay khi Scene bắt đầu.

## 9. Giảm số lượt cập nhật bằng ngân sách VFX

Khi màn hình đông, phải điều phối **effect nào được ưu tiên**:

| Mức ưu tiên | Ví dụ | Chính sách khi quá tải |
| --- | --- | --- |
| **Cần thiết để đọc gameplay** | Đạn trúng, nguy hiểm sắp nổ, telegraph tấn công | Giữ dấu hiệu rõ; có thể thay phiên bản nhẹ hơn chứ không bỏ hoàn toàn. |
| **Tạo cảm giác hành động** | Tia lửa phụ, vệt đạn, bụi khi đáp đất | Giảm hạt, rút ngắn lifetime, giới hạn đồng thời. |
| **Trang trí môi trường** | Bụi nền xa, hạt lơ lửng, sương ở khu không quan sát | LOD mạnh, tạm dừng/giảm emission hoặc bỏ hoàn toàn nếu hợp lý. |

Một **VFX budget manager** có thể xét đồng thời khoảng cách, số VFX đang chạy, tầm quan trọng gameplay, độ lớn trên màn hình và quality level. Ví dụ chỉ cho phép 24 one-shot cùng lúc, ưu tiên marker nguy hiểm trước bụi trang trí; khi đông quá, dùng một effect “đám khói chung” thay vì 10 đám khói riêng nếu bố cục phù hợp.

### Những việc nên giảm trước khi tắt simulation hoàn toàn

1. Giảm phát hạt trong vùng xa hoặc ngoài vùng quan tâm.
2. Rút ngắn lifetime và giảm kích thước của hạt **ít quan trọng** để giảm cả số hạt và overdraw.
3. Giảm module noise/collision/trails/sub-emitter ở preset chất lượng thấp.
4. Đặt culling mode theo yêu cầu nhất quán khi camera trở lại.
5. Với hiệu ứng vô hình không liên quan gameplay, bỏ request tạo mới trước khi cần tạo GameObject/pool instance.

Đừng dùng `SetActive(false)` trên một parent vừa chứa hạt trang trí vừa chứa script gameplay quan trọng. Cũng không đặt toàn bộ VFX dưới một GameObject bị tắt khi Pause nếu việc tắt đó vô tình hủy trạng thái gameplay hoặc reset timeline/coroutine.

## 10. Đo bằng Unity Profiler, Frame Debugger và công cụ GPU

### 10.1. Dấu hiệu phân biệt CPU-bound và GPU-bound

| Quan sát | Khả năng cần kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| CPU frame time tăng theo số Particle System, kể cả ít pixel phủ | Mô phỏng, script Update, collision/noise, spawn/Destroy | Xem CPU Profiler, module ParticleSystem và Timeline. |
| GPU frame time tăng mạnh khi hạt chiếm gần hết màn hình | Transparent overdraw, shader, depth/color sampling, bloom | Giảm particle size/lớp chồng, so Shader Unlit và GPU capture. |
| Spike ngắn lúc rất nhiều vụ nổ xuất hiện | Burst, Instantiate, shader warm-up, allocation, upload | Đo frame xuất hiện, thử pool và giảm burst, xem CPU/GPU riêng. |
| FPS giảm dù particle count thấp | Quad rất lớn, distortion full-screen, render pass | Xem Frame Debugger, shader complexity và render target. |
| Camera quay đi vẫn tốn CPU | Simulation ngoài camera, script LOD Update, `Always Simulate` | Kiểm tra culling mode/bounds và profiling khi ngoài khung nhìn. |
| Camera quay lại gây hitch | PauseAndCatchup, cập nhật/batch VFX đột ngột | So các culling mode, giảm lượng effect đồng thời. |
| RAM/VRAM tăng sau nhiều lượt bắn | Pool quá lớn, Material instance, texture/buffer giữ tham chiếu | So Memory Profiler snapshot và lifecycle release. |

**Unity Profiler:** ghi cả **CPU Usage/Timeline**, Rendering, Memory và GPU (khi nền tảng hỗ trợ). Với GPU, đôi khi cần công cụ thiết bị như Android GPU Inspector, Xcode GPU tools hoặc RenderDoc để xem fill rate/pixel shader. Trong Frame Debugger, kiểm tra số pass vẽ hạt, blend và thứ tự; đừng xem một draw call là một số đo trực tiếp của overdraw.

**Editor Game View không đại diện cho Player build:** có overhead Editor và Scene View có thể khiến những tính năng culling/visibility khác thực tế. Với Android/iOS, kiểm tra cả graphics API, texture compression, render resolution, thermal throttling và chế độ pin.

### 10.2. Quy trình đo A/B có thể lặp lại

1. Chốt một Scene và camera path; giữ cùng số NPC, chất lượng shadow, resolution, shader và thời lượng combat.
2. Ghi **baseline không có VFX**: median/P95 frame time CPU/GPU, allocation và peak memory.
3. Bật **một loại VFX**, đo riêng; sau đó tăng dần số effect đồng thời.
4. Thay **một tham số**: Rate/Lifetime, Size, soft particles, shader, culling mode hoặc pool capacity; đo lại cùng kịch bản.
5. Test khi camera **gần, xa, quay lưng và quay lại** để đánh giá culling, bounds và simulation consistency.
6. Ghi kết quả trên ít nhất một thiết bị mục tiêu cấu hình thấp và một build tương đương phát hành; không chỉ kết luận từ Development Build có Deep Profiling.

Với mục tiêu **60 FPS**, ngân sách của **toàn bộ frame** khoảng **16,67 ms**; với 30 FPS khoảng **33,33 ms**. Không dành trọn ngân sách đó cho VFX: scene rendering, AI, animation, physics và UI vẫn dùng chung thời gian. Đặt chỉ tiêu **tăng thêm cho VFX** dựa trên thiết bị và thời điểm combat đông nhất.

## 11. Ma trận kiểm thử tối ưu VFX

Tạo Scene `VFXStressLab` có Player Camera, khu combat và các điểm spawn cố định. Chọn cùng một seed cho các lần thử để vị trí nổ giống nhau. Test các mốc **1 / 10 / 30 / 60 hiệu ứng đồng thời**; đây là tải thử minh họa, không phải giới hạn chuẩn của Unity.

| Ca | Điều kiện | Cần ghi |
| --- | --- | --- |
| A | Một vụ nổ tại giữa màn hình | Tổng hạt, tuổi hạt, chất lượng silhouette và frame time. |
| B | 30 vụ nổ không pool | CPU spike, GC/allocation, số Instance trong Scene. |
| C | 30 vụ nổ dùng pool | Chênh CPU/GC, chất lượng VFX, số hiệu ứng bị bỏ do đầy capacity. |
| D | Cùng hạt, tăng Size gấp đôi | GPU time/overdraw; xác định ảnh hưởng pixel coverage. |
| E | Giữ Size, giảm Rate/Lifetime | Hạt sống và chi phí simulation, mật độ khói trong gameplay. |
| F | Khói lớn che 40% khung hình, nhiều lớp | GPU time, shader samples, readability của đối tượng phía sau. |
| G | Camera quay lưng rồi quay lại | `Pause`/`PauseAndCatchup`/`AlwaysSimulate`, pop và hitch. |
| H | VFX Graph bounds nhỏ/rộng | Hiện tượng biến mất sớm hoặc không được cull; số lượt render. |
| I | Cùng effect ở cự ly 5/20/50 m | LOD emission và thời điểm chuyển cấp; không phá tín hiệu combat. |
| J | Bật/tắt soft particles/distortion/bloom | Chênh GPU frame time và chất lượng vùng tiếp xúc. |
| K | Load/unload Scene 10 lần, pool tạo tối đa | Memory/Material/Prefab còn giữ và khả năng tái sử dụng. |
| L | Build trên thiết bị 30/60 FPS thực tế | P95/P99 frame time, CPU/GPU, nhiệt và peak memory theo thiết bị. |

**Không đo một chỉ số duy nhất:** hệ thống có thể giữ được 60 FPS trung bình nhưng tạo spike 100 ms mỗi khi hàng loạt burst xuất hiện. Ngược lại, giảm particle count có thể cải thiện CPU nhưng GPU vẫn nghẽn bởi một màn khói lớn. Nên lưu cả biểu đồ frame time và ảnh/video để đối chiếu chất lượng hình.

## 12. Chẩn đoán lỗi sau khi tối ưu

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Hiệu ứng không xuất hiện xa camera | LOD rate bằng 0, bounds hoặc culling mode | Tắt LOD từng bước, xem bounds/Renderer và camera nào đang dùng. |
| Hạt “đóng băng” khi camera quay lại | `Pause` culling mode | So với `PauseAndCatchup` hoặc `AlwaysSimulate` theo thiết kế. |
| Quay lại camera tạo spike | Catch-up simulation hoặc đồng loạt spawn/refresh | Profile frame quay lại, đổi culling/giảm effect đồng thời. |
| Rate đã giảm mà số hạt vẫn nhiều | Lifetime dài, Burst, Rate over Distance hoặc Sub Emitters | Xem từng Emission source và hạt sống. |
| VFX còn mờ nhưng vẫn tốn GPU | Alpha rất thấp trên quad lớn; overdraw nhiều lớp | Xem texture, Size over Lifetime, cắt bớt đoạn fade không cần. |
| Pool báo đầy dù thấy ít hiệu ứng | Hệ còn loop, IsAlive luôn true, object không trả về pool | Kiểm tra `Main.loop` và vòng đời sub-emitter/child. |
| VFX bị mất ngay sau reuse | Không Clear/Stop trước Play, parent bị vô hiệu hóa hoặc animation reset | Log vòng đời, thử từng prefab, xác nhận Root Particle System. |
| CPU cao vì 1.000 script LOD | Mỗi GameObject có Update và truy cập nhiều Component | Dùng manager tập trung, stagger khoảng kiểm tra. |
| VFX Graph biến mất sớm | Bounds không chứa vùng hạt di chuyển | Nới bounds đủ thật, kiểm tra camera path. |
| VFX Graph không chạy trên thiết bị | Compute/graphics API/pipeline/package không hỗ trợ đầy đủ | Kiểm tra Player log và ma trận hỗ trợ nền tảng trước khi chọn giải pháp. |
| Sát thương không còn khi giảm VFX | Gameplay phụ thuộc sự kiện của particle bị cull/không spawn | Tách gameplay hit detection khỏi hiệu ứng trình diễn. |
| Hình quá tối/khác trên mobile | Shader/texture format, blend, post-process, color space | So build thật và render pipeline target. |

Khi cần tìm nguyên nhân, giảm độ phức tạp theo thứ tự: **hệ chỉ có một emitter → một Material Unlit đơn giản → bỏ collision/noise/trails → thử camera gần/xa → thêm lần lượt từng module**. Phép cô lập như vậy thường rõ ràng hơn việc đổi năm tham số cùng lúc.

## 13. Bài tập vận dụng: combat có khói dày trên điện thoại

**Bối cảnh:** game Unity 3D dùng URP, có **20 kẻ địch**. Mỗi kẻ địch có một Particle System khói đang phát đều **50 hạt/giây**, lifetime trung bình **2 giây**. Khi bị trúng đòn, kẻ địch còn phát một burst **24 hạt**, lifetime 0,3 giây. Trong tình huống xấu nhất, **10 kẻ địch** nhận đòn gần như đồng thời; một số đám khói che khoảng 40% màn hình với trung bình 6 lớp transparency. Thiết bị mục tiêu 30 FPS.

### Yêu cầu

1. Tính **số hạt sống xấp xỉ** của 20 hệ khói khi ổn định, không tính các nguồn phát phụ. Tính số hạt burst được tạo bởi 10 lần trúng đòn.
2. Nếu giảm rate từ 50 xuống **25 hạt/giây** và lifetime từ 2 xuống **1,5 giây**, tính lại số hạt khói ổn định và phần trăm giảm.
3. Với khung hình 1280 × 720, khói phủ 40% ảnh và có 6 lớp trong suốt, ước lượng lượt xử lý pixel trong vùng theo mô hình mục 3. Giải thích vì sao kết quả không phải GPU timing thật.
4. Đề xuất ba cấp VFX LOD ở khoảng cách 0–12 m, 12–30 m và xa hơn 30 m, vẫn giữ **hit feedback chính** nhưng giảm khói trang trí.
5. Thiết kế pool tối đa 24 burst; giải thích điều gì xảy ra khi 30 sự kiện phát cùng lúc và vì sao sát thương gameplay không được phụ thuộc kết quả pool.
6. Viết ma trận thử gồm baseline, 20 smoke, 10 hit, 30 hit, camera quay lưng/rồi quay lại, thử 30 FPS thực và so CPU/GPU trên điện thoại.

### Tự đối chiếu

- Khói ban đầu: `20 × 50 × 2 = 2.000` hạt sống xấp xỉ ở trạng thái ổn định; 10 hit tạo thêm `10 × 24 = 240` hạt burst. **Không cộng mặc định 240 vào mọi frame** vì chúng chỉ sống khoảng 0,3 giây và xuất hiện theo thời điểm.
- Cấu hình mới: `20 × 25 × 1,5 = 750` hạt, giảm `(2.000 − 750) / 2.000 = 62,5%` số hạt sống ước lượng. Đừng kết luận GPU cũng giảm đúng 62,5% nếu Size/overdraw không thay.
- Mô hình overdraw: `1280 × 720 × 0,4 × 6 = 2.211.840` lượt pixel từ các lớp đã giả định, chưa phản ánh shader/sample/early reject/driver/GPU thực.
- Giữ dấu hit rõ cho đối tượng gần; hạ rate/lifetime/sprite size của khói ở khoảng giữa, không phát khói ở xa nếu gameplay cho phép; thêm hysteresis ở ngưỡng chuyển cấp.
- Pool 24 instance có thể bỏ **6 request VFX thứ cấp** khi 30 hit đến cùng lúc và chưa instance nào rảnh; damage vẫn phải được xử lý bởi hệ combat.
- Một phương án tối ưu đạt khi **giảm frame time CPU/GPU hoặc spike có đo được**, vẫn có phản hồi trúng đòn, không pop khó chịu khi camera quay lại và không giữ memory không kiểm soát qua các lần unload/reload.

## 14. Checklist trước khi phát hành

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã phân biệt phát hạt, hạt sống và số hạt bị render chưa? | Có rate/lifetime/burst và quan sát particle count thực. |
| Có đo overdraw thay vì chỉ giảm số hạt không? | Có GPU frame time, vùng pixel phủ và thử Size/shader. |
| Bounds và culling mode đã được kiểm tra chưa? | Không mất VFX sớm, không tạo hitch khó chịu khi quay camera lại. |
| Có LOD theo khoảng cách và tầm quan trọng không? | VFX gameplay chính vẫn rõ; VFX trang trí giảm tải khi đông. |
| Có giới hạn hiệu ứng đồng thời và pool phù hợp không? | Không spike Instantiate/Destroy, không giữ quá nhiều instance nhàn rỗi. |
| Có tách gameplay ra khỏi rendering VFX chưa? | Damage/collision không phụ thuộc việc hạt bị cull hoặc không được spawn. |
| Đã kiểm tra Particle System/VFX Graph đúng nền tảng chưa? | Có test Player build, pipeline, graphics API và shader tương thích. |
| Đã đo Scene thật trên thiết bị thấp nhất chưa? | Có baseline, CPU/GPU, P95/P99, memory và phép so sánh A/B. |

**Ghi nhớ:** **nhiều hạt** không phải nguyên nhân duy nhất của một VFX đắt. Hạt tồn tại lâu làm tăng simulation, hạt lớn và trong suốt làm tăng **overdraw**, còn effect mô phỏng ngoài vùng cần thiết làm lãng phí thời gian cập nhật. Hãy bắt đầu từ **Rate × Lifetime, diện tích pixel phủ và phạm vi nhìn thấy**, sau đó chọn culling/LOD, pooling và shader theo mức quan trọng gameplay. Chỉ kết luận tối ưu thành công khi chất lượng phản hồi được giữ và chi phí đã giảm trên **Player build của thiết bị đích**.
