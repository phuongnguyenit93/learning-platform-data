# Import mô hình, mesh, rig và animation từ công cụ tạo nội dung

## 1. Từ file dựng hình đến nhân vật hoạt động trong Unity

Một nhân vật được dựng trong Blender, Maya hoặc 3ds Max có thể trông đúng trong phần mềm gốc nhưng vào Unity lại bị xoay 90°, to hơn môi trường hàng trăm lần, mất texture, xương không chuyển động hoặc hoạt ảnh đi bộ khiến GameObject trượt xa ngoài ý muốn. Những lỗi đó đến từ nhiều tầng khác nhau: **dữ liệu nguồn**, **định dạng xuất**, **thiết lập importer**, **rig/Avatar**, **animation clip** và **cách dùng Prefab trong Scene**.

Bài học thuộc phần **Import tài nguyên** của module `GAME_UNITY`. Nó kết nối pipeline nội dung 3D với việc tổ chức Scene, GameObject, Prefab, animation, C#/MonoBehaviour, collider và đo hiệu năng trên thiết bị phát hành.

Sau bài này, người học có thể:

1. Chuẩn bị model, pivot, hệ trục, scale, mesh, UV, skin và animation ở công cụ tạo nội dung số (**DCC – Digital Content Creation**).
2. Import đúng `.fbx` vào Unity, biết các nhóm tùy chọn **Model, Rig, Animation, Materials**.
3. Phân biệt rig **Humanoid** và **Generic**, tạo Avatar và dùng clip trên nhân vật phù hợp.
4. Dựng Prefab gameplay từ model import mà không phá liên kết với tài nguyên gốc.
5. Chẩn đoán lỗi model/pose/material, kiểm tra số liệu và chạy thử trên thiết bị đích.

Ví dụ xuyên suốt: một artist xuất `Guard.fbx` có mesh, skeleton và hai clip `Idle`/`Walk`; game cần dựng Prefab `GuardNPC` với Animator, Collider, script AI và âm thanh bước chân. Ta sẽ giữ riêng **model được import** và **đối tượng gameplay** để có thể thay model mới mà không viết lại logic NPC.

## 2. Sơ đồ pipeline và quyền sở hữu dữ liệu

```mermaid
flowchart TD
    DCC[Blender / Maya / 3ds Max] --> Source[File nguồn: .blend / .ma / .max]
    Source --> Export[Export: FBX + textures / các file clip]
    Export --> Import[Unity Model Importer]
    Import --> Mesh[Mesh, rig, Avatar, AnimationClips]
    Import --> Material[Material + texture mapping]
    Mesh --> Prefab[Prefab/Prefab Variant gameplay]
    Material --> Prefab
    Prefab --> Scene[Scene: Animator, collider, logic C#]
    Scene --> Build[Build thiết bị đích + Profiler]
```

| Tầng | Ai chỉnh sửa chính? | Dữ liệu quan trọng |
| --- | --- | --- |
| **DCC source** | Artist/technical artist | Hình học, bone hierarchy, weights, UV, pose cơ sở, animation. |
| **Export** | Quy ước chung của nhóm | Scale, hệ trục, tên node, phạm vi frame, đối tượng được xuất. |
| **Model Importer** | Technical artist/Unity developer | Unity Scale Factor, normals/tangents, rig type, clip và material mapping. |
| **Prefab gameplay** | Unity developer | Animator Controller, collider, scripts, VFX, AudioSource, thông số gameplay. |
| **Scene và build** | Designer/QA/developer | Vị trí spawn, ánh sáng, tương tác vật lý, reference, hiệu năng. |

Định dạng **FBX** thường được sử dụng cho các model có rig/animation trong Unity. Những định dạng khác như glTF/glb có thể được hỗ trợ bằng package hoặc pipeline import bổ sung, nhưng **không mặc định** rằng mỗi định dạng có cùng bộ tùy chọn như Model Importer của FBX. Khi làm việc theo nhóm, hãy cố định định dạng, phiên bản phần mềm xuất và quy ước tên trước khi sản xuất hàng loạt.

Không nhầm giữa **file DCC nguồn** và **file Unity sử dụng lúc runtime**: Unity biên dịch/nhập dữ liệu thành tài nguyên nội bộ cho bản build. Game không tự mở file `.blend` hoặc FBX từ ổ đĩa của artist khi đang phát hành.

## 3. Chuẩn bị mô hình trong DCC trước khi Export

### 3.1. Scale, đơn vị, hướng mặt trước và pivot

Một nhân vật cao 1,8 m nên có kích thước nhất quán với môi trường game: cửa, cầu thang, Camera và Collider. Unity thường tổ chức thế giới theo hướng **Y lên**, còn hướng mặt trước của model có thể khác tùy DCC và quy ước project. Không nên sửa sai số trục bằng cách thêm những góc xoay ngẫu nhiên lên mọi Prefab sau khi import.

