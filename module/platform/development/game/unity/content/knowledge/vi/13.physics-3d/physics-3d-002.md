# Phân biệt chuyển động dynamic, kinematic và đối tượng tĩnh trong Unity 3D

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển trò chơi bằng Unity thông qua scene, GameObject, prefab, C# và MonoBehaviour; đồng thời tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Chọn sai loại vật thể vật lý có thể khiến thùng hàng không rơi, cánh cửa bị lực đẩy lệch, nền nhà tốn chi phí mô phỏng hoặc va chạm không phát sự kiện như dự kiến.

Bài thuộc chương **Vật lý 3D**, tập trung vào ba vai trò:

- **Dynamic Rigidbody:** vật thể được hệ physics mô phỏng chuyển động từ lực, vận tốc, trọng lực và tiếp xúc.
- **Kinematic Rigidbody:** vật thể có Rigidbody nhưng chuyển động do mã hoặc animation điều khiển; lực và trọng lực không trực tiếp quyết định chuyển động của nó.
- **Static collider:** hình va chạm không thuộc một Rigidbody; thích hợp cho môi trường cố định.

Sau bài, bạn có thể nhận diện đúng cấu hình, chọn API di chuyển phù hợp, dự đoán tương tác va chạm/trigger, dựng ví dụ C# và kiểm thử trong Editor cũng như player build.

## 1. Ba loại vật thể không phải ba loại GameObject

Unity không có ba lớp C# riêng tên `DynamicGameObject`, `KinematicGameObject` và `StaticGameObject`. Cách phân loại phụ thuộc vào **Collider** và **Rigidbody** của hệ vật lý **3D**.

| Vai trò | Cấu hình cơ bản | Ai điều khiển chuyển động? | Ví dụ |
| --- | --- | --- | --- |
| **Dynamic** | Có `Rigidbody`, `isKinematic = false`; thường có `Collider` | Physics solver, lực, vận tốc, trọng lực, tiếp xúc | Thùng bị đẩy, bóng rơi, mảnh vỡ |
| **Kinematic** | Có `Rigidbody`, `isKinematic = true`; thường có `Collider` | Script/animation đặt chuyển động; physics tính tương tác với vật khác | Bệ di động, cửa tự động, cơ cấu nâng |
| **Static collider** | Có `Collider` nhưng **không gắn với Rigidbody nào** | Không nên dịch chuyển thường xuyên | Sàn, tường, vách đá, chướng ngại cố định |

**Điểm phân biệt:** một GameObject không có Rigidbody nhưng cũng không có Collider thì **không phải** “static collider”; nó chỉ là một GameObject chưa tham gia va chạm physics theo cách trên.

### Cấu trúc collider theo hierarchy

Trong Unity 3D, một Collider nằm trên GameObject con có thể được **gắn với Rigidbody ở GameObject cha**. Khi đó nó là một phần của **compound collider**, không phải static collider độc lập.

```text
CrateRoot                      [Rigidbody: dynamic]
├── BodyVisual                 [MeshRenderer]
├── BoxCollider_A              [BoxCollider]
└── BoxCollider_B              [BoxCollider]
```

Hai collider con thuộc body vật lý của `CrateRoot`. Kiểm tra `Collider.attachedRigidbody` để biết Collider đang gắn với Rigidbody nào; đừng chỉ kiểm tra `GetComponent<Rigidbody>()` trên chính GameObject chứa Collider.

Cũng cần phân biệt **Static checkbox/flags trong Inspector** (phục vụ những hệ như batching, occlusion hoặc navigation tùy cấu hình) với khái niệm **static collider trong physics**. Một collider được xem là static physics collider chủ yếu vì **không thuộc Rigidbody**, không phải chỉ vì bạn đánh dấu một cờ Static ở đầu Inspector.

## 2. Dynamic Rigidbody: để physics giải bài toán chuyển động

Với Rigidbody **không kinematic**, hệ physics sử dụng khối lượng, lực, gia tốc trọng trường, va chạm, vật liệu vật lý và ràng buộc để tính trạng thái qua các bước mô phỏng.

Trong Inspector của một thùng mẫu:

1. Tạo Cube tên `DynamicCrate`, giữ `BoxCollider`.
2. Thêm `Rigidbody`, tắt `Is Kinematic`.
3. Bật `Use Gravity` nếu muốn thùng rơi.
4. Đặt `Mass = 2` (đơn vị khối lượng theo quy ước vật lý của dự án), tránh giá trị không hợp lý.
5. Đặt thùng phía trên sàn có Collider và chạy Play Mode.

