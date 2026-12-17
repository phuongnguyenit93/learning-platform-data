# Áp dụng dot product và cross product trong nhận biết hướng

> **Chương:** Toán chuyển động  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **dot product** (tích vô hướng) và **cross product** (tích có hướng) bằng công thức và hình dung hình học.
2. Dùng `Vector3.Dot` hoặc `Vector2.Dot` để xác định mục tiêu **ở phía trước, phía sau**, kiểm tra góc nhìn và mức độ cùng hướng.
3. Dùng `Vector3.Cross` hoặc công thức cross 2D để phân biệt **trái/phải** theo trục quy ước và tạo phương vuông góc với hướng chuyển động.
4. Phân biệt vector **vị trí**, **hướng**, **độ dài**, vector chuẩn hóa, **local/world space**, cũng như mặt phẳng **XZ trong 3D** và **XY trong 2D**.
5. Viết component C# kiểm tra hướng tương đối giữa hai GameObject; giải thích được cách xử lý khi vector bằng 0, mục tiêu ở phía sau, trùng vị trí hoặc vượt phạm vi.
6. Ứng dụng vào tầm nhìn AI, lựa chọn animation trái/phải, định hướng camera, di chuyển và kiểm thử tình huống thực tế trong Unity Editor/bản build.

## 1. Bài toán: mục tiêu đang ở hướng nào so với nhân vật?

Giả sử một lính gác trong trò chơi 3D đang nhìn về phía trước. Khi người chơi di chuyển, hệ AI cần trả lời:

- Người chơi ở **trước hay sau** lính gác?
- Người chơi lệch về **bên trái hay bên phải** so với hướng đang nhìn?
- Người chơi có nằm trong **góc nhìn 90°** và ở gần trong phạm vi phát hiện không?
- Nếu cần xoay về phía người chơi, nên chọn hướng rẽ nào?

Chỉ lấy khoảng cách `Vector3.Distance(guard.position, player.position)` không đủ: hai vị trí cách lính gác cùng 5 đơn vị có thể nằm ở hai hướng hoàn toàn khác nhau. So sánh riêng `target.position.x > transform.position.x` cũng không đáng tin khi lính gác quay hoặc khi camera thay đổi góc nhìn.

Giải pháp là chuyển từ tọa độ tuyệt đối sang **hướng tương đối**:

1. Lấy vector từ nhân vật tới mục tiêu: `toTarget = target.position - transform.position`.
2. Lấy vector chỉ hướng nhân vật đang nhìn, ví dụ `transform.forward` trong 3D hoặc `transform.up` với sprite 2D được quy ước nhìn theo trục Y dương.
3. Đưa hai vector về cùng hệ tọa độ/mặt phẳng thích hợp, sau đó chuẩn hóa nếu cần so sánh góc.
4. Dùng **dot** để xét trước–sau/góc và **cross** để xét phía trái–phải.

```mermaid
flowchart TD
    A[Vị trí nhân vật và mục tiêu]
    A --> B[toTarget = target - character]
    B --> C[Quy ước mặt phẳng XZ hoặc XY]
    C --> D[Kiểm tra độ dài khác 0]
    D --> E[Chuẩn hóa vector]
    E --> F[Dot: phía trước, phía sau, FOV]
    E --> G[Cross: phía trái, phía phải]
    F --> H[AI, animation, điều khiển]
    G --> H
```

**Điều cần nhớ:** dot/cross là công cụ **hình học**, không phải phép kiểm tra vật cản. Một mục tiêu có thể ở trước mặt nhưng bị tường che. Muốn xác định thực sự *nhìn thấy* mục tiêu, hệ thống phát hiện còn phải xét khoảng cách, vật cản, các layer và các quy tắc gameplay phù hợp.

## 2. Nhắc lại vector và hệ tọa độ trong Unity

### Vị trí khác hướng

`transform.position` là **điểm trong không gian world**, còn `transform.forward`, `transform.right`, `transform.up` là **vector hướng** tương ứng với các trục định hướng của Transform. Hai điểm có thể trừ nhau để tạo vector chỉ hướng và độ lệch:

```csharp
Vector3 from = transform.position;
Vector3 to = target.position;
Vector3 offset = to - from;

float distance = offset.magnitude;
Vector3 direction = offset.normalized; // Chỉ có ý nghĩa nếu offset khác 0.
```

Nếu `from = (2, 0, 1)` và `to = (5, 0, 5)`, thì `offset = (3, 0, 4)`, độ dài bằng **5**, hướng chuẩn hóa là `(0.6, 0, 0.8)`.

**Chuẩn hóa** một vector khác 0 nghĩa là chia cho độ dài của nó:

\[
\hat{\mathbf{v}} = \frac{\mathbf{v}}{\lVert\mathbf{v}\rVert},\qquad \lVert\hat{\mathbf{v}}\rVert=1.
\]

Khi chỉ quan tâm hướng, dùng vector đơn vị giúp loại bỏ ảnh hưởng của khoảng cách. Tránh dùng hướng chuẩn hóa để suy ra vị trí mục tiêu: `(0.6,0,0.8)` chỉ mô tả **hướng** từ nhân vật, không cho biết mục tiêu cách bao xa.

### Local space và world space

| Giá trị | Ý nghĩa | Ví dụ dùng đúng |
| --- | --- | --- |
| `transform.position` | Vị trí world. | So với `target.position` để tạo `toTarget`. |
| `transform.localPosition` | Vị trí tương đối với Transform cha. | Đặt điểm gắn vũ khí trên nhân vật. |
| `transform.forward` | Hướng trục Z dương của đối tượng trong world space. | Hướng nhìn thường dùng của nhân vật/camera 3D. |
| `transform.right` | Hướng trục X dương của đối tượng trong world space. | Xét mục tiêu lệch phải/trái trong hệ trục nhân vật. |
| `transform.up` | Hướng trục Y dương của đối tượng trong world space. | Hướng nhìn của nhiều sprite 2D được dựng theo Y dương. |

Vì `target.position - transform.position` là vector **world space**, nên hướng dùng để so sánh cũng phải ở world space. Nếu lấy `localPosition` của mục tiêu rồi so trực tiếp với `transform.forward`, kết quả thường sai khi hai đối tượng có parent khác nhau.

Trong Unity 3D, quy ước ví dụ này là **X sang phải, Y hướng lên, Z hướng về phía trước**; nhân vật di chuyển trên mặt đất **XZ**. Với trò chơi 2D top-down hoặc side-scroller, đối tượng thường nằm trên **XY** và hướng phải được chọn theo sprite (có thể là `transform.up`, `transform.right` hoặc hướng riêng từ animation). Không có quy tắc rằng mọi prefab trong mọi dự án đều phải nhìn theo `transform.forward`.

