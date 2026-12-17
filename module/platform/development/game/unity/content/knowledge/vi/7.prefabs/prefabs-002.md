# Sử dụng Prefab Mode để chỉnh sửa tài nguyên tái sử dụng trong Unity

> **Chương:** Prefab  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Prefab Asset**, **Prefab Instance**, **Prefab Mode**, **override**, **nested prefab** và **Prefab Variant**.
2. Mở một prefab trong **Prefab Mode in Isolation** hoặc **Prefab Mode in Context**, biết khi nào nên dùng mỗi chế độ.
3. Chỉnh cấu trúc GameObject, component, field được serialize và tham chiếu bên trong prefab, rồi lưu/kiểm tra thay đổi đúng cách.
4. Dự đoán thay đổi nào sẽ áp dụng cho **mọi instance** và thay đổi nào chỉ là **override của một instance**.
5. Duy trì khả năng tái sử dụng qua các scene bằng cách tránh tham chiếu phụ thuộc scene, lạm dụng override hoặc phá liên kết prefab.
6. Kiểm chứng prefab qua C#, Play Mode, scene khác và **player build trên thiết bị đích** trước khi chấp nhận thay đổi.

## 1. Vì sao cần Prefab Mode?

Trong một trò chơi Unity, các đối tượng như kẻ địch, vật phẩm, đạn, hiệu ứng, giao diện hoặc thiết bị tương tác thường được dùng nhiều lần. Mỗi đối tượng có thể bao gồm nhiều GameObject con, `Transform`, `Renderer`, `Collider`, `AudioSource`, `ParticleSystem` và script C# kế thừa `MonoBehaviour`. Sao chép rồi chỉnh từng đối tượng trong scene khiến chúng nhanh chóng có cấu hình khác nhau, khó sửa lỗi và khó cập nhật đồng loạt.

**Prefab** đóng gói một cây GameObject cùng các component và dữ liệu đã được serialize thành **asset tái sử dụng**. Một scene hoặc một hệ thống spawn có thể tạo nhiều **instance** từ asset đó. Khi sửa asset gốc, các instance còn liên kết thường nhận thay đổi tương ứng, ngoại trừ phần đã được override hoặc bị chi phối bởi cấu trúc kế thừa khác.

**Prefab Mode** là môi trường chỉnh sửa nội dung của prefab asset trong Unity Editor. Nó giúp tập trung vào cấu trúc có thể tái sử dụng: thêm/sửa child, component, giá trị cấu hình và reference thuộc prefab. Người học cần phân biệt rất rõ:

- **Sửa prefab asset trong Prefab Mode:** thay đổi định nghĩa dùng chung; có thể lan tới nhiều scene và instance.
- **Sửa prefab instance trong scene:** thường tạo **instance override**; chỉ instance đó khác với giá trị từ asset, trừ khi chủ động Apply.
- **Sửa Prefab Variant:** thay đổi riêng của biến thể, vẫn thừa hưởng từ prefab cơ sở ở những phần chưa override.

Ví dụ một prefab `EnemyBase` có `maxHealth = 100`; scene A có ba enemy. Nếu sửa `maxHealth` của **asset** thành `120`, instance không override giá trị này sẽ nhận `120`. Nếu enemy thứ nhất đã override thành `180`, nó vẫn giữ `180`. Hiểu điều này trước khi nhấn Save, Apply hay Revert giúp tránh lỗi lan sang nhiều scene.

## 2. Sơ đồ quan hệ giữa asset và instance

```text
Assets/Prefabs/EnemyBase.prefab              ← Định nghĩa tái sử dụng
  EnemyBase
  ├── VisualRoot
  ├── HitVFX
  └── Collider + EnemyUnit (maxHealth = 100)
           │
           ├── Scene_A / Enemy_01            ← Instance: không override máu
           ├── Scene_A / Enemy_02            ← Instance: override máu = 180
           └── Scene_B / Enemy_03            ← Instance: không override máu

Sửa asset: maxHealth 100 -> 120
  Enemy_01 = 120
  Enemy_02 = 180   (giữ override)
  Enemy_03 = 120
```

Bảng thuật ngữ:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Prefab Asset** | Tài nguyên trên ổ đĩa chứa cấu trúc và cấu hình dùng lại. | `Assets/Prefabs/EnemyBase.prefab`. |
| **Prefab Instance** | Đối tượng được đặt trong scene hoặc tạo runtime từ asset, giữ liên kết tới asset khi còn là instance trong Editor. | `Enemy_01` trong scene `Arena`. |
| **Prefab Mode** | Chế độ Editor để chỉnh **nội dung prefab asset**. | Mở `EnemyBase.prefab` và thêm child `HitVFX`. |
| **Property override** | Instance có giá trị một thuộc tính khác giá trị kế thừa. | `Enemy_02.maxHealth = 180`. |
| **Added/removed component hoặc GameObject override** | Thêm/bớt component hay child trên instance mà không trực tiếp sửa asset gốc. | Thêm một hiệu ứng riêng trên enemy trong scene. |
| **Nested Prefab** | Một prefab chứa instance của prefab khác. | `EnemyBase` chứa prefab `HealthBarWorld`. |
| **Prefab Variant** | Prefab kế thừa prefab cơ sở, lưu những thay đổi riêng. | `EnemyElite` dựa trên `EnemyBase` với máu và model riêng. |
| **Unpack** | Chuyển một prefab instance thành GameObject thông thường, làm mất liên kết prefab ở cấp được unpack. | Một cấu trúc đặc biệt không còn kế thừa asset cũ. |

Prefab là công cụ **tái sử dụng cấu trúc và cấu hình**, không mặc nhiên là cơ chế tiết kiệm mọi chi phí runtime. Tạo hàng nghìn instance bằng `Instantiate` vẫn có chi phí GameObject, component, script, physics, renderer và bộ nhớ tương ứng.

