# Viết Play Mode test cho hành vi liên quan vòng đời Unity

> **Chương:** Kiểm thử và gỡ lỗi  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Edit Mode test** với **Play Mode test** và chọn đúng loại khi cần kiểm tra vòng đời `MonoBehaviour`, coroutine, scene hoặc physics.
2. Mô tả thứ tự và điều kiện kích hoạt `Awake`, `OnEnable`, `Start`, `Update`, `FixedUpdate`, `LateUpdate`, `OnDisable` và `OnDestroy`, không áp giả định sai cho nhiều GameObject.
3. Cài đặt Unity Test Framework, tạo test assembly Play Mode, viết `[UnityTest] IEnumerator` dùng `yield return null`, `WaitForFixedUpdate` và các assertion đúng thời điểm.
4. Tạo GameObject/component thử nghiệm trong test, quan sát callback bằng một **lịch sử sự kiện** thay vì suy đoán kết quả từ log Console.
5. Kiểm tra enable/disable, `SetActive`, coroutine, `Destroy` và cleanup bằng `[UnityTearDown]` để không làm bẩn test sau.
6. Tránh test không ổn định do thứ tự script, số frame, `Time.timeScale`, scene, static state hoặc sự phụ thuộc vào FPS/thiết bị.
7. Thực hành một tình huống với cửa tự mở sau một frame, kiểm tra hành vi khi disable/enable và phân tích kết quả chạy trong Editor so với player.

## 1. Khi nào hành vi chỉ có thể kiểm thử đúng ở Play Mode?

Một hàm tính sát thương thuần C# có thể được gọi và so kết quả trực tiếp trong **Edit Mode**. Nhưng nếu muốn biết một `MonoBehaviour` có thật sự nhận `Start` trước `Update`, coroutine có tiếp tục sau frame hay không, một prefab được bật lại có phát `OnEnable`, hoặc đối tượng có bị hủy khi unload scene, ta phải để **Unity player loop và đối tượng sống trong scene** vận hành.

| Cần kiểm thử | Edit Mode thường phù hợp? | Play Mode phù hợp hơn vì... |
| --- | --- | --- |
| Công thức HP, damage, chọn trạng thái, validate save | **Có** | Không cần scene, frame hay `MonoBehaviour`. |
| `Awake` → `OnEnable` → `Start` → `Update` | **Không phải cách kiểm thử chính** | Callback cần ngữ cảnh player loop ở thời gian chạy. |
| Component bị disable rồi bật lại | Có thể có một số thao tác Editor đặc biệt, nhưng dễ lệch runtime. | Có thể kiểm tra `enabled`, `SetActive` và callback đúng lúc. |
| Coroutine `yield return null` / chờ frame | Không đủ nếu chỉ gọi một phương thức thuần. | `[UnityTest]` có thể yield để Unity chạy các frame. |
| `FixedUpdate`, `Rigidbody2D`, trigger/collision | Kiểm thử toán lực riêng thì có thể. | Cần physics simulation, collider và thời điểm FixedUpdate. |
| Tải prefab/scene, `Destroy`, callback hủy | Không phản ánh đủ vòng đời runtime. | Có thể tạo, hủy, unload rồi quan sát kết quả thực. |
| `OnApplicationPause`, mất focus, quyền nền tảng | Không mô phỏng chính xác bằng test thuần. | Cần **Play Mode + kiểm thử thủ công trên thiết bị thật** cho sự kiện OS. |

**Play Mode test không đồng nghĩa game đã được kiểm thử trên mọi máy.** Nó xác minh code hoạt động trong môi trường Unity đang chạy test. Vẫn cần kiểm tra player build, cấu hình đồ họa, Input System, tải scene, tài nguyên, âm thanh và hiệu năng trên thiết bị đích.

### Chọn đúng ranh giới kiểm thử

```mermaid
flowchart LR
    A[Hàm thuần: không dùng engine state] --> E[Edit Mode / NUnit Test]
    B[MonoBehaviour + frame / coroutine / scene] --> P[Play Mode / UnityTest]
    C[OS lifecycle / touch / GPU / audio device] --> D[Player build + device test]
    E --> R[Phản hồi nhanh]
    P --> R
    D --> R
```

Ví dụ `DamageCalculator.Calculate(...)` nên có Edit Mode test nhỏ, còn `PlayerHealth.OnEnable` đăng ký sự kiện nhận damage rồi `OnDisable` hủy đăng ký cần Play Mode test để kiểm tra vòng đời thực tế. **Đừng biến mọi phép cộng/trừ thành Play Mode test**: vừa chậm hơn vừa khó truy ra lỗi.

## 2. Chuẩn bị Unity Test Framework và thư mục thử nghiệm

Trong dự án Unity có hệ test:

1. Mở **Window > General > Test Runner** (tên/đường dẫn có thể khác theo phiên bản), kiểm tra package **Test Framework** (`com.unity.test-framework`) qua Package Manager.
2. Tạo **test assembly dành cho Play Mode** thông qua Test Runner hoặc tạo thư mục test và Assembly Definition (`.asmdef`) đánh dấu **Test Assemblies**.
3. Trong một dự án có assembly runtime riêng (ví dụ `Game.Runtime`), thêm assembly reference đến runtime assembly để test nhìn thấy các lớp gameplay.
4. Chạy **PlayMode** trong Test Runner; xem test xuất hiện trong danh sách. Nếu không thấy, kiểm tra `.asmdef`, `Test Assemblies`, platform/define constraints và Console compile errors.
5. Với project đang dùng Unity phiên bản khác nhau, đối chiếu API NUnit/Unity Test Framework của **phiên bản package đã cài**; không trộn script Play Mode tests với code dành riêng cho Editor mà chưa khai báo assembly reference.

Một cấu trúc thư mục **minh họa trong dự án Unity**:

```text
Assets/
├─ Scripts/
│  ├─ Game.Runtime.asmdef
│  └─ LifecycleProbe.cs
└─ Tests/
   └─ PlayMode/
      ├─ Game.PlayModeTests.asmdef
      ├─ LifecycleProbePlayModeTests.cs
      └─ DoorLifecyclePlayModeTests.cs
```

**Không cần đưa test code vào bản phát hành game.** Assembly test được hệ thống Test Framework biên dịch/chạy trong ngữ cảnh kiểm thử; runtime component có thể nằm trong assembly gameplay. Đừng đặt `using UnityEditor;` tùy ý trong runtime assembly khiến player build không biên dịch.

