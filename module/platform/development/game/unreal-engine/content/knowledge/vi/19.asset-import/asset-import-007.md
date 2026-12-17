# Tái nhập asset mà vẫn bảo toàn tham chiếu và thay đổi trong dự án

> **Trọng tâm:** Một tấm bảng trưng bày đổi chiều cao trong phần mềm dựng hình không nên buộc người làm level đặt lại mọi Actor hoặc tô lại từng vật liệu. Nhưng bấm Reimport cũng không phải cam kết rằng mọi chỉnh sửa trong Unreal sẽ được giữ. Bài này xây một phép thử nhỏ để phân biệt phần phải thay, phần phải giữ và phần chưa có bằng chứng.
>
> **Nguyên tắc cốt lõi:** Tái nhập là cập nhật một tài nguyên có hợp đồng, không phải tạo lại toàn bộ kết quả bằng mắt. Giữ nguồn, cấu hình nhập, dữ liệu asset, tham chiếu và override của nơi sử dụng thành những lớp riêng; chỉ chấp nhận khi từng lớp đã được đọc lại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Reimport trên asset hiện có với Import thành asset khác, đổi tên, thay tham chiếu hoặc xóa rồi tạo lại.
- Phân loại thay đổi theo bên sở hữu: DCC, importer, asset trong Unreal, Blueprint class và instance trong level.
- Lập manifest nguồn, pipeline, tùy chọn và ảnh chụp trước khi thay nội dung.
- Tạo một phép thử reimport có thay đổi hình học nhỏ nhưng có các tham chiếu và override cần bảo vệ.
- Đọc lại local bounds, vật liệu hiệu lực, transform và tham chiếu mà không dùng công cụ kiểm tra để tự sửa cảnh.
- Xử lý nguồn thất lạc, slot đổi cấu trúc, reimport bị hủy và kết quả chỉ đúng một phần bằng đường dừng có tên.
- Bàn giao quyết định chấp nhận hoặc phục hồi từ hồ sơ có revision, không dựa vào thumbnail hay trí nhớ.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Artifact dùng Editor và đặc tả Blueprint để tập trung vào vòng đời nội dung. Ngữ cảnh là một bảng thông tin vô hại trong bảo tàng ảo, chỉ dùng tài nguyên do người dựng tự tạo và tin cậy.

**Giới hạn xác nhận:** chưa có tệp DCC/FBX được xuất, asset được import/reimport, Blueprint được biên dịch hoặc lượt chạy Unreal kèm tài liệu này. Mọi hàng thực nghiệm bắt đầu là **NOT RUN**. Các giá trị hình học là dữ kiện thiết kế và phép tính tay; không phải số đọc từ engine. Tên hàm của lab được mô tả bên dưới là hàm người học tự dựng, không phải toàn bộ đều là node có sẵn.

## 1. “Vẫn còn asset” chưa phải “đã bảo toàn dự án”

Một lần tái nhập có thể đạt hình học nhưng sai ý nghĩa nơi sử dụng. Asset vẫn tên cũ, Actor vẫn có mesh, song slot 0 từ chân bảng thành mặt bảng. Override còn ở index 0 mà không còn phủ đúng vùng. Không có reference None nhưng sản phẩm vẫn sai.

Ngược lại, source missing và thao tác dừng chưa có nghĩa asset đã hỏng. Phân biệt yêu cầu chưa hoàn thành với dữ liệu đã mất trước khi quyết định thử lại hoặc phục hồi.

| Kết luận | Bằng chứng cần có | Giới hạn |
|---|---|---|
| Nội dung cập nhật | Đúng nguồn/lượt và geometry R02 | Chưa xác nhận override |
| Hợp đồng sử dụng được giữ | Binding, material, transform, phần dự án qua từng ca | Chưa kiểm mọi map |
| Baseline phục hồi được | Tập revision đầy đủ, kiểm lại sau restore | Không dựa riêng Undo |

CaptureComplete chỉ nói thu đủ ba hàng; Comparison vẫn có thể mismatch. FinalAccepted còn cần audit asset, hình và lưu/mở lại. Thử trong bản sao/baseline có quyền thay đổi, không ghi đè công việc chưa hiểu của người khác.

## 2. Mô hình tư duy: năm lớp và một đường dẫn nguồn

### 2.1. Nguồn và kết quả nhập

Tệp DCC, output FBX và asset Unreal là ba lớp. Kết quả phụ thuộc tệp xuất **cùng pipeline/options**. Timestamp mới hoặc tên “final” chưa chứng minh đúng R02. Manifest phải nối SourceRevision → ExportRevision → ImportAttempt → AssetPath.

[UAssetImportData, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/EditorFramework/UAssetImportData?application_version=5.5) mô tả dữ liệu nguồn import. Nó không thay việc giữ source/revision có thể phục hồi.

### 2.2. Path và nơi sử dụng

Object path đầy đủ khác Actor label và tên tệp. Hai Actor cùng label chưa chắc dùng cùng mesh. Cùng path trước/sau cũng chưa xác nhận nội dung hay override.

Không đòi địa chỉ object bền qua đóng/mở Editor; importer có thể tái dựng object và cập nhật reference. Hợp đồng yêu cầu các consumer hiện tại resolve đúng asset, giữ giá trị cần bảo vệ và vẫn đúng sau reopen. Binding collector hết hiệu lực là lỗi phép quan sát cần ghi riêng, chưa đủ kết luận dự án mất dữ liệu.

### 2.3. Giá trị hiệu lực và bên sở hữu

Geometry, UV và dữ liệu importer quản lý có thể tạo lại. Material asset, collision chỉnh tay hoặc LOD bổ sung phải được phân loại theo workflow, không tự coi là được giữ.

Get Material trên component đọc interface hiệu lực, không phân biệt nó đến từ asset, class hay instance. Cần audit đúng cấp. [FBX Import Options, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6) có ví dụ chính sách vertex color; không suy chính sách ấy sang mọi field.

### 2.4. Slot không chỉ là số index

Tên slot, index, material interface và vùng tam giác là bốn dữ kiện. Giữ tên nhưng đổi vùng vẫn sai; giữ interface ở index đổi nghĩa cũng sai. Lượt chuẩn giữ đúng hai slot; đổi cấu trúc là ca migration riêng, không tự sửa override để che conflict.

### 2.5. Pipeline cũng có revision

Legacy FBX, Interchange, FBX scene import và Datasmith có hợp đồng khác nhau. Artifact dùng **một Static Mesh riêng qua FBX legacy đã xác nhận**, không Import Into Level hay scene reimport.

[Interchange UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.6) mô tả stack/options được nhớ và xử lý conflict riêng. Nếu đang dùng Interchange, xây baseline tương ứng; không đổi pipeline giữa cặp rồi gọi là chỉ đổi geometry.

## 3. Quy trình có cổng dừng, không có nút “sửa hộ”

```mermaid
flowchart TD
    A[Chốt yêu cầu R01 sang R02] --> B[Kiểm revision và nguồn tin cậy]
    B --> C{Có baseline phục hồi?}
    C -->|Không| D[Dừng trước thay đổi]
    C -->|Có| E[Kiểm kê tham chiếu và override]
    E --> F[Dựng source và import R01]
    F --> G[Audit asset và ba nơi sử dụng]
    G --> H[Capture Before chỉ đọc]
    H --> I{Before đủ và đúng?}
    I -->|Không| D
    I -->|Có| J[Đưa đúng source R02 vào lượt]
    J --> K[Reimport chính asset đã chọn]
    K --> L{Lượt hoàn tất và không còn job?}
    L -->|Không| M[Giữ lỗi hoặc hủy có bằng chứng]
    M --> N[Đánh giá phục hồi baseline]
    L -->|Có| O[Audit asset và Capture After]
    O --> P[So đổi hình học và phần phải giữ]
    P --> Q{Mọi cổng có bằng chứng?}
    Q -->|Không| N
    Q -->|Có| R[Lưu và mở lại kiểm độc lập]
    R --> S{Kết quả vẫn đúng?}
    S -->|Không| N
    S -->|Có| T[Bàn giao phạm vi đã xác nhận]
```

