# Quản lý plugin và phân biệt phụ thuộc của dự án với phụ thuộc engine

> **Trọng tâm bài học:** Quản lý plugin bằng danh tính, vị trí đầu vào và chiều phụ thuộc, không chỉ bằng checkbox Enabled. **Nguyên tắc cốt lõi:** Tách khai báo plugin khỏi dependency module, giữ ranh giới Runtime/Editor và chỉ công nhận target đã được kiểm chứng bằng đúng artifact; một lượt mở Editor không thay cho bản Game đã chạy.

## Mục tiêu học tập

- Phân biệt plugin do dự án mang theo với plugin được cung cấp trong một bản cài engine bằng vị trí descriptor thực tế.
- Tách và ghi bằng chứng cho việc tìm thấy plugin, bật plugin, tải module và sử dụng một asset của plugin.
- Đọc vai trò của `.uproject`, `.uplugin` và `.Build.cs` mà không coi chúng là ba bản sao của cùng một danh sách.
- Vẽ và giải thích chiều phụ thuộc giữa project, project plugin, engine plugin và engine module; nhận ra cạnh kéo Editor vào Game.
- Lập phiếu phụ thuộc có đường dẫn, chủ sở hữu và cách cung cấp để người khác thử lại trên bản sao dự án.
- Viết kết luận riêng cho Editor reopen, build/package và packaged run, nêu bằng chứng còn thiếu thay vì gộp các target.

Một dự án có thể mở bình thường trên máy người tạo nhưng thiếu chức năng trên máy nhận chỉ vì plugin đang nằm trong bản cài engine, không nằm trong thư mục dự án đã bàn giao. Ngược lại, sao chép đủ thư mục plugin chưa chứng minh mã của nó phù hợp với bản dựng Game, hoặc nội dung của nó đã đi vào bản đóng gói.

Bài này dùng một plugin nội dung tự tạo tên `GalleryFrames` để làm rõ bốn câu hỏi: plugin nằm ở đâu, dự án yêu cầu gì, ai tham chiếu ai và phải kiểm tra ở môi trường nào. Phần C++ giải thích cách đọc các khai báo phụ thuộc, không yêu cầu người học đã biết tự viết một plugin mã nguồn hoàn chỉnh.

Các thao tác giao diện tham chiếu Unreal Engine 5.6. Nếu dùng phiên bản khác, ghi bản thực tế và đối chiếu tài liệu cùng phiên bản; không ép một mẫu descriptor hoặc đường dẫn cài đặt của máy khác vào dự án. Những kết quả trong bảng thực hành là điều kiện mong muốn và suy luận từ dữ kiện, không phải báo cáo bài này đã chạy Editor, build hay package.

## 1. Bối cảnh và điều kiện chuẩn bị

Chuẩn bị một dự án thử riêng, ví dụ `PluginAudit`, không phải dự án đang dùng để giao khách. Chọn một bản UE đã cài và ghi phiên bản đầy đủ trong Help → About Unreal Editor. Phần thực hành chính dùng dự án Blueprint cùng plugin chỉ chứa nội dung, không cần mua plugin ngoài hay sửa engine. Nhánh đọc C++ ở mục 5 là bài phân tích khai báo riêng; không dán nó vào dự án Blueprint rồi coi đó là plugin đã triển khai.

Trước mỗi lượt thay đổi plugin, lưu công việc và ghi đang mở bản sao nào. Không tắt hàng loạt plugin mặc định, không xóa thư mục engine và không tải plugin không rõ nguồn chỉ để làm bài. Nếu thiếu mẫu tạo plugin hoặc quyền ghi, ghi `BLOCKED` cùng lý do; đó là điểm dừng cần giải quyết, không phải lý do để chuyển sang chỉnh một bản engine dùng chung.

## 2. Plugin, module và asset là ba lớp khác nhau

### 2.1. Một plugin không nhất thiết có mã C++

Hãy hình dung plugin là gói có danh tính và điểm mở rộng riêng. Nó có thể cung cấp công cụ Editor, lớp gameplay, tài nguyên, hoặc kết hợp nhiều phần. Module là đơn vị tổ chức mã; một plugin mã nguồn có thể chứa nhiều module. Asset là đối tượng nội dung như Material, Blueprint hay mesh, có package path riêng.

Ví dụ của bài:

| Danh tính | Loại | Trách nhiệm |
|---|---|---|
| `PluginAudit` | Project | Giữ map thử và Actor sử dụng material |
| `GalleryFrames` | Plugin chỉ chứa nội dung | Cung cấp material màu xanh |
| `M_Frame_Blue` | Material trong plugin | Tạo đầu ra nhìn thấy được |
| `L_PluginAudit` | Map trong project | Lưu instance sử dụng material |
| `GalleryRuntime` | Tên module trong nhánh C++ giả định | Minh họa hợp đồng mã có thể chạy trong game |
| `GalleryEditor` | Tên module trong nhánh C++ giả định | Minh họa phần công cụ chỉ thuộc Editor |

Hai module ở cuối **không tồn tại trong plugin nội dung của bài thực hành**. Chúng giúp đọc thiết kế có mã ở mục sau. Không tạo thêm hai module chỉ để làm cho cây thư mục “trông giống plugin chuyên nghiệp”.

Khả năng chứa nội dung của plugin và cấu trúc module được Epic mô tả trong [Plugins](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6). Điểm cần giữ là không suy ngược rằng mọi plugin đều phải có `Source` hay mọi plugin đều phục vụ gameplay.

### 2.2. “Engine” trong tên sản phẩm không nói plugin nằm ở đâu

Có ít nhất ba cách phân loại cần ghi riêng:

| Trục phân loại | Câu hỏi | Ví dụ kết luận |
|---|---|---|
| Nguồn cung cấp | Ai tạo hoặc phân phối? | Nhóm tự viết; Epic cung cấp; nhà cung cấp khác |
| Phạm vi lưu trữ | Descriptor thực tế nằm ở đâu? | Dưới project; dưới bản engine cụ thể |
| Môi trường sử dụng | Chức năng cần ở đâu? | Chỉ lúc biên tập; lúc game chạy; cả hai |

Một plugin bên thứ ba có thể được cài dưới engine. Plugin do nhóm tự làm có thể được đặt dưới project. Đừng viết “third-party = project plugin” hoặc “engine plugin = mọi chức năng đều bắt buộc trong game”.

Đường dẫn tương đối điển hình:

```text
<UE_ROOT>/Engine/Plugins/<group nếu có>/<PluginName>/<PluginName>.uplugin
<PROJECT_ROOT>/Plugins/<group nếu có>/<PluginName>/<PluginName>.uplugin
```

`<UE_ROOT>` là bản engine thực sự khởi chạy dự án, không phải bất kỳ thư mục UE nào nhìn thấy trên máy. Cài hai phiên bản UE không có nghĩa cả hai có cùng tập plugin. Tên thư mục có thể được tổ chức theo nhóm; hãy tìm đúng descriptor, không kết luận chỉ từ một cấp thư mục.

Một manifest bàn giao nên ghi đường dẫn **tương đối theo chủ sở hữu**, còn đường dẫn tuyệt đối của máy dùng để đối chiếu nội bộ. Điều đó giúp người nhận hiểu phần nào đi cùng project mà không phải có ổ đĩa giống máy người tạo.

## 3. Từ được tìm thấy đến thực sự được sử dụng

### 3.1. Không gom bốn trạng thái thành một ô Enabled

Một chuỗi điều tra hữu ích gồm:

1. **Có đầu vào phù hợp:** plugin hoặc artifact cần thiết có trong môi trường.
2. **Được phát hiện:** Unreal nhận ra descriptor ở vị trí tìm kiếm phù hợp.
3. **Được chọn cho project/target:** khai báo bật, các điều kiện nền tảng và cấu hình cho phép.
4. **Được sử dụng thành công:** module hoặc asset đáp ứng nhu cầu trong lượt chạy đang kiểm tra.

