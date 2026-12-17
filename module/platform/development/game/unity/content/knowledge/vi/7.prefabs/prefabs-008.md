# Xử lý tham chiếu bị mất, vòng phụ thuộc và thay đổi cấu trúc

**Prefab** giúp tạo nhiều GameObject từ một mẫu dùng chung. Tuy nhiên, khi dự án Unity phát triển, một thay đổi nhỏ như xóa Transform con, chuyển script sang assembly khác, thay Material, chỉnh Prefab Variant hoặc thay đổi Prefab lồng nhau có thể ảnh hưởng hàng chục Scene và instance. Trong Inspector, bạn có thể bắt gặp ô `None`, `Missing` hoặc Component `Missing (Mono Script)`; trong runtime, hệ thống có thể báo `NullReferenceException`, `MissingReferenceException` hoặc chạy sai mà không hiện lỗi rõ ràng.

Bài học thuộc chương **Prefab** của **GAME_UNITY**, hướng đến quá trình phát triển và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject, Prefab, lập trình bằng C# và MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh và quản lý tài nguyên. Nội dung tập trung vào ba vấn đề có quan hệ mật thiết: **tham chiếu bị mất**, **vòng phụ thuộc** và **thay đổi cấu trúc Prefab**. Những ví dụ và quy trình dưới đây dùng được cho Prefab nhân vật, vũ khí, kẻ địch, hiệu ứng và giao diện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Prefab Asset, Prefab instance, nested Prefab, Prefab Variant và override của instance.
- Giải thích cách Unity nhận diện Asset bằng `GUID`, tham chiếu tới đối tượng/Component bằng `fileID` và vì sao xóa rồi tạo lại một GameObject cùng tên không tự sửa liên kết cũ.
- Phân biệt `None`, `Missing (Transform)`, `Missing (Mono Script)`, lỗi tải Asset và lỗi tham chiếu tại runtime.
- Khoanh vùng lỗi bằng **Hierarchy, Inspector, Prefab Mode, Console, Project** và diff của hệ thống quản lý phiên bản.
- Nhận diện vòng phụ thuộc trong nested Prefab, Asset tham chiếu qua lại và logic `Instantiate` đệ quy.
- Lập kế hoạch thay đổi cấu trúc Prefab mà vẫn bảo vệ instance, Variant và các Scene đang sử dụng.
- Dùng `[FormerlySerializedAs]` khi đổi tên trường được serialize, hiểu giới hạn của công cụ này.
- Thực hành tạo Prefab có liên kết nội bộ, cố ý làm hỏng tham chiếu, sửa, kiểm chứng lại bằng mã C# và quy trình kiểm thử.

## 2. Nền tảng: Prefab lưu những gì?

Một **Prefab Asset** là tài nguyên được lưu trong Project, thường có đuôi `.prefab`. Prefab có thể lưu cây GameObject, Component, Transform, các giá trị serialize và tham chiếu đến tài nguyên khác. Bạn tạo **Prefab instance** bằng cách kéo Prefab từ Project vào Scene hoặc tạo từ code.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Prefab Asset** | Mẫu được lưu trong Project và có thể tái sử dụng. | `Assets/Prefabs/Weapons/TrainingBlaster.prefab`. |
| **Prefab instance** | Bản sử dụng của Prefab trong Scene hoặc runtime. | Hai khẩu `TrainingBlaster` gắn lên hai nhân vật. |
| **Nested Prefab** | Một instance của Prefab khác nằm trong cấu trúc Prefab cha. | `Weapon.prefab` chứa `MuzzleVFX.prefab`. |
| **Prefab Variant** | Prefab kế thừa Prefab cơ sở và có các thay đổi/override riêng. | `Blaster_Rare.prefab` thay Material và sát thương. |
| **Override** | Giá trị/thay đổi của instance khác với Prefab nguồn. | Một khẩu súng trong Scene có Scale khác mặc định. |
| **Apply / Revert** | Đưa thay đổi từ instance về Asset nguồn phù hợp hoặc bỏ override. | Áp dụng thay đổi muzzle cho tất cả instance, hoặc hoàn nguyên riêng instance. |

**Một tên giống nhau không chứng minh đó là cùng đối tượng.** Khi bạn xóa một GameObject con rồi tạo GameObject khác cùng tên, đối tượng mới có danh tính serialize khác. Một trường tham chiếu tới đối tượng cũ có thể bị mất liên kết.

### 2.1. Mối quan hệ giữa Prefab và các Scene

```mermaid
flowchart TD
    A["TrainingBlaster.prefab<br/>Prefab Asset gốc"]
    V["TrainingBlaster_Rare.prefab<br/>Prefab Variant"]
    S1["Level01.unity<br/>Prefab instance A"]
    S2["Level02.unity<br/>Prefab instance B"]
    N["MuzzleFlash.prefab<br/>Nested Prefab"]
    A -->|"Làm mẫu cho"| V
    A -->|"Sinh instance"| S1
    V -->|"Sinh instance"| S2
    A -->|"Chứa instance lồng"| N
    S1 -.->|"Lưu một số override"| S1
    S2 -.->|"Lưu một số override"| S2
```

Một thay đổi trên Prefab gốc có thể lan tới các instance và Variant, **trừ những thuộc tính đang có override hoặc quy tắc kế thừa riêng**. Một thay đổi trên instance trong Scene có thể chỉ ảnh hưởng instance đó cho đến khi bạn chủ động Apply về Asset.

## 3. Unity nhận diện tham chiếu bằng GUID và fileID

Unity dùng hệ thống serialize để lưu nhiều liên kết giữa Asset và GameObject/Component. Khi dùng **Asset Serialization: Force Text** (nếu phiên bản Unity hỗ trợ), nhiều Prefab và Scene được lưu theo dạng văn bản YAML có thể kiểm tra bằng công cụ diff.

Hai thành phần thường gặp:

- **GUID** trong tệp `.meta` xác định một Asset. Ví dụ `TrainingBlaster.prefab` đi kèm `TrainingBlaster.prefab.meta`. Khi chuyển Asset bằng thao tác đúng trong Unity Project window, danh tính Asset thường được giữ.
- **fileID** xác định đối tượng được serialize bên trong một tệp Asset/Scene cụ thể, như một Component hoặc GameObject trong Prefab. Tham chiếu tới đối tượng nội bộ hoặc đối tượng trong Asset khác có thể dùng kết hợp fileID với GUID và thông tin bổ sung.

Ví dụ **minh họa cấu trúc tham chiếu**, không phải đoạn YAML để dán đè vào tệp thật:

```yaml
# Giá trị minh họa của một tham chiếu tới Asset.
someAssetReference: {fileID: 2100000, guid: abcdef0123456789abcdef0123456789, type: 2}
```

Giá trị thật và định dạng chi tiết tùy loại Asset và phiên bản Unity. **Không tự tạo hoặc thay GUID/fileID** để "ép" Unity nhận liên kết, vì một giá trị sai có thể làm đứt nhiều tham chiếu khó tìm hơn.

