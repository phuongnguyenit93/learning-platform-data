# Thiết lập Rigidbody, Collider và vật liệu vật lý trong Unity 3D

> **Chương:** Vật lý 3D  
> **Phạm vi GAME_UNITY:** Xây dựng và phát hành game bằng Unity; tổ chức scene, GameObject, prefab, hành vi C# với `MonoBehaviour`; kết hợp vật lý, hình ảnh, âm thanh, tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `Rigidbody`, `Collider`, **Physics Material** (ở một số phiên bản gọi **Physic Material**) và vai trò của từng thành phần.
2. Chọn đúng cách cấu hình vật thể **tĩnh**, **động**, **kinematic** và **trigger** trong một scene 3D.
3. Thiết lập khối lượng, trọng lực, drag/damping, constraints, interpolation và collision detection cho một `Rigidbody`.
4. Chọn collider hình học phù hợp, tạo **compound collider** và tránh lỗi Mesh Collider, scale, hierarchy.
5. Điều chỉnh ma sát/độ nảy, giải thích vì sao hai bề mặt cùng ảnh hưởng kết quả tiếp xúc.
6. Thử va chạm, trigger, lực đẩy bằng C#, sau đó kiểm chứng bằng Physics Debugger và Profiler trên player build.

## 1. Ba thành phần phối hợp như thế nào?

Trong Unity **3D Physics**, ba thành phần thường gặp có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Không tự làm gì? |
| --- | --- | --- |
| `Transform` | Lưu vị trí, rotation, scale và quan hệ cha–con. | Không tự tạo va chạm vật lý. |
| `Collider` | Mô tả **hình học tham gia truy vấn/va chạm**; có thể là solid collider hoặc trigger. | Không tự làm GameObject rơi dưới trọng lực. |
| `Rigidbody` | Đưa vật thể vào quá trình mô phỏng động lực học: khối lượng, vận tốc, lực, trọng lực và các giới hạn. | Không tự xác định hình va chạm nếu không có collider thích hợp. |
| **Physics Material** | Thiết lập ma sát và độ nảy cho **bề mặt collider**. | Không quyết định vận tốc, lực hoặc logic nhặt vật phẩm. |

Ví dụ một quả bóng rơi trên sàn:

```text
Scene
├── Ground
│   └── BoxCollider             (bề mặt tĩnh)
└── Ball
    ├── SphereCollider          (hình va chạm)
    ├── Rigidbody               (khối lượng + trọng lực)
    └── BallImpulseDemo         (script yêu cầu lực đẩy)

Ground Collider + Ball Collider
              |
              v
       3D Physics Simulation
              |
              +--> Ball Rigidbody thay đổi chuyển động
              +--> Collision event (khi đủ điều kiện)
              +--> Ma sát / độ nảy từ Physics Material
```

**Một Collider không có Rigidbody** thường được hệ thống xem là **static collider**. Nó vẫn chặn một Rigidbody động khi hai vật chạm nhau. Khi muốn vật thể rơi, lăn, bị đẩy, cần một Rigidbody động phù hợp.

> Bài này dành cho **physics 3D**: `Rigidbody`, `BoxCollider`, `SphereCollider`, `OnCollisionEnter(Collision)`. Bộ physics **2D** dùng các kiểu riêng như `Rigidbody2D`, `BoxCollider2D` và `PhysicsMaterial2D`; không thể trộn hai hệ để tạo va chạm chung.

## 2. Ba nhóm vật thể cơ bản

| Nhóm | Cấu hình điển hình | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Static** | `Collider`, **không có Rigidbody** | Sàn, tường cố định | Tránh dịch chuyển collider tĩnh thường xuyên. |
| **Dynamic** | `Rigidbody` **không kinematic** + `Collider` | Bóng, thùng đẩy được, vật rơi | Chuyển động theo lực, vận tốc, gravity và tiếp xúc. |
| **Kinematic** | `Rigidbody` với `isKinematic = true` + Collider | Cửa/platform điều khiển bằng code hoặc animation | Không được lực/trọng lực mô phỏng điều khiển như dynamic; code/animation chủ động di chuyển. |

Hai điểm cần phân biệt:

- `isKinematic = true` **không** có nghĩa Rigidbody bị xóa khỏi hệ vật lý. Nó vẫn có thể tham gia các tương tác thích hợp với collider khác, nhưng bạn điều khiển chuyển động của nó.
- Một GameObject có thể làm **trigger** bằng cách bật `Collider.isTrigger`. Trigger chủ yếu phục vụ phát hiện vùng chồng lấn; nó **không tạo phản lực tiếp xúc như solid collider**.

**Quy tắc chọn nhanh:** sàn không di chuyển → static collider; thùng bị đẩy bằng lực → dynamic Rigidbody; cửa chuyển động theo đường định sẵn → cân nhắc kinematic Rigidbody; vùng nhặt vật phẩm → trigger kết hợp Rigidbody ở ít nhất một phía để nhận các callback tương ứng.

