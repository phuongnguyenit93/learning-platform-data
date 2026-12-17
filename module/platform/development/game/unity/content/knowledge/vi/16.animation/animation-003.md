# Điều khiển parameter, blend tree và lớp animation trong Unity

> **Chương:** Animation  
> **Phạm vi GAME_UNITY:** Xây dựng và phát hành game Unity với scene, GameObject, prefab, script C# và `MonoBehaviour`; phối hợp animation với input, di chuyển vật lý, camera, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo **Animator Controller** với các parameter `Float`, `Bool`, `Int` và `Trigger`, phân biệt điều kiện chuyển trạng thái với dữ liệu gameplay.
2. Thiết lập **Blend Tree 1D** cho Idle–Walk–Run và lựa chọn **Blend Tree 2D** khi cần chuyển động theo hướng.
3. Sử dụng **Animation Layer**, **Avatar Mask**, `Override` và `Additive` để kết hợp chuyển động toàn thân với động tác thân trên.
4. Gửi parameter từ script C# một cách có kiểm soát; dùng damping, sự kiện hợp lệ và tránh kích hoạt lại animation mỗi frame.
5. Chẩn đoán vấn đề transition, blend, đồng bộ root motion, layer weight và animation event.
6. Kiểm tra kết quả trên prefab/scene, đo Profiler và tối ưu cho số lượng nhân vật trên thiết bị đích.

## 1. Kiến trúc đúng: gameplay quyết định, Animator biểu diễn

Giả sử một nhân vật game hành động có thể đứng, đi, chạy, nhảy, ngắm bắn và bắn. Một lỗi thiết kế thường gặp là để nhiều script độc lập ra lệnh trực tiếp cho Animator rồi suy ra logic game từ clip đang chạy: script input yêu cầu chạy, script vũ khí yêu cầu bắn, script máu lại yêu cầu chết. Các lệnh có thể cạnh tranh với nhau hoặc xảy ra sai thứ tự.

Một cách tổ chức rõ ràng hơn:

```text
Input / AI
    |
    v
Character Motor + Gameplay State
    |  speed, local direction, grounded, aim state
    |  fire accepted, hit reaction
    v
Animation Presenter (MonoBehaviour)
    |  SetFloat / SetBool / SetTrigger
    v
Animator Controller
    ├── Base Layer: Locomotion + Jump/Fall
    │   └── Blend Tree: Idle / Walk / Run
    └── UpperBody Layer (Avatar Mask)
        └── AimPose / Fire
    |
    v
SkinnedMeshRenderer / Animation Pose / VFX
```

**Nguồn sự thật gameplay** vẫn là controller hoặc state machine (được phép di chuyển, vũ khí còn đạn, nhân vật đã chết...). Animator nhận **kết quả cần trình diễn**. Nếu animation bị trễ một frame hoặc transition đang blend, game không được tự ý cấp thêm đòn đánh hay hồi sinh vì clip chưa đổi.

| Thành phần | Câu hỏi nó trả lời |
| --- | --- |
| Input System / AI | Người chơi hoặc AI muốn làm gì? |
| Character Motor / gameplay | Có được làm không? Vận tốc và grounded hiện tại là bao nhiêu? |
| Animation Presenter | Giá trị nào cần đưa vào các parameter và khi nào phát trigger? |
| Animator Controller | Dùng clip nào, trộn theo tỷ lệ nào, chuyển state và layer ra sao? |
| Renderer / camera / audio | Kết quả được hiển thị, quan sát và phát âm như thế nào? |

## 2. Chuẩn bị Animator Controller và dữ liệu animation

### 2.1. Các asset cần có

Trong một dự án 3D, chuẩn bị các clip tương thích với cùng rig/avatar:

- `Idle`: nhân vật đứng yên, thường loop.
- `Walk`: đi bộ, thường loop.
- `Run`: chạy, thường loop.
- `JumpStart` / `Fall` hoặc một clip nhảy phù hợp gameplay.
- `AimPose`: tư thế ngắm (có thể loop).
- `Fire`: động tác bắn một lần, thích hợp chỉ tác động thân trên.

Các clip nhập từ FBX cần được kiểm tra **Rig** (Humanoid hoặc Generic), Avatar hợp lệ, khả năng loop, hướng trước của model và root transform. Không dùng hai clip thuộc các skeleton không tương thích rồi mong Blend Tree tự sửa sai lệch bone.

**Cách tạo:**

1. Trong Project, tạo `Animator Controller`, ví dụ `PlayerCombat.controller`.
2. Chọn prefab `Player`, đặt component `Animator` trên object chứa rig phù hợp (thường `VisualRoot`); kéo controller vào trường **Controller**.
3. Mở **Window > Animation > Animator**, chọn controller và xem các tab **Layers**, **Parameters**.
4. Xác nhận nhân vật có một nguồn điều khiển vị trí rõ ràng: nếu dùng `CharacterController` hoặc `Rigidbody` để di chuyển, thường bắt đầu bằng cách **tắt Apply Root Motion** và dùng các clip locomotion *in-place*.

**Phân biệt asset:**

| Asset/component | Công việc |
| --- | --- |
| Animation Clip | Lưu keyframe của pose/thuộc tính theo thời gian. |
| Animator Controller | Định nghĩa state, transition, blend tree, parameter và layer. |
| Animator (component) | Thực thi controller trên một nhân vật instance. |
| Avatar / Rig | Ánh xạ cấu trúc bone để clip tác động đúng nhân vật. |
| Avatar Mask | Chọn phần cơ thể hoặc nhánh Transform chịu ảnh hưởng của một layer. |

