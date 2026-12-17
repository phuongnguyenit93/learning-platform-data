# Thiết kế Animator Controller, state và transition trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một nhân vật có thể đã di chuyển đúng bằng `CharacterController` hoặc `Rigidbody` nhưng vẫn nhìn thiếu tự nhiên nếu clip chạy, nhảy, tấn công và chết không được kết nối thành một hệ animation nhất quán.

Bài thuộc chương **Animation**, tập trung vào **Animator Controller**, **state** và **transition**. Sau khi học, bạn có thể:

1. Phân biệt `AnimationClip`, `Animator`, `Animator Controller`, state, transition và parameter.
2. Thiết kế state machine cho Idle/Walk/Run, nhảy, hạ cánh, tấn công và chết.
3. Cấu hình `Has Exit Time`, `Exit Time`, `Transition Duration`, conditions và interruption theo mục đích.
4. Sử dụng Blend Tree để chuyển mượt giữa các clip locomotion thay vì tạo nhiều transition chồng chéo.
5. Viết C# cập nhật Animator từ trạng thái gameplay, không để Animator quyết định mọi quy tắc chiến đấu/di chuyển.
6. Hiểu mối quan hệ giữa **in-place animation**, **root motion**, collider, vật lý và camera.
7. Kiểm chứng state/transition trong Editor, xử lý lỗi lặp animation, đứng kẹt state và đo chi phí khi có nhiều nhân vật.

## 1. Những thành phần tạo nên một hệ animation

| Thành phần | Vai trò | Ví dụ trong trò chơi |
| --- | --- | --- |
| **Animation Clip** | Dữ liệu keyframe theo thời gian, xác định pose, vị trí hoặc các thuộc tính được animate | `Idle.anim`, `Walk.anim`, `Attack.anim` |
| **Animator Controller** | Asset mô tả state machine, parameters, transitions, layers và blend trees | `Hero.controller` |
| **State** | Một trạng thái trong Controller, phát một Motion (clip hoặc Blend Tree) | `Locomotion`, `Attack` |
| **Transition** | Đường chuyển từ state này sang state khác với điều kiện, timing và thời gian hòa trộn | `Locomotion → Attack` |
| **Parameter** | Dữ liệu runtime dùng để chọn state hoặc điều khiển Blend Tree | `SpeedNormalized`, `Grounded`, `Attack` |
| **Animator component** | Thành phần trên GameObject thực thi Controller, cập nhật pose của model | `Hero/Visual/Animator` |
| **Avatar / Rig** | Thông tin hệ xương phục vụ đánh giá clip, nhất là Humanoid retargeting | Avatar từ model FBX |
| **Layer / Avatar Mask** | Tổ chức nhiều lớp animation và chọn phần cơ thể được ảnh hưởng | Vừa chạy vừa tấn công bằng thân trên |

**Một clip không phải một state.** Một state có thể phát một `AnimationClip` hoặc một `Blend Tree`; một clip cũng có thể xuất hiện trong nhiều state với cấu hình khác nhau. `Animator Controller` là asset mô tả cách chuyển đổi; `Animator` là component chạy cấu hình đó cho từng instance.

Ví dụ: mười prefab enemy cùng tham chiếu `Enemy.controller`, nhưng **mỗi Animator instance** có parameter và state hiện tại riêng. Việc một enemy nhận trigger `Attack` không tự làm chín enemy còn lại tấn công.

```mermaid
flowchart LR
    A["Gameplay state / input"] --> B["Animator parameters"]
    B --> C["Animator Controller"]
    C --> D["State + Blend Tree"]
    D --> E["Animation Clip(s)"]
    E --> F["Pose trên rig/model"]
    G["Motor / physics"] --> A
    F -. "Root motion nếu bật và được tích hợp" .-> G
```

**Nguyên tắc kiến trúc:** gameplay quyết định *có được nhảy, tấn công hay chết không*; Animator quyết định *phát và hòa trộn pose thế nào*. Việc để hai hệ cùng tự ý thay đổi vị trí nhân vật dễ tạo chuyển động kép, va chạm sai hoặc desync.

## 2. Chuẩn bị clip và model trước khi thiết kế state machine

Trước khi mở Animator window, chuẩn bị một nhân vật có bộ clip mẫu:

| Clip | Mục đích | Gợi ý Loop Time |
| --- | --- | --- |
| `Idle` | Đứng yên | Bật |
| `Walk` | Đi bộ | Bật |
| `Run` | Chạy | Bật |
| `JumpStart` | Bắt đầu bật nhảy | Tắt |
| `AirLoop` | Đang ở trên không | Bật nếu clip phù hợp |
| `Land` | Tiếp đất | Tắt |
| `Attack` | Tấn công một lần | Tắt |
| `Dead` | Gục/ngã | Thường tắt, giữ pose theo thiết kế |

Có thể dùng clip có sẵn hoặc keyframe tự tạo. Với file FBX, clip có thể nằm trong mục **Animations** của Model Import Settings và phụ thuộc thiết lập Rig (`Humanoid` hoặc `Generic`). Với sprite 2D, state machine tương tự nhưng clip thường animate sprite frame/Transform thay vì xương humanoid.

### Những kiểm tra đầu vào quan trọng

