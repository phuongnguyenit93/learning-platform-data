# Thiết kế chuyển động theo quỹ đạo, đường dẫn và spline

## 1. Bài toán và ba mô hình chuyển động

Trong Unity, chuyển động không chỉ là tăng `transform.position` mỗi frame. Một vệ tinh bay quanh trạm, NPC đi tuần giữa các mốc, camera trượt qua nhiều khu vực và vật phẩm bay theo đường cong đều có **quỹ đạo hình học** và **quy tắc thời gian** riêng. Thiết kế tốt tách hai câu hỏi: *đối tượng đi qua đâu?* và *nó đi với tốc độ nào?*

| Mô hình | Đường đi được định nghĩa bằng | Ví dụ phù hợp | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Quỹ đạo tham số** | Công thức vị trí theo tham số, như hình tròn/ellipse | Vệ tinh, vật phẩm quay quanh Player, hiệu ứng boss | Góc quay đều không luôn đồng nghĩa tốc độ tuyến tính đều. |
| **Đường dẫn đoạn thẳng (waypoints)** | Danh sách các điểm nối bằng đoạn thẳng | NPC tuần tra, thang máy, xe trên tuyến đơn giản | Góc chuyển hướng có thể gấp khúc; cần xử lý điểm trùng và frame lớn. |
| **Spline/đường cong** | Một hoặc nhiều đoạn cong điều khiển bằng các điểm/nút | Camera rail, đường đua, chuyển động mềm của UI/VFX | Tham số chạy đều không bảo đảm quãng đường đi mỗi giây bằng nhau. |

Mục tiêu bài học: dùng `Vector2`/`Vector3` và C# để tạo cả ba kiểu chuyển động; hiểu tham số hóa, tốc độ, hướng nhìn, không gian tọa độ; chọn đúng cách cập nhật khi dùng vật lý; và kiểm tra được kết quả trên Scene, Prefab, Editor lẫn thiết bị đích.

## 2. Nền tảng toán học: hình dạng, thời gian và vận tốc

Gọi `p(u)` là vị trí trên một đường, trong đó `u` thường thuộc khoảng từ **0 đến 1**. Tham số `u` mô tả *đang ở đâu trên đường*, không nhất thiết là thời gian hay phần trăm chiều dài đường.

- **Đường thẳng:** `p(u) = A + (B - A) * u`, với `u = 0` tại A và `u = 1` tại B.
- **Nội suy theo thời gian:** `u = Clamp01(elapsed / duration)`; cùng một giá trị `duration` cho biết thời lượng, nhưng có thể tạo tốc độ biến thiên trên đường cong.
- **Tốc độ theo quãng đường:** sau mỗi bước thời gian `dt`, tăng khoảng cách mong muốn `s` thêm `speed * dt` (đơn vị Unity thường được coi là unit/giây theo quy ước project).
- **Tiếp tuyến:** đạo hàm `p'(u)` cho hướng chuyển động trên đường; nếu độ dài khác 0, có thể lấy `p'(u).normalized` để định hướng sprite hoặc camera.

Nếu mỗi frame đặt `u += 0.01` thì ở 30 FPS đối tượng mất khoảng 3,3 giây, còn ở 120 FPS chỉ mất khoảng 0,83 giây để đi hết đường. Thay bằng `u += Time.deltaTime / duration` cho chuyển động theo *thời lượng* độc lập tương đối với FPS; muốn tốc độ quãng đường gần như không đổi trên spline phải tính thêm chiều dài cung (phần 6).

### World space, local space và đơn vị

`transform.position` là tọa độ **world**; `transform.localPosition` là tọa độ theo **parent**. Hai cách không thay thế tùy tiện: một đường đi đặt theo world waypoint có thể bị lệch nếu gán vào localPosition, nhất là khi parent quay hoặc có scale. Với UI, `RectTransform.anchoredPosition` và bố cục Canvas thường thích hợp hơn việc tùy tiện thay world position. Hãy quyết định trước đường nằm trong mặt phẳng XY, XZ hay trong hệ tọa độ của một đối tượng mẹ.

## 3. Chuyển động hình tròn và ellipse

Với tâm `C = (cx, cy)`, bán kính `r`, góc `theta` tính bằng **radian**, quỹ đạo tròn trong mặt phẳng XY:

```text
x = cx + r * cos(theta)
y = cy + r * sin(theta)
theta(t) = theta0 + omega * t
```

Ở đây `omega` là tốc độ góc theo radian/giây. Ví dụ bán kính `r = 3` và tốc độ góc `90 độ/giây = pi/2 rad/giây` thì một vòng mất `4 giây`, tốc độ dọc đường tròn là `v = r * |omega| ≈ 4,71 unit/giây`.

Thay bán kính bằng hai nửa trục `rx` và `ry` tạo ellipse:

```text
x = cx + rx * cos(theta)
y = cy + ry * sin(theta)
```

Với ellipse, tăng góc đều làm **tốc độ tuyến tính biến thiên**: đối tượng đi nhanh/chậm khác nhau tùy đoạn cong. Nếu thiết kế yêu cầu tốc độ theo quãng đường tuyệt đối đều, phải dùng tham số hóa theo chiều dài cung hoặc bảng tra cứu khoảng cách.

### Ví dụ Unity: vật thể quay quanh một tâm có thể di chuyển

Tạo script `OrbitMover.cs` và gắn vào Prefab hoặc GameObject cần di chuyển. Chỉ định `Center` trong Inspector:

```csharp
using UnityEngine;

public sealed class OrbitMover : MonoBehaviour
{
    [SerializeField] private Transform center;
    [SerializeField, Min(0f)] private float radiusX = 3f;
    [SerializeField, Min(0f)] private float radiusY = 2f;
    [SerializeField] private float angularSpeedDeg = 90f;
    [SerializeField] private float initialAngleDeg;

    private float angleRadians;

    private void OnEnable()
    {
        angleRadians = initialAngleDeg * Mathf.Deg2Rad;
    }

    private void Update()
    {
        if (center == null) return;

        angleRadians += angularSpeedDeg * Mathf.Deg2Rad
                        * Time.deltaTime;

        // Trục phải/lên của Center tạo mặt phẳng quay.
        Vector3 offset =
            center.right * (radiusX * Mathf.Cos(angleRadians)) +
            center.up    * (radiusY * Mathf.Sin(angleRadians));

        transform.position = center.position + offset;
    }
}
```

Đặt `radiusX = radiusY` để có đường tròn, đặt chúng khác nhau để có ellipse. Dấu của `angularSpeedDeg` quyết định chiều quay. Vì dùng `center.right` và `center.up`, mặt phẳng quay theo **hướng của tâm**, nhưng không chịu ảnh hưởng tỉ lệ scale của tâm như khi dùng `TransformPoint`. Nếu tâm cũng đang di chuyển/quay, quỹ đạo trong world space thay đổi theo; công thức tốc độ `r * omega` chỉ áp dụng cho tâm cố định và đường tròn.

**Lưu ý vòng đời:** `OnEnable` đặt lại góc ban đầu. Nếu object pooling cần đối tượng trở lại đúng pha cũ khi được bật lại, phải lưu pha hoặc thay quy tắc khởi tạo này.

## 4. Đi theo waypoints với tốc độ không phụ thuộc FPS

Một đường qua các điểm `P0, P1, ..., Pn` là *polyline*: ghép các đoạn thẳng. Nếu chỉ gọi `Vector3.Lerp(currentPosition, targetPosition, Time.deltaTime * factor)` mỗi frame, đối tượng sẽ tiến gần đích theo kiểu giảm dần khoảng cách, **không tạo tốc độ đều** và thường không chạm đích chính xác theo thời gian dự kiến.

Với đường dẫn thẳng, dùng `Vector3.MoveTowards` hoặc tính phần quãng đường còn lại. Code sau xử lý cả trường hợp **một frame đủ dài để đi qua nhiều điểm**, tránh bỏ lãng phí phần bước còn dư:

```csharp
using UnityEngine;

public sealed class WaypointFollower : MonoBehaviour
{
    [SerializeField] private Transform[] waypoints;
    [SerializeField, Min(0f)] private float speed = 2f;

    private int nextIndex;

    private void Start()
    {
        if (waypoints == null || waypoints.Length < 2 ||
            waypoints[0] == null)
        {
            enabled = false;
            return;
        }

        transform.position = waypoints[0].position;
        nextIndex = 1;
    }

    private void Update()
    {
        if (waypoints == null || speed <= 0f) return;

        float remaining = speed * Time.deltaTime;
        while (remaining > 0f && nextIndex < waypoints.Length)
        {
            Transform target = waypoints[nextIndex];
            if (target == null)
            {
                nextIndex++;
                continue;
            }

            Vector3 delta = target.position - transform.position;
            float distance = delta.magnitude;

            if (distance <= 0.0001f)
            {
                transform.position = target.position;
                nextIndex++;
                continue;
            }

            if (remaining < distance)
            {
                transform.position += delta / distance * remaining;
                break;
            }

            transform.position = target.position;
            remaining -= distance;
            nextIndex++;
        }
    }

    private void OnDrawGizmosSelected()
    {
        if (waypoints == null) return;
        for (int i = 1; i < waypoints.Length; i++)
        {
            if (waypoints[i - 1] != null && waypoints[i] != null)
            {
                Gizmos.DrawLine(waypoints[i - 1].position,
                               waypoints[i].position);
            }
        }
    }
}
```

**Cách dùng:** tạo các GameObject rỗng làm waypoint trong Scene, kéo chúng vào mảng `Waypoints` theo thứ tự, gắn script lên đối tượng di chuyển. Script đặt đối tượng tại điểm đầu khi bắt đầu và **dừng ở điểm cuối**. Nó bỏ qua các waypoint null và không bị kẹt khi hai điểm trùng nhau. Dùng prefab waypoint/đường dẫn riêng nếu nhiều NPC cùng đi một tuyến.

**Ví dụ tính tay:** `P0=(0,0)`, `P1=(3,0)`, `P2=(3,4)`, `P3=(8,4)` cho tổng quãng đường `3 + 4 + 5 = 12 unit`. Với `speed = 2 unit/giây`, thời gian lý tưởng là `6 giây`. Sau `2 giây` đã đi `4 unit`: đối tượng ở `(3,1)`, tức qua P1 một unit; sau `5 giây` ở `(6,4)`. Đó là chuyển động **đều theo quãng đường**, nhưng hướng đổi đột ngột ở các góc.

Nếu cần lặp vô hạn hoặc đi qua lại, phải thêm quy tắc chuyển index ở cuối tuyến và chống vòng lặp vô hạn khi toàn bộ waypoint trùng nhau. Không tự lặp bằng cách sửa `nextIndex = 0` trong vòng `while` mà thiếu giới hạn đoạn được duyệt trong một frame.

## 5. Spline: đường cong mượt hơn các đoạn thẳng

**Spline** là một đường gồm các đoạn cong được nối theo quy tắc liên tục. Hai cách thường gặp:

| Dạng đường | Đặc điểm | Lựa chọn khi |
| --- | --- | --- |
| **Cubic Bézier** | Một đoạn có hai đầu `P0, P3` và hai tay nắm điều khiển `P1, P2`; thường **không đi qua** P1/P2 | Vẽ đường camera/VFX có hình dạng chủ động. |
| **Catmull–Rom** | Đường nội suy đi qua các waypoint; hình dạng phụ thuộc các điểm lân cận và cách tham số hóa | Muốn tạo đường cong mượt từ chuỗi điểm đi qua. |
| **Chuỗi đoạn Bézier / spline nhiều knot** | Ghép nhiều đoạn cong, có thể kiểm soát hướng tiếp tuyến tại các điểm nối | Camera rail, đường chạy phức tạp, tuyến di chuyển dài. |

Với cubic Bézier, `u` từ 0 đến 1:

```text
B(u) = (1-u)^3 * P0
     + 3*(1-u)^2*u * P1
     + 3*(1-u)*u^2 * P2
     + u^3 * P3
```

Đạo hàm là tiếp tuyến (chưa chuẩn hóa):

```text
B'(u) = 3*(1-u)^2 * (P1-P0)
      + 6*(1-u)*u * (P2-P1)
      + 3*u^2 * (P3-P2)
```

### Ví dụ C#: theo một đoạn Bézier và xoay sprite theo tiếp tuyến

Trong Scene, tạo bốn GameObject rỗng làm `Start`, `Handle1`, `Handle2` và `End`. Gắn script `BezierFollower.cs` vào GameObject có sprite mặc định **hướng về trục X dương**:

```csharp
using UnityEngine;

public sealed class BezierFollower : MonoBehaviour
{
    [SerializeField] private Transform startPoint;
    [SerializeField] private Transform handle1;
    [SerializeField] private Transform handle2;
    [SerializeField] private Transform endPoint;
    [SerializeField, Min(0.01f)] private float duration = 3f;
    [SerializeField] private bool faceTangent = true;

    private float elapsed;

    private void OnEnable() => elapsed = 0f;

    private void Update()
    {
        if (startPoint == null || handle1 == null ||
            handle2 == null || endPoint == null) return;

        elapsed += Time.deltaTime;
        float u = Mathf.Clamp01(elapsed / Mathf.Max(0.01f, duration));

        Vector3 a = startPoint.position;
        Vector3 b = handle1.position;
        Vector3 c = handle2.position;
        Vector3 d = endPoint.position;

        float v = 1f - u;
        transform.position =
            v * v * v * a + 3f * v * v * u * b +
            3f * v * u * u * c + u * u * u * d;

        if (!faceTangent) return;

        Vector3 tangent =
            3f * v * v * (b - a) +
            6f * v * u * (c - b) +
            3f * u * u * (d - c);

        // Chỉ xoay trong mặt phẳng XY của game 2D.
        if (tangent.sqrMagnitude > 0.000001f)
        {
            float angle = Mathf.Atan2(tangent.y, tangent.x) *
                          Mathf.Rad2Deg;
            transform.rotation = Quaternion.Euler(0f, 0f, angle);
        }
    }
}
```

Ví dụ đặt `P0=(0,0)`, `P1=(0,2)`, `P2=(4,2)`, `P3=(4,0)`. Tại `u=0,5`, vị trí là `(2;1,5)` và hướng tiếp tuyến theo **trục X dương**. Đổi vị trí hai tay nắm làm đổi độ cong mà vẫn giữ đầu và cuối.

**Phân biệt quan trọng:** `u = elapsed / duration` làm đối tượng đi hết đường sau `duration` giây, nhưng **không giữ tốc độ tuyến tính không đổi** vì cùng một bước `u` có thể ứng với những đoạn cong có độ dài khác nhau. Muốn camera hoặc phương tiện trượt đều qua đường, dùng kỹ thuật ở phần sau.

Đối với đường **3D**, không dùng góc `Atan2(y,x)` để quay trong không gian; thay bằng hướng tiếp tuyến 3D và một vector `up` được quản lý rõ ràng, ví dụ `Quaternion.LookRotation(tangent.normalized, up)` khi các vector hợp lệ. Nếu hướng chuyển động gần song song với up, cần có cách xây dựng frame ổn định để tránh xoay giật hoặc lộn roll.

## 6. Chuyển động gần đều trên spline: bảng chiều dài cung

Gọi `L(u)` là tổng chiều dài đường từ `u=0` đến `u`. Để đi với tốc độ `speed`, ta thực sự muốn `L(u) = speed * elapsed` (chặn ở tổng chiều dài), thay vì lấy `u` trực tiếp bằng thời gian chuẩn hóa.

Với đa số spline phức tạp, có thể **xấp xỉ chiều dài** bằng cách lấy mẫu:

1. Chọn số mẫu, ví dụ `N=64`, tính `p(i/N)` cho `i` từ 0 đến N.
2. Tạo mảng `cumulative[0]=0`; mỗi bước cộng `Vector3.Distance(p(i/N), p((i-1)/N))`.
3. Tổng chiều dài xấp xỉ là `total = cumulative[N]`.
4. Mỗi frame: tăng `distanceTravelled += speed * Time.deltaTime`, rồi chặn về khoảng `[0,total]`.
5. Tìm hai phần tử liên tiếp sao cho `cumulative[i-1] <= distanceTravelled <= cumulative[i]`; nội suy tỉ lệ trong đoạn để tìm `u`, sau đó tính lại `p(u)` để đặt vị trí.

Một hàm tra cứu `u` từ khoảng cách (mảng phải được xây dựng trước và có N+1 phần tử) có thể viết:

```csharp
using UnityEngine;

public static class SplineDistanceLookup
{
    public static float DistanceToParameter(
        float distance, float[] cumulative)
    {
        if (cumulative == null || cumulative.Length < 2)
            return 0f;

        int segments = cumulative.Length - 1;
        float total = cumulative[segments];
        if (total <= 0.000001f) return 0f;

        float target = Mathf.Clamp(distance, 0f, total);
        for (int i = 1; i <= segments; i++)
        {
            if (target > cumulative[i]) continue;

            float length = cumulative[i] - cumulative[i - 1];
            float ratio = length <= 0.000001f ? 0f :
                (target - cumulative[i - 1]) / length;

            return ((i - 1) + ratio) / segments;
        }

        return 1f;
    }
}
```

Đây là tra cứu tuyến tính O(N), đủ để minh họa với vài chục mẫu. Với nhiều đường hoặc hàng nghìn lần truy vấn, cân nhắc **binary search**, cache bảng cho từng đoạn và đo chi phí. Nếu các điểm điều khiển dịch chuyển khi chạy, phải **cập nhật bảng**; bảng cũ không còn mô tả đúng chiều dài mới. Đường có độ cong rất lớn cần tăng số mẫu hoặc lấy mẫu thích nghi, vì xấp xỉ bằng đoạn thẳng luôn có sai số.

**Phân biệt tốc độ và easing:** easing (`SmoothStep`, `AnimationCurve`...) cố ý thay đổi tốc độ theo thời gian để tăng/giảm tốc mềm. Chiều dài cung giúp điều khiển tốc độ theo quãng đường; muốn tăng/giảm tốc, tính **quãng đường mục tiêu** theo profile vận tốc rồi mới ánh xạ sang `u`. Hai kỹ thuật có thể kết hợp nhưng phục vụ hai mục tiêu khác nhau.

## 7. Nhiều đoạn spline và đường khép kín

Một đường camera dài thường có nhiều nút điều khiển, không chỉ một đoạn Bézier. Cần chọn cách nối:

- **Liên tục vị trí (C0):** cuối đoạn trước trùng đầu đoạn sau, nên không có bước nhảy vị trí.
- **Liên tục tiếp tuyến/hướng (G1 hoặc C1 theo cách chuẩn hóa):** hướng của các tay nắm ở nút nối phù hợp, nên không bị đổi hướng đột ngột. C1 còn yêu cầu đạo hàm khớp, mạnh hơn việc chỉ cùng hướng.
- **Liên tục độ cong (thường đề cập C2):** dành cho chuyển động cần thay đổi gia tốc mượt hơn; không phải mọi hiệu ứng gameplay đều cần.

Ví dụ một đường vòng khép kín phải có **điểm cuối khớp điểm đầu**. Nếu vòng lặp `Mathf.Repeat(u,1)` trên một đường mà P3 khác P0, đối tượng sẽ dịch chuyển tức thời lúc hết vòng. Ngay cả khi vị trí khớp, tiếp tuyến ở đầu/cuối khác nhau vẫn gây giật xoay.

Unity có hệ sinh thái spline (ví dụ package **Splines** với các công cụ chỉnh knot/tangent, `SplineContainer` và component di chuyển tùy phiên bản). Với game cần chỉnh đường bằng Scene View và nhiều đoạn, ưu tiên cân nhắc công cụ có sẵn thay vì tự viết bộ editor spline. Tên menu và API cụ thể phụ thuộc phiên bản Unity/package; kiểm tra Inspector và tài liệu phù hợp với project trước khi tích hợp. Công thức Bézier trong bài vẫn giúp hiểu vì sao tốc độ, độ cong và hướng camera thay đổi.

## 8. Khi nào dùng Transform, Rigidbody và camera?

| Đối tượng | Cách cập nhật nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Sprite/VFX không tham gia vật lý | `transform.position` trong `Update` | Dùng `Time.deltaTime`, kiểm tra tọa độ world/local và độ mượt. |
| Vật thể có `Rigidbody2D` tương tác collider | Tính vị trí mục tiêu theo bước cố định rồi dùng `Rigidbody2D.MovePosition` ở `FixedUpdate` khi phù hợp | Không tự dịch `Transform` mỗi frame nếu muốn vật lý kiểm soát tương tác. |
| Nền tảng di chuyển/xe vật lý | Thiết kế Rigidbody/kinematic phù hợp | Kiểm tra va chạm, interpolation và tốc độ đủ lớn tránh xuyên vật. |
| Camera theo rail | Sample spline rồi gán camera transform hoặc bộ điều khiển camera | Xử lý hướng nhìn, giới hạn góc xoay, không gây giật khi chuyển Scene. |
| UI popup chạy đường cong | `RectTransform.anchoredPosition` và thời gian UI thích hợp | Nếu cần chạy khi Pause, cân nhắc `Time.unscaledDeltaTime`. |

