# Tạo prefab và tách cấu hình mẫu khỏi thể hiện trong scene

> **Chương:** Prefab  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một trò chơi có thể có hàng chục chiếc đèn, hàng trăm đồng xu, nhiều đối thủ cùng loại hoặc nhiều cửa dùng chung một kiểu tương tác. Nếu mỗi đối tượng được dựng và sửa thủ công trong scene, thay đổi một thuộc tính chung dễ dẫn tới sự không nhất quán: có đồng xu quay nhanh, có đồng xu dùng shader cũ, có đối thủ thiếu Collider. **Prefab** giải quyết bài toán tạo mẫu có thể tái sử dụng, đồng thời vẫn cho phép từng đối tượng xuất hiện trong scene có cấu hình riêng.

Điểm cốt lõi là phân biệt **Prefab Asset** — bản mẫu trong thư mục tài nguyên — với **Prefab Instance** — thể hiện cụ thể của bản mẫu trong scene hoặc được tạo lúc chạy. Bài này hướng dẫn tạo mẫu, đặt các instance, thay đổi giá trị mặc định, thiết lập **override** cho từng instance và chủ động quyết định lúc nào nên **Apply** hoặc **Revert** một thay đổi.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt GameObject thông thường, Prefab Asset, Prefab Instance và đối tượng tạo bằng `Instantiate`.
2. Tạo prefab từ một GameObject có nhiều component và child; tổ chức asset trong Project.
3. Hiểu mối quan hệ giữa giá trị trên prefab gốc, giá trị kế thừa và giá trị override tại instance.
4. Thực hiện đúng các thao tác chỉnh prefab gốc, chỉnh instance, **Apply** và **Revert** mà không vô tình thay đổi những đối tượng khác.
5. Sử dụng `[SerializeField]` để đặt thông số gameplay mặc định trên prefab; cấu hình riêng cho từng instance bằng Inspector hoặc C#.
6. Biết khi nào dùng **Prefab Variant** và **Nested Prefab**, và hiểu vai trò của scene trong việc giữ vị trí và reference đến đối tượng khác.
7. Hoàn thành thực hành có ba instance trong scene và một instance được tạo bằng `Instantiate`; xác minh chúng nhận đúng thay đổi từ prefab.
8. Tránh lỗi phổ biến khi lưu scene, làm việc trong Play Mode, dùng material, bỏ file `.meta` hoặc chỉnh nhầm một prefab dùng chung.

## 2. Phân biệt mẫu và thể hiện

### 2.1. Từ GameObject đến Prefab Asset

**GameObject** là đối tượng trong scene, chứa `Transform` và các component như `MeshRenderer`, `Collider`, `Rigidbody` hoặc script kế thừa `MonoBehaviour`. Khi tạo một GameObject bằng menu **GameObject → 3D Object → Cube**, đối tượng ban đầu là một phần của scene, chưa nhất thiết liên kết với prefab nào.

**Prefab Asset** là tài nguyên Unity lưu một cấu trúc GameObject có thể tái sử dụng: root, child, component và phần lớn các giá trị thiết lập của chúng. Trong cửa sổ **Project**, prefab thường có file mở rộng `.prefab`. Nó đóng vai trò **nguồn cấu hình chung** cho các thể hiện của cùng mẫu.

**Prefab Instance** là một thể hiện cụ thể, có liên kết tới Prefab Asset. Instance có thể nằm sẵn trong scene, hoặc được tạo lúc game chạy. Một instance có thể dùng giá trị mặc định từ asset, đồng thời ghi đè một số thuộc tính riêng.

**Ví dụ:**

```text
Project (asset)
└── Assets/
    └── Prefabs/
        └── SpinMarker.prefab
            └── SpinMarker (root)
                └── VisualCube (child)

Scene (các thể hiện)
├── Marker_A : instance của SpinMarker.prefab
├── Marker_B : instance của SpinMarker.prefab
└── Marker_C : instance của SpinMarker.prefab
```

Ba instance có thể đứng ở ba vị trí khác nhau trong scene. Khi chỉnh **script quay** hoặc **child VisualCube** ở Prefab Asset, những instance vẫn kế thừa các thuộc tính liên quan sẽ nhận thay đổi; instance nào đã có override tại thuộc tính ấy có thể tiếp tục giữ giá trị riêng.

### 2.2. So sánh nhanh

| Đối tượng | Nằm ở đâu? | Có liên kết tới mẫu? | Giá trị cần lưu ở đâu? |
| --- | --- | --- | --- |
| GameObject scene thông thường | Hierarchy của scene | Không nhất thiết | Scene chứa đối tượng đó. |
| Prefab Asset | Project, thường trong `Assets/Prefabs` | Là bản mẫu | File `.prefab` và các asset phụ thuộc. |
| Prefab Instance đặt sẵn | Hierarchy của scene | Có, trỏ tới prefab gốc | Scene lưu vị trí, cấu hình/override của instance và reference trong scene. |
| Instance tạo bằng `Instantiate` | Hierarchy khi Play | Được tạo từ mẫu được truyền vào | Tồn tại trong thời gian chạy; các thay đổi runtime không tự trở thành dữ liệu scene/prefab trên đĩa. |
| Prefab Variant | Project | Kế thừa prefab cơ sở | Asset variant lưu những khác biệt so với prefab cơ sở. |

Một prefab **không phải ảnh chụp tự động đồng bộ mọi thứ**: instance có thể thêm/bớt component, child và thay các thuộc tính; Unity theo dõi những khác biệt đó như override, với quy tắc cụ thể tùy loại thay đổi.

### 2.3. Lợi ích thực tế của việc tách mẫu

Giả sử 40 đồng xu trong một level đều dùng chung collider, âm thanh, logic nhặt và tốc độ quay mặc định. Nhà thiết kế muốn nâng tốc độ quay mặc định từ 90 lên 120 độ/giây. Nếu các đồng xu là các GameObject độc lập, người thiết kế phải sửa từng cái hoặc tự viết công cụ. Nếu chúng là các instance của cùng prefab, việc sửa thuộc tính **trên prefab gốc** có thể cập nhật cả nhóm, trong khi một đồng xu đặc biệt với override 180 độ/giây vẫn giữ đặc tính riêng.