Khi thả từ trên cao, thùng rơi, va chạm nền và có thể tiếp tục trượt hoặc nảy tùy **Physics Material**, trạng thái solver và các yếu tố khác. Một MeshRenderer chỉ hiển thị hình ảnh; chính Collider và Rigidbody quyết định phần vật lý của thùng.

### Lực, xung lực và vận tốc

| Điều khiển dynamic | Khi thích hợp | Điều cần nhớ |
| --- | --- | --- |
| `Rigidbody.AddForce(force, ForceMode.Force)` | Đẩy liên tục, lực tác dụng qua nhiều physics steps | Hiệu ứng phụ thuộc mass và timestep |
| `AddForce(..., ForceMode.Impulse)` | Một cú đẩy/va đập tức thời | Độ đổi vận tốc phụ thuộc mass |
| `AddForce(..., ForceMode.Acceleration)` | Gia tốc do hệ gameplay quy định | Bỏ qua khối lượng khi tính hiệu ứng gia tốc |
| `AddForce(..., ForceMode.VelocityChange)` | Thay đổi vận tốc tức thời | Bỏ qua khối lượng |
| Vận tốc Rigidbody | Motor cần quy định vận tốc trực tiếp | Không nên ghi đè vô điều kiện mỗi bước nếu muốn lực bên ngoài phát huy tác dụng |

Ví dụ: thùng mass `2` nhận xung lực có độ lớn `4` theo một hướng. Theo mô hình đơn giản, thay đổi vận tốc do xung lực là:

\[
\Delta v = \frac{J}{m} = \frac{4}{2} = 2
\]

Đây là thay đổi vận tốc **do riêng xung lực**, không phải dự đoán chính xác vận tốc cuối sau mọi tiếp xúc, trọng lực hoặc ràng buộc.

### Script mẫu: nhận yêu cầu đẩy

Tạo `DynamicCrateImpulse.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class DynamicCrateImpulse : MonoBehaviour
{
    [SerializeField, Min(0f)] private float impulse = 4f;

    private Rigidbody body;
    private bool pushRequested;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    // Gọi từ UI Button, input adapter hoặc sự kiện gameplay.
    public void RequestPush()
    {
        pushRequested = true;
    }

    private void FixedUpdate()
    {
        if (!pushRequested) return;
        pushRequested = false;

        if (body == null || body.isKinematic) return;

        body.AddForce(
            transform.forward * impulse,
            ForceMode.Impulse);
    }
}
```

**Tại sao có `RequestPush`?** Input có thể đến từ `Update`, UI hoặc Input System callback, trong khi physics được mô phỏng theo các bước cố định. Ví dụ lưu yêu cầu, rồi thêm lực trong `FixedUpdate`. Cờ Boolean **gộp nhiều lần gọi trước cùng một physics step thành một cú đẩy**; nếu game cần đếm từng cú đánh, hãy dùng bộ đếm/hàng đợi có quy tắc riêng.

Đừng thường xuyên sửa `transform.position` của một Rigidbody dynamic chỉ để “ép” nó đi qua va chạm: thao tác đó có thể tạo kết quả không ổn định với solver. Nếu thật sự muốn **teleport**, dùng cơ chế đặt vị trí/rotation của Rigidbody phù hợp và xử lý trạng thái va chạm, vận tốc sau teleport theo thiết kế.

## 3. Kinematic Rigidbody: physics biết đến vật, nhưng không tự quyết định đường đi

Kinematic Rigidbody có `isKinematic = true`. Nó không bị trọng lực và `AddForce` điều khiển chuyển động như dynamic body. Bạn định nghĩa vị trí/rotation theo một lộ trình hoặc animation. Các vật thể dynamic khác vẫn có thể va chạm với kinematic body; kinematic body có thể **đẩy hoặc chặn** dynamic body tùy chuyển động và tiếp xúc, nhưng không tự bị lực phản hồi làm lệch đường đi như dynamic body.

Ví dụ phù hợp: **bệ nâng đang chạy theo lộ trình**. Nếu để dynamic, bệ có thể rơi hoặc bị thùng hàng đẩy lệch; nếu để static collider nhưng dịch chuyển liên tục, nó không phù hợp với vai trò “môi trường cố định”.

