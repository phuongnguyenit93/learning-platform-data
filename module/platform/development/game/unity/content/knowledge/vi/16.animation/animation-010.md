# Tối ưu animator, số xương và cập nhật nhân vật ngoài tầm nhìn

> **Chương:** Animation  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một cảnh có một nhân vật chính và 50 NPC có thể đạt FPS tốt trong phòng thử nghiệm trống, nhưng chậm rõ rệt khi các NPC cùng chạy, nhìn về phía người chơi hoặc xuất hiện phía sau camera. Không nhất thiết GPU đang vẽ 50 nhân vật: **Animator, hệ xương, ràng buộc IK và logic animation vẫn có thể tạo chi phí ngay cả khi nhân vật không xuất hiện trên màn hình**, tùy cấu hình.

Bài này tập trung vào ba câu hỏi tối ưu:

1. **Đang tốn thời gian ở đâu?** Phân biệt đánh giá state machine/clip, cập nhật Transform của xương và skinning/render.
2. **Có thể giảm chi phí cấu trúc không?** Giảm số xương cần thiết, influence mỗi đỉnh, clip/layer/constraint và độ phức tạp mesh theo khoảng cách.
3. **Nhân vật ngoài tầm nhìn có cần tiếp tục animate không?** Chọn `Animator.cullingMode`, `SkinnedMeshRenderer.updateWhenOffscreen` và chính sách cập nhật cosmetic mà không làm ngưng logic gameplay.

Mục tiêu không phải vô hiệu hóa mọi Animator ở xa, mà là **giữ đúng hành vi ở mức chi phí hợp lý trên thiết bị đích**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt **CPU animation evaluation**, **bone Transform updates**, **skinning** và **rendering** khi xem Profiler.
- So sánh `AnimatorCullingMode.AlwaysAnimate`, `CullUpdateTransforms` và `CullCompletely`.
- Hiểu vai trò khác nhau của `Animator.cullingMode` và `SkinnedMeshRenderer.updateWhenOffscreen`.
- Giảm xương không cần thiết, kiểm tra **skin weights/bone influences**, rig import và `Optimize Game Objects` theo điều kiện sử dụng.
- Hiểu giới hạn của `LODGroup`: hạ mesh LOD **không đồng nghĩa** tự hạ chi phí Animator hoặc số Transform của rig.
- Tách **logic gameplay** khỏi Animation Events, IK và pose khi một nhân vật có thể bị cull.
- Dựng thí nghiệm với nhân vật chính và nhóm NPC trang trí; dùng chính sách culling, CullingGroup và Profiler để so sánh.
- Đề xuất mức tối ưu sau khi đo, thay vì chọn một ngưỡng xương/FPS cố định cho mọi platform.

## 2. Tìm đúng loại chi phí trước khi tối ưu

### 2.1. Một nhân vật animation tiêu thụ tài nguyên tại nhiều bước

```mermaid
flowchart LR
    A["Animator Controller: states, transitions, layers"] --> B["Đánh giá clip, blend, retarget"]
    B --> C["IK / rig constraints / ghi bone transforms"]
    C --> D["Skinned mesh: biến dạng đỉnh theo xương"]
    D --> E["Culling / draw / shader / GPU"]
    F["Gameplay state: AI, HP, timer, hitbox"] --> A
    F --> G["Hệ thống gameplay độc lập"]
```

| Nhóm chi phí | Ví dụ | Biện pháp cần xem xét |
| --- | --- | --- |
| **Animator evaluation (CPU)** | State machine, transition, blend tree, layer, humanoid retargeting | Controller gọn, tránh layer và transition không cần thiết, culling theo vai trò. |
| **Bone/constraint update (CPU)** | Ghi Transform xương, Animation Rigging IK, Aim/LookAt | Giảm xương/constraint không cần, tắt tính toán cosmetic theo độ quan trọng. |
| **Skinning (CPU hoặc GPU tùy pipeline/nền tảng)** | Biến dạng SkinnedMesh theo ma trận xương và skin weights | Giảm vertex/influences, mesh LOD, thiết lập skinning phù hợp. |
| **Rendering/GPU** | Vẽ nhiều nhân vật, shader, shadow casters, transparent material | LOD, culling, vật liệu/shadow phù hợp, đo GPU trên thiết bị đích. |
| **Gameplay ngoài animation** | AI tìm đường, phát hiện mục tiêu, vật lý, hitbox | Giới hạn tần suất có kiểm soát; không nhầm tối ưu Animator với tối ưu toàn NPC. |

Nếu GPU đang là nút cổ chai, giảm số transition Animator có thể gần như không tăng FPS. Ngược lại, nếu CPU phải đánh giá quá nhiều rig phức tạp, chỉ giảm độ phân giải texture cũng không giúp nhiều.

### 2.2. Đo trong điều kiện có thể lặp lại

Để so sánh, dùng cùng một scene, vị trí camera, lượng NPC, trạng thái animation, thời lượng quan sát và build target.

- **Profiler CPU:** tìm các nhóm marker liên quan Animator/Animation, Script Update, Physics và công việc skinning nếu nền tảng thể hiện được. Tên marker thay đổi theo phiên bản Unity.
- **Profiler GPU/Rendering:** kiểm tra draw calls, skinned meshes, shadow và thời gian GPU; có thể cần Development Build hoặc profiling trên thiết bị.
- **Memory Profiler:** kiểm tra animation clips, mesh, texture và asset reference khi nghi ngờ chi phí bộ nhớ.
- **Frame Debugger:** kiểm tra lượt vẽ, nhưng không dùng nó như bằng chứng duy nhất về chi phí CPU Animator.
- **Test trên player build:** Scene view, cửa sổ Editor và chế độ Deep Profile có thể làm sai khác thời gian so với bản chạy thật.

Tại **60 FPS**, tổng thời gian trung bình cho một frame xấp xỉ **16,7 ms**; tại **30 FPS** khoảng **33,3 ms**. Đây là ngân sách của **toàn bộ frame**, không phải thời gian được phép riêng cho Animator. Phải dành thời gian cho input, gameplay, physics, rendering và hệ điều hành.

