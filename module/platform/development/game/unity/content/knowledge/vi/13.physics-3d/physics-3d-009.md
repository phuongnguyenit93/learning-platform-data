# Xử lý xuyên vật thể, interpolation và chế độ phát hiện va chạm

Một viên đạn bay nhanh đôi khi xuyên qua bức tường mỏng, nhân vật nhìn như giật khi camera theo dõi, hoặc quả bóng chạm tường nhưng hình ảnh lại đi quá điểm tiếp xúc. Đây là ba hiện tượng dễ bị đánh đồng, trong khi nguyên nhân có thể khác nhau: **phát hiện va chạm bỏ sót**, **vị trí hiển thị không mượt giữa hai bước vật lý**, hoặc **code trực tiếp dịch chuyển Transform mà không để physics solver xử lý**.

Bài thuộc chương **Vật lý 3D** của module **GAME_UNITY**. Mục tiêu là điều khiển GameObject/`Rigidbody` và Collider đúng cách trong scene/prefab bằng C# và `MonoBehaviour`, đồng thời biết đánh đổi giữa độ chính xác va chạm và hiệu năng khi phát hành game trên thiết bị đích. Đây là bài về **Physics 3D** (`Rigidbody`, `Collider`), không phải các API `Rigidbody2D`/`Collider2D`.

Sau bài này, bạn có thể:

- Giải thích hiện tượng **tunneling** và phân biệt nó với giật hình do render.
- Chọn giữa `Discrete`, `Continuous`, `ContinuousDynamic` và `ContinuousSpeculative` theo kiểu chuyển động.
- Hiểu tác dụng riêng của `Rigidbody.interpolation`, `FixedUpdate` và `Time.fixedDeltaTime`.
- Thiết lập thí nghiệm Unity có thể lặp lại để so sánh các chế độ.
- Chẩn đoán collider, layer, Rigidbody, trigger, bước vật lý và lỗi dịch chuyển kiểu teleport.
- Biết khi nào cần thêm truy vấn quét hình học (*cast*) thay vì trông chờ một thiết lập CCD xử lý mọi tình huống.

## 1. Hai dòng thời gian: render và vật lý

Unity thường cập nhật việc vẽ khung hình theo nhịp `Update()`/render, còn mô phỏng vật lý 3D theo bước thời gian cố định trong `FixedUpdate()` và physics simulation. Nhịp render có thể biến đổi theo hiệu năng CPU/GPU, còn bước vật lý được cấu hình bằng **Fixed Timestep** (`Time.fixedDeltaTime`).

Ví dụ với `fixedDeltaTime = 0.02` giây, hệ vật lý đặt mục tiêu mô phỏng khoảng **50 bước/giây thời gian game**. Trong một render frame có thể có **0, 1 hoặc nhiều** fixed steps, tùy thời gian đã tích lũy và giới hạn của engine. Do đó không được giả định một `Update` luôn ứng với đúng một `FixedUpdate`.

```text
Render frames:    |----frame----|--frame--|------frame------|
Physics samples:  P0   P1   P2   P3   P4    P5   P6   P7
                  (nhịp fixed timestep, không nhất thiết
                   trùng với thời điểm render)
```

| Vấn đề | Hệ thống liên quan | Công cụ cần nghĩ tới |
| --- | --- | --- |
| Vật nhanh đi xuyên collider | Phát hiện va chạm trong các bước vật lý | CCD, chiều dày collider, physics cast, cách điều khiển Rigidbody. |
| Rigidbody chuyển động đúng nhưng thấy giật | Hình ảnh giữa các mẫu vị trí vật lý | `Rigidbody.interpolation`, camera update, frame rate. |
| Va chạm xuất hiện muộn hoặc không nhận callback | Cấu hình Rigidbody/Collider/layer/trigger | Collision matrix, loại collider, vị trí code điều khiển. |
| Game lag khi có nhiều vật thể | Tải CPU/solver/CCD và render | Profiler, Fixed Timestep, collider đơn giản và culling. |

**Nguyên tắc:** `interpolation` chủ yếu tác động **vị trí/hướng hiển thị** của Rigidbody giữa các physics updates; `collisionDetectionMode` tác động **cách tìm va chạm**. Bật interpolation **không phải cách chữa** một viên đạn bị tunneling.

## 2. Tunneling: vì sao vật thể có thể xuyên qua tường?

