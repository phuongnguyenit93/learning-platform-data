# Import clip, rig và cấu hình humanoid hoặc generic

> **Chương:** Animation  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **model**, **skeleton/rig**, **Animation Clip**, **Avatar**, **Animator** và **Animator Controller** trong pipeline nhân vật 3D của Unity.
2. Nhập mô hình và animation từ FBX hoặc nguồn tương thích; xác định các tùy chọn quan trọng trong thẻ **Model**, **Rig**, **Animation** của Import Settings.
3. Chọn **Humanoid** khi cần nhân vật hai chân có bộ xương người hợp lệ và **retargeting**; chọn **Generic** cho cấu trúc xương riêng như quái vật, máy móc hoặc mô hình không cần retarget kiểu người.
4. Cấu hình Avatar humanoid, kiểm tra ánh xạ bone, T-pose và khắc phục clip bị méo, sai hướng hoặc thiếu chuyển động.
5. Cắt clip, đặt tên, bật loop phù hợp, kiểm tra root motion và gắn clip vào Animator Controller để thử trong scene.
6. Chẩn đoán sự cố do cấu hình import và xác minh kết quả trên prefab/bản build đích mà không chỉnh sửa trực tiếp tài nguyên nguồn một cách thiếu kiểm soát.

## 1. Pipeline: asset gốc khác đối tượng đang chạy

Giả sử nhóm nhận được một mô hình nhân vật cùng ba chuyển động `Idle`, `Walk`, `Attack` từ công cụ dựng 3D. Unity cần hiểu **bộ xương**, **đường chuyển động của các bone** và **cách tái tạo chuyển động lên nhân vật**. Nhập clip thành công chưa có nghĩa nhân vật tự phát animation trong scene: còn cần cấu hình rig và thành phần phát clip.

```mermaid
flowchart TD
    F[FBX: mesh + skeleton + animation] --> I[Model Importer]
    I --> R[Rig: Humanoid hoặc Generic]
    I --> C[Animation clips]
    R --> A[Avatar / mô tả rig]
    C --> CT[Animator Controller: states + transitions]
    A --> P[GameObject / Prefab nhân vật]
    CT --> P
    P --> N[Animator phát animation trong scene]
```

| Thành phần | Vai trò | Nơi kiểm tra |
| --- | --- | --- |
| **Model/mesh** | Hình học để kết xuất nhân vật; có thể có skin weights gắn vào bone. | FBX và thẻ **Model**. |
| **Skeleton/rig** | Cây bone và bind pose mà mesh/clip dựa vào. | Hierarchy của model, thẻ **Rig**. |
| **Animation Clip** | Dữ liệu chuyển động theo thời gian: keyframes, đường transform/bone, có thể có animation events. | Asset clip lồng trong file nhập, thẻ **Animation**. |
| **Avatar** | Dữ liệu rig mà Animator dùng để diễn giải skeleton; với Humanoid có ánh xạ xương người. | Thẻ Rig/Configure và trường **Avatar** của Animator. |
| **Animator Controller** | State machine phát các clip và chuyển giữa các trạng thái. | Asset `.controller`, cửa sổ Animator. |
| **Animator component** | Điều khiển animation trên **instance** GameObject khi chạy. | Inspector của prefab/scene instance. |

Một clip là dữ liệu chuyển động, **không phải** bản thân GameObject. Hai nhân vật có thể tham chiếu một Animator Controller nhưng vẫn có Animator, Avatar và trạng thái phát riêng trên mỗi instance. Ngược lại, một FBX có thể chứa nhiều clip được cắt ra từ những khoảng frame khác nhau của cùng nguồn.

### Các dạng asset thường gặp

- **FBX có model và animation:** trong Project, mở rộng file để thấy mesh, Avatar, clip con (tùy nội dung và cấu hình import).
- **FBX chỉ chứa animation/skeleton:** nhập clip để dùng với nhân vật đã có, nhưng phải bảo đảm rig tương thích.
- **Clip `.anim` độc lập:** lưu curve/clip dạng Unity; có thể gắn vào Animator Controller khi đường binding và loại rig phù hợp.
- **Sprite animation 2D:** thường sử dụng sprite/frame, Animator và các công cụ 2D tương ứng; không cần chọn Humanoid cho một sprite đơn thuần.

## 2. Khi nào chọn Humanoid, Generic hay loại khác?

Trong **Rig > Animation Type**, những lựa chọn thường gặp là **None**, **Legacy**, **Generic**, **Humanoid**. Giao diện cụ thể và tùy chọn có thể khác nhau giữa phiên bản Unity.