Từ đó hình thành hai lớp thông tin:

- **Mẫu:** cấu trúc và giá trị mặc định có ý nghĩa chung, như component, child, model, Collider, tốc độ cơ bản, âm thanh mặc định.
- **Thể hiện:** vị trí xuất hiện, những điều chỉnh dành riêng cho một instance, reference tới đối tượng cụ thể của scene, hoặc trạng thái phát sinh lúc game chạy.

Tách rõ hai lớp này giúp tái sử dụng asset, giảm lỗi thiết lập, tổ chức prefab phức tạp và kiểm soát thay đổi khi phát triển theo nhóm.

## 3. Các bước tạo prefab trong Unity Editor

Tên nút và cách hiển thị Inspector có thể thay đổi giữa các phiên bản Unity; quy trình nền tảng vẫn là tạo GameObject, đưa mẫu vào Project, rồi đặt instance vào scene.

### Bước 1 — Tạo GameObject mẫu trong scene

Để làm ví dụ dễ quan sát, tạo một **marker quay**:

1. Trong Hierarchy, tạo **Create Empty** và đổi tên `SpinMarker`. Đặt Transform root về Position `(0, 0, 0)`, Rotation `(0, 0, 0)`, Scale `(1, 1, 1)`.
2. Chọn `SpinMarker`, tạo child bằng **3D Object → Cube**, đổi tên `VisualCube`.
3. Đặt **localPosition** của `VisualCube` thành `(0.75, 0.5, 0)`, localRotation `(0, 0, 0)`, localScale `(0.5, 1, 0.5)`. Child nằm lệch trục root để dễ nhận ra khi root xoay.
4. Nếu muốn màu sắc dễ nhận biết, tạo **Material asset** tương thích render pipeline của dự án rồi gán cho child. Với URP có thể dùng shader `Universal Render Pipeline/Lit`.
5. Chuẩn bị một script quay ở phần 4 và gắn lên **root `SpinMarker`**.

Đặt tên dễ hiểu để người khác nắm ý nghĩa của root và child. Tên không phải định danh duy nhất để game tìm runtime object, nhưng là thông tin hữu ích khi làm việc với prefab.

### Bước 2 — Tạo Prefab Asset

1. Trong Project, tạo thư mục `Assets/Prefabs` (nếu chưa có).
2. Kéo **root SpinMarker** từ **Hierarchy** vào `Assets/Prefabs` trong **Project**.
3. Unity tạo asset `SpinMarker.prefab`. Tùy phiên bản và tình trạng đối tượng, Editor có thể hỏi tạo prefab gốc hoặc prefab variant; với GameObject thường vừa dựng, mục tiêu là một prefab gốc.
4. Kiểm tra trong Project có prefab asset và trong Hierarchy đối tượng được hiển thị với dấu hiệu của **prefab instance** (ví dụ icon/chữ màu xanh theo phiên bản).
5. Lưu scene sau khi thiết lập.

**Kiểm tra quan trọng:** chọn asset trong **Project** và chọn instance trong **Hierarchy** là hai ngữ cảnh chỉnh sửa khác nhau. Hãy nhìn vị trí đang chọn trước khi thay giá trị và xác định bạn muốn thay **mặc định của mẫu** hay **chỉ instance**.

### Bước 3 — Đặt thêm instance vào scene

Kéo `SpinMarker.prefab` từ Project vào Hierarchy hoặc Scene hai lần, tạo ba instance tổng cộng. Đặt tên dễ phân biệt và vị trí world ví dụ:

| Instance | Position trong scene | Cấu hình ban đầu |
| --- | --- | --- |
| `Marker_A` | `(-4, 0, 0)` | Kế thừa mọi thông số mẫu. |
| `Marker_B` | `(0, 0, 0)` | Sẽ được override tốc độ quay. |
| `Marker_C` | `(4, 0, 0)` | Kế thừa mọi thông số mẫu. |

Vị trí trong bảng chỉ phục vụ bố trí level. Một prefab được thiết kế để tái sử dụng nên không phụ thuộc vào việc mọi instance phải đứng cùng một tọa độ world. **Root Transform có các quy tắc xử lý override và Apply/Revert riêng trong Unity**, vì vậy bài thực hành sẽ kiểm tra propagation bằng **field trên script**, không dựa vào việc Apply vị trí root.

## 4. Tạo script C# với thông số mặc định có thể override

Tạo file **`Assets/Scripts/SpinMarker.cs`**, đặt code dưới đây vào file và đợi Unity biên dịch:

```csharp
using UnityEngine;

public class SpinMarker : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float degreesPerSecond = 90f;

    [SerializeField]
    private bool reverseDirection = false;

    private void Update()
    {
        float direction = reverseDirection ? -1f : 1f;

        transform.Rotate(
            Vector3.up,
            direction * degreesPerSecond * Time.deltaTime,
            Space.Self
        );
    }

    public void SetSpeed(float newDegreesPerSecond)
    {
        degreesPerSecond = Mathf.Max(0f, newDegreesPerSecond);
    }
}
```

**Gắn script `SpinMarker` lên root** của GameObject mẫu trước khi tạo prefab; hoặc nếu đã tạo prefab, mở **Prefab Mode** rồi thêm component trên root của asset. Trong Inspector của prefab root, đặt:

- **Degrees Per Second = 90**.
- **Reverse Direction = false**.

Các chi tiết cần hiểu:

- `[SerializeField]` cho phép Unity lưu và hiển thị field `private` tương thích trong Inspector. Không cần biến mọi field thành `public`.
- `[Min(0f)]` tạo ràng buộc thuận tiện trong Inspector; `SetSpeed` còn chặn giá trị âm khi được gọi qua code.
- `Time.deltaTime` giúp tốc độ quay được biểu diễn theo **độ/giây** thay vì độ/frame.
- `Space.Self` dùng hệ trục local của marker; `Vector3.up` là trục Y local được truyền vào phép quay.
- `SetSpeed` là phương thức để một hệ thống spawn có thể **cấu hình riêng instance runtime**. Nó không sửa trực tiếp file prefab trên đĩa.
- Field `reverseDirection` thay hướng quay theo giá trị true/false. Tên field mô tả ý nghĩa mà không phụ thuộc người xem từ góc nhìn nào.