## 3. Hai cách mở Prefab Mode

Unity cho phép chỉnh prefab trong không gian tách riêng hoặc xem cùng bối cảnh scene. Tên menu cụ thể có thể khác giữa các phiên bản Editor; trọng tâm là biết **đang chỉnh asset nào**, **context nào đang hiển thị**, và **nội dung nào được lưu**.

### 3.1. Prefab Mode in Isolation

Đây là lựa chọn phù hợp khi muốn chỉnh cấu trúc prefab **độc lập với scene cụ thể**, chẳng hạn thêm `HitVFX`, đổi collider, cập nhật script, đổi material hoặc đặt lại hierarchy.

Cách làm thông thường:

1. Trong cửa sổ **Project**, tìm prefab asset (ví dụ `Assets/Prefabs/EnemyBase.prefab`).
2. **Double-click** prefab asset để mở Prefab Mode. Một số giao diện cho phép mở từ dấu mũi tên trên prefab instance trong Hierarchy hoặc menu **Open**.
3. Nhìn breadcrumb/tiêu đề ở phía trên cửa sổ **Hierarchy** để xác nhận đang ở Prefab Mode và đúng asset `EnemyBase`.
4. Kiểm tra GameObject root và các child, chỉnh component trong **Inspector** hoặc thêm/bớt child.
5. Lưu theo chế độ **Auto Save** đang bật/tắt; kiểm tra trạng thái thay đổi rồi rời Prefab Mode bằng breadcrumb/nút Back.
6. Trở lại scene và kiểm tra các instance liên kết có nhận đúng thay đổi.

Trong Isolation, bạn nhìn và chỉnh phạm vi prefab mà không cần một scene gameplay hoàn chỉnh. Mọi reference quan trọng bên trong asset nên trỏ tới **child/component của chính prefab** hoặc tới những **asset dùng chung** được Unity hỗ trợ serialize (material, sprite, audio clip, `ScriptableObject`...). Đừng thiết kế prefab bắt buộc phải giữ tham chiếu trực tiếp đến một GameObject chỉ tồn tại trong scene `Arena`.

### 3.2. Prefab Mode in Context

Chế độ này hữu ích khi cần nhìn **scene xung quanh** để đặt vị trí child, kiểm tra kích cỡ model, socket vũ khí, vùng tương tác hoặc tương quan với môi trường. Có thể mở từ một instance trong scene bằng thao tác **Open in Context** (nơi xuất hiện tùy phiên bản Editor).

- **Prefab vẫn là đối tượng đang chỉnh.** Scene hiển thị giúp quan sát, không biến mọi object khác trong scene thành nội dung của prefab.
- Context thường là nơi prefab instance được mở. Trước khi sửa, kiểm tra tên prefab ở breadcrumb và các đối tượng đang được phép chọn/chỉnh.
- Những thay đổi lưu trong asset có thể ảnh hưởng các instance của prefab **ở scene khác**, dù bạn đang nhìn thấy một instance trong scene hiện tại.
- Một reference tới object của scene không trở thành một reference prefab asset hợp lệ chỉ vì cả hai cùng hiển thị trong cửa sổ Scene. Hãy truyền dependency từ scene cho instance bằng `[SerializeField]`, bootstrap, spawner hoặc API khởi tạo.

**Ví dụ chọn chế độ:** cập nhật collider của enemy cho đúng model dùng trên mọi bản đồ → Isolation; căn chỉnh `WeaponSocket` của một prefab vũ khí so với tay nhân vật trong scene đang dựng → In Context, sau đó thử ở scene khác để bảo đảm offset không chỉ phù hợp một animation.

### 3.3. Mẹo tránh chỉnh nhầm

| Khi nhìn Editor | Điều cần xác nhận |
| --- | --- |
| Hierarchy đang chỉ chứa root prefab và child của nó | Có thể đang ở Prefab Mode; xem breadcrumb để biết đúng asset. |
| Đang chọn prefab instance trong scene bình thường | Chỉnh field có thể tạo **override** trên instance thay vì thay asset. |
| Nhìn thấy scene mờ/xung quanh khi mở prefab | Có thể đang ở **In Context**; đối tượng scene bên ngoài không thuộc asset. |
| Inspector hiển thị thông tin Overrides/Apply/Revert | Đang thao tác trên instance/ranh giới kế thừa; phải xác định đích trước khi áp dụng. |
| Một field thay đổi trong Play Mode | Không mặc nhiên là chỉnh sửa thiết kế hợp lệ; prefab asset được sửa trực tiếp trong Editor có thể có tác động lâu dài. |

## 4. Lưu thay đổi: Auto Save, Save, Apply và Revert

### 4.1. Auto Save trong Prefab Mode

Prefab Mode có cơ chế **Auto Save** để lưu sửa đổi của prefab asset. Khi Auto Save được bật, thay đổi được lưu tự động theo quy trình Editor; khi tắt, bạn cần dùng thao tác **Save** trong Prefab Mode trước khi thoát hoặc giải quyết thông báo nhắc lưu nếu xuất hiện.

Thực hành an toàn:

1. Xem trạng thái **Auto Save** trước khi chỉnh prefab quan trọng.
2. Chỉnh **một nhóm thay đổi có mục đích**, ví dụ thêm `HitVFX` và kéo reference vào script.
3. Kiểm tra Hierarchy, component, prefab link và Scene view; lưu prefab asset.
4. Thoát Prefab Mode, quay lại scene kiểm tra các instance.
5. Xem diff trong version control của file `.prefab` và `.meta` liên quan.

Không giả định thao tác Ctrl+S trong mọi chế độ có cùng ý nghĩa: khi đang sửa scene bình thường, nó lưu scene; trong Prefab Mode, nơi lưu chính là prefab asset đang mở. Tên nút và chi tiết Auto Save có thể thay đổi theo Unity Editor.