## 3. Cấu hình Rigidbody trong Inspector

Chọn một GameObject, nhấn **Add Component > Rigidbody**. Những thuộc tính và tên hiển thị có thể khác giữa các phiên bản Unity, đặc biệt giữa các bản trước Unity 6 và các bản mới.

| Thuộc tính | Ý nghĩa | Cách dùng ban đầu |
| --- | --- | --- |
| **Mass** | Khối lượng dùng trong tính lực/gia tốc của Rigidbody động. | Đặt tương quan hợp lý giữa các vật; ví dụ bóng 1, thùng 10. |
| **Use Gravity** | Cho Rigidbody động chịu gia tốc trọng trường của Physics 3D. | Bật cho bóng hoặc thùng rơi; không quyết định trọng lực toàn scene. |
| **Linear Damping / Drag** | Mức giảm chuyển động tuyến tính theo mô hình engine. | Dùng cho cảm giác cản; không thay thế Physics Material friction. |
| **Angular Damping / Angular Drag** | Mức giảm chuyển động quay. | Tăng nếu vật quay quá lâu theo yêu cầu gameplay. |
| **Is Kinematic** | Chuyển đối tượng sang cách điều khiển chuyển động kinematic. | Bật cho platform/cửa do code/animation điều khiển. |
| **Interpolate** | Làm mượt **hiển thị** giữa các bước mô phỏng vật lý. | Thử `Interpolate` cho vật có camera theo dõi khi thấy giật. |
| **Collision Detection** | Chọn phương pháp phát hiện va chạm, ảnh hưởng hiện tượng xuyên vật khi chuyển động nhanh. | Bắt đầu với `Discrete`, nâng mức phù hợp nếu đo/test thấy tunneling. |
| **Constraints** | Khóa dịch chuyển hoặc xoay theo trục. | Ví dụ khóa rotation của nhân vật để không ngã lăn. |

### 3.1. Mass và lực

Theo trực giác vật lý, một lực cùng độ lớn thường làm vật nhẹ thay đổi vận tốc nhiều hơn vật nặng. Unity hỗ trợ các `ForceMode` khác nhau khi gọi `Rigidbody.AddForce`:

- `ForceMode.Force`: áp dụng lực theo mô hình vật lý, thích hợp cho lực duy trì theo bước mô phỏng.
- `ForceMode.Impulse`: thay đổi chuyển động tức thời theo xung lực, **có xét khối lượng**.
- `ForceMode.Acceleration`: gia tốc không phụ thuộc khối lượng theo ngữ nghĩa API.
- `ForceMode.VelocityChange`: thay đổi vận tốc tức thời không phụ thuộc khối lượng.

Đừng dùng `transform.position += ...` trong mỗi `Update` để thay thế một Rigidbody động đang cần va chạm chuẩn. Thao tác đổi Transform trực tiếp có thể mang ý nghĩa dịch chuyển/teleport đối với simulation, không giống tác động bằng lực hoặc vận tốc.

### 3.2. FixedUpdate và interpolation

Unity thường thực hiện bước mô phỏng vật lý theo **fixed timestep**, có thể khác tần suất frame render:

```text
Update:       đọc input / xử lý ý định
                    |
                    v
FixedUpdate:  áp dụng lực / lệnh chuyển động vật lý
                    |
                    v
Physics:      mô phỏng, phát hiện tiếp xúc, giải va chạm
                    |
                    v
Rendering:    hiển thị kết quả; Interpolate có thể làm mượt
```

Thứ tự chi tiết của callback phụ thuộc vòng lặp engine; sơ đồ trên chỉ mô tả **phân chia trách nhiệm**. Một frame có thể có **0, 1 hoặc nhiều lần `FixedUpdate`**. `Interpolate` không làm tần suất simulation tăng, không thay collision detection và có thể tạo độ trễ hiển thị nhỏ; hãy bật khi quan sát thực tế cần làm mượt.

### 3.3. Collision Detection

| Mode | Ý nghĩa thực hành | Khi nên cân nhắc |
| --- | --- | --- |
| **Discrete** | Kiểm tra va chạm tại các bước mô phỏng rời rạc; thường nhẹ hơn. | Hầu hết vật chuyển động chậm hoặc collider đủ lớn. |
| **Continuous** | Bổ sung phương pháp phát hiện liên tục cho các cặp hỗ trợ. | Vật nhanh đôi khi xuyên collider tĩnh. |
| **Continuous Dynamic** | Thích hợp cho một số Rigidbody động nhanh cần xử lý chặt hơn các va chạm liên quan. | Đạn/vật nhanh khi điều kiện và collider phù hợp. |
| **Continuous Speculative** | Dùng cách dự đoán tiếp xúc, có thể hữu ích với một số kiểu chuyển động kể cả kinematic. | Kiểm tra khi các mode khác chưa phù hợp; có trade-off và có thể xuất hiện tiếp xúc “ảo”. |

