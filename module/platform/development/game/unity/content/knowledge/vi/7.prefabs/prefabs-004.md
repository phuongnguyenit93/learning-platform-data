# Thiết kế nested prefab và prefab variant trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi một trò chơi có hàng chục loại nhân vật, vũ khí, hiệu ứng hoặc mô-đun cảnh, việc sao chép từng GameObject rồi sửa thủ công dễ tạo cấu hình không đồng nhất.

Bài học thuộc chương **Prefab** này tập trung vào hai cơ chế tái sử dụng cấu trúc:

- **Nested prefab**: một prefab chứa **instance của prefab khác**.
- **Prefab variant**: một prefab kế thừa từ **prefab gốc** và lưu những giá trị hoặc cấu trúc **override** khác với nguồn.

Sau bài học, bạn có thể:

1. Phân biệt prefab asset, prefab instance, nested prefab instance, prefab variant asset và instance override trong scene.
2. Quyết định khi nào dùng **quan hệ chứa thành phần** (nested) và khi nào dùng **quan hệ kế thừa cấu hình** (variant).
3. Tổ chức một họ prefab có phần dùng chung, biến thể và cụm nhiều đối tượng.
4. Dự đoán cách thay đổi từ prefab nguồn lan tới variant, nested instance và scene instance.
5. Sử dụng **Overrides / Apply / Revert** mà không vô tình thay đổi hàng loạt màn chơi.
6. Kiểm tra tham chiếu, hành vi C#, collider, renderer, âm thanh, bộ nhớ và hiệu năng sau khi thay prefab.

## 1. Nền tảng: prefab asset và prefab instance

**GameObject** là đối tượng gồm `Transform` và các component. **Prefab asset** là tài nguyên lưu cấu trúc GameObject, component, GameObject con và giá trị mặc định của chúng để tái sử dụng. Khi kéo prefab asset từ cửa sổ **Project** vào **Hierarchy** của một scene, Unity tạo **prefab instance**.

Ví dụ:

```text
Assets/Prefabs/Props/Crate.prefab       ← Prefab asset trong Project
Scene: Level01
├── Crate (instance 1)                  ← GameObject trong scene
├── Crate (instance 2)                  ← GameObject trong scene
└── Crate (instance 3)                  ← GameObject trong scene
```

Từng instance có `Transform` và component runtime của riêng nó, nhưng vẫn **liên kết với prefab nguồn**. Đổi cấu hình chung ở prefab asset có thể lan đến những instance chưa override thuộc tính liên quan. Đổi vị trí một instance trong scene thường là thay đổi riêng của instance đó.

Phân biệt các trường hợp:

| Khái niệm | Tồn tại ở đâu? | Cách nhận biết | Điều cần nhớ |
| --- | --- | --- | --- |
| **Prefab asset** | Project, ví dụ `EnemyBase.prefab` | Tài nguyên prefab có thể mở bằng Prefab Mode | Là nguồn cấu hình để các instance tái sử dụng |
| **Prefab instance** | Scene hoặc trong prefab khác | GameObject có liên kết prefab | Có thể chứa các override riêng |
| **Nested prefab instance** | Bên trong prefab asset khác hoặc bên trong một instance chứa nó | Một prefab nguồn được dùng như đối tượng con | Liên kết đến prefab con vẫn được giữ |
| **Prefab variant asset** | Project, ví dụ `EnemyFast.prefab` | Asset kế thừa từ một prefab nền | Lưu các khác biệt với prefab nền, không phải bản chép độc lập |
| **Unpacked GameObject** | Scene/prefab sau khi bỏ liên kết phù hợp | Không còn liên kết đến prefab bị unpack | Không tự kế thừa cập nhật từ nguồn liên kết đã bỏ |

Lưu ý đặc biệt: **scene asset (`.unity`) cũng là một asset** nhưng không phải prefab. Một GameObject trong scene có thể được tạo trực tiếp, từ prefab gốc hoặc từ một variant.

## 2. Nested prefab và prefab variant giải quyết hai nhu cầu khác nhau

### Nested prefab: quan hệ “có thành phần”

Một **prefab cha chứa instance của prefab khác**. Ví dụ, prefab `EnemyBase` chứa instance của `WeaponBlaster.prefab` và `HitVFX.prefab`:

```text
EnemyBase.prefab
└── EnemyBase                    [Transform, EnemyUnit, Collider]
    ├── Body                     [MeshFilter, MeshRenderer]
    ├── WeaponBlaster             [nested instance từ WeaponBlaster.prefab]
    │   ├── Muzzle               [Transform]
    │   └── AudioSource          [component trên WeaponBlaster]
    └── HitVFX                   [nested instance từ HitVFX.prefab]
```

Nếu nhiều loại kẻ địch sử dụng `WeaponBlaster.prefab`, việc sửa cấu hình mặc định của weapon prefab có thể cập nhật tất cả những instance sử dụng nó, ngoại trừ các phần đã override. Lúc chỉnh `EnemyBase`, Unity vẫn biết `WeaponBlaster` là một nested prefab instance có **nguồn riêng**.

Đó là cách tổ chức **composition**: kẻ địch *có* vũ khí và hiệu ứng; các phần này cũng có thể dùng ở chỗ khác.

### Prefab variant: quan hệ “là một biến thể của”

Giả sử có hai kiểu kẻ địch cùng khung GameObject và cùng script `EnemyUnit`:

- `EnemyFast.prefab`: di chuyển nhanh, máu thấp, giữ vũ khí của base.
- `EnemyTank.prefab`: di chuyển chậm, máu cao, có thể thay material hoặc tăng kích thước collider.

