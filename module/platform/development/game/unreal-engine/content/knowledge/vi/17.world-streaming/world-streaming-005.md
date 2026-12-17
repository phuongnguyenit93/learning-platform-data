# Tạo cảnh quan và phân bố cây cỏ theo địa hình

> **Trọng tâm:** Một nền đất được tô xanh chưa có cây cỏ; một cụm cây được vẽ lên sườn đồi chưa chắc tuân thủ độ dốc, độ cao hay khoảng trống của lối đi. Bài này dựng một vườn trưng bày ảo nhỏ, tách hình học Landscape, màu bề mặt, điều kiện đặt Foliage và bằng chứng quan sát thành các lớp có thể kiểm lại.
>
> **Nguyên tắc cốt lõi:** Quy tắc phân bố phải đọc đúng dữ liệu địa hình và không được phá hợp đồng trải nghiệm. Màu trong Material không tự trở thành bộ lọc placement; vị trí được chấp nhận lúc vẽ cũng không bảo đảm vẫn đúng sau khi sửa đất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tính kích thước một Landscape từ số component, section, quad và khoảng cách giữa đỉnh, không nhầm số đỉnh với chiều dài.
- Tạo cảnh quan nhỏ có nền phẳng, bậc đồi, sườn trang trí và tuyến tham quan được giữ riêng.
- Phân biệt Landscape Edit Layer, Material layer, Foliage Type và instance đã được đặt.
- Chuyển ý đồ phân bố thành giới hạn độ dốc, độ cao, loại bề mặt, khoảng cách và vùng cấm rõ ràng.
- Dựng hai loại cây cỏ đại diện bằng Static Mesh Foliage, kiểm khả năng đặt ở những miền địa hình khác nhau.
- Tạo Blueprint đọc một tập điểm đất hữu hạn, ghi chiều cao và pháp tuyến mà không tự nhận đã kiểm kê mọi instance.
- Bàn giao bản đồ, cấu hình, kiểm kê và giới hạn xác nhận; không dùng ảnh đẹp thay kết quả chạy hay số đo hiệu năng.

Bài thuộc chương Thế giới và streaming trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Trọng tâm ở đây là biên soạn Landscape và cây cỏ trong một map vườn nhỏ; không cần thêm World Partition, PCG hay hệ streaming để hoàn thành. Blueprint chỉ quan sát một tập điểm và xuất báo cáo, không tự chỉnh địa hình lúc trò chơi chạy.

**Giới hạn xác nhận:** đây là đặc tả Editor/Blueprint để người học dựng lại. Chưa tạo project, biên dịch Blueprint, chạy PIE/Standalone, đóng gói, đo frame time hoặc quan sát người chơi kèm bài. Mọi hàng thực nghiệm khởi đầu **NOT RUN**. Các số kích thước, khoảng chấp nhận và camera bên dưới là dữ kiện thiết kế của fixture, không phải mặc định hay bảo đảm của Unreal.

## 1. Bối cảnh: vườn bảo tàng cần giải thích được vì sao có cây ở đó

Khu vườn có một đường nối hai bảng thông tin. Phía tây là bục đất thấp trồng bụi cây; phía đông có sườn trang trí và mặt cao làm đối chứng. Cây cỏ không tham gia luật chơi, không chặn đường và không được che thông tin bắt buộc.

Sản phẩm **Museum Garden Terrain Lab** gồm Landscape nhỏ, Material chẩn đoán, hai Static Mesh Foliage Type, vùng đường dành trống, kiểm kê instance và Blueprint đọc mười hai điểm đất. Không cần gói cây bên ngoài; thay mesh đại diện bằng mỹ thuật cuối là revision mới cần xét pivot, tán, LOD, vật liệu và bóng.

| Câu hỏi | Dữ liệu cần xem | Không dùng thay |
|---|---|---|
| Đất ở đâu, dốc bao nhiêu? | Hình học/collision, hit point và normal | Màu Material |
| Cây nào được đặt? | Type, vùng trải nghiệm, spacing và footprint | Việc từng đặt được một instance |
| Cảnh có dùng được không? | Tuyến/biển và phép đo trên nền tảng đích | Ảnh đẹp hoặc số cây |

Một Shrub trên nền phẳng giữa đường có thể qua cổng height/slope nhưng vẫn vi phạm sản phẩm. Đừng sửa ngưỡng dốc để giải quyết lỗi vùng. Fixture chỉ có một Landscape không xoay, không đổi scale sau tạo; không hang, nước, gió vật lý hoặc tương tác cây.

## 2. Bốn lớp dữ liệu không đồng nhất

### 2.1. Hình học Landscape

Theo [Landscape Technical Guide — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6), cần phân biệt quad, section, component và hàng đỉnh biên. Bài dùng hai component mỗi chiều, một section 63 quad/component, bước XY 100 cm:

```text
QuadsPerAxis = 2 * 63 = 126
VerticesPerAxis = 126 + 1 = 127
SpanPerAxis = 126 * 100 cm = 12,600 cm = 126 m
TotalComponents = 2 * 2 = 4
```

127 đỉnh chỉ tạo 126 khoảng, không phải 127 m. Bounds ngang cũng không bằng chiều dài tuyến đi trên mặt dốc.

### 2.2. Edit Layer

Lớp chỉnh sửa giữ đóng góp vào terrain, không giữ chính sách một loài cây. Dùng EL_Base cho nền phẳng, EL_Form cho đồi và EL_Trial cho ca thay đổi. Khóa EL_Base sau audit; luôn xác nhận lớp hiện hành trước sculpt.

[Landscape Edit Layers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-edit-layers-in-unreal-engine?application_version=5.6) trình bày dữ liệu chỉnh sửa theo lớp. Bài dùng cách tách ấy để giữ nguồn, không collapse/xóa lớp khi chưa có bản lưu. Ẩn hoặc sửa lớp không chứng minh instance cũ vẫn hợp lệ.

### 2.3. Material

Màu đường, màu dốc và màu vùng cao giúp chẩn đoán. Foliage Mode không mặc nhiên đọc các Lerp màu để cấm placement. Fixture không tạo Target Layer hay Layer Info; nếu chọn workflow khác phải nối rõ dữ liệu nào được hệ nào đọc.

Normal shader và normal collision là hai phép đọc khác tầng. Giữ tọa độ, LOD và settings khi so, không lấy một màu làm bằng chứng đất đã đạt cổng vật lý.

### 2.4. Type và instance

Type giữ mesh và chính sách; instance là kết quả đã biên soạn. Sửa Type không được hiểu là mọi instance cũ đã được xóa hoặc tái kiểm. [Foliage Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/foliage-mode-in-unreal-engine?application_version=5.6) phân biệt Static Mesh Foliage dùng instancing với Actor Foliage. Bài chọn loại đầu vì chỉ trang trí; instanced không có nghĩa luôn một draw call hoặc không cần đo.

Paint, Single, Erase, Select và Reapply có mục đích khác nhau. Reapply chỉ xử lý các trường được bật theo công cụ, không thay audit sau khi sửa đất.

## 3. Từ ý đồ tới hợp đồng phân bố

Đề bài “cây ở chỗ hợp lý” quá mơ hồ. Chuyển nó thành năm lớp:

1. **Bề mặt được phép:** chỉ Landscape của vườn, không phải biển, sàn sảnh hay mesh trang trí.
2. **Miền địa hình:** góc dốc và độ cao world trong khoảng của từng Type.
3. **Miền trải nghiệm:** vùng đường và khoảng đọc bảng luôn sạch cây.
4. **Dáng cây:** loại thấp có thể bám normal trong giới hạn; bụi cao giữ phương đứng để đọc silhouette.
5. **Ngân sách và bằng chứng:** kiểm kê, ảnh ở camera cố định, trạng thái thử và số đo nếu đã thực hiện.

```mermaid
flowchart TD
    A[Định nghĩa tuyến và vùng trưng bày] --> B[Chọn cấu trúc Landscape]
    B --> C[Tạo nền và khóa revision]
    C --> D[Sculpt trên lớp riêng]
    D --> E[Đọc cao độ và độ dốc]
    E --> F[Đặt Material chẩn đoán]
    F --> G[Tạo hai Foliage Type]
    G --> H[Thử từng điều kiện độc lập]
    H --> I[Vẽ cây ngoài vùng dành trống]
    I --> J[Kiểm kê instance và ảnh]
    J --> K[Chạy tập probe hữu hạn]
    K --> L{Nguồn và dữ liệu khớp?}
    L -->|Không| M[Giữ sai khác và sửa đúng lớp]
    M --> D
    L -->|Có| N[Quan sát tuyến và nền tảng đích]
    N --> O{Đã có bằng chứng thực?}
    O -->|Chưa| P[Giữ NOT RUN hoặc NOT MEASURED]
    O -->|Có| Q[Bàn giao kết luận có phạm vi]
```

