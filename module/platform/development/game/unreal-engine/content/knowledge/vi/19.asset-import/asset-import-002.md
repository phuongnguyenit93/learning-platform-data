# Nhập Static Mesh và kiểm tra pivot, vật liệu cùng collision

> **Trọng tâm:** Một tệp FBX được nhập không có lỗi chưa chắc đã tạo đúng tài nguyên cần dùng. Bài này đưa một khung bảng trưng bày của bảo tàng ảo vào Unreal Engine, rồi kiểm riêng hình học, điểm đặt, phần vật liệu và hình va chạm. Hình nhìn đúng ở một góc không được dùng để bỏ qua ba phần còn lại.
>
> **Nguyên tắc cốt lõi:** Giữ riêng nguồn xuất, cấu hình import, dữ liệu của Static Mesh asset và thiết lập của từng component trong level. Chỉ kết luận tới lớp đã có bằng chứng; không dùng scale, material override hoặc collision complexity của instance để che lỗi ở nguồn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập một hợp đồng nhập Static Mesh có kích thước, hướng, gốc local, vùng vật liệu và biểu diễn collision rõ ràng.
- Phân biệt vị trí pivot của asset với vị trí Actor, relative transform của component và tâm bounds.
- Nhập một render mesh cùng các convex collision mesh được đặt tên đúng, không vô tình tạo thêm asset render từ các hình phụ.
- Đối chiếu slot, vùng tam giác và material thực đang dùng; phân biệt sửa mặc định asset với override một instance.
- Dùng Static Mesh Editor cùng một Blueprint kiểm tra hữu hạn để đọc bounds, transform, material và kết quả query của đúng component.
- Tách lỗi import, lỗi đặt trong level, lỗi chính sách collision và dữ liệu chưa đủ xác nhận.
- Reimport một thay đổi có kiểm soát, lưu trước–sau và kiểm hồi quy mà không ghi đè nguồn duy nhất một cách mù quáng.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Sản phẩm dùng FBX, Static Mesh Editor và Blueprint để người học nhìn rõ các lớp dữ liệu. Không yêu cầu C++, automation import, Python hay một công cụ DCC cụ thể. Người học cần biết tạo Actor Blueprint, biến struct/array, Branch, For Each Loop, các node vector và Output Log.

**Giới hạn xác nhận:** đây là đặc tả để dựng lại. Chưa có tệp FBX được xuất, asset được import, Blueprint được biên dịch hoặc level được chạy kèm bài. Các bảng nghiệm thu hiện là **NOT RUN**. Tọa độ và đáp án tính tay là dữ kiện thiết kế, không phải số đo từ Unreal. Fixture chỉ là khung trưng bày ảo, không phải thiết kế kết cấu hoặc hướng dẫn chế tạo vật thể ngoài đời.

Tài liệu Editor được đối chiếu với UE 5.6; API tham chiếu cụ thể dùng UE 5.5. Engine của dự án người học chưa biết. Ghi phiên bản và importer thực sự đang chạy trước khi áp dụng tùy chọn; một hộp thoại Interchange không được coi là cùng bộ tùy chọn với FBX Import Options chỉ vì đều nhận đuôi .fbx.

## 1. Câu hỏi đúng sau khi bấm Import

Không hỏi chung “mesh đã vào chưa?”. Hỏi từng câu có đầu ra kiểm được:

| Lớp | Câu hỏi | Bằng chứng phù hợp | Điều chưa được chứng minh |
|---|---|---|---|
| Nguồn | Đã xuất đúng render mesh và ba hình collision chưa? | Inventory nguồn, tên object, miền tọa độ, phiên bản exporter | Asset trong Unreal đã nhận đúng |
| Import | Dùng pipeline nào, với thiết lập nào? | Manifest và log của lượt import | Hình học, vật liệu và collision đều đạt |
| Asset | Bounds, slot và simple shapes là gì? | Static Mesh Editor, dữ liệu đọc từ asset/component chuẩn | Mọi instance trong level dùng cùng cấu hình |
| Instance | Component có đúng asset, transform và response không? | Details và snapshot của đúng component | Người dùng đi qua được hoặc chữ dễ đọc |
| Quan sát | Query gặp gì ở các điểm đã định nghĩa? | Row có Start/End, loại query, component và kết quả | Mọi bề mặt, mọi dạng movement hoặc hiệu năng |

Ví dụ: asset cao 200 cm nhưng Actor scale Z=0.5 có thể nhìn như cao 100 cm. Nếu chỉ chụp viewport, người khác không biết đó là lỗi nguồn hay chủ ý placement. Tương tự, một Actor có material override đúng có thể che việc asset mặc định trỏ sai material. Khi kéo một instance mới vào level, lỗi xuất hiện lại.

Trace clear có thể do lỗ thật, policy Ignore, sai world hoặc đoạn lệch. Cần cả positive/negative controls; cả bộ clear không chứng minh lỗ thông đúng.

## 2. Mô hình tư duy: nguồn, asset và component

### 2.1. Mesh không đồng nghĩa Actor

Static Mesh asset chứa dữ liệu dùng lại. StaticMeshComponent dùng asset ấy trong một world và có transform, material override, collision enabled/response của nó. StaticMeshActor là một cách đặt component đó trong level; không phải mỗi Actor tự chứa một bản độc lập của toàn bộ nguồn hình học.

Hậu quả thực hành: sửa default material của asset và sửa material trên component không có cùng phạm vi. Bài tạo hai instance A/B của cùng một asset để việc khác biệt ấy có thể quan sát rõ. Mục tiêu không phải tối ưu số Actor mà là kiểm đúng nguồn của thay đổi.

### 2.2. Pivot không phải tâm bounds

Pivot của fixture là gốc local (0,0,0). Bounds có Min/Max bao các đỉnh; tâm bounds có thể nằm trong khoảng rỗng, không cần trùng vật liệu hoặc collision. Với khung chữ Π dưới đây, tâm bounds là (80,10,100), còn pivot ở chân trái phía sau. Cả hai đều hợp lệ nhưng phục vụ những câu hỏi khác nhau.

Đổi Actor Location làm dời instance, không tự sửa gốc của mesh asset. Kéo gizmo pivot tạm trong viewport cũng không phải bằng chứng đã thay vị trí đỉnh tương đối với gốc asset. Sau import cần kiểm mesh ở transform chuẩn và kiểm lại một phép xoay, không chỉ căn thủ công cho đẹp.

### 2.3. Vật liệu có ít nhất ba quan hệ

Cần giữ riêng: tên/ID vùng vật liệu của nguồn, material slot của Static Mesh và MaterialInterface đang được component trả về tại slot ấy. Tên giống nhau không chứng minh cùng asset; một thumbnail màu cam không chứng minh vùng tam giác đã gán đúng.

Fixture dùng hai vùng đơn giản, không dựa vào texture từ DCC. Nhờ vậy lỗi UV/texture không bị trộn vào bài kiểm slot. Tài nguyên cuối vẫn cần audit UV nếu sản phẩm dùng texture; vật liệu Unlit đơn sắc chỉ là dụng cụ chẩn đoán cho bài.

### 2.4. Collision là dữ liệu khác hình render

Khung có lỗ lớn ở giữa. Một box bao toàn khung sẽ lấp lỗ trong simple collision dù hình render không thay. Nếu đặt Use Complex Collision As Simple, một yêu cầu simple có thể dùng tam giác thay vì bộ hull đang muốn kiểm. Kết quả “đi qua được” khi đó không xác nhận ba hull đã import đúng.

Trong baseline, chọn **Simple And Complex** tường minh để phân biệt hai đường query. Khối khung không mô phỏng vật lý. Bài không suy từ line query sang khả năng đi của Character, không dùng hiệu ứng va đập hoặc mô phỏng vật thể để nghiệm thu nguồn.

## 3. Sản phẩm mẫu: Museum Frame Import Lab

### 3.1. Đầu vào, đầu ra và phạm vi