### 3.1. Tại sao di chuyển và đổi tên không giống xóa rồi tạo lại?

| Thao tác | Tác động thường gặp |
| --- | --- |
| Đổi tên GameObject con **đang tồn tại** trong Prefab Mode | Đối tượng vẫn là cùng instance serialize; tham chiếu trực tiếp thường được giữ. Mã tìm theo **tên/đường dẫn** có thể cần cập nhật. |
| Chuyển vị trí hoặc đổi parent của GameObject con **mà không xóa** | Tham chiếu đến chính đối tượng thường còn; logic dựa vào `Transform.Find`, local position hoặc thứ bậc có thể hỏng. |
| Xóa GameObject con rồi tạo lại GameObject cùng tên | fileID của đối tượng mới khác; các field đang trỏ tới đối tượng cũ có thể chuyển thành Missing/None. |
| Xóa rồi thêm lại cùng loại Component | Component mới có danh tính khác; field tham chiếu Component cũ cần kiểm tra và gán lại. |
| Đổi tên/di chuyển Asset trong Project window và giữ `.meta` | GUID của Asset thường giữ nguyên; tham chiếu Asset vẫn có cơ hội hoạt động. |
| Mất hoặc sinh lại tệp `.meta` | GUID có thể thay đổi, dẫn đến Missing Asset hoặc Missing Script ở nơi dùng Asset đó. |

**Nguyên tắc:** khi muốn refactor cấu trúc, ưu tiên **di chuyển/chỉnh đối tượng hiện có** thay vì xóa rồi tạo lại nếu vẫn cần giữ liên kết đến đối tượng đó.

## 4. Nhận diện đúng dạng tham chiếu bị mất

Các trạng thái dưới đây không hoàn toàn tương đương:

| Dấu hiệu | Bạn nhìn thấy ở đâu? | Nguyên nhân cần kiểm tra |
| --- | --- | --- |
| `None (Transform)` hoặc `None (GameObject)` | Một field trong Inspector | Trường chưa được gán, bị reset hoặc bị xóa giá trị. Không phải lúc nào cũng là lỗi. |
| `Missing (Transform)`, `Missing (Material)` hoặc tương tự | Field serialized trong Inspector | Từng trỏ tới một đối tượng/Asset nay không còn được giải quyết đúng. |
| `Missing (Mono Script)` | Component trên GameObject hoặc Prefab | Unity không tìm được/không nạp được class script tương ứng với thông tin đã lưu. |
| `NullReferenceException` | Console ở runtime | Mã đang truy cập thành viên qua tham chiếu `null`; cần đọc stack trace. |
| `MissingReferenceException` | Console ở runtime | Mã dùng Unity Object đã bị hủy hoặc tham chiếu không hợp lệ theo cơ chế Unity. |
| Tài nguyên hiển thị sai nhưng Console không có Error | Game/Scene/Inspector | Có thể gán nhầm Asset hợp lệ, ghi đè Prefab không đúng hoặc logic dùng sai mục tiêu. |

Một trường `None` có thể là **tùy chọn** và hoàn toàn hợp lệ. Cần xác định hợp đồng của Component trước khi xem nó là lỗi. Ngược lại, một reference **không null nhưng trỏ sai đối tượng** vẫn có thể gây lỗi gameplay và không bị công cụ kiểm tra Missing phát hiện.

### 4.1. Missing Script khác Missing Transform

**Missing Script** liên quan tới Component C# mà Unity không còn kết nối được với mã thực thi. Những nguyên nhân thường gặp:

1. Tệp `.cs` bị xóa hoặc chưa được đồng bộ từ hệ thống quản lý phiên bản.
2. Tệp `.meta` của script bị thay GUID so với khi Prefab được lưu.
3. Lớp `MonoBehaviour` được đổi tên, chuyển namespace/assembly hoặc thay đổi định nghĩa theo cách Unity không còn nhận diện phù hợp.
4. Dự án có lỗi biên dịch, assembly definition hoặc package khiến script không được nạp bình thường.

**Cách xử lý:** đọc **Console** trước; xác nhận tệp script, tên class, namespace, assembly, `.meta` và thay đổi gần đây. Ưu tiên khôi phục đúng script/Meta từ version control và chờ Editor import/compile lại.

**Đừng vội nhấn Remove Missing Script** nếu Component còn dữ liệu cần khôi phục. Xóa Component thiếu script có thể loại bỏ các giá trị serialize đã lưu trong Prefab/Scene, khiến việc phục hồi khó hơn.

**Missing Transform/Material/Asset** thường liên quan đối tượng đích đã bị xóa, thay thế hoặc GUID/fileID không còn khớp. Hãy kiểm tra **đối tượng mà field từng trỏ tới** thay vì sửa file script một cách ngẫu nhiên.

### 4.2. Chẩn đoán theo thứ tự ít rủi ro

1. **Xác định nơi báo lỗi:** Prefab Asset đang mở trong Prefab Mode, Prefab Variant, instance trong Scene hay GameObject tạo ở runtime?
2. **Chụp lại trạng thái/ghi chú field bị lỗi:** tên Component, field, Prefab nguồn, Scene/instance và dấu hiệu `None`/`Missing`.
3. **Đọc Console:** sửa lỗi biên dịch trước vì lỗi compile có thể khiến trạng thái Inspector không phản ánh đầy đủ tình hình.
4. **Kiểm tra Asset và `.meta`:** đối tượng hoặc script có được di chuyển, xóa, restore hay tạo lại không? Dùng lịch sử version control để biết thay đổi.
5. **Kiểm tra Prefab gốc và Variant:** field bị mất ở Asset gốc hay chỉ ở một override của instance?
6. **Gán lại bằng Inspector/Prefab Mode** hoặc khôi phục chính đối tượng cần thiết; tránh sửa GUID/fileID bằng tay.
7. **Lưu, mở lại và chạy thử** nơi dùng Prefab; xác nhận giá trị còn sau reload, không chỉ hết dòng lỗi ở một lần Play.

Nếu lỗi chỉ xảy ra trong **một Scene**, cần kiểm tra override của instance trong Scene đó. Nếu **mọi instance đều lỗi**, cần bắt đầu từ Prefab gốc, Variant chung hoặc Asset phụ thuộc của chúng.

## 5. Các tham chiếu không được lưu theo cách bạn mong đợi

Không phải mọi giá trị trong C# đều được Unity serialize thành tham chiếu có thể kéo thả trong Inspector.

### 5.1. Tham chiếu tới đối tượng cùng Prefab

Một Component trên `TrainingBlaster.prefab` có thể lưu tham chiếu đến Transform con `Muzzle` hoặc ParticleSystem con `MuzzleFlash` trong cùng Prefab. Đây là **liên kết nội bộ** hợp lý khi cây Prefab được lưu đúng.

