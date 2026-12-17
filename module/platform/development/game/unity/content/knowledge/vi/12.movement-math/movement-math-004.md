# Biểu diễn quay bằng Euler angle và quaternion trong Unity

Trong Unity, một nhân vật cần quay mặt về phía di chuyển, một tháp pháo cần ngắm mục tiêu, một camera cần nhìn theo chuột và một chiếc cửa phải xoay đúng bản lề. Các thao tác đều liên quan đến **orientation** (hướng quay) của `Transform`, nhưng có thể được biểu diễn theo hai cách dễ gặp: **góc Euler** và **quaternion**.

Góc Euler trực quan vì dùng các giá trị độ quanh trục X, Y, Z. Quaternion ít trực quan hơn nhưng rất hữu ích để lưu và kết hợp hướng quay, nội suy mượt và tránh một số vấn đề của cách tính trực tiếp trên ba góc Euler. Trong Unity, `Transform` lưu orientation dưới dạng quaternion; Inspector thường hiển thị các giá trị góc Euler để người dùng dễ chỉnh sửa.

Bài học thuộc chương **Toán chuyển động** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, làm việc với scene, GameObject, prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Trọng tâm là hiểu bản chất hai cách biểu diễn quay, chọn đúng API và ứng dụng an toàn cho gameplay 2D/3D.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **vị trí**, **hướng quay**, **trục quay** và **không gian world/local** của Transform.
2. Giải thích góc Euler, thứ tự quay và hiện tượng **gimbal lock** khi tham số hóa orientation bằng Euler.
3. Hiểu quaternion có bốn thành phần `x, y, z, w`, biểu diễn orientation và không phải bốn góc độc lập.
4. Dùng đúng `Quaternion.Euler`, `Quaternion.AngleAxis`, `Quaternion.LookRotation`, `Quaternion.FromToRotation` và `Quaternion.identity`.
5. Tính hướng tương đối và kết hợp phép quay bằng phép nhân quaternion, nêu rõ thứ tự.
6. Chọn `Quaternion.Slerp` hoặc `Quaternion.RotateTowards` theo yêu cầu chuyển hướng của game.
7. Viết ví dụ quay nhân vật 3D, ngắm mục tiêu 2D và camera giới hạn pitch, chú ý hệ vật lý.
8. Nhận biết lỗi độ/radian, Euler vượt vòng 360°, tham chiếu hướng không hợp lệ và quay sai trục.

## 2. Hướng quay trong hệ tọa độ Unity

Một GameObject có `Transform` với ba nhóm dữ liệu chính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `transform.position` | Vị trí trong **world space**. |
| `transform.localPosition` | Vị trí tương đối với parent. |
| `transform.rotation` | Hướng quay **world**, kiểu `Quaternion`. |
| `transform.localRotation` | Hướng quay tương đối với parent, kiểu `Quaternion`. |
| `transform.eulerAngles` | Góc Euler biểu diễn hướng quay world, đơn vị **độ**. |
| `transform.localEulerAngles` | Góc Euler biểu diễn hướng quay local, đơn vị **độ**. |
| `transform.localScale` | Tỷ lệ tương đối với parent. |

Theo quy ước trục của Unity trong một scene 3D thông thường:

- **X** là trục ngang, chiều dương hướng sang phải.
- **Y** là trục đứng, chiều dương hướng lên.
- **Z** là trục chiều sâu, chiều dương hướng về phía trước.

Các vector đơn vị thường dùng là `Vector3.right` = `(1, 0, 0)`, `Vector3.up` = `(0, 1, 0)` và `Vector3.forward` = `(0, 0, 1)`.

Ba hướng của GameObject trong **world space** có thể đọc qua:

~~~csharp
Vector3 facing = transform.forward;
Vector3 up = transform.up;
Vector3 right = transform.right;
~~~

Các hướng này phản ánh rotation của Transform; chúng không đồng nghĩa với `Vector3.forward`, `Vector3.up` và `Vector3.right` nếu đối tượng đã quay. Ví dụ, sau khi nhân vật quay 90° quanh trục Y, `transform.forward` có thể hướng gần `Vector3.right`.

### Nhìn theo hướng nào?

Trong ví dụ 3D của bài, quy ước **mặt trước mô hình hướng theo local +Z**. Nhưng một prefab có thể được nhập từ phần mềm dựng hình với mặt trước hướng +X hoặc -Z. Khi dùng `LookRotation`, `transform.forward` sẽ trỏ về phía mục tiêu; **hình ảnh nhân vật** chỉ nhìn đúng nếu trục trước của mesh/prefab được thiết kế phù hợp. Có thể đặt mesh vào một child và chỉnh local rotation của child để bù mà không làm thay đổi quy ước điều khiển của root.

## 3. Góc Euler: ba góc dễ đọc nhưng có thứ tự

Một bộ góc Euler là ba số thường được diễn giải như các lần quay quanh ba trục tọa độ. Trong Unity, bạn thường nhìn thấy:

~~~text
Rotation
    X = 30°
    Y = 45°
    Z = 10°
~~~

Với API `Quaternion.Euler(x, y, z)`, đối số có đơn vị **độ**, không phải radian. Unity sử dụng thứ tự áp dụng quay Euler **Z → X → Y** cho cách biểu diễn Euler này. Vì các phép quay 3D nhìn chung **không giao hoán**, thay đổi thứ tự có thể làm orientation cuối cùng khác đi.

~~~csharp
Quaternion orientation = Quaternion.Euler(30f, 45f, 10f);
transform.rotation = orientation;
~~~

Đoạn mã gán một orientation bằng quaternion được tạo từ bộ ba góc Euler. Dù người viết gọi `Quaternion.Euler`, thuộc tính `transform.rotation` vẫn là một `Quaternion`.

### 3.1. Một ví dụ dễ quan sát

