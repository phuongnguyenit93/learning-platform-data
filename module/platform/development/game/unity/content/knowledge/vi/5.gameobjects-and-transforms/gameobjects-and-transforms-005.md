# Quản lý tag, layer và quy tắc nhận diện đối tượng

## Mục tiêu học tập

Trong Unity, một scene có thể chứa hàng trăm GameObject: nhân vật, quái, vật phẩm, camera, collider, hiệu ứng, giao diện và prefab được tạo trong lúc chơi. Để lập trình C# và `MonoBehaviour` hoạt động đúng, nhóm cần thống nhất **cách nhận diện đối tượng** và **cách lọc những nhóm đối tượng tham gia một thao tác**. Hai công cụ cơ bản là **Tag** và **Layer**, nhưng chúng phục vụ các mục đích khác nhau.

Sau bài học thuộc chương **GameObject và Transform** của module **GAME_UNITY**, bạn có thể:

1. Tạo, gán và kiểm tra tag/layer trong Inspector và Project Settings.
2. Phân biệt Tag, Layer, Sorting Layer, tên GameObject, tham chiếu đối tượng và component.
3. Dùng `CompareTag`, `gameObject.layer` và `LayerMask` để nhận diện/lọc đối tượng an toàn.
4. Thiết lập bộ lọc camera, raycast và ma trận va chạm cho game 2D/3D.
5. Xây dựng quy ước đặt tên, quản lý prefab và kiểm thử để tránh lỗi khi đổi scene hoặc build lên thiết bị.
6. Chọn đúng cơ chế nhận diện khi triển khai gameplay, vật lý, hình ảnh, âm thanh và quản lý tài nguyên.

**Ý chính:** Tag trả lời câu hỏi “đối tượng thuộc loại/vai trò nào?”, Layer trả lời “đối tượng tham gia nhóm xử lý nào?”, còn tham chiếu và component trả lời “đây là đúng đối tượng hoặc khả năng mà tôi cần tương tác không?”.

## 1. GameObject, component và các cơ chế phân loại

Một GameObject là thực thể trong scene hoặc prefab. Nó có `Transform`, có thể có các component như `Collider2D`, `Rigidbody`, `AudioSource`, `SpriteRenderer` hoặc script `MonoBehaviour`. Trong Inspector, GameObject có hai ô **Tag** và **Layer** nằm gần tên đối tượng.

| Công cụ | Thuộc về | Một GameObject có thể có bao nhiêu? | Dùng khi nào? |
| --- | --- | --- | --- |
| **Tag** | Thuộc tính `GameObject.tag` | **Một tag** tại một thời điểm. | Đánh dấu vai trò như `Player`, `Enemy`, `Collectible` để nhận diện theo ngữ nghĩa. |
| **Layer** | Thuộc tính `GameObject.layer` (chỉ số nguyên) | **Một layer** tại một thời điểm. | Lọc camera, phép truy vấn vật lý, va chạm và một số hệ thống dựng hình. |
| **Sorting Layer** | Thuộc tính của renderer hỗ trợ sắp xếp, ví dụ `SpriteRenderer.sortingLayerID` | Một Sorting Layer cho renderer tương ứng. | Quy định nhóm thứ tự vẽ sprite/UI trong quy trình render phù hợp. **Không phải Layer vật lý**. |
| **Component/type** | Component gắn trên GameObject | Nhiều loại và nhiều instance tùy thiết kế. | Xác nhận đối tượng có năng lực cụ thể, như `Damageable` hoặc `InteractableDoor`. |
| **Reference** | Field được gán trong Inspector hoặc truyền vào từ code | Có thể tham chiếu một đối tượng cụ thể. | Camera theo dõi **đúng nhân vật này**, UI hiển thị **đúng kho đồ này**. |
| **Tên GameObject** | `GameObject.name` | Không bắt buộc duy nhất. | Giúp tổ chức Hierarchy, tìm và gỡ lỗi; không nên là định danh gameplay đáng tin cậy. |

Ví dụ một prefab nhân vật có thể được đặt như sau:

~~~text
PlayerRoot (Tag: Player, Layer: Characters)
├── Visual (SpriteRenderer, Sorting Layer: Characters)
├── FeetSensor (Collider2D, Layer: PlayerSensors)
└── Weapon (Collider2D, Layer: PlayerHitbox)
~~~

Ở đây **Tag** trên `PlayerRoot` mô tả vai trò “người chơi”; các **Layer** trên từng GameObject điều khiển nhóm tương tác vật lý; **Sorting Layer** của `Visual` quản lý thứ tự vẽ sprite. Con không mặc nhiên được “sao chép theo thời gian” mọi Tag/Layer của cha khi mã thay đổi chúng. Khi đổi Layer trong Inspector, Unity có thể hỏi có áp dụng cho các đối tượng con không; hãy chọn theo mục đích, nhất là khi con dùng hitbox/sensor riêng.