Không có mode bảo đảm tuyệt đối mọi vật sẽ không bao giờ xuyên qua mọi bề mặt. Phương pháp liên tục có **chi phí** và **giới hạn theo hình va chạm/cặp đối tượng**. Để xử lý viên đạn cực nhanh, thường cần so sánh giữa Rigidbody CCD và giải pháp **raycast/sweep theo quãng đường**. Chỉ nâng mode cho các đối tượng thực sự cần.

## 4. Chọn Collider phù hợp

### 4.1. Các loại Collider 3D hay gặp

| Collider | Hình học | Tình huống phù hợp |
| --- | --- | --- |
| `BoxCollider` | Hộp chữ nhật | Thùng, tường, nền, vùng trigger. |
| `SphereCollider` | Hình cầu | Bóng, vật tròn, phạm vi phát hiện. |
| `CapsuleCollider` | Viên nang | Nhân vật đứng, vật dạng trụ bo tròn. |
| `MeshCollider` | Mesh tam giác | Địa hình/đồ vật có hình va chạm phức tạp khi thực sự cần. |
| `TerrainCollider` | Va chạm trên địa hình Terrain | Scene có Unity Terrain. |

**Bắt đầu từ collider đơn giản.** Một nhân vật nhìn giống người không nhất thiết cần MeshCollider bám đúng từng chi tiết cơ thể. CapsuleCollider thường ổn định và ít tốn hơn cho va chạm thân người; có thể thêm nhiều collider đơn giản cho những vùng cần độ chính xác hơn.

### 4.2. Mesh Collider: convex hay non-convex?

`MeshCollider` có thể dùng hình mesh chi tiết, nhưng cần lưu ý:

- **Non-convex MeshCollider** thường phù hợp với hình học **tĩnh** như môi trường phức tạp. Không dùng mặc định cho mọi vật có Rigidbody động.
- Nếu MeshCollider thuộc một Rigidbody **động (non-kinematic)**, Unity yêu cầu mesh collider ở dạng **Convex** theo các ràng buộc của hệ physics 3D.
- **Convex** là dạng bao lồi, không giữ được mọi hốc/lỗ của mesh gốc; nó còn có các giới hạn xử lý hình học.
- Đối với vật phức tạp nhưng chuyển động, nhiều **Box/Sphere/Capsule Collider** kết hợp thường là một lựa chọn đáng cân nhắc hơn mesh động.

Không thêm MeshCollider vào hàng trăm vật thể chỉ vì model đã có sẵn mesh. Việc cook collision mesh, bộ nhớ và chi phí tiếp xúc cần được đo trên thiết bị mục tiêu.

### 4.3. Compound Collider và quan hệ cha–con

Khi một vật cần nhiều hình va chạm, có thể đặt **một Rigidbody ở root** và nhiều collider ở root/child:

```text
Crate_Root
├── Rigidbody
├── BoxCollider                  (thân chính)
├── HandleLeft
│   └── BoxCollider              (tay cầm trái)
└── HandleRight
    └── BoxCollider              (tay cầm phải)
```

Các collider con **không có Rigidbody riêng** thường thuộc Rigidbody gần nhất trong hierarchy. Đây là **compound collider**. Nếu gắn Rigidbody lên từng child, bạn đã tạo nhiều vật thể physics độc lập, không còn chỉ là các hình của cùng một Rigidbody; khi cần liên kết nhiều Rigidbody hãy thiết kế `Joint` phù hợp.

**Scale cần chú ý:** scale âm hoặc không đồng đều, đặc biệt cùng rotation của cha, có thể làm hình collider khác dự kiến và gây vấn đề với một số loại MeshCollider. Khi có thể, giữ root vật lý ở scale `(1,1,1)`, điều chỉnh kích thước qua thuộc tính collider/visual root và kiểm tra hình va chạm trong Scene view.

## 5. Physics Material: ma sát và độ nảy

Physics Material 3D (nhiều bản Unity gọi **Physic Material**) là asset hoặc cấu hình gán cho collider để kiểm soát cách **hai bề mặt** phản ứng khi tiếp xúc. Tên đối tượng 3D này khác **Physics Material 2D**.

### 5.1. Thuộc tính cốt lõi

| Thuộc tính | Tác dụng | Ví dụ cảm giác |
| --- | --- | --- |
| **Static Friction** | Ma sát khi các bề mặt chưa trượt tương đối theo mô hình physics. | Thùng khó bắt đầu trượt trên sàn. |
| **Dynamic Friction** | Ma sát khi bề mặt đang trượt. | Thùng trượt rồi chậm lại. |
| **Bounciness** | Mức nảy khi va chạm, thường trong khoảng 0–1. | 0: ít nảy; 0,7: bóng có xu hướng bật lên. |
| **Friction Combine** | Quy tắc kết hợp ma sát của hai collider chạm nhau. | Average, Minimum, Multiply, Maximum. |
| **Bounce Combine** | Quy tắc kết hợp độ nảy của hai collider. | Average, Minimum, Multiply, Maximum. |

