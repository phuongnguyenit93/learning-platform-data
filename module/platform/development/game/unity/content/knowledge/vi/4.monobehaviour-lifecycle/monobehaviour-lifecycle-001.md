# Gắn script vào GameObject và sử dụng component tùy chỉnh

> **Chương:** MonoBehaviour  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa **file script C#**, **lớp kế thừa `MonoBehaviour`**, **GameObject** và **component instance** trong scene.
2. Tạo một script tương thích với Unity, gắn nó vào GameObject hoặc prefab, quan sát và thay đổi tham số qua **Inspector**.
3. Dùng `GetComponent<T>()`, `TryGetComponent<T>()`, trường `[SerializeField]` và `AddComponent<T>()` để kết nối các component khi cần.
4. Viết component tự tạo có **trạng thái, cấu hình và phương thức public**, đồng thời cho component khác sử dụng chức năng của nó.
5. Nhận biết vai trò bước đầu của `Awake()`, `OnEnable()`, `Start()`, `Update()` và `OnDisable()` trong việc khởi tạo và vận hành component.
6. Phát hiện các lỗi thường gặp khi script không xuất hiện trong **Add Component**, thiếu tham chiếu hoặc xử lý sai đối tượng.

## 1. Từ script C# đến component trên GameObject

Unity tổ chức các đối tượng trong **Scene** bằng GameObject. Một GameObject chứa nhiều **Component** để ghép các khả năng: `Transform` xác định vị trí/góc quay/tỷ lệ; `SpriteRenderer` hoặc `MeshRenderer` hiển thị; `AudioSource` phát âm thanh; `Collider` hoặc `Collider2D` hỗ trợ tương tác vật lý. Một lớp C# kế thừa `MonoBehaviour` là cách phổ biến để tạo **component tùy chỉnh** cho logic trò chơi.

**Phân biệt các khái niệm dễ nhầm:**

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| File script `.cs` | Mã nguồn nằm trong **Project/Assets**, được Unity biên dịch thành mã chạy. | `RotateObject.cs` |
| Lớp `MonoBehaviour` | Kiểu component định nghĩa dữ liệu và hành vi, kế thừa từ `MonoBehaviour`. | `public class RotateObject : MonoBehaviour` |
| GameObject | Đối tượng thuộc scene hoặc instance được tạo từ prefab, đóng vai trò **vật chứa** các component. | `SpinningCube`, `Player`, `Door` |
| Component instance | Một bản gắn cụ thể của lớp/component trên GameObject, có các giá trị cấu hình và trạng thái riêng. | `RotateObject` gắn lên `SpinningCube` với tốc độ 90 độ/giây |
| Prefab | Mẫu có thể chứa GameObject cùng các component; instance tạo từ prefab có thể có giá trị ghi đè. | `CoinPrefab` chứa sprite, collider và script quay |

Một file script không tự hoạt động chỉ vì có mặt trong thư mục `Assets`. Để dùng chức năng của một `MonoBehaviour` trong scene, cần **gắn component lên GameObject** (hoặc tạo component bằng mã). Unity sẽ quản lý bản gắn này và gọi các callback thích hợp khi điều kiện vòng đời được đáp ứng.

```mermaid
flowchart TD
    S[File RotateObject.cs trong Assets] -->|Unity biên dịch lớp| T[Kiểu RotateObject : MonoBehaviour]
    T -->|Add Component| A[GameObject Cube A]
    T -->|Add Component| B[GameObject Cube B]
    A --> C[Instance RotateObject - 90 độ/giây]
    B --> D[Instance RotateObject - 30 độ/giây]
```

Hai instance có thể dùng **chung mã nguồn** nhưng giữ cấu hình khác nhau. Đây là nền tảng của thiết kế dựa trên **thành phần**: một đối tượng có thể có component xoay, âm thanh và nhận sát thương mà không phải tạo một lớp kế thừa duy nhất cho mọi tổ hợp khả năng.

## 2. Tạo và gắn script đầu tiên trong Unity Editor

Giả sử cần làm một khối hộp tự xoay để hiển thị vật phẩm trong trò chơi 3D.