**Quy tắc đo:** so sánh **millisecond (ms)** và sự ổn định qua nhiều frame, không chỉ một ảnh chụp FPS. Một tối ưu giảm 0,4 ms CPU có thể có ý nghĩa trên điện thoại yếu nhưng khó nhận thấy nếu GPU vốn đang chậm hơn.

## 3. Animator culling: ba chế độ không tương đương

Thuộc tính `Animator.cullingMode` quyết định mức hoạt động của hệ thống Animator khi các Renderer liên quan **không được coi là nhìn thấy** theo cơ chế culling của Unity.

| Chế độ | Ý nghĩa chính | Phù hợp với | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| `AlwaysAnimate` | Animator tiếp tục cập nhật dù Renderer ngoài tầm nhìn. | Nhân vật gameplay quan trọng, pose/socket/bone cần chính xác khi không nhìn thấy. | Tốn CPU hơn nếu quá nhiều NPC cùng dùng. |
| `CullUpdateTransforms` | Khi không nhìn thấy, Unity bỏ các bước như **retargeting, IK và ghi Transform** theo quy tắc chế độ; một số công việc Animator vẫn có thể tiếp tục. | NPC trang trí, animation không điều khiển gameplay ngoài camera. | Script khác có thể đọc bone pose cũ; không dựa vào Animation Events/IK khi bị cull mà chưa kiểm thử. |
| `CullCompletely` | Khi không nhìn thấy, hoạt động cập nhật animation bị cull hoàn toàn. | Đối tượng chỉ có ý nghĩa hình ảnh, có thể tạm dừng animation ngoài khung. | Trạng thái animation, thời điểm sự kiện và đồng bộ gameplay có thể ngưng/lệch. |

**Không mặc định `CullCompletely` là tốt nhất.** Một kẻ địch đang ở ngoài camera vẫn có thể tấn công, hoàn thành hồi chiêu hoặc kích hoạt nhiệm vụ. Nếu những hành vi này sống trong Animation Events/Animator state machine, việc dừng Animator có thể làm gameplay sai.

### 3.1. “Không nhìn thấy” không chỉ là phía sau camera

Việc Renderer được coi là visible có thể phụ thuộc culling của camera, shadow casting, Scene view khi đang thử trong Editor và cấu hình khác. Không tự suy rằng:

- Cứ xoay camera sang hướng khác là mọi `Animator` của NPC phía sau sẽ dừng.
- `Renderer.isVisible == false` đồng nghĩa không còn bất kỳ camera/shadow pass nào cần Renderer.
- Tắt riêng `MeshRenderer` hoặc sửa layer luôn cho kết quả culling đúng với mọi loại `SkinnedMeshRenderer`.

Hãy quan sát Profiler và trạng thái thực tế ở **Game view** lẫn **player build**. Với phạm vi hiển thị chủ động theo camera gameplay, có thể dùng `CullingGroup` và bounding sphere (mục 7), nhưng đó là một chính sách bổ sung, không thay cho việc hiểu Animator culling.

### 3.2. Animator culling và root motion

`Apply Root Motion` cho phép animation tham gia thay đổi root Transform. Nếu root motion quyết định **vị trí gameplay** của NPC, culling có thể ảnh hưởng tới chuyển động ngoài tầm nhìn.

Giải pháp kiến trúc:

- Cho **motor/NavMeshAgent/Rigidbody/CharacterController** sở hữu vị trí gameplay, Animator phát pose **in-place**; đây thường là cách dễ cull cosmetic crowd.
- Nếu dùng root motion cho tấn công/dodge, quy định các trạng thái nào phải tiếp tục animate và kiểm tra điều kiện culling theo ngữ cảnh.
- Không để Animator bị cull làm ngưng timer tấn công hoặc invulnerability được đặt duy nhất trong Animation Event.
- Khi NPC trở lại tầm nhìn, xác minh vị trí, hướng và pose không bị “bật nhảy” hoặc rơi vào trạng thái trái với gameplay.

**Lưu ý:** Animation Event là công cụ hữu ích cho âm thanh/VFX gắn với clip; nó không phải đồng hồ gameplay đáng tin cậy khi bạn cố tình thay đổi tần suất hoặc ngừng cập nhật animation.

## 4. SkinnedMeshRenderer.updateWhenOffscreen và bounds

`SkinnedMeshRenderer` biến dạng mesh theo xương. Thuộc tính `updateWhenOffscreen` kiểm soát việc skinning/cập nhật khi Renderer ngoài tầm nhìn theo cơ chế của Unity; nó **không đồng nghĩa** với `Animator.cullingMode`.

| Thuộc tính | Phạm vi trách nhiệm | Điều cần lưu ý |
| --- | --- | --- |
| `Animator.cullingMode` | Đánh giá Animator và các bước cập nhật animation/Transform khi ngoài tầm nhìn. | Không phải nút bật/tắt renderer hay vật lý. |
| `SkinnedMeshRenderer.updateWhenOffscreen` | Cập nhật/skinning skinned mesh khi không nhìn thấy. | Bật true có thể giữ thêm chi phí; cũng có thể ảnh hưởng cách culling animation được quyết định ở cấu hình nhất định. |
| `SkinnedMeshRenderer.localBounds` | Hộp bao dùng trong các quyết định culling của SkinnedMeshRenderer. | Bounds quá nhỏ có thể làm mesh biến mất khi pose vươn ra ngoài phạm vi. |
| `Renderer.enabled` | Có vẽ Renderer hay không. | Tắt vẽ không có nghĩa hệ thống gameplay và Animator đã được dọn đúng. |

Đối với **NPC trang trí**, thường bắt đầu thử với `updateWhenOffscreen = false`. Nếu một skinned mesh cần tiếp tục biến dạng ngoài camera để phục vụ hiệu ứng hoặc cơ chế đặc biệt, hãy đánh giá lý do rồi bật có chọn lọc.

### 4.1. Vật thể biến mất ở rìa màn hình có thể do bounds

Một cánh tay vươn ra xa hoặc mesh có animation rộng có thể nằm ngoài `localBounds` mặc định trong một số pose. Khi camera nhìn vào phần mesh đã vươn ra nhưng bounds nằm ngoài frustum, Renderer bị cull sớm và gây hiện tượng “nhấp nháy”.

Quy trình xử lý:

1. Quan sát gizmo/hộp bao của `SkinnedMeshRenderer` trong các pose rộng nhất.
2. Kiểm tra `localBounds` và thiết lập import/renderer để bounds bao phủ chuyển động hợp lý.
3. Chỉ tăng bounds **đủ cần thiết**; bounds quá lớn làm culling kém hiệu quả.
4. Không bật `updateWhenOffscreen` cho mọi nhân vật chỉ để che lỗi bounds của một model.

**Không đọc `Animator.cullingMode` rồi kết luận mọi skinning đều đã dừng.** Phải kiểm tra cả Animator, renderer, mesh, shadow và Profiler.

## 5. Tối ưu số xương: giảm việc phải đánh giá và skinning

### 5.1. Số xương và số influence là hai thông số khác nhau

Một rig có thể chứa **90 bone Transform**, nhưng một đỉnh trên skinned mesh có thể chỉ chịu ảnh hưởng của **4 bone**. Cả hai tác động tới chi phí, nhưng theo cách khác nhau.

- **Bone/joint count:** nhiều xương có thể tăng chi phí transform hierarchy, animation curves, retargeting, constraint và dữ liệu ma trận xương.
- **Bones referenced by skinned mesh:** số bone được dùng trong binding/bone palette của renderer ảnh hưởng dữ liệu skinning phải xử lý.
- **Bone influences per vertex (skin weights):** mỗi đỉnh bị biến dạng bởi bao nhiêu xương; nhiều influences có thể tăng công skinning trên một số GPU/CPU.
- **Vertex count:** mesh nhiều đỉnh tăng lượng công việc biến dạng, kể cả khi rig đơn giản.
- **Animation Rigging/IK:** thêm bước giải constraint; xương ít đi không chắc đủ nếu constraints đang là phần tốn thời gian nhất.

**Không thể suy chi phí chỉ từ “số xương = 60”.** Cần kết hợp với số NPC cùng active, số vertex, ảnh hưởng skinning, số clip/layer, IK và thiết bị mục tiêu.

### 5.2. Kiểm tra rig trong công cụ DCC và ở bước import

Với Blender/Maya hoặc công cụ DCC khác, hãy hỏi từng xương:

- Có đang deform mesh không?
- Có animation curve, IK, socket, hitbox hoặc VFX nào đọc nó không?
- Có phải control/helper bone chỉ dành cho rig của người làm hoạt hình, không cần đưa vào runtime?
- Nếu xóa hoặc merge xương, chất lượng silhouette và chuyển động có còn đạt không?

Một quy trình hợp lý là **lọc/giảm rig từ asset nguồn**, sau đó import lại và kiểm tra mọi clip, avatar, attachment, physics và prefab liên quan. Xóa một bone đã được sử dụng có thể khiến vũ khí gắn sai vị trí, mắt không còn nhìn mục tiêu hoặc mesh méo khi vặn người.

### 5.3. Optimize Game Objects cho Humanoid

Trong một số workflow **Humanoid rig**, Unity Model Importer có tùy chọn **Optimize Game Objects**. Tính năng này có thể giảm số Transform GameObject của rig được tạo trong scene, giúp tối ưu việc lưu/cập nhật hierarchy và animation.

Nhưng đây không phải nút “xóa xương khỏi mesh”:

- Skeleton và các bone cần cho skinning vẫn phải được engine xử lý theo cách phù hợp.
- Những bone Transform không còn được expose có thể **không truy cập được bằng `transform.Find` hoặc reference thông thường**.
- Nếu cần gắn vũ khí, camera anchor, hitbox hoặc VFX vào một bone, dùng cơ chế **Expose Transforms** trong importer cho những bone cần thiết.
- Các rig/constraint/script phụ thuộc hierarchy phải được thử lại sau khi bật Optimize Game Objects.
- Với Generic rig, hình thức tối ưu hóa và hỗ trợ importer có thể khác; không sao chép cấu hình Humanoid mà không xem loại rig.

**Checklist khi bật Optimize Game Objects:** Animator còn chạy đúng, vũ khí gắn đúng socket, footstep/VFX/IK không mất reference, animation không bị sai khi prefab được Instantiate.

### 5.4. Giảm skin influences có kiểm chứng

Unity cung cấp các lựa chọn **bone weights/skin weights** tùy mesh import và thiết lập chất lượng/render pipeline. Một mesh gần camera có thể cần nhiều influence để khớp chuyển động vai/khớp tay; mesh ở xa có thể dùng ít influence hơn nếu hình ảnh vẫn ổn.

Thử giảm số influence trên **mesh LOD thấp** rồi quan sát:

1. Vai, khuỷu, đầu gối có gãy khúc rõ không?
2. Mesh còn giữ silhouette khi quay hoặc cúi sâu không?
3. GPU/CPU skinning thay đổi bao nhiêu trên thiết bị đích?
4. Có đang vô tình áp thiết lập chất lượng thấp cho cả nhân vật chính không?

Không đặt một con số skin weights “chuẩn” cho mọi game. Máy mạnh/PC và điện thoại đời cũ có ngân sách khác nhau, còn phong cách đồ họa low-poly và realistic cần độ biến dạng khác nhau.

## 6. LOD và Controller: giảm chi phí đúng tầng

### 6.1. LODGroup giúp gì, và không giúp gì?

`LODGroup` chọn các mức độ chi tiết **render** theo tỷ lệ kích thước nhân vật trên màn hình. Ví dụ:

| Mức | Hình ảnh | Điều nên đo | Giới hạn |
| --- | --- | --- | --- |
| **LOD0** | Mesh chi tiết, chất lượng skinning cao, shadow đầy đủ | Chất lượng gần camera và GPU cost | Đắt nếu hàng chục NPC cùng ở gần. |
| **LOD1** | Ít vertex, texture/material đơn giản hơn | CPU/GPU skinning, draw/shader | Thay mesh không tự giảm số xương được Animator đánh giá. |
| **LOD2** | Silhouette đơn giản hoặc impostor tùy sản phẩm | Khoảng cách đổi LOD và chất lượng hình ảnh | Cần kiểm tra vật thể biến mất/pop khi chuyển LOD. |
| **Culled** | Renderer không còn được vẽ qua LODGroup | Lượng draw giảm | Animator có dừng hay không còn tùy culling policy và Renderer visibility. |