Một `PlayerCombat.controller` có thể được **nhiều prefab instance** dùng chung. Parameter runtime nằm trong **Animator component của từng instance**, không phải một bộ parameter toàn cục được ghi vào controller asset.

## 3. Các loại Animator Parameter và cách chọn

| Loại | Dữ liệu | Ví dụ | Phù hợp khi |
| --- | --- | --- | --- |
| **Float** | Số thực liên tục | `Speed`, `MoveX`, `MoveY` | Blend Tree hoặc điều kiện theo ngưỡng. |
| **Bool** | Đúng/sai có thời gian duy trì | `Grounded`, `Aiming` | Trạng thái kéo dài qua nhiều frame. |
| **Int** | Số nguyên rời rạc | `WeaponType` | Nhiều chế độ có cùng một danh mục. |
| **Trigger** | Tín hiệu yêu cầu một lần | `Fire`, `Hit` | Kích hoạt transition sự kiện, không giữ trạng thái lâu dài như Bool. |

Ví dụ bộ parameter của bài:

| Tên | Type | Giá trị/quy ước |
| --- | --- | --- |
| `Speed` | Float | 0–1: tốc độ ngang chuẩn hóa theo tốc độ tối đa. |
| `MoveX` | Float | -1..1: thành phần di chuyển ngang trong local space. |
| `MoveY` | Float | -1..1: thành phần di chuyển tiến/lùi trong local space. |
| `Grounded` | Bool | Đã xác nhận chạm mặt đất theo luật motor. |
| `Aiming` | Bool | Gameplay đang cho phép/đang ở chế độ ngắm. |
| `Fire` | Trigger | Một yêu cầu phát animation bắn đã được gameplay chấp nhận. |

**Ba nguyên tắc:**

1. Đặt tên chính xác, nhất quán giữa Animator và C#: `Speed` khác `speed`. Sai tên hoặc kiểu parameter có thể gây cảnh báo hay hành vi không mong muốn.
2. Chỉ cập nhật **Float/Bool** khi có dữ liệu tương ứng; không gọi `SetTrigger("Fire")` liên tục trong `Update` khi người chơi đang giữ nút.
3. `Trigger` là **yêu cầu transition**, không phải lệnh gameplay có bảo đảm thực thi: nếu không có transition hợp lệ hoặc đang bị chặn, animation có thể không chạy như mong đợi. Logic gây sát thương/tiêu đạn phải do gameplay xử lý theo quy tắc riêng.

### 3.1. Trigger so với Bool

`Aiming = true` thường kéo dài trong lúc giữ nút ngắm; `Fire` chỉ gửi một tín hiệu mỗi phát bắn được chấp nhận. Nếu biến mọi thứ thành trigger, bạn khó biểu diễn trạng thái ngắm liên tục. Nếu dùng Bool `IsFiring` cho một phát bắn ngắn mà không reset đúng thời điểm, animation có thể kẹt ở trạng thái Fire.

Khi hủy một hành động trước lúc Animator tiêu thụ trigger, có thể gọi `ResetTrigger` theo chính sách cụ thể; không reset mọi trigger tùy tiện mỗi frame vì dễ làm mất sự kiện hợp lệ.

## 4. Blend Tree 1D: Idle, Walk và Run

Blend Tree trộn nhiều clip theo giá trị parameter, thay vì tạo nhiều transition qua lại giữa Idle, Walk và Run ở các ngưỡng cứng.

### 4.1. Tạo trong Animator

1. Trên **Base Layer**, tạo state tên `Locomotion`, loại **From New Blend Tree**.
2. Đặt `Locomotion` thành state mặc định (nếu nhân vật khởi tạo đứng yên).
3. Double-click vào Blend Tree, chọn **Blend Type = 1D**.
4. Chọn **Parameter = Speed**; thêm ba Motion `Idle`, `Walk` và `Run`.
5. Tắt **Automate Thresholds** nếu muốn nhập rõ các ngưỡng; ví dụ:

| Motion | Threshold `Speed` | Diễn giải |
| --- | ---: | --- |
| `Idle` | 0,0 | Đứng yên. |
| `Walk` | 0,5 | Đi với tốc độ vừa. |
| `Run` | 1,0 | Chạy tối đa. |

Giữa ngưỡng 0 và 0,5, tree có thể trộn Idle/Walk; giữa 0,5 và 1,0 có thể trộn Walk/Run. Các threshold là **giá trị parameter**, không phải tốc độ mét/giây mà Unity tự suy ra. Nếu `maxSpeed = 5 unit/s` thì giá trị `Speed = 0,5` có nghĩa **2,5 unit/s chỉ khi script đã chuẩn hóa theo maxSpeed như quy ước**.

```text
Speed = 0.0       0.25       0.5       0.75       1.0
           |----------|----------|----------|----------|
Motion     Idle      Idle/Walk    Walk     Walk/Run     Run
```

**Blend Tree không tự tạo chuyển động gameplay.** Nó chỉ trộn pose; controller di chuyển vẫn phải áp vận tốc hoặc lực phù hợp. Với clip chạy có sải chân khác vận tốc thật, có thể xảy ra **foot sliding** dù Blend Tree hoạt động đúng.

### 4.2. Damping parameter để giảm giật

Khi gamepad đổi hướng/tốc độ liên tục, gán `Speed` ngay lập tức có thể làm animation giật. `Animator.SetFloat` có overload hỗ trợ `dampTime` và `deltaTime`:

```csharp
// Giả sử đã có Animator animator.
int speedId = Animator.StringToHash("Speed");
float normalizedSpeed = 0.7f;

animator.SetFloat(
    speedId,
    normalizedSpeed,
    0.12f,
    Time.deltaTime);
```

Giá trị 0,12 giây là **tham số tinh chỉnh cảm giác**, không phải đáp án cho mọi nhân vật. Damping của Animator làm mượt **animation parameter**, còn gia tốc/giảm tốc của motor làm mượt **chuyển động thật**. Nếu dùng cả hai, phải kiểm tra hiệu ứng cộng dồn: nhân vật có thể đã dừng nhưng clip vẫn đi thêm một chút.

**Đừng nhầm giảm giật với xóa trễ input:** với game cần cảm giác đáp ứng rất nhanh, damping quá lớn sẽ khiến animation chậm theo hành động. Thử cùng input trên keyboard, gamepad analog và mobile; xem trạng thái hình ảnh khi nhân vật vừa nhả nút.

## 5. Blend Tree 2D: đi theo hướng và strafing

Một game bắn súng có nhân vật luôn nhìn mục tiêu nhưng đi tiến/lùi/ngang. Lúc đó chỉ có `Speed` không đủ: hai hướng có cùng tốc độ nhưng dáng bước khác nhau.

### 5.1. Thiết kế hai parameter local

- `MoveX`: vận tốc ngang trái/phải **theo hướng nhân vật đang nhìn**.
- `MoveY`: vận tốc tiến/lùi theo hướng đó.
- Cùng đưa về khoảng gần `[-1, 1]`; khi di chuyển chéo, có thể giới hạn độ dài vector để tránh chạy nhanh hơn.

Ví dụ một tree 2D:

```text
                    MoveY (+1)
                       Forward
                          ^
                          |
   StrafeLeft (-1,0)  Idle(0,0)  StrafeRight (+1,0)
                          |
                          v
                      Backward
                    MoveY (-1)
```

Trong Animator:

1. Tạo state `DirectionalLocomotion` loại Blend Tree trên Base Layer, hoặc một **blend tree lồng nhau** nếu controller cần hai chế độ locomotion khác nhau.
2. Chọn hai parameter `MoveX` và `MoveY`.
3. Với clip Idle ở gốc và clip di chuyển theo hướng, cân nhắc **2D Freeform Directional**. Nếu dữ liệu biểu diễn tọa độ 2D tổng quát chứ không chỉ hướng, cân nhắc **2D Freeform Cartesian**; **2D Simple Directional** phù hợp những trường hợp mỗi hướng có một motion tương ứng.
4. Đặt các motion ở vị trí 2D hợp lý, kiểm tra kết quả khi trộn theo đường chéo và gần tâm.

### 5.2. Chọn đúng kiểu tree

| Kiểu Blend Tree | Cách hiểu | Tình huống thường phù hợp |
| --- | --- | --- |
| **1D** | Trộn theo một scalar. | Idle/Walk/Run bằng `Speed`. |
| **2D Simple Directional** | Trộn theo hướng, cấu trúc clip theo hướng đơn giản. | Các hướng rời rạc, không có nhiều clip cùng hướng với tốc độ khác. |
| **2D Freeform Directional** | Hỗ trợ thông tin hướng và tốc độ với motion bố trí phù hợp. | Idle và các vận tốc/điều khiển theo hướng phức tạp hơn. |
| **2D Freeform Cartesian** | Trộn theo vị trí tọa độ 2D tùy ý. | Hai đại lượng độc lập, không nhất thiết mô tả vector hướng. |

Chọn 1D **hoặc** 2D theo phong cách chơi. Không đưa cả `Speed` và `MoveX/MoveY` vào hai state locomotion đang chồng animation toàn thân mà không có điều kiện rõ: chúng có thể tranh quyền hiển thị clip và gây chuyển state không cần thiết.

### 5.3. Local space là yếu tố quyết định

Nếu camera xoay hoặc nhân vật đổi hướng nhìn, `worldVelocity.x/z` không còn tương ứng trái/phải/trước/sau của nhân vật. Thông thường cần:

```csharp
Vector3 horizontalVelocity =
    new Vector3(worldVelocity.x, 0f, worldVelocity.z);

Vector3 localVelocity =
    facingRoot.InverseTransformDirection(horizontalVelocity);

float moveX = Mathf.Clamp(localVelocity.x / maxSpeed, -1f, 1f);
float moveY = Mathf.Clamp(localVelocity.z / maxSpeed, -1f, 1f);
```

`facingRoot` phải là Transform biểu diễn **hướng nhân vật dùng để di chuyển/ngắm**. Không tự động lấy bone hoặc visual mesh đang bị clip xoay làm gốc chuyển đổi: animation có thể làm giá trị local thay đổi theo pose và gây feedback ngoài ý muốn.

## 6. Animation Layers và Avatar Mask

Khi nhân vật đang chạy mà vẫn ngắm/bắn, bạn có thể giữ animation chân từ **Base Layer** và dùng **UpperBody Layer** chỉ điều khiển thân trên.

```text
Base Layer (weight nền)
    Locomotion Blend Tree (Idle / Walk / Run)
    Jump / Fall
                    \
                     +-- Animator tổng hợp pose -> nhân vật
                    /
UpperBody Layer (weight 0..1)
    Avatar Mask: vai, tay, thân trên
    AimPose <-> Fire
```

### 6.1. Tạo layer thân trên

