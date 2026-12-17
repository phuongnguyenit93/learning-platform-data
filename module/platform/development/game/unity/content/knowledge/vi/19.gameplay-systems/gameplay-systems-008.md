# Quản lý cân bằng và tham số để thử nghiệm nhanh trong Unity

> **Chương:** Hệ thống gameplay  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: quản lý scene, GameObject và prefab; viết hành vi bằng C# và `MonoBehaviour`; kết hợp vật lý, animation, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tách **tham số thiết kế** (cân bằng gameplay) khỏi mã xử lý để thay đổi nhanh mà không phải sửa nhiều script.
2. Chọn mô hình dữ liệu hợp lý cho **giá trị gốc, độ khó, biến thể thử nghiệm và trạng thái runtime**.
3. Dùng `ScriptableObject` làm nguồn cấu hình, nhưng **không ghi trực tiếp vào asset dùng chung** khi cần thử một biến thể trong Play Mode.
4. Tính và diễn giải **DPS**, số đòn hạ mục tiêu và **time-to-kill (TTK)** với các giả định rõ ràng.
5. Thiết kế quy trình thử nghiệm có baseline, giả thuyết, chỉ một biến độc lập, phép đo và tiêu chí quyết định.
6. Gắn tham số với prefab/scene, kiểm tra dữ liệu sai, ghi lại phiên bản cấu hình và đo cả cân bằng lẫn frame time trên thiết bị mục tiêu.

## 1. Vì sao “chỉnh vài con số” có thể làm hỏng cả game?

Xét một game hành động 3D có ba loại enemy, hai loại vũ khí và ba mức độ khó. Ban đầu, lập trình viên viết:

```csharp
// Ví dụ KHÔNG nên giữ lâu dài:
if (enemyType == 1) health = 100;
if (enemyType == 2) health = 150;
if (difficulty == 2) health *= 1.35f;
if (weaponType == 3) damage = 24;
```

Khi designer muốn tăng sát thương vũ khí 10%, họ phải tìm từng hằng số, sửa code, Play lại và không rõ thay đổi có ảnh hưởng tới enemy được tạo từ prefab, enemy trong object pool hay bản build Android không. Những hệ thống khác còn có thể tự tính một công thức khác và tạo ra kết quả không nhất quán.

Một hướng tốt hơn là:

```text
Thiết kế (asset cấu hình)
    ├── Enemy / Weapon Balance Profiles
    ├── Difficulty Preset
    └── Test Variant (thay đổi tạm thời)
                       |
                       v
                 Balance Builder
                       |
                       v
          Immutable Runtime Snapshot
              /           |          \
          Combat      AI Movement    UI / HUD
              \           |          /
                       v
                Metrics / Trial Log
```

Thay vì “sửa đại một giá trị trong nhiều script”, hệ thống có **một nguồn giá trị gốc**, **một quy tắc kết hợp** và **một bản cấu hình được chốt cho từng lượt chơi/thử nghiệm**.

### 1.1. Ba mục tiêu thường mâu thuẫn

| Mục tiêu | Ý nghĩa | Rủi ro nếu chỉ tối ưu nó |
| --- | --- | --- |
| **Dễ thử nhanh** | Đổi giá trị và quan sát kết quả ngay. | Designer chỉnh asset dùng chung, không tái lập được bản cũ. |
| **Kết quả nhất quán** | Cùng một bản cấu hình dẫn tới cùng quy tắc gameplay. | Quá nhiều lớp override khó truy vết giá trị thực. |
| **An toàn khi phát hành** | Dữ liệu được kiểm tra, giới hạn và biết phiên bản. | Quy trình quá cứng khiến mỗi chỉnh sửa nhỏ tốn nhiều công. |

Thiết kế tốt cần đủ linh hoạt để thử, nhưng đủ ràng buộc để biết **đã thử phiên bản nào**, **đổi tham số gì**, **trong điều kiện nào** và **có thể quay lại baseline** hay không.

## 2. Phân loại tham số theo trách nhiệm

Không phải mọi con số trong gameplay đều là “balance data”. Một cách phân loại hữu ích:

| Nhóm | Ví dụ | Ai sở hữu? | Có nên thay khi đang chiến đấu? |
| --- | --- | --- | --- |
| **Thông số thiết kế gốc** | HP tối đa 100, sát thương 20, tốc độ 3,5 unit/s. | Asset cấu hình / thiết kế. | Thường **không**; tạo bản runtime mới. |
| **Độ khó/mode** | Nhân HP ×1,2, damage ×1,1. | Difficulty preset / GameMode. | Theo ranh giới trận hoặc cấp độ. |
| **Biến thể thử nghiệm** | Damage ×1,25 trong sandbox. | Trial/session controller. | Có thể, nếu quy tắc reset rõ. |
| **Buff/debuff có thời hạn** | Tốc độ ×1,5 trong 5 giây. | Effect/Status System. | Có, theo gameplay runtime. |
| **Trạng thái runtime** | CurrentHP = 37, cooldownLeft = 0,4 s. | Entity instance. | **Có**, thay liên tục. |
| **Giới hạn kỹ thuật** | Minimum attack interval = 0,05 s. | Validation/gameplay system. | Không nên bị một test variant vượt qua. |

**Ví dụ sai:** dùng cùng một biến `health` cho “HP tối đa gốc” và “HP hiện tại”. Sau khi enemy mất 20 HP, hệ thống chỉnh độ khó dựa trên `health` sẽ nhân nhầm giá trị đã mất máu.

**Quy tắc:** `MaxHealth` thuộc cấu hình hiệu lực; `CurrentHealth` thuộc instance nhân vật. Khi max HP thay đổi giữa trận, phải có luật rõ: giữ **tỷ lệ máu**, giữ **giá trị tuyệt đối**, hồi đầy hay **chỉ áp dụng cho lần spawn kế tiếp**.

## 3. Mô hình dữ liệu: profile, preset, snapshot

Ví dụ dưới đây dùng một archetype enemy `Guard`. Các trường của profile là **dữ liệu tác giả thiết kế**, không phải nơi lưu current HP hoặc cooldown.

### 3.1. Asset `CombatBalanceProfile`

Tạo file **`CombatBalanceProfile.cs`**:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "CombatBalanceProfile",
    menuName = "Game/Balance/Combat Profile")]
public sealed class CombatBalanceProfile : ScriptableObject
{
    [SerializeField]
    private string stableId = "enemy.guard";

    [SerializeField, Min(1f)]
    private float maxHealth = 100f;

    [SerializeField, Min(0.1f)]
    private float attackDamage = 20f;

    [SerializeField, Min(0.05f)]
    private float attackInterval = 0.8f;

    [SerializeField, Min(0f)]
    private float moveSpeed = 3.5f;

    public string StableId => stableId;
    public float MaxHealth => maxHealth;
    public float AttackDamage => attackDamage;
    public float AttackInterval => attackInterval;
    public float MoveSpeed => moveSpeed;