Khi nhân vật chuyển LOD, Unity có thể thay renderer/mesh theo cấu hình. Nếu **tất cả LOD dùng chung skeleton và một Animator đầy đủ**, bạn có thể giảm vertex/render cost nhưng **Animator vẫn đánh giá rig như cũ**.

Muốn giảm **thực sự số bone Transform hoặc graph animation** ở xa, phải thiết kế kiến trúc rig/animation phù hợp, chẳng hạn nhóm crowd riêng với rig ít xương hoặc một giải pháp animation LOD chuyên biệt. Đừng chỉ tạo mesh ít polygon rồi tuyên bố đã giảm 50% xương được cập nhật.

### 6.2. Bớt layer, blend và IK không cần thiết

Ví dụ một NPC chỉ đi tuần có thể không cần:

- 5 Animator layer để trộn biểu cảm/upper-body/weapon;
- 4 state machine phụ và hàng chục Any State transition;
- aim IK và look-at IK tính từng frame;
- facial blendshape animation trên mặt không nhìn thấy;
- ragdoll/physics animation chạy đồng thời với locomotion ở xa.

Các lựa chọn:

- Dùng **Animator Controller đơn giản** cho NPC nền; chỉ giữ transition có ý nghĩa.
- Dùng **Avatar Mask** để giới hạn phần cơ thể mà một layer tác động khi cần. Nó giúp xác định miền blend, nhưng **không mặc nhiên loại bỏ toàn bộ chi phí transform/rig**.
- Tắt hoặc giảm tần suất **cosmetic IK** ngoài khoảng cách cần thiết; bảo đảm IK không quyết định hitbox, gameplay target hay vị trí vật lý.
- Với clip, giảm curve không cần, kiểm tra keyframe/compression và lỗi mất chuyển động quan trọng.
- Duy trì các trạng thái gameplay trong **AI/motor/state machine riêng**, không buộc timer nhiệm vụ chạy thông qua clip.

### 6.3. Tránh tối ưu sai cách ở C#

Lấy tham chiếu `Animator` ở `Awake`/`Start`, không gọi `GetComponent<Animator>()` trong vòng lặp cho hàng trăm NPC nếu có thể cache. Với parameter được đặt liên tục, có thể dùng `Animator.StringToHash` một lần:

```csharp
private static readonly int SpeedHash =
    Animator.StringToHash("Speed");

// Trong Update của một MonoBehaviour có Animator animator:
animator.SetFloat(SpeedHash, currentSpeed);
```

Cách này giảm việc xử lý tên tham số lặp lại, nhưng **không thay thế tối ưu rig/layer/skin**. Không cần tạo một bộ cache phức tạp khi Profiler cho thấy chi phí chính nằm ở Animator evaluation hoặc GPU skinning.

## 7. Thực hành: phân loại NPC quan trọng và NPC trang trí

Dựng cảnh có **một nhân vật Hero** và khoảng **30 NPC trang trí** (có thể bắt đầu với 10 rồi nhân lên). Dùng prefab có `Animator` và ít nhất một `SkinnedMeshRenderer`. Mục tiêu là quan sát chi phí khi nhìn về nhóm NPC và khi quay camera ra khỏi nhóm, đồng thời không đánh mất logic gameplay.

### 7.1. Định nghĩa hai vai trò

| Vai trò | Hành vi cần bảo toàn | Culling mặc định nên thử |
| --- | --- | --- |
| **Hero/Enemy quan trọng** | Di chuyển gameplay, timer, hitbox, sự kiện hành động, bone/socket cần tham chiếu | `AlwaysAnimate` khi pose/animation cần đúng cả ngoài camera. |
| **Crowd trang trí** | Chỉ cần biểu diễn đi bộ/idle khi người chơi có thể nhìn thấy | `CullUpdateTransforms`; nếu cho phép đóng băng toàn bộ animation, thử `CullCompletely` và xác minh trạng thái khi hiện lại. |

Không phải mọi Enemy đều cần `AlwaysAnimate`. Nếu AI và hitbox độc lập với Animator, một enemy có thể vẫn di chuyển và gây sát thương khi animation pose bị cull. Ngược lại, một cutscene actor ngoài camera có thể cần cập nhật bone cho shot kế tiếp. **Quyết định theo dependency thực**, không theo tên prefab.

### 7.2. Script cấu hình chính sách: `NpcAnimationCullingProfile.cs`

Tạo file **`Assets/Scripts/NpcAnimationCullingProfile.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class NpcAnimationCullingProfile : MonoBehaviour
{
    public enum AnimationRole
    {
        GameplayCritical,
        CosmeticCrowd,
        FreezeWhenInvisible
    }

    [SerializeField] private AnimationRole role =
        AnimationRole.CosmeticCrowd;

    // Gán các SkinnedMeshRenderer thuộc chính NPC này.
    [SerializeField] private SkinnedMeshRenderer[] skins;

    private Animator animator;

    private void Awake()
    {
        animator = GetComponent<Animator>();
        ApplyProfile();
    }

    public void ApplyProfile()
    {
        if (animator == null)
        {
            animator = GetComponent<Animator>();
        }

        switch (role)
        {
            case AnimationRole.GameplayCritical:
                animator.cullingMode =
                    AnimatorCullingMode.AlwaysAnimate;
                break;

            case AnimationRole.CosmeticCrowd:
                animator.cullingMode =
                    AnimatorCullingMode.CullUpdateTransforms;
                break;

            case AnimationRole.FreezeWhenInvisible:
                animator.cullingMode =
                    AnimatorCullingMode.CullCompletely;
                break;
        }

        if (role != AnimationRole.GameplayCritical &&
            skins != null)
        {
            foreach (SkinnedMeshRenderer skin in skins)
            {
                if (skin != null)
                {
                    skin.updateWhenOffscreen = false;
                }
            }
        }
    }
}
```

**Gắn script trên root có Animator.** Nếu Animator nằm trên child Visual, hãy đặt script trên **cùng GameObject với Animator** hoặc chỉnh code lấy Animator từ reference rõ ràng, không dựa vào tên Hierarchy.