~~~csharp
transform.rotation = Quaternion.Euler(0f, 90f, 0f);
Debug.DrawRay(transform.position, transform.forward * 2f, Color.blue);
~~~

Nếu root ban đầu hướng +Z và không chịu ảnh hưởng bất thường từ hệ phân cấp, quay **+90° quanh Y** sẽ làm `transform.forward` hướng gần +X. Quan sát tia xanh trong Scene View hoặc xem các giá trị của `transform.forward` để đối chiếu.

Với thao tác quay quanh một trục cố định, dùng Euler thường rất thuận tiện: một bảng điều khiển có thể thay đổi góc yaw, một cửa xoay quanh trục Y, hoặc một đối tượng 2D quay quanh Z.

### 3.2. Cùng một orientation có thể có nhiều bộ góc Euler

Quay 0° và quay 360° quanh cùng trục cho cùng hướng cuối. Vì vậy, `(0°, 0°, 0°)` và `(0°, 360°, 0°)` là những ví dụ đơn giản về các giá trị Euler biểu diễn cùng orientation.

Khi bạn gán:

~~~csharp
transform.eulerAngles = new Vector3(0f, 450f, 0f);
~~~

Unity có thể hiển thị lại góc tương đương, chẳng hạn 90°, chứ không giữ nguyên số 450° như một **bộ đếm số vòng đã quay**. Hướng quay không chứa thông tin “đã quay đủ bao nhiêu vòng” chỉ từ orientation hiện tại.

**Hệ quả:** nếu cần một cửa quay đúng hai vòng liên tục hoặc một animation xoay 720°, phải quản lý tiến độ/góc tích lũy hoặc thiết kế animation riêng, thay vì chỉ nội suy hai quaternion đại diện cho cùng hướng đầu và cuối.

## 4. World rotation và local rotation

World rotation mô tả hướng của đối tượng trong scene; local rotation mô tả hướng **tương đối với parent**.

~~~text
TurretBase (world yaw = 45°)
└── GunBarrel (local pitch = 20°)
~~~

Nếu GunBarrel là con của TurretBase, hướng world của nòng súng là kết quả từ phép quay của cha và phép quay local của con. Ở mức quaternion, khi chỉ xét orientation, quan hệ cơ bản là:

\[
q_{\mathrm{world}} = q_{\mathrm{parent}}\,q_{\mathrm{local}}
\]

Đổi lại:

\[
q_{\mathrm{local}} = q_{\mathrm{parent}}^{-1}\,q_{\mathrm{world}}
\]

Trong Unity, có thể sử dụng:

~~~csharp
Quaternion world = parent.rotation * child.localRotation;
Quaternion local = Quaternion.Inverse(parent.rotation) * world;
~~~

Ví dụ công thức áp dụng cho quan hệ orientation chuẩn; nếu hierarchy có scale phi đồng nhất hoặc các phép biến đổi phức tạp, cần kiểm thử cách trục hiển thị và các tác động khác, đặc biệt khi dùng collider hoặc renderer.

### 4.1. Đặt local rotation một cách rõ ràng

~~~csharp
gunBarrel.localRotation = Quaternion.Euler(20f, 0f, 0f);
~~~

Nòng súng sẽ pitch 20° tương đối với parent. Nếu thay bằng:

~~~csharp
gunBarrel.rotation = Quaternion.Euler(20f, 0f, 0f);
~~~

thì bạn đang đặt orientation **world**, có thể làm nòng súng không còn theo góc của tháp pháo như mong đợi.

### 4.2. Quay quanh trục local hay world?

Unity có API:

~~~csharp
transform.Rotate(Vector3.up, 30f, Space.Self);
transform.Rotate(Vector3.up, 30f, Space.World);
~~~

`Space.Self` sử dụng hướng trục của chính đối tượng tại thời điểm quay; `Space.World` dùng trục thế giới. Khi đối tượng chưa nghiêng, kết quả nhìn có thể tương tự nhau. Khi object đã có pitch/roll, quay quanh local Y có thể khác đáng kể với quay quanh world Y.

Một lỗi thường gặp là muốn nhân vật luôn xoay theo **trục Y của thế giới** nhưng lại quay theo local Y sau khi character đã nghiêng do animation hoặc hệ vật lý.

## 5. Gimbal lock: khi ba góc Euler trở nên khó điều khiển

**Gimbal lock** là hiện tượng xảy ra với một số cách biểu diễn/gắn các trục quay bằng ba góc Euler khi hai trục quay bị trùng hướng tại một cấu hình nhất định, khiến một bậc tự do trong cách điều khiển theo các trục Euler bị suy biến.

Ví dụ trực giác: một camera dùng yaw, pitch và roll, nếu pitch tiến đến một góc đặc biệt như khoảng 90° trong cấu hình Euler liên quan, một cặp trục quay có thể trùng hướng. Việc thay đổi yaw hoặc roll khi đó không còn cho hiệu ứng độc lập như người viết mã kỳ vọng.

~~~mermaid
flowchart TD
    A[Ba tham số Euler] --> B[Áp dụng quay theo trật tự cố định]
    B --> C{Có cấu hình trục trùng hướng?}
    C -- Không --> D[Điều khiển các trục tương đối dễ đoán]
    C -- Có --> E[Tham số hóa bị suy biến / gimbal lock]
    E --> F[Khó nội suy hay cộng trực tiếp từng góc]
    F --> G[Dùng quaternion cho orientation và phép hợp thành]
~~~

### Cần hiểu đúng về quaternion và gimbal lock

Quaternion cho phép **biểu diễn orientation** mà không phải duy trì ba góc Euler như ba trục quay nối tiếp, vì vậy hữu ích để **kết hợp và nội suy hướng quay** mà không gặp suy biến do chính cách lưu orientation dưới dạng Euler.