### Script mẫu: bệ di chuyển qua lại

Tạo `KinematicPlatform.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class KinematicPlatform : MonoBehaviour
{
    [SerializeField] private Vector3 localTravel =
        new Vector3(0f, 0f, 4f);

    [SerializeField, Min(0f)] private float speed = 2f;

    private Rigidbody body;
    private Vector3 start;
    private Vector3 end;
    private bool towardsEnd = true;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        body.isKinematic = true;

        start = body.position;
        end = start + transform.TransformDirection(localTravel);
    }

    private void FixedUpdate()
    {
        if (speed <= 0f) return;

        Vector3 destination = towardsEnd ? end : start;
        Vector3 next = Vector3.MoveTowards(
            body.position,
            destination,
            speed * Time.fixedDeltaTime);

        body.MovePosition(next);

        if ((next - destination).sqrMagnitude <= 0.0001f)
            towardsEnd = !towardsEnd;
    }
}
```

**Điều kiện của ví dụ:** bệ có Collider 3D phù hợp, không bị parent đang di chuyển/biến đổi hệ tọa độ ngoài ý muốn, và tọa độ đầu/cuối được xác định khi `Awake`. `TransformDirection` chuyển độ dời local thành hướng world dựa trên rotation; scale không làm thay đổi hướng theo cách này. Muốn khoảng chạy phụ thuộc scale, phải định nghĩa rõ cách áp dụng scale thay vì mặc định.

`Rigidbody.MovePosition` được dùng trong `FixedUpdate` để di chuyển có chủ đích theo physics timestep. Với kinematic Rigidbody, đây là lựa chọn thông dụng để hỗ trợ tương tác contact và interpolation phù hợp. **Không mặc định bệ sẽ tự mang một nhân vật đi theo**: cách mang player phụ thuộc loại controller, ma sát, vận tốc bệ và logic platform attachment. Một `CharacterController` không phải Rigidbody dynamic thông thường.

### Khi nào animation điều khiển kinematic?

Một cánh cửa có thể được điều khiển qua Animator, một bộ điều khiển thời gian hoặc một hệ thống điều khiển motor. Nếu animation trực tiếp đặt Transform, cần cân nhắc bước cập nhật, cách đồng bộ Collider và physics, đặc biệt khi cửa có khả năng đẩy dynamic body. Không phối hợp **hai hệ cùng điều khiển vị trí** (ví dụ Animator ghi Transform và script gọi `MovePosition`) mà không quy định rõ hệ nào là chủ sở hữu chuyển động.

## 4. Static collider: dùng cho môi trường thực sự cố định

Một **static collider** thường là Collider trên GameObject **không thuộc Rigidbody**. Physics có thể dùng nó làm bề mặt va chạm để các dynamic bodies rơi xuống, tựa lên hoặc bị chặn lại.

Thiết lập sàn:

1. Tạo Cube hoặc Plane tên `Floor`.
2. Thêm/giữ Collider 3D tương ứng, như `BoxCollider` hoặc `MeshCollider` nếu phù hợp.
3. **Không** thêm `Rigidbody` lên sàn, và kiểm tra sàn không nằm trong hierarchy chịu Rigidbody của parent.
4. Đặt `Floor` tại Y=0 và một dynamic cube phía trên; chạy Play Mode.

Static collider không cần `Use Gravity`, mass hoặc một Rigidbody. **Không cần thêm Rigidbody rồi bật Is Kinematic chỉ để tạo tường cố định**: như vậy tường được phân loại là kinematic, không phải static collider.

### Vì sao không nên di chuyển static collider liên tục?

Physics engine được tối ưu cho môi trường tĩnh ít thay đổi. Dời collider tĩnh bằng Transform liên tục có thể khiến các cấu trúc kiểm tra va chạm phải cập nhật và tạo chi phí không cần thiết; một vật tĩnh bị “teleport” cũng không cung cấp chuyển động kinematic liên tục như một bệ được thiết kế đúng.

Quy tắc:

- **Sàn, tường, đá, địa hình cố định:** static collider.
- **Cửa trượt, thang máy, bệ chuyển động:** kinematic Rigidbody.
- **Thùng rơi, quả bóng nảy, vật bị nổ đẩy:** dynamic Rigidbody.

