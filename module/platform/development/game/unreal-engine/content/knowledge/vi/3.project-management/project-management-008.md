# Di chuyển nội dung giữa các dự án và kiểm tra tài nguyên phụ thuộc

> **Trọng tâm bài học:** Bàn giao một nhóm asset có ranh giới rõ ràng từ dự án nguồn sang dự án đích, rồi chứng minh các tham chiếu và hành vi cần thiết vẫn đúng. **Nguyên tắc cốt lõi:** thông báo sao chép thành công chỉ xác nhận một bước vận chuyển; nghiệm thu cần kiểm tra danh tính package, đầu vào ngoài asset và kết quả sau mở lại dự án đích.

## Mục tiêu học tập

1. Phân biệt Migrate asset, đổi thư mục trong một dự án, import dữ liệu nguồn và chuyển cả dự án.
2. Chọn một tập asset gốc theo sản phẩm cần bàn giao, giải thích vì sao cần thêm một biến thể không nằm trong dependency của gốc thứ nhất.
3. Đọc package path, object path và thư mục Content để không vô tình đổi danh tính asset khi chọn nơi nhận.
4. Đối chiếu Asset Report với một manifest độc lập, không bỏ dependency chỉ để làm danh sách ngắn.
5. Xử lý xung đột ở đích bằng quyết định có phạm vi, không dùng overwrite để vượt qua câu hỏi chưa được giải thích.
6. Xác minh trên dự án đích đã mở lại, ghi riêng phần đã quan sát và phần chưa chạy như cook hoặc bản đóng gói.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Tình huống xuyên suốt là **ParcelGarden**: nhóm nội dung muốn đưa một Blueprint trưng bày và hai biến thể vật liệu từ dự án thử nghiệm vào một dự án nhận độc lập. Sản phẩm không phải game hoàn chỉnh. Nó chỉ gồm hai vật trưng bày, dữ liệu nhận diện từng instance và một chuỗi material–texture có thể kiểm tra.

Bàn thử dùng hai dự án Blueprint tạo mới bằng **cùng bản Unreal Engine 5.6 và cùng patch đang cài**. Ghi đầy đủ phiên bản thực tế, không coi nhãn “5.6” là toàn bộ thông tin môi trường. Các đường dẫn giao diện dưới đây theo tài liệu Epic cho 5.6; nếu bản Editor đang dùng khác, tìm bằng tên công cụ và ghi khác biệt thay vì đoán vị trí nút.

Mọi thao tác thử diễn ra trên dự án mẫu và bản sao riêng. Không dùng dự án sản xuất để tạo lỗi, không xóa nguồn sau khi chuyển, không tự ghi đè asset của người khác. Bài mô tả quy trình để người học thực hiện; các bảng kết quả là **kỳ vọng thiết kế**, không phải báo cáo đã chạy Unreal.

## 2. Chọn đúng loại chuyển giao

Từ “chuyển” dễ che bốn công việc khác nhau:

| Nhu cầu | Loại công việc phù hợp | Điều cần giữ riêng |
|---|---|---|
| Tổ chức lại tên và folder trong một dự án | Rename/Move bằng Editor | Tham chiếu của các package đang sử dụng asset |
| Dùng lại asset Unreal ở dự án khác | Migrate trên tập asset đã chọn | Dependencies, package path, môi trường đích và xung đột |
| Đưa ảnh hoặc mô hình từ công cụ sáng tạo vào Unreal | Import dữ liệu nguồn | Import settings, material mapping, quyền sử dụng |
| Bàn giao toàn bộ dự án cho người khác phát triển | Bàn giao dự án có đầu vào cần thiết | Descriptor, code, plugin, cấu hình và công cụ phù hợp |

Migrate là một cách **sao chép nội dung**, không phải cam kết xóa nó khỏi dự án nguồn. Dự án nguồn vẫn là đối chứng của lượt chuyển. Người nhận có thể làm việc tiếp với một nhánh nội dung riêng; thay đổi sau đó ở nguồn không tự đồng bộ vào đích.

Một lỗi tư duy khác là dùng Export như một bản thay thế đầy đủ cho Migrate. Export ảnh hoặc mesh sang định dạng trao đổi phục vụ một nhu cầu khác. Nó không nên được coi là bảo toàn toàn bộ Blueprint, material graph, instance override và quan hệ package như một sản phẩm Unreal.

Vì vậy, trước khi mở công cụ, viết một câu bàn giao:

> Đích cần đặt được BP_ParcelDisplay, dùng được cả biến thể Sea và Sunset, đọc đúng ProductId trên hai instance và mở lại cảnh mà không cần dự án nguồn đang chạy.

Câu này giải thích vì sao chọn một Blueprint thôi có thể chưa đủ: biến thể Sunset chỉ dùng ở một instance trong map nguồn, không được lưu làm mặc định của Blueprint.

Câu này cũng giới hạn việc kiểm tra. Nó không nói hai dự án có cùng GameMode, cùng input, cùng chất lượng ánh sáng hoặc cùng ngân sách GPU. Những tính chất đó phải có yêu cầu và bằng chứng riêng nếu cần bàn giao.

## 3. Danh tính asset: đường dẫn quan trọng hơn thumbnail

### 3.1. Ba cách biểu diễn một nguồn nội dung

Với material của bàn thử:

| Dạng | Ví dụ |
|---|---|
| Package path | `/Game/ParcelGarden/Materials/M_ParcelPatch` |
| Object path | `/Game/ParcelGarden/Materials/M_ParcelPatch.M_ParcelPatch` |
| Vị trí file tương ứng trong dự án mẫu | `Content/ParcelGarden/Materials/M_ParcelPatch.uasset` |

`/Game` là mount point của nội dung dự án, không phải tên folder phải tự tạo ở ngoài hệ điều hành. Trong bàn thử này, phần sau `/Game` tương ứng với cấu trúc dưới Content. Các mount point như nội dung engine hoặc plugin là trường hợp khác; không suy mọi asset đều nằm dưới Content của dự án.

Hai asset cùng tên ngắn nhưng ở folder khác là hai địa chỉ khác nhau. Ngược lại, cùng một package path xuất hiện trong hai dự án có thể chứa hai phiên bản nội dung không tương đương. Tên giống nhau không chứng minh việc ghi đè là đúng.

Dùng Copy Reference, Browse và đường dẫn trong Editor để ghi danh tính. Tên Actor ở Outliner chỉ nhận diện một instance trong cảnh; nó không thay cho package path của Blueprint, mesh hoặc material mà instance đang sử dụng. Xem cách biểu diễn path trong [Working with Assets của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6).

### 3.2. Vì sao đích là Content, không phải folder con mong muốn?

Lượt chính sẽ chọn **Content của đúng dự án nhận**. Cấu trúc dưới `ParcelGarden` đã là một phần của địa chỉ nội dung.

Không chọn `Content/Imported/ParcelGarden` chỉ vì muốn “gom đồ mới”. Làm vậy trộn quyết định vận chuyển với quyết định đổi danh tính. Nếu thật sự cần tổ chức lại, nhận vào bản thử đúng cấu trúc trước, xác minh, rồi lập một lượt Move trong Editor với manifest mới.

Không kéo các file package sang folder khác bằng File Explorer để sửa kết quả nhìn thấy. Cách đó làm khó phân biệt lỗi migration với lỗi tự đổi vị trí package. Bài không dùng thao tác file thô để sửa tham chiếu Unreal.

## 4. Dependency là quan hệ có hướng, không phải mọi thứ cùng folder

Giả sử Blueprint mặc định dùng mesh riêng và material Sea. Material Sea và Sunset cùng dùng một parent, parent đọc một texture. Trong khi đó map nguồn đặt Blueprint và đổi material của instance thứ hai sang Sunset.

Đồ thị thiết kế của bàn thử:

```mermaid
flowchart LR
    L["L_ParcelSource: nơi sử dụng"] --> BP["BP_ParcelDisplay"]
    L --> SUN["MI_ParcelSunset: override instance"]
    BP --> SM["SM_ParcelCube"]
    BP --> SEA["MI_ParcelSea"]
    SEA --> M["M_ParcelPatch"]
    SUN --> M
    M --> T["T_ParcelPatch"]
    SM --> SEA
    TXT["Hợp đồng văn bản ngoài project"] -. "nhắc bằng chuỗi, không phải dependency package" .-> OFFER["T_OfferCard"]
```

