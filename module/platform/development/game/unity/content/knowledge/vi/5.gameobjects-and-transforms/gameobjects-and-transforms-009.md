# Thiết kế hierarchy dễ đọc và phù hợp chi phí cập nhật trong Unity

> **Chương:** GameObject và Transform  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab; lập trình hành vi bằng C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế cây GameObject có tên rõ ràng, nhóm theo trách nhiệm và xác định được vị trí của các prefab, component và đối tượng sinh động.
2. Giải thích tác động của quan hệ cha–con lên `Transform`, trạng thái active, scene/prefab, collider, UI và các script.
3. Phân biệt `position`/`rotation` với `localPosition`/`localRotation`; chọn đúng `Transform.SetParent` và đối số `worldPositionStays` khi đổi cha.
4. Phát hiện những thao tác có thể tạo chi phí cập nhật: chuyển động của cha có nhiều hậu duệ, đổi cha liên tục, tìm đối tượng lặp lại, layout rebuild và quá nhiều callback `Update`.
5. Cân bằng khả năng đọc hierarchy với hiệu năng bằng **đo trên thiết bị đích**, dùng Profiler và so sánh trước/sau trong cùng điều kiện.
6. Refactor một hierarchy phức tạp mà vẫn giữ tham chiếu prefab, animation, vật lý, UI và hành vi gameplay.

## 1. Hierarchy là một phần của thiết kế hệ thống

Trong Unity, mỗi `GameObject` có một `Transform` (đối tượng UI thường dùng `RectTransform`). Cửa sổ **Hierarchy** trình bày cấu trúc các GameObject đang thuộc scene. Quan hệ cha–con không chỉ phục vụ sắp xếp: nó xác định cách biến đổi vị trí, xoay, scale và trạng thái hoạt động được truyền từ cha xuống con.

Ví dụ một game có nhân vật, kẻ địch, các điểm phát hiệu ứng, camera, địa hình và HUD. Nếu mọi GameObject cùng nằm ở root scene với tên `Cube (1)`, `Empty (7)`, `Object`, người mới khó nhận biết đối tượng nào thuộc hệ thống nào. Nếu ngược lại, mọi thứ được đưa sâu vào nhiều lớp Empty GameObject chỉ để “đẹp cây”, việc di chuyển cha, đổi parent, sửa prefab hoặc layout UI có thể gây thêm công việc không cần thiết.

Mục tiêu là tạo một hierarchy:

- **Dễ hiểu:** nhìn vào tên và quan hệ là đoán được vai trò, phạm vi và đối tượng sở hữu.
- **Đúng về hành vi:** chỉ các đối tượng thực sự cần thừa hưởng transform/active/lifecycle mới nằm dưới cha tương ứng.
- **Ổn định với prefab:** cấu trúc đủ nhất quán để designer đổi model, VFX hoặc collider mà ít phá mã C# và override.
- **Phù hợp với chi phí cập nhật:** phần cần chuyển động hoặc rebuild thường xuyên không vô tình kéo theo hàng trăm đối tượng không liên quan.
- **Đo kiểm được:** có cách xác định chi phí CPU, UI, physics, animation và memory trên build mục tiêu.

**Nguyên tắc trung tâm:** **Quan hệ cha–con phải thể hiện một quan hệ sở hữu hoặc thừa hưởng biến đổi thực sự.** Không tạo cấp cha chỉ vì muốn thụt dòng đẹp, và cũng không làm phẳng mọi thứ chỉ để giảm số lượng cấp.

## 2. Một cấu trúc scene dễ đọc

### 2.1. Đề xuất cho scene gameplay đơn giản

```text
ArenaScene
├── _SceneContext
│   ├── GameFlow
│   ├── EnemySpawner
│   └── AudioSceneController
├── Environment
│   ├── StaticGeometry
│   ├── Decorations
│   └── Navigation
├── Actors
│   ├── Player_Root                 (prefab instance)
│   └── Enemies                     (container cho enemy được spawn)
├── Effects
│   ├── OneShotEffects
│   └── PooledEffects
├── Cameras
│   └── GameplayCamera
└── UI
    ├── HUD_Canvas
    └── PauseMenu_Canvas
```

Đây là **ví dụ tổ chức**, không phải một chuẩn bắt buộc của Unity. Một dự án có thể thay `Actors` bằng `Units`, tách scene giao diện khỏi gameplay hoặc dùng bootstrap scene và additive scene. Điều cần giữ là quy ước rõ ràng và dễ lặp lại giữa các scene.

Các vị trí có chủ đích:

| Nhánh | Trách nhiệm | Lưu ý về chi phí |
| --- | --- | --- |
| `_SceneContext` | Component điều phối và tham chiếu theo scene. | Không dùng làm cha của toàn bộ gameplay chỉ vì các script cần truy cập hệ thống. |
| `Environment` | Địa hình, bề mặt tĩnh, đạo cụ và điều hướng. | Đồ vật tĩnh không nên đi theo một cha bị di chuyển thường xuyên. |
| `Actors` | Nhân vật và các thực thể sinh động. | Có thể là container đứng yên; mỗi nhân vật tự quản lý transform của mình. |
| `Effects` | VFX và các đối tượng hiệu ứng có vòng đời ngắn. | Có thể chia một vùng pool; tránh đổi parent liên tục nếu không có nhu cầu. |
| `Cameras` | Camera và rig camera. | Camera có thể theo target bằng reference, không nhất thiết phải là con Player. |
| `UI` | Canvas, HUD, menu và overlay. | Các phần thay đổi thường xuyên có thể tách để giảm vùng UI cần rebuild. |

**Container đứng yên** như `Actors` chủ yếu giúp tổ chức. Nếu di chuyển, xoay hoặc scale `Actors`, mọi hậu duệ sẽ thừa hưởng biến đổi mới — có thể làm toàn bộ enemy, người chơi và collider thay đổi ngoài ý muốn. Vì vậy đừng dùng container tổ chức làm “tay cầm điều khiển cả scene” nếu hành vi đó không được thiết kế từ đầu.

