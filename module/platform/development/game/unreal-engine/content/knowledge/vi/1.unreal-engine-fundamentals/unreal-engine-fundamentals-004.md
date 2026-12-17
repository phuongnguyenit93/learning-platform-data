# Xác định yêu cầu phần cứng, SDK và môi trường phát triển

> **Trọng tâm bài học:** chuẩn bị môi trường không kết thúc ở việc mở được Unreal Editor; phải phân biệt máy phát triển, thiết bị đích và công cụ thực sự biên dịch mã. **Nguyên tắc cốt lõi:** chốt engine–host–target trước khi cài, rồi xác nhận từng tầng bằng bằng chứng mở Editor, build C++, đóng gói và chạy độc lập; không suy rộng một kết quả sang nền tảng chưa thử.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt yêu cầu của máy phát triển, máy đóng gói và thiết bị chạy game.
- Chọn cấu hình theo công việc thực tế, không chỉ theo tên CPU hay nhãn “gaming”.
- Phân biệt IDE, compiler, SDK, driver và gói runtime.
- Lập danh sách phiên bản và đường dẫn để người khác tái tạo môi trường.
- Kiểm chứng riêng việc mở Editor, biên dịch C++ và chạy bản đóng gói.

## 1. Bối cảnh và phạm vi

Bài học thuộc chương **Nền tảng Unreal Engine**, phục vụ việc phát triển và phát hành trò chơi bằng Blueprint và C++. Mục tiêu là lập một cấu hình môi trường có thể kiểm tra, giải thích và lặp lại, trước khi xây dựng Actor, Component, Gameplay Framework hay các nội dung đồ họa phức tạp.

**Phạm vi phiên bản:** các con số minh họa được khóa theo **Unreal Engine 5.6**, không có nghĩa đây là phiên bản mới nhất hoặc bắt buộc của mọi dự án. Khi dự án chọn phiên bản khác, phải tra lại đúng tài liệu và dòng lịch sử tương thích của phiên bản ấy. Một trang có tham số phiên bản vẫn có thể chứa phần “Current” đã cập nhật; không lấy phần đó thay cho dòng dành cho phiên bản đang dùng.

**Kiến thức đầu vào:** biết thao tác thư mục, cài phần mềm và đọc thông báo lỗi cơ bản. Chưa cần biết viết gameplay C++.

**Sản phẩm cuối bài:** một hồ sơ môi trường cho dự án thử `EnvironmentProbe`, kèm kết quả kiểm tra thực tế. Các kết quả nêu trong bài là **kết quả mong đợi**, không phải thông báo rằng bài học đã được chạy trên máy của bạn.

## 2. Ba câu hỏi phải trả lời trước khi cài đặt

### 2.1. Bạn phát triển ở đâu?

**Host** là máy chạy Editor và các công cụ xây dựng. Ví dụ: máy Windows 11 x64 dùng để chỉnh Blueprint, viết C++, biên dịch shader và xử lý asset.

**Target** là nền tảng nhận sản phẩm: Windows, Android, macOS hoặc một nền tảng khác.

Máy host và target có thể trùng nhau nhưng không phải một khái niệm. Một PC phát triển rất mạnh không chứng minh rằng trò chơi sẽ chạy tốt trên điện thoại. Ngược lại, một điện thoại có thể chạy bản game tối ưu nhưng không dùng làm máy chạy Unreal Editor trong quy trình desktop này.

### 2.2. Bạn cần làm công việc nào?

| Công việc | Nguồn lực cần quan sát | Bằng chứng phù hợp |
|---|---|---|
| Học Blueprint với màn chơi nhỏ | RAM, GPU, dung lượng trống | Editor mở ổn định, tương tác trong màn chơi |
| Viết gameplay C++ | CPU, RAM và chuỗi compiler | Target Editor biên dịch thành công |
| Xử lý nhiều asset | Đọc ghi ổ đĩa, dung lượng làm việc | Import và mở lại asset không làm đầy ổ |
| Thử cảnh đồ họa nặng | VRAM, GPU, driver, tính năng render | Kiểm tra đúng tính năng trong cảnh đại diện |
| Đóng gói | CPU, ổ đĩa, SDK của target | Bản độc lập chạy ngoài Editor |
| Kiểm thử game | Thiết bị target và cấu hình sử dụng | Chạy bản đóng gói trên thiết bị mục tiêu |

Bảng này là cách tổ chức phép thử, không phải bảng cấu hình tối thiểu do nhà sản xuất công bố.

### 2.3. Bạn muốn chứng minh điều gì?

Không dùng một phép thử cho mọi kết luận:

- Mở được Editor chỉ xác nhận một phần môi trường chạy Editor.
- Blueprint chạy trong Play In Editor chưa chứng minh compiler C++ hoạt động.
- Biên dịch Editor thành công chưa chứng minh đủ SDK cho Android.
- Đóng gói xong chưa chứng minh sản phẩm tải được màn chơi hoặc đáp ứng hiệu năng.

Hãy viết rõ phạm vi của từng kết luận. “Máy đạt bài thử C++ Windows” chính xác hơn “máy đã sẵn sàng phát hành mọi nền tảng”.

## 3. Đọc yêu cầu phần cứng theo đúng mức

### 3.1. Một mốc tham chiếu Windows

Tài liệu Epic cho UE 5.6 đưa ra cấu hình **khuyến nghị**, gồm CPU Intel/AMD bốn nhân từ 2,5 GHz, RAM 32 GB, bộ nhớ đồ họa từ 8 GB và GPU tương thích DirectX 11 hoặc 12. Windows 11 nằm trong phạm vi tương thích được nêu. Đây không phải lời hứa về tốc độ của mọi dự án. [Nguồn: Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6).

Không đọc “khuyến nghị” thành “mọi máy thấp hơn đều không mở được”. Cũng không đọc nó thành “mọi máy đạt bảng đều làm được mọi cảnh”. Quyết định cuối cùng cần phép thử đại diện cho công việc của nhóm.

### 3.2. CPU, RAM và VRAM không thay thế nhau