Tuy nhiên, nếu bạn tạo quaternion ở mọi frame bằng cách lấy ba biến yaw/pitch/roll trong một hệ Euler rồi dùng phép quay sai thứ tự, hệ điều khiển ấy **vẫn có thể biểu hiện giới hạn hoặc vấn đề giống gimbal lock**. Quaternion không tự sửa một quy tắc camera sai hoặc một hệ trục quay không phù hợp. Khi camera yêu cầu pitch bị giới hạn, giữ yaw/pitch tường minh vẫn rất hữu ích nhưng cần hiểu thứ tự và không gian quay.

**Quy tắc thực tế:** dùng Euler cho **giá trị điều khiển dễ hiểu**, dùng quaternion để **đặt orientation, hợp thành hoặc nội suy**, và tránh đọc lại ba góc Euler rồi cộng dồn chúng như thể đó luôn là dữ liệu lịch sử không gián đoạn.

## 6. Quaternion: bốn thành phần biểu diễn một hướng quay

Một quaternion dùng cho rotation có dạng:

\[
q=(x,y,z,w)
\]

Với một trục quay chuẩn hóa \(\mathbf{u}=(u_x,u_y,u_z)\) và góc quay \(\theta\) tính bằng **radian**, quaternion tương ứng có thể viết:

\[
q=\left(
u_x\sin\frac{\theta}{2},\
u_y\sin\frac{\theta}{2},\
u_z\sin\frac{\theta}{2},\
\cos\frac{\theta}{2}
\right)
\]

Quaternion biểu diễn rotation thường được chuẩn hóa để có độ dài 1. Chú ý `x, y, z` **không phải ba góc Euler**, và `w` **không phải “góc thứ tư”**. Các thành phần đi cùng nhau để mã hóa trục và lượng quay.

Trong game Unity, hiếm khi cần tự tính bốn thành phần này. Hãy dùng các API quaternion có sẵn, dễ đọc hơn và hạn chế lỗi.

### 6.1. Quaternion identity

~~~csharp
transform.rotation = Quaternion.identity;
~~~

`Quaternion.identity` đại diện cho **không quay** so với hệ trục tham chiếu. Đặt nó cho `transform.rotation` nghĩa là đối tượng trở về orientation world mặc định; đặt cho `transform.localRotation` nghĩa là không có rotation tương đối với parent.

### 6.2. Quay 90° quanh Y bằng trục và góc

~~~csharp
Quaternion quarterTurn = Quaternion.AngleAxis(90f, Vector3.up);
transform.rotation = quarterTurn;
~~~

`Quaternion.AngleAxis(angle, axis)` nhận góc theo **độ** và trục quay. Đây là cách tốt khi game đã biết “xoay một góc xác định quanh một trục xác định”, chẳng hạn cửa quay quanh bản lề hoặc tháp pháo xoay quanh Y.

Đối chiếu:

~~~csharp
Quaternion a = Quaternion.Euler(0f, 90f, 0f);
Quaternion b = Quaternion.AngleAxis(90f, Vector3.up);
float difference = Quaternion.Angle(a, b);
Debug.Log($"Độ lệch giữa hai orientation: {difference}°");
~~~

Với hai quaternion vừa tạo theo cùng quy ước, `difference` gần bằng 0° (sai số số thực nhỏ có thể tồn tại).

### 6.3. Quaternion không có biểu diễn số duy nhất

Hai quaternion `q` và `-q` biểu diễn **cùng một orientation**. Vì thế, không nên so sánh từng thành phần quaternion hoặc suy ra “hai hướng khác nhau” chỉ vì bốn số lưu trữ không giống nhau.

Khi cần đo chênh lệch giữa hai orientation:

~~~csharp
float angleDifference = Quaternion.Angle(current, target);
bool nearlyAligned = angleDifference < 1f; // Sai số 1 độ ví dụ.
~~~

`Quaternion.Angle` trả về độ lệch góc tính theo **độ**, hữu ích hơn việc kiểm tra trực tiếp từng thành phần trong nhiều bài toán gameplay.

## 7. Phép nhân quaternion và thứ tự quay

Trong Unity, có thể kết hợp hai phép quay bằng toán tử nhân:

~~~csharp
Quaternion yaw = Quaternion.AngleAxis(90f, Vector3.up);
Quaternion pitch = Quaternion.AngleAxis(30f, Vector3.right);

Quaternion combined = yaw * pitch;
~~~

Theo quy tắc hợp thành thường dùng của Unity, `combined = yaw * pitch` tác động lên một vector theo hướng **thực hiện pitch trước, rồi yaw**. Đổi thành `pitch * yaw` nói chung sẽ cho kết quả khác.

Ví dụ đối chiếu bằng vector:

~~~csharp
Vector3 forward = Vector3.forward;

Vector3 directionA = (yaw * pitch) * forward;
Vector3 directionB = (pitch * yaw) * forward;

Debug.Log($"A: {directionA}, B: {directionB}");
~~~

**Không cộng các quaternion** để “cộng góc”, và không kỳ vọng phép nhân quaternion giao hoán. Khi muốn thay đổi orientation bằng phép quay mới, hãy chọn rõ việc quay **theo world axes** hay **theo local axes**.

### 7.1. Quay cộng dồn quanh trục world

~~~csharp
Quaternion worldDelta = Quaternion.AngleAxis(10f, Vector3.up);
transform.rotation = worldDelta * transform.rotation;
~~~

Nhân `worldDelta` ở **bên trái** dùng phép quay quanh trục world được chỉ định.

### 7.2. Quay cộng dồn quanh trục local

~~~csharp
Quaternion localDelta = Quaternion.AngleAxis(10f, Vector3.up);
transform.rotation = transform.rotation * localDelta;
~~~

