# Truyền phụ thuộc tường minh và quản lý khởi tạo hệ thống trong Unity

Khi một game Unity còn nhỏ, script điều khiển người chơi có thể trực tiếp tìm `GameManager`, phát âm thanh qua một singleton, cập nhật UI và gọi `SceneManager`. Cách làm này giúp tạo prototype nhanh, nhưng khi game có nhiều scene và prefab, mối quan hệ giữa các script trở nên khó nhìn thấy: một tính năng có thể hỏng chỉ vì tên GameObject thay đổi, một service chưa kịp khởi tạo, hoặc scene được mở trực tiếp trong Editor.

**Truyền phụ thuộc tường minh (explicit dependency injection, DI)** là cách để đối tượng **nhận những thành phần nó cần từ bên ngoài**, thay vì tự đi tìm và tự tạo tất cả những thành phần đó. **Quản lý khởi tạo hệ thống** là cách xác định ai tạo từng thành phần, khi nào chúng sẵn sàng, ai nối chúng với nhau và khi nào chúng phải được dọn dẹp.

Trong module **GAME_UNITY**, kiến trúc này đặc biệt hữu ích khi phối hợp `MonoBehaviour`, scene, GameObject và prefab, mã C#, vật lý, UI, hình ảnh, âm thanh, hệ thống tài nguyên và kiểm thử hiệu năng trên thiết bị đích. Bài học thuộc chương **Kiến trúc mã**, tập trung vào một bộ nguyên tắc thực dụng có thể áp dụng mà không bắt buộc cài thêm framework DI.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích phụ thuộc (dependency), truyền phụ thuộc (injection) và điểm lắp ghép hệ thống (composition root).
2. Phân biệt phụ thuộc **nội bộ GameObject**, **giữa các đối tượng trong scene**, **khi tạo prefab** và **dịch vụ xuyên scene**.
3. Thiết kế luồng khởi tạo không phụ thuộc vào thứ tự `Awake` của các GameObject khác nhau.
4. Viết một ví dụ Unity dùng lớp C# thuần cho logic, `MonoBehaviour` cho tương tác engine và một composition root nối chúng.
5. Truyền tham chiếu vào prefab được `Instantiate`, tránh đọc dependency quá sớm trong `Awake` hoặc `OnEnable`.
6. Quản lý trạng thái chưa sẵn sàng, thất bại khi tải asset, event subscription và dọn dẹp sau khi chuyển scene.
7. Kiểm tra khả năng khởi động trực tiếp từng scene, tái tạo lỗi và đánh giá chi phí kiến trúc bằng phép đo thực tế.

## 2. Phụ thuộc là gì và vì sao cần làm rõ?

Một thành phần A **phụ thuộc** vào B nếu A cần B để làm việc. Ví dụ:

- `PlayerController` cần `Rigidbody2D` để điều khiển chuyển động bằng vật lý.
- `CoinPickup` cần một nơi nhận thông tin “đã nhặt xu” để cập nhật điểm.
- `HealthHud` cần trạng thái máu hiện tại để hiển thị.
- `EnemyAgent` cần mục tiêu, nhưng mục tiêu đó có thể là Player mới được sinh sau khi chuyển scene.
- `LevelLoader` cần một dịch vụ tải tài nguyên để chuẩn bị prefab trước khi mở màn.

Một số phụ thuộc là **bắt buộc**; thiếu chúng thì chức năng không thể hoạt động. Một số khác là **tùy chọn**, chẳng hạn AudioSource phát tiếng click của một giao diện phụ. Việc nêu rõ tính bắt buộc giúp quyết định nên báo lỗi, vô hiệu hóa chức năng hay dùng hành vi dự phòng.

### Ví dụ phụ thuộc bị giấu

~~~csharp
using UnityEngine;

public sealed class CoinPickupHiddenDependency : MonoBehaviour
{
    public void Collect()
    {
        GameObject.Find("GameManager")
            .GetComponent<ScoreManager>()
            .AddCoin();
    }
}
~~~

Đoạn mã này phụ thuộc vào tên GameObject `"GameManager"`, sự hiện diện của component `ScoreManager` và việc các thành phần đó đã tồn tại vào đúng thời điểm. Không có gì trong cấu hình của `CoinPickupHiddenDependency` thể hiện rõ điều kiện đó. Nếu đổi tên GameObject, mở một scene thiếu manager hoặc đối tượng không active, lệnh tìm kiếm có thể trả về `null` và gây lỗi.

Ngay cả khi chỉ gọi `Find` một lần, **vấn đề kiến trúc** vẫn còn: script tự quyết định tìm ở đâu và biết quá nhiều về cấu trúc scene. Chi phí hiệu năng của tìm kiếm lặp lại là một vấn đề khác, có thể đo và tối ưu sau.

### Ví dụ phụ thuộc được truyền vào

~~~csharp
public interface ICoinReceiver
{
    void AddCoin();
}

public sealed class CoinPickupLogic
{
    private readonly ICoinReceiver receiver;

    public CoinPickupLogic(ICoinReceiver receiver)
    {
        this.receiver = receiver
            ?? throw new System.ArgumentNullException(nameof(receiver));
    }

    public void Collect()
    {
        receiver.AddCoin();
    }
}
~~~

`CoinPickupLogic` là **lớp C# thuần**, không kế thừa `MonoBehaviour`. Người tạo đối tượng phải đưa vào một `ICoinReceiver` hợp lệ. Nhờ vậy, lớp không cần biết `ScoreManager` nằm trong scene nào, có tên GameObject gì hoặc được tạo bằng cơ chế nào.

Nguyên tắc là: **thành phần sử dụng biết nó cần làm gì; thành phần khởi tạo quyết định cung cấp ai thực hiện việc đó.**

## 3. Có những cách truyền phụ thuộc nào trong Unity?

