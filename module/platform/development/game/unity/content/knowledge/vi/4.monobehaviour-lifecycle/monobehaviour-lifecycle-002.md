# Hiểu Awake, OnEnable, Start và thứ tự khởi tạo

## Mục tiêu học tập

Khi lập trình trò chơi bằng Unity, mỗi script kế thừa `MonoBehaviour` được gắn vào một **GameObject** và Unity tự gọi các phương thức vòng đời của script. Nếu hiểu sai thời điểm các phương thức này chạy, bạn dễ gặp lỗi camera chưa tìm thấy nhân vật, giao diện hiển thị máu bằng 0, sự kiện được đăng ký nhiều lần, hoặc prefab hoạt động khác khi tạo trong lúc chơi.

Sau bài học này, bạn có thể:

1. Giải thích thời điểm và số lần Unity gọi `Awake()`, `OnEnable()` và `Start()`.
2. Phân biệt trạng thái **GameObject active/inactive** với trạng thái **MonoBehaviour enabled/disabled**.
3. Xác định những gì Unity **bảo đảm** và **không bảo đảm** về thứ tự khởi tạo giữa nhiều component hoặc GameObject.
4. Chọn đúng callback để nạp tham chiếu, khởi tạo trạng thái nội bộ, đăng ký sự kiện, kết nối những đối tượng khác và bắt đầu gameplay.
5. Quan sát thứ tự thực tế bằng Console rồi áp dụng cách tổ chức code tránh phụ thuộc vào thứ tự ngẫu nhiên.

Bài nằm trong chương **MonoBehaviour** của module **GAME_UNITY**, phục vụ việc viết hành vi C# cho scene, GameObject và prefab. Các nguyên tắc cũng quan trọng với camera, vật lý, âm thanh, quản lý tài nguyên và các script kiểm soát hiệu năng trên thiết bị đích.

> Nội dung dựa vào tài liệu vòng đời `MonoBehaviour` của Unity 6, gồm [Event function execution order](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/managing-update-order/execution-order), [Awake](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/monobehaviour/awake) và [OnEnable](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/monobehaviour/onenable). Với project dùng Editor khác, hãy chọn phiên bản tương ứng khi mở tài liệu.

---

## 1. MonoBehaviour có vòng đời như thế nào?

Trong Unity, viết một class kế thừa `MonoBehaviour` rồi gắn nó lên GameObject tạo thành một **script component**. Unity quản lý việc tạo, kích hoạt, cập nhật và hủy component; bạn đặt logic vào những **event function** có tên và chữ ký Unity nhận diện. Không tự gọi các callback đó để mô phỏng engine.

Ví dụ tối giản:

~~~csharp
using UnityEngine;

public class PlayerSetup : MonoBehaviour
{
    private Rigidbody2D body;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void OnEnable()
    {
        Debug.Log("PlayerSetup được kích hoạt.", this);
    }

    private void Start()
    {
        Debug.Log("PlayerSetup sẵn sàng cho gameplay.", this);
    }
}
~~~

Unity tự gọi những hàm trên khi component đi qua các mốc vòng đời tương ứng. Không cần viết một hàm `main()` hoặc gọi `Awake()` từ `Start()`.

Với một **GameObject đang active trong scene** và **component đã enabled**, trình tự khởi tạo thông thường của **chính instance đó** là:

~~~mermaid
flowchart TD
    Init["GameObject/component được khởi tạo"]
    Awake["Awake() — 1 lần"]
    Enable{"GameObject active trong Hierarchy<br/>và component enabled?"}
    OnEnable["OnEnable() — mỗi lần chuyển sang enabled + active"]
    Start["Start() — 1 lần, trước Update đầu tiên"]
    Updates["Update()/các callback gameplay khi thích hợp"]
    Disabled["Không chạy OnEnable/Start/Update<br/>khi chưa đủ điều kiện"]
    Init --> Awake
    Awake --> Enable
    Enable -- Có --> OnEnable --> Start --> Updates
    Enable -- Không --> Disabled
~~~

Sơ đồ chỉ mô tả **một component** ở khởi tạo lần đầu. Với GameObject bắt đầu **inactive**, `Awake` cũng bị hoãn đến khi đối tượng trở thành active trong Hierarchy; ở phần sau sẽ tách rõ các trường hợp và các lần bật/tắt tiếp theo.

## 2. So sánh Awake, OnEnable và Start

