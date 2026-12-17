# Sử dụng truy vấn ray, overlap và collider cast trong 2D

> **Chương:** Vật lý 2D  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi C# với MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **raycast**, **overlap**, **shape cast** và **collider cast** theo hình học truy vấn và nhu cầu gameplay.
2. Dùng `Physics2D.Raycast` để xác định hit đầu tiên theo hướng, đọc `RaycastHit2D.collider`, `point`, `normal`, `distance`.
3. Dùng `Physics2D.OverlapCircle`/`OverlapBox` để kiểm tra vùng tiếp đất hoặc tương tác với nhiều mục tiêu.
4. Dùng `Physics2D.CircleCast`, `BoxCast`, `Collider2D.Cast` để quét **hình dạng có bề rộng** trước khi di chuyển.
5. Thiết lập `LayerMask`, `ContactFilter2D`, xử lý trigger, trường hợp gốc tia ở trong collider và bộ đệm nhiều kết quả.
6. Viết component C# phục vụ đường nhìn, tiếp đất và đo khoảng trống; kiểm thử trong Editor và đánh giá chi phí trên thiết bị đích.

## 1. Truy vấn vật lý 2D giải quyết vấn đề gì?

Trong trò chơi 2D, Player cần biết **có sàn dưới chân không**; lính gác cần kiểm tra **có tường chắn đường nhìn không**; vật phẩm cần tìm **mọi mục tiêu trong bán kính**; bộ điều khiển cần biết **thân nhân vật có va vào mép tường** khi tiến sang phải. Tất cả đều là câu hỏi về vị trí và hình học của `Collider2D`.

| Truy vấn | Hình dạng kiểm tra | Dùng khi |
| --- | --- | --- |
| **Raycast** | Tia mảnh từ gốc theo hướng, có phạm vi. | Bắn tia ngắm, kiểm tra đường nhìn, dò tường trên một đường. |
| **Linecast** | Đoạn thẳng giữa hai điểm. | Kiểm tra đoạn nối A–B có bị chắn. |
| **Overlap** | Hình tròn/hộp/viên nang tại **một vị trí**. | Dò tiếp đất, vùng đánh, vùng vụ nổ, nơi đặt vật thể. |
| **Shape cast** | Hình tròn/hộp/viên nang **quét theo hướng**. | Kiểm tra đường di chuyển của vật thể có kích thước. |
| **Collider cast** | Quét chính hình dạng `Collider2D` sẵn có. | Đo khoảng trống cho capsule/box/collider phức tạp. |

**Tất cả chỉ là truy vấn.** `Collider2D.Cast` trả dữ liệu chướng ngại, **không tự di chuyển hay tự ngăn** GameObject đi xuyên tường nếu mã bên ngoài bỏ qua kết quả.

```mermaid
flowchart TD
    A[Câu hỏi gameplay] --> B{Hình cần kiểm tra?}
    B -->|Một đường mảnh| R[Raycast / Linecast]
    B -->|Vùng cố định tại chỗ| O[Overlap]
    B -->|Hình dịch chuyển theo hướng| C[Shape Cast / Collider Cast]
    R --> F[Lọc layer, trigger, phạm vi]
    O --> F
    C --> F
    F --> H[Hit hoặc các Collider2D]
    H --> G[Logic gameplay quyết định]
```

Trong Unity, `Physics2D` làm việc với `Collider2D`/`Rigidbody2D` trên mặt phẳng **XY**. Các API `Physics.Raycast`, `Collider`, `Rigidbody` là hệ **3D** riêng; không dùng chúng để truy vấn một `BoxCollider2D`.

## 2. Dựng scene và xác định layer

Tạo một scene 2D nhỏ:

1. `Ground` có `BoxCollider2D`, đặt ở **layer Ground**.
2. `Wall` có `BoxCollider2D`, đặt ở **layer Obstacles**.
3. `Player` có `CapsuleCollider2D` và `Rigidbody2D`, ở **layer Player**; tạo child `FeetPoint` gần đáy capsule.
4. `Target` có `CircleCollider2D` hoặc `BoxCollider2D`, ở **layer Targets**. Ban đầu tắt `Is Trigger` trên collider mục tiêu để dễ thử raycast.