Đầu vào là một render object tên SM_MuseumFrame, ba object UCX và một manifest nguồn MFI-R01. Đầu ra cần dựng gồm Static Mesh asset, hai diagnostic material, level L_FrameImportAudit, hai StaticMeshActor A/B và BP_FrameImportAudit đọc dữ liệu theo một lần thử hữu hạn.

Thư mục tài nguyên đề xuất trong Content Browser là /Game/MuseumImportLab. Đây là địa chỉ của project thực hành do người học tạo, không phải đường dẫn tới tài liệu bài học. Không import vào thư mục asset đang được nhiều màn sử dụng khi chưa có baseline.

| Tài nguyên | Vai trò |
|---|---|
| SM_MuseumFrame.fbx | Một render mesh và ba collision object cùng lượt xuất |
| SM_MuseumFrame | Asset baseline sau import |
| M_DiagFrame / M_DiagHeader | Hai material chuẩn để đọc vùng gán |
| SM_MuseumFrame_R02 | Bản import độc lập của nguồn thay đổi ở ca so sánh |
| L_FrameImportAudit | Level nhỏ, không streaming, không đồ trang trí chặn query |
| A_Frame / B_Frame | Hai instance baseline cùng asset, transform khác nhau |
| BP_FrameImportAudit | Chỉ đọc, không sửa mesh, material hoặc collision |

Fixture không cần Character, HUD hoặc plugin bên thứ ba. Các số là dữ kiện thiết kế có thể tính tay.

### 3.2. Hợp đồng hình học local

Đơn vị mong muốn sau import là cm. Trục X sang phải của khung khi nhìn từ Y âm, Z hướng lên, bề dày theo Y. Khung có ba hộp kín, mặt phẳng, không bevel trong baseline. Gộp ba phần render thành đúng một object, giữ hai vùng vật liệu theo bảng:

| Phần render | X min..max | Y min..max | Z min..max | Vùng vật liệu |
|---|---:|---:|---:|---|
| LeftPost | 0..20 | 0..20 | 0..180 | Frame |
| RightPost | 140..160 | 0..20 | 0..180 | Frame |
| Header | 0..160 | 0..20 | 180..200 | Header |

Hộp kín có mặt trong dư ở chỗ nối; đây không phải asset production tối ưu. Chốt triangulation trước export, không gộp collision vào render.

Miền bounds mong muốn là Min=(0,0,0), Max=(160,20,200). Khoảng rỗng giữa chân có X từ 20 tới 140 và Z từ 0 tới 180, nhưng các ca query chủ động tránh mép. Mặt trước để quan sát ở Y=0; nhìn từ Y âm về Y dương. Đánh dấu hướng trong manifest bằng một sơ đồ hoặc ảnh DCC, không bằng suy đoán “Front” của mỗi công cụ.

Ba collision object là các convex box kín. Dùng tên chính xác:
```text
Render: SM_MuseumFrame
UCX_SM_MuseumFrame_00: X[0,20], Y[0,20], Z[0,179.5]
UCX_SM_MuseumFrame_01: X[140,160], Y[0,20], Z[0,179.5]
UCX_SM_MuseumFrame_02: X[0,160], Y[0,20], Z[180.5,200]
```

Hai khe 1 cm giữa collision chân và thanh trên được khai báo để các hull không xuyên nhau. Chúng không phải lỗ render, không nằm trong miền được query ở baseline và không được che trong hồ sơ. Nếu sản phẩm thật cần block chính xác tại nối, phải thiết kế lại collision và kiểm thêm ca mép. Không gọi fixture này là nghiệm thu kín mọi bề mặt.

### 3.3. Những thứ cố ý không có

Baseline dùng LOD0, không animation, Nanite, texture, WPO hoặc scale âm/không đều. Bounds extension hai phía bằng 0, component Bounds Scale=1. Thay các mục này cần revision mới; baseline không đại diện toàn bộ asset production.

### 3.4. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 4–9 triển khai cùng một Museum Frame Import Lab: audit nguồn → import có manifest → kiểm asset → đặt hai instance → thu snapshot/query → đọc lại → đối chiếu → thử revision và phục hồi. Người nhận cần dựng được cả đường ấy, không chỉ ghép một node trace vào level bất kỳ. Đầu vào là một render object, ba UCX và hợp đồng MFI-R01; đầu ra gồm asset/level/graph đúng revision cùng hồ sơ từng cổng, kể cả phần chưa thực hiện.

| Cổng bàn giao | Bằng chứng cần nối với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn và import | Inventory object, gốc/miền local, tệp revision và pipeline/options của cùng lượt | Dừng trước Editor audit; không dùng tên FBX hoặc thumbnail thay nội dung thực |
| Asset | Bounds/pivot, hai slot/vùng tam giác, ba hull và complexity cùng revision | Giữ mismatch theo lớp; không thêm shape hay đổi material để giấu nguồn sai |
| Placement | A/B cùng asset, đúng component/owner, hai transform và policy query | REJECT trước query nếu guard không đạt; Actor được căn đẹp chưa xác nhận pivot |
| Capture | Before/After, 24 lời gọi thật và raw row có InstanceId/ProbeId/complexity | Giữ CaptureInvalid và count thực khi chưa đủ; không pad hoặc chép Expected thành Observed |
| Kết luận | CaptureOutcome, từng mismatch và bằng chứng Editor cùng TestRevision | Đủ coverage không bù oracle sai; Clear không được biến thành impact ở gốc |
| Chuyển giao | Baseline, R02 riêng, đường phục hồi bốn cổng và Unknowns còn truy nguyên | Chưa làm giữ NOT RUN; ảnh hoặc bool không thay kiểm shading/movement/cost |

Bảy lựa chọn ở mục 6.3 cần dấu vết cụ thể: một render/tệp ở inventory; lỗ ở positive/negative controls; pivot góc ở Min/Max và phép xoay; vật liệu chẩn đoán ở slot highlight; hai instance ở snapshot identity; complexity ở Editor audit; số query hữu hạn ở QueryInvocations. Chúng có đánh đổi đã nêu, không phải cấu hình tối ưu cho mọi asset.

**Ngoại lệ cần bàn giao rõ:** bộ thu có đủ 24 row nhưng simple GAP gặp Target còn complex GAP Clear. Có thể đã thu một bộ dữ kiện hoàn chỉnh; chưa được ghi toàn bộ asset PASS. Giữ raw row, complexity, overlay và revision, rồi kiểm hình simple thực. Không tự thêm target vào ignore list hoặc đổi oracle. Nếu thiếu flag/overlay, kết luận nguyên nhân phải hoãn dù pattern có vẻ quen.

## 4. Chuẩn bị nguồn và chọn đúng lượt import

### 4.1. Phiếu nguồn phải có trước hộp thoại

Giữ nguồn và FBX R01 không đổi làm baseline. Phiếu nguồn có:

```text
FixtureRevision = MFI-R01
SourceRenderObject = SM_MuseumFrame
SourceRenderObjects = 1
CollisionObjects = 3, tên theo bảng 3.2
ExpectedLocalMin = (0,0,0) cm
ExpectedLocalMax = (160,20,200) cm
ExpectedSlotNames = Frame, Header
ExpectedSlotIndices = 0, 1
SourceUnits / DCCVersion / ExporterVersion / FBXVersion
ImportPipeline / EngineVersion / ImportOptionsEvidence
RuntimeEvidence = NOT RUN
```

Expected không được chép thành Observed. Giữ ảnh/đỉnh đại diện để kiểm hướng/kích thước; exporter thiếu profile thì hiệu chuẩn riêng trước, không đổi import scale tùy lượt.

Theo [FBX Static Mesh Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6), pipeline FBX của Unreal dùng phiên bản FBX 2020.2 và nhận custom collision theo tên gắn với render mesh. Bài xuất một render object mỗi tệp để không lẫn phạm vi nhận collision giữa nhiều mesh. Đây là giới hạn của workflow đã chọn, không phải kết luận mọi định dạng đều có cùng quy tắc.

### 4.2. Chuẩn bị object trước export

