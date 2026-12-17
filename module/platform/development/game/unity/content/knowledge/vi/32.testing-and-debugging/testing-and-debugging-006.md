# Kiểm thử vật lý, thời gian và hành vi bất đồng bộ có kiểm soát

Một ca kiểm thử Unity có thể **đạt trên máy phát triển nhưng thất bại ngẫu nhiên trên CI**: viên đạn đôi khi xuyên mục tiêu, cooldown đôi khi kết thúc sớm, coroutine bị treo khi Pause hoặc dữ liệu của scene cũ bất ngờ được áp dụng sau khi người chơi đã chuyển màn. Các lỗi này thường có chung một nguyên nhân: bài test **phụ thuộc thời điểm và thứ tự sự kiện mà nó không kiểm soát**.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của module **GAME_UNITY**. Trong quá trình tạo scene, GameObject/prefab, lập trình C# và MonoBehaviour, tích hợp Physics 2D/3D và phát hành trò chơi, chúng ta cần kiểm thử không chỉ kết quả **đúng**, mà còn điều kiện khiến kết quả **lặp lại được**. Phạm vi bài gồm **fixed-step physics**, **scaled/unscaled time**, **coroutine**, **Task/CancellationToken**, vòng đời scene và cách tổ chức test bằng **Unity Test Framework**.

Sau bài học, bạn có thể:

- Chọn **EditMode Test** cho logic thuần và **PlayMode Test** cho hành vi phụ thuộc engine, physics, coroutine hoặc scene.
- Phân biệt `Update`, `FixedUpdate`, `Time.deltaTime`, `Time.fixedDeltaTime`, `Time.timeScale` và `Time.unscaledDeltaTime`.
- Đặt một **đồng hồ giả** để kiểm thử cooldown/timeout mà không cần đợi thời gian thật.
- Chạy physics trong **PhysicsScene 3D riêng**, gọi `Simulate` với bước xác định và không phụ thuộc FPS của Test Runner.
- Xử lý đúng va chạm, `Physics.SyncTransforms`, nội suy và khác biệt Physics 2D/3D.
- Kiểm thử **thành công, thất bại, hủy và kết quả trả về muộn** của một tác vụ bất đồng bộ mà không cần mạng thật.
- Dọn trạng thái toàn cục, GameObject và scene sau test để không gây lỗi lan sang ca khác.
- Lập ma trận kiểm thử, đo trên Player và phân biệt flaky test với lỗi gameplay thật.

## 1. “Có kiểm soát” nghĩa là kiểm soát được điều kiện và thứ tự

Một bài test tốt phải nói rõ **đầu vào**, **bước tiến hệ thống**, **điều kiện chờ**, **kết quả kỳ vọng** và **dọn dẹp**.

| Loại kiểm thử | Nên kiểm soát gì? | Không nên dựa vào |
| --- | --- | --- |
| **Logic thời gian** | Giá trị thời gian do test truyền vào. | `Thread.Sleep`, số frame trôi qua ngẫu nhiên. |
| **Physics** | Scene, collider, rigidbody, gravity/force, bước mô phỏng. | FPS Editor, vị trí sau “chờ một lát”. |
| **Coroutine** | Điều kiện thoát, scaled/unscaled time, vòng đời MonoBehaviour. | Một coroutine “chắc đã xong” sau vài frame. |
| **Task/async** | Tín hiệu hoàn tất, lỗi, hủy, thứ tự kết quả. | Máy chủ/mạng thật trong unit test. |
| **Load scene/tài nguyên** | Mã yêu cầu, scene hiện hành, cancellation và cleanup. | Callback của request cũ luôn về trước request mới. |
| **Kiểm thử Player** | Build target, quality, FPS target, thiết bị và cách thu log. | Editor đại diện cho mọi GPU/OS. |

Để phân tích, xem ba lớp:

```mermaid
flowchart TD
    A["Logic thuần: trạng thái/cooldown/điều kiện"] --> B["Tích hợp Unity: Collider, Time, coroutine, scene"]
    B --> C["Player: thiết bị đích, tải thật, tài nguyên và I/O"]
    A --> D["EditMode Test + fake clock"]
    B --> E["PlayMode Test + sandbox và cleanup"]
    C --> F["Build test + logs/profiler"]
```

**Không phải mọi ca đều cần chạy trong Player.** Kiểm tra logic cooldown nên cực nhanh và không cần render; kiểm tra tương tác Rigidbody/Collider phải chạy môi trường Physics thích hợp; còn lỗi chỉ xảy ra ở IL2CPP, thiết bị yếu hoặc khi tải Addressables cần vòng kiểm thử riêng.

## 2. Các loại thời gian trong Unity

Unity có nhiều miền thời gian. Chúng không thể thay thế cho nhau:

| API/khái niệm | Diễn giải thực hành | Ví dụ nên dùng |
| --- | --- | --- |
| `Update()` | Thường được gọi một lần mỗi frame render khi component đang hoạt động. | Đọc input, cập nhật UI, tính hiệu ứng hiển thị. |
| `Time.deltaTime` | Thời gian game có scale giữa các frame; chịu ảnh hưởng `timeScale`. | Di chuyển không dùng Physics trong `Update`. |
| `FixedUpdate()` | Gọi theo nhịp fixed timestep do Unity quản lý khi có bước fixed. | Gửi lực cho Rigidbody, logic physics. |
| `Time.fixedDeltaTime` | Kích thước bước fixed theo thời gian mô phỏng game. | Thông số bước để giải thích/chạy physics. |
| `Time.timeScale` | Hệ số làm chậm/tạm dừng thời gian game ở nhiều hệ thống. | Slow motion, Pause gameplay. |
| `Time.unscaledDeltaTime` | Delta không bị nhân với `timeScale`. | Hiệu ứng UI/menu và đồng hồ thực khi gameplay pause. |
| `Time.realtimeSinceStartup` | Thời gian thực kể từ lúc ứng dụng khởi chạy. | Chẩn đoán, một số timeout ngoài gameplay. |
| `WaitForSeconds` | Yield theo thời gian **scaled**. | Chờ theo nhịp gameplay. |
| `WaitForSecondsRealtime` | Yield theo thời gian **unscaled**. | Chờ khi `timeScale = 0`, ví dụ toast UI. |

Ví dụ ở cấu hình `Time.fixedDeltaTime = 0.02f`: một bước vật lý biểu diễn **0,02 giây thời gian mô phỏng**. Trong điều kiện thông thường sẽ tương ứng khoảng **50 bước/giây game**, nhưng số lần `FixedUpdate` thực hiện **trong một frame render** có thể là 0, 1 hoặc nhiều lần. Không viết assert rằng “mỗi frame render luôn có đúng một bước physics”.

### TimeScale và Pause

