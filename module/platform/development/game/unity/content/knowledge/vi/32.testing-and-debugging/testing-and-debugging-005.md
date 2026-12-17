# Tổ chức fixture, scene kiểm thử và dọn trạng thái sau mỗi test

Một bài kiểm thử Unity có thể **PASS khi chạy riêng nhưng FAIL khi chạy cả bộ**. Chẳng hạn, test A đặt `Time.timeScale = 0` rồi quên khôi phục; test B đợi `WaitForSeconds` mãi không xong. Một test khác tạo enemy, đăng ký static event hoặc giữ một Scene tải Additive, khiến test tiếp theo tìm thấy hai Player và phát hiện lỗi sai. Đây là vấn đề **cô lập môi trường và dọn trạng thái**, không nhất thiết là bug trong chức năng đang kiểm.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ xây một **test fixture** cho hệ HP đơn giản, viết cả **Edit Mode** và **Play Mode tests**, nạp **Scene mẫu Additive** rồi dọn sạch trạng thái sau mỗi test, kể cả khi assertion thất bại trong luồng test thông thường.

**Nguyên tắc trọng tâm:** mỗi test phải có **đầu vào đã biết**, **một nguồn dữ liệu kiểm chứng được** và **trách nhiệm cleanup rõ ràng**. Test sau không được phải biết test trước đã chạy hay chưa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích fixture và nguyên tắc **Arrange → Act → Assert → Cleanup**.
- Phân biệt `[Test]`, `[UnityTest]`, `[SetUp]`, `[TearDown]`, `[UnitySetUp]` và `[UnityTearDown]`.
- Tổ chức thư mục và **Test Assembly Definition** để code kiểm thử không rơi vào runtime build.
- Tạo Scene kiểm thử nhỏ, cố định dependency và nạp bằng `LoadSceneMode.Additive`.
- Tìm component **bên trong đúng Scene fixture**, không tìm nhầm object từ Scene khác.
- Dọn GameObject, Collider/Rigidbody, subscriptions, coroutine, Input Actions và tài nguyên được tạo riêng cho test.
- Chụp và khôi phục trạng thái toàn cục như `Time.timeScale`, `Physics2D.gravity` và `UnityEngine.Random.state`.
- Thiết kế test không lệ thuộc thứ tự, không dùng `WaitForSeconds` khi clock có thể bị pause.
- Kiểm log lỗi dự kiến bằng `LogAssert.Expect` và phân biệt “test logic” với kiểm thử build/thiết bị.
- Chẩn đoán flaky test do frame timing, Scene lifecycle, domain reload và state leak.

## 2. Fixture là gì? Vì sao cần teardown?

**Fixture** là tập điều kiện phục vụ một hoặc nhiều test: dữ liệu đầu vào, object đang tồn tại, Scene, service giả, thiết lập Physics, subscriptions, đồng hồ và đối tượng cần dọn. NUnit cũng gọi một lớp chứa các test là *test fixture*. Trong Unity, fixture có thể là **lớp C# thuần**, **GameObject được tạo khi chạy**, hoặc **Scene .unity** được chuẩn bị sẵn.

```mermaid
flowchart LR
    F["SetUp / UnitySetUp<br/>tạo trạng thái đầu"]
    A["Arrange<br/>cấu hình dữ liệu"]
    B["Act<br/>gọi hành vi cần thử"]
    C["Assert<br/>kiểm kết quả"]
    D["TearDown / UnityTearDown<br/>hủy và khôi phục"]
    F --> A --> B --> C --> D
    D -.->|"không để state leak"| F
```

| Loại phụ thuộc | Arrange / SetUp | Cleanup / TearDown |
| --- | --- | --- |
| C# object thuần | Tạo instance mới, seed dữ liệu xác định. | Bỏ tham chiếu, unsubscribe/Dispose nếu có. |
| GameObject, Component | Tạo hoặc load từ Scene test. | `Destroy` ở Play Mode, `DestroyImmediate` cho object *được tạo riêng* trong Edit Mode khi phù hợp. |
| Scene fixture | Load Additive, chọn đúng Scene. | Trả Active Scene, `UnloadSceneAsync` và chờ hoàn tất. |
| Static event / singleton | Đăng ký listener và cấu hình test. | Unsubscribe, reset state qua API có chủ đích, tránh phá state của test runner. |
| Đồng hồ / Physics settings | Lưu giá trị cũ trước khi thay. | Khôi phục đúng giá trị cũ, không luôn hardcode mặc định. |
| Asset/tài nguyên | Tạo clone, cấp phát handle hoặc tải asset. | Destroy clone, `Release`/Dispose đúng hợp đồng sở hữu. |
| Input / UI | Tạo EventSystem/test device, enable action. | Disable/Dispose action/device, hủy event subscription và đối tượng sở hữu. |

**Phạm vi ownership quyết định cleanup.** Nếu test chỉ **mượn** một Asset chung, nó không được xóa Asset đó. Nếu test **tạo** GameObject hoặc mở handle Addressables, nó phải chịu trách nhiệm dọn đúng object/handle. Không dùng một lệnh “xóa mọi GameObject trong Scene” để che việc không biết test đã tạo gì.

### 2.1. Bất biến quan trọng

1. **Test có thể chạy riêng** và vẫn tự tạo đủ prerequisite.
2. **Thứ tự test không quan trọng**; không cần `[Order]` chỉ để “test đăng nhập chạy trước test gameplay”.
3. Cleanup chạy theo hợp đồng kể cả khi assertion lỗi trong vòng đời runner bình thường; **không thể bảo đảm** nếu Editor bị crash, tiến trình bị kill hoặc runner bị ngắt cưỡng bức.
4. Không được rò Scene, static callback, Input Action hay async task sang test sau.
5. Nếu test thay đổi cấu hình global, phải **snapshot trước khi đổi** và khôi phục **giá trị đã snapshot**.
6. Test có thể kiểm thứ cần kiểm mà **không sửa Asset/Prefab/Scene sản phẩm** ngoài chủ đích.

## 3. Chọn Edit Mode hay Play Mode?

| Tiêu chí | Edit Mode test | Play Mode test |
| --- | --- | --- |
| Mục tiêu chính | Thuật toán, validate dữ liệu, logic thuần C#, serialization; một số Editor API. | Vòng đời MonoBehaviour, Scene, physics, coroutine, frame, animation, input runtime. |
| Test method thường | `[Test]` trả `void`. | `[UnityTest]` trả `IEnumerator` khi cần chờ frame/async; `[Test]` vẫn có thể dùng với logic đồng bộ. |
| Fixture setup | `[SetUp]`, `[TearDown]`. | `[UnitySetUp]`, `[UnityTearDown]` nếu cần `yield`; hoặc NUnit setup/teardown khi không cần chờ. |
| Scene runtime | Không dùng `SceneManager.LoadSceneAsync` như Play Mode. | Có thể nạp Scene Additive hoặc tạo Scene runtime. |
| Dọn object | `DestroyImmediate` với đối tượng test tự tạo khi thích hợp. | `Destroy` được xử lý theo frame; có thể chờ một frame hoặc unload Scene. |
| Cần thiết bị thật? | Không thay thế kiểm build. | Vẫn cần Player/build test với tính năng đặc thù nền tảng. |