### NUnit và Unity Test Framework phối hợp ra sao?

| Công cụ | Cách dùng | Ví dụ |
| --- | --- | --- |
| `[Test]` | Phương thức kiểm thử đồng bộ, thường phù hợp logic thuần. | So kết quả `ClampHp(125, 100)` với `100`. |
| `[UnityTest]` | Phương thức trả `IEnumerator`, có thể `yield` theo tiến trình Unity. | Chờ một hoặc vài frame rồi kiểm tra `Start/Update`. |
| `[SetUp]` / `[TearDown]` | Chuẩn bị/dọn dữ liệu đồng bộ theo NUnit. | Lưu/khôi phục cờ test thuần. |
| `[UnitySetUp]` / `[UnityTearDown]` | Setup/teardown có thể `yield`, cần thiết để đợi Unity xử lý `Destroy`, scene unload. | Destroy GameObject test và chờ frame. |
| `Assert.That` / `Assert.AreEqual` | So kết quả rõ ràng; fail khi điều kiện không đạt. | So số lần `OnEnable`, thứ tự sự kiện. |

**Lưu ý:** kiểm thử coroutine không nên dùng `Thread.Sleep` để “cho Unity chạy thêm”: việc đó chặn thread chạy test/engine, không tiến hành player loop theo cách mong muốn. Với `[UnityTest]`, dùng `yield return null`, `WaitForFixedUpdate` hoặc những yield instruction phù hợp, và giới hạn số lần chờ.

## 3. Bản đồ vòng đời MonoBehaviour cần kiểm chứng

Khi tạo một GameObject **đang active** rồi gắn một component **enabled**, những callback thông dụng có quan hệ:

```mermaid
flowchart TD
    A[GameObject active + AddComponent] --> B[Awake]
    B --> C[OnEnable]
    C --> D[Start trước Update đầu tiên]
    D --> E[Update / LateUpdate theo các frame]
    E --> F{Đối tượng hoặc component bị tắt?}
    F -->|Component.enabled = false| G[OnDisable]
    F -->|GameObject.SetActive false| G
    G --> H{Bật lại?}
    H -->|Có| C
    F -->|Destroy| I[OnDisable nếu đang enabled]
    I --> J[OnDestroy sau giai đoạn Destroy phù hợp]
```

**Đây là sơ đồ khái niệm, không phải mọi callback đều xuất hiện ở mọi đối tượng.** `Awake` chỉ chạy một lần khi instance được khởi tạo/kích hoạt theo quy tắc Unity; `Start` chạy một lần trước Update đầu tiên **khi component được enabled**. `OnEnable` có thể lặp lại mỗi lần bật; `OnDisable` thường xảy ra khi tắt hoặc hủy đối tượng từng hoạt động. `OnDestroy` chỉ được Unity gọi cho object đã từng active trong vòng đời, theo quy tắc engine.

| Callback | Khi nào cần quan sát? | Không nên giả định |
| --- | --- | --- |
| `Awake` | Khởi tạo reference nội bộ trước khi sử dụng. | `Awake` của mọi component trong mọi GameObject luôn theo một thứ tự toàn cục cố định. |
| `OnEnable` | Đăng ký event, bắt đầu nhận input/cập nhật. | Gọi một lần suốt đời; thật ra có thể lặp khi bật/tắt. |
| `Start` | Bắt đầu logic cần GameObject đang active/enabled trước frame update. | Chạy lại mỗi lần bật component. |
| `Update` | Logic theo frame; vẫn có thể được gọi khi `timeScale = 0` với `deltaTime = 0`. | Được gọi số lần cố định trong một giây trên mọi máy. |
| `FixedUpdate` | Logic theo nhịp physics cố định, phụ thuộc cấu hình timing. | Luôn được gọi đúng một lần cho mỗi frame render. |
| `LateUpdate` | Theo sau giai đoạn Update, hay dùng camera follow. | Là một “frame riêng” hoặc sẽ xảy ra dù component đang disable. |
| `OnDisable` | Dọn đăng ký event và trạng thái khi component/GO tắt. | `OnDisable` luôn đồng nghĩa object sắp bị hủy. |
| `OnDestroy` | Dọn tài nguyên cuối đời object active trong vòng đời. | `Object.Destroy` làm component biến mất hoàn toàn ngay trong chính dòng gọi. |

### Phân biệt component `enabled` và GameObject `active`

- `component.enabled = false`: GameObject vẫn active; component không nhận `Update` nhưng GameObject có thể chứa component khác vẫn hoạt động.
- `gameObject.SetActive(false)`: tắt **toàn GameObject** cùng các component, với ảnh hưởng lên `activeInHierarchy` của đối tượng con.
- `OnEnable` chỉ chạy khi **component vừa enabled vừa active trong hierarchy**. Bật `component.enabled = true` trong khi GameObject cha inactive chưa làm component thực sự hoạt động.
- `Awake` và `Start` **không phải một cặp luôn chạy sát nhau**: component có thể bị disable trong nhiều frame trước lần `Start` đầu tiên.
- Khi so **hai GameObject khác nhau**, đừng đòi thứ tự callback toàn cục nếu không có cơ chế kiểm soát Script Execution Order hoặc sự phụ thuộc được thiết kế rõ.

## 4. Tạo một MonoBehaviour ghi lại vòng đời

Ta cần một component **không phụ thuộc UI, scene asset hay dữ liệu bên ngoài**. Thay vì chỉ dùng `Debug.Log` rồi đọc thủ công, component lưu callback thành chuỗi trong một danh sách. Test có thể đếm, so thứ tự và kiểm tra điều kiện.

