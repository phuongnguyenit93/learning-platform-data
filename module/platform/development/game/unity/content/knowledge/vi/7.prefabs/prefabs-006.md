# Khởi tạo prefab với dữ liệu và phụ thuộc được cung cấp rõ ràng

Trong Unity, **prefab** là tài sản chứa cấu trúc GameObject, component và những giá trị đã cấu hình sẵn để tạo nhiều instance. Ví dụ, một prefab kẻ địch có model, collider, animation và script điều khiển; tuy nhiên, lúc xuất hiện trong một màn chơi cụ thể, mỗi kẻ địch còn cần biết **mục tiêu phải đuổi theo**, **đợt xuất hiện**, **lượng máu**, **nơi báo điểm thưởng** và **Scene chứa nó**. Những thông tin này có nguồn gốc và vòng đời khác nhau.

Nếu script tự tìm mục tiêu bằng tên, đọc một singleton toàn cục hoặc giả định rằng mọi tham chiếu đã sẵn sàng trong `Awake()`, prefab sẽ khó tái sử dụng, khó kiểm thử và dễ gặp lỗi khi tải nhiều Scene. Cách thiết kế phù hợp là **phân loại dữ liệu**, **đưa phụ thuộc vào qua một ranh giới khởi tạo rõ ràng**, **kiểm tra điều kiện đầu vào** và **quy định thời điểm instance bắt đầu hoạt động**.

Bài thuộc chương **Prefab** của **GAME_UNITY**. Những kỹ thuật này hỗ trợ tổ chức Scene/GameObject, lập trình C# và `MonoBehaviour`, sử dụng prefab với vật lý, hình ảnh, âm thanh, quản lý tài nguyên và tối ưu hiệu năng trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu **chung cho loại prefab**, dữ liệu **riêng từng lần spawn**, phụ thuộc **từ Scene/dịch vụ** và trạng thái **runtime có thể thay đổi**.
2. Thiết kế `Initialize(...)` hoặc factory có hợp đồng đầu vào, kiểm tra lỗi và tránh phụ thuộc ngầm.
3. Hiểu thứ tự `Instantiate`, `Awake`, `OnEnable`, `Initialize`, `Start`, `Update` của instance đang active hoặc inactive.
4. Truyền `Transform` mục tiêu, callback/interface, thông số spawn và parent đúng cách, kể cả khi Scene được tải Additive.
5. Giữ riêng dữ liệu cấu hình `ScriptableObject` dùng chung với trạng thái riêng của từng instance.
6. Kiểm thử logic bằng EditMode, kiểm tra tích hợp prefab bằng PlayMode và xác định những thay đổi cần làm khi chuyển sang object pooling.

## 2. Prefab lưu gì và không tự biết điều gì?

Giả sử một asset `Enemy.prefab` chứa:

~~~text
Enemy.prefab (asset)
└── EnemyRoot
    ├── EnemyUnit (MonoBehaviour)
    ├── Renderer / Animator
    ├── Collider
    └── Visual
~~~

Prefab asset có thể lưu các trường được Unity serialize: tham chiếu tới mesh, material, animation clip, `ScriptableObject` asset, giá trị số và các tham chiếu nội bộ trong hierarchy prefab. Mỗi lần `Instantiate` tạo **một instance GameObject mới**, có các component và state runtime riêng, theo cấu trúc của asset.

Tuy nhiên, prefab asset **không nên và thông thường không thể serialize trực tiếp tham chiếu tới một GameObject chỉ tồn tại trong Scene cụ thể**. Ví dụ, `Player` trong `Level_Forest` là đối tượng runtime; `Enemy.prefab` không biết trước người chơi nào sẽ xuất hiện, ở Scene nào. Những tham chiếu đó phải được cung cấp ở cấp **Scene**, **spawner** hoặc **runtime factory**.

| Nhóm thông tin | Ví dụ | Nơi nên cung cấp |
| --- | --- | --- |
| Cấu hình dùng chung | Máu mặc định 20, tốc độ 2 đơn vị/giây, thưởng 5 xu, material, âm thanh | Prefab serialized fields hoặc `ScriptableObject` asset |
| Dữ liệu của một lần spawn | Wave ID = 3, vị trí, hướng xuất hiện, biến thể độ khó | Tham số `Spawn(...)`, đối tượng `EnemySpawnData` hoặc `Initialize(...)` |
| Phụ thuộc từ Scene | `Transform` của Player, `EnemyRoot`, hệ thống nhận điểm thưởng | Spawner/factory truyền tường minh từ Scene đang chạy |
| Trạng thái mỗi instance | Máu hiện tại, mục tiêu hiện tại, đã chết hay chưa | Biến riêng của instance hoặc lớp C# thuần do instance sở hữu |
| Quan hệ vòng đời | Instance thuộc Scene nào, có được giữ lại qua lần unload hay không | Parent Scene đích, nơi spawn, chính sách pooling/cleanup |

**Quy tắc quan trọng:** `Instantiate(prefab)` **không tự chạy một constructor C# do bạn định nghĩa cho `MonoBehaviour`** để truyền các giá trị runtime. Không viết `new EnemyUnit(target, health)`; Unity quản lý việc tạo component. Thay vào đó, hãy khởi tạo dữ liệu qua **API riêng** sau khi Unity tạo instance hoặc qua bước cấu hình có kiểm soát trước khi instance được active.

## 3. Hai cách cấp dữ liệu: Inspector và runtime injection

### 3.1. Trường serialize cho cấu hình ổn định

~~~csharp
using UnityEngine;

public sealed class SimpleEnemy : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 20;
    [SerializeField] private AudioClip hitClip;
}
~~~

`[SerializeField] private` cho phép chỉnh trong Inspector mà không mở quyền gán tùy ý từ script khác. Cách này phù hợp với giá trị thường **ổn định theo loại prefab**.

