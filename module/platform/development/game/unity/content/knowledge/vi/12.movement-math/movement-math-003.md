# Phân biệt tọa độ world, local, screen và viewport

Trong Unity, cùng một GameObject có thể được mô tả bằng **nhiều hệ tọa độ**. Một viên đạn có vị trí trong thế giới, một họng súng có vị trí **tương đối với nhân vật**, một biểu tượng khóa mục tiêu có vị trí **theo pixel trên màn hình**, còn một điểm ngắm cố định ở giữa màn hình có thể được mô tả bằng **viewport (0.5, 0.5)**. Nếu trộn các hệ này, nhân vật có thể xuất hiện sai vị trí sau khi đổi parent, HUD lệch khi đổi độ phân giải hoặc vật thể được tạo ở một điểm không nằm dưới con trỏ chuột.

Bài thuộc chương **Toán chuyển động** của **GAME_UNITY**, trong bối cảnh phát triển và phát hành game Unity: tổ chức Scene, GameObject và Prefab, lập trình C# với `MonoBehaviour`, kết hợp vật lý, hình ảnh, âm thanh và kiểm thử trên thiết bị đích. Trọng tâm là hiểu **world, local, screen, viewport** và chuyển đổi giữa các hệ bằng `Transform`, `Camera` và những API liên quan.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **world space** (tọa độ toàn cục), **local space** (tọa độ tương đối), **screen space** (tọa độ pixel) và **viewport space** (tọa độ chuẩn hóa theo khung nhìn Camera).
- Giải thích sự khác nhau giữa `Transform.position`, `localPosition`, `rotation`, `localRotation` và quan hệ parent–child.
- Chuyển đổi điểm bằng `Transform.TransformPoint`/`InverseTransformPoint`, và phân biệt chuyển đổi **điểm**, **hướng** và **vector**.
- Đọc kết quả `Camera.WorldToScreenPoint`/`WorldToViewportPoint`, nhận biết tọa độ nằm ngoài màn hình và phía sau Camera.
- Chuyển screen/viewport về world bằng **độ sâu camera phù hợp** hoặc **raycast**, tránh nhầm z trên màn hình với trục z thế giới.
- Chọn API chính xác khi thao tác với HUD/UI, con trỏ chuột, điểm spawn, Camera và vật thể trong Scene.
- Thực hành một Scene Unity có parent xoay/scale, công cụ quan sát bốn hệ tọa độ và nút đặt marker lên mặt phẳng từ viewport.
- Chẩn đoán các lỗi thường gặp khi đổi parent, đổi độ phân giải, chuyển góc Camera hoặc dùng tọa độ của UI.

## 2. Bốn hệ tọa độ trên cùng một màn chơi

| Hệ tọa độ | Gốc/đơn vị | Bị ảnh hưởng bởi | Ví dụ |
| --- | --- | --- | --- |
| **World** | Gốc thế giới `(0, 0, 0)`; đơn vị thế giới Unity, thường được quy ước tương ứng mét trong mô phỏng vật lý. | Vị trí/hướng của vật thể trong Scene. | Player tại `(12, 1, -5)`. |
| **Local** | Gốc tại **parent hoặc một Transform tham chiếu**; đơn vị theo hệ trục của Transform đó. | Position, Rotation và Scale của các cấp cha. | Muzzle tại `(0, 0.3, 1.2)` so với Weapon. |
| **Screen** | Tọa độ màn hình theo **pixel**; với nhiều API Camera/Input, gốc `(0, 0)` ở góc **dưới trái**. | Kích thước vùng render, Camera, aspect ratio, camera viewport/pixelRect. | Con trỏ tại pixel `(960, 540)`. |
| **Viewport** | Trục x/y **chuẩn hóa theo khung nhìn Camera**; `(0,0)` dưới trái, `(1,1)` trên phải của viewport. | Camera và vùng hiển thị Camera, không phụ thuộc trực tiếp số pixel. | Tâm khung nhìn `(0.5, 0.5)`. |

**Không có một tọa độ “đúng nhất” cho mọi việc.** Hệ thích hợp phụ thuộc câu hỏi: vật thể đang ở đâu trong Scene, lệch bao nhiêu so với cha, hiện ở pixel nào, hay nằm tại tỷ lệ nào của khung nhìn.

```mermaid
flowchart LR
    L["Local point<br/>tương đối Transform"] -->|"TransformPoint"| W["World point<br/>tọa độ Scene"]
    W -->|"WorldToScreenPoint"| S["Screen point<br/>pixel x/y + depth"]
    W -->|"WorldToViewportPoint"| V["Viewport point<br/>x/y chuẩn hóa + depth"]
    W -->|"InverseTransformPoint"| L
    S -->|"ScreenToViewportPoint"| V
    V -->|"ViewportToScreenPoint"| S
    S -.->|"ScreenPointToRay + giao mặt phẳng"| W
    V -.->|"ViewportPointToRay + giao mặt phẳng"| W
```

Hai nhánh chấm từ screen/viewport về world cần **thông tin bổ sung**, chẳng hạn một độ sâu, bề mặt va chạm hoặc mặt phẳng. Một điểm 2D trên màn hình tương ứng **cả một tia trong không gian**, không tự xác định một điểm world duy nhất.

## 3. World space: vị trí trong toàn Scene

**World space** dùng hệ trục chung của Scene. Trong một dự án 3D Unity, bạn thường gặp:

- Trục **X**: ngang; hướng `Vector3.right` là `(1, 0, 0)`.
- Trục **Y**: lên; hướng `Vector3.up` là `(0, 1, 0)`.
- Trục **Z**: trước theo trục toàn cục; hướng `Vector3.forward` là `(0, 0, 1)`.

Ví dụ:

```csharp
using UnityEngine;

public sealed class WorldPositionExample : MonoBehaviour
{
    private void Start()
    {
        Vector3 worldPosition = transform.position;
        Debug.Log("World position: " + worldPosition, this);

        // Di chuyển chính GameObject tới tọa độ world này.
        transform.position = new Vector3(4f, 1f, -2f);
    }
}
```

`Transform.position` luôn đại diện cho vị trí **trong world**, kể cả GameObject nằm dưới nhiều cấp parent. Khi GameObject không có parent, `position` và `localPosition` thường trùng nhau.

### 3.1. Vị trí world không phải lúc nào cũng giống vị trí hiển thị

Hai GameObject ở cùng tọa độ world có thể có vị trí screen khác nhau khi dùng **hai Camera khác nhau**. Một GameObject nằm xa Camera hoặc phía sau Camera có thể không hiển thị mặc dù `Transform.position` hoàn toàn hợp lệ.

World space không phụ thuộc độ phân giải màn hình, nhưng **hình ảnh chiếu ra màn hình** còn phụ thuộc vị trí/hướng Camera, trường nhìn (FOV), loại chiếu, near/far clipping và khung hiển thị.

### 3.2. World forward và local forward

Hai biểu thức sau không luôn giống nhau:

```csharp
Vector3 globalForward = Vector3.forward; // Trục Z dương toàn cục.
Vector3 objectForward = transform.forward; // Hướng trục Z của vật thể trong world.
```

Khi GameObject quay 90° quanh trục Y, `transform.forward` đổi theo hướng quay, còn `Vector3.forward` vẫn là `(0, 0, 1)`. Vì vậy:

```csharp
// Đi theo hướng Z toàn cục:
transform.position += Vector3.forward * speed * Time.deltaTime;

// Đi theo hướng trước của chính vật thể, biểu diễn trong world:
transform.position += transform.forward * speed * Time.deltaTime;
```

`speed` ở đây là một biến tốc độ đã khai báo trong script thực tế. Hai dòng là **hai lựa chọn khác nhau**, không phải mã cần chạy cùng lúc.

## 4. Local space: tọa độ tương đối với parent

Khi một GameObject nằm dưới parent, `Transform.localPosition` của nó được mô tả trong **hệ tọa độ của parent trực tiếp**, không phải trong world.

Ví dụ Hierarchy:

```text
PlayerRoot
└── WeaponPivot
    └── Muzzle
```