Thay vì sao chép `EnemyBase.prefab` thành hai prefab hoàn toàn độc lập, bạn tạo hai **prefab variant** lấy `EnemyBase` làm nền. Mỗi variant kế thừa cấu trúc và giá trị nguồn rồi lưu các khác biệt.

```mermaid
flowchart TD
    W["WeaponBlaster.prefab"]
    VFX["HitVFX.prefab"]
    BASE["EnemyBase.prefab"]
    FAST["EnemyFast.prefab — Variant"]
    TANK["EnemyTank.prefab — Variant"]
    W -->|Nested instance trong base| BASE
    VFX -->|Nested instance trong base| BASE
    BASE -->|Base prefab| FAST
    BASE -->|Base prefab| TANK
    FAST -->|Nested instance| WAVE["EnemyWave.prefab"]
    TANK -->|Nested instance| WAVE
    WAVE -->|Instance| LEVEL["Level01.unity"]
```

Quan hệ **nested** là “chứa một instance”; quan hệ **variant** là “kế thừa cấu hình và override”. Một kiến trúc có thể kết hợp cả hai.

### So sánh nhanh

| Câu hỏi | Chọn nested prefab | Chọn prefab variant |
| --- | --- | --- |
| Có nhiều phần tái sử dụng độc lập? | Phù hợp: vũ khí, hiệu ứng, UI, mô-đun môi trường | Không phải mục đích chính |
| Các đối tượng có cùng bộ khung nhưng khác vài giá trị? | Có thể, nhưng tạo nhiều cấu trúc lặp | Phù hợp: enemy nhanh/chậm, cửa gỗ/kim loại |
| Cần sửa phần con dùng chung ở nhiều nơi? | Sửa prefab con để các nơi dùng kế thừa | Nếu prefab con nằm trong base, các variant cũng có thể kế thừa |
| Cần thay đổi một họ đối tượng theo một nguồn chung? | Phụ thuộc cấu trúc prefab cha | Variant kế thừa base rất phù hợp |
| Cần tùy biến đúng một lần xuất hiện trong level? | Dùng override tại nested instance hoặc scene instance | Dùng override tại variant/scene theo đúng phạm vi |

Không cần dùng variant khi sự khác biệt giữa hai loại đối tượng quá lớn khiến phần kế thừa chủ yếu là override phức tạp. Khi đó nên tách thành prefab khác hoặc đưa phần dùng chung thành nested prefab/component.

## 3. Thiết kế một họ kẻ địch có nested và variant

Bài thực hành xuyên suốt sử dụng các prefab:

```text
Assets/
├── Prefabs/
│   ├── Combat/
│   │   ├── WeaponBlaster.prefab
│   │   └── HitVFX.prefab
│   └── Enemies/
│       ├── EnemyBase.prefab
│       ├── EnemyFast.prefab
│       ├── EnemyTank.prefab
│       └── EnemyWave.prefab
├── Scripts/
│   ├── EnemyUnit.cs
│   └── EnemyVariantSpawner.cs
├── Materials/
│   ├── EnemyStandard.mat
│   └── EnemyHeavy.mat
└── Scenes/
    └── Level01.unity
```

Quy ước của bài: Unity scene 3D, trục Y hướng lên, prefab `EnemyBase` có gốc `Transform` scale (1,1,1), không có parent làm biến dạng tỷ lệ. Các thông số giả định:

| Cấu hình | `EnemyBase` | `EnemyFast` (variant) | `EnemyTank` (variant) |
| --- | ---: | ---: | ---: |
| `maxHealth` | 100 | 60 | 220 |
| `moveSpeed` (đơn vị/giây) | 3 | 6 | 1,5 |
| Material của `Body` | `EnemyStandard.mat` | Kế thừa | `EnemyHeavy.mat` |
| `WeaponBlaster` | Nested instance | Kế thừa | Kế thừa |
| `HitVFX` | Nested instance | Kế thừa | Kế thừa |

Những giá trị trên là **dữ liệu ví dụ để quan sát inheritance**, chưa phải cân bằng gameplay tối ưu. Việc thay đổi field cấu hình của prefab không tự tạo AI di chuyển: mã hoặc component phù hợp phải dùng `moveSpeed` trong hành vi thực tế.

**Prefab `EnemyWave`** dùng để bố trí hai đối tượng con:

```text
EnemyWave.prefab
└── WaveRoot
    ├── Fast_01            [nested instance từ EnemyFast.prefab]
    └── Tank_01            [nested instance từ EnemyTank.prefab]
```

Trong `Level01`, đặt hai instance `EnemyWave`. Với cách này, một màn chơi dùng lại được cả đội hình; từng instance của `EnemyWave` vẫn có thể có vị trí riêng.

## 4. Tạo prefab nền và nested prefab trong Editor

### Bước 1: tạo các prefab thành phần

1. Tạo GameObject `WeaponBlaster`; thêm `AudioSource`, tạo child `Muzzle` và gắn những component phù hợp với thiết kế vũ khí.
2. Trong Project tạo vị trí lưu hợp lý, kéo GameObject `WeaponBlaster` từ Hierarchy vào Project để tạo `WeaponBlaster.prefab`.
3. Tạo GameObject `HitVFX` có `ParticleSystem` (hoặc hình ảnh hiệu ứng tương ứng), rồi lưu thành `HitVFX.prefab`.
4. Kiểm tra cả hai xuất hiện dưới dạng **prefab assets** trong Project; dùng Prefab Mode để chỉnh cấu trúc mặc định.

Vũ khí/hiệu ứng là các thành phần độc lập. Khi dùng nested, không cần sao chép thủ công toàn bộ cấu trúc của chúng vào mỗi kẻ địch.

