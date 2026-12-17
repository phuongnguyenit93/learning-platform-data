# Xây dựng quy ước prefab để bảo trì và kiểm thử ở quy mô lớn

## 1. Vì sao một dự án Unity cần quy ước prefab?

Khi làm một trò chơi bằng **Unity**, prefab giúp dùng lại cấu trúc GameObject, component, vật liệu, âm thanh và các tham chiếu. Một prefab nhân vật có thể được đặt vào nhiều scene, một prefab viên đạn có thể được `Instantiate` hàng trăm lần, còn UI có thể lắp ghép từ những prefab nút bấm nhỏ. Khi dự án phát triển, thay đổi ở một prefab gốc có thể ảnh hưởng hàng chục prefab variant và hàng trăm instance trong scene.

Không có quy ước chung, nhóm dễ gặp các vấn đề: prefab trùng tên, mất script hoặc reference, override không chủ đích, prefab phụ thuộc một GameObject chỉ tồn tại trong scene thử nghiệm, logic khởi tạo khó dùng với object pool, và thay đổi nhỏ ở prefab gốc làm nhiều level hỏng mà không ai phát hiện.

Bài học thuộc chương **Prefab** trong module `GAME_UNITY` trình bày cách tổ chức prefab phục vụ quá trình thiết kế scene, lập trình C# với `MonoBehaviour`, kết hợp hình ảnh/âm thanh/vật lý và kiểm thử trên các thiết bị đích. Sau bài học, bạn có thể:

- Phân loại **Prefab Asset**, **Prefab Instance**, **Prefab Variant** và **Nested Prefab**, biết khi nào dùng mỗi loại.
- Đề xuất quy ước thư mục, tên gọi, cấu trúc Hierarchy, dependency và phạm vi thay đổi.
- Phân biệt **thay đổi prefab gốc** với **instance override**; kiểm soát tác động của `Apply`, `Revert` và `Unpack`.
- Thiết kế prefab không phụ thuộc ngầm vào một scene, dễ sinh ra bằng script và tái sử dụng qua nhiều level.
- Thiết lập kiểm tra bằng tay, EditMode test, PlayMode test và quy trình review trước khi merge.

Quy ước dưới đây là **một mẫu tham khảo** cho nhóm phát triển, không phải quy tắc Unity áp đặt. Nhóm nên thống nhất, viết thành tài liệu dự án và tự động hóa những tiêu chí đo được.

## 2. Phân biệt các loại prefab và phạm vi ảnh hưởng

| Khái niệm | Mô tả | Thay đổi lan truyền thế nào? |
| --- | --- | --- |
| **Prefab Asset (prefab gốc)** | Tài sản dạng `.prefab` lưu trong Project, chứa cấu trúc GameObject/component có thể dùng lại | Sửa prefab asset sẽ ảnh hưởng những instance và variant kế thừa thuộc tính tương ứng, trừ nơi đã có override |
| **Prefab Instance** | Bản thể của prefab trong scene hoặc được tạo lúc runtime | Có thể có **instance overrides** riêng; các thay đổi chưa Apply vẫn tồn tại ở cấp instance |
| **Prefab Variant** | Prefab asset kế thừa một prefab khác, lưu tập override có chủ đích | Khi prefab gốc thay đổi, variant nhận những thay đổi chưa bị override; các override của variant được ưu tiên |
| **Nested Prefab** | Một prefab chứa instance của prefab khác trong Hierarchy | Prefab con vẫn liên kết với asset nguồn của nó; thay đổi có thể trải qua nhiều tầng override |
| **Model Prefab** | Prefab được Unity tạo từ file model nhập vào (ví dụ FBX) | Phần model nguồn thường được điều chỉnh bằng file nhập/import settings; muốn mở rộng gameplay, thường dùng một prefab wrapper hoặc variant |

Ví dụ mô hình kế thừa:

```text
PFB_EnemyBase.prefab
├── Animator
├── Rigidbody2D
├── Collider2D
└── EnemyView
    └── VisualRoot

PFB_EnemySlime.prefab (Variant của PFB_EnemyBase)
└── Override: tốc độ, sprite, dữ liệu enemy

PFB_EnemyArmored.prefab (Variant của PFB_EnemyBase)
└── Override: máu, visual/giáp, cấu hình AI
```

Đây là **quan hệ thừa kế asset**; một variant không nhất thiết có cấu trúc file con như cây trên. Nếu bạn sửa component chung ở `PFB_EnemyBase`, các variant có thể nhận thay đổi; nếu sửa giá trị đã override ở `PFB_EnemySlime`, giá trị này thường không tự đổi theo base nữa. Đó là lý do cần theo dõi override.

## 3. Định nghĩa quy ước tên và vị trí

### 3.1. Một ví dụ cấu trúc thư mục

