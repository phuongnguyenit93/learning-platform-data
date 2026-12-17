# Thiết kế inverse kinematics và constraint khi công cụ phù hợp trong Unity

Một nhân vật có animation giơ tay cầm vũ khí nhưng bàn tay chưa chạm đúng tay nắm; bước chân đẹp trên nền phẳng nhưng xuyên vào bậc thang; hoặc đầu nhân vật cần nhìn về NPC đang nói chuyện. Không nên giải quyết mọi trường hợp bằng cách tạo thêm hàng chục animation clip cho từng vị trí đích. **Inverse kinematics (IK)** và **animation constraints** giúp điều chỉnh tư thế từ mục tiêu và ràng buộc, trong khi vẫn tận dụng chuyển động cơ sở đã được animator phát.

Tuy nhiên, IK không phải giải pháp mặc định cho mọi chuyển động. Một chiếc hộp được dây treo vật lý phải dùng cơ chế **Joint/Physics** thích hợp; một nhân vật cần di chuyển trên bản đồ vẫn cần motor/root motion và va chạm; còn một tay giơ tới mục tiêu tùy biến thường thích hợp với IK. Bài này thuộc chương **Animation**, module **GAME_UNITY**: xây dựng scene, GameObject, prefab và hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **forward kinematics (FK)**, **inverse kinematics (IK)**, animation constraint và physics joint.
2. Chọn đúng công cụ Unity: **Animator IK** cho Humanoid, **Animation Rigging** cho rig 3D, **2D Animation IK** cho Sprite Skin, hoặc constraint/animation clip thông thường.
3. Hiểu `root`, `mid`, `tip`, `target`, `hint/pole` và `weight` của một chuỗi IK hai xương.
4. Dùng `OnAnimatorIK` để đặt bàn tay Humanoid theo mục tiêu và reset weight khi kết thúc tương tác.
5. Thiết lập `RigBuilder`, `Rig`, `Two Bone IK Constraint` và các constraint để ngắm, cầm vật, nhìn theo mục tiêu.
6. Phối hợp IK với Animator state, root motion, hiệu ứng vật lý, object pooling và thứ tự cập nhật.
7. Dùng bộ lọc raycast/ground và giới hạn hợp lý để giảm trượt hoặc xuyên chân.
8. Gỡ lỗi rig, lựa chọn mức blend và đo chi phí trên bản build thiết bị đích.

## 2. FK, IK và constraint: ba vai trò khác nhau

**Forward kinematics (FK)**: biết rotation của các khớp, tính vị trí xương/bàn tay cuối chuỗi. Đây là hướng làm việc tự nhiên của animation clip: animator đặt rotation xương vai, khuỷu và cổ tay để tạo tư thế.

**Inverse kinematics (IK)**: biết **mục tiêu của điểm cuối**, tìm các rotation khớp để đầu chuỗi tiến về mục tiêu. Ví dụ, bàn tay phải đi tới một `Transform` đặt ở tay nắm cửa.

**Animation constraint**: quy tắc làm một đối tượng/xương theo hoặc hướng tới đối tượng khác, hoặc giới hạn/cân bằng các nguồn chuyển động. Có constraint thực hiện bài toán IK (ví dụ Two Bone IK), có loại không phải solver IK (ví dụ Multi-Aim hoặc Multi-Parent).

~~~mermaid
flowchart LR
    A[Animation Clip / Animator FK] --> B[Tư thế cơ sở]
    T[Target và Hint] --> S[IK / Constraint Solver]
    B --> S
    S --> W[Weight / Blend]
    W --> P[Tư thế cuối đưa đến renderer]
    M[Root Motion / Character Motor] --> R[Chuyển động nhân vật trong thế giới]
    R --> P
~~~

**Phân biệt animation và vật lý:** `HingeJoint`/`ConfigurableJoint` của hệ Physics tạo ràng buộc động trong solver va chạm; `TwoBoneIKConstraint` điều chỉnh tư thế xương theo target. Hai hệ không tương đương và có thể xung đột nếu cùng cố giành quyền điều khiển một đối tượng.

| Nhu cầu | Giải pháp khởi đầu hợp lý |
| --- | --- |
| Tay nhân vật cầm đúng một tay nắm thay đổi vị trí | IK hai xương + target |
| Đầu/ánh mắt nhìn về một mục tiêu | Aim/Look-at constraint hoặc Animator IK phù hợp |
| Cửa vật lý quay quanh bản lề và chịu lực | Physics joint |
| NPC chỉ có vài animation cố định | Clip + Animator Controller, chưa cần IK |
| Đặt chân Humanoid lên địa hình biến đổi | Foot IK hoặc rigging có truy vấn mặt đất |
| Tay chân nhân vật Sprite Skin 2D | Solver IK của package 2D Animation |
| Vật thể đơn giản cần theo vị trí/rotation của điểm khác | Parent/Position/Rotation Constraint hoặc parenting phù hợp |