## 3. Dot product: đo mức độ cùng hướng

Tích vô hướng của hai vector \(\mathbf{a}\) và \(\mathbf{b}\):

\[
\mathbf{a}\cdot\mathbf{b}
=a_xb_x+a_yb_y+a_zb_z
=\lVert\mathbf{a}\rVert\lVert\mathbf{b}\rVert\cos\theta.
\]

Với **hai vector đã chuẩn hóa**, tích vô hướng chính là \(\cos\theta\), nằm gần khoảng **-1 đến 1**:

| Góc giữa hai hướng | Dot (xấp xỉ) | Ý nghĩa |
| ---: | ---: | --- |
| 0° | `1` | Cùng hướng hoàn toàn. |
| 45° | `0.7071` | Lệch 45°, vẫn ở nửa phía trước. |
| 90° | `0` | Vuông góc, mục tiêu nằm sang ngang. |
| 135° | `-0.7071` | Mục tiêu chủ yếu ở nửa phía sau. |
| 180° | `-1` | Ngược hướng hoàn toàn. |

Trong Unity:

```csharp
Vector3 forward = transform.forward.normalized;
Vector3 toTarget = (target.position - transform.position).normalized;
float dot = Vector3.Dot(forward, toTarget);

bool isInFront = dot > 0f;
bool isBehind = dot < 0f;
```

Đây là đoạn minh họa **bên trong một `MonoBehaviour` có tham chiếu `target`**; cần kiểm tra `target != null` và vector chênh lệch **khác 0** trước khi kết luận. Trong Unity, `normalized` của vector 0 không cho một hướng có ý nghĩa: dot khi đó không thể xác định mục tiêu ở trước hay sau.

### Điều kiện trước, sau và ranh giới bên hông

Khi hai vector hướng khác 0 và được chọn nhất quán:

- `dot > 0`: góc giữa hai vector nhỏ hơn 90°; mục tiêu nằm **trong nửa không gian phía trước**.
- `dot < 0`: góc lớn hơn 90°; mục tiêu nằm **trong nửa không gian phía sau**.
- `dot ≈ 0`: mục tiêu nằm **gần hướng vuông góc**; cần ngưỡng sai số nếu trò chơi muốn phân loại ổn định.

Chú ý `dot > 0` **không** có nghĩa mục tiêu nằm trong nón nhìn hẹp của AI. Ví dụ mục tiêu lệch 80° vẫn có dot dương, nhưng sẽ nằm ngoài góc nhìn 90° tổng (chỉ ±45° quanh hướng nhìn).

### Dot có cần chuẩn hóa để xét trước–sau?

Nếu chỉ xét **dấu** của dot, độ dài dương của hai vector khác 0 không đổi dấu kết quả. Nhưng muốn so với một ngưỡng theo góc như `0.7`, **phải chuẩn hóa** hoặc tính theo độ dài thích hợp. Ví dụ vector `a = (0, 0, 2)`, `b = (0, 0, 3)` cho dot bằng **6**, không phải 1, dù chúng cùng hướng.

## 4. Dùng dot để kiểm tra góc nhìn (Field of View)

Một lính gác có **góc nhìn tổng 90°** sẽ nhìn được các hướng lệch không quá **45°** về hai phía so với hướng nhìn, *nếu không có vật cản và mục tiêu trong phạm vi*. Điều kiện chỉ xét góc:

\[
\hat{\mathbf{f}}\cdot\hat{\mathbf{t}}
\geq \cos\left(\frac{\mathrm{FOV}}{2}\right).
\]

Trong đó \(\hat{\mathbf{f}}\) là hướng nhìn đơn vị, \(\hat{\mathbf{t}}\) là hướng từ nhân vật tới mục tiêu đơn vị. Góc dùng trong `Mathf.Cos` phải tính theo **radian**:

```csharp
float totalFovDegrees = 90f;
float threshold = Mathf.Cos(totalFovDegrees * 0.5f * Mathf.Deg2Rad);

bool insideAngle = Vector3.Dot(forward, toTargetDirection) >= threshold;
```

Ở FOV = 90°, `threshold ≈ 0.7071`. Mục tiêu thẳng phía trước có dot = 1 nên đạt; mục tiêu lệch 60° có dot = 0.5 nên không đạt. **Đừng dùng `cos(90°)` làm ngưỡng cho một FOV tổng 90°**: đó sẽ tương ứng với nửa góc 90° và chấp nhận mục tiêu hai bên quá rộng.

### Kết hợp khoảng cách và góc

Tầm nhìn thường có hai điều kiện độc lập:

```csharp
Vector3 offset = target.position - transform.position;

bool withinRange = offset.sqrMagnitude <= maxRange * maxRange;
bool withinAngle = Vector3.Dot(forward, offset.normalized) >= threshold;

bool candidateVisible = withinRange && withinAngle;
```

Ví dụ chỉ minh họa phép kiểm tra: `maxRange`, `forward` và `threshold` đã được định nghĩa, `offset` phải khác 0. `sqrMagnitude` giúp so sánh khoảng cách bình phương mà không cần căn bậc hai. Nếu dùng phạm vi 5 đơn vị, ngưỡng bình phương là 25. Với bản đồ có tường, cần kiểm tra **line of sight** bằng raycast thích hợp trước khi tuyên bố mục tiêu thật sự nhìn thấy được.

**Góc và phạm vi là hai khái niệm khác nhau:** một người chơi thẳng trước mặt cách 20 đơn vị có thể đạt dot = 1 nhưng nằm ngoài range 8; một người chơi ở cách 3 đơn vị nhưng lệch 100° có thể đạt phạm vi mà không đạt FOV.

## 5. Cross product: tìm phương vuông góc và dấu trái–phải

Tích có hướng của hai vector 3D là một **vector vuông góc với cả hai**:

\[
\mathbf{a}\times\mathbf{b}
=\begin{pmatrix}
a_yb_z-a_zb_y\\
a_zb_x-a_xb_z\\
a_xb_y-a_yb_x
\end{pmatrix}.
\]

Độ lớn của nó bằng:

\[
\lVert\mathbf{a}\times\mathbf{b}\rVert
=\lVert\mathbf{a}\rVert\lVert\mathbf{b}\rVert\sin\theta.
\]

