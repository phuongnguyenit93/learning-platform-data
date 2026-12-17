# Chuyển tọa độ chuột hoặc cảm ứng thành điểm tương tác trong thế giới

Khi người chơi nhấn chuột vào một chiếc rương, chạm vào mặt đất để đặt quân cờ hoặc kéo vật thể trên màn hình, dữ liệu đầu vào đầu tiên chỉ là **vị trí hai chiều trên màn hình**. Unity chưa thể suy ra ngay một điểm ba chiều: cùng một pixel có thể ứng với nhiều điểm nằm trên một đường từ camera vào thế giới. Để tương tác đúng, ta cần xác định **camera**, **tia nhìn (ray)** và **bề mặt/đối tượng mà ray gặp**.

Bài thuộc chương **Toán chuyển động** của **GAME_UNITY**: phát triển trò chơi bằng Unity với Scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm ở đây là hình học biến đổi tọa độ và thiết kế đầu vào có thể sử dụng cho cả chuột và cảm ứng, không phải toàn bộ hệ điều khiển nhân vật.

## 1. Mục tiêu và mô hình tư duy

Sau bài học, bạn có thể:

1. Phân biệt tọa độ **screen**, **viewport** và **world**, đặc biệt với camera perspective/orthographic.
2. Dùng `Camera.ScreenPointToRay` để tạo tia từ một pixel, rồi lấy điểm tương tác bằng `Physics.Raycast` hoặc giao của ray với `Plane`.
3. Chọn phương án phù hợp với game **3D có Collider**, **đặt vật thể lên mặt phẳng**, hoặc **game 2D có Collider2D**.
4. Nhận tọa độ từ chuột và từng ngón tay qua **Unity Input System**, tránh nhầm số ngón với tọa độ và bỏ qua thao tác chạm lên UI.
5. Xử lý lựa chọn camera trong split-screen, raycast layer/trigger, giới hạn khoảng cách và vòng đời Scene.
6. Tự kiểm tra phép chiếu bằng ví dụ số, test C# và bài thực hành trên Scene.

Luồng xử lý chuẩn:

~~~text
Mouse.position / Touch.screenPosition
                 |
                 v
        Pixel màn hình (x, y)
                 |
                 v
        Camera.ScreenPointToRay
                 |
                 v
          Ray (origin, direction)
                 |
       +---------+-----------+
       |                     |
       v                     v
Physics.Raycast          Plane.Raycast
3D Collider              Mặt phẳng toán học
       |                     |
       v                     v
RaycastHit.point         ray.GetPoint(distance)
       +----------+----------+
                  |
                  v
        Điểm world để chọn/đặt
~~~

**Điểm mấu chốt:** pixel chỉ định một **hướng nhìn qua camera**; một điểm world cụ thể chỉ xác định được khi biết **độ sâu** hoặc **hình học/bề mặt giao cắt**.

## 2. Các hệ tọa độ cần phân biệt

| Hệ tọa độ | Giá trị và gốc | API thường dùng |
| --- | --- | --- |
| **Screen space** | Pixel; trong API camera/input của Unity, gốc thường ở góc **trái dưới**, X sang phải, Y lên trên. | `Mouse.current.position`, `Touch.screenPosition`, `Screen.width`, `Screen.height` |
| **Viewport space** | Tọa độ chuẩn hóa theo khung nhìn camera: trái dưới (0,0), phải trên (1,1). | `Camera.ScreenToViewportPoint` |
| **World space** | Hệ tọa độ chung của Scene (X,Y,Z), đơn vị phụ thuộc quy ước dự án. | `Transform.position`, `RaycastHit.point` |
| **Local space** | Hệ tọa độ tương đối với Transform cha hoặc đối tượng. | `Transform.InverseTransformPoint` |
| **UI local space** | Hệ 2D theo `RectTransform`, anchor/pivot/canvas. | `RectTransformUtility.ScreenPointToLocalPointInRectangle` |

Ví dụ một camera chiếm toàn màn hình **1920 × 1080 pixel**:

- Pixel `(960, 540)` nằm gần chính giữa màn hình; viewport tương ứng `(0,5; 0,5)`.
- Pixel `(0, 0)` ở góc trái dưới; `(1920, 1080)` tương ứng mép phải trên theo kích thước biểu diễn.
- Điểm world `(960, 540, 0)` **không phải** điểm được nhìn thấy ở pixel giữa. World space không có đơn vị pixel.

Khi camera chỉ chiếm một vùng `pixelRect` của màn hình (split-screen), cách chuẩn hóa phải tính từ **vùng camera**, không nhất thiết từ `Screen.width` và `Screen.height`:

\[
u=\frac{x-x_0}{w},\qquad v=\frac{y-y_0}{h}
\]