Đây là quy trình tổ chức bằng chứng, không phải graph điều khiển importer. Collector không gọi Reimport, Save, Set Material hoặc Set Static Mesh. Người dựng thực hiện thao tác Editor ở các mốc đã định và ghi kết quả thực.

Cửa sổ import đóng không tự có nghĩa đã hoàn tất mọi xử lý liên quan. Trước capture, kiểm trạng thái biên dịch/build asset và tác vụ import của phiên bản đang dùng. Không thêm Delay cố định rồi gọi đó là điều kiện sẵn sàng. Nếu trạng thái chưa xác nhận, giữ After chưa usable.

## 4. Sản phẩm mẫu: Museum Reimport Contract Lab

### 4.1. Đầu vào và đầu ra

Sản phẩm gồm một mesh bảng trưng bày có hai phần, hai StaticMeshActor và một Blueprint Actor dùng lại mesh, cùng một collector Editor chỉ đọc. Người dựng tăng chiều cao mặt bảng từ R01 sang R02; không đổi pivot, chân bảng, slot schema hoặc các tùy chọn sử dụng trong level.

Đầu ra bàn giao là source R01/R02, tệp xuất có revision, manifest options, asset baseline/candidate, map, Blueprint và hai capture kèm bảng so. Có thêm hồ sơ Reference Viewer, hình kiểm slot/vùng, danh sách package thay đổi và kiểm sau reopen. Không bàn giao một ảnh “trông vẫn ổn” thay toàn bộ sản phẩm.

| Thành phần | Tên của fixture | Vai trò |
|---|---|---|
| Map | L_ReimportContract | Không streaming, một bản thực hành riêng |
| Mesh | SM_MuseumBoard | Đích reimport duy nhất |
| Vật liệu asset | MI_AssetBodyGray, MI_AssetFaceWhite | Mặc định thân và mặt |
| Override instance | MI_LocalBodyCyan | Chỉ ở component của LocalActor |
| Override class | MI_ClassFaceYellow | Chỉ ở Frame của BP_ProjectDisplay |
| Blueprint | BP_ProjectDisplay | Nơi sử dụng có thay đổi riêng của dự án |
| Collector | BP_ReimportReadback | CaptureBefore/CaptureAfter/Compare/Close |
| Source xuất | MuseumBoard.fbx | Working export có danh tính revision rõ |

TargetPath của fixture là /Game/ReimportLab/Meshes/SM_MuseumBoard.SM_MuseumBoard; dùng đúng chuỗi này trong collector và manifest.

Mọi material nói trên do người dựng tạo trong dự án lab, không import graph vật liệu từ FBX. Một material gốc đơn giản có Vector Parameter BaseColor; các instance lấy màu xám, trắng, cyan, vàng. Độ sáng ảnh không dùng thay identity material.

### 4.2. Hình học nguồn và oracle

Đơn vị mục tiêu là centimeter. Trục nguồn đã được qualification sao cho sau import X là ngang bảng, Y là độ dày, Z là cao. Không yêu cầu một preset xuất phù hợp mọi DCC. Chọn một profile có kết quả R01 đạt min/max trước khi thử reimport.

Một render mesh tên MuseumBoard gồm hai khối hộp kín không cần nối cạnh, triangulate nhất quán; hai phần chạm tại Z=20. Phân vùng tam giác được gán hai material nguồn có tên Body và Face:

| Phần | Miền X | Miền Y | Z ở R01 | Z ở R02 | Slot |
|---|---|---|---|---|---|
| Chân/bục | 0..120 | 0..50 | 0..20 | 0..20 | Body |
| Tấm thông tin | 10..110 | 20..30 | 20..180 | 20..200 | Face |

Origin nguồn là (0,0,0). Local min của toàn mesh là (0,0,0), max R01=(120,50,180), max R02=(120,50,200). Size tăng đúng (0,0,20), không tăng X/Y. Không dùng displacement/WPO, Nanite, LOD bổ sung, socket hoặc vertex paint trong fixture chuẩn.

Hai hull nguồn đặt tên UCX_MuseumBoard_00 và UCX_MuseumBoard_01. Hull chân giữ X/Y nhưng Z=0..19.9; hull tấm giữ X/Y nhưng Z=20.1..180 ở R01 và 20.1..200 ở R02, để khoảng hở 0.2 cm giữa hull. Đây là static display/audit hình collision, không là bài ổn định vật lý.

[FBX Static Mesh Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6) là nguồn để đối chiếu quy tắc pivot, material và nhận diện collision UCX. Các kích thước trong bảng là thiết kế của lab, không phải giá trị Epic quy định.

### 4.3. Ba nơi sử dụng và phần phải giữ

Hai StaticMeshActor đặt tách nhau; không attachment, không scale bù. BP_ProjectDisplay có SceneRoot, Frame là StaticMeshComponent và Caption là TextRenderComponent. Frame có relative transform identity; Caption không nằm trong FBX, nội dung là “Nội dung do dự án quản lý”, vị trí local (60,-15,80), không collision. Không viết Construction Script tự gán lại mesh/material mỗi khi thay đổi, vì nó có thể che tác động reimport.

| ID | Actor transform | Mesh component | Vật liệu hiệu lực mong muốn |
|---|---|---|---|
| BASE | location (0,0,0), yaw=0, scale=1 | Không override | BodyGray, FaceWhite |
| LOCAL | location (300,0,0), yaw=90, scale=1 | Override Body ở instance | LocalBodyCyan, FaceWhite |
| CLASS | location (600,0,0), yaw=0, scale=1 | Override Face ở Blueprint class | BodyGray, ClassFaceYellow |

Các tên rút gọn trong bảng chỉ trỏ tới material instance đã liệt kê. Trong manifest ghi **đường dẫn object đầy đủ**, không chỉ display name.

Tất cả Frame/static components dùng collision preset được người dựng chốt, không simulate. LOCAL đặt Cast Shadow=false để có thêm một field instance dễ kiểm bằng Editor; BASE và CLASS giữ true. Giá trị này audit bằng Details và ảnh, không tự suy từ ảnh bóng. Không bắt collector đọc mọi thuộc tính chỉ để tạo ấn tượng đã phủ cả asset.

Blueprint class còn biến ProjectNote mặc định “Giữ thông điệp này”; instance CLASS để mặc định. Ghi cả class default và text render thực trước/sau bằng phiếu riêng. Khác biệt giữa serialized field và chữ hiển thị phải được giữ rõ: một field còn không chứng minh TextRender đã được dựng từ đúng field.

### 4.4. Chính sách đổi/giữ/không xét

| Nhóm | Hợp đồng lượt chuẩn R02 |
|---|---|
| Phải đổi | Geometry và hull tấm cao thêm 20; local max Z 180→200 |
| Phải giữ | Asset path; tên và thứ tự Body/Face; vùng tam giác; ba nơi sử dụng đúng target |
| Phải giữ | Actor/component transforms; identity vật liệu hiệu lực; text/ProjectNote của CLASS |
| Phải giữ | Chính sách instance/class đã chốt: LOCAL body cyan, CLASS face vàng, LOCAL Cast Shadow=false |
| Cần đọc lại, không giả định | Source filename/import settings, warning, số package thay đổi |
| Không kết luận | GC, memory, chất lượng shading tổng quát, hiệu năng, packaged build hay mọi map khác |

Không đổi material mặc định asset theo reimport; MI_AssetBodyGray và MI_AssetFaceWhite phải được kiểm lại. Vì Body/Face là phần do nguồn ánh xạ nhưng material Unreal được người dựng quản lý, importer có thể đưa ra lựa chọn khác theo phiên bản. Nếu mặc định không còn đúng thì lượt không đạt; không “chữa” bằng override lên BASE trước khi ghi kết quả.

### 4.5. Vì sao chọn thiết kế này?

