# Thử dịch gốc tọa độ khi đi xa và kiểm tra vị trí vật lý, camera cùng điểm lưu

Một game Unity có địa hình rộng hàng chục kilômét: sau khi nhân vật di chuyển xa vị trí ban đầu, camera bắt đầu rung, raycast có lúc lệch collider, vật lý giật và checkpoint đưa người chơi về sai vùng khi tải lại. Tăng độ phân giải Terrain hay chỉnh `Time.fixedDeltaTime` không nhất thiết giải quyết được. Một nguyên nhân có thể là **tọa độ lớn được lưu ở dạng float 32 bit**. Khi giá trị `Transform.position` tăng, bước biểu diễn có thể tăng tới centimet hoặc mét, ảnh hưởng việc ghép hình học, camera, vật lý và shader.

Bài thuộc chương **Địa hình và tải vùng chơi** của module **GAME_UNITY**: phát triển và phát hành game Unity với scene, GameObject/prefab, C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ thử **floating origin** (dịch gốc tọa độ) ở một vùng địa hình tải theo tile: giữ vị trí Unity gần origin trong khi bảo toàn tọa độ thế giới tuyệt đối, dịch Rigidbody/collider và camera nhất quán, kiểm điểm lưu trước–sau dịch, rồi mở rộng suy luận sang NavMesh, VFX, streaming và mạng.

**Giới hạn kỹ thuật:** mẫu code hướng tới Unity 3D thông dụng, single-player, rebase theo X/Z bằng `Transform`/`Rigidbody` trong `FixedUpdate`. Cinemachine, CharacterController, NavMesh, Terrain, XR và Netcode cần adapter/test riêng theo phiên bản Unity/package; không được xem một ví dụ root-shift ngắn là giải pháp tự động cho mọi subsystem.

## 1. Tại sao cần floating origin?

Các thành phần của `Vector3` là `float`. IEEE 754 binary32 có khoảng 24 bit độ chính xác hữu hiệu. Số càng lớn thì khoảng cách giữa hai giá trị biểu diễn liên tiếp càng rộng. Gần một giá trị khác 0, khoảng bước (*ULP*) xấp xỉ:

```text
ULP(x) ≈ 2^(floor(log2(abs(x))) - 23)
```

| Độ lớn tọa độ (Unity units) | Khoảng float gần đó | Nếu 1 unit = 1 m |
| ---: | ---: | --- |
| 128 | 0,00001526 | Khoảng 0,015 mm |
| 4.096 | 0,00048828 | Khoảng 0,49 mm |
| 65.536 | 0,0078125 | Khoảng 7,8 mm |
| 1.048.576 | 0,125 | 12,5 cm |
| 8.388.608 | 1 | 1 m |

Ví dụ khi một mesh nằm gần `x = 1.048.576`, không phải mọi thay đổi `0,01` unit đều có thể biểu diễn bằng world position float. Điều này có thể tạo cảm giác rung khi camera, collider hoặc shader tính tọa độ lớn. **Ngưỡng xảy ra vấn đề tùy game**, camera, precision GPU, kích thước vật thể, movement speed và pipeline. Không có một bán kính bắt buộc cho mọi dự án Unity.

### 1.1. Phân biệt triệu chứng precision với lỗi gameplay khác

- Rung hình chỉ khi đi xa, ở gần origin thì ổn: đáng kiểm precision world coordinates.
- Rung dù gần origin: kiểm thứ tự `FixedUpdate`/`LateUpdate`, Rigidbody interpolation, Cinemachine damping và animation.
- Vật thể xa bị cắt/rung: kiểm cả camera near/far clip và depth buffer precision, không chỉ Transform.
- Raycast trúng sai collider sau rebase: có thể do cached local ray origin, physics transforms chưa sync hoặc tile bị dịch sai.
- Nhân vật/load checkpoint xuất hiện ở trung tâm bản đồ: thường do save **local coordinates** thay cho **absolute coordinates**.
- VFX world-space kéo một đường rất dài: thường do history không được rebase, dù Transform cha đã đổi.

**Floating origin không thay thế terrain streaming.** Nếu vẫn giữ 100.000 GameObject ở cách player hàng trăm nghìn units, những object xa đó vẫn có local float lớn, chịu vấn đề precision và chi phí bộ nhớ/renderer. Nên stream/LOD/unload vùng không dùng.

## 2. Hai hệ tọa độ khác nhau: absolute và Unity local

Floating origin là **đổi hệ quy chiếu**, không phải dịch chuyển vật thể thật trong gameplay. Tách:

- **Absolute / global world position:** đại diện bằng `double x/y/z` hoặc sector integer + offset, dùng cho tile IDs, quest targets, checkpoint, networking.
- **Unity local position:** `Vector3` so với gốc hiện tại, dùng cho `Transform.position`, physics world, camera, raycast và render ở vùng đang active.
- **OriginAbsolute:** tọa độ tuyệt đối tương ứng với điểm `(0,0,0)` của Unity trong phiên hiện tại.

Công thức:

```text
Absolute = OriginAbsolute + Local

Local = Absolute - OriginAbsolute
```

Khi rebase với offset `shift`:

```text
OriginAbsolute mới = OriginAbsolute cũ + shift
Local mới          = Local cũ - shift

Chứng minh:
  (OriginAbsolute + shift) + (Local - shift)
       = OriginAbsolute + Local
       = Absolute, không đổi.
```

**Lưu ý về dấu:** khi origin toàn cục tăng 512 theo X, mọi object cục bộ phải trừ 512 theo X. Nếu cộng cùng chiều ở cả hai phía, nhân vật bị dịch thật trong absolute world.

### 2.1. Ví dụ số với trục âm

Giả sử trước khi rebase:

```text
OriginAbsolute = (1.200.000, 0, -480.000)
Player local   = (620, 4, -390)

Player absolute:
  (1.200.000+620, 0+4, -480.000-390)
= (1.200.620, 4, -480.390)
```

Nếu áp `shift = (512,0,-512)`:

```text
OriginAbsolute mới = (1.200.512,0,-480.512)
Player local mới   = (108,4,122)
Absolute sau shift = (1.200.512+108,4,-480.512+122)
                    = (1.200.620,4,-480.390)
```

Camera và người chơi có thể thay đổi tọa độ Unity cùng hàng trăm units mà **vẫn đứng nguyên tại vị trí tuyệt đối**. Save và tile catalog phải hiểu rõ tầng tọa độ này.

### 2.2. Bảng quyết định vị trí lưu ở đâu

| Thông tin | Đại diện | Có trừ shift không? |
| --- | --- | --- |
| Player/Enemy Transform root | Local `Vector3` | Có, một lần |
| RigidBody world position | Local `Vector3` | Có, một lần |
| Velocity, acceleration, rotation | Vector/quaternion theo physics | **Không** trừ shift |
| Global checkpoint | Absolute double | **Không** đổi |
| Global tile/zone ID | Sector/tile integer | **Không** đổi |
| Ray origin cache local | Local `Vector3` | Có hoặc tính lại sau shift |
| Shader noise world offset | Tuỳ contract high/low/sector | Cần cập nhật riêng |
| Camera previous target pose | World-local history | Cần warp/rebase |
| UI Screen Space Overlay | Pixel/Canvas screen-space | Không dịch |
| LineRenderer world-space points | Local coords đã lưu trong component | Cần rebase hoặc tái tạo |

Một `Vector3` không tự cho biết đó là *position*, *velocity*, *normal* hay *direction*. **Chỉ trừ shift khỏi position có ý nghĩa world-local**, không phải mọi Vector3 của game.

## 3. Chọn ngưỡng và lưới dịch gốc

Lab chọn:

- `triggerDistanceXZ = 400` units: đo khoảng cách player trên X/Z, không tính Y.
- `shiftGrid = 256` units: làm tròn tọa độ local theo bội 256 cho X và Z.
- `shiftY = 0`: terrain có biên độ độ cao hữu hạn, không dịch Y.
- Rebase trong một phase cố định, ở ví dụ là `FixedUpdate`.

```text
Nếu sqrt(playerLocal.x² + playerLocal.z²) > threshold:
    shift.x = round(playerLocal.x / grid) × grid
    shift.y = 0
    shift.z = round(playerLocal.z / grid) × grid
    Rebase(shift)
```

Với player local `(620,4,-390)`:

- `rXZ = sqrt(620² + 390²) ≈ 732,46 > 400`.
- X: `round(620/256) × 256 = 512`.
- Z: `round(-390/256) × 256 = -512`.
- Local mới `(108,4,122)`, khoảng cách XZ `sqrt(108²+122²) ≈ 163`, thấp hơn ngưỡng.

**Không rebase liên tục:** nếu threshold rất nhỏ nhưng grid rất lớn, phép round có thể cho `shift=(0,0,0)` và không giải quyết được; nếu grid quá nhỏ, việc dịch lặp lại gây chi phí Physics/camera cache. Chọn ngưỡng và lưới theo thiết bị, tốc độ di chuyển, độ chính xác cần thiết và kích thước tile. Có thể thêm hysteresis hoặc cooldown theo quy tắc nhưng không dùng cooldown để cho nhân vật chạy quá xa mà không kiểm precision.

### 3.1. Khi nào cần dịch cả Y?

Terrain/grounded game thường chỉ cần XZ. Game hành tinh/quỹ đạo bay 3D có thể cần cả Y hoặc một frame tham chiếu phức tạp hơn; phải kiểm hướng gravity, normals, camera orientation và physics. Một thay đổi chỉ dịch XZ không giải quyết độ cao 1.000.000 units nếu gameplay thật đi xa theo trục Y.

## 4. Chia scene thành root độc lập, không dịch hai lần

Một lỗi cấu trúc rất phổ biến: đăng ký cả `WorldRoot` và `RockChild` để dời trong một rebase. `RockChild` đã nhận phép dịch khi cha dịch, rồi nhận thêm một lần từ code => absolute sai.

```text
Bootstrap Scene
  WorldOriginManager                (origin absolute double)
  WorldTilesRoot                    [shift 1× bằng Transform]
    TerrainTile_A
    TerrainTile_B
    StaticColliders
  PropsRoot                         [shift 1× bằng Transform]
    Trees, Rocks, Decor...
  PlayerRoot  [Rigidbody]           [shift 1× qua Rigidbody.position]
    Mesh, Collider, Animator
  EnemyRoot_01 [Rigidbody]          [shift 1× qua Rigidbody.position]
  EnemyRoot_02 [Rigidbody]          [shift 1× qua Rigidbody.position]
  MainCamera                        [không thuộc root di chuyển]
    ShiftAwareCameraFollow         [nhận shift event]
  ScreenSpaceOverlayCanvas          [không dịch]
```

**Contract root topology cho lab:**

1. Mỗi transform cần dịch thuộc **duy nhất một root** được đăng ký.
2. Không có hai root trùng nhau, parent/child nhau.
3. Mỗi root `Rigidbody` nằm ngoài các root `Transform` bị dịch. Nếu một Rigidbody nằm dưới Terrain root mà code cũng dịch riêng Rigidbody, có nguy cơ double movement/interpolation bất thường.
4. Player anchor phải thuộc ít nhất một root có dịch. Nếu quên player, rebase không đưa player về gần origin.
5. Camera follow độc lập phải dịch qua callback **chỉ một lần**, không đồng thời nằm trong danh sách static roots.
6. Tile được nạp mới phải dùng **origin hiện hành** và đăng ký trước khi gameplay/collision hoạt động; khi unload phải hủy đăng ký.
7. Một root Destroyed được bỏ khỏi danh sách; không giữ scene references đã chết trong singleton.

### 4.1. Tại sao có hai nhóm Transform và Rigidbody?

| Nhóm | Cách di chuyển khi rebase | Điều cần kiểm |
| --- | --- | --- |
| Static terrain/props roots | `root.position -= shift` | Static colliders sync, children không được dịch lần hai |
| Rigidbody roots | `rb.position -= shift` | Không thay `rb.velocity`, có thể phải reset interpolation history |
| Camera độc lập | `transform.position -= shift` trong handler | Không làm smoothing bay ngược qua hàng trăm units |
| CharacterController | Adapter teleport riêng | Grounded/step/slope được kiểm lại |
| NavMeshAgent | Warp/replan theo API riêng | Không tin Transform shift tự đổi NavMesh paths |
| VFX/Trail/LineRenderer world-space | Dịch history hoặc reset | Không nối vệt dài theo shift |
| World-space Canvas/audio | Đi cùng owner root | Không quên AudioListener/AudioSource |
| Screen-space UI | Không đổi | Tránh UI cùng bị dịch với world |

Tịnh tiến **không phải xoay hệ tọa độ**: velocities, angular velocities, orientation và local offsets không nên bị trừ origin. Chỉ những trường có nghĩa **tọa độ vị trí trong world-local frame** mới thay.

## 5. Code C# thuần: chuyển absolute ↔ local và tính shift

Tách toán học ra khỏi `MonoBehaviour` để có thể chạy NUnit Edit Mode tests. Dùng `double` để lưu world absolute lâu dài; chỉ ép float khi vị trí **đã nằm gần origin**.

### 5.1. `Double3.cs`

```csharp
using System;
using UnityEngine;

[Serializable]
public struct Double3
{
    public double X;
    public double Y;
    public double Z;

    public Double3(double x, double y, double z)
    {
        X = x;
        Y = y;
        Z = z;
    }

    public static Double3 FromVector3(Vector3 v)
    {
        return new Double3(v.x, v.y, v.z);
    }

    public static Double3 operator +(
        Double3 a, Double3 b)
    {
        return new Double3(
            a.X + b.X, a.Y + b.Y, a.Z + b.Z);
    }

    public static Double3 operator -(
        Double3 a, Double3 b)
    {
        return new Double3(
            a.X - b.X, a.Y - b.Y, a.Z - b.Z);
    }

    public Vector3 ToLocalVector3(Double3 origin)
    {
        double x = X - origin.X;
        double y = Y - origin.Y;
        double z = Z - origin.Z;

        if (!InFloatRange(x) ||
            !InFloatRange(y) ||
            !InFloatRange(z))
            throw new ArgumentOutOfRangeException(
                nameof(origin),
                "Cannot represent this point as Vector3.");

        return new Vector3((float)x, (float)y, (float)z);
    }

    private static bool InFloatRange(double value)
    {
        return !double.IsNaN(value) &&
               !double.IsInfinity(value) &&
               Math.Abs(value) <= float.MaxValue;
    }
}
```

`ToLocalVector3` chặn NaN, infinity và vượt range float, **không bảo đảm** điểm xa origin 10 triệu units vẫn có precision tốt. Khi stream vùng chơi phải chỉ load những tile gần đủ để local coordinate nằm trong precision budget.

### 5.2. `FloatingOriginMath.cs`

```csharp
using System;
using UnityEngine;

public static class FloatingOriginMath
{
    public static Double3 ToAbsolute(
        Double3 originAbsolute, Vector3 local)
    {
        return originAbsolute +
            Double3.FromVector3(local);
    }

    public static Vector3 CalculateSnapShiftXZ(
        Vector3 playerLocal,
        float triggerDistance,
        float gridSize)
    {
        if (triggerDistance <= 0f ||
            gridSize <= 0f ||
            float.IsNaN(triggerDistance) ||
            float.IsNaN(gridSize) ||
            float.IsInfinity(triggerDistance) ||
            float.IsInfinity(gridSize))
            throw new ArgumentOutOfRangeException(
                nameof(triggerDistance),
                "Threshold/grid must be positive finite.");

        float radiusSquared =
            playerLocal.x * playerLocal.x +
            playerLocal.z * playerLocal.z;

        if (radiusSquared <= triggerDistance * triggerDistance)
            return Vector3.zero;

        float offsetX =
            Mathf.Round(playerLocal.x / gridSize) * gridSize;
        float offsetZ =
            Mathf.Round(playerLocal.z / gridSize) * gridSize;

        return new Vector3(offsetX, 0f, offsetZ);
    }
}
```