**CPU:** thời gian chờ biên dịch làm giảm số lần thử ý tưởng trong ngày. Nếu phần lớn thời gian dành cho logic Blueprint đơn giản, nhu cầu khác với việc thường xuyên biên dịch một dự án C++ lớn. Không so sánh chỉ bằng số nhân; cần quan sát công việc thực.

**RAM:** giữ dữ liệu cho Editor, công cụ lập trình và các ứng dụng đang mở. Khi máy thiếu bộ nhớ, hệ điều hành có thể phải trao đổi dữ liệu với ổ đĩa. Tăng sức mạnh GPU không tự giải quyết tình trạng này.

**VRAM:** là bộ nhớ phục vụ GPU. Nó không đồng nghĩa với tổng RAM hệ thống. Với GPU dùng bộ nhớ chia sẻ, cần đọc cách hệ điều hành báo bộ nhớ thay vì cộng các số trên màn hình rồi coi đó là VRAM riêng.

**Ổ đĩa:** chứa không chỉ project gốc mà cả engine, công cụ, dữ liệu tạo ra và đầu ra đóng gói. “Project tải về nhỏ” không đồng nghĩa “quá trình làm việc luôn cần ít chỗ”.

Đối với laptop, hãy ghi trạng thái cắm nguồn và chế độ điện năng khi đo. Nếu lần đầu dùng pin, lần sau cắm sạc, so sánh thời gian trực tiếp có thể dẫn tới kết luận sai.

### 3.3. Tính năng render có yêu cầu riêng

Đủ điều kiện mở Editor không tự xác nhận Nanite, Lumen hay hardware ray tracing. Ví dụ, bảng UE 5.6 nêu điều kiện DirectX 12/Shader Model cho một số tính năng; không thể chỉ nhìn dung lượng VRAM. Phải kiểm tra cả GPU, driver, RHI và thiết lập dự án. [Nguồn: Requirements for UE5 Rendering Features](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6).

**RHI** là lớp giao tiếp đồ họa mà engine sử dụng, chẳng hạn DirectX hoặc Vulkan. Chọn API khác có thể làm thay đổi tập tính năng khả dụng, không chỉ tốc độ.

Nếu máy học tập có hạn, hãy bắt đầu bằng cảnh nhỏ và cấu hình đồ họa phù hợp. Đừng bật mọi tính năng rồi dùng việc Editor chậm để kết luận compiler hoặc SDK bị hỏng.

### 3.4. Tính ngân sách ổ đĩa

Sử dụng công thức lập kế hoạch sau:

```text
Dung lượng cần chuẩn bị
= Engine
+ IDE và toolchain
+ SDK target
+ Project và asset
+ Cache/dữ liệu trung gian
+ Bản đóng gói
+ Khoảng dự phòng
```

Ví dụ **giả định để tập tính**, không phải số dung lượng chính thức:

| Hạng mục | Ngân sách giả định |
|---|---:|
| Engine và thành phần đã chọn | 70 GB |
| IDE, compiler và SDK host | 25 GB |
| Project cùng asset | 15 GB |
| Cache và dữ liệu trung gian | 30 GB |
| Các bản đóng gói đang giữ | 20 GB |
| Dự phòng | 40 GB |
| **Tổng** | **200 GB** |

Nếu ổ còn 160 GB, thiếu 40 GB so với kế hoạch này. Có thể giảm số thành phần cài hoặc số bản build lưu lại, nhưng phải sửa kế hoạch có chủ đích. Không xóa bừa dữ liệu chưa phân loại.

SSD là lựa chọn thực hành hợp lý cho workspace hoạt động, nhưng bài không coi một loại ổ cụ thể là yêu cầu tuyệt đối của mọi dự án. Đo lại nếu ổ đĩa trở thành nguồn chờ chính.

## 4. Bóc tách môi trường phần mềm

| Thành phần | Vai trò | Không được nhầm với |
|---|---|---|
| Unreal Editor | Tạo và kiểm tra nội dung dự án | Compiler của mọi nền tảng |
| IDE | Soạn mã, điều hướng, hỗ trợ debug | Bộ công cụ đã cài đủ |
| Compiler và linker | Chuyển mã C++ thành sản phẩm nhị phân | Tô màu cú pháp trong IDE |
| SDK | Header, thư viện, công cụ phục vụ một nền tảng | Driver GPU |
| Driver | Giúp hệ điều hành và phần mềm sử dụng phần cứng | SDK phát hành game |
| Runtime/prerequisite | Thành phần cần để chạy chương trình | Công cụ phát triển đầy đủ |
| Plugin | Bổ sung khả năng cho engine/project | Cam kết tương thích mọi phiên bản |

Một trình soạn thảo có thể hiện mã rất đẹp dù chưa có compiler phù hợp. Một game có thể chạy sau khi cài redistributable dù máy không có khả năng biên dịch lại mã nguồn game ấy.

Đặt câu hỏi theo chuỗi:

```mermaid
flowchart TD
    A[Chọn engine và target] --> B[Lập bảng tương thích]
    B --> C[Kiểm tra host và dung lượng]
    C --> D[Cài thành phần cần dùng]
    D --> E[Mở project thử]
    E --> F[Biên dịch C++ nếu thuộc phạm vi]
    F --> G[Đóng gói cho target]
    G --> H[Chạy ngoài Editor]
    H --> I[Ghi phiên bản và bằng chứng]
    E --> J{Có lỗi?}
    J -->|Có| K[Đọc lỗi gốc và kiểm tra đúng lớp]
    K --> D
    J -->|Không| F
```

Mục tiêu của sơ đồ là tìm đúng lớp lỗi. Không cần cài lại mọi thứ khi mới chỉ thiếu một Windows SDK.

## 5. Khóa phiên bản thay vì chọn “mới nhất” cho mọi ô

### 5.1. Ví dụ chuỗi công cụ Windows cho UE 5.6

Theo bảng tương thích Epic:

| Thành phần | Mốc UE 5.6 để đối chiếu |
|---|---|
| Visual Studio | VS 2022 từ 17.8; khuyến nghị 17.14 |
| MSVC | 14.38.33130 |
| Windows SDK | Tối thiểu 10.0.19041.0; khuyến nghị 10.0.22621.0 trở lên |
| .NET | 8.0 |