| Cách | Ví dụ | Phù hợp khi | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Constructor injection** | `new HealthModel(maxHealth, rules)` | Class C# thuần do mình tạo | Không dùng `new` để tạo `MonoBehaviour`. |
| **Method injection** | `enemy.Initialize(player, damageService)` | Prefab được tạo lúc chạy; dependency thay theo lần spawn | Không sử dụng dependency trước khi `Initialize` hoàn thành. |
| **Property injection có kiểm soát** | `controller.SetTarget(newTarget)` | Một số phụ thuộc cần đổi sau khi khởi tạo | Xác định khi nào property hợp lệ và xử lý null. |
| **Inspector/serialized reference** | `[SerializeField] private Rigidbody2D body;` | Component, prefab, asset và scene reference cố định | Kiểm tra thiếu reference, vòng đời và giới hạn tham chiếu giữa asset/scene. |
| **Component lookup lúc khởi tạo** | `GetComponent<Rigidbody2D>()` trong `Awake` | Component nằm cùng GameObject và cấu trúc ổn định | Khai báo `RequireComponent` nếu bắt buộc; cache một lần. |
| **Composition root** | `GameSceneRoot` tạo model và gọi `Bind` trên UI/gameplay | Nối nhiều dependency theo một trình tự rõ ràng | Root phải chạy trước khi tính năng sử dụng dependency. |

Một thiết kế Unity thường **kết hợp** các cách này. Ví dụ, `Rigidbody2D` được tìm một lần trên chính Player, `TMP_Text` được gán trong Inspector, còn một lớp C# thuần quản lý điểm được tạo bằng constructor. Không nên tạo interface cho mọi trường chỉ để “đúng DI”; interface hữu ích khi muốn thay thế cách thực hiện hoặc tách hợp đồng giữa các hệ thống.

### Điều Unity serialize không làm thay cho DI

Một trường `[SerializeField]` có thể giúp Designer kéo component hoặc asset trong Inspector. Tuy nhiên, Unity **không tự serialize một interface C# bất kỳ như tham chiếu component theo cách kéo thả thông thường**. Nếu cần component thực hiện interface, có thể dùng lớp MonoBehaviour cụ thể làm trường Inspector rồi ép sang interface sau khi kiểm tra, hoặc dùng một hệ thống serialization/DI được thiết kế riêng. `[SerializeReference]` hỗ trợ một số đối tượng managed theo tham chiếu nhưng không phải lời giải tổng quát cho tham chiếu đến Unity GameObject/component.

## 4. Composition root: nơi tạo và nối các thành phần

**Composition root** là một vị trí khởi tạo có trách nhiệm lắp ghép object graph: tạo hoặc nhận dependency, truyền chúng vào consumer, rồi thông báo hệ thống đã sẵn sàng. Với Unity, composition root có thể là một `MonoBehaviour` trong Boot scene, một component của Level, hoặc một dịch vụ tạo prefab.

~~~mermaid
flowchart TD
    R[GameSceneRoot: composition root] -->|new| M[HealthModel: C# thuần]
    R -->|Bind model| H[HealthHud: MonoBehaviour]
    R -->|Bind model| P[PlayerDamage: MonoBehaviour]
    P -->|Damage| M
    M -->|Changed event| H
    H --> U[TextMeshPro UI]
~~~

Điểm quan trọng là `HealthHud` và `PlayerDamage` không gọi `FindObject...` để đoán `HealthModel` đến từ đâu. Chính `GameSceneRoot` tạo model và truyền **cùng một instance** vào cả hai thành phần.

### Ai sở hữu đối tượng?

| Đối tượng | Chủ sở hữu điển hình | Kết thúc vòng đời khi nào? |
| --- | --- | --- |
| `HealthModel` của màn hiện tại | Composition root của màn hoặc GameSession | Hết phiên màn chơi hoặc hết ván, tùy luật game |
| `HealthHud` | Scene hiện tại | Scene bị unload hoặc UI bị hủy |
| `PlayerDamage` | Player prefab/scene | Player bị hủy hoặc thay thế |
| `AudioService` dùng xuyên scene | Boot/app root | Ứng dụng kết thúc hoặc dịch vụ được chủ động giải phóng |
| Enemy prefab instance | EnemySpawner/pool | Enemy bị destroy hoặc trả vào pool |
| Handle tài nguyên được tải | Asset provider/scene loader | Không còn consumer hay instance sử dụng asset |

**Truyền dependency không chuyển quyền sở hữu một cách tự động.** Nếu `HealthHud` nhận `HealthModel`, điều đó không có nghĩa HUD được quyền hủy model. Khi dọn scene, mỗi chủ sở hữu phải dọn đúng đối tượng, subscription và tài nguyên mình quản lý.

## 5. Ví dụ C# hoàn chỉnh: logic máu độc lập với Unity

Ta xây một ví dụ nhỏ: Player có 3 máu, một lệnh gameplay gây sát thương và HUD hiển thị số máu. Logic máu nằm trong **lớp C# thuần** để có thể kiểm thử mà không cần tạo scene hoặc GameObject.

### 5.1. HealthModel

~~~csharp
using System;

public sealed class HealthModel
{
    public int Current { get; private set; }
    public int Max { get; }

    public event Action<int> Changed;

    public HealthModel(int maxHealth)
    {
        if (maxHealth <= 0)
            throw new ArgumentOutOfRangeException(
                nameof(maxHealth), "Máu tối đa phải lớn hơn 0.");

        Max = maxHealth;
        Current = maxHealth;
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || Current == 0)
            return;

        int next = Math.Max(0, Current - amount);
        if (next == Current)
            return;

        Current = next;
        Changed?.Invoke(Current);
    }

    public void RestoreFull()
    {
        if (Current == Max)
            return;

        Current = Max;
        Changed?.Invoke(Current);
    }
}
~~~

Lớp này không gọi `GetComponent`, `SceneManager` hay bất kỳ API Unity nào. Constructor bắt buộc nhận giá trị máu hợp lệ; method chỉ phát `Changed` khi giá trị thực sự đổi. Bạn có thể dùng lớp trong test C# thuần hoặc trong Unity Test Framework để kiểm tra quy tắc mà không cần phụ thuộc vào khung hình hay vòng đời `MonoBehaviour`.

### 5.2. PlayerDamage: cầu nối giữa gameplay và model

~~~csharp
using UnityEngine;

public sealed class PlayerDamage : MonoBehaviour
{
    private HealthModel health;

    public void Bind(HealthModel model)
    {
        if (model == null)
        {
            Debug.LogError("PlayerDamage cần HealthModel.", this);
            enabled = false;
            return;
        }

        health = model;
        enabled = true;
    }

    public void TakeHit(int damage)
    {
        if (health == null)
        {
            Debug.LogError("PlayerDamage chưa được Bind.", this);
            return;
        }

        health.ApplyDamage(damage);
    }
}
~~~

