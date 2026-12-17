# Kiểm tra phản hồi hình ảnh rõ ràng mà không cản trở gameplay trong Unity

## 1. Vấn đề: hiệu ứng đẹp nhưng người chơi không thấy điều quan trọng

Trong một game hành động Unity, mỗi lần tấn công trúng đích có thể tạo tia lửa, đốm sáng, số sát thương và hiệu ứng rung màn hình. Nếu tất cả xuất hiện cùng lúc, người chơi biết đòn đánh có tác động nhưng lại không nhìn thấy đòn phản công của boss. Ngược lại, nếu hiệu ứng quá nhỏ hoặc quá muộn, họ không phân biệt được **đánh trúng**, **đánh hụt** và **đòn bị chặn**.

Bài thuộc chương **Hiệu ứng hình ảnh** của module **GAME_UNITY**: kết hợp scene, GameObject/prefab, C# và MonoBehaviour, renderer, Particle System/VFX, UI và đo hiệu năng trên thiết bị đích. Mục tiêu không phải tối đa số hạt hay độ sáng, mà là tạo **phản hồi dễ hiểu, đúng thời điểm và không làm giảm khả năng điều khiển**.

Sau bài học, bạn có thể:

- Thiết kế phản hồi hình ảnh cho các sự kiện **hit, hurt, block, pickup, warning, cooldown**.
- Đánh giá một hiệu ứng theo **thời gian xuất hiện, mức nổi bật, diện tích che khuất, khả năng phân biệt và chi phí render**.
- Chọn giữa **Particle System, Visual Effect Graph, shader, animation và UI** theo phạm vi hiệu ứng.
- Giữ hệ thống sát thương, va chạm và thành công của hành động **độc lập với việc VFX có được phát hay không**.
- Tạo pool Particle System và hit marker UI bằng C#, có giới hạn số instance để tránh spam.
- Thiết lập kiểm thử theo các tình huống gameplay thực, nhiều tốc độ khung hình, màn hình dọc và thiết bị cấu hình thấp.

## 2. Một phản hồi có ba tầng ý nghĩa

Khi thiết kế VFX, trước hết xác định **thông tin mà người chơi phải nhận**, sau đó mới chọn màu sắc và hình học.

| Tầng phản hồi | Câu hỏi người chơi | Ví dụ | Ưu tiên |
| --- | --- | --- | --- |
| **Dự báo (anticipation)** | Chuyện gì sắp xảy ra? | Vòng cảnh báo AOE trước khi boss đập đất | Nhìn thấy sớm, không lẫn với hit effect |
| **Xác nhận (confirmation)** | Hành động vừa có kết quả gì? | Hit marker khi damage được áp dụng, spark ở vị trí va chạm | Ngắn, rõ, xuất hiện gần thời điểm kết quả |
| **Hệ quả (consequence)** | Trạng thái game đã thay đổi thế nào? | Thanh HP giảm, lá chắn vỡ, item vào kho | Trạng thái bền vững, không chỉ lóe sáng trong vài frame |

Ví dụ một đòn kiếm trúng giáp có thể có **tia lửa nhỏ** để xác nhận tiếp xúc, âm “clang” để phân biệt block và **HP không đổi**. Nếu game vẫn hiển thị cùng hit marker “gây sát thương” cho cả block và damage thì phản hồi đang nói sai trạng thái.

**Quy tắc cốt lõi:** VFX là *người trình bày kết quả*, không phải *nguồn quyết định kết quả*. Logic combat xác định một cú đánh trúng hay không và có trừ HP hay không; sau khi quyết định, nó mới gửi tín hiệu cho VFX, âm thanh và UI.

```text
Input / AI
   │
   ▼
Combat / Physics / Rules
   │  tính hit, block, HP, cooldown
   ▼
Gameplay Result (nguồn sự thật)
   ├──► VFX: spark / slash / shield impact
   ├──► UI: hit marker / HP bar / pickup toast
   ├──► Audio / Haptics (nếu thiết bị hỗ trợ)
   └──► Analytics / Quest (nếu phù hợp)
```

Nếu hiệu ứng bị culling, bị bỏ qua do quá tải hoặc thiết bị không hỗ trợ shader, **HP và kết quả combat vẫn phải đúng**. Ngược lại, chỉ vì một particle chạm collider cũng chưa chắc có nghĩa mục tiêu nhận damage; va chạm projectile và quyền gây damage phải do gameplay quyết định.

## 3. Độ rõ: vị trí, hình dạng, màu sắc và thời lượng

### 3.1. Phân cấp thông tin trên màn hình

Một cách phân vùng trong game có camera theo nhân vật:

- **Vùng hành động chính:** nhân vật, tâm ngắm, hướng di chuyển và đòn tấn công sắp tới. Tránh để khói hay flash trắng chiếm liên tục.
- **Vùng HUD thiết yếu:** HP, stamina, đạn, cooldown và chỉ báo nhiệm vụ. World-space effect không nên phủ kín các vùng này khi người chơi đang cần đọc.
- **Vùng phụ trợ:** chi tiết môi trường, hiệu ứng trang trí, trail không ảnh hưởng quyết định; có thể giảm mạnh trên cấu hình thấp.

**Không có một tỷ lệ “màn hình được phép che” đúng cho mọi game.** Với shooter cần tâm ngắm rõ, vài hạt ngay giữa tâm có thể gây hại hơn một hiệu ứng lớn ở góc. Với puzzle cần đọc biểu tượng màu, vệt sáng phủ qua ô gợi ý có thể gây hiểu nhầm dù chiếm rất ít pixel.

### 3.2. Tín hiệu không được chỉ dựa vào màu