Mũi tên đặc biểu diễn quan hệ mà bạn cần tạo và xác minh trong bàn thử. Đường nét đứt chỉ mô tả một yêu cầu bên ngoài; không khẳng định Editor tự quét văn bản đó và tạo dependency.

Nếu bắt đầu từ BP_ParcelDisplay, đi theo các dependency không đồng nghĩa đi ngược về mọi map sử dụng nó. L_ParcelSource là consumer. Sunset cũng không trở thành mặc định của class chỉ vì được gán cho một instance trong map ấy.

Do đó lượt chính chọn **hai gốc**:

- `BP_ParcelDisplay`: mang theo khả năng đặt một vật trưng bày.
- `MI_ParcelSunset`: mang theo biến thể thứ hai nằm ngoài mặc định class.

Tập package riêng của bài cần được kiểm tra gồm sáu mục:

```text
/Game/ParcelGarden/Blueprints/BP_ParcelDisplay
/Game/ParcelGarden/Meshes/SM_ParcelCube
/Game/ParcelGarden/Materials/MI_ParcelSea
/Game/ParcelGarden/Materials/MI_ParcelSunset
/Game/ParcelGarden/Materials/M_ParcelPatch
/Game/ParcelGarden/Textures/T_ParcelPatch
```

Đây là **tập tối thiểu theo hợp đồng đã dựng**, không phải lời hứa Asset Report luôn có đúng sáu dòng trên mọi cài đặt. Asset thật có thể kéo thêm phụ thuộc. Mục phát sinh phải được giải thích, không được bỏ chỉ để khớp con số.

Reference Viewer giúp đọc hướng và phạm vi quan hệ. Ghi cả filter và độ sâu đã dùng; một graph bị giới hạn không là bằng chứng toàn cục. Khi cần điều tra gốc, chọn riêng từng asset thay vì hiểu nhầm kết quả chọn nhiều là phép hợp tùy ý. Đối chiếu cách công cụ trình bày quan hệ trong [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6).

## 5. Cổng kiểm tra trước khi vận chuyển

Lượt chuyển chỉ có ý nghĩa khi người nhận có môi trường đọc được đầu vào. Dùng bảng quyết định sau trước khi sửa đích:

| Câu hỏi | Bằng chứng cần ghi | Nếu chưa xác định |
|---|---|---|
| Nguồn và đích dùng engine nào? | Phiên bản đầy đủ từ từng Editor, loại bản cài nếu liên quan | Dừng việc gọi kết quả tương thích |
| Asset có class C++ tùy chỉnh không? | Parent class, module sở hữu và code đầu vào | Tách việc chuẩn bị code khỏi sao chép asset |
| Có nội dung hoặc class plugin không? | Tên, version, nơi cài và khả năng dùng ở target | Chưa vô hiệu hóa plugin hoặc thay parent để “mở được” |
| Asset mang quyền sử dụng phù hợp không? | Nguồn gốc và phạm vi cho phép dùng trong dự án đích | Chưa coi công cụ sao chép là giấy phép |
| Đích có package cùng địa chỉ không? | Inventory theo full path và người sở hữu | Không chấp thuận overwrite |
| Mốc phục hồi của nguồn và đích ở đâu? | Snapshot hoặc revision và phạm vi dữ liệu được giữ | Chưa thử trên bản đang làm |
| Cần chạy trên nền tảng nào? | Target platform, loại build, tiêu chí cần kiểm | Editor pass chưa phải packaged pass |

Bàn thử chính tránh C++ tùy chỉnh, plugin tự viết và nâng phiên bản để cô lập lỗi nội dung. Việc dùng cùng bản cài không chứng minh mọi dự án thật đều dễ chuyển; đó chỉ là điều kiện kiểm soát của ca học.

Đặc biệt, không thử “đổi đuôi” hoặc sửa thông tin phiên bản của package để ép asset mới chạy trên engine cũ. Epic mô tả các ràng buộc version và nguy cơ tham chiếu thành null khi asset không đọc được. Nếu gặp dấu hiệu này, giữ nguyên nguồn và bản đích thử, ghi lỗi, chuyển sang đánh giá tương thích trên bản sao. Không lưu hàng loạt consumer đang bị mất tham chiếu. Xem [Versioning of Assets and Packages](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine?application_version=5.6).

## 6. Sản phẩm mẫu: bàn giao ParcelGarden

### 6.1. Hai dự án và hai mốc

Tạo hai dự án Blank Blueprint riêng, không thêm Starter Content:

| Vai trò | Tên gợi ý | Mốc cần giữ |
|---|---|---|
| Nguồn dùng dựng asset | ParcelGarden_Source | S0: mọi asset và map kiểm tra đã lưu, hoạt động theo kỳ vọng |
| Dự án nhận độc lập | ParcelGarden_Target | T0: chỉ có map đích và nội dung nền của dự án nhận |
| Bản thử xung đột | ParcelGarden_ConflictTrial | T0 bản sao riêng, không phải đích chính |

Tên folder trên máy do bạn chọn. Không dùng một dự án mở qua hai cửa sổ rồi gọi đó là hai bên nguồn/đích. Xác nhận đường dẫn .uproject của từng bên.

Tạo mốc bằng source control nếu đã cấu hình đúng, hoặc đóng Editor rồi sao lưu nguyên dự án mẫu sang vị trí thử riêng. Không chỉ giữ .umap mà bỏ các package cần thiết để tái hiện. Không chép một dự án đang ghi rồi coi bản chép đó chắc chắn nhất quán.

### 6.2. Nội dung riêng do người học tạo

| Mã | Asset | Vai trò |
|---|---|---|
| A01 | T_ParcelPatch | Texture 2 × 2 tự tạo, không cần tải từ Internet |
| A02 | M_ParcelPatch | Material đọc A01 và nhân với tham số Tint |
| A03 | MI_ParcelSea | Parent A02, Tint = (0.2, 1.0, 1.0, 1.0) |
| A04 | MI_ParcelSunset | Parent A02, Tint = (1.0, 0.5, 0.2, 1.0) |
| A05 | SM_ParcelCube | Bản copy của Cube mẫu vào nội dung dự án, mặc định dùng A03 |
| A06 | BP_ParcelDisplay | Actor với mesh A05, mặc định material A03, ProductId riêng theo instance |
| A07 | L_ParcelSource | Map đối chứng, chứa hai instance A06; không thuộc lượt migrate chính |
| A08 | T_OfferCard | Asset phụ dành cho nhánh hợp đồng ngoài, không được A01–A06 tham chiếu |

A08 có thể là bản Duplicate của A01 dưới folder Offers; nó không cần có hình ảnh khác để kiểm tra danh tính. Điều quan trọng là **đường dẫn khác và không có đường tham chiếu từ tập gốc chính**.

Map đích `/Game/ReceivingLab/Maps/L_ParcelTarget` do dự án nhận tự tạo. Nó không phải A07 được đổi tên sau migration.

### 6.3. Điều kiện đạt của sản phẩm

Người nhận cần kiểm tra được:

- Sáu package A01–A06 có đúng địa chỉ ở đích, không có bản cùng tên vô tình nằm ở một cây folder lồng thêm.
- Blueprint mở và Compile không báo lỗi mới trong môi trường đã ghi.
- Blueprint tham chiếu A05; mặc định của nó và slot của A05 dùng A03.
- A03 và A04 có cùng parent A02; A02 vẫn đọc A01.
- Hai instance ở map nhận có ProductId khác nhau và material override đúng.
- Đóng/mở lại dự án nhận rồi kiểm lại vẫn giữ các dữ liệu đó.
- Dự án nguồn không cần mở trong lúc kiểm tra đích.
- A07 và A08 không bị tự nhận là phần đã bàn giao nếu chúng không nằm trong danh sách chuyển thực tế.
- Xung đột chưa được giải quyết và phần chưa chạy phải còn được ghi rõ.