Trong đó `(x0, y0)` là góc dưới trái và `(w, h)` là kích thước pixel của khung camera. `Camera.ScreenToViewportPoint` thực hiện phép đổi tương ứng. Những điểm có `u` hay `v` ngoài [0,1] nằm ngoài vùng camera đó.

### Perspective so với orthographic

- **Perspective camera:** các ray ứng với các pixel khác nhau thường **tỏa ra** theo hình nón/tầm nhìn; vật ở xa trông nhỏ hơn. Tia bắt đầu gần mặt phẳng near clip của camera.
- **Orthographic camera:** các ray gần như **song song** nhau, còn vị trí gốc tia thay đổi theo pixel. Kích thước vật trên màn hình không giảm theo khoảng cách theo cách của perspective.

Cả hai đều dùng được `ScreenPointToRay`. Không cần tự viết công thức FOV/aspect ratio trừ khi nghiên cứu phép chiếu hoặc xây một hệ camera đặc biệt.

## 3. ScreenPointToRay và tương tác với Collider 3D

Các thành phần của một tia:

\[
\mathbf{r}(t)=\mathbf{o}+t\mathbf{d},\quad t\ge0
\]

`o` là gốc tia, `d` là hướng. Khi tia chạm một Collider 3D, `Physics.Raycast` có thể trả `RaycastHit` chứa **điểm va chạm**, normal, Collider và khoảng cách.

~~~csharp
Vector2 screen = new Vector2(600f, 400f);
Ray ray = sceneCamera.ScreenPointToRay(
    new Vector3(screen.x, screen.y, 0f));

if (Physics.Raycast(
        ray,
        out RaycastHit hit,
        300f,
        interactableLayers,
        QueryTriggerInteraction.Ignore))
{
    Vector3 worldPoint = hit.point;
    Vector3 surfaceNormal = hit.normal;
    Collider selectedCollider = hit.collider;
}
~~~

Đây là đoạn mã minh họa **trong một phương thức** đã có `sceneCamera` và `interactableLayers`. Cần cấu hình LayerMask trong Inspector nếu dùng script đầy đủ ở mục 7.

**Phân biệt kết quả:**

- `hit.point` là vị trí chạm **trên bề mặt Collider**, hữu ích để đặt hiệu ứng, điểm chọn hoặc vị trí bắn trúng.
- `hit.collider.transform.position` là **gốc Transform** của đối tượng có Collider, không nhất thiết là điểm người chơi chạm.
- `hit.normal` là hướng pháp tuyến bề mặt; có thể dùng để xoay marker nằm theo mặt dốc.
- `hit.distance` là khoảng cách dọc ray từ origin đến điểm giao; phù hợp giới hạn tầm tương tác.

Một `MeshRenderer` nhìn thấy trong Scene **không tự có Collider**. Nếu chưa gắn BoxCollider, SphereCollider, MeshCollider hoặc Collider 3D phù hợp, `Physics.Raycast` sẽ không chọn được vật thể đó. Ngược lại, raycast dựa trên **hình Collider**, không phải lúc nào cũng khớp chi tiết của mesh hiển thị.

### LayerMask, trigger và đối tượng bị che

Khi thiết kế tính năng chọn vật thể, nên tạo layer như `Interactable` và cấu hình `LayerMask` chỉ chọn layer đó. Tránh raycast không lọc qua mọi Collider rồi dùng tên đối tượng để đoán ý nghĩa.

Hai quyết định cần làm rõ:

1. **Có cho tia chạm trigger không?** `QueryTriggerInteraction.Ignore` bỏ trigger; `Collide` cho phép; `UseGlobal` dùng thiết lập physics chung.
2. **Đối tượng không tương tác có chặn việc chọn phía sau không?** Raycast chỉ qua layer `Interactable` có thể bỏ qua tường nằm trên layer khác và chọn rương phía sau. Nếu cần tính **che khuất**, trước tiên raycast qua layer có khả năng che rồi xét hit gần nhất, hoặc xử lý danh sách hit theo chính sách thiết kế.

Với `RaycastHit`, kết quả mặc định chỉ là vật được chọn theo truy vấn gần nhất; không dựa vào `GameObject` đang nằm ở vị trí nào trong Hierarchy. `GetComponentInParent<T>()` giúp tìm script tương tác đặt trên cha khi Collider nằm ở GameObject con.

## 4. Chiếu lên mặt phẳng khi không có Collider

Đặt quân cờ trên sàn phẳng Y = 0, kéo một marker trên mặt đất hoặc chỉ cần biết điểm ray đi qua một độ cao cụ thể **không bắt buộc có Plane Collider**. `UnityEngine.Plane` là cấu trúc toán học biểu diễn một mặt phẳng vô hạn.

Với mặt phẳng có một điểm `p0` và pháp tuyến đơn vị `n`, điểm giao giữa ray `o + td` và mặt phẳng thỏa:

\[
t=\frac{\mathbf{n}\cdot(\mathbf{p}_0-\mathbf{o})}
        {\mathbf{n}\cdot\mathbf{d}}
\]

Nếu mẫu số bằng 0, ray **song song** với mặt phẳng: không có giao duy nhất. Nếu `t < 0`, giao nằm **phía sau gốc tia** và thường không phải mục tiêu bấm hợp lệ.

Tạo file **`WorldPointerMath.cs`**:

~~~csharp
using UnityEngine;

public static class WorldPointerMath
{
    // Tìm giao của ray với mặt phẳng ngang world Y = groundY.
    public static bool TryPointOnHorizontalPlane(
        Ray ray, float groundY, out Vector3 worldPoint)
    {
        worldPoint = Vector3.zero;

        if (float.IsNaN(groundY) || float.IsInfinity(groundY))
        {
            return false;
        }

        Plane plane = new Plane(
            Vector3.up, new Vector3(0f, groundY, 0f));

        if (!plane.Raycast(ray, out float distance) ||
            distance < 0f)
        {
            return false;
        }

        worldPoint = ray.GetPoint(distance);
        return true;
    }
}
~~~

Ví dụ tính bằng tay:

~~~text
Ray.origin    = (2, 10, -3)
Ray.direction = (0, -1, 0)  // hướng xuống
Mặt phẳng: world Y = 0
=> t = 10
=> worldPoint = (2, 0, -3)
~~~

Đổi thành mặt phẳng Y = 2 sẽ cho `(2, 2, -3)` với `t = 8`. Nếu tia đi ngang theo hướng `(1,0,0)` từ Y = 10, nó song song mặt phẳng Y = 0 và hàm trả `false`. Nếu tia hướng **lên trên** từ Y = 10, giao Y = 0 nằm phía sau ray và cũng phải bị từ chối.

**Ưu/nhược điểm:** `Plane.Raycast` nhẹ, dễ kiểm thử và không yêu cầu Collider; nhưng nó chỉ tìm giao trên **mặt phẳng giả định**, không theo địa hình gồ ghề hay vật thể cản đường. Nếu muốn vị trí đặt quân **trên bề mặt Terrain**, dùng physics raycast lên Collider của Terrain hoặc cơ chế lấy chiều cao địa hình thích hợp.

## 5. Tại sao ScreenToWorldPoint không thể tự tìm điểm chạm?

`Camera.ScreenToWorldPoint` nhận `(screenX, screenY, depth)` và trả một điểm thế giới ở **độ sâu do bạn cung cấp**. Giá trị `depth` là khoảng cách dọc hướng nhìn/tọa độ camera, **không phải world Z hoặc khoảng cách từ pixel đến mặt đất**.

~~~csharp
Vector3 world = sceneCamera.ScreenToWorldPoint(
    new Vector3(screenX, screenY, distanceFromCamera));
~~~

Đối với camera perspective nhìn nghiêng xuống sàn, đặt `distanceFromCamera = 0f` không tự cho điểm trên Y = 0. Truyền `transform.position.z` của vật thể đang chọn cũng không đúng nếu camera quay hoặc mặt phẳng không vuông góc hướng nhìn.

`ScreenToWorldPoint` hợp lý khi **đã biết depth mong muốn**. Ví dụ game 2D với camera ở `(0,0,-10)` nhìn về +Z và gameplay nằm trên mặt phẳng world Z = 0, khoảng cách depth tương ứng là 10:

~~~csharp
// Ví dụ chỉ đúng với camera và mặt phẳng đã mô tả.
Vector3 pointOn2DPlane = sceneCamera.ScreenToWorldPoint(
    new Vector3(screenX, screenY, 10f));
~~~

Trong trường hợp tổng quát, ray + giao mặt phẳng hoặc raycast Collider **giải quyết trực tiếp bài toán hình học**, ít giả định hơn.

## 6. Chuột và cảm ứng: cùng tọa độ screen, khác vòng đời input

Tọa độ của chuột và cảm ứng đều có thể đưa qua cùng hàm `Camera.ScreenPointToRay`; khác biệt nằm ở **cách phát hiện sự kiện**.

| Đầu vào | Ví dụ Unity Input System | Cách xử lý |
| --- | --- | --- |
| Nhấn chuột trái | `Mouse.current.leftButton.wasPressedThisFrame` | Chọn một điểm khi nhấn; giữ/nhả dùng trạng thái nút riêng |
| Vị trí chuột | `Mouse.current.position.ReadValue()` | `Vector2` đơn vị pixel screen |
| Ngón tay bắt đầu chạm | `EnhancedTouch.Touch.phase == TouchPhase.Began` | Chọn điểm tại `screenPosition` |
| Ngón tay kéo | `TouchPhase.Moved` hoặc `Stationary` | Theo dõi **cùng touchId** nếu đang kéo vật thể |
| Ngón tay nhấc/huỷ | `TouchPhase.Ended` hoặc `Canceled` | Kết thúc thao tác và dọn trạng thái kéo |