| Kết quả | Tín hiệu nên phối hợp | Phản hồi dễ gây nhầm |
| --- | --- | --- |
| Gây damage | Spark nhỏ tại hit point, hit marker hình riêng, số HP thay đổi | Chỉ một chớp đỏ |
| Critical hit | Shape/kích thước/icon khác hit thường, âm thanh khác, số sát thương rõ | Chỉ đổi đỏ sang vàng |
| Đòn bị chặn | VFX va chạm trên khiên, biểu tượng shield, âm cứng | Cùng hit marker với damage |
| Người chơi bị thương | HP bar giảm, viền màn hình nhẹ, hướng nguồn damage | Full-screen flash kéo dài che enemy |
| Nhặt vật phẩm | Icon + tên/số lượng ở HUD hoặc toast ngắn | Nổ particle tại chân nhưng kho không báo gì |
| Vùng nguy hiểm | Biên vùng và hướng đếm ngược rõ ràng | Khói trang trí trùng màu với vùng gây sát thương |

Với người chơi khó phân biệt màu, có thể dùng thêm **shape, outline, pattern, vị trí và âm thanh**, cùng tùy chọn thay đổi cường độ VFX trong Settings. Kiểm tra độ tương phản trong **cảnh tối, cảnh ngoài trời sáng và khi UI/HDR exposure thay đổi**; màu rất sáng trong Scene view không bảo đảm nhìn rõ trên màn hình điện thoại.

### 3.3. Thời gian và nhịp điệu của một feedback

Phản hồi có thể chia thành: **onset (bắt đầu) → peak (điểm nhấn) → decay (tan biến)**. Tín hiệu xác nhận nên bắt đầu gần thời điểm gameplay phát sinh kết quả, đạt độ rõ nhanh và biến mất trước khi che hành động tiếp theo.

Ví dụ **tham số khởi đầu để tự thử, không phải chuẩn bắt buộc**:

| Loại | Onset | Thời lượng tham khảo | Lưu ý |
| --- | --- | --- | --- |
| Spark đánh trúng | Ngay sau sự kiện hit confirmed | 0,15–0,35 s | Vùng nhỏ, không sáng đến mức mất hình |
| Hit marker HUD | Ngay sau confirmed damage | 0,10–0,20 s | Gọn gần tâm ngắm, không chặn raycast |
| Pickup notification | Khi giao dịch thêm vào kho thành công | 0,8–1,5 s | Gộp nhiều item cùng loại để không spam |
| Warning AOE | **Trước** thời điểm hitbox nguy hiểm | Theo thời gian telegraph của gameplay | Phải phù hợp animation và luật tránh đòn |
| Camera shake khi trúng đòn lớn | Trong cửa sổ phản hồi ngắn | Tùy cường độ và tùy chọn người chơi | Có chế độ giảm hoặc tắt |

Không dùng “sau 0,3 giây chắc chắn sẽ có damage” như nguồn luật nếu clip có speed multiplier, transition hoặc bị ngắt. Hãy để gameplay phát ra sự kiện đúng lúc và để VFX tự quản lý **thời lượng trình bày**, không sửa kết quả.

## 4. Chọn đúng công cụ để tạo phản hồi

| Công cụ Unity | Phù hợp cho | Giới hạn cần tính |
| --- | --- | --- |
| **Particle System (Shuriken)** | Spark, bụi, bụm máu cách điệu, trail ngắn, pickup effect | CPU simulation/culling + chi phí render và overdraw; cần pool với hiệu ứng lặp nhiều |
| **Visual Effect Graph** | Số lượng hạt lớn và effect phức tạp tận dụng GPU | Phụ thuộc version package, render pipeline và phần cứng; không mặc định hỗ trợ mọi thiết bị mobile |
| **Shader Graph / Material** | Dissolve, hit flash trên mesh, rim light, highlight | Shader quá phức tạp hoặc transparent lớn có thể tăng GPU time |
| **Animator/AnimationClip** | Đổi pose, squash/stretch, icon pop, animation phản ứng | Phải quản lý lúc bị ngắt và không dùng event cuối clip làm cleanup duy nhất |
| **UI (uGUI/UI Toolkit)** | Hit marker, thông báo, thanh trạng thái, cooldown | Layout, Canvas rebuild, raycast, safe area và thứ tự vẽ |
| **Camera/post-processing** | Rung nhẹ, vignette ngắn, screen tint | Tác động toàn khung; dễ làm giảm khả năng nhìn hoặc gây khó chịu |

**Particle System và VFX Graph đều tạo hình ảnh, không thay gameplay state.** Với một spark mỗi lần trúng đòn, Particle System đơn giản thường dễ kiểm thử và tái sử dụng. VFX Graph phù hợp khi dự án có hiệu ứng lớn và **đã kiểm tra hỗ trợ trên pipeline/GPU đích**; không chuyển mọi hiệu ứng nhỏ sang VFX Graph chỉ vì nhiều node hơn.

Một nguyên tắc phân phối trách nhiệm:

- **VFX world-space** nói *chuyện xảy ra ở đâu*.
- **UI screen-space** nói *kết quả đối với người chơi là gì*.
- **Animation nhân vật** nói *tư thế và phản ứng ra sao*.
- **Âm thanh/haptic** bổ trợ xác nhận khi nhìn không rõ, nhưng không nên là nguồn thông tin duy nhất.

## 5. Cấu hình Particle System để nhận ra hit mà không che màn hình

Trong scene thử `VfxFeedbackLab`, tạo một prefab `PFB_HitSpark` gồm GameObject có `ParticleSystem` và `ParticleSystemRenderer`. Gợi ý các thông số **bắt đầu để thử**:

| Nhóm | Thiết lập minh họa | Mục đích |
| --- | --- | --- |
| Main | `Looping = Off`, `Play On Awake = Off` | One-shot, chỉ phát khi nhận kết quả |
| Main | `Duration ≈ 0.25s`, `Start Lifetime ≈ 0.15–0.3s` | Hiệu ứng nhanh và tự kết thúc |
| Main | `Start Size` nhỏ theo world scale của game | Không phủ kín target hoặc tâm ngắm |
| Main | `Max Particles = 24` | Giới hạn số hạt của **một instance** |
| Emission | `Rate over Time = 0` và Burst nhỏ | Chỉ phát khi sự kiện xảy ra |
| Shape | Cone hoặc Sphere nhỏ tại hit point | Có hướng văng phù hợp surface normal |
| Color over Lifetime | Fade out dần | Giảm cảnh particle đột ngột biến mất |
| Renderer | Vật liệu Unlit/Particles hợp URP | Tránh shader không tương thích pipeline |
| Main → Stop Action | `None` nếu pool tự thu hồi | Tránh prefab tự `Destroy` khi còn thuộc pool |
| Main → Simulation Space | `World` cho spark tại điểm va chạm | Hạt không chạy theo NPC khi NPC di chuyển |

Nếu tạo effect bằng animation trên vật thể luôn gắn theo tay hoặc mắt, có thể dùng **Local Simulation Space**. Còn spark tại vị trí trúng trên tường nên thường dùng **World**. Đừng dùng simulation space sai rồi cố sửa bằng code cập nhật vị trí từng hạt.

**Cẩn trọng với vật liệu trong suốt:** Spark, smoke và decal VFX thường dùng alpha-blended/additive shaders. Nhiều Quad trong suốt chồng nhau tạo **overdraw**; shader có thể bị gọi nhiều lần trên cùng pixel dù scene chỉ có một vài GameObject. Hạn chế particle lớn và các flash trắng phủ toàn màn hình.

### 5.1. Vật cản, độ sâu và culling

- Với spark phát ngay mặt tường, cần đặt **gần bề mặt đủ hợp lý** để không bị tường che hoàn toàn, nhưng không kéo hiệu ứng ra phía camera quá xa làm mất cảm giác điểm va chạm.
- Đối với khói sát bề mặt, soft particles/depth fade có thể giúp giảm ranh giới cắt gắt **khi pipeline và depth texture hỗ trợ**, nhưng có thêm chi phí shader/depth.
- `Sorting Layer/Order in Layer` hữu ích cho sprite/particle 2D; còn VFX 3D trong suốt phụ thuộc render queue, depth và khoảng cách. Tăng queue không giải quyết được mọi trường hợp hai mesh trong suốt giao nhau.
- `Camera Culling Mask` kiểm soát layer nào được nhìn thấy. Không dùng việc ẩn VFX như cách “vô hiệu hóa” va chạm hay gameplay logic.

## 6. C# ví dụ 1: pool hiệu ứng có giới hạn số instance

Một đòn đánh diện rộng có thể làm 20 mục tiêu nhận hit trong cùng frame. Nếu mỗi hit dùng `Instantiate` + `Destroy` một prefab VFX, hệ thống tạo/huỷ object liên tục; nếu cho mọi hiệu ứng chạy vô hạn, chúng có thể chồng nhau che combat. Một **pool cố định giới hạn** giúp số instance không vượt ngân sách đã chọn.

Tạo file `HitSparkPool.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.VisualFeedback
{
    public sealed class HitSparkPool : MonoBehaviour
    {
        [SerializeField] private ParticleSystem _effectPrefab;
        [SerializeField] private Camera _gameplayCamera;
        [SerializeField, Min(0)] private int _prewarmCount = 6;
        [SerializeField, Min(1)] private int _maxInstances = 12;

        private readonly List<ParticleSystem> _effects =
            new List<ParticleSystem>();

        private void Awake()
        {
            if (_effectPrefab == null)
            {
                Debug.LogError("Chưa gán hit spark prefab.", this);
                enabled = false;
                return;
            }

            int limit = Mathf.Max(1, _maxInstances);
            for (int i = 0;
                 i < Mathf.Min(_prewarmCount, limit); i++)
            {
                CreateEffect();
            }
        }

        private ParticleSystem CreateEffect()
        {
            ParticleSystem effect =
                Instantiate(_effectPrefab, transform);

            var main = effect.main;
            main.loop = false;
            main.playOnAwake = false;
            main.stopAction = ParticleSystemStopAction.None;
            main.simulationSpace = ParticleSystemSimulationSpace.World;

            effect.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            effect.gameObject.SetActive(false);
            _effects.Add(effect);
            return effect;
        }

        public bool TryPlay(Vector3 worldPosition)
        {
            if (!isActiveAndEnabled || _effectPrefab == null)
                return false;

            // Tối ưu minh họa: không phát spark ở điểm ngoài khung.
            // Không dùng phép kiểm tra này để quyết định hit/damage.
            if (_gameplayCamera != null)
            {
                Vector3 view = _gameplayCamera.WorldToViewportPoint(
                    worldPosition);
                if (view.z <= 0f ||
                    view.x < 0f || view.x > 1f ||
                    view.y < 0f || view.y > 1f)
                    return false;
            }

            ParticleSystem chosen = null;
            foreach (ParticleSystem effect in _effects)
            {
                if (!effect.gameObject.activeSelf)
                {
                    chosen = effect;
                    break;
                }
            }

            if (chosen == null &&
                _effects.Count < Mathf.Max(1, _maxInstances))
            {
                chosen = CreateEffect();
            }

            // Hết ngân sách: bỏ qua VFX, không ảnh hưởng gameplay.
            if (chosen == null)
                return false;

            chosen.transform.SetPositionAndRotation(
                worldPosition, Quaternion.identity);
            chosen.gameObject.SetActive(true);
            chosen.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            chosen.Play(true);
            return true;
        }

        private void Update()
        {
            foreach (ParticleSystem effect in _effects)
            {
                if (effect.gameObject.activeSelf &&
                    !effect.IsAlive(true))
                {
                    effect.gameObject.SetActive(false);
                }
            }
        }

        private void OnDisable()
        {
            // Dọn các burst đang chạy khi scope/scene kết thúc.
            foreach (ParticleSystem effect in _effects)
            {
                if (effect == null) continue;
                effect.Stop(
                    true,
                    ParticleSystemStopBehavior.StopEmittingAndClear);
                effect.gameObject.SetActive(false);
            }
        }
    }
}
```