Chỉ bật một nguồn placement trong fixture: Foliage Mode. Landscape Grass, PCG hoặc nguồn khác phải tắt để còn xác định được phần tử đang nhìn. Revision gồm terrain, Material, mesh/Type và placement; đổi tên map không tạo bản đối chứng độc lập nếu vẫn sửa các asset dùng chung.

## 4. Sản phẩm mẫu: Museum Garden Terrain Lab

### 4.1. Danh mục nguồn

| Tên do người học tạo | Loại | Trách nhiệm |
|---|---|---|
| L_MuseumGarden_R01 | Level không World Partition | Giữ cảnh vườn và tập placement |
| LS_MuseumGarden | Landscape | Một bề mặt đất cần audit |
| M_GardenDiagnostic | Material | Tô mask đường, dốc và độ cao |
| MI_GardenDiagnostic | Material Instance | Giữ tham số đã chốt |
| M_LeafLow, M_Shrub | Material đơn giản | Màu mesh đại diện |
| SM_GardenLow, SM_GardenShrub | Bản sao mesh đại diện | Hình học kiểm placement, không mỹ thuật cuối |
| FT_GardenLow, FT_GardenShrub | Static Mesh Foliage Type | Chính sách đặt từng loại |
| BP_GardenAudit | Actor | Đọc 12 điểm, giữ báo cáo hữu hạn |
| BP_GardenPC | PlayerController | Route input và sở hữu một HUD |
| WBP_GardenAudit | Widget | Chỉ trình bày snapshot |
| GM_GardenAudit | GameMode | Chọn PC, không tự sinh Pawn |
| CAM_GardenOverview | CameraActor | Góc quan sát cố định của công cụ |

### 4.2. Kích thước và các vùng

Dùng đơn vị cm, world Z hướng lên. Landscape có XY scale 100, Z scale 100, rotation bằng 0. Tạo 2×2 component, 1 section/component, 63×63 quad/section; kiểm Overall Resolution là 127×127. Đặt miền world phủ X/Y từ -6300 tới 6300. Khi tạo, kiểm preview và bounds; nếu origin Editor khác dự kiến, chỉnh Location trước sculpt rồi ghi transform thực.

| Vùng | Miền XY chính | Yêu cầu hình học |
|---|---|---|
| Đường chính | X từ -500 tới 500, Y từ -4500 tới 4500 | Nền ở Z=0, dung sai thiết kế ±10 |
| Vùng dành trống | X từ -650 tới 650, Y từ -4700 tới 4700 | Không có instance trang trí nào |
| Bụi thấp phía tây | X khoảng -4000..-1500, Y -1500..1500 | Có một mặt thấp cao khoảng 300 |
| Sườn phía đông | X khoảng 2000..3500, Y -1200..1200 | Tăng từ khoảng 0 lên 1200 |
| Mặt cao phía đông | X khoảng 3500..4500, Y -1200..1200 | Gần phẳng, cao khoảng 1200 |
| Phần còn lại | Trong bounds Landscape | Nền và khoảng thở, không bắt buộc phủ cây |

Các giới hạn bằng từ “khoảng” là miền tạo hình để dựng, không phải kết quả đã đo. Các probe ở mục 9 sẽ đọc các vị trí cụ thể và chỉ chấp nhận khi chúng đạt khoảng của fixture. Không dùng số lần quét brush làm chứng cứ đã đạt đúng Z hay góc.

Lối đi nhìn thấy rộng 1000 cm nhưng vùng không cây rộng 1300 cm. Khoảng dư là quyết định nghệ thuật–tương tác của bài, không phải chứng nhận thiết kế lối đi ngoài đời. Đặt hai bảng thông tin ở (0,-4500) và (0,4500), phần đứng của bảng nằm ngoài vùng người đi; không để cây thay thông tin bắt buộc.

### 4.3. Mesh đại diện không cần gói bên ngoài

Lấy Sphere trong Basic Shapes của Engine Content và tạo hai bản sao SM_GardenLow/SM_GardenShrub trong nội dung bài. Không sửa Engine Content. Kiểm sphere gốc đường kính khoảng 100 cm; nếu đường dẫn hiển thị khác, ghi asset path thực.

Giữ pivot tâm. Phần dưới khối lá đại diện chìm vào mặt đất có chủ ý, không phải cây nghệ thuật cuối. Low dùng M_LeafLow xanh nhạt, Shrub dùng M_Shrub xanh đậm, roughness 0.8. Cả hai không Nanite, WPO, texture alpha hay animation; Foliage Type đặt NoCollision. Thiếu mesh phải sửa trước placement, không tiếp tục với Mesh=None.

### 4.4. Các quyết định thiết kế và đánh đổi

| Quyết định | Vì sao chọn | Điều phải kiểm riêng |
|---|---|---|
| Landscape nhỏ, không streaming | Giảm biến để hiểu terrain và placement | Không suy kết quả sang thế giới lớn |
| Nền đường phẳng, cảnh hai bên khác nhau | Giữ tuyến trong khi cô lập slope/height | Cây không lấn vùng dành trống |
| Material chẩn đoán, không texture nghệ thuật | Dễ đọc lớp dữ liệu và lỗi tên/mask | Màu không chứng nhận collision |
| Mesh đại diện đơn giản | Pivot, scale và phần giao đất dễ thấy | Thay mesh là revision mới |
| Hai Type, không ba hệ scatter chồng nhau | Có thể tìm nguồn của phần tử đang nhìn | Kiểm map không có nguồn sinh khác |
| Probe cố định cộng kiểm kê thủ công | Có bằng chứng nhỏ, hữu hạn, có giới hạn | Probe không quét mọi cây hoặc mọi vị trí |

### 4.5. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Garden Terrain Lab: tạo nguồn → chốt terrain → gán Type → biên soạn instance → đọc probe → kiểm kê và bàn giao. Đầu vào là TG-R01, hai mesh/Type cùng revision, vùng dành trống và mười hai XY cố định; đầu ra là map/asset, graph PC–HUD–Audit, inventory và hồ sơ từng ca. Người nhận phải dựng được cả đường này, không chỉ sao một Material hoặc một trace.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | 4 component, 127×127 đỉnh, transform/layer và miền đất đúng revision | Sửa nguồn rồi audit lại; ảnh màu không thay cao độ/normal collision |
| Placement | Hai Type/mesh, filter, công cụ và miền thử có trước–sau | Giữ ca chưa xác nhận; không suy “slope chặn” chỉ từ việc không thấy cây |
| Tập instance | Inventory có phạm vi đếm, TypeRevision, footprint và vùng đường | Sửa phần lấn và kiểm lại; không thay số thực bằng density hay số trên ảnh |
| Phiên quan sát | Đúng owner, Landscape ref, RunSerial và callback hợp lệ | Giữ REJECT/Error và phần dữ liệu đã có; không mở timer thứ hai để bù |
| Kết quả từng điểm | Result, nguồn hit, cờ hợp lệ và phép đối chiếu category cùng lượt | Giữ NoGround/ForeignSurface riêng; không điền độ cao dự đoán thành số đo |
| Kết luận và chuyển giao | Report, inventory, ảnh và Unknowns cùng revision; cleanup có bằng chứng | Chưa chạy giữ NOT RUN, chưa quan sát tuyến giữ NOT TESTED, chưa đo giữ NOT MEASURED |

Sáu quyết định ở mục 4.4 có đánh đổi cần giải thích bằng artifact. **Một workflow placement** giúp tìm nguồn của instance; **vùng đường riêng** giữ điều kiện trải nghiệm ngoài height/slope; **probe cộng kiểm kê** tách dữ kiện mặt đất khỏi dữ kiện cây. Đổi các lựa chọn ấy cần đổi cách kiểm, không chỉ thêm một checkbox chung.