Có thể thay đổi vị trí môi trường trong công cụ dựng scene, lúc load hoặc trong một lần thiết lập level có chủ đích. Cảnh báo ở đây là tránh **vận hành static collider như vật di chuyển mỗi physics frame**.

## 5. Va chạm giữa dynamic, kinematic và static

Hai Collider có thể **tiếp xúc hình học** nhưng không nhất thiết gây cùng một phản ứng hoặc callback. Về bản chất, solver tính chuyển động dynamic; kinematic/static không tự thay đổi chuyển động vì lực tiếp xúc theo cùng cơ chế.

| Cặp có Collider không trigger | Phản ứng vật lý điển hình | Lưu ý |
| --- | --- | --- |
| Dynamic ↔ Static | Dynamic bị chặn, trượt hoặc nảy; static giữ nguyên | Thùng chạm sàn |
| Dynamic ↔ Kinematic | Dynamic phản ứng với kinematic; kinematic vẫn theo lộ trình | Bệ đẩy thùng |
| Dynamic ↔ Dynamic | Hai body có thể đổi vận tốc do tiếp xúc | Hai thùng va nhau |
| Kinematic ↔ Static | Hai phía không được solver tự giải phóng bằng chuyển động dynamic | Cần code tránh xuyên/đặt lại vị trí |
| Kinematic ↔ Kinematic | Không có phản ứng dynamic tự động giữa hai vật | Cần quy tắc đường đi và kiểm tra riêng |
| Static ↔ Static | Không có chuyển động do solver | Đặt sẵn địa hình |

Bảng trên giả định **cặp layer được phép va chạm**, các Collider enabled, các GameObject active, physics settings thích hợp, và không xét những tính năng/ngoại lệ riêng theo phiên bản. Một đối tượng có Rigidbody nhưng không có Collider cũng không tự tạo contact Collider như các cặp trong bảng.

### Trigger khác contact bình thường

Khi bật `Collider.isTrigger`, Collider được dùng để **phát hiện đi vào/ra vùng** thay vì cản vật như collider không trigger. Một trigger zone thường dùng cho checkpoint, vùng nhặt đồ, mở cửa hoặc phạm vi phát âm thanh.

- `OnCollisionEnter/Stay/Exit` dùng cho **contact không trigger** trong các điều kiện thông báo va chạm phù hợp.
- `OnTriggerEnter/Stay/Exit` dùng cho **trigger overlap** khi cấu hình vật lý đáp ứng điều kiện thông báo trigger.
- Trong cấu hình 3D thông dụng, **collision callbacks yêu cầu ít nhất một bên có Rigidbody không kinematic**, còn **trigger callbacks cần ít nhất một bên thuộc Rigidbody**, có thể là kinematic. Không giả định hai static colliders chồng nhau sẽ tự phát sự kiện.
- Layer Collision Matrix và các thuộc tính như `isTrigger` ảnh hưởng lớn tới kết quả; kiểm tra chúng trước khi kết luận code callback sai.

Ví dụ nhận trigger:

```csharp
using UnityEngine;

public sealed class CheckpointTrigger : MonoBehaviour
{
    private void OnTriggerEnter(Collider other)
    {
        Rigidbody movingBody = other.attachedRigidbody;

        if (movingBody != null)
            Debug.Log("Checkpoint entered by " +
                      movingBody.name, this);
    }
}
```

Gắn script trên GameObject mang `BoxCollider` được đánh dấu **Is Trigger**. Cho một dynamic Rigidbody có Collider đi vào vùng để kiểm tra. Ví dụ chỉ log khi Collider phía đi vào **thuộc Rigidbody**; nếu người chơi dùng `CharacterController` không có Rigidbody, điều kiện này không log dù trigger callback có thể xảy ra theo cấu hình được hỗ trợ. Với gameplay thực, định danh player bằng component/tag/layer phù hợp thay vì chỉ nhìn `attachedRigidbody`.

Ví dụ callback contact:

```csharp
using UnityEngine;

public sealed class ImpactReporter : MonoBehaviour
{
    private void OnCollisionEnter(Collision collision)
    {
        Debug.Log(
            "Contact with " + collision.gameObject.name +
            ", relative speed = " +
            collision.relativeVelocity.magnitude,
            this);
    }
}
```