1. Trong Animator Controller, mở tab **Layers**, nhấn **+** để tạo layer `UpperBody`.
2. Chọn blending mode **Override** cho tình huống thay pose của bone thân trên bằng animation ngắm/bắn.
3. Tạo **Avatar Mask** asset, chọn vùng **Upper Body / tay / vai / đầu** thích hợp với rig. Với **Humanoid**, mask có tùy chọn nhóm body part; với rig **Generic** có thể dùng Transform mask theo hierarchy.
4. Gán Avatar Mask cho `UpperBody`.
5. Trong layer, đặt một state mặc định `AimPose` (clip tương thích rig) và state `Fire` (clip bắn một lần).
6. Tạo transition `AimPose → Fire` bằng parameter Trigger `Fire`; transition trở lại `AimPose` theo Exit Time hoặc một điều kiện hoàn thành phù hợp.
7. Khi người chơi không ngắm, cho **layer weight = 0** để Base Layer điều khiển toàn thân. Khi ngắm, tăng weight dần tới 1 để upper body hiển thị AimPose/Fire.

**Phạm vi ví dụ:** game cho phép bắn khi đã vào chế độ ngắm; gameplay chỉ gọi trigger `Fire` sau khi kiểm tra đạn, cooldown và `Aiming`. Nếu game cho bắn ngay cả khi không ngắm, phải thiết kế thêm một đường trình diễn phù hợp (ví dụ bật layer tạm thời hoặc transition full-body), không gửi trigger vào layer có weight 0 rồi mong người chơi nhìn thấy động tác.

### 6.2. Override và Additive khác nhau

| Layer Blending | Tác động | Chú ý |
| --- | --- | --- |
| **Override** | Pose của layer trên ghi đè các bone/properties được mask theo weight. | Thường dễ hiểu cho tư thế ngắm, thay động tác thân trên. |
| **Additive** | Cộng phần **chênh lệch pose** của clip theo reference pose. | Clip phải được chuẩn bị thích hợp cho cách cộng; có thể biến dạng nếu reference/pose sai. |

Additive không có nghĩa “tự nhiên làm mọi animation đẹp hơn”. Một clip quay vai lớn được dùng additive với reference không phù hợp có thể tạo tư thế lệch hoặc xoắn bone. Khi mới triển khai aim/fire, **Override + Avatar Mask** là điểm bắt đầu dễ đoán; chỉ chuyển sang Additive khi clip/rig được thiết kế cho nó.

### 6.3. Layer weight và thứ tự

`Animator.SetLayerWeight(layerIndex, 0f..1f)` kiểm soát mức ảnh hưởng của layer (với những giới hạn cụ thể theo cấu hình). Layer có thứ tự trong controller; sự kết hợp mask, mode và weight quyết định pose cuối. Nếu `UpperBody` đang weight 0, bạn vẫn có thể thấy state Fire chạy trong Animator window nhưng **không thấy thân trên bắn**.

Một số controller còn hỗ trợ **Sync Layer** nhằm dùng cùng cấu trúc state machine nhưng thay animation theo lớp. Tính năng đó hữu ích với nhiều biến thể animation chung state, nhưng không phải lựa chọn bắt buộc cho ví dụ độc lập `UpperBody`.

## 7. Transition: tránh kẹt state và giật animation

### 7.1. Quy tắc cho locomotion và hành động

| Chuyển trạng thái | Điều kiện gợi ý | Exit Time | Lưu ý |
| --- | --- | --- | --- |
| Entry → Locomotion | State mặc định. | Không cần. | Blend Tree tự trộn theo parameter Speed. |
| Locomotion → Jump/Fall | `Grounded == false` hoặc tín hiệu JumpAccepted theo gameplay. | Thường **tắt** nếu cần phản ứng ngay. | Không đợi hết chu kỳ Walk mới bắt đầu rơi. |
| Jump/Fall → Locomotion | `Grounded == true` và state hợp lệ. | Theo clip/luật; thường ưu tiên về grounded. | Không lặp trigger nhảy liên tục. |
| Upper AimPose → Fire | Trigger `Fire`. | Thường **tắt** để bắn đúng thời điểm chấp nhận lệnh. | Clip có thể chạy một lần. |
| Upper Fire → AimPose | Clip Fire tới thời điểm kết thúc hoặc có marker phù hợp. | Thường **bật** với clip one-shot. | Điều chỉnh transition duration để tránh snap. |

**Has Exit Time** giúp transition đợi một thời điểm tương đối trong clip. Nó hợp lý với hành động cần hoàn tất một chu kỳ; nhưng nếu bật cho Jump khẩn cấp hoặc Hit phản hồi ngay, nhân vật có thể “đứng chờ” hết clip khác trước khi chuyển.

**Transition Duration** quá dài làm animation mờ/chậm; quá ngắn gây giật. **Interruption Source** và **Ordered Interruption** quyết định khi đang chuyển có được chen bởi transition khác không. Với các state như Death/Hit/Stun, phải đặt quy tắc ưu tiên phù hợp gameplay thay vì tạo nhiều Any State transitions không được kiểm soát.

### 7.2. Any State và trigger lặp

`Any State → Hit` hữu ích nếu đòn đau phải phản hồi từ nhiều trạng thái, nhưng nếu trigger được phát mỗi frame, state Hit có thể bị yêu cầu vào lại liên tục. Tùy điều kiện interruption và setting transition, kết quả là animation không bao giờ hoàn tất hoặc bị giật.

Một chính sách an toàn:

1. Gameplay xử lý sát thương, cooldown và state hợp lệ.
2. Chỉ gửi `SetTrigger("Hit")` khi sự kiện **thực sự xảy ra**.
3. Không dựa vào animation event để quyết định sát thương đã xảy ra hay chưa nếu luật game cần tính ngay.
4. Khi chết, hủy các hành động không còn hợp lệ và chuyển state Death theo luồng rõ ràng.