### 2.2. Đề xuất cho một prefab nhân vật

```text
Player_Root                   (vị trí và hướng gameplay)
├── VisualRoot                (model, sprite, animator hoặc rig)
│   ├── MeshOrSprite
│   └── WeaponSocket
├── HitboxGroup               (các hitbox riêng nếu gameplay cần)
├── VFXAnchors
│   ├── FootstepAnchor
│   └── DamageAnchor
└── UIAnchor                  (điểm gắn thanh máu trong thế giới)
```

Một cấu hình hợp lý: `Player_Root` chứa script điều khiển, collider và `Rigidbody`/`Rigidbody2D` nếu chuyển động dùng physics; `VisualRoot` chỉ lo xoay/hướng nhìn/animation hình ảnh; `WeaponSocket` là điểm gắn vũ khí; `UIAnchor` cung cấp tọa độ thế giới để HUD bám theo. **Không đặt mọi collider vào một tầng cha chỉ theo lý do thẩm mỹ:** collider và Rigidbody phải được sắp đặt theo hệ thống vật lý đang dùng.

Tách visual khỏi gameplay root giúp nhân vật có thể xoay model để nhìn mục tiêu mà không đổi hướng collider hoặc logic dịch chuyển. Tuy nhiên, skeleton và bone của rig animation là một dạng hierarchy sâu **có mục đích kỹ thuật**; không được tự ý làm phẳng vì sợ số lượng Transform.

### 2.3. Đặt tên theo trách nhiệm, không theo hình dạng ngẫu nhiên

| Tên khó hiểu | Tên đề xuất | Vì sao rõ hơn? |
| --- | --- | --- |
| `Empty (3)` | `ProjectileSpawnPoint` | Thể hiện chính xác chức năng của Transform. |
| `Cube_2` | `Wall_North_Collider` | Nêu vị trí và vai trò collision. |
| `Object/Child/Child2` | `Player_Root/VisualRoot/WeaponSocket` | Người mở prefab biết điểm nào phục vụ hệ thống nào. |
| `Panel (8)` | `InventoryPanel` | Dễ tìm khi kiểm tra UI. |
| `Audio` chứa cả manager và SFX tạm | `AudioSceneController` và `OneShotEffects` | Phân biệt thành phần quản lý với đối tượng sinh ra rồi hủy. |

Tên nên phản ánh **mục đích ổn định** của GameObject. Không nên hard-code tên hierarchy làm hợp đồng chính của gameplay. Ví dụ `GameObject.Find("Player_Root")` có thể hỏng khi designer đổi tên prefab hoặc người chơi được spawn muộn; nên dùng serialized reference, factory hoặc cơ chế đăng ký do dự án thiết kế.

## 3. Quan hệ Transform: local, world và kế thừa từ cha

### 3.1. Vị trí và hướng của con

Unity cung cấp:

- `transform.position`: vị trí **world space**.
- `transform.localPosition`: vị trí tương đối với **parent Transform** (với root thì tương ứng world space).
- `transform.rotation`: rotation trong **world space**.
- `transform.localRotation`: rotation tương đối với cha.
- `transform.localScale`: scale tương đối với cha. `transform.lossyScale` là đại lượng xấp xỉ world scale và có giới hạn khi các phép biến đổi tạo shear.

Xét một cây đơn giản, khi không có rotation và scale khác `(1,1,1)`:

```text
Parent.position      = (10, 0, 0)
└── Child.localPosition = (2, 0, 0)
    Child.position      = (12, 0, 0)
```

Nếu Parent di chuyển tới `(15,0,0)` mà Child giữ `localPosition = (2,0,0)`, Child sẽ có world position `(17,0,0)`. Khi Parent xoay hoặc scale, world position của Child cũng chịu ảnh hưởng; **không thể luôn tính world position bằng phép cộng hai vector** như ví dụ đơn giản này.

Muốn đổi tọa độ có hệ thống, dùng:

```csharp
// Các dòng minh họa được gọi khi đã có parent và child:
Vector3 worldPoint = parent.TransformPoint(child.localPosition);
Vector3 localPoint = parent.InverseTransformPoint(worldPoint);

Vector3 worldDirection = parent.TransformDirection(Vector3.forward);
```

`TransformPoint` và `InverseTransformPoint` có xét cả vị trí/rotation/scale. `TransformDirection` chỉ chuyển **hướng**, không làm đổi độ dài do scale. Chọn đúng API theo việc đang xử lý **điểm**, **hướng** hay **vector chịu scale**.

### 3.2. Reparent không đơn thuần là kéo một hàng trong Hierarchy

Khi đổi cha:

```csharp
child.SetParent(newParent, worldPositionStays: true);
```

Unity cố gắng duy trì vị trí, hướng và tỉ lệ trong **world space** khi đổi parent; các giá trị local có thể đổi.

```csharp
child.SetParent(newParent, worldPositionStays: false);
```

Các giá trị local được giữ lại; world transform có thể đổi theo cha mới. Khi tác động của non-uniform scale, rotation và shear phức tạp, không giả định mọi biến đổi có thể được tái tạo chính xác bằng local TRS; cần nhìn lại kết quả trực tiếp trong scene.

| Nhu cầu | Gợi ý thao tác | Điểm cần kiểm tra |
| --- | --- | --- |
| Chuyển vật thể sang container khác nhưng giữ nguyên vị trí trong thế giới | `SetParent(container, true)` | Scale, collider, Rigidbody, animation và reference trong prefab. |
| Gắn hiệu ứng vào socket và muốn nó ở đúng offset local | `SetParent(socket, false)`, đặt `localPosition`/`localRotation` theo ý định | Socket có scale/rotation đặc biệt không? |
| Tháo vũ khí khỏi tay và thả vào scene | `SetParent(worldRoot, true)`, sau đó thiết lập physics theo gameplay | Vũ khí có còn script theo tay hoặc state cũ không? |
| Đưa đối tượng về pool có parent riêng | Disable/cleanup theo thiết kế, rồi `SetParent(poolRoot, ...)` | Có mất reference sự kiện, trạng thái active hoặc world pose không? |