- `Muzzle.localPosition`: vị trí của Muzzle **so với WeaponPivot**.
- `Muzzle.position`: vị trí Muzzle **trong toàn Scene**.
- `WeaponPivot.localPosition`: vị trí của WeaponPivot **so với PlayerRoot**.

Nếu PlayerRoot chạy về phía trước, cả WeaponPivot và Muzzle cũng thay đổi world position, trong khi các local position có thể giữ nguyên.

### 4.1. Công thức ý tưởng

Với một điểm local `p` và ma trận biến đổi của parent `M`:

\[
\mathbf{p}_{world} = \mathbf{M}_{parent}\,\mathbf{p}_{local},
\qquad
\mathbf{p}_{local} = \mathbf{M}_{parent}^{-1}\,\mathbf{p}_{world}.
\]

Trong Unity, việc áp dụng ma trận vị trí, xoay và tỷ lệ được gói bởi:

```csharp
Transform parent = transform.parent;

if (parent != null)
{
    Vector3 worldFromLocal = parent.TransformPoint(transform.localPosition);
    Vector3 localFromWorld = parent.InverseTransformPoint(transform.position);
}
```

Đối với một GameObject con, `worldFromLocal` thường trùng `transform.position` trong sai số dấu phẩy động. `localFromWorld` thường trùng `transform.localPosition`. Với parent có Scale bằng 0 trên một trục, ma trận biến đổi suy biến và việc tìm nghịch đảo đáng tin cậy không còn được đảm bảo.

### 4.2. Ví dụ số: parent vừa xoay vừa scale

Giả sử:

- Parent có **World Position = (10, 0, 0)**.
- Parent có **Rotation Y = +90°**, khiến trục Z local của nó hướng về X dương world.
- Parent có **Local Scale = (2, 2, 2)** và không có các cấp cha biến đổi khác.
- Child có **Local Position = (0, 0, 2)**.

Phân tích:

1. Vector dịch local `(0,0,2)` chịu scale 2 → `(0,0,4)`.
2. Quay +90° quanh Y → vector world `(4,0,0)`.
3. Cộng world position của parent `(10,0,0)` → child tại **`(14,0,0)`** trong world.

Kết quả:

| Thuộc tính | Giá trị |
| --- | --- |
| `child.localPosition` | `(0, 0, 2)` |
| `child.position` | `(14, 0, 0)` |
| `parent.TransformPoint(child.localPosition)` | `(14, 0, 0)` |
| `parent.InverseTransformPoint(child.position)` | `(0, 0, 2)` |

Chỉ cần thay Rotation hoặc Scale của parent, vị trí world của child sẽ đổi mặc dù `localPosition` vẫn là `(0, 0, 2)`.

### 4.3. `SetParent`: giữ world hay giữ local?

Unity có API:

```csharp
childTransform.SetParent(newParent, true);  // Cố giữ world transform.
childTransform.SetParent(newParent, false); // Giữ các giá trị local khi đổi parent.
```

Khi `worldPositionStays = true`, Unity điều chỉnh local transform để cố bảo toàn world position, rotation, scale khi quan hệ parent thay đổi. Kết quả scale có thể chịu giới hạn khi có xoay kết hợp **non-uniform scale**, vì không phải mọi tổ hợp biến đổi đều biểu diễn hoàn hảo bằng local TRS đơn lẻ.

Khi `worldPositionStays = false`, local transform giữ theo cấu hình của nó dưới parent mới, nên **vị trí world có thể nhảy**. Trước khi reparent một Camera, điểm spawn hay đối tượng VFX, phải quyết định bạn muốn giữ **vị trí trong Scene** hay **độ lệch so với parent**.

### 4.4. `localScale` và `lossyScale`

`Transform.localScale` biểu diễn tỷ lệ **tương đối với parent**. Trong hierarchy có nhiều cấp, world scale thực tế không đơn thuần luôn là một vector dễ biểu diễn, nhất là khi có parent scale không đều kết hợp rotation.

`Transform.lossyScale` cung cấp một giá trị xấp xỉ world scale hữu dụng trong nhiều trường hợp, nhưng không thay thế đầy đủ ma trận biến đổi khi có shear do tổ hợp Transform. Khi cần tính toán chính xác vị trí/vector, ưu tiên `TransformPoint`/`TransformVector` hoặc ma trận phù hợp thay vì tự nhân từng trục scale thiếu kiểm chứng.

## 5. Chuyển đổi **điểm**, **hướng** và **vector** khác nhau

Đây là phần rất quan trọng khi làm chuyển động:

| Loại dữ liệu | Có tính **translation**? | Có tính **rotation**? | Có tính **scale**? | API Transform điển hình |
| --- | --- | --- | --- | --- |
| **Point** (vị trí) | Có | Có | Có | `TransformPoint` / `InverseTransformPoint` |
| **Direction** (hướng đơn vị) | Không | Có | Không | `TransformDirection` / `InverseTransformDirection` |
| **Vector** (độ dời/kích thước) | Không | Có | Có | `TransformVector` / `InverseTransformVector` |

Ví dụ:

```csharp
// Một điểm cách origin local của Weapon 1 đơn vị theo Z:
Vector3 muzzleWorld = weapon.TransformPoint(new Vector3(0f, 0f, 1f));

// Hướng bắn: chỉ chịu rotation, không bị tỷ lệ của Weapon làm méo:
Vector3 shotDirection = weapon.TransformDirection(Vector3.forward);

// Độ dời local: có thể chịu cả tỷ lệ parent:
Vector3 displacement = weapon.TransformVector(new Vector3(0f, 0f, 1f));
```

Trong ví dụ, `weapon` là biến `Transform` đã được gán. Nếu Weapon scale x2, `TransformPoint(0,0,1)` dịch xa hơn khỏi gốc, `TransformVector(0,0,1)` có độ dài 2 (nếu scale đều), nhưng `TransformDirection(Vector3.forward)` không tăng độ dài vì scale.

**Quy tắc thực hành:** hãy xác định thứ bạn cần là **tọa độ điểm**, **hướng** hay **độ dời** trước khi chọn hàm. Dùng `TransformPoint` để đổi một hướng bắn có thể vô tình thêm world position vào kết quả, khiến đạn bay sai hoàn toàn.

## 6. Screen space: tọa độ pixel trên màn hình

Với các API Camera của Unity, **screen space** thường dùng trục:

- **X** tăng từ trái sang phải.
- **Y** tăng từ dưới lên trên.
- **(0, 0)** là góc **dưới trái** vùng màn hình theo quy ước API này.
- `Screen.width` và `Screen.height` biểu thị kích thước render theo pixel trong ngữ cảnh hiện tại.

Giả sử một Camera toàn màn hình hiển thị nội dung trên kích thước **1920 × 1080**:

| Điểm | Screen x | Screen y |
| --- | ---: | ---: |
| Góc dưới trái | 0 | 0 |
| Tâm màn hình | 960 | 540 |
| Góc trên phải | 1920 | 1080 |
| Một phần tư ngang/cao | 480 | 270 |

Giá trị biên `1920` và `1080` biểu thị ranh giới tọa độ liên tục; **không có nghĩa pixel hợp lệ cuối cùng của một mảng ảnh được đánh số 1920/1080**. Khi truy cập mảng pixel theo chỉ số nguyên, phải dùng chỉ số trong giới hạn tương ứng.

### 6.1. `Camera.WorldToScreenPoint`

Để biết một GameObject đang hiện ở pixel nào:

```csharp
Camera cameraToUse = Camera.main; // Camera có tag MainCamera.

if (cameraToUse != null)
{
    Vector3 screenPoint =
        cameraToUse.WorldToScreenPoint(target.position);

    Debug.Log("Screen point: " + screenPoint);
}
```

Biến `target` ở đây là `Transform` đã được gán. Kết quả là **Vector3**, không phải Vector2:

- `screenPoint.x`: tọa độ pixel theo chiều ngang.
- `screenPoint.y`: tọa độ pixel theo chiều dọc.
- `screenPoint.z`: **độ sâu theo trục nhìn của Camera**, tính bằng đơn vị world.

**`screenPoint.z` không phải tọa độ Z trong world.** Với Camera quay nghiêng, một điểm có world Z = 0 vẫn có thể có screen Z dương vì nó nằm trước Camera.

