# Kiểm tra tham chiếu null, đối tượng đã hủy và lỗi khởi tạo

Khi làm game bằng **Unity**, một đoạn C# có thể chạy tốt ở scene `MainMenu` nhưng báo lỗi ngay khi mở `Dungeon`: `GameManager.Instance` chưa được tạo, một `Transform` đã bị hủy khi chuyển scene, hoặc field `[SerializeField]` chưa được gán trong prefab. Đặc biệt, `UnityEngine.Object` có cơ chế so sánh `null` khác object C# thông thường, nên nhiều kỹ thuật kiểm tra null quen thuộc **không đủ an toàn**.

Bài học thuộc chương **Kiểm thử và gỡ lỗi** của module GAME_UNITY. Mục tiêu là tìm nguyên nhân từ **stack trace, vòng đời `MonoBehaviour`, trạng thái native object và quan hệ giữa scene/prefab**, rồi xây dựng test có thể tái hiện lỗi. Các ví dụ áp dụng cho gameplay, camera, UI, audio, physics và hệ thống lưu tiến trình; đoạn mã dùng C# chạy trong Unity, còn test sử dụng Unity Test Framework khi package và phiên bản dự án hỗ trợ.

## 1. Nhận diện lỗi trước khi thêm một phép kiểm tra null

Các triệu chứng giống nhau trên màn hình không nhất thiết có cùng nguyên nhân.

| Triệu chứng/exception | Ý nghĩa thường gặp | Nơi nên kiểm tra |
| --- | --- | --- |
| `NullReferenceException` | Một tham chiếu C# thật sự null nhưng code truy cập thành viên của nó | Dòng lỗi đầu tiên thuộc code dự án, field/biến được gán ở đâu |
| `UnassignedReferenceException` | Một tham chiếu serialized của Unity chưa được gán, trong tình huống Unity phát hiện được | Inspector của scene/prefab và mã truy cập field |
| `MissingReferenceException` | Wrapper của một `UnityEngine.Object` còn được C# giữ nhưng đối tượng native đã bị hủy; biểu hiện phụ thuộc môi trường | Có gọi `Destroy`, unload scene hoặc thay prefab trước đó không |
| `MissingComponentException` | Code cần một component trên GameObject nhưng component ấy không tồn tại | `GetComponent`, `RequireComponent`, cấu trúc prefab |
| Không báo exception nhưng UI trống | Đối tượng chưa được khởi tạo, action/renderer chưa enable, hoặc listener không được đăng ký | Thứ tự `Awake`/`OnEnable`/`Start`, mode hiện tại, event |
| Lỗi chỉ sau khi chơi lại/chuyển scene | Static field, singleton hoặc event giữ tham chiếu cũ; đối tượng của scene trước đã mất | `DontDestroyOnLoad`, `OnDestroy`, Domain Reload và tái liên kết |

**Đừng thay mọi lỗi bằng `if (x == null) return;` mà không ghi nhận nguyên nhân.** Có tham chiếu thiếu là trạng thái bình thường (mục tiêu đã despawn); có tham chiếu thiếu là **lỗi cấu hình bắt buộc** (player prefab thiếu `Rigidbody`). Trường hợp thứ hai cần thông báo có ngữ cảnh hoặc ngăn hệ thống khởi động, không âm thầm bỏ qua hành vi.

### 1.1. Quy trình chẩn đoán ngắn

1. **Tái hiện có kiểm soát:** ghi scene, prefab, thao tác, thứ tự chuyển scene và phiên bản Unity; xác định lỗi xảy ra ở lần Play đầu hay sau nhiều lần.
2. **Đọc stack trace:** mở Console, bỏ lọc thông tin liên quan, double-click dòng code dự án gần nơi lỗi xuất hiện. Dòng ném exception là **điểm phát hiện**, chưa chắc là **nguồn gây mất tham chiếu**.
3. **Xác định kiểu biến:** `string`/model C# bình thường, `Transform`/`GameObject`/`MonoBehaviour`, hay interface chứa component Unity? Phép null phải phù hợp kiểu ấy.
4. **Lần ngược quyền sở hữu:** object được tạo từ scene, `Instantiate`, DI/installer hay singleton? Ai được phép `Destroy`/unload hoặc gán lại?
5. **Kiểm tra thời điểm:** giá trị chưa được gán, đã bị hủy, hay được gán cho **instance khác** so với object đang chạy?
6. **Đặt breakpoint/log có ngữ cảnh:** quan sát trước và sau thời điểm khởi tạo, trước callback lỗi, và sau khi hủy.
7. **Viết một test hoặc checklist tái hiện:** sửa nguyên nhân, chạy lại kịch bản cũ và thử phiên bản build trên thiết bị đích.

## 2. Null của C# khác “fake null” trong Unity

