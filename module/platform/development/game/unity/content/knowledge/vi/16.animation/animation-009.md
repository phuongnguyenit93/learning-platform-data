# Retarget chuyển động và xử lý lỗi rig hoặc pose

## 1. Bài toán: một chuyển động, nhiều nhân vật

Trong dự án Unity, nhân vật A và B có thể cùng dùng hoạt ảnh đi bộ, chạy hoặc tấn công dù chiều cao, chiều dài tay chân và bộ xương không giống hệt nhau. Nếu chỉ sao chép các keyframe xoay xương theo tên/path từ rig A sang rig B, kết quả dễ bị lệch: hai chân xuyên đất, khuỷu tay xoắn ngược hoặc nhân vật nằm ngang ngay khi Play.

**Animation retargeting** là quá trình chuyển ý nghĩa chuyển động từ một rig nguồn (**source**) sang rig đích (**target**) theo một chuẩn khớp xương chung. Trong Unity, hệ **Mecanim Humanoid** dùng `Avatar` để ánh xạ bộ xương cụ thể vào mô hình cơ thể người chuẩn; `Animator` dùng Avatar của **nhân vật đích** để diễn giải các Humanoid animation clip.

Ví dụ xuyên suốt: `Scout_A.fbx` (nguồn, cao khoảng 1,8 m) có `Walk_A`, và `Guard_B.fbx` (đích, cao khoảng 2,1 m) cần sử dụng chính chuyển động đi bộ này. Hai rig có tỷ lệ và tên xương khác nhau nhưng đều là hình người có hệ khớp đáp ứng yêu cầu Humanoid.

Mục tiêu của bài:

1. Phân biệt **model rig**, **skin**, **Avatar**, **animation clip** và **Animator Controller**.
2. Thiết lập retarget Humanoid đúng luồng nguồn → Avatar → đích, không nhầm với sao chép Avatar tùy ý.
3. Phân loại lỗi **mapping, T-pose, tư thế nghỉ, xoắn xương, root motion, trượt chân** và sửa ở đúng tầng.
4. Kiểm tra bằng công cụ Import Settings, Avatar Configuration, Animator, Scene và một script C# nhỏ.
5. Đánh giá hiệu ứng phụ khi chuyển động tương tác Rigidbody/CharacterController, Prefab, Scene và hiệu năng thiết bị đích.

## 2. Năm khái niệm phải tách rõ

| Khái niệm | Chức năng | Lỗi thường gặp khi nhầm |
| --- | --- | --- |
| **Skeleton/Rig** | Hệ xương và hierarchy dùng để điều khiển mesh | Tên xương, hướng trục local hoặc cấu trúc sai làm chuyển động méo. |
| **Skinning / bone weights** | Trọng số biến dạng mesh theo các xương | Khi khuỷu gập, mesh biến dạng xấu dù xương chuyển động đúng. |
| **Avatar (Humanoid)** | Ánh xạ xương rig cụ thể sang bộ xương Humanoid chuẩn, cùng tư thế cơ sở | Avatar invalid, khớp gán sai, T-pose không chuẩn. |
| **Animation Clip** | Dữ liệu chuyển động theo thời gian | Clip chứa root motion không mong muốn hoặc chưa loop sạch. |
| **Animator / Controller** | Chọn clip, transition, layer, avatar và áp dụng kết quả lên GameObject | Controller thiếu state/parameter hoặc Animator dùng sai Avatar. |

**Điểm quan trọng:** Animator Controller có thể được dùng chung giữa hai nhân vật, nhưng mỗi nhân vật thường cần **Avatar tương ứng với chính skeleton của mình**. Khi mục tiêu là retarget giữa hai humanoid rig khác nhau, không lấy Avatar của A gán thay cho Avatar được tạo cho B chỉ vì muốn dùng clip của A.

```mermaid
flowchart TD
    SRC[Scout_A: skeleton nguồn] --> AVA[Avatar nguồn hợp lệ]
    ANIM[Walk_A: Humanoid Clip] --> CTRL[Animator Controller]
    AVA --> ANIM
    TGT[Guard_B: skeleton đích] --> AVB[Avatar đích hợp lệ]
    CTRL --> PLAY[Animator của Guard_B]
    AVB --> PLAY
    PLAY --> OUT[Chuyển động trên rig Guard_B]
```