**Cách lắp vào scene:**

1. Tạo `PFB_HitSpark` chỉ chứa effect **one-shot**; tắt Looping, Play On Awake và đặt Stop Action = None **cho cả những child Particle Systems có liên quan**.
2. Tạo `VfxRoot` trong scene, gắn `HitSparkPool`; gán prefab và camera gameplay.
3. Đặt `_prewarmCount = 6` và `_maxInstances = 12`; khi game bắt đầu, sáu instance được tạo sẵn ở trạng thái inactive.
4. Hệ thống combat gọi `TryPlay(hitPoint)` **sau khi** đã xác định đòn đánh gây ra kết quả cần phản hồi.
5. Thử bắn liên tục và dùng Hierarchy/Profiler theo dõi số instance: với mẫu này, tối đa 12 instance spark thuộc pool.

**Các giới hạn phải hiểu:**

- `ParticleSystem.IsAlive(true)` kiểm tra cả hệ con; prefab phải là one-shot. Nếu child particle loop vô hạn, hiệu ứng không bao giờ được thu hồi.
- Nếu particle ở ngoài viewport, mẫu không spawn effect; **đây chỉ là tối ưu trình bày**, không kết luận đối tượng thực sự bị occlusion bởi tường. Đoạn kiểm tra một **điểm**, không phải toàn bộ bounds của particle. Nếu game có minimap hoặc nhiều camera, cần xác định camera phù hợp.
- Pool thuộc vòng đời GameObject `VfxRoot`; khi unload scene, các instance con bị hủy theo scope. Đừng giữ tham chiếu đến instance của scene đã hủy trong một singleton xuyên scene.
- Giới hạn 12 instance chỉ chặn số hệ thống **cùng tồn tại**, không tự giới hạn **24 hạt/instance × 12 instance** hay chi phí diện tích fragment. Đo overdraw và max particles riêng.
- Để ít cấp phát bất ngờ giữa combat, prewarm có thể bằng max capacity khi bộ nhớ cho phép; đổi lại tốn thời gian khởi tạo và bộ nhớ lúc load scene.

## 7. C# ví dụ 2: hit marker phản hồi kết quả đã được xác nhận

Sự kiện **ConfirmedDamage** nên đến từ gameplay sau khi điều kiện trúng, armor, miễn nhiễm và HP đã được xử lý. UI chỉ hiển thị marker nhỏ, không tự giảm HP.

Tạo một `Image` nhỏ gần tâm ngắm trong Canvas **Screen Space - Overlay**, thêm `CanvasGroup` trên chính GameObject chứa marker. Đặt `Raycast Target = Off` trên Image. Gắn script `HitFeedbackPresenter.cs`:

```csharp
using System.Collections;
using UnityEngine;

namespace MiniRunner.VisualFeedback
{
    public sealed class HitFeedbackPresenter : MonoBehaviour
    {
        [SerializeField] private HitSparkPool _sparkPool;
        [SerializeField] private CanvasGroup _hitMarker;
        [SerializeField] private AudioSource _audioSource;
        [SerializeField] private AudioClip _hitSound;
        [SerializeField] private AudioClip _criticalSound;
        [SerializeField, Min(0.02f)]
        private float _markerDuration = 0.14f;
        [SerializeField, Range(0f, 1f)]
        private float _markerAlpha = 0.85f;
        [SerializeField, Min(0f)]
        private float _minAudioInterval = 0.08f;

        private Coroutine _markerRoutine;
        private float _nextAudioTime;

        private void Awake()
        {
            if (_hitMarker == null) return;
            _hitMarker.alpha = 0f;
            _hitMarker.interactable = false;
            _hitMarker.blocksRaycasts = false;
        }

        // Chỉ được combat/gameplay gọi sau khi damage THỰC SỰ áp dụng.
        public void ShowConfirmedDamage(
            Vector3 worldHitPoint, bool critical)
        {
            if (!isActiveAndEnabled) return;
            if (_sparkPool != null)
                _sparkPool.TryPlay(worldHitPoint);

            if (_audioSource != null &&
                Time.unscaledTime >= _nextAudioTime)
            {
                AudioClip clip =
                    critical && _criticalSound != null
                        ? _criticalSound : _hitSound;

                if (clip != null)
                {
                    _audioSource.PlayOneShot(clip);
                    _nextAudioTime =
                        Time.unscaledTime + _minAudioInterval;
                }
            }

            if (_hitMarker == null)
                return;

            if (_markerRoutine != null)
                StopCoroutine(_markerRoutine);

            _markerRoutine = StartCoroutine(FlashMarker());
        }

        private IEnumerator FlashMarker()
        {
            float elapsed = 0f;
            while (elapsed < _markerDuration)
            {
                elapsed += Time.unscaledDeltaTime;
                float t = Mathf.Clamp01(
                    elapsed / _markerDuration);
                _hitMarker.alpha =
                    _markerAlpha * (1f - t);
                yield return null;
            }

            _hitMarker.alpha = 0f;
            _markerRoutine = null;
        }

        private void OnDisable()
        {
            if (_markerRoutine != null)
            {
                StopCoroutine(_markerRoutine);
                _markerRoutine = null;
            }
            if (_hitMarker != null) _hitMarker.alpha = 0f;
        }
    }
}
```

Một call site **minh họa** trong hệ thống combat:

```csharp
// Combat code đã xác định hit hợp lệ và đã áp damage.
// Ở đây 'damageApplied' là KẾT QUẢ gameplay, không tính từ VFX.
if (damageApplied)
{
    hitFeedback.ShowConfirmedDamage(hitPoint, isCritical);
}
```

Đoạn call site được đặt **bên trong một phương thức combat có các biến tương ứng**; không phải một script C# độc lập. Nếu hit bị block hoàn toàn, gọi một presenter dành riêng cho **Blocked** (spark trên khiên/biểu tượng shield), **không** gọi hit marker của confirmed damage.

**Vì sao có nhiều kênh?** Ở xa hoặc khi đối tượng nằm ngoài màn hình, `TryPlay` có thể bỏ spark nhưng **hit marker HUD và âm thanh** vẫn báo đã gây damage. Không vì VFX world-space bị tắt mà xóa trạng thái hit. Với critical hit, ví dụ chỉ đổi **âm thanh**, còn giao diện thực nên bổ sung **hình marker/số damage khác** — đừng chỉ dựa trên màu.

### 7.1. Marker nhỏ và khả năng tương tác

- Marker nằm gần tâm ngắm nhưng **không phủ reticle hoặc chỉ báo đòn incoming**. Kiểm tra ở `16:9`, `21:9` và `9:16`; dùng anchor Canvas đúng.
- `CanvasGroup.blocksRaycasts = false` và `interactable = false` để hiệu ứng không bắt input từ UI; nếu Image có Raycast Target, vẫn cần kiểm tra cấu trúc Canvas/Raycast.
- Mẫu dùng `Time.unscaledDeltaTime` cho UI fade để không bị đóng băng nếu game pause. Gameplay vẫn được quyền chọn **không phát feedback mới** trong trạng thái pause.
- Nhiều event trong khoảng ngắn **khởi động lại** flash nhưng giới hạn audio bằng `_minAudioInterval`. Với hit rất dày đặc, cân nhắc gộp thông báo/số damage hoặc giới hạn độ sáng để tránh nhấp nháy liên tục.

## 8. Đảm bảo hiệu ứng không che hướng di chuyển và cảnh báo

### 8.1. Hình học và vùng che khuất

Trong gameplay hành động, một effect nên được đánh giá bằng **diện tích chiếu lên màn hình** chứ không chỉ `startSize` trong world. Một Quad 0,5 units ở rất gần Camera có thể lớn hơn Quad 2 units ở xa.

Phân biệt các phép đo:

- **World bounds**: kích thước trong scene, dùng để đặt effect.
- **Viewport footprint**: vùng `x/y` trên camera sau khi chiếu hình học, dùng ước lượng nơi hiệu ứng có thể che.
- **Visible opacity**: độ mờ và độ chói sau shader/blend, dùng đánh giá thông tin thực bị mất.
- **Overlap với UI/telegraph**: vùng màn hình bị hiệu ứng chồng lên thông tin người chơi cần ngay lúc ấy.

`Camera.WorldToViewportPoint(hitPoint)` cho tọa độ **một điểm** trên viewport; nó không tính được diện tích particle hay vật cản che trước điểm đó. Để ước lượng kích thước ảnh, có thể chiếu các góc `Renderer.bounds` hoặc dùng ảnh chụp frame/RenderDoc. Với Particle System có trail và soft particles, bounds có thể rộng hơn vùng pixel thực thấy; đừng suy “% pixels bị che” chỉ từ một điểm spawn.

### 8.2. Lọc theo mức quan trọng

| Loại hiệu ứng | Khi quá nhiều sự kiện xảy ra | Chính sách ưu tiên |
| --- | --- | --- |
| **AOE telegraph nguy hiểm** | Có nhiều vùng nguy hiểm cùng lúc | Giữ biên vùng và thời điểm nổ dễ đọc; giảm VFX trang trí |
| **Hit confirmed cho Player** | Bắn súng tốc độ cao | Gộp sound/marker; spark có thể giới hạn instance |
| **NPC trúng đòn ở xa** | Nhiều mục tiêu nằm ngoài viewport | Có thể bỏ spark ngoài khung; HP/damage logic vẫn đúng |
| **Pickup thường** | Nhặt 30 vật phẩm liên tục | Gộp số lượng trong HUD, không tạo 30 full-screen toast |
| **Đòn boss quan trọng** | Có nhiều nguồn sáng và hạt | Giữ silhouette/khung telegraph, ưu tiên thông tin né đòn |
| **VFX trang trí** | GPU quá tải | Giảm emission/size/lights và tắt mức detail cao trước |

VFX trang trí được phép giảm chất lượng khi máy yếu. **Telegraph gắn với khả năng né đòn không được biến mất** chỉ vì tuỳ chọn Low VFX; có thể chuyển sang chỉ báo đơn giản hơn nhưng phải giữ thông tin timing, diện tích và hướng nguy hiểm.

## 9. Tính dễ tiếp cận và thoải mái khi chơi

Một hiệu ứng rõ trên màn hình phát triển vẫn có thể gây khó chịu hoặc khó đọc cho người khác. Cần cung cấp giải pháp thiết kế, không hứa một cấu hình duy nhất phù hợp tất cả.

| Vấn đề | Thiết kế có trách nhiệm |
| --- | --- |
| Flash toàn màn hình lặp nhanh | Tránh nhấp nháy cường độ cao, giảm diện tích/độ tương phản, có tùy chọn tắt flash |
| Rung camera mạnh | Cung cấp `Camera Shake: Off/Low/Full`; không làm rung HUD thiết yếu nếu không cần |
| Không phân biệt màu | Dùng hình/âm thanh/biểu tượng/số liệu song song |
| Motion blur, bloom quá mạnh | Cho phép giảm/tắt hiệu ứng hậu kỳ gây mất chi tiết |
| Particle quá dày trong combat | Giới hạn cường độ, density và số effect cùng lúc, đặc biệt ở trung tâm |
| Màn hình nhỏ, notch/safe area | Kiểm tra bố cục HUD và tương phản trên thiết bị thật |
| Trạng thái gameplay chỉ hiện 0,1s | Bổ sung thanh trạng thái, icon/nhật ký có thể xem lại khi cần |