Trong vật lý, `FixedUpdate` không phải thread khác và có thể chạy nhiều lần giữa hai frame hình ảnh. Dùng `Time.fixedDeltaTime` để tăng **quãng đường theo bước vật lý**; cân nhắc interpolation của Rigidbody nếu thấy giật hình. Một spline chỉ định vị trí mong muốn, **không tự bảo đảm tránh va chạm**: cần quyết định dừng, đổi hướng, tìm lại đường hoặc dùng hệ thống navigation khi có chướng ngại động.

### Các trường hợp dễ sai

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| NPC đi nhanh hơn khi FPS tăng | Tăng `u` một lượng cố định mỗi frame | Dùng thời gian delta hoặc quãng đường delta. |
| Đường Bézier nhanh chậm thất thường | Tăng tham số `u` đều, không theo chiều dài cung | Dùng bảng chiều dài cung nếu cần tốc độ đều. |
| Vật thể nhảy khỏi đường khi gắn parent | Trộn world `position` với local `localPosition` | Chọn hệ tọa độ thống nhất, kiểm tra parent scale/rotation. |
| Camera giật khi nối hai spline | Mất liên tục vị trí/tiếp tuyến hoặc easing không đồng nhất | Điều chỉnh tay nắm nối, kiểm tra C0/G1 và phương án blend. |
| Sprite xoay sai 90 độ | Hướng gốc sprite khác trục X của công thức `Atan2` | Cộng offset góc phù hợp với art asset. |
| Player xuyên collider ở tốc độ lớn | Dịch `Transform` bỏ qua ý nghĩa vật lý, bước quá xa | Dùng Rigidbody/collision detection phù hợp và thử trên build. |
| Đối tượng bị đứng khi tạm dừng | `Time.timeScale = 0` nên `deltaTime` đã scale bằng 0 | Dùng `unscaledDeltaTime` cho đối tượng UI phải tiếp tục. |
| Spline đổi hình mà tốc độ sai | Bảng chiều dài không xây lại sau khi đổi control points | Rebuild bảng khi hình học thay đổi. |

## 9. Thực hành kiểm chứng trong Scene

Tạo một Scene thử nhỏ gồm ba GameObject: `Orbiter` chạy `OrbitMover`, `Patrol` chạy `WaypointFollower` và `CurveFollower` chạy `BezierFollower`. Đặt camera orthographic nhìn mặt phẳng XY; dùng Sprite khác màu và các empty Transform làm mốc. Quan sát qua Game View và Gizmos trong Scene View.

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Vòng tròn | `radiusX = radiusY = 3`, `angularSpeedDeg = 90` | Một vòng sau khoảng 4 giây theo game time. |
| Ellipse | `radiusX = 4`, `radiusY = 2` | Đường ellipse; không kỳ vọng tốc độ tuyến tính đều. |
| Waypoint | Dùng bốn điểm của ví dụ, `speed = 2` | Tổng 12 unit trong 6 giây; đúng điểm cuối. |
| FPS khác nhau | Thử giới hạn 30 và 60 FPS | Thời gian/quãng đường gần nhau, không phụ thuộc vào số frame. |
| Điểm trùng | Hai waypoint liên tiếp trùng vị trí | Không treo vòng lặp, vẫn đi tới điểm sau. |
| Bézier | P0/P1/P2/P3 theo phần 5, `duration = 3` | Đi đúng đầu/cuối trong 3 giây, giữa đường tại `(2;1,5)` ở nửa thời gian. |
| Điểm điều khiển động | Di chuyển một handle khi Play | Đường đổi hình; bảng chiều dài cũ phải được làm mới nếu dùng. |
| Pause | Đặt `Time.timeScale = 0` trong môi trường thử | Các script dùng `deltaTime` dừng; UI unscaled vẫn có thể chạy. |
| Build | Thử trên thiết bị đích | Không giật bất thường, không xuyên vật lý hay mất mốc sau chuyển Scene. |

