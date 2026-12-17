# Duy trì khả năng kiểm thử khi dự án và nhóm phát triển mở rộng

> **Chương:** Kiến trúc mã  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **khả năng kiểm thử (testability)** phải được thiết kế cùng kiến trúc, đặc biệt khi số lượng lập trình viên, scene, prefab và hệ thống gameplay tăng lên.
2. Tách **luật nghiệp vụ/gameplay thuần C#** khỏi những thành phần phụ thuộc trực tiếp vào `MonoBehaviour`, `Time`, scene, vật lý và giao diện Unity.
3. Viết kiểm thử đơn vị bằng **NUnit/Edit Mode** và kiểm thử tích hợp cơ bản bằng **Unity Test Framework/Play Mode**, hiểu giới hạn của từng tầng.
4. Sử dụng interface, dependency injection và đối tượng giả có kiểm soát để kiểm tra thời gian, xác suất hoặc dữ liệu mà không phụ thuộc vào Play Mode.
5. Tổ chức **assembly definition**, thư mục test, prefab/scene thử nghiệm và quy tắc cộng tác để giảm xung đột khi nhiều người cùng phát triển.
6. Thiết lập các tiêu chí review, CI, kiểm thử hồi quy và đo hiệu năng trên thiết bị đích để kiểm thử tiếp tục hữu ích khi quy mô dự án lớn hơn.

## 1. Vấn đề khi dự án lớn dần

Trong một nguyên mẫu Unity, một script `PlayerController` có thể vừa đọc input, thay đổi `Transform`, tính sát thương, gọi `AudioSource`, cập nhật HUD và tải scene. Khi chỉ có một người viết, kiểm tra bằng cách nhấn **Play** rồi thử thao tác đôi khi đủ để tìm lỗi hiển nhiên. Tuy nhiên, khi có hàng chục prefab, nhiều scene và các thành viên làm song song, mỗi thay đổi nhỏ có thể ảnh hưởng tới hệ thống tưởng như không liên quan.

Ví dụ: nhà thiết kế chỉnh một prefab kẻ địch để tăng máu. Script quản lý máu đồng thời điều khiển thanh máu và phát animation chết; một lập trình viên khác đổi UI; người thứ ba tối ưu hệ thống spawn. Nếu logic sát thương chỉ kiểm tra được khi mở đúng một scene, kéo đủ tham chiếu và đợi animation chạy, nhóm khó xác định liệu lỗi đến từ **quy tắc gameplay**, **cấu hình prefab** hay **vòng đời đối tượng**.

Những dấu hiệu kiến trúc khó kiểm thử:

- Muốn kiểm tra phép tính sát thương phải mở Scene, tạo Player, Camera, Canvas và AudioSource.
- Các class lấy phụ thuộc bằng `Find...` hoặc singleton toàn cục ở nhiều nơi; không thể thay bằng dữ liệu giả khi test.
- Kiểm thử phụ thuộc thứ tự chạy `Awake()` của những GameObject không được bảo đảm thứ tự.
- Một test thay đổi biến `static` khiến test tiếp theo thất bại, nhưng chạy từng test thì lại đạt.
- Scene/prefab thử nghiệm bị thay đổi bởi nhiều thành viên, gây xung đột merge và kết quả không nhất quán.
- Mọi lỗi chỉ được phát hiện khi chạy bản build cuối cùng, dẫn tới sửa lỗi gấp và kiểm thử hồi quy thủ công tốn thời gian.

**Khả năng kiểm thử tốt** nghĩa là có thể kiểm tra một quy tắc với ít phụ thuộc nhất, tái lập được điều kiện và quan sát được kết quả. Nó không có nghĩa mọi dòng code đều phải có unit test; mô hình vật lý, chất lượng hình ảnh và trải nghiệm âm thanh vẫn cần kiểm tra tích hợp, trực quan và trên thiết bị thật.

## 2. Kiến trúc phân lớp để phần quan trọng dễ kiểm thử

Một cách chia phù hợp với nhiều trò chơi Unity là phân biệt ba nhóm trách nhiệm:

| Lớp | Trách nhiệm | Ví dụ | Kiểm thử ưu tiên |
| --- | --- | --- | --- |
| **Domain / gameplay rules** | Quy tắc độc lập scene và engine khi có thể. | Máu, tính điểm, kinh tế vật phẩm, điều kiện thắng, cooldown, lựa chọn phần thưởng. | Unit test Edit Mode nhanh và xác định. |
| **Unity adapters / orchestration** | Nối luật với component, sự kiện vòng đời, input, physics, prefab và scene. | `MonoBehaviour`, `Rigidbody2D`, `SceneManager`, hệ thống spawn. | Play Mode hoặc integration test có GameObject thật. |
| **Presentation / infrastructure** | Hiển thị UI, animation, âm thanh, lưu dữ liệu, tải asset, kết nối nền tảng. | HUD, AudioSource, serializer, Addressables, thiết bị. | Integration test, kiểm tra trực quan và test trên bản build. |

```mermaid
flowchart TD
    IN[Input / va chạm / AI] --> AD[Unity adapter: MonoBehaviour]
    AD --> CORE[Domain: luật C# độc lập Unity]
    CORE --> RES[Kết quả hoặc event trạng thái]
    RES --> UI[HUD, animation, âm thanh]
    AD --> SCENE[Scene / Prefab / Physics]
    TEST[Unit test NUnit] -. kiểm tra trực tiếp .-> CORE
    PLAY[Play Mode tests] -. kiểm tra kết nối .-> AD
    BUILD[Build/device tests] -. xác minh tích hợp .-> UI
```

**Điểm mấu chốt:** chiều phụ thuộc nên đi từ thành phần chứa chi tiết Unity tới phần quy tắc ổn định, không để logic máu trực tiếp phụ thuộc vào `Slider`, `AudioSource` hoặc tên một scene. Các hệ thống ngoài có thể **gọi API** hoặc **đăng ký event** của domain. Khi đổi HUD từ UI Canvas sang công cụ khác, quy tắc tính máu vẫn có thể giữ nguyên.

Không phải lúc nào cũng cần tách ba assembly hay áp dụng một framework kiến trúc lớn. Với trò chơi nhỏ, giữ vài class C# thuần và các `MonoBehaviour` mỏng đã tạo khác biệt đáng kể. Tăng mức trừu tượng khi có **chi phí kiểm thử/thay thế phụ thuộc thực sự**, không tạo interface cho mọi lớp chỉ để tăng số lượng file.