Với kiểm tra va chạm rời rạc (*discrete collision detection*), physics engine quan sát vị trí của collider ở các bước mô phỏng. Nếu vật thể đi rất xa giữa hai mẫu, nó có thể ở **trước bức tường** tại bước A và **sau bức tường** tại bước B mà không có trạng thái chồng lấn đủ để phát hiện tiếp xúc trong kiểu kiểm tra thông thường.

Với vật chuyển động đều, quãng đường đi trong một bước xấp xỉ:

```text
distancePerStep = speed × fixedDeltaTime

Ví dụ: speed = 50 đơn vị/giây
       fixedDeltaTime = 0,02 giây
       distancePerStep = 1 đơn vị/bước
```

Nếu tường chỉ dày **0,1 đơn vị** theo hướng di chuyển, quãng đường 1 đơn vị/bước cho thấy rủi ro bỏ sót đáng kể. Đây **không** phải phép thử bảo đảm va chạm sẽ bị bỏ sót: kích thước collider, solver, quỹ đạo, cặp đối tượng và cấu hình engine cũng ảnh hưởng kết quả.

Tunneling có thể xảy ra khi:

- Vật thể rất nhanh hoặc collider rất mỏng.
- Bước vật lý quá thưa so với kích thước và vận tốc của vật.
- Đối tượng bị dịch chuyển bằng `transform.position` hoặc đặt vị trí mới kiểu **teleport**, làm mất ý nghĩa đường chuyển động liên tục giữa hai bước.
- Cấu hình CCD không phù hợp với cặp collider hoặc kiểu chuyển động (động, kinematic, xoay nhanh).
- Collider nằm sai layer, bị disable hoặc cảnh vật được thay đổi bằng Transform nhưng chưa đồng bộ với truy vấn vật lý.

**Không nên mặc định mọi trường hợp “xuyên vật thể” đều là lỗi CCD.** Trước hết hãy kiểm tra có thực sự tồn tại cặp collider cần va chạm hay không.

## 3. Các chế độ phát hiện va chạm của Rigidbody 3D

Trong **Rigidbody → Collision Detection** của Inspector hoặc thuộc tính `Rigidbody.collisionDetectionMode`:

| Chế độ | Cơ chế và trường hợp dùng | Đánh đổi/giới hạn |
| --- | --- | --- |
| `Discrete` | Chế độ cơ bản, phù hợp đa số vật không quá nhanh hoặc collider đủ lớn. | Có nguy cơ tunneling với chuyển động nhanh và vật cản mỏng. |
| `Continuous` | CCD dựa trên quét chuyển động (*sweep-based*) nhằm cải thiện va chạm của Rigidbody với **static collider**. | Tốn thêm xử lý so với Discrete; không phải giải pháp tổng quát cho mọi cặp hai vật động. |
| `ContinuousDynamic` | Sweep-based CCD cho Rigidbody động chuyển động nhanh, bao gồm các trường hợp tương tác với Rigidbody động phù hợp. | Chi phí cao hơn; cần cân nhắc chế độ của vật thể đối diện và hình học va chạm. |
| `ContinuousSpeculative` | CCD mang tính **dự đoán** bằng vùng va chạm mở rộng; hữu ích cả với một số **kinematic Rigidbody** và chuyển động góc. | Có thể tạo tiếp xúc dự đoán dư (*ghost contacts*) khiến vật bị đẩy/trượt hoặc gặp “dốc vô hình”. |

Các chế độ và hành vi cụ thể còn phụ thuộc phiên bản Unity, cặp collider và khả năng của physics backend. Đây là **hướng lựa chọn**, không phải cam kết mọi vật tốc độ cao sẽ không xuyên tường.

### Hướng chọn nhanh

- **Đồ vật rơi chậm, thùng hộp thông thường:** thử `Discrete` trước.
- **Đạn/bi động lao nhanh vào tường tĩnh:** thử `Continuous` hoặc `ContinuousDynamic`, đo độ ổn định và CPU.
- **Hai Rigidbody động có thể di chuyển nhanh và va nhau:** cân nhắc `ContinuousDynamic` cho vật nhanh; kiểm tra cấu hình của vật còn lại theo trường hợp thực tế.
- **Vật kinematic di chuyển nhanh hoặc đối tượng xoay nhanh:** kiểm thử `ContinuousSpeculative` và theo dõi nguy cơ ghost contact.
- **Đạn cực nhanh, gameplay bắt buộc phải ghi nhận hit:** cân nhắc thêm `Physics.Raycast`/`SphereCast` hoặc hệ thống hit-scan, thay vì chỉ tăng chất lượng CCD cho toàn scene.