**Bắt đầu bằng Edit Mode cho logic có thể tách khỏi Unity lifecycle.** Chỉ chuyển lên Play Mode khi thật sự cần Component, Scene, Physics2D/3D, Animation hoặc nhiều frame. Điều này thường làm bộ test nhanh và dễ xác định nguyên nhân lỗi hơn.

### 3.1. Ý nghĩa các attribute

| Attribute | Thời điểm | Kết quả/trả về |
| --- | --- | --- |
| `[Test]` | Một test đồng bộ. | `void`, NUnit assertions. |
| `[UnityTest]` | Test cần chờ frame hoặc yield instruction. | `IEnumerator`; chạy theo Unity Test Framework. |
| `[SetUp]` / `[TearDown]` | Trước / sau **mỗi test**. | Method NUnit đồng bộ. |
| `[UnitySetUp]` / `[UnityTearDown]` | Trước / sau **mỗi test**, có thể chờ Unity operations. | `IEnumerator`. |
| `[OneTimeSetUp]` / `[OneTimeTearDown]` | Đầu / cuối vòng đời fixture hoặc phạm vi NUnit tương ứng. | Dành cho phần dùng chung có lifetime dài, **không thay** reset từng test. |
| `[UnityOneTimeSetUp]` / `[UnityOneTimeTearDown]` | Tương tự nhưng có thể yield, khi framework/version hỗ trợ. | Có ích cho tài nguyên nặng dùng chung, phải tránh state chéo test. |

**Cẩn thận:** `[OneTimeTearDown]` chỉ chạy cuối fixture. Nếu mỗi test đổi HP, position hoặc thời gian nhưng chỉ reset ở cuối, test giữa vẫn bị nhiễm trạng thái. Nên coi **per-test setup/teardown** là mặc định; chỉ chia sẻ tài nguyên đắt tiền khi có chiến lược reset đáng tin cậy.

## 4. Tổ chức thư mục, assembly và Scene kiểm thử

Ví dụ cấu trúc dự án:

```text
Assets/
├── Scripts/
│   └── Gameplay/
│       └── HealthFixtureTarget.cs         (runtime)
└── Tests/
    ├── EditMode/
    │   ├── Gameplay.EditModeTests.asmdef
    │   └── HealthStateEditModeTests.cs
    ├── PlayMode/
    │   ├── Gameplay.PlayModeTests.asmdef
    │   └── HealthScenePlayModeTests.cs
    └── Scenes/
        └── HealthFixture.unity            (Scene chỉ dành cho test)
```

**Thiết lập:**

1. Mở **Window > General > Test Runner** hoặc mục Test Runner tương ứng phiên bản; kiểm package **Test Framework** trong Package Manager.
2. Dùng **Create Test Assembly Folder** hoặc tạo `.asmdef` đúng kiểu **Test Assemblies** cho Edit Mode và Play Mode.
3. Nếu runtime code ở assembly riêng, thêm **Assembly Definition References** từ test assembly → runtime assembly. **Runtime không tham chiếu ngược tới test assembly**.
4. Các namespace `NUnit.Framework`, `UnityEngine.TestTools` chỉ ở code test, không đưa nhầm vào Player runtime scripts.
5. Tạo Scene test có tên **duy nhất** `HealthFixture.unity`. Để `SceneManager.LoadSceneAsync` tìm thấy, thêm nó vào **Scenes In Build / Build Profiles Scene List** phù hợp phiên bản Editor và cấu hình test.
6. **Không vô tình phát hành Scene test trong production build**; dùng Build Profile/test configuration hoặc loại bỏ Scene test khỏi Scene List của bản release, nhưng giữ nó trong cấu hình chạy Play Mode tests.

### 4.1. Fixture Scene nhỏ nhất có thể

Mở `Assets/Tests/Scenes/HealthFixture.unity`, chỉ tạo:

```text
HealthFixture (Scene)
└── FixtureRoot
    └── HealthTarget
        └── HealthFixtureTarget (Component)
```

Đặt `HealthTarget` **active**, cấu hình `Max Health = 100`. Không thêm Camera, AudioListener, enemy spawner, EventSystem hoặc singleton nếu test HP không cần chúng. Mỗi dependency thêm vào Scene có thể mở rộng số side effect và làm test khó cô lập.

Khi test Physics 2D, tạo **Scene fixture riêng** có Rigidbody2D/Collider2D và đúng layer; đừng biến fixture HP nhỏ thành “Scene mẫu cho mọi thứ”. Khi cần kiểm scene content đầy đủ, dùng Scene integration test lớn hơn, nhưng đặt kỳ vọng tốc độ/độ ổn định khác test logic.

### 4.2. Asset fixture hay object dựng bằng code?

- **Scene Asset**: phù hợp kiểm prefab wiring, serialized fields, collider, reference trong Inspector và hành vi load Scene; cần được giữ cùng source control.
- **Tạo GameObject trong Play Mode setup**: phù hợp logic component nhỏ, dễ đặt biến thể; tạo xong cần đảm bảo object thuộc đúng Scene test.
- **`SceneManager.CreateScene` runtime**: phù hợp tạo Scene cô lập không phụ thuộc asset, nhưng không kiểm được serialized wiring của Scene thật.
- **Pure data fixture**: phù hợp code domain (inventory, damage calculation, quest rules); nhanh và ít rủi ro side effect.

Đừng chọn Scene Asset chỉ vì “test nào cũng nên có Scene”. Cần phân biệt test **logic** với test **tích hợp Unity Scene**.

## 5. Runtime code mẫu để kiểm thử

Tạo `Assets/Scripts/Gameplay/HealthFixtureTarget.cs`. Trong một file có **class dữ liệu C# thuần** và một MonoBehaviour tối giản:

```csharp
using System;
using UnityEngine;

public sealed class HealthState
{
    public int CurrentHp { get; private set; }
    public event Action<int> HealthChanged;

    public HealthState(int initialHp)
    {
        CurrentHp = Math.Max(0, initialHp);
    }

    public void TakeDamage(int damage)
    {
        if (damage <= 0 || CurrentHp <= 0)
            return;

        int remaining = Math.Max(0, CurrentHp - damage);
        if (remaining == CurrentHp)
            return;

        CurrentHp = remaining;
        HealthChanged?.Invoke(CurrentHp);
    }
}

public sealed class HealthFixtureTarget : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public HealthState State { get; private set; }

    private void Awake()
    {
        // Mỗi instance của Component có state riêng.
        State = new HealthState(maxHealth);
    }
}
```