### 6.2. Điểm ngoài màn hình và phía sau Camera

Kết quả của `WorldToScreenPoint` có thể có:

- X hoặc Y nằm ngoài vùng hiển thị của Camera.
- Z âm, cho biết điểm ở **phía sau Camera**.
- Z dương nhưng nằm ngoài khoảng near/far clipping.

Do đó, trước khi dùng kết quả để đặt mũi tên chỉ mục tiêu hoặc icon HUD:

1. Kiểm tra điểm **nằm phía trước Camera** (độ sâu Z dương và phù hợp near clip).
2. Kiểm tra tọa độ x/y có nằm trong **vùng nhìn** không.
3. Nếu nằm ngoài, quyết định **ẩn icon**, **clamp theo viền** hoặc hiển thị dấu chỉ hướng theo quy tắc game.

Một điểm có screen x/y dường như nằm trong màn hình **không đủ** để kết luận nó được Camera nhìn thấy: nó có thể ở phía sau hoặc bị che bởi vật thể khác. Việc kiểm tra *occlusion* cần kiểm tra thêm, ví dụ raycast theo layer hoặc hệ thống visibility phù hợp.

### 6.3. Screen của Camera và GUI không luôn cùng gốc

Các tọa độ màn hình của `Input.mousePosition` (Legacy Input) và `Mouse.current.position.ReadValue()` (Input System package) thường tuân theo quy ước **gốc dưới trái** của màn hình Unity.

Ngược lại, **IMGUI** (`OnGUI`, `GUI.Button`, `Rect`) sử dụng tọa độ giao diện với **gốc trên trái**. Vì vậy, khi vẽ một điểm từ screen space vào GUI, bạn thường cần đổi trục Y:

```csharp
// Điểm nhận từ Camera.WorldToScreenPoint trong screen coordinates:
Vector3 projected = cameraToUse.WorldToScreenPoint(target.position);

// Với OnGUI/IMGUI: gốc Y nằm ở phía trên.
Vector2 guiPosition = new Vector2(
    projected.x,
    Screen.height - projected.y);
```

Đoạn này minh họa **đổi quy ước screen → IMGUI**, chưa xử lý offset kích thước nhãn hoặc trường hợp Camera chỉ chiếm một phần màn hình. Với Canvas UI hiện đại, cần dùng cơ chế `RectTransformUtility` thay vì xem mọi RectTransform như pixel trực tiếp.

## 7. Viewport space: vị trí chuẩn hóa theo Camera

**Viewport space** mô tả x/y theo tỷ lệ trong vùng nhìn của một Camera:

- `(0, 0)`: góc dưới trái viewport.
- `(1, 1)`: góc trên phải viewport.
- `(0.5, 0.5)`: tâm viewport.
- `(0.25, 0.75)`: cách trái 25%, cách dưới 75% trong viewport.

```csharp
Vector3 viewportPoint =
    cameraToUse.WorldToViewportPoint(target.position);
```

Tương tự screen point, thành phần Z trong kết quả **vẫn là độ sâu theo Camera**, không bị chuẩn hóa về 0–1.

### 7.1. Quan hệ screen ↔ viewport

Nếu Camera phủ **toàn bộ màn hình 1920 × 1080**, không có vùng viewport/pixelRect đặc biệt, các ví dụ:

| Screen point (pixel) | Viewport x/y |
| --- | --- |
| `(0, 0)` | `(0, 0)` |
| `(960, 540)` | `(0.5, 0.5)` |
| `(480, 270)` | `(0.25, 0.25)` |
| `(1440, 810)` | `(0.75, 0.75)` |
| `(1920, 1080)` | `(1, 1)` |

Trong trường hợp toàn màn hình này:

\[
u = \frac{x_{screen}}{\mathrm{Screen.width}},
\qquad
v = \frac{y_{screen}}{\mathrm{Screen.height}}.
\]

Nhưng nếu Camera chỉ vẽ vào **một phần màn hình** (split-screen, picture-in-picture, `Camera.rect` hoặc `pixelRect`), công thức chia trực tiếp `Screen.width/height` **không còn là chuyển đổi viewport của Camera đó**. Khi có Camera, ưu tiên:

```csharp
Vector3 viewport =
    cameraToUse.ScreenToViewportPoint(screenPoint);

Vector3 screenAgain =
    cameraToUse.ViewportToScreenPoint(viewport);
```

Hai API trên hiểu vùng hiển thị của Camera tốt hơn so với việc tự quy chuẩn bằng kích thước toàn màn hình. Các thành phần Z được giữ theo ý nghĩa của phép biến đổi tương ứng; hãy kiểm tra độ sâu trong những phép đổi liên quan world.

### 7.2. Viewport nằm ngoài 0–1 có dùng được không?

Có. Ví dụ `(-0.1, 0.5)` là điểm nằm lệch về bên trái viewport, `(1.2, 0.5)` nằm ngoài về bên phải. Giá trị ngoài 0–1 không tự động bị clamp.

Việc kiểm tra x/y trong khoảng `[0,1]` **chỉ là điều kiện nằm trong hình chữ nhật viewport**. Cần xét thêm Z (near/far clipping) và occlusion nếu mục tiêu là biết đối tượng có thực sự nhìn thấy hay không.

### 7.3. Khi nào dùng viewport thay screen?

- **Đặt điểm ngắm** ở tâm Camera: `(0.5, 0.5)`, không cần biết độ phân giải.
- **Camera split-screen:** đặt UI marker hoặc ray dựa vào tỷ lệ trong **viewport của đúng Camera**.
- **Kiểm tra mục tiêu ra khỏi màn hình:** xét tọa độ chuẩn hóa và xây quy tắc chỉ hướng.
- **Tính điểm phát tia:** `Camera.ViewportPointToRay` từ một vị trí tương đối, tránh hard-code pixel.

Viewport tiện cho bố cục **tương đối với Camera**, nhưng không tự thay thế Canvas Scaler/anchors của UI.

## 8. Chuyển world → screen/viewport và ngược lại

### 8.1. Đổi từ world sang màn hình

```csharp
Vector3 world = target.position;
Vector3 screen = cameraToUse.WorldToScreenPoint(world);
Vector3 viewport = cameraToUse.WorldToViewportPoint(world);

if (screen.z > 0f)
{
    Debug.Log($"Screen: {screen}, viewport: {viewport}");
}
```

Mã ví dụ chỉ kiểm tra điểm nằm **trước Camera** một cách sơ bộ. Với kiểm tra thực sự trong khung hình, xét thêm near/far clip, x/y viewport, và việc điểm có bị vật thể khác che không.

### 8.2. Screen → world bằng độ sâu Camera

`Camera.ScreenToWorldPoint` nhận một **Vector3 (x, y, z)**, trong đó Z là **độ sâu theo trục Camera**:

```csharp
Vector3 pixelWithDepth = new Vector3(
    Screen.width * 0.5f,
    Screen.height * 0.5f,
    10f);

Vector3 worldPoint =
    cameraToUse.ScreenToWorldPoint(pixelWithDepth);
```

Điều này có nghĩa là: tìm một điểm trong world chiếu ra **tâm màn hình**, ở mặt phẳng **cách Camera 10 đơn vị theo hướng forward**. Nó **không** có nghĩa "tìm giao điểm với mặt phẳng world Z = 10", cũng không tự tìm vật thể được trỏ tới.

Nếu bạn đã có một world point và muốn **round-trip**:

```csharp
Vector3 originalWorldPoint = target.position;
Vector3 projected = cameraToUse.WorldToScreenPoint(originalWorldPoint);
Vector3 restored = cameraToUse.ScreenToWorldPoint(projected);
```

Với Camera không bị chỉnh giữa hai lệnh, dữ liệu chiếu hợp lệ và sai số số thực thông thường, `restored` sẽ gần `originalWorldPoint` vì **projected.z** giữ độ sâu cần thiết. Nếu bỏ Z và mặc định Z = 0, kết quả **không còn là cùng điểm world**.

### 8.3. Viewport → world cũng cần độ sâu

