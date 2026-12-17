# Thiết kế hệ thống có thể kiểm thử độc lập với scene cụ thể trong Unity

Một hệ thống đếm vật phẩm hoạt động trong `Level01` nhưng hỏng ngay khi chuyển sang `Level02` thường không sai ở phép cộng. Nó có thể phụ thuộc vào một `GameObject.Find`, một `MonoBehaviour` trong scene đầu tiên, một prefab chưa được gán tham chiếu hoặc thứ tự chạy `Awake`/`Start`. Những phụ thuộc đó khiến việc kiểm thử đòi hỏi phải dựng cả màn chơi, tạo Player, bật physics và chờ UI xuất hiện.

Trong **GAME_UNITY**, việc tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, kết nối vật lý, hình ảnh, âm thanh và đo hiệu năng vẫn cần thiết. Nhưng **quy tắc gameplay** như “đủ hai chìa khóa mới mở cửa”, “HP bằng 0 thì thua” hay “đồng hồ hết thì lượt kết thúc” có thể được viết thành các đối tượng C# độc lập. Unity scene chỉ chuyển sự kiện từ input/physics đến các đối tượng đó và hiển thị kết quả.

Bài thuộc chương **Hệ thống gameplay**, tập trung vào cách chia ranh giới, truyền phụ thuộc và kiểm thử để cùng một luật hoạt động trong scene thật, scene thử nghiệm và bài test tự động.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện **phụ thuộc vào scene** so với phụ thuộc vào quy tắc gameplay.
2. Thiết kế một **domain model C# thuần** không gọi `GameObject`, `Transform`, `Time` hoặc `SceneManager`.
3. Dùng **composition root** là MonoBehaviour để nối model với UI, input, vật phẩm và hệ physics.
4. Phân biệt **core/domain**, **application/use case** và **Unity adapter**.
5. Truyền thời gian, cấu hình và nguồn ngẫu nhiên theo cách kiểm thử được.
6. Viết test **EditMode NUnit** cho thắng/thua, pause, timer và sự kiện lặp mà không phải load scene.
7. Biết khi nào cần thêm test **PlayMode** để xác minh Collider, prefab, binding và vòng đời Unity.
8. Tránh lạm dụng static singleton, event không hủy đăng ký, ScriptableObject giữ trạng thái runtime và các interface vô ích.

## 2. “Độc lập với scene” nghĩa là gì?

**Không có nghĩa bỏ MonoBehaviour khỏi dự án.** Game vẫn cần Camera, Renderer, Collider, Rigidbody, Animator, AudioSource và các object trong scene. Điều cần tách là **quy tắc ra quyết định** khỏi **cách Unity phát hiện sự kiện và biểu diễn kết quả**.

Ví dụ, khi Player chạm tinh thể:

~~~text
Collider trigger trong scene
           |
           v
CrystalPickupAdapter (MonoBehaviour)
           |
           v
