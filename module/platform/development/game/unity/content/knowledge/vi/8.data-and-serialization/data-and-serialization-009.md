# Thiết kế dữ liệu cho cân bằng trò chơi và nội dung có thể mở rộng

Một trò chơi thường cần điều chỉnh hàng chục hoặc hàng trăm thông số: máu của kẻ địch, sức mạnh vũ khí, tốc độ di chuyển, phần thưởng, số lượng vật thể trong mỗi đợt và độ khó theo cấp. Nếu mọi con số đều viết trực tiếp trong `MonoBehaviour`, việc thử nghiệm cân bằng sẽ dẫn tới sửa code, dễ tạo phiên bản nội dung không nhất quán và khó mở rộng sang màn chơi hoặc loại quái mới.

Trong chương **Dữ liệu và serialization** của module **GAME_UNITY**, bài này hướng dẫn một kiến trúc **data-driven**: biểu diễn nội dung bằng dữ liệu có cấu trúc, để một bộ quy tắc C# tính ra chỉ số runtime, còn `GameObject` và prefab chỉ sử dụng kết quả. Cách tiếp cận này gắn với toàn bộ quy trình phát triển Unity: tổ chức Scene, prefab, lập trình hành vi bằng C# và `MonoBehaviour`, phối hợp vật lý/hình ảnh/âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị mục tiêu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu định nghĩa nội dung**, **quy tắc cân bằng**, **trạng thái của một lượt chơi**, **dữ liệu lưu tiến trình** và **số liệu đo hành vi người chơi**.
2. Tổ chức dữ liệu Unity bằng `ScriptableObject`, các lớp `[Serializable]` và tham chiếu prefab/asset phù hợp.
3. Xây dựng công thức chỉ số theo cấp mà không gắn trực tiếp vào `MonoBehaviour`; dự đoán kết quả bằng số liệu cụ thể.
4. Thêm loại kẻ địch hoặc đợt xuất hiện qua asset dữ liệu mà không phải sao chép script.
5. Kiểm tra ID duy nhất, tham chiếu thiếu, giá trị ngoài giới hạn, số học tràn và tương thích khi thay đổi schema.
6. Viết EditMode test cho công thức, kiểm tra nội dung trong Inspector và xây dựng một vòng thử nghiệm cân bằng có chỉ số đo rõ ràng.

## 2. Phân loại dữ liệu trước khi thiết kế class

Không phải mọi dữ liệu đều nên có cùng nơi lưu hoặc cùng vòng đời. Bảng dưới đây minh họa các loại dữ liệu trong một trò chơi hành động có nhiều đợt kẻ địch:

| Nhóm dữ liệu | Ví dụ | Nguồn và vòng đời phù hợp |
| --- | --- | --- |
| **Định nghĩa nội dung** | Kẻ địch `enemy.slime` có máu gốc 100, sát thương gốc 12, prefab Slime | Asset `ScriptableObject`, được thiết kế trước khi chạy game |
| **Quy tắc cân bằng** | Mỗi cấp tăng máu 15%, sát thương +2, XP +5 | Asset cấu hình quy tắc và hàm tính toán C# thuần |
| **Định nghĩa màn/đợt** | Wave `forest.wave03` gồm 3 Slime cấp 3 và 1 Brute cấp 2 | Asset danh sách tham chiếu các định nghĩa nội dung |
| **Trạng thái runtime** | Một Slime còn 45/130 HP; đang đuổi theo Player A | Biến riêng của instance hoặc model trạng thái runtime |
| **Dữ liệu lưu tiến trình** | Cấp người chơi 8, wave hiện tại, inventory và trạng thái cần phục hồi | DTO có version, chuyển thành JSON/binary theo cơ chế save của game |
| **Số liệu quan sát** | Thời gian hạ quái, tần suất người chơi chết, tỷ lệ hoàn thành wave | Log/telemetry khi có nhu cầu và quyền thu thập phù hợp |

**Tách cấu hình khỏi trạng thái:** nếu hai Slime cùng tham chiếu tới một asset `EnemyArchetype`, việc một Slime mất máu **không được sửa `BaseHp` trong asset**. Mỗi instance cần bản trạng thái `CurrentHp` riêng; asset chỉ mô tả điểm xuất phát và các thuộc tính dùng chung.

**Tách dữ liệu khỏi quy tắc:** file nội dung nên nói “Slime cấp 3, máu gốc 100”; một hàm cân bằng tính “máu tối đa cấp 3 là 130”. Nếu nhiều nơi tự viết công thức riêng trong `EnemyAI`, `EnemyUI` và `Spawner`, chỉ số hiển thị có thể khác chỉ số dùng để chiến đấu.

## 3. Các nguyên tắc để nội dung mở rộng được

Một thiết kế data-driven thường cần các đặc điểm sau:

- **Định danh bền vững:** mỗi loại nội dung có `contentId` riêng như `enemy.slime`, `enemy.brute`; đây là định danh nghiệp vụ, không phụ thuộc tên file hay vị trí trong mảng.
- **Một nguồn cấu hình chính:** asset mô tả số liệu gốc; không có bản sao hardcode của cùng thông số trong nhiều script.
- **Quan hệ dữ liệu tường minh:** Wave tham chiếu `EnemyArchetype`; archetype tham chiếu prefab hiển thị; spawner tham chiếu Wave và bộ quy tắc cân bằng.
- **Giới hạn và validation:** máu tối thiểu 1, level tối thiểu 1, tốc độ không âm/hữu hạn, `count` trong wave là số dương.
- **Quy tắc tính có thể thử riêng:** đầu vào giống nhau phải cho kết quả giống nhau; không phụ thuộc `Time.deltaTime`, `Random` hoặc Scene khi chỉ tính stat.
- **Khả năng phát triển schema:** giữ ID bền vững và version dữ liệu save; có lộ trình migration khi đổi tên/xóa trường.
- **Khả năng đo:** mỗi lần điều chỉnh cần giả thuyết và chỉ số gameplay để đánh giá thay vì chỉ nhìn cảm giác ban đầu.

Ví dụ cấu trúc nội dung:

~~~text
BalanceProfile (quy tắc chung)
       |
       v
EnemyArchetype assets -----------> Prefab assets
       |
       v
WaveDefinition assets
       |
       v