`PlayerDamage` được gắn lên Player trong scene. Nó không tự tạo `HealthModel` và không tìm `GameSession` bằng tên. Một đối tượng sở hữu quá trình khởi tạo sẽ gọi `Bind` đúng một lần hoặc gọi lại có chủ đích khi bắt đầu ván mới. Bạn có thể nối `TakeHit(1)` vào nút UI dùng để thử, hoặc gọi từ logic va chạm khi triển khai gameplay.

**Lưu ý:** `enabled = false` ngăn các callback cập nhật của MonoBehaviour phù hợp, nhưng không phải cơ chế bảo mật hoặc cơ chế ngăn mọi lời gọi trực tiếp đến một public method; vì vậy `TakeHit` vẫn kiểm tra `health == null`. Quy tắc tránh gọi khi chưa Bind phải được bảo đảm ở nơi điều phối game.

### 5.3. HealthHud: lắng nghe nhưng không sở hữu model

Ví dụ dùng `TMP_Text` của TextMeshPro:

~~~csharp
using TMPro;
using UnityEngine;

public sealed class HealthHud : MonoBehaviour
{
    [SerializeField] private TMP_Text healthLabel;

    private HealthModel observed;
    private bool subscribed;

    public void Bind(HealthModel model)
    {
        Unsubscribe();
        observed = model;

        if (isActiveAndEnabled)
            Subscribe();

        RefreshCurrent();
    }

    private void OnEnable()
    {
        Subscribe();
        RefreshCurrent();
    }

    private void OnDisable()
    {
        Unsubscribe();
    }

    private void OnDestroy()
    {
        Unsubscribe();
        observed = null;
    }

    private void Subscribe()
    {
        if (observed == null || subscribed)
            return;

        observed.Changed += UpdateLabel;
        subscribed = true;
    }

    private void Unsubscribe()
    {
        if (observed != null && subscribed)
            observed.Changed -= UpdateLabel;

        subscribed = false;
    }

    private void RefreshCurrent()
    {
        if (observed != null)
            UpdateLabel(observed.Current);
    }

    private void UpdateLabel(int current)
    {
        if (healthLabel != null)
            healthLabel.text = "HP: " + current;
    }
}
~~~

Tại sao vừa có `OnEnable` vừa có `Bind`? `OnEnable` có thể được Unity gọi **trước** khi composition root truyền model; khi đó `observed == null` và phương thức chỉ bỏ qua. Sau đó root gọi `Bind`, HUD đăng ký nếu đang active và hiển thị giá trị hiện tại. Nếu HUD bị tắt rồi bật lại, cặp `OnDisable`/`OnEnable` sẽ dọn và nối lại subscription.

`Unsubscribe` chạy trước khi thay model để tránh giữ callback trên model cũ. `RefreshCurrent` giúp UI mới xuất hiện hiển thị trạng thái **đã có sẵn**, không phụ thuộc vào việc nó đã chứng kiến sự kiện thay đổi máu trước đó hay chưa.

## 6. GameSceneRoot: điều phối khởi tạo theo thứ tự rõ ràng

Composition root đặt trong scene:

~~~csharp
using UnityEngine;

public sealed class GameSceneRoot : MonoBehaviour
{
    [SerializeField, Min(1)] private int initialHealth = 3;
    [SerializeField] private PlayerDamage playerDamage;
    [SerializeField] private HealthHud healthHud;

    private HealthModel health;

    private void Awake()
    {
        if (playerDamage == null || healthHud == null)
        {
            Debug.LogError(
                "GameSceneRoot thiếu PlayerDamage hoặc HealthHud.", this);
            enabled = false;
            return;
        }

        health = new HealthModel(initialHealth);

        // Cùng một instance model được truyền cho hai consumer.
        playerDamage.Bind(health);
        healthHud.Bind(health);
    }

    public void ResetForNewRun()
    {
        if (health != null)
            health.RestoreFull();
    }
}
~~~

**Thiết lập scene:**

1. Tạo Player GameObject và gắn `PlayerDamage`.
2. Tạo Canvas, một nhãn TextMeshPro và một GameObject gắn `HealthHud`; gán nhãn vào trường `Health Label`.
3. Tạo GameObject `GameSceneRoot`, gắn script và kéo PlayerDamage, HealthHud vào hai trường tương ứng trong Inspector.
4. Nhấn Play: root tạo `HealthModel(3)` và truyền vào hai component, HUD hiển thị `HP: 3`.
5. Gọi `PlayerDamage.TakeHit(1)` bằng một nút thử hoặc sự kiện gameplay: HUD chuyển thành `HP: 2`. Gọi `GameSceneRoot.ResetForNewRun()` để đưa máu trở lại 3.

**Điểm quan trọng về thứ tự:** Không có bảo đảm tổng quát rằng `GameSceneRoot.Awake` sẽ chạy **trước** `HealthHud.OnEnable` trên GameObject khác. Ví dụ này an toàn vì `HealthHud.OnEnable` biết xử lý khi chưa được Bind, còn model chỉ được dùng sau bước Bind. Với gameplay phức tạp, một bước **Ready/StartGameplay** tường minh sau khi root cấu hình xong sẽ giúp ngăn Input, AI hay physics tương tác trước khi toàn bộ dependency sẵn sàng.

### Không biến composition root thành nơi chứa toàn bộ logic

Root nên **tạo và nối** các service, không cần tự làm tính sát thương, phát âm thanh, điều khiển AI, cập nhật UI hay lưu file. Khi root ngày càng lớn, có thể tách một `GameSessionRoot` cho dịch vụ phiên chơi, một `LevelRoot` cho nội dung scene và một factory cho prefab. Điều cần giữ là **quyền sở hữu và điểm khởi tạo rõ ràng**, không phải số lượng lớp nhiều nhất.

## 7. Awake, OnEnable, Start và trạng thái sẵn sàng

Các callback quen thuộc của MonoBehaviour có ý nghĩa khác nhau:

| Callback/giai đoạn | Mục đích thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| `Awake` | Cache component cùng GameObject; kiểm tra các trường đã được gán sẵn | Tìm một service từ GameObject khác rồi giả định nó đã chạy `Awake` trước |
| `OnEnable` | Đăng ký callback khi component hoạt động; bật tương tác đã có dependency | Cố dùng một dependency chỉ được truyền sau khi đối tượng active |
| `Start` | Thực hiện thao tác khi component đã được kích hoạt và trước lần cập nhật đầu tiên | Coi đó là một “khởi tạo toàn cục” có thứ tự cố định giữa mọi component |
| `Initialize/Bind` do dự án định nghĩa | Nhận dependency, reset state hoặc hoàn tất một pha cấu hình | Gọi lặp không kiểm soát; để consumer sử dụng dependency trước khi hoàn tất |
| `OnDisable` | Hủy subscription gắn với trạng thái active | Để lại listener trong publisher sống lâu |
| `OnDestroy` | Dọn resource/subscription thuộc vòng đời object | Giả định mọi đối tượng trong mọi trạng thái đều sẽ có cùng chuỗi callback |

Trong khởi động scene thông thường, `Awake` và `OnEnable` của các đối tượng được xử lý trước `Start` tương ứng, nhưng **thứ tự giữa các GameObject không nên dùng làm hợp đồng**. Object inactive, object tạo lúc chạy, thay đổi Enter Play Mode Options, script execution order hoặc việc bật/tắt component có thể thay đổi thời điểm callback.

### Khởi tạo theo trạng thái

Với một hệ thống cần nhiều bước, nên định nghĩa trạng thái thay vì dùng một biến `initialized` chung chung:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Configuring: Nhận cấu hình và dependency
    Configuring --> Loading: Tải tài nguyên cần thiết
    Loading --> Ready: Thành công, nối xong các thành phần
    Loading --> Failed: Có lỗi
    Ready --> Running: StartGameplay
    Running --> Stopping: Rời màn hoặc kết thúc ván
    Stopping --> Disposed: Dọn tài nguyên, subscription
    Failed --> Disposed: Dọn operation/handle hợp lệ
    Disposed --> [*]
~~~

Không phải hệ thống nào cũng cần đủ các trạng thái. Với một Coin prefab đơn giản, `Bind` rồi `SetActive(true)` có thể đủ. Với hệ thống tải scene và asset bất đồng bộ, trạng thái `Loading`, `Ready` và `Disposed` giúp tránh các thao tác được gọi sai thời điểm.

## 8. Truyền phụ thuộc khi Instantiate prefab

Prefab asset chỉ biết các cấu hình lưu trong prefab và những asset/component được liên kết hợp lệ. Nó **không thể lưu trực tiếp một reference bền vững đến Player trong một scene bất kỳ**. Vì vậy, prefab Enemy được tạo lúc chạy thường cần được bên tạo truyền mục tiêu hoặc dịch vụ.

### 8.1. Một enemy nhận mục tiêu qua Initialize

~~~csharp
using UnityEngine;

public sealed class EnemyChase : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 2f;

    private Transform target;
    private bool ready;

    public void Initialize(Transform newTarget)
    {
        target = newTarget;
        ready = target != null;
    }

    private void Update()
    {
        if (!ready || target == null)
            return;

        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            speed * Time.deltaTime
        );
    }
}
~~~

Spawner:

~~~csharp
using UnityEngine;

public sealed class EnemySpawner : MonoBehaviour
{
    [SerializeField] private EnemyChase enemyPrefab;
    [SerializeField] private Transform player;
    [SerializeField] private Transform spawnPoint;

    public void SpawnEnemy()
    {
        if (enemyPrefab == null || player == null || spawnPoint == null)
        {
            Debug.LogError("EnemySpawner thiếu prefab, target hoặc spawn.", this);
            return;
        }

        EnemyChase enemy = Instantiate(
            enemyPrefab, spawnPoint.position, spawnPoint.rotation);

        enemy.Initialize(player);
    }
}
~~~

`EnemyChase` không cần `GameObject.FindWithTag("Player")` mỗi frame. Spawner biết đối tượng nào là Player và truyền thẳng reference đó. Nếu Player respawn thành một GameObject mới, nơi quản lý respawn phải truyền lại mục tiêu cho các enemy cần theo Player mới; **cache tới Player đã bị destroy không tự cập nhật**.

Ví dụ cố ý dùng `Transform` để minh họa dependency và chuyển động đơn giản. Nếu enemy có `Rigidbody2D`/`Rigidbody` và tương tác vật lý, cần thiết kế motor di chuyển qua API vật lý phù hợp, không tùy tiện dịch chuyển Transform trong Update như một giải pháp vật lý đầy đủ.

### 8.2. Cẩn thận với callback chạy trước Initialize

Một prefab **đang active** có thể thực thi `Awake` và `OnEnable` trong lúc gọi `Instantiate`, trước khi `SpawnEnemy` có thể gọi `Initialize`. Do đó:

- `Awake` nên cache component nội bộ, không truy cập `target` chưa được truyền.
- `OnEnable` phải xử lý được trạng thái chưa ready hoặc chờ cơ chế cấu hình trước khi kích hoạt.
- Nếu bắt buộc có dependency trước khi `OnEnable`, có thể dùng prefab root **inactive**, tạo instance, cấu hình rồi bật nó theo một quy trình rõ ràng.
- Với object pooling, gán target và reset gameplay state **trước khi** `SetActive(true)` mỗi lần lấy từ pool.

Chỉ tắt instance active ngay sau `Instantiate` **không ngăn những callback có thể đã chạy**. Nếu cần khởi tạo nhiều dependency qua nhiều bước, dùng `Initialize` trả về trạng thái thành công hoặc một controller chỉ cho phép `StartGameplay` khi toàn bộ bước hoàn tất.

### 8.3. Một Factory không cần biết mọi chi tiết Enemy

Khi có nhiều loại enemy, có thể tách `EnemyFactory` nhận prefab và dependency, sau đó trả một instance đã cấu hình. Các hệ thống khác gọi `factory.Spawn(...)` thay vì tự `Instantiate` và tự tìm Player. Factory giúp gom quy tắc tạo object, thiết lập parent, cấu hình target, đăng ký với pool và xử lý lỗi vào một nơi.

Tuy nhiên, nếu game chỉ có một Enemy và một Spawner, script `EnemySpawner` ở ví dụ trên đã có thể đóng vai trò factory. Đừng thêm nhiều lớp trung gian chỉ để đổi tên một lời gọi API.

## 9. Phân chia vòng đời: ứng dụng, phiên chơi, scene và object