RunSession.TryCollect("gem-01")  [C# thuần]
           |
           +-- false: không tiêu thụ tinh thể
           |
           +-- true : tắt vật phẩm, cập nhật HUD
~~~

`RunSession` không cần biết Player thuộc scene nào, camera ở đâu hoặc tinh thể có SpriteRenderer hay MeshRenderer. Nó chỉ cần biết **đang ở phase nào** và **mã tinh thể đã được chấp nhận chưa**.

### Ba tầng trách nhiệm

| Tầng | Nên chứa | Tránh đưa vào |
| --- | --- | --- |
| **Domain/Core** | Điều kiện thắng/thua, trạng thái lượt, tính toán HP, kiểm tra mục tiêu | `MonoBehaviour`, `Time.deltaTime`, `GameObject.Find`, scene name |
| **Application/Use case** | Điều phối một hành động, phát kết quả, chọn policy và dịch vụ cần dùng | Tìm Collider/Camera cụ thể, sửa text HUD trực tiếp |
| **Unity adapters** | Input callbacks, Trigger/Collision, Unity UI, Audio, Scene loading, lưu asset | Sao chép quy tắc thắng/thua ở nhiều prefab |

~~~mermaid
flowchart TD
    IN[Input System / Trigger / AI] --> AD[Unity adapters]
    AD --> ROOT[Scene composition root]
    ROOT --> CORE[RunSession - Pure C#]
    CORE --> ROOT
    ROOT --> VIEW[HUD / VFX / Audio]
    ROOT --> SCENE[Scene transition / Save adapter]
~~~

**Hướng phụ thuộc quan trọng:** Unity adapter được phép phụ thuộc vào lõi, nhưng lõi không được phụ thuộc ngược lại vào `UnityEngine`. Đó là nền tảng để test chạy **không có scene**.

## 3. Dấu hiệu một hệ thống bị gắn chặt vào scene

Một số mẫu dễ gây lỗi:

~~~csharp
// Mẫu cần xem xét lại khi quy tắc game nằm trong class này:
public void AddGem()
{
    var ui = GameObject.Find("HUD");
    var player = GameObject.FindWithTag("Player");
    // Trộn: tra scene, đổi trạng thái, tính thắng, sửa UI.
}
~~~

| Dấu hiệu | Hệ quả |
| --- | --- |
| `GameObject.Find("Level01Manager")` trong logic thắng/thua | Đổi tên hoặc scene khác làm hệ hỏng |
| Dùng `Time.deltaTime` trực tiếp trong class tính luật | Test phải chạy vòng lặp Unity thật |
| Dùng `Random.Range` cho kết quả kiểm thử | Test khó tái hiện khi seed/sự kiện thay đổi |
| Mọi class gọi `GameManager.Instance` | Phụ thuộc ẩn và khó dựng đối tượng độc lập |
| Model ghi trực tiếp `TMP_Text.text` | Test luật phải có Canvas và TextMeshPro |
| Một `ScriptableObject` chứa HP hiện tại của lượt | Dễ giữ trạng thái ngoài ý muốn giữa các phiên chạy |
| Prefab con tham chiếu đối tượng chỉ có trong scene khác | Binding mất khi tải scene hoặc dùng object pool |

**Không phải cứ có MonoBehaviour là kiến trúc sai.** Một script chỉ lấy input, gọi method của model và đặt animation là **adapter** hoàn toàn hợp lệ. Điểm cần tránh là để **scene trở thành nguồn sự thật cho luật**.

## 4. Ví dụ xuyên suốt: một lượt chơi thu thập chìa khóa

Xây một luật nhỏ, đủ để kiểm thử độc lập:

- Người chơi bắt đầu với **3 HP** và **10 giây**.
- Cần thu thập **2 chìa khóa có mã khác nhau**: `key-A` và `key-B`.
- Khi **đã có đủ hai chìa**, còn HP, còn thời gian và vào cổng, lượt thắng.
- Nếu HP về 0 hoặc thời gian hết trước khi thắng, lượt thua.
- `Ready` → `Playing` → `Paused` hoặc `Won`/`Lost`; từ Paused có thể Resume.
- Nhặt trùng mã chìa khóa không được tính thành hai lần.
- Khi `Won`/`Lost`, sự kiện muộn không thay đổi kết quả.
- Trong ví dụ này, **sự kiện kết thúc hợp lệ đầu tiên được xử lý sẽ khóa kết quả**. Nếu yêu cầu ưu tiên Lose hơn Win trong cùng tick, phải thu thập và phân xử các yêu cầu ở một điểm đồng bộ riêng.

Các số là **dữ kiện bài tập**. Thay chúng bằng dữ liệu level khác không phải sửa phép tính luật.

## 5. Lõi thuần C#: RunRules và RunSession

Đặt các class dưới thư mục dự án ví dụ `Scripts/Gameplay/Core`. Những file sau **không dùng `using UnityEngine`**; có thể tạo instance bằng `new` ngay trong test.

### RunRules.cs

~~~csharp
using System;

public sealed class RunRules
{
    public int RequiredKeys { get; }
    public int MaxHealth { get; }
    public float DurationSeconds { get; }

    public RunRules(
        int requiredKeys,
        int maxHealth,
        float durationSeconds)
    {
        if (requiredKeys <= 0)
            throw new ArgumentOutOfRangeException(nameof(requiredKeys));

        if (maxHealth <= 0)
            throw new ArgumentOutOfRangeException(nameof(maxHealth));

        if (durationSeconds <= 0f ||
            float.IsNaN(durationSeconds) ||
            float.IsInfinity(durationSeconds))
        {
            throw new ArgumentOutOfRangeException(
                nameof(durationSeconds));
        }

        RequiredKeys = requiredKeys;
        MaxHealth = maxHealth;
        DurationSeconds = durationSeconds;
    }
}
~~~

Cấu hình được validate **ngay khi tạo**, thay vì để lỗi xuất hiện muộn khi Player đi vào cổng. Các property chỉ có getter giúp runtime không vô tình đổi luật giữa lượt.

### RunSession.cs

~~~csharp
using System;
using System.Collections.Generic;

public enum RunPhase
{
    Ready,
    Playing,
    Paused,
    Won,
    Lost
}

public sealed class RunSession
{
    private readonly RunRules rules;
    private readonly HashSet<string> collectedKeyIds =
        new HashSet<string>(StringComparer.Ordinal);

    public RunPhase Phase { get; private set; } = RunPhase.Ready;
    public int Health { get; private set; }
    public float RemainingSeconds { get; private set; }
    public int CollectedKeys => collectedKeyIds.Count;
    public int RequiredKeys => rules.RequiredKeys;
    public int MaxHealth => rules.MaxHealth;

    public RunSession(RunRules rules)
    {
        this.rules = rules ??
            throw new ArgumentNullException(nameof(rules));

        Health = rules.MaxHealth;
        RemainingSeconds = rules.DurationSeconds;
    }

    public bool Start()
    {
        if (Phase != RunPhase.Ready)
            return false;

        Phase = RunPhase.Playing;
        return true;
    }

    public bool Pause()
    {
        if (Phase != RunPhase.Playing)
            return false;

        Phase = RunPhase.Paused;
        return true;
    }

    public bool Resume()
    {
        if (Phase != RunPhase.Paused)
            return false;

        Phase = RunPhase.Playing;
        return true;
    }

    public bool TryCollect(string keyId)
    {
        if (Phase != RunPhase.Playing ||
            string.IsNullOrWhiteSpace(keyId) ||
            CollectedKeys >= rules.RequiredKeys)
            return false;

        // False nếu keyId đã được thu thập.
        return collectedKeyIds.Add(keyId);
    }

    public bool TakeDamage(int amount)
    {
        if (Phase != RunPhase.Playing || amount <= 0)
            return false;

        Health = Math.Max(0, Health - amount);

        if (Health == 0)
            Phase = RunPhase.Lost;

        return true;
    }

    public bool Advance(float deltaSeconds)
    {
        if (deltaSeconds < 0f ||
            float.IsNaN(deltaSeconds) ||
            float.IsInfinity(deltaSeconds))
        {
            throw new ArgumentOutOfRangeException(
                nameof(deltaSeconds));
        }

        if (Phase != RunPhase.Playing || deltaSeconds == 0f)
            return false;

        RemainingSeconds =
            Math.Max(0f, RemainingSeconds - deltaSeconds);

        if (RemainingSeconds <= 0f)
            Phase = RunPhase.Lost;

        return true;
    }

    public bool TryExit()
    {
        if (Phase != RunPhase.Playing ||
            CollectedKeys < rules.RequiredKeys ||
            Health <= 0 ||
            RemainingSeconds <= 0f)
            return false;

        Phase = RunPhase.Won;
        return true;
    }
}
~~~

### Vì sao class này dễ kiểm thử?

- Không có `Awake`/`Start`, không cần GameObject.
- `Advance(1.5f)` mô phỏng 1,5 giây **ngay trong một lời gọi**, không phải chờ đồng hồ thực.
- `HashSet<string>` ngăn đếm hai lần một mã chìa khóa.
- Mọi thao tác trả về **bool** để adapter biết sự kiện có được chấp nhận không.
- `Won` và `Lost` là trạng thái kết thúc: những method gameplay đòi `Playing` nên tự từ chối sau đó.
- Có thể tạo hai `RunSession` cùng cấu hình trong cùng một test mà không chia sẻ dữ liệu.

**Chi tiết phạm vi:** model không áp dụng HP bất tử, coyote time, item inventory vĩnh viễn hay save/load; các tính năng đó cần luật bổ sung, không nên âm thầm suy ra từ một model tối giản.

## 6. Kiểm soát thời gian và dữ liệu không xác định

Nếu viết `Time.deltaTime` trong `RunSession`, unit test không thể chủ động yêu cầu “thời gian trôi 8 giây”. Thay vào đó, lõi **nhận deltaSeconds từ caller**. Trong scene, MonoBehaviour sẽ chuyển `Time.deltaTime`; trong test, ta truyền `8f`.

~~~text
Trong scene: Update() → session.Advance(Time.deltaTime)
Trong test:  session.Advance(8f)
~~~

Với gameplay cần thời gian thực, unscaled time hoặc server time, **adapter** là nơi chọn nguồn thời gian phù hợp. Core chỉ hiểu **đơn vị giây** và quy tắc chỉ trừ khi Phase là Playing. Đừng trộn thời gian `Time.time`, `Time.realtimeSinceStartup` và `Time.deltaTime` trong nhiều class cùng điều khiển một timer.

### Khi cần ngẫu nhiên có thể tái hiện

Nếu hệ spawn loot ngẫu nhiên, không cần ép `UnityEngine.Random.Range` vào domain. Có thể định nghĩa một cổng nhỏ và một implementation có seed:

~~~csharp
using System;

public interface IRandomSource
{
    int Next(int minInclusive, int maxExclusive);
}

public sealed class SeededRandomSource : IRandomSource
{
    private readonly Random random;

    public SeededRandomSource(int seed)
    {
        random = new Random(seed);
    }

    public int Next(int minInclusive, int maxExclusive)
    {
        return random.Next(minInclusive, maxExclusive);
    }
}
~~~

Trong test, có thể thay bằng `FixedRandomSource` trả một kết quả xác định. Nhưng **chỉ tạo interface khi có nhu cầu thay thế**: đừng tạo `IInteger`, `IString` hoặc interface cho từng class dữ liệu vô cớ. RunSession ở mục 5 không cần random nên không bị ép phụ thuộc vào một abstraction không dùng.

## 7. Unity-facing configuration: ScriptableObject chỉ chứa dữ liệu

ScriptableObject phù hợp để designer định nghĩa các thông số khác nhau của từng level. Nhưng **không đặt HP hiện tại hoặc collectedKeyIds vào cùng asset cấu hình** rồi chia sẻ asset giữa mọi run.

### RunRulesAsset.cs

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "Game/Run Rules",
    fileName = "RunRules")]
