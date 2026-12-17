# Thao tác position, rotation và scale trong không gian cục bộ hoặc toàn cục

Trong Unity, mỗi **GameObject** có một component **Transform** để xác định vị trí (*position*), hướng xoay (*rotation*) và tỉ lệ (*scale*). Điều quan trọng là những giá trị này có thể được hiểu theo **không gian toàn cục** (*world space*) hoặc **không gian cục bộ** (*local space*) của đối tượng cha. Khi một vật thể được đặt trong nhiều cấp cha–con, cùng một bộ tọa độ cục bộ có thể tương ứng với những vị trí khác nhau trên thế giới trò chơi.

Bài học thuộc chương **GameObject và Transform** của module **GAME_UNITY**. Các thao tác này là nền tảng để dựng scene, bố trí prefab, lập trình hành vi bằng C# và `MonoBehaviour`, gắn camera, bố trí điểm xuất hiện, điều khiển nhân vật cũng như phối hợp với vật lý, hình ảnh và tài nguyên khi phát hành trò chơi trên thiết bị đích.

Sau khi học, bạn có thể:

- Giải thích mối quan hệ giữa `Transform` của đối tượng cha và con.
- Phân biệt `position`/`localPosition`, `rotation`/`localRotation`, `localScale`/`lossyScale`.
- Di chuyển, xoay và thay đổi kích thước bằng Inspector hoặc C# theo hệ tọa độ phù hợp.
- Chuyển điểm, hướng và vector giữa không gian cục bộ và toàn cục.
- Giải thích điều gì xảy ra khi đổi cha bằng `SetParent`; tránh những lỗi phổ biến với prefab, camera và `Rigidbody`.

## 1. Hai hệ tọa độ của Transform

Unity dùng các trục **X, Y, Z** trong không gian 3D: thường X sang phải, Y lên trên và Z hướng về phía trước khi nhìn theo các trục cơ sở của thế giới. Mỗi GameObject có ba trục riêng, có thể quay theo đối tượng. Trong dự án 2D thông dụng, vị trí thường nằm trên mặt phẳng XY và góc xoay nhìn từ camera thường quanh trục Z.

- **World space (toàn cục):** gốc và các trục cố định của scene. Ví dụ `transform.position` là tọa độ của GameObject trong thế giới.
- **Local space (cục bộ):** hệ tọa độ gắn với **Transform của đối tượng cha**. Ví dụ `transform.localPosition` diễn tả vị trí đối tượng con so với cha, trước khi áp dụng phép biến đổi của cha.
- **Object/self space (hệ trục của chính đối tượng):** khi gọi `Translate` hoặc `Rotate` với `Space.Self`, vector/góc tác động theo trục hiện tại của chính đối tượng đó. Không nên nhầm tự động với `localPosition`, vì `localPosition` được đo trong không gian **cha**.

Một GameObject **không có cha** (đối tượng gốc trong Hierarchy) sẽ có `position` bằng `localPosition` và `rotation` bằng `localRotation`. Với đối tượng con, phép biến đổi của cha ảnh hưởng đến cách dữ liệu local trở thành world.

### So sánh nhanh các thuộc tính

| Thuộc tính C# | Không gian | Dạng giá trị | Ý nghĩa khi thao tác |
| --- | --- | --- | --- |
| `transform.position` | World | `Vector3` | Vị trí cuối cùng của GameObject trong scene. |
| `transform.localPosition` | Parent-local | `Vector3` | Vị trí tương đối với Transform cha. |
| `transform.rotation` | World | `Quaternion` | Hướng xoay tổng hợp trong thế giới. |
| `transform.localRotation` | Parent-local | `Quaternion` | Hướng xoay tương đối với cha. |
| `transform.eulerAngles` | World | `Vector3` | Một cách biểu diễn góc Euler theo độ của hướng xoay world. |
| `transform.localEulerAngles` | Parent-local | `Vector3` | Một cách biểu diễn góc Euler theo độ của hướng xoay local. |
| `transform.localScale` | Local | `Vector3` | Hệ số scale của GameObject so với cha. |
| `transform.lossyScale` | World, xấp xỉ | `Vector3` chỉ đọc | Tỉ lệ tổng hợp hữu ích để quan sát; có giới hạn với hierarchy phức tạp. |