Tạo file **`LifecycleProbe.cs`** trong runtime assembly của project:

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public sealed class LifecycleProbe : MonoBehaviour
{
    private readonly List<string> callbacks = new List<string>();

    public IReadOnlyList<string> Callbacks => callbacks;
    public int UpdateCount { get; private set; }
    public int FixedUpdateCount { get; private set; }
    public int LateUpdateCount { get; private set; }
    public bool OneFrameWorkFinished { get; private set; }

    private void Awake() => callbacks.Add("Awake");
    private void OnEnable() => callbacks.Add("OnEnable");
    private void Start() => callbacks.Add("Start");

    private void Update()
    {
        UpdateCount++;
        // Không ghi sự kiện Update vào List mỗi frame để tránh tăng vô hạn.
    }

    private void FixedUpdate() => FixedUpdateCount++;
    private void LateUpdate() => LateUpdateCount++;
    private void OnDisable() => callbacks.Add("OnDisable");
    private void OnDestroy() => callbacks.Add("OnDestroy");

    public int CountCallback(string callbackName)
    {
        int count = 0;
        foreach (string item in callbacks)
            if (item == callbackName)
                count++;
        return count;
    }

    public int FirstIndexOf(string callbackName)
    {
        for (int i = 0; i < callbacks.Count; i++)
            if (callbacks[i] == callbackName)
                return i;
        return -1;
    }

    public void BeginOneFrameWork()
    {
        StartCoroutine(FinishNextFrame());
    }

    private IEnumerator FinishNextFrame()
    {
        yield return null;
        OneFrameWorkFinished = true;
    }
}
```

**Vì sao dùng hai loại dữ liệu?** `Awake`, `OnEnable`, `Start`, `OnDisable`, `OnDestroy` thường chỉ xuất hiện một hoặc vài lần và ta cần thứ tự của chúng. Ngược lại, `Update`/`FixedUpdate`/`LateUpdate` có thể xảy ra hàng nghìn lần; chỉ giữ **count** giúp test rõ mà không cấp phát/gia tăng danh sách liên tục.

Để đo `OnDestroy`, test sẽ **giữ reference tới `Callbacks`** trước khi gọi `Destroy`. Sau khi native Unity object bị hủy, `MonoBehaviour` có ngữ nghĩa so sánh với `null` riêng; đừng dựa vào việc tiếp tục truy cập component đã hủy để khẳng định dữ liệu còn hợp lệ. Danh sách C# đã lấy trước vẫn có thể dùng để đối chiếu kết quả.

## 5. Viết Play Mode tests cho Awake, Start, enable và Destroy

Tạo file **`LifecycleProbePlayModeTests.cs`** trong **Play Mode test assembly**, tham chiếu runtime assembly chứa `LifecycleProbe`. Những test dưới đây chủ động tạo `GameObject` đang active, thay trạng thái và **chờ Unity chạy frame**.

```csharp
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class LifecycleProbePlayModeTests
{
    private GameObject subject;
    private float previousTimeScale;

    [SetUp]
    public void BeforeEach()
    {
        previousTimeScale = Time.timeScale;
        Time.timeScale = 1f; // Không bị test Pause trước đó khóa FixedUpdate.
    }

    [UnityTearDown]
    public IEnumerator AfterEach()
    {
        Time.timeScale = previousTimeScale;
        if (subject != null)
            Object.Destroy(subject);
        subject = null;
        yield return null; // Cho Destroy hoàn tất trước test tiếp theo.
    }

    [UnityTest]
    public IEnumerator AwakeAndEnable_BeforeStart_ThenUpdate()
    {
        subject = new GameObject("Lifecycle_Test");
        var probe = subject.AddComponent<LifecycleProbe>();

        // AddComponent lên object active gọi Awake/OnEnable tại đây.
        Assert.AreEqual(1, probe.CountCallback("Awake"));
        Assert.AreEqual(1, probe.CountCallback("OnEnable"));
        Assert.AreEqual(0, probe.CountCallback("Start"));

        yield return null;
        yield return null;

        Assert.AreEqual(1, probe.CountCallback("Start"));
        Assert.GreaterOrEqual(probe.UpdateCount, 1);
        Assert.GreaterOrEqual(probe.LateUpdateCount, 1);
        Assert.Less(probe.FirstIndexOf("Awake"),
                    probe.FirstIndexOf("OnEnable"));
        Assert.Less(probe.FirstIndexOf("OnEnable"),
                    probe.FirstIndexOf("Start"));
    }

    [UnityTest]
    public IEnumerator DisableComponent_StopsUpdate_StartIsNotRepeated()
    {
        subject = new GameObject("Disable_Test");
        var probe = subject.AddComponent<LifecycleProbe>();
        yield return null;
        yield return null; // Start đã chạy.

        int countBeforeDisable = probe.UpdateCount;
        probe.enabled = false;
        Assert.AreEqual(1, probe.CountCallback("OnDisable"));

        yield return null;
        yield return null;
        Assert.AreEqual(countBeforeDisable, probe.UpdateCount);

        probe.enabled = true;
        Assert.AreEqual(2, probe.CountCallback("OnEnable"));
        yield return null;
        yield return null;
        Assert.AreEqual(1, probe.CountCallback("Awake"));
        Assert.AreEqual(1, probe.CountCallback("Start"));
        Assert.Greater(probe.UpdateCount, countBeforeDisable);
    }

    [UnityTest]
    public IEnumerator SetActiveFalse_StopsChildren_ThenReenables()
    {
        subject = new GameObject("Parent_Test");
        var child = new GameObject("Child");
        child.transform.SetParent(subject.transform);
        var probe = child.AddComponent<LifecycleProbe>();

        yield return null;
        subject.SetActive(false);
        Assert.IsFalse(child.activeInHierarchy);
        Assert.AreEqual(1, probe.CountCallback("OnDisable"));

        subject.SetActive(true);
        Assert.IsTrue(child.activeInHierarchy);
        Assert.AreEqual(2, probe.CountCallback("OnEnable"));
        yield return null;
        Assert.AreEqual(1, probe.CountCallback("Start"));
    }

    [UnityTest]
    public IEnumerator Destroy_InvokesCleanupAfterUnityProcessesIt()
    {
        subject = new GameObject("Destroy_Test");
        var probe = subject.AddComponent<LifecycleProbe>();
        yield return null;

        IReadOnlyList<string> history = probe.Callbacks;
        Object.Destroy(subject);
        yield return null; // Destroy được xử lý ở cuối vòng lặp frame.

        Assert.That(history, Does.Contain("OnDisable"));
        Assert.That(history, Does.Contain("OnDestroy"));
        Assert.IsTrue(probe == null); // Unity Object đã bị hủy.
        subject = null;
    }

    [UnityTest]
    public IEnumerator FixedUpdate_RunsOnPhysicsTimeStep()
    {
        subject = new GameObject("FixedUpdate_Test");
        var probe = subject.AddComponent<LifecycleProbe>();

        yield return new WaitForFixedUpdate();
        yield return new WaitForFixedUpdate();

        Assert.GreaterOrEqual(probe.FixedUpdateCount, 1);
        // Không Assert FixedUpdateCount == UpdateCount!
    }

    [UnityTest]
    public IEnumerator Coroutine_FinishesAfterAtLeastOneFrame()
    {
        subject = new GameObject("Coroutine_Test");
        var probe = subject.AddComponent<LifecycleProbe>();

        probe.BeginOneFrameWork();
        Assert.IsFalse(probe.OneFrameWorkFinished);

        yield return null;
        yield return null;
        Assert.IsTrue(probe.OneFrameWorkFinished);
    }
}
```

### Vì sao từng assertion đáng tin?

- **Awake/OnEnable ngay sau `AddComponent`:** ví dụ chủ động dùng GameObject **đang active**, không phải prefab inactive. Trong một setup phức tạp, nếu tạo GameObject inactive thì nhiều callback chưa chạy trước khi được activate.
- **Hai lần `yield return null`:** mục tiêu là chờ chắc chắn `Start`/`Update` hoặc coroutine một-frame có cơ hội chạy, **không** giả định đúng một frame render tương ứng đúng một physics tick.
- **Disable:** so **số lần Update trước và sau** khi component bị tắt, không so một con số FPS cố định. Bật lại `OnEnable` tăng thêm một lần, còn `Start` vẫn một lần.
- **SetActive parent:** kiểm tra `activeInHierarchy` của **con**, không chỉ `activeSelf`, vì con có thể tự đánh dấu active nhưng bị cha khóa.
- **Destroy:** đợi thêm một frame rồi đọc danh sách managed đã chụp trước. `Object.Destroy` không phải `Object.DestroyImmediate`; tránh dùng `DestroyImmediate` cho bài kiểm thử vòng đời runtime.
- **FixedUpdate:** chờ `WaitForFixedUpdate` trong điều kiện time scale được phục hồi; không đòi `FixedUpdateCount` đúng bằng số lần `Update`.
- **Teardown:** test nào tạo GameObject đều lưu nó trong `subject`, rồi `[UnityTearDown]` hủy sau khi test xong; tránh một component cũ tiếp tục cập nhật và làm thay đổi kết quả test sau.

**Giới hạn thực tế:** test runner, cấu hình test isolation, script execution order và tốc độ thiết bị có thể ảnh hưởng số frame cần chờ. Những assertion quan trọng là **sự kiện có/không có, quan hệ thứ tự bên trong cùng component và trạng thái cuối**, không phải từng mốc mili giây chính xác.

## 6. Test hành vi gameplay: cửa tự mở sau một frame

Đếm callback là bước đầu; Play Mode test thực sự có ích khi chứng minh **hành vi gameplay do callback gây ra**. Giả sử một cánh cửa cần chạy một thao tác khởi tạo bất đồng bộ đơn giản: sau khi được bật, cửa mở ở frame kế tiếp; nếu cửa bị tắt trước lúc đó, nó **không được mở ngầm** trong khi inactive.

Tạo **`FrameDelayedDoor.cs`** trong runtime assembly:

```csharp
using System.Collections;
using UnityEngine;