- **Một mesh/tệp:** cô lập chọn nhầm nguồn; chưa kiểm scene nhiều asset.
- **Một thay đổi chiều cao:** có oracle rõ; chưa bảo chứng mọi topology.
- **Hai slot có nghĩa:** kiểm được material phủ sai vùng, không chỉ reference None.
- **Ba lớp consumer:** BASE/LOCAL/CLASS tách asset, instance và class.
- **Collector chỉ đọc:** không sửa mismatch trước khi giữ bằng chứng.
- **Cặp cùng phiên, reopen riêng:** không giả object identity bền qua process.
- **Baseline cả nguồn/package:** có thể phục hồi phần mà reimport ngược không hoàn nguyên.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–8 triển khai cùng một Museum Reimport Contract Lab: giữ B01 → qualify R01 → capture Before → đưa đúng R02 → reimport một asset → audit/capture/compare → quyết định → lưu và mở lại hoặc phục hồi có kiểm. Đầu vào là source/output có revision, I01 và ba consumer BASE/LOCAL/CLASS; đầu ra là bộ nguồn–asset–map–report liên kết được, không chỉ một capture đủ hàng.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn và baseline | B01 đầy đủ, working file/revision và pipeline/options cùng manifest | Dừng trước reimport; không lấy basename, timestamp hay size làm chứng nhận nguồn |
| Before | R01 tuyệt đối đúng, ba Role duy nhất, binding và phần phải giữ đã audit | Giữ BeforeReadWithViolations hoặc lỗi thu; chưa mở quyền diễn giải R02 |
| Lượt nhập lại | Đúng target path, source R02, thao tác/options/conflict/warnings và trạng thái job thực | Giữ Cancelled/Unknown hoặc mismatch; cửa sổ đóng không thay bằng chứng hoàn tất |
| Capture và so | AttemptSerial, hai cờ usable, đủ ba Role và check từng lớp cùng cặp | Giữ REJECT/RecordedMismatch; không ghép After mới với row lịch sử hoặc sửa consumer hộ collector |
| Sử dụng và lưu bền | Hull/vùng tam giác, asset default, class default, instance override và reopen có hồ sơ riêng | Hoãn nghiệm thu cổng còn thiếu; NoRecordedMismatch không bù bằng chứng chưa thu |
| Quyết định và chuyển giao | Package scope, Decision/Unknowns và kiểm sau restore nếu đã chọn phục hồi | Giữ RESTORE_INCOMPLETE hoặc NOT RUN đúng phần; không gọi reimport ngược là B01 đã trở lại |

Bảy lựa chọn ở mục 4.5 phải có dấu vết tương ứng. Chẳng hạn, **ba lớp consumer** được bảo vệ bằng role và audit cấp sở hữu; **collector chỉ đọc** bằng graph không có setter đích; **reopen riêng** bằng report giá trị và manifest tải lại. Các cổng này giúp người khác biết vì sao phép thử cô lập được chiều cao nhưng chưa bao phủ animation, toàn dự án hay packaged build.

**Ngoại lệ cần bàn giao rõ:** R02 có local maxZ=200 ở cả ba nơi dùng và capture hoàn chỉnh, nhưng LOCAL cyan phủ mặt bảng vì vùng tam giác đổi. Capture vẫn là dữ kiện hợp lệ; preservation và FinalAccepted chưa đạt. Giữ source/candidate/report ấy, ghi cổng region thất bại và quyết định hoãn hoặc phục hồi, không đổi override rồi gắn nhãn lượt chuẩn PASS. Chưa thực hiện trong Editor thì mọi cổng thực nghiệm vẫn NOT RUN.

## 5. Chuẩn bị baseline trước khi bấm Reimport

### 5.1. Baseline có thể phục hồi

Tạo checkpoint B01 trong bản thực hành, gồm source R01, output đã dùng, mesh/material, Blueprint và map. Ghi revision; không lẫn thay đổi của người khác. Nếu dùng bản sao dự án, mở kiểm bản sao trước khi tin là đủ.

Cache và Autosave không thay bộ baseline này. Không xóa cache để “làm sạch” giữa phép so. Chốt AllowedChangedPackages: mesh có thể đổi; map/collector chỉ đổi khi lưu hồ sơ được giải thích. Material/Blueprint bất ngờ modified phải được rà trước Save All.

[Source Control Inside Unreal Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6) là tài liệu công cụ revision. Checkout không chứng nhận nội dung đúng hoặc restore đã được kiểm.

### 5.2. Source và tự động hóa

Giữ output R01/R02 có revision; lượt chuẩn dùng working path MuseumBoard.fbx đã liên kết với asset. Ghi bản nào được đưa vào path đó, file-scope render/hull và export hoàn tất. Tệp cùng tên/cùng size chưa đủ. SourceEvidenceId chỉ trỏ phiếu, không tự tính hash.

Kiểm Auto Reimport trong Editor Preferences > Loading & Saving. Fixture dùng working source ngoài vùng theo dõi hoặc tắt theo dõi trong bản thực hành có ghi việc cần hoàn nguyên. Không đổi tùy chọn dự án chung tùy tiện.

[Reimporting Assets Automatically, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reimporting-assets-automatically-in-unreal-engine?application_version=5.6) mô tả watcher và những lựa chọn khi nguồn đổi. Nếu reimport tự chạy trước Before, tạo lại baseline/lượt; không sửa nhãn capture. Không bật auto-delete để thử, không xóa asset khi source missing.

### 5.3. Nhập R01 và ghi profile

Import đúng một render mesh trong /Game/ReimportLab/Meshes. Ghi engine/exporter/pipeline và options thực, gồm ảnh hộp thoại. Không combine, không nhập material/texture mới, không Nanite, không mesh LOD hoặc vertex paint. Collision từ hai hull nguồn; normals/UV/scale/offset được chốt trong I01 và giữ qua R02.

Tên cờ khác theo importer thì dừng để qualify baseline, không đoán tương đương hoặc ép feature flag dự án thật. R01 phải đạt bounds, Body/Face, vùng tam giác và hull. Gán material asset, dựng ba consumer, ghi đúng cấp class/instance.

### 5.4. Kiểm phạm vi tham chiếu

Mở Reference Viewer mesh, ghi filter/depth/breadth, refresh và đối chiếu map/Blueprint đã biết. [Reference Viewer, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6) giải thích các giới hạn tìm kiếm. Đồ thị package và collector component bổ sung nhau; không chứng nhận mọi đường load động.

Không rename/move, Fix Up Redirectors hoặc Replace References giữa cặp. Nếu đã làm, giữ hồ sơ nhưng lượt không còn là phép thử nguồn đơn; tạo baseline riêng.

## 6. Blueprint collector: đọc hữu hạn, giữ lỗi nguyên dạng

### 6.1. Cấu trúc và quyền sở hữu

Tạo BP_ReimportReadback từ Actor, SceneRoot duy nhất, Actor Tick tắt. Đặt đúng một instance trong L_ReimportContract. Không có timer, latent node, Construction Script viết dữ liệu, tự chạy ở BeginPlay hay thao tác ghi asset. Bốn nút là Function đánh dấu Call In Editor: CaptureBefore, CaptureAfter, CompareCaptures, CloseSession.

Thao tác reimport vẫn thực hiện bằng Editor, bên ngoài collector. Đây là lựa chọn chủ ý: không nhập nhằng một bool của API gửi yêu cầu với kết quả nội dung đã được kiểm. Collector chỉ đọc một world đang được người dựng xác nhận ổn định, không chạy trong PIE/SIE/Standalone.

BP_ProjectDisplay cung cấp function pure GetFrameForAudit trả component Frame có sẵn và GetProjectNoteForAudit trả ProjectNote. Hai hàm không tạo component, không sửa text, không chạy logic ứng dụng. Caption được kiểm bằng Get Text hoặc phiếu Editor, không gán lại khi collector đọc.

Các input instance-editable của collector:

| Biến | Kiểu | Hợp đồng |
|---|---|---|
| TargetMesh | Static Mesh object reference | SM_MuseumBoard của đúng fixture |
| BaseActor, LocalActor | StaticMeshActor reference | Hai instance khác nhau trong map hiện tại |
| ClassActor | BP_ProjectDisplay reference | Instance thứ ba, không phải class asset |
| ExpectedBody, ExpectedFace | Material Interface reference | Hai material mặc định của fixture |
| ExpectedLocal, ExpectedClass | Material Interface reference | Hai override phải giữ |
| SessionLabel | String | Nhãn phiên do người dựng chốt, không rỗng |
| SourceBeforeEvidence, SourceAfterEvidence | String | Nối tới hai phiếu nguồn/lượt import |
| ImporterEvidenceId, FixtureRevision | String | Pipeline I01 và MRC-R01, không đổi trong cặp |
| bEditorIdleConfirmed, bEditorWorldConfirmed | Bool | Cổng người vận hành, không phải chứng nhận engine |

Trước mỗi capture, người dựng kiểm lại hai bool cuối. Chúng là lời xác nhận có hồ sơ về editor/world/job, không tự phát hiện mọi tác vụ nền. Collector phải in nhãn ManualGateConfirmed trong report để người đọc không nhầm nó là phép đo tự động.

### 6.2. Schema chỉ lưu những gì đã đọc

Tạo Enum E_ReadStage: Empty, BeforeReady, AfterReady, Compared, Closed. Tạo Enum E_TargetRole: Base, Local, Class. Tạo Struct ST_ReadRow với các trường dưới đây; các vector/transform là giá trị chụp lại, không phải dây getter dùng lại lúc xuất log.

```text
ST_ReadRow
  Role: E_TargetRole
  ActorPath, ComponentPath, MeshPath: String
  LocalMin, LocalMax: Vector
  ActorTransform, ComponentWorld, ComponentRelative: Transform
  MaterialCount: Integer
  SlotNames: Array<Name>
  BodyIndex, FaceIndex: Integer
  BodyMaterialPath, FaceMaterialPath: String
  ProjectNote: String
  RowReadOk: Boolean
  ReadReason: String

ST_ReadCapture
  CaptureSerial: Integer
  SessionLabel, FixtureRevision, ImporterEvidenceId: String
  SourceEvidenceId: String
  Rows: Array<ST_ReadRow>
  Complete: Boolean
  ReadReason: String

ST_CompareRow
  Role: E_TargetRole
  MeshPathMatches, TransformPreserved, SchemaPreserved: Boolean
  GeometryMatchesTarget, EffectiveMaterialsPreserved: Boolean
  ProjectNotePreserved: Boolean
  FailedChecks: Array<String>
```

Collector giữ BeforeCapture, AfterCapture, LastComparison và hai cờ bBeforeUsable/bAfterUsable. Lưu BoundBase, BoundLocal, BoundClass cùng BoundMesh ở lần CaptureBefore thành công để phát hiện input của công cụ đã bị đổi giữa cặp. Những reference này là hợp đồng của một phiên Editor nhỏ, không phải cơ chế lưu bền.

Row xuất báo cáo chỉ có giá trị, không UObject hay hash giả từ MeshPath. Collector giữ BoundMesh cho phiên nhỏ này; bài không xét streaming/GC.

### 6.3. ValidateContext và cách lấy đúng component

Function ValidateContext nhận bRequireBound, trả Ok/Reason và ba component tạm. Đầu ra mặc định false, reason=NOT_VALIDATED. Mỗi failure trả ngay một reason; không cố thu “phần đọc được” rồi gọi toàn capture complete.

1. Kiểm Stage khác Closed; bBusy chỉ do public wrapper kiểm trước khi bật, helper không tự khóa call hợp lệ.
2. Kiểm các string bắt buộc không rỗng và hai manual gates đã được xác nhận; không đọc source từ filesystem.
3. Is Valid cho TargetMesh, bốn ExpectedMaterial refs và ba Actor. Ba Actor phải khác nhau; Get World của chúng bằng Get World collector.
4. Base/Local gọi Get Static Mesh Component. Class gọi GetFrameForAudit. Kiểm Is Valid, Get Owner đúng Actor mong muốn, ba component khác nhau.
5. Mỗi component Get Static Mesh phải khác None và bằng TargetMesh hiện tại. Get Path Name phải bằng đường dẫn đích đã ghi trong fixture.
6. Khi bRequireBound=true, so input refs/session/revision/pipeline với bộ đã bind. Nếu Actor/Component bị tái tạo hoặc input đổi, trả BINDING_CHANGED; không tự tìm Actor cùng label thay vào.
7. Các component không simulate, scale Actor và relative Frame bằng (1,1,1) trong fixture, transform hợp lệ và không NaN. Bounds không inverted. Không đọc tiếp material từ index chưa kiểm.
8. Trả ba component tạm theo thứ tự Base/Local/Class; mọi hàm chụp dùng đúng bộ này trong cùng call đồng bộ.

Trong Blueprint, chia preflight ngoài wrapper và helper đọc trong wrapper rõ ràng để tránh tự khóa bằng bBusy. Giải pháp đơn giản: ValidateContext không đọc bBusy; mỗi public wrapper kiểm cờ trước khi bật nó. Không gọi public CaptureAfter từ CaptureBefore.

Không dùng Get All Actors of Class để “chọn cái đầu tiên”, không dùng label làm khóa bind. Nếu world đóng/mở hoặc Blueprint compile làm component bị thay, bộ binding có thể hết hiệu lực. Ghi lượt không so được, giữ Before report, thực hiện kiểm reopen theo mục 8.2 chứ không sửa mapping âm thầm.

### 6.4. ReadOne: một hàng là một lần đọc

Function ReadOne nhận Role, ActorRef, ComponentRef; trả Row/Ok. Đặt RowReadOk=false trước, đi tuần tự:

- Ghi ActorPath/ComponentPath/MeshPath bằng Get Path Name sau Is Valid.
- Get Actor Transform, Get World Transform và Get Relative Transform; lưu ba giá trị. Không tính local geometry bằng world AABB.
- Get Local Bounds trên StaticMeshComponent, lưu Min/Max; kiểm finite và từng Min<=Max.
- Get Num Materials, Get Material Slot Names; yêu cầu đúng hai entry, tên Body/Face mỗi tên xuất hiện đúng một lần.
- Get Material Index theo Body và Face, kiểm hai index hợp lệ, khác nhau và khớp bảng slot đã chốt. Không dereference index -1.
- Get Material cho từng index; Is Valid rồi ghi đường dẫn object. Đây là material hiệu lực, không tự xác nhận cấp override.
- Với Role Class, gọi GetProjectNoteForAudit; role khác ghi NOT_APPLICABLE, không string rỗng mơ hồ.
- Kiểm lại MeshRef và các transform cuối call so với đầu call trong dung sai đọc; nếu khác, RowReadOk=false/READ_DRIFT.
- Chỉ khi mọi phép đọc hoàn tất mới đặt RowReadOk=true.

[GetLocalBounds, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent/GetLocalBounds?application_version=5.5) cung cấp Min/Max local. [GetMaterial, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetMaterial?application_version=5.5) trả interface dùng ở element được hỏi. Hai phép đọc kiểm hai câu khác nhau; không lấy local bounds đúng thay material đúng.

Các hàm slot được đối chiếu trong [UStaticMeshComponent API, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5). Nếu bản engine không lộ một node cần dùng cho Blueprint, dừng phần collector tương ứng và ghi API_NOT_AVAILABLE; không thay bằng Get Material(0) rồi gọi là kiểm schema.

### 6.5. CaptureBefore: baseline phải đủ trước khi sửa source

Public CaptureBefore chỉ nhận ở Empty hoặc sau một ClearPair rõ ràng; không cho ghi đè Before đang giữ bằng một lần bấm lặp. Guard Stage/bBusy trước, rồi đặt bBusy=true. Tăng AttemptSerial cho lần đã được nhận; request bị REJECT không tăng.

