# Thiết lập Rigidbody2D, Collider2D và vật liệu vật lý 2D trong Unity

Một nhân vật platformer cần rơi xuống đất, nhảy lên, đứng trên nền và nhận vật phẩm khi đi qua vùng nhặt đồ. Cả bốn hành vi đều liên quan đến **vật lý 2D**, nhưng không cùng một cách xử lý: nhân vật cần chuyển động vật lý, mặt đất cần hình va chạm, vật phẩm thường chỉ cần **trigger**, còn nền băng hoặc bóng cao su cần **vật liệu vật lý 2D** để điều chỉnh ma sát và độ nảy.

Bài thuộc chương **Vật lý 2D** của module **GAME_UNITY**, phục vụ phát triển trò chơi Unity với Scene, GameObject/prefab, C# và `MonoBehaviour`, hình ảnh, âm thanh, tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Trọng tâm là **cấu hình thành phần và kiểm chứng kết quả**, không thay thế một bài chuyên sâu về bộ giải vật lý.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò `Rigidbody2D`, `Collider2D` và `PhysicsMaterial2D`.
2. Chọn **Dynamic**, **Kinematic** hoặc **Static** phù hợp với cách một vật thể di chuyển và tương tác.
3. Tạo hình va chạm từ Box/Circle/Capsule/Polygon/Tilemap Collider 2D; tổ chức nhiều collider trên một Rigidbody2D.
4. Phân biệt **collision** và **trigger**, cấu hình Layer Collision Matrix và đọc callback tương ứng.
5. Thiết lập **Friction** và **Bounciness** qua Physics Material 2D; hiểu vì sao kết quả không phải công thức bật nảy chính xác tuyệt đối.
6. Viết mã nhảy bằng lực trong `FixedUpdate` và chuyển động nền kinematic bằng `MovePosition`.
7. Thực hành Scene platformer nhỏ, tính thử một số đại lượng và xác minh cấu hình bằng PlayMode/Profiler.

## 2. Ba thành phần giải quyết ba trách nhiệm

| Thành phần | Trách nhiệm chính | Lưu ý |
| --- | --- | --- |
| `Rigidbody2D` | Đưa GameObject vào mô phỏng vật lý 2D; quản lý body type, vận tốc, lực, khối lượng và trọng lực. | Không phải vật nào có Collider2D cũng cần Rigidbody2D. |
| `Collider2D` | Định nghĩa **hình học** dùng để phát hiện tiếp xúc hoặc vùng trigger. | SpriteRenderer chỉ vẽ hình, **không tự tạo** Collider2D. |
| `PhysicsMaterial2D` | Cấu hình **ma sát** và **độ nảy** của bề mặt Collider2D. | Là asset dùng chung; không chứa hình Collider và không tự áp lực. |

Sơ đồ thành phần cơ bản:

~~~text
Player (GameObject)
├── SpriteRenderer
├── Rigidbody2D     [Dynamic, Gravity Scale = 1]
├── CapsuleCollider2D [Is Trigger = false]
└── PlayerJump2D

Ground (GameObject)
├── SpriteRenderer
└── BoxCollider2D  [solid, có thể không cần Rigidbody2D]

Coin (GameObject)
├── SpriteRenderer
├── CircleCollider2D [Is Trigger = true]
└── CoinPickup2D
~~~

Hệ vật lý 2D xử lý chuyển động và tiếp xúc trong mặt phẳng **X/Y**, với góc quay vật lý quanh trục **Z**. Giá trị Z của Transform có thể dùng cho cách sắp xếp hình hiển thị và một số hệ phụ trợ, nhưng **không làm các Collider2D tách khỏi nhau theo chiều sâu như trong vật lý 3D**. Thứ tự vẽ `Sorting Layer`/`Order in Layer` cũng không quyết định vật nào va chạm với vật nào.

**Không trộn hai thế giới vật lý:** `Rigidbody2D`/`Collider2D` và `Rigidbody`/`Collider` 3D thuộc hai hệ mô phỏng khác nhau. `Physics2D.Raycast` làm việc với Collider2D; `Physics.Raycast` làm việc với Collider 3D.

## 3. Chọn đúng Rigidbody2D Body Type

`Rigidbody2D.bodyType` là lựa chọn nền tảng trước khi thêm lực hoặc lập trình chuyển động:

| Body Type | Hành vi | Đối tượng điển hình | Cách điều khiển |
| --- | --- | --- | --- |
| **Dynamic** | Chịu ảnh hưởng của lực, trọng lực, phản ứng va chạm và bộ giải vật lý. | Nhân vật, thùng đẩy được, quả bóng. | `AddForce`, vận tốc qua API Rigidbody2D khi cần; xử lý phù hợp trong `FixedUpdate`. |
| **Kinematic** | Chuyển động do **code điều khiển**; không tự chịu trọng lực hay lực như Dynamic. | Nền di chuyển, cửa trượt, vật điều khiển có đường đi xác định. | `MovePosition`/`MoveRotation` ở bước vật lý. |
| **Static** | Được xem là không di chuyển khi mô phỏng. | Tường, nền cố định. | Đặt vị trí khi xây Scene; tránh thường xuyên di chuyển. |

Một **Collider2D không gắn Rigidbody2D** được engine xử lý như collider tĩnh. Vì vậy mặt đất cố định thường chỉ cần `BoxCollider2D`, không phải thêm một Rigidbody2D Dynamic có `Gravity Scale = 0`.

### Các thiết lập quan trọng trên Dynamic

- **Mass:** khối lượng dùng trong tính lực/đáp ứng va chạm. Cùng một xung lực, body nặng thường đổi vận tốc ít hơn.
- **Gravity Scale:** nhân với trọng lực 2D của dự án. Platformer thường dùng giá trị dương; game nhìn từ trên xuống thường đặt **0** nếu không muốn vật rơi theo Y.
- **Linear Damping / Drag** và **Angular Damping / Angular Drag:** làm giảm vận tốc theo thời gian. Tên hiển thị/API có thể khác giữa các phiên bản Unity; xem Inspector đúng phiên bản đang dùng.
- **Constraints:** khóa thành phần vị trí hoặc xoay không mong muốn. Nhân vật platformer thường **Freeze Rotation Z** để không lật khi va vào mép.
- **Collision Detection:** `Discrete` cho đa số tình huống; `Continuous` giúp giảm nguy cơ xuyên vật khi body di chuyển nhanh, đổi lại tốn chi phí và vẫn cần kiểm thử.
- **Interpolation:** làm hình hiển thị mượt hơn khi frame render và bước vật lý khác nhịp; nó không tự giải quyết tunneling.
- **Simulated:** bật/tắt tham gia mô phỏng cho Rigidbody2D và các collider/joint liên quan của nó; khác với việc bật/tắt `GameObject`.

**Kinematic không phải Dynamic với Gravity Scale = 0.** Body Dynamic không chịu trọng lực vẫn có thể phản ứng với lực/va chạm; Kinematic được code điều khiển và thường không tự bị va chạm đẩy đi. Trong 2D, contact mặc định của Kinematic chủ yếu với Dynamic; khi cần Kinematic nhận đầy đủ tiếp xúc với Kinematic/Static, hãy xem tùy chọn **Use Full Kinematic Contacts** và kiểm tra loại contact/callback thực tế.

## 4. Chọn Collider2D theo hình dạng và chi phí

| Collider2D | Phù hợp với | Lưu ý thiết kế |
| --- | --- | --- |
| `BoxCollider2D` | Nền, tường, thùng, vùng vuông/chữ nhật. | Rẻ, dễ điều chỉnh Size/Offset. |
| `CircleCollider2D` | Bóng, đồng xu, vật gần tròn. | Tránh kỳ vọng giống chính xác một hình ellipse khi scale không đồng nhất. |
| `CapsuleCollider2D` | Nhân vật đứng, kẻ địch có thân thuôn dài. | Thường trượt qua cạnh tốt hơn box sắc góc. |
| `PolygonCollider2D` | Hình 2D phức tạp hoặc không lồi. | Kiểm tra số đỉnh và hình collider được sinh ra. |
| `EdgeCollider2D` | Dãy đoạn biên như đường đi, mép sàn. | Không phải vùng kín như BoxCollider2D. |
| `CompositeCollider2D` | Gộp hình va chạm từ nhiều Collider2D nguồn. | Cấu hình geometry generation/composite operation tùy phiên bản; cần thiết lập đúng Rigidbody2D liên quan. |
| `TilemapCollider2D` | Va chạm theo ô Tilemap. | Với bản đồ lớn, cân nhắc Composite để giảm các cạnh dư; kiểm tra hình collider sinh ra. |

