# Phân biệt collision, trigger và điều kiện phát sinh callback

Trong Unity, hai vật thể 3D có thể **va chạm và phản ứng vật lý** hoặc chỉ **đi xuyên qua nhau nhưng phát hiện vùng chồng lấn**. Trường hợp đầu thường dùng *collision*; trường hợp sau thường dùng *trigger*. Chọn sai loại Collider, thiếu Rigidbody hoặc thiết lập Layer không đúng có thể làm `OnCollisionEnter` và `OnTriggerEnter` không chạy, dù hai mô hình trông như đang chạm nhau trong Game view.

Bài thuộc chương **Vật lý 3D** của **GAME_UNITY**, phục vụ việc xây dựng trò chơi Unity với GameObject, Prefab, C#/MonoBehaviour và hệ vật lý, đồng thời phối hợp hình ảnh, âm thanh và kiểm thử hiệu năng trên thiết bị đích. Nội dung đi vào **điều kiện thật sự để Unity sinh callback**, cách chọn collision/trigger và quy trình kiểm chứng bằng một Scene nhỏ. Ví dụ dùng **Physics 3D** (`Rigidbody`, `Collider`), không phải Physics 2D.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **va chạm có tiếp xúc vật lý** với **vùng phát hiện trigger**.
- Xác định vai trò của `Collider`, `isTrigger`, `Rigidbody` động, `Rigidbody` kinematic và Collider tĩnh.
- Dự đoán khi nào `OnCollisionEnter/Stay/Exit` hoặc `OnTriggerEnter/Stay/Exit` có thể được gọi.
- Hiểu tác động của Layer Collision Matrix, trạng thái bật/tắt, chuyển động và nhịp cập nhật vật lý.
- Viết và đọc đúng chữ ký callback, khai thác dữ liệu `Collision` hoặc `Collider` theo nhu cầu.
- Thử nghiệm có kiểm soát các trường hợp **có callback / không có callback** và chẩn đoán nguyên nhân.
- Áp dụng trigger cho checkpoint, vùng nhặt đồ, cửa tự động; áp dụng collision cho đạn vật lý, vật cản và phản ứng khi tiếp xúc.

## 2. Collision và trigger khác nhau ở điểm nào?

| Tiêu chí | Collision | Trigger |
| --- | --- | --- |
| Mục đích chính | Nhận biết **tiếp xúc giữa các Collider không phải trigger**, thường kèm phản ứng vật lý. | Nhận biết một Collider **đi vào / ở trong / đi ra** vùng Collider được bật `isTrigger`. |
| Phản ứng chặn xuyên qua | Bộ giải vật lý có thể tạo lực/đáp ứng tiếp xúc đối với Rigidbody thích hợp. | Trigger **không tự chặn hoặc đẩy** vật đi xuyên qua vùng của nó. |
| Callback điển hình | `OnCollisionEnter`, `OnCollisionStay`, `OnCollisionExit`. | `OnTriggerEnter`, `OnTriggerStay`, `OnTriggerExit`. |
| Dữ liệu callback | `Collision`: thông tin đối tượng va chạm, vận tốc tương đối và các contact point khi có. | `Collider`: Collider phía bên kia; không cung cấp trực tiếp tập contact point như `Collision`. |
| Ví dụ gameplay | Bóng rơi chạm sàn, xe va tường, đạn vật lý va mục tiêu. | Vùng checkpoint, khu vực gây sát thương, vùng nhặt vật phẩm. |

**Lưu ý:** Collider không bật `isTrigger` không phải lúc nào cũng tạo **phản ứng dịch chuyển rõ ràng**. Vật thể kinematic hay Collider tĩnh có cách tương tác khác Rigidbody động; callback còn phụ thuộc điều kiện của các cặp Collider. Ngược lại, bật `isTrigger` không tự bảo đảm nhận callback nếu thiếu Rigidbody hoặc cấu hình Layer chặn tương tác.

```mermaid
flowchart LR
    A["Hai Collider 3D được phép tương tác"]
    A --> B{"Có Collider isTrigger?"}
    B -->|"Không"| C["Đường tiếp xúc Collision"]
    B -->|"Có"| D["Đường phát hiện Trigger"]
    C --> E["Cần ít nhất một Rigidbody động<br/>để phát collision callback thông thường"]
    D --> F["Cần ít nhất một Rigidbody<br/>động hoặc kinematic"]
    E --> G["OnCollisionEnter / Stay / Exit"]
    F --> H["OnTriggerEnter / Stay / Exit"]
```

Sơ đồ là quy tắc **thực hành cơ bản** cho bộ Physics 3D mặc định. Các cặp còn phải thỏa điều kiện va chạm được bật trong Physics Settings, Collider hợp lệ, và hệ mô phỏng phải phát hiện sự tiếp xúc/chồng lấn.

## 3. Ba thành phần quan trọng: Collider, Rigidbody, isTrigger