| Layer | Đối tượng | Truy vấn nên dùng |
| --- | --- | --- |
| Ground | Sàn, nền tảng | Overlap chân Player. |
| Obstacles | Tường, cột, địa hình chắn đường | Raycast và Collider Cast. |
| Targets | Nhân vật/đối tượng được tìm kiếm | Raycast đường nhìn, Overlap vùng tương tác. |
| Player | Chính nhân vật điều khiển | **Loại** khỏi mask dò sàn hoặc tường của chính Player. |

**Layer Collision Matrix** trong cấu hình Physics 2D quản lý cặp layer tham gia mô phỏng va chạm. **LayerMask của truy vấn** chọn layer được xem xét trong kết quả tìm kiếm. Chúng có vai trò khác nhau, không nên giả định một thiết lập sẽ thay thế thiết lập còn lại.

## 3. Raycast: tìm hit đầu tiên trên một đường

Cú pháp phổ biến:

```csharp
// Trong class có field LayerMask obstacleLayers.
Vector2 origin = transform.position;
Vector2 direction = Vector2.right;
float distance = 5f;

RaycastHit2D hit = Physics2D.Raycast(
    origin, direction, distance, obstacleLayers);

if (hit.collider != null)
    Debug.Log($"Hit {hit.collider.name}, cách {hit.distance:F2}");
```

| Giá trị | Ý nghĩa |
| --- | --- |
| `origin` | Vị trí world của đầu tia. |
| `direction` | Hướng tia; chuẩn hóa vector khác 0 giúp dễ hiểu. |
| `distance` | Chiều dài phép tìm kiếm (đơn vị thế giới). |
| `hit.collider` | Collider đầu tiên bị chạm; `null` khi không có kết quả. |
| `hit.point` | Tọa độ world của điểm chạm. |
| `hit.normal` | Pháp tuyến mặt chạm thông thường. |
| `hit.distance` | Độ dài từ gốc đến điểm chạm. |
| `hit.fraction` | Tỷ lệ hit trên khoảng quét, lưu ý đặc biệt khi gốc tia ở trong collider. |

`Physics2D.Linecast(start, end, mask)` tiện hơn nếu biết sẵn hai đầu mút. Raycast và Linecast đều là **đường không có bề rộng**, nên không đủ để kiểm tra toàn bộ thân nhân vật.

### Trường hợp gốc tia nằm bên trong collider

Tùy cấu hình như `Physics2D.queriesStartInColliders`, tia bắt đầu trong collider có thể báo hit với `fraction = 0`; normal khi đó không nhất thiết biểu thị một bề mặt mà tia **đi vào từ bên ngoài**. Khi dò đường nhìn, đặt gốc tia phù hợp và loại trừ collider của chính nhân vật bằng mask/filter. Không tự kết luận “tường nằm trước mặt” chỉ từ một hit ở khoảng cách 0.

## 4. Ví dụ C#: kiểm tra đường nhìn của lính gác

Tạo file `LineOfSight2D.cs`, gắn lên GameObject lính gác. Trong Inspector, gán `eyePoint`, `targetCollider`, và chọn **Obstacles + Targets** cho `visibleLayers`. Không chọn layer của chính lính gác.

```csharp
using UnityEngine;

public sealed class LineOfSight2D : MonoBehaviour
{
    [SerializeField] private Transform eyePoint;
    [SerializeField] private Collider2D targetCollider;
    [SerializeField] private LayerMask visibleLayers;
    [SerializeField, Min(0f)] private float maxDistance = 8f;

    public bool CanSeeTarget()
    {
        if (eyePoint == null || targetCollider == null)
            return false;

        Vector2 origin = eyePoint.position;
        Vector2 targetPoint = targetCollider.bounds.center;
        Vector2 offset = targetPoint - origin;
        float length = offset.magnitude;

        if (length <= 0.0001f || length > maxDistance)
            return false;

        RaycastHit2D hit = Physics2D.Raycast(
            origin, offset / length, length, visibleLayers);

        // Tia phải gặp đúng collider mục tiêu trước vật cản.
        return hit.collider == targetCollider;
    }

    [ContextMenu("Check Line Of Sight")]
    private void CheckLineOfSight()
    {
        bool visible = CanSeeTarget();
        Debug.Log($"Đường nhìn thông: {visible}", this);

        if (eyePoint != null && targetCollider != null)
        {
            Vector3 offset =
                targetCollider.bounds.center - eyePoint.position;
            Debug.DrawRay(eyePoint.position, offset,
                visible ? Color.green : Color.red, 1.5f);
        }
    }
}
```