## 3. Một chuỗi IK hai xương gồm những gì?

Ví dụ tay người có ba mốc: **cánh tay trên (root)** → **cẳng tay (mid)** → **bàn tay (tip)**. Nếu biết mục tiêu bàn tay nhưng không có thông tin về hướng khuỷu, nhiều tư thế có thể cùng đưa tay tới một điểm.

~~~text
Shoulder (Root) --- UpperArm --- Elbow (Mid) --- Forearm --- Hand (Tip)
                             \                     /
                              \--- Hint / Pole ----/
                                                    ↘ Target (tay nắm)
~~~

| Thành phần | Chức năng |
| --- | --- |
| `Root` | Điểm đầu chuỗi, ví dụ xương upper arm |
| `Mid` | Khớp trung gian, ví dụ forearm/elbow |
| `Tip` | Điểm cuối, ví dụ hand |
| `Target` | Pose mong muốn của điểm cuối: vị trí và đôi khi rotation |
| `Hint/Pole` | Gợi ý hướng gập của khớp giữa |
| `Weight` | Mức solver ảnh hưởng lên kết quả so với animation cơ sở |

Một target quá xa khiến chuỗi không thể với tới theo chiều dài xương; solver chỉ đạt kết quả gần nhất trong giới hạn. Hint đặt sai phía có thể khiến khuỷu gập ngược, khớp xoay đột ngột hoặc tư thế không tự nhiên. **Không tăng weight lên 1 để che một target bất khả thi.**

### Vị trí của target rất quan trọng

Target nên có **chủ sở hữu ổn định**: ví dụ một `GripPoint` ở tay nắm vật thể; một `LookAtTarget` do AI điều khiển; một `FootTarget` lấy từ địa hình. Tránh chuỗi tham chiếu vòng: nếu vũ khí được parent vào bàn tay do IK điều khiển và chính target của IK lại nằm trên vũ khí ấy, bàn tay có thể chạy theo điểm đích đang chạy theo nó.

## 4. Chọn công cụ Unity: khi nào dùng cái nào?

Có nhiều hệ IK/constraint, khác nhau về loại rig và quy trình cài đặt:

| Công cụ | Áp dụng | Điểm mạnh | Giới hạn/cảnh báo |
| --- | --- | --- | --- |
| **Animator IK** tích hợp | Animator của model **Humanoid** với Avatar hợp lệ | Có sẵn `AvatarIKGoal` tay/chân, callback `OnAnimatorIK` | Không phải IK tổng quát cho Generic rig; cần bật **IK Pass** |
| **Animation Rigging** package | Skeleton 3D được Animator điều khiển, có thể gồm Humanoid/Generic theo cấu hình rig | Two Bone IK, Chain IK, Multi-Aim, Multi-Parent và layer/weight | Cần package, RigBuilder, cấu hình Transform và quan hệ rig đúng |
| **Unity Animation Constraints** tích hợp | Một Transform theo hoặc hướng tới các nguồn | `ParentConstraint`, `PositionConstraint`, `RotationConstraint`, `AimConstraint`, `LookAtConstraint` | Không tự giải bài toán IK hai xương cho tay/chân |
| **2D Animation IK** | Nhân vật 2D dạng bone/Sprite Skin | Limb, CCD, FABRIK solver cho chain 2D | Cần thiết lập bone/skeleton và các component theo phiên bản package |
| **Tự giải trong code** | Gameplay có đặc thù rõ, solver đơn giản | Linh hoạt, ít phụ thuộc | Khó duy trì với chain dài, giới hạn khớp và retargeting |
| **Physics Joint** | Quan hệ động học vật thể thật | Va chạm/lực/torque | Không phải hệ tạo pose skeleton để khớp tay nắm |

**Quy tắc lựa chọn:** nếu chỉ cần phát một animation cố định, dùng clip. Nếu nhân vật Humanoid cần đặt tay/chân vào mục tiêu đơn giản, bắt đầu với Animator IK. Nếu cần nhiều constraint phối hợp, rig phi Humanoid hoặc điều chỉnh pose theo nhiều target, cân nhắc Animation Rigging. Nếu đối tượng phải **chịu lực vật lý**, quay lại thiết kế Physics/Motor.

Tên component và thao tác Editor có thể khác theo phiên bản Unity và package; kiểm tra **phiên bản thực tế của dự án** trước khi áp mã ví dụ.