Một quy tắc kiến trúc quan trọng: **Tag và Layer là thông tin phân loại, không phải hệ thống nhận dạng duy nhất cho mọi instance**. Trong multiplayer, save/load hoặc object pooling, nhiều đối tượng có thể chung Tag/Layer. Các hệ thống đó cần ID hoặc tham chiếu riêng.

## 2. Tag: gắn nhãn vai trò cho GameObject

### 2.1. Tạo và gán tag

Một tag là giá trị tên, ví dụ `Player`, `Enemy`, `Collectible` hoặc `Checkpoint`. Nhiều GameObject có thể cùng một tag, nhưng **một GameObject chỉ mang một tag** tại một thời điểm.

Quy trình trong Editor:

1. Chọn GameObject trong **Hierarchy**.
2. Ở đầu **Inspector**, mở danh sách **Tag**.
3. Chọn tag đã có, hoặc **Add Tag...** để mở **Edit > Project Settings > Tags and Layers** (tên giao diện tùy phiên bản Editor).
4. Thêm tag có tên dễ hiểu, sau đó quay lại GameObject và chọn tag đó.
5. Nếu dùng prefab, chọn đúng **prefab asset** hoặc apply thay đổi từ instance khi muốn mọi instance tương lai có cùng cấu hình; nếu chỉ đổi trên một instance trong scene, ghi nhận đó là **prefab override**.

Một số tag có sẵn gồm `Untagged`, `Player`, `MainCamera`, `GameController`, `Respawn`, `Finish` và `EditorOnly`. Một số tag tích hợp có ý nghĩa hệ thống: chẳng hạn Unity dùng `MainCamera` trong cơ chế `Camera.main`; `EditorOnly` khiến đối tượng bị loại khỏi bản build theo tài liệu Unity. Vì vậy, đừng dùng tag tích hợp chỉ vì tên có vẻ phù hợp với logic riêng.

**Tên tag cần thống nhất chính xác**, gồm cả chữ hoa/chữ thường. Tag tự định nghĩa phải tồn tại trong cấu hình project trước khi tham chiếu trong code. Trong Editor, không đổi tên trực tiếp tag đã tạo; khi cần thay quy ước, thường phải thêm tag mới, chuyển các GameObject/prefab sang tag mới rồi kiểm tra các script liên quan.

### 2.2. Kiểm tra tag trong C#

Dùng `CompareTag` để kiểm tra vai trò:

~~~csharp
using UnityEngine;

public class PlayerOnlyTrigger : MonoBehaviour
{
    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        Debug.Log("Nhân vật Player đi vào vùng kích hoạt.", this);
    }
}
~~~

**Điều kiện để thử:** tạo một GameObject có Collider đặt **Is Trigger**, đối tượng Player có Collider phù hợp và thiết lập Rigidbody theo quy tắc vật lý 3D; kiểm tra Physics Layer Collision Matrix cho phép cặp layer tương tác. Mã này dùng **3D Physics** với `Collider`. Nếu dự án dùng **2D Physics**, cần `OnTriggerEnter2D(Collider2D other)` cùng `Collider2D` và `Rigidbody2D` phù hợp.

Với `Component.CompareTag("Player")`, Unity so sánh tag của **GameObject chứa component đó**. Nếu collider nằm trên **GameObject con** còn tag `Player` ở object cha, phép kiểm tra `other.CompareTag("Player")` có thể trả false dù collider thuộc nhân vật. Trong tình huống đó hãy tìm component nhận dạng ở cha bằng `GetComponentInParent<T>()` và kiểm tra tag của **đối tượng đã tìm thấy**.

`CompareTag` được Unity khuyến nghị cho việc so sánh tag; nó cũng xác thực tên tag và tránh cấp phát bộ nhớ không cần thiết trong trường hợp kiểm tra thông thường. Cách viết `if (gameObject.tag == "Player")` dễ hiểu nhưng khi logic chỉ cần kiểm tra giá trị, ưu tiên `CompareTag`.

### 2.3. Tìm GameObject theo tag: dùng đúng hoàn cảnh

Unity có `GameObject.FindWithTag("Player")` và `GameObject.FindGameObjectsWithTag("Enemy")` để tìm đối tượng đang active phù hợp. Đây là công cụ hữu ích khi làm prototype hoặc cần khám phá các đối tượng theo nhãn, nhưng có giới hạn:

- `FindWithTag` chỉ tìm một GameObject **active**, trả `null` nếu không tìm thấy và **không bảo đảm** chọn object cụ thể nào nếu nhiều object cùng tag.
- `FindGameObjectsWithTag` trả các GameObject active mang tag tương ứng, nhưng **không nên dựa vào thứ tự** kết quả.
- Truy vấn theo tag lặp lại trong `Update`/`FixedUpdate` có thể gây chi phí; nếu cần một đối tượng ổn định, lấy tham chiếu một lần hoặc quản lý đăng ký/hủy đăng ký đối tượng.
- Tag không tồn tại hoặc đầu vào không hợp lệ có thể gây exception; hãy xác nhận tên tag trong Project Settings.
- Các đối tượng inactive, chưa instantiate, đang ở scene chưa nạp hoặc đã bị hủy không thể được bảo đảm tìm thấy.

