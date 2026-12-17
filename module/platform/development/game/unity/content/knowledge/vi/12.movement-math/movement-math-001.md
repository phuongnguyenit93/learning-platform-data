# Sử dụng vector cho hướng, khoảng cách và vận tốc trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi làm nhân vật di chuyển, đạn bay tới mục tiêu, kẻ địch truy đuổi hoặc camera theo dõi player, kiến thức toán **vector** giúp bạn diễn đạt chuyển động rõ ràng và tránh sai lệch theo tốc độ khung hình.

Bài học thuộc chương **Toán chuyển động** này tập trung vào ba câu hỏi:

1. **Hướng:** từ A tới B phải đi theo chiều nào?
2. **Khoảng cách:** A cách B bao xa, khi nào coi là đã tới gần?
3. **Vận tốc:** trong mỗi giây, đối tượng di chuyển nhanh bao nhiêu và theo hướng nào?

Sau bài, bạn có thể:

- Sử dụng `Vector2` và `Vector3` để biểu diễn vị trí, độ dời, hướng và vận tốc.
- Tính `target.position - transform.position`, `magnitude`, `normalized`, `Vector3.Distance` và `sqrMagnitude` một cách chính xác.
- Phân biệt **độ lớn vận tốc (speed)** với **vector vận tốc (velocity)**.
- Chuyển vận tốc theo thời gian bằng `Time.deltaTime` hoặc `Time.fixedDeltaTime` theo ngữ cảnh thích hợp.
- Xây dựng hành vi tiến đến mục tiêu, dừng ở một bán kính, điều khiển hướng theo camera và xử lý input chéo.
- Phân biệt world space, local space và mặt phẳng di chuyển XY/XZ.
- Gỡ lỗi vector bằng Gizmos/log, thiết kế kiểm thử số liệu và tránh lỗi thường gặp ở physics, frame rate và precision.

## 1. Vector: một kiểu dữ liệu, nhiều ý nghĩa

Trong Unity, `Vector2` có hai thành phần `(x, y)` và `Vector3` có ba thành phần `(x, y, z)`. Một vector có thể được dùng để biểu diễn nhiều đại lượng, nhưng **đơn vị và ý nghĩa** phải do chương trình quy định.

Ví dụ trong scene 3D:

```csharp
using UnityEngine;

public sealed class VectorBasics : MonoBehaviour
{
    private void Start()
    {
        Vector3 position = new Vector3(2f, 1f, 3f);
        Vector3 displacement = new Vector3(6f, 0f, 8f);
        Vector3 direction = displacement.normalized;
        Vector3 velocity = direction * 5f;

        Debug.Log("Position = " + position);
        Debug.Log("Displacement = " + displacement);
        Debug.Log("Direction = " + direction);
        Debug.Log("Velocity = " + velocity);
    }
}
```

Bốn biến đều là `Vector3`, nhưng chúng mang ý nghĩa khác:

| Biến | Giá trị | Ý nghĩa | Đơn vị theo ví dụ |
| --- | --- | --- | --- |
| `position` | `(2, 1, 3)` | Một vị trí trong world space | world unit |
| `displacement` | `(6, 0, 8)` | Độ dời từ vị trí ban đầu đến vị trí cuối | world unit |
| `direction` | `(0.6, 0, 0.8)` | Hướng có độ dài 1 | Không có đơn vị |
| `velocity` | `(3, 0, 4)` | Vận tốc theo hướng trên, độ lớn 5 | world unit/giây |

Unity không tự gán đơn vị mét cho một world unit. Dự án thường chọn quy ước nhất quán, ví dụ **1 Unity unit ≈ 1 mét** trong game 3D sử dụng vật lý, nhưng đó là quy ước thiết kế chứ không phải kiểu dữ liệu `Vector3` mặc định chứa đơn vị.

### Vector và điểm khác nhau về mặt ý nghĩa

Trong toán học, một **điểm** xác định vị trí, còn **vector** biểu diễn độ dời/hướng/đại lượng có hướng. Unity dùng cùng `Vector3` để lưu cả hai. Vì thế:

- `B - A` có nghĩa là vector **từ điểm A tới điểm B**.
- `A + displacement` có nghĩa là điểm mới sau khi áp dụng độ dời.
- `A + B` vẫn tính được theo C#, nhưng cộng hai vị trí trong world space thường **không phải** phép tính chuyển động có ý nghĩa.
- `position * speed` thường không biểu diễn vận tốc đúng. Hãy tính **hướng** trước, rồi nhân độ lớn tốc độ.

## 2. Hệ trục 2D, 3D và vector trục cơ sở

Unity thường dùng một hệ tọa độ 3D với:

- **X**: trái/phải theo hướng của thế giới.
- **Y**: lên/xuống trong scene 3D thông thường.
- **Z**: trước/sau trong scene 3D thông thường.

Trong game **2D** cổ điển, vị trí và hướng chuyển động thường nằm trên mặt phẳng **XY**, còn trục Z dùng cho việc sắp xếp lớp hoặc chiều sâu camera. Trong game **3D trên mặt đất**, chuyển động đi ngang thường nằm trên mặt phẳng **XZ**, còn Y là độ cao.

| Hằng số Unity | Giá trị | Ý nghĩa theo world axes |
| --- | --- | --- |
| `Vector3.zero` | `(0, 0, 0)` | Vector không |
| `Vector3.one` | `(1, 1, 1)` | Mỗi thành phần bằng 1; **không phải unit vector** |
| `Vector3.right` | `(1, 0, 0)` | X dương |
| `Vector3.left` | `(-1, 0, 0)` | X âm |
| `Vector3.up` | `(0, 1, 0)` | Y dương |
| `Vector3.down` | `(0, -1, 0)` | Y âm |
| `Vector3.forward` | `(0, 0, 1)` | Z dương |
| `Vector3.back` | `(0, 0, -1)` | Z âm |
| `Vector2.right` | `(1, 0)` | X dương trong 2D |
| `Vector2.up` | `(0, 1)` | Y dương trong 2D |

**Cảnh báo:** `Vector3.one.magnitude = √3`, không phải 1. Muốn vector chỉ hướng với độ dài 1, dùng `normalized` hoặc một vector đơn vị được xây dựng có chủ đích.

### World space và local space

Trong Unity:

- `transform.position` trả về **vị trí world space** của GameObject.
- `transform.localPosition` trả về vị trí **tương đối với parent** (hoặc tương đương world khi không có parent).
- `Vector3.forward` là hướng Z dương của **thế giới**.
- `transform.forward` là hướng trục Z dương **của GameObject sau khi xét rotation trong world**.