**Ngoại lệ cần bàn giao rõ:** G07 có đủ mười hai row nhưng P05 gặp Cube_Decor. Đó có thể là một lượt thu hoàn chỉnh, không phải bộ nguồn đạt toàn bộ oracle. Giữ row và cấu hình cube; nếu sửa collision, tạo hồ sơ lượt mới trên revision tương ứng. Không lấy mười một điểm đúng bù điểm còn thiếu hay xóa cube khỏi báo cáo.

## 5. Tạo Landscape, lớp chỉnh sửa và Material

### 5.1. Tạo nguồn phẳng trước

Theo [Creating Landscapes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-landscapes-in-unreal-engine?application_version=5.6), Landscape được tạo từ phần Manage với các thông số cấu trúc và transform. Trong bài, nhập các giá trị ở mục 4.2, kiểm preview rồi mới Create. Không dùng Fill World hoặc scale lại một Landscape đã sculpt để “vừa khung”.

1. Tạo level cơ bản không World Partition. Lưu thành L_MuseumGarden_R01.
2. Xóa mặt sàn mặc định nếu nó trùng miền terrain; giữ đèn/camera theo cấu hình riêng.
3. Tạo Landscape với đúng 4 component và 127×127 đỉnh.
4. Đặt tên LS_MuseumGarden, ghi transform và bounds; ban đầu toàn bề mặt phẳng.
5. Kiểm có Edit Layers trên Landscape. Đặt lớp ban đầu thành EL_Base.
6. Thêm EL_Form và EL_Trial, ban đầu rỗng; chọn đúng EL_Form trước tạo hình.
7. Giữ Landscape không xoay và không đổi scale từ thời điểm này.

Chụp ảnh các ô Section Size, Sections Per Component, Number of Components, Overall Resolution và transform. Nếu UI phiên bản đang dùng khác tên, ghi cách ánh xạ thay vì bịa tên node hoặc nút. Không coi một con số trong bài là thông số đã được đọc từ project.

### 5.2. Sculpt theo miền và kiểm lại bằng dữ kiện

[Sculpt Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-sculpt-mode-in-unreal-engine?application_version=5.6) có các nhóm công cụ tạo, làm phẳng, làm mượt và ramp. Bài dùng chúng để dựng hình, không coi thao tác brush bằng tay là quy trình sinh cùng một heightmap từng bit.

Trên EL_Form:

- Giữ dải trung tâm và hai đầu tuyến ở nền Z=0.
- Tạo miền phía tây với tâm (-2800,0), mặt trung tâm cao gần 300 cm, vùng chuyển tiếp rộng. Dùng Flatten trên mặt cần kiểm và Smooth ở chân; không kéo mượt qua vùng đường.
- Tạo mặt cao phía đông ở X khoảng 3500..4500, cao gần 1200 cm.
- Dùng Ramp nối phần nền gần X=2000 tới phần cao gần X=3500, hướng tăng +X. Giữ miền Y đủ rộng để điểm đọc ở Y=0 không nằm sát mép.
- Làm mượt các biên ngoài miền đọc nếu cần; không làm thay đổi các điểm lõi đã được chốt mà không đo lại.
- Không tạo vách dựng đứng hoặc lỗ. Sườn dốc ở đây chỉ là nền trang trí, không phải đường tham quan.

Ramp lý tưởng tăng 1200 cm trong 1500 cm ngang có góc khoảng 38.7 độ. Đây là phép tính định hướng; góc thật của tam giác collision phải được đọc lại. Không ghi “38.7 đã đo” từ việc nhập hai con số đầu–cuối.

Trước khi vẽ cây, chạy audit nguồn hoặc kiểm trace ở các điểm mục 9. Ghi revision đầu tiên đã qua cổng là TerrainRevision=TG-R01. Nếu mặt tây thực chỉ đạt 170 cm, sửa đúng phần nguồn thay vì nới giới hạn shrub để làm bảng xanh.

### 5.3. Material chẩn đoán ba lớp, không Target Layer

Tạo M_GardenDiagnostic, Surface, Opaque, Default Lit. Không có texture hoặc normal map trong bản đầu. Dùng Base Color theo mạng node dưới đây; Roughness=0.9. Material Instance có thể giữ màu nhưng các ngưỡng phải ghi trong cùng bảng revision.

Trong Material Editor, lấy Absolute World Position và VertexNormalWS. Tách X/Y/Z bằng ComponentMask. Dùng Abs, so sánh bằng If và Lerp; ký hiệu sau là recipe của mạng node, không phải tên một Custom node bắt buộc:

```text
InPathX = 1 khi Abs(WorldX) <= 500, ngược lại 0
InPathY = 1 khi Abs(WorldY) <= 4500, ngược lại 0
PathMask = InPathX * InPathY

UpDot = Clamp(Dot(VertexNormalWS, (0,0,1)), 0, 1)
SteepMask = 1 khi UpDot < 0.9063, ngược lại 0
HighMask = 1 khi WorldZ > 500, ngược lại 0

Base = (0.12, 0.25, 0.10)
SlopeColor = Lerp(Base, (0.28,0.27,0.25), SteepMask)
HeightColor = Lerp(SlopeColor, (0.38,0.33,0.17), HighMask)
FinalColor = Lerp(HeightColor, (0.24,0.14,0.07), PathMask)
FinalColor -> Base Color
0.9 -> Roughness
```

Nếu dùng If, phải nối cả các nhánh lớn hơn, bằng và nhỏ hơn để điều kiện biên có ý nghĩa đã định. Ví dụ so AbsX với 500, nhánh nhỏ hơn và bằng cùng trả 1. Không để trường A=B dùng mặc định mà không biết nó nhận gì.

0.9063 gần cos(25 độ), chỉ dùng để nhìn miền dốc trong fixture. Màu thay đổi theo VertexNormalWS và phép nội suy của shader; bảng slope của Blueprint dùng Impact Normal từ collision. Các điểm sát ngưỡng có thể không cho hai ảnh trùng hoàn toàn. Để giải thích sai khác cần giữ tọa độ, normal, LOD và phiên bản, không tự kết luận một hệ bị lỗi.

Tạo MI_GardenDiagnostic, gán vào Landscape. Áp dụng/compile Material và xử lý lỗi trước khi đánh giá màu. Khi toàn cảnh đen, kiểm shader compile, reference Material, lighting và exposure trước khi sculpt lại terrain.

[Landscape Materials — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-materials-in-unreal-engine?application_version=5.6) giải thích hệ layer/weight của Landscape Material. Recipe chính không dùng các node layer đó; vì vậy không có Paint Target Layer tên Grass hoặc Path trong hợp đồng này. Đó là lựa chọn để tránh nhầm lớp màu với dữ liệu placement, không phải giới hạn chung của Unreal.

### 5.4. Ảnh audit nguồn

Giữ ảnh top cho bounds/đường, góc thấp cho chân cây và overview cho bố cục/biển. CAM_GardenOverview ở (0,-7000,5200), nhìn về (0,300,400), FOV=60. Tính Look At Rotation hoặc chỉnh hướng rồi lưu transform thực. Giữ đèn/exposure/camera giống nhau giữa ảnh so sánh. Ảnh thiếu revision chỉ minh họa; thay camera không được dùng làm bằng chứng riêng tác động của cây.

## 6. Hai Foliage Type: phân bố có điều kiện

### 6.1. Miền đặt của từng loại

Dùng Add Foliage Type để tạo hai asset Static Mesh Foliage riêng, không chỉ để mesh thả tạm trong palette. Gán mesh/material đúng bản sao của bài. Chỉ tick một Type khi thực hiện ca kiểm một loại.

[Open World Tools Property Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/open-world-tools-property-reference-in-unreal-engine?application_version=5.6) phân biệt góc bề mặt, độ cao world, cách căn normal và điều kiện bề mặt. Các giới hạn dưới đây là thiết kế của bài, không phải ngưỡng sinh học hoặc khuyến nghị môi trường thực:

| Trường | FT_GardenLow | FT_GardenShrub |
|---|---|---|
| Mesh | SM_GardenLow | SM_GardenShrub |
| Scaling | Free | Free |
| Scale X/Y | Mỗi trục cố định 0.30 | Mỗi trục cố định 0.90 |
| Scale Z | Cố định 0.25 | Cố định 1.20 |
| Ground Slope Angle | 0..25 độ | 0..12 độ |
| Height theo world Z | -20..1500 cm | -20..500 cm |
| Align to Normal | Bật, giới hạn nghiêng 25 độ | Tắt |
| Random Yaw | Bật | Bật |
| Random Pitch Angle | 0 | 0 |
| Z Offset | Min=Max=0 | Min=Max=0 |
| Radius cho spacing | 150 cm | 450 cm |
| Collision Presets | NoCollision | NoCollision |
| Density Scaling | Bật | Bật |