**Nên ưu tiên field `[SerializeField]` trong Inspector, hoặc truyền tham chiếu qua phương thức `Initialize` khi có đối tượng cụ thể.** Ví dụ camera theo dõi đúng `playerTransform` được gán từ scene thay vì luôn chạy `FindWithTag("Player")`, đặc biệt khi game có nhiều nhân vật, replay hoặc multiplayer.

Ví dụ nhận tham chiếu ổn định:

~~~csharp
using UnityEngine;

public class FollowTarget : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float followSpeed = 4f;

    private void LateUpdate()
    {
        if (target == null)
            return;

        transform.position = Vector3.Lerp(
            transform.position,
            target.position,
            followSpeed * Time.deltaTime);
    }
}
~~~

Lúc này mục tiêu theo dõi không phụ thuộc vào tên GameObject hoặc “Player đầu tiên được tìm thấy”. Đối với camera thật, còn cần offset và hướng quay phù hợp; đoạn trên chỉ minh họa cách giữ **tham chiếu đối tượng**.

## 3. Layer: phân nhóm cho camera, vật lý và truy vấn

### 3.1. Tạo và gán layer

Layer là **một chỉ số nguyên từ 0 đến 31**. Một GameObject thuộc đúng một Layer, nhưng nhiều GameObject cùng Layer. Unity có các layer mặc định, ví dụ `Default`, `Ignore Raycast` và `UI`. Theo tài liệu Unity 6, **Layer 31 được Editor sử dụng nội bộ cho Preview**, do đó tránh dùng Layer này cho logic game.

Cách gán:

1. Vào **Edit > Project Settings > Tags and Layers** để xem và tạo **User Layers**, chẳng hạn `Characters`, `Environment`, `Interactable`, `PlayerHitbox`.
2. Chọn GameObject/prefab, mở danh sách **Layer** trên Inspector và chọn giá trị phù hợp.
3. Khi Unity hỏi có áp dụng cho các GameObject con không, cân nhắc từng collider/renderer. Con của nhân vật có thể cần Layer khác để raycast hoặc hitbox hoạt động đúng.
4. Kiểm tra **Camera Culling Mask**, **Physics/Physics 2D collision matrix** và các `LayerMask` mà game đang dùng.
5. Lưu thay đổi vào prefab/scene phù hợp và commit cấu hình project.

Không cần tạo Layer riêng cho mọi tag. Một nhóm `Characters` có thể chứa cả Player và Enemy nếu chúng cần cùng chính sách camera/vật lý, trong khi Tag hoặc component phân biệt ai là Player.

### 3.2. Layer index khác LayerMask

`gameObject.layer` là **chỉ số một layer**. `LayerMask` là **tập hợp nhiều layer được mã hóa bằng bit**.

Ví dụ giả định dự án quy định:

| Tên Layer | Chỉ số giả định | Bit tương ứng |
| --- | ---: | ---: |
| `Characters` | 8 | `1 << 8` = `256` |
| `Environment` | 9 | `1 << 9` = `512` |
| `Interactable` | 10 | `1 << 10` = `1024` |

Muốn tạo mask gồm `Characters` và `Interactable`, ta có thể kết hợp các bit:

~~~csharp
int mask = (1 << 8) | (1 << 10); // 1280
~~~

Nhưng **chỉ số 8 và 10 chỉ là ví dụ**: một project khác có thể gán tên vào chỉ số khác. Cách tránh hard-code chỉ số:

~~~csharp
using UnityEngine;

public class LayerCheckExample : MonoBehaviour
{
    [SerializeField] private LayerMask detectableLayers;

    private void Start()
    {
        int characterIndex = LayerMask.NameToLayer("Characters");

        if (characterIndex == -1)
        {
            Debug.LogError("Chưa định nghĩa Layer Characters.", this);
            return;
        }

        int oneLayerMask = 1 << characterIndex;
        int multiLayerMask =
            LayerMask.GetMask("Characters", "Interactable");

        bool isThisObjectIncluded =
            (detectableLayers.value & (1 << gameObject.layer)) != 0;

        Debug.Log(
            $"Single={oneLayerMask}, Multi={multiLayerMask}, " +
            $"Included={isThisObjectIncluded}",
            this);
    }
}
~~~

- `LayerMask.NameToLayer("Characters")`: trả **chỉ số layer**, hoặc `-1` nếu chưa có tên đó.
- `LayerMask.GetMask("Characters", "Interactable")`: trả **bitmask** chứa các layer được nêu; kiểm tra cấu hình Tags and Layers nếu kết quả không như mong đợi.
- `detectableLayers.value`: truy cập giá trị bitmask mà bạn đã chọn trong Inspector.
- `(mask & (1 << layerIndex)) != 0`: kiểm tra một object có thuộc nhóm được phép không.
- **Sai phổ biến:** `gameObject.layer == detectableLayers.value`, vì một vế là **chỉ số**, vế còn lại là **bitmask**. Điều này chỉ tình cờ đúng ở vài giá trị đặc biệt.