**Cách thử:** đặt Target trong phạm vi và không có Wall chắn đường → kết quả `true`. Đưa Wall vào giữa → `false`. Đưa Target ra ngoài `maxDistance` → `false`. Trong Play Mode, chọn menu ngữ cảnh **Check Line Of Sight** để xem log và tia debug.

**Giới hạn:** ví dụ chỉ ngắm vào **tâm bounds** một collider. Nếu tường chắn tâm nhưng một phần Target còn lộ ra, hàm vẫn có thể trả `false`. Hệ tầm nhìn phức tạp có thể thử nhiều điểm trên Target. Mẫu cũng chưa lọc **góc nhìn FOV**: khi cần NPC chỉ nhìn phía trước, kết hợp dot product trước khi raycast. Target có nhiều collider con cần quy tắc nhận diện khác thay vì chỉ so một `targetCollider`.

## 5. Overlap: collider nào đang nằm trong vùng?

Overlap đặt một **hình tại một vị trí**, không quét trên một quãng đường. Dùng nó cho cảm biến chân, vùng nổ hoặc vùng tương tác:

```csharp
// Ví dụ trong MonoBehaviour có feetPoint và LayerMask groundLayers.
Collider2D ground = Physics2D.OverlapCircle(
    feetPoint.position, 0.15f, groundLayers);
bool grounded = ground != null;

Collider2D nearby = Physics2D.OverlapBox(
    transform.position, new Vector2(2f, 1f), 0f, groundLayers);
```

| API | Ý nghĩa |
| --- | --- |
| `Physics2D.OverlapCircle` | Hình tròn có tâm/bán kính. |
| `Physics2D.OverlapBox` | Hình hộp có tâm, size, góc quay tính bằng độ. |
| `Physics2D.OverlapCapsule` | Hình viên nang có kích thước và hướng. |
| `Physics2D.OverlapCircleAll` | Trả về **mảng nhiều collider**, thường gây cấp phát nếu gọi liên tục. |

Overload trả **một** `Collider2D` chỉ thích hợp hỏi **có hay không** đối tượng, không phải tìm **tất cả** đối tượng. Một vụ nổ phải gây sát thương cho nhiều enemy nên dùng truy vấn nhiều kết quả và tránh tính hai lần nếu một enemy có nhiều collider.

### Lọc trigger bằng ContactFilter2D

```csharp
ContactFilter2D filter = new ContactFilter2D();
filter.SetLayerMask(groundLayers);
filter.useTriggers = false;
```

`ContactFilter2D` cho phép chỉ áp dụng quy tắc lọc cho một truy vấn, ví dụ chỉ nhận Ground, bỏ qua trigger. Trong các overload đơn giản, việc nhận trigger còn phụ thuộc thiết lập toàn cục như `Physics2D.queriesHitTriggers`. Khi cần kiểm soát riêng cho từng cảm biến, ưu tiên API nhận filter phù hợp. Chú ý thứ tự tham số của mỗi overload theo phiên bản Unity đang dùng.

## 6. Ví dụ C#: cảm biến tiếp đất bằng OverlapCircle

Tạo `GroundProbe2D.cs` trên Player. Đặt `FeetPoint` sát đáy capsule và chọn **duy nhất layer Ground** trong `groundLayers`.

```csharp
using UnityEngine;

public sealed class GroundProbe2D : MonoBehaviour
{
    [SerializeField] private Transform feetPoint;
    [SerializeField, Min(0.01f)] private float radius = 0.14f;
    [SerializeField] private LayerMask groundLayers;

    private readonly Collider2D[] overlaps = new Collider2D[8];
    public bool IsGrounded { get; private set; }

    private void FixedUpdate()
    {
        IsGrounded = false;
        if (feetPoint == null) return;

        ContactFilter2D filter = new ContactFilter2D();
        filter.SetLayerMask(groundLayers);
        filter.useTriggers = false;

        int count = Physics2D.OverlapCircle(
            feetPoint.position, radius, filter, overlaps);

        IsGrounded = count > 0;
    }

    private void OnDrawGizmosSelected()
    {
        if (feetPoint == null) return;

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(feetPoint.position, radius);
    }
}
```