Ví dụ một GameObject quay 90° quanh Y có thể có `transform.forward` gần `(1,0,0)`, trong khi `Vector3.forward` vẫn `(0,0,1)`.

**Không lấy `target.localPosition - transform.position`** vì hai giá trị có thể nằm ở **hai hệ tọa độ khác nhau**. Nếu cả hai là GameObject, thường dùng `target.position - transform.position` để tính độ dời trong world space.

## 3. Tính độ dời từ A tới B

Giả sử hai điểm trong world space:

- Vị trí A của player: **A = (2, 1, 3)**.
- Vị trí B của mục tiêu: **B = (8, 1, 11)**.

Vector từ A tới B là:

\[
\vec{d} = \vec{B} - \vec{A}
\]

Tính từng thành phần:

\[
\vec{d}=(8-2,\ 1-1,\ 11-3)=(6,0,8)
\]

Trong C#:

```csharp
Vector3 a = new Vector3(2f, 1f, 3f);
Vector3 b = new Vector3(8f, 1f, 11f);

Vector3 fromAToB = b - a;  // (6, 0, 8)
Vector3 fromBToA = a - b;  // (-6, 0, -8)
```

Hai độ dời có cùng độ lớn nhưng **ngược chiều**. Nhớ thứ tự trừ:

- **Đến mục tiêu:** `target - current`.
- **Rời xa mục tiêu:** `current - target`.

Nếu kẻ địch đuổi player nhưng lại dùng `current - target`, nó sẽ chạy **ra xa**.

### Độ dời và quãng đường không hoàn toàn giống nhau

Nếu player đi từ A đến B theo **đường thẳng**, độ dài độ dời bằng quãng đường. Nhưng nếu player đi vòng quanh chướng ngại:

- **Độ dời** chỉ phụ thuộc điểm đầu và điểm cuối.
- **Quãng đường đã đi** là tổng độ dài của từng đoạn trên đường thực tế.

Ví dụ player đi 3 unit sang phải rồi 4 unit lên trên: tổng quãng đường là 7 unit; độ lớn của độ dời từ điểm đầu tới điểm cuối là 5 unit. Đừng dùng `Vector3.Distance(start, end)` như một bộ đếm tổng quãng đường đã di chuyển.

## 4. Khoảng cách, độ dài vector và phép bình phương

Độ dài của `(x,y,z)` được tính theo định lý Pythagoras:

\[
|\vec{d}| = \sqrt{x^2+y^2+z^2}
\]

Với `d = (6,0,8)`:

\[
|\vec{d}| = \sqrt{6^2+0^2+8^2}
=\sqrt{36+64}=\sqrt{100}=10
\]

Unity cung cấp hai cách tương đương để lấy khoảng cách Euclidean:

```csharp
Vector3 delta = b - a;

float length = delta.magnitude;
float distance = Vector3.Distance(a, b);

// Cả hai bằng 10 trong ví dụ.
```

`Vector3.Distance(a,b)` phù hợp khi cần trả lời câu hỏi “hai vị trí cách nhau bao xa?”. `delta.magnitude` phù hợp khi bạn **đã có vector độ dời** và cần dùng chính vector đó cho các phép tính tiếp theo.

### Dùng `sqrMagnitude` khi chỉ cần so sánh

`sqrMagnitude` là độ dài **bình phương**:

\[
|\vec{d}|^2=x^2+y^2+z^2
\]

Với `(6,0,8)`, `sqrMagnitude = 100`, còn `magnitude = 10`.

```csharp
Vector3 delta = target.position - transform.position;
float stopRadius = 2f;

bool closeEnough =
    delta.sqrMagnitude <= stopRadius * stopRadius;
```

Khi chỉ kiểm tra gần/xa, so sánh bình phương thường tránh phép căn bậc hai. Nhưng **hai vế phải cùng đơn vị**: nếu dùng `sqrMagnitude`, ngưỡng cũng phải bình phương. Sai lầm phổ biến:

```csharp
// Sai nếu muốn bán kính 2:
bool wrong = delta.sqrMagnitude <= 2f;

// Đúng:
bool correct = delta.sqrMagnitude <= 2f * 2f;
```

Hãy nhớ: điều kiện thứ nhất thực tế tương ứng với khoảng cách tối đa `√2` unit, không phải 2 unit.

### Khoảng cách 3D khác khoảng cách trên mặt đất

Nếu mục tiêu cao hơn player, khoảng cách 3D tính cả chênh lệch Y. Để tính **khoảng cách ngang trong game 3D XZ**:

```csharp
Vector3 offset = target.position - transform.position;
offset.y = 0f;

float horizontalDistance = offset.magnitude;
```

Ví dụ player ở `(0,0,0)` và mục tiêu ở `(3,4,0)`:

- Khoảng cách 3D là **5**.
- Khoảng cách ngang XZ là **3**.
- Chênh lệch độ cao là **4**.

**Định nghĩa trước tiêu chí:** enemy tầm gần có thể cần khoảng cách ngang để đánh trúng, nhưng một loại projectile bay lên trời có thể cần khoảng cách 3D đầy đủ.

## 5. Chuẩn hóa vector để chỉ giữ hướng

Một vector từ player tới target thường mang cả **hướng** lẫn **độ dài**. Muốn lấy hướng đơn vị, chia vector cho độ lớn của nó:

\[
\hat{d}=\frac{\vec{d}}{|\vec{d}|}
\]

Với `d=(6,0,8)` và `|d|=10`:

\[
\hat{d}=(0.6,0,0.8)
\]

Độ dài của `d̂` là:

\[
\sqrt{0.6^2+0.8^2}=1
\]

Trong Unity:

```csharp
Vector3 toTarget = target.position - transform.position;
Vector3 direction = toTarget.normalized;
```

Phép `normalized` trả về một **vector mới**. Nó không tự sửa `toTarget`. Nếu muốn thay đổi biến, dùng `toTarget.Normalize()`, nhưng cách đó thay trực tiếp giá trị biến.

### Vì sao cần normalize?

Nếu dùng sai:

```csharp
// Không chuẩn hóa: tốc độ tăng theo khoảng cách tới target.
transform.position += toTarget * moveSpeed * Time.deltaTime;
```

Khi target xa, `toTarget` dài và bước đi lớn; khi gần, bước đi ngắn. Đây là một kiểu chuyển động tỷ lệ theo khoảng cách, **không phải vận tốc không đổi**.

Dùng đúng để có hướng chuyển động độc lập với khoảng cách:

```csharp
Vector3 direction = toTarget.normalized;
transform.position += direction * moveSpeed * Time.deltaTime;
```