## 5. Animator IK: đưa bàn tay Humanoid tới mục tiêu

`Animator` của nhân vật Humanoid có thể chạy IK tích hợp ở cuối quy trình animation phù hợp. Callback `OnAnimatorIK(int layerIndex)` là nơi bạn đặt vị trí/rotation target và weight cho `AvatarIKGoal`. Để callback chạy, **bật IK Pass** trên Animator Controller layer cần xử lý; model phải được import dạng **Humanoid** và có Avatar hợp lệ.

### Mẫu mã đầy đủ: RightHandGripIK.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class RightHandGripIK : MonoBehaviour
{
    [SerializeField] private Transform handTarget;
    [SerializeField] private Transform elbowHint;
    [SerializeField, Range(0f, 1f)] private float gripWeight = 1f;

    private Animator animator;

    private void Awake()
    {
        animator = GetComponent<Animator>();
    }

    public void SetHandTarget(Transform target)
    {
        handTarget = target;
    }

    public void SetGripWeight(float value)
    {
        gripWeight = Mathf.Clamp01(value);
    }

    private void OnAnimatorIK(int layerIndex)
    {
        if (animator == null || !animator.isHuman)
            return;

        float w = handTarget != null ? gripWeight : 0f;

        // Weight phải được cập nhật cả khi kết thúc tương tác.
        animator.SetIKPositionWeight(AvatarIKGoal.RightHand, w);
        animator.SetIKRotationWeight(AvatarIKGoal.RightHand, w);

        if (handTarget != null)
        {
            animator.SetIKPosition(
                AvatarIKGoal.RightHand, handTarget.position);
            animator.SetIKRotation(
                AvatarIKGoal.RightHand, handTarget.rotation);
        }

        float hintWeight = elbowHint != null ? w : 0f;
        animator.SetIKHintPositionWeight(
            AvatarIKHint.RightElbow, hintWeight);

        if (elbowHint != null)
        {
            animator.SetIKHintPosition(
                AvatarIKHint.RightElbow, elbowHint.position);
        }
    }
}
~~~

### Thiết lập trong Unity

1. Import model, mở tab **Rig**, chọn **Humanoid**, xác nhận Avatar mapping hợp lệ và Apply.
2. Gắn Animator + Animator Controller lên GameObject nhân vật; trên Controller layer được dùng, bật **IK Pass**.
3. Gắn `RightHandGripIK` cùng GameObject Animator.
4. Tạo `GripPoint` ở tay nắm của một vật tương tác. Nó mô tả vị trí/hướng bàn tay cần tới **trong world space**.
5. Tạo `RightElbowHint` bên cạnh nhân vật và đặt ở hướng khuỷu nên gập; gán các reference trong Inspector.
6. Phát clip Idle/Reach. Thay `gripWeight` giữa 0 và 1 để so sánh animation gốc và IK.
7. Kiểm tra khi target bị hủy: code đặt weight bằng 0, không giữ tay ở target cũ.

### Phân tích

- `OnAnimatorIK` chạy theo lịch cập nhật Animator ở những layer có IK Pass, **không phải** `Update` thông thường. Đừng tự gọi callback như một phương thức gameplay.
- `AvatarIKGoal.RightHand` là goal có sẵn cho **Humanoid**. `SetIKPositionWeight` điều chỉnh ảnh hưởng về vị trí, `SetIKRotationWeight` điều chỉnh rotation; với một tương tác khác, có thể chỉ cần vị trí.
- `AvatarIKHint.RightElbow` hướng dẫn khớp khuỷu, **không phải bảo đảm** mọi pose đều đạt được.
- Nếu nhiều script cùng điều khiển **một IK goal** trong một Animator/layer, phải có quy ước người sở hữu; kết quả có thể phụ thuộc thứ tự ghi.
- Animator IK hoạt động trên pose xương; nó **không tự làm bàn tay va chạm vật thể hay gắn object vào tay**. Tương tác gameplay cần hệ attachment và collision riêng.

### Chuyển động vào/ra tương tác

Để tránh tay bật ngay đến đích, từ mã điều phối gameplay hãy đưa weight từ 0 lên 1 theo thời gian (ví dụ `Mathf.MoveTowards` hoặc một AnimationCurve). Khi người chơi rời vật hoặc chuyển state, giảm về 0. Nếu cần giữ đúng điểm cầm trong toàn bộ tương tác, có thể blend vào trước, giữ 1 trong giai đoạn tương tác, rồi blend ra; animation clip vẫn chịu trách nhiệm phần thân và chuyển động tổng thể.

## 6. IK đặt chân: khi nào nên dùng truy vấn địa hình?

