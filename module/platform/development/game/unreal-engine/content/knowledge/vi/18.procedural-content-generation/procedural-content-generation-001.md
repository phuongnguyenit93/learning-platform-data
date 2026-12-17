# Xác định phạm vi khu vườn bằng PCG Volume và tạo tập điểm trên địa hình trong PCG Graph

> **Trọng tâm:** Một hình hộp bao quanh khu vườn chưa phải là một tập vị trí đặt cây. PCG Volume xác lập ngữ cảnh không gian cho lần sinh; Landscape cung cấp bề mặt; PCG Graph biến những đầu vào ấy thành dữ liệu điểm. Bài này dựng một khu vườn bảo tàng ảo nhỏ và bàn giao tập ứng viên có thể kiểm tra, chưa đặt bất kỳ cây nào.
>
> **Nguyên tắc cốt lõi:** Tách phạm vi dự định, bounds thật của component, bề mặt đầu vào và dữ liệu đầu ra. Không suy từ hình debug rằng đã chọn đúng Landscape, không suy số cây từ mật độ, và không dùng một lần Generate thành công thay cho kiểm tra dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt PCG Volume, PCG Component, PCG Graph, Landscape data và Point Data.
- Mô tả một miền khu vườn bằng tâm, kích thước đầy đủ, các mặt min/max và đơn vị nhất quán.
- Dựng một Landscape nhỏ, một Volume và graph tối thiểu lấy mẫu trên bề mặt, không trộn với lấy mẫu thể tích.
- Đọc Point Extents, Looseness, mật độ cấu hình và seed mà không hứa trước số lượng chính xác.
- Dùng đúng debug object, node và bảng dữ liệu để phân biệt graph không có dữ liệu với graph có điểm nhưng không thấy hình.
- Thực hiện các ca thay đổi một yếu tố, giữ bản ghi nguồn, giới hạn và kết luận riêng.
- Bàn giao một artifact Editor đầu-cuối với dữ liệu điểm, hồ sơ nghiệm thu và các câu hỏi chưa được xác nhận.

Bài thuộc chương **Sinh môi trường với PCG** của module Unreal Engine với Blueprint và C++. Phần thực hành chọn **Editor và PCG Graph**, chưa cần viết C++ hoặc Blueprint tùy biến. Khu vườn chỉ là môi trường trang trí trong trò chơi: không thiết kế sinh học, không điều khiển thiết bị ngoài đời và không suy tiêu chuẩn cảnh quan thực từ đơn vị của engine.

**Giới hạn xác nhận:** đây là đặc tả để người học dựng lại. Chưa có project được tạo, graph được chạy, ảnh debug được thu hoặc tập điểm được xuất kèm bài. Mọi kết quả thực nghiệm bên dưới khởi đầu là **NOT RUN**. Các số tọa độ là dữ kiện thiết kế; phép tính min/max và diện tích là tính tay, không phải log của Unreal.

## 1. Bốn đối tượng cần chỉ đúng trước khi nối dây

### 1.1. Volume là miền làm việc, không phải cây

PCG Volume trong sản phẩm nằm trên một phần Landscape của công viên bảo tàng. Hộp wireframe không tự biến thành bề mặt đất, không phải hàng rào collision và không tự sinh mesh. Tăng chiều cao hộp cũng không nhất thiết tăng diện tích mặt đất được lấy mẫu.

Nếu dịch hộp tới nơi không có surface đầu vào, việc hộp vẫn tồn tại không buộc graph phải có điểm. Vì vậy cần ghi tâm, kích thước đầy đủ, rotation, graph và owner thay vì chỉ nói “vườn rộng khoảng bốn mươi mét”.

### 1.2. Component là instance thực hiện graph

Graph là asset dùng lại; PCG Component trên Volume là ngữ cảnh dùng asset đó. Đổi node trong asset khác với đổi seed của một component. Bài chỉ có một component tham gia bộ ca để giảm nhập nhằng Debug Object, không phải vì engine chỉ cho một.

Không thêm Volume để chữa “không thấy điểm”. Trước hết xác định component đang dùng asset nào, lấy dữ liệu ở đâu và bảng inspection thuộc instance nào. Hai tập debug chồng nhau dễ che lỗi nguồn.

### 1.3. Landscape data là bề mặt để hỏi

Graph dùng Get Landscape Data và một Landscape duy nhất. Plane Static Mesh đặt trên đất không tự thành nguồn của node này. Bài không dùng raycast lấy bất kỳ thứ gì bên dưới, Mesh Sampler hoặc NavMesh.

Nếu cần lấy mẫu một mặt đá Static Mesh trong phạm vi khác, phải đổi hợp đồng nguồn và node phù hợp. Không gọi chung tất cả là “đất” rồi giả định cùng hành vi.

### 1.4. Point Data chưa phải quần thể cây

Point có transform, density, bounds và seed; hộp debug không phải tán cây, màu debug không phải tính chất cây. Một row chưa chứng minh mesh tương lai không chạm lối đi.

[PCGPoint, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGPoint?application_version=5.6) cho phép đối chiếu schema điểm. Bài dùng API làm tài liệu tham khảo, không chạy Python. Bàn giao ứng viên phải ghi rõ chưa có placement, collision cây hay luật khoảng cách.

## 2. Miền không gian: viết được trước khi kéo gizmo

### 2.1. Kích thước đầy đủ khác half extent

Quy ước dữ liệu của bài dùng centimet cho tọa độ world, và bảng luôn ghi **kích thước đầy đủ**. Một hộp rộng 4.000 cm có half extent theo X là 2.000 cm, không phải 4.000 cm. Khi UI hiển thị extents thay vì size, phải đổi rõ tên cột.

Với hộp không xoay có tâm C và kích thước đầy đủ S:

```text
Half = S / 2
Min  = C - Half
Max  = C + Half

C = (0, 0, 200) cm
S = (4000, 3000, 2000) cm

Min = (-2000, -1500, -800) cm
Max = ( 2000,  1500, 1200) cm
FootprintXY = 40 m × 30 m = 1200 m²
```

Đây là kiểm toán số học của hình hộp dự định. Nó không đọc bounds thật của component, không bảo đảm Landscape cao đúng miền Z và không tính diện tích bề mặt dốc. Không gán 1.200 m² cho tổng diện tích lá, tán hoặc độ che phủ tương lai.

Scale của Actor và kích thước brush cũng không cùng nghĩa. Nếu brush đã có kích thước đầy đủ đúng yêu cầu mà Actor scale còn là (2,1,1), world footprint sẽ khác bảng. Vì vậy fixture chọn brush được chỉnh kích thước và Actor scale=(1,1,1), rotation=(0,0,0).

### 2.2. Bounds là hợp đồng cần đọc lại

Bảng kế hoạch là Intent. Hình wireframe, Details và dữ liệu debug thuộc Observed. Người dựng phải giữ riêng hai nhóm đó. Chỉ chép số từ bảng vào báo cáo không tạo readback.

Trước Generate, ghi tọa độ Actor, rotation, scale và brush dimensions; dùng top view cùng side view kiểm các mặt hộp. Nếu phiên bản hiển thị một loại bounds khác, ghi rõ đang đọc gì. Không lấy một Bounding Box của toàn bộ nhóm Actor để xác nhận miền của PCG Component riêng lẻ.

Fixture không chứa component trang trí trên PCG Volume. Nhãn chữ và thước tham chiếu nằm ở Actor khác. Cách làm này tránh tình trạng thêm một TextRender xa hộp rồi vô tình làm loại bounds đang được dùng khó giải thích.

### 2.3. Phạm vi sampling không phải vùng đặt cây an toàn

Tập đầu ra là **ứng viên bề mặt**. Chưa có luật trừ lối đi, giới hạn dốc, khoảng cách giữa cây hoặc footprint mesh. Những nội dung đó cần bước xử lý riêng, không được ký nghiệm thu chỉ từ bài này.

Ở sát biên, cần phân biệt:

| Đối tượng được xét | Câu hỏi |
|---|---|
| Tâm điểm | Tọa độ có nằm trong miền báo cáo không? |
| Bounds của điểm | Hộp biểu diễn có cắt qua mép không? |
| Mesh tương lai | Hình thật, pivot và scale sẽ chiếm chỗ nào? |
| Luật khu vườn | Phần nào cần khoảng lùi, lối đi hoặc loại trừ? |

Một tâm ở sát mép và bounds nhô ra chưa tự chứng minh sampler sai; đó có thể là đúng dữ liệu nhưng chưa đủ cho bước placement. Ngược lại, thấy hộp debug ở ngoài rất xa không nên được bỏ qua bằng câu “bounds mà”. Phải đọc tâm, bounds và nguồn của đúng dòng.