public sealed class RunRulesAsset : ScriptableObject
{
    [SerializeField, Min(1)] private int requiredKeys = 2;
    [SerializeField, Min(1)] private int maxHealth = 3;
    [SerializeField, Min(0.1f)] private float duration = 10f;

    public RunRules Build()
    {
        return new RunRules(requiredKeys, maxHealth, duration);
    }
}
~~~

Trong Project, tạo hai asset như `TutorialRunRules.asset` và `HardRunRules.asset` với giá trị khác nhau. `Build()` tạo **RunRules mới** rồi `RunSession` tạo state riêng cho mỗi lượt. Designer có thể chỉnh data trong Inspector mà không phải sửa C#.

**Cẩn thận:** các attribute `Min` giúp nhập thông số trong Inspector, nhưng không thay kiểm tra dữ liệu trong constructor. Asset có thể bị chỉnh bằng script/import hoặc có trạng thái không hợp lệ; lõi vẫn nên validate dữ liệu.

## 8. Composition root: nơi scene nối vào core

**Composition root** là nơi tạo đối tượng và truyền những phụ thuộc thực tế cho chúng. Trong Unity, nó thường là một MonoBehaviour nằm ở root của scene hoặc một object của level, ví dụ `RunSceneRoot`.

- Nó có thể dùng `SerializeField` để nhận reference từ Inspector.
- Nó tạo `RunSession` bằng cấu hình.
- Nó cung cấp **API ngắn** để trigger/input gọi.
- Nó làm mới UI và bật/tắt các controller thuộc quyền sở hữu của scene.
- Nó không ép core phải biết tên scene hay cấu trúc hierarchy.

