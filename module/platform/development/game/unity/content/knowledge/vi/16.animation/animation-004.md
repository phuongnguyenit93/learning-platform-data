# Quản lý avatar mask và pha trộn chuyển động theo phần cơ thể trong Unity

Trong game hành động góc nhìn thứ ba, một nhân vật có thể **vừa chạy vừa ngắm bắn**. Chân và hông tiếp tục theo animation chạy; tay, vai và một phần thân trên lại chuyển sang tư thế cầm vũ khí. Nếu chuyển toàn bộ Animator từ trạng thái Run sang Aim, chân có thể đứng lại hoặc trượt trên mặt đất. Giải pháp thường dùng là **Animator Layers kết hợp Avatar Mask**: lớp nền điều khiển chuyển động toàn thân, lớp trên chỉ tác động vào một vùng xương đã chọn.

Bài thuộc chương **Animation** của module **GAME_UNITY**. Kiến thức liên hệ trực tiếp với prefab nhân vật, hierarchy xương, C# và `MonoBehaviour`, điều khiển bằng Input System, chuyển động/physics, camera và đo hiệu năng trên thiết bị đích. Nội dung trình bày cách thiết lập trong Editor, khi nào dùng **Override/Additive**, cách thay đổi **layer weight** tại runtime và một quy trình kiểm thử thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Avatar Mask` lọc **phần cơ thể/Transform nào được một lớp animation tác động**, khác với việc bật/tắt toàn bộ animation clip.
2. Chọn mask **Humanoid** hoặc **Transform** tùy loại rig, giữ đúng vai, cánh tay, chân và root.
3. Tổ chức `Animator Controller` thành **Base Layer** và lớp **UpperBody** với chế độ `Override` hoặc `Additive`.
4. Phân biệt **layer weight**, **transition giữa các state**, **blend tree** và các curve animation riêng lẻ.
5. Điều chỉnh trọng số lớp bằng `Animator.SetLayerWeight` từ C# mà không giật tư thế.
6. Xử lý các trường hợp dễ sai: **root motion, IK, avatar/rig không khớp, vai không nối mượt, state/transition sai**.
7. Thực hành một nhân vật chạy, ngắm và nhận phản lực nhẹ ở thân trên; kiểm tra hành vi với weight 0, 0,5 và 1.

## 2. Avatar Mask là gì và không phải là gì?

**Avatar Mask** là asset xác định **những vùng cơ thể hoặc Transform được phép đóng góp chuyển động** khi sử dụng trong các hệ animation hỗ trợ mask. Trong một **Animator Controller Layer**, mask làm cho animation ở layer đó chỉ tác động lên vùng được chọn.

~~~text
Animator Controller
│
├── Base Layer (toàn thân, weight nền)
│   └── Idle <-> Walk <-> Run
│
└── UpperBodyAim (Override, weight thay đổi)
    ├── Avatar Mask: thân trên + hai tay; bỏ chân/root
    └── UpperIdle <-> AimPose

Kết quả: chân lấy từ Base Layer
         tay/vai lấy từ UpperBodyAim theo trọng số
~~~

| Cơ chế | Giải quyết việc gì? | Ví dụ |
| --- | --- | --- |
| **Animation Clip** | Những keyframe/curve làm xương, vật thể hoặc property thay đổi theo thời gian. | Run, AimPose, Recoil |
| **Animator State** | Trạng thái phát motion trong state machine. | Locomotion, Aim, Reload |
| **Transition** | Pha chuyển từ state A sang B **bên trong một layer**. | UpperIdle → AimPose trong 0,12 giây |
| **Animator Layer** | Trộn nhiều nguồn pose/animation vào cùng Animator. | Base locomotion + UpperBodyAim |
| **Avatar Mask** | Giới hạn layer tác động vào **những xương/Transform nào**. | Chỉ vai, tay và phần thân trên |
| **Layer Weight** | Mức đóng góp **của toàn layer**, thường từ 0 đến 1. | 0 = không áp; 1 = áp đầy đủ |
| **Avatar** | Ánh xạ rig/khung xương, đặc biệt trong Humanoid retargeting. | Humanoid avatar hợp lệ cho nhân vật |