**Lưu ý về giá trị mặc định trong code:** viết `= 90f` không đảm bảo mọi instance đã tồn tại sẽ tự đổi thành 90 mỗi lần sửa code. Unity lưu những giá trị đã serialize trong asset và instance. Muốn thay **mặc định hiện có của prefab**, hãy sửa trên Prefab Asset/Prefab Mode, rồi quan sát các instance kế thừa.

## 5. Prefab Asset, instance và cơ chế override

### 5.1. Mặc định của mẫu được kế thừa thế nào?

Giả sử `SpinMarker.prefab` có:

```text
SpinMarker.prefab
├── SpinMarker component
│   ├── Degrees Per Second = 90
│   └── Reverse Direction = false
└── VisualCube
    ├── localPosition = (0.75, 0.5, 0)
    └── localScale = (0.5, 1, 0.5)
```

Nếu `Marker_A`, `Marker_B` và `Marker_C` **chưa override tốc độ**, cả ba dùng tốc độ 90. Bạn mở asset để đổi tốc độ mặc định thành 120; khi Editor cập nhật link, cả ba sẽ nhận 120.

Nếu trước đó đã chỉnh riêng `Marker_B` thành 180, `Marker_B` có override cho field tốc độ. Sau khi đổi mẫu lên 120:

| Nguồn/instance | Trước khi đổi mẫu | Sau khi đổi mặc định mẫu từ 90 lên 120 |
| --- | ---: | ---: |
| `SpinMarker.prefab` | 90 | **120** |
| `Marker_A` (kế thừa) | 90 | **120** |
| `Marker_B` (override) | **180** | **180** |
| `Marker_C` (kế thừa) | 90 | **120** |

Đây là ý nghĩa quan trọng của **tách cấu hình mẫu khỏi thể hiện**: thay đổi chung được truyền tới nơi vẫn kế thừa, trong khi cấu hình riêng có thể được giữ lại.

### 5.2. Override là gì?

**Override** là phần khác biệt được lưu ở instance so với prefab nguồn; nó không tự động làm thay đổi nguồn. Những thay đổi có thể gồm:

- **Property override:** thay giá trị field như `degreesPerSecond`, bật/tắt component, đổi scale của child, hoặc đổi reference phù hợp.
- **Added Component:** thêm component chỉ cho instance.
- **Removed Component:** gỡ một component kế thừa từ mẫu tại instance, khi Editor hỗ trợ thao tác theo loại component.
- **Added GameObject:** thêm child chỉ có ở instance.
- **Removed GameObject:** loại bỏ/hủy child kế thừa trong instance bằng cơ chế override tương ứng; khả năng Apply/Revert phụ thuộc loại thay đổi và cấu trúc prefab.

Unity thường hiển thị thuộc tính override bằng kiểu chữ đậm, vạch chỉ thị hoặc bảng **Overrides**, tùy phiên bản. Đừng chỉ dựa vào màu chữ nếu đang dùng giao diện/phiên bản khác: mở vùng **Overrides** của prefab instance để kiểm tra.

**Không phải mọi thay đổi trong Play Mode đều là override được lưu.** Khi đang Play, Inspector có thể hiển thị giá trị runtime đã thay, nhưng các chỉnh sửa đó thường trở về trạng thái đã lưu sau khi thoát Play Mode. Muốn lưu cấu hình của instance, thực hiện ở Edit Mode, trong ngữ cảnh phù hợp.

### 5.3. Thực hành override một thuộc tính

1. Thoát **Play Mode** nếu đang chạy.
2. Chọn `Marker_B` trong Hierarchy, tìm component `SpinMarker` trong Inspector.
3. Đổi **Degrees Per Second** từ 90 thành **180**.
4. Quan sát dấu hiệu override và mở bảng **Overrides** của instance (nếu UI cho phép).
5. **Lưu scene**. Giữ `Marker_A` và `Marker_C` ở chế độ kế thừa, không thay field tốc độ của chúng.

Bây giờ `Marker_B` dùng cấu hình riêng. Giá trị này là một thay đổi ở **instance trong scene**, không phải giá trị mặc định cho các marker sẽ được kéo từ Project vào scene sau này.

### 5.4. Đổi cấu hình mẫu từ 90 thành 120

1. Trong **Project**, chọn hoặc mở asset `SpinMarker.prefab` bằng **Prefab Mode** (thường nhấp đúp prefab asset).
2. Chọn root `SpinMarker` và đổi **Degrees Per Second = 120**.
3. Lưu thay đổi prefab theo quy trình của phiên bản Editor (Prefab Mode thường tự lưu nếu bật Auto Save; nếu tắt, cần Save rõ ràng).
4. Trở lại scene và so sánh ba instance.

Kết quả mong đợi: A/C hiển thị 120, B vẫn 180. Nếu A/C không thay đổi, kiểm tra chúng có override riêng hay không, prefab nguồn có đúng asset đang chỉnh không và thay đổi đã được lưu chưa.

**Không sửa tốc độ 120 bằng cách đổi chỉ một instance rồi giả định các instance khác tự nhận.** Nếu đang chọn một instance, bạn có thể chỉ tạo override cho instance đó, tùy thao tác và cách lưu.

### 5.5. Apply và Revert: hai thao tác có ý nghĩa khác nhau

| Thao tác | Nguồn thay đổi | Kết quả | Tác động cần cân nhắc |
| --- | --- | --- | --- |
| **Chỉnh prefab gốc** | Asset trong Project/Prefab Mode | Sửa giá trị mặc định của mẫu | Các instance kế thừa thuộc tính liên quan có thể đổi theo. |
| **Override instance** | Instance trong Hierarchy | Lưu giá trị riêng cho instance | Không tự sửa prefab nguồn. |
| **Apply override** | Chọn override trên instance, áp lên prefab nguồn | Chuyển thay đổi phù hợp trở thành cấu hình của prefab nguồn | Có thể ảnh hưởng tới nhiều instance khác; với variant/nested có thể có lựa chọn target Apply. |
| **Revert override** | Chọn override trên instance rồi hoàn tác | Bỏ khác biệt đã lưu để instance trở lại kế thừa từ nguồn | Mất cấu hình riêng đã Revert nếu không có bản sao/lịch sử để khôi phục. |