**Lưu ý:** Unity không có thuộc tính `transform.scale` để gán trực tiếp world scale. Không nên lấy `lossyScale` làm một đối ứng có thể gán của `localScale`.

## 2. Hierarchy làm thay đổi kết quả trong thế giới

Ví dụ một scene có cấu trúc:

```text
Scene
└── PlatformRoot          (Transform cha)
    ├── Beacon            (Transform con)
    └── CameraAnchor      (Transform con)
```

Đặt `PlatformRoot` tại world position **(10, 0, 0)**, không xoay và scale **(1, 1, 1)**. Đặt `Beacon` với local position **(2, 1, 0)**, local rotation bằng 0 và local scale bằng 1.

| Đối tượng | Local position | World position |
| --- | --- | --- |
| `PlatformRoot` | (10, 0, 0) | (10, 0, 0) |
| `Beacon` | (2, 1, 0) | **(12, 1, 0)** |

Nếu bạn **chỉ di chuyển cha** từ (10, 0, 0) sang (15, 0, 0), `Beacon.localPosition` vẫn là (2, 1, 0), nhưng `Beacon.position` trở thành **(17, 1, 0)**. Đây là lý do nên nhóm các vật thể chuyển động cùng nhau dưới một Transform cha.

Nếu cha **xoay 90° quanh trục Y**, vector lệch cục bộ của con cũng được xoay. Với scale cha bằng 1, `Beacon` tại local (2, 1, 0) sẽ có độ lệch world **(0, 1, −2)** so với cha. Khi cha ở (10, 0, 0), world position của con là **(10, 1, −2)**. Nếu cha còn có scale khác 1, độ lệch sẽ tiếp tục bị scale trước khi được xoay và tịnh tiến.

Sơ đồ quan hệ phép biến đổi:

```mermaid
flowchart TD
    A["World axes của scene"] --> B["Transform cha: position, rotation, scale"]
    B --> C["Transform con: localPosition, localRotation, localScale"]
    C --> D["Kết quả world của con"]
    B --> D
    D --> E["Hình ảnh, camera, điểm xuất hiện và collider trong scene"]
```

Ở cấp đối tượng con trực tiếp, có thể xem phép tính tọa độ như:

```text
child.position = parent.TransformPoint(child.localPosition)
child.rotation = parent.rotation * child.localRotation
```

Công thức vị trí đã bao gồm translation, rotation và scale của cha. Công thức hướng xoay dùng phép nhân quaternion theo đúng thứ tự. Khi cha có scale không đều và các cấp con xoay khác nhau, phép biến đổi tổng hợp còn có thể tạo hiệu ứng **xiên (shear)**; khi đó không thể mô tả chính xác mọi thứ chỉ bằng một bộ world position–rotation–scale đơn giản.

## 3. Thao tác trong Scene và Inspector

Trong **Hierarchy**, chọn GameObject và quan sát component **Transform** trong **Inspector**:

1. Chỉnh **Position** để đặt vị trí, **Rotation** để chỉnh góc xoay theo độ, **Scale** để thay đổi tỉ lệ theo ba trục.
2. Chọn công cụ **Move**, **Rotate** hoặc **Scale** trong **Scene view** để kéo trực tiếp các gizmo của đối tượng.
3. Dùng lựa chọn **Global/Local** của công cụ Scene view để thay đổi hướng các trục tay nắm khi thao tác. Chế độ gizmo giúp thao tác theo hướng thế giới hoặc hướng của vật thể; chuyển chế độ này **không tự thay đổi** dữ liệu Transform.
4. Thử kéo một đối tượng vào dưới GameObject khác trong **Hierarchy** để tạo quan hệ cha–con. Quan sát giá trị trong Inspector trước và sau khi đổi cha.

**Các ô Position/Rotation/Scale của Transform trong Inspector thể hiện giá trị local khi có cha.** Muốn đọc giá trị world chính xác của đối tượng con, bạn có thể truy cập các thuộc tính `transform.position` và `transform.rotation` bằng script hoặc công cụ kiểm tra phù hợp.

Khi chỉnh trực tiếp một **prefab instance**, cần nhận biết giá trị nào đã trở thành **override** so với prefab nguồn. Khi điều chỉnh một Transform cha trong prefab, vị trí hiển thị của nhiều con có thể thay đổi dù không hề sửa từng `localPosition`.