Trong Inspector, gán các `SkinnedMeshRenderer` của **đúng nhân vật** vào danh sách `Skins`. Không kéo renderer của prefab nhân vật khác; nếu danh sách rỗng, script vẫn đặt Animator culling mode nhưng không tự thay `updateWhenOffscreen`.

Các mức cấu hình:

- **GameplayCritical:** luôn đánh giá Animator theo chính sách `AlwaysAnimate`; script **không đổi** cài đặt updateWhenOffscreen hiện tại của skins. Nếu thật sự cần skinned mesh biến dạng ngoài camera, kiểm tra lại renderer riêng.
- **CosmeticCrowd:** thử `CullUpdateTransforms` và đặt các skin được gán thành không update offscreen.
- **FreezeWhenInvisible:** thử `CullCompletely` cho đối tượng **hoàn toàn cosmetic**, không phụ thuộc clip event, root motion hay pose ngoài camera.

**Đây là cấu hình ban đầu, không phải tự động tối ưu theo khoảng cách.** Animator culling dựa vào visibility của các renderer liên quan. Vì thế tiếp tục đo trên camera/game build thật.

### 7.3. Cấu hình scene

1. Tạo scene 3D `AnimationOptimizationLab` và một prefab NPC có Animator + SkinnedMeshRenderer.
2. Đặt một Hero trước camera, tạo nhóm khoảng 30 NPC cùng prefab dọc một khu vực có thể quay camera ra khỏi đó.
3. Dùng các clip Idle/Walk hợp lệ; Animator Controller đơn giản là đủ cho thí nghiệm. Không cần AI phức tạp.
4. Trên Hero đặt `GameplayCritical`. Trên NPC chỉ phục vụ trang trí đặt `CosmeticCrowd`.
5. Để kiểm chứng tác động, làm thêm một lượt thử khi tất cả NPC ở `AlwaysAnimate`, sau đó một lượt với `CullUpdateTransforms`.
6. Quay camera khỏi nhóm NPC, giữ nguyên vị trí các nhân vật và so sánh Profiler **CPU Animation**, GPU và thời gian frame. Đảo lại camera hướng về đám đông để kiểm tra pose khi hiện lại.
7. Thử `FreezeWhenInvisible` **chỉ cho nhóm cosmetic**, quan sát việc clip có thể ngừng cập nhật khi ngoài camera; kiểm tra nhân vật có bị pop hoặc chạy sai nhịp khi hiện lại không.
8. Lưu scene/prefab nếu muốn giữ cấu hình thí nghiệm; không chỉnh asset dùng chung của game thật khi chưa đánh giá tác động.

**Không so sánh FPS của hai lượt thử có số NPC hoặc vị trí camera khác nhau.** Nếu muốn đo lặp chính xác, hãy dùng một camera path cố định hoặc script quay camera có điều khiển, ghi lại Profiler capture và kết quả theo từng cấu hình.

## 8. Thực hành nâng cao: giảm công việc cosmetic theo khoảng cách

Built-in Animator culling dựa vào renderer visibility. Tuy nhiên, một NPC có thể **vẫn nhìn thấy nhưng ở xa**, và bạn chỉ cần animation pose cơ bản, không cần một script phụ tính chuyển động tai, tóc hoặc vật trang trí.

Có thể dùng **`CullingGroup`** với nhiều bounding sphere trong **một manager** để phát hiện đối tượng ở gần và nằm trong vùng nhìn của camera. Manager dưới đây chỉ bật/tắt **một MonoBehaviour cosmetic độc lập** trên mỗi nhân vật — **không tự tắt Animator hoặc gameplay**.

### 8.1. Script `CrowdCosmeticBudget.cs`

```csharp
using System;
using UnityEngine;

public sealed class CrowdCosmeticBudget : MonoBehaviour
{
    [Serializable]
    public sealed class ActorEntry
    {
        public Transform root;
        public MonoBehaviour cosmeticOnly;
        [Min(0.1f)] public float boundingRadius = 1.5f;
    }

    [SerializeField] private Camera gameplayCamera;
    [SerializeField, Min(0.1f)]
    private float fullDetailDistance = 18f;
    [SerializeField] private ActorEntry[] actors;

    private BoundingSphere[] spheres;
    private CullingGroup group;

    private void OnEnable()
    {
        if (gameplayCamera == null || actors == null)
        {
            Debug.LogError(
                "Thiếu camera hoặc danh sách Crowd actors.",
                this
            );
            enabled = false;
            return;
        }

        spheres = new BoundingSphere[actors.Length];

        for (int i = 0; i < actors.Length; i++)
        {
            ActorEntry actor = actors[i];

            Vector3 center = actor != null && actor.root != null
                ? actor.root.position
                : Vector3.zero;

            float radius = actor != null
                ? Mathf.Max(0.1f, actor.boundingRadius)
                : 0.1f;

            spheres[i] = new BoundingSphere(center, radius);

            // Chờ lần culling đầu tiên trước khi bật cosmetic.
            if (actor != null && actor.cosmeticOnly != null)
            {
                actor.cosmeticOnly.enabled = false;
            }
        }

        group = new CullingGroup();
        group.targetCamera = gameplayCamera;
        group.SetBoundingSpheres(spheres);
        group.SetBoundingSphereCount(spheres.Length);
        group.SetBoundingDistances(
            new float[] { fullDetailDistance }
        );
        group.SetDistanceReferencePoint(
            gameplayCamera.transform
        );
    }

    private void LateUpdate()
    {
        if (group == null)
        {
            return;
        }

        for (int i = 0; i < actors.Length; i++)
        {
            ActorEntry actor = actors[i];

            if (actor == null || actor.root == null)
            {
                continue;
            }

            // BoundingSphere được cập nhật theo vị trí actor.
            BoundingSphere sphere = spheres[i];
            sphere.position = actor.root.position;
            spheres[i] = sphere;

            if (actor.cosmeticOnly == null)
            {
                continue;
            }

            // Band 0 là phía gần theo ngưỡng distance đã đặt.
            bool runCosmetic =
                group.IsVisible(i) &&
                group.GetDistance(i) == 0;

            if (actor.cosmeticOnly.enabled != runCosmetic)
            {
                actor.cosmeticOnly.enabled = runCosmetic;
            }
        }
    }

    private void OnDisable()
    {
        if (group != null)
        {
            group.Dispose();
            group = null;
        }

        if (actors == null)
        {
            return;
        }

        foreach (ActorEntry actor in actors)
        {
            if (actor != null && actor.cosmeticOnly != null)
            {
                actor.cosmeticOnly.enabled = false;
            }
        }
    }
}
```