Ví dụ: B đang có `Degrees Per Second = 180` trong khi prefab gốc là 120.

- **Revert** override tốc độ ở B → B quay về **120**, theo mẫu.
- **Apply** override tốc độ từ B lên prefab nguồn → mặc định của prefab có thể trở thành **180**; A/C (nếu chưa override field) cũng nhận giá trị 180.

Có thể Apply/Revert **một thuộc tính cụ thể** hoặc nhiều override tùy thao tác. Khi dùng **Apply All** hoặc **Revert All**, cần kiểm tra danh sách thay đổi trước vì có thể bao gồm component, child hoặc nhiều field không liên quan. Không mặc định mọi override đều hợp lệ để Apply; Editor áp dụng quy tắc riêng với Transform root, prefab variant, nested prefab và loại thay đổi.

### 5.6. Thử Apply rồi Revert có kiểm soát

Sau khi xác minh A=120, B=180, C=120:

1. Chọn `Marker_B` và mở vùng **Overrides**.
2. Xác định **property override `Degrees Per Second`**; chỉ áp dụng thử nếu bạn hiểu đối tượng sẽ bị tác động.
3. Thử **Revert đúng thuộc tính này**. B phải trở về 120; A/C không đổi.
4. Nếu muốn thử Apply, đặt B lại 180 rồi chọn **Apply cho đúng thuộc tính**. Kiểm tra prefab nguồn và hai instance còn lại.
5. Sau thí nghiệm, phục hồi cấu hình mong muốn: prefab gốc = 120, B override = 180, A/C kế thừa = 120.

**Quy tắc nhóm:** Apply thay đổi từ một instance lên prefab dùng chung có thể tác động tới nhiều scene khác. Với dự án thật, hãy kiểm tra nơi prefab được sử dụng, commit trước khi thay đổi lớn và xem diff của asset trong version control.

## 6. Lưu cấu hình vào đâu cho đúng trách nhiệm?

Khi thiết kế prefab, có bốn lớp dữ liệu thường gặp:

| Loại dữ liệu | Nơi phù hợp | Ví dụ |
| --- | --- | --- |
| **Cấu trúc dùng chung** | Prefab Asset | Child mesh, collider, script quay, VFX mặc định. |
| **Giá trị mặc định** | Prefab Asset hoặc asset cấu hình dùng chung | Tốc độ quay 120, âm thanh mặc định, kích thước hitbox. |
| **Tùy biến từng thể hiện trong level** | Scene instance override | Marker B quay 180, một cánh cửa đặc biệt khóa sẵn, một kẻ địch mạnh hơn. |
| **Trạng thái gameplay tạm thời** | Biến runtime của component/hệ thống quản lý | Máu hiện tại còn 35, mục tiêu AI được chọn, cooldown còn 2 giây. |

Nên dùng **field serialize** cho các cấu hình cần chỉnh trong Editor. Ví dụ tốc độ mặc định thuộc prefab, nhưng **máu hiện tại** có thể được khởi tạo từ `maxHealth` khi object spawn rồi giảm trong lúc chơi. Không nên sửa prefab gốc mỗi khi nhân vật mất máu.

Ví dụ:

```csharp
using UnityEngine;

public class EnemyStats : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    private int currentHealth;

    private void Awake()
    {
        currentHealth = maxHealth;
    }

    public void TakeDamage(int damage)
    {
        if (damage <= 0)
        {
            return;
        }

        currentHealth = Mathf.Max(0, currentHealth - damage);
    }
}
```

`maxHealth` là **cấu hình mặc định có thể override**; `currentHealth` là **trạng thái runtime** không có `[SerializeField]` trong ví dụ này. Với các cơ chế lưu game, multiplayer hoặc object pooling, cần có quy trình khởi tạo/reset rõ ràng thay vì dựa vào việc Play Mode tự khôi phục giá trị.

### 6.1. Khi nào nên chuyển cấu hình thành ScriptableObject?

Nếu nhiều prefab khác nhau cần dùng chung **một bộ tham số độc lập với cấu trúc GameObject**, có thể tạo **ScriptableObject** làm asset cấu hình, rồi gán reference tới nó trong prefab. Ví dụ ba biến thể enemy dùng chung một asset mô tả sát thương, tốc độ và icon.

Prefab có nhiệm vụ lưu **cấu trúc, component và các reference**; ScriptableObject có thể lưu **dữ liệu cấu hình được chia sẻ**. Tuy nhiên, ScriptableObject không thay thế toàn bộ prefab, và việc sửa dữ liệu trên một asset dùng chung có thể ảnh hưởng tới tất cả nơi tham chiếu nó.

Khi chạy game, tránh sửa trực tiếp asset cấu hình dùng chung nếu chỉ muốn thay một thể hiện. Hãy sao chép dữ liệu cần thay đổi sang trạng thái runtime của instance hoặc tạo cấu hình runtime riêng khi có lý do chính đáng.

### 6.2. Tránh hiểu nhầm material dùng chung và material riêng

Một **Material asset** gán trên prefab thường được các instance cùng tham chiếu. Nếu sửa chính Material asset trong Project, mọi đối tượng sử dụng material đó có thể đổi màu/shader cùng lúc, kể cả ngoài prefab.

Ngược lại, khi dùng `renderer.material` trong code, Unity có thể tạo một bản material riêng cho renderer, làm tăng số lượng material và chi phí quản lý nếu lạm dụng. Với thay đổi màu/tính chất per-instance mà shader hỗ trợ, cân nhắc `MaterialPropertyBlock` hoặc một cơ chế dữ liệu/render phù hợp.