    private void OnValidate()
    {
        maxHealth = Mathf.Max(1f, maxHealth);
        attackDamage = Mathf.Max(0.1f, attackDamage);
        attackInterval = Mathf.Max(0.05f, attackInterval);
        moveSpeed = Mathf.Max(0f, moveSpeed);
    }
}
```

Tạo asset trong Project qua menu **Create > Game > Balance > Combat Profile**; ví dụ đặt tên `Guard_Balance.asset`. Có thể dùng cùng profile cho nhiều prefab Guard nếu chúng thật sự có cùng giá trị gốc.

**Chú ý:**

- `stableId` là chuỗi do dự án tự quản, ví dụ `enemy.guard`. Nó cần **duy nhất và ổn định** nếu dùng cho save data, thống kê, remote config hoặc báo cáo; Unity không tự kiểm tra uniqueness của trường tự tạo này.
- `[Min]` giúp Inspector không nhập giá trị nhỏ hơn giới hạn, nhưng **không thay thế validation ở runtime**, nhất là dữ liệu cũ, file ngoài hoặc cấu hình được tải qua mạng.
- `OnValidate` phục vụ luồng tác giả dữ liệu trong Editor; không nên dùng nó làm nơi thiết lập trạng thái gameplay, subscribe event hay chạy mô phỏng.
- `ScriptableObject` là **Unity asset có thể được nhiều object tham chiếu**. Thay giá trị asset khi Play trong Editor có thể ảnh hưởng các instance dùng chung và có nguy cơ giữ thay đổi ngoài ý định. Bài này chỉ đọc profile rồi tạo snapshot runtime.

### 3.2. Asset `DifficultyPreset`

Tạo file **`DifficultyPreset.cs`**:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "DifficultyPreset",
    menuName = "Game/Balance/Difficulty Preset")]
public sealed class DifficultyPreset : ScriptableObject
{
    [SerializeField]
    private string presetId = "normal";

    [SerializeField, Min(0.1f)]
    private float healthMultiplier = 1f;

    [SerializeField, Min(0.1f)]
    private float damageMultiplier = 1f;

    [SerializeField, Min(0.1f)]
    private float attackIntervalMultiplier = 1f;

    [SerializeField, Min(0.1f)]
    private float speedMultiplier = 1f;

    public string PresetId => presetId;
    public float HealthMultiplier => healthMultiplier;
    public float DamageMultiplier => damageMultiplier;
    public float AttackIntervalMultiplier =>
        attackIntervalMultiplier;
    public float SpeedMultiplier => speedMultiplier;

    private void OnValidate()
    {
        healthMultiplier = Mathf.Max(0.1f, healthMultiplier);
        damageMultiplier = Mathf.Max(0.1f, damageMultiplier);
        attackIntervalMultiplier = Mathf.Max(
            0.1f, attackIntervalMultiplier);
        speedMultiplier = Mathf.Max(0.1f, speedMultiplier);
    }
}
```

Tạo các asset như `Easy.asset`, `Normal.asset`, `Hard.asset`. Trong ví dụ:

| Preset | HP multiplier | Damage multiplier | Attack interval multiplier | Speed multiplier |
| --- | ---: | ---: | ---: | ---: |
| Easy | ×0,8 | ×0,8 | ×1,2 | ×0,9 |
| Normal | ×1,0 | ×1,0 | ×1,0 | ×1,0 |
| Hard | ×1,2 | ×1,1 | ×0,9 | ×1,05 |

Đây là **giá trị minh họa**, không phải đề xuất cân bằng cho mọi game. Vì `AttackInterval` là **thời gian giữa các đòn**, nhân hệ số **0,9 làm đánh thường xuyên hơn**; hệ số **1,2 làm đánh chậm hơn**. Đổi `attackInterval` thành “attack speed” có thể đảo chiều ý nghĩa, nên tên, đơn vị và công thức phải được ghi rõ.

### 3.3. Snapshot runtime: một lần kết hợp, nhiều hệ thống đọc

Tạo file **`BalanceStats.cs`**:

```csharp
using System;
using UnityEngine;

public readonly struct BalanceStats
{
    public float MaxHealth { get; }
    public float AttackDamage { get; }
    public float AttackInterval { get; }
    public float MoveSpeed { get; }

    public BalanceStats(
        float maxHealth,
        float attackDamage,
        float attackInterval,
        float moveSpeed)
    {
        MaxHealth = Mathf.Max(1f, maxHealth);
        AttackDamage = Mathf.Max(0.1f, attackDamage);
        AttackInterval = Mathf.Max(0.05f, attackInterval);
        MoveSpeed = Mathf.Max(0f, moveSpeed);
    }

    public static BalanceStats From(
        CombatBalanceProfile profile,
        DifficultyPreset preset)
    {
        if (profile == null)
            throw new ArgumentNullException(nameof(profile));
        if (preset == null)
            throw new ArgumentNullException(nameof(preset));

        return new BalanceStats(
            profile.MaxHealth * preset.HealthMultiplier,
            profile.AttackDamage * preset.DamageMultiplier,
            profile.AttackInterval *
                preset.AttackIntervalMultiplier,
            profile.MoveSpeed * preset.SpeedMultiplier);
    }

    // Áp variant lên baseline, KHÔNG ghi vào ScriptableObject.
    public BalanceStats WithMultipliers(
        float hpFactor,
        float damageFactor,
        float intervalFactor,
        float speedFactor)
    {
        return new BalanceStats(
            MaxHealth * Mathf.Clamp(hpFactor, 0.5f, 3f),
            AttackDamage * Mathf.Clamp(damageFactor, 0.5f, 3f),
            AttackInterval * Mathf.Clamp(intervalFactor, 0.5f, 2f),
            MoveSpeed * Mathf.Clamp(speedFactor, 0.5f, 2f));
    }
}
```

`BalanceStats` chứa các giá trị kiểu số nên bản sao của nó **không chia sẻ dữ liệu có thể bị sửa qua reference** với ScriptableObject. Với inventory/list/nested object phức tạp, chỉ chép một reference sẽ tạo **shallow copy**: cần giải pháp snapshot/deep copy hoặc immutable data thích hợp. `readonly struct` hữu ích cho bộ số liệu nhỏ, không phải lựa chọn bắt buộc cho mọi cấu hình lớn.

**Thứ tự kết hợp trong demo:** `profile gốc × difficulty preset → baseline snapshot × trial multipliers → active snapshot`. Không tự áp multiplier của difficulty thêm lần nữa trong controller khi đã có snapshot; nếu làm thế Hard HP ×1,2 hai lần trở thành ×1,44.

## 4. Runtime tuning không sửa asset dùng chung

Tạo file **`BalanceSession.cs`**. Component này điều phối một **phiên thử nghiệm**, lưu baseline và phiên bản snapshot đang áp dụng. Trong game thật có thể đặt nó ở một `CombatSandbox` hoặc scene thử nghiệm riêng; không cần tạo singleton toàn project nếu các mode hoặc trận có cân bằng khác nhau.

