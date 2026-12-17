# Thiết kế quan hệ cha con và hệ quả của biến đổi phân cấp trong Unity

Trong Unity, một **GameObject** có thể chứa nhiều **component** và được đặt làm **con** của GameObject khác trong cửa sổ **Hierarchy**. Khi đó, cách bạn đặt **Position**, **Rotation**, **Scale** không còn chỉ quyết định hình dáng của từng vật thể riêng lẻ: các phép biến đổi của **cha** sẽ ảnh hưởng đến vị trí, hướng và kích thước hiển thị của **toàn bộ nhánh con**. Hiểu mối quan hệ này giúp thiết kế nhân vật có trang bị, camera theo dõi, bộ phận máy chuyển động, level và prefab dễ tái sử dụng.

Bài thuộc chương **GameObject và Transform** của **GAME_UNITY**. Nội dung gắn với quy trình phát triển trò chơi bằng Unity: tổ chức Scene, GameObject/prefab, điều khiển bằng C# và MonoBehaviour, tương tác với vật lý/hình ảnh/âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Xây dựng cây GameObject cha – con phù hợp với chức năng thay vì chỉ nhóm theo hình ảnh.
2. Phân biệt **tọa độ cục bộ** (local) và **tọa độ thế giới** (world), cùng tác động của thay đổi Transform ở từng cấp.
3. Dự đoán vị trí thế giới của một con từ Position, Rotation, Scale của cha và Position cục bộ của con.
4. Dùng các API `parent`, `SetParent`, `position`, `localPosition`, `rotation`, `localRotation`, `TransformPoint` và `InverseTransformPoint`.
5. Chọn đúng chế độ **giữ tọa độ thế giới** hoặc **giữ tọa độ cục bộ** khi đổi cha.
6. Phát hiện tác động ngoài ý muốn tới collider, Rigidbody, hoạt động của script, prefab và hiệu năng.

## 2. Cây Hierarchy và ý nghĩa của quan hệ cha – con

Trong một Scene, Unity hiển thị GameObject theo cấu trúc cây. Đối tượng nằm đầu nhánh là **root** (không có cha trong Scene); mỗi GameObject chỉ có **một Transform cha trực tiếp** tại một thời điểm, nhưng một cha có thể chứa nhiều con.

~~~text
Scene
├── LevelRoot
│   ├── Ground
│   ├── Building
│   │   ├── Door
│   │   └── Window
│   └── DecorationRoot
│       ├── Tree_A
│       └── Tree_B
└── PlayerRoot
    ├── Body
    ├── WeaponPivot
    │   └── WeaponModel
    │       └── MuzzlePoint
    └── CameraTarget
~~~

Trong ví dụ, nếu `WeaponPivot` xoay, `WeaponModel` và `MuzzlePoint` đổi hướng/đổi vị trí thế giới theo pivot. Khi `PlayerRoot` di chuyển, những nhánh con cũng di chuyển theo. `WeaponModel` không cần tự cập nhật vị trí mỗi frame để “bám” vào điểm gắn nếu đã có parent thích hợp.

**Quan hệ cha – con trong Hierarchy trước hết là quan hệ Transform**. Nó không tự động có nghĩa:

- Cha là “chủ sở hữu nghiệp vụ” của mọi dữ liệu trong các script con.
- Một component trên cha luôn tự tìm được component ở mọi con. `GetComponent<T>()` chỉ tìm trên GameObject đang gọi; khi cần tìm trong nhánh dùng API phù hợp như `GetComponentInChildren<T>()` và kiểm tra phạm vi tìm kiếm.
- Mọi con đều có cùng component hoặc cùng cơ chế vật lý. Mỗi GameObject mang component riêng; các quan hệ Rigidbody/collider còn có quy tắc của hệ vật lý.

**Thiết kế tốt:** đặt làm con khi các đối tượng **nên cùng chịu một phép biến đổi** hoặc có quan hệ không gian rõ ràng. Ví dụ, đầu súng nên gắn theo thân súng; các đèn đường của cả một khu phố có thể cùng thuộc một `StreetPropsRoot` để di dời khu vực. Đừng tạo một cây quá sâu chỉ để phân loại tên nếu các phần không có nhu cầu kế thừa Transform.

## 3. Transform của cha, Transform của con: local và world

Mọi GameObject thông thường có `Transform` với ba nhóm phép biến đổi:

| Thuộc tính | Giá trị cục bộ | Giá trị thế giới |
| --- | --- | --- |
| Vị trí | `localPosition`: vị trí so với gốc tọa độ của cha | `position`: vị trí trong Scene/world |
| Hướng quay | `localRotation`: Quaternion so với hướng của cha | `rotation`: Quaternion theo thế giới |
| Tỉ lệ | `localScale`: tỉ lệ theo trục cục bộ | Không có property `worldScale` độc lập chính xác trong mọi tình huống; `lossyScale` là cách Unity cung cấp xấp xỉ tỉ lệ tổng hợp |