Density được chọn thấp trong lần biên soạn đầu và ghi giá trị thực vào manifest; không bắt buộc một số instance được suy ra từ density. Brush density, Type density, vùng quét và công cụ đang dùng cùng ảnh hưởng kết quả. Không tăng density cho đến khi chưa nhìn rõ điểm đặt nữa.

Align to Normal khác giới hạn Ground Slope. Một Type có thể giữ thẳng nhưng vẫn bị cấm trên dốc lớn; ngược lại, cho nghiêng 25 độ không có nghĩa được đặt trên mọi mặt đất rồi chỉ nghiêng tới 25. [UFoliageType — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Foliage/UFoliageType?application_version=5.5) là nơi đối chiếu các thuộc tính tương ứng khi UI thay đổi; không cần viết C++ trong bài.

Đặt filter bề mặt chỉ Landscape bật. Static Mesh, BSP, Foliage và Translucent tắt. Terrain chính có collision để công cụ tìm mặt; hai mesh cây không được trở thành bề mặt cho lượt vẽ tiếp theo.

### 6.2. Những giới hạn cố ý không giao cho Type

Không gán Landscape Layers trong Type vì fixture không có target layer như vậy. Không bật Collision with World như một cách thay mặt nạ đường: test overlap không hiểu “đây là lối tham quan phải giữ trống”, và việc tắt collision của cây không tự biến chúng thành vô hình.

Vùng dành trống là chính sách biên soạn độc lập. Trong top view:

- Không đặt tâm instance trong dải |X|≤650, |Y|≤4700.
- Không để hình đại diện lấn qua mép lối nhìn thấy |X|=500.
- Ở hai đầu tuyến, giữ vùng tròn bán kính 500 cm quanh vị trí đọc bảng sạch cây.
- Nếu mesh sau này có tán vươn xa hơn, kiểm footprint mới thay vì chỉ giữ quy tắc tâm cũ.

Trong bản đại diện này, Low có bán kính ngang khoảng 15 cm, Shrub khoảng 45 cm trước tác động nghiêng của Low. Dải đệm 150 cm lớn hơn footprint đại diện; đây là lý do chọn, không phải chứng nhận cho cây nghệ thuật bất kỳ.

### 6.3. Thử placement trước khi phủ rộng

Chọn một Type, dùng Single hoặc brush nhỏ và vị trí trống xa biên:

| Miền đã audit | Low | Shrub |
|---|---|---|
| Nền thấp phẳng ngoài đường | Có thể qua height/slope | Có thể qua |
| Mặt tây gần Z=300 | Có thể qua | Có thể qua |
| Sườn đông gần 39 độ | Loại bởi slope | Loại bởi slope |
| Mặt đông gần Z=1200, phẳng | Có thể qua | Loại bởi height |
| Giữa đường phẳng | Công cụ có thể cho | Công cụ có thể cho; sản phẩm cấm |

“Có thể qua” còn phụ thuộc filter, spacing và tool. Ca phải ghi vị trí, Type, cấu hình, trước–sau; không thấy cây không chứng minh slope đã chặn. Xóa instance thử giữa đường và phục hồi baseline trước biên soạn cuối.

### 6.4. Biên soạn và render có giới hạn

Xóa placement thử, tạo các cụm Low ở nền/tây và một phần mặt cao; Shrub chỉ ở miền thấp/tây. Để khoảng thở, không lấn đường để đạt số lượng. Mốc biên soạn ban đầu là 30–80 Low và 4–12 Shrub, không phải bảo đảm ngân sách; thay mốc cần giải thích và revision.

Ghi số thực từ phạm vi đếm Editor. Select kiểm phần tử đáng ngờ, Erase/Remove đúng Type. Kéo instance hoặc sửa đất không tự xác nhận lại mọi điều kiện placement; rà chân, hướng, height/slope, spacing và vùng đường.

Culling/scalability có thể đổi thứ nhìn thấy mà không đổi inventory. Nếu thử fade, LOD hoặc bóng, giữ placement và camera. Không suy ít cây là GPU rẻ; Cost=NOT MEASURED khi chưa đo. Fixture giữ Nanite tắt, không dùng ngoại lệ culling theo asset để giải thích lẫn lộn.

## 7. Kiểm kê thủ công không bị thay bởi probe

Manifest giữ Map/Terrain/MaterialRevision, TypePath/MeshPath/TypeRevision, phạm vi đếm và N_Low/N_Shrub thực từ Editor; thêm tool, ảnh và ghi chú. Không dùng số đã dự kiến hoặc số đang thấy thay dữ liệu tồn tại.

Chọn ít nhất ba Low và hai Shrub ở các miền khác nhau: ghi tâm, scale, hướng, giao đất và bằng chứng ground. Đây là lấy mẫu, không phải kiểm toàn bộ. Audit toàn vùng đường bằng top view cộng quan sát tuyến, vì ít ảnh ở đầu/cuối không đủ tìm cây lấn giữa đường.

Khi thiếu kiểm đi/đọc, giữ Walkability=NOT TESTED; chưa đo giữ Cost=NOT MEASURED. Phần tử sát biên phải có footprint phù hợp; ý đồ “tự nhiên” không miễn vùng cấm.

## 8. Blueprint quan sát: phạm vi hữu hạn và không sửa cảnh

BP_GardenAudit trả lời: tại mười hai XY đã chốt, trace xuống có gặp đúng Landscape không, điểm cao bao nhiêu và normal cho góc dốc gì? Nó không đọc ý nghĩa cây, không kiểm hết transform Foliage và không quyết định tự sửa terrain.

### 8.1. Thành phần, state và quyền sở hữu

BP_GardenAudit chỉ có SceneRoot, không collision, Tick tắt. Trong Details gán ExpectedLandscape kiểu Actor, OverviewCamera kiểu CameraActor và RevisionLabel không rỗng. Không tự tìm “Landscape đầu tiên” để che reference thiếu.

Enum E_GardenAuditState gồm Unbound, Idle, Running, Complete, Error, Closed. Enum E_ProbeResult gồm GroundRead, NoGround, ForeignSurface, InvalidNormal. Struct S_GardenProbe có Id, XY, ExpectedCategory. Struct S_GardenRow có:

| Field | Kiểu/ý nghĩa |
|---|---|
| RunSerial, ProbeIndex, Id | Danh tính lượt và điểm |
| QueryTime | Game time thực tại callback |
| QueryXY, TraceStart, TraceEnd | Đầu vào |
| Result, HitActorName, bGroundValid | Trạng thái, chẩn đoán và cờ số đo hợp lệ |
| HitLocation, ImpactNormal | Chỉ có nghĩa khi bGroundValid=true |
| HeightCm, UpDot, SlopeDegrees | Giá trị được tính từ đúng hit |
| LowTerrainEligible, ShrubTerrainEligible | Chỉ hai cổng height/slope |
| InReservedRegion | Kiểm chính sách vùng theo XY |
| EvidenceStatus | Observed khi thực chạy; không chép từ bảng kỳ vọng |

Các field số không hợp lệ không được dùng như 0. Giữ bGroundValid=false và Result để UI hiện NOT AVAILABLE. Đừng để NoGround ở vị trí mong đợi Z=0 trông như đã khớp.

Biến của Actor gồm OwnerPC, State, RunSerial=0, NextIndex=0, Rows rỗng, TimerHandle, StartTime, LastCallbackTime, SourceTransformSnapshot, RevisionSnapshot, LastReason, TerminalCount=0. Hằng ProbeCount=12, Interval=0.1 giây, MaxGap=1.0, MaxDuration=8.0 và Capacity=12.

Tần suất timer là lịch mong muốn, không cam kết thời gian thực. Khoảng gap được đo tại callback; thời gian game không thay đồng hồ wall-clock và không được dùng để benchmark.

### 8.2. Cặp PC–HUD có đường đóng

GM_GardenAudit chọn BP_GardenPC, Default Pawn Class=None. Công cụ dùng camera cố định, không phải phép kiểm Character đi vườn.

PC BeginPlay tìm BP_GardenAudit một lần bằng Get All Actors Of Class, yêu cầu đúng một; gọi BindOwner(self). Khi nhận, Create Widget WBP_GardenAudit với Owning Player=self, kiểm valid, Add to Viewport, Set View Target with Blend tới OverviewCamera, Blend Time=0; Input Mode Game Only.