Tạo CandidateCapture local mới. SourceEvidenceId=SourceBeforeEvidence, không dùng SourceAfterEvidence. Gọi ValidateContext(false), đọc Base/Local/Class qua ReadOne, tối đa đúng ba hàng. Nếu bất kỳ hàng lỗi, không commit Candidate. Đặt bBeforeUsable=false, giữ LastFailure/AttemptSerial và bBusy=false; report CaptureRejected với count thực đã đọc.

Đối chiếu R01 ngay trong candidate: cả ba Min=(0,0,0), Max=(120,50,180) theo dung sai mục 6.7; material paths đúng bảng 4.3, ProjectNote đúng. Nếu dữ liệu đọc hợp lệ nhưng oracle sai, có thể giữ candidate như **BeforeReadWithViolations**, bBeforeUsable=false, Stage vẫn Empty. Không dùng baseline sai làm mốc bảo toàn.

Khi đủ ba hàng và đạt R01: bind refs/session/revision/importer, commit BeforeCapture, bBeforeUsable=true, bAfterUsable=false, Stage=BeforeReady. In một BEFORE_COMMITTED duy nhất với CaptureSerial/count. Cuối mọi đường giải phóng bBusy; không để một Return sớm làm cờ treo.

### 6.6. CaptureAfter: không ghi đè lịch sử để che lỗi

Chỉ nhận khi Stage=BeforeReady hoặc AfterReady/Compared của cùng cặp, bBeforeUsable=true và bBusy=false. Cho phép thu lại After sau khi sửa điều kiện kỹ thuật, nhưng giữ AttemptSerial riêng và không đổi Before. Ngay khi nhận lần capture mới, đặt bAfterUsable=false; After cũ trở thành lịch sử, không được Compare như kết quả mới nhất.

ValidateContext(true), chọn SourceAfterEvidence, đọc ba hàng vào CandidateAfter. Nếu lỗi giữ CaptureRejected/Reason và After cũ unusable; không trộn hai row mới với row CLASS cũ.

Đủ ba hàng hợp lệ thì commit AfterCapture và bAfterUsable=true, Stage=AfterReady. Không bắt Before/After material/bounds phải khớp để được ghi: chúng là dữ liệu cần so. Cả sai khác hình học và override đều phải hiện trong LastComparison thay vì làm capture biến mất.

Không đặt FinalAccepted ở đây. Nếu TargetMesh bị đổi thành bản import mới, binding gate trả INPUT_TARGET_CHANGED trước khi capture. Nếu một component trỏ tới mesh khác, trả COMPONENT_TARGET_MISMATCH; ghi rõ trạng thái hiện tại, không Set Static Mesh lại trong helper.

### 6.7. CompareCaptures: phép so nhỏ và có phạm vi

Hàm chỉ nhận khi hai cờ usable=true, cùng session/fixture/importer, Before đủ ba Role duy nhất và After cũng vậy. Ghép theo Role, không theo index ngẫu nhiên. Nếu metadata không đủ, CompareRejected, không ghi tất cả checkbox thành false rồi gọi đó là lỗi asset.

Dùng vector comparison từng trục với dung sai 0.05 cm cho local bounds, translation; scale dung sai 0.0001. Rotation so từng trục basis đã chuẩn hóa hoặc delta rotator chuẩn hóa, cho phép tối đa 0.01 độ; không so yaw 0 và 360 bằng string. Các dung sai là hợp đồng của fixture, không phải chuẩn kiểm mọi asset.

Với từng Role:

```text
MeshPathMatches = After.MeshPath == Before.MeshPath == TargetPath
TransformPreserved = Actor/World/Relative transforms match baseline
SchemaPreserved = count == 2 AND Body/Face names+indices match
GeometryMatchesTarget =
    Before.Min≈(0,0,0) AND Before.Max≈(120,50,180)
    AND After.Min≈(0,0,0) AND After.Max≈(120,50,200)
EffectiveMaterialsPreserved =
    After.BodyMaterialPath == Before.BodyMaterialPath
    AND After.FaceMaterialPath == Before.FaceMaterialPath
ProjectNotePreserved =
    Role != Class OR After.ProjectNote == Before.ProjectNote
```

So tuyệt đối theo R02 lẫn delta 20. Chỉ kiểm delta có thể cho qua cả cặp sai tỷ lệ. Không dùng transform component bù geometry; nếu MaxZ còn 180 mà scaleZ tăng thành 200/180, GeometryMatchesTarget phải false và TransformPreserved cũng false.

LastComparison ghi mỗi check riêng, FailedChecks cụ thể và ComparisonOutcome=NoRecordedMismatch hoặc RecordedMismatch. NoRecordedMismatch **không** bằng FinalAccepted: collector không kiểm hull thực, vùng tam giác, Cast Shadow, import warnings, referencer toàn dự án hoặc save/reopen.

### 6.8. Close/Clear và giới hạn của công cụ

CloseSession có thể gọi từ mọi Stage chưa Closed, kiểm bBusy để không cắt call đồng bộ đang thu. Nó đặt Stage=Closed, bBeforeUsable=false, bAfterUsable=false, giải phóng BoundActor/Component/Mesh refs do phiên giữ. Giữ report dạng giá trị để người dựng đọc; không sửa Actor/asset đích. Lặp Close trả ALREADY_CLOSED.

ClearPair là thao tác khởi tạo **lượt mới** có xác nhận của người dựng sau khi đã giữ report cần thiết. Nó xóa capture/compare trong collector và trở về Empty với PairSerial mới; không phải rollback reimport. Nếu đã đóng, dùng instance collector mới cho lượt khác để tránh nhầm phạm vi phiên.

Không thêm ClearAllAssets, Force Delete hay Save All vào collector. Không tự bật auto reimport, không gọi Fix Up Redirectors. Một công cụ chỉ đọc nhưng có nút “sửa mọi mismatch” sẽ làm hỏng chính thí nghiệm mà nó phải quan sát.

## 7. Thực hiện lượt chuẩn R01 → R02

### 7.1. Trước thay đổi

Lưu baseline thực hành, ghi B01 và đóng các cửa sổ có thể tự thay asset. Chốt SessionLabel, SourceBeforeEvidence và ImporterEvidenceId; ba Actor đang dùng cùng SM_MuseumBoard. Chạy CaptureBefore, đọc đủ ba row và so trực tiếp với R01. Ghi ảnh Static Mesh Editor của hai slot, vùng material và hull.

Chỉ khi bBeforeUsable=true mới đưa working source về R02. Nếu baseline đã là R02 do auto reimport, không giả định có thể đổi tiêu đề report thành Before. Phục hồi B01 bằng quy trình mục 8, sau đó bắt đầu PairSerial mới.

Trước thao tác chính, người dựng viết ngắn: “Lượt này chỉ tăng đỉnh trên tấm từ 180 lên 200, giữ chân/pivot/slot/source mapping/options. Phần Unreal riêng gồm override LOCAL/CLASS, transform và ProjectNote phải giữ.” Câu này giới hạn phép thử, không phải cam kết kết quả.

### 7.2. Reimport đúng đối tượng

Chọn đúng SM_MuseumBoard trong Content Browser, kiểm object path và Source File trong chi tiết import data của asset. Dùng lệnh Reimport của **asset hiện có**. Nếu nguồn không tìm được, dừng và ghi MISSING_SOURCE; không chọn ngẫu nhiên tệp cùng basename trong thư mục khác.

Nếu dùng lựa chọn nguồn mới của importer, đó phải là một thao tác được ghi rõ: đường dẫn cũ/mới, revision tệp và bằng chứng file-scope. Sau đó đọc lại import data. Không tự sửa string trong metadata để khiến report nói đã dùng nguồn đúng.

Xem options/conflict/warnings thực. Với lượt chuẩn, không được thêm slot hay đổi material remap. Thấy cấu trúc khác thì giữ cửa sổ/ghi thông tin và hủy khi có thể; nếu cập nhật đã xảy ra, chuyển sang kiểm candidate và đường phục hồi, không cố “nhấn tiếp cho xong”.

