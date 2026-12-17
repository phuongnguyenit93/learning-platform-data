# Cài đặt Editor, module nền tảng và tạo dự án từ template

> **Chương:** Dự án và Editor  
> **Phạm vi:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity, từ tổ chức scene, GameObject, prefab và hành vi C#/`MonoBehaviour` đến hình ảnh, âm thanh, vật lý, tài nguyên và đo hiệu năng trên thiết bị đích.

Một dự án Unity có thể mở được trên máy này nhưng thiếu công cụ để chạy hoặc đóng gói cho máy khác. Nguyên nhân thường nằm ở ba lựa chọn lúc khởi đầu: **phiên bản Unity Editor**, **module hỗ trợ nền tảng** và **template của dự án**. Bài này hướng dẫn thiết lập ba thành phần đó, tạo dự án đầu tiên và kiểm tra môi trường bằng một scene thực sự chạy được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Unity Hub, Unity Editor, build module, project template và package.
2. Chọn đúng phiên bản Editor và cài module phù hợp với Windows, macOS, Linux, Android, iOS hoặc Web.
3. Tạo dự án từ template 2D/3D phù hợp, lưu scene, tổ chức thư mục và chạy thử một `MonoBehaviour`.
4. Xác minh môi trường sẵn sàng phát triển; nhận diện những lỗi thường gặp khi tạo hoặc build dự án.

## 2. Năm thành phần cần phân biệt

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Unity Hub** | Quản lý tài khoản/giấy phép, nhiều bản Editor và danh sách dự án. | Dùng Hub để cài Unity Editor và mở dự án. |
| **Unity Editor** | Môi trường biên tập scene, asset, GameObject, prefab, script và chạy Play Mode. | Một phiên bản Unity 6 được dự án sử dụng. |
| **Build module** | Bổ sung công cụ để Unity tạo bản chạy cho nền tảng đích. | Android Build Support, WebGL Build Support. |
| **Project template** | Khởi tạo cấu trúc, gói và thiết lập render ban đầu. | Universal 3D (URP), 2D, High Definition 3D (HDRP). |
| **Package** | Tính năng/thư viện của dự án, do Package Manager quản lý. | Input System, Cinemachine, TextMeshPro. |

Một **module** thường gắn với bản Editor đang cài; một **package** nằm trong cấu hình của từng dự án. Cài Android Build Support không tự biến dự án thành trò chơi Android hoàn chỉnh, và chọn template 3D không tự cài đủ SDK cần thiết để phát hành lên Android.

## 3. Chuẩn bị trước khi cài đặt

- **Máy và hệ điều hành:** kiểm tra hệ điều hành, CPU, RAM và GPU có được phiên bản Editor dự định dùng hỗ trợ hay không. Với dự án 3D/URP, 16 GB RAM trở lên và ổ SSD là mức khởi đầu thực dụng; dự án lớn cần cấu hình cao hơn. Không coi các con số này là yêu cầu tối thiểu chính thức cho mọi phiên bản.
- **Dung lượng:** dành chỗ cho Hub, Editor, module, Android SDK/NDK nếu dùng, cache nhập asset và thư mục `Library` của dự án. Một vài module có thể chiếm nhiều GB.
- **Tài khoản và giấy phép:** chuẩn bị Unity ID, đăng nhập Hub và kích hoạt loại license mà cá nhân hoặc tổ chức được phép sử dụng. Điều kiện dùng Unity Personal phụ thuộc chính sách cấp phép hiện hành.
- **Kết nối mạng:** cần để tải Editor, module, template và nhiều package. Sau lần mở đầu, một phần dữ liệu có thể đã được cache.
- **Đường dẫn:** ưu tiên thư mục dự án có đủ quyền đọc/ghi, ngắn, ổn định, chẳng hạn `D:/UnityProjects`. Tránh tạo trực tiếp trong thư mục hệ thống, thư mục đồng bộ đang xung đột hoặc đường dẫn quá dài.

