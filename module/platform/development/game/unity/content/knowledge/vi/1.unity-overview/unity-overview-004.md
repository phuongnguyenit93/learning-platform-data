# Mối liên hệ giữa scene, GameObject, component và asset trong Unity

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **scene**, **GameObject**, **component** và **asset**, kể cả trường hợp scene hoặc prefab cũng là một loại asset.
- Giải thích cách một GameObject trong scene sử dụng các component để hiển thị hình ảnh, xử lý hành vi C#, tham gia vật lý và phát âm thanh.
- Tạo prefab từ GameObject, đặt nhiều instance của prefab vào scene và hiểu sự khác nhau giữa thay đổi trên prefab với thay đổi riêng của từng instance.
- Gắn tham chiếu trong Inspector, nhận biết vòng đời của đối tượng khi tải scene hoặc chạy trò chơi, và tránh những lỗi tham chiếu phổ biến.

## 1. Bức tranh tổng thể

Trong dự án **GAME_UNITY**, chúng ta phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; viết hành vi bằng C# và `MonoBehaviour`; kết hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Bốn khái niệm của bài này tạo thành nền tảng để ghép những công việc đó lại với nhau.

Hãy hình dung một màn chơi có một cánh cửa:

1. **Scene** `Level01` mô tả màn chơi đang có camera, ánh sáng, người chơi và cánh cửa ở những vị trí cụ thể.
2. **GameObject** `Door_A` là một đối tượng trong scene, có tên, trạng thái kích hoạt, vị trí và quan hệ cha–con với các GameObject khác.
3. **Component** gắn vào `Door_A` quyết định nó làm gì: `Transform` lưu vị trí, `BoxCollider` tham gia phát hiện va chạm, `AudioSource` phát âm thanh, còn `DoorController : MonoBehaviour` thực thi mã C# mở cửa.
4. **Asset** cung cấp dữ liệu hoặc khuôn mẫu để các component sử dụng, chẳng hạn `Door.prefab`, `Wood.mat`, mô hình 3D, `DoorOpen.wav` và `DoorController.cs`.

```mermaid
flowchart TD
    S["Scene: Level01.unity"] -->|Chứa đối tượng đã đặt| G["GameObject: Door_A"]
    P["Prefab asset: Door.prefab"] -->|Tạo instance| G
    G -->|Có| T["Transform / BoxCollider"]
    G -->|Có| A["AudioSource"]
    G -->|Có| C["DoorController component"]
    CS["Script asset: DoorController.cs"] -.->|Định nghĩa kiểu hành vi| C
    CLIP["Audio asset: DoorOpen.wav"] -->|Tham chiếu AudioClip| C
    MAT["Material asset: Wood.mat"] -->|Được MeshRenderer sử dụng| R["MeshRenderer ở GameObject con"]
    G -->|Có GameObject con| LEAF["DoorLeaf"]
    LEAF -->|Có| R
```

**Điểm mấu chốt:** scene quyết định *đối tượng nào đang có trong màn chơi và được sắp đặt ra sao*; GameObject xác định *đối tượng*; component quyết định *khả năng và hành vi*; asset cung cấp *dữ liệu/khuôn mẫu có thể tái sử dụng*. Đây là các vai trò liên kết với nhau, không phải bốn loại tệp tách biệt hoàn toàn.

## 2. Phân biệt bốn khái niệm

| Khái niệm | Vai trò | Bạn thường thấy ở đâu? | Ví dụ |
| --- | --- | --- | --- |
| **Scene** | Tập hợp và tổ chức các GameObject của một phần trò chơi; Unity có thể tải hoặc dỡ scene | Scene đang mở trong **Hierarchy**; tệp scene trong **Project** | `MainMenu.unity`, `Level01.unity` |
| **GameObject** | Đối tượng có danh tính, `Transform`, trạng thái active và các component; có thể là cha hoặc con của đối tượng khác | **Hierarchy** của scene hoặc chế độ chỉnh sửa prefab | `Player`, `Door_A`, `Main Camera` |
| **Component** | Một phần chức năng/dữ liệu được gắn vào GameObject; nhiều component phối hợp tạo ra hành vi | **Inspector** khi chọn GameObject | `Transform`, `Rigidbody`, `MeshRenderer`, `AudioSource`, `DoorController` |
| **Asset** | Tài nguyên hoặc cấu hình lưu trong dự án, được nhập, tham chiếu hay dùng làm mẫu | Cửa sổ **Project** | `.prefab`, `.unity`, `.mat`, `.png`, `.fbx`, `.wav`, `.cs` |