**Không nhất thiết dùng hình collider trùng từng pixel của sprite.** Collider đơn giản thường dễ ổn định, chỉnh sửa và rẻ hơn nhiều collider/đa giác có quá nhiều đỉnh.

### 4.1. Compound Collider2D: nhiều hình, một body

Một GameObject gốc có `Rigidbody2D` có thể có **nhiều Collider2D** trên chính nó hoặc trên các GameObject con, tạo thành hình va chạm tổng hợp:

~~~text
PlayerRoot
├── Rigidbody2D (Dynamic)
├── BodyCollider (CapsuleCollider2D)
├── FeetSensor (CircleCollider2D; Is Trigger)
└── Visual (SpriteRenderer)
~~~

Các collider con được gắn về Rigidbody2D gần nhất trong hierarchy theo cơ chế physics của Unity. Nếu thêm Rigidbody2D mới vào một GameObject con, bạn có thể vô tình tạo **hai body vật lý độc lập**. Luôn kiểm tra `Collider2D.attachedRigidbody` khi cần xác minh collider đang thuộc body nào.

Hình collider bị ảnh hưởng bởi Position/Rotation/Scale của Transform; thay đổi scale liên tục, scale âm hay non-uniform có thể gây khó hiểu ở một số hình 2D. Ưu tiên chỉnh **Size/Radius/Offset** trên Collider2D và giữ Transform cấp physics ổn định; tạo một nhánh Visual riêng nếu chỉ muốn lật hình sprite.

### 4.2. Is Trigger so với solid collision

| Thiết lập | Kết quả chính | Callback thường dùng |
| --- | --- | --- |
| `Is Trigger = false` | Collider là bề mặt va chạm để bộ giải physics xử lý contact phù hợp. | `OnCollisionEnter2D`, `OnCollisionStay2D`, `OnCollisionExit2D` |
| `Is Trigger = true` | Phát hiện vùng chồng lấn; **không tự đẩy hoặc chặn** body như va chạm solid. | `OnTriggerEnter2D`, `OnTriggerStay2D`, `OnTriggerExit2D` |

Một trong các phía thường cần có `Rigidbody2D` để sự kiện contact/trigger được tạo và gửi phù hợp. Body Type, thiết lập Layer Collision Matrix, trạng thái `Simulated` và điều kiện tiếp xúc đều ảnh hưởng callback. Không mặc định rằng hai collider tĩnh đứng chồng nhau sẽ tự tạo sự kiện giống một body động đi vào trigger.

## 5. Physics Material 2D: ma sát và độ nảy

**Physics Material 2D** là một asset `PhysicsMaterial2D` có hai thông số chính:

- **Friction:** cản chuyển động trượt tương đối tại bề mặt tiếp xúc. `0` thường cho bề mặt rất trơn; giá trị cao tạo ma sát lớn hơn.
- **Bounciness:** mức đàn hồi khi tiếp xúc; `0` là không có chủ đích bật nảy, giá trị gần `1` mô tả đàn hồi mạnh hơn.

### Quy trình trong Editor

1. Trong Project, dùng menu tạo asset **Physics Material 2D** (đường dẫn menu có thể khác theo phiên bản, thường trong **Assets > Create > 2D**).
2. Đặt tên rõ vai trò như `Mat2D_Ice`, `Mat2D_Normal`, `Mat2D_Rubber`.
3. Chỉnh Friction và Bounciness trong Inspector.
4. Chọn GameObject có `Collider2D` và kéo asset vào trường **Material** của Collider2D.
5. Chạy Play Mode và quan sát kết quả với body Dynamic; so sánh trên cùng bề mặt, cùng vận tốc và cùng điều kiện.

| Asset minh họa | Friction | Bounciness | Mục đích |
| --- | ---: | ---: | --- |
| `Mat2D_Ice` | 0 | 0 | Mặt sàn trơn. |
| `Mat2D_Normal` | 0,4 | 0 | Sàn có ma sát. |
| `Mat2D_Rubber` | 0,2 | 0,8 | Bề mặt đàn hồi, dùng kiểm tra bật nảy. |