Bài ghi riêng số dòng NearBoundary và OutOfReportedDomain. Không âm thầm xóa các dòng để ảnh trông gọn. Nếu hành vi biên của phiên bản không khớp hợp đồng đã ghi, giữ trạng thái cần điều tra trước khi chuyển dữ liệu cho spawner.

## 3. Luồng đầu-cuối và loại bằng chứng

```mermaid
flowchart TD
    A[Chốt câu hỏi và phiên bản] --> B[Tạo một Landscape nguồn]
    B --> C[Audit hình học và miền cao độ]
    C --> D[Đặt PCG Volume]
    D --> E[Đọc lại tâm size scale]
    E --> F[Gán đúng PCG Graph]
    F --> G[Landscape data tới Surface Sampler]
    G --> H[Giữ miền hữu hạn]
    H --> I[Generate một cấu hình]
    I --> J{Có lỗi hoặc thiếu dữ liệu?}
    J -->|Có| K[Lưu chẩn đoán và chưa kết luận]
    J -->|Không| L[Chọn đúng Debug Object]
    L --> M[Đọc bảng Point Data]
    M --> N[Đối chiếu miền và mặt đất]
    N --> O[So ca chỉ đổi một yếu tố]
    O --> P[Đóng debug và phục hồi nền]
    P --> Q[Bàn giao graph cùng hồ sơ]
```

Sơ đồ không phải graph PCG có thể paste vào Editor. Nó mô tả trách nhiệm triển khai và nghiệm thu. Graph thật ở mục 7 chỉ cần nguồn, sampler và output; phần kiểm toán do người dựng làm bằng dữ liệu quan sát, không phải một mũi tên tự biến thành chức năng.

Có bốn cổng độc lập:

1. **Nguồn đúng:** một Landscape và một component có miền đã chốt.
2. **Graph đúng:** node, đường dây và settings đúng cấu hình đang ghi.
3. **Dữ liệu được quan sát:** đúng component, node và lần sinh; bảng có schema cần đọc.
4. **Kết luận có giới hạn:** dữ liệu ứng viên, chưa placement, chưa đánh giá hiệu năng hay trải nghiệm.

Nếu cổng một sai, không tăng mật độ để bù. Nếu cổng ba chưa đọc được, không lấy ảnh điểm làm bảng dữ liệu. Nếu chỉ có vài row mẫu, chỉ được nói đã kiểm vài row; muốn phát biểu “mọi tâm trong miền” cần kiểm toàn bộ tập được bàn giao hoặc dùng phép kiểm có phạm vi đầy đủ tương đương.

## 4. Sản phẩm mẫu: Museum Garden Point Survey

### 4.1. Mục đích và đầu ra

Người phụ trách cần chọn một phần đất trong công viên bảo tàng để chuẩn bị bố trí cây trang trí. Nhiệm vụ hiện tại chưa phải làm một khu vườn đẹp. Họ cần biết miền nào đang được lấy mẫu, điểm nằm ở bề mặt nào và một thay đổi cấu hình đã làm thay đổi loại dữ liệu nào.

Sản phẩm bàn giao gồm:

| Thành phần | Tên trong fixture | Vai trò |
|---|---|---|
| Level | L_GardenPointSurvey | Chứa nguồn và miền kiểm |
| Landscape | LS_GardenSurvey | Nguồn bề mặt duy nhất |
| PCG Volume | PCGV_GardenSurvey | Owner của component và miền sampling |
| PCG Graph | PCG_GardenSurfacePoints | Tạo Point Data, không spawn mesh |
| Material nguồn | M_GardenSurveyGround | Màu nền trung tính, không displacement |
| Marker tham chiếu | REF_Origin, REF_Corner01–04 | Nhìn đối chiếu, không phải dữ liệu đầu vào |
| Hồ sơ | GP-R01 và các RunId | Giữ cấu hình, kết quả, Unknowns |

Mỗi tên trên là tên do bài thiết kế, không phải asset mặc định trong engine. Cần tự tạo chúng theo recipe. Không phụ thuộc sample project bên ngoài, asset trả phí hoặc code ẩn.

Đầu ra hoàn chỉnh là level lưu được, graph có dây đúng, một tập Point Data được inspection và phiếu từng ca. Một screenshot dày chấm xanh thiếu graph/metadata chưa đủ. Một graph đẹp nhưng không gán vào component cũng chưa đủ.

### 4.2. Hình học nguồn

Landscape baseline dùng cấu hình sau:

| Trường | Giá trị thiết kế |
|---|---|
| Section Size | 63×63 quads |
| Sections Per Component | 1×1 |
| Number of Components | 2×2 |
| Overall Resolution | 127×127 vertices |
| Scale XY | 100 cm cho một bước lưới |
| Rotation | (0,0,0) |
| Miền XY dự định | -6300..6300 theo mỗi trục |
| Mặt đất baseline | Phẳng, quanh Z=0 |
| Số Landscape tham gia | 1 |

Hai component nối theo một trục tạo 126 quads, không phải 128 quads; thêm một hàng đỉnh chung cho 127 vertices. Chiều dài là 126×100=12.600 cm=126 m. Không tính 127×100 thành chiều dài giữa hai mép.

Vị trí Landscape trong UI có thể dựa trên gốc lưới thay vì tâm ảnh preview. Khi tạo, đặt và đọc lại bốn góc để đạt miền world dự định. Không lấy việc Actor Location hiển thị một số quen thuộc làm chứng minh bốn mép đúng. Điều kiện nghiệm thu nguồn là miền quan sát, không phải mẹo dựa vào pivot.

[Landscape Technical Guide, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6) giải thích quan hệ component, quads và độ phân giải. Bảng trên là lựa chọn nhỏ của fixture, không phải kích thước tối ưu cho mọi nền tảng.

### 4.3. Các miền được dùng trong bộ ca

| Mã miền | Tâm world cm | Kích thước đầy đủ cm | Vai trò |
|---|---|---|---|
| V_BASE | (0,0,200) | (4000,3000,2000) | Miền vườn chính |
| V_SMALL | (0,0,200) | (2000,1500,2000) | Thu hẹp footprint, giữ nguồn |
| V_SHIFT | (3000,0,200) | (4000,3000,2000) | Dịch miền sang phải, vẫn trên đất |
| V_AWAY | (20000,0,200) | (4000,3000,2000) | Miền không giao Landscape |
| V_LOW | (0,0,-2000) | (4000,3000,200) | Ca chẩn đoán miền Z, không mặc định kết quả |

V_SHIFT có X từ 1.000 tới 5.000, nằm trong miền Landscape dự định. V_AWAY có X từ 18.000 tới 22.000, tách khỏi nguồn. V_LOW được dùng để quan sát cách phiên bản đang lấy bounds và surface, không được viết trước “chắc chắn bằng không” nếu chưa đối chiếu hành vi của node.

Không chạy nhiều Volume cùng lúc cho năm miền. Một PCG Volume được chỉnh theo đúng một hàng cho mỗi ca, sau khi đã lưu hồ sơ ca trước. Làm như vậy tránh nhìn nhầm dữ liệu của nhiều instance, không phải để mô phỏng streaming.

### 4.4. Lựa chọn thiết kế và đánh đổi

| Quyết định | Vì sao chọn | Đánh đổi phải giữ |
|---|---|---|
| Một Landscape | Giảm nhập nhằng surface | Chưa xử lý nhiều nguồn hoặc Landscape proxy phức tạp |
| Volume không xoay | Min/max và lỗi scale dễ kiểm toán | Không dạy clipping vùng xoay trong bài đầu |
| Chỉ xuất Point Data | Tách sampling khỏi mesh | Chưa có sản phẩm trồng cây hoàn chỉnh |
| Không partition component | Một debug instance để học | Không suy hiệu năng thế giới lớn |
| CPU, graph nhỏ | Tránh khác đường thực thi che ý nghĩa node | Chưa đánh giá GPU PCG |
| Một biến mỗi ca | Nối thay đổi với bằng chứng | Cần phục hồi baseline cẩn thận |
| Hai mức địa hình | Phân biệt mặt phẳng và mặt thay đổi | Sculpt revision phải được lưu, không dùng tay nhớ hình |

Các quyết định này bảo vệ việc đọc dữ liệu chứ không nhằm đề xuất kiến trúc production. Khi dự án có hàng trăm vùng hoặc runtime generation, cách giữ phạm vi và hồ sơ còn cần thiết, nhưng cách thực thi và theo dõi phải được thiết kế lại.