## 4. Đặt position bằng C#

Để **đưa một đối tượng tới tọa độ cụ thể**, hãy gán thuộc tính phù hợp:

```csharp
using UnityEngine;

public class SpawnPlacement : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Start()
    {
        if (target == null)
        {
            Debug.LogError("Chưa gán Target trong Inspector.", this);
            return;
        }

        // Đặt tại vị trí (3, 1, -2) trong thế giới.
        target.position = new Vector3(3f, 1f, -2f);

        // Đặt tại vị trí (0, 1, 2) so với Transform cha.
        // Nếu có cha, world position có thể khác (0, 1, 2).
        target.localPosition = new Vector3(0f, 1f, 2f);
    }
}
```

Ở ví dụ này, lệnh **thứ hai ghi đè kết quả vị trí của lệnh thứ nhất**: mục đích là minh họa hai cách đặt vị trí, không phải cộng dồn hai phép dịch chuyển. Khi triển khai chức năng thật, chọn một cách theo hợp đồng tọa độ của đối tượng.

### Di chuyển tương đối theo trục world hoặc trục self

`Transform.Translate` nhận vector dịch chuyển và đối số `Space`:

```csharp
// Đi thẳng theo trục Z của thế giới, bất kể đối tượng đang quay.
transform.Translate(Vector3.forward * 3f, Space.World);

// Đi thẳng theo trục Z của chính đối tượng sau khi đã xoay.
transform.Translate(Vector3.forward * 3f, Space.Self);
```

Khi đối tượng đã quay về một hướng khác, hai lệnh tạo kết quả khác nhau. Nếu muốn di chuyển theo vận tốc trong `Update()`, nhân độ dịch chuyển theo giây với `Time.deltaTime`:

```csharp
private void Update()
{
    float metersPerSecond = 2f;
    transform.Translate(
        Vector3.forward * metersPerSecond * Time.deltaTime,
        Space.Self);
}
```

Trong mô hình trên, `Space.Self` dùng các trục hiện tại của **đối tượng**; `Space.World` dùng các trục cố định của thế giới. Việc đối tượng có cha **không biến `Space.Self` thành hệ trục của cha**.

Nếu đã có **tọa độ đích trong world space**, có thể gán `position` hoặc dùng `Vector3.MoveTowards` để dịch chuyển theo bước khoảng cách có giới hạn:

```csharp
Vector3 destination = new Vector3(5f, 0f, 8f);
float step = 4f * Time.deltaTime; // tối đa 4 đơn vị thế giới/giây
transform.position = Vector3.MoveTowards(
    transform.position, destination, step);
```

Với đối tượng chịu **động lực học Rigidbody**, cần xem mục 9 trước khi áp dụng việc thay đổi `transform.position` mỗi frame.

## 5. Đặt và cập nhật rotation

Unity lưu hướng xoay bằng **`Quaternion`**. Các ô Rotation trong Inspector và những thuộc tính `eulerAngles`/`localEulerAngles` giúp con người nhập góc quanh X, Y, Z bằng **độ**, nhưng Euler không phải cách biểu diễn duy nhất của một hướng xoay. Một hướng có thể hiển thị bằng nhiều bộ góc khác nhau.

### Gán hướng xoay world và local

```csharp
// Hướng world: quay 90 độ quanh trục Y của thế giới.
transform.rotation = Quaternion.Euler(0f, 90f, 0f);

// Hướng local: không xoay so với Transform cha.
// Nếu cha đang quay 90 độ Y, world rotation vẫn theo hướng của cha.
transform.localRotation = Quaternion.identity;
```

`Quaternion.identity` là hướng xoay đơn vị (không xoay tương đối với hệ trục tham chiếu). Khi cha đang quay, đặt `localRotation = Quaternion.identity` làm con thẳng hướng với cha, **không nhất thiết** làm con thẳng với trục thế giới.

### Xoay tăng dần và xoay tới mục tiêu

```csharp
// Xoay thêm 60 độ/giây quanh trục Y của thế giới.
transform.Rotate(
    Vector3.up,
    60f * Time.deltaTime,
    Space.World);

// Xoay thêm 60 độ/giây quanh trục Y cục bộ của chính đối tượng.
transform.Rotate(
    Vector3.up,
    60f * Time.deltaTime,
    Space.Self);
```