Trong C#, `Transform.SetParent` có overload nhận parent và đối số `worldPositionStays`; nên truyền đối số này **tường minh** ở chỗ có yêu cầu không gian cụ thể, để reviewer biết hành vi mong muốn.

### 3.3. Scale của cha là quyết định kiến trúc

Đổi `localScale` của cha có thể làm con bị co giãn theo, ảnh hưởng mesh, collider, một số animation và cảm giác điều khiển. Scale không đồng đều như `(2,1,0.5)` khi kết hợp rotation có thể tạo biến đổi khó dự đoán đối với child.

Khuyến nghị thực tế: ưu tiên giữ **root vật lý/gameplay ở scale (1,1,1)** khi điều kiện dự án cho phép; điều chỉnh kích cỡ model ở `VisualRoot` hoặc import settings. Không đặt scale của hệ thống chung như `Actors` thành `0.01` để sửa vấn đề kích cỡ của riêng một model. Khi cần scale khác 1, kiểm tra Rigidbody/collider, animation, camera và VFX trên player build.

## 4. Tại sao hierarchy ảnh hưởng chi phí cập nhật?

### 4.1. Di chuyển một Transform có thể làm thay đổi nhiều hậu duệ

World transform của một child phụ thuộc vào world transform của cha. Khi cha thay đổi vị trí/rotation/scale, những child chịu ảnh hưởng có thể cần cập nhật dữ liệu transform để render, culling, physics hoặc hệ thống đọc tọa độ. Unity có cơ chế tối ưu và đánh dấu dữ liệu cần tính lại, vì thế **không có công thức đơn giản “mỗi cấp = X mili giây”**. Nhưng một cha di chuyển với rất nhiều hậu duệ là một trường hợp nên đưa vào phép đo.

```text
Scene
└── MovingPlatform
    ├── Decoration_A
    ├── Decoration_B
    ├── NPC_01
    ├── NPC_02
    └── ... 300 child / grandchild
```

Nếu platform thật sự mang theo mọi thứ, quan hệ này có thể đúng. Nếu NPC chỉ cần đứng độc lập trong thế giới và platform không chở NPC, đặt chúng dưới MovingPlatform tạo một **phụ thuộc biến đổi không cần thiết**.

Trường hợp ngược lại cũng có thật: khi một tàu hoặc đoàn xe có rất nhiều bộ phận **phải cùng chuyển động**, để chúng dưới một Transform cha có thể làm code đơn giản hơn so với cập nhật riêng vị trí từng chi tiết. Mục tiêu không phải “ít child nhất”; mục tiêu là **ít thao tác dư thừa nhất cho hành vi mong muốn**.

### 4.2. Tác động của depth, breadth và tần suất thay đổi

Một phép đánh giá sơ bộ có thể xét:

| Yếu tố | Câu hỏi hữu ích | Hướng xử lý nếu thấy vấn đề |
| --- | --- | --- |
| **Depth** (độ sâu) | Một visual/Collider đang phụ thuộc bao nhiêu cấp cha có rotation/scale? | Bỏ các pivot trung gian không mang ý nghĩa; giữ bone/rig cần thiết. |
| **Breadth** (số hậu duệ) | Parent bị di chuyển thường xuyên có đang mang hàng trăm object không liên quan? | Tách static/world object ra khỏi parent đang chuyển động. |
| **Mutation rate** | Bao nhiêu lần `position`, `rotation`, `scale`, `SetParent` bị sửa mỗi frame? | Gom cập nhật có lý do; bỏ cập nhật giá trị không đổi và reparent liên tục. |
| **Consumers** | Sau mỗi thay đổi Transform, physics, animation, UI, renderer nào cần phản ứng? | Xác định chi phí thật bằng Profiler và dấu mốc cụ thể. |
| **Lookup/traversal** | Script có liên tục tìm con bằng tên, lặp qua toàn bộ hậu duệ không? | Cache reference hoặc danh sách; cập nhật khi spawn/despawn. |
| **Activation** | Một parent thường xuyên `SetActive` làm bao nhiêu MonoBehaviour con bật/tắt? | Chỉ bật/tắt đúng vùng; tránh cascade sự kiện ngoài mong muốn. |

Không nên ra quyết định chỉ dựa vào số object trong Hierarchy. Hai scene có cùng 500 GameObject có thể có chi phí rất khác nếu một scene chủ yếu đứng yên và scene kia liên tục đổi parent, tạo UI layout hoặc chạy script mỗi frame.

### 4.3. Một số chi phí dễ bị nhầm là “Transform nặng”

- **Nhiều script `Update`:** mỗi `MonoBehaviour` có logic `Update` trên thành phần active, enabled cần được gọi; hãy xét chi phí logic và số callback, không chỉ Transform.
- **Physics:** việc thay đổi transform của Rigidbody/collider không đúng đường physics có thể tạo đồng bộ và tính toán bổ sung; dùng API vật lý thích hợp.
- **Animation:** bộ xương có hierarchy sâu là cấu trúc cần thiết cho skinning; chi phí liên quan Animator, animation và rig, không chỉ độ sâu của tên trong Hierarchy.
- **UI:** đổi `RectTransform` trong nhóm có Layout Group/Content Size Fitter hoặc nội dung động có thể dẫn đến layout/Canvas rebuild.
- **Rendering:** mesh, material, shader, ánh sáng, overdraw và draw calls vẫn có thể là nút thắt dù hierarchy rất phẳng.
- **Asset lifecycle:** `Instantiate`/`Destroy` thường xuyên kéo theo chi phí tạo/hủy component và bộ nhớ; pooling giúp khi phù hợp nhưng cần quản lý reset đúng cách.

