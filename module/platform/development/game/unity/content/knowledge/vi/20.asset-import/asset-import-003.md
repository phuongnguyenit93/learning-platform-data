# Cấu hình scale, trục tọa độ và đơn vị đo khi import tài nguyên trong Unity

## 1. Tại sao model đúng trong Blender/Maya nhưng sai trong Unity?

Bạn nhận một file FBX nhân vật cao **180 cm**, một cửa cao **220 cm** và một animation bước đi. Sau khi đưa vào Unity, nhân vật có thể cao 180 world units thay vì **1,8 units**, quay mặt sang bên, nằm ngang trên sàn hoặc di chuyển theo root motion xa gấp 100 lần. Việc sửa tạm bằng `Transform.localScale = (0.01, 0.01, 0.01)` trên từng prefab có thể làm cảnh trông đúng, nhưng collider, animation, socket gắn vũ khí, physics và prefab variant vẫn khó quản lý.

Trong chương **Import tài nguyên** của module **GAME_UNITY**, bài này giải quyết việc phối hợp **scale**, **trục tọa độ** và **đơn vị đo** giữa phần mềm tạo tài nguyên (DCC), file xuất, **Model Importer** của Unity và GameObject trong scene.

Sau bài học, bạn có thể:

- Chọn và kiểm tra quy ước **1 Unity unit ≈ 1 mét** cho trò chơi 3D.
- Phân biệt đơn vị của file nguồn, `Scale Factor` / `Convert Units`, và `Transform.localScale`.
- Hiểu sự khác biệt giữa hệ trục **up/forward** của DCC và Unity, khi nào sử dụng `Bake Axis Conversion`.
- Chuẩn bị model tĩnh và model có rig/animation để không phải sửa xoay/scale ở mọi prefab.
- Đọc kích thước thực tế bằng `Renderer.bounds`, kiểm tra hướng bằng `Transform.forward` và audit thiết lập import bằng mã **Editor-only**.
- Phát hiện ảnh hưởng tới Collider, Rigidbody, NavMeshAgent, animation, root motion và sprite 2D.
- Kiểm thử một pipeline import ổn định trước khi đưa tài nguyên vào nhiều scene và build trên thiết bị đích.

**Phạm vi phiên bản:** Hướng dẫn tập trung vào Model Import Settings của Unity 6; Unity 2021/2022 LTS có thể khác tên/nhóm tùy chọn trong Inspector (ví dụ `Use File Scale` thay cho cách trình bày `Convert Units`). Luôn kiểm tra phiên bản Unity và exporter thực đang sử dụng.

## 2. Ba tầng ảnh hưởng tới kích thước

Một model cuối cùng xuất hiện trong scene chịu tác động từ ít nhất ba tầng:

```text
Phần mềm DCC (Blender / Maya / 3ds Max ...)
    └─ kích thước hình học, Unit System, Transform, rig
            │ Export (FBX / định dạng hỗ trợ)
            ▼
File model
    └─ tọa độ, metadata đơn vị, axis convention
            │ Import
            ▼
Unity Model Importer
    └─ Convert Units, Scale Factor, Bake Axis Conversion
            │ Model Prefab / Mesh / clips
            ▼
GameObject trong Scene / Prefab
    └─ localScale, parent Transform, rotation, Collider
            │
            ▼
Kích thước và hướng thực tế trong world space
```

Đối với hình học **không có xoay, shear hoặc scale phi đồng nhất**, có thể hình dung kích thước theo quy tắc:

\[
\text{Kích thước world}
\approx
\text{Kích thước nguồn}
\times
\text{hệ số đổi đơn vị}
\times
\text{hệ số import còn lại}
\times
\text{scale của hierarchy}.
\]

Đây là **mô hình tư duy**, không phải công thức cộng tất cả giá trị nhìn thấy trong Inspector: tùy định dạng, Unity có thể đã xử lý metadata đơn vị và bù xoay trục khi import. Nếu có parent rotation hoặc non-uniform scale thì phải xét **ma trận Transform**, không chỉ nhân ba số đơn giản.

**Nguyên tắc làm việc:** Ưu tiên giải quyết **đơn vị và trục ngay ở DCC/export/import**; giữ root gameplay prefab ở `localScale = (1,1,1)` khi có thể. Không áp thêm hệ số 0,01 theo thói quen trước khi kiểm tra Unity đã tự chuyển đổi hay chưa.

## 3. Thống nhất đơn vị đo: 1 unit gần bằng 1 mét

Unity không ép mọi trò chơi phải mô phỏng theo mét, nhưng hệ thống **Physics, lực, chuyển động và nhiều ví dụ kỹ thuật** có giả định thuận tiện khi **1 unit ≈ 1 m**. Khi chọn quy ước này:

| Dữ kiện ngoài đời / thiết kế | Trong world Unity (theo quy ước) |
| --- | --- |
| Nhân vật cao 180 cm | 1,8 units |
| Cửa cao 220 cm | 2,2 units |
| Thùng rộng 50 cm | 0,5 units |
| Nhân vật chạy 4 m/s | 4 units/s |
| Gia tốc trọng trường xấp xỉ 9,81 m/s² | Xấp xỉ 9,81 units/s² |
| Khoảng tiếp xúc tường 10 cm | 0,1 units |

