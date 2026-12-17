# Xử lý va chạm, trigger và tương tác với tilemap

> **Chương:** Vật lý 2D  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Trong game đi cảnh 2D, nhân vật phải **đứng trên nền**, **nhặt xu khi chạm vùng thu thập** và **mất máu khi đi vào vùng gai**. Cả ba đều dùng Collider2D, nhưng cách tương tác khác nhau: nền tạo **va chạm vật lý** để chặn chuyển động; đồng xu và vùng gai thường dùng **trigger** để thông báo chồng lấp mà không đẩy nhân vật ra. Khi mặt đất được vẽ bằng **Tilemap**, nhiều ô gạch còn phải tạo hình dạng va chạm thống nhất, tránh các cạnh nhỏ gây rung hoặc làm tăng chi phí tính toán.

Bài này hướng dẫn chọn đúng component 2D, xử lý `OnCollision…2D` và `OnTrigger…2D`, cấu hình `TilemapCollider2D`/`CompositeCollider2D` và thực hành một scene có **nền tilemap, xu và vùng nguy hiểm**. Nội dung tập trung vào hành vi tương tác, không lặp lại lý thuyết lực và xung lực của vật lý 3D.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Collider2D thường**, **Collider2D bật Is Trigger** và vai trò của `Rigidbody2D`.
2. Dùng đúng callback `OnCollisionEnter2D`, `OnCollisionStay2D`, `OnCollisionExit2D`, `OnTriggerEnter2D`, `OnTriggerStay2D` và `OnTriggerExit2D`.
3. Đọc thông tin va chạm qua `Collision2D` và nhận đối tượng kích hoạt qua `Collider2D`; không trộn API vật lý 2D với 3D.
4. Tạo tilemap nền có `TilemapCollider2D`, biết khi nào cần `CompositeCollider2D` để gộp hình dạng.
5. Tách tilemap **Solid** và **Hazard** để quản lý collision/trigger và layer độc lập.
6. Xử lý việc nhặt xu **chỉ một lần**, trừ máu khi vào trigger và phát hiện tiếp xúc với tilemap nền.
7. Dùng Layer Collision Matrix, LayerMask, truy vấn `Physics2D` và Profiler để kiểm tra các tình huống không nhận sự kiện.
8. Hoàn thành một thí nghiệm trong Unity Editor và hiểu các trường hợp cần kiểm thử trên bản build ở thiết bị đích.

## 2. Nền tảng: hệ vật lý 2D và Collider2D

Unity có **hai hệ vật lý riêng**. Mã 2D dùng `Rigidbody2D`, `Collider2D`, `Physics2D` và các callback có hậu tố `2D`. Mã 3D dùng `Rigidbody`, `Collider`, `Physics` và callback không có hậu tố ấy.

| Vật lý 2D | Vật lý 3D | Lưu ý |
| --- | --- | --- |
| `Rigidbody2D` | `Rigidbody` | Không dùng lẫn để giải quyết cùng một tiếp xúc. |
| `BoxCollider2D`, `CircleCollider2D` | `BoxCollider`, `SphereCollider` | Collider2D không sinh callback va chạm 3D. |
| `Collision2D` | `Collision` | Kiểu tham số của callback khác nhau. |
| `OnCollisionEnter2D` | `OnCollisionEnter` | Tên phương thức phải đúng chữ ký Unity. |
| `OnTriggerEnter2D(Collider2D other)` | `OnTriggerEnter(Collider other)` | Không gõ thiếu `2D`. |
| `Physics2D.Raycast` | `Physics.Raycast` | Trả loại hit và xử lý layer theo hệ riêng. |
| `TilemapCollider2D` | Không có đối ứng 3D trực tiếp tương đương | Dùng trong workflow Tilemap 2D. |

### 2.1. Ba loại Rigidbody2D

| Body Type | Cách chuyển động | Ứng dụng phổ biến |
| --- | --- | --- |
| **Dynamic** | Chịu mô phỏng lực, trọng lực, va chạm và lực cản. | Nhân vật, hộp vật lý, bóng, vật rơi. |
| **Kinematic** | Điều khiển chuyển động theo code; không nhận lực như Dynamic. | Platform di động, vật cản điều khiển. |
| **Static** | Không được thiết kế để di chuyển liên tục. | Nền, tường, tilemap cố định. |

Một **Collider2D không có Rigidbody2D** thường được hệ thống xử lý như collider tĩnh. Với tilemap nền, có thể chỉ dùng `TilemapCollider2D`; nếu cần `CompositeCollider2D`, cấu hình thêm `Rigidbody2D` dạng **Static** trên cùng GameObject là cách phổ biến.

**Điều kiện nhận callback:** cặp collider phải được phép tương tác theo Layer Collision Matrix và thiết lập 2D; để có tương tác động đáng tin cậy, ít nhất một bên thường cần `Rigidbody2D`. Một số cặp body type có hạn chế tiếp xúc, chẳng hạn Kinematic và Static không mặc định hoạt động như cặp Dynamic–Static. Trong bài thực hành, dùng **Player Dynamic** với collider nền/trigger tĩnh để có kịch bản rõ ràng.

### 2.2. Chọn collider theo hình học