Ngoại lệ quan trọng: người dựng thêm một Landscape thử ở xa rồi quên. Fixture không còn thỏa giả định một nguồn. Phải loại nguồn thử khỏi bộ ca hoặc lập manifest mới và chọn nguồn rõ ràng trước khi diễn giải. Không sửa graph bằng một bộ lọc ngẫu nhiên chỉ để trở lại hình giống ảnh.

### 4.5. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–9 triển khai cùng một Museum Garden Point Survey: biên soạn nguồn → đọc lại miền → gán graph → Generate một cấu hình → inspection đúng output → đối chiếu và phục hồi. Đầu vào là GP-R01 hoặc revision được chỉ định, một Landscape, một PCG Component và manifest đã chốt; đầu ra là level/graph lưu được cùng hồ sơ dữ liệu, không phải cảnh cây đã hoàn thiện.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Landscape duy nhất, resolution, miền world và cao độ thực cùng SourceRevision | Sửa nguồn rồi audit lại; không dùng material hoặc tên Actor thay việc đọc surface |
| Miền và owner | Cùng PCGV_GardenSurvey/component, brush size, transform và min/max thực của ca | Giữ sai khác với Intent; chưa lấy bảng số kế hoạch làm kết quả readback |
| Graph và settings | Dây nguồn→sampler→Output, Bounding Shape/Unbounded và hai seed cùng GraphRevision | Dừng diễn giải count; không thêm node bù ảnh hoặc đổi mật độ để che sai nguồn |
| Lượt sinh | Một RunId, thay đổi duy nhất, trạng thái/lỗi và thời điểm quan sát đúng component | Timeout quan sát không thành xác nhận job đã hủy; dữ liệu chưa nhận dạng không được gán cho lượt mới |
| Dữ liệu và kết luận | Object/node/pin/dataset, tổng count, số row đã kiểm, tâm/bounds và ngoại lệ thuộc cùng lượt | Giữ empty, missing và row ngoài miền thành các dữ kiện khác nhau; kiểm mẫu chỉ cho kết luận mẫu |
| Phục hồi và chuyển giao | C13 đã hoàn tác, graph cuối nối Output, baseline và Unknowns cùng hồ sơ | Chưa có bằng chứng giữ NOT RUN; chưa có spawner không ký placement, lối đi hoặc hiệu năng |

Bảy quyết định ở mục 4.4 có dấu vết cần bảo vệ: **một Landscape** qua manifest/selector, **Volume không xoay** qua phép đổi size sang min/max, **chỉ Point Data** qua graph không spawner, **không partition** qua một debug instance, **CPU** qua settings, **một biến** qua diff manifest, và **hai địa hình** qua SourceRevision/cao độ. Mỗi lựa chọn giảm một loại nhập nhằng nhưng cũng giới hạn điều được suy rộng; không dùng bảng thiết kế thay hồ sơ thực hiện.

**Ngoại lệ cần bàn giao rõ:** sau C13, sampler vẫn có row nhưng Output không còn nhận dữ liệu. Giữ hồ sơ ca âm với đúng node/output đã đọc; phục hồi dây, lưu graph rồi tạo RunId baseline mới. Không gắn tập upstream của ca lỗi vào nhãn output đã phục hồi, không xóa ca âm để bộ hồ sơ chỉ còn hình đúng.

Người nhận phải lần theo được một CaseId từ manifest tới dữ liệu và câu kết luận, rồi chỉ ra phần nào là tính tay, đọc cấu hình hay quan sát generation. Rà đúng graph chưa chứng minh lần sinh đã hoàn tất; đủ count chưa chứng minh mọi row hợp lệ; cả hai chưa chứng minh một cây tương lai đứng đúng vị trí.

## 5. Chuẩn bị level và biên soạn nguồn có thể quay lại

### 5.1. Chốt phiên bản và phạm vi công cụ

Dùng map thực hành riêng, bật Procedural Content Generation Framework nếu chưa bật và chỉ restart khi Editor yêu cầu. Ghi engine version đầy đủ, PCG plugin và nền tảng Editor.

Recipe đối chiếu node/API UE 5.6; trang tổng quan không ghim bản đang mở ở nhánh 5.9. Nếu UI khác, đối chiếu đúng bản trước khi nối một node tên gần giống. Không cần Geometry Script Interop cho graph chỉ lấy Landscape. Không thêm Biome, GPU hoặc runtime generation vào fixture đầu.

### 5.2. Tạo Landscape baseline

Mở Landscape mode, nhập bảng 4.2 và kiểm Overall Resolution trước Create. Nếu thấy 253×253 thì sections/components khác fixture; sửa trước khi tạo, không scale một bản lớn cho ảnh giống.

Đặt nhãn LS_GardenSurvey. Kiểm bốn góc world bằng top view/thước để đạt miền XY yêu cầu, không suy từ pivot. Nguồn baseline không hole, spline deformation hoặc lớp sculpt chưa biết. Mặt đất rộng hơn Volume để ca dịch vẫn nằm trên cùng nguồn.

Material trung tính, không World Position Offset; chưa cần cỏ đẹp. Shader dịch render trong khi heightfield không đổi sẽ làm khó đọc sự khác nhau giữa mặt nhìn thấy và surface dữ liệu.

[Creating Landscapes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-landscapes-in-unreal-engine?application_version=5.6) mô tả các trường tạo nguồn. Audit sau Create là yêu cầu của bài, không có một nút tự ký xác nhận. Ghi bốn góc và một điểm giữa; chưa đo được thì giữ ObservedZ=NOT READ, không điền 0 từ bảng kế hoạch.

### 5.3. Revision địa hình thứ hai

Lưu GP-R01 phẳng và hồ sơ nền trước. Sau đó tạo GP-R02 với một gò thấp trong X=0..1000, Y=0..1000; đỉnh dự định Z=150..350 cm. Đây là mục tiêu tạo hình, không phải kết quả nét cọ được bảo đảm.

Chọn đúng Landscape, giữ XY/scale/components, Sculpt/Smooth trên lớp có tên nếu dùng Edit Layers, không đổi material/seed/sampler. Đọc lại cao độ thực, lưu ảnh top/side và source revision trước Generate.

Không dùng số lần quét cọ làm oracle. Nếu gò không đạt miền, sửa rồi audit, không sửa báo cáo để khớp hình. GP-R02 chỉ hỏi translation của điểm có phản ánh surface mới không; chưa đánh giá cây trên dốc.

### 5.4. Marker không phải dữ liệu đầu vào

Đặt bốn marker góc V_BASE và một marker gốc trên Actor riêng, không collision và không làm component con của Volume. Graph không đọc chúng. Chúng giúp caption ảnh, không chứng minh cao độ hay identity nguồn.

Giữ Source, Survey và Reference trong folder Editor riêng để dễ tìm. Folder không thay selector của node. Với V_SHIFT, nguồn Landscape đứng yên; nếu dời marker minh họa, chụp lại nhãn và không dời nguồn theo Volume.

## 6. Dựng PCG Volume và đọc lại miền

### 6.1. Hình hộp của fixture

Đặt PCG Volume, đổi nhãn PCGV_GardenSurvey. Chỉnh brush/hình hộp tới V_BASE, rotation zero, scale một; kiểm các mặt world bằng top/side view. Nếu UI chỉ cho dùng scale, ghi cả kích thước cơ sở và scale thực trong manifest biến thể, không giả vờ nó là GP-R01.

Đừng nhập scale=(40,30,20) rồi gọi đó là size theo mét. World size còn phụ thuộc hình nguồn. Miền Z cần chứa mặt đất; tăng chiều cao không tạo thêm surface vì nguồn vẫn là Landscape.

### 6.2. Component và cấu hình

Chọn PCG Component trong Details, gán đúng PCG_GardenSurfacePoints; ghi asset path để tránh hai tên ngắn trùng nhau. Fixture không partition, không hierarchical/GPU, chọn On Demand khi bản Editor cung cấp. Tắt generate-on-drop nếu có để tránh dữ liệu đổi giữa lúc ghi cấu hình.

Đối chiếu [PCGComponent, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGComponent?application_version=5.6) về graph instance, trigger, partition và seed. Cờ Generated không tự xác nhận nội dung đúng.

ComponentSeed=1520; SamplerSeed=73. Hai số có owner khác nhau, không gộp vào một cột “seed”.

### 6.3. Context debug