- Khi `Time.timeScale = 0`, những hệ thống dùng **scaled time** sẽ bị dừng/không tiến theo cách thông thường; physics tự động phụ thuộc các fixed steps cũng không tiến như lúc chơi bình thường.
- `WaitForSeconds` **không phải lựa chọn** để thực hiện thao tác cần kết thúc trong Pause.
- `WaitForSecondsRealtime` và một timeout dựa vào đồng hồ không scale phù hợp hơn cho UI cần chạy khi pause.
- `async Task` hoặc I/O đang chờ **không tự dừng chỉ vì timeScale = 0**. Cần cancellation/lifecycle rõ ràng.

**Lưu ý:** nếu thay `Time.timeScale` hoặc `Time.fixedDeltaTime` trong một test, phải **khôi phục giá trị cũ** kể cả khi assert thất bại. Điều chỉnh `fixedDeltaTime` theo slow motion là quyết định thiết kế riêng; đừng ngầm làm trong test khác rồi để rò trạng thái sang toàn Test Runner.

## 3. Chọn phạm vi: EditMode, PlayMode và Player

**Unity Test Framework** tích hợp NUnit và hỗ trợ các cách tổ chức bài test thường gặp:

| Phạm vi | Đặc điểm | Phù hợp với |
| --- | --- | --- |
| **EditMode [Test]** | Chạy trong Editor, nhanh, thường không cần Play Mode/physics runtime. | Thuật toán cooldown, validator, state machine, toán học. |
| **PlayMode [Test]** | Chạy trong trạng thái Play, có thể tạo scene/đối tượng và dùng engine. | Kiểm tra không cần yield nhưng có Unity runtime. |
| **PlayMode [UnityTest]** | Coroutine test trả `IEnumerator`, có thể `yield return` giữa các bước. | Chờ fixed step, coroutine, nạp scene và tương tác vòng đời. |
| **Player/build integration** | Kiểm chứng trên Player theo khả năng Test Runner/platform hoặc test harness riêng. | Sự khác biệt build, platform, IL2CPP, điều kiện thiết bị. |

Với Unity hiện đại, tạo **Test Assembly** bằng Unity Test Framework/Package Manager và Test Runner; tách thư mục hoặc assembly **EditMode** và **PlayMode** để không trộn code editor-only vào Player. Thông thường test code dùng `NUnit.Framework`, và coroutine tests dùng `UnityEngine.TestTools`. Tên menu, asmdef references và khả năng chạy trên Player khác theo phiên bản Unity/Test Framework; xác minh cấu hình của chính dự án.

**Cấu trúc tham khảo (chỉ là ví dụ thư mục):**

```text
Assets/
  Scripts/
    Gameplay/
      CooldownGate.cs
      AsyncCommitGate.cs
  Tests/
    EditMode/
      CooldownGateTests.cs
      AsyncCommitGateTests.cs
    PlayMode/
      IsolatedPhysicsSceneTests.cs
      PauseTimingTests.cs
```

Với các assembly definitions, test assembly phải có tham chiếu phù hợp tới **runtime assembly** chứa lớp cần test. Nếu không khai báo assembly riêng cho runtime code, việc xem/thêm references phải tuân theo cấu trúc thực của dự án. **Không đưa `using UnityEditor` vào code gameplay chạy trong Player.**

### Cô lập test ở đâu?

- **Logic thuần** không cần GameObject: kiểm thử dữ liệu bằng NUnit.
- **Physics** cần scene/collider/rigidbody thật: dùng một sandbox scene hoặc **PhysicsScene cục bộ**.
- **TimeScale** thay trạng thái toàn cục: lưu/khôi phục ở teardown.
- **Tải scene**: không tự thay scene đang dùng của các test khác; tạo, theo dõi và unload scene do test sở hữu.
- **Async/network**: thay nguồn kết quả thật bằng cổng giao tiếp giả, tự phát tín hiệu hoàn thành/lỗi/hủy.

## 4. Thiết kế logic với đồng hồ được truyền vào

Ví dụ: nhân vật chỉ được đánh một đòn mỗi **0,5 giây**. Một cách khó test là component tự gọi `Time.time` trong mọi nhánh. Muốn kiểm thử ranh giới thời gian, hãy tách **luật cooldown** thành lớp C# thuần nhận `nowSeconds`.

Tạo file **`CooldownGate.cs`** trong runtime code:

```csharp
using System;

public sealed class CooldownGate
{
    private readonly double periodSeconds;
    private double nextAllowedAt = double.NegativeInfinity;

    public CooldownGate(double periodSeconds)
    {
        if (periodSeconds < 0d ||
            double.IsNaN(periodSeconds) ||
            double.IsInfinity(periodSeconds))
        {
            throw new ArgumentOutOfRangeException(
                nameof(periodSeconds));
        }

        this.periodSeconds = periodSeconds;
    }

    // nowSeconds phải không giảm trong cùng một phiên chơi.
    public bool TryConsume(double nowSeconds)
    {
        if (double.IsNaN(nowSeconds) ||
            double.IsInfinity(nowSeconds))
        {
            throw new ArgumentOutOfRangeException(
                nameof(nowSeconds));
        }

        if (nowSeconds < nextAllowedAt)
            return false;

        nextAllowedAt = nowSeconds + periodSeconds;
        return true;
    }

    public void Reset()
    {
        nextAllowedAt = double.NegativeInfinity;
    }
}
```

Trong MonoBehaviour gameplay, chủ sở hữu có thể gọi `gate.TryConsume(Time.time)` nếu muốn cooldown chịu Pause/slow motion, hoặc `gate.TryConsume(Time.unscaledTime)` nếu muốn đồng hồ không bị scale. Với game chạy lâu, cân nhắc API đồng hồ độ chính xác cao hơn khi Unity version hỗ trợ. **Bài test không dùng hai API trên**: nó cung cấp thời gian giả chính xác.

### EditMode Test: không cần Sleep

Tạo file **`CooldownGateTests.cs`** trong test assembly EditMode:

```csharp
using NUnit.Framework;

public sealed class CooldownGateTests
{
    [Test]
    public void Cooldown_RejectsUntilBoundaryThenAccepts()
    {
        var gate = new CooldownGate(0.5);

        Assert.IsTrue(gate.TryConsume(10.0));
        Assert.IsFalse(gate.TryConsume(10.49));
        Assert.IsTrue(gate.TryConsume(10.5));
        Assert.IsFalse(gate.TryConsume(10.99));
        Assert.IsTrue(gate.TryConsume(11.0));
    }

    [Test]
    public void Reset_RemovesPreviousCooldown()
    {
        var gate = new CooldownGate(2.0);
        Assert.IsTrue(gate.TryConsume(5.0));
        Assert.IsFalse(gate.TryConsume(5.5));

        gate.Reset();
        Assert.IsTrue(gate.TryConsume(5.5));
    }

    [Test]
    public void NegativePeriod_IsRejected()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => new CooldownGate(-1.0));
    }
}
```