**Quy tắc chọn phiên bản:** nếu tham gia nhóm hoặc học trên một dự án đã có, dùng **đúng bản Editor** mà dự án yêu cầu. Có thể kiểm tra phiên bản trong `ProjectSettings/ProjectVersion.txt`. Nếu bắt đầu dự án mới và không có ràng buộc, chọn một nhánh **LTS** còn được hỗ trợ, phù hợp với package, tài liệu khóa học và thiết bị đích. Không tự nâng cấp dự án đang dùng lên bản Editor mới hơn khi chưa sao lưu và kiểm tra tính tương thích.

## 4. Cài Unity Hub và Unity Editor

### Bước 1 — Cài và đăng nhập Unity Hub

1. Tải Unity Hub từ trang chính thức: https://unity.com/download.
2. Chạy bộ cài tương ứng với hệ điều hành, mở Hub rồi đăng nhập Unity ID.
3. Hoàn tất bước cấp phép trong Hub nếu được yêu cầu. Nếu không thể tạo/mở dự án, kiểm tra trạng thái license và kết nối trước.

Hub là trình quản lý; chỉ cài Hub **chưa** đủ để sử dụng Editor. Một máy có thể cài nhiều phiên bản Editor độc lập để phục vụ các dự án khác nhau.

### Bước 2 — Cài đúng bản Editor

Trong Hub, mở mục **Installs** → **Install Editor** (tên nút có thể thay đổi đôi chút theo bản Hub). Chọn phiên bản phù hợp:

- **Dự án đã tồn tại:** đối chiếu số phiên bản được nhóm chỉ định hoặc `ProjectVersion.txt`.
- **Dự án mới:** ưu tiên LTS tương thích với nền tảng dự kiến phát hành.
- **Dự án thử nghiệm tính năng mới:** chỉ dùng bản mới hơn khi thực sự cần và đã chấp nhận rủi ro thay đổi API/package.

Chọn vị trí cài đặt có đủ dung lượng, sau đó chọn các module cần thiết ở bước tiếp theo. Chờ Hub báo cài đặt hoàn tất; bản Editor phải xuất hiện trong danh sách **Installs**.

### Bước 3 — Chọn module theo nền tảng đích

| Đích chạy | Module/công cụ cần chú ý | Lưu ý |
| --- | --- | --- |
| **Windows** | Windows Build Support (nếu bản Editor yêu cầu cài riêng). | Kiểm tra kiến trúc và kiểu bản build phù hợp máy chạy. |
| **macOS** | Mac Build Support. | Tạo và thử bản build trên môi trường macOS phù hợp. |
| **Linux** | Linux Build Support. | Có thể cần kiểm thử thêm thư viện và driver của máy đích. |
| **Android** | Android Build Support; **Android SDK & NDK Tools**; **OpenJDK**. | Ưu tiên dùng bộ công cụ Hub cung cấp để các phiên bản tương thích với nhau. |
| **iOS/iPadOS** | iOS Build Support; **Xcode** trên máy Mac để build và ký ứng dụng. | Quy trình phát hành iOS yêu cầu môi trường macOS và cấu hình ký ứng dụng phù hợp. |
| **Trình duyệt** | WebGL Build Support (hoặc tên Web tương ứng ở bản Unity đang dùng). | Kiểm tra API, shader, bộ nhớ và khả năng chạy trên trình duyệt mục tiêu. |

Một số module được cài sẵn hoặc hiển thị khác nhau tùy phiên bản Editor/hệ điều hành. Nếu chưa xác định nền tảng phát hành, chỉ cài những gì cần cho bài thực hành và bổ sung sau. Trong **Installs**, mở menu quản lý của phiên bản Editor → **Add modules** để cài thêm. Module phải được thêm vào **đúng phiên bản Editor** mà dự án sẽ mở.

**Ví dụ chọn module:** làm prototype 3D trên Windows và dự định thử trên điện thoại Android → chuẩn bị Editor, công cụ lập trình C#, Android Build Support kèm SDK/NDK và OpenJDK. Không cần cài iOS Build Support chỉ để chạy Play Mode trên Windows.

### Bước 4 — Chuẩn bị trình soạn thảo C#