Nếu `moveSpeed = 5`, độ lớn vận tốc là 5 unit/giây bất kể target còn cách 2 hay 20 unit, **cho tới khi cần dừng hoặc tránh vượt đích**.

### Khi vector bằng không

Nếu hai điểm trùng nhau, `toTarget = Vector3.zero` và không có hướng duy nhất từ A tới B. Unity xử lý chuẩn hóa vector có độ dài rất nhỏ theo cơ chế của nó, nhưng **bạn không nên xây rotation hoặc logic gameplay dựa trên một hướng bằng không**:

```csharp
Vector3 toTarget = target.position - transform.position;

if (toTarget.sqrMagnitude > 0.000001f)
{
    Vector3 direction = toTarget.normalized;
    // Sử dụng direction ở đây.
}
else
{
    // Đã ở rất gần hoặc trùng vị trí: giữ nguyên hướng cũ.
}
```

Ngưỡng `0.000001` là **bình phương độ dài** theo đơn vị world unit², chỉ là ví dụ. Trong game thực tế, ngưỡng có thể phụ thuộc bán kính collider, loại hành động và tỷ lệ thế giới.

## 6. Vận tốc: hướng nhân với tốc độ

Trong vật lý, **vận tốc** là vector độ dời theo thời gian:

\[
\vec{v}=\frac{\Delta\vec{p}}{\Delta t}
\]

**Tốc độ** là độ lớn của vận tốc:

\[
\text{speed}=|\vec{v}|
\]

Để chuyển động đều với tốc độ `s` theo hướng đơn vị `d̂`:

\[
\vec{v}=\hat{d}\cdot s
\]

Với `d̂=(0.6,0,0.8)` và `s=5` unit/giây:

\[
\vec{v}=(3,0,4)\ \text{unit/giây}
\]

Trong C#:

```csharp
Vector3 direction = new Vector3(6f, 0f, 8f).normalized;
float speed = 5f;              // world units / second

Vector3 velocity = direction * speed;
float measuredSpeed = velocity.magnitude; // 5
```

**Tốc độ** là một số không âm theo quy ước của hệ chuyển động. **Vận tốc** có thành phần âm/dương tùy hướng, ví dụ `(-3,0,0)` nghĩa là đi về phía X âm với tốc độ 3 unit/giây. Không nên gọi `velocity.x` là “tốc độ” nếu nó có thể âm.

### Vận tốc trung bình đo từ vị trí

Nếu biết vị trí trước `p0` và sau `p1`, với khoảng thời gian `dt`:

```csharp
Vector3 displacement = newPosition - previousPosition;
Vector3 averageVelocity = displacement / deltaTime;
```

Đây là **vận tốc trung bình trong khoảng lấy mẫu**, không nhất thiết là vận tốc tức thời nếu đối tượng đổi hướng hoặc tăng tốc liên tục. Khi đo từ Transform, còn có thể lẫn chuyển động từ parent, animation, teleport hoặc hệ vật lý.

**Phải kiểm tra `deltaTime > 0`** trước khi chia. Khi pause hoặc những tình huống cập nhật đặc biệt, không được tạo giá trị vô hạn/NaN vì chia cho 0.

### Bảng quy đổi trực giác

| Vector vận tốc | Tốc độ | Mô tả |
| --- | ---: | --- |
| `(3,0,4)` | 5 | Hướng chéo trên mặt phẳng XZ |
| `(-3,0,0)` | 3 | Theo X âm |
| `(0,2,0)` | 2 | Đi lên theo Y |
| `(0,0,0)` | 0 | Đứng yên |
| `(6,0,8)` | 10 | Cùng hướng với (3,0,4) nhưng nhanh gấp đôi |

Không được suy từ `velocity == Vector3.zero` rằng **đối tượng không có lực tác dụng**; vật vẫn có thể chịu lực cân bằng hoặc đang bị ràng buộc vật lý. Vector chỉ biểu diễn vận tốc được xét ở thời điểm đó.

## 7. Từ vận tốc sang độ dời mỗi frame

Nếu tốc độ đo bằng unit/giây, để dịch chuyển trong một khoảng `Δt` giây, dùng:

\[
\Delta\vec{p}=\vec{v}\cdot \Delta t
\]

Vị trí mới là:

\[
\vec{p}_{new}=\vec{p}_{old}+\vec{v}\cdot\Delta t
\]

Ví dụ với `velocity=(3,0,4)` và frame có `Time.deltaTime=0.02` giây:

\[
\Delta\vec{p}=(0.06,0,0.08)
\]

Độ dài bước đi:

\[
\sqrt{0.06^2+0.08^2}=0.1\ \text{unit}
\]

Với cùng vận tốc, nếu frame `dt=0.016` giây thì bước đi có độ dài **0.08 unit**. Frame ngắn hơn đi ít hơn mỗi frame, nhưng có nhiều frame hơn mỗi giây; kết quả xấp xỉ cùng tốc độ trên mỗi giây nếu không bị các yếu tố khác ảnh hưởng.

```csharp
private void Update()
{
    Vector3 velocity = Vector3.forward * 5f;
    transform.position += velocity * Time.deltaTime;
}
```

**Sai phổ biến:** `transform.position += velocity;` mà quên `Time.deltaTime`. Khi đó vector được cộng **mỗi frame** và tốc độ thực phụ thuộc FPS (5 unit/frame ở 60 FPS tức 300 unit/giây).

### `Update`, `FixedUpdate` và `deltaTime`

| Ngữ cảnh | Điều thường làm | Thời gian tương ứng |
| --- | --- | --- |
| `Update()` | Input, camera hoặc Transform movement không do physics điều khiển | `Time.deltaTime` |
| `FixedUpdate()` | Tác vụ tích hợp với physics timestep | `Time.fixedDeltaTime` hoặc `Time.deltaTime` trong FixedUpdate theo cơ chế Unity |
| `LateUpdate()` | Camera theo dõi sau một số cập nhật gameplay | `Time.deltaTime` |
| UI cần chạy khi game pause | Hiệu ứng/timer không phụ thuộc game time scale | `Time.unscaledDeltaTime` khi phù hợp |

Trong `FixedUpdate`, Unity thực hiện các bước vật lý với timestep cố định (mặc định thường 0,02 giây, có thể cấu hình). Một frame render có thể chạy **0, 1 hoặc nhiều bước FixedUpdate**, nên đừng suy rằng một lần `Update` luôn tương ứng một lần `FixedUpdate`.