### RunSceneRoot.cs

~~~csharp
using UnityEngine;

public sealed class RunSceneRoot : MonoBehaviour
{
    [SerializeField] private RunRulesAsset rules;
    [SerializeField] private RunHudView hud;
    [SerializeField] private Behaviour[] playerControlScripts;

    private RunSession session;
    private RunPhase lastPhase = (RunPhase)(-1);
    private int lastShownSecond = -1;
    private int lastHealth = -1;
    private int lastKeys = -1;

    private void Awake()
    {
        if (rules == null)
        {
            Debug.LogError("Chưa gán RunRulesAsset.", this);
            enabled = false;
            return;
        }

        session = new RunSession(rules.Build());
        Present();
    }

    private void Update()
    {
        if (session == null)
            return;

        if (session.Advance(Time.deltaTime))
            Present();
    }

    public void StartRun()
    {
        if (session != null && session.Start())
            Present();
    }

    public void PauseRun()
    {
        if (session != null && session.Pause())
            Present();
    }

    public void ResumeRun()
    {
        if (session != null && session.Resume())
            Present();
    }

    public bool CollectKey(string uniqueId)
    {
        if (session == null || !session.TryCollect(uniqueId))
            return false;

        Present();
        return true;
    }

    public void TakeDamage(int amount)
    {
        if (session != null && session.TakeDamage(amount))
            Present();
    }

    public bool TryExit()
    {
        if (session == null || !session.TryExit())
            return false;

        Present();
        return true;
    }

    private void Present()
    {
        if (session == null)
            return;

        RunPhase phase = session.Phase;
        int shownSecond = Mathf.CeilToInt(
            session.RemainingSeconds);

        bool phaseChanged = phase != lastPhase;
        bool changed = phaseChanged ||
            shownSecond != lastShownSecond ||
            session.Health != lastHealth ||
            session.CollectedKeys != lastKeys;

        if (phaseChanged && playerControlScripts != null)
        {
            bool enabledForPlay = phase == RunPhase.Playing;

            foreach (Behaviour control in playerControlScripts)
            {
                if (control != null)
                    control.enabled = enabledForPlay;
            }
        }

        if (changed && hud != null)
            hud.Show(session);

        lastPhase = phase;
        lastShownSecond = shownSecond;
        lastHealth = session.Health;
        lastKeys = session.CollectedKeys;
    }
}
~~~

Mẫu này **không điều khiển `Time.timeScale`**: RunSession dừng trừ thời gian khi không Playing, nhưng physics, animation, AI và những script không nằm trong `playerControlScripts` vẫn có thể chạy. Đây là một **pause policy giới hạn**. Nếu game yêu cầu dừng physics/toàn thế giới, đưa quyết định đó vào một `Time/GameState coordinator` ở tầng Unity, tuyệt đối không thêm `Time.timeScale` vào RunSession.

**Quyền sở hữu:** chỉ đưa những script mà RunSceneRoot có quyền bật/tắt vào `playerControlScripts`. Đừng tắt toàn bộ PlayerInput hoặc UI action maps nếu nút Resume cần chúng. Với hệ thống có nhiều manager, thay đổi `Behaviour.enabled` có thể ghi đè một hệ khác; sử dụng một input gate có trạng thái rõ ràng.

## 9. HUD và trigger là adapter, không là nơi tính luật

### RunHudView.cs

~~~csharp
using TMPro;
using UnityEngine;

public sealed class RunHudView : MonoBehaviour
{
    [SerializeField] private TMP_Text statusText;
    [SerializeField] private TMP_Text healthText;
    [SerializeField] private TMP_Text keyText;
    [SerializeField] private TMP_Text timeText;

    public void Show(RunSession session)
    {
        if (session == null)
            return;

        if (statusText != null)
            statusText.text = session.Phase.ToString();

        if (healthText != null)
            healthText.text =
                $"HP: {session.Health}/{session.MaxHealth}";

        if (keyText != null)
            keyText.text =
                $"Chìa khóa: {session.CollectedKeys}/{session.RequiredKeys}";

        if (timeText != null)
            timeText.text =
                $"Giây còn lại: {Mathf.CeilToInt(session.RemainingSeconds)}";
    }
}
~~~

HUD được cập nhật khi phase/HP/số chìa/giây hiển thị thay đổi, không dựng chuỗi mỗi frame chỉ vì một `Update` được gọi. Nếu cần panel Ready/Paused/Won/Lost, adapter có thể bật panel theo `session.Phase`, **không tự quyết định điều kiện thắng**.

