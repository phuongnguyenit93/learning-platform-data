# Thiết lập trình soạn thảo C#, debugger và môi trường làm việc

Trong quá trình phát triển trò chơi bằng **Unity**, Unity Editor quản lý scene, GameObject, prefab, asset và vòng đời chạy game; còn trình soạn thảo C# giúp viết và bảo trì script như `MonoBehaviour`. Khi có lỗi, **debugger** cho phép dừng chương trình tại dòng code, xem giá trị biến và lần theo luồng gọi hàm. Một môi trường làm việc được thiết lập đúng sẽ giúp ba công cụ này phối hợp nhất quán, giảm lỗi kiểu “viết được code nhưng không có gợi ý”, “đặt breakpoint không dừng” hoặc “máy đồng đội mở dự án thì hỏng tham chiếu”.

Bài học này hướng dẫn thiết lập môi trường cho một dự án Unity thông thường, dùng được cho cả người học làm một mình lẫn nhóm phát triển. Tên và vị trí một số menu có thể thay đổi giữa các phiên bản Unity/IDE; nguyên tắc cốt lõi là **Unity biên dịch script và điều khiển vòng đời game, IDE hỗ trợ chỉnh sửa và gỡ lỗi, còn thiết bị đích là nơi xác nhận hành vi thực tế**.

## 1. Hiểu các thành phần trước khi cài đặt

Một môi trường làm việc C# trong Unity thường có năm thành phần:

| Thành phần | Vai trò chính | Điều cần kiểm tra |
| --- | --- | --- |
| **Unity Hub** | Quản lý phiên bản Unity Editor và mở dự án | Đã cài đúng phiên bản Editor mà dự án sử dụng |
| **Unity Editor** | Nhập asset, biên dịch script Unity, quản lý scene/prefab, chạy Play Mode và build | Mở dự án không có lỗi import hoặc lỗi biên dịch |
| **IDE/trình soạn thảo C#** | Chỉnh sửa, điều hướng code, gợi ý API, refactor, đặt breakpoint | Nhận diện đúng project và Unity API |
| **Công cụ tích hợp Unity–IDE** | Kết nối Unity project với IDE, tạo/sử dụng project C# và phiên gỡ lỗi | Mở script từ Unity, tìm kiểu `MonoBehaviour`, kết nối debugger |
| **Thiết bị đích và build modules** | Kiểm tra game trên Android, iOS, PC, Web hoặc nền tảng đã chọn | Có module/SDK tương ứng khi cần build và debug Player |

**Không phải cài một .NET SDK bất kỳ rồi dùng `dotnet run` là chạy được trò chơi Unity.** Unity có hệ thống build, bộ biên dịch và profile API C#/.NET riêng theo phiên bản; Unity Editor chịu trách nhiệm biên dịch các script thuộc dự án. IDE chỉ cần đủ khả năng hiểu mã nguồn và giao tiếp với quá trình chạy của Unity. Một số IDE/extension có thể yêu cầu cài thêm thành phần .NET cho dịch vụ phân tích code; hãy làm theo yêu cầu của IDE đó.

### 1.1. Chọn IDE phù hợp

| Lựa chọn | Nền tảng làm việc | Điểm mạnh | Lưu ý thiết lập |
| --- | --- | --- | --- |
| **Visual Studio** | Chủ yếu Windows | Debugger mạnh, điều hướng C#, tích hợp công cụ Unity | Khi cài bằng Visual Studio Installer, chọn thành phần/workload hỗ trợ phát triển game với Unity; kiểm tra công cụ tích hợp Unity |
| **JetBrains Rider** | Windows, macOS, Linux | Phân tích C# và Unity API, điều hướng/refactor, debugger tích hợp | Bật hỗ trợ Unity và kiểm tra plugin/tích hợp tương ứng trong Unity |
| **Visual Studio Code** | Windows, macOS, Linux | Nhẹ, linh hoạt, có nhiều extension | Cần bộ extension hỗ trợ **Unity/C#** và khả năng debug Unity phù hợp; VS Code đơn thuần không tự có đầy đủ các tính năng đó |

Không nhất thiết cả nhóm phải dùng cùng IDE. Tuy nhiên, cả nhóm nên thống nhất **phiên bản Unity Editor, cấu trúc project, quy ước định dạng và cách kiểm thử** để mã nguồn có thể mở được bằng IDE khác. Nếu chọn Visual Studio, tránh nhầm với Visual Studio Code vì hai ứng dụng có hệ thống extension và cách gỡ lỗi khác nhau.

