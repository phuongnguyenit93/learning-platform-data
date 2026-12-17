# Phân biệt hệ vật lý 2D với hệ vật lý 3D trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, bạn phát triển và phát hành trò chơi với Unity, tổ chức scene, GameObject, prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một quyết định nền tảng là sử dụng **hệ vật lý 2D** hay **hệ vật lý 3D**. Hai hệ cùng tồn tại trong Unity nhưng có component, API, bộ giải va chạm và quy tắc tương tác riêng.

Bài thuộc chương **Vật lý 2D** này giúp bạn:

1. Phân biệt `Physics2D` với `Physics`, `Rigidbody2D` với `Rigidbody` và các collider tương ứng.
2. Hiểu vì sao hai vật thể trông như chạm nhau trên màn hình nhưng **không** có phản ứng vật lý.
3. Chọn hệ tọa độ, trọng lực, material, joint, raycast và callback đúng hệ.
4. Cài đặt lực đẩy và phát hiện va chạm cho nhân vật hoặc vật phẩm 2D bằng C#.
5. Dựng scene thử nghiệm, kiểm tra điều kiện trigger/collision, tính toán và xác thực trên player build.
6. Nhận diện các rủi ro khi kết hợp gameplay 2D, 2.5D và 3D trong cùng dự án.

## 1. Hai hệ vật lý là hai mô phỏng độc lập

Unity cung cấp **hệ vật lý 2D** (dựa trên công nghệ Box2D) và **hệ vật lý 3D** (dựa trên PhysX). Chúng có thể cùng hiện diện trong một scene nhưng **không tự truyền va chạm, lực, trigger hay joint giữa hai hệ**.

```mermaid
flowchart LR
    A["GameObject trong cùng scene"]
    A --> B["Physics 2D"]
    A --> C["Physics 3D"]
    B --> D["Rigidbody2D + Collider2D"]
    B --> E["Physics2D / Joint2D"]
    C --> F["Rigidbody + Collider"]
    C --> G["Physics / Joint"]
    D -. "Không tạo contact trực tiếp" .- F
```

Ví dụ, một quả bóng có `Rigidbody2D` và `CircleCollider2D` **sẽ không** đáp xuống một sàn chỉ có `BoxCollider` (3D). Ngược lại, quả bóng `Rigidbody` + `SphereCollider` (3D) không được một `BoxCollider2D` giữ lại. Sự chồng lấn hình ảnh trong Scene view không chứng minh có contact vật lý.

Đây là **quy tắc độc lập giữa hai hệ mô phỏng**, không phải lỗi của `OnCollisionEnter`. Bạn vẫn có thể viết **mã trung gian** lấy sự kiện từ hệ 2D rồi tác động lên vật 3D (hoặc ngược lại), nhưng Unity không tự tạo va chạm vật lý chéo hệ.

## 2. Bảng ánh xạ khái niệm và API

| Nhu cầu | Hệ vật lý 2D | Hệ vật lý 3D |
| --- | --- | --- |
| Body vật lý | `Rigidbody2D` | `Rigidbody` |
| Collider thông dụng | `BoxCollider2D`, `CircleCollider2D`, `CapsuleCollider2D`, `PolygonCollider2D` | `BoxCollider`, `SphereCollider`, `CapsuleCollider`, `MeshCollider` |
| API truy vấn | `Physics2D` | `Physics` |
| Tác dụng lực | `Rigidbody2D.AddForce` | `Rigidbody.AddForce` |
| Chế độ lực xung | `ForceMode2D.Impulse` | `ForceMode.Impulse` |
| Cấu hình trọng lực toàn cục | `Physics2D.gravity` (`Vector2`) | `Physics.gravity` (`Vector3`) |
| Điều chỉnh trọng lực riêng | `Rigidbody2D.gravityScale` | `Rigidbody.useGravity` cùng thiết kế lực riêng nếu cần |
| Phản hồi tiếp xúc | `OnCollisionEnter2D(Collision2D)` | `OnCollisionEnter(Collision)` |
| Phản hồi vùng trigger | `OnTriggerEnter2D(Collider2D)` | `OnTriggerEnter(Collider)` |
| Truy vấn tia | `Physics2D.Raycast` → `RaycastHit2D` | `Physics.Raycast` → `RaycastHit` |
| Vật liệu ma sát/đàn hồi | `PhysicsMaterial2D` | `Physics Material` thuộc hệ 3D |
| Liên kết cơ học | `HingeJoint2D`, `DistanceJoint2D`, `FixedJoint2D`… | `HingeJoint`, `FixedJoint`, `ConfigurableJoint`… |
| Miền mô phỏng chuyển động | Chủ yếu **X–Y**, quay quanh Z | **X–Y–Z**, quay quanh ba chiều |