### 4.2. Apply/Revert dành cho override của instance

Chỉnh `Enemy_02.maxHealth` từ `100` thành `180` trong scene là **instance override**. Nó không đồng nghĩa đã thay `EnemyBase.prefab`.

- **Revert** một override: bỏ giá trị riêng của instance để kế thừa lại từ nguồn tương ứng; không phải “Undo mọi thao tác” theo nghĩa lịch sử chỉnh sửa.
- **Apply** một override: ghi thay đổi từ instance lên **đích prefab asset/variant được chọn**, có thể ảnh hưởng nhiều instance khác.
- **Apply All / Revert All**: tác động rộng hơn một property, cần xem danh sách override trước khi chọn.

Nếu chỉ muốn `Enemy_02` mạnh hơn, **giữ override** hoặc tạo Prefab Variant nếu đây là loại enemy dùng lại ở nhiều scene. Nếu muốn **tất cả enemy cơ sở** mạnh hơn, chỉnh asset trong Prefab Mode hoặc Apply thay đổi có chủ đích lên đúng asset.

**Lưu ý về root Transform:** vị trí/rotation của root prefab instance trong scene thường là những thông số riêng cho vị trí đặt instance; Unity xử lý một số thuộc tính này như *default overrides*. Không dùng việc Apply toàn bộ để “đồng bộ vị trí trong scene” khi chưa kiểm tra danh sách property và hành vi Unity ở phiên bản đang sử dụng.

### 4.3. Quy trình quyết định sửa ở đâu

```text
Cần thay đổi một GameObject/component
                 |
                 v
     Thay đổi có dùng chung không?
             /           \
           Có            Không
           |               |
    Mở Prefab Mode     Chỉnh instance
    sửa asset gốc      tạo override cục bộ
           |               |
     Kiểm tra mọi      Chỉ cần lặp lại ở
     instance liên kết  nhiều scene?
                           /    \
                         Có     Không
                         |        |
                   Xét Variant   Giữ override
                 hoặc prefab riêng
```

Sơ đồ là gợi ý thiết kế. Với nested prefab hoặc Prefab Variant, trước khi Apply cần xác định **đúng tầng kế thừa** mà thay đổi nên đi vào.

## 5. Thực hành có hướng dẫn: tạo và chỉnh prefab kẻ địch

Ví dụ dùng một enemy 3D đơn giản để tập trung vào Prefab Mode. Nhóm có thể thay mesh bằng sprite, thay physics 3D bằng 2D hoặc bỏ VFX theo nhu cầu. Các giá trị chỉ là **dữ liệu minh họa**, không phải thông số hiệu năng hay cân bằng thật của trò chơi.

### 5.1. Tạo đối tượng nguồn trong scene

1. Tạo một GameObject `EnemyBase` ở scene thử nghiệm.
2. Thêm một child `VisualRoot` chứa mesh hoặc model; thêm `HitVFX` chứa `ParticleSystem` (có thể tắt tính năng Play On Awake trong Inspector).
3. Thêm `Collider` thích hợp vào root. Chỉ thêm `Rigidbody` nếu gameplay/physics yêu cầu; cần xem quy tắc collider và Rigidbody của Unity 3D/2D.
4. Gắn script `EnemyUnit` ở phần tiếp theo vào root, kéo reference của child `HitVFX` vào field tương ứng.
5. Kiểm tra `Transform` của root, model, collider và effect anchor; giữ các quan hệ cha–con có ý nghĩa.

Hierarchy đề xuất:

```text
EnemyBase
├── VisualRoot
│   └── Model
├── HitVFX
└── DetectionAnchor
```

`DetectionAnchor` chỉ là điểm quy chiếu để sau này gắn logic hoặc VFX; không bắt buộc phải có collider riêng. Tránh tạo quá nhiều Empty GameObject không có trách nhiệm rõ.

### 5.2. Script `EnemyUnit.cs` — cấu hình từ prefab, trạng thái ở runtime

```csharp
using UnityEngine;

public sealed class EnemyUnit : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField] private ParticleSystem hitVfx;

    public int MaxHealth => maxHealth;
    public int CurrentHealth { get; private set; }

    private void Awake()
    {
        maxHealth = Mathf.Max(1, maxHealth);
        CurrentHealth = maxHealth;
    }

    private void OnValidate()
    {
        maxHealth = Mathf.Max(1, maxHealth);
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        CurrentHealth = Mathf.Max(0, CurrentHealth - amount);

        if (hitVfx != null)
            hitVfx.Play();

        if (CurrentHealth == 0)
            Debug.Log("Enemy đã hết máu: " + name, this);
    }
}
```

Giải thích thiết kế:

- `maxHealth` là field `private` nhưng được lưu/hiển thị trên Inspector nhờ `[SerializeField]`. Đây là dữ liệu cấu hình chung của prefab, có thể được một instance override nếu cần.
- `CurrentHealth` là **trạng thái runtime**, được khởi tạo trong `Awake` và không tự động trở thành giá trị cấu hình lưu vào prefab.
- `hitVfx` trỏ đến child thuộc prefab. Khi tạo nhiều instance, Unity tái ánh xạ reference nội bộ tới child tương ứng của **từng instance**, thay vì mọi enemy cùng trỏ tới effect ở một đối tượng scene.
- `OnValidate` giúp chuẩn hóa cấu hình trong Editor; `Awake` kiểm tra lại khi chạy. Không dựa vào `OnValidate` để xử lý luật gameplay runtime.
- Ví dụ chỉ ghi log khi hết máu; hệ thống game thật cần xác định thêm hành vi chết, âm thanh, drop item, pooling và thời điểm hủy enemy. Nếu hủy cả GameObject ngay sau khi `Play`, effect child cũng bị hủy; cần thiết kế vòng đời VFX riêng khi muốn nó phát hết.