Chỉ một component tham gia bộ ca. Debug Object trong Graph Editor phải trỏ tới component của Volume này, không chọn dòng đầu từ clone đã thử.

Phân biệt ba lựa chọn: Actor/Component để thao tác, Debug Object để chọn ngữ cảnh thực thi, node/output để chọn giai đoạn dữ liệu. Caption bằng chứng phải ghi đủ. Folder hoặc label đẹp không thay identity thực.

## 7. PCG Graph tối thiểu: bề mặt, sampler, output

### 7.1. Asset và đường dây

Tạo PCG Graph trống, đặt tên PCG_GardenSurfacePoints. Nếu hộp chọn template xuất hiện, chọn graph rỗng. Không bắt đầu từ forest template có spawner, density filter và transform mà chưa biết.

Giữ Input/Output mặc định của graph nhưng **không dùng Input để thay nguồn Landscape**. Thêm Get Landscape Data và Surface Sampler. Đường dữ liệu chính là:

```text
PCG_GardenSurfacePoints

Get Landscape Data
    output Landscape/surface data
        -> Surface Sampler : Surface

Surface Sampler
    output Point Data
        -> Output : In

Surface Sampler : Bounding Shape
    không nối trong baseline

Không có:
    Static Mesh Spawner
    Spawn Actor
    Volume Sampler
    Transform Points
    Density Filter
    Projection
```

Tên pin có thể được bản Editor rút gọn, nhưng loại và vai trò phải đúng. Nếu không thấy Surface pin, kiểm đang chọn Surface Sampler chứ không phải một node tên gần. Nếu pin không tương thích, đọc tooltip và tài liệu đúng phiên bản; không nối qua một conversion chưa hiểu để hết lỗi.

Baseline có đúng một Landscape. Đọc settings nguồn của Get Landscape Data để bảo đảm không vô tình chọn Self trong khi Self là PCG Volume chứ không phải Landscape. Dùng phạm vi chọn Landscape của node phù hợp với bản đang cài và kiểm output thực trả về. Lưu ảnh settings nguồn và danh tính LS_GardenSurvey; không chỉ ghi tên node.

[PCG Node Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6) phân biệt Get Landscape Data, Surface Sampler và Volume Sampler. Sản phẩm này chỉ dùng ba vai trò nguồn bề mặt, lấy mẫu và xuất dữ liệu, không triển khai cả danh mục node.

### 7.2. Tại sao Bounding Shape để trống?

Đó là một lựa chọn **có chủ ý**: baseline kiểm miền actor bounds khi **Unbounded=false**. Để trống pin không có nghĩa graph không bị giới hạn; cũng không có nghĩa mọi node trong PCG đều tự dùng cùng loại giới hạn.

Theo [PCGSurfaceSamplerSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGSurfaceSamplerSettings?application_version=5.6), khi không cung cấp Bounding Shape, actor bounds được dùng để giới hạn miền sinh; Unbounded cho phép bỏ giới hạn đó. Bài giữ false và không chạy ca Unbounded=true trên toàn Landscape.

Nếu sau này nối một shape tường minh, cần lập graph revision và mô tả shape ấy. Không để pin đang nối dữ liệu khác rồi tiếp tục giải thích ảnh bằng bounds của Volume. Mối quan hệ thay đổi phải xuất hiện trong manifest.

Ca “không có dây Input→Bounding Shape” ở đây không phải lỗi thiếu bước. Nó làm cơ chế fallback đang được học trở nên rõ. Người nhận phải chỉ được Unbounded=false trong settings và miền component đang được dùng, thay vì thêm dây theo trí nhớ một tutorial khác.

### 7.3. Cấu hình sampler baseline

| Trường | Giá trị GP-R01 |
|---|---|
| Points Per Square Meter / Squared Meter | 0,10 |
| Point Extents X/Y/Z | 50 / 50 / 50 cm |
| Looseness | 1,0 |
| Seed của node | 73 |
| Unbounded | false |
| Execute on GPU | false nếu bản có trường này |
| Use Legacy Grid Creation Method | false nếu bản có trường này |
| Bounding Shape input | không nối |
| Các thuộc tính còn lại | giữ mặc định của bản đang dùng và chụp vào manifest |

Đối chiếu locale: 0,10 trong văn bản tương ứng số thập phân 0.10 nếu Editor yêu cầu dấu chấm. Không nhập “10” rồi cho rằng nó nghĩa 0,10. Tương tự Point Extents không phải chiều rộng đầy đủ của hộp debug.

API UE 5.6 mô tả Extents là nửa kích thước, Looseness điều khiển vị trí trong ô và có lựa chọn legacy. Vì cơ chế tạo lưới có thể khác giữa bản và chế độ, bài **không suy công thức đếm chính xác** từ một mô tả ngắn của tutorial. Ghi trạng thái legacy thực; không so hai lượt khác cơ chế rồi kết luận seed không ổn định.

0,10 điểm/m² nhân 1.200 m² cho 120 là một phép ước lượng giúp nhận ra sai đơn vị, **không phải oracle N=120**. Mật độ, kích thước ô, clipping, biên và nguồn thực cùng ảnh hưởng dữ liệu. Hãy đọc N thực từ đúng output.

### 7.4. Output phải nối và graph phải tự giải thích

Nối output sampler tới Output.In, lưu graph. Thêm comment ngắn trên ba vùng: Source, Sampling, Output. Comment không thực hiện logic; mục đích là người nhận nhìn ra node nào trả surface và node nào trả points.

Không dùng một Debug node như thay thế cho Output. Tập bàn giao cần đi tới Output, còn debug giúp đọc nó. Nếu muốn có điểm kiểm tra thường trực, có thể thêm Debug trong một graph revision riêng, nhưng baseline không cần vì bật debug trực tiếp trên node là đủ.

Không thêm Transform Points để “hạ điểm xuống đất”. Surface Sampler đã được chọn để lấy bề mặt. Nếu vị trí nhìn lơ lửng, đọc transform của point và cách debug vẽ bounds trước; một offset bù mắt có thể làm dữ liệu thật sai.

### 7.5. Quy tắc kết thúc phạm vi

Đến đây chưa có cây và đó là đúng sản phẩm. Không kéo một mesh vào spawner để ảnh đẹp hơn trước nghiệm thu sampling. Nếu người nhận hỏi “sao không thấy cỏ?”, câu trả lời là đang bàn giao dữ liệu ứng viên, chưa placement.

Tập điểm đã có thể được dùng làm đầu vào của bài sau, nhưng phải đi cùng giới hạn: chưa tránh lối đi, chưa lọc dốc, chưa kiểm footprint và chưa đánh giá chi phí. Thêm một node ngay trước khi gửi mà không cập nhật hồ sơ làm dữ liệu mất tính truy nguyên.

## 8. Một lượt Generate có thể kiểm toán

### 8.1. Phiếu cấu hình trước khi sinh

Mỗi lượt có RunId như GP01. Ghi trước Generate:

```text
RunId / CaseId
EngineVersion / PCG plugin
Map / SourceRevision / GraphRevision
OwnerVolume / Component / GraphAssetPath
LandscapeIdentity / LandscapeRevision
ActorLocation / Rotation / Scale
BrushFullSize / ReportedMinMax
ComponentSeed / SamplerSeed
Density / Extents / Looseness
Legacy / Unbounded / Partition
DebugObject / InspectedNode / Output
ObservedCount = NOT READ
Evidence = NOT RUN
Unknowns = ...
```

Đây là schema hồ sơ, không phải file import engine. Giữ riêng Intent và Observed; trường chưa đọc không thành 0. Dữ liệu cũ có thể còn nhìn thấy trong lúc chỉnh nguồn, vì vậy cần biết lần Cleanup/Generate nào và context nào đang được inspection.

### 8.2. Trình tự hữu hạn

1. Phục hồi đúng nền/biến thể, lưu level và graph.
2. Chọn component, kiểm lại graph/bounds/seed.
3. Tắt debug ngoài phạm vi.
4. Cleanup khi cần làm sạch lần trước; đợi trạng thái thực kết thúc, không bấm liên tiếp.
5. Generate một lần, chờ hoàn tất hoặc giữ lỗi thực.
6. Chọn Debug Object/node/output, đọc bảng và lưu bằng chứng.
7. Chỉ chuyển ca sau khi hồ sơ lượt hiện tại đã chốt.

Không quy định “hai giây là xong” vì chưa đo máy/graph. Nếu vượt thời hạn phiên thực hành đã chốt, ghi TIMEOUT_OBSERVATION và thời gian thực, dừng bấm lặp để điều tra; chưa được nói engine đã hủy job.