Trong **Inspector**, Position, Rotation và Scale của Transform thường được nhập dưới dạng **local** so với cha. Khi đối tượng không có cha, Position/Rotation cục bộ tương ứng với thế giới, và Scale cục bộ chính là Scale của root.

Các trục cơ bản có màu **X đỏ**, **Y xanh lá**, **Z xanh dương**. Trong Scene 3D thông thường, Y được dùng làm phương lên trên; các trục của **Local** có thể đổi hướng theo đối tượng đã xoay. Bộ chọn **Global/Local** trên Scene view quyết định hướng hiển thị tay nắm công cụ, **không tự thay đổi** dữ liệu Transform.

### 3.1. Phép biến đổi phân cấp được kết hợp như thế nào?

Để tìm vị trí của một điểm trong không gian con, Unity lần lượt áp dụng **Scale**, **Rotation**, rồi **Translation** của các Transform trên đường từ con ra thế giới. Với một cha và một con, có thể hình dung:

~~~text
Điểm trong hệ con
      │
      ▼
Scale/Rotation/Translation của con
      │
      ▼
Scale/Rotation/Translation của cha
      │
      ▼
Điểm trong hệ thế giới
~~~

Ký hiệu:

- `P`: vị trí thế giới của gốc cha.
- `R`: phép quay của cha.
- `S`: tỉ lệ cục bộ của cha.
- `p`: vị trí cục bộ của gốc con so với cha.
- `⊙`: nhân từng thành phần của hai vector.

Vị trí thế giới của gốc con có thể viết:

\[
\mathbf{p}_{world}
=\mathbf{P}_{parent}
+\mathbf{R}_{parent}\left(\mathbf{S}_{parent}\odot\mathbf{p}_{local}\right)
\]

Công thức trên mô tả **một cấp cha** (với `R` biểu diễn phép quay); với nhiều cấp, áp dụng các phép biến đổi nối tiếp hoặc dùng ma trận tổng hợp `localToWorldMatrix`. Phép quay và phép co giãn **không hoán đổi tùy ý**: nếu thay thứ tự, kết quả có thể khác nhau.

### 3.2. Ví dụ tính được bằng tay

Tạo một cha `GroupA` có:

~~~text
World Position   = (10, 0, 0)
World Rotation   = (0°, 90°, 0°) quanh Y
Local Scale      = (2, 1, 1)
~~~

Tạo con `CubeChild` với:

~~~text
Local Position   = (1, 0, 0)
Local Rotation   = (0°, 0°, 0°)
Local Scale      = (1, 1, 1)
~~~

Ban đầu, vị trí cục bộ của con nằm cách gốc cha **1 đơn vị theo +X local**. Scale X của cha bằng 2 làm độ lệch này thành **(2, 0, 0)** trong hệ cha. Cha xoay **+90° quanh Y** nên vector +X biến thành **−Z** trong Unity; độ lệch trở thành **(0, 0, −2)**. Cộng Position của cha, vị trí thế giới của con là:

~~~text
CubeChild.position = (10, 0, -2)
CubeChild.localPosition = (1, 0, 0)
~~~

Nếu chuyển Position của cha thành **(10, 3, 0)** mà giữ nguyên Rotation/Scale, gốc con sẽ thành **(10, 3, −2)** trong thế giới, còn `CubeChild.localPosition` vẫn là **(1, 0, 0)**.

Nếu đổi Scale X của cha từ **2** thành **3**, với các giá trị khác giữ nguyên, vị trí thế giới của con chuyển thành **(10, 3, −3)**; `localPosition` của con vẫn không đổi. Qua ví dụ này, bạn thấy một phép đổi Scale của cha **có thể làm các con di chuyển trong thế giới**, dù Position cục bộ của chúng không thay đổi.

### 3.3. Quy tắc cho Rotation và Scale

Khi không có những phức tạp làm méo hình do Scale không đồng đều, hướng quay tổng hợp có thể hiểu qua phép nhân Quaternion:

~~~csharp
Quaternion childWorldRotation =
    parent.rotation * child.localRotation;
~~~

Không cộng ba góc Euler một cách tổng quát: phép quay trong 3D phụ thuộc **thứ tự**, và Quaternion biểu diễn kết quả đáng tin cậy hơn. Khi cha xoay, các trục Local của con xoay theo.

Tỉ lệ phức tạp hơn. Khi cha Scale **không đồng đều** (ví dụ X = 2, Y = 1) và con tiếp tục xoay, ma trận biến đổi tổng hợp có thể chứa **shear** (làm nghiêng/méo hình). Một bộ Rotation Quaternion + Scale vector đơn giản không luôn biểu diễn chính xác ma trận thế giới này. Vì vậy:

- `localScale` là tỉ lệ theo trục của **chính đối tượng**.
- `lossyScale` biểu diễn tỉ lệ thế giới tổng hợp ở mức xấp xỉ khi có shear.
- Không coi phép nhân từng thành phần giữa tất cả `localScale` là công thức luôn đúng cho kích thước hiển thị của vật thể khi có cha xoay và Scale không đồng đều.