Với vector đơn vị, cross có độ lớn bằng `sin(θ)`. Khác với dot trả về **một số**, `Vector3.Cross(a, b)` trả về **một Vector3** có hướng xác định bởi **thứ tự toán hạng**. Đổi thứ tự sẽ đổi dấu:

\[
\mathbf{a}\times\mathbf{b}=-(\mathbf{b}\times\mathbf{a}).
\]

### Dùng thành phần Y trong mặt đất XZ

Giả sử nhân vật đứng thẳng trên mặt phẳng XZ, `forward = (0, 0, 1)` và `Vector3.up = (0, 1, 0)`:

| Hướng mục tiêu (đã chuẩn hóa) | `Dot(forward, targetDir)` | `Cross(forward, targetDir).y` | Cách hiểu |
| --- | ---: | ---: | --- |
| `(0,0,1)` | `1` | `0` | Thẳng trước. |
| `(0.7071,0,0.7071)` | `≈ 0.7071` | `≈ +0.7071` | Trước **bên phải**. |
| `(1,0,0)` | `0` | `+1` | Ngang bên phải. |
| `(-0.7071,0,0.7071)` | `≈ 0.7071` | `≈ -0.7071` | Trước **bên trái**. |
| `(-1,0,0)` | `0` | `-1` | Ngang bên trái. |
| `(0,0,-1)` | `-1` | `0` | Thẳng sau. |

Ví dụ C#:

```csharp
Vector3 forward = Vector3.forward;
Vector3 towardRight = Vector3.right;

float side = Vector3.Cross(forward, towardRight).y;
Debug.Log(side); // +1: bên phải theo quy ước XZ/Y-up của ví dụ.
```

**Quy ước dấu phải được viết rõ**. Trên mặt đất XZ với trục Y hướng lên, `Cross(forward, toTarget).y > 0` nghĩa là mục tiêu nằm bên phải hướng nhìn; `< 0` nghĩa là bên trái. Nếu bạn đổi thành `Cross(toTarget, forward)` thì **mọi dấu đổi ngược**. Nếu dùng mặt phẳng XY trong 2D hoặc trục tham chiếu khác, không thể bê nguyên quy tắc dấu thành phần Y sang.

### Cross giúp tạo vector sang phải

Trong mặt phẳng XZ, nếu đã có hướng nhìn nằm ngang và vector Up, một vector sang phải có thể được tạo bằng:

```csharp
Vector3 flatForward = Vector3.ProjectOnPlane(transform.forward, Vector3.up);

if (flatForward.sqrMagnitude > 0.000001f)
{
    flatForward.Normalize();
    Vector3 right = Vector3.Cross(Vector3.up, flatForward);

    // right vuông góc với flatForward trên mặt đất XZ.
    // Có thể dùng right để định hướng chuyển ngang hoặc đo độ lệch.
}
```

Với `flatForward = Vector3.forward`, kết quả `right = Vector3.right`. Một cách kiểm tra phía khác là `Vector3.Dot(right, toTargetDirection) > 0`, cũng cho biết mục tiêu ở bên phải. Cross đặc biệt trực quan khi muốn tìm **trục vuông góc** hoặc xác định **chiều quay** quanh trục Up.

### Khi cross bằng 0 thì sao?

Hai vector **cùng hướng hoặc ngược hướng** có thể có cross bằng 0 vì `sin(0°) = sin(180°) = 0`. Chỉ dùng cross không phân biệt được trước và sau; hãy kết hợp dot. Khi mục tiêu gần thẳng sau, tín hiệu rẽ trái/phải có thể không ổn định do nhiễu nhỏ; AI cần quy tắc xử lý trường hợp đối diện 180°, chẳng hạn giữ chiều quay trước đó hoặc chọn một bên theo thiết kế.

## 6. Hai phép toán bổ sung cho nhau như thế nào?

`Dot` và `Cross` là hai phép đo khác nhau của quan hệ giữa hướng nhìn và hướng mục tiêu:

```mermaid
flowchart TD
    A[Hai vector hướng đã chuẩn hóa]
    A --> D[Dot: cos góc]
    A --> C[Cross: trục vuông góc và sin góc]
    D --> F[Trước / sau, nằm trong FOV?]
    C --> S[Trái / phải, hướng quay?]
    F --> R[Quyết định AI/animation]
    S --> R
```

| Tình huống | Dot cho biết | Cross trên mặt phẳng XZ cho biết |
| --- | --- | --- |
| Mục tiêu trước bên phải | Dương. | Thành phần Y dương. |
| Mục tiêu trước bên trái | Dương. | Thành phần Y âm. |
| Mục tiêu sau bên phải | Âm. | Thành phần Y dương. |
| Mục tiêu sau bên trái | Âm. | Thành phần Y âm. |
| Mục tiêu thẳng trước | Gần `1`. | Gần `0`. |
| Mục tiêu thẳng sau | Gần `-1`. | Gần `0`, không có bên rẽ tự nhiên. |

Khi cần số đo **góc có dấu** quanh trục Up, Unity còn cung cấp `Vector3.SignedAngle(from, to, axis)`; dấu phụ thuộc trục được truyền vào. Với hai vector đơn vị nằm ngang:

```csharp
float signedAngle = Vector3.SignedAngle(
    flatForward, flatToTarget, Vector3.up);

// Tương đương về ý tưởng với Atan2(sin góc có dấu, cos góc).
float radians = Mathf.Atan2(
    Vector3.Cross(flatForward, flatToTarget).y,
    Vector3.Dot(flatForward, flatToTarget));
float degrees = radians * Mathf.Rad2Deg;
```

Trong đoạn trên, `flatForward` và `flatToTarget` đã được chuẩn hóa và khác 0. Công thức `Atan2` giúp hiểu vì sao dot **một mình** không thể phân biệt hai góc `+45°` và `-45°`: chúng có cùng `cos`, trong khi thành phần cross có dấu ngược nhau.

## 7. Ví dụ hoàn chỉnh 3D: component kiểm tra góc nhìn và phía mục tiêu