Không kéo gizmo giữa lúc thu bảng. Nếu source/settings đổi, hồ sơ đó không còn so sánh được: giữ sai khác, đặt RunId mới và Generate lại.

### 8.3. Debug rồi inspection

Chọn Surface Sampler, dùng D để bật debug hoặc chức năng UI tương đương. Kiểm Debug Object của PCGV_GardenSurvey; dùng top và side view.

Mở inspection/Attributes ở output điểm trong Graph Editor, chọn đúng dataset. Đọc count, vị trí, bounds, density và seed thực có. Tên panel/phím có thể khác theo bản; dùng menu inspection tương ứng, không đoán một phím tắt chưa biết.

[PCG Overview](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview-for-unreal-engine?lang=en-US) mô tả component, graph và debug; trang hiện nhánh 5.9 nên cần đối chiếu UI thực. Có hình nhưng bảng trống thì kiểm node/context; có row nhưng không thấy hình thì kiểm debug/camera/kích thước. Hai công cụ không thay bằng chứng cho nhau.

### 8.4. Count có phạm vi

| Đại lượng | Nghĩa |
|---|---|
| DatasetCount | Số nhóm dữ liệu |
| PointCount | Điểm trong dataset đang chọn |
| TotalPointCount | Tổng điểm thuộc output bàn giao |
| InspectedRows | Số row thực sự đã đối chiếu |
| VisibleBoxes | Hình nhìn thấy, không dùng làm tổng dữ liệu |
| FutureMeshCount | Chưa có vì không có spawner |

Nhiều dataset ngoài dự định phải được giải thích, không cộng tùy tiện thành một tập. Mọi N cần object/node/pin/dataset và đơn vị. Số row trên một trang đang cuộn không phải toàn bộ N.

## 9. Kiểm dữ liệu đầu ra theo từng lớp

### 9.1. Tâm và miền

Đọc vị trí từ transform, xác định world/local trước khi so. Baseline không xoay/scaling để giảm nhập nhằng, không phải lý do bỏ quy ước.

```text
Quy tắc worksheet, chưa phải node đã tạo:
epsilon = 1 cm
CenterInReportedBox(P):
  -2000-epsilon <= X <= 2000+epsilon
  -1500-epsilon <= Y <= 1500+epsilon
   -800-epsilon <= Z <= 1200+epsilon
NearXYBoundary:
  tâm trong XY, cách cạnh gần nhất <= 50 cm
OutsideCenter:
  không qua CenterInReportedBox
```

1 cm là dung sai của fixture, không là cam kết độ chính xác engine. 50 cm dựa extent baseline, đổi extent phải cập nhật phân tích. Nếu có OutsideCenter, giữ row/settings/bounds và điều tra cách phiên bản xử lý biên; chưa ký yêu cầu tâm nằm chặt trong hộp, cũng không mặc định engine lỗi.

### 9.2. Surface khác hình debug

Ở GP-R01, so translation Z với mặt phẳng thực đã đọc; đỉnh hộp debug không phải gốc cây. Ở GP-R02, so với surface mới tại XY tương ứng, không ép mọi Z về 0.

Không ghép cùng PointIndex thành cùng điểm khi XY giữa hai lần đã đổi. Không dùng góc box làm phép đo slope hoặc thêm Transform Z bù bằng mắt. Bài đầu xác nhận nguồn/translation; chưa lọc dốc.

### 9.3. Kiểm mẫu hoặc toàn tập

Ghi InspectedRows và cách chọn mẫu. Kết luận toàn tập cần kiểm mọi row của output bàn giao hoặc phép kiểm đầy đủ tương đương. Nếu UI hỗ trợ copy/export, kiểm số row sau copy với count; nếu không, ghi giới hạn của cách đọc tay, không bịa nút Export CSV có ở mọi bản.

Cap vận hành của bài là 5.000 điểm cho kiểm tay. Vượt cap thì giữ count, lập cấu hình nhỏ hơn ở RunId mới hoặc thiết kế công cụ kiểm; không cắt 5.000 row đầu rồi báo toàn tập. Đây không là giới hạn PCG.

### 9.4. Lặp và identity

Seed chỉ có ý nghĩa cùng nguồn, miền, graph, settings và phiên bản. So hai baseline theo tiêu chí đã ghi: count, tập vị trí trong dung sai và trường thuộc tính cần thiết; thứ tự bảng có thể khác nên không dùng ảnh hoặc index thay equality.

PointIndex là địa chỉ của lượt đang đọc, không là ID lâu dài của cây qua revision. Nếu mới so vị trí thì không tự nhận metadata toàn bộ giống nhau.

## 10. Bộ ca thay đổi một yếu tố

Mỗi ca bắt đầu từ GP-R01 hoặc revision được chỉ định. Phục hồi cả hình học Volume lẫn settings graph; chỉ đổi dòng được nêu. Không cộng dồn V_SMALL của ca trước với density của ca sau rồi ghi tên ca baseline.

| CaseId | Thay đổi duy nhất so với nền | Câu hỏi và bằng chứng cần giữ |
|---|---|---|
| C01 | Không thay đổi | Baseline có surface đúng, output điểm đọc được và miền nào? |
| C02 | Lặp C01 không sửa nguồn | Tập dữ liệu có lặp theo tiêu chí đã chốt không? |
| C03 | Component seed 1520→1521 | Các ràng buộc nguồn/miền còn đúng; thuộc tính nào thực sự đổi? |
| C04 | Sampler seed 73→74 | Tách owner của seed; không đòi mọi row buộc phải đổi |
| C05 | V_BASE→V_SMALL | Miền báo cáo thu hẹp; count thực và các row biên thay đổi ra sao? |
| C06 | V_BASE→V_SHIFT | Điểm thuộc vùng mới trên cùng Landscape, không phải toàn nguồn cùng dịch |
| C07 | V_BASE→V_AWAY | Output của đúng lần sinh khi không giao surface là gì? |
| C08 | Density 0,10→0,05 | Count và phân bố quan sát đổi ra sao, không buộc đúng một nửa |
| C09 | Extents 50→100 cm mỗi trục | Bounds/miền ô và count thực, không chỉ kích cỡ debug |
| C10 | Looseness 1→0 | Quan sát mức đều lưới và dữ liệu, giữ các setting khác |
| C11 | GP-R01→GP-R02 gò thấp | Translation Z phản ánh source mới ở đâu? |
| C12 | V_BASE→V_LOW | Khảo sát ranh giới Z của bản đang dùng, không gán sẵn oracle rỗng |
| C13 | Ngắt dây sampler→Output trong bản graph thử | Phân biệt có debug upstream với output bàn giao thiếu |
| C14 | Tắt debug sau khi đã ghi output | Phân biệt dữ liệu còn được inspection với hình không được vẽ |

C13 là ca phá nguồn có chủ ý và phải phục hồi graph trước mọi ca khác. Không lưu nó đè lên bản bàn giao rồi quên. C14 không làm dữ liệu thành 0; nếu inspection thay đổi, tìm xem thao tác khác hoặc context khác đã đi kèm.

C03/C04 không có oracle “count phải khác”. Thay seed có thể đổi vị trí hoặc thuộc tính trong khi count giữ nguyên; một cấu hình đều lưới cũng có thể ít nhạy với một thay đổi seed cụ thể. Ghi điều quan sát được và phạm vi so, không ép ảnh khác bằng cách thay thêm density.

C08 không phải thử thống kê đủ để suy tỷ lệ production. Một lần nửa mật độ cấu hình có N không bằng N_nền/2 là chưa đủ để báo lỗi. Cần xem cơ chế tạo lưới, nguồn, biên, seed và settings thực trước khi diễn giải.

Đối với C11, giữ SourceRevision mới và cấu hình nguồn GP-R02 trong caption. Nếu gò đã thay mà dữ liệu không đổi, không kết luận ngay cache hỏng. Kiểm node đang lấy đúng Landscape, source được lưu, component đã nhận generation mới và bảng không inspect lần cũ. Chỉ sau các bước ấy mới thu hẹp giả thuyết cache/tracking.

## 11. Nghiệm thu kỹ thuật và hồ sơ bàn giao

### 11.1. Các cổng có thể đánh độc lập

Toàn bộ Observed hiện là NOT RUN. Expected trong bảng là tiêu chí thiết kế, không phải kết quả đã xảy ra. Một ca có thể PASS phần đọc schema nhưng INCONCLUSIVE phần quan hệ với mặt đất nếu công cụ chưa cho bằng chứng cần thiết.