**Vì sao tách hai lớp?** `HealthState` không cần Scene, frame hoặc MonoBehaviour, nên kiểm được bằng Edit Mode. `HealthFixtureTarget` kiểm việc Component nhận dữ liệu serialize trong Scene và khởi tạo đúng lúc `Awake`. Nếu test này thất bại khi chạy Scene, ta biết cần tìm ở **wiring/lifecycle**, không nhất thiết ở công thức trừ HP.

**Không cần static singleton cho ví dụ này.** Đây là lựa chọn có chủ đích: các test không bị phụ thuộc vào object đã tồn tại từ Scene trước.

## 6. Code 1 — Edit Mode fixture dùng `SetUp`/`TearDown`

Tạo `Assets/Tests/EditMode/HealthStateEditModeTests.cs`:

```csharp
using System;
using NUnit.Framework;

[TestFixture]
public sealed class HealthStateEditModeTests
{
    private HealthState subject;
    private Action<int> listener;
    private int eventCount;

    [SetUp]
    public void BeforeEach()
    {
        subject = new HealthState(100);
        eventCount = 0;
        listener = hp => eventCount++;
        subject.HealthChanged += listener;
    }

    [TearDown]
    public void AfterEach()
    {
        if (subject != null && listener != null)
            subject.HealthChanged -= listener;

        listener = null;
        subject = null;
    }

    [Test]
    public void Damage_DecreasesHealth_AndNotifiesOnce()
    {
        subject.TakeDamage(25);
        Assert.That(subject.CurrentHp, Is.EqualTo(75));
        Assert.That(eventCount, Is.EqualTo(1));
    }

    [Test]
    public void NegativeOrZeroDamage_DoesNotNotify()
    {
        subject.TakeDamage(0);
        subject.TakeDamage(-50);
        Assert.That(subject.CurrentHp, Is.EqualTo(100));
        Assert.That(eventCount, Is.Zero);
    }

    [Test]
    public void Damage_NeverDropsBelowZero()
    {
        subject.TakeDamage(1000);
        Assert.That(subject.CurrentHp, Is.Zero);

        subject.TakeDamage(1);
        Assert.That(eventCount, Is.EqualTo(1));
    }
}
```

**Mỗi test được nhận một `HealthState(100)` mới.** Test thứ hai không bị ảnh hưởng bởi HP còn 75 sau test thứ nhất; event listener cũng được hủy đăng ký trong `TearDown`. Ở đây object C# thuần không cần `Object.Destroy` hay Scene.

**Đừng xem `subject = null` là đủ nếu object vẫn được giữ bởi static event hoặc service singleton.** Với event thông thường ở subject này, listener do subject sở hữu; test vẫn unsubscribe để thể hiện quy tắc symmetry. Nếu test đăng ký **vào static publisher** như `GlobalGameEvents.OnDamage += handler`, phải unsubscribe trên **publisher đó**, nếu không publisher có thể giữ handler và test object sống qua nhiều lượt.

## 7. Code 2 — Play Mode fixture: load Scene Additive, tìm đúng object

Tạo `Assets/Tests/PlayMode/HealthScenePlayModeTests.cs` trong test assembly Play Mode:

```csharp
using System;
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

[TestFixture]
public sealed class HealthScenePlayModeTests
{
    private const string FixtureSceneName = "HealthFixture";

    private Scene previousActiveScene;
    private Scene fixtureScene;
    private HealthFixtureTarget target;

    private float previousTimeScale;
    private Vector2 previousGravity2D;
    private UnityEngine.Random.State previousRandomState;
    private bool capturedGlobals;

    [UnitySetUp]
    public IEnumerator BeforeEach()
    {
        // Snapshot trước khi thay bất kỳ giá trị global nào.
        previousActiveScene = SceneManager.GetActiveScene();
        previousTimeScale = Time.timeScale;
        previousGravity2D = Physics2D.gravity;
        previousRandomState = UnityEngine.Random.state;
        capturedGlobals = true;

        Time.timeScale = 1f;
        Physics2D.gravity = Vector2.zero;

        // Scene phải có trong Scene List của test configuration.
        AsyncOperation loading = SceneManager.LoadSceneAsync(
            FixtureSceneName, LoadSceneMode.Additive);

        Assert.IsNotNull(
            loading, "Không thể bắt đầu load HealthFixture.");
        yield return loading;

        fixtureScene = SceneManager.GetSceneByName(
            FixtureSceneName);

        Assert.IsTrue(fixtureScene.IsValid());
        Assert.IsTrue(fixtureScene.isLoaded);
        Assert.IsTrue(SceneManager.SetActiveScene(fixtureScene));

        target = FindInScene<HealthFixtureTarget>(fixtureScene);
        Assert.IsNotNull(
            target, "HealthFixture thiếu HealthFixtureTarget.");
        Assert.IsNotNull(target.State);
    }

    private static T FindInScene<T>(Scene scene)
        where T : Component
    {
        foreach (GameObject root in scene.GetRootGameObjects())
        {
            T found = root.GetComponentInChildren<T>(true);
            if (found != null)
                return found;
        }

        return null;
    }

    [UnityTest]
    public IEnumerator Damage_InScene_StartsFromFreshState()
    {
        Assert.That(target.State.CurrentHp, Is.EqualTo(100));

        int notifications = 0;
        Action<int> onChanged = hp => notifications++;
        target.State.HealthChanged += onChanged;

        try
        {
            target.State.TakeDamage(30);
            yield return null;

            Assert.That(target.State.CurrentHp, Is.EqualTo(70));
            Assert.That(notifications, Is.EqualTo(1));
        }
        finally
        {
            target.State.HealthChanged -= onChanged;
        }
    }

    [UnityTest]
    public IEnumerator Teardown_RestoresGlobalState_AfterTest()
    {
        Assert.That(target.State.CurrentHp, Is.EqualTo(100));

        // Cố ý thay globals để kiểm vòng đời fixture.
        Time.timeScale = 0f;
        Physics2D.gravity = new Vector2(0f, -2f);
        UnityEngine.Random.Range(0, 100);

        target.State.TakeDamage(999);
        yield return null; // Vẫn chạy dù timeScale = 0.

        Assert.That(target.State.CurrentHp, Is.Zero);
        // UnityTearDown ở dưới có trách nhiệm khôi phục.
    }

    [UnityTearDown]
    public IEnumerator AfterEach()
    {
        // Restore ngay cả nếu test trước vừa pause thời gian.
        if (capturedGlobals)
        {
            Time.timeScale = previousTimeScale;
            Physics2D.gravity = previousGravity2D;
            UnityEngine.Random.state = previousRandomState;
        }

        // Không unload Scene đang active.
        if (previousActiveScene.IsValid() &&
            previousActiveScene.isLoaded)
        {
            SceneManager.SetActiveScene(previousActiveScene);
        }

        if (fixtureScene.IsValid() && fixtureScene.isLoaded)
        {
            AsyncOperation unloading =
                SceneManager.UnloadSceneAsync(fixtureScene);

            if (unloading != null)
                yield return unloading;
        }

        // Bỏ tham chiếu test để dễ phát hiện rò rỉ.
        target = null;
        fixtureScene = default(Scene);
        previousActiveScene = default(Scene);
        capturedGlobals = false;
    }
}
```