Nếu xóa `Muzzle` và tạo lại một Empty mới cùng tên, bạn phải **xem lại mọi field** từng trỏ tới Transform cũ, cũng như các script dùng `Transform.Find("Muzzle")`.

### 5.2. Tham chiếu tới Scene Object từ Prefab Asset

**Prefab Asset không nên phụ thuộc trực tiếp vào GameObject chỉ tồn tại trong một Scene cụ thể.** Các Scene có vòng đời mở/tải độc lập; liên kết tới Scene Object không thể được lưu bền vững trong Prefab Asset giống tham chiếu nội bộ Prefab thông thường.

Ví dụ: một `Enemy.prefab` không nên lưu trong Asset trường `targetPlayer` trỏ thẳng vào `Player` của `Level01.unity`. Thay vào đó, gán mục tiêu **cho instance ở runtime** hoặc dùng dịch vụ/event/đối tượng quản lý có vòng đời rõ ràng.

Một Prefab **instance nằm trong Scene** có thể có những override tham chiếu tới GameObject khác trong cùng Scene, nhưng **Apply** override này về Prefab Asset gốc không phải lúc nào cũng hợp lệ. Đừng giả định vì Inspector cho chọn đối tượng ở Scene thì tham chiếu ấy sẽ được lưu trong Prefab Asset dùng chung.

### 5.3. Field, property và interface

Unity serialize các **field** theo quy tắc của nó; một property C# thông thường không tự thành dữ liệu lưu trong Prefab. Ví dụ:

```csharp
using UnityEngine;

public sealed class TargetHolder : MonoBehaviour
{
    [SerializeField] private Transform target; // Được Unity xem xét serialize.
    public Transform Target => target;          // Property đọc, không tự là field Inspector.
}
```

Field có kiểu interface C# thuần cũng **không mặc nhiên** được Inspector hỗ trợ như tham chiếu Unity Component theo kiểu kéo thả thông thường. Khi cần gán qua Inspector, có thể lưu một `MonoBehaviour`/`GameObject` thích hợp rồi kiểm tra interface ở runtime, hoặc dùng cơ chế serialization có chủ đích.

## 6. Vòng phụ thuộc: không phải mọi vòng đều giống nhau

**Vòng phụ thuộc** (*dependency cycle*) xảy ra khi một chuỗi phụ thuộc dẫn quay trở lại điểm xuất phát, ví dụ `A → B → C → A`. Trong Unity cần phân biệt ít nhất ba loại:

| Loại | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Vòng lồng Prefab** | Prefab A chứa B, B lại chứa A. | Cấu trúc đệ quy không thể mở rộng thành cây hữu hạn; Unity thường ngăn kiểu nested Prefab tạo vòng như vậy. |
| **Vòng tham chiếu Asset/Component** | A giữ field tham chiếu B; B giữ field tham chiếu A. | Dễ gây phụ thuộc chặt, khó thay đổi/nạp/dọn, hoặc gọi khởi tạo theo vòng; bản thân hai tham chiếu không nhất thiết đã là lỗi. |
| **Vòng gọi hoặc sinh đối tượng runtime** | A tạo B trong `Awake`; B lại tạo A trong `Awake`. | Có thể tạo vô hạn GameObject, gây tràn stack, tăng bộ nhớ hoặc làm treo trò chơi. |

### 6.1. Vòng trong cây Transform khác vòng tham chiếu C#

Một GameObject chỉ có **một Transform cha trực tiếp**. Unity không cho một Transform trở thành tổ tiên của chính nó theo cấu trúc Hierarchy hợp lệ. Do đó cây cha–con không phải nơi bạn có thể tạo một vòng hợp lệ kiểu `A.parent = B` và `B.parent = A`.

Tuy vậy, hai Component trên những GameObject khác nhau **có thể giữ tham chiếu lẫn nhau**. Ví dụ `Health` thông báo cho `HealthUI`, còn `HealthUI` giữ tham chiếu tới `Health` để đọc giá trị hiện tại. Mẫu này chưa tự động sai; vấn đề xuất hiện khi khởi tạo, gọi sự kiện hoặc quản lý vòng đời trở nên khó kiểm soát.

### 6.2. Vòng nested Prefab

Giả sử:

```text
Enemy.prefab
└── Weapon.prefab (nested instance)
    └── Enemy.prefab (nếu cho phép sẽ tạo vòng)
```

Unity có cơ chế hạn chế các cấu trúc Prefab lồng trực tiếp hoặc gián tiếp theo vòng. Nếu thao tác tạo nested Prefab bị từ chối, đừng cố bypass bằng cách sửa YAML.

**Thiết kế thay thế:** giữ `Enemy.prefab` chứa instance `Weapon.prefab`, nhưng `Weapon.prefab` không chứa lại `Enemy.prefab`. Nếu Weapon cần liên hệ tới Enemy sở hữu nó, nhận tham chiếu tới Component chủ sở hữu **tại runtime** khi spawn/gắn Weapon.

### 6.3. Vòng tạo instance trong mã

Đây là ví dụ **luồng sai về mặt thiết kế**, không phải đoạn mã nên chạy thử:

```text
Enemy.Awake()
  -> Instantiate(WeaponPrefab)
Weapon.Awake()
  -> Instantiate(EnemyPrefab)
Enemy.Awake()
  -> Instantiate(WeaponPrefab)
  -> ...
```

Mỗi instance vừa tạo lại sinh instance tiếp theo. Pooling không chữa được vòng gọi sai: bạn vẫn cần thiết kế một điểm điều phối và điều kiện kết thúc.

**Cách sửa:** một `SpawnCoordinator` hoặc hệ thống gameplay sở hữu quy trình tạo Enemy/Weapon; Enemy chỉ nhận tham chiếu Weapon đã tạo, Weapon chỉ biết chủ sở hữu thông qua một phương thức khởi tạo. Không tự sinh chéo trong `Awake` hoặc `OnEnable` khi không có giới hạn và quy tắc rõ ràng.

### 6.4. Chuỗi phụ thuộc nên có hướng

Ví dụ vũ khí phát đạn và hiệu ứng:

```mermaid
flowchart LR
    S["Gameplay/SpawnCoordinator"]
    W["Weapon.prefab"]
    P["Projectile.prefab"]
    V["HitVFX.prefab"]
    S -->|"Tạo/gắn"| W
    W -->|"Yêu cầu bắn"| P
    P -->|"Yêu cầu hiệu ứng"| V
```

Trong sơ đồ này, `HitVFX.prefab` không cần tham chiếu ngược tới `Weapon.prefab`. Nếu VFX cần biết ai gây đòn đánh, gửi dữ liệu như vị trí, màu hoặc mức sát thương khi tạo hiệu ứng. Cách này giúp Prefab có thể được tái sử dụng ở nhiều hệ thống.

### 6.5. Cách tìm vòng phụ thuộc