**Bài học:** một instance override **reference tới Material asset** là chuyện khác với việc chỉnh **nội dung của Material asset dùng chung**. Khi thử nghiệm, xác định bạn đang sửa component của instance hay asset mà nhiều object cùng sử dụng.

## 7. Prefab asset và reference đến đối tượng trong scene

Một prefab thường được tạo để dùng ở nhiều scene và có thể được `Instantiate` tại runtime. Vì thế, **Prefab Asset không nên phụ thuộc vào reference trực tiếp tới GameObject chỉ tồn tại trong một scene cụ thể**.

Ví dụ, prefab `Enemy` cần biết nơi xuất hiện, Player cần đuổi theo hoặc thanh máu trên HUD:

- **Reference nội bộ prefab:** root có thể giữ field trỏ tới child `WeaponSocket`, `Animator`, `AudioSource` hoặc `MeshRenderer` thuộc chính prefab. Các reference nội bộ thường được remap đúng theo từng instance khi Unity tạo bản sao.
- **Reference ngoài prefab tới scene:** một **scene instance** có thể có override trỏ tới object trong cùng scene khi được cấu hình phù hợp.
- **Reference runtime:** đối với prefab asset được spawn nhiều nơi, hệ thống tạo instance nên truyền Player, camera, spawn point, manager hoặc dữ liệu bối cảnh vào instance **sau khi tạo** bằng phương thức/hợp đồng rõ ràng.

Không nên dùng `GameObject.Find("Player")` trong mỗi enemy prefab để “chữa” thiếu reference; cách đó mơ hồ khi có nhiều người chơi, có thể thất bại nếu spawn khác thời điểm, và tốn công tra cứu khi lặp liên tục.

**Quan trọng về vòng đời:** các callback như `Awake`/`OnEnable` có thể chạy ngay trong quá trình `Instantiate`, trước khi lời gọi trả về để bạn cấu hình instance. Nếu script cần reference do hệ thống spawn truyền vào, hãy thiết kế **Initialize/SetTarget** và chỉ sử dụng reference khi nó đã sẵn sàng, hoặc tạo instance ở trạng thái chưa kích hoạt và kích hoạt sau khi cấu hình khi quy trình phù hợp.

## 8. Tạo prefab instance ở runtime bằng Instantiate

Một prefab không chỉ được kéo sẵn vào scene. Khi gameplay yêu cầu sinh enemy, đồng xu, đạn, hiệu ứng hoặc đối tượng trang trí, bạn có thể **Instantiate** prefab trong C#.

### 8.1. Script sinh marker từ prefab

Tạo file **`Assets/Scripts/MarkerSpawner.cs`**:

```csharp
using UnityEngine;

public class MarkerSpawner : MonoBehaviour
{
    [Header("Prefab and scene references")]
    [SerializeField] private SpinMarker markerPrefab;
    [SerializeField] private Transform spawnPoint;

    [Header("Optional per-instance configuration")]
    [SerializeField] private bool overrideSpawnSpeed = false;
    [SerializeField, Min(0f)] private float spawnedSpeed = 60f;

    private SpinMarker spawnedInstance;

    private void Start()
    {
        if (markerPrefab == null || spawnPoint == null)
        {
            Debug.LogError(
                "MarkerSpawner can markerPrefab va spawnPoint.",
                this
            );
            enabled = false;
            return;
        }

        spawnedInstance = Instantiate(
            markerPrefab,
            spawnPoint.position,
            spawnPoint.rotation
        );

        // Chỉ thay instance được tạo ở runtime.
        if (overrideSpawnSpeed)
        {
            spawnedInstance.SetSpeed(spawnedSpeed);
        }
    }
}
```

Cách dùng:

1. Trong Hierarchy, tạo **Empty GameObject → Spawner** và một Empty GameObject khác tên **SpawnPoint** đặt ở vị trí `(0, 0, 4)`.
2. Gắn `MarkerSpawner` lên `Spawner`.
3. Kéo **Prefab Asset `SpinMarker.prefab`** từ Project vào field **Marker Prefab**. Do field có kiểu `SpinMarker`, Unity lấy component `SpinMarker` trên root của prefab; nếu prefab không có component đó, cần sửa cấu trúc prefab.
4. Kéo GameObject **SpawnPoint** từ Hierarchy vào field **Spawn Point**.
5. Thử **Override Spawn Speed = false**: instance runtime nhận tốc độ mặc định của prefab.
6. Tắt Play, bật **Override Spawn Speed = true**, đặt **Spawned Speed = 45**, Play lại: chỉ instance vừa sinh được đổi tốc độ sang 45.

**Vì sao khai báo `SpinMarker markerPrefab` thay vì một tên prefab dạng chuỗi?** Field lưu reference tới asset/component rõ ràng, IDE kiểm tra được kiểu và bạn không cần tìm object theo tên trong Hierarchy hoặc tự nạp asset từ một đường dẫn dễ đổi.

Hệ thống lấy **giá trị trả về của `Instantiate`** để có reference tới **đúng instance vừa sinh**. Gọi `SetSpeed` trên instance ấy thay đổi trạng thái của nó trong Play Mode; không tự Apply thay đổi lên prefab asset trên đĩa.

### 8.2. Khác biệt giữa ba cách thay tốc độ

Giả sử prefab gốc có tốc độ 120:

| Thao tác | Đối tượng thay đổi | Những thể hiện khác |
| --- | --- | --- |
| Chỉnh `degreesPerSecond = 150` trong Prefab Mode | Giá trị mặc định của Prefab Asset | Instance chưa override field nhận 150. |
| Chỉnh tốc độ của `Marker_B` thành 180 ở Edit Mode | Override của instance B trong scene | A/C vẫn kế thừa mặc định hiện tại. |
| Gọi `spawnedInstance.SetSpeed(45)` khi Play | Giá trị runtime của instance vừa sinh | Prefab gốc và các instance khác không tự đổi. |

Nếu muốn lưu trạng thái runtime thành dữ liệu cho lần chơi sau, cần thiết kế hệ thống **save game** hoặc cấu hình asset/scene đúng chủ đích. Việc thay field trong Play Mode không phải cơ chế lưu game.

