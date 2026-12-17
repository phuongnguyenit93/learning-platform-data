# Thiết kế hệ thống dựa trên dữ liệu và cấu hình trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi dự án mở rộng, việc nhúng mọi quy tắc và thông số trực tiếp trong các script khiến thay đổi gameplay khó kiểm soát, tạo nhiều mã lặp và khó thử nghiệm.

Bài học thuộc chương **Kiến trúc mã** này hướng dẫn cách thiết kế một hệ thống **data-driven**: mã định nghĩa *hệ thống hoạt động như thế nào*, còn dữ liệu cấu hình mô tả *đối tượng cụ thể hoạt động với những tham số nào*.

Sau bài học, bạn có thể:

- Phân biệt **logic**, **cấu hình thiết kế**, **trạng thái runtime** và **dữ liệu lưu lâu dài**.
- Chọn giữa `ScriptableObject`, prefab/variant, field trong Inspector và dữ liệu tải từ ngoài theo nhu cầu.
- Dùng một bộ mã C# chung để điều khiển nhiều loại kẻ địch và nhiều đợt spawn dựa trên asset cấu hình.
- Thiết lập ranh giới trách nhiệm giữa lớp dữ liệu thuần C#, `MonoBehaviour` và asset Unity.
- Tránh sửa nhầm cấu hình dùng chung khi game đang chạy, kiểm tra tham chiếu và quản lý vòng đời tài nguyên.
- Kiểm thử thay đổi cấu hình, xử lý dữ liệu thiếu/sai và đo tác động lên hiệu năng ở thiết bị đích.

## 1. Data-driven design là gì và giải quyết vấn đề nào?

Hãy tưởng tượng một trò chơi có kẻ địch **Fast** và **Tank**. Nếu mỗi loại dùng một script riêng chỉ để thay máu, tốc độ và phần thưởng, bạn dễ viết:

```csharp
// Minh họa cách làm khó mở rộng:
if (enemyType == "Fast")
{
    maxHealth = 60;
    moveSpeed = 6f;
}
else if (enemyType == "Tank")
{
    maxHealth = 220;
    moveSpeed = 1.5f;
}
```

Cách này có thể đủ cho bản thử rất nhỏ, nhưng khi có 20 loại kẻ địch, nhiều độ khó và nhiều level, bạn phải chỉnh code mỗi lần muốn cân bằng chỉ số. Những chuỗi `"Fast"` và `"Tank"` cũng dễ sai chính tả; gameplay, dữ liệu và việc định danh bị trộn lẫn.

Trong cách làm **dựa trên dữ liệu**:

- Một script `EnemyUnit` xử lý hành vi dùng chung: khởi tạo, nhận sát thương và di chuyển.
- Các asset `EnemyDefinition` lưu những giá trị riêng: máu tối đa, tốc độ, âm thanh.
- Prefab quyết định cấu trúc GameObject, renderer, collider và component.
- Asset `WaveDefinition` lưu danh sách loại kẻ địch, số lượng và khoảng cách thời gian sinh.
- Một `WaveSpawner` đọc `WaveDefinition` và thực hiện lệnh spawn; đổi đội hình không cần viết thêm `if/else` cho từng level.

| Nội dung thay đổi | Kiểu thiết kế hard-code | Kiểu thiết kế dựa trên cấu hình |
| --- | --- | --- |
| Fast có 60 máu thay vì 80 | Sửa hằng số hoặc nhánh trong script | Sửa asset `EnemyFast.asset` |
| Level 2 sinh thêm một Tank | Sửa logic spawn gắn với scene | Sửa `WaveDefinition` được gán cho level |
| Đổi prefab hiển thị của Tank | Sửa chỗ instantiate riêng | Đổi reference prefab trong cấu hình thích hợp |
| Cùng AI nhưng khác tốc độ | Tạo script con hoặc nhánh riêng | Dùng chung component, đọc tốc độ từ definition |
| Kiểm tra dữ liệu trước build | Dễ thiếu một nhánh code | Có thể duyệt asset và xác thực theo quy tắc thống nhất |

**Điều quan trọng:** data-driven không có nghĩa trò chơi không cần code. Những quy tắc phức tạp như phát hiện mục tiêu, tính sát thương, điều khiển Rigidbody hoặc xử lý âm thanh vẫn nằm ở mã có kiểm thử; dữ liệu cung cấp tham số và lựa chọn hành vi được thiết kế trước.

### Đừng nhầm data-driven design với Data-Oriented Design (DOD)

- **Data-driven**: nội dung/hành vi được điều khiển bằng dữ liệu cấu hình, thay vì hard-code nhiều biến thể.
- **Data-oriented**: tối ưu cách biểu diễn và xử lý dữ liệu theo luồng truy cập bộ nhớ, CPU/cache, thường được thảo luận cùng ECS/DOTS.

Bạn có thể áp dụng data-driven design với **GameObject + MonoBehaviour thông thường** mà không cần chuyển toàn dự án sang ECS. Hai phương pháp cũng có thể kết hợp khi phù hợp.

## 2. Tách bốn loại dữ liệu theo chủ sở hữu và vòng đời

Một hệ thống bền vững cần trả lời: **ai sở hữu dữ liệu, ai được quyền thay đổi, và dữ liệu sống bao lâu?**

| Loại | Ví dụ của kẻ địch | Nơi nên lưu | Có nên thay trực tiếp trong gameplay? |
| --- | --- | --- | --- |
| **Cấu hình thiết kế (definition)** | Máu tối đa 60, tốc độ 6, hiệu ứng âm thanh | `ScriptableObject`, prefab, dữ liệu content có version | Thường **không** sửa asset dùng chung lúc chạy |
| **Trạng thái instance runtime** | Máu hiện tại 35, mục tiêu đang đuổi, timer tấn công | Field/lớp state thuộc mỗi GameObject đang sống | **Có**, theo logic gameplay |
| **Trạng thái phiên chơi (session)** | Level hiện tại, số xu đã kiếm, độ khó đang chọn | Session manager/model runtime, có ownership rõ | Có, theo vòng đời phiên |
| **Save data** | Xu, tiến trình mở khóa, checkpoint cần giữ qua lần chơi | DTO versioned + file/cloud save | Đổi qua luồng lưu/nâng schema có kiểm soát |