Các ca này chạy gần như tức thời vì **thời gian là dữ liệu**, không phải thứ phải đợi. Mốc `10.49` và `10.5` cho phép test biên rõ ràng; dùng `double` và các giá trị biểu diễn phù hợp giúp tránh suy luận từ số frame. Với hệ phức tạp, có thể đưa một interface `IClock` vào service; ở test trả về mốc do test điều khiển.

**Hợp đồng cần ghi:** đồng hồ đầu vào nên tăng hoặc giữ nguyên. Nếu bạn trộn `Time.time` và `Time.unscaledTime` vào cùng một cooldown, test có thể đúng nhưng gameplay sai vì hai miền thời gian khác nhau.

## 5. Physics: chọn điều kiện kiểm thử đúng

Một bài kiểm thử Rigidbody/Collider cần xác định **Physics 3D hay Physics 2D**. Unity không tự chuyển `Rigidbody` thành `Rigidbody2D` hoặc `OnCollisionEnter` thành `OnCollisionEnter2D`.

| Yếu tố | Physics 3D | Physics 2D |
| --- | --- | --- |
| Body | `Rigidbody` | `Rigidbody2D` |
| Collider | `BoxCollider`, `SphereCollider`... | `BoxCollider2D`, `CircleCollider2D`... |
| Raycast | `Physics.Raycast` | `Physics2D.Raycast` |
| Collision callback | `OnCollisionEnter(Collision)` | `OnCollisionEnter2D(Collision2D)` |
| Trigger callback | `OnTriggerEnter(Collider)` | `OnTriggerEnter2D(Collider2D)` |
| Thời gian bước | Fixed simulation của hệ 3D. | Fixed simulation của hệ 2D, cấu hình riêng. |
| Simulate thủ công | `PhysicsScene.Simulate` hoặc API 3D tương ứng. | `PhysicsScene2D.Simulate` hoặc API 2D tương ứng. |

### Nguồn sai lệch thường gặp

1. **Bắt đầu quá gần hoặc chồng Collider:** vật có thể bị đẩy tách mạnh ngay bước đầu.
2. **Physics Layer Collision Matrix** tắt va chạm giữa hai layer đang thử.
3. **Collider trigger** nhưng test chờ `OnCollisionEnter` thay vì `OnTriggerEnter`.
4. **Không có Rigidbody phù hợp** khi cần callback.
5. **Di chuyển Transform trực tiếp** rồi raycast ngay mà chưa đồng bộ trạng thái physics; cân nhắc `Physics.SyncTransforms` hoặc cập nhật qua Rigidbody đúng nhịp.
6. **Interpolation/Extrapolation** làm hình ảnh render mượt hơn nhưng không thay đổi luật va chạm vật lý theo cách người học suy đoán.
7. **Collision Detection Mode** và tốc độ vật: test va chạm vật nhanh cần mô tả mode/step/mesh cụ thể, không coi rơi chậm đại diện cho mọi đạn bay nhanh.

Với test physics, nên kiểm tra **điều kiện vật lý có dung sai** (ví dụ vật đã ở sát sàn trong khoảng cho phép), không so sánh vị trí float sau 120 bước bằng `Assert.AreEqual` tuyệt đối. Các phiên bản PhysX, nền tảng CPU và thứ tự giải solver có thể dẫn đến chênh lệch nhỏ.

## 6. PhysicsScene riêng và mô phỏng theo bước cố định

Để tránh ảnh hưởng vật thể đang có trong scene khác, Unity có thể tạo **scene với local physics 3D**. Trong PlayMode test, ta thêm sàn và quả cầu vào scene đó, rồi gọi `PhysicsScene.Simulate(0.02f)` đúng **120 lần**.

Ưu điểm:

- Bước mô phỏng được test quyết định, không phụ thuộc FPS render.
- Không cần đổi `Physics.simulationMode` của toàn dự án trong ví dụ.
- Có thể tách các đối tượng thuộc ca test khỏi scene gameplay khác.
- Có thể kiểm thử các **kết quả physics thuần** ngay sau chuỗi bước.

Ví dụ sau đặt ở **`IsolatedPhysicsSceneTests.cs`** trong test assembly **PlayMode**:

```csharp
using System;
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class IsolatedPhysicsSceneTests
{
    private Scene sandbox;

    [Test]
    public void SphereSettlesOnFloor_AfterControlledSteps()
    {
        string name = "PhysicsTest_" +
            Guid.NewGuid().ToString("N");

        sandbox = SceneManager.CreateScene(
            name,
            new CreateSceneParameters(LocalPhysicsMode.Physics3D));

        PhysicsScene physics = sandbox.GetPhysicsScene();
        Assert.IsTrue(physics.IsValid());

        var ground = new GameObject("Ground");
        SceneManager.MoveGameObjectToScene(ground, sandbox);
        ground.transform.position = new Vector3(0f, -0.5f, 0f);
        ground.transform.localScale = new Vector3(10f, 1f, 10f);
        ground.AddComponent<BoxCollider>();

        var ball = new GameObject("Ball");
        SceneManager.MoveGameObjectToScene(ball, sandbox);
        ball.transform.position = new Vector3(0f, 2f, 0f);
        ball.AddComponent<SphereCollider>(); // Radius mặc định 0,5.
        Rigidbody body = ball.AddComponent<Rigidbody>();
        body.useGravity = false;
        body.constraints = RigidbodyConstraints.FreezeRotation;

        // Bảo đảm collider đã cập nhật từ Transform setup.
        Physics.SyncTransforms();

        const float step = 0.02f;
        for (int i = 0; i < 120; i++)
        {
            // Gravity ấn định bởi test, không sửa Physics.gravity global.
            body.AddForce(
                Vector3.down * 9.81f,
                ForceMode.Acceleration);
            physics.Simulate(step);
        }

        // Sàn nằm từ -1 đến 0; quả cầu bán kính 0,5.
        // Đừng khẳng định vị trí float bằng đúng 0,500000.
        Assert.That(body.position.y, Is.InRange(0.45f, 0.75f));
    }

    [UnityTearDown]
    public IEnumerator UnloadSandbox()
    {
        if (sandbox.IsValid() && sandbox.isLoaded)
            yield return SceneManager.UnloadSceneAsync(sandbox);
    }
}
```

**Kỳ vọng:** sau 2,4 giây mô phỏng **theo 120 bước của sandbox**, quả cầu rơi và ổn định gần mặt sàn. `Is.InRange(0.45f, 0.75f)` là khoảng chấp nhận để phản ánh tiếp xúc và sai số solver, **không phải ngưỡng chuẩn cho mọi vật lý**. Nếu game dùng physic material có bounce khác, collider hình học khác hoặc lực khác, khoảng kiểm tra phải được thiết kế lại.

