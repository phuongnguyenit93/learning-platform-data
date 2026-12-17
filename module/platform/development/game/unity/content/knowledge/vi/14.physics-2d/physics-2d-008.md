# Xử lý tốc độ cao, rung và nhân vật bị kẹt trong vật lý 2D của Unity

## 1. Mục tiêu và ba nhóm lỗi cần phân biệt

Trong một game đi cảnh 2D bằng **Unity**, nhân vật có thể **xuyên qua tường** khi lao nhanh, **rung hình** dù vận tốc ổn định, hoặc **kẹt ở mép gạch và góc tường**. Ba biểu hiện trông gần giống nhau nhưng có nguyên nhân khác nhau:

- **Tốc độ cao / tunneling:** đối tượng đi quá xa giữa hai bước vật lý, khiến thuật toán phát hiện va chạm rời rạc bỏ sót vật cản mỏng.
- **Rung / jitter:** vị trí mô phỏng và vị trí hình ảnh không được cập nhật cùng nhịp; đôi khi có hai script cùng điều khiển Transform/Rigidbody hoặc camera đọc vị trí không phù hợp.
- **Bị kẹt / snagging / penetration:** collider chạm cạnh gạch, ma sát cản chuyển động, vật thể bị ép vào góc hoặc đã chồng lấn với môi trường.

Bài thuộc chương **Vật lý 2D** của module `GAME_UNITY`, tập trung vào `Rigidbody2D`, `Collider2D`, `MonoBehaviour` và quy trình quan sát, sửa lỗi, đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể chọn đúng **Collision Detection**, **Interpolation**, bước fixed timestep, hình dạng collider và cách điều khiển; viết controller mẫu có kiểm tra tiếp đất, thực hiện truy vấn phát hiện vật cản trước chuyển động tốc độ cao và xác minh bằng test scene.

## 2. Nền tảng: bước vật lý không trùng frame hình ảnh

Unity chạy cập nhật vật lý tự động theo **fixed timestep** (thông thường `Time.fixedDeltaTime = 0.02f` giây **thời gian game**), còn hình ảnh hiển thị theo tốc độ khung hình có thể biến động.

```text
Thời gian thực:  ─────────────────────────────────────────────>
Physics:          [Fixed]    [Fixed]    [Fixed]    [Fixed]
Render frames:     [Frame] [Frame]   [Frame] [Frame] [Frame]
```

Một frame render có thể không có `FixedUpdate` hoặc có nhiều `FixedUpdate` nếu hệ thống cần bắt kịp tiến độ mô phỏng. Vì vậy:

| Loại tác vụ | Vị trí thường phù hợp | Lý do |
| --- | --- | --- |
| Đọc input, ghi nhận nút nhấn | `Update` hoặc callback Input System | Không bỏ lỡ thao tác giữa các fixed step |
| Áp lực, đặt vận tốc Rigidbody2D, điều khiển chuyển động vật lý | `FixedUpdate` | Đồng bộ với physics simulation |
| Camera bám nhân vật | `LateUpdate` kết hợp interpolation nếu cần | Đọc vị trí hiển thị sau cập nhật thích hợp |
| UI, nút Pause, hiệu ứng menu | `Update` với scaled/unscaled time theo yêu cầu | Không bắt buộc chạy theo physics |

Vận tốc mang đơn vị **world units/giây**, không phải units/frame. Với vật chuyển động thẳng, quãng đường xấp xỉ giữa hai fixed step là:

\[
\Delta x = v \times \Delta t_{\mathrm{fixed}}
\]

Ví dụ viên đạn chạy `32` đơn vị/giây với `fixedDeltaTime = 0.02` giây: mỗi bước nó đi khoảng **0,64 đơn vị**. Một bức tường chỉ dày **0,08 đơn vị** có thể nằm trọn giữa hai vị trí lấy mẫu; nếu chỉ kiểm tra chồng lấn rời rạc, va chạm có nguy cơ bị bỏ sót.

**Phân biệt:** `Rigidbody2D.interpolation` làm mượt **hình ảnh giữa các bước**; `Rigidbody2D.collisionDetectionMode` giúp xử lý **phát hiện va chạm**. Bật interpolation không tự chữa tunneling.

## 3. Tốc độ cao: xác định nguyên nhân xuyên vật cản

### 3.1. Discrete và Continuous trong 2D

Với một `Rigidbody2D`, thuộc tính **Collision Detection** có các chế độ chính:

| Chế độ | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| `CollisionDetectionMode2D.Discrete` | Thường có chi phí thấp, thích hợp chuyển động chậm/vật lớn | Có thể bỏ sót vật cản mỏng khi tốc độ cao |
| `CollisionDetectionMode2D.Continuous` | Dùng kỹ thuật phát hiện va chạm liên tục để giảm hiện tượng xuyên vật cản trên đường đi | Tốn thêm chi phí tính toán; không bảo đảm giải quyết mọi tình huống |

Ví dụ trên Rigidbody2D của viên đạn:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class FastProjectilePhysics2D : MonoBehaviour
{
    [SerializeField, Min(0f)] private float _speed = 32f;
    [SerializeField] private Vector2 _direction = Vector2.right;
    private Rigidbody2D _body;

    private void Awake()
    {
        _body = GetComponent<Rigidbody2D>();
        _body.collisionDetectionMode = CollisionDetectionMode2D.Continuous;
        _body.gravityScale = 0f;
    }

    private void FixedUpdate()
    {
        // Unity 6: linearVelocity (đơn vị world/giây).
        if (_direction.sqrMagnitude > 0.000001f)
        {
            _body.linearVelocity = _direction.normalized * _speed;
        }
    }
}
```

Đoạn mã được viết cho **Unity 6**; trên Unity 2022 LTS và các bản cũ hơn, thuộc tính vận tốc tương ứng thường là `Rigidbody2D.velocity` thay cho `linearVelocity`. Kiểm tra API của phiên bản Editor trước khi sao chép. Đặt object trên layer và collision matrix cho phép va chạm với tường; gắn `Collider2D` **không bật Is Trigger** nếu mục tiêu là nhận phản ứng va chạm vật lý.

**Continuous không phải “bật là xong”:** các va chạm với trigger, vật thể bị dịch chuyển tức thời (teleport), hình học rất mỏng, cấu hình layer sai hoặc collider di chuyển không qua Physics có thể vẫn gây hành vi không mong đợi. Một dự án dùng hàng trăm projectile tốc độ cao cần đo tác động CPU trước khi bật Continuous trên mọi Rigidbody2D.

### 3.2. Sweep chủ động cho đạn rất nhanh

Nếu thiết kế đạn cần xử lý trúng mục tiêu theo đường di chuyển, có thể **truy vấn trước khi dịch chuyển**, thay vì chỉ chờ `OnCollisionEnter2D`. Ví dụ, khi biết hướng, độ dài bước đi và bán kính/hộp của đạn:

```csharp
// origin = vị trí tâm đạn; direction phải chuẩn hóa.
// width/height là kích thước world của hộp dùng để xấp xỉ viên đạn.
float travel = speed * Time.fixedDeltaTime;
RaycastHit2D hit = Physics2D.BoxCast(
    origin, new Vector2(width, height), angleDegrees,
    direction, travel, obstacleMask);