```text
Assets/
└── _Game/
    ├── Prefabs/
    │   ├── Characters/
    │   │   ├── PFB_EnemyBase.prefab
    │   │   ├── PFB_EnemySlime.prefab
    │   │   └── PFB_Player.prefab
    │   ├── Combat/
    │   │   ├── PFB_ProjectileFire.prefab
    │   │   └── PFB_ImpactSpark.prefab
    │   ├── UI/
    │   │   ├── PFB_HudRoot.prefab
    │   │   └── PFB_HealthBar.prefab
    │   └── Environment/
    │       └── PFB_CrateWood.prefab
    ├── Scripts/
    │   ├── Gameplay/
    │   └── UI/
    ├── Settings/
    │   └── Enemies/
    ├── Scenes/
    └── Tests/
        └── Editor/
```

Mẫu này dùng tiền tố `PFB_` cho prefab do nhóm sở hữu để tìm kiếm nhanh. Bạn có thể dùng quy ước khác (ví dụ `PF_`) nếu cả nhóm thống nhất; **không đổi tên hàng loạt chỉ vì sở thích cá nhân**, nhất là khi pipeline build hoặc hệ thống quản lý asset đang tham chiếu theo tên/path.

Quy tắc đề xuất:

| Thành phần | Quy ước | Ví dụ |
| --- | --- | --- |
| Prefab gốc | `PFB_<FeatureOrRole>`, tên nêu vai trò | `PFB_Player`, `PFB_ProjectileFire` |
| Variant | `PFB_<BaseRole><VariantName>`, mô tả khác biệt có ý nghĩa | `PFB_EnemySlime`, `PFB_EnemyArmored` |
| Root GameObject | Trùng tên asset khi hợp lý, không thêm `(Clone)` trong asset | `PFB_EnemySlime` |
| Child quan trọng | Tên vai trò, tránh `GameObject (4)` | `VisualRoot`, `Hitbox`, `MuzzleSocket` |
| Component C# | Lớp và file `.cs` cùng tên, trách nhiệm rõ | `EnemyHealth.cs`, `EnemyAttack.cs` |
| Tài nguyên cấu hình | Tách khỏi prefab, tên có nghĩa nghiệp vụ | `EnemyStats_Slime.asset` |

**Tên diễn tả chức năng**, không chứa số thứ tự ngẫu nhiên, môi trường cá nhân hoặc từ như `Final_Final`. Khi nhiều phiên bản thiết kế có khác biệt đáng kể, tên variant nên cho biết điểm khác biệt đó.

### 3.2. Tổ chức theo tính năng và quyền sở hữu

Với dự án lớn, có thể đặt prefab gần mã và asset thuộc tính năng, ví dụ `Assets/_Game/Features/Combat/Prefabs`, thay vì gom mọi prefab vào một thư mục chung. Dù chọn kiểu nào, cần giữ được ba điều: **một nơi sở hữu chính**, **đường dẫn ổn định** và **nhóm biết phải sửa ở đâu**.

Một bảng quyền sở hữu đơn giản trong tài liệu nhóm nên ghi: prefab nào là tài sản dùng chung, ai phụ trách kiểm tra thay đổi, các scene/variant phụ thuộc chính, và cách xác minh hành vi sau sửa. Tên người phụ trách có thể thay đổi; điều quan trọng là trách nhiệm review được phân định.

## 4. Quy ước cấu trúc Hierarchy và component

Một prefab thường dễ bảo trì hơn khi root mang **logic/chức năng chính**, còn những child có vai trò cụ thể.

```text
PFB_EnemySlime             (root: EnemyHealth, EnemyBrain, Rigidbody2D, Collider2D)
├── VisualRoot             (SpriteRenderer, Animator)
│   └── Shadow             (SpriteRenderer phụ)
├── HitVfxSocket           (Transform)
├── AudioRoot              (AudioSource)
└── HealthBarAnchor        (Transform)
```

**Quy ước đề xuất:**

1. **Root rõ trách nhiệm:** xác định root đại diện cho đối tượng gì, component nào được gọi từ bên ngoài. Không rải hệ thống gameplay quan trọng khắp các child vô danh.
2. **Child theo vai trò:** dùng `VisualRoot` để thay đổi/đảo sprite mà không vô tình di chuyển collider; dùng `Socket` cho vị trí tạo đạn, VFX hoặc HUD.
3. **Reference rõ ràng:** field `[SerializeField] private` trỏ đến component/Transform cần dùng; kiểm tra null trong Editor hoặc lúc khởi tạo. Không phụ thuộc tìm kiếm theo đường dẫn chuỗi `transform.Find("Child/Name")` nếu cấu trúc có thể đổi.
4. **Tách dữ liệu với hành vi:** chỉ số máu, tốc độ, bảng loot có thể nằm trong `ScriptableObject` cấu hình; prefab chịu trách nhiệm gắn các component và reference cần thiết.
5. **Chỉ dùng hierarchy sâu khi cần:** mỗi tầng parent tạo thêm quan hệ Transform và có thể làm khó việc nhận diện prefab nested, override, scale và logic bật/tắt.
6. **Tag, layer, physics, sorting:** thống nhất các giá trị từ Project Settings; không dựa vào tag/layer tùy ý chưa được khai báo trên máy thành viên khác.

Một số dependency có thể được Unity hỗ trợ bằng `[RequireComponent]`, nhưng attribute này **không thay thế việc xác minh prefab**. Khi thêm attribute sau khi prefab đã tồn tại, bạn vẫn cần kiểm tra các asset cũ và những tham chiếu serialized.