| Callback | Khi nào được gọi? | Số lần trong đời một instance | Dùng thích hợp cho |
| --- | --- | --- | --- |
| `Awake()` | Khi Unity khởi tạo instance script trên GameObject active trong Hierarchy; nếu GameObject chưa active, thường chờ tới lần đầu được kích hoạt. | **Một lần**. | Lấy component cùng GameObject bằng `GetComponent`, gán trạng thái ban đầu, kiểm tra tham chiếu serialized và thiết lập dữ liệu nội bộ. |
| `OnEnable()` | Mỗi khi component chuyển sang trạng thái **enabled** trong một GameObject **active trong Hierarchy**. | Có thể **nhiều lần**. | Đăng ký event, bắt đầu nhận thông báo và bật những tác vụ cần tồn tại trong thời gian active. |
| `Start()` | Khi component đã enabled và active, trước `Update` đầu tiên của component; luôn sau `Awake`. | **Một lần**, nếu component từng đủ điều kiện chạy. | Khởi tạo phụ thuộc dữ liệu `Awake` của các script khác trong cùng đợt nạp scene, kết nối gameplay, hiển thị trạng thái ban đầu. |

Một số điểm cần nhớ:

- `Awake` **vẫn được gọi** trên component có `enabled == false`, miễn GameObject của nó đang active trong Hierarchy. Chỉ tắt checkbox của **component** không ngăn `Awake`.
- `OnEnable` đòi hỏi **cả hai điều kiện**: GameObject active trong Hierarchy và component enabled. Khi một trong hai điều kiện mất đi, callback `OnDisable` được gọi đối với component đã active/enabled.
- `Start` **không lặp lại** khi bật/tắt component. Nếu component chưa từng enabled và active, `Start` sẽ đợi đến khi đủ điều kiện.
- `Awake` và `OnEnable` không hỗ trợ viết dưới dạng coroutine `IEnumerator`; `Start` có thể là coroutine nếu bạn thật sự cần chờ qua nhiều frame. Không nên dùng coroutine để giả định một script khác đã sẵn sàng nếu chưa có giao thức chờ rõ ràng.
- Cả ba callback không phải hàm khởi tạo C# thông thường. **Tránh dùng constructor của MonoBehaviour để phụ thuộc vào dữ liệu Inspector/Unity object**, vì Unity kiểm soát giai đoạn tạo và deserialize component.

### 2.1. Awake: chuẩn bị trạng thái riêng

`Awake` phù hợp với công việc **độc lập với thứ tự của các GameObject khác**, ví dụ lấy `Rigidbody2D` trên cùng GameObject, gán giá trị máu ban đầu hoặc tạo cấu trúc dữ liệu dùng nội bộ.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public class PlayerMotor : MonoBehaviour
{
    [SerializeField] private float moveSpeed = 5f;
    private Rigidbody2D body;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
        moveSpeed = Mathf.Max(0f, moveSpeed);
    }
}
~~~

`[RequireComponent]` giúp Unity yêu cầu component `Rigidbody2D` trên GameObject được gắn script, còn `GetComponent` giúp script nắm tham chiếu sớm. `Awake` không phải nơi lý tưởng để gọi “GameManager đã khởi tạo xong chưa?” rồi mặc định có, vì `Awake` của GameManager trên đối tượng khác **có thể chưa chạy**.

### 2.2. OnEnable: kết nối trong thời gian hoạt động

`OnEnable` chạy mỗi khi component hoạt động trở lại; vì vậy nó phù hợp cho các đăng ký ngắn hạn. Nếu script đăng ký một event trong `OnEnable`, thông thường hãy gỡ đăng ký trong `OnDisable`.

~~~csharp
using UnityEngine;

public class PauseListener : MonoBehaviour
{
    private void OnEnable()
    {
        Application.focusChanged += OnFocusChanged;
    }

    private void OnDisable()
    {
        Application.focusChanged -= OnFocusChanged;
    }

    private void OnFocusChanged(bool hasFocus)
    {
        Debug.Log("Ứng dụng có focus: " + hasFocus, this);
    }
}
~~~

Ví dụ trên dùng event của `Application` để không lệ thuộc vào một GameObject khác. Nhờ cặp `OnEnable/OnDisable`, khi component được bật lại, nó đăng ký đúng một lần cho mỗi chu kỳ hoạt động, thay vì tích lũy nhiều callback.

**Lưu ý:** không phải mọi event nên đăng ký ở `OnEnable`. Nếu bạn cần tiếp tục nhận thông báo cả khi component bị disabled, hãy thiết kế vòng đời subscription khác, ví dụ quản lý trong `Awake/OnDestroy` với quy tắc rõ ràng; tránh đăng ký chồng chéo.

### 2.3. Start: dùng sau đợt Awake của scene

`Start` có ích khi script cần **đọc trạng thái mà một script khác khởi tạo trong `Awake`**. Với các đối tượng đã active và thuộc cùng scene được nạp ban đầu, Unity gọi `Awake` và `OnEnable` của chúng trước các `Start`. Tuy nhiên, đừng suy ra thứ tự `Start` giữa hai script.