### 7.1. Tại sao dùng Additive?

`LoadSceneMode.Additive` nạp `HealthFixture` mà **không thay thế tất cả Scene đang mở** của Test Runner. Fixture nhớ `previousActiveScene` rồi đặt fixture làm Active Scene để GameObject mới (nếu test tạo bằng `new GameObject`) thuộc Scene test. Trước khi unload, fixture **khôi phục Active Scene cũ**.

Không dùng `LoadSceneMode.Single` tùy tiện trong setup: nó có thể unload Scene chứa runner/context khác và làm bộ test phụ thuộc vào cách Unity đang khởi chạy tests. Nếu Scene có **trùng tên**, `GetSceneByName` có thể chọn nhầm; vì vậy đặt tên test scene **duy nhất** hoặc dùng API nhận dạng Scene theo path/handle phù hợp.

**`UnloadSceneAsync` hủy GameObject thuộc Scene đó**, không tự giải phóng mọi asset đã nạp và **không tự reset static fields, event handlers hoặc global settings**. Hãy đọc tiếp mục 8–9.

### 7.2. Vì sao khôi phục thời gian, trọng lực và Random?

- `Time.timeScale` là giá trị global. Nếu một test pause game mà quên restore, coroutine dùng `WaitForSeconds` của test khác có thể không hoàn tất.
- `Physics2D.gravity` ảnh hưởng mọi Rigidbody2D của các Scene đang chạy trong Physics world phù hợp; test A không được tự ý đổi hành vi test B.
- `UnityEngine.Random.state` quyết định chuỗi random Unity. Seed có thể cần cố định để tái hiện ca lỗi; sau test phải trả trạng thái ban đầu. **`System.Random` là generator riêng**, không bị ảnh hưởng bởi `UnityEngine.Random.state`.

**Không cứng hóa teardown thành `Time.timeScale = 1`.** Test Runner hoặc một fixture bao ngoài có thể có cấu hình khác; khôi phục **giá trị đã ghi trước test** là an toàn hơn.

### 7.3. Một giới hạn cần hiểu về lỗi setup

Nếu `LoadSceneAsync` ném lỗi hoặc assertion thất bại **trước khi lưu được handle Scene**, teardown thông thường chỉ có thể dọn những thứ nó còn nhận dạng được. Vì vậy:

1. Snapshot trạng thái global **đầu tiên**.
2. Lưu Scene handle/owner ngay khi load xong.
3. Tránh nhiều thao tác có side effect trước khi setup có thể cleanup.
4. Với fixture phức tạp, có thể viết **scope object** theo dõi mọi tài nguyên tạo ra để dọn ngay cả khi setup dừng giữa chừng.

**Không khẳng định cleanup chắc chắn chạy sau crash hoặc Editor bị kill.** Test suite vẫn cần cơ chế vệ sinh ngoài quy trình nếu chạy CI bị ngắt bất thường.

## 8. Dọn đúng vòng đời Unity Object và Scene

### 8.1. `Destroy` khác `DestroyImmediate`

| Trường hợp | Lựa chọn | Điều cần chờ/kiểm |
| --- | --- | --- |
| GameObject được tạo trong **Play Mode** | `UnityEngine.Object.Destroy(go)`. | Việc hủy thường hoàn tất cuối frame; `yield return null` nếu cần assert object đã biến mất. |
| GameObject tạo trong **Edit Mode** chỉ để test | `UnityEngine.Object.DestroyImmediate(go)` khi thích hợp. | Không sử dụng trên asset/project object không thuộc test. |
| Scene riêng đã load Additive | `SceneManager.UnloadSceneAsync(scene)`. | `yield return operation`; restore Active Scene trước. |
| ScriptableObject clone trong test | `CreateInstance` hoặc `Instantiate`; destroy clone đúng context. | Không thay hoặc xóa ScriptableObject Asset gốc. |
| Runtime asset handle | `Addressables.Release(handle)` nếu test acquire handle. | Chỉ release **handle thuộc test**, không release của manager khác. |

Ví dụ với object được tạo riêng trong Play Mode:

```csharp
GameObject temporary = new GameObject("TemporaryCollider");
temporary.AddComponent<BoxCollider2D>();

// ... assertions sử dụng temporary ...

UnityEngine.Object.Destroy(temporary);
yield return null; // Cho Unity hoàn tất deferred destruction.
Assert.IsTrue(temporary == null);
```

**Không dùng `DestroyImmediate` trong Play Mode như cách giải quyết mọi race cleanup**. Nó hủy ngay và có thể gây vấn đề với callback/physics/serialization. Với test asset ở Edit Mode, chỉ xóa những object/asset **test thật sự sở hữu**, không xóa Scene/Prefab đang được nhóm phát triển sử dụng.

### 8.2. Dùng Scene owner để dọn theo nhóm

Nếu tất cả GameObject do test tạo đều nằm trong `fixtureScene`, việc unload Scene là một ranh giới dọn rõ ràng. Nhưng lưu ý:

- `DontDestroyOnLoad(go)` có thể **chuyển object ra Scene đặc biệt**, khiến unload fixture không hủy nó.
- Object tạo trong Active Scene khác sẽ không tự được hủy bởi unload fixture.
- Một Coroutine chạy trên object manager ở Scene khác có thể tiếp tục tham chiếu tới object fixture đã unload.
- ScriptableObject Asset, static cache và AudioMixer/global settings có thể tồn tại sau unload.
- Một callback bất đồng bộ có thể hoàn tất **sau** khi fixture bị hủy và tạo object mới trong Scene khác.

Vì vậy, **Scene unload là một lớp cleanup, không phải toàn bộ cleanup**.

## 9. Sổ kiểm cleanup: ngoài GameObject còn những gì?

