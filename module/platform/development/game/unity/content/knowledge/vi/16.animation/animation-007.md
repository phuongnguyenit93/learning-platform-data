# Sử dụng animation event và đánh giá phụ thuộc vào clip trong Unity

## 1. Animation Event giải quyết vấn đề gì?

Trong một trò chơi bằng **Unity**, hoạt ảnh nhân vật không chỉ làm hình ảnh chuyển động. Người thiết kế thường muốn **bước chân chạm đất thì phát âm thanh**, **lưỡi kiếm đi qua mục tiêu thì mở vùng gây sát thương**, hoặc **đúng lúc nhân vật rút vũ khí thì phát VFX**. Nếu viết `Invoke("PlayFootstep", 0.3f)` trong C#, mốc đó có thể lệch khi clip được chỉnh tốc độ, thêm frame hoặc thay animation.

**Animation Event** là lời gọi hàm được đánh dấu tại một **thời điểm trên AnimationClip**. Khi Unity phát clip đến mốc đó, hệ thống animation gọi một hàm trên component nhận sự kiện. Nó cho phép animator/artist đặt thời điểm âm thanh, hiệu ứng hoặc tín hiệu theo hình ảnh mà không sửa hằng số thời gian trong code.

Bài thuộc chương **Animation** của module `GAME_UNITY`: kết nối clip, `Animator`, prefab, `MonoBehaviour`, vật lý, âm thanh, code C# và kiểm thử khi phát hành.

Sau bài học, bạn có thể:

- Tạo và nhận Animation Event từ một clip, hiểu ý nghĩa tham số và vị trí đặt component nhận.
- Phân biệt **mốc trực quan do clip quyết định** với **trạng thái và luật gameplay** do code quản lý.
- Đánh giá các phụ thuộc vào tên hàm, thời điểm, clip cụ thể, tốc độ, looping, transition và prefab.
- Viết cơ chế đánh trúng có cửa sổ hitbox, phòng lỗi trùng hit, ngắt animation và tắt GameObject.
- Chọn giải pháp thay thế phù hợp: `StateMachineBehaviour`, animation curve, sự kiện điều phối từ code, hoặc timer theo thiết kế.
- Kiểm tra sự kiện clip bằng Unity Test Framework và thử các ca PlayMode liên quan.

## 2. AnimationClip, Animator Controller và Animation Event

Một pipeline thường gặp:

```text
AnimationClip Player_Attack
  ├─ keyframes: tay/vũ khí chuyển động
  ├─ event: AE_OpenHitWindow tại thời điểm t1
  ├─ event: AE_CloseHitWindow tại thời điểm t2
  └─ event: AE_AttackFinished tại thời điểm t3
                    │
             Animator Controller
          Idle ── Attack ── Idle
                    │
             Animator trên Player
                    │
          AttackAnimationDriver (MonoBehaviour)
                    │
              AttackHitbox2D
```

| Thành phần | Trách nhiệm |
| --- | --- |
| `AnimationClip` | Chứa các keyframe và **Animation Events tại thời điểm của clip** |
| `Animator Controller` | Quyết định state, transition, blend, layer và clip được phát |
| `Animator` | Đánh giá Controller/clip và gửi Animation Event trong lúc phát |
| Component nhận event | Có **phương thức phù hợp tên/chữ ký** để Unity gọi |
| Game logic | Quyết định có được tấn công, đối tượng bị trúng, sát thương và việc kết thúc lượt hành động |

**Phụ thuộc then chốt:** Event nằm trên **clip asset**, không nằm riêng trên từng state của Animator Controller. Nếu cùng một clip được dùng ở nhiều state, prefab hoặc nhân vật, event của clip được dùng chung. Sửa event trong clip có thể ảnh hưởng tất cả nơi dùng clip đó.

### 2.1. Những cách tạo Animation Event

Với clip `.anim` do Unity sở hữu, mở **Window → Animation → Animation**, chọn GameObject có Animator/Animation, chọn clip và thêm event trên timeline (nút Add Event hoặc menu tương ứng của Editor). Đặt đầu phát tại frame có ý nghĩa — chẳng hạn chân chạm đất — rồi chọn function name và tham số.

Với animation nhập từ `FBX` hoặc model, clip có thể là **sub-asset do importer quản lý**. Thêm hoặc sửa event qua phần **Animation** của Model Import Settings nếu clip do import tạo; không mặc định clip FBX là `.anim` có thể sửa tự do như clip Unity tạo. Nếu cần chỉnh nội dung độc lập, cân nhắc trích xuất/nhân bản clip phù hợp với workflow và kiểm tra các reference sau đó.