`CalculateSnapShiftXZ` **chỉ tính toán**. Manager sẽ áp phép dịch đồng bộ lên mọi root và cập nhật origin. Với sản phẩm thật, kiểm thêm input tọa độ player NaN/infinity và lựa chọn giới hạn thế giới (grid/threshold) sao cho phép snap không sinh offset vô hạn hoặc luôn bằng zero trong tình huống vượt ngưỡng.

**Điểm quan trọng:** không tạo một `Vector3 globalPlayerPosition` với tọa độ triệu units rồi coi đó là hệ chính xác cao. Hệ tuyệt đối được cộng/trừ ở double; hệ float chỉ dùng cho đoạn local gần player.


## 6. MonoBehaviour dịch gốc trên các root xác định

Trong Unity, một hệ quản lý origin nên sống ở bootstrap scene, có một **anchor** (player/xe đang điều khiển) và một danh sách rõ các root được phép di chuyển. Ví dụ sau cố ý chỉ hỗ trợ:

- Root địa hình hoặc props không có `Rigidbody` cần dịch riêng bên dưới.
- Root player/enemy có `Rigidbody` ở chính root; không là con của một root Transform cũng được dịch.
- Camera là object độc lập, nhận sự kiện để dịch đúng một lần.
- Không có CharacterController, NavMesh hay history VFX trong mã core; các thành phần ấy dùng adapter (mục 8–9).

### 6.1. `WorldOriginManager.cs`

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class WorldOriginManager : MonoBehaviour
{
    [Header("Anchor and shift policy")]
    [SerializeField] private Transform playerAnchor;
    [SerializeField, Min(1f)]
    private float triggerDistanceXZ = 400f;
    [SerializeField, Min(1f)]
    private float shiftGrid = 256f;

    [Header("Absolute origin, configured before world spawn")]
    [SerializeField] private double initialAbsoluteX;
    [SerializeField] private double initialAbsoluteY;
    [SerializeField] private double initialAbsoluteZ;

    [Header("One owner per movable root")]
    [SerializeField] private Transform[] staticRoots;
    [SerializeField] private Rigidbody[] rigidbodyRoots;

    public Double3 OriginAbsolute { get; private set; }
    public int OriginRevision { get; private set; }

    public event Action<Vector3> OriginShifted;

    private void Awake()
    {
        OriginAbsolute = new Double3(
            initialAbsoluteX,
            initialAbsoluteY,
            initialAbsoluteZ);

        if (!ValidateRootTopology())
        {
            Debug.LogError(
                "[WorldOrigin] Invalid root ownership.", this);
            enabled = false;
        }
    }

    public Double3 ToAbsolute(Vector3 unityLocal)
    {
        return FloatingOriginMath.ToAbsolute(
            OriginAbsolute, unityLocal);
    }

    public Vector3 ToLocal(Double3 absolute)
    {
        return absolute.ToLocalVector3(OriginAbsolute);
    }

    private void FixedUpdate()
    {
        if (playerAnchor == null)
            return;

        Vector3 shift =
            FloatingOriginMath.CalculateSnapShiftXZ(
                playerAnchor.position,
                triggerDistanceXZ,
                shiftGrid);

        if (shift == Vector3.zero)
            return;

        // Rigidbody thuộc root riêng, không là con của static root.
        if (rigidbodyRoots != null)
        {
            foreach (Rigidbody rb in rigidbodyRoots)
            {
                if (rb != null)
                {
                    // Teleport vì đổi hệ tọa độ,
                    // không tạo vận tốc bằng MovePosition.
                    rb.position -= shift;
                }
            }
        }

        if (staticRoots != null)
        {
            foreach (Transform root in staticRoots)
            {
                if (root != null)
                    root.position -= shift;
            }
        }

        OriginAbsolute += Double3.FromVector3(shift);
        OriginRevision++;

        // Đồng bộ Transform đã đổi trước các physics queries
        // cần dùng vị trí collider mới trong cùng tick.
        Physics.SyncTransforms();

        // Báo camera, world-space VFX, cache cần rebase.
        OriginShifted?.Invoke(shift);
    }

    private bool ValidateRootTopology()
    {
        if (playerAnchor == null)
            return false;

        var roots = new List<Transform>();

        if (staticRoots != null)
        {
            foreach (Transform root in staticRoots)
            {
                if (root == null)
                    return false;

                roots.Add(root);
            }
        }

        if (rigidbodyRoots != null)
        {
            foreach (Rigidbody rb in rigidbodyRoots)
            {
                if (rb == null)
                    return false;

                roots.Add(rb.transform);
            }
        }

        bool anchorIsCovered = false;

        for (int i = 0; i < roots.Count; ++i)
        {
            Transform root = roots[i];

            if (playerAnchor == root ||
                playerAnchor.IsChildOf(root))
                anchorIsCovered = true;

            for (int j = i + 1; j < roots.Count; ++j)
            {
                Transform other = roots[j];

                if (root == other ||
                    root.IsChildOf(other) ||
                    other.IsChildOf(root))
                    return false;
            }
        }

        return anchorIsCovered;
    }
}
```

**Đọc đúng giới hạn của mẫu:** `ValidateRootTopology` chặn hai root đã khai báo trùng nhau hoặc có quan hệ cha/con; nó **không quét mọi Rigidbody lồng bên trong staticRoots** hay mọi thành phần có history world-space. Trước khi dùng production, bổ sung validator Editor/CI và quản lý root đăng ký/hủy đăng ký khi tải scene additive; mảng cố định trong Inspector chỉ đủ cho lab.

Một `Rigidbody` là con của Transform root khác có thể chịu hệ quả từ cả thao tác dịch cha và phép gán `Rigidbody.position`, làm sai physics/interpolation. Hãy tổ chức Rigidbody ở top-level độc lập theo hợp đồng trước khi chạy mẫu, không chỉ dựa vào kết quả `transform.position` cuối cùng nhìn có vẻ hợp lý.

### 6.2. Vì sao gán `Rigidbody.position` mà không dùng `MovePosition`?

`MovePosition` thể hiện chuyển động theo physics tick, có semantics liên quan interpolation/kinematic movement. Khi rebase ta **không muốn mô phỏng player chạy 512 m trong một tick**; ta muốn đổi hệ quy chiếu tức thời. Vì vậy:

```text
Rigidbody world-local position: p  → p - shift
Rigidbody velocity:             v  → v
Rigidbody angularVelocity:      w  → w
Rigidbody rotation:             q  → q
```

Dù vậy, **teleport có thể tạo một frame artifact** nếu interpolation/extrapolation hoặc các subsystem giữ previous physics pose. Cần test Rigidbody interpolation On/Off, camera smoothing, animation/root motion, joints và collision. Khi cần, thiết kế bước reset/warp history phù hợp Unity version; không tự khẳng định gán `rb.position` xử lý mọi nội suy.

### 6.3. `Physics.SyncTransforms` dùng đúng thời điểm

Khi dịch `Transform` của static collider hoặc parent, Physics world có thể cần đồng bộ pose trước một `Physics.Raycast`/`OverlapSphere` ngay sau đó. `Physics.SyncTransforms()` đồng bộ thay đổi Transform, nhưng có thể **tốn CPU** với nhiều colliders. Gọi **một lần sau cả loạt dịch** khi cần thay vì trên từng collider/mỗi frame. Physics simulation, trigger callbacks và contact cache phải được kiểm trên Player; một lần SyncTransforms **không** chứng minh mọi joint/agent tự sửa state.

### 6.4. Phương án khi tải thêm hoặc đổi scene

Ở production, root list không nên là mảng cố định nếu game streaming liên tục. Một `WorldRootRegistry` có thể có API:

```text
Register(terrainChunkRoot, chunkId, absoluteOrigin)
Unregister(terrainChunkRoot)
Register(rigidbodyRoot, entityId)
Unregister(rigidbodyRoot)