~~~csharp
using UnityEngine;

public class PlayerCameraFollower : MonoBehaviour
{
    [SerializeField] private PlayerMotor target;

    private void Awake()
    {
        if (target == null)
        {
            Debug.LogError("Chưa gán PlayerMotor trong Inspector.", this);
        }
    }

    private void Start()
    {
        if (target == null)
            return;

        // Lúc này PlayerMotor trên GameObject active ban đầu
        // đã có cơ hội chạy Awake() để nạp Rigidbody2D.
        Debug.Log("Camera có target: " + target.name, this);
    }
}
~~~

Trong ví dụ, **tham chiếu `target` được gán từ Inspector**, không tìm GameObject theo thứ tự tùy ý. Nếu target chỉ được tạo **sau khi scene đã chạy**, bị giữ inactive hoặc được tải theo một scene khác, `Start` của camera **không bảo đảm** target đã được khởi tạo; khi đó cần cơ chế báo “đã sẵn sàng” riêng.

## 3. Hai công tắc hoạt động dễ bị nhầm

Một GameObject và component MonoBehaviour có trạng thái độc lập:

- `gameObject.activeSelf`: trạng thái bật/tắt được đặt trực tiếp trên GameObject bằng checkbox hoặc `SetActive`.
- `gameObject.activeInHierarchy`: trạng thái hoạt động **thực tế trong Hierarchy**; có thể là `false` dù `activeSelf == true`, chẳng hạn khi GameObject cha đang inactive.
- `enabled`: checkbox kích hoạt của chính component `Behaviour`, có thể đặt bằng code hoặc Inspector.
- `isActiveAndEnabled`: thuộc tính của Behaviour cho biết component vừa enabled **và** GameObject thực sự active.

Khi điều khiển vòng đời, nên nhìn vào `activeInHierarchy` hoặc `isActiveAndEnabled`, thay vì chỉ đọc `activeSelf`.

### Bảng tình huống khởi tạo

Xét một component **mới**, chưa từng gọi callback, được đặt sẵn trong scene lúc bắt đầu Play Mode:

| GameObject active trong Hierarchy? | Component enabled? | Điều gì diễn ra khi khởi động? |
| --- | --- | --- |
| **Có** | **Có** | `Awake → OnEnable → Start` (với `Start` trước `Update` đầu tiên, có thể không chạy ngay trong cùng lời gọi tạo object). |
| **Có** | **Không** | `Awake` vẫn chạy; `OnEnable` và `Start` đợi đến khi component enabled. |
| **Không** | **Có** | Chưa gọi `Awake/OnEnable/Start`. Khi GameObject lần đầu active: `Awake → OnEnable` rồi `Start` trước `Update`. |
| **Không** | **Không** | Chưa gọi callback. Khi GameObject active: `Awake`; khi component cũng enabled: `OnEnable`, sau đó `Start`. |

**Đối tượng cha cũng ảnh hưởng:** dù một prefab con có `activeSelf == true`, nếu cha inactive thì `activeInHierarchy == false`, nên các callback gắn với trạng thái active sẽ không chạy như đối tượng đang bật.

### Bật/tắt sau khi Start đã chạy

Giả sử `PlayerMotor` đã chạy đủ `Awake`, `OnEnable` và `Start`:

1. `playerMotor.enabled = false` → `OnDisable` (và ngừng nhận các callback gameplay yêu cầu enabled).
2. `playerMotor.enabled = true` → `OnEnable`, **không gọi lại `Awake` hay `Start`**.
3. `playerGameObject.SetActive(false)` → `OnDisable` nếu đang active/enabled.
4. `playerGameObject.SetActive(true)` → `OnEnable` nếu component đang enabled; `Awake` và `Start` không chạy lại.

Khi đối tượng bị hủy rồi **Instantiate một instance mới**, instance mới lại có vòng đời riêng; đó là lý do game dùng **object pooling** (tắt/bật prefab để tái sử dụng) cần reset những trạng thái **theo mỗi lần tái sử dụng** ở vị trí thích hợp, thay vì mong `Awake` hoặc `Start` chạy lại.

## 4. Chính xác Unity bảo đảm thứ tự nào?

### 4.1. Trên cùng một MonoBehaviour instance

Trong khởi tạo thông thường của script active/enabled:

~~~text
Awake()  →  OnEnable()  →  Start()  →  Update() đầu tiên
  1 lần      mỗi lần bật     1 lần       theo từng frame
~~~

Nếu chưa đủ điều kiện hoạt động thì một số mốc bị **hoãn**, không phải Unity bỏ toàn bộ vòng đời. `Start` chỉ chạy một lần sau khi script được kích hoạt đủ điều kiện; `OnEnable` có thể xuất hiện nhiều lần trong vòng đời.