### 4.1. Component có hợp đồng cấu trúc rõ ràng

Ví dụ script `EnemyView.cs` yêu cầu có `SpriteRenderer` ở `VisualRoot` và một Transform dùng phát hiệu ứng trúng đòn:

```csharp
using UnityEngine;

namespace MiniRunner.Gameplay
{
    [DisallowMultipleComponent]
    public sealed class EnemyView : MonoBehaviour
    {
        [SerializeField] private SpriteRenderer _spriteRenderer;
        [SerializeField] private Transform _hitVfxSocket;

        public Transform HitVfxSocket => _hitVfxSocket;

        private void Awake()
        {
            if (_spriteRenderer == null || _hitVfxSocket == null)
            {
                Debug.LogError(
                    $"Prefab '{name}' thiếu reference của EnemyView.", this);
                enabled = false;
            }
        }

        public void SetTint(Color color)
        {
            if (_spriteRenderer != null)
            {
                _spriteRenderer.color = color;
            }
        }
    }
}
```

Gắn component lên root, sau đó kéo đúng `SpriteRenderer` và `HitVfxSocket` từ **các child của chính prefab** vào Inspector. Trong mẫu này, khi thiếu dependency, script log lỗi và tắt chính nó; các component khác không tự bị vô hiệu hóa. Khi làm sản phẩm thật, nhóm có thể yêu cầu fail test/build từ bước kiểm tra Editor để lỗi không lọt đến runtime.

`[DisallowMultipleComponent]` giúp tránh gắn trùng cùng loại component; nó không bảo đảm các reference bắt buộc đã được gán. `[RequireComponent(typeof(Rigidbody2D))]` phù hợp khi script thực sự cần Rigidbody2D trên cùng GameObject, nhưng không thể diễn tả yêu cầu “phải có một Transform child tên `HitVfxSocket`”.

### 4.2. Tránh phụ thuộc ngầm vào một scene cụ thể

Một **Prefab Asset** nên dùng được ở nhiều scene; không thiết kế nó dựa trên một reference serialized đến đối tượng **chỉ tồn tại trong scene khác**. Thay vì tìm `GameManager` hoặc `Player` bằng tên mỗi frame, có thể:

- Truyền dependency runtime khi `Instantiate`, ví dụ qua phương thức `Initialize` có kiểm tra điều kiện.
- Sử dụng một service/context do scene chủ động cung cấp với vòng đời rõ ràng.
- Đối với UI, truyền model/state từ presenter/controller của màn hình thay vì để prefab tự tìm toàn scene.
- Nếu prefab tự đủ dependency, cấu hình hoàn chỉnh các reference **nội bộ prefab** hoặc đến asset dùng chung trong Prefab Mode.

Ví dụ, prefab `PFB_HealthBar` có thể nhận điểm máu từ một phương thức `SetValue(current, max)`. Nó không cần biết scene nào chứa Player. Việc tách này giúp dựng **scene test tối thiểu** và tạo prefab runtime mà không cần khởi tạo toàn bộ game.

## 5. Quản lý Base Prefab, Variant và Nested Prefab

### 5.1. Khi nào tạo Variant?

Variant phù hợp nếu các đối tượng có **cấu trúc và hành vi nền tảng giống nhau** nhưng khác một tập thuộc tính có ý nghĩa: sprite, tốc độ, máu, vũ khí, dữ liệu cấu hình hoặc vài child bổ sung.

Ví dụ: `PFB_EnemyBase` chứa Rigidbody2D, collider và các script chung. `PFB_EnemySlime` chỉ thay sprite và asset `EnemyStats_Slime`. `PFB_EnemyArmored` thêm visual giáp, đổi asset stats. Khi sửa lỗi ở component chung trên base, các variant sẽ thừa hưởng nếu phần bị sửa không bị override tại cấp tương ứng.

Không nên tạo chuỗi variant quá sâu chỉ để thay vài số: `Base → Fast → FastRed → FastRedArmored → ...`. Lớp kế thừa nhiều tầng tăng chi phí đọc và khiến khó xác định giá trị cuối. Nếu khác biệt chủ yếu là **dữ liệu**, cân nhắc dùng các `ScriptableObject` cấu hình hoặc prefab giữ cấu trúc ổn định.

### 5.2. Nested Prefab cho thành phần có vòng đời dùng chung

`PFB_HealthBar` có thể nested trong `PFB_EnemyBase`, còn `PFB_HitEffect` có thể nested ở `HitVfxSocket`. Mỗi nested prefab giữ liên kết đến asset nguồn. Đây là cách tốt nếu thành phần con được tái sử dụng độc lập bởi nhiều nhân vật.

**Không nested chỉ để giảm số GameObject trong một file:** việc một prefab chứa nhiều prefab con có nghĩa là thay đổi asset con có thể tác động nhiều prefab cha. Hãy cân nhắc ranh giới ownership, chi phí review và nhu cầu tái sử dụng thực tế.

### 5.3. Giữ kiểm soát override

