# Quản lý sinh đối tượng, wave và độ khó trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: thiết kế scene, GameObject và prefab, viết C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Đối với game sinh tồn, thủ thành hoặc arena, việc đặt vài enemy vào scene thủ công chưa đủ: trò chơi phải **sinh đúng loại**, **đúng thời điểm**, **không quá tải**, biết **khi nào một wave kết thúc** và tăng **độ khó có kiểm soát**.

Bài thuộc chương **Hệ thống gameplay**, tập trung vào ba trách nhiệm: **spawn**, **điều phối wave** và **cân bằng độ khó**.

Sau bài, bạn có thể:

1. Phân biệt dữ liệu thiết kế wave với trạng thái của một lần chơi.
2. Quản lý vòng đời đối tượng từ prefab → xuất hiện → hoạt động → bị đánh bại/rời scene.
3. Tạo `WaveDefinition` bằng `ScriptableObject` và `WaveDirector` điều phối các đợt sinh.
4. Giới hạn số enemy đồng thời, thời gian giữa các lần sinh và điều kiện kết thúc wave.
5. Xử lý trường hợp enemy bị hủy ngoài ý muốn, scene unload hoặc dùng object pool.
6. Tăng độ khó theo wave bằng thông số có trần và kiểm chứng được.
7. Kết nối UI, âm thanh, VFX, AI và kiểm thử hiệu năng mà không trộn logic vào một script quá lớn.

## 1. Spawn, wave và độ khó là ba tầng khác nhau

**Spawn** tạo hoặc kích hoạt một thực thể gameplay tại vị trí, hướng quay và trạng thái ban đầu. **Wave** quyết định *bao nhiêu*, *loại nào*, *thứ tự nào* và *khi nào sinh tiếp*. **Difficulty** điều chỉnh độ thử thách như số lượng, máu, tốc độ sinh hoặc thành phần enemy.

Ví dụ arena có ba đợt:

| Wave | Thành phần | Khoảng cách sinh | Tối đa cùng lúc | Hệ số máu |
| --- | --- | ---: | ---: | ---: |
| 1 | 3 lính thường | 1,20 giây | 2 | ×1,00 |
| 2 | 4 lính thường | 1,08 giây | 3 | ×1,15 |
| 3 | 3 lính thường + 2 lính giáp | 0,96 giây | 3 | ×1,30 |

Thông số chỉ là dữ liệu minh họa cho bài học, không phải mức cân bằng chuẩn. Một wave có **5 enemy tổng cộng** nhưng `maxAlive = 3` thì **không** tạo cả 5 cùng lúc; bộ điều phối chờ có vị trí trống trước khi sinh tiếp.

### Kiến trúc khuyến nghị

```mermaid
flowchart TD
    A["WaveDefinition (ScriptableObject)"] --> D["WaveDirector"]
    B["Spawn Points trong scene"] --> D
    D --> C["Spawn Enemy prefab"]
    C --> E["EnemyLife / AI / Animator"]
    E -->|"Defeated"| F["Score, loot, VFX"]
    E -->|"Removed"| D
    D -->|"WaveStarted / WaveCleared"| G["UI, audio, progression"]
    H["Difficulty settings"] --> A
```

**Dữ liệu thiết kế** (`WaveDefinition`) được chia sẻ giữa các lần chạy. **Trạng thái runtime** (`aliveCount`, wave hiện tại, bộ đếm sinh, danh sách enemy sống) thuộc `WaveDirector` hoặc từng enemy. Không ghi trực tiếp số enemy còn sống vào ScriptableObject dùng chung: việc đó dễ gây lẫn trạng thái giữa prefab, scene và các phiên chơi.

## 2. Xác định quy tắc wave trước khi viết code

Một hệ wave cần trả lời được các câu hỏi:

- **Khi nào bắt đầu?** Ngay lúc scene load, sau nút Start hay sau màn đếm ngược?
- **Khi nào sinh tiếp?** Sau `spawnInterval`, khi số enemy đang sống thấp hơn trần, hay cả hai?
- **Khi nào kết thúc?** Khi *đã sinh hết số được định nghĩa* **và** *không còn enemy nào được tính là đang hoạt động*?
- **Nếu player chết giữa wave?** Hủy đợt, tắt AI, trở về menu hay lưu checkpoint?
- **Nếu một enemy bị xóa vì lý do ngoài chiến đấu?** Nó có tính vào điều kiện hết wave không? Có được điểm không?
- **Nếu không có vị trí sinh an toàn?** Thử vị trí khác, dời lịch sinh hay báo lỗi?
- **Khi đổi scene?** Ai dừng coroutine, thu hồi enemy và trả quyền điều khiển?

Một state machine cơ bản:

```text
Idle
  ↓ Begin
Preparing ─── đếm ngược / giới thiệu wave
  ↓
Spawning ─── sinh từng enemy, tôn trọng giới hạn maxAlive
  ↓ đã gửi hết yêu cầu sinh
Clearing ─── chờ các enemy của wave rời khỏi hệ thống
  ↓ active == 0
WaveCleared
  ├── còn wave → Preparing
  └── hết wave → Victory
GameOver / Cancel ─── đường thoát có kiểm soát ở mọi pha
```

**Điều kiện hoàn tất quan trọng nhất:**

\[
\text{WaveCleared} =
\text{AllScheduledSpawnsCompleted}
\land
(\text{AliveCount}=0)
\]

Chỉ kiểm tra `AliveCount == 0` là sai: giữa hai lần sinh, số đang sống có thể bằng 0 dù vẫn còn enemy chưa được sinh. Chỉ kiểm tra “đã sinh đủ” cũng sai: các enemy vừa sinh vẫn có thể đang chiến đấu.

## 3. Dữ liệu wave bằng ScriptableObject