On origin shift:
    shift tất cả roots hiện đang đăng ký đúng một lần

On async chunk load completion:
    placement = chunkAbsolute - currentOrigin
    register trước khi collider/gameplay active

On scene unload:
    unregister rồi mới Destroy/dispose
```

Nếu `LoadSceneAsync` hoặc Addressables load bắt đầu trước khi rebase nhưng kết thúc sau rebase, **phải tính local placement tại thời điểm commit spawn** theo origin mới. Có thể chụp `OriginRevision` và tính lại khi revision khác, không dùng local position đã tính từ origin cũ.

## 7. Camera: giữ khoảng cách tương đối và lịch sử làm mượt

Giả sử player local là `(620,4,-390)`, camera độc lập ở `(617,7,-399)`. Hiệu của camera trừ player là `(-3,3,-9)`. Khi player dịch theo `shift=(512,0,-512)`, camera cũng phải có vị trí mới `(105,7,113)` để hiệu vẫn `(-3,3,-9)`. Nếu player dịch nhưng camera không dịch, offset đột ngột thành `(509,3,-521)` — camera có thể thấy cảnh trống rồi lao ngược về target trong nhiều frame.

### 7.1. `ShiftAwareCameraFollow.cs`

Script này chỉ dành cho camera **không là con của player, không nằm trong mảng staticRoots** và không đồng thời do Cinemachine điều khiển.

```csharp
using UnityEngine;

public sealed class ShiftAwareCameraFollow : MonoBehaviour
{
    [SerializeField] private WorldOriginManager origin;
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 targetRelativeOffset =
        new Vector3(0f, 5f, -8f);

    [SerializeField, Min(0.001f)]
    private float smoothTime = 0.12f;

    private Vector3 followVelocity;

    private void OnEnable()
    {
        if (origin != null)
            origin.OriginShifted += OnOriginShifted;
    }

    private void OnDisable()
    {
        if (origin != null)
            origin.OriginShifted -= OnOriginShifted;
    }

    private void OnOriginShifted(Vector3 shift)
    {
        transform.position -= shift;

        // followVelocity biểu thị tốc độ làm mượt,
        // KHÔNG phải một position để trừ shift.
    }

    private void LateUpdate()
    {
        if (target == null)
            return;

        Vector3 desired =
            target.position +
            target.rotation * targetRelativeOffset;

        transform.position = Vector3.SmoothDamp(
            transform.position,
            desired,
            ref followVelocity,
            smoothTime);
    }
}
```

Script này cố ý đơn giản: chưa xử lý collision camera, rotation/aim, occlusion hay Cinemachine blends. Khi rebase xảy ra trong `FixedUpdate`, callback dịch camera trước khi `LateUpdate` tiếp tục làm mượt, giữ cùng offset cục bộ. **Không trừ shift vào `followVelocity`**; đó là tốc độ, không phải tọa độ.

### 7.2. Nếu dùng Cinemachine?

Cinemachine có thể lưu previous target position, damping, camera state, lookahead, active blend và previous frame cache. Chỉ dịch `Transform` của target có thể khiến virtual camera hiểu là một **teleport gameplay** và nội suy qua một khoảng rất dài.

Cần xem API **target warp/notify target moved/invalidate previous state** của **đúng phiên bản Cinemachine trong dự án**, áp đúng transform target và delta, rồi kiểm:
- Follow/LookAt khi target là child của một root đã dịch.
- Damping cao, lookahead, orbital/third-person camera và camera noise.
- Blend giữa hai virtual cameras trong cùng thời điểm rebase.
- Cinemachine Brain, overlay camera, camera stacking và camera đang inactive.
- AudioListener/occlusion raycast đi theo camera sau shift.

Không thêm `ShiftAwareCameraFollow` để cùng điều khiển Camera với Cinemachine: **một camera phải có một nơi chịu trách nhiệm pose**, hoặc hai hệ sẽ ghi đè nhau.

### 7.3. FixedUpdate, Update, LateUpdate

Một thứ tự tham khảo:

```text
FixedUpdate
    xác định shift theo player anchor
    dịch world roots (Rigidbody/Transform)
    OriginAbsolute += shift
    Physics.SyncTransforms nếu cần
    event OriginShifted tới camera/VFX/AI caches

Update
    gameplay dùng toạ độ local hiện thời
    raycasts từ Transform hiện thời hoặc absolute→local

LateUpdate
    camera follow sau shift và sau gameplay updates
    render frame
```

Có thể có nhiều fixed ticks trong một frame, Physics simulation chạy ở phase của Unity và Script Execution Order khác nhau. **Đặt ranh giới thời điểm rõ** và kiểm khi scene có các script khác đang dùng cached physics positions; không cho một operation dùng origin revision trước và revision sau trong cùng phép tính.

## 8. Phép tịnh tiến đối với vật lý và controller

### 8.1. Bất biến physics trước–sau

| Thành phần | Điều phải giữ |
| --- | --- |
| `Rigidbody.velocity` | Vector vận tốc không đổi |
| `Rigidbody.angularVelocity` | Tốc độ góc không đổi |
| `Rigidbody.rotation` | Không đổi vì chỉ tịnh tiến |
| Relative vector `enemy.position-player.position` | Không đổi |
| Collider shape/local offset | Không đổi |
| Raycast origin local đã cache | Phải trừ shift hoặc xây lại |
| World-space joint anchor | Có thể cần cập nhật riêng |
| Interpolation/previous physics pose | Có thể cần warp/reset |
| Gravity | Không cộng trừ shift như một force |
| Trigger/Collision contacts | Phải kiểm Physics scene thực tế |

**Sai:** dùng `AddForce(-shift / Time.fixedDeltaTime)` để kéo cả thế giới về origin. Nó làm thay đổi động năng, vận tốc, va chạm và có thể đẩy vật thể xuyên tường. Rebase không phải một lực.

### 8.2. Joints và world anchors

Nếu một `ConfigurableJoint` nối hai rigidbodies đều được dịch, một số local anchors vẫn giữ được ý nghĩa do relative pose không đổi. Tuy nhiên, khi `connectedBody == null` hoặc joint có world anchor/cache riêng, anchor có thể cần dịch. Test một hệ dây/cầu nối động và đo độ dài, constraint error, break force/triggers trước–sau. **Không kết luận joints ổn chỉ vì Rigidbody positions đúng**.

### 8.3. CharacterController và moving platforms

`CharacterController` không phải Rigidbody, `Move` có semantics về bước đi/collision/grounding. Khi rebase:

1. Ngăn movement command trong phase dịch.
2. Đặt vị trí qua cơ chế teleport phù hợp của controller; ở một số dự án cần tạm ngắt component và khôi phục.
3. Làm mới ground probes, contact/platform attachment và previous positions của movement code.
4. Không gọi `controller.Move(-shift)` như một bước đi gameplay thật.
5. Kiểm step, slope, ground collision, moving platform, trigger và animation root motion.

Những controller từ package/third-party có thể giữ `previousPosition` trong bộ nhớ riêng; cần thêm adapter `OnOriginShifted` để dịch cache ấy.

### 8.4. Raycast và collider ở revision hiện hành

Ví dụ một kỹ năng nhắm mục tiêu đã lưu ray origin local ở frame trước. Sau rebase:

```csharp
// Nếu cache phải được giữ trong local frame:
cachedRayOrigin -= shift;