Ví dụ: nếu Player ở world `(0, 1, 0)`, capsule mặc định cao khoảng 2 đơn vị và Ground có mặt trên tại Y bằng 0, FeetPoint có local `(0, -0.95, 0)` cùng radius 0.14 có thể cắt vùng sàn. Hãy điều chỉnh theo collider **thực tế**; đừng chỉ nhìn kích thước sprite.

Khi Player đứng đất, `IsGrounded = true`; nhấc Player đủ xa, `false`. Nếu luôn `true`, kiểm tra mask có chứa chính Player, radius quá lớn hoặc sàn trigger chưa được lọc. Nếu luôn `false`, kiểm tra FeetPoint, radius, layer Ground. Mẫu chỉ **dò sàn**, không tự nhảy; motor có thể đọc kết quả trước khi điều khiển `Rigidbody2D` trong bước vật lý.

Mảng `overlaps` được tái sử dụng để tránh cấp phát mỗi `FixedUpdate`. Buffer 8 phần tử đủ cho câu hỏi **có ít nhất một sàn**; khi cần tổng số collider chính xác, phải xử lý trường hợp mảng chứa không hết kết quả.

## 7. Shape cast và giới hạn của tia mảnh

Nếu chỉ raycast qua tâm Player, góc tường có thể nằm **ngoài đường tia** nhưng vẫn cản phần vai khi nhân vật đi tới. Một shape cast quét cả hình có kích thước:

```csharp
// Ví dụ trong method có LayerMask obstacleLayers.
RaycastHit2D circleHit = Physics2D.CircleCast(
    transform.position, 0.4f, Vector2.right, 2f, obstacleLayers);

RaycastHit2D boxHit = Physics2D.BoxCast(
    transform.position, new Vector2(0.8f, 1.6f),
    0f, Vector2.right, 2f, obstacleLayers);
```

| API | Hình dạng | Trường hợp |
| --- | --- | --- |
| `CircleCast` | Hình tròn | Bóng, đạn lớn, radar quét tròn. |
| `BoxCast` | Hình hộp | Vật thể hình chữ nhật cần dò đường. |
| `CapsuleCast` | Hình viên nang | Nhân vật cần mô phỏng hình quét capsule. |
| `Collider2D.Cast` | **Collider thật đang gắn** | Không cần tự khai báo lại shape/size của Player. |

`distance` là **quãng đường quét**; không phải bán kính hoặc chiều dài cố định của hình. Với một prefab có `CapsuleCollider2D` được thay kích thước thường xuyên, `Collider2D.Cast` giảm nguy cơ bộ kiểm tra va chạm dùng sai kích thước so với collider thật.

## 8. Ví dụ C#: quét collider để đo khoảng trống

Tạo file `ColliderSweepProbe2D.cs`, gắn lên Player có `CapsuleCollider2D`. Hàm `GetFreeDistance` chỉ **đo** quãng trống trước khi chạm vật cản; nó không tự đổi Transform hoặc vận tốc.

```csharp
using UnityEngine;

[RequireComponent(typeof(CapsuleCollider2D))]
public sealed class ColliderSweepProbe2D : MonoBehaviour
{
    [SerializeField] private LayerMask obstacleLayers;
    [SerializeField, Min(0f)] private float skin = 0.02f;
    [SerializeField, Min(0f)] private float probeDistance = 2f;

    private CapsuleCollider2D shape;
    private readonly RaycastHit2D[] hits = new RaycastHit2D[16];

    private void Awake()
    {
        shape = GetComponent<CapsuleCollider2D>();
    }

    public float GetFreeDistance(Vector2 direction, float requestedDistance)
    {
        if (shape == null || !shape.enabled || requestedDistance <= 0f)
            return 0f;

        if (direction.sqrMagnitude < 0.000001f)
            return 0f;

        ContactFilter2D filter = new ContactFilter2D();
        filter.SetLayerMask(obstacleLayers);
        filter.useTriggers = false;

        int count = shape.Cast(
            direction.normalized, filter, hits, requestedDistance + skin);

        float closest = float.PositiveInfinity;
        for (int i = 0; i < count; i++)
        {
            if (hits[i].collider == null) continue;
            closest = Mathf.Min(closest, hits[i].distance);
        }

        if (float.IsPositiveInfinity(closest))
            return requestedDistance;

        return Mathf.Clamp(closest - skin, 0f, requestedDistance);
    }

    [ContextMenu("Probe Right (Play Mode)")]
    private void ProbeRight()
    {
        if (!Application.isPlaying) return;

        float free = GetFreeDistance(Vector2.right, probeDistance);
        Debug.Log($"Khoảng trống bên phải: {free:F3}", this);
    }
}
```