Kiểm tên render object, gốc, kích thước và material assignment trong DCC; không chỉ nhìn tên file. Ba phần render phải cùng nằm trong một object có gốc theo hợp đồng. Ba collision object vẫn riêng, kín và convex, không có material dùng để nhận diện trong Unreal.

Kiểm transform render/collision, không giữ scale âm/không đều trong hierarchy. Apply/freeze tùy DCC nhưng phải giữ đúng miền tọa độ và gốc; đọc lại cả render lẫn collision sau thao tác.

Triangulate render có kiểm soát; kiểm normal hướng ra ngoài. Với ba hộp đơn giản, đường tam giác ít ảnh hưởng hình bóng nhưng vẫn cần biết nguồn nào quyết định. Không bật Two Sided material để che normal ngược rồi kết luận nguồn đã đạt.

Chọn đúng render và ba collision object khi export. Không xuất camera, light, helper hoặc một bản render ẩn khác. Các UCX phải có tên trùng render object, kể cả chữ hoa/thường và phần hậu tố. Không dựa vào tên collection thay tên object. Ghi số object trong cửa sổ export hoặc inventory DCC.

Sửa DCC sau export không tự cập nhật FBX. Ghi revision của đúng tệp được nhập; ngày sửa file không thay manifest.

### 4.3. Đường import baseline

Trong project thực hành, tạo thư mục Content đích trống. Dùng Import trong Content Browser, không dùng Import Into Level cho baseline này: bài cần một asset dùng lại rồi tự đặt hai instance. Chọn đúng FBX R01 và xác nhận loại nhập là Static Mesh, không Skeletal Mesh.

Bài chốt **FBX Import Options** theo [tham chiếu UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6). Nếu thấy Interchange Pipeline Configuration, lập baseline Interchange riêng hoặc dùng project thực hành có workflow FBX được xác nhận. Không ánh xạ tên trường bằng đoán, đổi pipeline cùng nguồn hoặc tắt toàn bộ plugin để chữa.

Các lựa chọn của R01:

| Nhóm | Giá trị cần chốt | Vì sao dùng trong fixture |
|---|---|---|
| Loại | Static Mesh; không animation/skeleton | Nguồn là hình tĩnh |
| Combine Meshes | Tắt | Một render object; không hợp thức hóa object dư bằng combine |
| Collision | Import collision; Auto Generate Collision tắt | Kiểm đúng ba UCX, không dùng shape sinh thay |
| One Convex Hull per UCX | Bật | Mỗi object nguồn đã là một box convex |
| Transform Vertex to Absolute | Tắt | Không dựa vào transform hierarchy ngoài hợp đồng |
| Bake Pivot in Vertex | Tắt | Gốc đã chuẩn bị ở nguồn, không thêm bước bake pivot |
| Import Translation / Rotation | (0,0,0) | Không bù nguồn lệch ở cửa import |
| Import Uniform Scale | 1 | Phép chuyển đơn vị thuộc profile đã chốt |
| Convert Scene / Convert Scene Unit | Bật và ghi bằng chứng | Đối chiếu hệ trục, đơn vị nguồn có metadata đúng |
| Force Front XAxis | Tắt trong profile này | Hướng nguồn đã hiệu chuẩn theo hệ đích |
| Normal Import Method | Import Normals | Giữ normal nguồn, engine tính tangent |
| Remove Degenerates | Bật | Không chủ ý giữ tam giác suy biến |
| Import Mesh LODs / Build Nanite | Tắt | Chỉ LOD0 của baseline |
| Material Import Method | Do Not Create Material | Dùng material chẩn đoán được tạo riêng |
| Import Textures | Tắt | Không có texture trong phép thử |

Hướng và đơn vị vẫn cần readback. Nếu thiếu tùy chọn, kiểm advanced/filter rồi phiên bản/pipeline; không đi tiếp bằng giả định.

Bảng mang giá trị thực hành, không phải cấu hình mặc định của Unreal. Với bản engine đã đổi tên tùy chọn, đối chiếu nghĩa qua tài liệu hoặc schema, lưu ảnh trường thực. [FbxMeshImportData, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/FbxMeshImportData?application_version=5.6) dùng ở đây để tra ý nghĩa dữ liệu, không yêu cầu chạy Python.

Bấm Import rồi đọc log. Lưu warning với tên cụ thể; không gom tất cả warning thành “không đáng kể”. Nếu thiếu smoothing/normal, collision không nhận hoặc nguồn có object dư, dừng trước ca level. Content Browser phải có đúng asset mesh mong đợi, không có mesh render UCX. Nếu có vật liệu/texture ngoài kế hoạch, ghi inventory và điều tra pipeline/options, không xóa ngay để giấu sai khác.

## 5. Kiểm asset trong Static Mesh Editor

### 5.1. Chứng cứ hình học và pivot

Mở SM_MuseumFrame trực tiếp từ Content Browser. Chọn LOD0, bật hiển thị bounds/pivot và xem các góc orthographic. Ghi Approx Size cùng hình ở phía trước và bên cạnh. Approx Size là tín hiệu đầu, không thay Min/Max ở Blueprint dưới đây.

Ở transform chuẩn, bề rộng phải là 160, bề dày 20, chiều cao 200. Tâm bounds (80,10,100) không ở pivot. Không sửa pivot/đỉnh trong buổi kiểm để che lỗi. Ghi sai khác rồi sửa nguồn theo revision.

Kiểm khung rỗng giữa hai chân. Nếu nhìn như hình đặc, xem wireframe, backface và material; đừng vội kết luận collision. Ngược lại, nhìn xuyên lỗ chưa nói gì về simple shapes.

Dùng [Static Mesh Editor UI, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-editor-ui-in-unreal-engine?application_version=5.6) để tìm các overlay pivot, bounds, simple/complex collision và slot. Đây là công cụ quan sát, không phải bản chứng nhận tự động.

### 5.2. Hai material có mục đích chẩn đoán

Tạo M_DiagFrame là Surface/Opaque/Unlit, Constant3Vector=(0.1,0.35,0.7) nối Emissive Color. Tạo M_DiagHeader tương tự với (0.9,0.3,0.05). Không dùng WPO, texture hoặc Two Sided. Màu chỉ giúp nhận vùng; ghi tên Frame/Header trên phiếu để người không phân biệt màu vẫn đọc được kết quả qua slot và vùng được highlight.

Trong asset, kiểm hai slot tên Frame và Header, lần lượt index 0 và 1 theo hợp đồng nguồn. Assign M_DiagFrame vào Frame, M_DiagHeader vào Header rồi Save asset. Dùng chức năng highlight/isolate slot nếu phiên bản có để xác nhận hai chân thuộc Frame và thanh trên thuộc Header.

Nếu vùng tam giác bị đảo, việc đổi hai material cho trông đúng chỉ che việc source mapping sai. Báo SLOT_REGION_MISMATCH, sửa assignment/order ở nguồn hoặc ghi một revision tái ánh xạ có chủ ý. Không đổi riêng ExpectedSlotIndex sau khi nhìn kết quả.

Theo [Using Materials With Static Meshes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-materials-with-static-meshes-in-unreal-engine?application_version=5.6), material trên instance và default material trong Static Mesh Editor có phạm vi khác nhau. Bài kiểm cả asset mặc định lẫn giá trị component đọc được, vì một override có thể làm hai lớp trông giống nhau.

### 5.3. Simple collision không được lấp khoảng rỗng

Bật Simple Collision, ẩn overlay complex nếu đang gây rối. Đếm ba hull và đối chiếu vị trí với bảng 3.2. Không chỉ nhìn “có màu xanh”. Hull bao từ X=0 đến 160, Z=0 đến 200 duy nhất là sai baseline dù số primitive=1 có vẻ gọn.

Không thêm Auto Convex để bù UCX không nhận. Các lệnh Add Simple Collision có thể thêm shape vào bộ đang có; cần kiểm inventory trước và sau mỗi thao tác. [Setting Up Collisions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6) mô tả việc thêm/xóa và chỉnh shape trong Editor. Bài baseline không chỉnh tay collision sau import, để kiểm đúng đường từ nguồn.