| Animation Type | Dùng cho | Điểm mạnh | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Humanoid** | Nhân vật hai chân có bộ xương người hợp lệ. | Unity ánh xạ skeleton sang cấu trúc người; hỗ trợ **retargeting** animation giữa các nhân vật Humanoid. | Phải có bone cần thiết, mapping và pose hợp lệ; không phù hợp mọi sinh vật. |
| **Generic** | Sinh vật bốn chân, máy móc, rig tùy biến, hoặc nhân vật người không cần retarget Humanoid. | Giữ hoạt ảnh theo hierarchy và transform gốc; linh hoạt với rig bất kỳ. | Không có retargeting humanoid tự động giữa skeleton khác nhau. |
| **Legacy** | Dự án/hệ animation cũ cần `Animation` component và clip legacy. | Giữ tính tương thích với pipeline cũ. | Không phải lựa chọn mặc định cho dự án mới dùng Animator/Mecanim. |
| **None** | Model không cần setup rig animation, ví dụ đạo cụ tĩnh. | Không cấu hình rig không cần thiết. | Không giải quyết nhu cầu animation skeleton. |

**Quy tắc lựa chọn:** một con robot hình người vẫn có thể dùng Humanoid **nếu** skeleton có cấu trúc nhân dạng đáp ứng yêu cầu. Một nhân vật người cũng có thể dùng Generic nếu dự án muốn chạy đúng các clip trên một rig cố định và không cần chuyển động kiểu Humanoid. Quyết định dựa trên **cấu trúc skeleton và yêu cầu tái sử dụng clip**, không chỉ tên file hay hình dáng bên ngoài.

### Vì sao retargeting quan trọng?

Với Humanoid, Unity thông qua Avatar của mỗi nhân vật để diễn giải các chuyển động cơ thể theo mô hình người. Nhờ đó một clip đi bộ phù hợp có thể được **retarget** lên nhiều nhân vật Humanoid với tỉ lệ/xương khác nhau, miễn là Avatar của từng nhân vật được thiết lập hợp lệ. Kết quả vẫn cần kiểm tra trực quan vì tỉ lệ tay/chân, tư thế gốc và skinning có thể khiến bàn tay xuyên thân hoặc chân trượt.

Với Generic, clip thường phụ thuộc vào **đường dẫn và tên Transform/bone** trong hierarchy được animate. Đưa clip của rig A sang rig B có cấu trúc khác không tự được Unity biến đổi theo mô hình Humanoid. Nếu dùng chung clip Generic, hãy kiểm tra skeleton, hierarchy, hướng root và những đường binding tương thích.

## 3. Chuẩn bị nguồn trước khi import

Trước khi kéo FBX vào Project, thống nhất với người làm 3D:

1. **Đơn vị và trục:** model hướng về đâu, trục nào là Up, scale xuất ra bao nhiêu. Kiểm tra sau khi import bằng thước đo/kích thước trong scene.
2. **Skeleton ổn định:** bone và tên bone có hợp lý, bind pose đúng, không thiếu phần thiết yếu khi dự định dùng Humanoid.
3. **Skin weights:** mesh được gắn đúng bone, không có vertex bị ảnh hưởng bất thường gây kéo giãn.
4. **Clip rõ khoảng thời gian:** biết frame bắt đầu/kết thúc của Idle, Walk, Attack, tốc độ khung hình nguồn và chuyển động nào có translation của root.
5. **Tư thế tham chiếu:** với Humanoid, sẵn sàng một tư thế tương thích T-pose để Unity lập ánh xạ Avatar tốt.
6. **Tên tài nguyên và phiên bản:** giữ nguyên file nguồn trong hệ quản lý phiên bản; khi cập nhật FBX, tránh đổi hierarchy/bone tùy tiện vì có thể phá curve binding hoặc Avatar.

Trong Unity, kéo FBX vào `Assets/Art/Characters/...` hoặc thư mục thích hợp. Chọn **FBX asset trong Project** để mở **Import Settings**; đừng nhầm Inspector của một **prefab instance trong Hierarchy** với các tùy chọn import của file nguồn.

### Ba thẻ Import Settings cần phân biệt

| Thẻ | Nội dung thường cần xem | Ví dụ lỗi |
| --- | --- | --- |
| **Model** | Scale Factor, trục/hướng model, mesh, normals, tối ưu dữ liệu hình học. | Nhân vật cao gấp 100 lần hoặc hướng sai. |
| **Rig** | Animation Type, Avatar Definition, Configure Avatar, Root node cho Generic. | Clip không áp lên xương hoặc Humanoid invalid. |
| **Animation** | Import Animation, clip names/ranges, loop, các tùy chọn root transform, nén clip và event (nếu phù hợp). | Walk không loop, Attack bị cắt mất frame cuối. |