Đặt chân (*foot placement*) phù hợp khi nhân vật Humanoid đứng trên nền có độ cao/độ dốc thay đổi; animation bước chân cố định có thể khiến bàn chân xuyên sàn hoặc lơ lửng. Một giải pháp cơ bản:

1. Lấy vị trí chân từ skeleton đang được Animator tạo pose.
2. Raycast xuống **layer Ground/World**, bỏ qua trigger.
3. Nếu có nền gần chân, đặt vị trí IK bằng hit point cộng offset đế giày.
4. Chỉ áp weight phù hợp giai đoạn chân đang tiếp xúc; khi chân đang nhấc lên, hạ weight để không kéo chân dính xuống đất.
5. Nếu cần, điều chỉnh rotation chân theo **normal của mặt nền**, giữ quy ước hướng chân.
6. Nếu nền quá dốc, step quá cao hoặc thiếu ground, đưa weight về 0 và dùng animation gốc.

Ví dụ đoạn mã trọng tâm **trong một MonoBehaviour đã có `Animator animator` và đang chạy `OnAnimatorIK`**:

~~~csharp
private void PlaceFoot(
    AvatarIKGoal goal,
    Transform footBone,
    LayerMask groundMask,
    float weight)
{
    if (footBone == null)
    {
        animator.SetIKPositionWeight(goal, 0f);
        return;
    }

    Vector3 origin = footBone.position + Vector3.up * 0.4f;

    if (Physics.Raycast(
        origin, Vector3.down,
        out RaycastHit hit, 1.0f,
        groundMask, QueryTriggerInteraction.Ignore))
    {
        animator.SetIKPositionWeight(goal, weight);
        animator.SetIKPosition(
            goal, hit.point + hit.normal * 0.05f);
    }
    else
    {
        animator.SetIKPositionWeight(goal, 0f);
    }
}
~~~

**Đây là mảnh mã minh họa**, không phải script gắn độc lập: cần gọi từ `OnAnimatorIK`, lấy xương chân qua `Animator.GetBoneTransform(HumanBodyBones.LeftFoot/RightFoot)` và đặt weight dựa trên trạng thái chân. Nên chủ động xử lý `SetIKRotationWeight` nếu các hệ trước đó có đặt rotation weight; một triển khai hoàn chỉnh phải điều khiển cả orientation và tiếp xúc chân, không chỉ vị trí.

**Giới hạn quan trọng:** Raycast không “chữa” foot sliding do tốc độ animation và tốc độ nhân vật sai nhau. Đặt chân có thể cần IK weight theo animation curve, cơ chế khóa chân lúc stance, điều chỉnh pelvis/root height và kiểm soát root motion. Không ép foot IK 100% suốt cả chu kỳ chạy nếu điều đó làm chân bị ghim xuống đất khi cần nhấc lên.

## 7. Animation Rigging: rig hai xương không phụ thuộc riêng Humanoid

Khi cần giải nhiều chuỗi xương hoặc đặt các constraint phối hợp, dùng package **Animation Rigging**. Quy trình phổ biến:

~~~text
CharacterRoot
├── Animator
├── RigBuilder
├── VisualSkeleton (xương upperarm / forearm / hand ...)
└── RigSetup
    ├── Rig (component)
    ├── RightHandIK (Two Bone IK Constraint)
    ├── GripTarget (Transform)
    └── ElbowHint (Transform)
~~~

1. Cài package **Animation Rigging** trong Package Manager nếu dự án chưa có.
2. Xác nhận Animator chạy animation cơ sở, skeleton có thứ tự xương hợp lệ.
3. Gắn `RigBuilder` lên root chứa Animator.
4. Tạo một GameObject có component `Rig` làm lớp điều chỉnh pose; thêm Rig này vào **Rig Layers** của RigBuilder.
5. Tạo object constraint, gắn `Two Bone IK Constraint`; gán Root (upper arm), Mid (forearm), Tip (hand), Target và Hint.
6. Đặt target/hint ở vị trí phù hợp, tránh phụ thuộc vòng vào xương đang được solver điều khiển.
7. Điều chỉnh **constraint weight**, **Target Position Weight**, **Target Rotation Weight**, **Hint Weight** và Rig weight theo kết quả mong muốn.
8. Nhấn Play, dịch chuyển target và kiểm tra tư thế tay trong Animation/Rigging visualization của phiên bản Unity đang dùng.

### Animation Rigging khác Animator IK ở đâu?

