# Phân biệt bật tắt component với kích hoạt GameObject trong Unity

## 1. Vấn đề thực tế trong vòng đời MonoBehaviour

Trong quá trình phát triển game bằng **Unity**, bạn thường muốn tạm ngừng một phần hành vi: nhân vật không nhận điều khiển khi mở menu, kẻ địch dừng tuần tra, vật phẩm tạm biến mất khỏi màn chơi hoặc một nhóm đối tượng được kích hoạt khi người chơi vào khu vực mới. Các thao tác này có vẻ giống nhau nhưng ảnh hưởng khác nhau đến **GameObject**, **component**, **scene**, **prefab**, vật lý và những phương thức vòng đời của `MonoBehaviour`.

Bài học trong chương **MonoBehaviour** tập trung giải đáp câu hỏi: khi nào nên dùng `component.enabled = false`, khi nào nên dùng `gameObject.SetActive(false)`, và làm sao biết một script có thực sự đang hoạt động trong Hierarchy?

Sau bài học, người học có thể:

- Phân biệt trạng thái bật/tắt của một `Behaviour` với trạng thái hoạt động của cả GameObject.
- Dùng đúng `enabled`, `SetActive`, `activeSelf`, `activeInHierarchy` và `isActiveAndEnabled`.
- Dự đoán các lần gọi `Awake`, `OnEnable`, `Start`, `Update` và `OnDisable` trong những tình huống phổ biến.
- Hiểu hệ quả đối với renderer, collider, coroutine và đối tượng con khi tạm tắt một đối tượng.
- Tạo scene thử nghiệm, quan sát Console và chọn cách điều khiển phù hợp với gameplay.

## 2. Hai phạm vi bật/tắt cần phân biệt

### 2.1. Tắt riêng một component MonoBehaviour bằng enabled

`MonoBehaviour` kế thừa `Behaviour` và có thuộc tính `enabled`. Ví dụ:

```csharp
// playerMovement là một component MonoBehaviour đã được tham chiếu.
playerMovement.enabled = false; // Dừng các callback cập nhật thường kỳ của script này.
playerMovement.enabled = true;  // Cho phép script chạy lại khi GameObject hoạt động.
```

Khi script đang ở trên GameObject hoạt động và `enabled` chuyển từ `true` sang `false`:

1. Unity gọi `OnDisable()` của script (nếu có).
2. Unity ngừng gọi các callback cập nhật thường kỳ của script đó như `Update()`, `FixedUpdate()` và `LateUpdate()`.
3. Các component khác trên cùng GameObject **không tự bị tắt**. SpriteRenderer vẫn có thể vẽ, Collider vẫn có thể tham gia va chạm, và một MonoBehaviour khác vẫn có thể cập nhật.
4. Chính GameObject vẫn hoạt động trong Hierarchy; các GameObject con cũng không bị vô hiệu hóa chỉ vì một script bị tắt.

Khi chuyển lại `enabled = true` và GameObject đang hoạt động trong Hierarchy, Unity gọi `OnEnable()` để script hoạt động trở lại. `Awake()` và `Start()` **không chạy lại** chỉ vì tắt rồi bật component đã khởi tạo.

**Điều cần lưu ý:** `enabled = false` không có nghĩa mọi dòng mã trong component đều không thể chạy. Một script khác vẫn có thể gọi trực tiếp một phương thức public trên reference của component bị tắt. Ngoài ra, một số thông điệp engine có quy tắc riêng; chẳng hạn, Unity có thể chuyển thông điệp va chạm đến `MonoBehaviour` đang disabled. Vì vậy, muốn từ chối tương tác, cần kiểm soát đúng hệ thống liên quan thay vì chỉ dựa vào giả định rằng script không nhận sự kiện nào.

### 2.2. Tắt cả GameObject bằng SetActive

`GameObject.SetActive(bool)` thay đổi trạng thái hoạt động **cục bộ** của GameObject:

```csharp
enemyRoot.SetActive(false); // Vô hiệu hóa EnemyRoot khi xét trong Hierarchy.
enemyRoot.SetActive(true);  // Yêu cầu kích hoạt lại EnemyRoot.
```

Khi đối tượng thực sự chuyển từ đang hoạt động sang không hoạt động trong Hierarchy:

- Những MonoBehaviour đang enabled trên đối tượng bị ảnh hưởng sẽ nhận `OnDisable()`; các callback `Update` thường kỳ sẽ không tiếp tục được Unity gọi.
- Renderer, collider, rigidbody và những thành phần liên quan không còn hoạt động bình thường trong scene khi GameObject không hoạt động.
- Các GameObject con cũng trở thành **inactive in hierarchy**, dù cờ `activeSelf` riêng của chúng có thể vẫn là `true`.
- Coroutine chạy trên những MonoBehaviour gắn vào GameObject bị `SetActive(false)` sẽ bị dừng; khi kích hoạt lại, coroutine đó **không tự tiếp tục từ chỗ dừng**.

Đối tượng và các component chưa bị hủy. Có thể `SetActive(true)` để sử dụng lại; trạng thái dữ liệu instance còn được giữ nếu code của bạn không tự đặt lại.

> **Khác biệt then chốt:** Tắt `MonoBehaviour.enabled` tác động đến **một Behaviour**; `GameObject.SetActive(false)` tác động đến **toàn bộ GameObject và hiệu lực hoạt động của nhánh con trong Hierarchy**.

### 2.3. Bảng so sánh nhanh

| Tiêu chí | `movement.enabled = false` | `player.SetActive(false)` |
| --- | --- | --- |
| Phạm vi | Một script `movement` | GameObject `player` và hiệu lực hoạt động của các đối tượng con |
| Thuộc tính thay đổi trực tiếp | `movement.enabled` | `player.activeSelf` |
| `player.activeInHierarchy` | Vẫn `true` nếu bản thân và cha đang active | `false` (vì `player` inactive) |
| `movement.isActiveAndEnabled` | `false` | `false` |
| `Update()` của `movement` | Không được gọi thường kỳ | Không được gọi thường kỳ |
| Script khác trên cùng GameObject | Không bị tắt theo | Không hoạt động khi GameObject inactive |
| Renderer, collider trên player | Tiếp tục theo trạng thái riêng | Không còn hiệu lực khi player inactive |
| Đối tượng con | Không bị tắt theo | Không hoạt động trong Hierarchy |
| Coroutine đã chạy trên script | **Không tự dừng** chỉ vì `enabled = false` | **Bị dừng** khi GameObject chứa script bị `SetActive(false)` |
| Bật lại | `movement.enabled = true` | `player.SetActive(true)` và các đối tượng cha phải active |

Trong bảng, `player` giả định ban đầu đang hoạt động, và `movement` được gắn trực tiếp vào `player`.

## 3. activeSelf, activeInHierarchy và isActiveAndEnabled

Ba thuộc tính này trả lời ba câu hỏi khác nhau:

- `gameObject.activeSelf`: **Cờ riêng** của GameObject mà lần gọi `SetActive` hoặc ô checkbox cạnh tên GameObject trong Inspector thiết lập. Đây là thuộc tính chỉ đọc; muốn thay đổi phải dùng `SetActive`.
- `gameObject.activeInHierarchy`: GameObject có **thực sự đang hoạt động trong scene**, xét cả trạng thái các đối tượng cha hay không? Thuộc tính này cũng chỉ đọc.
- `behaviour.isActiveAndEnabled`: Behaviour có đang enabled, nằm trên GameObject hoạt động trong Hierarchy và đã qua bước kích hoạt `OnEnable` hay chưa? Đây là thuộc tính chỉ đọc và phù hợp khi cần biết một `MonoBehaviour` có hiệu lực hoạt động.

### 3.1. Ví dụ về quan hệ cha – con

```text
LevelRoot (activeSelf = true)
└── EnemyGroup (activeSelf = true)
    └── Enemy (activeSelf = true)
        ├── SpriteRenderer
        ├── Collider2D
        └── EnemyAI (enabled = true)
```

Nếu gọi `EnemyGroup.SetActive(false)`, trạng thái mới như sau:

```text
LevelRoot (activeSelf = true;  activeInHierarchy = true)
└── EnemyGroup (activeSelf = false; activeInHierarchy = false)
    └── Enemy (activeSelf = true;  activeInHierarchy = false)
        └── EnemyAI (enabled = true; isActiveAndEnabled = false)
```

Ở đây `Enemy.activeSelf` **không chuyển thành false**, vì bạn không gọi `Enemy.SetActive(false)`. Tuy nhiên, `Enemy.activeInHierarchy` là `false` do cha không hoạt động. Nếu gọi `Enemy.SetActive(true)` ngay lúc `EnemyGroup` vẫn inactive, Enemy chưa hoạt động trở lại. Phải kích hoạt `EnemyGroup` (và mọi cha liên quan) trước.