if (hit.collider != null)
{
    // Xử lý trúng đích theo luật gameplay rồi dừng/hủy đạn.
}
```

Đây là **đoạn minh họa đặt trong phương thức**, không phải một class chạy độc lập. `Physics2D.BoxCast` quét một hộp theo hướng; nó có bề rộng nên thường phù hợp hơn tia không độ dày nếu kích thước projectile quan trọng. `Physics2D.Raycast` cũng hữu ích cho hitscan, nhưng ray mảnh có thể bỏ qua vật cản lệch khỏi đường tâm.

Khi áp dụng vào game:

1. Chọn `LayerMask` chỉ chứa vật cản và mục tiêu hợp lệ; đừng để collider của chính viên đạn gây self-hit.
2. Xử lý **một nguồn quyết định trúng đích**: nếu vừa cast trước chuyển động vừa dùng callback va chạm, cần cơ chế chống gây damage hai lần.
3. Với hình ban đầu đã chồng lấn mục tiêu, cần xử lý kiểm tra overlap riêng nếu game yêu cầu; đừng mặc định sweep giải quyết mọi trường hợp khởi đầu.
4. Giải quyết hit trước khi dịch chuyển vượt qua tường; `RaycastHit2D.distance` là khoảng quét tới va chạm, không phải khoảng cách đến tâm collider.
5. Không dùng `Transform.Translate` để đi xuyên qua mô phỏng Rigidbody rồi hy vọng CCD có thể sửa tất cả.

### 3.3. Có nên giảm fixedDeltaTime?

Giảm bước từ `0,02` xuống `0,01` giây khiến mô phỏng có khoảng **100** fixed step/giây game thay vì **50**, giúp giảm quãng đường giữa hai bước với cùng vận tốc nhưng thường **tăng chi phí CPU**. Đây là một cách hỗ trợ, không thay thế hình học collider đúng và collision detection phù hợp.

Không tăng tần suất physics chỉ để giải quyết một projectile rất nhanh trong khi phần còn lại của game chạy ổn; cân nhắc query chủ động hoặc thuật toán di chuyển chuyên biệt cho projectile.

## 4. Rung hình: phân biệt physics jitter với camera jitter

### 4.1. Interpolation và Extrapolation

`Rigidbody2D.interpolation` có các lựa chọn:

- `None`: vị trí hình ảnh bám trực tiếp các bước physics; nếu FPS render cao hơn tần suất fixed step, có thể thấy vật thể nhảy từng nấc.
- `Interpolate`: làm mượt vị trí hiển thị dựa trên trạng thái vật lý trước đó. Thường tốt cho nhân vật/camera follow, đổi lại có **độ trễ hiển thị xấp xỉ một bước vật lý**.
- `Extrapolate`: dự đoán vị trí theo xu hướng vận tốc; có thể nhìn mượt nhưng đoán quá khi vật thể dừng đột ngột hoặc va tường.

Đặt interpolation cho **Rigidbody2D di chuyển** và quan sát trên 30/60/120 FPS. Đây là lựa chọn cho phần hiển thị, **không** làm thay đổi thực chất va chạm mà Physics 2D đã tính.

### 4.2. Lỗi cập nhật Rigidbody và Transform trộn nhau

Một trường hợp thường gây rung:

```csharp
// Anti-pattern: cùng một GameObject có Rigidbody2D dynamic
// nhưng script khác cứ đẩy Transform trong Update.
private void Update()
{
    transform.position += Vector3.right * 0.1f;
}
```

Nếu một script đặt vị trí Transform mỗi frame trong khi Rigidbody2D giải quyết va chạm theo fixed step, hai hệ có thể liên tục “giành quyền” về vị trí. Thay bằng chính sách thống nhất:

- **Dynamic Rigidbody2D:** điều khiển qua vận tốc/lực và các ràng buộc vật lý; ưu tiên cập nhật trong `FixedUpdate`.
- **Kinematic Rigidbody2D:** khi cần chuyển động có kiểm soát, dùng `Rigidbody2D.MovePosition` hoặc API tương ứng trong fixed step, kèm kiểm tra va chạm theo thiết kế.
- **Object trang trí không tham gia physics:** có thể dùng `Transform` trong `Update`, nhưng đừng xem nó như thân va chạm động.

Một camera đặt trong `LateUpdate` nhưng theo `Transform` bị thay bằng physics fixed step mà **không có interpolation** vẫn có thể thấy giật. Kiểm tra cả mục tiêu lẫn camera, không chỉ chỉnh riêng camera smoothing.

### 4.3. Pixel art và rung do lượng tử tọa độ

Trong game pixel art, hình ảnh đôi khi rung vì:

- Camera và sprite ở vị trí world không phù hợp lưới pixel.
- Hệ thống pixel-perfect và camera smoothing áp dụng hai kiểu làm tròn khác nhau.
- Nhân vật bị scale lẻ, camera zoom không nhất quán hoặc sprite được cập nhật ở frame khác camera.

Khi đó nguyên nhân có thể **không phải lỗi mô phỏng physics**. Hãy thử tắt camera follow, kiểm tra Pixel Perfect Camera (nếu dùng URP/2D package thích hợp), quan sát tọa độ Rigidbody2D và vị trí hình vẽ riêng rẽ.

## 5. Nhân vật bị kẹt: ba cơ chế thường gặp

### 5.1. Ma sát khiến nhân vật “dính” tường

Trong platformer, nhân vật đang giữ hướng vào tường có thể giảm tốc khi rơi sát tường vì **friction** giữa vật liệu hai collider. Sử dụng `PhysicsMaterial2D` với Friction thấp hoặc 0 cho collider của nhân vật nếu thiết kế muốn trượt dễ, và cân nhắc Bounciness = 0 để tránh nảy.

**Đừng mặc định friction = 0 là đúng cho mọi game:** platformer có thể cần ma sát khi chạy trên sàn, còn game xe hoặc mô phỏng cần độ bám riêng. Nếu muốn khác nhau giữa mặt đất và tường, có thể dùng collider/logic tiếp xúc và điều khiển riêng, thay vì thay toàn bộ vật liệu một cách mù quáng.

### 5.2. Mép Tilemap và đường nối collider

Một Tilemap có nhiều tile liền nhau có thể sinh ra **nhiều cạnh collider nhỏ**. Nhân vật dạng BoxCollider2D có thể bị vướng ở mối nối, bậc thấp hoặc góc cạnh.

Các biện pháp cần thử:

- Với địa hình Tilemap, xem xét **TilemapCollider2D + CompositeCollider2D** để hợp nhất biên hình học khi phù hợp. Tên tùy chọn Inspector thay đổi theo Unity version (ví dụ *Used by Composite* hoặc *Composite Operations*).
- Dùng collider bo tròn như `CapsuleCollider2D` cho nhân vật để giảm kẹt ở cạnh bậc nhỏ, nếu hình học gameplay cho phép.
- Xem lại kích thước/căn chỉnh collider, tile pivot, scale của Grid và những khoảng hở vô ý.
- Nếu có nhiều collider con, kiểm tra mỗi collider có vai trò rõ ràng (thân vật lý, hurtbox, trigger) và layer phù hợp.

Không “chữa” mép tile bằng cách mỗi frame dịch nhân vật xuyên qua tường: điều đó có thể tạo tunneling hoặc làm game mất tính nhất quán.

### 5.3. Bị chồng lấn (penetration) hoặc ép vào góc

Khi spawn/teleport nhân vật vào trong collider tĩnh hoặc ép nhiều Rigidbody vào một góc, solver phải cố tách các vật thể ra. Có thể xuất hiện rung, bị bật mạnh hoặc nhân vật không thể di chuyển theo ý người chơi.

**Quy trình xử lý:**

1. Kiểm tra điểm spawn bằng query overlap theo **hình dạng nhân vật**, không chỉ bằng một điểm giữa sprite.
2. Tránh thay vị trí Transform liên tục làm collider chui vào tường; nếu teleport, đặt vị trí hợp lệ và xóa vận tốc không còn phù hợp.
3. Nếu một nhân vật được phép đứng trên dốc hoặc cạnh, kiểm tra contact normal và hình học dưới chân trước khi áp quy tắc nhảy/di chuyển.
4. Khi cần xử lý một đối tượng thực sự đã overlap, dùng API đo khoảng cách hai Collider2D để chẩn đoán mức chồng lấn, rồi quyết định điểm an toàn để đưa về. Không dịch vật thể tùy tiện theo một vector cố định mà không xét collider khác.

Ví dụ quan sát:

```csharp
ColliderDistance2D info = playerCollider.Distance(wallCollider);
if (info.isOverlapped)
{
    Debug.Log("Player đang chồng lấn; signed distance = " +
              info.distance);
}
```

Đoạn trên là code đặt trong phương thức có `Collider2D playerCollider` và `wallCollider` hợp lệ. `ColliderDistance2D.distance` có dấu; giá trị âm thường cho biết mức xuyên chồng lấn. **Không dùng một kết quả Distance duy nhất** để kết luận đã tìm được vị trí thoát khỏi mọi vật cản.

## 6. Ví dụ hoàn chỉnh: controller 2D có thể kiểm thử

Đây là một motor cho game đi cảnh:

- Nhận input theo dạng lệnh, không phụ thuộc bàn phím/gamepad cụ thể.
- Dùng `Rigidbody2D` ở `FixedUpdate`, không cập nhật Transform tùy ý.
- Kiểm tra tiếp đất bằng một vùng chân nhỏ thuộc layer Ground.
- Xếp hàng lệnh Jump từ `Update` để tránh bỏ lỡ sự kiện nhấn giữa hai fixed step.
- Bật **Continuous** và **Interpolate** cho Rigidbody2D để minh họa hai mục đích khác nhau.

### 6.1. FastPlatformerMotor2D.cs (Unity 6)

```csharp
using UnityEngine;