### 2.1. Scene là nơi lắp ráp một phần trò chơi

Scene có thể biểu diễn màn hình menu, một màn chơi, một môi trường kiểm thử hoặc một phần nội dung được tải cộng thêm. Tệp `.unity` lưu cấu hình scene, các GameObject thuộc scene, component và liên kết tới asset. Khi mở scene, bạn nhìn thấy những GameObject của scene trong **Hierarchy**; chọn chúng để xem component trong **Inspector**.

Một dự án có thể có nhiều scene. Unity có thể tải scene khác bằng `SceneManager.LoadScene(...)` hoặc tải bổ sung bằng chế độ `LoadSceneMode.Additive`. Khi scene bị dỡ, các đối tượng thuộc scene đó thường bị hủy; dữ liệu asset gốc trong dự án không vì vậy mà bị xóa. Đối tượng được giữ bằng `DontDestroyOnLoad` là một trường hợp đặc biệt cần quản lý riêng.

**Lưu ý về cách gọi:** chính tệp scene `Level01.unity` cũng là **scene asset** trong cửa sổ Project. Nhưng *scene asset trên đĩa* và *các GameObject thuộc scene đang được mở/chạy* là hai cấp độ khác nhau.

### 2.2. GameObject là đối tượng, component tạo ra khả năng

GameObject mới tạo có `Transform` (hoặc `RectTransform` với nhiều đối tượng UI). Các hành vi khác xuất hiện khi thêm component phù hợp:

- `MeshFilter` giữ tham chiếu đến dữ liệu mesh, còn `MeshRenderer` dùng mesh/material để hiển thị mô hình 3D.
- `Collider` và `Rigidbody` tham gia hệ vật lý; collider, rigidbody và cấu hình layer/trigger quyết định các tương tác cụ thể.
- `AudioSource` phát âm thanh bằng `AudioClip`; `AudioListener` tiếp nhận âm thanh trong không gian nghe.
- Script kế thừa `MonoBehaviour` có thể được gắn thành component để xử lý sự kiện, đọc dữ liệu và điều khiển component khác.

Component **không tồn tại độc lập trong scene nếu không gắn vào một GameObject**. Ngược lại, một GameObject có thể chưa có renderer hoặc script mà vẫn hiện diện trong Hierarchy: nó có thể chỉ dùng làm đối tượng cha để nhóm các phần khác.

`SetActive(false)` tắt GameObject và thường khiến các component/đối tượng con ngừng hoạt động theo cấp bậc; trong khi thuộc tính `enabled` (ở những component có hỗ trợ) chỉ bật/tắt component tương ứng. Không nên đồng nhất hai thao tác này.

### 2.3. Asset là dữ liệu nguồn; prefab là một asset đặc biệt

Asset có thể là tài nguyên nhập từ bên ngoài, tệp cấu hình tạo trong Unity hoặc tệp mã nguồn. Chúng được lưu trong dự án và có thể được nhiều đối tượng tham chiếu.

**Prefab** là asset lưu một cấu trúc GameObject cùng các component, đối tượng con và giá trị cấu hình của chúng. Kéo `Door.prefab` từ Project vào scene sẽ tạo một **prefab instance** trong Hierarchy. Bạn cũng có thể tạo instance lúc chạy bằng `Instantiate(doorPrefab)`.

Vì vậy, GameObject không phải là từ đồng nghĩa với prefab: **prefab là mẫu được lưu thành asset; GameObject trong scene có thể là instance của mẫu ấy hoặc là đối tượng được tạo trực tiếp**. Một prefab vẫn tồn tại trong Project nếu bạn xóa instance khỏi scene.

Tệp `DoorController.cs` cũng là một asset. Nó định nghĩa lớp C#; khi biên dịch hợp lệ và gắn vào GameObject, Unity tạo **component `DoorController`** của đối tượng đó. Tệp `.cs` và component sử dụng lớp trong tệp là hai thứ khác nhau.