Sau khi chỉnh tùy chọn import, dùng **Apply** để Unity reimport. Việc đổi `Animation Type` hoặc clip settings có thể làm kết quả trên prefab/Controller thay đổi; cần xem lại animation trong scene và những asset đang tham chiếu.

## 4. Import và cấu hình rig Humanoid

**Tình huống:** FBX `Hero.fbx` có skeleton người hai chân cùng clip Idle/Walk. Mục tiêu là tạo Avatar hợp lệ và sau đó dùng lại clip Walk cho một nhân vật humanoid khác.

### Các bước trong Editor

1. Chọn `Hero.fbx` ở **Project** → mở thẻ **Rig**.
2. Đặt **Animation Type = Humanoid**.
3. Ở **Avatar Definition**, chọn **Create From This Model** nếu đây là nhân vật có skeleton đầy đủ dùng làm nguồn Avatar.
4. Nhấn **Apply**; kiểm tra trạng thái Avatar. Nếu Importer cung cấp nút **Configure**, mở cửa sổ cấu hình Avatar.
5. Trong phần **Mapping**, xác nhận các bone cơ thể được nhận đúng: hông, cột sống, đầu, cánh tay, chân và những xương bắt buộc theo skeleton Humanoid. Dấu hiệu báo không hợp lệ cần được xử lý trước khi tiếp tục.
6. Kiểm tra **T-pose** / **Enforce T-Pose** theo công cụ của phiên bản Editor. Các khớp xoay lệch hoặc bone bị gán nhầm có thể tạo chuyển động méo khi retarget.
7. Xác nhận/Done để lưu thiết lập, Apply nếu có yêu cầu, sau đó xem **Preview** của clip. Đừng coi Avatar valid là đã chứng minh mọi animation trông đúng.

**T-pose và mapping là dữ liệu thiết kế**, không phải thao tác sửa phép màu. Nếu skeleton thiếu xương bắt buộc, xương tay/chân đảo trái–phải hoặc skinning hỏng từ DCC, nên sửa file nguồn rồi reimport, thay vì cố ép một rig bất hợp lệ vào Humanoid.

### Create From This Model và Copy From Other Avatar

| Avatar Definition | Khi dùng | Điều kiện |
| --- | --- | --- |
| **Create From This Model** | Model nhân vật nguồn có skeleton đủ để xây Avatar riêng. | Phù hợp cho đa số nhân vật Humanoid khác nhau. |
| **Copy From Other Avatar** | Một file dùng **cùng skeleton/rig tương thích** với model đã có Avatar, ví dụ FBX chứa clip riêng từ cùng rig. | Chỉ định đúng **Source Avatar** tương thích; không lấy Avatar bất kỳ làm vật thay thế. |

**Nhầm lẫn thường gặp:** việc Humanoid hỗ trợ **retarget giữa hai nhân vật có Avatar riêng** không đồng nghĩa bạn nên chọn **Copy From Other Avatar** cho mọi model có skeleton khác nhau. Mỗi nhân vật có cấu trúc xương khác thường nên tạo Avatar riêng, sau đó Animator sử dụng clip Humanoid để retarget.

### Xác minh nguồn clip rời

Nếu `Hero_Walk.fbx` chỉ chứa animation, chọn file này → thẻ Rig → đặt **Humanoid** và xác định cách dùng Avatar tương thích với bộ xương/nguồn clip. Với file xuất từ **chính skeleton Hero**, `Copy From Other Avatar` trỏ đến Avatar của `Hero.fbx` có thể phù hợp. Nếu animation được xuất từ một nhân vật khác, cần kiểm tra khả năng tạo Avatar riêng và đường retarget đúng thay vì tùy tiện copy.

## 5. Import và cấu hình rig Generic

**Tình huống:** `SpiderRobot.fbx` có sáu chân cơ khí và animation Crawl/Attack, không tương thích mô hình người chuẩn.

1. Chọn `SpiderRobot.fbx` → **Rig** → đặt **Animation Type = Generic**.
2. Xác định **Avatar Definition** phù hợp; với model nguồn thông thường, tạo từ chính model.
3. Kiểm tra trường **Root Node** của Generic. Chọn Transform/bone đại diện cho gốc chuyển động theo hierarchy của rig (ví dụ `Root` hoặc node gốc xương phù hợp), không tùy tiện chọn một chân hoặc bone trang trí.
4. **Apply** và xem clip trong Animation preview. Kiểm tra model không bị lệch về gốc tọa độ, mất chuyển động root hoặc quay bất thường.
5. Tạo một prefab nhân vật chứa Animator; gắn đúng Avatar/Controller và kiểm tra trên scene instance.