Trong ví dụ, `cosmeticOnly` là **script phụ không quan trọng**, chẳng hạn một `MonoBehaviour` tự làm nhấp nhô phụ kiện trang trí; nó **không được** là controller AI, tính hitbox, timer tấn công, motor hay Animator đang sở hữu chuyển động. Nếu bạn sử dụng **Animation Rigging package**, đừng giả định chỉ tắt một component là chắc chắn dừng mọi constraint trong animation graph; hãy đo, và dùng API/rig weight phù hợp với phiên bản package.

### 8.2. Thử manager

1. Tạo Empty GameObject `CrowdBudget`, gắn `CrowdCosmeticBudget`.
2. Gán **Gameplay Camera** là camera đang render gameplay, không dùng Scene Camera.
3. Đặt `Full Detail Distance = 18` world units, điều chỉnh theo tỷ lệ scene.
4. Tăng kích thước `Actors` tương ứng số NPC. Với mỗi entry, kéo **root** NPC vào `Root`, kéo một script cosmetic thực sự tùy chọn vào `Cosmetic Only`, đặt radius đủ bao phủ NPC.
5. Khi Play, đi gần/xa và quay camera. Script cosmetic chỉ được bật khi sphere thuộc band gần và được CullingGroup coi là visible.
6. Kiểm tra lại khi NPC đi qua rìa camera, chuyển scene và xóa NPC. Nếu các NPC được spawn/Destroy động, manager mẫu dùng **mảng cố định** không tự cập nhật; hệ thống thật cần thêm/xóa entry an toàn và quản lý phạm vi culling phù hợp.

Một số giới hạn cần nắm:

- `CullingGroup` báo trạng thái culling theo hệ thống của camera/engine, **không phải một phép kiểm tra mọi trường hợp che khuất hay hitbox gameplay**.
- Kết quả có thể phản ánh dữ liệu cập nhật ở nhịp culling, không bảo đảm ngay tức khắc sau khi thay Transform trong cùng dòng lệnh.
- Manager vẫn cập nhật vị trí sphere và kiểm tra nhiều entry trong `LateUpdate`; với hàng nghìn NPC, cần đo chi phí manager, cân nhắc sự kiện `onStateChanged`, chia nhóm hoặc giảm tần suất cập nhật sphere phù hợp.
- `fullDetailDistance` không phải đơn vị “màn hình pixel”; nó là khoảng cách world theo reference point.
- Nếu camera được thay hoặc NPC root bị Destroy, phải cập nhật các reference/entry và tránh giữ các đối tượng rác.
- **LODGroup**, Animator culling và cosmetic budget hoạt động ở **ba tầng khác nhau**. Có thể dùng phối hợp, nhưng mỗi tầng cần có mục tiêu đo độc lập.

## 9. An toàn gameplay khi nhân vật không nhìn thấy

Một câu hỏi quan trọng khi áp dụng culling: *Nếu Animator ngừng hoặc bớt cập nhật, điều gì trong game vẫn phải xảy ra?*

| Hành vi | Nên thuộc hệ thống nào? | Lý do |
| --- | --- | --- |
| Enemy mất 10 HP khi bị bắn ngoài camera | Health/combat runtime | Không được phụ thuộc animation đang hiển thị. |
| Cooldown của kỹ năng | Gameplay timer/state machine | Phải tiếp tục theo thời gian gameplay hoặc policy đã định. |
| Enemy đi tuần theo đường | AI/motor/NavMeshAgent hoặc hệ thống movement phù hợp | Không để pose bị cull làm mất vị trí gameplay. |
| Hitbox đánh kiếm có thời điểm mở | Combat state/timeline có đồng hồ rõ | Nếu dùng Animation Event, phải bảo đảm không bị cull hoặc có nguồn gameplay đáng tin. |
| Âm thanh bước chân ngoài tầm nghe | Audio/visibility policy | Có thể bỏ hoặc giảm cập nhật khi không nghe thấy. |
| Xoay đầu nhìn camera từ xa | Cosmetic rig/IK | Có thể tắt khi không cần hiển thị. |
| Bone làm điểm gắn projectile gameplay | Motor/Animator policy phù hợp | Nếu bone Transform cần đúng khi offscreen, không dùng culling làm nó ngừng cập nhật mà không có thay thế. |

### 9.1. Không lấy Animation Event làm nguồn thời gian duy nhất

Ví dụ một enemy dùng Animation Event ở frame 20 để gây sát thương. Nếu NPC ở ngoài tầm nhìn và Animator bị `CullCompletely`, event có thể không xảy ra như bạn dự định; nếu nhân vật trở lại, việc kích hoạt hành vi cần được quyết định từ **trạng thái gameplay**, không từ việc clip có phát đủ frame hay không.

Thiết kế đáng tin hơn:

- AI bắt đầu một đòn đánh tại thời điểm `t0`, lưu trạng thái/timer đòn đánh.
- Combat quyết định lúc nào gây sát thương theo cửa sổ thời gian và điều kiện va chạm, độc lập với renderer.
- Animator đọc trạng thái đó để phát clip; Animation Event có thể dùng cho âm thanh/VFX không bắt buộc.
- Khi animation bị cull và hiện lại, hệ thống đồng bộ pose theo trạng thái gameplay hiện hành.

Không nhất thiết phải bỏ toàn bộ Animation Events. Chỉ tránh biến chúng thành **điểm duy nhất bảo đảm hành vi quan trọng** khi bạn chủ động bỏ cập nhật animation ngoài camera.

### 9.2. Root motion và networking

Nếu vị trí nhân vật được quyết định bởi root motion, việc ngừng cập nhật animation ngoài camera có thể làm vị trí gameplay lệch. Với game multiplayer/server-authoritative, càng không được quyết định gameplay bằng **camera visibility của máy client**. Mỗi client có camera khác nhau; hành vi server phải nhất quán.