- **Animator IK** cung cấp các goal tay/chân Humanoid và callback mã khá gọn.
- **Animation Rigging** dùng các thành phần constraint được cấu hình trên skeleton, giúp tạo **nhiều quy tắc** và layer rig; thích hợp cho Generic rig hoặc rig 3D phức tạp khi các component tương ứng hỗ trợ.
- Animation Rigging cần các reference Root/Mid/Tip/Target/Hint và thứ tự đánh giá hợp lệ; Animator IK không yêu cầu tạo `RigBuilder`.
- Hai hệ có thể cùng tác động lên xương nếu dự án cấu hình như vậy; cần xác định thứ tự và quyền sở hữu rõ ràng, **không để hai solver giành cùng bàn tay** chỉ vì cả hai đều có weight = 1.

### Các constraint hữu ích khác

| Constraint của Animation Rigging | Khi nào dùng? |
| --- | --- |
| **Two Bone IK** | Tay/chân hai đoạn cần chạm target |
| **Chain IK** | Chuỗi nhiều khớp (tùy rig và solver) |
| **Multi-Aim** | Xương đầu, mắt hoặc hướng vũ khí nhìn theo nguồn mục tiêu |
| **Multi-Parent** | Theo vị trí và rotation của nhiều nguồn, ví dụ đổi điểm giữ |
| **Multi-Position / Multi-Rotation** | Blend vị trí hoặc rotation từ các nguồn |
| **Damped Transform** | Theo sau với độ trễ/dao động mang tính animation |
| **Twist Correction** | Điều chỉnh phân bố xoắn xương theo cấu hình rig |

Không cần thêm tất cả constraint vào một nhân vật. Mỗi constraint nên giải một nhu cầu rõ ràng; tránh xếp chuỗi có quan hệ vòng và chuyển weight đột ngột gây bật pose.

## 8. Built-in Constraints khác Animation Rigging Constraints

Unity cũng có các component animation constraint như `ParentConstraint`, `PositionConstraint`, `RotationConstraint`, `ScaleConstraint`, `AimConstraint` và `LookAtConstraint` trong nhóm API `UnityEngine.Animations`. Chúng phù hợp với một Transform cần theo một hoặc nhiều nguồn.

Ví dụ, để một đèn gắn vào vị trí trên nhân vật:

- **Parent trực tiếp:** đơn giản và dễ hiểu nếu không cần blend nhiều nguồn.
- **ParentConstraint:** phù hợp khi cần chuyển/blend nguồn theo dõi hoặc giữ offset có quy tắc.
- **Multi-Parent Constraint trong Animation Rigging:** hữu ích nếu đèn hoặc một xương thuộc quy trình rig cần giải cùng các constraint animation khác.

Hai loại `ParentConstraint` và `MultiParentConstraint` không phải cùng một component; cách thiết lập source, trọng số và lịch giải khác nhau. Với mục tiêu chỉ cần đổi parent một lần ở runtime, đừng chọn một rig phức tạp hơn mức cần thiết.

### Chọn weight và thứ tự

Ví dụ tay phải cần vừa theo clip giơ súng, vừa hiệu chỉnh vào điểm nắm. Có thể để clip tạo tư thế cơ sở và rig IK với weight tăng dần. Khi thêm constraint hướng đầu nhìn NPC sau IK, hãy kiểm tra thứ tự layer/constraint, đặc biệt nếu constraint phía sau lại dùng kết quả của constraint phía trước làm đầu vào.

Nếu một target là **con của chính xương đang được target điều khiển**, có thể tạo feedback: pose mới làm target di chuyển, target di chuyển lại làm solver sửa pose. Hãy đưa target ra hierarchy ổn định hoặc dùng một đối tượng theo dõi độc lập.

## 9. Blend và kích hoạt rig khi gameplay đổi trạng thái

Giả sử một NPC bình thường đi lại, nhưng khi cầm đèn pin thì tay phải cần đưa tới đúng vị trí nắm. Không nhất thiết bật/tắt GameObject constraint; có thể dùng `Rig.weight` để blend giữa animation gốc và tư thế được hiệu chỉnh.

~~~csharp
using UnityEngine;
using UnityEngine.Animations.Rigging;

// Yêu cầu cài package Animation Rigging.
public sealed class HandRigBlend : MonoBehaviour
{
    [SerializeField] private Rig handRig;
    [SerializeField, Min(0.01f)] private float blendSeconds = 0.25f;

    private float desiredWeight;

    public void SetGripActive(bool active)
    {
        desiredWeight = active ? 1f : 0f;
    }

    private void Update()
    {
        if (handRig == null)
            return;

        float maxStep = Time.deltaTime / blendSeconds;
        handRig.weight = Mathf.MoveTowards(
            handRig.weight, desiredWeight, maxStep);
    }
}
~~~