### 1.2. Chuẩn bị phiên bản Unity và module nền tảng

1. Mở Unity Hub, chọn đúng project và phiên bản Editor được nhóm thống nhất. Nếu dự án báo cần phiên bản khác, hãy xác nhận trước khi cho phép nâng cấp dữ liệu project.
2. Trong danh sách cài đặt Editor, bổ sung **Build Support** cho thiết bị đích khi cần. Chẳng hạn build Android có thể cần Android Build Support và các thành phần SDK/NDK/OpenJDK do Unity cung cấp hoặc cấu hình.
3. Cài một IDE C# tương thích với hệ điều hành và phiên bản Unity đang sử dụng.
4. Khởi động Unity Editor, mở project, đợi việc nhập asset và biên dịch ban đầu kết thúc. Mở **Console** để kiểm tra có lỗi biên dịch C# trước khi thiết lập debugger hay không.

Trên macOS, thao tác build cho iOS thường còn phụ thuộc bộ công cụ Apple/Xcode và yêu cầu ký ứng dụng; trên Windows, quy trình Android/PC có thể khác. **Chỉ cài các module thực sự cần cho nền tảng phát hành** để giữ môi trường gọn và dễ kiểm soát.

## 2. Kết nối Unity với trình soạn thảo C#

### 2.1. Chọn External Script Editor

Trong Unity, mở phần thiết lập dành cho trình soạn thảo mã nguồn:

- Trên Windows/Linux, thường là **Edit → Preferences → External Tools**.
- Trên macOS, thường là **Unity → Settings/Preferences → External Tools**.

Ở mục **External Script Editor**, chọn Visual Studio, Rider hoặc VS Code đã cài. Nếu IDE không xuất hiện, có thể cần chọn đường dẫn thực thi của ứng dụng hoặc cài lại thành phần tích hợp.

Tại khu vực External Tools, một số phiên bản Unity cho phép chọn loại package được đưa vào project C# và có nút **Regenerate project files**. Các mục có thể thay đổi tùy phiên bản. Mục tiêu là bảo đảm IDE nhận được thông tin assembly và tham chiếu thích hợp, đặc biệt khi code dùng API từ Unity packages.

Kiểm tra kết nối bằng cách mở một file `.cs` từ cửa sổ **Project** trong Unity. IDE đúng sẽ mở file, hiển thị cấu trúc C# và nhận diện các kiểu như `MonoBehaviour`, `GameObject`, `Transform`, `Vector3`.

### 2.2. Kiểm tra thành phần tích hợp Unity–IDE

Trong **Window → Package Manager**, kiểm tra thành phần tích hợp trình soạn thảo tương ứng với IDE nếu phiên bản Unity của bạn yêu cầu. Chẳng hạn, các project Unity có thể sử dụng gói **Visual Studio Editor** hoặc **JetBrains Rider Editor** để hỗ trợ kết nối. Đối với VS Code, hãy dùng hướng dẫn của extension Unity/C# tương thích với phiên bản đang cài; các workflow VS Code cũ có thể khác với bộ extension mới.

Nếu **IntelliSense** hoặc tính năng điều hướng báo không tìm thấy `UnityEngine`:

1. Xác nhận file C# đang nằm trong thư mục thuộc Unity project và **Unity Editor đã mở đúng project**.
2. Đợi Unity biên dịch thành công; sửa các lỗi C# xuất hiện trong **Console**.
3. Mở file từ **Unity Project**, thay vì chỉ mở một file rời không có ngữ cảnh project.
4. Kiểm tra External Script Editor, extension/plugin Unity của IDE, và thử **Regenerate project files** nếu có.
5. Trong IDE, mở lại project/solution hoặc khởi động lại dịch vụ phân tích C#; nếu chưa được, kiểm tra assembly definition (`.asmdef`) và các tham chiếu package.

Các file solution/project C# (`.sln`, `.csproj`) thường được Unity sinh để phục vụ IDE. **Không sửa trực tiếp file được sinh ra để thêm tham chiếu quan trọng cho gameplay**, vì Unity có thể tạo lại chúng. Nếu muốn thay đổi ranh giới assembly hoặc dependency của script, hãy dùng `.asmdef` và quản lý package trong Unity.