### 4.2. Giữa nhiều GameObject/component trong scene

Giả sử trong một scene có hai GameObject đã active: `Player` chứa `PlayerMotor` và `GameManager` chứa `GameManagerController`.

Unity **không bảo đảm**:

~~~text
PlayerMotor.Awake() luôn trước GameManagerController.Awake()
PlayerMotor.OnEnable() luôn sau GameManagerController.Awake()
PlayerMotor.Start() luôn trước GameManagerController.Start()
~~~

Các thứ tự cụ thể phía trên có thể đổi giữa lần chạy, bản build, Editor, hoặc khi bạn thêm scene/prefab khác. Unity bảo đảm **các `Awake` và `OnEnable` của những đối tượng active trong scene được nạp ban đầu xảy ra trước các `Start` của đợt đó**, nhưng **`OnEnable` của object A vẫn có thể chạy trước `Awake` của object B**.

Ví dụ hai chuỗi dưới đây đều minh họa thứ tự hợp lệ của callback trong đợt khởi tạo ban đầu:

~~~text
Lần X:
Player.Awake → Player.OnEnable → Manager.Awake → Manager.OnEnable
             → Manager.Start → Player.Start

Lần Y:
Manager.Awake → Manager.OnEnable → Player.Awake → Player.OnEnable
              → Player.Start → Manager.Start
~~~

Điều không đổi là **trên từng instance**, `Awake` đứng trước `OnEnable`, và cả hai đứng trước `Start` của instance đó khi nó được kích hoạt bình thường. **Không cần và không nên đoán** object nào chạy trước để thiết kế gameplay.

### 4.3. Khi Instantiate prefab lúc runtime

Nếu gọi `Instantiate(prefab)` để tạo **GameObject active** trong lúc chơi, `Awake` và `OnEnable` của instance mới được gọi trong quá trình tạo/khởi tạo nó; `Start` chạy trước `Update` đầu tiên của instance khi nó enabled. Không dùng `Start` như bước bắt buộc phải hoàn thành ngay tại thời điểm `Instantiate` trả về.

Nếu prefab được tạo **inactive** hoặc nằm dưới một parent inactive, `Awake` có thể đợi tới lần đầu `activeInHierarchy` chuyển thành `true`.

Tình huống thường sai:

~~~csharp
GameObject enemy = Instantiate(enemyPrefab);

// Không nên giả định rằng Start() của các script trên enemy
// đã hoàn thành ngay lúc dòng Instantiate trả về.
~~~

Nếu script tạo quái cần đặt vị trí, đội, sức mạnh hoặc trạng thái trước khi quái hoạt động, hãy dùng phương thức khởi tạo tường minh như `Initialize(config)`, kết hợp prefab inactive và chỉ kích hoạt khi đã cấu hình xong. Hoặc để dependency được gán từ serialized field/prefab và xây cơ chế báo “Ready” sau khi mọi bước bất đồng bộ hoàn tất.

### 4.4. Khi load scene cộng dồn hoặc tải tài nguyên bất đồng bộ

Với **additive scene loading**, Addressables hoặc quy trình spawn/network runtime, các object được bổ sung **sau** đợt nạp ban đầu. `Start` của script tồn tại từ trước có thể đã chạy **trước** khi những object mới được tạo. Cần cơ chế phối hợp như:

- Đăng ký thông báo sceneLoaded hoặc sự kiện service/prefab sẵn sàng.
- Tiêm tham chiếu bằng phương thức `Initialize` hoặc qua factory/spawner.
- Chờ một điều kiện rõ ràng (ví dụ cờ `IsInitialized` hoặc tác vụ khởi tạo).
- Đặt test tái hiện việc spawn, unload/reload scene và bật/tắt nhiều lần.

Không diễn dịch quy tắc “mọi Awake trước mọi Start” thành **mọi đối tượng sẽ tồn tại trong toàn bộ trò chơi**. Quy tắc đó có phạm vi theo đợt khởi tạo/nạp scene.

## 5. Thực hành quan sát callback bằng Unity Console

Bài thực hành không cần package riêng; chỉ cần một dự án Unity có C# và scene.

### 5.1. Viết script ghi log

Tạo file `LifecycleProbe.cs` với nội dung:

~~~csharp
using UnityEngine;

public class LifecycleProbe : MonoBehaviour
{
    [SerializeField] private string label = "Probe";

    private void Awake()
    {
        Log("Awake");
    }

    private void OnEnable()
    {
        Log("OnEnable");
    }

    private void Start()
    {
        Log("Start");
    }

    private void OnDisable()
    {
        Log("OnDisable");
    }

    private void OnDestroy()
    {
        Log("OnDestroy");
    }