- `BoxCollider2D`: phù hợp nhân vật dạng hộp, platform chữ nhật, cửa.
- `CircleCollider2D`: phù hợp xu tròn, viên bi, vùng thu thập đơn giản.
- `CapsuleCollider2D`: nhân vật đi cảnh, giảm tình huống mắc vào cạnh so với hộp trong một số thiết kế.
- `PolygonCollider2D`: hình phức tạp theo đường viền; hình càng phức tạp có thể càng tốn tính toán.
- `TilemapCollider2D`: tạo hình va chạm từ các ô có cấu hình collider của Tilemap.
- `CompositeCollider2D`: kết hợp hình học từ những Collider2D được cấu hình tham gia composite, thường dùng để giảm ranh giới giữa các ô liên tiếp.

Không phải sprite nào cũng cần collider theo đường viền chính xác. Collider càng đơn giản càng dễ kiểm soát va chạm và tối ưu trên thiết bị yếu.

## 3. Va chạm vật lý và trigger khác nhau thế nào?

| Thuộc tính | **Collision** | **Trigger** |
| --- | --- | --- |
| `Collider2D.isTrigger` | **false** | **true** |
| Mục tiêu | Chặn, đẩy/giải quyết tiếp xúc, tạo phản ứng vật lý. | Phát hiện vùng chồng lấp mà không dùng collider ấy làm vật cản vật lý. |
| Callback | `OnCollisionEnter2D` / `Stay` / `Exit` | `OnTriggerEnter2D` / `Stay` / `Exit` |
| Dữ liệu callback | `Collision2D`: collider, contact point, normal, vận tốc tương đối… | `Collider2D other`: collider phía bên kia. |
| Ví dụ | Chạm nền, đụng tường, va bóng. | Nhặt xu, vào checkpoint, vùng gây sát thương, mở cửa tự động. |

**Một GameObject có thể mang nhiều collider phục vụ những mục đích khác nhau**, ví dụ collider thân nhân vật để va chạm và collider trigger ở chân để dò tương tác. Khi làm vậy, phải đặt component đúng object, thiết kế layer và kiểm tra callback không xử lý một sự kiện hai lần.

### 3.1. Chu trình callback

```mermaid
flowchart TD
    A["Hai Collider2D được phép tương tác"] --> B{"Collider liên quan có Is Trigger?"}
    B -- "Không" --> C["Enter2D: bắt đầu tiếp xúc"]
    C --> D["Stay2D: còn tiếp xúc theo bước vật lý"]
    D --> E["Exit2D: ngừng tiếp xúc"]
    B -- "Có" --> F["Trigger Enter2D: bắt đầu chồng lấp"]
    F --> G["Trigger Stay2D: tiếp tục chồng lấp"]
    G --> H["Trigger Exit2D: hết chồng lấp"]
```

Sơ đồ giả định collider và body type đủ điều kiện, layer được phép tương tác và đối tượng còn tồn tại. Không nên thiết kế gameplay dựa vào việc **luôn luôn có Exit**: nếu collider/GameObject bị disable, Destroy, chuyển scene hoặc thay hình va chạm đột ngột, luồng sự kiện thực tế có thể khác mong đợi. Khi cần quản lý trạng thái “đang ở trong vùng”, phải có đường reset lúc disable/destroy hoặc khi scene thay đổi.

### 3.2. Callback va chạm

```csharp
private void OnCollisionEnter2D(Collision2D collision)
{
    Debug.Log($"Va vào {collision.gameObject.name}", this);

    if (collision.contactCount > 0)
    {
        ContactPoint2D contact = collision.GetContact(0);
        Debug.Log(
            $"Điểm chạm: {contact.point}; pháp tuyến: {contact.normal}",
            this
        );
    }
}
```

Đoạn trên đặt **trong một lớp `MonoBehaviour`** trên GameObject tham gia tương tác 2D. `Collision2D` có thể cung cấp nhiều contact, nên kiểm tra `contactCount` trước khi lấy contact đầu tiên.

`OnCollisionStay2D` thích hợp với một số phép kiểm tra cần biết còn tiếp xúc; tránh làm việc nặng hay phát âm thanh mỗi bước nếu chỉ muốn phát một lần. `OnCollisionExit2D` hữu ích để cập nhật trạng thái rời bề mặt khi các điều kiện callback còn được đáp ứng.

### 3.3. Callback trigger

```csharp
private void OnTriggerEnter2D(Collider2D other)
{
    if (other.CompareTag("Pickup"))
    {
        Debug.Log("Vừa vào vùng nhặt vật phẩm.", this);
    }
}
```

Phải tạo tag `Pickup` nếu muốn dùng ví dụ này, và gán đúng vào GameObject có Collider2D liên quan. Tag chỉ là một cách phân loại; với prefab có thành phần riêng, **kiểm tra component** thường cụ thể hơn (phần thực hành dùng `TryGetComponent`).

**Lưu ý:** `OnTriggerEnter2D` thường chỉ diễn ra một lần khi bắt đầu overlap, không chạy mỗi frame nhân vật còn nằm trong vùng. Nếu vùng gai cần trừ máu theo mỗi giây, bạn phải thiết kế thêm bộ đếm thời gian/cooldown cho `Stay` hoặc một hệ thống damage-over-time rõ ràng; không mặc định dùng Enter để gây sát thương liên tục.

## 4. Tilemap và va chạm theo từng ô

### 4.1. Vì sao cần TilemapCollider2D?

Tilemap cho phép vẽ nhiều ô bằng Tile Palette thay vì đặt thủ công một GameObject cho từng viên gạch. `TilemapCollider2D` tạo hình va chạm cho những ô được cấu hình có collider, giúp người chơi đứng trên nền và chạm tường theo bản đồ.