Tạo `WaveDefinition.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(
    fileName = "Wave",
    menuName = "GAME_UNITY/Gameplay/Wave Definition")]
public sealed class WaveDefinition : ScriptableObject
{
    [Serializable]
    public sealed class SpawnEntry
    {
        public EnemyLife prefab;

        [Min(1)]
        public int count = 1;

        [Min(0f)]
        public float intervalSeconds = 0.75f;
    }

    [SerializeField] private string waveId = "wave.01";

    [SerializeField, Min(0f)]
    private float preparationSeconds = 2f;

    [SerializeField, Min(1)]
    private int maxAlive = 3;

    [SerializeField, Min(0.1f)]
    private float healthMultiplier = 1f;

    [SerializeField]
    private List<SpawnEntry> entries =
        new List<SpawnEntry>();

    public string WaveId => waveId;
    public float PreparationSeconds => preparationSeconds;
    public int MaxAlive => Mathf.Max(1, maxAlive);
    public float HealthMultiplier =>
        Mathf.Max(0.1f, healthMultiplier);

    public IReadOnlyList<SpawnEntry> Entries => entries;
}
```

**Ý nghĩa từng trường:**

| Trường | Vai trò | Ví dụ |
| --- | --- | --- |
| `waveId` | Mã ổn định phục vụ log, telemetry, save hoặc so sánh phiên bản nội dung | `arena.wave03` |
| `preparationSeconds` | Thời gian chuẩn bị trước khi sinh enemy đầu tiên | 2 s |
| `maxAlive` | Trần số enemy còn tồn tại trong wave | 3 |
| `healthMultiplier` | Nhân máu cơ bản khi enemy được tạo | 1,3 |
| `entries` | Danh sách nhóm enemy với prefab, số lượng và khoảng cách sinh | 3 thường + 2 giáp |

Để tạo dữ liệu, trong Project chọn **Create > GAME_UNITY > Gameplay > Wave Definition**, tạo `Wave01`, `Wave02` và `Wave03` rồi cấu hình các entries trong Inspector. Một entry có `count = 3` nghĩa là sinh ba bản sao của **cùng enemy prefab**, không phải tạo ba prefab asset mới.

### Dữ liệu không phải trạng thái runtime

Không đặt `currentCount`, `enemyKilled` hay `waveStarted` bên trong `WaveDefinition`. ScriptableObject được thiết kế để biểu diễn **cấu hình**; bản sao wave trong nhiều scene có thể cùng trỏ vào một asset. Runtime chỉ **đọc** cấu hình, còn thay đổi theo lượt chơi đặt trong manager.

Khi nội dung được chia thành nhiều level hoặc chế độ khó, có thể tạo nhiều `WaveDefinition` khác nhau hoặc một catalog tham chiếu chúng. Nếu save cần lưu “đã vượt wave nào”, nên dùng mã ổn định và phiên bản nội dung thay vì phụ thuộc vào tên hiển thị hoặc index trong Inspector mà không có chính sách migration.

## 4. Vòng đời enemy: phân biệt bị đánh bại và bị xóa

Một enemy có thể biến mất do:

- Máu về 0 → **bị đánh bại**, có thể cấp điểm/loot.
- Scene unload, hủy một wave hoặc reset level → **bị thu hồi**, không nên tự cấp điểm.
- Object pooling → **trả về pool**, GameObject có thể vẫn tồn tại nhưng không còn tham gia wave.
- Lỗi hoặc gameplay khác chủ động `Destroy` → cần được gỡ khỏi bộ đếm nếu không sẽ kẹt wave.

Vì vậy, không nên dùng duy nhất `OnDestroy` để cấp thưởng. Bài thực hành quy định hai sự kiện riêng: `Defeated` cho kết quả chiến đấu, `Removed` cho việc đối tượng rời khỏi vòng đời đang được theo dõi.

Tạo `EnemyLife.cs`:

```csharp
using System;
using UnityEngine;

public sealed class EnemyLife : MonoBehaviour
{
    [SerializeField, Min(1f)]
    private float baseMaxHealth = 50f;

    private float currentHealth;
    private bool defeated;

    public event Action<EnemyLife> Defeated;
    public event Action<EnemyLife> Removed;

    public bool IsDefeated => defeated;
    public float CurrentHealth => currentHealth;

    private void Awake()
    {
        currentHealth = Mathf.Max(1f, baseMaxHealth);
    }

    public void InitializeForSpawn(float healthScale)
    {
        defeated = false;
        currentHealth = Mathf.Max(
            1f,
            baseMaxHealth * Mathf.Max(0.1f, healthScale));
    }

    public void TakeDamage(float amount)
    {
        if (defeated || amount <= 0f ||
            float.IsNaN(amount) || float.IsInfinity(amount))
            return;

        currentHealth = Mathf.Max(0f, currentHealth - amount);

        if (currentHealth > 0f)
            return;

        // Đặt cờ trước callback để không thưởng hai lần.
        defeated = true;
        Defeated?.Invoke(this);

        Destroy(gameObject);
    }

    private void OnDestroy()
    {
        // Kể cả khi bị Destroy vì lý do khác chiến đấu.
        Removed?.Invoke(this);
    }
}
```

**Hợp đồng sử dụng:**

- `InitializeForSpawn` phải được gọi một lần mỗi lần enemy bước vào trận đấu, trước khi hệ tấn công có thể gây damage.
- `TakeDamage` bỏ qua giá trị âm, không hữu hạn hoặc lời gọi lặp sau khi chết. Các hệ projectile/physics chuyển damage vào đây.
- `Defeated` là tín hiệu cấp thưởng hoặc VFX chết; `Removed` là tín hiệu giảm số active.
- `Destroy` trong Unity thường hoàn tất cuối vòng cập nhật; do đó `Removed` có thể xảy ra sau `Defeated`. Bộ điều phối không nên giả định cả hai đồng thời.
- Ví dụ dùng **Destroy/Instantiate**, chưa dùng pool. Khi dùng pool, `OnDestroy` không chạy mỗi lần trả về pool; phải thay bằng một thông báo **Despawned/Removed** được phát đúng một lần cho mỗi vòng đời spawn.

Nếu enemy có thêm AI, Animator và health bar, chúng phải tôn trọng bước khởi tạo này. Trong dự án lớn có thể dùng một **spawn context** chứa ID, độ khó, team, chủ thể đã sinh và dữ liệu lượt chơi, thay vì để mọi component tự đoán wave hiện tại.

## 5. WaveDirector: sinh theo lịch và theo dõi số đang hoạt động

Tạo `WaveDirector.cs` trên một GameObject tồn tại xuyên suốt arena. Ví dụ cố ý dùng coroutine để dễ quan sát tiến trình. Nó có ba cam kết:

1. Không sinh quá `maxAlive` enemy của wave đang chạy.
2. Không báo wave hoàn tất trước khi sinh đủ **và** không còn enemy thuộc wave đó.
3. Dừng coroutine, hủy các enemy do mình sở hữu và hủy subscription khi director bị disable.

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public sealed class WaveDirector : MonoBehaviour
{
    [SerializeField] private WaveDefinition[] waves =
        new WaveDefinition[0];

    [SerializeField] private Transform[] spawnPoints =
        new Transform[0];

    [SerializeField] private int randomSeed = 1729;
    [SerializeField] private bool startAutomatically = true;

    private readonly HashSet<EnemyLife> active =
        new HashSet<EnemyLife>();

    private System.Random random;
    private Coroutine routine;

    public int AliveCount => active.Count;
    public int CurrentWaveIndex { get; private set; } = -1;

    // Index truyền ra theo cách đánh số bắt đầu từ 1.
    public event Action<int, string> WaveStarted;
    public event Action<int> WaveCleared;
    public event Action AllWavesCleared;

    private void Start()
    {
        if (startAutomatically)
            Begin();
    }

    public void Begin()
    {
        if (routine != null || !ValidateConfiguration())
            return;

        random = new System.Random(randomSeed);
        routine = StartCoroutine(RunWaves());
    }

    private IEnumerator RunWaves()
    {
        for (int i = 0; i < waves.Length; i++)
        {
            CurrentWaveIndex = i;
            WaveDefinition wave = waves[i];

            // Được phát trước thời gian chuẩn bị.
            WaveStarted?.Invoke(i + 1, wave.WaveId);

            if (wave.PreparationSeconds > 0f)
                yield return new WaitForSeconds(
                    wave.PreparationSeconds);

            foreach (WaveDefinition.SpawnEntry entry
                     in wave.Entries)
            {
                for (int n = 0; n < entry.count; n++)
                {
                    // Nếu người chơi chưa hạ đủ enemy,
                    // không tạo thêm để vượt giới hạn.
                    while (active.Count >= wave.MaxAlive)
                        yield return null;

                    Spawn(entry.prefab, wave.HealthMultiplier);

                    if (entry.intervalSeconds > 0f)
                    {
                        yield return new WaitForSeconds(
                            entry.intervalSeconds);
                    }
                    else
                    {
                        // Interval 0: giới hạn 1 spawn/frame
                        // để tránh burst vô hạn trong một frame.
                        yield return null;
                    }
                }
            }

            // Tới đây đã sinh ĐỦ, nhưng còn chờ enemy rời wave.
            while (active.Count > 0)
                yield return null;

            WaveCleared?.Invoke(i + 1);
        }

        CurrentWaveIndex = -1;
        routine = null;
        AllWavesCleared?.Invoke();
    }

    private void Spawn(EnemyLife prefab, float healthMultiplier)
    {
        Transform socket = spawnPoints[
            random.Next(spawnPoints.Length)];

        EnemyLife enemy = Instantiate(
            prefab, socket.position, socket.rotation);

        enemy.InitializeForSpawn(healthMultiplier);
        enemy.Removed += OnEnemyRemoved;
        active.Add(enemy);
    }

    private void OnEnemyRemoved(EnemyLife enemy)
    {
        enemy.Removed -= OnEnemyRemoved;
        active.Remove(enemy);
    }

    private bool ValidateConfiguration()
    {
        if (waves == null || waves.Length == 0 ||
            spawnPoints == null || spawnPoints.Length == 0)
        {
            Debug.LogError(
                "WaveDirector needs waves and spawn points.",
                this);
            return false;
        }

        foreach (Transform point in spawnPoints)
        {
            if (point != null) continue;

            Debug.LogError("A spawn point is null.", this);
            return false;
        }

        foreach (WaveDefinition wave in waves)
        {
            if (wave == null || wave.Entries == null ||
                wave.Entries.Count == 0)
            {
                Debug.LogError("Missing/empty wave.", this);
                return false;
            }

            foreach (WaveDefinition.SpawnEntry entry
                     in wave.Entries)
            {
                if (entry != null && entry.prefab != null &&
                    entry.count > 0 && entry.intervalSeconds >= 0f)
                    continue;

                Debug.LogError(
                    "Wave has an invalid spawn entry.", this);
                return false;
            }
        }

        return true;
    }

    private void OnDisable()
    {
        if (routine != null)
        {
            StopCoroutine(routine);
            routine = null;
        }

        // Cleanup thuộc quyền WaveDirector khi reset/dỡ arena.
        foreach (EnemyLife enemy in active)
        {
            if (enemy == null) continue;

            enemy.Removed -= OnEnemyRemoved;
            Destroy(enemy.gameObject);
        }

        active.Clear();
        CurrentWaveIndex = -1;
    }
}
```

### Vì sao code dùng HashSet và sự kiện?

`HashSet<EnemyLife>` lưu **những enemy thuộc wave do director quản lý**. Khi enemy bị hủy, callback `OnEnemyRemoved` gỡ nó khỏi tập; không phải quét toàn bộ scene bằng `FindObjectsOfType` mỗi frame, vốn vừa tốn chi phí vừa dễ đếm nhầm enemy thuộc nhiệm vụ khác.

Trong phiên bản này, chỉ có **một wave hoạt động tại một thời điểm**. Vì vậy `active.Count` được hiểu là số enemy hiện còn của wave hiện tại. Nếu game cho phép wave chồng nhau, phải thêm ID owner hoặc bảng đếm theo wave, không tái sử dụng vô điều kiện logic “active chung bằng 0”.

### Những giới hạn cần biết

- `WaveDirector` chỉ kiểm tra **cấu hình**, chưa xác minh spawn socket an toàn trước vật cản, player hoặc NavMesh. Bổ sung ở mục 8.
- `Instantiate` gọi `Awake/OnEnable` của các component theo vòng đời Unity. Một enemy prefab không nên tự bắn/die trước khi `InitializeForSpawn` và subscription hoàn tất. Production có thể tạo theo factory/activation protocol để bảo đảm initialization trước khi AI hoạt động.
- Nếu enemy không bị đánh bại hoặc bị hủy, `active.Count` không giảm và wave **không kết thúc**. Đây là hành vi đúng theo điều kiện đã định nghĩa, nhưng game nên có policy xử lý enemy bị mắc kẹt hoặc player không thể tiếp cận.
- `WaveStarted` được gọi **trước** thời gian chuẩn bị; UI có thể hiển thị “Wave 2 — bắt đầu sau 2 giây”. Không hiểu sự kiện này là enemy đầu tiên đã xuất hiện.
- `WaitForSeconds` tuân theo game time scale. Khi `Time.timeScale=0`, lịch sinh tạm ngừng. Nếu muốn countdown lúc pause, cần clock khác và nhất quán với gameplay.
- Khi `OnDisable` hủy director, các enemy thuộc nó bị Destroy mà **không phát Defeated**, nên không tự có điểm thưởng. Hệ thắng/thua phải định nghĩa rõ cancel khác victory.
- Khi một lần chạy hoàn thành, `routine=null` cho phép gọi `Begin()` lại; nếu muốn chơi lại, phải reset scene, trạng thái enemy, điểm số và cờ chiến thắng theo flow gameplay riêng, không chỉ gọi Begin trên một scene đã đổi trạng thái.

## 6. Thiết lập prefab, scene và dữ liệu ba wave

Tạo scene `ArenaWavesLab` với cấu trúc:

```text
ArenaWavesLab
├── ArenaGround                  [Mesh/Collider]
├── Player                       [motor, health, input]
├── WaveSystem
│   ├── WaveDirector
│   ├── SpawnPoint_North         [Transform]
│   ├── SpawnPoint_East          [Transform]
│   └── SpawnPoint_West          [Transform]
├── EnemyFast.prefab             [chỉ là asset trong Project]
├── EnemyArmored.prefab          [chỉ là asset trong Project]
├── Main Camera
├── EventSystem / HUD Canvas
└── Audio / VFX Manager
```

**Prefab không nhất thiết đặt trong Hierarchy:** `EnemyFast` và `EnemyArmored` là prefab assets được tham chiếu bởi `WaveDefinition`. Khi chạy, `Instantiate` tạo **instance** trong scene.

Trên mỗi enemy prefab:

1. Gắn `EnemyLife` với base health thích hợp.
2. Thêm Collider và motor/physics phù hợp: `CharacterController`, `Rigidbody` hoặc `NavMeshAgent` tùy gameplay. Không cho nhiều hệ cùng điều khiển Transform mà không có quy tắc.
3. Gắn AI tấn công/di chuyển và Animator, nhưng chúng phải có cơ chế nhận **context lúc spawn**.
4. Đảm bảo damage đi qua `EnemyLife.TakeDamage`; không có script khác âm thầm `Destroy` enemy chỉ để “giả lập chết”.
5. Nếu muốn thưởng điểm, hệ điểm số đăng ký sự kiện `Defeated`; hệ đếm active dựa vào `Removed`.

Tạo ba `WaveDefinition` như bảng:

| Asset | Entries | `preparationSeconds` | `maxAlive` | `healthMultiplier` |
| --- | --- | ---: | ---: | ---: |
| `Wave01` | Fast ×3, interval 1,20 s | 2,0 s | 2 | 1,00 |
| `Wave02` | Fast ×4, interval 1,08 s | 2,0 s | 3 | 1,15 |
| `Wave03` | Fast ×3 (0,96 s), Armored ×2 (1,50 s) | 2,5 s | 3 | 1,30 |

Đặt các transform `SpawnPoint_North/East/West` ở vị trí player có thể quan sát hoặc dự đoán. Gán ba transform vào `WaveDirector.spawnPoints`; gán `Wave01/Wave02/Wave03` theo thứ tự vào `waves`. Trong ví dụ, mỗi lần sinh chọn ngẫu nhiên một spawn point bằng `System.Random` có seed; thứ tự **loại enemy** vẫn tuân theo entries.

### Kiểm tra một wave diễn tiến

Với `Wave01`:

1. `WaveStarted(1, "wave.01")` (nếu ID asset được đặt như vậy) được phát.
2. Chờ 2 giây chuẩn bị.
3. Sinh Fast thứ nhất, sau 1,20 giây sinh Fast thứ hai; `active.Count=2` nếu cả hai còn sống.
4. Đến lượt Fast thứ ba, coroutine **chờ** khi active đang bằng maxAlive=2.
5. Khi player hạ một Fast và đối tượng được Destroy, `Removed` giảm active về 1; sau đó Fast thứ ba được sinh.
6. Chỉ sau khi **đã tạo đủ 3 Fast** và **cả 3 rời vòng đời** thì phát `WaveCleared(1)`.
7. Hệ chuyển sang thời gian chuẩn bị Wave02.

Bằng cách này, số enemy xuất hiện có thể lệch khỏi mốc thời gian tuyệt đối khi player tiêu diệt chậm. Điều đó là **thiết kế throttling có chủ đích**, không phải coroutine bị lỗi.

## 7. Thiết kế độ khó theo nhịp, không chỉ tăng tất cả thông số

Có nhiều “núm chỉnh” độ khó:

| Núm chỉnh | Ảnh hưởng chính | Rủi ro nếu tăng quá nhanh |
| --- | --- | --- |
| **Tổng số enemy** | Khối lượng chiến đấu mỗi wave | Wave kéo dài, nhàm hoặc kiệt sức |
| **Số cùng tồn tại** (`maxAlive`) | Áp lực hiện tại lên người chơi và CPU | Bị vây không có đường thoát |
| **Spawn interval** | Nhịp xuất hiện | Burst gây quá tải, người chơi không kịp phản ứng |
| **Máu/giáp** | Thời gian hạ một enemy | Enemy thành “damage sponge” |
| **Damage/tốc độ enemy** | Khả năng gây nguy hiểm | Đòn đánh quá khó đọc/tránh |
| **Loại enemy** | Độ đa dạng chiến thuật | Khó hiểu nếu giới thiệu đồng loạt |
| **Vị trí sinh** | Mức độ an toàn, khoảng cách giao tranh | Spawn sau lưng/ngay cạnh người chơi bất công |
| **Môi trường** | Chướng ngại, cover, vùng nguy hiểm | Có thể tạo softlock hoặc lối đi bất khả thi |

### Một đường cong độ khó có trần

Với wave thứ `w` (bắt đầu từ 1), ta có thể định nghĩa:

\[
\text{HealthMultiplier}(w)
=\min(1.6,\ 1+0.15(w-1))
\]

\[
\text{Count}(w)=\min(8,\ 2+w)
\]

\[
\text{Interval}(w)
=\max(0.55,\ 1.2-0.12(w-1))
\]

Bảng kiểm tra:

| Wave | Count | Health multiplier | Interval (s) |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 1,00 | 1,20 |
| 2 | 4 | 1,15 | 1,08 |
| 3 | 5 | 1,30 | 0,96 |
| 6 | 8 | 1,60 | 0,60 |
| 7 | 8 | 1,60 | 0,55 |

Các công thức này là **mẫu để cân bằng**, không được script ở mục 5 tự tính ngầm: trong ví dụ `WaveDefinition`, nhà thiết kế **nhập trực tiếp** count, interval và multiplier vào asset cho từng wave. Chỉ dùng generator dựa trên công thức nếu muốn sinh nội dung tự động và có cơ chế kiểm soát kết quả.

### Kiểm chứng “khó hơn” có nghĩa gì

Giả sử Fast có base health 50 và player gây sát thương ổn định 20 HP/giây, bỏ qua thời gian tiếp cận và né tránh:

- Wave 1: Fast có 50 HP → thời gian hạ lý tưởng **2,5 giây**.
- Wave 3: Fast có 65 HP → thời gian hạ lý tưởng **3,25 giây**.
- Nếu đồng thời tăng số enemy và giảm interval, **áp lực tăng trên nhiều trục**: không chỉ 30% HP.

Thử nghiệm thực tế phải đo **time-to-kill**, sát thương người chơi nhận, số lần thua, thời gian rảnh giữa hai wave và FPS lúc đông enemy. Tăng HP không nhất thiết làm game hay hơn; đôi khi thêm loại enemy buộc người chơi đổi chiến thuật hiệu quả hơn.

### Dynamic difficulty adjustment (DDA)

Một số game điều chỉnh độ khó dựa trên phong độ: máu player, số lần chết, thời gian hạ wave hoặc độ chính xác. Nếu áp dụng:

- Thay đổi tại **ranh giới wave**, không tăng giảm sức mạnh enemy giữa lúc giao tranh nếu không có tín hiệu rõ.
- Có **giới hạn trên/dưới** và ghi nhận cấp độ thực đã áp dụng.
- Tránh quy tắc trừng phạt người chơi đang gặp khó (ví dụ càng chết nhiều càng tăng damage).
- Kiểm tra tính công bằng, tính dễ hiểu và khả năng tái hiện qua log.

Đối với một khóa học nền tảng, **độ khó được author trong ScriptableObject** thường dễ debug và test hơn DDA phức tạp.

## 8. Chọn vị trí sinh an toàn và phù hợp AI

Code demo chọn một vị trí bất kỳ trong `spawnPoints`. Trên thực tế, chọn điểm spawn cần kiểm tra:

1. **Hợp lệ về địa hình:** không nằm trong tường, collider hoặc mép vực.
2. **Hợp lệ với navigation:** nếu enemy dùng NavMeshAgent, phải nằm trên NavMesh của đúng Agent Type và khu vực di chuyển.
3. **Khoảng cách tối thiểu tới player:** không sinh ngay trong người chơi trừ khi gameplay chủ ý.
4. **Khả năng tiếp cận:** enemy có đường tới khu vực giao tranh, tránh sinh ở vùng bị cô lập.
5. **Không gian đủ cho Collider:** nơi sinh không chồng quá nhiều enemy.
6. **Công bằng về thông báo:** enemy mạnh có thể cần cảnh báo VFX/audio hoặc thời gian xuất hiện.

Đừng dùng `Physics.CheckSphere` làm một kiểm tra duy nhất cho mọi prefab: bán kính kiểm tra phải phản ánh collider của enemy, mask phải đúng layer và có thể cần NavMesh validation riêng.

### Mẫu kiểm tra vị trí đơn giản

Với enemy có radius xấp xỉ `0.4` unit, sàn XZ và một layer mask chỉ chứa vật cản:

```csharp
bool IsSpawnClear(
    Vector3 position,
    float enemyRadius,
    LayerMask obstacleMask)
{
    return !Physics.CheckSphere(
        position,
        enemyRadius,
        obstacleMask,
        QueryTriggerInteraction.Ignore);
}
```

Đây là đoạn **hỗ trợ minh họa**, đặt trong một class/`MonoBehaviour` hợp lệ. Nó chỉ kiểm tra một vùng hình cầu; đối với CapsuleCollider cao, check hình cầu có thể không đủ. Nếu dùng `NavMeshAgent`, cần thêm `NavMesh.SamplePosition` với bán kính nhỏ rồi xác nhận spawn position nằm trong vùng được phép và có thể tới người chơi.

### Chính sách khi không tìm được điểm spawn

Không nên tạo enemy xuyên tường chỉ vì vòng lặp đã đến lượt. Các phương án:

- Thử ngẫu nhiên **tối đa N vị trí**, sau đó dời spawn sang lần kiểm tra sau.
- Nếu mọi điểm đều không hợp lệ trong thời gian dài, báo lỗi cấu hình hoặc chuyển sang một spawn point dự phòng đã được xác minh.
- Không chạy vòng lặp tìm vị trí **vô hạn trong một frame**.
- Nếu một wave yêu cầu 10 enemy nhưng chỉ có chỗ cho 3, cần quyết định chờ/hàng đợi hay giới hạn số tồn tại; không đơn giản “bỏ qua” enemy rồi báo wave hoàn tất mà không có luật rõ.

Đối với game có checkpoint hoặc arena khác nhau, có thể chia spawn point thành nhóm **gần/xa**, **đất/nước**, **tầm xa/cận chiến**, thay vì coi mọi Transform là tương đương.

## 9. Instantiate/Destroy và object pooling

Ví dụ ở trên sử dụng `Instantiate` khi tạo và `Destroy` khi enemy rời scene. Cách này dễ hiểu, phù hợp bài thực hành và một số game có số enemy thấp. Nhưng trong game nhiều projectile, enemy xuất hiện dày hoặc VFX liên tục, việc tạo/hủy thường xuyên có thể tạo:

- Allocation/GC và chi phí cấp phát dữ liệu component.
- Chi phí `Awake`, `OnEnable`, `Start`, `OnDisable`, `OnDestroy`.
- Tải khởi tạo Animator, Collider, NavMeshAgent hoặc audio state.
- Frame spike khi nhiều object xuất hiện/biến mất cùng lúc.

**Object pooling** giữ một tập instance để tái sử dụng. Khi sinh, lấy instance từ pool; khi rời wave, đưa instance về pool thay vì Destroy. Điều này không phải thay thế một dòng `Destroy` bằng `SetActive(false)` mà không xét state.

| Khía cạnh | Instantiate/Destroy | Pooling |
| --- | --- | --- |
| Vòng đời | Tạo và hủy instance | Spawn/despawn nhiều lần trên cùng instance |
| Reset health/AI | Tạo mới rồi initialize | **Bắt buộc reset** mỗi lần lấy từ pool |
| Sự kiện removed | Có thể nhận khi `OnDestroy` | Phải **phát khi despawn**, không chờ OnDestroy |
| Bộ nhớ | Giải phóng sau khi hủy theo cơ chế Unity | Pool giữ instance trong bộ nhớ |
| Chi phí ban đầu | Thường nhẹ khi lượng ít | Có thể prewarm, tạo chi phí khởi đầu |
| Khả năng lỗi state cũ | Thấp hơn | Cao nếu quên reset Animator, coroutine, delegate, target |

### Giao ước pooling tối thiểu

Một hệ sản xuất nên có API theo kiểu:

```text
Spawn(context) → initialize health/AI/animator → activate
Despawn(reason) → emit Removed exactly once
                → stop AI/coroutines/audio/VFX
                → unsubscribe event listeners
                → reset ownership/state
                → deactivate and return to pool
