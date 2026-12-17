# Phân biệt Unreal Editor, engine runtime và các công cụ xây dựng dự án

> **Trọng tâm:** phân biệt môi trường biên soạn Unreal Editor, các hệ thống runtime thực thi trò chơi và pipeline tạo bộ phân phối. **Nguyên tắc cốt lõi:** mỗi kết luận phải gắn với đúng đầu vào, đầu ra và môi trường đã kiểm tra; thành công trong Editor không thay bằng chứng từ ứng dụng đóng gói.

## Mục tiêu học tập

- Phân loại thao tác biên soạn, thực thi runtime và xây dựng dự án bằng đầu ra trực tiếp của từng thao tác.
- Phân biệt trách nhiệm của UBT, UHT, compiler/linker và UAT khi đọc một quy trình build.
- Ghi chính xác target, configuration và platform để không đánh đồng Editor target với Game target.
- Tạo một Blueprint quay khối, đưa cùng dữ liệu đã lưu qua PIE và bản đóng gói Development, rồi ghi bằng chứng riêng cho mỗi vòng.
- Khoanh vùng lỗi map, nội dung, dependency hoặc bản dựng cũ mà không suy diễn thành công hay xóa dữ liệu hàng loạt.

Trong một dự án Unreal Engine, cửa sổ dùng để dựng màn chơi, chương trình chạy trò chơi và hệ thống tạo bản dựng không phải là một thứ. Chúng chia sẻ công nghệ của engine nhưng có trách nhiệm và đầu ra khác nhau. Không phân biệt các vai trò dễ dẫn đến ba kết luận sai: bấm Play tức là đã có bản phát hành, bấm Build trong IDE tức là đã đóng gói, hoặc chạy thành công trong Editor tức là người chơi cũng chạy được.

Bài học thuộc nền tảng phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Mục tiêu là đọc đúng quy trình từ nội dung dự án đến ứng dụng trên nền tảng đích, chưa đi sâu vào Gameplay Framework hay tối ưu đồ họa.

## 1. Ba câu hỏi để phân loại mọi thao tác

Khi gặp một nút, tệp hoặc lỗi, hãy hỏi:

1. **Tôi đang tạo hoặc chỉnh sửa thứ gì?** Bố trí Actor, sửa Blueprint, tạo Niagara System hoặc chỉnh Animation Blueprint là công việc biên soạn nội dung.
2. **Thứ gì đang thực thi hành vi trò chơi?** Khi nhân vật nhận input, Component cập nhật, thế giới được render hoặc hiệu ứng được phát, các hệ thống runtime đang hoạt động.
3. **Tôi đang biến đầu vào thành sản phẩm nào?** Biên dịch mã, xử lý asset cho nền tảng đích hoặc gom tệp phân phối là công việc của pipeline xây dựng.

Một thao tác có thể nối nhiều vai trò. Chọn đóng gói trong giao diện Editor có thể kích hoạt công cụ xây dựng ở phía sau. Người dùng nhìn thấy Editor không có nghĩa Editor thay thế mọi công cụ.

Sau bài này, người học cần giải thích được ai chịu trách nhiệm ở từng bước, bằng chứng nào cho thấy bước đó hoàn thành, và vì sao bằng chứng ở bước trước chưa chứng minh bước sau.

## 2. Unreal Editor: môi trường biên soạn

Unreal Editor là ứng dụng phục vụ phát triển. Level Editor hỗ trợ dựng màn chơi; các trình biên tập chuyên biệt hỗ trợ những loại nội dung khác nhau.

| Thành phần | Vai trò khi làm việc | Không nên nhầm với |
|---|---|---|
| Level Viewport | Quan sát và thao tác nội dung level | Màn hình bản game đã đóng gói |
| Outliner | Xem và chọn Actor trong level | Danh sách toàn bộ asset dự án |
| Details | Chỉnh thuộc tính đối tượng được chọn | Giá trị mặc định của mọi đối tượng cùng loại |
| Content Browser/Content Drawer | Tìm và mở asset dự án | Thư mục đầu ra phát hành |
| Output Log | Xem thông điệp khi thao tác hoặc chạy | Chứng nhận mọi bước đều thành công |

Đặt một Actor đèn và đổi cường độ ánh sáng là biên soạn. Mở Blueprint của một cửa để nối node cũng là biên soạn. Chỉnh Niagara hoặc hoạt ảnh là tạo nội dung sẽ được các hệ thống runtime sử dụng. Xem [Unreal Editor Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-interface).

### 2.1. Phân biệt asset, instance và trạng thái đang chạy

Ví dụ học tập: asset `BP_DisplayCube` mô tả một khối trang trí, được đặt hai lần trong level `L_ToolBoundary`.

- Asset là định nghĩa có thể tái sử dụng.
- Mỗi instance trong level có vị trí và các giá trị riêng được cấu hình.
- Thế giới đang chơi có trạng thái hiện tại, chẳng hạn khối đã quay đến góc nào.

Giá trị nhìn thấy trong phiên chạy không mặc nhiên trở thành dữ liệu tác giả đã lưu. Khi thử thay thuộc tính lúc Play, cần xác định mình đang thay bản nào và thay đổi có được lưu hay không. Đừng sử dụng một phiên chạy đúng nhưng dữ liệu chưa lưu làm căn cứ cho bản dựng tiếp theo.

### 2.2. Công cụ tác giả khác tính năng người chơi

Giả sử một nút trong Editor tự sắp xếp 30 khối trang trí. Nút phục vụ tác giả màn chơi. Sau khi lưu bố trí, game cần dữ liệu đã tạo, không cần người chơi mở công cụ sắp xếp.

Ngược lại, hành vi tương tác với khối phải thuộc logic chạy game. Nếu tương tác chỉ đúng khi một tiện ích Editor đang mở, ta cần xem lại ranh giới thiết kế.

Phép thử hữu ích là hỏi: “Nếu không mở Editor, tính năng này có còn cần cho người chơi không?” Câu hỏi không thay thế kiểm tra dependency, nhưng giúp phân biệt mục đích ngay từ đầu.