Một số khác biệt thực tế:

- **Touch ID** định danh một lần chạm, **không phải** tọa độ hay Player ID; với đa chạm, cần theo dõi ngón tay đã bắt đầu thao tác.
- Không mặc định `touches[0]` luôn là cùng một ngón qua mọi frame. Với thao tác kéo, lưu `touchId` của ngón bắt đầu rồi tìm đúng nó.
- Nếu mô phỏng chuột từ cảm ứng cũng được bật, phải tránh **nhận một tap hai lần** qua hai đường input.
- Bề mặt UI có thể nhận input trước gameplay; cần chặn chọn world nếu điểm nhấn nằm trên UI.
- Với game nhiều camera hoặc split-screen, chọn đúng camera của người chơi thay vì luôn lấy `Camera.main`.

### Chọn nguồn input

Bài thực hành dùng **Input System package** (namespace `UnityEngine.InputSystem`), với `EnhancedTouchSupport` để đọc các ngón tay. Cần cài Input System trong Package Manager và bật **Input System Package (New)** hoặc **Both** trong cấu hình Input Handling thích hợp.

Nếu dự án dùng **Legacy Input Manager**, các tương đương cơ bản là `Input.mousePosition`, `Input.GetMouseButtonDown(0)`, `Input.touchCount`, `Input.GetTouch(index)` và `TouchPhase.Began` thuộc API cũ. Chúng vẫn cung cấp tọa độ screen để dùng chung với hàm chuyển world, nhưng đừng trộn hai luồng cập nhật trong cùng bộ xử lý mà không có chính sách tránh sự kiện trùng.

## 7. Ví dụ hoàn chỉnh: chạm để chọn vật thể hoặc đặt marker

Ta xây dựng một thành phần xử lý:

1. Nhận **nhấn chuột** hoặc **touch Began**.
2. Bỏ qua nhấn ngoài khung camera và vùng UI của Unity UI (`GraphicRaycaster`).
3. Raycast vào các Collider của layer `Interactable`; nếu hit, gọi `WorldClickTarget`.
4. Nếu không hit, chiếu ray xuống mặt phẳng ngang để đặt marker.

### 7.1. Component tương tác đặt trên đối tượng 3D

Tạo file **`WorldClickTarget.cs`**:

~~~csharp
using UnityEngine;

public sealed class WorldClickTarget : MonoBehaviour
{
    public void Interact(Vector3 hitWorldPoint)
    {
        Debug.Log(
            $"Đã chọn {name} tại {hitWorldPoint}",
            this);
    }
}
~~~

Gắn nó lên GameObject `TreasureChest` có Collider hoặc lên cha của các GameObject con mang Collider. Đặt Collider và các phần cần raycast vào layer `Interactable`. Đừng nhầm layer với **Tag**: `LayerMask` dùng Layer, không dùng Tag.

### 7.2. Component đọc pointer và thực hiện phép chiếu

Tạo file **`WorldPointerInteractor.cs`**:

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.EnhancedTouch;
using UnityEngine.UI;
using ETouch = UnityEngine.InputSystem.EnhancedTouch.Touch;

public sealed class WorldPointerInteractor : MonoBehaviour
{
    [SerializeField] private Camera sceneCamera;
    [SerializeField] private LayerMask interactableLayers;
    [SerializeField, Min(0.01f)] private float maxDistance = 200f;
    [SerializeField] private float groundY;
    [SerializeField] private Transform placementMarker;

    private readonly List<RaycastResult> uiResults =
        new List<RaycastResult>(8);

    private void Awake()
    {
        if (sceneCamera == null)
        {
            sceneCamera = Camera.main;
        }
    }

    private void OnEnable()
    {
        EnhancedTouchSupport.Enable();
    }

    private void OnDisable()
    {
        EnhancedTouchSupport.Disable();
    }

    private void Update()
    {
        // Nếu có touch, không đọc chuột giả lập cho cùng lượt chạm.
        bool hasActiveTouch = false;

        foreach (var touch in ETouch.activeTouches)
        {
            hasActiveTouch = true;
            if (touch.phase == UnityEngine.InputSystem.TouchPhase.Began)
            {
                HandlePointerDown(touch.screenPosition);
            }
        }

        if (hasActiveTouch)
        {
            return;
        }

        if (Mouse.current != null &&
            Mouse.current.leftButton.wasPressedThisFrame)
        {
            HandlePointerDown(Mouse.current.position.ReadValue());
        }
    }