### 2.3. Phân biệt lỗi Unity và lỗi phân tích của IDE

Có thể gặp trường hợp Unity biên dịch và chạy được, nhưng IDE vẫn gạch chân một API Unity. Đó có thể là lỗi đồng bộ thông tin project hoặc extension, chưa chắc là lỗi code. Ngược lại, IDE không báo đỏ không có nghĩa Unity sẽ biên dịch được nếu tham chiếu assembly hoặc API của nền tảng không hợp lệ.

Hãy lấy **Console của Unity và kết quả build thực tế** làm cơ sở xác định code có biên dịch được hay không; dùng IDE để hỗ trợ phát hiện sớm và sửa lỗi thuận tiện hơn. Khi xác nhận lỗi, ghi kèm phiên bản Unity, IDE/extension, tên assembly, thông báo lỗi và cách tái hiện.

## 3. Tổ chức môi trường làm việc C# trong project

### 3.1. Cấu trúc thư mục dễ bảo trì

Một ví dụ bố trí thư mục project nhỏ:

```text
MyUnityGame/
├── Assets/
│   ├── Scenes/
│   │   ├── MainMenu.unity
│   │   └── Gameplay.unity
│   ├── Scripts/
│   │   ├── Gameplay/
│   │   ├── UI/
│   │   └── Systems/
│   ├── Prefabs/
│   ├── Art/
│   ├── Audio/
│   └── Settings/
├── Packages/
└── ProjectSettings/
```

Đây chỉ là **cấu trúc tham khảo**, không phải quy định Unity buộc phải dùng. Unity lưu tham chiếu giữa scene, prefab, script và asset qua thông tin định danh trong file `.meta`; vì vậy, việc di chuyển/đổi tên asset nên thực hiện qua cửa sổ **Project** khi có thể, để Unity cập nhật và duy trì tham chiếu. Đừng xóa file `.meta` rồi để Unity tạo GUID mới một cách tùy tiện.

Trong code:

- Đặt tên lớp `MonoBehaviour` phù hợp tên file C#, ví dụ `PlayerMover.cs` chứa `public class PlayerMover : MonoBehaviour`. Điều này giúp Unity nhận diện script để gắn component ổn định.
- Tách logic gameplay, thao tác UI, dữ liệu cấu hình và giao tiếp với hệ thống ngoài thành các phần có trách nhiệm rõ ràng.
- Dùng `[SerializeField]` cho giá trị cần cấu hình trong **Inspector** thay vì buộc mọi thay đổi phải sửa code.
- Dùng prefab để tái sử dụng GameObject và component đã thiết lập; chỉnh trực tiếp các thành phần cần thay đổi trong Inspector, không ghi đè bằng code mọi frame nếu không có lý do.
- Khi dự án phát triển, cân nhắc **assembly definition** (`.asmdef`) để phân nhóm mã và kiểm soát tham chiếu/chi phí biên dịch. Không cần chia assembly quá vụn khi dự án còn nhỏ.

### 3.2. Quy ước định dạng và cấu hình IDE

Thống nhất dấu cách/thụt dòng, encoding UTF-8, dấu xuống dòng, quy ước tên lớp/phương thức và cách sắp xếp `using`. Có thể sử dụng **EditorConfig** nếu nhóm muốn IDE tự áp dụng cấu hình chung. Ví dụ về nội dung tham khảo của `.editorconfig`:

```ini
root = true

[*.cs]
charset = utf-8
indent_style = space
indent_size = 4
end_of_line = lf
insert_final_newline = true
```

Chọn quy ước thực tế theo dự án; không đổi định dạng toàn bộ code chỉ vì một máy tính có setting khác. Bật tùy chọn lưu file nhất quán, đóng bớt extension không dùng và bảo đảm IDE có thể hiển thị lỗi, cảnh báo, định nghĩa, references và call hierarchy.

### 3.3. Hệ thống quản lý phiên bản

Trong **Project Settings → Editor**, kiểm tra **Asset Serialization**: chế độ text (thường gọi là **Force Text**) giúp nhiều asset Unity dễ so sánh thay đổi hơn. Tùy phiên bản Unity, có thể còn mục quản lý hiển thị file `.meta` trong phần Version Control/Editor. Dù giao diện có thay đổi, điều cần bảo đảm là **file `.meta` được giữ cùng asset**.