Tên gần giống nhau **không có nghĩa các class có thể thay thế nhau**. `Collision2D` không kế thừa từ `Collision` và `Rigidbody2D` không phải phiên bản chỉ cần thay tên của `Rigidbody`.

**Cẩn trọng với phiên bản Unity:** một số property đổi tên theo phiên bản (ví dụ API vận tốc tuyến tính). Bài dùng `AddForce`, `MovePosition` và các kiểu cơ bản tương đối ổn định, đồng thời tránh giả định mọi tên thuộc tính 3D/2D giống nhau trong mọi phiên bản Editor.

## 3. Không gian chuyển động: XY so với XYZ

Trong game 2D phổ biến, nhân vật di chuyển trên **mặt phẳng XY**:

- `Vector2.right = (1,0)` là hướng X dương.
- `Vector2.up = (0,1)` là hướng Y dương.
- Trọng lực mặc định thường kéo vật theo **Y âm**, nhưng dự án có thể cấu hình khác trong Physics 2D.
- Góc quay của `Rigidbody2D` biểu diễn chuyển động quay trong mặt phẳng, về mặt hiển thị tương ứng trục **Z**.

Trong game 3D, mô phỏng xử lý ba thành phần không gian; một nhân vật chạy trên sàn thường dùng **XZ** cho hướng ngang và Y cho độ cao, nhưng đó là **quy ước gameplay**, không phải giới hạn của engine 3D.

### Vai trò đặc biệt của trục Z trong 2D

Sprite vẫn có `Transform.position.z`, camera và renderer vẫn dùng thứ tự hiển thị, nhưng **vật lý 2D không xem hai Collider2D là tách biệt chỉ vì chúng ở hai giá trị Z khác nhau**. Hai Collider2D trùng vị trí XY có thể tương tác dù một GameObject ở Z=0 và cái còn lại ở Z=10, nếu những điều kiện vật lý khác cho phép.

Điều này rất quan trọng khi làm parallax hoặc nhiều lớp sprite:

- `Sorting Layer` và `Order in Layer` điều khiển cách sprite được vẽ, **không điều khiển hệ va chạm**.
- Chênh lệch Z phục vụ hiển thị/camera không thay thế `Layer Collision Matrix` trong Physics 2D.
- Muốn các lớp không tương tác, dùng **layer collision filtering**, collider phù hợp hoặc thiết kế tách đối tượng rõ ràng.

Đừng nhầm “game nhìn từ trên xuống” với “game luôn dùng physics 3D”. Một game top-down có thể dùng hoàn toàn **XY + Rigidbody2D**; còn game có hình ảnh 2D nhưng nhân vật chạy trong thế giới 3D có thể chọn physics 3D. **Hình thức sprite hay camera orthographic không quyết định hệ vật lý.**

## 4. Body type trong 2D: Dynamic, Kinematic và Static

`Rigidbody2D.bodyType` có ba chế độ chính:

| `RigidbodyType2D` | Ai quyết định chuyển động? | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| `Dynamic` | Physics solver, lực, trọng lực, tiếp xúc | Bóng rơi, vật phẩm bị đẩy | Có thể tác dụng `AddForce`; thường cần Collider2D |
| `Kinematic` | Script/animation xác định chuyển động | Bệ trượt 2D, cửa kéo ngang | Không nhận lực/trọng lực như dynamic; tương tác contact tùy cấu hình |
| `Static` | Không dùng để di chuyển trong gameplay thông thường | Nền, tường, chướng ngại cố định | Phù hợp Collider2D hầu như đứng yên |

Ngoài ra, **Collider2D không thuộc bất kỳ Rigidbody2D nào** thường được hệ vật lý 2D xem là **static collider**. Nếu Collider2D nằm dưới một parent có `Rigidbody2D`, nó có thể thuộc **compound body** của parent; kiểm tra `Collider2D.attachedRigidbody` để xác định.