namespace MiniRunner.Physics2D
{
    // Collider2D là lớp cơ sở; thêm CapsuleCollider2D trong Inspector.
    [RequireComponent(typeof(Rigidbody2D))]
    public sealed class FastPlatformerMotor2D : MonoBehaviour
    {
        [SerializeField, Min(0f)] private float _runSpeed = 12f;
        [SerializeField, Min(0f)] private float _jumpSpeed = 11f;
        [SerializeField] private Transform _feet;
        [SerializeField, Min(0.01f)] private float _groundRadius = 0.12f;
        [SerializeField] private LayerMask _groundLayers;

        private Rigidbody2D _body;
        private float _moveInput;
        private bool _jumpQueued;

        private void Awake()
        {
            _body = GetComponent<Rigidbody2D>();
            _body.bodyType = RigidbodyType2D.Dynamic;
            _body.collisionDetectionMode = CollisionDetectionMode2D.Continuous;
            _body.interpolation = RigidbodyInterpolation2D.Interpolate;
            _body.constraints |= RigidbodyConstraints2D.FreezeRotation;
        }

        // Input adapter gọi trong Update hoặc từ action callback.
        public void SetMoveInput(float horizontal)
        {
            _moveInput = Mathf.Clamp(horizontal, -1f, 1f);
        }