1. **Rig tương thích:** clip có thể được phát/retarget cho Avatar của nhân vật. Với Humanoid, kiểm tra mapping xương và Avatar hợp lệ; với Generic, kiểm tra hierarchy/đường dẫn transform.
2. **Loop:** Idle/Walk/Run phải lặp đúng; Attack/Land thường là one-shot. Đừng dựa vào một clip non-loop để làm Idle trừ khi có chủ đích.
3. **Tư thế đầu/cuối:** clip đi bộ lặp không nên bật giật ở điểm nối; Attack nên có thời điểm có thể chuyển trở lại locomotion.
4. **Root transform:** kiểm tra clip là **in-place** hay chứa dịch chuyển root thật. Chọn mô hình di chuyển trước khi ghép Animator và motor.
5. **Asset có thể chỉnh sửa:** clip import từ model có thể cần chỉnh qua Import Settings hoặc trích xuất một bản clip riêng khi cần. Không sửa nội dung import theo cách làm mất thay đổi sau lần reimport.

Nếu `Animator` không phát được clip, đừng kết luận ngay transition sai: trước tiên kiểm tra Avatar, Rig, clip import và đường tham chiếu model.

## 3. Tạo Animator Controller và gán vào prefab

Quy trình trong Unity Editor (tên menu có thể khác đôi chút theo phiên bản):

1. Trong Project, tạo **Animator Controller** và đặt tên `Hero.controller`.
2. Mở **Window > Animation > Animator**, chọn Controller/nhân vật phù hợp.
3. Trên prefab `Hero`, tạo/gán `Animator` ở GameObject chứa rig hoặc ở root phù hợp với cấu trúc model.
4. Kéo `Hero.controller` vào field **Controller** của Animator; với Humanoid, kiểm tra field **Avatar** khi cần.
5. Trong Animator window, kéo các clip vào để tạo state.
6. Chọn `Locomotion` làm **Default State** (thường được tô màu cam); kết nối các state còn lại bằng transitions theo phần sau.
7. Bấm Play để quan sát Animator window chuyển state; chỉ lưu asset và prefab sau khi xác minh đúng Controller/Animator instance.

Cấu trúc ví dụ:

```text
Hero.prefab
├── HeroRoot                    [CharacterController + gameplay motor]
└── Visual                     [Animator + mesh/skinned mesh renderer]
    └── Skeleton / geometry
```

Ở cấu trúc này, gameplay motor điều khiển `HeroRoot`. Visual có thể nằm dưới root để nhận pose từ Animator. Nếu clip có root motion hoặc animate vị trí root, cần thỏa thuận rõ **thành phần nào sở hữu chuyển động world**, không vừa cho clip kéo root vừa cho motor tự dịch chuyển cùng quãng đường.

## 4. Thiết kế sơ đồ state trước khi nối các transition

Một state machine nhỏ nhưng hữu ích:

```mermaid
flowchart TD
    Entry["Entry"] --> L["Locomotion\nIdle / Walk / Run Blend Tree"]
    L -->|"Grounded = false"| JS["JumpStart"]
    JS -->|"Clip tới exit time"| Air["AirLoop"]
    Air -->|"Grounded = true"| Land["Land"]
    Land -->|"Clip tới exit time"| L
    L -->|"Attack trigger và Grounded"| Atk["Attack"]
    Atk -->|"Clip tới exit time"| L
    Any["Any State"] -->|"Dead = true"| Dead["Dead"]
```

Trong sơ đồ, `Locomotion` là một state chứa **1D Blend Tree** thay vì ba state Idle/Walk/Run nối qua lại. Các trạng thái `JumpStart`, `AirLoop`, `Land` là các pha animation, trong khi logic vật lý nhảy được thực hiện bởi motor.

### Trách nhiệm từng state

| State | Motion | Điều kiện chính | Lưu ý |
| --- | --- | --- | --- |
| `Locomotion` | Blend Tree 1D Idle/Walk/Run | Default khi có thể đi trên sàn | `SpeedNormalized` chọn pose |
| `JumpStart` | Clip bật nhảy | `Grounded = false` | Không thay motor gravity |
| `AirLoop` | Clip ở trên không | Chờ phần mở đầu kết thúc | Nếu có hai pha lên/xuống có thể mở rộng |
| `Land` | Clip tiếp đất | `Grounded = true` | Có thể cần transition nhanh nếu gameplay tiếp tục |
| `Attack` | Clip đánh một lần | `Attack` trigger và đang grounded | Không tự quyết định damage |
| `Dead` | Clip chết/gục | `Dead = true` | Thường không quay lại state thường |

Một thiết kế production có thể thêm `HitReact`, `Dodge`, `Block`, `Stun` hoặc các sub-state machine. Chỉ thêm khi gameplay có nhu cầu: state machine quá nhiều trạng thái sẽ khó debug và dễ tạo đường chuyển chồng chéo.

## 5. Parameters: hợp đồng dữ liệu giữa C# và Animator

Trong tab **Parameters** của `Hero.controller` tạo chính xác:

| Tên parameter | Kiểu | Vai trò | Giá trị ví dụ |
| --- | --- | --- | --- |
| `SpeedNormalized` | Float | Điều khiển Blend Tree locomotion | 0 đứng, 0.5 đi, 1 chạy |
| `Grounded` | Bool | Nhân vật có đang đứng trên mặt sàn? | true/false |
| `Attack` | Trigger | Yêu cầu phát một lần animation tấn công | Gọi `SetTrigger` |
| `Dead` | Bool | Trạng thái chết được gameplay xác nhận | true/false |

### Vì sao không dùng một loại cho mọi parameter?