Nếu cấu hình cần nhóm layer khác nhau theo prefab, khai báo `[SerializeField] private LayerMask ...` và chọn từ Inspector giúp tránh “magic number” nằm trong code.

### 3.3. Layer và Camera Culling Mask

`Camera.cullingMask` cho phép camera quyết định những layer nào được render. Ví dụ:

- Camera gameplay render `Characters`, `Environment`, `Interactable`.
- Camera riêng hiển thị mô hình nhân vật cho giao diện có thể chỉ render Layer `CharacterPreview`.
- Một số hiệu ứng camera hoặc hệ thống ánh sáng có thêm cơ chế lọc riêng tùy render pipeline.

Đặt object vào Layer không nằm trong `cullingMask` của camera có thể khiến object **không được camera đó vẽ**, dù GameObject vẫn active, Collider còn hoạt động và script vẫn chạy.

**Camera Culling Mask không phải cài đặt va chạm**. Ẩn đối tượng khỏi một camera không tự khiến đối tượng mất va chạm. Muốn chặn va chạm, phải xét Physics Layer Collision Matrix hoặc logic/collider liên quan.

### 3.4. Layer và Physics Layer Collision Matrix

Trong game 3D, mở **Edit > Project Settings > Physics** để tìm **Layer Collision Matrix**. Với game 2D, tìm ma trận riêng trong **Physics 2D**. Hai hệ thống vật lý và các callback va chạm tương ứng là khác nhau; thiết lập matrix 3D không thay thế matrix 2D.

Ma trận quy định các cặp Layer được phép xét tương tác vật lý. Ví dụ cho game bắn súng 2D:

| Cặp layer | Quy tắc minh họa | Lý do |
| --- | --- | --- |
| `PlayerHitbox ↔ EnemyHurtbox` | **Bật** | Đạn/vũ khí Player cần phát hiện trúng Enemy. |
| `PlayerHitbox ↔ PlayerHitbox` | **Tắt** | Tránh va chạm tự gây sát thương giữa hitbox cùng nhóm nếu thiết kế không cần. |
| `Characters ↔ Environment` | **Bật** | Nhân vật cần tương tác với địa hình. |
| `VFX ↔ Characters` | **Tắt** | Hạt trang trí không cần xử lý contact vật lý với nhân vật. |

Các tên và cặp chỉ là **thiết kế minh họa**: phải xác nhận bằng Collider, Rigidbody, `isTrigger` và xử lý gameplay cụ thể. Việc bật một ô trong matrix **không tự tạo** va chạm nếu các điều kiện vật lý khác chưa thỏa. Việc tắt một ô để lọc va chạm không thay thế `LayerMask` dành riêng cho `Physics.Raycast`/`Physics2D.Raycast`.

Về hiệu năng, ma trận hợp lý giúp engine loại bớt những cặp collider không cần xử lý. Kiểm tra tác động bằng Profiler trên thiết bị đích thay vì giả định cứ thêm layer là game sẽ nhanh hơn.

### 3.5. Layer và raycast

Raycast thường dùng mask để chỉ xét các nhóm đối tượng phù hợp.

~~~csharp
using UnityEngine;

public class RaycastInteractor : MonoBehaviour
{
    [SerializeField] private Camera gameplayCamera;
    [SerializeField] private LayerMask interactableLayers;
    [SerializeField, Min(0f)] private float maxDistance = 4f;

    public bool TryFindDoor(out DoorInteractable target)
    {
        target = null;

        if (gameplayCamera == null)
            return false;

        Ray ray = new Ray(
            gameplayCamera.transform.position,
            gameplayCamera.transform.forward);

        if (!Physics.Raycast(
                ray,
                out RaycastHit hit,
                maxDistance,
                interactableLayers,
                QueryTriggerInteraction.Ignore))
        {
            return false;
        }

        // Collider có thể nằm trên một GameObject con của prefab Door.
        target = hit.collider.GetComponentInParent<DoorInteractable>();
        return target != null;
    }
}
~~~

Tạo script `DoorInteractable.cs`:

~~~csharp
using UnityEngine;

public class DoorInteractable : MonoBehaviour
{
    public void Interact()
    {
        Debug.Log("Người chơi tương tác với cửa.", this);
    }
}
~~~

Đây là ví dụ **3D Physics** (`Physics.Raycast` và `Collider`). Gắn `DoorInteractable` lên gốc prefab cửa, đặt Collider của cửa (hoặc collider con) vào Layer `Interactable` và chọn Layer đó trong `interactableLayers` trên component `RaycastInteractor`. Một script input khác có thể gọi `TryFindDoor(out var door)` rồi `door.Interact()` khi người chơi bấm nút tương tác.

Đoạn mã dùng **Layer** để lọc các collider trước khi xét chi tiết, sau đó dùng **component** để xác nhận thực sự là cửa có hành vi cần gọi. Điều đó rõ nghĩa hơn việc xem Layer `Interactable` là bằng chứng mọi object trên layer này đều có cùng một phương thức `Interact`.