    private void Log(string callbackName)
    {
        Debug.Log(
            label + " | " + callbackName +
            " | frame=" + Time.frameCount +
            " | activeInHierarchy=" + gameObject.activeInHierarchy +
            " | enabled=" + enabled,
            this);
    }
}
~~~

**Cách chạy:**

1. Tạo scene có hai GameObject, đặt tên `Player` và `Camera`.
2. Gắn `LifecycleProbe` lên mỗi GameObject; đặt `label` tương ứng trong Inspector.
3. Đảm bảo cả hai GameObject và hai component đều enabled, bấm Play.
4. Quan sát Console. Tìm những sự kiện được gọi một lần và những sự kiện có thể gọi nhiều lần.
5. Trong Play Mode, thử tắt/bật checkbox **component**, rồi tắt/bật **GameObject**; ghi sự kiện phát sinh.
6. Dừng và chạy Play lại; đối chiếu log nhưng **không kết luận** thứ tự giữa Player và Camera là quy tắc cố định.

Có thể thấy một chuỗi đại diện như:

~~~text
Player | Awake | frame=0 ...
Player | OnEnable | frame=0 ...
Camera | Awake | frame=0 ...
Camera | OnEnable | frame=0 ...
Camera | Start | frame=0 ...
Player | Start | frame=0 ...
~~~

Đây là **một ví dụ có thể xảy ra**, không phải thứ tự được bảo đảm cho hai GameObject. Giá trị `frame` cụ thể phụ thuộc thời điểm và cách bạn chạy scene.

### 5.2. Đối chiếu các thử nghiệm

| Thử nghiệm | Điều cần quan sát và giải thích |
| --- | --- |
| Tắt checkbox **component** từ trước Play, GameObject vẫn active. | `Awake` chạy; `OnEnable/Start` chưa chạy. Bật component để kiểm tra chúng xuất hiện sau đó. |
| GameObject **inactive** từ trước Play, component enabled. | Chưa có `Awake/OnEnable/Start`; bật GameObject để kích hoạt vòng đời đầu tiên. |
| GameObject active nhưng **parent inactive**. | `activeSelf` có thể `true` còn `activeInHierarchy` là `false`; callback chờ parent được kích hoạt. |
| Bật/tắt component nhiều lần sau `Start`. | `OnEnable` và `OnDisable` lặp lại; `Awake` và `Start` không lặp lại. |
| Hủy object rồi tạo instance prefab khác. | Instance mới có `Awake` và `Start` riêng khi đạt điều kiện; đối tượng cũ có callback dọn dẹp tương ứng. |
| Gắn script vào hai object cùng loại và đổi thứ tự trong Hierarchy. | Không có bảo đảm thay đổi thứ tự trong Hierarchy tạo ra thứ tự callback ổn định. |

**Lưu ý khi đo đạc:** `Debug.Log` gây chi phí ở runtime và có thể làm nhiễu hiệu năng, nhất là khi gọi trong `Update`. Dùng log trong bài học và khi chẩn đoán, rồi tắt/bỏ trên build đo FPS, CPU và bộ nhớ.

## 6. Ví dụ thực tế: PlayerHealth và giao diện thanh máu

Giả sử game có một nhân vật với `PlayerHealth` và giao diện `HealthDisplay`. Đầu tiên phải xác định ai tạo dữ liệu, ai lắng nghe sự kiện và khi nào có thể đọc giá trị khởi tạo.

### 6.1. Thành phần quản lý máu

Tạo `PlayerHealth.cs`:

~~~csharp
using System;
using UnityEngine;

public class PlayerHealth : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int CurrentHealth { get; private set; }
    public event Action<int> HealthChanged;

    private void Awake()
    {
        // Khởi tạo trạng thái riêng, không cần Awake của object khác.
        CurrentHealth = maxHealth;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0)
            return;

        int next = Mathf.Max(0, CurrentHealth - amount);
        if (next == CurrentHealth)
            return;

        CurrentHealth = next;
        HealthChanged?.Invoke(CurrentHealth);
    }
}
~~~

`Awake` đặt `CurrentHealth` từ một field đã được Unity deserialize. Phương thức `TakeDamage` cập nhật giá trị rồi thông báo cho listener; không tự bắt gameplay phải chạy trong `Awake`.

### 6.2. Thành phần lắng nghe

Tạo `HealthDisplay.cs` rồi gắn lên một GameObject UI đang active; kéo GameObject có `PlayerHealth` vào trường `playerHealth` của Inspector:

~~~csharp
using UnityEngine;