| Nhóm state/tài nguyên | Leak điển hình | Hành động teardown |
| --- | --- | --- |
| **Static event / delegate** | Listener cũ được gọi 2 lần ở test sau. | `-= handler` trên publisher tương ứng; dùng named handler để remove đúng. |
| **Singleton / static cache** | `Instance` trỏ tới object đã destroy hoặc state từ test trước. | API `ResetForTests` có kiểm soát hoặc thiết kế injected dependencies; không xóa singleton global tùy tiện. |
| **Time / Physics / Random** | TimeScale 0, gravity đổi, seed random lệch. | Chụp trước → khôi phục đúng snapshot. |
| **InputAction** | Action còn enabled, callback performed nhận event của test sau. | `Disable()`, `-=` callback, `Dispose()` nếu test tạo và sở hữu action. |
| **EventSystem/UI** | Hai EventSystem, focus trỏ vào Selectable ẩn. | Hủy EventSystem thuộc fixture; clear selected nếu test đã đổi shared system. |
| **Coroutine / UniTask / Task** | Callback muộn sau unload. | Cancel bằng token/owner API, chờ hoàn tất theo khả năng; không chỉ xóa tham chiếu. |
| **Tween/animation** | Tween tiếp tục đổi Transform/UI test sau. | Kill/cancel tween do test sở hữu. |
| **Addressables** | Acquire 3 lần nhưng release 2 lần. | Theo dõi từng handle/instance và release đúng số lần/sở hữu. |
| **RenderTexture/Texture/Material runtime** | Temporary GPU resource còn sống. | `Release`/`Destroy` hoặc `Dispose` tùy API; không hủy shared asset. |
| **Temporary file/PlayerPrefs** | Dữ liệu lưu từ test trước làm test sau PASS/FAIL sai. | Dùng prefix/test directory riêng, xóa đúng key/file đã tạo, không `DeleteAll`. |
| **QualitySettings/Screen/Audio** | Thử đồ họa/âm lượng rồi không restore. | Snapshot property đã thay; khôi phục theo API/version hỗ trợ. |
| **Editor-only AssetDatabase mutation** | Prefab/ScriptableObject Asset đã bị test đổi ngoài ý muốn. | Clone trước khi chỉnh; xóa test asset có prefix riêng; hoàn tác đúng phạm vi. |

### 9.1. Thứ tự cleanup hợp lý

Với một fixture tích hợp Scene:

1. **Ngăn thêm sự kiện mới**: khóa input/gameplay entry points, cancel task và unsubscribe callback do test đăng ký.
2. **Ngừng/giải phóng owner**: stop coroutine/tween/service do test tạo; release asset handle và object không nằm trong fixture Scene.
3. **Khôi phục Scene active** để không trỏ vào Scene sắp unload.
4. **Unload fixture Scene** và yield cho hoàn tất.
5. **Khôi phục global settings** và kiểm không còn state thuộc test; trong ví dụ trên Time/Physics được restore trước unload để tránh physics chạy tiếp khi pause.
6. Bỏ các tham chiếu C# còn giữ object đã destroy, chuẩn bị cho test sau.

Thứ tự chi tiết có thể khác theo hệ: ví dụ cần restore `Time.timeScale` **trước** một cleanup coroutine dùng scaled time, hoặc phải chờ async task **trước** khi release asset. Điều quan trọng là **lifecycle/ownership được mô tả rõ**, không phải một thứ tự cố định cho mọi game.

### 9.2. Không “reset tất cả mọi thứ”

Những thao tác như `PlayerPrefs.DeleteAll()`, `Resources.UnloadUnusedAssets()` mọi teardown, hủy mọi GameObject tìm được hoặc gọi `GC.Collect()` liên tục có thể làm test chậm và phá state dùng chung của runner. Reset **đúng thứ mà fixture đã thay đổi**. Nếu cần test memory leak, hãy tạo một test/profiler case riêng có baseline và phép đo rõ ràng.

## 10. Kiểm frame, physics và thời gian mà không gây flaky test

### 10.1. Tránh chờ bằng thời gian không kiểm soát

| Cách chờ | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| `yield return null` | Chờ frame tiếp theo, deferred destruction/UI update. | Một frame không bảo đảm mọi async/network hoàn tất. |
| `yield return new WaitForFixedUpdate()` | Cần ít nhất một bước Physics sau khi cấu hình. | Không đủ nếu `Time.timeScale = 0` hoặc simulation mode khác. |
| `yield return new WaitForSeconds(t)` | Kiểm hệ phụ thuộc scaled game time. | Có thể treo khi Pause. |
| `yield return new WaitForSecondsRealtime(t)` | Chờ theo real/unscaled time. | Chỉ nên dùng khi điều kiện đã biết; không thay condition polling. |
| `yield return operation` | Chờ Scene load/unload, AsyncOperation. | Phải kiểm operation hợp lệ và lỗi trước/sau. |
| Poll condition + deadline | Chờ trạng thái nội tại như `IsReady`. | Dùng deadline realtime và báo lỗi rõ khi timeout. |

Mẫu chờ condition có giới hạn:

```csharp
private static IEnumerator WaitUntilReady(
    System.Func<bool> ready, float timeoutSeconds)
{
    float deadline = Time.realtimeSinceStartup + timeoutSeconds;

    while (!ready() && Time.realtimeSinceStartup < deadline)
        yield return null;

    Assert.IsTrue(
        ready(), "Hệ thống không ready trước deadline.");
}
```

**Không dùng `yield return new WaitForSeconds(0.1f)` để chữa mọi race condition.** Máy CI có thể chậm hơn, Editor có thể đang compile hoặc render pipeline khác. Đợi một **điều kiện quan sát được** như `Scene.isLoaded`, `operation.isDone`, state ready, số object hoặc callback completion.

### 10.2. Physics tests cần định nghĩa bước mô phỏng

Nếu kiểm va chạm Rigidbody2D/Collider2D:

- Thiết lập Rigidbody2D đúng Body Type, Collider2D không phải Trigger nếu kỳ vọng collision.
- Layer Collision Matrix có thể chặn callback dù Collider cùng chạm.
- Để simulation chạy qua ít nhất một physics step, hoặc dùng `Physics2D.Simulate` **chỉ khi simulation mode/config cho phép**.
- Không dùng `Transform.position` thay cho Physics movement rồi kiểm collision ngay trong cùng frame mà chưa đồng bộ Physics.
- Với Input System, gửi action/input theo luồng frame update đúng backend; không gọi thẳng method gameplay rồi kết luận binding đã đúng.

**Cô lập test:** Physics2D có thể bị ảnh hưởng bởi Layer Collision Matrix, gravity, simulation mode, contacts và độ dài fixed timestep. Ghi/chụp lại những thiết lập mà test thật sự thay; chỉ xét cảnh fixture để tránh Collider ở Scene khác can thiệp.

## 11. Kiểm lỗi console và assertion dự kiến

Unity Test Framework không chỉ xem `Assert.That`: một **unexpected error/exception log** trong lúc test chạy cũng có thể khiến test FAIL. Nếu test cố ý kích hoạt điều kiện lỗi, hãy đăng ký kỳ vọng bằng `LogAssert.Expect`.