// An toàn hơn nếu không cần giữ cache:
// Tạo mới từ pose hiện tại sau khi manager rebase.
Vector3 currentRayOrigin =
    playerTransform.position + Vector3.up * 0.5f;
```

Với điểm đích toàn cục từ quest/server, chuyển qua `WorldOriginManager.ToLocal(absolute)` **ngay trước physics query**. Có thể gắn `OriginRevision` vào các kết quả async để biết còn dùng được hay phải quy đổi lại. Một raycast chạy trước Physics.SyncTransforms có thể đọc collider transform chưa được đồng bộ tùy cách collider bị di chuyển.


## 9. Địa hình nạp theo tile, NavMesh và VFX world-space

### 9.1. Tile ID là dữ liệu toàn cục, local placement là dữ liệu phiên

Một tile terrain có thể giữ `TileX/TileZ` nguyên, `tileSize = 256`, và metadata tọa độ tuyệt đối. Sau rebase:

```text
AbsoluteTileOrigin = TileIndex * TileSize
LocalTileOrigin    = AbsoluteTileOrigin - OriginAbsolute
```

**TileIndex không được tính từ player local sau khi rebase.** Nếu player từ local 620 về 108, việc lấy `floor(player.position.x / tileSize)` có thể khiến streamer cho rằng player trở lại tile số 0. Cần dùng:

```text
Player absolute = OriginAbsolute + player.local
TileX           = floor(PlayerAbsolute.X / TileSize)
TileZ           = floor(PlayerAbsolute.Z / TileSize)
```

Với tile của scene additive, quy trình là:

1. Chọn tile cần load bằng **absolute player position** và vùng quan tâm.
2. Bắt đầu `SceneManager.LoadSceneAsync` hoặc Addressables request theo ID.
3. Khi load xong, lấy **OriginAbsolute/OriginRevision hiện tại**, không lấy giá trị cũ lúc request bắt đầu.
4. Tính lại `LocalTileOrigin` và đặt một root được quản lý.
5. Đăng ký root đúng một lần; xác nhận collider/Terrain và kích hoạt AI/gameplay sau khi placement hợp lệ.
6. Khi unload, unregister trước khi Destroy/release asset handles; không giữ stale references.

Nếu rebase xảy ra giữa các bước 2–4, nội dung mới phải đặt theo **origin tại lúc commit**, nếu không sẽ lệch một hoặc nhiều bội grid. Với các world roots động, mảng Inspector của lab cần được thay bằng registry theo `tileId/entityId` và generation để xử lý load/unload an toàn.

### 9.2. Kiểm đường biên hai terrain tiles

Dịch cùng offset phải giữ chỗ ghép giữa tile A/B, nhưng một tile quên đăng ký sẽ để lộ khe khổng lồ. Khi đi qua seam:

- Heightmap/mesh cạnh hai tile còn khớp về cao độ và normal không?
- Mesh decoration/tree/detail và collider terrain có cùng local offset không?
- Raycast mặt đất ở hai bên ranh giới có trả trúng collider phù hợp?
- Terrain Holes, LOD transition, occlusion culling và lighting probes có vị trí đúng?
- Stream tile mới sau shift có đúng vị trí như tile cũ đã dịch không?
- Unload vùng xa có giải phóng collider, GPU resources và cache theo vòng đời hay không?

**Không cố giữ một million tile objects trong scene để tránh sai lệch**. World streaming cần giữ metadata tuyệt đối và chỉ instantiate vùng hoạt động, có thể theo bán kính camera/player và phụ thuộc memory budget.

### 9.3. NavMesh và AI pathing cần một rebase adapter

`NavMeshAgent`, `NavMeshData`, destination và path corners có thể được lưu/diễn giải theo hệ world riêng. Dịch GameObject/Terrain root **không đủ chứng minh** baked NavMesh được dịch đúng hoặc agent hiểu điểm mới.

Theo đúng Unity AI Navigation/package version:

- Kiểm NavMeshData có được tải theo tile/scene và instance transform nào.
- Dùng cơ chế reposition/`NavMeshAgent.Warp` phù hợp cho agent để giữ trên bề mặt, tránh một pathfinding movement 512 m.
- Đổi destination từ **global target** sang local trong origin hiện hành.
- Reset/replan path nếu cached corners còn thuộc origin trước; có thể cần update OffMeshLink/endpoints.
- Kiểm NavMeshObstacle carving, agent avoidance, đường vượt seam và rẽ góc sau shift.

Không chép một API NavMesh từ một Unity version khác rồi tin nó hỗ trợ mọi bản. **Test trên Player** AI đang đi, đang đuổi player và đang đứng trên moving platform lúc rebase.

### 9.4. VFX, trail, line, shader và âm thanh

| Hệ | State ngoài Transform có thể lỗi | Lựa chọn xử lý |
| --- | --- | --- |
| ParticleSystem World simulation space | Các hạt đã sinh tồn tại vị trí world cũ | Dịch particle positions qua API hoặc clear/restart hợp lý |
| TrailRenderer | History nối qua 512 units tạo vệt dài | Dịch history nếu API hỗ trợ hoặc `Clear()` có chủ đích |
| LineRenderer `useWorldSpace` | Positions world nằm ở frame cũ | Trừ shift khỏi từng point hoặc dựng lại từ endpoints |
| GPU particles/decals | GPU buffers chứa world coords | Shader/compute rebase riêng hoặc reset |
| Shader triplanar/noise world coords | Pattern đổi pha khi tọa độ local đổi | Tính tile/periodic offset từ absolute theo precision phù hợp |
| AudioSource/AudioListener 3D | Nguồn/listener hoặc occlusion ray ở khác hệ | Đi cùng root/camera, re-query occlusion |

Với một vệt khói trang trí, `TrailRenderer.Clear()` sau shift có thể chấp nhận để tránh tia kéo xuyên bản đồ. Nhưng một đường ngắm laser có ý nghĩa gameplay không nên biến mất; phải **chuyển lịch sử world-space** hoặc tái dựng từ endpoints có dữ liệu tuyệt đối.

Shader GPU thường vẫn dùng float. **Không cộng lại một world offset một triệu đơn vị ở shader rồi tưởng đã chữa precision**; nếu muốn texture noise liên tục toàn map, tính phần dư theo tile/period trên CPU bằng double hoặc split high/low khi cần, rồi gửi offset nhỏ, kiểm UV và screenshots hai frame kề rebase.

## 10. Checkpoint và lưu game phải độc lập origin phiên chơi

**Sai:** lưu `player.transform.position` và không lưu origin. Nếu sau shift player local là `(108,4,122)`, lần mở lại ở origin zero sẽ spawn tại **absolute (108,4,122)** thay vì checkpoint thật `(1.200.620,4,-480.390)`.

**Đúng:** lưu **tọa độ tuyệt đối + zone/scene ID + schema version**. Origin có thể được ghi trong log chẩn đoán, nhưng không phải vị trí checkpoint có thẩm quyền.

### 10.1. DTO và phép chuyển save

```csharp
using System;
using UnityEngine;

[Serializable]
public sealed class CheckpointSave
{
    public int SchemaVersion = 1;
    public string ZoneId;
    public double AbsoluteX;
    public double AbsoluteY;
    public double AbsoluteZ;
    public float YawDegrees;
}

public static class CheckpointConverter
{
    public static CheckpointSave Capture(
        string zoneId,
        Transform player,
        WorldOriginManager origin)
    {
        if (player == null || origin == null ||
            string.IsNullOrWhiteSpace(zoneId))
            throw new ArgumentException(
                "Invalid checkpoint context.");

        Double3 absolute =
            origin.ToAbsolute(player.position);

        return new CheckpointSave
        {
            SchemaVersion = 1,
            ZoneId = zoneId,
            AbsoluteX = absolute.X,
            AbsoluteY = absolute.Y,
            AbsoluteZ = absolute.Z,
            YawDegrees = player.eulerAngles.y
        };
    }