### 3.2. Bảng trạng thái cho một MonoBehaviour

Giả sử `EnemyAI` được gắn trên `Enemy`. Các tình huống sau được xét sau khi Unity đã xử lý xong kích hoạt tương ứng:

| `Enemy.activeSelf` | Các cha active? | `EnemyAI.enabled` | `Enemy.activeInHierarchy` | `EnemyAI.isActiveAndEnabled` |
| --- | --- | --- | --- | --- |
| `true` | Có | `true` | `true` | `true` |
| `true` | Có | `false` | `true` | `false` |
| `false` | Có | `true` | `false` | `false` |
| `true` | Không | `true` | `false` | `false` |
| `false` | Không | `false` | `false` | `false` |

Về ý nghĩa, một Behaviour chỉ có hiệu lực hoạt động khi **bản thân nó được bật** và **GameObject cùng toàn bộ các cha đang active**. Ở giai đoạn khởi tạo, `isActiveAndEnabled` còn phản ánh việc Unity đã gọi `OnEnable` cho Behaviour đó hay chưa; vì vậy không nên tự thay thế hoàn toàn thuộc tính này bằng phép kiểm tra hai giá trị trước khi khởi tạo xong.

### 3.3. Kiểm tra trạng thái bằng code

```csharp
Debug.Log($"Cờ riêng: {enemy.activeSelf}");
Debug.Log($"Hiệu lực trong Hierarchy: {enemy.activeInHierarchy}");
Debug.Log($"Cờ của AI: {enemyAI.enabled}");
Debug.Log($"AI đang hoạt động: {enemyAI.isActiveAndEnabled}");
```

Trong đoạn này, `enemy` có kiểu `GameObject` và `enemyAI` có kiểu `MonoBehaviour` cụ thể do bạn định nghĩa. Đoạn mã đặt trong phương thức của một script có tham chiếu hợp lệ đến cả hai đối tượng.

## 4. Ảnh hưởng tới vòng đời MonoBehaviour

### 4.1. Thứ tự lần đầu và khi kích hoạt lại

Với một GameObject đang active khi scene bắt đầu và một MonoBehaviour đã enabled:

```mermaid
flowchart LR
    A["Awake (một lần mỗi instance)"] --> B["OnEnable"]
    B --> C["Start (một lần trước Update đầu tiên)"]
    C --> D["Update / FixedUpdate / LateUpdate khi phù hợp"]
    D --> E["OnDisable khi bị tắt"]
    E --> F["OnEnable nếu được bật lại"]
    F --> G["Các callback cập nhật tiếp tục"]
```

Các mốc cần nhớ:

1. **`Awake()`:** Khởi tạo reference và trạng thái nội bộ **một lần cho mỗi instance**. Nếu GameObject inactive lúc scene khởi tạo, `Awake` thường được hoãn đến khi GameObject được kích hoạt lần đầu. `Awake` có thể được gọi ngay cả khi chính MonoBehaviour đang disabled, miễn GameObject được khởi tạo ở trạng thái active.
2. **`OnEnable()`:** Được gọi khi component trở nên active và enabled. Có thể xảy ra nhiều lần vì tắt/bật script, tắt/bật GameObject hoặc cha của nó.
3. **`Start()`:** Chạy **một lần** trước callback `Update` đầu tiên, khi component đã active và enabled. Nếu script ban đầu disabled, `Start` chờ đến khi component có thể chạy.
4. **`Update()`, `FixedUpdate()`, `LateUpdate()`:** Unity gọi theo vòng cập nhật tương ứng khi component hoạt động; không cần tự gọi các phương thức này.
5. **`OnDisable()`:** Được gọi khi Behaviour đang hoạt động bị disabled, GameObject/cha chuyển thành inactive, hoặc trong một số tình huống khác như destroy, unload scene hay reload script.
6. **`OnDestroy()`:** Dùng khi instance được hủy theo vòng đời Unity; khác với hành động tạm tắt. Đừng dùng `OnDestroy` thay `OnDisable` để dọn các đăng ký phải được bỏ mỗi lần tắt.

`Awake` và `Start` không tự chạy lại khi `OnEnable` lần thứ hai xuất hiện. Thứ tự `Awake` giữa **các GameObject khác nhau** không mặc định được đảm bảo; tránh thiết kế phụ thuộc vào việc đối tượng A nhất định chạy `Awake` trước B.