1. Liệt kê các Prefab/Component liên quan và **field tham chiếu tới Prefab khác**, kể cả nested Prefab và Variant.
2. Ghi mũi tên `A → B` khi A cần B để tạo, khởi tạo hoặc vận hành.
3. Đi theo từng chuỗi cho đến khi kết thúc hoặc quay lại kiểu đã gặp.
4. Nếu có vòng, xác định **vòng tham chiếu dữ liệu hợp lệ** hay **vòng gọi/tạo instance không có điểm dừng**.
5. Chọn một chủ sở hữu/cơ chế phối hợp bên ngoài, tách sự kiện hoặc truyền dữ liệu runtime để bẻ vòng không cần thiết.
6. Kiểm tra lại với các Prefab Variant và Scene đang sử dụng, vì thay đổi một phía có thể làm lộ phụ thuộc ở phía còn lại.

**Không phải mọi vòng tham chiếu hai chiều đều phải loại bỏ.** Quyết định dựa trên rủi ro thật: thứ tự khởi tạo, thay đổi cấu trúc, tải/unload Scene, chuỗi gọi callback và khả năng kiểm thử độc lập.

## 7. Thay đổi cấu trúc Prefab ảnh hưởng tới những gì?

"Thay đổi cấu trúc" gồm nhiều loại khác nhau, tác động tới dữ liệu serialize và hành vi.

| Thay đổi | Ảnh hưởng cần kiểm tra |
| --- | --- |
| Đổi tên GameObject/Transform con | Mã tìm theo chuỗi tên, animation binding dựa đường dẫn, công cụ Editor hoặc test tự động. |
| Chuyển parent hoặc đổi thứ bậc | Local Position/Rotation/Scale, UI layout, animation path, code dùng `Transform.Find`, Collider và điểm gắn. |
| Xóa/đổi một Component | Field tham chiếu tới Component cũ, các lệnh `GetComponent`, `RequireComponent` và dữ liệu serialize của Component đó. |
| Thêm Component mới | Thứ tự khởi tạo, trách nhiệm trùng lặp, dependency của script, cấu hình Prefab và Variant. |
| Thay Mesh, Material, Animator Controller | Hình ảnh, shader/Animation, render pipeline và hiệu năng. |
| Thay Rigidbody/Collider | Vật lý, kích thước hitbox, layer và mã xử lý va chạm. |
| Đổi hierarchy của UI | `RectTransform`, Layout Group, animation, navigation, đường dẫn tham chiếu. |
| Chuyển một phần cây sang nested Prefab | Ranh giới sở hữu, override, tham chiếu tới đối tượng con, quyền Apply/Revert. |
| Thay Prefab cơ sở của Variant | Các inherited object/Component và override của Variant có thể thay đổi hoặc không còn hợp lệ. |

**Một Prefab nhìn giống cũ chưa chắc tương thích.** Bạn có thể tạo một Transform mới ở cùng vị trí và đặt cùng tên nhưng làm mất tham chiếu serialized của nhiều script.

### 7.1. Điều gì xảy ra với override của instance?

Ví dụ `Enemy.prefab` có:

```text
Enemy (root)
├── Visual
├── Hitbox
└── FirePoint
```

Trong Scene có một instance đã override `FirePoint.localPosition`. Khi bạn sửa vị trí mặc định của `FirePoint` trên Asset gốc:

- Các instance không override thuộc tính liên quan thường nhận giá trị mới.
- Instance đã override giá trị đó có thể **giữ override riêng**, không nhất thiết nhận giá trị mặc định mới.
- Nếu bạn **xóa FirePoint rồi tạo mới cùng tên**, override và mọi field tham chiếu tới đối tượng cũ cần được kiểm tra, vì đây là đối tượng serialize khác.

Unity biểu diễn override của Prefab trong Inspector/Overrides UI, đôi khi có chỉ dấu trực quan trên thuộc tính. Hãy xem danh sách override trước khi nhấn **Apply All**, **Revert All** hoặc thao tác tương đương.

### 7.2. Nested Prefab và Variant

Khi một Prefab cha chứa nested instance:

- **Prefab con** có Asset nguồn riêng; thay đổi trên con có thể lan tới nhiều nơi cùng dùng con.
- **Prefab cha** có thể lưu override trên nested instance; những override đó có thể che giá trị mới của Prefab con.
- Khi mở Prefab Mode, cần biết bạn đang chỉnh **Prefab nguồn nào**; thay đổi trong Context/Isolation hoặc thông qua nested instance có thể dẫn tới kết quả khác nhau.

Với **Prefab Variant**, hãy phân biệt thay đổi trên **base Prefab** và thay đổi trên **Variant**. Một sửa chữa chỉ thực hiện trên Variant có thể không giúp những instance đang dùng base Prefab, và ngược lại. Khi thay đổi base Prefab, hãy kiểm tra các Variant quan trọng vì override có thể che thay đổi hoặc trở nên không còn phù hợp.

### 7.3. Unpack không phải là cách sửa lỗi tham chiếu chung

Thao tác **Unpack Prefab** làm mất một phần liên kết giữa instance được unpack và nguồn Prefab; tùy lựa chọn/phiên bản, các nested Prefab có thể vẫn giữ liên kết hoặc cũng bị unpack. Dùng Unpack khi **thật sự muốn biến instance thành cây GameObject độc lập**, không dùng như phản xạ mỗi khi Inspector báo Missing.

Việc unpack thường khiến thay đổi Prefab gốc không còn truyền tới phần đã tách. Đó là quyết định kiến trúc cần được review, đặc biệt trong Scene do nhiều thành viên cùng chỉnh.

## 8. Đổi tên trường C# mà không mất dữ liệu Prefab

Unity thường lưu giá trị của các **serialized field** theo tên trường. Đổi tên một field có thể khiến giá trị cũ không còn được gán vào field mới khi tải Prefab, dù kiểu dữ liệu không đổi.

Ví dụ trước khi refactor:

```csharp
using UnityEngine;

public sealed class WeaponSettings : MonoBehaviour
{
    [SerializeField] private float shotSpeed = 20f;
}
```