### Bước 2: tạo prefab `EnemyBase`

1. Tạo GameObject root `EnemyBase` tại Position (0,0,0), Rotation (0,0,0), Scale (1,1,1). Thêm Collider và script `EnemyUnit` ở phần mã ví dụ bên dưới.
2. Tạo child `Body` có renderer và gán `EnemyStandard.mat`.
3. Kéo **`WeaponBlaster.prefab` và `HitVFX.prefab` từ Project vào bên dưới `EnemyBase`** trong Hierarchy.
4. Bố trí vị trí local của hai nested instance hợp lý. Ví dụ vị trí vũ khí (0, 1, 0,5) nếu model có hướng tiến dọc Z dương; giá trị thực phải tùy kích thước model.
5. Kéo root `EnemyBase` vào Project để tạo `EnemyBase.prefab`, hoặc chỉnh trong Prefab Mode theo quy trình phiên bản Unity.
6. Mở `EnemyBase.prefab` ở **Prefab Mode** để xác nhận `WeaponBlaster` và `HitVFX` vẫn có liên kết với prefab nguồn; không vô tình unpack chúng.

**Điều quan trọng:** nested prefab là **một prefab instance được giữ làm thành phần bên trong prefab khác**. Nếu bạn xóa liên kết bằng Unpack rồi chỉ giữ GameObject thường, phần con ấy không còn nhận cập nhật từ prefab nguồn nữa.

### Bước 3: tạo variant `EnemyFast` và `EnemyTank`

Từ `EnemyBase.prefab`, dùng thao tác **Create > Prefab Variant** ở vị trí/menus mà phiên bản Unity cung cấp, hoặc tạo variant từ prefab instance theo quy trình của Editor. Tạo lần lượt `EnemyFast.prefab` và `EnemyTank.prefab`; xác nhận mỗi asset có **base prefab là `EnemyBase`**.

Mở từng variant trong Prefab Mode, đặt các giá trị theo bảng ở mục 3:

- `EnemyFast`: `maxHealth = 60`, `moveSpeed = 6`.
- `EnemyTank`: `maxHealth = 220`, `moveSpeed = 1.5`; gán material `EnemyHeavy.mat` cho `Body`.
- Những thuộc tính không cần khác base thì **để kế thừa**; tránh chỉnh và Apply một lượng lớn giá trị không cần thiết.

Một prefab variant **không phải** lớp con C# mới. Cả hai vẫn có thể dùng **cùng script `EnemyUnit`**, nhưng Inspector lưu các giá trị khác nhau.

### Bước 4: tạo một prefab nhóm có nested variant

1. Tạo GameObject `WaveRoot`.
2. Kéo `EnemyFast.prefab` và `EnemyTank.prefab` từ Project vào làm child của `WaveRoot`.
3. Đổi tên instance thành `Fast_01` và `Tank_01` nếu cần; đặt localPosition lần lượt `(-2,0,0)` và `(2,0,0)` để chúng cách nhau 4 đơn vị theo X.
4. Kéo `WaveRoot` vào Project thành `EnemyWave.prefab`.
5. Mở `EnemyWave.prefab` trong Prefab Mode và xác minh hai child vẫn là **nested instances trỏ đến hai variant nguồn**.

Khi kéo `EnemyWave.prefab` vào `Level01`, người chơi sẽ thấy một đội hình có một kẻ nhanh và một kẻ trâu. Thay đổi vị trí đội hình trong scene không tự thay đổi đội hình mặc định của prefab nguồn.

## 5. Đường đi của thay đổi và thứ tự override

Khi một instance sử dụng nhiều tầng prefab, giá trị hiệu lực đến từ **nguồn và những override tại các tầng liên quan**. Một mô hình suy luận đơn giản:

```text
EnemyBase.prefab
  └── EnemyFast.prefab (variant override)
        └── Fast_01 trong EnemyWave.prefab (nested instance override)
              └── EnemyWave instance trong Level01 (scene override)
```

Với một **thuộc tính cụ thể**, giá trị từ tầng ngoài cùng có override thích hợp sẽ chi phối tại vị trí đang xét. Không có nghĩa mọi tầng đều phải ghi lại tất cả các thuộc tính.

### Ví dụ số liệu về máu

Bắt đầu từ cấu hình:

- Base `EnemyBase.maxHealth = 100`.
- Variant `EnemyFast.maxHealth = 60`.
- Nested `Fast_01` trong `EnemyWave` override `maxHealth = 80`.
- Instance `EnemyWave_A` trong `Level01` có thêm override riêng trên `Fast_01.maxHealth = 90`.

Khi đó:

| Nơi xem | `maxHealth` hiệu lực | Vì sao |
| --- | ---: | --- |
| `EnemyBase` source | 100 | Giá trị nguồn |
| `EnemyFast` variant | 60 | Variant override nguồn |
| `Fast_01` bên trong `EnemyWave` | 80 | Nested instance override giá trị variant |
| `Fast_01` bên trong `EnemyWave_A` ở scene | 90 | Scene instance override giá trị nested |
| `Fast_01` bên trong một instance `EnemyWave_B` không có override riêng | 80 | Kế thừa cấu hình của `EnemyWave` |

Nếu đổi `EnemyBase.maxHealth` từ 100 thành 120, những đối tượng **không override** field đó sẽ nhận 120; `EnemyFast` vẫn 60, `Fast_01` trong `EnemyWave` vẫn 80 và instance trong scene đã override vẫn 90. Đây là **một mô hình suy luận theo property**; khi các GameObject/component bị thêm, xóa hoặc cấu trúc thay đổi, phải kiểm tra cả structural overrides.