**Đặc biệt:** nếu Rigidbody do physics điều khiển, việc sửa `transform.position` tùy tiện mỗi `Update` có thể xung đột với mô phỏng/va chạm. Dùng cách di chuyển thuộc hệ physics thích hợp (ví dụ velocity/force hoặc `Rigidbody.MovePosition` theo loại Rigidbody và thiết kế), thay vì lấy ví dụ Transform movement làm giải pháp chung cho mọi đối tượng.

## 8. Di chuyển đều tới mục tiêu mà không vượt đích

Từ A tới B, nếu cứ cộng `direction * speed * dt`, khi còn rất gần mục tiêu bước đi có thể **vượt qua B**, khiến hướng đổi ngược và đối tượng rung quanh đích.

### Cách 1: `Vector3.MoveTowards`

```csharp
transform.position = Vector3.MoveTowards(
    transform.position,
    target.position,
    speed * Time.deltaTime);
```

Đối số thứ ba là **quãng đường tối đa trong lần cập nhật**, không phải tốc độ unit/giây tự thân. Nhân tốc độ với `deltaTime` để đổi sang đơn vị quãng đường. `MoveTowards` sẽ không vượt qua đích nếu `maxDistanceDelta` không âm.

Mẫu đơn giản:

```csharp
using UnityEngine;

public sealed class MoveToTarget : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float speed = 5f;

    private void Update()
    {
        if (target == null) return;

        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            speed * Time.deltaTime);
    }
}
```

Ví dụ này di chuyển 3D theo **cả X, Y, Z**. Nếu game chỉ cho player chạy trên sàn XZ, dùng phiên bản ở mục 9 để giữ nguyên độ cao.

### Cách 2: chuẩn hóa và giới hạn bước đi

Khi cần logic dừng tùy biến:

```csharp
Vector3 offset = target.position - transform.position;
float distance = offset.magnitude;

if (distance > 0.0001f)
{
    Vector3 direction = offset / distance;
    float maximumStep = speed * Time.deltaTime;
    float step = Mathf.Min(maximumStep, distance);

    transform.position += direction * step;
}
```

Điều kiện này tránh chuẩn hóa vector gần 0 và tránh đi quá điểm đích. Tuy nhiên phải bảo đảm `speed >= 0` và `Time.deltaTime` hợp lệ theo quy ước.

### `Lerp` có phải công cụ thay thế tốc độ không đổi?

`Vector3.Lerp(a,b,t)` nội suy giữa hai vị trí theo tham số `t` (thường được clamp trong [0,1]). Nếu `a` là vị trí **hiện tại** và mỗi frame dùng `t = speed * Time.deltaTime`, đoạn đường đi phụ thuộc **khoảng cách còn lại**, nên đối tượng có thể chậm dần theo cách nội suy lặp chứ không có tốc độ cố định.

```csharp
// Không phải tốc độ cố định 5 unit/giây:
transform.position = Vector3.Lerp(
    transform.position,
    target.position,
    5f * Time.deltaTime);
```

`Lerp` phù hợp khi muốn nội suy từ **một điểm bắt đầu cố định** tới điểm kết thúc theo tiến độ `t`, hoặc khi chủ động thiết kế hiệu ứng easing/smoothing. Với đuổi mục tiêu ở **tốc độ cố định**, `MoveTowards` hoặc vector vận tốc là cách rõ nghĩa hơn.

## 9. Ví dụ C# hoàn chỉnh: kẻ địch đuổi mục tiêu trên mặt phẳng XZ

Trong nhiều game 3D, enemy chỉ cần tiếp cận player theo mặt đất, không phải bay lên nếu player đang đứng trên thềm cao. Ta định nghĩa:

- Chỉ xét hướng trong mặt phẳng **XZ**.
- Dừng khi **khoảng cách ngang** tới target không lớn hơn `stopDistance`.
- Không đi quá ranh giới `stopDistance` dù frame dài.
- Đo **vận tốc ngang trung bình thực hiện trong lần cập nhật** để debug.
- Không trực tiếp điều khiển Rigidbody động hay hệ điều hướng phức tạp trong ví dụ.

Tạo `PlanarChaser.cs`:

```csharp
using UnityEngine;

public sealed class PlanarChaser : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float stopDistance = 1.5f;

    private Vector3 measuredVelocity;
    private float horizontalDistance;

    public Vector3 MeasuredVelocity => measuredVelocity;
    public float HorizontalDistance => horizontalDistance;

    private void Update()
    {
        measuredVelocity = Vector3.zero;

        if (target == null)
        {
            horizontalDistance = 0f;
            return;
        }

        Vector3 toTarget = target.position - transform.position;
        toTarget.y = 0f;

        float distance = toTarget.magnitude;
        horizontalDistance = distance;

        if (distance <= stopDistance || moveSpeed <= 0f)
            return;

        if (Time.deltaTime <= 0f)
            return;

        Vector3 direction = toTarget / distance;

        float remaining = distance - stopDistance;
        float maxStep = moveSpeed * Time.deltaTime;
        float step = Mathf.Min(maxStep, remaining);

        Vector3 displacement = direction * step;
        transform.position += displacement;

        // Vận tốc trung bình của bước di chuyển này.
        measuredVelocity = displacement / Time.deltaTime;
    }

    private void OnDrawGizmosSelected()
    {
        if (target == null) return;

        Vector3 origin = transform.position;
        Vector3 offset = target.position - origin;
        offset.y = 0f;

        Gizmos.color = Color.yellow;
        Gizmos.DrawLine(origin, origin + offset);

        Gizmos.color = Color.cyan;
        Gizmos.DrawWireSphere(
            new Vector3(target.position.x, origin.y,
                        target.position.z),
            Mathf.Max(0f, stopDistance));
    }
}
```

### Cách cấu hình và kiểm thử

1. Tạo một scene `VectorLab`, đặt GameObject `Chaser` tại world Position **(2, 1, 3)**.
2. Tạo GameObject `Target` tại world Position **(8, 1, 11)**.
3. Gắn `PlanarChaser` lên `Chaser`, kéo `Target` vào field `target`.
4. Đặt `moveSpeed = 5` unit/giây, `stopDistance = 1.5` unit.
5. Bấm Play, quan sát Chaser đi về Target trên XZ và dừng cách mục tiêu **1,5 unit theo khoảng cách ngang**.
6. Chọn Chaser trong Scene view để xem đường màu vàng và vòng bán kính cyan được vẽ bởi Gizmos (bật Gizmos nếu cần).
7. Thử nâng Target lên Y=5: Chaser vẫn giữ nguyên Y của nó, bởi `toTarget.y = 0`.
8. Đặt `stopDistance = 0` và thử target ở vị trí gần. Chaser không vượt qua đích vì đã giới hạn bước đi.