        public void RequestJump()
        {
            _jumpQueued = true;
        }

        public void ClearInput()
        {
            _moveInput = 0f;
            _jumpQueued = false;
        }

        private void OnDisable()
        {
            ClearInput();
        }

        private void FixedUpdate()
        {
            if (_body == null)
            {
                return;
            }

            bool grounded = _feet != null &&
                Physics2D.OverlapCircle(
                    _feet.position, _groundRadius, _groundLayers) != null;

            // Unity 6; Unity 2022 LTS dùng velocity tương ứng.
            Vector2 velocity = _body.linearVelocity;
            velocity.x = _moveInput * _runSpeed;

            if (_jumpQueued && grounded)
            {
                velocity.y = _jumpSpeed;
            }

            _jumpQueued = false;
            _body.linearVelocity = velocity;
        }

        private void OnDrawGizmosSelected()
        {
            if (_feet == null)
            {
                return;
            }

            Gizmos.color = Color.green;
            Gizmos.DrawWireSphere(_feet.position, _groundRadius);
        }
    }
}
```

**Phiên bản API:** Với Unity 2022 LTS hoặc phiên bản cũ sử dụng `Rigidbody2D.velocity`, thay **cả hai** chỗ đọc/ghi `_body.linearVelocity` bằng `_body.velocity`. Không dùng đồng thời hai cách trên một code path. Motor này cố ý gán vận tốc ngang trực tiếp để có điều khiển “arcade”; với game muốn tăng tốc/chậm dần hoặc chịu lực đẩy, hãy thiết kế acceleration và giới hạn vận tốc riêng.

**Lưu ý tại chỗ tiếp đất:** `OverlapCircle` chỉ trả một collider nếu có chồng lấn, và có thể nhận trigger tùy cấu hình Physics2D. `_groundLayers` phải gồm **chỉ collider nền phù hợp**, không gồm collider player. Đặt `_feet` hơi thấp ở chân nhân vật và radius đủ nhỏ để không nhận mặt tường bên cạnh là mặt đất. Với platformer yêu cầu xác định đúng độ dốc, one-way platform và chiều pháp tuyến, nên thay test đơn giản này bằng **shape cast/contact filter** phù hợp.

### 6.2. Input adapter bàn phím với Input System

Nếu đã cài package **Input System**, tạo `MotorKeyboardInput2D.cs`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

namespace MiniRunner.Physics2D
{
    [RequireComponent(typeof(FastPlatformerMotor2D))]
    public sealed class MotorKeyboardInput2D : MonoBehaviour
    {
        private FastPlatformerMotor2D _motor;

        private void Awake()
        {
            _motor = GetComponent<FastPlatformerMotor2D>();
        }

        private void Update()
        {
            Keyboard keyboard = Keyboard.current;
            if (keyboard == null)
            {
                _motor.ClearInput();
                return;
            }

            bool right = keyboard.dKey.isPressed ||
                         keyboard.rightArrowKey.isPressed;
            bool left = keyboard.aKey.isPressed ||
                        keyboard.leftArrowKey.isPressed;

            float horizontal = (right ? 1f : 0f) - (left ? 1f : 0f);
            _motor.SetMoveInput(horizontal);

            if (keyboard.spaceKey.wasPressedThisFrame)
            {
                _motor.RequestJump();
            }
        }

        private void OnDisable()
        {
            if (_motor != null)
            {
                _motor.ClearInput();
            }
        }
    }
}
```

Mã input dùng `Keyboard.current` để demo; dự án thực có thể lấy `Move`/`Jump` từ `PlayerInput`, gamepad hoặc virtual controls rồi gọi cùng API motor. Không đặt phần đọc phím trong `FixedUpdate` vì một lần nhấn nhanh có thể xảy ra giữa hai fixed step.

**Thiết lập scene:** Tạo GameObject `Player` với `Rigidbody2D Dynamic`, `CapsuleCollider2D`, hai script trên và một child `Feet` ở phần chân. Tạo layer `Ground` cho sàn và các tường được xem là nền, gán `_groundLayers` phù hợp; sprite là child riêng nếu cần lật hướng hình. Tạo sàn từ BoxCollider2D, sau đó chạy thử. Nếu dùng Input System package, cấu hình Active Input Handling và package tương ứng với phiên bản Editor.

## 7. Debug liên hệ giữa va chạm, rung và vật thể bị kẹt

Khi nhân vật kẹt, cần biết **đang chạm collider nào và theo pháp tuyến nào**, thay vì chỉ nhìn sprite. Tạo một script nhỏ để vẽ contact normals:

```csharp
using UnityEngine;

public sealed class ContactProbe2D : MonoBehaviour
{
    private void OnCollisionStay2D(Collision2D collision)
    {
        for (int i = 0; i < collision.contactCount; i++)
        {
            ContactPoint2D contact = collision.GetContact(i);
            Debug.DrawRay(contact.point, contact.normal * 0.4f,
                          Color.magenta);
        }
    }
}
```

Gắn script vào Player hoặc vật thể đang debug. Khi chạy, bật **Gizmos** trong Scene/Game view phù hợp để nhìn đường màu tím. **Contact normal** giúp xác định nhân vật đang đè vào sàn, tường, cạnh gạch hay góc; không nên log mọi contact mỗi fixed step trong bản phát hành vì có chi phí.

Quy trình khoanh vùng:

1. Dừng camera follow, xem Rigidbody2D có **rung thật trong world** hay chỉ sprite/camera rung.
2. Chọn Rigidbody2D, xem body type, constraints, interpolation, collision detection, gravity scale và linear velocity.
3. Bật Gizmos và nhìn collider wireframe; tìm các mép/góc, collider trùng nhau hoặc vùng spawn nằm trong tường.
4. Kiểm tra **Physics 2D Layer Collision Matrix**; sai layer có thể khiến vật thể xuyên qua nhau dù đã bật Continuous.
5. Vô hiệu hóa từng script điều khiển để tìm trường hợp **nhiều script cùng thay vị trí/vận tốc**.
6. Nếu nhân vật kẹt trên tilemap, thử CompositeCollider2D hoặc capsule; nếu dính tường, kiểm tra PhysicsMaterial2D friction.
7. Chạy lại ở FPS khác nhau và quan sát CPU Physics, GC Alloc, thời gian fixed step bằng **Unity Profiler**.

## 8. Kịch bản đặc biệt: moving platform, dốc và teleport

### 8.1. Moving platform

Một nền tảng moving platform có `Rigidbody2D Kinematic` thường nên được điều khiển trong `FixedUpdate` bằng API vật lý như `MovePosition`. Nếu nền tảng di chuyển bằng `Transform` trong `Update` trong khi người chơi là Rigidbody2D Dynamic, tiếp xúc có thể rung hoặc không được giải quyết nhất quán.

Khi nhân vật đứng trên platform, đừng vội parent toàn bộ Rigidbody2D vào platform nếu điều đó tạo ra biến đổi Transform ngoài hệ Physics. Hãy quyết định cách truyền chuyển động nền tảng, dùng vận tốc/platform delta hợp lý và kiểm tra trên cả đường ngang, dọc và khi platform đổi hướng.

### 8.2. Dốc, bậc và one-way platform

Với mặt nghiêng, chỉ phát hiện “có gì đó dưới chân” chưa đủ để kết luận đang đứng trên sàn: contact normal cần có thành phần hướng lên đủ lớn. Có thể so với `Vector2.up` bằng dot product theo ngưỡng góc:

\[
\cos(\theta) = \mathbf{n}\cdot(0,1)
\]

Nếu giới hạn dốc leo là **45°**, một mặt đất có normal hướng lên đạt ngưỡng gần `cos(45°)≈0.707`. Đối với one-way platform dùng `PlatformEffector2D`, cần xem xét chiều tiếp xúc và cấu hình collider chứ không chỉ dùng OverlapCircle.

### 8.3. Teleport và respawn

Khi respawn vào điểm mới:

- Chọn điểm không trùng collider môi trường theo **kích thước nhân vật**, rồi đặt vị trí.
- Reset vận tốc không còn phù hợp (ví dụ vận tốc rơi trước lúc chết); nếu có yêu cầu giữ momentum, phải thể hiện rõ trong luật game.
- Ngừng input/callback cũ hoặc coroutine đang điều khiển nhân vật trước khi khôi phục.
- Nếu camera dùng SmoothDamp/interpolation, thiết lập lại camera và trạng thái theo dõi để không thấy kéo dài từ vị trí cũ.

Với Rigidbody2D, teleport thỉnh thoảng theo policy game là việc khác với **ghi Transform liên tục mỗi frame** để điều khiển nhân vật.

## 9. Ma trận kiểm thử trên một scene nhỏ

Tạo `Physics2DStressLab`: một Player có Rigidbody2D + CapsuleCollider2D, tường mỏng `0.08` đơn vị, sàn từ các BoxCollider2D sát nhau, một khu vực TilemapCollider2D, một moving platform và vài điểm spawn sát góc. Dùng cùng vị trí đầu, cùng vận tốc và ghi lại kết quả trước/sau chỉnh sửa.