Checkbox là một phần của chuỗi, không phải bằng chứng thay cho mọi bước.

Ví dụ: plugin nội dung đã bật nhưng Content Browser đang ẩn Plugin Content. Bạn không nhìn thấy material không có nghĩa plugin đã bị gỡ. Ví dụ khác: plugin mã đã bật, song chỉ có module Editor; sự xuất hiện của menu công cụ không chứng minh game đóng gói có lớp runtime tương ứng.

Quy trình bật/tắt và hiển thị nội dung được hướng dẫn trong [Working with Plugins](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-plugins-in-unreal-engine?application_version=5.6). Trong UE 5.6, bắt đầu từ Edit → Plugins; lưu công việc và khởi động lại khi thay đổi cần restart. Nếu có cảnh báo plugin phụ thuộc, đọc danh sách ảnh hưởng trước khi quyết định.

### 3.2. Bộ câu hỏi trước một thay đổi

Trước khi bật plugin, trả lời:

- Chức năng nào của project cần nó?
- Đây là yêu cầu lúc biên tập hay lúc người chơi chạy game?
- Phiên bản, nền tảng và artifact nào đã được kiểm tra?
- Có plugin hoặc thư viện nào khác mà nó yêu cầu?
- Ai chịu trách nhiệm cung cấp nó cho máy build và máy nhận?
- Có cách quay lại trạng thái trước thay đổi không?

Trước khi tắt plugin, đổi câu hỏi đầu thành: “Điều gì đang sử dụng nó và sẽ được thay thế bằng gì?”. Việc không nhớ mình đã dùng chưa không phải bằng chứng rằng an toàn để tắt.

Không cần trả lời bằng một báo cáo dài. Với ví dụ của bài, câu trả lời ngắn là:

> Map L_PluginAudit dùng trực tiếp M_Frame_Blue từ GalleryFrames. GalleryFrames nằm trong Plugins của project. Thay đổi nào làm mất mount nội dung này đều phải được kiểm tra trên bản sao trước; không lưu map ở trạng thái mất tham chiếu để “cho hết cảnh báo”.

### 3.3. Sơ đồ quyết định khi có thông báo thiếu plugin

```mermaid
flowchart TD
    A["Ghi đúng project, engine và target"] --> B{"Plugin có trong inventory?"}
    B -- "Không" --> C["Xác minh nguồn cung cấp và artifact được phép"]
    C --> D["Bổ sung đúng đầu vào trên bản thử"]
    B -- "Có" --> E["Đọc vị trí descriptor và tên định danh"]
    D --> E
    E --> F{"Enablement và điều kiện target phù hợp?"}
    F -- "Không" --> G["Xác định thay đổi có chủ ý và ảnh hưởng"]
    G --> H["Thử thay đổi nhỏ trên bản sao"]
    F -- "Có" --> I["Đối chiếu module, asset và log liên quan"]
    H --> I
    I --> J{"Đạt hành vi mong muốn?"}
    J -- "Chưa" --> K["Giữ bằng chứng, khoanh lớp lỗi, không ép lưu"]
    J -- "Đạt" --> L["Lưu, mở lại và kiểm tra target cần bàn giao"]
```

Ở nhánh “không có”, bài không mặc định rằng người học có quyền tải hoặc phân phối lại một sản phẩm bên ngoài. Có thể kết thúc ở `BLOCKED: chưa có artifact đúng phiên bản`. Điều đó chính xác hơn việc chép một bản DLL từ máy khác rồi đổi tên để thử cho qua.

## 4. Ba loại khai báo phụ thuộc và câu hỏi chúng trả lời

### 4.1. .uproject: project chọn plugin nào?

Trong một dự án, một mục tham chiếu plugin có thể có dạng sau. Đây là **một đoạn cần đối chiếu trong mảng Plugins**, không phải toàn bộ `PluginAudit.uproject`:

```json
{
  "Name": "GalleryFrames",
  "Enabled": true
}
```

Tên ở đây là định danh của plugin, không phải tên Material, tên module giả định hay nhãn hiển thị tùy ý. Với plugin có nội dung, giữ tên plugin ổn định cũng giúp giữ mount path có ý nghĩa. Thay FriendlyName không đồng nghĩa đổi định danh, và đổi tên thư mục/descriptor một cách thủ công không phải quy trình đổi toàn bộ tham chiếu asset.

Trong bài thực hành, dùng giao diện Plugins để tạo/bật rồi **đọc lại** descriptor project khi Editor đã lưu trạng thái. Nếu project đã có mảng `Plugins`, không tạo thêm khóa cùng tên hoặc thay cả file bằng đoạn JSON trên. Giữ nguyên mọi plugin và field khác.

Không có một dòng `Enabled: true` trong file cũng chưa đủ để suy ra plugin bị tắt: có trạng thái mặc định và điều kiện khác. Với fixture, bài chủ động ghi nhận một tham chiếu bật rõ ràng để giảm điều ngầm định; nếu bản đang dùng biểu diễn khác, ghi chính xác trạng thái quan sát và đối chiếu cơ chế của bản đó, không tự chế một file “chuẩn”.

### 4.2. .uplugin: plugin này là gì, chứa gì, cần plugin nào?

`GalleryFrames.uplugin` mô tả chính `GalleryFrames`. Một descriptor tối giản để **đọc đối chiếu**, không phải lệnh ghi đè bản do Editor sinh, như sau:

```json
{
  "FileVersion": 3,
  "Version": 1,
  "VersionName": "1.0",
  "FriendlyName": "Gallery Frames",
  "Description": "Self-authored material fixture for PluginAudit",
  "Category": "Learning",
  "CanContainContent": true,
  "EnabledByDefault": false
}
```

Mẫu này là plugin chỉ chứa nội dung nên không có mảng `Modules`. Bản do công cụ tạo có thể có thêm tác giả, URL, trạng thái cài đặt hoặc metadata khác. Không xóa các field hợp lệ chỉ vì chúng không xuất hiện trong ví dụ.

`FileVersion` nói về định dạng descriptor; `Version` và `VersionName` mô tả phiên bản plugin. Đừng dùng việc tăng `VersionName` làm bằng chứng mã hay asset đã tương thích với engine mới.

Khi **một plugin** cần **plugin khác**, danh sách tham chiếu plugin thuộc descriptor của plugin tiêu thụ. Ví dụ phân tích sau dùng hai plugin do nhóm tự quản lý, không thêm chúng vào fixture nội dung:

```json
{
  "Plugins": [
    {
      "Name": "GalleryFrames",
      "Enabled": true
    }
  ]
}
```

Đây chỉ là phần trích `Plugins` của một `.uplugin` mang tên `GalleryTools` giả định. Nó nói GalleryTools cần GalleryFrames; nó không nói GalleryFrames cần GalleryTools. Không tạo hai chiều cho “đối xứng”.

### 4.3. .Build.cs: module C++ dùng mã của module nào?

Một module tiêu thụ API của module khác cần quy tắc build phù hợp. Đặt tên plugin vào danh sách module một cách máy móc có thể sai vì một plugin có thể chứa nhiều module với tên khác tên plugin.

Ví dụ nhánh C++:

```text
Plugin GallerySuite
├── GallerySuite.uplugin
└── Source
    ├── GalleryRuntime
    │   ├── GalleryRuntime.Build.cs
    │   ├── Public
    │   └── Private
    └── GalleryEditor
        ├── GalleryEditor.Build.cs
        ├── Public
        └── Private
```

Nếu module project `PluginAudit` chỉ gọi API của `GalleryRuntime` trong file `.cpp`, phần thêm vào constructor `PluginAudit.Build.cs` có thể là:

```csharp
PrivateDependencyModuleNames.Add("GalleryRuntime");
```

Tên ở đây là `GalleryRuntime`, không phải `GallerySuite`. Nếu public header của module project để lộ kiểu của `GalleryRuntime` và bên ngoài cần đọc kiểu đó để sử dụng header, phải xem lại public dependency hoặc thiết kế API để tránh lộ chi tiết không cần thiết. “Private luôn đúng vì build nhanh hơn” không phải quy tắc đủ.