Ví dụ trong scene, nếu capsule player cao **1,8 units**, cửa cao **2,2 units**, độ hở hình học theo phương đứng là **0,4 units**. Nhưng chưa chắc player đi xuyên qua cửa được: Collider, chiều cao `NavMeshAgent`, pivot, animation và clearance có thể khác mesh nhìn thấy.

### 3.1. Trường hợp tài nguyên dùng centimet

Giả sử tọa độ model được biểu diễn bằng centimet và metadata file nói rõ đơn vị đó. Nhân vật cao **180 đơn vị nguồn** cần được chuyển thành:

\[
180\ \mathrm{cm}\times 0{,}01\ \mathrm{m/cm}=1{,}8\ \mathrm{m}.
\]

Nếu `Convert Units` đã đưa kích thước vào Unity đúng **1,8**, rồi bạn lại tự nhân thêm `0.01` ở một tầng khác, model sẽ cao **0,018 units**. Nếu import hoàn toàn không chuyển đơn vị, model có thể cao **180 units**. Vì vậy luôn **đo kích thước thực tế sau import**, không suy luận chỉ từ một checkbox.

### 3.2. Chọn một bộ chuẩn cho team

Một quy ước thực dụng:

- **Đơn vị world:** 1 unit = 1 m cho scene 3D.
- **Trục đứng của gameplay:** +Y; hướng “mặt trước” của nhân vật prefab: +Z.
- **Root prefab gameplay:** position/rotation/scale chuẩn; chỉ có một hệ sở hữu di chuyển (Animator root motion hoặc code/physics, tùy thiết kế).
- **Asset authoring:** model xuất ở kích thước thật, có tên và version exporter rõ ràng; metadata đơn vị được giữ nếu pipeline hỗ trợ.
- **Kiểm tra đầu vào:** một object tham chiếu có kích thước biết trước (ví dụ cube 1 m) trong scene test.

**Không đồng nhất “1 pixel = 1 unit”** với quy ước cho model 3D. Sprite 2D dùng `Pixels Per Unit` riêng, sẽ trình bày ở mục 10.

## 4. Hệ trục tọa độ: Up, Forward và handedness

Unity dùng hệ trục thường được mô tả là **left-handed**, với:

- `Vector3.up = (0,1,0)`: **+Y** hướng lên.
- `Vector3.forward = (0,0,1)`: **+Z** hướng trước.
- `Vector3.right = (1,0,0)`: **+X** hướng phải.

Trong nhiều công cụ DCC, trục “lên” hoặc “mặt trước” khác Unity. **Blender** thường tạo scene với **Z-up**; **Maya** có thể làm việc theo Y-up hoặc cấu hình khác; mỗi model cũng có thể được xoay riêng. Không có một thiết lập Forward/Up đúng cho mọi file và mọi phiên bản exporter.

```text
UNITY world convention (minh họa)

              +Y (Up)
               |
               |
               o------> +X (Right)
              /
             / +Z (Forward)

Ví dụ một nhân vật:
  Trước mặt nhìn về +Z
  Đầu ở phía +Y
  Tay phải ở phía +X (theo pose/model đã chọn)
```

### 4.1. Local space khác world space

`Transform.forward` là **trục +Z local đã được xoay ra world**, nên không nhất thiết bằng `Vector3.forward` nếu object đã quay.

```csharp
// Một NPC đã quay 90 độ quanh Y sẽ có hướng local forward
// tương ứng với một hướng khác trong world.
Vector3 worldForward = npcTransform.forward;

// Biến một điểm local từ model thành tọa độ world.
Vector3 worldSocket = npcTransform.TransformPoint(
    new Vector3(0f, 1.5f, 0.3f));
```

Nếu model nhập vào quay lệch 90° so với root gameplay, code dùng `transform.forward` từ **root** có thể đúng, nhưng mesh con lại nhìn sang bên. Ngược lại, nếu bạn sửa quay bằng cách xoay **root gameplay** 90°, hệ thống Aim, Move, NavMeshAgent, raycast, camera follow và root motion có thể bị đổi hướng theo.

Một cấu trúc dễ kiểm soát:

```text
PFB_EnemyRoot        (Transform rotation = 0, scale = 1)
├── VisualRoot       (Model / Animator / Mesh; rotation bù nếu thật cần)
├── ColliderRoot     (Collider / Rigidbody theo gameplay)
└── MuzzleSocket     (vị trí bắn, trục forward theo quy ước)
```

Nếu importer đã chuyển axis chuẩn thì `VisualRoot` có thể giữ rotation identity. Nếu phải xoay visual child, ghi rõ **mục đích bù trục** và kiểm tra clip, rig, socket; không áp bừa cho cả root đã có script điều khiển.

## 5. Chuẩn bị model tại DCC trước khi export

Một pipeline ổn định bắt đầu ở phần mềm tạo model, không phải ở Scene view.