Unity biên dịch script C# trong dự án; để viết code thuận tiện, cài một IDE hỗ trợ Unity như Visual Studio, Rider hoặc VS Code cùng extension C#/Unity tương ứng. Trong Editor, mở **Preferences/Settings → External Tools** và chọn trình sửa script. Trên macOS, vị trí menu Preferences/Settings có thể nằm dưới tên ứng dụng Unity; trên Windows thường nằm dưới **Edit**.

Thử mở một script C# từ cửa sổ Project và kiểm tra IDE nhận diện `UnityEngine`, tự hoàn thành API cũng như liên kết trở lại Editor. Nếu IDE báo thiếu tham chiếu trong khi Unity biên dịch bình thường, hãy kiểm tra extension và lựa chọn External Script Editor.

## 5. Chọn template trước khi tạo dự án

Template giúp định hình dự án ban đầu, đặc biệt là **render pipeline**. Đổi pipeline sau khi đã tạo nhiều material, shader, hiệu ứng và asset sẽ tốn công kiểm tra lại, vì vậy nên chọn sớm theo game và phần cứng mục tiêu.

| Template thường gặp | Khi nên chọn | Điều cần cân nhắc |
| --- | --- | --- |
| **2D** | Game sprite, tilemap, camera 2D; học nền tảng 2D. | Kiểm tra template dùng Built-in hay Universal Render Pipeline tùy bản Unity. |
| **Universal 2D / 2D URP** | Game 2D cần 2D Lights hoặc hiệu ứng của URP. | Sprite/material và renderer phải phù hợp URP 2D. |
| **3D (Built-in Render Pipeline)** | Dự án nhỏ, bài học/tài nguyên cũ gắn với Built-in. | Shader, vật liệu và post-processing khác URP/HDRP. |
| **Universal 3D / 3D URP** | Game 3D đa nền tảng; prototype hướng tới PC và thiết bị di động. | Cần tối ưu asset, ánh sáng, shader và hiệu năng theo thiết bị. |
| **High Definition 3D / HDRP** | Dự án 3D đòi hỏi đồ họa cao trên phần cứng đích phù hợp. | Thường nặng hơn và không phù hợp cho nhiều cấu hình di động/Web. |

**Built-in, URP và HDRP không hoán đổi trực tiếp cho mọi shader/material.** Ví dụ, material của một pipeline có thể hiển thị màu hồng khi đưa vào pipeline khác nếu shader không tương thích. Tên template cũng có thể đổi giữa các bản Unity; hãy đọc mô tả và kiểm tra pipeline mà template cài sẵn.

Trong bài này, ta dùng **Universal 3D (URP)** vì phù hợp để thực hành scene, GameObject, script và bước kiểm tra build trên nhiều loại máy. Nếu máy quá yếu hoặc nội dung khóa học yêu cầu Built-in, thay bằng template **3D** tương ứng và điều chỉnh shader khi tạo material.

## 6. Tạo dự án từ template

1. Mở **Unity Hub → Projects → New project**.
2. Chọn **Editor version** đã cài và template **Universal 3D** (một số bản ghi **3D (URP)**).
3. Đặt tên dự án ví dụ `UnityStarter3D`; chọn đường dẫn, ví dụ `D:/UnityProjects/UnityStarter3D`. Kiểm tra thư mục có đủ chỗ trống.
4. Nếu Hub có tuỳ chọn kết nối cloud/version control, chỉ bật khi quy trình học tập hoặc nhóm thực sự sử dụng.
5. Chọn **Create project**. Trong lần mở đầu, Unity sẽ nhập asset, biên dịch script và khởi tạo package. Thời gian tùy máy, phiên bản và template.
6. Khi Editor mở xong, xem **Console** để phát hiện lỗi import hoặc compilation. Phân biệt thông báo thông tin/cảnh báo với **Error** cần xử lý.

Nếu Hub yêu cầu tải thêm template hoặc package, hoàn tất tải qua kênh chính thức. Không đóng Editor giữa lúc Unity vẫn nhập tài nguyên chỉ vì màn hình chưa xuất hiện scene ngay lập tức.