Một cấu trúc scene có thể như sau:

```text
Grid
├── SolidTilemap
│   ├── Tilemap
│   ├── TilemapRenderer
│   ├── TilemapCollider2D
│   ├── Rigidbody2D (Static, khi dùng Composite)
│   └── CompositeCollider2D (tùy chọn)
└── HazardTilemap
    ├── Tilemap
    ├── TilemapRenderer
    ├── TilemapCollider2D (Is Trigger = true)
    └── HazardZone2D
Player
├── SpriteRenderer
├── Rigidbody2D (Dynamic)
├── CapsuleCollider2D
└── PlayerContacts2D
```

Bạn có thể tổ chức nhiều Tilemap dưới một `Grid`. Mỗi Tilemap phụ trách một loại tương tác, giúp cấu hình **layer**, `Is Trigger`, material và renderer riêng.

### 4.2. Hình va chạm của tile phụ thuộc dữ liệu tile

Một tile được vẽ ra không mặc định luôn sinh collider. Tùy loại Tile/Sprite và phiên bản Unity, thuộc tính **Collider Type** của Tile có thể là:

- **None:** không tạo hình va chạm cho ô đó.
- **Grid:** hình theo ô lưới.
- **Sprite:** hình lấy từ physics shape của sprite.

Với Sprite Collider Type, hình dạng có thể phụ thuộc **physics shape** được thiết lập cho sprite. Nếu có các tile trang trí không nên cản nhân vật, dùng Tilemap riêng không có Collider hoặc đặt Collider Type = None theo thiết kế.

**Một ô có hình ảnh ≠ một ô có collision shape.** Khi nhân vật rơi xuyên nền, kiểm tra cả Tile Collider Type chứ không chỉ xem sprite đã được vẽ.

### 4.3. Gộp collider với CompositeCollider2D

Một Tilemap dài gồm nhiều ô kề nhau có thể tạo ra nhiều cạnh nhỏ. Khi nhân vật trượt dọc nền, các ranh giới này có thể gây tiếp xúc không mong muốn hoặc tăng số hình cần xử lý. `CompositeCollider2D` có thể gộp hình học của các collider thành biên chung phù hợp.

Quy trình tổng quát:

1. Trên GameObject chứa **SolidTilemap**, thêm `TilemapCollider2D`.
2. Thêm `Rigidbody2D` và đặt **Body Type = Static**.
3. Thêm `CompositeCollider2D`.
4. Cấu hình `TilemapCollider2D` tham gia composite. Ở các bản Unity cũ, thường là **Used By Composite**; ở các bản mới, có thể là **Composite Operation = Merge**. Kiểm tra tên trường thực tế trong Inspector.
5. Chọn hình học composite phù hợp: **Outlines** khi cần đường biên hoặc **Polygons** khi cần bề mặt đặc, rồi kiểm tra kết quả qua Scene view/Gizmos.
6. Chỉnh khoảng hở/độ gộp khi cần, tránh dùng các ngưỡng quá lớn khiến đường biên sai so với tile thiết kế.

Khi composite đang sở hữu hình va chạm, callback có thể nhìn thấy **`CompositeCollider2D`** thay vì `TilemapCollider2D` trực tiếp. Vì thế đừng viết logic nền chỉ dựa vào `collision.collider is TilemapCollider2D`. Dùng **LayerMask**, component đánh dấu vai trò hoặc reference tới tilemap phù hợp sẽ bền vững hơn.

**Không bắt buộc mọi Tilemap đều dùng CompositeCollider2D.** Với bản đồ nhỏ, hình ô đơn giản hoặc tile thay đổi liên tục, hãy đo lợi ích/chi phí trước khi thêm.

## 5. Layer và Physics 2D Collision Matrix

Bên cạnh `Is Trigger`, Unity còn dùng **layer** để quyết định cặp collider nào được kiểm tra va chạm. Menu thường nằm ở **Edit → Project Settings → Physics 2D → Layer Collision Matrix**.

Giả sử tạo các layer:

| Layer | Gán cho | Tương tác cần thiết |
| --- | --- | --- |
| `Player` | Player và Collider2D tương ứng | Tương tác với Ground, Pickup, Hazard. |
| `Ground` | SolidTilemap | Va chạm vật lý với Player; không cần với Pickup nếu không dùng vật lý. |
| `Pickup` | Prefab xu | Trigger với Player. |
| `Hazard` | HazardTilemap | Trigger với Player. |

Cấu hình matrix để **Player–Ground**, **Player–Pickup**, **Player–Hazard** được phép tương tác. Nếu bỏ chọn Player–Hazard, dù hai Collider2D đang chồng lấp và trigger đúng, callback có thể không xuất hiện.

**Layer và Sorting Layer khác nhau:**

- **Layer** dùng cho lọc vật lý, camera culling và các hệ thống khác.
- **Sorting Layer/Order in Layer** dùng thứ tự vẽ `SpriteRenderer`/`TilemapRenderer`; nó **không** thay cho thiết lập collision.

Khi dùng `Physics2D.Raycast`, `OverlapCircle` hay `ContactFilter2D`, có thể truyền `LayerMask` để giới hạn đối tượng cần xét. Điều này hữu ích hơn việc lấy tất cả collider rồi lọc tên GameObject.

## 6. Thực hành: nhân vật chạm nền, nhặt xu và đi vào vùng gai