## 4. Tạo và thay đổi quan hệ cha – con trong Unity Editor

1. Mở một **Scene 3D** thử nghiệm. Tạo **Empty GameObject** trong Hierarchy, đổi tên `GroupA`.
2. Tạo **3D Object > Cube**; đổi tên `CubeChild`.
3. Kéo `CubeChild` trong **Hierarchy** thả lên `GroupA` để biến Cube thành con. Kiểm tra Cube được thụt vào dưới `GroupA`.
4. Chọn `GroupA`, sửa Transform trong **Inspector**. Quan sát Cube di chuyển/xoay/đổi kích thước **trong thế giới**.
5. Chọn `CubeChild`. Kiểm tra Position/Rotation/Scale hiển thị so với cha và so sánh với vị trí đang thấy ở Scene view.
6. Kéo Cube ra vùng gốc của Hierarchy để bỏ quan hệ cha – con, rồi so sánh Transform; có thể cần đặt lại giá trị nếu muốn xây lại ví dụ số từ đầu.

**Khi kéo thả trong Hierarchy, Unity có quy tắc bảo toàn Transform thế giới tùy thao tác/ngữ cảnh.** Để kiểm soát chính xác và nhất quán trong code, dùng `Transform.SetParent(newParent, worldPositionStays)` với giá trị boolean ghi rõ mục đích; không dựa vào giả định rằng việc “kéo sang cha mới” luôn giữ nguyên số local.

**Một lưu ý về Pivot:** Transform của cha xác định gốc để các con quay/Scale xung quanh. Nếu đặt pivot cha ở trung tâm bánh xe, các con sẽ đi quanh trung tâm này khi cha xoay. Nếu gốc cha nằm lệch, cả nhóm có thể quay theo một quỹ đạo ngoài ý muốn. Bạn có thể dùng **Empty GameObject** làm pivot để kiểm soát tâm quay.

## 5. Làm việc với hierarchy trong C#

Các API thường dùng của `Transform`:

| API | Ý nghĩa | Tình huống sử dụng |
| --- | --- | --- |
| `transform.parent` | Trả về Transform cha, hoặc `null` nếu là root. | Xác định quan hệ, kiểm tra đối tượng đang được gắn vào đâu. |
| `transform.SetParent(parent, worldPositionStays)` | Đổi cha và quy định có cố giữ Transform thế giới hay không. | Gắn vũ khí vào tay, chuyển đồ vật giữa nhóm. |
| `transform.childCount` | Số **con trực tiếp**. | Duyệt các phần tử trực tiếp. |
| `transform.GetChild(index)` | Lấy Transform con trực tiếp theo chỉ số. | Truy cập con đã biết thứ tự. |
| `transform.IsChildOf(ancestor)` | Kiểm tra Transform có thuộc nhánh con của một ancestor (bao gồm chính nó). | Kiểm tra quan hệ phân cấp. |
| `transform.position` / `localPosition` | Vị trí world/local. | Di chuyển đối tượng theo hệ tọa độ phù hợp. |
| `transform.rotation` / `localRotation` | Hướng quay world/local dạng Quaternion. | Định hướng đối tượng, phụ kiện và pivot. |
| `transform.localScale` | Tỉ lệ cục bộ. | Điều chỉnh kích thước theo cha. |
| `transform.TransformPoint(localPoint)` | Đổi **điểm** local của Transform sang world; có xét Translation, Rotation, Scale. | Tìm vị trí đầu súng trong thế giới. |
| `transform.InverseTransformPoint(worldPoint)` | Đổi **điểm** world sang local của Transform. | Tính vị trí gắn điểm đích so với cha. |
| `transform.TransformDirection(localDirection)` | Đổi **hướng** sang world; tính quay, không tính Scale hoặc Translation. | Tìm hướng bắn hoặc hướng nhìn. |

### 5.1. Script quan sát local/world

Tạo `HierarchyProbe.cs` và gắn lên `CubeChild`:

~~~csharp
using UnityEngine;

public sealed class HierarchyProbe : MonoBehaviour
{
    [ContextMenu("Log hierarchy information")]
    private void LogHierarchy()
    {
        Transform current = transform;
        Transform directParent = current.parent;

        string parentName =
            directParent != null ? directParent.name : "(root)";

        Debug.Log(
            $"Parent: {parentName} | " +
            $"localPosition: {current.localPosition} | " +
            $"worldPosition: {current.position} | " +
            $"localScale: {current.localScale}",
            this);

        Debug.Log(
            $"Số con trực tiếp: {current.childCount}",
            this);
    }
}
~~~

Chọn component trong Inspector, mở menu ngữ cảnh của component và chạy `Log hierarchy information`. Sau đó thử di chuyển hoặc xoay cha rồi chạy lại. Bạn sẽ nhìn thấy `worldPosition` thay đổi trong khi `localPosition` có thể giữ nguyên.