Hai Avatar có thể ánh xạ xương khác tên; chính lớp Humanoid cho phép clip dùng thông tin chuyển động theo khớp cơ thể thay vì chỉ dựa vào cùng đường dẫn xương.

## 3. Humanoid và Generic: chọn đúng trước khi nhập

Unity hỗ trợ những kiểu Animation Type thường gặp trong **Rig** của Model Import Settings:

| Loại | Dùng khi | Có retarget khác skeleton trực tiếp qua Humanoid không? |
| --- | --- | --- |
| **Humanoid** | Người hai chân có các khớp chính theo quy định của hệ Humanoid | **Có**, khi cả source motion và Avatar đích tương thích/hợp lệ. |
| **Generic** | Động vật, robot không theo hình người, cơ cấu máy hoặc rig tùy biến | **Không theo cơ chế Humanoid**; cần hierarchy/animation binding phù hợp hoặc giải pháp chuyển đổi riêng. |
| **Legacy** | Tài nguyên dùng hệ Animation cũ | Không phải đường làm việc thông thường cho retarget qua Mecanim Humanoid. |

Đừng ép một sinh vật bốn chân vào Humanoid chỉ để tái sử dụng một clip chạy bộ. Với Generic, animation thường điều khiển Transform theo đường dẫn/hệ xương thực tế; khi rig khác cấu trúc hoặc tên, cần chuyển đổi tại DCC (Blender/Maya), rig chuẩn chung, Animation Rigging hoặc pipeline retarget riêng.

**Điều kiện tiên quyết đối với Humanoid:** cấu trúc thân, đầu, tay và chân phải được map hợp lệ theo những xương Unity yêu cầu. Các xương bổ sung như twist bone, xương phụ cho trang phục hoặc phụ kiện có thể không được chuyển theo ý nghĩa Humanoid; chúng cần được xử lý theo rig/constraint hoặc animation riêng.

## 4. Quy trình retarget A → B trong Unity Editor

Giả định hai mô hình và clip đã được import vào Project, cùng một bộ đơn vị/scale được thống nhất với DCC. Nên giữ bản gốc FBX và file `.meta` khi đưa vào quản lý phiên bản.

### Bước 1 — Tạo Avatar cho nhân vật nguồn

1. Chọn `Scout_A.fbx` trong **Project**, mở tab **Rig** trong Inspector.
2. Đặt **Animation Type = Humanoid** và **Avatar Definition = Create From This Model**, sau đó **Apply**.
3. Kiểm tra thông báo Avatar hợp lệ; mở **Configure...** để xem body mapping nếu Unity không tự nhận đủ hoặc pose có dấu hiệu sai.
4. Kiểm tra mapping: hips/spine, đầu, hai tay, hai chân có ở **đúng bên** và đúng cấp khớp hay không. Kiểm tra tư thế tham chiếu (`T-pose`) theo công cụ Pose/Enforce T-Pose nếu phiên bản Unity có mục này.
5. Nếu mapping hoặc pose không thể chỉnh đúng từ Inspector, sửa cấu trúc xương và tư thế trong công cụ dựng model rồi re-export; không dùng Animator Controller để che lỗi import.

### Bước 2 — Tạo Avatar **riêng** cho nhân vật đích

Chọn `Guard_B.fbx` và thực hiện tương tự: **Humanoid → Create From This Model → Apply → Configure**. Dù tên bone khác A, đích vẫn dùng clip Humanoid của A nếu Avatar B hợp lệ.

**Không dùng** `Copy From Other Avatar` để ép rig Guard_B dùng Avatar của Scout_A nếu hai skeleton khác cấu trúc. Chế độ này hữu ích khi model/animation FBX **dùng cùng một skeleton tương thích** và cần tái sử dụng Avatar đã tạo, chẳng hạn các file animation xuất riêng từ chính rig Scout_A.