```csharp
using System;
using UnityEngine;

public sealed class BalanceSession : MonoBehaviour
{
    [SerializeField] private CombatBalanceProfile profile;
    [SerializeField] private DifficultyPreset difficulty;

    private BalanceStats baseline;
    private BalanceStats active;
    private bool initialized;

    public bool HasBalance => initialized;
    public BalanceStats Current => active;
    public int Revision { get; private set; }
    public string ProfileId =>
        profile != null ? profile.StableId : "missing";
    public string DifficultyId =>
        difficulty != null ? difficulty.PresetId : "missing";

    public event Action<BalanceStats> Changed;

    private void Awake()
    {
        if (profile == null || difficulty == null)
        {
            Debug.LogError(
                "Thiếu CombatBalanceProfile hoặc DifficultyPreset.",
                this);
            enabled = false;
            return;
        }

        baseline = BalanceStats.From(profile, difficulty);
        active = baseline;
        initialized = true;
        Revision = 1;
    }

    // Không cộng dồn trên active. Mỗi variant bắt đầu từ baseline.
    public void ApplyVariant(
        float hpFactor,
        float damageFactor,
        float intervalFactor,
        float speedFactor)
    {
        if (!initialized) return;

        active = baseline.WithMultipliers(
            hpFactor, damageFactor, intervalFactor, speedFactor);

        Revision++;
        Changed?.Invoke(active);
    }

    public void ResetToBaseline()
    {
        if (!initialized) return;

        active = baseline;
        Revision++;
        Changed?.Invoke(active);
    }

    [ContextMenu("Trial: Damage +25 Percent")]
    private void DemoDamageVariant()
    {
        ApplyVariant(1f, 1.25f, 1f, 1f);
    }

    [ContextMenu("Trial: Faster Attacks")]
    private void DemoFasterAttacks()
    {
        ApplyVariant(1f, 1f, 0.75f, 1f);
    }

    [ContextMenu("Trial: Reset Baseline")]
    private void DemoReset()
    {
        ResetToBaseline();
    }
}
```

### 4.1. Những đặc điểm cố ý của ví dụ

- **Không thay giá trị trường trên ScriptableObject**: `profile` và `difficulty` chỉ được đọc trong `Awake`.
- **Không cộng dồn thử nghiệm**: chuyển từ Damage ×1,25 sang Interval ×0,75 sẽ trở về damage baseline, sau đó áp biến thể interval. Nếu muốn kết hợp, gọi một lần `ApplyVariant(1f, 1.25f, 0.75f, 1f)` và ghi rõ hai yếu tố đang thay đổi.
- `Revision` tăng khi snapshot được đổi. Đây là **số lần sửa trong session**, không phải ID cấu hình xuyên các bản build.
- `Changed` giúp UI/trial runner biết phiên đã thay đổi; subscriber cần đăng ký và hủy đăng ký theo vòng đời.
- Việc đổi snapshot **không tự thay đổi nhân vật đã spawn**, trừ khi controller có chính sách nhận và áp lại. Trong thí nghiệm chuẩn, nên reset trận hoặc spawn mới để tránh số liệu lẫn nhiều cấu hình.
- Giới hạn multiplier được clamp ngay trong `WithMultipliers`, nhưng sản phẩm cần quy tắc validation cụ thể cho từng tham số, không coi các ngưỡng demo là chuẩn.

**Quan trọng với Unity Editor:** nếu người học chỉnh trực tiếp giá trị của một `ScriptableObject` được dùng trong Play Mode, asset dùng chung có thể giữ thay đổi hoặc ảnh hưởng nhiều prefab. Demo đổi **bản snapshot trong RAM**, không “hot edit” asset nguồn. Khi cần một công cụ tuning chuyên nghiệp, có thể xây **EditorWindow/CustomInspector** chuyên biệt cho bản sao runtime, kèm nút **Apply to source asset** có xác nhận, diff và quy trình review rõ ràng. Không ghi asset nguồn tự động khi người chơi kéo slider.

### 4.2. Khi nào thay đổi phải áp cho entity đang sống?

Nếu đang ở giữa trận, một NPC có `CurrentHP = 40` và `MaxHP = 100`, sau khi tăng MaxHP lên 120 có ít nhất ba cách hiểu:

| Chính sách | CurrentHP mới | Điều người chơi cảm nhận |
| --- | ---: | --- |
| Giữ **giá trị tuyệt đối** | 40 | NPC vẫn còn 40 HP, tỷ lệ hiển thị giảm. |
| Giữ **tỷ lệ** | 48 | NPC vẫn còn 40% máu. |
| Chỉ áp cho lần **spawn tiếp theo** | NPC hiện tại vẫn 40/100 | Không làm thay đổi cuộc giao tranh đang diễn ra. |

Bài này ưu tiên **chỉ áp sau reset/restart lượt thử** để đo chuẩn. Nếu trò chơi cần difficulty scaling giữa trận, hãy chọn một chính sách và triển khai ở `HealthComponent`/entity owner, không để `BalanceSession` tùy tiện sửa CurrentHP của mọi enemy.

## 5. Chỉ số cân bằng: DPS, số đòn và TTK

### 5.1. Chỉ số lý tưởng

Với đòn đánh gây sát thương cố định `D`, thời gian giữa hai đòn `I > 0` và máu mục tiêu `H > 0`, giả sử **mọi đòn đều trúng, không armor/shield, không crit, không reload, không di chuyển khỏi tầm đánh**:

\[
\text{DPS}_{\text{nominal}} = \frac{D}{I}
\]

\[
N = \left\lceil \frac{H}{D} \right\rceil
\]

Nếu **đòn đầu xảy ra ngay ở mốc t = 0**:

\[
\text{TTK}_{\text{first-hit-immediate}} = (N - 1)I
\]

Nếu phải đợi `I` mới đánh đòn đầu, thì TTK thành `NI`. Nếu có **wind-up**, cooldown ban đầu, projectile travel time, animation event hoặc recovery, phải đưa chúng vào mô hình. Đây là lý do không nên tuyên bố “TTK thực tế = HP/DPS” mà không nêu giả định.

### 5.2. Ví dụ từng bước

Mục tiêu có **100 HP**, vũ khí gây **20 damage/đòn**, mỗi **0,8 s** có thể đánh tiếp:

1. `DPS = 20 / 0,8 = 25 damage/s`.
2. `N = ceil(100 / 20) = 5 đòn`.
3. Đòn trúng ở `t = 0; 0,8; 1,6; 2,4; 3,2` → `TTK = 3,2 s` nếu đòn đầu trúng ngay.

Thử **Damage +20%**:

- `D = 24`, DPS danh nghĩa `= 30`.
- `ceil(100 / 24) = 5 đòn` nên TTK theo mô hình **vẫn 3,2 s**.

Thử **Damage +25%**:

- `D = 25`, DPS danh nghĩa `= 31,25`.
- `ceil(100 / 25) = 4 đòn` nên TTK giảm còn **2,4 s**.