`childCount` và `GetChild(index)` chỉ phản ánh **con trực tiếp**, không tự lấy toàn bộ cháu/chắt. Khi duyệt cây sâu, cần dùng đệ quy hoặc một cấu trúc duyệt rõ ràng. Không nên làm nhiều thao tác duyệt Hierarchy mỗi `Update` nếu quan hệ ít thay đổi; có thể lưu tham chiếu tới các điểm gắn quan trọng.

### 5.2. Xoay nhóm đối tượng bằng pivot

Ví dụ muốn nhiều quả cầu quay theo một điểm gốc, tạo Empty GameObject `OrbitPivot`, đặt các quả cầu làm con và đặt mỗi quả cầu cách tâm một khoảng bằng `localPosition`. Gắn script sau lên chính `OrbitPivot`:

~~~csharp
using UnityEngine;

public sealed class RotatePivot : MonoBehaviour
{
    [SerializeField] private float degreesPerSecond = 45f;

    private void Update()
    {
        transform.Rotate(
            Vector3.up,
            degreesPerSecond * Time.deltaTime,
            Space.Self);
    }
}
~~~

Để con tại `localPosition = (2, 0, 0)` và Scale cha = (1, 1, 1): khi cha xoay quanh Y, con đi quanh tâm cha ở bán kính 2 đơn vị (nếu không có các cấp cha phía trên làm biến đổi khác). Con **không cần tự cập nhật Position** để có chuyển động quỹ đạo này. Nếu đặt con tại `localPosition = (0, 0, 0)`, nó vẫn đổi hướng theo cha nhưng **gốc của nó không tạo quỹ đạo** vì trùng tâm pivot.

Đây là ví dụ **chuyển động Transform trực tiếp**, không phải mô hình lực/hệ quỹ đạo vật lý. Với đối tượng có `Rigidbody` động, xem lại phần vật lý ở mục 9 trước khi dùng kiểu cập nhật này.

## 6. Đổi cha bằng SetParent: giữ world hay giữ local?

Đổi cha (reparent) là thao tác rất thường gặp: gắn vũ khí vào bàn tay, chuyển item vào ô chứa, nhóm đối tượng lại dưới một pivot, hoặc đưa hiệu ứng ra khỏi vùng bị Scale.

Chữ ký:

~~~csharp
child.SetParent(newParent, worldPositionStays);
~~~

Hai chế độ có ý nghĩa **khác nhau**:

| Thao tác | Ưu tiên bảo toàn | Hệ quả thường thấy |
| --- | --- | --- |
| `SetParent(newParent, true)` | Giữ **world position, rotation, scale** của đối tượng ở mức Unity có thể biểu diễn. | Giá trị local thường được tính lại theo hệ tọa độ của cha mới. |
| `SetParent(newParent, false)` | Giữ **local position, rotation, scale**. | Vị trí, hướng và kích thước thế giới thường thay đổi theo cha mới. |
| `SetParent(null, true)` | Bỏ cha, cố giữ hình dạng/hướng/vị trí trong world. | Đối tượng trở thành root; giá trị local lúc này tương ứng world. |

`SetParent(newParent)` dùng mặc định `worldPositionStays = true`. Khi làm bài thực hành hoặc viết code gameplay, nên truyền tham số boolean tường minh để người đọc biết bạn muốn bảo toàn hệ tọa độ nào.

### 6.1. So sánh bằng số

Giả sử bắt đầu từ trạng thái:

~~~text
GroupA: Position (10, 0, 0), Rotation Y=90°, Scale (2, 1, 1)
CubeChild nằm dưới GroupA: localPosition (1, 0, 0)
=> CubeChild.worldPosition = (10, 0, -2)

GroupB: Position (-5, 0, 0), Rotation (0, 0, 0), Scale (1, 1, 1)
~~~

**Phương án A:** chuyển `CubeChild` từ `GroupA` sang `GroupB` và giữ **world**:

~~~csharp
cubeChild.SetParent(groupB, true);
~~~

Vị trí world của Cube vẫn xấp xỉ **(10, 0, −2)**. Vì GroupB không xoay và Scale = 1, localPosition của con phải trở thành **(15, 0, −2)** để giữ nguyên world.

**Phương án B:** đưa Scene trở về trạng thái ban đầu, rồi chuyển `CubeChild` sang `GroupB` và giữ **local**:

~~~csharp
cubeChild.SetParent(groupB, false);
~~~

localPosition của con **vẫn là (1, 0, 0)**. Với GroupB như trên, worldPosition mới của Cube là **(−4, 0, 0)**. Hai phương án cần bắt đầu từ **cùng một trạng thái gốc** mới có ý nghĩa so sánh; không gọi liên tiếp hai lệnh rồi coi kết quả là hai thử nghiệm độc lập.

### 6.2. Script cho phép thực hành hai chế độ

Tạo `ReparentDemo.cs` và gắn lên `CubeChild`:

~~~csharp
using UnityEngine;

public sealed class ReparentDemo : MonoBehaviour
{
    [SerializeField] private Transform destination;

    [ContextMenu("Reparent - Keep World")]
    private void KeepWorld()
    {
        if (destination == null)
        {
            Debug.LogWarning("Chưa gán destination.", this);
            return;
        }

        transform.SetParent(destination, true);
        LogPositions();
    }

