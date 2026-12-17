# Thiết lập IDE, compiler và cấu hình build cho dự án C++

> **Trọng tâm bài học:** thiết lập một đường đi có thể kiểm chứng từ đúng Engine, compiler/SDK và bộ ba **target – platform – configuration** đến mã C++ chạy trong Editor. **Nguyên tắc cốt lõi:** mở được Editor hoặc thấy build thành công chưa đủ; chỉ kết luận theo bằng chứng của đúng dự án thử, đúng lần build và phiên Play mới, đồng thời giữ dự án sản phẩm ngoài phạm vi thay đổi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của IDE, compiler/linker, SDK, UnrealBuildTool và UnrealHeaderTool bằng cách gán từng lỗi mẫu cho đúng lớp xử lý.
2. Lập một phiếu đối chiếu Engine–IDE–MSVC–SDK từ tài liệu đúng phiên bản, tách giá trị yêu cầu khỏi công cụ thực tế được chọn.
3. Ghi đủ target, platform và configuration của một lần build; giải thích vì sao baseline dùng `BuildGalleryEditor / Win64 / Development` thay vì target Game.
4. Dựng Actor thử không phụ thuộc asset và thu hai bằng chứng revision 1 → 2 từ hai phiên Play mới sau vòng sửa mã → build → mở Editor.
5. Chẩn đoán một ca lỗi có chủ đích trên fixture, ghi nguyên nhân cụ thể đầu tiên, sửa đúng một biến rồi chứng minh khôi phục bằng build/runtime mới.
6. Hoàn thành hồ sơ bàn giao với kết quả build, runtime và debugger riêng biệt; gắn `NOT_RUN` hoặc `BLOCKED` cho dữ kiện chưa được kiểm chứng thay vì suy đoán.

Bài học dùng **Unreal Engine 5.6 bản cài sẵn trên Windows 64-bit** làm mốc có phiên bản, không mặc định đây là bản mới nhất. Dự án mẫu tên `BuildGallery`, chỉ dùng C++ cùng module Engine có sẵn. Không áp dụng nguyên bảng phiên bản này cho Engine khác, Linux, macOS, Android hoặc một nhánh Engine tự sửa.

Đây là hướng dẫn thực hành và bộ dữ liệu mẫu, **không phải biên bản đã cài đặt hay đã build trên máy bạn**. Các kết quả kỳ vọng phải được thay bằng kết quả thực tế khi người học tự thực hiện. Không sửa dự án đang phát triển để thử lỗi môi trường.

## 1. Đầu ra cần có trước khi nói “môi trường C++ hoạt động”

Giả sử nhóm đang chuẩn bị một trò chơi tham quan triển lãm. Trước khi thêm tương tác hay hiệu ứng, lập trình viên cần chứng minh máy có thể biên dịch module gameplay và chạy đúng phiên bản mã trong Editor. Một màn chơi trống với Actor ghi log đáp ứng việc này tốt hơn việc lấy ngay dự án lớn nhiều plugin làm phép thử.

Đầu ra của bài là một **hồ sơ build nhỏ** gồm:

- Dự án thử `BuildGallery` tách khỏi sản phẩm thật.
- Một Actor `ABuildStampActor` được đặt đúng một lần trong một level thử.
- Bản ghi Engine, toolchain/SDK thực tế được UBT chọn, cùng target/platform/configuration.
- Bằng chứng hai lượt thử độc lập hiển thị `Revision=1`, rồi `Revision=2` sau khi sửa mã và build lại.
- Một ca lỗi có chủ đích trên bản thử, phần lỗi đầu tiên, thay đổi khắc phục và kết quả thử lại.

Ba phát biểu sau có mức bằng chứng khác nhau:

| Phát biểu | Bằng chứng tối thiểu | Chưa chứng minh được gì? |
|---|---|---|
| “Editor mở được” | Mở đúng dự án, đúng Engine | Chưa biết C++ toolchain có dùng được hay không |
| “Target đã build được” | Build Output đúng target và báo thành công | Chưa biết phiên Editor hiện tại đang nạp mã vừa build |
| “Mã sửa vừa chạy” | Lần Play mới có dấu revision mới từ Actor thử | Chưa chứng minh đóng gói hoặc chạy trên máy người chơi |

Giữ phạm vi này hẹp giúp khi gặp lỗi có ít giả thuyết hơn. Không cần mesh, texture, asset tải ngoài, Online Subsystem, Niagara hay plugin bên thứ ba cho phép thử đầu tiên.

## 2. Năm lớp công cụ thường bị gọi chung là “Visual Studio”

### 2.1 IDE không đồng nghĩa với compiler

**IDE** là nơi soạn thảo, tìm kiếm, điều hướng, đọc chẩn đoán và điều khiển debugger. **Compiler** dịch mã C++ thành mã đối tượng; **linker** ghép đầu ra cùng thư viện thành binary. **Windows SDK** cung cấp thành phần phát triển cho nền tảng Windows. Một IDE được cài không tự chứng minh tất cả các thành phần đó đã có.

Microsoft mô tả C++ build tools gồm compiler, linker và công cụ liên quan; Developer Command Prompt thiết lập môi trường dùng chúng. Vì vậy, không tìm thấy `cl` trong một cửa sổ shell thông thường chưa đủ để kết luận máy thiếu compiler. Ngược lại, chạy được `cl` ở một Developer Prompt cũng chưa chứng minh UBT chọn đúng bộ công cụ cho dự án. [Microsoft: sử dụng bộ công cụ C++ từ dòng lệnh](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line/)

### 2.2 Unreal có lớp điều phối riêng

**UnrealBuildTool (UBT)** điều phối việc build theo quy tắc dự án/module; IDE là một cách khởi phát quy trình đó. File solution hỗ trợ làm việc trong IDE, không phải toàn bộ định nghĩa build của Unreal. [Epic: UnrealBuildTool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6)

Với mã có reflection của Unreal, **UnrealHeaderTool (UHT)** phân tích metadata trong header và sinh mã cần thiết trước bước compiler C++. Trong vòng làm việc thông thường, UBT gọi UHT, không yêu cầu người học tự chạy UHT bằng tay. [Epic: UnrealHeaderTool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6)

```mermaid
flowchart TD
    A["Chốt phiên bản Engine"] --> B["Đối chiếu IDE, toolchain và SDK"]
    B --> C["Tạo dự án thử riêng"]
    C --> D["Chọn Editor, Win64, Development"]
    D --> E["Đóng Editor của dự án thử"]
    E --> F["Khởi phát build từ IDE"]
    F --> G["UBT đọc quy tắc target và module"]
    G --> H["UHT xử lý reflection khi cần"]
    H --> I["Compiler biên dịch C++"]
    I --> J["Linker tạo binary"]
    J --> K{"Build thành công?"}
    K -- Không --> L["Đọc nguyên nhân sớm nhất trong output"]
    L --> M["Sửa một giả thuyết rồi thử lại"]
    M --> E
    K -- Có --> N["Mở đúng project bằng đúng Engine"]
    N --> O["Play và đối chiếu revision"]
    O --> P["Lưu bằng chứng hoặc chẩn đoán mã cũ"]
```

Sơ đồ là mô hình chẩn đoán, không có nghĩa mọi lần incremental build đều chạy lại tất cả các bước. Một lần không thay đổi nguồn có thể hợp lệ dù không có file C++ nào được biên dịch lại.

### 2.3 Quy tắc nhớ ngắn

- IDE trả lời: **tôi đang làm việc ở đâu?**
- Toolchain và SDK trả lời: **mã được dịch, liên kết cho nền tảng nào, bằng công cụ nào?**
- Target/configuration trả lời: **tôi yêu cầu tạo biến thể binary nào?**
- Log khi Play trả lời: **phiên mã nào đã thực sự chạy trong ca thử?**