Tên phiên bản IDE, toolset và SDK là ba thông tin khác nhau. Trong Visual Studio Installer, đối chiếu workload C++ desktop/game và các thành phần theo hướng dẫn đúng phiên bản. Việc chỉ cài vỏ IDE không đủ. [Nguồn: Setting Up Visual Studio](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine?application_version=5.6).

Nếu cùng cài nhiều toolset, giữ lại phiên bản dự án cần và kiểm tra log build để biết bản nào được chọn. Không suy từ “đã có phiên bản mới hơn” thành “phiên bản cũ cần thiết đã có”.

### 5.2. Hồ sơ môi trường tối thiểu

Đây là **mẫu ghi chép**, các ô chưa xác minh phải giữ trạng thái chưa xác minh:

```text
Project: EnvironmentProbe
Engine: UE 5.6.<hotfix thực tế>
Engine source: Launcher binary / source build
Host: <OS, phiên bản, kiến trúc>
Primary target: Windows x64
Project type: C++ Third Person template

CPU: <mẫu thực tế>
System RAM: <dung lượng thực tế>
GPU: <mẫu thực tế>
Dedicated/shared GPU memory: <ghi đúng cách phân loại>
GPU driver: <phiên bản thực tế>
Workspace drive: <ổ và chỗ trống>

IDE: <tên và phiên bản>
Compiler selected by build: <đọc từ log>
Windows SDK selected by build: <đọc từ log>
Plugin versions: <không có / danh sách>

Editor open: NOT TESTED
C++ build: NOT TESTED
Windows package: NOT TESTED
Packaged run: NOT TESTED
Target-device test: NOT TESTED
```

Không ghi “PASS” chỉ vì đã hoàn thành danh sách cài đặt. “Installed” và “Verified” nên là hai cột riêng.

Khi một thành viên khác tham gia, hồ sơ này giúp họ biết phải khớp những gì và kiểm tra bằng phép thử nào. Nó cũng giúp xác định điều gì vừa thay đổi khi một bản build đang chạy được bỗng thất bại.

## 6. Chỉ bổ sung SDK cho target thực sự cần

### 6.1. Android: đừng trộn công cụ giữa các nhánh

Đối với ví dụ UE 5.6, dòng lịch sử Android của Epic ghi Android Studio Koala 2024.1.2, SDK 34 và NDK r27c. Hãy dùng **dòng 5.6**, không chép phần “Current SDK Information” của nhánh mới vào cấu hình cũ. JDK, build-tools và thiết lập bổ sung cũng phải được xác nhận theo quy trình Android của phiên bản engine đã chọn. [Nguồn: Android Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/android-development-requirements-for-unreal-engine?application_version=5.6).

Phân biệt:

- SDK/API level phục vụ nền tảng Android.
- NDK phục vụ mã native.
- JDK phục vụ công cụ Java trong chuỗi build.
- Thiết bị Android thật phục vụ xác nhận chạy và hành vi thực tế.

Không dùng câu lệnh `java -version` như bằng chứng duy nhất: terminal có thể trỏ đến Java khác với đường dẫn Unreal đang cấu hình.

Bài này **không xác nhận điều kiện nộp cửa hàng hiện hành**. Yêu cầu cửa hàng có thể khác cấu hình build học tập và thay đổi theo thời gian. Trước khi phát hành phải kiểm tra riêng yêu cầu hiện hành của cửa hàng và nhánh engine tương ứng.

### 6.2. macOS và Linux: đổi host là đổi ma trận

Với macOS, tham chiếu UE 5.6 nêu macOS Sonoma 14.0 và Xcode tối thiểu 15.2. Không lấy cấu hình Windows rồi thay tên hệ điều hành; cần kiểm tra cả kiến trúc máy và plugin native. [Nguồn: macOS Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine?application_version=5.6).

Với Linux, dòng UE 5.6 liệt kê clang 18.1.0 và toolchain v25. Epic phân biệt biên dịch native với cross-compile từ Windows; cài compiler bất kỳ của bản phân phối không chứng minh chuỗi công cụ khớp. [Nguồn: Linux Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/linux-development-requirements-for-unreal-engine?application_version=5.6).

Đối với bài thực hành chính, chỉ nghiệm thu **Windows x64**. Android, macOS và Linux là ví dụ để hiểu cách mở rộng bảng môi trường, không phải yêu cầu phải cài đủ ngay.

## 7. Sản phẩm mẫu: một máy, một project, bốn bằng chứng

**Kịch bản đầu-cuối:** một người học chuẩn bị máy Windows để viết C++ và kiểm tra bản Windows độc lập của project Third Person `EnvironmentProbe`. Dữ kiện giả định là Windows 11 x64, RAM 32 GB, GPU rời 8 GB VRAM, ổ workspace trống 260 GB và ngân sách 200 GB ở mục 3.4. Chưa thành phần nào được xem là đã kiểm chứng; phiên bản thực tế vẫn phải lấy từ máy và log của người học.

Đầu ra cần giữ là project nguồn, toàn bộ thư mục bản đóng gói và hồ sơ `environment-result.json`; không coi ảnh chụp installer là đầu ra thay thế. Chuỗi dưới đây đi từ chốt cấu hình đến chạy bản độc lập và kết luận đúng phạm vi.

### Bước 1. Chốt phạm vi trước khi tải

Điền vào hồ sơ:

- Engine UE 5.6 và hotfix thực tế sẽ dùng.
- Host Windows x64.
- Target Windows x64.
- Project C++ nhỏ, không plugin bên thứ ba.
- Mục tiêu kiểm chứng: mở, build, package, chạy độc lập.

Đặt workspace ở một đường dẫn ngắn, dễ viết và có quyền ghi, ví dụ `D:\UEProjects\EnvironmentProbe`. Đây là cách giảm biến số khi học, không phải khẳng định mọi đường dẫn khác đều không được hỗ trợ.

Kiểm tra chính sách máy công ty hoặc phòng học trước khi cài công cụ. Không tự tắt phần mềm bảo vệ hoặc chạy mọi chương trình với quyền quản trị để che lỗi quyền truy cập.