- **Float:** dùng cho giá trị liên tục, thuận tiện cho Blend Tree và chuyển mượt.
- **Bool:** diễn đạt trạng thái kéo dài như `Grounded` hoặc `Dead`.
- **Trigger:** tín hiệu sự kiện để kích hoạt transition một lần; sau khi được Animator tiêu thụ qua transition, trigger được reset theo cơ chế của Animator.
- **Int:** hữu ích khi có nhiều lựa chọn rời rạc như `WeaponType` hoặc `ComboIndex`, nhưng không cần trong ví dụ tối thiểu này.

Không dùng `Trigger Attack` làm nguồn chân lý rằng **đòn đánh đã gây sát thương**. Trigger chỉ yêu cầu state machine chuyển tới một motion; chuyển có thể bị chặn do điều kiện, bị gián đoạn hoặc nhân vật chết. Gameplay combat cần vòng đời hành động và hit detection riêng.

Tên parameter là hợp đồng giữa Controller và mã C#, có phân biệt chữ hoa/chữ thường. Viết `"Speed"` trong script trong khi Controller có `"SpeedNormalized"` sẽ khiến cập nhật sai. Khi đổi tên, cập nhật cả Controller, code, công cụ Editor và test.

## 6. Tạo Blend Tree cho Idle, Walk và Run

Thay vì tạo transition `Idle ↔ Walk ↔ Run` với nhiều conditions, dùng một **Blend Tree 1D**.

**Trong Animator:**

1. Tạo state **From New Blend Tree** hoặc chuyển `Locomotion` thành state có Motion là Blend Tree.
2. Mở Blend Tree, chọn **Blend Type = 1D**.
3. Chọn parameter **`SpeedNormalized`**.
4. Thêm ba motion `Idle`, `Walk`, `Run`.
5. Tắt **Automate Thresholds** nếu cần đặt đúng giá trị minh họa; gán threshold **0**, **0.5**, **1**.
6. Kiểm tra preview để thấy pose thay đổi liên tục theo giá trị parameter.

| `SpeedNormalized` | Kết quả mong đợi |
| ---: | --- |
| 0 | Phát Idle |
| 0.25 | Hòa trộn Idle/Walk |
| 0.5 | Chủ yếu Walk |
| 0.75 | Hòa trộn Walk/Run |
| 1 | Phát Run |

Blend Tree nội suy **pose các clip**, không tự làm nhân vật di chuyển nhanh 6 unit/giây. Nếu root motion tắt và motor là chủ sở hữu vị trí, tốc độ di chuyển thực tế vẫn đến từ gameplay motor.

**Lưu ý về foot sliding:** nếu clip Walk và Run có chu kỳ bước chân/tốc độ thực không khớp với tốc độ world, chân có thể trượt trên mặt sàn dù blend trông mượt. Cần điều chỉnh tốc độ clip, ngưỡng blend, dữ liệu chuyển động hoặc áp dụng root motion có chủ đích; không giải quyết chỉ bằng tăng `Transition Duration`.

## 7. Thiết lập transition: điều kiện, thời gian và quyền ngắt

Chọn state nguồn, dùng **Make Transition**, click vào state đích, sau đó chỉnh thuộc tính trong Inspector của đường nối.

### Bảng cấu hình khởi điểm

Các thông số dưới đây là **gợi ý thực hành**, không phải preset bắt buộc:

| Transition | Has Exit Time | Conditions | Duration gợi ý |
| --- | --- | --- | --- |
| `Locomotion → JumpStart` | Tắt | `Grounded == false` | 0.05 s |
| `JumpStart → AirLoop` | Bật, Exit Time ≈ 0.85 | Không bắt buộc | 0.05 s |
| `AirLoop → Land` | Tắt | `Grounded == true` | 0.05 s |
| `Land → Locomotion` | Bật, Exit Time ≈ 0.8 | Không bắt buộc | 0.08 s |
| `Locomotion → Attack` | Tắt | Trigger `Attack`, `Grounded == true`, `Dead == false` | 0.05 s |
| `Attack → Locomotion` | Bật, Exit Time ≈ 0.9 | Không bắt buộc | 0.10 s |
| `Any State → Dead` | Tắt | `Dead == true` | 0.05 s |

Để nhập các duration trên theo **giây**, bật **Fixed Duration** của từng transition. Nếu bỏ chọn, duration thường được hiểu theo **tỷ lệ/normalized time** của state nguồn, nên con số 0.1 không nhất thiết tương ứng 0.1 giây.

### Has Exit Time khác Conditions như thế nào?

- **Has Exit Time**: state nguồn đi tới một mốc tiến độ của clip rồi mới có thể chuyển theo quy tắc. `Exit Time = 0.9` thường có nghĩa gần **90% một chu kỳ** (normalized time).
- **Conditions**: kiểm tra parameter để quyết định transition có hợp lệ không.
- **Có cả hai**: transition cần đáp ứng đồng thời thời điểm exit và các conditions thích hợp; nếu điều kiện không đúng tại cửa sổ xét, state có thể tiếp tục và chuyển sau hoặc không như mong muốn, tùy clip, vòng lặp và thời gian.

Đối với nút tấn công cần phản hồi nhanh, `Locomotion → Attack` thường **tắt Has Exit Time** để không đợi hết chu kỳ chạy. Đối với clip tấn công one-shot, `Attack → Locomotion` thường **bật Has Exit Time** để clip không bị cắt ngay khi trigger không còn.

**Không xem Exit Time là bộ đếm gameplay đáng tin cậy** cho gây sát thương, nạp đạn hoặc bất tử. Nó là cơ chế chuyển pose; những hành vi quan trọng cần trạng thái gameplay độc lập và quy tắc rõ khi clip bị gián đoạn.

### Interruption Source, Ordered Interruption và Self Transition