Nếu nhiều prefab dùng chung một bộ thông số, có thể sử dụng `ScriptableObject` làm **asset cấu hình**. Đây là một object dùng chung theo tham chiếu, nên các instance cần sao chép **giá trị trạng thái thay đổi được** vào bộ nhớ riêng khi khởi tạo. Chẳng hạn `CurrentHealth` không nên được giảm trực tiếp trên asset cấu hình.

### 3.2. Tham số Initialize cho dữ liệu chỉ biết khi spawn

~~~csharp
EnemyUnit enemy = Instantiate(enemyPrefab, position, rotation, root);
enemy.Initialize(definition, spawnData, rewardSink);
~~~

Các giá trị `spawnData`, `rewardSink` được caller cung cấp có chủ đích. Prefab không cần gọi `GameObject.FindWithTag("Player")` hoặc đọc một singleton giấu trong script. Có thể thay mục tiêu hoặc đầu nhận sự kiện trong test mà không sửa prefab asset.

### 3.3. Khi nào cần factory?

**Factory** ở đây là mã chịu trách nhiệm tạo object và cung cấp đầy đủ dữ liệu/phụ thuộc. Nó có thể là một `MonoBehaviour` spawner thông thường; không bắt buộc triển khai pattern phức tạp hay framework DI.

~~~text
EnemySpawner (Scene)
├── enemyPrefab      -> prefab asset
├── enemyDefinition  -> ScriptableObject asset
├── playerTarget     -> Transform trong Scene
├── enemyRoot        -> Transform trong Scene đích
└── chính EnemySpawner -> nơi nhận thông báo/thưởng
          |
          v
   Validate dependencies
          |
          v
   Instantiate enemyPrefab
          |
          v
   EnemyUnit.Initialize(...)
          |
          v
   Instance hoạt động với state riêng
~~~

Trình tự này làm rõ **ai tạo instance** và **ai chịu trách nhiệm cung cấp thông tin**. Khi một lần spawn thất bại, factory có thể log nguyên nhân, dọn instance đang tạo dở và tránh để lại GameObject chưa được khởi tạo.

## 4. Ví dụ đầy đủ: cấu hình, trạng thái, phụ thuộc và factory

Ví dụ dưới đây dùng enemy di chuyển trực tiếp bằng `Transform` để tập trung vào cách khởi tạo. Nếu game của bạn sử dụng vật lý với `Rigidbody` động, cần thay phần di chuyển bằng thiết kế phù hợp hệ vật lý và `FixedUpdate`; không tùy tiện di chuyển Rigidbody bằng Transform mỗi frame.

### 4.1. EnemyDefinition: dữ liệu cấu hình dùng chung

Tạo file **`EnemyDefinition.cs`**:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "EnemyDefinition",
    menuName = "Game Unity/Enemy Definition")]
public sealed class EnemyDefinition : ScriptableObject
{
    [SerializeField, Min(1)] private int initialHealth = 20;
    [SerializeField, Min(0f)] private float moveSpeed = 2f;
    [SerializeField, Min(0)] private int rewardCoins = 5;

    public int InitialHealth => initialHealth;
    public float MoveSpeed => moveSpeed;
    public int RewardCoins => rewardCoins;

    private void OnValidate()
    {
        initialHealth = Mathf.Max(1, initialHealth);
        if (float.IsNaN(moveSpeed) || float.IsInfinity(moveSpeed))
        {
            moveSpeed = 0f;
        }

        moveSpeed = Mathf.Max(0f, moveSpeed);
        rewardCoins = Mathf.Max(0, rewardCoins);
    }
}
~~~

Trong Project, chọn **Create > Game Unity > Enemy Definition** để tạo asset `EnemyDefinition`. Đặt các giá trị thử nghiệm: **Initial Health = 20**, **Move Speed = 2**, **Reward Coins = 5**.

Các property chỉ đọc là giao diện để caller lấy thông số. `OnValidate` giúp kiểm tra dữ liệu trong Editor; **không xem nó là lớp bảo vệ duy nhất ở runtime**. Khi cần tính đúng đắn, `Initialize` cũng phải xác nhận điều kiện dữ liệu.

**Không đặt `CurrentHealth` trên asset**: nếu tất cả enemy cùng tham chiếu một asset, việc trừ trực tiếp vào asset có thể khiến nhiều instance ảnh hưởng lẫn nhau, đồng thời gây những hệ quả không mong muốn khi thay đổi tài sản trong Editor.

### 4.2. HealthPool: trạng thái gameplay thuần C#

Tạo file **`HealthPool.cs`**:

~~~csharp
using System;

public sealed class HealthPool
{
    public int Current { get; private set; }
    public bool IsDead => Current == 0;

    public HealthPool(int startingHealth)
    {
        if (startingHealth <= 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(startingHealth));
        }

        Current = startingHealth;
    }

    // Trả true đúng một lần: đòn đánh này khiến đối tượng vừa chết.
    public bool ApplyDamage(int amount)
    {
        if (amount <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(amount));
        }

        if (IsDead)
        {
            return false;
        }

        Current = Math.Max(0, Current - amount);
        return IsDead;
    }
}
~~~

Lớp này **không dùng Unity API**, có thể test hoàn toàn bằng NUnit/EditMode. Mỗi enemy sẽ có một `HealthPool` riêng, nên hai instance dùng cùng `EnemyDefinition` vẫn có thể nhận sát thương độc lập.

### 4.3. EnemySpawnData: thông tin riêng từng lần tạo

Tạo file **`EnemySpawnData.cs`**:

~~~csharp
using System;
using UnityEngine;