| Mã | Điều kiện/ thao tác | Tiêu chí cần đối chiếu |
|---|---|---|
| A01 | Audit project và plugin | Ghi engine/plugin đúng, không dựa vào nhánh mặc định website |
| A02 | Audit nguồn baseline | Một Landscape, đúng resolution/miền XY và mặt phẳng đã đọc |
| A03 | Audit PCG Volume | Một component, graph đúng, tâm/size/rotation/scale được đọc lại |
| A04 | Audit graph | Dây nguồn→sampler→Output đúng, không có spawner/conversion ẩn |
| A05 | Audit miền | Bounding Shape trống có chủ ý, Unbounded=false, bounds owner rõ |
| A06 | C01 | Có dữ liệu điểm để đọc, schema và count gắn đúng context |
| A07 | Đọc tập C01 | Ghi phạm vi row đã kiểm, vị trí/bounds và ngoại lệ biên riêng |
| A08 | So C01–C02 | Dùng tiêu chí equality đã ghi, không đánh đồng row index với ID |
| A09 | C03/C04 | Ghi riêng seed component/node; không thay nguồn ngoài kế hoạch |
| A10 | C05/C06 | Dữ liệu so với miền mới, Landscape vẫn cùng nguồn |
| A11 | C07 | Không lấy dữ liệu cũ làm kết quả; phân biệt empty hợp lệ với lỗi |
| A12 | C08–C10 | Chỉ đổi một tham số; số cấu hình khác số quan sát |
| A13 | C11 | SourceRevision và bề mặt mới có bằng chứng; không bù Z bằng Transform |
| A14 | C12 | Kết quả Z được ghi với giới hạn, chưa áp luật không được kiểm |
| A15 | C13/C14 | Debug, output và dữ liệu được phân biệt; graph cuối phục hồi |
| A16 | Bàn giao | Level/graph/revision và hồ sơ khớp; chưa có cây hoặc kết quả runtime giả |

PASS của A03 không bù A05 thiếu. Hình miền đúng không bù graph đang lấy sai nguồn. Nhiều row đúng không bù một ngoại lệ bị xóa khỏi tập bàn giao. Nếu một row ngoài miền cần điều tra, ghi đúng ngoại lệ và tạm hoãn kết luận chặt thay vì đổi epsilon lớn tới khi qua.

### 11.2. Hồ sơ mỗi ca

Hồ sơ phải giúp người khác trả lời được: ai sinh dữ liệu, từ nguồn nào, bằng graph nào, trong miền nào và ở revision nào. Một cấu trúc đủ dùng là:

```text
RunId / CaseId
Intent: câu hỏi của ca
SourceManifest: engine, map, landscape, graph, owner, settings
Action: thao tác thực và thay đổi duy nhất
GenerationEvidence: bắt đầu/kết thúc/lỗi quan sát thực
InspectionContext: object, node, pin, dataset
Counts: datasets, points, inspected rows
Checks: miền, surface, bounds, ngoại lệ
Expected
Observed
Result: PASS / FAIL / INCONCLUSIVE / NOT RUN
EvidenceReferences
Unknowns
RestoreBaseline: đã làm gì, còn dirty asset nào
```

Không cần thu tên người dùng, tài khoản hoặc hành vi ngoài Editor để đánh ca. Đây là hồ sơ nguồn kỹ thuật. Không tự tải project hay bảng điểm lên dịch vụ ngoài; chỉ lưu trong nơi dự án đã thống nhất khi thực hiện thật.

Nếu copy dữ liệu từ bảng, giữ bản raw của đúng lượt và tạo phần phân tích riêng. Không sửa tọa độ raw để làm bộ so khớp. Nếu có lỗi đơn vị trong worksheet, sửa công thức/nhãn và ghi thay đổi; raw đúng vẫn giữ nguyên.

### 11.3. Tiêu chí bàn giao

Người nhận cần mở level, chọn component và lần theo đường dữ liệu mà không phải đoán asset. Họ cần phục hồi C01 từ manifest, biết C13 đã được hoàn tác và nhận ra chưa có spawner. Không bắt người nhận tìm một lần generate “đúng nhất” trong trí nhớ người viết.

Bàn giao ba lớp:

- **Nguồn:** level, Landscape, graph, cấu hình Volume và các revision cần so.
- **Bằng chứng:** dữ liệu/ảnh/phần đọc đã thực hiện theo RunId, giữ cả hàng lỗi và ca chưa chạy.
- **Giới hạn:** chưa placement cây, chưa lọc lối đi/dốc, chưa runtime/cook, chưa đo chi phí hoặc kiểm trải nghiệm.

Có thể bàn giao nguồn cùng kế hoạch khi chưa chạy, nhưng phải nói rõ đó là đặc tả chưa nghiệm thu thực nghiệm. Không đổi NOT RUN thành PASS chỉ vì graph ít node hoặc giống tutorial của Epic.

Một câu kết luận có giới hạn phù hợp sau khi có bằng chứng thật là: “Ở cấu hình và revision này, đã kiểm toàn bộ N row của output sampler thuộc component X; các ngoại lệ biên được ghi ở bảng Y.” Câu “PCG tạo vườn đúng và tối ưu” vượt quá những gì artifact này kiểm.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa, bằng chứng cần giữ |
|---|---|---|
| Hộp đúng chỗ nhưng không có điểm | Nguồn không phải Landscape, nguồn chưa được chọn hoặc graph chưa chạy; hình Volume bị nhầm là dữ liệu | Kiểm output nguồn, settings chọn Actor, graph assigned và trạng thái generation trước khi tăng mật độ |
| Điểm phủ cả nguồn lớn | Unbounded hoặc Bounding Shape khác dự kiến làm miền thực vượt vùng định bàn giao, khiến phép so min/max mất ý nghĩa | Đọc hai trường và pin thực, khôi phục miền hữu hạn, Generate RunId mới; không crop ảnh thay sửa graph |
| Hình debug không thấy | Sai Debug Object, debug tắt, camera hoặc kích thước hình làm thiếu dấu hiệu thị giác; suy từ đó thành empty sẽ báo sai trạng thái dữ liệu | Đọc count/schema trước, chọn đúng object/node, kiểm top/side; không ghi PointCount=0 từ viewport trống |
| Nhìn thấy hộp nổi trên đất | Đọc đỉnh bounds thành tâm hoặc debug mesh có kích thước riêng khiến vị trí dữ liệu bị chẩn đoán nhầm; bù Z bằng mắt có thể làm translation thật sai | Chọn một row, so translation và bounds riêng; không thêm offset Z để chữa hình |
| Điểm lấy trên mặt khác mong muốn | Có nguồn Landscape khác hoặc hiểu sai phạm vi selector làm dữ liệu đúng một surface nhưng sai nguồn cần bàn giao | Lập lại manifest nguồn, giữ danh tính output; không dùng màu material để chứng minh identity |
| Count lệch gấp trăm lần | Nhầm m² với cm² hoặc 0,10 thành 10, làm cấu hình dày ngoài ngân sách bài | Đọc giá trị thật, kiểm footprint theo mét, dừng kiểm tay nếu vượt cap đã chốt; không lấy một phần đầu rồi báo tổng |
| Nửa density không ra nửa count | Biến cấu hình bị đọc như số lượng bắt buộc, bỏ qua cơ chế lưới/biên nên báo lỗi hoặc sửa dữ liệu chỉ để khớp tỷ lệ chưa được bảo đảm | Giữ N thực và settings, so trong cùng bản/cơ chế, không ép oracle sai |
| Hai lượt seed giống nhưng ảnh khác | Nguồn, bounds, graph, debug context hoặc legacy khác; coi seed là toàn bộ manifest khiến hai đầu vào khác bị kết luận thành lỗi tính lặp | So manifest trước, rồi so tập thuộc tính thay vì ảnh; giữ khác biệt chưa giải thích |
| Bounds nhô khỏi biên nên kết luận hỏng | Trộn tâm, bounds và footprint mesh khiến nghiệm thu sai đối tượng; xóa điểm tùy tiện còn làm tập bàn giao khác output gốc | Đọc đủ ba lớp, thống kê NearBoundary, chốt bước placement riêng thay xóa điểm tùy tiện |
| Dịch Volume nhưng tưởng cây được kéo theo | Tái sinh dữ liệu bị nhầm với attachment/di chuyển mesh có sẵn, nên phép so đang hỏi hành vi không tồn tại trong graph sampling | Ghi thế giới nguồn đứng yên, chạy ca mới và so dữ liệu; bài không có cây để kiểm attachment |
| Tắt debug rồi báo output biến mất | Hình minh họa bị coi là tài nguyên gameplay, dẫn tới hiểu sai cleanup | Kiểm lại output trong bảng và nối Output; không dùng debug Editor làm chức năng bản đóng gói |
| So C11 nhưng vẫn dùng Z=0 | Không cập nhật oracle khi sculpt revision đổi, khiến điểm đúng mặt gò bị báo lệch hoặc bị sửa sai xuống baseline phẳng | Giữ height/source evidence của GP-R02; so theo vị trí thực, không sửa điểm xuống mặt phẳng |
| Bảng có vài row nên báo toàn tập đạt | Chọn mẫu bị trình bày như kiểm mọi điểm, che ngoại lệ chưa đọc | Ghi InspectedRows và chiến lược chọn mẫu; mở rộng kiểm hoặc hạ mức kết luận |
| Graph đã chạy nên tự báo cây không lấn lối | Sampling bị dùng thay hợp đồng placement, tạo bảo đảm không có bằng chứng | Bàn giao ứng viên với giới hạn; chưa có lối đi/mesh/spacing thì chưa thể xác nhận |
| Duplicate Volume chữa lỗi | Hai context chồng nhau che nguồn gốc dữ liệu, nên count/ảnh của clone có thể bị công bố dưới RunId của component gốc | Trở về một component, lưu ca lỗi, giải thích object/node/pin trước thử biến thể |
| Chạy ca sau khi chưa phục hồi C13 | Graph bàn giao đứt output nhưng debug upstream còn, khiến người nhận không lấy được dữ liệu | Dùng checklist phục hồi, lưu graph cuối và kiểm A04/A15 lại trong lượt baseline mới |