    private void HandlePointerDown(Vector2 screenPosition)
    {
        if (sceneCamera == null ||
            !sceneCamera.pixelRect.Contains(screenPosition) ||
            IsOverUnityUi(screenPosition))
        {
            return;
        }

        Ray ray = sceneCamera.ScreenPointToRay(
            new Vector3(screenPosition.x, screenPosition.y, 0f));

        if (Physics.Raycast(
                ray, out RaycastHit hit, maxDistance,
                interactableLayers, QueryTriggerInteraction.Ignore))
        {
            WorldClickTarget target =
                hit.collider.GetComponentInParent<WorldClickTarget>();

            if (target != null)
            {
                target.Interact(hit.point);
            }

            // Một Collider trúng layer được chọn sẽ chặn đặt marker.
            return;
        }

        if (WorldPointerMath.TryPointOnHorizontalPlane(
                ray, groundY, out Vector3 point))
        {
            if (placementMarker != null)
            {
                placementMarker.position = point;
            }

            Debug.Log($"Điểm world trên mặt phẳng: {point}", this);
        }
    }

    private bool IsOverUnityUi(Vector2 screenPosition)
    {
        if (EventSystem.current == null)
        {
            return false;
        }

        // Truy vấn UI ngay tại pixel nhận được; không dựa vào
        // pointerId từ một phiên/ngón tay khác.
        var pointer = new PointerEventData(EventSystem.current)
        {
            position = screenPosition
        };

        uiResults.Clear();
        EventSystem.current.RaycastAll(pointer, uiResults);

        foreach (RaycastResult result in uiResults)
        {
            if (result.module is GraphicRaycaster)
            {
                return true;
            }
        }

        return false;
    }
}
~~~

**Vì sao truy vấn UI bằng `EventSystem.RaycastAll`?** Đoạn mã minh họa kiểm tra trực tiếp tọa độ screen đối với **Unity UI dùng GraphicRaycaster**. Nó không dựa vào ánh xạ `touchId` thành pointer ID cụ thể của `InputSystemUIInputModule`. Nếu dự án dùng UI Toolkit hoặc giao diện/custom raycaster khác, cần bổ sung bộ lọc chặn thao tác phù hợp. Thao tác click mới tạo một `PointerEventData`; không nên lặp truy vấn UI và cấp phát như vậy mỗi frame khi người chơi không nhấn.

**Lưu ý về ownership của Enhanced Touch:** `EnhancedTouchSupport.Enable/Disable` được dùng theo vòng đời component; các hệ thống khác trong game cũng có thể sử dụng Enhanced Touch. Một hệ quản lý input tập trung sẽ giúp tránh nhiều component độc lập tự quyết định vòng đời tính năng. `ETouch.activeTouches` là danh sách các lần chạm đang được Input System theo dõi; mã demo chỉ xử lý `Began`, **không phải** bộ xử lý kéo/đa chạm hoàn chỉnh.

**Lưu ý về va chạm:** raycast 3D chỉ nhận Collider trên layer đã chọn và theo quy tắc trigger ở trên. Nếu có tường không nằm trong mask, tia có thể chọn vật sau tường. Muốn chặn đường nhìn theo mesh/tường, cần thêm chính sách occlusion thay vì chỉ chọn layer tương tác.

### 7.3. Tạo Scene thử nghiệm

1. Tạo Scene 3D, đặt một camera nhìn nghiêng xuống khu vực Y = 0; gán camera này vào `sceneCamera`.
2. Tạo một Cube/Chest có **BoxCollider** và `WorldClickTarget`, đặt vào layer **Interactable**.
3. Tạo Empty GameObject `InputRoot`, gắn `WorldPointerInteractor`, chọn `interactableLayers = Interactable`, `groundY = 0`.
4. Tạo một Sphere nhỏ hoặc marker hiển thị, gán vào `placementMarker`; marker không cần Collider hoặc nên đặt ở layer không được chọn.
5. Thêm Canvas với Button và GraphicRaycaster, cùng EventSystem được cấu hình với `InputSystemUIInputModule`.
6. Vào Play Mode: click Cube để đọc `hit.point` trong Console; click mặt trống để marker chuyển tới giao điểm của ray với mặt phẳng Y = 0; click Button để xác nhận **không chọn world**.
7. Trên điện thoại có màn hình cảm ứng, chạm cùng các vị trí và kiểm tra không phát sinh hai tương tác do đường touch và mouse.

**Điều kiện:** camera nhìn xuống phù hợp để ray giao mặt phẳng; nếu camera hướng hoàn toàn song song Y = 0, `Plane.Raycast` trả false và marker không di chuyển. `placementMarker.position` là vị trí world; nếu marker thuộc cha có Scale/Rotation bất thường, việc hiển thị của marker vẫn chịu biến đổi theo hierarchy.

## 8. Biến thể cho game 2D