## 3. Cách bốn thành phần kết nối trong một ví dụ

Giả sử Project chứa các asset sau (các thư mục chỉ là ví dụ tổ chức):

```text
Assets/
├── Scenes/Level01.unity
├── Prefabs/Door.prefab
├── Scripts/DoorController.cs
├── Models/DoorMesh.fbx
├── Materials/Wood.mat
└── Audio/DoorOpen.wav
```

Trong **Hierarchy** của scene `Level01`, sau khi đặt prefab vào màn chơi, cấu trúc có thể là:

```text
Level01 (scene)
├── Main Camera
├── Directional Light
├── Player
└── Door_A                 [Transform, BoxCollider, AudioSource, DoorController]
    └── DoorLeaf           [Transform, MeshFilter, MeshRenderer]
```

Dấu ngoặc vuông biểu thị **component nhìn thấy trong Inspector**, không phải các hàng GameObject riêng trong Hierarchy. `DoorLeaf` là GameObject con, vì thế vị trí `localPosition` của nó được tính tương đối so với `Door_A`.

Các liên kết minh họa:

| Nơi giữ tham chiếu | Tham chiếu đến | Ý nghĩa |
| --- | --- | --- |
| `Door_A` trong scene | `Door.prefab` | Instance có liên kết với mẫu prefab trong Project |
| `DoorLeaf` / `MeshFilter` | Mesh của `DoorMesh.fbx` | Dữ liệu hình học của cánh cửa |
| `DoorLeaf` / `MeshRenderer` | `Wood.mat` | Chất liệu dùng để vẽ bề mặt |
| `Door_A` / `DoorController` | `DoorLeaf.Transform` | Component C# điều khiển đúng cánh cửa con |
| `Door_A` / `DoorController` | `Door_A.AudioSource` và `DoorOpen.wav` | Component phát âm thanh và asset chứa nội dung âm thanh |

Từ bảng trên có thể thấy **component đóng vai trò nối GameObject với asset**. Ví dụ, một `MeshRenderer` dùng tham chiếu tới material asset, còn một `MonoBehaviour` có thể giữ đồng thời tham chiếu đến component khác và một asset. Một asset dùng chung có thể phục vụ nhiều GameObject trong cùng hoặc nhiều scene.

## 4. Minh họa C# và Inspector

Tạo script `DoorController.cs` dưới đây. Đây là ví dụ đơn giản: cánh cửa chuyển ngay sang vị trí mở khi gọi `Open()`, nhằm làm rõ quan hệ tham chiếu; sản phẩm thực tế thường dùng `Animator` hoặc nội suy để chuyển động mượt hơn.

```csharp
using UnityEngine;

public class DoorController : MonoBehaviour
{
    [SerializeField] private Transform doorLeaf;
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip openClip;
    [SerializeField] private Vector3 localOpenOffset = new Vector3(0f, 2f, 0f);

    private Vector3 closedLocalPosition;
    private bool isOpen;

    private void Awake()
    {
        if (doorLeaf != null)
        {
            closedLocalPosition = doorLeaf.localPosition;
        }
    }

    public void Open()
    {
        if (isOpen || doorLeaf == null)
        {
            return;
        }

        isOpen = true;
        doorLeaf.localPosition = closedLocalPosition + localOpenOffset;

        if (audioSource != null && openClip != null)
        {
            audioSource.PlayOneShot(openClip);
        }
    }
}
```

Trong ví dụ này:

1. `DoorController.cs` là **script asset** được Unity biên dịch; `DoorController` trong Inspector là **component** chạy trên GameObject `Door_A`.
2. `doorLeaf` giữ tham chiếu đến **`Transform` của một GameObject con** trong prefab/scene. Khi đổi `localPosition`, ta chỉ thay đổi transform của đối tượng đang chạy.
3. `audioSource` giữ tham chiếu đến **component `AudioSource`** trên `Door_A`.
4. `openClip` giữ tham chiếu đến **asset `AudioClip`** (âm thanh đã nhập). `PlayOneShot` nhờ `AudioSource` phát clip đó.
5. `[SerializeField]` khiến các field `private` tương ứng có thể được cấu hình trong Inspector và lưu cùng scene/prefab. Việc gán tham chiếu trong Inspector không đồng nghĩa tạo bản sao mới của asset.