public readonly struct EnemySpawnData
{
    public Transform Target { get; }
    public int WaveId { get; }

    public EnemySpawnData(Transform target, int waveId)
    {
        if (target == null)
        {
            throw new ArgumentNullException(nameof(target));
        }

        if (waveId < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(waveId));
        }

        Target = target;
        WaveId = waveId;
    }
}
~~~

`EnemySpawnData` gom dữ liệu phát sinh của **một lần spawn**. Trong ví dụ, một `Transform` mục tiêu là **tham chiếu** đến đối tượng Scene; struct này sao chép tham chiếu, **không nhân bản GameObject**. Phía dùng vẫn phải kiểm tra nếu mục tiêu bị hủy sau đó.

### 4.4. IEnemyRewardSink: hợp đồng thay vì tìm singleton

Tạo file **`IEnemyRewardSink.cs`**:

~~~csharp
public interface IEnemyRewardSink
{
    void OnEnemyDefeated(int waveId, int coins);
}
~~~

Enemy chỉ biết nơi nhận thông báo có phương thức `OnEnemyDefeated`. Nó không cần tìm tên GameObject chứa `ScoreManager` hoặc tự lưu `PlayerPrefs`. Spawner có thể là nơi nhận thông báo; trong game lớn có thể cung cấp một service khác thực hiện cùng interface.

### 4.5. EnemyUnit: MonoBehaviour nhận phụ thuộc rõ ràng

Tạo file **`EnemyUnit.cs`** và gắn vào GameObject root của prefab enemy:

~~~csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class EnemyUnit : MonoBehaviour
{
    private HealthPool health;
    private Transform target;
    private IEnemyRewardSink rewardSink;
    private float speed;
    private int rewardCoins;
    private int waveId;
    private bool initialized;

    public bool IsInitialized => initialized;
    public int CurrentHealth => health != null ? health.Current : 0;

    public void Initialize(
        EnemyDefinition definition,
        EnemySpawnData spawnData,
        IEnemyRewardSink sink)
    {
        if (initialized)
        {
            throw new InvalidOperationException(
                "Enemy đã được Initialize.");
        }

        if (definition == null ||
            spawnData.Target == null ||
            sink == null)
        {
            throw new ArgumentException(
                "Thiếu definition, target hoặc reward sink.");
        }

        if (definition.InitialHealth <= 0 ||
            definition.RewardCoins < 0 ||
            float.IsNaN(definition.MoveSpeed) ||
            float.IsInfinity(definition.MoveSpeed) ||
            definition.MoveSpeed < 0f)
        {
            throw new ArgumentException(
                "Thông số EnemyDefinition không hợp lệ.");
        }

        // State riêng cho instance; không sửa ScriptableObject.
        health = new HealthPool(definition.InitialHealth);
        speed = definition.MoveSpeed;
        rewardCoins = definition.RewardCoins;
        target = spawnData.Target;
        waveId = spawnData.WaveId;
        rewardSink = sink;

        initialized = true;
    }

    private void Start()
    {
        if (!initialized)
        {
            Debug.LogError(
                "Enemy được kích hoạt nhưng chưa Initialize.", this);
            enabled = false;
        }
    }

    private void Update()
    {
        if (!initialized || target == null)
        {
            return;
        }

        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            speed * Time.deltaTime);
    }

    // Trả true khi lần gây damage này vừa kết liễu enemy.
    public bool TakeDamage(int amount)
    {
        if (!initialized)
        {
            return false;
        }

        if (!health.ApplyDamage(amount))
        {
            return false;
        }

        // Đánh dấu trước khi thông báo để tránh chết/thưởng hai lần.
        initialized = false;
        Destroy(gameObject);
        rewardSink.OnEnemyDefeated(waveId, rewardCoins);
        return true;
    }
}
~~~

**Điểm thiết kế đáng chú ý:**

- `Initialize(...)` nhận đủ **config**, **runtime data**, **dependency**. Nếu thiếu hoặc sai giá trị, nó báo lỗi ngay.
- Script không dựa vào thứ tự `Awake` của player, manager hay spawner. Nó cũng không tự tìm GameObject theo tên hoặc tag.
- `Update` được **chặn bởi `initialized`**; nếu chưa có context, enemy không chạy logic di chuyển.
- `HealthPool` được tạo riêng, còn giá trị cần dùng từ `EnemyDefinition` được sao chép vào state mỗi instance. Các giá trị này không bị thay đổi gián tiếp nếu có nơi khác chỉnh asset trong runtime.
- `TakeDamage` trả `true` chỉ khi đòn đánh gây ra cái chết; `Destroy` và callback thưởng chạy **một lần** trong tình huống hợp lệ. `Destroy` được Unity hoàn tất theo vòng đời engine, không nhất thiết loại bỏ đối tượng ngay tại dòng lệnh.
- `Start` là biện pháp phát hiện prefab bị đặt trong Scene mà không qua bước khởi tạo. Nó không thay cho việc factory bảo đảm lời gọi `Initialize` đúng thứ tự.

Ví dụ này giả định hệ thống nhận thưởng còn sống khi enemy chết. Trong một game có nhiều Scene, nếu service có thể bị hủy trước enemy, cần thiết kế cùng vòng đời hoặc kiểm tra trạng thái của đối tượng Unity đứng sau interface; so sánh `null` trên biến interface không luôn phản ánh quy tắc `UnityEngine.Object` đã bị hủy.

### 4.6. EnemySpawner: nơi sở hữu quá trình tạo instance

Tạo file **`EnemySpawner.cs`**, gắn lên một GameObject trong Scene gameplay:

~~~csharp
using System;
using UnityEngine;

public sealed class EnemySpawner : MonoBehaviour, IEnemyRewardSink
{
    [Header("Prefab and shared configuration")]
    [SerializeField] private EnemyUnit enemyPrefab;
    [SerializeField] private EnemyDefinition definition;