| Việc cần kiểm tra | Thao tác ở DCC | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Đơn vị/scale** | Quy ước `1 Unity unit ≈ 1 m` cho game 3D; kiểm tra đơn vị scene/export | NPC quá lớn/nhỏ, collider và speed không khớp. |
| **Hướng đứng** | Xác nhận trục Up khi export, tư thế model không bị nằm ngang | Model xoay 90° hoặc animation chạy sai trục. |
| **Hướng nhìn** | Chọn forward axis thống nhất với controller/Animator và camera của project | Nhân vật đi lùi hoặc quay 180° so với hướng vận tốc. |
| **Origin/Pivot** | Đặt origin tại chân/điểm điều khiển theo quy ước; với rig cần xác định root thật | Spawn chìm dưới sàn hoặc xoay quanh điểm bất ngờ. |
| **Scale của mesh/skeleton** | Kiểm tra transform chưa áp dụng, parent scale và export settings | Skin biến dạng khi nhân vật quay, animation lệch tỷ lệ. |
| **Tên object/bone** | Dùng tên dễ theo dõi, tránh trùng lẫn giữa các nhân vật | Khó bind phụ kiện, debug animation và viết importer tool. |

Với model **tĩnh** (đá, nhà, đạo cụ), áp scale/rotation về chuẩn trong DCC thường giúp pipeline rõ hơn. Với model **đã rig**, không “Apply Transforms” hoặc chỉnh rest pose tùy ý sau khi skin/animate mà chưa hiểu tác động đến bind pose, xương và clip. Nên sửa ngay trong quy trình rig/export có kiểm tra thay vì chỉnh biến dạng trực tiếp trên một bản FBX đã được dùng nhiều nơi.

### 3.2. Mesh: polygon, normals, UV và subdivision

Một model đẹp trong viewport DCC chưa chắc tối ưu cho realtime:

- **Mesh topology:** mesh gồm vertex, cạnh, tam giác và các submesh. Lượng tam giác, vertex sau khi tách theo UV/hard edge/material và số draw call đều quan trọng cho hiệu năng.
- **Normals:** quyết định hướng bề mặt để chiếu sáng; mặt bị tối hoặc đảo chiều có thể do normal sai, culling hoặc material.
- **Tangents:** quan trọng khi dùng normal map trong shader cần tangent space; Unity có thể import/tính theo lựa chọn trong tab Model.
- **UV cho texture:** bảo đảm tọa độ UV và cách đóng gói texture phù hợp. Mesh không có UV đúng sẽ làm họa tiết giãn/lệch.
- **UV cho lightmap:** có thể cần một bộ UV không chồng lấn cho baking tĩnh. Đây là nhu cầu khác với UV dùng để vẽ albedo/normal map.
- **Triangulation:** GPU render tam giác; nếu bề mặt n-gon bị triangulate khác giữa DCC và importer, biến dạng/silhouette có thể không như dự kiến. Kiểm tra model xuất và quyết định triangulate tại DCC khi cần kết quả kiểm soát chặt.
- **Subdivision/Modifier:** xem exporter có apply/bake modifier hay không; đừng nghĩ tất cả modifier của Blender/Maya được Unity tái tạo như trong DCC.

Đối với đạo cụ game, **LOD**, vật liệu dùng chung và số lượng mesh/submesh có thể ảnh hưởng CPU/GPU mạnh hơn việc giảm một số lượng tam giác nhỏ. Đánh giá bằng Profiler và build, không chỉ dựa vào số polygon thấy ở DCC.

### 3.3. Rig, skin weights và pose cơ sở

Với nhân vật có xương, kiểm tra:

1. Skeleton có một chuỗi root rõ ràng, bone hierarchy ổn định và khớp đặt đúng vị trí giải phẫu.
2. Mesh đã skin với trọng số ảnh hưởng hợp lý; gập khuỷu, gối, vai trong DCC không bị méo.
3. **Rest pose/bind pose** được giữ nhất quán; Humanoid thường cần hiệu chỉnh T-pose khi tạo Avatar.
4. Các **bone phụ** như twist, vũ khí, áo choàng hay mặt có pipeline riêng; không mặc định Humanoid retarget mọi xương thêm vào.
5. Nếu dùng **blend shapes** cho biểu cảm mặt, exporter phải bao gồm dữ liệu đó và Unity importer phải bật nhập blend shapes phù hợp.

Một mesh bị gãy hình khi gập tay **không thể được chữa triệt để** bằng cách đổi Animation Controller nếu nguyên nhân là skin weight sai. Cần phân biệt lỗi hình học, mapping Avatar và animation clip trước khi sửa.

### 3.4. Animation và frame range