### Những vùng chính trong Editor

| Vùng | Công dụng |
| --- | --- |
| **Hierarchy** | Danh sách GameObject thuộc scene hiện tại và quan hệ cha–con. |
| **Scene** | Không gian bố trí, chọn và chỉnh sửa GameObject trực quan. |
| **Game** | Hình ảnh mà camera game xuất ra khi chạy. |
| **Inspector** | Xem/chỉnh Transform, Component, material, script và thuộc tính đối tượng đang chọn. |
| **Project** | Duyệt asset, scene, prefab, script và các tài nguyên nằm trong dự án. |
| **Console** | Thông báo từ Editor, `Debug.Log`, cảnh báo và lỗi biên dịch/chạy. |
| **Toolbar / Play** | Công cụ thao tác và bật/tắt Play Mode để thử game. |

**Scene** là một tập hợp GameObject được lưu trong asset scene; **GameObject** là đối tượng chứa các Component; **prefab** là mẫu GameObject có thể tái sử dụng. **Play Mode** giúp thử hành vi nhưng những chỉnh sửa thực hiện trong lúc Play thường không được giữ lại sau khi thoát Play Mode. Hãy lưu scene ở chế độ chỉnh sửa.

### Cấu trúc dự án nên nhận diện

```text
UnityStarter3D/
├── Assets/
│   ├── Scenes/
│   │   └── Main.unity
│   ├── Scripts/
│   │   └── SpinCube.cs
│   └── Materials/
│       └── CubeMaterial.mat
├── Packages/
│   ├── manifest.json
│   └── packages-lock.json
├── ProjectSettings/
│   └── ProjectVersion.txt
├── UserSettings/           # Thiết lập cục bộ theo người/máy
└── Library/                # Cache tạo lại được, có thể rất lớn
```

`Assets` chứa nội dung do nhóm tạo/nhập: scene, prefab, texture, âm thanh, animation, script. `Packages/manifest.json` thể hiện các dependency cấp dự án; `ProjectSettings` giữ nhiều cấu hình chung. `Library`, `Temp` và một số thư mục cache khác do Unity tự tái tạo, không phải tài nguyên nguồn cần chia sẻ.

Unity tạo các file `.meta` để giữ GUID liên kết asset. **Giữ `.meta` cùng asset khi di chuyển hoặc đưa vào Git**; xóa/chỉ copy asset mà bỏ `.meta` có thể làm mất liên kết reference từ scene, prefab hay material.

## 7. Thực hành: scene đầu tiên và script chạy thử

Mục tiêu là kiểm tra một quy trình hoàn chỉnh: **template → asset → scene → C# → Play Mode**. Thực hành trên dự án `UnityStarter3D` vừa tạo.

### Bước 1 — Lưu scene chính

Trong Project, tạo thư mục `Assets/Scenes` nếu chưa có. Dùng **File → Save As** để lưu scene hiện tại thành `Assets/Scenes/Main.unity`. Nếu template khởi tạo scene mẫu, có thể giữ nó riêng và tạo scene mới; chỉ cần đảm bảo đang mở `Main.unity` khi thực hành.

### Bước 2 — Tạo nền và khối lập phương

1. Trong **Hierarchy**, tạo **3D Object → Plane**, đặt tên `Ground`, Transform Position `(0, 0, 0)`.
2. Tạo **3D Object → Cube**, đặt tên `SpinningCube`, Position `(0, 0.5, 0)`, Scale `(1, 1, 1)`. Cube cao 1 đơn vị nên tâm ở `y = 0.5` giúp đáy tiếp xúc với Plane.
3. Xác nhận scene có **Main Camera** và một nguồn sáng cần thiết, ví dụ **Directional Light**. Nếu không, tạo chúng và hướng camera để nhìn thấy cube.
4. Trong `Assets/Materials`, tạo một **Material** tên `CubeMaterial`; chọn shader tương thích URP, thường là **Universal Render Pipeline/Lit**, đổi màu **Base Map/Base Color** rồi kéo material lên cube.
5. Nhấn **Ctrl+S** (hoặc **Cmd+S** trên macOS) khi không ở Play Mode.