### Bước 3 — Nhập clip chuyển động nguồn đúng loại

Với `Walk_A` nằm trong FBX nguồn, mở tab **Animations** để đặt vùng frame và tên clip. Nếu clip ở một FBX animation-only khác nhưng chứa cùng skeleton của Scout_A, có thể dùng **Humanoid** và cấu hình **Copy From Other Avatar** trỏ tới Avatar của Scout_A theo điều kiện skeleton tương thích.

Kiểm tra:

- Có đúng clip `Walk_A` và khoảng frame bắt đầu/kết thúc không?
- Animation Type là Humanoid và Avatar nguồn hợp lệ không?
- Clip đi bộ có cần **Loop Time** và **Loop Pose** không?
- Có keyframe ở Root khiến nhân vật tự tiến về trước hoặc quay ngoài chủ đích không?

Không nhầm **Loop Time** (phát lặp clip) với **Loop Pose** (hỗ trợ làm liền mạch pose ở ranh giới vòng). Một clip không có pose đầu/cuối tương thích vẫn có thể giật khi lặp dù bật cả hai tùy chọn.

### Bước 4 — Dùng cùng Animator Controller trên hai nhân vật

1. Tạo `HumanoidLocomotion.controller` có state `Walk` chứa `Walk_A`; đặt state làm mặc định để thử trước khi thêm transition.
2. Với Prefab `Scout_A`, xác nhận Animator có Controller này và Avatar của **Scout_A**.
3. Với Prefab `Guard_B`, gán **cùng Controller** nhưng Avatar phải là của **Guard_B**.
4. Kéo hai Prefab vào một Scene thử, đặt cạnh nhau, nhấn Play và so sánh hình dáng bước chân, đầu, vai và hướng tiến.

**Kết quả kỳ vọng:** cả hai nhân vật diễn giải cùng chuyển động cơ thể nhưng khớp được áp lên tỷ lệ riêng. **Không kỳ vọng pose pixel-perfect** giữa hai rig: tỷ lệ tay/chân, thiết kế vai/hông, hướng nghỉ và chất lượng skinning vẫn ảnh hưởng kết quả.

Nếu vừa vào Play đã sai pose trên **cả A và B**, hãy kiểm tra clip và Avatar nguồn trước. Nếu **A đúng, B sai**, ưu tiên mapping/pose và dữ liệu rig của B. Đừng chỉnh hàng loạt keyframe của clip nguồn khi chỉ một rig đích lỗi.

## 5. Mapping xương và T-pose: tìm lỗi ở lớp nào?

Một Humanoid Avatar được coi là hợp lệ khi các ánh xạ xương bắt buộc được đáp ứng, nhưng **hợp lệ không đồng nghĩa hoạt ảnh sẽ đẹp**. Hai xương bị gán nhầm trái/phải hoặc các trục quay của rig bất thường có thể khiến động tác sai khi áp clip.

| Triệu chứng | Nguyên nhân ưu tiên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Avatar invalid, missing required bone | Thiếu xương bắt buộc, mapping sai hoặc hierarchy không phù hợp | Vào Configure xem xương bị thiếu; sửa bone assignment hoặc rig ở DCC. |
| Tay dang/gập sai trên mọi clip | Reference pose, trục local, tay nắm/hướng xương không nhất quán | Kiểm tra T-pose, orientation và rig export. |
| Tay trái làm động tác của tay phải | Bone mapping trái/phải bị hoán đổi | Sửa Left/Right trong Avatar Configuration. |
| Cẳng tay xoắn, mesh bị vặn khi gập | Twist bone/bone roll, skin weights hoặc giới hạn khớp | So sánh skeleton với mesh; sửa skinning/rig nếu biến dạng sai ngay trên clip nguồn. |
| Đầu/hông quay bất thường khi retarget | Hướng avatar, rest pose hoặc clip rotation/root setting | Xem cùng clip trên source và target, kiểm tra root và orientation. |
| Một phần xương không chuyển động | Bone phụ không thuộc tập Humanoid được retarget, hoặc layer/mask loại vùng đó | Kiểm tra Avatar Mask, animation layer và pipeline xương bổ sung. |