### 5.1. Checklist cho model tĩnh

1. **Chọn unit system:** Metric/metres hoặc centimet có metadata xuất rõ ràng; ghi lại đơn vị nguồn trong quy ước dự án.
2. **Dựng ở kích thước thực:** cửa cao 2,2 m, nhân vật cao 1,8 m; dùng reference cube 1 m.
3. **Kiểm tra pivot/origin:** prop đặt trên nền có pivot ở chân hoặc vị trí có chủ đích; cửa xoay nên có pivot ở bản lề, không ở giữa mesh.
4. **Kiểm tra Transform:** loại bỏ transform dư thừa từ quá trình model; với mesh tĩnh, thường có thể **apply/freeze scale** trong DCC sau khi kiểm tra modifiers và bố cục.
5. **Chọn Forward/Up ở bước export** theo pipeline thống nhất; lưu preset của exporter khi có thể.
6. **Giữ file nguồn và FBX:** không sửa mỗi instance ở Unity rồi mất dấu quy ước nguồn.
7. **Import ngược lại vào DCC hoặc một scene sạch** để xác minh file đã xuất giữ đúng kích thước, pivot và hướng.

**Đối với rig/animation:** không áp/freeze transform tùy tiện cho skeleton đang skin mà không kiểm tra bind pose, keyframe, animation constraints và root motion. Có thể cần bake animation/đồng bộ scale của cả rig trước khi export. Quy trình cho model tĩnh và nhân vật có rig **không giống hệt nhau**.

### 5.2. Ví dụ với Blender

Một quy trình minh họa:

- Kiểm tra **Scene Properties → Units**, chọn đơn vị làm việc phù hợp (ví dụ Metric) và dựng nhân vật cao 1,8 m.
- Xem Object Dimensions, Object Scale và mối quan hệ Mesh–Armature; với mesh tĩnh, có thể dùng **Apply Scale** sau khi xác nhận không làm hỏng modifiers.
- Export FBX với quy tắc **Forward/Up** đã được thử với Unity; nhiều preset Unity sử dụng **-Z Forward, Y Up** cho Blender FBX, nhưng phải xác nhận bằng **model có hướng nhận biết được**, vì rig, axis correction và phiên bản exporter có thể ảnh hưởng kết quả.
- Import FBX vào Unity và kiểm tra **chiều cao, trục trước, pivot, animation** trước khi tạo nhiều prefab variant.

Đừng đặt Blender `Unit Scale = 0.01`, bật chuyển đơn vị trong exporter, rồi lại thêm Unity importer factor `0.01` **nếu kết quả đã đúng**. Chính kích thước ở scene Unity mới là bằng chứng.

## 6. Model Importer trong Unity: ba thiết lập cần nắm

Trong Project window, chọn file `.fbx`, mở **Inspector → Model → Scene**. Các tên dưới đây là cách trình bày của Model Import Settings Unity 6:

| Thiết lập | Có tác động gì? | Khi nào sử dụng? |
| --- | --- | --- |
| **Scale Factor** | Áp hệ số scale toàn cục lên hình học/model nhập | Khi source scale chưa khớp với chuẩn world của project |
| **Convert Units** | Chuyển đơn vị được định nghĩa trong file model sang scale của Unity | Khi FBX có metadata đơn vị và project dùng quy ước metres |
| **Bake Axis Conversion** | Đưa phép đổi trục vào dữ liệu asset nhập (mesh/animation) thay vì bù bằng Transform root | Khi muốn xử lý sự khác biệt hệ trục ngay trong dữ liệu |

Trong một số phiên bản Unity cũ, Inspector có `Use File Scale` / `File Scale`. Đừng áp hướng dẫn của Unity 2018 về giá trị mặc định cho một FBX hiện tại mà chưa kiểm tra phiên bản và file.

### 6.1. Quy trình kiểm tra Scale Factor và Convert Units

1. **Đọc đơn vị file nguồn** (ví dụ centimet hay mét) từ DCC và tài liệu của asset.
2. Giữ thiết lập import thích hợp để **đơn vị được chuyển một lần**.
3. Kéo model vào **scene kiểm thử với instance Transform scale = (1,1,1)**.
4. So sánh kích thước model với cube 1 unit; đo bằng `Renderer.bounds` hoặc công cụ measurement.
5. Nếu sai, **sửa nguyên nhân tại source/export/import**, rồi nhấn `Apply`/`Reimport` và kiểm tra lại.
6. Nếu đã đúng, **đừng thêm Scale Factor để làm model lớn/nhỏ theo sở thích tạm thời**; kích thước gameplay phải được thiết kế với collider, camera và navigation.

**Trường hợp 180 cm:** Nếu Unity đã quy đổi đúng và model cao 1,8 units, giữ nguyên. Nếu đang cao 180 units, kiểm tra metadata file và Convert Units trước khi chọn một hệ số thích hợp. Hệ số 0,01 có thể giải quyết **trường hợp chưa chuyển centimet → mét**, nhưng **không phải mặc định bắt buộc cho mọi FBX**.

### 6.2. Bake Axis Conversion: bật hay tắt?