Trong game 2D trên mặt phẳng XY, Collider thường là `Collider2D`, không phải Collider 3D. Vì vậy `Physics.Raycast` **không thay thế được** `Physics2D`. Một cách ngắn để chọn Collider2D từ ray của camera là:

~~~csharp
Vector2 screenPosition = new Vector2(500f, 320f);
Ray ray = sceneCamera.ScreenPointToRay(
    new Vector3(screenPosition.x, screenPosition.y, 0f));

RaycastHit2D hit2D = Physics2D.GetRayIntersection(
    ray, 100f, selectable2DLayers);

if (hit2D.collider != null)
{
    Debug.Log($"2D hit: {hit2D.collider.name}, point: {hit2D.point}");
}
~~~

Các biến `sceneCamera`, `selectable2DLayers` được cấu hình trong script chứa đoạn mã. `Physics2D.GetRayIntersection` phù hợp khi ray của camera cắt các Collider2D. **SpriteRenderer không tự sinh Collider2D**, và `Sorting Layer` của SpriteRenderer không thay thế `LayerMask` của physics. Thứ tự vẽ sprite cũng không mặc định là thứ tự Collider được physics chọn.

Nếu cần **điểm world trên mặt phẳng Z = 0** (không chọn collider), một cách tổng quát hơn việc đoán depth là:

~~~csharp
Ray ray2D = sceneCamera.ScreenPointToRay(
    new Vector3(screenPosition.x, screenPosition.y, 0f));

Plane xyPlane = new Plane(Vector3.forward, Vector3.zero);
if (xyPlane.Raycast(ray2D, out float distance))
{
    Vector3 world2D = ray2D.GetPoint(distance);
    // Có thể dùng world2D.xy để kiểm tra Physics2D.OverlapPoint.
}
~~~

`Physics2D.OverlapPoint(new Vector2(world2D.x, world2D.y), selectable2DLayers)` là lựa chọn khác để xem điểm này nằm trong Collider2D nào. Với nhiều Collider2D chồng nhau, cần quy tắc chọn theo độ sâu hoặc ưu tiên thiết kế, thay vì cho rằng Collider đầu tiên luôn là sprite được nhìn thấy trên cùng.

### UI không phải 2D world

Một button trên Canvas có thể nằm ở screen space, world space hoặc bị chi phối bởi anchor/pivot/Canvas Scaler. Để đổi pixel thành tọa độ **local của một RectTransform**, dùng:

~~~csharp
Camera uiCamera = canvas.renderMode ==
    RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;

if (RectTransformUtility.ScreenPointToLocalPointInRectangle(
        panelRect, screenPosition, uiCamera, out Vector2 localPoint))
{
    // localPoint thuộc hệ tọa độ của panelRect, không phải world XY.
}
~~~

`canvas` và `panelRect` là tham chiếu được gán trong script chứa đoạn mã. Với Canvas ở chế độ Screen Space - Overlay, tham số camera thường là `null`; với chế độ khác, phải chọn đúng camera gắn với Canvas/Pointer event. Không dùng `ScreenToWorldPoint` của camera gameplay để thay thế xử lý layout của UI.

## 9. Kéo và thả: giữ cùng pointer và cùng mặt phẳng

Một lần nhấn chỉ cần một điểm, nhưng thao tác kéo cần **trạng thái qua nhiều frame**. Quy trình đáng tin cậy:

1. **Began/Mouse Down:** kiểm tra UI, chọn Collider; lưu đối tượng được kéo và `touchId` (hoặc loại pointer = mouse).
2. **Moved/Mouse Held:** chỉ đọc **cùng pointer** đã bắt đầu; tạo ray từ vị trí hiện tại rồi giao với mặt phẳng kéo đã chọn.
3. **Ended/Mouse Up/Canceled:** thả đối tượng, xóa ID và tham chiếu; nếu Scene unload hoặc object bị hủy, hủy thao tác.

Nếu mục tiêu phải giữ nguyên độ cao khi kéo, tạo mặt phẳng ngang đi qua **độ cao lúc bắt đầu** thay vì luôn dùng Y = 0:

~~~csharp
float dragHeight = draggedObject.position.y;
Ray dragRay = sceneCamera.ScreenPointToRay(
    new Vector3(screenPosition.x, screenPosition.y, 0f));

if (WorldPointerMath.TryPointOnHorizontalPlane(
        dragRay, dragHeight, out Vector3 nextWorld))
{
    draggedObject.position = nextWorld;
}
~~~

Đoạn mã là phần cập nhật của một controller kéo đã có `draggedObject` và `screenPosition`; **không** tự xử lý chọn đối tượng, touch ID hoặc kết thúc kéo. Nếu kéo trực tiếp một `Rigidbody` động, hãy thiết kế điều khiển theo hệ vật lý (ví dụ truyền mục tiêu cho `FixedUpdate` và dùng phương thức Rigidbody phù hợp) thay vì gán `transform.position` trong mọi frame.