### KeyPickupAdapter.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class KeyPickupAdapter : MonoBehaviour
{
    [SerializeField] private RunSceneRoot sceneRoot;
    [SerializeField] private string uniqueKeyId = "key-A";

    private bool consumed;

    public void Bind(RunSceneRoot root, string keyId)
    {
        sceneRoot = root;
        uniqueKeyId = keyId;
        consumed = false;
    }

    private void OnEnable()
    {
        consumed = false;
    }

    private void OnTriggerEnter(Collider other)
    {
        if (consumed || !other.CompareTag("Player"))
            return;

        if (sceneRoot != null &&
            sceneRoot.CollectKey(uniqueKeyId))
        {
            consumed = true;
            gameObject.SetActive(false);
        }
    }
}
~~~

**Thiết lập scene:** Key có Collider `Is Trigger`, Player có Collider/Rigidbody đúng điều kiện phát trigger Physics 3D, và đúng layer collision matrix. Nếu collider nằm trên child không mang tag Player, tìm owner bằng một component có chủ đích thay vì giả định mọi child đều có tag giống root.

**Quan trọng:** `uniqueKeyId` phải **duy nhất cho từng chìa trong một run**. Nếu tạo hai instance từ cùng prefab có sẵn mã `key-A`, model sẽ coi chìa thứ hai là trùng. Với prefab spawn động, gọi `Bind(root, id)` lúc khởi tạo để đặt đúng ID và owner; không dựa vào `GetInstanceID()` để lưu ID bền qua các lần tải game.

Một `ExitGateAdapter` tương tự chỉ cần gọi `sceneRoot.TryExit()` khi Player vào cổng; `DamageAdapter` gọi `sceneRoot.TakeDamage(1)`. Những adapter này có thể khác nhau giữa Physics 3D, Physics 2D, thao tác UI hoặc mạng; **RunSession không đổi**.

## 10. Kiểm thử EditMode với Unity Test Framework và NUnit

Vì `RunSession` không gọi UnityEngine, test có thể chạy **EditMode** mà không load `Level01`, không cần Camera, Animator hay Collider.

### Chuẩn bị test assembly

1. Cài/xác nhận **Test Framework** trong Unity Package Manager.
2. Đặt core ở assembly C# phù hợp (ví dụ asmdef `Game.Core`). Nếu dùng asmdef, test asmdef phải tham chiếu assembly chứa RunSession/RunRules.
3. Tạo **EditMode Test Assembly** bằng workflow của Unity Test Runner và đặt file test vào đó.
4. Mở **Window → General → Test Runner** (hoặc giao diện Test Framework tương ứng), chọn EditMode rồi chạy.
5. Không đặt test NUnit vào runtime assembly của bản phát hành chỉ để tránh cấu hình tham chiếu.

### RunSessionTests.cs

~~~csharp
using NUnit.Framework;

public sealed class RunSessionTests
{
    private static RunSession NewRun()
    {
        return new RunSession(
            new RunRules(requiredKeys: 2,
                         maxHealth: 3,
                         durationSeconds: 10f));
    }

    [Test]
    public void Ready_DoesNotAcceptCollectOrExit()
    {
        RunSession run = NewRun();

        Assert.That(run.TryCollect("key-A"), Is.False);
        Assert.That(run.TryExit(), Is.False);
        Assert.That(run.CollectedKeys, Is.EqualTo(0));
        Assert.That(run.Phase, Is.EqualTo(RunPhase.Ready));
    }

    [Test]
    public void TwoDifferentKeys_ThenExit_Wins()
    {
        RunSession run = NewRun();
        Assert.That(run.Start(), Is.True);

        Assert.That(run.TryExit(), Is.False);
        Assert.That(run.TryCollect("key-A"), Is.True);
        Assert.That(run.TryCollect("key-B"), Is.True);
        Assert.That(run.TryExit(), Is.True);
        Assert.That(run.Phase, Is.EqualTo(RunPhase.Won));

        Assert.That(run.TakeDamage(99), Is.False);
        Assert.That(run.Phase, Is.EqualTo(RunPhase.Won));
    }

    [Test]
    public void DuplicateId_IsCountedOnlyOnce()
    {
        RunSession run = NewRun();
        run.Start();

        Assert.That(run.TryCollect("key-A"), Is.True);
        Assert.That(run.TryCollect("key-A"), Is.False);
        Assert.That(run.CollectedKeys, Is.EqualTo(1));
    }

    [Test]
    public void Pause_DoesNotConsumeTime()
    {
        RunSession run = NewRun();
        run.Start();

        Assert.That(run.Advance(2f), Is.True);
        Assert.That(run.Pause(), Is.True);
        Assert.That(run.Advance(100f), Is.False);
        Assert.That(run.RemainingSeconds, Is.EqualTo(8f));

        Assert.That(run.Resume(), Is.True);
        Assert.That(run.Advance(8f), Is.True);
        Assert.That(run.Phase, Is.EqualTo(RunPhase.Lost));
    }

    [Test]
    public void FatalDamage_LocksLostResult()
    {
        RunSession run = NewRun();
        run.Start();
        run.TryCollect("key-A");
        run.TryCollect("key-B");

        Assert.That(run.TakeDamage(3), Is.True);
        Assert.That(run.Phase, Is.EqualTo(RunPhase.Lost));
        Assert.That(run.TryExit(), Is.False);
        Assert.That(run.Start(), Is.False);
    }