Đo hiệu năng bằng **Unity Profiler** khi có hàng trăm đối tượng: tránh tính lại bảng chiều dài cung và tìm kiếm đường phức tạp ở mọi frame nếu hình học tĩnh; cache dữ liệu phù hợp, và kiểm tra chi phí cấp phát/GC. Với đường của nhiều đối tượng, có thể chia sẻ dữ liệu hình học đọc-only, nhưng mỗi đối tượng vẫn cần giữ **quãng đường đã đi hoặc thời gian hiện tại riêng**.

## 10. Bài tập vận dụng và tự đối chiếu

**Đề bài:** Thiết kế chuyển động cho game 2D có ba đối tượng: Drone bay vòng tròn quanh trạm, Enemy đi tuần qua bốn điểm, và Camera đi trên một đoạn Bézier từ khu vực A đến B. Drone có bán kính `2 unit` và quay `180 độ/giây`; Enemy đi theo `P0=(0,0), P1=(3,0), P2=(3,4), P3=(8,4)` với `3 unit/giây`; camera có control points `(0,0), (0,2), (4,2), (4,0)` và thời lượng `4 giây`.

1. Tính thời gian một vòng của Drone và tốc độ tuyến tính của nó.
2. Tính tổng quãng đường và thời gian đi hết tuyến của Enemy. Sau `2 giây`, Enemy ở đâu?
3. Tính vị trí Bézier tại `u=0,5`, nêu thời điểm đạt `u` đó nếu tham số hóa tuyến tính theo thời gian.
4. Giải thích vì sao camera có thể nhanh/chậm khác nhau trên đoạn cong dù chạy hết đường đúng `4 giây`; đề xuất cách giữ tốc độ đều.
5. Nếu Enemy phải va chạm đúng với vật cản, giải thích cần thay cách di chuyển và kiểm tra nào.

### Tự đối chiếu

- Drone mất `360/180 = 2 giây` cho một vòng; `omega = pi rad/giây`, nên `v = 2*pi ≈ 6,28 unit/giây`.
- Đường Enemy dài `3+4+5 = 12 unit`; ở `3 unit/giây` cần `4 giây`. Sau `2 giây` đi `6 unit`: đang trên đoạn P1 → P2, tại `(3,3)`.
- Bézier tại `u=0,5` bằng `(2;1,5)`; nếu `u = elapsed/4` thì tới đó tại `2 giây`. Đây là **nửa tham số**, không bảo đảm đúng nửa chiều dài.
- Bảng khoảng cách tích lũy giúp đổi khoảng cách mục tiêu sang tham số `u`, nên camera đi gần đều theo quãng đường; easing tùy chọn có thể thêm sau.
- Nếu Enemy tương tác vật lý, dùng mô hình Rigidbody phù hợp (chẳng hạn MovePosition trong FixedUpdate với Rigidbody2D thích hợp) và kiểm thử va chạm/timestep; spline không có tính năng tự tránh chướng ngại.

## 11. Ghi nhớ khi mở rộng trò chơi

**Quỹ đạo** trả lời đối tượng *đi đâu*, **tham số và thời gian** trả lời nó *đến đâu vào lúc nào*, **tiếp tuyến** trả lời nó *hướng về đâu*, còn **chiều dài cung** giúp kiểm soát tốc độ thực trên đường cong. Đường qua waypoint phù hợp tuyến dễ kiểm soát; ellipse phù hợp chuyển động chu kỳ; Bézier/spline phù hợp chuyển động mềm với điều chỉnh hình học trực quan.

Khi tích hợp với Prefab, Scene, vật lý, camera và giao diện của Unity, hãy giữ hệ tọa độ thống nhất, chọn đúng vòng cập nhật, xử lý vòng đời và trường hợp suy biến, rồi kiểm chứng trên thiết bị đích. Không cần tự viết hệ thống spline lớn nếu công cụ có sẵn đáp ứng tốt; điều quan trọng là hiểu các đánh đổi về **độ mượt, tốc độ, tính đúng đắn và chi phí tính toán**.