Nhân `localDelta` ở **bên phải** tác động theo hệ trục local của object đang quay. Với orientation ban đầu chưa nghiêng, hai ví dụ có thể trông giống nhau; khi object đã có pitch/roll, khác biệt trở nên rõ.

### 7.3. Tránh cộng dồn bằng cách đọc lại eulerAngles

Mẫu dễ gây rắc rối:

~~~csharp
Vector3 angles = transform.eulerAngles;
angles.y += turnSpeed * Time.deltaTime;
transform.eulerAngles = angles;
~~~

Với một quay yaw đơn giản và giới hạn rõ, code này có thể hoạt động. Nhưng nếu đối tượng có rotation tổng hợp hoặc nằm gần vùng Euler khó biểu diễn, việc đọc lại các góc đã được chuyển đổi từ quaternion rồi viết lại ở từng frame có thể gây nhảy số hoặc thứ tự quay không mong muốn.

Thay vào đó, có thể giữ **góc yaw riêng** hoặc áp dụng `Quaternion.AngleAxis` vào orientation hiện có. Đặc biệt với camera, giữ biến yaw/pitch là cách kiểm soát giới hạn dễ hiểu hơn liên tục lấy `transform.eulerAngles.x` rồi cộng delta.

## 8. Quay về hướng mục tiêu bằng LookRotation

Trong game 3D, nhiều object cần nhìn về phía một mục tiêu. `Quaternion.LookRotation(forward, upwards)` tạo orientation sao cho trục **local +Z** hướng theo vector `forward`, còn `upwards` gợi ý hướng lên.

### 8.1. Nhìn theo mục tiêu trên mặt phẳng XZ

~~~csharp
using UnityEngine;

public sealed class FaceTargetOnGround : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Update()
    {
        if (target == null)
            return;

        Vector3 direction = target.position - transform.position;
        direction.y = 0f; // Chỉ quay ngang trên mặt phẳng XZ.

        if (direction.sqrMagnitude < 0.0001f)
            return; // Không có hướng hợp lệ khi hai vị trí gần trùng.

        transform.rotation =
            Quaternion.LookRotation(direction.normalized, Vector3.up);
    }
}
~~~

Ví dụ này phù hợp với NPC 3D đứng trên mặt đất và có trục trước là +Z. Đặt `direction.y = 0` giúp NPC không ngẩng lên/cúi xuống nếu mục tiêu ở độ cao khác.

**Bẫy cần tránh:**

- Nếu vector hướng bằng 0, không có hướng nhìn duy nhất; cần kiểm tra trước khi gọi.
- Nếu muốn nhìn lên/xuống, bỏ bước chiếu xuống mặt phẳng XZ và thiết kế hướng up phù hợp.
- Nếu `forward` và `upwards` cùng phương, hướng roll có thể trở nên không xác định theo cách bạn dự định. Đừng giả định LookRotation sẽ biết hướng “trên” mong muốn trong mọi trường hợp.
- Nếu mô hình nhìn theo local +X chứ không phải +Z, cần một góc bù ở child mesh hoặc một quaternion bù có chủ đích.

### 8.2. Tạo quay từ hướng này sang hướng khác

~~~csharp
Vector3 from = Vector3.forward;
Vector3 to = Vector3.right;
Quaternion delta = Quaternion.FromToRotation(from, to);

Vector3 result = delta * from;
Debug.Log(result);
~~~

`Quaternion.FromToRotation(fromDirection, toDirection)` tạo phép quay đưa hướng thứ nhất đến hướng thứ hai. Đó là một **rotation delta**, không nhất thiết là orientation đầy đủ của đối tượng trong mọi tình huống: quay quanh trục đích (roll) có thể còn là một lựa chọn thiết kế riêng.

## 9. Nội suy hướng quay: Slerp, Lerp và RotateTowards

Trong gameplay, không phải lúc nào object cũng nên chuyển ngay sang orientation mới. Một enemy có thể cần xoay dần về phía Player, một camera có thể cần xoay mượt, hoặc một cửa cần mở trong một khoảng thời gian.

| API | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `Quaternion.Slerp(a, b, t)` | Nội suy cầu giữa hai orientation, `t` thông thường nằm trong 0..1 | Animation/transition theo **tiến độ đã biết** |
| `Quaternion.Lerp(a, b, t)` | Nội suy quaternion theo cách tuyến tính rồi chuẩn hóa, thường ít tốn chi phí hơn | Một số trường hợp cần blend đơn giản |
| `Quaternion.RotateTowards(from, to, maxDegreesDelta)` | Tiến về hướng đích tối đa một lượng góc theo độ | Muốn giới hạn tốc độ quay **độ/giây** |
| `Quaternion.Angle(a, b)` | Đo độ lệch góc ngắn nhất giữa hai orientation | Kiểm tra đã ngắm đủ chính xác hay chưa |

### 9.1. Ví dụ quay với tốc độ góc xác định

~~~csharp
using UnityEngine;

public sealed class SmoothFacing3D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float degreesPerSecond = 180f;

    private void Update()
    {
        if (target == null)
            return;

        Vector3 direction = target.position - transform.position;
        direction.y = 0f;
        if (direction.sqrMagnitude < 0.0001f)
            return;

        Quaternion desired = Quaternion.LookRotation(direction, Vector3.up);
        transform.rotation = Quaternion.RotateTowards(
            transform.rotation,
            desired,
            degreesPerSecond * Time.deltaTime
        );
    }
}
~~~

Nếu `degreesPerSecond = 180`, mỗi giây *thời gian game*, giới hạn quay là khoảng 180° trong điều kiện cập nhật bình thường. Code này dùng Transform cho nhân vật **không bị điều khiển bởi Rigidbody**. Nếu có Rigidbody 3D dùng vật lý, hãy thiết kế việc quay qua `Rigidbody.MoveRotation` hoặc một cơ chế vật lý phù hợp trong `FixedUpdate`.