### Bước 2. Thu thập thông tin máy bằng thao tác chỉ đọc

Có thể xem System Information, Task Manager và phần thông tin driver. Hoặc chạy đoạn PowerShell sau trên **máy Windows của người học**:

```powershell
$os = Get-CimInstance Win32_OperatingSystem
$system = Get-CimInstance Win32_ComputerSystem
$cpus = Get-CimInstance Win32_Processor
$gpus = Get-CimInstance Win32_VideoController

[pscustomobject]@{
    OS = $os.Caption
    OSVersion = $os.Version
    Architecture = $os.OSArchitecture
    RAM_GiB = [math]::Round($system.TotalPhysicalMemory / 1GB, 1)
}

$cpus | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
$gpus | Select-Object Name, DriverVersion
Get-Volume |
    Where-Object { $_.DriveLetter } |
    Select-Object DriveLetter, FileSystemLabel,
        @{Name="Free_GiB"; Expression={
            [math]::Round($_.SizeRemaining / 1GB, 1)
        }},
        @{Name="Size_GiB"; Expression={
            [math]::Round($_.Size / 1GB, 1)
        }}
```

Đoạn lệnh không cài phần mềm, không đổi thiết lập và không ghi tệp. Nó dùng đơn vị GiB dù giao diện một số công cụ ghi GB. Không lấy chênh lệch cách biểu diễn đơn vị làm bằng chứng ổ đĩa bị lỗi.

Đoạn này **không kiểm tra chính xác mọi khả năng GPU** và không cung cấp VRAM đáng tin cậy cho mọi thiết bị. Đối chiếu thông tin bộ nhớ GPU và tính năng với công cụ hệ thống hoặc tài liệu của nhà sản xuất. Không thêm kết luận “đủ Nanite” từ tên GPU do script in ra.

### Bước 3. Cài thành phần đã chọn và ghi lại đường dẫn

Cài engine cùng các thành phần cần dùng, sau đó chuẩn bị compiler và Windows SDK theo bảng phiên bản.

Duy trì một bản ghi đơn giản:

| Thành phần | Đã cài | Đường dẫn/phiên bản | Đã được phép thử xác nhận |
|---|---|---|---|
| Engine | Có/Không | Điền thực tế | Mở project |
| IDE | Có/Không | Điền thực tế | Mở mã nguồn |
| C++ toolchain | Có/Không | Điền thực tế | Build project |
| Windows SDK | Có/Không | Điền thực tế | Build/package |
| Driver GPU | Có/Không | Điền thực tế | Quan sát khi chạy |

Khởi động lại ứng dụng hoặc terminal nếu trình cài đặt yêu cầu. Một cửa sổ terminal mở trước khi thay biến môi trường có thể không nhìn thấy giá trị mới.

Không thay phiên bản engine hoặc thêm plugin giữa các bước kiểm chứng. Nếu bắt buộc thay, ghi thành một lần thử mới.

### Bước 4. Tạo project thử nhỏ

1. Mở đúng engine đã chọn.
2. Trong trình tạo project, chọn nhóm Games và template Third Person.
3. Chọn biến thể tiêu chuẩn nếu phiên bản có nhiều biến thể, chọn C++ và đặt tên `EnvironmentProbe`.
4. Không thêm asset pack bên ngoài; không chủ động bật tính năng thử nghiệm.
5. Tạo project tại workspace đã chuẩn bị.
6. Chờ công việc khởi tạo hoàn thành rồi mở màn chơi mặc định.

Nếu tạo project C++ thất bại trước khi Editor mở, chép lại lỗi đầu tiên cùng phiên bản engine/toolchain. Đừng chuyển sang Blueprint rồi đánh dấu phép thử C++ là đạt.

Sau khi mở, chạy Play, thử điều khiển nhân vật rồi dừng. Ghi “Editor open” và “Play thử” riêng với kết quả build ở bước sau.

### Bước 5. Kiểm chứng compiler bằng build đầy đủ

Đóng Editor để phép thử đầu tiên không phụ thuộc Live Coding. Dùng target Editor của project:

```powershell
# Thay hai đường dẫn cho đúng máy của bạn.
$UE = "C:\Program Files\Epic Games\UE_5.6"
$Project = "D:\UEProjects\EnvironmentProbe\EnvironmentProbe.uproject"

if (-not (Test-Path $Project)) {
    throw "Khong tim thay project: $Project"
}

$Build = Join-Path $UE "Engine\Build\BatchFiles\Build.bat"
if (-not (Test-Path $Build)) {
    throw "Khong tim thay Build.bat: $Build"
}

& $Build EnvironmentProbeEditor Win64 Development "-Project=$Project" -WaitMutex

if ($LASTEXITCODE -ne 0) {
    throw "Build that bai. Doc loi dau tien trong log."
}
```

**Tác động:** lệnh build tạo/cập nhật sản phẩm biên dịch và dữ liệu trung gian trong môi trường của người học. Đây không phải lệnh chỉ đọc như bước kiểm kê.

Tên target `EnvironmentProbeEditor` xuất phát từ tên project đã chọn. Nếu bạn đặt tên khác, phải dùng target đúng của project đó, không sao chép nguyên tên ví dụ.

**Bằng chứng cần lưu:** dòng nhận diện compiler/SDK được chọn, kết quả thành công và lỗi gốc nếu thất bại. Không cần công khai toàn bộ log có tên tài khoản hay đường dẫn riêng tư.

Kết quả đạt của bước này chỉ xác nhận target Editor Windows được build trong cấu hình đang thử. Chưa kết luận Android, Shipping hoặc plugin chưa cài cũng sẽ build được.

### Bước 6. Kiểm tra đầu ra độc lập

Mở lại project. Đặt Game Default Map là màn chơi thử đã lưu, chọn cấu hình Development và đóng gói Windows qua menu Platforms của phiên bản đang dùng. Giữ đầu ra ở thư mục tách biệt với project. Sau đó chạy bản đóng gói khi Editor đã đóng.