Một **override** có thể thay giá trị property, thêm/xóa component hay thêm child GameObject theo các giới hạn của Unity. Thao tác trên instance không tự sửa asset gốc cho đến khi người dùng Apply theo cấp thích hợp.

| Tình huống | Hành động nên chọn | Lý do |
| --- | --- | --- |
| Thay đổi chung cho mọi kẻ địch | Mở `PFB_EnemyBase` bằng Prefab Mode, sửa ở gốc | Một nguồn cấu trúc/chức năng chung |
| Slime cần sprite riêng | Sửa `PFB_EnemySlime` và giữ override của variant | Tránh áp sprite Slime lên base và mọi loại enemy |
| Một enemy trong scene cần tốc độ riêng cho level này | Override trên instance, ghi rõ lý do | Thay đổi chỉ thuộc scene đó |
| Nhiều scene cần cùng tốc độ variant mới | Tạo/điều chỉnh variant hoặc data asset có nghĩa rõ | Tránh lặp override tương tự ở nhiều scene |
| Instance có override ngoài ý muốn | Review rồi `Revert` đúng property/component | Khôi phục giá trị kế thừa |
| Muốn tách instance hoàn toàn khỏi asset nguồn | Cân nhắc `Unpack` và ghi lý do | Mất mối liên hệ cập nhật prefab, tăng chi phí bảo trì |

**Cảnh báo về Apply:** Khi chỉnh một instance nested hoặc một prefab variant, Unity có thể cho chọn **đích Apply ở cấp prefab khác nhau**. Áp một override từ variant về **base prefab** có thể thay đổi mọi variant liên quan. Trước khi Apply, phải đọc rõ asset đích và xem diff Git; không tự động dùng “Apply All” khi chưa hiểu phạm vi tác động.

Khi `Unpack Prefab`, instance mất liên kết với prefab asset ở cấp bị unpack; nested instance có thể vẫn giữ liên kết riêng tùy kiểu unpack. `Unpack Prefab Completely` gỡ liên kết sâu hơn. Đây là thay đổi kiến trúc, cần review thay vì xử lý tạm một lỗi reference.

### 5.4. Quy tắc về override ở quy mô lớn

1. Override được phép khi **khác biệt là ý đồ thiết kế** và có owner giải thích được.
2. Ưu tiên override trong **Variant Asset** khi khác biệt được tái sử dụng, thay vì sao chép hàng loạt instance override.
3. Giữ danh sách các property quan trọng được phép override ở cấp scene (ví dụ spawn position, một mã wave) nếu nhóm cần kiểm soát.
4. Với thay đổi root/component trọng yếu, mở ít nhất một variant và một scene tiêu biểu để kiểm tra dữ liệu thực tế.
5. Trước merge, review **Overrides** trong Inspector và diff `.prefab` (khi Unity đang dùng text serialization); không chỉ review mã C#.

## 6. Hợp đồng dữ liệu và vòng đời khi instantiate

### 6.1. Tách dữ liệu cấu hình khỏi trạng thái runtime

Một cách phổ biến để tránh hàng trăm variant chỉ khác số liệu là dùng `ScriptableObject` làm asset cấu hình:

```csharp
using UnityEngine;

namespace MiniRunner.Gameplay
{
    [CreateAssetMenu(menuName = "MiniRunner/Enemy Stats")]
    public sealed class EnemyStats : ScriptableObject
    {
        [Min(1)] public int MaxHealth = 10;
        [Min(0f)] public float MoveSpeed = 3f;
    }
}
```

`PFB_EnemySlime` có thể tham chiếu `EnemyStats_Slime.asset` và `PFB_EnemyArmored` tham chiếu `EnemyStats_Armored.asset`. Tại runtime, component đọc stats và tạo **trạng thái mutable trên instance** như `currentHealth`. Không lưu máu hiện tại của từng enemy bằng cách trực tiếp chỉnh `EnemyStats.MaxHealth` của asset: nhiều instance có thể dùng cùng cấu hình, và việc sửa `ScriptableObject` asset khi chạy trong Editor có thể có hệ quả ngoài ý muốn.

Trong dự án thật, nhóm có thể chọn các field `[SerializeField] private` cùng property chỉ đọc và xác thực giá trị. Đoạn trên ưu tiên cú pháp ngắn để minh họa asset cấu hình.

### 6.2. Instantiate và khởi tạo rõ ràng

```csharp
using UnityEngine;

namespace MiniRunner.Gameplay
{
    public sealed class EnemySpawner : MonoBehaviour
    {
        [SerializeField] private GameObject _enemyPrefab;
        [SerializeField] private Transform _spawnRoot;

        public GameObject Spawn(Vector3 position, Quaternion rotation)
        {
            if (_enemyPrefab == null || _spawnRoot == null)
            {
                Debug.LogError("EnemySpawner thiếu prefab hoặc spawn root.", this);
                return null;
            }

            GameObject enemy = Instantiate(
                _enemyPrefab, position, rotation, _spawnRoot);
            return enemy;
        }
    }
}
```