**Giải thích quan trọng:**

- Test đặt `Rigidbody.useGravity = false` và chủ động `AddForce` mỗi bước để không phụ thuộc cấu hình `Physics.gravity` toàn cục của dự án. Đây là **lực gia tốc giả lập**, không phải minh họa chính sách trọng lực của trò chơi.
- `PhysicsScene.Simulate` không có nghĩa toàn bộ vòng đời frame Unity được chạy; **không suy ra `Update`/`FixedUpdate` của gameplay được gọi một lần cho mỗi `Simulate`**. Nếu cần kiểm thử callback/MonoBehaviour cố định, dùng PlayMode integration qua `WaitForFixedUpdate` hoặc thiết kế service nhận tick riêng.
- `SceneManager.MoveGameObjectToScene` chỉ dùng cho root GameObject, vì vậy code tạo object mới không có parent trước khi chuyển scene.
- Teardown unload scene để không rò Rigidbody/Collider sang ca test khác. Trong test suite lớn, còn cần chính sách dọn resource và ghi log khi unload thất bại.
- Nếu test có nhiều trường hợp, hãy **tạo sandbox mới cho từng test**, không chia trạng thái một PhysicsScene đang bị ca khác thay đổi.

### Physics 2D cần test riêng

Đối với game platformer 2D, sử dụng `Rigidbody2D`, `Collider2D` và `PhysicsScene2D`. Không đem test PhysX 3D ở trên làm bằng chứng collision/trigger 2D đúng. Nếu dùng API điều khiển simulation 2D thủ công theo phiên bản, hãy thiết lập **scene local Physics2D**, kích thước bước và teardown tương ứng; tránh để `Physics2D.simulationMode` toàn cục bị thay đổi mà không khôi phục.

## 7. Khi nào dùng WaitForFixedUpdate thay vì Simulate?

Không phải mọi bài test physics đều cần local PhysicsScene. Muốn kiểm tra một MonoBehaviour dùng `FixedUpdate` và `OnCollisionEnter` trong vòng đời Unity thường ngày, PlayMode `UnityTest` với `WaitForFixedUpdate` dễ phản ánh luồng runtime hơn.

Ví dụ kiểm tra **callback FixedUpdate thực sự chạy**. Tạo **hai file riêng**, vì tên file MonoBehaviour phải khớp tên lớp để Unity quản lý component ổn định.

File **`FixedTickCounter.cs`** (runtime hoặc test-only assembly có hỗ trợ component):

```csharp
using UnityEngine;

public sealed class FixedTickCounter : MonoBehaviour
{
    public int Count { get; private set; }

    private void FixedUpdate()
    {
        Count++;
    }
}
```

File **`FixedStepIntegrationTests.cs`** trong test assembly PlayMode:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class FixedStepIntegrationTests
{
    private float previousScale;
    private GameObject objectUnderTest;

    [SetUp]
    public void SetUp()
    {
        previousScale = Time.timeScale;
    }

    [UnityTest]
    public IEnumerator FixedUpdate_AdvancesDuringNormalPlay()
    {
        Time.timeScale = 1f;
        objectUnderTest = new GameObject("FixedTickCounter");
        var counter = objectUnderTest.AddComponent<FixedTickCounter>();
        int initialCount = counter.Count;

        yield return new WaitForFixedUpdate();
        yield return new WaitForFixedUpdate();

        Assert.Greater(counter.Count, initialCount);
    }

    [UnityTearDown]
    public IEnumerator TearDown()
    {
        Time.timeScale = previousScale;
        if (objectUnderTest != null)
            Object.Destroy(objectUnderTest);
        yield return null;
    }
}
```

Code trên chứng minh một component đã nhận **ít nhất một callback `FixedUpdate`** và có teardown; nó **chưa chứng minh collider đã va chạm**. Trong bài test collision thực tế, sau mỗi fixed step nên kiểm tra **điều kiện mục tiêu** (ví dụ `hasLanded == true`) với số bước **giới hạn**, thay vì đợi vô hạn:

```csharp
bool landed = false;
for (int i = 0; i < 100 && !landed; i++)
{
    // landed sẽ do test fixture/callback đã đăng ký cập nhật.
    yield return new WaitForFixedUpdate();
}
Assert.IsTrue(landed, "Không phát hiện đáp đất trong 100 bước.");
```

**Đoạn khung `landed`** phải được nối với callback hoặc đối tượng test thật; nó không tự kiểm thử collision nếu vẫn giữ `landed = false`. Khi TimeScale = 0, fixed steps tự động có thể không tiến, nên `WaitForFixedUpdate` **không phải lựa chọn timeout đáng tin cho ca Pause**.

## 8. Kiểm thử Pause và đồng hồ realtime

Hành vi mong muốn của menu Pause có thể là:

- Physics/gameplay không tiếp tục khi `Time.timeScale = 0`.
- UI vẫn có thể phản hồi và animation riêng dùng **unscaled time**.
- Một thông báo “Đã lưu” biến mất sau 0,1 giây thực, không đợi người chơi Resume.
- Tác vụ tải hoặc request mạng có thể vẫn hoàn tất; kết quả chỉ được áp nếu scene/controller còn hợp lệ.

Ví dụ **PlayMode UnityTest** xác nhận `WaitForSecondsRealtime` tiếp tục khi Pause:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class PauseTimingTests
{
    private float previousTimeScale;

    [SetUp]
    public void SetUp()
    {
        previousTimeScale = Time.timeScale;
    }

    [UnityTest]
    public IEnumerator RealtimeWait_CompletesWhilePaused()
    {
        Time.timeScale = 0f;
        yield return new WaitForSecondsRealtime(0.05f);

        Assert.AreEqual(0f, Time.timeScale);
    }

    [UnityTearDown]
    public IEnumerator TearDown()
    {
        Time.timeScale = previousTimeScale;
        yield return null;
    }
}
```

Đây là **integration test** phụ thuộc thời gian thực trong một khoảng ngắn; nó kiểm tra đúng loại yield khi Pause, **không phải phép đo timeout chính xác đến mili giây**. Các môi trường CI/editor có scheduler khác nhau: tránh assert số `realtimeSinceStartup` chính xác bằng `0.05f` sau khi yield. Teardown luôn khôi phục TimeScale nếu assert thất bại.

**Không viết test `WaitForSeconds(0.05f)` trong khi `timeScale = 0` rồi hy vọng nó tự kết thúc.** Nếu cần chứng minh coroutine scaled-time không tiến trong Pause, dùng timeout **unscaled** ở test harness để không treo toàn bộ suite; không biến một test thành chờ vô hạn.

## 9. Coroutine: kết quả còn phụ thuộc lifecycle