Để thử mã bằng trình soạn thảo:

1. Tạo `Door_A`, thêm `AudioSource`, `BoxCollider` (nếu cần va chạm) và component `DoorController`; tạo GameObject con `DoorLeaf` có `MeshFilter` và `MeshRenderer` với mesh/material phù hợp.
2. Chọn `Door_A`, kéo `DoorLeaf` từ Hierarchy vào ô **Door Leaf**; kéo component `AudioSource` của `Door_A` vào ô **Audio Source**; kéo asset âm thanh từ Project vào ô **Open Clip**. Với prefab, nên cấu hình các liên kết nội bộ ngay trong **Prefab Mode**.
3. Lưu `Door_A` thành `Door.prefab`, đặt một instance của nó vào `Level01`, rồi thêm một UI Button trong scene.
4. Trong phần **On Click()** của Button, kéo instance `Door_A` từ Hierarchy vào ô đối tượng và chọn hàm `DoorController.Open()`. Vào **Play Mode**, nhấn nút để quan sát cánh cửa và nghe âm thanh.

Trong trường hợp này, Button ở scene gọi phương thức của component trên **instance** `Door_A` trong scene. Một cánh cửa khác có component cùng kiểu nhưng không bị thay đổi bởi lệnh gọi đó. Nếu cần tương tác bằng phím hoặc trigger vật lý, hãy tạo thêm logic kiểm tra input/va chạm rồi gọi cùng phương thức `Open()`.

**Nếu Inspector hiển thị `None`** tại `doorLeaf` hoặc `openClip`, nghĩa là tham chiếu chưa được gán; mã có kiểm tra `null` để tránh lỗi, nhưng cánh cửa có thể không mở hoặc không phát âm thanh đúng như mong muốn. Phải phân biệt lỗi tham chiếu với lỗi biên dịch script.

## 5. Prefab, instance và phạm vi của thay đổi

Một prefab giúp bạn tái sử dụng cấu hình. Giả sử `Door.prefab` xuất hiện trong `Level01` ba lần dưới tên `Door_A`, `Door_B`, `Door_C`:

| Thao tác | Tác động điển hình |
| --- | --- |
| Sửa cấu trúc/component mặc định của **asset `Door.prefab`** | Các instance kế thừa thay đổi đó, trừ phần đã override hoặc trường hợp bị ảnh hưởng bởi cấu trúc liên kết khác |
| Chỉ đổi vị trí `Door_B` trong **scene** | Thay đổi riêng instance `Door_B` trong scene; không tự đổi vị trí mẫu prefab |
| Đổi giá trị một component ở `Door_B` rồi lưu scene | Tạo hoặc cập nhật **instance override** cho giá trị đó; prefab gốc không tự thay đổi |
| Chọn **Apply** đối với một override phù hợp | Ghi thay đổi được chọn về prefab asset, từ đó có thể ảnh hưởng các instance khác |
| Xóa `Door_C` khỏi scene | Xóa instance khỏi scene, không xóa asset `Door.prefab` |
| Đổi material asset `Wood.mat` mà nhiều renderer cùng tham chiếu | Nhiều đối tượng dùng material đó có thể cùng thay đổi hình thức |

Các thao tác `Apply` và `Revert` của prefab cần được thực hiện có chủ đích, vì prefab có thể được sử dụng ở nhiều scene. Nếu muốn mỗi cửa có màu riêng, có thể thiết kế các material hoặc cấu hình riêng phù hợp thay vì sửa bừa một material asset đang được chia sẻ.

**Đặc biệt khi chạy game:** thay đổi `Transform`, tạo instance bằng `Instantiate`, hoặc hủy GameObject bằng `Destroy` sẽ tác động đến đối tượng runtime. Những thay đổi thông thường trong Play Mode không tự lưu trở lại scene/prefab trên đĩa. Tương tự, hủy `Door_A` không xóa tệp `Door.prefab` hay `DoorOpen.wav`.