**Bài học quan trọng:** DPS tăng đều nhưng **số đòn cần hạ mục tiêu thay đổi theo ngưỡng rời rạc**. Một tăng damage 20% có thể không làm trận ngắn hơn trong kịch bản không crit, còn tăng 25% vượt ngưỡng và làm TTK giảm một nhịp đánh.

| Cấu hình | HP mục tiêu | Damage | Interval | DPS danh nghĩa | Số đòn | TTK (đòn đầu ở 0) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 100 | 20 | 0,8 s | 25 | 5 | 3,2 s |
| Damage ×1,20 | 100 | 24 | 0,8 s | 30 | 5 | 3,2 s |
| Damage ×1,25 | 100 | 25 | 0,8 s | 31,25 | 4 | 2,4 s |
| Interval ×0,75 | 100 | 20 | 0,6 s | 33,33 | 5 | 2,4 s |
| Target HP ×1,20 | 120 | 20 | 0,8 s | 25 | 6 | 4,0 s |

Những số này là **phép tính lý tưởng**, không phải kết quả playtest. Với enemy có armor giảm damage, vũ khí bắn theo burst, reload, khoảng cách, AI rút lui, knockback, stamina hoặc tỷ lệ trượt đòn, phải mô phỏng đúng luật gameplay và đo TTK thực.

### 5.3. Công cụ ước lượng nhanh trong Play Mode

Tạo file **`BalanceTrialReporter.cs`**:

```csharp
using UnityEngine;

public sealed class BalanceTrialReporter : MonoBehaviour
{
    [SerializeField] private BalanceSession session;
    [SerializeField, Min(1f)] private float targetHealth = 100f;

    [ContextMenu("Report Ideal Combat Estimate")]
    public void Report()
    {
        if (session == null || !session.HasBalance)
        {
            Debug.LogWarning("Chưa có BalanceSession hợp lệ.", this);
            return;
        }

        BalanceStats stats = session.Current;
        int hits = Mathf.CeilToInt(
            targetHealth / stats.AttackDamage);
        float idealTtk = Mathf.Max(
            0f, (hits - 1) * stats.AttackInterval);
        float nominalDps =
            stats.AttackDamage / stats.AttackInterval;

        Debug.Log(
            $"profile={session.ProfileId}; " +
            $"difficulty={session.DifficultyId}; " +
            $"revision={session.Revision}; " +
            $"targetHP={targetHealth:F1}; " +
            $"damage={stats.AttackDamage:F2}; " +
            $"interval={stats.AttackInterval:F2}s; " +
            $"DPS={nominalDps:F2}; " +
            $"hits={hits}; idealTTK={idealTtk:F2}s",
            this);
    }
}
```

Trong Play Mode, chạy `Report Ideal Combat Estimate` từ menu context của component, sau đó thử `Trial: Damage +25 Percent` trên `BalanceSession` rồi report lại. Khi dùng trong Editor, context menu ở trên cung cấp **đường thử đơn giản không phụ thuộc một UI tuning panel**.

`targetHealth` là **máu của mục tiêu**, tách khỏi `MaxHealth` của archetype đang gây damage; hai bên có thể là profile khác nhau. Với game thật nên lấy dữ liệu từ **hai entity profile tương ứng**, thay vì giả định attacker và target luôn dùng một profile.

**Không log ở từng đòn/frame** khi benchmark nhiều NPC: logger tạo overhead và làm sai số liệu CPU/GC. Chỉ report ở mốc thử nghiệm hoặc lưu số liệu có giới hạn.

## 6. Thiết lập scene thực hành để thử nhanh

### 6.1. Hierarchy tham khảo

```text
BalanceSandbox
├── _Experiment
│   ├── BalanceSession
│   └── BalanceTrialReporter
├── DummyTarget
│   └── HealthComponent            (gameplay thật, nếu có)
├── GuardSpawner
│   └── GuardPrefab
│       ├── Character/Animator
│       ├── Combat/AI
│       └── Config reference       (không chứa CurrentHP trong asset)
├── ArenaEnvironment
│   ├── Ground
│   └── Obstacles
└── MainCamera
```

1. Tạo `Guard_Balance.asset` với HP 100, Damage 20, Interval 0,8 s, Speed 3,5 unit/s.
2. Tạo `Normal.asset` với bốn multiplier bằng 1.
3. Gắn `BalanceSession` lên `_Experiment`, gán profile và preset.
4. Gắn `BalanceTrialReporter`, trỏ tới session, đặt `Target Health = 100`.
5. Bật Play, dùng context menu của Reporter để ghi baseline. Sau đó dùng variant Damage +25%, report và reset.
6. Lưu bảng so sánh có cột Profile ID, Difficulty ID, Revision, bốn tham số hiệu lực và kết quả TTK.
7. Nếu đã có Guard prefab/Combat System, cho entity **đọc snapshot lúc spawn** và restart trial sau mỗi variant. Không bắt buộc phải cài đặt một hệ combat đầy đủ chỉ để thử công thức.

### 6.2. Quy tắc nhận snapshot vào prefab

Trong hệ thống gameplay hoàn chỉnh, owner của entity thường làm:

```text
Spawner nhận phiên balance hiện hành
      |
      v
Spawn GuardPrefab
      |
      +-- Health.Initialize(stats.MaxHealth)
      +-- Weapon.Initialize(stats.AttackDamage, stats.AttackInterval)
      +-- Movement.Initialize(stats.MoveSpeed)
      |
      v
Lượt giao tranh bắt đầu
```

Các method `Initialize` trong sơ đồ là **hợp đồng minh họa**, không phải Unity API có sẵn. Chúng phải được triển khai trong các component gameplay tương ứng. Với prefab có `OnEnable` tự chạy AI trước khi inject stats, hãy sắp xếp lifecycle hoặc spawn inactive rồi Initialize trước khi kích hoạt; tránh tranh đua giữa giá trị mặc định và bản hiệu lực.

**Object pooling:** `Awake` của prefab không chạy lại mỗi lượt tái sử dụng. Nếu enemy nhận bản stats chỉ một lần trong Awake, variant tiếp theo sẽ **không** có hiệu lực trên enemy lấy lại từ pool. Hãy truyền snapshot qua `ResetForSpawn(stats)` (hoặc phương thức tương đương), đặt lại CurrentHP, cooldown, animation/AI state và event subscriptions theo session.

## 7. Thiết kế một thử nghiệm có thể kết luận

Muốn cân bằng nhanh, không nên đổi đồng thời HP, damage, speed và số lượng enemy rồi nhìn cảm giác “đã hay hơn”. Mỗi vòng thử cần một **giả thuyết** và biến độc lập.

### 7.1. Mẫu một vòng thử