### 9.2. Nội suy theo tiến độ cố định bằng Slerp

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class DoorRotation : MonoBehaviour
{
    [SerializeField, Min(0.01f)] private float duration = 1f;
    [SerializeField] private Vector3 openEuler = new Vector3(0f, 90f, 0f);

    private Quaternion closedRotation;
    private Coroutine transition;

    private void Awake()
    {
        closedRotation = transform.localRotation;
    }

    public void Open()
    {
        if (!isActiveAndEnabled)
            return;

        if (transition != null)
            StopCoroutine(transition);

        Quaternion destination =
            closedRotation * Quaternion.Euler(openEuler);
        transition = StartCoroutine(RotateTo(destination));
    }

    private IEnumerator RotateTo(Quaternion target)
    {
        Quaternion initial = transform.localRotation;
        float elapsed = 0f;

        while (elapsed < duration)
        {
            elapsed += Time.deltaTime;
            float t = Mathf.Clamp01(elapsed / duration);
            transform.localRotation = Quaternion.Slerp(initial, target, t);
            yield return null;
        }

        transform.localRotation = target;
        transition = null;
    }

    private void OnDisable()
    {
        if (transition != null)
        {
            StopCoroutine(transition);
            transition = null;
        }
    }
}
~~~

Gắn `DoorRotation` vào một GameObject làm **bản lề** (pivot) đúng vị trí; đặt mesh cánh cửa là child và chỉnh local position sao cho quay quanh bản lề. Gọi `Open()` từ sự kiện tương tác. Mẫu trên giữ `closedRotation` ban đầu, rồi áp một góc mở local tương đối với nó.

**Hành vi khi bị tắt:** coroutine trên chính GameObject sẽ bị dừng nếu GameObject inactive. Ví dụ đã chủ động stop trong `OnDisable`; khi bật lại, cửa **giữ orientation hiện tại**, không tự chạy tiếp. Nếu game muốn cửa hoàn nguyên hoặc mở tiếp sau khi bật, cần quy định điều đó trong `OnEnable`/controller.

### 9.3. Slerp theo thời gian cần đúng công thức

Mẫu dễ hiểu lầm:

~~~csharp
transform.rotation = Quaternion.Slerp(
    transform.rotation, desired, smoothing * Time.deltaTime);
~~~

Mã này có thể tạo cảm giác xoay mượt, nhưng vì **đầu vào `a` luôn thay đổi mỗi frame**, `smoothing * Time.deltaTime` không còn là tiến độ từ 0 tới 1 cho một transition cố định. Tốc độ góc không nhất thiết bằng một giá trị độ/giây cố định, và có thể chỉ tiến dần đến mục tiêu theo dạng easing.

Nếu muốn **tốc độ góc tối đa rõ ràng**, dùng `RotateTowards`. Nếu muốn transition trong **thời gian xác định**, lưu rotation ban đầu và tính `t = elapsed / duration` như ví dụ cửa. Khi cần easing, có thể biến đổi `t` bằng animation curve trước khi gọi `Slerp`.

## 10. Quay trong game 2D: chủ yếu quanh trục Z

Trong game 2D trên mặt phẳng XY, sprite thường quay quanh **Z** để ngắm hoặc hướng về con trỏ. Không cần quay cả ba trục như nhân vật 3D, trừ khi game có chủ ý pha trộn 2D và 3D.

Giả sử một mũi tên 2D được thiết kế để **trỏ theo local +X**. Muốn hướng từ nhân vật tới mục tiêu trong world XY, lấy vector chênh lệch rồi dùng `Mathf.Atan2`.

~~~csharp
using UnityEngine;

public sealed class AimAtTarget2D : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Update()
    {
        if (target == null)
            return;

        Vector2 toTarget = target.position - transform.position;
        if (toTarget.sqrMagnitude < 0.0001f)
            return;

        float angleRadians = Mathf.Atan2(toTarget.y, toTarget.x);
        float angleDegrees = angleRadians * Mathf.Rad2Deg;
        transform.rotation = Quaternion.Euler(0f, 0f, angleDegrees);
    }
}
~~~

Nếu mục tiêu nằm thẳng **bên phải**, `Atan2(0, positiveX)` trả 0 rad nên sprite hướng +X giữ góc 0°. Nếu mục tiêu nằm **bên trên**, góc xấp xỉ +90°, và mũi tên quay lên. Nếu sprite gốc trỏ theo local +Y, phải áp offset, ví dụ trừ 90°:

~~~csharp
float adjusted = angleDegrees - 90f;
transform.rotation = Quaternion.Euler(0f, 0f, adjusted);
~~~

### Độ và radian không được dùng lẫn

- `Mathf.Atan2(y, x)` trả kết quả theo **radian**.
- `Quaternion.Euler` và `Quaternion.AngleAxis` nhận góc theo **độ**.
- `Mathf.Rad2Deg` đổi radian sang độ; `Mathf.Deg2Rad` đổi độ sang radian.
- `Mathf.Sin`, `Mathf.Cos` và nhiều hàm lượng giác nhận **radian**.

Đưa trực tiếp kết quả của `Mathf.Atan2` vào `Quaternion.Euler` mà không đổi đơn vị có thể khiến đối tượng chỉ quay một vài độ thay vì một góc đủ lớn.

### Trường hợp có Rigidbody2D

Nếu đối tượng dùng Rigidbody2D để tham gia mô phỏng vật lý, chuyển động và rotation thường nên được điều phối qua cơ chế vật lý, chẳng hạn `Rigidbody2D.MoveRotation(angleDegrees)` trong `FixedUpdate` cho bài toán phù hợp, thay vì gán Transform trực tiếp liên tục trong `Update`.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class AimRigidbody2D : MonoBehaviour
{
    [SerializeField] private Transform target;

    private Rigidbody2D body;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void FixedUpdate()
    {
        if (target == null)
            return;

        Vector2 direction = (Vector2)target.position - body.position;
        if (direction.sqrMagnitude < 0.0001f)
            return;

        float degrees = Mathf.Atan2(direction.y, direction.x)
                        * Mathf.Rad2Deg;
        body.MoveRotation(degrees);
    }
}
~~~