Tạo file **`TargetDirectionSensor3D.cs`**, gắn lên lính gác/NPC trong một scene 3D. Component đọc `target` và tính toán hướng trên mặt đất **XZ**, nghĩa là **bỏ qua khác biệt độ cao Y**. Kết quả được công bố qua property để script AI hoặc Debug UI sử dụng.

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public sealed class TargetDirectionSensor3D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Range(1f, 360f)] private float fieldOfView = 90f;
    [SerializeField, Min(0f)] private float detectionRange = 8f;
    [SerializeField, Range(0f, 0.2f)] private float sideDeadZone = 0.02f;

    public bool HasDirection { get; private set; }
    public bool WithinRange { get; private set; }
    public bool InFieldOfView { get; private set; }
    public float ForwardDot { get; private set; }
    public float CrossY { get; private set; }

    private const float EpsilonSquared = 0.000001f;

    private void Update()
    {
        Evaluate();
    }

    public void Evaluate()
    {
        HasDirection = false;
        WithinRange = false;
        InFieldOfView = false;
        ForwardDot = 0f;
        CrossY = 0f;

        if (target == null) return;

        // Chiếu lên mặt phẳng mặt đất XZ; bỏ qua chênh cao Y.
        Vector3 forward = Vector3.ProjectOnPlane(
            transform.forward, Vector3.up);

        Vector3 toTarget = Vector3.ProjectOnPlane(
            target.position - transform.position, Vector3.up);

        float distanceSquared = toTarget.sqrMagnitude;
        WithinRange = distanceSquared <= detectionRange * detectionRange;

        // Không thể gán "trước/trái/phải" cho vector hướng bằng 0.
        if (forward.sqrMagnitude <= EpsilonSquared
            || distanceSquared <= EpsilonSquared)
            return;

        forward.Normalize();
        toTarget.Normalize();
        HasDirection = true;

        ForwardDot = Mathf.Clamp(Vector3.Dot(forward, toTarget), -1f, 1f);
        CrossY = Vector3.Cross(forward, toTarget).y;

        float cosHalfFov = Mathf.Cos(
            fieldOfView * 0.5f * Mathf.Deg2Rad);

        InFieldOfView = WithinRange && ForwardDot >= cosHalfFov;
    }

    [ContextMenu("Log Direction Result")]
    private void LogDirectionResult()
    {
        Evaluate();

        if (target == null)
        {
            Debug.LogWarning("Chưa gán Target.", this);
            return;
        }

        if (!HasDirection)
        {
            Debug.Log("Không xác định hướng (trùng vị trí mặt đất "
                + "hoặc hướng nhìn không có thành phần ngang).", this);
            return;
        }

        string frontBack = ForwardDot > sideDeadZone ? "phía trước"
            : ForwardDot < -sideDeadZone ? "phía sau"
            : "gần ngang";

        string side = CrossY > sideDeadZone ? "bên phải"
            : CrossY < -sideDeadZone ? "bên trái"
            : "gần trục giữa";

        Debug.Log($"Mục tiêu: {frontBack}, {side}; "
            + $"dot={ForwardDot:F3}, crossY={CrossY:F3}, "
            + $"range={WithinRange}, FOV={InFieldOfView}", this);
    }
}
```

### Giải thích các quyết định trong ví dụ

- **Không dùng `target.position.x` đơn lẻ:** hướng được tính theo `transform.forward`, nên khi lính gác quay quanh Y, kết quả trái/phải và trước/sau đổi theo lính gác.
- **Chiếu lên mặt phẳng XZ:** `Vector3.ProjectOnPlane(v, Vector3.up)` bỏ thành phần thẳng đứng. Người chơi đứng trên tầng cao nhưng trùng tọa độ XZ được coi là **trùng vị trí mặt đất** và không có hướng ngang; đây là lựa chọn thiết kế, không phải thuật toán tầm nhìn 3D đầy đủ.
- **Kiểm tra vector 0:** tránh phân loại bừa khi hai đối tượng trùng vị trí trên mặt đất hoặc NPC đang hướng thẳng lên trời.
- **Phạm vi tính theo bình phương:** `distanceSquared` là khoảng cách trên **XZ**, nên detectionRange là bán kính 2D mặt đất, không phải khoảng cách 3D có chênh cao.
- **Dot xác định FOV; Cross xác định bên:** `ForwardDot` được so với cos nửa góc nhìn, còn `CrossY` biểu thị mục tiêu nằm bên phải (+) hay bên trái (-) theo quy ước đã nêu.
- **`sideDeadZone` làm vùng trung tính:** giúp animation hoặc quyết định rẽ không liên tục đổi trái/phải khi mục tiêu rất gần trục giữa. Một mục tiêu đúng 180° ở sau cũng có `CrossY ≈ 0`, nên nhãn “gần trục giữa” **không nhất thiết** nghĩa là ở phía trước.
- **Không log mỗi frame:** `Update()` chỉ tính và lưu kết quả; `ContextMenu` in kết quả khi cần quan sát. Log mỗi frame thường gây nhiễu Console và có thể ảnh hưởng hiệu năng.

### Thiết lập trong Unity Editor

1. Tạo một **3D Scene**, thêm Capsule hoặc mô hình tên `Guard`; xoay nó để **Z dương (`transform.forward`)** là hướng đang nhìn. Đặt `Guard` tại `(0, 0, 0)` và rotation bằng `(0, 0, 0)` để thử các trường hợp số học.
2. Tạo Cube/Sphere tên `PlayerTarget`; đặt `PlayerTarget` ở `(3, 0, 3)`.
3. Gắn `TargetDirectionSensor3D` lên `Guard`, kéo `PlayerTarget` vào trường **Target**, đặt **Field Of View = 90**, **Detection Range = 8**.
4. Nhấn **Play**, mở menu ngữ cảnh của component và chọn **Log Direction Result**; với `(3,0,3)`, kỳ vọng `dot ≈ 0.707`, `crossY ≈ +0.707`, trong phạm vi 8 và ở **ranh giới góc nhìn 45°**.
5. Di chuyển PlayerTarget lần lượt tới `(-3,0,3)`, `(0,0,-3)`, `(8,0,0)` và kiểm tra dấu/giá trị. Nếu xét đúng trên biên 45° có sai số floating point, có thể đặt vị trí lệch vào trong, chẳng hạn `(2,0,3)`, để kiểm chứng rõ hơn.
6. Xoay Guard quanh trục Y và giữ nguyên PlayerTarget; dự đoán kết quả theo **hướng nhìn mới**, không theo tọa độ world X của mục tiêu.

**Quan trọng:** script minh họa **nhận biết hướng**, không tự tạo AI đuổi theo, không kiểm tra vật cản và không phát sự kiện “nhìn thấy” khi trạng thái thay đổi. Khi tích hợp gameplay, script khác có thể đọc `InFieldOfView` rồi thực hiện kiểm tra đường nhìn bằng `Physics.Raycast` với layer mask phù hợp.

## 8. Trường hợp 2D XY: dấu cross phải đổi cách đọc

Với trò chơi 2D sử dụng mặt phẳng **XY**, hai hướng `Vector2` thường có dạng `(x, y)`. `Vector3.Cross` vẫn dùng được nếu chuyển chúng thành vector 3D có `z = 0`; thành phần có dấu là **Z**, không phải Y:

\[
\text{crossZ}=a_xb_y-a_yb_x.
\]

Với `a = (0, 1)` là hướng **lên trên** của sprite và `b = (1, 0)` là mục tiêu bên phải màn hình, `crossZ = -1`. Khi đó dấu **âm** biểu thị chuyển từ hướng lên sang phải theo chiều kim đồng hồ trong mặt phẳng XY. Đây **không mâu thuẫn** với ví dụ 3D: hai ví dụ đang dùng **mặt phẳng và trục vuông góc khác nhau**.

| Hướng nhìn sprite `a` | Hướng mục tiêu `b` | `Vector2.Dot(a,b)` | `crossZ` | Diễn giải trong XY |
| --- | --- | ---: | ---: | --- |
| `(0,1)` | `(0,1)` | `1` | `0` | Trước mặt (phía trên). |
| `(0,1)` | `(1,0)` | `0` | `-1` | Bên phải màn hình. |
| `(0,1)` | `(-1,0)` | `0` | `+1` | Bên trái màn hình. |
| `(0,1)` | `(0,-1)` | `-1` | `0` | Sau lưng (phía dưới). |

### Ví dụ code 2D

Tạo **`TargetDirectionSensor2D.cs`**, gắn vào GameObject sprite được thiết kế **nhìn theo trục local Y dương**:

```csharp
using UnityEngine;