**Transition không thay thế FSM gameplay.** Animator điều khiển clip và blend, còn logic sống/chết/có thể bắn do gameplay chịu trách nhiệm.

## 8. Ví dụ C#: một presenter cập nhật cả Blend Tree và layer

Tạo file **`PlayerAnimationPresenter.cs`**. Đặt component này trên root nhân vật hoặc một GameObject phù hợp, rồi kéo **Animator của VisualRoot** và **Facing Root** vào Inspector. Ví dụ giả định controller có đầy đủ sáu parameter và layer tên `UpperBody` như đã thiết lập.

```csharp
using UnityEngine;

public sealed class PlayerAnimationPresenter : MonoBehaviour
{
    private static readonly int SpeedId =
        Animator.StringToHash("Speed");
    private static readonly int MoveXId =
        Animator.StringToHash("MoveX");
    private static readonly int MoveYId =
        Animator.StringToHash("MoveY");
    private static readonly int GroundedId =
        Animator.StringToHash("Grounded");
    private static readonly int AimingId =
        Animator.StringToHash("Aiming");
    private static readonly int FireId =
        Animator.StringToHash("Fire");

    [Header("References")]
    [SerializeField] private Animator animator;
    [SerializeField] private Transform facingRoot;

    [Header("Tuning")]
    [SerializeField, Min(0.01f)] private float maxMoveSpeed = 5f;
    [SerializeField, Min(0f)] private float parameterDampTime = 0.10f;
    [SerializeField, Min(0f)] private float layerBlendSpeed = 6f;
    [SerializeField] private string upperBodyLayer = "UpperBody";

    private int upperBodyLayerIndex = -1;
    private float desiredUpperBodyWeight;
    private bool isAiming;

    private void Awake()
    {
        if (animator == null)
            animator = GetComponentInChildren<Animator>();

        if (facingRoot == null)
            facingRoot = transform;

        if (animator == null)
        {
            Debug.LogError("Thiếu Animator reference.", this);
            enabled = false;
            return;
        }

        upperBodyLayerIndex = animator.GetLayerIndex(upperBodyLayer);
        if (upperBodyLayerIndex < 0)
            Debug.LogWarning("Không tìm thấy UpperBody layer.", this);

        // Khởi động ở tư thế không ngắm.
        if (upperBodyLayerIndex >= 0)
            animator.SetLayerWeight(upperBodyLayerIndex, 0f);
    }

    // Gọi sau bước cập nhật chuyển động của motor.
    public void ApplyMotorSample(
        Vector3 worldVelocity, bool grounded)
    {
        if (animator == null) return;

        Vector3 planar = new Vector3(
            worldVelocity.x, 0f, worldVelocity.z);

        float safeSpeed = Mathf.Max(0.01f, maxMoveSpeed);
        float speed01 = Mathf.Clamp01(planar.magnitude / safeSpeed);

        Vector3 local = facingRoot.InverseTransformDirection(planar);
        float moveX = Mathf.Clamp(local.x / safeSpeed, -1f, 1f);
        float moveY = Mathf.Clamp(local.z / safeSpeed, -1f, 1f);

        float dt = Time.deltaTime;
        animator.SetFloat(
            SpeedId, speed01, parameterDampTime, dt);
        animator.SetFloat(
            MoveXId, moveX, parameterDampTime, dt);
        animator.SetFloat(
            MoveYId, moveY, parameterDampTime, dt);
        animator.SetBool(GroundedId, grounded);
    }

    public void SetAiming(bool aiming)
    {
        if (animator == null) return;

        isAiming = aiming;
        desiredUpperBodyWeight = aiming ? 1f : 0f;
        animator.SetBool(AimingId, aiming);

        if (!aiming)
            animator.ResetTrigger(FireId);
    }

    // Chỉ gọi SAU KHI gameplay cho phép bắn.
    public void OnFireAccepted()
    {
        if (animator == null || !isAiming) return;

        animator.SetTrigger(FireId);
    }

    private void Update()
    {
        if (animator == null || upperBodyLayerIndex < 0)
            return;

        float current = animator.GetLayerWeight(upperBodyLayerIndex);
        float next = Mathf.MoveTowards(
            current,
            desiredUpperBodyWeight,
            layerBlendSpeed * Time.deltaTime);

        animator.SetLayerWeight(upperBodyLayerIndex, next);
    }
}
```

### 8.1. Đoạn nối với character motor

Với motor dùng `CharacterController.Move`, sau khi motor đã di chuyển trong frame có thể truyền trạng thái thực:

```csharp
// Minh họa đoạn code BÊN TRONG motor có controller và presenter:
CollisionFlags flags = controller.Move(displacement);

bool grounded = (flags & CollisionFlags.Below) != 0;
animationPresenter.ApplyMotorSample(controller.velocity, grounded);
```

Đây là **đoạn ghép**, không phải một script C# độc lập. Khi tích hợp, bạn cần field/reference `animationPresenter` và xác định rõ motor gọi ở thời điểm nào. Lợi ích là animator nhận mẫu **sau chuyển động**, không phụ thuộc hai `MonoBehaviour.Update` tình cờ chạy theo thứ tự nào.

Với Rigidbody động, thay nguồn vận tốc và thời điểm lấy mẫu theo thiết kế physics, có thể dùng `Rigidbody.linearVelocity` trong Unity 6 hoặc property tương ứng ở phiên bản cũ. Animator vẫn chỉ nhận **trạng thái kết quả**, không tự dùng Transform để tính vận tốc dựa trên một frame chậm nếu đã có motor đáng tin cậy.