**Lưu ý về nhấp nháy và nhạy cảm ánh sáng:** ưu tiên tránh các chuỗi flash sáng tối lặp lại, đặc biệt ở vùng lớn của màn hình. Không tự khẳng định game “an toàn với mọi người” chỉ nhờ đặt giới hạn FPS/giảm hạt; cần thiết kế, thử nghiệm và quy trình accessibility chuyên biệt nếu sản phẩm có yêu cầu cao.

Settings có thể chia VFX thành **Essential Gameplay** (giữ thông tin) và **Decorative VFX** (cho phép Low/Off). Với game mạng, mức hiệu ứng mỗi client có thể khác nhau nhưng trạng thái gameplay authoritative phải giống nhau.

## 10. Ngân sách runtime: không chỉ đếm hạt

Một hiệu ứng có 12 hạt lớn phủ toàn bộ màn hình có thể tốn GPU hơn hàng trăm hạt nhỏ nằm trong vài pixel. Do đó đo cả **CPU, GPU, overdraw và thời gian tải prefab/material**.

| Chi phí | Nguyên nhân thường gặp | Cách giảm |
| --- | --- | --- |
| **CPU Instantiate/Destroy** | Tạo prefab VFX mới mỗi hit | Pool, prewarm số instance hợp lý, giảm burst |
| **CPU particle simulation** | Nhiều Particle Systems và mô phỏng phức tạp | Tối giản modules không cần thiết, giới hạn active systems |
| **GPU overdraw/fill rate** | Transparent quads/khói/flash chồng nhiều pixel | Giảm kích thước trên màn hình, độ trong suốt, số lớp |
| **Draw calls/SetPass** | Nhiều material khác nhau, trails/meshes phức tạp | Dùng shader/material phù hợp, đo batching trên pipeline |
| **GPU light/shadows từ particle** | Particle Lights hoặc hiệu ứng tự phát shadow | Giới hạn/tắt lights và shadows trên VFX trang trí |
| **Memory** | Texture flipbook, VFX Graph buffers, pool lớn | Nén texture theo nền tảng, giảm frame/atlas, đo Memory Profiler |
| **Loading spikes** | VFX lần đầu xuất hiện mới tải asset/compile variant | Preload/warmup có kiểm soát, đo build thực |

**Một budget minh họa:** game mục tiêu **60 FPS** có `16,67 ms` cho cả frame. Nếu baseline **12,8 ms GPU** và khi 18 hit xảy ra cùng lúc tăng thành **14,3 ms**, chi phí GPU tăng **1,5 ms**. Game vẫn dưới 16,67 ms trong phép đo đó, nhưng **không đạt** nếu team đặt ngân sách riêng cho VFX là **≤ 1,0 ms**. Cần có headroom cho cảnh nặng hơn.

Không kết luận dựa vào FPS tổng khi có VSync/cap 60 FPS. Mở **Profiler → GPU Usage/CPU Usage**, **Frame Debugger**, và trong URP dùng **Rendering Debugger → Overdraw** nếu bản đang dùng hỗ trợ. So sánh cùng camera, resolution, render scale, số NPC, cảnh sáng/tối và device.

### 10.1. Một vài con số phải hiểu đúng

- Ở **60 FPS**, mỗi frame ≈ **16,67 ms**. Hiệu ứng 0,15 giây có cơ hội hiện trên khoảng **9 frame**, nhưng frame pacing có thể làm số frame thực khác.
- Một billboard VFX chiếm hình chữ nhật **480 × 270 px** trên màn hình **1920 × 1080** có footprint khoảng `129.600 / 2.073.600 = 6,25%` màn hình. Đây chỉ là diện tích bounding rectangle, **không phải % pixel thực sự có alpha khác 0**.
- Nếu pool giới hạn **12 instance**, 18 lệnh spawn đồng thời có thể được phục vụ nhiều nhất 12 lệnh; **6 lệnh không có spark** tại thời điểm đó. Kết quả damage không được thay đổi.
- Trong mỗi instance có `Max Particles = 24`, số hạt sống tối đa theo cấu hình lý tưởng có thể tới **12 × 24 = 288**. Số fragment GPU thực phụ thuộc kích thước sprite, blend, shader và độ chồng lấn.

Các ngưỡng 1 ms, 12 instance hay thời lượng 0,15 giây **chỉ là bộ mục tiêu của bài tập**. Khi làm dự án, đặt lại theo thể loại, độ khó nhìn, ngân sách thiết bị và mức ưu tiên gameplay.

## 11. Kiểm tra trong scene: rõ nghĩa, không trễ, không che mục tiêu

### 11.1. Chuẩn bị một scene thử có thể lặp lại

Tạo `VfxFeedbackLab` gồm:

1. Player có vũ khí và hệ combat đơn giản trả về kết quả **Miss / Block / Damage / Critical**; đừng bắt đầu từ VFX rồi suy ngược damage.
2. Một Dummy đứng yên, một Enemy di chuyển, một Boss có AOE telegraph và thanh HP.
3. Camera ở ba cự ly **gần/trung bình/xa**, một hành lang hẹp, một phòng nhiều particle và một nền sáng chói.
4. Canvas có reticle, HP/stamina, cooldown và pickup log. Gắn `HitFeedbackPresenter` vào HUD, `HitSparkPool` vào scene scope.
5. Hai profile **Normal VFX** và **Reduced VFX**, nhưng cả hai giữ AOE telegraph và chỉ báo damage bắt buộc.
6. Dùng bản build trên thiết bị đích hoặc cấu hình render tương ứng để đo chi phí.