```

`reason` có thể là `Defeated`, `WaveCanceled`, `SceneUnloaded` hoặc `TimedOut`. Điểm thưởng chỉ cấp cho `Defeated`, còn bộ đếm active phải giảm cho **mọi lần despawn có hợp đồng**. Khi nâng cấp ví dụ sang pool, **không giữ nguyên** logic `OnDestroy` là thông báo rời wave duy nhất.

Một lỗi phổ biến là enemy được lấy từ pool hai lần nhưng listener cũ vẫn tồn tại, khiến một lần chết làm điểm tăng gấp đôi và `AliveCount` giảm sai. Kiểm tra unsubscribe đối xứng và không gọi `Removed` hai lần cho một lượt spawn.

## 10. Kết nối UI, âm thanh, VFX và hệ thống điểm

`WaveDirector` phát `WaveStarted`, `WaveCleared` và `AllWavesCleared`. Các hệ hiển thị có thể **subscribe** để cập nhật HUD mà không phải sửa code điều phối spawn.

Ví dụ trên một GameObject HUD có tham chiếu tới Director:

```csharp
using UnityEngine;

public sealed class WaveAnnouncements : MonoBehaviour
{
    [SerializeField] private WaveDirector director;

    private void OnEnable()
    {
        if (director == null) return;

        director.WaveStarted += HandleWaveStarted;
        director.WaveCleared += HandleWaveCleared;
        director.AllWavesCleared += HandleVictory;
    }