Có thể dùng Animator/visual LOD trên client để giảm chi phí nhưng giữ state gameplay, mạng và vị trí nhân vật độc lập. Với các hành động đặc biệt cần root motion, đặt quy tắc chuyển ownership rõ ràng và kiểm thử cả trường hợp nhân vật trở lại tầm nhìn giữa clip.

## 10. Quy trình đo và so sánh trong scene thực hành

### 10.1. Các lượt thử

| Lượt | Cấu hình | Điều muốn xác định |
| --- | --- | --- |
| **A — Baseline** | Tất cả NPC `AlwaysAnimate`, mesh/rig gốc | CPU/GPU và FPS ban đầu. |
| **B — Culling** | Cosmetic NPC dùng `CullUpdateTransforms` | Chi phí khi camera quay đi có giảm không? |
| **C — Freeze** | Chỉ NPC thực sự cosmetic dùng `CullCompletely` | Được thêm lợi ích gì, có pop/sai trạng thái không? |
| **D — Mesh LOD** | Dùng `LODGroup` và mesh LOD1 ít vertex | GPU/skinning thay đổi bao nhiêu khi nhìn xa? |
| **E — Rig/cosmetic** | Tắt visual-only IK/logic ở xa; bản rig giảm xương nếu có | CPU animation/IK có giảm không? |
| **F — Kết hợp** | Các bước đã chứng minh có ích ở B–E | Mức cải thiện tổng và chất lượng có chấp nhận được không? |

Điều kiện đo phải giữ **cùng số NPC, hành vi, ánh sáng, resolution và camera path**. Nếu đổi từ 30 NPC sang 10 NPC thì kết quả không còn là so sánh cùng tải.

### 10.2. Ghi nhận kết quả

Dùng bảng đo (không tự điền bằng giả định):

| Thông số | Baseline | Culling | LOD | Kết hợp |
| --- | --- | --- | --- | --- |
| CPU frame time (ms) | Đo | Đo | Đo | Đo |
| Animation-related CPU time (ms) | Đo | Đo | Đo | Đo |
| GPU frame time (ms) | Đo | Đo | Đo | Đo |
| Số SkinnedMeshRenderer visible | Đo | Đo | Đo | Đo |
| Số NPC active/cùng hoạt ảnh | Đo | Đo | Đo | Đo |
| Lỗi pose/silhouette/transition | Quan sát | Quan sát | Quan sát | Quan sát |

Không cần ép mọi phép tối ưu đều “tốt”: nếu Culling giảm CPU không đáng kể vì camera luôn nhìn thấy NPC, nhưng làm NPC ngừng đúng nhịp, hãy bỏ tối ưu đó hoặc giới hạn phạm vi. Nếu rig đơn giản làm méo khuỷu tay ở gần camera, chỉ dùng nó cho NPC phụ hoặc LOD xa phù hợp.

### 10.3. Đo trên thiết bị đích

- **Mobile:** chú ý skinning, CPU/GPU thermal throttling, bộ nhớ và hiệu năng sau vài phút chơi.
- **PC/console:** có thể CPU Animator là nút cổ chai ở cảnh đông, hoặc GPU shader/shadow là giới hạn; phải xác định bằng Profiler.
- **VR/high refresh:** ngân sách frame chặt, culling/LOD cần kiểm tra pop và chuyển động đầu.
- **Build khác Editor:** Scene view, Gizmos và Editor overhead có thể khiến kết quả Editor không đại diện.

Sử dụng **Development Build + Autoconnect Profiler** hoặc workflow profiling tương đương khi phù hợp; sau khi tối ưu cần thử cả bản build phát hành để loại trừ ảnh hưởng của profiling và debug.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| FPS không tăng sau khi dùng LOD1 | CPU Animator/IK hoặc gameplay là nút cổ chai; LOD chỉ giảm vertex/draw. | Đọc CPU/GPU Profiler, xác định chi phí thực. |
| NPC ngoài camera vẫn dùng CPU | `AlwaysAnimate`, nhiều Renderer còn được coi visible hoặc có system khác tính toán. | Kiểm tra Animator culling, renderer/bounds/shadow, Scene view và build. |
| Vũ khí rơi khỏi tay sau Optimize Game Objects | Bone cần gắn socket không được expose. | Dùng Expose Transforms, kiểm tra prefab/IK/attachment. |
| Mesh biến mất ở rìa màn hình | Bounds quá nhỏ so với pose. | Kiểm tra `SkinnedMeshRenderer.localBounds` và pose rộng nhất. |
| NPC hiện lại bị pop hoặc đổi pose đột ngột | Dùng `CullCompletely` cho object không phù hợp, hoặc state bị reset. | So sánh `CullUpdateTransforms`/`AlwaysAnimate`, đồng bộ animation state. |
| Enemy không gây sát thương ngoài camera | Gameplay phụ thuộc Animation Event/Animator bị cull. | Tách combat timer/hitbox hoặc giữ Animator được update khi cần. |
| Root motion ngoài camera bị sai quỹ đạo | Root phụ thuộc Animator bị ngừng cập nhật. | Đổi ownership movement hoặc giữ Animator AlwaysAnimate cho trạng thái cần thiết. |
| IK còn đắt ở xa | Script phụ vẫn chạy, rig constraint còn được đánh giá hoặc budget manager chưa áp. | Kiểm tra visual-only component, package rig và Profiler marker. |
| Giảm xương làm khuôn mặt/tay méo | Bone/influence cần thiết bị bỏ, skin weights sai. | So sánh pose ở các animation cực trị; giới hạn rig thấp cho LOD xa. |
| `CullingGroup` không bật cosmetic đúng lúc | Bounding sphere quá nhỏ/sai vị trí, targetCamera sai hoặc dữ liệu culling chưa cập nhật. | Kiểm tra radius, camera, nhóm entry và thời điểm callback/update. |
| Tắt cosmetic làm hỏng gameplay | Đã gán nhầm AI/motor/IK gameplay vào field visual-only. | Tách trách nhiệm; chỉ disable script hiệu ứng không bắt buộc. |
| Chỉ số tốt trong Editor nhưng bản build chậm | Editor/GPU/thermal/quality settings khác platform. | Profile đúng build và thiết bị đích, cùng cảnh thử. |