Coroutines dựa trên `IEnumerator` và các lệnh `yield`. Kết quả phụ thuộc **object chạy coroutine có còn tồn tại/đang hoạt động không**, ngoài logic thời gian.

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| `yield return null` | Coroutine tiếp tục ở frame phù hợp, không có nghĩa đúng 1 fixed step đã chạy. |
| `WaitForSeconds` | Dựa trên scaled time, thay đổi khi Pause/slow motion. |
| `WaitForSecondsRealtime` | Dựa trên unscaled time; vẫn chịu scheduler/frame granularity. |
| `WaitUntil(predicate)` | Điều kiện có thể **không bao giờ thành true**; cần timeout/đường hủy. |
| `StopCoroutine` | Phải giữ đúng Coroutine handle hoặc IEnumerator theo cách API yêu cầu; dọn callback/resource tương ứng. |
| GameObject bị `SetActive(false)` hoặc Destroy | Coroutine trên MonoBehaviour có thể bị dừng; không coi callback hoàn tất luôn chạy. |
| Chuyển scene | Object có thể bị hủy/unload, khiến coroutine đang phụ thuộc object đó không còn hợp lệ. |

### Thiết kế coroutine dễ test

Thay vì:

```csharp
yield return new WaitUntil(() => remoteReady);
UseRemoteData(); // Không có giới hạn nếu remoteReady mãi false.
```

nên đưa vào **điều kiện kết thúc rõ ràng** và một policy timeout:

```csharp
using System;
using System.Collections;
using UnityEngine;

public static class CoroutineWaitHelpers
{
    public static IEnumerator WaitUntilOrTimeout(
        Func<bool> condition,
        float timeoutUnscaledSeconds,
        Action<bool> finished)
    {
        if (condition == null ||
            timeoutUnscaledSeconds < 0f ||
            float.IsNaN(timeoutUnscaledSeconds) ||
            float.IsInfinity(timeoutUnscaledSeconds))
            throw new ArgumentException("Invalid wait arguments.");

        float startedAt = Time.realtimeSinceStartup;
        while (!condition())
        {
            if (Time.realtimeSinceStartup - startedAt
                >= timeoutUnscaledSeconds)
            {
                finished?.Invoke(false);
                yield break;
            }

            yield return null;
        }

        finished?.Invoke(true);
    }
}
```

**Giới hạn của ví dụ:** đây là helper cho coroutine chạy trong Unity khi object còn sống. Nếu host GameObject bị hủy/disable và coroutine bị dừng, `finished` **không nhất thiết được gọi**; chủ sở hữu vẫn phải xử lý cancel/cleanup ở `OnDisable`. Với yêu cầu test deadline cực chính xác, **truyền đồng hồ giả và bộ điều phối tick** sẽ đáng tin hơn việc đọc realtime trong coroutine.

## 10. Kiểm thử Task/async bằng tín hiệu hoàn tất do test nắm giữ

Một tác vụ bất đồng bộ có ít nhất bốn khả năng:

1. **Thành công:** kết quả hợp lệ và vẫn đúng scene/yêu cầu.
2. **Thất bại:** tải lỗi, parse lỗi hoặc exception.
3. **Bị hủy:** người dùng hủy thao tác/đóng panel/chuyển scene.
4. **Trả về muộn:** yêu cầu A bắt đầu trước B nhưng B đã trở thành yêu cầu mới nhất.

Không nên viết unit test chờ `Task.Delay(2000)` hay gọi server thật. Thay vào đó, sử dụng `TaskCompletionSource` làm “cổng” do test quyết định thời điểm hoàn tất. Luồng nghiệp vụ được tách khỏi Unity API để có thể kiểm tra thứ tự mà không phụ thuộc frame.

### Service thuần C#: chỉ yêu cầu còn hiện hành mới được commit

Tạo file **`AsyncCommitGate.cs`** trong runtime code:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public sealed class AsyncCommitGate
{
    private int generation;
    public bool IsReady { get; private set; }

    public async Task RunAsync(
        Func<Task> work,
        CancellationToken cancellation)
    {
        if (work == null)
            throw new ArgumentNullException(nameof(work));

        int thisRequest = ++generation;
        IsReady = false;

        // Trong ứng dụng thật, work là bước tải dữ liệu đã tách
        // khỏi logic áp scene/GameObject. Lỗi của work được đẩy ra.
        await work();

        // Sau await, kiểm tra lại vòng đời và quyền commit.
        cancellation.ThrowIfCancellationRequested();
        if (thisRequest != generation)
            return; // Kết quả cũ không được thay thế kết quả mới.

        IsReady = true;
    }

    public void Invalidate()
    {
        ++generation;
        IsReady = false;
    }
}
```

**Hợp đồng:** service này giả định tất cả thao tác lên `generation`/`IsReady` được điều phối trên **cùng một luồng hoặc ngữ cảnh tuần tự** (thường là main thread của Unity). Nó **không** là một bộ điều phối thread-safe tổng quát. Nếu muốn dùng đồng thời nhiều thread, cần cơ chế đồng bộ riêng. Nó cũng chỉ quản lý trạng thái sẵn sàng, chưa lưu một payload để áp lên GameObject.

### EditMode tests: success, cancel, stale result

Tạo file **`AsyncCommitGateTests.cs`** trong test assembly EditMode:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using NUnit.Framework;

public sealed class AsyncCommitGateTests
{
    [Test]
    public async Task Completion_CommitsCurrentRequest()
    {
        var gate = new AsyncCommitGate();
        var signal = new TaskCompletionSource<bool>();

        Task operation = gate.RunAsync(
            () => signal.Task, CancellationToken.None);

        Assert.IsFalse(gate.IsReady);
        signal.SetResult(true); // Không chờ I/O hay thời gian thực.
        await operation;
        Assert.IsTrue(gate.IsReady);
    }

    [Test]
    public async Task OlderRequest_CannotOverwriteNewerOne()
    {
        var gate = new AsyncCommitGate();
        var older = new TaskCompletionSource<bool>();
        var newer = new TaskCompletionSource<bool>();

        Task oldTask = gate.RunAsync(
            () => older.Task, CancellationToken.None);
        Task newTask = gate.RunAsync(
            () => newer.Task, CancellationToken.None);

        older.SetResult(true);
        await oldTask;
        Assert.IsFalse(gate.IsReady);

        newer.SetResult(true);
        await newTask;
        Assert.IsTrue(gate.IsReady);
    }

    [Test]
    public async Task CancelledRequest_DoesNotCommit()
    {
        var gate = new AsyncCommitGate();
        var signal = new TaskCompletionSource<bool>();
        using (var cts = new CancellationTokenSource())
        {
            Task operation = gate.RunAsync(
                () => signal.Task, cts.Token);

            cts.Cancel();
            signal.SetResult(true);

            Assert.ThrowsAsync<OperationCanceledException>(
                async () => await operation);
            Assert.IsFalse(gate.IsReady);
        }
    }

    [Test]
    public void Failure_IsNotMistakenForSuccess()
    {
        var gate = new AsyncCommitGate();
        var signal = new TaskCompletionSource<bool>();

        Task operation = gate.RunAsync(
            () => signal.Task, CancellationToken.None);

        signal.SetException(new InvalidOperationException("Fake failure"));
        Assert.ThrowsAsync<InvalidOperationException>(
            async () => await operation);
        Assert.IsFalse(gate.IsReady);
    }
}
```