Vì vậy, “Hierarchy quá sâu” là **giả thuyết cần kiểm chứng**, không phải chẩn đoán đủ bằng chứng.

## 5. Những mẫu thiết kế thường hữu ích

### 5.1. Tách root gameplay và root hình ảnh

Một game 3D có character đứng ở vị trí world do controller/physics quyết định, nhưng model phải xoay mượt theo hướng ngắm. Nếu xoay cả root, collider, vùng trigger, hướng đi và dữ liệu mạng có thể bị ảnh hưởng. Ta có thể tạo:

```text
Character_Root (Rigidbody/Controller/logic)
├── VisualRoot (mesh, sprite, rig)
│   └── WeaponSocket
└── TargetAnchor
```

Ví dụ script quay riêng model trong visual root:

```csharp
using UnityEngine;

public sealed class CharacterVisualTurn : MonoBehaviour
{
    [SerializeField] private Transform visualRoot;
    [SerializeField, Min(0f)] private float degreesPerSecond = 90f;

    private void Awake()
    {
        if (visualRoot == null)
        {
            Debug.LogError("Thiếu VisualRoot trên prefab.", this);
            enabled = false;
        }
    }

    private void Update()
    {
        // Chỉ xoay visual, không đổi Transform gameplay root.
        visualRoot.Rotate(
            Vector3.up,
            degreesPerSecond * Time.deltaTime,
            Space.Self);
    }
}
```

Script này minh họa **ranh giới sở hữu Transform**, không phải hệ điều khiển hoàn chỉnh. Trong game thực, hướng nhìn thường được suy từ input, vận tốc, mục tiêu hoặc animation thay vì xoay liên tục. Đặt script lên root, gán child `VisualRoot` trong Inspector; kiểm tra collider, VFX socket và animation có hướng đúng sau khi xoay.

Không đặt toàn bộ kẻ địch và môi trường làm con của visual root chỉ vì chúng cùng xuất hiện trong khung hình.

### 5.2. Socket tường minh cho vật thể gắn vào nhân vật

Khi gắn vũ khí, đèn pin hoặc hiệu ứng lên nhân vật, dùng child socket có tên ổn định:

```text
Player_Root
└── VisualRoot
    └── Rig
        └── RightHand
            └── WeaponSocket
                └── Sword_Visual
```

Code minh họa việc gắn một instance đã tồn tại vào socket:

```csharp
using UnityEngine;

public sealed class WeaponAttachment : MonoBehaviour
{
    [SerializeField] private Transform weaponSocket;

    public void Attach(Transform weaponVisual)
    {
        if (weaponSocket == null || weaponVisual == null)
        {
            Debug.LogError("Không thể gắn vũ khí: thiếu reference.", this);
            return;
        }

        weaponVisual.SetParent(weaponSocket, worldPositionStays: false);
        weaponVisual.localPosition = Vector3.zero;
        weaponVisual.localRotation = Quaternion.identity;
        weaponVisual.localScale = Vector3.one;
    }
}
```

Điều kiện của ví dụ: prefab visual có pivot và kích thước phù hợp socket. Trong sản phẩm thật, có thể dùng offset theo từng loại vũ khí. Nếu đối tượng đang mang Rigidbody động, phải **thiết kế lại state physics** trước khi gắn vào tay; không mặc định reparent một Rigidbody động vào bone rồi tiếp tục điều khiển bằng transform mỗi frame.

### 5.3. Container cho đối tượng sinh động: giữ nguyên world space khi cần

Khi spawn enemy vào một nhánh `Enemies` **đứng yên**, có thể tạo prefab trực tiếp dưới parent:

```csharp
using UnityEngine;

public sealed class EnemySpawner : MonoBehaviour
{
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField] private Transform enemiesRoot;

    public GameObject SpawnAt(Vector3 worldPosition)
    {
        if (enemyPrefab == null || enemiesRoot == null)
        {
            Debug.LogError("Spawner thiếu prefab hoặc container.", this);
            return null;
        }

        // Vị trí/rotation truyền vào là trong world space.
        return Instantiate(
            enemyPrefab,
            worldPosition,
            Quaternion.identity,
            enemiesRoot);
    }
}
```

Code dùng overload `Instantiate(original, position, rotation, parent)`. Container `enemiesRoot` được thiết kế ở world position/rotation/scale phù hợp, thường là identity và **không di chuyển** trong runtime. Nếu vô tình scale hoặc di chuyển container, enemy sẽ thừa hưởng biến đổi; chính hành vi này có thể làm collider/AI hoạt động sai. Nếu game có nhiều arena hoặc đối tượng cần được chuyển scene, hãy xác định ownership và vòng đời rõ ràng.

Nếu dùng pool, khởi tạo/cấp reference ở bước spawn và reset/unsubscribe ở bước despawn; không thể coi việc đổi parent sang `PooledObjects` là đã tự động reset toàn bộ component.

### 5.4. Chỉ cache thứ thật sự ổn định

Không nên lặp tìm child theo tên mỗi frame:

```csharp
// Phản ví dụ: vừa phụ thuộc tên, vừa tìm lặp lại.
private void Update()
{
    Transform socket = transform.Find("VisualRoot/WeaponSocket");
    if (socket != null)
        socket.localRotation = Quaternion.identity;
}
```

Nếu socket là thành phần cố định của prefab, tốt hơn là khai báo:

```csharp
[SerializeField] private Transform weaponSocket;

private void Awake()
{
    if (weaponSocket == null)
        Debug.LogError("Prefab thiếu WeaponSocket.", this);
}
```

`transform.Find` không phải API tìm kiếm toàn project; nó phụ thuộc đường dẫn child và tên cụ thể. `GetComponentsInChildren<T>()` phù hợp với một số bước khởi tạo/đăng ký, nhưng tránh gọi mỗi `Update` nếu kết quả chỉ thay đổi khi spawn/despawn. Khi hierarchy có thể thay đổi, **cache phải được cập nhật cùng thay đổi đó**; cache một lần trong `Awake` không tự biết child mới được thêm.