Nếu muốn giữ đúng điểm người chơi đã chạm trên vật thể thay vì kéo tâm vật thể vào con trỏ, hãy lưu **độ lệch world giữa gốc vật thể và điểm hit ban đầu**, rồi cộng độ lệch này vào điểm giao mới. Trường hợp vật thể quay/scale trong lúc kéo cần xác định offset trong local hay world rõ ràng.

## 10. Kiểm thử toán học và tình huống thực tế

Phép giao ray–plane có thể kiểm thử bằng một test **EditMode** không cần Camera hay Scene. Tạo `WorldPointerMathTests.cs` trong test assembly dùng Unity Test Framework/NUnit:

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class WorldPointerMathTests
{
    [Test]
    public void DownwardRay_IntersectsGroundAtExpectedPoint()
    {
        var ray = new Ray(
            new Vector3(2f, 10f, -3f), Vector3.down);

        bool hit = WorldPointerMath.TryPointOnHorizontalPlane(
            ray, 0f, out Vector3 point);

        Assert.IsTrue(hit);
        Assert.That(point.x, Is.EqualTo(2f).Within(0.0001f));
        Assert.That(point.y, Is.EqualTo(0f).Within(0.0001f));
        Assert.That(point.z, Is.EqualTo(-3f).Within(0.0001f));
    }

    [Test]
    public void ParallelAndAwayFacingRays_DoNotHitForwardPlane()
    {
        var parallel = new Ray(
            new Vector3(2f, 10f, -3f), Vector3.right);
        var pointingAway = new Ray(
            new Vector3(2f, 10f, -3f), Vector3.up);

        Assert.IsFalse(WorldPointerMath.TryPointOnHorizontalPlane(
            parallel, 0f, out _));
        Assert.IsFalse(WorldPointerMath.TryPointOnHorizontalPlane(
            pointingAway, 0f, out _));
    }

    [Test]
    public void IntersectHeightTwo_KeepsXZ()
    {
        var ray = new Ray(
            new Vector3(2f, 10f, -3f), Vector3.down);

        Assert.IsTrue(WorldPointerMath.TryPointOnHorizontalPlane(
            ray, 2f, out Vector3 point));

        Assert.That(point.y, Is.EqualTo(2f).Within(0.0001f));
        Assert.That(point.x, Is.EqualTo(2f).Within(0.0001f));
        Assert.That(point.z, Is.EqualTo(-3f).Within(0.0001f));
    }
}
~~~

Với tích hợp camera/physics, cần thêm **PlayMode** hoặc thử Scene thật: cùng pixel nhưng camera đổi vị trí/hướng sẽ cho ray khác; Collider cần tồn tại; `EventSystem` phải xử lý UI; raycast layer phải chọn đúng vật thể. Các phép thử này không thể được thay thế hoàn toàn bằng test `Plane` thuần.

### Bài thực hành tổng hợp

Thiết lập một Scene 3D có camera nhìn nghiêng xuống mặt phẳng Y = 0, Cube có Collider ở layer `Interactable`, marker không có Collider và một nút UI. Sau đó:

| Lượt thử | Thao tác | Hãy dự đoán trước |
| --- | --- | --- |
| A | Click chính giữa Cube | `hit.point` hay `transform.position` xuất hiện trong log? |
| B | Click vị trí trống nằm trong camera | Marker nằm trên mặt phẳng nào? |
| C | Click nút UI ở phía trước Cube | Có nên chọn Cube không? |
| D | Đổi camera thành orthographic | Có còn dùng được `ScreenPointToRay` không? |
| E | Đặt camera nhìn song song mặt phẳng Y = 0 | `Plane.Raycast` có luôn tìm được điểm không? |
| F | Chạm hai ngón và thử kéo một vật thể | Vì sao cần lưu ID của ngón bắt đầu? |
| G | Chia màn hình cho hai camera | Có nên dùng `Camera.main` cho cả hai người chơi không? |

**Tự đối chiếu:**

- **A:** `Physics.Raycast` cung cấp `hit.point` trên Collider; đây không phải mặc nhiên là gốc Transform.
- **B:** giao với mặt phẳng **world Y = 0**, không phải điểm có Z cố định hay mặt địa hình gồ ghề.
- **C:** theo chính sách bài thực hành, khi pointer nằm trên Unity UI, **không gọi tương tác world**.
- **D:** có; ray orthographic song song nhau nhưng khác origin, camera vẫn tạo ray được.
- **E:** không; tia song song mặt phẳng không có giao duy nhất.
- **F:** nhiều ngón có vị trí khác nhau, thứ tự phần tử trong danh sách không đại diện cố định cho cùng một lần chạm.
- **G:** không; phải dùng camera của viewport/người chơi tương ứng và kiểm tra `pixelRect` trước khi tương tác.