## 3. Ví dụ có thể kiểm thử: chuyển luật máu sang lớp C# thuần

Giả sử nhân vật có 100 máu, nhận sát thương, hồi máu và phát thông báo khi chết. Nếu viết tất cả trong `MonoBehaviour` đồng thời điều khiển hiệu ứng, test quy tắc rất khó tách riêng. Ta bắt đầu bằng lớp **không dùng `UnityEngine`**.

### 3.1. Lớp luật gameplay: `HealthModel.cs`

```csharp
using System;

namespace Game.Health
{
    public sealed class HealthModel
    {
        public int MaxHealth { get; }
        public int CurrentHealth { get; private set; }

        public event Action<int, int> HealthChanged;
        public event Action Died;

        public HealthModel(int maxHealth)
        {
            if (maxHealth <= 0)
                throw new ArgumentOutOfRangeException(nameof(maxHealth));

            MaxHealth = maxHealth;
            CurrentHealth = maxHealth;
        }

        public bool TakeDamage(int amount)
        {
            if (amount <= 0 || CurrentHealth == 0) return false;

            int next = Math.Max(0, CurrentHealth - amount);
            if (next == CurrentHealth) return false;

            CurrentHealth = next;
            HealthChanged?.Invoke(CurrentHealth, MaxHealth);

            if (CurrentHealth == 0)
                Died?.Invoke();

            return true;
        }

        public bool Heal(int amount)
        {
            // Quy ước: không hồi sinh nếu máu đã bằng 0.
            if (amount <= 0 || CurrentHealth == 0) return false;

            int missingHealth = MaxHealth - CurrentHealth;
            int actualHeal = Math.Min(missingHealth, amount);
            if (actualHeal == 0) return false;

            CurrentHealth += actualHeal;
            HealthChanged?.Invoke(CurrentHealth, MaxHealth);
            return true;
        }
    }
}
```

`HealthModel` chỉ phụ thuộc vào thư viện C# cơ bản, nhận dữ liệu qua constructor và cho ra trạng thái/sự kiện có thể quan sát. Không cần GameObject, scene hay frame để kiểm tra:

- Máu mới tạo bằng `MaxHealth`.
- Sát thương dương làm giảm máu, không xuống dưới 0.
- Sát thương 0 hoặc âm không thay đổi trạng thái.
- Event `Died` chỉ phát khi máu vừa chuyển về 0.
- Hồi máu không vượt `MaxHealth`; theo quy ước ví dụ, không hồi sinh nhân vật đã chết.

Chính những **quy tắc có thể diễn đạt thành đầu vào–đầu ra** này là ứng viên tốt để viết unit test trước khi nối vào engine.

### 3.2. Lớp kết nối Unity: `HealthBehaviour.cs`

```csharp
using Game.Health;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class HealthBehaviour : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public HealthModel Model { get; private set; }

    private void Awake()
    {
        // Trường Inspector có thể bị thay bằng dữ liệu không hợp lệ;
        // bảo vệ đầu vào của core trong adapter.
        Model = new HealthModel(Mathf.Max(1, maxHealth));
    }

    public bool ApplyDamage(int amount)
    {
        return Model.TakeDamage(amount);
    }

    public bool RestoreHealth(int amount)
    {
        return Model.Heal(amount);
    }
}
```

`HealthBehaviour` là **component** gắn vào GameObject của nhân vật; nó giữ dữ liệu Inspector và tạo `HealthModel` trong `Awake()`. Các adapter khác như hệ thống va chạm sẽ gọi `ApplyDamage`, còn HUD có thể nhận tham chiếu `HealthBehaviour` và đăng ký `Model.HealthChanged` để cập nhật giao diện. Nếu script ngoài gọi `Model` **trước khi `Awake()` của instance hoàn tất**, mô hình có thể chưa được tạo. Khi có phụ thuộc khởi tạo giữa nhiều GameObject, hãy chủ động điều phối trong `Start()` hoặc qua phương thức `Initialize(...)`, không dựa vào thứ tự `Awake()` ngẫu nhiên.

**Lưu ý về vòng đời:** `HealthModel` là đối tượng C# bình thường, không tự có callback `OnEnable`/`OnDisable`. Nếu một UI đăng ký `HealthChanged`, UI cần hủy đăng ký đúng thời điểm; nếu nhân vật bị hủy và tạo lại do load scene hoặc object pooling, cần kết nối lại tới **model của instance mới**. Việc dùng `event` không tự quản lý vòng đời của subscriber.

## 4. Viết unit test NUnit trong Edit Mode

Unity Test Framework có thể chạy những kiểm thử NUnit trong **Edit Mode** mà không cần mô phỏng toàn bộ gameplay. Với `HealthModel`, người học có thể viết test trong một test assembly dành cho Editor, có tham chiếu tới assembly chứa `Game.Health`.

Ví dụ file **`HealthModelTests.cs`**:

```csharp
using System;
using Game.Health;
using NUnit.Framework;

public class HealthModelTests
{
    [Test]
    public void NewModel_StartsAtMaximumHealth()
    {
        var model = new HealthModel(100);

        Assert.AreEqual(100, model.CurrentHealth);
        Assert.AreEqual(100, model.MaxHealth);
    }

    [Test]
    public void Constructor_RejectsNonPositiveMaximum()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => new HealthModel(0));
    }

    [TestCase(1, 99)]
    [TestCase(30, 70)]
    [TestCase(150, 0)]
    public void Damage_ClampsHealthWithinLimits(int damage, int expected)
    {
        var model = new HealthModel(100);

        bool changed = model.TakeDamage(damage);

        Assert.IsTrue(changed);
        Assert.AreEqual(expected, model.CurrentHealth);
    }

    [Test]
    public void InvalidDamage_DoesNotRaiseEvent()
    {
        var model = new HealthModel(100);
        int changedCount = 0;
        model.HealthChanged += (_, __) => changedCount++;

        Assert.IsFalse(model.TakeDamage(0));
        Assert.IsFalse(model.TakeDamage(-5));
        Assert.AreEqual(100, model.CurrentHealth);
        Assert.AreEqual(0, changedCount);
    }

    [Test]
    public void Death_IsRaisedOnceEvenAfterFurtherDamage()
    {
        var model = new HealthModel(100);
        int deathCount = 0;
        model.Died += () => deathCount++;

        model.TakeDamage(100);
        model.TakeDamage(25);

        Assert.AreEqual(0, model.CurrentHealth);
        Assert.AreEqual(1, deathCount);
    }

    [Test]
    public void Heal_DoesNotExceedMaximum()
    {
        var model = new HealthModel(100);
        model.TakeDamage(30);

        Assert.IsTrue(model.Heal(50));
        Assert.AreEqual(100, model.CurrentHealth);
        Assert.IsFalse(model.Heal(10));
    }
}
```