**Dữ kiện kiểm tra:** ban đầu độ dời ngang là `(6,0,8)`, khoảng cách 10 unit. Nếu tốc độ 5 unit/giây và `stopDistance=1.5`, đoạn cần di chuyển là **8,5 unit**. Bỏ qua thay đổi frame, vật cản và di chuyển target, thời gian dự kiến để tới vùng dừng là **8,5 / 5 = 1,7 giây**.

Sau khi hoàn thành, `measuredVelocity` sẽ trở về `Vector3.zero` ở frame tiếp theo nếu đã ở trong bán kính dừng.

### Những giới hạn có chủ đích

- Script không sử dụng pathfinding, NavMesh hoặc né chướng ngại. Nếu có tường giữa Chaser và Target, nó vẫn cố đi theo đường thẳng và có thể đi xuyên qua collider khi chỉnh Transform trực tiếp.
- Script không dùng physics controller; khi di chuyển enemy có Rigidbody, chọn cách điều khiển vật lý phù hợp.
- `OnDrawGizmosSelected` chỉ dùng debug trong Editor và không phải một hệ thống hiển thị vòng dừng trong player.
- Khi target bị hủy, Unity Object reference có thể so sánh như null; script dừng cập nhật và không ném lỗi do cố đọc `target.position`.
- `measuredVelocity` là phép đo theo bước dịch chuyển logic, chưa bao gồm chuyển động do parent hay animation tác động sau `Update`.

## 10. Vector đầu vào và tốc độ đường chéo

Một game thường nhận hướng từ bàn phím hoặc gamepad dưới dạng `Vector2`:

- `input.x`: ngang, từ -1 đến 1.
- `input.y`: tiến/lùi, từ -1 đến 1.

Trong game 3D trên sàn XZ, có thể ánh xạ `Vector2(x,y)` thành `Vector3(x,0,y)`:

```csharp
Vector2 input = new Vector2(1f, 1f);

Vector3 movement = new Vector3(input.x, 0f, input.y);
float lengthBefore = movement.magnitude; // sqrt(2) ~= 1.414
movement = Vector3.ClampMagnitude(movement, 1f);
float lengthAfter = movement.magnitude;  // 1
```

**Vấn đề:** nếu đi thẳng bằng `(0,0,1)` (độ lớn 1), nhưng đi chéo bằng `(1,0,1)` (độ lớn √2), bạn sẽ chạy **nhanh hơn khoảng 41%** khi giữ hai phím cùng lúc nếu không xử lý.

`Vector3.ClampMagnitude(...,1f)` giữ các vector có độ dài không quá 1 và chỉ giảm những vector quá dài. Nó tốt cho **gamepad analog**: nghiêng stick nhẹ vẫn có độ dài nhỏ, không bị ép thành tốc độ tối đa.

Ngược lại, luôn dùng `movement.normalized` sẽ biến cả input độ lớn 0,2 thành độ lớn 1 (trừ zero), gây mất điều khiển tốc độ analog. Do đó:

| Mục đích | Cách xử lý |
| --- | --- |
| Keyboard digital, mọi hướng có tốc độ bằng nhau | Normalize hoặc clamp độ dài tối đa 1 |
| Analog stick, muốn giữ độ nghiêng | `ClampMagnitude(input, 1)` |
| Chỉ cần hướng để quay đầu nhân vật | Normalize nếu vector không quá nhỏ |
| Cần cả hướng và cường độ | Tách `magnitude` và `normalized` hoặc giữ vector input đã clamp |

### Motor tối giản nhận vector input

Tạo `PlanarInputMover.cs`, có một phương thức nhận input từ hệ khác. Script không biết input xuất phát từ WASD, gamepad hay nút ảo:

```csharp
using UnityEngine;

public sealed class PlanarInputMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 5f;

    private Vector2 moveInput;

    public void SetMoveInput(Vector2 input)
    {
        moveInput = Vector2.ClampMagnitude(input, 1f);
    }

    private void Update()
    {
        Vector3 direction = new Vector3(
            moveInput.x, 0f, moveInput.y);

        transform.position +=
            direction * moveSpeed * Time.deltaTime;
    }

    private void OnDisable()
    {
        moveInput = Vector2.zero;
    }
}
```

Một input adapter (ví dụ Unity Input System action `Move`) gọi `SetMoveInput` bằng giá trị `Vector2` được đọc trong ngữ cảnh cập nhật phù hợp. Nếu không có input adapter gọi phương thức, nhân vật đứng yên; script không tự đọc thiết bị.

**Khi dùng callback thay vì polling:** nếu chỉ cập nhật `moveInput` lúc `performed` mà quên xử lý `canceled` hoặc map disable, input có thể giữ giá trị cũ và nhân vật tiếp tục đi. Adapter phải gửi `Vector2.zero` khi người chơi thả phím/đổi action map hoặc motor phải đọc giá trị action đang active mỗi frame.

## 11. Hướng di chuyển theo camera, không theo trục thế giới

Nếu camera quay quanh player, người chơi thường mong:

- Nhấn **tiến**: đi theo hướng camera đang nhìn **trên mặt đất**.
- Nhấn **phải**: đi về phía phải của camera **trên mặt đất**.

Không nên dùng thẳng `cameraTransform.forward` khi camera nhìn xuống: vector đó có thành phần Y âm, làm player muốn chui xuống đất. Hãy **chiếu hướng camera lên mặt phẳng XZ**.

### Tính hướng từ camera

```csharp
Vector3 forward = Vector3.ProjectOnPlane(
    cameraTransform.forward, Vector3.up).normalized;

Vector3 right = Vector3.ProjectOnPlane(
    cameraTransform.right, Vector3.up).normalized;

Vector3 desired = right * input.x + forward * input.y;
desired = Vector3.ClampMagnitude(desired, 1f);
```

`Vector3.ProjectOnPlane(v, Vector3.up)` loại bỏ thành phần theo pháp tuyến Y, để giữ vector nằm trên XZ. Tuy nhiên, nếu camera đang nhìn gần như thẳng đứng, forward chiếu xuống XZ gần zero; **cần xử lý hướng fallback**, không giả định phép normalize luôn tạo hướng hợp lệ.

### Một component minh họa đầy đủ

