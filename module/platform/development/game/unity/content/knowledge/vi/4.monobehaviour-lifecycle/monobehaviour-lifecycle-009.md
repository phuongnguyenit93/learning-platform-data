# Kiểm tra hành vi MonoBehaviour khi đổi scene, tải lại hoặc dùng object pool

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi với scene, GameObject, prefab, C# và `MonoBehaviour`; sau đó tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một lỗi thường khó thấy là GameObject hoạt động đúng trong lần xuất hiện đầu tiên nhưng sai khi **chuyển scene**, **tải lại scene** hoặc **được tái sử dụng từ object pool**.

Bài học thuộc chương **MonoBehaviour** này giúp bạn:

- Xác định callback nào được gọi khi tạo, kích hoạt, vô hiệu hóa và hủy đối tượng.
- Phân biệt **tải lại scene**, **bắt đầu lại Play Mode trong Editor** và **tái sử dụng cùng một instance trong pool**.
- Thiết kế thử nghiệm có log để nhận biết `Awake`, `OnEnable`, `Start`, `OnDisable`, `OnDestroy` và cập nhật theo frame.
- Quản lý đúng vòng đời của đăng ký sự kiện, coroutine, dữ liệu trạng thái, tham chiếu scene và đối tượng tồn tại qua nhiều scene.
- Lập bảng kỳ vọng, tái hiện lỗi, xác minh trên player build và kiểm tra chi phí CPU/bộ nhớ khi dùng pooling.

## 1. Bắt đầu từ danh tính và vòng đời của đối tượng

Có ba sự kiện dễ bị nhầm là cùng một kiểu “reset game”:

1. **Đổi hoặc tải lại scene:** khi dùng `SceneManager.LoadScene(..., LoadSceneMode.Single)`, Unity thay nội dung scene được tải và thông thường hủy các GameObject thuộc scene cũ. Mỗi GameObject mới trong scene được nạp có **vòng đời mới**. Đối tượng được giữ bằng `DontDestroyOnLoad` là ngoại lệ.
2. **Vô hiệu hóa rồi bật lại GameObject:** `SetActive(false)` rồi `SetActive(true)` thường **giữ nguyên instance**. Những field trạng thái và component còn đó; việc kích hoạt lại không tạo một đối tượng mới.
3. **Trả vào object pool rồi lấy ra:** thường cũng là `SetActive(false/true)` trên **cùng instance**. `Awake` và `Start` không được chạy lại cho mỗi lần mượn nếu trước đó chúng đã chạy; người viết pool phải chủ động reset dữ liệu của lần sử dụng mới.

Thử nghiệm phải phân biệt **đối tượng tồn tại bao lâu** và **đối tượng được phép xử lý trong khoảng nào**. `MonoBehaviour.enabled` và `GameObject.activeInHierarchy` là hai trạng thái khác nhau.

### Bảng callback cần nhớ

| Callback / trạng thái | Ý nghĩa và thời điểm thường gặp | Có gọi lại khi re-enable cùng instance? |
| --- | --- | --- |
| `Awake()` | Khởi tạo lần đầu của instance khi được đưa vào vòng đời hoạt động; một số object đang inactive sẽ trì hoãn callback cho đến khi active | **Không**; mỗi instance thông thường một lần |
| `OnEnable()` | Khi component **đang enabled** trở thành active trong hierarchy | **Có**, mỗi lần chuyển sang trạng thái đủ điều kiện |
| `Start()` | Trước lần `Update` đầu khi script được kích hoạt, nếu chưa chạy `Start` | **Không** sau lần đầu; có thể bị trì hoãn nếu chưa active/enabled |
| `Update()` | Mỗi frame khi `MonoBehaviour` enabled và GameObject active trong hierarchy | Tiếp tục khi enable trở lại |
| `FixedUpdate()` | Theo nhịp bước vật lý khi script đủ điều kiện; có thể 0, 1 hoặc nhiều lần giữa hai frame | Tiếp tục theo bước vật lý |
| `LateUpdate()` | Được gọi sau pha `Update` tương ứng khi script đủ điều kiện | Tiếp tục khi enable trở lại |
| `OnDisable()` | Khi component rời trạng thái active/enabled; cũng có thể do đối tượng bị hủy, dỡ scene hoặc tái nạp script trong Editor | Gọi khi có chuyển trạng thái phù hợp, không mặc định chỉ một lần |
| `OnDestroy()` | Khi hủy GameObject/component và điều kiện vòng đời cho phép | **Không** chỉ vì disable; thường chỉ khi thực sự bị hủy |
| `activeSelf` | Cờ active riêng của GameObject | Có thể `true` dù parent đang inactive |
| `activeInHierarchy` | Trạng thái active thực tế sau khi xét toàn bộ parent | Chỉ `true` khi chính object và mọi parent cần thiết đều active |

**Giới hạn cần hiểu:** tài liệu Unity nêu `OnDestroy` chỉ được gọi trên GameObject từng hoạt động. Không nên dựa vào `OnDestroy` của đối tượng tạo ra nhưng **chưa bao giờ active**. Không nên coi `OnDestroy` hay `OnApplicationQuit` là bảo đảm xử lý dữ liệu cuối cùng khi hệ điều hành cưỡng bức đóng ứng dụng trên điện thoại.

Trong một instance, `Awake` có trước `OnEnable` khi khởi tạo hoạt động; `Start` chạy trước lần `Update` đầu của chính script. Nhưng **thứ tự callback giữa các GameObject khác nhau** phụ thuộc hoàn cảnh, Script Execution Order và các hệ thống liên quan. Không được giả định rằng `Start` của A luôn chạy trước `Awake` của B trong mọi tình huống, đặc biệt khi tạo object động.