Các test trên sử dụng **Arrange–Act–Assert**: tạo dữ liệu và trạng thái, gọi hành vi cần kiểm tra, rồi so sánh kết quả. `[TestCase]` giúp một quy tắc được kiểm tra với nhiều biên khác nhau mà không lặp lại toàn bộ mã. Sự kiện được đếm qua biến cục bộ để không phụ thuộc vào Canvas hoặc âm thanh.

**Chú ý:** `Test`/`TestCase` chạy với các giá trị và logic xác định; không dùng `Random.Range`, thời gian thực hoặc dữ liệu scene toàn cục nếu không thật sự cần. Nếu test thất bại, kết quả phải cho biết **quy tắc nào sai**, thay vì chỉ báo "Game Over không hiện".

### Những trường hợp còn nên bổ sung

Đối với `HealthModel`, nên cân nhắc thêm test: sát thương sau khi chết trả `false`, hồi máu sau khi chết không hồi sinh, event nhận đúng `(current, maximum)`, và `HealthChanged` không phát khi giá trị không đổi. Nếu quy tắc đổi thành **có hồi sinh**, phải cập nhật cả code lẫn test một cách có chủ ý; test không nên biến một hành vi cũ thành chân lý bất biến của trò chơi.

## 5. Kiểm thử tích hợp với MonoBehaviour trong Play Mode

Unit test thuần C# không kiểm chứng được việc component thật sự được Unity gắn đúng vào GameObject, `Awake()` chạy hay prefab có đủ tham chiếu. Với những vấn đề này, dùng **Play Mode test** hoặc test tích hợp có đối tượng Unity thật.

Ví dụ file `HealthBehaviourPlayModeTests.cs` đặt trong **Play Mode test assembly**:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public class HealthBehaviourPlayModeTests
{
    [UnityTest]
    public IEnumerator HealthBehaviour_CreatesModelAndProcessesDamage()
    {
        var gameObject = new GameObject("Health Test Player");
        var health = gameObject.AddComponent<HealthBehaviour>();

        // Đợi một frame để hoàn tất giai đoạn khởi tạo liên quan.
        yield return null;

        Assert.IsNotNull(health.Model);
        Assert.AreEqual(100, health.Model.CurrentHealth);
        Assert.IsTrue(health.ApplyDamage(25));
        Assert.AreEqual(75, health.Model.CurrentHealth);

        Object.Destroy(gameObject);
        yield return null;
    }
}
```

Test tạo GameObject tạm, gắn component bằng `AddComponent`, đợi frame rồi xác minh API public của adapter. `Destroy` được xử lý theo vòng đời Unity nên đoạn mẫu chờ thêm frame cho việc dọn dẹp. Ở bộ kiểm thử thực tế, nên đặt **cleanup trong phương thức teardown phù hợp** hoặc dùng `try/finally` khi test có nhiều bước có thể lỗi, để đối tượng tạm không còn sau khi một assertion thất bại.

Phân biệt ba mức kiểm tra:

| Loại | Cần Unity runtime/scene? | Phù hợp để bắt lỗi nào? | Không đủ để bảo đảm gì? |
| --- | --- | --- | --- |
| **Edit Mode unit test** | Thường không cần scene nếu test lớp thuần C#. | Luật máu, điểm, cooldown, xử lý dữ liệu, ranh giới tham số. | Va chạm thực, hiển thị và cấu hình prefab. |
| **Play Mode integration test** | Có thể tạo GameObject/component, chạy frame và các callback Unity. | Gắn script, vòng đời, trigger, scene loading, tương tác nhiều component. | Chất lượng hình ảnh/âm thanh hoặc hiệu năng của mọi thiết bị. |
| **Build/device smoke & performance test** | Chạy bản build trên nền tảng đích. | Cấu hình build, đầu vào, asset, frame time, bộ nhớ, đặc thù nền tảng. | Mọi lỗi logic; cần phối hợp với test ở các mức khác. |

Đối với kiểm thử va chạm, có thể tạo `Rigidbody2D`, `Collider2D`, bước mô phỏng rồi chờ `FixedUpdate`, nhưng phải điều khiển trạng thái vật lý cẩn thận: test dựa trên nhiều frame không nhất thiết tái lập nếu chưa chuẩn hóa vị trí, trọng lực, layer và chế độ mô phỏng. Đối với UI hoặc âm thanh, có thể xác nhận **API/sự kiện đã được gọi** bằng integration test; đánh giá cảm giác, bố cục và chất lượng vẫn cần xem/chơi bản build.

## 6. Đừng gắn chặt luật gameplay với thời gian, random và hệ thống toàn cục

Một nguyên nhân khiến test không ổn định là lớp quy tắc gọi trực tiếp `Time.time`, `Time.deltaTime`, `UnityEngine.Random`, `PlayerPrefs`, `SceneManager` hoặc `FindObjectOfType` khi thực hiện phép tính. Có trường hợp dùng trực tiếp hoàn toàn hợp lý ở adapter, nhưng nếu **quy tắc cần test độc lập**, nên đưa nguồn dữ liệu vào qua tham số hoặc interface.

### Ví dụ: inject đồng hồ để test cooldown

**`CooldownGate.cs` — logic độc lập Unity:**

```csharp
using System;

namespace Game.Combat
{
    public interface IClock
    {
        double Seconds { get; }
    }

    public sealed class CooldownGate
    {
        private readonly IClock clock;
        private readonly double cooldownSeconds;
        private double nextReadyAt;