**Cả hai bề mặt đều quan trọng.** Nếu bóng có Bounciness 0,8 và nền 0,0, kết quả còn tùy quy tắc `Bounce Combine`, thiết lập solver, vận tốc va chạm và bounce threshold. Không thể khẳng định bóng “nảy đúng 80% độ cao” chỉ từ giá trị 0,8.

Ví dụ giá trị minh họa:

| Surface | Static Friction | Dynamic Friction | Bounciness | Ý định |
| --- | ---: | ---: | ---: | --- |
| `GroundRubber` | 0,8 | 0,6 | 0,05 | Nền bám tương đối, ít nảy. |
| `BallBouncy` | 0,1 | 0,1 | 0,8 | Bóng ít ma sát, dễ bật. |
| `IceSlippery` | 0,02 | 0,01 | 0 | Bề mặt trơn. |

Đây **không phải thông số bắt buộc**, chỉ là điểm bắt đầu để tự thử. Hai collider có material khác nhau cần quy tắc combine thích hợp. Nếu một collider không gán asset riêng, engine dùng cấu hình mặc định tương ứng; nên ghi rõ material ở cả hai phía khi muốn bài thử dễ tái lập.

### 5.2. Tạo và gán material

1. Trong Project, tạo **Physics Material/Physic Material** 3D bằng menu Create tương ứng của phiên bản Editor.
2. Đặt tên rõ, ví dụ `BallBouncy` và `GroundRubber`.
3. Trong Inspector của từng asset, chỉnh friction, bounciness và combine.
4. Kéo material vào trường **Material** trên `SphereCollider` hoặc `BoxCollider` (không phải material đồ họa trên MeshRenderer).
5. Chạy Play, quan sát bóng nảy/trượt; chỉ đổi một nhóm tham số mỗi lần và xem khác biệt.

**Đừng nhầm hai asset:** `Material` của Renderer đổi màu/shader bề mặt; **Physics Material** của Collider đổi tính chất tiếp xúc. Bạn có thể cho quả bóng hiển thị màu đỏ nhưng vẫn dùng material vật lý “Bouncy”; hai cấu hình này độc lập.

## 6. Thực hành: bóng rơi và nảy trên sàn

### 6.1. Dựng scene

1. Tạo scene mới; tạo một **Cube** tên `Ground`, đặt vị trí `(0, -0.5, 0)` và scale `(12, 1, 12)`. Giữ `BoxCollider`, **không thêm Rigidbody**.
2. Tạo một **Sphere** tên `Ball` tại `(0, 4, 0)`. Primitive Sphere có sẵn `SphereCollider`.
3. Gắn `Rigidbody` vào Ball: **Use Gravity bật**, **Is Kinematic tắt**, Mass `1`, Collision Detection ban đầu `Discrete`.
4. Tạo hai Physics Material `GroundRubber` và `BallBouncy` từ bảng phần 5; gán lần lượt cho `Ground.BoxCollider` và `Ball.SphereCollider`.
5. Nhấn Play. Quả bóng phải rơi xuống, va chạm với sàn và có phản ứng theo những thiết lập vật lý đã chọn.
6. Dừng Play, đổi `BallBouncy.Bounciness` từ 0,8 về 0 rồi Play lại. So sánh **độ nảy** trong cùng điều kiện; thử Friction và Combine sau đó.

### 6.2. File `BallImpulseDemo.cs`

Ví dụ C# dưới đây dùng một yêu cầu được **xếp cờ** rồi áp dụng lực trong `FixedUpdate`. Nhờ `ContextMenu`, người học không cần cấu hình Input System để thử thao tác đẩy quả bóng.

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody), typeof(SphereCollider))]
public sealed class BallImpulseDemo : MonoBehaviour
{
    [SerializeField, Min(0f)] private float impulse = 5f;