## 2. Tạo công cụ quan sát để không phải đoán

Tạo script `LifecycleProbe.cs` và gắn vào GameObject cần kiểm tra. Mã ghi tên scene, instance ID, frame và số lần kích hoạt để bạn phân biệt một đối tượng **mới được nạp** với một đối tượng **được tái sử dụng**.

```csharp
using UnityEngine;

public sealed class LifecycleProbe : MonoBehaviour
{
    [SerializeField] private string label = "Probe";

    private int enableCount;
    private int startCount;

    private void Awake()
    {
        Trace("Awake");
    }

    private void OnEnable()
    {
        enableCount++;
        Trace("OnEnable");
    }

    private void Start()
    {
        startCount++;
        Trace("Start");
    }

    private void OnDisable()
    {
        Trace("OnDisable");
    }

    private void OnDestroy()
    {
        Trace("OnDestroy");
    }

    private void Trace(string phase)
    {
        string sceneName = gameObject.scene.IsValid()
            ? gameObject.scene.name
            : "(no valid scene)";

        Debug.Log(
            "[Lifecycle] label=" + label +
            " id=" + GetInstanceID() +
            " phase=" + phase +
            " scene=" + sceneName +
            " frame=" + Time.frameCount +
            " activeSelf=" + gameObject.activeSelf +
            " activeInHierarchy=" + gameObject.activeInHierarchy +
            " enabled=" + enabled +
            " enableCount=" + enableCount +
            " startCount=" + startCount,
            this
        );
    }
}
```

Các số đếm là **trạng thái trong chính component**. Nếu cùng một instance được bật/tắt nhiều lần, `enableCount` tăng, nhưng `startCount` thường giữ giá trị 1 sau lần `Start` đầu. Nếu scene được nạp lại tạo đối tượng mới, các số đếm của instance mới bắt đầu lại. `GetInstanceID()` giúp phân biệt instance trong **một phiên chạy**, không phải ID bền vững để ghi save game hoặc so sánh qua nhiều lần khởi động ứng dụng.

**Cách dùng log:** mở **Window > General > Console** (vị trí menu tùy Unity version), bật hiển thị log và tránh lọc mất thông báo. Trong bài, chỉ dùng log khi xảy ra callback, không in liên tục trong `Update` vì lượng log quá lớn có thể làm sai lệch thời gian frame.

### Thí nghiệm đầu tiên: kích hoạt và vô hiệu hóa

1. Tạo scene `LifecycleLab`, GameObject `Probe_A`; gắn `LifecycleProbe` và để GameObject active, component enabled.
2. Bấm **Play**, xem các dòng `Awake`, `OnEnable` và `Start`. Quan sát thứ tự trên **chính instance Probe_A**.
3. Khi đang Play, bỏ dấu active ở GameObject: ghi nhận `OnDisable`.
4. Bật active trở lại: ghi nhận một `OnEnable` mới, còn `Awake` và `Start` không chạy lại nếu đã chạy trước đó.
5. Thử tắt riêng checkbox **Enabled** của component `LifecycleProbe`, rồi bật lại; so sánh với `SetActive(false)` của GameObject.
6. Dừng Play. Không dùng việc thoát Play Mode để suy ra chính xác mọi callback khi ứng dụng trên thiết bị thật bị hệ điều hành đóng.

**Kỳ vọng trong tình huống điển hình:** sau một lượt tắt/bật GameObject (khi đã chạy Start), `enableCount` tăng từ 1 lên 2; `startCount` vẫn là 1. Bước này **không có `OnDestroy`** chỉ vì tắt GameObject.

Chú ý: `OnEnable` chỉ được gọi khi component enabled **và** GameObject thực sự active trong hierarchy. Nếu parent inactive, chuyển `activeSelf` của child sang `true` không đủ để kích hoạt child.

## 3. Kiểm tra khi đổi scene và tải lại scene

### Chuẩn bị hai scene

Tạo hai scene `RoomA` và `RoomB`. Mỗi scene có một GameObject `LocalProbe` gắn `LifecycleProbe`. Đặt `label` tương ứng là `A_Local` và `B_Local`. Đưa cả hai scene vào danh sách scene được build trong **Build Profiles** hoặc **Build Settings** (tên giao diện phụ thuộc Unity version).