### 4.2. Những chuỗi sự kiện dễ nhầm

| Thao tác | Kết quả vòng đời thường gặp |
| --- | --- |
| Vào Play Mode: GameObject active, script enabled | `Awake → OnEnable → Start → Update...` |
| Script đang chạy, đặt `enabled = false` | `OnDisable`; ngừng các callback cập nhật thường kỳ của script |
| Bật lại script bằng `enabled = true` khi GameObject active | `OnEnable`; tiếp tục cập nhật, **không lặp `Awake/Start`** |
| `SetActive(false)` trên GameObject đang active | `OnDisable` cho script đang hoạt động trên đối tượng bị ảnh hưởng |
| `SetActive(true)` khi mọi cha active | `OnEnable` cho script được bật; nếu chưa `Start` thì nó được chạy trước `Update` |
| GameObject đang inactive, gọi `component.enabled = true` | Đổi cờ enabled, **chưa gọi `OnEnable`** cho đến khi GameObject active |
| Cha inactive, gọi `child.SetActive(true)` | Đổi `activeSelf` của con; **chưa hoạt động trong Hierarchy** |

Những thay đổi không làm đổi trạng thái hoạt động hiệu lực sẽ không nhất thiết tạo một cặp `OnDisable/OnEnable`. Khi thoát Play Mode hoặc biên dịch lại script trong Editor, bạn có thể thấy thêm callback liên quan reload hoặc kết thúc phiên chạy; hãy phân biệt với thao tác bật/tắt chủ động trong thí nghiệm.

## 5. Thí nghiệm trong Unity Editor: tự quan sát Console

Thí nghiệm sau dùng **hai script** để đảm bảo bộ điều khiển vẫn hoạt động ngay cả khi mục tiêu bị tắt. Tạo hai file riêng, đúng tên lớp.

### 5.1. Script quan sát vòng đời: LifecycleProbe.cs

```csharp
using UnityEngine;

namespace MiniRunner.Lifecycle
{
    public sealed class LifecycleProbe : MonoBehaviour
    {
        private float _nextReportTime;

        private void Awake()
        {
            Report("Awake");
        }

        private void OnEnable()
        {
            Report("OnEnable");
        }

        private void Start()
        {
            Report("Start");
        }

        private void Update()
        {
            if (Time.time < _nextReportTime)
            {
                return;
            }

            _nextReportTime = Time.time + 2f;
            Report("Update");
        }

        private void OnDisable()
        {
            Report("OnDisable");
        }

        private void Report(string callbackName)
        {
            Debug.Log(
                $"{name}.{callbackName} | " +
                $"activeSelf={gameObject.activeSelf}, " +
                $"activeInHierarchy={gameObject.activeInHierarchy}, " +
                $"enabled={enabled}, " +
                $"isActiveAndEnabled={isActiveAndEnabled}",
                this);
        }
    }
}
```

Script chỉ ghi log khoảng mỗi 2 giây khi `Update` chạy để Console dễ đọc. Mức log này dành cho học tập; khi phát triển game thật, không nên in log dày đặc trong mỗi frame trên thiết bị đích.

### 5.2. Script điều khiển độc lập: LifecycleControls.cs

```csharp
using UnityEngine;

namespace MiniRunner.Lifecycle
{
    public sealed class LifecycleControls : MonoBehaviour
    {
        [SerializeField] private LifecycleProbe _probe;
        [SerializeField] private GameObject _enemyGroup;

        [ContextMenu("01 - Tat rieng LifecycleProbe")]
        private void DisableProbe()
        {
            if (_probe != null)
            {
                _probe.enabled = false;
            }

            PrintState();
        }

        [ContextMenu("02 - Bat lai LifecycleProbe")]
        private void EnableProbe()
        {
            if (_probe != null)
            {
                _probe.enabled = true;
            }

            PrintState();
        }

        [ContextMenu("03 - Tat EnemyGroup")]
        private void DeactivateGroup()
        {
            if (_enemyGroup != null)
            {
                _enemyGroup.SetActive(false);
            }

            PrintState();
        }

        [ContextMenu("04 - Bat EnemyGroup")]
        private void ActivateGroup()
        {
            if (_enemyGroup != null)
            {
                _enemyGroup.SetActive(true);
            }

            PrintState();
        }

        private void PrintState()
        {
            if (_probe == null || _enemyGroup == null)
            {
                Debug.LogWarning("Chua gan Probe hoac EnemyGroup.", this);
                return;
            }

            Debug.Log(
                $"Group: self={_enemyGroup.activeSelf}, " +
                $"hierarchy={_enemyGroup.activeInHierarchy}; " +
                $"Probe: enabled={_probe.enabled}, " +
                $"activeAndEnabled={_probe.isActiveAndEnabled}",
                this);
        }
    }
}
```