    [Header("Runtime Scene dependencies")]
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform target;
    [SerializeField] private Transform enemyRoot;
    [SerializeField, Min(0)] private int waveId = 1;

    private EnemyUnit latestEnemy;
    private int totalCoins;

    [ContextMenu("Spawn enemy")]
    private void SpawnEnemy()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Chỉ spawn khi đang Play.", this);
            return;
        }

        if (enemyPrefab == null || definition == null ||
            spawnPoint == null || target == null ||
            enemyRoot == null || waveId < 0)
        {
            Debug.LogError(
                "Chưa cấu hình đủ prefab, definition, " +
                "spawnPoint, target, enemyRoot hoặc waveId.", this);
            return;
        }

        EnemyUnit enemy = Instantiate(
            enemyPrefab,
            spawnPoint.position,
            spawnPoint.rotation,
            enemyRoot);

        try
        {
            EnemySpawnData data = new EnemySpawnData(target, waveId);
            enemy.Initialize(definition, data, this);
            latestEnemy = enemy;
            Debug.Log(
                $"Spawn wave {waveId}: {enemy.gameObject.scene.name}",
                enemy);
        }
        catch (Exception error)
        {
            Debug.LogException(error, this);
            Destroy(enemy.gameObject);
        }
    }

    [ContextMenu("Damage latest enemy by 10")]
    private void DamageLatestEnemy()
    {
        if (!Application.isPlaying || latestEnemy == null)
        {
            Debug.LogWarning("Chưa có enemy để thử damage.", this);
            return;
        }

        latestEnemy.TakeDamage(10);
    }

    public void OnEnemyDefeated(int defeatedWaveId, int coins)
    {
        totalCoins += coins;
        Debug.Log(
            $"Wave {defeatedWaveId}: +{coins} coins; " +
            $"total = {totalCoins}",
            this);
    }
}
~~~

Thiết lập trong Unity Editor:

1. Tạo một GameObject enemy (Cube hoặc model đơn giản) và gắn `EnemyUnit`; kéo nó vào Project để tạo **`Enemy.prefab`**.
2. Tạo `EnemyDefinition` asset với 20 máu, tốc độ 2 và thưởng 5.
3. Tạo Empty GameObject `EnemyRoot` trong Scene gameplay, giữ Position (0,0,0), Rotation (0,0,0), Scale (1,1,1) để dễ kiểm soát Transform.
4. Tạo `SpawnPoint` và một `PlayerTarget` để di chuyển quan sát trong Scene.
5. Tạo `EnemySpawner`, kéo **component prefab `EnemyUnit`** vào trường `enemyPrefab`, kéo asset vào `definition`, kéo các Transform của Scene vào `spawnPoint`, `target` và `enemyRoot`.
6. Vào **Play Mode**, mở menu ngữ cảnh của `EnemySpawner`, chọn **Spawn enemy**. Dùng **Damage latest enemy by 10** hai lần để gây 20 damage và kiểm tra thông báo cộng 5 xu.

**Vì sao dùng `EnemyUnit` thay cho `GameObject` trong trường prefab?** Unity có thể serialize tham chiếu tới component trên prefab asset. Khi gọi `Instantiate(enemyPrefab, ...)` với kiểu `EnemyUnit`, kết quả là component tương ứng trên **instance mới**; không cần thực hiện thêm `GetComponent<EnemyUnit>()` rồi giả định thành phần luôn tồn tại.

**Vì sao gắn enemy dưới `enemyRoot`?** Parent cho biết nơi tổ chức trong Hierarchy, đồng thời xác định **Scene chứa instance** theo Scene của parent. Điều này có ý nghĩa trong game tải Scene kiểu Additive: nếu chỉ `Instantiate(prefab)` không có parent, root mới mặc định thuộc **active Scene**, có thể khác Scene gameplay của spawner. Parent cũng ảnh hưởng Transform của con, nên hãy kiểm soát Scale/Rotation của root.

## 5. Lưu ý bắt buộc về thời điểm Awake, OnEnable và Initialize

Khi prefab **đang active**, `Instantiate` có thể kích hoạt `Awake` và `OnEnable` của component trên instance **trước khi dòng `enemy.Initialize(...)` được gọi**. Không thể giả định rằng giá trị cung cấp qua `Initialize` đã có trong mọi callback xảy ra trong quá trình Instantiate.

~~~text
Prefab active:
    Instantiate(prefab)
         |
         +--> Awake / OnEnable của instance (khi đủ điều kiện)
         |
    Instantiate trả về instance
         |
    Initialize(config, data, dependencies)
         |
    Start / Update khi Unity tiếp tục vòng đời
~~~

Vì thế ví dụ `EnemyUnit` **không đọc `target`, `rewardSink` trong `Awake` hoặc `OnEnable`** và `Update` được chặn bởi `initialized`. `Start` kiểm tra sau bước Initialize đồng bộ, trong kịch bản spawn thông thường.

### 5.1. Nếu OnEnable phải có đầy đủ dữ liệu thì làm gì?

Cách dễ kiểm soát là **tạo instance ở trạng thái inactive**, cấp dữ liệu, sau đó kích hoạt:

~~~csharp
// Cấu hình prefab root là INACTIVE trong prefab asset.
EnemyUnit enemy = Instantiate(
    inactiveEnemyPrefab, position, rotation, enemyRoot);

enemy.Initialize(definition, spawnData, rewardSink);
enemy.gameObject.SetActive(true);
~~~