Khi một transition đang blend, một transition khác có thể được xét nếu cấu hình cho phép. Các thuộc tính như **Interruption Source**, **Ordered Interruption** và thứ tự transitions quyết định khả năng **ngắt một transition đang chạy**. Với `Any State`, còn phải xem **Can Transition To Self**.

Quy tắc thiết kế cho ví dụ:

- `Dead` cần ưu tiên cao hơn các animation thường. Đặt `Any State → Dead` và kiểm tra hành vi ngắt Attack/Jump.
- Không cho `Any State → Dead` tự lặp liên tục khi đã ở `Dead`: tắt **Can Transition To Self** nếu cần.
- Không đưa mọi hành động vào `Any State` chỉ để tiết kiệm đường nối. Trigger Attack từ mọi state có thể khiến nhân vật tấn công giữa lúc ngã hoặc đang chết.
- Khi phát hiện một transition bị gián đoạn ngoài dự kiến, kiểm tra **cả** parameter, điều kiện, thứ tự transition và cài đặt interruption; không chỉ chỉnh duration.

### Entry, Exit, Any State và sub-state machine

- **Entry:** điểm đi vào state machine; state mặc định `Locomotion` là đích thường gặp.
- **Any State:** đường có thể được xét từ nhiều state, phù hợp cho sự kiện ưu tiên cao như chết, nhưng phải hạn chế bằng điều kiện.
- **Exit:** dùng để rời một state machine/sub-state machine theo thiết kế Controller; không có nghĩa “kết thúc toàn bộ game”.
- **Sub-State Machine:** gom các state liên quan như locomotion/air/combat khi đồ thị lớn; không cần thiết cho bản demo nhỏ.

## 8. C# kết nối gameplay với Animator mà không hard-code nút

Với mô hình **in-place clips + gameplay motor** trong bài, thiết kế một component chuyên cập nhật **parameter**, không trực tiếp đặt vị trí Player.

Tạo `AnimatorCharacterPresenter.cs`:

```csharp
using UnityEngine;

public sealed class AnimatorCharacterPresenter : MonoBehaviour
{
    [SerializeField] private Animator animator;
    [SerializeField, Min(0.01f)] private float referenceRunSpeed = 6f;
    [SerializeField, Min(0f)] private float speedDampTime = 0.1f;

    private static readonly int SpeedHash =
        Animator.StringToHash("SpeedNormalized");
    private static readonly int GroundedHash =
        Animator.StringToHash("Grounded");
    private static readonly int AttackHash =
        Animator.StringToHash("Attack");
    private static readonly int DeadHash =
        Animator.StringToHash("Dead");

    private bool grounded;
    private bool dead;

    private void Awake()
    {
        if (animator == null)
            animator = GetComponentInChildren<Animator>();

        if (animator == null ||
            animator.runtimeAnimatorController == null)
        {
            Debug.LogError(
                "Missing Animator or Animator Controller.", this);
            enabled = false;
        }
    }

    // Gọi SAU khi motor đã cập nhật chuyển động.
    // horizontalWorldSpeed: độ lớn vận tốc ngang, world units/s.
    public void UpdateFromMotor(
        float horizontalWorldSpeed,
        bool isGrounded,
        bool isDead,
        float deltaTime)
    {
        if (!isActiveAndEnabled || animator == null)
            return;

        grounded = isGrounded;
        dead = isDead;

        float normalizedSpeed = dead
            ? 0f
            : Mathf.Clamp01(
                Mathf.Max(0f, horizontalWorldSpeed) /
                referenceRunSpeed);

        animator.SetFloat(
            SpeedHash, normalizedSpeed,
            speedDampTime, Mathf.Max(0f, deltaTime));

        animator.SetBool(GroundedHash, grounded);
        animator.SetBool(DeadHash, dead);

        if (dead)
            animator.ResetTrigger(AttackHash);
    }

    // Gọi từ hệ combat sau khi gameplay chấp nhận yêu cầu.
    public void RequestAttack()
    {
        if (!isActiveAndEnabled || animator == null ||
            dead || !grounded)
            return;

        animator.SetTrigger(AttackHash);
    }
}
```

**Lưu ý biên dịch và cấu hình:** class sử dụng UnityEngine và Animator API, không cần API input cụ thể. `Animator.StringToHash` giúp mã dùng ID thay cho chuỗi mỗi lần cập nhật, nhưng tên ban đầu vẫn phải khớp Controller.

### Truyền dữ liệu từ motor

Ví dụ nếu player di chuyển bằng `CharacterController`, sau khi motor gọi `controller.Move(...)`:

```csharp
// Đặt bên trong script motor đã có controller và presenter.
// isDead là trạng thái từ hệ health/gameplay.
Vector3 velocity = controller.velocity;

float horizontalSpeed = new Vector2(
    velocity.x, velocity.z).magnitude;

presenter.UpdateFromMotor(
    horizontalSpeed,
    controller.isGrounded,
    isDead,
    Time.deltaTime);
```

`CharacterController.velocity` phản ánh chuyển động của lần `Move` gần nhất; nó không nhất thiết đại diện mọi chuyển động do parent, teleport hoặc hệ khác gây ra. Với Rigidbody motor, nguồn vận tốc và thời điểm gọi sẽ khác, phụ thuộc phiên bản Unity/API và physics timestep. **Nguồn dữ liệu phải là motor đang sở hữu chuyển động**, không lấy từ `transform.position` của asset cấu hình.