| Trường | Ví dụ |
| --- | --- |
| **Giả thuyết** | Tăng damage của Guard lên 25% làm người chơi buộc phải né thường xuyên hơn mà không khiến màn quá khó. |
| **Baseline** | Guard: HP 100, damage 20, interval 0,8 s, speed 3,5; preset Normal. |
| **Variant** | Chỉ damage ×1,25, các tham số còn lại giữ nguyên. |
| **Scene cố định** | `Arena_01`, cùng spawn, level nhân vật, trang bị, AI và vật cản. |
| **Đầu vào** | Kịch bản điều khiển/test route rõ hoặc nhóm người chơi thử đủ số lượt; không nhập nhằng giữa replay và playtest con người. |
| **Metric chính** | Tỷ lệ thắng, HP còn lại khi thắng, số lần né và thời gian hoàn thành. |
| **Metric phụ** | Damage thực nhận, attack hit rate, số lần chết, TTK lý tưởng và thực. |
| **Quyết định** | Giữ/loại/thử tiếp dựa trên tiêu chí đã định trước. |

Khi cần kiểm chứng **logic**, dùng test cố định đầu vào và tình huống đơn giản, vì mục đích là phát hiện regression. Khi cần đánh giá **cảm giác**, thử nghiệm với người chơi thực; không nhầm tính tái lập của test tự động với trải nghiệm con người.

### 7.2. Baseline và variant cần cùng điều kiện

Để phép so sánh có giá trị, giữ nguyên tối thiểu:

- Unity version, code revision/build ID, profile/preset ID và revision của phiên thử.
- Scene, vị trí spawn, số enemy, HP/đạn của Player và bộ trang bị.
- Difficulty/mode, trạng thái buff/debuff và các hệ số từ nhiệm vụ.
- Seed random **nếu có thể kiểm soát**; với physics/AI có concurrency hoặc animation event, cùng seed **không bảo đảm** bit-for-bit replay giống nhau.
- Frame cap, thiết bị và chất lượng đồ họa khi so sánh hiệu năng.
- Quy tắc xử lý pause, reset trial và thu số liệu sau khi session kết thúc.

**Tránh carry-over:** nếu variant B được thử ngay sau variant A trong cùng trận nhưng current HP, cooldown hoặc số enemy đang sống không được reset, kết quả B không còn là tác động riêng của biến B. Nên khởi tạo một session/trận mới cho mỗi lượt, hoặc ghi rõ trạng thái tiếp nối nếu đang đánh giá adaptive difficulty.

### 7.3. Lịch sử chỉnh sửa và khả năng rollback

Một bản ghi thử nên giữ:

```text
TrialId: arena01_guard_damage_125
ProfileId: enemy.guard
Difficulty: normal
BaseConfigRevision: balance-2026-12-15-a
Variant: damageFactor=1.25
Scene: Arena_01
Build: build-qa-148
Seed: 41721 (nếu dùng và kiểm soát)
Platform: Android / device model
Outcome: wins/losses, median clear time, damage received
Notes: thay đổi duy nhất Guard damage; animation giữ nguyên
```

`BaseConfigRevision` trong ví dụ là **nhãn phiên bản do nhóm tự quản** (có thể gắn commit/hash/config version); không nhầm với `BalanceSession.Revision` tăng tại runtime. Đối với quyết định phát hành, cần biết chính xác **asset/config nào** đã được chấp nhận và có thể quay lại bằng version control.

Nếu dùng Google Sheets, CSV, bảng tuning nội bộ hay hệ quản lý cấu hình, hãy coi chúng là **nguồn nhập liệu có quy trình**, không tự cho phép một bảng bất kỳ ghi trực tiếp vào bản phát hành. Dữ liệu nhập cần mapping ID, kiểm tra kiểu/giới hạn, review và đóng gói/triển khai theo quy trình dự án.

## 8. Tuning workflow cho designer và lập trình viên

### 8.1. Vòng phản hồi ngắn

```text
Đặt mục tiêu cân bằng
        |
        v
Tạo baseline đã version
        |
        v
Chọn MỘT giả thuyết -> cấu hình variant
        |
        v
Reset arena / spawn từ snapshot
        |
        v
Chạy trial -> metrics + nhận xét
        |
        v
So sánh baseline / variant
       / \
      /   \
 Giữ    Loại/Chỉnh
  |         |
Review   Quay baseline
  |
Đóng gói asset + test build
```

Ba cấp chỉnh sửa hữu ích:

1. **Designer edits baseline asset trong Edit Mode:** thay đổi chính thức cần version control/review.
2. **Tuning override trong Play Mode:** phục vụ thử nhanh, không đụng asset gốc, có nút Reset.
3. **Release configuration:** asset đã chốt theo mode/build/platform, qua validation và kiểm thử.

Trong game đang hoạt động, không phải thông số nào cũng nên hot reload:

| Tham số | Có thể hot-tune? | Điều kiện an toàn |
| --- | --- | --- |
| Damage và cooldown cho **lượt thử mới** | Có. | Reset combat, giữ một nguồn dữ liệu hiệu lực. |
| MaxHP của enemy đang mất máu | Chỉ khi có luật. | Quyết định giữ HP tuyệt đối/tỷ lệ hoặc đợi respawn. |
| Tốc độ di chuyển | Có trong sandbox. | AI/NavMeshAgent, animation và network authority cập nhật đồng bộ. |
| Tầm nhìn/độ khó AI | Có thể. | Không làm state machine cũ mắc kẹt; reset perception/cache khi cần. |
| Drop table/kinh tế | Thận trọng. | Không hồi tố giao dịch đã xảy ra; chống double reward. |
| Số enemy/collider trong scene | Không chỉ là balance. | Có thể tăng CPU/GC/rendering; phải đo hiệu năng. |

### 8.2. Tránh “magic numbers” ngay cả trong tuning

Đặt tên, đơn vị, ý nghĩa và giới hạn rõ:

| Tên đề xuất | Đơn vị/phạm vi | Tránh nhầm với |
| --- | --- | --- |
| `attackIntervalSeconds` | Giây giữa hai đòn, >0 | `attacksPerSecond` có chiều thay đổi ngược. |
| `maxHealthPoints` | HP, >0 | CurrentHP runtime. |
| `moveSpeedUnitsPerSecond` | World unit/giây | Quãng đường mỗi frame. |
| `attackRangeUnits` | World unit, ≥0 | Tầm nhìn AI, thường là thông số khác. |
| `retreatHealthRatio` | 0..1 | HP tuyệt đối hoặc phần trăm 0..100. |
| `damageMultiplier` | Không đơn vị; ×1 là trung tính | Giá trị damage cộng thêm tuyệt đối. |

Không chỉ thay một giá trị từ `0.8` sang `0.6` mà không biết đó là **giây/đòn** hay **đòn/giây**. UI tuning nên hiển thị đơn vị và giá trị hiệu lực cuối cùng sau mọi modifier.

## 9. Validation: chặn dữ liệu làm hỏng gameplay

### 9.1. Những điều kiện tối thiểu