Trong game 2D, thay bằng `Physics2D.Raycast` và `RaycastHit2D` theo tài liệu tương ứng; không trộn `Collider2D` với `Physics.Raycast`. Mỗi API nhận `LayerMask` đúng theo chữ ký của nó.

## 4. Sorting Layer khác hoàn toàn Layer thông thường

Ở game 2D, bạn thường thấy thêm **Sorting Layer** và **Order in Layer** trên `SpriteRenderer`:

- **Layer**: nhóm cho camera culling, physics và các truy vấn dùng LayerMask.
- **Sorting Layer**: nhóm ưu tiên vẽ sprite, ví dụ `Background`, `Characters`, `Foreground`.
- **Order in Layer**: thứ tự trong cùng Sorting Layer; giá trị lớn hơn thường được vẽ lên trước trong các trường hợp sprite sorting thông thường.
- **Z/độ sâu camera, material/render queue và loại render pipeline** cũng có thể ảnh hưởng đến thứ tự vẽ. Không dùng Sorting Layer như công tắc vật lý.

Ví dụ một prefab `Enemy` có **Tag `Enemy`**, **Layer `Characters`**, nhưng `SpriteRenderer` có **Sorting Layer `Characters`, Order in Layer `5`**. Camera/gameplay và Physics quan tâm Layer; hệ thống hiển thị sprite quan tâm Sorting Layer và order.

Cấu hình Sorting Layer cũng nằm trong **Project Settings > Tags and Layers**, nhưng đây là nhóm dữ liệu riêng. Hai mục cùng tên `Characters` không trở thành một hệ thống chung chỉ vì trùng chữ.

## 5. Quy tắc nhận diện đối tượng trong gameplay

Để tránh chọn nhầm giữa nhiều GameObject có cùng tag/layer, hãy bắt đầu từ yêu cầu thực tế:

| Câu hỏi nghiệp vụ | Cơ chế nên dùng | Ví dụ |
| --- | --- | --- |
| “Collider này thuộc người chơi hay kẻ địch?” | `CompareTag` trên đối tượng đại diện đúng, hoặc component nhận dạng. | Trigger chỉ kích hoạt khi có Player. |
| “Chỉ raycast vào vật có thể tương tác?” | `LayerMask` rồi kiểm tra component cụ thể. | Camera tìm cửa, rương, đòn bẩy. |
| “Camera phải theo đúng nhân vật đã spawn?” | Tham chiếu `Transform`/component, truyền từ spawner. | Camera của người chơi hiện tại. |
| “Object này có thể nhận sát thương?” | Component hoặc interface thể hiện khả năng (`Damageable`/`IDamageable`). | Quái, thùng gỗ và boss đều nhận damage dù khác tag. |
| “Hai object có được xét va chạm không?” | Layer và Physics/Physics 2D matrix, kết hợp Collider/Rigidbody. | Đạn người chơi bỏ qua đồng đội. |
| “Sprite nào cần nằm phía trước?” | Sorting Layer, Order in Layer và quy tắc render. | Vũ khí vẽ trước tay nhân vật. |
| “Khôi phục đúng instance sau khi load save?” | ID gameplay ổn định do dự án quản lý, kèm dữ liệu save. | Cửa số 12 vẫn mở khi load lại level. |
| “RPC/server xác định entity nào?” | ID network do hệ thống mạng quản lý. | Đồng bộ đúng Enemy instance giữa các client. |

**Không dùng `GetInstanceID()` làm ID lưu game dài hạn.** Đây là định danh runtime của đối tượng Unity, không phải hợp đồng ổn định qua các phiên chơi hoặc bản build. Nếu cần save/load, hãy thiết kế ID bền vững và bảo đảm tính duy nhất theo phạm vi scene/prefab, hoặc sử dụng hệ thống quản lý định danh có hỗ trợ rõ ràng.

**Không dùng tên GameObject để ra quyết định nghiệp vụ.** Khi `Instantiate` một prefab, tên instance có thể kèm hậu tố `(Clone)`; cùng scene có thể có nhiều đối tượng trùng tên. Tên phù hợp để con người đọc Hierarchy/log, còn tham chiếu và component thích hợp hơn để điều khiển đối tượng.

### 5.1. Nhận diện đúng khi collider nằm ở GameObject con

Đây là tình huống rất phổ biến trong prefab nhân vật:

~~~text
PlayerRoot (Tag: Player, PlayerIdentity)
└── Hitbox (Tag: Untagged, Collider2D)
~~~

Nếu script ở vật phẩm nhặt được kiểm tra `other.CompareTag("Player")` trên `Hitbox`, kết quả sẽ là **false**. Bạn có thể tìm component đại diện nhân vật trên cha.

Tạo `PlayerIdentity.cs`:

~~~csharp
using UnityEngine;

public class PlayerIdentity : MonoBehaviour
{
    // Component đánh dấu đúng gốc thực thể Player.
}
~~~

Tạo `CoinPickup2D.cs` và gắn lên vật phẩm có `Collider2D` đã bật **Is Trigger**:

~~~csharp
using UnityEngine;

public class CoinPickup2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int coinValue = 1;
    private bool collected;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected)
            return;

        // Collider có thể nằm trên con của PlayerRoot.
        PlayerIdentity player =
            other.GetComponentInParent<PlayerIdentity>();

        if (player == null || !player.CompareTag("Player"))
            return;

        collected = true;
        Debug.Log($"Nhặt {coinValue} đồng xu.", player);
        // Game thật: chuyển coinValue sang Inventory/Score của player.
        Destroy(gameObject);
    }
}
~~~

Cấu hình thử:

1. Gắn `PlayerIdentity` vào `PlayerRoot`, đặt Tag `Player` trên **root**, đặt collider/`Rigidbody2D` phù hợp lên root hoặc con.
2. Gắn `CoinPickup2D` cùng `Collider2D` với **Is Trigger** lên coin; bảo đảm physics 2D đủ điều kiện phát `OnTriggerEnter2D` và cặp Layer có thể tương tác.
3. Đưa Player/coin lại gần nhau trong Play Mode và xem Console. Mã chỉ log giá trị để giữ ví dụ độc lập; nếu có hệ thống điểm, gọi phương thức cụ thể của component quản lý điểm.
4. Tắt cặp Layer trong Physics 2D matrix và chạy lại để quan sát thay đổi. Trả cấu hình về trạng thái mong muốn trước khi lưu project.

Ví dụ dùng **component** để tìm đúng root thực thể và **tag** để xác nhận vai trò. Nếu dự án thiết kế `PlayerIdentity` chỉ tồn tại trên Player, bạn có thể bỏ kiểm tra tag và xem component là nguồn sự thật duy nhất; chọn một quy ước rõ ràng để tránh dữ liệu bị lệch.

### 5.2. Khi Tag không đủ mô tả vai trò

Một Enemy có thể đồng thời là “Boss”, “Damageable”, “Flying” và “QuestTarget”, nhưng mỗi GameObject chỉ có **một tag**. Tránh cố biểu diễn mọi thuộc tính bằng tag:

- Dùng component `BossController`, `FlyingMovement`, `QuestTarget` hoặc interface tùy kiến trúc.
- Dùng Layer cho các nhóm được engine lọc theo bitmask, không biến Layer thành cơ chế lưu mọi trạng thái nghiệp vụ.
- Dùng field dữ liệu hoặc `ScriptableObject` cho thuộc tính, cân bằng và quy tắc thay đổi trong gameplay.
- Dùng tag cho nhóm vai trò rộng và tương đối ổn định, chẳng hạn `Player` hoặc `Checkpoint`.

Ví dụ hệ thống sát thương có thể kiểm tra `IDamageable` từ collider/parent thay vì hỏi tag của từng loại vật thể. Nhờ vậy, cùng một logic tấn công hoạt động với Enemy, Boss và thùng có thể phá.

## 6. Quy ước đặt tên và quản lý trên nhiều scene/prefab

Khi nhóm nhỏ phát triển thành nhiều người cùng chỉnh scene, thiếu quy ước sẽ tạo lỗi khó phát hiện. Một cách quản lý thực dụng:

1. **Đặt tên theo công dụng**, ví dụ Tag `Player`, `Enemy`, `Collectible`; Layer `Characters`, `WorldGeometry`, `InteractionTargets`; Sorting Layer `Background`, `Actors`, `Foreground`. Không tạo nhiều tên gần giống `Enemy`/`Enemies`/`EnemyUnit` nếu không có lý do.
2. **Lập bảng chủ sở hữu**: ai được thêm/sửa Tag/Layer, mỗi tên dùng ở đâu, mục đích camera/physics, những prefab tiêu biểu, điều gì bị ảnh hưởng nếu đổi.
3. **Giữ ổn định các chỉ số Layer** khi đã có scene, prefab, camera mask hoặc collision matrix phụ thuộc; kiểm tra toàn bộ nơi tham chiếu khi đổi tên/nhóm.
4. **Ưu tiên prefab làm nguồn cấu hình** cho nhiều instance cùng vai trò; xem prefab override ở scene trước khi áp dụng thay đổi hàng loạt.
5. **Version control** các file scene/prefab và cấu hình project liên quan. Unity lưu cấu hình Tags, Layers và Sorting Layers trong `ProjectSettings/TagManager.asset`; thay đổi Physics/Physics 2D matrix còn liên quan các tệp Project Settings tương ứng. Cần commit đầy đủ thay đổi để máy đồng đội và CI tái hiện được.
6. **Thiết kế cho runtime**: object được instantiate, pool, bật/tắt, load additive hoặc giải phóng có thể xuất hiện và biến mất; dùng tham chiếu/sự kiện đăng ký thực thể thay cho tìm kiếm tag lặp lại.
7. **Kiểm thử trên target platform**: raycast, collision, hiệu ứng, âm thanh và tốc độ khung hình phải chạy đúng trên thiết bị đích; gỡ lỗi bằng Profiler và log có kiểm soát.