Packaging đi qua các công việc như build mã, cook nội dung và tạo bộ tệp phân phối; nó kiểm tra một đường đi khác với Play In Editor. [Nguồn: Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6).

Thử tối thiểu:

- Ứng dụng mở đúng màn chơi.
- Nhân vật nhận điều khiển trong bài thử.
- Không báo thiếu tệp hoặc thành phần cần thiết.
- Có thể thoát ứng dụng bình thường.
- Đường dẫn đầu ra và kết quả đã được ghi vào hồ sơ.

Giữ cả bộ thư mục đầu ra, không chỉ riêng tệp `.exe`. Nếu thử chuyển sang máy khác, chuyển toàn bộ bộ tệp cần thiết và kiểm tra prerequisites theo cách phân phối đã chọn.

Nếu packaging thành công nhưng chạy ra màn hình đen, kiểm tra map và nội dung trước khi quy kết máy thiếu compiler.

### Bước 7. Hoàn tất biên bản

```text
Trial ID: EP-WIN-001
Engine/hotfix: <thực tế>
Host/target: <thực tế>
Date of test: <thực tế>
Project path: <thực tế>

Editor open: PASS / FAIL
Play test: PASS / FAIL
C++ Editor build: PASS / FAIL
Compiler selected: <từ log>
SDK selected: <từ log>
Windows package: PASS / FAIL
Packaged run: PASS / FAIL
Output location: <thực tế>

Known limitations:
- <ví dụ: chưa thử Android, chưa đo cảnh nặng>
Next action:
- <đúng một lỗi gốc hoặc phép thử kế tiếp>
```

Nếu một bước chưa chạy, ghi `NOT TESTED` thay vì suy diễn từ các bước trước.

### Đầu ra hoàn chỉnh và điều kiện nghiệm thu

Có thể dùng JSON để chuyển cùng một hồ sơ giữa các thành viên. Ví dụ dưới đây là **bản ghi đã điền cho một tình huống GIẢ ĐỊNH**, không phải kết quả thực thi của bài học và không được sao chép thành bằng chứng thật. Những phiên bản và đường dẫn trong bản ghi là dữ kiện mô phỏng, không phải thông tin đã đọc từ máy người học.

```json
{
  "trialId": "EP-WIN-DEMO-001",
  "evidenceKind": "SIMULATED_TRAINING_EXAMPLE",
  "project": "EnvironmentProbe",
  "engine": "5.6.0",
  "engineSource": "Launcher binary",
  "host": "Windows 11 x64",
  "target": "Windows x64",
  "configuration": "Development",
  "systemRAM_GB": 32,
  "dedicatedVRAM_GB": 8,
  "workspaceFreeBefore_GB": 260,
  "plannedDisk_GB": 200,
  "compilerSelected": "MSVC 14.38.33130",
  "sdkSelected": "10.0.22621.0",
  "checks": {
    "editorOpen": "PASS",
    "playTest": "PASS",
    "cppEditorBuild": "PASS",
    "windowsPackage": "PASS",
    "packagedRun": "PASS",
    "androidDevice": "NOT TESTED"
  },
  "packageDirectory": "D:\\UEBuilds\\EnvironmentProbe\\Trial001",
  "observations": [
    "Default map loads with the Editor closed",
    "Character input works and application exits normally"
  ],
  "decision": "ACCEPT_WINDOWS_LEARNING_PROBE_ONLY",
  "limitations": [
    "No Android result",
    "No Shipping result",
    "No representative heavy-scene performance result"
  ]
}
```

Ở lần thử thật, chỉ đổi một phép thử sang `PASS` sau khi có chứng cứ tương ứng; nếu chưa chạy thì để `NOT TESTED`. Lưu log liên quan và hồ sơ thực tế cùng mã lần thử, không dùng bản JSON mô phỏng này làm chứng cứ đã build.

| Điều kiện đầu vào | Hành động kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| Project C++ đúng engine, đủ dung lượng kế hoạch | Đóng Editor và chạy lệnh build ở bước 5 | Exit code 0 và log nhận diện được compiler/SDK đã dùng |
| Build Editor đã đạt | Đóng gói Windows Development ở bước 6 | Thư mục đầu ra đầy đủ, không chỉ một tệp thực thi |
| Đã có bộ tệp đóng gói | Đóng Editor, chạy bộ tệp đó | Đúng map, có điều khiển, thoát được và ghi kết quả thực tế |
| Windows đạt, chưa thử Android | Hoàn tất hồ sơ | Chỉ chấp nhận phạm vi Windows của bài thử; Android vẫn `NOT TESTED` |

**Các quyết định thiết kế:**

1. **Giữ template C++ nhỏ, không thêm plugin ngoài:** giảm biến số để lỗi build ban đầu phản ánh môi trường thay vì phụ thuộc một plugin chưa xác minh. Đây chưa phải bài đo game sản xuất.
2. **Tách bốn cổng mở–build–package–run:** mỗi cổng có bằng chứng riêng; cổng trước không được cấp `PASS` hộ cổng sau. Nhờ vậy nhóm biết đang thiếu compiler hay đang sai map.
3. **Khóa phiên bản và mã lần thử:** hai log chỉ có thể so sánh đáng tin khi biết tổ hợp công cụ và thay đổi giữa chúng. Nếu đổi SDK hoặc engine, mở lần thử mới thay vì sửa ngược hồ sơ cũ.
4. **Giữ đầu ra ngoài project và chia sẻ có chọn lọc:** dễ phân biệt nguồn với sản phẩm, đồng thời tránh đưa đường dẫn cá nhân hoặc bí mật trong log lên nơi công khai.

**Nhánh ngoại lệ:** nếu Editor mở nhưng build báo thiếu Windows SDK, giữ `editorOpen=PASS`, đặt `cppEditorBuild=FAIL`, các cổng chưa chạy là `NOT TESTED`, và kết luận chưa nghiệm thu chuỗi C++. Đối chiếu SDK theo engine, bổ sung thành phần được phép cài, tạo mã lần thử mới rồi lặp lại build. Không đổi project thành Blueprint để hợp thức hóa `PASS`. Nếu chỉ còn 160 GB trống, dừng trước tải/cook, sửa ngân sách 200 GB hoặc chuẩn bị thêm 40 GB rồi mới tiếp tục.