**Khi gameplay chấp nhận một yêu cầu tấn công**, gọi `presenter.RequestAttack()` một lần. Không gọi `SetTrigger("Attack")` mỗi frame trong khi giữ phím, trừ khi game chủ động thiết kế auto-attack và đã kiểm soát nhịp đánh.

### Ưu điểm của component này

1. **Không gắn với thiết bị:** Input System, AI hoặc network có thể gửi cùng yêu cầu tấn công.
2. **Không nắm luật combat:** `RequestAttack()` được gọi *sau khi* hệ combat quyết định đòn đánh được chấp nhận; Presenter chỉ lo biểu diễn.
3. **Không thay motor:** `UpdateFromMotor` biến tốc độ gameplay thành parameter Blend Tree.
4. **Không nhân đôi trạng thái asset:** mỗi Animator instance nhận parameter riêng.
5. **Dễ kiểm thử:** có thể truyền số cố định như `speed=3`, `grounded=true` và xác minh parameter.

Đây là component minh họa, không tự xây cooldown hay một hệ combat state đầy đủ. Trong game thật, cần đồng bộ logic tấn công, khả năng bị ngắt, stun và state machine animation.

## 9. Lệnh tấn công, thời điểm va chạm và Animation Events

Một clip `Attack` có thể có các pha **chuẩn bị → vung vũ khí → thu hồi**. Nhưng Animator đang ở Attack không tự đồng nghĩa mục tiêu đã nhận sát thương.

Hai mô hình phổ biến:

| Mô hình | Cách hoạt động | Điều cần bảo đảm |
| --- | --- | --- |
| **Gameplay quyết định hit window** | Combat system bật/tắt hitbox hoặc tính hit tại thời điểm gameplay quy định; animation đồng bộ biểu diễn | Nếu animation bị ngắt, combat state cũng kết thúc đúng |
| **Animation Event hỗ trợ đồng bộ** | Clip có event phát ở frame keyframe để báo hiệu VFX, âm thanh hoặc mở hit window | Event có thể không chạy như dự kiến khi clip bị cắt/ngắt/đổi speed; cần fallback/cleanup |

**Animation Events** phù hợp để khởi phát hiệu ứng âm thanh bước chân, vệt chém, bụi tiếp đất hoặc thông báo thời điểm chuyển pha. Tuy nhiên chúng không nên là nguồn duy nhất quyết định một hành động gameplay quan trọng đã thành công, đặc biệt với mạng nhiều người chơi, rollback hoặc khi clip có thể bị skip.

### Dùng StateMachineBehaviour khi cần phản hồi enter/exit

Unity cho phép gắn `StateMachineBehaviour` vào state để nhận callback như `OnStateEnter` và `OnStateExit`. Đây có thể là cách làm sạch hiệu ứng khi rời một state, ví dụ tắt vệt kiếm khi Attack bị ngắt.

Nhưng không nên giấu toàn bộ damage, cập nhật điểm số hoặc logic lưu tiến trình trong các callback animation. Việc quản lý những điều này thuộc gameplay state/service; StateMachineBehaviour chỉ nên hỗ trợ phần trình diễn hoặc gửi tín hiệu có trách nhiệm rõ ràng.

### Attack bị ngắt bởi Dead

Nếu `Dead=true` khi Attack đang phát:

1. Hệ combat đặt nhân vật vào trạng thái chết, không cho nhận lệnh Attack mới.
2. Presenter set `Dead=true`, reset trigger Attack còn treo.
3. Controller có thể đi `Any State → Dead` theo cấu hình ưu tiên/ngắt.
4. Hệ combat phải dọn hitbox/âm thanh/vệt hiệu ứng đang active ngay cả khi clip không tới frame cuối.

**Không chỉ dựa vào `Attack → Locomotion` ở Exit Time 0.9** để dọn trạng thái, vì khi bị Dead ngắt, đường chuyển đó có thể không chạy.

## 10. Root motion và in-place: ai di chuyển nhân vật?

Đây là một lựa chọn kiến trúc quan trọng.

### In-place animation

Clip đi/chạy chủ yếu làm chân và thân cử động **tại chỗ**. Gameplay motor điều khiển `Transform`/`CharacterController`/`Rigidbody` theo vận tốc riêng; Animator chỉ cập nhật pose hiển thị.

**Phù hợp với ví dụ của bài**:

- Animator: `Apply Root Motion` **tắt**.
- Motor: quyết định tốc độ, hướng đi, trọng lực, va chạm.
- Presenter: gửi `SpeedNormalized` và `Grounded`.
- Camera: theo dõi root của nhân vật, không nhận chuyển động từ clip.

Ưu điểm: dễ giữ tốc độ nhất quán với input và va chạm. Nhược điểm: clip và tốc độ motor không khớp có thể tạo **foot sliding**.

### Root motion

Clip chứa chuyển động root; Animator có thể cung cấp **`deltaPosition`** và **`deltaRotation`** của animation. Khi dùng root motion, phải quyết định cách áp dụng displacement này lên motor/collider theo đúng loại controller.

- Với `Animator.applyRootMotion` và clip có root motion phù hợp, hệ animation có thể đóng vai trò nguồn chuyển động.
- Khi triển khai `OnAnimatorMove`, mã có thể lấy motion delta để đưa qua `CharacterController.Move` hoặc cơ chế Rigidbody thích hợp. Cần hiểu cách callback này thay đổi việc áp dụng root motion tự động.
- **Không** vừa áp displacement của Animator **vừa** nhân thêm vận tốc do motor tính như thể hai nguồn độc lập; nếu không nhân vật có thể chạy nhanh gấp đôi hoặc va chạm lệch.
- Với game có physics, network hoặc nhân vật chơi được điều khiển chính xác, cần kiểm thử thứ tự cập nhật và đồng bộ collider/visual rất kỹ.