| Ca | Tác động | Điều cần xác minh |
| --- | --- | --- |
| A | Đạn 32 units/s với Discrete, đi qua tường mỏng | Có thể xuyên khi vị trí lấy mẫu bỏ qua tường; ghi nhận tần suất |
| B | Chuyển sang Continuous | Tỷ lệ xuyên giảm trong tình huống phù hợp; so sánh CPU Physics |
| C | Dùng BoxCast trước khi dịch chuyển đạn | Hit được xử lý tại đường quét, kể cả khi bước di chuyển lớn; không gây damage hai lần |
| D | Player có interpolation None, chạy 120 FPS với fixed 50 Hz | Quan sát nấc chuyển động giữa hai fixed step |
| E | Chuyển Player sang Interpolate | Hình ảnh mượt hơn, dù có độ trễ hiển thị nhỏ |
| F | Cho hai script cùng ghi Transform và Rigidbody | Rung/lệch nhịp; khôi phục một nguồn điều khiển |
| G | Nhân vật rơi sát tường có friction cao | Có thể bị dính/chậm rơi; so với PhysicsMaterial2D friction thấp |
| H | Chạy qua nhiều mép Tilemap | Tìm snagging; thử collider capsule và composite |
| I | Spawn vào tường hoặc góc | Phát hiện overlap; dịch spawn tới điểm hợp lệ thay vì sửa vị trí mỗi frame |
| J | Moving platform đổi hướng | Player không rung trượt bất thường; kiểm tra lịch di chuyển và interpolation |

**Chỉ kết luận sau khi thử trên thiết bị đích:** kết quả trong Editor chịu tác động từ Profiler, Gizmos và thời gian khung hình của chính Editor. Trên mobile cấu hình thấp, giảm fixed timestep có thể tăng CPU đáng kể; kiểm tra build với số Rigidbody và collider thực tế.

## 10. Bài tập vận dụng

**Tình huống:** Game `MiniRunner 2D` có nhân vật chạy tối đa **12 đơn vị/giây**, viên đạn di chuyển **40 đơn vị/giây**, tường dày **0,1 đơn vị** và fixed timestep **0,02 giây game**. Khi nhảy sát bức tường được làm bằng nhiều collider gạch, nhân vật đôi khi dính tường. Ở 120 FPS, sprite đôi lúc có cảm giác giật dù di chuyển logic khá đều.

### Đề bài

1. Tính khoảng dịch chuyển một fixed step của nhân vật và viên đạn. Vì sao độ dày tường nhỏ hơn khoảng dịch chuyển tạo nguy cơ tunneling khi dùng Discrete?
2. Đề xuất cách cấu hình collision detection của viên đạn. Khi nào cần dùng raycast/box cast trước chuyển động?
3. Chỉ ra vì sao bật Rigidbody2D interpolation có thể giảm rung hình nhưng không chữa xuyên tường.
4. Chọn callback phù hợp để đọc Jump và để áp vận tốc Rigidbody2D. Giải thích cách giữ lệnh Jump giữa hai fixed step.
5. Nếu nhân vật dính tường do ma sát, bạn sẽ thay giá trị nào ở PhysicsMaterial2D và kiểm tra tác dụng phụ nào?
6. Nếu snagging xuất hiện ở mối nối gạch, thử phương pháp tổ chức collider nào? Nếu spawn đang overlap, vì sao không nên đẩy nhân vật “một ít sang phải” theo công thức cố định?
7. Thiết kế một bài đo A/B: trước và sau bật Continuous, Interpolate, CompositeCollider2D; nêu kết quả gameplay và chỉ số Profiler cần quan sát.

### Tự đối chiếu