Đặt Collision Complexity=Simple And Complex và Save. Với [Simple versus Complex Collision, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.6), yêu cầu simple và complex có thể được ánh xạ khác nhau theo cờ này. Ghi cờ cùng ảnh hull; chỉ ghi bTraceComplex=false mà không ghi asset complexity là thiếu ngữ cảnh.

Hull count không xác nhận kích thước; sáu điểm query không phủ mọi cạnh. Cần cả audit shape lẫn hành vi mẫu.

## 6. Lắp level: hai instance để phát hiện bù trừ

### 6.1. Bố cục cố định

Tạo level nhỏ L_FrameImportAudit, không World Partition/streaming. Có thể thêm floor và ánh sáng để xem, nhưng floor cùng mọi marker phải Ignore Visibility và không nằm trong nhóm target. Không đặt kính, bảng phụ hoặc Blocking Volume trong hai vùng query.

Đặt hai StaticMeshActor từ đúng SM_MuseumFrame:

| Actor | Location | Rotation (Pitch,Yaw,Roll) | Scale |
|---|---|---|---|
| A_Frame | (0,0,0) | (0,0,0) | (1,1,1) |
| B_Frame | (400,0,0) | (0,90,0) | (1,1,1) |

Với mỗi StaticMeshComponent: Mobility Static, Simulate Physics=false, Collision Enabled=Query Only, Object Type=WorldStatic, Visibility=Block, Generate Overlap Events=false. Các channel khác giữ theo profile nhưng phải ghi trong manifest; chúng không được dùng làm bằng chứng ở bài. Không attach Actor, không relative offset phụ, không material override baseline.

Frame là vật trưng bày, không để người chơi chui qua. Lỗ được query để kiểm hình collision, không để suy an toàn di chuyển. Nếu sau này cần Character, thêm một vòng nghiệm thu movement với capsule, response và camera riêng.

### 6.2. Phép tính pivot độc lập

Với B xoay yaw +90, một điểm local (x,y,z) được đặt thành (400-y,x,z) trong fixture. Vì vậy local origin vẫn ở (400,0,0), không chuyển tới tâm khung. Ba điểm tham chiếu:

| Local | World của A | World của B |
|---|---|---|
| O=(0,0,0) | (0,0,0) | (400,0,0) |
| X=(160,0,0) | (160,0,0) | (400,160,0) |
| Z=(0,0,200) | (0,0,200) | (400,0,200) |
| C=(80,10,100) | (80,10,100) | (390,80,100) |

Đây là oracle số học của transform, không đo đỉnh. Một Blueprint Transform Location đúng sẽ làm đúng bảng ngay cả khi mesh nguồn lệch pivot. Do đó phải kiểm đồng thời local bounds, gốc hiển thị và hình nguồn; không dùng riêng phép đổi điểm để ký pivot.

World axis-aligned bounds của A là [(0,0,0),(160,20,200)]. Của B là [(380,0,0),(400,160,200)] nếu không có bounds extension. Nếu thấy world size thay bề rộng với bề dày ở B thì có thể hoàn toàn đúng vì hộp world bao mesh đã xoay. Không dùng world AABB làm local size mà bỏ rotation.

### 6.3. Quyết định thiết kế và đánh đổi

| Quyết định | Lý do | Giá phải chấp nhận |
|---|---|---|
| Một render object/tệp | Gắn rõ ba UCX với một asset | Chưa kiểm batch import nhiều mesh |
| Khung có lỗ | Phát hiện box đơn lấp khoảng rỗng | Không đại diện mọi topology |
| Pivot ở chân trái sau | Dễ tính vị trí đặt và xoay | Không tối ưu cho mọi thao tác mỹ thuật |
| Material Unlit đơn sắc | Tách mapping khỏi ánh sáng/texture | Chưa kiểm chất lượng shading sản phẩm |
| Hai instance cùng asset | Phát hiện instance che lỗi default | Cần kiểm owner/transform riêng |
| Simple And Complex rõ | Giữ hai đường query phân biệt | Chưa đánh giá chi phí hay physics simulation |
| Query hữu hạn, không Tick | Dễ đối chiếu từng mẫu và kết thúc | Không phát hiện chuyển động xảy ra sau lượt |

## 7. Blueprint kiểm tra: một lần chạy, hai snapshot

### 7.1. Mục đích và đường thực thi

BP_FrameImportAudit là Actor chỉ có DefaultSceneRoot, không PrimitiveComponent, không Tick, không input. Nó không import, reimport, đổi transform, Set Material hoặc sửa collision. Người dựng gán A_Frame, B_Frame và các Expected asset bằng Details trước Play. BeginPlay gọi RunAudit đúng một lần; muốn chạy ca khác thì dừng PIE, phục hồi baseline và mở world mới.

Chọn chạy phép query trong PIE để không nhập nhằng trạng thái scene-query của Editor. Audit asset/hull vẫn làm trước Play. Nếu Blueprint compile lỗi, lưu lỗi node/pin và giữ toàn bộ runtime NOT RUN; không dùng bảng đáp án dưới đây thay log.

Sơ đồ là luồng của chính Inspector:

```mermaid
flowchart TD
    A[BeginPlay một lần] --> B[Khóa trạng thái Capturing]
    B --> C[Kiểm hai Actor và Expected refs]
    C -->|Thiếu hoặc trùng| D[Rejected có Reason]
    C -->|Đủ| E[Đọc snapshot Before của A và B]
    E --> F[Kiểm điều kiện chạy query]
    F -->|Không hợp lệ| D
    F -->|Hợp lệ| G[Tạo CandidateRows rỗng]
    G --> H[Lần lượt hai instance]
    H --> I[Lần lượt sáu probe local]
    I --> J[Đổi hai đầu sang world]
    J --> K[Query simple rồi complex]
    K --> L[Lưu raw hit và phân loại]
    L --> M[Đủ hai mươi bốn hàng]
    M --> N[Đọc snapshot After]
    N --> O{Nguồn còn khớp Before}
    O -->|Không| P[CaptureInvalid giữ chẩn đoán]
    O -->|Có| Q[Commit report và đánh từng oracle]
    Q --> R[Captured Match hoặc Mismatch]
    D --> S[In một terminal]
    P --> S
    R --> S
```

Captured nghĩa là bộ dữ liệu hoàn chỉnh theo hợp đồng thu; Match nghĩa thêm các điều kiện kỳ vọng đã khớp. Cả hai không tự chứng nhận mesh đã đạt chất lượng hình ảnh, shading, mọi collision hay production.

### 7.2. Biến và dữ liệu cần tạo

Tạo Enum E_FrameAuditStage gồm Idle, Capturing, Rejected, CaptureInvalid, Captured. Tạo Enum E_ProbeObserved gồm Clear, Target, Foreign. Không dùng chuỗi màu xanh/đỏ làm dữ liệu trạng thái.

Các biến Instance Editable trên Inspector:

| Biến | Kiểu | Hợp đồng |
|---|---|---|
| ARef / BRef | StaticMeshActor reference | Hai Actor khác nhau, cùng level với Inspector |
| ExpectedMesh | Static Mesh reference | SM_MuseumFrame R01 |
| ExpectedFrameMat / ExpectedHeaderMat | Material Interface reference | Hai asset chẩn đoán khác nhau, không None |
| FixtureRevision | String | MFI-R01 của nguồn đang kiểm |
| SourceEvidenceId | String | Mã phiếu export/import/Editor đã audit |
| bEditorAuditRecorded | Boolean | Chỉ bật sau khi thực sự lưu phiếu, không là chứng nhận tự động |

Biến nội bộ: Stage=Idle, bTerminalWritten=false, RunId=0, CandidateRows array, CommittedRows array, BeforeSnapshots array, AfterSnapshots array, InvalidReason String, QueryInvocations Integer. Cả Candidate và Committed ban đầu rỗng. Inspector không dùng timer, latent action hoặc callback; không có nhu cầu giữ target qua Delay.