### Bước 3 — Viết một `MonoBehaviour`

Tạo thư mục `Assets/Scripts`; tạo C# Script tên **`SpinCube.cs`**, mở bằng IDE và dùng nội dung:

```csharp
using UnityEngine;

public class SpinCube : MonoBehaviour
{
    [SerializeField] private float degreesPerSecond = 90f;

    private void Update()
    {
        transform.Rotate(
            Vector3.up,
            degreesPerSecond * Time.deltaTime,
            Space.World
        );
    }
}
```

- `MonoBehaviour` cho phép gắn hành vi script lên một GameObject.
- `Update()` chạy theo mỗi frame; `Time.deltaTime` là thời lượng frame, giúp tốc độ quay gần như không phụ thuộc FPS.
- `[SerializeField]` hiển thị `degreesPerSecond` trong Inspector dù field là `private`.
- `Space.World` xác định quay quanh trục Y của thế giới.

Lưu file. Đợi Unity biên dịch xong và kiểm tra **Console** không có lỗi. Chọn `SpinningCube`, kéo `SpinCube.cs` từ Project vào Inspector (hoặc **Add Component → SpinCube**). Trong Inspector, để `Degrees Per Second = 90`.

Nhấn **Play**. Khối lập phương phải quay quanh trục Y; đây là dấu hiệu Editor đọc được asset, biên dịch script và cập nhật scene. Nhấn **Play** lần nữa để dừng, rồi lưu scene. Nếu script không xuất hiện để gắn, xem lỗi C# ở Console và kiểm tra tên file `SpinCube.cs` trùng tên class `SpinCube`.

### Bước 4 — Kiểm tra khả năng build

Mở **File → Build Profiles** ở Unity 6 (một số bản cũ dùng **File → Build Settings**). Thêm scene `Main.unity` vào danh sách scene của build, chọn nền tảng mục tiêu rồi xem trạng thái hỗ trợ:

1. Với **desktop**, chọn đúng nền tảng tương ứng máy kiểm thử, tạo build vào thư mục ngoài `Assets` như `Builds/Desktop`, rồi chạy thử.
2. Với **Android**, kiểm tra Android Build Support, SDK, NDK và JDK trong **Preferences/Settings → External Tools**; lựa chọn nền tảng Android và thực hiện **Switch Platform** nếu cần. Cấu hình package identifier và các mục player settings trước khi build/chạy trên máy thật.
3. Với **Web**, kiểm tra WebGL/Web Build Support, chuyển nền tảng, build rồi thử qua cách chạy/host mà Unity hỗ trợ; không dựa vào việc mở trực tiếp file build bằng đường dẫn `file://` để đánh giá hoạt động.
4. Với **iOS**, chuẩn bị Mac, Xcode, signing và thiết bị/Simulator được hỗ trợ trước khi thử quy trình build đầy đủ.

**Build thành công không đồng nghĩa trò chơi đã tối ưu trên thiết bị đích.** Khi có bản chạy, cần đo FPS, thời gian tải, bộ nhớ, kích thước build, khả năng nhập liệu và kiểm tra đồ họa/âm thanh đúng nền tảng. Đây là bước tiếp theo của quá trình phát triển và phát hành Unity.

## 8. Các lỗi cài đặt thường gặp