`_spawnRoot` phải là đối tượng còn sống ở **scene bạn muốn sở hữu các enemy**. Khi instance được gắn vào `_spawnRoot`, nó theo hierarchy và lifecycle của parent; nếu parent inactive thì instance chưa active in hierarchy. Nếu dùng `Instantiate` không có parent trong workflow nhiều scene, hãy kiểm tra `gameObject.scene` và chuyển root sang scene đích khi phù hợp bằng `SceneManager.MoveGameObjectToScene`.

Nếu prefab cần được `Initialize` bằng dữ liệu trước khi hành vi hoạt động, nhớ rằng `Awake/OnEnable` có thể được gọi **ngay lúc Instantiate** đối với đối tượng active. Không thiết kế `Awake` phụ thuộc một field chỉ được gán sau khi `Instantiate` hoàn thành. Bạn có thể dùng prefab inactive, factory kiểm soát thời điểm kích hoạt, hoặc tách khởi tạo nội bộ trong `Awake` khỏi cấu hình runtime truyền sau.

### 6.3. Prefab và object pooling

Một đối tượng pooled có thể trải qua nhiều lần `OnEnable/OnDisable` mà **không lặp lại `Awake`**. Vì vậy:

- Tham chiếu nội bộ và việc khởi tạo cố định thường đặt ở `Awake`.
- Reset trạng thái theo lượt spawn tại thời điểm nhận object từ pool hoặc `OnEnable` nếu lifecycle đó đúng với dự án.
- Hủy đăng ký event trong `OnDisable` nếu đăng ký ở `OnEnable`.
- Dọn callback, tween, coroutine, hiệu ứng âm thanh còn chạy khi trả về pool theo chính sách nhóm.
- Test prefab cả **lần spawn đầu** và **lần lấy lại từ pool**; không mặc định việc tắt/bật GameObject đồng nghĩa hủy/tạo mới.

Khi dùng Addressables, quy trình `InstantiateAsync` / `ReleaseInstance` còn phụ thuộc vào vòng đời handle và quản lý reference của Addressables; nhóm cần thống nhất cách release với tài nguyên đã được tải.

## 7. An toàn tham chiếu, .meta và quản lý phiên bản

Các scene, prefab và asset khác trong Unity thường sử dụng **GUID** từ tệp `.meta` và thông tin định danh nội bộ để lưu reference. Nếu bạn xóa hoặc làm mất `.meta` khiến Unity cấp GUID mới, nhiều prefab/scene có thể mất tham chiếu dù tên file không đổi.

**Quy ước Git/version control:**

1. Commit cùng lúc `.prefab` và tệp `.prefab.meta`, cũng như metadata của script, texture, material và các thư mục liên quan.
2. Di chuyển/đổi tên asset bằng cửa sổ **Project** trong Unity khi có thể; nếu thao tác ngoài Editor, giữ nguyên và di chuyển đúng cặp tệp asset + `.meta`.
3. Với dự án dùng Git, cấu hình **Visible Meta Files** và **Force Text** trong Project Settings nếu phù hợp quy trình version control; diff YAML không phải lúc nào cũng dễ đọc nhưng hữu ích cho review.
4. Không ghi đè prefab khác bằng cách copy file và xóa `.meta` khi muốn giữ reference cũ; tạo variant/asset mới theo quy trình rõ ràng.
5. Với prefab nhiều người sửa, tránh chỉnh cùng lúc các child hoặc serialized property trong nhiều branch mà không đối chiếu ở Unity sau merge.
6. Những prefab được tải bằng khóa Addressables cần quy ước **key/label/asset reference** ổn định; đổi tên/đường dẫn phải kiểm tra cả hệ thống tải tài nguyên.

Không sửa GUID trong YAML thủ công để “khôi phục nhanh” khi thiếu reference nếu chưa hiểu rõ nguồn tham chiếu. Khôi phục từ version control và kiểm tra bằng Unity Editor thường an toàn hơn.

## 8. Kiểm thử prefab theo nhiều tầng

Ở quy mô lớn, một prefab có thể “trông đúng” trong Inspector nhưng hỏng khi Instantiate hoặc build. Hãy phân biệt mức kiểm tra:

| Tầng kiểm tra | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Kiểm tra asset tại EditMode** | Đảm bảo cấu trúc tĩnh và reference không lỗi | Không missing script; component bắt buộc tồn tại; field nội bộ đã gán |
| **Kiểm thử logic C# thuần** | Quy tắc gameplay không phụ thuộc scene | Tính damage, điều kiện spawn, chọn dữ liệu stats |
| **PlayMode test / scene smoke test** | Kiểm tra Instantiate, khởi tạo, tương tác, disable/reuse | Tạo enemy, kích hoạt Rigidbody/Collider, chạy AI, trả về pool |
| **Kiểm tra variant và nested** | Phát hiện override sai, base thay đổi gây lỗi | Slime giữ sprite, Armored giữ stats, HealthBar nested vẫn hoạt động |
| **Build và thử trên thiết bị đích** | Phát hiện shader/material/asset-loading và hiệu năng | Spawn 100 enemy, đo GC Alloc, CPU, memory, visual rendering |

### 8.1. Ví dụ EditMode test: phát hiện missing script trong mọi prefab