1. Trong cửa sổ **Project**, tạo thư mục `Assets/Scripts` nếu chưa có. Chọn **Create > C# Script** (tên menu có thể khác nhẹ giữa các phiên bản Editor) và đặt tên chính xác là **`RotateObject`**.
2. Mở `RotateObject.cs` trong trình biên tập C#, thay nội dung bằng mã ở mục 3 rồi lưu. Chờ Unity biên dịch; nếu có lỗi trong Console, sửa lỗi biên dịch trước khi gắn.
3. Trong **Hierarchy**, tạo **3D Object > Cube** và đổi tên GameObject thành `SpinningCube`. Cube đã có `Transform` và các component dựng sẵn theo cách Unity tạo primitive.
4. Chọn `SpinningCube`. Trong **Inspector**, nhấn **Add Component**, tìm `RotateObject` và thêm vào. Có thể kéo script từ cửa sổ Project vào Inspector hoặc vào GameObject trong Hierarchy.
5. Thay **Speed Degrees Per Second** thành `90`, **Local Axis** thành `(0, 1, 0)` và để **Is Rotating** bật. Nhấn **Play** để xem Cube quay quanh trục Y cục bộ.
6. Nhân đôi `SpinningCube`, đổi tốc độ trên bản sao thành `30`. Khi chạy, hai Cube dùng cùng lớp `RotateObject` nhưng có tốc độ riêng.

**Điều cần quan sát:** script được gắn sẽ xuất hiện như một khối component trong Inspector, có hộp kiểm bật/tắt ở phần tiêu đề nếu đó là `Behaviour`. Bỏ chọn hộp này làm component không còn chạy các callback như `Update()`; nó không xóa script khỏi GameObject. Bỏ chọn GameObject (đặt inactive) ảnh hưởng đến việc hoạt động của cả đối tượng và các component trên đó.

## 3. Ví dụ component tùy chỉnh: `RotateObject.cs`

Tạo nội dung file **`RotateObject.cs`** như sau:

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public class RotateObject : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float speedDegreesPerSecond = 90f;

    [SerializeField]
    private Vector3 localAxis = Vector3.up;

    [SerializeField]
    private bool isRotating = true;

    public bool IsRotating => isRotating;

    private void Update()
    {
        if (!isRotating || localAxis.sqrMagnitude < 0.0001f)
        {
            return;
        }

        float angle = speedDegreesPerSecond * Time.deltaTime;
        transform.Rotate(localAxis.normalized, angle, Space.Self);
    }

    public void SetRotating(bool value)
    {
        isRotating = value;
    }

    public void SetSpeed(float value)
    {
        speedDegreesPerSecond = Mathf.Max(0f, value);
    }
}
```

### Đọc từng phần của component

| Thành phần mã | Vai trò |
| --- | --- |
| `using UnityEngine;` | Cho phép sử dụng các kiểu và API Unity như `MonoBehaviour`, `Vector3`, `Time`, `Mathf`. |
| `: MonoBehaviour` | Tạo lớp thuộc loại script component để Unity gắn vào GameObject và gọi callback vòng đời. |
| `[SerializeField] private` | Giữ trường ở phạm vi `private` nhưng cho Unity tuần tự hóa và hiển thị kiểu dữ liệu được hỗ trợ trong Inspector. |
| `[Min(0f)]` | Hỗ trợ đặt giá trị tối thiểu trong Inspector; `SetSpeed()` vẫn tự chặn số âm khi được gọi bằng mã. |
| `[DisallowMultipleComponent]` | Ngăn gắn nhiều component **cùng kiểu** `RotateObject` lên một GameObject bằng thao tác thông thường. |
| `Update()` | Unity gọi mỗi frame khi component đang active và enabled. |
| `Time.deltaTime` | Khoảng thời gian của frame trước, dùng để chuyển tốc độ độ/giây thành góc xoay của frame hiện tại. |
| `transform.Rotate(..., Space.Self)` | Quay quanh trục cục bộ của GameObject. `transform` là thuộc tính sẵn có của `Component`. |
| `public bool IsRotating`, `SetRotating`, `SetSpeed` | Cung cấp giao diện có kiểm soát để component khác đọc/truyền yêu cầu thay đổi hành vi. |

**Phép tính:** nếu tốc độ đặt là `90°/giây` và một frame mất xấp xỉ `0,02 giây`, góc xoay frame đó khoảng `90 × 0,02 = 1,8°`. Nhân với `Time.deltaTime` giúp chuyển động gần như độc lập với số frame, thay vì cộng cố định 1,8° cho mọi frame.

**Thử với trò chơi 2D:** gắn component này lên GameObject có `SpriteRenderer` và đổi **Local Axis** thành `(0, 0, 1)` để sprite xoay trong mặt phẳng XY. Ví dụ trên đổi trực tiếp `Transform`, phù hợp với hình ảnh trang trí hoặc nguyên mẫu đơn giản. Nếu cần chuyển động do vật lý chi phối, hãy chọn API phù hợp của `Rigidbody` hoặc `Rigidbody2D`, cân nhắc `FixedUpdate()` và cách dùng `MoveRotation` thay vì tự ý sửa Transform của vật thể vật lý.

## 4. Inspector và dữ liệu của một component

Unity **serialize** các trường dữ liệu được hỗ trợ để lưu cùng scene hoặc prefab. Do đó, trong hai GameObject dùng cùng script, tốc độ hoặc trục quay có thể khác nhau mà không cần sửa mã C#.

```csharp
// Có thể chỉnh trong Inspector và được lưu theo scene/prefab.
[SerializeField] private float movementSpeed = 5f;