### 8.2. Cách gọi aim và fire

Trong lớp điều phối gameplay:

```csharp
// Khi gameplay xác nhận người chơi bắt đầu hoặc ngừng ngắm:
animationPresenter.SetAiming(true);
animationPresenter.SetAiming(false);

// Khi hệ thống vũ khí đã kiểm tra có đạn, cooldown, state:
animationPresenter.OnFireAccepted();
```

Các dòng là **ví dụ lời gọi**, không phải gọi liên tục tất cả trong cùng một frame. Hệ thống input có thể phát `AimPressed/AimReleased`; gameplay state quyết định có được Aim không. Khi hủy aim, presenter reset `Fire` để tránh trigger chờ không còn hợp lệ; nếu muốn giữ animation đang bắn đến hết clip, cần luật khác thay vì đặt layer weight về 0 ngay.

**Chú ý:** cả `Speed` và `MoveX/MoveY` được cập nhật để hỗ trợ **hai cấu hình Blend Tree thay thế**. Một Animator Controller cụ thể chỉ nên dùng tree tương ứng với gameplay hiện tại; việc cập nhật parameter thừa có chi phí nhỏ nhưng không cần thiết ở sản phẩm đã chốt thiết kế.

## 9. Animation Event và đồng bộ hành động gameplay

Animation Event có thể gọi method trên GameObject nhận animation, ví dụ để phát âm thanh bước chân hoặc bật VFX đúng một điểm trong clip. Tuy nhiên nó có thể đến **muộn** sau khi gameplay chuyển state, nhân vật bị chết hoặc prefab được trả về pool.

Phân loại rõ:

| Tác vụ | Chủ sở hữu nên ưu tiên | Vai trò animation |
| --- | --- | --- |
| Trừ đạn/cooldown | WeaponSystem/gameplay | Hiển thị Fire; có thể phát âm thanh/VFX theo frame. |
| Xác định trúng đạn | Combat/physics/server theo thiết kế | Có thể báo thời điểm muzzle flash hoặc hit window đã được gameplay chấp nhận. |
| Footstep audio | Audio/animation presenter | Animation Event chọn thời điểm chân chạm sàn, kiểm tra grounded. |
| Trạng thái Dead | Health/game state machine | Animator biểu diễn death animation. |
| Tạo VFX tạm | VFX/pool service | Event chỉ yêu cầu effect ở vị trí/socket hợp lệ. |

Nếu gameplay dùng **melee attack hit window** theo animation, event có thể yêu cầu bật collider hitbox trong một khoảng. Nhưng combat system vẫn phải xác nhận actor còn ở attack state, session đúng và một mục tiêu không bị tính nhiều lần ngoài quy tắc.

**Object pooling:** khi nhân vật được tái sử dụng, reset `Aiming`, trigger treo, layer weight, thông số Speed/MoveX/MoveY và event/subscription theo quyền sở hữu. Không coi `Awake` là callback chạy lại mỗi lần spawn. Với event async hoặc animation event từ lượt cũ, kiểm tra session/token hoặc state trước khi tác động gameplay.

## 10. Root Motion, physics và tính nhất quán

**Root Motion** là chuyển động lấy từ animation clip, có thể được Animator áp vào root khi bật `Apply Root Motion` hoặc xử lý thông qua `OnAnimatorMove`. Đây là lựa chọn thiết kế chuyển động, không phải một “tùy chọn cho mượt hơn”.

### 10.1. Hai cách điều khiển, không pha ngầm

| Cách điều khiển | Ai quyết định dịch chuyển? | Hệ quả |
| --- | --- | --- |
| **In-place clips + motor** | CharacterController/Rigidbody motor | Tốc độ, va chạm, sprint do gameplay quyết định; clip có thể bị foot sliding nếu không khớp. |
| **Root Motion chủ động** | Animation delta/OnAnimatorMove phối hợp motor | Bước chân có thể khớp clip hơn, nhưng cần tích hợp va chạm, địa hình, mạng và vị trí đích. |

Bài này chọn **in-place clips + motor**: Animator mô tả pose; motor giữ quyền dịch chuyển. Nếu bật Apply Root Motion trên nhân vật đang được motor dời mỗi frame mà không tích hợp rõ, hai nguồn có thể cộng dồn hoặc xung đột làm nhân vật đi sai tốc độ.

Với attack clip có dịch chuyển mạnh, có thể thiết kế **root motion có điều kiện** trong một gameplay state riêng, nhưng phải tính tương tác với CharacterController/Rigidbody, tránh teleport xuyên tường. Việc chỉ đặt clip có dịch chuyển trong layer thân trên không bảo đảm root delta được xử lý đúng ý định.

### 10.2. Animate Physics và update mode

`Animator.updateMode` có các chế độ cập nhật khác nhau tùy phiên bản Unity; cơ chế cập nhật đồng bộ physics (ví dụ `AnimatePhysics`) dùng khi animation cần gắn với vòng fixed physics theo thiết kế. Không đổi update mode chỉ để tránh cảm giác trễ mà không kiểm tra ai đang điều khiển root và nguồn parameter được cập nhật ở `Update` hay `FixedUpdate`.

Khi camera theo dõi Rigidbody bằng interpolation, nhân vật có thể trông giật nếu Animator và motor không cùng logic thời gian; cần thử trên scene, quan sát pose và position riêng thay vì kết luận ngay “Animator lỗi”.

## 11. Chẩn đoán lỗi và tối ưu