    // Gọi SAU khi bootstrap đã chọn OriginAbsolute
    // gần checkpoint và load các tile cần thiết.
    public static Vector3 ComputeLocalSpawn(
        CheckpointSave save,
        WorldOriginManager origin)
    {
        if (save == null || origin == null ||
            save.SchemaVersion != 1 ||
            string.IsNullOrWhiteSpace(save.ZoneId))
            throw new ArgumentException("Invalid save.");

        var absolute = new Double3(
            save.AbsoluteX,
            save.AbsoluteY,
            save.AbsoluteZ);

        return origin.ToLocal(absolute);
    }
}
```

`JsonUtility` là lựa chọn đơn giản cho DTO có field Unity hỗ trợ, nhưng phải kiểm **serialize/deserialize double precision thực tế** trong Unity version/IL2CPP và serializer/transport còn lại của sản phẩm. Nếu pipeline JSON tự ép double sang float, sẽ mất lợi ích. Có thể dùng **sector integers + local offsets** hoặc biểu diễn thập phân có quy ước rõ cho save/world cực lớn.

### 10.2. Thứ tự khôi phục đúng

```text
Read checkpoint:
  ZoneId="valley-eastern"
  Absolute=(1.200.620,4,-480.390)
           │
           ▼
Validate schema + chọn scene/tile trên global map
           │
           ▼
Chọn OriginAbsolute gần checkpoint
  ví dụ (1.200.512,0,-480.512)
           │
           ▼
Load terrain/colliders theo origin hiện hành
           │
           ▼
Compute local player spawn:
  absolute - origin = (108,4,122)
           │
           ▼
Khởi tạo player Rigidbody/controller, camera,
AI, UI, rồi mới bật input và gameplay
```

**Không** khởi tạo origin ở zero, đặt player world float vào tọa độ một triệu rồi để movement bắt đầu trước khi chọn origin mới. Làm như vậy tái tạo vùng precision kém ngay trong đoạn load.

### 10.3. Snapshot nhất quán khi save bất đồng bộ

Đọc `OriginAbsolute` và player `Transform.position` ở **một phase main thread** khi không có rebase chen vào. Nếu file ghi ở worker:

1. Chụp `CheckpointSave`/inventory/quest state **đồng bộ tại thời điểm xác định**.
2. Giao bản sao DTO cho worker; **không** đọc `Transform`/`UnityEngine.Object` liên tục ở thread nền.
3. Ghi dữ liệu theo schema, checksum/backup/atomic replace trong phạm vi platform hỗ trợ.
4. Nếu fail vì hết dung lượng/quyền truy cập hoặc app kill, không làm mất bản save cuối tốt.
5. Khi hồi phục, kiểm zone, absolute position và điểm spawn an toàn trước khi bật physics.

Với game online, source of truth có thể là server/account backend; client local save không được tự ghi đè vị trí có thẩm quyền server. World origin chỉ là conversion layer, không phải quyền teleport.

### 10.4. Chuyển scene hoặc teleport xa

Teleport gameplay tới checkpoint cách 500 km **không** nên dựng nhân vật ở tọa độ float 500.000 rồi mới rebase khi `FixedUpdate` tiếp theo. Hãy làm một luồng relocation có kiểm soát: tạm dừng gameplay, chọn origin mới gần absolute destination, load đúng tile, định vị từng root theo absolute, reset camera/interpolation/AI caches rồi resume.

Nếu các world roots vẫn active, **không chỉ gán lại `OriginAbsolute`**: đó là thay đổi cách diễn giải tất cả vị trí local mà không cập nhật Transform. Mọi vị trí absolute sẽ sai. Chuyển origin và đổi root positions phải là một thay đổi nhất quán.

## 11. Multiplayer: mỗi client có thể có một origin riêng

Giả sử player absolute là `(1.200.620,4,-480.390)`:

```text
Client A:
  OriginA=(1.200.512,0,-480.512)
  LocalA=(108,4,122)

Client B:
  OriginB=(1.201.024,0,-480.256)
  LocalB=(-404,4,-134)

OriginA+LocalA = OriginB+LocalB = same absolute point.
```

Nếu A gửi local `(108,4,122)` qua mạng và B dùng trực tiếp như local của mình, B đặt đối tượng sai vị trí. Giao thức cần **absolute double, sector+offset hoặc một shared-origin version đã thỏa thuận**, rồi từng client chuyển sang local.

- Server authority dùng global coordinates hoặc origin riêng có đồng bộ; không tin local position client như một absolute position.
- Rebase nội bộ **không** phải teleport gameplay 512 m, không được tạo anti-cheat alarm hay rubber-banding.
- Late join/reconnect nhận absolute snapshot và tự chọn origin theo khu vực đang stream.
- Network Transform/RPC sync thẳng `Vector3` có thể **không** hỗ trợ hai origin độc lập; cần custom encoding/serializer hoặc chính sách shared origin phù hợp Netcode version.
- Kết quả async, interpolation buffer và prediction state có thể cần `originRevision` để phân biệt old/new frame.
- Một physics scene với hai đội cách nhau nhiều kilômét không tự được giải quyết chỉ bởi origin gần một player; cần partition/scene/server design nếu game cho hai nhóm xa cùng hoạt động.

## 12. Unit test và Play Mode: đo bất biến thay vì nhìn “có vẻ ổn”

### 12.1. Edit Mode NUnit cho các phép chuyển hệ

Các test dưới đây chỉ dùng toán học thuần và `Vector3`, không cần Terrain hay PhysX scene.

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class FloatingOriginMathTests
{
    [Test]
    public void RebasePreservesAbsoluteCheckpoint()
    {
        var oldOrigin =
            new Double3(1200000, 0, -480000);

        var localBefore =
            new Vector3(620, 4, -390);

        Vector3 shift =
            FloatingOriginMath.CalculateSnapShiftXZ(
                localBefore, 400f, 256f);

        Assert.AreEqual(
            new Vector3(512, 0, -512),
            shift);

        Double3 absoluteBefore =
            FloatingOriginMath.ToAbsolute(
                oldOrigin, localBefore);

        Double3 nextOrigin =
            oldOrigin + Double3.FromVector3(shift);

        Vector3 localAfter =
            localBefore - shift;

        Double3 absoluteAfter =
            FloatingOriginMath.ToAbsolute(
                nextOrigin, localAfter);

        Assert.AreEqual(
            1200620d, absoluteAfter.X, 0.000001d);
        Assert.AreEqual(
            4d, absoluteAfter.Y, 0.000001d);
        Assert.AreEqual(
            -480390d, absoluteAfter.Z, 0.000001d);

        Assert.AreEqual(
            absoluteBefore.X, absoluteAfter.X, 0.000001d);
        Assert.AreEqual(
            absoluteBefore.Z, absoluteAfter.Z, 0.000001d);
    }

    [Test]
    public void CameraRelativeOffsetDoesNotChange()
    {
        Vector3 player =
            new Vector3(620, 4, -390);
        Vector3 camera =
            new Vector3(617, 7, -399);
        Vector3 shift =
            new Vector3(512, 0, -512);

        Vector3 before = camera - player;
        Vector3 after =
            (camera - shift) - (player - shift);

        Assert.AreEqual(
            new Vector3(-3, 3, -9), before);
        Assert.AreEqual(before, after);
    }

    [Test]
    public void NoShiftWhenAnchorIsNearOrigin()
    {
        Vector3 shift =
            FloatingOriginMath.CalculateSnapShiftXZ(
                new Vector3(100, 20, 120),
                400f, 256f);

        Assert.AreEqual(Vector3.zero, shift);
    }

    [Test]
    public void NegativeAxesSnapWithCorrectSign()
    {
        Vector3 shift =
            FloatingOriginMath.CalculateSnapShiftXZ(
                new Vector3(-620, 4, 390),
                400f, 256f);

        Assert.AreEqual(
            new Vector3(-512, 0, 512), shift);
    }

    [Test]
    public void CheckpointLoadsWithNewOrigin()
    {
        var checkpoint =
            new Double3(1200620, 4, -480390);
        var newOrigin =
            new Double3(1200512, 0, -480512);

        Vector3 newLocal =
            checkpoint.ToLocalVector3(newOrigin);

        Assert.AreEqual(
            new Vector3(108, 4, 122), newLocal);
    }
}
```