`RigidbodyType2D.Static` **không phải** cùng khái niệm với checkbox **Static** trong Inspector của GameObject. Checkbox này liên quan những hệ thống tối ưu/authoring khác; vai trò của body 2D do các component vật lý quyết định.

### Khác biệt đáng chú ý với kinematic

Với `Rigidbody2D` ở chế độ Kinematic, **thiết lập `Use Full Kinematic Contacts`** ảnh hưởng đến các cặp contact được tạo với những body không dynamic. Theo cấu hình mặc định thông dụng, kinematic chủ yếu tương tác contact với dynamic; nếu muốn xử lý contact giữa kinematic–kinematic hoặc kinematic–static, phải tìm hiểu tính năng này và kiểm thử trường hợp cụ thể.

Không nên suy từ “hai collider chạm nhau” rằng hệ physics tự đẩy kinematic ngược lại như dynamic. Một bệ có quỹ đạo do script quy định vẫn cần logic riêng nếu muốn dừng trước tường.

## 5. Dựng thí nghiệm 2D và 3D ngay trong một scene

Tạo scene `ComparePhysicsLab` với hai cụm bố trí cách nhau trên trục X:

```text
ComparePhysicsLab
├── Floor2D              [BoxCollider2D, không Rigidbody2D]
├── Ball2D               [CircleCollider2D, Rigidbody2D Dynamic]
├── Floor3D              [BoxCollider, không Rigidbody]
├── Ball3D               [SphereCollider, Rigidbody Dynamic]
├── Main Camera
└── Light (nếu cần cho vật liệu 3D)
```

Gợi ý bố trí (đơn vị Unity):

| Đối tượng | Position | Collider / Body |
| --- | --- | --- |
| `Floor2D` | `(-4,-2,0)` | BoxCollider2D, rộng 6, cao 0.5 |
| `Ball2D` | `(-4,2,0)` | CircleCollider2D bán kính 0.5; Rigidbody2D Dynamic, Gravity Scale 1 |
| `Floor3D` | `(4,-2,0)` | BoxCollider kích thước (6,0.5,2) |
| `Ball3D` | `(4,2,0)` | SphereCollider bán kính 0.5; Rigidbody Dynamic, Use Gravity bật |

Tạo vật thể/renderer thích hợp để thấy cả hai cụm. Trong scene thử, dùng một **camera orthographic** quan sát theo hướng Z; với vật liệu/ánh sáng 3D, cấu hình sao cho sphere và box được nhìn thấy. Kiểm tra vị trí collider trong Scene view, bật Gizmos nếu cần.

**Kỳ vọng:** Ball2D rơi và chạm Floor2D; Ball3D rơi và chạm Floor3D. Hai hệ được mô phỏng độc lập dù cùng scene.

### Thí nghiệm đổi sàn chéo hệ

1. **Dừng Play Mode** để tránh dữ liệu đang bị physics thay đổi.
2. Tạo một `WrongFloor` ở vị trí phù hợp dưới Ball2D, **chỉ có `BoxCollider` 3D**, không có `BoxCollider2D`.
3. Tắt `Floor2D` hoặc tạm di chuyển nó ra xa.
4. Chạy Play: **Ball2D không được WrongFloor 3D giữ lại**. Thay lại `BoxCollider2D` thì có thể tiếp xúc.
5. Lặp ý tưởng với Ball3D và một nền chỉ có `BoxCollider2D`.

Đừng diễn giải kết quả như “2D collider xuyên 3D vì độ dày quá mỏng”; chúng ở **hai hệ physics khác nhau**. Để phép thử rõ ràng, bảo đảm ball và floor không chồng bất kỳ collider cùng hệ nào khác.

## 6. Vận tốc, lực và trọng lực: giống ý nghĩa, khác API

Về vật lý, cả hai hệ đều dùng những khái niệm **khối lượng, lực, vận tốc, xung lực và thời gian**. Nhưng kiểu dữ liệu có số chiều khác nhau:

```csharp
// Hai ví dụ nằm trong những ngữ cảnh khác nhau:
Rigidbody2D body2D = GetComponent<Rigidbody2D>();
body2D.AddForce(new Vector2(3f, 5f), ForceMode2D.Impulse);

// Trên GameObject dùng physics 3D:
Rigidbody body3D = GetComponent<Rigidbody>();
body3D.AddForce(new Vector3(3f, 5f, 0f), ForceMode.Impulse);
```

Bạn **không gọi `ForceMode.Impulse` cho `Rigidbody2D`** và cũng không dùng `ForceMode2D` cho body 3D. Tương tự, `Physics2D.gravity` không điều khiển một `Rigidbody` 3D.

### Bài toán xung lực

Một Rigidbody2D Dynamic có mass `2`, nhận một xung lực `J=(4,0)` theo trục X:

\[
\Delta\vec v = \frac{\vec J}{m} = \frac{(4,0)}{2}=(2,0)
\]

Vậy **độ đổi vận tốc do xung lực** là 2 unit/giây theo X dương, trước khi xét tiếp xúc, ràng buộc hoặc lực khác. Đây là một phép tính mô hình để kiểm tra ý nghĩa `ForceMode2D.Impulse`, không phải lời hứa rằng sau va chạm đo được đúng giá trị này.

### Trọng lực 2D và 3D cấu hình riêng

- `Physics2D.gravity` là `Vector2`; `Rigidbody2D.gravityScale` điều chỉnh ảnh hưởng trọng lực của **từng body 2D**.
- `Physics.gravity` là `Vector3`; Rigidbody 3D thường có cờ `useGravity` và có thể chịu lực tùy biến.
- Nếu muốn game top-down 2D không rơi theo Y, thường đặt `gravityScale = 0` cho những body phù hợp (không cần đổi gravity toàn dự án).
- Khi physics simulation tạm dừng hoặc thay đổi chế độ mô phỏng, body không nhất thiết cập nhật như một game đang chạy bình thường.

Không nên trộn điều khiển pose bằng `transform.position` trên body Dynamic với `AddForce` rồi mong solver xử lý đúng mọi tiếp xúc. Hãy để hệ physics sở hữu chuyển động dynamic, hoặc chọn chế độ kinematic/kiểu controller khác có chủ đích.

## 7. C# hoàn chỉnh: đẩy quả bóng 2D và nhận va chạm