Nên đặt tên clip theo hành động và giới hạn frame rõ ràng, ví dụ `Idle` từ frame 1–60, `Walk` từ 61–96. Với 30 FPS, 36 frame tương đương xấp xỉ 1,2 giây (phụ thuộc cách xác định điểm đầu/cuối). Ghi lại frame rate, loop và việc clip **in-place** hay chứa displacement của root.

Một file FBX có thể chứa nhiều clip để Unity chia theo phạm vi frame, hoặc nhóm xuất các file animation riêng từ **cùng skeleton**. Tránh chỉnh tên/hierarchy bone trong file animation riêng: nó có thể làm binding/Avatar không còn tương thích với rig dùng để tạo clip.

## 4. Export FBX từ DCC: checklist ngắn, có kiểm chứng

Giao diện xuất FBX cụ thể giữa Blender/Maya/3ds Max thay đổi theo phiên bản, nhưng quy trình kiểm tra nên thống nhất:

1. Lưu file nguồn có thể chỉnh sửa, rồi **chỉ export những object cần thiết**: mesh, armature/skeleton và animation tương ứng.
2. Chọn hệ trục/đơn vị thống nhất với project; ghi thành preset, không thử ngẫu nhiên Forward/Up cho từng file.
3. Bật dữ liệu skin, bones, UV, normals và blend shapes/shape keys khi cần; giữ keyframes hoặc baking animation phù hợp với cơ chế export.
4. Bỏ camera, light hoặc node điều khiển DCC không cần ở Unity, trừ khi asset thật sự cần chúng.
5. Export tới đường dẫn trung gian có kiểm soát; import một bản mẫu vào Unity và so với DCC trước khi chạy pipeline hàng loạt.
6. Khi xuất lại, giữ **tên file và cấu trúc dữ liệu ổn định** để giảm rủi ro mất prefab/clip references.

**Ví dụ:** nếu `Guard.fbx` đã được dùng trong Prefab, việc đổi thứ tự hierarchy/xóa một bone hoặc đổi tên Animation Clip có thể ảnh hưởng Animator, track Timeline, script `Transform.Find` hoặc object attachment. Unity nhận được file mới không đồng nghĩa mọi binding cũ đều đúng.

## 5. Cấu hình Model Importer trong Unity

Kéo `Guard.fbx` vào `Assets/Game/Art/Characters/Guard/`, chọn asset trong **Project** rồi xem các tab trong Inspector. Tên thuộc tính có thể thay đổi theo phiên bản Unity, nhưng các nhóm chức năng quan trọng thường như sau:

| Tab | Việc cần kiểm tra | Dấu hiệu lỗi |
| --- | --- | --- |
| **Model** | Scale Factor/Convert Units, normals, tangents, mesh optimization, import blend shapes, Read/Write, lightmap UV | Model nhỏ/lớn bất thường; mặt đen; normal map sai; mesh mất morph. |
| **Rig** | Animation Type Humanoid/Generic, Avatar Definition, mapping và root | Avatar Invalid, sai khớp tay/chân, root motion lệch. |
| **Animation** | Import Animation, tên/range clip, loop, root transform, event | Clip không có, vòng đi bộ giật, nhân vật dịch ngoài ý muốn. |
| **Materials** | Nguồn material, remap/extract, liên kết texture | Màu tím hồng, thiếu texture, duplicate materials. |

### 5.1. Scale Factor và kiểm tra kích thước

Sau import, kéo model vào Scene và so sánh với một Cube kích thước `(1,1,1)` hoặc thước đo được nhóm thống nhất. Nếu model cao 180 unit trong khi thiết kế là 1,8 unit, cần kiểm tra **đơn vị xuất và model importer** trước khi đưa `localScale = 0.01` lên hàng loạt prefab. Cách sửa ở gốc sẽ tránh độ phức tạp trong collider, camera, vật lý và animation.

**Quy tắc thực hành:** kiểm tra kích thước model cùng collider của nhân vật, hướng forward khi chuyển động và tư thế khi đứng ngay sau import. Đừng chờ tới khi hệ AI/animation/physics đã tích hợp hoàn chỉnh mới sửa scale.

### 5.2. Normals, tangents, topology và Read/Write

- **Import Normals** thường giữ normals DCC khi được xuất đúng; lựa chọn tính lại có thể hữu ích với model normals lỗi, nhưng có thể đổi các đường hard edge cố ý.
- **Tangents** cần phù hợp với cách tạo/đọc normal map và shader. Nếu bề mặt trông lạ, thử vật liệu đơn giản trước khi đổi topology.
- **Mesh Compression** có thể giảm kích thước dữ liệu nhưng làm mất độ chính xác hình học ở một số trường hợp; kiểm tra silhouette, blend shapes và shading trên thiết bị mục tiêu.
- **Read/Write Enabled** chỉ bật khi mã runtime hoặc hệ thống thật sự cần dữ liệu CPU của mesh. Nó có thể khiến bản sao dữ liệu mesh được giữ trong bộ nhớ và tăng chi phí; nhiều model tĩnh chỉ để render không cần quyền đọc/ghi từ C#.
- **Generate Lightmap UVs** hoặc UV2 phù hợp khi model tĩnh phải tham gia bake ánh sáng; không bắt buộc cho mọi nhân vật/skinned mesh.