Sau reimport, không chỉnh instance, không gán lại material cho BASE, không sửa BP class, không scale Actor. Đợi trạng thái xử lý của engine được người dựng xác nhận và ghi manual gate. Thumbnail mới chỉ là gợi ý để mở asset, không thay phép đọc.

### 7.3. Kiểm kết quả theo đúng thứ tự

1. Mở asset: local size, pivot, slots, vùng tam giác, collision và options/source metadata. Giữ screenshot cùng revision, không chụp R01 rồi chú thích R02.
2. Xem ba nơi sử dụng: hình cao thêm nhưng chân tiếp sàn, vật liệu đúng vùng, transform theo manifest, Caption/ProjectNote giữ và LOCAL Cast Shadow=false.
3. Chạy CaptureAfter rồi CompareCaptures; giữ mismatch ngay cả khi mắt chưa nhận ra. Nếu collector lỗi, ghi lỗi collector riêng khỏi thất bại import.
4. Refresh Reference Viewer với cùng filters/depth/breadth; kiểm asset/map/Blueprint và danh sách thay đổi package.
5. Ra quyết định giữ candidate hay phục hồi trước khi Save All hoặc làm thêm công việc không liên quan.

Ví dụ **tính tay**: yaw=90 của LOCAL đổi hướng X/Y nhưng không đổi local bounds. Không lấy world AABB đã xoay làm oracle geometry.

### 7.4. Report đủ đọc lại

Report gồm PairId/Session/Fixture, engine/pipeline/profile, nguồn trước/sau, warnings, hai CaptureSerial, từng Role và FailedChecks, audit asset/dự án/reference scope, SaveReopenStatus, Decision/Unknowns và evidence refs. Các vector/material/transform lấy từ snapshot, không gọi getter lại lúc in.

Manual chưa kiểm ghi NOT CHECKED, runtime chưa làm ghi NOT RUN. “Không ghi warning” khác “đã kiểm log và không có warning”. Geometry đúng không bù material sai; giữ từng kết luận trước quyết định chung.

## 8. Phục hồi và kiểm sau mở lại

### 8.1. Chọn đường phục hồi từ nguyên nhân

Reimport ngược R02→R01 vẫn cần manifest/audit và không tự khôi phục mọi field đã thay. Phục hồi B01 là đưa **cả tập revision của nguồn và dự án** trở về trạng thái đã biết, không chỉ FBX.

Trước phục hồi, giữ report lỗi và danh sách package modified. Trong dự án lab, đóng Editor khi dùng công cụ ngoài phục hồi package để không ghi đè từ object còn nạp. Không chép .uasset tùy tiện lên file đang được Editor giữ, không mở một bản source cũ rồi Save All với map/Blueprint mới chưa rõ.

Sau phục hồi, mở lại bản thực hành, kiểm B01 theo geometry 180, slots, ba nơi sử dụng và ProjectNote. Nếu một phần không trở lại, ghi RESTORE_INCOMPLETE; chưa được gọi baseline usable. Mọi thao tác phục hồi thực cần quyền và phạm vi của người dựng; artifact chỉ mô tả kế hoạch, không tự thực hiện trên dự án nào.

### 8.2. Reopen là cổng độc lập

Khi candidate R02 đạt các cổng trước, lưu đúng package đã xét. Đóng/mở Editor theo quy trình thực hành, mở đúng map và đối chiếu manifest. Không so object reference trước process với object reference mới. Kiểm path được resolve, field asset, blueprint default, instance override và hình đang dùng.

Collector mới có thể lấy capture kiểm **trạng thái R02 hiện tại** nhưng không được gọi nó là cặp tự động Before/After cũ. Report B01/R02 đã xuất dạng giá trị và ảnh là bằng chứng lịch sử; reference trong instance collector được serialize không phải chứng cứ địa chỉ bộ nhớ liên tục.

Sau reopen, nếu material của CLASS trở về trắng nhưng trước đóng là vàng, ghi rõ “kiểm cùng phiên đạt, persistence chưa đạt”. Tìm package chưa lưu hoặc override nằm sai cấp; chưa đủ dữ kiện để kết luận importer là nguyên nhân. Đừng gán lại vàng rồi xóa mất dấu trạng thái đầu tiên.

### 8.3. Không mở rộng bảo chứng

Texture cần kiểm pixels/settings/material refs; Skeletal Mesh cần skeleton/bone/animation; scene import cần hierarchy. Mỗi loại có baseline riêng. Không đem chính sách Datasmith bảo chứng FBX riêng, hoặc Static Mesh bảo chứng animation.

## 9. Nghiệm thu: ca độc lập, không cộng dồn lỗi

Mỗi ca dưới đây bắt đầu từ MRC-R01/B01 trong bản thực hành, trừ dòng có chuỗi rõ. Các ca âm thay nguồn/options chỉ thực hiện khi đã giữ baseline có thể phục hồi; sau ca phải phục hồi trước ca tiếp theo. Tất cả Observed hiện **NOT RUN**.

| Mã | Thao tác hoặc điều kiện riêng | Tiêu chí đối chiếu |
|---|---|---|
| R01 | Baseline mới, chưa reimport | Before đủ ba row, geometry 180, vật liệu/ProjectNote đúng |
| R02 | Reimport source R02 chuẩn | Cả ba local maxZ=200, X/Y/min giữ; từng cổng sử dụng đúng |
| R03 | Giữ LOCAL body override khi R02 | Body cyan vẫn ở phần chân, không chỉ material path còn |
| R04 | Giữ CLASS face override khi R02 | Class default và instance face vàng, Caption/ProjectNote giữ |
| R05 | Hai Actor có yaw khác nhau | Local bounds cùng R02; transform không bị bù |
| R06 | Working path thiếu tệp trước gửi | Lỗi nguồn được giữ; không tự chọn file khác hoặc báo updated |
| R07 | Chọn tệp khác có cùng basename | Manifest/path mismatch phải được nhận diện trước chấp nhận |
| R08 | Người dựng hủy hộp thoại | Ghi Cancelled/Unknown theo quan sát; audit asset, không mặc định đã rollback |
| R09 | Source R02 đổi slot order | Giữ conflict/mismatch; không sửa override rồi gọi lượt chuẩn đạt |
| R10 | Slot còn nhưng tam giác đổi vùng | Dữ liệu slot có thể giống; manual region gate phải phát hiện |
| R11 | Import R02 vào asset mới khác path | Không tính là reimport đích; component cũ có thể vẫn là R01 |
| R12 | Collector TargetMesh bị đổi sau Before | CaptureAfter REJECT, không bind lại âm thầm |
| R13 | Một component bị gán nhầm mesh | COMPONENT_TARGET_MISMATCH, không Set Static Mesh sửa hộ |
| R14 | Bấm CaptureAfter khi thiếu Before | REJECT, không tạo baseline từ chính R02 |
| R15 | After mới lỗi sau After cũ thành công | After cũ chỉ lịch sử unusable; Compare không dùng nhầm |
| R16 | Blueprint compile làm binding component đổi | BINDING_CHANGED hoặc kiểm input; không chọn theo label thay thế |
| R17 | Auto reimport chạy trước Before | Lượt ngoài hợp đồng; không đổi nhãn capture để cứu kết quả |
| R18 | Chỉ tăng Actor scaleZ để nhìn như R02 | TransformPreserved=false và geometry target sai |
| R19 | Lưu candidate rồi mở Editor lại | Path/asset/class/instance vẫn đúng; persistence có hồ sơ riêng |
| R20 | Phục hồi B01 sau ca có mismatch | Geometry 180 cùng toàn bộ phần giữ trở lại; thiếu là RESTORE_INCOMPLETE |

Ca âm chỉ ở bản thực hành. Row dựng mang nhãn LogicOnly, không là PASS của reimport thật. R06/R08 thiếu dữ kiện phải giữ Unknown.