public sealed class FrameDelayedDoor : MonoBehaviour
{
    public bool IsOpen { get; private set; }
    public int OpenCount { get; private set; }

    private Coroutine pendingOpen;

    private void OnEnable()
    {
        IsOpen = false;
        pendingOpen = StartCoroutine(OpenNextFrame());
    }

    private IEnumerator OpenNextFrame()
    {
        yield return null;
        IsOpen = true;
        OpenCount++;
        pendingOpen = null;
    }

    private void OnDisable()
    {
        // Không chỉ dựa vào việc GameObject inactive tự hủy coroutine:
        // tắt riêng MonoBehaviour không luôn có cùng cơ chế.
        if (pendingOpen != null)
            StopCoroutine(pendingOpen);
        pendingOpen = null;
        IsOpen = false;
    }
}
```

Mẫu này đơn giản để nhìn ra thứ tự: `OnEnable` bắt đầu coroutine, nhưng trước lần `yield return null` hoàn tất, `IsOpen` vẫn false. `OnDisable` gọi `StopCoroutine` **có chủ đích**, vì disable **riêng component** và SetActive false của **GameObject** không giống nhau về vòng đời coroutine.

Tạo **`DoorLifecyclePlayModeTests.cs`** trong test assembly:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class DoorLifecyclePlayModeTests
{
    private GameObject subject;

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (subject != null)
            Object.Destroy(subject);
        subject = null;
        yield return null;
    }

    [UnityTest]
    public IEnumerator EnabledDoor_OpensAfterFrame()
    {
        subject = new GameObject("Door_Normal");
        var door = subject.AddComponent<FrameDelayedDoor>();
        Assert.IsFalse(door.IsOpen);

        yield return null;
        yield return null;

        Assert.IsTrue(door.IsOpen);
        Assert.AreEqual(1, door.OpenCount);
    }

    [UnityTest]
    public IEnumerator DisableBeforeNextFrame_CancelsPendingOpen()
    {
        subject = new GameObject("Door_Disabled");
        var door = subject.AddComponent<FrameDelayedDoor>();
        subject.SetActive(false);

        yield return null;
        yield return null;

        Assert.IsFalse(door.IsOpen);
        Assert.AreEqual(0, door.OpenCount);

        subject.SetActive(true);
        yield return null;
        yield return null;

        Assert.IsTrue(door.IsOpen);
        Assert.AreEqual(1, door.OpenCount);
    }

    [UnityTest]
    public IEnumerator DisablingComponent_AlsoCancelsCoroutine()
    {
        subject = new GameObject("Door_ComponentOff");
        var door = subject.AddComponent<FrameDelayedDoor>();
        door.enabled = false;

        yield return null;
        yield return null;
        Assert.IsFalse(door.IsOpen);
        Assert.AreEqual(0, door.OpenCount);

        door.enabled = true;
        yield return null;
        yield return null;

        Assert.IsTrue(door.IsOpen);
        Assert.AreEqual(1, door.OpenCount);
    }
}
```

**Điểm được kiểm chứng:** việc tắt GameObject hoặc disable component trước khi coroutine chạy tiếp **hủy công việc đang chờ**, còn bật lại sẽ bắt đầu một lần mở mới. Nếu `FrameDelayedDoor.OnDisable` không dừng coroutine và chỉ disable component, test thứ ba có thể phát hiện cửa vẫn mở sau khi đã tắt. Với game thật, logic tương tự áp dụng cho **đăng ký input, tải asset theo nhu cầu, countdown, animation và hiệu ứng kéo dài**.

### Vì sao không test bằng `WaitForSeconds(0.01f)`?