## 8. Tình huống quyết định cấu hình

Một nhóm học tập giả định có hai máy:

| Tiêu chí | Máy A | Máy B |
|---|---|---|
| RAM | 16 GB | 32 GB |
| GPU | Đồ họa tích hợp | GPU rời, 8 GB VRAM |
| Dung lượng trống | 90 GB | 260 GB |
| Toolchain | Có IDE, chưa xác minh compiler | Đã cài, chưa build project |
| Công việc trước mắt | Học Blueprint cơ bản | Học cả Blueprint và C++ |

Các số này là dữ kiện bài tập, không đại diện cho sản phẩm cụ thể.

**Phân tích:**

1. Máy B có khoảng làm việc thuận lợi hơn cho kế hoạch thực hành, nhưng vẫn chưa đạt kiểm chứng vì chưa build project.
2. Máy A thiếu chỗ trống so với ngân sách giả định 200 GB ở phần trước. Phải điều chỉnh kế hoạch hoặc chuẩn bị thêm dung lượng, không tiếp tục tải mọi thành phần.
3. Không thể kết luận máy A hoàn toàn không dùng được. Có thể thử project nhỏ và giới hạn phạm vi; cần ghi rõ giới hạn đã chấp nhận.
4. Không được hứa máy B xử lý tốt mọi cảnh. Chưa có phép thử với asset, shader và mục tiêu hiệu năng của game thực tế.
5. Nếu chỉ thiếu compiler trên máy A, mua GPU mới không sửa đúng nguyên nhân.

**Quyết định mẫu:** dùng máy B cho chuỗi kiểm chứng C++ và đóng gói đầu tiên; đánh giá máy A bằng một cấu hình học tập nhẹ hơn. Chưa quyết định mua phần cứng chỉ dựa trên tên linh kiện.

Điểm quan trọng là phân biệt **phù hợp trên giấy**, **cài đủ** và **đã kiểm chứng**. Ba trạng thái này không được dùng thay nhau trong báo cáo.

## 9. Chẩn đoán lỗi mà không phá môi trường

| Dấu hiệu | Giả thuyết cần kiểm tra trước | Hành động có giới hạn |
|---|---|---|
| Editor mở nhưng C++ không build | Compiler/SDK thiếu hoặc không khớp | Đọc phiên bản được chọn trong log |
| IDE không nhận dạng mã | Index hoặc thiết lập IDE | So với kết quả build thực, không tin mọi gạch đỏ |
| Shader xử lý rất lâu lần đầu | Công việc khởi tạo hoặc tài nguyên máy | Quan sát CPU, RAM, ổ đĩa và tiến trình |
| Build báo không ghi được tệp | Quyền thư mục, ổ đầy, tệp đang bị giữ | Kiểm tra đúng đường dẫn và tiến trình liên quan |
| Máy có nhiều Java | Đường dẫn công cụ Android không thống nhất | So terminal với cấu hình công cụ engine |
| Game chỉ lỗi sau đóng gói | Nội dung/map/cấu hình runtime khác Editor | Đọc log bản độc lập, kiểm tra map |
| Sau cập nhật thì build hỏng | Một mắt xích phiên bản đã đổi | So hồ sơ trước/sau, thử lại có kiểm soát |
| Hết dung lượng khi package | Thiếu ngân sách dữ liệu phát sinh | Kiểm kê đầu ra/cache, không xóa mã nguồn |

Nguyên tắc xử lý:

1. Lưu thông báo lỗi gốc, không chỉ dòng tổng kết “build failed”.
2. Ghi điều vừa thay đổi.
3. Kiểm tra một giả thuyết mỗi lần.
4. Chạy lại cùng phép thử để so sánh.
5. Cập nhật hồ sơ khi xác nhận được nguyên nhân.

Không bắt đầu bằng xóa hàng loạt thư mục, cài lại hệ điều hành hoặc vô hiệu hóa bảo vệ máy. Một thay đổi lớn có thể làm lỗi biến mất mà không cho biết nguyên nhân, đồng thời tạo lỗi mới.

Nếu cần chia sẻ log để nhờ giúp, chỉ gửi phần liên quan và che thông tin nhạy cảm. Không đưa mật khẩu, khóa ký ứng dụng hay token dịch vụ vào hồ sơ môi trường.

## 10. Lỗi thường gặp và cách sửa

### “Học Blueprint thì không cần quan tâm toolchain”

Không phải mọi thao tác Blueprint đều yêu cầu người học viết C++, nhưng module còn bao gồm C++ và phát hành. Phải xác định phạm vi đang kiểm chứng; project hoặc plugin có mã native có thể làm phát sinh yêu cầu build.

**Hệ quả:** bản mẫu Blueprint chạy được nhưng lần đầu thêm plugin native hoặc chuyển sang bài C++ lại bị chặn. **Cách sửa:** ghi rõ project có mã native hay không, kiểm tra toolchain đúng engine và build một project C++ nhỏ trước khi tuyên bố sẵn sàng cho phạm vi có C++.

### “Đã cài IDE nghĩa là compiler đã dùng được”

IDE và compiler là hai thành phần riêng. Bằng chứng cuối cùng là build đúng target, không phải biểu tượng IDE xuất hiện trên desktop.

**Hệ quả:** thiếu workload, compiler hoặc SDK chỉ lộ ra khi build, dù IDE vẫn mở mã bình thường. **Cách sửa:** đối chiếu từng thành phần trong installer, build target Editor khi Editor đã đóng và đọc phiên bản compiler/SDK được chọn trong log.

### “Máy mở được Editor nghĩa là đạt yêu cầu game”

Editor và game đóng gói có đường đi sử dụng khác nhau. Cần phép thử trên target, với nội dung đại diện và tiêu chí hiệu năng riêng.

**Hệ quả:** nhóm bỏ sót lỗi map, prerequisites hoặc vấn đề chỉ xuất hiện ngoài Editor. **Cách sửa:** đóng gói đúng target, chạy toàn bộ bộ tệp khi Editor đã đóng, ghi map/đầu vào/thoát ứng dụng; giữ những nền tảng khác là NOT TESTED.