```csharp
using UnityEngine;

public sealed class CameraRelativeMover : MonoBehaviour
{
    [SerializeField] private Transform viewCamera;
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float turnSpeed = 360f;

    private Vector2 moveInput;

    public void SetMoveInput(Vector2 input)
    {
        moveInput = Vector2.ClampMagnitude(input, 1f);
    }

    private void Update()
    {
        if (viewCamera == null) return;

        Vector3 forward = Vector3.ProjectOnPlane(
            viewCamera.forward, Vector3.up);

        if (forward.sqrMagnitude < 0.0001f)
            forward = Vector3.forward;

        forward.Normalize();

        Vector3 right = Vector3.Cross(
            Vector3.up, forward).normalized;

        Vector3 wanted =
            forward * moveInput.y +
            right * moveInput.x;

        wanted = Vector3.ClampMagnitude(wanted, 1f);

        transform.position +=
            wanted * moveSpeed * Time.deltaTime;

        if (wanted.sqrMagnitude > 0.000001f)
        {
            Quaternion targetRotation =
                Quaternion.LookRotation(wanted, Vector3.up);

            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                targetRotation,
                turnSpeed * Time.deltaTime);
        }
    }
}
```

**Giải thích:**

- `forward` là hướng nhìn của camera được bỏ thành phần Y.
- `right = Vector3.Cross(Vector3.up, forward)` cho một hướng ngang bên phải trong quy ước trục Unity. Với `forward=(0,0,1)`, kết quả là `right=(1,0,0)`.
- `wanted` kết hợp input ngang/dọc. Sau clamp, độ dài không vượt 1.
- Vị trí được cập nhật theo vận tốc `wanted * moveSpeed`.
- `Quaternion.LookRotation` dùng hướng khác zero để đặt rotation mục tiêu; `RotateTowards` quay từ từ với tốc độ tối đa `turnSpeed` độ/giây.
- Phương pháp fallback `Vector3.forward` chỉ là một quy tắc đơn giản khi camera gần thẳng đứng; game thực tế có thể muốn nhớ hướng camera ngang hợp lệ cuối cùng để tránh quay đột ngột.

Khi camera có roll hoặc cách điều khiển đặc thù, cách tính right có thể cần điều chỉnh. Script này dành cho **nhân vật đứng trên mặt phẳng XZ**, không tự áp dụng cho máy bay, game dưới nước hay game top-down 2D.

## 12. Từ vận tốc đến gia tốc và giảm tốc

Thế giới thực và nhiều trò chơi không thay đổi vận tốc ngay lập tức. **Gia tốc** là mức thay đổi vận tốc theo thời gian:

\[
\vec{a}=\frac{\Delta\vec{v}}{\Delta t}
\]

Với mô hình số đơn giản:

\[
\vec{v}_{new}=\vec{v}_{old}+\vec{a}\Delta t
\]

\[
\vec{p}_{new}=\vec{p}_{old}+\vec{v}_{new}\Delta t
\]

Đây là một kiểu cập nhật số theo từng bước, nên kết quả có **sai số xấp xỉ** và phụ thuộc timestep khi chuyển động có gia tốc. Trong hệ physics của Unity, nên để solver xử lý chuyển động vật lý theo các API vật lý thay vì tự tích phân rồi ghi Transform trùng lặp.

### Ví dụ đơn giản tăng tốc về vận tốc mong muốn

```csharp
using UnityEngine;

public sealed class AcceleratedMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float maxSpeed = 6f;
    [SerializeField, Min(0f)] private float acceleration = 12f;

    private Vector2 input;
    private Vector3 velocity;

    public void SetMoveInput(Vector2 value)
    {
        input = Vector2.ClampMagnitude(value, 1f);
    }

    private void Update()
    {
        Vector3 desiredVelocity = new Vector3(
            input.x, 0f, input.y) * maxSpeed;

        velocity = Vector3.MoveTowards(
            velocity,
            desiredVelocity,
            acceleration * Time.deltaTime);

        transform.position += velocity * Time.deltaTime;
    }
}
```

Ở đây, `acceleration` có đơn vị **world unit/giây²**. `MoveTowards` trên **vector vận tốc** chỉ thay đổi độ lớn chênh lệch vận tốc tối đa mỗi bước; khi không có input, `desiredVelocity = 0` và đối tượng giảm tốc về zero.

**Không nhầm hai cách dùng:** `MoveTowards(positionA, positionB, maxDistanceDelta)` hoạt động trong **không gian vị trí**; còn `MoveTowards(velocityNow, velocityWanted, maxVelocityDelta)` hoạt động trong **không gian vận tốc**. Kiểu dữ liệu cùng là `Vector3` nhưng đơn vị của đối số thứ ba khác nhau.

Đoạn mã trên là movement không dựa physics. Nếu đòi hỏi va chạm, lực đẩy, slope hoặc chuyển động rigidbody, cần dùng cơ chế tương ứng và kiểm thử ở `FixedUpdate`.

## 13. Dot product và cross product: biết thêm hướng trước/sau và vuông góc

Dù bài chủ yếu về hướng, khoảng cách và vận tốc, hai phép toán vector sau giúp mở rộng gameplay rất nhanh.

### `Vector3.Dot`: đối tượng có nằm phía trước không?

Với hai vector đơn vị `â`, `b̂`:

\[
\vec{a}\cdot\vec{b}=\cos(\theta)
\]

Giá trị:

- **Gần 1**: cùng hướng.
- **Gần 0**: vuông góc.
- **Gần -1**: ngược hướng.

Ví dụ kiểm tra mục tiêu có ở **nửa không gian phía trước** đối tượng không:

```csharp
Vector3 toTarget =
    target.position - transform.position;

toTarget.y = 0f;

if (toTarget.sqrMagnitude > 0.000001f)
{
    float facing = Vector3.Dot(
        transform.forward.normalized,
        toTarget.normalized);

    bool roughlyInFront = facing > 0f;
}
```

Nếu `transform.forward` có thành phần Y do đối tượng nghiêng, phép Dot trên đang so hướng 3D của forward với hướng target ngang. Với một trò chơi mặt đất, để so sánh **hướng trên XZ**, hãy chiếu cả hai vector về XZ rồi chuẩn hóa, xử lý zero nếu cần. Đừng chỉ tính khoảng cách rồi kết luận mục tiêu ở phía trước.

### `Vector3.Cross`: tạo hướng vuông góc

Trong game 3D mặt đất:

```csharp
Vector3 forward = Vector3.forward;
Vector3 right = Vector3.Cross(Vector3.up, forward);
// right = (1, 0, 0)
```

`Cross` trả về vector vuông góc với hai vector đầu vào theo quy tắc bàn tay phải của phép toán tích có hướng. Độ lớn kết quả còn phụ thuộc góc giữa hai vector và độ lớn từng vector; không nên giả định kết quả luôn có độ dài 1. Trong ví dụ camera-relative, ta normalize kết quả trước khi dùng làm basis.