Trong Unity Test Framework, tạo test assembly dành cho **EditMode**, ví dụ tại `Assets/_Game/Tests/Editor` và cấu hình Assembly Definition dạng **Test Assemblies** (có quyền truy cập `UnityEditor`). Tạo tệp `PrefabConventionTests.cs` trong assembly này:

```csharp
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

public sealed class PrefabConventionTests
{
    [Test]
    public void OwnedPrefabs_HaveNoMissingScripts()
    {
        string[] guids = AssetDatabase.FindAssets(
            "t:Prefab", new[] { "Assets/_Game/Prefabs" });

        Assert.That(guids.Length, Is.GreaterThan(0),
            "Không tìm thấy prefab trong thư mục được kiểm tra.");

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            GameObject root = PrefabUtility.LoadPrefabContents(path);

            try
            {
                foreach (Transform node in
                    root.GetComponentsInChildren<Transform>(true))
                {
                    int missing =
                        GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(
                            node.gameObject);

                    Assert.That(missing, Is.Zero,
                        $"Missing script ở {path} / {node.name}");
                }
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }
    }
}
```

Giải thích:

- `AssetDatabase.FindAssets("t:Prefab", ...)` chỉ tìm những prefab thuộc phạm vi nhóm sở hữu. Khi prefab nằm ở nhiều feature folder, cập nhật danh sách thư mục cho đúng kiến trúc.
- `PrefabUtility.LoadPrefabContents(path)` tải nội dung prefab vào một **isolated scene** để kiểm tra. `UnloadPrefabContents` ở `finally` giải phóng nội dung tạm kể cả khi assertion thất bại.
- `GetComponentsInChildren<Transform>(true)` giúp quét cả những child inactive; `GameObjectUtility.GetMonoBehavioursWithMissingScriptCount` phát hiện script bị mất trên từng GameObject.
- Test **chỉ đọc** và không tự sửa prefab. Nếu muốn tự sửa asset, cần một công cụ riêng có kiểm soát review, backup và quy trình lưu asset.

Nếu Unity project của bạn chưa cấu hình Test Framework/test assembly, hãy tạo cấu hình theo quy trình của phiên bản Editor đang dùng. Không đặt test dùng `UnityEditor` vào assembly runtime của trò chơi. Ngoài missing script, nhóm có thể phát triển thêm các assertion về tên root, folder hợp lệ, component bắt buộc, reference null, layer, tag hay giới hạn số thành phần.

### 8.2. Kiểm thử hành vi thực trong Play Mode

Tạo scene kiểm thử tối giản chỉ có `TestRoot` và camera, không phụ thuộc các manager ở scene gameplay nếu prefab không yêu cầu. Với mỗi prefab gameplay đại diện:

1. Instantiate prefab bằng cùng factory/spawner được dùng trong game.
2. Kiểm tra các reference công khai hoặc component thiết yếu bằng `GetComponent`/`TryGetComponent`; xác nhận không có `MissingReferenceException` hay error ở Console.
3. Thực hiện hành vi ngắn: di chuyển, nhận sát thương, phát VFX/audio hoặc tương tác collider.
4. Nếu có pool, tắt/bật hoặc release/reuse instance, kiểm tra dữ liệu được reset đúng.
5. Destroy hoặc trả instance về pool; kiểm tra event subscription, coroutine và cache đã được dọn.
6. Thử thêm scene có scale/parent khác và cấu hình prefab inactive để kiểm tra phụ thuộc ẩn.

PlayMode test có thể chạy tự động qua Unity Test Runner; test riêng về vật lý nên đợi `FixedUpdate` hoặc sử dụng chế độ mô phỏng phù hợp, không giả định collider phải xử lý ngay trong cùng frame sau khi Instantiate. Những giá trị đo hiệu năng và hình ảnh cần xác minh trên build đại diện nếu nhắm tới thiết bị thực.

### 8.3. Đưa kiểm tra vào CI

Pipeline có thể chạy **EditMode tests** sau khi nhập asset, rồi chạy PlayMode/build smoke test theo thời gian và tài nguyên của dự án. Trong Unity batch mode, các tùy chọn thường dùng gồm `-batchmode`, `-projectPath`, `-runTests`, `-testPlatform EditMode` và `-testResults <output.xml>`; xác nhận cú pháp đúng với Unity version đang sử dụng.

Một cổng chất lượng hợp lý:

- **Bắt buộc:** không lỗi biên dịch, không missing script, asset prefab chính không mất reference bắt buộc, test cơ bản pass.
- **Theo phạm vi thay đổi:** khi sửa prefab base, kiểm thử các variant/scene phụ thuộc; khi sửa material, animation hoặc audio, kiểm thử trên build/thiết bị đại diện.
- **Bằng chứng review:** ghi prefab đã thay đổi, danh sách variant/scene chịu tác động, kết quả test và ảnh/video chỉ khi thay đổi có ảnh hưởng trực quan.

Không cần ép mọi prefab chạy tất cả test nặng sau mỗi lần chỉnh một thuộc tính; phân cấp test giúp phản hồi nhanh mà vẫn bao quát rủi ro.

## 9. Quy trình review và thay đổi prefab có kiểm soát