    [Test]
    public void InvalidTime_IsRejected()
    {
        RunSession run = NewRun();
        run.Start();

        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => run.Advance(-1f));
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => run.Advance(float.NaN));
    }

    [Test]
    public void DifferentSessions_DoNotShareState()
    {
        RunRules rules = new RunRules(2, 3, 10f);
        RunSession first = new RunSession(rules);
        RunSession second = new RunSession(rules);

        first.Start();
        first.TryCollect("key-A");

        Assert.That(first.CollectedKeys, Is.EqualTo(1));
        Assert.That(second.CollectedKeys, Is.EqualTo(0));
        Assert.That(second.Phase, Is.EqualTo(RunPhase.Ready));
    }
}
~~~

### Test này bảo đảm điều gì và chưa bảo đảm điều gì?

**Có:** với dữ liệu đầu vào nhất định, luật thắng/thua và các bất biến của model cho kết quả lặp lại được, không phụ thuộc vào tên scene hay frame rate.

**Chưa có:** việc trigger có phát callback thật không; ScriptableObject/Prefab có binding đúng không; UI có hiển thị không; input có hoạt động khi pause không; scene load và animation có đúng không. Những việc đó cần **PlayMode/integration tests** và kiểm thử bằng bản build.

**Khi test thất bại:** đọc test name, trạng thái trước/sau và input tương ứng. Không chỉnh scene chỉ để làm một test RunSession thuần C# chạy được.

## 11. PlayMode và kiểm thử tích hợp scene

EditMode test và PlayMode test có vai trò khác nhau:

| Loại | Cần Unity runtime/scene? | Tốt cho |
| --- | --- | --- |
| **Pure/EditMode unit test** | Không cần dựng scene gameplay | Quy tắc, state machine, tính toán, policy, idempotency |
| **EditMode Unity asset test** | Có thể cần Unity API/AssetDatabase trong Editor | Kiểm tra prefab/config/binding ở Editor |
| **PlayMode integration test** | Có runtime Unity và thường có GameObject | Collider trigger, Animator, input, scene lifecycle, coroutine |
| **Build/manual acceptance** | Có thiết bị đích và player thực tế | FPS, cảm giác điều khiển, âm thanh, UI, asset loading |

### Một kiểm thử PlayMode tối thiểu

Mục tiêu là xác minh một adapter Unity thực sự kết nối được với core:

1. Tạo một scene test nhỏ với RunSceneRoot, RunRulesAsset và RunHudView.
2. Tạo Player có tag và Collider/Rigidbody phù hợp.
3. Tạo hai KeyPickupAdapter có **ID khác nhau**.
4. Bắt đầu run bằng phương thức công khai; cho Player chạm trigger.
5. Xác minh model đã nhận hai chìa thông qua HUD hoặc một giao diện trạng thái phục vụ test.
6. Cho Player đi vào Exit; xác minh phase Won và Player không thể tiếp tục thu thập.
7. Reload scene; xác minh đối tượng của lượt mới có trạng thái ban đầu và không giữ reference cũ.

Nếu viết tự động bằng `[UnityTest]` với `IEnumerator`, nhớ physics thường cập nhật theo fixed timestep. Đặt `Rigidbody.position`/`MovePosition` phù hợp và chờ `WaitForFixedUpdate` khi cần; không dựa vào một `yield return null` để khẳng định contact đã được xử lý.

**Tránh test PlayMode quá rộng:** một test vừa đòi Player nhảy, AI bắn, dialog chạy, audio phát và scene load sẽ khó xác định lỗi thuộc hệ nào. Hãy giữ test integration ở ranh giới nhỏ, rồi có một số ít test end-to-end đại diện hành trình người chơi.

## 12. Ports/adapters và dependency injection chỉ khi cần

Khi hệ thống mở rộng, game có thể cần lưu thành tích, phát âm thanh hoặc yêu cầu tải scene. Core không nên gọi `PlayerPrefs`, `AudioSource.Play` hay `SceneManager.LoadScene` trực tiếp. Có thể định nghĩa **interface** ở phía use case và cung cấp implementation bằng Unity adapter.

~~~csharp
public interface IProgressStore
{
    void RecordWin(string levelId);
}

public sealed class CompleteLevel
{
    private readonly IProgressStore progress;

    public CompleteLevel(IProgressStore progress)
    {
        this.progress = progress ??
            throw new System.ArgumentNullException(nameof(progress));
    }

    public void Execute(string levelId)
    {
        if (string.IsNullOrWhiteSpace(levelId))
            throw new System.ArgumentException(
                "LevelId không hợp lệ.", nameof(levelId));

        progress.RecordWin(levelId);
    }
}
~~~

Test có thể cung cấp một fake:

~~~csharp
public sealed class FakeProgressStore : IProgressStore
{
    public int CallCount { get; private set; }
    public string LastLevelId { get; private set; }

    public void RecordWin(string levelId)
    {
        CallCount++;
        LastLevelId = levelId;
    }
}
~~~

Thay fake bằng adapter lưu `PlayerPrefs`, file hoặc cloud khi chạy thật. **Cảnh báo:** `CompleteLevel.Execute` ở trên chưa có cơ chế idempotency; nếu yêu cầu “lưu đúng một lần mỗi run”, cần bảo đảm ở caller đã khóa terminal event, hoặc bổ sung run ID/idempotency key vào use case/store. Không xem một fake đếm một cuộc gọi là bằng chứng toàn bộ hệ thống không bao giờ gọi lặp.