G gửi RequestRun(self), C gửi RequestClear(self), Escape gọi CloseTool(self). Mỗi handler kiểm manager valid và quyền nhận lệnh. Không mở lại Closed; thử lại bằng world mới.

Widget có StateText/RevisionText/SummaryText/RowsText. Render nhận snapshot giá trị, luôn ghi đủ bốn field; không giữ Landscape ref, không query, không Tick/binding lấy dữ liệu. PC EndPlay đóng manager nếu valid, Remove From Parent đúng Widget của mình rồi clear ref; Actor cũng clear timer riêng. Không xóa widget công cụ khác.

### 8.3. BindOwner và ValidateSetup

BindOwner nhận caller PC:

- Chỉ cho khi Unbound; caller valid/local và chưa có owner.
- Kiểm ExpectedLandscape valid, OverviewCamera valid, RevisionLabel không rỗng.
- Kiểm root transform Landscape đúng snapshot cấu hình: rotation gần 0, XY scale 100, không đổi sau tạo. Dung sai phép so phải là hằng nhỏ đã ghi, không dùng bằng tuyệt đối cho float.
- Kiểm đủ 12 probe, ID khác nhau, số hữu hạn và XY trong bounds.
- Khi đạt, lưu OwnerPC, State=Idle, LastReason=READY; khi lỗi giữ Error và reason cụ thể.

Trong Blueprint có thể kiểm hữu hạn bằng Is NaN cùng giới hạn trị tuyệt đối cho từng số được dùng. Không dùng một phép normalize vô điều kiện với vector zero. RevisionLabel là nhãn người dựng nhập, không phải checksum tự chứng minh asset chưa đổi; yêu cầu audit nguồn bên ngoài vẫn còn.

Trước mỗi Run, ValidateSetup chạy lại phần reference, probe và transform. Nếu người dựng đổi TerrainRevision nhưng quên RevisionLabel, hệ không phát hiện mọi thay đổi nội bộ heightmap. Hồ sơ phải nói rõ giới hạn đó thay vì quảng cáo snapshot transform thành kiểm version toàn cảnh.

## 9. Dựng tập probe và vòng chạy có thể đọc lại

### 9.1. Mười hai điểm cố định và oracle nguồn

Tạo mảng Probes trong BP_GardenAudit đúng thứ tự dưới đây. XY là world cm; không dùng vị trí Actor audit làm gốc ngầm. Những khoảng chấp nhận là yêu cầu để xác nhận terrain đã dựng đúng mẫu, không phải dữ liệu đã quan sát.

| ID | XY | Category | Cổng nguồn cần đối chiếu |
|---|---|---|---|
| P01 | (0,-4000) | Path | Z trong -10..10, slope không quá 5 độ |
| P02 | (0,0) | Path | Như P01 |
| P03 | (0,4000) | Path | Như P01 |
| P04 | (-2800,-500) | WestLow | Z trong 250..350, slope không quá 12 độ |
| P05 | (-2800,0) | WestLow | Như P04 |
| P06 | (-2800,500) | WestLow | Như P04 |
| P07 | (2750,-500) | EastSlope | Z trong 500..700, slope trong 30..50 độ |
| P08 | (2750,0) | EastSlope | Như P07 |
| P09 | (2750,500) | EastSlope | Như P07 |
| P10 | (4000,-500) | EastHigh | Z trong 1150..1250, slope không quá 12 độ |
| P11 | (4000,0) | EastHigh | Như P10 |
| P12 | (4000,500) | EastHigh | Như P10 |

P01–P03 nằm trong vùng dành trống. Chúng có thể có LowTerrainEligible=true và ShrubTerrainEligible=true nhưng **không được đặt cây** theo chính sách đường. Hai chữ Eligible ở đây chỉ nói về height/slope, không bao hàm spacing, filter, footprint hay quyền đặt cuối cùng.

P04–P06 giúp kiểm mặt thấp. P07–P09 phải đi qua miền dốc; nếu các điểm đang trên một mặt bằng phẳng, terrain chưa dựng đúng mẫu dù trông có “đồi” ở chỗ khác. P10–P12 giúp tách lỗi height khỏi slope khi thử Shrub.

### 9.2. RequestRun: chuẩn bị đầy đủ trước khi mở timer

RequestRun nhận caller:

```text
Nếu caller không phải OwnerPC hợp lệ:
    trả REJECT_OWNER, không sửa Rows/RunSerial
Nếu State không thuộc Idle hoặc Complete:
    trả REJECT_STATE, không mở timer khác
Chạy ValidateSetup:
    lỗi -> State=Error, LastReason=SETUP_REJECTED và chi tiết, Publish
Thành công:
    RunSerial += 1
    Rows = rỗng
    NextIndex = 0
    TerminalCount = 0
    StartTime = Get Game Time in Seconds
    LastCallbackTime = StartTime
    SourceTransformSnapshot = transform của ExpectedLandscape
    RevisionSnapshot = RevisionLabel
    State = Running
    LastReason = RUN_ACCEPTED
    Set Timer by Event: OnAuditTimer, Time=0.1, Looping=true
    Lưu returned handle
    Nếu handle không được tạo hợp lệ -> FinishRun(ERROR_TIMER)
    Publish
```

Nếu có tùy chọn timer tối đa một callback/frame, bật và ghi lại; vẫn giữ guard index/capacity/gap.

[UKismetSystemLibrary — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5) liệt kê các hàm timer Blueprint tương ứng. Tên OnAuditTimer, RequestRun, FinishRun và Publish trong bài là Custom Event/hàm người học tạo, không phải API dựng sẵn.

### 9.3. OnAuditTimer: một callback, một row

Ngay đầu callback:

1. Nếu State khác Running thì return; đây là hàng rào cho callback muộn.
2. OwnerPC và ExpectedLandscape phải còn valid.
3. Đọc Now một lần. Nếu số không hữu hạn, Now nhỏ hơn LastCallbackTime, gap lớn hơn 1.0 hoặc elapsed lớn hơn 8.0 thì FinishRun với reason tương ứng; không thêm row giả.
4. So transform hiện tại với snapshot; so RevisionLabel với RevisionSnapshot. Không khớp thì FinishRun(SOURCE_CHANGED).
5. Kiểm NextIndex trong 0..11 và Rows.Length < Capacity. Sai thì FinishRun(INDEX_OR_CAPACITY_ERROR).
6. Gọi TraceProbe cho đúng Probes[NextIndex] và cùng Now; append đúng một row hoàn chỉnh.
7. Tăng NextIndex; LastCallbackTime=Now.
8. Nếu NextIndex bằng 12 thì FinishRun(SUITE_FINISHED), ngược lại Publish tiến độ.

Khi callback đến muộn một chút nhưng vẫn trong hợp đồng, row dùng Now thật chứ không viết StartTime+Index*0.1. Không tạo các row bù để bảng trông đều. Một timer không cung cấp lịch lấy mẫu chính xác như thiết bị đo.

NoGround/ForeignSurface được ghi rồi tiếp tục; lỗi ownership, thời gian, nguồn thay hoặc capacity dừng cả lượt.

### 9.4. TraceProbe: giữ bool, nguồn hit và dữ liệu tách biệt

Dựng hàm không latent, đầu vào Probe/Now/RunSerial, trả S_GardenRow mới. Không sửa LastRow rồi dùng lại khi trace thất bại.

```text
Row = struct mới, bGroundValid=false
Row.RunSerial = current RunSerial
Row.ProbeIndex = current NextIndex
Row.Id = Probe.Id
Row.QueryTime = Now
Row.QueryXY = Probe.XY
Start = (Probe.X, Probe.Y, 2000)
End = (Probe.X, Probe.Y, -1000)
Line Trace By Channel:
    Channel=Visibility
    Trace Complex=false
    Actors To Ignore=rỗng
    Ignore Self=true
    Draw Debug Type=None trong ca chuẩn
Nếu Return Value=false:
    Result=NoGround
    trả Row không có giá trị ground
Break Hit Result
Nếu Hit Actor != ExpectedLandscape hoặc Hit Component không valid:
    Result=ForeignSurface
    lưu tên Actor nếu valid, trả Row
Kiểm Hit Location và Impact Normal hữu hạn
Kiểm độ dài normal lớn hơn ngưỡng rất nhỏ
Nếu không đạt:
    Result=InvalidNormal, trả Row
Normalize normal một lần
UpDot = Clamp(Dot(normal,(0,0,1)), -1, 1)
SlopeDegrees = Acos(UpDot) * 180 / PI
HeightCm = HitLocation.Z
bGroundValid=true
Result=GroundRead
LowTerrainEligible = (-20<=HeightCm<=1500) AND (0<=SlopeDegrees<=25)
ShrubTerrainEligible = (-20<=HeightCm<=500) AND (0<=SlopeDegrees<=12)
InReservedRegion = Abs(Probe.X)<=650 AND Abs(Probe.Y)<=4700
trả Row
```