Các giá trị trong bảng chỉ là **điểm bắt đầu để thử nghiệm**, không phải bộ tham số tối ưu cho mọi game. Kết quả phụ thuộc **cả hai collider** đang tiếp xúc, body type, tốc độ, bộ giải tiếp xúc và ngưỡng nảy của physics. Không suy diễn rằng bóng chạm `Mat2D_Rubber` sẽ luôn bật lên đúng **80% độ cao cũ**.

**Phân biệt asset:** `PhysicsMaterial2D` dành cho Collider2D; `PhysicMaterial` (hoặc tên asset tương ứng theo phiên bản) thuộc hệ vật lý 3D. Một material để **vẽ màu** trên SpriteRenderer cũng không phải physics material.

### Lỗi thiết kế dễ gặp

Gán `Mat2D_Ice` lên mặt sàn nhưng để player có code liên tục **đặt trực tiếp vị trí hoặc vận tốc ngang** có thể khiến ma sát trông như “không tác dụng”. Vận tốc bị ép bởi code hoặc cách điều khiển có thể lấn át đáp ứng tiếp xúc. Hãy kiểm tra chuyển động thật bằng physics, tốc độ, lực và tính chất collider trước khi kết luận material bị lỗi.

## 6. Thiết lập Scene platformer minh họa

Tạo một Scene 2D chứa:

~~~text
SamplePhysics2D
├── Main Camera (Orthographic)
├── Ground
│   ├── SpriteRenderer
│   └── BoxCollider2D              [solid, Layer = Ground]
├── Player
│   ├── SpriteRenderer
│   ├── Rigidbody2D (Dynamic)
│   ├── CapsuleCollider2D          [solid, Layer = Player]
│   ├── PlayerJump2D
│   ├── PickupCounter2D
│   └── FeetProbe (Transform con)
├── Coin
│   ├── SpriteRenderer
│   ├── CircleCollider2D           [Is Trigger, Layer = Pickup]
│   └── CoinPickup2D
└── MovingPlatform
    ├── Rigidbody2D (Kinematic)
    ├── BoxCollider2D              [solid]
    └── KinematicPatrol2D
~~~

Thứ tự thực hiện:

1. **Ground:** tạo Sprite hình vuông, scale thành nền rộng; thêm `BoxCollider2D` khớp mặt sàn; không cần Rigidbody2D nếu nền cố định. Gán Layer `Ground`.
2. **Player:** tạo Sprite hoặc GameObject 2D có `CapsuleCollider2D` và `Rigidbody2D`; chọn **Dynamic**, `Gravity Scale = 1`, **Freeze Rotation Z**, Mass = 2. Đặt phía trên Ground.
3. Tạo một Transform con `FeetProbe` gần đáy Capsule nhưng không nằm sâu trong thân collider. Dùng LayerMask chỉ chọn `Ground` cho việc kiểm tra đứng đất.
4. **Coin:** thêm `CircleCollider2D`, chọn **Is Trigger**; không thêm Rigidbody2D nếu chỉ là vật phẩm tĩnh chờ player Dynamic đi qua.
5. **MovingPlatform:** tạo `Rigidbody2D` kiểu **Kinematic**, `BoxCollider2D` solid và hai Transform waypoint không đặt dưới nền di chuyển; gắn script ở mục 8.
6. Tạo các Physics Material 2D từ mục 5, thử gán luân phiên trên Ground hoặc một quả bóng Dynamic riêng.
7. Trong **Edit > Project Settings > Physics 2D**, kiểm tra gravity và **Layer Collision Matrix** để những layer cần thiết vẫn được phép tương tác.

Hình ảnh có thể dùng SpriteRenderer, nhưng **Rigidbody2D không bắt buộc nằm trên cùng GameObject với SpriteRenderer**. Với prefab phức tạp, thường đặt body/collider trên root và nhánh Visual để tách phần hiển thị khỏi cấu hình vật lý.

## 7. Ví dụ C#: nhân vật nhảy bằng xung lực