| Tiêu chí | In-place + motor | Root motion |
| --- | --- | --- |
| Nguồn quãng đường | Gameplay motor | Clip/Animator delta được tích hợp |
| Kiểm soát tốc độ theo gameplay | Trực tiếp | Phải hòa hợp dữ liệu clip và gameplay |
| Độ khớp chân/địa hình | Có thể trượt nếu chưa tinh chỉnh | Có thể tự nhiên hơn khi clip tốt |
| Multiplayer / prediction | Thường dễ xác định mô hình hơn | Cần đồng bộ motion, prediction/rollback cẩn thận |
| Phù hợp bản demo | **Có** | Chỉ sau khi thiết kế lại motor |

Việc bật `Apply Root Motion` không tự làm animation “mượt hơn” trong mọi trường hợp; nó thay đổi trách nhiệm chuyển động.

## 11. Layers, Avatar Masks và khả năng mở rộng

Khi game cần **vừa chạy vừa vung kiếm**, một Base Layer full-body có thể khiến clip Attack thay thế toàn bộ pose chạy và làm chân dừng. Có thể cân nhắc **Animator Layers**:

- **Base Layer:** locomotion, jump, land, dead.
- **UpperBody Layer:** attack/reload/aim, sử dụng **Avatar Mask** để chỉ tác động lên tay, vai và thân trên.
- **Layer Weight:** tỷ trọng ảnh hưởng của layer, ví dụ 1 khi đang phát attack trong layer tương ứng.
- **Blending:** chế độ **Override** hoặc **Additive** phải phù hợp clip và pose nền; Additive yêu cầu dữ liệu/thiết kế tham chiếu đúng.

Không phải mọi rig đều tự hỗ trợ layer mask mong muốn. Với Humanoid, mask có thể dùng các nhóm cơ thể; với Generic, việc chọn Transform trong mask cần chính xác. Nếu chân bị ảnh hưởng khi tấn công, kiểm tra mask và cách clip animate root/bone.

### Các lựa chọn khác khi Controller lớn

- **Sub-State Machine:** gom Jump/Air/Land hoặc Attack Combo thành nhóm.
- **Animator Override Controller:** dùng lại cấu trúc Controller nhưng thay các clip theo loại nhân vật/vũ khí phù hợp. Nó **không tự thiết kế state machine mới**.
- **Blend Tree 2D:** dùng cho strafe/di chuyển theo hướng, ví dụ `MoveX` và `MoveY`; khác với 1D Speed chỉ phản ánh độ lớn.
- **Animation Rigging / IK:** điều chỉnh pose cuối theo mục tiêu; cần đánh giá dependency và update order.
- **Timeline/Playable API:** phù hợp cinematic hoặc hệ animation lập trình phức tạp; không thay thế mặc định cho Controller của nhân vật chơi.

Trong bản đầu tiên, dùng **một Base Layer** cho sáu state để dễ debug. Chỉ thêm layer/mask khi yêu cầu gameplay cần phối hợp nhiều phần cơ thể.

## 12. Debug Animator và các lỗi thường gặp

### Xem state/parameter trực tiếp

1. Chọn **đúng Animator instance trong Hierarchy** khi Play, không chỉ chọn asset Controller.
2. Mở **Animator window** và quan sát state đang active, transition đang blend và giá trị Parameters.
3. Kiểm tra Animator component có **Controller**, Avatar/rig hợp lệ và GameObject active.
4. Thử thay parameter trong Play Mode để tách lỗi Controller khỏi lỗi code.
5. Đối chiếu `SpeedNormalized`, `Grounded`, `Attack`, `Dead` với log motor/gameplay; đừng chỉ xem clip không chạy.
6. Xem **Animator Culling Mode**, layers, weight và root motion khi pose khác kỳ vọng.

Có thể dùng API debug (chỉ trong công cụ kiểm tra có kiểm soát):

```csharp
AnimatorStateInfo state =
    animator.GetCurrentAnimatorStateInfo(0);

bool inTransition = animator.IsInTransition(0);

Debug.Log(
    "Base state shortNameHash=" +
    state.shortNameHash +
    ", normalizedTime=" + state.normalizedTime +
    ", inTransition=" + inTransition);
```

`normalizedTime` có thể vượt 1 khi state loop nhiều vòng; không được xem đây là timestamp tuyệt đối của gameplay. Tránh log mỗi frame trên bản phát hành vì tạo chi phí và làm Console khó đọc.

### Bảng chẩn đoán