Đổi IDE không nhất thiết đổi compiler; đổi compiler không nhất thiết đổi target; chọn đúng target không cứu được lỗi mã C++.

## 3. Chốt phiên bản trước, kiểm tra lựa chọn thực tế sau

### 3.1 Mốc tương thích cho bài thử UE 5.6

Bảng dưới rút từ trang thiết lập Visual Studio cho **UE 5.6 binary**. “Khuyến nghị” không đồng nghĩa “mọi thành phần mới hơn đều chắc chắn phù hợp”.

| Thành phần | Mốc tối thiểu | Khuyến nghị của trang UE 5.6 |
|---|---|---|
| Visual Studio 2022 | 17.8 | 17.14 |
| Visual Studio 2019 | Không hỗ trợ cho mốc này | Không chọn |
| MSVC | 14.38.33130 | 14.38.33130 |
| Windows SDK | 10.0.19041.0 | 10.0.22621.0 trở lên |
| .NET | 8.0 | 8.0 |

[Epic: ma trận Visual Studio và phần mềm cho UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine?application_version=5.6)

Phiên bản ứng dụng Visual Studio và phiên bản MSVC là **hai dãy số khác nhau**. Một bản IDE có thể đi cùng nhiều toolset. Không suy từ số IDE sang compiler; ghi công cụ/SDK mà UBT thực sự chọn từ output. Nếu bảng tài liệu và máy thực tế không khớp, dừng để xác minh, không tự gỡ toàn bộ bộ công cụ đang phục vụ dự án khác.

### 3.2 Vì sao không lấy trang extension làm ma trận Engine?