| Cấu hình | Hệ quả khái quát | Điều cần kiểm tra |
| --- | --- | --- |
| **Bật Bake Axis Conversion** | Unity bake phép đổi axis vào geometry/animation nhập | Hướng mesh, animation pose/root motion, bone/sockets |
| **Tắt Bake Axis Conversion** | Importer có thể bù đổi axis bằng Transform ở root hierarchy | Root rotation/scale không identity, script dùng transform.forward, prefab parent |

Hai chế độ đều có thể hiển thị model đúng nếu dữ liệu được import nhất quán. Tuy nhiên, nếu gameplay yêu cầu root ở rotation identity và mesh hướng +Z, **bake** thường giảm nhu cầu đặt một root bù xoay tại runtime. **Không bật/tắt thiết lập này hàng loạt trên nhân vật đã dùng trong nhiều clip** mà không kiểm tra Avatar, root motion, animation curves, prefab overrides và scene.

### 6.3. Không nhầm import settings với Transform instance

**Model Importer** xử lý asset import và ảnh hưởng mọi nơi sử dụng asset đó sau khi reimport. **Transform.localScale** trên prefab/scene thay đổi một instance và các child, không sửa dữ liệu model trong file nguồn. Nếu một prefab bị scale `0.01` chỉ để chữa FBX sai đơn vị, những prefab variant khác có thể không được sửa và nội dung gameplay khó đồng bộ.

Chỉnh import là quyết định **toàn asset**; chỉnh Transform là quyết định **một GameObject hoặc prefab hierarchy**. Cần biết phạm vi ảnh hưởng trước khi sửa.

## 7. Scale Transform, Collider và hệ thống gameplay

### 7.1. Local scale, lossy scale và kích thước thực tế

`Transform.localScale` mô tả scale tương đối với parent. `Transform.lossyScale` mô tả gần đúng scale thế giới. Khi có parent scale **không đồng nhất** kết hợp child rotation, hierarchy có thể có **shear/skew** mà một vector ba thành phần không biểu diễn chính xác.

Ví dụ:

```text
Root: localScale = (2, 1, 1)
└── Child: localRotation = (0, 45°, 0)
    └── Mesh + BoxCollider
```

Mesh con có thể trông bị xiên so với BoxCollider; sửa Collider size cho bằng mesh trong Inspector chưa chắc đủ. Tránh hierarchy như vậy trên root physics; nếu cần kéo dài hình, ưu tiên sửa mesh hoặc child visual có kiểm tra collider.

**Tuyệt đối không đặt scale một trục bằng 0** để “ẩn” object; dùng `SetActive` hoặc Renderer visibility phù hợp. Scale 0 có thể gây phép biến đổi suy biến và lỗi toán học trong render/physics.

### 7.2. Kích thước đúng còn tác động hệ thống nào?

| Hệ thống | Hậu quả của sai scale/trục | Cách xác minh |
| --- | --- | --- |
| `BoxCollider`, `CapsuleCollider`, `MeshCollider` | Chặn đường sai, đầu lọt trần, collider không khớp mesh | Gizmos collider, kiểm tra kích thước world |
| `Rigidbody` | Trọng lực “trông chậm/nhanh” vì cảnh quá to/nhỏ; mass và vận tốc bị cấu hình không phù hợp | So sánh kích thước, `gravity`, lực/velocity theo đơn vị |
| `NavMeshAgent` | Radius/height không khớp model; doorways không đi được | So với Agent Type bake, height và radius thực |
| Camera | Nhân vật quá lớn/nhỏ, near clip xuyên mesh | FOV, khoảng cách, `nearClipPlane`, Bounds |
| Animator / root motion | Quãng bước chạy và hướng di chuyển khác model | So root motion và bước chân trong scene chuẩn |
| Socket vũ khí / VFX / AudioSource | Đạn xuất hiện sai hướng, âm thanh đặt quá xa | `Transform.forward`, `TransformPoint`, khoảng cách world |
| LOD / culling / lightmapping | Ngưỡng khoảng cách và độ chính xác hình học không đúng kỳ vọng | So mức LOD, culling, lightmap texel density |

**Vật lý dùng đơn vị kích thước world**, không quan tâm một nhân vật đang “trông giống” cao 1,8 m vì bạn đã sửa scale của sprite/mesh con. Ví dụ Rigidbody di chuyển `5` units/s sẽ đưa root đi 5 world units sau khoảng một giây game, dù visual của nó đã bị nhân scale `100`.

### 7.3. Nhân vật và prefab nên có chủ sở hữu Transform rõ

Với game dùng Rigidbody hoặc `CharacterController`, root gameplay nên chứa Collider/controller theo kích thước đã chuẩn hóa, còn mesh/Animator ở child:

```text
PFB_PlayerRoot              scale=(1,1,1), rotation=identity
├── CharacterController    height khoảng 1.8, radius tùy nhân vật
├── Visual                 SkinnedMeshRenderer + Animator
│   └── Skeleton           từ rig đã import
└── WeaponSocket           điểm bắn định hướng theo +Z
```