Struct ST_FrameSnapshot giữ dữ liệu để đối chiếu:

- InstanceId A/B, Actor/Component/Mesh/AttachParent references, ActorTransform và ComponentTransform.
- LocalMin/Max, NumMaterials, SlotNames, FrameIndex/HeaderIndex và hai Material reference.
- bMaterialsReadable, CollisionEnabled, VisibilityResponse, bSimulating, bStructReadable.
- BoundsMatch/TransformMatch/SlotSchemaMatch/MaterialMatch là kết quả so, không thay dữ liệu raw.

Struct ST_FrameProbe giữ ProbeId Name, LocalStart/LocalEnd Vector, ExpectedClass E_ProbeObserved, ExpectedLocalImpact Vector và bCheckImpact Boolean. ExpectedClass baseline chỉ Target hoặc Clear. Struct ST_FrameRow giữ InstanceId, ProbeId, bTraceComplex, WorldStart/End, bInvoked, bBlockingReturn, bStartPenetrating, ObservedClass, HitActor/HitComponent reference, ImpactPointWorld/Local, bImpactAvailable, bClassMatches và bImpactMatches.

ST_FrameReport giữ RunId, FixtureRevision, SourceEvidenceId, Before/After, Rows, QueryInvocations, CaptureOutcome, OracleMismatchCount và Unknowns. Report chỉ kết luận theo từng lớp.

Reference chỉ dùng trong world PIE. Hồ sơ chia sẻ ghi asset path, InstanceId và mã lượt; tên/path không thay identity check lúc query.

### 7.3. ReadSnapshot: đọc trước rồi mới so

Hàm ReadSnapshot nhận InstanceId và AStaticMeshActor, trả bReadable, Reason, Snapshot. Đầu hàm khởi tạo output mới. Nếu Actor invalid, trả ACTOR_MISSING. Lấy Get Static Mesh Component từ Actor; invalid hoặc Get Owner khác Actor thì trả COMPONENT_OWNER_MISMATCH. Không tìm “component đầu tiên trong cả world” để bù thiếu ref.

Lấy Static Mesh, transform, AttachParent, local bounds, số material và slot names. Các node thuộc [UStaticMeshComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5) và lớp cơ sở được dùng làm getter, không sinh geometry.

Với Get Local Bounds, giữ nguyên Min/Max và tính Size=Max-Min, Center=(Min+Max)/2 bằng vector. Dùng so từng thành phần, không lấy độ dài vector của Size rồi xem như chiều cao. Dung sai fixture: 0.1 cm cho local bounds; không dùng dung sai lớn hơn bề dày 20 để cho mọi mesh cùng qua.

Get Material Slot Names phải trả đúng hai tên theo index. Get Material Index với Frame/Header phải lần lượt là 0/1. Nếu index hợp lệ và NumMaterials=2, Get Material(index) rồi so reference với Expected material. Nếu không, đánh schema/material mismatch, không truy cập ngoài mảng. [UPrimitiveComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5) liệt kê các getter material, số phần tử và response dùng để kiểm lớp component.

So Location trong 0.1 cm, scale với 1 trong 0.0001. So rotation bằng angular distance, không so Euler 0 với 360. Dung sai hướng 0.01 độ thuộc fixture; trục A=(+X,+Y,+Z), B=(+Y,-X,+Z).

Actor và component không được attach; component là root của StaticMeshActor, component world transform phải khớp Actor. Nếu dùng một Blueprint wrapper có relative offset, đó là fixture khác; không đi tiếp và gọi pivot asset đã được kiểm bằng hợp đồng hiện tại.

ReadSnapshot trả bReadable=true khi đã đọc được dữ liệu với các guard hợp lệ, kể cả BoundsMatch=false. Phân biệt unreadable với dữ kiện đọc được nhưng trái oracle.

### 7.4. Điều kiện chạy query và điều kiện oracle

RunAudit bắt đầu chỉ khi Stage=Idle và chưa có terminal. Đặt Stage=Capturing trước mọi việc có thể return; tăng RunId lên1, clear candidate, QueryInvocations=0. Guard refs không None, ARef!=BRef, Expected materials khác nhau, FixtureRevision/SourceEvidenceId không rỗng và bEditorAuditRecorded=true.

Gọi ReadSnapshot cho A/B. Không readable thì Rejected với reason và không query. Nếu mesh ref không phải ExpectedMesh, component không Query Only, Visibility không Block, bSimulating=true, transform sai hoặc AttachParent khác None, cũng Rejected. Đây là điều kiện cần để 24 row còn diễn giải được theo đoạn local cố định.

BoundsMatch hoặc MaterialMatch sai không làm query biến mất: giữ các mismatch ấy trong report và vẫn thu dưới cảnh đã chuẩn nếu các guard query còn đạt. Nhưng người đọc phải biết query chỉ kiểm mesh thực đang dùng tại tọa độ đã định, không tự sửa phạm vi theo bounds bị sai. Lỗi scale import có thể làm cả bộ query khác oracle; không gọi đó là nguyên nhân đã chắc chắn chỉ từ pattern.

Slot schema sai vẫn thu query được vì collision không dựa vào material. Không sửa material tại runtime. Muốn khẳng định default asset không bị override cần kiểm Editor ở mục5, không có suy ngược chắc chắn từ Get Material của component.

Getter không thay audit FBX/hull. bEditorAuditRecorded chỉ khóa quy trình; bằng chứng Editor phải được giữ riêng.

## 8. Bộ probe có cả positive và negative control

### 8.1. Tọa độ local và kỳ vọng

Sáu đoạn đi theo chiều Y dương, đều bắt đầu ngoài bề dày và không nằm trên mép. Mỗi đoạn chạy một lần simple và một lần complex cho mỗi instance.

| ProbeId | LocalStart | LocalEnd | ExpectedClass | ExpectedLocalImpact |
|---|---|---|---|---|
| LEFT | (10,-60,80) | (10,80,80) | Target | (10,0,80) |
| RIGHT | (150,-60,80) | (150,80,80) | Target | (150,0,80) |
| TOP | (80,-60,190) | (80,80,190) | Target | (80,0,190) |
| GAP | (80,-60,100) | (80,80,100) | Clear | Không có |
| SIDE | (-30,-60,100) | (-30,80,100) | Clear | Không có |
| ABOVE | (80,-60,230) | (80,80,230) | Clear | Không có |

Dùng Make Array với đúng sáu struct theo thứ tự bảng. Không sinh tọa độ từ bounds hiện tại, vì làm vậy có thể để nguồn sai “tự chọn bài kiểm dễ hơn”. Tránh vùng seam Z=179.5..180.5 của UCX để baseline không nhập phép đơn giản hóa đã khai báo với lỗi lỗ lớn ở giữa.

Hai instance × sáu probe × hai mức complexity = 24 lời gọi có kế hoạch. Trong baseline, mỗi instance có sáu row Target (ba điểm×hai mức) và sáu row Clear. Toàn bộ bộ có12 Target/12 Clear. Đây là ExpectedCount, không phải số phải in giả cho đủ.

Không dùng FaceIndex để suy material ở simple hull. Row TOP là kiểm hình học của vùng thanh trên; assignment material vẫn được audit bằng slot highlight và data. Với complex query, có thể tra face trong bài nâng cao, nhưng đó không thay kiểm material pipeline hiện tại.

### 8.2. ExecuteProbe: đúng world, đúng target, không ignore để sửa kết quả

Hàm ExecuteProbe nhận InstanceId, TargetComponent, Transform đã snapshot, Probe và bTraceComplex; trả bReadable, Reason, Row. Nếu component invalid hoặc world/owner không còn đúng, trả false trước gọi.

Transform Location cả hai đầu local bằng **ComponentTransform**, không bằng riêng Actor Location. Dù baseline chúng trùng, chọn đúng phép đổi giúp không giấu việc trộn hai không gian. Lưu WorldStart/End vào Row trước query. Đoạn phải có chiều dài >0 và các số hữu hạn; bảng cố định vẫn cần guard nếu dữ liệu bị sửa trong ca âm.