Gắn script `SceneTestActions.cs` lên một GameObject trong từng scene:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneTestActions : MonoBehaviour
{
    public void LoadRoomA()
    {
        SceneManager.LoadScene("RoomA", LoadSceneMode.Single);
    }

    public void LoadRoomB()
    {
        SceneManager.LoadScene("RoomB", LoadSceneMode.Single);
    }

    public void ReloadCurrent()
    {
        Scene activeScene = SceneManager.GetActiveScene();
        SceneManager.LoadScene(activeScene.buildIndex, LoadSceneMode.Single);
    }
}
```

Trong mỗi scene, tạo các UI Button thích hợp và kéo GameObject chứa `SceneTestActions` vào phần **On Click()**. Gán các phương thức public tương ứng để thử chuyển từ A sang B, từ B sang A và tải lại scene hiện tại. Có thể gọi các phương thức này từ một đường input khác thay vì Button nếu bạn đã có hệ thống điều khiển.

### Đọc kết quả theo vòng đời

| Thao tác | Với object thuộc scene cũ | Với object của scene mới | Điểm cần xác minh |
| --- | --- | --- | --- |
| Khởi chạy `RoomA` | Chưa có scene trước đó trong bài thử | `A_Local` nhận các callback khởi tạo theo trạng thái active | `Awake`, `OnEnable`, `Start` ở lần chạy đầu |
| `RoomA → RoomB` bằng `Single` | `A_Local` thường `OnDisable`, rồi bị hủy và gọi `OnDestroy` nếu đủ điều kiện | Một instance mới của `B_Local` được khởi tạo | Các log mang nhãn khác nhau và có instance ID khác |
| `RoomB → RoomA` bằng `Single` | `B_Local` được dỡ/hủy | `A_Local` mới được tạo từ dữ liệu scene | Số đếm ở `A_Local` bắt đầu lại |
| `ReloadCurrent()` trên `RoomA` | `A_Local` cũ bị dỡ/hủy | `A_Local` **mới** xuất hiện | Nhãn trùng nhau nhưng instance ID và field riêng không còn của instance cũ |
| `SetActive(false/true)` trên `A_Local` | Không dỡ scene và không tạo object mới | Cùng instance bật lại | `OnDisable` / `OnEnable`, không reset `Awake`/`Start` đã chạy |

Trong bảng, từ “thường” nhắc rằng callback phụ thuộc **trạng thái trước đó** và trường hợp đặc biệt. Không nên viết kiểm thử đòi mọi object ở mọi scene đều xuất log theo một chuỗi thứ tự tuyệt đối, nhất là khi có object inactive, script disabled hoặc coroutine tạo object mới trong lúc chuyển scene.

### Single, Additive và scene active khác nhau ở đâu?

- **`LoadSceneMode.Single`:** tải scene đích và thay thế những scene thông thường đã nạp; các GameObject scene cũ bị hủy, ngoại trừ các object được bảo toàn đúng cách.
- **`LoadSceneMode.Additive`:** nạp thêm scene; scene cũ **không tự bị dỡ**. Các GameObject ở cả hai scene cùng có thể tồn tại. Phải dỡ scene bằng `SceneManager.UnloadSceneAsync` khi cần.
- **Active scene**: scene mặc định nhận GameObject mới được tạo theo một số cách, đồng thời liên quan thiết lập scene như ánh sáng; **active scene không đồng nghĩa chỉ có một scene đã load**. Với additive, có thể dùng `SceneManager.SetActiveScene` khi phù hợp.

Ví dụ minh họa gọi nạp bổ sung trong một phương thức của `MonoBehaviour`:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class AdditiveRoomLoader : MonoBehaviour
{
    public void AddRoomB()
    {
        SceneManager.LoadSceneAsync("RoomB", LoadSceneMode.Additive);
    }

    public void RemoveRoomB()
    {
        Scene scene = SceneManager.GetSceneByName("RoomB");

        if (scene.IsValid() && scene.isLoaded)
        {
            SceneManager.UnloadSceneAsync(scene);
        }
    }
}
```

Đây là ví dụ nhỏ cho thao tác tải/dỡ scene. Một dự án thực tế cần quản lý trạng thái đang tải, chống gọi tải lặp, lỗi cấu hình scene và điều kiện hoàn thành của `AsyncOperation`. **Không nên dựa vào lệnh gọi tải/dỡ như thể nó hoàn tất đồng bộ ngay trong dòng tiếp theo.**

### Kiểm tra sự kiện `sceneLoaded`

Unity có sự kiện `SceneManager.sceneLoaded` để quan sát scene vừa được nạp. Ví dụ component đăng ký sự kiện theo đúng vòng đời:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneEventObserver : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += HandleSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= HandleSceneLoaded;
    }

    private void HandleSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log("sceneLoaded: " + scene.name + ", mode=" + mode);
    }
}
```

Với object scene mới đang active và enabled, sự kiện `sceneLoaded` theo vòng đời Unity thường được gọi **sau `OnEnable` và trước `Start`** của các đối tượng scene mới. Không diễn giải điều này thành một bảo đảm thứ tự giữa mọi component trong toàn bộ project.

**Quan trọng:** nếu đặt `SceneEventObserver` chỉ ở `RoomA`, khi chuyển `Single` sang `RoomB` thì listener thuộc RoomA cũng bị hủy. Nó không thể tiếp tục nhận tất cả các sự kiện về sau. Hãy đặt listener đúng nơi tồn tại đủ lâu hoặc dùng một đối tượng quản lý được giữ qua scene khi cần.

## 4. Đối tượng tồn tại qua scene với `DontDestroyOnLoad`

Để giữ nhạc nền, kết nối hoặc trạng thái phiên chơi khi chuyển scene, có thể đánh dấu một GameObject **root** bằng `DontDestroyOnLoad`. Unity giữ root và các GameObject con của nó khi dỡ scene thông thường.

Ví dụ `PersistentSession.cs`:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class PersistentSession : MonoBehaviour
{
    private static PersistentSession instance;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        instance = null;
    }

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnEnable()
    {
        SceneManager.sceneLoaded += OnSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= OnSceneLoaded;
    }

    private void OnDestroy()
    {
        if (instance == this)
        {
            instance = null;
        }
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log("Persistent session saw scene: " + scene.name);
    }
}
```

Đặt component lên GameObject **root** tên `SessionRoot` trong `RoomA`. Nếu `RoomB` cũng chứa một `SessionRoot` giống vậy, nhánh kiểm tra singleton sẽ hủy instance trùng được tạo sau, giúp tránh hai bộ quản lý cùng chạy. Một số callback có thể xảy ra trên bản trùng trước khi quá trình hủy hoàn tất; mã chạy trong `OnEnable`/`OnDisable` phải an toàn trước các tình huống đó.

**Bẫy thường gặp:**