Avatar Mask **không** tự tạo clip Aim, không tự gắn vũ khí vào tay và không thay thế animation retargeting. Nó cũng không bảo đảm hai animation tương thích về vị trí vai/hông; sự hòa trộn tốt vẫn cần clip và rig phù hợp.

## 3. Hai kiểu mask: Humanoid và Transform

### 3.1. Humanoid mask

Với model có `Rig > Animation Type = Humanoid` và Avatar hợp lệ, Avatar Mask thường có nhóm **Humanoid** để bật/tắt những vùng như thân, đầu, tay, chân và các phần điều khiển liên quan. Chọn vùng **Body/Arms** cho aiming, tùy nhu cầu có thể thêm Head để nhân vật nhìn theo mục tiêu; loại các vùng **Legs** để động tác chạy không bị animation ngắm ghi đè.

Trong ví dụ chạy + ngắm:

| Vùng | UpperBodyAim | Lý do |
| --- | --- | --- |
| Hai cánh tay | Bật | Giữ tay trên vũ khí |
| Phần thân trên/vai | Bật theo nhu cầu | Giảm cảm giác vai bị tách khỏi tay |
| Đầu/cổ | Tùy chọn | Có thể xoay nhìn cùng hướng ngắm |
| Hai chân | Tắt | Giữ bước chân từ Base Layer |
| Root/root motion | Không cho lớp upper điều khiển nếu không có chủ đích | Tránh làm ảnh hưởng chuyển động gốc nhân vật |
| IK handles/IK curves | Chỉ bật khi thực sự dùng | Tránh IK không mong muốn từ clip/layer |

**Không chỉ bật tay rồi bỏ qua vai một cách máy móc.** Với clip Aim nâng súng cao, chuyển động vai/chest thường liên quan tới cánh tay; mask quá hẹp có thể khiến tay xuyên ngực hoặc pose gãy ở khớp vai. Ngược lại, cho toàn bộ body/hông vào mask có thể khiến phần thân dưới bị ảnh hưởng; cần thử và tinh chỉnh.

### 3.2. Transform mask

Với `Generic` rig hoặc hierarchy cần kiểm soát theo **tên/đường dẫn Transform**, sử dụng phần **Transforms** của Avatar Mask. Tùy phiên bản Unity/Inspector có thể dùng chức năng nhập hierarchy từ model và chọn từng nhánh xương.

Ví dụ một skeleton:

~~~text
CharacterRoot
└── Skeleton
    └── Hips
        ├── LeftLeg
        ├── RightLeg
        └── Spine
            └── Chest
                ├── LeftShoulder -> LeftArm -> LeftHand
                ├── RightShoulder -> RightArm -> RightHand
                └── Neck -> Head
~~~

Mask tay/chest theo Transform cần khớp **hierarchy thực tế** của rig và chọn đủ các xương trung gian cần được đánh giá. Nếu prefab đổi skeleton, tên bone thay đổi hoặc hai nhân vật có path xương khác nhau, mask dựa trên Transform có thể không còn cho kết quả mong đợi. Đối với asset Humanoid retargeting hợp lệ, mask theo nhóm cơ thể thường dễ tái sử dụng hơn.

### 3.3. Tạo Avatar Mask trong Editor

1. Trong Project, tạo asset **Avatar Mask** bằng menu **Assets > Create > Avatar Mask** (vị trí menu có thể thay đổi theo phiên bản).
2. Đặt tên mô tả mục đích, ví dụ `AM_UpperBody_Aim`.
3. Mở Inspector; nếu dùng Humanoid, cấu hình các vùng cơ thể ở phần **Humanoid**. Nếu Generic, cấu hình đường dẫn xương ở phần **Transforms**.
4. Lưu asset và kéo nó vào trường **Mask** của Animator Layer `UpperBodyAim`.
5. Mở prefab nhân vật, chạy clip Run + Aim và kiểm tra tay/vai/chân trực tiếp trong Play Mode.

Asset Avatar Mask là **cấu hình dùng chung**; nhiều nhân vật có thể tham chiếu cùng mask nếu rig và mục đích thực sự tương thích. Đừng nhân bản mask chỉ để thay layer weight — weight là trạng thái của **Animator instance** tại runtime.

## 4. Thiết kế Animator Layers: Override và Additive