## 11. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Click vào vật nhưng world point nhảy xa | Dùng pixel như world X/Y hoặc `ScreenToWorldPoint` với depth tùy ý | Dùng ray + Collider/Plane, kiểm tra camera và mặt phẳng |
| Click không thấy hit | Mesh không có Collider, LayerMask sai, ray ngoài viewport hoặc maxDistance quá ngắn | Kiểm tra Collider, mask, camera và vẽ ray bằng `Debug.DrawRay` |
| Tương tác xảy ra xuyên qua tường | Mask chỉ chứa Interactable, tường không chặn truy vấn | Thiết kế raycast che khuất hoặc kiểm tra hit gần nhất của các lớp cản |
| Chạm UI vẫn làm nhân vật đặt quân | Không chặn input trước khi chọn world | Raycast UI theo pixel, định nghĩa vùng nhận pointer |
| Một tap tạo hai lần chọn | Touch và simulated mouse cùng được xử lý | Ưu tiên touch khi có touch, tránh đọc đường mouse giả lập cùng frame |
| Kéo sai ngón tay khi đa chạm | Luôn lấy touch ở index 0 | Lưu `touchId` lúc Began, theo dõi cùng touch tới Ended/Canceled |
| Nhấn ở vùng người chơi khác vẫn chọn vật | Dùng camera toàn màn hình hoặc sai `pixelRect` | Chọn camera theo người chơi và chặn pixel ngoài viewport |
| Chọn sprite 2D bằng `Physics.Raycast` thất bại | Collider là `Collider2D` | Dùng `Physics2D.GetRayIntersection`/`OverlapPoint` |
| Marker chạy trên mặt phẳng giả, không theo đồi dốc | Dùng Plane Y = 0 dù mặt đất có địa hình | Raycast Collider địa hình hoặc lấy height theo hệ terrain |
| Marker va chạm bị tự chọn thay vì điểm sau nó | Marker có Collider nằm trong layer chọn | Đổi layer, tắt Collider hoặc bỏ nó khỏi mask |
| Kết quả sai sau di chuyển nhiều collider | Query physics và Transform chưa đồng bộ ở thời điểm gọi | Cập nhật theo vòng đời physics phù hợp; kiểm tra thời điểm đồng bộ Transform/physics |
| FPS tụt khi liên tục truy vấn điểm | Raycast nhiều lần hoặc cấp phát/UI search mỗi frame không cần thiết | Chỉ raycast khi có input, cache Camera và LayerMask; đo Unity Profiler trên thiết bị đích |

## 12. Quy tắc chọn phương pháp

- **Chọn Collider 3D:** `Camera.ScreenPointToRay` + `Physics.Raycast`, lấy `RaycastHit.point` khi cần bề mặt vật thể thật.
- **Chọn mặt phẳng đặt đồ:** `ScreenPointToRay` + `Plane.Raycast` + `Ray.GetPoint` khi mặt phẳng do thiết kế quy định.
- **Game 2D:** dùng `Physics2D.GetRayIntersection` hoặc chiếu lên mặt phẳng XY rồi `Physics2D.OverlapPoint`; đừng trộn Collider3D/Collider2D.
- **Đã biết depth theo camera:** `ScreenToWorldPoint` có thể phù hợp, nhưng không tự tìm bề mặt.
- **Cảm ứng và kéo:** dùng screen position, touch phase/touch ID, UI blocking và đúng camera; phân biệt thao tác bắt đầu với việc cập nhật liên tục.
- **Scene/prefab:** lưu camera, marker, layer và đối tượng tương tác bằng tham chiếu rõ ràng; khi unload Scene hoặc hủy object đang kéo, phải hủy state tương tác.
- **Hiệu năng:** truy vấn theo sự kiện hoặc tần suất cần thiết, tránh cấp phát không cần thiết và đo bằng **Unity Profiler** trên thiết bị phát hành.

## Ghi nhớ

**Vị trí chuột hoặc cảm ứng là pixel trên màn hình, chưa phải điểm trong thế giới.** Dùng **camera đúng** để tạo `ScreenPointToRay`, rồi tìm giao với **Collider** bằng physics raycast hoặc **mặt phẳng toán học** bằng `Plane.Raycast`. Trong game 2D dùng API `Physics2D`; với UI dùng phép đổi tọa độ của `RectTransform` thay vì đoán world point. Khi xử lý touch, kiểm tra phase, giữ touch ID qua thao tác kéo, chặn vùng UI và chọn camera theo viewport. Những bước này giúp tương tác chính xác, dễ kiểm thử và hoạt động ổn định trên nhiều thiết bị.