### 3.1. Collider mô tả hình va chạm

`BoxCollider`, `SphereCollider`, `CapsuleCollider` và `MeshCollider` là các Collider 3D phổ biến. Collider xác định hình học mà hệ vật lý dùng để kiểm tra tiếp xúc hoặc chồng lấn; **MeshRenderer không thay thế Collider**.

Một Cube có MeshRenderer nhưng đã xóa BoxCollider có thể **nhìn thấy trên màn hình mà không tham gia** vào hệ va chạm 3D. Ngược lại, một GameObject tắt MeshRenderer vẫn có thể có Collider đang hoạt động.

### 3.2. Rigidbody phân biệt tĩnh, động, kinematic

| Thiết lập GameObject | Loại thông dụng | Đặc điểm |
| --- | --- | --- |
| Có Collider, **không có Rigidbody** ở đối tượng hoặc cấp cha liên quan | **Static Collider** | Vật cản thường đứng yên; nên hạn chế di chuyển thường xuyên bằng Transform vì hệ Physics cần cập nhật cấu trúc không gian. |
| Có Collider và Rigidbody với `isKinematic = false` | **Dynamic Rigidbody** | Chịu mô phỏng lực, trọng lực và phản ứng tiếp xúc. |
| Có Collider và Rigidbody với `isKinematic = true` | **Kinematic Rigidbody** | Được điều khiển bằng mã/animation; không phản ứng với lực và trọng lực theo cách Rigidbody động, nhưng vẫn có thể tác động đến vật thể động và tham gia trigger. |

Rigidbody có thể nằm trên **GameObject cha**, còn các Collider nằm trên những GameObject con. Khi đó chúng có thể tạo một **compound collider** thuộc cùng Rigidbody. Vì vậy, khi debug đừng chỉ tìm Rigidbody ngay trên đúng GameObject chứa BoxCollider.

### 3.3. `Collider.isTrigger`

`isTrigger = false` là Collider dùng cho đường **collision** thông thường; `isTrigger = true` chuyển Collider đó sang vai trò **trigger**. Thay đổi này không tự thêm Rigidbody.

Ví dụ vùng checkpoint:

```csharp
// Chỉ là phần thiết lập, giả định triggerCollider đã được gán.
triggerCollider.isTrigger = true;
```

Khi một nhân vật có Rigidbody đi vào vùng, trigger có thể gửi callback theo điều kiện vật lý. Nếu cả hai chỉ là **Static Collider**, chỉ bật `isTrigger` ở một phía **chưa đủ**.

## 4. Ma trận điều kiện phát sinh callback

Giả sử **hai Collider đều enabled**, GameObject đang active, Layer cho phép tương tác, không có quy tắc bỏ qua va chạm và chúng thực sự bắt đầu chạm/chồng lấn trong mô phỏng.

| Cặp vật thể | Không bên nào là trigger | Một bên là trigger |
| --- | --- | --- |
| **Static + Static** (không Rigidbody) | Không nhận collision callback vật lý thông thường. | Thông thường **không nhận trigger callback**: thiếu Rigidbody. |
| **Dynamic + Static** | Có thể nhận `OnCollision...` khi tiếp xúc. | Có thể nhận `OnTrigger...` khi chồng lấn. |
| **Dynamic + Dynamic** | Có thể nhận `OnCollision...`. | Có thể nhận `OnTrigger...`. |
| **Dynamic + Kinematic** | Có thể nhận `OnCollision...`; Rigidbody động đáp ứng vật lý. | Có thể nhận `OnTrigger...`. |
| **Kinematic + Static** | Theo quy tắc callback collision thông thường, **không có Rigidbody động** nên đừng kỳ vọng `OnCollision...`. | Có thể nhận `OnTrigger...`. |
| **Kinematic + Kinematic** | Không có Rigidbody động; đừng dựa vào callback collision mặc định. | Có thể nhận `OnTrigger...`. |

Trong các phiên bản Unity hoặc cấu hình Physics có **contact pair reporting** nâng cao, cần kiểm chứng thiết lập của dự án nếu muốn nhận báo cáo va chạm của những cặp kinematic/static đặc biệt. Với mục tiêu học và phần lớn gameplay cơ bản, hãy nhớ:

> **Collision callback:** thường yêu cầu **ít nhất một Rigidbody động (không kinematic)**. **Trigger callback:** yêu cầu **ít nhất một Rigidbody**, có thể **kinematic**.

Hai Collider trùng vị trí khi **mới tải Scene** hoặc được dịch chuyển bằng Transform không phải lúc nào cũng tạo đúng trình tự Enter/Stay/Exit như một vật thể di chuyển qua từng bước vật lý. Để kiểm tra, hãy tạo tình huống từ **ngoài vùng → đi vào → ở lại → đi ra** trong Play Mode.

### 4.1. Những điều kiện còn lại

Ngay cả khi bảng trên cho kết quả "có thể", callback vẫn có thể không phát vì:

1. Collider bị `enabled = false` hoặc GameObject chứa Collider inactive.
2. **Layer Collision Matrix** của dự án không cho hai layer tương tác.
3. Mã đã dùng `Physics.IgnoreCollision` hoặc `Physics.IgnoreLayerCollision`.
4. Một Rigidbody được cấu hình `detectCollisions = false` khi điều đó áp dụng.
5. Collider/hình học chưa thực sự chạm nhau, hoặc chuyển động quá nhanh làm bỏ qua va chạm trong chế độ phát hiện phù hợp.
6. Script đang nghe sai loại Physics (**2D** thay vì **3D**), gắn ở GameObject không nhận message, hoặc tên/chữ ký callback sai.

Không nên chẩn đoán mọi trường hợp “không thấy Log” bằng cách thêm Rigidbody ngẫu nhiên vào mọi GameObject: Rigidbody không cần thiết làm thay đổi mô phỏng và có thể gây chi phí hiệu năng.

## 5. Sáu callback cơ bản và ý nghĩa của từng lượt

### 5.1. Collision callbacks

```csharp
private void OnCollisionEnter(Collision collision) { }
private void OnCollisionStay(Collision collision) { }
private void OnCollisionExit(Collision collision) { }
```

- **Enter:** Physics xác nhận cặp Collider bắt đầu tiếp xúc hợp lệ.
- **Stay:** Tiếp xúc tiếp tục trong các bước mô phỏng tiếp theo khi điều kiện còn phù hợp.
- **Exit:** Cặp Collider được hệ Physics xác nhận đã ngừng tiếp xúc.

Tham số `Collision` cho phép lấy:

```csharp
private void OnCollisionEnter(Collision collision)
{
    Debug.Log("Va chạm với: " + collision.collider.name);
    Debug.Log("Tốc độ tương đối: " +
              collision.relativeVelocity.magnitude);

    if (collision.contactCount > 0)
    {
        ContactPoint first = collision.GetContact(0);
        Debug.DrawRay(first.point, first.normal, Color.yellow, 1f);
    }
}
```

`collision.relativeVelocity` là vận tốc tương đối tại tình huống va chạm do Physics cung cấp, không nên dùng như một phép đo "sát thương" hoàn chỉnh nếu gameplay còn phụ thuộc khối lượng, góc tác động hoặc trạng thái vật thể.

### 5.2. Trigger callbacks

```csharp
private void OnTriggerEnter(Collider other) { }
private void OnTriggerStay(Collider other) { }
private void OnTriggerExit(Collider other) { }
```

Tham số `other` đại diện **Collider phía bên kia**. Khác với collision, trigger không cung cấp sẵn `Collision.contacts` hay phản ứng va chạm. Nếu muốn tìm vị trí gần nhất để phát hiệu ứng, bạn cần tính toán khác, ví dụ một điểm dựa trên `Collider.ClosestPoint` khi phù hợp.

### 5.3. Những điều không nên giả định về Enter/Stay/Exit

- Callback vật lý gắn với **lịch mô phỏng Physics**, không phải bộ đếm cố định "mỗi frame render một lần". Trong một frame có thể không có bước fixed hoặc có nhiều bước.
- `OnCollisionStay` có những ngoại lệ, chẳng hạn Rigidbody đang **sleeping** có thể không nhận Stay liên tục.
- Việc **hủy GameObject, tắt Collider, deactivate hoặc unload Scene** không bảo đảm mọi trường hợp đều có một Exit theo trình tự giống vật thể bình thường rời vùng. Nếu dùng tập hợp đối tượng đang ở trong vùng, phải có cơ chế dọn trạng thái khi các đối tượng bị vô hiệu hóa/hủy.
- Mỗi **cặp Collider** hoặc nhiều child Collider có thể tạo các notification khác nhau. Đừng tự động cho rằng một GameObject có nhiều Collider luôn chỉ tạo **đúng một** callback cho cả vật thể.
- Đổi `isTrigger` trong lúc đối tượng đang chồng lấn có thể tạo chuyển trạng thái khó dùng làm logic nghiệp vụ. Ưu tiên cấu hình trước khi bắt đầu lượt tương tác.

## 6. Tổ chức mã: dùng callback cho sự kiện, không thay thế mô phỏng

Callback thích hợp để **phát tín hiệu** và **ra quyết định gameplay**, chẳng hạn xác nhận quả bóng chạm sàn hay người chơi vào checkpoint.

Tuy nhiên, tránh áp dụng lực liên tục nặng hoặc tạo hiệu ứng mỗi lần `OnCollisionStay` mà không giới hạn tần suất. Ví dụ hiệu ứng va chạm nên có thể phát **một lần ở Enter**, trong khi hiệu ứng sát thương theo thời gian cần một timer/cooldown riêng.

Một nguyên tắc dễ dùng:

| Tính năng | Callback gợi ý | Dữ liệu cần thêm |
| --- | --- | --- |
| Bóng đụng tường phát âm | `OnCollisionEnter` | Vận tốc tương đối, âm lượng theo mức va chạm. |
| Nhân vật vào vùng checkpoint | `OnTriggerEnter` | Tag, Component hoặc ID đối tượng hợp lệ. |
| Nhân vật đứng trong vùng độc | `OnTriggerEnter/Stay/Exit` **hoặc** theo dõi tập hợp trong vùng | Timer tính sát thương; dọn khi hủy/disable, tránh cộng damage mỗi bước cố định nếu không chủ ý. |
| Cửa mở khi người chơi tiến vào | `OnTriggerEnter` | Điều kiện đội/người chơi, trạng thái cửa. |
| Phát hiện chân chạm đất | Có thể dùng collision/contact, cast hoặc sensor phù hợp | Normal tiếp xúc, Layer đất và kiểm tra trạng thái grounded; không dựa đơn giản vào mọi collision. |

Khi hệ thống vật lý quyết định chuyển động, điều khiển Rigidbody thường nằm trong `FixedUpdate`; callback Enter/Exit không có nghĩa là nơi duy nhất cập nhật trạng thái trò chơi.

## 7. Thực hành: Ball đi qua Trigger Zone rồi chạm Wall

Mục tiêu là tạo một đường di chuyển với cả **collision** và **trigger**, in Console để người học nhìn thấy cặp callback tương ứng.

### 7.1. Dựng Scene

Tạo Scene 3D mới, lưu khi đang Edit Mode, rồi bố trí:

| GameObject | Component | Position | Scale | Thiết lập quan trọng |
| --- | --- | --- | --- | --- |
| `Ground` | Plane/MeshCollider của primitive | `(0,0,0)` | `(2,1,2)` | Collider thường, không cần Rigidbody. |
| `Ball` | SphereCollider + Rigidbody | `(0,1,-5)` | `(1,1,1)` | `isKinematic=false`, `Use Gravity=true`, Mass=1, SphereCollider `isTrigger=false`. |
| `DetectionZone` | BoxCollider | `(0,1,0)` | `(3,2,2)` | **Is Trigger = true**, không cần Rigidbody nếu Ball có Rigidbody. |
| `Wall` | BoxCollider | `(0,1,4)` | `(3,2,0.4)` | **Is Trigger = false**, không cần Rigidbody. |

Đặt Main Camera ở vị trí có thể nhìn thấy trục Z từ Ball đến Wall, chẳng hạn `(8,8,-10)` hướng về `(0,0,0)` rồi chỉnh trong Scene view. Giữ Layer của các GameObject ở **Default** để tránh Layer Matrix tùy chỉnh chặn va chạm. Đừng đặt DetectionZone hoặc Wall làm child của Ball.

Trong Hierarchy, cấu trúc chính:

```text
PhysicsCallbackPractice
├── Ground                 (Collider tĩnh)
├── DetectionZone          (BoxCollider, Is Trigger)
├── Wall                   (BoxCollider thường)
└── Ball                   (Rigidbody động + SphereCollider)
    ├── PhysicsContactReporter
    └── ImpulseBall
```

Hai script được gắn **như Component trên Ball**, không phải GameObject con. Cây trên chỉ biểu thị chúng để dễ đọc.

### 7.2. Script `PhysicsContactReporter.cs`

```csharp
using UnityEngine;

public sealed class PhysicsContactReporter : MonoBehaviour
{
    [SerializeField] private bool logStay = false;

    private void OnCollisionEnter(Collision collision)
    {
        Debug.Log(
            "COLLISION ENTER: " + collision.collider.name +
            ", relative speed = " +
            collision.relativeVelocity.magnitude.ToString("F2"),
            this);

        if (collision.contactCount > 0)
        {
            ContactPoint contact = collision.GetContact(0);
            Debug.DrawRay(
                contact.point, contact.normal, Color.yellow, 1f);
        }
    }

    private void OnCollisionStay(Collision collision)
    {
        if (logStay)
        {
            Debug.Log(
                "COLLISION STAY: " + collision.collider.name, this);
        }
    }

    private void OnCollisionExit(Collision collision)
    {
        Debug.Log(
            "COLLISION EXIT: " + collision.collider.name, this);
    }

    private void OnTriggerEnter(Collider other)
    {
        Debug.Log("TRIGGER ENTER: " + other.name, this);
    }

    private void OnTriggerStay(Collider other)
    {
        if (logStay)
        {
            Debug.Log("TRIGGER STAY: " + other.name, this);
        }
    }

    private void OnTriggerExit(Collider other)
    {
        Debug.Log("TRIGGER EXIT: " + other.name, this);
    }
}
```

Script chỉ ghi nhận sự kiện; `logStay` mặc định tắt để tránh hàng trăm dòng Console trong khi Ball tiếp xúc sàn hoặc đứng trong vùng trigger. Bật nó khi cần khảo sát nhịp callback, rồi tắt trước khi đánh giá gameplay.