Tạo file **`PlayerJump2D.cs`** và gắn lên Player. Ví dụ dùng **Input System package** cho thao tác Space; có thể thay bằng một `InputAction` Jump trong trò chơi thực tế.

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerJump2D : MonoBehaviour
{
    [SerializeField] private Transform feetProbe;
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(0.01f)] private float probeRadius = 0.12f;
    [SerializeField, Min(0f)] private float jumpImpulse = 8f;

    private Rigidbody2D body;
    private bool jumpRequested;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void Update()
    {
        Keyboard keyboard = Keyboard.current;
        if (keyboard != null &&
            keyboard.spaceKey.wasPressedThisFrame)
        {
            jumpRequested = true;
        }
    }

    private void FixedUpdate()
    {
        if (!jumpRequested)
        {
            return;
        }

        jumpRequested = false;

        if (body.bodyType != RigidbodyType2D.Dynamic ||
            feetProbe == null)
        {
            return;
        }

        bool grounded = Physics2D.OverlapCircle(
            feetProbe.position, probeRadius, groundLayers) != null;

        if (grounded)
        {
            body.AddForce(
                Vector2.up * jumpImpulse,
                ForceMode2D.Impulse);
        }
    }

    private void OnDrawGizmosSelected()
    {
        if (feetProbe == null)
        {
            return;
        }

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(feetProbe.position, probeRadius);
    }
}
~~~

**Tại sao tách `Update` và `FixedUpdate`?** Sự kiện bấm nút chỉ có thể tồn tại trong một lần cập nhật input/frame; nếu chỉ kiểm tra phím trong `FixedUpdate`, bạn có thể bỏ lỡ nó. Ở đây `Update` **ghi nhớ yêu cầu** và `FixedUpdate` **tiêu thụ yêu cầu** rồi tác động vào body. Với game có nhiều input trong một bước vật lý, hãy dùng buffer/queue có quy tắc rõ ràng thay cho một biến bool.

`Physics2D.OverlapCircle` chỉ kiểm tra có Collider2D trong vùng probe hay không. Chọn `groundLayers` **không bao gồm layer Player** và đặt probe gần chân để tránh tự nhận collider của nhân vật là mặt đất. Một thiết kế thực tế còn cần xử lý dốc, cạnh, nền xuyên một chiều, coyote time hoặc jump buffering nếu game yêu cầu.

**Lưu ý:** độ cao nhảy phụ thuộc `Mass`, `Gravity Scale`, lực xung và các điều kiện khác. `ForceMode2D.Impulse` truyền một xung lực tức thời; body càng nặng thì mức tăng vận tốc từ cùng xung lực càng nhỏ. Script không trực tiếp gán `Transform.position` để “nhảy” qua collider.

## 8. Ví dụ C#: nền di chuyển Kinematic

Tạo file **`KinematicPatrol2D.cs`**:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class KinematicPatrol2D : MonoBehaviour
{
    [SerializeField] private Transform leftPoint;
    [SerializeField] private Transform rightPoint;
    [SerializeField, Min(0f)] private float speed = 3f;

    private Rigidbody2D body;
    private bool moveRight = true;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void FixedUpdate()
    {
        if (body.bodyType != RigidbodyType2D.Kinematic ||
            leftPoint == null || rightPoint == null)
        {
            return;
        }

        Vector2 target = moveRight
            ? (Vector2)rightPoint.position
            : (Vector2)leftPoint.position;

        Vector2 next = Vector2.MoveTowards(
            body.position, target, speed * Time.fixedDeltaTime);

        body.MovePosition(next);

        if ((next - target).sqrMagnitude < 0.0001f)
        {
            moveRight = !moveRight;
        }
    }
}
~~~

Chọn Rigidbody2D của nền là **Kinematic**. Hai waypoint phải là điểm cố định trong Scene hoặc được quản lý độc lập; nếu chúng là con của chính nền đang di chuyển, mục tiêu cũng sẽ đổi chỗ theo nền và gây hành vi khó hiểu.

`MovePosition` yêu cầu body đi đến vị trí đặt theo nhịp physics; Kinematic không bị trọng lực kéo rơi. Ví dụ này **không đảm bảo** mọi vật thể đứng trên nền tự được “dán” vào nền: hành vi đẩy, ma sát, tiếp xúc và cách điều khiển nhân vật cần được thử trên setup thực. Một nền Kinematic không mặc định bị body Static chặn như một body Dynamic; tùy chọn **Use Full Kinematic Contacts** quyết định một số loại tiếp xúc bổ sung, không biến Kinematic thành body phản ứng lực.

## 9. Ví dụ C#: collision và trigger