- Nhân vật: `12 × 0.02 = 0.24` đơn vị/step; đạn: `40 × 0.02 = 0.8` đơn vị/step. Tường dày `0,1` đơn vị có nguy cơ nằm giữa hai vị trí mẫu của đạn.
- Continuous giúp giảm tunneling do vật lý tốc độ cao; một **shape cast trước bước** phù hợp nếu game cần phát hiện trúng đích chủ động, có kích thước projectile đáng kể hoặc phản ứng collision đặc thù.
- Interpolation cải thiện vị trí hiển thị giữa các fixed step, **không** thay đổi phát hiện va chạm.
- Đọc lệnh nhấn trong `Update`/Input System callback, đặt cờ `jumpQueued`; trong `FixedUpdate` kiểm tra grounded, áp vận tốc rồi xóa cờ.
- Friction thấp hơn giúp bớt dính tường nhưng có thể làm player trượt trên mặt đất; kiểm tra lại cảm giác chạy/đứng trên dốc.
- Với Tilemap, cân nhắc CompositeCollider2D và chỉnh kích thước collider. Với spawn đang chồng lấn, phải tìm vị trí an toàn theo hình học thực tế, không chỉ dịch theo một hướng tùy ý.
- Đo số lần xuyên tường, số lần mắc kẹt trên đường chạy lặp lại, mức rung hình và chi phí Physics CPU/fixed step. Không chỉ dựa vào cảm nhận khi xem một lần.

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Đạn xuyên qua tường mỏng | Tốc độ cao + Discrete, quá xa mỗi physics step | Continuous, cast chủ động, thiết kế collider và bước phù hợp |
| Đạn trúng nhưng không gọi callback | Collider là Trigger hoặc layer collision không bật; chỉ dựa vào callback sai loại | Kiểm tra `OnTriggerEnter2D`/`OnCollisionEnter2D`, layer matrix và body types |
| Player rung dù vận tốc đều | Render và fixed step khác nhịp, không có interpolation | Bật Interpolate, xem lại camera và lịch cập nhật |
| Player bị dịch ngược bất thường | Hai script tranh quyền thay Transform/Rigidbody | Chỉ giữ một nguồn điều khiển vật lý |
| Player dính tường | PhysicsMaterial2D friction cao hoặc script giữ lực ép vào tường | Chỉnh friction hợp lý, phân tích contact normals |
| Player vướng liên tục trên sàn gạch | Tilemap có nhiều mép và góc collider | CompositeCollider2D, capsule và chỉnh hình học |
| Nhảy bị mất lúc FPS cao/thấp | Chỉ gọi `GetKeyDown` trong `FixedUpdate` | Đọc trong Update, đệm lệnh tới fixed step |
| Nhảy được khi đang chạm tường | Ground check radius/layer quá rộng | Kiểm tra vị trí chân và contact normal/ground layers |
| Respawn làm nhân vật bị bật mạnh | Spawn nằm trong collider, vận tốc cũ chưa xóa | Kiểm tra overlap, chọn vị trí hợp lệ, reset vận tốc |
| CPU physics tăng sau khi sửa | Fixed timestep quá nhỏ hoặc bật Continuous hàng loạt | Profile trên build, chỉ tối ưu các vật thực sự cần |

## 12. Kết luận và tài liệu tham khảo

Để xử lý đúng vật lý 2D trong Unity, hãy phân loại lỗi trước:

1. **Xuyên vật cản:** đánh giá tốc độ × fixed timestep, Collision Detection và nhu cầu cast trước chuyển động.
2. **Rung:** kiểm tra lịch `Update`/`FixedUpdate`, Rigidbody2D interpolation, camera và việc có nhiều nguồn ghi vị trí.
3. **Bị kẹt:** kiểm tra PhysicsMaterial2D, mép Tilemap, hình collider, contact normals và trạng thái overlap/teleport.

Không có một thiết lập duy nhất chữa mọi vấn đề. Mỗi thay đổi cần được kiểm tra lại với scene có thể tái hiện lỗi, bộ thông số cố định, và số liệu từ Unity Profiler trên thiết bị đích.

### Tài liệu Unity chính thức

- [Rigidbody2D — Scripting API](https://docs.unity3d.com/ScriptReference/Rigidbody2D.html)
- [Rigidbody2D.collisionDetectionMode — Scripting API](https://docs.unity3d.com/ScriptReference/Rigidbody2D-collisionDetectionMode.html)
- [Rigidbody2D.interpolation — Scripting API](https://docs.unity3d.com/ScriptReference/Rigidbody2D-interpolation.html)
- [CollisionDetectionMode2D — Scripting API](https://docs.unity3d.com/ScriptReference/CollisionDetectionMode2D.html)
- [Physics2D.BoxCast — Scripting API](https://docs.unity3d.com/ScriptReference/Physics2D.BoxCast.html)
- [Physics2D.OverlapCircle — Scripting API](https://docs.unity3d.com/ScriptReference/Physics2D.OverlapCircle.html)
- [Collider2D.Distance — Scripting API](https://docs.unity3d.com/ScriptReference/Collider2D.Distance.html)
- [PhysicsMaterial2D — Scripting API](https://docs.unity3d.com/ScriptReference/PhysicsMaterial2D.html)
- [CompositeCollider2D — Scripting API](https://docs.unity3d.com/ScriptReference/CompositeCollider2D.html)
- [Unity Profiler — Manual](https://docs.unity3d.com/Manual/Profiler.html)