## 6. Tải scene, sử dụng asset và quản lý vòng đời

Hãy xét một luồng trò chơi đơn giản:

```text
Mở Level01.unity
    ↓
Unity tạo/khôi phục các GameObject thuộc scene
    ↓
Các component được khởi tạo, tham chiếu đã lưu được liên kết
    ↓
MonoBehaviour hoạt động theo vòng đời (Awake, OnEnable, Start, Update...)
    ↓
Tạo thêm instance của prefab nếu cần (Instantiate)
    ↓
Chuyển sang scene khác / dỡ scene / Destroy một GameObject
```

Đây là sơ đồ khái quát, không phải khẳng định mọi callback luôn được gọi trong một thứ tự duy nhất giữa mọi GameObject. Thứ tự còn tùy trạng thái active, thời điểm khởi tạo và các quy tắc vòng đời của Unity.

Khi cần tạo đối tượng lúc chơi, một component có thể khai báo:

```csharp
[SerializeField] private GameObject doorPrefab;

public void SpawnDoor(Vector3 position)
{
    if (doorPrefab != null)
    {
        Instantiate(doorPrefab, position, Quaternion.identity);
    }
}
```

Đoạn mã này là **một phần của lớp `MonoBehaviour`**, không phải một script hoàn chỉnh đứng độc lập. Trong Inspector, gán `Door.prefab` (asset) vào `doorPrefab`. Khi gọi `SpawnDoor`, `Instantiate` tạo một GameObject **instance runtime** từ prefab; nó không tự tạo thêm tệp `.prefab` trong Project.

Khi xây dựng bản phát hành, cần đưa các scene cần thiết vào cấu hình build (ví dụ **Build Profiles** hoặc **Build Settings**, tùy phiên bản Unity). Asset được scene/prefab tham chiếu thường được Unity xử lý như dependency của nội dung build; cách nạp bằng Addressables, `Resources` hay AssetBundle có thêm quy tắc riêng. Đừng giả định mọi asset đang nằm trong thư mục Project đều được tải vào bộ nhớ khi mở một scene.

### Liên hệ tới hiệu năng trên thiết bị đích

Mô hình tổ chức này ảnh hưởng trực tiếp đến bộ nhớ và CPU/GPU:

- Tái sử dụng prefab giúp quản lý cấu hình nhất quán, nhưng mỗi **instance** vẫn có GameObject, Transform và component runtime của riêng nó; sinh quá nhiều đối tượng có thể tốn CPU và bộ nhớ.
- Dùng chung mesh, material và âm thanh hợp lý có thể giảm trùng lặp dữ liệu. Đặc biệt, truy cập/chỉnh sửa `Renderer.material` có thể tạo bản material riêng lúc chạy; cần phân biệt với `sharedMaterial` và tránh sửa asset dùng chung ngoài ý muốn.
- `Update()` trong quá nhiều `MonoBehaviour`, nhiều collider/rigidbody hay nhiều nguồn âm thanh phát đồng thời đều có thể tăng chi phí xử lý. Chỉ gắn component thực sự cần và dùng **Profiler** để đo thay vì đoán.
- Tổ chức scene và asset phụ thuộc đúng phạm vi giúp việc tải/dỡ màn chơi, giải phóng tài nguyên không còn được dùng và đóng gói cho thiết bị đích dễ kiểm soát hơn.

## 7. Những nhầm lẫn dễ gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Thấy prefab trong Project tức là cửa đã xuất hiện trong màn chơi.” | Prefab chỉ là asset mẫu; cần đặt instance vào scene hoặc tạo lúc chạy. |
| “GameObject và MonoBehaviour là một.” | GameObject chứa các component; một script kế thừa `MonoBehaviour` là một **kiểu component** có thể gắn vào GameObject. |
| “Mesh/Texture/AudioClip tự biết cách hoạt động trong scene.” | Asset chứa dữ liệu; component như `MeshRenderer`, `AudioSource` và script sử dụng dữ liệu đó. |
| “Đổi một instance là đổi luôn prefab gốc.” | Thường đó là instance override; chỉ `Apply` hoặc chỉnh sửa trực tiếp prefab asset mới đổi mẫu. |
| “Gán asset vào field có nghĩa sao chép asset.” | Field thường giữ **tham chiếu** đến asset; nhiều component có thể dùng chung một asset. |
| “Xóa GameObject lúc chạy sẽ xóa file gốc.” | `Destroy` hủy đối tượng runtime; không xóa tệp asset trên đĩa. |
| “Đổi tên hoặc chuyển asset bằng File Explorer thì liên kết chắc chắn luôn giữ nguyên.” | Unity quản lý tham chiếu asset bằng định danh trong tệp `.meta` (cùng các thông tin nội bộ khác); nên di chuyển/đổi tên trong Unity Editor và giữ `.meta` khi dùng version control. |