| Hiện tượng | Nguyên nhân hay gặp | Hướng kiểm tra |
| --- | --- | --- |
| Nhân vật đứng chữ T hoặc không animate | Controller/Avatar/rig/clip không hợp lệ hoặc Animator không active | Kiểm tra Animator, Rig import và clip preview |
| Walk không chuyển sang Run | `SpeedNormalized` không đổi, Blend Tree thresholds sai | Xem parameter runtime, ngưỡng 0/0.5/1 |
| Chạy chéo animation quá nhanh | Dùng tổng input không clamp hoặc thông số scale sai | Kiểm tra tốc độ motor và normalize |
| Nhảy rồi kẹt ở JumpStart | Transition exit time/conditions sai, clip thiếu hoặc loop sai | Xem đường `JumpStart → AirLoop` |
| Kẹt AirLoop dù đã chạm đất | `Grounded` không được cập nhật hoặc sensor sai | Kiểm tra motor/collider trước Animator |
| Attack phát liên tục | Gọi `SetTrigger` mỗi frame, `Any State` self transition hoặc state loop | Kiểm tra nguồn lệnh, transition và Loop Time |
| Attack bị cắt ngay | `Attack → Locomotion` không có Exit Time, duration/interruptions sai | Cấu hình exit time cho one-shot |
| Attack không phản hồi khi chạy | Transition có Has Exit Time chờ chu kỳ Walk/Run | Tắt Exit Time ở lối **vào** Attack |
| Dead không ghi đè Attack | `Any State → Dead`/conditions/interruption không phù hợp | Kiểm tra thứ tự và quyền ngắt |
| CharacterController chạy nhanh bất thường | Animator root motion và motor đều cộng dịch chuyển | Chọn một owner chuyển động |
| Chân trượt trên đất | Tốc độ world không khớp chu kỳ bước/clip | Hiệu chỉnh clip speed, blend thresholds hoặc root motion |
| Chỉ tay animate nhưng chân mất pose | Avatar Mask/layer mode/weight sai | Kiểm tra mask và Blend Mode |
| Clip không phát đúng trên enemy variant | Avatar/Controller/clip references không phù hợp | Mở Prefab Mode, test asset cụ thể |
| Event VFX không xuất hiện | Clip bị cắt trước frame chứa Animation Event | Dùng cleanup/fallback và xem đường transition |
| Animator tốn CPU trên nhiều enemy | Quá nhiều Animator active, rigs/layers phức tạp, callback dày | Profile trên device; culling/LOD/pooling theo nhu cầu |

**Không nhầm lỗi hiển thị với lỗi gameplay.** Nếu nhân vật vẫn di chuyển đúng nhưng “trượt chân”, xem clip/blend/tốc độ. Nếu nhân vật không di chuyển dù Run đang phát, xem motor và quyền sở hữu root motion.

## 13. Kiểm thử state machine trước khi phát hành

Tạo một scene `AnimatorLab` có `Hero.prefab`, mặt sàn Collider, camera và một input adapter để gọi motor + Presenter. Kết quả phụ thuộc clip được gán và luật motor, nhưng các **tiêu chí logic** có thể kiểm tra độc lập:

| Mã | Điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| AN-01 | Vào Play, `SpeedNormalized=0`, `Grounded=true` | Default Locomotion, Idle |
| AN-02 | `SpeedNormalized=0.5` | Blend Tree chủ yếu Walk |
| AN-03 | `SpeedNormalized=1` | Blend Tree chủ yếu Run |
| AN-04 | Từ Locomotion, `Grounded=false` | Vào JumpStart, sau đó AirLoop |
| AN-05 | Ở AirLoop, `Grounded=true` | Vào Land, rồi Locomotion |
| AN-06 | Ở Locomotion, gửi `Attack` một lần | Vào Attack không đợi hết chu kỳ locomotion |
| AN-07 | Attack one-shot gần kết thúc | Chuyển lại Locomotion đúng Exit Time |
| AN-08 | `Dead=true` khi đang Attack/Jump | Vào Dead theo quy tắc interruption đã thử |
| AN-09 | Dead active, lặp RequestAttack | Không quay lại Attack |
| AN-10 | Hai prefab dùng chung Controller | Parameters/state hai Animator instance độc lập |
| AN-11 | `Apply Root Motion` tắt, chạy với motor | Không cộng hai nguồn displacement |
| AN-12 | Đổi frame rate hoặc thiết bị nhập | Gameplay tốc độ đúng; pose có thể blend nhưng không đổi luật |
| AN-13 | Attack bị ngắt trước frame hiệu ứng | Gameplay vẫn dọn hitbox và trạng thái liên quan |
| AN-14 | Build thiết bị đích | Controller/Avatar/clip đầy đủ; không mất pose hoặc spike bất thường |

Khi test AN-04/AN-05, thay `Grounded` thủ công trong Play Mode chỉ giúp kiểm tra **transition**. Nó không chứng minh motor nhảy đúng về mặt physics; bài kiểm thử tích hợp phải kiểm tra cả thay đổi vận tốc Y, chạm mặt đất và collider.

### Hiệu năng và vòng đời

- Animator và skinning có chi phí khi có nhiều nhân vật hoặc nhiều layer/mask; xem **Profiler** và đo trên thiết bị đích.
- Chỉ duy trì Animator active cho đối tượng cần update pose; cân nhắc culling phù hợp nhưng phải kiểm tra hành vi game logic/Animation Events khi renderer không còn được nhìn thấy.
- Với **object pooling**, trước khi tái sử dụng enemy cần reset `Dead`, trigger, state gameplay và trạng thái pose theo một quy trình kiểm soát. Không giả định `Start` chạy lại mỗi lần object được lấy từ pool.
- Đóng gói asset: `Animator Controller`, clips, Avatar, model và prefab references phải được đưa vào player build hoặc được tải qua hệ quản lý tài nguyên phù hợp. Dự án dùng Addressables cần quản lý lifecycle/load handles của cả dependency.

## 14. Bài tập thực hành có đáp án đối chiếu

**Bối cảnh:** game hành động 3D có player đi bộ, chạy, nhảy và tấn công. Player di chuyển bằng motor với tốc độ chạy tham chiếu **6 unit/giây**, còn clip Idle/Walk/Run là **in-place**. Nhân vật chỉ tấn công khi còn sống và đang chạm đất.

### Đầu vào