Gọi Line Trace By Channel với Visibility, bTraceComplex theo lượt, Actors To Ignore là mảng rỗng, Draw Debug Type=None và Ignore Self=false. Inspector không có PrimitiveComponent, nên không cần ignore chính nó. Không ignore A/B hoặc vật che phát sinh; nếu vật lạ block trước target, report phải cho thấy Foreign thay vì âm thầm làm sạch đường.

Theo [LineTraceSingle, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5), node trả blocking hit đầu tiên theo channel. bInvoked=true chỉ được đặt ngay khi graph thực hiện node; nó không là một cờ xác nhận engine đã giải thích đúng toàn bộ scene.

Lưu Boolean return vào bBlockingReturn. Không có blocking hit: ObservedClass=Clear, bImpactAvailable=false, không đọc ImpactPoint mặc định như một giao điểm ở gốc world. Có blocking hit: Break Hit Result, lưu Actor/Component, bStartPenetrating và ImpactPoint. Nếu HitComponent==TargetComponent thì Target, còn lại Foreign, kể cả HitActor giống TargetActor nhưng component khác.

bStartPenetrating=true trái cấu hình đoạn ở ngoài shape; đánh mismatch, không dùng normal/impact ấy để kết luận mặt trước. Với Target và không start penetrating, Inverse Transform Location ImpactPointWorld bằng đúng transform snapshot để có ImpactPointLocal. So với ExpectedLocalImpact trong 0.2 cm theo khoảng cách Euclidean. Row Clear giữ impact không áp dụng, không coi giá trị mặc định là số đo.

Hàm giữ raw hit rồi mới tính oracle. bClassMatches là so ObservedClass với ExpectedClass; bImpactMatches chỉ tham gia cho Target kỳ vọng khi dữ liệu có. Không đổi ExpectedClass thành Clear vì đoạn vừa không gặp gì. Với Foreign, lưu danh tính để người dựng tìm contamination, không tự kết luận asset collision hỏng.

### 8.3. Dựng vòng lặp hữu hạn bằng Blueprint

Tạo hàm CaptureRows không latent. Nó dùng For Loop A/B, bên trong For Each Loop sáu Probe; ở mỗi Probe gọi ExecuteProbe hai lần với false rồi true. QueryInvocations tăng ngay sát từng node thật; CandidateRows Add chỉ sau khi nhận được Row.

Nếu ExecuteProbe trả unreadable, đặt bCaptureInvalid=true, InvalidReason và ngừng các vòng bằng For Loop With Break hoặc guard cờ ở đầu mỗi nhánh. Không gọi thêm query sau invalid. Giữ CandidateRows chẩn đoán với Count thực, không pad array lên 24.

Giới hạn cứng là 24 row và 24 lời gọi ở baseline. Kiểm số lượt trong mỗi vòng; nếu Probe array sai length hoặc có ID trùng, phát hiện ở preflight và Rejected trước query. Đây là ngân sách hữu hạn theo số lời gọi, không phải benchmark thời gian.

Không dùng Parallel, Delay, timer, async trace hoặc tick. Nếu engine cần hoàn tất compile/cook trước khi nhận query, phải đợi đúng trạng thái build của môi trường trong bước chuẩn bị; không thêm Delay1 giây rồi coi thời gian chờ là chứng nhận sẵn sàng.

### 8.4. Đọc lại và commit report

Sau 24 row, gọi ReadSnapshot lần hai cho A/B. So Actor/Component/Mesh identity, transform, local bounds, slot names/indices/material refs và collision enabled/Visibility/bSimulating với Before. Có sai khác thì CaptureInvalid với SOURCE_CHANGED_DURING_CAPTURE; giữ dữ kiện đã thu nhưng không ký chúng là một bộ nguồn ổn định.

Đọc lại khớp không chứng minh không có thay đổi cực ngắn giữa hai mốc, không phát hiện asset được chỉnh tại chỗ nhưng cùng pointer nếu các getter được lấy không thay. Vì thế ca baseline chạy trong world tĩnh, không script sửa asset/cảnh; manifest và Editor audit giữ phạm vi đó. Đây là guard drift hữu ích, không khóa toàn bộ engine.

Nếu bộ đọc hợp lệ, CommittedRows=CandidateRows, Stage=Captured. Tính OracleMismatchCount từ snapshot checks và từng row, nhưng in hai kết luận riêng:
```text
CaptureOutcome = Captured
RowCount = số row thực
QueryInvocations = số lời gọi thực
FixtureOracle = MATCH hoặc MISMATCH với danh sách tiêu chí
Coverage = 2 instances × 6 probes × 2 complexities
NotCovered = seam/capsule movement/shading/UV/performance/packaging
```

Đặt bTerminalWritten=true trước Print To Log; mỗi đường có một terminal. Rejected/CaptureInvalid không in “24 probes PASS”. EndPlay chỉ xóa ref/candidate, không sửa asset; Inspector không tạo timer/delegate.

ReadSnapshot, ExecuteProbe, CaptureRows và RunAudit là hàm tự tạo theo recipe, không phải node có sẵn; lỗi nối graph không được chữa bằng đổi oracle.

## 9. Import mới, reimport và thay đổi có kiểm soát

### 9.1. Baseline phải giữ được trước khi sửa

Lần đầu dùng R01, lưu manifest import, asset và level cùng revision. Ghi cả ảnh Editor lẫn report Inspector nếu đã chạy. Không chỉ giữ ảnh đẹp; cần source path/version, options, slot mapping, shape count và trạng thái từng gate.

Để học tác động của nguồn mà không mất đối chứng, tạo nguồn R02 riêng: giữ hai chân và pivot, tăng chiều cao Header từ Z=200 lên 220, còn đáy Header vẫn180. Collision trên đổi miền tới 220; tên object và hai slot giữ nguyên. Đây là **một thay đổi kích thước có collision đi kèm**, không phải hai thử nghiệm độc lập không liên quan. Ghi rõ phạm vi để tránh bảo rằng chỉ sửa render trong khi đã sửa cả hình dùng query.

Import R02 vào một thư mục khác thành SM_MuseumFrame_R02 với cùng profile. ExpectedLocalMax của phép kiểm riêng là (160,20,220). TOP ở190 vẫn phải block; thêm probe TOP_NEW tại (80,-60,210)→(80,80,210) để phân biệt R01/R02. Ở R01 đoạn đó clear; ở R02 target ở (80,0,210). Không nhét probe thứ bảy vào report 24-row baseline rồi tiếp tục ghi Coverage cũ; tạo TestRevision=MFI-R02-COMPARE và ExpectedRowCount riêng.

Sau khi hiểu kết quả import độc lập, mới thực hành Reimport trên **bản thử có thể phục hồi**, không trên asset gốc duy nhất. Ghi nguồn đang liên kết ở Asset Import Data trước chọn reimport. Đổi source sang R02 bằng UI phù hợp phiên bản, xác nhận tên đường/tệp, lưu options rồi mới thực hiện. Reimport phải được audit lại, không mặc định mọi custom setting và material remap sẽ giữ theo mong muốn.

### 9.2. Bốn cổng sau reimport

- **Nguồn:** đúng tệp/revision đã chọn, không phải R01 có tên gần giống.
- **Asset:** LocalMax.Z, shape trên, slot names/order và material defaults được đọc lại.
- **Instance:** A/B còn trỏ asset dự định, không scale bù, không override che sai.
- **Hành vi mẫu:** bộ probe của đúng TestRevision và các row có dữ kiện thực, không dùng log cũ.

Nếu bounds lên 220 nhưng simple TOP_NEW clear còn complex hit, đây là pattern cần kiểm custom collision nguồn/import. Chưa đủ để kết luận chính xác tên UCX sai; phải xem shape và manifest. Nếu cả hai hit nhưng material Header sai, không lấy collision đạt bù material.

Phục hồi bằng baseline đã giữ rồi kiểm bốn cổng; tên asset cũ không chứng minh settings đã trở lại.