Trong Prefab Mode, thử thay `Max Health` thành `120`; thêm hoặc điều chỉnh `HitVFX`. Lưu prefab rồi trở lại scene để xem những instance không override có nhận `120` và reference mới không.

### 5.3. Chuyển GameObject thành Prefab Asset

Kéo root `EnemyBase` từ **Hierarchy** vào folder phù hợp trong cửa sổ **Project**, ví dụ `Assets/Prefabs/Enemies/`. Unity tạo Prefab Asset, scene object trở thành instance liên kết. Từ đây:

- Double-click **asset** để mở Prefab Mode và chỉnh phần dùng chung.
- Chọn một **instance trong scene** để thay đổi riêng, theo dõi Overrides trong Inspector.
- Không dùng thao tác sao chép/paste GameObject thông thường để thay thế quy trình lưu prefab nếu muốn các bản sao cùng kế thừa.

Khi đưa vào version control, đảm bảo `.prefab` và file `.meta` tương ứng được theo dõi. Unity dùng GUID trong `.meta` để duy trì liên kết asset; đổi tên hoặc di chuyển trong Unity Editor thường giữ GUID, còn xóa tạo lại `.meta` có thể làm reference bị mất.

### 5.4. Script scene tạo instance từ prefab

Thêm một GameObject `EnemySpawner` trong scene, gắn script sau. Reference `enemyPrefab` là **component của prefab asset**, còn `spawnPoint` và `enemiesRoot` là **Transform thuộc scene**. Như vậy prefab không phải giữ reference cố định tới scene mà nó được spawn vào.

Tạo file `EnemySpawner.cs`:

```csharp
using UnityEngine;

public sealed class EnemySpawner : MonoBehaviour
{
    [SerializeField] private EnemyUnit enemyPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform enemiesRoot;

    public EnemyUnit Spawn()
    {
        if (enemyPrefab == null || spawnPoint == null)
        {
            Debug.LogError("EnemySpawner thiếu prefab hoặc spawn point.", this);
            return null;
        }

        return Instantiate(
            enemyPrefab,
            spawnPoint.position,
            spawnPoint.rotation,
            enemiesRoot);
    }
}
```

Với overload `Instantiate(original, position, rotation, parent)`, vị trí và rotation đưa vào là **world space**. `enemiesRoot` có thể là `null` nếu game muốn spawn vào root scene. Nếu dùng container, hãy kiểm tra transform/scale của nó để enemy không bị biến dạng. Script chỉ cung cấp method `Spawn`; khi thử, gọi nó từ nút hoặc một script điều phối (ví dụ ở `Start` theo kịch bản thử có chủ đích).

**Mục đích giáo dục của đoạn code:** minh họa ranh giới giữa **asset có thể tái sử dụng** và **tham chiếu chỉ có ý nghĩa trong scene**. Hệ thống spawn thật có thể cần Addressables, object pool, giới hạn số enemy, quản lý AI và đo hiệu năng; những cơ chế đó không làm thay đổi quy tắc chỉnh sửa asset trong Prefab Mode.

## 6. Bài thử có thể quan sát: asset và override

Sử dụng prefab `EnemyBase` vừa tạo, đặt hai instance `Enemy_A` và `Enemy_B` vào scene. Giả sử asset ban đầu có `maxHealth = 100`.

**Lần 1 — Tạo override:**

1. Chọn `Enemy_A` trong **Hierarchy** của scene bình thường.
2. Ở Inspector, đổi `Max Health` từ `100` thành `180`; xác nhận Unity đánh dấu giá trị override trong giao diện tùy bản Editor.
3. Chưa chọn Apply. `Enemy_B` vẫn nhận giá trị kế thừa `100`.

**Lần 2 — Sửa prefab asset qua Prefab Mode:**

1. Mở `EnemyBase.prefab` trong Prefab Mode.
2. Đổi `Max Health` từ `100` thành `120`; lưu thay đổi theo trạng thái Auto Save.
3. Trở lại scene: `Enemy_A` giữ `180` (đã override); `Enemy_B` chuyển thành `120`.
4. Play Mode: khi `Awake` chạy, mỗi instance đặt `CurrentHealth` theo `maxHealth` của instance tương ứng.

**Lần 3 — Revert/Apply đúng mục đích:**

1. Trên `Enemy_A`, **Revert** override `Max Health`: instance nhận `120` từ asset.
2. Đổi riêng `Enemy_A` thành `160`. Nếu quyết định toàn bộ loại enemy phải có `160`, có thể **Apply** property đó lên **asset đích** sau khi xem chính xác mục tiêu của Apply.
3. Quay lại scene khác để xác minh instance nào đã cập nhật; kiểm tra các instance có override không bị ghi đè trái mong đợi.

| Thời điểm | Prefab Asset | Enemy_A | Enemy_B | Bản chất |
| --- | ---: | ---: | ---: | --- |
| Mới tạo | 100 | 100 | 100 | Cả hai kế thừa asset. |
| A override | 100 | 180 | 100 | Chỉ A khác biệt. |
| Sửa asset trong Prefab Mode | 120 | 180 | 120 | A giữ override, B theo asset. |
| Revert override trên A | 120 | 120 | 120 | A kế thừa lại asset. |
| A override lần nữa | 120 | 160 | 120 | A khác biệt cục bộ. |
| Apply đúng property của A lên asset | 160 | 160 | 160 | Các instance không có override khác nhận giá trị mới. |

Bảng giả định không có biến thể/nested prefab khác can thiệp và không thay đổi riêng property của B. Nếu một scene có nhiều instance, **không dùng Apply All như thao tác thay thế cho kiểm tra từng override**: một instance có thể đồng thời có sửa đổi ngoài ý muốn ở child, component hoặc field.