public class HealthDisplay : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;

    private bool hasStarted;

    private void Awake()
    {
        if (playerHealth == null)
        {
            Debug.LogError("Hãy gán PlayerHealth trong Inspector.", this);
        }
    }

    private void OnEnable()
    {
        if (playerHealth == null)
            return;

        // Đăng ký ở đây; không vội đọc trạng thái của object khác.
        playerHealth.HealthChanged += ShowHealth;

        // Khi bật lại sau lần Start đầu, đồng bộ với giá trị mới nhất.
        if (hasStarted)
            ShowHealth(playerHealth.CurrentHealth);
    }

    private void Start()
    {
        hasStarted = true;

        // Với hai object active từ đầu scene,
        // PlayerHealth.Awake đã chạy trước giai đoạn Start.
        if (playerHealth != null)
            ShowHealth(playerHealth.CurrentHealth);
    }

    private void OnDisable()
    {
        if (playerHealth != null)
            playerHealth.HealthChanged -= ShowHealth;
    }

    private void ShowHealth(int value)
    {
        Debug.Log("Máu hiện tại: " + value, this);
        // Trong game thật, cập nhật Slider/Text/UI ở đây.
    }
}
~~~

**Tại sao chia trách nhiệm như vậy?**

1. `PlayerHealth.Awake` tạo trạng thái riêng của nhân vật.
2. `HealthDisplay.OnEnable` đăng ký nhận sự kiện mà **không giả định** `PlayerHealth.Awake` đã chạy trước đó. Điều này tránh phụ thuộc vào thứ tự không bảo đảm giữa hai GameObject.
3. `HealthDisplay.Start` đọc giá trị ban đầu sau khi các đối tượng active trong scene đã trải qua đợt `Awake`.
4. `HealthDisplay.OnDisable` gỡ callback để không phát sinh đăng ký lặp.
5. Khi giao diện được bật lại **sau Start**, `OnEnable` đồng bộ ngay giá trị máu hiện tại mà không trông chờ `Start` chạy lần thứ hai.

**Giới hạn của ví dụ:** `playerHealth` phải tham chiếu đến nhân vật tồn tại và active trong đợt khởi tạo ban đầu. Nếu bạn spawn nhân vật sau khi scene đã chạy, hoặc nhân vật còn inactive, không thể dựa vào `Start` của UI để lấy trạng thái đã khởi tạo. Trong trường hợp đó, nên có phương thức `Bind(PlayerHealth player)` được gọi **sau khi spawner xác nhận nhân vật sẵn sàng**; `Bind` sẽ gỡ subscription của player cũ, gắn subscription của player mới và cập nhật UI. Đây là ví dụ về **giao thức khởi tạo tường minh**.

## 7. Khi thật sự cần kiểm soát thứ tự giữa nhiều script

Đôi khi bạn có hai **loại** `MonoBehaviour` mà một loại bắt buộc phải cập nhật trước loại kia. Unity cung cấp hai cách điều chỉnh thứ tự:

### 7.1. Script Execution Order trong Project Settings

Vào **Edit > Project Settings > Script Execution Order** (tùy phiên bản Unity). Thêm **lớp script** rồi đặt giá trị thứ tự; giá trị thấp hơn được chạy trước giá trị cao hơn đối với các event Unity áp dụng quy tắc này. Ví dụ:

| Script class | Order minh họa |
| --- | ---: |
| `WorldBootstrap` | `-100` |
| `PlayerController` | `0` |
| `CameraFollower` | `100` |

Đây là ví dụ **cấu hình**, không phải khuyến nghị đặt số này cho mọi dự án. Công cụ này giúp ưu tiên **loại script khác nhau**. Nó **không** cho phép chọn thứ tự cố định giữa **hai instance của cùng một lớp**.

### 7.2. Thuộc tính DefaultExecutionOrder

Có thể khai báo trong mã:

~~~csharp
using UnityEngine;

[DefaultExecutionOrder(-100)]
public class WorldBootstrap : MonoBehaviour
{
    private void Awake()
    {
        Debug.Log("Bootstrap Awake", this);
    }
}
~~~

`[DefaultExecutionOrder]` thiết lập thứ tự mặc định theo **class MonoBehaviour**. Nếu class đó cũng được đặt một thứ tự khác trong giao diện **Script Execution Order**, giá trị trong **Project Settings** được ưu tiên. Thứ tự định nghĩa bằng attribute không nhất thiết hiển thị trong danh sách Script Execution Order của Editor. Xem [tài liệu Script execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/script-execution-order).

**Giới hạn quan trọng:** các callback như `OnDisable` và `OnDestroy` không được Script Execution Order kiểm soát theo cùng cách; nhiều scene được load additive cũng có quy tắc áp dụng riêng theo scene. Không nên dùng Script Execution Order để che đậy phụ thuộc vòng giữa các object hoặc để đảm bảo dịch vụ được tải bất đồng bộ đã sẵn sàng.

### 7.3. Ưu tiên khởi tạo tường minh khi phụ thuộc phức tạp