## 3. Engine runtime: phần thực thi trải nghiệm

Trong bài này, **engine runtime** là các hệ thống engine được sử dụng lúc trò chơi thực thi: thế giới, vòng cập nhật, đối tượng gameplay, render, âm thanh và chức năng mà dự án cần. Không nên hiểu runtime là một tệp duy nhất có tên “Runtime.exe”.

Runtime có thể hoạt động:

- Trong phiên thử nghiệm do Editor khởi tạo.
- Trong chế độ chạy phục vụ phát triển.
- Trong ứng dụng đóng gói cho nền tảng đích.

Vì vậy, **runtime đang hoạt động** và **đã có bản phân phối độc lập** là hai phát biểu khác nhau. PIE cho phép thử game mà chưa tạo ứng dụng độc lập; Epic cũng phân biệt cách chạy game chưa cook trong môi trường phát triển. Xem [Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine) và [Running Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/running-unreal-engine).

### 3.1. Không phải hai engine không liên quan

```text
Môi trường phát triển
└── Unreal Editor
    ├── Biên soạn level, asset và logic
    └── Khởi tạo phiên thử
        └── Các hệ thống runtime

Sản phẩm cho người chơi
└── Mã trò chơi + phần engine cần thiết + nội dung cho nền tảng đích
    └── Các hệ thống runtime
```

Sơ đồ mô tả vai trò, không khẳng định mọi cấu hình có cùng bố trí tệp hoặc cách liên kết thư viện.

Bởi Editor có thể chạy gameplay, người mới dễ nghĩ toàn bộ Editor phải đi cùng game. Điều đó không đúng với bản game độc lập thông thường. Nhưng cũng không có nghĩa có thể tham chiếu tùy ý API chỉ dành cho Editor trong mã runtime rồi trông chờ công cụ tự sửa kiến trúc.

### 3.2. Một chức năng có thể cần tách đôi

| Yêu cầu | Phần biên soạn | Phần runtime |
|---|---|---|
| Khối trang trí | Chọn mesh, cấu hình tốc độ | Cập nhật chuyển động |
| Bố trí đèn | Công cụ tạo vị trí và thông số | Dùng dữ liệu đèn đã tạo |
| Hiệu ứng Niagara | Chỉnh asset hiệu ứng | Phát hiệu ứng trong tình huống game |
| Hoạt ảnh | Chỉnh nội dung, thiết lập | Đánh giá và thể hiện khi chạy |

Bảng giúp phân loại trách nhiệm, không mô tả chi tiết cách triển khai những hệ thống này. Với mỗi hàng, hãy xác định dữ liệu đã lưu nào nối hai phần.

## 4. Chạy trong Editor không đồng nghĩa kiểm tra bản đóng gói

### 4.1. PIE và SIE dành cho vòng lặp nhanh

**Play In Editor (PIE)** hỗ trợ thử gameplay nhanh. **Simulate In Editor (SIE)** hỗ trợ quan sát mô phỏng. Cách tạo player, camera và khả năng chuyển chế độ phụ thuộc thiết lập phiên thử, không nên suy một chế độ thành quy tắc của mọi chế độ.

Thay đổi đối tượng trong phiên chạy không được lưu về dữ liệu biên soạn theo mặc định. Cần dừng và kiểm tra đúng đối tượng đã lưu trước khi đóng gói. Xem [Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine).

PIE trả lời tốt câu hỏi hẹp: khối có quay không, sự kiện có xảy ra không, giá trị đang là bao nhiêu? Nó chưa trả lời trọn vẹn: bộ tệp nào được gửi cho người chơi, map khởi động nào được dùng, nội dung nào đã đi vào bản cook?

### 4.2. Cửa sổ riêng chưa phải bằng chứng phân phối