Ví dụ một thành viên muốn thêm khả năng phát hiệu ứng trúng đòn cho tất cả enemy:

1. **Xác định nguồn chung:** `PFB_EnemyBase` có đúng là asset sở hữu hành vi cần sửa hay không?
2. **Kiểm tra người dùng:** tìm các variant, nested prefabs và scene đang chứa instance; ghi lại những nơi có override liên quan.
3. **Sửa trong Prefab Mode:** thêm `HitVfxSocket` và tham chiếu nội bộ vào component đúng trách nhiệm. Tránh nhấn `Apply All` từ một variant khi mục tiêu là thay đổi base.
4. **Kiểm tra serialized field:** reference có được gán trong prefab asset chưa? Child inactive có cần được test không?
5. **Thử EditMode và PlayMode:** missing script, component cần thiết, Instantiate, phản hồi trúng đòn, object pool.
6. **Review diff:** xem cả script C#, prefab YAML (khi dùng text serialization), asset cấu hình và `.meta`.
7. **Thông báo phạm vi:** mô tả trong PR vì sao thay đổi là chung, biến thể nào được kiểm tra và rủi ro với scene cũ.

Nếu thay đổi là riêng một enemy, thực hiện ở variant/data asset thay vì làm base trở nên đặc thù.

### 9.1. Checklist cho người tạo và reviewer

| Mục cần kiểm tra | Câu hỏi cụ thể |
| --- | --- |
| Tên và vị trí | Prefab có đúng thư mục, tên rõ vai trò và không trùng nghĩa với asset khác? |
| Root và hierarchy | Có thể hiểu ai chịu trách nhiệm gameplay, đâu là visual, socket và child tái sử dụng? |
| Dependency | Những reference nội bộ bắt buộc đã được gán? Có phụ thuộc ngầm vào scene cụ thể? |
| Base / variant / nested | Mức kế thừa có cần thiết? Override còn đúng mục đích? Có Apply nhầm vào base? |
| Vòng đời | Có chạy được khi Instantiate, inactive/active, destroy và dùng lại qua pool? |
| Dữ liệu | Config asset có bị ghi thành trạng thái runtime dùng chung ngoài ý muốn? |
| Build | Asset, script, animator, shader, audio và layer/tag hoạt động trên nền tảng đích? |
| Version control | Có đủ `.meta` và diff được review? Tên/path thay đổi có phá asset lookup? |
| Kiểm thử | Test tự động và smoke test liên quan đã chạy? Có bằng chứng cho thay đổi quan trọng? |

## 10. Bài thực hành: chuẩn hóa một họ prefab enemy

**Tình huống:** Nhóm làm game 2D `MiniRunner` với hai loại kẻ địch: **Slime** có 20 HP, tốc độ 2 đơn vị/giây; **Armored Slime** có 50 HP, tốc độ 1 đơn vị/giây. Cả hai cùng dùng `EnemyHealth`, `EnemyBrain`, `Rigidbody2D`, `Collider2D` và một vị trí gắn hiệu ứng trúng đòn. Game có level `Forest` và `Cave`; kẻ địch được Instantiate khi vào vùng spawn. Sau đó, nhóm muốn có object pool để tái sử dụng enemy.

**Yêu cầu:**

1. Tạo thư mục prefab theo mẫu `Assets/_Game/Prefabs/Characters`; lưu `PFB_EnemyBase`, `PFB_EnemySlime` và `PFB_EnemyArmored`, trong đó hai prefab cuối là variant của base.
2. Trên base, bố trí root logic và các child `VisualRoot`, `HitVfxSocket`; gắn các component cần thiết và khai báo các reference nội bộ. Chọn cách đảm bảo prefab không phụ thuộc scene `Forest` hay `Cave`.
3. Tạo hai `EnemyStats` asset cho Slime (20 HP, 2 đơn vị/giây) và Armored (50 HP, 1 đơn vị/giây); gán mỗi asset vào variant tương ứng.
4. Cố ý thêm một override thay đổi sprite ở Slime và một visual giáp ở Armored. Mở **Overrides** để giải thích override nào nằm ở base, variant hoặc instance.
5. Instantiate mỗi variant trong cả hai scene và kiểm tra collider, AI, khả năng nhận damage, hiệu ứng và dữ liệu stats. Sau đó tắt/bật hoặc trả instance về pool để kiểm tra reset trạng thái.
6. Thêm một kiểm tra EditMode tự động phát hiện missing script theo mẫu mục 8.1; thử bỏ một script trong bản sao thử nghiệm, xác minh test phát hiện rồi khôi phục từ version control.
7. Thực hiện thay đổi chung: thêm `AudioSource` phục vụ âm thanh trúng đòn ở base. Đánh giá xem thay đổi đã xuất hiện hợp lý ở hai variant chưa, và có override nào cần điều chỉnh.

**Tự đối chiếu sau khi thực hiện:**