### Ví dụ cập nhật lan truyền qua nested prefab

Giả sử `WeaponBlaster.prefab` có `AudioSource.volume = 0.6` và mọi nơi đều chưa override thuộc tính này. Đổi nó thành 0.4 trên **weapon prefab asset** sẽ làm các nested instance kế thừa mức 0.4, kể cả trong base, variant và đội hình.

Nếu `EnemyTank` có override riêng `AudioSource.volume = 0.8` trên nested weapon, Tank vẫn giữ 0.8 khi nguồn thành 0.4. Tính chất này giúp dùng chung nhưng vẫn tùy biến, đồng thời yêu cầu người phát triển **kiểm tra Overrides** khi một thay đổi ở nguồn “không chịu cập nhật” trên một số đối tượng.

### Property override và structural override

Unity có thể theo dõi những thay đổi như:

- **Property overrides:** `maxHealth`, `moveSpeed`, local Position/Rotation/Scale, màu/asset reference của một component.
- **Added component:** thêm component đặc thù vào một variant hoặc instance.
- **Added GameObject:** thêm child đặc thù trong prefab/variant hoặc instance.
- **Removed component/GameObject overrides:** biểu diễn việc loại bỏ thành phần kế thừa khi quy trình và phiên bản Editor hỗ trợ.

Không phải mọi thao tác cấu trúc trên thành phần của prefab đều được áp dụng giống như chỉnh một field. Nếu cần tái cấu trúc sâu, hãy kiểm tra Editor đang cho phép lưu điều gì và **tầng nguồn nào bị ảnh hưởng**. Đặc biệt, việc đổi thứ tự GameObject có nguồn từ prefab không luôn là override hợp lệ như đổi vị trí tùy ý của một GameObject tự tạo.

## 6. Apply, Revert và chọn đúng nơi sửa

Một lỗi thường gặp là sửa ở **một instance trong scene** rồi vô tình **Apply** vào prefab nguồn, khiến nhiều scene khác đổi theo.

| Bạn muốn | Nên thao tác ở đâu? | Kết quả kỳ vọng |
| --- | --- | --- |
| Mọi loại enemy đều có thêm một component chung | `EnemyBase.prefab` | Các variant/instance kế thừa, nếu không có override xung đột |
| Chỉ enemy nhanh có `moveSpeed = 6` | `EnemyFast.prefab` | Không thay đổi `EnemyBase` và `EnemyTank` |
| Mọi vũ khí blaster dùng âm thanh mới | `WeaponBlaster.prefab` | Các nested instance chưa override nhận âm thanh mới |
| Chỉ một blaster của Tank có âm lượng khác | Nested instance của weapon trong `EnemyTank` | Một override tại tầng Tank |
| Đội hình mặc định giãn cách thành 6 đơn vị | `EnemyWave.prefab` | Các đội hình instance chưa override vị trí con sẽ nhận thay đổi |
| Chỉ `EnemyWave_A` trong `Level01` đặt gần cổng | Instance `EnemyWave_A` trong scene | Một scene override, không đổi prefab asset |

### Quy trình kiểm tra Overrides

1. **Chọn đúng đối tượng** trong Hierarchy hoặc Prefab Mode.
2. Mở phần **Overrides** trong Inspector của prefab instance và xem các thay đổi đang lưu. Các nhãn, thanh công cụ và menu có thể khác theo Unity version.
3. Với nested prefab hoặc variant, tìm hiểu **nguồn đích của Apply**. Một giá trị có thể có nhiều tầng nhận Apply; phải xác nhận bạn đang sửa `WeaponBlaster`, `EnemyBase`, `EnemyFast` hay `EnemyWave`.
4. Dùng **Revert** khi muốn bỏ override và nhận lại giá trị từ nguồn ngay bên dưới trong chuỗi kế thừa; Revert không có nghĩa tự đặt về một hằng số duy nhất.
5. Lưu prefab/scene, mở lại và đối chiếu ít nhất một instance khác để xác nhận mức lan truyền như dự kiến.

**Ví dụ:** Bạn đổi `moveSpeed` của `Fast_01` trong `EnemyWave` từ 6 thành 7. Nếu **Apply** vào `EnemyFast.prefab`, tất cả nơi dùng EnemyFast mà không override thuộc tính đó có thể đổi thành 7. Nếu chỉ muốn đội hình này chạy nhanh hơn, hãy **lưu override vào `EnemyWave.prefab`** đúng tầng thay vì thay đổi EnemyFast nguồn. Nếu chỉ riêng `EnemyWave_A` trong Level01 cần 7, giữ override ở scene.

### Prefab Mode giúp hạn chế nhầm phạm vi

Mở prefab asset ở **Prefab Mode** để kiểm tra rõ asset đang sửa. Khi đang ở chế độ xem một prefab chứa nested instance, việc chỉnh giá trị của nested instance thường tạo override **trong prefab đang mở**; nhấn Apply đúng vị trí có thể đẩy thay đổi về prefab nguồn của nested instance.

Trước khi Apply, hãy tự hỏi: **“Mục tiêu của thay đổi là tất cả instance của nguồn, tất cả biến thể này, tất cả đội hình hay chỉ một đối tượng trong scene?”**

### Unpack không phải cách sửa lỗi override thông thường

- **Unpack Prefab** loại bỏ liên kết tới prefab ở cấp đang unpack; tùy cấu trúc, nested instances bên trong có thể vẫn giữ liên kết riêng.
- **Unpack Completely** đi sâu hơn trong cấu trúc liên kết và thường loại bỏ cả các liên kết prefab lồng liên quan.
- Kết quả cuối phụ thuộc loại instance và thao tác cụ thể được Editor cung cấp; hãy kiểm tra Hierarchy và Prefab Mode sau thao tác.