## 14. Những lỗi số học và kiến trúc thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chaser chạy xa target | Dùng `current - target` thay vì `target - current` | Kiểm tra chiều phép trừ |
| Enemy chạy nhanh khi xa và chậm khi gần | Dùng `toTarget * speed` mà không normalize | Tách hướng và khoảng cách |
| Nhân vật chạy nhanh hơn khi giữ W+D | Vector chéo có độ lớn √2 | Clamp/normalize input theo nhu cầu |
| Không thấy movement hoặc vector xuất hiện NaN | Chia cho 0, input null, direction gần zero | Kiểm tra `sqrMagnitude`/`deltaTime` trước khi chia |
| Chaser rung quanh mục tiêu | Bước đi dài hơn khoảng còn lại | `MoveTowards` hoặc giới hạn `Mathf.Min` |
| Vật dịch chuyển nhanh ở FPS cao | Quên `Time.deltaTime` | Vận tốc × thời gian trong Update |
| Physics va chạm sai hoặc rung | Ghi Transform trực tiếp lên Rigidbody động | Dùng cơ chế movement physics phù hợp |
| Kẻ địch bay lên khi đuổi player | Lấy hướng 3D đầy đủ trong game chỉ đi XZ | Loại thành phần Y hoặc chiếu lên mặt phẳng |
| Mục tiêu ở gần theo XZ nhưng không theo 3D | Kiểm tra sai tiêu chí khoảng cách | Chọn distance 3D hay horizontal có chủ đích |
| Object di chuyển sai khi có parent | Trộn `position` và `localPosition` | Tính toán trong cùng một không gian |
| Di chuyển theo camera bị nghiêng xuống sàn | Dùng camera.forward có Y | `ProjectOnPlane` theo mặt phẳng đi bộ |
| Analog stick lệch nhẹ làm player tự đi | Chưa đặt deadzone | Cấu hình input processor/correction |
| Nhấn nút analog rất nhẹ vẫn chạy max speed | Luôn `normalized` input | `ClampMagnitude` để giữ cường độ |
| Thời gian đuổi dự kiến khác thực tế | Target cũng di chuyển, có acceleration, vật cản hoặc frame spikes | Phân biệt mô hình lý tưởng với simulation thực tế |
| Dùng `Lerp(current, target, speed * dt)` rồi mong tốc độ không đổi | Nội suy theo tỷ lệ khoảng còn lại | Dùng `MoveTowards` cho chuyển động đều |
| `sqrMagnitude < 2` tưởng là bán kính 2 | So bình phương với ngưỡng chưa bình phương | So `sqrMagnitude < radius * radius` |
| Code không đọc được input sau khi đổi scene | Adapter/PlayerInput bị disable hoặc tham chiếu cũ | Quản lý lifecycle input và gán lại target/scene |
| Log liên tục làm frame time tăng | Debug mỗi Update và đo trên Development Build | Giảm tần suất log, dùng Profiler và Gizmos |

### Kỹ thuật gỡ lỗi bằng số liệu

Với các phép tính chuyển động, log nên nêu **cả đơn vị và ý nghĩa**:

```csharp
Vector3 delta = target.position - transform.position;

Debug.Log(
    "distance=" + delta.magnitude +
    " units | direction=" + delta.normalized +
    " | speed=" + moveSpeed + " units/s");
```

Không nên in mỗi frame trong player thực tế. Dùng `Debug.DrawRay` hoặc `Gizmos.DrawLine` để xem hướng trong Scene view:

```csharp
Vector3 direction = delta.sqrMagnitude > 0.000001f
    ? delta.normalized
    : Vector3.zero;

Debug.DrawRay(transform.position, direction * 3f,
              Color.green);
```

Đây là hình debug giúp xác nhận vector có đúng chiều hay không, không phải đường điều hướng thực tế nếu có vật cản.

## 15. Ma trận kiểm thử hướng, khoảng cách và vận tốc

Tạo scene `VectorLab` và dùng các ví dụ ở trên. Kiểm tra từng ca theo dữ liệu chính xác, rồi đo thêm trên player build nếu dự án có thiết bị đích.

| Mã | Dữ kiện | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| VM-01 | A=(2,1,3), B=(8,1,11) | `B-A` | `(6,0,8)` |
| VM-02 | VM-01 | `Vector3.Distance(A,B)` | **10 unit** |
| VM-03 | VM-01 | `(B-A).normalized` | `(0.6,0,0.8)`, magnitude ≈ 1 |
| VM-04 | Direction VM-03, speed=5 | `velocity=direction*speed` | `(3,0,4)` unit/giây |
| VM-05 | Velocity VM-04, dt=0.02 | `displacement=velocity*dt` | `(0.06,0,0.08)` unit |
| VM-06 | Velocity VM-04, dt=0.016 | Tính bước đi | `(0.048,0,0.064)`, dài 0.08 unit |
| VM-07 | Offset=(3,4,0) | Đo 3D và ngang XZ | 3D=5; ngang=3 |
| VM-08 | Input=(1,1) | Clamp về độ dài tối đa 1 | Mỗi thành phần ≈ 0.7071, magnitude=1 |
| VM-09 | Input=(0.2,0) | Clamp về 1 | Vẫn độ dài 0.2 |
| VM-10 | Offset=Vector3.zero | Tính hướng có guard | Không chia cho 0, không LookRotation với zero |
| VM-11 | Chaser distance=10, stop=1.5, speed=5 | Chạy target đứng yên | Đi 8.5 unit, thời gian lý tưởng 1.7 giây |
| VM-12 | Bán kính=2 | So `sqrMagnitude <= 4` | Chỉ đúng khi khoảng cách ≤ 2 |
| VM-13 | Target khác độ cao nhưng cùng XZ | Chaser planar | Không đổi Y; xem distance horizontal |
| VM-14 | Camera nhìn nghiêng xuống | Dùng ProjectOnPlane | Input tiến không tự tạo vận tốc Y |
| VM-15 | Transform update ở hai FPS khác nhau | Vận tốc × deltaTime | Quãng đường/giây gần tương đương trong mô hình lý tưởng |
| VM-16 | Kẻ địch có Rigidbody động | Thử di chuyển qua Transform | Ghi nhận vấn đề, chuyển sang physics movement thích hợp |
| VM-17 | Tốc độ=0 hoặc target null | Chạy Chaser | Không crash, đứng yên |
| VM-18 | Dữ liệu input đổi sang gamepad | Đọc Vector2 từ adapter | Motor giữ cùng quy tắc vector |