    private void OnDisable()
    {
        if (director == null) return;

        director.WaveStarted -= HandleWaveStarted;
        director.WaveCleared -= HandleWaveCleared;
        director.AllWavesCleared -= HandleVictory;
    }

    private void HandleWaveStarted(int number, string id)
    {
        Debug.Log($"Wave {number}: {id}");
        // Cập nhật UI countdown / phát audio báo trước.
    }

    private void HandleWaveCleared(int number)
    {
        Debug.Log($"Wave {number} cleared.");
        // Cập nhật HUD, thưởng bonus qua gameplay service.
    }

    private void HandleVictory()
    {
        Debug.Log("All waves cleared.");
        // Gọi GameState/ResultScreen, không chỉ log.
    }
}
```

**Quan trọng về thứ tự lifecycle:** để nhận sự kiện đầu tiên, hãy bảo đảm `WaveAnnouncements` đã subscribe **trước khi** `WaveDirector.Begin()` bắt đầu phát `WaveStarted`. Trong demo, Director tự bắt đầu ở `Start()`, còn HUD subscribe trong `OnEnable()` nên thường phù hợp khi cả hai active từ đầu scene. Khi tạo HUD muộn, tốt hơn expose trạng thái snapshot/current wave cho UI đồng bộ lại thay vì giả định đã nhận mọi event.

### Score và loot

- `EnemyLife.Defeated` có thể kích hoạt cộng điểm hoặc rơi vật phẩm.
- `EnemyLife.Removed` chỉ cập nhật ownership và active count.
- `WaveCleared` có thể thưởng bonus **một lần** theo ID wave; hệ điểm số phải tự ngăn reward trùng nếu sequence được chạy lại ngoài ý định.
- Âm thanh/VFX chết chỉ dành cho Defeated, không phát khi scene unload.
- Health bar và Animator theo dõi health/state của **đúng instance enemy**, không đọc một biến `currentHealth` chung trên ScriptableObject cấu hình.

Nếu game có boss, wave có thể điều phối cả chuyển camera hoặc Timeline giới thiệu boss. Nhưng **cutscene không nên tự quyết định logic wave đã hoàn tất**; kết quả gameplay vẫn dựa vào trạng thái spawn và enemy.

## 11. Vòng đời scene, checkpoint và tính tái hiện

Một trận đấu có thể bị gián đoạn giữa chừng:

| Sự kiện | Phản ứng cần thiết |
| --- | --- |
| Player chết | Ngừng spawn, quyết định dọn enemy hoặc đóng băng để hiển thị Game Over |
| Retry level | Reset wave index, RNG seed/state, enemy, health player, score theo luật |
| Chuyển scene | Dừng coroutine, unsubscribe, destroy/despawn owned enemies |
| Pause | Chọn rõ lịch sinh dùng game time hay unscaled time |
| Save giữa wave | Lưu index, tiến độ spawn, số enemy, trạng thái/seed đủ để khôi phục nếu gameplay yêu cầu |
| Boss intro | Tạm dừng lịch spawn/AI theo policy, bàn giao camera rồi khôi phục |

### Random seed là công cụ tái hiện, không tự bảo đảm replay

`System.Random(randomSeed)` giúp bạn chạy các lựa chọn spawn point có thể tái hiện trong cùng điều kiện và môi trường thực thi. Nhưng số lần gọi random, thứ tự sự kiện, thời gian enemy chết và khác biệt phiên bản runtime có thể làm chuỗi kết quả thay đổi. Nếu muốn **replay chính xác**, cần ghi một danh sách quyết định spawn (prefab, vị trí, thời điểm, seed/state) cùng trạng thái gameplay, không chỉ lưu một con số seed.

### Có nên dùng DontDestroyOnLoad?

Không mặc định. `WaveDirector` của ví dụ sở hữu enemy và spawn points **thuộc một scene**; nếu giữ Director qua scene nhưng spawn points cũ bị hủy, references sẽ không còn hợp lệ. Với nhiều scene, nên có một service tiến trình cấp cao lưu trạng thái level, còn Director/Transform spawn points được tạo lại khi scene mới load.

## 12. Lỗi phổ biến và kiểm tra hiệu năng

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Wave vừa bắt đầu đã báo hoàn tất | Chỉ kiểm tra `aliveCount == 0` trước khi sinh đủ | Kết thúc sau khi hết lịch sinh **và** active bằng 0 |
| Wave không bao giờ kết thúc | Enemy bị kẹt, không phát Removed khi despawn | Theo dõi ownership, thêm chính sách stuck/despawn |
| Một enemy chết cộng hai lần điểm | Event đăng ký lặp hoặc không có guard chết | Đặt cờ trước callback, unsubscribe và kiểm tra reward |
| Đột nhiên sinh 30 enemy cùng lúc | Không giới hạn số active, interval bằng 0 tạo burst | Dùng maxAlive, scheduler và spawn budget |
| Enemy sinh xuyên tường | Spawn point không hợp lệ, không kiểm tra collider | Kiểm tra điểm spawn/NavMesh trước Instantiate |
| NPC không di chuyển sau spawn | NavMeshAgent không nằm trên NavMesh, AI chưa Initialize | Kiểm tra placement và spawn context |
| Enemy vừa spawn đã chết | Máu chưa được reset trước khi AI nhận damage | Khởi tạo trước khi bắt đầu gameplay |
| Đã Cancel nhưng vẫn có enemy | Chỉ dừng coroutine, chưa dọn owned instances | Có contract cleanup trong `OnDisable` |
| Bật lại Director nhưng wave bị lỗi | Trạng thái runtime chưa reset, event cũ còn | Reset theo vòng đời, kiểm tra listener |
| Game càng về cuối càng giật | Instantiate/Destroy dày, Animator/AI/physics quá nhiều | Pooling khi có số đo, giảm maxAlive và profile |
| Pool trả object nhưng active count không giảm | Dựa vào OnDestroy trong khi object chỉ SetActive(false) | Phát Removed khi Despawn |
| Wave khó tăng đột ngột | Cùng lúc tăng máu, số lượng, damage và giảm interval | Đặt budget/cap, test từng trục khó |
| Thời gian sinh lệch khi pause | `WaitForSeconds` dùng scaled time | Xác định chính sách pause và clock |
| Chuyển scene bị null spawn points | Manager sống lâu hơn scene | Quy định owner theo scene và dựng lại references |

### Dữ liệu cần đo thay vì chỉ nhìn FPS

Dùng Unity Profiler và telemetry đơn giản ghi nhận:

- **Spawn requests/giây**, số spawn thành công/thất bại và thời gian chờ do `maxAlive`.
- **Active enemy peak**, thời gian hoàn thành từng wave, tỷ lệ người chơi thua.
- **Main Thread**, scripts, Animator, physics, NavMesh/AI, GC allocations và memory.
- **Chi phí tải prefab/VFX/audio**, frame spike ngay khi spawn hoặc khi nhiều enemy chết.
- **Thiết bị đích**: CPU/GPU, bộ nhớ, nhiệt độ và tốc độ khung hình khi chạy wave khó nhất.

Một trần `maxAlive = 10` có thể phù hợp trên PC nhưng quá nặng với mobile nếu mỗi enemy có Animator, mesh skinned và NavMeshAgent phức tạp. Không quyết định trần chỉ từ con số enemy mà bỏ qua chi phí từng prefab.

## 13. Ma trận kiểm thử hệ wave

Tạo scene `ArenaWavesLab` và thử các ca sau. Những ca có lỗi cố ý nên thực hiện trên bản sao scene hoặc hoàn nguyên Inspector sau thử nghiệm.

| Mã | Dữ kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| GW-01 | Wave01 có 3 Fast, maxAlive=2 | Không có quá 2 Fast đang tồn tại cùng lúc |
| GW-02 | Hai Fast còn sống khi đến lượt sinh thứ ba | Coroutine chờ, không vượt maxAlive |
| GW-03 | Một Fast bị đánh bại | Chỉ cấp reward một lần; active giảm sau Removed |
| GW-04 | Mọi enemy chết nhưng còn entry chưa sinh | Wave **chưa** được báo cleared |
| GW-05 | Đã sinh hết và active về 0 | `WaveCleared` phát đúng một lần |
| GW-06 | Wave03 có hai loại prefab | Sinh đúng số lượng và loại theo entries |
| GW-07 | WaveDefinition có prefab null | Preflight báo cấu hình lỗi, không bắt đầu |
| GW-08 | Mảng spawnPoints chứa null | Không chạy cho tới khi sửa Inspector |
| GW-09 | Enemy bị Destroy do script khác | Removed làm active giảm, không tự thưởng Defeated |
| GW-10 | Disable WaveDirector giữa wave | Dừng routine, dọn owned instances và listeners |
| GW-11 | Chạy lại scene cùng seed và điều kiện | Spawn point sequence có thể tái hiện trong cùng môi trường |
| GW-12 | Enemy không thể bị tiêu diệt | Wave chờ theo luật; kiểm tra policy fail-safe |
| GW-13 | Time.timeScale=0 trong countdown | WaitForSeconds dừng tiến độ theo scaled time |
| GW-14 | Pooling được tích hợp | Mỗi Despawn giảm active đúng một lần và reset health/AI |
| GW-15 | 20 enemy AI/Animator/VFX cùng hoạt động | Đo peak CPU, GC, memory, frame time |
| GW-16 | Build trên thiết bị đích | Asset tham chiếu đầy đủ; FPS và cảm giác nhịp wave chấp nhận được |

### Kiểm thử số liệu độ khó

Với base health Fast = 50, `healthMultiplier` theo bảng ba wave:

- Wave 1: 50 HP.
- Wave 2: 57,5 HP.
- Wave 3: 65 HP.

Không cộng `+15` HP mỗi wave khi cấu hình đang dùng **hệ số nhân**; cũng không nhân lũy tiến theo máu của lần sinh trước. Mỗi instance phải lấy **baseMaxHealth của prefab × multiplier hiện tại**. Nếu health của một enemy đã bị damage rồi dùng pool, lần spawn kế tiếp phải reset từ dữ liệu gốc, không từ health còn lại.

## 14. Bài tập thực hành và tự đối chiếu

**Bối cảnh:** bạn làm một arena Unity 3D, người chơi phải vượt ba wave. Hai enemy prefab `Fast` và `Armored` có health cơ bản lần lượt **50** và **120**. Player gây damage qua một hệ combat gọi `EnemyLife.TakeDamage`; các điều kiện đường đi và spawn points được cấu hình hợp lệ.

### Đề bài

1. Tạo ba `WaveDefinition` theo bảng mục 6. Giữ thứ tự Fast trước Armored cho Wave03.
2. Gắn `WaveDirector` vào scene và gán ba spawn points North/East/West. Không đưa prefab asset vào Hierarchy như enemy sống có sẵn.
3. Đặt `Wave01.maxAlive=2`, sinh 3 Fast với interval 1,20 giây. Ghi nhận thời điểm sinh thứ ba nếu hai enemy đầu chưa chết.
4. Gắn một hệ thử nghiệm gọi `TakeDamage(50)` lên một Fast của Wave01. Xem thứ tự `Defeated`, `Removed` và `WaveCleared`.
5. Tính health của Fast và Armored trong Wave03 với multiplier 1,30.
6. Tạo UI `WaveAnnouncements` nhận `WaveStarted` và `WaveCleared`.
7. Thử reset arena khi đang Wave02. Kiểm tra coroutine dừng, số active về 0 và không cộng điểm cho enemy bị dọn.
8. Tạo một spawn point nằm trong tường để quan sát rủi ro; đề xuất validation và chính sách thử lại.
9. Nếu có thời gian, thay Instantiate/Destroy bằng pool; viết giao ước Despawn và test không còn callback lặp.
10. Chạy build trên thiết bị mục tiêu, đo FPS và GC ở Wave03.

### Tự đối chiếu

**1. Fast thứ ba của Wave01 có được sinh khi hai Fast đầu vẫn sống không?**

Không. `maxAlive=2`, nên bộ điều phối chờ một enemy rời tập `active`. Interval 1,20 giây là **khoảng chờ tối thiểu theo lịch sinh**, không cho phép vượt trần active.

**2. Health của Fast và Armored ở Wave03 là bao nhiêu?**

Fast: `50 × 1,30 = 65 HP`. Armored: `120 × 1,30 = 156 HP`. Mỗi enemy được khởi tạo từ **base health của prefab**, không cộng dồn từ wave trước.

**3. Tại sao Defeated khác Removed?**

`Defeated` là kết quả bị hạ trong chiến đấu và có thể cấp thưởng. `Removed` nghĩa là enemy **không còn tham gia wave**; nó có thể bị Destroy vì reset hoặc scene unload. Ghép hai nghĩa sẽ dễ thưởng sai.

**4. Tại sao WaveCleared cần cả hai điều kiện?**

Vì `active.Count` có thể tạm bằng 0 khi còn enemy chờ sinh. Chỉ khi **đã sinh đủ theo lịch** và **không còn enemy active** mới hoàn tất wave.

**5. Nếu nhiều enemy chết cùng frame, có xảy ra số active âm không?**

Trong demo, `HashSet.Remove` theo identity gỡ mỗi enemy tối đa một lần; `EnemyLife.defeated` chặn phát Defeated trùng. Với hệ pooling, vẫn phải bảo đảm `Removed` chỉ phát một lần trên mỗi lượt spawn và không giữ listener cũ.

**6. Vì sao không tăng số enemy, máu, damage và tốc độ sinh vô giới hạn?**

Vì độ khó và chi phí CPU/GPU tăng đồng thời có thể phá nhịp chơi, tạo tình huống không thể thắng hoặc làm tụt FPS. Cần giới hạn `maxAlive`, cap multiplier, kiểm thử time-to-kill và đo trên thiết bị đích.

**7. Nếu enemy spawn nhưng NavMeshAgent không hoạt động, nên sửa logic wave hay địa điểm sinh?**

Kiểm tra spawn point có hợp lệ trên NavMesh không, Agent Type/area mask và quy trình khởi tạo enemy. WaveDirector chỉ quản lý lịch sinh; vấn đề đường đi thuộc hệ navigation/AI. Không nên sửa bằng cách thêm enemy liên tục để thay những enemy đang kẹt.

## 15. Ghi nhớ

Một hệ gameplay quản lý wave ổn định có các ranh giới rõ:

- **WaveDefinition:** dữ liệu thiết kế — prefab, số lượng, interval, trần active, hệ số độ khó.
- **WaveDirector:** trạng thái runtime — wave hiện tại, lịch sinh, đối tượng đã sinh, điều kiện hoàn tất.
- **EnemyLife:** vòng đời instance — khởi tạo health, Defeated, Removed.
- **AI/motor:** hành vi di chuyển/tấn công — không quyết định số lượng wave.
- **UI/audio/VFX/score:** phản ứng qua sự kiện — không trực tiếp thay đổi lịch spawn tùy ý.
- **Spawn validation:** quyết định vị trí có an toàn và hợp lệ không trước khi tạo instance.
- **Difficulty budget:** tăng nhịp và tính đa dạng có trần, được kiểm chứng bằng dữ liệu.
- **Cleanup/pooling:** bất kỳ enemy nào rời vòng đời phải được hủy subscription và giảm active đúng một lần.

Khi thiết kế, hãy hỏi: **“Đã lên lịch sinh hết chưa, còn bao nhiêu enemy thực sự đang được quản lý, vì sao chúng rời wave, và mức áp lực hiện tại có công bằng với người chơi cùng thiết bị đích không?”** Trả lời được bốn câu hỏi đó là nền tảng để phát triển hệ **spawn, wave và độ khó** có thể mở rộng trong **GAME_UNITY**.