Tính đúng không chỉ nằm ở ảnh phối cảnh. Một ảnh có màu gần giống có thể được tạo bằng material thay thế không đúng contract.

### 6.4. Bốn lựa chọn thiết kế cần giải thích khi bàn giao

1. **Hai gốc thay vì cả map nguồn:** Blueprint giữ class cùng chuỗi mặc định Sea; Sunset phải được chọn riêng vì chỉ có ở override của consumer nguồn. Cách này nhận đủ hai biến thể mà không kéo cả màn chơi; chọn một gốc sẽ thiếu ý định sản phẩm, chọn cả map lại tăng phạm vi.
2. **Một mesh, một parent material và hai MI:** sáu package tạo chuỗi đủ nhỏ để đọc từng tham chiếu. Kiểm Tint trên MI và slot trên từng cấp giúp phân biệt nguồn dùng chung với dữ liệu instance, không chấp nhận ảnh giống nhau làm chứng cứ thay thế.
3. **Tạo mới consumer đích, giữ nguyên package path:** hai Actor Received_A/B chứng minh class nhận có thể dùng trong map do bên nhận sở hữu. Mốc T0 và đường dẫn cố định cô lập lỗi chuyển giao khỏi một lượt đổi namespace hoặc chỉnh cấu hình dự án.
4. **Tách copy, persistence và runtime:** thông báo công cụ, giá trị sau mở lại và kết quả bản đóng gói trả lời ba câu hỏi khác nhau. Nếu trùng path hoặc Save lỗi, chặn nghiệm thu đúng tầng và giữ mốc; không chữa bằng overwrite hay chạy copy lặp lại.

Các lựa chọn này là thiết kế của fixture, không phải quy tắc bắt mọi dự án dùng cùng sáu package. Nhánh ngoại lệ ở mục 11 và 12 chỉ rõ lúc nào cần mở rộng hợp đồng hoặc dừng.

## 7. Dựng dữ liệu nguồn theo từng lớp

### 7.1. Tạo ảnh nguồn nhỏ và có thể tái tạo

Dùng thư mục staging riêng ngoài hai dự án. Trên Windows, đoạn PowerShell dưới đây tạo một TGA true-color không nén 2 × 2, 24 bit từ byte cố định. Nó từ chối ghi đè file đã có. Thay đường dẫn bằng folder mẫu do bạn sở hữu; không dán vào folder chứa tài liệu thật.

```powershell
$ErrorActionPreference = 'Stop'
$folder = 'C:/UEStudy/ParcelGarden_Input'
if (-not (Test-Path -LiteralPath $folder -PathType Container)) {
    New-Item -ItemType Directory -Path $folder | Out-Null
}
$path = Join-Path $folder 'T_ParcelPatch.tga'
if (Test-Path -LiteralPath $path) {
    throw 'File đã tồn tại. Kiểm tra bản cũ hoặc chọn staging mới, không ghi đè.'
}
[byte[]]$bytes = @(
    0,0,2,0,0,0,0,0,0,0,0,0,2,0,2,0,24,0,
    255,0,0,255,255,255,0,255,0,0,0,255
)
[IO.File]::WriteAllBytes($path, $bytes)
if ((Get-Item -LiteralPath $path).Length -ne 30) {
    throw 'Kích thước file không khớp mẫu 30 byte.'
}
Get-FileHash -LiteralPath $path -Algorithm SHA256
```

Đoạn mã là công thức tạo fixture cho người học, chưa được chạy trong tài liệu này. Nếu chính sách máy không cho thực hiện, dùng ứng dụng vẽ để tạo ảnh TGA hoặc PNG 2 × 2 do mình sở hữu, ghi cách thay thế vào manifest. Không cần thay đổi chính sách hệ thống để theo bài.