Với Git, về nguyên tắc:

| Nên đưa vào quản lý phiên bản | Thường loại khỏi kho nguồn |
| --- | --- |
| `Assets/` (bao gồm `.meta`) | `Library/`, `Temp/`, `Obj/`, `Logs/` |
| `Packages/` (như manifest và lock file) | Các thư mục build đầu ra và cache có thể tạo lại |
| `ProjectSettings/` | File cấu hình cục bộ của IDE và thư mục `UserSettings/` tùy chính sách nhóm |
| Các script/config dùng chung đã được nhóm đồng ý | Dữ liệu cá nhân, tệp tạm, bản sao asset và cấu hình chứa bí mật |

Các file `.sln`/`.csproj` sinh tự động thường không cần lưu vào Git nếu project có thể tái tạo chính xác chúng. Nếu muốn chia sẻ cấu hình IDE, chỉ commit những file cấu hình đã được nhóm kiểm tra, ví dụ `.editorconfig` hoặc cấu hình workspace không phụ thuộc đường dẫn máy riêng.

**Không dùng tên đường dẫn tuyệt đối của một máy trong logic game hoặc cài đặt team-wide.** Cả IDE, Unity và các công cụ build cần trỏ tới thư mục project đúng trên từng máy; cấu hình máy cá nhân nên ở vùng local.

## 4. Kiểm tra vòng lặp viết script → biên dịch → chạy Unity

Sau khi cài IDE, tạo một script nhỏ để xác nhận toàn bộ quy trình. Ví dụ, tạo file **`DebuggerProbe.cs`** trong `Assets/Scripts/`:

```csharp
using UnityEngine;

public sealed class DebuggerProbe : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float speed = 1.5f;

    private float elapsed;

    private void Start()
    {
        Debug.Log(
            $"DebuggerProbe started on {gameObject.name}; speed = {speed}",
            this);
    }

    private void Update()
    {
        elapsed += Time.deltaTime;
        transform.Translate(Vector3.right * (speed * Time.deltaTime), Space.World);

        if (elapsed >= 2f)
        {
            Debug.Log($"Position = {transform.position}", this);
            elapsed = 0f;
        }
    }
}
```

Đoạn mã là một component `MonoBehaviour`: **`Start`** chạy khi component bắt đầu hoạt động; **`Update`** được Unity gọi mỗi frame khi component đang hoạt động. `Time.deltaTime` giúp quãng dịch chuyển tỷ lệ với thời gian giữa hai frame thay vì phụ thuộc trực tiếp vào FPS. `[SerializeField]` khiến biến `speed` riêng tư có thể chỉnh trong Inspector; `[Min(0f)]` tạo ràng buộc hiển thị cho giá trị Inspector.

Thực hiện:

1. Trong Unity, tạo một **3D Object → Cube** hoặc một GameObject khác trong scene; đặt tên `ProbeObject`.
2. Gắn component `DebuggerProbe` vào GameObject qua **Add Component** hoặc kéo script từ cửa sổ Project vào Inspector.
3. Chọn GameObject, chỉnh **Speed** trong Inspector (ví dụ `1.5`).
4. Lưu scene, mở **Console**, nhấn **Play**. GameObject sẽ di chuyển theo trục X của thế giới và Console ghi thông báo mỗi khoảng hai giây.
5. Nhấn **Stop** để kết thúc Play Mode; thay đổi vị trí của GameObject trong Play Mode thông thường không được lưu vĩnh viễn vào scene.

Nếu script không xuất hiện trong Add Component, kiểm tra tên lớp và tên file, kiểu kế thừa `MonoBehaviour`, trạng thái biên dịch trong Console, và bảo đảm lớp không phải kiểu chỉ dành cho Editor hoặc bị loại khỏi assembly/runtime tương ứng.

**Lưu ý:** `Debug.Log` định kỳ phục vụ bài kiểm tra tích hợp. Trong game thật, không nên ghi log nhiều lần mỗi frame hoặc để lại log chẩn đoán tốn chi phí, tạo rác dữ liệu.

## 5. Thiết lập debugger để dừng và quan sát mã C#

### 5.1. Các khái niệm thiết yếu