```csharp
Vector3 worldCenterAtDepth =
    cameraToUse.ViewportToWorldPoint(
        new Vector3(0.5f, 0.5f, 10f));
```

Đó là điểm world ở **tâm viewport**, độ sâu camera 10 đơn vị. Với Camera perspective, thay Z làm thay vị trí world và tỷ lệ phân bố trên mặt phẳng nhìn; với Camera orthographic, tia chiếu song song nhưng vẫn cần chọn độ sâu để có điểm 3D cụ thể.

### 8.4. Khi không biết độ sâu: dùng Ray

Một con trỏ ở pixel `(x, y)` thường xác định **một tia đi từ Camera vào thế giới**:

```csharp
Ray ray = cameraToUse.ScreenPointToRay(
    new Vector3(screenX, screenY, 0f));
```

Nếu dùng viewport:

```csharp
Ray ray = cameraToUse.ViewportPointToRay(
    new Vector3(0.5f, 0.5f, 0f));
```

Tia này **chưa phải một điểm world duy nhất**. Muốn có điểm world, bạn cần tìm giao với **Collider** bằng `Physics.Raycast` hoặc giao với **Plane** bằng `Plane.Raycast`.

### 8.5. Raycast tới Collider

Ví dụ chọn đối tượng vật lý dưới điểm screen:

```csharp
Ray ray = cameraToUse.ScreenPointToRay(
    new Vector3(screenX, screenY, 0f));

if (Physics.Raycast(ray, out RaycastHit hit, 100f))
{
    Debug.Log("Trúng: " + hit.collider.name);
    Vector3 hitPointWorld = hit.point;
}
```

**Yêu cầu:** mục tiêu phải có Collider 3D phù hợp và nằm trong khoảng raycast; `Physics.Raycast` không tự tương tác với mọi Canvas UI hay Collider2D. Nếu dự án 2D, dùng cơ chế raycast/overlap tương ứng `Physics2D` khi cần. Trong game thực, thường chỉ định **LayerMask** để tránh bắn trúng nền hoặc trigger không mong muốn.

## 9. Ray tới mặt phẳng: cách đặt vật thể dưới con trỏ

Với game chiến thuật, xây dựng công trình, di chuyển quân hoặc click-to-move, bạn có thể muốn tìm giao của ray màn hình với mặt phẳng nằm ngang `Y = 0`.

```csharp
Ray ray = cameraToUse.ScreenPointToRay(
    new Vector3(screenX, screenY, 0f));

Plane groundPlane = new Plane(Vector3.up, Vector3.zero);

if (groundPlane.Raycast(ray, out float rayDistance))
{
    Vector3 groundHitWorld = ray.GetPoint(rayDistance);
    Debug.Log("Điểm world trên mặt đất: " + groundHitWorld);
}
```

Đây là **mặt phẳng toán học**, không đòi GameObject Plane hay Collider trong Scene. Nó hữu ích để thử chuyển đổi tọa độ mà không bị phụ thuộc cấu hình vật lý.

**Đừng nhầm `rayDistance` với screen z.** `rayDistance` trong `Ray.GetPoint(rayDistance)` là tham số khoảng cách **dọc theo tia**. Còn `ScreenToWorldPoint(..., z)` nhận độ sâu **theo trục forward của Camera**. Với ray nghiêng, hai giá trị thường khác nhau.

### 9.1. Khi nào phép giao không có kết quả?

- Tia song song hoặc gần song song mặt phẳng: không có giao theo hướng cần tìm.
- Tia hướng ra xa mặt phẳng: giao nằm sau điểm xuất phát ray.
- Camera không được gán hoặc đang ở tư thế không phù hợp.

Vì vậy phải kiểm tra kết quả `Plane.Raycast` thay vì sử dụng `rayDistance` vô điều kiện.

### 9.2. Camera perspective và orthographic

| Đặc điểm | **Perspective** | **Orthographic** |
| --- | --- | --- |
| Hiệu ứng xa/gần | Vật thể xa thường nhỏ hơn trên screen. | Kích thước hình chiếu không giảm theo khoảng cách như perspective. |
| Tia qua các pixel | Hướng ray thường thay đổi theo vị trí pixel. | Tia từ các điểm screen khác nhau thường **song song** nhưng khác vị trí bắt đầu. |
| `ScreenToWorldPoint` | Cần độ sâu camera để xác định điểm. | Cũng cần độ sâu nếu muốn tọa độ 3D cụ thể. |
| Dùng để | Game 3D, góc nhìn người chơi, camera phối cảnh. | Game 2D, bản đồ, camera isometric kiểu orthographic, UI thế giới. |

**Không nên cho rằng** vì Camera orthographic thì mọi pixel tương ứng một điểm world cố định không cần độ sâu. Một pixel vẫn xác định một đường theo hướng nhìn; mặt phẳng hoặc độ sâu là dữ kiện xác định vị trí trên đường đó.

## 10. UI Canvas và RectTransform: hệ tọa độ riêng cần lưu ý

Một lỗi phổ biến là lấy `WorldToScreenPoint` rồi gán thẳng vào `RectTransform.localPosition` của icon UI. Cách này có thể sai vì **screen pixel**, **tọa độ local của RectTransform** và **Canvas scaling** không nhất thiết cùng đơn vị hoặc cùng gốc.

| Canvas Render Mode | Đặc điểm | Cách xử lý screen point thông dụng |
| --- | --- | --- |
| **Screen Space - Overlay** | UI vẽ đè lên màn hình, không cần Camera render cho tọa độ Canvas. | Khi dùng `RectTransformUtility.ScreenPointToLocalPointInRectangle`, truyền camera `null`. |
| **Screen Space - Camera** | UI được dựng theo Camera được chỉ định. | Truyền Camera UI tương ứng (thường `canvas.worldCamera`) vào phép đổi. |
| **World Space** | Canvas tồn tại như đối tượng trong world, chịu Transform và Camera. | Chọn Camera phù hợp, chuyển screen → local của RectTransform bằng utility; kiểm tra world position, scale và hướng Canvas. |

### 10.1. Ví dụ screen → local của một panel UI

```csharp
using UnityEngine;

public static class UIPositionUtility
{
    public static bool TryGetLocalPoint(
        RectTransform panel,
        Vector2 screenPosition,
        Camera uiCamera,
        out Vector2 localPoint)
    {
        return RectTransformUtility.ScreenPointToLocalPointInRectangle(
            panel,
            screenPosition,
            uiCamera,
            out localPoint);
    }
}
```

Khi dùng với Canvas **Screen Space - Overlay**, `uiCamera` thường là `null`. Với Canvas **Screen Space - Camera** hoặc **World Space**, truyền Camera phù hợp với Canvas và sự kiện input.

Ví dụ khi muốn xác định một điểm screen có nằm **bên trong panel**:

```csharp
if (UIPositionUtility.TryGetLocalPoint(
        panel, screenPosition, uiCamera, out Vector2 localPoint))
{
    bool inside = panel.rect.Contains(localPoint);
}
```

Giá trị trả về `true` của `ScreenPointToLocalPointInRectangle` cho biết ray đã giao với **mặt phẳng chứa RectTransform**, **không tự khẳng định điểm nằm trong hình chữ nhật panel**. Muốn kiểm tra trong rect, dùng `panel.rect.Contains(localPoint)` như ví dụ.

### 10.2. Anchors, pivot và Canvas Scaler

`RectTransform.anchoredPosition` là vị trí tương đối với **điểm neo (anchor reference point)**; nó không đồng nghĩa `Transform.position` hoặc tọa độ pixel tuyệt đối.

Ví dụ icon HUD được neo vào góc trên phải:

- Với **anchors** ở trên phải, tọa độ anchored phù hợp giúp icon giữ khoảng cách tới góc đó khi độ phân giải đổi.
- Với **Canvas Scaler** ở chế độ Scale With Screen Size, kích thước UI được quy đổi theo thiết kế; pixel trên màn hình không nhất thiết bằng một đơn vị local trong Canvas.
- Với **pivot** khác nhau, cùng anchored position có thể khiến góc/điểm tâm icon nằm ở vị trí khác.