Một object C# thuần túy có tham chiếu là null hoặc trỏ tới object managed còn tồn tại. Nhưng `GameObject`, `Transform`, `MonoBehaviour`, `ScriptableObject` và những lớp kế thừa `UnityEngine.Object` liên quan tới **đối tượng native** do engine quản lý.

Sau khi gọi `Destroy`, wrapper managed có thể vẫn còn trong một field/event/list, dù phần native đã bị hủy. Unity nạp chồng toán tử `==` cho `UnityEngine.Object` để nhận biết tình trạng này. Vì thế:

```csharp
using UnityEngine;

public sealed class DestroyedReferenceDemo : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Start()
    {
        if (target == null)
        {
            Debug.LogWarning(
                "Target chưa được gán hoặc không còn hợp lệ.", this);
        }
    }

    public void CheckAfterTargetDestroyed(Transform remembered)
    {
        // Với kiểu tĩnh Transform, toán tử == của Unity có hiệu lực.
        if (remembered == null)
        {
            Debug.Log("Target không còn tồn tại trong Unity.");
            return;
        }

        // Chỉ truy cập Unity API sau khi xác nhận hợp lệ.
        Vector3 position = remembered.position;
        Debug.Log(position);
    }
}
```

`Destroy(obj)` thông thường yêu cầu hủy theo lịch vòng đời của Unity; **không nên giả định đối tượng đã hủy ngay tại dòng code tiếp theo**. Trong test, chờ ít nhất một frame thích hợp sau `Destroy` rồi kiểm tra trạng thái. `DestroyImmediate` thường dành cho công cụ/kiểm thử Edit Mode có lý do cụ thể, không phải giải pháp thay `Destroy` trong gameplay.

### 2.1. So sánh các phép kiểm tra

| Cách viết | Kiểm tra điều gì với `UnityEngine.Object`? | Khuyến nghị |
| --- | --- | --- |
| `obj == null` khi kiểu biến là `Transform`/`GameObject` | Dùng toán tử Unity: có thể nhận biết đối tượng native đã bị hủy | Thường dùng trước khi truy cập Unity API |
| `ReferenceEquals(obj, null)` | Chỉ kiểm tra tham chiếu CLR có thật sự null | Dùng khi **chủ ý** so sánh wrapper/định danh managed |
| `obj is null` | Pattern matching theo null tham chiếu, không gọi `operator ==` Unity | Không dùng thay cho `== null` để phát hiện object Unity đã hủy |
| `obj?.SomeMethod()` | Null-conditional kiểm tra tham chiếu managed | Có thể vẫn truy cập wrapper đã hủy và phát sinh lỗi |
| `obj ?? fallback` | Null-coalescing dựa trên tham chiếu managed | Có thể không dùng fallback khi object Unity đã hủy |
| `(object)obj == null` | So sánh kiểu `object`, bỏ qua toán tử Unity | Không dùng để kiểm tra native lifetime |

**Ví dụ cần tránh:**

```csharp
// Khi target là UnityEngine.Object đã bị Destroy:
target?.gameObject.SetActive(false); // Không bảo đảm an toàn.
```

Thay bằng:

```csharp
if (target != null)
{
    target.gameObject.SetActive(false);
}
```

Với **model C# thuần túy**, `?.` và `??` vẫn là những công cụ hợp lý. Cần phân biệt từ **kiểu thực tế** và **quyền sở hữu** thay vì cấm toàn bộ cú pháp hiện đại.

### 2.2. Nếu tham chiếu được lưu dưới interface hoặc object

Một interface như `IInteractable` có thể được triển khai bởi một `MonoBehaviour`, nhưng khi so sánh trên biến có kiểu tĩnh là interface, toán tử `==` chuyên biệt của `UnityEngine.Object` không được chọn như với `Transform`.

```csharp
using UnityEngine;

public interface IInteractable
{
    void Interact();
}

public static class InteractableValidity
{
    public static bool IsUsable(IInteractable item)
    {
        // Trường hợp reference C# thực sự null.
        if (item == null)
            return false;

        // Trường hợp một MonoBehaviour/Unity Object đã bị hủy.
        if (item is UnityEngine.Object unityObject &&
            unityObject == null)
            return false;

        return true;
    }
}
```

Cách này vẫn cho phép implementation **thuần C#** của `IInteractable` nếu dự án có dùng. Với interface đặc biệt mà contract bắt buộc tồn tại trên Unity component, có thể tổ chức API trả trực tiếp `MonoBehaviour`/`Component` và tách interface nghiệp vụ theo nhu cầu. Quan trọng là **không để một interface che mất lifetime của scene object**.

**Giới hạn:** phát hiện object bị hủy khác với kiểm tra component `enabled`, GameObject `activeInHierarchy`, scene còn loaded hay trạng thái nghiệp vụ `IsReady`. Một target còn tồn tại có thể vẫn không được phép nhận tương tác; phải kiểm tra **quy tắc gameplay** riêng.