Unpack làm mất khả năng nhận cập nhật từ nguồn ở các liên kết bị bỏ. Chỉ dùng khi bạn **chủ đích tách đối tượng**; không dùng Unpack như bước mặc định để xử lý một field muốn khác giá trị.

## 7. Ví dụ C#: cùng hành vi, khác dữ liệu từ prefab variant

Một variant có thể dùng chung script với prefab gốc. Tạo `EnemyUnit.cs`:

```csharp
using UnityEngine;

public sealed class EnemyUnit : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;
    [SerializeField] private AudioSource weaponAudio;

    private int currentHealth;

    public int MaxHealth => maxHealth;
    public int CurrentHealth => currentHealth;
    public float MoveSpeed => moveSpeed;

    private void OnEnable()
    {
        // Trạng thái runtime của mỗi lần sử dụng, kể cả khi lấy từ pool.
        currentHealth = maxHealth;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || currentHealth <= 0) return;

        currentHealth = Mathf.Max(0, currentHealth - amount);
        if (currentHealth == 0)
        {
            gameObject.SetActive(false);
        }
    }

    public void PlayAttackSound()
    {
        if (weaponAudio != null)
        {
            weaponAudio.Play();
        }
    }
}
```

Trong `EnemyBase.prefab`:

- Gắn `EnemyUnit` trên root.
- Gán field `weaponAudio` tới component `AudioSource` **trên nested instance `WeaponBlaster`** nằm trong prefab hierarchy.
- Đặt `maxHealth = 100`, `moveSpeed = 3`.

Trong hai variant, thay `maxHealth`/`moveSpeed` theo bảng ở mục 3. Script C# **không đổi**: prefab/variant lưu những **giá trị serialized** khác nhau trong Inspector. Cả `EnemyFast` và `EnemyTank` có thể được `Instantiate`, và mỗi instance giữ `currentHealth` runtime riêng.

**Phạm vi mã:** `moveSpeed` là cấu hình dùng cho hệ thống di chuyển, chưa có AI/movement code trong ví dụ. `TakeDamage` dùng `SetActive(false)` để thuận tiện minh họa tái sử dụng với pool; nếu game không dùng pool, phải có cơ chế hủy/thu hồi phù hợp. `OnEnable` reset máu mỗi khi bật lại; nếu game cần hồi sinh giữ phần trăm máu cũ, thiết kế reset khác.

### Tạo instance của variant lúc chạy

Script `EnemyVariantSpawner.cs` dưới đây có thể được gắn lên GameObject đặt trong scene:

```csharp
using UnityEngine;

public sealed class EnemyVariantSpawner : MonoBehaviour
{
    [SerializeField] private EnemyUnit fastPrefab;
    [SerializeField] private EnemyUnit tankPrefab;
    [SerializeField] private Transform spawnPoint;

    public void SpawnFast()
    {
        Spawn(fastPrefab);
    }

    public void SpawnTank()
    {
        Spawn(tankPrefab);
    }

    private void Spawn(EnemyUnit prefab)
    {
        if (prefab == null)
        {
            Debug.LogWarning("Enemy variant prefab is not assigned.", this);
            return;
        }

        Transform origin = spawnPoint != null ? spawnPoint : transform;
        EnemyUnit instance = Instantiate(
            prefab, origin.position, origin.rotation);

        Debug.Log(
            "Spawned " + instance.name +
            " | maxHealth=" + instance.MaxHealth +
            " | moveSpeed=" + instance.MoveSpeed,
            instance);
    }
}
```

Trong Inspector, kéo **asset `EnemyFast.prefab`** vào `fastPrefab` và **asset `EnemyTank.prefab`** vào `tankPrefab`; nếu cần, tạo `spawnPoint` trong scene rồi gán. Gọi `SpawnFast()` hoặc `SpawnTank()` từ UI Button, input hoặc gameplay phù hợp.

Kỳ vọng log instance chưa override:

```text
EnemyFast(Clone) | maxHealth=60 | moveSpeed=6
EnemyTank(Clone) | maxHealth=220 | moveSpeed=1.5
```

Đối tượng được tạo là **instance runtime**, không tạo thêm file prefab trong Project. Các tham chiếu đến nested component (chẳng hạn `weaponAudio`) được ánh xạ theo cấu trúc instance nếu cấu hình prefab hợp lệ.

### Tham chiếu nào phù hợp trong prefab asset?

**Phù hợp:** tham chiếu tới asset trong Project hoặc tới GameObject/component nằm **bên trong chính prefab hierarchy** (bao gồm nested instance được lưu trong prefab đó).

**Không phù hợp để lưu trực tiếp vào prefab asset:** tham chiếu tới một GameObject chỉ tồn tại trong **scene cụ thể** như `Level01.Player` hoặc Canvas của `Level01`. Prefab asset tồn tại độc lập với scene; nếu cần tham chiếu scene runtime, hãy gán trên instance trong scene, truyền khi spawn hoặc dùng cơ chế tìm/đăng ký rõ ràng.

Không dùng `FindObjectOfType` hoặc tìm bằng tên trong mỗi frame chỉ để bù cho thiết kế tham chiếu không rõ ràng. Nếu cần tương tác scene, hãy quản lý vòng đời và chi phí tìm kiếm.

## 8. Tổ chức variant, nested prefab và cấu trúc dữ liệu hợp lý

### Khi nào dùng variant? Khi nào cần tách thành prefab riêng?