        public CooldownGate(IClock clock, double cooldownSeconds)
        {
            this.clock = clock ?? throw new ArgumentNullException(nameof(clock));
            if (cooldownSeconds < 0 || double.IsNaN(cooldownSeconds)
                || double.IsInfinity(cooldownSeconds))
                throw new ArgumentOutOfRangeException(nameof(cooldownSeconds));

            this.cooldownSeconds = cooldownSeconds;
            nextReadyAt = double.NegativeInfinity;
        }

        public bool TryUse()
        {
            double now = clock.Seconds;
            if (now < nextReadyAt) return false;

            nextReadyAt = now + cooldownSeconds;
            return true;
        }
    }
}
```

Trong Unity, adapter có thể cung cấp giá trị `Time.time` qua interface:

```csharp
using Game.Combat;
using UnityEngine;

public sealed class UnityClock : IClock
{
    public double Seconds => Time.time;
}
```

Trong kiểm thử, thay bằng **fake clock** có thể điều khiển thời gian mà không phải đợi thật:

```csharp
using Game.Combat;
using NUnit.Framework;

public class CooldownGateTests
{
    private sealed class FakeClock : IClock
    {
        public double Seconds { get; set; }
    }

    [Test]
    public void Cooldown_BlocksUntilElapsed()
    {
        var clock = new FakeClock { Seconds = 0 };
        var gate = new CooldownGate(clock, 2.0);

        Assert.IsTrue(gate.TryUse());

        clock.Seconds = 1.5;
        Assert.IsFalse(gate.TryUse());

        clock.Seconds = 2.0;
        Assert.IsTrue(gate.TryUse());
    }
}
```

Một test có thể kiểm tra **2 giây cooldown trong vài lời gọi phương thức**, thay vì phụ thuộc thời gian thật, tốc độ máy hoặc độ dài frame. Cùng nguyên tắc áp dụng cho nguồn xác suất (`IRandomSource`), lưu dữ liệu (`ISaveStore`), chọn mục tiêu (`ITargetProvider`) hoặc truy xuất cấu hình khi chúng ảnh hưởng trực tiếp tới luật cần kiểm tra.

**Không lạm dụng abstraction:** nếu một component chỉ xoay đối tượng trang trí với `Time.deltaTime`, không cần lập tức tạo `IClock`, `IRenderer`, `ITransform` cho mọi API Unity. Hãy đưa interface vào những **ranh giới biến động hoặc khó kiểm soát khi test**.

## 7. Dependency injection trong Unity mà không phụ thuộc quá nhiều framework

**Dependency injection (DI)** nghĩa là một thành phần **nhận phụ thuộc từ bên ngoài** thay vì tự động tìm hoặc tạo mọi thứ mà nó cần. Unity hỗ trợ nhiều mức DI đơn giản:

| Cách nối | Ưu điểm | Điểm cần kiểm soát |
| --- | --- | --- |
| `[SerializeField] private ...` | Designer nối trực quan trong Inspector; dễ xem trên prefab/scene instance. | Phải xác thực `null`, sai scene, tham chiếu tới instance bị dỡ. |
| Constructor của lớp C# thuần | Phụ thuộc bắt buộc và dễ thay bằng fake trong unit test. | `MonoBehaviour` không nên được tạo bằng `new` hay constructor để đặt phụ thuộc gameplay. |
| Phương thức `Initialize(...)` hoặc `Bind(...)` | Nối sau khi `Instantiate`; phù hợp với UI, spawn và scene additive. | Cần xác định trình tự khởi tạo, xử lý gán lại và từ chối dùng trước khi sẵn sàng. |
| Event / interface | Giảm hiểu biết trực tiếp về người nhận; cho phép nhiều listener. | Cần quản lý vòng đời đăng ký và hủy đăng ký. |
| Service locator/singleton | Truy cập thuận tiện vào hệ thống dùng chung. | Có nguy cơ ẩn phụ thuộc, khó thay thế trong test và gây trạng thái toàn cục. |

Ví dụ một `HealthBarPresenter` nên có phương thức `Bind(HealthBehaviour target)` do bộ điều phối gọi sau khi tạo Player và HUD. Presenter hủy đăng ký khỏi `target.Model` cũ, đăng ký model mới và đồng bộ giá trị hiện tại. Nó không cần `GameObject.Find("Player")` trong mỗi `Update()`.

Một nguyên tắc đáng giữ khi nhóm tăng quy mô là **khai báo rõ thành phần nào có trách nhiệm lắp ghép**. Ví dụ `LevelBootstrapper` chịu trách nhiệm tạo prefab và nối tham chiếu, còn `HealthModel` không biết gì về scene. Nếu mọi class đều tự tìm mọi hệ thống, sẽ khó xác định ai phải sửa khi kiến trúc thay đổi.

## 8. Tổ chức code và test assembly với Assembly Definition

Unity cho phép chia script thành các **assembly** bằng asset `.asmdef`. Khi dự án lớn, phân chia hợp lý giúp làm rõ hướng phụ thuộc, tăng khả năng tái sử dụng logic và có thể giảm phạm vi biên dịch lại trong một số trường hợp. Không nên tạo quá nhiều assembly nhỏ không có ranh giới rõ, vì việc quản lý tham chiếu sẽ phức tạp hơn.

Một cấu trúc minh họa:

```text
Assets/
└─ Game/
   ├─ Domain/
   │  ├─ Game.Domain.asmdef
   │  ├─ HealthModel.cs
   │  └─ CooldownGate.cs
   ├─ Runtime/
   │  ├─ Game.Runtime.asmdef
   │  ├─ HealthBehaviour.cs
   │  ├─ UnityClock.cs
   │  └─ LevelBootstrapper.cs
   ├─ UI/
   │  ├─ Game.UI.asmdef
   │  └─ HealthBarPresenter.cs
   └─ Tests/
      ├─ EditMode/
      │  ├─ Game.EditModeTests.asmdef
      │  ├─ HealthModelTests.cs
      │  └─ CooldownGateTests.cs
      └─ PlayMode/
         ├─ Game.PlayModeTests.asmdef
         └─ HealthBehaviourPlayModeTests.cs
```

Hướng tham chiếu đề xuất:

```mermaid
flowchart LR
    D[Game.Domain]
    R[Game.Runtime] --> D
    U[Game.UI] --> D
    U --> R
    E[Game.EditModeTests] --> D
    P[Game.PlayModeTests] --> R
    P --> D