**Kiểm tra:** đặt Wall ở bên phải Player và thuộc layer Obstacles; mask của cảm biến chỉ chọn Obstacles, không chọn Player. Nhấn Play, dùng **Probe Right (Play Mode)**. Đưa Wall gần Player sẽ làm khoảng trống giảm. Thay kích thước capsule rồi đo lại: kết quả dựa trên **hình collider thật**, khác với ray qua tâm.

`Collider2D.Cast` ở mẫu chỉ quét **một collider**. Đối tượng có nhiều collider cùng thuộc Rigidbody2D có thể dùng `Rigidbody2D.Cast` theo yêu cầu và API phiên bản hiện tại, hoặc kiểm tra từng collider phù hợp. Khi buffer `hits` đầy, cần xem xét tăng dung lượng hay cơ chế lấy đủ kết quả. Nếu phép cast bắt đầu ở vùng chồng lấn, hit có thể có distance bằng 0; không dùng normal của nó như một tiếp xúc ngoài–vào bình thường.

Muốn dùng khoảng trống để di chuyển nhân vật kinematic, motor có thể giới hạn quãng đi rồi gọi `Rigidbody2D.MovePosition` trong `FixedUpdate`. Để trượt tường, xử lý dốc hoặc nhân vật động bị lực ngoài tác động, cần thuật toán chuyển động và mô phỏng bổ sung; phép cast **không thay thế physics solver**.

## 9. LayerMask, trigger, depth và nhiều kết quả

| Công cụ | Để làm gì? | Điều không nên giả định |
| --- | --- | --- |
| `LayerMask` | Chọn nhóm layer được xét trong query. | Chọn tên layer không tự gán GameObject vào layer ấy. |
| `ContactFilter2D` | Đặt lọc layer, trigger và điều kiện khác **theo truy vấn**. | Không phải mọi overload đều nhận filter cùng thứ tự. |
| `Physics2D.queriesHitTriggers` | Điều khiển việc nhận trigger trong các truy vấn chịu tác động cấu hình toàn cục. | Trigger không luôn luôn bị loại mặc định. |
| `Physics2D.queriesStartInColliders` | Quy định ray/cast bắt đầu trong collider có được trả kết quả hay không. | Hit distance 0 không đồng nghĩa một tường mới ở phía trước. |
| `minDepth` / `maxDepth` | Lọc theo trục Z cho những overload 2D hỗ trợ. | Không biến Physics 2D thành Physics 3D. |
| `RaycastAll` / `OverlapCircleAll` | Lấy nhiều kết quả. | Có thể cấp phát bộ nhớ mỗi lần gọi. |
| API nhận mảng kết quả | Tái sử dụng buffer, giảm GC. | Chỉ duyệt `count` phần tử hợp lệ, không duyệt toàn bộ mảng sau mỗi query. |

Một vụ nổ sử dụng overload `OverlapCircle` trả một collider sẽ không đảm bảo đánh trúng **tất cả** mục tiêu trong vùng. Khi dùng mảng kết quả, phải tránh tính sát thương trùng nếu nhiều collider cùng đại diện cho **một nhân vật**; có thể nhóm theo component quản lý máu ở root.

## 10. Thời điểm truy vấn và tối ưu

Query đọc trạng thái physics đang được đồng bộ. Khi một script gán trực tiếp `transform.position` của collider rồi raycast ngay trong cùng frame, hệ vật lý **có thể chưa đồng bộ Transform** theo tùy chọn dự án. Với Rigidbody2D, hãy ưu tiên API di chuyển phù hợp và thực hiện các bước điều khiển vật lý nhất quán.