### 8.3. Khi cần sinh nhiều instance

Bạn có thể tạo nhiều instance từ cùng prefab và cấu hình mỗi bản theo vị trí/độ khó:

```csharp
// Ví dụ: đặt trong phương thức của một MonoBehaviour
// khi markerPrefab là field kiểu SpinMarker.
for (int i = 0; i < 3; i++)
{
    Vector3 position = new Vector3(i * 3f, 0f, 0f);

    SpinMarker instance = Instantiate(
        markerPrefab,
        position,
        Quaternion.identity
    );

    instance.SetSpeed(60f + i * 30f);
}
```

Kết quả là ba bản sao với tốc độ lần lượt **60, 90, 120 độ/giây**. Đây là phép sinh đối tượng lúc chạy; nếu muốn tạo hàng trăm hoặc hàng nghìn đối tượng lặp đi lặp lại, nên xem xét **object pooling** để giảm chi phí tạo/hủy liên tục, đo bằng Profiler trên thiết bị đích và điều chỉnh dựa vào tải thực tế.

## 9. Prefab Variant và Nested Prefab

### 9.1. Prefab Variant: một mẫu kế thừa mẫu khác

Giả sử game có ba loại marker:

- `SpinMarker`: cấu trúc, script, child và giá trị mặc định.
- `SpinMarkerFast`: dùng cùng cấu trúc, nhưng tốc độ mặc định 240.
- `SpinMarkerReverse`: dùng cùng cấu trúc, nhưng đảo chiều quay.

Nếu tạo ba prefab hoàn toàn độc lập, việc thêm một component mới vào marker có thể phải chỉnh cả ba. **Prefab Variant** là một Prefab Asset dẫn xuất, giữ liên kết tới prefab cơ sở và chỉ lưu **khác biệt cần thiết**.

Ví dụ cấu trúc kế thừa:

```text
SpinMarker.prefab            (base)
├── SpinMarker: speed = 120
└── VisualCube

SpinMarkerFast.prefab        (variant của SpinMarker)
└── override: speed = 240

SpinMarkerReverse.prefab     (variant của SpinMarker)
└── override: reverseDirection = true
```

Khi sửa VisualCube chung ở base prefab, các variant thường nhận thay đổi nếu không có override xung đột. Khi sửa thuộc tính đã override của variant, giá trị riêng của variant được giữ.

**Tạo variant:** trong Project/Hierarchy, sử dụng thao tác tạo **Prefab Variant** có sẵn của Editor (ví dụ kéo một prefab instance từ Hierarchy vào Project rồi chọn tạo Variant khi Unity đưa ra lựa chọn, hoặc dùng menu tạo variant ở phiên bản hỗ trợ). Kiểm tra biểu tượng/liên kết để chắc chắn asset mới thực sự kế thừa base prefab, không phải một bản sao tách rời.

### 9.2. Nested Prefab: ghép các mẫu với nhau

**Nested Prefab** là một prefab chứa instance của một prefab khác trong Hierarchy bên trong nó. Ví dụ:

```text
Enemy.prefab
├── Body
├── WeaponSocket
│   └── Sword.prefab (nested instance)
└── HealthBar.prefab (nested instance)
```

Khi sửa prefab `Sword`, những nơi dùng Sword còn kế thừa thuộc tính có thể nhận thay đổi. Khi cấu hình Sword riêng trong `Enemy`, những override có thể thuộc về **nested prefab instance** bên trong prefab cha.

**Lưu ý khi Apply:** với Prefab Variant và Nested Prefab, Editor có thể cho lựa chọn nguồn muốn Apply: prefab cơ sở, variant hoặc nested prefab liên quan. Chọn sai nguồn có thể thay đổi nhiều đối tượng không mong muốn. Hãy kiểm tra tên asset đích trong UI trước khi Apply thay đổi dùng chung.

### 9.3. Chọn prefab gốc, variant hay override scene?

| Nhu cầu | Nên xem xét |
| --- | --- |
| Một mẫu dùng chung cho nhiều scene | **Prefab gốc**. |
| Hai loại enemy/đèn/cửa cùng cấu trúc, nhưng có cấu hình mặc định khác nhau có ý nghĩa tái sử dụng | **Prefab Variant**. |
| Một instance đặc biệt chỉ xuất hiện ở vị trí cụ thể trong level | **Scene instance override**. |
| Một vũ khí hoặc UI được tái sử dụng làm thành phần trong prefab khác | **Nested Prefab**. |
| Thay đổi chỉ tồn tại trong lượt chơi (máu hiện tại, cooldown, target được chọn) | **Trạng thái runtime**, không tự sửa prefab asset. |
| Nhiều prefab chia sẻ một bộ dữ liệu độc lập cấu trúc | Cân nhắc **ScriptableObject** hoặc nguồn cấu hình phù hợp. |

Không phải mọi instance khác nhau đều cần một variant mới. Quá nhiều variant cho các khác biệt nhỏ, riêng lẻ cũng có thể làm Project khó quản lý.

## 10. Prefab Mode, Apply, Revert và Unpack

### 10.1. Làm việc trong Prefab Mode

**Prefab Mode** cho phép biên tập cấu trúc prefab mà không phải chỉnh nhầm một instance trong scene. Unity thường cung cấp cách mở prefab asset trong bối cảnh riêng hoặc trong context của scene, tùy phiên bản.

Trong Prefab Mode, bạn có thể:

- thêm/bỏ component;
- thêm child, chỉnh Transform local;
- thiết lập Collider, Renderer, Animator, AudioSource, script C#;
- gán reference nội bộ prefab (ví dụ root tham chiếu đến `VisualCube`);
- thay giá trị mặc định của field serialize.

Hãy kiểm tra **đang chỉnh prefab nào**, nhất là với nested prefab. Nếu prefab có rất nhiều instance ở các scene khác, ưu tiên thay đổi có phạm vi rõ ràng và review diff sau khi lưu.

### 10.2. Apply/Revert trong instance

Giả sử bạn chỉ muốn đổi tốc độ của B. Thay field trên B → **override**. Nếu sau đó dùng **Apply** lên prefab, bạn đã biến thay đổi riêng thành thay đổi chung. Nếu dùng **Revert**, B trở về giá trị kế thừa.