Với hệ thống combat, multiplayer, tải asset hoặc dịch vụ trực tuyến, quy trình sau thường rõ ràng hơn:

~~~text
Spawner/Bootstrap
    │
    ├─ Tạo hoặc lấy prefab, cấp đủ tham chiếu
    │
    ├─ Initialize(config) cho những hệ thống phụ thuộc
    │
    ├─ Chờ tài nguyên/điều kiện sẵn sàng nếu cần
    │
    └─ Activate/StartGameplay, phát sự kiện Ready
~~~

Như vậy, bạn kiểm soát được **điều kiện dữ liệu sẵn sàng**, kể cả khi nhân vật được tạo giữa trận, tải bằng Addressables hoặc nằm trong scene cộng dồn. `Awake/OnEnable/Start` vẫn thực hiện công việc đúng với vai trò của chúng, còn quy trình nghiệp vụ được điều phối riêng.

## 8. Các lỗi thường gặp và cách gỡ

| Hiện tượng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| `NullReferenceException` trong `OnEnable` khi đọc dữ liệu của GameManager | `OnEnable` của object này có thể chạy trước `Awake` của GameManager khác. | Chỉ đăng ký khi OnEnable; đọc trạng thái sau đợt Awake bằng Start hoặc qua sự kiện/khởi tạo tường minh. |
| `Awake` vẫn in log dù đã bỏ chọn checkbox component | Component disabled không ngăn `Awake` nếu GameObject active. | Xác định bạn đã tắt **component** hay toàn bộ **GameObject**. |
| `Start` không in log | Component chưa enabled hoặc GameObject/parent chưa active; script chưa từng đủ điều kiện. | Kiểm tra `enabled`, `activeInHierarchy` và lỗi Console. |
| `Start` không in log lần thứ hai khi mở lại UI | `Start` chỉ chạy một lần trên instance. | Đặt logic cần lặp lại trong `OnEnable` hoặc một phương thức reset/refresh tường minh. |
| UI nhận một sự kiện 2–3 lần | Đăng ký nhiều lần mà không gỡ đăng ký. | Ghép `OnEnable` với `OnDisable` và kiểm tra vòng đời listener. |
| Quái lấy sai cấu hình khi spawn runtime | Tưởng `Start` chạy xong ngay khi `Instantiate` trả về. | Chuyển sang `Initialize(config)` và kích hoạt khi sẵn sàng. |
| Game chạy đúng trong Editor nhưng lỗi khi đổi scene, bật/tắt prefab | Phụ thuộc vào thứ tự ngẫu nhiên của callback hoặc giả định scene đã load đủ. | Dùng tham chiếu Inspector, khởi tạo tường minh, test với scene additive và inactive prefab. |
| Xử lý khởi tạo lặp tốn thời gian, game lag lúc tạo nhiều prefab | Làm công việc nặng trong `Awake`/`OnEnable` trên nhiều instance cùng frame. | Đo bằng Profiler, cache/thực hiện theo lô hoặc chia việc hợp lý; không biến `Awake` thành tác vụ tải nặng mặc định. |

### Những nhầm lẫn nên tránh

- **“Awake chạy trước OnEnable của mọi script.”** Unity chỉ bảo đảm thứ tự trên **cùng instance**; giữa các GameObject có thể xen kẽ.
- **“Start chạy sau Start của mọi script khác.”** Không có bảo đảm đó.
- **“Tắt script là Awake không chạy.”** Sai nếu GameObject vẫn active khi instance được khởi tạo.
- **“OnEnable chỉ chạy một lần.”** Sai; bật/tắt component, GameObject hoặc parent có thể làm callback lặp lại.
- **“Start tự xử lý mọi dependency giữa các scene.”** Sai nếu dependency được spawn/tải sau đó hoặc còn inactive.
- **“Lấy thứ tự trong Hierarchy làm thứ tự chạy.”** Unity không cam kết như vậy.
- **“Đổi thứ tự script trong Inspector là đủ.”** Vị trí component trong Inspector không phải hợp đồng tổng quát để khởi tạo dependency.

## 9. Bài thực hành

### Đề bài: kiểm tra vòng đời của prefab cửa tự động

Bạn làm game 3D có một prefab **Door** gồm collider, âm thanh mở cửa và script `DoorController : MonoBehaviour`. Game có UI cho phép bật/tắt cửa; một `LevelManager` sẽ đặt trạng thái cửa ban đầu. Hãy thiết kế cấu trúc khởi tạo cho các tình huống:

1. Door active từ lúc scene được nạp.
2. Door được đặt inactive trong Hierarchy rồi bật sau 5 giây.
3. Door đang active nhưng `DoorController.enabled == false`; sau đó bật component.
4. Người chơi đóng/mở cửa nhiều lần bằng cách `SetActive`; không được đăng ký sự kiện trùng lặp.
5. LevelManager tạo Door bằng `Instantiate` trong lúc gameplay đã chạy; trạng thái cửa cần được cấu hình **trước khi bắt đầu nhận input**.