Trong trường hợp đặc biệt cần query thấy thay đổi Transform **ngay sau thao tác trực tiếp**, có thể dùng `Physics2D.SyncTransforms()` theo phiên bản/cấu hình yêu cầu, nhưng thao tác này có chi phí và **không nên gọi vô điều kiện mỗi frame**.

| Nhu cầu | Thời điểm thường hợp lý | Vì sao |
| --- | --- | --- |
| Ground check phục vụ nhảy | `FixedUpdate` hoặc bước điều khiển physics thống nhất | Gắn với trạng thái và phản hồi mô phỏng. |
| Quét phía trước trước khi di chuyển Rigidbody2D | Trong motor vật lý | Cùng trạng thái collider với bước di chuyển. |
| Ray tương tác do người chơi nhấn nút | `Update` hoặc input callback thích hợp | Không bỏ lỡ thao tác chỉ vì đợi bước fixed. |
| Tầm nhìn của hàng trăm NPC | Nhịp cập nhật AI có giới hạn | Không nhất thiết raycast mọi NPC từng frame. |

**Hiệu năng:** lọc mục tiêu theo khoảng cách/layer trước khi cast, dùng hình đơn giản đủ mục đích, giảm số truy vấn khi không có thay đổi cần thiết, tái sử dụng mảng kết quả. Theo dõi CPU Physics 2D, GC allocations và frame time bằng Unity Profiler; đo trên **bản build thiết bị đích**, không chỉ trong Editor.

## 11. Các lỗi thường gặp

| Lỗi quan sát | Nguyên nhân khả dĩ | Kiểm tra/sửa |
| --- | --- | --- |
| Ray luôn trúng chính Player. | Origin nằm trong collider hoặc mask chứa Player. | Chỉnh origin/mask, xem chế độ start-inside. |
| Ray xuyên qua tường. | Wall không có Collider2D hoặc ngoài mask. | Xem 2D Physics Debugger, layer, component, trạng thái active. |
| Ground check luôn đúng. | Vùng chân quá lớn, chạm Player hoặc trigger. | Sửa FeetPoint, radius, Ground mask và filter. |
| Ground check luôn sai. | FeetPoint xa sàn, radius nhỏ, sai layer. | Vẽ Gizmo, kiểm tra world position. |
| Ray đúng nhưng nhân vật vẫn mắc góc tường. | Ray không có bề rộng. | Dùng CircleCast/Collider2D.Cast. |
| Collider Cast báo chướng ngại quá sớm. | Shape sai, skin lớn, collider bắt đầu chồng lấn. | Kiểm tra kích thước, origin, kết quả hit distance. |
| Mã 2D không phát hiện BoxCollider 3D. | Dùng sai hệ physics. | Dùng Collider2D/Physics2D nhất quán. |
| Query thấy vị trí collider cũ. | Physics Transform chưa đồng bộ. | Di chuyển theo Rigidbody2D hoặc đồng bộ có chủ đích. |
| Chỉ nhận một trong nhiều mục tiêu. | Dùng one-hit overload/buffer quá nhỏ. | Dùng multi-result, kiểm tra count và capacity. |
| FPS giảm khi thêm nhiều cảm biến. | Quá nhiều cast, query All cấp phát hoặc layer quá rộng. | Profile, giảm tần suất và dùng buffer tái sử dụng. |

## 12. Thực hành: ba cảm biến cho nhân vật 2D

**Tình huống:** trong scene platformer 2D, Player có `Rigidbody2D` và `CapsuleCollider2D`; Ground là sàn, Wall chặn sang phải, Target là mục tiêu cần phát hiện. Bài tập tập trung vào **chọn phép truy vấn**, chưa cần xây toàn bộ character controller.

### Đề bài