Chọn nhân vật có `Animator`, mở **Window > Animation > Animator** và xem tab **Layers**. Base Layer thường là layer đầu tiên, cung cấp pose nền. Thêm lớp mới mang tên `UpperBodyAim` và chọn chế độ trộn.

| Layer | Blending | Mask | Weight | Motion |
| --- | --- | --- | --- | --- |
| `Base Layer` | Pose nền | Không giới hạn toàn thân | 1 (theo vai trò layer nền) | Idle/Walk/Run Blend Tree |
| `UpperBodyAim` | **Override** | `AM_UpperBody_Aim` | 0 → 1 | UpperIdle/AimPose |
| `UpperBodyRecoil` *(tùy chọn)* | **Additive** | `AM_UpperBody_Aim` hoặc mask hẹp hơn | 0 → nhỏ | Recoil additive |

### 4.1. Override: lấy tư thế từ lớp trên

Trong chế độ **Override**, layer trên pha pose của vùng được mask với pose đang có từ layer bên dưới. Với weight:

- **0:** lớp upper không đóng góp; cánh tay giữ chuyển động từ Base Layer.
- **0,5:** lớp upper đóng góp một phần, arms/chest chuyển dần về tư thế của layer upper.
- **1:** vùng được mask dùng đầy đủ kết quả của lớp upper (còn những vùng không mask vẫn thuộc các lớp dưới).

Đây là mô tả trực quan, **không phải** phép trộn tọa độ cuối cùng đúng tuyệt đối cho mọi xương khi có retargeting, IK, clip transition hay ràng buộc bổ sung. Ở cùng weight 1, nếu clip UpperBody có dữ liệu cho chân mà mask đã tắt chân thì chân vẫn không bị layer đó ghi đè.

### 4.2. Additive: cộng biến đổi tương đối

**Additive** thích hợp cho chuyển động **bổ sung nhỏ** như nghiêng vai khi ngắm, phản lực bắn hoặc nhịp thở. Animation additive được diễn giải tương đối với một **reference pose** phù hợp; nếu clip chưa được chuẩn bị với pose tham chiếu đúng, kết quả có thể bị méo hoặc lệch đáng kể.

Ví dụ:

~~~text
Base Run         → chân chạy, tay đánh theo bước
UpperBody Aim    → tay cầm súng, thân trên hướng ngắm (Override)
Recoil           → vai/đầu súng giật nhẹ rồi trở về (Additive)
~~~

Trước khi thêm layer Additive, xác minh clip và import settings có phù hợp với kiểu additive đang dùng; animation không mặc nhiên trở thành recoil chuẩn chỉ bằng việc đổi dropdown thành `Additive`. Trong các dự án lớn, có thể ưu tiên clip recoil thiết kế riêng hoặc hệ animation rigging để điều chỉnh tay/cầm súng chính xác.

### 4.3. Thứ tự layer và mask ảnh hưởng kết quả

Unity đánh giá các lớp theo trình tự trong Animator Controller; lớp phía trên có thể ghi đè hoặc cộng vào pose do các lớp trước tạo ra. **Thứ tự**, **mask**, **blending mode**, **weight** và **state hiện tại** đều ảnh hưởng kết quả.

Vì vậy, nếu lớp UpperBodyRecoil được tính trước một Override layer cùng vùng xương ở weight 1, hiệu ứng recoil có thể bị lớp sau che mất. Với ví dụ này, hãy đặt Recoil **sau** UpperBodyAim và chỉ cho các xương thật sự cần rung tham gia.

**Synced Layer** có thể tái sử dụng state machine của layer khác trong một số thiết kế phức tạp, nhưng không bắt buộc cho bài chạy + ngắm. Khi bắt đầu, hai layer độc lập với state machine nhỏ, tên rõ ràng thường dễ debug hơn.

## 5. Thiết lập mẫu: chạy bằng chân, ngắm bằng thân trên

### 5.1. Cấu trúc prefab

~~~text
PlayerRoot (GameObject)
├── PlayerInput
├── CharacterController hoặc Rigidbody theo motor được chọn
├── Animator
├── UpperBodyAimLayerDriver
└── Visual/Skeleton
    ├── Body mesh + bones
    └── WeaponSocket
        └── Gun visual
~~~