| Công cụ debug | Cách sử dụng |
| --- | --- |
| **Breakpoint** | Điểm yêu cầu debugger dừng trước khi thực thi dòng code cụ thể |
| **Continue/Resume** | Tiếp tục chạy từ điểm đang tạm dừng |
| **Step Over** | Thực thi dòng hiện tại rồi dừng tại dòng kế tiếp, không đi sâu vào lời gọi hàm |
| **Step Into/Step Out** | Đi vào hàm được gọi hoặc chạy đến khi thoát khỏi hàm hiện tại |
| **Locals/Watch** | Xem giá trị biến cục bộ hoặc biểu thức cần theo dõi |
| **Call Stack** | Xem chuỗi lời gọi dẫn đến vị trí dừng |
| **Console/Stack Trace** | Xem `Debug.Log`, cảnh báo/lỗi và vị trí code gây lỗi |

Debugger dành cho **dòng thực thi C# đang chạy**. Nếu code chưa được gọi, breakpoint sẽ không tự dừng. Nếu ứng dụng đang lỗi biên dịch, Unity chưa thể chạy phiên bản script mới để debugger kiểm tra.

### 5.2. Attach debugger vào Unity Editor

Thao tác cụ thể khác nhau theo IDE, nhưng quy trình chung giống nhau:

1. Đặt breakpoint tại dòng `Debug.Log(...)` trong phương thức `Start` của `DebuggerProbe.cs`.
2. **Attach** IDE tới tiến trình **Unity Editor của đúng project**. Trong Visual Studio, tìm lệnh kiểu **Attach Unity Debugger**; trong Rider, dùng cấu hình/lệnh **Attach to Unity Editor**; trong VS Code, chọn phiên debug Unity được extension cung cấp.
3. Kiểm tra trạng thái debugger đã kết nối. Nếu máy mở nhiều Editor, hãy xác nhận đường dẫn/tên project thay vì chọn bừa một tiến trình.
4. Quay lại Unity và nhấn **Play**. Khi `Start` chạy, IDE dừng ở breakpoint.
5. Xem `speed`, `gameObject.name`, `transform.position` trong Locals/Watch và chuỗi gọi trong Call Stack. Dùng **Step Over**, sau đó **Continue** để game tiếp tục.
6. Đặt breakpoint tại lệnh `Debug.Log` bên trong khối `if (elapsed >= 2f)` nếu muốn quan sát trạng thái sau nhiều frame.

Nếu game dừng tại breakpoint, đây là hành vi có chủ đích; quá trình chạy Unity có thể chờ cho đến khi bạn tiếp tục từ IDE. Khi đo FPS hoặc thực hiện kiểm thử thời gian, hãy tháo breakpoint và tách việc debug logic khỏi phép đo hiệu năng.

Ví dụ nhỏ để đọc Call Stack: nếu `Update` gọi `MoveCharacter()`, sau đó hàm này gọi `ApplyMovement()` và phát sinh lỗi, breakpoint trong `ApplyMovement()` giúp lần ngược chuỗi gọi để tìm ai truyền giá trị không hợp lệ.

### 5.3. Debug trực tiếp trong Unity Editor hay trên Player?

| Kiểu phiên chạy | Khi nên dùng | Điều kiện/lưu ý |
| --- | --- | --- |
| **Unity Editor Play Mode** | Kiểm tra logic game, component, scene, prefab, state khi phát triển | IDE attach vào Editor, script đã compile; hành vi có thể khác build phát hành |
| **Development Build trên thiết bị/PC** | Điều tra lỗi chỉ xuất hiện ở Player hoặc thiết bị đích | Bật chế độ **Development Build**, **Script Debugging** khi nền tảng hỗ trợ; attach đúng Player |
| **Build gần phát hành** | Xác nhận hành vi cuối, hiệu năng, kích thước và tương thích thiết bị | Thường không bật debug toàn bộ; dùng log và công cụ profiler tương ứng để xác nhận |

Để debug một Player, chọn nền tảng trong **Build Profiles/Build Settings** (tùy phiên bản Unity), bật **Development Build** và **Script Debugging** khi có tùy chọn, rồi build/chạy ứng dụng. Trong IDE, chọn kết nối tới **Unity Player**, không phải Unity Editor. Với thiết bị di động, cần bảo đảm máy tính nhận thiết bị, đường kết nối cho phép debug và ứng dụng đang chạy đúng bản build vừa tạo. Việc attach từ xa, biểu tượng debugger và tính năng đánh dấu breakpoint phụ thuộc IDE, scripting backend và nền tảng.