Không bật toàn bộ lựa chọn importer “cho chắc” trên hàng trăm asset. Mỗi tùy chọn phải gắn với nhu cầu: độ đúng hình ảnh, tính năng gameplay hoặc chi phí CPU/GPU/bộ nhớ đo được.

## 6. Material và texture: vì sao import xong lại mất màu?

FBX có thể chứa thông tin vật liệu và tham chiếu tới texture, nhưng **shader graph và cấu trúc vật liệu của DCC không tự chuyển nguyên vẹn thành shader Unity**. Project dùng Built-in Render Pipeline, URP hay HDRP có shader khác nhau; material được tạo tự động có thể cần remap/chuyển đổi.

### Quy trình sửa material

1. Mở tab **Materials** của model import, xem Unity đang gắn material nào và tên có khớp dữ liệu DCC không.
2. Nếu cần quản lý vật liệu độc lập, dùng cơ chế **Extract Materials** hoặc tạo `Material` asset riêng (tùy phiên bản importer); remap vào đúng các slot của Renderer.
3. Import các texture (albedo/base color, normal, mask/metallic/roughness...), thiết lập **Texture Type** đúng, đặc biệt normal map; với project PBR phải kiểm tra cách đóng gói các kênh map theo shader.
4. Đổi shader theo render pipeline đang dùng (ví dụ shader Lit của URP/HDRP tương ứng), nối các texture tới đúng thuộc tính.
5. Kéo Prefab vào Scene có ánh sáng kiểm tra; so kết quả trong Game View và build mục tiêu.

| Biểu hiện | Nguyên nhân khả dĩ | Xử lý |
| --- | --- | --- |
| Model màu **hồng/tím** | Shader không tồn tại, không hỗ trợ hoặc material không tương thích pipeline | Kiểm tra material/shader và chuyển đổi đúng Built-in/URP/HDRP. |
| Model trắng/xám | Material không gắn texture, texture chưa import/remap | Kiểm tra Renderer material slots, asset path và UV. |
| Normal map lồi/lõm bất thường | Texture import sai Normal Map, cách lưu kênh hoặc tangent | Kiểm tra type, normals/tangents và hướng shader. |
| Nhiều material trùng | Mỗi FBX tự tạo material riêng | Dùng asset material chung và remap có chủ đích. |
| Texture quá mờ ở thiết bị yếu | Max Size, compression/platform override, mipmaps | So cấu hình texture import với chất lượng yêu cầu. |

Texture dùng màu sRGB và texture dữ liệu tuyến tính như normal/mask có cách xử lý khác nhau. Không sử dụng cùng cách import cho mọi texture chỉ để giảm số bước cấu hình.

## 7. Import Rig: Humanoid, Generic và Avatar

### 7.1. Chọn Animation Type đúng

| Kiểu | Phù hợp | Lưu ý |
| --- | --- | --- |
| **Humanoid** | Nhân vật hai tay/hai chân có hệ khớp phù hợp với chuẩn Humanoid | Có retarget clip giữa các rig humanoid thông qua Avatar hợp lệ. |
| **Generic** | Robot không theo cơ thể người, động vật, máy móc, rig riêng | Animation gắn với hierarchy/binding của rig; không tự retarget qua Avatar Humanoid. |
| **Legacy** | Pipeline animation cũ cần duy trì | Không phải lựa chọn mặc định cho Animator/Mecanim của dự án mới. |

Với `Guard.fbx` là nhân vật người:

1. Trong tab **Rig**, chọn **Animation Type = Humanoid** và **Avatar Definition = Create From This Model**.
2. Nhấn **Apply**, xem Avatar hợp lệ. Khi cần, vào **Configure...** để kiểm tra mapping hips, spine, head, tay và chân.
3. Kiểm tra **T-pose** và hướng khớp. Nếu Avatar Invalid, sửa mapping hoặc rig ở DCC rồi import lại, không bỏ qua cảnh báo.
4. Gán Avatar của **Guard** cho Animator trên Guard Prefab, không tự thay bằng Avatar từ skeleton khác.

Với model không đủ cấu trúc Humanoid, chọn Generic theo rig thật. Dùng Humanoid sai mục đích có thể khiến mapping thiếu bone hoặc pose biến dạng.

### 7.2. Khi nào dùng Copy From Other Avatar?