Ở đây hành vi đặc tả là **frame tiếp theo**, không phải sau 10 ms. Dùng `yield return null` biểu diễn đúng hợp đồng. Nếu nghiệp vụ là "cửa tự đóng sau 2 giây gameplay", test cần xét **đồng hồ được chọn**: scaled time, unscaled time hoặc clock do game cấp; khi cần độ chính xác, tách phần tính thời gian ra khỏi MonoBehaviour hoặc cấp một clock giả lập cho test.

## 7. `Update`, `FixedUpdate`, `LateUpdate` và `Time.timeScale`

Một lỗi phổ biến là test đòi:

```csharp
// SAI: không có bảo đảm một physics tick cho mỗi render frame.
Assert.AreEqual(probe.UpdateCount, probe.FixedUpdateCount);
```

Tùy FPS, `Time.fixedDeltaTime`, `Time.maximumDeltaTime` và tải CPU, một frame render có thể có **0, 1 hoặc nhiều physics ticks**. `FixedUpdate` liên quan tới nhịp thời gian physics; camera follow thường dùng `LateUpdate` sau cập nhật gameplay; `Update` thường dùng cho input/logic theo frame.

### Chờ đúng điều kiện, không chờ bằng giấc ngủ hệ điều hành

| Nhu cầu kiểm thử | Chờ phù hợp | Cảnh báo |
| --- | --- | --- |
| `Start` hoặc một coroutine `yield return null` | `yield return null` một/vài lần. | Không biến số frame thành yêu cầu gameplay khi không cần. |
| Có ít nhất một lần FixedUpdate | `yield return new WaitForFixedUpdate()`. | Khi `Time.timeScale = 0`, chờ physics tick có thể không tiếp tục. |
| Chờ thời gian gameplay | `yield return new WaitForSeconds(seconds)`. | Dựa trên scaled time, không phù hợp test đang pause. |
| Chờ thời gian thực | `yield return new WaitForSecondsRealtime(seconds)`. | Tốc độ thực tế/CI có thể làm test chậm và không ổn định. |
| Chờ một sự kiện/bất đồng bộ | Poll với giới hạn số frame/thời gian và assert trạng thái. | Không dùng vòng `while (!done) yield return null` **vô hạn**. |

Nếu muốn chứng minh game pause nhưng UI vẫn được `Update`, một test có thể:

1. Tạo component và chờ một FixedUpdate khi `timeScale = 1`.
2. Chụp `FixedUpdateCount`, đặt `Time.timeScale = 0`.
3. `yield return null` một vài lần, kiểm tra `UpdateCount` tiếp tục tăng trong khi `FixedUpdateCount` không tăng.
4. **Khôi phục `Time.timeScale` trong teardown**, kể cả khi assert thất bại. Đừng `yield return new WaitForFixedUpdate()` khi đang pause rồi chờ test tự kết thúc.

Phương thức `[UnityTearDown]` trong ví dụ chính khôi phục `previousTimeScale` rồi hủy GameObject. Với hệ thống có nhiều test dùng time scale, có thể đặt một **test fixture quản lý state** rõ ràng; nếu một test bất ngờ bị dừng giữa setup/teardown, chạy lại trong môi trường được reset để kết quả không bị nhiễm.

### Khi nào cần `WaitUntil`?

`WaitUntil(() => service.IsReady)` diễn đạt điều kiện hoàn tất tốt, nhưng không có **timeout mặc định phù hợp mục đích kiểm thử**. Nếu service có thể lỗi mạng hoặc không có event, test sẽ treo. Hãy dùng vòng chờ hữu hạn:

```csharp
// Trích bên trong một [UnityTest] IEnumerator, không phải test độc lập:
int framesRemaining = 120;
while (!service.IsReady && framesRemaining-- > 0)
    yield return null;
Assert.IsTrue(service.IsReady, "Service không sẵn sàng sau 120 frame.");
```

Đây là **giới hạn theo frame**, không bảo đảm 120 frame tương ứng một số giây cố định. Với chờ mạng/load scene hoặc thiết bị chạy FPS rất khác, cần một **timeout wall-clock/unscaled time** phù hợp và test double để kiểm tra lỗi có kiểm soát, không dựa vào dịch vụ thật để quyết định mọi lần test.

## 8. Scene, prefab và hủy đối tượng khi chuyển màn

Một GameObject trong prefab thường chạy `Awake`/`OnEnable` khi **instantiate và active**, nhưng `Start` chỉ chạy trước Update đầu tiên. Nếu prefab được tạo inactive, callback được trì hoãn theo điều kiện active của Unity. Một Play Mode test có thể:

1. Có prefab/reference được gán từ test fixture, hoặc tạo đối tượng trong code như `LifecycleProbe`.
2. Gọi `Instantiate` và kiểm tra component có tồn tại, callback ban đầu đúng cho active state của prefab.
3. `yield return null`, rồi kiểm tra dữ liệu được khởi tạo trong `Start`.
4. Đặt prefab inactive/active và đếm `OnEnable`/`OnDisable`.
5. Dọn instance bằng `Destroy` và chờ frame; **không lưu reference đến object đã hủy trong static singleton**.

Với **additive scene**, một hành vi khác cần kiểm thử là unload scene phải dọn những GameObject do scene đó sở hữu. Đây là một test độc lập, dùng **scene tạm tạo bằng code** thay vì phụ thuộc vào một scene asset nằm trong Build Settings.