## 3. Tránh reference thiếu ngay từ cấu hình scene và prefab

### 3.1. Serialized field và tham chiếu Inspector

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class RewardSound : MonoBehaviour
{
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip rewardClip;

    private void Awake()
    {
        if (source == null)
            source = GetComponent<AudioSource>();

        if (source == null || rewardClip == null)
        {
            Debug.LogError(
                "RewardSound thiếu AudioSource hoặc rewardClip.",
                this);
            enabled = false;
        }
    }

    public void PlayReward()
    {
        if (!isActiveAndEnabled || source == null || rewardClip == null)
            return;

        source.PlayOneShot(rewardClip);
    }
}
```

`[SerializeField]` giúp cấu hình tham chiếu trong Inspector dù field là `private`. `[RequireComponent]` hỗ trợ thêm component bắt buộc khi thêm script, nhưng **không tự gán `AudioClip` và không giải quyết vòng đời scene**. Cần kiểm tra cả prefab asset lẫn instance được tạo trong scene.

Phân biệt:

- **None/Unassigned:** field chưa được gán.
- **Missing (Object)/Missing Script:** một reference tới asset/component/script có thể bị mất, di chuyển hoặc thay đổi không hợp lệ.
- **Object bị Destroy lúc chạy:** cấu hình ban đầu có thể hoàn toàn đúng, nhưng reference mất hiệu lực do gameplay/unload scene.

Ngoài ra, một prefab asset thông thường không nên dựa vào **tham chiếu serialized trực tiếp tới GameObject chỉ sống trong scene khác**. Nếu component được tạo động và cần target ở scene hiện tại, dùng **binder/installer** truyền reference sau khi target được spawn.

### 3.2. GetComponent và TryGetComponent

```csharp
private Rigidbody2D body;

private void Awake()
{
    if (!TryGetComponent(out body))
    {
        Debug.LogError(
            "Thiếu Rigidbody2D trên GameObject.", this);
        enabled = false;
    }
}
```

`TryGetComponent` trả `false` khi không tìm thấy; `GetComponent<Rigidbody2D>()` cũng có thể trả `null`. Nên cache component ổn định ở `Awake`/`Initialize` thay vì tìm lại nhiều lần mỗi `Update`. `GetComponentInChildren` và `GetComponentInParent` phụ thuộc hierarchy và tùy chọn tìm inactive; phải kiểm tra prefab thật.

**Không giải quyết thiếu reference bằng `FindObjectOfType`/`FindFirstObjectByType` ở mọi frame.** API tìm object có thay đổi theo phiên bản, không cho bảo đảm đúng player trong scene additive hoặc co-op và có thể tốn tài nguyên. Nếu hệ thống cần một object cụ thể, ưu tiên serialized reference, explicit initialization hoặc service có **scope được định nghĩa**.

## 4. Lỗi khởi tạo: Awake, OnEnable, Start và scene loading

Thứ tự vòng đời Unity giúp dự đoán **loại callback**, nhưng không bảo đảm hai GameObject độc lập có `Awake` theo thứ tự tùy ý người viết muốn.

Một chuỗi lỗi điển hình:

```text
GameManager.Awake() ── gán GameManager.Instance
HUD.Awake() ─────────── truy cập GameManager.Instance
```

Nếu HUD `Awake` chạy trước, truy cập singleton có thể nhận `null`. Trong scene bình thường với các object active đã có từ đầu, Unity thường hoàn thành các `Awake` trước các `Start`; tuy nhiên cần chú ý object inactive, prefab được Instantiate lúc chạy, các scene additive và component được enable muộn. Đặc biệt **`OnEnable` có thể chạy trong giai đoạn khởi tạo trước khi dependency khác hoàn thành `Start`**.

### 4.1. Quy ước trách nhiệm giúp tránh lỗi

| Callback/điểm khởi tạo | Nên làm | Tránh làm |
| --- | --- | --- |
| `Awake` | Cache component cùng object, tạo model nội bộ, kiểm tra cấu hình bắt buộc | Tùy tiện gọi singleton của GameObject khác khi chưa có bootstrap |
| `OnEnable` | Đăng ký listener đã có source hợp lệ, bật hành vi phù hợp | Giả định mọi service/scene object khác đã sẵn sàng |
| `Start` | Ghép hệ thống sau khởi tạo scene khi quy trình phù hợp | Tin rằng mọi target động/async đã spawn xong |
| `Initialize/Bind` do installer gọi | Nhận dependency rõ ràng, chuyển state `Ready` | Coi `Awake` của mọi nơi có thứ tự cố định |
| `OnDisable` | Unsubscribe khi chỉ cần lắng nghe lúc active, cancel việc phụ thuộc UI | Để static/event giữ callback đã không còn được dùng |
| `OnDestroy` | Tháo reference, release/cleanup theo quyền sở hữu | Dựa vào callback này để luôn save game khi OS kill |

**Script Execution Order** hoặc `[DefaultExecutionOrder]` có thể xử lý một số ràng buộc cụ thể, nhưng không tự giải quyết mọi trường hợp dynamic spawn, scene additive, async data load hay dependency của asset. Thường tốt hơn là **bootstrap rõ thứ tự** và một state `Ready` có thể quan sát.

### 4.2. Scene và prefab làm thay đổi thời điểm sẵn sàng

Khi `SceneManager.LoadSceneAsync` được dùng:

1. Một màn hình loading có thể đang sống trong scene/manager riêng.
2. Các GameObject trong scene mới được tạo và các callback lifecycle chạy theo quá trình kích hoạt.
3. Hệ thống scene installer gắn player, camera, UI, audio, nhiệm vụ và state.
4. **Chỉ sau khi dependency bắt buộc đã được gắn**, gameplay mới nên mở input hoặc cập nhật các đối tượng cần chúng.

Với `DontDestroyOnLoad`, GameObject manager có thể tồn tại qua scene, **nhưng tham chiếu tới player/UI của scene cũ vẫn có thể đã bị hủy**. Khi tạo player mới, phải gọi lại `Bind` hoặc thay connection tại điểm đã định; không trông chờ static `Instance` tự đổi đúng target.

Nếu GameObject bị `SetActive(false)` trong scene, một số callback khởi tạo có thể chưa chạy theo kỳ vọng; không dựa vào việc object “có trong Hierarchy” để kết luận nó đã `Ready`.

## 5. Ví dụ: camera follower chịu được respawn và mất target

Thay vì cho camera tự tìm `Player.Instance.transform` trong `Awake`, dùng một script có **tham chiếu được truyền vào**. Khi nhân vật bị hủy, script dừng di chuyển mà không truy cập wrapper mất hiệu lực; khi respawn, scene coordinator gắn mục tiêu mới.

### 5.1. TargetFollower.cs

```csharp
using UnityEngine;