Trong Inspector, gán đúng `Rig` điều khiển tay; đặt weight ban đầu theo trạng thái bắt đầu game. Khi Player chọn **Equip**, gọi `SetGripActive(true)`; khi tháo vật, gọi `SetGripActive(false)`. Mẫu chạy trên **scaled time**, nên khi `Time.timeScale = 0` việc blend cũng dừng; đó có thể là chủ đích trong pause.

**Đừng nhầm weight với trạng thái va chạm/attachment.** Khi bàn tay đã chạm target, một hệ riêng phải quyết định vật đã được trang bị hay chưa. Nếu vật được parent vào tay khi equip, kiểm tra không vô tình khiến IK target của chính tay trở thành con của tay đang giải.

Với Animator chuyển state, cần phối hợp thời điểm clip bắt đầu, target được cấp và weight tăng. Một state mới mà rig vẫn giữ target của state cũ có thể làm nhân vật đưa tay về một vị trí không còn liên quan.

## 10. IK nhân vật 2D và sự khác biệt với 3D

Đối với game 2D sử dụng bộ xương của **2D Animation/Sprite Skin**, package 2D Animation cung cấp những cách giải IK tùy phiên bản, chẳng hạn:

- **Limb Solver 2D:** chuỗi hai đoạn đơn giản (tay/chân).
- **CCD Solver 2D:** điều chỉnh các khớp theo hướng hội tụ dần về target.
- **FABRIK Solver 2D:** giải chuỗi khớp bằng chiến lược tiến/lùi dọc chain.
- **IK Manager 2D:** thành phần quản lý solver theo quy trình của package.

Khác với Humanoid 3D, Sprite Skin cần bone/weight hợp lệ. Với sprite 2D chưa rig xương, bạn không thể chỉ gắn solver rồi mong nó tự biến hình; trước hết phải tạo geometry/bone/skin trong **Sprite Editor/Skinning Editor** phù hợp.

**Cần phân biệt:** `Physics2D` cũng có `Joint2D`, nhưng Joint2D điều khiển **Rigidbody2D vật lý**, không thay thế IK Solver 2D chỉnh bone Sprite Skin. Nếu cần vật thể treo và phản ứng va chạm, chọn Physics2D; nếu cần bàn tay sprite với tới cần gạt, chọn IK phù hợp.

## 11. Thứ tự cập nhật, root motion và phối hợp vật lý

Một thiết kế IK ổn định cần trả lời câu hỏi **ai cập nhật mục tiêu, ai chạy Animator và ai ghi kết quả cuối**.

| Thành phần | Điều cần làm rõ |
| --- | --- |
| Target Transform | Được cập nhật trước khi solver đọc dữ liệu chưa? |
| Animator Controller | State nào đang phát clip nền, layer nào bật IK Pass? |
| Animator IK / Animation Rigging | Ai điều khiển xương nào, thứ tự solver/rig layers ra sao? |
| Root motion | Animator có di chuyển nhân vật trong world space không? |
| Rigidbody/CharacterController | Motor có xung đột với root motion hoặc xương bị IK điều khiển không? |
| Camera và render | Camera nhìn target sau khi pose đã được cập nhật chưa? |

### Root motion và foot sliding

Nếu animation root motion muốn nhân vật tiến 2 mét nhưng motor chỉ đưa body đi 1 mét, chân có thể trượt dù đã thêm IK. Phải quyết định **Animator root motion** hay **gameplay motor** là bên chịu trách nhiệm dịch chuyển chính, sau đó đồng bộ tốc độ clip, vận tốc và foot contact. IK chỉ sửa pose trong giới hạn, không thay thế hệ chuyển động.

### Animator update modes

Animator có các chế độ cập nhật liên quan tới frame render hoặc physics (tên và cách cấu hình tùy phiên bản Unity). Nếu Player dùng Rigidbody, cần kiểm thử việc đọc target và giải rig ở các thời điểm phù hợp. Đặt target trong `LateUpdate` có thể **quá muộn** so với lần đánh giá Animator/rig đã xảy ra, dẫn tới độ trễ một frame.

**Không dùng `transform.position` để sửa tay sau IK mỗi frame** trong một script khác: lúc đó bạn đã tạo một bộ điều khiển thứ hai ghi lên cùng kết quả. Hãy cập nhật **target** hoặc **weight** và để solver làm phần việc đã được giao.

### Ragdoll và animation