Spawner (Scene / MonoBehaviour)
       |
       +--> EnemyBalanceCalculator (C# thuần)
       |
       +--> EnemyAgent instances (state riêng)
~~~

Phân chia như vậy cho phép **thêm Slime Xanh bằng một asset và prefab**, hoặc **tạo wave mới bằng danh sách asset**, không cần nhân bản thuật toán tăng máu/sát thương.

## 4. Unity serialization: biết những gì sẽ được lưu

Unity serialize nhiều trường để giữ dữ liệu trong Scene, prefab và asset. Tuy nhiên, cơ chế này không giống serializer JSON tổng quát của mọi thư viện .NET.

| Cấu trúc | Hành vi thường gặp trong Unity |
| --- | --- |
| `public int baseHp` | Trường instance có kiểu hỗ trợ thường được serialize theo mặc định |
| `[SerializeField] private int baseHp` | Trường private được Unity serialize và hiển thị trong Inspector |
| `public int BaseHp { get; private set; }` | Property C# thông thường **không tự được serialize** như field |
| `[System.Serializable] class WaveEntry` | Các field được hỗ trợ của object lồng trong asset có thể được Unity serialize |
| `List<WaveEntry>` / mảng | Các kiểu container được hỗ trợ khi phần tử có thể serialize |
| `Dictionary<TKey,TValue>` | Không được Unity serialize trực tiếp bằng cơ chế serialization thông thường của Inspector |
| `static`, `const`, `readonly` field | Không phải cách thích hợp để lưu trạng thái chỉnh sửa trong Inspector |
| `ScriptableObject` asset reference | Tham chiếu đến cùng asset, phù hợp cấu hình dùng chung |
| `[SerializeReference]` | Dành cho một số trường hợp quản lý tham chiếu đến object C# thuần/polymorphism; cần hiểu giới hạn trước khi dùng |

Khi chọn kiểu dữ liệu:

1. Ưu tiên **field private + `[SerializeField]` + public getter** để có quyền chỉnh trong Inspector nhưng giới hạn quyền sửa từ code ngoài.
2. Dùng `[Serializable]` cho dữ liệu thuần lồng trong asset, ví dụ một dòng kẻ địch trong wave.
3. Dùng `ScriptableObject` để lưu cấu hình có tên và được nhiều asset khác tham chiếu.
4. Đừng lưu trạng thái của **một instance gameplay** trực tiếp vào asset chia sẻ.
5. Đừng trông chờ field không được Unity hỗ trợ sẽ tự xuất hiện trong Inspector hoặc được bảo toàn khi reload domain/Scene.

**Lưu ý:** `[Min]` và chỉnh sửa trong Inspector chủ yếu phục vụ quá trình authoring; dữ liệu từ file save, JSON bên ngoài hoặc code vẫn cần **kiểm tra tại runtime**. `OnValidate` hữu ích để cảnh báo hoặc chuẩn hóa giá trị trong Editor nhưng không thay thế validation của hệ thống khởi tạo.

## 5. Mô hình dữ liệu ví dụ: EnemyArchetype và BalanceProfile

Bộ ví dụ dùng các con số chung sau, tất cả ở cấp 1:

| Thuộc tính Slime | Giá trị gốc | Đơn vị / ý nghĩa |
| --- | --- | --- |
| `BaseHp` | 100 | Điểm máu |
| `BaseDamage` | 12 | Điểm sát thương mỗi đòn |
| `MoveSpeed` | 3 | Đơn vị thế giới/giây cho ví dụ di chuyển |
| `BaseXp` | 20 | Điểm kinh nghiệm khi thưởng |
| HP tăng mỗi cấp | 15% của máu **gốc** | Cộng tuyến tính theo số cấp tăng |
| Damage tăng mỗi cấp | +2 | Điểm sát thương mỗi cấp |
| XP tăng mỗi cấp | +5 | Điểm kinh nghiệm mỗi cấp |

### 5.1. EnemyArchetype: định nghĩa một loại kẻ địch

Tạo file **`EnemyArchetype.cs`**:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "EnemyArchetype",
    menuName = "GAME_UNITY/Balance/Enemy Archetype")]
public sealed class EnemyArchetype : ScriptableObject
{
    [SerializeField] private string contentId = "enemy.slime";
    [SerializeField, Min(1)] private int baseHp = 100;
    [SerializeField, Min(0)] private int baseDamage = 12;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;
    [SerializeField, Min(0)] private int baseXp = 20;
    [SerializeField] private GameObject viewPrefab;

    public string ContentId => contentId;
    public int BaseHp => baseHp;
    public int BaseDamage => baseDamage;
    public float MoveSpeed => moveSpeed;
    public int BaseXp => baseXp;
    public GameObject ViewPrefab => viewPrefab;

    private void OnValidate()
    {
        baseHp = Mathf.Max(1, baseHp);
        baseDamage = Mathf.Max(0, baseDamage);
        baseXp = Mathf.Max(0, baseXp);

        if (float.IsNaN(moveSpeed) || float.IsInfinity(moveSpeed))
        {
            moveSpeed = 0f;
        }

        moveSpeed = Mathf.Max(0f, moveSpeed);
    }
}
~~~

Tạo asset từ **Create > GAME_UNITY > Balance > Enemy Archetype**, đặt tên `Slime` và cấu hình các trường như bảng. Trường `viewPrefab` là **tham chiếu đến prefab asset** có component hành vi kẻ địch; nó không phải tham chiếu đến một GameObject chỉ tồn tại trong Scene.

**Định danh `contentId`** cần được cấp theo quy ước riêng và phải duy nhất trong danh mục nội dung của trò chơi. `OnValidate` ở ví dụ chỉ kiểm tra giá trị số; **không tự xác thực uniqueness giữa các asset**. Điều này cần một bước kiểm tra danh mục ở quy trình build hoặc một công cụ validation riêng.

### 5.2. BalanceProfile: thông số tiến triển theo cấp

Tạo file **`BalanceProfile.cs`**:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "BalanceProfile",
    menuName = "GAME_UNITY/Balance/Profile")]
public sealed class BalanceProfile : ScriptableObject
{
    [SerializeField, Min(0f)]
    private float hpGrowthPerLevel = 0.15f;

    [SerializeField, Min(0)]
    private int damagePerLevel = 2;

    [SerializeField, Min(0)]
    private int xpPerLevel = 5;

    public float HpGrowthPerLevel => hpGrowthPerLevel;
    public int DamagePerLevel => damagePerLevel;
    public int XpPerLevel => xpPerLevel;

    private void OnValidate()
    {
        if (float.IsNaN(hpGrowthPerLevel) ||
            float.IsInfinity(hpGrowthPerLevel))
        {
            hpGrowthPerLevel = 0f;
        }

        hpGrowthPerLevel = Mathf.Max(0f, hpGrowthPerLevel);
        damagePerLevel = Mathf.Max(0, damagePerLevel);
        xpPerLevel = Mathf.Max(0, xpPerLevel);
    }
}
~~~

Tạo một asset `StandardBalance` và giữ các thông số mặc định. Một profile khác có thể dành cho chế độ khó, nhưng cần **quy định rõ profile áp dụng tại đâu**: cấp độ, chế độ chơi, hoặc toàn bộ chiến dịch. Không để từng script tùy ý chọn profile khác nhau nếu chúng phải biểu diễn cùng một kẻ địch.

## 6. Quy tắc tính chỉ số: một nguồn logic C# thuần