### “Cập nhật tất cả sẽ ít lỗi nhất”

Dự án cần một tổ hợp tương thích, không phải tập hợp các phiên bản lớn nhất. Ghi và kiểm tra từng thay đổi sẽ dễ phục hồi hơn cập nhật đồng loạt.

**Hệ quả:** build hỏng sau một loạt cập nhật nhưng không biết mắt xích nào gây ra lỗi; “mới hơn” vẫn có thể ngoài tổ hợp đã xác minh. **Cách sửa:** lưu hồ sơ trước đổi, thay một thành phần trong phạm vi được phép, chạy lại cùng phép thử và chỉ chấp nhận cấu hình mới khi bằng chứng khớp.

### “Một số FPS trong Editor đủ để mua máy”

Một phép đo không có cảnh, độ phân giải, chế độ điện năng và cấu hình render thì khó so sánh. Hãy chuẩn hóa bài thử trước khi dùng kết quả cho quyết định tốn kém.

**Hệ quả:** so máy khi khác độ phân giải, cảnh hoặc chế độ nguồn có thể dẫn tới nâng cấp nhầm bộ phận. **Cách sửa:** ghi cùng cảnh, cấu hình render, độ phân giải và trạng thái nguồn; quan sát CPU/RAM/VRAM/ổ đĩa rồi xác định nút thắt, không coi một số FPS rời rạc là chứng cứ mua máy.

## 11. Bài thực hành

### Bài 1. Lập bảng host–target

Một người dùng máy Windows để chỉnh project và muốn thử trên điện thoại Android. Hãy liệt kê:

- Máy host và thiết bị target.
- Những thành phần chỉ phục vụ target.
- Hai bằng chứng phải có trước khi nói “đã chạy được trên Android”.
- Điều chưa thể kết luận nếu chỉ có bản build Windows.

### Bài 2. Kiểm tra ngân sách ổ đĩa

Dùng ngân sách giả định trong phần 3.4. Nếu giữ thêm hai bản đóng gói, mỗi bản 12 GB, tổng ngân sách mới là bao nhiêu? Máy có 210 GB trống còn thiếu bao nhiêu?

Đề yêu cầu giữ nguyên mọi hạng mục cũ và cộng thêm hai bản mới, không thay thế hạng mục “các bản đóng gói đang giữ”.

### Bài 3. Phân loại bằng chứng

Đánh giá các câu sau là đủ hay chưa đủ:

1. “Tôi thấy compiler trong installer, vì vậy C++ build PASS.”
2. “Editor mở được, vì vậy mọi SDK target đã đủ.”
3. “Tôi chạy được bản Windows ngoài Editor; Android vẫn NOT TESTED.”
4. “Tôi sửa ba phiên bản công cụ cùng lúc, vì vậy đã xác định chính xác nguyên nhân.”

Với câu chưa đủ, bổ sung phép thử hoặc cách ghi báo cáo chính xác hơn.

### Bài 4. Thiết kế quy trình bàn giao cho hai máy

Nhóm làm project C++ `LabRelay`, chốt UE 5.6 và target Windows x64. Máy A có RAM 32 GB, GPU rời 8 GB VRAM, 240 GB trống, đã cài IDE nhưng chưa build. Máy B có RAM 16 GB, GPU tích hợp, 80 GB trống và chỉ dùng để thử bản đóng gói. Chưa máy nào có chứng cứ chạy; không yêu cầu hỗ trợ Android.

Hãy nộp một bảng phân vai host–target, danh sách dữ kiện còn thiếu, bốn cổng nghiệm thu mở/build/package/run và cách ghi ba trạng thái PASS/FAIL/NOT TESTED. Thêm phương án xử lý khi máy B báo thiếu prerequisite; không yêu cầu máy B cài cả engine hoặc sao chép chỉ riêng tệp `.exe`. Dùng ngân sách 200 GB của bài cho máy xây dựng, không tự áp nó cho máy chỉ chạy game.

**Thực hành thêm trên máy được phép dùng:** tạo `EnvironmentProbe`, hoàn thành hồ sơ và bốn bằng chứng mở, build C++, đóng gói, chạy độc lập. Không buộc phải đạt tất cả ngay; một báo cáo FAIL có lỗi gốc rõ ràng và phạm vi chính xác tốt hơn PASS dựa trên suy đoán.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** host là Windows, target là thiết bị Android. SDK/NDK/JDK và cấu hình Android phải khớp engine. Cần bằng chứng đóng gói Android thành công và ứng dụng thực sự chạy trên thiết bị được ghi nhận. Bản Windows không xác nhận môi trường Android.

**Bài 2:** cộng thêm 24 GB vào 200 GB, được **224 GB**. Với 210 GB trống, thiếu **14 GB**.

**Bài 3:** câu 1 và 2 chưa đủ vì chưa có phép thử tương ứng. Câu 3 ghi đúng phạm vi. Câu 4 chưa chứng minh nguyên nhân; cần thử có kiểm soát, tách từng thay đổi và ghi lại kết quả.