public sealed class TargetFollower : MonoBehaviour
{
    [SerializeField, Min(0f)] private float followSpeed = 7f;
    [SerializeField] private Vector3 offset = new Vector3(0f, 2f, -10f);

    private Transform target;
    private bool initialized;

    public bool IsReady => initialized && target != null;

    public bool Bind(Transform newTarget)
    {
        // Dùng toán tử Unity để từ chối reference đã Destroy.
        if (newTarget == null)
        {
            target = null;
            initialized = false;
            return false;
        }

        target = newTarget;
        initialized = true;
        return true;
    }

    public void Unbind()
    {
        target = null;
        initialized = false;
    }

    private void LateUpdate()
    {
        if (!initialized)
            return;

        if (target == null)
        {
            // Có thể xảy ra sau despawn hoặc unload scene.
            Unbind();
            return;
        }

        Vector3 wanted = target.position + offset;

        transform.position = Vector3.MoveTowards(
            transform.position,
            wanted,
            followSpeed * Time.deltaTime);
    }
}
```

`IsReady` kiểm tra **cả trạng thái khởi tạo lẫn native lifetime của target**, không chỉ một cờ bool. `LateUpdate` phù hợp trong nhiều camera follower đơn giản vì nhân vật đã cập nhật chuyển động ở các bước gameplay trước đó; nhưng với `Rigidbody`, camera damping/interpolation hoặc Cinemachine cần điều phối theo hệ thống thực tế. Cách này **không tự giải quyết jitter** nếu motor/physics và camera dùng thời gian không nhất quán.

Nếu game dùng camera riêng của một scene, `TargetFollower` nên nằm ở scene đó. Nếu camera sống xuyên scene, `Bind` phải được gọi cho mỗi player mới sau respawn/load và `Unbind` khi người chơi rời phiên. Không dùng `Find` lặp mỗi frame để “tự chữa” lifecycle.

### 5.2. SceneFollowInstaller.cs

```csharp
using UnityEngine;

public sealed class SceneFollowInstaller : MonoBehaviour
{
    [SerializeField] private TargetFollower follower;
    [SerializeField] private Transform playerRoot;

    private void Start()
    {
        if (follower == null || playerRoot == null)
        {
            Debug.LogError(
                "SceneFollowInstaller thiếu follower/playerRoot.",
                this);
            return;
        }

        if (!follower.Bind(playerRoot))
        {
            Debug.LogError("Không gắn được target cho camera.", this);
        }
    }

    // Scene coordinator có thể gọi sau khi tạo player mới.
    public void OnPlayerRespawned(Transform newPlayer)
    {
        if (follower != null)
            follower.Bind(newPlayer);
    }