Các test xác minh **toán học của origin**, chưa đo Physics.SyncTransforms, camera interpolation, NavMesh hay VFX trên Player. Cần thêm Play Mode tích hợp: tạo player/enemy Rigidbody, static collider/Terrain và camera; đưa player tới ngưỡng, chụp trạng thái ngay trước và sau `OriginShifted`; đo relative positions, velocities, collision, seam và camera offset.

### 12.2. Những phép kiểm về sự kiện và thứ tự

- Kiểm anchor **được dịch đúng một lần**; validator phải từ chối danh sách có parent và child.
- Dùng `WaitForFixedUpdate` hoặc hooks của test harness để biết chính xác lúc rebase, không đo tùy ý giữa simulation/render.
- Kích hoạt rebase khi player có velocity, khi enemy đang rơi và khi có trigger/collider contact.
- Thử camera `LateUpdate` + Rigidbody interpolation; phát hiện giật khung hình hoặc một frame đứng sai vị trí.
- Load tile additive đang dở lúc origin revision thay đổi; tile mới phải lấy origin **ở thời điểm commit**.
- Thử save/checkpoint trước và sau shift, restart app và đổi origin, kiểm absolute đúng.
- Thử CharacterController/Navigation/LineRenderer nếu game dùng những subsystem này.
- Lặp rebase đi–về, theo dõi object count, event subscriber count, GC và memory leaks.

**Không sửa một failing test bằng cách tăng tolerance đến vô nghĩa.** Nếu một điểm absolute trước–sau lệch đúng 512 units, đó thường là lỗi dịch thiếu/một lần dư; nếu sai vài micromét ở local float, dùng tolerance theo yêu cầu gameplay/precision budget.


## 13. Đo trên Player: một frame rebase cũng quan trọng

Dịch gốc có thể gây spike CPU khi engine phải cập nhật hàng trăm collider, nhiều Rigidbody, camera history, particle/Trail, NavMesh path và vị trí terrain. Không nên lần lượt dịch từng root qua **nhiều render frames**, vì gameplay và physics sẽ tạm sống trong hai hệ tọa độ khác nhau. Có thể chuẩn bị tile/metadata trước, nhưng khi commit phép đổi hệ quy chiếu phải giữ nguyên bất biến trong cùng phase.

| Bằng chứng | Cần theo dõi |
| --- | --- |
| CPU và Physics | `OriginShift` marker, `Physics.SyncTransforms`, số root/collider |
| GPU/renderer | Frame timing, culling, shader world-space, VFX reset |
| Camera | Sai khác tương đối trước–sau, video từng frame |
| Physics | Relative Rigidbody positions, velocity, raycast/hit result |
| Streaming | Tile counts, async load latency, origin revision lúc commit |
| Save | Absolute checkpoint, ZoneId, serialization round-trip |
| Vòng đời | Event subscriptions, memory/GC, native/graphics allocations |
| Thiết bị | OS, build ID, graphics API, quality tier, nhiệt nếu được báo |

Ví dụ giả định: một lượt đo có **P95 frame time = 24 ms** nhưng đúng một frame dịch gốc đạt **49 ms**. Một spike hiếm có thể **không đẩy P95 lên cao** khi có hàng nghìn frame thường. Nếu game đặt ngân sách 33,3 ms hoặc yêu cầu không thấy camera jump, P95 đạt **không đủ để tuyên bố PASS**. Hãy ghi frame gây rebase, max/long-frame, P99/P99.9 khi mẫu phù hợp, Physics/GC markers và video quanh thời điểm origin thay đổi.

### 13.1. Sổ nhật ký mẫu

```text
build_id:              frontier-test-042
zone_id:               valley-eastern
origin_revision:       12 -> 13
origin_before_abs:     (1200000, 0, -480000)
anchor_before_local:   (620, 4, -390)
shift:                 (512, 0, -512)
origin_after_abs:      (1200512, 0, -480512)
anchor_after_local:    (108, 4, 122)
anchor_absolute:       (1200620, 4, -480390)
camera_relative_ok:    true
enemy_velocity_same:   true
loaded_tiles:          [đo thực tế]
rebase_frame_ms:       [đo thực tế]
```

**Không đưa số đo giả vào báo cáo production** hoặc lưu tọa độ người chơi thật trong telemetry ngoài mục đích/quyền xử lý phù hợp. Với test nội bộ, dùng profile giả/ID test và so cùng scene, đường đi, máy, chất lượng và build.

### 13.2. Tối ưu theo thứ tự

1. Stream/unload tile xa, giảm collider và objects đang hoạt động.
2. Chia root rõ ràng, tránh parent+child bị dịch hai lần.
3. Chọn ngưỡng/grid đủ thưa nhưng giữ precision theo yêu cầu.
4. Gộp cập nhật vào một phase, dùng `Physics.SyncTransforms` khi queries cần.
5. Chỉ rebase cache thực sự chứa position, không trừ shift khỏi velocities/directions.
6. Với history VFX có thể bỏ, cân nhắc clear thay vì copy toàn bộ; với hiệu ứng quan trọng phải bảo toàn.
7. Ghi ProfilerMarker và đo trên thiết bị yếu trong phạm vi hỗ trợ, không chỉ Editor.
8. Lặp rebase đi–về hàng trăm lần và kiểm memory, subscribers, world absolute drift.

## 14. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Lỗi có thể có | Hướng kiểm |
| --- | --- | --- |
| Player vẫn xa sau shift | Player anchor không được dịch hoặc sai dấu | Kiểm `newLocal=oldLocal−shift` và root coverage |
| Một tile lệch hai lần | Đăng ký parent và child | Từ chối duplicate/ancestor roots |
| Enemy tăng tốc bất ngờ | Dùng lực/MovePosition như chuyển động thật | Teleport pose, không sửa velocity |
| Camera bay một đoạn lớn | Không cập nhật camera hoặc history | Shift camera/notify warp cho Cinemachine |
| Camera rung chỉ trong Player | Interpolation, execution phase, driver | Ghi ảnh/video và kiểm nhiều FixedUpdate |
| Player rơi qua terrain | Collider bị bỏ quên/Physics chưa sync | Kiểm placement, `Physics.SyncTransforms`, raycasts |
| Raycast lệch sau shift | Cached local position từ revision cũ | Đổi cache hoặc tạo lại từ Transform |
| Enemy AI chạy về góc map | NavMesh path/destination còn ở origin cũ | Warp/replan, kiểm NavMeshData của tile |
| Trail vẽ tia dài | Particle/Trail history chưa dịch | Dịch hoặc clear có chủ đích |
| Shader world noise đổi màu | Dùng world-local coords làm global seed | Dùng tile/periodic global offset có precision phù hợp |
| UI bị dịch | Screen UI là child của shifted root | Tách ownership UI |
| Lưu xong tải sai chỗ | Save chỉ có Transform.position | Lưu absolute + ZoneId/schema |
| Player teleport xa gây precision thấp | Chọn origin quá muộn trong restore | Chọn origin gần checkpoint trước spawn |
| Multiplayer thấy teleport 512 m | Gửi local Vector3 giữa hai origins khác nhau | Global/sector protocol và conversion ở receiver |
| Tile load xong bị lệch | Dùng origin tại lúc bắt đầu async load | Recompute ở commit theo current revision |
| Rebase lặp nhiều lần | Grid/threshold không hợp lý | Test các trục âm, kiểm shift zero và hysteresis |
| Frame spike khi rebase | Quá nhiều colliders/VFX/AI caches | Profile theo marker, tối ưu streaming |