Gắn `ImpactReporter` lên thùng dynamic và cho thùng rơi xuống sàn. `relativeVelocity` là vận tốc tương đối của cặp tiếp xúc tại sự kiện, hữu ích để đánh giá cú chạm, **không phải lực va chạm** và không trực tiếp là damage. Muốn tính sát thương cần thêm quy tắc riêng, giới hạn và thử nghiệm.

## 6. Chọn cách chuyển động và timestep phù hợp

Mỗi cách điều khiển phải thống nhất với **quyền sở hữu chuyển động**.

| Nhu cầu | Cách triển khai ưu tiên | Tránh nhầm lẫn |
| --- | --- | --- |
| Thùng chịu trọng lực/va chạm | Dynamic Rigidbody; `AddForce` hoặc cơ chế động lực học phù hợp | Ghi Transform mỗi `Update` để giả lập lực |
| Bệ chạy tuyến cố định | Kinematic Rigidbody; `MovePosition` trong `FixedUpdate` | Biến static collider thành vật di chuyển liên tục |
| Tường cố định | Collider không gắn Rigidbody | Thêm Rigidbody chỉ vì muốn có va chạm |
| Teleport/respawn một Rigidbody | Thao tác đặt pose theo cơ chế physics phù hợp, xử lý state liên quan | Dùng tốc độ rất lớn để “bay” tới đích trong một frame |
| Nhân vật có `CharacterController` | Dùng `CharacterController.Move` với mô hình va chạm riêng | Tưởng CharacterController có mọi hành vi của dynamic Rigidbody |

### Tại sao `FixedUpdate`?

Physics mô phỏng theo bước thời gian cố định, thường cấu hình trong `Project Settings > Time`. Ví dụ nếu `fixedDeltaTime = 0.02` giây thì mỗi bước tương ứng **50 Hz** mô phỏng trong điều kiện bình thường. Một frame render có thể có 0, 1 hoặc nhiều bước vật lý; không nên kỳ vọng `FixedUpdate` chạy một lần cho mỗi `Update`.

- Đọc input và UI thường ở `Update` hoặc callback của Input System.
- **Lưu trạng thái/lệnh input**, rồi sử dụng trong bước physics nếu điều khiển dynamic/kinematic Rigidbody.
- Với bệ, quãng di chuyển mỗi bước là `speed * Time.fixedDeltaTime`.
- Tránh nhân hai lần `deltaTime` nếu phương thức đã nhận quãng đường hoặc vận tốc đúng đơn vị.

**Ví dụ:** bệ có speed `2 unit/giây`, bước physics `0.02 giây`, nên bước di chuyển tối đa `0.04 unit`. Nếu viết `MovePosition(position + direction * 2f)` trong mỗi `FixedUpdate`, bạn đã biến `2 unit/giây` thành `2 unit/bước`.

### Interpolation và Continuous Collision Detection

- **Interpolation/Extrapolation** trên Rigidbody có thể cải thiện cảm giác hình ảnh mượt giữa các bước physics; nó không thay đổi đúng sai của logic lệnh đầu vào.
- **Collision Detection** kiểu Discrete có thể bỏ lỡ va chạm của vật thể nhỏ và rất nhanh giữa các bước (tunneling). Các chế độ Continuous/Speculative, khi phù hợp với loại Rigidbody và phiên bản Unity, có thể cải thiện phát hiện nhưng **không bảo đảm tuyệt đối**, đồng thời có chi phí.
- Không bật cấu hình tốn kém nhất cho mọi Rigidbody; thử theo tốc độ, kích thước Collider và thiết bị đích.
- Đặc tính kinematic/static và lựa chọn CCD có tương tác riêng; kiểm tra tài liệu đúng phiên bản Unity khi cần cấu hình chuyên sâu.

## 7. Bố trí một scene thử nghiệm ba vai trò

Tạo scene `PhysicsRolesLab` với các GameObject:

```text
PhysicsRolesLab
├── Floor                 [BoxCollider; không có Rigidbody]
├── DynamicCrate          [BoxCollider; Rigidbody isKinematic=false]
├── MovingPlatform        [BoxCollider; Rigidbody isKinematic=true]
├── TriggerCheckpoint     [BoxCollider IsTrigger; CheckpointTrigger]
├── Main Camera
└── Directional Light
```

### Cấu hình gợi ý