Ví dụ giả định hình hướng theo +X. Với body động (*Dynamic*) hoặc có lực, khối lượng và va chạm, cần chọn quy tắc mô phỏng phù hợp; `MoveRotation` không phải cách thay thế cho mọi nhu cầu điều khiển mô-men quay. Hãy kiểm thử cùng collider, interpolation và Fixed Timestep của dự án.

## 11. Camera: quản lý yaw và pitch mà không đọc lại Euler tùy tiện

Camera góc nhìn thứ nhất hoặc camera quay theo chuột thường cần:

- **Yaw:** quay trái/phải quanh Y.
- **Pitch:** nhìn lên/xuống quanh X.
- **Giới hạn pitch:** tránh camera lật ngược khi không có chủ ý.

Một cách thực dụng là **lưu riêng yaw và pitch**, cập nhật chúng từ giá trị input rồi xây orientation bằng `Quaternion.Euler`.

### Ví dụ controller nhận delta góc từ hệ Input

~~~csharp
using UnityEngine;

public sealed class CameraYawPitch : MonoBehaviour
{
    [SerializeField] private float minPitch = -75f;
    [SerializeField] private float maxPitch = 75f;

    private float yaw;
    private float pitch;

    private void Awake()
    {
        // Giả định camera ban đầu không có roll đáng kể.
        Vector3 initial = transform.localEulerAngles;
        yaw = initial.y;
        pitch = Mathf.DeltaAngle(0f, initial.x);
    }

    // Input layer chuyển số đo chuột/stick thành delta góc tính theo độ.
    public void ApplyLookDelta(Vector2 deltaDegrees)
    {
        yaw += deltaDegrees.x;
        pitch = Mathf.Clamp(
            pitch - deltaDegrees.y,
            minPitch,
            maxPitch
        );

        transform.localRotation = Quaternion.Euler(pitch, yaw, 0f);
    }
}
~~~

Mẫu này **không đọc thiết bị trực tiếp**. Script input của bạn phải chuyển dữ liệu `Mouse delta` hoặc `Gamepad right stick` thành **delta góc theo độ** trước khi gọi `ApplyLookDelta`:

- `Mouse delta` thường là mức thay đổi vị trí con trỏ trong một lần cập nhật; cách áp sensitivity và thời gian phải theo đúng kiểu dữ liệu.
- `Gamepad stick` thường là tín hiệu analog mô tả mức nghiêng; để có góc quay theo **độ/giây**, nhân tốc độ quay với `Time.deltaTime` ở lớp chuyển đổi input phù hợp.
- Đừng nhân `Time.deltaTime` hai lần cho cùng tín hiệu hoặc dùng công thức giống nhau cho hai loại input có đơn vị khác nhau mà chưa kiểm chứng.

**Lưu ý trục quay:** Ở ví dụ này, yaw/pitch được biểu diễn trong local space và dùng quy ước rotation phù hợp với camera không có roll ban đầu. Nếu game dùng FPS controller với thân nhân vật quay yaw và camera con chỉ quay pitch, nên tách rõ hai Transform: body quay quanh Y, camera child quay local X. Điều đó tránh ảnh hưởng ngoài ý muốn tới chuyển động của thân nhân vật.

## 12. Lựa chọn API theo mục đích

| Mục đích | API phù hợp | Lưu ý |
| --- | --- | --- |
| Đặt góc Inspector/dễ hình dung | `Quaternion.Euler(x, y, z)` | Đối số theo độ, thứ tự quay Euler của Unity. |
| Không có rotation local/world | `Quaternion.identity` | World và local identity có nghĩa khác nhau nếu có parent. |
| Quay góc xác định quanh một trục | `Quaternion.AngleAxis(degrees, axis)` | Chọn đúng trục local/world khi hợp thành. |
| Hướng local +Z về phía mục tiêu | `Quaternion.LookRotation(direction, up)` | Kiểm tra vector direction khác 0 và quy ước trục trước của mesh. |
| Quay một vector từ hướng A sang B | `Quaternion.FromToRotation(a, b)` | Là rotation delta; roll vẫn có thể cần xác định thêm. |
| Hợp thành rotation | `a * b` | Không giao hoán; bên phải tác động trước lên vector. |
| Tính rotation local từ rotation world | `Quaternion.Inverse(parent.rotation) * world` | Cần hiểu hierarchy và parent rotation. |
| Quay dần với giới hạn độ/giây | `Quaternion.RotateTowards` | Nhân giới hạn độ/giây với deltaTime tương ứng. |
| Chuyển giữa hai orientation theo tiến độ | `Quaternion.Slerp` | Lưu start/end và dùng t chạy 0→1. |
| Đo sai lệch orientation | `Quaternion.Angle` | Đơn vị độ; thường tránh so sánh x/y/z/w. |
| Xoay 2D về một hướng | `Mathf.Atan2` + `Quaternion.Euler(0,0,angle)` | Đổi radian sang độ và bù trục của sprite. |
| Quay vật thể dùng Rigidbody | `Rigidbody.MoveRotation` hoặc `Rigidbody2D.MoveRotation` | Điều phối với FixedUpdate và cấu hình physics. |

### Khi nào chỉ cần Euler?

Một cánh cửa cần xoay local Y từ 0° đến 90° hoặc một sprite 2D cần góc Z có thể được mô tả hoàn toàn dễ hiểu bằng Euler. Quaternion không phải mục tiêu tự thân: **chọn dữ liệu để diễn tả ý định rõ nhất, sau đó dùng API phù hợp để áp dụng orientation**.