Nếu bạn đổi tên field `shotSpeed` thành `projectileSpeed` mà không hỗ trợ migration, Prefab cũ có thể đánh mất giá trị đã cấu hình riêng. Giải pháp cho **thao tác đổi tên field** là `FormerlySerializedAs`:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public sealed class WeaponSettings : MonoBehaviour
{
    [FormerlySerializedAs("shotSpeed")]
    [SerializeField] private float projectileSpeed = 20f;
}
```

Attribute này giúp Unity nhận biết **tên trường cũ** khi deserialize dữ liệu vào **trường mới**. Sau khi sửa mã, hãy mở Prefab và các instance/Variant liên quan để xác nhận giá trị `projectileSpeed` được giữ, lưu lại khi thích hợp và kiểm tra version control.

**Giới hạn cần nhớ:**

- `FormerlySerializedAs` hỗ trợ **đổi tên trường serializable**, không tự cứu một GameObject/Transform đã bị xóa hoặc một Asset có GUID sai.
- Nó không phải công cụ thay thế an toàn cho mọi lần **đổi kiểu dữ liệu**, ví dụ từ `Transform` sang `GameObject` hoặc từ `float` sang một class cấu hình hoàn toàn khác.
- Nó không tự giải quyết `Missing (Mono Script)` khi Unity không còn nhận diện Component script.
- Với migration phức tạp, nên lập kế hoạch chuyển dữ liệu theo từng phiên bản hoặc viết công cụ Editor migration riêng, rồi kiểm chứng các Prefab/Variant/Scene thực tế trước khi loại bỏ cấu trúc cũ.

## 9. Thực hành: tạo Prefab, làm mất tham chiếu và sửa

Bạn sẽ tạo một Prefab vũ khí gồm một Transform điểm bắn và một hiệu ứng tùy chọn. Sau đó cố ý xóa điểm bắn để quan sát cách liên kết bị mất, khôi phục và thử một thay đổi cấu trúc không làm mất tham chiếu.

**Công cụ:** Unity Editor, cửa sổ **Project, Hierarchy, Inspector, Console**. Không cần Input System, Rigidbody hoặc package ngoài. Tên menu có thể khác nhẹ theo phiên bản Unity.

### Bước 1 — Tạo Prefab Asset

1. Trong Hierarchy, tạo GameObject rỗng `TrainingBlaster`.
2. Thêm GameObject con rỗng `Muzzle`; đặt **Local Position = (0, 0, 1)**, Local Rotation = (0, 0, 0).
3. Tạo GameObject con `MuzzleFlash` với Component **ParticleSystem** nếu muốn có hiệu ứng. Với bước kiểm tra tham chiếu bắt buộc, bạn có thể để MuzzleFlash không có hoặc tạm thời bỏ gán.
4. Tạo thư mục `Assets/Prefabs/Weapons` trong Project và kéo root `TrainingBlaster` vào thư mục để tạo `TrainingBlaster.prefab`.
5. Đưa Prefab vào Scene làm một instance để dùng thử; giữ Asset trong Project.

Cấu trúc mục tiêu:

```text
TrainingBlaster (Prefab root)
├── Muzzle (Transform)
└── MuzzleFlash (ParticleSystem, có thể bỏ qua)
```

### Bước 2 — Viết `PrefabLinkCheck.cs`

Trong `Assets/Scripts`, tạo một tệp `PrefabLinkCheck.cs` có nội dung:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public sealed class PrefabLinkCheck : MonoBehaviour
{
    // Nếu từng dùng tên field "spawnSocket", vẫn đọc được dữ liệu cũ.
    [FormerlySerializedAs("spawnSocket")]
    [SerializeField] private Transform muzzlePoint;

    // Hiệu ứng tùy chọn: None là hợp lệ trong bài này.
    [SerializeField] private ParticleSystem muzzleFlash;

    [ContextMenu("Check Prefab Links")]
    private void CheckPrefabLinks()
    {
        if (muzzlePoint == null)
        {
            Debug.LogError(
                "TrainingBlaster thiếu tham chiếu Muzzle.",
                this);
            return;
        }

        Debug.Log(
            "Muzzle hợp lệ: " + muzzlePoint.name,
            this);
    }

    private void Awake()
    {
        if (muzzlePoint == null)
        {
            Debug.LogError(
                "Không thể sử dụng vũ khí vì Muzzle bị thiếu.",
                this);
            enabled = false;
        }
    }

    [ContextMenu("Play Shot Preview")]
    private void PlayShotPreview()
    {
        if (!Application.isPlaying || muzzlePoint == null)
        {
            Debug.LogWarning(
                "Hãy chạy Play Mode và kiểm tra Muzzle trước.",
                this);
            return;
        }

        Debug.DrawRay(
            muzzlePoint.position,
            muzzlePoint.forward * 2f,
            Color.yellow,
            1f);

        if (muzzleFlash != null)
        {
            muzzleFlash.Play();
        }
    }
}
```

Giải thích:

- `muzzlePoint` là **tham chiếu bắt buộc**. Nếu bị mất khi load Prefab, `Awake` ghi Error và vô hiệu hóa script để các hoạt động khác không tiếp tục chạy trong trạng thái sai.
- `muzzleFlash` là **tham chiếu tùy chọn**. Để `None` không phải lỗi; mã kiểm tra trước khi gọi `Play`.
- `[ContextMenu]` cho phép gọi phương thức kiểm tra từ menu ngữ cảnh Component trong Inspector, có ích khi kiểm tra từng Prefab/instance. `Play Shot Preview` được thiết kế chạy trong Play Mode.
- `[FormerlySerializedAs("spawnSocket")]` minh họa cách bảo toàn một field **nếu dữ liệu Prefab cũ thực sự từng được lưu với tên `spawnSocket`**; nó không làm thay đổi liên kết GameObject con.

Đây là ví dụ kiểm tra một liên kết quan trọng, chưa phải hệ thống bắn đạn hoàn chỉnh. Vũ khí thật thường có thêm Prefab đạn, AudioSource, Animator, cooldown và interface gameplay.

### Bước 3 — Gán các tham chiếu nội bộ và kiểm thử

1. Mở `TrainingBlaster.prefab` trong **Prefab Mode**.
2. Gắn `PrefabLinkCheck` lên root `TrainingBlaster`.
3. Kéo Transform `Muzzle` từ cây Prefab vào field **Muzzle Point**.
4. Nếu đã tạo ParticleSystem con `MuzzleFlash`, kéo Component tương ứng vào **Muzzle Flash**; nếu không, để `None`.
5. Lưu Prefab, quay về Scene rồi kiểm tra instance có Component/field đúng.
6. Trong menu ngữ cảnh của `PrefabLinkCheck`, chọn **Check Prefab Links**. Console nên ghi thông báo tương tự `Muzzle hợp lệ: Muzzle`.
7. Nhấn Play. Chọn **Play Shot Preview** từ menu ngữ cảnh Component; Scene view có thể hiển thị một tia Debug màu vàng và hiệu ứng nếu đã gán ParticleSystem.

**Kết quả mong đợi:** không có lỗi Missing liên quan tới `Muzzle`, field giữ đúng giá trị khi thoát Prefab Mode và mở lại, Preview không truy cập tham chiếu null.

### Bước 4 — Cố ý làm hỏng tham chiếu

Chỉ thực hiện trên **Prefab demo**:

1. Dừng Play, mở lại `TrainingBlaster.prefab` trong Prefab Mode.
2. Chọn `Muzzle` trong Hierarchy và **Delete**.
3. Quan sát field **Muzzle Point** trên Component `PrefabLinkCheck`. Tùy phiên bản và cách Unity serialize, field có thể hiện `Missing` hoặc `None`; điều đáng quan tâm là tham chiếu bắt buộc không còn hợp lệ.
4. Lưu Prefab. Vào Scene có instance của Prefab và Play. Console sẽ ghi Error `Không thể sử dụng vũ khí vì Muzzle bị thiếu.` từ `Awake`.
5. Mở menu **Check Prefab Links** để xác nhận lỗi tại field đó.