Không dùng Hit Actor Name để quyết định đúng đất; so object reference. Tên chỉ để người đọc tìm trong Outliner. Landscape trong fixture không World Partition, không proxy tách rời. Nếu chuyển sang kiến trúc có Landscape Streaming Proxy, quan hệ nguồn phải được thiết kế lại; không nới so sánh thành “tên có chữ Landscape”.

[LineTraceSingle — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5) mô tả truy vấn lấy blocking hit đầu tiên và các tham số tương ứng. Đoạn trace không đi xuyên một mesh lạ để tìm đất phía dưới. Nếu đặt một Cube Block Visibility phía trên P05, kết quả phải cho thấy ForeignSurface, không âm thầm ignore Cube để nhận lại Landscape.

Bản chuẩn tắt collision của foliage và biển để chúng không trở thành nguồn hit. Nếu bật collision cho thử ca âm, phải ghi biến thể và phục hồi trước ca tiếp. Ignore Self chỉ bỏ Actor công cụ không collision; không phải bộ lọc bỏ mọi thứ không phải đất.

Collision mip và hình render có thể khác mức chi tiết. Khi so màu Material với slope, ghi thiết lập collision/LOD; không đổi Trace Complex trong một nửa lượt mà vẫn giữ cùng nhãn. Tính slope từ normal không cho biết cây được đặt hợp lệ theo mọi thuộc tính của Type.

### 9.5. FinishRun, Clear và Close không được lẫn nhau

FinishRun(reason) chỉ làm khi State=Running. Nó đổi state trước, clear/invalidate handle, tăng TerminalCount đúng một lần và lưu Summary. Nếu reason=SUITE_FINISHED và đủ 12 row thì State=Complete; lỗi chung dẫn Error, giữ những row đã thu.

Summary tách:

- CompleteRun: vòng thu thập có kết thúc đủ 12 điểm hay không.
- GroundRows: bao nhiêu row có đúng nguồn.
- SourceOracleMatches: bao nhiêu điểm đạt category yêu cầu.
- FoliageInventory: MANUAL REVIEW REQUIRED.
- PathExperience: NOT TESTED.
- Cost: NOT MEASURED.

Để tính SourceOracleMatches, với từng row chỉ xét khi bGroundValid=true và Result=GroundRead; tra Category của đúng ProbeIndex/Id rồi kiểm đồng thời khoảng Z và slope ở bảng 9.1. P04–P06 dùng cùng điều kiện WestLow, tương tự hai nhóm phía đông. NoGround, ForeignSurface hoặc normal không hợp lệ không được cộng, kể cả trường số còn giá trị mặc định trông như khớp. Đây là phép đối chiếu dữ liệu, không thay việc dựng và chạy graph thật.

Một lượt Complete có thể có SourceOracleMatches=9/12. Đó là lượt thu đủ nhưng terrain không khớp ba điểm; không đổi State=Complete thành lời khẳng định “cảnh vườn đạt”.

RequestClear chỉ chấp nhận Idle hoặc Complete và caller đúng owner. Nó xóa report đã kết thúc, về Idle, không sửa terrain, cây hoặc RunSerial. Khi Running, C bị từ chối REJECT_RUNNING; muốn dừng tác vụ dùng Escape đóng công cụ. Không ngầm biến Clear thành Cancel mà UI không nói.

CloseTool có thể gọi ở mọi state hợp lệ. Nếu đang Running, chốt reason=CLOSED_BY_OWNER và giữ phần row đã có trước khi đóng. Sau đó State=Closed, clear timer, neutral snapshot, bỏ quyền nhận G/C và nhờ PC gỡ widget đúng instance. EndPlay luôn clear timer, không cần world còn đủ để ghi báo cáo cuối.

## 10. Lắp cảnh, chạy ca và bàn giao từng lớp bằng chứng

### 10.1. Thứ tự triển khai

Tạo/audit cấu trúc Landscape → sculpt và chốt nguồn → gán Material → tạo Type và thử placement → chốt inventory → dựng PC/HUD/manager → compile và xử lý lỗi → chạy probe → rà cây/vùng đường → quan sát tuyến/đo nền tảng nếu có điều kiện. Chưa thực hiện thì giữ nhãn chưa kiểm, không lấy Expected làm Observed.

### 10.2. Ma trận nghiệm thu độc lập

Tất cả các hàng bên dưới có Observed=NOT RUN ở thời điểm soạn bài. Mỗi ca dùng baseline TG-R01 và world mới, trừ ca ghi rõ chuỗi. Phục hồi mọi thay đổi trước ca kế tiếp.

| Ca | Thao tác/điều kiện | Tiêu chí cần quan sát |
|---|---|---|
| G01 | Chạy baseline | 12 row đúng thứ tự, một Summary, timer ngừng |
| G02 | Chạy baseline nguồn đã audit | P01–P03 phẳng; P04–06 thấp; P07–09 dốc; P10–12 cao theo khoảng |
| G03 | G lần hai khi Running | REJECT_STATE, không tăng serial hoặc tạo handle thứ hai |
| G04 | C trong Running | REJECT_RUNNING, Rows và danh tính lượt không đổi |
| G05 | Sau Complete, C rồi G | Clear không sửa cảnh; run mới tăng serial và có mảng mới |
| G06 | ExpectedLandscape=None trước bind | Setup Error, không có row ground giả |
| G07 | Cube Block Visibility trên P05 | Row P05 ForeignSurface; không nhảy qua cube để đọc đất |
| G08 | Tắt Visibility response của terrain | NoGround theo query, không gán Z=0 hợp lệ |
| G09 | Đổi transform terrain giữa lượt | SOURCE_CHANGED, một terminal, không tiếp tục ghép nguồn |
| G10 | Hạ Capacity còn 3 để thử | Dừng lỗi trước append thứ tư; giữ dữ liệu cũ, không ghi đè |
| G11 | Đóng công cụ giữa lượt | Không có row mới sau Closed, UI/binding đúng owner được dọn |
| G12 | Foliage có collision trong ca riêng | Query có thể gặp nguồn lạ; log phản ánh cấu hình thực |
| G13 | Thử Low và Shrub trên sườn đã audit | Hai loại bị chặn bởi slope trong ca placement riêng |
| G14 | Thử từng Type trên mặt cao | Low qua height/slope, Shrub bị loại height; kiểm cả filter/spacing |
| G15 | Đặt thử Shrub ở nền giữa đường | Chứng minh Type có thể cho; audit vùng đường phải phát hiện và xóa |
| G16 | Sửa EL_Trial sau placement | Không tự ký lại tập cây; rà lại chân, miền và revision |
| G17 | Giảm mật độ hiển thị có kiểm soát | Không nhầm cây bớt thấy với instance đã bị xóa |
| G18 | Lặp cảnh ở camera khác | Không dùng ảnh mới làm đối chứng hình ảnh cho camera cũ |

G08 chưa chứng minh Landscape “mất collision hoàn toàn”; nó chỉ cho biết query trên kênh đã cấu hình không nhận ground như cũ. G13/G14 là ca Editor placement, không phải kết luận do Blueprint tự đặt cây. G17 là ca render/scalability, không phải bước sửa miền phân bố.

Mỗi hồ sơ ghi map/engine/build, refs nguồn, terrain/material/Type revision, ca, thao tác, report nguyên vẹn, ảnh liên quan, Expected, Observed, PASS/FAIL/INCONCLUSIVE/NOT RUN và Unknowns. Một ca FAIL không bị bù bằng số ca khác PASS.

### 10.3. Đọc dữ liệu và revalidation

Các ví dụ sau là dữ liệu dựng, không phải kết quả engine. P11 có Z=1210, slope=4, đúng Landscape: LowTerrainEligible=true, ShrubTerrainEligible=false; chưa chứng minh lần paint thật. P02 có Z=0, slope=0, trong vùng dành trống: hai cờ terrain true nhưng sản phẩm vẫn cấm cây. Run đủ 12 row có P08 ForeignSurface chỉ xác nhận đã thu đủ, không xác nhận đất đạt.