Đây là gợi ý kiến trúc, không phải yêu cầu mọi prefab phải có đúng hierarchy trên. Khi dùng **root motion**, cần xác định Animator có quyền cập nhật transform nào, tránh script chuyển động và Animator cùng ghi root. Khi thay Scale Factor của rig đã phát hành, hãy test lại animation, khớp xương và vũ khí gắn bone trước khi lưu.

## 8. Import rig và animation: bài test hướng chuyển động

Model tĩnh có thể “đúng hướng” trong scene nhưng animation lại bước **lùi**, root xoay **90°**, hoặc bone vũ khí không còn ở vị trí mong đợi. Nguyên nhân có thể đến từ việc đổi trục/scale không nhất quán giữa **mesh, rig và animation FBX**.

Quy trình kiểm tra:

1. Import model nhân vật và clip đứng/đi/chạy từ nguồn có **cùng hệ đơn vị và trục**.
2. Trong **Rig tab**, chọn `Humanoid` hoặc `Generic` đúng loại; xác minh Avatar/bone mapping và root node.
3. Preview animation trong Model Importer. Kiểm tra hướng đầu, bàn chân, tay và độ dài bước ở tỷ lệ model chuẩn.
4. Đặt prefab trên sàn ở scale 1, rotation 0; quan sát `Animator.deltaPosition`/root motion nếu hệ thống dùng root motion.
5. Thử tiến theo +Z và quay theo +Y. Khi NPC chạy về world +Z, visual phải nhìn đúng hướng gameplay.
6. Nếu clip từ file khác có hướng khác, sửa **quy tắc export/import đồng nhất**; không vá mỗi clip bằng `transform.Rotate(90°)` trong `Update`.

```csharp
using UnityEngine;

public sealed class RootMotionProbe : MonoBehaviour
{
    [SerializeField] private Animator _animator;

    private void OnAnimatorMove()
    {
        if (_animator == null) return;

        // Quan sát deltaPosition để CHẨN ĐOÁN, không tự áp root motion.
        // Khi tự khai báo OnAnimatorMove, cần thiết kế rõ ai áp chuyển động.
        Debug.Log(
            $"Root delta={_animator.deltaPosition}, " +
            $"delta rotation={_animator.deltaRotation.eulerAngles}",
            this);
    }
}
```

**Lưu ý:** `OnAnimatorMove` là callback can thiệp quy trình root motion. Thêm nó chỉ để log có thể **thay đổi cách root motion mặc định được xử lý**; dùng trong scene thử nghiệm riêng và không đưa vào controller production khi chưa có phương án áp chuyển động. Khi tìm lỗi, có thể dùng Animator preview và công cụ debug Editor trước khi thêm script.

**Không lấy deltaPosition của một clip đơn lẻ làm toàn bộ “độ dài bước”**; clip loop, blend, tốc độ Animator, avatar retargeting và cách xử lý root motion đều ảnh hưởng kết quả.

## 9. C# kiểm tra kích thước và hướng của model trong scene

Tạo script `ImportedModelProbe.cs` để quan sát **world-space AABB** của các Renderer dưới một root đã import:

```csharp
using UnityEngine;

namespace MiniRunner.AssetImport
{
    public sealed class ImportedModelProbe : MonoBehaviour
    {
        [SerializeField] private Transform _modelRoot;
        [SerializeField, Min(0f)] private float _expectedHeight = 1.8f;

        [ContextMenu("Inspect Imported Model")]
        public void Inspect()
        {
            if (_modelRoot == null)
            {
                Debug.LogWarning("Chưa gán model root.", this);
                return;
            }

            Renderer[] renderers =
                _modelRoot.GetComponentsInChildren<Renderer>();

            if (renderers.Length == 0)
            {
                Debug.LogWarning("Không thấy Renderer.", this);
                return;
            }

            Bounds bounds = renderers[0].bounds;
            for (int i = 1; i < renderers.Length; i++)
            {
                bounds.Encapsulate(renderers[i].bounds);
            }

            Debug.Log(
                $"Model world height={bounds.size.y:F3} units; " +
                $"expected={_expectedHeight:F3}; " +
                $"root.localScale={_modelRoot.localScale}; " +
                $"root.lossyScale={_modelRoot.lossyScale}; " +
                $"root.forward={_modelRoot.forward}", this);
        }

        private void OnDrawGizmosSelected()
        {
            if (_modelRoot == null) return;

            Gizmos.color = Color.cyan;
            Gizmos.DrawRay(
                _modelRoot.position,
                _modelRoot.forward * 1.5f);
            Gizmos.color = Color.green;
            Gizmos.DrawRay(
                _modelRoot.position,
                _modelRoot.up * 1.5f);
        }
    }
}
```

Gắn script vào một GameObject trong scene thử, kéo model vào `_modelRoot` và chọn **Inspect Imported Model** từ menu ngữ cảnh component. Nếu chiều cao kỳ vọng 1,8 và kết quả là 180, kiểm tra đường chuyển đơn vị. Nếu hướng `root.forward` là +Z nhưng model nhìn lệch, kiểm tra **hình học/VisualRoot**, không tự kết luận Quaternion root sai.