Ví dụ cân bằng theo cấp sử dụng **tăng tuyến tính dựa trên chỉ số gốc**, không phải tăng lũy thừa:

\[
HP(L)=\operatorname{round}\bigl(HP_0\,[1+g\,(L-1)]\bigr)
\]

\[
Damage(L)=Damage_0+d\,(L-1),\qquad
XP(L)=XP_0+x\,(L-1)
\]

Trong đó: `L >= 1` là cấp hiện tại; `HP_0`, `Damage_0`, `XP_0` là chỉ số gốc; `g = 0,15` là mức tăng HP trên mỗi cấp, `d = 2` và `x = 5` là mức tăng Damage/XP. Kết quả HP được làm tròn về số nguyên gần nhất; ví dụ code quy định riêng cách xử lý trường hợp đúng giữa hai số nguyên.

**Ví dụ Slime cấp 3:**

~~~text
Số cấp đã tăng = 3 - 1 = 2
HP     = round(100 × [1 + 0.15 × 2]) = 130
Damage = 12 + 2 × 2                  = 16
XP     = 20 + 5 × 2                  = 30
Speed  = 3 (ví dụ này không tăng tốc độ theo cấp)
~~~

Để kiểm thử công thức mà không khởi chạy Scene, đặt các kiểu dữ liệu và hàm tính dưới đây vào file **`EnemyBalanceCalculator.cs`**:

~~~csharp
using System;

public readonly struct EnemyBaseStats
{
    public int Hp { get; }
    public int Damage { get; }
    public int Xp { get; }
    public float Speed { get; }

    public EnemyBaseStats(int hp, int damage, int xp, float speed)
    {
        if (hp < 1 || damage < 0 || xp < 0 ||
            float.IsNaN(speed) || float.IsInfinity(speed) ||
            speed < 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(hp), "Chỉ số gốc không hợp lệ.");
        }

        Hp = hp;
        Damage = damage;
        Xp = xp;
        Speed = speed;
    }
}

public readonly struct GrowthRules
{
    public float HpPerLevel { get; }
    public int DamagePerLevel { get; }
    public int XpPerLevel { get; }

    public GrowthRules(float hpPerLevel, int damagePerLevel, int xpPerLevel)
    {
        if (float.IsNaN(hpPerLevel) ||
            float.IsInfinity(hpPerLevel) ||
            hpPerLevel < 0f ||
            damagePerLevel < 0 ||
            xpPerLevel < 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(hpPerLevel), "Quy tắc tăng trưởng không hợp lệ.");
        }

        HpPerLevel = hpPerLevel;
        DamagePerLevel = damagePerLevel;
        XpPerLevel = xpPerLevel;
    }
}

public readonly struct EnemyRuntimeStats
{
    public int MaxHp { get; }
    public int Damage { get; }
    public int Xp { get; }
    public float Speed { get; }

    public EnemyRuntimeStats(int maxHp, int damage, int xp, float speed)
    {
        MaxHp = maxHp;
        Damage = damage;
        Xp = xp;
        Speed = speed;
    }
}

public static class EnemyBalanceCalculator
{
    public static EnemyRuntimeStats Calculate(
        EnemyBaseStats baseStats,
        GrowthRules growth,
        int level)
    {
        if (level < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(level));
        }

        int extraLevels = level - 1;

        double scaledHp = baseStats.Hp *
            (1.0 + (double)growth.HpPerLevel * extraLevels);

        if (double.IsNaN(scaledHp) ||
            double.IsInfinity(scaledHp) ||
            scaledHp > int.MaxValue)
        {
            throw new OverflowException("HP vượt giới hạn kiểu int.");
        }

        int hp = checked((int)Math.Round(
            scaledHp, MidpointRounding.AwayFromZero));

        int damage = checked(
            baseStats.Damage +
            checked(growth.DamagePerLevel * extraLevels));

        int xp = checked(
            baseStats.Xp +
            checked(growth.XpPerLevel * extraLevels));

        return new EnemyRuntimeStats(hp, damage, xp, baseStats.Speed);
    }
}
~~~

Lớp calculator **không kế thừa `MonoBehaviour`** và không dùng `UnityEngine`. Nó chỉ nhận dữ liệu và trả kết quả. Bằng cách dùng `checked` và kiểm tra giới hạn HP, đoạn mã **báo lỗi khi số học vượt khả năng biểu diễn** thay vì âm thầm tạo số âm hoặc wrap dữ liệu.

Quy tắc làm tròn `MidpointRounding.AwayFromZero` là một **quyết định thiết kế cân bằng**. Đừng thay đổi âm thầm khi bản phát hành đã lưu/đồng bộ chỉ số dựa trên quy tắc cũ; hãy ghi nhận thay đổi như một phiên bản balance nếu nó ảnh hưởng gameplay.

### 6.1. Bảng cân bằng minh họa

Giữ profile `g = 0,15`, `d = 2`, `x = 5` và Slime `HP_0 = 100`, `Damage_0 = 12`, `XP_0 = 20`:

| Cấp | HP tối đa | Damage/đòn | XP thưởng | Speed |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 100 | 12 | 20 | 3 |
| 2 | 115 | 14 | 25 | 3 |
| 3 | 130 | 16 | 30 | 3 |
| 4 | 145 | 18 | 35 | 3 |
| 5 | 160 | 20 | 40 | 3 |

Nếu yêu cầu của game là tăng trưởng **theo tỷ lệ nhân qua mỗi cấp**, bạn sẽ cần một công thức khác, ví dụ `HP_0 × (1 + g)^(L−1)`. Hai mô hình cho kết quả khác nhau ở các cấp cao; không trộn hai mô hình mà không có quyết định thiết kế.

## 7. Kết nối asset với state của một GameObject

Trên prefab, `MonoBehaviour` có nhiệm vụ đọc các asset đã cung cấp, chuyển chúng thành dữ liệu đầu vào cho calculator rồi **khởi tạo trạng thái riêng**. Ví dụ file **`EnemyAgent.cs`**:

~~~csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class EnemyAgent : MonoBehaviour
{
    private EnemyRuntimeStats stats;
    private int currentHp;
    private Transform target;
    private bool initialized;

    public bool IsInitialized => initialized;
    public int CurrentHp => currentHp;
    public int MaxHp => initialized ? stats.MaxHp : 0;
    public int AttackDamage => initialized ? stats.Damage : 0;

    public void Initialize(
        EnemyArchetype archetype,
        BalanceProfile balance,
        int level,
        Transform chaseTarget)
    {
        if (initialized)
        {
            throw new InvalidOperationException(
                "Instance đã được khởi tạo.");
        }

        if (archetype == null || balance == null ||
            chaseTarget == null)
        {
            throw new ArgumentException(
                "Thiếu archetype, balance hoặc target.");
        }

        var baseStats = new EnemyBaseStats(
            archetype.BaseHp,
            archetype.BaseDamage,
            archetype.BaseXp,
            archetype.MoveSpeed);

        var growth = new GrowthRules(
            balance.HpGrowthPerLevel,
            balance.DamagePerLevel,
            balance.XpPerLevel);

        stats = EnemyBalanceCalculator.Calculate(
            baseStats, growth, level);

        currentHp = stats.MaxHp;
        target = chaseTarget;
        initialized = true;
    }

    private void Update()
    {
        if (!initialized || currentHp <= 0 || target == null)
        {
            return;
        }

        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            stats.Speed * Time.deltaTime);
    }

    public bool TakeDamage(int amount)
    {
        if (!initialized || amount <= 0 || currentHp == 0)
        {
            return false;
        }

        currentHp = Math.Max(0, currentHp - amount);
        return currentHp == 0;
    }
}
~~~

Đối tượng này **sao chép chỉ số runtime** được tính khi spawn. Nếu chỉnh `BalanceProfile` trong lúc đã có enemy đang sống, ví dụ hiện tại **không tự cập nhật** chỉ số cũ: đó là chính sách *snapshot at spawn*. Nếu muốn cân bằng thay đổi trực tiếp trong một phiên chơi, cần thiết kế quy tắc cập nhật/khôi phục tỉ lệ HP rõ ràng; không nên tự áp dụng lẫn lộn.

**Vòng đời Unity cần chú ý:** prefab active có thể chạy `Awake` và `OnEnable` ngay trong `Instantiate`, **trước** khi caller gọi `Initialize`. Vì vậy các callback sớm của `EnemyAgent` không dựa vào `stats` hoặc `target` chưa được cung cấp; `Update` kiểm tra `initialized`. Nếu một component khác trên prefab bắt buộc có dữ liệu ngay ở `OnEnable`, hãy dùng chiến lược tạo prefab root **inactive**, gọi `Initialize` rồi mới `SetActive(true)`, đồng thời bảo đảm bước khởi tạo không yêu cầu `Awake` đã chạy.

Đoạn di chuyển bằng `Transform.position` chỉ để minh họa: nếu enemy có `Rigidbody` động, cần thiết kế cập nhật vận tốc/lực/`MovePosition` phù hợp trong chu kỳ vật lý, tránh ghi Transform tùy tiện mỗi frame.

## 8. Nội dung mở rộng: WaveDefinition tham chiếu EnemyArchetype

Khi các định nghĩa enemy đã là asset, một wave có thể trở thành **dữ liệu thành phần** thay vì một script riêng.

Tạo file **`WaveDefinition.cs`**:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public sealed class WaveSpawnEntry
{
    [SerializeField] private EnemyArchetype archetype;
    [SerializeField, Min(1)] private int count = 1;

    public EnemyArchetype Archetype => archetype;
    public int Count => count;
}

[CreateAssetMenu(
    fileName = "WaveDefinition",
    menuName = "GAME_UNITY/Balance/Wave")]
public sealed class WaveDefinition : ScriptableObject
{
    [SerializeField] private string waveId = "forest.wave03";
    [SerializeField, Min(1)] private int enemyLevel = 3;
    [SerializeField] private List<WaveSpawnEntry> entries =
        new List<WaveSpawnEntry>();

    public string WaveId => waveId;
    public int EnemyLevel => enemyLevel;
    public IReadOnlyList<WaveSpawnEntry> Entries => entries;

    private void OnValidate()
    {
        enemyLevel = Mathf.Max(1, enemyLevel);
        // Kiểm tra ID và entry tham chiếu thiếu bằng validation có chủ đích.
    }

    public List<string> GetValidationErrors()
    {
        var errors = new List<string>();

        if (string.IsNullOrWhiteSpace(waveId))
        {
            errors.Add("Wave ID không được rỗng.");
        }

        if (enemyLevel < 1)
        {
            errors.Add("EnemyLevel phải >= 1.");
        }

        if (entries == null || entries.Count == 0)
        {
            errors.Add("Wave phải có ít nhất một entry.");
            return errors;
        }

        for (int i = 0; i < entries.Count; i++)
        {
            WaveSpawnEntry entry = entries[i];
            if (entry == null || entry.Archetype == null ||
                entry.Count < 1)
            {
                errors.Add("Entry #" + i + " không hợp lệ.");
                continue;
            }

            if (string.IsNullOrWhiteSpace(entry.Archetype.ContentId))
            {
                errors.Add("Entry #" + i + " thiếu contentId.");
            }

            if (entry.Archetype.ViewPrefab == null)
            {
                errors.Add("Entry #" + i + " thiếu prefab.");
            }
        }

        return errors;
    }
}
~~~

Trong Unity, tạo asset `ForestWave03`; đặt `Wave ID = forest.wave03`, `Enemy Level = 3` rồi thêm các entry:

| Entry | Archetype | Số lượng | Cấp áp dụng |
| --- | --- | ---: | ---: |
| 1 | `enemy.slime` | 3 | 3 |
| 2 | `enemy.brute` | 1 | 3 |

`enemy.brute` là một **asset khác** cần tự tạo, ví dụ HP gốc 180, Damage gốc 9 và Speed 1,8. Nếu dùng cùng BalanceProfile, Brute cấp 3 có HP = 234, Damage = 13. Việc chọn ví dụ Brute này chỉ nhằm trình bày cách mở rộng, không áp đặt mọi game phải dùng các thông số đó.

**Lưu ý:** ví dụ `WaveDefinition` áp dụng **một cấp chung cho tất cả entry trong wave**. Nếu mỗi entry cần cấp riêng, hãy bổ sung field `levelOverride` với hợp đồng rõ ràng (ví dụ 0 nghĩa là dùng cấp wave). Khi thêm trường mới, cần xác định cách dữ liệu cũ được diễn giải.

### 8.1. Spawner đọc wave thay vì hardcode danh sách enemy

Tạo file **`WaveSpawner.cs`** và đặt trên GameObject trong Scene gameplay:

~~~csharp
using System;
using UnityEngine;

public sealed class WaveSpawner : MonoBehaviour
{
    [SerializeField] private WaveDefinition wave;
    [SerializeField] private BalanceProfile balance;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform enemyRoot;
    [SerializeField] private Transform playerTarget;