Khi cần bỏ toàn bộ sự khác biệt của instance, **Revert All** có thể nhanh, nhưng phải kiểm tra danh sách thay đổi trước. Nó có thể ảnh hưởng cả cấu hình component hoặc child mà một người khác đã cố ý chỉnh cho level đó.

Khi cần đưa nhiều thay đổi vào mẫu, **Apply All** có thể hữu ích, nhưng có thể kéo theo những thay đổi chưa được nhóm đánh giá. Nếu có thể, Apply từng thay đổi có chủ đích để dễ review.

### 10.3. Unpack prefab là gì?

**Unpack Prefab** phá liên kết prefab ở mức đối tượng được unpack, khiến cấu trúc trở thành GameObject thông thường theo phạm vi thao tác. Các biến thể Unpack và Completely Unpack có thể xử lý nested prefab khác nhau; hãy xem phạm vi của thao tác trong Editor đang dùng.

Unpack không phải cách thông thường để “chỉnh riêng một màu” hay “thay một tốc độ” — những việc đó thường giải quyết bằng instance override. Chỉ Unpack khi có lý do tách hẳn khỏi nguồn mẫu, vì sau khi tách, cập nhật prefab gốc không còn tự lan đến phần đã mất liên kết.

## 11. Lưu asset, scene và bảo toàn liên kết khi dùng version control

Các file liên quan thường có vai trò khác nhau:

```text
Assets/
├── Prefabs/
│   ├── SpinMarker.prefab
│   └── SpinMarker.prefab.meta
├── Scripts/
│   ├── SpinMarker.cs
│   ├── SpinMarker.cs.meta
│   └── MarkerSpawner.cs
├── Materials/
│   └── MarkerMaterial.mat
└── Scenes/
    └── PrefabDemo.unity
Packages/
ProjectSettings/
```

- File **`.prefab`** lưu dữ liệu prefab; **`.unity`** lưu scene và những override của instance đặt trong scene.
- File **`.meta`** giữ thông tin định danh/nhập asset quan trọng. Cần commit file `.meta` cùng asset tương ứng; xóa hoặc tạo lại `.meta` không chủ đích có thể làm mất reference.
- **`Packages`** và **`ProjectSettings`** giúp giữ dependency và cấu hình dự án phù hợp khi mở trên máy khác.
- **`Library`** là cache có thể được Unity tạo lại; thông thường không commit vào version control.
- **Script MonoBehaviour** tham chiếu theo asset script; đổi tên file/class hoặc di chuyển asset ngoài Unity không đúng cách có thể ảnh hưởng liên kết và biên dịch.

Khi làm việc nhóm, quy ước thư mục `Assets/Prefabs/Environment`, `Assets/Prefabs/Characters`, `Assets/Prefabs/UI` hoặc tương tự để người khác tìm được mẫu. Tránh tạo nhiều asset `New Prefab` không rõ mục đích và tránh thay đổi prefab dùng chung khi chưa kiểm tra tác động.

Để đánh giá hiệu năng, không mặc định dùng prefab là làm game nhanh hơn: prefab chủ yếu giúp **tái sử dụng cấu hình và tổ chức nội dung**. Chi phí lúc chạy phụ thuộc số GameObject/component, vật lý, animation, render, âm thanh và cách Instantiate/Destroy. Với số lượng instance lớn, dùng Profiler và cân nhắc pooling, batching hoặc kiến trúc tối ưu phù hợp.

## 12. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Sửa một instance nhưng các instance khác không thay đổi | Vừa tạo **override** trên scene instance, chưa chỉnh prefab nguồn. | Kiểm tra vùng Overrides và xác định đúng asset muốn sửa; chỉnh Prefab Mode nếu thay mặc định chung. |
| Đổi prefab gốc nhưng riêng một instance vẫn giữ số cũ | Instance đã override thuộc tính đó. | Kiểm tra property override; Revert nếu muốn kế thừa giá trị mới. |
| Apply xong nhiều object thay đổi ngoài dự kiến | Đã đưa cấu hình riêng lên prefab nguồn dùng chung. | Xem asset đích, phạm vi Apply và version control; chỉ Apply các thay đổi thật sự chung. |
| Đổi thông số trong code nhưng Inspector vẫn có giá trị cũ | Giá trị đã được serialize trong prefab/instance. | Sửa field trong Prefab Mode/Inspector hoặc thiết lập lại có chủ đích; không coi field initializer là phép cập nhật hàng loạt. |
| Runtime clone không có component mong muốn | Prefab asset thiếu component hoặc field đang tham chiếu nhầm asset. | Mở prefab asset, kiểm tra root/child và loại của field `markerPrefab`. |
| Prefab asset không lưu reference tới Player trong scene | Scene object có vòng đời riêng, không phải reference bền vững trên asset dùng lại nhiều scene. | Truyền reference khi spawn, cấu hình trên scene instance hoặc dùng hệ thống đăng ký rõ ràng. |
| Sửa màu Material trên một object rồi tất cả object cùng đổi | Đã sửa **Material asset dùng chung**. | Phân biệt material reference với material asset; dùng material riêng/PropertyBlock nếu cần per-instance. |
| Dừng Play thì mất tốc độ mới chỉnh | Thay đổi xảy ra trong Play Mode, không được lưu vào prefab/scene. | Thực hiện chỉnh sửa cấu hình ở Edit Mode hoặc dùng save game cho dữ liệu runtime. |
| Xóa asset và tạo lại làm reference bị Missing | GUID/`.meta` bị thay, hoặc component bị xóa khỏi prefab. | Khôi phục asset và `.meta` phù hợp từ version control; kiểm tra reference trong scene/Prefab Mode. |
| Prefab Variant không nhận giá trị mới từ base | Variant hoặc instance có override tại field tương ứng. | Kiểm tra chuỗi kế thừa và override ở từng cấp; Revert đúng cấp nếu cần. |
| Prefab được spawn quá nhiều làm FPS tụt | Số object/component tăng, vật lý và render nặng, hoặc Instantiate/Destroy liên tục. | Đo Unity Profiler, giới hạn tần suất spawn và cân nhắc object pooling/giảm chi phí component. |