### Không cần dependency-injection container cho mọi dự án

Unity cho phép dùng `[SerializeField]` để truyền reference tới MonoBehaviour, và dùng constructor thuần C# để truyền dependency tới core. Đây đã là **dependency injection tường minh**. Chỉ cân nhắc framework DI khi dự án đủ lớn, có quy tắc scope/lifetime rõ và lợi ích vượt chi phí cấu hình.

## 13. Scene, prefab, events và vòng đời

Tách core ra khỏi scene không có nghĩa mọi tham chiếu tự an toàn. **Adapter** vẫn cần quản lý lifetime:

- **Scene transition:** RunSceneRoot của Level01 bị hủy; trong Level02, một root mới tạo RunSession mới. Không để singleton ở DontDestroyOnLoad giữ `RunSceneRoot` cũ rồi gọi sau unload.
- **Prefab instance:** prefab asset thường không thể lưu sẵn reference tới một GameObject chỉ tồn tại trong scene khác. Khi spawn, composition root/spawner gọi `Bind` và cấp ID/owner thích hợp.
- **Object pool:** khi nhận object từ pool, reset cờ `consumed`, collider/visual và gameRoot; tránh dùng ID/owner từ lượt thuê trước.
- **Event subscriptions:** một presenter đăng ký `PhaseChanged` hoặc event khác cần hủy đăng ký trong `OnDisable`/`Dispose` theo quyền sở hữu; listener sống lâu hơn source dễ giữ reference cũ.
- **Async/coroutine:** tác vụ của scene cũ có thể hoàn tất muộn. Kiểm tra run ID/generation và hủy tác vụ được phép hủy; đừng để kết quả của run trước áp lên run sau.
- **ScriptableObject:** asset cấu hình chỉ chứa settings; nếu dùng asset làm event channel, phải quản lý subscriber cẩn thận khi scene unload.

### Có cần singleton?

Một singleton cho **dịch vụ xuyên scene có lifetime thật sự toàn game** (ví dụ Settings/Audio) có thể hợp lý. Nhưng `GameFlowController.Instance` dùng toàn cục cho **luật một level** thường làm test và nhiều scene khó kiểm soát. Với object chỉ thuộc Level, hãy để LevelRoot tạo/giữ nó và truyền reference đến các adapter của Level.

## 14. Những hiểu lầm phổ biến

| Nhận định | Vấn đề | Hướng đúng |
| --- | --- | --- |
| “Không có MonoBehaviour mới test được” | Adapter phải dùng Unity là bình thường | Giữ core thuần, test adapter bằng PlayMode |
| “Test cần mở Level01 thì mới đúng” | Test đang lệ thuộc cấu hình scene hơn cần thiết | Đưa luật vào RunSession và test ngay bằng `new` |
| “ScriptableObject là nơi lưu mọi dữ liệu” | Asset dùng chung có thể giữ state không mong muốn | Dùng asset cho config, model riêng cho run |
| “Có interface cho mọi class thì kiến trúc tốt hơn” | Tăng độ phức tạp mà không tạo khả năng thay thế hữu ích | Trừu tượng tại ranh giới IO/time/random cần đổi |
| “Pass unit test nghĩa là game đã chạy đúng” | Physics/UI/Animator/scene chưa được kiểm tra | Bổ sung PlayMode + build smoke test |
| “Time.deltaTime không liên quan khả năng test” | Test phải chờ frame thật và dễ thiếu ổn định | Truyền deltaSeconds hoặc abstraction clock |
| “Dùng static Instance sẽ tiện hơn” | Hidden dependency và trạng thái rò qua test/scene | Truyền dependency từ composition root |
| “Một Collider ứng với một vật phẩm duy nhất” | Prefab có thể có nhiều collider và event lặp | Domain kiểm soát ID/idempotency |
| “Test phải reset scene giữa mọi assert” | Phần luật đang đặt nhầm ở adapter | Test model thuần; PlayMode chỉ cho ranh giới Unity |

### Chi phí của việc tách lớp

Không nên biến một prototype 5 phút thành kiến trúc với 20 interface và nhiều tầng mediator. Đối với game nhỏ, một `RunSession`, một `RunSceneRoot` và adapter UI/physics là đủ. Chỉ tách thêm khi trách nhiệm, nhu cầu thay thế hoặc kiểm thử thực tế yêu cầu.

## 15. Bài thực hành: một lõi luật dùng cho hai scene

**Bối cảnh:** tạo hai scene Unity, `TutorialRoom` và `ChallengeRoom`. Cả hai dùng **cùng mã RunSession** nhưng có prefab, UI, vị trí Player và cấu hình luật khác nhau.

### Dữ kiện bắt buộc

| Thành phần | TutorialRoom | ChallengeRoom |
| --- | --- | --- |
| Số chìa khóa cần thu | 2 | 3 |
| HP ban đầu | 3 | 2 |
| Thời gian | 10 giây | 30 giây |
| Hình học | Khu vực nhỏ, ít Collider | Bản đồ có tường/obstacles |
| UI | HUD cơ bản | HUD cùng cấu trúc, skin khác nếu muốn |
| Core | `RunSession` không sửa | Chính `RunSession` đó |