**Giới hạn đo:** `Renderer.bounds` là **axis-aligned bounding box trong world space**. Khi model bị xoay hoặc đang animation, chiều cao AABB có thể thay đổi, và có thể bao gồm vũ khí/áo choàng/con của object. Với số đo chiều cao thân nhân vật chính xác, dùng reference markers/bones trong **pose kiểm chuẩn** hoặc measurement theo định nghĩa sản phẩm. Đừng dùng AABB một lần để tự chỉnh importer khi asset có animation.

## 10. Công cụ Editor chỉ đọc để audit Model Import Settings

Khi team nhận nhiều FBX từ các nhà cung cấp, có thể **đọc và ghi log** thiết lập của asset được chọn trước khi chuẩn hóa. Tạo file `Assets/Editor/SelectedModelImportAudit.cs` trong **project Unity khi tự thực hành**:

```csharp
using UnityEditor;
using UnityEngine;

public static class SelectedModelImportAudit
{
    [MenuItem("Tools/Asset Import/Audit Selected Models")]
    private static void Audit()
    {
        int count = 0;

        foreach (Object selected in Selection.objects)
        {
            string path = AssetDatabase.GetAssetPath(selected);
            var importer =
                AssetImporter.GetAtPath(path) as ModelImporter;

            if (importer == null) continue;

            Debug.Log(
                $"Model: {path}\n" +
                $"  globalScale={importer.globalScale}\n" +
                $"  useFileScale={importer.useFileScale}\n" +
                $"  fileScale={importer.fileScale}\n" +
                $"  bakeAxisConversion={importer.bakeAxisConversion}\n" +
                $"  animationType={importer.animationType}");

            count++;
        }

        Debug.Log($"Audited {count} selected model asset(s).");
    }
}
```

Chọn một hoặc nhiều **model asset** trong Project window rồi gọi **Tools → Asset Import → Audit Selected Models**. Công cụ này **không sửa/import lại file**. Chạy trong Unity Editor vì `UnityEditor.ModelImporter` và `AssetDatabase` **không được dùng trong player build**; thư mục `Editor` giúp giới hạn compilation đúng nơi.

**Đừng tính kích thước world bằng cách nhân `globalScale * fileScale` một cách máy móc**; các lựa chọn `Convert Units`/`useFileScale` và thông tin file quyết định cách Unity đã áp chuyển đổi. Kết hợp audit với **đo kích thước model trong scene** ở mục 9 là cách đáng tin cậy hơn.

Trong pipeline lớn, có thể dùng **AssetPostprocessor**, Import Presets và validation CI để chuẩn hóa hàng loạt. Tuy nhiên không nên tự ghi lại importer cho mọi file khi chưa có danh mục ngoại lệ; asset từ nhà cung cấp khác nhau có thể mang metadata đơn vị/trục khác nhau và việc ép cùng một hệ số có thể phá animation.

## 11. Sprite 2D: Pixels Per Unit không phải Scale Factor FBX

Đối với hình ảnh 2D, Unity thường dùng `Sprite (2D and UI)` với thuộc tính **Pixels Per Unit (PPU)** trong Texture Import Settings. Một sprite rộng **256 pixel** và `PPU = 128` có chiều rộng thế giới danh nghĩa **2 units** khi Transform scale = 1.

\[
\text{Chiều rộng world} \approx
\frac{\text{chiều rộng pixel}}{\text{Pixels Per Unit}}
\times \text{Transform scale}.
\]

Ví dụ:

| Sprite | PPU | Scale X | Chiều rộng world |
| --- | ---: | ---: | ---: |
| 256 px | 128 | 1 | 2 units |
| 256 px | 256 | 1 | 1 unit |
| 256 px | 128 | 0,5 | 1 unit |

Các con số giả định sprite dùng **toàn bộ vùng 256 px**; sprite sliced, trimmed, mesh/tight geometry, parent scale hoặc UI Canvas có thể làm cách tính hiển thị khác đi. Với `Pixel Perfect Camera`, cần kiểm tra thêm reference resolution, asset PPU và pixel snapping. Đừng dùng Model Importer Scale Factor để sửa Sprite PPU: **đó là hai pipeline import khác nhau**.

## 12. Thực hành: kiểm chuẩn ba tài nguyên cùng một scene

### 12.1. Chuẩn bị

Tạo scene `AssetScaleLab` với một `Cube` kích thước chuẩn **1 × 1 × 1 units**, `Plane` làm sàn và một trục hướng +Z dễ nhận biết. Chuẩn bị:

- `Hero_180cm.fbx`: nhân vật cao 180 cm, có clip đi bộ và rig.
- `Door_220cm.fbx`: cửa cao 220 cm, có pivot ở bản lề.
- `Crate_50cm.fbx`: thùng cạnh 50 cm, dùng MeshRenderer và BoxCollider.

Ba tên là **tài nguyên giả định cho bài tập**, không cần có sẵn trong dự án. Bạn có thể tạo model đơn giản trong Blender/Maya để kiểm thử pipeline. Ghi lại unit system, export preset, Blender/Maya version và Unity version đã chọn.