```

Các assembly test tham chiếu tới assembly chứa mã cần test, **không để mã gameplay phụ thuộc ngược vào test hoặc vào `NUnit.Framework`**. Nếu có nhiều hệ thống tích hợp, tránh vòng phụ thuộc `Game.Runtime` → `Game.UI` → `Game.Runtime`. Có thể thay bằng event, interface thuộc một assembly hợp đồng hoặc bộ điều phối riêng.

### Thiết lập với Unity Test Framework

1. Kiểm tra dự án có **Test Framework** phù hợp thông qua Package Manager hoặc tính năng Test Runner của phiên bản Unity đang dùng.
2. Mở **Test Runner** (tên/vị trí cửa sổ có thể thay đổi theo phiên bản), tạo **Edit Mode Test Assembly Folder** và **Play Mode Test Assembly Folder** bằng thao tác mà Test Runner hỗ trợ, hoặc cấu hình test assembly definition đúng cách.
3. Tạo các `.asmdef` cho mã runtime/domain nếu dự án cần chia assembly; thêm **Assembly Definition References** từ test assembly tới assembly được kiểm tra.
4. Đảm bảo test assembly được đánh dấu là **test assembly** và tham chiếu NUnit/Test Runner cần thiết theo cấu hình của phiên bản Test Framework; đừng đưa test assembly vào hệ thống runtime của bản build phát hành.
5. Chạy nhóm Edit Mode trước để kiểm tra luật; tiếp theo chạy Play Mode để kiểm tra adapter và GameObject. Xác nhận Test Runner hiển thị tên và kết quả từng test.

**Điểm dễ nhầm:** chỉ tạo thư mục tên `Tests` hoặc `EditMode` chưa bảo đảm Unity đã nhận các test nếu cấu hình assembly không đúng. Ngược lại, file script nằm ngoài asmdef thường thuộc assembly mặc định như `Assembly-CSharp`, có những quy tắc tham chiếu khác. Khi tách mã sang asmdef, hãy kiểm tra hướng tham chiếu thay vì sửa bằng cách copy cùng một class sang nhiều assembly.

## 9. Chiến lược kiểm thử theo rủi ro, không theo số lượng test

Một bộ test có giá trị phải giúp phát hiện lỗi thực tế và cho nhóm biết nơi sửa. Phân loại theo rủi ro giúp tránh việc có hàng trăm unit test rất xanh nhưng luồng chơi chính vẫn hỏng.

| Hệ thống | Unit/Edit Mode | Integration/Play Mode | Build/device |
| --- | --- | --- | --- |
| Máu, sát thương, điểm | Giới hạn biên, bất biến trạng thái, điều kiện thắng/thua. | Script nhận sát thương và phát đúng event, HUD đổi đúng giá trị. | Trạng thái hiển thị chính xác trong trận thật. |
| Nhân vật và va chạm | Luật tính tốc độ/nhảy nếu đã tách khỏi physics. | `Collider2D`/`Rigidbody2D`, trigger, layer và callback. | Cảm giác điều khiển, độ ổn định frame, input trên thiết bị. |
| Prefab và spawn | Quy tắc số lượng, lựa chọn loại enemy, cooldown. | `Instantiate`, tham chiếu Inspector, hủy/pooling và reset state. | Chi phí CPU/memory khi sinh nhiều đối tượng. |
| Scene và save | Quy tắc chuyển trạng thái, validate dữ liệu lưu. | Nạp/dỡ scene, listener, nối lại Player/HUD. | Asset hiện diện trong build, dữ liệu khôi phục đúng trên nền tảng đích. |
| UI, hình ảnh và âm thanh | Giá trị hiển thị/định dạng dữ liệu khi tách được. | Binder, sự kiện, Canvas và `AudioSource` cơ bản. | Bố cục nhiều tỷ lệ màn hình, chất lượng nghe nhìn, GPU time. |

Đối với thay đổi nhỏ về quy tắc thuần C#, Edit Mode unit test thường mang lại phản hồi nhanh nhất. Đối với prefab mới hoặc hệ thống vật lý, chỉ có unit test không chứng minh GameObject được gắn đủ thành phần. Đối với bản phát hành, không thể thay thế việc **chạy build trên thiết bị đích** bằng kết quả test trong Editor.

### Ranh giới và trường hợp âm (negative cases)

Một quy tắc thường hỏng ở **giá trị biên**, không phải tình huống đẹp. Ví dụ cần thử lượng sát thương `0`, âm, đúng bằng máu còn lại và lớn hơn máu; không chỉ thử `10` khi máu là `100`. Với hệ thống spawn, kiểm tra prefab `null`, danh sách trống, scene không tồn tại, đối tượng bị dỡ và yêu cầu spawn khi đang thay màn.

Khi gặp lỗi ở sản phẩm thật, hãy viết một test **tái hiện lỗi** ở lớp thấp nhất có thể: nếu lỗi là `TakeDamage(150)` làm máu thành số âm, test unit là đủ; nếu lỗi là `HealthBarPresenter` không hủy đăng ký khi đổi Player, phải có integration test hoặc bài test thủ công thể hiện vòng đời.

## 10. Làm cho test xác định và độc lập với nhau

Một bộ test **flaky** là bộ test khi thì đạt khi thì thất bại dù mã sản phẩm không đổi. Nếu nhóm bỏ qua kết quả vì test thường xuyên chập chờn, lợi ích kiểm thử giảm rất nhanh.

Các nguồn gây flaky test trong Unity:

- **Thời gian frame:** so sánh giá trị gần đúng nhưng đòi độ chính xác tuyệt đối; `yield return null` không có nghĩa một khoảng thời gian thực cố định.
- **Random:** dùng nguồn ngẫu nhiên không cấp seed hoặc không inject, mỗi lần chạy cho dữ liệu khác.
- **Global/static state:** test A để lại singleton, event static hoặc trạng thái `PlayerPrefs`; test B nhận trạng thái không mong muốn.
- **Scene và GameObject tồn dư:** test tạo nhiều đối tượng nhưng không `Destroy` hoặc không reset scene sau khi xong.
- **Tài nguyên/thiết bị:** test phụ thuộc máy có GPU cụ thể, đường dẫn cục bộ, dịch vụ mạng hoặc asset không được đưa vào build.
- **Thứ tự callback:** dựa vào `Awake` của một GameObject bất kỳ luôn chạy trước một GameObject khác.

Để giảm rủi ro: tạo dữ liệu mới trong từng test, dùng fake clock/random, kiểm tra kết quả qua API rõ ràng, chờ đúng điều kiện thay vì ngủ thời gian tuỳ ý, cleanup GameObject và bỏ đăng ký listener đã tạo. Test tích hợp dùng asset hoặc scene mẫu **nhỏ, có chủ sở hữu**, được giữ ổn định; đừng dùng scene gameplay lớn đang được thiết kế lại hàng ngày nếu không cần.

### Khi nào test cần phụ thuộc nội dung scene thật?

Nên có một số **smoke test** với prefab/scene thật để xác minh lỗi cấu hình: thiếu Collider, thiếu prefab trong build, một tham chiếu `SerializeField` bị mất, hoặc hai AudioListener cùng hoạt động. Tuy nhiên, loại test này nên có mục đích riêng và báo thông tin đối tượng/scene rõ ràng. Phần lớn luật gameplay vẫn nên được kiểm tra bằng các lớp C# nhỏ, độc lập nội dung scene.

## 11. Quy tắc cộng tác khi có nhiều người viết mã và nội dung

Khi dự án mở rộng, vấn đề không chỉ là **viết được test** mà là **giữ chúng đáng tin khi có nhiều thay đổi đồng thời**.

### Hợp đồng giữa các thành phần

Thay vì để mọi script sửa trực tiếp trường của nhau, hãy quy định API:

| Thay đổi | Chủ sở hữu | Hợp đồng nên công bố | Test cần cập nhật |
| --- | --- | --- | --- |
| Sát thương/hồi máu | Gameplay/health | `TakeDamage`, `Heal`, `HealthChanged`, `Died`. | Biên giá trị, event và hồi sinh theo thiết kế. |
| Hiển thị thanh máu | UI | `Bind(HealthBehaviour)`, `Unbind()`. | UI phản ứng và dọn đăng ký khi đổi nhân vật. |
| Chuyển scene | Scene flow | `LoadLevelAsync`, `SceneLoaded`, `SceneUnloaded`. | Scene có trong build, hệ thống sống lâu và tham chiếu. |
| Sinh vật phẩm | Spawn/inventory | Prefab/config được truyền rõ ràng; kết quả spawn có thể kiểm tra. | Tham chiếu, số lượng, tỷ lệ spawn và pooling. |

Nếu thành viên khác muốn đổi chữ ký API hoặc quy tắc, phải nêu **ảnh hưởng tới test**, prefab, scene và những hệ thống tiêu thụ API đó. Điều này giúp phân biệt lỗi phá hợp đồng với lỗi thao tác Inspector.

### Checklist cho pull request

1. **Phạm vi:** thay đổi luật gameplay, adapter, prefab hay công cụ Editor? Có trộn trách nhiệm không?
2. **Test:** có test mới cho quy tắc và regression bug quan trọng? Các test hiện tại chạy được và có ý nghĩa không?
3. **Ranh giới:** lớp domain có vô tình bắt đầu phụ thuộc `UnityEngine`, `SceneManager` hoặc singleton khó kiểm soát không?
4. **Tham chiếu:** prefab/scene có field `SerializeField` bị rỗng, override bất ngờ hoặc dependency bị thay đổi không?
5. **Vòng đời:** có thêm event handler, coroutine, đối tượng spawn, pooled object hoặc scene mới không? Đã xác định cleanup chưa?
6. **Hiệu năng:** thay đổi có tạo cấp phát trong `Update`, gọi tìm kiếm toàn scene mỗi frame hoặc tăng số prefab vật lý/render không?
7. **Tài liệu:** quy tắc mới, dữ liệu đầu vào và cách chạy test có được mô tả rõ để thành viên khác duy trì không?

Nên dùng convention tên test theo hành vi như `Damage_ClampsToZero`, `LevelUnload_UnbindsHud` thay vì `Test1`, `Test2`. Khi test thất bại, người khác chỉ cần đọc tên và thông báo assertion để biết **điều kiện gì bị vi phạm**.

### Phân công quyền sở hữu và tránh xung đột asset

Các file scene/prefab là tài nguyên nhiều người thường cùng sửa; cần quy ước ai chịu trách nhiệm từng khu vực, cách review prefab overrides và cách phối hợp khi hai người cùng chạm vào một asset. Bật **Visible Meta Files** và chế độ serialization văn bản theo quy định dự án có thể giúp hệ thống quản lý phiên bản theo dõi `.meta`, GUID và các thay đổi scene/prefab; mọi người cần commit asset và `.meta` đúng cặp. Không đổi tên/xóa thủ công asset rồi để lại tham chiếu GUID bị mất.

Một số nhóm đặt **scene kiểm thử** và **prefab fixture** dưới quyền sở hữu riêng để không bị designer sửa tùy ý; đây là biện pháp kỹ thuật và quy trình, không phải lý do cấm người thiết kế cải tiến nội dung. Mục tiêu là có dữ liệu mẫu ổn định để xác minh hợp đồng trong khi scene gameplay vẫn phát triển.

## 12. Tự động hóa kiểm thử và tích hợp liên tục (CI)

Khi một nhóm có nhiều nhánh làm việc, kiểm thử chỉ chạy trên máy một người sẽ không đủ. Một luồng CI thực tế có thể gồm:

1. **Khi tạo pull request:** Unity mở project ở môi trường đã cài đúng phiên bản Editor và gói cần thiết; chạy Edit Mode test trước, ghi kết quả NUnit XML cùng log.
2. **Khi test nhanh đạt:** chạy Play Mode test ưu tiên cho các luồng quan trọng; có thể chia các nhóm test ổn định để giảm thời gian phản hồi.
3. **Trước khi phát hành:** build cho nền tảng đích, chạy smoke test và đo frame time/bộ nhớ ở tình huống có số lượng prefab/scene thực tế.
4. **Khi phát hiện lỗi:** tạo test tái hiện lỗi ở mức phù hợp, sửa lỗi, theo dõi test trong những lần thay đổi sau.

Ví dụ một lệnh chạy Edit Mode tests bằng Unity ở chế độ batch (cú pháp chi tiết/đường dẫn executable tùy hệ điều hành và phiên bản Unity):

```bash
Unity -batchmode -nographics -projectPath "<PROJECT_PATH>" \
  -runTests -testPlatform editmode \
  -testResults "<TEST_RESULTS_PATH>" -quit