## 7. Nested prefab: lắp ghép từ các khối tái sử dụng

Một prefab phức tạp có thể chứa **instance của prefab khác**. Chẳng hạn `EnemyBase` chứa `WorldHealthBar`, còn `WorldHealthBar` có cấu trúc UI dùng chung cho mọi nhân vật.

```text
Assets/Prefabs/UI/WorldHealthBar.prefab
    WorldHealthBar
    ├── Background
    └── Fill

Assets/Prefabs/Enemies/EnemyBase.prefab
    EnemyBase
    ├── VisualRoot
    ├── HitVFX
    └── WorldHealthBar      (nested prefab instance)
```

### 7.1. Tạo và sửa nested prefab trong Prefab Mode

1. Tạo và lưu `WorldHealthBar` thành prefab asset riêng.
2. Mở `EnemyBase` trong Prefab Mode.
3. Kéo **asset `WorldHealthBar.prefab`** vào hierarchy của `EnemyBase` để tạo nested prefab instance.
4. Đặt offset local phù hợp trên child và lưu `EnemyBase`.
5. Khi muốn thay bố cục thanh máu áp dụng cho mọi nơi dùng `WorldHealthBar`, mở **asset `WorldHealthBar`** để chỉnh.
6. Khi chỉ muốn thanh máu ở riêng `EnemyBase` có offset khác, tạo override trên nested instance **bên trong `EnemyBase`**, tránh Apply nhầm lên `WorldHealthBar` gốc.

**Ranh giới chỉnh sửa:** một nested prefab có thể có override được lưu bởi prefab bao ngoài. Vì vậy việc nhìn một giá trị trên child chưa đủ để biết giá trị nằm trong asset con, asset cha hay instance ở scene. Luôn xem đường dẫn asset, dấu hiệu override và đích được chọn khi Apply/Revert.

### 7.2. Khi nào nested prefab tốt hơn copy child?

Nested prefab phù hợp khi:

- Một khối có **vòng đời thiết kế độc lập** và xuất hiện trong nhiều prefab khác: thanh máu, thiết bị tương tác, hiệu ứng cảnh báo, phần tử UI chung.
- Nhóm cần cập nhật khối đó **một lần** và các nơi sử dụng cùng nhận thay đổi.
- Có ranh giới component/reference rõ ràng; phần bao ngoài không cần biết mọi child bên trong.

Không nhất thiết tạo prefab riêng cho mọi Empty GameObject. Quá nhiều prefab con không có mục đích chia sẻ tạo thêm tầng kế thừa, khó hiểu override và khiến refactor cấu trúc tốn công.

## 8. Prefab Variant: giữ cấu trúc chung, thay cấu hình theo loại

Giả sử game có ba loại enemy:

- `EnemyBase`: máu 100, model cơ bản, collider và script như nhau.
- `EnemyFast`: máu 70, tốc độ di chuyển cao hơn.
- `EnemyElite`: máu 250, đổi model/material, thêm hiệu ứng hiếm.

Nếu chúng cùng cấu trúc và hành vi nền, **Prefab Variant** giúp kế thừa từ `EnemyBase` thay vì sao chép toàn bộ. Tạo variant từ prefab bằng thao tác tạo **Prefab Variant** trong Unity Editor (qua Create hoặc thao tác từ asset tùy phiên bản).

```text
EnemyBase.prefab
       |
       +--- EnemyFast.prefab   (variant: maxHealth = 70, speed cao)
       |
       +--- EnemyElite.prefab  (variant: maxHealth = 250, model khác)
```

Trong ví dụ `EnemyUnit` hiện chỉ có `maxHealth` và `hitVfx`; nếu muốn chỉnh `speed` theo loại, cần bổ sung field/gameplay script thích hợp, sau đó mới có giá trị đó để override.

**Quy tắc kế thừa:** thay đổi thành phần chung ở prefab cơ sở thường đến các variant **trừ những property hoặc thay đổi cấu trúc đã override**. Nếu `EnemyElite` đặt `maxHealth = 250`, cập nhật base từ `100` lên `120` sẽ không tự biến Elite thành 120; những cấu hình không override khác vẫn có thể được kế thừa.

### 8.1. Chọn prefab mới, nested prefab hay variant?

| Nhu cầu | Cách thường phù hợp | Vì sao |
| --- | --- | --- |
| Hai loại enemy dùng cùng cấu trúc, khác một số tham số | **Prefab Variant** | Thừa hưởng base, chỉ lưu các điểm khác. |
| Enemy chứa một thành phần UI/weapon chia sẻ độc lập | **Nested Prefab** | Chia sẻ một khối có asset riêng. |
| Hai thực thể gần như không chung cấu trúc, hành vi | **Hai Prefab Assets độc lập** | Tránh inheritance cưỡng ép khó bảo trì. |
| Một enemy đặc biệt chỉ xuất hiện một lần ở một scene | **Instance override** có kiểm soát | Không bắt buộc tạo asset variant nếu không tái sử dụng. |
| Cùng một actor với tham số thay đổi theo dữ liệu game | **Prefab + dữ liệu cấu hình** (ví dụ `ScriptableObject`) | Phân tách dữ liệu khỏi cấu trúc nếu gameplay cần. |

Khi override nhiều cấp, nên giữ thiết kế có thể lý giải: base định nghĩa cấu trúc chung, variant chỉ chứa những khác biệt có mục đích; các instance trong scene chỉ chứa những thay đổi thực sự đặc thù cho scene.

## 9. Những vấn đề cần phòng tránh khi chỉnh Prefab Mode

### 9.1. Reference tới scene chỉ tồn tại ở một bản đồ