Thiết kế chính xác của hierarchy phụ thuộc model. `WeaponSocket` là bone/Transform gắn vũ khí; Avatar Mask chỉ thay đổi animation của xương, không tự giữ Transform vũ khí khớp với tay khi đổi clip. Nếu vũ khí do tay phải giữ, cần cấu hình socket theo skeleton và cân nhắc IK cho tay trái khi cầm súng hai tay.

### 5.2. Tạo hai Animator layer

**Base Layer**

1. Tạo trạng thái Locomotion (có thể dùng Blend Tree) từ các clip Idle/Walk/Run có cùng rig.
2. Dùng parameter `Speed` kiểu float để chọn bước đi/chạy theo độ lớn vận tốc gameplay.
3. Đảm bảo locomotion clip không tạo dịch chuyển root ngoài ý muốn nếu motor đã điều khiển vị trí Player bằng script.

**UpperBodyAim — Override + Mask**

1. Tạo layer mới, đặt **Blending = Override** và gán `AM_UpperBody_Aim`.
2. Tạo state mặc định `UpperIdle` với pose thân trên trung tính phù hợp, cùng state `AimPose` phát clip ngắm.
3. Tạo parameter `IsAiming` kiểu bool. Transition `UpperIdle → AimPose` khi true, `AimPose → UpperIdle` khi false.
4. Nếu muốn phản hồi tức thời, xem xét bỏ **Has Exit Time** ở các transition điều khiển bởi bool và chỉnh **Transition Duration** khoảng 0,1–0,2 giây làm điểm bắt đầu thử nghiệm.
5. Khởi tạo **layer weight = 0** cho tới khi người chơi bắt đầu ngắm; tăng weight theo thời gian, rồi giảm khi ngừng ngắm.

Trong ví dụ này có **hai phép pha đồng thời**: Animator chuyển state từ UpperIdle sang AimPose theo transition, còn layer weight chuyển từ 0 sang 1. Nếu cả hai quá dài, tư thế ngắm phản hồi chậm; nếu cả hai tức thời, tay có thể bật giật. Hãy thử cảm giác thực tế thay vì mặc định tăng cả hai thời gian lớn.

## 6. Điều khiển layer weight bằng MonoBehaviour

Ví dụ sử dụng **Unity Input System** với Action Map `Gameplay` và Action `Aim` kiểu Button (chuột phải hoặc left trigger trên gamepad tùy thiết kế). `PlayerInput` và `Animator` được gắn trên cùng PlayerRoot.

Tạo file **`UpperBodyAimLayerDriver.cs`**:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Animator))]
[RequireComponent(typeof(PlayerInput))]
public sealed class UpperBodyAimLayerDriver : MonoBehaviour
{
    private static readonly int IsAimingId =
        Animator.StringToHash("IsAiming");

    [SerializeField] private string layerName = "UpperBodyAim";
    [SerializeField] private string aimActionPath = "Gameplay/Aim";
    [SerializeField, Min(0.01f)]
    private float fadeDurationSeconds = 0.2f;

    private Animator animator;
    private InputAction aimAction;
    private int upperLayerIndex = -1;
    private bool ready;

    private void Start()
    {
        animator = GetComponent<Animator>();
        PlayerInput input = GetComponent<PlayerInput>();

        upperLayerIndex = animator.GetLayerIndex(layerName);
        aimAction = input.actions.FindAction(
            aimActionPath, throwIfNotFound: false);

        if (upperLayerIndex <= 0 || aimAction == null)
        {
            Debug.LogError(
                "Thiếu layer UpperBodyAim hoặc Gameplay/Aim.",
                this);
            enabled = false;
            return;
        }

        animator.SetLayerWeight(upperLayerIndex, 0f);
        animator.SetBool(IsAimingId, false);
        ready = true;
    }

    private void Update()
    {
        if (!ready)
        {
            return;
        }

        bool aiming = aimAction.IsPressed();
        float desiredWeight = aiming ? 1f : 0f;

        animator.SetBool(IsAimingId, aiming);

        float currentWeight =
            animator.GetLayerWeight(upperLayerIndex);

        float nextWeight = LayerWeightMath.Approach(
            currentWeight,
            desiredWeight,
            fadeDurationSeconds,
            Time.deltaTime);

        animator.SetLayerWeight(upperLayerIndex, nextWeight);
    }