`Continuous`, `ContinuousDynamic` là các chế độ thường được dùng cho **Rigidbody không kinematic**. `ContinuousSpeculative` thường phù hợp hơn khi cần CCD cho **kinematic Rigidbody**; luôn kiểm tra kết quả ở phiên bản Unity và collider thực tế.

### Tại sao Continuous Dynamic không nhất thiết là “tốt nhất”?

CCD tốn công hơn vì engine phải cân nhắc đường di chuyển dự kiến, thời điểm tiếp xúc hoặc vùng va chạm dự đoán. Bật chế độ đắt nhất cho hàng nghìn vật thể có thể làm giảm FPS và tăng chi phí vật lý đáng kể, nhất là trên thiết bị di động. Một vật nhỏ chạy rất nhanh có thể cần mô hình **raycast/hitscan**; một chiếc thùng chậm chỉ cần `Discrete`. Phải tối ưu **theo nguy cơ** chứ không áp đặt một giá trị cho mọi prefab.

## 4. Interpolation: làm mượt hình ảnh giữa những physics steps

`Rigidbody.interpolation` có ba lựa chọn phổ biến:

| Giá trị | Hình ảnh được trình bày như thế nào? | Khi nào dùng? |
| --- | --- | --- |
| `None` | Không làm mượt chuyển động bằng interpolation của Rigidbody. | Vật ít chuyển động, khi chi phí/độ trễ không đáng, hoặc đang chẩn đoán vật lý. |
| `Interpolate` | Nội suy từ **những trạng thái vật lý đã biết** để có tư thế hiển thị mượt. | Player/camera target nhìn thấy rõ giật ở frame render không khớp fixed timestep. |
| `Extrapolate` | Dự đoán vị trí hiển thị dựa trên trạng thái/vận tốc gần đây. | Trường hợp ưu tiên cảm giác phản hồi nhanh hơn và chấp nhận sai lệch dự đoán. |

**Interpolate** thường làm hình ảnh trễ khoảng **một physics step** so với trạng thái mô phỏng mới nhất vì dùng trạng thái đã tính. **Extrapolate** có thể hiển thị vật thể đi **quá vị trí thực** khi vừa đụng tường hoặc đổi hướng đột ngột, rồi điều chỉnh lại — nhìn như xuyên nhẹ dù mô phỏng có thể đã phát hiện va chạm.

Ví dụ:

```csharp
using UnityEngine;

public sealed class PhysicsPresentation : MonoBehaviour
{
    [SerializeField] private Rigidbody body;

    private void Awake()
    {
        if (body == null)
        {
            Debug.LogError("[BODY_NOT_ASSIGNED]", this);
            enabled = false;
            return;
        }

        // Chỉ điều chỉnh cách hiển thị tư thế giữa các bước vật lý.
        body.interpolation = RigidbodyInterpolation.Interpolate;
    }
}
```

Đặt `body` vào đúng Rigidbody cần làm mượt. **Không** kỳ vọng đoạn mã này chữa tunneling khi bullet đi quá xa giữa hai bước.

### Camera theo Rigidbody

Nếu camera theo một Rigidbody đang được nội suy, camera có thể cập nhật ở `LateUpdate()` để bám theo tư thế **đã được trình bày** của Transform. Tránh để camera tự dùng hai nguồn vị trí khác nhau: một nguồn đọc `Rigidbody.position` ở fixed step, nguồn khác đọc `transform.position` đã nội suy trong render. Khi hình ảnh giật, hãy cô lập xem lỗi đến từ Rigidbody, camera hay frame rate bằng cách tắt từng thành phần.

## 5. Di chuyển đúng nhịp vật lý

Mô hình phổ biến là **đọc input trong Update** rồi áp dụng hành vi lên Rigidbody trong **FixedUpdate**:

```csharp
using UnityEngine;

public sealed class ForceMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float acceleration = 6f;
    private Rigidbody body;
    private Vector3 requestedDirection;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        if (body == null)
        {
            Debug.LogError("[RIGIDBODY_MISSING]", this);
            enabled = false;
        }
    }

    private void Update()
    {
        // Legacy Input Manager: chỉ dùng nếu dự án đã bật hỗ trợ.
        requestedDirection = new Vector3(
            Input.GetAxisRaw("Horizontal"), 0f,
            Input.GetAxisRaw("Vertical")).normalized;
    }

    private void FixedUpdate()
    {
        if (body == null) return;

        body.AddForce(
            requestedDirection * acceleration,
            ForceMode.Acceleration);
    }
}
```