Nếu animation được xuất ở file riêng từ **đúng skeleton của Guard**, ví dụ `Guard_Walk.fbx` chứa bone hierarchy tương thích nhưng không chứa mesh, tab Rig có thể được cấu hình **Copy From Other Avatar** tham chiếu Avatar đã tạo từ `Guard.fbx`.

**Không** dùng Copy From Other Avatar để ép một model khác tỷ lệ hoặc hierarchy dùng Avatar của Guard. Để retarget một clip Humanoid từ nhân vật A sang một nhân vật B khác skeleton, cả hai cần Avatar Humanoid **riêng**, sau đó dùng clip Humanoid trong Controller của B.

### 7.3. Bone weights và blend shapes

Avatar hợp lệ không chứng minh mesh deform đẹp. Nếu tay bị méo khi xoay, mở model trong DCC và kiểm tra weight painting, bone roll/twist. Nếu cần biểu cảm, xác nhận `SkinnedMeshRenderer` có blend shapes và import đã bật dữ liệu đó; giá trị có thể được điều khiển bằng Animator hoặc script, nhưng vẫn phải phù hợp các trạng thái gameplay.

## 8. Import Animation: chia clip, loop và root motion

Trong tab **Animation** của FBX, kiểm tra `Import Animation`, từng clip với tên, phạm vi frame và tùy chọn loop. Một Animator Controller có thể dùng các clip `Idle`, `Walk`, `Run` cho cùng rig.

| Vấn đề | Thuộc tính/phần cần xem | Hướng kiểm tra |
| --- | --- | --- |
| Một FBX có nhiều chuyển động | Tên clip, Start/End frames | Chia đúng range; tránh frame cuối của chuyển động này lọt sang clip khác. |
| Idle/Walk giật ở điểm nối | Loop Time / Loop Pose, keyframe đầu-cuối | So pose đầu và cuối; loop flag không sửa được animation nguồn bị lệch lớn. |
| Nhân vật đi bộ nhưng đứng một chỗ | In-place animation hoặc root displacement bị bake | Motor gameplay phải cấp dịch chuyển nếu dùng in-place. |
| Nhân vật bị di chuyển hai lần | Animator root motion và motor cùng điều khiển Transform | Chọn một owner cho vị trí, đồng bộ với vật lý. |
| Nhân vật nghiêng/đi lùi | Root rotation, model orientation, Avatar pose | Đối chiếu hướng forward và Root Transform Rotation import. |
| Nhảy bị chìm/lơ lửng | Root Transform Position (Y), trọng lực, pose nghỉ | Phân biệt Y của clip với vị trí do motor/physics quyết định. |
| Timeline/Animator không tìm clip | Clip đổi tên hoặc bị gỡ sau khi re-export | Kiểm tra references trong Controller, Timeline và Prefab. |

### Root motion không giống chuyển động của từng bone

Một clip `Walk` có thể làm chân bước tại chỗ (**in-place**) hoặc chứa dịch chuyển của nhân vật theo thời gian (**root motion**). Trong Unity, `Animator.applyRootMotion` quyết định cách Animator xử lý root motion theo cấu hình; cơ chế khi sử dụng `OnAnimatorMove` hay motor riêng cần được thiết kế rõ.

Trong game dùng `CharacterController`, `Rigidbody` hoặc `NavMeshAgent`, nếu hệ vận động đã sở hữu vị trí, clip nên được chuẩn hóa theo chính sách in-place hoặc root motion được đưa qua lớp điều phối phù hợp. Không để Animator và script cùng sửa vị trí một GameObject mà không có quy tắc đồng bộ.

**Root Transform Rotation**, **Root Transform Position (Y)** và **Root Transform Position (XZ)** cùng tùy chọn **Bake Into Pose** ảnh hưởng displacement/rotation mà clip đóng góp. Không bật hoặc tắt mọi `Bake Into Pose` theo một công thức chung; một cú nhảy có thể cần chính sách khác đi bộ in-place.

## 9. Tạo Prefab gameplay từ model import

Tài nguyên FBX được Unity trình bày như **Model Prefab** được sinh từ file nguồn. Khi cần thêm script, Collider, Animator Controller và gameplay data, nên tạo một **Prefab Variant** hoặc một **Prefab wrapper** chứa model làm child, thay vì dựa vào chỉnh trực tiếp dữ liệu import như thể đó là Prefab thường.

Ví dụ hierarchy:

```text
Assets/Game/
  Art/Characters/Guard/
    Guard.fbx                # model nguồn Unity import
    Textures/...
    Materials/Guard_URP.mat  # material đã cấu hình
  Animation/
    GuardLocomotion.controller
  Prefabs/
    GuardNPC.prefab         # prefab gameplay/variant

GuardNPC (GameObject root dùng cho gameplay)
├── CapsuleCollider
├── Rigidbody / CharacterController / NavMeshAgent (chọn theo thiết kế)
├── GuardAI.cs / GuardHealth.cs
├── AudioSource
└── Model (instance từ Guard.fbx)
    ├── Animator + Avatar thích hợp
    └── SkinnedMeshRenderer / bones
```