### 6.1. Yêu cầu và bố trí

Dựng một scene 2D:

- Nhân vật **Player** có `Rigidbody2D Dynamic` và collider thường; rơi xuống và đứng trên **SolidTilemap**.
- Một đồng xu **Coin** có `CircleCollider2D` bật **Is Trigger**; khi Player chạm lần đầu, tăng bộ đếm một lần rồi hủy Coin.
- Các ô gai trên **HazardTilemap** dùng trigger; khi Player đi vào vùng, mất **1 HP**.
- Dùng **A/D** để di chuyển ngang trên nền (ví dụ một script nhỏ ở cuối phần).
- Kiểm tra log va chạm nền và tình huống player chỉ chạm collider trigger mà không bị đẩy ra.

Các giá trị cho demo:

| Thành phần | Giá trị | Lưu ý |
| --- | --- | --- |
| Player Position | `(0, 2, 0)` | Bắt đầu phía trên nền. |
| Player Rigidbody2D | Dynamic; Gravity Scale = 1; Freeze Rotation Z | Tránh nhân vật xoay khi tiếp xúc. |
| SolidTilemap | Tile nền dọc y = 0, layer Ground | Collider thường, không Is Trigger. |
| Coin | Gần đường đi bên phải của Player | CircleCollider2D Is Trigger. |
| HazardTilemap | Vài ô gai ở phía xa bên phải, layer Hazard | TilemapCollider2D Is Trigger. |
| Player Health | 3 HP | Mỗi lần **Enter** vùng nguy hiểm mất 1 HP. |

Đây là **một bài thực hành độc lập**. Vị trí chính xác của Coin và Hazard phụ thuộc tile size và hình nhân vật bạn vẽ; hãy đặt các đối tượng ở tầm chạm với Collider2D của Player.

### 6.2. Tạo SolidTilemap

1. Tạo scene 2D mới và lưu thành `Assets/Scenes/Physics2DContactLab.unity`.
2. Đảm bảo dự án đã có chức năng **2D Tilemap Editor** tương thích (cài qua Package Manager nếu menu Tilemap chưa xuất hiện).
3. Tạo **GameObject → 2D Object → Tilemap → Rectangular**; Unity tạo `Grid` và một Tilemap con.
4. Đổi tên Tilemap con thành `SolidTilemap`, gán layer `Ground` (tạo layer nếu chưa có).
5. Tạo các Tile asset/Sprite phù hợp bằng workflow Tile Palette và tô một dải nền ở khu vực y = 0.
6. Kiểm tra mỗi Tile nền có **Collider Type** khác None, rồi thêm `TilemapCollider2D` lên **SolidTilemap**; để `Is Trigger = false`.
7. Nếu cần bề mặt liền mạch, thực hiện bước CompositeCollider2D ở mục 4.3. Thí nghiệm vẫn có thể bắt đầu chỉ với TilemapCollider2D.
8. Kiểm tra trong Scene view bằng chế độ xem collider/Gizmos và lưu scene.

### 6.3. Tạo HazardTilemap

1. Tạo thêm Tilemap con thuộc cùng Grid, đổi tên `HazardTilemap`.
2. Gán layer `Hazard` và vẽ một đoạn ô gai trong khu vực Player có thể đi qua.
3. Các Tile gai phải có Collider Type phù hợp; thêm `TilemapCollider2D` và bật **Is Trigger**.
4. Gắn component `HazardZone2D` (code bên dưới) vào **cùng GameObject có TilemapCollider2D**.
5. Để vùng gai **không bị dùng làm nền cứng**, giữ nó là trigger và đặt các ô solid riêng ở SolidTilemap.

Trong bài mẫu, HazardTilemap chỉ dùng TilemapCollider2D trigger, chưa cần composite. Nếu sau này dùng CompositeCollider2D, cần xác định **Collider2D nào thực sự được engine sử dụng** và đặt Is Trigger ở collider composite tương ứng.

### 6.4. Tạo Player và Coin

**Player:**

1. Tạo một Sprite GameObject tên `Player` với `SpriteRenderer`.
2. Thêm `Rigidbody2D`, đặt Body Type = Dynamic, Gravity Scale = 1; Freeze Rotation Z.
3. Thêm `CapsuleCollider2D` hoặc `BoxCollider2D`, **Is Trigger = false**.
4. Gán layer `Player`, đặt Position `(0, 2, 0)`.
5. Gắn script `PlayerContacts2D` và tùy chọn `PlayerMotor2D` để di chuyển.

**Coin:**

1. Tạo Sprite GameObject tên `Coin` với `SpriteRenderer`.
2. Thêm `CircleCollider2D`, **Is Trigger = true**; không cần Rigidbody2D vì Player đã là Dynamic.
3. Gán layer `Pickup`.
4. Gắn `CoinPickup2D` vào **cùng GameObject với CircleCollider2D**.
5. Có thể kéo Coin vào Project để tạo prefab và đặt vài instance ở các vị trí khác nhau.