Nếu hạ mặt cao 1200 xuống 400, tạo TG-R02 và oracle mới; P10–12 không còn thuộc yêu cầu TG-R01. Giữ report/ảnh cũ như lịch sử, chạy mới và kiểm cây cũ về chân/hướng/miền. Repaint có thể đổi từng tâm instance; ghi yếu tố gây nhiễu thay vì nói chỉ sửa height.

Không lấy number Type đã nhập thay inventory hoặc ảnh cùng nhãn khác revision. Report phải nối được dữ liệu nguồn tới quan sát và giới hạn của từng kết luận.

## 11. Chi phí và lựa chọn workflow

Muốn đo, đặt câu hỏi hẹp như đổi riêng bóng của Low ở camera overview trên build đích. Giữ map, resolution, placement và trạng thái nền; ghi thiết bị, build, công cụ, lượt đo hợp lệ. Không đo trong lúc shader compile rồi kết luận mật độ không khả thi.

| Workflow | Khi hữu ích | Điều không được quên |
|---|---|---|
| Foliage Mode | Cụm được biên soạn có chủ ý | Revalidation sau sửa nguồn |
| Landscape Grass Output | Ground cover theo mask Landscape Material | Không sinh trên mọi mesh |
| PCG/nguồn procedural khác | Graph dữ liệu/seed và quy mô phù hợp | Ownership, rebuild, vùng loại trừ riêng |

[Grass Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/grass-quick-start-in-unreal-engine) minh họa đường Landscape Material–Grass Type–output; bài chính không dùng nó. Trang không ghim hiện ở nhánh 5.9. Chuyển sang World Partition cũng đòi thiết kế lại phạm vi Landscape/proxy, không chỉ nới phép so tên Actor.

## 12. Lỗi thường gặp và cách sửa

Mỗi hàng mô tả một hướng điều tra; chưa có quan sát thì không khẳng định nguyên nhân đã được xác nhận.

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đất xanh nhưng không có cây | Chỉ mới đổi Material; không có nguồn placement, khiến kỳ vọng sai hệ | Xác định workflow đang dùng; với bài này tạo Type và đặt bằng Foliage Mode |
| Không đặt được cả hai Type ở mọi nơi | Palette/filter, collision mặt hoặc mesh reference sai khiến không có đầu vào hợp lệ; nới slope sẽ che lỗi thay vì giải quyết | Chọn một Type, thử điểm phẳng trống, kiểm Landscape filter/mesh/hit mặt |
| Shrub vẫn xuất hiện ở mặt cao | Instance cũ hoặc thao tác trực tiếp không được tái kiểm, nên hồ sơ dễ ký nhầm tập cây vi phạm height | Đọc Type thực, world Z và placement history; xóa/reapply có kiểm rồi audit lại |
| Cây giữa đường dù Type đúng | Height/slope không biết chính sách vùng; cảnh trở nên khó đọc | Erase đúng Type trong vùng, rà đệm và footprint, không nới đường ngầm |
| Low nghiêng quá hoặc chìm khác nhau | Scale/pivot/normal khác dự kiến, khiến người xem tưởng đất lỗi | Kiểm mesh đại diện, trục scale, Z Offset và hình giao đất từ góc thấp |
| Màu dốc khác slope log | Shader và collision lấy normal khác tầng/LOD; trộn chúng làm quyết định sửa terrain dựa sai bằng chứng | Lưu tọa độ, normal và settings; so đúng miền, không ký kết quả từ màu |
| Sửa một lớp nhưng đất đổi nhiều | Chọn nhầm Edit Layer hoặc alpha/visibility khác; mất khả năng so revision | Rà layer hiện hành, khôi phục nguồn đã lưu, ghi thay đổi lớp trước thao tác |
| Probe luôn báo Z=0 | NoGround bị dùng số mặc định như giá trị hợp lệ, khiến điểm thiếu dữ liệu có vẻ đạt oracle của đường | Giữ bGroundValid và Result, UI hiện NOT AVAILABLE khi không đúng đất |
| Probe đọc tán/bảng thay đất | Nguồn khác block Visibility trước Landscape; query trả đúng nhưng giải thích sai | Giữ ForeignSurface, audit collision; chỉ sửa cấu hình khi đó là chủ ý |
| G liên tục làm nhiều report | Thiếu state guard hoặc nhiều timer, khiến row lẫn lượt | Một Owner, một Running, một handle; kiểm G03 và TerminalCount |
| Cây biến mất ở xa nên báo đã xóa | Culling/scalability bị nhầm kiểm kê; hồ sơ số lượng sai | So inventory của map với trạng thái render, giữ camera/settings |
| 12 probe đúng nên ký toàn bộ vườn | Lấy mẫu hữu hạn bị nâng thành kiểm toàn cảnh, bỏ lọt instance lấn đường và khả năng đọc chưa được quan sát | Bàn giao giới hạn, kiểm kê/vùng đường riêng, giữ Walkability chưa kiểm nếu thiếu |

Sửa từng tầng: xác minh hit trước, không đổi đồng thời đất, Material, placement và channel.

## 13. Bài thực hành

Giải từng bài từ dữ kiện riêng, không cộng dồn biến thể. Nộp phép tính hoặc bảng quyết định trước khi mở đáp án. Không cần chạy Unreal để giải logic của các dữ kiện dựng này; chúng không được gọi là log engine.

### Bài 1 — Đỉnh, quad và chiều dài

Một người đề nghị Landscape 3×2 component, mỗi component một section 63×63 quad, XY scale=100 cm. Tính số đỉnh từng chiều, chiều dài từng chiều và số component. Họ ghi “190 m ×127 m” từ số đỉnh; sửa lại và giải thích.

### Bài 2 — Ba điểm, hai Type, một vùng cấm

Xét ba điểm có ground hợp lệ: A ở (0,0), Z=0, slope=2; B ở (-2800,0), Z=300, slope=8; C ở (4000,0), Z=1200, slope=5. Dùng đúng FT_GardenLow/Shrub của bài. Lập bảng hai cổng terrain và quyền đặt theo vùng dành trống. Nêu ít nhất hai điều chưa được bảng ấy chứng minh.

### Bài 3 — Run đủ nhưng sai nguồn

Một lượt có 12 row, một Summary và timer dừng. P05 là ForeignSurface với Hit Actor=Cube_Decor, các row còn lại GroundRead. Người nhận sửa Result P05 thành GroundRead vì “Cube chỉ để trang trí”. Hãy từ chối hoặc đồng ý có lý do, rồi đề xuất thứ tự kiểm và hồ sơ phải giữ.

### Bài 4 — Thay terrain sau khi vẽ

Bạn có TG-R01 ở mặt cao Z=1200 cùng 6 Shrub ở miền tây. Đội mỹ thuật hạ mặt cao xuống 400 và kéo hai Shrub lên đó bằng gizmo. Họ muốn giữ mọi ảnh và report cũ để tiết kiệm thời gian. Lập checklist thay đổi và chỉ rõ phần nào phải kiểm lại, phần nào có thể giữ như lịch sử.

### Bài 5 — Chọn bằng chứng trước khi chốt chất lượng

Có bốn mẩu dữ liệu: ảnh overview nhiều cỏ; inventory 60 Low/8 Shrub không ghi TypeRevision; report 12 probe TG-R01 đúng nguồn nhưng chưa kiểm vùng đường; một số FPS không có thiết bị/build/camera. Nộp bảng bốn hàng dữ kiện → kết luận được phép → kết luận chưa có cơ sở, rồi chọn ba việc ưu tiên tiếp theo và bằng chứng cần có để mở lại quyết định. Không yêu cầu thêm cây chỉ để ảnh phong phú hơn.

<details>
<summary>Đáp án gợi ý và giải thích bài thực hành</summary>

**Bài 1.** Chiều 3 component có 3×63=189 quad, 190 đỉnh, dài 18.900 cm=189 m. Chiều 2 component có 126 quad, 127 đỉnh, dài 126 m. Tổng 6 component. Hàng đỉnh hai đầu tạo 189 hoặc 126 khoảng; dùng số đỉnh làm số mét đã cộng thừa một khoảng mỗi chiều. Chưa biết Z hay địa hình nên không suy chiều dài tuyến đi trên mặt từ chiều dài bounds.