    private void OnDisable()
    {
        if (!ready)
        {
            return;
        }

        animator.SetBool(IsAimingId, false);
        animator.SetLayerWeight(upperLayerIndex, 0f);
    }
}
~~~

Script tìm index bằng tên `UpperBodyAim` thay vì hardcode `1` để tránh sai khi đội ngũ chỉnh thứ tự layer. Nó kiểm tra layer tồn tại và **không cho phép điều khiển Base Layer** với tên layer lỗi. `GetLayerIndex` trả index không hợp lệ khi không tìm thấy.

`IsPressed()` kiểm tra mức giữ của Action Aim; để hoạt động, `PlayerInput` phải có `Gameplay` là Action Map đang được kích hoạt. Nếu gameplay chuyển sang UI map và action bị disable, cần chính sách đóng aim/giảm weight khi đóng màn hình, tránh giữ animation ngắm từ trạng thái trước.

### 6.1. Tách quy tắc thay đổi weight để kiểm thử

Tạo file **`LayerWeightMath.cs`**:

~~~csharp
using System;
using UnityEngine;

public static class LayerWeightMath
{
    public static float Approach(
        float current,
        float target,
        float fadeSeconds,
        float deltaSeconds)
    {
        if (float.IsNaN(current) || float.IsInfinity(current) ||
            float.IsNaN(target) || float.IsInfinity(target) ||
            float.IsNaN(fadeSeconds) ||
            float.IsInfinity(fadeSeconds) ||
            fadeSeconds <= 0f ||
            float.IsNaN(deltaSeconds) ||
            float.IsInfinity(deltaSeconds) ||
            deltaSeconds < 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(deltaSeconds),
                "Weight/thời gian phải hữu hạn và hợp lệ.");
        }

        float step = deltaSeconds / fadeSeconds;
        return Mathf.MoveTowards(
            Mathf.Clamp01(current),
            Mathf.Clamp01(target),
            step);
    }
}
~~~

Khi tăng weight từ 0 đến 1 với `fadeSeconds = 0,2`, sau mỗi bước `deltaSeconds = 0,05`, weight lý tưởng là **0,25; 0,5; 0,75; 1**. Nếu đảo hướng ngắm khi mới đạt 0,5, hàm sẽ giảm dần từ **giá trị hiện tại**, không nhảy ngay về 0. Khoảng thời gian để đi từ 0 đến 1 xấp xỉ `fadeSeconds` trong điều kiện input ổn định, nhưng đi từ 0,5 về 0 sẽ nhanh hơn vì quãng weight ngắn hơn.

**Phân biệt fade layer và speed animation:** `SetLayerWeight` chỉ điều chỉnh đóng góp pose của layer; nó **không tự đổi tốc độ playback** của clip. Muốn chỉnh tốc độ animation, xem state speed/`Animator.speed` theo đúng phạm vi, tránh dùng layer weight như biến tốc độ.

## 7. Root motion, IK và animation của các xương giáp ranh

### 7.1. Ai điều khiển vị trí Player?

Trong game dùng motor C# với `CharacterController.Move` hoặc Rigidbody, root Transform của Player thường phải do **motor/physics** sở hữu. Một clip upper-body mang chuyển động root không mong muốn có thể khiến vị trí hoặc hướng nhân vật thay đổi bất ngờ nếu root motion cũng được áp dụng.

Hãy xác định một trong hai hướng:

- **In-place locomotion:** clip Run chỉ diễn hoạt chân/thân; motor điều khiển dịch chuyển world. Kiểm tra `Animator.applyRootMotion` và dữ liệu root của clip để tránh hai hệ cùng di chuyển.
- **Root-motion locomotion:** Animator tạo chuyển động root và một bộ điều phối rõ ràng dùng `OnAnimatorMove`/mô hình chuyển động tương ứng để đồng bộ va chạm và vị trí.

Với `UpperBodyAim`, mặc định nên **không cho layer upper gây dịch chuyển root**, trừ khi thiết kế một động tác đặc biệt có chủ đích. Đừng cho rằng chỉ cần mask chân thì root motion không thể ảnh hưởng; hãy kiểm tra root/hông, import settings của clip, Animator và chủ sở hữu Transform.

### 7.2. IK giúp tay bám đúng vị trí