Cổng nghiệm thu chung gồm: nguồn/pipeline được truy nguyên; nội dung R02 đạt; phần dự án giữ đạt; collector có đủ coverage; lưu/mở lại đạt; phạm vi package và giới hạn được bàn giao. FinalAccepted chỉ được người dựng ghi khi có bằng chứng tương ứng. Một tên file report chứa “pass” không tạo ra cổng nào.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân có thể có và hệ quả | Cách khoanh vùng, sửa đúng lớp |
|---|---|---|
| Asset mới cao hơn nhưng Actor vẫn cũ | Đã Import thêm asset khác, tham chiếu còn tới bản cũ nên cập nhật nguồn không tới consumer đang xét | So object path trên component, kiểm danh sách asset sinh; không kéo thay hàng loạt trước khi ghi mismatch |
| Reimport không thấy nguồn | Source đổi chỗ hoặc working path sai; không có đầu vào đã xác nhận | Kiểm import data và revision output, nối lại nguồn có bằng chứng; không chọn cùng tên theo cảm tính |
| Vật liệu còn nhưng tô sai phần | Slot order hoặc vùng tam giác đổi; index giữ không còn nghĩa cũ | Đối chiếu tên/index/vùng, sửa source mapping hoặc lập migration riêng, không nới ca chuẩn |
| BASE cũng cyan như LOCAL | Override đã đặt ở asset thay vì instance, làm BASE và nơi dùng khác đổi theo; baseline không còn cô lập LOCAL | Kiểm Static Mesh Editor và component Details, phục hồi baseline trước thử |
| Mọi thứ xanh trước so | Collector/Construction Script tự Set Material hoặc Set Mesh, che mismatch trước khi report nên bằng chứng preservation bị mất | Bỏ thao tác ghi trong collector, dựng lại baseline và thu capture mới |
| Geometry không đổi nhưng ảnh cao hơn | Scale/offset ở Actor hoặc camera đã bù, mất điều kiện so | So local bounds và transform, sửa nguồn/import profile chứ không gộp bù vào preservation |
| Báo count=3 nhưng thiếu CLASS | Ghép array theo vị trí hoặc dùng row cũ; coverage giả | Kiểm ba Role duy nhất và serial, candidate mới mỗi lần, không pad |
| CaptureAfter lỗi rồi Compare vẫn đạt | After cũ chưa bị đánh unusable nên kết quả lịch sử bị công bố như lượt capture mới đã hoàn tất | Invalidate cờ ngay khi nhận attempt mới; giữ lịch sử nhưng không dùng làm kết quả mới nhất |
| Blueprint hiện đúng nhưng reopen sai | Override/package chưa lưu hoặc sửa sai cấp, chưa đủ bằng chứng persistence | Ghi trạng thái đầu tiên sau mở, so class/instance/package rồi sửa theo revision mới |
| Bấm Reimport liên tục khi còn job | Các lượt chồng khiến không nối được source với kết quả, nên ảnh R02 và warnings có thể thuộc hai attempt khác nhau | Một lượt hữu hạn, kiểm engine idle trước capture và trước lần gửi tiếp |
| Hủy được nên khẳng định không thay gì | Cancel chỉ nói hành động UI, chưa xác nhận mọi tác động | Audit asset/package thực; ghi Unknown nếu không chứng minh được, phục hồi B01 khi cần |
| Chỉ phục hồi FBX rồi nói đã rollback | Override/options/map có thể đã thay độc lập nên nguồn R01 trở lại chưa đưa dự án về B01 | Phân biệt reimport ngược với restore toàn bộ baseline, kiểm lại tất cả cổng |
| Reference Viewer ít cạnh nên tuyên bố không ai dùng | Filter/depth/breadth hạn chế có thể bỏ sót consumer, làm phạm vi bảo chứng rộng hơn tập đã kiểm | Ghi scope, mở rộng khi cần và kiểm các nơi dùng đã biết; không gọi đồ thị là quét toàn hệ |
| Đổi pipeline rồi đổ lỗi R02 | Nhiều biến thay cùng lúc, không còn phép thử nguồn đơn nên chưa quy được sai khác cho geometry R02 | Qualify baseline cho pipeline mới ở lượt riêng, giữ kết quả cũ theo đúng môi trường |

## 11. Bài thực hành

Làm từng đề từ dữ kiện riêng; không cộng dồn biến thể. Nộp bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở đáp án. Không cần xóa hay reimport dữ liệu thật để giải các tình huống bằng giấy.

### Bài 1 — Hai chiều cao khác nhau

Before BASE có local maxZ=180. After local maxZ=180, Actor scaleZ=1.111111, ảnh nhìn cao khoảng 200. MeshPath và hai material paths không đổi. Theo hợp đồng, những check nào đạt, những check nào không? Viết nơi cần sửa trước lần thử tiếp.

### Bài 2 — Giữ index nhưng đổi ý nghĩa

Before slot 0 Body phủ chân, slot 1 Face phủ tấm. After tên/index vẫn Body=0/Face=1, cả hai material paths giữ, nhưng tam giác của tấm dùng Body. Hãy phân biệt dữ kiện collector có thể chấp nhận với cổng còn thất bại; đề xuất một thay đổi nhỏ nhất ở đúng nguồn.

### Bài 3 — After lịch sử

Lần After serial8 đã đọc đủ ba row. Lần serial9 được nhận nhưng CLASS mất binding, chỉ đọc được Base/Local rồi lỗi. Người dựng bấm Compare và muốn dùng hai row mới với CLASS của serial8. Vẽ trạng thái cờ và nêu kết quả Compare đúng.

### Bài 4 — Tệp cùng tên

Import data ghi thư mục nguồn A/MuseumBoard.fbx; nơi A không còn. Có B/MuseumBoard.fbx với cùng size nhưng chưa biết revision, và output R02 đã lưu trong kho revision C. Lập thứ tự kiểm tối thiểu trước khi dùng lựa chọn source mới; không yêu cầu mở nội dung từ người khác.

### Bài 5 — Bàn giao một kết quả một phần

Collector NoRecordedMismatch cho R02 và ảnh ba Actor đúng. Chưa có ảnh hull, chưa kiểm class default sau lưu, còn một material package bất ngờ modified. Viết bảng ít nhất bốn hàng “đã biết / chưa biết / hành động tiếp / không được tuyên bố”. Chọn chấp nhận, hoãn hay phục hồi và giải thích điều kiện thay đổi quyết định. Trong bảng, tách bằng chứng collector, kiểm thủ công của asset, cấp class/instance và phạm vi package/persistence; mỗi hàng phải chỉ rõ phần còn thiếu sẽ được xác nhận bằng gì, không yêu cầu sửa candidate trước khi ghi hiện trạng.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** MeshPath có thể đạt và material preservation có thể đạt trong phạm vi đã đọc. GeometryMatchesTarget=false vì local maxZ chưa 200; TransformPreserved=false vì scale đã đổi. Không lấy tích180×1.111111 thay local oracle. Ghi nguyên before/after, phục hồi scale=1 trong baseline rồi sửa đúng source/profile tạo geometry 200, bắt đầu lượt mới chứ không vá report cũ.

**Bài 2.** Collector có thể ghi schema tên/index và material hiệu lực không đổi; nó không biết assignment tam giác. Manual region gate thất bại nên FinalAccepted chưa đạt. Sửa assignment vùng tam giác trong source R02 cho Face trở lại tấm, giữ phần khác và xuất revision mới; kiểm reimport cùng pipeline. Không đổi override LOCAL sang slot khác chỉ để ảnh đẹp vì nó đổi hợp đồng consumer.

**Bài 3.** Khi serial9 được nhận, bAfterUsable=false ngay lập tức. Serial8 được giữ là lịch sử, không usable. Serial9 lỗi không commit candidate thiếu. Compare phải REJECT do chưa có After mới đủ; không ghép row khác serial. Sau khi xác định binding thay vì đoán lại Actor, có thể thu After mới cùng cặp nếu context còn đủ, hoặc giữ report rồi tạo lượt khác.