**Bài 2.** A: cả hai cổng terrain true, nhưng nằm trong vùng dành trống nên không đặt loại nào. B: cả hai cổng terrain true, ngoài vùng dành trống nên có thể xem xét cả hai. C: Low true, Shrub false do height, ngoài vùng dành trống. Bảng không chứng minh spacing, surface filter, footprint, một lần paint thật, số lượng hay khả năng đọc biển; quyền xem xét không phải bằng chứng placement đã thành công.

**Bài 3.** Không sửa report. Run đã thu đủ nhưng P05 không có dữ kiện ground hợp lệ. Lưu Cube_Decor, vị trí/response và trace params; kiểm nó có thực cần block Visibility trong fixture không. Nếu không, sửa cấu hình nguồn có revision rồi chạy mới. Nếu có, giữ ForeignSurface như kết quả đúng của query và thay thiết kế tác vụ một cách công khai. Không dùng số dự đoán của Landscape phía dưới thay quan sát.

**Bài 4.** Giữ TG-R01 cùng report/ảnh như lịch sử. Tạo TG-R02 và bảng oracle tương ứng; audit mặt cao/normal/collision. Hai instance bị kéo phải kiểm XY/Z/pivot/orientation và Type thực, miền đường, footprint, spacing. Chạy probe mới, kiểm kê mới và ảnh cùng camera. Height400 có thể cho Shrub qua height nhưng không tự xác nhận các điều kiện còn lại. Không gắn nhãn TG-R02 vào report cũ.

**Bài 5.** Có thể bàn giao ảnh minh họa và report probe với giới hạn đã nêu; chưa ký placement toàn cảnh, khả năng đi/đọc, hay ngân sách nền tảng. Ưu tiên: bổ sung TypeRevision/mesh/map vào inventory và kiểm vùng đường; audit mẫu instance/giao đất cùng terrain revision; thiết kế phép đo đúng thiết bị/build/camera nếu cần quyết định chi phí. Bảng quyết định phân loại: ảnh hỗ trợ mô tả hình hiện tại nhưng thiếu revision/camera thì chưa so thay đổi; inventory chỉ là số kê khai chưa nối được Type hiệu lực; probe hỗ trợ đúng mười hai điểm của TG-R01, không kết luận miền đường giữa chúng; FPS thiếu metadata không mở cổng ngân sách. Chỉ mở lại kết luận tương ứng sau khi có inventory nối nguồn, hồ sơ miền đường/quan sát phù hợp, hoặc phép đo có điều kiện nền. Không cần đợi đủ mọi loại bằng chứng mới bàn giao phần đã xác nhận, nhưng phải ghi phần còn mở.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Landscape 127 đỉnh với bước 100 cm chỉ dài 126 m?
2. Edit Layer và Foliage Type giữ hai loại dữ liệu nào?
3. Một Material tô đường màu nâu có tự cấm Foliage Mode đặt cây ở đó không?
4. Ground Slope Angle khác Align to Normal ở đâu?
5. Vì sao bGroundValid=false không được hiển thị Height=0 như một phép đo?
6. CompleteRun=true cùng SourceOracleMatches=9/12 nên được diễn giải thế nào?
7. Giảm cây nhìn thấy bằng culling có thay inventory map không?
8. Chưa chạy Unreal có thể bàn giao gì và phải giữ kết quả nào là chưa kiểm?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Có 126 khoảng giữa 127 đỉnh. Chiều dài tính số khoảng nhân bước, không nhân số đỉnh.
2. Edit Layer giữ đóng góp chỉnh sửa terrain; Type giữ chính sách/mesh cho foliage. Instance đã biên soạn là lớp kết quả cần audit riêng.
3. Không. Recipe màu không phải bộ lọc placement. Cần một cơ chế dữ liệu liên kết rõ hoặc bước vùng loại trừ/audit như fixture.
4. Slope là điều kiện mặt đất có được đặt; Align quyết định hướng instance sau khi được xét đặt. Giữ thẳng không miễn điều kiện dốc.
5. Zero có thể là cao độ thật của đường. Dùng nó cho dữ liệu thiếu tạo một phép đối chiếu giả thành công; phải giữ Result/NOT AVAILABLE.
6. Công việc thu đã kết thúc đủ, nhưng ba điểm nguồn không khớp oracle. Chưa thể ký terrain hoặc foliage đạt; cần đọc từng row và sai khác.
7. Không thể suy như vậy. Render và dữ liệu tồn tại là hai lớp; kiểm inventory bằng phạm vi đếm đúng, không bằng ảnh.
8. Có thể bàn giao đặc tả, asset recipe, bảng cấu hình, phép tính dựng và kế hoạch kiểm. Compile/runtime/render/placement thực, khả năng đi/đọc và chi phí phải giữ NOT RUN, NOT TESTED hoặc NOT MEASURED tới khi có bằng chứng.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Cấu trúc 4 component/127×127 đỉnh và span 126 m được tính đúng, transform đã ghi.
- [ ] EL_Base/EL_Form/EL_Trial có vai trò rõ, không collapse/xóa nguồn để che sai khác.
- [ ] Đường và vùng dành trống có kích thước riêng, không cây lấn lối hoặc vùng đọc.
- [ ] Material chẩn đoán được hiểu là màu, không bị gọi là mask placement tự động.
- [ ] Hai mesh đại diện/Type có path, revision, pivot/scale và chính sách collision rõ.
- [ ] Height/slope, orientation, surface filter và spacing được kiểm từng lớp.
- [ ] Tập cây cuối có inventory thực, không dùng số dự kiến hoặc số nhìn thấy thay thế.
- [ ] Probe đúng 12 ID/XY, trace gặp đúng Actor và không biến dữ liệu thiếu thành zero.
- [ ] Một Owner, một timer, một row mỗi callback và một terminal mỗi lượt.
- [ ] Clear/Close/EndPlay dọn đúng phần sở hữu, không sửa Landscape hay cây.
- [ ] Sửa terrain/Type/mesh kéo theo revalidation, không đổi nhãn hồ sơ cũ.
- [ ] Kết quả probe không bị nâng thành chứng nhận toàn cảnh hoặc khả năng tiếp cận.
- [ ] Các ca chưa chạy và chi phí chưa đo giữ nhãn đúng; không tự điền PASS.
- [ ] SourceOracleMatches chỉ đếm row ground hợp lệ đã qua cả khoảng Z lẫn slope của đúng category.
- [ ] Mỗi kết luận nguồn/placement/tuyến/chi phí dẫn tới bằng chứng riêng cùng revision, không bù ca thiếu bằng ca khác.
- [ ] Tài liệu được đối chiếu phiên bản engine thực trước khi triển khai.

## 16. Tài liệu tham khảo

- [Landscape Technical Guide — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6): cấu trúc quad/section/component và cách tính kích thước, dùng để kiểm phép tính nguồn.
- [Creating Landscapes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-landscapes-in-unreal-engine?application_version=5.6): các trường tạo Landscape và transform, đối chiếu trước khi sculpt.
- [Landscape Edit Layers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-edit-layers-in-unreal-engine?application_version=5.6): tách dữ liệu biên soạn; không thay kiểm kê instance.
- [Landscape Sculpt Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-sculpt-mode-in-unreal-engine?application_version=5.6): nhóm công cụ tạo hình, làm phẳng và ramp.
- [Landscape Materials — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-materials-in-unreal-engine?application_version=5.6): phân biệt material/target layer với recipe màu chẩn đoán của bài.
- [Foliage Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/foliage-mode-in-unreal-engine?application_version=5.6): phân loại Static Mesh/Actor Foliage, thao tác biên soạn và ranh giới render.
- [Open World Tools Property Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/open-world-tools-property-reference-in-unreal-engine?application_version=5.6): đối chiếu các trường placement, height, slope và instance.
- [UFoliageType — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Foliage/UFoliageType?application_version=5.5): tên thuộc tính khi cần đối chiếu Editor và API; không yêu cầu viết thêm runtime spawner.

Các trang Editor ghim 5.6 và API ghim 5.5 đã được đối chiếu khi soạn; engine của người học chưa được xác nhận. Một số URL không ghim như Grass Quick Start hiện ở nhánh 5.9. Khi UI hoặc hành vi khác bài, ghi version/settings/asset thực rồi tra nhánh tương ứng, không suy project đang dùng phiên bản mới nhất của website.