Mask và pose có thể làm tay phải cầm súng tương đối hợp lý, nhưng khi model/vũ khí thay đổi kích thước, **tay trái** có thể xuyên qua thân súng. Các giải pháp:

1. Thiết kế animation riêng với tay khớp vũ khí.
2. Dùng **IK** ở bước phù hợp để đặt tay vào Transform mục tiêu trên súng.
3. Sử dụng hệ rigging/constraint phù hợp với phiên bản Unity và rig của dự án.

Với Animator Humanoid, các phương thức như `OnAnimatorIK(int layerIndex)` và `Animator.SetIKPositionWeight` liên quan đến IK Pass và cấu hình layer; chúng **không tự chạy như mong đợi** nếu Animator/Avatar hoặc layer IK Pass không được cấu hình phù hợp. Nếu dùng package Animation Rigging, thứ tự đánh giá constraints và weight rig lại là phần của một pipeline riêng, cần thử với layer mask thực tế.

### 7.3. Tranh chấp xương giáp ranh

Vùng **Spine/Chest/Shoulder** nối lower và upper body. Khi Base Run nghiêng thân mạnh nhưng AimPose dựng thẳng, layer weight 1 có thể tạo cảm giác chân chạy dưới một thân trên “đóng băng”. Cách khắc phục thường là:

- Dùng aim clips được diễn hoạt phù hợp với locomotion, hoặc aim offset theo hướng nhìn.
- Chọn mask vùng vai/ngực đủ rộng để không gãy khớp nhưng không phá bước chân.
- Làm mượt layer weight và transition, thử cả lúc chạy, đổi hướng nhanh và quay camera.
- Nếu đang dùng Additive, bảo đảm pose tham chiếu chuẩn và không cộng quá mạnh biến dạng xương.

Không thể giải quyết mọi trường hợp bằng một mask duy nhất; game có thể cần biến thể cho reload, melee, crouch hoặc vũ khí hai tay.

## 8. Kiểm thử và quan sát kết quả

### 8.1. EditMode test cho thay đổi weight

Đặt file **`LayerWeightMathTests.cs`** trong test assembly EditMode dùng NUnit:

~~~csharp
using System;
using NUnit.Framework;

public sealed class LayerWeightMathTests
{
    [Test]
    public void FadeFromZeroToOne_UsesElapsedSeconds()
    {
        float weight = 0f;
        for (int i = 0; i < 4; i++)
        {
            weight = LayerWeightMath.Approach(
                weight, 1f, 0.2f, 0.05f);
        }

        Assert.That(weight, Is.EqualTo(1f).Within(0.0001f));
    }

    [Test]
    public void ReleasingAim_FadesFromCurrentWeight()
    {
        float next = LayerWeightMath.Approach(
            0.5f, 0f, 0.2f, 0.05f);

        Assert.That(next, Is.EqualTo(0.25f).Within(0.0001f));
    }

    [Test]
    public void InvalidDelta_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => LayerWeightMath.Approach(
                0f, 1f, 0.2f, -0.01f));
    }
}
~~~

Test này kiểm tra **phép chuyển weight**, không kiểm tra được asset mask, clip, Avatar hoặc trạng thái Animator thật. Để kiểm tra tích hợp cần **PlayMode** với prefab/model thực và quan sát pose/sự kiện chuyển state.

### 8.2. Checklist tích hợp trong Editor

| Quan sát | Kết quả mong đợi |
| --- | --- |
| Chỉ Base Layer, weight upper = 0 | Run vẫn đánh tay/chân theo clip nền. |
| UpperBodyAim weight = 1 khi Aim | Tay/vai vào tư thế ngắm; **chân vẫn chạy**. |
| UpperBodyAim weight = 0,5 | Vai/tay chuyển tiếp giữa pose của các layer, không bật ngay. |
| Camera quay khi giữ Aim | Nhân vật xử lý hướng ngắm theo logic riêng, pose tay không biến dạng đột ngột. |
| Bỏ Aim giữa chuyển trạng thái | Weight giảm từ mức hiện tại, không jump trực tiếp 1 → 0. |
| Bật Recoil additive | Phản lực nhỏ chỉ ảnh hưởng vùng đã mask, không phá bước chân. |
| Thay rig/prefab nhân vật | Mask còn khớp xương/Avatar, không làm mất một tay hoặc vặn vai. |
| Dừng và phát lại prefab từ pool | Animator state và layer weights được reset theo chính sách spawn. |