Các mục `[ContextMenu]` xuất hiện trong menu ngữ cảnh của component `LifecycleControls` khi dùng Inspector. Bạn cũng có thể nối các phương thức điều khiển vào UI Button nếu đổi phương thức thành `public` và cấu hình UnityEvent phù hợp.

### 5.3. Chuẩn bị scene

1. Tạo scene trống, đặt tên `LifecycleDemo`, lưu vào thư mục scene của dự án.
2. Tạo Hierarchy: `Stage` → `EnemyGroup` → `Enemy`. Thêm `SpriteRenderer` hoặc `MeshRenderer` và collider phù hợp cho `Enemy` nếu muốn quan sát hiển thị, va chạm.
3. Gắn `LifecycleProbe` lên `Enemy`. Để checkbox của `Enemy`, các cha và component đều bật.
4. Tạo một GameObject **riêng, nằm ngoài Stage**, tên `Controls`; gắn `LifecycleControls` lên nó. Kéo component `LifecycleProbe` của `Enemy` vào field `_probe`, kéo `EnemyGroup` vào field `_enemyGroup`.
5. Nhấn **Play**. Trong Inspector của `Controls`, mở menu ngữ cảnh component `LifecycleControls` để chạy các mục `01–04`. Quan sát Console sau từng thao tác.

### 5.4. Đối chiếu các lần thử

| Lần thử | Thao tác | Điều nên thấy |
| --- | --- | --- |
| A | Vào Play Mode với mọi đối tượng bật | `Awake`, `OnEnable`, `Start`, rồi log `Update` định kỳ |
| B | Chạy `01 - Tat rieng LifecycleProbe` | `OnDisable`; log `Update` dừng. Enemy và collider/renderer vẫn hoạt động |
| C | Chạy `02 - Bat lai LifecycleProbe` | `OnEnable`; log `Update` trở lại. Không có `Awake` hoặc `Start` lần hai |
| D | Chạy `03 - Tat EnemyGroup` | `EnemyGroup.activeSelf=false`; `Enemy.activeInHierarchy=false`; `OnDisable` của Probe (nếu nó đang enabled) |
| E | Khi group inactive, vẫn chạy `02 - Bat lai LifecycleProbe` | `Probe.enabled=true` nhưng `isActiveAndEnabled=false`; chưa có `Update` |
| F | Chạy `04 - Bat EnemyGroup` | `OnEnable` và `Update` tiếp tục, nếu Probe đang enabled |

Để kiểm tra ảnh hưởng của cha, bạn có thể tắt `Stage` bằng checkbox ở Hierarchy rồi quan sát: `EnemyGroup.activeSelf` vẫn có thể `true`, nhưng `EnemyGroup.activeInHierarchy` và `Enemy.activeInHierarchy` là `false`. Khi bật lại `Stage`, các đối tượng có cờ riêng `activeSelf=true` sẽ hoạt động trở lại.

## 6. Hệ quả nâng cao: coroutine, vật lý, hiển thị và trạng thái

### 6.1. Coroutine không giống Update

Đây là điểm thường gây bug khi tạm dừng AI:

- `myBehaviour.enabled = false`: Unity ngừng gọi các callback cập nhật như `Update` của Behaviour, **nhưng coroutine đã chạy trên Behaviour đó không tự dừng**.
- `myBehaviour.gameObject.SetActive(false)`: Các coroutine gắn với các MonoBehaviour của GameObject bị vô hiệu hóa sẽ bị dừng. Khi bật GameObject lại, coroutine không tự chạy tiếp từ vị trí cũ.
- `Destroy(myBehaviour)` hoặc hủy GameObject: coroutine của component bị hủy cũng dừng.

Nếu mục tiêu là dừng cả coroutine khi script bị disabled, hãy kiểm soát chủ động:

```csharp
using System.Collections;
using UnityEngine;

public sealed class HeartbeatLoop : MonoBehaviour
{
    private Coroutine _running;

    private void OnEnable()
    {
        _running = StartCoroutine(Pulse());
    }

    private void OnDisable()
    {
        if (_running != null)
        {
            StopCoroutine(_running);
            _running = null;
        }
    }

    private IEnumerator Pulse()
    {
        while (true)
        {
            Debug.Log("Pulse", this);
            yield return new WaitForSeconds(1f);
        }
    }
}
```

Ở đây mỗi lần `OnEnable`, vòng lặp mới được tạo; `OnDisable` cố ý kết thúc vòng lặp cũ. Đó là chính sách của script, **không phải hành vi tự động của `enabled=false`**. Với các coroutine bắt đầu ở nơi khác hoặc có nhiều coroutine, cần thiết kế cơ chế giữ handle và dừng cho phù hợp.

### 6.2. Muốn tắt một chức năng thì tác động đúng component

Không phải mọi nhu cầu “tắt” đều cần tắt cả GameObject:

| Mục tiêu gameplay | Cách thường phù hợp | Lý do |
| --- | --- | --- |
| Ngừng đọc input nhưng nhân vật vẫn hiển thị, còn va chạm | `PlayerInputController.enabled = false` | Chỉ dừng script điều khiển |
| Kẻ địch không AI nhưng vẫn bị tấn công | `EnemyAI.enabled = false` | Giữ renderer, collider, các hệ thống còn cần |
| Ẩn đồ họa nhưng vẫn giữ logic | `Renderer.enabled = false` | Chỉ ngăn hiển thị qua renderer đó |
| Ngừng va chạm trên một collider | `Collider.enabled = false` hoặc `Collider2D.enabled = false` | Chỉ thay đổi collider tương ứng |
| Tạm loại vật phẩm khỏi scene và kích hoạt lại sau | `pickup.SetActive(false)`, rồi `SetActive(true)` từ manager còn hoạt động | Ẩn và vô hiệu hóa toàn bộ đối tượng |
| Ẩn toàn bộ một nhóm kẻ địch trong level | `enemyGroup.SetActive(false)` | Hiệu lực lan xuống các đối tượng con |
| Tạm ẩn menu UI chứa nhiều control | `menuRoot.SetActive(false)` | Các UI control con không còn hoạt động |
| Dừng logic theo trạng thái “Pause” phức tạp | Xây chính sách tạm dừng cho từng hệ thống; có thể kết hợp `Time.timeScale`, cờ gameplay và UI | Không phải hệ thống nào cũng cần tắt GameObject |

**Không nhầm với `Time.timeScale = 0`:** cách này thay đổi thời gian mô phỏng Unity, không làm GameObject inactive và không tự tắt mọi `Update`. Khi tạm dừng game, một số UI hoặc tác vụ dùng thời gian thực vẫn cần chạy.

### 6.3. Liên hệ scene và prefab

Trong Inspector, checkbox **ở đầu GameObject** biểu thị cờ active của GameObject. Checkbox **bên cạnh tiêu đề component** (với component có hỗ trợ bật/tắt) điều chỉnh enabled riêng của component. Hai ô này có thể độc lập nhau.

Nếu một prefab `Enemy` có script `EnemyAI` đã được disabled trong prefab asset, tạo instance không tự đảm bảo `EnemyAI` chạy. Tương tự, prefab được đặt inactive sẽ chưa hoạt động trong Hierarchy cho đến khi được kích hoạt và có đủ cha active. Khi tạo pool đối tượng, thường giữ các instance ở trạng thái inactive rồi dùng manager để `SetActive(true)` khi cần. Bất cứ logic reset nào ở `OnEnable` phải chấp nhận rằng đối tượng pooled có thể bật/tắt nhiều lần mà không được tạo mới.

Đừng nhầm `SetActive(false)` với `Destroy(gameObject)`. Tắt giúp tái sử dụng instance; hủy bỏ instance (sau thời điểm Unity xử lý destroy) và reference cũ không thể dùng như một đối tượng còn sống.

## 7. Thiết kế OnEnable/OnDisable để tránh lỗi

### 7.1. Đăng ký và hủy đăng ký sự kiện cân đối

Khi một Behaviour chỉ cần nhận event lúc hoạt động, cặp `OnEnable/OnDisable` là vị trí thích hợp để đăng ký và hủy đăng ký:

```csharp
using System;
using UnityEngine;

public sealed class GameEvents : MonoBehaviour
{
    public static event Action<int> ScoreChanged;

    public static void RaiseScoreChanged(int score)
    {
        ScoreChanged?.Invoke(score);
    }
}

public sealed class ScoreListener : MonoBehaviour
{
    private void OnEnable()
    {
        GameEvents.ScoreChanged += HandleScoreChanged;
    }

    private void OnDisable()
    {
        GameEvents.ScoreChanged -= HandleScoreChanged;
    }

    private void HandleScoreChanged(int score)
    {
        Debug.Log($"Score changed: {score}", this);
    }
}
```

Đặt mỗi lớp trên vào một file `.cs` cùng tên tương ứng. Ví dụ sử dụng event `static` để minh họa vòng đăng ký. Trong dự án thật, hãy có quy tắc quản lý lifetime của event và nguồn phát (đặc biệt khi thay scene hoặc khi tắt Domain Reload trong Editor). Nếu một script **phải nhận event ngay cả khi chính nó disabled** để tự bật lại, không thể chỉ đăng ký event trong `OnEnable` của nó; cần một manager còn hoạt động hoặc chiến lược subscription khác.

### 7.2. Không nhét mọi việc vào OnEnable

Một cách phân chia trách nhiệm dễ theo dõi:

- `Awake`: lấy và kiểm tra tham chiếu, chuẩn bị dữ liệu dùng chung cho **một instance**.
- `OnEnable`: đăng ký sự kiện chỉ có hiệu lực khi active, đặt lại những biến thật sự cần reset khi bật lại, khởi động logic cần chạy lại.
- `Start`: khởi tạo một lần trước lần cập nhật đầu tiên, với các dependency đã sẵn sàng theo thiết kế.
- `OnDisable`: bỏ đăng ký sự kiện, kết thúc các hoạt động do component tự quản lý.
- `OnDestroy`: dọn tài nguyên cần xử lý khi đối tượng bị hủy vĩnh viễn, nếu có.

Ví dụ: nếu `OnEnable` luôn đặt lại `health = maxHealth`, mỗi lần AI tắt/bật sẽ hồi đầy máu cho kẻ địch. Điều đó chỉ đúng nếu đây là quy tắc của game; với “đóng băng AI trong 3 giây” thì thường không đúng. Phải chọn điểm reset dựa trên nghiệp vụ, không dựa hoàn toàn vào tên callback.

## 8. Bài thực hành vận dụng

**Đề bài:** Một game Unity có đối tượng `Robot` gồm SpriteRenderer, Collider2D, `RobotAI : MonoBehaviour` và `RobotHealth : MonoBehaviour`. Robot nằm trong `Wave01`, phía trên là `LevelRoot`. Có một manager `BattleManager` nằm ngoài `Wave01`. Hãy triển khai hai trạng thái:

1. **Stunned (choáng 2 giây):** Robot không chạy logic AI nhưng vẫn hiển thị, còn collider và có thể nhận sát thương.
2. **Hidden (tạm rút khỏi màn chơi):** Robot cùng mọi component không hoạt động; sau đó BattleManager có thể đưa Robot trở lại.

**Yêu cầu:**

- Chỉ rõ lệnh bật/tắt cho hai trạng thái và vì sao chọn phạm vi đó.
- Trong `BattleManager`, giữ tham chiếu `GameObject robot` và `RobotAI ai`. Manager phải đủ khả năng kích hoạt lại Robot ngay cả khi Robot đang inactive.
- Khi `Wave01.SetActive(false)`, dự đoán `robot.activeSelf`, `robot.activeInHierarchy` và `ai.isActiveAndEnabled`, với giả định ban đầu tất cả cờ đều `true`.
- Thêm log `OnEnable/OnDisable` cho `RobotAI` để quan sát; đảm bảo logic “choáng 2 giây” được quản lý từ một script vẫn hoạt động hoặc một timer/coroutine có lifecycle phù hợp.
- Thử thay `ai.enabled=false` bằng `robot.SetActive(false)` ở trạng thái Stunned; mô tả hiệu ứng không mong muốn đối với collider và hiển thị.

**Tự đối chiếu sau khi hoàn thành:**

- Stunned thường dùng `ai.enabled = false`, sau 2 giây bật lại bằng `ai.enabled = true`; `RobotHealth`, SpriteRenderer và Collider2D vẫn giữ trạng thái hoạt động.
- Hidden dùng `robot.SetActive(false)`, rồi manager gọi `robot.SetActive(true)` khi muốn phục hồi, **với điều kiện `Wave01` và `LevelRoot` cũng đang active**.
- Nếu `Wave01` inactive, `robot.activeSelf` có thể vẫn `true` nhưng `robot.activeInHierarchy=false` và `ai.isActiveAndEnabled=false`.
- Nếu một coroutine đếm 2 giây được chạy **trên chính `RobotAI`**, tắt `enabled` không tự dừng coroutine; khi dùng `SetActive(false)` trên Robot, coroutine đó bị dừng. Vị trí đặt timer quyết định việc có thể tiếp tục hoặc phục hồi trạng thái.