- Gọi `DontDestroyOnLoad` trên GameObject không phải root dẫn đến hành vi/cảnh báo không đúng mong muốn; nên bố trí manager ở root hoặc điều chỉnh hierarchy có chủ đích.
- Manager tồn tại lâu nhưng vẫn tham chiếu `Player` hoặc UI thuộc scene đã dỡ: tham chiếu Unity Object có thể trở thành “đã bị hủy” và báo **MissingReferenceException** khi dùng. Cần cập nhật lại tham chiếu theo scene mới.
- Chuyển đi rồi trở lại scene chứa bản manager gốc có thể tạo một instance trùng; kiểm tra singleton trong `Awake` hoặc một cơ chế khởi tạo tập trung.
- `DontDestroyOnLoad` không khiến mọi object tham chiếu bởi manager tự tồn tại. Chỉ các GameObject thực sự nằm trong cây được giữ (hoặc được quản lý tương đương) mới không bị dỡ theo scene.
- **Static field** có thể còn tồn tại khi đang chạy và qua các lần tải scene; tải lại scene **không reset** mọi static field. Đừng sử dụng static như thể nó luôn có vòng đời bằng scene.

Mẫu có `RuntimeInitializeOnLoadMethod` là kỹ thuật làm rõ trạng thái static khi bắt đầu chạy, đặc biệt hữu ích cho một số cấu hình Play Mode trong Editor. Dự án lớn vẫn cần xem xét cách khởi tạo, unload, thoát ứng dụng và thay đổi Play Mode riêng của mình.

## 5. Object pool: thay vòng đời tạo/hủy bằng mượn/trả

**Object pooling** giữ lại các instance để tái sử dụng khi có nhiều đối tượng xuất hiện rồi biến mất như viên đạn, hiệu ứng, đồng xu hoặc kẻ địch ngắn hạn.

```mermaid
flowchart TD
    Prefab["Prefab asset trong Project"] -->|Instantiate lần đầu| Obj["Instance trong scene"]
    Obj -->|Chuẩn bị dữ liệu| Active["SetActive(true): OnEnable"]
    Active -->|Dùng trong gameplay| Recycle["Trả về pool"]
    Recycle -->|SetActive(false): OnDisable| Idle["Instance inactive còn được giữ"]
    Idle -->|Lấy ra và reset| Active
    Obj -->|Chỉ khi thực sự Destroy / dỡ scene| Destroy["OnDestroy, nếu đủ điều kiện"]
    Idle -->|Khi pool bị hủy| Destroy
```

**Khác biệt trọng tâm:** khi trả vào pool, GameObject thường **không bị hủy**. Những field như `health`, `target`, `elapsedTime`, vận tốc, hiệu ứng hoặc trạng thái coroutine có thể vẫn tồn tại trong instance. Pool hiệu quả chỉ khi có quy ước reset rõ ràng trước mỗi lần dùng.

### Ví dụ hoàn chỉnh: hai script tái sử dụng token

Tạo prefab `PooledToken.prefab` gồm GameObject có component `PooledToken` và renderer tùy ý. Trong **Prefab Mode**, đặt **root GameObject inactive** để token mới được `Instantiate` có thể được chuẩn bị trước khi kích hoạt. Trong cảnh thử có GameObject `TokenPool` active chứa script `TokenPoolDemo`.

**Script `PooledToken.cs`:**

```csharp
using UnityEngine;

public sealed class PooledToken : MonoBehaviour
{
    [SerializeField] private int startingHealth = 5;

    private int health;
    private float activeSeconds;

    public void Prepare(Vector3 worldPosition)
    {
        transform.position = worldPosition;
        health = startingHealth;
        activeSeconds = 0f;
    }

    public void DamageOne()
    {
        health = Mathf.Max(0, health - 1);
    }

    private void Awake()
    {
        Debug.Log("Token Awake id=" + GetInstanceID());
    }

    private void OnEnable()
    {
        Debug.Log("Token OnEnable id=" + GetInstanceID() +
                  " health=" + health +
                  " activeSeconds=" + activeSeconds);
    }

    private void Start()
    {
        Debug.Log("Token Start id=" + GetInstanceID());
    }

    private void Update()
    {
        activeSeconds += Time.deltaTime;
    }

    private void OnDisable()
    {
        Debug.Log("Token OnDisable id=" + GetInstanceID() +
                  " health=" + health +
                  " activeSeconds=" + activeSeconds);
    }

    private void OnDestroy()
    {
        Debug.Log("Token OnDestroy id=" + GetInstanceID());
    }
}
```