- Không để `AttackInterval ≤ 0` vì phép tính DPS chia cho 0 và cooldown có thể bắn vô hạn.
- Không để `MaxHealth ≤ 0` với entity phải sống khi spawn.
- Giới hạn damage/speed theo bối cảnh thiết kế; damage quá lớn hoặc speed quá cao có thể bỏ qua animation/va chạm.
- Nếu dùng `MinRange`/`MaxRange` thì cần `0 ≤ MinRange ≤ MaxRange`.
- Ngưỡng HP thoát Retreat phải **cao hơn** ngưỡng vào Retreat; attack exit range nên lớn hơn attack enter range nếu dùng hysteresis.
- Không để cấu hình trỏ tới asset/Prefab/Animation Clip null khi chúng là dependency bắt buộc.
- Không nhân difficulty modifier hai lần hoặc áp các buff từ cùng một event nhiều lần.
- Cần kiểm tra cả **giá trị gốc** và **giá trị hiệu lực sau tất cả modifier**.

`[Min]` và `OnValidate` trong ví dụ chỉ là **lớp bảo vệ đầu tiên** của Editor. Khi load JSON/remote config/user-created content, validation cần chạy trên dữ liệu vừa được parse trước khi đưa vào gameplay. Không tin cậy kiểu dữ liệu hoặc giới hạn chỉ vì chúng hợp lệ ở Inspector.

### 9.2. Kiểm thử ngưỡng quan trọng

Với mục tiêu 100 HP và damage 20:

| Kiểm tra | Cần xác minh |
| --- | --- |
| Damage 19,9 / 20 / 20,1 | Số đòn thay đổi đúng ở ngưỡng `ceil(HP / damage)`. |
| Interval 0 / 0,01 / 0,05 | Giá trị dưới ngưỡng bị từ chối hoặc clamp theo luật; không tạo vòng lặp vô hạn. |
| HP gần 0 | Entity không spawn với HP ngoài quy ước và không bị heal vượt max. |
| Multiplier cùng tên áp hai lần | Hệ thống chỉ áp đúng một lần theo lớp được định nghĩa. |
| Nhiều enemy instance dùng cùng profile | Không enemy nào tự sửa asset khiến toàn bộ quân bị đổi HP. |
| Reset trial | Active snapshot trở về baseline, combat state được reset theo phiên. |

**Lưu ý số thực:** các so sánh HP/damage có thể nhạy ở giá trị gần ngưỡng do floating-point rounding. Nếu gameplay cần sát thương theo số nguyên (HP nguyên, damage nguyên), dùng kiểu số và quy tắc làm tròn rõ ràng. Không mặc định dùng `Mathf.CeilToInt` trên mọi mô hình damage liên tục mà không xác minh cách trừ máu thực của game.

## 10. Telemetry: đo hành vi người chơi, không chỉ bảng lý thuyết

Chỉ số DPS/TTK lý tưởng giúp **lọc phương án nhanh**, nhưng không thể nói người chơi có thấy cân bằng hay không. Trong game thực, cần quan sát:

| Loại câu hỏi | Metric phù hợp | Cảnh báo diễn giải |
| --- | --- | --- |
| Trận có quá khó? | Win rate, số lần chết, HP còn lại, số lần retry. | Người chơi mới và kỳ cựu có mức kỹ năng khác nhau. |
| Vũ khí có hiệu quả? | Damage thực, hit rate, số phát bắn, reload, TTK thực. | DPS lý tưởng không phản ánh bắn trượt hay tầm bắn. |
| AI có gây áp lực? | Damage nhận từ AI, thời gian ở vùng nguy hiểm, số lần né. | Tăng damage không luôn tạo “độ khó thú vị”. |
| Trận kéo dài? | Median/p90 clear time, thời gian chết/ngừng chơi. | Phải tách downtime, cutscene và pause nếu cần. |
| Thay đổi có phá hiệu năng? | CPU/GPU frame time p95/p99, GC, số NPC active. | FPS trung bình có thể che frame spike. |
| Có mất cân bằng theo nền tảng? | Kết quả theo PC/Android, input scheme, frame rate. | Phải xét khác biệt điều khiển và chất lượng thiết bị. |

**Số mẫu nhỏ không đủ kết luận chắc chắn.** Ví dụ một designer thắng ba trận liên tiếp sau khi giảm HP không chứng minh bản mới phù hợp mọi người chơi. Với dữ liệu thật, cân nhắc số lượng lượt, nhóm kỹ năng, tính độc lập giữa các lượt, sai số chọn mẫu và **định nghĩa metric trước khi quan sát kết quả**.

Nếu thu thập telemetry từ người dùng, áp dụng chính sách dữ liệu/quyền riêng tư của sản phẩm; chỉ lấy dữ liệu thực sự cần, quản lý quyền truy cập và vòng đời lưu trữ. Đừng trộn dữ liệu thử nội bộ với dữ liệu người chơi thật mà không gắn nhãn.

### 10.1. Định nghĩa một lượt thử rõ ràng

Một lượt `BalanceTrial` nên ghi:

```text
SessionBegin
    -> profile + difficulty + variant + scene + build
    -> spawn player / enemies
    -> gameplay events (damage, miss, heal, death, win)
    -> SessionEnd (win / loss / aborted)
    -> aggregate metrics
```

Với `Aborted` (thoát game, lỗi load, mất kết nối), không nên coi là “loss” nếu định nghĩa win rate chỉ tính những trận kết thúc bình thường. Ngược lại, loại toàn bộ những phiên người chơi thoát vì trận quá khó cũng có thể tạo thiên lệch. Cần có metric riêng cho số phiên bỏ dở.

## 11. Độ khó động, buff và thử nghiệm A/B

### 11.1. Thứ tự áp modifier phải rõ

Một công thức đơn giản cho tham số có nhiều nguồn:

\[
\text{EffectiveDamage}
= (\text{BaseDamage}\times\text{DifficultyMultiplier})
\times\text{TemporaryBuffMultiplier}
\]

Ví dụ BaseDamage 20, Hard ×1,1 và Buff ×1,5 → `20 × 1,1 × 1,5 = 33`. Nếu một phần thưởng cộng **+5 damage cố định**, phải định nghĩa chính xác cộng **trước hay sau multiplier**, vì hai cách cho kết quả khác nhau.

Nếu bạn dùng nhiều nhóm modifier, có thể tổ chức pipeline:

```text
Base Profile
 -> Difficulty
 -> Equipment
 -> Temporary Buff/Debuff
 -> Clamp/Validation
 -> Effective Stats
```

Không nhất thiết pipeline này dùng thứ tự cho **mọi loại stat**. Ví dụ chí mạng, tỷ lệ né, giáp và kháng hiệu ứng có công thức đặc thù. Viết rõ công thức, đơn vị và luật làm tròn cho từng nhóm rồi tạo automated tests ở các giá trị biên.

### 11.2. Adaptive difficulty

Một số game điều chỉnh độ khó theo hiệu suất người chơi. Cần tránh cơ chế phản hồi liên tục khiến người chơi cảm thấy game “ăn gian”:

- Chỉ cập nhật ở **ranh giới hợp lý** như đầu wave, checkpoint hoặc sau trận.
- Dùng ngưỡng chuyển có **hysteresis** và giới hạn độ thay đổi mỗi lần.
- Không thay HP giữa cú đánh nếu không có chính sách đã thông báo.
- Không dùng một metric duy nhất như mất máu gần nhất để thay đổi toàn bộ độ khó.
- Lưu phiên bản và điều kiện đổi preset để tái hiện bug.