Generic phù hợp với bone tùy biến nhưng **không phải miễn phí ràng buộc hierarchy**. Khi clip Generic điều khiển bone có đường dẫn `Root/Body/LegA`, một model khác không có đúng cấu trúc tương ứng có thể không nhận chuyển động như mong muốn. Giữ cách xuất FBX nhất quán giữa mesh và clip.

### Chọn root node để tránh sai chuyển động

Một hierarchy minh họa:

```text
SpiderRobot
└─ RigRoot
   ├─ Body
   │  ├─ FrontLeg_L
   │  ├─ FrontLeg_R
   │  └─ ...
   └─ MotionRoot
```

Root Node nên phản ánh **gốc thực của bộ xương/chuyển động** theo file nguồn; không có một tên node cố định đúng cho mọi FBX. Khi chọn sai node, animation có thể bị dịch toàn bộ, khiến model đứng yên nhưng các chân chuyển động kỳ lạ hoặc làm root motion không như thiết kế.

## 6. Import Animation Clips và cắt đoạn frame

Trong thẻ **Animation** của FBX, bật **Import Animation** khi asset có chuyển động cần dùng. Với FBX chứa một dải timeline:

| Clip | Start Frame | End Frame | Loop Time | Mục tiêu |
| --- | ---: | ---: | --- | --- |
| `Idle` | 0 | 30 | Bật | Đứng thở, phát lặp. |
| `Walk` | 31 | 60 | Bật | Chu kỳ đi bộ, phát lặp. |
| `Attack` | 61 | 90 | Tắt | Động tác tấn công một lần. |

**Các frame là dữ liệu minh họa**, chỉ đúng khi FBX thực sự có các đoạn tương ứng. Các khoảng start/end trong Importer phải khớp keyframes của nguồn, không phải cứ đặt theo bảng là có animation đúng. Trong nhiều pipeline, animator xuất **mỗi clip thành FBX riêng** và không cần tự cắt timeline.

### Loop Time và Loop Pose

- **Loop Time** yêu cầu clip phát lặp lại khi được dùng đúng trong hệ Animator. Phù hợp Idle, Walk, Run; thường không phù hợp Attack, Death một lần.
- **Loop Pose** (nếu xuất hiện với loại clip/rig đang nhập) giúp giảm chênh lệch tư thế đầu/cuối chu kỳ để nhìn liền mạch hơn; nó không thể biến một chu kỳ tạo dáng kém thành vòng lặp hoàn hảo.
- **Preview** clip trên nhân vật là bước bắt buộc về mặt thực hành: đặt loop đúng vẫn có thể thấy bàn chân giật nếu keyframe đầu/cuối không khớp.

### Clip nhập và bản sao chỉnh sửa

Clip con trong một FBX chịu sự quản lý của **Model Importer**. Bạn thường thay đổi tên, range, loop hoặc tùy chọn import trong thẻ Animation, chứ không nên coi clip nhúng là một asset `.anim` có thể tùy ý sửa từng keyframe như clip tự tạo. Nếu cần chỉnh curves độc lập, hãy sử dụng workflow tạo/nhân bản clip `.anim` phù hợp và kiểm tra kết quả sau reimport nguồn; tránh chỉnh trực tiếp tài nguyên được sinh lại rồi mất thay đổi.

### Nén và chất lượng

Các tùy chọn **Animation Compression**, độ chính xác keyframe và những loại giảm dữ liệu khác phụ thuộc phiên bản Unity, loại rig và Importer. Nén mạnh hơn có thể giảm kích thước dữ liệu nhưng làm tay/chân rung, lệch khớp hoặc mất chuyển động nhỏ. Đánh giá clip thật (đặc biệt animation dài, tay chân và gameplay yêu cầu chính xác) và đo kích thước/CPU/bộ nhớ trên thiết bị đích; không áp cùng một mức nén cho mọi clip.

## 7. Root motion và chuyển động in-place

Một clip đi bộ có thể được thiết kế theo hai kiểu:

- **In-place:** chân tay chuyển động như đang đi nhưng gốc nhân vật **không thực sự tiến về phía trước**. Script gameplay, `Rigidbody` hoặc `CharacterController` quyết định vị trí.
- **Có root motion:** dữ liệu animation chứa thay đổi chuyển vị/định hướng root. Khi **Animator > Apply Root Motion** được bật và cấu hình clip phù hợp, chuyển động root có thể góp phần di chuyển GameObject.