```

Đây là **mẫu lệnh minh họa, không phải lệnh đã chạy trong bài**. Cần thay đường dẫn tới Unity Editor và project, bảo đảm license và quyền truy cập môi trường build, đọc mã thoát cùng file kết quả thực tế, và điều chỉnh tham số cho phiên bản Test Framework đang sử dụng. Các test Play Mode đòi render/GPU hoặc chạy trên thiết bị có thể cần môi trường khác; không mặc định rằng `-nographics` thích hợp với mọi test.

**Một pipeline tốt không chỉ đếm pass/fail.** Nó nên lưu log, tên test lỗi, thời gian chạy, báo cáo kết quả, phiên bản Unity và thông tin nền tảng để dễ tái lập. Nếu một test chỉ lỗi trên CI, hãy kiểm tra phụ thuộc thời gian, asset, scene và cleanup trước khi cho rằng máy CI có vấn đề.

### Chỉ số nên theo dõi

- **Tỷ lệ test không ổn định** và số lần phải chạy lại, thay vì chỉ số test xanh trong một lần.
- **Thời gian phản hồi** của bộ Edit Mode và Play Mode tests; test quá chậm có thể khiến nhóm không chạy thường xuyên.
- **Lỗi lọt qua các tầng:** lỗi quy tắc đáng lẽ phát hiện bằng unit test nhưng tới build mới thấy, hay lỗi prefab chỉ phát hiện khi mở màn thật.
- **Hiệu năng sản phẩm:** frame time, CPU/GPU time, GC allocations và peak memory trong các cảnh đại diện trên thiết bị đích.

Không nên xem **độ bao phủ mã (coverage)** là mục tiêu duy nhất. Một test kiểm tra chính xác điều kiện chết và hồi sinh có thể có giá trị cao hơn nhiều test chỉ gọi getter/setter để tăng phần trăm coverage.

## 13. Lộ trình mở rộng khả năng kiểm thử theo quy mô dự án

| Mức phát triển | Nên ưu tiên | Chưa cần làm quá mức |
| --- | --- | --- |
| **Nguyên mẫu một người** | Tách vài luật quan trọng thành class C#, kiểm tra đầu vào, có một số Edit Mode tests. | Không cần nhiều assembly, interface hoặc CI phức tạp. |
| **Nhóm nhỏ, nhiều prefab/scene** | Chuẩn hóa API giữa component, thêm Play Mode tests cho những luồng liên kết, phân quyền asset và review. | Không biến mọi tương tác UI thành integration test chậm. |
| **Sản phẩm đang mở rộng** | Tạo test assemblies và phạm vi CI ổn định, fake cho phụ thuộc khó kiểm soát, smoke test build. | Không chạy mọi bộ test nặng trên mọi lần sửa một dòng văn bản. |
| **Nhiều nền tảng/phát hành liên tục** | Regression suite, kiểm thử bản build thật, theo dõi hiệu năng/bộ nhớ và lỗi đặc thù thiết bị. | Không giả định kết quả Editor đại diện cho toàn bộ cấu hình thiết bị. |

Nên thiết kế test dựa trên **rủi ro thay đổi**, không nhất thiết viết lại toàn dự án để đạt một kiến trúc lý tưởng. Khi một `MonoBehaviour` trở nên khó test, hãy tách phần **luật có thể diễn đạt độc lập**, giữ lại phần tương tác Unity trong adapter và thêm test bảo vệ hành vi cũ. Cách cải tiến từng bước giúp đội vẫn phát triển sản phẩm trong khi giảm nợ kỹ thuật.

## 14. Thực hành tổng hợp: giữ luật máu kiểm thử được khi thay UI và scene

**Tình huống:** nhóm phát triển một trò chơi Unity 2D. Một nhân vật có `100` máu ban đầu; bẫy gây `30` sát thương; vật phẩm hồi `25` máu; HUD hiển thị số máu hiện tại. Nhóm chuẩn bị chuyển sang nhiều scene và có thể thay kiểu UI, nên **luật máu phải được kiểm thử mà không cần Canvas hoặc prefab**.

### Yêu cầu

1. Tạo hai lớp `HealthModel.cs` và `HealthBehaviour.cs` theo mục 3. Xác định dòng nào thuộc luật gameplay, dòng nào phụ thuộc Unity.
2. Tạo một **Edit Mode test assembly** tham chiếu tới nơi chứa `HealthModel`. Viết/chạy các test ở mục 4 và thêm test cho việc hồi máu sau khi đã chết không làm nhân vật hồi sinh.
3. Tạo một **Play Mode test assembly** và thực hiện test `HealthBehaviour_CreatesModelAndProcessesDamage` ở mục 5. Kiểm tra việc tạo, dùng và dọn GameObject trong test.
4. Tạo một scene thử có `Player` gắn `HealthBehaviour`, một component gọi `ApplyDamage(30)` và UI/HUD nghe `HealthChanged` qua `Model`. Không cần tạo hệ thống bẫy vật lý hoàn chỉnh nếu chưa muốn; có thể dùng nút debug hoặc phương thức test để yêu cầu sát thương.
5. Nhấn Play và kiểm tra chuỗi trạng thái: **100 → 70** sau sát thương 30; **70 → 95** sau hồi máu 25. Dùng HUD hoặc Console quan sát; bảo đảm UI chỉ hiển thị dữ liệu từ model chứ không tự giữ quy tắc máu riêng.
6. Hủy một Player instance và tạo Player mới từ prefab. Thực hiện `Unbind` khỏi model cũ, `Bind` vào model mới, làm mới HUD; giải thích vì sao cần dọn listener khi đổi scene hoặc object pooling.
7. Tạo một test hoặc checklist xác minh **một lỗi thực**: ví dụ lượng sát thương lớn hơn máu, HUD thiếu tham chiếu Slider, hoặc prefab Player không có `HealthBehaviour`. Chọn mức test phù hợp cho từng lỗi.
8. Đề xuất tối thiểu **hai kiểm tra tự động trên pull request** và **một kiểm tra trên bản build thiết bị đích**, nêu rõ ai chịu trách nhiệm khi test thất bại.

### Kết quả tự đối chiếu

| Bước | Kết quả mong đợi | Nên kiểm tra ở mức nào? |
| --- | --- | --- |
| `new HealthModel(100)` | `CurrentHealth = 100`. | Edit Mode unit test. |
| `TakeDamage(30)` | Máu từ `100` xuống `70`, `HealthChanged` phát đúng dữ liệu. | Edit Mode unit test. |
| `Heal(25)` | Máu từ `70` lên `95`. | Edit Mode unit test. |
| `TakeDamage(200)` từ trạng thái 95 | Máu về `0`, `Died` phát một lần. | Edit Mode unit test. |
| `Heal(25)` sau khi chết | Không hồi sinh theo quy ước ví dụ; máu vẫn bằng `0`. | Edit Mode unit test. |
| Thêm `HealthBehaviour` lên GameObject | `Awake` tạo Model, phương thức adapter gọi được luật. | Play Mode integration test. |
| HUD nhận dữ liệu từ Player prefab | Hiển thị đúng, không giữ listener của Player bị hủy. | Play Mode/integration và thử scene. |
| Build chạy trên thiết bị đích | Input, UI, asset, frame time và bộ nhớ đạt yêu cầu sản phẩm. | Build/device smoke và performance test. |

**Lưu ý cách thử:** chuỗi `100 → 70 → 95 → 0` là **một kịch bản liên tiếp**. Các unit test độc lập có thể bắt đầu từ `new HealthModel(100)` ở từng test và không được chia sẻ trạng thái do test trước để lại. Trong thực hành scene, nên làm rõ khi nào Player được tạo mới và reset dữ liệu.

### Câu hỏi tự kiểm tra

1. Vì sao `HealthModel` không nên gọi `Slider.value = ...` ngay trong `TakeDamage()`?
2. Sự khác nhau giữa việc kiểm tra `Math.Max(0, ...)` và việc kiểm tra một `Collider2D` thực sự phát `OnTriggerEnter2D` là gì?
3. Nếu class gameplay gọi trực tiếp `Time.time` khiến test phải chờ 2 giây thật, có cách kiểm thử nào hiệu quả hơn?
4. Vì sao `HealthBehaviour` không nên được tạo bằng `new HealthBehaviour()` trong một unit test?
5. Khi nào `OnEnable()`/`OnDisable()` của một listener đặc biệt quan trọng?
6. Test gì phù hợp cho lỗi prefab bị thiếu `HealthBehaviour` nhưng mã `HealthModel` vẫn hoàn toàn đúng?
7. Vì sao test có thể xanh trên Editor nhưng ứng dụng vẫn lỗi khi build hoặc chuyển scene?
8. Điều gì khiến một test trở nên flaky khi chạy nhiều lần hoặc trên CI?
9. Có nhất thiết phải đạt 100% coverage mới coi một bộ kiểm thử hữu ích không?
10. Nếu thêm một tính năng mới vào nhân vật, nên sửa domain, Unity adapter hay UI ở những trường hợp nào?

**Đáp án định hướng:** (1) Trộn luật gameplay với cách hiển thị tạo phụ thuộc khó thay thế và khó test. (2) Một bên là kiểm tra quy tắc C#, một bên là tích hợp vật lý/callback Unity. (3) Inject `IClock` và fake clock. (4) Unity quản lý vòng đời và việc tạo MonoBehaviour qua GameObject/`AddComponent`. (5) Khi object/UI bị bật/tắt, scene thay đổi hoặc nguồn event bị thay thế. (6) Integration test/kiểm tra prefab asset. (7) Có khác biệt dữ liệu build, vòng đời, asset, rendering, input và nền tảng. (8) Thời gian, random, global state, scene tồn dư và thứ tự không xác định. (9) Không; tập trung test có giá trị, đánh đúng rủi ro. (10) Luật/quy tắc ở domain; nối engine/physics ở adapter; hiển thị và phản hồi người dùng ở UI.

## 15. Checklist trước khi mở rộng nhóm hoặc phát hành

- [ ] Những luật gameplay quan trọng có thể chạy test mà **không cần** mở scene hoặc tạo Canvas.
- [ ] `MonoBehaviour` giữ trách nhiệm kết nối và vòng đời rõ ràng, không chứa quá nhiều luật khó tách kiểm thử.
- [ ] Có cách tạo dữ liệu giả cho phụ thuộc biến động như thời gian, random hoặc lưu dữ liệu khi cần.
- [ ] Test Edit Mode và Play Mode được đặt đúng assembly, có thể chạy lại độc lập và cleanup đầy đủ.
- [ ] Prefab/scene quan trọng có smoke test hoặc checklist kiểm tra tham chiếu, component bắt buộc và tài nguyên.
- [ ] Test mới được thêm khi sửa lỗi hồi quy, không chỉ khi có thời gian trước release.
- [ ] Pull request có kết quả test, review ảnh hưởng API, prefab overrides và vòng đời event.
- [ ] CI có thông tin phiên bản Unity, kết quả test, log lỗi và quy trình xử lý test flaky.
- [ ] Bản build trên thiết bị đích được kiểm tra input, UI, âm thanh, vật lý, hiệu năng CPU/GPU và bộ nhớ ở tình huống đại diện.

## Kết luận

Duy trì khả năng kiểm thử khi dự án Unity và nhóm phát triển mở rộng bắt đầu từ **ranh giới kiến trúc rõ ràng**, không phải từ số lượng test. Khi các luật gameplay quan trọng nằm trong lớp C# thuần, `MonoBehaviour` chỉ nối chúng với scene, prefab, vật lý và UI, nhóm có thể kiểm tra nhanh bằng NUnit/Edit Mode và bổ sung Play Mode tests cho những kết nối phụ thuộc Unity. Interface, dependency injection vừa đủ, assembly references có hướng, dữ liệu test ổn định, code review và CI giúp các thay đổi của nhiều thành viên không phá vỡ hợp đồng một cách âm thầm. Kết quả trong Editor phải được bổ sung bằng kiểm thử tích hợp và đo lường trên bản build thiết bị đích để trò chơi 2D, 3D hoặc ứng dụng tương tác vừa **dễ bảo trì**, vừa **hoạt động đúng** khi nội dung và quy mô tăng lên.