### Khi nào nên ưu tiên quaternion?

Khi cần kết hợp nhiều phép quay, lấy hướng nhìn từ vector, chuyển hướng mượt, tương tác parent/child hoặc tránh nội suy trực tiếp ba góc Euler, quaternion là công cụ thuận tiện và ổn định hơn cho phép hợp thành orientation.

## 13. Sai lầm thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| Nhân vật quay quanh trục sai | Nhầm X/Y/Z hoặc dùng Space.Self khi cần Space.World | Vẽ các trục `transform.right/up/forward`; xác định local/world. |
| Giá trị Euler nhảy từ 359 sang 0 | Các góc tương đương được chuẩn hóa khi đọc | Không dùng góc đọc lại làm bộ đếm số vòng; dùng biến tích lũy riêng. |
| Camera lật hoặc xoay kỳ lạ gần pitch 90° | Điều khiển bằng Euler không có giới hạn/thứ tự phù hợp | Thiết kế yaw/pitch riêng, kẹp pitch, dùng quaternion để áp orientation. |
| Kết hợp yaw/pitch cho kết quả sai | Nhân quaternion sai thứ tự | Nhớ phép quay bên phải tác động trước lên vector. |
| Sprite ngắm sai 90° | Sprite gốc hướng +Y nhưng code tính góc từ +X | Cộng/trừ góc offset phù hợp với prefab. |
| Sprite chỉ quay khoảng vài độ | Đưa radian từ Atan2 vào Quaternion.Euler | Nhân `Mathf.Rad2Deg`. |
| Enemy lập tức đổi hướng dù muốn quay từ từ | Gán LookRotation trực tiếp | Dùng RotateTowards hoặc Slerp có tiến độ. |
| Enemy quay chậm dần không đạt tốc độ mong muốn | Dùng Slerp với t = speed·deltaTime nhưng mong độ/giây | Dùng RotateTowards nếu cần giới hạn góc theo thời gian. |
| LookRotation báo vấn đề/cho hướng không mong muốn | Hướng gần 0 hoặc cùng phương với up | Kiểm tra vector hướng, chọn up hợp lệ và có fallback. |
| Cửa quay quanh tâm thay vì bản lề | Pivot của GameObject đặt sai | Tạo root pivot tại bản lề, cho mesh làm child. |
| Character có Rigidbody va chạm bất thường | Gán Transform trực tiếp mỗi Update không phối hợp physics | Dùng API rigidbody/phương thức vật lý phù hợp. |
| Child model nhìn lệch sau khi cha quay | Trục trước của asset khác +Z hoặc bù rotation sai | Kiểm tra import model, tách root logic và visual child. |
| Quaternion có bốn số nên tưởng mỗi số là một góc | Nhầm định dạng toán học | Dùng Euler/AngleAxis; không tự viết x/y/z/w như góc. |
| Hai quaternion có dấu khác nhau nhưng cùng hướng | `q` và `-q` biểu diễn cùng rotation | Dùng `Quaternion.Angle` để so sánh hướng. |

### Debug rotation với các trục màu

~~~csharp
using UnityEngine;

public sealed class RotationAxesDebug : MonoBehaviour
{
    [SerializeField, Min(0.1f)] private float length = 2f;

    private void Update()
    {
        Vector3 origin = transform.position;
        Debug.DrawRay(origin, transform.right * length, Color.red);
        Debug.DrawRay(origin, transform.up * length, Color.green);
        Debug.DrawRay(origin, transform.forward * length, Color.blue);
    }
}
~~~

Thêm script vào một object 3D, mở Scene View khi Play và quan sát:

- **Đỏ:** local +X ở world space.
- **Xanh lá:** local +Y ở world space.
- **Xanh dương:** local +Z ở world space.

Đối chiếu với gizmo của Transform trong Editor. Nếu các tia quay đúng mà mesh lại “nhìn ngang”, nhiều khả năng cần sửa **local orientation của visual child**, chứ không phải thay toàn bộ công thức điều khiển root.

## 14. Thực hành: tháp pháo 3D và mũi tên 2D

**Bối cảnh:** xây một scene nhỏ để quan sát và kiểm chứng cách biểu diễn quay bằng Euler và quaternion. Bài tập gồm hai đối tượng độc lập: một tháp pháo 3D xoay ngang về mục tiêu, và một mũi tên 2D ngắm về vị trí con trỏ hoặc một Transform mục tiêu.

### 14.1. Dữ kiện thực hành

- **Tháp pháo 3D:** root `TurretBase` nằm trên mặt phẳng XZ; local +Z là hướng trước. Mục tiêu `Target3D` có thể di chuyển. Tháp chỉ xoay quanh world Y, tối đa **90°/giây**.
- **Nòng súng:** `GunBarrel` là child của TurretBase, có góc pitch local **20°** để quan sát ảnh hưởng của parent rotation.
- **Mũi tên 2D:** root `Arrow2D` được thiết kế trỏ theo local +X, nhìn về `Target2D` trên mặt phẳng XY. Một phiên bản sprite khác trỏ +Y để luyện offset -90°.
- **Nút kiểm tra:** thay đổi góc yaw của TurretBase, bật/tắt hiệu ứng quay mượt, in `Quaternion.Angle` giữa hướng hiện tại và hướng mục tiêu.
- Các số trên là **dữ kiện riêng của bài thực hành**, không phải cấu hình bắt buộc của mọi dự án.

### 14.2. Các bước thực hiện