Một prefab asset được dùng trong scene `Arena`, `Village` và `Dungeon` không thể dựa vào một reference cố định đến `GameManager` thuộc riêng `Arena`. Trong Prefab Mode, những đối tượng scene đó thường không thuộc nội dung có thể serialize vào prefab asset.

Cách giải quyết:

- Dùng field `[SerializeField]` trên **scene component** hoặc trên **instance** nếu reference chỉ có ý nghĩa cho một scene.
- Khi tạo runtime, spawner/factory truyền session, target, spawn point hoặc service vào method `Initialize` của instance.
- Nếu cần cấu hình chung giữa scene, dùng asset phù hợp như `ScriptableObject` hoặc các prefab khác; không cố nhét object có vòng đời scene vào Prefab Asset.

**Chú ý:** prefab mở trong Context có thể nhìn thấy object scene xung quanh, nhưng điều đó **không làm asset có thể giữ tham chiếu trực tiếp hợp lệ đến scene object tùy ý**.

### 9.2. Sửa nhầm asset thay vì instance

Đổi material của `Enemy_A` trên một instance có thể hợp lý; mở prefab asset rồi đổi cùng material sẽ ảnh hưởng nhiều enemy khác. Trước khi chỉnh một property quan trọng, hãy tự hỏi:

1. **Đang chọn asset hay instance?**
2. Nếu instance, đó là **override cục bộ hay muốn Apply lên asset?**
3. Nếu đang ở Prefab Mode, đây là **prefab cơ sở, variant hay nested instance?**
4. Nếu lưu asset bây giờ, **những scene/prefab nào còn liên kết sẽ nhận thay đổi?**

Trong một project lớn, dùng version control để xem diff và kiểm tra ít nhất một scene khác đang dùng asset đó.

### 9.3. Tham chiếu child bị mất sau refactor hierarchy

Ví dụ `EnemyUnit.hitVfx` trỏ tới `HitVFX`. Xóa và tạo child mới cùng tên không bảo đảm reference được giữ: Unity dựa trên định danh của đối tượng được serialize, không chỉ tên hiển thị.

Trước khi thay đổi cấu trúc:

- Xác nhận những component serialized nào trỏ tới child sẽ được di chuyển/xóa.
- Với animation, kiểm tra đường dẫn binding theo hierarchy, bone, socket và event.
- Nếu thay model/rig, kiểm tra Animator, skinning, collider và VFX anchor sau thay đổi.
- Sau refactor, mở prefab, kiểm tra Inspector không có trường `Missing`/`None` ngoài ý muốn.
- Đặt một instance ở scene khác và thử Play để kiểm tra liên kết được tái ánh xạ đúng.

Đổi tên/di chuyển child giữ nguyên object reference có thể an toàn hơn việc xóa rồi tạo đối tượng mới, nhưng **animation paths và code tìm bằng tên vẫn có thể hỏng**. Không dùng “trường Inspector vẫn có reference” làm bằng chứng đầy đủ cho mọi cơ chế.

### 9.4. Lạm dụng Unpack

**Unpack Prefab** làm một instance mất liên kết tới asset ở cấp được unpack; **Unpack Completely** có phạm vi rộng hơn đối với các cấp prefab lồng bên trong. Sau khi unpack, thay đổi từ asset gốc có thể không còn truyền đến đối tượng tương ứng.

Chỉ unpack khi có lý do thiết kế rõ ràng, chẳng hạn muốn biến instance thành cấu trúc độc lập không còn kế thừa. Không dùng Unpack làm “cách sửa nhanh” mỗi khi gặp conflict override: nó đánh đổi khả năng cập nhật đồng loạt về sau.

### 9.5. Chỉnh prefab trong Play Mode

Play Mode phục vụ kiểm thử runtime; các thay đổi lên **scene instance** thường không được giữ như thay đổi thiết kế sau khi dừng Play. Tuy nhiên, thay đổi trực tiếp **asset được lưu trên đĩa** trong Editor có thể tồn tại lâu dài, tùy loại thao tác. Vì vậy không nên dùng Play Mode làm cách chỉnh cấu trúc prefab chính thức.

Quy trình an toàn: thoát Play, mở asset trong Prefab Mode, chỉnh rồi lưu, sau đó chạy Play để xác nhận. Nếu cần điều chỉnh runtime theo tham số để thử nhanh, ghi lại giá trị mong muốn và áp dụng có chủ đích vào asset sau khi dừng.

### 9.6. Đưa scene object của prefab vào trạng thái physics/UI sai

Prefab chứa `Rigidbody`, collider, camera, AudioSource hoặc Canvas có thể hoạt động khác nhau tùy scene:

- **Physics:** collider và Rigidbody bị ảnh hưởng bởi scale, layer, collision matrix, spawn position và cách parent chuyển động.
- **Camera:** camera bên trong prefab có thể tạo nhiều camera active nếu prefab được spawn nhiều lần.
- **Audio:** nhiều Audio Listener active có thể phát sinh cảnh báo; phát âm thanh và mixer phụ thuộc cấu hình scene.
- **UI:** một prefab chứa Canvas có thể gây layout rebuild/batching khác với prefab chỉ chứa phần tử UI dưới Canvas có sẵn.
- **Material/Renderer:** hiệu ứng có thể phụ thuộc Built-in/URP/HDRP, thiết bị GPU và cấu hình ánh sáng.

Do đó kiểm chứng prefab sau khi chỉnh không dừng ở việc nhìn đúng trong Prefab Mode.

## 10. Quy trình thay đổi prefab an toàn trong nhóm

### Bước 1 — Xác định phạm vi ảnh hưởng

Ghi prefab cần sửa, các variant/nested prefab liên quan và những scene thường dùng nó. Xác định thay đổi là **cấu trúc chung**, **tham số chung**, hay **đặc điểm chỉ của một instance**. Nếu asset đang phục vụ nhiều game mode, thống nhất yêu cầu với nhóm trước khi Apply thay đổi diện rộng.