### 6.5. Script `CoinPickup2D.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CoinPickup2D : MonoBehaviour
{
    private bool collected;

    // Chỉ trả true cho lần thu thập đầu tiên.
    public bool TryCollect()
    {
        if (collected)
        {
            return false;
        }

        collected = true;

        // Ngăn collider phát thêm tiếp xúc trước khi Destroy hoàn tất.
        Collider2D hitbox = GetComponent<Collider2D>();
        hitbox.enabled = false;

        Destroy(gameObject);
        return true;
    }
}
```

Script không tự cộng điểm vì nó không biết hệ thống điểm của Player. Player hoặc một hệ thống gameplay sẽ gọi `TryCollect` và cộng xu khi nhận `true`.

**Lý do dùng cờ:** `Destroy(gameObject)` thường có hiệu lực sau khi xử lý theo vòng đời engine, không nên coi nó là bước “khóa” mọi callback tức thời. `collected` và việc tắt collider ngăn hai lượt xử lý cùng thu được một xu.

### 6.6. Script `HazardZone2D.cs`

```csharp
using UnityEngine;

public sealed class HazardZone2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int damage = 1;

    public int Damage => damage;
}
```

Gắn script lên **HazardTilemap**. Không cần một script trên từng ô gai: trong thí nghiệm, tất cả ô gai trên cùng Tilemap dùng một mức sát thương và một trigger collider. Nếu từng ô có loại sát thương riêng, cần thiết kế dữ liệu tile/lookup riêng hoặc tách tilemap theo nhóm.

### 6.7. Script chính `PlayerContacts2D.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
[RequireComponent(typeof(Collider2D))]
public sealed class PlayerContacts2D : MonoBehaviour
{
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(1)] private int maxHealth = 3;

    private int currentHealth;
    private int collectedCoins;

    private void Awake()
    {
        currentHealth = maxHealth;
    }

    private void OnCollisionEnter2D(Collision2D collision)
    {
        int otherLayerBit = 1 << collision.gameObject.layer;

        // Không phụ thuộc collider của nền là Tilemap hay Composite.
        if ((groundLayers.value & otherLayerBit) == 0)
        {
            return;
        }

        Debug.Log(
            $"Chạm nền: {collision.gameObject.name}, "
            + $"số điểm tiếp xúc = {collision.contactCount}",
            this
        );
    }

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (other.TryGetComponent<CoinPickup2D>(
            out CoinPickup2D coin))
        {
            if (coin.TryCollect())
            {
                collectedCoins++;
                Debug.Log($"Đã nhặt {collectedCoins} xu.", this);
            }

            return;
        }

        if (other.TryGetComponent<HazardZone2D>(
            out HazardZone2D hazard))
        {
            currentHealth = Mathf.Max(
                0,
                currentHealth - hazard.Damage
            );

            Debug.Log($"Chạm gai, HP còn: {currentHealth}", this);
        }
    }
}
```

Giải thích:

- `OnCollisionEnter2D` chỉ ghi nhận bề mặt thuộc `groundLayers`. Nếu nền sử dụng `CompositeCollider2D`, cách kiểm tra bằng **layer** vẫn hoạt động khi Tilemap GameObject giữ layer Ground.
- `OnTriggerEnter2D` nhận `Collider2D other`, thử lấy script **CoinPickup2D** hoặc **HazardZone2D** trên cùng GameObject có collider. Các script được gắn cùng collider theo hướng dẫn dựng scene.
- Nhặt xu **chỉ một lần** do `TryCollect` trả `false` cho lượt tiếp theo.
- Chạm gai giảm HP một lần khi **bắt đầu overlap**; nếu rời rồi đi vào lại, HP có thể giảm tiếp. Muốn sát thương liên tục khi đứng trên gai phải có chính sách cooldown riêng.
- `Mathf.Max(0, ...)` giữ HP không âm. Ở game thật, cần thêm xử lý chết, hồi sinh, bất tử tạm thời và UI.
- Script này không tự làm Player di chuyển; chỉ xử lý **tiếp xúc**.

**Quan trọng:** trong Inspector của `PlayerContacts2D`, chọn layer **Ground** cho field **Ground Layers**. Nếu bỏ trống LayerMask, Player vẫn có thể đứng trên nền vật lý nhưng bạn không thấy log “Chạm nền”.

### 6.8. Script di chuyển tùy chọn `PlayerMotor2D.cs`

Để đi tới Coin và Hazard, có thể dùng controller arcade đơn giản:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerMotor2D : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 4f;

    private Rigidbody2D body;
    private float horizontal;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void Update()
    {
        // Legacy Input Manager. Với Input System mới,
        // đọc InputAction rồi lưu trục horizontal.
        horizontal = 0f;

        if (Input.GetKey(KeyCode.A)) horizontal -= 1f;
        if (Input.GetKey(KeyCode.D)) horizontal += 1f;
    }

    private void FixedUpdate()
    {
#if UNITY_6000_0_OR_NEWER
        Vector2 velocity = body.linearVelocity;
#else
        Vector2 velocity = body.velocity;
#endif
        velocity.x = horizontal * speed;

#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = velocity;
#else
        body.velocity = velocity;
#endif
    }
}
```

Đây là điều khiển **vận tốc ngang** trên Rigidbody2D Dynamic, giữ vận tốc Y do trọng lực. `A/D` chỉ là lựa chọn cho bài thực hành. Nếu dự án bật riêng **Input System Package (New)**, phải dùng Input Action cho trục di chuyển; `Input.GetKey` thuộc Input Manager cũ.

Không gắn đồng thời một script khác tự đặt `transform.position` hay `Rigidbody2D.linearVelocity` theo quy tắc cạnh tranh trên cùng Player. Đảm bảo chỉ có **một chủ sở hữu chuyển động**.

### 6.9. Chạy và xác minh