Trong ví dụ, `inactiveEnemyPrefab` phải trỏ tới prefab có **root inactive** ngay từ asset; chỉ gọi `SetActive(false)` **sau** khi Instantiate một prefab đang active là **quá muộn** để ngăn các callback `Awake`/`OnEnable` đã chạy. Khi kích hoạt root, Unity sẽ gọi các callback phù hợp với trạng thái của GameObject/component. Không nên cho `Awake` tự xóa hoặc ghi đè dữ liệu đã cấp qua `Initialize`, vì với prefab inactive, `Initialize` có thể được gọi **trước `Awake`**.

Hai chiến lược hợp lệ có thể được chọn:

| Chiến lược | Phù hợp khi | Yêu cầu |
| --- | --- | --- |
| Prefab active, `Initialize` ngay sau Instantiate | `Awake`/`OnEnable` chỉ xử lý setup cục bộ, không yêu cầu phụ thuộc runtime | Core gameplay chờ `initialized`; không có side effect sớm cần context |
| Prefab root inactive, `Initialize` rồi `SetActive(true)` | Nhiều component cần context ngay trong `Awake`/`OnEnable`/trước hoạt động | Mã Initialize không dựa vào việc `Awake` đã chạy; kiểm soát rõ activation và cleanup |

Với prefab có nhiều component, cần đảm bảo **tất cả component phụ thuộc runtime** tuân theo cùng hợp đồng. Một component phụ trên prefab phát event trong `OnEnable` trước khi factory cấu hình xong vẫn có thể gây lỗi, dù `EnemyUnit.Update` đã được chặn.

### 5.2. Không dùng constructor MonoBehaviour để tiêm phụ thuộc

Không viết kiểu sau:

~~~csharp
// Không phải cách Unity tạo MonoBehaviour.
// EnemyUnit enemy = new EnemyUnit(target);
~~~

Unity cần tạo component thông qua prefab/`AddComponent<T>()`, và thông thường không hỗ trợ constructor có tham số do bạn chủ động gọi để cấu hình instance. **Constructor injection** rất phù hợp với **lớp C# thuần** như `HealthPool`, nhưng với `MonoBehaviour`, hãy dùng bước thiết lập có chủ đích hoặc một adapter/factory tạo core từ dữ liệu sau khi instance đã được Unity tạo.

## 6. Kiểm tra đầu vào và xử lý lỗi khởi tạo

Một API khởi tạo tốt phải xác định được điều gì là **bắt buộc** và điều gì là **tùy chọn**:

| Điều kiện | Khi nào kiểm tra | Cách xử lý |
| --- | --- | --- |
| Prefab/component cần spawn chưa được gán | Trước `Instantiate` | Log lỗi và không tạo instance |
| Asset config chưa gán hoặc thông số vô lý | Trước spawn hoặc trong `Initialize` | Từ chối dữ liệu không hợp lệ; kiểm tra tại runtime |
| `Transform` mục tiêu không tồn tại | Trước spawn và khi sử dụng trong game | Không tạo nếu thiếu, hoặc xử lý mất mục tiêu sau khi đã spawn |
| Service nhận thưởng chưa có | Trong `Initialize` | Từ chối khởi tạo nếu là phụ thuộc bắt buộc |
| `Initialize` bị gọi lặp trên instance sống | Trong chính `Initialize` | Báo lỗi, trừ khi thiết kế API reinitialize riêng |
| Kết thúc Scene trước khi enemy chết | Vòng đời Scene/service | Bảo đảm service sống cùng nhóm hoặc quy định cách hủy đăng ký |
| Exception sau `Instantiate` | Trong factory | Log lỗi và dọn instance tạo dở |

**Hạn chế để lại object “nửa khởi tạo”.** Trong ví dụ factory, kiểm tra các tham chiếu trước khi Instantiate và dùng `try/catch` để xử lý lỗi ở `Initialize`. Với nhiều hệ thống hơn, có thể tạo một API `TrySpawn(...)` trả kết quả thành công/thất bại, cung cấp thông tin lỗi và chịu trách nhiệm cleanup tập trung.

Mẫu `Initialize(...)` chỉ cho phép một lần giúp hợp đồng rõ ràng. Nếu dự án dùng **object pooling**, vòng đời khác: một instance có thể được kích hoạt nhiều lần, cần thiết kế `OnSpawn(context)` / `OnDespawn()` hoặc `ResetForReuse(...)` riêng; xem mục 9.

## 7. Phân biệt bản sao prefab, tham chiếu và trạng thái dùng chung

Khi `Instantiate` một prefab:

- **GameObject/component được clone** theo cấu trúc prefab, và những trường serialize phù hợp được sao chép/khôi phục cho instance.
- Tham chiếu đến **asset dùng chung** như material, `ScriptableObject` hoặc âm thanh thường tiếp tục tham chiếu tới cùng asset; Instantiate prefab không mặc nhiên nhân bản những asset đó.
- Các tham chiếu trong hierarchy prefab thường được Unity ánh xạ tới các đối tượng tương ứng trong instance mới khi clone, theo cơ chế serialization của engine.
- Những trường runtime được truyền sau spawn (ví dụ `Target`, `waveId` hoặc `IEnemyRewardSink`) thuộc **instance cụ thể**.

Ví dụ hai enemy A và B cùng đọc `EnemyDefinition.InitialHealth = 20`:

~~~text
EnemyDefinition asset (dùng chung)
    InitialHealth = 20
    MoveSpeed = 2
       |                    |
       v                    v
Enemy A instance        Enemy B instance
HealthPool.Current=20   HealthPool.Current=20
       |
    nhận 10 damage
       v
HealthPool.Current=10   HealthPool.Current=20
~~~

Nếu thay bằng một trường `CurrentHealth` trên `ScriptableObject` rồi trừ trực tiếp, bạn có thể vô tình sửa **dữ liệu dùng chung**. Nếu cần biến thể từng enemy (tăng máu theo wave), hãy tính giá trị khởi tạo riêng:

~~~csharp
int startingHealth = definition.InitialHealth + waveBonusHealth;
// Tạo HealthPool riêng từ startingHealth cho từng enemy.
~~~

Khi mở rộng API, có thể đưa `startingHealth` vào `EnemySpawnData` hoặc một cấu trúc thông số runtime thay vì sửa asset. Nên xác định rõ giá trị nào được phép thay đổi sau khi spawn và tránh giữ bản copy không cần thiết của cấu hình lớn nếu không có mục đích.

## 8. Kiểm thử thiết kế khởi tạo

### 8.1. EditMode test cho logic độc lập Unity

Unity Test Framework dùng NUnit để kiểm tra các class C# thuần. Tạo test assembly **EditMode** và file **`HealthPoolTests.cs`**:

~~~csharp
using System;
using NUnit.Framework;

public sealed class HealthPoolTests
{
    [Test]
    public void Damage_AffectsOnlyThisInstance()
    {
        var enemyA = new HealthPool(20);
        var enemyB = new HealthPool(20);

        Assert.IsFalse(enemyA.ApplyDamage(10));
        Assert.AreEqual(10, enemyA.Current);
        Assert.AreEqual(20, enemyB.Current);
    }

    [Test]
    public void Damage_ReachesZeroExactlyOnce()
    {
        var health = new HealthPool(20);

        Assert.IsFalse(health.ApplyDamage(10));
        Assert.IsTrue(health.ApplyDamage(10));
        Assert.IsFalse(health.ApplyDamage(10));
        Assert.AreEqual(0, health.Current);
        Assert.IsTrue(health.IsDead);
    }

    [Test]
    public void NonPositiveDamage_IsRejected()
    {
        var health = new HealthPool(20);
        Assert.Throws<ArgumentOutOfRangeException>(
            () => health.ApplyDamage(0));
        Assert.Throws<ArgumentOutOfRangeException>(
            () => health.ApplyDamage(-3));
    }
}
~~~

Những test này không cần Scene, prefab, `Time.deltaTime` hay GameObject. Chúng kiểm tra đúng **quy tắc state**: hai instance độc lập và chỉ thông báo “vừa chết” một lần.

### 8.2. PlayMode test cho component và dữ liệu được inject

Test PlayMode xác nhận Unity tạo component thật và nhận dependency. Ví dụ:

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class EnemyUnitPlayModeTests
{
    private sealed class FakeRewardSink : IEnemyRewardSink
    {
        public int Calls;
        public int Coins;

        public void OnEnemyDefeated(int waveId, int coins)
        {
            Calls++;
            Coins += coins;
        }
    }

    [UnityTest]
    public IEnumerator Initialize_UsesPerInstanceStateAndSink()
    {
        GameObject enemyObject = new GameObject("Enemy test");
        GameObject targetObject = new GameObject("Target test");
        EnemyDefinition settings =
            ScriptableObject.CreateInstance<EnemyDefinition>();

        try
        {
            EnemyUnit enemy = enemyObject.AddComponent<EnemyUnit>();
            var sink = new FakeRewardSink();

            enemy.Initialize(
                settings,
                new EnemySpawnData(targetObject.transform, 7),
                sink);

            Assert.IsTrue(enemy.IsInitialized);
            Assert.AreEqual(20, enemy.CurrentHealth);
            Assert.IsFalse(enemy.TakeDamage(10));
            Assert.IsTrue(enemy.TakeDamage(10));
            Assert.AreEqual(1, sink.Calls);
            Assert.AreEqual(5, sink.Coins);
        }
        finally
        {
            Object.Destroy(enemyObject);
            Object.Destroy(targetObject);
            Object.Destroy(settings);
        }

        yield return null;
    }
}
~~~

Test này kiểm tra component trong môi trường Unity và cơ chế `Initialize`. Giá trị 20 máu/5 xu là **giá trị mặc định của EnemyDefinition trong ví dụ mã phía trên**; khi thay đổi mặc định hoặc logic tạo cấu hình, cần chỉnh test tương ứng. `EnemyUnit.TakeDamage` cũng đã gọi `Destroy`; việc dọn GameObject ở `finally` vẫn có mục đích tránh để lại đối tượng nếu test dừng trước khi hoàn thành.

**Để test chính asset prefab**, hãy tạo một PlayMode test riêng tham chiếu prefab đã được chuẩn bị, Instantiate qua cùng factory và kiểm tra các component, tham chiếu nội bộ, điều kiện khởi tạo, Scene chứa instance và trạng thái active. Test logic thuần không thay thế được test tích hợp của prefab thật.

Mở **Window > General > Test Runner** (tùy phiên bản Unity) để chạy EditMode/PlayMode. Nếu dự án chia thành assembly definition (`.asmdef`), test assembly cần tham chiếu đúng assembly chứa mã sản phẩm và cấu hình Unity Test Framework/NUnit phù hợp.

## 9. Khi chuyển sang pooling hoặc asynchronous loading

### Object pooling: mỗi lần lấy từ pool là một vòng sử dụng

Ví dụ `EnemyUnit` hiện tại **dùng `Destroy` khi chết** và chỉ cho phép Initialize **một lần**. Không thể dùng nguyên mã này cho một pool tái sử dụng instance. Khi áp dụng pooling, hãy định nghĩa riêng:

~~~csharp
// API minh họa khi thiết kế lại cho pooling:
// OnSpawn(config, data, services) -> đặt lại máu, mục tiêu, state;
// OnDespawn()                   -> dừng logic, hủy event subscription,
//                                xóa tham chiếu runtime, trả instance về pool.
~~~

Phải bảo đảm **health, waveId, target, trạng thái animation/physics, effect và subscription** được reset đúng trước mỗi lần dùng lại. Nếu quên, một enemy vừa spawn có thể mang máu còn lại hoặc mục tiêu của lượt trước.