## 10. Kế hoạch dựng và nghiệm thu độc lập

Dựng theo thứ tự: nguồn/FBX → import → Editor audit → material/collision defaults → hai Actor → Inspector/schema/probe → compile → Play một world mới. Không thêm runtime query để “chữa” lỗi nhìn thấy ngay ở Editor.

Mỗi hàng dưới đây là một ca độc lập từ MFI-R01, trừ hàng ghi chuỗi. Khôi phục nguồn trước ca kế tiếp. Mọi Observed hiện là **NOT RUN**; Expected là tiêu chí, không phải kết quả đã thu.

| Ca | Điều kiện/thay đổi riêng | Điều cần đối chiếu |
|---|---|---|
| I01 | Import R01 đúng profile | Đúng1 render asset; UCX không thành render mesh |
| I02 | Editor ở LOD0/không override | Min/Max, pivot và ba phần theo nguồn |
| I03 | Slot highlight từng vùng | Frame ở hai chân, Header ở thanh trên |
| I04 | Simple overlay và complexity | Đúng3 hull, lỗ mở, seam được khai báo |
| I05 | PIE baseline | Capture đủ 24 row;12 Target/12 Clear nếu oracle đạt |
| I06 | Xoay B đúng yaw90 | Local bounds giữ nguyên; world endpoints theo transform |
| I07 | Đặt B scale=(2,1,1) | Rejected trước query, không coi là asset đã rộng gấp đôi |
| I08 | ARef và BRef cùng Actor | Rejected DUPLICATE_TARGET, QueryInvocations=0 |
| I09 | B dùng mesh asset khác | Rejected TARGET_MESH_MISMATCH, không thay Expected ref |
| I10 | B Visibility Ignore | Rejected QUERY_POLICY_MISMATCH; không ký lỗ thông |
| I11 | B material override sai slot0 | Snapshot material mismatch, A vẫn giữ baseline |
| I12 | Asset default Header sai; B override đúng | Editor phát hiện default sai; component B đúng không bù |
| I13 | UCX bị đổi tên sai ở bản nguồn thử | Inventory/overlay cho thấy sai; không auto-generate bù |
| I14 | Thêm box collision bao toàn khung ở bản thử | Simple GAP gặp Target, complex GAP có thể clear theo flag |
| I15 | Cube lạ chặn trước LEFT của A | Row Foreign và identity cube, không ignore để báo Target |
| I16 | Đặt IgnoreSelf nhầm target trong bản triển khai thử | Positive controls không đạt; tìm pin/ignore list, không sửa oracle |
| I17 | Xóa bớt Probe trong array | Rejected schema trước query, không pad số row |
| I18 | So R01/R02 bằng test riêng | TOP_NEW phân biệt chiều cao, slot và pivot hồi quy |
| I19 | Reimport bản thử rồi phục hồi R01 | Bốn cổng ở mục9 đều có bằng chứng mới |
| I20 | Đóng PIE sau terminal | Không có lượt mới hoặc mutation asset do Inspector |

I14 không xác nhận flag đúng nếu chỉ nhìn hai Boolean; lưu Collision Complexity trước diễn giải. I16 là kiểm cấu hình triển khai trong project thử, không yêu cầu sửa engine. I20 không đo memory; chỉ kiểm tool không tiếp tục tác vụ hoặc sửa nguồn.

Hồ sơ mỗi ca cần EngineVersion, ImportPipeline, SourceRevision, OptionsEvidence, AssetPath, TestRevision, A/B identities/transforms, ảnh overlay/slot có liên quan, report raw và Expected/Observed riêng. Với ca chưa chạy, để Count/Impact NOT OBSERVED thay vì0. Một terminal Captured nhưng FixtureOracle=MISMATCH là dữ liệu hữu ích, không phải lý do xóa log.

Bàn giao ba mức: nguồn/import đã audit; graph đã dựng/compile nếu có bằng chứng; query thực đã thu nếu có. Không gom thành “mesh hoạt động tốt” khi mới đạt một mức. Performance, memory, lightmap, shading cuối và khả năng đi của Character vẫn là Unknowns hoặc bài kiểm tiếp theo có phạm vi riêng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa/kiểm lại |
|---|---|---|
| Khung nhỏ gấp 100 lần | Đơn vị nguồn/profile không khớp; placement scale có thể che lỗi asset | Đọc local size ởscale 1, kiểm unit metadata và import scale, tạo lượt mới |
| A đúng nhưng B xoay lệch chân | Đỉnh lệch gốc hoặc component có offset; căn tay A không bảo vệ pivot | Đối chiếu Min/Max, origin và transform A/B, sửa nguồn có revision |
| Gizmo ở giữa nên báo pivot đúng | Đang nhìn tâm bounds hoặc pivot tạm; gốc nguồn sai có thể bị che và lần đặt mới không giữ phép căn | Bật đúng overlay, kiểm nguồn và instance mới không bù; đối chiếu Min/Max cùng phép xoay B |
| UCX xuất hiện như vật thể render | Tên/loại object hoặc pipeline không nhận collision; inventory ngoài kế hoạch | Kiểm tên object với render, một render/tệp và log, import lại vào vùng thử |
| Lỗ nhìn mở nhưng simple GAP block | Một hull bao toàn khung hoặc shape thêm dư lấp lỗ khiến hình render và truy vấn trả lời khác nhau | Đếm/nhìn toàn bộ simple shapes theo cùng revision, kiểm nguồn thay vì đổi flag để giấu |
| Cả 24 row đều clear | Target bị Ignore/NoCollision, đoạn sai hoặc đã ignore target; negative controls đơn lẻ dễ đánh lừa | Kiểm policy, world, endpoints và LEFT/RIGHT/TOP trước kết luận |
| Trace hit nhưng sai hiện vật | Vật lạ hoặc component phụ block trước; so Actor đơn thuần nhận nhầm | Giữ Foreign, đọc HitComponent và phạm vi cảnh, không tự ignore |
| Màu đẹp chỉ ở một instance | Override đang che default sai; kéo instance mới sẽ khác | Audit asset defaults và component values riêng, xóa override chỉ trong ca phục hồi có ghi nhận |
| Slot đúng tên nhưng màu sai vùng | Assignment tam giác/order nguồn lệch; đổi hai material chỉ chữa hình tạm | Highlight từng slot, sửa mapping nguồn hoặc tạo remap revision rõ |
| Simple/complex đều qua nên báo UCX đúng | Asset có thể dùng complexity ánh xạ cùng shape; bằng chứng không phân biệt | Lưu flag Simple And Complex và overlay, không suy cấu hình từ Boolean |
| Reimport làm thay đổi ngoài dự kiến | Tệp/options/pipeline khác hoặc material remap đổi; baseline không còn xác định | So manifest và bốn cổng, phục hồi bản thử rồi kiểm lại |
| Báo PASS vì nhận đủ 24 row | Coverage bị nhầm với oracle; một capture hoàn chỉnh vẫn chứa mismatch | Giữ CaptureOutcome và FixtureOracle riêng, liệt kê tiêu chí sai |
| Hit Clear có Impact=(0,0,0) | Đọc default HitResult khi không blocking; tạo giao điểm giả | Dùng bImpactAvailable, chỉ đọc impact ở nhánh hợp lệ |
| Shape count đúng nhưng chân bị rộng | Đếm không kiểm tọa độ; ba hull vẫn có thể sai cả ba và chặn vùng cần rỗng | So overlay/cận nguồn và positive/negative probes, không dùng count thay hình; ghi cụ thể hull/miền sai |

Các hàng là hướng điều tra, không phải nguyên nhân đã xác nhận. Đổi một yếu tố mỗi ca và giữ Unknowns.

## 12. Bài thực hành