Một variant thích hợp khi **khung đối tượng và trách nhiệm chính giống nhau**. Nếu `EnemyTank` có thêm một vũ khí, lớp giáp và hiệu ứng, vẫn có thể dùng variant nếu cấu trúc cơ sở được chia sẻ đáng kể. Nhưng nếu Tank khác hoàn toàn về logic, xương animation, vật lý và phần lớn GameObject, một biến thể với hàng chục override sẽ khó bảo trì.

Quy tắc gợi ý:

- **Dùng variant** cho skin, tốc độ, máu, damage, quy mô collider hoặc một số khác biệt cấu trúc nhỏ trên chung nền.
- **Dùng nested prefab** cho vũ khí, vùng hiệu ứng, bảng UI, cửa tương tác hoặc mô-đun environment tái sử dụng độc lập.
- **Dùng prefab riêng** cho hệ đối tượng khác biệt lớn, để tránh kế thừa cưỡng ép.
- **Cân nhắc `ScriptableObject`** khi có nhiều dữ liệu cân bằng cần chia sẻ/chỉnh tập trung giữa nhiều prefab; đây là cách lưu dữ liệu, không tự thay thế prefab về mặt GameObject/component.

### Tránh chuỗi kế thừa quá sâu

Ví dụ chuỗi `EnemyBase → EnemyHumanoid → EnemyArmored → EnemyArmoredElite → EnemyBossElite` có thể hợp lý ở dự án cụ thể, nhưng mỗi tầng tăng độ khó tìm nguồn của một giá trị. Người đọc scene khó biết **override cuối cùng nằm ở đâu**.

Nên đặt tên có nghĩa, giữ các tầng đủ ít để người mới hiểu được, ghi rõ **nguồn nào sở hữu tính năng nào**. Khi cần đánh giá ảnh hưởng, mở Overrides và xem đúng chuỗi nguồn.

### Không nhân bản trực tiếp material dùng chung nếu chỉ muốn màu riêng

Một `MeshRenderer` có thể tham chiếu `Material` asset dùng chung. Chỉnh material asset ở Project sẽ ảnh hưởng nhiều renderer tham chiếu nó. Trong runtime, truy cập `Renderer.material` có thể tạo instance material riêng và gây cấp phát ngoài dự kiến; `sharedMaterial` tương ứng với material dùng chung. Nếu mục tiêu là các màu khác nhau cho mỗi kẻ địch nhưng dùng chung shader, cân nhắc thiết kế material/`MaterialPropertyBlock` theo render pipeline và yêu cầu batching phù hợp.

Prefab variant giúp thay **tham chiếu material** ở variant, nhưng không tự đảm bảo số draw call thấp hơn hay hiệu năng tốt hơn. Cần kiểm tra bằng Profiler/Frame Debugger theo hệ render đang dùng.

## 9. Kiểm thử tính kế thừa, overrides và cập nhật lan truyền

### Thí nghiệm A: cập nhật giá trị ở nguồn

1. Mở `EnemyBase.prefab`, để `maxHealth = 100`, `moveSpeed = 3`.
2. Tạo Fast/Tank variants, override hai field theo bảng.
3. Mở `EnemyWave.prefab`, đặt hai variant làm nested; chỉ tại `Fast_01` override `maxHealth = 80`.
4. Trong `Level01`, đặt hai instance `EnemyWave_A` và `EnemyWave_B`. Tại `EnemyWave_A/Fast_01` override `maxHealth = 90`; để `EnemyWave_B` kế thừa.
5. Đổi `EnemyBase.maxHealth` thành **120** rồi lưu. Mở lại từng prefab/scene.
6. Quan sát các giá trị ở các tầng. Kết quả mong đợi là Base 120, Fast 60, Tank 220, Fast trong Wave 80, Fast ở Wave_A 90 và Fast ở Wave_B 80.

**Kết luận:** field nào có override ở tầng liên quan sẽ không bị thay chỉ bởi việc đổi default thấp hơn.

### Thí nghiệm B: nested source cập nhật

1. Trong `WeaponBlaster.prefab`, đặt `AudioSource.volume = 0.6`.
2. Quan sát weapon nested trong EnemyBase, Fast và Tank.
3. Đổi volume nguồn sang **0.4**. Các instance **chưa override** nên nhận giá trị 0.4.
4. Trong `EnemyTank.prefab`, override riêng volume weapon thành **0.8**; sau đó đổi weapon source thành 0.3.
5. Kiểm tra Tank vẫn 0.8 trong khi những instance kế thừa khác nhận 0.3.

**Kết luận:** nested prefab vẫn kế thừa asset nguồn; override ở một variant chỉ ảnh hưởng nhánh được cấu hình.

### Thí nghiệm C: Apply và Revert theo tầng

1. Chọn `Fast_01` trong `EnemyWave.prefab`, override `moveSpeed = 7`.
2. Kiểm tra Overrides và xác định nơi lưu thay đổi: muốn chỉ đội hình này có tốc độ 7 thì giữ override trong `EnemyWave`.
3. **Revert** giá trị đó: `Fast_01` quay về `moveSpeed = 6` từ variant nguồn.
4. Chỉnh `moveSpeed` trực tiếp trong `EnemyFast.prefab` thành 7. Kiểm tra mọi instance Fast chưa override tốc độ đều kế thừa 7.
5. Hoàn tác hoặc đặt lại ví dụ nếu cần để giữ bảng dữ liệu ban đầu.

**Kết luận:** thay đổi ở nguồn variant lan rộng hơn thay đổi ở một nested instance của prefab nhóm.

### Ma trận kiểm thử