    public void OnPlayerDespawning()
    {
        if (follower != null)
            follower.Unbind();
    }
}
```

Ở đây `Start` chỉ là một **điểm ghép phù hợp với scene ví dụ**, không phải lời đảm bảo mọi hệ thống tải bất đồng bộ xong trước `Start`. Nếu player được tạo qua Addressables/scene async, gọi `OnPlayerRespawned` hoặc một `Initialize` rõ ràng **sau khi việc tạo hoàn tất**. Việc `Bind` trả bool cho phép installer biết lúc nào target chưa sẵn sàng thay vì để lỗi nổ trong `LateUpdate`.

**Không nên nhét việc cấp phát player, quản lý scene, kiểm tra HP và hiển thị UI vào `TargetFollower`.** Follower chỉ sở hữu nhiệm vụ di chuyển theo target đã hợp lệ; phần kết nối nằm tại composition point.

## 6. Event, coroutine và async tạo ra tham chiếu “sống lâu hơn scene”

Một đối tượng có thể đã bị hủy nhưng một sự kiện hoặc callback vẫn giữ **managed reference** tới wrapper của nó. Các nguồn thường gặp:

- Event `static` hoặc singleton service có delegate trỏ tới một `MonoBehaviour` trong scene đã unload.
- Coroutine/Task giữ `Transform`, `TMP_Text` hoặc `AudioSource` để truy cập sau một lần `yield`/`await`.
- Object pool giữ tham chiếu và trạng thái cũ sau khi đối tượng được trả về pool hoặc thay instance.
- Lambda/closure nắm giữ `this` hoặc scene object trong thời gian dài.
- Async scene load hoặc networking callback chạy xong sau khi người chơi đổi scene/menu.

### 6.1. Đăng ký/hủy event theo đúng lifetime

```csharp
using System;
using UnityEngine;

public static class GameSignals
{
    public static event Action PlayerRespawned;

    public static void PublishPlayerRespawned()
    {
        PlayerRespawned?.Invoke();
    }

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        PlayerRespawned = null;
    }
}

public sealed class RespawnIndicator : MonoBehaviour
{
    private void OnEnable()
    {
        GameSignals.PlayerRespawned += OnRespawned;
    }

    private void OnDisable()
    {
        GameSignals.PlayerRespawned -= OnRespawned;
    }

    private void OnRespawned()
    {
        Debug.Log("Player vừa respawn.", this);
    }
}
```

Vì event `PlayerRespawned` là `static`, nó có vòng đời **khác scene**; subscriber cần cleanup đúng lúc. `ResetStatics()` dùng để hạn chế listener cũ giữa các lần Play khi bật tùy chọn **Enter Play Mode Options → Disable Domain Reload**; reset này cần phù hợp bootstrap và policy của game. Event có thể được gán `null` **bên trong class khai báo event**, không thể đặt trực tiếp từ script khác.

Với hệ thống lớn, một event bus **phạm vi scene hoặc session** thường dễ quản lý hơn event static toàn cục. Đừng lạm dụng reset event giữa gameplay: điều đó có thể xóa cả listener hợp lệ.

### 6.2. Kiểm tra lại sau yield hoặc await

```csharp
using System.Collections;
using UnityEngine;

public sealed class DelayedIndicator : MonoBehaviour
{
    [SerializeField] private GameObject marker;

    private IEnumerator ShowLater()
    {
        // Chờ một frame: target có thể bị Destroy trong thời gian này.
        yield return null;

        if (this == null || marker == null || !isActiveAndEnabled)
            yield break;

        marker.SetActive(true);
    }