### 9.1. Ghi nhận vị trí/normal khi va chạm solid

Tạo **`CollisionReporter2D.cs`** trên Player hoặc một body Dynamic:

~~~csharp
using UnityEngine;

public sealed class CollisionReporter2D : MonoBehaviour
{
    private void OnCollisionEnter2D(Collision2D collision)
    {
        if (collision.contactCount == 0)
        {
            return;
        }

        ContactPoint2D contact = collision.GetContact(0);
        Debug.Log(
            $"Collision với {collision.collider.name}, " +
            $"point={contact.point}, normal={contact.normal}",
            this);
    }
}
~~~

`OnCollisionEnter2D` nhận dữ liệu tiếp xúc của **Collider2D solid** được mô phỏng. `contact.point` là vị trí giao tiếp xúc, `contact.normal` là pháp tuyến; không nhầm nó với `transform.position` của cả đối tượng. Vị trí/normal có thể dùng để đặt hiệu ứng bụi, phát âm thanh va đập hoặc định hướng hiệu ứng, nhưng tránh tạo hiệu ứng mới không giới hạn ở mỗi `OnCollisionStay2D`.

### 9.2. Vật phẩm trigger: đi xuyên và nhận điểm

Tạo **`PickupCounter2D.cs`** trên Player:

~~~csharp
using UnityEngine;

public sealed class PickupCounter2D : MonoBehaviour
{
    public int Total { get; private set; }

    public void Add(int amount)
    {
        if (amount <= 0)
        {
            return;
        }

        Total += amount;
        Debug.Log($"Nhặt vật phẩm, tổng điểm: {Total}", this);
    }
}
~~~

Tạo **`CoinPickup2D.cs`** trên Coin có `CircleCollider2D` và bật **Is Trigger**:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CoinPickup2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int points = 1;
    private bool collected;

    private void OnEnable()
    {
        collected = false;
    }

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected)
        {
            return;
        }

        PickupCounter2D counter =
            other.GetComponentInParent<PickupCounter2D>();

        if (counter == null)
        {
            return;
        }

        collected = true;
        counter.Add(points);
        gameObject.SetActive(false);
    }
}
~~~

Coin không cần tự có Rigidbody2D trong Scene mẫu, vì Player có body Dynamic đi qua vùng trigger. `collected` ngăn một lần nhặt bị tính lặp nếu Player có nhiều collider. `OnEnable` đặt lại trạng thái khi object được lấy ra từ pool; game thực cần bảo đảm pool reset đúng dữ liệu/hiệu ứng và không hồi sinh coin ngoài ý muốn.

**Không thay `OnTriggerEnter2D` bằng `OnCollisionEnter2D` trên Coin**: Trigger không dùng contact solver để chặn player, còn solid collision có thể đẩy/chặn. Đây là hai mục đích khác nhau.

## 10. Kiểm tra layer, trigger và thời điểm mô phỏng

Vì mỗi Scene có thể có hàng trăm collider, **Layer Collision Matrix** thường quan trọng không kém hình collider. Ví dụ:

| Cặp layer | Có va chạm/trigger? | Lý do |
| --- | --- | --- |
| Player – Ground | Có | Player phải đứng trên nền. |
| Player – Pickup | Có | Player đi vào trigger để nhặt đồ. |
| Pickup – Ground | Không cần | Coin không cần physics contact với nền khi chỉ để nhặt. |
| Enemy – Enemy | Tùy game | Có thể cần chặn nhau, hoặc bỏ để tiết kiệm contact. |
| Projectile – Owner | Thường loại trừ theo chính sách | Tránh đạn trúng ngay người bắn. |

Trong **Project Settings > Physics 2D**, bật/tắt đúng các ô; mọi callback `OnCollision...2D` và `OnTrigger...2D` phụ thuộc thiết lập đó. Với truy vấn tự gọi như `Physics2D.OverlapCircle`, còn cần kiểm tra **LayerMask riêng của truy vấn** — hai cơ chế lọc không phải một.