    [ContextMenu("Reparent - Keep Local")]
    private void KeepLocal()
    {
        if (destination == null)
        {
            Debug.LogWarning("Chưa gán destination.", this);
            return;
        }

        transform.SetParent(destination, false);
        LogPositions();
    }

    private void LogPositions()
    {
        Debug.Log(
            $"Local: {transform.localPosition}; " +
            $"World: {transform.position}",
            this);
    }
}
~~~

Gán `GroupB` vào `destination` trong Inspector. Khi chọn mỗi lệnh từ menu ngữ cảnh, so sánh vị trí của Cube trong Scene và giá trị Inspector. Đặt lại cấu hình ban đầu trước khi thử phương án thứ hai.

**Với hierarchy có Scale không đồng đều, Rotation kết hợp tạo shear**, thao tác giữ toàn bộ hình dạng thế giới khi reparent có thể gặp giới hạn biểu diễn trong các trường Position/Rotation/Scale riêng lẻ. Hãy kiểm tra kết quả thực tế trong Scene, đặc biệt với mesh, collider, prefab có nhiều cấp cha.

## 7. Đổi hệ tọa độ: Point, Direction và Vector

Khi gắn vật thể vào nhau, bạn thường cần chuyển dữ liệu từ hệ local sang world và ngược lại. Không nên tự cộng đơn giản `parent.position + child.localPosition` khi cha đã xoay hoặc Scale khác 1.

### 7.1. Chuyển điểm (Position)

~~~csharp
using UnityEngine;

public sealed class SpawnPointExample : MonoBehaviour
{
    [SerializeField] private Transform weaponPivot;
    [SerializeField] private Vector3 muzzleOffset =
        new Vector3(0f, 0f, 1f);

    public Vector3 GetMuzzleWorldPosition()
    {
        if (weaponPivot == null)
        {
            Debug.LogError("Chưa gán weaponPivot.", this);
            return transform.position;
        }

        // Offset được hiểu theo hệ tọa độ local của weaponPivot.
        return weaponPivot.TransformPoint(muzzleOffset);
    }
}
~~~

Nếu `weaponPivot` di chuyển, xoay hoặc Scale, kết quả `TransformPoint` phản ánh cả ba phép biến đổi. Khi có sẵn worldPosition và muốn tính điểm tương ứng so với pivot, dùng:

~~~csharp
Vector3 localPoint = weaponPivot.InverseTransformPoint(worldPoint);
Vector3 recoveredWorldPoint = weaponPivot.TransformPoint(localPoint);
~~~

Với Transform khả nghịch (không có phép Scale bằng 0 làm mất một chiều), `recoveredWorldPoint` xấp xỉ `worldPoint`; sai khác rất nhỏ có thể đến từ số thực dấu phẩy động.

### 7.2. Chuyển hướng (Direction) không giống chuyển điểm

~~~csharp
Vector3 aimWorld = weaponPivot.TransformDirection(Vector3.forward);
Vector3 aimLocal = weaponPivot.InverseTransformDirection(aimWorld);
~~~

`TransformDirection` **chỉ xét hướng quay**, không cộng Position và không áp dụng Scale. Vì thế nó phù hợp với hướng bắn. Ngược lại, `TransformPoint` xét cả vị trí và tỉ lệ; không dùng để biểu diễn một hướng thuần túy.

Nếu cần một **vector dịch chuyển** chịu Scale và Rotation nhưng **không** cộng Translation, dùng `TransformVector` hoặc `InverseTransformVector`. Việc chọn đúng **point**, **direction** hay **vector** sẽ quyết định kết quả chính xác của hiệu ứng, bắn đạn và tính toán va chạm.

## 8. Quan hệ cha – con ảnh hưởng đến vòng đời và hành vi GameObject

### 8.1. Active của cha quyết định khả năng hoạt động của nhánh con

Một GameObject có hai thông tin quan trọng:

- `activeSelf`: trạng thái bật/tắt được đặt **trực tiếp** cho GameObject đó bằng `SetActive`.
- `activeInHierarchy`: trạng thái có thực sự hoạt động trong Scene hay không, tính cả các cha.

Nếu `CubeChild.activeSelf == true` nhưng `GroupA.SetActive(false)`, thì `CubeChild.activeInHierarchy == false`. Khi bật lại GroupA, con có thể trở lại active trong hierarchy nếu bản thân nó và các tổ tiên còn lại đều active.

~~~csharp
GameObject childObject = transform.gameObject;

Debug.Log(childObject.activeSelf);
Debug.Log(childObject.activeInHierarchy);
~~~

Với các `MonoBehaviour` trên nhánh bị ảnh hưởng, việc active thay đổi có thể kích hoạt `OnDisable` và `OnEnable`. Những script dùng event subscriptions hoặc coroutine cần được thiết kế theo vòng đời này; không nên mặc định tắt cha chỉ ảnh hưởng phần hiển thị.