**Script `TokenPoolDemo.cs`:**

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class TokenPoolDemo : MonoBehaviour
{
    [SerializeField] private PooledToken prefab;
    [SerializeField, Min(0)] private int prewarmCount = 2;

    private readonly Queue<PooledToken> inactive = new Queue<PooledToken>();
    private readonly Queue<PooledToken> inUse = new Queue<PooledToken>();

    private void Start()
    {
        if (prefab == null)
        {
            Debug.LogError("Missing PooledToken prefab.", this);
            return;
        }

        for (int i = 0; i < prewarmCount; i++)
        {
            PooledToken token = Instantiate(prefab, transform);
            token.gameObject.SetActive(false);
            inactive.Enqueue(token);
        }
    }

    public void SpawnOne()
    {
        if (prefab == null) return;

        PooledToken token = inactive.Count > 0
            ? inactive.Dequeue()
            : Instantiate(prefab, transform);

        // Đặt trạng thái cho lượt dùng mới trước OnEnable.
        token.gameObject.SetActive(false);
        token.Prepare(new Vector3(inUse.Count * 2f, 1f, 0f));
        token.gameObject.SetActive(true);
        inUse.Enqueue(token);
    }

    public void RecycleOldest()
    {
        if (inUse.Count == 0) return;

        PooledToken token = inUse.Dequeue();
        token.gameObject.SetActive(false);
        inactive.Enqueue(token);
    }
}
```

**Cách chạy:**

1. Kéo `PooledToken.prefab` **inactive** vào field `Prefab` của `TokenPoolDemo`. Đảm bảo `TokenPool` và các parent của nó active.
2. Tạo hai UI Button gọi `SpawnOne()` và `RecycleOldest()` trên `TokenPoolDemo`. Bật Play Mode.
3. Nhấn **Spawn** hai lần, ghi lại instance ID từng token. Nhấn **Recycle** hai lần rồi **Spawn** hai lần nữa.
4. Quan sát ID của token được sử dụng lại; kiểm tra `health = 5` và `activeSeconds = 0` trong log `OnEnable` của lượt mượn mới.
5. Dùng `DamageOne()` trong một đường gọi gameplay hoặc qua script kiểm thử bổ sung, rồi trả token vào pool; xác nhận lần mượn tiếp theo được reset về `startingHealth`.

Với prefab gốc inactive và parent pool active, các token prewarm chưa cần hoạt động ngay. `Awake` và `Start` có thể được thực hiện lần đầu khi instance bắt đầu active/enabled. Sau đó, mỗi lần **tái sử dụng cùng instance** sẽ có `OnEnable` mới nhưng không có `Awake` hoặc `Start` mới. Nếu prefab/instance được tạo **đang active**, các callback khởi tạo có thể chạy ngay khi `Instantiate`, trước khi mã pool kịp gọi `Prepare`; vì vậy ví dụ yêu cầu prefab gốc inactive.

**Phạm vi ví dụ:** pool này dùng hàng đợi FIFO và được sở hữu bởi scene đang chứa `TokenPool`. Khi scene bị dỡ bằng `Single`, pool và các GameObject con cũng bị dỡ. Nó chưa xử lý giới hạn số lượng, tự thu hồi khi hết thời gian, object bị hủy ngoài pool, hay việc truyền object giữa nhiều scene. Khi xây dựng hệ thống production, cần bổ sung các quy tắc đó và kiểm tra bộ nhớ/CPU bằng Profiler.

### Cần reset gì mỗi lần lấy object?

| Dữ liệu / tác vụ | Khi lấy từ pool | Khi trả về pool |
| --- | --- | --- |
| Máu, điểm, loại đạn, mục tiêu, bộ đếm | Gán giá trị đầu cho lượt mới **trước khi active** | Xóa tham chiếu tới mục tiêu không còn cần thiết |
| Vị trí/rotation/scale | Đặt Transform theo thông số spawn | Đưa về khu vực giữ nếu thiết kế yêu cầu |
| `Rigidbody` / `Collider` | Xem lại vận tốc, trạng thái vật lý và va chạm trước khi hiện | Ngừng mô phỏng tương tác không mong muốn; chỉ dùng API hợp với loại Rigidbody |
| `ParticleSystem`, `TrailRenderer`, âm thanh | Làm sạch hiệu ứng cũ và khởi động lại có chủ đích | Stop/Clear hoặc ngắt hiệu ứng tùy mục tiêu hiển thị |
| Coroutine, tween, timer | Bắt đầu mới từ trạng thái sạch | Dừng tác vụ đang tồn tại và giải phóng callback nếu cần |
| Đăng ký event/input | Đăng ký đúng một lần theo vòng đời hoặc quy ước rõ ràng | Hủy đăng ký để instance inactive không tiếp tục nhận event |
| UI, SpriteRenderer, Animator | Đưa về hình ảnh/trạng thái đầu tương ứng lượt spawn | Không để lại trạng thái từ lần sử dụng trước |

Với `Animator`, `Rigidbody` hoặc hệ thống tween, **cách reset cụ thể phụ thuộc component và phiên bản Unity**. Ví dụ, không nên đặt vận tốc của mọi loại Rigidbody bằng một API cứng nhắc mà chưa xét Rigidbody 2D/3D, kinematic và cấu hình vật lý. Điều cần bảo đảm là **tính độc lập giữa các lượt mượn**.

## 6. Những lỗi vòng đời hay xuất hiện khi pool hoạt động

### 6.1. Dùng `Start` để reset từng lượt spawn

Sai lầm phổ biến:

```csharp
private void Start()
{
    health = 5; // Chỉ dành cho lần Start đầu của instance.
}
```

Khi tái sử dụng cùng instance, `Start` đã chạy nên máu có thể vẫn bằng 0 từ lần trước. Hãy đặt giá trị theo **hợp đồng spawn** (chẳng hạn `Prepare`), gọi đúng mỗi lượt mượn. `OnEnable` có thể reset những giá trị không phụ thuộc tham số spawn; còn những dữ liệu phải được truyền vào cần được gán **trước** `SetActive(true)`.

### 6.2. Đăng ký event lặp nhưng không hủy đăng ký

Ví dụ `OnEnable` đăng ký `SceneManager.sceneLoaded += Handler`, nhưng không có `OnDisable` để trừ đăng ký. Mỗi lần mượn token sẽ thêm một delegate và có thể dẫn tới callback lặp, tham chiếu kéo dài hoặc xử lý sai sau khi đổi scene.

Dùng cặp `OnEnable`/`OnDisable` cho event khi muốn listener chỉ hoạt động lúc GameObject active. Với manager luôn tồn tại, có thể quản lý vòng đời khác (ví dụ đăng ký lúc tạo, hủy lúc destroy) nhưng cần giữ **đăng ký và hủy đăng ký đối xứng**, tránh đăng ký nhiều lần.

### 6.3. Coroutine không tự tuân theo mọi cách disable

Một số quy tắc quan trọng:

- Khi **GameObject bị `SetActive(false)`**, coroutine chạy trên `MonoBehaviour` của GameObject đó bị dừng.
- Khi **MonoBehaviour chỉ bị `enabled = false`**, coroutine đã khởi chạy trên nó **không tự dừng chỉ vì component disabled**.
- Khi object bị destroy, coroutine trên nó cũng dừng.
- Coroutine đã bị dừng do GameObject inactive **không tự chạy lại từ chỗ cũ** khi SetActive(true). Nếu lượt sử dụng mới cần timer, hãy khởi động lại theo quy ước.

Với callback từ async/task, tween hoặc thư viện ngoài, **không giả định** chúng tự hủy chỉ vì `OnDisable` chạy. Phải kiểm tra hợp đồng của hệ thống đó, áp dụng cancellation token hoặc hủy callback tương ứng.

### 6.4. Static state và reference thuộc scene cũ

`static` fields và event có vòng đời khác GameObject; chúng không tự reset khi chỉ nạp lại scene trong một phiên chạy. Một delegate static còn giữ listener của scene cũ có thể dẫn đến callback lên instance đã bị hủy hoặc gây rò rỉ trạng thái. Dọn đăng ký trong vòng đời phù hợp và reset state của phiên chơi khi chủ đích bắt đầu lượt game mới.

**Chú ý Unity Object:** sau khi một object Unity bị destroy, tham chiếu C# có thể vẫn tồn tại nhưng phép so sánh theo Unity biểu hiện như null. Không dùng `ReferenceEquals(obj, null)` để khẳng định một `UnityEngine.Object` còn sống; khi xử lý object bị hủy, cần dùng phép kiểm tra phù hợp với kiểu Unity Object.

### 6.5. Tự động trả pool và gọi trả hai lần

Một object có thể bị trả pool từ nhiều nguồn: hết thời gian, trúng đạn, ra khỏi màn hình hoặc scene unload. Thiết kế pool cần trạng thái **đang mượn/đã trả** để tránh enqueue cùng một instance hai lần. Ví dụ `TokenPoolDemo` chỉ là minh họa điều khiển bằng Button; một pool production nên có kiểm tra membership, xử lý object đã destroy, và định nghĩa rõ ai sở hữu quyền recycle.

## 7. Phân biệt reload scene với các thiết lập Enter Play Mode của Editor

Unity Editor có mục **Enter Play Mode Options** trong **Project Settings > Editor** ở nhiều phiên bản. Tùy phiên bản/cấu hình, có thể bỏ qua **Domain Reload** hoặc **Scene Reload** nhằm giảm thời gian vào Play Mode.

Các tùy chọn này dành cho **vòng lặp phát triển trong Editor**. Không nên suy luận trực tiếp hành vi khởi động player từ một phiên Play Mode đã bỏ qua reload.

| Cấu hình / tình huống | Điều cần cảnh giác |
| --- | --- |
| Play Mode thông thường với domain/scene reload | Trạng thái runtime thường được tái khởi tạo theo quy trình chuẩn của Editor; các callback vẫn cần kiểm chứng. |
| **Disable Domain Reload** | Static fields và static event handlers có thể giữ dữ liệu/đăng ký qua lần bấm Play tiếp theo; cần reset có chủ đích. |
| **Disable Scene Reload** | GameObject và trạng thái scene trong Editor có thể không được tạo lại theo lộ trình mặc định; một số callback/khôi phục state khác với build thật. |
| Script recompile khi Editor đang hoạt động | Unity có thể gọi `OnDisable` và `OnEnable` quanh quá trình reload script; đừng dùng đây làm quy tắc chung của player. |
| `SceneManager.LoadScene` khi đang Play | Nạp/dỡ scene runtime; khác với việc kết thúc phiên Play và bắt đầu phiên Play mới. |

Nếu dùng static event riêng, một mẫu reset cho lần bắt đầu chạy là:

```csharp
using System;
using UnityEngine;