## 12. Bài tập tự luyện

### Bài 1 — Chọn culling mode

Bạn có ba nhóm đối tượng:

- A. Nhân vật chính có socket xương tay để gắn đèn gameplay và phải giữ vị trí ngay khi ngoài camera.
- B. NPC đi lại trong chợ; di chuyển do motor độc lập với Animator, animation chỉ phục vụ hình ảnh.
- C. Hình nộm trang trí xa, không có gameplay, có thể đóng băng khi không nhìn thấy.

**Hỏi:** chọn culling mode thử nghiệm cho từng nhóm và nêu rủi ro phải kiểm tra.

### Bài 2 — Tính chất của LOD

Một NPC có mesh LOD0 gồm 20.000 vertex, LOD1 gồm 5.000 vertex, nhưng hai mức cùng dùng một skeleton 90 xương và một Animator. Sau khi chuyển LOD1, khoản chi phí nào có khả năng giảm, khoản nào không tự giảm? Vì sao không thể kết luận “số xương giảm 75%”?

### Bài 3 — Optimize Game Objects

Sau khi bật Optimize Game Objects cho nhân vật Humanoid, script gắn thanh kiếm vào `RightHand` qua `transform.Find` không còn tìm được Transform. Hãy nêu nguyên nhân có thể và giải pháp không cần tắt toàn bộ tối ưu.

### Bài 4 — Lỗi gameplay ngoài tầm nhìn

Một NPC tấn công sau 0,6 giây bằng Animation Event. Khi NPC ngoài camera, bạn chuyển sang `CullCompletely` và thử thấy player không bị trừ HP. Tại sao đây là vấn đề kiến trúc hơn là lỗi “Animation Event không hoạt động”? Hãy đề xuất cách phân chia gameplay timer, hitbox và animation.

### Bài 5 — Lập kế hoạch profiling

Bạn có 40 NPC, FPS chỉ còn 45 trên điện thoại mục tiêu. Hãy đề xuất thứ tự đo và ít nhất **ba** lượt thử giúp phân biệt nút cổ chai ở Animator evaluation, skinning hay rendering. Không đưa ra kết luận trước khi có CPU/GPU frame time.

### Gợi ý tự đối chiếu

**Bài 1:** A thử `AlwaysAnimate`; B thử `CullUpdateTransforms`; C có thể thử `CullCompletely`. B cần kiểm tra trạng thái clip/pose khi hiện lại; A cần bảo đảm bone socket vẫn được cập nhật; C không được chứa logic nhiệm vụ hoặc timer quan trọng.

**Bài 2:** LOD1 giảm số vertex cần biến dạng/vẽ và có thể cải thiện GPU hoặc skinning. Số bone Transform/Animator trong rig **không tự giảm** chỉ vì mesh LOD ít vertex hơn; cần quy trình rig/animation LOD riêng nếu muốn giảm số xương phải cập nhật.

**Bài 3:** Optimize Game Objects có thể ẩn/bỏ việc tạo GameObject Transform cho bone không được expose. Dùng **Expose Transforms** trong Model Importer cho bone cần làm socket, hoặc thiết kế reference phù hợp; kiểm tra lại prefab sau import.

**Bài 4:** Animation Event bị phụ thuộc vào việc clip được đánh giá, nên không được là đồng hồ duy nhất cho sát thương quan trọng nếu bạn cho phép cull clip. Đưa cửa sổ tấn công và damage vào combat state/timer độc lập; Animator chỉ biểu diễn động tác và các hiệu ứng không bắt buộc.

**Bài 5:** Profile CPU/GPU trên thiết bị; thử baseline `AlwaysAnimate`, culling khi camera quay đi, mesh LOD khi NPC ở xa, và tắt visual-only IK để xem chi phí thay đổi. Giữ số NPC/camera path giống nhau; đo ms và kiểm tra pop/pose.

## 13. Checklist hoàn thành

- [ ] Đã phân biệt chi phí **Animator**, **bone/IK**, **skinning** và **GPU render**.
- [ ] Có số liệu **Profiler trước và sau** trong điều kiện so sánh được; không chỉ dựa FPS trong Editor.
- [ ] Chọn `Animator.cullingMode` theo vai trò gameplay, không mặc định freeze tất cả NPC.
- [ ] Đã kiểm tra `SkinnedMeshRenderer.updateWhenOffscreen`, bounds và visibility/shadow.
- [ ] Rà soát bone/helper/constraint thực sự cần; hiểu giới hạn của Optimize Game Objects và Expose Transforms.
- [ ] Biết LODGroup chỉ giảm render detail; muốn giảm rig evaluation phải có biện pháp riêng.
- [ ] Đã đánh giá skin weights, vertex count, Animation Controller layer, clip và cosmetic IK theo chi phí thực.
- [ ] Đã thử NPC ẩn khỏi camera rồi xuất hiện lại, kiểm tra pose, root motion và animation state.
- [ ] HP, cooldown, AI, hitbox và sự kiện nhiệm vụ không phụ thuộc clip bị cull nếu chúng phải tiếp tục ngoài camera.
- [ ] Script cosmetic theo CullingGroup chỉ kiểm soát **visual-only** components, dọn group đúng vòng đời.
- [ ] Đã thử trên prefab/scene thật, kiểm tra mất socket/bone sau reimport và đo trên thiết bị đích.
- [ ] Chấp nhận hoặc loại bỏ tối ưu dựa trên **chất lượng nhìn thấy được + cải thiện đo được**, không dựa vào một con số xương cố định.

**Kết luận:** tối ưu animation hiệu quả bắt đầu bằng đo đúng nơi tiêu thụ thời gian, sau đó giảm công việc rig và skinning thực sự cần thiết. `Animator.cullingMode`, bounds/skinned renderer, LOD và quản lý cosmetic theo tầm nhìn là các công cụ bổ trợ nhau, không hoán đổi cho nhau. Khi gameplay được tách khỏi việc clip có đang được đánh giá hay không, nhiều nhân vật có thể giảm chi phí ngoài camera mà vẫn giữ hành vi ổn định — nền tảng quan trọng để phát hành game Unity với scene đông NPC và hiệu năng đáng tin trên thiết bị đích.