Tạo script `ImpulseBall2D.cs` và gắn lên `Ball2D` của thí nghiệm. Script thực hiện một lần đẩy khi có yêu cầu; không phụ thuộc nút keyboard/gamepad cụ thể.

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class ImpulseBall2D : MonoBehaviour
{
    [SerializeField] private Vector2 impulse =
        new Vector2(4f, 3f);

    private Rigidbody2D body;
    private bool launchRequested;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    // Có thể nối với UI Button hoặc input adapter.
    public void RequestLaunch()
    {
        launchRequested = true;
    }

    private void FixedUpdate()
    {
        if (!launchRequested) return;
        launchRequested = false;

        if (body == null ||
            body.bodyType != RigidbodyType2D.Dynamic)
            return;

        body.AddForce(impulse, ForceMode2D.Impulse);
    }

    private void OnCollisionEnter2D(Collision2D collision)
    {
        Debug.Log(
            "2D contact with: " +
            collision.collider.name,
            this);
    }
}
```

**Cách chạy:**

1. `Ball2D` cần `CircleCollider2D` và `Rigidbody2D`; đặt `Body Type = Dynamic`.
2. Gắn `ImpulseBall2D`. Dùng `Button.onClick` gọi `RequestLaunch()` hoặc một input adapter phù hợp để kích hoạt.
3. Khi nhận yêu cầu, script thêm xung lực **một lần trong `FixedUpdate`**.
4. Khi bóng chạm nền có `BoxCollider2D` và các điều kiện va chạm hợp lệ, `OnCollisionEnter2D` log tên collider.

**Lý do thiết kế:** sự kiện input có thể đến trong `Update`, còn hệ vật lý xử lý theo physics step. Cờ Boolean chuyển yêu cầu sang `FixedUpdate`; nếu nhiều yêu cầu tới giữa hai lần `FixedUpdate`, ví dụ này **gộp chúng thành một lần đẩy**. Muốn đếm từng cú đánh, dùng buffer/bộ đếm thay vì Boolean.

`OnCollisionEnter2D` được Unity gọi trong điều kiện thông báo contact phù hợp; không tự gọi khi GameObject chỉ chồng lên **collider 3D**. Đừng giữ nguyên `Collision2D` để xử lý ở một thời điểm khác mà chưa hiểu vòng đời dữ liệu tiếp xúc; chỉ sao chép các giá trị cần lưu.

### Đối chiếu phiên bản 3D

Nếu xây một thùng 3D, script phải sử dụng `Rigidbody`, `Collider` và callback:

```csharp
private void OnCollisionEnter(Collision collision)
{
    Debug.Log("3D contact: " + collision.collider.name);
}
```

Đoạn phương thức 3D chỉ có tác dụng trong một `MonoBehaviour` đặt trên GameObject 3D được cấu hình va chạm thích hợp. **Bỏ hậu tố `2D` không biến Collider2D thành Collider 3D.**

## 8. Trigger, collision và lý do callback không chạy

Các callback tương ứng:

| Tương tác | 2D | 3D |
| --- | --- | --- |
| Bắt đầu contact không trigger | `OnCollisionEnter2D(Collision2D)` | `OnCollisionEnter(Collision)` |
| Đang contact | `OnCollisionStay2D(Collision2D)` | `OnCollisionStay(Collision)` |
| Kết thúc contact | `OnCollisionExit2D(Collision2D)` | `OnCollisionExit(Collision)` |
| Vào vùng trigger | `OnTriggerEnter2D(Collider2D)` | `OnTriggerEnter(Collider)` |
| Ở trong vùng trigger | `OnTriggerStay2D(Collider2D)` | `OnTriggerStay(Collider)` |
| Rời vùng trigger | `OnTriggerExit2D(Collider2D)` | `OnTriggerExit(Collider)` |

**Trigger** là vùng phát hiện giao nhau theo điều kiện physics, **không** là bề mặt chặn vật thể kiểu non-trigger contact. Ví dụ pickup coin có thể dùng `CircleCollider2D.isTrigger = true` và player có `Rigidbody2D` + Collider2D.

```csharp
using UnityEngine;

public sealed class CoinTrigger2D : MonoBehaviour
{
    private void OnTriggerEnter2D(Collider2D other)
    {
        if (!other.CompareTag("Player")) return;

        Debug.Log("Player entered pickup area.", this);
        // Gọi hệ inventory / score tại đây, thay vì chỉ log.
    }
}
```

Để thử, gắn script và `CircleCollider2D` bật **Is Trigger** lên đồng xu; player gắn tag `Player`, có Collider2D và Rigidbody2D thích hợp. Không để hai GameObject chỉ có static Collider2D rồi kỳ vọng `OnTriggerEnter2D` tự phát; cấu hình trigger thông dụng cần **ít nhất một Rigidbody2D trong cặp tương tác** và layer filtering cho phép.

Các điều kiện callback cụ thể còn phụ thuộc **Body Type, Contact/Trigger settings, layer collision matrix, enabled/active**, và thiết lập riêng như `Use Full Kinematic Contacts`. Hai hình đang chạm chưa đủ để kết luận phải có `OnCollisionEnter2D`.

## 9. Truy vấn không gian: Raycast, overlap và filtering

Physics queries cũng **không dùng chung**. Với game 2D, một tia là vector trong mặt phẳng XY:

```csharp
Vector2 origin2D = transform.position;
Vector2 direction2D = Vector2.right;

RaycastHit2D hit2D = Physics2D.Raycast(
    origin2D,
    direction2D,
    5f);

if (hit2D.collider != null)
{
    Debug.Log("2D hit: " + hit2D.collider.name);
}
```

Trong 3D, cần tia với gốc/hướng `Vector3`:

```csharp
Vector3 origin3D = transform.position;
Vector3 direction3D = Vector3.forward;