Đây là lỗi cấu trúc: việc Component script vẫn tồn tại không có nghĩa mọi serialized reference của nó còn hợp lệ.

### Bước 5 — Sửa lỗi và phân biệt "cùng tên" với "cùng đối tượng"

Có hai hướng xử lý:

**Cách A — Undo/khôi phục đối tượng gốc (ưu tiên nếu thay đổi vừa xảy ra):**

1. Nếu chưa làm nhiều thao tác khác và có thể Undo an toàn, dùng Undo để phục hồi `Muzzle` cũ.
2. Nếu thay đổi đã được lưu/commit, dùng lịch sử version control hoặc bản Prefab đúng để khôi phục mà **giữ danh tính deserialize** của đối tượng nếu phù hợp.
3. Kiểm tra lại field, lưu Prefab và chạy thử.

**Cách B — Tạo đối tượng mới và gán lại tường minh:**

1. Tạo lại Empty GameObject con tên `Muzzle`; đặt Local Position `(0, 0, 1)`.
2. Kéo **Transform mới** vào field **Muzzle Point** của `PrefabLinkCheck`.
3. Kiểm tra những Component khác từng trỏ tới Muzzle cũ; gán lại từng tham chiếu bắt buộc.
4. Lưu Prefab, mở lại để xác nhận field vẫn có giá trị, rồi Play kiểm tra Error đã hết.

Việc bạn tạo GameObject mới cùng tên **không tự sửa các tham chiếu đã lưu tới GameObject cũ**. Điều này càng quan trọng khi Prefab có nhiều Variant và instance có override.

### Bước 6 — Thay đổi cấu trúc mà vẫn giữ liên kết

1. Trong Prefab Mode, **đổi tên Muzzle thành FireOrigin** nhưng **không xóa đối tượng**.
2. Chạy **Check Prefab Links**; nếu liên kết serialize vẫn giữ, Console báo `Muzzle hợp lệ: FireOrigin`.
3. Tạo Empty `WeaponSockets`, sau đó chuyển **FireOrigin hiện có** thành con của `WeaponSockets`.
4. Kiểm tra lại field **Muzzle Point** và giá trị Transform local/world. Khi reparent, các giá trị Transform có thể đổi tùy thao tác giữ vị trí.
5. Tìm những mã dùng `Transform.Find("Muzzle")` hoặc đường dẫn chuỗi cũ; cập nhật nếu có. Trường serialized tham chiếu trực tiếp tới Transform có thể vẫn hợp lệ dù tên đã đổi.
6. Lưu Prefab và chạy lại trong Scene.

**Ý nghĩa:** thay đổi tên/parent của **cùng đối tượng** thường an toàn hơn cho serialized reference so với xóa rồi tạo mới. Dù vậy, đường dẫn animation, logic tìm bằng tên và bố cục local Transform vẫn cần kiểm chứng.

## 10. Bài thực hành nâng cao: Prefab Variant và nested Prefab

Khi bài mẫu hoạt động, mở rộng theo hai tình huống. Không cần viết thêm script.

### 10.1. Tạo Variant và kiểm tra override

1. Tạo Prefab Variant `TrainingBlaster_Heavy.prefab` từ `TrainingBlaster.prefab` bằng thao tác trong Project phù hợp phiên bản Unity.
2. Thêm một đối tượng hiển thị hoặc đổi màu Material trong Variant để tạo sự khác biệt.
3. Đưa một instance của Base và một instance của Variant vào Scene.
4. Trên Base, di chuyển nhẹ `FireOrigin` và quan sát vị trí trong hai instance. Nếu một instance có override trên Transform liên quan, nó có thể giữ giá trị riêng.
5. Mở **Overrides** của Variant/instance để xác định thuộc tính nào đã ghi đè; chỉ Apply/Revert sau khi xác định đúng nguồn.

**Câu hỏi kiểm tra:** nếu bạn xóa `FireOrigin` trong Base, Variant có tự tạo lại một Transform y hệt để bảo toàn field không? **Không nên giả định điều đó.** Cần kiểm tra inherited child, override, field tham chiếu và Scene instance.

### 10.2. Tạo Nested Prefab và kiểm tra ranh giới

1. Tạo một Prefab `MuzzleDecoration.prefab` chứa Mesh hoặc ParticleSystem trang trí.
2. Mở `TrainingBlaster.prefab`, kéo `MuzzleDecoration.prefab` vào làm nested instance dưới `FireOrigin`.
3. Chỉnh một thuộc tính hiển thị trên nested instance trong Prefab cha.
4. Xem thuộc tính đó là override của nested instance hay thay đổi trên Asset `MuzzleDecoration.prefab` gốc.
5. Thử đổi Material mặc định ở Asset con và quan sát Prefab cha/Variant; các override có thể che thay đổi mới.
6. Kiểm tra tham chiếu từ script root tới những Component nằm trong nested instance nếu bạn định dùng chúng. Nếu thay nested Prefab bằng Asset khác, các Component cũ có thể biến mất, cần gán lại.

**Không thử tạo cấu trúc nested Prefab theo vòng** bằng cách lồng ngược `TrainingBlaster.prefab` vào `MuzzleDecoration.prefab`. Mục tiêu bài này là hiểu và phòng tránh vòng phụ thuộc, không làm thay đổi tệp nguồn bằng đường vòng qua YAML.

## 11. Quy trình thay đổi Prefab an toàn trong dự án nhiều Scene

Với Prefab được dùng bởi nhiều thành viên, nên có một quy trình có thể review.

### 11.1. Trước khi thay đổi

1. **Xác định phạm vi:** Prefab gốc, nested Prefab, Variant nào và Scene nào đang dùng chúng?
2. **Xác định hợp đồng:** field/component/Transform nào là điểm gắn bắt buộc của script khác? Có code tìm bằng tên/đường dẫn không?
3. **Đánh giá loại thay đổi:** đổi tên/di chuyển, đổi field C#, xóa/recreate, thay Component hay chuyển sang Prefab khác?
4. **Bảo vệ dữ liệu:** commit hoặc tạo điểm khôi phục trong version control trước refactor có ảnh hưởng lớn.
5. **Chọn người chịu trách nhiệm:** tránh nhiều thành viên cùng Apply thay đổi khác nhau lên Prefab gốc ở cùng thời điểm.

### 11.2. Trong khi chỉnh sửa

- Mở **Prefab Mode** và xác nhận đúng Asset đang chỉnh; ưu tiên sửa **đối tượng/Component đang tồn tại** để giữ danh tính.
- Khi đổi tên serialized field, dùng `[FormerlySerializedAs]` nếu phù hợp rồi kiểm tra giá trị đã lưu trước khi xóa tên cũ khỏi lịch sử migration.
- Khi thật sự phải thay đối tượng/Component, ghi lại các tham chiếu cần gán lại trong Base, Variant và instance có override.
- Phân biệt **Apply** thay đổi lên Asset gốc với **Revert** override trên instance; tránh các thao tác hàng loạt khi chưa xem danh sách thay đổi.
- Không chỉnh trực tiếp GUID/fileID trong `.prefab` hoặc `.meta` để chữa lỗi thiếu tham chiếu nếu không có quy trình migration chuyên biệt và bản sao kiểm chứng.