    private Rigidbody body;
    private bool impulseRequested;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        if (body == null || body.isKinematic)
        {
            Debug.LogError(
                "BallImpulseDemo cần Rigidbody động.", this);
            enabled = false;
        }
    }

    // Trong Play Mode: menu của component > Queue Upward Impulse.
    [ContextMenu("Queue Upward Impulse")]
    private void QueueUpwardImpulse()
    {
        impulseRequested = true;
    }

    // Hoặc UI/Input controller có thể gọi method public này.
    public void RequestImpulse()
    {
        impulseRequested = true;
    }

    private void FixedUpdate()
    {
        if (!impulseRequested) return;
        impulseRequested = false;

        body.AddForce(Vector3.up * impulse, ForceMode.Impulse);
    }

    private void OnCollisionEnter(Collision collision)
    {
        // Chỉ để thử nghiệm; không log mỗi frame trong bản phát hành.
        Debug.Log(
            $"Ball chạm {collision.gameObject.name}; " +
            $"relative speed={collision.relativeVelocity.magnitude:F2}",
            this);
    }
}
```

Gắn script vào `Ball` rồi:

1. Nhấn Play và chọn Ball trong **Hierarchy**.
2. Mở menu context của component `BallImpulseDemo`, chọn **Queue Upward Impulse** để đẩy Ball lên.
3. Quan sát bóng tiếp tục rơi/nảy và log `OnCollisionEnter` khi tiếp xúc.
4. Đổi Mass từ `1` thành `5`, giữ Impulse không đổi: vì `ForceMode.Impulse` xét khối lượng, thay đổi vận tốc do cùng xung lực sẽ khác.
5. Bật **Is Kinematic** trong Inspector và quan sát cảnh báo khi khởi tạo lại (dừng Play rồi Play). Rigidbody kinematic không chịu tác động xung lực theo cách của Rigidbody động.

**Vì sao dùng cờ?** Input và lệnh UI có thể đến ngoài `FixedUpdate`. Cờ giúp chuyển yêu cầu thành tác động physics ở bước cố định. Mẫu một cờ ở đây **gộp nhiều lần gọi RequestImpulse trước một bước physics thành một xung lực**; nếu gameplay cần giữ đủ từng phát bắn, dùng bộ đếm/queue sự kiện thay vì một `bool`.

Trong Unity 6, một số tên API vận tốc/damping khác những bản cũ (ví dụ `linearVelocity` và `linearDamping` thay cho các tên cũ trong tài liệu trước đó). Ví dụ này dùng `AddForce` để tránh phụ thuộc vào tên property vận tốc khi mới học; cần tra tài liệu đúng phiên bản trước khi dùng API khác.

## 7. Trigger: tạo vùng nhặt vật phẩm không chặn nhân vật

Để phát hiện nhân vật đi vào vùng nhặt vật phẩm:

1. Tạo `Pickup` với một `SphereCollider` hoặc `BoxCollider`.
2. **Bật Is Trigger** trên collider của Pickup.
3. Cho `Player` một collider và **Rigidbody 3D** theo thiết kế phù hợp (dynamic hoặc kinematic). Đảm bảo có Rigidbody ở ít nhất một phía để trigger event được phát theo điều kiện của physics 3D.
4. Đặt tag **Player** lên GameObject mang Rigidbody của nhân vật (hoặc cập nhật logic nhận diện cho cấu trúc prefab thực tế).
5. Gắn script sau lên Pickup; thử đưa Player đi vào vùng trigger.

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class PickupTrigger : MonoBehaviour
{
    private bool collected;

    private void OnTriggerEnter(Collider other)
    {
        if (collected) return;

        Rigidbody body = other.attachedRigidbody;
        if (body == null || !body.CompareTag("Player"))
            return;

        collected = true;
        Debug.Log("Player đã nhặt vật phẩm.", this);

        // Demo: hủy đối tượng. Game dùng pool nên trả về pool.
        Destroy(gameObject);
    }
}
```

**Lưu ý:** `RequireComponent(typeof(Collider))` chỉ đảm bảo component Collider được gắn theo cơ chế Editor; bạn vẫn phải **tự bật Is Trigger**. `OnTriggerEnter` không yêu cầu hai solid collider “đẩy nhau”; nó phản ánh sự **chồng lấn trigger** theo luật layer và physics. Với nhân vật có collider child, `other.attachedRigidbody` giúp truy ra Rigidbody mà collider đó thuộc về.

Nếu không thấy event, kiểm tra: Collider có enabled không, `Is Trigger` đã bật chưa, Rigidbody 3D có mặt ở một phía chưa, **Layer Collision Matrix** có cho phép hai layer tương tác không, hai collider có thực sự đi vào nhau trong mô phỏng không. Đừng nhầm `OnTriggerEnter(Collider)` với `OnCollisionEnter(Collision)`: chúng là **hai kiểu callback khác nhau**.

## 8. Layer, Trigger và các callback va chạm

### 8.1. Collision Matrix là công cụ lọc sớm

Trong **Edit > Project Settings > Physics**, Unity cung cấp **Layer Collision Matrix** để cấu hình nhóm layer nào có thể va chạm. Ví dụ:

| Cặp layer | Cấu hình gợi ý | Lý do |
| --- | --- | --- |
| Player – Environment | Bật | Nhân vật va chạm sàn/tường. |
| Enemy – Environment | Bật | Kẻ địch không xuyên môi trường. |
| Player – Pickup | Bật | Trigger cần nhận Player. |
| Pickup – Pickup | Có thể tắt | Hai vùng nhặt đồ không cần tương tác với nhau. |
| VFXOnly – Gameplay | Có thể tắt | Hiệu ứng chỉ để hiển thị không cần physics. |