Import ảnh vào `/Game/ParcelGarden/Textures`, đặt tên T_ParcelPatch. Mở Texture Editor, kiểm tra imported size là 2 × 2 và ảnh có dữ liệu màu. Đây là ảnh màu, không phải normal map; ghi lại import/compression/sRGB settings đã chọn để so giữa hai dự án, không dùng tên file làm bằng chứng duy nhất. Unreal hỗ trợ TGA và các định dạng ảnh phổ biến qua Content Browser, theo [Textures](https://dev.epicgames.com/documentation/en-us/unreal-engine/textures-in-unreal-engine?application_version=5.6).

Giữ file .tga riêng nếu người nhận cần sửa và reimport về sau. Asset .uasset và file nguồn phục vụ biên tập là hai đầu vào khác nhau; một metadata source-file path còn tồn tại không có nghĩa file ảnh gốc đã được gửi.

### 7.2. Tạo parent material và hai biến thể

Tạo M_ParcelPatch trong folder Materials. Thiết lập Surface/Default Lit thông thường, rồi nối graph:

```text
TextureSample [Texture = T_ParcelPatch] RGB
    -> Multiply A
VectorParameter [Name = Tint, Default = (1,1,1,1)] RGB
    -> Multiply B
Multiply Result -> Base Color
Constant 0.6 -> Roughness
Constant 0.0 -> Metallic
```

Apply và Save. Không cần tính năng render đặc biệt hoặc material function tự viết. Mục tiêu là có một đường dependency quan sát được và một tham số khác nhau giữa các instance.

Tạo MI_ParcelSea và MI_ParcelSunset từ parent này. Bật override Tint, nhập các giá trị theo bảng A03–A04. Mở lại từng MI, kiểm tra Parent và giá trị số. Không dùng cảm giác màu trên thumbnail để chứng minh Tint giống nhau. Cách tham số parent đi vào material instance được trình bày trong [Creating and Using Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6).

### 7.3. Chuẩn bị mesh riêng thay vì chỉnh tài nguyên Engine

Tìm Cube cơ bản trong nội dung engine của bản cài đang dùng. Copy/Duplicate vào `/Game/ParcelGarden/Meshes` bằng Editor và đặt tên SM_ParcelCube. Kiểm tra đường dẫn kết quả bắt đầu bằng /Game/ParcelGarden; không sửa asset gốc của engine.

Mở bản copy, gán material slot 0 là MI_ParcelSea rồi Save. Nếu mesh có số slot khác mong đợi, hoặc thao tác sinh bản mới ở nơi khác, dừng để xác nhận đúng dữ liệu trước khi tiếp tục.

Bạn cần chứng minh một quan hệ cụ thể: SM_ParcelCube tham chiếu MI_ParcelSea. Việc thumbnail có màu xanh chưa đủ, vì màu có thể đến từ override của Actor trong map. Đọc slot trên mesh asset, không chỉ Details của instance.

Nếu Cube mẫu của bản cài không dùng đúng đường dẫn bạn dự kiến, tìm bằng loại Static Mesh và đường dẫn thực. Ghi nguồn trong phiếu; không tự tạo một file rỗng cùng tên để qua bước chuẩn bị.

### 7.4. Blueprint chứa logic nhỏ, không phụ thuộc input của dự án

Tạo Actor Blueprint BP_ParcelDisplay trong folder Blueprints.

- Giữ DefaultSceneRoot.
- Thêm StaticMeshComponent tên DisplayMesh.
- Gán Static Mesh = SM_ParcelCube.
- Gán Materials element 0 = MI_ParcelSea.
- Relative Location/Rotation của DisplayMesh bằng 0, Scale bằng 1.
- Tạo biến String ProductId, mặc định `UNSET`, bật Instance Editable.
- Event BeginPlay nối Print String với In String bằng `PARCEL|` ghép ProductId; bật Print to Log, Duration có thể để ngắn.
- Compile và Save.

Graph tối thiểu:

```text
Event BeginPlay
    -> Print String
       In String = Append("PARCEL|", ProductId)
       Print to Screen = true
       Print to Log = true
```

Không thêm Tick, không tự đổi material trong Construction Script hoặc BeginPlay. Nhờ vậy material override mà người học đặt trên instance không bị logic ẩn ghi lại khi chạy.

Instance Editable cho phép nhập ProductId ở từng bản đặt, còn giá trị mặc định nằm ở class. Điều này tạo một phép kiểm phân biệt class đã được chuyển với dữ liệu instance phải dựng ở map nhận. Tham khảo cơ chế biến và giá trị instance trong [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6).

Không cần thêm GameMode, input action hoặc class C++ để recipe này hoạt động. Mục tiêu của Print String chỉ là dấu vết lượt chạy trong môi trường phát triển, không phải hệ thống giao diện hay logging cho sản phẩm phát hành.

### 7.5. Tạo map nguồn và mốc S0

Tạo map cơ bản không World Partition cho bàn thử, lưu thành `/Game/ParcelGarden/Maps/L_ParcelSource`. Dùng ánh sáng và mặt sàn mẫu nếu cần để nhìn hai khối; các tài nguyên nền đó không phải sản phẩm được chọn chuyển.

Đặt hai BP_ParcelDisplay:

| Instance | Location cm | Rotation | Actor Scale | ProductId | DisplayMesh element 0 |
|---|---|---|---|---|---|
| Parcel_A | (-150, 0, 50) | (0, 0, 0) | (1, 1, 1) | PG-A | MI_ParcelSea |
| Parcel_B | (150, 0, 50) | (0, 0, 0) | (1, 1, 1) | PG-B | MI_ParcelSunset |

Gán Sunset trên Component của Parcel_B **trong map**, không đổi material mặc định của Blueprint. Blueprint vẫn dùng Sea.

Chạy PIE một lượt nếu môi trường cho phép. Kỳ vọng có dấu vết mang PG-A và PG-B; không ràng buộc thứ tự BeginPlay của hai Actor. Dừng PIE, đọc lại giá trị và lưu map. Nếu chưa chạy, ghi NOT RUN; không thay bằng log tưởng tượng.

Duplicate T_ParcelPatch thành `/Game/ParcelGarden/Offers/T_OfferCard`, lưu nhưng không gán asset này cho Blueprint, material hoặc map nguồn. Đây là đầu vào để học giới hạn của tập gốc.

Ngoài project, lập yêu cầu văn bản:

```text
PG-EXT-01
Nhánh thông báo giới thiệu sẽ cần:
 /Game/ParcelGarden/Offers/T_OfferCard.T_OfferCard
Tình trạng: chỉ là hợp đồng văn bản, chưa có consumer Unreal được triển khai.
```

Không thêm văn bản này vào Blueprint dưới dạng Soft Object Reference. Bài đang cố ý tách một yêu cầu nghiệp vụ khỏi một quan hệ package đã được lưu.

### 7.6. Lập bản ghi nguồn tối thiểu

Ghi bảng A01–A08 với loại asset, package path và các property quan trọng. Với A06, ghi Parent = Actor có sẵn của engine, DisplayMesh, material mặc định và ProductId mặc định. Với A07, ghi hai instance và override theo bảng.

Giữ lại bằng chứng nguồn trước khi bắt đầu migration. Nếu nguồn sai ở S0, việc đích giống nguồn không làm sản phẩm đúng hơn. Cần sửa và lập lại mốc nguồn trước, không bù sai khác riêng trên đích mà không ghi nhận.

## 8. Chuẩn bị dự án nhận và rà tập chuyển

### 8.1. Dự án đích T0

Trong ParcelGarden_Target, tạo map `/Game/ReceivingLab/Maps/L_ParcelTarget`, dùng nền và ánh sáng cơ bản có thể nhìn vật mẫu. Lưu, đóng và tạo mốc T0.

Trước lượt chính, kiểm tra cây `/Game/ParcelGarden` chưa có nội dung. Không chỉ tìm tên BP; tìm các full path của cả sáu package. Nếu có sẵn package cùng địa chỉ, đây là nhánh xung đột, chưa phải lượt “đích sạch”.

Đóng Editor của dự án nhận trước khi copy để giảm nhầm lẫn giữa dữ liệu trên đĩa và trạng thái đã tải. Không dùng Source Control revision của nguồn làm mốc phục hồi cho đích; hai bên có thể có công việc khác nhau.

### 8.2. Tách ba danh sách

Chuẩn bị ba cột thay vì một con số “bao nhiêu file”:

| Danh sách | Nội dung | Công dụng |
|---|---|---|
| Selected roots | BP_ParcelDisplay, MI_ParcelSunset | Giải thích ý định chọn |
| Required project packages | Sáu mục A01–A06 | Kiểm tra đủ hợp đồng nội dung |
| Out-of-band requirements | File .tga nếu cần reimport, PG-EXT-01, môi trường, cấu hình hoặc plugin nếu có | Ngăn việc báo đủ dự án từ đủ package |

A07 chỉ là map đối chứng trong lượt chính. A08 là ứng viên chuyển bổ sung nếu người nhận chấp thuận mở rộng phạm vi. Không đánh dấu chúng “mất” chỉ vì không nằm trong những gốc đã chọn.

### 8.3. Kiểm dependency trước khi xác nhận

Từ từng gốc trong nguồn, xem quan hệ đã lưu. Với BP_ParcelDisplay, cần xác định mesh và Sea. Với Sunset, cần xác định parent. Với parent, cần thấy texture.

Asset Report là danh sách chuyển của công cụ; manifest là hợp đồng nghiệm thu của bạn. So hai thứ:

- Nếu thiếu A04, kiểm lại việc chọn gốc Sunset.
- Nếu thiếu A01, kiểm graph và trạng thái Save của material; không chỉ kiểm texture thumbnail tồn tại trong folder.
- Nếu thấy package dự án khác ngoài sáu mục, tìm quan hệ đã kéo nó vào.
- Nếu có plugin mount hoặc class ngoài dự kiến, quay lại cổng môi trường.
- Nếu có redirector do thử đổi tên trước đó, xác định nguồn hiện tại và tình trạng consumer thay vì tùy tiện bỏ mục.

Không sửa Asset Report để che việc nguồn bị trộn dependency. Một loại đầu ra mong muốn khác có thể đòi hỏi quay lại thiết kế nguồn trên bản thử và lập lại mốc.

## 9. Thực hiện một lượt Migrate có ghi nhận

Trong Content Browser của nguồn, chọn BP_ParcelDisplay và MI_ParcelSunset, dùng **Asset Actions → Migrate**. Đọc Asset Report, kiểm với bảng đã lập. Không bỏ checkbox dependency chỉ vì tên nó không thuộc hai gốc.

Xác nhận danh sách rồi chọn **Content của ParcelGarden_Target**. Nếu công cụ cảnh báo thư mục không phù hợp, quay lại chọn đúng nơi, không tiếp tục để “xem có chạy không”.

Nếu gặp hộp thoại asset cùng tên, không dùng Yes All. Không chấp thuận ghi đè trong lượt chính. Ghi lại xung đột, dùng No cho mục chưa được phép nếu cần thoát tiếp trình và đánh dấu lượt thử chưa đạt; một lượt đã copy một phần không phải mốc sạch để chạy lại tùy ý.

Sau khi công cụ kết thúc, mở Message Log từ kết quả migration, giữ danh sách chuyển thực tế cùng lỗi/cảnh báo. Mô tả thao tác và giới hạn của Asset Report dựa trên [Migrating Assets của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6).

Bản ghi nên có:

```text
PG-MOVE-01
Nguồn: .uproject và mốc S0 đã xác nhận
Đích: .uproject và mốc T0 đã xác nhận
Gốc: BP_ParcelDisplay; MI_ParcelSunset
Danh sách report: lưu riêng theo package path
Xung đột: không / có, ghi từng full path
Kết quả vận chuyển: NOT RUN trước khi thực hiện
Kết quả nghiệm thu: NOT RUN trước khi kiểm đích
```

Không đổi hai dòng cuối cùng lúc chỉ vì thấy một notification màu xanh. Một bên là kết quả công cụ, bên kia là kết quả sử dụng nội dung.

## 10. Kiểm tra ở đích: từ file hiện diện tới sản phẩm dùng được

### 10.1. Mở đúng dự án, đọc đúng package

Mở ParcelGarden_Target bằng .uproject đã ghi. Tìm cả sáu full path dưới /Game/ParcelGarden.

Mở BP_ParcelDisplay và xem:

1. Parent class còn là Actor của engine, không thành class lỗi.
2. DisplayMesh vẫn gán SM_ParcelCube đúng package.
3. Material mặc định vẫn là MI_ParcelSea.
4. ProductId mặc định là UNSET và còn Instance Editable.
5. Compile không có lỗi mới cần giải quyết.

Mở hai MI, đọc Parent và Tint. Mở parent, đọc Texture Sample và A01. Mở mesh, kiểm material slot riêng trên asset. Các kiểm tra này tách được lỗi “Blueprint đủ nhưng texture thiếu” khỏi lỗi “đã chọn nhầm nguồn cùng tên”.

Không double-click .uasset qua hệ điều hành để suy nó đã thuộc đúng project. Dùng Content Browser và path của dự án nhận.

### 10.2. Tạo consumer đích, không mượn trạng thái map nguồn

Mở L_ParcelTarget, đặt hai BP_ParcelDisplay mới theo bảng Parcel_A/B. Đặt nhãn khác để tránh lẫn ảnh:

| Instance đích | Location cm | ProductId | Material instance cần gán |
|---|---|---|---|
| Received_A | (-150, 0, 50) | PG-A | MI_ParcelSea |
| Received_B | (150, 0, 50) | PG-B | MI_ParcelSunset |

Giữ Actor Rotation bằng 0, Scale bằng 1. Gán trên đúng DisplayMesh của Received_B. Đây là dữ liệu của map đích mới tạo, không phải bằng chứng instance override của A07 đã tự đi cùng Blueprint.

Nếu có thể chạy, mở PIE của map đích, đối chiếu dấu vết PG-A và PG-B cùng hình học/material. Ghi cả lần chạy, số instance đang tồn tại và trường hợp log bị lặp vì đặt dư Actor. Nếu chỉ kiểm trong Editor, ghi rõ chưa kiểm BeginPlay.

Không so screenshot theo từng pixel vì exposure, ánh sáng, view mode và máy có thể khác. Đối chiếu property và quan hệ trước, ảnh là bằng chứng hỗ trợ cho kết quả hiển thị.

### 10.3. Lưu, đóng và mở lại

Lưu map đích và các nội dung thực sự cần lưu; nếu Save báo lỗi, dừng nghiệm thu persistence. Đóng rồi mở lại dự án nhận, mở đúng map L_ParcelTarget, đọc lại hai ProductId, transform và material override.

Dự án nguồn nên đóng trong lượt này. Không cần xóa hoặc đổi tên nguồn để “chứng minh độc lập”. Bằng chứng chính là .uproject đích, các path và consumer thật thuộc đích; việc nguồn đóng giảm nhầm lẫn giữa hai cửa sổ.

Nếu Blueprint/material không đọc được, không thay bằng asset trông giống để làm ảnh đẹp rồi gọi migration đạt. Ghi FAIL ở kiểm tra tương ứng, giữ log và mốc để truy lại.

### 10.4. Ma trận kiểm tra thiết kế

| Mã | Given / dữ kiện | When / thao tác | Then / kỳ vọng |
|---|---|---|---|
| PG-01 | T0 sạch, tập gốc đã duyệt | Kết thúc copy và mở đích | Sáu package hợp đồng hiện đúng path, không có xung đột chưa xử lý |
| PG-02 | A06 đã mở ở đích | Đọc Component, Compile | Mesh/material mặc định đúng, class không lỗi |
| PG-03 | A02–A04 ở đích | Đọc parent, texture và Tint | Chuỗi A03/A04 → A02 → A01 còn đúng |
| PG-04 | Map đích có hai instance theo bảng | PIE trong môi trường phát triển | Có dấu vết PG-A, PG-B; không yêu cầu thứ tự |
| PG-05 | Map đích đã lưu không lỗi | Đóng/mở lại đích | ProductId, transform và override còn đúng |
| PG-06 | Chỉ gốc lượt chính được bàn giao | Xem inventory | Không tự khai A07/A08 là đã chuyển nếu không có bằng chứng |
| PG-07 | Có package cùng path ở đích | Gặp quyết định ghi đè | Dừng chấp thuận, giữ dữ liệu và mốc, không gọi PASS |
| PG-08 | Yêu cầu bản game đóng gói | Chưa cook/chạy target | Trạng thái NOT RUN hoặc BLOCKED, không suy từ PIE |

Trước khi thực hiện, cột observed của tất cả hàng là chưa có. Kết quả thiết kế là điểm để so, không phải dữ liệu quan sát.

## 11. Nhánh ngoại lệ phải giữ được lời giải thích

### 11.1. Trùng package path ở đích

Trên bản thử ParcelGarden_ConflictTrial độc lập từ T0, tạo material khác tại đúng:

`/Game/ParcelGarden/Materials/M_ParcelPatch`

Cho nó Base Color hồng và Roughness 0.1, đặt một Actor thử dùng nó trong map của nhánh xung đột. Ghi rằng đây là nội dung do “bên nhận” sở hữu trong bài mô phỏng.

Khi migration đi tới cùng địa chỉ, quyền quyết định không nằm ở việc nguồn có texture đẹp hơn. Các consumer đích đang trông đợi material hiện có.

Nhánh an toàn của bài:

1. Giữ lại mốc và danh sách consumer của material đích.
2. Không cho ghi đè. Nếu đã chọn No rồi các mục khác tiếp tục được sao chép, ghi đây là kết quả một phần chưa đạt.
3. Không dùng kết quả một phần để tuyên bố bộ nguồn đã nhất quán ở đích.
4. Chọn một bản đích thử mới từ T0 hoặc dựng namespace mới ở bản nguồn thử bằng Editor, kiểm lại rồi migration vào đích mới.
5. Không xóa các file vừa copy bằng cách đoán chúng “chắc là đồ mới”; phạm vi phục hồi phải theo snapshot/revision đã ghi.

Nếu nhóm chọn hợp nhất hai material, đó là nhiệm vụ thiết kế và kiểm consumer riêng. Bài không cấp quyền làm thay đổi đó trên dự án thật.

Một material nguồn được bỏ qua trong khi MI mới đã vào đích có thể khiến chúng đọc material đích khác hợp đồng. Có thể không hiện thông báo đỏ nhưng vẫn sai kết quả. Đây là lý do skip conflict không đồng nghĩa một migration hợp lệ.

### 11.2. Bỏ dependency để làm Asset Report nhỏ hơn

Tình huống giấy: người học chọn bỏ A01 vì đích “đã có ảnh cùng tên ở folder khác”. Tham chiếu A02 vẫn cần đúng package path, không phải bất kỳ ảnh cùng tên.

Không cần xóa texture thật để học tình huống này. Dùng manifest để dự đoán quan hệ bị thiếu, ghi bước cần đọc lại Texture Sample và lỗi sử dụng. Nếu muốn thử trên máy, dùng một nhánh source/target mới chỉ chứa fixture và không lưu đè lên mốc tốt.

Cách sửa không phải gán ngẫu nhiên một texture khác rồi bỏ qua khác biệt. Cần xác định liệu mục bị loại thật sự có bản thay thế tương đương đúng contract, hay cần làm lại lượt chuyển có đủ dependency.

### 11.3. Yêu cầu trong văn bản không tự thành dependency

PG-EXT-01 nhắc T_OfferCard nhưng không có consumer Unreal trong tập gốc. Mở Asset Report của lượt chính, so danh sách thực tế với yêu cầu đó.

Kỳ vọng theo thiết kế là A08 **không cần thiết cho chuỗi A01–A06**. Dù A08 có được copy vì người học đã chọn thêm folder hay gốc khác, điều đó không chứng minh công cụ hiểu ý nghĩa nghiệp vụ của file văn bản. Phải ghi tập gốc đã dùng.

Nếu người nhận duyệt bổ sung OfferCard:

- Thêm A08 như một gốc có tên cụ thể trong manifest mới.
- Kiểm tra đích không xung đột, thực hiện lượt bổ sung theo cùng quy trình.
- Kiểm path và dữ liệu ở đích.
- Giữ trạng thái consumer giới thiệu là “chưa triển khai” cho tới khi có code hoặc Blueprint thật sử dụng nó.

Có asset trên đĩa chưa phải có tính năng.

### 11.4. Soft reference và chuỗi động không phải cùng một loại bằng chứng

Một Soft Object Reference có kiểu và được lưu trong property là một cơ chế khác với chuỗi ghép từ tên chiến dịch khi chạy. Không viết quy tắc tuyệt đối “mọi soft reference đều bị bỏ” hoặc “Migrate chắc chắn tìm đủ mọi thứ tải động”.

Với hệ thống thật, lập thêm một test:

- Ghi tên class/property lưu soft reference và giá trị đầy đủ.
- Xem dependency/Asset Report dưới đúng bản engine đang dùng.
- Chạy đường tải cụ thể ở đích và ghi kết quả.
- Kiểm cook theo target nếu tài nguyên được tải khi game chạy.
- Ghi thêm đầu vào từ cấu hình, catalog hoặc dịch vụ ngoài nếu hệ thống dùng chúng.

Bàn thử chính không triển khai loader mạng hoặc Asset Manager tùy chỉnh. Nó chỉ tạo cơ sở để không lấy graph tĩnh thay cho kiểm tra đường tải. Phân biệt hard/soft và thời điểm tải được mô tả trong [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6).

### 11.5. Nguồn đã đổi tên hoặc chứa redirector

Nếu bạn tự đổi tên trước khi chuyển, ghi mapping cũ → mới và đọc các property hiện tại. Redirector giúp package tham chiếu địa chỉ cũ tìm tới địa chỉ mới; không phải bản sao nội dung dùng để đổi namespace tùy ý ở đích.

Không xóa redirector bằng File Explorer để làm report “sạch”. Fixup liên quan việc lưu lại consumer và có thể bị chặn bởi quyền ghi/source control. Khi cần làm, tách thành lượt trên nguồn thử, kiểm lại rồi lập S0 mới. Xem [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6).

Bàn thử chuẩn chưa rename/move sau khi dựng nên không cần một lượt fixup rộng toàn dự án.

## 12. Phần Migrate không thay thế

### 12.1. C++ và plugin

Nếu Blueprint kế thừa class trong module dự án nguồn, một package Blueprint có mặt không tạo ra class C++ tương ứng ở đích. Người nhận cần đầu vào code, dependency module và toolchain thích hợp, rồi kiểm build/compile trên môi trường của họ. Không chữa bằng cách tự đổi parent class để làm mất chức năng mà không ghi nhận.

Plugin có code, content và cơ chế enablement riêng. Mount point plugin khác với /Game; việc một asset dùng class hoặc tài nguyên plugin không cho phép suy toàn bộ plugin đã được cài và tương thích ở đích. Cần đối chiếu descriptor, version, runtime/editor scope và artifact hợp lệ. [Plugins của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6) giúp đọc những lớp đầu vào này.

Không copy bừa engine plugin sang project hoặc tải một plugin bên ngoài chỉ để hết thông báo. Đó là thay đổi môi trường cần phạm vi, nguồn gốc và quyền sử dụng riêng.

### 12.2. Cấu hình và dữ liệu ngoài package

Dự án nguồn có thể chọn GameMode bằng Project Settings, dùng input mapping qua cấu hình, định nghĩa collision profile hoặc đọc tên asset từ file ngoài. Tập A01–A06 cố ý không phụ thuộc các hành vi đó.

Với bộ nội dung khác, lập một mục “yêu cầu tích hợp” theo key và tác động cụ thể. Không copy toàn bộ Config của nguồn đè lên đích. Đích có thể có map mặc định, renderer, nền tảng và thiết lập nhóm riêng. Cơ chế section/key và các tầng cấu hình được trình bày trong [Configuration Files](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6).

File ảnh gốc, tài liệu thiết kế và dữ liệu biên tập cũng cần quyết định gửi riêng nếu thuộc hợp đồng. Không gửi mọi thứ trong Saved chỉ vì muốn “cho chắc”; ghi loại dữ liệu nào cần bảo toàn và tránh để lộ đường dẫn cá nhân, token hoặc thông tin nội bộ trong báo cáo chia sẻ.

### 12.3. Cook và bản đóng gói

Asset mở được trong Editor chưa chứng minh được đưa vào bản game cần phát hành. Cook/packaging còn có target platform, bộ map, đường tải, plugin/runtime và thiết lập nội dung riêng.

Nếu hợp đồng chỉ yêu cầu tái sử dụng trong Editor, ghi đúng phạm vi đó. Nếu yêu cầu game chạy, bổ sung kiểm thử trên bản đóng gói và đường tải cần thiết. Giữ NOT RUN khi chưa có artifact đã build và chạy. Không lấy PIE làm proxy cho Android, iOS hoặc nền tảng khác. Cách build/cook/stage tham gia packaging được mô tả trong [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6).

### 12.4. Map lớn, World Partition và external actors

Recipe này dùng Blueprint làm gốc và tạo consumer map đích mới. Nó không hướng dẫn bàn giao một world lớn theo cách chép riêng một .umap.

Khi scope là map có World Partition/OFPA, phải kiểm tra package liên quan và dữ liệu Actor bên ngoài thay vì đoán từ tên map. Epic mô tả việc lưu dữ liệu instance trong external files tại [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6). Đó là nhánh khác cần fixture và tiêu chí riêng, không phải chỉ thêm một checkbox vào ca hiện tại.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả cần nhận ra | Cách sửa và bằng chứng |
|---|---|---|
| Chọn BP nhưng quên Sunset | Chỉ có mặc định Sea, không đủ sản phẩm hai biến thể | Thêm Sunset vào tập gốc đã duyệt; kiểm MI parent và consumer đích |
| Chọn folder rộng để “không thiếu gì” | Kéo nội dung ngoài scope, khó phân biệt đồ cần với đồ tiện tay | Quay lại hợp đồng roots/dependencies; giải thích package phát sinh |
| Chọn folder con của Content làm đích | Cấu trúc/path nhận có thể khác điều đang nghiệm thu | Dừng cảnh báo, quay về đúng Content; không sửa bằng raw move |
| Đích có cùng package path nhưng bấm Yes All | Có thể thay đổi nội dung đang được consumer đích dùng | Không overwrite, giữ mốc và danh sách consumer, giải quyết riêng |
| Skip parent nhưng nhận các MI mới | Có thể dùng parent đích khác graph/parameter mà vẫn mở được | Đánh dấu lượt chưa đạt, đọc parent contract và khôi phục theo mốc |
| Bỏ texture vì đã thấy thumbnail tương tự | Material không còn đúng tham chiếu hoặc dữ liệu hình ảnh | So full path và node texture; không dùng mắt để hợp thức hóa thay thế |
| BP mở nhưng class hoặc node lỗi | Thiếu code/plugin hoặc không tương thích môi trường | Kiểm parent/module/version, giữ lỗi, chưa lưu chỉnh sửa chữa cháy |
| Đích không hiện asset | Có thể sai project, filter, path hoặc serialization version | Xác nhận .uproject trước, rồi kiểm path/log/version, chưa tạo bản trùng |
| Hai Actor đích cùng ProductId UNSET | Đã chuyển class nhưng chưa nhập dữ liệu instance | Nhập bảng consumer đích, chạy lại và lưu/mở lại map |
| Có một màu ở nguồn, hai màu ở đích hoặc ngược lại | Sửa default class thay cho override instance hoặc gán nhầm slot | Đọc từng lớp class/mesh/instance, chỉ đổi đúng nơi theo fixture |
| Có file .tga path trong metadata nên báo đã gửi ảnh nguồn | Người nhận có thể không reimport được khi cần | Inventory file nguồn riêng, kiểm tồn tại và quyền dùng nếu phải bàn giao |
| Yêu cầu động trong văn bản bị bỏ sót | Tập tĩnh đủ nhưng feature chưa có dữ liệu hoặc chưa triển khai | Mở mục tích hợp, bổ sung gốc có chủ ý và kiểm đường sử dụng |
| Dùng dự án nguồn đang mở làm bằng chứng đích | Nhầm cửa sổ/World, đọc nhầm dữ liệu | Ghi .uproject, đóng nguồn và kiểm consumer mới trong đích |
| Thông báo copy xanh nên báo packaged pass | Che phần cook/runtime chưa được kiểm | Ghi từng tầng kết quả, giữ bản đóng gói NOT RUN cho tới khi thử |

Một hướng điều tra có ích là hỏi “property nào sai?” trước “nút nào cần bấm lại?”. Nếu có đủ package nhưng Tint sai, việc chạy Migrate thêm lần nữa chưa phải chẩn đoán. Nếu path đúng và dữ liệu đúng nhưng map không lưu, cần kiểm persistence chứ không thêm texture.

## 14. Bài thực hành

Các bài dưới đây dùng dữ kiện riêng được nêu đầy đủ. Làm trước khi mở đáp án.

### Bài 1. Chọn gốc tối thiểu nhưng đủ sản phẩm

Một nguồn có:

- BP_Stand mặc định dùng SM_Stand và MI_Blue.
- MI_Blue và MI_Red cùng tham chiếu M_Base.
- M_Base tham chiếu T_Grid.
- L_Showroom đặt BP_Stand, một instance được đổi sang MI_Red.
- Đích cần đặt BP_Stand với cả Blue và Red; không cần map L_Showroom.

Viết selected roots, tập package dự án cần kiểm tra và một mục không nên tự khai là đã bàn giao. Giải thích chiều tham chiếu dẫn tới lựa chọn.

### Bài 2. Đọc xung đột không dựa vào tên ngắn

Nguồn muốn gửi `/Game/Props/Materials/M_Frame`, graph dùng texture T_Stone. Đích đã có đúng package path đó, graph chỉ có màu Constant đỏ, đang được hai map của đích dùng. Cả hai bên gọi asset là “M_Frame”.

Bạn chưa được phép thay nội dung đích. Hãy viết quyết định tại hộp thoại ghi đè, trạng thái kết quả nếu đã skip mục này nhưng copy các MI nguồn, và ba bằng chứng cần thu trước khi bàn việc hợp nhất.

### Bài 3. Package path, object path và nơi nhận

Nguồn có object path:

`/Game/ParcelGarden/Textures/T_ParcelPatch.T_ParcelPatch`

Đích là dự án nằm tại `D:/UEStudy/Receiver`. Người học đang định chọn `D:/UEStudy/Receiver/Content/Incoming` trong hộp thoại nơi nhận.

Chỉ ra package path, vị trí file kỳ vọng theo cấu trúc chuẩn của bài và folder cần chọn cho Migrate. Nêu cách tổ chức thêm Incoming mà không trộn hai lượt thay đổi.

### Bài 4. Tập static đủ nhưng hợp đồng vẫn thiếu

Manifest transfer xác nhận BP_Sign, SM_Sign, M_Sign và T_Label đã vào đích. File văn bản bên ngoài còn yêu cầu `/Game/Campaigns/T_Week2.T_Week2`, nhưng không có asset được chọn nào lưu tham chiếu tới nó; consumer Week2 cũng chưa được triển khai. Người học kết luận “Migrate lỗi vì feature Week2 không chạy”.

Viết lại kết luận đúng thành ba phần: bằng chứng transfer hiện có, yêu cầu tích hợp chưa hoàn tất, và bước kế tiếp nếu được duyệt bổ sung. Không giả định plain string tự thành Soft Object Reference.

### Bài 5. Phân loại bằng chứng theo tầng

Có báo cáo sau:

1. Message Log của migration ghi đã copy xong, không có xung đột được ghi.
2. Ở đích, Blueprint Compile được, mesh/material path đúng.
3. PIE của map đích hiện PG-A và PG-B.
4. Sau mở lại đích, ProductId của Received_B trở về UNSET vì map chưa được lưu.
5. Chưa tạo bản game đóng gói.

Hãy đánh giá transport, cấu trúc, hành vi PIE, persistence và packaged runtime. Nêu bước sửa có phạm vi nhỏ nhất và vì sao không nên gọi toàn bộ kết quả PASS.

<details>
<summary>Gợi ý đối chiếu năm bài tập</summary>

**Bài 1.** Gốc hợp lý là BP_Stand và MI_Red. Tập cần kiểm gồm BP_Stand, SM_Stand, MI_Blue, MI_Red, M_Base, T_Grid, tức sáu package dự án theo dữ kiện. L_Showroom là consumer, không phải dependency phải có của Blueprint, và không thuộc yêu cầu. Chọn toàn bộ map sẽ mở rộng scope mà không cần thiết; chỉ chọn BP sẽ chưa bảo đảm biến thể Red.

**Bài 2.** Không chấp thuận overwrite. Hai map đích là consumer có thể bị đổi kết quả. Skip parent rồi nhận MI mới là một lượt có nội dung pha trộn chưa đạt, không phải giải pháp hợp nhất. Cần full path/loại và graph/property của cả hai phiên bản, danh sách consumer đích kèm phạm vi reference quan sát, và mốc/revision có thể phục hồi. Nếu có yêu cầu hợp nhất, cần người sở hữu đích duyệt và tiêu chí kiểm map riêng.

**Bài 3.** Package path là /Game/ParcelGarden/Textures/T_ParcelPatch; phần sau dấu chấm là tên object. File kỳ vọng là D:/UEStudy/Receiver/Content/ParcelGarden/Textures/T_ParcelPatch.uasset. Chọn D:/UEStudy/Receiver/Content. Nếu muốn cây Incoming, nhận và nghiệm thu trên bản thử đúng cấu trúc trước, rồi lập mapping Move bằng Editor, kiểm consumer và lưu/mở lại theo lượt riêng. Không kéo file thô để đổi path.

**Bài 4.** Bằng chứng hiện có chỉ bảo đảm tập package đã kiểm trong manifest; chưa tự chứng minh mọi tính năng. T_Week2 thuộc yêu cầu ngoài chưa được chọn như gốc và consumer cũng chưa có, nên chưa đủ cơ sở gọi công cụ lỗi. Khi được duyệt, bổ sung T_Week2 với inventory/xung đột/path và thiết kế consumer; sau đó kiểm đường tải và target cần thiết. Có ảnh trên đĩa vẫn không tương đương feature đã chạy.

**Bài 5.** Transport có báo cáo thành công cần lưu bằng chứng; cấu trúc đã kiểm đạt trong môi trường ghi; hành vi PIE ở lượt đó đạt kỳ vọng; persistence FAIL cho Received_B; packaged NOT RUN. Nhập lại đúng ProductId trên instance, lưu đúng map không lỗi, đóng/mở lại và kiểm PG-A/PG-B theo ca cần thiết. Không cần migration lại toàn bộ nếu package/class không sai. Kết quả cuối còn FAIL/NOT RUN ở hai tầng quan trọng nên chưa đạt toàn hợp đồng.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao map có sử dụng Blueprint không nhất thiết đi cùng khi chỉ chọn Blueprint làm gốc?
2. Tại sao một MI mới vào đích mà vẫn mở được chưa chứng minh parent đúng?
3. Sự khác nhau giữa file ảnh gốc, package texture và metadata source-file path là gì?
4. Tại sao không nên xem soft reference có kiểu và chuỗi ghép khi chạy là cùng một loại bằng chứng?
5. Nếu nguồn được lưu bằng engine mới hơn đích và asset không hiện, hành động nào cần tránh trước khi đánh giá tương thích?
6. Vì sao Source Control hoặc snapshot phải bảo vệ cả đích, không chỉ nguồn?
7. Một lượt PIE đúng cho biết điều gì, và chưa cho biết điều gì về cook, nền tảng và bản đóng gói?

<details>
<summary>Gợi ý trả lời bảy câu tự kiểm tra</summary>

1. Quan hệ có hướng: map là consumer đang tham chiếu Blueprint. Đi theo dependency từ Blueprint không mặc nhiên duyệt ngược tất cả nơi sử dụng. Tập gốc phải được chọn theo sản phẩm cần nhận.
2. Nó có thể trỏ vào package cùng địa chỉ nhưng nội dung khác đang có sẵn ở đích. Cần đọc Parent, graph và parameter contract, không chỉ kiểm cửa sổ MI mở được.
3. File ảnh gốc phục vụ biên tập/reimport; package texture là dữ liệu Unreal đã nhập và lưu; metadata có thể chỉ còn đường dẫn tới file không có trên máy nhận. Mỗi loại cần kiểm tồn tại và scope bàn giao riêng.
4. Soft reference được mô hình hóa trong property khác với một chuỗi được tạo từ dữ liệu ngoài ở runtime. Cần xem cơ chế cụ thể và kiểm đường tải; không suy graph hoặc Asset Report bao quát mọi đầu vào động.
5. Tránh ép sửa version/package, tạo bản trùng để che lỗi và Save hàng loạt consumer khi tham chiếu đang thành null. Giữ mốc, log và nguồn, thử nhánh tương thích trên bản sao đúng môi trường.
6. Migration có thể đụng package hoặc consumer đích đã tồn tại. Bản nguồn không chứa đầy đủ công việc riêng của bên nhận, nên không thể dùng nguồn để phục hồi mọi thứ ở đích.
7. PIE chứng minh lượt chạy Editor với map và cấu hình đã ghi có kết quả quan sát đó. Nó chưa là bằng chứng asset được cook đúng, plugin chạy trên target khác hoặc bản game độc lập đã đạt; những tầng đó cần artifact và phép thử riêng.

</details>

## 16. Checklist nghiệm thu và phiếu bàn giao

### 16.1. Mẫu dữ liệu bàn giao trung thực

Mẫu dưới đây thể hiện **ý định và kỳ vọng**, chưa ghi kết quả thực thi. Thay trạng thái sau khi có bằng chứng thật, không đổi tất cả thành PASS cùng lúc.

```json
{
  "caseId": "PG-MOVE-01",
  "sourceProject": "ParcelGarden_Source",
  "sourceCheckpoint": "S0",
  "targetProject": "ParcelGarden_Target",
  "targetCheckpoint": "T0",
  "selectedRootPackages": [
    "/Game/ParcelGarden/Blueprints/BP_ParcelDisplay",
    "/Game/ParcelGarden/Materials/MI_ParcelSunset"
  ],
  "requiredProjectPackages": [
    "/Game/ParcelGarden/Textures/T_ParcelPatch",
    "/Game/ParcelGarden/Materials/M_ParcelPatch",
    "/Game/ParcelGarden/Materials/MI_ParcelSea",
    "/Game/ParcelGarden/Materials/MI_ParcelSunset",
    "/Game/ParcelGarden/Meshes/SM_ParcelCube",
    "/Game/ParcelGarden/Blueprints/BP_ParcelDisplay"
  ],
  "outOfScopeForMainTransfer": [
    "/Game/ParcelGarden/Maps/L_ParcelSource",
    "/Game/ParcelGarden/Offers/T_OfferCard"
  ],
  "targetConsumerMap": "/Game/ReceivingLab/Maps/L_ParcelTarget",
  "expectedTargetConsumers": [
    {
      "actorLabel": "Received_A",
      "productId": "PG-A",
      "locationCm": [-150, 0, 50],
      "rotationDeg": [0, 0, 0],
      "actorScale": [1, 1, 1],
      "materialSlot0": "/Game/ParcelGarden/Materials/MI_ParcelSea"
    },
    {
      "actorLabel": "Received_B",
      "productId": "PG-B",
      "locationCm": [150, 0, 50],
      "rotationDeg": [0, 0, 0],
      "actorScale": [1, 1, 1],
      "materialSlot0": "/Game/ParcelGarden/Materials/MI_ParcelSunset"
    }
  ],
  "observedTargetConsumersAfterReopen": null,
  "overwriteApproved": false,
  "transport": {
    "status": "NOT RUN",
    "actualCopiedPackages": [],
    "conflicts": []
  },
  "verification": {
    "packageIdentity": "NOT RUN",
    "referenceContract": "NOT RUN",
    "blueprintCompile": "NOT RUN",
    "pieBehavior": "NOT RUN",
    "reopenPersistence": "NOT RUN",
    "packagedRuntime": "NOT RUN"
  },
  "sourceImageDelivery": "REQUIRES EXPLICIT SCOPE",
  "externalRequirement": "PG-EXT-01 NOT IMPLEMENTED"
}
```

Mảng conflicts rỗng trong mẫu chưa có thực thi nghĩa là chưa ghi nhận, không phải đã chứng minh không có xung đột. Tương tự, `observedTargetConsumersAfterReopen: null` chưa có dữ liệu quan sát; không chép mảng expected sang observed để hoàn tất mẫu. Khi dùng thực tế, kèm đường dẫn/revision/ảnh hoặc log tương ứng cho mỗi kết quả.

**Cổng nghiệm thu PG-MOVE-01:** chỉ chốt phạm vi tái sử dụng trong Editor khi các phép PG-01–PG-06 ở mục 10.4 đã có bằng chứng đạt, không còn xung đột PG-07 chưa xử lý, và hai consumer sau mở lại khớp mảng expected trên đúng map đích. Nếu persistence sai, ghi FAIL và sửa dữ liệu/map cần lưu; nếu không thể đọc package do môi trường, ghi BLOCKED kèm điều kiện gỡ chặn. PG-EXT-01 vẫn chưa triển khai và packaged runtime vẫn NOT RUN khi chưa thử; hai phần này không được lẫn vào tuyên bố đã hoàn tất tính năng hoặc đã đạt phát hành.

### 16.2. Checklist có thể kiểm tra

- [ ] Ghi đúng .uproject nguồn và đích, phiên bản engine đầy đủ và mốc S0/T0.
- [ ] Xác định output cần nhận bằng một câu, không chỉ bằng tên folder.
- [ ] Ghi BP_ParcelDisplay và MI_ParcelSunset thành hai gốc có chủ ý.
- [ ] So sáu full package path với quan hệ đã lưu ở nguồn, giải thích mọi mục phát sinh.
- [ ] Kiểm đích theo full path, không chấp thuận overwrite chưa được duyệt.
- [ ] Chọn Content của đúng dự án nhận, không tự đổi namespace bằng folder đích con.
- [ ] Giữ Asset Report và Message Log thực tế riêng với manifest kỳ vọng.
- [ ] Mở từng lớp BP/mesh/MI/material/texture ở đích, đọc property thay vì chỉ thumbnail.
- [ ] Dựng hai consumer đích với ProductId và material override theo bảng.
- [ ] Ghi kết quả PIE thật hoặc NOT RUN, không giả lập log để hoàn tất báo cáo.
- [ ] Lưu đúng map và mở lại đích; đối chiếu persistence không dựa trên ảnh trước Save.
- [ ] Kiểm file nguồn biên tập và đầu vào tích hợp riêng nếu hợp đồng cần chúng.
- [ ] Giữ PG-EXT-01 ngoài trạng thái “tính năng hoàn tất” cho tới khi có consumer thật.
- [ ] Ghi packaged runtime NOT RUN nếu chưa có bản build và phép thử tương ứng.
- [ ] Giữ nguồn/mốc phục hồi; không xóa hoặc dọn dự án thật như phần tự động của migration.

Sản phẩm bàn giao tốt cho người nhận biết **đã có gì, dựa trên bằng chứng nào và còn giới hạn gì**. Giá trị của Migrate không chỉ là bớt thao tác copy; nó nằm ở khả năng chuyển một tập nội dung có danh tính và kiểm lại được, mà không đánh đổi dữ liệu của dự án nhận để lấy một thông báo thành công.

## Tài liệu tham khảo

Các liên kết trọng tâm dưới đây và các nguồn đã dẫn trong bài là tài liệu Epic cho Unreal Engine 5.6. Recipe ParcelGarden, byte ảnh mẫu, manifest và bài tập là tình huống học tập trong bài, không phải kết quả Epic đã thử cho dự án của bạn.

- [Migrating Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6): tập gốc, Asset Report, Content đích và thông báo xung đột.
- [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): package/object path và thao tác nội dung trong Editor.
- [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): hướng tham chiếu và phạm vi truy vấn.
- [Referencing Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6): hard/soft reference và cơ chế tải.
- [Versioning of Assets and Packages](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine?application_version=5.6): version và rủi ro khi dữ liệu không tương thích.
- [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): ranh giới build, cook, stage và runtime target.