```csharp
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class ExpectedLogTests
{
    [Test]
    public void InvalidConfig_ReportsExpectedError()
    {
        LogAssert.Expect(
            LogType.Error,
            "Missing fixture configuration");

        Debug.LogError("Missing fixture configuration");
    }
}
```

Trong sản phẩm, thay dòng `Debug.LogError` bằng lời gọi **hệ đang được kiểm thử**. Đặt `LogAssert.Expect` **trước** operation để test dễ đọc; kiểm đúng `LogType` và nội dung (hoặc Regex nếu message chứa số thay đổi).

**Đừng dùng `LogAssert.ignoreFailingMessages = true` cho cả bộ test** chỉ để làm xanh báo cáo. Nó che lỗi thật của Scene/asset test. Với log dự kiến, dùng Expect cục bộ; log không dự kiến phải được sửa hoặc coi là một thất bại có ý nghĩa.

## 12. Fixture setup nâng cao: data, mock và dependency injection

Scene fixture nhỏ vẫn có thể không ổn định nếu nó **trông chờ một service global**:

```text
TEST A -> GameState.Instance.CurrentLevel = 3
         (quên reset)

TEST B -> HealthFixture load
       -> SpawnManager đọc Level = 3
       -> spawn 30 enemies
       -> test HP FAIL vì có thêm side effects
```

Thay vì để `HealthFixture` phụ thuộc `GameState.Instance`, ưu tiên:

- **Constructor injection** với lớp C# thuần cho thuật toán/logic.
- **Serialize field/fixture-owned provider** cho MonoBehaviour: một fake service trong Scene test khi cần.
- **Interface + fake/stub** cho inventory, quest, HTTP/cloud save hoặc analytics.
- **Dependency reset API** ở test scope khi buộc phải tương tác service global.
- **Seed random cụ thể** cho bài thử có yếu tố ngẫu nhiên, rồi restore random state.

**Mock không phải yêu cầu bắt buộc.** Nếu chức năng đơn giản, fixture tạo state thật sẽ dễ hiểu hơn. Mock giúp kiểm tương tác với dependency; nhưng quá nhiều mock có thể làm test PASS trong khi wiring Scene thật sai. Do đó giữ cả **unit test** cho logic và **một số integration test** cho wiring quan trọng.

### 12.1. Khi nào dùng OneTimeSetUp?

Ví dụ một Scene lớn mất nhiều thời gian load nên nhóm muốn load **một lần** cho 20 tests. Việc này chỉ an toàn khi trước **mỗi test** có bước reset hoàn toàn những state thay đổi (HP, vị trí, enemy, inventory, event subscriptions, clock, random, coroutine, ...). Nếu không chứng minh được reset đầy đủ, **nạp mới mỗi test** tuy chậm hơn nhưng đáng tin cậy hơn.

Đừng dùng `[Order]` để che việc test A chuẩn bị state cho test B. Với nhiều test chia sẻ một account/server hoặc một Asset, còn phải có namespace riêng, dữ liệu seed riêng và cơ chế tránh xung đột khi runner chạy song song.

## 13. Kịch bản kiểm thử thực hành

### 13.1. Chạy và quan sát

1. Tạo hai file runtime/test như mục 5–6, mở Test Runner và chạy **Edit Mode tests**. Cả ba test phải PASS độc lập.
2. Tạo `HealthFixture.unity` với đúng một `HealthFixtureTarget` active, `Max Health = 100`; thêm Scene vào Scene List của **cấu hình chạy test**.
3. Tạo `HealthScenePlayModeTests.cs`, chạy **Play Mode tests**.
4. Khi test nạp Scene, quan sát Hierarchy: `HealthFixture` xuất hiện Additive; sau teardown nó không còn.
5. Test đầu kiểm `CurrentHp` 100 → 70 và callback một lần; test sau bắt đầu lại từ 100 dù test trước đã gây damage.
6. Test thứ hai đặt `Time.timeScale = 0` rồi vẫn hoàn tất coroutine bằng `yield return null`; teardown trả đúng giá trị trước test.
7. Chạy từng test riêng, sau đó chạy cả bộ liên tiếp nhiều lần và đổi thứ tự chạy nếu runner hỗ trợ. Kết quả phải không phụ thuộc việc test nào chạy trước.
8. Cố ý **comment tạm dòng khôi phục Time.timeScale** trong bản test demo, chạy suite nhiều lần để quan sát test phụ thuộc thời gian bị kẹt hoặc báo timeout; sau đó **phục hồi ngay** dòng này.
9. Thử viết một integration test với `WaitForFixedUpdate` riêng khi có Rigidbody2D; so tác động của thay đổi Physics2D.gravity.
10. Kiểm test assembly không xuất hiện trong **Player runtime build**, và test scene không bị đưa vào production scene list.

### 13.2. Ma trận chấp nhận

| Ca | Setup / thao tác | Kỳ vọng | Điều cần kiểm ở teardown |
| --- | --- | --- | --- |
| T1 | Chạy test HP riêng. | HP 100 → 75, callback 1 lần. | Subject/listener được bỏ, không state chung. |
| T2 | Chạy 3 Edit Mode tests liên tiếp. | Tất cả PASS, không cần thứ tự. | Event count luôn reset. |
| T3 | Play Mode: load `HealthFixture` Additive. | Component tồn tại đúng Scene. | Scene được unload. |
| T4 | Test đầu gây damage 30. | Test tiếp theo vẫn bắt đầu HP 100. | Scene mới được nạp cho mỗi test. |
| T5 | Test thay `Time.timeScale=0`. | Coroutine test vẫn kết thúc. | Trả lại timeScale trước test. |
| T6 | Thay `Physics2D.gravity`. | Giá trị trong test đúng. | Khôi phục gravity cũ. |
| T7 | Seed/change Unity random. | Logic random có thể tái hiện. | Trả lại `Random.state`. |
| T8 | Test đăng ký static callback. | Callback đúng một lần trong test. | Unsubscribe, không có callback test trước. |
| T9 | Tạo GameObject tạm trong fixture Scene. | Object dùng được khi test chạy. | Unload Scene, không còn object đó. |
| T10 | Tạo `DontDestroyOnLoad` object. | Không tự mất sau Scene unload. | Cleanup riêng owner của object. |
| T11 | Test phát error log dự kiến. | `LogAssert.Expect` khớp. | Không cần ignore toàn bộ logs. |
| T12 | Lặp cả suite nhiều lần. | Kết quả ổn định. | Không tăng số Scene/listeners/objects sau mỗi lượt. |

### 13.3. Khi nào coi là PASS?

Không chỉ khi assert đúng trong một lần. Một fixture tốt cần chứng minh được:

- **Rerunnable**: chạy lại kết quả tương đương.
- **Independent**: chạy riêng hoặc trong suite không đổi ý nghĩa.
- **Recoverable**: khi assert fail, cleanup theo runner vẫn hoàn tất trong điều kiện bình thường.
- **Observable**: khi fail có thông báo rõ Scene, field, expected/actual.
- **Bounded**: async wait có điều kiện/timeout; không kẹt CI mãi.
- **Target-aware**: test trên thiết bị đích cho tính năng nền tảng/graphics/physics đặc thù.

## 14. Troubleshooting: lỗi thường đến từ đâu?

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Test PASS riêng, FAIL khi chạy bộ. | Static state/Scene/global setting rò giữa tests. | Liệt kê ownership, kiểm TearDown, chạy đảo thứ tự. |
| Scene test không load được. | Thiếu Scene trong test Build Profile/Scene List hoặc tên trùng. | Kiểm đường dẫn/tên duy nhất và cấu hình runner. |
| Tìm thấy hai `HealthFixtureTarget`. | Dùng tìm toàn cục; Scene cũ chưa unload hoặc tạo hai object. | Chỉ tìm trong `fixtureScene.GetRootGameObjects()`, kiểm teardown. |
| `WaitForSeconds` treo. | Test trước để timeScale = 0. | Restore timeScale; dùng realtime wait khi phù hợp. |
| Rigidbody2D rơi không như dự kiến. | Physics2D.gravity/layer/simulation bị đổi. | Snapshot/restore đúng setting, kiểm FixedUpdate. |
| `Destroy(go)` rồi assert object chưa null. | Destruction trì hoãn cuối frame. | Yield một frame; không vội đổi sang DestroyImmediate trong Play Mode. |
| `UnloadSceneAsync` thất bại. | Scene không loaded, đang là Scene cuối hoặc tham chiếu nhầm. | Kiểm `IsValid`/`isLoaded`, restore Scene active, test owner. |
| Object còn tồn tại sau unload. | `DontDestroyOnLoad` hoặc object thuộc Scene khác. | Theo dõi instance do test tạo, cleanup riêng. |
| Error log làm test FAIL dù assert đúng. | Unity Test Framework coi log error không dự kiến là fail. | `LogAssert.Expect` cho lỗi dự kiến, sửa lỗi còn lại. |
| Test có callback chạy hai lần. | Static event/input listener không unsubscribe. | Remove listener trên đúng publisher, kiểm OnEnable/OnDisable. |
| Test bắt đầu với HP khác 100. | Fixture dùng Scene/instance cũ hoặc state không reset. | Nạp Scene riêng mỗi test, kiểm serialized Max Health. |
| Test chậm theo thời gian chạy suite. | Leaked Scene, memory, event, coroutine hoặc tài nguyên GPU. | Theo dõi Scene count/memory và cleanup handle. |
| Edit Mode test lỗi khi gọi MonoBehaviour lifecycle. | Không có runtime Play Mode loop. | Tách logic C# thuần hoặc chuyển sang Play Mode. |
| Domain reload off làm static state còn. | Enter Play Mode Options thay đổi vòng đời domain. | Thiết kế reset explicit, kiểm suite ở cả cấu hình liên quan. |
| CI timeout ngẫu nhiên. | Chờ thời gian cố định, network thật, phụ thuộc máy. | Poll condition + realtime deadline, fake dependency, log thời điểm. |
| Test tạo file làm bẩn kho save game thật. | Dùng chung `persistentDataPath`/PlayerPrefs keys. | Prefix/path riêng cho test, xóa đúng dữ liệu sở hữu. |

**Trình tự debug:** **xác định test độc lập có PASS? → kiểm SetUp → kiểm Scene ownership → kiểm time/physics/random → kiểm static events/async → kiểm teardown → chạy lặp suite**. Đừng giải quyết flaky test bằng tăng `WaitForSeconds` từ 1 lên 10 giây nếu trạng thái cần chờ thực ra không bao giờ được kích hoạt.

## 15. Bài tập tự kiểm tra

Hãy tự giải các ca **độc lập** trước khi xem phần tự đối chiếu.

### Bài 1 — Nhận diện state leak

Test A đặt `Time.timeScale = 0` rồi kết thúc. Test B dùng `WaitForSeconds(0.2f)` và timeout khi chạy sau A, nhưng PASS khi chạy riêng. Nguyên nhân và cách sửa fixture?

### Bài 2 — Edit Mode hay Play Mode?

Chọn loại test phù hợp cho ba ca: (a) tính damage từ hai số nguyên, (b) kiểm Rigidbody2D va chạm tường sau Physics step, (c) kiểm `Awake` của Component được nạp từ Scene.

### Bài 3 — Scene ownership

Fixture nạp `HealthFixture.unity` Additive, nhưng test tìm target bằng `FindObjectOfType<HealthFixtureTarget>()` và lấy nhầm instance từ GameplayScene. Cần sửa cách tìm như thế nào?

### Bài 4 — Dọn GameObject

Trong Play Mode, test gọi `Destroy(temp)` rồi ngay lập tức `Assert.IsTrue(temp == null)` trong cùng frame. Vì sao có thể fail? Lựa chọn phù hợp?

### Bài 5 — Static event

Một test đăng ký `GlobalEvents.OnHit += handler` nhưng không unsubscribe. Sau ba lượt chạy, một hit phát ba callback. Vì sao unload Scene không giải quyết hết? Dọn ở đâu?

### Bài 6 — OneTime setup

Một nhóm muốn load Scene một lần trong `OneTimeSetUp` để tiết kiệm thời gian, nhưng mỗi test thay vị trí NPC và coin. Có thể dùng chung Scene mà không reset per-test không? Điều kiện để chia sẻ an toàn là gì?

### Bài 7 — Random

Test A gọi `UnityEngine.Random.InitState(123)` rồi kết thúc. Test B dùng random và ra kết quả khác khi chạy suite. Nên lưu/khôi phục cái gì? `System.Random` có bị reset bởi thao tác đó không?

### Bài 8 — Expected log

Một test cố ý gửi cấu hình không hợp lệ khiến hệ gọi `Debug.LogError("Missing fixture configuration")`. Assert về error code đúng nhưng test vẫn FAIL do log. Cần thêm gì?

### Bài 9 — Async cleanup

Fixture đã unload Scene nhưng một `Task` thuộc service ở `DontDestroyOnLoad` vẫn hoàn tất sau đó và tạo enemy mới. Lỗi ownership ở đâu và cần dọn gì trước khi unload?

### Bài 10 — Tính số lượt setup