    [ContextMenu("Spawn Wave")]
    private void SpawnWave()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("Chỉ chạy Spawn Wave trong Play Mode.", this);
            return;
        }

        if (wave == null || balance == null ||
            spawnPoint == null || enemyRoot == null ||
            playerTarget == null)
        {
            Debug.LogError("Thiếu wave, balance hoặc phụ thuộc Scene.", this);
            return;
        }

        var errors = wave.GetValidationErrors();
        if (errors.Count != 0)
        {
            Debug.LogError(string.Join("; ", errors), this);
            return;
        }

        int spawnIndex = 0;

        foreach (WaveSpawnEntry entry in wave.Entries)
        {
            EnemyArchetype archetype = entry.Archetype;
            GameObject prefab = archetype.ViewPrefab;

            if (prefab.GetComponent<EnemyAgent>() == null)
            {
                Debug.LogError(
                    "Prefab thiếu EnemyAgent: " + archetype.ContentId,
                    this);
                continue;
            }

            for (int i = 0; i < entry.Count; i++)
            {
                Vector3 position = spawnPoint.position +
                    spawnPoint.right * (spawnIndex++ * 1.5f);

                GameObject instance = Instantiate(
                    prefab,
                    position,
                    spawnPoint.rotation,
                    enemyRoot);

                try
                {
                    EnemyAgent agent = instance.GetComponent<EnemyAgent>();
                    agent.Initialize(
                        archetype, balance,
                        wave.EnemyLevel, playerTarget);
                }
                catch (Exception exception)
                {
                    Debug.LogException(exception, this);
                    Destroy(instance);
                }
            }
        }
    }
}
~~~

Từ Inspector, người thiết kế chỉ cần chọn asset `WaveDefinition` khác để thay đổi cấu hình wave. Các ScriptableObject cung cấp **dữ liệu**, `EnemyBalanceCalculator` là **quy tắc**, còn `WaveSpawner` lo **tạo GameObject** và truyền dependency từ Scene.

Ví dụ này tạo toàn bộ enemy trong một lượt khi chọn menu, đặt cách nhau 1,5 đơn vị theo trục `spawnPoint.right`. Game thực có thể cần giới hạn số enemy cùng lúc, thời gian giữa các lượt xuất hiện, tránh spawn đè collider, chọn NavMesh point hợp lệ hoặc dùng pooling. Những vấn đề đó nên được thiết kế như **chính sách spawn** thay vì đưa ngược vào `EnemyArchetype`.

**Về Scene ownership:** truyền `enemyRoot` thuộc Scene gameplay làm parent giúp instance thuộc đúng Scene đó, hữu ích khi game tải nhiều Scene bằng `LoadSceneMode.Additive`. Nếu tạo root prefab không có parent, nơi sinh mặc định chịu ảnh hưởng của **active Scene**. Parent có Scale/Rotation khác mặc định cũng có thể ảnh hưởng hình dạng và vị trí của instance.

## 9. Cân bằng trò chơi: từ thông số đến chỉ số đo được

Thông số **HP +15%/cấp** chỉ có ý nghĩa khi gắn với mục tiêu trải nghiệm: người chơi phải mất bao lâu để hạ kẻ địch? Một wave có quá tải không? Phần thưởng có phù hợp mức khó không?

### 9.1. Một ví dụ tính thời gian hạ quái (TTK)

Giả sử Slime cấp 3 có **130 HP**. Người chơi gây **25 damage mỗi đòn**, đánh với tần suất **2 đòn/giây**, không trượt, không chí mạng và không bị gián đoạn.

~~~text
Số đòn cần: ceil(130 / 25) = 6 đòn
DPS lý thuyết: 25 × 2 = 50 damage/giây
TTK liên tục xấp xỉ: 130 / 50 = 2,6 giây
~~~

Mô hình đòn đánh rời rạc khác phép tính DPS liên tục. Nếu **đòn đầu tiên trúng ngay thời điểm t = 0**, các đòn tiếp theo cách nhau 0,5 giây, đòn thứ 6 trúng ở **t = 2,5 giây**. Nếu có thời gian ra đòn ban đầu, di chuyển, né tránh, animation hoặc trượt đòn, TTK thực tế sẽ khác.

**Không gộp sai chỉ số:** ba Slime cấp 3 có tổng HP danh nghĩa 390 và tổng Damage/đòn danh nghĩa 48, nhưng **không đồng nghĩa** chúng gây ngay 48 DPS, vì tần suất tấn công, phạm vi, thời gian di chuyển và số enemy đánh trúng cùng lúc chưa được xác định.

### 9.2. Chọn metric theo mục tiêu gameplay

| Mục tiêu thiết kế | Metric có thể theo dõi | Câu hỏi khi điều chỉnh |
| --- | --- | --- |
| Kẻ địch cơ bản hạ trong khoảng thời gian hợp lý | Median/p90 TTK theo loại enemy và cấp | HP tăng có kéo TTK vượt mục tiêu không? |
| Wave không gây đột biến khó bất thường | Tỷ lệ hoàn thành wave, số lần chết, lượng HP người chơi còn lại | Tăng số lượng hay tăng sát thương mới là nguyên nhân? |
| Các class/weapon có cơ hội sử dụng | Tỷ lệ lựa chọn, hiệu quả theo tình huống, mức tiêu hao tài nguyên | Có vũ khí luôn vượt trội mọi lựa chọn khác không? |
| Phần thưởng phù hợp rủi ro | XP/giây, XP/wave, số lần thử cần để mở cấp | Thưởng có tạo đường farm quá nhanh hoặc quá chậm không? |
| Trải nghiệm ổn trên thiết bị yếu | CPU frame time, GC Alloc, số GameObject cùng lúc | Nội dung wave mới có vượt ngân sách hiệu năng không? |

Trong quá trình đo, cố gắng giữ ổn định **điều kiện thử nghiệm**: cấp người chơi, vũ khí, độ khó, thiết bị và phiên bản cấu hình. Nếu thay đồng thời HP, tốc độ, số enemy và phần thưởng, khó xác định thay đổi nào tạo ra tác động.

### 9.3. Vòng lặp cân bằng có thể lặp lại

1. **Đặt mục tiêu cụ thể:** chẳng hạn Slime cấp 3 nên cần khoảng 5–7 đòn của vũ khí chuẩn, người chơi mới hoàn thành wave với tỷ lệ mong muốn.
2. **Chọn baseline:** ghi ID, phiên bản balance, chỉ số đầu vào, thiết bị và phương án thử.
3. **Thay một nhóm biến có lý do:** ví dụ thay `HpGrowthPerLevel` từ 0,15 lên 0,20.
4. **Tính trước tác động:** Slime cấp 3 sẽ có HP = 140 thay vì 130; với 25 damage/đòn vẫn cần 6 đòn, nên khác biệt có thể không hiện rõ trong tình huống đó.
5. **Chạy kiểm thử tự động và chơi thử:** đối chiếu TTK thực tế, tỷ lệ hoàn thành và tác động tới hiệu năng.
6. **Ghi lại quyết định:** lưu bộ thông số, lý do và kết quả để dễ rollback hoặc so sánh các phiên bản nội dung.

**Bẫy cân bằng:** thay đổi từ 130 lên 140 HP có thể trông lớn trên bảng số, nhưng vì cả hai đều cần 6 đòn 25 damage, người chơi ở tình huống này không thấy khác biệt về **số đòn hạ**. Vì vậy phải chọn metric gần với cảm giác gameplay, không chỉ nhìn tỷ lệ tăng của một con số.