Các file build thực tế vẫn cần những dependency nền tảng mà module đang dùng. Dòng đơn trên là phần bổ sung, không phải một `Build.cs` hoàn chỉnh thay thế mọi nội dung.

Cách tổ chức và khai báo module được giải thích trong [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6); ý nghĩa các danh sách dependency có trong [Module Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-properties-in-unreal-engine?application_version=5.6). Solution IDE không thay cho các quy tắc của Unreal Build Tool.

### 4.4. Bảng chẩn đoán nhanh

| Quan sát | Loại thông tin cần đọc trước | Vì sao |
|---|---|---|
| Project báo cần GalleryFrames nhưng không tìm thấy | Vị trí plugin và tham chiếu trong .uproject | Chưa đến câu hỏi liên kết C++ |
| GalleryTools cần plugin nền | Tham chiếu plugin trong GalleryTools.uplugin | Project tình cờ bật plugin nền không nên che một phụ thuộc của gói dùng lại |
| C++ không nhìn thấy hoặc không liên kết API GalleryRuntime | Module tiêu thụ và Build.cs của nó | Enablement plugin không tự thay cho khai báo dùng mã |
| Material trong plugin không thấy ở Browser | Hiển thị Plugin Content, mount, trạng thái plugin, log | Không nhất thiết là lỗi biên dịch |
| Game target kéo theo UnrealEd | Ranh giới runtime/editor và chuỗi dependency | Cần sửa kiến trúc, không chỉ thêm mọi module vào Game |

Một lỗi có thể cần đọc nhiều hàng. Bảng cho điểm bắt đầu, không biến mỗi triệu chứng thành một nguyên nhân duy nhất.

## 5. Giữ đúng chiều phụ thuộc và ranh giới Runtime/Editor

### 5.1. Project dùng engine, không làm engine phụ thuộc một project cụ thể

Giả sử `GalleryEditor` chỉ đọc một kiểu dữ liệu do `GalleryRuntime` cung cấp. Chiều hợp lý là phần Editor dùng phần Runtime. Không đặt function của gameplay vào `GalleryEditor` rồi bắt Runtime gọi ngược lại chỉ để dùng lại một tiện ích nhỏ.

Tương tự, plugin đặt dưới engine nhằm dùng cho nhiều project không nên bắt buộc biết một lớp chỉ có trong `PluginAudit`. Nếu engine phải chờ project này tồn tại mới build được, phần dùng chung đã bị gắn vào một người dùng cụ thể.

Ba cách sửa thường có ý nghĩa hơn việc ép khai báo vòng:

1. Đưa dữ liệu hoặc hợp đồng thực sự dùng chung vào một lớp/module phù hợp mà cả hai được phép sử dụng.
2. Để project truyền tham số hoặc triển khai giao diện tại điểm tích hợp, thay vì plugin tự tìm class riêng của project.
3. Giữ công cụ chỉ phục vụ một project ở phạm vi project khi chưa có nhu cầu tái sử dụng thật.

Đây là quyết định thiết kế cần kiểm tra lại với hierarchy dependency của UE, không phải lý do để dời một thư mục từ `Project/Plugins` vào `Engine/Plugins`. Thay vị trí trên đĩa không tự tháo các tham chiếu ngược trong mã hoặc nội dung.

### 5.2. Type của module khác vị trí cài plugin

Một đoạn `Modules` có thể trông như sau trong **nhánh C++ giả định**:

```json
{
  "Modules": [
    {
      "Name": "GalleryRuntime",
      "Type": "Runtime",
      "LoadingPhase": "Default"
    },
    {
      "Name": "GalleryEditor",
      "Type": "Editor",
      "LoadingPhase": "Default"
    }
  ]
}
```

Nó không nói hai module đã có mã nguồn hay đã build thành công; đó chỉ là khai báo môi trường tải. `Editor` dành cho môi trường Editor, còn `Runtime` phục vụ các target runtime phù hợp và vẫn chịu các điều kiện build khác. Tham khảo đầy đủ [EHostType::Type](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Projects/EHostType__Type?application_version=5.6) thay vì suy toàn bộ hành vi từ một chữ Type.

`LoadingPhase` cũng không phải nút “sửa mọi lỗi thứ tự”. Nếu class chưa được tìm thấy, kiểm tra tên module, target, dependency, trạng thái tải và log. Đổi tất cả thành tải sớm hơn có thể chỉ làm thay đổi biểu hiện, không xác nhận được nguyên nhân.

### 5.3. Một ví dụ review trước khi đóng gói

Nhóm có ba chức năng:

- Đổi màu khung trưng bày khi người chơi chọn vật phẩm.
- Nút trong Editor để gom Actor theo nhãn.
- Một hàm dữ liệu đơn giản tính giá trị màu, không dùng cửa sổ Editor.

Phương án A đặt cả ba trong module Editor vì “dễ có menu”. Phương án B đặt cả ba trong Runtime rồi kéo theo toàn bộ công cụ Editor. Cả hai làm lẫn nhu cầu.

Phương án có ranh giới rõ hơn:

| Chức năng | Nơi phù hợp trong thiết kế | Điều cần chứng minh |
|---|---|---|
| Đổi màu lúc chơi | Runtime hoặc gameplay project | Game target có thể sử dụng mà không cần Editor |
| Gom Actor bằng nút công cụ | Editor module | Công cụ không trở thành điều kiện chạy game |
| Hàm dữ liệu dùng chung | Module thấp phù hợp, không lệ thuộc UI Editor | Cả hai phía tiêu thụ theo chiều hợp lệ |

Không phải dự án nhỏ nào cũng cần tách nhiều module ngay. Nếu chỉ có một plugin nội dung như fixture, thêm C++ ở đây làm tăng đầu vào mà không tăng giá trị học tập. Tách khi có trách nhiệm cần bảo vệ, không tách chỉ vì có thể.

## 6. Môi trường, artifact và quyền sử dụng là ba điều kiện riêng

### 6.1. “Cùng UE 5” chưa đủ

Với plugin có mã, ghi ít nhất:

- Phiên bản plugin và nguồn cung cấp.
- Bản engine đã kiểm tra, kể cả patch/build khi cần.
- Nền tảng và target: ví dụ Win64 Editor khác Win64 Game.
- Source có sẵn hay chỉ có artifact đã biên dịch.
- Toolchain và SDK cần thiết cho nhánh có build.
- Thư viện hoặc dịch vụ bổ sung được tài liệu của plugin yêu cầu.

Có source không chứng minh chắc chắn rebuild được. Source có thể dùng API khác phiên bản, thư viện thiếu, SDK không phù hợp hoặc có điều kiện hỗ trợ riêng. Có DLL cũng không chứng minh nó dùng được cho mọi bản engine và mọi cấu hình.

Tài liệu [Versioning of Assets and Packages](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine?application_version=5.6) mô tả nhiều lớp versioning, trong đó có Build ID. Khi gặp thông báo không tương thích, giữ thông báo và xác minh artifact đúng; không sửa Build ID, engine version hay descriptor để vượt kiểm tra mà coi như đã có tương thích thực.

### 6.2. Cách cài không phải thuộc tính chung của mọi plugin

Một plugin phân phối qua Launcher có thể được cài cho một phiên bản engine được hỗ trợ. Plugin nội bộ có thể được đóng gói và cung cấp theo quy trình của nhóm. Plugin có source có thể cần compiler, còn plugin chỉ chứa asset có đầu vào khác.

Vì vậy, phiếu bàn giao không nên ghi đơn giản “copy Plugins là chạy”. Nó cần chỉ rõ plugin nào đi cùng project, plugin nào được cung cấp qua engine/environment, và bước xác minh tương ứng. Nếu plugin engine đã có trên máy bạn, người nhận không tự có nó chỉ vì bạn gửi `Content` và `.uproject`.