    public void RequestShow()
    {
        if (isActiveAndEnabled)
            StartCoroutine(ShowLater());
    }
}
```

Đây là minh họa kiểm tra sau điểm chờ. Coroutine gắn với `MonoBehaviour` có quy tắc dừng theo lifetime GameObject, nhưng **không đồng nghĩa một C# Task bất kỳ tự bị cancel khi GameObject bị Destroy**. Với `async`/`await`, cần `CancellationToken` (nếu API chấp nhận), kiểm tra object còn hợp lệ sau `await` và đảm bảo **chỉ thao tác Unity API trên main thread**. Một token chỉ là yêu cầu hủy; nó không tự hủy mọi operation như `SceneManager.LoadSceneAsync`.

**Không dùng `ReferenceEquals(marker, null)` ở đây**: mục tiêu là kiểm tra Unity object có còn hợp lệ, nên `marker == null` đúng hơn. Với các adapter dưới interface, áp dụng cách kiểm tra ở mục 2.2.

## 7. Kiểm thử bằng Unity Test Framework

Các unit test C# thuần túy có thể kiểm tra model, state, validation. Nhưng những vấn đề như `Destroy`, `MonoBehaviour`, vòng đời scene và `UnityEngine.Object == null` cần **Play Mode test** chạy qua Player Loop của Unity.

### 7.1. Chuẩn bị vùng test

- Kiểm tra Unity Test Framework và package test cần thiết trong project. Vị trí **Window → General → Test Runner** hoặc tên chức năng có thể khác theo phiên bản.
- Tạo **test assembly** dành cho Play Mode, cấu hình reference tới assembly chứa `TargetFollower` (nếu dự án dùng `.asmdef`) và Unity Test Framework/NUnit theo Inspector.
- Không đưa các test/editor-only dependency vào gameplay runtime assembly hoặc gắn test script lên prefab phát hành.
- Với Edit Mode test, chỉ kiểm tra logic không cần player loop hoặc khi có lý do kiểm chứng API Editor; đừng giả định mọi callback `Start`/`LateUpdate`/`Destroy` diễn ra như Play Mode.

### 7.2. Test target đã hủy

Ví dụ `TargetFollowerPlayModeTests.cs`:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class TargetFollowerPlayModeTests
{
    [UnityTest]
    public IEnumerator DestroyedTarget_IsDetectedAsUnavailable()
    {
        GameObject cameraGo = new GameObject("TestFollower");
        GameObject targetGo = new GameObject("TestTarget");
        TargetFollower follower = cameraGo.AddComponent<TargetFollower>();
        Transform remembered = targetGo.transform;

        try
        {
            Assert.IsTrue(follower.Bind(remembered));
            Assert.IsTrue(follower.IsReady);

            Object.Destroy(targetGo);
            yield return null; // Cho Unity xử lý Destroy.

            // Wrapper managed còn nhưng native object đã mất.
            Assert.IsTrue(remembered == null);
            Assert.IsFalse(
                object.ReferenceEquals(remembered, null));

            // Follower không tiếp tục coi target là hợp lệ.
            Assert.IsFalse(follower.IsReady);
        }
        finally
        {
            if (cameraGo != null)
                Object.Destroy(cameraGo);

            if (targetGo != null)
                Object.Destroy(targetGo);
        }
    }

    [UnityTest]
    public IEnumerator BindNull_LeavesFollowerNotReady()
    {
        GameObject cameraGo = new GameObject("TestFollower");

        try
        {
            TargetFollower follower =
                cameraGo.AddComponent<TargetFollower>();

            Assert.IsFalse(follower.Bind(null));
            Assert.IsFalse(follower.IsReady);

            yield return null;
            Assert.IsFalse(follower.IsReady);
        }
        finally
        {
            if (cameraGo != null)
                Object.Destroy(cameraGo);
        }
    }
}
```

**Hai điểm quan trọng:** sau `Destroy` cần để Unity xử lý theo vòng đời trước khi kết luận wrapper đã invalid; và test phải **dọn GameObject do chính mình tạo**, tránh để một test sau chạy trong scene bẩn. Các test trên cũng cố ý phân biệt `remembered == null` với `ReferenceEquals(remembered, null)` khi native đã mất.

Đừng dùng `DestroyImmediate` trong gameplay chỉ để làm test “chạy ngay”: nó có semantics khác, nên dùng đúng môi trường Edit Mode/Editor khi thật sự cần. Với scene reload, các Play Mode test nên dùng một **scene fixture riêng** hoặc quy trình setup/teardown kiểm soát được.

### 7.3. Bảng kiểm chứng khởi tạo và lifetime

| Ca thử | Cách tái hiện | Kết quả mong muốn |
| --- | --- | --- |
| Prefab thiếu field bắt buộc | Bỏ gán AudioClip/Canvas reference trong bản test | Console báo lỗi rõ đối tượng, không tiếp tục gây chuỗi exception |
| Thiếu component | Gắn script lên object không có dependency nếu cấu hình cho phép | `TryGetComponent` trả false, hệ thống không chạy sai |
| Chưa gọi Bind | Tạo follower trước player | `IsReady == false`, không truy cập target rỗng |
| Hủy target khi đang theo | `Destroy(player)`, chờ frame | Không `MissingReferenceException`, follower dừng an toàn |
| Respawn trong cùng scene | Tạo player mới, gọi `Bind` lại | Follower theo player mới, không giữ target cũ |
| Unload và load scene | Chuyển `Forest → Menu → Forest` | Manager/HUD không trỏ tới GameObject đã unload |
| Tải scene additive | Có hai scene hoặc hai player đồng thời | Dependency được nối theo đúng scope, không chọn “player đầu tiên” |
| Tắt/bật component ba lần | `SetActive` hoặc `enabled` theo kịch bản | Event handler không bị đăng ký lặp |
| Play Mode nhiều lần, Domain Reload off | Chạy–dừng–chạy | Static state/event không giữ dữ liệu từ lượt trước |
| Async callback đến sau unload | Bắt đầu Task, thoát scene trước khi xong | Không truy cập UI/Transform đã hủy, lỗi được quan sát |
| Development Build trên thiết bị | Chạy lại luồng lỗi từng gặp trong Editor | Player không còn exception hoặc Missing Script |