Layer là **cơ chế lọc tương tác và truy vấn**, còn tag là **nhãn nhận diện đối tượng** thường dùng trong gameplay. `CompareTag("Player")` không thay thế cấu hình layer đúng.

### 8.2. Collision so với Trigger

| Loại | Collider thiết lập | Callback thường dùng | Hành vi |
| --- | --- | --- | --- |
| **Solid collision** | `isTrigger = false` | `OnCollisionEnter`, `OnCollisionStay`, `OnCollisionExit` | Tạo tiếp xúc/giải va chạm khi cặp hình và Rigidbody hợp lệ. |
| **Trigger overlap** | Một Collider có `isTrigger = true` | `OnTriggerEnter`, `OnTriggerStay`, `OnTriggerExit` | Phát hiện vào/ở trong/ra khỏi vùng; không tạo phản lực từ trigger. |

Collision message 3D phụ thuộc các điều kiện của Rigidbody/collider; điển hình **ít nhất một bên có Rigidbody non-kinematic** để nhận callback collision thông thường. Trigger event cần có **Rigidbody ở ít nhất một phía** theo ma trận tương tác của Unity. Đừng dựa vào hai static collider đứng yên chồng nhau để chờ `OnCollisionEnter` hay `OnTriggerEnter` như khi một Rigidbody động di chuyển.

Sự kiện được phát theo bước physics chứ không phải “ngay lúc Transform đổi vị trí bằng một dòng C#” trong mọi trường hợp. Với game cần kiểm tra trúng đạn cực nhanh, có thể bổ sung `Physics.Raycast`/cast phù hợp thay vì chỉ đợi callback tiếp xúc.

## 9. Những lỗi setup hay gặp

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Bóng không rơi | Không có Rigidbody, tắt `Use Gravity`, bật `Is Kinematic` hoặc freeze position. | Xem Inspector, Physics settings và Console. |
| Bóng rơi xuyên sàn | Thiếu/disable collider, trigger bật nhầm, layer không va chạm, vật quá nhanh hoặc collider scale sai. | Bật hiển thị collider; thử Discrete rồi CCD khi cần; kiểm tra layer. |
| Bóng không nảy | Bounciness thấp, combine/bounce threshold/solver hoặc các điều kiện tiếp xúc. | Kiểm tra Physics Material của **cả hai** Collider, thử vận tốc rơi khác. |
| Vật trượt “như băng” | Friction thấp, Combine khác dự kiến, damping hoặc lực điều khiển đang đẩy liên tục. | Tách kiểm thử vật lý và script di chuyển; xem ma sát của hai mặt. |
| Vật lăn/mất ổn định bất thường | Collider chồng lấn, khối lượng không hợp lý, scale/parent hoặc solver settings. | Xem collider gizmos, cấu trúc compound, Rigidbody root. |
| Trigger không được gọi | Chưa bật Is Trigger, không có Rigidbody hợp lệ, layer bị lọc hoặc sai chữ ký callback. | Kiểm tra `OnTriggerEnter(Collider)`, Physics Layer Matrix và Collider enabled. |
| Code nhận OnCollision nhưng không xử lý đúng | Một script dùng callback 2D trên physics 3D, hoặc Rigidbody kinematic/static không đáp ứng điều kiện. | Đổi sang kiểu callback 3D và xác minh loại Rigidbody. |
| Rigidbody giật khi camera theo | Physics fixed timestep khác render, camera update hoặc interpolation chưa phù hợp. | Thử Rigidbody Interpolate, xem logic camera và Profiler. |
| Vật nhanh xuyên tường mỏng | Tunneling của Discrete hoặc hình học/cặp collider không hỗ trợ CCD như kỳ vọng. | Thử collision detection phù hợp, raycast/sweep, giảm bước thời gian khi đã đo. |
| Static collider di chuyển gây tốn CPU | Đổi Transform của nhiều collider tĩnh liên tục. | Dùng kinematic Rigidbody cho đối tượng thực sự phải chuyển động, đo lại. |
| MeshCollider không hợp lệ với Rigidbody động | Mesh non-convex gắn vào Rigidbody non-kinematic. | Bật Convex khi phù hợp hoặc dùng compound colliders. |

**Một sai lầm phổ biến:** thấy vật va chạm không đúng và chỉnh hàng loạt Mass, Drag, Gravity, Physics Material, collider size cùng lúc. Cách đó khó biết tham số nào giải quyết vấn đề. Hãy thay **một biến mỗi lần**, giữ cảnh thử cố định và đọc thông báo Console của Unity.

## 10. Hiệu năng: đo chi phí physics ở đâu?