### Bước 2 — Tạo một thay đổi có mục đích trong Prefab Mode

Mở đúng asset, xác nhận breadcrumb, chọn Isolation/Context theo nhu cầu, kiểm tra Auto Save rồi chỉnh một nhóm thành phần liên quan: ví dụ `EnemyBase` thêm child `HitVFX` và liên kết field. Tránh cùng lúc đổi hàng loạt mesh, collider, script API và hierarchy nếu khó xác định nguyên nhân khi lỗi xảy ra.

### Bước 3 — Kiểm tra asset và dependency

Trong Prefab Mode, xác nhận:

- Root và child có tên, Transform, layer, tag và active state phù hợp.
- Mọi serialized field bắt buộc được điền; không xuất hiện **Missing Script** hoặc asset reference hỏng.
- Component vật lý/animation/VFX đúng quan hệ cha–con, đúng render pipeline.
- Nested prefab và variant giữ liên kết cần thiết; những override có mục đích vẫn còn.
- Đã Save đúng asset; không bị nhầm sang một scene instance khác.

### Bước 4 — Kiểm tra instance ở nhiều context

Đặt prefab vào ít nhất **hai bối cảnh** nếu game có nhiều scene hoặc nhiều hệ thống spawn. Tạo một instance không override và một instance có override; thử thay đổi asset rồi đối chiếu kết quả kế thừa. Chạy scene, chuyển scene, spawn runtime và xác minh mã `MonoBehaviour` hoạt động với dữ liệu của **từng instance**.

### Bước 5 — Đo trên build nếu thay đổi có tác động runtime

Nếu thêm nhiều child Renderer, Collider, ParticleSystem, Animator hoặc script `Update`, dùng Unity Profiler/Memory Profiler và build trên thiết bị đích để đo CPU, GPU, RAM, thời gian tải/Instantiate và số đối tượng. Prefab giúp dùng lại cấu hình, nhưng **không tự xóa chi phí của các component được nhân bản**.

### Bước 6 — Kiểm tra version control và khả năng rollback

Review diff của `.prefab`, `.unity` nếu scene có override mới, và các `.meta` có liên quan. Tránh tái tạo GUID khi di chuyển/đổi tên asset. Với nhiều người cùng sửa một prefab, giải quyết conflict theo cấu trúc YAML/Unity Editor và mở lại project để xác nhận reference, không chọn đại một nhánh diff mà bỏ qua phần khác.

Đưa thay đổi lên nhánh chính chỉ sau khi đã kiểm tra asset, instance, các scene dùng chung và những tiêu chí hiệu năng/hành vi liên quan.

## 11. Bảng lỗi thường gặp khi dùng Prefab Mode

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Sửa `Max Health` nhưng chỉ một enemy thay đổi | Đang chỉnh **instance override** trong scene. | Mở asset trong Prefab Mode nếu muốn sửa chung; hoặc giữ override nếu đó là ý định. |
| Sửa asset nhưng một instance vẫn có giá trị cũ | Instance hoặc variant đã override property đó. | Xem danh sách Overrides, quyết định giữ hay Revert đúng property. |
| Bấm Apply làm nhiều scene thay đổi ngoài dự kiến | Override đã được Apply lên asset dùng chung. | Kiểm tra đích Apply, review diff; hoàn nguyên bằng version control nếu cần. |
| Prefab mở trong Context nhưng không giữ reference tới object scene | Scene object không thuộc prefab asset có thể tái sử dụng. | Cấp reference từ instance/scene hoặc factory/Initialize. |
| Chỉnh cấu trúc xong script có field `Missing` | Đã xóa/tạo lại child hoặc component đang được reference. | Kéo lại reference hợp lệ, kiểm tra prefab và scene/variant liên quan. |
| Animation không còn chuyển động đúng | Thay đường dẫn child/bone hoặc prefab hierarchy. | Kiểm tra binding của Animation Clip, Animator/rig, socket và prefab override. |
| Prefab Variant không nhận thay đổi mới ở base | Variant đã override property/cấu trúc liên quan. | Xem override ở đúng cấp; Revert nếu muốn nhận từ base. |
| GameObject không còn nhận cập nhật từ prefab | Instance đã bị Unpack hoặc liên kết hỏng. | Kiểm tra trạng thái prefab instance; nếu cần, thay bằng instance liên kết và đưa override mong muốn trở lại. |
| Prefab nhìn ổn trong Editor nhưng lỗi ở Android/iOS | Shader, physics, plugin, VFX hoặc asset chưa được thử trên build. | Build đúng target, kiểm tra log và Profiler trên thiết bị thực. |
| Chỉnh trong Play Mode rồi mất thay đổi | Thay đổi thuộc runtime/scene instance thử nghiệm. | Thoát Play, chỉnh asset có chủ đích trong Prefab Mode rồi lưu và test lại. |

## 12. Bài thực hành tự đánh giá

**Tình huống giả định:** Dự án Unity có prefab `CrateBase` chứa `MeshRenderer`, `BoxCollider`, script `CrateHealth` với cấu hình `maxHealth = 50` và child `BreakVFX`. Hai scene `Warehouse` và `Harbor` dùng cùng prefab. Trong `Warehouse` có `Crate_A` và `Crate_B`; `Crate_A` đã override `maxHealth = 80`. `Harbor` có `Crate_C` không override. Nhóm muốn:

1. Mọi thùng mặc định có `maxHealth = 60`.
2. Thùng `Crate_A` vẫn có `80`.
3. Thêm child `DamageMarker` dùng chung cho tất cả thùng, chứa một Renderer hiển thị khi bị đánh.
4. Tạo loại thùng hiếm `CrateRare` có `maxHealth = 150` và material khác, được dùng lại ở nhiều scene.
5. Không làm mất reference tới `BreakVFX` và không tăng đáng kể frame time trên Android.