// Public field cũng thường được Unity serialize nếu kiểu được hỗ trợ,
// nhưng mở quyền sửa trực tiếp cho mọi lớp C# khác.
public int points = 100;

// Property C# thông thường không tự xuất hiện trong Inspector.
public int CurrentPoints { get; private set; }

// Chỉ là trường private thông thường, không hiện trong Inspector mặc định.
private int cachedValue;
```

Với phần lớn dữ liệu cấu hình của component, nên bắt đầu bằng **`[SerializeField] private`** và đưa ra phương thức/thuộc tính `public` chỉ khi thành phần khác thật sự cần dùng. Cách làm này cho phép designer chỉnh tham số trong Inspector mà vẫn hạn chế việc lớp ngoài thay đổi trạng thái tùy ý.

Khi làm việc với Inspector, cần ghi nhớ:

- **Tên trường hiển thị** có thể được Unity định dạng lại, ví dụ `speedDegreesPerSecond` thành `Speed Degrees Per Second`.
- **Giá trị đã lưu trong Inspector** có thể ghi đè giá trị khởi tạo trong mã cho các instance hiện có. Đổi `= 90f` trong file C# không bảo đảm mọi GameObject đã cấu hình sẽ tự đổi về 90.
- **Không phải mọi kiểu C# đều được serialize mặc định.** Các kiểu đặc biệt, `Dictionary<,>`, thuộc tính C# thông thường hoặc cấu trúc đối tượng phức tạp có những quy tắc riêng. Hãy kiểm tra loại dữ liệu cụ thể thay vì giả định cứ `public` là hiện.
- **Giá trị sửa trong Play Mode** thường chỉ tồn tại trong phiên chơi thử và không tự được lưu vào scene/prefab sau khi dừng Play Mode. Cần chủ động áp dụng lại thay đổi trong chế độ chỉnh sửa nếu muốn giữ.
- **Tham chiếu Unity Object** (ví dụ `GameObject`, `Transform`, `AudioSource`, một `MonoBehaviour` tùy chỉnh) có thể được kéo vào trường phù hợp trên Inspector. Prefab **asset** không thể lưu trực tiếp một tham chiếu cố định tới GameObject thuộc một scene cụ thể; phải nối tham chiếu ở nơi thích hợp hoặc truyền khi tạo instance.

Các attribute như `[Header("Movement")]`, `[Tooltip("Đơn vị: độ/giây")]`, `[Range(0f, 360f)]` hỗ trợ trình bày dữ liệu cho designer. Chúng chủ yếu giúp thao tác trong Inspector, không thay thế việc kiểm tra dữ liệu khi game chạy.

## 5. Cho hai component tùy chỉnh giao tiếp với nhau

GameObject có thể mang nhiều script. Một script muốn gọi hành vi do script khác cung cấp thì cần tham chiếu tới **component instance** tương ứng. Unity có `GetComponent<T>()` để lấy component theo kiểu trên **cùng GameObject**.

Ví dụ tạo thêm file **`RotationSwitch.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(RotateObject))]
public class RotationSwitch : MonoBehaviour
{
    private RotateObject rotator;

    private void Awake()
    {
        rotator = GetComponent<RotateObject>();
    }