### 11.2. Ma trận kiểm thử

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| A | Player đánh trúng Dummy | Marker hiển thị khi damage được áp dụng; spark đúng hit point |
| B | Đòn bị block | Không dùng marker gây damage; có tín hiệu shield riêng |
| C | Đòn hụt | Không hiện hit-confirmed marker |
| D | 18 Enemy nhận damage trong cùng frame | Pool không vượt 12 instance; damage của cả 18 vẫn đúng |
| E | Hit point nằm sau camera/ngoài viewport | Không cần spawn spark; HUD/gameplay vẫn nhất quán |
| F | Boss bắt đầu AOE trong lúc nhiều khói | Telegraph còn đọc được vùng, thời gian và hướng né |
| G | Player mất HP khi đang zoom camera | Thanh HP rõ; screen flash không che đòn tiếp theo |
| H | Nhặt 20 tài nguyên trong 1 giây | HUD gộp số lượng; không hiện 20 toast phủ màn hình |
| I | Tắt/bật HUD hoặc unload scene giữa hiệu ứng | Coroutine và pool dọn đúng, không còn marker kẹt |
| J | Màn 9:16 và 21:9, safe area mobile | Marker và HUD không bị cắt, không che nút điều khiển |
| K | Đổi profile Reduced VFX | Hiệu ứng trang trí giảm nhưng warning/hit state không mất |
| L | Thiết bị cấu hình thấp với nhiều spark/khói | Đo frame time, overdraw và memory; gameplay input không bị trễ thấy rõ |

### 11.3. Chỉ số cần ghi sau mỗi phiên test

| Chỉ số | Cách đo | Câu hỏi |
| --- | --- | --- |
| **Độ trễ phản hồi** | Từ timestamp gameplay result tới frame đầu hiển thị; video frame-step hoặc instrumentation | Marker có đến đủ sớm để liên hệ với đòn đánh? |
| **Thời gian thấy rõ** | Đếm frame hoặc ghi hiệu ứng theo thời gian | Có quá ngắn để nhận biết hoặc kéo dài gây nhiễu? |
| **Che khuất quan trọng** | Screenshot có reticle/HP/boss warning, đánh dấu vùng overlap | Có mất thông tin cần hành động không? |
| **Đúng nghĩa** | Cho người test phân biệt Miss/Block/Damage/Critical khi tắt âm | Phản hồi có tự giải thích được không? |
| **Chi phí GPU/CPU** | Profiler/Frame Debugger/Overdraw trên build | VFX tăng bao nhiêu ms ở ca đông mục tiêu? |
| **Vòng đời** | Profile sau 10 lượt combat/scene reload | Có instance, material hoặc buffer bị giữ lại không? |

Nếu muốn kiểm tra marker **đúng frame**, hãy log thời điểm combat xác nhận hit và dùng frame capture/slow-motion để kiểm tra frame render tiếp theo. `Time.unscaledTime` trong log giúp so sự kiện tương đối, nhưng **không đo chính xác thời gian photon xuất hiện trên màn hình**; pipeline render/display có thêm độ trễ.

## 12. Bài thực hành có số liệu và đáp án

**Bối cảnh:** Prototype `MiniRunner Arena` nhắm tới **60 FPS** trên điện thoại. Player có súng bắn liên tục, Enemy có đòn AOE cần né. Một hit thường dùng spark với **24 particles tối đa mỗi instance**, pool **12 instance**, marker tồn tại **0,15 giây**. Kết quả combat được xử lý trước khi phát VFX.

### Đề bài

1. Trong một frame có **18 hit confirmed** tại 18 mục tiêu gần camera. Pool chưa có effect active, max 12. Có tối đa bao nhiêu spark chạy, bao nhiêu bị bỏ và bao nhiêu Enemy vẫn nhận damage?
2. Với màn hình **1920 × 1080**, một vùng VFX hình chữ nhật phủ **480 × 270** pixel. Diện tích footprint chiếm bao nhiêu phần trăm màn hình? Vì sao đây chưa phải số pixel bị che thật?
3. Marker **0,15s** ở 60 FPS tương ứng khoảng bao nhiêu frame? Nếu frame time tăng đột biến, vì sao vẫn cần thử trên thiết bị thật?
4. GPU baseline **12,8ms**, lúc đông VFX **14,3ms**, team đặt ngân sách thêm tối đa **1,0ms**. VFX đạt ngân sách con không? Frame 14,3ms có thấp hơn giới hạn 16,67ms không?
5. Nếu AOE telegraph và particle khói chồng lên nhau, bạn giảm hiệu ứng nào trước? Vì sao không được tắt telegraph khi bật Reduced VFX?
6. Nếu một hit bị shield block nhưng code vẫn gọi `ShowConfirmedDamage`, lỗi thuộc **logic**, **presenter** hay **hợp đồng sự kiện**? Đề xuất giao kèo rõ ràng.
7. Tạo hai prefab hit spark có độ sáng khác nhau. Test ở nền sáng/tối và khi giảm bloom; chọn phiên bản giúp nhận biết mà không che đòn phản công.

### Tự đối chiếu