Không nhầm **Script Debugging** với **Autoconnect Profiler**: cái thứ nhất phục vụ debugger mã C#, còn profiler dùng để đo thời gian CPU/GPU, cấp phát và hiệu năng. Hai cơ chế có thể cùng xuất hiện ở cấu hình phát triển nhưng trả lời các câu hỏi khác nhau.

## 6. Phân tích lỗi thường gặp trong quá trình làm việc

### 6.1. Lỗi biên dịch C# trong Unity

Ví dụ:

```text
Assets/Scripts/DebuggerProbe.cs(12,9): error CS0103:
The name 'unknownValue' does not exist in the current context
```

Thông báo gồm tên file, dòng/cột và mã lỗi. Nhấp đúp vào dòng lỗi trong **Console** để mở vị trí tương ứng trong IDE. Sửa mã, lưu lại, chờ Unity import và compile, rồi xác nhận lỗi biến mất.

Một số lỗi thường gặp:

- **CS0103:** tên biến/phương thức không tồn tại trong ngữ cảnh; kiểm tra chính tả và phạm vi khai báo.
- **CS0246:** không tìm thấy kiểu hoặc namespace; kiểm tra `using`, package, assembly definition và tham chiếu.
- **CS0117/CS1061:** thành viên không tồn tại trên kiểu; kiểm tra kiểu thật, tên API và khác biệt phiên bản Unity/package.
- **Không gắn được `MonoBehaviour`:** xem lại tên file/tên lớp, compile error, assembly và việc lớp có kế thừa `MonoBehaviour` hay không.

Sửa lỗi biên dịch theo thứ tự từ các lỗi nền tảng/tham chiếu trước; một lỗi đầu có thể kéo theo nhiều lỗi khác.

### 6.2. Breakpoint rỗng/không dừng

Kiểm tra theo thứ tự:

1. Unity Console còn lỗi compile không? Breakpoint đặt ở mã mới nhưng Unity chưa compile thành công có thể không tương ứng với code đang chạy.
2. IDE có **attach tới đúng Unity Editor hoặc Player** không? Có nhiều Unity process trên máy không?
3. Script có thật sự được gọi không? GameObject/component đang active/enabled không? Logic có đi qua nhánh chứa breakpoint không?
4. Breakpoint có nằm trên dòng thực thi hợp lệ không? Thử đặt ở `Start`, `Update` hoặc lệnh có tác dụng rõ ràng.
5. Đang debug Player thì build có bật **Script Debugging** không? Đã build lại sau thay đổi code chưa?
6. Plugin/extension Unity, project C# và thông tin debug có đồng bộ không? Thử mở lại project, tạo lại project files hoặc tạo Development Build mới nếu cần.

**Không xóa toàn bộ thư mục project hay reset project settings** chỉ vì breakpoint chưa hoạt động. Hãy xác định lỗi nằm ở attach, compile, execution path hay phiên bản build trước.

### 6.3. `NullReferenceException` và tham chiếu trong Inspector

Ví dụ script có:

```csharp
[SerializeField] private Transform target;

private void Update()
{
    if (target == null)
    {
        Debug.LogWarning("Target has not been assigned.", this);
        return;
    }

    transform.position = Vector3.MoveTowards(
        transform.position,
        target.position,
        Time.deltaTime);
}
```

Nếu `target` chưa được gán trong Inspector, truy cập trực tiếp `target.position` sẽ gây lỗi null. Trước tiên hãy chọn đúng GameObject và **kiểm tra field `target` trong Inspector**. Sau đó dùng breakpoint/Watch tại `Update` để xem tham chiếu và tìm vì sao nó chưa được gán, bị hủy hoặc thay đổi trong runtime. Kiểm tra cả trường hợp tham chiếu trỏ tới đối tượng Unity đã bị `Destroy`: đối tượng Unity có cách so sánh với `null` đặc thù.

Khối code ví dụ trên minh họa cách phòng lỗi và truy vết; không có nghĩa mọi tham chiếu rỗng đều nên bị im lặng bỏ qua. Nếu một dependency bắt buộc phải tồn tại, hãy ghi lỗi rõ ràng và sửa nơi cấu hình hoặc khởi tạo nó.