Kết quả không chỉ là “Console im lặng”. Ví dụ khi `TargetFollower` mất target, phải xác minh **nó thực sự ngừng theo dõi**, rồi tiếp tục hoạt động sau khi `Bind` đúng object mới.

## 8. Dùng công cụ gỡ lỗi để tìm nguyên nhân

### 8.1. Stack trace, Inspector và breakpoint

Khi có lỗi:

1. Mở **Console**, bật chế độ hiển thị stack trace phù hợp, ưu tiên dòng script dự án thay vì chỉ dòng internal của Unity.
2. Trong **Inspector**, xác định prefab **asset** và **instance** nào được cấu hình. Một field gán đúng trên prefab gốc chưa chắc đã đúng với variant hoặc object bị override trong scene.
3. Đặt breakpoint tại `Awake`, `Start`, nơi `Bind`, `Destroy` và tại dòng ném exception. Quan sát `target`, `initialized`, `gameObject.activeInHierarchy` và reference thực sự thuộc scene nào.
4. Tại lúc phát hiện thiếu reference, log có **Unity context** để dễ bấm tới GameObject:
   
   ```csharp
   if (target == null)
       Debug.LogError(
           "Không có Target tại bước Initialize.", this);
   ```
   
5. Ghi các bước tái hiện chính xác: scene nào, click gì, số lần load, có tắt Domain Reload hay không.
6. Sửa nguồn gán/cleanup rồi chạy **test regression**, không chỉ thêm một `return` vào nơi lỗi nổ.

Không cần log mọi `Update`: log lặp tạo nhiều chuỗi, tăng **GC Alloc** và làm khó đọc thông tin. Chỉ log khi đổi trạng thái hoặc dùng breakpoint/Profiler Marker. Với bản phát hành, log không được chứa dữ liệu cá nhân hoặc nội dung save game nhạy cảm.

### 8.2. Debug.Assert và xác thực cấu hình

`Debug.Assert(condition, message, context)` hữu ích khi muốn thể hiện một giả định **phải đúng trong quá trình phát triển**, ví dụ một service bắt buộc đã sẵn sàng trước khi gameplay bắt đầu. Nhưng assert/log không thay thế xử lý runtime an toàn: trong Player, hệ thống vẫn có thể gặp dữ liệu bị hỏng, asset thiếu hoặc thao tác bất đồng bộ thất bại.

`OnValidate` và công cụ kiểm tra prefab trong Unity Editor có thể phát hiện field lỗi **trước Build**, nhưng không thay thế kiểm tra lại khi load save, spawn prefab từ nguồn động hoặc nhận dữ liệu mạng. Nên kết hợp **Editor validation + runtime guard + Play Mode regression**.

### 8.3. Phân biệt lỗi trong Editor và trên Player

Thông báo exception và cách hiển thị `UnityEngine.Object` đã hủy có thể khác giữa Unity Editor và Player, phiên bản Unity hoặc backend Mono/IL2CPP. Có trường hợp Editor đưa thông tin chi tiết `MissingReferenceException`, còn Player biểu hiện gần `NullReferenceException`. Vì vậy đừng viết test chỉ dựa vào **chuỗi thông báo lỗi chính xác**. Tốt hơn là kiểm tra **bất biến**: khi target bị hủy, camera không còn truy cập nó; khi spawn lại, camera đi theo target mới; trong mọi trường hợp không có crash.

Khi lỗi chỉ xuất hiện trên Android/iOS/PC build, đối chiếu Player log, Development Build, cấu hình scene list/stripping, init order và timing. Editor Play Mode không phải bằng chứng đầy đủ rằng vòng đời trên thiết bị đích luôn trùng khớp.

## 9. Bài thực hành: lỗi null sau chuyển scene và respawn

### 9.1. Bối cảnh và dữ kiện

Game Unity có ba scene: `MainMenu`, `Forest`, `Dungeon`. Player được tạo bằng `Instantiate` khi scene gameplay bắt đầu. Camera controller được giữ xuyên scene bằng `DontDestroyOnLoad`. Trong quá trình phát triển, nhóm ghi nhận:

- Mở **Dungeon trực tiếp** trong Editor đôi khi báo `NullReferenceException` tại `GameManager.Instance.CurrentPlayer.transform` trong `CameraController.Awake`.
- Từ Forest chuyển sang Dungeon, camera tiếp tục giữ `Transform` của player cũ. Khi player cũ bị Destroy, truy cập `target.position` có thể báo lỗi.
- HUD đăng ký vào event `static PlayerDied` khi `OnEnable` nhưng không hủy đăng ký lúc `OnDisable`; sau ba lượt vào scene, callback có thể chạy nhiều lần.
- Người chơi chết, player cũ bị hủy; sau đó tạo player mới **trong cùng scene**. Camera không tự theo lại.
- Một script thử dùng `target?.gameObject.SetActive(false)` để tránh lỗi; hiện tượng vẫn có thể xuất hiện.