Đặt sự kiện bằng cách nhìn waveform/điểm tiếp xúc và xem preview; **không đặt theo phần trăm cố định chỉ vì clip dài 1 giây**. Khi artist điều chỉnh chuyển động, thời điểm phát sự kiện cũng cần được review.

### 2.2. Hàm nhận event và kiểu tham số

Unity Animation Event hỗ trợ hàm không tham số hoặc một tham số thuộc các dạng thường dùng: `float`, `int`, `string`, tham chiếu `UnityEngine.Object`, hoặc chính `AnimationEvent` chứa dữ liệu sự kiện. Hàm phải có tên và chữ ký khớp với event trong clip.

Ví dụ một component có:

```csharp
using UnityEngine;

public sealed class AnimationEventExample : MonoBehaviour
{
    public void AE_Footstep()
    {
        Debug.Log("Chân chạm đất.", this);
    }

    public void AE_EmitEffect(int effectId)
    {
        Debug.Log("Mã hiệu ứng: " + effectId, this);
    }

    public void AE_ReadEvent(AnimationEvent animationEvent)
    {
        Debug.Log(
            $"Clip event {animationEvent.functionName} " +
            $"ở {animationEvent.time:F2}s.", this);
    }
}
```

Các hàm nhận event thường được khai báo `public void` để dễ cấu hình và nhận diện trong Editor. Trong ví dụ dùng `Animator`, gắn **component nhận event lên cùng GameObject có Animator**; nếu logic nằm ở một child, dùng một component **relay** trên GameObject Animator để gọi logic qua reference đã gán. Đừng chờ Unity tự tìm hàm ở mọi script của mọi child tùy ý.

> **Ghi nhớ:** Animation Event không phải C# event theo cú pháp `event Action`. Đây là cơ chế Unity gọi một phương thức theo tên tại mốc của clip. Đổi tên phương thức bằng refactor code không tự bảo đảm đổi tên string đã lưu trong mọi AnimationClip.

## 3. Khi nào Animation Event là lựa chọn tốt?

Animation Event thường phù hợp với **thời điểm gắn chặt vào pose**:

| Tình huống | Sử dụng Event? | Lý do |
| --- | --- | --- |
| Tiếng giày chạm nền lúc chạy | **Phù hợp** | Mốc tiếp xúc thị giác có thể do animator điều chỉnh |
| Bật VFX tại thời điểm lưỡi kiếm chạm | **Phù hợp** | Âm thanh/hình ảnh cần đồng bộ với clip |
| Mở/đóng hitbox theo chuyển động tấn công | **Có thể**, với bảo vệ trạng thái | Cần đồng bộ pose, nhưng event có thể bị bỏ lỡ khi clip bị ngắt |
| Xác định Player được phép tấn công không | **Không nên làm nguồn luật** | Cooldown, stamina, trạng thái chết/choáng thuộc game logic |
| Lưu điểm hoặc vật phẩm vào backend | **Không nên** | Phải tồn tại độc lập với việc clip có được phát đủ hay không |
| Kết thúc một lượt tấn công dù clip bị ngắt | **Không chỉ dùng Event cuối clip** | Có thể transition/disable trước khi đến event |
| Cập nhật thời gian thực của gameplay | **Không đủ** | Event diễn ra theo đánh giá animation, không phải timer chính xác độc lập frame |

Một tiêu chí thực hành: **nếu bỏ hình ảnh animation đi mà luật vẫn phải đúng, đừng để clip là chủ sở hữu duy nhất của luật đó.** Chẳng hạn, Animator giúp chọn thời điểm mở vùng sát thương, nhưng chính hệ thống combat quyết định mục tiêu nào có thể nhận damage, một cú đánh gây bao nhiêu damage và khi nào action được hủy.

## 4. Ví dụ gameplay: clip điều khiển cửa sổ hitbox

Mục tiêu: nhân vật đánh một lần. Clip `Player_Attack` có ba event:

| Mốc trên clip | Function name | Trách nhiệm |
| --- | --- | --- |
| Bắt đầu đoạn lưỡi kiếm có thể đánh trúng | `AE_OpenHitWindow` | Bật trigger hitbox và bắt đầu danh sách đã trúng |
| Kết thúc đoạn có thể gây sát thương | `AE_CloseHitWindow` | Tắt hitbox |
| Cuối phần động tác hồi | `AE_AttackFinished` | Đóng hitbox và kết thúc action nếu còn đang active |

Ba mốc này **không có số giây cố định** trong bài: hãy đặt theo clip bạn thực sự có. Nếu dùng clip dài khoảng `0.8s`, một ví dụ tham khảo là mở ở `0.25s`, đóng ở `0.45s` và kết thúc khoảng `0.70s`. Thời điểm thực tế tùy chuyển động, transition và tốc độ phát.