## 10. Validation dữ liệu trước khi đóng gói bản build

Một game có hàng trăm asset cần quy tắc kiểm tra **cả giá trị trong từng asset** lẫn **quan hệ giữa các asset**.

| Kiểm tra | Ví dụ lỗi | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| ID không rỗng, duy nhất | Hai archetype đều có `enemy.slime` | Save hoặc hệ lookup có thể chọn sai nội dung |
| Tham chiếu bắt buộc tồn tại | `ViewPrefab` null; wave entry thiếu archetype | Spawn lỗi ở runtime |
| Prefab có component cần dùng | `EnemyAgent` bị xóa khỏi prefab | Khởi tạo không thể chạy |
| Miền giá trị hợp lệ | HP = 0, damage âm, tốc độ NaN | AI/hệ combat hoạt động bất thường |
| Giới hạn quy tắc và level | `EnemyLevel` quá lớn làm tràn `int` | Kết quả tính sai hoặc exception |
| Chuỗi phụ thuộc hợp lệ | Wave tham chiếu asset đã xóa | Nội dung không hoạt động dù asset wave còn |
| Cấu hình runtime & build | Scene/asset không được đóng gói theo cơ chế tải | Chạy trong Editor nhưng lỗi ở bản build |
| Tương thích dữ liệu cũ | Đổi ID nội dung mà không migration | Save cũ không tìm lại vật phẩm/kẻ địch |

`WaveDefinition.GetValidationErrors()` ở trên là bước kiểm tra **từng wave**. Với một catalog lớn, cần thêm bước kiểm tra **toàn bộ asset** để bắt ID trùng và kiểm tra tham chiếu chéo. Có thể triển khai bằng Editor tooling/AssetDatabase và chạy trong CI; mã runtime **không nên phụ thuộc namespace `UnityEditor`**.

Để validation nhanh mà không tải/Instantiate mọi prefab, có thể kiểm tra reference trong Editor. Các test tích hợp quan trọng vẫn nên Instantiate một số prefab đại diện trong PlayMode để xác minh component, callback, collider và Scene ownership.

### 10.1. Quy ước khi đặt ID

- `enemy.slime`, `enemy.brute`: ID mô tả loại nội dung, không mô tả instance.
- `forest.wave03`: ID mô tả một wave cụ thể trong nội dung.
- `enemy.slime.blue`: biến thể có định danh riêng nếu thực sự là nội dung khác, cần được tham chiếu/lưu độc lập.

**Không dùng index mảng làm định danh lưu tiến trình:** nếu `enemy[2]` là Slime hôm nay, thêm một asset mới ở vị trí đầu mảng có thể khiến `enemy[2]` trỏ sang Brute ở bản cập nhật sau. **Không đổi ID tùy tiện khi đổi tên hiển thị**; tên hiển thị còn có thể được bản địa hóa theo ngôn ngữ.

## 11. Save data và phiên bản schema

**Dữ liệu asset** và **dữ liệu save** không có cùng mục đích. Prefab/ScriptableObject là định nghĩa nội dung được đưa vào bản build hoặc hệ quản lý asset; save chỉ nên chứa **những thông tin cần khôi phục tiến trình**, cùng các **ID** đủ để liên kết trở lại định nghĩa phù hợp.

Ví dụ một DTO đơn giản, file **`SaveData.cs`**:

~~~csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class SaveData
{
    public int schemaVersion = 2;
    public int playerLevel = 1;
    public string currentWaveId = "";
    public List<EnemySaveRecord> enemies =
        new List<EnemySaveRecord>();
}

[Serializable]
public sealed class EnemySaveRecord
{
    public string archetypeId;
    public int level;
    public int currentHp;
    public float positionX;
    public float positionY;
    public float positionZ;
}
~~~

Ví dụ chuyển dữ liệu thành chuỗi JSON bằng công cụ tích hợp của Unity:

~~~csharp
using UnityEngine;

public static class SaveJson
{
    public static string Serialize(SaveData data)
    {
        return JsonUtility.ToJson(data, prettyPrint: true);
    }

    public static SaveData Deserialize(string json)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            throw new System.ArgumentException(
                "JSON không được rỗng.", nameof(json));
        }

        SaveData data = JsonUtility.FromJson<SaveData>(json);
        if (data == null)
        {
            throw new System.InvalidOperationException(
                "Không khôi phục được dữ liệu save.");
        }

        // Cần validation/migration theo version trước khi sử dụng.
        return data;
    }
}
~~~

`JsonUtility` tuân theo các quy tắc Unity serialization: chủ yếu làm việc với **field được hỗ trợ**, không tự serialize các property C# thông thường hoặc `Dictionary<TKey,TValue>`. Ví dụ DTO là class được đánh dấu `[Serializable]`; không cố lưu trực tiếp GameObject/`Transform` runtime qua một tham chiếu trong JSON rồi mong nó hoạt động sau khi mở lại game.

**Dữ liệu không đáng tin không được đưa thẳng vào gameplay:** sau `Deserialize` cần kiểm tra `schemaVersion`, `level`, `currentHp`, ID có trong catalog hay không và tọa độ có hữu hạn hay không. Game có thể lưu dữ liệu xuống file trong `Application.persistentDataPath` với xử lý lỗi I/O; ví dụ ở đây chỉ minh họa **schema và serialization**, chưa triển khai chính sách ghi file an toàn.

### 11.1. Tại sao cần migration?

Giả sử phiên bản save v1 dùng trường `enemyTypeName = "Slime"`, nhưng v2 dùng `archetypeId = "enemy.slime"`. Nếu đơn giản xóa trường cũ, save v1 có thể mất thông tin loại kẻ địch. Quy trình hợp lý là:

1. Đọc `schemaVersion`.
2. Nếu là v1, chuyển `enemyTypeName` qua **bảng ánh xạ có kiểm soát** sang `archetypeId`.
3. Kiểm tra dữ liệu sau chuyển đổi và xử lý ID không còn tồn tại bằng chính sách rõ ràng.
4. Lưu lại với `schemaVersion = 2` khi đã chuyển thành công.

Đừng chỉ đổi tên asset và cho rằng tất cả save trước đó tự tìm được asset mới. Nếu giá trị balance được tính lại sau khi load, cũng cần xác định chính sách **giữ nguyên currentHP tuyệt đối**, **giữ tỷ lệ HP** hay **đặt lại đầy máu** khi MaxHP thay đổi qua bản vá.

## 12. Cấu trúc dự án và quản trị nội dung

Một cách tổ chức tương đối rõ ràng trong Unity:

~~~text
Assets/
  Game/
    Data/
      Balance/
        StandardBalance.asset
      Enemies/
        Slime.asset
        Brute.asset
      Waves/
        ForestWave03.asset
    Prefabs/
      Enemies/
        Slime.prefab
        Brute.prefab
    Scripts/
      Data/
        EnemyArchetype.cs
        BalanceProfile.cs
        WaveDefinition.cs
      Domain/
        EnemyBalanceCalculator.cs
      Runtime/
        EnemyAgent.cs
        WaveSpawner.cs
      Save/
        SaveData.cs
    Tests/
      EditMode/
        EnemyBalanceCalculatorTests.cs
      PlayMode/
        EnemySpawnTests.cs
~~~

Cấu trúc thư mục là gợi ý, không phải yêu cầu bắt buộc của Unity. Cần thống nhất cách đặt tên, ai có quyền chỉnh nội dung, quy trình review và các giá trị baseline. Với những team lớn, một bảng dữ liệu bên ngoài có thể được import thành asset, nhưng nên có **một pipeline rõ ràng** để tránh chỉnh cùng một giá trị ở hai nguồn khác nhau rồi ghi đè lẫn nhau.

Nếu dự án có nhiều asset tải theo nhu cầu, có thể quản lý bằng **Addressables** hoặc cơ chế tương ứng. `EnemyArchetype` có tham chiếu trực tiếp tới prefab như ví dụ sẽ tham gia quan hệ phụ thuộc asset của Unity; cách đóng gói và tải phụ thuộc build/Addressables configuration. Khi cần stream nội dung lớn, có thể dùng tham chiếu tài nguyên theo ID/`AssetReference` phù hợp và kiểm soát **load, release, duplicate dependency**. Đừng đưa thao tác tải asset nặng vào hàm calculator chạy mỗi frame.

**Bản địa hóa:** `contentId` phải là khóa ổn định; tên hiển thị và mô tả cho người chơi nên đi qua dữ liệu localization thay vì làm ID phụ thuộc ngôn ngữ. **Phiên bản dữ liệu cân bằng:** khi cập nhật chỉ số ảnh hưởng save hoặc trận đang chạy, cần xác định snapshot policy và quy tắc đồng bộ giữa những hệ thống dùng chung dữ liệu.

## 13. Kiểm thử công thức và tính nhất quán

### 13.1. EditMode test cho bộ tính chỉ số

Đặt test trong test assembly **EditMode** được cấu hình với Unity Test Framework/NUnit. File **`EnemyBalanceCalculatorTests.cs`**:

~~~csharp
using System;
using NUnit.Framework;

public sealed class EnemyBalanceCalculatorTests
{
    private static EnemyBaseStats Slime()
    {
        return new EnemyBaseStats(
            hp: 100, damage: 12, xp: 20, speed: 3f);
    }

    private static GrowthRules Standard()
    {
        return new GrowthRules(
            hpPerLevel: 0.15f,
            damagePerLevel: 2,
            xpPerLevel: 5);
    }

    [Test]
    public void LevelOne_UsesBaseStats()
    {
        EnemyRuntimeStats stats =
            EnemyBalanceCalculator.Calculate(Slime(), Standard(), 1);

        Assert.AreEqual(100, stats.MaxHp);
        Assert.AreEqual(12, stats.Damage);
        Assert.AreEqual(20, stats.Xp);
        Assert.AreEqual(3f, stats.Speed);
    }

    [Test]
    public void LevelThree_UsesLinearGrowth()
    {
        EnemyRuntimeStats stats =
            EnemyBalanceCalculator.Calculate(Slime(), Standard(), 3);

        Assert.AreEqual(130, stats.MaxHp);
        Assert.AreEqual(16, stats.Damage);
        Assert.AreEqual(30, stats.Xp);
    }

    [Test]
    public void InvalidLevel_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => EnemyBalanceCalculator.Calculate(
                Slime(), Standard(), 0));
    }

    [Test]
    public void ExtremeDamageGrowth_ThrowsOverflow()
    {
        var growth = new GrowthRules(
            hpPerLevel: 0f,
            damagePerLevel: int.MaxValue,
            xpPerLevel: 0);

        Assert.Throws<OverflowException>(
            () => EnemyBalanceCalculator.Calculate(
                Slime(), growth, 3));
    }
}
~~~

Các test này kiểm tra các mốc **cấp 1, cấp 3, level không hợp lệ và tràn số học**. Không cần `GameObject` hoặc Scene: đây là lợi ích trực tiếp của việc giữ công thức trong class C# thuần.

### 13.2. Test dữ liệu và tích hợp

Ngoài công thức, dự án cần những lớp kiểm tra khác:

| Loại kiểm tra | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Editor validation | Asset đúng miền giá trị và reference | ID duy nhất; mọi Wave entry có archetype, prefab |
| EditMode rules test | Tính toán cân bằng ổn định | Slime cấp 3 = 130 HP / 16 Damage |
| PlayMode prefab test | Script/component và vòng đời khởi tạo | Instantiate Slime, `Initialize` rồi kiểm tra `MaxHp` |
| Save migration test | Dữ liệu phiên bản cũ được chuyển đúng | v1 “Slime” -> v2 “enemy.slime” |
| Build/device profiling | Đảm bảo nội dung mới không phá ngân sách tài nguyên | Một wave 50 enemy có CPU frame time/GC theo giới hạn dự án |

Với test prefab thật, hãy kiểm tra cả **component bắt buộc, Collider, Animator, vật liệu, trạng thái active, Scene sở hữu**, vì test công thức không thể bắt lỗi thiếu component hoặc sai prefab reference.

## 14. Bài thực hành: mở rộng một wave bằng dữ liệu

**Mục tiêu:** tạo các asset dữ liệu, sử dụng một bộ quy tắc chung, dự đoán chỉ số và thêm nội dung mới mà không tạo thêm một lớp C# xử lý riêng.

### Chuẩn bị

1. Tạo `StandardBalance.asset` với `HpGrowthPerLevel = 0.15`, `DamagePerLevel = 2`, `XpPerLevel = 5`.
2. Tạo `Slime.asset` với ID `enemy.slime`, HP gốc 100, Damage gốc 12, Speed 3, XP gốc 20.
3. Tạo `Brute.asset` với ID `enemy.brute`, HP gốc 180, Damage gốc 9, Speed 1,8 và XP gốc 40.
4. Tạo hai prefab đơn giản `Slime.prefab` và `Brute.prefab`, mỗi prefab có component `EnemyAgent` trên root, rồi gán vào asset archetype tương ứng.
5. Tạo `ForestWave03.asset` với `Wave ID = forest.wave03`, cấp enemy = 3; thêm **3 Slime + 1 Brute**.
6. Trong Scene 3D thử nghiệm, tạo `EnemyRoot` với Transform mặc định, `SpawnPoint` và `PlayerTarget`. Gắn `WaveSpawner` lên một Empty GameObject rồi cấu hình đầy đủ các trường.