- Pool tối đa **12 spark**, **6** lời gọi không có spark; **18 Enemy vẫn nhận kết quả gameplay** nếu combat xác nhận đủ 18 hit.
- Footprint `480 × 270 / (1920 × 1080) = 0,0625 = 6,25%`. Với hạt hình tròn/alpha mềm, vùng thực có màu khác nền thường nhỏ hơn bounding rectangle.
- `0,15 × 60 ≈ 9` frame về mặt số học. FPS không ổn định khiến thời gian thấy rõ và nhịp mắt khác; hiển thị còn chịu frame pacing, motion và độ tương phản.
- VFX thêm `14,3 - 12,8 = 1,5ms` nên **vượt ngân sách 1,0ms**; tuy nhiên phép đo GPU **14,3ms < 16,67ms**, chưa kết luận toàn game đạt 60 FPS vì CPU/VSync/thermal.
- Giảm **khói trang trí** trước và giữ biên/thời điểm AOE telegraph; có thể thay bằng indicator đơn giản hơn nếu cần tối ưu.
- Hợp đồng sự kiện sai: Block phải phát `Blocked`, chỉ `DamageApplied` mới gọi `ShowConfirmedDamage`. Presenter không nên tự đoán có damage từ hiệu ứng va chạm.

## 13. Lỗi thường gặp và checklist review

| Triệu chứng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Spark đẹp nhưng che mất enemy | Particle size/số lớp quá lớn hoặc xuất hiện ở giữa camera | Giảm footprint, lượng hạt, duration, dùng viewport review |
| Đánh hụt vẫn có hit marker | VFX được gọi khi input bắn, không phải khi damage xác nhận | Phát theo kết quả combat đúng loại |
| Đòn block giống hệt trúng damage | Dùng cùng một hiệu ứng/màu cho mọi trạng thái | Shape/icon/âm riêng cho Block và Damage |
| Đám đông khiến GPU chậm dù ít GameObject | Transparent overdraw, shader đắt, particle lights | Xem Overdraw/Frame Debugger, giảm diện tích phủ và lights |
| Mỗi hit tạo GC/giật | `Instantiate/Destroy` liên tục, VFX texture/asset chưa preload | Pool có giới hạn, prewarm và đo trên build |
| Particle không tự trả pool | Prefab loop vô hạn hoặc child subsystem vẫn sống | Kiểm tra `loop`, `IsAlive(true)`, Stop Action, sub emitters |
| Pool tự mất object | Prefab/child đặt Stop Action = Destroy | Dùng Stop Action None và trả về pool đúng vòng đời |
| Effect ngoài camera vẫn nặng | Simulation mode/culling không phù hợp, spawn vô điều kiện | Lọc theo mức quan trọng, viewport và policy culling |
| UI trong suốt nhưng chặn input | `Raycast Target`/`blocksRaycasts` còn bật | Tách hiển thị và tương tác UI |
| Camera shake khiến khó điều khiển | Rung quá dài/mạnh, tác động HUD | Giảm cường độ, tắt theo preference |
| Highlight chỉ phân biệt bằng xanh/đỏ | Người chơi khó phân biệt màu hoặc bị glare | Thêm hình dạng, icon, pattern và âm thanh |
| Điện thoại màn nhỏ làm marker lệch | Canvas anchor/safe area chưa kiểm tra | Test 9:16, 16:9, 21:9 và UI Safe Area |
| VFX rõ ở Editor nhưng mờ/hồng trên máy đích | Shader/render pipeline/texture compression khác | Kiểm tra shader compatibility, device build và material |
| Tắt Decorative VFX thì mất cảnh báo boss | Telegraph bị dùng chung switch “tắt mọi VFX” | Phân loại Essential Gameplay và Decorative riêng |

**Checklist trước khi merge một prefab VFX mới:** (1) nói rõ sự kiện nào kích hoạt; (2) mô tả kết quả gameplay đúng; (3) thiết kế không che reticle/HUD/telegraph; (4) có thời hạn/lifecycle; (5) có giới hạn spam; (6) không sửa gameplay khi bỏ VFX; (7) có profile Reduced; (8) kiểm thử ở thiết bị và độ phân giải đích.

## 14. Ghi nhớ và tài liệu Unity chính thức

**Một phản hồi VFX tốt là tín hiệu để người chơi hành động đúng, không phải số lượng pixel sáng.** Để kiểm tra hiệu ứng trong Unity:

1. Xác nhận **sự kiện gameplay** trước khi phát visual feedback.
2. Giữ **thông tin chiến đấu thiết yếu** dễ đọc khi hiệu ứng chồng nhau.
3. Chọn **công cụ và scope** phù hợp: particle tại điểm va chạm, UI cho trạng thái, shader/animation cho phản ứng nhân vật.
4. Dùng **pool, giới hạn số instance và kỹ thuật giảm overdraw**, đồng thời dọn đúng vòng đời prefab/scene.
5. Cho phép **giảm flash, camera shake, bloom và VFX trang trí** nhưng không loại bỏ telegraph quan trọng.
6. Kiểm tra cả **khả năng hiểu kết quả** lẫn **CPU/GPU/memory** trên thiết bị thực, trong những khoảnh khắc gameplay đông nhất.

### Tài liệu Unity chính thức

- [Unity Scripting API — ParticleSystem.IsAlive](https://docs.unity3d.com/ScriptReference/ParticleSystem.IsAlive.html)
- [Unity Scripting API — ParticleSystem.Play](https://docs.unity3d.com/ScriptReference/ParticleSystem.Play.html)
- [Unity Scripting API — ParticleSystem.Stop](https://docs.unity3d.com/ScriptReference/ParticleSystem.Stop.html)
- [Unity Scripting API — ParticleSystemStopAction](https://docs.unity3d.com/ScriptReference/ParticleSystemStopAction.html)
- [Unity Manual — Particle System Main Module](https://docs.unity3d.com/Manual/PartSysMainModule.html)
- [Unity Manual — Visual Effect Graph package](https://docs.unity3d.com/Manual/com.unity.visualeffectgraph.html)
- [Unity Scripting API — Camera.WorldToViewportPoint](https://docs.unity3d.com/ScriptReference/Camera.WorldToViewportPoint.html)
- [Unity Manual — Understanding performance in URP](https://docs.unity3d.com/Manual/urp/understand-performance-landing.html)
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html)