Những test này **không phụ thuộc mạng, không Sleep, không chờ vài frame**. Mỗi tác vụ chỉ được hoàn tất khi test gọi `SetResult` hoặc `SetException`, nên dễ tạo kịch bản **A hoàn tất sau B** hay **hủy trước lúc có kết quả**. Với các test đã hoàn tất đồng bộ ở đây, `Assert.ThrowsAsync` kiểm tra đúng loại ngoại lệ từ `Task`; trong test khác, hãy bảo đảm không chặn Unity main thread bằng `Task.Wait()`/`.Result` đối với tác vụ cần quay về Unity SynchronizationContext.

**Một hạn chế cần hiểu:** `CancellationToken` trong ví dụ được kiểm tra **sau khi `work()` kết thúc**. Gọi `Cancel()` không tự ép một hoạt động tải bất kỳ dừng tức thì nếu chính hoạt động đó không hỗ trợ hủy. Đây là lý do cần **truyền token xuống I/O/SDK có hỗ trợ**, đồng thời vẫn kiểm tra `generation` để bỏ kết quả về muộn.

## 11. Async trong MonoBehaviour: tránh áp kết quả sau khi scene đã mất

Ví dụ một menu chọn level gọi tải dữ liệu bất đồng bộ. Người chơi chọn Level A, ngay sau đó chọn Level B, hoặc đóng menu. Dù request A đã được gửi đi, **A không còn quyền áp dữ liệu** lên scene khi B là lựa chọn hiện hành.

Quy trình nên có:

```mermaid
flowchart TD
    A["Bắt đầu request, tạo token + generation"] --> B["AsyncOperation / network / Addressables"]
    B --> C{"Request có bị hủy?"}
    C -->|Có| X["Không commit, cleanup"]
    C -->|Không| D{"Scene/owner còn sống và version mới nhất?"}
    D -->|Không| X
    D -->|Có| E["Validate dữ liệu + apply trên main thread"]
    E --> F["Release handle đúng vòng đời"]
```

Điểm quan trọng:

- **`OnDisable`/`OnDestroy`:** hủy token hoặc vô hiệu hóa generation khi panel/owner không còn được dùng. Dọn references, callback và resource theo API của hệ tải.
- **Sau mỗi `await`:** kiểm tra lại cancellation, owner/scene và request version. Trạng thái có thể thay đổi trong thời gian chờ.
- **Unity API:** đụng `GameObject`, `Transform`, `SceneManager`, UI hoặc `UnityEngine.Object` trên **main thread**; không gọi bừa từ `Task.Run`/thread pool.
- **`async void`:** hạn chế trong luồng nghiệp vụ vì caller không thể await/nhận exception như `Task`. Handler sự kiện Unity đôi khi phải là void nhưng nên gọi một `async Task` bên trong và xử lý lỗi tường minh.
- **AsyncOperation:** `isDone`, `progress` và thời điểm scene activation có semantics riêng; `progress = 0.9` không phải bằng chứng scene đã active. Không chờ scene đúng bằng một số frame cố định.
- **Addressables:** quản lý `AsyncOperationHandle` và Release theo hợp đồng; việc test “đã có kết quả” không thay việc kiểm tra vòng đời asset.

**Không cập nhật GameObject sau khi scene unload chỉ vì Task đã thành công.** Một request thành công nhưng đã **hết hiệu lực với UI hiện tại** vẫn phải bị bỏ qua an toàn. Không dùng kiểm tra “`this != null`” là biện pháp duy nhất: object vẫn tồn tại nhưng request có thể đã bị thay thế.

## 12. Thiết kế test không flaky: giới hạn chờ và khôi phục môi trường

Một test flaky là test cho kết quả khác nhau khi **đầu vào không đổi**, thường do lịch chạy, trạng thái còn sót hoặc thời điểm bất định. Không nên che nó bằng `WaitForSeconds(5f)` hay tăng timeout vô hạn.

| Mùi lỗi test | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Chỉ thất bại trên CI | Frame schedule, platform, tốc độ máy, thứ tự test. | Fake clock, manual step, điều kiện chờ có giới hạn. |
| Test A chạy riêng đạt, chạy sau B thất bại | B để lại `Time.timeScale`, layer settings hoặc object. | Setup/teardown, khôi phục globals, sandbox scene. |
| Đợi `yield return null` 10 lần nhưng collider chưa chạm | Số frame render không bằng số fixed steps. | WaitForFixedUpdate có bound hoặc PhysicsScene.Simulate. |
| Test đang Pause bị treo | Dùng `WaitForSeconds` hoặc WaitForFixedUpdate làm timeout. | Dùng unscaled time và cleanup. |
| Network test đôi lúc timeout | Phụ thuộc mạng/backend ngoài test. | Stub/fake service trong unit; integration mạng ở suite riêng. |
| Async test “đậu” dù callback hỏng | Không await Task, assertion chạy trước callback. | Await và kiểm tra trạng thái/exception đúng chỗ. |
| Test thất bại nhưng scene test còn mở | Không unload/Destroy sau failure. | `[TearDown]`, `[UnityTearDown]` và ownership rõ. |
| Giá trị physics sai lệch rất nhỏ | Floating point/solver khác theo backend. | Dùng tolerance; chỉ assert hành vi cần thiết. |
| Test tự thay global rồi không trả | Thiếu `finally`/teardown. | Lưu trạng thái ban đầu, khôi phục trong cleanup. |

### Nguyên tắc timeout theo môi trường

**Logic thuần:** không có timeout dựa vào thời gian thực; hãy kiểm tra bằng dữ liệu giả và signal. **Unity coroutine/scene integration:** có thể dùng thời gian thực hoặc số fixed steps **có giới hạn**, đồng thời in điều kiện đã chờ. **External network integration:** dùng deadline/retry tách biệt, chạy trong suite riêng, ghi rõ đây không phải unit test deterministic.

Một assertion tốt nói **chuyện gì sai**:

```csharp
Assert.IsTrue(landed,
    "Player chưa đáp đất trong 100 fixed steps; " +
    "kiểm tra Collider, layer và simulation mode.");
```

Đừng chỉ log `"Test failed"` rồi coi đó là kiểm thử tự động: Test Runner cần báo **fail** bằng assertion/exception khi kết quả không đúng.