    [ContextMenu("Toggle Rotation (Play Mode)")]
    private void ToggleRotation()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Chỉ thử trong Play Mode.", this);
            return;
        }

        if (rotator == null)
        {
            Debug.LogError("Không tìm thấy RotateObject.", this);
            return;
        }

        rotator.SetRotating(!rotator.IsRotating);
    }
}
```

**Cách thử:** thêm `RotationSwitch` lên `SpinningCube`, nhấn **Play**, mở menu ngữ cảnh của component `RotationSwitch` trong Inspector và chọn **Toggle Rotation (Play Mode)**. Mỗi lần chọn sẽ đổi giữa đang xoay và dừng xoay. Không có logic kiểm tra phím trong ví dụ này; menu ngữ cảnh giúp thử một phương thức theo yêu cầu mà không phụ thuộc cấu hình Input System.

`[RequireComponent(typeof(RotateObject))]` yêu cầu GameObject có `RotateObject` khi thêm `RotationSwitch`; Unity sẽ tự thêm thành phần phụ thuộc nếu còn thiếu tại thời điểm thêm. Tuy vậy, attribute này **không phải cơ chế bảo đảm vĩnh viễn** nếu thành phần được xóa hoặc scene bị thay đổi sau đó. Vì thế việc kiểm tra `rotator == null` vẫn hữu ích để chẩn đoán cấu hình không hợp lệ.

`Awake()` lấy tham chiếu một lần và lưu lại trong `rotator`, giúp mã dễ đọc và tránh tra cứu lại mỗi lần tương tác. Hai component có trách nhiệm riêng: `RotateObject` sở hữu hành vi xoay; `RotationSwitch` quyết định **khi nào yêu cầu** bật/tắt. Về sau có thể thay menu ngữ cảnh bằng một nút UI hoặc cơ chế nhận input mà không cần sửa cách xoay của `RotateObject`.

### Ba cách phổ biến để lấy và tạo component

```csharp
// 1. Lấy component đã gắn trên CHÍNH GameObject này.
RotateObject rotation = GetComponent<RotateObject>();

// 2. Kiểm tra component đã tồn tại hay chưa, không giả định luôn có.
if (TryGetComponent<RotateObject>(out var found))
{
    found.SetSpeed(45f);
}

// 3. Thêm component mới lúc chạy, nếu kiến trúc yêu cầu.
RotateObject created = gameObject.AddComponent<RotateObject>();
created.SetSpeed(120f);
```

Ba đoạn trên minh họa **ba lựa chọn**, không phải các dòng cần chạy liên tiếp trong một ví dụ. `GetComponent<T>()` trả về `null` khi không tìm thấy; `TryGetComponent<T>(out ...)` giúp xử lý rõ hai trường hợp; `AddComponent<T>()` tạo một component trên GameObject lúc chạy. Với `RotateObject` có `[DisallowMultipleComponent]`, không nên thêm trùng kiểu nếu trên GameObject đã có một instance.

Để tìm component ở GameObject **khác**, có thể kéo tham chiếu qua `[SerializeField]`, hoặc dùng `GetComponentInChildren<T>()`, `GetComponentInParent<T>()` khi cấu trúc phân cấp thực sự phù hợp. `GetComponent<T>()` thông thường **không tự tìm toàn bộ scene**, và không nên xây dựng logic phụ thuộc vào việc tìm kiếm toàn cục mỗi frame.

## 6. Ví dụ tham chiếu chéo giữa các GameObject

Trong trò chơi, một đối tượng bẫy cần yêu cầu nhân vật giảm máu. Thay vì bẫy trực tiếp sửa trường máu, hãy tạo một component quản lý trạng thái và một component chỉ gọi hành động được công khai.

### `HealthComponent.cs`: thành phần sở hữu máu

```csharp
using UnityEngine;

public class HealthComponent : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int CurrentHealth { get; private set; }

    private void Awake()
    {
        CurrentHealth = Mathf.Max(1, maxHealth);
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        CurrentHealth = Mathf.Max(0, CurrentHealth - amount);
        Debug.Log($"{name} còn {CurrentHealth} máu.", this);
    }
}
```

### `DamageTester.cs`: thành phần gọi một component khác

```csharp
using UnityEngine;

public class DamageTester : MonoBehaviour
{
    [SerializeField] private HealthComponent target;