Nên quyết định **pool thuộc Scene nào**. Pool trong Scene gameplay thường bị hủy khi unload cấp độ; pool persistent tồn tại lâu hơn nhưng phải thu hồi mọi instance đang hoạt động trước khi Scene chứa dependency như Player bị unload.

### Addressables và các thao tác tải bất đồng bộ

Nếu prefab được tải qua **Addressables** hoặc một hệ asset asynchronous khác, quá trình tạo có thể tách thành các bước:

~~~text
Yêu cầu spawn
   |
   v
Tải/Instantiate bất đồng bộ
   |
   v
Xác nhận handle thành công và instance còn cần thiết
   |
   v
Cung cấp runtime data và dependencies (Initialize)
   |
   v
Cho phép gameplay hoạt động
   |
   v
Kết thúc vòng đời: dọn instance và release theo API hệ asset
~~~

Thời gian chờ có thể khiến **Scene đích bị unload**, Player bị hủy hoặc người dùng hủy yêu cầu spawn. Khi async hoàn tất, hãy **kiểm tra lại validity của các tham chiếu** và nếu không còn hợp lệ thì giải phóng instance/handle theo đúng API, không tiếp tục Initialize trên dữ liệu cũ.

Khi dùng `Addressables.InstantiateAsync` và cơ chế release do Addressables quản lý, cần xử lý `AsyncOperationHandle` và giải phóng bằng API tương ứng, chẳng hạn `Addressables.ReleaseInstance` khi phù hợp. Nếu callback `Awake`/`OnEnable` không được phép chạy trước khi có dữ liệu, chiến lược activation/khởi tạo vẫn cần được thiết kế như mục 5.

## 10. Bài thực hành: hai enemy, hai ngữ cảnh, một prefab

**Mục tiêu:** chứng minh một prefab asset có thể sinh nhiều instance nhận cùng config nhưng có dữ liệu runtime độc lập và phụ thuộc được cấp tường minh.

### Chuẩn bị

1. Tạo asset `EnemyDefinition` theo mục 4.1: **20 máu**, **speed 2**, **reward 5 xu**.
2. Tạo prefab `Enemy.prefab` với component `EnemyUnit` trên GameObject root, giữ nó **active** để sử dụng mẫu `EnemySpawner` phía trên.
3. Trong một Scene thử nghiệm, tạo `EnemyRoot` có Transform mặc định và hai GameObject mục tiêu: `PlayerA` tại (−4, 0, 0), `PlayerB` tại (4, 0, 0).
4. Tạo hai spawner `SpawnerA`, `SpawnerB`, mỗi spawner gắn `EnemySpawner` và tham chiếu tới **cùng `Enemy.prefab`**, **cùng `EnemyDefinition`** và **cùng `EnemyRoot`**.
5. Gán mục tiêu của SpawnerA là `PlayerA`, mục tiêu của SpawnerB là `PlayerB`; đặt `waveId` lần lượt là **1** và **2**; dùng hai spawn point riêng gần tâm để dễ quan sát.

### Thực hiện

1. Vào Play Mode. Chọn menu `Spawn enemy` của SpawnerA, sau đó của SpawnerB. Kiểm tra Hierarchy có **hai instance** dưới `EnemyRoot`.
2. Quan sát hai enemy di chuyển về **hai mục tiêu khác nhau**, dù cùng prefab asset và cùng thông số tốc độ.
3. Trên SpawnerA, chọn `Damage latest enemy by 10` **một lần**. Enemy của SpawnerA còn **10 máu**; enemy của SpawnerB vẫn **20 máu**.
4. Chọn `Damage latest enemy by 10` thêm một lần trên SpawnerA. Enemy của SpawnerA bị hủy và **SpawnerA nhận 5 xu**. SpawnerB chưa nhận xu.
5. Trên SpawnerB, gây 20 damage cho instance tương ứng. Kiểm tra **SpawnerB nhận 5 xu** riêng và log đúng Wave ID = 2.
6. Thử xóa tham chiếu `target` của một spawner **trước khi spawn**; gọi `Spawn enemy`. Xác nhận spawner log cấu hình thiếu và **không tạo instance**.
7. Khôi phục tham chiếu, đặt prefab root **inactive trong một bản thử riêng** và thử quy trình `Instantiate -> Initialize -> SetActive(true)`. Quan sát rằng state được cấp trước khi component bắt đầu hoạt động.
8. Nếu dự án có Scene tải Additive, đặt `EnemyRoot` trong Scene gameplay và spawner trong Scene hệ thống. Chứng minh instance nằm trong **Scene của `EnemyRoot`**, dù Scene hệ thống đang active.

### Tự đối chiếu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Spawn hai lần từ cùng asset | Có hai GameObject/component instance riêng. |
| Chung `EnemyDefinition` | Cả hai có initial health 20, speed 2, reward 5. |
| Context của A và B khác nhau | Enemy A theo PlayerA, Enemy B theo PlayerB; log Wave ID tương ứng. |
| A nhận 10 damage | A còn 10 máu; B vẫn 20 máu. |
| A nhận thêm 10 damage | A chết; SpawnerA được +5 xu một lần. |
| B chết sau đó | SpawnerB được +5 xu riêng; không cộng chéo do dùng chung prefab. |
| Thiếu target trước spawn | Log lỗi và không sinh enemy mới. |
| Parent trong Gameplay loaded Scene | Instance thuộc Scene Gameplay, dù spawner ở Scene khác. |

**Câu hỏi tự kiểm tra:**