### T-pose khác clip đứng yên

**T-pose** là tư thế tham chiếu dùng để hiệu chỉnh ánh xạ cơ thể Humanoid, thường tay duỗi ngang; nó không đồng nghĩa mọi clip Idle phải ở T-pose. Một nhân vật có thể được dựng theo A-pose nhưng được ánh xạ/chỉnh về T-pose phù hợp trong Avatar Configuration. Tùy mức sai khác và rig export, cần sửa pose trong công cụ DCC rồi re-import.

Khi điều tra, thử một clip đơn giản để cô lập nguyên nhân: đứng yên, nhấc tay trái, gập gối, rồi đi bộ. Nếu **mọi clip** đều hỏng cùng một khớp, vấn đề nhiều khả năng ở Avatar/mapping/skin; nếu **chỉ một clip** lỗi, kiểm tra keyframe và import settings của chính clip đó.

## 6. Script C# kiểm tra Avatar ngay trên Prefab/Scene

Inspector cho biết Avatar Valid hay Invalid, nhưng khi có nhiều Prefab được tạo runtime, nên kiểm tra tối thiểu bằng code để log lỗi sớm. Script sau **không sửa mapping**, chỉ xác minh các xương trọng yếu đã được Unity nhận.

**`HumanoidAvatarDiagnostics.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class HumanoidAvatarDiagnostics : MonoBehaviour
{
    [SerializeField] private bool logAtStart = true;

    private static readonly HumanBodyBones[] KeyBones =
    {
        HumanBodyBones.Hips,
        HumanBodyBones.Head,
        HumanBodyBones.LeftUpperArm,
        HumanBodyBones.RightUpperArm,
        HumanBodyBones.LeftUpperLeg,
        HumanBodyBones.RightUpperLeg,
        HumanBodyBones.LeftFoot,
        HumanBodyBones.RightFoot
    };

    private void Start()
    {
        if (logAtStart) CheckAvatar();
    }

    [ContextMenu("Animation/Check Humanoid Avatar")]
    public void CheckAvatar()
    {
        Animator animator = GetComponent<Animator>();
        if (animator == null || animator.avatar == null)
        {
            Debug.LogError("Thiếu Animator hoặc Avatar.", this);
            return;
        }

        Avatar avatar = animator.avatar;
        if (!avatar.isValid || !avatar.isHuman || !animator.isHuman)
        {
            Debug.LogError(
                "Avatar chưa hợp lệ cho Humanoid retarget.", this);
            return;
        }

        bool missing = false;
        foreach (HumanBodyBones bone in KeyBones)
        {
            Transform boneTransform = animator.GetBoneTransform(bone);
            if (boneTransform != null) continue;

            missing = true;
            Debug.LogWarning("Không lấy được bone: " + bone, this);
        }

        if (!missing)
        {
            Debug.Log(
                "Avatar Humanoid hợp lệ, các bone kiểm tra đã có.",
                this);
        }
    }
}
```

Gắn script vào GameObject có `Animator` của nhân vật. Nhấn Play hoặc dùng menu của Component để xem Console. Kiểm tra này **không phát hiện được** bone trái/phải bị gán nhầm nhưng vẫn tồn tại, pose nghỉ sai hoặc trọng số skinning kém: những lỗi đó phải xem hình/preview và đối chiếu đường đi xương.

Khi bật **Optimize Game Objects** trên model import, một số Transform xương có thể không còn được lộ như trước; nếu hệ thống khác cần trực tiếp truy cập bone, hãy kiểm tra tùy chọn **Extra Transforms to Expose** và cấu hình của model. Đừng mặc định mọi xương phụ đều có thể tìm bằng `transform.Find` sau khi tối ưu rig.

## 7. Root motion và trượt chân: lỗi thường không nằm ở Avatar

Ngay cả khi tay/chân retarget đúng, một nhân vật có thể **trượt trên sàn** hoặc đi bộ tại chỗ không tương ứng với tốc độ di chuyển GameObject. Đây là vấn đề về cách đồng bộ **chuyển động gốc (root motion)** với **logic locomotion**, không nhất thiết là lỗi bone mapping.