### 11.3. Sau khi thay đổi

1. Mở lại Prefab Asset, kiểm tra các field bắt buộc trên Inspector.
2. Mở Variant quan trọng; kiểm tra inherited object, override, Missing Script và các tham chiếu.
3. Mở Scene đại diện có instance; chạy qua hành vi có sử dụng Transform/Component vừa thay.
4. Chạy prefab được tạo bằng `Instantiate` tại runtime, vì instance trong Scene có thể lưu override khiến tình huống khác với instance mới.
5. Dùng **Console** xác minh không còn lỗi liên quan; soát cả hành vi sai nhưng không sinh Error.
6. Kiểm tra diff của `.prefab`, `.unity`, `.meta` và script liên quan. Đảm bảo không có Asset hoặc Scene ngoài phạm vi bị ghi đè.
7. Với Prefab nặng (nhân vật, vật lý, VFX), kiểm tra ảnh hưởng tới cấp phát, draw call/overdraw, số lượng Component hoặc thời gian tạo trên thiết bị mục tiêu nếu thay đổi đáng kể.

## 12. Cộng tác với Git: tránh đứt GUID và merge sai

Khi quản lý dự án Unity bằng Git hoặc hệ thống tương tự:

| Tình huống | Phương án an toàn |
| --- | --- |
| Đổi tên/di chuyển Prefab Asset | Làm trong **Unity Project window** để giữ liên kết Asset và `.meta`; kiểm tra diff sau đó. |
| Thêm Prefab và script mới | Commit cả `.prefab`, `.cs` và các tệp `.meta` đi kèm. |
| Xóa một Prefab Asset | Tìm những nơi đang dùng Asset trước; xóa có chủ đích và kiểm tra lại Scene/Variant. |
| Xung đột YAML trong Prefab | Xác định ý định của hai thay đổi; merge bằng công cụ phù hợp với Unity và kiểm tra trong Editor. |
| Thấy GUID thay đổi ngoài dự kiến | Dừng áp dụng thay đổi hàng loạt, đối chiếu lịch sử `.meta`, khôi phục nguồn đúng khi cần. |
| Prefab chứa script Missing sau checkout | Xác minh script/Meta/package/assembly và lỗi biên dịch trước khi xóa Component. |

Unity thường hỗ trợ **Force Text** trong Project Settings để Asset serialize dưới dạng văn bản, giúp diff rõ hơn. Một số dự án dùng **UnityYAMLMerge** với Git; tuy nhiên merge tự động không thay thế được bước **mở Prefab trong Unity và chạy thử**. Một tệp YAML qua được kiểm tra cú pháp vẫn có thể bị sai fileID, override hoặc quan hệ GameObject.

Không nên đồng bộ bằng cách chỉ chép tệp `.prefab` mà bỏ `.meta` hoặc những Asset mà Prefab tham chiếu. Dự án có thể hoạt động trên máy người tạo nhưng mất liên kết trên máy đồng đội.

## 13. Chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Điểm kiểm tra đầu tiên | Cách xử lý chính |
| --- | --- | --- |
| Field từng gán Transform nhưng giờ là Missing/None | Prefab Mode → Inspector → Hierarchy | Kiểm tra child/component đã bị xóa/tạo lại; khôi phục đúng đối tượng hoặc gán lại field. |
| Component hiện `Missing (Mono Script)` | Console → Project script/Meta → Component | Sửa compile, kiểm tra tên class/namespace/assembly, giữ lại GUID/script gốc khi phục hồi. |
| Prefab trong Scene hoạt động, instance tạo bằng `Instantiate` lỗi | Instance overrides → Prefab Asset gốc | Scene instance có thể đang lưu override sửa lỗi; phải sửa cấu hình đúng trên Asset nguồn nếu mọi instance cần dùng. |
| Một Variant lỗi nhưng Base bình thường | Variant Overrides → Base Prefab | Kiểm tra override hoặc Component/child đã bị thay đổi riêng trong Variant. |
| Mọi Scene dùng Prefab đều lỗi sau merge | `.prefab`/`.meta` diff và Asset phụ thuộc | Tìm GUID/fileID đổi, script thiếu, asset bị xóa; kiểm chứng qua version control và Editor. |
| Sau đổi tên con, Animation không chạy | Animator/Animation binding → Hierarchy | Animation có thể dùng đường dẫn Transform theo tên; sửa binding/clip theo cấu trúc mới. |
| Prefab tham chiếu lẫn nhau, liên tục spawn | Call stack và luồng `Awake/OnEnable/Instantiate` | Tìm vòng tạo instance, chuyển quyền điều phối sang Spawner hoặc Manager có điều kiện kết thúc. |
| UI Prefab trỏ tới đối tượng Scene nhưng mất sau load | Prefab Asset và kiến trúc scene loading | Gán đối tượng cho instance tại runtime; không nhúng Scene reference bắt buộc trong Prefab Asset. |
| Xóa nested Prefab làm mất nhiều Component | Prefab cha, nested Asset và field tham chiếu | Kiểm tra các reference vào child của nested instance, thay/nối lại có kiểm soát. |
| Revert khiến giá trị cấu hình biến mất | Overrides → Asset nguồn | Phân biệt giá trị override với mặc định; Undo/khôi phục từ version control và kiểm tra lại. |

## 14. Bài tập tình huống tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Cùng tên nhưng khác tham chiếu

Một Prefab `Enemy.prefab` có Component `Shooter` trỏ tới child `FirePoint`. Đồng đội xóa `FirePoint` và tạo Empty cùng tên, đúng vị trí cũ. Trong Inspector, `Shooter.firePoint` trở thành Missing.

1. Vì sao cùng tên và vị trí không làm tự khôi phục tham chiếu?
2. Cần kiểm tra những instance và Variant nào?
3. Trình tự sửa lỗi an toàn là gì?

### Bài 2 — Mất script sau khi merge

Trong Prefab Mode, một Component hiện `Missing (Mono Script)` ngay sau khi merge hai nhánh. Tệp script mới vẫn có trong Project nhưng tệp `.meta` của script khác với bản trước.

Bạn sẽ ưu tiên kiểm tra các nguồn dữ liệu nào? Vì sao không nên nhấn **Remove Missing Script** ngay?

### Bài 3 — Vòng phụ thuộc

`Enemy.prefab` chứa `Weapon.prefab` làm nested instance. Trong code, `Weapon.Awake` lại tạo một `Enemy.prefab` mới. Enemy mới tiếp tục tạo Weapon theo cấu hình của Prefab.