Vì vậy, để hiển thị indicator bám theo mục tiêu world, bạn cần: chiếu target ra screen bằng Camera gameplay, sau đó chuyển screen point sang hệ local của **RectTransform chứa indicator**, rồi đặt anchored/local theo cấu trúc UI đã thiết kế.

## 11. Thực hành 1: quan sát cả bốn hệ tọa độ trong Unity

Mục tiêu là tạo một Transform con có local position không trùng world position, quan sát screen/viewport thay đổi khi Camera di chuyển, và kiểm chứng `TransformPoint`/`InverseTransformPoint`.

**Chuẩn bị:** Unity Editor với một Scene 3D, cửa sổ **Hierarchy, Scene, Game, Inspector, Project, Console**. Bài không cần Input System package: nút trên IMGUI cho phép quan sát khi Play.

### Bước 1 — Dựng Hierarchy

Tạo:

```text
CoordinateLab
├── ReferenceFrame
│   └── TargetSphere
├── Ground
└── GroundMarker

Main Camera
Directional Light
```

Thao tác:

1. Tạo Empty GameObject `CoordinateLab` ở world origin; giữ Scale `(1,1,1)`.
2. Tạo Empty GameObject con `ReferenceFrame`, đặt **Position = (10, 0, 0)**, **Rotation = (0, 90, 0)**, **Scale = (2, 2, 2)**.
3. Tạo Sphere con `TargetSphere` dưới `ReferenceFrame`, đặt **Local Position = (0, 0, 2)** và Local Scale `(0.3, 0.3, 0.3)`.
4. Chọn `TargetSphere`, ghi nhận trong Inspector mục **Position** và **Local Position**; kiểm tra bằng mã ở bước tiếp theo. Theo ví dụ tính toán lý tưởng, world position khoảng **`(14,0,0)`**.
5. Tạo Plane `Ground` tại world `(0, -0.5, 0)` nếu muốn bề mặt tham chiếu; đối với bài ray mặt phẳng `Y=0` ở mục 12, có thể để một Plane hiển thị tại `Y=0`.
6. Tạo Empty GameObject `GroundMarker` tại `(0,0,0)`. Nếu muốn thấy marker, thêm Sphere con với local position `(0, 0.25, 0)` và scale nhỏ; root vẫn nằm ở mặt phẳng `Y=0`.
7. Đặt Main Camera sao cho **TargetSphere và vùng Ground** đều nằm trong khung hình; ví dụ Camera tại `(8, 9, -14)`, hướng nhìn về gần `(8, 0, 0)`. Có thể chọn Camera và chỉnh góc trong Scene view cho dễ quan sát.

**Lưu ý:** nếu TargetSphere ở world x = 14 mà Camera quá gần origin, nó sẽ nằm ngoài frame. Việc "không thấy" không có nghĩa Transform bị sai; kiểm tra Camera và khung nhìn trước.

### Bước 2 — Viết `CoordinateSpaceExplorer.cs`

Tạo script `CoordinateSpaceExplorer.cs` trong `Assets/Scripts`:

```csharp
using UnityEngine;

public sealed class CoordinateSpaceExplorer : MonoBehaviour
{
    [SerializeField] private Camera sceneCamera;
    [SerializeField] private Transform target;
    [SerializeField] private Transform referenceFrame;

    private Vector3 screenPoint;
    private Vector3 viewportPoint;
    private bool insideCameraFrustum;

    private void Awake()
    {
        if (sceneCamera == null)
        {
            sceneCamera = Camera.main;
        }
    }

    private void Update()
    {
        if (sceneCamera == null || target == null)
        {
            return;
        }

        Vector3 world = target.position;
        screenPoint = sceneCamera.WorldToScreenPoint(world);
        viewportPoint = sceneCamera.WorldToViewportPoint(world);

        insideCameraFrustum =
            viewportPoint.z >= sceneCamera.nearClipPlane &&
            viewportPoint.z <= sceneCamera.farClipPlane &&
            viewportPoint.x >= 0f && viewportPoint.x <= 1f &&
            viewportPoint.y >= 0f && viewportPoint.y <= 1f;
    }

    private void OnGUI()
    {
        if (sceneCamera == null || target == null)
        {
            return;
        }

        GUILayout.BeginArea(
            new Rect(12f, 12f, 485f, 240f),
            GUI.skin.box);

        GUILayout.Label("COORDINATE SPACE EXPLORER");
        GUILayout.Label("World: " +
            target.position.ToString("F2"));
        GUILayout.Label("Local to direct parent: " +
            target.localPosition.ToString("F2"));
        GUILayout.Label("Screen x/y (px) + camera depth: " +
            screenPoint.ToString("F2"));
        GUILayout.Label("Viewport x/y (normalized) + depth: " +
            viewportPoint.ToString("F2"));
        GUILayout.Label("Within camera frustum (not occlusion): " +
            insideCameraFrustum);

        if (GUILayout.Button("Log coordinate conversions"))
        {
            LogConversions();
        }

        GUILayout.EndArea();
    }

    [ContextMenu("Log coordinate conversions")]
    private void LogConversions()
    {
        if (target == null)
        {
            Debug.LogWarning("Chưa gán Target.", this);
            return;
        }

        Debug.Log(
            "Target world = " + target.position +
            ", local = " + target.localPosition,
            this);

        if (referenceFrame != null)
        {
            Vector3 local =
                referenceFrame.InverseTransformPoint(target.position);
            Vector3 restoredWorld =
                referenceFrame.TransformPoint(local);

            Debug.Log(
                "Local relative to ReferenceFrame = " + local +
                ", restored world = " + restoredWorld,
                this);
        }

        if (sceneCamera != null)
        {
            Vector3 pixel =
                sceneCamera.WorldToScreenPoint(target.position);
            Vector3 restoredWorld =
                sceneCamera.ScreenToWorldPoint(pixel);

            Debug.Log(
                "Screen = " + pixel +
                ", round-trip world = " + restoredWorld,
                this);
        }
    }
}
```

**Cách gắn script:**

1. Tạo Empty `CoordinateDebugger` dưới `CoordinateLab`, gắn `CoordinateSpaceExplorer` vào đó.
2. Kéo Main Camera vào trường **Scene Camera**.
3. Kéo `TargetSphere` vào **Target**.
4. Kéo `ReferenceFrame` vào **Reference Frame**.
5. Nhấn Play và xem bảng thông tin ở góc trên trái Game view.

### Bước 3 — Kết quả cần quan sát

| Thay đổi trong Play Mode | Kết quả mong đợi |
| --- | --- |
| Giữ ReferenceFrame ở `(10,0,0)`, Rotation Y 90°, Scale 2, Target local `(0,0,2)`. | Target world x xấp xỉ 14 (nếu không có cấp cha thêm Transform). |
| Đổi Position của ReferenceFrame. | Target **world position** đổi; Target **localPosition** có thể không đổi. |
| Đổi Rotation Y của ReferenceFrame. | Target xoay quanh hệ trục/gốc parent; world position đổi dù local giữ. |
| Đổi Scale của ReferenceFrame. | Độ lệch world của Target so với parent đổi tương ứng. |
| Di chuyển/đổi FOV của Main Camera. | Target world/local giữ nguyên nhưng screen/viewport thay đổi. |
| Đưa Target ra ngoài khung Camera. | Viewport x/y có thể nằm ngoài 0–1; cờ trong frustum chuyển false nếu ra ngoài phạm vi chiếu. |
| Đặt Target phía sau Camera. | Screen/viewport z có thể âm, không dùng kết quả đó để hiện icon như đối tượng đang ở phía trước. |
| Nhấn **Log coordinate conversions**. | Console cho kết quả đổi local ↔ world và world ↔ screen có round-trip gần điểm ban đầu. |

Nếu Camera di chuyển nhưng screen vẫn chưa đổi, kiểm tra bạn đã gán đúng **Scene Camera** đang render Game view. Khi có nhiều Camera, `Camera.main` không nhất thiết là Camera bạn muốn dùng cho overlay/mini-map.