    [ContextMenu("Deal 25 Damage (Play Mode)")]
    private void DealTestDamage()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Hãy nhấn Play trước khi thử.", this);
            return;
        }

        if (target == null)
        {
            Debug.LogWarning("Chưa gán HealthComponent trong Inspector.", this);
            return;
        }

        target.ApplyDamage(25);
    }
}
```

**Thực hành thiết lập:** tạo GameObject `Player`, thêm `HealthComponent`; tạo GameObject `DamageTesterObject`, thêm `DamageTester`. Trên Inspector của `DamageTesterObject`, kéo **component `HealthComponent` trên `Player`** hoặc GameObject `Player` có component phù hợp vào trường `Target`. Vào Play Mode, từ menu ngữ cảnh của `DamageTester`, gọi **Deal 25 Damage (Play Mode)** bốn lần. Console lần lượt ghi lượng máu còn lại: **75, 50, 25, 0**. Lần thứ năm không giảm thêm vì `CurrentHealth <= 0`.

Ví dụ chứng minh cách **component tùy chỉnh trao đổi qua API có kiểu**. `DamageTester` chỉ biết `HealthComponent` và phương thức `ApplyDamage`; nó không cần biết máu được lưu trong trường nào. Trong gameplay thực tế, lời gọi này có thể đến từ hệ thống va chạm, projectile hoặc AI. Nếu sử dụng callback vật lý, cần chọn đúng `Collider`/`Rigidbody` cho 2D hoặc 3D và kiểm tra điều kiện va chạm trước khi gọi gây sát thương.

## 7. Vòng đời cơ bản của một script gắn trên GameObject

Unity gọi những phương thức **có tên và chữ ký phù hợp** trên `MonoBehaviour` ở những thời điểm nhất định. Việc nắm vòng đời giúp đặt đúng công việc của component và giải thích vì sao có lúc gọi phương thức không đạt kết quả mong đợi.

| Callback | Thời điểm thường gặp | Công việc phù hợp |
| --- | --- | --- |
| `Awake()` | Khi instance script được Unity khởi tạo để hoạt động, trước `Start()` của chính instance đó. | Lấy component cùng GameObject, khởi tạo trạng thái nội bộ. |
| `OnEnable()` | Khi component trở thành active và enabled; có thể diễn ra nhiều lần. | Đăng ký sự kiện, bắt đầu lắng nghe. |
| `Start()` | Trước lần `Update()` đầu tiên của một component đang enabled; thường chạy một lần. | Thiết lập công việc cần thực hiện khi scene đã trải qua giai đoạn `Awake` của các đối tượng hoạt động. |
| `Update()` | Mỗi frame khi component đang active và enabled. | Đọc input phù hợp, cập nhật hành vi không dựa trên mô phỏng vật lý. |
| `FixedUpdate()` | Theo bước thời gian vật lý cố định khi component đủ điều kiện chạy. | Tương tác với API vật lý và xử lý cập nhật theo bước mô phỏng. |
| `OnDisable()` | Khi component hoặc GameObject ngừng active/enabled, hoặc trong quá trình bị hủy theo vòng đời liên quan. | Hủy đăng ký các listener, ngừng tác vụ cần có lúc active. |
| `OnDestroy()` | Trong quá trình instance bị hủy theo điều kiện vòng đời Unity. | Thu dọn phần tài nguyên/quản lý tham chiếu còn lại khi đối tượng biến mất. |

Đối với một GameObject **đang active** được tạo trong scene, cách nhớ giản lược là:

```mermaid
flowchart LR
    A[Awake] --> B[OnEnable]
    B --> C[Start]
    C --> D[Update lặp khi active/enabled]
    D --> E[OnDisable khi bị tắt]
    E -->|Bật lại| B
    E --> F[OnDestroy khi bị hủy]