## 9. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `enabled=true` nhưng `Update` không chạy | GameObject hoặc cha inactive, script chưa được kích hoạt, có lỗi logic/biên dịch | Log `activeSelf`, `activeInHierarchy`, `isActiveAndEnabled`; xem Hierarchy và Console |
| `SetActive(true)` trên con nhưng con vẫn không xuất hiện | Một GameObject cha đang inactive | Kiểm tra lần lượt trạng thái các cha; chỉ `activeSelf` của con chưa đủ |
| Tắt AI nhưng vẫn thấy chuyển động hoặc va chạm | Animator, Rigidbody, component điều khiển khác hoặc coroutine còn hoạt động | Xác định hệ thống thực sự tạo hành vi; tắt đúng component hoặc dừng coroutine |
| Bật lại đối tượng nhưng `Start` không chạy lần nữa | `Start` chỉ chạy một lần trong lifetime của instance | Đưa logic cần lặp theo mỗi lần kích hoạt vào `OnEnable` có kiểm soát |
| Object pool gây mất dữ liệu hoặc reset máu bất ngờ | `OnEnable` được gọi mỗi lần lấy object khỏi pool | Xác định dữ liệu nào reset theo lần spawn và dữ liệu nào giữ lại |
| Không thể khôi phục một panel đã tắt | Script bật lại nằm trên chính panel bị `SetActive(false)` | Chuyển nút điều khiển/manager sang đối tượng còn active |
| Event bị gọi nhiều lần hoặc tiếp tục gọi vào listener không cần thiết | Đăng ký lặp, quên hủy đăng ký hoặc quản lý event không phù hợp lifecycle | Đăng ký/hủy tương ứng và kiểm tra số lần `OnEnable/OnDisable` |
| Coroutine vẫn chạy khi script disabled | `enabled=false` không tự dừng coroutine | Dùng `StopCoroutine` hoặc `StopAllCoroutines` theo đúng phạm vi và lifecycle mong muốn |

## 10. Ghi nhớ

**`enabled` là công tắc của một Behaviour; `SetActive` là công tắc cục bộ của GameObject, ảnh hưởng đến hiệu lực hoạt động của cả nhánh Hierarchy.** Muốn đọc tình trạng thực tế của GameObject, dùng `activeInHierarchy`; muốn đọc cờ riêng, dùng `activeSelf`; muốn biết một Behaviour thực sự active và enabled, dùng `isActiveAndEnabled`. `OnEnable/OnDisable` có thể lặp lại nhiều lần, còn `Awake/Start` thường chỉ một lần mỗi instance. Coroutine, renderer, collider và hệ thống gameplay khác cần được quản lý đúng mức ảnh hưởng để việc tạm dừng hoặc kích hoạt lại không gây lỗi.

### Tài liệu Unity chính thức

- [GameObject.SetActive — Unity Scripting API](https://docs.unity3d.com/ja/current/ScriptReference/GameObject.SetActive.html)
- [GameObject.activeSelf — Unity Scripting API](https://docs.unity3d.com/ja/current/ScriptReference/GameObject-activeSelf.html)
- [GameObject.activeInHierarchy — Unity Scripting API](https://docs.unity3d.com/ja/current/ScriptReference/GameObject-activeInHierarchy.html)
- [Behaviour.isActiveAndEnabled — Unity Scripting API](https://docs.unity3d.com/ja/current/ScriptReference/Behaviour-isActiveAndEnabled.html)
- [MonoBehaviour.OnEnable — Unity Scripting API](https://docs.unity3d.com/jp/current/ScriptReference/MonoBehaviour.OnEnable.html)
- [MonoBehaviour.OnDisable — Unity Scripting API](https://docs.unity3d.com/kr/6000.0/ScriptReference/MonoBehaviour.OnDisable.html)
- [MonoBehaviour.StopCoroutine — Unity Scripting API](https://docs.unity3d.com/cn/current/ScriptReference/MonoBehaviour.StopCoroutine.html)