Ví dụ này áp dụng **gia tốc** lên Rigidbody động có Collider, không cố đặt Transform sang một tọa độ mới mỗi frame. Để kiểm soát tốc độ tối đa, ma sát hoặc dừng chính xác cần thiết kế motor bổ sung; không nên coi việc không ấn nút là vật thể tự dừng ngay. Nếu dự án bật **Input System Package (New) only**, thay mã đọc Legacy input bằng callback/action thích hợp; nguyên tắc truyền lệnh từ render update sang fixed update không đổi.

### Những cách thường gây vấn đề

| Cách điều khiển | Rủi ro | Lựa chọn phù hợp hơn |
| --- | --- | --- |
| Ghi `transform.position` trong `Update` để đẩy một Rigidbody động đi xuyên thế giới | Bỏ qua đường di chuyển hợp lý của physics solver; dễ teleport/tunneling. | Dùng lực/vận tốc hoặc motor dựa trên Rigidbody tùy thiết kế. |
| `Rigidbody.MovePosition` mỗi `Update` | Không đồng bộ với fixed timestep; hành vi tùy loại body. | Áp dụng trong `FixedUpdate`, nhất là chuyển động **kinematic** có chủ đích. |
| Gọi `AddForce` mỗi render frame | Lượng lực phụ thuộc số frame hiển thị. | Gọi trong `FixedUpdate` với tham số lực phù hợp. |
| Đặt lại vị trí với `Rigidbody.position` đột ngột | Teleport, không phải chuyển động liên tục cần CCD. | Chỉ dùng teleport khi có ý định (respawn), đồng bộ physics và xử lý overlap. |
| Dùng `Transform.Translate` cho vật thể cần phản ứng va chạm động | Solver không thực sự sở hữu chuyển động. | Thiết kế lại với Rigidbody hoặc controller/quét chuyển động riêng. |

**Trường hợp ngoại lệ:** teleport là hợp lệ khi chuyển cảnh, đặt spawn hoặc khôi phục save. Nhưng cần xử lý trường hợp vị trí mới đang nằm trong collider, reset vận tốc khi phù hợp và cập nhật trạng thái mô phỏng; không nên dùng teleport làm vòng điều khiển chuyển động liên tục rồi kỳ vọng CCD quét giữa hai vị trí.

## 6. Thí nghiệm tái hiện xuyên tường và so sánh CCD

Mục đích của thí nghiệm là **kiểm chứng tại Editor và Player**, không chỉ nhớ tên một enum.

### Thiết lập scene

1. Tạo scene thử `PhysicsCCDTest`. Trong **Project Settings → Time**, kiểm tra **Fixed Timestep = 0.02** giây; ghi nhận nếu dự án đang dùng giá trị khác.
2. Tạo Cube làm **Wall** tại `(0, 0, 4)`, scale `(4, 3, 0.1)`, để `BoxCollider` bật, **Is Trigger = false**, không gắn Rigidbody (vật cản tĩnh).
3. Tạo Sphere làm **FastBall** tại `(0, 0, 0)`, scale `(0.1, 0.1, 0.1)`, giữ `SphereCollider` và gắn `Rigidbody`. Tắt **Use Gravity**, đặt **Is Kinematic = false**, đặt **Interpolation = None** ban đầu.
4. Gắn script `FastBodyLauncher` bên dưới lên FastBall; đặt `Launch Speed = 50` và **Collision Detection = Discrete**.
5. Play và xem liệu bóng được ghi nhận va chạm với tường hay có lúc xuất hiện phía sau tường. Vì collider của bóng có đường kính khoảng **0.1 đơn vị**, độ dày tường **0.1**, trong khi mỗi bước 0.02 giây bóng đi được khoảng **1 đơn vị**, nguy cơ tunneling cao.
6. Dừng Play, đặt **Collision Detection = ContinuousDynamic** rồi thử lại nhiều lần. Ghi số lần có callback va chạm và điểm tiếp xúc. Có thể so sánh thêm `Continuous` và `ContinuousSpeculative`.
7. Thử riêng `Interpolation = Interpolate` trong cả cấu hình Discrete và ContinuousDynamic để nhìn rõ: **độ mượt của hình ảnh không tương đương phát hiện va chạm**.

### Script FastBodyLauncher.cs

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody), typeof(SphereCollider))]
public sealed class FastBodyLauncher : MonoBehaviour
{
    [SerializeField, Min(0f)] private float launchSpeed = 50f;
    [SerializeField] private CollisionDetectionMode detectionMode =
        CollisionDetectionMode.Discrete;
    [SerializeField] private RigidbodyInterpolation interpolation =
        RigidbodyInterpolation.None;