Bài dùng plugin tự tạo để không phụ thuộc cửa hàng. Với plugin bên ngoài, xác nhận quyền truy cập và điều kiện sử dụng/phân phối từ nguồn có thẩm quyền trước khi chia sẻ artifact. Việc cài được trên máy cá nhân không tự xác nhận quyền phát tán toàn bộ source hoặc binary cho người khác.

### 6.3. Đừng xóa Binaries theo phản xạ

Một plugin nội bộ có source và chuỗi build đầy đủ khác plugin chỉ được cung cấp binary. Trước khi giảm kích thước bản bàn giao, phân loại đầu vào thực:

| Thành phần | Câu hỏi trước khi bỏ khỏi gói |
|---|---|
| .uplugin | Nếu thiếu thì danh tính plugin được phát hiện bằng gì? |
| Content | Có asset trực tiếp hoặc gián tiếp đang dùng không? |
| Source và Build.cs | Đây có phải đầu vào tái tạo mã cần giữ không? |
| Binaries | Có cách tái tạo đúng target không, hay đây là artifact nhà cung cấp bắt buộc? |
| Config | Có cấu hình cần cho tính năng và target không? |
| Resources/tài liệu/giấy phép | Công cụ hoặc điều kiện phân phối có yêu cầu giữ không? |
| Intermediate và dữ liệu sinh | Đã phân loại là có thể tái tạo bằng môi trường được ghi chưa? |

Không dùng bảng này để xóa tự động. Mục tiêu là không biến “thường là đầu ra” thành “luôn bỏ được”. Cấu trúc thư mục và vai trò nguồn/đầu ra nên đối chiếu [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6), cùng cách phân phối cụ thể của plugin.

## 7. Sản phẩm mẫu: material từ plugin, map thuộc project

### 7.1. Đặc tả và giả định

Sản phẩm cần đạt:

- Một project thử `PluginAudit`.
- Một plugin nội dung tự tạo `GalleryFrames` nằm dưới project.
- Một Material `M_Frame_Blue` nằm trong plugin.
- Một map `L_PluginAudit` nằm trong Content của project.
- Hai Cube Actor đặt cạnh nhau, chỉ Actor bên phải dùng material plugin.
- Một phiếu phụ thuộc ghi cả đường dẫn đĩa và package path.
- Một lượt mở lại trên bản sao độc lập với vị trí gốc.

Bài không yêu cầu viết mã plugin, dùng mạng, nhập tài nguyên bên ngoài hoặc chỉnh engine. Dùng Cube cơ bản đi kèm engine làm hình học chung; sự phụ thuộc vào mesh engine này được ghi nhận, không giấu dưới nhãn “project hoàn toàn tự chứa”.

Đặt nhãn Actor:

| Actor | Location (cm) | Rotation | Scale | Material |
|---|---|---|---|---|
| `Cube_Reference` | (-150, 0, 50) | (0, 0, 0) | (1, 1, 1) | Giữ material gốc |
| `Cube_Plugin` | (150, 0, 50) | (0, 0, 0) | (1, 1, 1) | Override bằng M_Frame_Blue |

Giả sử Cube dùng kích thước gốc 100 cm và pivot tâm; kiểm tra asset nguồn trước khi dùng số. Hai tâm cách nhau 300 cm, hai mặt gần nhau cách 200 cm theo X. Bố cục chỉ để xác nhận đúng instance, không phải bài benchmark đồ họa.

### 7.2. Tạo và ghi nhận plugin ở đúng phạm vi

1. Tạo hoặc mở project thử; ghi `PROJECT_ROOT` và phiên bản UE.
2. Lưu map làm việc trước khi tạo plugin.
3. Mở Edit → Plugins, chọn New Plugin.
4. Chọn mẫu **Content Only** nếu có trong bản đang dùng; đặt tên `GalleryFrames`.
5. Xác nhận vị trí tạo dưới `<PROJECT_ROOT>/Plugins/GalleryFrames`. Không chọn vị trí dưới engine.
6. Hoàn tất tạo; đọc trạng thái bật, thông báo và yêu cầu restart.
7. Lưu công việc, restart nếu cần, mở lại đúng project.
8. Kiểm tra descriptor `Plugins/GalleryFrames/GalleryFrames.uplugin` và xác nhận `CanContainContent` là `true`.
9. Ghi tên plugin `GalleryFrames`; không nhầm với FriendlyName có dấu cách.
10. Đọc lại trạng thái project sau khi thay đổi được lưu.

Nếu không có mẫu Content Only, dừng bước tạo và xác minh công cụ/bản UE đang dùng. Không chọn ngẫu nhiên một mẫu toolbar có C++ rồi báo fixture “không cần compiler” đã hoàn tất. Bản bài thực hành được chấp nhận khi plugin thật sự chỉ chứa nội dung; có thể chuẩn bị nó bằng quy trình tương đương đã được nhóm xác nhận, nhưng phải ghi rõ thay thế, không coi là đã đi cùng đường mẫu.

### 7.3. Tạo material tự chứa trong plugin

Trong Content Browser hoặc Content Drawer:

1. Mở Settings/View Options tương ứng và bật hiển thị Plugin Content.
2. Tìm nội dung của `GalleryFrames`; xác nhận root không phải `/Game`.
3. Tạo folder `Materials`.
4. Tạo Material `M_Frame_Blue` trong folder này.
5. Mở Material, đặt Shading Model là Unlit để giảm ảnh hưởng ánh sáng trong phép so.
6. Tạo Constant3Vector, đặt màu mẫu `(0.02, 0.15, 0.8)`, nối vào Emissive Color.
7. Apply và Save; chờ quá trình liên quan hoàn tất trước khi chụp bằng chứng.
8. Dùng Copy Reference hoặc thông tin asset để xác nhận package path thực tế.

Đường dẫn đích của package là:

```text
/GalleryFrames/Materials/M_Frame_Blue
```

Tham chiếu đối tượng thường thể hiện thêm tên object:

```text
/GalleryFrames/Materials/M_Frame_Blue.M_Frame_Blue
```

Giao diện Copy Reference có thể kèm tên loại ở đầu. Đừng bỏ mất phần mount khi chép bảng kiểm. `/Game/Materials/M_Frame_Blue` là asset khác dù thumbnail và tên ngắn giống nhau.

Màu nhập là dữ liệu tham chiếu, không cam kết mọi màn hình hay cấu hình hiển thị cho đúng cùng giá trị pixel. Điều cần xác nhận là đúng asset, đúng graph, đúng assignment và có khác biệt quan sát được giữa hai Actor.

### 7.4. Dựng map tiêu thụ material

1. Trong Content project, tạo folder `PluginAudit/Maps`.
2. Tạo map thử riêng và lưu thành `/Game/PluginAudit/Maps/L_PluginAudit`.
3. Thêm hai Cube, xác nhận cùng một mesh gốc và đặt Transform theo bảng.
4. Đặt nhãn đúng `Cube_Reference` và `Cube_Plugin`.
5. Chọn riêng `Cube_Plugin`; xác nhận tên ở Outliner và Details.
6. Trên mesh Component của instance, gán `M_Frame_Blue` vào material slot tương ứng.
7. Không mở mesh Engine gốc rồi sửa material mặc định của nó.
8. Chọn lại `Cube_Reference` để xác nhận nó chưa bị sửa theo.
9. Lưu map và material, xử lý lỗi ghi nếu có.
10. Đóng map, mở lại đúng map và xác nhận assignment.

Kết quả đích:

| Mục | Giá trị cần đọc lại |
|---|---|
| Map | /Game/PluginAudit/Maps/L_PluginAudit |
| Mesh hai Actor | Cùng mesh nguồn đã ghi ở phiếu |
| Material override Cube_Plugin | /GalleryFrames/Materials/M_Frame_Blue.M_Frame_Blue |
| Cube_Reference | Material vẫn đúng mốc ban đầu |
| Vị trí | Đúng hai tâm X = -150 và 150; không bị chồng lên nhau |
| Trạng thái lưu | Không còn thay đổi chưa lưu của phần cần bàn giao; không báo lỗi lưu |