Để xoay dần tới một đích với tốc độ góc giới hạn:

```csharp
Quaternion desiredWorldRotation = Quaternion.Euler(0f, 180f, 0f);
transform.rotation = Quaternion.RotateTowards(
    transform.rotation,
    desiredWorldRotation,
    90f * Time.deltaTime); // tối đa 90 độ/giây
```

`Quaternion.RotateTowards` phù hợp khi yêu cầu tốc độ góc theo độ/giây. `Quaternion.Slerp` thích hợp cho nội suy theo tham số tiến độ `t` trong khoảng 0 đến 1; dùng `Time.deltaTime` trực tiếp như một `t` lặp mỗi frame sẽ tạo kiểu tiến gần dần, không phải một thời gian quay cố định.

### Những nhầm lẫn về Euler

- Không viết `transform.rotation = new Quaternion(0, 90, 0, 0)` để thể hiện góc Y 90°. Các thành phần của `Quaternion` **không phải** góc Euler; hãy dùng `Quaternion.Euler(0, 90, 0)`.
- Không giả định `transform.eulerAngles` trả về đúng các con số vừa nhập. Unity có thể biểu diễn cùng một hướng bằng bộ góc khác, ví dụ góc âm được hiển thị theo miền 0–360 độ.
- Không cộng góc Euler vào mọi trục một cách tùy tiện trong hệ thống xoay phức tạp: có thể gặp nhập nhằng thứ tự quay và hiện tượng **gimbal lock**. Khi tính toán xoay liên tục hoặc nội suy, ưu tiên API quaternion.
- Muốn một đối tượng nhìn về mục tiêu có thể dùng `transform.LookAt(targetPosition)` (trong 3D), nhưng cần xét vector up và quy ước trục hướng về trước của model.

## 6. Scale: tỉ lệ cục bộ và ảnh hưởng từ cha

`localScale` diễn tả hệ số phóng/thu theo các trục của Transform trong quan hệ phân cấp. Ví dụ:

```csharp
transform.localScale = Vector3.one;                 // (1, 1, 1)
transform.localScale = new Vector3(2f, 1f, 0.5f);  // rộng gấp đôi X, nửa Z
```

Nếu cha có scale (2, 2, 2) và con có `localScale` (0.5, 1, 1), trong hierarchy đơn giản không có hiệu ứng shear, tỉ lệ world của con sẽ tương ứng (1, 2, 2). Khi thay đổi scale của cha, kích thước hiển thị, khoảng cách offset của con và trong nhiều trường hợp cả collider cũng chịu ảnh hưởng.

| Trường hợp | Cần lưu ý |
| --- | --- |
| Scale đồng đều `(2, 2, 2)` | Giữ tỉ lệ hình dạng, chỉ thay đổi kích thước. |
| Scale không đồng đều `(2, 1, 0.5)` | Có thể làm méo mesh, ảnh hưởng hệ thống vật lý và hành vi của các con khi xoay. |
| Scale âm `(-1, 1, 1)` | Có thể tạo hiệu ứng lật, đảo chiều mặt hoặc thay đổi cách hiển thị/va chạm tùy thành phần. |
| Scale bằng 0 trên một trục | Làm phẳng hình học trên trục đó; phép đổi hệ tọa độ ngược có thể không khả nghịch. |
| Cha scale không đồng đều và con xoay | Phép biến đổi tổng hợp có thể bị shear; `lossyScale` chỉ là phép xấp xỉ. |

`transform.lossyScale` là thuộc tính **chỉ đọc** dùng quan sát tỉ lệ world xấp xỉ. Unity không bảo đảm world scale là ba số chính xác, độc lập trong mọi hierarchy có shear. Muốn một vật thể có kích thước thế giới ổn định, thường cần điều chỉnh **cấu trúc cha–con và các scale liên quan**, thay vì cố viết vào `lossyScale`.

**Khuyến nghị bố trí scene:** dùng GameObject cha scale (1, 1, 1) cho các hệ thống chuyển động, điểm neo, camera rig và đối tượng vật lý khi có thể; scale hình ảnh/mesh ở một đối tượng con riêng để giảm tác dụng phụ lên các thành phần khác.