| Object | Vị trí / kích thước giả định | Component/cấu hình |
| --- | --- | --- |
| `Floor` | Position (0,-0.5,0), Scale (12,1,12) | BoxCollider, **không Rigidbody** |
| `DynamicCrate` | Position (0,3,0), Scale (1,1,1) | BoxCollider, Rigidbody mass 2, gravity on, kinematic off |
| `MovingPlatform` | Position (-3,1,0), Scale (2,0.3,2) | BoxCollider, Rigidbody kinematic on, `KinematicPlatform` |
| `TriggerCheckpoint` | Position (3,1,0), Scale (2,2,2) | BoxCollider IsTrigger, `CheckpointTrigger` |

Gắn `DynamicCrateImpulse` và `ImpactReporter` vào thùng. Với `MovingPlatform` đặt `localTravel=(0,0,4)`, `speed=2`. Đặt Camera sao cho quan sát được thùng và bệ. Nếu muốn kích hoạt `RequestPush`, thêm UI Button hoặc một input adapter; **script không tự phát cú đẩy** khi vào Play Mode.

Cách chạy:

1. **Play:** thùng chịu gravity và rơi xuống Floor. Kiểm tra `ImpactReporter` có log contact.
2. Gọi `RequestPush()` một lần và quan sát thùng nhận xung lực theo `transform.forward`.
3. Quan sát MovingPlatform đi qua lại; bệ không rơi dù có Collider và gravity setting không trực tiếp điều khiển nó.
4. Di chuyển thùng vào checkpoint bằng force hoặc bố trí lại scene trước khi Play; kiểm tra trigger log.
5. Thử tắt `Is Kinematic` của platform để thấy khác biệt; khôi phục cấu hình sau bài test.
6. Trong Edit Mode, tạo một bản sao thùng rồi **Remove Component > Rigidbody** trên bản sao: nếu Collider của nó không thuộc Rigidbody ở parent, nó trở thành static collider và không còn được gravity mô phỏng.

**Tách phép thử độc lập:** khi so sánh kinematic/dynamic, không dùng đồng thời các kết quả của nhiều chế độ làm một phép đo. Mỗi lần đổi cấu hình, reset vị trí/vận tốc và chạy lại điều kiện tương đương.

## 8. Chuyển chế độ lúc runtime: thay đổi vai trò phải có chủ đích

Một số game dùng **ragdoll**: nhân vật được animation dẫn dắt, rồi khi bị hạ gục chuyển sang physics simulation. Hoặc một vật trang trí ban đầu cố định, sau khi bị phá vỡ trở thành mảnh vỡ dynamic.

**Không nên chỉ bật/tắt `isKinematic` rồi hy vọng mọi thứ tự đúng.** Trước/sau chuyển chế độ, cần xét:

- Ai sở hữu pose của vật thể: Animator, script hay physics solver?
- Có cần giữ/khôi phục vận tốc hiện tại để chuyển mượt?
- Có cần bật lại gravity, giới hạn rotation, collision detection và loại Collider?
- Collider thuộc body nào, có đang chồng lấn môi trường không?
- Các component khác đang đọc `Rigidbody`, `Transform`, state animation như thế nào?
- Khi chuyển về kinematic, có dừng việc cộng force/đặt velocity không?

Mô hình trạng thái nên rõ ràng:

```mermaid
flowchart LR
    A["Animation/Script owns pose"] -->|Enable physics| B["Dynamic Rigidbody"]
    B -->|Freeze/return to scripted pose| A
    A --> C["Kinematic: follow prescribed motion"]
    B --> D["Contact + forces + gravity"]
```

**Một GameObject có Rigidbody kinematic không trở thành static collider chỉ bằng việc đứng yên.** Muốn thay đổi cấu trúc vật lý từ body sang static collider thật sự là một quyết định cấu trúc/ownership khác, không phải chỉ đặt speed bằng 0.