public static class SessionSignals
{
    public static event Action GameRestarted;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetAtRuntimeStart()
    {
        GameRestarted = null;
    }

    public static void RaiseRestarted()
    {
        if (GameRestarted != null)
        {
            GameRestarted();
        }
    }
}
```

Ở đây, reset thực hiện cho **event do chính lớp này sở hữu**. Không tùy ý xóa event bên thứ ba; với event hệ thống và component, vẫn cần unsubscribe theo vòng đời. Khi bật tối ưu Play Mode, hãy chạy thêm một lần với cấu hình reload thông thường và kiểm tra player build để xác thực sản phẩm.

## 8. Ma trận kiểm thử có thể lặp lại

Tạo bộ thử gồm `RoomA`, `RoomB`, `LifecycleProbe`, `SceneTestActions` và `TokenPoolDemo` theo các mục trước. Ghi lại **Unity version, platform, Scripting Backend, Enter Play Mode Options, tên scene, thứ tự thao tác và trích đoạn Console** cho mỗi lần chạy.

| Mã kiểm thử | Trạng thái trước | Thao tác | Kỳ vọng có thể quan sát |
| --- | --- | --- | --- |
| **LC-01** | `Probe_A` active, đã chạy `Start` | Tắt rồi bật GameObject | Cùng ID; `OnDisable` rồi `OnEnable`; không thêm `Awake`/`Start` |
| **LC-02** | `Probe_A` active | Tắt/bật riêng `MonoBehaviour.enabled` | Không destroy object; `OnDisable`/`OnEnable`; kiểm tra component ngừng cập nhật |
| **LC-03** | `RoomA` đang chạy | `LoadRoomB()` bằng Single | `A_Local` bị dỡ; `B_Local` khởi tạo mới, trừ các trường hợp persistent |
| **LC-04** | `RoomA` đã khởi tạo | `ReloadCurrent()` | Instance `A_Local` cũ bị hủy, instance mới có số đếm reset |
| **LC-05** | `RoomA` đang chạy | Nạp `RoomB` Additive, sau đó unload RoomB | Object RoomA còn; object RoomB được tạo rồi bị dỡ |
| **LC-06** | `PersistentSession` root tồn tại | `RoomA → RoomB → RoomA` | Manager hợp lệ vẫn tồn tại; không xuất hiện hai manager hoạt động đồng thời |
| **LC-07** | Token mới spawn và đã gọi `Start` | Recycle → Spawn lại từ pool | Cùng instance ID; thêm `OnDisable`/`OnEnable`, không lặp `Awake`/`Start` |
| **LC-08** | Token đã bị trừ health, timer đã chạy | Recycle → Spawn lại | Health, timer và trạng thái gameplay reset theo `Prepare` |
| **LC-09** | Đang dùng event `sceneLoaded` | Bật/tắt listener nhiều lần rồi tải scene | Không có callback lặp do đăng ký sự kiện bị nhân lên |
| **LC-10** | Có coroutine và component enabled | Thử `enabled = false` rồi `SetActive(false)` | Phân biệt coroutine vẫn chạy khi tắt riêng component và dừng khi tắt GameObject |
| **LC-11** | Editor tắt Domain Reload | Vào/thoát Play Mode nhiều lần | Static được reset theo quy ước dự án; không nhân đôi static event |
| **LC-12** | Player Development Build | Thử luồng chuyển scene và pool trên thiết bị đích | Không lỗi missing reference, event lặp, trạng thái cũ hoặc spike ngoài ngưỡng do dự án quy định |

**Cách kết luận:** LC-01 đến LC-12 là **kịch bản kiểm tra**, không phải khẳng định mọi callback xuất hiện trong log dù object chưa từng active. Cần quan sát trạng thái thật và xác nhận đối tượng mục tiêu có enabled/active trong hierarchy. Đối với coroutine, dùng một tác vụ có log/timer kiểm soát được thay vì cố suy ra chỉ từ `OnDisable`.

## 9. Ví dụ lỗi thực tế và phương án sửa

### Tình huống A: điểm số bị cộng đôi khi quay lại màn chơi

**Triệu chứng:** sau mỗi lượt chuyển `RoomA → RoomB → RoomA`, việc nhặt một đồng xu cộng điểm hai hoặc ba lần.

**Nguyên nhân cần điều tra:** script nhặt xu hoặc UI đăng ký một event static trong `OnEnable`/`Start` nhưng không unregister; hoặc scene sinh nhiều manager persistent cùng lắng nghe.

**Quy trình:**

1. Log nguồn gửi event và đối tượng nhận kèm ID.
2. Đếm số listener hoạt động và số instance manager trước/sau chuyển scene.
3. Sửa đăng ký/hủy đăng ký đối xứng; kiểm tra cơ chế singleton nếu dùng persistent manager.
4. Chạy lại LC-03, LC-06 và LC-09, bảo đảm một lần nhặt chỉ xử lý theo số lần yêu cầu.

### Tình huống B: đạn lấy từ pool xuất hiện rồi biến mất ngay

**Triệu chứng:** viên đạn thứ hai hoặc thứ ba vừa xuất hiện đã tự tắt dù mới spawn.

**Nguyên nhân có thể:** timer cũ chưa reset; coroutine/tween từ lượt dùng trước còn tác động; trạng thái `hasHit` hoặc `Rigidbody` không được làm sạch.

**Quy trình:**

1. Log `Prepare`, `OnEnable` và đường gọi `Recycle` với instance ID.
2. Reset timer, trạng thái va chạm, velocity/tween phù hợp **trước khi `SetActive(true)`**.
3. Bảo đảm mỗi callback chỉ được đăng ký một lần; chặn trả pool hai lần.
4. Chạy lại LC-07/LC-08 và đo số lượng đối tượng sống, số lần Instantiate bằng Profiler.

### Tình huống C: thao tác trong scene mới báo MissingReferenceException

**Triệu chứng:** manager âm thanh hoặc UI còn tồn tại sau chuyển scene nhưng cố truy cập player/camera của scene cũ.

**Nguyên nhân:** manager được `DontDestroyOnLoad` nhưng object scene mà nó lưu reference đã bị dỡ. Vấn đề là **thời hạn tham chiếu**, không phải chỉ thiếu `null` check.

**Giải pháp:** ở scene mới, đăng ký tìm/gán lại đối tượng tương ứng qua một cơ chế rõ ràng; hủy liên kết khi scene bị dỡ; cân nhắc giới hạn dữ liệu persistent ở mức không phụ thuộc scene cụ thể. Thử LC-06 và luồng chuyển scene liên tục nhiều lần.

## 10. Hiệu năng và tính đúng đắn trên thiết bị đích

Pool thường giảm chi phí `Instantiate/Destroy` lặp lại và có thể hạn chế allocation/GC, nhưng **không tự bảo đảm nhanh hơn** trong mọi trường hợp. Nếu giữ quá nhiều instance inactive, pool vẫn tiêu thụ bộ nhớ; scene unload có thể giải phóng pool theo hierarchy; pool persistent lại cần chính sách dọn rõ ràng.

Khi đo, hãy so sánh **cùng lượng spawn/giây và cùng nội dung gameplay** giữa hai cách:

- **Không pool:** tạo prefab, sử dụng, `Destroy` đúng thời điểm.
- **Có pool:** prewarm đủ số lượng hợp lý, mượn/trả, reset state.

Theo dõi các chỉ số phù hợp trong **Unity Profiler** và player Development Build: CPU time trên frame, GC allocations/collection, số instance, spikes lúc nạp scene, bộ nhớ của object/asset và thời gian frame trên thiết bị đích. Bật log quá dày hoặc Development Build có thể tạo overhead; khi đánh giá kết quả cuối, cần thêm phép đo ở cấu hình gần release.

**Một cảnh báo về asset:** giữ nhiều pooled GameObject active/inactive có thể tiếp tục giữ tham chiếu đến mesh, material, clip âm thanh hoặc component của chúng. Việc dỡ scene không có nghĩa asset chắc chắn được giải phóng ngay nếu những tham chiếu khác còn tồn tại. Thiết kế pool nên phù hợp ranh giới scene, Addressables/AssetBundle và nhu cầu runtime của trò chơi.

## 11. Bài tập thực hành tổng hợp

**Đề bài:** trong một dự án Unity tạo hai scene `Arena` và `Menu`. `Arena` có một GameObject `ArenaProbe` gắn `LifecycleProbe`, một GameObject `TokenPool` dùng `TokenPoolDemo` với `prewarmCount = 2` và hai Button Spawn/Recycle. `Menu` có `MenuProbe`. Thêm `PersistentSession` ở root của scene khởi động và các Button chuyển scene. Hai scene phải có trong cấu hình build.

Thực hiện lần lượt và ghi lại kết quả:

1. Bắt đầu `Arena`. Spawn hai token, recycle cả hai, rồi spawn lại. Ghi ID token của từng lượt và số lần log `Awake`/`Start`/`OnEnable`.
2. Sau khi token đã hoạt động, chuyển `Arena → Menu → Arena` bằng `LoadSceneMode.Single`. Ghi ID `ArenaProbe` trước/sau và quan sát manager persistent.
3. Tải lại `Arena` bằng `ReloadCurrent`. Kiểm tra pool mới được tạo theo scene, thay vì nhầm với pool cũ đã bị dỡ.
4. Thử nạp `Menu` bằng Additive, sau đó unload `Menu`. So sánh số GameObject còn lại với cách dùng `Single`.
5. Thêm một event listener qua `OnEnable`, hủy đăng ký qua `OnDisable`, rồi thực hiện 5 lượt bật/tắt và 3 lượt tải scene. Kiểm tra số callback cho mỗi sự kiện.
6. Thử riêng một coroutine cập nhật timer: tắt component bằng `enabled = false`, sau đó thử `gameObject.SetActive(false)`. Mô tả sự khác biệt.
7. Nếu có thiết bị đích, tạo Development Build và lặp một phần thử nghiệm. So sánh log và hiệu năng với Editor.

### Câu hỏi tự đối chiếu

**1. Vì sao lần mượn thứ hai từ pool không gọi lại `Start`?**

Vì đó là **cùng instance**; `Start` được gọi tối đa một lần theo vòng đời instance khi đủ điều kiện. `OnEnable` mới phản ánh lần kích hoạt lại, còn dữ liệu cần reset do pool thực hiện trước khi active.

**2. Vì sao reload `Arena` lại có `Awake` mới của `ArenaProbe`?**

Vì scene bình thường bị dỡ và được nạp lại, nên `ArenaProbe` là **instance mới**. Trường hợp object persistent hoặc thay đổi Enter Play Mode Options cần xét riêng.

**3. Tại sao manager vẫn sống nhưng tham chiếu `Player` bị lỗi?**

Vì `DontDestroyOnLoad` bảo toàn manager/root đã chỉ định, không bảo toàn tự động object scene nằm ngoài hierarchy đó. Khi scene bị dỡ, `Player` cũ có thể bị hủy.

**4. Nếu GameObject con `activeSelf = true` nhưng parent inactive thì `OnEnable` đã được gọi chưa?**

Không chỉ dựa vào `activeSelf`. Phải xét `activeInHierarchy` và trạng thái `enabled` của script. Child chưa thật sự active trong hierarchy thì `OnEnable` không được gọi chỉ bởi việc đổi cờ riêng của child.

**5. Vì sao cùng một scene đôi khi cho log khác khi chạy nhiều lần trong Editor?**

Có thể do lựa chọn Domain/Scene Reload, trạng thái static, đăng ký event, script recompilation, object inactive hoặc logic runtime. Ghi cấu hình Editor và kiểm thử lại trong player giúp khoanh vùng khác biệt.

**6. Có thể dùng `OnDestroy` để lưu tiến trình ngay trước khi đóng ứng dụng điện thoại không?**

Không nên. Hệ điều hành có thể đóng ứng dụng mà không bảo đảm callback cuối cùng được gọi. Thiết kế lưu dữ liệu ở những điểm ổn định của gameplay và xử lý pause/focus phù hợp nền tảng.

## 12. Ghi nhớ

Khi kiểm tra lỗi vòng đời `MonoBehaviour`, hãy trả lời theo thứ tự: **đây là instance mới hay được tái sử dụng? Object đang active trong hierarchy hay chỉ có activeSelf? Component có enabled không? Scene đã unload hay chỉ chuyển góc nhìn? Event, coroutine và dữ liệu trạng thái có được dọn/reset chưa?**

- **Đổi scene / reload scene thông thường:** chủ yếu là **hủy object thuộc scene cũ và tạo object mới**, ngoại trừ object persistent.
- **Disable/re-enable:** **giữ instance**, phát sinh các callback bật/tắt phù hợp nhưng không reset toàn bộ trạng thái.
- **Object pool:** **giữ instance có chủ đích**; cần hợp đồng `Prepare/Spawn/Recycle`, dọn đăng ký và reset dữ liệu cho từng lượt dùng.
- **Enter Play Mode Options:** có thể thay đổi cách Editor tái khởi tạo trạng thái; kiểm tra trên bản build để xác thực hành vi phát hành.

Quan sát callback bằng log, đo hiệu năng bằng Profiler và kiểm thử scene/đối tượng trên thiết bị đích là cách phát hiện lỗi sớm khi kết hợp gameplay C#, prefab, vật lý, hình ảnh, âm thanh và quản lý tài nguyên trong Unity.