Ví dụ, `EnemyFast.asset` là **cấu hình dùng chung** cho 100 instance. Khi một enemy bị đánh từ 60 xuống 20 máu, không được viết `definition.maxHealth = 20`: làm vậy sẽ thay đổi một nguồn mà các instance khác đang dùng, đồng thời dễ gây thay đổi asset không mong muốn trong Editor. Thay vào đó, giữ `currentHealth` trên instance.

```mermaid
flowchart TD
    Design["EnemyDefinition asset: maxHealth, moveSpeed"] --> Prefab["EnemyFast prefab: GameObject + components"]
    Prefab --> InstanceA["EnemyUnit A trong scene"]
    Prefab --> InstanceB["EnemyUnit B trong scene"]
    InstanceA --> StateA["HealthState A: 20 / 60"]
    InstanceB --> StateB["HealthState B: 60 / 60"]
    Wave["WaveDefinition asset: loại và số lượng"] --> Spawner["WaveSpawner"]
    Spawner --> InstanceA
    Spawner --> InstanceB
    Session["Session state: coins, checkpoint"] --> Save["Save DTO / file lưu"]
```

Cấu hình là nguồn dữ liệu **mặc định**; mỗi instance có state độc lập; save game không tự đồng nhất với các giá trị Inspector của prefab.

### Tính bất biến ở mức thiết kế

`ScriptableObject` không tự là đối tượng immutable trong C#. Nhưng bạn có thể **thiết kế API chỉ đọc** đối với gameplay: các field `private [SerializeField]` và property chỉ có getter. Đó là một **quy ước kiến trúc**, không phải biện pháp ngăn mọi reflection hoặc đoạn code Editor sửa asset.

Quy tắc đề xuất:

1. Designer thay đổi asset trong Editor, lưu qua version control.
2. Runtime **đọc** cấu hình, tạo state instance rồi cập nhật state đó.
3. Nếu cần buff/debuff, độ khó hoặc sửa tham số trong trận, tính **giá trị hiệu lực runtime** từ cấu hình + modifier; không ghi ngược vào asset chung.
4. Khi cần giữ trạng thái qua lần mở game, serialize một **save DTO** riêng.

## 3. Các nguồn cấu hình trong Unity và cách lựa chọn

Không có một kiểu lưu dữ liệu phù hợp cho mọi hệ thống.

| Công cụ | Phù hợp khi | Giới hạn và lưu ý |
| --- | --- | --- |
| `[SerializeField]` trên `MonoBehaviour` | Vài tham số riêng của một instance hoặc một prefab | Dễ phát sinh override ở nhiều scene; khó dùng một nguồn chung cho nhiều prefab |
| **Prefab / prefab variant** | Lưu cấu trúc GameObject, component, renderer, collider, hierarchy, giá trị mặc định cho họ đối tượng | Không nên dùng prefab asset như database cho dữ liệu trạng thái thay đổi liên tục |
| **`ScriptableObject` asset** | Nhiều đối tượng cùng tham chiếu cấu hình có kiểu rõ ràng | Là asset dùng chung; sửa lúc chạy có thể tạo lỗi lan truyền, không phải giải pháp save game |
| **`[Serializable]` class/struct** | Nhóm dữ liệu nhỏ được serialize bên trong asset/component | Quy tắc serializer Unity có giới hạn; dữ liệu có thể được lưu inline tùy cách dùng |
| **JSON/CSV/YAML do ứng dụng quản lý** | Nội dung số lượng lớn, import từ bảng, live-ops hoặc cấu hình từ backend | Cần parser, schema/version, validation, kiểm soát bảo mật và đường tải |
| **`ScriptableObject` + Addressables/AssetBundle** | Cần phân phối/tải nội dung theo nhu cầu, quản lý gói tài nguyên | Phải theo đúng cơ chế load/release của hệ đó; reference có vòng đời riêng |

**ScriptableObject thường là lựa chọn dễ bắt đầu** cho cấu hình thiết kế trong Unity vì Inspector hỗ trợ field, asset reference và quy trình version control. Tuy nhiên không nên chọn nó chỉ vì “mọi loại dữ liệu đều cần là asset”; một giá trị duy nhất chỉ dùng tại một prefab có thể chỉ cần `[SerializeField]`.

### Tách identity khỏi tên file

Một asset có thể đổi tên hoặc chuyển thư mục khi tổ chức dự án. Nếu tiến trình game, loot table hoặc save tham chiếu một loại kẻ địch bằng mã định danh, nên thiết kế **stable ID** như `enemy.fast`, `enemy.tank` để mapping qua phiên bản. Không nên xem `ScriptableObject.name` hoặc tên hiển thị đã dịch là định danh lưu save bền vững.

Unity giữ nhiều liên kết asset nội bộ bằng GUID từ `.meta`; không chỉnh/xóa metadata tùy tiện, và giữ các tệp `.meta` liên quan trong version control. Stable ID dùng ở schema gameplay là trách nhiệm riêng của nhóm và cần kiểm tra tính duy nhất.

## 4. Kiến trúc ví dụ: một luồng spawn điều khiển bằng asset

Chúng ta xây dựng một hệ thống nhỏ có hai loại enemy và một đợt spawn:

```text
EnemyFast.asset           EnemyTank.asset
    |                          |
    v                          v
EnemyFast.prefab          EnemyTank.prefab
    [EnemyUnit]               [EnemyUnit]
           \                   /
            \                 /
             Wave01.asset
              [WaveDefinition: Entries]
                       |
                       v
                 WaveSpawner
                       |
             Instantiate prefab
                       |
                  EnemyUnit.Initialize()
                       |
                 HealthState riêng
                       |
           Update / TakeDamage / Destroy
```

### Ranh giới trách nhiệm