### 8.2. Hủy hoặc tách cha

Khi hủy `GameObject` cha bằng `Destroy(parent.gameObject)`, các GameObject con trong nhánh đó cũng bị hủy cùng hierarchy. Nếu một con phải sống tiếp, hãy **đổi cha** trước khi hủy cha cũ, chẳng hạn:

~~~csharp
itemTransform.SetParent(null, true);
Destroy(oldContainer.gameObject);
~~~

Chỉ làm vậy khi `itemTransform` không phải chính `oldContainer` và logic sở hữu tài nguyên cho phép vật thể tồn tại độc lập. `Transform.SetParent` không tạo/hủy GameObject; `Instantiate` và `Destroy` mới là những thao tác có tác dụng đó.

### 8.3. Prefab và tham chiếu script

Hierarchy bên trong prefab là một phần cấu trúc tái sử dụng. Nếu prefab `Player` có `WeaponSocket` là con, các instance được tạo ra sẽ có cấu trúc tương ứng; bạn có thể thay model vũ khí tại socket mà không cần di chuyển cả nhân vật.

Tuy nhiên, khi chỉnh sửa vị trí, Scale hoặc reparent các thành phần của prefab instance, Unity có thể ghi nhận **prefab overrides**. Hãy kiểm tra nơi cần áp dụng thay đổi: trên prefab asset để áp dụng rộng, hay trên riêng instance của Scene. Việc đổi cha ra **ngoài** prefab instance có thể làm cấu trúc tái sử dụng khác thiết kế ban đầu.

**Tham chiếu C# không tự đổi khi hierarchy đổi:** nếu một script đã giữ tham chiếu tới một `Transform` và đối tượng đó được reparent, biến vẫn tham chiếu tới cùng component, trừ khi đối tượng bị hủy hoặc code tự gán khác. Logic cần dựa vào `transform.parent` / `IsChildOf` khi thật sự cần kiểm tra quan hệ mới.

## 9. Các trường hợp cần thận trọng trong trò chơi thực tế

| Tình huống | Điều có thể xảy ra | Cách thiết kế phù hợp |
| --- | --- | --- |
| Cha Scale không đều; con xoay | Shear hoặc kích thước hiển thị khó dự đoán. | Giữ nhóm gameplay chính Scale (1,1,1) nếu có thể; Scale ở lớp model/visual riêng. |
| Cha có Scale âm | Mesh bị lật trục/hướng hình học; collider và hiển thị có thể bất thường tùy cấu hình. | Chỉ dùng khi chủ ý tạo phản chiếu; kiểm tra render/collider và điều kiện thực tế. |
| Cha chuyển động bằng Transform, con có `Rigidbody` động | Tương tác physics có thể không giống chuyển động do lực, gây kết quả khó ổn định. | Thiết kế hierarchy Rigidbody phù hợp; điều khiển vật lý bằng API Rigidbody trong chu kỳ FixedUpdate khi thích hợp. |
| Reparent trong mỗi `Update` | Phải cập nhật cấu trúc và Transform nhiều lần, dễ tăng chi phí CPU. | Chỉ đổi cha khi thực sự thay đổi trạng thái: nhặt, thả, gắn hoặc tháo vật thể. |
| Vô hiệu hóa GameObject cha | Tất cả con thực sự không active; script/event/collider trên nhánh cũng bị ảnh hưởng. | Tách các hệ thống cần sống độc lập ra khỏi nhánh bị tắt. |
| Đổi cha của UI `RectTransform` | Anchor, pivot và bố cục Canvas có thể làm kết quả khác Transform 3D. | Dùng đúng API và kiểm tra bố cục; với UI thường cần `SetParent(parent, false)` để giữ thông số local phù hợp. |
| Hàng nghìn GameObject lồng nhiều cấp | Chi phí cập nhật Transform và quản lý Scene có thể tăng. | Dùng cấu trúc phân cấp vừa đủ; đo bằng Unity Profiler trên thiết bị đích. |

### Rigidbody và collider là trường hợp riêng

Hệ vật lý của Unity có quy tắc riêng về **compound collider** và Rigidbody. Nhiều collider ở các GameObject con có thể thuộc Rigidbody cha trong một cấu hình compound collider, nhưng điều đó **không đồng nghĩa** mọi Rigidbody động ở nhiều cấp tự động hoạt động như một khối cứng chung. Hãy thiết kế một Rigidbody cho cụm cần chuyển động như một vật rắn khi phù hợp, hoặc dùng Joint/hệ vật lý thích hợp khi cần nhiều vật rắn tương tác.

Với một Rigidbody động, di chuyển bằng cách sửa `transform.position` hoặc liên tục reparent trong vòng cập nhật hình ảnh có thể tạo chênh lệch giữa trạng thái physics và hình ảnh. Khi làm chuyển động vật lý, ưu tiên lực, vận tốc hoặc `Rigidbody.MovePosition`/`MoveRotation` theo mục tiêu và dùng `FixedUpdate`. Cần kiểm tra va chạm và kết quả trên phiên bản Unity đang dùng.