Adaptive difficulty là một tính năng gameplay riêng; không nên giấu logic này trong `BalanceSession` chỉ để tiết kiệm một component.

### 11.3. A/B và remote configuration

Khi triển khai thử nghiệm A/B trên build phát hành, người chơi có thể nhận cấu hình A hoặc B theo một quy tắc phân nhóm:

1. Cố định **assignment** trong một khoảng thử để không tự nhảy A/B giữa trận.
2. Ghi `configVersion`, nhóm thử, build/platform và thời gian có hiệu lực.
3. Validation đầy đủ trước khi áp; có **fallback** về cấu hình đã kiểm chứng nếu tải lỗi.
4. Không gửi cấu hình có thể gây crash/vi phạm giới hạn kỹ thuật.
5. Có cơ chế rollback và quyền kiểm soát người được phép publish thay đổi.

`ScriptableObject` phù hợp cho asset đi kèm bản build. Remote config là **luồng phân phối dữ liệu riêng**, cần validate, caching, lifecycle và versioning. Không giả định asset ScriptableObject trong bản build có thể bị ghi và lưu bền như một file cấu hình bên ngoài.

## 12. Kiểm thử tự động và kiểm thử trên thiết bị

### 12.1. Những bài test cần có

| Mức | Test | Tiêu chí |
| --- | --- | --- |
| **Unit** | `BalanceStats.From` với preset Normal/Hard. | Kết quả đúng công thức, không nhân hai lần. |
| **Unit** | `WithMultipliers` áp variant rồi reset. | Không cộng dồn sai; baseline giữ nguyên. |
| **Unit** | `ceil(100/20)`, `ceil(100/24)`, `ceil(100/25)`. | Số đòn lần lượt **5, 5, 4**. |
| **Validation** | Interval zero/âm, HP âm, preset null. | Từ chối/clamp/log theo chính sách, không chia cho 0. |
| **Integration** | 10 enemy cùng tham chiếu một profile. | Mỗi enemy sở hữu CurrentHP riêng; thay đổi một NPC không sửa các NPC còn lại. |
| **Integration** | Spawn từ object pool sau đổi variant. | Lượt mới nhận snapshot mới, reset máu/cooldown/AI. |
| **Integration** | Đổi scene/pause trong lượt thử. | Không giữ event callback/session cũ; metrics không bị ghi hai lần. |
| **Performance** | 100 enemy hoạt động, tăng tốc/HP/số đạn. | CPU/GPU/GC không vượt tiêu chí mục tiêu. |

Các phép thử ở đây là **danh sách yêu cầu**, không tuyên bố bộ code minh họa đã có sẵn NUnit/EditMode tests. Dự án dùng Unity Test Framework có thể hiện thực các unit test thuần cho `BalanceStats` và PlayMode test cho prefab/spawner.

### 12.2. Tách cân bằng và hiệu năng

Tăng HP của 100 enemy có thể làm trận dài hơn, kéo số lượt AI pathfinding, Animator và projectile tồn tại lâu hơn. Bản cân bằng mới có thể không tăng chi phí **mỗi frame tức thời** nhưng tăng tổng chi phí/độ dài trận; tăng số enemy trong cùng đợt còn trực tiếp làm tăng số agent, collider và draw calls.

Khi chuẩn bị phát hành:

1. Test công thức trên máy dev để xác nhận tính đúng.
2. Test gameplay cùng prefab/scene, số NPC và luật thực tế.
3. Test **Development Build với Profiler** để tìm bottleneck, sau đó kiểm tra bản build gần phát hành để tránh overhead đo.
4. So sánh p95/p99 frame time, CPU/GPU, memory/GC và các metric cân bằng chính trên PC/Android hoặc thiết bị đích.
5. Chỉ chốt thay đổi khi **cân bằng tốt hơn** mà không tạo regression chức năng hoặc hiệu năng vượt ngân sách.

Game hướng 60 FPS có khoảng `1000 / 60 ≈ 16,67 ms` **cho toàn bộ frame**. Không có “ngân sách gameplay balance” cố định; chính số enemy/projectile/animation/rendering phát sinh từ tham số mới mới quyết định chi phí thực tế.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Đổi Damage trên prefab nhưng enemy đã spawn không đổi | Runtime instance đã copy stats lúc spawn. | Reset/reinitialize entity; xác định chính sách hot reload. |
| Thử xong Play, giá trị asset bị thay ngoài ý muốn | Chỉnh trực tiếp ScriptableObject asset dùng chung. | Dùng runtime snapshot/override, review diff trước commit. |
| Hard mạnh bất thường | Difficulty multiplier bị áp lần hai trong Combat/AI. | Chốt một pipeline tính hiệu lực, log active stats. |
| Bấm tăng Damage hai lần thành ×1,56 thay vì ×1,25 | Variant nhân lên `Current` thay vì baseline. | Áp tất cả trial từ baseline cố định. |
| DPS tăng nhưng số đòn hạ mục tiêu không giảm | `ceil(HP / Damage)` là bước rời rạc. | Xem TTK, số hit và trạng thái trúng đòn, không chỉ DPS. |
| TTK công thức khác trận thật | Bắn trượt, startup, reload, knockback, AI né, armor/crit. | Thêm điều kiện vào mô hình và đo telemetry thực. |
| Enemy hồi máu kỳ lạ sau khi đổi difficulty | Chính sách áp MaxHP vào CurrentHP không rõ. | Chỉ áp khi spawn hoặc định nghĩa giữ tỷ lệ/giá trị. |
| Prefab từ pool còn cooldown/HP cũ | Không reset runtime state khi reuse. | `ResetForSpawn(stats)` và xóa callback/session cũ. |
| Hot tuning trong build không lưu được | Dùng ScriptableObject như database ghi bền trong bản build. | Dùng save/config pipeline riêng; validation/version/fallback. |
| Một chỉnh sửa làm UI sai số | HUD đọc profile gốc, combat dùng active snapshot. | Cùng đọc một effective stats source; không tự tính lại ở UI. |
| A/B test không phân biệt phiên cấu hình | Không ghi config ID/revision hoặc nhóm variant. | Gắn version với session metrics, rollback rõ ràng. |
| Thay speed xong AI di chuyển không hợp animation | Animator/Agent dùng các nguồn tham số khác nhau. | Sync snapshot vào các owner liên quan, test bằng prefab thật. |
| Dữ liệu từ sheet làm crash | Không validate null, kiểu dữ liệu, số âm hoặc ngoài ngưỡng. | Parse + validate + fail-safe trước khi áp. |

## 14. Bài thực hành: cân bằng Guard và Sword trong arena