1. **Vì sao không kéo Player trong Scene vào trường của prefab asset?** Prefab asset không nên phụ thuộc một object chỉ tồn tại ở Scene cụ thể; spawner cung cấp tham chiếu runtime khi Instantiate.
2. **Dùng chung ScriptableObject có khiến hai enemy chung máu hiện tại không?** Không trong thiết kế này: mỗi instance tạo `HealthPool` riêng; asset chỉ cung cấp initial health.
3. **Vì sao không truy cập `target` trong `Awake` của prefab active?** Vì `Awake` có thể chạy ngay trong `Instantiate`, trước khi `Initialize` cấp target.
4. **Nếu OnEnable phải đọc phụ thuộc đã inject thì thay đổi gì?** Dùng quy trình tạo instance **inactive**, Initialize trước rồi mới SetActive(true), đồng thời đảm bảo Initialize không dựa vào Awake đã chạy.
5. **Điều gì xảy ra nếu gọi `Initialize` hai lần?** Ví dụ ném `InvalidOperationException` để chặn thiết lập lặp ngoài hợp đồng; nếu cần tái sử dụng phải thiết kế API reset riêng.
6. **Khi factory bị hủy nhưng enemy vẫn sống, callback thưởng có an toàn không?** Chưa chắc; cần xem xét vòng đời service đứng sau interface và nơi chứa object trong các Scene.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `NullReferenceException` khi spawn | Prefab hoặc Scene dependency chưa được gán | Kiểm tra đầu vào trước Instantiate, báo lỗi có ngữ cảnh. |
| Enemy đọc target trong `Awake` nhưng giá trị null | Initialize xảy ra sau callback của prefab active | Không dùng runtime dependency trong Awake/OnEnable, hoặc instantiate prefab inactive rồi init trước khi bật. |
| Hai enemy cùng mất máu | Lưu state mutable trên asset cấu hình dùng chung | Mỗi instance tạo HealthPool/state riêng từ config. |
| Prefab asset không lưu được Player của Scene | Tham chiếu Scene có vòng đời khác prefab asset | Truyền Player qua spawner/Initialize khi runtime. |
| Spawn không có parent khiến enemy vào Scene hệ thống | Active Scene khác Scene gameplay | Truyền `enemyRoot` thuộc Scene đích hoặc chọn/chuyển Scene rõ ràng. |
| Gọi `Initialize` lặp tạo state không nhất quán | Thiếu hợp đồng một lần | Kiểm tra `initialized` hoặc thiết kế `OnSpawn/OnDespawn` cho pooling. |
| Enemy vừa chết được thưởng hai lần | Callback chết có thể được gọi lặp | Dùng trạng thái dead/initialized để bảo đảm thông báo đúng một lần. |
| Reuse từ pool nhưng giữ target/wave cũ | Không reset context/state khi lấy từ pool | Reset đầy đủ trước khi active; dọn subscription khi trả pool. |
| Async spawn dùng Player đã bị unload | Dependency đã hết vòng đời khi thao tác tải hoàn thành | Kiểm tra lại references trước Initialize; hủy/release nếu yêu cầu không còn hợp lệ. |
| Test phải tạo cả Scene chỉ để kiểm tra phép trừ máu | Luật chơi nằm trong MonoBehaviour và phụ thuộc Unity API | Chuyển quy tắc thuần sang class test độc lập; dùng PlayMode test cho phần tích hợp. |
| Phần hình ảnh/physics hoạt động sai sau spawn | Parent có Scale/Rotation bất thường; Rigidbody/Collider chưa đúng | Kiểm tra Transform, cấu trúc prefab, vật lý và nơi spawn. |

## 12. Nguyên tắc đưa vào dự án thực tế

- **Phân loại dữ liệu trước khi code:** cấu hình asset, dữ liệu mỗi spawn, dịch vụ/đối tượng Scene, state mỗi instance.
- **Ranh giới khởi tạo tường minh:** factory kiểm tra tham chiếu trước khi tạo; component nhận context qua API có hợp đồng và tự kiểm tra giá trị.
- **Tôn trọng vòng đời Unity:** Awake/OnEnable của prefab active có thể chạy trước Initialize; chọn chiến lược activation phù hợp khi callback cần dữ liệu.
- **Cấu hình dùng chung, state riêng:** ScriptableObject là nguồn dữ liệu; máu hiện tại, trạng thái hành vi và thời gian hồi chiêu thuộc instance.
- **Kiểm soát quyền sở hữu Scene:** dùng parent Scene đích hoặc chính sách chuyển Scene phù hợp, nhất là khi làm việc với Additive.
- **Kiểm thử theo trách nhiệm:** NUnit/EditMode cho logic C# thuần; PlayMode cho component, prefab thật, vòng đời và tương tác runtime.
- **Xem lại khi pooling/async:** xác định reset, hủy subscription, release handle, Scene unload và lifetime của phụ thuộc.
- **Đo hiệu năng theo thực tế:** Instantiate/Destroy, cấp phát managed, hiệu ứng/physics và việc tải prefab có thể ảnh hưởng CPU/Memory/GC; dùng Unity Profiler và kiểm thử trên thiết bị đích trước khi tối ưu.

## Ghi nhớ

**Prefab định nghĩa cấu trúc và cấu hình có thể tái sử dụng; mỗi instance cần runtime context được cung cấp rõ ràng.** Dữ liệu như `EnemyDefinition` có thể dùng chung, còn `HealthPool` phải riêng theo instance. `EnemySpawner` hoặc factory cung cấp `Target`, Wave ID, callback và parent Scene đích qua `Initialize`. Vì prefab active có thể chạy `Awake`/`OnEnable` ngay trong `Instantiate`, hãy thiết kế callback không phụ thuộc dữ liệu chưa inject hoặc tạo instance inactive rồi cấp dữ liệu trước khi kích hoạt. Giữ logic core dễ kiểm thử, quản lý vòng đời khi unload/pooling/async và đo hiệu năng bằng Unity Profiler.