## 9. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân hay gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| Thùng không rơi | `isKinematic=true`, gravity off, constraints hoặc đang ngủ/trạng thái đặc biệt | Xem Rigidbody và cấu hình gravity/constraints |
| Cửa bị đẩy lệch | Đặt cửa là dynamic dù cần chuyển động theo tuyến | Dùng kinematic và movement controller |
| Bệ xuyên tường | Kinematic không tự bị solver đẩy bật lại như dynamic | Giới hạn đường đi; cast/check contact nếu cần |
| Dynamic xuyên collider khi chạy nhanh | Discrete CCD/timestep/kích thước collider không phù hợp | Điều chỉnh collision detection, speed, timestep; đo lại |
| Không thấy `OnCollisionEnter` | Cặp collider là static/kinematic không có body dynamic; một bên là trigger; layer bị lọc | Kiểm tra cấu hình contact và Rigidbody |
| Không thấy `OnTriggerEnter` | Thiếu Rigidbody trên cả hai phía, Collider không bật trigger, layer/enable sai | Xem điều kiện trigger, các layer và physics matrix |
| Tường “static” di chuyển mỗi frame làm nặng scene | Dùng Transform thay đổi static collider liên tục | Chuyển thành kinematic Rigidbody nếu thật sự chuyển động |
| Bấm đẩy nhưng thùng không đi | Phương thức chưa được gọi, Rigidbody kinematic, constraints khóa hướng | Ghi nhận request và kiểm tra `FixedUpdate`/body mode |
| Platform giật dù speed đúng | Physics/render timestep không đồng bộ; thiếu interpolation | Xem Rigidbody interpolation và nơi update |
| Rigidbody bị rung vì code | Animator/Transform và physics cùng ghi pose | Xác định đúng một chủ thể điều khiển |
| Thùng contact nhưng không phát âm thanh | Chưa gắn AudioSource/AudioClip hoặc script chưa xử lý | Liên kết sự kiện va chạm với hệ âm thanh, giới hạn số lần phát |
| Layer va chạm không như mong muốn | Layer Collision Matrix bị cấu hình sai | Xem `Project Settings > Physics` |
| Object con có Collider “không Rigidbody” nhưng vẫn di chuyển theo physics | Collider thuộc Rigidbody của parent | Kiểm tra `attachedRigidbody` |
| FPS giảm khi nhiều vật rơi | Quá nhiều dynamic bodies/contact, collider phức tạp, logging dày | Profile physics step, sleeping, collider, bộ nhớ |

**Trình tự debug hiệu quả:** xác định Collider/attachedRigidbody → kiểm tra `isTrigger` và layer matrix → phân loại dynamic/kinematic/static → xác định code điều khiển pose → kiểm tra physics timestep và solver → quan sát log, Gizmos, Profiler.

## 10. Hiệu năng: chọn body mode theo nhu cầu, không theo thói quen

Trong một scene lớn của **GAME_UNITY**, body mode ảnh hưởng đến CPU và độ ổn định:

- Dynamic bodies tham gia giải lực, tiếp xúc và có thể tạo nhiều tương tác; những vật không cần chuyển động có thể dùng static collider.
- Kinematic bodies không nhận chuyển động động lực học kiểu dynamic, nhưng **vẫn có chi phí** khi dịch chuyển và kiểm tra contact/trigger.
- Static colliders phù hợp với level geometry cố định; một số collider dạng mesh cần thiết kế cẩn thận và lưu ý chi phí/tính tương thích với loại Rigidbody.
- Ưu tiên Collider nguyên thủy (`BoxCollider`, `SphereCollider`, `CapsuleCollider`) khi hình dạng cho phép; `MeshCollider` có ràng buộc và chi phí riêng, đặc biệt với dynamic bodies.
- Nhiều cặp collider chồng lên nhau, vật dao động liên tục và các callback log mỗi frame có thể gây spike; tận dụng sleep/culling và giới hạn sự kiện theo gameplay.
- Đừng coi số Rigidbody là chỉ số duy nhất. Renderers, audio sources, gameplay scripts, animator, asset loading và GC cũng ảnh hưởng frame time.

Dùng **Unity Profiler** đo physics simulation, script time, allocations và memory trên cấu hình mục tiêu. Với bản Development Build, log/profiler có overhead; đối chiếu thêm bản build gần cấu hình phát hành. Thay đổi body mode vì hiệu năng cần có kiểm thử hành vi để tránh tối ưu sai tương tác va chạm.

## 11. Bài tập thực hành và tự đối chiếu

**Bài toán:** thiết kế một scene gồm **Floor** cố định, **MovingPlatform** chạy từ A đến B và một **Crate** khối lượng 2 có thể rơi hoặc bị đẩy. Giả sử physics timestep `0.02 giây`; platform chuyển động đều `2 unit/giây`; thùng nhận một xung lực `4 N·s` theo phương ngang khi người chơi tương tác. Bỏ qua contact, gravity và damping trong **phần tính tay riêng cho xung lực**.