Các hàng này là hướng khoanh vùng, không khẳng định đã đo nguyên nhân trong project của người học. Chọn một giả thuyết có dữ kiện hỗ trợ, thay một yếu tố và lưu ca mới. Không “sửa tất cả” rồi nói đã biết nguyên nhân ban đầu.

## 13. Chi phí, giới hạn và thời điểm mở rộng

Miền hữu hạn giúp công việc có thể kiểm soát, nhưng không tự bảo đảm rẻ. PointCount, số dataset, cách source được truy cập, cache, cách debug vẽ và trạng thái Editor là các loại dữ kiện khác nhau. Bài không có số đo milliseconds, memory hoặc giới hạn thiết bị.

Một graph có 100 điểm có thể chậm ở một thao tác vì lý do không nằm ở số điểm. Ngược lại, một lần Generate nhanh trong Editor ấm không chứng minh lần mở map đầu trên thiết bị đích cũng nhanh. Giữ Cost=NOT MEASURED khi chưa có câu hỏi đo, build/hardware và điều kiện đối chứng.

Không dùng nhiều lần bấm Generate liên tiếp để đánh giá tốc độ. Cần biết lần nào thực chạy, lần nào dùng dữ liệu hiện có và nguồn có dirty không. Việc kiểm dữ liệu đúng cần làm trước việc so chi phí; một cấu hình nhanh vì trả rỗng không là phương án tối ưu cho yêu cầu cần ứng viên.

Nên mở rộng khi người nhận chỉ được:

1. Bounds nào đang giới hạn sampler.
2. Surface nào thực sự được dùng.
3. Point Data được đọc ở context nào.
4. Những ràng buộc placement nào chưa có.
5. Thay đổi nào cần source/graph revision mới.

Các bước tiếp có thể là trừ lối đi, lọc slope, thêm biến thể hoặc gán mesh. Mỗi bước cần giữ raw/candidate và output sau xử lý để biết ràng buộc nào loại điểm. Đừng nối một chuỗi dài rồi chỉ nhìn kết quả cuối, vì lỗi nguồn ở node đầu sẽ rất khó thấy.

## 14. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn sửa đổi. Viết đáp án và giới hạn trước khi mở phần tự đối chiếu. Có thể giải các phép tính và quyết định hồ sơ bằng giấy/bảng; điều đó không tạo bằng chứng Unreal đã chạy. Bài 1 đọc hình học; bài 2–4 xử lý loại bằng chứng, yếu tố lẫn và context lỗi; bài 5 tổng hợp quyết định bàn giao. Với mỗi câu, nộp dữ kiện → quyết định → lý do/giới hạn; bài 3 thêm bảng hai cặp đối chứng và bài 5 thêm bảng bằng chứng cho từng mệnh đề.

### Bài 1 — Đọc miền thay vì đoán từ scale

Một Volume không xoay có tâm (1200,-500,300) cm và kích thước đầy đủ (3000,2000,1600) cm. Tính min/max, footprint theo m² và xác định tâm P=(2600,400,100) có trong hộp không. P có extent X/Y=150 cm. Có được nói toàn bộ bounds của P nằm trong footprint không? Nộp phép tính riêng cho tâm và bounds, không đưa mesh chưa biết vào kết luận.

### Bài 2 — Hai ảnh giống, hai câu hỏi khác

Hồ sơ A ghi PointCount=96 từ inspection của sampler; hồ sơ B chỉ ghi “đếm thấy khoảng 96 hộp debug”. Cả hai có ảnh gần giống nhau. Người dựng muốn lấy B làm tổng count chính thức và xóa A vì A có ba row NearBoundary. Hãy chỉ ra dữ kiện nào bị thay loại, việc xóa có được phép không và bằng chứng tối thiểu cần bổ sung.

### Bài 3 — Đổi seed nhưng đổi thêm nguồn

Hai RunId cùng ComponentSeed=1520, SamplerSeed=73. Run đầu dùng GP-R01 phẳng, V_BASE, legacy=false. Run sau dùng GP-R02 gò thấp, V_SHIFT, legacy=true. Các tập vị trí khác nhau. Đội ghi “seed lặp không đáng tin”. Lập bảng ba yếu tố lẫn, thiết kế một cặp chạy lại để hỏi tính lặp và một cặp khác để hỏi ảnh hưởng terrain.

### Bài 4 — Empty hay bảng cũ?

Ca V_AWAY được Generate. Người dựng vẫn thấy chấm trong khu giữa map nhưng inspector đang chọn Debug Object của một Volume thử đã duplicate. Chưa có dữ liệu của đúng component ca này. Hãy viết thứ tự xử lý từ giữ hồ sơ, sửa context tới kết luận có thể công bố. Nếu output đúng ca là empty và không có lỗi thực, có tự động đánh FAIL toàn PCG không?

### Bài 5 — Ký bàn giao tới mức nào?

Bạn nhận một graph nối đúng, manifest đủ, count 137 và chỉ 12 row đã kiểm. Ảnh đẹp, không có spawner. Chưa có toàn tập, chưa chạy ca gò, chưa có layout lối đi. Người phụ trách muốn câu “đã tạo đủ vị trí cây, không lấn lối đi và có thể dùng trên mobile”. Lập bảng từng mệnh đề, bằng chứng hiện có, điều còn thiếu và câu bàn giao thay thế. Không được bịa số đo hoặc thêm yêu cầu ngoài phạm vi để hợp thức hóa.

<details>
<summary>Đáp án và lập luận cho năm bài thực hành</summary>

**Bài 1.** Half=(1500,1000,800). Min=(-300,-1500,-500), Max=(2700,500,1100) cm. Footprint=30×20=600 m². Tâm P trong hộp theo cả ba trục. Nhưng theo XY, bounds có X=2450..2750 và Y=250..550; nó vượt MaxX=2700 và MaxY=500. Vì thế không kết luận toàn bộ bounds nằm trong footprint. Chưa biết mesh/pivot/scale nên cũng không kết luận một cây tương lai nằm trọn hay lấn lối đi. Đây là số học từ đề, chưa phải readback component.

**Bài 2.** A có count từ dữ liệu, B có ước lượng từ cách vẽ và camera; hai ảnh giống không biến chúng thành cùng phép đo. Ba row NearBoundary là thông tin cần giữ, không phải lý do xóa hồ sơ tốt hơn. Cần đọc đúng context/node/output của B, đối chiếu dataset và count thực, kiểm tâm/bounds của ba row theo hợp đồng. Nếu chỉ có mẫu, ghi giới hạn mẫu. Không thay tổng dữ liệu bằng số hộp nhìn thấy hoặc giấu ngoại lệ để ảnh sạch.