Làm từng đề từ dữ kiện riêng, không cộng dồn thay đổi. Viết quyết định và loại bằng chứng trước mở đáp án. Các bài đi từ phân biệt hai lớp dữ liệu tới đọc ngoại lệ và tổng hợp hồ sơ. Bài 1–2 nộp bảng dữ kiện → kết luận → bước kiểm; bài 3 thêm phép đổi tọa độ; bài 4–5 chỉ ra cả điều được phép nói lẫn phần phải để chưa xác nhận.

1. **Tách asset khỏi placement.** Local size của mesh là (160,20,200), nhưng B có scale Z=0.5. Người dựng muốn sửa import scale 2 để B cao 200. Chỉ ra tác động tới A và cách đưa ca về baseline.
2. **Đọc pattern collision.** Simple LEFT/RIGHT/TOP đều Target, simple GAP là Target; complex GAP Clear. Cần kiểm gì trước khi kết luận UCX hỏng? Viết ba bước không sửa oracle.
3. **Pivot và số đo.** Cho B ở (400,0,0), yaw90, scale 1. Tính world của local(160,20,200). Nếu local bounds thực là Min=(-80,-10,0), Max=(80,10,200), size vẫn đúng; có được ký pivot theo R01 không?
4. **Material mặc định.** A và B cùng mesh, GetMaterial(1) của A là M_DiagFrame, của B là M_DiagHeader. Chỉ từ hai getter có kết luận lỗi import không? Đề xuất hồ sơ phân biệt default/override.
5. **Bàn giao trước khi chạy.** Đội nhận có FBX R02, ảnh bounds cao 220 nhưng không ảnh collision và không report TOP_NEW. Lập bảng ba kết luận được phép/chưa được phép và phép kiểm tiếp theo. Mỗi hàng phải nêu lớp nguồn/asset/query, bằng chứng đang có, giới hạn và đúng một loại dữ kiện cần bổ sung; không gán NOT RUN thành FAIL chỉ vì chưa có phép thử.

<details>
<summary>Đáp án và lý do cho bài thực hành</summary>

**Bài1.** Không tăng import scale để chữa riêng B. Thay asset có thể làm A cũng đổi kích thước và sai cả X/Y. Giữ asset R01, đặt B scale 1 rồi đọc lại. Nếu nguồn thật sự sai, sửa nguồn/import trong ca riêng với revision, không bù hai tầng.

**Bài2.** Kiểm flag complexity, inventory/overlay simple và đúng target/scene của GAP. Với Simple And Complex cùng nguồn ổn định, pattern gợi ý simple lấp lỗ; vẫn cần xem hull thực, không chứng minh riêng lỗi tên UCX. Giữ raw rows, sửa một đầu vào ở nguồn thử rồi chạy mới.

**Bài3.** World=(380,160,200). Không ký pivot: size đúng nhưng miền đỉnh tương đối với gốc đã khác. Transform Location chỉ kiểm phép đổi điểm, không tự biết đỉnh nằm ở đâu. Cần audit gốc và Min/Max theo R01, không dời Actor để che.

**Bài4.** Chưa đủ. Đọc asset default slot1 và vùng được gán trong Editor; đọc override array/Details của từng component cùng asset identity/revision. Nếu default sai và B override đúng, B chỉ che lỗi. Nếu default đúng mà A override sai thì lỗi placement. Một tên material trùng cũng cần so asset reference/path.

**Bài5.** Một bảng hợp lệ có ba hàng:

| Lớp | Kết luận được phép và giới hạn | Dữ kiện cần bổ sung |
|---|---|---|
| Nguồn/import | Có tệp tự khai R02; tên không xác nhận đúng object hoặc options đã dùng | Manifest export/import gắn đúng tệp/revision |
| Asset | Ảnh có thể hỗ trợ bounds cao 220 nếu đúng asset/version; chưa kiểm pivot, hull hoặc slot | Audit Editor theo bốn cổng, có overlay collision và vùng slot |
| Query | Chưa có bằng chứng TOP_NEW, không ghi đã hit hoặc đã clear | Report MFI-R02-COMPARE với raw row, transform và complexity thực |

TOP_NEW kỳ vọng Target ở cả hai đường khi đúng flag; đó vẫn là Expected. Bộ so R02 có coverage riêng, còn pivot/slot và baseline phải hồi quy. Giữ NOT RUN cho việc chưa làm, không gọi thiếu bằng chứng là runtime thất bại hay lấy ảnh bounds bù phần collision.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao tâm bounds không phải pivot?
2. Vì sao GetMaterial của component không tự xác nhận default asset?
3. Clear của GAP chỉ có giá trị khi nào?
4. Vì sao HitActor đúng mà HitComponent sai vẫn là Foreign?
5. Đủ 24 row khác MATCH ở điểm nào?
6. Chưa chạy Unreal thì có thể bàn giao điều gì?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Bounds bao đỉnh; pivot là gốc biến đổi. Khung có tâm bounds trong lỗ nhưng gốc ở chân trái sau.
2. Component có thể override. Getter phản ánh material đang áp dụng ở lớp ấy; cần audit mặc định riêng.
3. Khi nguồn/query policy/transform đúng, có positive controls và đúng target/world. Một false Boolean đơn lẻ không phân biệt lỗ với query bị loại.
4. Ứng dụng kiểm đúng bề mặt component được giao. Một component phụ cùng Actor có thể chặn trước và không đại diện asset cần kiểm.
5. Đủ row là coverage. MATCH còn yêu cầu dữ kiện, identity, raw hit/impact và snapshot hợp lệ theo đúng oracle; phạm vi chưa phủ vẫn phải ghi.
6. Đặc tả, schema, oracle tính tay, nguồn tham khảo và kế hoạch. Import, compile, query, hình ảnh thực nghiệm, movement và hiệu năng chưa thực hiện phải giữ NOT RUN/NOT MEASURED.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] Đúng một render object và ba UCX theo manifest.
- [ ] Có version nguồn, exporter, engine và pipeline thực.
- [ ] Import profile không dùng offset/scale bù riêng lỗi.
- [ ] Bounds local và pivot được kiểm riêng với size.
- [ ] Slot name/index/vùng tam giác có bằng chứng.
- [ ] Default material và instance override được tách rõ.
- [ ] Ba simple hull và complexity được lưu cùng revision.
- [ ] Hai instance đúng asset, owner, transform và query policy.
- [ ] Sáu probe có cả positive/negative controls, đúng 24 lời gọi.
- [ ] Clear không được đọc impact mặc định; Foreign không bị ignore.
- [ ] Snapshot trước–sau và raw rows không bị sửa thành Expected.
- [ ] CaptureOutcome khác FixtureOracle; mismatch được giữ.
- [ ] Reimport thử có đối chứng và đường phục hồi bốn cổng.
- [ ] Seam, movement, shading, UV và cost còn giới hạn rõ.
- [ ] Không có kết quả engine hoặc measurement được tự bịa.
- [ ] Mỗi cổng bàn giao nối được nguồn, asset, instance và query của cùng TestRevision.
- [ ] Trường hợp Captured nhưng MISMATCH còn giữ raw rows, flag và kế hoạch điều tra không sửa oracle.

**Kết luận:** Đối chiếu UI/API theo engine thực. Một import profile không thay readback: tài nguyên cần hợp đồng và bằng chứng, không chỉ thumbnail đúng màu.

## 15. Tài liệu tham khảo

- [FBX Static Mesh Pipeline — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6): định dạng, gốc và quy tắc tên custom collision.
- [FBX Import Options Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6): đối chiếu đúng hộp thoại và ý nghĩa tùy chọn đã chốt.
- [Using Materials With Static Meshes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-materials-with-static-meshes-in-unreal-engine?application_version=5.6): phạm vi default material và instance.
- [Static Mesh Editor UI — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-editor-ui-in-unreal-engine?application_version=5.6): overlay pivot/bounds/collision và công cụ kiểm asset.
- [Simple versus Complex Collision — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.6): ánh xạ query theo complexity flag.
- [UStaticMeshComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): getter mesh và local bounds.
- [UPrimitiveComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5): slot/material/response để đọc lớp component.
- [LineTraceSingle — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5): blocking hit đầu tiên và tham số simple/complex.