Microsoft nêu mức nền cho **Visual Studio Tools for Unreal Engine** từ VS 17.7, nhưng đó là điều kiện của tính năng tích hợp, không thay thế điều kiện cho phiên bản Engine cụ thể. Extension có thể thêm xem log, hỗ trợ macro và thao tác Unreal; nó không thay compiler/SDK. Các tính năng Blueprint debugger hoặc test adapter có điều kiện plugin riêng, không phải điều kiện bắt buộc để Actor C++ tối thiểu của bài ghi log. [Microsoft: cài Visual Studio Tools for Unreal Engine](https://learn.microsoft.com/en-us/visualstudio/gamedev/unreal/get-started/vs-tools-unreal-install)

Quy tắc chọn nguồn:

1. Xác định **Engine thực tế** trước.
2. Đọc hướng dẫn setup tương ứng phiên bản đó.
3. Đọc tài liệu tính năng IDE đang định dùng như một lớp điều kiện bổ sung.
4. So sánh với output build, không chỉ với danh sách phần mềm đã cài.

Nếu đang có UE khác, hãy lập lại bảng cho phiên bản đó. Bài này không khuyên đổi Engine của một sản phẩm đang chạy chỉ để trùng bản thử.

## 4. Kiểm kê an toàn thay vì cài lại theo cảm tính

### 4.1 Bản ghi kiểm kê trước thay đổi

Trước khi cài thêm hay cập nhật gì, ghi vào phiếu thực hành:

```text
PROJECT: BuildGallery
PURPOSE: kiểm tra C++ Editor trên dự án thử
ENGINE_VERSION_ACTUAL: chưa kiểm tra
ENGINE_INSTALL_ROOT_ACTUAL: chưa kiểm tra
IDE_VERSION_ACTUAL: chưa kiểm tra
CPP_TOOLSET_INSTALLED: chưa kiểm tra
WINDOWS_SDK_INSTALLED: chưa kiểm tra
TOOLCHAIN_SELECTED_BY_UBT: chưa có bằng chứng
SDK_SELECTED_BY_UBT: chưa có bằng chứng
EXISTING_PRODUCT_CHANGED: không
BUILD_EXECUTED: chưa
```

Không điền giá trị “actual” bằng giá trị mong muốn trong tài liệu. Cài có một thành phần và lần build sử dụng thành phần đó là hai sự kiện khác nhau.

### 4.2 Kế hoạch kiểm tra Visual Studio Installer

Nếu người học quyết định chuẩn bị môi trường thực hành, mở danh sách thành phần hiện có để đối chiếu trước. Hướng tích hợp của Microsoft dùng workload **Game development with C++**; xem thêm các mục công cụ Unreal tùy nhu cầu. Đối với bài này, trọng tâm là compiler C++, SDK đúng bảng đã chốt và khả năng khởi phát build. Không lấy việc đã tick một extension tùy chọn làm bằng chứng compiler sẵn sàng. [Microsoft: workload và thành phần tích hợp Unreal](https://learn.microsoft.com/en-us/visualstudio/gamedev/unreal/get-started/vs-tools-unreal-install)

Trình tự ra quyết định an toàn:

- Chỉ xem: thành phần nào đã có, thành phần nào thiếu so với mốc mục 3?
- Lập thay đổi tối thiểu cần thêm; không bỏ tick hàng loạt thành phần của dự án khác.
- Kiểm tra dung lượng trống và thời gian cần thiết trước khi tự xác nhận cài đặt.
- Sau thay đổi, mở lại công cụ cần thiết và chạy lại **đúng ca thử**, không kết luận chỉ từ thông báo installer.

Không có thao tác cài đặt nào được thực hiện bởi tài liệu này. Nếu máy do tổ chức quản lý, tuân theo cách cấp quyền/phân phối phần mềm của tổ chức, không tìm cách vượt hạn chế.

### 4.3 Runtime prerequisites không thay cho môi trường phát triển

Prerequisites giúp chạy Engine khác với bộ công cụ để biên dịch dự án. Epic mô tả Launcher xử lý các prerequisites cần thiết; một số cách lấy Engine khác cần chạy bộ cài tương ứng, được cung cấp trong `Engine/Extras/Redist/en-us`. Đừng suy rằng Editor mở được nhờ runtime thì compiler đã có. [Epic: yêu cầu phần cứng và phần mềm UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6)

Không chỉnh PATH hệ thống, chép DLL vào thư mục Windows hoặc tải một file compiler rời từ nguồn không rõ để “chữa nhanh” phép thử.

## 5. Đọc bộ ba target – platform – configuration

### 5.1 Mỗi trục trả lời một câu hỏi

| Trục | Câu hỏi | Giá trị của ca thử đầu |
|---|---|---|
| Target | Build ứng dụng/biến thể nào? | `BuildGalleryEditor` |
| Platform | Đầu ra dành cho nền tảng nào? | `Win64` |
| Configuration | Chính sách build nào? | `Development` |

Tên hiện trên IDE có thể ghép configuration và loại target thành **Development Editor**. Khi mô tả kết quả cho đồng đội, ghi đủ cả ba trục thay vì chỉ nói “đã build Development”.

Tài liệu Epic phân biệt target **Editor** để dùng mã trong Unreal Editor với target **Game** cho game độc lập, thường cần content đã cook khi chạy. **DebugGame** ưu tiên việc debug mã game, còn **Development** có tối ưu hóa; **Shipping** không phải lựa chọn để kiểm tra vòng sửa mã trong Editor. Các tổ hợp khả dụng còn phụ thuộc dạng dự án và target được định nghĩa, không phải tên nào cũng tồn tại. [Epic: tham chiếu build configurations UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine?application_version=5.6)

### 5.2 Ví dụ đọc một yêu cầu build

```text
Target        = BuildGalleryEditor
Platform      = Win64
Configuration = Development
Project       = D:\UEPractice\BuildGallery\BuildGallery.uproject
```

Đây là yêu cầu mẫu, chưa phải bằng chứng thực thi. Đường dẫn `D:\UEPractice` chỉ là gợi ý cho thư mục thực hành mới; ổ đĩa có thể khác trên máy bạn. Đường dẫn nguồn có khoảng trắng phải được công cụ/command line trích dẫn đúng, không cần đổi tên thư mục đang dùng của sản phẩm để tránh mọi dấu cách.

Ba kết luận sai thường gặp:

- “Máy là Windows nên build nào cũng là Win64.” Không được bỏ qua platform trong cấu hình thực tế.
- “Build target Game thành công thì Editor chắc chắn đã dùng mã đó.” Kết quả của một target không tự chứng minh target khác.
- “Chọn Shipping sẽ giúp lỗi lúc phát triển biến mất.” Đổi cấu hình có thể chỉ che mất triệu chứng, không giải quyết nguyên nhân.

### 5.3 Không tự chế target chưa tồn tại

Bài này không tạo Client/Server target, không build dedicated server và không yêu cầu Engine source. Nếu không thấy một configuration phụ trong dự án cài sẵn, xác minh khả năng hỗ trợ thay vì tự thêm tên vào dropdown hoặc sửa Target.cs theo một đoạn mạng không cùng phiên bản.

Giữ baseline `Editor / Win64 / Development` đến khi có bằng chứng ổn định. Mỗi lần đổi thêm một trục phải được xem là một ca thử mới.

## 6. Chọn một đường mở dự án, hiểu cái nào là nguồn thật

### 6.1 Đường học chính: solution được sinh cho IDE

Bài thực hành dùng cách mở solution Visual Studio được tạo từ dự án C++. File `.uproject`, nguồn trong `Source` và các quy tắc build mới là dữ liệu dự án cần quản lý; `.sln` không thay thế chúng.

UBT dựa vào quy tắc như `.Build.cs` của module và `.Target.cs` của target để tổ chức build. Không thêm một thư viện bằng cách chỉ sửa một thiết lập C++ thông thường của solution rồi mặc định mọi lần build Unreal sẽ nhận nó. [Epic: biên dịch dự án game C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6)

Trong bài mở đầu, **không cần sửa** `.Build.cs` hay `.Target.cs` nếu dùng template chuẩn và mã thử ở dưới. Đọc tên file để hiểu vai trò, không tùy tiện thay cấu hình chưa cần đến.

### 6.2 Đường thay thế: mở `.uproject` trực tiếp

Visual Studio có hỗ trợ làm việc trực tiếp với `.uproject` từ phiên bản 17.12 trở lên theo điều kiện trang Microsoft. Nếu chọn cách này, hãy kiểm tra target thực tế trong giao diện tích hợp, không giả định nhãn dropdown giống hoàn toàn đường `.sln`. Đừng áp các bước vá UBT dành cho phiên bản Unreal cũ vào Engine của bài chỉ vì cùng xuất hiện trên một trang hướng dẫn. [Microsoft: mở dự án Unreal trực tiếp trong Visual Studio](https://learn.microsoft.com/en-us/visualstudio/gamedev/unreal/get-started/vs-tools-unreal-uproject)

Chọn **một đường** cho lượt đầu để hồ sơ dễ tái hiện. Hai cửa sổ IDE mở hai bản sao dự án khác nhau là nguồn nhầm lẫn rất khó nhìn chỉ bằng tên tab.

### 6.3 Khi IDE chưa cập nhật danh sách file

Trước khi sinh lại project files, xác minh file nguồn đã được lưu và bạn đang mở đúng bản dự án. Việc cập nhật workspace/solution giúp IDE biết cấu trúc hiện tại; nó không biên dịch mã, không sửa lỗi cú pháp và không thể thay thế SDK bị thiếu.

Không xóa nguồn để khớp với cây hiển thị trong IDE. Nếu cây không hiện asset, kiểm tra bộ lọc của kiểu workspace đang dùng trước khi kết luận asset biến mất.

## 7. Sản phẩm mẫu: fixture BuildGallery nhỏ và có đường lui

### 7.1 Đầu vào và ranh giới

| Thuộc tính | Lựa chọn cho bài thử | Lý do thiết kế |
|---|---|---|
| Thư mục | Thư mục mới, không nằm trong dự án sản phẩm | Có thể thử lỗi mà không phá dữ liệu thật |
| Template | Games → Blank, loại C++ | Tạo sẵn khung module/target |
| Tên dự án | `BuildGallery` | Giữ tên module và API macro nhất quán |
| Content bổ sung | Không yêu cầu Starter Content | Giảm phụ thuộc không liên quan compiler |
| Actor | `BuildStampActor`, kế thừa Actor | Chỉ cần vòng đời BeginPlay và log |
| Level | `L_BuildGallery`, một Actor thử | Dễ giải thích số lần log |
| Chế độ chạy | Một phiên PIE, một người chơi | Tránh nhân bản kết quả do nhiều world/client |

Epic có hướng dẫn tạo dự án C++ từ template và thêm class Actor qua trình tạo class; đây là nền thao tác cho fixture. Tên menu có thể đổi theo bố cục Editor, nên tìm thao tác **New C++ Class** thay vì dựa duy nhất vào vị trí một menu trong ảnh của phiên bản khác. [Epic: C++ Programming Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-cpp-quick-start?application_version=5.6)

### 7.2 Các bước chuẩn bị

1. Ghi lại phiên bản Engine định dùng và vị trí thư mục thực hành mới.
2. Tạo dự án Blank C++ tên `BuildGallery` bằng Engine đó. Không chọn nâng cấp một `.uproject` sản phẩm có sẵn.
3. Giữ project độc lập; nếu dùng Git, tạo mốc sạch phù hợp trước khi thử lỗi. Nếu chưa dùng Git, lưu bản sao hai file mã thử trước khi cố ý sửa lỗi.
4. Dùng trình tạo class của Editor thêm Actor tên `BuildStampActor` vào module `BuildGallery`.
5. Mở đúng hai file được trình tạo chỉ ra. Không tạo thêm cặp class trùng tên ở một thư mục khác.
6. Nếu trình tạo tự kích hoạt compile, lưu kết quả như một sự kiện riêng. Vẫn thực hiện lại baseline có kiểm soát ở mục 9; không coi một cửa sổ bật lên là đủ bằng chứng.

Cấu trúc định hướng:

```text
BuildGallery/
├─ BuildGallery.uproject
├─ Source/
│  ├─ BuildGallery.Target.cs
│  ├─ BuildGalleryEditor.Target.cs
│  └─ BuildGallery/
│     ├─ BuildGallery.Build.cs
│     ├─ BuildStampActor.h
│     └─ BuildStampActor.cpp
└─ Content/
   └─ Maps/
      └─ L_BuildGallery.umap
```

Đây là sơ đồ cho người đọc, không phải lệnh tạo file. Trình tạo có thể tách header/source vào `Public` và `Private`; tiếp tục dùng vị trí thực tế nó tạo, không di chuyển file chỉ để giống sơ đồ. Những file khác của template vẫn được giữ nguyên.

### 7.3 Quy tắc sao lưu tối thiểu

Trước ca lỗi, cần có cách khôi phục **đúng phần mình định sửa**. Không coi “xóa cả project và tạo lại” là quy trình chẩn đoán. Dữ liệu `Source`, `Content`, `Config` và `.uproject` không phải bộ nhớ đệm để xóa thử.

Nếu có dữ liệu quan trọng chưa sao lưu, chưa thực hiện ca gây lỗi. Không áp các bước xóa hàng loạt `Binaries`, `Intermediate`, `Saved` từ một hướng dẫn chung vào dự án sản phẩm để sửa lỗi của fixture.

### 7.4 Hợp đồng đầu ra và tiêu chí nghiệm thu của sản phẩm mẫu

Đầu vào cố định là Engine/toolchain được đối chiếu ở mục 3, dự án mới ở mục 7.2 và mã Actor đầy đủ ở mục 8. Đầu ra không chỉ là hai file C++: đó là dự án thử cùng **hồ sơ bằng chứng gắn từng ca**. Trình tự đầu-cuối là chuẩn bị → baseline BG-01 → đổi một chuỗi cho BG-02 → tạo và khôi phục lỗi BG-03 → bàn giao. Các thao tác chi tiết tương ứng nằm ở mục 9–11; bảng sau quy định thế nào mới được ghi đạt.

| Ca | Given: điều kiện đầu | When: hành động duy nhất cần đánh giá | Then: kết quả kỳ vọng và bằng chứng |
|---|---|---|---|
| BG-01 | Fixture riêng; source revision 1 đã lưu; Editor của fixture đóng; đúng bộ ba build | Build, mở lại đúng project, đặt một Actor trong level đã lưu và chạy PIE mới | Build thành công cho đúng Editor target; log phiên mới có `BGProbe Revision=1` và tên instance. Giữ output build, định danh project/Engine và trích log cùng ca |
| BG-02 | BG-01 đạt; giữ nguyên môi trường, target và level | Đóng Editor, chỉ đổi literal revision 1 → 2, build rồi mở lại và Play mới | Build thành công và log mới là revision 2. Bản diff chỉ có thay đổi dự kiến; log revision 1 không đáp ứng ca này |
| BG-03-broken | BG-02 đạt; có bản nguồn tốt để phục hồi; chỉ dùng fixture | Đóng Editor, bỏ một dấu chấm phẩy như mục 11.3 rồi build cùng bộ ba | Build thất bại ở lớp compiler liên quan thay đổi cú pháp; giữ chẩn đoán cụ thể và summary. Không yêu cầu hay ghi runtime pass cho nguồn đang cố ý hỏng |
| BG-03-restored | Đã ghi ca lỗi đúng lớp, biết chính xác thay đổi cần hoàn tác | Khôi phục đúng dấu chấm phẩy, lưu, build rồi mở lại và Play | Build thành công, phiên mới vẫn revision 2; giữ diff phục hồi và bằng chứng mới, không dùng lại output BG-02 |
| Lặp không đổi mã | BG-03-restored đạt; không sửa nguồn hoặc môi trường | Build và mở lại fixture theo cùng đường đã chọn | Build thành công hoặc up-to-date phù hợp, runtime vẫn revision 2; không bắt buộc Rebuild toàn Engine |

**Phân tích thiết kế gắn với tiêu chí:** (1) fixture tách biệt giới hạn thiệt hại của ca lỗi, vì vậy không dùng project sản phẩm để thay thế đầu vào; (2) một Actor trong một PIE world giúp quy log về một đường thực thi, nên nhiều dòng log phải được giải thích trước khi nghiệm thu; (3) chỉ đổi literal revision cô lập vòng compile–load, giúp loại khả năng đang nhìn binary cũ; (4) cặp lỗi–khôi phục chứng minh không chỉ nhận ra fail mà còn quay về trạng thái tốt bằng bằng chứng mới. Các lựa chọn này phục vụ câu hỏi về môi trường C++, không đánh giá chất lượng gameplay hay tốc độ build.

**Nhánh ngoại lệ:** nếu thiếu SDK/toolchain trước bước compiler, ghi BG-03 là `BLOCKED`, không ghi đạt chỉ vì build có màu đỏ; khôi phục source tốt và xử lý kiểm kê theo mục 11.4. Nếu build pass nhưng revision không khớp, ghi phần runtime là `FAIL`, dừng nghiệm thu tổng thể và kiểm tra theo mục 10.3. Không đổi Engine, xóa dữ liệu hay bật thêm cơ chế build để ép bảng sang xanh.

## 8. Mã thử đầy đủ: Actor tự báo revision

Actor dưới đây không cần mesh để kiểm tra build. Một scene component làm root giúp đặt Actor trong level; log trong `BeginPlay` là dấu quan sát chính. Các nội dung code là ví dụ riêng của bài, không phải đầu ra đã được biên dịch trong phiên làm việc này.

### 8.1 Header `BuildStampActor.h`

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BuildStampActor.generated.h"

UCLASS()
class BUILDGALLERY_API ABuildStampActor : public AActor
{
    GENERATED_BODY()

public:
    ABuildStampActor();

protected:
    virtual void BeginPlay() override;
};
```

Giữ `BuildStampActor.generated.h` là include cuối trong header này. Đó là file sinh theo cơ chế Unreal, không phải header để tự viết tay. `BUILDGALLERY_API` khớp module của fixture; nếu đặt tên dự án khác, dùng macro do trình tạo class của dự án đó sinh, không chép mù macro này.

### 8.2 Source `BuildStampActor.cpp`

```cpp
#include "BuildStampActor.h"

#include "Components/SceneComponent.h"
#include "Logging/LogMacros.h"

DEFINE_LOG_CATEGORY_STATIC(LogBuildGalleryProbe, Log, All);

ABuildStampActor::ABuildStampActor()
{
    PrimaryActorTick.bCanEverTick = false;

    USceneComponent* SceneRoot =
        CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void ABuildStampActor::BeginPlay()
{
    Super::BeginPlay();

    UE_LOG(
        LogBuildGalleryProbe,
        Display,
        TEXT("BGProbe Revision=1 Actor=%s"),
        *GetName());
}
```

### 8.3 Vì sao ví dụ cố tình đơn giản?

- Không bật Tick: một log đầu phiên đủ trả lời câu hỏi mã mới có chạy không, không cần in mỗi frame.
- Không truy cập asset: tránh nhầm lỗi đường dẫn asset với lỗi compiler.
- Không tự spawn Actor: người học biết chính xác Actor nào nằm trong level.
- Có tiền tố `BGProbe`: dễ lọc giữa nhiều thông báo khác của Editor.
- Có revision trong chuỗi: phân biệt sửa mã chưa được dùng với việc đang xem một kết quả cũ.
- Có tên instance: nếu log xuất hiện hai lần, có thêm dữ kiện để kiểm tra hai Actor hay hai world.

Chuỗi log không chứng minh toàn bộ chương trình đúng; nó chỉ chứng minh một điểm mã đã chạy trong ca được kiểm soát. Không mở rộng kết luận vượt quá phép thử.

### 8.4 Giữ thay đổi lần đầu đủ nhỏ

Sau khi lưu hai file, đừng đồng thời thêm plugin, đổi chuẩn C++, sửa build rules và cập nhật Engine. Nếu có lỗi, hãy so lại tên class, tên header, dấu chấm phẩy, cặp ngoặc và macro module trước. Một bản diff nhỏ giúp liên hệ nguyên nhân với thay đổi.

## 9. Baseline: build Editor khi Editor đã đóng

### 9.1 Chốt điều kiện đầu

1. Lưu mã và lưu nội dung đang mở.
2. Đóng Unreal Editor đang mở **dự án thử**. Không cần đóng dự án của người khác hay tác vụ không liên quan.
3. Kiểm tra IDE đang mở `BuildGallery` ở đúng thư mục, không phải một bản sao có cùng tên.
4. Với đường solution, chọn `Development Editor`, platform `Win64`, và build project game tương ứng.
5. Đối chiếu yêu cầu với `BuildGalleryEditor / Win64 / Development` trước khi bắt đầu.

Bài chọn đóng Editor để có một baseline biên dịch–mở lại rõ ràng, không nhằm đánh giá Live Coding hay Hot Reload. Không bấm Compile trong Editor, Live Coding và Build trong IDE cùng lúc rồi coi chúng là một lượt duy nhất.

### 9.2 Đọc output thay vì chỉ đếm lỗi đỏ

Khởi phát **Build** cho target cần thử; chưa cần Rebuild toàn bộ solution hay Engine. Theo dõi Build Output để ghi:

- Project và Engine đang được dùng.
- Target, platform và configuration thực tế.
- Compiler/toolchain và Windows SDK được chọn nếu output có nêu.
- Khối lỗi đầu tiên có nguyên nhân cụ thể, nếu có.
- Kết luận cuối của chính lần build vừa khởi phát.

Không sao chép banner minh họa trong tài liệu làm log thật. Nếu output chưa cho thấy phiên bản công cụ cần xác minh, ghi **chưa xác định** và dùng chẩn đoán của UBT/IDE theo đúng bản đang dùng để tìm tiếp; không đoán.

Ví dụ **phiếu đọc output**, không phải log thực thi:

```text
RUN_ID: BG-01
REQUESTED: BuildGalleryEditor / Win64 / Development
PROJECT_PATH_FROM_OUTPUT: <điền đường dẫn quan sát được>
ENGINE_FROM_OUTPUT: <điền bản quan sát được>
TOOLCHAIN_FROM_OUTPUT: <điền nguyên văn dòng liên quan>
SDK_FROM_OUTPUT: <điền nguyên văn dòng liên quan>
FIRST_CAUSAL_ERROR: <nếu có; nếu không, ghi none observed>
BUILD_RESULT: NOT_RUN
```

Nếu build thất bại, chưa chuyển sang bước “mở Editor xem thử”. Một binary cũ vẫn có thể mở được, làm mờ kết quả của lần build lỗi.

### 9.3 Build xong chưa đồng nghĩa đã test gameplay

Khi output đúng yêu cầu và kết thúc thành công, ghi nhận **build pass** cho ca đó. Đây mới là một phần bằng chứng. Tiếp tục bước runtime ở mục 10 để kiểm tra Editor nạp được module và Actor chạy đúng revision.

Nếu output báo up-to-date ở lần không thay đổi mã, đó có thể là hành vi incremental bình thường. Không phải mọi lần thành công đều cần hàng trăm dòng compile. Nhưng ở lượt đổi chuỗi revision, vẫn cần kiểm tra log runtime, không chỉ dựa vào số file được build.

## 10. Chứng minh mã vừa sửa đã chạy

### 10.1 Lượt BG-01: revision đầu

1. Mở lại đúng `.uproject` bằng đúng Engine của baseline.
2. Tạo/lưu level thử `L_BuildGallery`; có thể dùng level trống, không cần nội dung trang trí.
3. Tìm class `BuildStampActor` và đặt **một** instance vào level. Không cần chuyển thành Blueprint cho phép thử này.
4. Lưu level. Kiểm tra World Outliner không có instance thử thứ hai.
5. Mở Output Log, lọc theo `BGProbe`, làm sạch phần hiển thị cũ nếu cần.
6. Chạy Play In Editor với một người chơi, không dùng nhiều client/server trong ca đầu.
7. Tìm thông báo có `BGProbe Revision=1` và tên instance. Dừng Play sau khi quan sát.

Dòng minh họa kỳ vọng có dạng:

```text
LogBuildGalleryProbe: Display: BGProbe Revision=1 Actor=<tên instance thực tế>
```

Tiền tố thời gian, định dạng tên instance hoặc phần bao quanh log có thể khác. Chỉ dùng những phần bài tự định nghĩa như `BGProbe Revision=1` làm khóa đối chiếu. Đây không phải cam kết mọi dòng log trên mọi máy giống hệt nhau.

Nếu không thấy thông báo, kiểm tra level đang Play, Actor đã đặt, chế độ một người chơi và bộ lọc log trước. Không thêm một vòng Tick in log liên tục để che việc chưa biết Actor nào đang chạy.

### 10.2 Lượt BG-02: chỉ đổi revision

1. Lưu level, dừng Play rồi đóng Editor của dự án thử.
2. Trong source đã lưu ở đúng dự án, đổi duy nhất `Revision=1` thành `Revision=2`.
3. Giữ nguyên target/platform/configuration.
4. Build lại từ IDE; đọc kết quả của lần này, không dùng kết quả BG-01.
5. Mở lại dự án, vào `L_BuildGallery` và chạy một phiên Play mới.
6. Làm rõ bộ lọc/log của phiên hiện tại. Ghi nhận revision xuất hiện và tên instance.

Kỳ vọng của BG-02 là `BGProbe Revision=2`. Nếu vẫn thấy revision cũ, phép thử **chưa đạt** dù IDE có một thông báo thành công ở đâu đó.

### 10.3 Khi revision vẫn cũ

Kiểm tra lần lượt, mỗi lần chỉ đổi một điều:

1. File đang sửa đã lưu chưa? Đường dẫn tuyệt đối của nó có thuộc project vừa mở không?
2. Lần build mới có thật sự thành công không, hay chỉ đang xem output của lần trước?
3. Target được build có phải Editor của đúng project không?
4. Editor vừa mở có đúng Engine và `.uproject` không?
5. Log đang đọc có thuộc phiên Play mới không? Có filter nào ẩn thông báo mới?
6. Có nhiều instance hoặc nhiều world do cấu hình Play thay đổi không?

Không kết luận “cache hỏng” trước khi loại các nhầm lẫn có thể quan sát trực tiếp. Không sửa chuỗi log ở hàng loạt chỗ để dò bằng cảm tính.

### 10.4 Lặp lại không đổi mã

Đóng Editor, giữ nguyên source và build lại một lần. Ghi nhận kết quả; nếu up-to-date thì lưu đúng như vậy. Mở lại, Play và kiểm tra vẫn là revision hiện hành. Ca này kiểm tra khả năng lặp lại với cùng đầu vào, không phải cuộc thi “clean build nhanh nhất”.

## 11. Gặp lỗi: tìm điểm hỏng đầu tiên và giữ bằng chứng

### 11.1 Thứ tự chẩn đoán theo lớp

| Lớp đang hỏng | Dấu hiệu cần tìm trong output | Hành động đầu tiên | Không làm vội |
|---|---|---|---|
| Chọn công cụ | Không tìm thấy compiler/SDK, không có bộ công cụ phù hợp | Đối chiếu bản cài và lựa chọn thực tế với mốc đã chốt | Sửa mã gameplay ngẫu nhiên |
| Quy tắc build | Lỗi đọc/biên dịch build rules, target không tồn tại | Kiểm tra đúng project và target, diff file rules nếu vừa sửa | Tự thêm nhiều target không hiểu |
| UHT | Lỗi metadata/header trước bước compiler | Đọc file và vị trí đầu tiên UHT nêu | Viết tay `.generated.h` |
| Compiler | Lỗi cú pháp/kiểu ở file nguồn | Sửa lỗi sớm nhất gắn với thay đổi nhỏ vừa làm | Sửa đồng thời mọi lỗi kéo theo |
| Linker | Không giải quyết được symbol hoặc không tạo được output | Đọc tên symbol/file và thay đổi liên quan | Cài lại IDE ngay |
| Nạp module | Build pass nhưng mở project báo lỗi module | Kiểm tra Engine/project/binary tương ứng, giữ thông báo mở project | Chấp nhận chuyển Engine tùy tiện |
| Runtime | Editor vào được nhưng log sai/không có | Kiểm tra level, instance, phiên Play, revision | Xem build pass là runtime pass |

Đây là bảng phân loại giả thuyết, không phải mỗi dấu hiệu chỉ có một nguyên nhân. Nếu không đủ bằng chứng để chọn nhánh, ghi rõ điều chưa biết.

### 11.2 “Lỗi đầu tiên” là nguyên nhân cụ thể, không phải dòng cuối đỏ nhất

Thông báo cuối kiểu công cụ build trả mã lỗi thường chỉ nói quy trình thất bại. Cuộn lên khối output của target bị lỗi để tìm chẩn đoán cụ thể: thiếu SDK, lỗi UHT hay vị trí compiler nêu. Với build song song, thứ tự các dòng có thể xen kẽ; tìm cụm lỗi gốc liên quan, không máy móc lấy dòng đầu tiên có chữ `error` ở một cửa sổ cũ.

Nếu IDE gạch đỏ nhưng Build Output thành công, tách vấn đề phân tích mã của IDE khỏi lỗi build thực. Nếu build thất bại, cũng không bỏ qua nó vì editor vẫn mở được từ binary cũ.

Phiếu lỗi hữu ích:

```text
CASE: BG-03
LAST_KNOWN_GOOD: BG-02, revision hiện hành
ONE_CHANGE: <mô tả chính xác phần sửa>
EXPECTED_LAYER: compiler
ACTUAL_FIRST_CAUSAL_DIAGNOSTIC: <trích dòng lỗi ngắn, file, vị trí>
FINAL_BUILD_SUMMARY: <kết luận của cùng lần chạy>
HYPOTHESIS: <một giả thuyết>
MINIMAL_FIX: <một thay đổi>
RETRY_RESULT: NOT_RUN
RUNTIME_AFTER_RETRY: NOT_RUN
```

Nếu chia sẻ phiếu, thay phần tên tài khoản trong đường dẫn bằng ký hiệu thống nhất khi không cần thiết cho việc tái hiện. Đừng gửi log chứa token, địa chỉ nội bộ hoặc thông tin dự án thật chỉ để chứng minh bài thử.

### 11.3 Ca lỗi có chủ đích, chỉ trên fixture

Ca BG-03 dùng để học cách đọc lỗi, không để đánh giá độ bền của dự án sản phẩm:

1. Xác nhận có bản tốt của hai file thử hoặc một mốc Git sạch.
2. Đóng Editor, lưu trạng thái tốt hiện tại.
3. Chỉ bỏ dấu `;` sau lời gọi `UE_LOG` trong `BeginPlay` của `BuildStampActor.cpp`.
4. Build cùng target như baseline và đọc chẩn đoán. Kỳ vọng có lỗi compile, nhưng câu chữ/mã lỗi cụ thể do compiler thực tế quyết định.
5. Ghi lỗi cụ thể đầu tiên cùng summary cuối. Không sửa thêm header hay build rules.
6. Khôi phục dấu `;`, lưu, build lại cùng điều kiện.
7. Sau build pass, mở lại Editor, chạy phiên Play mới và kiểm tra revision hiện hành.

Không coi việc cố ý làm lỗi và thấy lỗi là hoàn tất bài. Khả năng **khôi phục về trạng thái tốt có bằng chứng** mới khép kín ca thử.

### 11.4 Khi lỗi thuộc môi trường chứ không phải ví dụ

Nếu UBT báo thiếu SDK/toolchain trước khi tới file thử, dừng ca cú pháp. Bổ sung dữ kiện kiểm kê; chưa thực hiện cài đặt tùy tiện hoặc đụng các dự án khác. Sau khi có thay đổi môi trường được người học chấp thuận và thực hiện, chạy lại baseline từ đầu với hồ sơ mới.

Một log lỗi môi trường không thể dùng để kết luận đoạn Actor có lỗi cú pháp. Hai lớp lỗi khác nhau cần hai kết luận khác nhau.

## 12. Debugger: kiểm tra đúng process, đúng binary, đúng source

Debugger hữu ích khi muốn dừng tại một dòng thay vì chỉ đọc log, nhưng không thay thế vòng build và kiểm tra revision. Đặt breakpoint tại lời gọi `UE_LOG` trong `BeginPlay`, rồi khởi chạy/attach vào **phiên Unreal Editor của đúng dự án thử** bằng chức năng IDE phù hợp.

Nếu breakpoint không bind hoặc không dừng:

- Kiểm tra source ở IDE có thuộc đúng bản project không.
- Kiểm tra process được debug và module/symbols được nạp.
- Kiểm tra breakpoint có nằm trên đường thực thi không: Actor phải ở level đang Play.
- Kiểm tra configuration đã build và configuration đang debug có khớp.
- Đừng mặc định thiếu symbols chỉ vì tên configuration không có chữ Debug.

Development có tối ưu hóa nên việc quan sát biến hoặc bước qua từng dòng có thể không giống source trực quan. Nếu cần một ca debug thuận tiện hơn cho mã game, chỉ thử cấu hình Editor phù hợp được dự án hỗ trợ và ghi nó thành **ca mới**; không trộn với kết quả baseline ban đầu. [Epic: đặc điểm configuration và thông tin debug](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine?application_version=5.6)

Không sửa code để biến một breakpoint hỏng thành vòng lặp vô hạn. Với bài này, log revision đã là phép quan sát nhỏ và rẻ để xác nhận luồng chạy. Kết quả debugger được ghi riêng:

```text
DEBUG_CHECK: NOT_RUN
PROCESS_MATCH: chưa kiểm tra
MODULE_AND_SYMBOLS: chưa kiểm tra
BREAKPOINT_LOCATION: ABuildStampActor::BeginPlay
HIT_IN_FRESH_PIE: chưa kiểm tra
```

Build pass, runtime pass và debugger pass là ba ô riêng. Người học có thể hoàn thành baseline trong khi bài kiểm tra debugger còn chưa chạy, nhưng phải nói đúng phạm vi kết luận.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể và kiểm tra lại |
|---|---|---|
| Chỉ cài IDE, chưa kiểm tra C++ tools | IDE là giao diện, nên có thể mở source dù compiler hoặc SDK còn thiếu | Đối chiếu từng thành phần với bảng UE đã chốt; sau thay đổi được chấp thuận, build lại fixture và ghi công cụ UBT chọn |
| Chọn mọi thứ mới nhất cùng lúc | Không biết thay đổi nào gây khác biệt | Chốt mốc Engine, thay tối thiểu |
| Dùng số VS thay cho số MSVC | Hai dãy phiên bản mô tả hai thành phần khác nhau; hồ sơ có thể che việc UBT chọn toolset không mong muốn | Ghi riêng bản IDE, toolset đã cài và toolset quan sát từ output; thiếu dòng lựa chọn thì ghi chưa xác định, không điền số IDE thay vào |
| Dựa vào `cl` của một shell khác | Nhầm công cụ trên PATH với công cụ UBT chọn | Lấy output của ca Unreal làm bằng chứng chính |
| Build target Game rồi thử trong Editor | Binary cho target khác không chứng minh module của phiên Editor hiện tại đã được cập nhật | Chọn và ghi đủ `BuildGalleryEditor / Win64 / Development`, build lại rồi xác minh revision trong PIE mới; giữ kết quả Game thành ca riêng |
| Mở hai bản project cùng tên | IDE, output và Editor có thể trỏ tới các thư mục khác nhau nên revision cũ vẫn xuất hiện dù nơi khác build pass | Đối chiếu đường dẫn tuyệt đối của source đã lưu, project trong output và `.uproject` của Editor; chạy lại cùng một bản trước khi sửa thêm |
| Nhìn Error List mà bỏ qua output | Sửa lỗi kéo theo, bỏ lỡ nguyên nhân gốc | Đọc cụm lỗi đầu tiên của lần build hiện tại |
| Chỉnh `.generated.h` bằng tay | File do UHT sinh có thể bị ghi đè, còn lỗi metadata/header nguồn vẫn tồn tại | Khôi phục thay đổi tay ở file sinh theo bản tốt, sửa chẩn đoán UHT tại header nguồn và build lại qua UBT; không tự viết mã reflection thay UHT |
| Build trong khi đồng thời bấm Live Coding | Khó xác định lượt nào tạo mã đang chạy | Đóng Editor cho baseline, một cơ chế mỗi lượt |
| Thấy log cũ rồi kết luận mã chưa build | Chẩn đoán nhầm do đang đọc phiên trước | Chốt phiên Play, lọc tiền tố và đối chiếu revision |
| Log xuất hiện nhiều lần | Nhiều instance hoặc PIE world có thể cùng chạy BeginPlay; số dòng không tự chứng minh compiler nhân đôi mã | Kiểm tra tên instance trong log, số Actor ở level và số PIE player/world; trở về một Actor/một người chơi rồi thu log phiên mới |
| Xóa `Content` hoặc `Source` để “clear cache” | Mất dữ liệu gốc | Dừng, khôi phục từ bản tốt, không xóa hàng loạt |
| Nâng cấp Engine để chữa lỗi đầu tiên | Mở rộng phạm vi thay đổi, có thể ảnh hưởng asset | Thử trên fixture đúng mốc đã chốt trước |
| Đánh đồng build với đóng gói | Báo hoàn tất sai phạm vi | Ghi rõ chỉ kiểm tra C++ trong Editor |

Những trường hợp này chung một bài học: một hành động chữa lỗi phải gắn với giả thuyết và kết quả quan sát, không gắn với việc “đã thử nhiều thứ”.

## 14. Bài thực hành

**Bài 1. IDE có rồi, toolchain chưa rõ**

Bạn chuẩn bị một dự án thử theo đúng mốc Engine của bài. Visual Studio mở được; phần kiểm kê cho thấy chưa có toolset theo bảng đã chốt. SDK phù hợp đã có. Chưa chạy build lần nào. Viết ba kết luận: điều đã biết, điều chưa thể khẳng định và hành động tối thiểu tiếp theo. Không được đề nghị gỡ tất cả phiên bản Visual Studio.

**Bài 2. Một lần build đúng nhưng sai mục tiêu**

Phiếu của đồng đội ghi `Target=BuildGallery`, `Platform=Win64`, `Configuration=Development`, kết quả build thành công. Họ muốn dùng phiếu này để xác nhận revision mới chạy trong Unreal Editor. Hãy chỉ ra hai khoảng trống bằng chứng và viết yêu cầu build/runtime phù hợp cho câu hỏi đó.

**Bài 3. Lỗi cuối không phải lỗi gốc**

Một output minh họa có nội dung theo thứ tự:

```text
[minh họa] UBT không tìm thấy Windows SDK phù hợp.
[minh họa] Target không được build.
[minh họa] Công cụ gọi build nhận mã thoát khác 0.
```

Trong IDE, một header sinh cũng bị gạch đỏ. Bạn phải kiểm tra nhóm công cụ nào trước, có nên tự tạo header sinh không và nên lưu phần nào của log? Dữ liệu này chỉ là đề bài giả lập, không đại diện log thật của bất kỳ máy nào.

**Bài 4. Build báo thành công nhưng log vẫn Revision=1**

Bạn nói đã đổi chuỗi thành revision mới, nhưng chưa xác minh file đã lưu và đang mở hai thư mục có bản `BuildGallery`. Hãy viết thứ tự bốn kiểm tra đầu tiên, không dùng biện pháp xóa thư mục. Giải thích vì sao chưa thể kết luận compiler bỏ qua thay đổi.

**Bài 5. Thiết kế một phép thử hồi quy nhỏ**

Chỉ được dùng dự án thử độc lập, hai file Actor ở mục 8 và một level có đúng một Actor. Thiết kế bảng ba lượt: trạng thái tốt, mất dấu chấm phẩy có chủ đích, khôi phục. Với mỗi lượt, ghi dữ kiện thay đổi, lớp lỗi kỳ vọng, tiêu chí pass và bằng chứng cần lưu. Không cần dự đoán chính xác mã lỗi compiler.

**Bài 6. Kết luận không vượt dữ kiện**

Bạn có output build Editor thành công và log đúng revision mới từ một phiên PIE. Bạn chưa attach debugger, chưa cook và chưa package. Viết một câu báo cáo đúng, rồi nêu ba điều chưa được xác minh. Không dùng từ “đã sẵn sàng phát hành”.

<details>
<summary>Đáp án định hướng cho sáu bài tập</summary>

**Bài 1.** Đã biết IDE mở được và có SDK phù hợp theo kiểm kê; chưa có bằng chứng toolchain cần thiết hiện diện hoặc UBT dùng được nó. Chưa thể nói C++ environment pass. Hành động tối thiểu là đối chiếu danh sách thành phần, lập bổ sung đúng toolset nếu thiếu và chỉ sau đó chạy baseline có ghi output. Không đánh đồng thao tác kiểm kê với một lần cài đặt đã thực hiện.

**Bài 2.** Target được nêu là Game chứ chưa phải Editor; cũng chưa có bằng chứng runtime của phiên Editor mới. Yêu cầu mới là `BuildGalleryEditor / Win64 / Development` cho đúng `.uproject`, rồi mở lại bằng Engine đã chốt, vào level thử, chạy PIE và đối chiếu revision. Phiếu Game cũ không phải vô giá trị, chỉ trả lời một câu hỏi khác.

**Bài 3.** Kiểm tra sự hiện diện/lựa chọn Windows SDK và mốc tương thích trước. Chưa có bằng chứng cần sửa C++ Actor. Không viết tay header sinh. Lưu dòng lỗi cụ thể đầu tiên cùng thông tin project/target/công cụ và summary cuối của cùng lần build; nếu chia sẻ thì loại dữ liệu riêng tư không cần thiết.

**Bài 4.** Một thứ tự hợp lý: xác minh đường dẫn file đang sửa; xác minh file đã lưu và nội dung revision mới; xác minh project/target của output build vừa chạy; xác minh `.uproject` cùng Engine của Editor hiện tại. Sau đó phân biệt phiên log mới/cũ và số world. Hai bản project giống tên đủ tạo ảo giác sửa mã không tác dụng, nên chưa thể quy trách nhiệm cho compiler.

**Bài 5.** Lượt tốt: source chuẩn, build pass và runtime đúng revision. Lượt lỗi: chỉ bỏ dấu chấm phẩy, kỳ vọng fail ở compile và lưu chẩn đoán cụ thể cùng summary; việc có lỗi môi trường thay thế không đáp ứng mục tiêu ca cú pháp. Lượt khôi phục: trả dấu chấm phẩy, build pass, mở lại và runtime đúng revision. Không đổi target hoặc môi trường giữa ba lượt nếu muốn so sánh cùng một biến.

**Bài 6.** Ví dụ: “Target Editor của dự án thử build thành công và phiên PIE mới đã chạy đúng revision của Actor thử.” Chưa kiểm tra debugger/symbols, quy trình cook/package, hoặc hoạt động của bản phát hành trên nền tảng đích. Không suy thêm tính đúng của toàn bộ gameplay từ một log.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao mở được Editor không đủ để kết luận máy build được dự án C++?
2. Một Developer Prompt chạy được `cl` chứng minh điều gì và chưa chứng minh điều gì?
3. Tại sao báo cáo “Development build pass” chưa đủ rõ?
4. File solution và file build rules có vai trò khác nhau thế nào trong cách hiểu bài này?
5. UHT nằm trước hay sau bước compiler trong luồng xử lý reflection? Có phải tự chạy UHT trong baseline không?
6. Khi build thất bại nhưng binary cũ vẫn mở được, có nên ghi baseline pass không?
7. Nếu không đổi mã và build báo up-to-date, có bắt buộc Rebuild để tạo bằng chứng hợp lệ không?
8. Một lần log đúng revision đã chứng minh game có thể phát hành chưa?

<details>
<summary>Gợi ý đối chiếu tám câu tự kiểm tra</summary>

1. Editor có thể chạy bằng runtime/binary có sẵn; khả năng biên dịch cần toolchain, SDK và một phép build phù hợp.
2. Nó chứng minh có một compiler truy cập được trong môi trường shell đó; chưa xác định UBT sẽ chọn đúng compiler/SDK hay build thành công cho project.
3. Còn thiếu target, platform, Engine/project và định danh lần chạy. Một tên configuration không mô tả đầy đủ đầu ra.
4. Solution phục vụ trải nghiệm IDE và khởi phát thao tác; quy tắc Unreal mô tả target/module mà UBT dùng. Chỉnh một option IDE không tự tương đương đổi build rules.
5. UHT xử lý metadata và sinh mã trước compiler C++ khi cần; UBT điều phối, baseline không yêu cầu gọi tay.
6. Không. Lần build đang được kiểm tra đã fail; mở binary cũ không sửa kết quả ấy.
7. Không bắt buộc. Khi nguồn không đổi, incremental up-to-date có thể đúng; vẫn phải biết đang build đúng target và đối chiếu runtime khi cần.
8. Chưa. Nó chỉ xác nhận điểm mã trong phép thử; cook/package, thiết bị đích và hành vi sản phẩm cần phép thử riêng.

</details>

## 16. Checklist nghiệm thu và hồ sơ bàn giao

### 16.1 Điều kiện baseline đạt

- [ ] Fixture độc lập, không nâng cấp hoặc sửa dự án sản phẩm.
- [ ] Engine được ghi theo bản thực tế; bảng công cụ dùng đúng phiên bản tài liệu.
- [ ] IDE, toolchain và SDK được ghi riêng, không suy từ tên một workload.
- [ ] Build Output xác nhận đúng project và `Editor / Win64 / Development`.
- [ ] Lần build được nghiệm thu có kết quả thành công; không lấy binary cũ thay bằng chứng.
- [ ] Level thử có đúng một Actor, PIE một người chơi cho các lượt cơ bản.
- [ ] BG-01 quan sát được revision đầu trong phiên mới.
- [ ] BG-02 chỉ đổi chuỗi và quan sát được revision sau build/mở lại.
- [ ] Ca lỗi BG-03 ghi được nguyên nhân cụ thể, khôi phục và kiểm tra lại.
- [ ] Dữ kiện chưa chạy được ghi `NOT_RUN`, không đánh dấu đạt cho đẹp báo cáo.

Kiểm tra debugger là mục mở rộng được ghi riêng. Cook, package, multiplayer và các nền tảng đích khác nằm ngoài nghiệm thu baseline này.

### 16.2 Mẫu hồ sơ chưa thực thi

Hồ sơ dưới đây là **sản phẩm bàn giao mẫu chưa thực thi**: phần `expected` là yêu cầu thiết kế, còn các `null` và `NOT_RUN` biểu thị chưa có quan sát thật. Không chép yêu cầu vào trường `actual` để làm đầy hồ sơ. Khi tự thực hành, gắn bằng chứng của mỗi lượt vào đúng ca; đường dẫn bằng chứng chỉ điền khi file hoặc bản ghi ấy thực sự tồn tại.

```json
{
  "fixture": "BuildGallery",
  "overallStatus": "NOT_RUN",
  "engineDocumentationBaseline": "UE 5.6 installed, Windows 64-bit",
  "engineVersionActual": null,
  "projectPathActual": null,
  "ideVersionActual": null,
  "toolchainSelectedByUBT": null,
  "sdkSelectedByUBT": null,
  "requestedBuild": {
    "target": "BuildGalleryEditor",
    "platform": "Win64",
    "configuration": "Development"
  },
  "expected": {
    "module": "BuildGallery",
    "actorClass": "ABuildStampActor",
    "level": "L_BuildGallery",
    "probeInstancesInLevel": 1,
    "piePlayers": 1,
    "isolation": "new fixture only; do not change a product project"
  },
  "actual": {
    "sourcePaths": null,
    "levelPath": null,
    "probeInstanceName": null,
    "probeInstanceCount": null,
    "piePlayerCount": null,
    "productProjectChanged": null
  },
  "cases": [
    {
      "id": "BG-01",
      "expectedRevision": 1,
      "build": "NOT_RUN",
      "runtime": "NOT_RUN",
      "observedRevision": null,
      "buildEvidence": null,
      "runtimeEvidence": null
    },
    {
      "id": "BG-02",
      "expectedRevision": 2,
      "build": "NOT_RUN",
      "runtime": "NOT_RUN",
      "observedRevision": null,
      "changeEvidence": null,
      "buildEvidence": null,
      "runtimeEvidence": null
    },
    {
      "id": "BG-03-broken",
      "expected": "compiler diagnostic caused by the removed semicolon",
      "result": "NOT_RUN",
      "actualFirstCausalDiagnostic": null,
      "expectedFailureObserved": null,
      "buildEvidence": null
    },
    {
      "id": "BG-03-restored",
      "expectedRevision": 2,
      "build": "NOT_RUN",
      "runtime": "NOT_RUN",
      "observedRevision": null,
      "restorationEvidence": null,
      "buildEvidence": null,
      "runtimeEvidence": null
    }
  ],
  "debuggerCheck": "NOT_RUN",
  "packagingCheck": "OUT_OF_SCOPE",
  "blocker": {
    "caseId": null,
    "firstCausalDiagnostic": null,
    "knownGoodSourceRestored": null,
    "nextSafeCheck": null
  }
}
```

Quy ước điền kết quả: `NOT_RUN` là chưa thử; `BLOCKED` là chưa thể kiểm tra mục tiêu vì một điều kiện tiên quyết hỏng; `FAIL` là đã thử nhưng không đạt kỳ vọng; `PASS` là đã đạt điều kiện của ca và có bằng chứng tương ứng. Riêng BG-03-broken, **build fail có chủ đích** chỉ làm ca đạt khi chẩn đoán đúng lớp/thay đổi được quan sát; không đổi trường build thành thành công. Chỉ ghi toàn bộ baseline đạt khi cả hai revision và vòng lỗi–khôi phục đều có bằng chứng; debugger có thể vẫn `NOT_RUN`, packaging vẫn ngoài phạm vi.

Khi gặp blocker, hồ sơ vẫn có giá trị nếu ghi đúng: **đã tới bước nào, lỗi nguyên nhân nào, chưa thể kết luận điều gì và bước kiểm tra tiếp theo là gì**. Không có số lượng file compile hay thông báo IDE nào thay được chuỗi bằng chứng đó.

### 16.3 Câu kết luận mẫu sau khi người học tự kiểm chứng

> “Trong fixture BuildGallery ở Engine đã ghi trong hồ sơ, target Editor/Win64/Development build thành công. Hai phiên PIE mới lần lượt chạy revision 1 và 2. Ca lỗi cú pháp đã được quan sát và khôi phục. Chưa suy rộng kết quả này thành đóng gói hoặc phát hành game.”

Chỉ dùng câu trên khi đã có đủ bằng chứng tương ứng. Trước lúc thực hành, kết luận đúng là **bộ hướng dẫn đã sẵn sàng, các phép build/runtime chưa được thực hiện**.

**Ý chính cần giữ:** chốt đúng phiên bản, build đúng đầu ra, chứng minh đúng mã đang chạy và không tuyên bố vượt quá phép thử.

## Tài liệu tham khảo

- [Epic: Visual Studio setup cho UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine?application_version=5.6), dùng cho mốc IDE/toolchain/SDK.
- [Epic: Build Configurations Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine?application_version=5.6), dùng để phân biệt trạng thái build và loại target.
- [Epic: Compiling Game Projects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6), đối chiếu đường build từ IDE và quy tắc Unreal.
- [Epic: UnrealBuildTool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6) và [UnrealHeaderTool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6), hiểu chuỗi công cụ.
- [Epic: C++ Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-cpp-quick-start?application_version=5.6), đối chiếu việc tạo dự án/class C++.
- [Microsoft: Visual Studio Tools for Unreal Engine](https://learn.microsoft.com/en-us/visualstudio/gamedev/unreal/get-started/vs-tools-unreal-install) và [mở `.uproject` trực tiếp](https://learn.microsoft.com/en-us/visualstudio/gamedev/unreal/get-started/vs-tools-unreal-uproject), phân biệt tích hợp IDE với điều kiện build của Engine.
- [Microsoft: C++ build tools từ command line](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line/), đối chiếu môi trường compiler thay vì sửa PATH theo cảm tính.