### 7.3. Script `ImpulseBall.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class ImpulseBall : MonoBehaviour
{
    [SerializeField] private Vector3 worldImpulse =
        new Vector3(0f, 0f, 12f);

    private Rigidbody body;
    private bool launchPending = true;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    private void FixedUpdate()
    {
        if (!launchPending)
        {
            return;
        }

        launchPending = false;
        body.AddForce(worldImpulse, ForceMode.Impulse);
    }
}
```

`ForceMode.Impulse` tạo một xung lực một lần; kết quả vận tốc còn phụ thuộc khối lượng, lực cản và tiếp xúc với mặt đất. Đoạn mã cố ý gửi lệnh trong `FixedUpdate` và chỉ gửi **một lần** nhờ `launchPending`. Không cần nhân `Time.fixedDeltaTime` vào vector impulse này.

Trong Inspector của Ball, gắn cả hai script, giữ **World Impulse = (0,0,12)**. Bảo đảm Rigidbody **không kinematic**. Nếu Ball không chạy tới DetectionZone/Wall do ma sát hoặc thiết lập Physics riêng của dự án, tăng xung lực hoặc giảm ma sát để hoàn tất đường thử; số callback quan sát được phụ thuộc diễn biến mô phỏng.

### 7.4. Chạy và quan sát

1. Nhấn **Play** và theo dõi Ball lăn/di chuyển dọc Z dương.
2. Ball rơi chạm `Ground`: Console có thể ghi `COLLISION ENTER: Ground`.
3. Ball đi vào `DetectionZone`: ghi `TRIGGER ENTER: DetectionZone` và **không bị BoxCollider trigger chặn lại**.
4. Khi ra khỏi vùng, có thể ghi `TRIGGER EXIT: DetectionZone`.
5. Ball tới `Wall`: ghi `COLLISION ENTER: Wall` và chịu phản ứng của bộ giải vật lý.
6. Nếu bật **Log Stay**, quan sát các callback Stay khi Ball vẫn chạm Ground hoặc vẫn trong DetectionZone; đừng dùng số Log như thước đo FPS render.
7. Dừng Play; thay đổi cấu hình cần lưu phải thực hiện tại **Edit Mode**.

Để nhìn thấy tia normal, mở **Scene view** khi đang Play (và bật Gizmos nếu cần). `Debug.DrawRay` của script chỉ tồn tại trong một khoảng ngắn ở thời điểm có collision Enter.

### 7.5. Sáu phép thử điều kiện phát callback

Hãy thực hiện từng thử nghiệm độc lập, khôi phục Scene ban đầu trước khi thử tiếp:

| Thay đổi | Dự đoán cần kiểm chứng |
| --- | --- |
| Bỏ chọn `DetectionZone.BoxCollider.Is Trigger`. | Zone trở thành vật cản thông thường; Ball động có thể nhận **Collision Enter** với Zone thay vì Trigger Enter. |
| Bật lại `Is Trigger` nhưng xóa Rigidbody khỏi Ball. | Cả Ball và Zone chỉ còn Collider tĩnh; **không kỳ vọng Trigger Enter** theo quy tắc cơ bản. |
| Thêm lại Rigidbody cho Ball, bật `Is Kinematic`. | Có thể có **Trigger Enter** khi làm Ball kinematic thực sự di chuyển vào Zone; không dùng trường hợp này để kỳ vọng collision callback với Wall tĩnh. |
| Đặt `DetectionZone` vào một Layer bị tắt tương tác với Layer của Ball trong Physics Settings. | Trigger có thể không phát dù hình học đi qua nhau. |
| Tắt `DetectionZone.BoxCollider.enabled`. | Không còn một Collider trigger đang hoạt động để tạo sự kiện chồng lấn. |
| Giữ Trigger đúng nhưng đổi BoxCollider Zone rất nhỏ hoặc đặt ngoài quỹ đạo Ball. | Không có vùng chồng lấn, nên không xuất hiện Trigger Enter. |

Trong thử nghiệm **Rigidbody kinematic**, `AddForce` của `ImpulseBall` không làm Ball tự chuyển động như khi dynamic. Muốn quan sát trigger, hãy di chuyển kinematic Ball qua vùng bằng một kịch bản `Rigidbody.MovePosition` trong `FixedUpdate` hoặc một thao tác phù hợp. **Đừng lấy kết quả “không thấy Enter” khi Ball đứng yên làm bằng chứng rằng kinematic không nhận trigger.**

## 8. Layer Collision Matrix và các trường hợp bỏ qua cặp

Trong Unity Editor, mở **Project Settings > Physics** để kiểm tra **Layer Collision Matrix**. Các ô của bảng quyết định những cặp Layer nào được Physics xử lý tương tác. Nếu Layer của Ball và DetectionZone không tương tác, chỉ sửa script callback sẽ không giải quyết được.

Ví dụ quy ước dự án:

```text
Player       <-> Ground      : cho va chạm
Player       <-> Checkpoint  : cho trigger
Projectile   <-> Projectile  : bỏ qua nếu thiết kế không cần
Player       <-> Decoration  : bỏ qua nếu chỉ để trang trí
```

**Tag khác Layer**:

- **Layer** thường dùng để lọc tương tác vật lý và raycast.
- **Tag** hoặc Component/interface giúp nhận diện đối tượng sau khi callback đã được gửi.

Ví dụ trong `OnTriggerEnter`:

```csharp
private void OnTriggerEnter(Collider other)
{
    if (!other.CompareTag("Player"))
    {
        return;
    }

    Debug.Log("Player đã vào checkpoint.", this);
}
```

Đoạn này chỉ hoạt động theo mong đợi nếu Collider phía bên kia mang tag `Player`. Với compound collider, tag có thể nằm trên **Rigidbody root** thay vì Collider con; khi đó nên nhận diện theo Component/chủ sở hữu của Rigidbody hoặc dùng `other.attachedRigidbody` theo kiến trúc. **Đừng nhầm Tag filter trong callback với việc Physics quyết định có gửi callback hay không**.

## 9. Trigger không phải Physics Raycast

Một nhầm lẫn quan trọng: **trigger callback** và **raycast query** là hai cơ chế khác nhau.

`OnTriggerEnter` được Unity phát khi Collider overlap trong lịch mô phỏng; còn `Physics.Raycast` do mã của bạn **chủ động truy vấn** tia để tìm Collider. Một BoxCollider được đặt `isTrigger = true` có thể được raycast truy vấn hoặc bị bỏ qua tùy:

- `QueryTriggerInteraction.Ignore` / `Collide` / `UseGlobal` trên lệnh truy vấn.
- Thiết lập toàn cục `Physics.queriesHitTriggers` khi sử dụng `UseGlobal`.

Ví dụ bỏ qua trigger trong truy vấn chọn tường:

```csharp
Ray ray = new Ray(transform.position, transform.forward);