Không nên thay thế mọi truy vấn bằng một “global manager” chứa mọi Transform nếu như thế tạo coupling khó bảo trì. Serialized reference, API đăng ký trong factory hoặc một danh sách quản lý theo phạm vi scene thường đủ dùng.

## 6. Những lỗi tổ chức khiến cập nhật trở nên đắt hoặc khó dự đoán

### 6.1. Dùng parent động để nhóm các đối tượng độc lập

Ví dụ sai về ý nghĩa:

```text
MovingBoss_Root
├── BossModel
├── ArenaLights
├── StaticWalls
└── EnemySpawner
    └── AllEnemies
```

Khi boss di chuyển, đèn, tường và enemy cũng nhận biến đổi từ boss — dù chúng không thuộc cơ thể boss. Phương án nên cân nhắc:

```text
Arena
├── Boss_Root (chỉ các thành phần thật sự đi theo Boss)
│   ├── BossModel
│   └── AttackAnchors
├── ArenaLights
├── StaticWalls
└── EnemySpawner
    └── Enemies
```

**Chỉ tách** những gì không cần theo boss. Các điểm phát đạn gắn trên tay boss phải đi theo boss và nên được giữ dưới xương/socket thích hợp.

### 6.2. Quá nhiều parent chỉ để phân cấp thư mục

Các chuỗi `Root/FolderA/FolderB/SubFolder/Group/Holder/Model` không tự tạo logic hữu ích nếu phần lớn nút chỉ là Empty GameObject và không giữ trách nhiệm/transform khác biệt. Nhược điểm là designer phải mở nhiều tầng, code phụ thuộc đường dẫn sâu, việc đổi parent nhiều nơi và khó xác định transform nào đang gây offset.

Khi refactor, có thể bỏ **một số** lớp holder không mang chức năng; đồng thời kiểm tra:

- Prefab override và serialized reference có còn trỏ đúng object không?
- Animation clips có đường dẫn binding phụ thuộc hierarchy cũ không?
- Script có lưu child path/child index không?
- Bone, constraint, particle system, collider, navigation link, UI anchor có chịu tác động không?
- Vị trí, rotation, scale trước/sau có giữ đúng trong world space không?

**Đừng xóa một lớp parent chỉ vì nó rỗng về component:** nó có thể là một pivot quan trọng cho animation, socket hoặc một điểm đổi hệ tọa độ.

### 6.3. Đổi parent hoặc sibling order liên tục

Gọi `SetParent`, `DetachChildren`, `SetSiblingIndex` hoặc thêm/bớt hàng trăm child mỗi frame có thể làm hệ thống phải xử lý cấu trúc và các biến đổi đi kèm. Với UI, đổi sibling order và RectTransform trong vùng layout có thể kéo theo cập nhật layout/batching.

Hãy tự hỏi: có thật sự cần đổi quan hệ sở hữu mỗi frame hay chỉ cần cập nhật vị trí/hiển thị? Nếu chỉ để object trông đứng trước object khác trong UI, cân nhắc thiết kế layer/Canvas hoặc sắp xếp theo sự kiện thay đổi; nếu chỉ theo target, dùng reference và update tọa độ theo nhu cầu.

Không có quy tắc cấm `SetParent`. Spawn, equip/unequip, thả vật thể và object pooling là các thời điểm hợp lý để dùng nó. Vấn đề là **tần suất, số hậu duệ và các hệ thống bị kéo theo**.

### 6.4. Dùng `SetActive` lên parent quá rộng

Một child có thể có `activeSelf = true` nhưng `activeInHierarchy = false` nếu parent không active. Vì vậy:

```csharp
// Ví dụ parent đang bị tắt:
Debug.Log(child.gameObject.activeSelf);        // Có thể true.
Debug.Log(child.gameObject.activeInHierarchy); // False.
```

Khi gọi `SetActive(false)` lên một parent, các component con chịu tác động đến trạng thái active trong hierarchy: callback `OnDisable`, logic `Update`, renderer, collider và các hệ thống khác có thể thay đổi tùy component. Khi bật lại có thể phát sinh `OnEnable` của nhiều script.

Tắt cả `Actors` để ẩn **một** enemy sẽ vô tình dừng toàn bộ các nhân vật bên dưới. Nếu chỉ cần tắt một hiệu ứng, tắt đúng GameObject hiệu ứng. Nếu cần tạm ngừng gameplay nhưng vẫn hiển thị UI/animation, xác định cơ chế pause phù hợp thay vì tắt tùy tiện cả scene root.

### 6.5. Tự ý reparent Rigidbody hoặc Collider

Với đối tượng physics, quan hệ cha–con có ý nghĩa đối với collider, Rigidbody và cách hệ thống physics đồng bộ transform. Một số lỗi thường gặp:

- Đặt Rigidbody động làm con của một parent được di chuyển bằng `transform.position` mỗi frame rồi mong collision hoạt động chính xác.
- Scale không đồng đều lên parent chứa Collider, gây kích cỡ/va chạm khác dự kiến.
- Di chuyển từng bone/collider theo animation nhưng cũng gắn Rigidbody không theo cấu trúc ragdoll đúng.
- Reparent khi equip/unequip mà không chuyển chế độ kinematic/collision và không reset vận tốc theo thiết kế.

Với Rigidbody **kinematic**, thường dùng các API physics thích hợp như `Rigidbody.MovePosition`/`MoveRotation` trong `FixedUpdate` cho chuyển động được điều khiển; với Rigidbody động, ưu tiên cơ chế vận tốc/lực và không tùy tiện ghi transform mỗi frame. Cấu hình chính xác phụ thuộc loại game 2D/3D và controller; hãy kiểm chứng trong Physics Debugger/Profiler và player build.

## 7. Riêng với UI: Hierarchy của RectTransform và Canvas

Một menu hoặc HUD thường có nhiều GameObject dạng UI:

```text
HUD_Canvas
├── StaticFrame
│   ├── Background
│   └── DecorativeBorder
└── DynamicHUD
    ├── HealthBar
    ├── AmmoCounter
    └── QuestTracker
```

`RectTransform` chịu anchor, pivot, kích thước và layout. Một thay đổi văn bản, kích thước, parent hoặc vị trí có thể khiến hệ thống layout và Canvas xử lý lại vùng liên quan. Nếu mọi thứ nằm trong một Canvas lớn, nội dung động có thể làm phát sinh công việc đáng kể; **tách các Canvas theo tần suất thay đổi** đôi khi giúp giảm phần phải rebuild.

Ví dụ:

```text
UI
├── BackgroundCanvas    (thành phần hiếm thay đổi)
└── HUDCanvas           (máu, đạn, đồng hồ thường xuyên đổi)
```

Đây là hướng thử nghiệm, **không phải lời hứa giảm CPU trong mọi game**. Nhiều Canvas cũng có chi phí batching và draw call riêng. Hãy đo bằng **Unity Profiler** các phần Canvas/Layout/Rendering, xem số lần rebuild và tổng frame time.

Đối với `HorizontalLayoutGroup`, `VerticalLayoutGroup`, `GridLayoutGroup`, `ContentSizeFitter`:

- Đừng thay đổi độ rộng/chiều cao, sibling index hoặc số lượng phần tử mỗi frame nếu nội dung thực tế không đổi.
- Cân nhắc chỉ rebuild khi một item được thêm/bớt hoặc giá trị UI thay đổi.
- Hạn chế layout lồng quá nhiều tầng khi không mang giá trị trình bày.
- Khi UI dùng world-space Canvas đi theo nhân vật, kiểm tra số lượng canvas, chữ, kích thước và mức độ cập nhật trên thiết bị yếu.

Với UI, số lượng cấp trong hierarchy chỉ là một biến; kết quả thực tế chịu tác động bởi **Canvas grouping, layout, text và graphics**.

## 8. Mẫu quy trình refactor hierarchy an toàn

Khi scene đã có nhiều prefab, script và animation, thay đổi cấu trúc cần kiểm soát hơn một thao tác kéo thả.

### Bước 1 — Ghi lại trạng thái và ranh giới sở hữu

Tạo một nhánh phiên bản hoặc bản sao project phù hợp với quy trình của nhóm. Ghi tên scene/prefab, bản Unity, cấu hình pipeline, những object có Rigidbody, Animator, Canvas, script tham chiếu và các đối tượng sinh lúc runtime.

Chọn **một vấn đề cụ thể**: ví dụ `Boss_Root` đang làm toàn bộ ánh sáng arena di chuyển; hoặc HUD dynamic và static cùng một Canvas có rebuild lớn. Nếu hiệu năng đang ổn, đừng refactor hàng loạt mà không có nhu cầu đo được.

### Bước 2 — Vẽ trước cây dự kiến

Phân loại quan hệ:

| Quan hệ thực sự | Nên làm cha–con? | Lý do |
| --- | --- | --- |
| Vũ khí gắn vào xương tay nhân vật | Thường **có** | Phải thừa hưởng chuyển động tay. |
| Điểm phát hiệu ứng ở chân nhân vật | Thường **có** | Theo vị trí/hướng nhân vật. |
| Toàn bộ enemy dưới boss | Thường **không** | Enemy độc lập và không nên thừa hưởng chuyển động boss. |
| Các enemy dưới container `Enemies` đứng yên | Có thể **có** | Thuận tiện tổ chức, không có transform cập nhật theo gameplay. |
| Camera theo player | **Tùy thiết kế** | Gắn trực tiếp khi cần local transform; tham chiếu và follow khi cần camera độc lập. |
| HUD overlay và world-space thanh máu | Thường **tách** | Khác hệ tọa độ, tần suất update và yêu cầu Canvas. |

### Bước 3 — Sửa từng prefab/scene có chủ đích

1. Đổi tên GameObject theo chức năng, không dùng tên chung hoặc thứ tự sinh động làm API.
2. Di chuyển những object cần tách tới parent phù hợp, lựa chọn `worldPositionStays` rõ ràng.
3. Xác minh local/world transform, collider, layer, tag, active state và render behavior.
4. Kiểm tra prefab overrides, animation bindings, Timeline nếu có, script reference và serialize data.
5. Với object spawn runtime, cập nhật factory/pool để tạo dưới container mới; không sửa mỗi lần `Update` bằng một lệnh `SetParent` bù đắp.

### Bước 4 — Đo lại, so sánh với baseline

Tạo một cảnh thử có thể lặp lại: cùng camera, số enemy, animation, hiệu ứng, độ phân giải và chất lượng. Chạy build trên **thiết bị đích**, ghi lại frame time và những vùng CPU/GPU liên quan trước và sau thay đổi. Nếu kết quả không tốt hơn, xem lại giả thuyết thay vì tiếp tục xóa parent theo cảm tính.

### Bước 5 — Kiểm tra hành vi và rollback

Thử Play Mode, chuyển scene, respawn, spawn enemy, pause/unpause, UI, save/load và build thực tế. Mọi thay đổi ảnh hưởng prefab/scene cần được đưa vào version control theo quy trình của nhóm. Nếu reparent làm animation hoặc physics hỏng, có thể hoàn nguyên thay đổi có kiểm soát.

## 9. Đo hiệu năng bằng Profiler thay vì đếm số node

### 9.1. Câu hỏi trước khi tối ưu

**Mục tiêu FPS** giúp xác định ngân sách thời gian: 60 FPS tương ứng khoảng `1000 / 60 ≈ 16,7 ms/frame`; 30 FPS khoảng `33,3 ms/frame`. Đây là thời gian cho **toàn bộ frame**, không phải phần được “cấp riêng” cho Transform. Hãy đo cả p95 hoặc mức khung hình chậm, không chỉ trung bình.