| Kiểu điều khiển | Nguồn quyết định vị trí GameObject | Điều phải thống nhất |
| --- | --- | --- |
| **In-place** | Motor C#, `CharacterController` hoặc Rigidbody | Tốc độ clip biểu diễn khớp với tốc độ di chuyển thực. |
| **Root motion** | Animation cung cấp dịch chuyển/quay gốc, Animator áp dụng theo cấu hình | Clip có displacement phù hợp; tránh motor cũng dịch cùng GameObject. |
| **Kết hợp có chủ đích** | Code quyết định dùng/chỉnh `Animator.deltaPosition`, `deltaRotation` | Chỉ một nơi áp chuyển động cuối, xử lý collider và vật lý rõ ràng. |

### Import settings của Clip

Trong tab **Animations** của FBX chứa clip, những mục thường liên quan gồm:

- **Root Transform Rotation** và `Bake Into Pose`: quyết định phần quay được giữ trong pose hay đóng góp vào root motion; kiểm tra **Based Upon** và offset khi nhân vật quay hướng sai.
- **Root Transform Position (Y)**: ảnh hưởng chuyển động theo chiều đứng, ví dụ nhảy/đáp; sai có thể làm nhân vật “bật lên” hoặc chìm xuống.
- **Root Transform Position (XZ)**: ảnh hưởng dịch chuyển ngang; với clip in-place thường có chính sách khác clip đi thật trong không gian.
- **Loop Time / Loop Pose**: cần kiểm tra gián đoạn chuyển động ở điểm nối vòng.

Tên chi tiết của lựa chọn và cách hiển thị có thể khác theo phiên bản Unity. Không bật mọi mục `Bake Into Pose` theo công thức chung: một cú nhảy cần giữ chuyển động Y trong một pipeline nhất định, trong khi đi bộ in-place có thể cần bỏ root displacement để motor quyết định vị trí.

### Dấu hiệu chẩn đoán

1. **Chân bước mà nhân vật đứng yên:** kiểm tra clip là in-place, Animator `Apply Root Motion` có bật không và motor có cấp vận tốc hay không.
2. **Nhân vật di chuyển gấp đôi:** có thể root motion và script/`CharacterController.Move` cùng áp displacement.
3. **Chân trượt:** so tốc độ di chuyển world với chu kỳ bước; kiểm tra scale, blend giữa Walk/Run và việc ép speed của clip không phù hợp.
4. **Độ cao hông không hợp lý:** so sánh pose nghỉ giữa hai nhân vật, `Root Transform Position (Y)`, foot contact và skinning.
5. **Quay hướng sai ở đầu clip:** xem model forward axis, root rotation offset và vị trí/rotation của root GameObject/Prefab.

**Một lựa chọn an toàn cho prototype:** nếu gameplay di chuyển bằng `CharacterController` hoặc `Rigidbody`, để motor làm chủ vị trí, dùng clip đi bộ in-place phù hợp và đặt `Animator.applyRootMotion = false` theo thiết kế. Nếu muốn root motion, bỏ điều khiển di chuyển cạnh tranh, rồi xử lý va chạm/tương tác vật lý một cách chủ động. Không thay đổi giữa hai mô hình mà thiếu phép đo.

## 8. Điều chỉnh retarget bằng muscle, mask và IK

Humanoid cho phép biểu diễn chuyển động bằng các thông số cơ thể (muscles) và ánh xạ lại theo rig đích. Hai nhân vật có tỷ lệ khác nhau có thể cho ra dáng khác nhau dù cùng clip. Trước khi sửa keyframe nguồn, hãy xem các công cụ sau:

| Công cụ | Có thể giúp | Không giải quyết thay |
| --- | --- | --- |
| **Avatar Configuration / Muscles & Settings** | Kiểm tra và điều chỉnh phạm vi chuyển động khớp Humanoid hợp lý | Không sửa mesh skin weights kém. |
| **Animator Avatar Mask** | Chỉ cho một layer điều khiển tay hoặc thân trên | Không làm rig thiếu bone thành hợp lệ. |
| **Animation Clip import offsets** | Hiệu chỉnh root transform và hướng clip | Không thay thế việc map đúng xương trái/phải. |
| **Foot IK** | Cải thiện đặt chân trong một số Humanoid state khi cấu hình phù hợp | Không tự tạo hệ thống leo dốc/chân thích ứng mọi địa hình. |
| **Animation Rigging package / constraints** | Tạo điều chỉnh pose theo mục tiêu, ví dụ tay cầm vũ khí hoặc ngắm mục tiêu | Không tự phục hồi retarget sai cơ bản hoặc biến dạng skinning. |

Ví dụ một clip hai tay cầm kiếm được retarget cho nhân vật có tay ngắn hơn: chuyển động toàn thân có thể ổn, nhưng tay không chạm đúng chuôi. Thay vì chỉnh cùng clip cho mọi nhân vật, dùng **target tay** và constraint IK trên nhân vật đích để hiệu chỉnh điểm nắm trong phạm vi hợp lý. Cần kiểm tra thứ tự đánh giá Animator và hệ rig/constraint nếu dùng package Animation Rigging.

### Foot IK và địa hình

Trong Animator state của Humanoid, tùy phiên bản và cấu hình có tùy chọn **Foot IK**. Nó có thể giúp xử lý tư thế chân nhưng không bảo đảm chân đặt đúng trên mọi cầu thang/địa hình dốc. Nếu muốn chân bám mặt đất theo raycast, phải có bộ dò nền/IK riêng và kiểm soát trọng số/giới hạn. Chân trượt vì motor chạy sai tốc độ **không được chữa triệt để** chỉ bằng bật Foot IK.

## 9. Runtime và Animator Controller: tránh hai nguồn sửa cùng xương