| Mã | Hành động | Cần xác minh |
| --- | --- | --- |
| PF-01 | Tạo `EnemyBase` có WeaponBlaster nested | WeaponBlaster vẫn liên kết prefab nguồn |
| PF-02 | Tạo Fast/Tank variant | Có base là EnemyBase, chỉ lưu các thay đổi cần thiết |
| PF-03 | Tạo `EnemyWave` với hai variant nested | Hierarchy nhóm giữ liên kết tới Fast/Tank |
| PF-04 | Đổi base `maxHealth = 120` | Variant/instance đã override giữ giá trị riêng |
| PF-05 | Đổi volume ở weapon source | Những nested instance chưa override nhận giá trị mới |
| PF-06 | Revert field tại nested instance | Trở về giá trị kế thừa ở tầng nguồn gần nhất |
| PF-07 | Đổi một `EnemyWave_A` trong scene | `EnemyWave_B` và prefab nguồn không đổi |
| PF-08 | `Instantiate` Fast/Tank từ C# | Log đúng thông số variant và không tạo asset mới |
| PF-09 | Xóa một instance khỏi Level01 | Prefab asset/variant vẫn tồn tại trong Project |
| PF-10 | Build và chạy trên thiết bị đích | Renderer/collider/audio hoạt động và hiệu năng phù hợp |

Chỉ xác nhận PF-10 bằng **player build thực tế**; Inspector trong Editor chứng minh được cấu hình nhưng không thay thế phép đo runtime.

## 10. Lỗi hay gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Sửa EnemyBase nhưng vài enemy không đổi | Có override tại variant/nested instance/scene instance | Xem Overrides tại từng tầng liên quan |
| Mọi kẻ địch đổi theo khi chỉ định sửa một đội hình | Apply vào prefab nguồn thay vì giữ override ở đội hình | Xác nhận nguồn đích của Apply, sửa tại đúng phạm vi |
| Nested Weapon không cập nhật khi sửa weapon prefab | Weapon đã bị unpack hoặc có override che giá trị | Kiểm tra liên kết prefab và danh sách override |
| Kéo một GameObject scene vào field của prefab asset nhưng không lưu được | Scene object không thuộc asset prefab | Chỉ lưu tham chiếu nội bộ/asset; gán đối tượng scene lúc runtime hoặc trên scene instance |
| Variant bị lệch scale/rotation so với base | Transform override hoặc parent bị biến đổi | Kiểm tra Transform ở mọi tầng; so sánh tọa độ local và world |
| Xóa instance trong scene rồi tưởng đã xóa prefab | Nhầm instance với asset | Kiểm tra cửa sổ Project; xóa instance không xóa nguồn |
| Script đổi mà variant báo Missing Script | Script lỗi compile, file/class rename hoặc meta/assembly reference mất | Kiểm tra Console, tên class/assembly, asset meta và migration |
| Thay material ở base nhưng một variant vẫn màu cũ | Variant đã override tham chiếu material | Revert đúng field nếu muốn kế thừa |
| Vũ khí lặp hoặc phát âm thanh nhiều lần | Nested trùng, nguồn âm thanh trong nhiều prefab hoặc logic runtime spawn trùng | Kiểm tra hierarchy, ownership, hoạt động của AudioSource |
| Tạo nhiều prefab/nested instance nhưng FPS giảm | Mỗi instance vẫn có component/collider/renderer/Update riêng | Profile CPU, rendering, physics, memory trên thiết bị đích |
| Chuyển scene gây MissingReferenceException | Prefab/runtime manager giữ tham chiếu scene cũ bị hủy | Gán lại scene reference và quản lý vòng đời |

### Vấn đề version control và GUID

Unity thường lưu liên kết giữa scene, prefab, material và script thông qua thông tin định danh asset trong tệp **`.meta`** cùng dữ liệu serialized. Khi đổi tên/chuyển asset, nên thao tác trong Unity Editor và đưa các `.meta` cần thiết vào version control. Tạo lại `.meta` hoặc sao chép thư mục mà làm mất metadata có thể khiến các tham chiếu prefab/material/script bị đứt.

Không nên tự sửa YAML serialized của prefab để “vá” inheritance khi chưa hiểu cấu trúc dữ liệu và phiên bản Unity. Prefab Mode và Overrides là giao diện an toàn hơn cho công việc học tập này.

## 11. Hiệu năng và giới hạn khi đưa prefab vào sản phẩm

**Nested prefab và variant giúp tái sử dụng cấu hình, không phải phép tối ưu runtime tự động**:

- Một `EnemyWave` có 10 enemy vẫn tạo **10 GameObject hierarchy với renderer, collider và MonoBehaviour tương ứng**, dù mọi child đều xuất phát từ prefab.
- Một material/mesh/audio asset dùng chung có thể giúp tái sử dụng dữ liệu, nhưng các instance có thể tiếp tục có chi phí render, vật lý, animation và xử lý riêng.
- Spawn nhiều prefab bằng `Instantiate` liên tiếp có thể gây spike; cân nhắc object pooling cho đối tượng dùng nhiều lần và thiết kế reset state của từng instance.
- Khi dỡ scene, GameObject thuộc scene thường bị hủy; asset chưa chắc được giải phóng ngay nếu còn tham chiếu từ pool, manager, Addressables hay hệ khác.
- Variant có nhiều child/component riêng vẫn phải kiểm tra **build size**, memory, CPU/GPU và GC allocations trên thiết bị đích.

Dùng **Unity Profiler** và **Frame Debugger** theo nhu cầu, so sánh cùng cảnh gameplay trên cấu hình mục tiêu. Đối với trò chơi di động, đo số lượng enemy active, thời gian của AI/physics, draw calls, shader/material variants, animation và memory. Một sơ đồ prefab gọn không bảo đảm scene chạy mượt.