Một root gameplay tách khỏi model giúp kiểm soát hướng, collider, vị trí spawn và lựa chọn motor trong C#; model child có thể mang một offset local có chủ đích nếu hệ trục của asset khác chuẩn project. Nhưng **không** giữ hàng loạt phép bù xoay/scale không giải thích được cho mỗi Prefab; nếu quy ước export sai trên toàn đội, hãy sửa ở nguồn.

### Những gì cần kiểm khi FBX được cập nhật

- Prefab/Variant còn tham chiếu đúng sub-assets mesh, clip, material và Avatar không?
- Skin/bone mapping của model mới có làm lệch vị trí vũ khí, muzzle hoặc camera attachment không?
- Collider của Prefab gameplay còn đúng kích thước nhân vật không?
- Animator Controller/Timeline vẫn tìm được clip theo tên và reference cũ không?
- Script dùng `Transform.Find("...")` có phụ thuộc tên bone đã đổi không?

Unity dùng **GUID trong file `.meta`** và các định danh sub-asset để duy trì nhiều reference. Di chuyển asset trong Unity Editor hoặc hệ quản lý phiên bản theo cách **giữ `.meta`**; không xóa file cũ rồi tạo file mới với cùng tên mà mặc định mọi reference còn nguyên. Việc re-export đổi cấu trúc bên trong FBX vẫn có thể ảnh hưởng những sub-assets và bindings dù GUID file ngoài còn.

## 10. Ví dụ C# kiểm tra model đã import trong Editor

Mã sau là **công cụ audit**, không tự sửa tài nguyên. Đặt nó trong một thư mục `Editor` được biên dịch chỉ cho Unity Editor (với `.asmdef`, bảo đảm assembly chỉ Include Platforms = Editor). Chọn một FBX trong **Project** rồi dùng menu `Tools/GAME_UNITY/Audit Selected Model`.

**`ModelImportAudit.cs`:**

```csharp
using UnityEditor;
using UnityEngine;

public static class ModelImportAudit
{
    [MenuItem("Tools/GAME_UNITY/Audit Selected Model")]
    private static void Audit()
    {
        string path = AssetDatabase.GetAssetPath(Selection.activeObject);
        ModelImporter importer =
            AssetImporter.GetAtPath(path) as ModelImporter;

        if (importer == null)
        {
            Debug.LogWarning("Hãy chọn file model FBX trong Project.");
            return;
        }

        GameObject root = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (root == null)
        {
            Debug.LogError("Không tải được GameObject của model: " + path);
            return;
        }

        int staticMeshes = 0;
        int skinnedMeshes = 0;
        int vertices = 0;

        foreach (MeshFilter filter in
                 root.GetComponentsInChildren<MeshFilter>(true))
        {
            if (filter.sharedMesh == null) continue;
            staticMeshes++;
            vertices += filter.sharedMesh.vertexCount;
        }

        foreach (SkinnedMeshRenderer skin in
                 root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            if (skin.sharedMesh == null) continue;
            skinnedMeshes++;
            vertices += skin.sharedMesh.vertexCount;
        }

        int clipCount = 0;
        Avatar avatar = null;
        foreach (Object subAsset in AssetDatabase.LoadAllAssetsAtPath(path))
        {
            if (subAsset is AnimationClip) clipCount++;
            if (subAsset is Avatar foundAvatar) avatar = foundAvatar;
        }

        Debug.Log(
            "Model: " + path +
            "\nAnimation Type: " + importer.animationType +
            "\nStatic meshes: " + staticMeshes +
            "\nSkinned meshes: " + skinnedMeshes +
            "\nImported vertices (sum): " + vertices +
            "\nAnimation clips found: " + clipCount +
            "\nAvatar valid: " + (avatar != null && avatar.isValid),
            root);
    }
}
```

**Cách diễn giải:** công cụ đếm vertex trong mesh được import và số clip sub-asset, giúp nhận ra model thiếu animation, chưa skin hoặc một FBX có nhiều mesh hơn dự kiến. Đây là số liệu **kiểm kê**; tổng vertex ở đây có thể tính trùng nếu nhiều Renderer dùng chung mesh, không phải số vertex thực GPU vẽ mỗi frame. Cũng không thể dùng `avatar.isValid` để kết luận pose đúng hoặc skinning đẹp. Nếu cần xác minh Humanoid cụ thể, kiểm tra thêm `avatar.isHuman`, Avatar Configuration và clip trong Scene.

Vì dùng `UnityEditor`, không đặt file này vào runtime assembly và không dựa chỉ vào một lệnh `#if UNITY_EDITOR` để che việc cấu trúc assembly sai. Không gọi `AssetDatabase` trên Player build.