**Ghi chú:** cờ `insideCameraFrustum` chỉ kiểm tra tọa độ hình chiếu so với các giới hạn của Camera; nó **không xác minh mục tiêu có bị vật thể khác che** hay Renderer đang enabled. Với UI chỉ hướng, đây là bước đầu chứ không phải kiểm tra đầy đủ tính hiển thị.

## 12. Thực hành 2: đặt marker trên mặt phẳng từ screen/viewport

Thử nghiệm này giúp bạn hiểu tại sao **một điểm viewport không tự biến thành world position** nếu chưa xác định bề mặt hay độ sâu.

### Bước 1 — Viết `ViewportGroundPlacer.cs`

```csharp
using UnityEngine;

public sealed class ViewportGroundPlacer : MonoBehaviour
{
    [SerializeField] private Camera sceneCamera;
    [SerializeField] private Transform groundMarker;
    [SerializeField] private Vector2 viewportPoint =
        new Vector2(0.5f, 0.5f);
    [SerializeField] private float groundY = 0f;

    private void Awake()
    {
        if (sceneCamera == null)
        {
            sceneCamera = Camera.main;
        }
    }

    [ContextMenu("Place marker from viewport")]
    public void PlaceMarkerFromViewport()
    {
        if (sceneCamera == null)
        {
            Debug.LogWarning("Thiếu Scene Camera.", this);
            return;
        }

        Ray ray = sceneCamera.ViewportPointToRay(
            new Vector3(viewportPoint.x, viewportPoint.y, 0f));

        TryPlaceOnGround(ray);
    }

    public void PlaceMarkerFromScreen(Vector2 pixelPoint)
    {
        if (sceneCamera == null)
        {
            Debug.LogWarning("Thiếu Scene Camera.", this);
            return;
        }

        Ray ray = sceneCamera.ScreenPointToRay(
            new Vector3(pixelPoint.x, pixelPoint.y, 0f));

        TryPlaceOnGround(ray);
    }

    private bool TryPlaceOnGround(Ray ray)
    {
        if (groundMarker == null)
        {
            Debug.LogWarning("Thiếu Ground Marker.", this);
            return false;
        }

        Plane ground = new Plane(
            Vector3.up,
            new Vector3(0f, groundY, 0f));

        if (!ground.Raycast(ray, out float distance))
        {
            Debug.LogWarning(
                "Ray không cắt mặt phẳng ở phía trước Camera.",
                this);
            return false;
        }

        groundMarker.position = ray.GetPoint(distance);

        Debug.Log(
            "Marker world = " + groundMarker.position,
            this);
        return true;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 265f, 485f, 110f),
            GUI.skin.box);

        GUILayout.Label(
            "Ray từ viewport tới mặt phẳng Y = " + groundY);

        if (GUILayout.Button("Place marker from viewport point"))
        {
            PlaceMarkerFromViewport();
        }

        GUILayout.EndArea();
    }
}
```

### Bước 2 — Lắp và chạy

1. Tạo Empty GameObject `GroundPlacementDebugger` dưới `CoordinateLab`, gắn `ViewportGroundPlacer`.
2. Gán **Scene Camera** là Main Camera đang quan sát mặt đất.
3. Gán **Ground Marker** là GameObject `GroundMarker` đã tạo ở mục 11.
4. Giữ **Viewport Point = (0.5, 0.5)**, **Ground Y = 0**. Điều chỉnh Camera nhìn hơi xuống để tia ở tâm viewport cắt mặt phẳng ngang.
5. Nhấn Play, bấm **Place marker from viewport point**. GroundMarker chuyển tới giao điểm world giữa ray tâm Camera và mặt phẳng `Y=0`.
6. Đổi **Viewport Point = (0.25, 0.75)** trong Inspector khi Play, bấm nút lần nữa và quan sát marker chuyển đến vị trí mới.
7. Thử xoay Camera để tia nhìn song song với mặt phẳng: script báo Warning nếu không tìm thấy giao phù hợp.
8. Dừng Play rồi lưu Scene ở **Edit Mode** nếu muốn giữ cấu hình.

**Kết quả cần hiểu:** cùng một viewport point có thể sinh ra **world point khác nhau** khi Camera di chuyển/quay. Việc chọn `groundY` là cách bổ sung điều kiện để biến **tia 3D** thành **một vị trí world cụ thể**.

### 12.1. Lấy pixel từ con trỏ chuột

Để dùng `PlaceMarkerFromScreen`, bạn cần một cơ chế đọc tọa độ pixel màn hình:

**Với Legacy Input Manager** (chỉ khi dự án bật cách xử lý input này):

```csharp
// Chạy trong Update trên một Component có tham chiếu placer.
if (Input.GetMouseButtonDown(0))
{
    Vector2 pixel = Input.mousePosition;
    placer.PlaceMarkerFromScreen(pixel);
}
```

**Với Input System package** và chế độ xử lý phù hợp:

```csharp
using UnityEngine.InputSystem;

// Chạy trong Update; placer là tham chiếu ViewportGroundPlacer.
if (Mouse.current != null &&
    Mouse.current.leftButton.wasPressedThisFrame)
{
    Vector2 pixel = Mouse.current.position.ReadValue();
    placer.PlaceMarkerFromScreen(pixel);
}
```

Hai khối mã này là **ví dụ tích hợp rút gọn**, không phải script hoàn chỉnh để dán nguyên vào file đang dùng; `placer` cần được khai báo/gán. Nếu game có UI che màn hình, cần kiểm tra pointer có đang trên UI và xử lý thứ tự ưu tiên trước khi raycast gameplay.

Trên thiết bị cảm ứng, dùng nguồn tọa độ touch từ hệ input bạn chọn. Không giả định mọi thiết bị đều có chuột, hoặc vị trí pixel từ một API dùng hệ gốc giống `OnGUI`.

## 13. Bài toán thực tế: world target → icon trên HUD

Ví dụ trong game có kẻ địch `Enemy` và một biểu tượng đánh dấu `TargetIcon` trên Canvas. Yêu cầu: icon theo mục tiêu khi mục tiêu nằm trong khung hình, ẩn khi ở phía sau Camera.

### 13.1. Đường dữ liệu

```mermaid
flowchart TD
    A["Enemy Transform.position<br/>world space"]
    B["Camera.WorldToScreenPoint<br/>screen space"]
    C{"Depth trước Camera?"}
    D["RectTransformUtility<br/>screen → UI local"]
    E["Đặt icon trong Canvas<br/>anchored/local position"]
    F["Ẩn icon hoặc hiển thị chỉ hướng<br/>ngoài khung"]
    A --> B --> C
    C -->|"Có, và trong viewport"| D --> E
    C -->|"Sau Camera hoặc ngoài vùng"| F
```

**Quy trình:**

1. Lấy `worldPosition` từ mục tiêu.
2. Chiếu bằng **Camera gameplay thực sự nhìn mục tiêu**.
3. Kiểm tra độ sâu phía trước Camera, viewport x/y và quy tắc hiển thị.
4. Chuyển screen point vào **local coordinates của RectTransform cha**.
5. Đặt icon tại vị trí local/anchored phù hợp với cấu trúc Canvas.

Nếu Canvas Scale With Screen Size, đừng gán pixel x/y thẳng vào `anchoredPosition` rồi hy vọng bố cục đúng mọi độ phân giải. Nếu muốn icon đi theo Renderer hoặc vị trí đầu nhân vật, tính world point có thêm offset như `head.position + Vector3.up * 0.2f` trước khi chiếu; offset này thuộc **world space**, không phải pixel.

### 13.2. World point phía sau Camera

Một lỗi phổ biến khi dùng `WorldToScreenPoint` là thấy x/y hữu hạn rồi vẫn đặt icon cho mục tiêu ở sau Camera. Khi Z âm, kết quả hình chiếu có thể gây biểu tượng lật qua phía không mong muốn. Hãy kiểm tra Z và thiết kế riêng cách hiển thị mục tiêu phía sau: có thể ẩn icon, quay mũi tên chỉ hướng hoặc clamp lên rìa HUD sau khi tính góc.

### 13.3. Camera nhiều viewport

Trong local multiplayer chia đôi màn hình, một Camera có thể dùng `rect = (0,0,0.5,1)` và Camera khác dùng `rect = (0.5,0,0.5,1)`. `(0.5,0.5)` trong **viewport của mỗi Camera** là tâm vùng của Camera đó, **không phải** cùng pixel toàn màn hình.