### 4.1. Hierarchy prefab gợi ý

```text
PFB_Player                  (Animator, Rigidbody2D, AttackAnimationDriver)
├─ VisualRoot               (SpriteRenderer hoặc rig 2D)
└─ AttackHitbox             (BoxCollider2D Is Trigger, AttackHitbox2D)

PFB_Enemy                   (Damageable2D, Rigidbody2D, Collider2D)
└─ VisualRoot
```

Tạo file `Damageable2D.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.Combat
{
    public sealed class Damageable2D : MonoBehaviour
    {
        [SerializeField, Min(1)] private int _maxHealth = 30;

        public int CurrentHealth { get; private set; }

        private void Awake()
        {
            CurrentHealth = _maxHealth;
        }

        public void ApplyDamage(int amount)
        {
            if (amount <= 0 || CurrentHealth <= 0)
            {
                return;
            }

            CurrentHealth = Mathf.Max(0, CurrentHealth - amount);
            Debug.Log($"HP còn {CurrentHealth}.", this);
        }
    }
}
```

Script này chỉ minh họa nhận damage và giữ trạng thái HP theo instance; dự án thực cần quy tắc chết/respawn, armor và object pool riêng.

### 4.2. AttackHitbox2D.cs: chỉ gây sát thương một lần mỗi lượt

```csharp
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Combat
{
    [RequireComponent(typeof(BoxCollider2D))]
    public sealed class AttackHitbox2D : MonoBehaviour
    {
        [SerializeField, Min(1)] private int _damage = 10;
        [SerializeField] private BoxCollider2D _trigger;

        private readonly HashSet<Damageable2D> _hitTargets =
            new HashSet<Damageable2D>();
        private bool _active;

        private void Awake()
        {
            if (_trigger == null)
            {
                _trigger = GetComponent<BoxCollider2D>();
            }

            _trigger.isTrigger = true;
            CloseWindow();
        }

        public void OpenWindow()
        {
            _hitTargets.Clear();
            _active = true;
            _trigger.enabled = true;
        }

        public void CloseWindow()
        {
            _active = false;
            if (_trigger != null)
            {
                _trigger.enabled = false;
            }
        }

        private void OnDisable()
        {
            CloseWindow();
            _hitTargets.Clear();
        }

        private void OnTriggerEnter2D(Collider2D other)
        {
            if (!_active)
            {
                return;
            }

            Damageable2D target =
                other.GetComponentInParent<Damageable2D>();

            if (target == null ||
                target.transform.root == transform.root)
            {
                return;
            }

            // Nhiều Collider2D của một enemy chỉ tính một lần.
            if (_hitTargets.Add(target))
            {
                target.ApplyDamage(_damage);
            }
        }
    }
}
```

**Phân biệt hai vòng đời:** `OpenWindow` bật hitbox theo clip; `OnTriggerEnter2D` phát sinh theo **bước vật lý 2D**, không nhất thiết đúng ngay frame animation event xảy ra. Nếu cửa sổ va chạm cực ngắn so với `fixedDeltaTime`, có thể không có bước vật lý nào xử lý lúc hitbox đang bật. Khi cần độ chính xác cao, thay hoặc kết hợp với `Collider2D.Cast`/`Physics2D.Overlap...` theo lịch FixedUpdate và thiết kế xử lý hit độc lập.

Lưu ý thêm: `OnTriggerEnter2D` yêu cầu cấu hình collider và `Rigidbody2D`/layer collision phù hợp; một trigger đơn độc, layer không tương tác hoặc nhân vật không có Rigidbody2D có thể không tạo callback như mong đợi. Không coi cấu hình code là đủ thay thế việc thiết lập physics trong scene.

### 4.3. AttackAnimationDriver.cs: relay trên GameObject có Animator