Có material màu xanh trong Browser chưa đủ. Cần đi từ Actor đang sử dụng về đúng asset plugin, sau đó mở lại map để xác minh dữ liệu đã lưu.

### 7.5. Xác nhận chiều tham chiếu

Từ `L_PluginAudit` hoặc từ material, mở Reference Viewer phù hợp và ghi root, độ sâu, filter hiện tại. Mục tiêu là xác nhận map tiêu thụ material, không phải material tự biết map nào đang mở.

Với fixture đơn giản, điều cần chứng minh về dữ liệu là:

```text
Project map L_PluginAudit
    -> material override trên Cube_Plugin
    -> /GalleryFrames/Materials/M_Frame_Blue

Hai Cube
    -> cùng mesh nguồn thuộc Engine
```

Nếu graph có node trung gian hoặc cách biểu diễn khác theo phiên bản, ghi đường đi thực tế thay vì sửa asset để ảnh giống hình tưởng tượng. Details của đúng Actor và đường dẫn material là một bằng chứng bổ sung quan trọng.

[Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6) mô tả hướng tham chiếu và các giới hạn hiển thị. Graph trống khi filter đang che loại cần xem không chứng minh không có dependency; graph có một quan hệ asset cũng không thay thế danh sách module C++.

### 7.6. Phiếu đầu vào và đầu ra đã xác định

Một bảng inventory cho sản phẩm này:

| Thành phần | Chủ sở hữu | Cách được cung cấp | Vai trò trong phép thử |
|---|---|---|---|
| PluginAudit.uproject | Project | Đi cùng project | Khai báo project và tham chiếu plugin |
| Config của fixture | Project | Đi cùng bản sao, đã kiểm tra dữ liệu riêng tư | Thiết lập map/target cần kiểm tra |
| L_PluginAudit.umap | Project Content | Đi cùng project | Giữ hai instance và override |
| GalleryFrames.uplugin | Project plugin | Đi cùng project | Nhận diện plugin nội dung |
| M_Frame_Blue.uasset | Plugin Content | Đi cùng plugin | Material được map sử dụng |
| Cube engine | Bản UE đã chọn | Do môi trường engine cung cấp | Hình học chung của hai Actor |
| Cache phát sinh | Môi trường thử | Sinh từ đầu vào | Không phải chứng cứ đã mang đủ source |
| Log và ảnh thực tế | Lượt thử | Lưu riêng theo lượt | Bằng chứng, không phải định nghĩa dependency |

Cây dữ liệu chính cần nhận diện:

```text
PluginAudit/
├── PluginAudit.uproject
├── Config/
├── Content/
│   └── PluginAudit/
│       └── Maps/
│           └── L_PluginAudit.umap
└── Plugins/
    └── GalleryFrames/
        ├── GalleryFrames.uplugin
        └── Content/
            └── Materials/
                └── M_Frame_Blue.uasset
```

Cây lược bỏ dữ liệu phụ để dễ đọc, **không phải danh sách xóa hoặc danh sách tối thiểu cho mọi project**. Bản thực tế có thể có Resources, config, bản lưu, file nguồn khác hoặc dữ liệu liên quan cần bảo toàn.

Ba quyết định thiết kế:

1. **Plugin nội dung đặt dưới project:** đầu vào do nhóm tạo đi cùng project, giảm phụ thuộc ngầm vào một bản cài engine đã được cá nhân hóa.
2. **Hai Actor cùng mesh, chỉ một override:** giữ đối chứng để nhận ra đang sửa instance hay đã sửa nhầm nguồn dùng chung.
3. **Material không có texture ngoài và dùng Unlit:** giảm số dependency mới và biến ánh sáng; việc truy vết plugin tập trung vào một asset đầu ra rõ ràng.

Không suy rằng mọi plugin nên đặt dưới project. Một plugin được tổ chức cung cấp qua engine chung vẫn có thể phù hợp; nó cần được ghi thành điều kiện môi trường và có cách cung cấp nhất quán.

## 8. Thử trên bản sao và phân biệt kiểm tra Editor với Game

### 8.1. Tạo baseline trước khi gây biến thiên

Lưu và đóng Editor trước khi sao chép. Giữ bản nguồn không đổi, tạo một bản sao đầy đủ do mình sở hữu sang một folder khác, ví dụ `PluginAudit_Check`. Giữ nguyên tên file project bên trong nếu chưa có lý do đổi tên project; tên folder bao ngoài không bắt buộc là tên plugin hoặc module.

Đối chiếu bản sao có plugin nội dung, descriptor, map và cấu hình liên quan. Không chỉ copy `Content`. Không xóa Binaries/Saved của dự án thật để “tạo máy sạch”.

Mở file `.uproject` **trong bản sao**, kiểm tra đường dẫn cửa sổ hoặc log để chắc không quay về bản nguồn qua mục Recent. Việc mở thành công bản nguồn lần nữa không chứng minh bản sao có đủ dữ liệu.

Nếu chỉ dùng cùng một máy và cùng engine, phép thử xác nhận được tính độc lập với đường dẫn project nguồn trong phạm vi đã kiểm tra. Nó chưa chứng minh một máy mới không có plugin engine, SDK hoặc thư viện bổ sung cũng sẽ đạt.

### 8.2. Ma trận lượt thử

Các lượt dưới đây độc lập từ cùng baseline. Không cộng dồn lỗi của lượt trước vào lượt sau.

| Lượt | Thay đổi duy nhất | Quan sát cần ghi | Kết luận được phép |
|---|---|---|---|
| A | Mở bản sao baseline | Đúng đường dẫn project, plugin bật, map và material còn đúng | Đầu vào fixture đủ cho lượt mở Editor này |
| B | Chỉ ẩn Plugin Content trong Browser | Plugin vẫn bật; Actor vẫn dùng material đã lưu | Tùy chọn hiển thị khác trạng thái phụ thuộc |
| C | Khôi phục baseline rồi thử tắt GalleryFrames trên bản sao dùng bỏ | Cảnh báo, danh sách ảnh hưởng và log thực tế; không lưu map mất tham chiếu | Có thể nhận diện hậu quả hoặc bị chặn có lý do |
| D | Từ baseline đầy đủ, tạo bản Development cho target được hỗ trợ | Log build/cook/stage/package, mở đúng map, assignment ngoài Editor | Chỉ target/build thực sự chạy đạt mới được báo đạt |

Ở lượt C, đừng hứa UI luôn báo cùng một chuỗi. Nếu công cụ cảnh báo và yêu cầu quyết định ảnh hưởng không rõ, hủy tại đó và ghi bằng chứng. Nếu đã tắt rồi restart và có lỗi tải/mất material, không lưu map để làm cảnh báo biến mất; đóng bản thử, giữ log và quay về baseline. Nếu không chắc cách khôi phục descriptor, bỏ bản sao thử và tạo lại từ nguồn đã lưu, không chạm bản nguồn.

Mục đích của lượt C là chứng minh “có artifact nhưng không sẵn sàng cho project” khác “asset bị Browser ẩn”. Nó không phải hướng dẫn phá project thật.

### 8.3. Bản đóng gói là một hợp đồng khác

Trước lượt D:

- Ghi hệ điều hành, nền tảng đích và cấu hình Development đã chọn.
- Kiểm tra map khởi động là `L_PluginAudit`; cấu hình danh sách map/cooking phù hợp nếu quy trình đang dùng yêu cầu.
- Chọn thư mục đầu ra riêng, không ghi đè project hay baseline.
- Đảm bảo môi trường có thành phần build/SDK cần thiết; nếu thiếu, ghi `BLOCKED`.
- Đọc lỗi theo giai đoạn thay vì chỉ nhìn thông báo cuối.
- Chạy executable/bản ứng dụng đã đóng gói, không nhấn PIE rồi báo là packaged run.