Sau khi retarget, clip hoạt động trong **Animator Controller**. Bạn có thể dùng parameter để chuyển `Idle` → `Walk` → `Run` mà vẫn giữ một controller cho nhiều Avatar Humanoid khác nhau. Ví dụ một script chỉ **cấp dữ liệu từ motor** cho Animator, không trực tiếp đặt keyframe/xương:

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class HumanoidMotionParameters : MonoBehaviour
{
    private static readonly int SpeedId =
        Animator.StringToHash("Speed");
    private static readonly int GroundedId =
        Animator.StringToHash("Grounded");

    private Animator animator;

    private void Awake()
    {
        animator = GetComponent<Animator>();
    }

    // Được bộ điều khiển nhân vật gọi mỗi frame hoặc khi dữ liệu đổi.
    public void SetMotion(float normalizedSpeed, bool grounded)
    {
        if (animator == null) return;

        animator.SetFloat(
            SpeedId, Mathf.Clamp01(normalizedSpeed),
            0.1f, Time.deltaTime);
        animator.SetBool(GroundedId, grounded);
    }
}
```

Trong Controller, tạo `Speed` kiểu Float, `Grounded` kiểu Bool; dùng Blend Tree hoặc transition phù hợp. Script giả định Controller đã có **đúng tên parameter**, và tốc độ gửi tới Animator được chuẩn hóa từ motor. Nếu nhân vật di chuyển 5 unit/giây mà clip được dựng cho bước chạy 2 unit/giây, hãy hiệu chỉnh animation speed/blend hoặc cơ chế bước chân; không thay đổi vật lý tùy tiện để ép khớp hình.

Đừng cùng lúc:

- chỉnh `Transform` xương bằng script trong `Update`,
- cho Animator ghi keyframe lên cùng xương,
- rồi lại cho IK/constraint chỉnh cùng xương mà không biết thứ tự và quyền sở hữu.

Nếu dùng IK/layer, xác định **thứ tự sau Animator** và trọng số blend, đồng thời kiểm tra pose trong các trạng thái transition. Một clip đứng riêng có thể đúng nhưng đoạn chuyển từ chạy sang tấn công vẫn bị giật vì blend hoặc Avatar Mask.

## 10. Prefab, Scene và vấn đề scale/định hướng

Retarget kiểm soát chuyển động khớp theo Humanoid, nhưng không làm đồng nhất kích thước hay hệ tọa độ của GameObject. Với hai nhân vật dùng cùng Controller:

- Đặt **root GameObject** của Prefab và đối tượng con chứa model/Animator có vai trò rõ ràng. Tránh vừa sửa rotation ở root vừa cộng offset ở clip import.
- Kiểm tra **Scale Factor** của model import, đơn vị từ DCC và scale của ancestor. Không dùng scale âm hoặc scale không đồng nhất làm giải pháp mặc định cho pose bị xoắn.
- Collider, capsule, `CharacterController`, vị trí vũ khí và camera follow phải được điều chỉnh theo hình thể của từng Prefab; cùng animation clip không đồng nghĩa cùng collider.
- Với skinning lỗi, kiểm tra mesh/bone weights ở file model. Chỉ thay Avatar không thể sửa trọng số đã gán sai trên mesh.
- Nếu Scene unload hoặc Prefab được spawn/runtime đổi nhân vật, bảo đảm Animator có Avatar đúng và reference đến model, controller, clip vẫn hợp lệ.

Nếu motion chỉ sai sau khi gọi `Instantiate`, hãy đối chiếu với Prefab nguồn và instance: scale parent, override Avatar, orientation, animator controller và script áp root motion. Trong Unity, Prefab override có thể khiến một instance sử dụng cấu hình khác mà Inspector của asset không thể hiện.

## 11. Ma trận kiểm thử retarget

Thử **cùng một clip trên nguồn A và đích B** trước khi thêm layer, IK và root motion. Sau đó mới thử blend và va chạm gameplay.

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Kiểm tra Avatar | Mở Rig/Configure của A và B | Cả hai valid, xương chính đúng bên và tư thế cơ sở hợp lý. |
| Clip Idle | Gán cùng Controller/Idle cho cả hai | Không lệch vai/hông bất thường, không vặn mesh khi đứng. |
| Clip Walk | Cho cả A và B chạy `Walk_A` | Cả hai chuyển động hợp lý theo tỷ lệ riêng, không nhầm tay/chân. |
| Clip có nâng tay | Chạy động tác giơ tay trái | Cùng đúng tay và không xoắn cổ tay bất thường. |
| Root motion | Thử clip với/không Apply Root Motion theo hai kịch bản rõ | Không di chuyển kép, không trượt quá mức, hướng tiến đúng. |
| Loop | Quan sát 10 chu kỳ đi bộ | Không nhảy pose/root ở điểm nối chu kỳ. |
| Blend | Blend Idle → Walk → Run và ngược lại | Không giật mạnh ở transition, parameter thay đúng. |
| Animation layer/IK | Bật từng lớp và hiệu chỉnh tay cầm vũ khí | Sửa pose cục bộ không làm hỏng chuyển động chân. |
| Prefab instance | Spawn B runtime, thay Scene hoặc tắt/bật object | Avatar, controller, root orientation không đổi ngoài dự kiến. |
| Thiết bị đích | Build chạy cùng Scene và số NPC đại diện | Chuyển động đúng, không spike frame/GC quá ngưỡng của game. |

**Cách khoanh vùng nhanh:** dùng clip chỉ có một hành động rõ ràng, tắt IK/layer/root motion khi cần; so kết quả trên A và B. Nếu A sai và B sai, quay về clip/import. Nếu chỉ B sai, xem mapping, rest pose, local bone axes và skinning của B. Nếu cả hai đúng khi đứng mà sai khi di chuyển trong Scene, xem motor, root motion, blend và thứ tự update.

### Hiệu năng khi nhiều NPC

Unity Profiler có thể giúp quan sát **Animator evaluation**, skinning, CPU, GPU và GC khi số nhân vật tăng. Mỗi skeleton và layer có chi phí đánh giá; retarget không tự bảo đảm rẻ hơn animation trực tiếp. Khi cần tối ưu, xem `Optimize Game Objects`, số bone/skin weights, mức độ chi tiết nhân vật và culling/off-screen animation theo yêu cầu gameplay. Cần đo trên build thiết bị đích chứ không suy từ FPS của một nhân vật trong Scene View.

## 12. Bài tập: chia sẻ một clip chạy bộ giữa ba nhân vật

**Đề bài.** Có ba FBX:

- `Runner_A.fbx`: nguồn clip chạy, rig humanoid cao 1,8 m, có animation `Run_A`.
- `Guard_B.fbx`: rig humanoid cao 2,1 m, tên bone khác A.
- `Robot_C.fbx`: robot có cấu trúc tay/chân không đáp ứng yêu cầu Humanoid.

Yêu cầu:

1. Chọn Animation Type cho từng nhân vật và giải thích cách B dùng `Run_A` mà không phải gán Avatar của A lên skeleton B.
2. Nếu `Run_A` được xuất trong file riêng nhưng vẫn dùng **cùng skeleton** của Runner_A, giải thích khi nào `Copy From Other Avatar` là phù hợp.
3. Nếu chạy trên B làm chân trượt nhưng tay/đầu chuyển động đúng, liệt kê ba bước chẩn đoán ưu tiên.
4. Nếu cánh tay của B bị xoắn ngay cả với clip Idle, phân biệt lỗi Avatar/T-pose với lỗi skinning.
5. Đề xuất một ma trận kiểm thử gồm clip đơn, loop, transition, root motion, Prefab spawn và build thật.

### Tự đối chiếu

- A/B dùng **Humanoid** với hai Avatar riêng; Controller chứa clip Humanoid `Run_A` có thể dùng chung; B không cần hierarchy/tên bone giống hệt A.
- Nếu file clip xuất riêng trên **đúng rig Runner_A**, có thể copy Avatar nguồn cho file animation tương thích. Không dùng nó cho B có skeleton khác.
- Với B trượt chân: so tốc độ motor với chu kỳ bước, kiểm tra root motion và `Bake Into Pose`/root displacement, kiểm tra tỷ lệ nhân vật và blend. IK chỉ là hỗ trợ tinh chỉnh.
- Với cánh tay B xoắn: kiểm tra mapping/trục local/T-pose trên Avatar; nếu xương đúng nhưng mesh méo, sửa skin weights/twist bones ở DCC.
- Robot C không đáp ứng Humanoid thì dùng Generic hoặc pipeline retarget riêng; không ép Humanoid chỉ để cùng clip.

## 13. Checklist trước khi phát hành

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Source và target có Avatar hợp lệ không? | Mapping cơ thể đúng, pose chuẩn, không thiếu xương bắt buộc. |
| Clip được import đúng loại không? | Humanoid clip dùng cho các nhân vật humanoid; Generic được xử lý riêng. |
| Animator trên target dùng Avatar của ai? | Chính target, không phải Avatar của một skeleton không tương thích. |
| Lỗi xuất hiện trên tất cả clip hay chỉ một clip? | Có phép thử cô lập để xác định rig/skin hay import clip. |
| Ai quyết định displacement thực của nhân vật? | Root motion hoặc motor, không áp cạnh tranh thiếu chủ đích. |
| Pose khác tỷ lệ có được kiểm tra chưa? | Tay chân, chân chạm đất, vị trí vũ khí, collider và transition đều hợp lý. |
| Prefab/build đã được thử chưa? | Avatar/controller/reference đúng khi spawn, chuyển Scene và chạy thiết bị đích. |

**Ghi nhớ:** retarget không có nghĩa “copy nguyên keyframe sang bất kỳ rig nào”. Unity Humanoid chuyển động qua Avatar hợp lệ và mapping cơ thể; phần còn lại là bài toán về **rest pose, bone orientation, skinning, tỷ lệ, root motion và hệ thống locomotion**. Khi kiểm tra theo thứ tự **import → mapping/pose → clip → Animator → gameplay**, bạn sẽ sửa lỗi đúng nơi, tái sử dụng animation an toàn giữa các Prefab và tránh tối ưu sai nguyên nhân.