Trước khi sửa hierarchy, hỏi:

1. Bottleneck thực sự nằm ở main thread, render thread, GPU, physics hay UI?
2. Có tăng chi phí khi parent di chuyển hay chỉ khi số enemy/mesh tăng?
3. Sau khi chuyển parent, có thay đổi culling, batching, UI layout hoặc script callback không?
4. Hiệu ứng có thấy trên máy yếu nhất được hỗ trợ không?
5. Scene thử có đại diện cho cảnh đông đối tượng/hiệu ứng cao điểm của game không?

### 9.2. Những công cụ và dấu vết cần đối chiếu

| Công cụ | Dùng để kiểm tra | Cách diễn giải |
| --- | --- | --- |
| **Unity Profiler — CPU Usage/Timeline** | Frame time, script callback, animation, physics, transform-related work khi có marker tương ứng. | Chọn cùng cảnh/frame và xem **thời gian thực tế**, không dựa vào tên GameObject. |
| **Unity Profiler — Rendering** | Render/culling/batching, số liệu liên quan hình ảnh. | Nếu nút thắt ở GPU hoặc overdraw thì chỉ rút ngắn hierarchy thường không đủ. |
| **UI Profiler / marker Canvas/Layout** | Layout rebuild, canvas update, graphic rebuild. | Liên hệ với thời điểm sửa RectTransform, text hoặc danh sách UI. |
| **Memory Profiler** | Số object, reference, bộ nhớ asset và đối tượng giữ quá lâu. | Phân biệt vấn đề bộ nhớ và việc Transform cập nhật mỗi frame. |
| **Frame Debugger** | Trình tự draw call và batching/graphics. | Giúp hiểu chi phí dựng hình, không tự thay Profiler CPU. |
| **Hierarchy window** | Kiểm tra quan hệ, active state, prefab và object spawn. | Dễ xem cấu trúc nhưng **không phải công cụ đo thời gian**. |

Tên marker và vị trí chức năng có thể thay đổi theo phiên bản Unity. Nên dùng **Development Build + Autoconnect Profiler** hoặc phương án kết nối profiler phù hợp, đồng thời kiểm tra kết quả bản phát hành không profiler nếu cần đánh giá cuối. Profiler có overhead nhất định, nên so sánh cùng chế độ đo.

### 9.3. Ví dụ số liệu giả định để luyện phân tích

Một game nhắm 60 FPS trên Android thử hai cách tổ chức HUD và nhóm enemy. Số liệu **giả định**, cùng cảnh thử và cùng thiết bị:

| Chỉ số | Trước refactor | Sau refactor | Nhận xét ban đầu |
| --- | ---: | ---: | --- |
| CPU main-thread frame time p95 | 20,4 ms | 16,2 ms | Giảm 4,2 ms, gần hơn ngân sách 16,7 ms. |
| Marker UI Layout/Canvas p95 | 4,1 ms | 1,5 ms | Cần xem thay đổi Canvas/layout nào gây khác biệt. |
| Marker physics p95 | 3,3 ms | 3,2 ms | Gần như không thay đổi. |
| Số enemy active | 60 | 60 | Khối lượng gameplay được giữ tương đương. |
| Tổng GameObject | 850 | 820 | Giảm số object là thông tin phụ, không chứng minh nguyên nhân. |

Không cộng các marker trên một cách máy móc để ra frame time: marker có thể lồng nhau hoặc thuộc nhóm thời gian khác nhau. Kết luận phù hợp là **bản sau có xu hướng nhanh hơn trong cảnh thử**, nhưng cần lặp phép đo và tách rõ hiệu quả của UI với tác động của việc đổi parent. Nếu GPU vẫn tốn 19 ms, game vẫn chưa bảo đảm 60 FPS ổn định dù main thread đạt 16,2 ms.

### 9.4. Benchmark có thể tái lập

- Dùng cùng bản Unity, graphics API, quality settings, độ phân giải, device và tình trạng sạc/nhiệt độ hợp lý.
- Đảm bảo số actor, animation, particle, camera và UI data giống nhau.
- Warm up vài lần chạy nếu asset loading/compilation ảnh hưởng phép đo.
- Lấy nhiều lần đo p50/p95, ghi cả biến thiên chứ không chỉ chọn một frame đẹp.
- So sánh build **trước và sau** trong cùng điều kiện; chỉ thay một nhóm yếu tố khi muốn xác định nguyên nhân.
- Sau khi tối ưu, chạy lại luồng gameplay thực: spawn, va chạm, pause, đổi scene và bật/tắt UI.

## 10. Bài thực hành: thiết kế lại một scene arena

**Bối cảnh giả định:** Nhóm làm game hành động 3D Unity, phát hành PC và Android. Scene có 40 enemy, một boss di chuyển, đèn/đạo cụ tĩnh, HUD hiển thị máu mỗi lần nhận sát thương và bảng nhiệm vụ chỉ đổi khi hoàn thành mục tiêu. Frame time mục tiêu là 16,7 ms trên thiết bị Android đã chọn.

Hierarchy hiện tại:

```text
Level
└── Boss_Root                (di chuyển mỗi frame)
    ├── BossModel
    ├── StaticLights
    ├── Walls
    ├── Enemies
    │   ├── Enemy_01
    │   ├── Enemy_02
    │   └── ... 38 enemy
    └── UI_Canvas
        ├── HealthBar
        ├── MissionPanel
        └── DecorativeFrame
```

Trong code, mỗi enemy dùng `transform.Find("Visuals/WeaponSocket")` ở `Update` để lấy socket, và một script khác gọi `SetParent(Boss_Root)` cho tất cả enemy mỗi khi boss bước sang phase mới.

**Yêu cầu:**