## 13. Bài tập vận dụng

### Bài 1 — Dự đoán giá trị kế thừa

Prefab gốc có `Degrees Per Second = 80`. Ba instance A, B, C được đặt vào scene. B override thành 200; A/C giữ mặc định. Sau đó prefab gốc đổi thành 140.

**Câu hỏi:** A, B và C có tốc độ nào? Nếu Revert override tốc độ tại B, B còn bao nhiêu? Nếu thay vì Revert, Apply override 200 từ B lên prefab gốc thì A/C thay đổi thế nào?

### Bài 2 — Thiết kế nguồn dữ liệu

Một prefab `Enemy` có các thông số:

- máu tối đa: 100;
- máu hiện tại lúc spawn: 100, sau khi bị bắn còn 35;
- tốc độ di chuyển mặc định: 3;
- ở màn cuối có một enemy mạnh hơn với máu tối đa 250;
- mục tiêu Player được chọn khi enemy vừa spawn.

**Câu hỏi:** thông tin nào nên là mặc định trên prefab? Thông tin nào thuộc instance override, variant hoặc runtime? Vì sao không lưu trực tiếp máu hiện tại 35 trở lại prefab gốc?

### Bài 3 — Thử Apply/Revert

Tạo `SpinMarker.prefab` như phần thực hành. Đặt ba instance và ghi lại giá trị tốc độ. Chỉnh B thành 180, prefab thành 120, rồi thử Revert của B. Sau đó tạo override ở B một lần nữa và thử Apply có kiểm soát. Hãy ghi giá trị sau từng bước và xác nhận thao tác được thực hiện **ngoài Play Mode**.

### Bài 4 — Spawn runtime

Viết script `MarkerSpawner` với prefab reference và spawn point. Bật tùy chọn đặt tốc độ riêng cho runtime clone. Trả lời:

1. Clone được tạo có còn liên kết tới prefab asset không?
2. Việc gọi `SetSpeed(45)` khi Play có làm thay `SpinMarker.prefab` trên đĩa không?
3. Nếu cần sinh 20 marker rồi tái sử dụng thay vì liên tục Instantiate/Destroy, nên khảo sát cơ chế nào?
4. Vì sao việc kéo prefab reference vào Inspector thường tốt hơn tìm clone theo tên?

### Tự đối chiếu

**Bài 1:** Sau khi prefab đổi sang 140, A=140, B=200, C=140. Revert tại B đưa B về 140. Nếu Apply giá trị override 200 từ B lên prefab gốc, mặc định thành 200 và các instance kế thừa A/C cũng trở thành 200 (giả sử không có override khác liên quan).

**Bài 2:** `maxHealth=100` và tốc độ 3 là mặc định hợp lý trên prefab. Enemy mạnh 250 có thể là override của một instance nếu chỉ đặc biệt trong một level, hoặc Prefab Variant khi là loại enemy cần dùng lại. `currentHealth` là trạng thái runtime được khởi tạo từ maxHealth khi sinh; 35 chỉ là kết quả gameplay. Target Player truyền khi spawn hoặc qua hệ thống quản lý vòng đời, vì prefab asset không nên giữ reference đến scene object.

**Bài 3:** Kết quả đúng theo bảng mục 5: A/C kế thừa 120, B override 180. Revert B → 120. Apply B=180 lên prefab gốc → prefab và A/C kế thừa 180. Nếu có kết quả khác, kiểm tra asset nguồn, field override, trạng thái lưu scene/prefab và việc còn ở Play Mode hay không.

**Bài 4:** Clone được tạo dựa trên prefab asset nhưng các thay đổi runtime không tự lưu thành asset. `SetSpeed(45)` chỉ đổi instance được gọi. Với số lượng lớn, xem xét **object pooling** và đo Profiler. Reference kiểu `SpinMarker` trong Inspector giúp định danh đúng asset và thành phần cần tạo, không phụ thuộc chuỗi tên hoặc vị trí Hierarchy.

## 14. Checklist hoàn thành

- [ ] Biết phân biệt **Prefab Asset trong Project** với **Prefab Instance trong Hierarchy**.
- [ ] Đã dựng root có child và component C#, sau đó tạo `SpinMarker.prefab` bằng kéo GameObject từ Hierarchy vào Project.
- [ ] Đã đặt ba instance A/B/C, xác nhận giá trị kế thừa và override tốc độ của B.
- [ ] Đã sửa **mặc định trên prefab nguồn**, thấy A/C cập nhật và B giữ override.
- [ ] Đã thử Revert đúng thuộc tính và hiểu vì sao Apply có thể làm thay đổi mọi instance kế thừa.
- [ ] Biết khi nào dùng prefab gốc, scene override, variant, nested prefab và dữ liệu runtime.
- [ ] Đã chạy `MarkerSpawner`, nhận đúng instance từ `Instantiate` và thử cấu hình riêng bằng `SetSpeed`.
- [ ] Hiểu rằng giá trị sửa trong Play Mode không tự lưu vào scene/prefab.
- [ ] Phân biệt việc thay **Material asset dùng chung** với việc override giá trị/reference của một instance.
- [ ] Biết giữ `.prefab`, `.unity`, `.meta` và cấu hình dự án phù hợp trong version control.
- [ ] Biết kiểm tra **Console, Inspector, Prefab Mode** và các scene liên quan trước khi Apply thay đổi dùng chung.

**Kết quả mong đợi:** bạn tạo được một mẫu prefab tái sử dụng, đặt nhiều thể hiện có cấu hình riêng, dự đoán chính xác hiệu ứng của kế thừa/override/Apply/Revert và tạo instance bằng C# khi game đang chạy. Việc tách cấu hình mẫu khỏi thể hiện trong scene tạo nền tảng ổn định để tổ chức GameObject, xây prefab cho nhân vật, vật phẩm, giao diện, hiệu ứng và chuẩn bị tối ưu tài nguyên trước khi phát hành game Unity.