## 12. Bài tập tổng hợp và tự đối chiếu

**Đề bài:** từ cấu hình ở mục 3, tạo `EnemyBase`, hai variants `EnemyFast`/`EnemyTank`, hai prefab nested `WeaponBlaster`/`HitVFX` và prefab nhóm `EnemyWave`. Trong scene `Level01` đặt hai instance đội hình. Không tạo GameObject phụ ngoài cấu trúc được yêu cầu để tránh khó so sánh.

Thực hiện:

1. Tạo `EnemyBase` với `EnemyUnit` và gán các tham chiếu nội bộ phù hợp; tạo nested weapon/VFX từ prefab assets.
2. Tạo hai variant, override `maxHealth`, `moveSpeed`, material đúng bảng; giữ những thuộc tính còn lại kế thừa.
3. Tạo `EnemyWave` chứa `Fast_01` tại localPosition `(-2,0,0)` và `Tank_01` tại `(2,0,0)`.
4. Đặt `EnemyWave_A` tại world Position `(0,0,0)`, `EnemyWave_B` tại world Position `(10,0,0)` trong `Level01` (giả định parent scene không làm biến đổi thêm). Tại `EnemyWave_A/Fast_01` override riêng máu thành **90**.
5. Đổi `EnemyBase.maxHealth` thành **120**. Kiểm tra Fast/Tank/Wave có giữ override như mô tả ở mục 9 không.
6. Đổi volume nguồn `WeaponBlaster` thành **0.4**; sau đó override volume của weapon thuộc Tank thành **0.8**. Kiểm tra nơi nào nhận 0.4 và nơi nào giữ 0.8.
7. Thử **Revert** một field trong EnemyWave; thử Apply có chủ đích sau khi xác định nguồn đích, rồi kiểm tra các instance khác.
8. Dùng `EnemyVariantSpawner` để spawn Fast/Tank lúc chạy. Kiểm tra log maxHealth/moveSpeed và quan sát hierarchy.
9. Lưu scene và prefabs, mở lại để xác nhận dữ liệu serialized; build thử một nền tảng mục tiêu nếu có thiết bị.

### Tự đối chiếu

**A. Fast, Tank và base có phải ba lớp C# khác nhau?**

Không. Chúng có thể sử dụng **cùng `EnemyUnit` MonoBehaviour**; sự khác nhau nằm ở các giá trị serialized và cấu trúc prefab variant.

**B. Khi sửa `EnemyBase.maxHealth` từ 100 lên 120, vì sao Fast vẫn 60 và Tank vẫn 220?**

Vì cả hai variant đã có **override** field đó. Chỉ nơi nào không override thuộc tính liên quan mới nhận giá trị nguồn mới.

**C. Nếu `EnemyWave_A/Fast_01.maxHealth` là 90, còn `EnemyWave_B/Fast_01` là 80, thay đổi ở đâu?**

`EnemyWave` mặc định lưu nested override 80; chỉ instance `EnemyWave_A` ở scene lưu override 90. Vì thế Wave_B vẫn kế thừa 80.

**D. Vì sao chỉnh volume trên `WeaponBlaster.prefab` có thể thay âm lượng vũ khí ở nhiều enemy?**

Vì nhiều nested weapon instances tham chiếu cùng prefab nguồn. Thuộc tính có override ở Tank không tự đổi theo nguồn.

**E. Tại sao gỡ liên kết bằng Unpack lại có thể khiến cập nhật không lan truyền?**

Vì liên kết nguồn ở cấp đã unpack bị bỏ. Những GameObject đó không còn tự kế thừa cập nhật từ prefab tương ứng.

**F. Khi nào nên dùng nested thay vì variant?**

Khi cần **lắp nhiều thành phần có thể tái sử dụng độc lập** (weapon, VFX, UI, level module). Dùng variant khi nhiều object là những **phiên bản của cùng một cấu trúc nền**.

**G. Vì sao Build có thể gặp lỗi dù prefab nhìn đúng trong Editor?**

Vì script/plugin, asset dependency, material/shader, runtime references, scene lifecycle và chi phí trên thiết bị đích còn phải được kiểm thử riêng. Việc link prefab đúng trong Project không tự xác nhận mọi chức năng runtime.

## 13. Ghi nhớ để thiết kế hệ prefab bền vững

Khi tổ chức một họ GameObject trong Unity, hãy trả lời lần lượt:

1. **Thành phần nào có thể tái sử dụng độc lập?** Tách chúng thành prefab nhỏ để lắp bằng nested prefab.
2. **Đối tượng nào là biến thể của cùng bộ khung?** Dùng prefab variant để lưu những điểm khác nhau.
3. **Giá trị nào thuộc nguồn, variant, nested instance hay scene instance?** Đọc danh sách Overrides để hiểu inheritance.
4. **Thay đổi này cần lan đến bao nhiêu nơi?** Chọn đúng cấp trước khi Apply; Revert khi muốn nhận lại giá trị kế thừa.
5. **Có tham chiếu hoặc hiệu năng nào cần kiểm tra trên player?** Kiểm thử scene, MonoBehaviour, collider, renderer, audio, tài nguyên và thiết bị đích.

**Nested prefab mô tả cấu trúc chứa thành phần; prefab variant mô tả cấu hình kế thừa.** Kết hợp có chủ đích hai cơ chế này giúp dự án GAME_UNITY giảm lặp, quản lý thay đổi an toàn và phát triển scene/prefab hiệu quả hơn khi trò chơi mở rộng.