Trong project Blueprint này không có module C++ plugin tự viết, nhưng điều đó không miễn các điều kiện của target. Không đưa thêm plugin mã vào giữa lượt D mà không tạo baseline mới.

[Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6) tách build, cook, stage và package. Với bài này, nhìn thấy material trong Editor chỉ là tiền kiểm; đầu ra packaged thực sự mới trả lời material có được đưa vào và dùng đúng trong bản cần bàn giao hay không.

### 8.4. Ghi kết quả, không tự điền PASS

Mẫu phiếu ban đầu:

```json
{
  "case": "PluginAudit-GalleryFrames-01",
  "project_copy": "PluginAudit_Check",
  "plugin_name": "GalleryFrames",
  "plugin_scope": "Project",
  "plugin_kind": "ContentOnly",
  "required_material": "/GalleryFrames/Materials/M_Frame_Blue.M_Frame_Blue",
  "required_map": "/Game/PluginAudit/Maps/L_PluginAudit",
  "expected": {
    "plugin_descriptor_relative": "Plugins/GalleryFrames/GalleryFrames.uplugin",
    "plugin_has_cpp_modules": false,
    "consumer_actor": "Cube_Plugin",
    "consumer_location_cm": [150, 0, 50],
    "reference_actor": "Cube_Reference",
    "reference_location_cm": [-150, 0, 50],
    "reference_material_rule": "unchanged from baseline"
  },
  "engine_version": null,
  "target_and_configuration": null,
  "missing_observations": ["engine_version", "target_and_configuration"],
  "editor_reopen": "NOT RUN",
  "browser_visibility_test": "NOT RUN",
  "disable_on_disposable_copy": "NOT RUN",
  "packaged_run": "NOT RUN"
}
```

`null` và `missing_observations` cho biết chưa có thông tin thực về môi trường; chúng không phải một phiên bản engine hoặc target hợp lệ. Điền dữ liệu quan sát trước khi dùng phiếu làm bằng chứng. Giữ `NOT RUN` nếu chưa chạy; nếu Editor đạt nhưng SDK chặn đóng gói, ghi riêng `editor_reopen=PASS` và `packaged_run=BLOCKED` cùng lỗi. Không đặt toàn bộ case PASS để che nhánh chưa kiểm tra.

Điều kiện hoàn tất thực hành Editor là: mở lại đúng bản sao, plugin ở phạm vi đã ghi, material đúng path vẫn được một Actor sử dụng, Actor đối chứng không đổi và có phiếu kết quả. Hoàn tất lượt Editor không đồng nghĩa plugin đã đủ điều kiện cho mọi bản phát hành.

### 8.5. Bảng nghiệm thu và điểm dừng của sản phẩm

Bảng dưới là **hợp đồng kết quả mong muốn**, không phải các lần chạy đã đạt. Dùng nó để điền bằng chứng cho phiếu ở mục 8.4; không sao chép ô mong muốn sang ô quan sát.

| Mã | Given — đầu vào | When — thao tác kiểm tra | Then — điều kiện chấp nhận |
|---|---|---|---|
| GF-01 | Bản sao baseline có descriptor, map và material đúng inventory | Mở đúng `.uproject` của bản sao rồi mở lại map đã lưu | Đường dẫn bản sao được xác nhận; Cube_Plugin còn trỏ tới material trong mount GalleryFrames; Cube_Reference giữ mốc ban đầu |
| GF-02 | GF-01 đã được kiểm tra, plugin vẫn bật | Chỉ ẩn Plugin Content, không đổi assignment hoặc descriptor | Material có thể không xuất hiện trong danh sách đang ẩn nhưng assignment trên Actor không bị gỡ; kết luận chỉ về hiển thị Browser |
| GF-03 | Bản sao dùng bỏ riêng của baseline, công việc cần giữ đã được lưu trước lượt thử | Đề nghị tắt GalleryFrames và đọc cảnh báo, hoặc quan sát sau restart khi thực sự quyết định thử | Ghi đúng nhánh: hủy tại cảnh báo, bị chặn, hoặc mất đầu vào sau tắt; không lưu map lỗi. Bỏ bản thử và mở một bản sao baseline mới để kiểm lại GF-01 |
| GF-04 | Baseline đầy đủ, target và cấu hình đã ghi, môi trường build đáp ứng yêu cầu | Tạo bản đóng gói rồi chạy đúng artifact, mở đúng map | Có bằng chứng runtime cho material và đối chứng trên đúng target. Chỉ package xong hoặc chỉ chạy PIE thì packaged run vẫn chưa được xác minh |

**Nhánh không đủ điều kiện:** Nếu mẫu tạo plugin, artifact hoặc SDK thiếu, dừng ở bước tương ứng và ghi `BLOCKED` kèm dữ liệu thiếu. Nếu không chứng minh được mình đang mở bản sao hoặc assignment sau mở lại khác mốc, ghi `FAIL`, giữ log và phục hồi một bản thử mới từ baseline; không sửa engine chung hoặc lưu đè bản nguồn để đạt bảng. GF-03 không được coi là đạt khi chỉ làm thông báo im đi. Cần ghi đường quay lại baseline, còn quyền chia sẻ plugin ngoài nhóm phải được xác minh riêng trước mọi bàn giao.

## 9. Quản lý thay đổi plugin trong một nhóm

### 9.1. Đề nghị thay đổi nhỏ và có người chịu trách nhiệm

Một đề nghị thêm plugin nên chứa:

- Vấn đề cần giải quyết và phương án không dùng plugin.
- Tính năng chính xác được dùng; module hoặc asset liên quan.
- Phiên bản/nguồn artifact đã lựa chọn và người giữ đầu vào.
- Phạm vi thay đổi project/config/mã/nội dung.
- Target cần kiểm tra và tiêu chí quay lại baseline.
- Trạng thái xác minh quyền sử dụng/chia sẻ khi có sản phẩm ngoài nhóm.

Ví dụ ngắn:

> Dùng GalleryFrames để chia sẻ material khung giữa hai prototype. Bản 1.0 là nội dung tự tạo, đặt dưới project. Map tiêu thụ đúng M_Frame_Blue. Chưa có module mã. Thử mở lại bản sao và chạy bản Development trên target hiện tại; nếu mất material hoặc không xác định được đầu vào thì giữ baseline trước thay đổi.

Bản đề nghị không cần biến thành thủ tục hành chính. Giá trị của nó là máy nhận và máy build không phải đoán xem một plugin đã được cài bí mật ở đâu.

### 9.2. Nâng phiên bản không chỉ là thay folder

Khi có plugin mới:

1. Giữ bản cũ cùng baseline đang hoạt động.
2. Đọc thay đổi và yêu cầu tương thích của nguồn cung cấp.
3. Thử trên một nhánh/bản sao rõ ràng.
4. Đối chiếu descriptor, cấu hình, mã và tài nguyên sử dụng.
5. Kiểm tra lại đúng target từng được chấp nhận.
6. Ghi khác biệt và các giới hạn chưa xác minh.
7. Chỉ thay baseline khi tiêu chí đã đạt và có đường quay lại.

Không trộn engine mới, plugin mới, SDK mới và refactor gameplay vào cùng một phép so rồi kết luận “do plugin”. Nếu buộc phải thay nhiều đầu vào, ghi chúng và thu hẹp kết luận: đó là một gói môi trường mới cần xác nhận, chưa phải phép đo riêng tác động của plugin.

### 9.3. Engine plugin dùng chung cần inventory môi trường

Một nhóm có thể dùng bản engine chuẩn với plugin đã cài. Khi đó, phiếu project cần trỏ tới định danh bản môi trường, không chỉ ghi “UE 5.6”.

Ví dụ thông tin cần có:

```text
Environment profile: GalleryDesktop-Dev-02
Engine: phiên bản/build thực đã ghi
External engine plugins: danh sách định danh và phiên bản đã xác minh
Project plugins: GalleryFrames 1.0
Target under test: nền tảng/cấu hình thực tế
Provider/owner: người hoặc hệ thống cung cấp môi trường
Verification: mở lại + build/run nào đã có bằng chứng
```