| Cách dùng | Ai quyết định vị trí gameplay? | Cần tránh |
| --- | --- | --- |
| In-place + controller C# | Script chuyển động/vật lý. | Vừa dịch bằng script vừa bật root motion làm nhân vật đi gấp đôi. |
| Root motion | Animator/logic tiêu thụ delta của animation. | Kỳ vọng clip in-place tự tiến về trước chỉ vì bật Apply Root Motion. |
| Root motion kết hợp physics | Bộ điều phối áp dụng delta animation thông qua API phù hợp loại Rigidbody. | Gán Transform ngẫu nhiên mỗi frame rồi mong solver va chạm luôn đúng. |

Ở phần **Animation Import Settings**, một số clip Humanoid có các mục **Root Transform Rotation**, **Root Transform Position (Y)**, **Root Transform Position (XZ)**; tùy chọn **Bake Into Pose** và **Based Upon** ảnh hưởng cách root rotation/position được trích ra hoặc giữ trong pose. Ý nghĩa chính xác còn phụ thuộc loại rig và nguồn clip; hãy xem preview và kiểm tra hành vi trong scene thay vì dùng một tổ hợp tùy chọn như công thức áp dụng cho mọi nhân vật.

Ví dụ: một clip nhảy có chuyển vị Y. Nếu bake toàn bộ Y vào pose hoặc đặt root motion không đúng mục tiêu, GameObject có thể không di chuyển theo chiều cao mong muốn dù nhân vật trong preview vẫn trông như nhảy. Với nhân vật sử dụng `Rigidbody` động, trọng lực/lực nhảy thuộc hệ vật lý; animation nhảy thường đóng vai trò hiển thị trạng thái hơn là tự ý dịch chuyển Transform.

**Không lẫn ba thứ:** hướng chuyển động của clip, vị trí root GameObject và vị trí các bone/mesh được vẽ. Khi thấy nhân vật trượt chân, cần kiểm tra **tốc độ animation so với tốc độ di chuyển thực tế**, không chỉ bật/tắt Apply Root Motion.

## 8. Thử clip trong Animator Controller

Để xác minh pipeline, tạo một Animator Controller nhỏ:

1. Trong Project, tạo `Hero.controller` bằng menu **Create > Animator Controller** tương ứng.
2. Kéo clip `Idle`, `Walk` từ FBX/asset sang cửa sổ **Animator** để tạo hai state; đặt `Idle` làm **Default State**.
3. Trong tab **Parameters** của Controller, thêm `float` tên chính xác **`Speed`**.
4. Tạo transition `Idle → Walk` với điều kiện `Speed > 0.1`, và `Walk → Idle` với `Speed < 0.1`. Nếu muốn phản hồi ngay trong bài thử, điều chỉnh **Has Exit Time** và thời lượng transition cho phù hợp; đừng để một clip dài chặn chuyển state không chủ đích.
5. Kéo model/prefab `Hero` vào scene, gắn `Animator` nếu chưa có; gán `Hero.controller` vào **Controller** và kiểm tra **Avatar** hợp lệ.
6. Nhấn Play; thay tham số `Speed` trong Animator hoặc dùng script ở mục 9. Nếu đúng, Idle lặp khi Speed bằng 0; Walk lặp khi Speed lớn hơn 0.1.

**Rig import và Animator Controller là hai khâu khác nhau.** Clip được import, Avatar hợp lệ nhưng Controller không chứa clip hoặc Animator không có Controller thì nhân vật có thể đứng yên. Tương tự, nếu tên parameter khác chữ hoa/thường so với script, state có thể không đổi.

### Mẫu quy trình phát clip

```mermaid
flowchart LR
    A[Clip từ FBX] --> B[State Idle / Walk]
    C[Tham số Speed] --> D[Transition conditions]
    B --> E[Animator Controller]
    D --> E
    F[Avatar Humanoid hoặc Generic] --> G[Animator trên prefab]
    E --> G
    G --> H[Scene instance phát animation]
```

## 9. Mã C#: chẩn đoán Avatar và thử chuyển Idle/Walk