Một fixture có **4 `[UnityTest]`**, mỗi test có `UnitySetUp` nạp Scene và `UnityTearDown` unload Scene. Nếu chạy đủ 4 test một lần (không retry), có bao nhiêu lần load và unload? Nếu thay bằng OneTimeSetUp thì phải thêm trách nhiệm gì giữa các tests?

### Tự đối chiếu

1. **Bài 1:** TimeScale rò. Snapshot `previousTimeScale` trước test, khôi phục trong `UnityTearDown`; dùng realtime wait khi test không cần scaled time.
2. **Bài 2:** (a) Edit Mode cho logic thuần; (b) Play Mode cho Physics2D; (c) Play Mode để kiểm Scene/Awake lifecycle.
3. **Bài 3:** Duyệt `fixtureScene.GetRootGameObjects()` rồi `GetComponentInChildren<T>(true)`; không dùng tìm toàn cục khi nhiều Scene loaded.
4. **Bài 4:** `Destroy` thường deferred tới cuối frame. `yield return null` (hoặc chờ hủy hoàn tất) rồi assert; không lạm dụng DestroyImmediate trong Play Mode.
5. **Bài 5:** Static publisher còn tồn tại sau Scene unload và giữ delegate; gọi `GlobalEvents.OnHit -= handler` trong TearDown hoặc API unsubscribe tương ứng.
6. **Bài 6:** Không. Phải reset đầy đủ NPC/coin, subscriptions, coroutine, đồng hồ, Random, Physics và mọi state thay đổi trước **mỗi test**; nếu không chứng minh được, load Scene mới per test.
7. **Bài 7:** Lưu `UnityEngine.Random.state` rồi khôi phục. `System.Random` là instance/seed riêng, không bị `UnityEngine.Random.InitState` trực tiếp đổi.
8. **Bài 8:** Đăng ký `LogAssert.Expect(LogType.Error, "Missing fixture configuration")` trước hành động; không bật ignore toàn bộ log.
9. **Bài 9:** Service/tác vụ thuộc owner ngoài fixture Scene. Cần Cancel token/disable callback và chờ thao tác dừng trước khi unload; hủy/giải phóng resource do test sở hữu.
10. **Bài 10:** **4 lần load, 4 lần unload**. Dùng OneTimeSetup chỉ load một lần, nhưng vẫn cần **reset tất cả state đã đổi trước mỗi test** và OneTimeTearDown cuối fixture; ít load không đồng nghĩa ít trách nhiệm cleanup.

## 16. Checklist và tài liệu tham khảo

- [ ] Mỗi test có fixture tự tạo đủ điều kiện ban đầu, không phụ thuộc test chạy trước.
- [ ] Phân biệt Edit Mode logic tests với Play Mode Scene/Physics/lifecycle tests.
- [ ] `[Test]`, `[UnityTest]`, `[SetUp]`, `[TearDown]`, `[UnitySetUp]`, `[UnityTearDown]` dùng đúng phạm vi.
- [ ] Test assemblies tham chiếu runtime đúng chiều và không bị đóng gói nhầm vào Player build.
- [ ] Test Scene có tên/path duy nhất, nhỏ nhất có thể và được khai báo trong test scene configuration.
- [ ] Mỗi Scene được load Additive có handle/owner và lệnh unload tương ứng.
- [ ] Component được tìm **trong fixture Scene**, tránh quét nhầm Scene khác đang loaded.
- [ ] Trước khi sửa global settings đã snapshot; teardown khôi phục timeScale/gravity/Random và settings khác thực sự thay đổi.
- [ ] GameObject/ScriptableObject/asset handle/file được hủy/giải phóng **theo đúng ownership**.
- [ ] Static events, Input Actions, coroutine/task, tween và listener do test tạo được unsubscribe/cancel.
- [ ] `DontDestroyOnLoad` và singleton ngoài fixture Scene có hợp đồng reset riêng.
- [ ] Không dùng PlayerPrefs.DeleteAll, hủy mọi GameObject, Resources.UnloadUnusedAssets hoặc GC.Collect như cleanup mặc định.
- [ ] Chờ AsyncOperation/Physics/lifecycle theo điều kiện thực, có timeout realtime hợp lý.
- [ ] Error/exception logs dự kiến dùng `LogAssert.Expect`; lỗi không dự kiến vẫn khiến test FAIL.
- [ ] Test chạy riêng, chạy cả suite, lặp lại và thay thứ tự đều cho kết quả đáng tin.
- [ ] Đã kiểm cấu hình domain reload, scene reload và test build/thiết bị đích khi liên quan.
- [ ] Không phát hành nhầm test scenes/assets và không sửa Scene/Prefab sản phẩm khi test chạy.

### Tài liệu chính thức để đối chiếu theo phiên bản Unity

- [Unity Test Framework — Setting up and tearing down tests](https://docs.unity.com/en-us/engine/6000.6/manual/programming-environment/test-framework-introduction/writing-tests/before-and-after-tests/reference-unitysetup-and-unityteardown): `UnitySetUp`/`UnityTearDown` và vòng đời coroutine.
- [Unity Test Framework — Asserting and comparing](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/test-framework-introduction/writing-tests/asserting-and-comparing): assertions và `LogAssert`.
- [Unity Scripting API — SceneManager.LoadSceneAsync](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/scenemanagement/scenemanager/loadsceneasync): nạp Scene theo mode.
- [Unity Scripting API — SceneManager.UnloadSceneAsync](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/scenemanagement/scenemanager/unloadsceneasync): hủy GameObject của Scene và giới hạn unload.
- [Unity Scripting API — SceneManager.CreateScene](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.CreateScene.html): tạo Scene runtime khi không dùng asset fixture.
- [Unity Test Framework — UnityTestAttribute](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/api/UnityEngine.TestTools.UnityTestAttribute.html): test với IEnumerator/frame-based waits.
- [Unity Scripting API — Object.Destroy](https://docs.unity3d.com/ScriptReference/Object.Destroy.html): hủy runtime object theo frame.

**Ghi nhớ:** fixture chất lượng không nằm ở chỗ `[SetUp]` có bao nhiêu dòng, mà ở **một test có thể chạy bất kỳ lúc nào mà không tạo hoặc thừa hưởng trạng thái khó kiểm soát**. Scene test nên được tải và unload có chủ đích; các giá trị global phải được snapshot/restore; static callbacks, async tasks và tài nguyên ngoài Scene phải có owner cleanup rõ ràng.

Trong GAME_UNITY, hãy bắt đầu từ **unit fixture nhỏ**, mở rộng thành **Scene fixture Additive** khi cần vòng đời Unity, rồi lặp test trong nhiều thứ tự và trên build mục tiêu. Cách này giúp phân biệt lỗi gameplay thật với lỗi môi trường kiểm thử, giảm flaky CI và giữ bộ test đủ đáng tin để hỗ trợ phát triển trò chơi lâu dài.