| Thành phần | Biết điều gì? | Không nên chịu trách nhiệm |
| --- | --- | --- |
| `EnemyDefinition` | Giá trị cấu hình enemy và ID | Tự truy tìm player, di chuyển GameObject hoặc ghi file save |
| `HealthState` (C# thuần) | Máu hiện tại, quy tắc trừ máu | Truy cập SceneManager, Transform, âm thanh hay renderer |
| `EnemyUnit` (`MonoBehaviour`) | Kết nối data với GameObject, di chuyển và nhận damage | Tự quyết định tổng số enemy trong wave |
| `WaveDefinition` | Danh sách prefab, số lượng, khoảng spawn | Tự chạy coroutine hoặc instantiate trong Editor |
| `WaveSpawner` (`MonoBehaviour`) | Khi nào và ở đâu tạo enemy, đối tượng mục tiêu | Chứa hard-code sức mạnh riêng cho từng loại enemy |
| `GameSession / SaveSystem` (ngoài ví dụ) | Tiến trình, điểm số, lưu/khôi phục | Ghi đè asset design vì máu hiện tại giảm |

Với cách chia này, một script xử lý spawn không cần biết tên `Fast` hay `Tank`; nó chỉ đọc các entry đã được khai báo.

## 5. Xây dựng asset `EnemyDefinition`

Tạo script `EnemyDefinition.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "EnemyDefinition",
    menuName = "GAME_UNITY/Enemy Definition")]
public sealed class EnemyDefinition : ScriptableObject
{
    [SerializeField] private string stableId = "enemy.new";
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;
    [SerializeField] private AudioClip spottedClip;

    public string StableId => stableId;
    public int MaxHealth => maxHealth;
    public float MoveSpeed => moveSpeed;
    public AudioClip SpottedClip => spottedClip;

    private void OnValidate()
    {
        if (maxHealth < 1) maxHealth = 1;
        if (moveSpeed < 0f) moveSpeed = 0f;
    }
}
```

**Giải thích:**

- `CreateAssetMenu` cho phép tạo asset từ menu **Assets > Create > GAME_UNITY > Enemy Definition** (vị trí menu tùy Editor).
- `[SerializeField]` cho phép designer chỉnh giá trị trong Inspector mà field vẫn `private` đối với các script khác.
- Các property chỉ đọc là hợp đồng để gameplay **đọc** cấu hình thay vì sửa trực tiếp.
- `OnValidate` kiểm tra giới hạn số đơn giản khi thay đổi asset trong Editor; nó **không thay thế** việc kiểm tra null, ID trùng và dữ liệu không hợp lệ khi build.
- `spottedClip` minh họa tham chiếu asset âm thanh. AudioClip không được sao chép thành 100 bản chỉ vì có 100 enemy instance tham chiếu cùng definition.

Tạo hai asset:

| Asset | `stableId` | `maxHealth` | `moveSpeed` | `spottedClip` |
| --- | --- | ---: | ---: | --- |
| `EnemyFast.asset` | `enemy.fast` | 60 | 6 | Có thể để trống hoặc gán clip phù hợp |
| `EnemyTank.asset` | `enemy.tank` | 220 | 1,5 | Có thể để trống hoặc gán clip phù hợp |

Giữ `stableId` **duy nhất** trong tập enemy definitions. Nếu hai asset cùng ID, dữ liệu lưu hay bảng nội dung có thể ánh xạ sai. Các con số là dữ liệu minh họa bài tập, không phải khuyến nghị cân bằng game.

**Không dùng `OnValidate` để tự tạo GUID hoặc sửa các asset khác một cách không kiểm soát.** Những công việc đó nên nằm trong công cụ Editor riêng có thể chạy rõ ràng và kiểm thử.

## 6. Tách state thuần C# khỏi MonoBehaviour

### 6.1. `HealthState`: logic không phụ thuộc GameObject

Tạo `HealthState.cs`:

```csharp
using System;

public sealed class HealthState
{
    public int Max { get; private set; }
    public int Current { get; private set; }
    public bool IsAlive => Current > 0;

    public HealthState(int max)
    {
        if (max < 1)
            throw new ArgumentOutOfRangeException(nameof(max));

        Max = max;
        Current = max;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || !IsAlive) return;

        Current = Math.Max(0, Current - amount);
    }
}
```

Lớp này chỉ dùng `System` và dữ liệu số. Nó có thể kiểm thử độc lập không cần scene hoặc prefab. Hai enemy cùng definition vẫn tạo **hai đối tượng `HealthState` riêng**, nên sát thương của một enemy không tự trừ máu enemy còn lại.

### 6.2. `EnemyUnit`: lớp kết nối cấu hình với Unity

Tạo `EnemyUnit.cs`:

```csharp
using UnityEngine;

public sealed class EnemyUnit : MonoBehaviour
{
    [SerializeField] private EnemyDefinition definition;
    [SerializeField] private AudioSource voiceSource;

    private HealthState health;
    private Transform target;

    public EnemyDefinition Definition => definition;
    public int CurrentHealth => health != null ? health.Current : 0;

    public void Initialize(Transform followTarget)
    {
        if (definition == null)
        {
            Debug.LogError("EnemyDefinition is missing.", this);
            enabled = false;
            return;
        }

        target = followTarget;
        health = new HealthState(definition.MaxHealth);

        if (voiceSource != null && definition.SpottedClip != null)
            voiceSource.PlayOneShot(definition.SpottedClip);
    }

    private void Update()
    {
        if (health == null || !health.IsAlive ||
            definition == null || target == null)
            return;

        // Ví dụ đơn giản: di chuyển trên mặt phẳng XZ.
        Vector3 destination = new Vector3(
            target.position.x,
            transform.position.y,
            target.position.z);

        transform.position = Vector3.MoveTowards(
            transform.position,
            destination,
            definition.MoveSpeed * Time.deltaTime);
    }

    public void TakeDamage(int amount)
    {
        if (health == null || !health.IsAlive) return;

        health.TakeDamage(amount);

        if (!health.IsAlive)
            Destroy(gameObject);
    }
}
```

**Các điểm quan trọng:**

1. `definition` là reference tới asset cấu hình. `health` là state C# **mới cho instance**; không ghi ngược damage vào `EnemyDefinition.maxHealth`.
2. Trong ví dụ, `Initialize` được gọi bởi spawner ngay sau `Instantiate`. Unity có thể đã gọi `Awake/OnEnable` của prefab active trước `Initialize`; vì vậy chúng ta **không đặt logic cần config đã khởi tạo trong `OnEnable`**.
3. `Update` di chuyển vị trí trực tiếp để bài dễ hiểu. Với enemy dùng **Rigidbody động, NavMeshAgent hoặc hệ vật lý thực**, phải chuyển sang cơ chế điều khiển phù hợp thay vì kết hợp tùy tiện `transform.position` và mô phỏng vật lý.
4. `PlayOneShot` minh họa tích hợp âm thanh dựa trên data; cần `AudioSource` được gán trong prefab, âm lượng và chính sách phát hợp lý. Khi nhiều enemy spawn liên tục, cần đo giới hạn voice/audio và có thể dùng audio manager/pooling.
5. `Destroy` được dùng cho bản học tập. Một game có nhiều spawn/die mỗi giây có thể dùng object pool, nhưng phải gọi lại `Initialize` hoặc phương thức reset riêng **mỗi lượt mượn**, không dựa vào việc `Start` tự chạy lại.

Nếu cần hiển thị thanh máu, UI nên đọc trạng thái của `EnemyUnit` hoặc nhận event khi state đổi; không cần gán một biến máu riêng thứ ba không có quy tắc đồng bộ.

## 7. Khai báo đội hình bằng `WaveDefinition` thay vì hard-code

Tạo `WaveDefinition.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(
    fileName = "WaveDefinition",
    menuName = "GAME_UNITY/Wave Definition")]
public sealed class WaveDefinition : ScriptableObject
{
    [Serializable]
    public sealed class Entry
    {
        [SerializeField] private EnemyUnit enemyPrefab;
        [SerializeField, Min(1)] private int count = 1;
        [SerializeField, Min(0f)] private float intervalSeconds = 0.5f;

        public EnemyUnit EnemyPrefab => enemyPrefab;
        public int Count => count;
        public float IntervalSeconds => intervalSeconds;
    }

    [SerializeField] private List<Entry> entries = new List<Entry>();

    public IReadOnlyList<Entry> Entries => entries;
}
```

Mỗi entry là một nhóm kẻ địch. Unity có thể serialize `List<Entry>` vì `Entry` có `[Serializable]` và chứa những field được hỗ trợ. `IReadOnlyList<Entry>` cho mã đọc qua API không cho phép thêm/xóa bằng interface này; **nó không biến danh sách và các đối tượng Entry thành immutable tuyệt đối**. Không sửa nội dung asset đó trong trận như cách ghi runtime state.

Tạo `Wave01.asset` chứa:

| Entry | `enemyPrefab` | `count` | `intervalSeconds` |
| --- | --- | ---: | ---: |
| 1 | `EnemyFast.prefab` | 3 | 0,5 |
| 2 | `EnemyTank.prefab` | 1 | 0 |

Theo quy ước của spawner ở mục 8, entry 1 sinh 3 Fast, cách nhau **0,5 giây giữa các lần sinh cùng entry**; entry 2 sinh 1 Tank ngay sau khi hoàn thành vòng sinh Fast (không có khoảng nghỉ bổ sung giữa các entry). Tổng cộng **4 enemy instance** nếu mọi reference hợp lệ.

**Tại sao reference prefab thay vì chỉ lưu chuỗi ID?** Khi nội dung được authoring trực tiếp trong Editor, kéo `EnemyFast.prefab` vào entry giúp Unity kiểm tra kiểu đối tượng và liên kết asset. Nếu nội dung lấy từ server dưới dạng ID, bạn cần một **catalog/registry** có quy tắc ánh xạ ID thành prefab và xử lý các ID không tồn tại; đó là một tầng hệ thống khác.

## 8. `WaveSpawner`: thi hành nội dung đã khai báo

Tạo `WaveSpawner.cs`:

```csharp
using System.Collections;
using UnityEngine;

public sealed class WaveSpawner : MonoBehaviour
{
    [SerializeField] private WaveDefinition wave;
    [SerializeField] private Transform[] spawnPoints;
    [SerializeField] private Transform target;

    private Coroutine running;

    public void StartWave()
    {
        if (running != null) return;

        if (wave == null || target == null ||
            spawnPoints == null || spawnPoints.Length == 0)
        {
            Debug.LogError("WaveSpawner references are incomplete.", this);
            return;
        }

        for (int i = 0; i < spawnPoints.Length; i++)
        {
            if (spawnPoints[i] == null)
            {
                Debug.LogError("A spawn point is missing.", this);
                return;
            }
        }

        running = StartCoroutine(SpawnRoutine());
    }

    private IEnumerator SpawnRoutine()
    {
        int spawnIndex = 0;

        foreach (WaveDefinition.Entry entry in wave.Entries)
        {
            if (entry == null || entry.EnemyPrefab == null ||
                entry.Count < 1 || entry.IntervalSeconds < 0f)
            {
                Debug.LogWarning("Skipped an invalid wave entry.", this);
                continue;
            }

            for (int i = 0; i < entry.Count; i++)
            {
                Transform point =
                    spawnPoints[spawnIndex % spawnPoints.Length];

                spawnIndex++;

                EnemyUnit enemy = Instantiate(
                    entry.EnemyPrefab, point.position, point.rotation);

                enemy.Initialize(target);

                if (i + 1 < entry.Count &&
                    entry.IntervalSeconds > 0f)
                {
                    yield return new WaitForSeconds(
                        entry.IntervalSeconds);
                }
            }
        }

        // Bảo đảm coroutine có điểm yield kể cả wave rỗng.
        yield return null;
        running = null;
    }

    private void OnDisable()
    {
        if (running != null)
        {
            StopCoroutine(running);
            running = null;
        }
    }
}
```

**Phân tích quy trình:**

- `WaveSpawner` **không biết** `EnemyFast` có bao nhiêu máu, tên ID là gì hay dùng âm thanh nào. Những dữ liệu đó nằm ở `EnemyDefinition` được gán trên enemy prefab.
- `spawnPoints` là các `Transform` thuộc scene, mô tả vị trí; `target` thường là player trong scene. Chúng là **tham chiếu runtime/scene**, không phải dữ liệu bắt buộc lưu trong `WaveDefinition.asset`.
- Mỗi lần gọi `Instantiate` tạo một `EnemyUnit` runtime mới; sau đó `Initialize` tạo `HealthState` riêng.
- `running` chặn yêu cầu bắt đầu một wave thứ hai khi wave đầu chưa chạy xong. `OnDisable` dừng coroutine thuộc spawner; nếu dỡ scene, đối tượng quản lý cũng bị dỡ.
- Code **bỏ qua** entry thiếu reference và ghi warning để bài tập vẫn chạy. Trong production, một bước validation trước build nên xem entry bị lỗi là **lỗi nội dung cần sửa**, không chỉ cho phép phát hành với wave thiếu enemy.
- `WaitForSeconds` dùng thời gian theo `Time.timeScale`; nếu game tạm dừng bằng `timeScale = 0`, tiến độ spawn có thể dừng theo. Nếu muốn giao diện/thời gian thực không bị pause, cần chiến lược thời gian khác.
- Trường hợp nhiều loại quái và hàng nghìn spawn, cần xét object pooling, chi phí `Instantiate/Destroy` và phân bổ bộ nhớ do coroutine/`WaitForSeconds`. Ví dụ này ưu tiên minh bạch kiến trúc.

Cần lưu ý: một **wave mới không tự bắt đầu sau khi đối tượng cuối cùng đã chết**, vì coroutine ở đây chỉ quản lý *lúc tạo ra enemy*, không theo dõi *lúc tất cả enemy đã bị tiêu diệt*. Nếu game yêu cầu điều kiện thắng/thua hoặc chuyển wave, nên có bộ đếm sống/event riêng thuộc hệ gameplay.

## 9. Thao tác dựng ví dụ trong Unity Editor

### A. Chuẩn bị asset và prefab

1. Tạo các script `EnemyDefinition`, `HealthState`, `EnemyUnit`, `WaveDefinition` và `WaveSpawner` trong dự án. Đợi Console hết lỗi biên dịch.
2. Từ menu tạo hai asset `EnemyFast.asset`, `EnemyTank.asset`. Gán ID và chỉ số như bảng ở mục 5.
3. Tạo prefab `EnemyBase.prefab` hoặc hai prefab kẻ địch riêng có root, renderer và collider phù hợp. Gắn `EnemyUnit` lên root. Gán `EnemyDefinition` phù hợp vào field `definition`.
4. Nếu dùng prefab variant, tạo `EnemyFast.prefab` và `EnemyTank.prefab` từ cùng base, nhưng mỗi variant gán **definition khác nhau**. Giữ cấu trúc dùng chung ở prefab base; giá trị cấu hình của variant nằm trong asset `EnemyDefinition`.
5. Nếu cần âm thanh khi xuất hiện, thêm `AudioSource` vào prefab và gán vào `voiceSource`; gán `AudioClip` trong definition. Để trống clip/audio source cũng hợp lệ với ví dụ.
6. Tạo `Wave01.asset` và điền 2 entry như bảng ở mục 7.

### B. Tạo scene thử

Trong scene `DataDrivenArena`:

1. Tạo GameObject `WaveController`, gắn `WaveSpawner` và kéo `Wave01.asset` vào field `wave`.
2. Tạo hai Empty GameObject `SpawnLeft` và `SpawnRight` làm spawn points; đặt chúng cách player hợp lý trên sàn.
3. Tạo GameObject `PlayerTarget` đặt giữa arena. Trong bài này nó chỉ là điểm đích cho các enemy, chưa cần có hệ điều khiển nhân vật.
4. Gán mảng `spawnPoints` gồm `SpawnLeft`, `SpawnRight`; gán `PlayerTarget` vào `target`.
5. Tạo UI Button hoặc một đường gọi gameplay gọi `WaveSpawner.StartWave()`. Lưu scene và chạy Play Mode.

### C. Kết quả quan sát

Theo cấu hình mẫu:

- Mỗi enemy Fast được khởi tạo với **60 máu**, tốc độ **6 đơn vị/giây**.
- Enemy Tank được khởi tạo với **220 máu**, tốc độ **1,5 đơn vị/giây**.
- Wave sinh tổng cộng **3 Fast + 1 Tank = 4 đối tượng**.
- Việc đổi `EnemyFast.asset.maxHealth` thành 80 trước lượt test sau làm các Fast **mới sinh** từ prefab đó có 80 máu. Enemy Tank không tự đổi vì tham chiếu asset khác.
- Nếu một Fast bị trừ 20 máu, state instance của nó còn **40/60** (trước khi đổi config), trong khi Fast còn lại vẫn 60/60.
- Nếu thay `Wave01` bằng một asset Wave02 có danh sách khác, spawner dùng cùng mã C# nhưng sinh đội hình mới theo dữ liệu.

Bài thử sử dụng `Vector3.MoveTowards` đơn giản. Hãy đảm bảo enemy không có Rigidbody động xung đột với cách di chuyển Transform này; khi cần gameplay vật lý thực sự, thiết kế hệ chuyển động riêng dựa vào Rigidbody hoặc NavMesh.

### D. Phân biệt thay đổi config khi runtime và sau khi Stop

Khi đang Play, **không sửa field của `EnemyDefinition` nhằm mục đích trừ máu một instance**. Nếu bạn thử chỉnh giá trị asset trong Inspector lúc Play để quan sát, cần hiểu đó là cấu hình dùng chung và các thay đổi có thể mang hành vi đặc biệt trong Editor, thậm chí được lưu lại tùy loại asset/quy trình. Dùng bản sao asset hoặc ghi chú thay đổi để tránh đưa nhầm dữ liệu thử vào version control.

**Quy tắc:** gameplay chỉ thay `HealthState`, còn designer cập nhật `EnemyDefinition` có chủ đích giữa các lần thử hoặc qua công cụ quản lý dữ liệu riêng.

## 10. Đảm bảo cấu hình hợp lệ: không biến lỗi nội dung thành crash

Một kiến trúc data-driven chuyển nhiều thay đổi từ code sang asset. Điều đó tạo ra rủi ro mới: **data sai** có thể khiến code đúng vẫn hoạt động sai.

### Các ràng buộc nên xác thực

| Field / quan hệ | Bất biến cần có | Hậu quả nếu vi phạm |
| --- | --- | --- |
| `EnemyDefinition.stableId` | Không rỗng và **duy nhất** theo hệ nội dung | Mapping nhầm loại enemy hoặc save không tìm được định nghĩa |
| `maxHealth` | Lớn hơn hoặc bằng 1 | Enemy chết ngay hoặc health không hợp lệ |
| `moveSpeed` | Không âm, không có NaN/Infinity nếu dữ liệu từ ngoài | Di chuyển không đúng hoặc không xác định |
| `WaveDefinition.Entry.enemyPrefab` | Có reference và prefab gắn `EnemyUnit` | Bỏ sót spawn hoặc lỗi null |
| `Entry.count` | Ít nhất 1 và không vượt mức thiết kế | Wave rỗng hoặc quá tải CPU/bộ nhớ |
| `intervalSeconds` | Không âm, hợp giới hạn nội dung | Spawn dồn bất thường hoặc không đúng gameplay |
| `WaveSpawner.spawnPoints` | Có ít nhất một point hợp lệ | Không có nơi tạo enemy |
| `WaveSpawner.target` | Reference tới đối tượng đúng scene | Enemy không có điểm đích |
| Prefab và definition | Đúng cặp asset và vai trò | Fast có thể vô tình dùng stats của Tank |
| Asset âm thanh/renderer/collider | Có component/resource theo nhu cầu | Mất hiệu ứng hoặc lỗi runtime |

`OnValidate` và `[Min]` giúp sửa một số giá trị trong Editor, **không tự kiểm tra toàn bộ project**. Đặc biệt cần quy trình editor validation quét đúng tập asset và báo các lỗi có thể sửa trước build. Nếu có dữ liệu từ JSON, server hoặc Addressables, hãy validate dữ liệu đó **sau khi load**, không mặc định nó đáng tin vì tên field đúng.

### Phân biệt lỗi nghiêm trọng và lỗi có thể phục hồi

- **Lỗi phải chặn phát hành:** missing prefab cho một wave bắt buộc, stable ID trùng, config phải có mà thiếu, asset reference bị đứt.
- **Lỗi có thể cảnh báo:** hiệu ứng âm thanh không bắt buộc chưa được gán, một cấp độ không dùng trường tùy chọn.
- **Tình huống runtime có thể xử lý:** target đã chết, scene bị dỡ, người chơi pause, gói nội dung tải thất bại hoặc timeout.

Không nên giải quyết mọi lỗi bằng `try/catch` rồi im lặng dùng giá trị mặc định. Mặc định chỉ an toàn khi **được thiết kế trước** và không che giấu lỗi nội dung gây mất tiến trình hoặc sai gameplay.

### Quản lý đơn vị và ý nghĩa field

Dữ liệu `moveSpeed = 6` không có nhiều ý nghĩa nếu không quy ước đơn vị. Trong ví dụ `EnemyUnit`, tốc độ là **Unity world units/giây**, chỉ áp dụng trên mặt phẳng XZ. `intervalSeconds` là giây theo `Time.timeScale`. Đơn vị nên được ghi trong tên field, tooltip hoặc tài liệu nội dung để designer không nhập nhầm tốc độ/giây với tốc độ/frame.

## 11. Kiểm thử kiến trúc bằng nhiều lớp

### 11.1. Kiểm thử logic thuần C#

Vì `HealthState` không phụ thuộc Unity scene, bạn có thể viết unit test kiểm tra:

| Dữ liệu đầu vào | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| `max=60` | Khởi tạo | `Current=60`, `IsAlive=true` |
| `Current=60` | `TakeDamage(20)` | `Current=40` |
| `Current=40` | `TakeDamage(100)` | `Current=0`, `IsAlive=false` |
| `Current=0` | `TakeDamage(10)` | Vẫn 0, không âm |
| `Current=60` | `TakeDamage(-5)` | Vẫn 60, input không hợp lệ bị bỏ qua |
| `max=0` | Khởi tạo | Báo `ArgumentOutOfRangeException` |

Với Unity Test Framework hoặc thư viện test được project hỗ trợ, các case trên có thể chạy như **Edit Mode tests** đối với mã thuần C#. Không cần vào Level01 để chứng minh quy tắc trừ máu.

### 11.2. Kiểm thử kết nối asset và MonoBehaviour

Trong **Play Mode test** hoặc scene thực hành:

1. Spawn `EnemyFast.prefab` đã gán `EnemyFast.asset`.
2. Xác nhận `EnemyUnit.Definition.StableId` đúng và `CurrentHealth=60`.
3. Spawn thêm một Fast, gây damage lên Fast A; xác nhận Fast B không đổi máu.
4. Spawn Tank và xác nhận chỉ số theo `EnemyTank.asset`.
5. Thay asset Wave01, không sửa code; xác nhận đội hình sinh đúng dữ liệu mới.
6. Chuyển/tải lại scene; kiểm tra spawner không giữ reference `Transform` thuộc scene đã bị dỡ.
7. Nếu dùng pooling, xác nhận mỗi lượt mượn reset `HealthState` trước khi enemy hoạt động; không chỉ rely vào `Start`.

### 11.3. Kiểm thử trên thiết bị đích

Editor cho thấy cấu trúc và phần lớn hành vi, nhưng player build mới kiểm tra được:

- Prefab, ScriptableObject, AudioClip và texture được đóng gói hoặc tải theo đúng cấu hình.
- Dữ liệu và dependency của asset được xử lý đúng trên Android/iOS/Windows/WebGL hoặc target dự án.
- Tốc độ spawn thực tế, số GameObject/`MonoBehaviour.Update`, chi phí animation, vật lý và âm thanh.
- Ảnh hưởng của IL2CPP, code stripping hoặc asset loading khi code và nội dung dùng hệ thống mở rộng.
- Bộ nhớ và frame time sau nhiều lượt spawn, dỡ scene và tải lại.

Nếu một asset `WaveDefinition` chỉ được tham chiếu bằng địa chỉ tải động, cần kiểm tra cách đưa nó vào build/Addressables/Resources phù hợp. Không tự cho rằng file bất kỳ trong Project luôn có sẵn dưới cùng đường dẫn trong player.

### Ma trận kiểm chứng cấu hình

| Mã | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| DA-01 | Hai prefab trỏ hai definitions khác nhau | Cùng `EnemyUnit` script, khác chỉ số |
| DA-02 | Hai instance từ cùng Fast definition | Có state máu độc lập |
| DA-03 | Wave01: 3 Fast + 1 Tank | Tổng cộng 4 lần Instantiate |
| DA-04 | Fast nhận 20 damage | Fast đó còn 40 máu; Tank và Fast khác không đổi |
| DA-05 | Đổi Fast maxHealth từ 60 sang 80 trước lượt spawn mới | Enemy sinh mới có 80 máu |
| DA-06 | Không gán definition cho prefab | Log lỗi rõ ràng, không chạy logic phụ thuộc config |
| DA-07 | Entry trong Wave bị thiếu prefab | Báo warning ở ví dụ; build validation phải đánh lỗi |
| DA-08 | Gọi StartWave liên tục khi còn coroutine | Không tạo hai wave trùng từ cùng spawner |
| DA-09 | Tắt GameObject chứa spawner khi đang spawn | Coroutine dừng và trạng thái running được dọn |
| DA-10 | Scene được tải lại | Tham chiếu target/spawnPoints được gán đúng theo scene mới |
| DA-11 | Player build thực tế | Nội dung, âm thanh và tốc độ spawn đúng thiết kế |

## 12. Hiệu năng và quản lý tài nguyên

Data-driven design **không tự làm game chạy nhanh hơn**. Nó cải thiện cách quản lý nội dung và giảm mã lặp; hiệu năng còn phụ thuộc vào số lượng GameObject, hệ thống vật lý, render, âm thanh và tải tài nguyên.

### Chi phí của mẫu ví dụ

- **ScriptableObject definitions** cho phép nhiều enemy đọc chung cùng asset cấu hình; không cần tạo một bản dữ liệu định nghĩa riêng mỗi spawn.
- **Mỗi `EnemyUnit`** vẫn có Transform, MonoBehaviour và state riêng. Nếu cùng 200 enemy active, mỗi instance có thể chạy `Update` mỗi frame.
- **`Instantiate/Destroy`** hàng loạt có thể gây spike và allocation; pooling phù hợp khi enemy ngắn hạn xuất hiện thường xuyên.
- **`AudioSource.PlayOneShot`** cho hàng trăm enemy spawn cùng lúc dễ tạo quá nhiều tiếng phát; cần giới hạn voice hoặc audio manager.
- **Prefab/mesh/material** có thể tái sử dụng dữ liệu asset, nhưng việc tồn tại nhiều renderer/collider vẫn có chi phí riêng.
- **Tải dữ liệu từ Addressables/AssetBundle** cho phép tải theo nhu cầu, nhưng đòi hỏi quy ước giữ/release các handle và asset tham chiếu.
- **Đọc JSON liên tục mỗi frame** hoặc tìm asset bằng tên trong `Update` thường không hợp lý; nên tải/parse/validate một lần tại thời điểm phù hợp và cache kết quả.

### Đo trước khi tối ưu

Tạo hai kịch bản có nội dung tương đương: 10 enemy và 200 enemy. Dùng **Unity Profiler**, nếu cần **Frame Debugger**, và thử trên target thực. Theo dõi CPU time, số frame spike, GC allocations, số instance, hoạt động physics, memory và mức sử dụng âm thanh.

Nếu chi phí chính là `EnemyUnit.Update`, chỉ đổi dữ liệu sang ScriptableObject không giải quyết vấn đề. Có thể xem xét khoảng cập nhật AI, điều khiển tập trung, pooling, thuật toán tìm mục tiêu hoặc giải pháp data-oriented phù hợp mức độ dự án. **Không chuyển sang ECS chỉ vì thấy chữ “data”.**

## 13. Quản lý thay đổi cấu hình qua phiên bản và phát hành

Dữ liệu cấu hình là một phần của **hợp đồng phần mềm**, nên cũng cần quy trình thay đổi như code.

### Thay đổi nhỏ và thay đổi phá vỡ tương thích

| Kiểu thay đổi | Ví dụ | Biện pháp |
| --- | --- | --- |
| Cân bằng giá trị | Fast từ 60 lên 80 máu | Kiểm tra gameplay, QA và lưu thay đổi trên asset |
| Thêm field tùy chọn | `armor = 0` | Định nghĩa default, validate và test trên asset cũ |
| Đổi tên serialized field | `moveSpeed` thành `runSpeed` | Dùng cơ chế tương thích của Unity như `FormerlySerializedAs` khi phù hợp |
| Đổi kiểu dữ liệu | `int damage` thành cấu trúc damage nhiều loại | Thiết kế migration, không giả định Unity tự chuyển mọi dữ liệu |
| Đổi stable ID | `enemy.fast` thành `enemy.runner` | Migration mapping cho save/catalog, hoặc giữ ID cũ |
| Xóa prefab/AudioClip | Wave vẫn tham chiếu prefab đã xóa | Chạy validation tìm broken references trước build |
| Tải cấu hình từ server | Thêm phiên bản cấu hình không tương thích client cũ | Schema version, giới hạn trường và fallback được định nghĩa |

**Điểm cần phân biệt:** `ScriptableObject` chứa **authoring data**, còn dữ liệu tiến trình người chơi là **save data**. Nếu muốn giữ HP đang còn 35 khi đóng ứng dụng, hãy lưu vào DTO có ID enemy/đối tượng phù hợp và state runtime, không sửa asset `EnemyFast.asset` từ 60 thành 35.

Với live-ops hoặc remote config, dữ liệu từ network cần được **xác thực, giới hạn và versioned**. Người chơi có thể offline; nên có cấu hình fallback đã đóng gói. Những quyết định ảnh hưởng quyền lợi hoặc an toàn của người chơi không nên đặt toàn bộ niềm tin vào dữ liệu do client tự báo mà không kiểm tra phía server.

### Làm việc nhóm và version control

- Đưa prefab, scene, ScriptableObject assets và các file `.meta` tương ứng vào version control.
- Tách **asset dùng chung** khỏi **override cục bộ ở scene/prefab variant** để tránh thay đổi ngoài ý muốn.
- Khi merge, kiểm tra reference, value và conflict trong Inspector; file serialized hợp lệ về mặt YAML không luôn đồng nghĩa nội dung đúng.
- Trước release, ghi rõ thay đổi data ảnh hưởng level nào, enemy nào và cần chạy lại test nào.

## 14. Sai lầm thường gặp và cách tránh

| Hiện tượng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Trừ máu một enemy làm mọi enemy yếu đi | Ghi giá trị runtime vào `EnemyDefinition` dùng chung | Giữ `HealthState` riêng cho mỗi instance |
| Tạo thêm 10 enemy type thì thêm 10 nhánh `if/else` | Kiểu enemy hard-code trong logic spawn | Chuyển sang `WaveDefinition` và reference prefab/definition |
| Nhiều ScriptableObject nhưng không biết asset nào đang dùng | Thiếu quy tắc tên, ID và ownership | Dùng stable ID, tổ chức asset rõ ràng, validation/catalog |
| Mọi scene đều chứa bản copy của cùng cấu hình | Không có nguồn dùng chung hoặc prefab override khó theo dõi | Dùng ScriptableObject cho dữ liệu dùng chung; giữ override có chủ đích |
| Play Mode sửa asset xong giá trị thay đổi khó giải thích | Cấu hình bị mutate trong runtime hoặc Editor | Expose API chỉ đọc, ghi state riêng, xem diff asset trước commit |
| Thiếu prefab trong Wave khiến game không có enemy | Chưa validate data trước build | Dùng kiểm tra asset reference và fail validation khi bắt buộc |
| Enemy prefab thiếu `EnemyDefinition` | Component chưa gán dữ liệu | Log rõ trong `Initialize`, kiểm tra Prefab Mode trước khi publish |
| Spawner mất target sau chuyển scene | Giữ reference tới GameObject đã bị dỡ | Quản lý scene lifecycle, gán lại target khi vào scene mới |
| Có 500 enemy và FPS thấp | Nhiều Update, Instantiate, renderer, physics | Profile, pooling, giảm đối tượng hoạt động và tối ưu đúng bottleneck |
| Data đổi tên field khiến prefab mất cấu hình | Thay đổi schema không có migration | Dùng tương thích serialization và test asset cũ |
| Save game ghi ID theo tên hiển thị rồi lỗi khi đổi ngôn ngữ | Dùng display name làm định danh | Dùng stable ID và mapping rõ ràng |

## 15. Bài tập thực hành tổng hợp

**Đề bài:** xây dựng một arena nhỏ bằng Unity với **hai enemy definitions, hai prefab, một wave asset và một WaveSpawner**. Dùng đúng code ở các mục trước, không thêm loại enemy khác trước khi kiểm chứng.

Dữ liệu đầu vào:

| Nội dung | Giá trị |
| --- | --- |
| `EnemyFast.asset` | `stableId = enemy.fast`, `maxHealth = 60`, `moveSpeed = 6` |
| `EnemyTank.asset` | `stableId = enemy.tank`, `maxHealth = 220`, `moveSpeed = 1.5` |
| `Wave01.entry[0]` | Fast prefab, `count = 3`, `intervalSeconds = 0.5` |
| `Wave01.entry[1]` | Tank prefab, `count = 1`, `intervalSeconds = 0` |
| `SpawnLeft` | world Position `(-4, 0, 0)` |
| `SpawnRight` | world Position `(4, 0, 0)` |
| `PlayerTarget` | world Position `(0, 0, 0)` |
| Di chuyển | Mặt phẳng XZ, tốc độ là world units/giây |

### Yêu cầu

1. Tạo `EnemyFast.asset` và `EnemyTank.asset`, đặt đầy đủ các chỉ số, ID duy nhất.
2. Tạo hoặc sử dụng chung một prefab base có `EnemyUnit`; tạo hai prefab/variant gán mỗi definition khác nhau.
3. Tạo `Wave01.asset` với đúng hai entry.
4. Tạo scene `DataDrivenArena`, hai spawn points và player target theo bảng.
5. Chạy một wave. Dùng Hierarchy, Console và một giao diện debug đơn giản để xác nhận **3 Fast và 1 Tank** đã được tạo.
6. Gọi `TakeDamage(20)` lên Fast A, quan sát máu của nó so với Fast B. Không chỉnh sửa asset.
7. Dừng Play, đổi cấu hình `EnemyFast.maxHealth` từ **60 lên 80**, chạy lại wave. Quan sát trạng thái khởi tạo của những instance mới.
8. Thử xóa reference `EnemyTank.prefab` ở entry 2; xác nhận warning từ ví dụ và nêu vì sao bước kiểm tra nội dung trước build nên chặn lỗi này.
9. Nếu có player build, chạy cùng kịch bản trên thiết bị đích và đo tốc độ spawn, lỗi Console/player log, spike CPU.

### Câu hỏi tự đối chiếu

**1. Trước khi chỉnh asset, tổng số enemy spawn là bao nhiêu?**

`3 Fast + 1 Tank = 4`, nếu scene và các reference đều hợp lệ. Ba Fast xuất hiện tuần tự với khoảng cách 0,5 giây giữa chúng; Tank xuất hiện khi vòng Fast kết thúc theo quy tắc hiện tại.

**2. Một Fast bị trừ 20 máu thì Fast khác có giảm máu không?**

Không. Fast A từ `60` còn `40`; Fast B vẫn `60`. Chúng dùng chung `EnemyDefinition` nhưng mỗi instance có `HealthState` riêng.

**3. Sau khi đổi `EnemyFast.asset.maxHealth` từ 60 thành 80, những Fast mới spawn có bao nhiêu máu?**

Mỗi Fast mới được `Initialize` sẽ có `80` máu. Tank vẫn `220` nếu asset của Tank không thay đổi. Những state đã được tạo từ trước **không tự thay đổi** chỉ vì definition đổi.

**4. Vì sao `WaveSpawner` không cần `if (Fast) ... else if (Tank)`?**

Vì WaveDefinition đã chứa prefab và số lượng. Spawner thực hiện cùng một thao tác với mọi entry; mỗi EnemyUnit đọc cấu hình của riêng prefab được tạo.

**5. Nếu chuyển scene thì có thể giữ `target` cũ không?**

Không nên mặc định. `target` là Transform thuộc scene; khi scene bị dỡ, object có thể bị hủy. Spawner/manager phải lấy lại target khi scene mới sẵn sàng hoặc bảo đảm reference thuộc hệ persistent có quy ước rõ ràng.

**6. Tại sao ScriptableObject không thay thế file save game?**

Vì nó là **asset cấu hình của nội dung**, còn save lưu trạng thái chơi của người dùng. Runtime không nên ghi kết quả chơi ngược vào asset authoring; cần DTO và cơ chế lưu phù hợp nền tảng.

**7. Nếu game có 200 enemy và bị chậm, chuyển hết chỉ số sang ScriptableObject đã đủ chưa?**

Chưa. Dữ liệu dùng chung giúp quản lý, nhưng mỗi GameObject/MonoBehaviour/Collider/Renderer vẫn tiêu tốn tài nguyên. Phải đo CPU, GC, physics, rendering, âm thanh và xem xét pooling hoặc tổ chức cập nhật hợp lý.

## 16. Ghi nhớ

Một hệ thống Unity dựa trên dữ liệu tốt có **ranh giới rõ giữa định nghĩa, hành vi, trạng thái và lưu trữ**:

- **Definition asset:** mô tả thông số và nội dung mặc định có thể tái sử dụng.
- **Prefab/variant:** mô tả cấu trúc GameObject, component và cách ghép asset.
- **MonoBehaviour:** kết nối dữ liệu với vòng đời scene, Transform, vật lý, âm thanh và gameplay.
- **State C#:** lưu giá trị riêng của từng instance khi trò chơi đang chạy.
- **Save DTO / content pipeline:** giữ dữ liệu bền vững và hỗ trợ version/migration.
- **Validation + tests + profiling:** bảo đảm cấu hình hợp lệ, hành vi đúng và hiệu năng đáp ứng trên thiết bị đích.

Câu hỏi định hướng trước mỗi thay đổi là: **“Tôi đang sửa quy tắc chung của loại đối tượng, trạng thái của một instance, hay dữ liệu cần giữ qua nhiều phiên chơi?”** Trả lời chính xác câu hỏi này giúp module **GAME_UNITY** mở rộng hệ scene, prefab và gameplay mà không biến script thành danh sách điều kiện hard-code khó kiểm soát.