**Bài 4:** giao A làm host/build/package vì có 240 GB trống, vượt kế hoạch giả định 200 GB với 40 GB còn lại; điều đó không tự chứng minh hiệu năng hoặc toolchain đạt. B là máy target kiểm tra bản độc lập, chưa đủ dữ kiện để cam kết chạy tốt. Cần bổ sung phiên bản OS/driver, compiler/SDK thực được chọn trên A và nhu cầu runtime của bộ tệp trên B. Các cổng A mở Editor → A build C++ → A package Windows → B chạy, điều khiển và thoát đều cần chứng cứ riêng; thất bại ở cổng nào ghi FAIL ở cổng đó và NOT TESTED cho cổng chưa chạy. B thiếu prerequisite thì ghi lỗi, đối chiếu gói prerequisite và cách phân phối theo tài liệu Epic, cài thành phần được phép rồi thử lại cả bộ tệp; không lấy PASS trên A làm PASS trên B. RAM/VRAM của B thấp hơn mốc khuyến nghị cho Editor không phải kết luận chắc chắn về game độc lập vì phạm vi sử dụng khác nhau. Với phần tự làm thêm, đối chiếu log compiler/SDK, thư mục đầu ra và chạy khi Editor đã đóng; chưa thử vẫn giữ NOT TESTED.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao dung lượng VRAM không được cộng với RAM hệ thống rồi dùng tổng đó để đối chiếu hai yêu cầu riêng?
2. Tại sao tham số phiên bản trong URL vẫn chưa đủ để chép mọi dòng trên trang vào bảng công cụ của dự án?
3. Việc Live Coding thành công khác gì với phép build đầy đủ khi Editor đã đóng trong bài thử môi trường?
4. Vì sao một bộ redistributable giúp máy chơi chạy game nhưng không chứng minh máy đó có compiler để dựng lại project?
5. Nếu chỉ đổi target từ Windows sang Android, kết quả nào đã có vẫn hữu ích và kết luận nào phải kiểm chứng lại?
6. Nếu lỗi biến mất sau khi đổi cùng lúc driver, SDK và engine, vì sao chưa thể ghi nguyên nhân là SDK?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

**Câu 1:** hai loại bộ nhớ có vai trò và cách cấp phát khác nhau; tổng dung lượng không bảo đảm mỗi tài nguyên đạt nhu cầu riêng. Với GPU chia sẻ, phải đọc đúng phân loại của hệ thống thay vì giả định đó là VRAM chuyên dụng.

**Câu 2:** trang có thể chứa phần Current đã chuyển sang nhánh khác; phải đối chiếu tiêu đề và dòng lịch sử đúng phiên bản. Bảng engine đã chọn và hồ sơ thay đổi mới xác định được dữ kiện nào áp dụng.

**Câu 3:** Live Coding phục vụ vòng lặp sửa mã trong môi trường Editor đang chạy; nó không thay thế chứng cứ build đầy đủ target đã chọn sau khi đóng Editor. Phép thử tách biệt giúp giảm phụ thuộc vào trạng thái phiên làm việc và vẫn không tự chứng minh packaging.

**Câu 4:** redistributable cung cấp thành phần chạy cần thiết, còn compiler/linker và SDK phục vụ xây dựng mã nguồn. Chạy được ứng dụng là chứng cứ runtime, không phải chứng cứ build.

**Câu 5:** hồ sơ host và kết quả Windows vẫn hữu ích như lịch sử/baseline, nhưng Android cần đối chiếu bộ công cụ của nhánh engine, đóng gói Android và thử trên thiết bị phù hợp. Không được chuyển nhãn Windows PASS thành Android PASS.

**Câu 6:** ba biến đã đổi đồng thời nên không tách được tác động của từng biến. Ghi đúng “hết lỗi sau tổ hợp thay đổi”, lưu hồ sơ trước/sau và kiểm tra từng giả thuyết trong môi trường được phép trước khi kết luận nguyên nhân.

</details>

## 13. Checklist nghiệm thu môi trường

- [ ] Hồ sơ ghi rõ host, kiến trúc, target và loại công việc đang nghiệm thu.
- [ ] Yêu cầu khuyến nghị và yêu cầu riêng của tính năng render được ghi tách biệt, có nguồn đúng phiên bản.
- [ ] RAM, VRAM chuyên dụng/chia sẻ và dung lượng ổ đĩa được ghi đúng loại, không cộng thay cho nhau.
- [ ] Ngân sách có engine, toolchain, project, cache, bản đóng gói và dự phòng; chỗ trống đã được so với tổng.
- [ ] Engine/hotfix, IDE, compiler, SDK và driver có phiên bản hoặc ghi rõ chưa xác minh.
- [ ] Cổng build C++ có log target, compiler/SDK được chọn và kết quả, không chỉ ảnh IDE.
- [ ] Cổng package có cấu hình, target và thư mục bộ tệp đầu ra đầy đủ, tách khỏi nguồn.
- [ ] Cổng chạy ngoài Editor đã kiểm tra đúng map, điều khiển và thoát; nếu chưa chạy thì ghi NOT TESTED.
- [ ] Mỗi FAIL có lỗi gốc và hành động kế tiếp; các nền tảng/chế độ chưa thử không được ghi PASS.
- [ ] Hồ sơ chia sẻ đã loại bí mật và thông tin cá nhân không cần thiết; dữ liệu mô phỏng không được dùng làm log thật.

**Điều cần nhớ:** một môi trường tốt không phải môi trường cài nhiều nhất. Đó là môi trường đủ cho mục tiêu, có phiên bản rõ ràng, phép thử lặp lại được và giới hạn được nói chính xác.

## Tài liệu tham khảo

Các liên kết dưới đây dùng nhánh 5.6 làm ví dụ học tập; khi dự án đổi engine phải tra lại phiên bản tương ứng.

1. [Epic: Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6) — Tra cấu hình khuyến nghị của host Windows, prerequisites và yêu cầu riêng của tính năng render; không dùng cấu hình khuyến nghị như bảo đảm hiệu năng mọi game.
2. [Epic: Setting Up Visual Studio](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine?application_version=5.6) — Tra bảng tương thích UE–Visual Studio, MSVC và Windows SDK, cùng thành phần cài đặt cho project C++.
3. [Epic: Android Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/android-development-requirements-for-unreal-engine?application_version=5.6) — Tra đúng dòng lịch sử Android theo engine để phân biệt SDK, NDK và các thành phần Android; không suy ra yêu cầu cửa hàng hiện hành.
4. [Epic: macOS Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine?application_version=5.6) — Tra quan hệ phiên bản macOS, Xcode và kiến trúc/tính năng khi chọn host macOS.
5. [Epic: Linux Development Requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/linux-development-requirements-for-unreal-engine?application_version=5.6) — Tra compiler/toolchain theo nhánh engine và phân biệt native build với cross-compile cho Linux.
6. [Epic: Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6) — Tra build–cook–stage–package, Game Default Map, cấu hình Development và cách chạy bộ tệp độc lập.