Một câu hỏi quan trọng hơn “có dùng singleton không?” là **dependency cần sống bao lâu?** Nếu vòng đời không rõ, việc truyền đúng reference lúc đầu vẫn có thể sai sau khi chuyển scene.

| Phạm vi | Ví dụ dependency | Ai tạo? | Ai dọn? |
| --- | --- | --- | --- |
| Ứng dụng (*app scope*) | Audio settings, một dịch vụ chung, dữ liệu cấu hình | Boot/app root | App root khi kết thúc hoặc khi thay thế service |
| Phiên chơi (*game session*) | Điểm, mạng, tiến độ ván hiện tại | GameSession root khi bắt đầu ván | Khi kết thúc/đổi ván theo luật game |
| Scene (*scene scope*) | Camera, HUD, LevelController, enemy manager | Level composition root / scene | Scene root khi unload |
| Đối tượng (*object scope*) | Rigidbody, animation controller, trạng thái Enemy | Prefab/factory | Object được destroy hoặc trả về pool |
| Lượt sử dụng của pool | Target, chủ sở hữu viên đạn, timer | Spawner/factory mỗi lần `Get` | Khi `Release` về pool |

### Dịch vụ xuyên scene

Đối tượng được đánh dấu `DontDestroyOnLoad` có thể tiếp tục tồn tại sau lần tải scene mới bằng `Single`. Nhưng điều đó **không làm cho các reference tới Camera, Player hay HUD của scene cũ tiếp tục hợp lệ**. Một LevelRoot mới nên kết nối lại scene-local consumer với dịch vụ sống lâu; dịch vụ không nên tự động giữ mọi GameObject mà nó từng nhìn thấy.

Một cấu trúc thường gặp:

~~~text
Boot
  AppRoot
    AudioService
    AssetProvider

Level01
  LevelRoot
    Player
    LevelHud
    EnemySpawner

Level02
  LevelRoot mới
    Player mới
    LevelHud mới
    EnemySpawner mới
~~~

Boot phải được tải trước khi các LevelRoot yêu cầu app-level service. Nếu dùng `LoadSceneMode.Additive` để giữ scene dịch vụ, scene đó chỉ tồn tại khi còn loaded; nếu vô tình unload Boot/service scene, object thuộc scene có thể bị hủy trừ khi đã được chuyển sang `DontDestroyOnLoad`.

### Phụ thuộc qua scene nên được cấp thế nào?

Với một LevelRoot cần AudioService từ Boot, cần một hợp đồng rõ:

1. Boot tạo AudioService và xác nhận sẵn sàng.
2. Hệ thống chuyển scene nhận reference đến service này.
3. Khi mở Level01, nó chuyển reference cho LevelRoot hoặc gọi phương thức `Initialize(appServices)` qua một bước điều phối rõ ràng.
4. LevelRoot cấp AudioService cho consumer trong scene.
5. Khi Level01 unload, các consumer hủy subscription; AudioService tiếp tục sống nếu Boot còn cần.

Một singleton có thể được dùng làm **điểm truy cập bootstrap** trong một dự án nhỏ, nhưng nó là một dạng **service locator** nếu mọi script gọi trực tiếp `AudioManager.Instance` ở bất kỳ nơi nào. Phương án này che dependency và gây khó test. Ngay cả khi có singleton ở biên khởi tạo, hãy ưu tiên **truyền service tới consumer** thay vì để consumer tự phụ thuộc vào global state.

## 10. Tránh vòng phụ thuộc và thứ tự khởi tạo ngầm

Giả sử `UIManager.Awake` gọi `GameManager.Instance` để đọc điểm, trong khi `GameManager.Awake` gọi `UIManager.Instance` để hiển thị trạng thái. Đây là một **vòng phụ thuộc**: cả hai kỳ vọng bên kia tồn tại và sẵn sàng trước.

~~~mermaid
flowchart LR
    A[UIManager.Awake] --> B[GameManager đã ready?]
    B --> C[GameManager.Awake]
    C --> D[UIManager đã ready?]
    D --> A
~~~

Cách xử lý:

- **Tách dữ liệu và hiển thị:** GameSession chứa điểm; UI đăng ký lắng nghe sau khi model đã được tạo.
- **Dùng composition root:** root tạo các thành phần không vòng phụ thuộc, rồi gọi `Bind` cho các consumer.
- **Tạo pha Ready:** các hệ thống thực thi tương tác sau khi mọi dependency thiết yếu đã được cấp.
- **Dùng sự kiện theo hướng rõ:** model phát `Changed`; UI lắng nghe, model không cần giữ một UI cụ thể.

`Script Execution Order` trong Project Settings đôi khi giúp giải quyết thứ tự đặc thù nhưng thường làm tăng phụ thuộc vào cấu hình Editor. Nó không sửa được một thiết kế mà hai lớp buộc phải được tạo trước nhau. Hãy dùng explicit initialization làm quy tắc chính khi có thể.

### Dấu hiệu một dependency cần đưa ra ngoài

Nếu một script đồng thời gọi `GameObject.Find`, truy vấn một singleton toàn cục, tạo prefab, ghi save và cập nhật Canvas, hãy xác định nhiệm vụ cốt lõi của script. Có thể chia ra:

- Một lớp logic game nhận interface hợp đồng.
- Một adapter MonoBehaviour tương tác với Unity.
- Một factory tạo prefab.
- Một root quản lý khởi tạo và quyền sở hữu.

Việc tách này hữu ích khi nhiều thay đổi hoặc test cần can thiệp vào các phần khác nhau; không nhất thiết tạo bốn class cho một thao tác đơn giản ở prototype.

## 11. Khởi tạo bất đồng bộ: scene, asset và dịch vụ

Không phải dependency nào cũng sẵn sàng ngay trong `Awake`. Tải prefab bằng Addressables, tạo kết nối mạng, đọc dữ liệu lưu hoặc chuyển scene bằng `LoadSceneAsync` đều có thể cần thời gian.

Một luồng an toàn cần có:

1. **Bắt đầu yêu cầu:** ghi nhận owner và trạng thái `Loading`.
2. **Chờ kết quả:** cập nhật giao diện loading, không cho gameplay phụ thuộc vào asset chưa có.
3. **Kiểm tra thành công:** chỉ tạo object/pool hoặc truyền dependency khi kết quả hợp lệ.
4. **Lắp ghép:** tạo hoặc cấu hình các consumer, sau đó phát tín hiệu `Ready`.
5. **Bắt đầu gameplay:** mở input, AI hoặc hệ thống tương tác.
6. **Dọn dẹp:** nếu người chơi chuyển scene trong lúc tải, xử lý operation và các handle do owner giữ.