- `PFB_EnemyBase` chứa cấu trúc/component chung, các variant chỉ khác tài nguyên và cấu hình theo vai trò. Giá trị Slime và Armored không bị ghi nhầm vào base.
- `EnemyStats_Slime` chứa 20 HP, tốc độ 2; `EnemyStats_Armored` chứa 50 HP, tốc độ 1. Máu hiện tại của từng instance được lưu **riêng trên instance runtime**, không sửa chung ScriptableObject stats.
- Khi chỉnh `AudioSource` ở base, cả hai variant nhận thành phần đó nếu không có override/phân nhánh gây xung đột.
- Thay đổi sprite ở Slime vẫn chỉ tác động Slime; visual giáp vẫn riêng Armored.
- Prefab được Instantiate ở Forest/Cave mà không cần tìm một GameObject theo tên hoặc ID cố định của scene.
- Test missing-script thất bại khi asset thử nghiệm có script bị thiếu, pass lại sau khôi phục; test chỉ **kiểm tra**, không tự xóa component bị lỗi.
- Khi lấy object từ pool lần hai, dữ liệu runtime (ví dụ HP hiện tại, timer AI, event subscription) được reset đúng chính sách.

**Câu hỏi mở:** Nếu có thêm 30 kiểu enemy chỉ khác HP và tốc độ, bạn sẽ tạo 30 variant hay ưu tiên prefab chung dùng 30 data asset? Trường hợp nào cần một variant vì cấu trúc/hành vi khác biệt thực sự? Khi reviewer nhìn thấy 100 override ở một scene, dấu hiệu nào cho thấy nên đưa sự khác biệt vào một variant hoặc cấu hình dùng chung?

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Một thay đổi nhỏ làm nhiều enemy đổi sai sprite/stats | `Apply` override của variant vào base | Xác định asset nguồn đích trước Apply; review diff, phục hồi từ Git nếu áp sai |
| Prefab hoạt động ở scene A nhưng lỗi tại scene B | Dependency ẩn đến manager, camera hoặc object chỉ có ở scene A | Truyền dependency rõ ràng, tạo smoke scene tối giản |
| Prefab bị **Missing (Mono Script)** | Xóa/đổi tên script thiếu metadata, lỗi compile, GUID/reference không còn | Kiểm tra Console, `.meta`, Git và chạy EditMode validation |
| Tắt/bật pool làm enemy giữ HP cũ hoặc event bị nhân đôi | Khởi tạo/reset và đăng ký sự kiện sai thời điểm | Phân biệt `Awake` với `OnEnable/OnDisable` và lúc spawn/release |
| Instance có nhiều override khó giải thích | Chỉnh trực tiếp trong scene theo thời gian | Review Overrides; chuyển cấu hình được dùng lại vào variant/data asset |
| Sửa script/asset xong reference prefab mất | Di chuyển/xóa tệp ngoài Unity không giữ `.meta` | Khôi phục đúng cặp file và metadata; di chuyển bằng Project window |
| Prefab nested cập nhật không như mong đợi | Override ở nhiều tầng hoặc sửa sai prefab sở hữu | Mở đúng cấp Prefab Mode và đối chiếu override chain |
| Build thiếu hiệu ứng/âm thanh, Editor vẫn hiển thị | Cấu hình asset-loading, shader/material hoặc dependency chưa đúng nền tảng | Test build đích, kiểm tra Addressables/asset inclusion và Profiler |
| Validation tự động không thấy lỗi ở child inactive | Test chỉ quét root hoặc chỉ lấy các component active | Dùng `GetComponentsInChildren(..., true)` và kiểm tra từng node |

## 12. Kết luận

Một quy ước prefab hữu ích phải trả lời được: **asset nào là nguồn chung, ai sở hữu, khác biệt nằm ở base/variant/instance nào, dependency được cung cấp ra sao, và kiểm tra thế nào trước khi build?** Tên và thư mục tạo điều kiện tìm kiếm; cấu trúc prefab cùng hợp đồng reference giúp mở rộng gameplay; quy tắc override giảm lỗi lan truyền; kiểm thử asset và runtime giúp nhóm phát hiện vấn đề sớm. Khi các quy tắc được review và kiểm tra tự động, prefab trở thành thành phần có thể tái sử dụng và bảo trì an toàn trên nhiều scene, nền tảng và phiên bản game.

### Tài liệu Unity chính thức để tra cứu

- [Introduction to prefabs — Unity Manual](https://docs.unity3d.com/Manual/prefabs-introduction.html)
- [Create variations of prefabs — Unity Manual](https://docs.unity3d.com/Manual/PrefabVariants.html)
- [Nested Prefabs — Unity Manual](https://docs.unity3d.com/Manual/NestedPrefabs.html)
- [Prefab instance overrides — Unity Manual](https://docs.unity3d.com/Manual/PrefabInstanceOverrides.html)
- [PrefabUtility.LoadPrefabContents — Unity Scripting API](https://docs.unity3d.com/ScriptReference/PrefabUtility.LoadPrefabContents.html)
- [PrefabUtility.UnloadPrefabContents — Unity Scripting API](https://docs.unity3d.com/ScriptReference/PrefabUtility.UnloadPrefabContents.html)
- [GameObjectUtility.GetMonoBehavioursWithMissingScriptCount — Unity Scripting API](https://docs.unity3d.com/ScriptReference/GameObjectUtility.GetMonoBehavioursWithMissingScriptCount.html)