```csharp
using UnityEngine;

namespace MiniRunner.Combat
{
    [RequireComponent(typeof(Animator))]
    public sealed class AttackAnimationDriver : MonoBehaviour
    {
        [SerializeField] private Animator _animator;
        [SerializeField] private AttackHitbox2D _hitbox;
        [SerializeField] private AudioSource _footstepAudio;
        [SerializeField] private AudioClip[] _footstepClips;

        private static readonly int AttackTrigger =
            Animator.StringToHash("Attack");

        private bool _attacking;

        private void Awake()
        {
            if (_animator == null)
            {
                _animator = GetComponent<Animator>();
            }
        }

        public bool TryStartAttack()
        {
            if (_attacking || _animator == null ||
                _hitbox == null)
            {
                return false;
            }

            _attacking = true;
            _hitbox.CloseWindow();
            _animator.SetTrigger(AttackTrigger);
            return true;
        }

        // Function name trên clip: AE_OpenHitWindow
        public void AE_OpenHitWindow()
        {
            if (_attacking)
            {
                _hitbox.OpenWindow();
            }
        }

        // Function name trên clip: AE_CloseHitWindow
        public void AE_CloseHitWindow()
        {
            _hitbox?.CloseWindow();
        }

        // Function name trên clip: AE_AttackFinished
        public void AE_AttackFinished()
        {
            FinishAttack();
        }

        // Function name trên clip Run: AE_Footstep
        // Chỉ số 0/1 có thể chọn âm bước chân trái/phải.
        public void AE_Footstep(int soundIndex)
        {
            if (_footstepAudio == null ||
                _footstepClips == null ||
                soundIndex < 0 ||
                soundIndex >= _footstepClips.Length)
            {
                return;
            }

            AudioClip clip = _footstepClips[soundIndex];
            if (clip != null)
            {
                _footstepAudio.PlayOneShot(clip);
            }
        }

        // Gọi cả từ event cuối clip và đường xử lý bị ngắt.
        public void FinishAttack()
        {
            if (!_attacking)
            {
                return;
            }

            _hitbox?.CloseWindow();
            _attacking = false;
        }

        private void OnDisable()
        {
            _hitbox?.CloseWindow();
            _attacking = false;
        }
    }
}
```

**Cấu hình:** Trong Animator Controller, tạo parameter Trigger tên **`Attack`** và transition tới state `Attack` chứa clip có ba Animation Events. Trên prefab, gán `_hitbox` tới child `AttackHitbox`. Lệnh input hoặc bộ điều phối combat gọi `TryStartAttack()`; **không gọi `AE_OpenHitWindow()` trực tiếp từ Update** để tự giả lập event, vì như vậy đánh mất ý nghĩa mốc animation.

Code chỉ minh họa một attack tại một thời điểm; `TryStartAttack` kiểm tra cờ đang đánh, không bao gồm cooldown, stamina, trạng thái stunned, animation layer hoặc network authority. Luật đó thuộc combat controller lớn hơn.

## 5. Phụ thuộc vào clip: những thay đổi dễ làm gameplay hỏng

Animation Event chứa **function name dạng chuỗi** và một thời điểm trên **clip**. Vì vậy cần đánh giá cả phụ thuộc **cấu trúc asset**, **runtime** và **ý nghĩa nghiệp vụ**.

| Thay đổi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Đổi tên `AE_OpenHitWindow` trong C# | Event trong clip vẫn trỏ tên cũ, không có receiver đúng | Kiểm tra sự kiện trên các clip phụ thuộc, test naming |
| Dùng cùng clip Attack cho prefab không có driver | Event không tìm được hàm trên GameObject Animator | Chuẩn hóa receiver hoặc dùng clip/variant có giao kèo rõ |
| Artist đổi frame lưỡi kiếm chạm mà không dịch event | Hitbox và hình ảnh lệch nhau | Review event markers cùng keyframes trong Animation window |
| Rút ngắn clip hoặc đẩy transition sớm | Event ở đoạn cuối không được chạy | Có đường đóng hitbox/dọn trạng thái khi state exit/interrupt |
| Đổi `Animator.speed` hoặc state speed multiplier | Thời điểm event theo giây thực thay đổi | Không dùng thời gian thực hardcode thay event |
| Chuyển sang clip khác trong Blend Tree | Có thể nhận event từ các clip đang được đánh giá theo trọng số | Test blend, lọc và chống trùng khi cần |
| Bật Loop Time cho clip tấn công | Event có thể lặp ở mỗi vòng clip | Không để event bắt đầu hit gây sát thương vô hạn |
| Hai Animator layer cùng chạy event tương tự | Sự kiện gameplay có thể lặp | Lọc trạng thái/action owner; tách visual và logic |
| Sửa import settings của clip FBX | Mốc event/clip length có thể thay đổi | Review clip sau reimport, validate asset |
| Tắt GameObject hoặc unload scene giữa animation | Event cuối không thể được coi là chắc chắn sẽ tới | Dọn trạng thái trong lifecycle và hệ thống gameplay |

**Ví dụ cụ thể:** Một clip Attack có event mở hitbox tại `0.25s` và đóng tại `0.45s`. Nếu transition sang `Dodge` xảy ra lúc clip mới chạy tới `0.35s`, event đóng ở `0.45s` có thể không được phát. Hitbox vẫn bật nếu code **chỉ trông chờ event**. Đây là phụ thuộc nguy hiểm hơn nhiều so với việc tiếng bước chân phát thiếu một lần.