### 12.2. Quy trình

1. **DCC:** xác nhận kích thước thật, pivot và trục up/forward của từng model; với Hero kiểm tra rig và bind pose trước khi export.
2. **Export:** xuất FBX với metadata đơn vị và thiết lập Forward/Up nhất quán; lưu preset hoặc ảnh cấu hình exporter để tái tạo.
3. **Unity Importer:** chọn từng FBX trong Project, kiểm tra `Scale Factor`, `Convert Units` và `Bake Axis Conversion`. Giữ nguyên cấu hình nếu kích thước đã đúng.
4. **Scene:** kéo model vào scene dưới root prefab có Transform scale 1; đặt cạnh cube 1 unit.
5. **Kích thước:** dùng `ImportedModelProbe` để đo AABB. Kiểm tra Hero khoảng 1,8 units (pose đứng, không có vũ khí vượt bounds), cửa khoảng 2,2 và thùng khoảng 0,5.
6. **Hướng:** kiểm tra Hero nhìn về +Z, chân hướng +Y lên; cửa xoay quanh bản lề; thùng không bị lật/xoay lệch.
7. **Vật lý:** gắn Collider có kích thước tương ứng với mesh; Player/door/navmesh phải dùng cùng chuẩn world.
8. **Animation:** phát đi bộ/chạy, kiểm tra hướng và quãng root motion, chân tiếp đất và weapon socket.
9. **Reimport:** sửa một model tại nguồn rồi export lại, xem prefab vẫn giữ collider, orientation và references như mong đợi.
10. **Audit:** chọn ba FBX, chạy menu `Audit Selected Models`; ghi lại importer settings để so sánh và báo lỗi trước khi nhiều scene cùng sử dụng.

### 12.3. Ma trận kiểm thử

| Ca | Cách thử | Kỳ vọng |
| --- | --- | --- |
| A | Hero nguồn 180 cm, metadata chuyển đúng | Hero cao gần **1,8 units**, root scale 1 |
| B | File centimet đã được Convert Units đúng, lại nhân scale 0,01 | Hero bị nhỏ khoảng **100 lần**; nhận ra thao tác chuyển trùng |
| C | Tắt/bật Bake Axis Conversion | Hình học vẫn hướng đúng khi được bù theo cách tương ứng; kiểm tra root Transform và animation |
| D | Đặt thùng scale 1, cạnh 50 cm | Mesh world gần **0,5 units**, collider bao sát |
| E | Xoay parent scale (2,1,1), child rotated | Kiểm tra skew/collider không trùng mesh |
| F | Hero chạy về root +Z | Visual nhìn đúng hướng, animation/root motion không quay ngang |
| G | Reimport animation FBX khác source axis | Phát hiện lệch hướng/độ dài bước qua clip test |
| H | Prefab variant dùng cùng Model asset | Sửa import gây tác động tới mọi variant; kiểm tra trước khi commit |
| I | Đổi màn hình/camera và đặt vật ở khoảng cách 10 m | Camera/clip plane và chuyển động giữ tỉ lệ world hợp lý |
| J | Build trên thiết bị đích | Collider, animation, memory và import asset không lệch khác Editor |

### 12.4. Câu hỏi tính toán

1. Nhân vật cao **175 cm**, cửa cao **210 cm**; theo quy ước mét, chúng cần cao bao nhiêu units? Còn dư bao nhiêu khoảng trống theo phương đứng?
2. Model tường được dựng dài **600 cm** nhưng hiện ra dài **600 units** trong Unity. Hệ số **đơn vị** nào còn thiếu nếu file không được chuyển? Vì sao phải xác minh metadata trước khi nhập 0,01?
3. Sprite rộng **384 px**, `PPU = 128` và scale X = 1. Chiều rộng trong world bao nhiêu units? Nếu tăng PPU lên 192, chiều rộng còn bao nhiêu?
4. Một prefab root có scale 1 và visual child xoay bù 90° để model nhìn +Z. Nếu dùng root.forward cho bắn đạn, điều gì phải đồng nhất giữa root, muzzle socket và animation?
5. Tại sao chuyển một nhân vật đã skin sang scale 0,01 sau import là quyết định khác với chuyển đơn vị trong file/model importer?

**Tự đối chiếu:**

- 175 cm → **1,75 units**, 210 cm → **2,1 units**; khoảng dư đứng **0,35 units**, chưa kể collider/animation.
- 600 cm → **6 m**: nếu hoàn toàn thiếu chuyển đơn vị, hệ số cần là **0,01** ở **một tầng phù hợp**, không phải tự động ở mọi tầng.
- 384/128 = **3 units**; 384/192 = **2 units** khi scale X = 1 và không có biến đổi khác.
- Root +Z là hướng gameplay; visual/muzzle phải gắn và định hướng sao cho camera, raycast, vũ khí và animator hiểu đúng trục.
- Sửa Transform sau import tác động instance và hierarchy, có thể gây lệch Collider/rig, còn Convert Units/Scale Factor sửa quá trình import **toàn asset** và phải được review ở mọi prefab/clip sử dụng nó.