1. Lưu các file C# trong `Assets/Scripts` và đợi Unity biên dịch. Sửa lỗi trong Console nếu có.
2. Gắn `CoinPickup2D` lên Coin, `HazardZone2D` lên HazardTilemap và `PlayerContacts2D` lên Player.
3. Gán **Ground Layers = Ground** và đặt **Max Health = 3**.
4. Mở **Physics 2D Layer Collision Matrix**, xác nhận các cặp Player–Ground, Player–Pickup và Player–Hazard được bật.
5. Nhấn Play: Player rơi xuống **SolidTilemap** và đứng lại; Console ghi thông tin va chạm nền.
6. Dùng A/D đi tới Coin: Coin biến mất và log **Đã nhặt 1 xu**.
7. Đi vào vùng gai: Console ghi **HP còn: 2**; tiếp tục đứng trong cùng vùng không tự trừ máu ở mỗi frame với code hiện tại.
8. Rời vùng gai rồi vào lại: HP giảm tiếp theo chính sách **mỗi lượt Enter một lần**.
9. Đổi `Is Trigger` của HazardTilemap thành false khi **Edit Mode**, thử lại: gai trở thành vật cản và callback trigger tương ứng không còn là cơ chế xử lý chính; đây là phép kiểm tra giúp phân biệt collision với trigger.

Nếu bố trí tilemap khiến Player không thể di chuyển qua gai, hãy kiểm tra Collider Type, Is Trigger và layer; tránh chồng thêm một collider **solid** lên đúng hình gai khi mong muốn chỉ nhận trigger.

## 7. Đọc thông tin tilemap tại vị trí va chạm

`TilemapCollider2D` giúp engine giải quyết tiếp xúc; đôi khi gameplay còn cần biết **ô tile** ở một vị trí để phát âm thanh bước chân, phân loại mặt đất hay thay tile khi đào.

Unity có `UnityEngine.Tilemaps.Tilemap` và các phương thức như:

```csharp
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class TileLookup2D : MonoBehaviour
{
    [SerializeField] private Tilemap solidTilemap;

    public bool HasTileAtWorldPoint(Vector3 worldPoint)
    {
        if (solidTilemap == null)
        {
            return false;
        }

        Vector3Int cell = solidTilemap.WorldToCell(worldPoint);
        return solidTilemap.HasTile(cell);
    }
}
```

Script lấy cell tọa độ lưới từ world point và trả lời **ô có tile hay không**. Tuy nhiên:

- `HasTile` **không chứng minh tile có collider**: Tile Collider Type có thể là None.
- Điểm tiếp xúc nằm gần **ranh giới ô**, nên `WorldToCell(contact.point)` có thể chọn ô bên cạnh. Khi cần kết quả chính xác, phải xác định cách lấy mẫu vào phía trong bề mặt và xét hướng normal.
- Một CompositeCollider2D có thể gộp nhiều ô thành một đường biên; không có bảo đảm **mỗi contact tương ứng duy nhất một tile**.
- Nếu đổi tile tại runtime bằng `SetTile`, hình va chạm có thể được cập nhật ở giai đoạn/lượt xử lý sau; không giả định query vật lý trong cùng lệnh ngay sau `SetTile` đã thấy hình collider mới.

Với công việc đào/xây bản đồ, nên thiết kế **dữ liệu tile gameplay** riêng (ví dụ loại nền, độ cứng, sát thương) thay vì dùng duy nhất `SpriteRenderer` hoặc tên tile để quyết định logic.

## 8. Kiểm tra tiếp xúc bằng Physics2D query

Callback phù hợp khi muốn **phản ứng với sự kiện**. Nhưng có trường hợp cần chủ động hỏi trạng thái hiện tại, ví dụ “có nền dưới chân không?” trước khi cho phép nhảy.

Một phép raycast đơn giản:

```csharp
using UnityEngine;

public sealed class GroundProbe2D : MonoBehaviour
{
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(0.01f)] private float probeDistance = 0.7f;

    public bool IsGroundBelow()
    {
        RaycastHit2D hit = Physics2D.Raycast(
            transform.position,
            Vector2.down,
            probeDistance,
            groundLayers
        );

        return hit.collider != null;
    }
}
```

Gắn script trên một **GroundCheck** Transform được đặt tại vùng chân Player hoặc chỉnh khoảng cách phù hợp. Nếu đặt origin ở tâm sprite mà `probeDistance` ngắn hơn nửa chiều cao nhân vật, query có thể không thấy nền dù đang đứng trên nó.

Trong game thật:

- Cân nhắc `OverlapCircle` hoặc `Collider2D.Cast` nếu ray đơn dễ trượt mép.
- Loại trừ layer của chính Player và các trigger không liên quan.
- Xác định khoảng cách, hướng normal và số bước kiểm tra phù hợp với tốc độ nhân vật.
- Không lạm dụng physics query ở nhiều component mỗi frame khi một hệ thống kiểm tra ground tập trung là đủ.
- Không coi một lần raycast là lời giải duy nhất cho mọi dạng địa hình nghiêng, one-way platform hoặc moving platform.

## 9. One-way platform và các trường hợp nâng cao

Một số game đi cảnh cần nhân vật **nhảy lên xuyên qua platform từ dưới** nhưng có thể **đứng trên platform từ phía trên**. Một phương án thường dùng là **PlatformEffector2D** kết hợp collider và cấu hình sử dụng effector theo phiên bản Unity.