### 5.1. Cần xử lý khi Animation bị ngắt

Gắn một `StateMachineBehaviour` vào **state Attack** để kết thúc action khi state rời khỏi Animator Controller. Tạo `AttackStateExitNotifier.cs`:

```csharp
using MiniRunner.Combat;
using UnityEngine;

public sealed class AttackStateExitNotifier : StateMachineBehaviour
{
    public override void OnStateExit(
        Animator animator, AnimatorStateInfo stateInfo,
        int layerIndex)
    {
        AttackAnimationDriver driver =
            animator.GetComponent<AttackAnimationDriver>();

        if (driver != null)
        {
            driver.FinishAttack();
        }
    }
}
```

Khi rời state Attack do transition thông thường hoặc bị interrupt, callback `OnStateExit` là **đường dọn dẹp bổ sung**, không phụ thuộc mốc cuối clip. Đừng coi nó thay thế hoàn toàn `OnDisable` và logic của animation system trong những trường hợp Animator bị tắt, GameObject bị hủy, hoặc controller bị đổi đột ngột. Vì `FinishAttack()` idempotent, gọi cả từ event cuối và state exit không tự tạo một lượt kết thúc thứ hai.

Nếu có nhiều state tấn công, state layer hoặc combo phức tạp, cần gắn notifier đúng state và thêm cơ chế định danh action; không để exit của một state cũ vô tình đóng cửa sổ hit của một attack mới trên layer khác.

### 5.2. Event có thể đến trễ hoặc trùng với bước vật lý

Animator được đánh giá theo lịch cập nhật riêng, thường gắn với frame render ở chế độ Normal hoặc fixed step ở chế độ Animate Physics. Animation Event **không phải** callback vật lý. Một cửa sổ gây damage dài `0.03s` tại `fixedDeltaTime = 0.02s` có thể có rất ít cơ hội để physics bắt được đúng pose, đặc biệt khi FPS chậm hoặc game thay tốc độ.

Nếu đòn đánh cần chính xác theo hình quét của lưỡi kiếm, thay vì chỉ bật trigger trong vài frame, có thể:

- Giữ cửa sổ gameplay đủ dài để có các physics step liên quan.
- Lấy mẫu `Collider2D.Cast` hoặc `Physics2D.Overlap...` theo fixed step trong khoảng thời gian tấn công.
- Với projectile tốc độ cao, sweep hình theo đoạn đường giữa hai vị trí thay vì chờ collider chạm đúng một frame.
- Dùng hệ combat quản lý **đòn đánh hiện tại** và tập mục tiêu đã trúng; clip chỉ báo mốc **mở/đóng**.

Không dùng `WaitForSeconds` tùy tiện để “vá” animation event bị thiếu: nó phụ thuộc scaled time, trong khi duration của Animator còn có speed multiplier, transition và pause.

## 6. Quy ước quản lý Animation Event trong prefab lớn

Để nhiều thành viên cùng sửa clip và script an toàn, nhóm có thể thống nhất:

1. **Tên có prefix rõ:** `AE_Footstep`, `AE_OpenHitWindow`, `AE_CloseHitWindow`, `AE_SpawnVfx`. Prefix là **quy ước của dự án**, Unity không bắt buộc.
2. **Một receiver/relay có chủ sở hữu:** component trên GameObject chứa Animator, tham chiếu đến combat/audio/VFX service qua Inspector; không đòi mọi child phải có phương thức cùng tên.
3. **Hàm event ngắn:** chỉ gửi thông báo hoặc gọi use case; tránh truy cập cloud, save file, load scene hoặc tạo quá nhiều object tại mốc animation.
4. **Định nghĩa hợp đồng clip:** mỗi loại clip cần những event nào, có thể vắng event nào, có bắt buộc không loop và thứ tự mở/đóng ra sao.
5. **Có đường dọn dẹp độc lập:** `OnStateExit`, `OnDisable`, cancel/death/respawn không để hitbox, VFX hoặc trạng thái `_attacking` bị kẹt.
6. **Tham số sự kiện có ý nghĩa:** dùng `int` cho mã chân trái/phải khi nhóm đã thống nhất; nếu nhiều kiểu âm thanh/effector, cân nhắc cấu hình dữ liệu thay vì số “ma thuật”.
7. **Giảm coupling giữa clip và gameplay:** clip được quyền chỉ ra **thời điểm**, không tự quyết định damage, cooldown, quyền tấn công và reward.