Đây là schema thông tin của nhóm, không phải file Unreal tự đọc. Chưa có dữ liệu thì ghi chưa có; không bịa Build ID để hoàn thiện biểu mẫu.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Điều cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa và kiểm chứng |
|---|---|---|---|
| Máy mình mở được, máy nhận báo thiếu plugin | Descriptor có nằm dưới engine cá nhân không? | Bản bàn giao thiếu một đầu vào ngoài project | Ghi nguồn cung cấp và version; bổ sung đúng môi trường/artifact được phép rồi thử trên bản sao |
| GalleryFrames có trong Plugins nhưng không thấy material | Plugin bật chưa, mount đúng không, Browser có ẩn Plugin Content không? | Tạo thêm bản asset khác hoặc chép sai thư mục | Đọc trạng thái và path; chỉ đổi hiển thị trước, đối chiếu Actor đang dùng |
| Đổi FriendlyName rồi tưởng đã đổi định danh | Tên descriptor và Name trong tham chiếu | Báo cáo dùng hai tên cho cùng một plugin hoặc tìm sai | Ghi riêng ID và tên hiển thị, không đổi mount/path để làm nhãn đẹp |
| Chỉ thêm plugin vào .uproject mà C++ vẫn lỗi | Module API thực tế và Build.cs của module tiêu thụ | Include/link vẫn không hợp lệ | Thêm dependency đúng module ở đúng phạm vi, build lại target cần dùng |
| Đặt tên GallerySuite vào dependency nhưng module tên GalleryRuntime | Tên module trong Source/descriptor | UBT tìm sai module | Đối chiếu danh tính; không suy module name từ tên plugin |
| Editor chạy nhưng Game kéo theo UnrealEd | Chuỗi phụ thuộc Runtime/Editor | Build hoặc vận hành target Game không phù hợp | Tách công cụ Editor khỏi gameplay, kiểm tra Game target chứ không chỉ Editor target |
| Engine plugin gọi class riêng của PluginAudit | Dependency đi ngược chiều | Mất khả năng dùng chung/build không có project đó | Đưa hợp đồng phù hợp xuống lớp dùng chung hoặc để project tích hợp từ bên ngoài |
| Tắt plugin rồi lưu map đang mất tham chiếu | Có đầu vào chưa tải được | Trạng thái mất reference có thể được ghi thành dữ liệu mới | Không tiếp tục lưu, giữ log và khôi phục baseline trên bản thử |
| Bỏ toàn bộ Binaries vì “đều sinh được” | Có source và chuỗi build thực sự không? | Mất artifact không thể tái tạo ngay | Phân loại theo từng plugin, lấy artifact phù hợp từ nguồn hợp lệ; không ép xóa |
| Sửa VersionName/Build ID để vượt lỗi | Lỗi tương thích thuộc lớp nào? | Metadata trông phù hợp nhưng mã/asset vẫn sai | Dừng và dùng bản hỗ trợ thật, không dùng metadata giả thay cho kiểm tra |
| Copy project nhưng mở lại Recent của bản gốc | Đường dẫn .uproject thực tế | PASS giả cho bản sao chưa được thử | Mở file ở folder thử, ghi path từ cửa sổ/log và chụp bằng chứng |
| Package “thành công” nhưng chưa chạy | Đúng executable/map/target đã mở chưa? | Không biết nội dung có dùng được ngoài Editor | Chạy artifact đúng đầu ra và ghi quan sát; chưa chạy thì giữ NOT RUN |

Một lượt sửa tốt chỉ thay một giả thuyết đã chọn. Sau sửa, kiểm tra lại cả hành vi cần đạt và đối chứng không được đổi; đừng coi việc một thông báo biến mất là kết thúc điều tra.

## 11. Bài thực hành

### Bài 1. Phân loại đầu vào trước khi bàn giao

Một project `MuseumWalk` có:

- `MuseumWalk/Plugins/RoomColors/RoomColors.uplugin` cùng Content của plugin.
- Một plugin `CaptureHelper` nằm dưới bản engine đã cài của máy A.
- Map project tham chiếu material `/RoomColors/Materials/M_Wall`.
- Một công cụ CaptureHelper chỉ dùng để chụp thumbnail khi biên tập.
- Không có kết quả mở trên máy B và chưa có bản Game được chạy.

Hãy viết bốn hàng inventory cho project, RoomColors, CaptureHelper và engine. Với mỗi hàng ghi chủ sở hữu, cách cung cấp và bằng chứng còn thiếu. Giải thích vì sao không được kết luận “chỉ copy Content là đủ” hoặc “CaptureHelper chắc chắn phải chạy trong game”.

### Bài 2. Đọc ba khai báo khác nhau

Cho dữ kiện độc lập:

- Plugin `ColorKit` chứa module `ColorRuntime` và `ColorEditor`.
- Project `MuseumWalk` cần dùng ColorKit.
- File `MuseumWalk/Source/MuseumWalk/Private/RoomActor.cpp` gọi API của ColorRuntime.
- Không public header nào của MuseumWalk để lộ kiểu của ColorRuntime.
- ColorEditor có công cụ Editor dùng kiểu dữ liệu của ColorRuntime.

Chỉ ra:

1. Tên plugin ở danh sách tham chiếu project.
2. Tên module thêm vào dependency của MuseumWalk và vì sao Private phù hợp với dữ kiện.
3. Chiều phụ thuộc giữa ColorEditor và ColorRuntime.
4. Một dependency sai khiến Game target bị kéo sang phần Editor.

Không cần viết toàn bộ plugin; nộp bảng khai báo và giải thích, không dán mã triển khai chưa có vào một project thật.

### Bài 3. Sửa kết luận từ một phép thử không đủ

Người kiểm tra ghi:

> Đã bật RoomColors, ẩn Plugin Content, không còn thấy material trong Browser. Do đó plugin đã ngừng được dùng. Có thể xóa nó.

Hãy nêu ba phép kiểm không phá dữ liệu để sửa kết luận. Mỗi phép kiểm cần đầu vào, quan sát cần ghi và giới hạn của kết quả. Không được tắt/xóa plugin hay lưu một map mất reference để thực hiện bài.

### Bài 4. Lập kế hoạch cho binary-only plugin

Nhóm nhận plugin `FrameCodec` chỉ có artifact đã biên dịch cho một bản engine và một target được nhà cung cấp ghi rõ. Không có source. Máy thử dùng một bản engine khác và báo module không tương thích.

Hãy chọn hành động tiếp theo và giải thích vì sao hai cách “xóa Binaries để UE tự build” và “sửa metadata cho trùng” không giải quyết được thiếu đầu vào. Nêu dữ liệu cần gửi người phụ trách môi trường; không yêu cầu chia sẻ artifact ngoài quyền đã có.

### Bài 5. Đọc kết quả riêng từng target

Phiếu thử độc lập có:

| Kiểm tra | Kết quả có bằng chứng |
|---|---|
| Mở lại bản sao project | PASS |
| Actor dùng đúng material plugin trong Editor | PASS |
| Bản Win64 Development tạo xong | PASS |
| Chạy executable Win64 Development | NOT RUN |
| Android build | BLOCKED vì thiếu SDK phù hợp |
| Android packaged run | NOT RUN |

Viết kết luận hai hoặc ba câu đúng mức. Chọn một bước kiểm tra tiếp theo có giá trị nhất cho Win64. Không biến Android BLOCKED thành lỗi plugin khi chưa có bằng chứng.