    private Rigidbody body;
    private bool launched;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        body.isKinematic = false;
        body.useGravity = false;
        body.collisionDetectionMode = detectionMode;
        body.interpolation = interpolation;

        Debug.Log(
            $"[PHYSICS_SETUP] mode={body.collisionDetectionMode} " +
            $"interpolation={body.interpolation} " +
            $"fixedStep={Time.fixedDeltaTime}", this);
    }

    private void FixedUpdate()
    {
        if (launched)
            return;

        launched = true;

        // VelocityChange cho thay đổi vận tốc tức thời,
        // không phụ thuộc khối lượng. Không teleport Transform.
        body.AddForce(
            transform.forward * launchSpeed,
            ForceMode.VelocityChange);

        Debug.Log("[BALL_LAUNCHED]", this);
    }

    private void OnCollisionEnter(Collision collision)
    {
        if (collision.contactCount > 0)
        {
            ContactPoint point = collision.GetContact(0);
            Debug.Log(
                $"[BALL_HIT] object={collision.gameObject.name} " +
                $"point={point.point} normal={point.normal}", this);
        }
        else
        {
            Debug.Log(
                "[BALL_HIT] object=" + collision.gameObject.name, this);
        }
    }
}
```

**Đọc kết quả đúng cách:** mỗi lần Play chỉ phóng bóng một lần. Nếu không có `[BALL_HIT]`, kiểm tra cả việc bóng thật sự đi qua tường, layer collision, Collider/Is Trigger, hướng forward và Rigidbody trước khi kết luận chế độ CCD thất bại. Khi thay mode, phải **dừng Play và chạy lại** để có cùng vị trí/vận tốc khởi đầu. Mã minh họa dùng một lực `VelocityChange` trong fixed step đầu tiên, không đặt lại vận tốc ở mỗi frame.

Đừng xem đây là benchmark số liệu tuyệt đối cho mọi phiên bản Unity. Hình học, collider tiếp xúc, frame timing và tính năng CCD có thể khác theo cấu hình; ghi nhận thông số và kết quả thực nghiệm thay vì dựa vào một lần Play.

## 7. Phân biệt xuyên thật với ảo giác hiển thị

Khi quả bóng **trông** đi qua tường nhưng `OnCollisionEnter` vẫn báo va chạm, có thể là:

- **Extrapolation vượt quá vị trí thật:** render đã dự đoán vật đang đi tiếp, solver vừa cho vật dừng ở tường.
- **Camera giật/chậm theo Rigidbody:** camera bám theo vị trí fixed chưa mượt trong khi mesh được nội suy, hoặc ngược lại.
- **Mesh lệch Collider:** collider ở đúng nơi nhưng mesh là child được đặt local offset, scale không đúng, hoặc animator di chuyển hình ảnh độc lập.
- **Collision response yếu/hết bước giải:** vật đã có tiếp xúc nhưng solver vẫn còn phần xuyên lấn trong vài bước, nhất là với mass ratio/hình học phức tạp.

Gợi ý điều tra trong Editor: bật **Gizmos/Physics Debugger** phù hợp phiên bản Unity để xem Collider; tắt interpolation tạm thời; ghi `Rigidbody.position`, `Transform.position` và log callback; kiểm tra mesh child. Chỉ sau khi biết **mô phỏng bỏ sót hit** hay **hình ảnh lệch mô phỏng** mới chọn giải pháp.

## 8. Khi CCD vẫn chưa đủ: physics cast và thiết kế đạn

Đối với đạn rất nhanh, không nhất thiết phải mô phỏng một viên bi vật lý có Rigidbody. Có thể kiểm tra **đường đi dự kiến** bằng raycast/sphere cast, xác định mục tiêu trúng và xử lý gameplay trực tiếp.

| Mô hình | Thường phù hợp với | Lưu ý |
| --- | --- | --- |
| **Hitscan Raycast** | Súng đạn có thời gian bay gần như tức thì. | Bắt đúng mục tiêu trên tia, không mô phỏng chuyển động vật thể của viên đạn. |
| **SphereCast/CapsuleCast** | Đạn có bán kính hoặc vật thể cần quét thể tích dọc đường đi. | Cần chọn khoảng cách, layer và xử lý va chạm khi bắt đầu đã overlap. |
| **Rigidbody + CCD** | Vật thể có quỹ đạo, nảy, lực hoặc tương tác vật lý liên tục. | Kiểm tra chế độ phù hợp từng cặp collider và hiệu năng. |
| **CharacterController.Move / motor riêng** | Nhân vật cần chuyển động gameplay có ý thức và kiểm tra va chạm theo lệnh. | Không thay thế mọi hành vi Rigidbody động. |

Ví dụ dùng **raycast** để kiểm tra hit dọc một hướng từ điểm bắn:

```csharp
using UnityEngine;