## 13. Đo và gỡ lỗi trên Editor/Player

Kiểm thử có điều khiển không thay thế việc đo **trên build thực tế**. Cùng một bài physics/async có thể chịu ảnh hưởng khác nhau khi chạy PC, Android, iOS hoặc WebGL.

| Công cụ | Khi hữu ích | Không nên suy ra |
| --- | --- | --- |
| **Unity Test Runner** | Chạy và phân nhóm EditMode/PlayMode, xem assertion và stack trace. | Mọi thiết bị đích đều cư xử giống Editor. |
| **Unity Profiler (CPU/Timeline)** | Xem FixedUpdate, Physics.Simulate, scripting, GC, async callbacks. | Mọi frame chậm đều do physics. |
| **Physics Debug Visualization** | Kiểm tra collider, contact và layer trong scene. | Hiển thị gizmo đồng nghĩa contact callback đã chạy. |
| **Player log / Development Build** | Tìm lỗi chỉ xảy ra trên nền tảng đích, exception, thiếu scene/asset. | Log quá nhiều không có overhead. |
| **Frame Debugger / GPU Profiler** | Phân tích render/VFX khi test có hình ảnh; GPU-bound hay CPU-bound. | Thời gian GPU cho biết callback physics nào sai. |
| **Test doubles/fakes** | Giả lập timeout, exception, kết quả trả muộn theo kịch bản. | API thật luôn xử lý dữ liệu y hệt fake. |

### Ghi dấu để tái hiện lỗi

Ở một lỗi khó tái hiện, có thể log **test seed**, tên scene, Unity version, platform/build, timestep và trình tự request:

```text
[TEST_CASE] FallingBody3D / fixedStep=0.02 / steps=120
[ASYNC] request=A started, generation=1
[ASYNC] request=B started, generation=2
[ASYNC] request=A completed → ignored as stale
[ASYNC] request=B completed → committed
```

Đây là **log minh họa**, không phải kết quả benchmark thực tế. Khi dùng random input hoặc spawn positions, **cố định seed** cho test tái hiện rồi dùng một suite khác để thử nhiều seed. Tránh lấy giờ hiện tại, random không được lưu seed hoặc trật tự duyệt object không xác định làm nguồn logic kiểm thử.

## 14. Bài thực hành: Physics–Time–Async Lab

**Bối cảnh:** game hành động 3D Unity có quả cầu rơi lên sàn, nhân vật đánh theo cooldown **0,5 giây**, giao diện Pause và menu tải level bất đồng bộ. Mục tiêu là có ít nhất một ca kiểm thử cho **mỗi nhóm rủi ro**, không dựa vào FPS hay mạng thực.

**Thông số cho bài thực hành:**

| Phần | Dữ kiện |
| --- | --- |
| Physics 3D | Sàn có mặt trên ở `y = 0`; cầu bán kính `0,5` bắt đầu ở `y = 2`. |
| Simulation | Bước `0,02 s`, chạy tối đa **120 bước**, gia tốc xuống `9,81 units/s²`, body không dùng gravity mặc định. |
| Cooldown | `0,5 s`; thử mốc thời gian `10,00`, `10,49`, `10,50`, `10,99`, `11,00`. |
| Pause | `Time.timeScale = 0`, menu đợi `0,05 s` theo unscaled time. |
| Async | Request A và B có signal độc lập; A hoàn tất trước/sau B tùy test; có case cancel. |
| Môi trường | EditMode tests cho logic, PlayMode tests cho Unity physics/coroutine; một lượt Player trên thiết bị đích để xác minh tích hợp. |

### Phần A — test thời gian thuần

1. Tạo `CooldownGate` và `CooldownGateTests`; chạy trong EditMode.
2. Xác nhận lần đánh ở `10,00` được chấp nhận, `10,49` bị từ chối và `10,50` được chấp nhận.
3. Thử `Reset()` và một khoảng thời gian âm; kiểm tra exception hợp lý.
4. Trong gameplay demo, quyết định cooldown bị Pause ảnh hưởng hay không; chọn **một** nguồn thời gian và ghi rõ lý do.

### Phần B — physics được mô phỏng kiểm soát

5. Tạo `IsolatedPhysicsSceneTests`, dùng local Physics 3D scene, vật lý tự bước qua `PhysicsScene.Simulate(0.02f)`.
6. Xác nhận sau 120 bước cầu ổn định sát mặt sàn (trong khoảng kiểm thử), không so sánh float tuyệt đối.
7. Thử cố ý bỏ collider sàn trong **một bản test riêng**: test phải báo failure có ý nghĩa, không tự “sửa” bằng tăng bước mãi mãi.
8. Với scene gameplay thật, thêm một ca PlayMode dùng `WaitForFixedUpdate` để kiểm tra callback collision/trigger; có giới hạn số bước và teardown.

### Phần C — Pause và hành vi async

9. Chạy `PauseTimingTests` và xác nhận `WaitForSecondsRealtime` hoàn tất khi gameplay đang Pause; cuối test TimeScale được trả về trước đó.
10. Chạy `AsyncCommitGateTests` với các case success, cancelled, stale result và failure — **không dùng `Task.Delay` hay network**.
11. Tạo một tình huống A bắt đầu, B bắt đầu, **A hoàn tất trước B**: kết quả A không được commit. Sau khi B hoàn tất, B trở thành trạng thái sẵn sàng.
12. Tạo tình huống user đóng menu giữa request: gọi `Invalidate()` và hủy token phù hợp; request về muộn không được áp vào UI/scene.
13. Tích hợp thử với scene load hoặc Addressables riêng theo pipeline dự án; xác minh cleanup handle/scene và exception khi data không có.

### Phần D — báo cáo

| Ca thử | Chạy ở đâu | Kết quả cần ghi |
| --- | --- | --- |
| Cooldown tại mốc 10,49/10,50 | EditMode | Reject/Accept đúng ranh giới. |
| Cầu rơi lên sàn sau 120 bước | PlayMode local PhysicsScene | Vị trí `y` trong khoảng và teardown sạch. |
| WaitForSecondsRealtime khi Pause | PlayMode | Coroutine kết thúc, TimeScale phục hồi. |
| Async thành công | EditMode | `IsReady = true` chỉ sau signal. |
| Async request A stale | EditMode | A không commit; B là yêu cầu hiện hành. |
| Async bị cancel | EditMode | Task báo cancel; không commit. |
| Async lỗi | EditMode | Task báo exception; không thành công giả. |
| Scene unload khi request còn chờ | PlayMode/Player integration | Không áp dữ liệu vào object cũ; cleanup đúng. |