### 11.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `Speed` thay đổi nhưng Idle/Run không blend | Blend Tree chọn sai parameter, ngưỡng/motion chưa gán hoặc state không active. | Xem Animator Parameters, state Locomotion và motion thresholds. |
| Nhân vật đứng yên mà clip vẫn Run | Speed được gửi theo input chứ không theo vận tốc thật, hoặc damping quá dài. | Đọc giá trị parameter trong Play, kiểm tra `controller.velocity`. |
| Chạy chéo nhanh bất thường | Không clamp vector hướng hoặc giá trị param 2D vượt phạm vi. | Clamp move input và kiểm tra local-space conversion. |
| Strafe trái lại dùng clip strafe phải | `MoveX` sai dấu do facing root hoặc rig nhìn ngược. | Debug local velocity, hướng forward/right của actor. |
| Fire trigger được gửi nhưng không thấy bắn | Transition không hợp lệ, layer weight 0, mask sai, clip chưa gán. | Xem state UpperBody và weight trong Play Mode; xác nhận đang aim. |
| Animation Fire phát lặp hoặc bị ngắt | Trigger gửi liên tục, Any State transition tự ngắt, Exit Time/Interruption sai. | Chỉ trigger khi action được chấp nhận, kiểm tra transition settings. |
| Tay bắn đúng nhưng chân đứng yên | Avatar Mask chứa cả chân hoặc UpperBody Override ghi đè nhiều bone. | Chỉnh Avatar Mask và clip reference. |
| Thân trên xoắn/biến dạng khi blend | Clip không cùng rig/avatar hoặc Additive reference pose không phù hợp. | Kiểm tra rig import, mask và chọn Override khi phù hợp. |
| Đi xa hơn motor tính | Animator Root Motion cùng lúc dời root. | Xác định một owner của position; kiểm tra Apply Root Motion/OnAnimatorMove. |
| Nhảy muộn so với gameplay | Has Exit Time cho transition khẩn cấp hoặc source state chưa cho ngắt. | Xem Exit Time, interruption và điều kiện Grounded. |
| Prefab từ pool giữ animation Aim/Fire cũ | Không reset state/layer/parameter khi reuse. | Reset presenter và gameplay state trong vòng đời spawn. |
| Editor mượt nhưng mobile giật | Nhiều Animator/SkinnedMeshRenderer, avatar, layers hoặc clip complexity. | Profile trên player build và tối ưu các nhân vật không cần update liên tục. |

### 11.2. Profiler và số lượng nhân vật

Animation có chi phí **đánh giá pose, skinning, layer blending, transition** và có thể liên quan rendering/GPU. Trên scene có hàng trăm NPC, không nên cứ thêm layer và 2D Blend Tree cho mọi đối tượng nếu gameplay chỉ cần Idle/Walk đơn giản.

Theo dõi trong Unity Profiler (CPU/Timeline, Animation, Rendering, Memory tùy phiên bản) và trên build của thiết bị đích:

- Tổng frame time p50/p95 và spike khi nhiều nhân vật cùng transition Fire/Hit.
- Chi phí Animator evaluation, culling mode và số lượng Animator active.
- Chi phí SkinnedMeshRenderer, bone/mesh complexity, GPU skinning khi phù hợp.
- GC allocation từ script callback, logging và VFX spawn theo animation events.
- Thời gian load asset clip/controller, bộ nhớ và số instance dùng chung.

**Culling Mode** của Animator có thể giảm công việc cho nhân vật ngoài tầm nhìn, nhưng phải kiểm tra tác động lên animation gameplay, event, hitbox và vị trí nếu các hành vi ấy phụ thuộc pose. Không tắt animation ngoài camera nếu enemy vẫn cần cập nhật collider/hit detection theo bone.

Nếu game nhắm 60 FPS, ngân sách toàn frame khoảng **16,67 ms**. Không có con số “Animator tối đa 1 ms” đúng cho mọi thiết bị: cần đo trên Android/PC thực, với số nhân vật/clip/layer đại diện và cả CPU lẫn GPU.

## 12. Bài thực hành tự đánh giá

**Tình huống:** Game hành động Unity 3D có prefab `Player`, tốc độ chạy tối đa `5 unit/s`. Người chơi điều khiển bằng keyboard, gamepad hoặc cần ảo; nhân vật có Idle, Walk, Run, Jump/Fall, AimPose và Fire. Game yêu cầu **vừa chạy vừa ngắm bắn**. Gameplay motor quyết định vị trí, weapon system quyết định khi nào có đạn để bắn; animation chỉ trình bày kết quả.

**Yêu cầu:**

1. Liệt kê parameter cần có, type tương ứng và script nào được phép cập nhật từng parameter.
2. Tạo sơ đồ Blend Tree 1D cho `Speed = 0 / 0,5 / 1`, tính tốc độ thực ứng với `Speed = 0,6` khi maxSpeed = 5 unit/s theo quy ước chuẩn hóa.
3. Giải thích khi nào đổi sang 2D Blend Tree với `MoveX/MoveY`; vì sao phải dùng **local velocity** thay vì world velocity?
4. Thiết kế `UpperBody` layer với Avatar Mask, Override và weight 0→1 khi Aim; mô tả đường transition `AimPose → Fire → AimPose`.
5. Khi người chơi bắn liên tục nhưng weapon chỉ cho một phát mỗi 0,2 giây, trigger `Fire` nên phát theo sự kiện nào? Vì sao không `SetTrigger` trong mọi frame giữ nút?
6. Nêu ít nhất **sáu test** gồm chuyển walk/run, đổi hướng camera, aim khi chạy, spam Fire, jump trên dốc, respawn từ pool và kiểm tra frame time trên Android.