### Ma trận quy ước minh họa cho game 2D

| Đối tượng | Tag | Layer | Sorting Layer | Ghi chú |
| --- | --- | --- | --- | --- |
| PlayerRoot | `Player` | `Characters` | Không nhất thiết có renderer trên root | Component nhận dạng ở root. |
| Player sprite | `Untagged` | `Characters` | `Actors` | Renderer có thể nằm ở con. |
| Player attack hitbox | `Untagged` | `PlayerHitbox` | Không áp dụng | Matrix lọc đòn đánh. |
| EnemyRoot | `Enemy` | `Characters` | Không nhất thiết có renderer trên root | Enemy có component `Damageable`. |
| Enemy sprite | `Untagged` | `Characters` | `Actors` | Order in Layer tùy cảnh. |
| Coin collectible | `Collectible` | `Pickups` | `Props` | Collider trigger dùng Physics 2D. |
| Terrain | `Untagged` | `WorldGeometry` | `Background` | Va chạm với nhân vật theo matrix. |

Bảng trên là **một thiết kế khả dĩ**, không phải bộ Tag/Layer có sẵn của Unity. Phải tạo các tag/layer/sorting layer tùy chỉnh trước khi áp dụng và kiểm tra hệ thống render/physics đang sử dụng.

## 7. Những lỗi dễ gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `CompareTag("Player")` luôn false | Tag gắn ở root nhưng callback nhận collider trên con; hoặc GameObject được gán tag khác. | Xem `other.gameObject` và Hierarchy; tìm component ở parent nếu thích hợp. |
| Báo lỗi tag chưa định nghĩa | Sai chính tả hoặc tag chưa tồn tại trong Project Settings. | So tên tag chính xác, tạo và gán lại đúng. |
| GameObject nhìn thấy trong Scene view nhưng mất ở Game view | Camera `cullingMask` loại Layer đó, hoặc vấn đề renderer/camera khác. | Kiểm tra Layer của object và từng camera; kiểm tra renderer và pipeline. |
| Raycast luôn bỏ qua mục tiêu | LayerMask không có bit mục tiêu, ray không trúng collider, trigger bị bỏ qua hoặc API 2D/3D bị dùng sai. | Kiểm tra `NameToLayer/GetMask`, collider, ray origin/direction, khoảng cách và QueryTriggerInteraction. |
| `OnTriggerEnter2D` không chạy | Chưa đủ điều kiện Collider2D/Rigidbody2D, matrix 2D chặn cặp Layer, hoặc dùng nhầm callback 3D. | Kiểm tra thành phần và Physics 2D matrix. |
| Hai collider không va chạm sau khi đổi Layer | Layer Collision Matrix không cho phép, hoặc collider/rigidbody/trigger cấu hình không phù hợp. | Kiểm tra đúng ma trận Physics hoặc Physics 2D và các component. |
| Sprite vẽ sai thứ tự dù đã đổi Layer | Nhầm **Layer** với **Sorting Layer/Order in Layer**. | Xem SpriteRenderer và chính sách render đang dùng. |
| `FindWithTag` trả nhầm Player trong multiplayer | Có nhiều GameObject cùng tag, kết quả không xác định đối tượng cụ thể. | Truyền tham chiếu từ spawner/network owner. |
| Máy đồng đội có layer sai hoặc mask sai | Cấu hình project chưa được commit, hoặc dùng số index hard-code. | Kiểm tra `TagManager.asset`, scene/prefab và diff; ưu tiên tên layer trong cấu hình. |
| Nhân vật vẫn va chạm khi camera không render | Culling Mask khác với Physics matrix. | Kiểm tra hệ thống camera và physics riêng biệt. |

Đặc biệt, **không mặc định loại bỏ mọi va chạm bằng cách đổi tag**: engine không dùng Tag làm bộ lọc va chạm tổng quát. Nếu cần giảm số contact, dùng Layer Collision Matrix và thử lại với Collider/Rigidbody trong game.

## 8. Bài thực hành tổng hợp

### Tình huống

Bạn xây dựng một scene game **2D platformer** gồm một nhân vật, hai enemy, ba coin, một bức tường và một camera. Player có root chứa script `PlayerIdentity` và GameObject con chứa Collider2D. Mỗi Enemy dùng một prefab chung. Người chơi cần nhặt coin, va chạm với tường, không va chạm vật lý với coin dạng trigger như vật cản; camera chỉ vẽ các đối tượng cần hiển thị. Một sprite hiệu ứng trước nhân vật phải luôn vẽ ở phía trước.

### Yêu cầu