Trong game GAME_UNITY có nhiều enemy, prop, particle, VFX, UI, animation và audio, physics là **một phần** của frame. Một scene có ít collider vẫn có thể chậm do shader hoặc script; một scene có rất nhiều static collider cũng có thể chạy ổn nếu ít cặp tương tác. Không kết luận chỉ từ số Collider.

Những yếu tố thường ảnh hưởng:

- Số Rigidbody **dynamic** đang active và số cặp collider có khả năng tiếp xúc.
- Hình collider: primitive so với MeshCollider, đặc biệt mesh động và convex cooking.
- Tần suất thay đổi Transform/cấu trúc parent, số Rigidbody được khởi tạo/hủy.
- Fixed timestep và số bước physics được yêu cầu khi frame chậm.
- Các callback `OnCollisionStay`/`OnTriggerStay` có logic nặng, cấp phát bộ nhớ hoặc log liên tục.
- Collision Detection liên tục, solver iteration và các cấu hình đòi tính toán nhiều hơn.

### 10.1. Cách xem bằng Profiler và Physics Debugger

1. Mở **Window > Analysis > Profiler**, xem **CPU Usage** (Timeline/Hierarchy) và mục Physics khi phiên bản Editor hỗ trợ.
2. Mở **Physics Debugger** trong menu **Window > Analysis** nếu có; kiểm tra collider, Rigidbody, tiếp xúc và hình va chạm theo tùy chọn phiên bản.
3. Chạy cùng kịch bản với số đối tượng và tốc độ như nhau. So sánh trước/sau khi đổi collider hoặc collision detection.
4. Thử **Development Build** có profiler trên Android/PC mục tiêu; đánh giá lại bằng bản build ít overhead hơn khi cần.
5. Ghi frame time p50/p95, số collision pair/active body nếu có, GC allocation và độ ổn định hành vi; kiểm tra cả CPU/GPU để không tối ưu nhầm.

Ví dụ **ngân sách minh họa**: game hướng tới 60 FPS có khoảng `16,7 ms/frame` cho toàn bộ frame. Nếu CPU main thread đã tốn 15 ms cho render preparation, script, animation và UI, một thay đổi làm Physics tốn thêm 3 ms có thể gây tụt khung hình. Không có “ngân sách Rigidbody cố định” áp dụng cho mọi trò chơi.

### 10.2. Khi nào nên tối ưu?

Ưu tiên **đúng hành vi**: collider phù hợp, sự kiện không bị mất, nhân vật không xuyên tường. Sau đó tìm bottleneck thực tế; một số phương án có thể thử là thay MeshCollider bằng compound primitive, lọc layer, giảm các Rigidbody dynamic không cần thiết, prewarm pool, tối ưu callback và xem lại fixed timestep. Mỗi thay đổi phải được xác nhận bằng build và kịch bản gameplay đại diện.

## 11. Bài thực hành tự đánh giá

**Bối cảnh giả định:** Game 3D có một sàn phẳng, một quả bóng cao 4 m (theo quy ước 1 Unity unit xấp xỉ 1 m), một thùng gỗ có thể bị đẩy và một vùng nhặt tiền. Người chơi muốn bóng nảy, thùng không xuyên sàn, vùng tiền báo nhặt mà không chặn người chơi. Game dự kiến phát hành trên PC và Android.

**Yêu cầu:**

1. Chọn thành phần **Rigidbody, Collider và Is Trigger** cho `Ground`, `Ball`, `WoodenCrate` và `CoinPickup`; giải thích tại sao.
2. Đề xuất loại collider cho thùng hình hộp có hai tay cầm nhô ra; so sánh một BoxCollider lớn với compound collider.
3. Cho Ball có `Mass = 1` và WoodenCrate có `Mass = 5`. Nếu gọi `AddForce(Vector3.right * 10f, ForceMode.Impulse)` lên mỗi vật với các điều kiện khác tương đương, vật nào nhận thay đổi vận tốc lớn hơn? Tại sao?
4. Tạo Physics Material cho sàn, bóng và thùng. Mô tả cách chỉnh để bóng nảy rõ hơn nhưng thùng ít trượt hơn; giải thích vai trò Combine.
5. Nếu thùng được kéo bằng code mỗi frame, phân tích khi nào nên giữ Rigidbody động, khi nào dùng kinematic; nêu rủi ro khi trực tiếp đổi Transform.
6. Lập ít nhất **năm test** gồm collision, trigger, CCD của bóng nhanh, pause/scene reload và Profiler trên Android.

### Gợi ý đối chiếu