### Gợi ý tự đối chiếu

- `Speed` là Float, `MoveX/MoveY` Float, `Grounded/Aiming` Bool, `Fire` Trigger. Gameplay cung cấp vận tốc/grounded/action accepted; presenter biến thành parameter; Animator không tự quyết ammo/cooldown.
- `Speed = 0,6` tương ứng `0,6 × 5 = 3 unit/s` nếu script chuẩn hóa bằng maxSpeed. Blend Tree 1D thường trộn Walk/Run giữa ngưỡng 0,5 và 1.
- Dùng 2D khi kiểu di chuyển trái/phải/lùi cần clip riêng trong khi nhân vật nhìn một hướng; local velocity phản ánh hướng so với actor, không đổi nghĩa khi camera/world xoay.
- Base Locomotion toàn thân; UpperBody masked cho tay/vai/thân trên, weight 1 khi aim và Fire clip one-shot có transition về AimPose. Không cho mask che chân.
- Trigger khi **weapon system xác nhận phát bắn** theo ammo/cooldown/state, không phải mỗi frame nút còn giữ. Gameplay có thể từ chối lệnh mà không có Fire animation.
- Test Speed 0/0,5/1, diagonal, đổi camera, aim-fire khi chạy, trigger/cooldown, jump/fall, ragdoll/death nếu có, respawn/reset, asset/prefab multiple instances, p95 frame time với nhiều NPC trên Android.

## 13. Checklist trước khi đưa Animator Controller vào dự án

- [ ] Gameplay và animation có ranh giới rõ; Animator nhận trạng thái/sự kiện hợp lệ, không sở hữu luật sát thương hay ammo.
- [ ] Animator Controller, Avatar, rig và các clip thuộc cùng cấu trúc tương thích; clip loop/one-shot đúng ý định.
- [ ] Parameter Float/Bool/Int/Trigger có tên, type, đơn vị và phạm vi thống nhất với code.
- [ ] Blend Tree 1D có clip và threshold đúng; Speed chuẩn hóa từ dữ liệu thực, không chỉ từ nút input.
- [ ] Nếu dùng Blend Tree 2D, chọn mode phù hợp; MoveX/MoveY được tính trong local space đúng facing root.
- [ ] Damping không tạo độ trễ cảm giác quá lớn; foot sliding được kiểm tra khi thay tốc độ.
- [ ] Transition khẩn cấp không bị Has Exit Time chặn; Fire one-shot có đường trở lại và interruption hợp lý.
- [ ] UpperBody layer có mask và weight đúng; Override/Additive được chọn theo loại clip.
- [ ] Không đồng thời để motor và root motion điều khiển cùng chuyển động nếu chưa có tích hợp rõ.
- [ ] Animation event không tạo damage/VFX từ session cũ; object pool reset parameter/layer/trigger.
- [ ] Đã kiểm tra nhiều prefab instance, thay scene và input keyboard/gamepad/touch.
- [ ] Đã đo Animator/Rendering/GC và frame time trên player build của nền tảng phát hành.

**Ghi nhớ:** `Float` parameter điều khiển mức blend; `Bool` diễn tả chế độ kéo dài; `Trigger` gửi yêu cầu animation một lần. **Blend Tree** trộn pose theo tốc độ hoặc hướng, còn **Animation Layer + Avatar Mask** quyết định bộ phận cơ thể nào chịu ảnh hưởng. Một hệ thống Animator dễ bảo trì bắt đầu từ dữ liệu gameplay rõ ràng, chuyển trạng thái có điều kiện và chỉ một cơ chế sở hữu chuyển động root.

## Tài liệu tham khảo chính thức

- [Unity Manual — Animation Parameters](https://docs.unity3d.com/Manual/AnimationParameters.html): các kiểu Float/Int/Bool/Trigger.
- [Unity Manual — Blend Trees](https://docs.unity3d.com/Manual/class-BlendTree.html): tạo và tinh chỉnh 1D/2D Blend Tree.
- [Unity Manual — Animation Layers](https://docs.unity3d.com/Manual/AnimationLayers.html): Override/Additive, layer weight và Avatar Mask.
- [Unity Manual — Avatar Mask](https://docs.unity3d.com/Manual/class-AvatarMask.html): phân vùng cơ thể/Transform.
- [Unity Manual — Animation Transitions](https://docs.unity3d.com/Manual/class-Transition.html): Exit Time, duration và interruption.
- [Unity Scripting API — Animator.SetFloat](https://docs.unity3d.com/ScriptReference/Animator.SetFloat.html): cập nhật Float parameter có damping.
- [Unity Scripting API — Animator.SetTrigger](https://docs.unity3d.com/ScriptReference/Animator.SetTrigger.html): gửi trigger chuyển state.
- [Unity Scripting API — Animator.SetLayerWeight](https://docs.unity3d.com/ScriptReference/Animator.SetLayerWeight.html): điều khiển ảnh hưởng của layer.
- [Unity Manual — Root Motion](https://docs.unity3d.com/Manual/ScriptingRootMotion.html): quan hệ giữa animation delta và di chuyển root.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo chi phí animation, CPU/GPU và frame time.

> Tên menu, cách xử lý Blend Tree, update mode và khả năng trộn layer có thể thay đổi theo phiên bản Unity, rig và gói animation đang dùng. Khi áp dụng vào sản phẩm, đối chiếu tài liệu đúng Editor/package, kiểm tra kết quả với prefab thật và đo trên player build của nền tảng đích.