## 11. Quy trình chẩn đoán lỗi theo thứ tự

Khi một asset lỗi, sửa từ **tầng gốc có thể tạo lỗi** trước khi thay đổi gameplay.

| Hiện tượng trong Unity | Ưu tiên kiểm tra | Việc nên thử |
| --- | --- | --- |
| Nhân vật nằm ngang hoặc quay sai hướng | Trục xuất, transform root DCC, FBX import | So với Cube/trục Scene; kiểm tra export preset và hướng forward. |
| Kích thước model sai hàng chục/hàng trăm lần | Đơn vị DCC, Scale Factor | Dùng đối tượng chuẩn 1 unit; sửa nguồn/import trước khi scale Prefab hàng loạt. |
| Mặt tối/rách bóng | Normals, tangents, hard edge, material | Thử material Lit đơn giản, xem normal trong DCC và Model tab. |
| Mặt bị mất khi nhìn từ phía sau | Back-face culling hoặc mặt có winding/normals sai | Kiểm tra mặt trong DCC; đừng mặc định shader double-sided là sửa gốc. |
| UV và texture bị méo | UV layout, texture import, material slots | So UV checker và đúng material/texture. |
| Model hồng | Shader thiếu/khác render pipeline | Chuyển vật liệu đúng pipeline, remap texture. |
| Animator báo Avatar Invalid | Thiếu/mapping sai bone hoặc T-pose | Vào Rig/Configure; sửa rig ở DCC nếu cần. |
| Tay chân xoắn khi phát clip | Rest pose, mapping, skin weight hoặc clip | Thử một clip khớp đơn giản; so chuyển động xương và hình mesh. |
| Animation không chạy | Import Animation tắt, clip sai range, Controller thiếu state | Kiểm tra tab Animation, Animator và Console. |
| Clip chạy nhưng nhân vật trượt | In-place/root motion và motor không khớp | Đo tốc độ GameObject so với chu kỳ bước, chọn một owner displacement. |
| Mất material/clip sau re-export | Tên/structure sub-asset đổi, remap chưa đúng | Kiểm tra Prefab/Controller/Timeline và GUID/.meta. |
| Editor chạy nhưng build thiếu hình | Asset/texture/shader không nằm trong dependencies của build | Kiểm tra Scene/Prefab reference, package/shader variant và log build. |
| Hết bộ nhớ hoặc FPS thấp | Mesh/texture quá lớn, nhiều submesh, Read/Write, skinning | Đo CPU/GPU/Memory Profiler trên build, điều chỉnh đúng asset. |

### Phân biệt lỗi rig và lỗi skinning

Nếu bone trong Scene/Avatar Configure chuyển động đúng mà mesh bị co rút hoặc méo, thường cần xem **bone weights/mesh binding**. Nếu cả bone đã quay sai, hướng chính là **mapping/rest pose/animation clip**. Nếu mọi nhân vật dùng cùng clip đều sai, ưu tiên kiểm tra nguồn clip; nếu một nhân vật đích sai, kiểm tra Avatar/rig của chính nó.

Đừng dùng `Quaternion.Euler(90, 0, 0)` đặt trong nhiều script gameplay chỉ để chữa model export sai. Việc đó có thể khiến hướng AI, collider, root motion và camera lệch nhau khi nội dung được thay.

## 12. Ma trận kiểm thử import trong Scene và Player build

Một bài import được xem là hoàn tất khi asset **đúng về hình thức, vận hành và chi phí trên thiết bị đích**:

| Ca kiểm thử | Thiết lập | Tiêu chí đạt |
| --- | --- | --- |
| Kích thước và hướng | Guard cạnh Cube 1 unit, đứng trên nền | Chiều cao đúng thiết kế, chân không chìm, hướng forward thống nhất. |
| Mesh tĩnh và skinned | Xem renderer/mesh sau import | Không thiếu submesh, normals/UV đúng, không có mặt bị đảo ngoài ý muốn. |
| Material dưới ánh sáng | Scene có một đèn và nền so sánh | Màu/shader/texture hợp pipeline, không hồng hay mất normal map. |
| Avatar | Tab Rig/Configure | Humanoid hợp lệ, mapping trái/phải và T-pose chính xác. |
| Idle/Walk | Animator Controller chạy hai clip | Pose không méo, loop hợp lý, không đứt chuyển động ở transition. |
| Root motion | Thử motor in-place, rồi cấu hình root motion riêng | Không dịch chuyển kép, không quay sai trục. |
| Collider/AI | Spawn GuardNPC và cho đi qua cửa | Collider hợp kích thước, không va chạm bất thường do model scale. |
| Re-export | Thay mesh/material từ DCC rồi import lại | Prefab/Controller/Timeline còn reference hợp lệ, không Missing. |
| Scene reload | Spawn nhiều Prefab, unload/reload Scene | Avatar, material, animation không mất và không giữ reference hỏng. |
| Thiết bị đích | Build với số lượng NPC đại diện | Bộ nhớ, CPU Animator/skin, GPU và frame time trong ngân sách game. |