1. Đây là kiểu vòng phụ thuộc nào nguy hiểm nhất khi chạy?
2. Đề xuất cấu trúc không tạo vòng spawn.
3. Có cần cấm mọi tham chiếu hai chiều giữa Enemy và Weapon không?

### Bài 4 — Rename serialized field

Một Component `WeaponSettings` có field:

```csharp
[SerializeField] private float shotSpeed = 30f;
```

Bạn muốn đổi tên thành `projectileSpeed` nhưng giữ mọi giá trị người thiết kế đã cấu hình trong Prefab và instance. Hãy viết đoạn khai báo sau khi đổi tên và nêu một thao tác kiểm chứng cần làm.

### Bài 5 — Base, Variant và override

`EnemyBase.prefab` chứa child `Hitbox`. `EnemyHeavy.prefab` là Variant của nó. Một instance Heavy trong Scene đã override kích thước Collider. Người làm gameplay sửa kích thước mặc định ở Base.

Hỏi instance Heavy trong Scene có nhất thiết nhận kích thước mới không? Bạn cần xem những tầng override nào trước khi quyết định Apply hoặc Revert?

### Bài 6 — Tham chiếu xuyên Scene

Một `HUD.prefab` được dùng trong cả Level01 và Level02. Người làm UI muốn kéo GameObject `Player` của Level01 vào field `target` trên Prefab Asset gốc.

Vấn đề của thiết kế này là gì? Đề xuất cách cấp dữ liệu HP/Score cho HUD khi Level được load.

### Bài 7 — Kiểm thử sau refactor

Nhóm đổi tên `Muzzle` thành `FireOrigin`, chuyển nó sang parent mới và thay ParticleSystem con bằng Prefab VFX khác. Console không có Error. Liệt kê ít nhất bốn thứ vẫn cần kiểm tra trước khi merge.

### Tự đối chiếu

1. **Bài 1:** Tham chiếu serialize gắn với danh tính đối tượng/fileID, không chỉ tên/vị trí. Kiểm tra Base, Variant, instance trong Scene và những field có liên quan. Ưu tiên Undo/restore đối tượng gốc; nếu phải tạo mới thì gán lại từng tham chiếu và test.
2. **Bài 2:** Kiểm tra lỗi biên dịch, tệp script, tên class/namespace/assembly và lịch sử `.meta`/GUID; khôi phục đúng script và metadata nếu có thể. Xóa Missing Script sớm có thể làm mất dữ liệu Component được lưu trước đó.
3. **Bài 3:** Vòng **tạo instance runtime** nguy hiểm vì có thể sinh vô hạn. Dùng Coordinator/Spawner tạo Enemy và Weapon theo một luồng có chủ sở hữu; truyền tham chiếu owner khi cần. Tham chiếu runtime hai chiều không mặc nhiên sai, nhưng phải tránh vòng khởi tạo/callback không kiểm soát.
4. **Bài 4:** Dùng `[FormerlySerializedAs("shotSpeed")]` trên field `[SerializeField] private float projectileSpeed = 30f;`. Mở Prefab/Variant/instance có override để xác minh giá trị cũ, rồi lưu và xem diff.
5. **Bài 5:** Không nhất thiết. Override của Variant hoặc instance có thể che giá trị Base. Kiểm tra Base → Variant → instance, xác định kích thước Collider đang do tầng nào sở hữu trước khi Apply/Revert.
6. **Bài 6:** Prefab Asset dùng chung không nên lưu tham chiếu trực tiếp đến GameObject chỉ nằm trong một Scene. Gán dữ liệu/đối tượng cho HUD instance khi Scene đã tải qua script khởi tạo, event hoặc dịch vụ trạng thái có vòng đời rõ ràng.
7. **Bài 7:** Kiểm tra field tham chiếu Transform còn hợp lệ; code/Animation dùng tên hoặc đường dẫn cũ; vị trí và hướng world/local; override của Variant/instance; nested Prefab và VFX; hành vi khi `Instantiate` runtime; diff Git và kiểm thử trên Scene dùng thực.

## 15. Checklist trước khi chấp nhận một thay đổi Prefab

- [ ] Xác định đúng Prefab Asset, Variant, nested Prefab và instance chịu ảnh hưởng.
- [ ] Không xóa/tạo lại GameObject hoặc Component đang được tham chiếu nếu chỉ cần đổi tên hoặc reparent.
- [ ] Các field bắt buộc không còn `Missing` hoặc `None` ngoài chủ đích; field tùy chọn có giải thích rõ.
- [ ] Các Component `Missing (Mono Script)` đã được điều tra về script, GUID, assembly và biên dịch.
- [ ] Tên/đường dẫn mới đã được đối chiếu với `Transform.Find`, Animation, UI binding và các script liên quan.
- [ ] Đã kiểm tra vòng nested Prefab, vòng tham chiếu và vòng `Instantiate`/callback runtime.
- [ ] Base Prefab, Variant và override của instance được review trước khi Apply/Revert.
- [ ] Script rename serialized field dùng migration phù hợp; không kỳ vọng `FormerlySerializedAs` cứu đổi kiểu hoặc xóa đối tượng.
- [ ] Tệp `.meta` của Asset/script còn đúng; diff không có GUID/fileID bất thường chưa được giải thích.
- [ ] Prefab mở lại không lỗi, Scene có instance chạy đúng và instance mới tạo từ Prefab hoạt động đúng.
- [ ] Không có callback hoặc mã gameplay giữ tham chiếu tới GameObject đã bị hủy.
- [ ] Những thay đổi ảnh hưởng hình ảnh, âm thanh, vật lý hoặc bộ nhớ được đo/kiểm thử trên thiết bị đích khi cần.

## 16. Ghi nhớ

Khi gặp lỗi Prefab, hãy bắt đầu bằng việc phân biệt **trường chưa được gán**, **tham chiếu từng có nhưng nay bị mất**, **script không được nạp** và **logic đang dùng sai một tham chiếu hợp lệ**. GUID, fileID và dữ liệu serialize giúp giải thích vì sao Prefab vẫn báo Missing dù một GameObject mới có tên hoàn toàn giống đối tượng cũ.

Với vòng phụ thuộc, hãy tìm **chuỗi phụ thuộc hoặc chuỗi gọi thật sự**: nested Prefab đệ quy, Asset tham chiếu qua lại hay vòng `Instantiate` ở runtime là các vấn đề khác nhau. Cần giải quyết ở đúng tầng thiết kế, bằng quyền sở hữu rõ ràng và luồng khởi tạo có điểm kết thúc.

Khi sửa cấu trúc Prefab, hãy giữ đối tượng gốc nếu có thể, review Base/Variant/override, bảo vệ `.meta` và kiểm tra các Scene, script cùng Asset phụ thuộc. Cách làm này giúp đội phát triển Unity thay đổi cấu trúc GameObject và Prefab một cách kiểm soát, tránh lỗi âm thầm khi tích hợp vật lý, hình ảnh, âm thanh và khi phát hành trò chơi trên thiết bị đích.