**Bối cảnh giả định:** Game Unity 3D có arena nhỏ với một Player dùng kiếm và một Guard enemy. Guard có HP gốc **100**, damage **20/đòn**, attack interval **0,8 s**, move speed **3,5 unit/s**. Player có HP **100**. Để làm phép tính lý tưởng, giả định mỗi đòn Guard trúng, không có giáp/crit/reload, đòn đầu được gây ngay ở `t = 0`. Một preset Hard nhân HP Guard ×1,2, damage Guard ×1,1, attack interval ×0,9 và speed ×1,05. Thử nghiệm được chạy ở Normal và Hard; mỗi lần bắt đầu từ cùng scene/điều kiện đầu.

**Yêu cầu:**

1. Thiết kế `CombatBalanceProfile` và `DifficultyPreset`, viết rõ lớp nào sở hữu HP gốc, HP hiện tại, cooldown và multipliers.
2. Với Normal, tính **DPS, số đòn Guard cần để hạ Player 100 HP và TTK lý tưởng**.
3. Với Normal, nếu thử Damage ×1,20 rồi ×1,25, so sánh DPS, số đòn và TTK. Giải thích vì sao mức ×1,20 có thể không giảm TTK trong mô hình này.
4. Với Hard, tính HP Guard, damage, attack interval, move speed hiệu lực. Nếu Guard vẫn tấn công Player 100 HP, tính số đòn cần hạ Player và TTK theo giả định đòn đầu trúng ngay.
5. Lập một vòng thử xem Guard có “quá mạnh” hay không: nêu giả thuyết, biến độc lập, 4 metric, cách reset trial, dữ liệu phiên bản và tiêu chí rollback.
6. Nêu ít nhất **sáu test**: chỉnh asset khi Play, nhiều prefab instance, pool/respawn, cooldown, bản Android, đổi difficulty và thử dữ liệu sai.

### Gợi ý tự đối chiếu

- `MaxHealth` là cấu hình gốc rồi thành snapshot hiệu lực; `CurrentHP` và `cooldownLeft` là trạng thái entity. Difficulty chỉ được áp **một lần** khi xây snapshot.
- Normal: `DPS = 20 / 0,8 = 25`; `ceil(100 / 20) = 5`; `TTK = (5 - 1) × 0,8 = 3,2 s`.
- Normal Damage ×1,20 → damage **24**, DPS **30**, **5 đòn**, TTK **3,2 s**; ×1,25 → damage **25**, DPS **31,25**, **4 đòn**, TTK **2,4 s**.
- Hard: Guard HP `100 × 1,2 = 120`; damage `20 × 1,1 = 22`; interval `0,8 × 0,9 = 0,72 s`; speed `3,5 × 1,05 = 3,675 unit/s`. Đánh Player 100 HP: `ceil(100 / 22) = 5 đòn`; `TTK = 4 × 0,72 = 2,88 s`; DPS danh nghĩa `22 / 0,72 ≈ 30,56`.
- Một vòng thử có thể so Normal baseline với chỉ **một** biến damage mới, ghi build/config ID/seed/scene/đối tượng, win rate, median clear time, damage nhận, số lần né và frame time; có reset riêng cho từng trial.
- Test pass khi không sửa asset dùng chung ngoài ý định, mọi enemy có runtime state riêng, không cộng dồn modifier sai, được rollback và không gây regression cân bằng/hiệu năng.

## 15. Checklist trước khi chốt bộ tham số phát hành

- [ ] Giá trị gameplay được đặt trong cấu hình có tên/đơn vị/giới hạn, không rải hằng số trong nhiều script.
- [ ] Nguồn gốc được phân lớp: **base → difficulty → variant → runtime effects**, tránh nhân/áp trùng.
- [ ] ScriptableObject chỉ làm nguồn cấu hình; runtime entity có bản snapshot và trạng thái riêng.
- [ ] Tuning Play Mode không sửa asset dùng chung, có Reset/rollback rõ.
- [ ] Những thay đổi trong combat có chính sách áp ở spawn, respawn hay giữa trận.
- [ ] Designer xem được **giá trị hiệu lực cuối**, không chỉ multiplier.
- [ ] Có phép tính DPS/hit count/TTK kèm giả định; không đánh giá balance chỉ qua một con số.
- [ ] Mỗi trial có giả thuyết, baseline, một biến độc lập, metric và tiêu chí quyết định.
- [ ] Có version của profile/preset/build và cách tái hiện kết quả.
- [ ] Có validation cho dữ liệu null, âm, ngoài ngưỡng và các công thức chia cho zero.
- [ ] Combat/AI/UI/Animation dùng nguồn dữ liệu hiệu lực nhất quán.
- [ ] Object pool và scene reload reset CurrentHP/cooldown/biến thể theo session.
- [ ] Đã thử biến thể ở giá trị biên, trên nhiều prefab và những mode chính.
- [ ] Đã đo cân bằng thực (win rate, TTK thật, hành vi) cùng CPU/GPU/GC trên thiết bị phát hành.
- [ ] Cấu hình release có review, fallback và đường quay lại bản đã biết tốt.

**Ghi nhớ:** Cân bằng game nhanh không chỉ là đưa số từ code ra Inspector. Cần **một nguồn dữ liệu gốc đáng tin**, **snapshot runtime không làm bẩn asset**, **quy tắc modifier thống nhất**, **thử nghiệm có baseline và số đo rõ**, cùng **khả năng reset và rollback**. Khi đó designer có thể đổi HP, damage, attack interval hoặc tốc độ để kiểm chứng giả thuyết mà không phá hệ thống prefab, AI, combat và dữ liệu phát hành.

## Tài liệu tham khảo chính thức

- [Unity Manual — ScriptableObject](https://docs.unity3d.com/Manual/class-ScriptableObject.html): asset dùng chung, cấu hình và vòng đời.
- [Unity Scripting API — CreateAssetMenuAttribute](https://docs.unity3d.com/ScriptReference/CreateAssetMenuAttribute.html): tạo asset cấu hình từ Project.
- [Unity Scripting API — MonoBehaviour.OnValidate](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnValidate.html): nguyên tắc validation trong Editor; xem thêm `ScriptableObject.OnValidate` theo phiên bản.
- [Unity Manual — Script Serialization](https://docs.unity3d.com/Manual/script-Serialization.html): giới hạn dữ liệu được Unity serialize và tham chiếu.
- [Unity Manual — Enter Play Mode settings](https://docs.unity3d.com/Manual/ConfigurableEnterPlayMode.html): hiểu tác động domain/scene reload khi chạy lại thử nghiệm.
- [Unity Manual — Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html): xây unit và PlayMode tests.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, GC, GPU và frame time trên thiết bị mục tiêu.
- [Microsoft Learn — Math.Ceiling](https://learn.microsoft.com/en-us/dotnet/api/system.math.ceiling): hàm làm tròn lên, hữu ích khi mô hình hóa số đòn theo ngưỡng rời rạc.

> API, Inspector và package có thể thay đổi giữa các phiên bản Unity. Bài học sử dụng mô hình ví dụ C# dành cho dự án Unity thông dụng; khi triển khai game thật, đối chiếu tài liệu đúng phiên bản Editor/package, xác minh các luật cân bằng theo gameplay và kiểm thử bằng player build trên thiết bị đích.