### UI không dùng cùng giả định với vật thể 3D

GameObject UI thường dùng `RectTransform`. Ngoài local Position/Rotation/Scale, nó còn có **anchors, pivot, sizeDelta, anchoredPosition** và chịu ảnh hưởng của `Canvas`, `LayoutGroup`. Khi reparent thành phần UI, đổi kích thước Canvas hoặc LayoutGroup có thể làm đối tượng dịch chuyển dù bạn không sửa trực tiếp Position. Hãy kiểm tra kết quả hiển thị thực tế và tránh dùng phép tính world/local của mesh 3D như quy tắc đủ cho toàn bộ layout UI.

## 10. Bài thực hành: thiết kế cụm đối tượng chuyển động

**Mục tiêu:** xây dựng hierarchy, tính toán world/local, quan sát phép biến đổi phân cấp và so sánh reparent theo hai chế độ.

### Chuẩn bị Scene

Tạo Scene 3D mới hoặc Scene thử nghiệm trống. Trong Hierarchy, tạo:

~~~text
Scene
├── GroupA (Empty GameObject)
│   └── CubeChild (3D Cube)
└── GroupB (Empty GameObject)
~~~

Đặt các Transform sau trong Inspector. Tất cả đối tượng **không có cha phía trên** GroupA và GroupB:

| Đối tượng | Position | Rotation | Scale |
| --- | --- | --- | --- |
| `GroupA` | (10, 0, 0) | (0, 90, 0) | (2, 1, 1) |
| `CubeChild` dưới GroupA (**local**) | (1, 0, 0) | (0, 0, 0) | (1, 1, 1) |
| `GroupB` | (−5, 0, 0) | (0, 0, 0) | (1, 1, 1) |

Với cách nhập này, Position của Cube trong Inspector là **local**. Khi cần so worldPosition, có thể gắn `HierarchyProbe`, dùng Debug.Log trong script hoặc xem thông tin qua code.

### Thực hiện

1. **Quan sát ban đầu:** chọn CubeChild và chạy lệnh `Log hierarchy information`. Ghi lại localPosition, worldPosition, tên cha và dự đoán worldPosition trước khi đọc Console.
2. **Dịch chuyển cha:** đặt `GroupA.Position = (10, 3, 0)`. Kiểm tra vị trí thế giới của Cube, còn localPosition có thay đổi không.
3. **Đổi Scale cha:** với GroupA vẫn ở (10, 3, 0), đặt `GroupA.Scale = (3, 1, 1)`. Dự đoán vị trí thế giới mới và kiểm tra.
4. **Trở lại trạng thái đầu:** đặt lại `GroupA.Position = (10, 0, 0)`, Rotation (0, 90, 0), Scale (2, 1, 1); `CubeChild.localPosition = (1, 0, 0)`, localRotation (0, 0, 0), localScale (1, 1, 1).
5. **Thử giữ world:** gắn `ReparentDemo` lên Cube, kéo GroupB vào trường `destination`, chạy `Reparent - Keep World`. Quan sát worldPosition và localPosition sau khi đổi cha.
6. **Khôi phục trạng thái gốc**, rồi chạy thử riêng `Reparent - Keep Local`. Ghi lại worldPosition và localPosition, so với phương án ở bước 5.
7. **Thử pivot:** tạo một Empty GameObject `OrbitPivot` với Transform mặc định, đặt một Sphere con ở localPosition (2, 0, 0), gắn `RotatePivot` lên cha. Vào Play Mode để quan sát Sphere đi quanh pivot.
8. **Thử active:** dừng Play Mode, đặt một script đơn giản có `OnEnable` / `OnDisable` trên Cube, sau đó thử bật/tắt cha trong Play Mode. So sánh `activeSelf` và `activeInHierarchy` của Cube.
9. **Lưu Scene** ở Edit Mode. Nếu các thay đổi chỉ dùng để thử nghiệm, có thể hoàn tác hoặc làm trên một Scene riêng để tránh sửa prefab/Scene chính.

### Đáp án tự đối chiếu

| Bước | Kết quả cần quan sát |
| --- | --- |
| 1 | `CubeChild.localPosition = (1, 0, 0)`, `CubeChild.position ≈ (10, 0, −2)`. |
| 2 | Khi cha lên Y = 3, `CubeChild.position ≈ (10, 3, −2)`; localPosition vẫn (1, 0, 0). |
| 3 | Khi cha Scale X = 3, `CubeChild.position ≈ (10, 3, −3)`; localPosition vẫn (1, 0, 0). |
| 5 | `SetParent(GroupB, true)` giữ worldPosition ≈ (10, 0, −2); localPosition mới ≈ (15, 0, −2). |
| 6 | `SetParent(GroupB, false)` giữ localPosition (1, 0, 0); worldPosition mới ≈ (−4, 0, 0). |
| 7 | Sphere đi quanh gốc OrbitPivot vì tâm Sphere cách gốc cha 2 đơn vị. |
| 8 | Khi cha inactive, Cube có thể giữ `activeSelf == true` nhưng `activeInHierarchy == false`; script đủ điều kiện nhận `OnDisable`. |