Đây là một cơ chế **khác với bật Is Trigger**: nếu biến toàn bộ platform thành trigger, nhân vật sẽ không được platform đỡ theo cách collision thông thường.

Những chủ đề cần xem xét khi mở rộng:

- **PlatformEffector2D:** hướng bề mặt hợp lệ, góc cung tương tác, one-way behavior và thiết lập collider.
- **ContactFilter2D:** lọc bằng layer, độ sâu hoặc pháp tuyến trong những API hỗ trợ.
- **Continuous Collision Detection:** hỗ trợ trường hợp vật thể nhanh vượt qua collider mỏng, nhưng tăng chi phí; khả năng áp dụng tùy body type.
- **PhysicsMaterial2D:** ma sát và độ nảy tác động tới tiếp xúc nền/tường; không cần chỉnh mã callback để đổi mọi phản ứng vật lý.
- **TilemapCollider2D + Composite:** kiểm tra thời điểm tái tạo hình học nếu tile thay đổi động, cân nhắc gộp hoặc chia chunk theo yêu cầu hiệu năng.

Không áp dụng một cấu hình “chuẩn” duy nhất cho mọi thể loại. Game platformer, top-down shooter và puzzle có thể cần các body type, gravity scale, collider và filter khác nhau.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Player rơi xuyên nền | Tile Collider Type = None, thiếu TilemapCollider2D, layer bị lọc, collider bị tắt. | Kiểm tra Tilemap, Collider2D, Physics 2D Matrix và Scene Gizmos. |
| `OnCollisionEnter2D` không chạy | Collider là trigger, tên callback thiếu `2D`, cặp body type không tạo collision, hoặc layer chặn tương tác. | Kiểm tra chữ ký và Body Type, Is Trigger, Layer Matrix. |
| `OnTriggerEnter2D` không chạy | Chưa bật Is Trigger, cả hai là collider tĩnh không đủ điều kiện, layer không cho tương tác. | Đảm bảo Player Dynamic Rigidbody2D và collider đúng, kiểm tra matrix. |
| Nhân vật chạm nền nhưng log “Chạm nền” không xuất hiện | `groundLayers` chưa chọn Ground; Tilemap gán sai layer. | Chọn field Ground Layers trong Inspector và kiểm tra GameObject chứa collider. |
| Xu được nhặt nhiều lần | Nhiều callback hoặc nhiều collider xử lý cùng xu, chưa có guard. | Sử dụng `collected` và tắt collider khi thu thập. |
| Đi vào gai nhưng không mất máu | `HazardZone2D` không cùng object với trigger collider, hoặc collider/layer không đúng. | Kiểm tra vị trí component, Is Trigger và Matrix. |
| Gai liên tục trừ máu quá nhanh | Áp damage ở `OnTriggerStay2D` không có cooldown. | Dùng timer/damage interval có điều kiện, hoặc chỉ trừ ở Enter. |
| Có va chạm nhưng Player bị mắc vào khe giữa các tile | Nhiều cạnh tiếp xúc, hình tile không đều, vật liệu ma sát không phù hợp. | Kiểm tra physics shape, cân nhắc CompositeCollider2D và PhysicsMaterial2D. |
| Không thấy collider sau khi tô tile | Tile chưa có collider shape hoặc TilemapCollider2D chưa cập nhật. | Kiểm tra Collider Type, cập nhật tilemap, Scene Gizmos và thời điểm rebuild. |
| Di chuyển bằng code gây giật hoặc xuyên tường | Chỉnh Transform liên tục ở Update trên Rigidbody2D Dynamic, velocity cao hoặc physics timestep quá thưa. | Thống nhất điều khiển Rigidbody2D trong FixedUpdate; xem collision detection/interpolation. |
| `GetComponent<TilemapCollider2D>` trả null trong callback | CompositeCollider2D là collider thực tế gửi event. | Dùng layer/marker component hoặc reference Tilemap, không ràng vào kiểu collider nguồn. |
| `GetKey` báo lỗi khi Play | Dự án chỉ bật Input System mới. | Dùng InputAction hoặc cấu hình Active Input Handling tương thích cho demo. |
| FPS giảm ở bản đồ lớn | Quá nhiều collider phức tạp, tile thay đổi liên tục, query/log quá dày. | Đo Physics 2D trong Unity Profiler; tối ưu collider/tilemap và tần suất query. |

**Mẹo chẩn đoán:** bật hiển thị collider trong Scene view/Physics Debugger nếu phiên bản Unity hỗ trợ. Thử một **cặp Player Dynamic + một BoxCollider2D Static** trước, xác nhận callback, rồi mới ghép Tilemap/Composite. Điều này giúp xác định vấn đề do setup physics, do tile collider hay do script.

## 11. Bài tập tự kiểm tra

### Bài 1 — Chọn callback

Một người chơi cần: (A) đứng trên nền; (B) nhặt đồng xu; (C) đi vào checkpoint; (D) chạm tường để bật âm thanh một lần. Hãy chọn collision hay trigger, callback Enter/Stay/Exit phù hợp và giải thích.

### Bài 2 — Sửa một đoạn mã sai

Đoạn sau được gắn trên GameObject có `Rigidbody2D`:

```csharp
private void OnCollisionEnter(Collision collision)
{
    Debug.Log("Chạm nền");
}
```

Vì sao không được gọi như mong đợi trong hệ 2D? Viết lại chữ ký chính xác và nêu ít nhất hai cấu hình Inspector cần xác nhận.