1. Tạo layer Player, Ground, Obstacles, Targets. Đặt đúng layer và `Collider2D` cho từng GameObject, tránh dùng Collider 3D.
2. Cho Player ở world `(0, 1, 0)`, capsule cao khoảng 2 đơn vị; tạo FeetPoint local `(0, -0.95, 0)` và `GroundProbe2D` với radius `0.14`. Cho Ground có mặt trên ở Y bằng 0. Quan sát ground check khi đứng đất và khi nhấc lên.
3. Gắn `LineOfSight2D`, chọn mask Obstacles + Targets. Đặt Wall giữa lính gác và Target, sau đó dịch Wall ra khỏi tia; so sánh kết quả.
4. Gắn `ColliderSweepProbe2D` vào Player, mask Obstacles. Đưa Wall tới gần, dùng menu **Probe Right**, sau đó thay chiều rộng capsule. So với ray qua tâm nhân vật.
5. Thêm trigger phía trước Wall và kiểm tra bộ lọc có bỏ qua trigger theo ý định không.
6. Thay Wall sang layer khác hoặc tắt collider rồi thử lại; giải thích vì sao truy vấn đổi kết quả.
7. Nếu có Profiler hoặc bản build, tăng số lần query có kiểm soát và ghi lại ảnh hưởng đến CPU/GC. Đề xuất cách giảm tần suất.

### Kết quả tự đối chiếu

| Tình huống độc lập | Truy vấn | Kỳ vọng |
| --- | --- | --- |
| FeetPoint giao Ground. | `OverlapCircle` | `IsGrounded = true`. |
| Player cách xa Ground. | `OverlapCircle` | `IsGrounded = false`. |
| Wall nằm giữa EyePoint và TargetCollider. | `Raycast` | Hit Wall đầu tiên → không thấy Target. |
| Không có Wall; Target trong tầm. | `Raycast` | Hit Target đầu tiên → thấy Target. |
| Capsule tiến gần Wall. | `Collider2D.Cast` | Khoảng trống giảm. |
| Chỉ tia qua tâm bỏ mép Wall. | So Raycast và Collider Cast | Ray có thể không hit nhưng cast của capsule có hit. |

**Giả định bảng:** mask hợp lệ, không có collider nhiễu khác trên đường tìm, Target có collider thường, các component đều bật. Đặt lại cấu hình trước mỗi tình huống; đừng cộng dồn các lần thay đổi độc lập rồi cho rằng mọi kết quả phải đồng thời đúng.

### Câu hỏi tự kiểm tra

1. Vì sao ray qua tâm không đảm bảo cả thân nhân vật sẽ đi qua được một lối hẹp?
2. OverlapCircle khác CircleCast về vị trí và quãng đường như thế nào?
3. Khi nào cần truy vấn lấy **mọi** collider thay vì một collider?
4. LayerMask khác Layer Collision Matrix ở điểm nào?
5. Vì sao Ground mask nên loại trừ layer Player?
6. `hit.collider == null` và `hit.distance` có ý nghĩa gì?
7. Vì sao cần lưu ý gốc tia nằm trong collider và trigger trong kết quả?
8. Tại sao query sau khi gán Transform trực tiếp có thể thấy vị trí chưa cập nhật?
9. Collider2D.Cast có di chuyển hoặc chặn vật thể không?
10. Khi buffer nhiều hit bị đầy hoặc có nhiều collider cùng enemy, cần làm gì?

**Gợi ý trả lời:** (1) Ray không có chiều rộng. (2) Overlap xét vùng tại chỗ, cast quét theo hướng. (3) Vụ nổ/diện tấn công/tìm nhiều vật phẩm. (4) Một bên lọc query, bên kia quyết định tương tác mô phỏng. (5) Tránh tự nhận collider Player là sàn. (6) Không có hit; distance là quãng dọc tia/cast tới hit. (7) Có thể có hit 0 hoặc trigger ngoài ý muốn. (8) Physics chưa chắc đồng bộ Transform. (9) Không; motor phải dùng kết quả. (10) Tăng buffer, kiểm tra số hit hợp lệ, loại trùng đối tượng hoặc đổi cơ chế thu thập.

## Kết luận

**Raycast** dùng cho đường mảnh, **overlap** tìm collider trong vùng cố định, còn **shape/collider cast** quét hình có kích thước dọc theo hướng. Trong Unity 2D, chọn đúng hình truy vấn cho tiếp đất, đường nhìn và kiểm tra khoảng trống giúp giảm lỗi mà một tia đơn lẻ không phát hiện được. Kết quả chỉ đáng tin khi xử lý đúng layer, trigger, vị trí gốc, bộ đệm và thời điểm đồng bộ physics. Kết hợp các cảm biến với MonoBehaviour có trách nhiệm rõ ràng và đo bằng Profiler trên thiết bị đích sẽ giúp trò chơi dễ kiểm thử, mở rộng và tối ưu hơn.