Standalone Game khởi chạy từ Editor vẫn là một cách thử trong quy trình phát triển. Tên chế độ, cửa sổ riêng hay tiến trình riêng không tự chứng minh cook/package đã được kiểm tra. Các lựa chọn Play và tiến trình còn phụ thuộc thiết lập. Xem [Play In Editor Settings](https://dev.epicgames.com/documentation/unreal-engine/play-in-editor-settings-in-unreal-engine?lang=en-US).

Để phân biệt, ghi rõ:

1. Thao tác hoặc lệnh nào tạo ra đầu ra?
2. Đầu ra nằm ở đâu?
3. Đang mở ứng dụng từ đầu ra đó hay vẫn mở dự án nguồn?
4. Lần thử có dựa vào Editor hoặc tệp chỉ có trên máy phát triển không?

Đóng Editor rồi chạy đầu ra mới là một phép thử có ích, nhưng vẫn chưa tương đương kiểm thử đầy đủ trên máy sạch hoặc mọi thiết bị đích.

## 5. Bản đồ các công cụ xây dựng

| Công cụ/thành phần | Trách nhiệm chính | Không thay thế |
|---|---|---|
| IDE/trình soạn mã | Viết, điều hướng, debug mã; kích hoạt build | Quy tắc dependency Unreal |
| UnrealBuildTool, UBT | Điều phối build theo target, platform, configuration và module | Công cụ dựng level |
| UnrealHeaderTool, UHT | Phân tích metadata header và sinh mã UObject | Compiler của toàn bộ C++ |
| Compiler/linker C++ | Biên dịch và liên kết mã theo toolchain | Quy tắc cook asset |
| Unreal Automation Tool, UAT | Tự động hóa tác vụ như BuildCookRun | Ứng dụng của người chơi |
| Cook | Chuẩn bị nội dung cho nền tảng chạy | Sao chép nguyên thư mục Content |
| Stage/package | Tập hợp và chuẩn bị bộ phân phối | Chỉ tạo một executable |

Đây là bản đồ trách nhiệm, không phải khẳng định mỗi công cụ luôn xuất hiện thành một tiến trình riêng. Xem [UBT](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine), [UHT](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine) và [Build Operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine).

### Sơ đồ đường đi của đầu vào và bằng chứng

```mermaid
flowchart TD
    SRC["Dữ liệu và mã dự án đã lưu"] --> ED["Unreal Editor: biên soạn và cấu hình"]
    ED -->|Play| PIE["Runtime trong PIE: thử hành vi"]
    ED -->|Yêu cầu đóng gói| UAT["UAT: điều phối tác vụ"]
    SRC -->|Mã C++ nếu có| UBT["UBT: áp dụng quy tắc build"]
    UBT -->|Header có metadata| UHT["UHT: sinh mã UObject"]
    UHT --> CPP["Compiler và linker C++"]
    CPP --> BIN["Binary cho target đã chọn"]
    SRC -->|Asset và map được chọn| COOK["Cook nội dung cho platform"]
    BIN --> STAGE["Stage: tập hợp đầu ra"]
    COOK --> STAGE
    STAGE --> PKG["Package: chuẩn bị bộ phân phối"]
    PKG --> OUT["Bộ tệp đầu ra của lần dựng"]
    OUT --> RUN["Chạy ứng dụng từ đầu ra mới"]
    UAT -. Điều phối build .-> UBT
    UAT -. Điều phối cook .-> COOK
    UAT -. Điều phối stage .-> STAGE
    UAT -. Điều phối package .-> PKG
```

Sơ đồ có hai nhánh kiểm chứng: PIE chạy từ môi trường phát triển; nhánh đóng gói tạo đầu ra riêng để chạy. Đường UBT → UHT → compiler minh họa việc xây dựng mã C++ có metadata, không bắt người học tự viết C++ cho bài thực hành Blueprint-only. Các mũi tên nét đứt chỉ quyền điều phối, không phải dữ liệu đầu ra; log vẫn cần xác nhận bước thật sự đã chạy. Đối chiếu trách nhiệm trong [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine) và [Packaging Your Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project).

### 5.1. UBT khác IDE

UBT sử dụng quy tắc xây dựng Unreal. `*.Build.cs` mô tả quy tắc và dependency của module; `*.Target.cs` mô tả target. Solution IDE thuận tiện để viết mã nhưng không thay các quy tắc này. Sửa dependency riêng trong solution không phải cách cấu hình dependency UE bền vững. Xem [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules).

Cây thư mục minh họa:

```text
ToolBoundaryDemo/
├── ToolBoundaryDemo.uproject
├── Content/
│   └── Maps/
│       └── L_ToolBoundary.umap
└── Source/
    ├── ToolBoundaryDemo.Target.cs
    ├── ToolBoundaryDemoEditor.Target.cs
    └── ToolBoundaryDemo/
        ├── ToolBoundaryDemo.Build.cs
        ├── Public/
        └── Private/
```

Đây không phải dự án tối thiểu đầy đủ để chép và build. Nó cho thấy target và module được mô tả riêng. Tên phải khớp dự án thực tế; dự án Blueprint-only chưa thêm C++ không nhất thiết có cây Source này.

### 5.2. UHT không thay compiler

Khi xử lý C++ phản chiếu của Unreal, UBT gọi UHT để phân tích header có metadata và sinh mã; sau đó compiler C++ biên dịch kết quả cần thiết. Người phát triển thường không cần tự chạy UHT riêng trong vòng lặp hàng ngày. Xem [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine).

Biết thứ tự giúp đọc lỗi:

- Lỗi phân tích metadata: xem khai báo liên quan trước.
- Lỗi compiler: xem cú pháp, kiểu, include và API trong đúng ngữ cảnh.
- Lỗi linker: xem định nghĩa, dependency và symbol được yêu cầu.

Không phải lỗi nào kết thúc bằng “build failed” cũng có cùng nguyên nhân. Dòng tổng kết thất bại chỉ cho biết chuỗi chưa đạt, không chỉ ra chính xác bước sai.

### 5.3. UAT điều phối chuỗi lớn hơn

UAT cung cấp tác vụ tự động hóa; `BuildCookRun` có thể điều phối build, cook, stage, package và tùy lựa chọn cả deploy/run. Quy trình có thể kích hoạt qua Editor hoặc dòng lệnh. Cần ghi rõ nền tảng, cấu hình và dự án thay vì chỉ nói “đã bấm đóng gói”. Xem [Build Operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine).

Ví dụ PowerShell dưới đây chỉ để nhận diện tham số. **Chưa thực thi, không bảo đảm dùng nguyên văn cho mọi dự án.**

```powershell
$UE = "C:\UE\UE_5_x"
$Project = "D:\Projects\ToolBoundaryDemo\ToolBoundaryDemo.uproject"
$Output = "D:\Builds\ToolBoundaryDemo\Win64-Development"

& "$UE\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun `
  "-project=$Project" `
  -platform=Win64 `
  -clientconfig=Development `
  -build -cook -stage -pak -package -archive `
  "-archivedirectory=$Output"
```

Trước khi chạy, thay đường dẫn và kiểm tra phiên bản UE, SDK/toolchain, nền tảng, quyền ghi đầu ra và thiết lập dự án. `-pak` là lựa chọn của ví dụ, không phải cam kết mọi dự án UE dùng cùng định dạng phân phối. Không thêm dấu cách sau ký tự nối dòng PowerShell.

Thư mục đã tồn tại từ lần trước không chứng minh lệnh mới thành công. Phải đối chiếu log, thời điểm tạo bản và kết quả chạy chính đầu ra mới.

## 6. Target, configuration và platform là ba trục khác nhau

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| Target | Đang xây dựng loại ứng dụng nào? | Game, Editor; Client/Server nếu dự án có target tương ứng |
| Configuration | Mục đích tối ưu/debug là gì? | Development, DebugGame, Shipping |
| Platform | Ứng dụng dành cho nền tảng nào? | Win64 hoặc nền tảng đã chuẩn bị khác |

`Development Editor` và `Development` cho Game không đồng nghĩa. Một bản phục vụ Editor không phải bản game chỉ được đổi tên.

Shipping hướng đến phân phối và loại bỏ những công cụ chẩn đoán nhất định theo cấu hình thông thường. Không nên kết luận “Shipping tuyệt đối không có debug symbols”; việc sinh/cung cấp symbol còn tùy cách build và thiết lập. Các configuration có sẵn cũng tùy cách cài engine và target. Xem [Build Configurations Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine).

Khi báo lỗi, nên viết “Game / Win64 / Development, đóng gói dự án X”. Nếu đồng đội nói Editor chạy được nhưng Game không build, hãy kiểm tra khác biệt target thay vì kết luận engine hỏng.

## 7. Build, cook, stage và package biến đổi những gì?

### 7.1. Build mã

Đầu vào chính là mã và quy tắc xây dựng; đầu ra là binary phù hợp target/platform/configuration. Không tự viết C++ không có nghĩa dự án không cần binary engine/plugin phù hợp để chạy.

### 7.2. Cook nội dung

Cook chuẩn bị asset và map cho nền tảng đích. “Asset có trong Content Browser” chưa chứng minh nó có trong bản phân phối. Cần kiểm tra lựa chọn map, tham chiếu và quy tắc cook của dự án.

### 7.3. Stage, package, deploy và run

Stage tập hợp mã đã build và nội dung đã cook vào khu vực chuẩn bị. Package tạo bộ tệp phân phối theo nền tảng. Có thể tiếp tục deploy sang thiết bị và run để kiểm tra. Không lấy riêng executable rồi mặc định dữ liệu đi kèm là không cần.

Đây là mô hình Epic mô tả trong [Packaging Your Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project). Bài học không áp đặt một cấu trúc thư mục đầu ra duy nhất.

### 7.4. Các nút cùng tên không có cùng ý nghĩa

Có nhiều công việc khác nhau:

- Compile một Blueprint.
- Build mã C++ cho một target.
- Thực hiện tác vụ xây dựng nội dung trong Editor.
- Chạy pipeline đóng gói.

Đừng suy nghĩa chỉ từ chữ Compile/Build. Bổ sung đối tượng và đầu ra: “Compile BP_DisplayCube”, “build Editor target”, “package Game cho Win64”. Thành công ở một thao tác không tự bao hàm các thao tác còn lại.

## 8. Ranh giới module: runtime không kéo ngược công cụ Editor

Module có thể chứa chức năng runtime hoặc công cụ Editor. Các loại `Runtime` và `Editor` phục vụ những ngữ cảnh khác nhau; dependency phải phản ánh ranh giới đó. Xem [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules).

Thiết kế giả định:

```text
ToolBoundaryDemoEditor
    └── phụ thuộc ToolBoundaryDemo
          └── dữ liệu và hành vi trong game

ToolBoundaryDemo
    └── không phụ thuộc ToolBoundaryDemoEditor
```

Công cụ tác giả có thể cần hiểu dữ liệu gameplay. Nhưng hành vi người chơi không nên bắt buộc tải công cụ tác giả.

Ví dụ:

1. `DisplayLayoutData` mô tả vị trí các khối.
2. Công cụ Editor giúp tạo dữ liệu bố trí.
3. Game đọc dữ liệu đã tạo, không gọi công cụ Editor để tạo lại mỗi lần mở game.

Nếu mã gameplay dùng API chỉ dành cho Editor, đừng chỉ đổi tên module hoặc bao toàn bộ logic bằng điều kiện biên dịch. Trước hết xác định phần nào thật sự cần lúc chạy, phần nào xử lý được trước khi phát hành. Điều kiện biên dịch không thay cho thiết kế trách nhiệm.

Sơ đồ mới là mô hình tổ chức, chưa phải hướng dẫn tạo module hoàn chỉnh. Triển khai thật còn cần khai báo module, quy tắc build và target tương thích.

## 9. Sản phẩm mẫu: đưa một level nhỏ qua ba môi trường

### 9.1. Bối cảnh và sản phẩm

Tạo dự án học tập `ToolBoundaryDemo` từ template đơn giản tương thích bản UE đã cài. Đích đầu tiên là Windows 64-bit. Giữ cùng bản engine và máy phát triển khi so sánh lần đầu để giảm biến số.

Sản phẩm gồm:

- Level đã lưu `L_ToolBoundary`, có sàn, player/camera phù hợp template và một khối trang trí.
- `BP_DisplayCube` quay khi chơi, dùng logic Blueprint đơn giản. Bài này không yêu cầu thêm C++.
- Một bản đóng gói Development vào thư mục riêng.
- Nhật ký ghi môi trường, đầu vào, đầu ra và kết quả thật.

Mục tiêu không phải đồ họa đẹp mà là phân biệt tài liệu nguồn, môi trường thực thi và bộ phân phối.

### 9.2. Vòng A: dữ liệu biên soạn

1. Đặt Actor và khối trong level.
2. Lưu asset và level.
3. Ghi tên level, tên asset và một giá trị nhận diện, chẳng hạn tốc độ quay 30 độ/giây.
4. Đóng rồi mở lại level để kiểm tra dữ liệu đã lưu.

**Mong đợi:** bố trí và thuộc tính biên soạn còn đúng. Chưa được kết luận hành vi runtime đúng chỉ vì viewport trông đúng.

### 9.3. Vòng B: hành vi runtime trong PIE

1. Bắt đầu Play theo thiết lập template.
2. Quan sát khối có quay trong khoảng thử.
3. Dừng Play.
4. Ghi điều thực sự thấy và chế độ Play cụ thể.

**Mong đợi:** logic quay thực thi trong phiên thử đó. Chưa được kết luận đã kiểm tra bộ tệp phân phối.

Để thay một giá trị cho bản tiếp theo, chỉnh dữ liệu tác giả và lưu. Nếu chỉ đổi trên instance trong lúc Play, phải kiểm tra lại sau khi dừng.

### 9.4. Vòng C: đầu ra chạy không dựa vào Editor

1. Chọn đúng map khởi động cho game theo Project Settings của phiên bản đang dùng.
2. Xác định platform và Development.
3. Đóng gói vào thư mục riêng cho lần thử.
4. Kiểm tra log, không chỉ sự tồn tại của thư mục.
5. Đóng Editor.
6. Chạy ứng dụng từ bộ đầu ra vừa tạo, giữ các tệp đi kèm cần thiết.
7. Kiểm tra map và hành vi quay.
8. Ghi lỗi nếu có; không thay quan sát bằng mong đợi.

**Mong đợi:** chính đầu ra mới mở đúng level và chạy hành vi trong môi trường thử. Kết luận này hẹp hơn “sẵn sàng phát hành cho mọi người chơi”.

Các bước thực hành chưa được thực thi trong tài liệu. “Mong đợi” là tiêu chí người học tự kiểm tra, không phải kết quả đo đã có.

### 9.5. Nhật ký không điền sẵn kết quả

| Lần thử | Môi trường | Thứ được mở | Quan sát | Kết luận được phép |
|---|---|---|---|---|
| A | Editor, chưa Play | Level nguồn đã lưu | Người học ghi | Dữ liệu đã/chưa lưu đúng |
| B | PIE, ghi rõ tùy chọn | Dự án và level nguồn | Người học ghi | Hành vi đã/chưa chạy trong PIE |
| C | Game đóng gói Development | Đường dẫn đầu ra mới | Người học ghi | Bản cụ thể đã/chưa chạy ở máy thử |
| D | Máy/thiết bị đích khác nếu có | Cùng bộ phân phối | Người học ghi | Bằng chứng bổ sung về triển khai |

### 9.6. Vì sao dùng một khối và một level?

Một cảnh đơn giản giảm số biến. Không thêm multiplayer, dữ liệu người chơi, plugin đặc biệt hoặc asset tải động trong vòng đầu. Khi đầu ra khác PIE, ta ít khả năng phải điều tra hơn game lớn.

Development được chọn cho vòng học đầu, không phải bằng chứng đủ điều kiện phát hành. Khi đã hiểu đường đi của dữ liệu, mới mở rộng sang cấu hình phát hành và thiết bị khác.

### 9.7. Blueprint hoàn chỉnh cho khối quay

Để sản phẩm không chỉ là yêu cầu “làm khối quay”, dùng cấu hình và toàn bộ luồng sau. Đây là chương trình Blueprint để người học tự dựng trong dự án tương thích, **chưa phải tuyên bố đã chạy Unreal trong tài liệu**.

| Đối tượng | Cấu hình đầu vào |
|---|---|
| Blueprint Class | Actor, tên `BP_DisplayCube` |
| Component `DisplayMesh` | Static Mesh Component, đặt làm root; chọn mesh Cube có sẵn từ nội dung engine/template hoặc một mesh khối hộp hiện hữu |
| `DisplayMesh` | Mobility = Movable; Simulate Physics = false; Scale = 1 ở cả ba trục |
| Biến `RotationRate` | Float, giá trị mặc định 30; đơn vị độ/giây |
| Actor trong level | Đặt trên sàn, đủ cao để thấy khối, không bị che bởi camera; không đổi giá trị chỉ trong phiên Play |
| Actor tick | Bật tick cho Actor; Compile rồi Save Blueprint và level |

Trong Event Graph, tạo và nối **toàn bộ** các chân sau:

```text
Event Tick
  Exec --------------------------> Add Actor Local Rotation.Exec
  Delta Seconds --> Multiply (Float x Float).A
RotationRate ----> Multiply (Float x Float).B
Multiply.Result -> Make Rotator.Yaw
                   Make Rotator.Roll  = 0
                   Make Rotator.Pitch = 0
Make Rotator.Return Value -------> Add Actor Local Rotation.Delta Rotation
Self ---------------------------> Add Actor Local Rotation.Target
                                  Sweep = false
                                  Teleport = false
```

Không cần nối luồng thực thi cho `Multiply` và `Make Rotator` vì đó là node tính giá trị. Phép nhân dùng thời gian của frame: với `RotationRate = 30` và frame có `Delta Seconds = 0.02`, độ tăng yaw mong đợi của frame đó là `0.6` độ, không phải 30 độ mỗi frame. Tên hiển thị node nhân có thể thay đổi theo phiên bản; chọn phép nhân hai Float. Tra chân thời gian tại [Event Tick](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/AddEvent/EventTick?lang=en-US) và ý nghĩa phép xoay tại [AddActorLocalRotation](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/AActor/AddActorLocalRotation?lang=en-US).

Lưu `L_ToolBoundary`, chọn nó làm Game Default Map và bảo đảm map được đưa vào cook của lần đóng gói. Thực hiện đúng vòng A → B → C ở trên. Đầu ra hoàn chỉnh của ví dụ là Blueprint đã Compile/Save, level đã lưu, bộ tệp Development cho Win64 và nhật ký ba vòng; thiếu một đầu ra thì chưa nghiệm thu sản phẩm mẫu.

### 9.8. Tiêu chí nghiệm thu và lý do thiết kế

| Mã | Given | When | Then: bằng chứng cần ghi |
|---|---|---|---|
| AC1 | Blueprint có `RotationRate = 30`, level đã lưu | Mở lại level ngoài Play | Ghi được đúng instance, giá trị 30 và bố trí đã lưu |
| AC2 | Cùng level và instance từ AC1 | Chạy PIE rồi dừng | Ghi chế độ Play và quan sát khối quay; không gán kết luận package |
| AC3 | Game / Win64 / Development, map đã chọn để cook | Đóng gói vào thư mục riêng | Log của lần này xác nhận chuỗi hoàn tất; ghi đúng đường dẫn bộ đầu ra |
| AC4 | Bộ đầu ra từ AC3, Editor đã đóng | Mở ứng dụng từ chính bộ đầu ra | Quan sát đúng level và khối quay; ghi máy thử và giới hạn chưa thử máy khác |
| AC5 | Một bước thất bại hoặc chưa chạy | Hoàn thành nhật ký | Đánh dấu bước đó thất bại/chưa thực thi, giữ log; không suy pass từ bước khác |

Ba quyết định thiết kế cần giải thích khi bàn giao:

1. **Nhân tốc độ với Delta Seconds:** tách đơn vị độ/giây khỏi số frame; tránh lỗi tốc độ phụ thuộc frame do cộng cố định 30 độ mỗi tick.
2. **Chỉ dùng một level và một Blueprint:** giảm biến số giữa môi trường biên soạn, PIE và Game; chưa cần plugin hoặc module Editor mới để học ranh giới công cụ.
3. **Chọn Development và đầu ra riêng từng lần:** thuận tiện quan sát lỗi, tránh mở nhầm bộ tệp cũ; không gọi đây là cấu hình đủ điều kiện phát hành.

**Nhánh biên:** nếu khối quay trong PIE nhưng game đóng gói mở level khác, chưa sửa thuật toán quay. Trước hết so đường dẫn ứng dụng với nhật ký AC3, kiểm tra Game Default Map, dữ liệu đã lưu và map có trong cook; nếu log cook lỗi thì dừng nghiệm thu tại AC3. Chỉ chạy lại AC4 sau khi có bộ đầu ra mới hợp lệ. Nếu không có SDK/toolchain hoặc không thể mở Unreal, nộp cấu hình/graph và kế hoạch kiểm tra nhưng ghi “chưa thực thi”, không nộp nhật ký pass giả.

## 10. Chẩn đoán theo bằng chứng

| Hiện tượng giả định | Điều chưa chứng minh | Kiểm tra hẹp đầu tiên |
|---|---|---|
| IDE build thành công nhưng chưa có bản phân phối | Có thể chỉ build Editor target | Đọc target/configuration và tác vụ đã chạy |
| PIE đúng, game đóng gói mở sai level | Hai lần chưa chắc dùng cùng map | Đối chiếu map đã lưu và cấu hình khởi động |
| Có cửa sổ game riêng nhưng chưa có đầu ra package | Có thể chỉ là chế độ thử phát triển | Ghi cách khởi chạy và vị trí binary |
| Plugin dùng được trong Editor nhưng Game build lỗi | Có thể khác module/target hoặc hỗ trợ platform | Đọc lỗi đầu tiên liên quan plugin |
| Nội dung thấy ở Editor nhưng thiếu trong game | Asset nguồn chưa chứng minh đã cook | Kiểm tra log cook và quy tắc đưa nội dung vào |
| Gửi executable nhưng máy khác không chạy | Chưa chứng minh đủ bộ phân phối/điều kiện chạy | Đối chiếu toàn bộ đầu ra và yêu cầu nền tảng |
| Ứng dụng vẫn có hành vi cũ | Có thể mở nhầm bản hoặc chưa lưu thay đổi | Đối chiếu đường dẫn, thời điểm và dấu hiệu bản dựng |

Đây là hướng khoanh vùng, không phải chẩn đoán chắc chắn. Mở sai level còn có thể do logic chuyển level; hãy kiểm tra giả thuyết nhỏ trước.

### 10.1. Báo cáo lỗi tốt hơn “Packaging failed”

Dòng tổng kết chưa đủ. Ghi thêm:

```text
Mục tiêu: Game / Win64 / Development
Cách khởi chạy: đóng gói từ Editor hoặc lệnh đã dùng
Đầu ra mong đợi: thư mục riêng của lần thử
Bước được log xác nhận hoàn thành: người học ghi
Lỗi đầu tiên có ngữ cảnh: trích đoạn ngắn
Bước chưa hoàn thành: người học ghi
Đã chạy đầu ra mới hay chưa: có / không
```

Không xóa dữ liệu hoặc thay hàng loạt SDK chỉ vì dòng tổng kết. Cần biết chuỗi thất bại ở mã, nội dung, stage hay môi trường trước.

### 10.2. Phân biệt quan sát và suy luận

“Thư mục đầu ra có tệp” là quan sát. “Đóng gói thành công” là kết luận cần thêm log và kiểm tra đúng lần chạy. “Ứng dụng mở được trên máy tôi” cũng là quan sát có phạm vi, không chứng minh mọi máy được hỗ trợ.

Một nhật ký chính xác giữ cả thông tin chưa biết. Câu “chưa thử trên máy khác” hữu ích hơn một dấu pass không có dữ kiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi Editor là “game có thêm thanh công cụ”, gửi cả môi trường tác giả thay cho đầu ra | Bỏ qua biên soạn và module chỉ phục vụ phát triển; chọn sai dependency hoặc bộ phân phối | Ghi riêng công cụ tác giả, dữ liệu đã lưu và ứng dụng người chơi; chạy đúng bộ đầu ra Game khi Editor đóng |
| Bỏ qua pipeline vì dự án Blueprint-only | Không tự viết C++ bị nhầm với không cần binary và nội dung cho nền tảng đích; chưa có ứng dụng để phân phối | Vẫn chọn platform/configuration, kiểm tra cook/package và giữ toàn bộ đầu ra cần thiết |
| Lấy PIE thành công làm bằng chứng package chắc chắn tốt | PIE không kiểm chứng đúng bộ map, asset và tệp đi kèm của bản phân phối; lỗi chỉ xuất hiện khi chạy Game | Tạo đầu ra mới và chạy chính đầu ra đó; ghi riêng kết quả PIE và package |
| Đọc “Build succeeded” rồi đánh dấu mọi bước đã xong | Có thể chỉ build Editor target; cook/package/run chưa được thực hiện | Đọc target, configuration và bước được log xác nhận; chỉ nghiệm thu từng bước có bằng chứng |
| Chọn Shipping rồi gọi sản phẩm đủ điều kiện phát hành | Configuration bị đánh đồng quy trình nghiệm thu; lỗi gameplay, tương thích hoặc hiệu năng vẫn tồn tại | Dùng checklist kiểm thử phù hợp nền tảng; giữ phạm vi kết luận hẹp hơn “sẵn sàng phát hành” |
| Gọi API Editor từ gameplay vì thử trong Editor không lỗi | Target Editor có API không hợp lệ trong target Game; mã runtime kéo ngược công cụ tác giả | Tách công cụ tạo dữ liệu khỏi dữ liệu/hành vi runtime; kiểm tra `Build.cs`, loại module và Game target |
| Xóa cache hàng loạt khi bản dựng khác PIE | Chưa kiểm tra dữ liệu đã lưu hoặc đường dẫn đầu ra; thay đổi nhiều biến làm mất dấu nguyên nhân | So giá trị sau Play, map, thời điểm và đường dẫn bản dựng trước; thay từng biến có bằng chứng rồi thử lại |

## Bài thực hành

### Bài 1: phân loại thao tác

Với từng thao tác, ghi vai trò chính, đầu ra trực tiếp và điều chưa thể kết luận:

1. Đổi vị trí Actor rồi lưu level.
2. Play và thấy khối quay.
3. Build `ToolBoundaryDemoEditor` trong IDE.
4. Chạy cook/stage/package cho Win64.
5. Chạy ứng dụng từ đầu ra khi Editor đã đóng.

Không trả lời mọi dòng bằng “Unreal Engine”. Phân biệt biên soạn, runtime và pipeline.

### Bài 2: sửa một báo cáo thiếu bằng chứng

Đồng đội viết: “Tôi mở Standalone Game, cửa sổ tách riêng và không có lỗi, nên bản phát hành đã đạt.”

Viết lại bằng hai câu: một câu chỉ nói điều đã kiểm tra, một câu nêu bằng chứng cần có tiếp theo. Không tự thêm giả định đã chạy package.

### Bài 3: điều tra bản dựng cũ

Bạn đổi tốc độ khối và thấy PIE chạy nhanh hơn, nhưng ứng dụng trong thư mục Builds vẫn có tốc độ cũ.

Nêu ít nhất ba giả thuyết độc lập cùng dữ kiện cần kiểm tra. Không bắt đầu bằng việc xóa mọi cache.

### Bài 4: thiết kế ranh giới công cụ

Dự án cần công cụ bố trí đèn cho tác giả và hiển thị bố trí đó cho người chơi.

Hãy nêu:

1. Dữ liệu nào cần lúc chạy?
2. Tính năng nào chỉ cần trong Editor?
3. Chiều dependency mong muốn?
4. Phép thử giúp phát hiện gameplay phụ thuộc công cụ tác giả?

Chỉ cần mô tả trách nhiệm, chưa cần triển khai plugin.

### Bài 5: thiết kế bàn giao từ bằng chứng chưa đủ

Tình huống giả định độc lập `ArchiveReview` có bốn dữ kiện:

- Level `L_Reception` đã lưu với khối quay 45 độ/giây.
- Người thử quan sát hành vi đúng trong PIE.
- Log đóng gói của lần hiện tại dừng ở cook vì một tham chiếu asset không hợp lệ.
- Thư mục Builds vẫn còn bộ đầu ra từ tuần trước, dùng giá trị 15 độ/giây.

Nộp bảng gồm: kết luận được phép cho từng dữ kiện, kết luận bị cấm, bước chặn bàn giao và thứ tự tối thiểu các việc cần làm tiếp. Đề xuất một tiêu chí Given–When–Then để chứng minh đúng bộ đầu ra mới sau khi sửa lỗi. Không được xóa cả thư mục nguồn hoặc điền kết quả chạy chưa thực hiện.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>


### Bài 1

1. **Biên soạn:** dữ liệu level đã lưu; chưa chứng minh runtime.
2. **Runtime trong PIE:** một hành vi đã được quan sát; chưa chứng minh phân phối.
3. **Build target Editor:** đầu ra cho target đó; chưa chứng minh Game/cook/package.
4. **Chuẩn bị bộ phân phối:** cần đối chiếu log và đầu ra; chưa chứng minh chạy đúng nếu chưa chạy.
5. **Chạy bản đóng gói:** bản cụ thể chạy ở môi trường thử; chưa chứng minh mọi máy hoặc yêu cầu phát hành.

### Bài 2

Ví dụ: “Tôi đã thử gameplay ở chế độ Standalone Game khởi chạy từ môi trường phát triển và chưa quan sát lỗi trong tình huống này. Tiếp theo cần tạo bộ phân phối cho target/platform/configuration đã chọn và chạy chính đầu ra đó.”

Không biến “chưa thấy lỗi” thành “không có lỗi”, hoặc “cửa sổ riêng” thành “bản phát hành”.

### Bài 3

| Giả thuyết | Dữ kiện |
|---|---|
| Chỉ đổi instance khi Play, chưa lưu dữ liệu tác giả | Giá trị sau khi dừng và mở lại asset/level |
| Chưa tạo lại package sau thay đổi | Log, thời điểm và thư mục lần build mới |
| Chạy nhầm bản cũ | Đường dẫn ứng dụng và dấu hiệu nhận diện bản |
| Game mở level hoặc instance khác | Map khởi động và dữ liệu instance được sử dụng |

Các giả thuyết có thể cùng đúng. Bắt đầu bằng kiểm tra dữ liệu và đường dẫn vì ít xâm lấn, rồi thử lại có kiểm soát.

### Bài 4

- Runtime cần dữ liệu vị trí, loại và thông số đèn thực sự sử dụng.
- Editor cần chức năng tự sắp xếp, giao diện hỗ trợ và kiểm tra dữ liệu tác giả.
- Công cụ có thể phụ thuộc kiểu dữ liệu runtime; runtime không kéo ngược công cụ.
- Build và chạy Game từ bộ đóng gói khi không mở Editor là một phép thử thiết thực. Vẫn cần kiểm tra dependency vì một lần chạy chưa chứng minh kiến trúc hoàn toàn sạch.

### Bài 5

| Dữ kiện | Kết luận được phép | Kết luận chưa được phép |
|---|---|---|
| Level đã lưu 45 độ/giây | Có đầu vào tác giả của lần hiện tại | Bản package đã dùng đúng giá trị |
| PIE quan sát đúng | Hành vi đúng trong phiên PIE được ghi nhận | Game độc lập cũng đúng |
| Cook báo lỗi tham chiếu | Chuỗi hiện tại chưa hoàn thành, chặn bàn giao tại bước này | Bỏ qua lỗi vì có thư mục Builds |
| Bộ đầu ra tuần trước dùng 15 | Có bản cũ cần phân biệt bằng đường dẫn/thời điểm | Coi bản cũ là kết quả của lần hiện tại |

Nhật ký tốt phân biệt thao tác, quan sát và kết luận. Nếu vòng chạy đầu ra thất bại, ghi đúng thất bại cùng log liên quan; không suy pass từ PIE.

Thứ tự tối thiểu: giữ log và xác định tham chiếu asset lỗi → sửa/lưu đúng dữ liệu liên quan → đóng gói lại vào đầu ra riêng → kiểm tra log thành công → đóng Editor và chạy đầu ra mới. Không thể dùng bộ tệp tuần trước thay bằng chứng cho chuỗi này.

Tiêu chí mẫu: **Given** bộ đầu ra mới có log hoàn tất và đường dẫn đã ghi, **When** mở ứng dụng từ đường dẫn đó khi Editor đóng, **Then** ứng dụng mở `L_Reception`, khối quay theo giá trị 45 độ/giây và nhật ký ghi đúng máy thử. Đây là điều kiện cần kiểm tra, không phải kết quả đã xảy ra.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “runtime đang hoạt động” không đồng nghĩa “đã có ứng dụng độc lập”?
2. Vì sao thay dependency trong solution IDE không thay được quy tắc module của Unreal?
3. UHT nhận loại đầu vào nào và vì sao nó không thay compiler C++?
4. Target Game / Win64 / Development khác Development Editor ở trục nào?
5. Vì sao thấy asset trong Content Browser chưa chứng minh asset nằm trong bản phân phối?
6. Một lần chạy game thành công khi Editor đóng chứng minh được điều gì và chưa chứng minh điều gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Runtime có thể chạy trong PIE do Editor khởi tạo; bằng chứng đó chỉ thuộc phiên thử, chưa có bộ tệp độc lập được xác minh.
2. UBT đọc `Target.cs` và `Build.cs`; solution phục vụ IDE, không phải nguồn quy tắc build Unreal. Phải sửa đúng dependency của module thay vì chỉ chỉnh solution.
3. UHT phân tích header C++ có metadata Unreal và sinh mã hỗ trợ UObject. Compiler vẫn phải biên dịch mã dự án và mã sinh ra, rồi linker mới liên kết các phần cần thiết.
4. Khác target ứng dụng Game với Editor, dù cùng configuration Development và có thể cùng platform Win64. Thành công của Editor target chưa chứng minh Game target hợp lệ.
5. Content Browser phản ánh dữ liệu nguồn; cook còn phụ thuộc map, tham chiếu và quy tắc dự án. Phải kiểm tra log/cấu hình cook và thử đúng bộ đầu ra.
6. Chứng minh bản cụ thể chạy được trong tình huống và máy thử đã ghi mà không mở Editor. Chưa chứng minh mọi máy, mọi tính năng, hiệu năng hoặc điều kiện phát hành đều đạt.

</details>

## Checklist nghiệm thu

- [ ] Ghi được vai trò biên soạn, runtime và pipeline cho từng thao tác chính của lần thử.
- [ ] Ghi đầy đủ target, configuration, platform và phiên bản engine đang sử dụng.
- [ ] Compile/Save Blueprint, lưu level và kiểm tra lại dữ liệu ngoài Play.
- [ ] Blueprint khối quay dùng tốc độ nhân Delta Seconds, không cộng cố định theo frame.
- [ ] Ghi đúng chế độ Play và kết quả PIE, không suy thành kết quả package.
- [ ] Chọn đúng Game Default Map và kiểm tra map/nội dung cần thiết được đưa vào cook.
- [ ] Kiểm tra log của lần đóng gói mới, lưu bước lỗi đầu tiên nếu chuỗi thất bại.
- [ ] Dùng đầu ra riêng hoặc dấu nhận diện rõ để không mở nhầm bản cũ.
- [ ] Giữ bộ tệp phân phối cần thiết; chạy chính đầu ra mới khi Editor đóng.
- [ ] Kiểm tra ranh giới dependency: runtime không bắt buộc dùng công cụ/API Editor.
- [ ] Ghi riêng ngoại lệ, bước chưa chạy và giới hạn máy thử; không đánh dấu pass thiếu bằng chứng.

## Kết luận

- Unreal Editor phục vụ biên soạn, cấu hình và thử nội dung.
- Engine runtime thực thi trải nghiệm trong phiên thử hoặc ứng dụng đóng gói.
- UBT, UHT và compiler/linker giải các phần việc khác nhau của chuỗi xây dựng mã.
- UAT và pipeline build/cook/stage/package chuẩn bị đầu ra cho nền tảng đích.
- Target, configuration và platform cần được ghi rõ.
- Mỗi kết luận phải gắn với đầu vào, đầu ra và môi trường đã kiểm tra.

Biết các ranh giới này giúp người học đi sâu vào cấu trúc dự án và gameplay mà không nhầm “đang thấy trong Editor” với “đã có trong sản phẩm người chơi nhận”.

## Tài liệu tham khảo

Chọn phiên bản tài liệu tương ứng engine của dự án khi đối chiếu tên menu, tham số và hỗ trợ. Bài học không cố định một bản UE hoặc bộ SDK cụ thể.

1. [Unreal Editor Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-interface): giao diện biên soạn.
2. [Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine): phiên thử Editor.
3. [Play In Editor Settings](https://dev.epicgames.com/documentation/unreal-engine/play-in-editor-settings-in-unreal-engine?lang=en-US): thiết lập chế độ chạy.
4. [Running Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/running-unreal-engine): cách chạy trong phát triển.
5. [UnrealBuildTool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine): xây dựng mã.
6. [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine): phân tích metadata và sinh mã.
7. [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules): tổ chức module.
8. [Build Configurations Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine): target và configuration.
9. [Build Operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine): UAT và pipeline.
10. [Packaging Your Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project): chuẩn bị bộ phân phối.