## 7. Chuyển đổi điểm, hướng và vector giữa hai không gian

Giả sử `anchor` là Transform của một bệ di chuyển. Bạn muốn đặt một điểm xuất hiện **cách bệ 2 đơn vị theo trục forward của bệ** và **cao hơn bệ 1 đơn vị theo trục up của bệ**, dù bệ có di chuyển hoặc xoay.

```csharp
using UnityEngine;

public class AnchorPositionExample : MonoBehaviour
{
    [SerializeField] private Transform anchor;
    [SerializeField] private Transform marker;

    private void Start()
    {
        if (anchor == null || marker == null)
        {
            Debug.LogError("Thiếu Anchor hoặc Marker.", this);
            return;
        }

        Vector3 localPoint = new Vector3(0f, 1f, 2f);
        Vector3 worldPoint = anchor.TransformPoint(localPoint);

        marker.position = worldPoint;

        // Chuyển lại world point thành tọa độ trong hệ trục của anchor.
        Vector3 reconstructed = anchor.InverseTransformPoint(worldPoint);
        Debug.Log("Local point: " + reconstructed, this);
    }
}
```

Hai nhóm API khác nhau ở cách xử lý **tịnh tiến, xoay và scale**:

| API | Chuyển đổi gì? | Tịnh tiến? | Xoay? | Scale? |
| --- | --- | --- | --- | --- |
| `TransformPoint(localPoint)` / `InverseTransformPoint(worldPoint)` | **Điểm/vị trí** | Có | Có | Có |
| `TransformDirection(localDirection)` / `InverseTransformDirection(worldDirection)` | **Hướng** | Không | Có | Không |
| `TransformVector(localVector)` / `InverseTransformVector(worldVector)` | **Vector có độ dài**, ví dụ độ lệch chịu scale | Không | Có | Có |

Ví dụ:

```csharp
Vector3 worldPoint = anchor.TransformPoint(new Vector3(0f, 0f, 2f));
Vector3 worldForwardDirection = anchor.TransformDirection(Vector3.forward);
Vector3 scaledWorldOffset = anchor.TransformVector(new Vector3(0f, 0f, 2f));
```

Khi `anchor` có scale không bằng 1, độ dài `scaledWorldOffset` có thể khác 2, còn `worldForwardDirection` biểu diễn hướng đã xoay mà không bị scale. Nếu cần đi **đúng 2 đơn vị world** theo hướng forward, có thể dùng `anchor.position + anchor.forward * 2f`, thay vì mặc định xem `TransformPoint(new Vector3(0,0,2))` luôn cách cha đúng 2 đơn vị world.

**Tránh nhầm world/local với screen space:** tọa độ chuột/touch trên màn hình là một hệ tọa độ khác. Nếu cần đặt vật thể theo vị trí chạm, phải chuyển từ màn hình sang world bằng camera và một độ sâu/mặt phẳng xác định, rồi mới dùng `InverseTransformPoint` nếu cần chuyển world sang local của cha.

## 8. Đổi cha bằng SetParent: giữ world hay giữ local?

Đổi cha có thể được thực hiện bằng kéo thả trong Hierarchy hoặc bằng C#. Khi dùng API, tham số `worldPositionStays` cho biết Unity nên ưu tiên giữ phép biến đổi world hay giữ các giá trị local:

```csharp
// Thay cha và cố gắng giữ nguyên vị trí/hướng/kích thước trong world.
child.SetParent(newParent, true);

// Thay cha, giữ nguyên các giá trị Transform cục bộ trước đó.
// Kết quả hiển thị trong world sẽ thay đổi theo newParent.
child.SetParent(newParent, false);
```

Nếu bỏ tham số thứ hai, `SetParent(newParent)` mặc định dùng `worldPositionStays = true`. Unity điều chỉnh các giá trị local để duy trì world transform trong khả năng biểu diễn của Transform; các cấu trúc có scale không đều và shear có thể khiến việc giữ world scale không hoàn toàn như mong đợi.