### Yêu cầu

1. Chọn cách cấu hình Rigidbody/Collider cho cả ba object và giải thích vì sao.
2. Tính quãng đường tối đa của bệ trong một bước physics.
3. Tính độ đổi vận tốc của thùng do riêng xung lực, khi mass = 2.
4. Tạo `DynamicCrateImpulse` và `KinematicPlatform` trong scene; xác minh hướng chuyển động.
5. Thêm trigger checkpoint. Dự đoán điều kiện cần để callback `OnTriggerEnter` xảy ra.
6. Thử đổi `MovingPlatform` sang dynamic và giải thích hiện tượng khi bật gravity.
7. Thử di chuyển một static collider bằng Transform liên tục và nêu lý do không chọn thiết kế đó cho bệ.
8. Kiểm tra trên player build: độ ổn định va chạm, FPS, số physics steps và mức dùng CPU.

### Tự đối chiếu

**Câu 1. Phân loại đúng là gì?**

`Floor` là **static collider** (Collider, không Rigidbody). `MovingPlatform` là **kinematic Rigidbody** (Collider + Rigidbody với `isKinematic=true`). `Crate` là **dynamic Rigidbody** (Collider + Rigidbody với `isKinematic=false`).

**Câu 2. Bệ đi bao xa mỗi physics step?**

\[
\Delta s = v \cdot \Delta t = 2 \times 0.02 = 0.04\text{ unit}
\]

Đây là bước tối đa ở đoạn đường thẳng theo ví dụ; tại điểm đổi chiều có thể nhỏ hơn do `MoveTowards` chặn vượt đích.

**Câu 3. Xung lực làm vận tốc thùng đổi bao nhiêu?**

\[
\Delta v = J / m = 4 / 2 = 2\text{ unit/giây}
\]

Kết quả chỉ xét xung lực và khối lượng trong mô hình đơn giản, **không tính** tác động của nền, lực cản hay va chạm cùng lúc.

**Câu 4. Vì sao không dùng static collider cho bệ di chuyển?**

Vì nó thay đổi pose liên tục; static collider dành cho môi trường hầu như cố định. Kinematic body diễn tả chuyển động theo lộ trình và tương tác với dynamic body phù hợp hơn.

**Câu 5. Kinematic bệ có tự bật ngược khi chạm tường như thùng dynamic không?**

Không. Script đang quyết định đích tới và `MovePosition`; solver không tự thay đổi lộ trình của nó như một dynamic body. Cần giới hạn/cast/kiểm tra va chạm nếu muốn bệ dừng khi gặp tường.

**Câu 6. Collider con không có Rigidbody riêng luôn là static collider?**

Không. Nếu thuộc hierarchy của một Rigidbody cha, nó là collider của body đó; xem `attachedRigidbody`.

**Câu 7. Trigger có giống collision contact không?**

Không. Trigger nhận biết overlap theo điều kiện physics và không tạo phản ứng chắn vật thông thường. Collision contact và trigger có callback, layer và yêu cầu cấu hình khác nhau.

## 12. Ghi nhớ

- **Dynamic:** physics giải chuyển động từ lực/trọng lực/tiếp xúc; thường dùng `Rigidbody.AddForce` và xử lý trong physics timestep.
- **Kinematic:** mã hoặc animation chọn pose; thường dùng `Rigidbody.MovePosition` cho bệ/cửa chuyển động có chủ đích.
- **Static collider:** Collider không thuộc Rigidbody, dùng cho môi trường cố định; không biến nó thành đối tượng di chuyển thường xuyên.
- **Collision không đồng nghĩa trigger:** kiểm tra `isTrigger`, `attachedRigidbody`, body mode và layer matrix.
- **Thiết kế đúng rồi mới tối ưu:** chạy thử prefab/scene thực tế, đo physics và frame time trên thiết bị đích thay vì chỉ dựa vào hình thức GameObject trong Hierarchy.

Câu hỏi quyết định khi đặt một vật thể vào scene là: **“Ai chịu trách nhiệm quyết định vị trí tiếp theo của nó: physics solver, script/animation, hay không ai vì nó phải đứng yên?”** Trả lời đúng câu hỏi đó giúp bạn chọn **dynamic**, **kinematic** hoặc **static collider** nhất quán trong dự án **GAME_UNITY**.