```

Sơ đồ là cách hình dung vòng đời phổ biến, **không mô tả mọi đường đi thực tế**. Chẳng hạn `Awake()` thường chỉ thực hiện một lần cho một instance, `Start()` chỉ chạy một lần nếu component đạt điều kiện chạy; một GameObject đang inactive có thể chưa chạy các callback tương ứng cho đến khi được kích hoạt. Unity cũng **không bảo đảm thứ tự `Awake()` giữa mọi GameObject bất kỳ**; vì thế khi component A cần B, nên thiết kế rõ cách lấy tham chiếu và thời điểm đọc trạng thái, không phụ thuộc vào thứ tự ngẫu nhiên trong Hierarchy.

Với `RotationSwitch`, `Awake()` là nơi thích hợp để lấy `RotateObject` trên cùng GameObject. Với một component HUD đăng ký nhận sự kiện từ nguồn khác, mẫu `OnEnable()`/`OnDisable()` thường hữu ích. Cần nhớ listener bật muộn sẽ không tự biết **trạng thái đã thay đổi trước đó**; khi cần hiển thị giá trị hiện tại, hãy đọc lại trạng thái từ bên sở hữu dữ liệu.

## 8. Gắn script lên prefab và làm việc với instance

Giả sử có 20 đồng xu cùng chuyển động xoay. Gắn `RotateObject` vào từng GameObject riêng lẻ vẫn chạy được nhưng khó bảo trì. Một cách tổ chức tốt hơn là:

1. Cấu hình một GameObject `Coin`: thêm `SpriteRenderer` hoặc `MeshRenderer`, `RotateObject`, đặt trục và tốc độ mong muốn.
2. Kéo GameObject từ Hierarchy vào thư mục **Project** thích hợp để tạo **Prefab**.
3. Kéo prefab vào scene nhiều lần; mỗi instance có bộ component được tạo theo mẫu.
4. Muốn đổi tốc độ mặc định cho cả loại đồng xu, chỉnh prefab asset. Muốn một đồng xu đặc biệt quay chậm, chỉnh tốc độ trên **instance** tương ứng để tạo **override**.
5. Kiểm tra những trường đang có override trước khi kỳ vọng sửa prefab tự động thay tất cả instance. Với prefab đang được mở ở Prefab Mode, hãy chắc chắn bạn đang chỉnh đúng asset hoặc đúng instance như mong muốn.

Khi một component được tạo từ prefab, dữ liệu Inspector có thể được lưu theo asset prefab và ghi đè theo instance. Khi scene được build hoặc prefab được instantiate lúc chạy, các component được khởi tạo theo cấu hình tương ứng. Tuy nhiên, tham chiếu từ prefab asset tới một GameObject chỉ tồn tại trong scene cần được **cấp phát hoặc nối ở mức scene/runtime** cho đúng instance.

Đối với đối tượng sinh nhiều lần (đạn, kẻ địch, vật phẩm), các cơ chế `Instantiate`, `Destroy` và object pooling liên quan tới vòng đời component. Cần phân biệt:

```csharp
// Hủy chỉ component mà script hiện tại đại diện.
Destroy(this);

// Hủy cả GameObject hiện tại và các component đi cùng.
Destroy(gameObject);

// Chỉ tắt hành vi của component này; GameObject vẫn tồn tại.
enabled = false;