**Tiêu chí đạt:** các test dùng đúng phạm vi EditMode/PlayMode, có setup–assert–teardown, không chờ thời gian không giới hạn, không dùng mạng thật cho unit test, và lỗi được lặp lại với cùng dữ kiện. Những kết quả trên Player phải được ghi từ lần chạy thực tế, **không tự coi ví dụ code là bằng chứng đã kiểm thử thiết bị**.

**Bài mở rộng:** cho nhân vật sử dụng Rigidbody2D và một viên đạn nhanh. Thiết kế bộ test riêng kiểm tra `Collision Detection` và `FixedUpdate` trong Physics 2D; thay độ lớn fixed timestep từng ca có cleanup và ghi rõ liệu viên đạn có bỏ qua collider hay không. Không chuyển API 3D trong ví dụ sang 2D chỉ bằng cách thay tên lớp.

## 15. Ma trận sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Test collision thỉnh thoảng fail | Test phụ thuộc FPS, chưa đủ fixed steps, scene chứa object khác. | Local PhysicsScene/manual steps hoặc WaitForFixedUpdate với bound. |
| Vật xuyên collider khi nhanh | Detection mode, bước vật lý, độ dày collider, vận tốc. | Ca riêng cho tốc độ và collision mode; đo giới hạn thật. |
| Raycast sai ngay sau khi đổi Transform | Transform chưa sync với physics. | Dùng API Rigidbody phù hợp hoặc `Physics.SyncTransforms` trước truy vấn cần thiết. |
| Pause làm suite treo | `WaitForSeconds`/WaitForFixedUpdate trong khi timeScale = 0. | Dùng `WaitForSecondsRealtime`/unscaled deadline. |
| Chạy test sau làm physics khác đi | Không khôi phục `Time.fixedDeltaTime`, gravity hoặc simulation mode. | Lưu globals trước test, restore ở teardown. |
| Coroutine callback không chạy sau scene unload | Host bị Destroy/disable. | Thiết kế cleanup ở lifecycle, không chờ callback vĩnh viễn. |
| Async hoàn tất nhưng không cập nhật đúng scene | Kết quả A stale sau request B hoặc owner đã đóng. | Cancellation + generation check + main-thread apply. |
| Test async đứng mãi | `TaskCompletionSource` chưa được hoàn tất/hủy; không có bound. | Signal rõ trong test, deadline ở test harness. |
| Task lỗi nhưng test vẫn pass | Test không await/capture exception. | Assert exception đúng loại và kiểm tra state cuối. |
| Network unit test flaky | Dịch vụ thật timeout/quota hoặc mạng không ổn. | Fake/stub cho unit; external integration suite riêng. |
| Assert vị trí physics bằng số float chính xác | Solver/timestep/precision chênh lệch. | Dùng tolerance và hành vi mong muốn. |
| Test chỉ thành công khi chạy một mình | Global state, static caches, scene/objects còn sót. | Teardown, sandbox, kiểm tra isolation và thứ tự. |

## 16. Tự kiểm tra kiến thức

1. Thế nào là một kiểm thử physics/time/async **có kiểm soát**?
2. Vì sao `yield return null` không đồng nghĩa một bước `FixedUpdate`?
3. Khi nào ưu tiên **EditMode [Test]** và khi nào cần **PlayMode [UnityTest]**?
4. `Time.deltaTime` khác `Time.unscaledDeltaTime` ở điểm nào khi `timeScale = 0`?
5. Vì sao cooldown trong bài nhận `nowSeconds` thay vì tự đọc `Time.time`?
6. `PhysicsScene.Simulate(0.02f)` có tự gọi một lượt `FixedUpdate` của mọi MonoBehaviour không?
7. Sau khi đổi Transform của Collider rồi raycast, tại sao đôi khi cần `Physics.SyncTransforms`?
8. Vì sao Physics 3D test không đủ chứng minh Rigidbody2D/Collider2D chạy đúng?
9. Test coroutine khi Pause nên dùng `WaitForSeconds` hay `WaitForSecondsRealtime` để chờ theo thời gian thật?
10. `TaskCompletionSource` giúp mô phỏng trường hợp async nào mà không cần mạng?
11. CancellationToken có tự dừng một SDK request không hỗ trợ hủy không?
12. Vì sao một kết quả async **thành công** vẫn có thể không được áp lên scene?
13. Teardown nên khôi phục những tài nguyên/trạng thái nào?
14. Khi nào cần một lượt kiểm chứng trên Player dù EditMode/PlayMode tests đều đạt?

**Gợi ý tự đối chiếu:**

1. Test tự điều khiển input, bước tiến, kết quả, chờ/timeout và cleanup để có thể tái hiện.
2. Render frames và fixed physics steps là hai nhịp khác nhau, số bước mỗi frame có thể là 0/nhiều.
3. EditMode cho logic thuần; PlayMode cho engine lifecycle, physics, coroutine và scene.
4. `deltaTime` chịu timeScale còn `unscaledDeltaTime` không; lúc Pause hai giá trị có thể khác rõ.
5. Để test kiểm tra mốc thời gian chính xác mà không cần Sleep và không bị tác động FPS.
6. **Không.** Manual Simulate bước physics riêng, không giả lập toàn bộ player loop.
7. Trạng thái physics cần được đồng bộ sau chỉnh Transform để truy vấn thấy vị trí mới theo policy engine.
8. Hệ 2D và 3D có component, physics scene và callback riêng.
9. `WaitForSecondsRealtime`; scaled wait có thể không hoàn tất khi timeScale bằng 0.
10. Thành công, exception, cancel, hoàn tất A/B theo thứ tự tùy test, không phụ thuộc I/O.
11. **Không.** Request cần tự hỗ trợ token/cancel, và tầng nhận kết quả vẫn phải kiểm tra vòng đời.
12. Request có thể stale sau lựa chọn mới, đã bị hủy hoặc owner/scene không còn hợp lệ.
13. Scene/GameObject do test tạo, TimeScale/FixedDeltaTime/gravity/simulation mode nếu đã thay, subscriptions và handles.
14. Khi tính tương thích, performance, IL2CPP, tải tài nguyên hoặc hành vi thiết bị đích có thể khác Editor.

**Kết luận:** kiểm thử Unity đáng tin không dựa vào “đợi lâu hơn” mà dựa vào **tách logic khỏi thời gian thực**, **điều khiển bước vật lý**, **mô phỏng kết quả async** và **kiểm soát vòng đời dữ liệu**. Hãy dùng fake clock cho cooldown, PhysicsScene độc lập cho tương tác vật lý có thể lặp lại, PlayMode cho coroutine/lifecycle và cancellation cùng generation check để loại kết quả trả muộn. Khi tất cả bài test có assert rõ, thời hạn chờ và teardown sạch, việc gỡ lỗi scene, nhân vật, physics và quy trình tải tài nguyên trong Unity sẽ nhanh và đáng tin hơn trên thiết bị đích.