Tạo file **`ImportedAnimationProbe.cs`**, gắn cùng GameObject với `Animator` trên prefab nhân vật. Gán **Imported Clip** tùy chọn để xem thông tin clip. Trong **Play Mode**, đổi giá trị `Preview Speed` trong Inspector từ 0 sang 1 để thử transition đã tạo ở mục 8.

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class ImportedAnimationProbe : MonoBehaviour
{
    [SerializeField] private Animator animator;
    [SerializeField] private AnimationClip importedClip;
    [SerializeField, Range(0f, 1f)] private float previewSpeed;

    private static readonly int SpeedId = Animator.StringToHash("Speed");

    private void Awake()
    {
        if (animator == null)
            animator = GetComponent<Animator>();
    }

    private void Update()
    {
        // Controller ở mục 8 phải có float parameter "Speed".
        if (animator != null && animator.runtimeAnimatorController != null)
            animator.SetFloat(SpeedId, previewSpeed);
    }

    [ContextMenu("Inspect Imported Animation")]
    private void Inspect()
    {
        if (animator == null)
            animator = GetComponent<Animator>();

        if (animator == null)
        {
            Debug.LogError("Thiếu Animator.", this);
            return;
        }

        Avatar avatar = animator.avatar;
        if (avatar == null)
        {
            Debug.LogWarning(
                "Animator chưa có Avatar. Với nhân vật skeletal rig hãy kiểm tra Rig/Avatar.",
                this);
        }
        else
        {
            Debug.Log(
                $"Avatar valid={avatar.isValid}, humanoid={avatar.isHuman}; " +
                $"Animator isHuman={animator.isHuman}", this);
        }

        if (animator.runtimeAnimatorController == null)
            Debug.LogWarning("Animator chưa có Controller.", this);

        if (importedClip != null)
        {
            Debug.Log(
                $"Clip={importedClip.name}, length={importedClip.length:F2}s, " +
                $"frameRate={importedClip.frameRate:F1}, " +
                $"humanMotion={importedClip.humanMotion}, " +
                $"legacy={importedClip.legacy}", this);
        }
    }
}
```

Script này **không tự sửa import settings** và không thay thế thao tác nhìn Preview. Khi chạy trên nhân vật **Humanoid**, kỳ vọng Avatar hợp lệ và `avatar.isHuman = true`; với **Generic**, Avatar có thể hợp lệ nhưng `avatar.isHuman = false`. Với animation của sprite 2D, một Animator không có Avatar có thể là bình thường; cảnh báo trong ví dụ hướng đến **skeletal 3D**, không nên diễn giải là mọi Animator đều bắt buộc có Avatar.

`importedClip.humanMotion` giúp nhận biết clip có dữ liệu chuyển động humanoid hay không; nó không chứng minh chất lượng retarget. `importedClip.legacy` liên quan hệ clip Legacy và không được đánh đồng với loại Generic. Khi kiểm tra ở Editor, đặt script đúng đối tượng/instance và quan sát Console.

## 10. Thực hành: một nhân vật Humanoid và một rig Generic

**Dữ kiện:** có `Hero.fbx` là nhân vật hai chân hợp lệ với dải clip Idle và Walk; có `SpiderRobot.fbx` là sinh vật cơ khí có clip Crawl. Nếu không có asset phù hợp, hãy dùng tài nguyên mẫu **có quyền sử dụng** của dự án, nhưng vẫn giữ đúng tiêu chí về hai loại rig.

### Phần A — Import Humanoid

1. Chọn `Hero.fbx`, đặt **Animation Type = Humanoid** và **Create From This Model**.
2. **Apply**, mở **Configure Avatar** nếu có; xác nhận bone mapping, pose hợp lệ và trạng thái Avatar valid. Chụp lại hoặc ghi tên bone nào phải sửa nếu còn lỗi.
3. Trong thẻ Animation, tạo/kiểm tra `Idle`, `Walk`, đặt **Loop Time** cho cả hai khi đây là các chu kỳ lặp; không áp dụng frame range minh họa nếu khác nguồn.
4. Tạo Controller `Hero.controller` với hai state Idle/Walk và parameter `Speed`. Gắn Animator/Avatar lên prefab hoặc scene instance.
5. Gắn `ImportedAnimationProbe`; nhấn Play, thử `Preview Speed = 0` và `1`, gọi **Inspect Imported Animation**. Quan sát nhân vật chuyển state và Console.
6. Nếu có một nhân vật humanoid thứ hai với Avatar riêng, thử dùng clip Walk từ Hero lên nhân vật đó qua Animator Controller. Ghi lại kết quả retarget và hiện tượng cần sửa, nếu có.

### Phần B — Import Generic

1. Chọn `SpiderRobot.fbx`, đặt **Generic** và chọn Root Node tương ứng skeleton; **Apply**.
2. Xem clip Crawl, bảo đảm các chân/bone chuyển động đúng theo hierarchy.
3. Tạo `SpiderRobot.controller` có state Crawl mặc định, gắn Animator trên prefab SpiderRobot và thử trong scene.
4. Thay đổi/chọn sai Root Node **trên bản thử** rồi quan sát hiện tượng thay đổi; trả về thiết lập đúng trước khi lưu hoàn chỉnh.
5. Giải thích vì sao **không thể giả định** clip Crawl Generic sẽ dùng đúng trên `Hero` có skeleton khác, dù hai model đều được điều khiển bởi Animator.

### Phần C — Phân biệt clip và di chuyển

1. Cho Hero phát Walk trong khi root GameObject đứng yên. Kiểm tra clip có được xuất theo dạng **in-place** hay có root motion.
2. Kiểm tra **Apply Root Motion** cùng các tùy chọn Root Transform trong Importer. Ghi rõ điều gì chuyển động: root GameObject, bộ xương/mesh hay cả hai.
3. Nếu trò chơi di chuyển nhân vật bằng Rigidbody/CharacterController, xác định **ai là chủ sở hữu chuyển vị** để tránh root motion và script cùng di chuyển hai lần.

### Bảng tự đối chiếu

| Thử nghiệm | Kết quả kỳ vọng | Ghi chú |
| --- | --- | --- |
| Hero Humanoid valid | Avatar được cấu hình hợp lệ, bone mapping đúng. | Valid không tự bảo đảm skinning đẹp. |
| Hero Idle/Walk loop | State Idle/Walk phát và lặp theo cấu hình. | Cần Controller và parameter Speed đúng tên. |
| Dùng clip Humanoid trên nhân vật khác | Có thể retarget nếu cả hai là Humanoid hợp lệ. | Kiểm tra tỉ lệ và tiếp xúc bàn chân. |
| SpiderRobot Generic | Clip Crawl bám đúng bone hierarchy nguồn. | Không có retarget humanoid tự động. |
| Sai Root Node | Có thể gây vị trí/chuyển động root không mong muốn. | Phải so với rig nguồn và preview. |
| Clip Attack không loop | Không tự phát chu kỳ liên tục nếu state/transition tổ chức phù hợp. | Loop Time chỉ là một phần hành vi controller. |
| In-place + gameplay motor | Vị trí root do code/vật lý quản lý. | Tránh chạy đồng thời root motion ngoài ý muốn. |

**Giả định:** các clip thực sự tồn tại trong FBX hoặc asset tương ứng, skeleton không hỏng và các tham chiếu đã được gán. Mỗi thí nghiệm thay đổi cấu hình là **một trường hợp riêng**; trả về thiết lập gốc giữa các lần thử, không cộng dồn lỗi rồi đánh giá sai nguyên nhân.

## 11. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Avatar Humanoid báo invalid. | Thiếu hoặc gán nhầm bone bắt buộc, pose không hợp lệ. | Kiểm tra Rig > Configure, bone mapping/T-pose; sửa file nguồn nếu cần. |
| Tay/chân biến dạng khi phát animation. | Skinning hoặc mapping sai; tỉ lệ cơ thể khác đáng kể. | Xem bind pose, weights, cấu hình Avatar và retarget preview. |
| Clip import nhưng model đứng yên. | Tắt Import Animation, Controller không có state/clip, Animator thiếu Controller/Avatar. | Kiểm tra từng tầng import → clip → controller → instance. |
| Walk giật ở điểm lặp. | Keyframes đầu/cuối không nối liền hoặc Loop Time/Pose chưa phù hợp. | Xem preview, chỉnh animation nguồn, cài đặt loop. |
| Clip Generic không chạy trên model khác. | Đường binding/names/hierarchy bone khác nhau. | Kiểm tra skeleton của clip và model, đừng kỳ vọng Humanoid retarget. |
| Nhân vật trượt chân dù clip đúng. | Tốc độ dịch chuyển motor khác tốc độ bước chân, hoặc root motion cấu hình chưa đúng. | Phân biệt movement in-place với root motion và điều chỉnh tốc độ. |
| Nhân vật dịch chuyển gấp đôi. | Root motion và script cùng sửa vị trí. | Chỉ định một nơi sở hữu chuyển động root. |
| Attack phát liên tục. | Loop Time bật hoặc transition/state machine cho phép quay lại state. | Xem cả clip và Controller transitions. |
| Model xoay/lệch khi vào scene. | Trục xuất FBX, Import Settings hoặc root orientation khác nhau. | Kiểm tra Model Scale, hướng trục, Avatar/Root Node và prefab. |
| Bản build chậm khi có nhiều nhân vật. | Nhiều Animator, bone, clip/curve phức tạp hoặc cập nhật object ngoài màn. | Dùng Unity Profiler, kiểm tra animation culling/compression trên thiết bị đích. |

## 12. Kiểm tra hiệu năng và quy trình nhóm

Khi dự án có nhiều prefab nhân vật và clip, quyết định import ảnh hưởng cả hiệu năng lẫn khả năng bảo trì:

- **Chuẩn hóa nguồn:** quy ước tên bone, hướng model, đơn vị, cách xuất clip và tên state để tránh mỗi nhân vật cần một ngoại lệ trong C#.
- **Giảm dữ liệu thừa:** nhập đúng clip cần sử dụng; xem Animation Compression theo phiên bản và kiểm tra sai lệch tư thế trước khi tối ưu cực đoan.
- **Số lượng bone và skinning:** mô hình nhiều xương, mesh phức tạp và nhiều Animator cùng chạy có chi phí CPU/GPU tùy pipeline.
- **Animator Culling Mode:** cân nhắc khi nhân vật ở ngoài khung nhìn, nhưng xác minh những object nào vẫn cần animation/logic dù không được render.
- **Optimize GameObjects:** có thể tối ưu hierarchy animated của rig phù hợp, nhưng bone/Transform cần dùng làm socket (vũ khí, hiệu ứng, IK) phải được xử lý/expose theo workflow tương ứng. Không bật tùy chọn rồi mặc định tất cả đường dẫn Transform vẫn tồn tại như trước.
- **Thay đổi asset nguồn:** khi reimport FBX, kiểm tra clip ranges, bone mapping, Avatar và prefab overrides; tránh âm thầm thay rig làm hỏng các scene khác.
- **Bản build đích:** đo frame time, CPU animation, memory và chất lượng chuyển động ở cấu hình nhiều nhân vật thật; kết quả Editor không đại diện đầy đủ cho thiết bị di động/console.

### Câu hỏi tự kiểm tra

1. Vì sao `Animation Clip` và `Animator Controller` không phải cùng một loại asset?
2. Khi nào một nhân vật có hình người vẫn nên chọn Generic thay vì Humanoid?
3. `Create From This Model` khác `Copy From Other Avatar` ra sao? Vì sao không copy Avatar tùy tiện?
4. Humanoid retargeting có nghĩa là mọi nhân vật humanoid sẽ có bàn chân không bao giờ trượt không?
5. Vì sao clip Generic cùng tên `Walk` chưa chắc chạy trên rig khác?
6. Loop Time và Loop Pose khác nhau như thế nào?
7. Vì sao clip Walk in-place không tự tiến về phía trước dù Animator đang phát?
8. Khi thấy nhân vật di chuyển hai lần tốc độ, cần kiểm tra những nơi nào đang thay đổi root?
9. Tại sao Avatar valid mà nhân vật vẫn đứng yên?
10. Nên kiểm tra gì sau khi người làm 3D thay skeleton hoặc FPS của FBX nguồn?

**Gợi ý:** (1) Clip chứa đường chuyển động; Controller tổ chức state/transition. (2) Khi rig cố định, không cần humanoid retarget hoặc skeleton không phù hợp. (3) Tạo Avatar riêng từ rig; copy chỉ khi rig nguồn tương thích. (4) Không, còn tỉ lệ cơ thể, animation và root motion. (5) Generic phụ thuộc đường bone/hierarchy. (6) Lặp thời gian phát so với hiệu chỉnh tính liên tục tư thế đầu/cuối. (7) Cần gameplay motor hoặc root motion thực. (8) Animator Apply Root Motion, controller di chuyển/vật lý và clip nguồn. (9) Chưa gán Controller, state hoặc clip phù hợp. (10) Rig/Avatar mapping, clip range, FPS, prefab, retarget và bản build.

## Kết luận

Import animation trong Unity là **một chuỗi quyết định liên kết**: kiểm tra nguồn FBX, chọn loại rig, xây Avatar, nhập và cấu hình clip, rồi gắn Controller cho Animator trên prefab/scene instance. **Humanoid** phù hợp khi có bộ xương người hợp lệ và nhu cầu retarget; **Generic** phù hợp rig riêng và chuyển động phụ thuộc hierarchy. Để animation vận hành đúng, hãy kiểm tra mapping, T-pose, loop, root motion và quyền sở hữu chuyển động của GameObject. Quy trình preview, kiểm thử trong scene và đo hiệu năng trên thiết bị đích giúp nhóm phát triển tái sử dụng clip hiệu quả mà vẫn giữ hình ảnh, vật lý và hành vi nhất quán.