Trong version control, review cả `.anim`/model import settings, `.meta` và prefab đang dùng clip. Đừng chỉ review file C#; thay một Animation Event trong asset có thể ảnh hưởng hàng loạt variant và scene. Nếu animation clip được nhân bản để biến thể tốc độ, kiểm tra **mỗi bản sao giữ đúng event và thứ tự**.

## 7. Khi nào nên thay Animation Event bằng cách khác?

| Giải pháp | Điểm mạnh | Khi cần thận trọng |
| --- | --- | --- |
| **Animation Event** | Mốc chính xác theo keyframe/pose; animator tự chỉnh trong clip | Coupling với asset, hàm receiver, clip loop/transition |
| **StateMachineBehaviour** | Callback `OnStateEnter/Update/Exit` theo vòng đời state | Không trực tiếp mô tả frame bàn chân chạm đất; nhiều state/layer có thể phức tạp |
| **Animation Curve + parameter** | Một đại lượng thay đổi liên tục theo clip, ví dụ độ mở hiệu ứng | Phải đọc và diễn giải giá trị, kiểm tra blending/transition |
| **Application/gameplay event từ C#** | Phù hợp luật gameplay, test độc lập animation | Có thể lệch với pose nếu không có cơ chế đồng bộ |
| **Timeline Signals / Playables** | Phù hợp cinematic và chuỗi sự kiện có đạo diễn | Cấu hình/vòng đời khác Animator Controller; không nhất thiết phù hợp mọi attack |
| **Thời gian chuẩn hóa state (`normalizedTime`)** | Hữu ích để đọc tiến độ một state | Có thể vượt 1 khi loop, chịu transition, speed và layer; không mặc định là event một lần |

Ví dụ với hành động **“mở cửa sau khi nhận key”**: game logic nên xác định key hợp lệ và chuyển trạng thái cửa; animation chỉ biểu diễn chuyển động mở. Với hành động **“bước chân tiếp đất”**, Animation Event lại có giá trị cao vì mốc phụ thuộc đúng chuyển động bàn chân.

**Cách chọn:** bắt đầu từ **ai sở hữu tính đúng của hành vi**, sau đó để animation cung cấp mốc diễn hoạt. Nếu hành vi mang tính gameplay bắt buộc phải xảy ra ngay cả khi clip bị skip/interrupt, đặt quyết định cuối cùng ở gameplay code.

## 8. Kiểm thử Animation Event: asset và PlayMode

### 8.1. EditMode: xác minh tên và thứ tự sự kiện trên clip

Trong Unity Test Framework, tạo một **EditMode test assembly** có quyền sử dụng `UnityEditor`. Với một clip `.anim` ở đường dẫn đã biết, có thể kiểm tra danh sách event mà không cần chạy toàn bộ scene.

Ví dụ `AttackClipEventTests.cs` (đổi path theo dự án):

```csharp
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

public sealed class AttackClipEventTests
{
    [Test]
    public void AttackClip_HasOrderedHitEvents()
    {
        const string path = "Assets/_Game/Animations/Player_Attack.anim";
        AnimationClip clip =
            AssetDatabase.LoadAssetAtPath<AnimationClip>(path);

        Assert.That(clip, Is.Not.Null, "Không tìm thấy clip: " + path);

        AnimationEvent[] events =
            AnimationUtility.GetAnimationEvents(clip);

        float open = -1f;
        float close = -1f;
        float finish = -1f;

        foreach (AnimationEvent item in events)
        {
            if (item.functionName == "AE_OpenHitWindow")
            {
                open = item.time;
            }
            else if (item.functionName == "AE_CloseHitWindow")
            {
                close = item.time;
            }
            else if (item.functionName == "AE_AttackFinished")
            {
                finish = item.time;
            }
        }

        Assert.That(open, Is.GreaterThanOrEqualTo(0f));
        Assert.That(close, Is.GreaterThan(open));
        Assert.That(finish, Is.GreaterThanOrEqualTo(close));
        Assert.That(finish, Is.LessThanOrEqualTo(clip.length));
    }
}
```

Test kiểm tra cấu trúc sự kiện của **một clip cụ thể**, nhưng không xác nhận event thực sự gọi đúng receiver trong runtime, không kiểm tra một tên bị trùng hai lần và không kiểm tra mọi prefab/variant dùng clip. Với dự án lớn, mở rộng validation: số event được phép, thứ tự, range, receiver convention, asset import và clip loop configuration. Nếu clip nằm trong FBX, tìm đúng `AnimationClip` sub-asset thay vì mặc định có file `.anim` riêng.

### 8.2. PlayMode: những ca cần chạy trong scene