## 15. Bài thực hành: đi xa qua terrain và giữ checkpoint

### 15.1. Dữ kiện

Game Unity `FrontierTrail` có địa hình chia tile, **1 unit = 1 mét**, threshold XZ **400 m**, grid **256 m**, chỉ dịch X/Z. Các đối tượng dưới đây nằm trong các root độc lập (trừ khi ca kiểm thử nói ngược lại):

```text
OriginAbsolute = (1.200.000, 0, -480.000)

Player local   = (620, 4, -390)
Boulder local  = (650, 0, -420)    [static collider root]
Enemy local    = (600, 4, -360)    [Rigidbody root]
Enemy velocity = (3, 0, -1) m/s
Camera local   = (617, 7, -399)    [camera độc lập]

Camera - Player = (-3, 3, -9)
```

**Mỗi ca độc lập** trừ trường hợp nói rõ tiếp tục trạng thái sau R1. Dữ liệu và ngưỡng là giả định học tập, không phải mặc định của Unity.

| Ca | Thao tác | Kết quả cần xác minh |
| --- | --- | --- |
| **R1** | Player vượt ngưỡng; snap grid 256 | Shift, origin và player local mới |
| **R2** | Boulder/Enemy/Camera cùng dịch theo R1 | Các tọa độ và velocity/camera offset |
| **R3** | Save trước/sau R1, reload với origin sau R1 | Checkpoint toàn cục và local spawn |
| **R4** | Tile có absolute point `(1.200.680,0,-480.450)` | Local placement sau R1 |
| **R5** | Đăng ký cả WorldTilesRoot và Boulder con | Lỗi double shift |
| **R6** | Camera không nhận shift còn player đã dịch | Relative offset sai |
| **R7** | Cached ray origin còn thuộc frame trước R1 | Physics query và origin revision |
| **R8** | Client B có Origin `(1.201.024,0,-480.256)` | Local position của B |
| **R9** | P95 24 ms, một frame shift 49 ms | Kết luận QA so với 33,3 ms |
| **R10** | Lưu chỉ local `(108,4,122)`, reload origin zero | Tại sao sai checkpoint? |

**Yêu cầu:** tính R1–R10, chứng minh ít nhất hai bất biến (absolute player và camera relative offset), đề xuất tối thiểu tám bài test Edit/Play/Player, phân biệt cache world-space với velocity, và mô tả quy trình restore checkpoint trước khi bật physics.

### 15.2. Tự đối chiếu và lời giải

**R1.** `rXZ = sqrt(620²+390²) ≈ 732,46 m > 400 m`. Snap `round(620/256)×256=512`; `round(-390/256)×256=-512`. Shift là **(512,0,-512)**; origin mới **(1.200.512,0,-480.512)**, player local mới **(108,4,122)**. Absolute trước/sau đều **(1.200.620,4,-480.390)**.

**R2.** Boulder mới = `(650,0,-420)−(512,0,-512) = (138,0,92)`. Enemy mới = `(600,4,-360)−(512,0,-512) = (88,4,152)`; **velocity vẫn (3,0,-1) m/s**, không đổi rotation/angular velocity. Camera mới = `(617,7,-399)−(512,0,-512)=(105,7,113)`. Offset camera−player = `(105−108,7−4,113−122)=(-3,3,-9)`, vẫn bằng trước.

**R3.** Checkpoint trước/sau đều lưu absolute **(1.200.620,4,-480.390)**. Nếu bootstrap chọn origin **(1.200.512,0,-480.512)** thì player local spawn **(108,4,122)**. Phải chọn đúng zone/terrain/origin rồi spawn và bật gameplay; không đặt world float trực tiếp một triệu units.

**R4.** Local terrain point = `(1.200.680,0,-480.450)−(1.200.512,0,-480.512) = (168,0,62)`. Tile ID/toạ độ absolute không đổi khi rebase.

**R5.** Boulder bị dịch hai lần: local sai `(650,0,-420)−2×(512,0,-512)=(-374,0,604)` thay vì **(138,0,92)**; absolute bị lệch **(-512,0,+512)**. Đây là lỗi đăng ký root, không phải lỗi precision của double.

**R6.** Camera cũ `(617,7,-399)` trong khi player mới `(108,4,122)` làm offset thành **(509,3,-521)**, thay vì **(-3,3,-9)**. Cần shift camera và history/warp đúng một lần.

**R7.** Ray origin cached phải **trừ shift** hoặc tạo lại từ current player Transform; truy vấn physics phải dùng collider pose mới, cần SyncTransforms đúng ranh giới khi static collider Transform vừa đổi.

**R8.** Absolute player `(1.200.620,4,-480.390)` trừ OriginB `(1.201.024,0,-480.256)` ⇒ local B **(-404,4,-134)**. Không dùng local A `(108,4,122)` làm position cho B.

**R9.** P95 24 ms **đạt ngưỡng mẫu** 33,3 ms, nhưng frame shift 49 ms có thể tạo hitch, và camera jump là FAIL nếu tiêu chí hình ảnh yêu cầu liên tục. Đo long frames/max/P99.9, CPU physics/GC, sự kiện shift, ảnh hai frame kề; **không chấm PASS tổng** chỉ nhờ P95.

**R10.** Nếu lưu local `(108,4,122)` và reload với origin `(0,0,0)`, game hiểu absolute **(108,4,122)**, không phải **(1.200.620,4,-480.390)**. Cần lưu `ZoneId + absolute double/sector + schema version`, chọn origin gần điểm lưu rồi quy đổi local.

**Các test cần có:** (1) shift hai hướng X/Z; (2) rigidbody falling/velocity/interpolation; (3) static collider/raycast; (4) camera smoothing/Cinemachine warp; (5) CharacterController step/slope; (6) Terrain tile additive load hoàn thành sau rebase; (7) NavMeshAgent path và OffMeshLink; (8) world-space particles/trails/line renderer; (9) shader noise; (10) checkpoint save/reload với origin khác; (11) multiplayer clients có hai origins; (12) Player p95, riêng frame shift, memory/GC. **Edit Mode test** xác minh toán học; **Player trên thiết bị đích** mới có bằng chứng trực tiếp về physics, camera hình ảnh, streaming và chi phí.

### 15.3. Tiêu chí hoàn thành

- Nắm được precision của `float` ở khoảng cách lớn và khi nào floating origin có ích.
- Tách **global absolute double/sector** khỏi **Unity local Vector3**.
- Áp dụng đúng `OriginAbsolute + Local = Absolute` trước/sau rebase; tính đúng dấu âm và grid.
- Dịch đúng một lần mỗi root, bảo toàn Rigidbody velocity/rotation và relative positions.
- Kiểm camera/history, collider/raycast, NavMesh, Terrain streaming, VFX và shader world-space theo phiên bản đang dùng.
- Lưu checkpoint theo ZoneId và absolute position, chọn origin trước khi spawn sau load.
- Thiết kế test bảo toàn vị trí, camera và save; đo hitch tại frame rebase thay vì chỉ nhìn P95.

**Kết quả cần đạt:** người học có thể thử dịch gốc tọa độ khi nhân vật đi xa trong một vùng Terrain Unity, kiểm rằng vật lý và camera vẫn giữ quan hệ đúng, điểm lưu luôn khôi phục vị trí tuyệt đối, và phối hợp các hệ streaming/camera/VFX với một origin revision nhất quán; đồng thời đo được chi phí và giới hạn trên Player trước khi áp dụng cho thế giới chơi lớn.