**Bài 3.** Ba yếu tố lẫn là SourceRevision, miền Volume và legacy. Một cặp lặp giữ cả ba cùng giá trị, cùng graph, seed, phiên bản và các setting khác, rồi so tập theo tiêu chí equality đã ghi. Một cặp terrain giữ V_BASE và legacy=false, thay chỉ GP-R01→GP-R02 với source evidence. Không dùng row index làm ID xuyên hai revision khi XY khác. Kết quả chưa có thì giữ NOT RUN; thiết kế được cặp thử không đồng nghĩa tính lặp hay tác động terrain đã được xác nhận.

**Bài 4.** Giữ bằng chứng ca đang thiếu context, không chép count của clone. Xác định component của RunId, chọn đúng Debug Object/node/output, phân biệt dữ liệu mới với dữ liệu còn đang nhìn từ lần khác; nếu cần, phục hồi đúng một Volume và Generate lại với RunId mới. Khi output đúng ca empty, nguồn/miền và lỗi đã được đọc, có thể ghi empty của ca không giao nguồn theo bằng chứng. Đó không tự là lỗi toàn PCG; còn phụ thuộc tiêu chí ca và trạng thái thực. Chưa đọc đúng thì kết luận chỉ là chưa đủ dữ kiện.

**Bài 5.** Bảng quyết định cần tách ít nhất sáu hàng. “Có graph và manifest để tái lập” có cơ sở ở mức rà nguồn; “137 điểm” có cơ sở nếu đúng context và đủ dataset; “mọi điểm hợp lệ” chưa có vì chỉ kiểm 12 row; “vị trí cây” vượt sampling; “không lấn lối” thiếu layout và footprint; “mobile dùng được” thiếu build/hardware/đo. Không dùng một PASS chung để bù năm mệnh đề chưa có chứng cứ. Kế hoạch kiểm tiếp ưu tiên chốt identity/count và phạm vi row trước, giữ ca gò còn NOT RUN; placement và nền tảng là công việc riêng chứ không tự nhập vào phần đã được xác nhận. Câu thay thế: “Đã bàn giao đặc tả graph sampling và manifest; ghi nhận count 137 từ hồ sơ được cung cấp, kiểm mẫu 12 row với giới hạn đã nêu. Chưa xác nhận toàn tập, placement, lối đi hoặc thiết bị đích.” Khi các quan sát chưa do chính bạn kiểm lại, nêu nguồn là hồ sơ được cung cấp, không tự biến thành kết quả thực nghiệm của mình.

</details>

## 15. Câu hỏi tự kiểm tra

1. PCG Volume, Landscape data và Point Data trả lời ba câu hỏi khác nhau nào?
2. Vì sao Bounding Shape không nối vẫn có thể là cấu hình đúng trong baseline này?
3. Point Extents=50 cm có đồng nghĩa cây cách nhau đúng 100 cm không?
4. Cùng seed và count có đủ để kết luận hai tập dữ liệu giống nhau không?
5. Một ảnh debug cho biết được gì và không thay được loại bằng chứng nào?
6. Khi chưa chạy Editor hoặc mới đọc mẫu, cần ghi giới hạn kết luận ra sao?
7. Vì sao dữ liệu ở Output quan trọng dù debug ở sampler trông đúng?
8. Sau ca ngắt dây hoặc thay terrain, điều gì phải được phục hồi/ghi revision trước khi bàn giao?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Volume mô tả ngữ cảnh/miền làm việc; Landscape data cung cấp surface của nguồn; Point Data là tập ứng viên rời rạc tạo từ graph. Không đối tượng nào tự xác nhận mọi luật placement.
2. Bài chủ ý dùng actor bounds khi không có shape tường minh và Unbounded=false. Cần đọc settings/context thực, không suy mọi graph đều dùng cùng fallback.
3. Không. Extents mô tả bounds của điểm; spacing còn liên quan sampler/settings/biên, còn cây phụ thuộc mesh/pivot/scale và các luật sau. Không có spawner trong bài.
4. Không. Cần cùng nguồn, miền, graph, phiên bản và các setting, rồi so những trường có ý nghĩa bằng tiêu chí đã chốt; count giống có thể chứa vị trí khác.
5. Ảnh giúp định hướng và thấy dấu hiệu không gian. Nó không thay tổng row, identity nguồn, phép kiểm toàn tập, collision mesh, hiệu năng hoặc khả năng đọc/đi của người dùng.
6. Giữ NOT RUN cho nghiệm thu chưa thực hiện; ghi đúng số row đã đọc và cách chọn mẫu. Không dùng kế hoạch, tính tay hay screenshot minh họa làm Observed.
7. Output là đường dữ liệu được bàn giao của graph; thấy dữ liệu upstream không chứng minh dây cuối và tập đầu ra còn đúng. C13 minh họa khác biệt đó.
8. Phục hồi dây/settings và nguồn baseline theo ca; lưu graph/level, chọn đúng debug context, chạy lượt kiểm cuối có RunId và revision rõ. Terrain mới không được giả là nguồn cũ; mọi khác biệt chưa giải thích đi vào Unknowns.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] H1, mục tiêu và phạm vi chỉ là PCG Volume với điểm trên Landscape, chưa placement cây.
- [ ] Có engine/plugin/version manifest; không suy từ nhánh mặc định của website.
- [ ] Landscape source duy nhất, resolution và miền world được đọc lại.
- [ ] Tâm, kích thước đầy đủ, half extent, rotation và scale không bị nhập làm một.
- [ ] PCG Component đúng owner và graph asset path được ghi.
- [ ] Không partition/GPU/runtime workflow ngoài fixture.
- [ ] Get Landscape Data tới Surface Sampler rồi Output đúng loại dữ liệu.
- [ ] Bounding Shape trống có chủ ý, Unbounded=false được kiểm tại node.
- [ ] ComponentSeed và SamplerSeed ghi riêng, legacy/settings còn lại có bằng chứng.
- [ ] Mỗi RunId chỉ thay đúng yếu tố đã nêu và có bước phục hồi.
- [ ] Debug Object, node, output, dataset và count được nhận dạng.
- [ ] Vị trí tâm, bounds, NearBoundary và footprint mesh không bị đánh đồng.
- [ ] Phân biệt kiểm mẫu với kiểm toàn tập; không bỏ row ngoại lệ hoặc cắt cap rồi báo tổng.
- [ ] Output bàn giao không phụ thuộc hình debug Editor.
- [ ] Các ca chưa chạy giữ NOT RUN; chi phí chưa đo giữ NOT MEASURED.
- [ ] Graph cuối đã phục hồi sau ca âm; nguồn, dữ liệu và Unknowns khớp revision.
- [ ] Mỗi cổng bàn giao có EvidenceReference hoặc nhãn thiếu bằng chứng, không chỉ một dấu PASS toàn bài.
- [ ] Hồ sơ ca âm còn nguyên; bộ dữ liệu baseline mới sau phục hồi không bị gán lẫn với upstream cũ.

## 17. Tài liệu tham khảo

Các đường dẫn dưới đây phục vụ đối chiếu nghĩa công cụ, không phải bằng chứng artifact đã được chạy. Các quyết định về kích thước, tên asset, bộ ca, dung sai, hồ sơ và tiêu chí là thiết kế riêng của bài.

- [PCG Framework Node Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): phân biệt nguồn Landscape, Surface/Volume Sampler và đường debug/output; không đọc tên node như một chứng nhận dữ liệu.
- [PCGSurfaceSamplerSettings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGSurfaceSamplerSettings?application_version=5.6): đối chiếu extents, looseness, seed, unbounded và lựa chọn legacy; chỉ làm tài liệu schema, không chạy Python.
- [PCGPoint — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGPoint?application_version=5.6): tra các trường transform, bounds, density, seed và metadata của một điểm.
- [PCGComponent — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGComponent?application_version=5.6): tra owner context, graph instance, trigger, partition và các trường theo dõi generation.
- [Creating Landscapes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-landscapes-in-unreal-engine?application_version=5.6): đối chiếu các trường tạo nguồn và bước kiểm sau Create.
- [Landscape Technical Guide — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6): tra quan hệ quads, vertices và components để kiểm kích thước.
- [Procedural Content Generation Overview](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview-for-unreal-engine?lang=en-US): tổng quan component, graph và debug; trang không ghim bản hiện mở ở nhánh 5.9, cần đối chiếu UI/tooltip đúng phiên bản của project.

Giữ tài liệu tương ứng với engine thực khi áp dụng. Nếu pin hoặc hành vi khác, ghi version và ca tối thiểu trước khi điều chỉnh; không khẳng định mọi bản PCG có cùng công thức đếm, cùng UI hoặc cùng thứ tự row.