1. Đề xuất tối thiểu **ba tag có ý nghĩa**, các Layer phục vụ va chạm/truy vấn và Sorting Layer phục vụ thứ tự vẽ. Với từng đối tượng, lập bảng Tag/Layer/Sorting Layer và nêu lý do.
2. Tạo các tag/layer trong Project Settings rồi gán trên GameObject hoặc prefab. Kiểm tra một collider của Player nằm trên GameObject con để thấy khác biệt giữa `other.CompareTag("Player")` và `GetComponentInParent<PlayerIdentity>()`.
3. Viết `MonoBehaviour` dùng `OnTriggerEnter2D` để nhận diện Player và in log khi nhặt coin. Đảm bảo chỉ ghi log một lần ngay cả khi trigger nhận nhiều sự kiện trong quá trình tiêu hủy object.
4. Thiết lập **Physics 2D Layer Collision Matrix** sao cho cặp Layer của Player với WorldGeometry hoạt động theo thiết kế, còn các tương tác không mong muốn được tắt. Ghi lại ảnh hoặc bảng các cặp đã đổi.
5. Tạo một `LayerMask` trong script raycast hoặc overlap query, chọn ít nhất hai layer, viết đoạn mã chứng minh một GameObject có thuộc mask bằng phép kiểm tra bit.
6. Chỉnh Sorting Layer/Order in Layer cho sprite hiệu ứng; giải thích vì sao chỉnh Layer thông thường không trực tiếp giải quyết yêu cầu này.
7. Thử Play Mode, bật/tắt prefab, tạo enemy runtime và build thử trên thiết bị đích nếu có. Ghi hiện tượng khác nhau giữa scene, prefab và bản build.

### Tự đối chiếu

- Không có yêu cầu “một GameObject mang hai tag”; các vai trò phụ dùng component hoặc data.
- Có phân biệt chính xác **Layer index** với **LayerMask bitmask**; tính mask theo `1 << layerIndex`.
- Nhận diện đúng Player dù Collider2D nằm trên con, không dựa vào tên `Player(Clone)`.
- Kiểm tra physics bằng **Physics 2D matrix** và component 2D; không dùng matrix 3D cho Collider2D.
- Sorting Layer được thay đổi ở renderer, không coi nó là Layer vật lý.
- Kết quả `FindWithTag` không được dùng như danh tính duy nhất trong scene có nhiều Player.
- Thay đổi Tag/Layer, prefab, scene và Physics 2D settings được lưu/version hóa cùng nhau.

## 9. Ghi nhớ nhanh

**Tag, Layer và component không thay thế cho nhau:**

~~~text
Cần nhận diện vai trò đối tượng?
  ├─ Phân loại rộng và một vai trò chính → Tag/CompareTag
  ├─ Khả năng hoặc nhiều đặc điểm đồng thời → Component/interface
  └─ Đúng một instance cụ thể → Tham chiếu/ID của hệ thống

Cần lọc đối tượng khi engine xử lý?
  ├─ Camera hiển thị → Layer + Camera Culling Mask
  ├─ Truy vấn raycast/overlap → LayerMask + Collider
  ├─ Va chạm 2D/3D → Layer + Physics Layer Collision Matrix phù hợp
  └─ Sắp xếp vẽ sprite → Sorting Layer + Order in Layer
~~~

Tạo Tag/Layer theo **nhu cầu gameplay và hệ thống engine**, dùng tên rõ nghĩa và kiểm thử trên những prefab/scene thực tế. Một bộ quy ước nhỏ nhưng ổn định giúp code C# dễ đọc, giảm lỗi tương tác, hỗ trợ tối ưu physics và khiến việc build/phát hành game nhất quán hơn.

## Tài liệu tham khảo chính thức

1. Unity Manual, [Assign tags to GameObjects — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/tags): ý nghĩa, cách gán và các tag tích hợp.
2. Unity Manual, [The GameObject class — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/working-with-gameobjects/gameobject-fundamentals/class-game-object): Tag, Layer và component.
3. Unity Manual, [Create functional layers — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/layers/create): tạo Layer, Layer mặc định và cảnh báo Layer 31.
4. Unity Scripting API, [GameObject.CompareTag](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/GameObject.CompareTag.html) và [GameObject.FindWithTag](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/GameObject.FindWithTag.html): kiểm tra và tìm theo tag.
5. Unity Scripting API, [LayerMask](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/LayerMask.html) và [LayerMask.GetMask](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/LayerMask.GetMask.html): bitmask và các phương thức chuyển đổi.
6. Unity Scripting API, [Camera.cullingMask](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Camera-cullingMask.html): lọc Layer theo camera.
7. Unity Manual, [Use the Layer Collision Matrix to reduce overlaps](https://docs.unity3d.com/6000.0/Documentation/Manual/physics-optimization-cpu-collision-layers.html): xác định cặp Layer va chạm và đo hiệu năng.
8. Unity Manual, [Physics 2D reference](https://docs.unity3d.com/6000.0/Documentation/Manual/class-Physics2DSettings.html): thiết lập Physics 2D và ma trận va chạm.
9. Unity Scripting API, [SortingLayer](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/SortingLayer.html) và [Renderer.sortingOrder](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Renderer-sortingOrder.html): thứ tự hiển thị renderer.

> Khi dự án dùng Unity Editor khác Unity 6, hãy chọn tài liệu **đúng phiên bản Editor** đang sử dụng, kiểm tra tên menu/API và thử lại trên thiết bị mục tiêu trước khi chốt cấu hình phát hành.