public sealed class TargetDirectionSensor2D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Range(1f, 360f)] private float fieldOfView = 100f;
    [SerializeField, Min(0f)] private float range = 6f;

    public bool HasDirection { get; private set; }
    public float ForwardDot { get; private set; }
    public float CrossZ { get; private set; }
    public bool InFieldOfView { get; private set; }

    private void Update()
    {
        HasDirection = false;
        InFieldOfView = false;
        ForwardDot = 0f;
        CrossZ = 0f;

        if (target == null) return;

        Vector2 facing = transform.up;
        Vector2 offset = target.position - transform.position;

        if (facing.sqrMagnitude <= 0.000001f
            || offset.sqrMagnitude <= 0.000001f)
            return;

        bool inRange = offset.sqrMagnitude <= range * range;
        facing.Normalize();
        Vector2 towardTarget = offset.normalized;

        ForwardDot = Mathf.Clamp(Vector2.Dot(facing, towardTarget), -1f, 1f);
        CrossZ = facing.x * towardTarget.y - facing.y * towardTarget.x;

        float threshold = Mathf.Cos(fieldOfView * 0.5f * Mathf.Deg2Rad);
        InFieldOfView = inRange && ForwardDot >= threshold;
        HasDirection = true;
    }
}
```

Nếu mục tiêu nằm bên **phải** của sprite đang nhìn lên, `CrossZ < 0`; bên **trái** thì `CrossZ > 0`. Nếu sprite của dự án thực tế được vẽ nhìn theo **local X dương**, đổi `transform.up` thành `transform.right` và kiểm tra lại quy ước. Với nhân vật 2D sử dụng **flip sprite** (`SpriteRenderer.flipX`) thay vì quay Transform, `transform.up` không tự phản ánh việc lật hướng; cần lấy **hướng facing gameplay** từ component điều khiển để tính đúng.

## 9. Dot/cross dùng để rẽ và di chuyển như thế nào?

### Chọn hướng rẽ ở AI

Trên mặt đất XZ, muốn NPC rẽ về mục tiêu, có thể xét dấu `Vector3.Cross(flatForward, flatToTarget).y`: dương là rẽ về phía phải, âm là rẽ về phía trái. Nhưng nếu NPC thẳng sau mục tiêu 180°, cross gần 0; một AI chỉ dựa vào cross sẽ tưởng không cần rẽ. Hãy kết hợp với dot:

```csharp
float dot = Vector3.Dot(flatForward, flatToTarget);
float side = Vector3.Cross(flatForward, flatToTarget).y;