### Yêu cầu

1. **Chưa bấm Play:** tự tính chỉ số của Slime cấp 3 và Brute cấp 3 theo công thức trong bài; điền HP, Damage, XP, Speed vào bảng kết quả.
2. Chạy `EnemyBalanceCalculatorTests` trong EditMode, xác nhận test cho cấp 1 và 3 qua.
3. Trong Play Mode, gọi `Spawn Wave`. Kiểm tra có **4 instance** trong `EnemyRoot` (giả định tất cả prefab/dependency hợp lệ) và mỗi instance dùng chỉ số theo archetype riêng.
4. Xem `wave.GetValidationErrors()` hoặc thêm một entry cố ý thiếu archetype để kiểm tra validation từ chối dữ liệu không hợp lệ. Khôi phục dữ liệu sau khi thử.
5. Thêm loại `enemy.scout` bằng **asset mới + prefab mới** có HP gốc 70, Damage gốc 7, Speed 4,2, XP gốc 15; thêm **2 Scout** vào wave. Không tạo một `ScoutBalanceCalculator` hay sao chép `EnemyAgent`.
6. Chỉnh `HpGrowthPerLevel` từ **0,15 thành 0,20**, rồi **dừng Play Mode và tạo lại các instance** để kết quả snapshot theo profile mới. Đối chiếu HP Slime cấp 3 trước/sau thay đổi.
7. Khôi phục `HpGrowthPerLevel = 0.15`, lưu asset và Scene; ghi lại những dữ liệu nào thuộc asset, instance và save.

### Bảng tự đối chiếu

Với profile ban đầu:

| Loại enemy cấp 3 | HP tối đa | Damage/đòn | XP | Speed |
| --- | ---: | ---: | ---: | ---: |
| Slime (100/12/20/3) | 130 | 16 | 30 | 3 |
| Brute (180/9/40/1,8) | 234 | 13 | 50 | 1,8 |
| Scout (70/7/15/4,2) | 91 | 11 | 25 | 4,2 |

Khi chuyển `HpGrowthPerLevel` thành **0,20** và tạo instance mới:

~~~text
Slime cấp 3: 100 × (1 + 0.20 × 2) = 140 HP
Brute cấp 3: 180 × (1 + 0.20 × 2) = 252 HP
Scout cấp 3:  70 × (1 + 0.20 × 2) =  98 HP
~~~

Các chỉ số Damage, XP, Speed không đổi trong phép thử này. Nếu bạn **sửa profile khi các instance đã chạy**, ví dụ `EnemyAgent` chỉ lấy snapshot khi `Initialize`, nên những enemy cũ vẫn giữ HP tối đa ban đầu. Đây là hành vi có chủ ý theo thiết kế ví dụ.

**Câu hỏi tự kiểm tra:**

1. **Vì sao không sửa `CurrentHp` trực tiếp trên ScriptableObject?** Vì nhiều instance dùng chung asset; trạng thái gameplay cần riêng mỗi instance.
2. **Có nên lưu trực tiếp `Transform` của enemy vào SaveData JSON?** Không. Lưu ID, tọa độ và state cần thiết, rồi tái tạo/ghép tham chiếu khi load.
3. **Nếu thêm Scout vào wave cần sửa công thức không?** Không, miễn Scout tuân theo cùng quy tắc; chỉ thêm asset/prefab và entry dữ liệu.
4. **Vì sao `forest.wave03` tốt hơn index 2 trong mảng?** ID bền vững khi danh sách đổi thứ tự; index dễ sai khi thêm/xóa nội dung.
5. **HP tăng 10 điểm có chắc làm enemy khó thấy rõ hơn không?** Chưa chắc; cần đối chiếu ngưỡng số đòn cần, TTK và hành vi thực tế.
6. **Tại sao chỉ test công thức là chưa đủ?** Vì thiếu prefab/component, ID trùng, Scene ownership và lỗi serialization vẫn có thể xảy ra.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Chỉnh HP trên Inspector nhưng gameplay không đổi | Script đang dùng hằng số hardcode hoặc giữ snapshot cũ | Tính từ asset qua một calculator; tạo lại instance hoặc có chính sách refresh |
| Hai enemy giảm máu cùng lúc dù chỉ một bị đánh | `CurrentHp` nằm trên asset dùng chung | Đưa state về instance riêng |
| Thêm enemy mới phải copy thêm nhiều script | Quy tắc gắn vào tên/loại enemy trong code | Dùng archetype + dữ liệu, rule chung và component tái sử dụng |
| Wave không sinh được đối tượng | Entry thiếu prefab/component hoặc số lượng sai | Validation trước Play/build; log lỗi có ID/entry |
| Save cũ load sai loại enemy | ID nội dung thay đổi hoặc lưu index trong mảng | Dùng ID ổn định, có migration dữ liệu |
| HP thành âm ở cấp rất cao | Tràn số nguyên hoặc thiếu kiểm tra miền dữ liệu | Dùng `checked`/guard và giới hạn level hợp lý |
| Chỉnh HP 15% mà TTK không thay đổi | Ngưỡng số đòn hạ không đổi | Đo cả hits-to-kill, TTK thực tế và trải nghiệm người chơi |
| `JsonUtility` bỏ qua field cần lưu | Field/property không được Unity serializer hỗ trợ | Dùng DTO `[Serializable]` với field hỗ trợ và test round-trip |
| Build thiếu prefab dù Editor có asset | Cơ chế đóng gói/tải asset chưa được cấu hình đúng | Kiểm tra dependency build/Addressables và test bản build |
| Prefab spawn trong Scene không đúng | Active Scene hoặc parent không khớp nơi cần sở hữu | Cấp parent thuộc Scene gameplay hoặc chọn Scene đích rõ ràng |
| FPS giảm khi thêm hàng trăm enemy | Số lượng GameObject, AI, animation, collider, spawn/GC tăng | Dùng Unity Profiler; giới hạn spawn, pooling hoặc tối ưu hệ thống có số đo |

## Ghi nhớ

**Thiết kế dữ liệu để cân bằng và mở rộng nội dung** bắt đầu bằng tách **cấu hình asset**, **quy tắc tính**, **state runtime**, **save data** và **số liệu đo**. `ScriptableObject` phù hợp cho định nghĩa kẻ địch, profile cân bằng và wave; `[Serializable]` phù hợp với dữ liệu lồng/DTO; một calculator C# thuần bảo đảm tất cả instance áp dụng cùng công thức. Dùng **ID nội dung bền vững**, validation và versioning để nội dung mới không làm hỏng dữ liệu cũ. Khi tối ưu cân bằng, đối chiếu **ngưỡng số đòn, TTK, tỷ lệ hoàn thành** và đo **CPU/Memory/GC** trên thiết bị đích; thông số chỉ hữu ích khi gắn với trải nghiệm có thể kiểm chứng.