**Yêu cầu:**

1. Xác định lỗi nào liên quan **chưa khởi tạo**, lỗi nào do **đối tượng đã bị hủy** và lỗi nào do **subscription sống quá lâu**.
2. Vì sao `target?.gameObject` không phải phép kiểm tra đáng tin cậy cho `UnityEngine.Object` đã bị hủy? Nêu cách kiểm tra và giới hạn khi biến có kiểu interface.
3. Thiết kế điểm nối dependency để camera nhận player mới, không phụ thuộc `GameManager.Instance.CurrentPlayer` trong `Awake`.
4. Viết các bước kiểm thử mở Dungeon trực tiếp, đổi Forest → Dungeon, Destroy/respawn player và bật/tắt HUD ba lần.
5. Mô tả khi nào dùng `Debug.LogError(..., this)`, khi nào kiểm tra `[SerializeField]` trong Inspector và khi nào cần Play Mode test.
6. Nếu dự án tắt Domain Reload, phải kiểm tra static field/event như thế nào giữa các lần Play?

### 9.2. Tự đối chiếu

**Câu 1.** `GameManager.Instance` chưa gán đúng thời điểm trong `CameraController.Awake` là lỗi khởi tạo/phụ thuộc ẩn. Camera giữ `Transform` sau `Destroy` là reference tới Unity object đã hủy. Event static không unsubscribe khiến delegate giữ HUD cũ và có thể gọi handler lặp. Respawn cần **Bind lại** vì instance cũ không tự đổi sang player mới.

**Câu 2.** `?.` chỉ kiểm tra tham chiếu CLR, không dùng toán tử null của Unity; wrapper có thể còn nhưng native object đã mất. Với biến kiểu `Transform`, dùng `target == null` hoặc `target != null` trước khi truy cập. Với biến kiểu interface, nếu implementation là `UnityEngine.Object`, cast/pattern sang Unity Object rồi kiểm tra `== null`.

**Câu 3.** Scene installer hoặc spawn coordinator tạo player, rồi gọi `cameraFollower.Bind(newPlayer.transform)` khi đối tượng đã sẵn sàng; gọi `Unbind` khi player despawn hoặc scene unload. Camera chỉ làm nhiệm vụ follow và tự kiểm tra target trong `LateUpdate`. Nếu dùng session manager xuyên scene, manager không được giữ scene reference cũ vô thời hạn.

**Câu 4.** Mở Dungeon trực tiếp không được crash do thiếu GameManager; camera chờ bind hợp lệ. Chuyển Forest → Dungeon không dùng player cũ; `Destroy` xong chờ frame, camera `IsReady == false`; respawn và bind lại, camera theo đúng player. Bật/tắt HUD ba lần, chỉ một handler hoạt động khi active và không có callback tới HUD đã unload.

**Câu 5.** Log lỗi kèm `this` khi cấu hình bắt buộc thiếu để tìm đúng GameObject. Kiểm tra `[SerializeField]` của prefab/variant/scene trong Inspector nếu giá trị chưa gán. Viết Play Mode test cho `Destroy`, `OnDisable`, `OnDestroy` và luồng scene/respawn, vì unit test C# thuần túy không mô phỏng đầy đủ native lifetime.

**Câu 6.** Static field và event có thể được giữ giữa các lần Play khi Domain Reload bị tắt. Kiểm tra nhiều vòng Play–Stop–Play, dọn subscription đúng `OnDisable`/`OnDestroy`, reset state theo điểm bootstrap phù hợp, ví dụ `RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)` đối với static state của phiên mới.

### 9.3. Tiêu chí hoàn thành

- Phân biệt được **null tham chiếu C#**, **Unity fake null** và **dependency chưa được khởi tạo**.
- Chọn đúng phép kiểm tra `UnityEngine.Object == null`, hiểu giới hạn của `?.`, `is null` và `ReferenceEquals`.
- Kiểm tra được prefab/scene/serialized fields, `GetComponent` và vấn đề thứ tự `Awake`/`Start`.
- Thiết kế `Bind`/`Unbind`, event subscription và cleanup theo vòng đời thay vì truy cập singleton ẩn.
- Viết được Play Mode test cho mục tiêu đã bị `Destroy` và kiểm thử regression qua load/unload scene.
- Dùng stack trace, Inspector, breakpoint, Development Build và Player log để xác nhận sửa lỗi trên thiết bị đích.

**Kết quả cần đạt:** người học có thể tái hiện, phân loại và sửa lỗi null, tham chiếu Unity object đã bị hủy hoặc khởi tạo sai thời điểm; bảo vệ `MonoBehaviour`, GameObject và prefab bằng reference rõ ràng, validation và test Play Mode; đồng thời bảo đảm game ổn định khi đổi scene, despawn/respawn, tắt Domain Reload và chạy Player build trên thiết bị đích.