**Bài 4.** Xác minh đúng asset/pipeline và source path đang ghi; kiểm revision/manifest của output C và tính hoàn chỉnh/file-scope. Size bằng nhau ở B không đủ chứng minh nội dung hoặc nguồn gốc. Chọn bản được truy nguyên, ghi đường cũ/mới và thao tác source-file tương ứng; đọc lại import data sau đó. Nếu không xác nhận được C cũng chưa dùng. Không tự xóa asset hoặc ép metadata nói nguồn đã đúng.

**Bài 5.** Một bảng hợp lệ ghi geometry/transform/material hiệu lực đã có bằng chứng cùng phiên; hull chưa kiểm nên không kết luận collision cập nhật; class default/persistence chưa kiểm nên không kết luận lưu bền; material modified chưa giải thích nên chưa ký phạm vi package. Chọn hoãn nghiệm thu candidate, giữ report và baseline. Audit thiếu mà không thay candidate trước, kiểm lý do package modified, rồi lưu/mở lại trong phạm vi đã kiểm. Nếu thấy thay đổi ngoài hợp đồng không thể giải thích hoặc cần tiếp tục làm việc an toàn, phục hồi B01 có kiểm. NoRecordedMismatch không tự quyết định thay người dựng.

Rubric cho bài 5: một đáp án đạt nối được **dữ kiện → giới hạn → cổng kiểm tiếp → quyết định**. “Hoãn” mà không nêu evidence còn thiếu chưa đủ; “phục hồi” mà không kiểm B01 sau đó cũng chưa đủ. Nếu các audit bổ sung đúng cùng revision và reopen đạt, có thể xét chấp nhận trong phạm vi đã chốt; nếu phải sửa candidate, đó là revision/lượt mới, không sửa hồi tố kết luận của lượt cũ.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao cùng object path trước/sau chưa đủ nói mọi reference và override đều đúng?
2. Một Get Material trên component chứng minh được gì, và không chứng minh được cấp sở hữu nào?
3. Vì sao phải kiểm R02 tuyệt đối, không chỉ kiểm delta chiều cao?
4. Import thành SM_MuseumBoard_New rồi kéo vào level khác với reimport chính asset như thế nào?
5. Khi Blueprint reinstance làm collector mất binding, có đủ kết luận dữ liệu dự án bị mất không?
6. Reimport ngược R01 khác phục hồi B01 ở điểm nào?
7. Lưu/mở lại thêm loại bằng chứng nào mà cặp capture cùng phiên chưa có?
8. Chưa thực hiện trong engine, người viết có thể bàn giao gì và phải giữ gì là NOT RUN?

<details>
<summary>Đáp án tự kiểm tra và lý do</summary>

1. Path là một danh tính trong package namespace, không mô tả vùng tam giác, giá trị field hay consumer thực đang dùng gì. Cần kiểm từng nơi dùng và persistence trong phạm vi đã chốt.
2. Nó đọc interface hiệu lực của element tại thời điểm ấy. Không phân biệt material đến từ default asset, class hay instance; phải có audit đúng lớp để hiểu nguồn gốc.
3. Cặp geometry sai cùng một offset/tỷ lệ vẫn có delta 20. Oracle tuyệt đối khóa cả baseline và đích, còn delta giải thích thay đổi chủ ý.
4. Bản mới tạo danh tính asset khác; consumer cũ có thể không đổi. Reimport nhắm tài nguyên hiện có nhưng vẫn phải kiểm dữ liệu và tham chiếu sau thao tác. Kéo thay tay đã đổi thí nghiệm.
5. Chưa. Đó có thể là hợp đồng quan sát cùng phiên hết hiệu lực. Giữ lỗi binding, không ghép dữ liệu; kiểm consumer/path/state thực và dùng protocol mới có ghi giới hạn.
6. Reimport ngược chạy importer từ source cũ, không bảo đảm phục hồi các sửa riêng ở map/class/material/options. B01 là tập revision đã biết của cả nguồn và dự án cần khôi phục rồi đọc lại.
7. Nó kiểm trạng thái đã lưu được tải lại: package, class default, instance override và path resolve. Không có quyền suy object instance trong process là liên tục.
8. Có thể bàn giao thiết kế, graph recipe, oracle tính tay, ca kiểm, tài liệu nguồn và giới hạn. Import/capture/runtime/persistence chưa thực hiện vẫn NOT RUN; không có log mẫu nào là observed.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] Scope là một Static Mesh riêng và một pipeline thực đã xác nhận.
- [ ] Baseline có source, output, asset, material, Blueprint và map đúng revision.
- [ ] Auto reimport/job nền không làm sai mốc Before.
- [ ] Source file và import data có thể nối về revision, không chỉ trùng basename.
- [ ] R01 đạt trước khi cập nhật, ba Role duy nhất và capture đầy đủ.
- [ ] Geometry/hull R02 thay đúng phần; local min/max không được bù bằng scale.
- [ ] Tên/index slot và vùng tam giác được kiểm riêng.
- [ ] BASE/LOCAL/CLASS giữ vật liệu hiệu lực và đúng cấp cấu hình.
- [ ] Transform, ProjectNote, Caption và LOCAL Cast Shadow đã đọc lại.
- [ ] Collector chỉ đọc, giữ candidate và usable flags đúng khi lỗi.
- [ ] NoRecordedMismatch không bị đổi tên thành nghiệm thu toàn dự án.
- [ ] Reference Viewer có scope, package modified ngoài kế hoạch được giải thích.
- [ ] Lưu/mở lại có hồ sơ riêng, không so object identity qua process.
- [ ] Reimport ngược và phục hồi baseline được phân biệt, có kiểm sau phục hồi.
- [ ] Mọi ca chưa chạy vẫn NOT RUN; phép tính tay hoặc LogicOnly được gắn nhãn.
- [ ] Mỗi cổng nguồn/Before/lượt nhập/capture/sử dụng/persistence nối được report với evidence đúng revision.
- [ ] Một capture hoàn chỉnh nhưng region/hull sai vẫn giữ RecordedMismatch hoặc cổng thủ công chưa đạt, không sửa ảnh để báo PASS.
- [ ] Bàn giao đầy đủ sai khác, Unknowns và điều kiện dùng kết quả.

**Kết luận:** Giữ tham chiếu không phải cố làm mọi thumbnail giống trước. Một lượt tốt cho thấy phần nguồn thay đúng, phần dự án giữ đúng, nơi quan sát có đủ bằng chứng và đường phục hồi thực sự quay về trạng thái đã biết. Khi chưa kiểm đủ, hoãn kết luận chính là bảo toàn khả năng sửa đúng.

## 14. Tài liệu tham khảo

- [FBX Static Mesh Pipeline — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6): nguồn mesh, pivot, vật liệu và collision đặt tên.
- [FBX Import Options Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6): phạm vi tùy chọn và dữ liệu có thể thay khi nhập.
- [Reimporting Assets Automatically — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reimporting-assets-automatically-in-unreal-engine?application_version=5.6): watcher và điều kiện nguồn tự kích hoạt nhập lại.
- [Importing Assets Using Interchange — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine?application_version=5.6): pipeline stack và phạm vi conflict/reimport khác workflow legacy.
- [Reference Viewer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): referencer/dependency, filter và giới hạn đồ thị.
- [Source Control Inside Unreal Editor — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6): quản lý revision/package trong Editor.
- [UAssetImportData — UE 5.5 API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/EditorFramework/UAssetImportData?application_version=5.5): dữ liệu về nguồn import.
- [UStaticMeshComponent — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): slot/material cùng các getter component.
- [GetLocalBounds — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent/GetLocalBounds?application_version=5.5): min/max trong hệ local.
- [GetMaterial — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetMaterial?application_version=5.5): vật liệu hiệu lực của element.

Đối chiếu hướng dẫn 5.6 và API 5.5; không dùng nhánh mặc định website hay chính sách Datasmith bảo chứng importer thực. Khi node/options khác, ghi version, dừng cổng tương ứng và qualify lại.