### 6.4. Code thay đổi nhưng Editor không phản ánh

Trong điều kiện bình thường, Unity theo dõi thay đổi asset và biên dịch lại script sau khi bạn lưu. Nếu mã mới không xuất hiện:

- Xác nhận đã **Save** file C# trong IDE, không chỉ sửa buffer chưa lưu.
- Chờ Unity hoàn thành import/compile; kiểm tra thanh tiến trình và Console.
- Kiểm tra thiết lập tự refresh asset và trạng thái cập nhật của Unity Editor theo phiên bản; thử đưa focus về Unity hoặc yêu cầu refresh thủ công nếu cần.
- Kiểm tra file đang mở có nằm đúng project hay đang là **bản sao ở thư mục khác**.
- Nếu đang Play Mode, hiểu rằng biên dịch/assembly reload có thể khiến trạng thái runtime thay đổi hoặc trì hoãn cập nhật tùy chế độ.
- Nếu có **Enter Play Mode Options** và tắt Domain Reload, các biến static và đăng ký sự kiện static có thể giữ trạng thái giữa các lượt Play. Cần thiết kế reset state phù hợp, tránh tưởng mã mới không chạy vì dữ liệu cũ còn tồn tại.

## 7. Phối hợp Console, debugger, Inspector và Profiler

Mỗi công cụ phù hợp một loại vấn đề:

| Vấn đề | Công cụ ưu tiên | Lý do |
| --- | --- | --- |
| Script không biên dịch, exception có stack trace | **Unity Console** → IDE | Tìm nhanh file, dòng code và thông điệp lỗi |
| Giá trị biến đổi sai trong `Update` | **Debugger** và Watch/Call Stack | Dừng chính xác lúc logic chạy, theo dõi giá trị |
| Vị trí GameObject, component, tham chiếu prefab sai | **Hierarchy/Inspector**, rồi debugger | Xem trạng thái đang gán trong scene/prefab và runtime |
| FPS thấp, giật khung hình, GC spike | **Unity Profiler** trên môi trường đo phù hợp | Định lượng thời gian, cấp phát và xác định nút thắt |
| Lỗi chỉ xảy ra trên Android/PC build | **Development Build, Player logs, debugger/Profiler trên thiết bị** | Phân biệt hành vi Editor với Player |

Không đặt hàng trăm breakpoint trong đoạn `Update` đang chạy mỗi frame rồi kết luận game “giật”. Thời gian tạm dừng do debugger không phản ánh hiệu năng thực. Ngược lại, không dựa duy nhất vào `Debug.Log` để tìm lỗi trạng thái phức tạp nếu có thể dùng breakpoint và Watch.

Đối với hành vi vật lý, nhớ rằng `FixedUpdate` có nhịp cập nhật khác `Update`; kiểm tra thay đổi Rigidbody trong hệ thống tương ứng. Với hoạt ảnh, UI và âm thanh, khi dữ liệu Inspector đúng nhưng hiển thị sai, hãy xác nhận scene, GameObject, prefab instance và thứ tự cập nhật trước khi đổ lỗi cho IDE.

## 8. Quy trình làm việc hằng ngày cho một lập trình viên Unity

Một chu kỳ làm việc có thể lặp lại như sau:

1. **Mở đúng project:** kiểm tra phiên bản Unity và trạng thái package/import, nhận thay đổi từ quản lý phiên bản theo quy ước nhóm.
2. **Xem Console trước khi sửa:** bảo đảm các lỗi đã tồn tại được nhận diện; tránh tạo thay đổi trên nền project vốn không biên dịch.
3. **Sửa một phạm vi nhỏ trong IDE:** viết C#, lưu, chạy phân tích code; không chỉnh trực tiếp file project C# tự sinh để giải quyết dependency.
4. **Quay về Unity:** chờ compile, gắn component và cấu hình field trong Inspector, lưu scene/prefab khi cần.
5. **Chạy tình huống kiểm thử:** kiểm tra hành vi trong Play Mode; dùng debugger nếu giá trị/nhánh xử lý chưa rõ.
6. **Kiểm thử Player khi liên quan nền tảng:** tạo build phát triển trên thiết bị đích đối với lỗi phụ thuộc input, cảm ứng, hiệu năng, đồ họa, bộ nhớ hoặc quyền truy cập hệ thống.
7. **Xem lại thay đổi:** bảo đảm không vô tình commit cache, file IDE local, log nhạy cảm hoặc các thay đổi scene/prefab phát sinh khi đang thử nghiệm; lưu/chia sẻ kết quả test ngắn gọn.