| Biểu hiện | Nguyên nhân có thể gặp | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Hub không cho tạo/mở dự án | Chưa có license hợp lệ, Editor chưa được cài hoặc đường dẫn không ghi được. | Kiểm tra tài khoản/license trong Hub, bản Editor ở Installs và quyền thư mục dự án. |
| Dự án mở bằng bản Unity khác rồi phát sinh lỗi | Không khớp Editor/package, dự án bị nâng cấp không chủ ý. | Đọc `ProjectSettings/ProjectVersion.txt`; mở bằng phiên bản được yêu cầu, khôi phục từ version control nếu đã nâng cấp sai. |
| `Android`/Web không chọn được để build | Thiếu module cho đúng bản Editor. | Quay lại Hub → Installs → Add modules; cài và mở lại Editor nếu cần. |
| Android build báo thiếu Java/SDK/NDK | Module hoặc đường dẫn toolchain chưa phù hợp. | Kiểm tra các thành phần Android Hub cung cấp và đường dẫn ở External Tools; xem lỗi đầy đủ trong Console. |
| Script không gắn được vào Cube | Lỗi biên dịch, tên file/class khác nhau, script không kế thừa `MonoBehaviour`. | Sửa lỗi Console trước, kiểm tra `SpinCube.cs` và class `SpinCube`, chờ Unity biên dịch. |
| Vật thể có màu hồng | Material/shader không tương thích render pipeline hoặc shader báo lỗi. | Xem shader của material, chọn shader URP phù hợp template, kiểm tra thông báo shader trong Console. |
| Build chạy nhưng không có scene mong muốn | Scene chưa thêm/bật trong danh sách build hoặc đang ở scene khác. | Kiểm tra Build Profiles/Build Settings và thứ tự scene được dùng khi khởi động. |
| Máy chậm, thư mục dự án tăng nhanh | Unity đang import asset hoặc tạo cache `Library`; thiếu dung lượng/RAM. | Kiểm tra tiến trình nhập tài nguyên, dung lượng ổ, log/Console và cấu hình máy; tránh xóa cache khi Editor đang hoạt động. |

Khi lỗi xảy ra, đọc **thông báo lỗi đầu tiên có ý nghĩa trong Console** cùng stack trace, xác định bước gây lỗi (import, compile, switch platform hay build), rồi sửa nguyên nhân trước khi thử lại. Nhiều lỗi phía sau chỉ là hệ quả của một lỗi ban đầu.

## 9. Giữ dự án có thể mở lại trên máy khác

Với dự án dùng Git hoặc một hệ thống version control khác, tối thiểu cần chia sẻ **`Assets` kèm các file `.meta`**, **`Packages`** và **`ProjectSettings`**. Thường bỏ qua các thư mục Unity tự tạo như `Library`, `Temp`, `Logs`, `Obj`/`obj`, và đầu ra build theo quy ước nhóm. Dùng mẫu `.gitignore` dành cho Unity và cân nhắc Git LFS cho asset nhị phân lớn.

Ghi lại **phiên bản Unity**, **render pipeline**, **nền tảng mục tiêu** và **module bổ sung** trong tài liệu dự án. Một người khác có thể cài đúng bản Editor, mở dự án qua Hub, để Unity tái tạo cache rồi chạy thử scene. Nếu dự án phụ thuộc package ngoài hoặc asset có giấy phép riêng, cần đảm bảo nguồn cài và quyền sử dụng vẫn hợp lệ.

### Danh sách tự kiểm tra sau bài học

- [ ] Unity Hub hiển thị đúng Editor và license sử dụng được.
- [ ] Editor có module phù hợp với nền tảng sẽ build; nếu dùng Android có SDK, NDK và JDK phù hợp.
- [ ] Dự án `UnityStarter3D` tạo từ Universal 3D/URP và mở không có lỗi biên dịch.
- [ ] Scene `Assets/Scenes/Main.unity` có `Ground`, `SpinningCube`, camera và ánh sáng.
- [ ] `SpinCube.cs` gắn lên cube; nhấn Play thì cube quay, dừng Play trở về trạng thái chỉnh sửa.
- [ ] Scene có trong danh sách build; có thể tạo hoặc ít nhất xác nhận cấu hình bản build cho nền tảng đích.
- [ ] Biết nơi lưu `ProjectVersion.txt`, `manifest.json` và vì sao phải giữ file `.meta`.

**Kết quả mong đợi:** bạn có một dự án Unity mở lại được, hiểu rõ mối quan hệ giữa Editor–module–template, và đã kiểm tra được đường đi từ cấu hình môi trường đến scene có hành vi C#. Đây là nền tảng để tiếp tục học prefab, vật lý, UI, quản lý asset, tối ưu hiệu năng và phát hành trò chơi.