Kết quả mang dấu `≈` phụ thuộc sai số số thực dấu chấm động. Khi viết automated tests, nên dùng **tolerance** nhỏ theo đơn vị của dự án thay vì so sánh byte tuyệt đối của hai số float tính từ phép căn.

### Kiểm thử trên thiết bị đích

Dù phép cộng vector là toán đơn giản, game thực tế còn có:

- **Input**: gamepad deadzone, bàn phím, touch cung cấp vector khác nhau.
- **Physics**: khác biệt do timestep, collider, rigidbody và interpolation.
- **Rendering/Camera**: giật khi cập nhật vị trí và camera không đồng bộ.
- **Performance**: nhiều enemy với `Update`, truy đuổi, tránh vật cản, pathfinding hoặc animation có thể tạo CPU spike.
- **Dữ liệu prefab/scene**: scale của parent, rotation và vị trí spawn ảnh hưởng đến ý nghĩa tọa độ.

Dùng Unity Profiler khi cần và thử trong player build. Tránh suy rằng phép tính đúng trong một frame Editor đồng nghĩa cả game sẽ chạy ổn ở mọi mức FPS.

## 16. Bài tập thực hành: tính tay, viết code và tự đối chiếu

**Đề bài:** trong scene 3D `VectorLab`, coi 1 world unit là 1 mét để dễ tính. Đặt player tại **P=(2,1,3)**, target đứng yên tại **T=(8,1,11)**. Player được phép chạy trên XZ với `moveSpeed=5` mét/giây; mục tiêu dừng cách player **1,5 mét theo khoảng cách ngang**. Frame kiểm tra đầu tiên có `deltaTime=0.02` giây.

### Phần A — tính tay

1. Tính độ dời từ P tới T.
2. Tính khoảng cách 3D và khoảng cách ngang XZ.
3. Chuẩn hóa độ dời để lấy unit direction.
4. Tính vector vận tốc khi tốc độ là 5 mét/giây.
5. Tính độ dời sau một frame `dt=0.02` và vị trí mới nếu chưa đạt vùng dừng.
6. Tính tổng quãng đường cần đi để tới ranh giới `stopDistance=1.5` và thời gian lý tưởng nếu target đứng yên.
7. Nếu target được nâng lên T'=(8,5,11), khoảng cách 3D và ngang XZ khác nhau thế nào?
8. Nếu input keyboard là (1,1), vector trên XZ nên được xử lý ra sao để không chạy nhanh hơn?

### Phần B — triển khai trong Unity

1. Tạo `Player` và `Target` đúng tọa độ; player không cần có Rigidbody cho bước học vector này.
2. Gắn `PlanarChaser` lên Player, gán Target, tốc độ 5 và bán kính dừng 1,5.
3. Chạy Play Mode, quan sát hướng bằng Gizmos và vị trí cuối; kiểm tra khoảng cách ngang gần 1,5.
4. Chuyển Target lên Y=5, kiểm tra Player không tự tăng Y.
5. Tạo một GameObject `InputMover` gắn `PlanarInputMover`. Từ một script input adapter, gọi `SetMoveInput` với Vector2 của WASD hoặc gamepad, quan sát di chuyển chéo.
6. Nếu làm game theo camera, thay motor bằng `CameraRelativeMover`, gán camera và so sánh hướng khi camera quay.
7. Thử tốc độ 0, Target null, vị trí trùng nhau và FPS khác nhau. Ghi nhận log/tolerance.
8. Với một prefab có Rigidbody động, không sao chép code Transform movement như một cách điều khiển physics production; mô tả API vật lý sẽ dùng thay thế và vì sao.

### Tự đối chiếu phần A

**1. Độ dời P→T**

\[
T-P=(8-2,1-1,11-3)=(6,0,8)
\]

**2. Khoảng cách**

\[
\sqrt{6^2+0^2+8^2}=10\text{ m}
\]

Vì hai điểm cùng Y, khoảng cách 3D và ngang XZ đều bằng **10 m**.

**3. Hướng đơn vị**

\[
(6,0,8)/10=(0.6,0,0.8)
\]

**4. Vận tốc**

\[
(0.6,0,0.8)\times5=(3,0,4)\text{ m/s}
\]

**5. Độ dời một frame**

\[
(3,0,4)\times0.02=(0.06,0,0.08)\text{ m}
\]

Vị trí mới:

\[
P_1=(2.06,1,3.08)
\]

**6. Quãng đường và thời gian tới vùng dừng**

\[
s=10-1.5=8.5\text{ m},\quad t=s/5=1.7\text{ s}
\]

Tính này giả định vận tốc không đổi, target đứng yên, không có va chạm và code giới hạn bước cuối đúng bán kính dừng.

**7. Target T' cao hơn**

\[
T'-P=(6,4,8)
\]

Khoảng cách 3D:

\[
\sqrt{6^2+4^2+8^2}=\sqrt{116}\approx10.7703\text{ m}
\]

Khoảng cách ngang XZ vẫn bằng **10 m**.

**8. Input chéo**

Vector `(1,1)` có độ dài `√2≈1.4142`. Sau normalize/clamp tối đa 1, thu được khoảng `(0.7071,0.7071)`; tốc độ tổng thể không vượt `moveSpeed`.

## 17. Ghi nhớ

Một luồng tính toán chuyển động đúng thường có dạng:

```text
Điểm hiện tại + điểm mục tiêu
              ↓
   Độ dời = target - current
              ↓
   Khoảng cách = độ dài độ dời
              ↓
   Hướng = độ dời đã chuẩn hóa
              ↓
   Vận tốc = hướng × tốc độ
              ↓
   Bước đi = vận tốc × deltaTime
              ↓
   Vị trí mới = vị trí cũ + bước đi
              ↓
   Giới hạn bước / va chạm / physics nếu cần
```

Trước khi sử dụng `Vector2` hoặc `Vector3`, hãy trả lời bốn câu hỏi: **“Vector này là vị trí, độ dời, hướng hay vận tốc? Nó thuộc world hay local space? Đơn vị là gì? Nó có đang nằm trên mặt phẳng phù hợp không?”**

Khi cần di chuyển tới mục tiêu, hãy phân biệt **tốc độ cố định** với nội suy tiến dần; khi xử lý input, tránh tăng tốc đường chéo; khi dùng Rigidbody, tôn trọng vòng lặp vật lý; khi kiểm thử, đo cả khoảng cách, vận tốc và thời gian thay vì chỉ quan sát bằng mắt. Đây là nền tảng để bạn phát triển chuyển động player, kẻ địch, camera, projectile và cơ chế va chạm ổn định trong **GAME_UNITY**.