| Ý định | Nên chọn | Ví dụ |
| --- | --- | --- |
| Nhặt một vật và chuyển nó vào container mà vẫn giữ vị trí hiện tại trong world | `SetParent(container, true)` | Vật không nhảy vị trí ngay tại thời điểm gán cha. |
| Gắn một hiệu ứng vào điểm neo để nó mang cùng offset cục bộ đang có | `SetParent(anchor, false)` | Hiệu ứng chuyển tới vị trí tương ứng offset local dưới cha mới. |
| Bỏ cha nhưng muốn vật nằm nguyên vị trí thế giới | `SetParent(null, true)` | Vật trở thành root GameObject và vẫn ở vị trí world trước đó. |

Với thao tác **lắp ráp prefab**, nên xác định trước xem mỗi phần được bố trí theo offset local của một điểm neo hay theo world position. Nếu quy tắc không rõ ràng, các đối tượng có thể “nhảy” khi được gắn vào một rig khác.

## 9. Viết MonoBehaviour điều khiển chuyển động đúng hệ tọa độ

Tạo script `TransformMotionDemo.cs`, gắn vào một GameObject điều khiển, gán `target` đến một Cube hoặc prefab thử nghiệm:

```csharp
using UnityEngine;

public class TransformMotionDemo : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private bool useWorldAxes = false;
    [SerializeField, Min(0f)] private float moveSpeed = 2f;
    [SerializeField, Min(0f)] private float turnSpeedDegrees = 45f;

    private void Awake()
    {
        if (target == null)
        {
            Debug.LogError(
                "[TRANSFORM_TARGET_MISSING] Gán Target trong Inspector.",
                this);
            enabled = false;
        }
    }

    private void Update()
    {
        Space space = useWorldAxes ? Space.World : Space.Self;

        // Dịch theo trục Z world hoặc Z của chính đối tượng.
        target.Translate(
            Vector3.forward * moveSpeed * Time.deltaTime,
            space);

        // Xoay theo trục Y world hoặc Y của chính đối tượng.
        target.Rotate(
            Vector3.up,
            turnSpeedDegrees * Time.deltaTime,
            space);
    }
}
```

**Cách quan sát:** đặt Cube xoay sẵn khoảng 45° quanh Y, chạy với `useWorldAxes = false` và xem Cube tiến theo hướng hiện tại; sau đó thử `useWorldAxes = true` để Cube dịch dọc trục Z thế giới. Việc xoay cũng thay đổi theo hệ trục được chọn, đặc biệt dễ nhận thấy nếu thử đối tượng có cả góc nghiêng quanh X/Z.

`Time.deltaTime` giúp độ dịch chuyển và góc tăng **theo thời gian**, không phải cộng một lượng cố định mỗi frame. Trong ví dụ này, `Translate`/`Rotate` là điều khiển trực tiếp `Transform` của đối tượng **không dùng dynamic Rigidbody**.

### Khi có Rigidbody hoặc Rigidbody2D

Một GameObject có `Rigidbody` động chịu ảnh hưởng của physics solver, vận tốc, lực, va chạm và bước thời gian vật lý. Việc liên tục ghi `transform.position`/`rotation` trong `Update` có thể làm kết quả va chạm và nội suy không nhất quán.

- Nếu điều khiển bằng lực/vận tốc, chọn cơ chế `Rigidbody` phù hợp và áp dụng trong `FixedUpdate()` theo thiết kế vật lý.
- Khi cần chuyển động có chủ đích cho Rigidbody phù hợp, tìm hiểu `Rigidbody.MovePosition` và `Rigidbody.MoveRotation` cùng chế độ kinematic/interpolation; không coi chúng là thay thế hoàn toàn cho điều khiển lực của rigidbody động.
- Một đối tượng có collider/phần hình ảnh được scale qua nhiều cấp cha có thể cho kết quả vật lý khó dự đoán; giữ hierarchy vật lý đơn giản và kiểm tra trên Player của thiết bị đích.
- Trong 2D, dùng `Rigidbody2D`, các thành phần Collider2D và phép xoay phù hợp với mặt phẳng XY. Không trộn các API vật lý 2D và 3D vào cùng một bài toán va chạm.

Với camera, UI, hiệu ứng và điểm spawn không chịu vật lý động, thay đổi Transform trực tiếp có thể là lựa chọn hợp lý. Quan trọng là phân biệt **đổi hệ tọa độ** với **quy tắc điều khiển chuyển động** của từng hệ thống.