Khi debug, mở **Animator window** trong Play Mode, chọn đúng Player instance, kiểm tra tab Layers, state đang active và giá trị parameters `IsAiming`/`Speed`. Khi có nhiều player, đừng chỉnh Animator asset hoặc quan sát sai instance rồi kết luận layer không hoạt động.

## 9. Bài thực hành: chạy, ngắm và giật vai

### Chuẩn bị

1. Dùng một model nhân vật **Humanoid** có Avatar hợp lệ và ba clip `Idle`, `Run`, `AimPose` cùng rig hoặc được retarget đúng.
2. Tạo Controller `PlayerAnimator`. Base Layer dùng Idle/Run hoặc Blend Tree theo parameter `Speed`.
3. Tạo mask `AM_UpperBody_Aim`: bật hai tay và vùng vai/thân trên cần thiết; bỏ chân và root không mong muốn.
4. Tạo layer `UpperBodyAim` ở chế độ **Override**, gán mask. Thêm `UpperIdle` và `AimPose`, transition theo bool `IsAiming`.
5. Trên Player prefab, gắn `Animator` với Controller, `PlayerInput` với `Gameplay/Aim` kiểu Button, `UpperBodyAimLayerDriver` với `fadeDurationSeconds = 0,2`.
6. Điều khiển chạy bằng motor hiện có và đặt `Speed` theo vận tốc nhân vật; bảo đảm motor và Animator không tranh chấp root motion.

### Thí nghiệm

| Lượt | Hành động | Cần quan sát |
| --- | --- | --- |
| A | Chạy, không giữ Aim | Chân và tay theo Base Run. |
| B | Giữ Aim lúc đứng yên | Tay chuyển dần sang AimPose, chân giữ idle. |
| C | Giữ Aim khi đang chạy | Chân tiếp tục bước chạy trong khi tay/ngực ngắm. |
| D | Thay layer weight thủ công 0 → 0,5 → 1 | Ảnh hưởng của vùng upper tăng dần, lower vẫn theo Base. |
| E | Thả Aim giữa lúc weight mới đạt khoảng 0,5 | Weight trở về 0 mượt, không nhảy pose. |
| F | Thử mask chỉ tay, rồi thêm vùng chest/vai | Quan sát vùng nào gây gãy khớp hoặc xoay người quá nhiều. |
| G | Thử vô tình bật chân/root trên mask upper | Ghi lại thay đổi ngoài ý muốn; sau đó khôi phục mask đúng. |
| H | Tạo layer Additive Recoil với clip được chuẩn bị đúng | Kiểm tra recoil nhỏ chỉ ở phần trên và không phá di chuyển. |

### Tự đối chiếu

- **A:** weight upper = 0 nên pose được quyết định bởi Base Layer.
- **B/C:** weight upper tăng trong khoảng 0,2 giây nếu giữ Aim và component vẫn cập nhật đều; phần chân không được mask tiếp tục lấy dữ liệu từ Base.
- **D:** weight 0,5 có nghĩa layer upper đóng góp một phần vào pose vùng mask, không phải “phát clip ở nửa tốc độ”.
- **E:** với `fadeDurationSeconds = 0,2` và mỗi bước `deltaSeconds = 0,05`, weight từ 0,5 về 0 lần lượt 0,25 rồi 0.
- **F:** tay chỉ ổn khi shoulder/chest có sự phối hợp hợp lý; không có lựa chọn mask mặc định phù hợp mọi rig.
- **G:** vùng mask quá rộng có thể khiến animation ngắm ghi đè chân/hông/root; phải kiểm tra thật trên prefab.
- **H:** Additive phù hợp chuyển động nhỏ có reference pose; không thay thế Override khi muốn thay hẳn tư thế cầm súng.

**Bài toán ngắn:** nếu người chơi bắt đầu giữ Aim ở thời điểm t = 0, fade 0,2 giây và giả sử Update nhận các bước 0,05 giây liên tục, weight lần lượt là bao nhiêu sau mỗi bước? **Đáp án:** 0,25; 0,5; 0,75; 1. Nếu thả Aim sau bước thứ hai, từ 0,5 sẽ giảm về 0,25 rồi 0 (không còn tăng lên 0,75).