**Yêu cầu của người học:**

- Nêu thao tác cần làm ở **Prefab Mode** và nơi cần giữ **instance override**.
- Chọn **Prefab Variant**, nested prefab hoặc prefab độc lập cho `CrateRare`, giải thích lý do.
- Dự đoán `maxHealth` của A/B/C sau khi thay cấu hình chung.
- Nêu những reference cần kiểm tra khi thêm `DamageMarker` hoặc chỉnh cấu trúc hierarchy.
- Đề xuất kịch bản kiểm thử ít nhất trên hai scene và một player build Android.

### Gợi ý tự đối chiếu (đọc sau khi tự giải)

1. Mở `CrateBase` trong Prefab Mode, đổi `maxHealth` từ `50` thành `60` và thêm `DamageMarker` dưới root tại vị trí hợp lý; lưu asset. Giữ override `maxHealth = 80` trên `Crate_A`, không Apply ngược giá trị 80 lên base.
2. Sau thay đổi, `Crate_A = 80`; `Crate_B = 60`; `Crate_C = 60`, với giả định không có override khác can thiệp. Child dùng chung được thêm vào các instance nếu không bị override cấu trúc chặn lại.
3. `CrateRare` phù hợp với **Prefab Variant** từ `CrateBase` khi cấu trúc và hành vi chính tương tự, chỉ khác máu, material và vài thành phần. Khi base thêm sửa lỗi chung, variant kế thừa các phần không override.
4. Kiểm tra serialized field trỏ `BreakVFX`, `DamageMarker`, animation/particle, collider, shader/material và các instance có override. Thêm child mới không mặc nhiên làm mất reference cũ, nhưng xóa/tạo lại hoặc đổi binding có thể gây lỗi.
5. Test `Warehouse` và `Harbor` để xác nhận ba giá trị máu, child mới, va chạm và VFX; test spawn runtime bằng spawner, rồi build Android, so sánh số Renderer/ParticleSystem, frame time, RAM và thời gian tải trước/sau. Đánh giá tăng chi phí có chấp nhận được hay không theo ngân sách thiết bị, không chỉ dựa vào việc prefab trông đúng trong Editor.

## 13. Checklist khi hoàn thành chỉnh sửa một prefab

- [ ] Biết chắc đang chỉnh **Prefab Asset**, **instance** hay **variant**; breadcrumb và danh sách override đúng với ý định.
- [ ] Đã chọn Isolation/Context phù hợp; mọi object được chỉnh có thuộc phạm vi prefab cần sửa.
- [ ] Đã xem trạng thái Auto Save và lưu prefab asset chính xác.
- [ ] Field serialized, child, component, material, VFX, collider và animation reference không có giá trị Missing ngoài ý muốn.
- [ ] Override đặc thù trong scene được giữ, còn thay đổi chung nằm đúng prefab asset.
- [ ] Nếu có nested prefab, đã xác nhận thay đổi thuộc asset con hay override trong asset cha.
- [ ] Nếu có variant, đã kiểm tra base/variant cùng nhận đúng các thay đổi chưa override.
- [ ] Không đưa reference tới GameObject chỉ thuộc một scene vào định nghĩa prefab tái sử dụng.
- [ ] Không dùng Unpack tùy tiện để tránh xử lý override.
- [ ] Đã kiểm tra nhiều instance với và không có override trong ít nhất các scene quan trọng.
- [ ] Đã thử Instantiate/runtime, scene load, physics/rendering/VFX/audio trên môi trường phù hợp.
- [ ] Nếu cấu trúc hoặc số lượng component thay đổi đáng kể, đã đo Profiler trên build và thiết bị đích.
- [ ] Đã review file prefab/scene và metadata được version control, có đường rollback nếu xuất hiện regression.

**Điểm cần nhớ:** Prefab Mode là nơi chỉnh **định nghĩa tài nguyên có thể tái sử dụng**. Giá trị override thuộc một instance là lớp thay đổi khác; nested prefab và Prefab Variant tạo thêm những tầng kế thừa cần được chọn đúng khi sửa. Một thay đổi tốt phải dễ nhận biết nguồn gốc, giữ được reference, áp dụng đúng phạm vi và hoạt động ổn trên các scene cùng thiết bị phát hành.

## Tài liệu tham khảo chính thức

- [Unity Manual — Prefabs](https://docs.unity3d.com/Manual/Prefabs.html): khái niệm prefab, asset và instance.
- [Unity Manual — Editing a Prefab in Prefab Mode](https://docs.unity3d.com/Manual/EditingInPrefabMode.html): mở, chỉnh, lưu trong Prefab Mode.
- [Unity Manual — Prefab instance overrides](https://docs.unity3d.com/Manual/PrefabInstanceOverrides.html): kiểm tra override, Apply và Revert.
- [Unity Manual — Nested Prefabs](https://docs.unity3d.com/Manual/NestedPrefabs.html): quan hệ prefab bên trong prefab.
- [Unity Manual — Prefab Variants](https://docs.unity3d.com/Manual/PrefabVariants.html): kế thừa và lưu các điểm khác biệt.
- [Unity Scripting API — Object.Instantiate](https://docs.unity3d.com/ScriptReference/Object.Instantiate.html): tạo instance prefab bằng C#.
- [Unity Manual — Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo chi phí runtime sau khi thay cấu trúc prefab.

> Vị trí menu, cách trình bày Overrides và chi tiết Auto Save có thể khác theo phiên bản Unity Editor. Khi làm dự án thực tế, đối chiếu tài liệu đúng phiên bản, kiểm tra kết quả trong các scene và player build trên nền tảng đích.