### Bài 3 — Tilemap chồng lớp

Một level có `SolidTilemap` nền đất và `HazardTilemap` gai cùng vị trí X. Lập trình viên để cả hai Collider2D **Is Trigger = false**; Player bị cản ở gai nhưng không nhận sự kiện trigger để trừ máu.

Hãy mô tả cấu hình Collider2D, layer và component cần thay để Player đứng trên nền **và** vẫn nhận sát thương khi vào vùng gai.

### Bài 4 — CompositeCollider2D

Sau khi thêm CompositeCollider2D, script dưới đây không còn log:

```csharp
if (collision.collider is TilemapCollider2D)
{
    Debug.Log("Đã chạm nền");
}
```

Hãy giải thích vì sao và đưa ra một tiêu chí nhận nền không phụ thuộc vào việc callback gửi TilemapCollider2D hay CompositeCollider2D.

### Bài 5 — Chính sách sát thương

Vùng gai cần gây **2 HP mỗi 0,5 giây** khi Player vẫn đứng trong vùng, nhưng không gây lặp mỗi bước vật lý. Hãy đề xuất cách dùng `OnTriggerEnter2D`/`Stay2D`/`Exit2D` hoặc timer trong một hệ thống damage-over-time. Nêu cách xử lý khi Player bị disable/destroy trong vùng.

### Tự đối chiếu

**Bài 1:** A dùng collision với Collider2D thường và Rigidbody2D phù hợp; B/C dùng trigger và `OnTriggerEnter2D`; D dùng `OnCollisionEnter2D` để phát âm thanh ở lượt bắt đầu tiếp xúc. `Stay` chỉ phù hợp khi cần kiểm tra liên tục; đừng dùng cho sự kiện một lần.

**Bài 2:** callback 3D `OnCollisionEnter(Collision)` không nhận va chạm 2D. Sửa thành `private void OnCollisionEnter2D(Collision2D collision)`. Kiểm tra Collider2D, Rigidbody2D Dynamic trên một bên, Is Trigger = false và Layer Collision Matrix.

**Bài 3:** SolidTilemap cần TilemapCollider2D **Is Trigger = false**, layer Ground; HazardTilemap có TilemapCollider2D **Is Trigger = true**, layer Hazard, script HazardZone2D trên GameObject có collider; Player Dynamic có Collider2D thường. Bật tương tác Player–Ground và Player–Hazard trong matrix.

**Bài 4:** Composite có thể sở hữu collider tạo tiếp xúc, nên `collision.collider` không nhất thiết là TilemapCollider2D. Dùng layer Ground hoặc một marker component trên đúng GameObject tilemap; gán LayerMask trong Inspector thay vì hard-code kiểu collider.

**Bài 5:** duy trì trạng thái đang ở vùng và timer/cooldown 0,5 giây theo đồng hồ phù hợp; `Stay` chỉ cập nhật trạng thái/kiểm tra hạn, không trừ máu mỗi callback. Khi `Exit`, disable/destroy hoặc chuyển scene, xóa trạng thái và dọn subscription/timer. Nếu có nhiều collider con hoặc nhiều vùng, cần theo dõi số vùng/collider đang overlap để không xóa nhầm trạng thái.

## 12. Checklist áp dụng vào dự án GAME_UNITY

- [ ] Dùng nhất quán `Rigidbody2D`, `Collider2D` và callback có hậu tố `2D`, không trộn API vật lý 3D.
- [ ] Phân biệt collider **solid** và **trigger** theo trách nhiệm gameplay.
- [ ] Kiểm tra Body Type, Is Trigger và Layer Collision Matrix khi callback không xuất hiện.
- [ ] Tilemap dùng Collider Type đúng; có `TilemapCollider2D` cho ô phải tương tác vật lý.
- [ ] Đã đánh giá `CompositeCollider2D` cho nền gồm nhiều tile liền nhau và kiểm tra hình học sau gộp.
- [ ] Tách Solid/Hazard/Pickup theo layer và component; không phụ thuộc tên GameObject để phát hiện tương tác.
- [ ] Logic nhặt xu có guard **chỉ một lần**; logic sát thương xác định Enter hay theo thời gian.
- [ ] Đã có đường reset trạng thái khi disable/destroy thay vì giả định luôn nhận Exit callback.
- [ ] Query Physics2D lọc bằng LayerMask, dùng origin và khoảng cách phù hợp.
- [ ] Chuyển động Rigidbody2D không bị nhiều script tranh quyền; kiểm tra FixedUpdate, Interpolation, Collision Detection.
- [ ] Đã thử trên Tilemap thường và Tilemap có Composite, xác nhận cả va chạm nền lẫn trigger hoạt động.
- [ ] Đã đo Profiler và kiểm tra thực tế trên thiết bị đích khi level có nhiều tile, vật thể hoặc hiệu ứng.

**Kết luận:** va chạm 2D giải quyết tiếp xúc vật lý, trigger báo sự kiện chồng lấp, còn TilemapCollider2D và CompositeCollider2D giúp biến bản đồ ô thành bề mặt tương tác có thể kiểm soát. Khi phân vai rõ **nền cứng, vùng nguy hiểm và vật phẩm**, thiết lập layer đúng và xử lý callback an toàn, bạn có thể xây các màn chơi 2D có scene/prefab dễ bảo trì, dễ mở rộng âm thanh–hình ảnh và dễ kiểm tra hiệu năng trong Unity.