~~~mermaid
sequenceDiagram
    participant S as SceneController
    participant L as AssetLoader
    participant R as LevelRoot
    participant G as Gameplay
    S->>L: Load enemy prefab / config
    L-->>S: Succeeded + handle (sau khi tải xong)
    S->>R: Initialize(dependencies)
    R->>G: Bind model, services, prefabs
    R-->>S: Ready
    S->>G: StartGameplay
    Note over S,L: Nếu scene đóng trước khi tải xong, owner dọn operation/handle đúng quy tắc
~~~

### Quy tắc quản lý kết quả đến muộn

Ví dụ, người chơi bấm chuyển từ Level01 sang MainMenu trong lúc một prefab đang tải. Khi kết quả tải về, Level01 có thể đã bị unload. Nếu callback vẫn gọi `Instantiate` và gán UI cho scene đã hủy, game sẽ gặp lỗi hoặc giữ object không ai sở hữu.

Giải pháp là kiểm tra **owner còn sống và yêu cầu còn hiệu lực không** tại thời điểm dùng kết quả. Mỗi operation phải có một chủ sở hữu và đường dọn khi thất bại, khi hủy scene hoặc khi hoàn thành. Với Addressables, phải giữ và `Release` operation handle theo đúng vòng đời, không tự coi `StopCoroutine` là lệnh hủy hoàn toàn việc tải của Addressables.

Không nên dùng `async void Awake()` rồi mặc định Unity chờ xong tác vụ trước khi chạy những component khác. Unity không tự xem mọi `Task` trong mã người dùng là một phần của chu trình “khởi tạo scene sẵn sàng”. Nếu chọn async/await, cần có cơ chế báo `Ready`, xử lý lỗi và huỷ yêu cầu tường minh; nếu chọn coroutine, cũng phải làm rõ quyền sở hữu và thời điểm có thể tiếp tục.

## 12. Xử lý lỗi khởi tạo và đảm bảo cấu hình hợp lệ

Trong một game thật, thiếu dependency là lỗi cấu hình nên được phát hiện sớm. Không để hệ thống âm thầm chạy với `null` rồi chỉ phát `NullReferenceException` sau vài màn.

| Vấn đề | Phát hiện lúc nào? | Hướng xử lý |
| --- | --- | --- |
| Chưa gán reference Inspector | Khi root khởi tạo hoặc kiểm tra Editor | `Debug.LogError(..., this)`, ngừng khởi tạo tính năng |
| Thiếu component trên prefab | Khi tạo hoặc validate prefab | `[RequireComponent]` nếu phù hợp và kiểm tra ở `Awake`/factory |
| Service chưa ready | Trước `Bind` hoặc `StartGameplay` | Giữ consumer trong trạng thái chờ; không sử dụng dependency |
| Tải prefab thất bại | Sau khi operation hoàn tất | Thông báo lỗi, dọn handle, cho thử lại hoặc thoát màn |
| Scene không có Boot service khi mở trực tiếp | Khi LevelRoot được khởi tạo | Dùng quy trình test bootstrap hoặc thông báo thiếu service rõ ràng |
| Dependency đổi sau respawn | Khi Player cũ bị hủy và Player mới được tạo | Factory/owner cấp lại target; dọn callback đến object cũ |
| Event được đăng ký hai lần | Khi bật/tắt hoặc Bind nhiều lần | Hủy/đăng ký đối xứng; chống bind lặp không kiểm soát |
| Dọn đối tượng trước consumer | Khi unload scene hoặc đóng phiên | Dừng sử dụng, huỷ subscription, dọn object phụ thuộc rồi mới release asset/service |

### OnValidate và kiểm tra Editor

`OnValidate` có thể hữu ích để cảnh báo một số cấu hình Inspector sai khi dữ liệu được sửa trong Editor. Tuy vậy, nó không thay thế kiểm tra runtime vì object có thể được tạo động, reference có thể thay đổi hoặc dữ liệu bị thiếu trong build. Tránh thực hiện logic game, spawn hoặc phụ thuộc vào trạng thái runtime trong `OnValidate`.

Khi thiếu dependency bắt buộc, cách đơn giản thường tốt hơn fallback “tự tìm bất kỳ đối tượng nào” vì fallback có thể bắt nhầm Player, Camera hoặc AudioService trong một scene lớn.

## 13. ScriptableObject, event bus và framework DI: khi nào cần?

Những công cụ khác có thể hỗ trợ kiến trúc nhưng không tự thay thế explicit initialization.

### ScriptableObject cho dữ liệu cấu hình

`ScriptableObject` phù hợp để chứa dữ liệu dùng chung như tốc độ enemy, mức sát thương hoặc thông số âm thanh. Composition root có thể giữ trường `[SerializeField] private EnemyConfig config;` và truyền dữ liệu từ config vào consumer.

~~~csharp
using UnityEngine;

[CreateAssetMenu(menuName = "Game/Enemy Config")]
public sealed class EnemyConfig : ScriptableObject
{
    [Min(0f)] public float moveSpeed = 2f;
    [Min(1)] public int maxHealth = 3;
}
~~~

Một asset ScriptableObject có thể được nhiều prefab và scene tham chiếu. Vì thế, không nên tự ý thay đổi asset cấu hình dùng chung thành **trạng thái ván chơi đang diễn ra**; mọi người dùng có thể nhìn thấy cùng một giá trị mutable và trạng thái runtime có thể gây nhầm lẫn trong Editor. Nếu cần state riêng, hãy tạo một model runtime hoặc một bản sao dữ liệu được sở hữu rõ.

### Event bus và callback

Event bus giúp các thành phần không cần giữ tham chiếu trực tiếp đến mọi consumer. Tuy nhiên, consumer vẫn phụ thuộc vào **hợp đồng sự kiện**, phải biết đăng ký lúc nào và hủy đăng ký lúc nào. Event bus toàn cục có thể biến thành dependency ẩn nếu mọi hệ thống tự đăng ký mà không quản lý vòng đời.