## 13. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân phổ biến | Cách kiểm tra / sửa |
| --- | --- | --- |
| Nhân vật cao 180 units thay vì 1,8 | FBX dùng cm nhưng chưa chuyển sang m | Kiểm tra source file units, Convert Units và kích thước Scene |
| Nhân vật chỉ cao 0,018 units | Convert Units đã đúng nhưng lại scale 0,01 | Bỏ bước chuyển trùng, xác minh importer và instance |
| Mesh nằm ngang hoặc nhìn sang bên | Khác Up/Forward, axis conversion không khớp | Kiểm tra export axes, Bake Axis Conversion, root/visual |
| Root rotation lạ (ví dụ bù 90°) | Importer dùng Transform bù axis thay vì bake vào asset | Kiểm tra root Transform; chọn policy nhất quán cho prefab |
| Bắn đạn lệch hướng so với mặt nhân vật | Visual/model forward khác root/socket forward | Chuẩn hóa +Z gameplay, đo Transform.forward và socket |
| Animation bước lùi hoặc root motion quá xa | Clip/model có scale/axis/root khác nhau | Xác minh DCC rig, Rig tab, Bake Axis, root motion clips |
| Collider xuyên vào mesh hoặc quá rộng | Mesh bị scale không đồng nhất, collider không được cập nhật | Giữ physics root scale chuẩn; chỉnh kích thước Collider |
| Skinned mesh bị biến dạng sau Apply Scale | Freeze scale rig sai thời điểm, bind pose bị phá | Sửa workflow DCC, kiểm tra rig/animation trước khi reexport |
| Model giống “đúng” trong một prefab nhưng sai ở prefab khác | Fix bằng Transform instance thay vì import thống nhất | Audit import, prefab overrides và asset references |
| Parent scale khác nhau làm model con méo | Non-uniform parent + child rotation gây shear | Tránh hierarchy skew, tách visual khỏi physics |
| Z-fighting hoặc camera clipping ở scene khổng lồ | World scale vượt xa giả định, near/far thiếu hợp lý | Chọn lại đơn vị, camera clipping range và scene scale |
| Sprite 2D quá nhỏ/lớn | Pixels Per Unit không khớp với dự án | Đổi Sprite import PPU hoặc quy ước 2D thay vì FBX settings |
| Hàng loạt asset bị sai sau “chuẩn hóa” | Script/preset ép cùng scale cho FBX có metadata khác | Audit và test mẫu từng nguồn trước khi áp hàng loạt |

## 14. Ghi nhớ và tài liệu chính thức

**Cấu hình scale, trục và đơn vị đo là việc thiết kế pipeline asset**, không chỉ chỉnh một số trong Inspector. Hãy đưa ra các quyết định theo thứ tự:

1. **Quy ước chung:** trong scene 3D, dùng khoảng **1 unit = 1 mét**, +Y up và +Z forward.
2. **DCC/export:** dựng đúng kích thước, giữ metadata, xác định trục và pivot, đặc biệt cẩn trọng với skeleton.
3. **Model Importer:** cho Unity chuyển đơn vị và trục **một lần** bằng thiết lập phù hợp; xác nhận lại khi reimport.
4. **Prefab/scene:** giữ root gameplay scale ổn định, đo kích thước world và thử Collider, NavMesh, animation và vũ khí.
5. **Validation:** dùng reference cube, probe runtime, audit Editor và kiểm thử scene trước khi nhân bản prefab hoặc build.

Một model có **Transform scale 1** vẫn có thể sai kích thước nếu hình học nguồn hoặc importer sai; một model **trông đúng chiều cao** vẫn có thể sai trục root hoặc root motion. Đánh giá phải bao gồm **kích thước, hướng, hierarchy và hành vi**, không chỉ hình ảnh preview.

### Tài liệu Unity chính thức

- [Unity 6 — Model tab Import Settings](https://docs.unity.com/en-us/engine/6000.0/manual/assets-and-media/asset-types/models/importing/fbximporter-model)
- [Unity 6 — Preparing model files for export](https://docs.unity.com/en-us/engine/6000.3/manual/assets-and-media/asset-types/models/creating-dccassets/preparing)
- [Unity 6 — ModelImporter API](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/modelimporter)
- [Unity 6 — Transform component](https://docs.unity.com/en-us/engine/6000.3/manual/working-with-gameobjects/transforms/class-transform)
- [Unity 6 — Rig tab Import Settings](https://docs.unity.com/en-us/engine/6000.6/manual/assets-and-media/asset-types/models/importing/fbximporter-rig)
- [Unity Scripting API — Transform.lossyScale](https://docs.unity3d.com/ScriptReference/Transform-lossyScale.html)
- [Unity Scripting API — Renderer.bounds](https://docs.unity3d.com/ScriptReference/Renderer-bounds.html)
- [Unity Scripting API — TextureImporter.spritePixelsPerUnit](https://docs.unity3d.com/ScriptReference/TextureImporter-spritePixelsPerUnit.html)