public sealed class HitscanWeapon : MonoBehaviour
{
    [SerializeField] private Transform muzzle;
    [SerializeField, Min(0f)] private float range = 30f;
    [SerializeField] private LayerMask hittableLayers = ~0;

    public void Fire()
    {
        if (muzzle == null)
        {
            Debug.LogError("[MUZZLE_MISSING]", this);
            return;
        }

        if (Physics.Raycast(
            muzzle.position,
            muzzle.forward,
            out RaycastHit hit,
            range,
            hittableLayers,
            QueryTriggerInteraction.Ignore))
        {
            Debug.Log(
                $"[HITSCAN_HIT] target={hit.collider.name} " +
                $"point={hit.point}", this);
            // Xử lý sát thương qua contract gameplay riêng.
        }
    }
}
```

Đây là **phát hiện mục tiêu trên tia**; nó chưa tính độ cong, thời gian bay, xuyên vật thể, phản lực hay đường nảy. Với viên đạn có thể tích đáng kể, sử dụng cast tương ứng và kiểm tra trường hợp xuất phát đã nằm **bên trong collider**. `LayerMask` và `QueryTriggerInteraction` giúp quy định vật thể nào được xét; phải kiểm thử cả các collider nằm sai layer.

Không dùng `Physics.Raycast` như một “thuốc chữa chung” khi vấn đề thực sự là đặt Rigidbody vào vị trí mới mỗi frame hoặc các Collider không tương tác theo collision matrix.

## 9. Checklist chẩn đoán trong scene/prefab

Khi báo lỗi “xuyên vật thể”, kiểm tra theo thứ tự để tránh thay đổi hàng loạt thông số:

| Bước | Cần xác minh | Dấu hiệu hoặc phép thử |
| --- | --- | --- |
| 1. **Đúng physics domain** | `Rigidbody`/`Collider` (3D), không lẫn `Rigidbody2D`/`Collider2D`. | Callback `OnCollisionEnter` thuộc 3D, `OnCollisionEnter2D` thuộc 2D. |
| 2. **Collider hiện diện** | Collider bật, kích thước phù hợp mesh và không nằm lệch. | Dùng collider gizmo/Physics Debugger, xem child offset/scale. |
| 3. **Collider/Trigger đúng loại** | Cần va chạm vật lý thì `Is Trigger = false`. | Trigger thường dùng `OnTriggerEnter`, không ngăn vật xuyên theo kiểu collider đặc. |
| 4. **Layer Collision Matrix** | Hai layer có được cho phép tương tác trong Physics settings? | Thử đặt tạm vào hai layer có collision được bật. |
| 5. **Body type** | Đối tượng là static collider, Rigidbody dynamic hay kinematic? | Hai collider tĩnh không mô phỏng va chạm chủ động như cặp có Rigidbody động. |
| 6. **Cách chuyển động** | Dùng force/velocity/motor hay gán Transform/teleport? | Tắt code di chuyển trực tiếp để cô lập vấn đề. |
| 7. **Bước thời gian** | `fixedDeltaTime`, vận tốc, bề dày collider. | Tính `speed × fixedDeltaTime` để đánh giá nguy cơ. |
| 8. **CCD mode** | Chế độ phù hợp với vật thể nhanh và đối tượng đối diện? | So sánh Discrete với các chế độ Continuous trên cùng thí nghiệm. |
| 9. **Interpolation và render** | Vấn đề thuộc mô phỏng hay chỉ hình ảnh? | Tắt interpolation, xem log `OnCollisionEnter` và vị trí collider. |
| 10. **Build đích** | Cấu hình vật lý/hiệu năng có khác Editor? | Thử Player và Unity Profiler trên thiết bị thực tế. |

### Static, dynamic, kinematic và MeshCollider

**Static collider** là Collider không gắn Rigidbody đang dịch chuyển như vật thể động. Nếu cần di chuyển collider đó thường xuyên, hãy tổ chức Rigidbody/kinematic và đồng bộ vật lý phù hợp thay vì đổi Transform của static geometry liên tục. Trong 3D, `MeshCollider` **không convex** thường dùng cho môi trường tĩnh; collider dạng mesh trên Rigidbody động thường phải sử dụng thiết lập **Convex** phù hợp (và chịu giới hạn về hình dạng). Với vật di chuyển nhanh, ưu tiên collider nguyên thủy như box/sphere/capsule nếu thiết kế cho phép.

### Về Collision Matrix và trigger

Trong **Project Settings → Physics**, collision matrix quy định layer nào có thể tương tác. Nếu hai layer đã bị tắt tương tác, tăng số lần solver hay bật CCD cũng không giải quyết vấn đề. `OnTriggerEnter` cho phép nhận vùng kích hoạt mà không tạo phản ứng chặn đường như một collider không trigger; phải dùng đúng callback cho ý đồ gameplay.

## 10. Fixed Timestep, solver và chi phí hiệu năng

Giảm `Time.fixedDeltaTime` có thể làm các bước chuyển động ngắn hơn, giảm một số nguy cơ bỏ sót và tăng độ phân giải mô phỏng, nhưng **đồng thời tăng số lần xử lý vật lý**. Ví dụ giảm từ `0.02` xuống `0.01` giây làm số bước lý thuyết tăng từ khoảng 50 lên 100 mỗi giây thời gian game, kéo theo chi phí CPU/solver lớn hơn.

Ngoài timestep còn có các yếu tố:

- **Solver iterations:** có thể ảnh hưởng độ ổn định tiếp xúc/joint và xử lý xuyên lấn, nhưng không thay thế việc phát hiện va chạm giữa hai mẫu chuyển động.
- **Collider thickness:** tường quá mỏng so với vận tốc và kích thước vật thể khiến Discrete dễ gặp rủi ro; tăng chiều dày hợp lý có thể hữu ích.
- **Physics materials:** độ ma sát/độ nảy ảnh hưởng phản ứng **sau khi** phát hiện tiếp xúc; không bảo đảm giải quyết tunneling.
- **Number of CCD bodies:** càng nhiều Rigidbody cần CCD, chi phí vật lý có thể càng tăng; dùng cho vật thể có lý do rõ.
- **Collision geometry và layers:** collider phức tạp, nhiều cặp có thể tương tác hoặc kiểm tra nhiều cast không cần thiết đều làm tăng tải.

Đo bằng **Unity Profiler** và các công cụ physics profiling của phiên bản Unity đang dùng, đặc biệt trên **Player của thiết bị đích**. Nên tách thời gian physics simulation, script chạy `FixedUpdate`, render camera và garbage collector. Không quy toàn bộ hiện tượng giật hình cho physics nếu GPU hoặc logic C# đang chiếm phần lớn frame.

## 11. Bài thực hành đối chứng có số liệu

**Đề bài:** dùng scene `PhysicsCCDTest` ở mục 6 để khảo sát khi nào bóng nhanh xuyên tường và liệu interpolation có thay đổi kết quả va chạm không. Ghi kết quả theo cùng một cấu hình hình học, vị trí xuất phát và vận tốc.

**Dữ kiện cố định của bài thử:**

- `FastBall`: sphere scale (0.1, 0.1, 0.1), Rigidbody dynamic, `Use Gravity = false`.
- `Wall`: BoxCollider không trigger, scale (4, 3, 0.1), tâm tại (0, 0, 4).
- `launchSpeed = 50` đơn vị/giây; `fixedDeltaTime = 0.02` giây.
- Đạn ở (0, 0, 0), hướng local +Z của prefab tương ứng world +Z.
- Bóng và tường thuộc layer được cho phép va chạm. Không di chuyển tường bằng Transform trong lúc bắn.

Thử các cấu hình **độc lập** (thoát Play, đổi Inspector, Play lại):

| Lần thử | Collision Detection | Interpolation | Quan sát cần ghi |
| --- | --- | --- | --- |
| A | `Discrete` | `None` | Có `BALL_HIT` không? Bóng ở đâu ngay sau khi qua tường? |
| B | `ContinuousDynamic` | `None` | Khác biệt về phát hiện va chạm so với A. |
| C | `Discrete` | `Interpolate` | Hình ảnh có mượt hơn không? Callback hit có cải thiện không? |
| D | `ContinuousDynamic` | `Interpolate` | Tách lợi ích CCD và lợi ích hiển thị. |
| E (tùy chọn) | `ContinuousSpeculative` | `None` | Có hit và có hiện tượng tiếp xúc dự đoán dư không? |

Sau đó chọn cấu hình A, giữ vận tốc 50 nhưng tăng **độ dày Wall** hoặc giảm `fixedDeltaTime`; ghi nhận kết quả thay đổi và cân nhắc giá CPU. Nếu thử đối tượng **kinematic** hoặc va chạm với một Rigidbody động khác, đó là thí nghiệm mới: nêu rõ bạn đã thay body type và cặp collider, không cộng kết quả của các ca độc lập.

**Kết quả tự đối chiếu:**

1. Quãng đường lý thuyết mỗi bước của bóng ở cấu hình ban đầu là **1 đơn vị**, lớn hơn nhiều so với chiều dày tường 0,1 — có rủi ro tunneling với `Discrete`.
2. `ContinuousDynamic` có thể làm giảm nguy cơ bỏ sót va chạm so với `Discrete` đối với cặp vật thể thích hợp, nhưng không có bảo đảm tuyệt đối cho mọi cấu hình.
3. `Interpolate` làm mượt hình ảnh trong điều kiện phù hợp; nếu bật mà callback va chạm vẫn không xuất hiện, **CCD/thiết kế chuyển động** mới là phần cần điều tra.
4. Tăng chiều dày collider và giảm quãng đường giữa hai physics steps thường hữu ích, nhưng phải kiểm tra hiệu năng và cảm giác gameplay.
5. Dữ liệu từ một lần chạy đơn lẻ không đủ kết luận. Hãy thử nhiều lần, ghi rõ cặp collider, chế độ, layer, vị trí và hình học.

## 12. Câu hỏi tự kiểm tra

1. **Tunneling** khác hiện tượng mesh trông như xuyên tường do extrapolation ở điểm nào?
2. Bóng đi 40 đơn vị/giây với `fixedDeltaTime = 0.02`. Mỗi bước vật lý nó đi bao nhiêu đơn vị nếu vận tốc không đổi?
3. `Rigidbody.interpolation = Interpolate` có làm thay đổi trực tiếp thuật toán phát hiện CCD không?
4. Khi nào nên cân nhắc `ContinuousSpeculative` thay vì sweep-based CCD, và nhược điểm nào cần theo dõi?
5. Vì sao gọi `transform.Translate` trong `Update` với một Rigidbody động có thể làm công sức bật CCD trở nên vô ích?
6. Trong scene có Collider nhưng `Is Trigger = true`, callback nào thường được dùng và trigger có ngăn vật thể xuyên qua như tường đặc không?
7. Nếu camera giật mà log `OnCollisionEnter` vẫn đúng, bạn nên kiểm tra điều gì trước khi tăng solver iterations?
8. Vì sao không nên bật `ContinuousDynamic` cho tất cả Rigidbody trong game mobile?

**Đối chiếu ngắn:**

1. Tunneling là mô phỏng **bỏ sót tiếp xúc** giữa các bước; extrapolation có thể dự đoán hình ảnh vượt điểm tiếp xúc dù physics đã xử lý hit.
2. `40 × 0.02 = 0.8` đơn vị/bước.
3. **Không.** Interpolation là xử lý trình bày tư thế giữa các mẫu vật lý; CCD thuộc collision detection.
4. Với một số vật **kinematic** hoặc chuyển động góc cần dự đoán tiếp xúc; đánh đổi là có thể phát sinh **ghost contacts**.
5. Dịch Transform có thể là thao tác đặt vị trí/teleport không tương ứng với đường đi solver dự tính; cần motor dựa trên Rigidbody.
6. Thường là `OnTriggerEnter`/`OnTriggerStay`/`OnTriggerExit` khi điều kiện vật lý đáp ứng. Trigger không tự tạo phản lực chặn đường như collider đặc.
7. Kiểm tra **interpolation/extrapolation, camera update, mesh–collider offset và frame rate**, thay vì mặc định do solver.
8. CCD tăng chi phí tính toán; dùng theo vật thể thật sự có nguy cơ tunneling và đo hiệu năng trên thiết bị đích.

**Ghi nhớ:** để xử lý xuyên vật thể, cần phân biệt **va chạm bị bỏ sót trong mô phỏng** với **hình ảnh được nội suy/dự đoán giữa các bước**. Bắt đầu từ Collider, Layer, Rigidbody và cách di chuyển; sau đó chọn CCD thích hợp, xác minh bằng thí nghiệm và đo hiệu năng trên Player. Không có một chế độ CCD hoặc interpolation nào thay thế được thiết kế vật lý và kiểm thử theo ngữ cảnh gameplay.