Nếu icon HUD của mỗi người chơi nằm trong một Canvas riêng, hãy chọn **đúng Camera và đúng RectTransform**. Dùng tọa độ từ Camera của Player 1 để đặt icon trên Canvas Player 2 có thể tạo lệch ngay cả khi toán học chuyển đổi của từng bước đều đúng.

## 14. Sơ đồ lựa chọn API theo câu hỏi

| Câu hỏi | Dữ liệu đầu vào | API hoặc thuộc tính phù hợp |
| --- | --- | --- |
| GameObject ở đâu trong Scene? | Transform | `transform.position` |
| GameObject lệch bao nhiêu so với parent trực tiếp? | Transform | `transform.localPosition` |
| Điểm local của Weapon ở đâu trong world? | Transform + Vector3 point | `weapon.TransformPoint(point)` |
| Điểm world này nằm ở đâu trong hệ trục Weapon? | Transform + world point | `weapon.InverseTransformPoint(point)` |
| Hướng trước của Weapon trong world? | Transform | `weapon.forward` hoặc `TransformDirection(Vector3.forward)` |
| Vector độ dời local đổi ra world thế nào? | Transform + vector | `TransformVector` |
| Target ở pixel nào trên Camera? | Camera + world point | `Camera.WorldToScreenPoint` |
| Target ở tỷ lệ nào trong Camera viewport? | Camera + world point | `Camera.WorldToViewportPoint` |
| Pixel này ở tỷ lệ nào của Camera? | Camera + screen point | `Camera.ScreenToViewportPoint` |
| Tâm viewport ứng với pixel nào? | Camera + viewport point | `Camera.ViewportToScreenPoint` |
| Tại pixel này, điểm world ở độ sâu 10 là đâu? | Camera + screen x/y + z depth | `Camera.ScreenToWorldPoint` |
| Dưới con trỏ có Collider nào? | Camera + screen point | `ScreenPointToRay` rồi `Physics.Raycast` |
| Tia của Camera cắt mặt phẳng đất ở đâu? | Camera + viewport/screen point | `ViewportPointToRay`/`ScreenPointToRay` rồi `Plane.Raycast` |
| Đưa một pixel vào tọa độ local của UI panel? | RectTransform + pixel + UI Camera | `RectTransformUtility.ScreenPointToLocalPointInRectangle` |

### 14.1. Kiểm tra đơn vị trước khi cộng trừ

Những phép cộng sau thường sai ngữ nghĩa:

```csharp
// SAI NGỮ CẢNH: cộng pixel vào world position mà không có quy đổi.
Vector3 wrongWorld = transform.position + new Vector3(100f, 50f, 0f);

// SAI NGỮ CẢNH: xem localPosition của child như tọa độ world.
Vector3 assumedWorld = child.localPosition;
```

Dòng thứ nhất **có thể hợp lệ về cú pháp C#** nhưng không đại diện việc "dịch icon 100 pixel" vì `transform.position` là world units. Dòng thứ hai chỉ bằng world position trong một số trường hợp đơn giản (ví dụ không có parent).

Khi thấy hai `Vector3`, đừng vội cộng chúng. Hãy hỏi: **Vector3 này là điểm hay hướng? Thuộc hệ nào? Đơn vị nào? Được tính dưới Camera nào?**

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Đổi parent khiến đối tượng nhảy vị trí. | `SetParent(..., false)` giữ local transform thay vì world. | Chọn `worldPositionStays` theo ý định; kiểm tra world/local sau reparent. |
| Child bay xa hơn mong đợi khi parent scale 2. | Local offset chịu scale parent. | Dùng `TransformPoint` để kiểm tra; xác định offset muốn theo local hay world. |
| Đạn không bay theo hướng vũ khí. | Dùng `Vector3.forward` toàn cục hoặc `TransformPoint` cho hướng. | Dùng `weapon.forward`/`TransformDirection` để lấy hướng world đúng. |
| Điểm Spawn có world z khác con số nhập local z. | Parent có vị trí, xoay hoặc scale. | Dùng `Transform.position` khi cần điểm spawn world. |
| HUD icon lệch khi tăng độ phân giải. | Lấy pixel screen gán thẳng vào anchoredPosition UI. | Chuyển screen → RectTransform local và kiểm tra Canvas Scaler/anchor. |
| Click vào mặt đất đặt vật thể sai chỗ. | Dùng `ScreenToWorldPoint` với z = 0 hoặc nhầm z world. | Dùng `ScreenPointToRay` + `Plane.Raycast`/`Physics.Raycast`. |
| Đối tượng nằm sau Camera vẫn hiện icon. | Chỉ xét x/y của `WorldToScreenPoint`. | Kiểm tra screen/viewport z và vùng nhìn trước khi hiển thị. |
| Kết quả viewport không tương ứng `Screen.width`. | Camera dùng vùng hiển thị một phần màn hình. | Dùng `Camera.ScreenToViewportPoint` theo Camera cụ thể. |
| Click UI bị tính thành click xuống world. | Gameplay không kiểm tra pointer đang được UI xử lý. | Dùng cơ chế UI event/pointer-over-UI phù hợp trước raycast gameplay. |
| Ray qua tâm Camera không cắt Ground plane. | Camera nhìn ngang/song song hoặc ray hướng sai phía. | Kiểm tra Camera rotation và kết quả `Plane.Raycast`. |
| Script screen-to-world trả điểm không đúng mặt phẳng Z. | Tham số z của `ScreenToWorldPoint` là **camera depth**, không phải world z. | Chọn depth đúng hoặc dùng Ray với mặt phẳng thế giới cần tìm. |
| Tọa độ UI Y bị lật ngược. | Trộn screen gốc dưới trái với IMGUI gốc trên trái. | Với IMGUI đổi Y bằng `Screen.height - screenY`; với Canvas dùng utility. |
| Target nhìn thấy trong Scene view nhưng không trong Game view. | Scene view có Camera riêng; gameplay Camera khác góc/clip. | Kiểm tra Camera render Game view, culling mask, clipping và vị trí target. |
| Vật lý rung khi liên tục gán Transform.position. | Dùng Transform để điều khiển Rigidbody động không phù hợp. | Dùng API Rigidbody và nhịp FixedUpdate khi mô phỏng vật lý. |

## 16. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu. Các bài độc lập với nhau.

### Bài 1 — World và local

Một parent có world position `(5, 0, 0)`, world rotation bằng identity và scale `(1,1,1)`. Child có `localPosition = (2, 1, -3)`.

1. Child có world position bao nhiêu?
2. Nếu chỉ dời parent sang `(8,0,0)`, local position của child thay đổi không?
3. World position mới của child là gì?

### Bài 2 — Xoay parent

Một parent ở `(10,0,0)`, quay +90° quanh Y, scale đều `(2,2,2)`. Child có `localPosition=(0,0,2)`.

1. Tính world position của child.
2. Nếu bạn gán `child.position=(10,0,2)` thì localPosition còn giữ nguyên `(0,0,2)` không?
3. API nào lấy world point từ local point của parent?

### Bài 3 — Chọn point/direction/vector

Một khẩu súng đang ở world position `(20,1,0)`, quay về hướng X dương và có scale gấp đôi. Bạn cần:

1. Điểm cách gốc súng 1 đơn vị local theo Z, dưới ảnh hưởng scale.
2. Hướng bắn world đơn vị, không bị scale.
3. Độ dời world tương ứng với 1 đơn vị local theo Z, có scale nhưng không translation.

Chọn đúng một API cho từng nhu cầu.

### Bài 4 — Screen và viewport

Camera render toàn màn hình kích thước `1600 × 900`. Một world point chiếu ra screen `(400,675,12)`.

1. Viewport x/y tương ứng là bao nhiêu?
2. Ý nghĩa số `12` là gì?
3. Nếu Camera được thay thành một viewport chỉ chiếm nửa trái màn hình, có được tiếp tục chia x cho `Screen.width` để ra viewport x của Camera đó không?

### Bài 5 — ScreenToWorldPoint