### Yêu cầu kỹ thuật

- **Không** đặt `GameObject.Find("TutorialRoom")`, `SceneManager.GetActiveScene()` hoặc `Time.deltaTime` bên trong RunSession.
- Cấu hình được cấp từ hai `RunRulesAsset` khác nhau; **không chỉnh HP/timer runtime trên asset**.
- Mỗi scene có một RunSceneRoot mới; KeyPickupAdapter được bind đến root và ID riêng.
- Bắt đầu/thu chìa/gây sát thương/đi vào cổng gọi đúng API của RunSceneRoot; UI không trực tiếp tự sửa dữ liệu luật.
- Viết tối thiểu **5 EditMode tests**: Ready không nhận collect; thắng khi đủ chìa và exit; trùng ID không tăng; Pause không trừ thời gian; damage chí mạng giữ Lost.
- Có ít nhất một PlayMode test/manual integration kiểm tra trigger thực, reload scene và binding prefab.
- Khi reload ChallengeRoom, không được còn dữ liệu lượt trước trong static/singleton hoặc reference UI/Collider đã hủy.

### Các bước thực hiện

1. Tạo `RunRules.cs`, `RunSession.cs` trong phần Core, cùng test assembly có tham chiếu đúng.
2. Chạy EditMode tests trước khi tạo scene. Sửa luật bằng input/output của test, không sửa scene để “qua test”.
3. Tạo hai `RunRulesAsset` với dữ kiện bảng trên.
4. Trong mỗi scene, tạo `RunSceneRoot`, gán asset tương ứng, HUD, scripts điều khiển Player. Gán adapter Key/Damage/Exit.
5. Với key được spawn động, gọi `Bind(root, stableKeyId)`. Kiểm tra ID không trùng trong cùng run.
6. Thử đánh bại một run; chạy lại và xác nhận dữ liệu sạch. Sau đó đổi scene và xác nhận RunSession của scene mới có cấu hình đúng.
7. Thử Pause/Resume, chạm hai Collider vào một key, nhận damage sau khi Won và nhấn Start hai lần.
8. Chạy một PlayMode/integration test và ít nhất một bản build thử. Theo dõi Unity Console, frame time và sự cố missing reference.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Tạo `RunSession(new RunRules(2,3,10))` bằng `new` | Không cần Unity scene |
| Start trong Ready | Chuyển Playing đúng một lần |
| Collect cùng ID hai lần | Chỉ tăng một chìa |
| Đủ chìa nhưng chưa vào Exit | Vẫn Playing |
| Đủ chìa và vào Exit | Won, sự kiện damage muộn bị bỏ qua |
| Pause rồi Advance 100 giây | Timer không đổi |
| HP về 0 trước Exit | Lost, không thể Won sau đó |
| TutorialRoom và ChallengeRoom | Cùng core, luật theo asset khác nhau |
| Scene reload | Không giữ HP/chìa/target của run cũ |
| Prefab spawn động | Adapter nhận đúng RunSceneRoot và ID |
| PlayMode/Build | Collider, HUD, input và lifecycle hoạt động như dự kiến |

## 16. Câu hỏi ôn tập

1. Một class cần `GameObject.Find` để tính thắng có đang phụ thuộc vào scene không? Vì sao?
2. Vì sao `RunSession.Advance(float deltaSeconds)` dễ test hơn việc đọc `Time.deltaTime` bên trong lõi?
3. Composition root nên tạo object nào, còn prefab Pickup nên có trách nhiệm gì?
4. Vì sao ScriptableObject cấu hình không nên giữ `Health` hoặc `CollectedKeys` của mọi run?
5. Test EditMode có thể chứng minh điều gì, và vì sao PlayMode test vẫn cần?
6. Vì sao phải dùng ID ổn định/duy nhất thay vì đếm mọi `OnTriggerEnter` là một chìa mới?
7. Trong trường hợp hai event terminal đến gần nhau, mô hình mẫu chọn kết quả nào? Khi nào cần result resolver?
8. Vì sao `IRandomSource` có thể giúp test loot/spawn, nhưng không nên thêm vào RunSession nếu không có randomness?
9. Một prefab vừa lấy lại từ pool còn reference RunSceneRoot cũ sẽ gặp lỗi gì?
10. Khi hệ thống lớn dần, dấu hiệu nào cho thấy cần tách ProgressStore, HUD presenter hay InputGate thành adapter riêng?
11. Vì sao một bộ test RunSession xanh không chứng minh physics trigger và UI của scene đã được cấu hình đúng?
12. Những phép thử nào cần có trước khi đánh giá hệ gameplay dùng được cho nhiều scene và bản phát hành?

**Kết luận:** Hệ thống gameplay có thể kiểm thử độc lập với scene không đòi bỏ Unity, mà đòi **giữ luật chơi trong C# thuần, truyền dữ liệu đầu vào rõ ràng, dùng MonoBehaviour làm adapter và có composition root sở hữu vòng đời**. EditMode tests kiểm tra quy tắc nhanh và lặp lại được; PlayMode tests kiểm tra ranh giới engine; bản build xác nhận hành vi và hiệu năng thực tế. Tách đúng ranh giới giúp thay scene, UI, prefab hoặc thiết bị điều khiển mà không phải viết lại luật thắng/thua.