Khi chuyển sang ragdoll vật lý, nhiều Rigidbody trên các xương có thể chịu điều khiển của Physics. Nếu vẫn để Animator/IK tiếp tục ghi pose với trọng số cao, physics và animation tranh quyền. Thiết kế chuyển trạng thái có thể gồm vô hiệu hóa rig IK/Animator phù hợp, kích hoạt ragdoll, rồi blend trở lại khi hồi sinh. Mỗi bước cần quy định người sở hữu các bone và cách reset vận tốc khi chuyển.

## 12. Gỡ lỗi và đo hiệu năng

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `OnAnimatorIK` không chạy | IK Pass chưa bật, Animator/Controller không đúng | Kiểm tra Animator Controller layer và callback |
| Tay vẫn ở pose cũ | `gripWeight` bằng 0, thiếu target, target quá xa | Log weight, vẽ gizmo target và kiểm tra reach |
| IK Humanoid không có tác dụng | Model import Generic hoặc Avatar không hợp lệ | Kiểm tra Rig Import Settings và avatar mapping |
| Khuỷu gập ngược | Hint/Pole sai hướng hoặc thay đổi đột ngột | Di chuyển Hint, kiểm tra local/world space |
| RigBuilder không chạy constraint | Rig chưa được thêm vào Rig Layers hoặc thiếu reference | Kiểm tra RigBuilder, Rig, Root/Mid/Tip/Target/Hint |
| Bàn tay rung khi cầm vũ khí | Target theo chính bàn tay hoặc hai solver tranh quyền | Kiểm tra vòng phụ thuộc và thứ tự rig/Animator IK |
| Chân xuyên sàn | Raycast sai layer, chân ở pha swing hoặc thiếu sole offset | Kiểm tra ground mask, hit point, animation weight |
| Chân trượt trên nền | Tốc độ clip/root motion và motor không khớp | Đồng bộ locomotion, foot contact và IK |
| IK hoạt động trong Editor nhưng sai build | Package/rig thiếu, thứ tự khởi tạo hoặc target bị hủy | Kiểm tra build log, reference và vòng đời |
| FPS giảm khi nhiều NPC cùng có IK | Quá nhiều constraints, raycast chân, rig luôn full weight | Profile Animation/Physics; giảm tần suất hoặc culling |

### Các phép đo có ý nghĩa

1. Dựng scene với số nhân vật đại diện cho gameplay thật.
2. Đo CPU trong **Animation**, **Scripts**, **Physics** bằng Unity Profiler; so sánh khi bật/tắt các constraint không cần thiết.
3. Với foot IK, đo số raycast mỗi frame và kiểm tra **LayerMask**, khoảng cách truy vấn, frequency; không dò toàn scene vô hạn.
4. Kiểm tra Animator Culling Mode, trạng thái ngoài màn hình và thời điểm cần cập nhật rig thật sự; tránh dừng cả phần gameplay chỉ vì nhân vật ngoài camera.
5. Đo trên **bản build thiết bị mục tiêu**, không chỉ dựa vào cảm giác trong Editor.

Tối ưu không đồng nghĩa đặt tất cả IK weight về 0. Có thể phân mức: nhân vật gần camera và đang tương tác dùng rig đầy đủ; NPC xa dùng animation clip đơn giản hơn. Luôn thử sự thay đổi pose khi chuyển mức chi tiết để không gây bật hình.

## 13. Bài thực hành: chạm tay vào cần gạt và hướng đầu theo NPC

**Bối cảnh:** một nhân vật Humanoid tiến đến cần gạt, giơ tay phải chạm đúng `HandleTarget`, sau đó quay đầu nhìn NPC. Nhân vật có Animator với Idle/Reach; scene có sàn gồ ghề để thử ý tưởng foot placement. Yêu cầu quan trọng là **chọn công cụ phù hợp**, không lắp cả Animator IK và Animation Rigging vào một bàn tay cùng lúc.

### Dữ kiện

| Thành phần | Yêu cầu |
| --- | --- |
| Character | Model Humanoid có Avatar và Animator Controller hợp lệ |
| Lever | Có `HandleTarget` tách khỏi skeleton nhân vật |
| Reach | Bàn tay phải theo target, tăng weight từ 0 → 1 trong **0,25 giây** |
| Return | Khi rời cần gạt, weight giảm 1 → 0 trong **0,25 giây** |
| Elbow | Có Hint giúp khuỷu gập đúng hướng |
| Head look | Head nhìn về `NpcLookTarget` khi hội thoại |
| Ground | Sàn có Collider trong layer `Ground` để thử foot IK |
| FPS | Kiểm tra ở ít nhất hai mức tải/frame rate có thể thực hiện |

### Các bước