Khi tối ưu, đo bằng **Unity Profiler** (CPU, GPU, Rendering, Memory), hoặc Memory Profiler nếu cần phân tích tài nguyên giữ trong bộ nhớ. Giảm kích thước texture, số submesh, bone influences/animation layers hay cấu hình mesh chỉ nên thực hiện sau khi có bằng chứng nút thắt. Một model 2.000 tam giác với nhiều material/texture lớn vẫn có thể tốn tài nguyên hơn kỳ vọng.

## 13. Bài tập tự thực hiện

**Bối cảnh:** nhóm phát triển có `Scout.fbx` là nhân vật humanoid với `Idle` và `Walk`; `RobotArm.fbx` là cánh tay máy nhiều khớp không có cấu trúc Humanoid. Khi import lần đầu, Scout cao 180 unit thay vì khoảng 1,8 unit và Walk làm nhân vật vừa trượt chân vừa dịch chuyển do motor.

**Yêu cầu:**

1. Lập checklist ở DCC để sửa đơn vị, export scale, hướng forward và pivot của Scout. Giải thích tại sao không ưu tiên đặt mọi instance `localScale = 0.01`.
2. Chọn Animation Type và Avatar Definition cho Scout, chọn kiểu phù hợp cho RobotArm; giải thích sự khác biệt.
3. Mô tả cách dùng `Guard_Walk.fbx` (giả sử cùng skeleton với Scout nhưng tên file khác) để chia sẻ Avatar, và khi nào **không** được Copy From Other Avatar.
4. Tách trách nhiệm Animator và motor; nêu ít nhất hai cách để tránh dịch chuyển kép khi phát Walk.
5. Dựng Prefab gameplay có collider, Animator Controller và Script; nêu những reference có thể hỏng sau re-export.
6. Đề xuất sáu ca kiểm thử gồm scale, normals/UV, Avatar, root motion, re-export và build thiết bị đích.

### Gợi ý đối chiếu

- Sửa thống nhất đơn vị/export scale tại nguồn và kiểm tra Importer trước khi áp scale trên từng Prefab. Tỷ lệ 180/1,8 = 100 lần gợi ý vấn đề đơn vị.
- Scout dùng **Humanoid** với Avatar tạo từ model; RobotArm dùng **Generic** nếu không đáp ứng Humanoid. Clip riêng có **cùng rig Scout** mới phù hợp để Copy From Other Avatar.
- Nếu motor đã điều khiển vị trí, dùng walk in-place và không để Animator tự áp displacement cạnh tranh; nếu dùng root motion, chuyển quyền di chuyển có chủ đích qua lớp xử lý root movement/va chạm.
- Prefab gameplay có thể là wrapper hoặc Variant từ Model Prefab, giữ GUID/.meta và kiểm tra sub-assets/track bindings sau re-export.
- Build trên thiết bị đích giúp phát hiện shader/texture sai pipeline, chi phí mesh/animation và reference khác Editor.

## 14. Checklist trước khi bàn giao asset

| Câu hỏi | Kết quả mong muốn |
| --- | --- |
| File nguồn và quy ước export có lưu lại chưa? | Có preset/ghi chú về đơn vị, trục, pivot, tên bone/clip. |
| Scale và hướng đã thử trong Scene chưa? | Model đúng kích thước, không cần offset bí ẩn trong script. |
| Mesh/UV/normals/material có đúng chưa? | Renderer hiện hình đúng trong Game View và build. |
| Rig/Avatar/skin có được xem riêng không? | Bone mapping hợp lệ, pose gập khớp không méo mesh. |
| Animation range, loop, root motion rõ chưa? | Không trượt chân/dịch chuyển kép do hai hệ cùng điều khiển. |
| Prefab, Controller và Scene còn liên kết sau re-export không? | Không Missing asset/script, không sai references hoặc material slots. |
| Asset đã được đo trên thiết bị mục tiêu chưa? | Có CPU/GPU/Memory/frame time cho mức tải đại diện. |

**Ghi nhớ:** import asset không chỉ là kéo FBX vào Project. Chất lượng của đường đi **DCC → export → Model Importer → rig/Avatar/clip/material → Prefab → Scene → build** quyết định cả hình ảnh, hành vi và hiệu năng. Khi quy ước dữ liệu rõ ràng, lỗi được sửa tại đúng tầng và asset được kiểm chứng sau mỗi lần re-export, model có thể được tái sử dụng an toàn cho nhiều Scene và hệ gameplay của Unity.