if (dot < -0.999f && Mathf.Abs(side) < 0.001f)
{
    // Gần đối diện 180°: chọn hướng rẽ theo quy tắc của AI.
}
else if (side > 0.01f)
{
    // Mục tiêu lệch phải; có thể yêu cầu quay sang phải.
}
else if (side < -0.01f)
{
    // Mục tiêu lệch trái; có thể yêu cầu quay sang trái.
}
```

Đoạn này là **minh họa quyết định**, dùng các vector `flatForward` và `flatToTarget` đã chuẩn hóa/khác 0 trong logic điều khiển. Với nhu cầu xoay mượt về mục tiêu, `Quaternion.LookRotation` kết hợp `Quaternion.RotateTowards` thường dễ quản lý tốc độ quay và tránh vượt góc. Dot/cross giúp **quyết định và đánh giá** hướng; không phải lúc nào cũng cần tự viết toàn bộ phép quay từ đầu.

### Tạo chuyển động ngang (strafe)

Nếu NPC biết hướng `flatForward` của mình, có thể tạo `flatRight = Vector3.Cross(Vector3.up, flatForward)`. Dịch theo `flatRight` hoặc `-flatRight` tạo chuyển ngang mà vẫn giữ hướng nhìn. Tuy nhiên, khi di chuyển đối tượng có `Rigidbody`/`Rigidbody2D` động, phải dùng cách điều khiển tương thích với vật lý và vòng cập nhật phù hợp; không áp dụng liên tục `transform.position += ...` rồi kỳ vọng va chạm mô phỏng đúng.

### Gợi ý cho animation

Hệ animation có thể nhận một giá trị **có dấu** từ cross để chọn trạng thái lệch trái/phải, và dot để phân biệt trước/sau. Ví dụ với camera cố định, animation quay người có thể chia thành `Front`, `FrontLeft`, `FrontRight`, `Back`, v.v. Nên truyền dữ liệu **đã được tính một lần** tới Animator/presenter thay vì để nhiều script độc lập tính dấu theo những quy ước khác nhau.

## 10. Sai số số thực, ngưỡng và trường hợp biên

Tính toán vector dùng số thực dấu phẩy động (`float`), nên kết quả gần 0 hoặc gần `0.7071068` có thể lệch một lượng rất nhỏ do phép chuẩn hóa, ma trận Transform và chuỗi tính toán.

| Trường hợp | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| `target.position == self.position` | Không có hướng mục tiêu để phân loại. | Kiểm tra `sqrMagnitude` trước khi normalize; trả trạng thái “không xác định”. |
| NPC nhìn gần thẳng lên | Hướng `transform.forward` chiếu lên XZ có thể gần 0. | Kiểm tra độ dài sau `ProjectOnPlane`; dùng facing do gameplay quy định nếu cần. |
| Dot gần 0 | Phân loại trước/sau thay đổi liên tục bởi nhiễu. | Dùng ngưỡng nhỏ, vùng trung tính hoặc hysteresis. |
| Cross gần 0 nhưng dot âm | Mục tiêu gần **thẳng sau**, không xác định hướng quay rõ. | Có chính sách chọn rẽ trái/phải; không chỉ xét cross. |
| Mục tiêu ở biên FOV | Sai số có thể khiến điều kiện `>=` thay đổi khi rung rất nhẹ. | Chọn cách xử lý biên/hysteresis theo gameplay; có thể dùng ngưỡng vào/ra khác nhau. |
| Mục tiêu cao thấp khác nhau | Thuật toán phẳng XZ bỏ qua chênh cao. | Nếu cần góc nhìn ba chiều, dùng vector 3D và mô hình tầm nhìn 3D thích hợp. |
| Hai vector chưa chuẩn hóa | Dot có thể lớn hơn 1 hoặc nhỏ hơn -1. | Chuẩn hóa khi so sánh với `cos(FOV/2)`. |
| Trái/phải trong 2D bị đảo | Đã dùng dấu `crossY` của mặt XZ cho mặt XY hoặc đảo thứ tự cross. | Định nghĩa trục và kiểm tra bằng ví dụ vector chuẩn. |

### Không phải mọi kết quả gần 0 đều là 0

Để phân loại hướng, có thể dùng một **vùng trung tính**: `dot > 0.02` là trước, `dot < -0.02` là sau, còn lại là gần ngang; cách này hữu ích cho UI/animation. Tuy nhiên, nếu bài toán cần biết chính xác hình học đối tượng nằm ở nửa không gian nào, **đừng tự động biến một góc hơi nhỏ thành không có hướng**. Ngưỡng là lựa chọn của gameplay và đơn vị đo, không phải hằng số chung đúng cho mọi trò chơi.

Với FOV có cạnh rõ ràng, `dot >= cosHalfFov` kiểm tra đúng điều kiện hình học trong sai số float. Khi muốn AI bớt nhấp nháy giữa thấy/mất, có thể dùng **FOV vào nhỏ hơn FOV thoát** hoặc yêu cầu trạng thái ổn định một khoảng thời gian; đây là quy tắc gameplay bổ sung, không phải bản chất của dot/cross.

## 11. Tầm nhìn thật còn cần kiểm tra vật cản

Mục tiêu nằm trong FOV **chưa chắc** thực sự nhìn thấy. Một guard có thể quay về phía người chơi nhưng giữa họ là tường. Phần phát hiện hoàn chỉnh thường kiểm tra:

1. **Khoảng cách:** người chơi ở trong bán kính/miền phát hiện.
2. **Góc nhìn:** dot vượt ngưỡng cos nửa FOV.
3. **Che khuất:** từ điểm mắt guard tới điểm quan sát trên người chơi có vật cản hay không.
4. **Trạng thái gameplay:** mục tiêu có sống, đang tàng hình, thuộc phe cần phát hiện, bị UI pause hay không.

Ví dụ ý tưởng cho 3D sau khi đã vượt qua dot và range:

```csharp
// origin và targetPoint là các điểm nhìn đã được chọn (ví dụ vị trí mắt).
Vector3 ray = targetPoint - origin;
float rayDistance = ray.magnitude;

bool blocked = rayDistance > 0.0001f
    && Physics.Raycast(
        origin,
        ray / rayDistance,
        rayDistance,
        obstacleLayers,
        QueryTriggerInteraction.Ignore);

bool actuallyVisible = !blocked;
```

Đoạn mã này chỉ là **một đoạn xử lý bên trong hệ thống phát hiện**: `origin`, `targetPoint` và `obstacleLayers` phải được khai báo/cấu hình. `obstacleLayers` nên chỉ chứa những layer **chặn tầm nhìn**; nếu raycast trúng chính collider của mục tiêu nhưng mục tiêu lại nằm trong layer vật cản, điều kiện cần được thiết kế lại để phân biệt vật cản với mục tiêu. Với trò chơi 2D, dùng **`Physics2D.Raycast` và `LayerMask` phù hợp**, không dùng nhầm Physics 3D.

Để giảm chi phí, không nên raycast từ mọi NPC tới mọi mục tiêu ở mọi frame nếu trò chơi có hàng nghìn đối tượng. Có thể lọc sơ bộ bằng range/FOV, chia nhịp kiểm tra và đo bằng Unity Profiler trên thiết bị đích. Đừng kết luận một phép dot/cross nhanh đồng nghĩa **toàn bộ hệ AI tầm nhìn** tự động nhanh.

## 12. Tổ chức mã để dễ kiểm thử và tái sử dụng

Một component sensor có thể **tính toán**, còn AI/animation quyết định **phản ứng**. Kiến trúc này tránh việc script kiểm tra FOV đồng thời quản lý trạng thái đuổi theo, âm thanh báo động, cập nhật HUD và chuyển scene.

| Thành phần | Nên chịu trách nhiệm | Nên tránh |
| --- | --- | --- |
| `TargetDirectionSensor3D` | Tính dot, cross, phạm vi, FOV từ các Transform đang được gán. | Tự phát âm thanh, đổi scene hay quyết định tất cả hành vi AI. |
| `GuardBrain` | Dựa trên kết quả cảm biến và trạng thái gameplay để chọn tuần tra/đuổi. | Tính lại dot/cross theo quy ước khác không nhất quán. |
| `GuardAnimationPresenter` | Chuyển trạng thái và phía mục tiêu sang Animator. | Giữ trạng thái nhìn thấy như một nguồn sự thật thứ hai. |
| `VisibilityOcclusionCheck` | Kiểm tra raycast/layer/vật cản. | Thay thế điều kiện FOV bằng chỉ một kết quả raycast. |

Để unit test phần toán, có thể viết **hàm C# thuần** nhận hai vector đơn vị và trả về các chỉ số dot, cross, sau đó kiểm tra bằng vector cố định. Với phần sử dụng Transform và MonoBehaviour, dùng Play Mode test nhỏ. Cần giữ rõ quy ước **XZ/Y-up** hoặc **XY/Z-out** trong tên hàm, tài liệu và bộ test.

Ví dụ các phép kiểm thử số học đơn giản bằng NUnit (trong test assembly phù hợp Unity Test Framework):

```csharp
using NUnit.Framework;
using UnityEngine;