## 10. Thực hành có thể tự đối chiếu

**Bài thực hành:** tạo một bệ quay và một điểm đánh dấu con; so sánh tọa độ local/world trước và sau các thao tác.

**Điều kiện:** một Unity 3D scene mới hoặc scene thử nghiệm có thể chạy Play Mode. Không cần package hay dịch vụ ngoài.

1. Tạo Empty GameObject tên `PlatformRoot`, đặt **Position = (5, 0, −3)**, **Rotation = (0, 90, 0)** và **Scale = (2, 1, 1)**.
2. Tạo Cube tên `Beacon` làm **con trực tiếp** của `PlatformRoot`. Đặt **Local Position = (1, 2, 1)**, **Local Rotation = (0, 0, 0)** và **Local Scale = (1, 1, 1)**.
3. Quan sát vị trí Cube trong Scene view; dùng script `TransformProbe` bên dưới để in ra world/local của chính Cube.
4. Không đổi cha, sửa `Beacon.localPosition` từ **(1, 2, 1)** thành **(2, 2, 1)**. Kiểm tra world position thay đổi như dự đoán.
5. Đưa `Beacon.localPosition` về (1, 2, 1), sau đó đổi `PlatformRoot` Rotation thành (0, 0, 0). So sánh kết quả: cùng local position nhưng world position khác vì cha quay khác.
6. Tạo thêm một Empty GameObject `AlternateRoot` ở world origin, Rotation (0, 0, 0), Scale (1, 1, 1). Thử gọi `SetParent(AlternateRoot, true)` và sau đó thử lại từ trạng thái ban đầu với `SetParent(AlternateRoot, false)`; ghi nhận sự khác biệt.

```csharp
using UnityEngine;

public class TransformProbe : MonoBehaviour
{
    [ContextMenu("Log Local And World Transform")]
    private void LogTransform()
    {
        Debug.Log(
            "object=" + name
            + " localPosition=" + transform.localPosition
            + " worldPosition=" + transform.position
            + " localRotation=" + transform.localRotation.eulerAngles
            + " worldRotation=" + transform.rotation.eulerAngles
            + " localScale=" + transform.localScale
            + " approximateWorldScale=" + transform.lossyScale,
            this);
    }
}
```

Gắn `TransformProbe` lên `Beacon`, chọn component trong Inspector và dùng menu ngữ cảnh **Log Local And World Transform**. Attribute `ContextMenu` cho phép gọi phương thức kiểm tra từ Editor; nội dung tính toán vẫn dựa trên API runtime của `Transform`. Script chỉ in log, không sửa scene.

### Kết quả mong đợi cho hai cấu hình đầu

Vì cha tại **(5, 0, −3)**, xoay Y **90°**, scale **(2, 1, 1)**:

- `Beacon.localPosition = (1, 2, 1)` ⇒ sau scale của cha, offset là (2, 2, 1); xoay Y 90° cho offset world (1, 2, −2); vì vậy **`Beacon.position ≈ (6, 2, −5)`**.
- `Beacon.localPosition = (2, 2, 1)` ⇒ offset sau scale là (4, 2, 1); xoay Y 90° cho (1, 2, −4); vì vậy **`Beacon.position ≈ (6, 2, −7)`**.
- Nếu đưa Rotation của cha về (0, 0, 0) với `Beacon.localPosition = (1, 2, 1)`, world position của con sẽ là **(7, 2, −2)**.

Các giá trị có thể hiển thị với sai số số thực nhỏ. Khi viết phép kiểm tra tự động, hãy dùng dung sai phù hợp thay vì đòi mọi thành phần `float` bằng nhau tuyệt đối.