Hãy dùng event khi có nhiều consumer độc lập quan tâm đến cùng thay đổi; với một lời gọi trực tiếp từ Player tới một component đã biết, truyền reference có thể dễ hiểu hơn.

### Framework DI

Các framework DI chuyên dụng có thể hỗ trợ binding interface, scope, factory và lifecycle. Chúng thường hữu ích ở dự án lớn, nhiều nhóm hoặc khi số dependency khiến việc nối thủ công khó kiểm soát. Dù dùng framework, vẫn cần quyết định **ai sở hữu service, khi nào nó ready, object nào thuộc scene, object nào được pool và cách dọn khi tải thất bại**.

Không cần cài framework để áp dụng nguyên tắc trong bài. Một `GameSceneRoot`, vài phương thức `Bind` và các lớp C# có constructor rõ ràng đã là nền tảng tốt.

## 14. Kiểm thử kiến trúc mà không phụ thuộc vào thứ tự may rủi

Một lợi ích của DI tường minh là **có thể thay dependency bằng bản giả lập** khi kiểm thử. Ví dụ với `CoinPickupLogic` và `ICoinReceiver` ở mục 2:

~~~csharp
public sealed class FakeCoinReceiver : ICoinReceiver
{
    public int Calls { get; private set; }

    public void AddCoin()
    {
        Calls++;
    }
}
~~~

Đoạn kiểm tra độc lập:

~~~csharp
FakeCoinReceiver receiver = new FakeCoinReceiver();
CoinPickupLogic pickup = new CoinPickupLogic(receiver);
pickup.Collect();

// Kết quả mong đợi: receiver.Calls == 1.
~~~

Ví dụ này có thể chuyển thành unit test C# với các assertion phù hợp. Test không cần mở scene, tìm GameObject hay chạy physics. Với `HealthModel`, có thể thử `ApplyDamage(1)`, `ApplyDamage(99)`, `RestoreFull()` và kiểm tra giá trị/số lần `Changed`.

**Nhưng unit test chưa đủ:** UI TextMeshPro, prefab Inspector, hệ vật lý 2D/3D, tải scene, âm thanh và tài nguyên cần được kiểm thử tích hợp trong Unity và bản build.

### Ma trận tình huống tối thiểu

| Tình huống | Điều cần xác minh |
| --- | --- |
| Bắt đầu từ Boot scene | App services được tạo trước khi LevelRoot cần tới |
| Vào Level01 lần đầu | HealthModel được truyền đúng cho HUD và PlayerDamage |
| Gây sát thương | Model đổi một lần, HUD phản hồi đúng |
| Tắt/bật HUD | Không nhân đôi subscription, HUD đọc lại giá trị hiện tại |
| Unload Level01 | Consumer hủy listener; scene service được dọn đúng vòng đời |
| Chuyển Level01 → Level02 | Consumer của màn mới nhận service hợp lệ, không giữ HUD/Camera cũ |
| Spawn enemy prefab | Target được truyền; không chạy logic phụ thuộc trước Initialize |
| Player bị hủy rồi respawn | Enemy được cấp target mới hoặc ngừng truy cập mục tiêu cũ |
| Mở trực tiếp Level01 trong Editor | Có bootstrap thử nghiệm hoặc thông báo lỗi cấu hình rõ |
| Play → Stop → Play khi tắt Domain Reload | Không giữ static singleton/event từ lượt trước ngoài ý muốn |
| Hủy scene lúc tải asset | Kết quả tải đến muộn không tạo GameObject vào scene đã unload |
| Chạy build trên thiết bị đích | Không lỗi tham chiếu/khởi tạo; CPU, GC và memory trong giới hạn dự án |

### Hiệu năng cũng cần đo

DI tường minh thường giảm việc `Find` lặp lại nhưng không tự tối ưu mọi thứ. Tạo quá nhiều service, đăng ký event không dọn, tải tài nguyên quá sớm hoặc sinh prefab sai vòng đời vẫn có thể gây lỗi hiệu năng.

Đo với Unity Profiler trên scene đại diện:

- Thời gian vào scene và thời gian đến khi gameplay sẵn sàng.
- Số instance được tạo/hủy, thời gian khởi tạo component và spike tại `Instantiate`.
- CPU và GC allocation trong vòng lặp gameplay.
- Số event listener hoặc instance service còn sau khi đổi scene nhiều lần.
- Bộ nhớ tài nguyên được giữ bởi scene, pool và các handle.

Chỉ kết luận hiệu quả khi có dữ liệu trên **thiết bị mục tiêu**, không dựa vào số lượng class ít hơn hoặc cảm nhận trong Unity Editor.

## 15. Bài thực hành: thiết kế hệ thống điểm và UI theo DI tường minh

**Bối cảnh:** xây một game Unity 2D nhỏ có scene `Boot`, `MainMenu` và `Level01`. Player nhặt Coin để tăng điểm; UI hiển thị điểm; một Enemy prefab được sinh để đuổi theo Player. Level có thể được khởi động lại hoặc chuyển về menu.

### Dữ kiện bắt buộc

- Level01 có Player, ba Coin, một HUD và một EnemySpawner.
- Mỗi Coin tăng đúng **1 điểm** khi được nhặt; cùng một Coin không được tính hai lần.
- HUD hiển thị `0/3` rồi `1/3`, `2/3`, `3/3` theo tiến độ nhặt.
- EnemyPrefab nhận `Transform` mục tiêu từ Spawner khi được tạo.
- Điểm của một ván được reset khi người chơi chọn **New Game**, không reset tùy tiện vì HUD được tạo lại.
- Khi Level01 bị unload, các listener của HUD phải được hủy.
- Khởi động trực tiếp Level01 trong Editor phải có một quy trình test rõ ràng: cấp đủ dependency hoặc báo thiếu dependency có ý nghĩa.

### Công việc thực hiện