if (Physics.Raycast(
        origin3D,
        direction3D,
        out RaycastHit hit3D,
        5f))
{
    Debug.Log("3D hit: " + hit3D.collider.name);
}
```

Ví dụ hai khối code có thể nằm trong `MonoBehaviour` đang thực thi, nhưng nên dùng chúng trong **ngữ cảnh riêng** để không nhầm loại collider.

### Điểm chạm màn hình trong game 2D

Với game click chọn sprite theo collider:

1. Dùng Camera để chuyển tọa độ màn hình thành **world position** phù hợp.
2. Lấy thành phần `Vector2(x,y)` của điểm world.
3. Dùng `Physics2D.OverlapPoint` hoặc truy vấn 2D thích hợp.
4. Xem layer mask/độ sâu truy vấn khi game có nhiều lớp.

`Physics2D.Raycast` **không** có cùng ý nghĩa với một tia 3D từ camera xuyên màn hình theo trục Z. Nếu camera nhìn dọc trục Z mà bạn muốn chọn collider 2D ở một điểm XY, `OverlapPoint` thường rõ ràng hơn.

### Bộ lọc collision layer

Unity có ma trận va chạm và cài đặt riêng cho Physics 2D và Physics 3D. Việc cho hai GameObject cùng layer **không làm hệ 2D/3D tương tác chéo**. Khi truy vấn, truyền layer mask/`ContactFilter2D` phù hợp để tránh quét các collider không liên quan; khi dựng game, thiết kế layer như `Player`, `Enemy`, `Ground`, `Pickup` với ma trận va chạm có chủ đích.

## 10. Joint, material và hệ thống riêng của 2D

Một trò chơi platformer 2D thường dùng những thành phần có ý nghĩa theo mặt phẳng:

- **Joint 2D:** `DistanceJoint2D`, `HingeJoint2D`, `SpringJoint2D`, `FixedJoint2D`… tạo liên kết giữa các Rigidbody2D.
- **Collider 2D:** `PolygonCollider2D`, `EdgeCollider2D` và `CompositeCollider2D` có ích cho đường biên/tilemap phù hợp; với level xây bằng Tilemap có `TilemapCollider2D` và công cụ kết hợp hình dạng tùy phiên bản.
- **PhysicsMaterial2D:** cấu hình ma sát và độ nảy khi tiếp xúc **2D**; vật liệu vật lý 3D không thay thế trực tiếp.
- **Effector2D:** các thành phần như `PlatformEffector2D` hỗ trợ hành vi platform một chiều theo thiết kế; cần Collider2D và cấu hình effector phù hợp.
- **Rigidbody2D constraints:** có thể khóa vị trí trục X/Y hoặc góc quay, ví dụ platformer không muốn crate quay.

Các thành phần này **không nối trực tiếp** với `Rigidbody`/`Collider` 3D. Ví dụ `HingeJoint2D` không gắn một body 2D với Rigidbody 3D. Muốn mô phỏng cơ cấu thực trong 3D phải dùng Joint 3D thích hợp và giải bài toán chuyển động ba chiều.

### Khi nào chọn physics 3D cho game nhìn như 2D?

Game kiểu **2.5D** có thể dùng model 3D với camera nhìn cạnh, đồng thời hạn chế chuyển động trên một mặt phẳng bằng constraints hoặc motor. Đó là lựa chọn hợp lệ khi cần 3D colliders, ragdoll/khớp 3D, chiều sâu vật lý hoặc tương tác với thế giới 3D.

Ngược lại, game dùng sprite nhưng chỉ cần collision XY, platformer, top-down shooter hoặc tilemap thường có lợi từ hệ 2D: API sát nhu cầu, collider 2D và công cụ tạo level tương ứng. **Đừng chọn chỉ dựa trên hình ảnh 2D/3D.** Hãy chọn theo chiều của *hành vi vật lý*.

## 11. Vòng đời, hiệu năng và khả năng bảo trì

Physics 2D thường có quy trình cập nhật phù hợp với physics timestep; trong dự án thông thường, xử lý lực và di chuyển có kiểm soát trong `FixedUpdate`. Không được giả định một lần `Update` luôn tương ứng một lần `FixedUpdate`. Các thiết lập mô phỏng khác có thể thay đổi lịch chạy và cần được kiểm tra theo Unity version.

**Nguyên tắc triển khai:**

- Đọc ý định người chơi trong input adapter, lưu lệnh và **tiêu thụ ở physics step** nếu motor dùng Rigidbody2D.
- Với Dynamic, để hệ physics sở hữu chuyển động; dùng `AddForce` hoặc cơ chế thay đổi vận tốc phù hợp mục đích.
- Với Kinematic, dùng `Rigidbody2D.MovePosition` trong logic physics timestep khi muốn đi theo quỹ đạo.
- Dùng Collider2D tĩnh cho môi trường không di chuyển; không cập nhật static collider mỗi frame như một bệ động.
- Kiểm tra **Collision Detection**, interpolation, sleep, vật liệu và giới hạn số body theo tình huống; vật thể nhanh có thể xuyên collider nếu cấu hình không phù hợp.
- Trong scene có hàng nghìn collider, đo physics contacts, queries, GC và script cost bằng **Profiler** thay vì giả định Physics2D luôn nhanh hơn Physics3D.

Một game 2D có rất nhiều dynamic bodies, joints, polygon colliders phức tạp hoặc callback liên tục vẫn có thể chậm. Hai hệ có đặc điểm khác nhau, nhưng không có quy tắc “2D luôn nhanh hơn 3D” đúng cho mọi scene. Mục tiêu của kiến trúc là **chọn đúng mô hình**, rồi đo trên thiết bị đích.

Khi chuyển scene, scene objects có thể bị hủy; manager hoặc coroutine giữ tham chiếu Rigidbody2D/Collider2D cũ phải quản lý vòng đời và gán lại nếu cần. Prefab dùng physics 2D phải giữ đủ dependency trong build, kể cả collider, scripts và cấu hình layer.

## 12. Những lỗi phổ biến và cách kiểm tra

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Bóng 2D xuyên nền 3D | `CircleCollider2D` gặp `BoxCollider` | Đổi nền sang `Collider2D` hoặc dùng toàn bộ physics 3D |
| `OnCollisionEnter2D` không chạy | Collider/callback khác hệ, body type hoặc layer sai | Xem `Rigidbody2D`, `Collider2D`, `isTrigger`, matrix 2D |
| `OnTriggerEnter2D` không chạy | Không có Rigidbody2D thích hợp, trigger tắt, lọc layer | Kiểm tra cặp collider và kích hoạt |
| Sprite ở Z khác nhưng vẫn va chạm | Physics 2D mô phỏng XY | Dùng layer filtering, không dựa vào Z |
| Body 2D không rơi | Body Type Kinematic/Static hoặc Gravity Scale=0 | Xem `Rigidbody2D.bodyType`, `gravityScale` |
| Body bị đẩy mà không phản ứng | Gọi AddForce khi không Dynamic hoặc constraints | Kiểm tra body type và constraints |
| Truy vấn `Physics.Raycast` không thấy collider 2D | Gọi hệ query 3D | Dùng `Physics2D.Raycast` hoặc overlap 2D |
| Di chuyển bệ rung | Cập nhật Transform lệch physics step, thiếu interpolation | Chuyển sang MovePosition/FixedUpdate phù hợp |
| Collider con khó xác định loại | Thuộc Rigidbody2D của parent | Xem `Collider2D.attachedRigidbody` |
| Vật chuyển quá nhanh xuyên nền | Tunneling hoặc bước mô phỏng quá lớn | Điều chỉnh CCD/geometry/timestep có kiểm chứng |
| Game có cả 2D và 3D nhưng tưởng chúng tự đẩy nhau | Hai physics worlds độc lập | Viết cầu nối gameplay nếu thật sự cần |
| FPS thấp ở level 2D | Quá nhiều body/contact, collider phức tạp hoặc script | Dùng Profiler, giảm số pair/contact theo nhu cầu |

Khi debug, kiểm tra theo thứ tự: **Collider đúng hệ → Rigidbody đúng hệ → Body Type/Trigger → Collision Layers → API/Callback đúng hậu tố → physics timestep → Profiler**. Trình tự này thường nhanh hơn việc sửa random các con số Mass/Gravity.

## 13. Bài tập thực hành và tự đối chiếu

**Đề bài:** tạo một scene có một vật rơi 2D, một vật rơi 3D và một vùng pickup. Dự án dùng **GAME_UNITY**, thời gian mô phỏng giả định `0.02 giây/bước`. Với riêng câu tính tay, Rigidbody2D có khối lượng **2**, được tác dụng xung lực `(4,0)`; bỏ qua lực khác và contact trong chính phép tính này.

### Việc cần làm

1. Tạo `Floor2D` + `Ball2D` và `Floor3D` + `Ball3D` như mục 5; xác nhận mỗi quả bóng chỉ tiếp xúc với nền **cùng hệ**.
2. Thay `Floor2D` bằng `BoxCollider` 3D ở cùng vị trí XY rồi quan sát; giải thích vì sao Ball2D không được giữ lại.
3. Gắn `ImpulseBall2D`, gọi `RequestLaunch()` và theo dõi chuyển động bằng Scene view.
4. Tạo `Coin` với `CircleCollider2D.isTrigger=true` và `CoinTrigger2D`; cho một player 2D có Rigidbody2D đi vào.
5. Dùng `Physics2D.Raycast` từ một điểm XY để phát hiện collider 2D, sau đó thử cùng phương thức `Physics.Raycast` 3D và ghi nhận khác biệt.
6. Đổi Z của một collider 2D nhưng giữ nguyên XY; quan sát xem điều này **có tự** tách va chạm 2D hay không.
7. Đặt Layer và ma trận collision 2D để Coin chỉ phản hồi player theo yêu cầu gameplay.
8. Chạy thử trong player build; đo CPU physics, lượng contact và hành vi input, nhất là khi tăng số lượng bóng.

### Câu hỏi tự đối chiếu

**A. Vì sao Ball2D và Floor3D không tự va chạm?**

Vì `Rigidbody2D/Collider2D` và `Rigidbody/Collider` được hai hệ mô phỏng độc lập xử lý. Vị trí hình ảnh trùng nhau không tạo contact chéo.

**B. Xung lực `J=(4,0)` lên body có mass `2` làm vận tốc thay đổi thế nào?**

\[
\Delta\vec v=\vec J/m=(4,0)/2=(2,0)
\]

Độ đổi vận tốc do riêng xung lực là **2 unit/giây theo X dương**.

**C. Nếu chuyển Ball2D từ Dynamic sang Kinematic, AddForce có làm nó chuyển động như trước?**

Không. Kinematic không được lực/trọng lực điều khiển theo cách của Dynamic; muốn đi theo lộ trình, dùng hệ điều khiển pose như `MovePosition`.

**D. Vì sao hai sprite ở Z=0 và Z=10 vẫn có thể tạo contact 2D?**

Hệ physics 2D sử dụng hình học trong XY để xác định va chạm; độ sâu hiển thị không tự là tiêu chí tách collision.

**E. Vì sao đổi `OnTriggerEnter2D` thành `OnTriggerEnter` làm script không nhận pickup 2D?**

Đó là callback của hệ vật lý 3D với kiểu tham số `Collider` 3D; sự kiện từ `Collider2D` cần callback có hậu tố `2D`.

**F. Trường hợp game có hình ảnh 3D nhưng gameplay chỉ đi ngang nên chọn hệ nào?**

Cả hai đều có thể phù hợp. Nếu tương tác chỉ cần mặt phẳng và collider 2D, Physics 2D đơn giản hơn. Nếu cần động lực học, collider/joints và vật thể 3D, chọn Physics 3D rồi giới hạn chiều chuyển động theo yêu cầu. **Thiết kế va chạm quyết định**, không phải kiểu renderer.

## 14. Ghi nhớ

Trước khi viết mã vật lý cho một prefab hoặc scene, hãy xác nhận **một chuỗi thống nhất**:

- **2D:** `Rigidbody2D` → `Collider2D` → `Physics2D` → `Collision2D` / `OnTriggerEnter2D` → `Joint2D` / `PhysicsMaterial2D`.
- **3D:** `Rigidbody` → `Collider` → `Physics` → `Collision` / `OnTriggerEnter` → `Joint` / Physics Material 3D.

Không dùng Z hoặc Sorting Layer để “tắt” va chạm 2D, không dùng raycast 3D để tìm Collider2D, và không chờ hai hệ tự tạo phản ứng vật lý với nhau. Nếu game có cả hai, hãy thiết kế **cầu nối ở tầng gameplay** với trách nhiệm rõ ràng. Sau cùng, kiểm tra kết quả trong scene, prefab và player build, đo hiệu năng trên thiết bị đích thay vì chỉ suy từ hình ảnh. Đó là nền tảng để xây dựng hệ vật lý nhất quán và dễ mở rộng trong **GAME_UNITY**.