| Ca | Bước thử | Kết quả mong đợi |
| --- | --- | --- |
| A | Phát clip Run có hai event bước chân | Âm thanh xuất hiện gần mốc chân tiếp đất |
| B | Phát Attack đến hết clip | Hitbox mở/đóng đúng window; một enemy không bị damage lặp bởi nhiều collider |
| C | Attack bị chuyển sang Dodge trước event đóng | `StateMachineBehaviour` hoặc đường cancel đóng hitbox |
| D | Tắt `Player` trong lúc hitbox đang bật | `OnDisable` dọn hitbox, không giữ trạng thái sau khi bật lại |
| E | Tấn công hai lần liên tiếp | `TryStartAttack` không nhận lệnh mới khi lượt cũ chưa được kết thúc |
| F | Loop clip Attack hoặc thử crossfade nhiều clip | Không có damage bất thường do event lặp, khớp policy action |
| G | Đổi `Animator.speed` hoặc `Time.timeScale` | Mốc event vẫn phù hợp pose; không dựa vào giây thực hardcode |
| H | Đổi prefab/variant hoặc xóa thử receiver ở scene test | Console báo sự cố receiver, test/prefab validation phát hiện |
| I | Địch có hai Collider2D trong vùng trúng | Chỉ tính một lượt damage cho một `Damageable2D` |
| J | Giảm FPS/đổi fixed timestep | Kiểm tra cửa sổ quá ngắn có bỏ lỡ callback vật lý không |

Trên thiết bị đích, profile số sự kiện/audio/VFX sinh ra tại cùng frame. Nếu 50 enemy cùng phát Animation Event Footstep trong một frame, chi phí âm thanh, tạo effect và GC có thể tăng rõ; **sự kiện đúng về thời gian chưa chắc đã rẻ về hiệu năng**.

## 9. Bài thực hành: thêm event cho ba clip của nhân vật

**Bối cảnh:** Trong game 2D `MiniRunner`, nhân vật có ba clip: `Idle`, `Run` và `Attack`. Clip Run lặp, có hai mốc tiếp đất mỗi chu kỳ. Clip Attack không lặp, bao gồm đoạn vung kiếm và đoạn hồi đòn. Game có một enemy 30 HP; mỗi đòn kiếm gây 10 damage.

**Yêu cầu:**

1. Tạo Animator Controller với state `Idle`, `Run`, `Attack` và Trigger `Attack`. Dùng prefab Player có Animator trên root, `AttackAnimationDriver` trên cùng GameObject và `AttackHitbox2D` trên child có `BoxCollider2D Is Trigger`.
2. Trên clip `Run`, đặt hai Animation Events gọi `AE_Footstep(int)` với giá trị `0` và `1` cho hai thời điểm chân tiếp xúc. Gán AudioSource và hai AudioClip vào driver.
3. Trên `Attack`, đặt `AE_OpenHitWindow`, `AE_CloseHitWindow` và `AE_AttackFinished` theo pose. Đảm bảo clip Attack không loop và chỉ bắt đầu khi hệ thống nhận `TryStartAttack`.
4. Gắn `AttackStateExitNotifier` vào state Attack; kiểm tra khi chuyển sang state Dodge hoặc Idle trước khi event đóng, hitbox có được tắt không.
5. Tạo enemy có `Damageable2D` và nhiều hơn một Collider2D hợp lệ để thử loại trùng hit. Quan sát HP sau một đòn.
6. Thử tăng tốc phát Attack và làm chậm `Time.timeScale`; phân biệt thay đổi **thời điểm theo giây thực** với **vị trí sự kiện trong clip**.
7. Chạy EditMode test kiểm tra tên/thứ tự event trên clip, sau đó chạy PlayMode ở hai tốc độ khung hình và với scene disable/enable giữa lúc Attack.

**Tự đối chiếu:**

- Clip Run có thể lặp footstep event mỗi chu kỳ; với Attack, phải tránh mở lại hitbox không có chủ đích khi clip loop hoặc nhiều layer đánh giá cùng clip.
- Một đòn đánh thành công gây **10 damage** cho enemy 30 HP, còn **20 HP**, dù enemy có nhiều Collider2D báo callback khi trúng. Nếu cửa sổ trúng ngắn hơn lịch fixed step, phải điều chỉnh thiết kế detect hit.
- Dù event `AE_CloseHitWindow` không chạy do transition, `OnStateExit` hoặc đường cancel/disable cần đóng hitbox và giải phóng cờ hành động.
- Đổi tên phương thức receiver mà không cập nhật clip là lỗi hợp đồng asset-code; không được coi event “tự refactor” cùng C#.
- Đổi tốc độ Animator có thể đổi thời gian thực giữa các event, nhưng thứ tự mốc trên clip vẫn giữ như cấu hình, trừ khi transition, blending hoặc looping thay đổi luồng đánh giá.