public class DirectionMathTests
{
    [Test]
    public void RightOfForward_OnXZ_HasPositiveCrossY()
    {
        Vector3 forward = Vector3.forward;
        Vector3 right = Vector3.right;

        Assert.AreEqual(0f, Vector3.Dot(forward, right), 0.0001f);
        Assert.AreEqual(1f, Vector3.Cross(forward, right).y, 0.0001f);
    }

    [Test]
    public void Behind_OnXZ_HasNegativeDotAndZeroCrossY()
    {
        Vector3 forward = Vector3.forward;
        Vector3 behind = Vector3.back;

        Assert.AreEqual(-1f, Vector3.Dot(forward, behind), 0.0001f);
        Assert.AreEqual(0f, Vector3.Cross(forward, behind).y, 0.0001f);
    }

    [Test]
    public void RightOfUp_OnXY_HasNegativeCrossZ()
    {
        Vector3 up = Vector3.up;
        Vector3 right = Vector3.right;

        Assert.AreEqual(-1f, Vector3.Cross(up, right).z, 0.0001f);
    }
}
```

Các test đo **quan hệ toán học** bất biến theo scene. Nếu về sau prefab đổi quy ước hướng nhìn (ví dụ sprite quay theo trục X), cần cập nhật **component chọn vector facing**, nhưng các phép dot/cross và dấu có thể được kiểm tra độc lập.

## 13. Bài thực hành: radar hướng cho lính gác

**Tình huống:** tạo nguyên mẫu AI trong Unity 3D. Lính gác `Guard` ở `(0, 0, 0)`, quay sao cho `transform.forward = (0, 0, 1)`. Đặt `fieldOfView = 90°`, `detectionRange = 6` đơn vị trên **mặt đất XZ**. Người chơi được lần lượt di chuyển qua những vị trí có sẵn. Mục tiêu bài tập là **nhận biết hướng** bằng dot/cross, chưa yêu cầu hệ thống truy đuổi hoặc raycast che khuất hoàn chỉnh.

### Phần A — Dự đoán trước khi chạy

Với `Guard` giữ nguyên hướng nhìn, hãy tính vector từ Guard tới Player, chuẩn hóa, dự đoán dấu dot/cross Y và kết luận có nằm trong **FOV 90° / range 6** hay không:

| Vị trí Player (x,y,z) | Câu hỏi cần trả lời |
| --- | --- |
| `(0,0,4)` | Có thẳng trước không? Dot và cross Y bằng bao nhiêu? |
| `(3,0,3)` | Lệch bên nào? Góc và khoảng cách có đạt hai điều kiện không? |
| `(-3,0,3)` | Dot có đổi dấu so với điểm bên phải không? Cross thay đổi thế nào? |
| `(0,0,-4)` | Mục tiêu thẳng sau: vì sao cross bằng 0 nhưng không nằm trước? |
| `(6,0,2)` | Có nằm phía trước không? Vì sao vẫn không được phát hiện với range 6? |
| `(0,5,4)` | Phép chiếu XZ có cho kết quả khác cách tính khoảng cách 3D không? |

### Phần B — Thực hành trong Editor

1. Tạo scene 3D có `Guard` và `PlayerTarget`. Gắn `TargetDirectionSensor3D` ở mục 7 lên Guard, kéo đúng `PlayerTarget` vào trường Target.
2. Đặt FOV 90°, range 6, và lần lượt di chuyển PlayerTarget theo bảng ở phần A trong **Play Mode**. Dùng **Log Direction Result** để kiểm chứng dot/cross.
3. Xoay Guard 90° quanh trục Y, giữ PlayerTarget ở `(0,0,4)`. Dự đoán dot/cross tương ứng với hướng mới; xác nhận chương trình không còn dựa vào “bên phải thế giới” một cách cứng nhắc.
4. Đặt PlayerTarget **trùng vị trí** với Guard; xem `HasDirection` và giải thích vì sao không nên kết luận trước–sau.
5. Thử mục tiêu nằm **thẳng sau**, rồi dịch ngang rất nhỏ; quan sát cross đổi dấu. Đề xuất một quy tắc tránh NPC liên tục đổi hướng rẽ khi mục tiêu gần 180°.
6. Tạo bản thử 2D với sprite quay theo `transform.up`, gắn `TargetDirectionSensor2D`, thử mục tiêu bên trái/phải. Ghi rõ vì sao dấu cross Z **khác** dấu cross Y trong ví dụ XZ.
7. Nếu muốn mở rộng, bổ sung kiểm tra che khuất bằng collider tường và raycast đúng hệ vật lý. Tách bước kiểm tra vật cản khỏi phép kiểm tra FOV để thấy rõ chức năng từng phần.

### Phần C — Tự đối chiếu kết quả số học

| Player tại | Dot | Cross Y | Khoảng cách XZ | Kết luận với FOV 90° / range 6 |
| --- | ---: | ---: | ---: | --- |
| `(0,0,4)` | `1` | `0` | `4` | Trong FOV, trong range, thẳng trước. |
| `(3,0,3)` | `≈ 0.7071` | `≈ +0.7071` | `≈ 4.243` | Trước bên phải, ở biên FOV; trong range. |
| `(-3,0,3)` | `≈ 0.7071` | `≈ -0.7071` | `≈ 4.243` | Trước bên trái, ở biên FOV; trong range. |
| `(0,0,-4)` | `-1` | `0` | `4` | Phía sau, ngoài FOV. |
| `(6,0,2)` | `≈ 0.3162` | `≈ +0.9487` | `≈ 6.325` | Ở nửa trước bên phải, nhưng **ngoài range** và ngoài FOV. |
| `(0,5,4)` | `1` | `0` | `4` | Trong FOV/range **nếu bỏ qua Y**; khoảng cách 3D thực là `√41 ≈ 6.403`, vượt 6. |

**Lưu ý về biên:** các vị trí `(±3,0,3)` nằm đúng **45°**, có thể thấy sai số float ở ngưỡng `>= cos(45°)`. Đây là ví dụ phân tích toán học; nếu một lần thực thi không coi đúng điểm biên là “trong FOV”, hãy thử một điểm lệch rõ vào trong như `(2,0,3)` rồi phân biệt **sai số số học** với **quy tắc gameplay**. Không tự kết luận một quy tắc sai vì một phép so sánh sát ranh giới.

### Bài mở rộng — 2D

Một sprite 2D nhìn theo `(0,1)`, mục tiêu ở `(1,0)` so với sprite. Tính `Vector2.Dot` và `crossZ`. Đổi mục tiêu sang `(-1,0)` rồi `(0,-1)`. Tự giải thích vì sao mục tiêu bên phải có `crossZ = -1` trong 2D XY, trong khi mục tiêu bên phải có `crossY = +1` trong 3D XZ.

## 14. Lỗi thường gặp và hướng khắc phục

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| NPC phát hiện mục tiêu phía sau dù chỉ muốn phía trước. | Chỉ kiểm tra khoảng cách; hoặc dùng `Mathf.Abs(dot)` làm mất dấu trước/sau. | So sánh **dot có dấu** với ngưỡng FOV phù hợp. |
| NPC coi điểm xa là gần vì dot bằng 1. | Dot chỉ đo góc, không đo khoảng cách sau khi chuẩn hóa. | Kết hợp `sqrMagnitude <= range²`. |
| Mục tiêu bên trái được báo là bên phải. | Đảo thứ tự `Cross(a,b)`, đổi trục mặt phẳng hoặc prefab dùng facing khác. | Kiểm tra bằng `forward=(0,0,1)`, mục tiêu `(1,0,0)` cho XZ; quy ước lại. |
| Script 3D XZ sai khi mục tiêu trên tầng cao. | Đã loại Y bằng `ProjectOnPlane`. | Dùng khoảng cách/tầm nhìn 3D hoặc xử lý nhiều tầng riêng. |
| Sprite 2D có `flipX` nhưng sensor vẫn nhìn cùng phía. | `SpriteRenderer.flipX` không thay đổi `transform.up`/`transform.right`. | Lấy hướng từ biến facing gameplay hoặc xoay Transform theo thiết kế. |
| Dot nằm ngoài [-1,1], so FOV không đúng. | Vector chưa được chuẩn hóa. | Kiểm tra vector 0 và gọi `.normalized` cho cả hai hướng. |
| Mục tiêu trùng vị trí gây trạng thái bất thường. | Không có vector hướng hợp lệ. | Xử lý trường hợp độ dài gần 0 trước khi tính góc/cross. |
| AI liên tục đảo trái/phải khi người chơi ở sau lưng. | Cross gần 0 ở góc 180°, dấu nhạy với nhiễu. | Kết hợp dot, quy tắc quay có nhớ trạng thái và dead zone. |
| FOV 90° quá rộng so với thiết kế. | Đã dùng 90° làm **nửa góc** thay vì 45°. | So sánh với `cos(FOV * 0.5 * Deg2Rad)`. |
| “Nhìn thấy xuyên tường”. | Dot/cross không kiểm tra che khuất. | Thêm raycast và layer mask thích hợp. |
| Nhiều NPC gây giảm FPS. | Nhiều raycast/debug log, tìm mục tiêu mỗi frame hoặc đo đạc trùng lặp. | Cache tham chiếu, lọc range/FOV trước, giới hạn nhịp kiểm tra và đo Profiler trên build. |

## 15. Câu hỏi tự kiểm tra

1. Vì sao muốn dùng dot để so với `cos(FOV/2)` phải chuẩn hóa các vector khác 0?
2. Hai hướng có dot bằng `0.8` thì mục tiêu chắc chắn có nằm trong góc nhìn tổng 90° không? Vì sao?
3. Với `forward=(0,0,1)`, `toTarget=(1,0,0)`, `Cross(forward,toTarget).y` bằng bao nhiêu? Nếu đảo thứ tự thì sao?
4. Dot bằng `-1` và cross bằng 0 biểu thị quan hệ gì? Vì sao không dùng cross một mình để xác định trước/sau?
5. Khi nào phải dùng `Vector3.ProjectOnPlane(v, Vector3.up)` trước khi so sánh hướng?
6. Vì sao `dot > 0` không đủ để kết luận mục tiêu đang *được nhìn thấy*?
7. Với sprite 2D nhìn theo Y dương, mục tiêu ở bên phải theo X dương, dấu cross Z là gì?
8. `Vector3.SignedAngle` giúp phân biệt tình huống nào mà `Vector3.Angle` không phân biệt được?
9. Nếu người chơi ở vị trí `(0,5,4)` và sensor hoạt động trên XZ, range 6 thì `WithinRange` là true hay false? Vì sao?
10. Khi thiết kế hệ AI có hàng trăm NPC, nên tách trách nhiệm tính toán hướng và phản ứng gameplay như thế nào để dễ kiểm thử, tối ưu và bảo trì?

**Gợi ý đối chiếu:** (1) Để dot đại diện cho cos góc thay vì bị nhân thêm độ dài. (2) Có đối với **góc thuần** vì `0.8 > cos45° ≈ 0.7071`; vẫn cần xét range/vật cản. (3) `+1`; đảo thứ tự thành `-1`. (4) Hai hướng ngược nhau 180°, cross bằng 0 cho cả 0° và 180°. (5) Khi bài toán chỉ xét hướng **nằm ngang XZ** và bỏ độ cao. (6) Còn khoảng cách, tường và trạng thái gameplay. (7) Âm, cụ thể `-1` với các vector đơn vị đã nêu. (8) Góc lệch trái/phải có cùng độ lớn nhưng dấu ngược quanh trục tham chiếu. (9) True vì khoảng cách XZ là 4; khoảng cách 3D khác. (10) Sensor tính dot/cross/range, bộ điều phối quyết định, presenter hiển thị/âm thanh và hệ occlusion xử lý vật cản, kiểm tra kết quả theo từng tầng.

## Kết luận

**Dot product** và **cross product** là hai công cụ nền tảng để nhận biết hướng trong Unity. Dot đo mức độ cùng hướng, phân biệt trước/sau và kiểm tra nón nhìn bằng `cos(FOV/2)`; cross tạo trục vuông góc và cho biết lệch trái/phải theo **mặt phẳng, trục và thứ tự toán hạng đã quy ước**. Muốn kết quả chính xác, phải phân biệt vị trí với hướng, local với world space, chuẩn hóa vector khác 0, xử lý góc đối diện và sai số gần ranh giới. Khi kết hợp những phép toán này với kiểm tra khoảng cách, vật cản và mô hình component rõ trách nhiệm, người phát triển Unity có thể xây dựng AI, điều khiển chuyển động và animation có hành vi nhất quán, đồng thời có cơ sở kiểm thử và đo hiệu năng trên thiết bị đích.