// Tắt toàn GameObject cùng các thành phần con theo trạng thái activeInHierarchy.
gameObject.SetActive(false);
```

Đây là **những lựa chọn có tác dụng khác nhau**, không phải các lệnh nên thực thi liên tiếp. `Destroy` thông thường được Unity xử lý theo vòng đời của engine, không có nghĩa việc xóa đã hoàn tất ngay tại thời điểm gọi. Với pooling, thay vì hủy GameObject có thể tắt và bật lại; vì vậy component cần xử lý đúng trạng thái khi được tái sử dụng.

## 9. Khi nào nên dùng component tùy chỉnh?

Trong module phát triển game Unity, component tùy chỉnh thường thể hiện một **trách nhiệm rõ ràng**:

| Nhu cầu | Gợi ý component | Những component Unity có thể phối hợp |
| --- | --- | --- |
| Vật phẩm quay, rung hoặc nhấp nháy | `RotateObject`, `PulseVisual` | `Transform`, `SpriteRenderer`, `MeshRenderer` |
| Nhân vật có máu, hồi máu, chịu sát thương | `HealthComponent` | `Collider2D`, `Rigidbody2D` hoặc tương đương 3D |
| Cửa nhận lệnh mở/đóng | `DoorController` | `Animator`, `AudioSource` |
| Đèn báo trạng thái | `StatusLightController` | `Light`, `Renderer` |
| Phát âm thanh khi có sự kiện | `SoundReaction` | `AudioSource` |
| Quản lý hiển thị chỉ số nhân vật | `HealthBarPresenter` | `Canvas`, UI `Slider` hoặc hệ UI khác |

Một GameObject có thể ghép nhiều component mà không tạo một lớp `PlayerWithHealthAndRotationAndSound`. Để hạn chế một script phát triển thành khối lớn, hãy để component **sở hữu trạng thái của chính nó** và cung cấp phương thức có ý nghĩa như `ApplyDamage`, `SetRotating`, `Open` hoặc `PlayFeedback`.

Điều này không có nghĩa bắt buộc biến **mọi hàm nhỏ** thành một MonoBehaviour: thuật toán tính toán thuần túy, lớp dữ liệu, cấu hình dùng chung hoặc dịch vụ không cần vòng đời GameObject có thể được viết bằng lớp C# thông thường, `ScriptableObject` hoặc cấu trúc khác phù hợp.

## 10. Khắc phục lỗi thường gặp khi gắn script

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Không tìm thấy script trong **Add Component** | Còn lỗi biên dịch, lớp không kế thừa `MonoBehaviour`, không phải lớp có thể thêm như component, hoặc tên class/file chưa khớp. | Mở **Console**, sửa lỗi trước; kiểm tra `public class RotateObject : MonoBehaviour` trong `RotateObject.cs`. |
| Component hiển thị **Missing (Mono Script)** | Tham chiếu script bị mất/không khớp sau khi đổi hoặc xóa tài nguyên, thay đổi lớp hoặc meta. | Kiểm tra script còn tồn tại, biên dịch được và vẫn có thể liên kết đúng với instance; xử lý tham chiếu bị mất theo dự án. |
| `Update()` không chạy | GameObject inactive, component disabled, chữ ký `Update` sai hoặc script gặp exception. | Kiểm tra ô enabled, `activeInHierarchy`, Console và dấu log thử nghiệm. |
| `NullReferenceException` | Dùng tham chiếu component/đối tượng chưa được gán hoặc chưa tìm thấy. | Kiểm tra các trường Inspector, `GetComponent` trả về `null`, thời điểm khởi tạo và đối tượng đã bị hủy. |
| Hai bản sao quay cùng tốc độ dù đã sửa mã mặc định | Giá trị đã serialize trong Inspector đang ghi đè giá trị mặc định mới của trường. | Xem giá trị thực tế trên từng instance/prefab và các override. |
| Thay đổi biến mất sau khi dừng Play Mode | Chỉ điều chỉnh trạng thái trong phiên chạy thử. | Chỉnh trong Edit Mode hoặc áp dụng thay đổi theo quy trình Editor phù hợp. |
| Tác động nhầm cả GameObject | Gọi `Destroy(gameObject)` khi chỉ muốn ngừng một component. | Chọn `enabled = false`, `Destroy(this)` hoặc API thay đổi trạng thái phù hợp. |
| GameObject có `RotateObject` nhưng không quay | Tốc độ bằng 0, trục bằng `(0, 0, 0)`, `Is Rotating` tắt hoặc `Time.timeScale` ảnh hưởng. | Đọc các trường trong Inspector ở Play Mode, quan sát Console và Transform. |

**Cách chẩn đoán có hệ thống:** xác nhận C# đã biên dịch → xác nhận component được gắn lên **đúng GameObject** → kiểm tra active/enabled → kiểm tra tham chiếu và tham số Inspector → xác nhận callback/phương thức có được gọi → kiểm tra thiết lập renderer, camera, vật lý hoặc input tùy tính năng. Khi tối ưu, tránh mặc định tìm component nhiều lần trong `Update()` và chỉ đánh giá tác động hiệu năng bằng Profiler ở tình huống có thể đo được.

## 11. Bài thực hành tổng hợp

**Tình huống:** làm một scene xem trước ba vật phẩm: một khối hộp 3D quay tốc độ 90°/giây, một vật phẩm quay tốc độ 45°/giây và một bản không quay cho đến khi bật thủ công. Người học cần thực hiện bằng **cùng một lớp `RotateObject`** và một component điều khiển tùy chỉnh.

### Yêu cầu

1. Tạo scene mới, tạo ít nhất ba GameObject có hình hiển thị và gắn `RotateObject`. Quan sát dữ liệu hiển thị trong Inspector; thử đặt trục phù hợp cho từng đối tượng.
2. Đặt tốc độ lần lượt **90**, **45**, **0** độ/giây. Chạy Play Mode và giải thích vì sao các đối tượng có hành vi khác nhau dù dùng cùng file script.
3. Gắn `RotationSwitch` lên vật phẩm thứ ba. Trong Play Mode, đổi tốc độ từ `0` lên `60` bằng Inspector hoặc gọi `SetSpeed` từ mã; thử **Toggle Rotation (Play Mode)** để chuyển trạng thái. Chú ý: nếu tốc độ vẫn bằng 0, chỉ bật `IsRotating` sẽ chưa tạo chuyển động.
4. Đóng gói một vật phẩm thành prefab, kéo tạo thêm hai instance. Đổi tốc độ trên một instance để tạo override; quan sát sự khác biệt giữa sửa **prefab asset** và sửa **instance**.
5. Tạo `HealthComponent` trên GameObject `Player` và `DamageTester` trên GameObject khác, gán tham chiếu qua Inspector. Gây sát thương thử và xác nhận máu không xuống dưới 0.
6. Tắt GameObject hoặc component trong lúc chạy, bật lại, quan sát tác dụng. Giải thích khi nào cần thao tác trên `enabled`, `gameObject.SetActive(false)` hoặc chỉ hủy một component.

### Tiêu chí hoàn thành

- Có ít nhất một file script C# **biên dịch thành công** và gắn được dưới dạng component trên GameObject.
- Thay đổi giá trị trên Inspector cho ra hành vi tương ứng, không cần chỉnh sửa mã riêng cho từng instance.
- `RotationSwitch` lấy đúng `RotateObject` cùng GameObject và gọi được phương thức `SetRotating`.
- `DamageTester` gọi đúng instance `HealthComponent` ở GameObject khác; tổng sát thương 4 lần × 25 khiến máu từ 100 về **0**, không âm.
- Phân biệt rõ **script asset**, **component instance**, **GameObject**, **prefab asset** và **prefab instance**.

### Câu hỏi tự kiểm tra

1. Tại sao có `RotateObject.cs` trong `Assets` vẫn chưa làm Cube quay?
2. Khi hai Cube dùng cùng lớp `RotateObject`, vì sao chúng có thể có tốc độ khác nhau?
3. `GetComponent<RotateObject>()` lấy component ở đâu? Nếu muốn tham chiếu component thuộc GameObject khác thì có cách nào?
4. `[SerializeField] private` khác `public` ở quyền truy cập C# và khả năng xuất hiện trong Inspector như thế nào?
5. `enabled = false` và `gameObject.SetActive(false)` có tác động giống nhau không?
6. Vì sao không nên mặc định dùng `new RotateObject()` để tạo một MonoBehaviour hoạt động trong scene?
7. Khi vừa tạo prefab, chỉnh tốc độ trên một instance có nhất thiết làm toàn bộ các instance thay đổi không?

**Gợi ý tự đối chiếu:** (1) Phải gắn component lên GameObject và đáp ứng điều kiện hoạt động. (2) Mỗi component instance có dữ liệu đã serialize riêng. (3) Tìm trên cùng GameObject; với đối tượng khác có thể kéo tham chiếu Inspector hoặc dùng API tra cứu phù hợp cấu trúc. (4) `[SerializeField] private` giữ đóng gói C# nhưng vẫn hiển thị trường được hỗ trợ; `public` mở quyền truy cập từ mã khác và với trường được Unity hỗ trợ thường cũng được serialize. (5) Không; một lệnh tắt riêng component, một lệnh đổi trạng thái active của GameObject. (6) MonoBehaviour cần được Unity tạo/quản lý thông qua GameObject và `AddComponent`/prefab thay vì constructor C# thông thường. (7) Không; instance có thể giữ override của riêng nó.

## Kết luận

Gắn script vào GameObject là bước biến **lớp C# kế thừa `MonoBehaviour`** thành một component hoạt động cụ thể trong scene. Các component tùy chỉnh có thể mang tham số lưu trong Inspector, nhận callback vòng đời, cung cấp API public và phối hợp bằng tham chiếu có kiểu. Khi hiểu đúng quan hệ giữa **script–GameObject–component–prefab**, người phát triển Unity có thể xây dựng tính năng theo từng trách nhiệm, tái sử dụng đối tượng trong trò chơi 2D/3D và ứng dụng tương tác, đồng thời chuẩn bị nền tảng cho các phần tiếp theo về điều khiển, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.