Với nhóm nhiều người, nên thống nhất một checklist môi trường ngắn: **phiên bản Unity Editor**, IDE được hỗ trợ, cách cài integration, build modules tối thiểu, nền tảng kiểm thử, cấu hình Git và quy ước đặt tên. Nếu onboarding thành viên mới, yêu cầu họ mở scene mẫu, chạy script `MonoBehaviour`, đặt breakpoint và build thử trước khi nhận feature lớn; đây là cách kiểm tra dây chuyền công cụ có thực sự hoạt động.

## 9. Bài thực hành: thiết lập và gỡ lỗi một component

**Mục tiêu.** Xác nhận trên máy học viên rằng Unity Editor, IDE C# và debugger phối hợp thành công, đồng thời phân biệt lỗi cấu hình Inspector với lỗi code.

**Yêu cầu thực hiện:**

1. Chọn IDE C# và cấu hình trong **External Tools** của Unity. Mở một file C# bằng cách nhấp đúp trong cửa sổ Project; kiểm tra IDE nhận diện `MonoBehaviour`.
2. Tạo `DebuggerProbe.cs` theo ví dụ mục 4, gắn vào một Cube và đặt `speed = 1.5` trong Inspector.
3. Đặt breakpoint tại dòng `Debug.Log` trong `Start`, **attach vào Unity Editor trước khi nhấn Play**. Khi dừng, đọc giá trị `speed` và tên `gameObject`.
4. Tiếp tục chạy, quan sát Cube di chuyển; sau đó đặt breakpoint bên trong `if (elapsed >= 2f)` và đọc `elapsed`, `transform.position`.
5. Thử tạo thêm field `[SerializeField] private Transform target;` mà chưa gán vào Inspector; viết điều kiện `if (target == null)` để cảnh báo, sau đó gán một GameObject khác vào field và so sánh hành vi trước/sau.
6. Ngắt debugger, dừng Play Mode, kiểm tra Console sạch lỗi biên dịch; ghi ngắn gọn IDE, phiên bản Unity, bước attach và một lỗi đã gặp/cách sửa.

**Tự đối chiếu kết quả:**

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Editor ↔ IDE | Mở đúng file từ Unity; IDE nhận diện `UnityEngine` và lớp `MonoBehaviour` |
| Compile và Inspector | Script xuất hiện trong Add Component; chỉnh được `speed` ở Inspector; không có compile error |
| Debugger | Breakpoint `Start` được kích hoạt khi Play; Watch/Locals hiển thị `speed` và `gameObject` |
| Hiểu vòng đời script | Thấy `Start` chạy khi bắt đầu, `Update` được gọi theo frame và Cube di chuyển theo `Time.deltaTime` |
| Hiểu tham chiếu Unity | Nhận diện `target` chưa được gán, tìm được vị trí field trong Inspector và kiểm tra null đúng chỗ |
| Tái lập môi trường | Biết IDE đang được cấu hình ở đâu, cách refresh project files và điều kiện để debug Player |

**Câu hỏi mở rộng:** Nếu breakpoint dừng bình thường trong Unity Editor nhưng không dừng trên bản Android, em sẽ xác minh những điểm nào trước? Hướng trả lời: xác nhận phiên bản build chứa code mới, chế độ **Development Build/Script Debugging**, kết nối đúng **Player**, luồng xử lý có chạy trên thiết bị, và khả năng hỗ trợ của IDE/debugger trên cấu hình đó. Nếu `UnityEngine` chỉ bị gạch chân trong IDE nhưng game vẫn chạy, ưu tiên kiểm tra project files và tích hợp IDE trước khi sửa code gameplay.

Sau bài học, người học cần tự **chọn và kết nối IDE C# với Unity, chạy thử một `MonoBehaviour`, gỡ lỗi bằng breakpoint/Watch/Call Stack, phân biệt biên dịch trong Editor với debug Player, xử lý lỗi tích hợp thường gặp và duy trì môi trường làm việc thống nhất cho dự án**.