Nếu component báo **Missing** hoặc tham chiếu bị mất, hãy kiểm tra script biên dịch, asset còn tồn tại, `.meta` được giữ nguyên và prefab/scene đã được lưu đúng. Không tùy tiện xóa rồi tạo lại `.meta` của asset đang được nhiều đối tượng tham chiếu.

## 8. Thực hành tự kiểm tra

**Bài tập:** tạo một scene `RoomDemo` có hai cánh cửa `Door_1` và `Door_2` từ cùng `Door.prefab`. Mỗi cửa có `DoorController`, `AudioSource` và một GameObject con `DoorLeaf` dùng `Wood.mat`. Gắn hai Button trong scene, mỗi Button gọi `Open()` cho đúng một cửa.

Thực hiện và quan sát:

1. Mở Play Mode, nhấn Button của `Door_1`. Kiểm tra `Door_2` có còn ở trạng thái đóng không. Giải thích dựa trên hai instance và hai component độc lập.
2. Thoát Play Mode, đổi vị trí `Door_2` trong scene và lưu scene. Quan sát prefab asset có đổi vị trí mặc định không; xác định đâu là instance override.
3. Sửa màu của `Wood.mat` trong Project. Kiểm tra cả hai cửa có cùng đổi màu không khi chúng dùng chung material.
4. Xóa instance `Door_1` khỏi Hierarchy. Kiểm tra xem `Door.prefab`, `DoorController.cs` và `Wood.mat` có còn trong Project không.
5. Tạo scene khác và thử đặt `Door.prefab` vào đó. Chỉ ra những gì được kế thừa từ prefab và những gì thuộc riêng scene mới, ví dụ vị trí hoặc liên kết tới một Button trong scene.

**Tự đối chiếu:**

- Mỗi instance giữ trạng thái `isOpen`, `Transform` và component riêng, vì vậy gọi `Open()` trên `Door_1` không tự làm `Door_2` mở.
- Sửa vị trí của một instance trong scene không đồng nghĩa sửa vị trí mặc định của prefab; thay đổi riêng thường được lưu dưới dạng override.
- Nếu cả hai renderer cùng tham chiếu `Wood.mat`, thay đổi trực tiếp trên asset material có thể hiện ở cả hai.
- Xóa GameObject khỏi scene không xóa prefab, script hoặc material asset. Prefab có thể tiếp tục được đặt ở scene khác.
- Prefab mang theo cấu trúc và cấu hình mặc định; scene quyết định các instance cụ thể và liên kết tới những đối tượng chỉ tồn tại trong scene đó. Cần thận trọng khi cố lưu vào prefab một tham chiếu tới GameObject chỉ thuộc scene.

## 9. Ghi nhớ để thiết kế dự án Unity

Một câu hỏi hữu ích khi làm việc trong Editor là: **“Mình đang sửa dữ liệu nguồn trong Project, cấu hình chung của prefab, hay một instance cụ thể trong scene?”** Trả lời đúng giúp tránh thay đổi lan rộng ngoài ý muốn.

Khi cần hiển thị, phát âm thanh hoặc xử lý vật lý, hãy hỏi tiếp **“GameObject nào sở hữu component thực hiện việc này, và component đang tham chiếu đến asset nào?”** Cách đặt câu hỏi đó làm rõ luồng từ tài nguyên, hành vi C# đến kết quả người chơi nhìn và nghe thấy, đồng thời hỗ trợ bảo trì, tái sử dụng và tối ưu hiệu năng khi phát hành trò chơi.