- Một prefab `Hero` đã có Animator, model/rig phù hợp.
- Clip `Idle`, `Walk`, `Run`, `JumpStart`, `AirLoop`, `Land`, `Attack` và `Dead`.
- Parameters `SpeedNormalized` (Float), `Grounded` (Bool), `Attack` (Trigger), `Dead` (Bool).
- Blend Tree 1D có thresholds **0**, **0.5** và **1**.
- `Attack` là one-shot, có thể bị `Dead` ngắt.
- Gameplay motor xác định vận tốc ngang, grounded và trạng thái chết; Animator không tự tính damage.

### Yêu cầu triển khai

1. Tạo `Hero.controller` và gán cho prefab.
2. Dựng sơ đồ `Locomotion → JumpStart → AirLoop → Land → Locomotion`; thêm `Locomotion → Attack → Locomotion` và `Any State → Dead`.
3. Gán các conditions, Exit Time và duration theo bảng ở mục 7.
4. Tạo Blend Tree Idle/Walk/Run theo `SpeedNormalized`.
5. Gắn `AnimatorCharacterPresenter`; từ motor truyền `horizontalSpeed`, `Grounded`, `Dead` sau khi cập nhật movement.
6. Sau khi hệ combat chấp nhận đòn đánh, gọi `RequestAttack()`. Thử nhấn liên tục, nhảy và chết khi Attack đang diễn ra.
7. Tắt **Apply Root Motion** để motor sở hữu vị trí; kiểm tra không có dịch chuyển kép.
8. Kiểm tra từng ca AN-01 đến AN-14 và ghi nhận Animator Parameters/Transitions.
9. Nếu có player build, thử trên thiết bị đích và đối chiếu CPU Animator, mesh/skin rendering, bộ nhớ và thời gian tải clip.

### Câu hỏi tự đối chiếu

**1. Tại sao `SpeedNormalized=0.5` không cần transition Walk riêng?**

Vì `Locomotion` là Blend Tree 1D, nó tự phối hợp clip theo ngưỡng. `0.5` chủ yếu chọn Walk; state machine vẫn đang ở **Locomotion**.

**2. Khi nhân vật chạy 3 unit/giây và referenceRunSpeed=6, parameter bằng bao nhiêu?**

\[
SpeedNormalized=\operatorname{Clamp01}(3/6)=0.5
\]

Do đó Blend Tree nhận giá trị tương ứng Walk. Nếu dùng damping, giá trị runtime có thể tiến dần tới 0.5 thay vì nhảy lập tức.

**3. Vì sao transition vào Attack thường tắt Has Exit Time?**

Để yêu cầu tấn công được phản hồi theo điều kiện gameplay, không phải đợi hết chu kỳ Walk/Run. Transition từ Attack **ra Locomotion** có thể dùng Exit Time để giữ đủ clip one-shot.

**4. Vì sao `Dead` dùng Bool thay vì Trigger trong thiết kế này?**

Vì chết là trạng thái gameplay kéo dài. `Dead=true` ngăn quay lại animation hoạt động; Trigger chỉ mô tả một yêu cầu sự kiện và không tự ghi nhớ luật sống/chết.

**5. Root motion bật đồng thời với motor di chuyển thì có thể xảy ra gì?**

Cùng một quãng đường bị hai hệ áp dụng, làm nhân vật tăng tốc hoặc collider và hình ảnh lệch nhau. Phải chọn một chủ thể điều khiển world movement và tích hợp chuyển động còn lại theo kế hoạch.

**6. Animation Event đánh trúng mục tiêu có đủ làm hệ combat đáng tin cậy không?**

Không. Clip có thể bị ngắt, culling hoặc đổi tốc độ; nên có combat state/hit window rõ ràng và cleanup cho những trạng thái bị gián đoạn. Animation Event chỉ là một tín hiệu trình diễn hoặc một phần có kiểm chứng của luồng đồng bộ.

**7. Nếu Run vẫn phát khi player đứng yên, nên kiểm tra gì đầu tiên?**

Giá trị `SpeedNormalized` runtime, nguồn vận tốc từ motor, Animator đúng instance và Blend Tree thresholds. Không bắt đầu bằng việc thay clip.

## 15. Ghi nhớ

Một Animator Controller tốt không phải Controller có nhiều đường nối nhất, mà là Controller có **trách nhiệm rõ ràng và hành vi dễ kiểm chứng**:

- **Clip** định nghĩa pose theo thời gian; **State** phát clip hoặc Blend Tree.
- **Parameter** là đầu vào từ gameplay; **Transition** điều khiển điều kiện, thời điểm và cách hòa trộn.
- **Blend Tree** xử lý chuyển mượt các giá trị liên tục như tốc độ; **Trigger** dùng cho yêu cầu sự kiện; **Bool** dùng cho trạng thái kéo dài.
- **Exit Time** phù hợp khi cần giữ thời lượng clip one-shot; **interruption** phải được thiết kế để trạng thái ưu tiên cao như Dead hoạt động.
- **In-place** và **root motion** là hai mô hình quyền sở hữu chuyển động khác nhau; không vô tình cộng đôi.
- **Gameplay là nguồn chân lý của luật chơi**; Animator là hệ trình diễn pose có thể bị cắt, blend hoặc thay đổi.
- **Đọc parameter, quan sát state và test trên player build** trước khi tối ưu Animator hoặc thêm layers.

Với cách tổ chức đó, dự án **GAME_UNITY** có thể mở rộng từ một prefab nhân vật sang nhiều enemy, vũ khí và góc nhìn mà vẫn giữ được code C#, điều khiển vật lý, camera và animation nhất quán.