if (Physics.Raycast(
        ray,
        out RaycastHit hit,
        10f,
        Physics.DefaultRaycastLayers,
        QueryTriggerInteraction.Ignore))
{
    Debug.Log("Ray hit: " + hit.collider.name, this);
}
```

`QueryTriggerInteraction.Ignore` chỉ điều khiển **raycast này**, không đổi `Collider.isTrigger` và không trực tiếp bật/tắt callback overlap của các Collider trong Scene.

## 10. Các lỗi khó thấy trong dự án thật

### 10.1. Rigidbody động đi quá nhanh

Với tốc độ rất cao hoặc Collider mỏng, vật thể có thể bỏ qua va chạm do cách lấy mẫu theo bước mô phỏng. Có thể cần:

- Chọn chế độ **Collision Detection** phù hợp với Rigidbody và loại chuyển động.
- Dùng Collider đủ dày, điều chỉnh fixed timestep có cân nhắc CPU.
- Dùng raycast/sweep cho đạn tốc độ rất cao hoặc chọn mô hình projectile phù hợp thay vì chỉ tăng tốc Rigidbody.

Đừng mặc định **Continuous Collision Detection** hỗ trợ mọi hình dạng/cặp Collider như nhau; hãy kiểm tra hạn chế của phiên bản Unity, cấu hình và thực nghiệm trên thiết bị đích.

### 10.2. Vật thể đã overlap từ đầu Scene

Nếu Ball đã nằm trong DetectionZone khi bắt đầu Play, callback Enter có thể xuất hiện theo quá trình Physics cập nhật, nhưng đây không phải phép thử tốt để đo **thời điểm người chơi đi vào vùng**. Nên đặt Ball ban đầu ngoài Zone rồi cho di chuyển vào.

### 10.3. Tắt/kích hoạt và hủy đối tượng

Nếu bạn giữ danh sách `HashSet<Collider>` những đối tượng đang trong vùng trigger, việc một đối tượng bị Destroy/Disable/Scene unload có thể khiến danh sách chứa tham chiếu cũ nếu chỉ xóa tại `OnTriggerExit`. Hãy dọn khi vùng bị `OnDisable/OnDestroy` và có cơ chế loại phần tử không còn hợp lệ khi cần.

Khi sử dụng object pooling, `SetActive(false)` không giống `Destroy`. Nếu một đối tượng được tái sử dụng trong vùng khác, phải reset trạng thái gameplay và không phụ thuộc hoàn toàn vào callback Exit của lượt trước.

### 10.4. Collider con và Rigidbody cha

Nhân vật có Rigidbody trên `PlayerRoot` và nhiều Collider trên các child như `BodyHitbox`, `FootSensor`. Một callback có thể báo `other.name` là **Collider child**, không phải root `PlayerRoot`. Khi game cần biết “đây có phải Player không?”, nên truy về Rigidbody/Component chủ sở hữu hoặc dùng marker Component trên Collider đúng cấp, tránh so tên string cứng.

### 10.5. Physics 3D và Physics 2D

Hai họ API không trộn được:

| Physics 3D | Physics 2D |
| --- | --- |
| `Rigidbody` | `Rigidbody2D` |
| `Collider`, `BoxCollider` | `Collider2D`, `BoxCollider2D` |
| `OnCollisionEnter(Collision)` | `OnCollisionEnter2D(Collision2D)` |
| `OnTriggerEnter(Collider)` | `OnTriggerEnter2D(Collider2D)` |
| `Physics.Raycast` | `Physics2D.Raycast` |

Nếu bạn gắn `BoxCollider2D` nhưng viết `OnTriggerEnter(Collider other)`, hai hệ Physics không tạo event như bạn đang kỳ vọng. Xác minh cả **loại Collider lẫn chữ ký callback** trước khi thử thay Physics Settings.

## 11. Quy trình chẩn đoán khi callback không chạy

Kiểm tra theo thứ tự để tránh thay nhiều biến cùng lúc:

1. **Đúng loại API chưa?** GameObject đang dùng Rigidbody/Collider 3D hay Rigidbody2D/Collider2D? Chữ ký callback đúng không?
2. **Thực sự có hình va chạm chưa?** Collider có tồn tại, enabled, GameObject active, vị trí/Scale hợp lệ và hai hình có chồng lấn/tiếp xúc không?
3. **`isTrigger` đúng chưa?** Nếu cần Trigger thì ít nhất một Collider của cặp có `isTrigger = true`; nếu cần Collision thì dùng cặp Collider không trigger.
4. **Có Rigidbody đúng yêu cầu chưa?** Trigger cần ít nhất một Rigidbody; Collision callback thông thường cần ít nhất một Rigidbody động.
5. **Cặp Layer có bị lọc không?** Xem Physics Layer Collision Matrix, các lệnh IgnoreCollision/IgnoreLayerCollision và `detectCollisions`.
6. **Mô phỏng có thực sự diễn ra?** Có bước fixed, Physics đang được mô phỏng, timeScale có đang bằng 0 hoặc việc điều khiển vị trí khiến vật thể không đi qua vùng như bạn tưởng?
7. **Callback có gắn đúng nơi không?** Xem Component/script trên Collider GameObject hoặc Rigidbody liên quan; xác minh mã biên dịch và Console không báo Missing Script.
8. **Có đang bỏ lỡ thời điểm không?** Tạo một đường từ ngoài vùng vào, bật Log Enter tạm thời, tăng kích thước Collider/thời gian quan sát nếu cần.
9. **Có cần kiểm tra hiệu năng/phát hiện va chạm nhanh không?** Cân nhắc Collision Detection mode, thickness, fixed timestep và Profiler.

`OnCollisionStay` hoặc `OnTriggerStay` tạo nhiều Log có thể khiến Editor chậm. Khi điều tra xong, tắt Log mỗi bước, tránh tạo GC và nhiễu trong đo hiệu năng thực tế.

## 12. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Hai Collider tĩnh

Một vùng checkpoint có BoxCollider bật `isTrigger` nhưng không có Rigidbody. Người chơi cũng chỉ có CapsuleCollider, không Rigidbody. Họ đi xuyên nhau bằng cách đổi `Transform.position`. Có nên kỳ vọng `OnTriggerEnter` không? Cần thay đổi tối thiểu điều gì?

### Bài 2 — Bóng chạm sàn

Ground có BoxCollider thường, không Rigidbody. Ball có SphereCollider thường và Rigidbody động. Ball rơi xuống Ground. Callback nào phù hợp để phát tiếng va đập? Dữ liệu nào trong `Collision` giúp xác định mức tác động tương đối?

### Bài 3 — Kinematic và trigger

Một cửa có Collider trigger; một nhân vật điều khiển bằng Rigidbody kinematic đi vào cửa. Theo quy tắc cơ bản, trigger có thể phát callback không? Nếu đổi cửa sang Collider thường và nhân vật vẫn kinematic, tại sao không nên dựa vào `OnCollisionEnter` cho cặp kinematic–static?

### Bài 4 — Callback Exit

Một vùng độc lưu danh sách những nhân vật đang đứng trong vùng. Một nhân vật bị Destroy khi đang ở đó. Vì sao không nên chỉ chờ `OnTriggerExit` để xóa nhân vật khỏi danh sách? Đề xuất cách dọn hợp lý.

### Bài 5 — Layer và Tag

Ball có Tag `Player` và Layer `Player`. Zone có Layer `Checkpoint`. Physics Layer Collision Matrix đã tắt cặp Player–Checkpoint, nhưng trong `OnTriggerEnter` bạn kiểm tra `other.CompareTag("Player")`. Vì sao vẫn không có callback?

### Bài 6 — Dùng nhầm Physics 2D

Một script có `OnTriggerEnter(Collider other)` được gắn lên GameObject có `BoxCollider2D` và `Rigidbody2D`. Phải đổi những thành phần/chữ ký nào nếu muốn dùng **Physics 3D**?

### Bài 7 — Vùng nhặt vật phẩm

Vật phẩm cần phát sự kiện **một lần** khi người chơi đến gần, không cản đường. Nên dùng collision hay trigger? Nên xử lý ở Enter hay Stay? Cần điều kiện gì nếu Player dùng Collider tĩnh?

### Bài 8 — Raycast và trigger

Bạn muốn ray chọn tường nhưng không trúng các trigger checkpoint. Bạn có cần tắt `isTrigger` trên tất cả checkpoint không? Tham số nào trên `Physics.Raycast` phù hợp?

### Tự đối chiếu

1. **Bài 1:** Không nên kỳ vọng trigger callback khi cả hai không có Rigidbody. Thêm Rigidbody phù hợp cho ít nhất một bên (có thể kinematic nếu thiết kế điều khiển bằng mã), bảo đảm Layer/Collider hợp lệ và có bước overlap.
2. **Bài 2:** `OnCollisionEnter(Collision collision)`; xem `collision.relativeVelocity` và contact points nếu cần vị trí/normal. Tránh xử lý mỗi Stay như một cú va đập mới.
3. **Bài 3:** Có thể nhận trigger vì cặp có Rigidbody kinematic. Với kinematic–static không trigger, thiếu Rigidbody động nên đừng dựa vào collision callback thông thường.
4. **Bài 4:** Exit không bảo đảm được phát trong mọi tình huống Destroy/Disable. Dọn danh sách khi vùng kết thúc, loại tham chiếu không hợp lệ và thống nhất vòng đời của những đối tượng được theo dõi.
5. **Bài 5:** Layer Matrix quyết định Physics có xử lý cặp hay không trước khi callback tới mã; Tag kiểm tra bên trong callback không mở lại một cặp đã bị lọc.
6. **Bài 6:** Đổi sang `BoxCollider` và `Rigidbody` 3D; giữ chữ ký `OnTriggerEnter(Collider other)`. Hoặc nếu dùng 2D thì đổi callback thành `OnTriggerEnter2D(Collider2D other)`.
7. **Bài 7:** Trigger; xử lý `OnTriggerEnter` cho một lượt nhận. Nếu Player không có Rigidbody, thêm Rigidbody phù hợp ở ít nhất một bên (thường Player hoặc đối tượng phát hiện), hoặc thiết kế trigger kinematic và kiểm tra điều kiện.
8. **Bài 8:** Không. Dùng `QueryTriggerInteraction.Ignore` cho truy vấn raycast thích hợp, hoặc dùng LayerMask; không cần đổi tính chất trigger vốn phục vụ gameplay.

## 13. Checklist và ghi nhớ

- [ ] Chọn **collision** nếu cần tiếp xúc/đáp ứng vật lý; chọn **trigger** nếu cần phát hiện vùng mà không tự chặn vật.
- [ ] Cả hai phía có Collider 3D đang hoạt động, không nhầm Collider2D.
- [ ] Collision callback thông thường có ít nhất **một Rigidbody động**; trigger callback có ít nhất **một Rigidbody** (động hoặc kinematic).
- [ ] `isTrigger` và Layer Collision Matrix đúng, không có lệnh bỏ qua cặp.
- [ ] Phân biệt `Collision` (contact/relative velocity) và `Collider` (đối tượng tham gia vùng).
- [ ] Hiểu Enter/Stay/Exit theo các bước Physics, không coi chúng là Update mỗi frame render.
- [ ] Có xử lý khi đối tượng bị disable/destroy/unload mà callback Exit không đến như dự kiến.
- [ ] Không tạo hiệu ứng/sát thương vô hạn mỗi Stay; có kiểm soát lượt sử dụng và thời gian.
- [ ] Với vật thể nhanh, cân nhắc Continuous Collision Detection và kiểm thử thực tế.
- [ ] Raycast dùng `QueryTriggerInteraction`/LayerMask theo mục đích riêng.
- [ ] Thử trên Scene nhỏ, đọc Console/Inspector/Physics Settings, sau đó đo trên thiết bị đích.

**Kết luận:** `OnCollision...` và `OnTrigger...` không chỉ khác nhau ở tên hàm; chúng dựa trên **hai kiểu tương tác Collider** và có **điều kiện Rigidbody, Layer, trạng thái Physics riêng**. Khi hiểu ma trận tương tác và tổ chức thí nghiệm từ ngoài vùng đến lúc tiếp xúc/chồng lấn, bạn có thể dùng collision cho tác động vật lý, trigger cho logic vùng và chẩn đoán callback không chạy mà không phải thay đổi toàn bộ hệ thống trò chơi.