## 10. Lỗi thường gặp

| Hiện tượng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Bật Aim khiến chân đứng lại | Không có mask, hoặc mask vẫn cho phép xương chân. | Giới hạn UpperBodyAim vào vai/tay/chest cần thiết. |
| Không thấy animation ngắm dù parameter đổi | Layer weight = 0, sai tên layer, state/transition không chạy. | Kiểm tra `GetLayerIndex`, weight và Animator graph. |
| Tay bật đột ngột khi nhấn Aim | Layer weight hoặc transition quá gắt. | Fade weight và kiểm tra transition duration. |
| Tay vặn hoặc vai gãy | Mask quá hẹp/rộng; clip không tương thích rig. | Tinh chỉnh vùng shoulder/chest, kiểm tra retargeting. |
| Nhân vật di chuyển hai lần hoặc trượt chân | Animator root motion và motor cùng điều khiển root. | Xác định một nơi sở hữu chuyển động, kiểm tra `applyRootMotion`. |
| Additive làm thân biến dạng mạnh | Clip/reference pose additive không hợp lệ, weight quá cao. | Chuẩn bị reference pose đúng, thử weight thấp. |
| IK làm tay giật sau khi pha layer | IK Pass/constraint order hoặc mục tiêu IK chưa nhất quán. | Kiểm tra pipeline IK, mask và trọng số từng hệ. |
| Thay model khác làm mask mất hiệu lực | Rig/Humanoid Avatar không hợp lệ hoặc bone paths Generic khác. | Kiểm tra import Rig và danh sách Transform trong mask. |
| Chạy lại pooled prefab vẫn giữ Aim | State/parameter/weight chưa reset khi tái sử dụng. | Reset controller state/parameter/weight theo chính sách pool. |
| Recoil chỉ hoạt động ở một player | Script lấy Animator/PlayerInput của object khác. | Dùng component đúng prefab instance, không phụ thuộc một singleton sai phạm vi. |
| Animation giật trên thiết bị yếu | Quá nhiều Animator/IK constraints/layer hoặc clip nặng. | Kiểm tra Unity Profiler, số bone, culling và LOD theo thiết bị đích. |

## 11. Nguyên tắc thiết kế đưa vào sản phẩm

- Dùng **Base Layer** làm nguồn locomotion đáng tin cậy; thêm layer mask cho những hành vi thật sự cần trộn theo vùng cơ thể.
- Ưu tiên **Override** cho pose tư thế khác hẳn (Aim/Reload), **Additive** cho độ lệch nhỏ (Recoil/Breathing) khi clip có reference pose đúng.
- Cấu hình **Avatar Mask theo rig thật**; Humanoid và Generic có cách tái sử dụng khác nhau.
- Tách **parameter/state transition** khỏi **layer weight**: đây là hai cơ chế khác nhau, cần phối hợp và kiểm thử.
- Giữ quyền sở hữu **root motion, motor, IK và vũ khí** rõ ràng; không để nhiều hệ ghi xương/Transform một cách khó kiểm soát.
- Khi đổi Scene, thay prefab hoặc đưa nhân vật về pool, thiết lập lại parameter/layer weight và event subscriptions nếu cần.
- Đo CPU/Animation/IK, bộ nhớ animation clips và frame time trên thiết bị phát hành bằng **Unity Profiler**; không thêm layer/constraint chỉ để xử lý một biến thể quá nhỏ nếu một clip hoặc Blend Tree đã đủ.

## Ghi nhớ

**Avatar Mask quyết định vùng cơ thể mà một Animator Layer được phép tác động; layer weight quyết định mức tác động; state transition quyết định clip/pose đang được pha bên trong layer.** Để nhân vật **vừa chạy vừa ngắm**, giữ Base Layer cho chân/locomotion, đặt UpperBodyAim **Override + mask thân trên** và tăng weight từ 0 lên 1 qua thời gian. Dùng Additive cho phản lực nhẹ khi clip có reference pose thích hợp. Luôn kiểm tra mask theo rig, root motion, IK, trạng thái pooled prefab và hiệu năng trên thiết bị đích.