## 12. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.** Project đi cùng descriptor/config/content cần thiết; RoomColors là project plugin phải đi cùng phần đầu vào của chính nó. CaptureHelper được cung cấp bởi môi trường engine hiện tại, cần ghi ID/version và xác định nó là yêu cầu biên tập nào. Engine là điều kiện môi trường với phiên bản/build thực. Thiếu mở trên B và thiếu Game run là các giới hạn phải ghi riêng. Map dùng material ở mount RoomColors nên chỉ copy Content project làm mất đầu vào đó. Việc công cụ được dùng khi biên tập chưa chứng minh runtime phải tải nó; cần đọc module/target và chuỗi dependency.

**Bài 2.** Project tham chiếu plugin `ColorKit`. Module MuseumWalk thêm `ColorRuntime` vào `PrivateDependencyModuleNames` theo dữ kiện chỉ dùng trong `.cpp`; không đổi thành tên plugin. ColorEditor có thể tiêu thụ ColorRuntime trong phạm vi hợp lệ, còn Runtime không cần phụ thuộc ColorEditor. Một sai lầm là cho module Game tiêu thụ API ColorEditor hoặc để ColorRuntime kéo `UnrealEd` vào đường build Game chỉ vì một tiện ích công cụ. Nếu public API đổi để lộ kiểu phụ thuộc, phải đánh giá lại lựa chọn Private; đáp án không biến Private thành quy tắc tuyệt đối.

**Bài 3.** Thứ nhất đọc trạng thái plugin trong Plugins, ghi phiên bản/ID: nó cho biết lựa chọn enablement chứ không chứng minh mọi asset đang tải. Thứ hai chọn Actor đang dùng, Browse từ material slot và ghi đầy đủ path: nó nối instance với asset, không phải kết luận toàn project chỉ có một nơi sử dụng. Thứ ba mở Reference Viewer với root/filter/depth được ghi và đối chiếu tham chiếu map: nó cho bằng chứng quan hệ trong phạm vi hiển thị, không bao phủ mọi tham chiếu động hoặc target. Ẩn Browser chỉ là thay cách xem; không có phép nào ở đây cấp quyền xóa.

**Bài 4.** Giữ nguyên artifact đã nhận và log; xác nhận bản plugin, engine/build, nền tảng, target/config, nguồn cung cấp và quyền truy cập. Dùng môi trường được hỗ trợ hoặc đề nghị người cung cấp bản phù hợp. Không có source thì không có cơ sở kỳ vọng UE tự tạo lại binary từ thư mục trống. Metadata không thay đổi ABI, API hay mã đã biên dịch. Khi chưa có đầu vào đúng, ghi BLOCKED và không lưu project ở trạng thái mất lớp để làm thông báo im đi.

**Bài 5.** Editor trên bản sao và bước tạo Win64 Development đã có bằng chứng đạt; Win64 runtime chưa được xác minh vì executable chưa chạy. Android chưa đánh giá được do môi trường SDK bị chặn, chưa có dữ kiện quy lỗi cho plugin. Bước tiếp theo cho Win64 là chạy đúng artifact đã tạo, mở đúng map rồi đối chiếu material và log; không chạy PIE thay cho executable.

</details>

## 13. Câu hỏi tự kiểm tra

1. Plugin nằm dưới Engine/Plugins có tự đi cùng khi chỉ gửi thư mục project không?
2. `Enabled=true` có thay cho dependency C++ trong Build.cs của module tiêu thụ không?
3. Plugin ColorKit có bắt buộc chứa một module tên ColorKit không?
4. Một map tham chiếu material trong plugin có nghĩa material tham chiếu ngược map không?
5. Có thể kết luận plugin không dùng nữa chỉ từ Browser đang ẩn Plugin Content không?
6. Tại sao mở Editor đạt chưa đủ để xác nhận Game target?
7. Có source có bảo đảm plugin build được trên mọi bản engine không?
8. Vì sao cần ghi đúng đường dẫn project khi thử một bản sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–8</summary>

1. **Không.** Vị trí đó thuộc bản môi trường engine, không phải phần project được sao chép. Phải ghi cách cung cấp môi trường hoặc artifact được phép.
2. **Không.** Lựa chọn plugin và việc module dùng API của module khác là hai khai báo khác lớp. Cần đúng dependency theo cách dùng mã.
3. **Không.** Plugin có thể chứa nhiều module với tên riêng, hoặc là plugin nội dung không có module C++. Đọc descriptor và Source thực tế.
4. **Không.** Tham chiếu có chiều từ bên tiêu thụ sang bên được dùng; không tự tạo cạnh ngược.
5. **Không.** Tùy chọn hiển thị không tháo assignment đã lưu. Đọc Actor, asset path và quan hệ trong phạm vi kiểm tra.
6. **Vì đầu vào và ranh giới khác.** Editor có công cụ/module mà Game target không nên cần, còn nội dung phải được đưa vào bản đúng target và chạy thật.
7. **Không.** API, toolchain, thư viện ngoài và điều kiện nền tảng vẫn có thể khác. Build thành công cần đúng toàn bộ chuỗi đầu vào.
8. **Để tránh xác nhận nhầm.** Recent hoặc shortcut có thể mở bản nguồn; nếu không ghi đường dẫn, kết quả không chứng minh bản sao vừa bàn giao.

</details>

## 14. Checklist nghiệm thu thay đổi plugin

- [ ] Ghi đúng project path và engine version/build của lượt kiểm tra.
- [ ] Phân biệt ID plugin, FriendlyName, tên module và asset path.
- [ ] Xác nhận descriptor nằm dưới project hay dưới engine thực sự dùng.
- [ ] Nêu được tính năng nào cần plugin và ở môi trường Editor/Game nào.
- [ ] Đối chiếu tham chiếu plugin ở descriptor phù hợp, không thay toàn bộ file bằng một đoạn mẫu.
- [ ] Với C++, kiểm tra dependency đúng module và phạm vi Public/Private theo API thực tế.
- [ ] Kiểm tra chiều phụ thuộc, không để engine dùng lớp riêng của project hoặc runtime kéo công cụ Editor.
- [ ] Phân loại source/binary/content/config và cách cung cấp từng đầu vào, không xóa theo tên folder.
- [ ] Giữ bản nguồn và baseline; chỉ thử disable hoặc nâng version trên bản sao rõ ràng.
- [ ] Xác nhận Actor dùng đúng asset path, giữ đối chứng không đổi và mở lại dữ liệu đã lưu.
- [ ] Ghi riêng Editor reopen, build/package và packaged run, không tự nâng NOT RUN thành PASS.
- [ ] Ghi nhánh bị chặn, giới hạn quyền cung cấp artifact và bước có thể tiếp tục một cách an toàn.

## 15. Tổng kết

Quản lý plugin tốt không chỉ là bật ít checkbox hơn. Bạn cần biết đầu vào thuộc project hay môi trường engine, khai báo ở lớp nào và bằng chứng nào xác nhận target đang cần. Một bản bàn giao có giới hạn được ghi rõ đáng tin hơn một project “mở được trên máy tôi” nhưng không tái hiện được ở nơi khác.

## Tài liệu tham khảo

Nguồn Epic chính thức được dùng để đối chiếu; chọn cùng phiên bản UE thực tế khi mở tài liệu:

- [Plugins — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6): cấu trúc, descriptor, search path và hierarchy của plugin.
- [Working with Plugins — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-plugins-in-unreal-engine?application_version=5.6): giao diện bật/tắt, hiển thị nội dung và cách cung cấp plugin.
- [Unreal Engine Modules — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): module, quy tắc build và phạm vi dependency.
- [Module Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-properties-in-unreal-engine?application_version=5.6): ý nghĩa thuộc tính của ModuleRules.
- [EHostType::Type — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Projects/EHostType__Type?application_version=5.6): môi trường được phép tải từng loại module.
- [Directory Structure — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6): nguồn và đầu ra thuộc engine/project.
- [Versioning of Assets and Packages — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine?application_version=5.6): các lớp versioning và Build ID.
- [Reference Viewer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): hướng quan hệ và giới hạn của graph nội dung.
- [Packaging Unreal Engine Projects — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): các giai đoạn build/cook/stage/package và kiểm tra bản cần bàn giao.