Tạo file **`LifecycleScenePlayModeTests.cs`** trong test assembly:

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class LifecycleScenePlayModeTests
{
    private Scene tempScene;

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (tempScene.IsValid() && tempScene.isLoaded)
        {
            AsyncOperation unload = SceneManager.UnloadSceneAsync(tempScene);
            if (unload != null)
                yield return unload;
        }
    }

    [UnityTest]
    public IEnumerator UnloadAdditiveScene_DestroysOwnedGameObject()
    {
        tempScene = SceneManager.CreateScene(
            "Lifecycle_" + Guid.NewGuid().ToString("N"));

        var root = new GameObject("TemporarySceneRoot");
        SceneManager.MoveGameObjectToScene(root, tempScene);
        var probe = root.AddComponent<LifecycleProbe>();
        IReadOnlyList<string> callbacks = probe.Callbacks;

        yield return null; // Object từng active; Start có cơ hội chạy.

        AsyncOperation unload = SceneManager.UnloadSceneAsync(tempScene);
        Assert.IsNotNull(unload);
        yield return unload;

        Assert.That(callbacks, Does.Contain("OnDestroy"));
    }
}
```

**Phân biệt với load scene của sản phẩm:** test trên chứng minh **đối tượng thuộc scene tạm bị hủy khi scene unload**. Nó chưa chứng minh scene `Level02` có trong build, Addressables load được dependency, Player spawn đúng hay UI/HUD không bị nhân đôi. Các kiểm thử ấy nên dùng **fixture scene được quản lý**, bản build có nội dung thật hoặc test double cho bước tải asset; nếu tạo scene tạm bằng code, nhớ luôn unload trong teardown.

### Tại sao `DontDestroyOnLoad` cần test riêng?

Object đã được `DontDestroyOnLoad` chuyển sang khu vực tồn tại qua scene transition; unload scene cũ **không nhất thiết hủy nó**. Nếu audio service hoặc save manager dùng cơ chế này, bài test cần xác định:

- Có đúng **một instance** sau khi chuyển qua lại các scene không?
- Instance có bị đăng ký event **hai lần** khi scene gameplay tạo component mới không?
- Teardown có dọn instance persistent để các test sau không nhìn thấy service còn sót không?

**Đừng dùng object persistent trong test demo** nếu chưa có phương án hủy và khôi phục trạng thái. `DontDestroyOnLoad` là một nguồn gây **test pollution** thường gặp.

## 9. Làm test độc lập và không chập chờn

Một test “lúc xanh lúc đỏ” thường không xuất phát từ `Assert` mà từ **môi trường không được kiểm soát**:

| Nguyên nhân | Ví dụ dễ gây flaky | Thay bằng |
| --- | --- | --- |
| Đếm đúng số frame | “Sau một giây phải có đúng 60 lần Update.” | Kiểm tra **ít nhất một lần** và trạng thái mục tiêu. |
| Script execution order của nhiều object | “Component A của object khác phải Awake trước B.” | Dependency rõ hoặc test thứ tự **trong cùng component**. |
| Global `Time.timeScale` | Test trước để `timeScale = 0` làm test FixedUpdate treo. | Lưu/khôi phục trong setup/teardown. |
| Static fields/events | Khi tắt Domain Reload, dữ liệu còn từ lần Play trước. | Reset static state có chủ đích, unsubscribe event. |
| Scene/prefab được để sẵn trong Editor | Test chạy khi đang mở scene khác và thất bại. | Tạo fixture trong test hoặc load scene rõ ràng, dọn sau. |
| `FindObjectOfType`/object ngoài fixture | Bắt nhầm singleton hoặc GameObject của test khác. | Giữ reference tới đối tượng do chính test tạo. |
| Wait vô hạn | Test chờ event mạng không bao giờ trả về. | Timeout có giới hạn và mô phỏng lỗi mạng. |
| Event log chỉ đọc Console | Lỗi/tín hiệu bị trộn với log khác. | Test observable state, event counter, mock/fake dependency. |

### Enter Play Mode Options và Domain Reload

Để tăng tốc Editor, một số project tắt **Domain Reload** hoặc **Scene Reload** khi Enter Play Mode. Khi đó **static fields, static events và một số trạng thái scene** có thể không được reset như khi khởi động player mới. Một Play Mode test phải có chính sách rõ:

- Reset static game state ở lifecycle phù hợp, ví dụ dùng `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` cho những biến có thể cần reset khi domain reload bị tắt; kiểm tra với phiên bản Unity đang dùng.
- Đăng ký event trong `OnEnable` và gỡ trong `OnDisable`, tránh handler giữ reference đến GameObject đã bị hủy.
- Nếu dùng global service, xác định test nào **sở hữu** nó và restore/destroy trong teardown.
- Chạy các test trong **hai cấu hình nhập Play Mode** có liên quan khi nhóm phát triển thực sự sử dụng cả hai; đừng mặc định các test editor phản ánh một app vừa cài mới trên thiết bị.

**Không lạm dụng Script Execution Order như thuốc chữa mọi test.** Khi có quan hệ phụ thuộc thật, thiết kế explicit initialization, injection hoặc lifecycle coordinator rõ ràng sẽ bền vững hơn việc yêu cầu hàng chục component đều dựa vào một thứ tự global ẩn trong Project Settings.

### Log mong đợi và log lỗi

Unity Test Framework có thể xem **error log ngoài dự kiến** là thất bại kiểm thử. Nếu bài test cố tình tạo cảnh báo hoặc lỗi để kiểm tra xử lý ngoại lệ, nên khai báo log mong đợi bằng `LogAssert.Expect` với loại log và nội dung phù hợp:

```csharp
// Trích trong test có cố ý gây warning:
LogAssert.Expect(LogType.Warning, "Dữ liệu chưa sẵn sàng.");
Debug.LogWarning("Dữ liệu chưa sẵn sàng.");
```

Đoạn trên chỉ là minh họa cơ chế kiểm tra warning, **không** nên thêm log giả vào test chỉ để nó pass. Nếu game log error bất ngờ, cần sửa nguyên nhân; việc bỏ qua mọi error log sẽ che lỗi thật.

## 10. Debug kết quả trong Test Runner, Editor và CI

Khi test thất bại, đi theo luồng ngắn thay vì lặp lại nhiều lần để chờ “may mắn pass”:

1. **Đọc tên test và assertion:** `AwakeAndEnable_BeforeStart_ThenUpdate` thất bại ở `StartCount = 0` hay ở thứ tự callback?
2. **Xem Unity Console:** compile error, `MissingReferenceException`, `NullReferenceException`, log từ test fixture hoặc lifecycle callback.
3. **Kiểm tra trạng thái test trước khi chờ:** GameObject `activeInHierarchy` có true không? Component `enabled`? `Time.timeScale` có bằng 0? Có object cùng tên do test khác để lại?
4. **Xem lúc thất bại:** điểm nào vừa gọi `Destroy`, `SetActive` hay thay scene? Có đang assert trước khi engine xử lý frame?
5. **Chạy lại riêng test rồi cả nhóm:** nếu chỉ thất bại khi chạy cả nhóm, thường nghi có state rò giữa các test.
6. **Thử trong player test/build phù hợp**, nhất là với timing/physics/input và nền tảng khác Editor; ghi rõ Unity version, test package, target và điều kiện tái hiện.

### Một checklist kết quả hữu ích

| Hạng mục báo cáo | Ví dụ giá trị |
| --- | --- |
| Loại test | `PlayMode / UnityTest`. |
| Phần hành vi | `OnEnable → coroutine → OnDisable` của cửa. |
| Điều kiện | GO active, component enabled, `Time.timeScale = 1`. |
| Kỳ vọng | Tắt trước frame kế tiếp ⇒ `OpenCount=0`. |
| Thực tế | Ví dụ `OpenCount=1` ⇒ còn công việc không bị hủy. |
| Cách tái hiện | Tạo cửa → disable ngay → yield 2 frame → Assert. |
| Cleanup | Hủy GameObject và chờ frame trong UnityTearDown. |

CI có thể gọi Unity Test Framework ở chế độ batch theo khả năng phiên bản Editor và runner (ví dụ **chọn testPlatform PlayMode, tạo testResults XML**). Tuy nhiên runner CLI, module build platform và giấy phép cần được cấu hình cho CI thật; **không suy ra “Editor xanh = Android/iOS xanh”**. Đây là bài viết kiến thức; chưa thực hiện biên dịch hoặc chạy Test Runner trong dự án.

## 11. Bài thực hành: kiểm thử một hệ cửa và vòng đời scene

**Bối cảnh:** bạn làm một scene Unity 2D hoặc 3D có một cửa tự mở khi vừa kích hoạt và phải hủy thao tác mở nếu cửa bị tắt. Bài tập cần chứng minh các callback lifecycle hoạt động theo điều kiện, không chỉ in log.

### Dữ kiện và phạm vi

| Dữ kiện | Giá trị |
| --- | --- |
| Runtime component quan sát | `LifecycleProbe`. |
| Runtime component gameplay | `FrameDelayedDoor`. |
| Unity test framework | NUnit + `[UnityTest]` trong Play Mode test assembly. |
| Thời gian chờ mở cửa | **Một lần `yield return null`**, không yêu cầu số mili giây cố định. |
| Trạng thái ban đầu của fixture | GameObject **active**, component **enabled**. |
| Điều kiện hủy | Tắt GameObject hoặc `MonoBehaviour.enabled` **trước frame tiếp theo**. |
| Điều kiện restart | Bật lại sau khi đã kiểm tra trạng thái tắt. |
| Cleanup | `Destroy` object test và `yield return null`; scene tạm phải được unload. |

Các ca dưới đây là **test độc lập**. Không cộng số callback của test cửa với test `LifecycleProbe`; mỗi test dùng một fixture và teardown riêng.

### Phần A — Test vòng đời cơ bản

1. Chuẩn bị Unity Test Framework và assembly theo mục 2. Tạo `LifecycleProbe.cs` trong runtime assembly, `LifecycleProbePlayModeTests.cs` trong test assembly.
2. Chạy test **`AwakeAndEnable_BeforeStart_ThenUpdate`**. Ghi `CountCallback("Awake")`, `CountCallback("OnEnable")` **ngay sau `AddComponent`**, rồi xem `Start` và Update sau vài frame.
3. Chạy test disable component: tắt `enabled`, chụp `UpdateCount` trước và sau hai lần `yield return null`; bật lại. Vì sao `Start` vẫn đúng một lần?
4. Thử `SetActive(false)` trên parent, quan sát `child.activeSelf` và `child.activeInHierarchy` có thể khác nhau. Bật lại parent và kiểm tra `OnEnable` tăng.
5. Chạy test `Destroy` và kiểm tra `OnDestroy` **sau khi Unity có cơ hội xử lý kết thúc frame**; không truy cập trực tiếp các API native của component đã hủy.

### Phần B — Test hành vi cửa

1. Thêm `FrameDelayedDoor` và ba test trong `DoorLifecyclePlayModeTests`.
2. **Ca bình thường:** tạo cửa active, xác nhận `IsOpen=false` ngay sau `AddComponent`; đợi hai lần `yield return null`, xác nhận `IsOpen=true` và `OpenCount=1`.
3. **Ca tắt GameObject:** tạo cửa rồi gọi `SetActive(false)` **ngay trong cùng lượt test**, chưa chờ frame. Chờ hai frame và xác nhận cửa không mở. Bật lại rồi chờ frame: chỉ mở một lần.
4. **Ca disable component:** tương tự nhưng dùng `door.enabled=false`. Nếu bỏ `StopCoroutine` ở `OnDisable`, test phải có khả năng phát hiện thao tác mở không được hủy.
5. Thử chỉ gọi `BeginOneFrameWork` của `LifecycleProbe` mà không đợi frame và giải thích vì sao assert `finished=true` ngay lập tức là sai.

### Phần C — Scene và thời gian

1. Chạy `LifecycleScenePlayModeTests` để tạo scene tạm, chuyển một root GameObject vào scene đó, unload và kiểm tra `OnDestroy`.
2. Kiểm tra bài test đã **unload scene tạm trong teardown** nếu test fail giữa chừng; không để scene test trở thành scene active của game khác.
3. Với `Time.timeScale = 0`, thử viết một Play Mode test độc lập để quan sát `Update` vẫn gọi nhưng `FixedUpdate` không tăng; **không đợi `WaitForFixedUpdate` sau khi pause**.
4. Thử đặt một component trong GameObject inactive, bật lại sau một frame; so callback nhận được với trường hợp `AddComponent` lên object đã active.
5. Chạy **từng test một** rồi chạy **toàn bộ nhóm**. Nếu kết quả khác nhau, điều tra global static state, scene tồn dư, timeScale hoặc event subscriptions.

### Bảng đối chiếu

| Ca thử độc lập | Kết quả mong đợi |
| --- | --- |
| Vừa `AddComponent<LifecycleProbe>` lên GO active | `Awake=1`, `OnEnable=1`, `Start=0` **trước khi nhường frame**. |
| Sau đủ frame để bắt đầu update | `Start=1`, `UpdateCount >= 1`, `LateUpdateCount >= 1`. |
| Disable component trong khi active | `OnDisable` tăng, `UpdateCount` không tăng khi bị tắt. |
| Bật lại component từng chạy `Start` | `OnEnable` tăng, `Start` **vẫn 1**. |
| Parent inactive khi child tự active | `child.activeInHierarchy=false`, child không chạy Update. |
| `Object.Destroy` GO từng active, sau khi xử lý frame | Lịch sử callback có `OnDisable`, `OnDestroy`. |
| Đợi hai lần `WaitForFixedUpdate` ở timeScale 1 | `FixedUpdateCount >= 1`; **không** áp `FixedUpdateCount = UpdateCount`. |
| Tạo cửa active, chờ frame | `IsOpen=true`, `OpenCount=1`. |
| Tắt cửa trước frame tiếp theo | `IsOpen=false`, `OpenCount=0`. |
| Bật lại sau ca tắt, chờ frame | `IsOpen=true`, `OpenCount=1` cho vòng bật lại. |
| Unload scene tạm chứa GO đã active | Lịch sử managed nhận `OnDestroy`. |

**Không diễn giải số lần callback quá đà:** hai lần `yield return null` trong các test chỉ để bảo đảm engine đã có cơ hội chạy, không phải hợp đồng rằng `UpdateCount` luôn đúng bằng 2 hoặc physics luôn tick hai lần. Nếu có nền tảng chạy chậm, điều cần giữ là **đúng hành vi cuối và cleanup**, không phải FPS.

## 12. Lỗi thường gặp và cách gỡ

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Test không xuất hiện trong Test Runner | Sai assembly type, reference hoặc compiler error. | Kiểm tra package, `.asmdef`, test assemblies và Console. |
| `Awake`/`OnEnable` chưa chạy khi test đọc | GameObject inactive hoặc script disabled trước activation. | Xác định `activeSelf`, `activeInHierarchy`, `enabled`. |
| `Start` vẫn bằng 0 | Assert quá sớm, object chưa được enabled/active. | `yield return null` và kiểm tra điều kiện lifecycle. |
| Test FixedUpdate treo | `timeScale=0`, thiếu cleanup từ test trước. | Khôi phục timeScale; không chờ physics trong pause. |
| Test pass một mình nhưng fail khi chạy cùng nhóm | Còn object, scene, static event hoặc singleton. | Cô lập fixture, teardown và reset global state. |
| Test Destroy không thấy `OnDestroy` ngay | `Destroy` bị trì hoãn đến pha xử lý của engine. | Chờ frame; giữ danh sách log trước khi hủy. |
| Bật component rồi coroutine tự chạy tiếp bất ngờ | Không dừng coroutine khi disable **riêng component**. | Chủ động `StopCoroutine` trong OnDisable khi nghiệp vụ yêu cầu. |
| `SetActive(false)` cha nhưng child `activeSelf=true` | `activeSelf` chỉ phản ánh cờ tự thân, không xét hierarchy. | Kiểm tra `activeInHierarchy`. |
| Nhiều test tranh thứ tự callback | Giả định lifecycle của GameObject khác nhau luôn theo một thứ tự. | Kiểm tra contract cục bộ; làm dependency explicit. |
| Test dùng scene `Level01` thất bại trên CI | Scene không có trong build/test setup, sai tên hoặc Addressables chưa build. | Dùng fixture scene rõ ràng; kiểm tra build/test configuration. |
| Test chờ mãi một service `IsReady` | Sự kiện lỗi không bao giờ đến, không có timeout. | Dùng giới hạn và fake service; test đường lỗi. |
| Log error không mong đợi làm test đỏ | Game code hoặc fixture phát `Debug.LogError`. | Sửa nguyên nhân hoặc khai báo `LogAssert.Expect` cho lỗi **cố ý**. |
| Bản Editor chạy nhưng mobile khác | Timing, physics/input, OS lifecycle hoặc thiết bị ảnh hưởng. | Chạy thử trên target player và lưu cấu hình tái hiện. |

## 13. Câu hỏi tự kiểm tra

1. Vì sao gọi `GameObject.AddComponent` rồi dùng `[Test]` thông thường chưa đủ để kiểm tra coroutine hoàn tất sau frame?
2. Điểm khác nhau giữa `[Test]`, `[UnityTest]`, `[TearDown]` và `[UnityTearDown]`?
3. Trên một component active, vì sao `Awake`, `OnEnable`, `Start` và `Update` không nên coi là các callback tùy ý cùng lúc?
4. Khi tắt component rồi bật lại, callback nào lặp và callback nào chỉ chạy một lần?
5. Vì sao `SetActive(false)` của cha khác với `child.activeSelf=false`?
6. `Destroy` và `DestroyImmediate` khác nhau thế nào trong bài test runtime?
7. Vì sao không nên assert `FixedUpdateCount == UpdateCount`?
8. Một test dùng `WaitForFixedUpdate` có nguy cơ gì khi `Time.timeScale = 0`?
9. `FrameDelayedDoor.OnDisable` gọi `StopCoroutine` để bảo vệ điều kiện gameplay nào?
10. Vì sao đọc `Callbacks` đã giữ trước Destroy đáng tin hơn việc truy API native trên component đã hủy?
11. Vì sao một test load/unload scene phải dọn cả scene, không chỉ một GameObject?
12. Khi Domain Reload bị tắt, static event chưa reset có thể làm test sai thế nào?
13. Play Mode test có thay thế hoàn toàn kiểm thử `OnApplicationPause` trên thiết bị thật không?

**Đáp án định hướng:** (1) Phải để Unity chạy frame với `IEnumerator`/yield. (2) Đồng bộ, coroutine, teardown đồng bộ, teardown coroutine. (3) Có điều kiện và trình tự theo lifecycle; `Start` trước Update đầu tiên. (4) `OnEnable` lặp; `Awake`/`Start` một lần trên instance thông thường. (5) `activeInHierarchy` chịu ảnh hưởng cha. (6) `Destroy` được engine xử lý theo vòng đời runtime; `DestroyImmediate` là cơ chế hủy ngay không phù hợp bài test này. (7) Physics tick không cố định theo frame render. (8) Có thể chờ vô hạn khi physics không tiến. (9) Không mở cửa sau khi bị tắt. (10) Managed list còn sống để test quan sát callback. (11) Scene có thêm object và global state. (12) Handler cũ còn đăng ký, event bị nhận nhiều lần. (13) Không; OS callback cần test nền tảng thật.

## Kết luận

**Play Mode test** giúp kiểm chứng hành vi do **player loop và vòng đời GameObject/MonoBehaviour** quyết định: tạo object, gọi `Awake`/`OnEnable`, chạy `Start`/`Update`, chờ coroutine/physics, tắt/bật, hủy hoặc unload scene. Viết test đáng tin bắt đầu từ việc **tạo fixture rõ ràng**, dùng `[UnityTest]` để chờ đúng điều kiện, assert **trạng thái quan sát được** thay vì số frame cứng, rồi dọn object, scene và global state bằng teardown. Tách logic thuần sang Edit Mode test, giữ Play Mode cho tích hợp Unity và dành kiểm thử trên player build cho hệ điều hành, phần cứng cùng đường phát hành thực tế. Khi đó lỗi vòng đời được phát hiện sớm, kết quả kiểm thử có thể lặp lại và việc mở rộng scene/prefab/C# của game bền vững hơn.