**Yêu cầu nộp:**

- Một bảng dự đoán số lần `Awake/OnEnable/Start/OnDisable` của **một instance Door** trong từng trường hợp, với giả định rõ ràng về số lần bật/tắt và thời điểm bắt đầu.
- Script log có `Time.frameCount` để quan sát trong Console.
- Giải thích callback dùng để cache `AudioSource`, đăng ký/bỏ đăng ký input, và nhận cấu hình từ LevelManager.
- Đề xuất cách sử dụng `Initialize(doorConfig)` cho Door tạo runtime để tránh phụ thuộc vào thời điểm `Start`.
- Kết quả so sánh giữa dự đoán và log thực tế.

**Gợi ý tự đối chiếu:**

- `GetComponent<AudioSource>()` trong `Awake` có thể chuẩn bị tham chiếu nội bộ; tắt component không nhất thiết ngăn `Awake`.
- Subscription trong `OnEnable` phải có phần gỡ tương ứng trong `OnDisable` nếu listener chỉ hoạt động khi cửa được bật.
- `Start` chỉ chạy tối đa một lần trên mỗi instance; bật/tắt sau đó không lặp `Start`.
- Với prefab inactive từ đầu, `Awake` thường chờ đến lần đầu prefab active; với script disabled trên GameObject active, `Awake` vẫn có thể chạy.
- Cấu hình do LevelManager cung cấp cho Door sinh tại runtime cần giao thức rõ ràng; không dựa vào giả thiết rằng `Start` của Door hoàn tất ngay sau `Instantiate`.
- Không tự bịa thứ tự giữa `DoorController` và `LevelManager`; dùng bằng chứng Console và điều kiện sẵn sàng.

## 10. Tóm tắt cần nhớ

| Tình huống cần xử lý | Vị trí ưu tiên |
| --- | --- |
| Khởi tạo field và cache component của **chính GameObject** | `Awake` |
| Đăng ký event khi component có hiệu lực | `OnEnable` |
| Gỡ đăng ký khi component mất hiệu lực | `OnDisable` |
| Đọc trạng thái từ các component **active trong đợt nạp scene ban đầu** đã chạy `Awake` | `Start` |
| Reset dữ liệu **mỗi lần object pool tái sử dụng** | `OnEnable` hoặc một phương thức `ResetForReuse` được gọi rõ ràng |
| Thiết lập phụ thuộc của prefab spawn lúc runtime, scene additive hoặc asset tải trễ | `Initialize(...)`, sự kiện Ready hoặc quy trình phối hợp tường minh |
| Cần ưu tiên thứ tự callback giữa **các lớp script khác nhau** | Script Execution Order hoặc `[DefaultExecutionOrder]`, dùng tiết chế |

Mỗi callback có một vai trò riêng: **`Awake` cho trạng thái nội bộ một lần; `OnEnable` cho lúc component tham gia hoạt động; `Start` cho lần bắt đầu gameplay đầu tiên khi script đã enabled**. Cốt lõi của thứ tự khởi tạo an toàn là chỉ dựa vào những bảo đảm được Unity công bố và chủ động phối hợp các dependency vượt ngoài bảo đảm đó.

## Tài liệu tham khảo chính thức

1. Unity, [Event function execution order — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/managing-update-order/execution-order): sơ đồ vòng đời, thứ tự và giới hạn.
2. Unity, [MonoBehaviour.Awake — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/monobehaviour/awake): các điều kiện kích hoạt `Awake`, component disabled, thứ tự giữa nhiều GameObject.
3. Unity, [MonoBehaviour.OnEnable — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/monobehaviour/onenable): trường hợp enabled/active và quan hệ với `Awake`, `Start`.
4. Unity, [MonoBehaviour.Start — Unity 6](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/monobehaviour/start): thời điểm trước Update đầu tiên, chỉ một lần, coroutine.
5. Unity, [Script execution order — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/script-execution-order): kiểm soát thứ tự giữa các lớp script và giới hạn.
6. Unity, [MonoBehaviour components — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/get-started/fundamental-unity-types/class-mono-behaviour): vai trò của MonoBehaviour và lưu ý không dùng constructor để khởi tạo như component thông thường.

> Đối với ứng dụng đã phát hành, sau khi thay đổi logic khởi tạo hãy kiểm thử trên scene/prefab thực tế và thiết bị đích; lỗi vòng đời có thể chỉ xuất hiện khi tải bất đồng bộ, chuyển scene hoặc tái sử dụng đối tượng nhiều lần.