- **Ground:** BoxCollider, không Rigidbody vì đứng yên. **Ball:** SphereCollider và Rigidbody động có trọng lực. **Crate:** Rigidbody động và một/hơn một BoxCollider. **CoinPickup:** Collider có Is Trigger; khi muốn nhận event với Player, bảo đảm ít nhất một bên có Rigidbody theo luật physics 3D.
- Tay cầm chỉ cần collider bổ sung khi gameplay thực sự cần va chạm ở vùng đó. Nếu chỉ để trang trí, một BoxCollider thân chính có thể đủ và đơn giản hơn.
- Với `ForceMode.Impulse`, vật khối lượng `1` nhận thay đổi vận tốc lớn hơn vật khối lượng `5` nếu các yếu tố khác tương tự; điều này khác `ForceMode.VelocityChange`.
- Tăng Bounciness cho bóng và chọn Bounce Combine phù hợp; tăng Static/Dynamic Friction cho thùng và sàn. Cần quan sát hai bề mặt, không coi mỗi material quyết định toàn bộ kết quả.
- Rigidbody động cần cơ chế áp lực/vận tốc phù hợp với solver; kinematic dành cho chuyển động được code điều khiển chủ động. Đổi Transform trực tiếp thường không thay thế chuyển động physics một cách an toàn.
- Test bóng rơi/nảy, thùng nhận impulse/va chạm, pickup trigger đúng một lần, vật nhanh với Discrete/CCD, layer filtering, pause và reload, đo frame time trên PC/Android. Kết quả đúng quan trọng không kém FPS.

## 12. Checklist trước khi đưa physics 3D vào prefab/scene

- [ ] Đã phân loại từng GameObject: static, dynamic, kinematic hay trigger.
- [ ] Collider có hình học đơn giản nhất **đáp ứng gameplay**; MeshCollider phức tạp có lý do rõ.
- [ ] Rigidbody động có Mass, Gravity, damping, constraints và collision detection phù hợp.
- [ ] Các thao tác lực/chuyển động physics được đưa vào cơ chế fixed timestep phù hợp; không dùng `deltaTime` tùy tiện cho từng xung lực.
- [ ] Interpolation được dùng khi cần làm mượt, không nhầm với tăng độ chính xác va chạm.
- [ ] Physics Material được gán cho **Collider**, không nhầm với Renderer Material; đã xem friction/bounce của hai mặt.
- [ ] Compound collider có một Rigidbody root hợp lý; không vô tình tạo nhiều Rigidbody ở các child.
- [ ] Trigger và collision message có callback/chữ ký **3D** đúng, đủ điều kiện Rigidbody, Collider và layer.
- [ ] Đã kiểm tra scale, layer, active state, prefab references và các trường hợp spawn/disable/reload.
- [ ] Đã thử trên cùng scene với các biến thay đổi riêng lẻ và ghi kết quả.
- [ ] Đã dùng Physics Debugger/Profiler và player build trên thiết bị phát hành để đánh giá đúng chức năng lẫn hiệu năng.

**Ghi nhớ:** `Collider` xác định hình va chạm, `Rigidbody` quyết định cách vật chuyển động trong mô phỏng, còn **Physics Material** điều chỉnh ma sát và độ nảy tại tiếp xúc. Chọn đúng nhóm vật thể, dùng collider vừa đủ, điều khiển Rigidbody qua đường vật lý thích hợp và đo trên thiết bị đích sẽ giúp scene Unity 3D ổn định và dễ bảo trì hơn.

## Tài liệu tham khảo chính thức

- [Unity Manual — 3D Physics](https://docs.unity3d.com/Manual/PhysicsSection.html): tổng quan hệ physics 3D, Rigidbody, Collider và các cấu hình liên quan.
- [Unity Manual — Rigidbody](https://docs.unity3d.com/Manual/class-Rigidbody.html): Inspector và lựa chọn cấu hình vật thể động/kinematic.
- [Unity Manual — Colliders](https://docs.unity3d.com/Manual/CollidersOverview.html): các loại collider và trigger trong Unity.
- [Unity Manual — Physics Materials](https://docs.unity3d.com/Manual/class-PhysicMaterial.html): friction, bounciness và các quy tắc combine (đường dẫn có thể khác theo bản).
- [Unity Scripting API — Rigidbody.AddForce](https://docs.unity3d.com/ScriptReference/Rigidbody.AddForce.html): áp dụng lực và `ForceMode`.
- [Unity Scripting API — MonoBehaviour.FixedUpdate](https://docs.unity3d.com/ScriptReference/MonoBehaviour.FixedUpdate.html): vị trí xử lý logic theo fixed timestep.
- [Unity Scripting API — MonoBehaviour.OnTriggerEnter](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnTriggerEnter.html): điều kiện phát sự kiện trigger.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, frame time và các hệ thống game.

> Tên trường drag/damping, tên Physics Material, các mode collision detection và vị trí công cụ Debugger có thể khác theo phiên bản Unity. Khi áp dụng cho dự án thật, hãy đối chiếu tài liệu của đúng Editor/physics backend đang dùng và kiểm tra trên player build của nền tảng đích.