1. **Tạo scene kiểm chứng:** đặt TurretBase tại `(0,0,0)`, Target3D tại `(5,0,5)`; dùng Cube/Capsule/Mesh đơn giản để thấy mặt trước.
2. **Tạo hierarchy:** thêm GunBarrel dưới TurretBase, để local rotation `(20°,0°,0°)` và quan sát sự khác nhau giữa `localRotation` với `rotation`.
3. **Thử Euler:** gán `Quaternion.Euler(0,90,0)` cho TurretBase, dùng `RotationAxesDebug` để nhìn hướng +Z chuyển theo +X. Ghi giá trị `transform.forward`.
4. **Thử AngleAxis:** thay bằng `Quaternion.AngleAxis(90,Vector3.up)`; dùng `Quaternion.Angle` để so sánh orientation với bước trước.
5. **Thử hợp thành:** tính `yaw * pitch` và `pitch * yaw`, áp lần lượt lên một vector forward và ghi sự khác nhau. Giải thích kết quả bằng thứ tự quay.
6. **Thêm quay theo mục tiêu:** gắn `SmoothFacing3D`, đặt `degreesPerSecond = 90`, kéo Target3D vào trường Target. Cho mục tiêu di chuyển và quan sát tháp quay dần mà không pitch theo độ cao.
7. **Thử 2D:** tạo Arrow2D và Target2D, gắn `AimAtTarget2D`. Đặt mục tiêu ở bên phải, trên, bên trái và dưới. Dự đoán góc Z xấp xỉ 0°, 90°, 180°, -90° trước khi quan sát.
8. **Thử sprite hướng +Y:** dùng offset -90° và giải thích vì sao trục trước của asset ảnh hưởng góc ngắm.
9. **Thử sai để hiểu:** truyền trực tiếp góc radian vào `Quaternion.Euler` rồi sửa bằng `Mathf.Rad2Deg`; quan sát khác biệt.
10. **Thử physics:** nếu dùng Rigidbody/Rigidbody2D, chuyển thao tác quay sang API physics phù hợp trong `FixedUpdate` và theo dõi collider; không kết luận chỉ bằng hình ảnh.
11. **Kiểm tra trên bản build:** quan sát quay ở FPS thấp/cao, phát hiện giật nếu chuyển hướng theo frame mà quên `Time.deltaTime` hoặc `Time.fixedDeltaTime`.

### 14.3. Bảng ghi nhận kết quả

| Phép thử | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| Euler yaw +90° | TurretBase forward từ +Z chuyển gần +X | … |
| AngleAxis +90° quanh Y | Orientation tương đương Euler yaw +90° | … |
| Nhân `yaw*pitch` so với `pitch*yaw` | Hai hướng nói chung khác nhau | … |
| GunBarrel local pitch 20° | Nòng giữ pitch local khi TurretBase đổi yaw | … |
| LookRotation với hướng bằng 0 | Code bỏ qua phép quay thay vì dùng vector không hợp lệ | … |
| RotateTowards tốc độ 90°/giây | Chuyển hướng tối đa theo giới hạn tốc độ góc | … |
| Mũi tên 2D ngắm sang phải | Góc Z xấp xỉ 0° nếu sprite gốc trỏ +X | … |
| Mũi tên 2D ngắm lên trên | Góc Z xấp xỉ +90° nếu sprite gốc trỏ +X | … |
| Sprite gốc trỏ +Y | Có thể cần offset -90° | … |
| Tính Atan2 rồi quên Rad2Deg | Góc quay sai đáng kể | … |
| Tắt/bật object khi đang quay mượt | Không lỗi lifecycle; quy tắc tiếp tục được xác định | … |
| Đo trong build | Chuyển động đúng trên thiết bị đích, không giật bất thường | … |

## 15. Câu hỏi tự kiểm tra

1. `transform.rotation` và `transform.eulerAngles` khác nhau về **kiểu dữ liệu** và cách trình bày như thế nào?
2. Vì sao cùng một hướng có thể được hiển thị bằng nhiều bộ góc Euler? Điều này ảnh hưởng thế nào đến việc lưu số vòng quay?
3. Unity áp dụng các thành phần Euler theo thứ tự nào khi gọi `Quaternion.Euler(x,y,z)`? Vì sao thứ tự lại quan trọng?
4. Gimbal lock là vấn đề của cơ chế nào? Quaternion giải quyết điều gì và **không tự giải quyết** điều gì?
5. Bốn thành phần `x,y,z,w` của quaternion có phải bốn góc không? Ý nghĩa cơ bản của `Quaternion.identity` là gì?
6. Với `Quaternion a` và `Quaternion b`, tại sao `a*b` thường khác `b*a`?
7. Khi một child quay 20° local X còn parent quay 45° world Y, rotation world của child được kết hợp ra sao?
8. Khi nào nên dùng `Quaternion.LookRotation`, `AngleAxis` và `FromToRotation`?
9. Khác biệt giữa `Quaternion.Slerp` theo tiến độ `t` và `Quaternion.RotateTowards` theo giới hạn độ mỗi lần cập nhật?
10. Vì sao một mũi tên trỏ local +Y không thể dùng nguyên góc tính bằng `Atan2(y,x)` của vector hướng theo trục +X mà không có offset?
11. Với game vật lý, tại sao cần phân biệt quay bằng Transform và quay qua Rigidbody trong FixedUpdate?
12. Khi nào bạn nên giữ riêng biến yaw/pitch thay vì đọc lại `transform.eulerAngles` ở mọi frame?

**Tự đối chiếu:** Người học đạt mục tiêu khi có thể dự đoán đúng hướng sau các phép quay đơn giản, giải thích được trật tự hợp thành quaternion, phân biệt local/world, chọn cách quay phù hợp trong 2D và 3D, xử lý đơn vị độ/radian, đồng thời triển khai chuyển hướng mượt không phụ thuộc sai vào FPS. Khi đem vào game phát hành, cần xác nhận hành vi Transform, physics, camera và hiệu năng trên thiết bị đích chứ không chỉ dựa vào các giá trị trong Inspector.