Các callback 2D xảy ra theo lịch mô phỏng vật lý, không nhất thiết trùng từng `Update` của render. Cài đặt Physics2D thường dùng nhịp mô phỏng cố định; tránh cập nhật body trực tiếp bằng Transform trong `Update` khi cần tiếp xúc vật lý ổn định. Khi dịch chuyển hoặc thay đổi collider bằng Transform ngoài bước physics rồi truy vấn ngay, kết quả có thể cần đồng bộ Transform với thế giới physics; nên thiết kế thao tác qua Rigidbody2D/vòng cập nhật hợp lý, chỉ dùng `Physics2D.SyncTransforms` khi thực sự cần và hiểu chi phí của nó.

### Physics Material có phải cách để làm nhân vật dừng chính xác?

Không. Ma sát chỉ là **một phần đáp ứng contact**. Nếu bạn muốn nhân vật khi thả phím dừng gần như ngay lập tức, có thể cần mô hình điều khiển vận tốc/lực hoặc damping thích hợp. Nếu bạn muốn sàn băng trượt dài hơn, hãy so sánh cùng một code di chuyển trên các vật liệu khác nhau và đo quãng đường dừng.

## 11. Tính toán ngắn để kiểm tra trực giác

Giả sử `Rigidbody2D` Dynamic có **Mass = 2**, `Gravity Scale = 1`, không có damping đáng kể, tác động `ForceMode2D.Impulse` hướng lên với độ lớn **8 đơn vị xung lực**. Trong mô hình lý tưởng, ngay sau xung lực:

\[
\Delta v = J/m = 8/2 = 4\ \text{đơn vị/giây}
\]

Với độ lớn trọng lực của dự án là **9,81 đơn vị/giây²**, bỏ qua contact và các lực khác:

\[
t_{\mathrm{đỉnh}} = v_0/g \approx 4/9{,}81 \approx 0{,}408\ \text{giây}
\]

\[
h_{\max} = v_0^2/(2g) = 16/(2\times9{,}81)
\approx 0{,}815\ \text{đơn vị}
\]

Đây là **giá trị tham khảo**, không phải kết quả chính xác từng frame trong Unity. Trên Scene có ground/contact, sự kiện nhảy có thể xảy ra tại bước vật lý khác, đồng thời damping, kích thước collider và bước tích phân thay đổi kết quả.

Với nền Kinematic có `speed = 3` đơn vị/giây và `fixedDeltaTime = 0,02` giây, lệnh `MoveTowards` trong ví dụ yêu cầu tối đa:

\[
3\times0{,}02 = 0{,}06\ \text{đơn vị mỗi bước vật lý}
\]

**Đừng dùng 0,06 như số đơn vị/frame render**: một frame hiển thị có thể chứa 0, 1 hoặc nhiều bước vật lý.

## 12. Bài thực hành có đáp án

### Bước làm

1. Tạo Scene theo mục 6. Đặt Ground layer `Ground` và gán đúng `groundLayers` cho PlayerJump2D.
2. Gắn `Mat2D_Normal` cho Ground; `Mat2D_Ice` cho một đoạn nền thứ hai để đối chiếu.
3. Đặt Player `Mass = 2`, `Gravity Scale = 1`, `Freeze Rotation Z`, `jumpImpulse = 8`. Bật Play, bấm Space để nhảy. Quan sát `FeetProbe` bằng Gizmos.
4. Đặt Coin có `Is Trigger = true`, gắn `CoinPickup2D`; cho Player đi qua coin. Xác nhận điểm tăng một lần và coin biến mất, không chặn Player.
5. Thêm `CollisionReporter2D` vào Player, cho Player rơi xuống Ground. Quan sát log contact point và normal.
6. Thêm MovingPlatform Kinematic, hai waypoint cách nhau **6 đơn vị** theo X, `speed = 3`. Quan sát nền đi từ điểm đầu đến điểm cuối khoảng **2 giây** trong điều kiện không bị giới hạn vận hành.
7. Tạo một quả bóng Dynamic với `CircleCollider2D` và thử `Mat2D_Rubber`; so sánh độ bật với material có Bounciness = 0. Ghi nhận kết quả thực tế, không mặc định độ cao bật bằng 80% độ cao rơi.
8. Thử tắt ô **Player – Ground** trong Layer Collision Matrix, chạy lại và giải thích vì sao Player không còn đứng trên Ground như trước. Khôi phục matrix sau khi thử.
9. Dùng **Profiler** để xem CPU phần Physics 2D và số collider/contact khi tăng số thùng/bóng; tránh đặt hàng trăm Collider phức tạp khi chỉ cần Box/Circle.

### Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Kết quả/giải thích |
| --- | --- |
| Ground cố định có cần Rigidbody2D Dynamic không? | Không. BoxCollider2D không có Rigidbody2D là collider tĩnh phù hợp. |
| Player 2 kg nhận xung lực 8 thì `Δv` bao nhiêu? | **4 đơn vị/giây** trong mô hình lý tưởng. |
| Nền Kinematic 3 đơn vị/giây đi 6 đơn vị mất bao lâu? | **2 giây** ở vận tốc ổn định, không tính dừng/tăng tốc. |
| Vì sao Coin không chặn Player? | Coin Collider2D bật `Is Trigger`, chỉ phát hiện vùng chồng lấn. |
| Vì sao collider không nhận callback? | Kiểm tra Rigidbody2D/body type, trigger, Layer Collision Matrix, `Simulated`, hình tiếp xúc và script. |
| `PhysicsMaterial2D` có tác dụng lên Renderer không? | Không; nó điều chỉnh contact physics của Collider2D, không đổi màu sprite. |
| Có thể dùng `Physics.Raycast` 3D để chọn BoxCollider2D không? | Không; dùng `Physics2D` và Collider2D. |
| Bật `Continuous` có giải quyết mọi xuyên vật không? | Không; còn phụ thuộc tốc độ, bước physics, hình học và thiết kế chuyển động. |

## 13. Lỗi thường gặp và quy tắc xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Player rơi xuyên sàn | Sàn thiếu Collider2D, layer bị tắt, body/collider không simulated hoặc điều khiển sai nhịp | Kiểm tra Collider2D, Layer Collision Matrix, Rigidbody2D và quy tắc chuyển động. |
| Player bị lật khi chạm tường | Rigidbody2D Dynamic không khóa Z rotation | Bật **Freeze Rotation Z** nếu thiết kế nhân vật không được quay. |
| Không nhặt được Coin | Quên `Is Trigger`, không có Rigidbody2D phù hợp, layer không tương tác hoặc script không tìm thấy counter | Xác nhận cấu hình và callback `OnTriggerEnter2D`. |
| Coin nhận điểm nhiều lần | Nhiều collider chạm trigger hoặc state không chặn lặp | Dùng cờ `collected` và kiểm tra vòng đời pooling. |
| Nhảy được giữa không trung | Ground probe chạm collider của Player hoặc layer không đúng | Loại Player khỏi ground mask, đặt FeetProbe đúng chân. |
| Nền di chuyển không bị tường đẩy dừng | Nền Kinematic đi theo code, không tự chịu lực như Dynamic | Chọn Body Type/thiết kế contact phù hợp; đừng giả định MovePosition tự giải quyết tránh vật cản. |
| Sàn băng không trơn như mong đợi | Code ép vận tốc/position, material không được gán vào Collider2D đúng | Kiểm tra material ở cả hai phía và logic điều khiển. |
| Nhảy quá cao/thấp sau khi đổi Mass | Xung lực phụ thuộc khối lượng | Thiết kế impulse theo khối lượng hoặc dùng điều khiển khác có chủ đích. |
| Hình hiển thị không khớp collider | Size/Offset, scale, SpriteRenderer hoặc collider phức tạp | Bật **Edit Collider** và Gizmos, kiểm tra hierarchy/scale. |
| FPS giảm khi nhiều Tilemap/Polygon | Quá nhiều contact/cạnh hoặc collider phức tạp | Cân nhắc CompositeCollider2D, giảm hình học và đo Profiler trên thiết bị đích. |

## Ghi nhớ

**Rigidbody2D quyết định cách body tham gia mô phỏng, Collider2D quyết định hình tiếp xúc và PhysicsMaterial2D quyết định ma sát/độ nảy khi tiếp xúc.** Với game 2D, chọn Dynamic cho vật chịu lực, Kinematic cho vật được điều khiển theo bước physics và Collider2D tĩnh cho nền không di chuyển. **Solid collision** và **trigger** phục vụ hai mục đích khác nhau; Layer Collision Matrix và cấu hình Rigidbody2D quyết định contact/callback có xuất hiện hay không. Dùng `FixedUpdate` với API Rigidbody2D phù hợp, kiểm tra hình collider/layer/material trong Scene và đo bằng Unity Profiler trước khi tối ưu.