Bạn có `Vector2 mousePixel=(800,450)` và Camera perspective. Một lập trình viên viết `ScreenToWorldPoint(new Vector3(800,450,0))` rồi cho rằng kết quả là điểm world trên mặt đất `Y=0`.

Lập luận này sai ở đâu? Hãy nêu hai cách chọn điểm world xác định được từ màn hình.

### Bài 6 — Điểm phía sau Camera

`WorldToViewportPoint` của một kẻ địch trả `(0.5, 0.5, -4)`. Icon trên HUD có nên đặt ở giữa màn hình như mục tiêu đang nhìn thấy không? Vì sao?

### Bài 7 — UI local

Canvas dùng `Screen Space - Overlay` và `Scale With Screen Size`. Bạn muốn đặt một UI marker theo pixel của một mục tiêu world.

1. API nào chuyển screen point sang local của panel?
2. Truyền Camera nào cho Overlay?
3. Vì sao không gán thẳng screen pixel cho `anchoredPosition`?

### Bài 8 — Raycast

Bạn có viewport point `(0.5,0.5)` và muốn tìm giao với mặt phẳng world `Y=0`.

1. Viết ý tưởng dùng hai API cần thiết.
2. Nếu Camera nhìn ngang khiến ray song song với mặt phẳng, phải xử lý điều gì?
3. Vì sao không dùng `ViewportToWorldPoint(0.5,0.5,0)` để mặc định lấy giao đất?

### Bài 9 — Split-screen

Player 1 có Camera vẽ vào nửa trái màn hình, Player 2 có Camera vẽ vào nửa phải. Cả hai muốn đặt crosshair ở viewport `(0.5,0.5)`.

Hai crosshair có được đặt ở cùng một pixel toàn màn hình không? Bạn sẽ dùng Camera nào để chuyển viewport sang screen cho từng người chơi?

### Bài 10 — Chẩn đoán

Sau khi đổi một prefab từ root của Scene thành child của GameObject mới có Scale = (3,1,1), điểm spawn đạn hiển thị không đúng; code đang dùng `muzzle.localPosition` khi gọi `Instantiate(projectile, position, rotation)`.

Hãy giải thích nguyên nhân và sửa bằng thuộc tính/API nào. Còn điều gì phải chú ý nếu việc đặt parent còn có non-uniform scale và rotation?

### Tự đối chiếu

1. **Bài 1:** World ban đầu `(7,1,-3)`; local của child không đổi khi chỉ dịch parent; world mới `(10,1,-3)`.
2. **Bài 2:** World child là `(14,0,0)`. Gán một world position khác sẽ thay localPosition cần thiết để khớp, không còn giữ `(0,0,2)`. Dùng `parent.TransformPoint(childLocalPoint)`.
3. **Bài 3:** Điểm dùng `weapon.TransformPoint(new Vector3(0,0,1))`; hướng dùng `weapon.TransformDirection(Vector3.forward)`/`weapon.forward`; độ dời dùng `weapon.TransformVector(Vector3.forward)`.
4. **Bài 4:** Viewport `(0.25,0.75)`, depth 12 theo trục nhìn Camera (không phải world Z). Với Camera chỉ chiếm một phần màn hình, dùng `camera.ScreenToViewportPoint`.
5. **Bài 5:** Z = 0 là độ sâu Camera bằng 0, không phải tọa độ mặt đất. Dùng `ScreenPointToRay` + `Plane.Raycast`/`Physics.Raycast`, hoặc cung cấp **độ sâu Camera đúng** nếu đã biết điểm nằm trên mặt phẳng song song với mặt phẳng ảnh.
6. **Bài 6:** Không. Z âm nghĩa là điểm ở sau Camera; kiểm tra phía trước Camera và thiết kế ẩn/chỉ hướng thích hợp.
7. **Bài 7:** Dùng `RectTransformUtility.ScreenPointToLocalPointInRectangle` với RectTransform panel; Overlay thường truyền Camera `null`. Pixel và UI local/anchor có quy tắc scaling/pivot khác nhau.
8. **Bài 8:** `ViewportPointToRay` tạo tia; `Plane.Raycast` tìm tham số giao, rồi `ray.GetPoint(distance)` để ra world. Nếu không có giao, không di chuyển marker. `ViewportToWorldPoint` chỉ biết độ sâu theo Camera, không tự tìm ground.
9. **Bài 9:** Không; tâm viewport của mỗi Camera nằm trong phần màn hình khác nhau. Dùng `ViewportToScreenPoint` với Camera của đúng người chơi.
10. **Bài 10:** `muzzle.localPosition` là vị trí tương đối parent, không phải world spawn point. Khi spawn không có parent theo tọa độ thế giới, dùng `muzzle.position` và `muzzle.rotation`; non-uniform scale kết hợp rotation còn có thể ảnh hưởng độ dời và biến đổi local phức tạp, cần kiểm tra Transform của các cấp cha.

## 17. Checklist khi làm việc với nhiều hệ tọa độ

- [ ] Biết rõ dữ liệu đang nằm trong **world, local, screen hay viewport** trước mỗi phép toán.
- [ ] Dùng `position` cho vị trí trong Scene; `localPosition` cho độ lệch so với parent trực tiếp.
- [ ] Khi reparent, đã quyết định giữ world transform hay local transform.
- [ ] Khi đổi **điểm**, dùng `TransformPoint`/`InverseTransformPoint`; khi đổi **hướng** dùng `TransformDirection`; khi đổi **vector độ dời** dùng `TransformVector`.
- [ ] Không nhầm `Vector3.forward` toàn cục với `transform.forward` trong world của vật thể.
- [ ] Không giả định local scale giống world scale khi hierarchy phức tạp.
- [ ] Dùng đúng **Camera** để chiếu điểm từ world sang screen/viewport.
- [ ] Kiểm tra camera depth và vùng viewport trước khi hiển thị icon cho mục tiêu.
- [ ] Nhớ Z của `WorldToScreenPoint` là **độ sâu Camera**, không phải world Z.
- [ ] Không biến screen x/y thành một world point duy nhất khi thiếu độ sâu hoặc bề mặt.
- [ ] Dùng `ScreenPointToRay`/`ViewportPointToRay` với `Physics.Raycast` hoặc `Plane.Raycast` cho thao tác chọn/đặt trên thế giới.
- [ ] Không giả định viewport = screen chia toàn màn hình khi Camera sử dụng `rect`/`pixelRect` riêng.
- [ ] Với Canvas UI, đã xử lý render mode, RectTransform, anchors, pivot và Canvas Scaler.
- [ ] Không trộn screen gốc dưới trái với IMGUI gốc trên trái nếu chưa đổi Y.
- [ ] Kiểm thử trên nhiều tỷ lệ màn hình, Camera, độ phân giải và thiết bị đích khi phần hiển thị phụ thuộc tọa độ.

## 18. Ghi nhớ

**World space** trả lời *“đối tượng ở đâu trong Scene?”*; **local space** trả lời *“đối tượng lệch bao nhiêu trong hệ trục của parent hoặc Transform tham chiếu?”*; **screen space** trả lời *“điểm này ở pixel nào trên màn hình?”*; **viewport space** trả lời *“điểm này nằm ở tỷ lệ nào trong khung nhìn của Camera?”*

Trong Unity, `Transform` chịu trách nhiệm các phép đổi **local ↔ world**, còn `Camera` chịu trách nhiệm phép chiếu **world ↔ screen/viewport**. Khi đi ngược từ screen hoặc viewport về một vị trí world, bạn phải cung cấp **độ sâu hoặc mặt phẳng/Collider**; một tọa độ 2D không xác định được duy nhất một điểm 3D.

Khi thống nhất hệ tọa độ và đơn vị ngay trong thiết kế, bạn có thể triển khai điểm spawn, chuyển động, camera, giao diện theo mục tiêu, raycast vật lý và các hiệu ứng theo con trỏ một cách nhất quán. Đây là nền tảng để tổ chức GameObject, Prefab và các hệ thống hình ảnh, vật lý, UI của trò chơi Unity hoạt động ổn định trên nhiều độ phân giải và thiết bị đích.