1. **Phương án A – Animator IK:** bật IK Pass, thêm `RightHandGripIK` và kéo HandleTarget/RightElbowHint vào Inspector. Cho clip Idle/Reach chạy, thay weight từ 0 tới 1; kiểm tra target nằm trong khoảng với của tay.
2. **Phương án B – Animation Rigging:** thay cho IK của bàn tay ở bước 1, cài Animation Rigging, đặt RigBuilder, Rig và Two Bone IK Constraint. Gán root/mid/tip/target/hint; tăng/giảm rig weight bằng `HandRigBlend`. **Không bật đồng thời hai solver cho RightHand** trong bài thử so sánh.
3. Cho đầu nhân vật nhìn NPC bằng **Multi-Aim** của Animation Rigging hoặc một constraint phù hợp. Chọn xương/axis và giới hạn hợp lý, không để head quay 180° vô lý.
4. Thử đặt HandleTarget quá xa, hint sang phía ngược và weight nhảy ngay từ 0 lên 1; ghi hiện tượng rồi sửa.
5. Thêm sàn dốc/độ cao khác nhau và thử foot placement theo mục 6. Kiểm tra khi chân đang bước lên có bị “dính” sàn do weight quá cao không.
6. Chuyển từ Idle → Reach → Idle; bảo đảm target không còn hiệu lực thì weight được đưa về 0 và animation cơ sở phục hồi.
7. Thử ẩn/hiện nhân vật, respawn thành instance mới và chuyển scene. Cấp target mới hoặc bỏ target cũ; không giữ reference đã bị destroy.
8. Dùng Profiler đo chi phí animation và raycast khi có nhiều nhân vật. Thử bản build trên thiết bị đích.

### Bảng quan sát

| Phép thử | Kết quả mong đợi | Ghi nhận |
| --- | --- | --- |
| Reach weight 0 | Tay theo animation gốc | … |
| Reach weight 1, target trong tầm | Tay tiến đến HandleTarget | … |
| Hint đúng hướng | Khuỷu gập tự nhiên | … |
| Target ngoài tầm | Solver không thể đạt hoàn toàn; có phương án xử lý | … |
| Tắt tương tác | Weight giảm; tay trở về clip | … |
| Head look NPC | Đầu hướng NPC, phần thân không biến dạng vô lý | … |
| Foot trên sàn dốc | Ít xuyên nền; không dính chân khi swing | … |
| Respawn / đổi scene | Không dùng reference cũ | … |
| Build trên thiết bị | Rig hoạt động và frame time đạt mục tiêu | … |

### Cách tự đánh giá

Nếu chỉ một tay chạm target Humanoid, phương án **Animator IK** có thể đủ. Nếu cần nhiều xương và constraint cùng phối hợp, **Animation Rigging** dễ mở rộng hơn nhưng cần quản lý RigBuilder, targets và thứ tự solve. Nếu mô hình là Sprite Skin 2D, dùng solver 2D tương ứng. Và nếu mục tiêu là **liên kết vật lý chịu lực**, không dùng IK để thay thế Physics Joint.

## 14. Câu hỏi ôn tập

1. Forward kinematics và inverse kinematics khác nhau ở chiều tính toán nào?
2. Root, Mid, Tip, Target và Hint giúp solver hai xương giải bài toán ra sao?
3. Vì sao một model import Generic không thể mặc định sử dụng các `AvatarIKGoal` Humanoid?
4. Tại sao cần **IK Pass** và `OnAnimatorIK` cho ví dụ bàn tay phải?
5. `SetIKPositionWeight` và `SetIKRotationWeight` khác nhau thế nào?
6. Animation Rigging cần những component cơ bản nào và vì sao cần RigBuilder?
7. Multi-Aim Constraint dùng cho bài toán gì và khác Two Bone IK Constraint ra sao?
8. ParentConstraint tích hợp và Multi-Parent Constraint trong Animation Rigging có nhất thiết giống nhau không?
9. Vì sao target đặt dưới xương đang được điều khiển có thể tạo vòng phụ thuộc?
10. Tại sao foot IK không tự khắc phục chuyển động trượt chân do root motion và motor lệch nhau?
11. Khi chuyển ragdoll, hệ nào phải ngừng ghi pose lên skeleton?
12. Bạn cần kiểm tra gì trong Profiler và bản build trước khi bật IK cho hàng chục NPC?

**Kết luận:** IK và animation constraints là công cụ **hiệu chỉnh tư thế theo mục tiêu**, không thay thế animation gốc, motor hoặc Physics. Hãy bắt đầu từ nhu cầu gameplay, chọn đúng hệ cho Humanoid/3D/2D, thiết kế target và hint không tạo vòng, điều khiển weight có chủ đích, quản lý vòng đời khi đổi state/scene và đo hiệu năng trên thiết bị mục tiêu.