**Câu hỏi suy luận:** Nếu cùng clip Attack được dùng cho kẻ địch không có hitbox, nên (a) thêm receiver chuẩn hóa, (b) tách clip, hay (c) đưa combat logic về state machine? Chọn theo mức tái sử dụng và ownership. Nếu nhân vật chết giữa đòn đánh, code nào bảo đảm không gây thêm damage? Vì sao animation event cuối clip không được làm điểm dọn dẹp duy nhất?

## 10. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Event có trên timeline nhưng không gọi hàm | Sai tên/chữ ký, receiver không có trên GameObject có Animator, hoặc clip không được phát tới mốc | Kiểm tra Console, Inspector, event function, Animator state và receiver |
| Sau refactor đổi tên phương thức thì mất âm thanh | Tên hàm lưu trong clip không tự đổi theo refactor C# | Review các clip và validate tên event |
| Đòn đánh giữ hitbox bật khi chuyển state | Chỉ đóng bằng event nằm cuối clip | Thêm `OnStateExit`, `OnDisable`, logic cancel |
| Enemy bị trừ HP nhiều lần bởi một cú đánh | Có nhiều collider, nhiều event hoặc không kiểm soát lượt hit | HashSet mục tiêu theo lượt tấn công, kiểm tra layer/state |
| Event bị gọi lặp | Clip loop, blend/crossfade hoặc nhiều layer có sự kiện tương tự | Thiết kế action ownership, chống trùng, kiểm tra Animator layers |
| VFX/âm thanh lệch pose sau khi artist sửa clip | Keyframes đổi nhưng event không được điều chỉnh | Review markers cùng animation, test PlayMode |
| Hitbox bật nhưng không nhận va chạm | Trigger quá ngắn, sai Rigidbody2D/layer hoặc không có fixed step khi cửa sổ mở | Kiểm tra physics setup, mở cửa sổ đủ dài hoặc dùng cast/overlap |
| Imported FBX event biến mất/khó sửa | Event thuộc import settings hoặc clip sub-asset | Chỉnh đúng Model Importer, kiểm tra sau reimport |
| Animation kết thúc mà code vẫn khóa tấn công | Event cuối không chạy do transition hoặc GameObject tắt | Dọn độc lập qua state exit/cancel/disable |
| Build có spike khi nhiều nhân vật cùng chạy clip | Nhiều event gọi audio/VFX/instantiate cùng frame | Profile CPU/GC/audio, pooling và giới hạn số effect phù hợp |

## 11. Kết luận và nguồn tham khảo

**Animation Event là công cụ đồng bộ hình ảnh và hành vi theo clip**, đặc biệt hữu ích cho footstep, âm thanh, VFX và việc đánh dấu cửa sổ va chạm. Đổi lại, nó tạo **giao kèo ngầm** giữa asset và code: tên hàm, chữ ký, thời điểm sự kiện, clip được phát, layer, transition và vòng đời GameObject.

Trong dự án Unity cần bảo trì, nên để **game logic quyết định tính hợp lệ và kết quả hành động**, còn animation gửi các mốc thời gian có liên quan đến pose. Những trạng thái quan trọng — hitbox bật, action đang khóa, event subscription — phải có đường dọn dẹp khi animation bị ngắt, GameObject bị tắt hoặc scene thay đổi. Kết hợp review clip, test asset và thử PlayMode để phát hiện phụ thuộc bị phá vỡ trước khi phát hành.

### Tài liệu Unity chính thức

- [Unity Manual — Use Animation Events](https://docs.unity3d.com/Manual/script-AnimationWindowEvent.html)
- [Unity Scripting API — AnimationEvent](https://docs.unity3d.com/ScriptReference/AnimationEvent.html)
- [Unity Scripting API — AnimationClip.events](https://docs.unity3d.com/ScriptReference/AnimationClip-events.html)
- [Unity Scripting API — StateMachineBehaviour](https://docs.unity3d.com/ScriptReference/StateMachineBehaviour.html)
- [Unity Scripting API — Animator](https://docs.unity3d.com/ScriptReference/Animator.html)
- [Unity Scripting API — AnimationUtility.GetAnimationEvents](https://docs.unity3d.com/ScriptReference/AnimationUtility.GetAnimationEvents.html)
- [Unity Manual — Animator transitions](https://docs.unity3d.com/Manual/class-Transition.html)