Trong thực hành, các giá trị gần đúng có thể hiển thị sai số nhỏ của phép quay Quaternion/số thực. Nếu kết quả khác xa đáp án, kiểm tra lại **quan hệ cha – con**, vị trí/Scale của tất cả ancestor, và việc bạn nhập giá trị **local** hay **world**.

### Câu hỏi kiểm tra tư duy

1. **Vì sao dịch chuyển cha làm con thay đổi worldPosition dù localPosition giữ nguyên?** Vì world Transform của con được tổng hợp từ Transform của tất cả tổ tiên và Transform cục bộ của nó.
2. **Khi nhặt vũ khí để gắn vào tay nhân vật, nên dùng `SetParent(hand, false)` hay `SetParent(hand, true)`?** Tùy mong muốn. Nếu vũ khí cần khớp một vị trí/rotation local đã thiết kế ở socket, dùng `false` rồi đặt local Transform theo điểm gắn. Nếu muốn vật thể tạm giữ nguyên tư thế world ngay khi đổi cha, dùng `true`.
3. **Có thể lấy worldPosition bằng `parent.position + child.localPosition` không?** Chỉ đúng trong điều kiện hạn chế, chẳng hạn cha không xoay và không Scale làm đổi độ lệch; trong trường hợp tổng quát dùng `TransformPoint` hoặc các property world.
4. **Đổi cha có tạo đối tượng mới không?** Không. `SetParent` thay quan hệ Transform; `Instantiate` tạo instance và `Destroy` hủy GameObject.
5. **Tại sao không nên coi `lossyScale` là lời giải chính xác cho mọi phép Scale?** Vì tổ hợp Scale không đồng đều và Rotation qua nhiều cấp có thể sinh shear, không biểu diễn đầy đủ bằng một vector Scale.

## 11. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Con “nhảy” sang chỗ khác khi đổi cha | Dùng `SetParent(..., false)` hoặc khác hệ tọa độ cha mới. | Chọn bảo toàn world nếu cần, hoặc đặt lại localPosition/localRotation cho socket. |
| Nhập Position (1,0,0) nhưng con không nằm tại world X=1 | Inspector hiển thị localPosition, còn cha có Transform riêng. | Kiểm tra `transform.position` và ancestor; dùng `TransformPoint` nếu cần. |
| Xoay cha làm con chuyển động trên vòng tròn | Gốc con lệch khỏi gốc cha. | Điều chỉnh pivot/Empty GameObject hoặc localPosition phù hợp. |
| Tăng Scale cha làm các con giãn khoảng cách | Scale của cha tác động lên độ lệch local của con. | Dùng cha Scale (1,1,1) để quản lý di chuyển; Scale mesh ở nhánh visual nếu cần. |
| Mesh con bị méo khi xoay | Cha Scale không đồng đều kết hợp Rotation của con làm shear. | Giảm cấp độ Scale/Rotation chồng nhau, dùng cấu trúc visual riêng. |
| Script ở con ngừng hoạt động khi tắt nhóm | `activeInHierarchy` của con trở thành false. | Đặt script/service cần hoạt động độc lập ra ngoài nhánh hoặc quản lý tắt/bật có chủ đích. |
| Lỗi khi lấy `GetChild(0)` | Cha không có con ở chỉ số đó. | Kiểm tra `childCount` và dùng tham chiếu trực tiếp nếu có thể. |
| Vũ khí gắn sai hướng | Trộn local/world Rotation hoặc pivot của mesh lệch. | Kiểm tra socket, chọn `localRotation` và căn chỉnh trên prefab. |
| Collider hoặc Rigidbody hoạt động bất thường sau khi Scale/reparent | Hierarchy biến đổi phức tạp hoặc cấu trúc Rigidbody không phù hợp. | Kiểm tra cấu hình vật lý, tách nhánh visual/physics và thử trong Play Mode. |
| Editor giật khi đổi cấu trúc một nhánh lớn liên tục | Nhiều Transform/collider cần cập nhật. | Tránh reparent mỗi frame, dùng Profiler để đo chi phí. |

## Ghi nhớ

**Hierarchy là cây Transform:** đổi Position, Rotation hoặc Scale của cha có thể làm tất cả con đổi **world Transform** trong khi **local Transform** của chúng vẫn giữ nguyên. `position` / `rotation` là giá trị thế giới; `localPosition` / `localRotation` / `localScale` là giá trị so với cha. `SetParent(newParent, true)` ưu tiên giữ world, còn `SetParent(newParent, false)` giữ local. Với hệ phân cấp có Scale và Rotation phức tạp, cần hiểu cả ma trận biến đổi, shear và giới hạn của `lossyScale`. Hãy thiết kế cây theo các chuyển động thực sự cần kế thừa, kiểm tra ảnh hưởng tới prefab, vòng đời và vật lý, rồi dùng Unity Profiler trên thiết bị mục tiêu khi tối ưu Scene lớn.