**Tiêu chí hoàn thành:** bạn phân biệt được local/world của một GameObject con, dự đoán được vị trí khi cha dịch chuyển/xoay/scale, giải thích được hai chế độ `SetParent` và lựa chọn đúng API để di chuyển một đối tượng theo trục world hoặc theo hướng đang nhìn.

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Đổi `localPosition` mà object không tới đúng tọa độ world mong muốn | Đối tượng có cha đang di chuyển/xoay/scale | Kiểm tra chuỗi cha; nếu tọa độ đích thuộc world, gán `position`. |
| Gắn object vào cha mới khiến object “nhảy” | Dùng `SetParent` không đúng ý định hoặc áp dụng offset local cũ | Quyết định cần giữ world hay local; dùng tham số `worldPositionStays` tương ứng. |
| Đối tượng di chuyển chéo khi dùng `Space.Self` | Trục cục bộ đã xoay cùng object | Nếu muốn đi dọc world Z, dùng `Space.World` hoặc vector world rõ ràng. |
| Xoay không giống góc nhập trong Inspector | Nhầm Quaternion với Euler hoặc khác thứ tự/phạm vi góc | Dùng `Quaternion.Euler`, kiểm tra `rotation` và `localRotation`. |
| Đối tượng con phóng to/méo bất ngờ | Scale không đồng đều ở nhiều cấp cha, kết hợp rotation | Đưa scale sang mesh con, giữ cha của rig và physics đơn giản. |
| Không gán được “world scale” như mong muốn | `lossyScale` chỉ đọc, có thể xấp xỉ do shear | Tổ chức lại hierarchy, điều chỉnh `localScale` ở cấp thích hợp. |
| Nhân vật Rigidbody đi xuyên/giật khi điều khiển | Gán Transform trực tiếp sai nhịp với physics | Kiểm tra Rigidbody và đường điều khiển trong `FixedUpdate`. |
| Vật ở đúng Scene view nhưng không thấy trong Game view | Camera không nhìn tới đối tượng, clipping/layer/culling khác | Xem Camera, vị trí world, scale và layer; thử Player khi cần. |

## 12. Câu hỏi tự kiểm tra

Hãy trả lời trước khi xem phần đối chiếu:

1. `transform.position` và `transform.localPosition` khác nhau thế nào khi GameObject có cha?
2. Nếu cha ở (10, 0, 0), không xoay, scale (1, 1, 1), con có `localPosition = (0, 2, 3)` thì world position của con là bao nhiêu?
3. `Translate(Vector3.forward, Space.Self)` dùng trục của chính object hay trục của cha?
4. Khi nào dùng `TransformPoint` thay cho `TransformDirection`?
5. Vì sao không thể xem `lossyScale` là thuộc tính world scale chính xác để gán cho mọi hierarchy?
6. Muốn đổi cha nhưng giữ vị trí của vật trong thế giới, dùng `SetParent(newParent, true)` hay `SetParent(newParent, false)`?
7. Vì sao gán `new Quaternion(0, 90, 0, 0)` không phải cách đặt Rotation Y 90 độ?
8. Với Rigidbody động, có nên tùy tiện ghi `transform.position` mỗi `Update()` để mô phỏng chuyển động vật lý không?

**Gợi ý đối chiếu:**

1. `position` là vị trí trong world; `localPosition` được đo so với Transform cha và chịu tác động của phép biến đổi cha khi hiển thị ra world.
2. **(10, 2, 3)** vì cha chỉ tịnh tiến (10, 0, 0), không xoay hay scale bổ sung.
3. **Trục của chính object**. `Space.World` mới dùng trục thế giới.
4. `TransformPoint` cho **điểm/vị trí** và bao gồm tịnh tiến, xoay, scale; `TransformDirection` cho **hướng** và chỉ xét xoay.
5. Scale không đều kết hợp xoay ở nhiều cấp có thể tạo shear; `lossyScale` là dữ liệu chỉ đọc, có thể xấp xỉ và không có phép gán world scale tổng quát.
6. Dùng **`SetParent(newParent, true)`** để ưu tiên giữ world transform khi đổi cha.
7. Constructor của `Quaternion` nhận bốn thành phần quaternion, **không phải** góc Euler theo độ. Dùng `Quaternion.Euler(0f, 90f, 0f)`.
8. **Không.** Cần dùng đường điều khiển phù hợp với Rigidbody và nhịp cập nhật vật lý, tùy yêu cầu về vận tốc, lực, kinematic và collision.

Trong quá trình làm trò chơi Unity, hãy luôn xác định **tọa độ đang thuộc không gian nào** trước khi chỉnh một Transform. Quy tắc này giúp scene và prefab hoạt động nhất quán, camera/điểm neo giữ đúng tương quan, logic C# dễ kiểm thử và giảm lỗi khi tích hợp vật lý hoặc chuyển sang Player trên thiết bị đích.