1. Vẽ lại hierarchy để boss, enemy, tường/đèn và UI có quan hệ cha–con đúng trách nhiệm.
2. Chỉ ra tối thiểu **bốn nguy cơ** về hành vi hoặc chi phí cập nhật trong cấu trúc hiện tại.
3. Chọn khi nào cần `SetParent(..., true)` và khi nào `SetParent(..., false)` cho hai trường hợp: chuyển enemy ra khỏi Boss_Root nhưng giữ vị trí thế giới; gắn hiệu ứng mới vào socket tay boss.
4. Thay cách lấy `WeaponSocket` mỗi frame bằng một thiết kế ổn định hơn.
5. Nêu phương pháp đo và ít nhất **ba điều kiện đạt** để kết luận refactor an toàn.

### Gợi ý tự đối chiếu (chỉ đọc sau khi tự làm)

Một cấu trúc có thể chấp nhận:

```text
ArenaScene
├── Boss_Root
│   └── BossModel
│       └── WeaponSocket
├── Environment
│   ├── StaticLights
│   └── Walls
├── Enemies                   (container đứng yên)
│   └── Enemy_01 ... Enemy_40
└── UI
    ├── HUD_Canvas           (thay đổi thường xuyên)
    └── Mission_Canvas       (ít thay đổi; đánh giá khi đo)
```

Các nguy cơ: di chuyển boss kéo theo object không thuộc boss; đổi parent enemy mỗi phase làm thay đổi local/world transform không cần thiết; enemy tìm socket bằng chuỗi đường dẫn mỗi frame; parent `SetActive` có thể bật/tắt toàn bộ child; UI dưới boss thừa hưởng world transform không mong muốn; Canvas/layout động có thể gây rebuild lớn. Khi chuyển enemy mà muốn giữ world position, dùng `SetParent(enemiesRoot, true)` rồi kiểm tra scale/physics. Khi gắn hiệu ứng vào socket, dùng `SetParent(socket, false)` và thiết lập offset local. Cache socket bằng `[SerializeField] Transform` hoặc lấy một lần ở giai đoạn khởi tạo có kiểm tra.

Đo CPU frame time p95, marker liên quan Transform/UI, số actor active và GPU frame time trên cùng Android build trước/sau. Điều kiện đạt mẫu: enemy và boss giữ vị trí/va chạm đúng; HUD không đổi hành vi hoặc vỡ layout; không phát sinh lỗi reference/animation; không có regression rõ rệt về p95/GPU; FPS đáp ứng ngân sách dự án. Nếu chỉ số liệu tốt hơn nhưng hitbox hoặc camera sai, refactor **chưa đạt**.

## 11. Checklist thiết kế hierarchy trước khi đưa vào prefab/scene chính

- [ ] Mỗi cấp parent có vai trò dễ giải thích: ownership, pivot, socket, tổ chức scene hoặc hệ tọa độ riêng.
- [ ] GameObject đứng yên không bị đặt dưới parent di chuyển thường xuyên nếu không có nhu cầu thừa hưởng transform.
- [ ] Tên nhánh diễn đạt chức năng; script không phụ thuộc tên hoặc child index khi có thể dùng reference.
- [ ] Prefab nhân vật tách hợp lý gameplay root, visual root, collider, rig và điểm gắn hiệu ứng.
- [ ] Các lệnh `SetParent` ghi rõ ý định giữ world/local transform và đã kiểm tra parent scale.
- [ ] Rigidbody, collider, Animator và constraint không bị hỏng khi thay đổi parent.
- [ ] `SetActive` trên parent chỉ tác động đến nhóm GameObject thực sự muốn bật/tắt cùng nhau.
- [ ] Tránh `Find`/`GetComponentsInChildren`/`SetParent` lặp mỗi frame khi không có nhu cầu; cache và cập nhật theo spawn/despawn.
- [ ] Đã xem riêng hệ thống UI: Canvas, Layout Group, text, RectTransform và tần suất rebuild.
- [ ] Đã kiểm tra prefab override, animation bindings và serialized references sau khi refactor.
- [ ] Đã đo Profiler trước/sau trên build và thiết bị đích, cùng cảnh thử đại diện.
- [ ] Đã chạy thử spawn, pool, scene reload, animation, physics và UI để xác nhận hành vi không thay đổi ngoài dự kiến.

**Ghi nhớ:** Hierarchy tốt giúp người phát triển đọc được trách nhiệm của từng GameObject và giúp Unity chỉ cập nhật những thứ **thực sự cần đi theo nhau**. Số cấp hay số node không phải mục tiêu tự thân. Cần thiết kế đúng quan hệ Transform, giảm truy vấn và thay đổi cấu trúc không cần thiết, sau đó đo frame time trên thiết bị mục tiêu trước khi kết luận có cải thiện hiệu năng.

## Tài liệu tham khảo chính thức

- [Unity Manual — GameObjects](https://docs.unity3d.com/Manual/GameObjects.html): vai trò của GameObject, component và quan hệ trong scene.
- [Unity Manual — Transforms](https://docs.unity3d.com/Manual/class-Transform.html): local/world transform, parent–child và transform trong Unity.
- [Unity Scripting API — Transform.SetParent](https://docs.unity3d.com/ScriptReference/Transform.SetParent.html): đối số `worldPositionStays` và ý nghĩa khi đổi cha.
- [Unity Scripting API — GameObject.activeInHierarchy](https://docs.unity3d.com/ScriptReference/GameObject-activeInHierarchy.html): trạng thái active phụ thuộc cha.
- [Unity Manual — Prefabs](https://docs.unity3d.com/Manual/Prefabs.html): prefab và cách duy trì cấu trúc instance.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): phân tích CPU/GPU/Rendering và các marker thực tế.
- [Unity Manual — Canvas](https://docs.unity3d.com/Manual/UICanvas.html): Canvas, cập nhật UI và cấu trúc phần tử hiển thị.

> Tên menu, profiler marker, giới hạn serialization và hành vi chi tiết của API có thể khác theo phiên bản Unity. Với dự án thật, hãy đối chiếu tài liệu đúng phiên bản Editor, render pipeline và nền tảng build đang sử dụng.