1. **Phân tích dependency:** vẽ sơ đồ Coin → ScoreModel → HUD; EnemySpawner → EnemyPrefab → Player target. Xác định thứ gì được tạo trong scene và thứ gì được truyền.
2. **Viết model C# thuần:** tạo `ScoreModel` có `Current`, sự kiện `Changed`, `AddCoin` và `ResetForNewRun`. Không dùng `MonoBehaviour` trong model.
3. **Xây composition root:** tạo `LevelRoot` nhận các tham chiếu Inspector cần thiết, tạo model và gọi `Bind` cho Coin handler/HUD; bảo đảm có bước `Ready` trước khi cho gameplay tương tác.
4. **Gắn prefab:** Coin prefab có collider trigger; cần cơ chế thông báo đến model được truyền khi spawn/đặt trong scene. Tránh `Find("GameManager")` hoặc truy cập singleton từ Coin.
5. **Tạo enemy bằng factory/spawner:** dùng `Instantiate` và `Initialize(playerTransform)`, không đọc target chưa sẵn sàng trong `Awake`/`OnEnable`.
6. **Kiểm tra vòng đời:** vào Level01, nhặt hai Coin, tắt/bật HUD, chuyển về menu rồi vào lại; xác minh UI không đăng ký sự kiện trùng và dữ liệu phiên theo đúng luật.
7. **Kiểm tra trường hợp lỗi:** bỏ trống một reference Inspector, tạo scene không có Boot, hủy Player trước Enemy và xem thông báo/hành vi xử lý.
8. **Tạo bản build:** chạy từ scene Boot, xác minh điểm/AI/UI và ghi nhận log, thời gian tải, frame time trong điều kiện thiết bị đích.

### Bảng ghi nhận

| Hạng mục | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| Khởi tạo Level01 | Một ScoreModel, HUD và Coin nhận đúng dependency | … |
| Nhặt Coin thứ nhất | Điểm 1, HUD `1/3`, callback chạy một lần | … |
| Nhặt đủ ba Coin | Điểm 3, HUD `3/3` | … |
| Tắt/bật HUD | HUD đọc lại điểm hiện tại, không nhân đôi listener | … |
| Tạo Enemy | Enemy nhận đúng Player target | … |
| Respawn Player | Enemy ngừng dùng target cũ và nhận target mới nếu luật game yêu cầu | … |
| Unload Level01 | Không có callback tới HUD bị hủy | … |
| New Game | Điểm reset tại đúng thời điểm, không vì một scene bất kỳ được mở | … |
| Thiếu dependency | Báo lỗi rõ, chức năng không chạy âm thầm với trạng thái sai | … |
| Chạy build | Gameplay đúng như trong Editor, không có lỗi khởi tạo mới | … |

### Gợi ý tự đối chiếu

Một phương án đạt yêu cầu sẽ thể hiện rõ **người tạo và chủ sở hữu** của model, prefab và service; consumer nhận dependency qua `Bind`/`Initialize` hoặc Inspector; bước Ready đứng trước hành động gameplay; subscription được dọn đúng vòng đời. Nếu model có thể được test độc lập không cần scene, khi thay đổi từ UI TextMeshPro sang UI khác cũng ít phải sửa luật cộng điểm.

## 16. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Mọi script gọi `GameManager.Instance` để làm mọi việc | Dependency ẩn, khó test, root trở thành khối xử lý quá lớn | Truyền interface/service vào consumer tại điểm khởi tạo |
| Cứ dùng `GetComponent` trong mọi `Update` | Lặp tìm kiếm dù component không đổi | Cache trong `Awake` hoặc nhận từ Inspector |
| Tạo `MonoBehaviour` bằng `new` | Không có lifecycle/component hợp lệ của Unity | Dùng `AddComponent` hoặc `Instantiate` prefab |
| Tin rằng `Awake` của manager luôn chạy trước `Awake` của UI | Lỗi chỉ xuất hiện theo scene hoặc thứ tự khởi tạo | Composition root, Bind và trạng thái Ready |
| `Enemy.Awake` dùng target chỉ được gán sau `Instantiate` | Null hoặc hành vi sai ngay khi spawn | Gate callback; cấu hình trước khi active nếu cần |
| Không hủy subscription khi unload scene | Publisher giữ callback của object cũ | `OnDisable`/`OnDestroy` hoặc dispose rõ ràng |
| Dùng ScriptableObject asset làm bộ đếm runtime được ghi tùy ý | State bị chia sẻ và khó reset | Tạo runtime model riêng, dùng asset cho cấu hình |
| Service xuyên scene giữ Camera/HUD của level cũ | Tham chiếu tới object đã bị destroy | Scene-local rebinding hoặc registration có dọn |
| Đóng scene khi asset đang load nhưng bỏ qua kết quả đến muộn | Rò handle, spawn sai scene | Owner quản lý operation, kiểm tra yêu cầu còn hiệu lực |
| Cài framework DI trước khi hiểu vòng đời dependency | Tăng độ phức tạp, không giải quyết lỗi sở hữu | Bắt đầu bằng sơ đồ phụ thuộc và composition root đơn giản |

## 17. Câu hỏi ôn tập

1. Khác biệt giữa **tự tìm dependency** và **được truyền dependency** là gì? Hãy nêu một trường hợp thay tên GameObject khiến hai cách có độ rủi ro khác nhau.
2. Vì sao một lớp `HealthModel` có constructor hợp lệ nhưng một `MonoBehaviour` không được tạo bằng `new` như lớp C# bình thường?
3. Trong ví dụ `GameSceneRoot`, tại sao `HealthHud.OnEnable` phải chấp nhận trường hợp `observed == null`?
4. Vì sao gọi `Initialize` sau `Instantiate` có thể là quá muộn nếu script prefab dùng dependency trong `Awake`?
5. Khi chuyển Level01 sang Level02, tại sao AudioService có thể tồn tại tiếp nhưng HUD và Camera cần được nối lại?
6. Khi đang tải Addressables, người chơi chuyển về menu. Thành phần nào chịu trách nhiệm quyết định còn dùng kết quả tải hay phải dọn handle?
7. Khi nào nên dùng interface, khi nào chỉ cần trường `[SerializeField]` gán component trực tiếp?
8. Một scene chạy đúng trong Editor nhưng sai trong build vì Boot bị bỏ qua. Bạn sẽ thay đổi quy trình khởi động và kiểm thử như thế nào?

**Tự đối chiếu:** Kiến trúc phù hợp khi mỗi dependency quan trọng có nơi được tạo, nơi được truyền, điều kiện sẵn sàng và điểm kết thúc vòng đời rõ ràng. Consumer thực hiện nhiệm vụ của mình mà không phải tự đi tìm toàn bộ thế giới game. Những cơ chế bổ sung như singleton, event bus, factory hoặc framework DI chỉ nên được chọn khi chúng thực sự giúp giải quyết nhu cầu phát triển, kiểm thử và vận hành.
